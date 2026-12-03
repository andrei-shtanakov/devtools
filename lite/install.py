"""Лёгкая установка DarkFactory (режим test): комплектация, конфиг, `dfl`.

Запускается из `install.sh`: клонирует закреплённые соседние репо рядом с
devtools, пишет конфиг режима test, кладёт обёртку `dfl` в `~/.local/bin` и
ставит скил `darkfactory` для Claude Code в `~/.claude/skills`.
Каталог `lite/` лежит вне `governance/`, поэтому может звать `uv`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from governance import df_config
from governance import run_state as rs
from lite import i18n
from lite.i18n import t
from lite.pipeline import chain_open
from lite.term_input import read_line

HERE = Path(__file__).resolve().parent
COMPONENTS = HERE / "components.toml"
TEMPLATE = HERE.parent / "templates" / "darkfactory" / "config.test.example.toml"
SKILL_SOURCE = HERE.parent / "skills" / "darkfactory"
SKILL_MARKER = ".installed-by-darkfactory"
SKILL_MARKER_TEXT = (
    "Установлено install.sh DarkFactory; повторный install.sh перезапишет "
    "этот каталог целиком.\n"
)
SCHEMA = "darkfactory-components/v1"
TERMINAL = ("completed", "merged_unverified", "brief_ready")
NET_HINT = "проверьте сеть и доступ к репо, затем повторите install.sh"
LAUNCHER = """\
#!/bin/sh
# DarkFactory (режим test) — создано install.sh; повторный install.sh перепишет.
here=$PWD
cd "{devtools}" || exit 2
exec uv run --frozen --group governance python -m lite.dfl --cwd "$here" "$@"
"""

Runner = Callable[..., subprocess.CompletedProcess]


class InstallError(Exception):
    """Установка невозможна — отказ с понятной причиной."""


@dataclass(frozen=True)
class Component:
    """Закреплённый соседний репо: адрес, коммит и способ установки."""

    name: str
    url: str
    sha: str
    tool: bool


def load_components(path: Path = COMPONENTS) -> list[Component]:
    """Прочитать комплектацию; неверная схема или не 40-hex `sha` — ошибка."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA:
        raise InstallError(
            t("{path}: ожидалась schema = {schema!r}").format(path=path, schema=SCHEMA)
        )
    out = []
    for name, body in data.get("repos", {}).items():
        sha = str(body.get("sha", ""))
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise InstallError(
                t("{path}: у {name} sha не 40-hex: {sha!r}").format(
                    path=path, name=name, sha=sha
                )
            )
        url = str(body.get("url", ""))
        if not url:
            raise InstallError(
                t("{path}: у {name} нет url").format(path=path, name=name)
            )
        out.append(Component(name, url, sha, bool(body.get("tool", False))))
    return out


def active_runs(runs_root: Path) -> list[str]:
    """run_id незаконченных прогонов (или нечитаемых).

    Незакончен — статус не терминальный, либо test-engineer прогон
    `completed`, чья цепочка после прогона ещё не дошла до code-accept."""
    if not runs_root.is_dir():
        return []
    active = []
    for run_json in sorted(runs_root.glob("*/run.json")):
        try:
            data = json.loads(run_json.read_text(encoding="utf-8"))
            if not _run_active(data):
                continue
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
        active.append(run_json.parent.name)
    return active


def _run_active(data: dict) -> bool:
    status = data["status"]
    if status not in TERMINAL:
        return True
    frame = (data.get("interview") or {}).get("frame")
    return chain_open(data.get("mode"), frame, status, data.get("ops") or {})


