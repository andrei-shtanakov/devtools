"""Операторская кнопка `make spec-loop` (пункт 3 роадмапа, 2026-09-07).

Одна и та же команда ведёт workstream через весь конвейер, останавливаясь
на каждой человеческой границе:

- прогона нет → `runner.start` (авторинг 6 узлов → гейты → PR бандла) и
  стоп на `waiting_human_merge`;
- прогон ждёт мерж → `runner.resume`: мерж не подтверждён — стоим; мерж
  подтверждён — S8, затем `task_bridge.deliver_for_run` (draft
  tasks-спека PR-ом) и стоп на следующей границе — approve спеки;
- человеческих границ теперь ТРИ, а не две (§I12, 2026-09-11): между
  мержем бандл-PR и доставкой встала ещё одна — одобрение узлов DAG.
  Мерж бандл-PR одобрением НЕ является: он вносит байты в base и только.
  Узел одобряет человек мержем candidate-PR, который готовит
  `make behaviour-tasks ARGS='--run-id … --approve-node <node-id>'`, и
  пока хоть один узел не одобрен честно, доставка отказывает. Отказ
  кнопки на свежем воркстриме поэтому ШТАТЕН — бандл лежит в base
  целиком `draft`, потому что штамповать его больше некому;
- всё остальное (`stopped_*`, `merged_unverified`, оборванный `running`,
  неизвестный статус) — отчёт и ненулевой RC без скрытых ретраев и
  платных вызовов.

Две модели авторинга (спека sequential-node-approval, S13): прежняя —
один бандл-PR (выше); `--waves` — узлы едут волнами по уровням DAG, каждая
волна своим candidate-PR (мерж = акт одобрения), паузы
`waiting_human_merge` называют волну и candidate-PR, finalize мержит агент
на resume; бандл-PR нет, и восстановление леджера из фактов GitHub для
такого прогона идёт по candidate-PR последней волны (ветки заявок по
шаблону `contracts/approval-branches/v1/patterns.env`).

Инварианты кнопки (дизайн-решения владельца, 2026-09-07):

- `merge_authority` жёстко `"human"` и НЕ переопределяется флагом —
  никаких автоматических мержей продуктовых PR кнопкой;
- повтор ищет прогон по точным (repo, subject) среди ВСЕХ леджеров;
  дата участвует только в генерации нового ws-id — запуск на следующий
  день продолжает существующий workstream, а не открывает новый;
- если локальных леджеров нет, повтор восстанавливает минимальный леджер
  из durable-фактов GitHub: MERGED bundle-PR по head-ветке, run-id из его
  тела, bundle-dir из списка файлов; S8 безопасно переисполняется, а
  tasks-PR реконсилируется существующим мостом по своей ветке; OPEN не
  доказывает прохождение review/verdict и потому отказывает;
- любая неоднозначность (несколько кандидатов, битый леджер, ws-id-
  коллизия с чужим subject, расхождение манифеста и origin) — fail-closed
  с перечислением кандидатов и подсказкой `--run-id`/`--ws-id`.

Сам модуль внешних эффектов не делает: только диспетчеризация в
`runner`/`task_bridge` (их эффекты идут через Ops) плюс один локальный
`git remote get-url origin` для сверки target-dir с манифестом.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import os
import re
import shlex
import subprocess
import sys
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from governance import (
    approval_branches,
    auto_tasks,
    brief_input,
    brief_provenance,
    bundle_dag,
    charter_guard,
    df_config,
    halt_gate,
    run_lock,
    runner,
    task_bridge,
    user_targets,
)
from governance import approval_ledger as al
from governance import interview as iv
from governance import run_state as rs
from governance.ops import DEVTOOLS_ROOT, RealOps
from governance.stale_adapter import blob_sha1_bytes


def workspace_root() -> Path:
    """Корень workspace из конфига DarkFactory (`workspace.root`); лениво."""
    return df_config.workspace_root()


def manifest_path() -> Path:
    """Манифест флота: `<workspace.root>/ai-orchestrators-workspace/...`."""
    return workspace_root() / "ai-orchestrators-workspace" / "workspace-manifest.toml"


#: Цели живой приёмки вне флота (см. сам файл): только при отсутствии репо в
#: манифесте флота.
ACCEPTANCE_TARGETS_PATH = (
    DEVTOOLS_ROOT / "contracts" / "acceptance-targets" / "v1" / "targets.toml"
)

_SLUG_MAX = 40

_BUNDLE_FILENAMES = frozenset(
    {
        "00-charter.md",
        "10-requirements.md",
        "15-behaviour-spec.md",
        "20-design.md",
        "25-acceptance.md",
        "30-decomposition.md",
    }
)
_RUN_BODY_RE = re.compile(
    r"^Автоматический прогон governance runner'а "
    r"\((?P<run_id>[A-Za-z0-9][A-Za-z0-9._-]*)\)\.$"
)
#: Строка `run-id:` в теле candidate-PR волны (S2, m3): восстановление
#: S13 находит прогон по ней.
_WAVE_RUN_ID_RE = re.compile(
    r"^run-id: (?P<run_id>[A-Za-z0-9][A-Za-z0-9._-]*)$", re.MULTILINE
)


def _wave_branch_grammar(ws_id: str | None, slug: str) -> tuple[str, re.Pattern]:
    """(префикс запроса, грамматика) веток заявок волн — ИЗ шаблона SSOT.

    Имя ветки заявки не собирается здесь литералом (второе определение
    разъехалось бы молча — гвард `test_no_second_definition_of_approval_
    branch_names`): шаблон читается из `patterns.env` через
    `approval_branches`, плейсхолдеры превращаются в именованные группы,
    финализирующая форма — тот же шаблон плюс суффикс.
    """
    template = approval_branches.candidate_template()
    suffix = approval_branches.finalize_suffix()
    ws_group = re.escape(ws_id) if ws_id is not None else rf"{re.escape(slug)}-\d{{8}}"
    groups = {
        "ws_id": f"(?P<ws_id>{ws_group})",
        "wave": r"(?P<wave>\d+)",
        "step": r"(?P<step>\d+)",
        "attempt": r"(?P<attempt>\d+)",
    }
    pattern = (
        "^"
        + re.sub(
            r"\\\{([A-Za-z_]+)\\\}", lambda m: groups[m.group(1)], re.escape(template)
        )
        + f"(?P<final>{re.escape(suffix)})?$"
    )
    head, _wave_placeholder, _ = template.partition("{wave}")
    if ws_id is not None:
        prefix = head.format(ws_id=ws_id)
    else:
        prefix = head.partition("{ws_id}")[0] + f"{slug}-"
    return prefix, re.compile(pattern)


def _oracle_args_error(code: str | None, plan_item: str | None) -> str | None:
    """--code/--plan-item: оба или ни одного, по грамматике charter_guard."""
    if code is None and plan_item is None:
        return None
    if code is None or plan_item is None:
        return "--code и --plan-item задаются вместе (charter схемы 2)"
    if not charter_guard.CODE_RE.match(code):
        return f"--code {code!r} не соответствует CODE ^[A-Z]{{2,6}}$"
    if not charter_guard.PLAN_ITEM_RE.match(plan_item):
        return f"--plan-item {plan_item!r} не plan_item todo://<repo>/<id>"
    return None


class SpecLoopError(RuntimeError):
    """Fail-closed отказ кнопки: неоднозначность или расхождение фактов."""


def _real_ops() -> RealOps:
    """Фабрика Ops — отдельной функцией, чтобы тесты не строили RealOps."""
    return RealOps()


# --- деривации (чистые функции) --------------------------------------------


def slug_from_subject(subject: str) -> str:
    """ASCII-слаг subject'а для ws-id.

    Латиница и цифры — как есть, прочее — дефис. Тема без латиницы и цифр
    (devtools#815: «Утилита заметок») — транслитерация кириллицы; не помогла
    и она (другая письменность) — `s-<sha256[:8]>` темы; тема без единой
    буквы и цифры (пустая, из знаков) — отказ, как прежде. Транслитерация
    только на этом запасном пути: слаг темы, у которой ASCII-часть есть,
    не меняется — по нему ищутся ветки уже идущих прогонов.
    """
    slug = _ascii_slug(subject) or _ascii_slug(subject.lower().translate(_TRANSLIT))
    if slug:
        return slug
    if not any(ch.isalnum() for ch in subject):  # пустая или из одних знаков
        raise SpecLoopError(
            f"в subject {subject!r} нет ни букв, ни цифр — задайте тему или --ws-id"
        )
    return "s-" + hashlib.sha256(subject.encode("utf-8")).hexdigest()[:8]


def _ascii_slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:_SLUG_MAX].rstrip("-")


_TRANSLIT = str.maketrans(
    {
        **dict(zip("абвгдезийклмнопрстуфхцы", "abvgdezijklmnoprstufhcy", strict=True)),
        "ё": "e",
        "ж": "zh",
        "ч": "ch",
        "ш": "sh",
        "щ": "shch",
        "ъ": "",
        "ь": "",
        "э": "e",
        "ю": "yu",
        "я": "ya",
    }
)


def ws_id_for(subject: str, today: date) -> str:
    """ws-id нового прогона: слаг + дата. Только при СОЗДАНИИ (повтор
    ищет прогон по (repo, subject), не по ws-id с сегодняшней датой)."""
    return f"{slug_from_subject(subject)}-{today.strftime('%Y%m%d')}"


def repo_slug_from_url(url: str) -> str:
    """`owner/name` из remote-URL (формы git@ / https / ssh)."""
    try:
        return user_targets.slug_from_url(url)
    except user_targets.TargetsError as exc:
        raise SpecLoopError(str(exc)) from exc


@dataclass(frozen=True)
class RepoEntry:
    """Репо из workspace-манифеста (или списка приёмки): каталог + slug.

    `source` — откуда цель: `fleet` (манифест), `acceptance` (список целей
    приёмки devtools) или `user` (список пользователя, режим test). Каталог
    `fleet`/`acceptance` — `workspace_root() / repo`; у `user` — `path`.
    """

    repo: str
    repo_slug: str
    repo_url: str
    source: str = "fleet"
    path: Path | None = None


def resolve_repo_entry(
    manifest_text: str,
    repo: str,
    targets_text: str | None,
    *,
    user: Callable[[], user_targets.UserTarget | None] | None = None,
) -> RepoEntry:
    """Цель `spec-loop`: манифест флота, а при ОТСУТСТВИИ репо в нём — список
    целей приёмки devtools (решение владельца 2026-10-09).

    Ошибка манифеста (не TOML, неоднозначный git_dir) — отказ без fallback:
    список приёмки не подменяет сломанный SSOT флота. `targets_text=None` —
    списка нет. `user` — ленивый поиск в списке пользователя (только режим
    test): вызывается лишь после промаха манифеста и списка приёмки.
    """
    entry = _manifest_lookup(manifest_text, repo, manifest_path())
    if entry is not None:
        return entry
    if targets_text is not None:
        found = _manifest_lookup(targets_text, repo, ACCEPTANCE_TARGETS_PATH)
        if found is not None:
            return replace(found, source="acceptance")
    found_user = user() if user is not None else None
    if found_user is not None:
        return RepoEntry(
            repo=repo,
            repo_slug=repo_slug_from_url(found_user.repo_url),
            repo_url=found_user.repo_url,
            source="user",
            path=found_user.path,
        )
    raise SpecLoopError(
        f"репо {repo!r} нет ни в манифесте флота {manifest_path()}, ни в списке "
        f"целей приёмки {ACCEPTANCE_TARGETS_PATH} — кнопка работает только по "
        "SSOT" + _user_registration_hint()
    )


def _user_registration_hint() -> str:
    """В режиме test отказ называет список целей и команду регистрации."""
    if df_config.mode_or_strict() != "test":
        return ""
    return (
        f"; в режиме test цель берётся и из {user_targets.targets_path()} — "
        "зарегистрируйте чекаут: python -m governance.user_targets add <каталог>"
    )


def _user_target(repo: str) -> user_targets.UserTarget | None:
    """Цель списка пользователя; вне режима test список не читается."""
    if df_config.mode_or_strict() != "test":
        return None
    try:
        return user_targets.lookup(repo)
    except user_targets.TargetsError as exc:
        raise SpecLoopError(str(exc)) from exc


def _acceptance_origin_hint(entry: RepoEntry, state: rs.RunState | None) -> str:
    """Пояснение к отказу «расхождение origin», когда цель взята из списка
    приёмки (devtools#577): fallback срабатывает при ЛЮБОМ отсутствии репо в
    манифесте флота, в том числе при устаревшем клоне манифеста — тогда
    настоящая причина не origin, а отставший манифест."""
    if state is None and entry.source == "user":
        return (
            f"; ожидание взято из списка целей {user_targets.targets_path()} — "
            "поправьте path/repo_url записи"
        )
    if state is not None or entry.source != "acceptance":
        return ""
    return (
        f"; ожидание взято из списка целей приёмки {ACCEPTANCE_TARGETS_PATH}, "
        f"потому что репо {entry.repo!r} нет в манифесте флота {manifest_path()}"
        " — если это репо флота, манифест мог устареть: обновите его клон "
        "(git pull) и повторите"
    )


def _manifest_lookup(text: str, repo: str, path: Path) -> RepoEntry | None:
    """Запись по `git_dir == repo` из TOML-файла состава; None — записи нет.

    Несколько секций могут делить один git_dir (umbrella-дистрибутивы) — это
    один репо, если repo_url совпадает. Не TOML, неоднозначный git_dir,
    `repo` не одним именем каталога (`workspace_root() / repo` вышел бы из
    workspace) — отказ; проверка здесь, поэтому покрывает и флот, и список.
    """
    try:  # и флот, и список приёмки: цель — одно имя каталога в workspace_root()
        rs.validate_id_component(repo, label="repo")
    except ValueError as exc:
        raise SpecLoopError(str(exc)) from exc
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise SpecLoopError(f"{path} не парсится как TOML: {exc}") from exc
    urls: set[str] = set()

    def walk(node: object) -> None:
        if not isinstance(node, dict):
            return
        if node.get("git_dir") == repo and "repo_url" in node:
            urls.add(node["repo_url"])
        for value in node.values():
            walk(value)

    walk(data)
    if not urls:
        return None
    if len(urls) > 1:
        raise SpecLoopError(
            f"репо {repo!r} в {path} неоднозначен: git_dir делят "
            f"разные repo_url {sorted(urls)!r} — почините {path.name}"
        )
    url = urls.pop()
    return RepoEntry(repo=repo, repo_slug=repo_slug_from_url(url), repo_url=url)


def _read_manifest() -> str:
    """Манифест флота. В test отсутствие файла — пустой манифест (он там
    необязателен); иная ошибка чтения, как и в strict, — отказ."""
    path = manifest_path()
    if df_config.mode_or_strict() == "test" and not os.path.lexists(path):
        return ""
    return _read_ssot(path, "манифест флота")


def _read_ssot(path: Path, what: str) -> str:
    """Текст SSOT-файла; не читается — отказ (fallback не разрешается)."""
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise SpecLoopError(f"{what} {path} не читается: {exc}") from exc


def _read_targets() -> str | None:
    """Список целей приёмки; нет файла — None, иная ошибка чтения — отказ."""
    if not ACCEPTANCE_TARGETS_PATH.exists():
        return None
    return _read_ssot(ACCEPTANCE_TARGETS_PATH, "список целей приёмки")


def _default_target_dir(entry: RepoEntry) -> str:
    """Каталог нового прогона без `--target-dir`: путь записи списка
    пользователя либо `workspace_root()/repo`."""
    if entry.source == "user" and entry.path is not None:
        return str(entry.path)
    return str(df_config.require_dir(workspace_root(), entry.repo))


def _origin_url(target_dir: str | Path) -> str:
    """origin целевого чекаута — для сверки с манифестом (fail-closed)."""
    try:
        out = subprocess.run(
            ["git", "-C", str(target_dir), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            check=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        # minor терм. ревью #156: манифест — SSOT флота, не локальных
        # клонов; не склонированный репо — fail-closed сообщение, не
        # traceback.
        raise SpecLoopError(
            f"{target_dir}: не git-чекаут или репо не склонирован "
            "(git remote get-url origin отказал) — склонируйте репо "
            "либо задайте --target-dir"
        ) from exc
    return out.stdout.strip()


NEED_ONLY = (
    "frame",
    "stakeholder",
    "traces_to",
    "session",
    "new_run",
    "brief_only",
    "approval_pr",
)
STAKEHOLDER_RULE = (
    "стадия Need запускается только при наличии реального стейкхолдера — "
    "укажите --stakeholder <role> (декларация, не проверка); без "
    "стейкхолдера используйте вход из готового брифа: --brief <path>"
)


def build_interview_spec(args, repo_slug: str) -> iv.InterviewSpec | None:
    """Preflight need-флагов — весь до run-id (спека §3).

    Чистая функция: только разбор аргументов, никаких побочных эффектов
    и никакого обращения к леджерам/GitHub. Взаимоисключение `--need`/
    `--brief` проверяется здесь же, по аргументам, ДО чтения файла брифа
    в `main` — иначе несуществующий путь брифа отказал бы чтением файла,
    а не preflight-правилом.
    """
    given = [f for f in NEED_ONLY if getattr(args, f)]
    if not args.need:
        if given:
            flags = [f"--{g.replace('_', '-')}" for g in given]
            raise SpecLoopError(f"флаги {flags} существуют только вместе с --need")
        return None
    if args.brief:
        raise SpecLoopError("--need и --brief взаимоисключающи")
    if not args.frame:
        raise SpecLoopError("--need требует явный --frame customer|engineer")
    if not args.stakeholder:
        raise SpecLoopError(STAKEHOLDER_RULE)
    if args.new_run and (args.run_id or args.session):
        raise SpecLoopError("--new-run взаимоисключающ с --run-id и --session")
    if args.new_run and not args.ws_id:
        raise SpecLoopError("--new-run требует --ws-id <fresh-id>")
    if args.brief_only and (args.frame != "customer" or args.session):
        raise SpecLoopError(
            "--brief-only допустим только с --need --frame customer и без "
            "--session (§11.2)"
        )
    if args.frame == "customer":
        if args.traces_to or args.approval_pr is not None:
            raise SpecLoopError(
                "customer-фрейм не принимает --traces-to и --approval-pr"
            )
        return iv.InterviewSpec(
            "customer",
            args.stakeholder,
            repo_slug,
            None,
            None,
            brief_only=bool(args.brief_only),
        )
    if not args.traces_to or args.approval_pr is None:
        raise SpecLoopError(
            "engineer-фрейм требует --traces-to <подписанный customer-бриф> и "
            "--approval-pr <номер brief-PR> (§11.4.1)"
        )
    if args.session:
        raise SpecLoopError(
            "--session для engineer запрещён: id сессии записан до вызова (§11.4.5)"
        )
    # Соседу уходит `--upstream <durable upstream.md>`; переносимая ссылка
    # итогового брифа — `upstream.md`. `upstream_blob` ставит preflight.
    return iv.InterviewSpec(
        "engineer", args.stakeholder, repo_slug, iv.UPSTREAM_NAME, None
    )


def _refusal_text(refusal: brief_provenance.Refusal) -> str:
    return refusal.detail if refusal.retry else f"{refusal.reason}: {refusal.detail}"


def engineer_preflight(
    path: str, approval_pr: int, repo_slug: str, ops
) -> iv.EngineerIntake:
    """§11.4.2: файл оператора читается ОДИН раз; всё — над буфером и фактами форджа.

    До run-id, до леджера, до вызова соседа. Отказ — `SpecLoopError`; при
    неустановленном факте форджа текст говорит «повторите», не «не одобрено».
    """
    try:
        buffer = Path(path).read_bytes()
    except OSError as exc:
        raise SpecLoopError(f"{path}: не читается ({exc})") from exc
    try:
        brief_input.check_customer_upstream(Path(path), buffer)
    except brief_input.BriefInputError as exc:
        raise SpecLoopError(f"upstream не годится: {exc}") from exc
    act = brief_provenance.read_act(ops, repo_slug, approval_pr)
    if isinstance(act, brief_provenance.Refusal):
        raise SpecLoopError(_refusal_text(act))
    text = buffer.decode("utf-8")
    for refusal in (
        brief_provenance.check_operator_brief(act, text),
        brief_provenance.check_policy(ops, act),
    ):
        if isinstance(refusal, brief_provenance.Refusal):
            raise SpecLoopError(_refusal_text(refusal))
    return iv.EngineerIntake(
        buffer=buffer,
        blob=blob_sha1_bytes(buffer),
        approval=act.as_record(),
        approval_pr=approval_pr,
        source_path=str(path),
    )


def find_runs(repo: str, subject: str) -> list[rs.RunState]:
    """Все прогоны с точными (repo, subject) среди леджеров RUNS_ROOT.

    Битый run.json — fail-closed: нечитаемый леджер мог бы быть искомым
    прогоном, и молчаливый пропуск открыл бы дубль-workstream.
    """
    matches: list[rs.RunState] = []
    broken: list[str] = []
    for run_id in rs.all_run_ids():
        try:
            state = rs.load(run_id)
        except Exception:  # noqa: BLE001 — any load failure = broken ledger
            raw = (rs.run_dir(run_id) / "run.json").read_text(encoding="utf-8")
            if not raw.strip():
                # Пустой run.json — штатный труп runner'а (падение между
                # _reserve_run_id и save; см. _next_verify_run_id) — не
                # повод глушить кнопку (minor терм. ревью #156).
                continue
            broken.append(run_id)
            continue
        if state.repo == repo and state.subject == subject:
            matches.append(state)
    if broken:
        raise SpecLoopError(
            "нечитаемые леджеры под RUNS_ROOT: "
            + ", ".join(broken)
            + " — почините или уберите их прежде, чем продолжать "
            "(битый леджер мог быть искомым прогоном); обойти можно "
            "явным --run-id"
        )
    return matches


def _remote_branch_pattern(subject: str, ws_id: str | None) -> tuple[str, re.Pattern]:
    """Префикс запроса и точная грамматика bundle-ветки восстановления."""
    if ws_id is not None:
        try:
            rs.validate_id_component(ws_id, label="ws_id")
        except ValueError as exc:
            raise SpecLoopError(str(exc)) from exc
        branch = f"spec/{ws_id}-behaviour"
        return branch, re.compile(rf"^{re.escape(branch)}$")
    slug = slug_from_subject(subject)
    prefix = f"spec/{slug}-"
    return prefix, re.compile(rf"^{re.escape(prefix)}(?P<started>\d{{8}})-behaviour$")


def recover_wave_run_from_github(
    *,
    subject: str,
    repo: str,
    repo_slug: str,
    target_dir: str,
    profile: str,
    author_backend: str,
    requested_ws_id: str | None,
    requested_bundle_dir: str | None,
    ops,
    acquire: Callable[[str], None],
) -> rs.RunState | None:
    """Восстановить леджер ВОЛНОВОГО прогона по candidate-PR (S13).

    `acquire(run_id)` — блокировка точки входа (§11.4.5): берётся сразу,
    как только `run_id` известен, до чтения существующего леджера и до
    записи восстановленного.

    Бандл-PR у волнового прогона нет; durable-факты — PR веток заявок
    `(W, K, A)` и их финализирующих форм по шаблону `patterns.env`.
    Последняя волна = максимальный `(W, K, A)` среди MERGED candidate;
    тело candidate обязано нести `run-id:` (иначе восстанавливать нечем);
    OPEN candidate/finalize — отказ «одобрение в полёте»; MERGED candidate
    без MERGED finalize — тоже в полёте; несколько MERGED с одним
    `(W, K, A)` — отказ с перечнем; ноль — `None` (новый прогон).

    Восстановленный леджер: `authoring=waves`, `wave = K + 1`, заявки волн
    ≤ K — `completed` по факту MERGED finalize-PR, `candidate-<w>` указывает
    на них; статус `waiting_human_merge` — `runner.resume` увидит
    завершённую заявку волны и сделает ровно один переход дальше.
    """
    if requested_ws_id is not None:
        try:
            rs.validate_id_component(requested_ws_id, label="ws_id")
        except ValueError as exc:
            raise SpecLoopError(str(exc)) from exc
    slug = slug_from_subject(subject) if requested_ws_id is None else ""
    prefix, grammar = _wave_branch_grammar(requested_ws_id, slug)
    try:
        discovered = ops.prs_by_head_prefix(repo_slug, prefix)
    except RuntimeError as exc:
        raise SpecLoopError(
            f"поиск candidate-PR волн для восстановления не удался: {exc}"
        ) from exc
    triples: dict[tuple[str, int, int, int], dict[str, list[dict]]] = {}
    for item in discovered:
        head = item.get("head")
        branch = head.get("ref") if isinstance(head, dict) else None
        if not isinstance(branch, str):
            raise SpecLoopError(f"GitHub вернул PR без head.ref: {item!r}")
        match = grammar.fullmatch(branch)
        if match is None:
            continue
        ws_id = match.group("ws_id")
        key = (
            ws_id,
            int(match.group("wave")),
            int(match.group("step")),
            int(match.group("attempt")),
        )
        kind = "final" if match.group("final") else "candidate"
        triples.setdefault(key, {"candidate": [], "final": []})[kind].append(item)
    if not triples:
        return None
    ws_ids = {key[0] for key in triples}
    if len(ws_ids) > 1:
        raise SpecLoopError(
            f"candidate-PR волн относятся к разным ws-id {sorted(ws_ids)!r}; "
            "задайте --ws-id"
        )
    facts_of: dict[int, dict] = {}

    def _facts(number: int) -> dict:
        if number not in facts_of:
            try:
                facts_of[number] = ops.pr_facts(repo_slug, number)
            except Exception as exc:
                raise SpecLoopError(f"факты PR #{number} недоступны: {exc}") from exc
        return facts_of[number]

    merged: dict[tuple[str, int, int, int], tuple[dict, dict]] = {}
    run_ids: set[str] = set()
    for key, prs in sorted(triples.items()):
        for item in prs["candidate"] + prs["final"]:
            number = item.get("number")
            if not isinstance(number, int):
                raise SpecLoopError(f"PR по ветке {item['head']['ref']!r} без number")
            if _facts(number).get("state") == "OPEN":
                raise SpecLoopError(
                    f"PR #{number} ({item['head']['ref']}) ещё OPEN — одобрение "
                    "волны в полёте; восстановление после мержа"
                )
        cands = [
            c for c in prs["candidate"] if _facts(c["number"]).get("state") == "MERGED"
        ]
        if not cands:
            continue
        if len(cands) > 1:
            raise SpecLoopError(
                f"несколько MERGED candidate-PR с одним (W, K, A)={key[1:]!r}: "
                f"{[c['number'] for c in cands]!r}; восстановите леджер вручную"
            )
        finals = [
            f for f in prs["final"] if _facts(f["number"]).get("state") == "MERGED"
        ]
        if not finals:
            raise SpecLoopError(
                f"candidate-PR #{cands[0]['number']} вмержен, а finalize-PR "
                f"волны (W, K, A)={key[1:]!r} не вмержен — одобрение в "
                "полёте; доведите finalize и повторите"
            )
        body_match = _WAVE_RUN_ID_RE.search(cands[0].get("body") or "")
        if body_match is None:
            raise SpecLoopError(
                f"candidate-PR #{cands[0]['number']} без `run-id:` в теле — "
                "восстановить нечем"
            )
        run_ids.add(body_match.group("run_id"))
        merged[key] = (cands[0], finals[-1])
    if not merged:
        return None
    if len(run_ids) != 1:
        raise SpecLoopError(
            f"candidate-PR волн несут разные run-id {sorted(run_ids)!r}; "
            "восстановите леджер вручную"
        )
    run_id = run_ids.pop()
    acquire(run_id)
    ws_id, _w, last_step, _a = max(merged)
    if run_id in rs.all_run_ids():
        raw = (rs.run_dir(run_id) / "run.json").read_text(encoding="utf-8")
        if raw.strip():
            existing = rs.load(run_id)
            if (existing.repo, existing.subject, existing.ws_id) != (
                repo,
                subject,
                ws_id,
            ):
                raise SpecLoopError(
                    f"run-id {run_id!r} из candidate-PR занят другим локальным "
                    "ledger; автоматическое восстановление запрещено"
                )
            return existing
    last_cand, _ = merged[max(merged)]
    base_ref = _facts(last_cand["number"]).get("baseRefName")
    if not isinstance(base_ref, str) or not base_ref:
        raise SpecLoopError(f"candidate-PR #{last_cand['number']} не несёт baseRefName")
    bundle_dir = requested_bundle_dir or f"workstreams/{ws_id}/spec"
    state = rs.new_run(
        subject=subject,
        repo=repo,
        repo_slug=repo_slug,
        ws_id=ws_id,
        target_dir=target_dir,
        bundle_dir=bundle_dir,
        profile=profile,
        run_id=run_id,
        merge_authority="human",
        author_backend=author_backend,
        authoring="waves",
        mode=df_config.load().mode,
    )
    state.wave = last_step + 1
    state.base_ref = base_ref
    for (_ws, wave, step, attempt), (cand, final) in merged.items():
        key = al.request_key(wave, step, attempt)
        state.ops[key] = {
            "status": al.STATUS_COMPLETED,
            "wave": wave,
            "step": step,
            "attempt": attempt,
            "nodes": [],
            "candidate_pr": cand["number"],
            "finalize_pr": final["number"],
            "recovered": "github",
        }
        state.ops[f"candidate-{step + 1}"] = {
            "status": "completed",
            "request": key,
            "candidate_pr": cand["number"],
        }
    state.status = "waiting_human_merge"
    state.ops["ledger-recovery"] = {
        "status": "completed",
        "source": "github",
        "kind": "waves",
        "last_candidate_pr": last_cand["number"],
        "profile": profile,
        "profile_source": "current-invocation-not-github",
    }
    rs.save(state)
    print(
        f"spec-loop: локальный ledger отсутствовал; восстановлен из "
        f"candidate-PR волн (последняя — #{last_cand['number']}, "
        f"волна {last_step + 1}), run-id={run_id}"
    )
    return state


def recover_run_from_github(
    *,
    subject: str,
    repo: str,
    repo_slug: str,
    target_dir: str,
    profile: str,
    author_backend: str,
    requested_ws_id: str | None,
    requested_bundle_dir: str | None,
    ops,
) -> rs.RunState | None:
    """Распознать бандл-PR прежнего пути и ОТКАЗАТЬ в его исполнении (S13).

    Функция была входом в прежний путь: строила новый леджер на границе
    ``waiting_human_merge``, чтобы раннер довёл прогон бандл-PR до конца.
    Исполнение удалено (решение владельца 2026-09-23), и вход закрыт —
    но закрыт ОТКАЗОМ, а не молчанием: бандл-PR исторических прогонов в
    фордже остаются, оператор может позвать `spec-loop` на таком репо, и
    внятное «путь удалён» полезнее, чем «прогон не найден».

    Распознавание сохранено целиком: соответствие ветки шаблону, единственность
    кандидата, связь title с subject, канонический ``run-id`` в теле. Всё это —
    диагностика, которая делает отказ адресным. Реконструкции нет: отказ
    наступает ДО создания леджера и любых записей.

    Возвращает ``None``, когда подходящего бандл-PR нет: вызывающий идёт
    дальше своим путём. Порядок у вызывающего — СНАЧАЛА волновое
    восстановление: исторический бандл-PR не должен своим присутствием
    заслонять живой волновой прогон.
    """
    prefix, pattern = _remote_branch_pattern(subject, requested_ws_id)
    try:
        discovered = ops.prs_by_head_prefix(repo_slug, prefix)
    except RuntimeError as exc:
        raise SpecLoopError(
            f"поиск bundle-PR для восстановления не удался: {exc}"
        ) from exc

    candidates: list[tuple[dict, str]] = []
    for item in discovered:
        head = item.get("head")
        branch = head.get("ref") if isinstance(head, dict) else None
        if not isinstance(branch, str):
            raise SpecLoopError(f"GitHub вернул PR без head.ref: {item!r}")
        match = pattern.fullmatch(branch)
        if match is None:
            continue
        ws_id = branch.removeprefix("spec/").removesuffix("-behaviour")
        candidates.append((item, ws_id))

    if not candidates:
        return None
    if len(candidates) > 1:
        rendered = ", ".join(
            f"#{item.get('number')} ({item['head']['ref']})"
            for item, _ws_id in candidates
        )
        distinct_ws_ids = {candidate_ws for _item, candidate_ws in candidates}
        hint = (
            "задайте --ws-id"
            if requested_ws_id is None and len(distinct_ws_ids) > 1
            else "одна head-ветка соответствует нескольким PR; "
            "восстановите ledger вручную"
        )
        raise SpecLoopError(
            f"несколько bundle-PR подходят для восстановления: {rendered}; {hint}"
        )

    item, ws_id = candidates[0]
    number = item.get("number")
    title = item.get("title")
    body = item.get("body")
    branch = item["head"]["ref"]
    if not isinstance(number, int):
        raise SpecLoopError(f"bundle-PR по ветке {branch!r} не несёт числовой number")
    expected_title = f"{subject} — behaviour bundle {ws_id}"
    if title != expected_title:
        raise SpecLoopError(
            f"bundle-PR #{number} по ветке {branch!r} несёт title "
            f"{title!r}, ожидался {expected_title!r}; связь с subject не "
            "доказана, новый workstream не создаётся"
        )
    body_match = _RUN_BODY_RE.fullmatch(body or "")
    if body_match is None:
        raise SpecLoopError(
            f"bundle-PR #{number} не несёт канонический run-id в body — "
            "идентичность прежнего прогона не восстановлена"
        )
    run_id = body_match.group("run_id")

    raise SpecLoopError(
        f"bundle-PR #{number} (ветка {branch!r}, run-id {run_id!r}) — "
        "прогон прежнего пути авторинга. Его исполнение удалено "
        "(решение владельца 2026-09-23, S13 спеки sequential-node-approval), "
        "и восстановление леджера по бандл-PR больше не поддерживается. "
        "Сам PR и его история в фордже не тронуты; читаются как прежде и "
        "прогоны в out/governance-runs. Новая работа идёт волнами "
        "(authoring=waves, дефолт с 2026-09-23)."
    )


# --- маршрутизация ----------------------------------------------------------


def _print_values(values: dict[str, object]) -> None:
    width = max(len(k) for k in values)
    for key, value in values.items():
        print(f"{key + ':':<{width + 1}} {value}")


#: Паузы волнового прогона, которые кнопка продолжает `runner.resume`:
#: человеческий мерж (`merge`) и два ожидания `review/v1` (§9.1) — approve
#: человека и решение по доставке агентом.
WAVE_PAUSES = ("waiting_human_merge", "waiting_human_approval", "waiting_delivery")


def _pause_message(state: rs.RunState) -> str:
    """Что ждёт кнопка на паузе волны (`WAVE_PAUSES`) — по модели авторинга."""
    total = bundle_dag.wave_count(bundle_dag.BUNDLE_DAG)
    if state.status == "waiting_human_approval":
        return (
            f"wave={state.wave}/{total}: ждём approve candidate-PR "
            f"#{runner.wave_candidate_pr(state)} ({state.repo_slug}) человеком из "
            "human_approvers по голове PR — это акт одобрения узлов волны "
            "(review/v1, §9.1); мержить не нужно, candidate доставляет агент; "
            "после approve повторите make spec-loop"
        )
    if state.status == "waiting_delivery":
        return (
            f"wave={state.wave}/{total}: approve есть, candidate-PR "
            f"#{runner.wave_candidate_pr(state)} ({state.repo_slug}) в доставке "
            "агентом — повторите make spec-loop (решение по доставке, finalize и "
            "следующая волна)"
        )
    if state.authoring != "waves":
        return (
            f"ждём мерж бандл-PR #{state.pr} ({state.repo_slug}) — "
            "после мержа повторите make spec-loop"
        )
    total = bundle_dag.wave_count(bundle_dag.BUNDLE_DAG)
    finalize = runner.wave_finalize_pr(state)
    candidate = runner.wave_candidate_pr(state)
    # Заведённый finalize-PR означает, что candidate УЖЕ влит человеком:
    # конверт подписи существует только поверх состоявшегося акта. Значит
    # ждут его, а не candidate, — и неважно, чем кончилась аттестация.
    # Прежнее условие смотрело на истинность `review_exit`, поэтому нулевой
    # код (аттестация прошла, а мерж отказал) читался как «finalize ещё
    # нет», и пауза звала мержить уже влитый candidate — живой волновой
    # прогон 2026-09-22, пять раз из пяти.
    if finalize is not None:
        return (
            f"wave={state.wave}/{total}: finalize-PR #{finalize} "
            f"({state.repo_slug}) остаётся человеку — после мержа повторите "
            "make spec-loop"
        )
    return (
        f"wave={state.wave}/{total}: ждём человеческий мерж candidate-PR "
        f"#{candidate} ({state.repo_slug}) — это акт одобрения узлов волны "
        "(§I12); после мержа повторите make spec-loop"
    )


_APPROVE_NODE_HINT = (
    "человеческая граница — одобрение узлов DAG (§I12): мерж бандл-PR "
    "одобрением не является, и штамповать узлы доставке больше нечем "
    "(в волновом режиме, --waves, узлы одобряются по ходу авторинга — "
    "candidate-PR каждой волны — и до этой границы прогон не доходит). "
    "По каждому долговому узлу из отказа выше, в топологическом порядке: "
    "`make behaviour-tasks ARGS='--run-id {run_id} --approve-node "
    "<node-id>'` → мерж candidate-PR ЧЕЛОВЕКОМ (это и есть акт) → "
    "повтор той же команды дописывает подпись. Когда DAG одобрен "
    "целиком — повторите `make spec-loop`"
)

_APPROVE_HINT = (
    "следующая человеческая граница — approve tasks-спеки: "
    "`{approve}` в репо-владельце (stage-профиль едет tasks-PR), затем "
    "`make behaviour-tasks ARGS='--run-id {run_id} --deliver-approve'`"
)


def _deliver_phase(state: rs.RunState, ops) -> int:
    """status == completed: идемпотентная доставка tasks-спеки мостом."""
    if state.mode == "test" and rs.op_status(state, "tasks-merge") == "completed":
        return _resume_test_chain(state, ops)
    try:
        pr = task_bridge.deliver_for_run(state, ops)
    except RuntimeError as exc:
        print(f"spec-loop: доставка tasks-спеки отказала: {exc}")
        # Подсказка про одобрение узлов — ТОЛЬКО на отказе гейта §I12.
        # Отказов у доставки много (грязное дерево, отклонённый PR,
        # уехавшая база), и общая подсказка уводила бы оператора
        # одобрять узлы там, где мешает совсем другое. Различитель —
        # маркер параграфа в самом сообщении: его ставит гейт и только он.
        if "§I12" in str(exc):
            print(_APPROVE_NODE_HINT.format(run_id=state.run_id))
        return 1
    print(f"tasks-спека доставлена: PR #{pr} ({state.repo_slug})")
    if state.mode == "test":
        return auto_tasks.run_chain(state, ops, pr)
    print(
        _APPROVE_HINT.format(
            run_id=state.run_id, approve=task_bridge.approve_command(state.ws_id)
        )
    )
    return 0


def _resume_test_chain(state: rs.RunState, ops) -> int:
    """test, tasks-PR уже вмержен: цепочка без повторной доставки.

    `deliver_for_run` после мержа tasks-PR не зовётся: её гард грязного
    дерева и pull ломали бы возобновление `tasks-approve` (штамп approve
    живёт в рабочем дереве незакоммиченным). Гейт допуска и pull она уже
    прошла на первом заходе.
    """
    pr = (state.ops.get("tasks-deliver") or {}).get("pr")
    if pr is None:
        print(
            "spec-loop (test): tasks-merge завершён, но в записи tasks-deliver "
            "нет номера PR — леджер неполон, разберите run.json вручную"
        )
        return 1
    return auto_tasks.run_chain(state, ops, pr)


def _report_interview_stop(state: rs.RunState) -> int:
    """Стоп стадии Need: как его чинить. Одна формулировка на все пути.

    Зовут и диспетчер (`_dispatch`), и start-путь `main`: до devtools#247
    второй уходил в `_report_state`, который советовал `behaviour-run
    resume` — а восстанавливать нечего, если `discovery start` вернул 1/2 и
    сессия не создана. Два похожих текста разъехались бы; здесь он один.

    Три случая различает состояние, а не догадка: файл findings существует
    ⇔ стоп ТЕКУЩЕГО захода — 10/11 (инвариант `runner.INTERVIEW_FINDINGS`).

    Сирота проверяется ПЕРВОЙ. До сведения двух текстов в одну функцию
    порядок держала структура кода: orphan-ветка `_dispatch` возвращалась
    до всякого взгляда на файл. Теперь он стал утверждением, и оно такое:
    пока сессии нет, «ответьте на findings» — совет в пустоту, отвечать
    некому.
    """
    session_id = (state.interview or {}).get("session_id")
    if session_id is None:
        print(
            "spec-loop: стадия Need без записанной сессии — "
            "присоедините её: повторите команду с --session <id>, "
            "либо новый прогон: --new-run --ws-id <fresh-id>"
        )
        return 1
    findings_path = rs.run_dir(state.run_id) / runner.INTERVIEW_FINDINGS
    if findings_path.exists():
        print(f"spec-loop: findings: {findings_path} — ответьте и повторите команду")
        return 1
    print(
        "spec-loop: стоп стадии Need: см. причину выше; "
        f"восстановите ту же сессию {shlex.quote(session_id)} "
        "и повторите либо --new-run --ws-id <fresh-id>"
    )
    return 1


def _report_state(state: rs.RunState) -> int:
    """Не-продолжаемые статусы: отчёт + подсказка, ненулевой RC.

    Перечня продолжаемых статусов здесь намеренно нет: он уже устарел молча
    один раз (E2 добавил `waiting_interview`/`stopped_interview`, а фраза
    осталась про два), и устареет снова. Продолжаемость решает `_dispatch`,
    сюда попадает то, что он не взял. Пауза просмотра этапа (#768) — не
    стоп: подсказка `dfl run` и код 0.
    """
    if state.status == runner.WAITING_OWNER_REVIEW:
        return _owner_review_wait(state)
    if state.mode == "test" and _test_resumable(state.status):
        # В test повтор кнопки продолжает этот статус (`_dispatch`) — звать
        # `make behaviour-run` незачем, у `dfl` его и нет.
        print(
            f"spec-loop (test): прогон {state.run_id!r} остановлен "
            f"({state.status!r}); findings: out/governance-runs/"
            f"{state.run_id}/ — после правки повторите dfl run (или make "
            "spec-loop)"
        )
        return 1
    print(
        f"spec-loop: прогон {state.run_id!r} в статусе {state.status!r} — "
        "кнопка его не продолжает; без скрытых ретраев."
    )
    hints = {
        "running": (
            "прогон, вероятно, оборван — продолжение: "
            f"make behaviour-run ARGS='resume --run-id {state.run_id}'"
        ),
        "merged_unverified": (
            "терминально; verification-run: "
            f"make behaviour-run ARGS='verify --run-id {state.run_id}'"
        ),
    }
    hint = hints.get(state.status)
    if hint is None and state.status.startswith("stopped_"):
        hint = (
            f"findings: out/governance-runs/{state.run_id}/ — после правки "
            f"make behaviour-run ARGS='resume --run-id {state.run_id}'"
        )
    if hint:
        print(f"spec-loop: {hint}")
    return 1


def _brief_ready(state: rs.RunState) -> int:
    """`brief_ready` (§11.2): терминальный; печать следующего шага, код 0."""
    print(
        "spec-loop: бриф готов (brief_ready) — следующий шаг: "
        f"make brief-propose RUN={state.run_id}"
    )
    return 0


def _owner_review_wait(state: rs.RunState) -> int:
    """Пауза просмотра этапа (#768): кнопка не продолжает, ждёт `dfl`."""
    print(
        f"spec-loop: прогон {state.run_id!r} (волна {state.wave}) ждёт "
        "просмотра этапа: dfl run"
    )
    return 0


def _dispatch(state: rs.RunState, ops, lock: run_lock.RunLock) -> int:
    """Действие по фактическому статусу найденного прогона.

    Пауза просмотра (`WAITING_OWNER_REVIEW`) продолжается только после
    записи `dfl` «пауза пройдена»; до неё — подсказка и код 0."""
    rs.require_mode(state)
    if state.status == "brief_ready":
        return _brief_ready(state)
    if state.status == runner.WAITING_OWNER_REVIEW:
        if not runner.review_pause_passed(state):
            return _owner_review_wait(state)
        return _after_resume(runner.resume(state.run_id, ops, lock=lock), ops)
    if state.status in WAVE_PAUSES:
        after = runner.resume(state.run_id, ops, lock=lock)
        if after.status in WAVE_PAUSES:
            print(_pause_message(after))
            return 0
        if after.status == "completed":
            return _deliver_phase(after, ops)
        return _report_state(after)
    if state.status in ("waiting_interview", "stopped_interview"):
        if (
            state.interview
            and state.interview.get("frame") != "engineer"
            and state.interview.get("session_id") is None
        ):
            # Сирота — координаты стадии Need без записанной сессии.
            # `runner.resume` тоже отказался бы звать discovery, но кнопка
            # проверяет это САМА и не делает вызов вовсе (ruling 2, Task 10):
            # диагностика orphan-состояния не должна зависеть от того,
            # дошёл ли вызов до runner.
            return _report_interview_stop(state)
        return _after_resume(runner.resume(state.run_id, ops, lock=lock), ops)
    if state.mode == "test" and _test_resumable(state.status):
        # У `dfl` нет `make behaviour-run resume` (живой прогон на Linux
        # 11.11): в test повторный запуск кнопки — явное продолжение.
        # `running` под НАШИМ замком = процесс оборван; `stopped_*` —
        # `runner.resume` сам сверяет и сбрасывает шаг стопа. В strict
        # остаётся «без скрытых ретраев» — продолжение руками.
        reason = _stop_reason(state)
        if runner.is_config_surface_stop(reason):
            # Стоп трипвайра: следующий снимок «до» уже включит подсадку,
            # повтор кнопки снял бы стоп молча (ревью #729). Только руками.
            print(
                f"spec-loop (test): прогон {state.run_id!r} остановлен "
                f"трипвайром — сам не продолжаю.\n{reason}\nПроверьте названные "
                "файлы; продолжить после проверки: make -C "
                f"{shlex.quote(str(DEVTOOLS_ROOT))} behaviour-run "
                f"ARGS='resume --run-id {state.run_id}'"
            )
            return 1
        print(
            f"spec-loop (test): прогон {state.run_id!r} в статусе "
            f"{state.status!r} (оборван или остановлен) — продолжаю"
        )
        if reason:
            print(f"причина прошлой остановки: {reason}")
        return _after_resume(runner.resume(state.run_id, ops, lock=lock), ops)
    if state.status == "completed":
        return _deliver_phase(state, ops)
    return _report_state(state)


def _stop_reason(state: rs.RunState) -> str:
    """Текст `stop-reason.txt` прогона (пусто — файла нет)."""
    path = rs.run_dir(state.run_id) / "stop-reason.txt"
    if not state.status.startswith("stopped_") or not path.is_file():
        return ""
    return path.read_text(encoding="utf-8").strip()


def _test_resumable(status: str) -> bool:
    """test: статусы, которые повтор кнопки продолжает через `runner.resume`.

    `merged_unverified` терминален (resume отказывает), `brief_ready`,
    паузы волны и интервью разобраны в `_dispatch` раньше."""
    return status == "running" or status.startswith("stopped_")


def _after_resume(after: rs.RunState, ops) -> int:
    """Код кнопки по статусу, в котором остановился `runner.resume`."""
    if after.status == "brief_ready":
        return _brief_ready(after)
    if after.status == "waiting_interview":
        return 0
    if after.status == "stopped_interview":
        return _report_interview_stop(after)
    if after.status in WAVE_PAUSES:
        print(_pause_message(after))
        return 0
    if after.status == "completed":
        return _deliver_phase(after, ops)
    return _report_state(after)


def _review_pause(value: str) -> tuple[str, ...]:
    """`--review-pause a,b` → этапы enterprise-пути; неизвестное имя —
    `SpecLoopError` (тот же текст, что у `runner.validate_review_pause`)."""
    names = tuple(name.strip() for name in value.split(",") if name.strip())
    try:
        runner.validate_review_pause(names)
    except ValueError as exc:
        raise SpecLoopError(str(exc)) from exc
    return names


def main(argv: list[str] | None = None) -> int:
    """CLI кнопки: `--subject` + `--repo`, остальное выводится."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subject", required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--ws-id", help="override деривации slug+дата")
    parser.add_argument("--run-id", help="явный выбор при неоднозначности")
    parser.add_argument("--bundle-dir", help="дефолт workstreams/<ws-id>/spec")
    parser.add_argument(
        "--brief", help="gate-passed discovery-brief для нового прогона"
    )
    parser.add_argument(
        "--need",
        action="store_true",
        help="стадия Need: интервью discovery из прогона (E2)",
    )
    parser.add_argument("--frame", choices=["customer", "engineer"])
    parser.add_argument(
        "--stakeholder", help="роль реального стейкхолдера (декларация)"
    )
    parser.add_argument(
        "--traces-to", help="engineer: подписанный customer-бриф (файл оператора)"
    )
    parser.add_argument(
        "--approval-pr",
        type=int,
        default=None,
        help="engineer: номер brief-PR — акта одобрения upstream (§11.4.1)",
    )
    parser.add_argument("--session", help="recovery: присоединить сессию discovery")
    parser.add_argument(
        "--brief-only",
        action="store_true",
        help="customer: после брифа — терминальный brief_ready, без S1 (§11.2)",
    )
    parser.add_argument(
        "--new-run",
        action="store_true",
        help="новый прогон при существующем (только до S1), требует --ws-id",
    )
    parser.add_argument("--profile", default="profiles/team-exp.yaml")
    parser.add_argument("--author-backend", choices=["codex", "disp"], default="codex")
    parser.add_argument("--target-dir", help="override деривации из манифеста")
    parser.add_argument(
        "--waves",
        action="store_true",
        help="волновой авторинг — ДЕФОЛТ с 2026-09-23 (S13, две живых "
        "приёмки). Флаг принимается и дальше: он в доках, Makefile и "
        "операторских скриптах, и отказ по нему стоил бы больше, чем no-op",
    )
    parser.add_argument(
        "--legacy",
        action="store_true",
        help="УДАЛЁН (S13, решение владельца 2026-09-23). Флаг принимается "
        "парсером и отказывает с причиной: оператор обязан прочитать "
        "«путь удалён», а не `unrecognized arguments`",
    )
    parser.add_argument(
        "--code",
        help="код воркстрима ^[A-Z]{2,6}$ — charter схемы 2 (спека оракула "
        "§1.1); задаётся вместе с --plan-item",
    )
    parser.add_argument(
        "--plan-item",
        help="пункт плана todo://<repo>/<id> — charter схемы 2; вместе с --code",
    )
    parser.add_argument(
        "--review-pause",
        default="",
        help="этапы с паузой на просмотр владельцем через запятую (#768) — "
        "только для нового прогона; ставит dfl run --review",
    )
    # --merge-authority НАМЕРЕННО отсутствует: кнопка всегда передаёт
    # "human" (решение владельца 2026-09-07) — argparse отвергнет попытку.
    args = parser.parse_args(argv)
    oracle_error = _oracle_args_error(args.code, args.plan_item)
    if oracle_error is not None:
        # Отказ ДО любых побочных эффектов — как у --legacy ниже.
        print(f"spec-loop: {oracle_error}")
        return 1
    try:
        # Опечатка в этапе — отказ ДО любых побочных эффектов (#778).
        _review_pause(args.review_pause)
    except SpecLoopError as exc:
        print(f"spec-loop: {exc}")
        return 1
    if args.legacy:
        # Отказ ДО любых побочных эффектов: ни леджера, ни git, ни
        # evidence. Тот же текст, что у стража `resume` (S13, спека §4):
        # что удалено, когда, чьим решением и что делать вместо.
        print(
            "--legacy: прежний путь авторинга удалён из исполнения "
            "(решение владельца 2026-09-23, S13 спеки "
            "sequential-node-approval). Исторические прогоны читаются как "
            "прежде — status, консоль, WS-lock. Новая работа идёт волнами "
            "(authoring=waves, дефолт с 2026-09-23); флаг --waves "
            "принимается и ничего не меняет.",
            file=sys.stderr,
        )
        return 2

    locks = contextlib.ExitStack()
    held: dict[str, run_lock.RunLock] = {}

    def acquire(run_id: str) -> None:
        """Блокировка прогона на входе (§11.4.5); повторный вызов — no-op."""
        if run_id not in held:
            held[run_id] = locks.enter_context(run_lock.run_lock(run_id))

    def hold(run_id: str) -> rs.RunState:
        """Блокировка и свежее состояние под ней.

        Поиск кандидатов (`find_runs`) читает леджеры без блокировки — иначе
        не узнать, какие брать; КАЖДЫЙ найденный прогон затем блокируется и
        перечитывается, и все решения по его статусу и координатам идут
        только по этому перечитанному `run.json`.
        """
        acquire(run_id)
        return rs.load(run_id)

    try:
        # Intake обязан завершиться до генерации run-id, GitHub-вызовов и
        # любых runner effects. В ledger уйдёт descriptor, не этот Path.
        # Порядок намеренный (контроллер, Task 9): entry раньше —
        # build_interview_spec нужен repo_slug; она же раньше supplied_brief
        # — взаимоисключение --need/--brief проверяется по аргументам ДО
        # чтения файла брифа (иначе несуществующий путь отказал бы чтением
        # файла, а не preflight-правилом).
        entry = resolve_repo_entry(
            _read_manifest(),
            args.repo,
            _read_targets(),
            user=lambda: _user_target(args.repo),
        )
        if entry.source == "acceptance":
            print(f"spec-loop: цель {entry.repo_slug} — из списка целей приёмки")
        if entry.source == "user":
            print(f"spec-loop: цель {entry.repo_slug} — из списка целей пользователя")
        interview_spec = build_interview_spec(args, entry.repo_slug)
        supplied_brief = (
            brief_input.inspect_brief(Path(args.brief)) if args.brief else None
        )
        if args.run_id:
            state = hold(args.run_id)
            if (state.repo, state.subject) != (args.repo, args.subject):
                print(
                    f"spec-loop: run {args.run_id!r} несёт "
                    f"(repo={state.repo!r}, subject={state.subject!r}), "
                    f"задано (repo={args.repo!r}, "
                    f"subject={args.subject!r}) — отказ"
                )
                return 1
            matches: list[rs.RunState] = [state]
        else:
            matches = [hold(st.run_id) for st in find_runs(args.repo, args.subject)]

        if args.new_run:
            # --new-run отменяет гвард неоднозначности «--run-id» ниже:
            # запросили новый прогон явно, а старые (сколько бы их ни
            # было) остаются нетронутыми — но только пока НИ ОДИН не
            # прошёл дальше S1 (waiting_interview/stopped_interview).
            # Прогон, достигший S1, уже произвёл бандл-PR/эффекты — молча
            # плодить рядом с ним второй workstream с тем же (repo,
            # subject) запрещено (ruling 4, controller Task 10).
            past_s1 = [
                st
                for st in matches
                if st.status
                not in ("waiting_interview", "stopped_interview", "brief_ready")
            ]
            if past_s1:
                raise SpecLoopError(
                    "--new-run запрещён: прогон(ы) с этими (repo, subject) "
                    "уже достигли S1: "
                    + ", ".join(f"--run-id {st.run_id} [{st.status}]" for st in past_s1)
                )
            for st in matches:
                print(
                    f"spec-loop: прежний прогон {st.run_id} остаётся "
                    f"({st.status}), сессия discovery: "
                    f"{(st.interview or {}).get('session_id')}"
                )
            state = None
        else:
            if len(matches) > 1:
                print(
                    "spec-loop: несколько прогонов с этими (repo, subject) "
                    "— выберите явно через --run-id:"
                )
                for st in matches:
                    print(f"  --run-id {st.run_id}  [{st.status}] ws={st.ws_id}")
                return 1
            state = matches[0] if matches else None

        if state is not None and supplied_brief is not None:
            if state.brief != supplied_brief.as_state():
                raise SpecLoopError(
                    "--brief не совпадает с discovery source этого "
                    "прогона; прогон с этими (repo, subject) уже есть — "
                    "продолжите его без --brief либо выберите --run-id; "
                    "новый прогон с тем же subject без --need невозможен, "
                    "уберите или переименуйте леджер вручную"
                )
        target_dir = (
            state.target_dir
            if state is not None
            else args.target_dir or _default_target_dir(entry)
        )
        self_check_slug = state.repo_slug if state is not None else entry.repo_slug
        origin_slug = repo_slug_from_url(_origin_url(target_dir))
        if origin_slug != self_check_slug:
            raise SpecLoopError(
                f"origin целевого чекаута {target_dir!r} = "
                f"{origin_slug!r}, манифест/леджер ждёт "
                f"{self_check_slug!r} — расхождение origin"
                + _acceptance_origin_hint(entry, state)
            )

        ops = _real_ops()
        recovered = False
        if state is None and args.run_id is None:
            # ПОРЯДОК ЗНАЧИМ (S13): сперва волновое восстановление.
            # Исторический бандл-PR прежнего пути не должен своим
            # присутствием заслонять живой волновой прогон — раньше
            # legacy-ветка шла первой и отказ по ней наступал бы до того,
            # как кто-то вообще посмотрел на candidate-PR волн.
            state = recover_wave_run_from_github(
                subject=args.subject,
                repo=args.repo,
                repo_slug=entry.repo_slug,
                target_dir=target_dir,
                profile=args.profile,
                author_backend=args.author_backend,
                requested_ws_id=args.ws_id,
                requested_bundle_dir=args.bundle_dir,
                ops=ops,
                acquire=acquire,
            )
            if state is None:
                # Волнового кандидата нет. Если найдётся бандл-PR прежнего
                # пути — отказ с названной причиной ДО создания леджера;
                # если и его нет, функция вернёт None и пойдёт новый прогон.
                recover_run_from_github(
                    subject=args.subject,
                    repo=args.repo,
                    repo_slug=entry.repo_slug,
                    target_dir=target_dir,
                    profile=args.profile,
                    author_backend=args.author_backend,
                    requested_ws_id=args.ws_id,
                    requested_bundle_dir=args.bundle_dir,
                    ops=ops,
                )
            recovered = state is not None
            if state is not None:
                state = hold(state.run_id)
        if state is not None and args.review_pause:
            raise SpecLoopError(
                "--review-pause задаётся только новому прогону: этапы с паузой "
                f"прогона {state.run_id} зафиксированы стартом "
                f"({', '.join(state.review_pause) or 'без пауз'}) — уберите "
                "--review-pause"
            )
        if recovered and supplied_brief is not None:
            raise SpecLoopError(
                "восстановленный из GitHub прогон не принимает --brief "
                "задним числом; прогон с этими (repo, subject) уже есть "
                "— продолжите его без --brief либо выберите --run-id; "
                "новый прогон с тем же subject без --need невозможен, "
                "уберите или переименуйте леджер вручную"
            )
        if state is not None and interview_spec is not None:
            if state.interview is None:
                raise SpecLoopError(
                    "у прогона нет стадии Need (создан через --brief/legacy "
                    "или восстановлен из GitHub) — новый: --need … "
                    "--new-run --ws-id <fresh-id>"
                )
            recorded = iv.InterviewSpec.from_state(state.interview)
            if (
                recorded.frame,
                recorded.stakeholder_role,
                recorded.traces_to,
                recorded.brief_only,
            ) != (
                interview_spec.frame,
                interview_spec.stakeholder_role,
                interview_spec.traces_to,
                interview_spec.brief_only,
            ):
                raise SpecLoopError(
                    "координаты интервью зафиксированы стартом "
                    f"(frame={recorded.frame}, "
                    f"stakeholder={recorded.stakeholder_role!r}, "
                    f"traces_to={recorded.traces_to!r}, "
                    f"brief_only={recorded.brief_only}) — сменить их: "
                    "--new-run --ws-id"
                )
            if state.interview.get("approval_pr") != args.approval_pr:
                raise SpecLoopError(
                    "brief-PR акта зафиксирован стартом (--approval-pr "
                    f"{state.interview.get('approval_pr')}) — сменить: "
                    "--new-run --ws-id"
                )

        if args.session:
            # Позиция намеренная (ruling 3, controller Task 10): ПОСЛЕ
            # ops = _real_ops() и после recover_run_from_github — state
            # уже окончателен — и ДО таблицы разрешённых значений/
            # _dispatch, чтобы они увидели уже присоединённую сессию.
            if state is None:
                raise SpecLoopError(
                    "--session присоединяет сессию к существующему "
                    "прогону, а прогон с этими (repo, subject) не найден"
                )
            try:
                state = runner.attach_session(
                    state.run_id, args.session, ops, lock=held[state.run_id]
                )
            except ValueError as exc:
                raise SpecLoopError(str(exc)) from exc

        if state is not None:
            values = {
                "subject": state.subject,
                "repo": state.repo,
                "repo-slug": state.repo_slug,
                "ws-id": state.ws_id,
                "run-id": state.run_id,
                "target-dir": state.target_dir,
                "bundle-dir": state.bundle_dir,
                "profile": state.profile,
                "brief-frame": (state.brief.get("frame") if state.brief else "нет"),
                "brief-source": (
                    state.brief.get("source_paths") if state.brief else "нет"
                ),
                "need-frame": (
                    state.interview.get("frame") if state.interview else "нет"
                ),
                "stakeholder": (
                    state.interview.get("stakeholder_role")
                    if state.interview
                    else "нет"
                ),
                "действие": f"продолжение ({state.status})",
            }
            _print_values(values)
            return _dispatch(state, ops, held[state.run_id])
        engineer_intake = None
        if interview_spec is not None and interview_spec.frame == "engineer":
            # §11.4.2: до run-id, до леджера, до вызова соседа.
            engineer_intake = engineer_preflight(
                args.traces_to, args.approval_pr, entry.repo_slug, ops
            )
            interview_spec = replace(interview_spec, upstream_blob=engineer_intake.blob)
        ws_id = args.ws_id or ws_id_for(args.subject, date.today())
        rs.validate_id_component(ws_id, label="ws_id")
        collisions = []
        for rid in rs.all_run_ids():
            try:
                if rs.load(rid).ws_id == ws_id:
                    collisions.append(rid)
            except Exception:  # noqa: BLE001, S112
                # Нечитаемые леджеры уже отвергнуты/пропущены
                # find_runs выше (пустые трупы runner'а — штатны).
                continue
        if collisions:
            raise SpecLoopError(
                f"ws-id {ws_id!r} уже занят прогонами "
                f"{collisions!r} с другой парой (repo, subject) — "
                "задайте --ws-id"
            )
        # run-id материализуется ДО таблицы разрешённых значений.
        run_id = f"{ws_id}-{os.urandom(3).hex()}"
        bundle_dir = args.bundle_dir or f"workstreams/{ws_id}/spec"
        values = {
            "subject": args.subject,
            "repo": args.repo,
            "repo-slug": entry.repo_slug,
            "ws-id": ws_id,
            "run-id": run_id,
            "target-dir": target_dir,
            "bundle-dir": bundle_dir,
            "profile": args.profile,
            "brief-frame": (supplied_brief.frame if supplied_brief else "нет"),
            "brief-source": (
                list(supplied_brief.source_paths) if supplied_brief else "нет"
            ),
            "need-frame": (interview_spec.frame if interview_spec else "нет"),
            "stakeholder": (
                interview_spec.stakeholder_role if interview_spec else "нет"
            ),
            "merge-authority": "human (жёстко, без override)",
            "authoring": "legacy" if args.legacy else "waves",
            "действие": "start (новый прогон)",
        }
        _print_values(values)
        acquire(run_id)
        started = runner.start(
            subject=args.subject,
            repo=args.repo,
            repo_slug=entry.repo_slug,
            ws_id=ws_id,
            target_dir=target_dir,
            bundle_dir=bundle_dir,
            profile=args.profile,
            run_id=run_id,
            ops=ops,
            merge_authority="human",
            author_backend=args.author_backend,
            brief_source=supplied_brief,
            interview_spec=interview_spec,
            engineer_intake=engineer_intake,
            authoring="legacy" if args.legacy else "waves",
            code=args.code,
            plan_item=args.plan_item,
            lock=held[run_id],
            review_pause=_review_pause(args.review_pause),
        )
        print(f"статус прогона: {started.status}")
        if started.status == "waiting_interview":
            if not runner.interview_hints_quiet():
                print(
                    "интервью начато — ответьте стейкхолдеру вне spec-loop и "
                    f"повторите: make spec-loop … ARGS='--need … --run-id "
                    f"{started.run_id}'"
                )
            return 0
        if started.status in WAVE_PAUSES:
            print(_pause_message(started))
            return 0
        if started.status == "brief_ready":
            return _brief_ready(started)
        if started.status == "completed":
            return _deliver_phase(started, ops)
        if started.status == "stopped_interview":
            # `discovery start` вернул 1/2 — сессии может не быть вовсе.
            # Подсказка — та же, что у диспетчера (devtools#247).
            return _report_interview_stop(started)
        return _report_state(started)
    except (SpecLoopError, brief_input.BriefInputError, FileNotFoundError) as exc:
        print(f"spec-loop: {exc}")
        return 1
    except df_config.ConfigError as exc:
        print(f"spec-loop: конфиг DarkFactory: {exc}")
        return 2
    except rs.ModeMismatchError as exc:
        print(f"spec-loop: {exc}")
        return 2
    except run_lock.LockBusy as exc:
        print(f"spec-loop: {exc}")
        return 1
    except halt_gate.HaltedError as exc:
        # Штатный отказ стоп-крана (devtools#576): `runner.start/verify/reopen`
        # бросают его до резервирования run-id, прогона нет. Коды — как у
        # `runner.main` и merge-pr.sh: 6 стоп действует, 2 стоп не прочитан.
        print(f"spec-loop: {exc}")
        return exc.exit_code
    finally:
        locks.close()


if __name__ == "__main__":
    raise SystemExit(main())