def _git(run: Runner, directory: Path, *args: str, check: bool = True):
    """git в `directory`; сбой при `check` — InstallError со stderr git."""
    cmd = ["git", "-C", str(directory), *args]
    try:
        return run(cmd, check=check, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        raise InstallError(_git_failure(args[0], directory, exc)) from exc


def _git_failure(verb: str, directory: Path, exc: subprocess.CalledProcessError) -> str:
    stderr = (exc.stderr or "").strip() if isinstance(exc.stderr, str) else ""
    detail = f": {stderr}" if stderr else t(" (код {code})").format(code=exc.returncode)
    return t("git {verb} в {directory} не удался{detail} — {hint}").format(
        verb=verb, directory=directory, detail=detail, hint=t(NET_HINT)
    )


def _check_existing(directory: Path, comp: Component, run: Runner) -> None:
    probe = _git(run, directory, "rev-parse", "--git-dir", check=False)
    if probe.returncode != 0:
        raise InstallError(
            t("{directory}: каталог есть, но это не git-репозиторий").format(
                directory=directory
            )
        )
    origin = _git(run, directory, "config", "--get", "remote.origin.url", check=False)
    if origin.stdout.strip() != comp.url:
        raise InstallError(
            t("{directory}: origin {origin!r} не совпадает с {url}").format(
                directory=directory, origin=origin.stdout.strip(), url=comp.url
            )
        )
    if _git(run, directory, "status", "--porcelain").stdout.strip():
        raise InstallError(
            t("{directory}: локальные изменения — зафиксируйте или уберите").format(
                directory=directory
            )
        )
    if _git(run, directory, "symbolic-ref", "-q", "HEAD", check=False).returncode == 0:
        raise InstallError(
            t("{directory}: нештатная ветка (ожидался detached HEAD)").format(
                directory=directory
            )
        )


def _install_deps(directory: Path, comp: Component, run: Runner) -> None:
    if comp.tool:
        run(["uv", "tool", "install", "--force", str(directory)], check=True)
        return
    cmd = ["uv", "sync"]
    if (directory / "uv.lock").exists():
        cmd.append("--frozen")
    run(cmd, check=True, cwd=directory)


def check_components(
    root: Path, comps: list[Component], run: Runner = subprocess.run
) -> None:
    """Проверить ВСЕ существующие клоны до любого fetch/checkout (отказ без эффектов)."""
    for comp in comps:
        directory = root / comp.name
        if directory.exists():
            _check_existing(directory, comp, run)


def sync_component(root: Path, comp: Component, run: Runner = subprocess.run) -> None:
    """Привести `root/<name>` к закреплённому коммиту и поставить зависимости."""
    directory = root / comp.name
    if directory.exists():
        _check_existing(directory, comp, run)
        _git(run, directory, "fetch", "origin")
        _git(run, directory, "checkout", "--detach", comp.sha)
    else:
        _fresh_clone(directory, comp, run)
    _install_deps(directory, comp, run)


def _fresh_clone(directory: Path, comp: Component, run: Runner) -> None:
    """Клон на пин; любой сбой удаляет свежий каталог (иначе вечный отказ)."""
    try:
        _git(run, directory.parent, "clone", comp.url, str(directory))
        _git(run, directory, "checkout", "--detach", comp.sha)
    except InstallError:
        shutil.rmtree(directory, ignore_errors=True)
        raise


def write_config(login: str, root: Path, path: Path, template: Path = TEMPLATE) -> bool:
    """Записать конфиг test из шаблона; существующий не трогать (`False`)."""
    if path.exists():
        return False
    text = template.read_text(encoding="utf-8")
    text = text.replace("{login}", login).replace("{root}", str(root))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


def write_launcher(bin_dir: Path, devtools: Path) -> Path:
    """Записать обёртку `dfl` (режим 0o755) в `bin_dir`."""
    bin_dir.mkdir(parents=True, exist_ok=True)
    out = bin_dir / "dfl"
    out.write_text(t(LAUNCHER).format(devtools=devtools), encoding="utf-8")
    out.chmod(0o755)
    return out


def check_skill_target(dest: Path) -> None:
    """Отказ, если `dest` уже есть и не поставлен install.sh (нет метки)."""
    if not (dest.exists() or dest.is_symlink()):
        return
    if dest.is_dir() and not dest.is_symlink() and (dest / SKILL_MARKER).is_file():
        return
    raise InstallError(
        t(
            "{dest} уже есть и не установлен install.sh — "
            "переименуйте или удалите его и повторите"
        ).format(dest=dest)
    )


def write_skill(skills_dir: Path, source: Path = SKILL_SOURCE) -> Path:
    """Заменить `skills_dir/darkfactory` копией `source`, дописав метку.

    Копия с меткой собирается рядом (`.<имя>.tmp`) и подменяет прежнюю
    переименованием: сбой копирования оставляет прежнюю копию целой."""
    dest = skills_dir / source.name
    check_skill_target(dest)
    skills_dir.mkdir(parents=True, exist_ok=True)
    tmp = skills_dir / f".{source.name}.tmp"
    old = skills_dir / f".{source.name}.old"
    _remove_path(tmp)
    _remove_path(old)
    try:
        shutil.copytree(source, tmp)
        (tmp / SKILL_MARKER).write_text(t(SKILL_MARKER_TEXT), encoding="utf-8")
    except OSError as exc:
        _remove_path(tmp)
        raise InstallError(
            t(
                "скил не скопирован в {dest}: {error} — прежняя копия не тронута, "
                "повторите install.sh"
            ).format(dest=dest, error=exc)
        ) from exc
    if dest.exists():
        dest.rename(old)
    tmp.rename(dest)
    _remove_path(old)
    return dest


def _remove_path(path: Path) -> None:
    """Удалить файл, ссылку или каталог `path`, если он есть."""
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)


def _login_hint(run: Runner) -> str:
    try:
        res = run(
            ["gh", "api", "user", "-q", ".login"],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        return ""
    return res.stdout.strip() if res.returncode == 0 else ""


def _resolve_login(args: argparse.Namespace, run: Runner) -> str:
    if args.login:
        return str(args.login)
    hint = _login_hint(run)
    if args.yes and hint:
        return hint
    if args.yes:
        raise InstallError(
            t("--yes: логин GitHub не узнать (gh не вошёл) — укажите --login <логин>")
        )
    prompt = (
        t("Логин GitHub [{hint}]: ").format(hint=hint) if hint else t("Логин GitHub: ")
    )
    line = read_line(prompt, stop_message=t("логин GitHub не прочитан"))
    if line is None:
        raise InstallError(
            t(
                "логин GitHub не спросить: ввод не из терминала или не читается — "
                "укажите --login <логин>"
            )
        )
    login = line.strip() or hint
    if not login:
        raise InstallError(t("не указан логин GitHub (--login)"))
    return login


def _warn_if_not_test(path: Path) -> None:
    try:
        mode = tomllib.loads(path.read_text(encoding="utf-8")).get("mode")
    except (OSError, ValueError):
        mode = None
    if mode != "test":
        print(
            t(
                "Предупреждение: {path} не в режиме test (mode={mode!r}); "
                "dfl работает только в режиме test — конфиг не изменён."
            ).format(path=path, mode=mode),
            file=sys.stderr,
        )


def _parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="install.sh")
    parser.add_argument("--login", help=t("логин GitHub для конфига"))
    parser.add_argument("--yes", action="store_true", help=t("без вопросов"))
    return parser.parse_args(argv)


def main(
    argv: list[str] | None = None,
    *,
    runs_root: Path | None = None,
    devtools: Path | None = None,
    components: Path = COMPONENTS,
    config_path: Path | None = None,
    bin_dir: Path | None = None,
    skills_dir: Path | None = None,
    run: Runner = subprocess.run,
) -> int:
    """Точка входа install.sh. Коды: 0 — готово, 1 — ошибка, 2 — есть прогоны.

    Язык вывода — `DFL_LANG` (`ru` или `en`), без него и при недопустимом
    значении — `ru`: установка идёт вне прогона, флага `--lang` у неё нет."""
    with i18n.language(_language(os.environ)):
        return _main(
            argv, runs_root, devtools, components, config_path, bin_dir, skills_dir, run
        )


def _language(env: Mapping[str, str]) -> str:
    """Язык установки из окружения; недопустимое значение — `ru`."""
    lang = env.get(i18n.ENV_VAR, "")
    return lang if lang in i18n.LANGS else i18n.DEFAULT_LANG


def _main(
    argv: list[str] | None,
    runs_root: Path | None,
    devtools: Path | None,
    components: Path,
    config_path: Path | None,
    bin_dir: Path | None,
    skills_dir: Path | None,
    run: Runner,
) -> int:
    args = _parse(argv)
    runs = rs.RUNS_ROOT if runs_root is None else runs_root
    active = active_runs(runs)
    if active:
        print(
            t("Есть незавершённые прогоны DarkFactory: {runs}").format(
                runs=", ".join(active)
            ),
            file=sys.stderr,
        )
        print(
            t(
                "Компоненты посреди прогона не обновляются. В каталоге репо каждого "
                "прогона: dfl status покажет, что дальше; закончите его (dfl run) "
                "или бросьте (dfl abandon) — и повторите установку."
            ),
            file=sys.stderr,
        )
        return 2
    dt = HERE.parent if devtools is None else devtools
    try:
        return _install(args, run, dt, components, config_path, bin_dir, skills_dir)
    except (InstallError, df_config.ConfigError) as exc:
        print(t("Ошибка установки: {error}").format(error=exc), file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as exc:
        print(
            t(
                "Ошибка установки: {cmd} завершилась с кодом "
                "{code} (вывод выше) — исправьте причину и повторите install.sh"
            ).format(cmd=_cmd_text(exc), code=exc.returncode),
            file=sys.stderr,
        )
        return 1


def _cmd_text(exc: subprocess.CalledProcessError) -> str:
    cmd = exc.cmd
    return " ".join(cmd) if isinstance(cmd, list) else str(cmd)


def _install(
    args: argparse.Namespace,
    run: Runner,
    devtools: Path,
    components: Path,
    config_path: Path | None,
    bin_dir: Path | None,
    skills_dir: Path | None = None,
) -> int:
    root = devtools.parent
    skills = Path.home() / ".claude" / "skills" if skills_dir is None else skills_dir
    check_skill_target(skills / SKILL_SOURCE.name)
    comps = load_components(components)
    check_components(root, comps, run)
    for comp in comps:
        print(t("Компонент {name} @ {sha}").format(name=comp.name, sha=comp.sha[:12]))
        sync_component(root, comp, run)
    cfg = df_config.canonical_config_path() if config_path is None else config_path
    if cfg.exists():
        _warn_if_not_test(cfg)
    else:
        write_config(_resolve_login(args, run), root, cfg)
        print(t("Конфиг записан: {path}").format(path=cfg))
    target = Path.home() / ".local" / "bin" if bin_dir is None else bin_dir
    launcher = write_launcher(target, devtools)
    print(t("Обёртка: {path}").format(path=launcher))
    print(t("Скил: {path}").format(path=write_skill(skills)))
    if str(target) not in os.environ.get("PATH", "").split(os.pathsep):
        print(t('Добавьте в PATH: export PATH="{target}:$PATH"').format(target=target))
    return 0


if __name__ == "__main__":
    sys.exit(main())
