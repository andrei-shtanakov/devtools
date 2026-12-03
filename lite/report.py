"""`dfl report`: отчёт о последнем сбое `dfl` для разработчиков DarkFactory.

Отчёт собирается из записи сбоя (`lite.failure_log`) и состояния машины,
очищается (домашний каталог, токены) и уходит публичным issue в
репо devtools, из которого установлен `dfl` (его `origin`), — после показа и
подтверждения коллегой. Спека
`docs/superpowers/specs/2026-11-12-dfl-report-design.md`.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from governance import df_config
from governance import run_state as rs
from governance.user_targets import TargetsError, slug_from_url
from lite.failure_log import FailureRecord
from lite.failure_log import load as load_record
from lite.i18n import t
from lite.install import InstallError, load_components
from lite.output import refusal
from lite.runlog import EXIT_PREFIX, PASSTHROUGH_LEVEL, read_log
from lite.term_input import read_line

BODY_LIMIT = 65_536
LOG_TAIL_LINES = 200
TRACEBACK_START = "Traceback (most recent call last):"
TITLE_CAUSE = 80
DEVTOOLS = Path(__file__).resolve().parent.parent
HIDDEN = "<скрыто>"

_TOKENS = (
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"sk-ant-[A-Za-z0-9_-]{10,}"),
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"xox[abp]-[A-Za-z0-9-]+"),
    re.compile(r"glpat-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+"),
)
# Блок приватного ключа — многострочный: скрывается целиком, вместе с
# оборванным хвостом (начало без конца) и началом вне хвоста (конец без начала).
_PEM_BLOCK = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?"
    r"(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)",
    re.DOTALL,
)
_PEM_HEADLESS = re.compile(r"\A.*?-----END [A-Z0-9 ]*PRIVATE KEY-----", re.DOTALL)
# Значение после префикса: группа 1 остаётся, остальное — `<скрыто>`.
# После ключа и схемы авторизации скрывается всё до конца строки: значение
# бывает из нескольких слов (`Authorization: token abc`, `password=a b`);
# лишнее скрытие безопаснее утечки в публичное issue.
_PREFIXED = (
    re.compile(r"(?i)(\b(?:Bearer|Basic)\s+).*"),
    re.compile(r"([a-z][a-z0-9+.-]*://)[^/\s]*@"),  # userinfo URL до последнего @
    re.compile(
        r"(?i)([\"']?\w*(?:token|secret|passw(?:or)?d|api[_-]?key|auth)\w*[\"']?"
        r"\s*[=:]\s*).*"
    ),
)

_NORMALIZE = (
    (re.compile(r"https?://\S+"), "<url>"),
    (re.compile(r"'[^']*'|\"[^\"]*\""), "<q>"),
    (re.compile(r"(?:~|(?<![\w.])/)[^\s:'\"]*"), "<path>"),
    # SHA и суффиксы run_id: hex-слово от 6 знаков, в котором есть цифра
    (re.compile(r"\b(?=[0-9a-f]*\d)[0-9a-f]{6,40}\b"), "<sha>"),
    (re.compile(r"#?\d+"), "<n>"),
)
_TOOLS = ("claude", "gh", "uv", "git")


@dataclass(frozen=True)
class Facts:
    """Состояние машины для отчёта: прогоны, версии, конфиг."""

    runs: list[dict[str, str]] = field(default_factory=list)
    versions: dict[str, str] = field(default_factory=dict)
    config: str = ""


@dataclass(frozen=True)
class Report:
    """Готовый к отправке отчёт: заголовок, тело и отпечаток."""

    title: str
    body: str
    fp: str


def normalize(text: str) -> str:
    """Причина без изменчивых частей (URL, кавычки, пути, SHA, числа)."""
    for pattern, placeholder in _NORMALIZE:
        text = pattern.sub(placeholder, text)
    return " ".join(text.split())


def fingerprint(rec: FailureRecord, last_op: str) -> str:
    """12 hex sha256 от команды, последней операции прогона и причины."""
    key = "\n".join([rec.command, last_op or "dfl", normalize(rec.cause)])
    return hashlib.sha256(key.encode()).hexdigest()[:12]


def redact(text: str, home: Path) -> str:
    """Домашний каталог → `~`, токены и блоки приватных ключей → `<скрыто>`."""
    hidden = t(HIDDEN)
    text = _PEM_HEADLESS.sub(hidden, _PEM_BLOCK.sub(hidden, text))
    home_str = str(home).rstrip("/")
    if home_str:
        text = re.sub(re.escape(home_str) + r"(?=/|\b|$)", "~", text)
    for pattern in _TOKENS:
        text = pattern.sub(hidden, text)
    for pattern in _PREFIXED:
        text = pattern.sub(lambda m: m.group(1) + hidden + _at(m), text)
    return text


def _at(match: re.Match[str]) -> str:
    """Для userinfo URL `@` входит в совпадение — вернуть его."""
    return "@" if match.group(0).endswith("@") else ""


def tail_lines(rec: FailureRecord, *, with_log: bool = False) -> list[str]:
    """Хвост вывода для отчёта: по умолчанию — из записи сбоя (вывод `dfl` и
    раннера, без дочерних процессов); с `with_log` — из лога вызова.

    Лог берётся только по `with_log` (решение владельца: вывод потомков в
    публичный отчёт — только явно), если он указан, читается и уровень ниже 3
    (на уровне 3 раннер шёл на экран и в лог не попал). Строки `# …`
    заголовка и код выхода отбрасываются. Traceback краха печатает `cli` уже
    после закрытия лога — он добавляется из хвоста записи."""
    if not with_log or not has_log_tail(rec):
        return rec.output_tail
    try:
        text = read_log(Path(rec.log_path))
    except OSError:
        return rec.output_tail
    lines = _strip_meta(text.splitlines())
    if not lines:
        return rec.output_tail  # вывод команды мимо лога (лог без тела)
    return lines[-LOG_TAIL_LINES:] + _traceback(rec.output_tail)


def has_log_tail(rec: FailureRecord) -> bool:
    """Есть ли у записи лог с выводом раннера (уровень ниже 3)."""
    return bool(rec.log_path) and rec.verbosity < PASSTHROUGH_LEVEL


def _strip_meta(lines: list[str]) -> list[str]:
    """Без первой строки-заголовка `# …` и последней `# код выхода: N`."""
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    if lines and lines[-1].startswith(EXIT_PREFIX):
        lines = lines[:-1]
    return lines


def _traceback(lines: list[str]) -> list[str]:
    for i, line in enumerate(lines):
        if line.startswith(TRACEBACK_START):
            return lines[i:]
    return []


def collect_facts(rec: FailureRecord) -> Facts:
    """Прогоны из записи, версии и конфиг; недоступное — строкой, не исключением."""
    return Facts(
        runs=[_run_facts(r, rec.runs_note) for r in rec.run_ids],
        versions=_versions(),
        config=_config_line(),
    )


def build(rec: FailureRecord, facts: Facts, *, with_log: bool = False) -> Report:
    """Заголовок и Markdown-тело отчёта (очищенные), с отпечатком."""
    # Операция — только прогона, изменённого вызовом: у прогона «вызов его не
    # менял» она к сбою не относится и ломала бы склейку повторов.
    changed = facts.runs and not rec.runs_note
    last_op = facts.runs[0].get("last_op_name", "") if changed else ""
    fp = fingerprint(rec, last_op)
    home = Path.home()
    cause = _inert(redact(rec.cause, home))
    title = f"[dfl-report] {rec.command}: {cause[:TITLE_CAUSE]} (fp {fp})"
    # хвост очищается целиком: блок приватного ключа занимает несколько строк
    tail = redact("\n".join(tail_lines(rec, with_log=with_log)), home).splitlines()
    head = redact(_head(rec, facts), home)
    foot = redact(_foot(facts), home) + f"\n\nfp {fp}\n"
    body = _fit(head, tail, foot)
    return Report(title=title, body=body, fp=fp)


def _head(rec: FailureRecord, facts: Facts) -> str:
    lines = [
        t("**Команда:** `dfl {argv}` — код {code}, {time}, репо `{repo}`").format(
            argv=" ".join(rec.argv),
            code=rec.exit_code,
            time=rec.time,
            repo=rec.cwd_repo or t("неизвестно"),
        ),
        t("**Причина:** {cause}").format(cause=_code(rec.cause)),
        "",
        t("## Где остановилось"),
        "",
    ]
    if not facts.runs:
        lines.append(t("прогонов нет"))
    for run in facts.runs:
        lines.append(
            t(
                "- `{run_id}`: status `{status}`, wave {wave}, "
                "последняя операция `{last_op}`, PR {pr}"
            ).format(
                run_id=run["run_id"],
                status=run["status"],
                wave=run["wave"],
                last_op=run["last_op"],
                pr=run["pr"],
            )
            + (f" ({run['note']})" if run["note"] else "")
        )
        if run["stop_reason"]:
            lines.append(f"  - stop-reason: {_code(run['stop_reason'])}")
    return "\n".join(lines)


def _foot(facts: Facts) -> str:
    lines = [t("## Версии"), ""]
    lines += [f"- {k}: {v}" for k, v in facts.versions.items()]
    lines += ["", t("## Конфиг"), "", facts.config]
    return "\n".join(lines)


_ZWSP = "\u200b"


def _inert(text: str) -> str:
    """Заголовок: `@имя` и `#N` не упоминают и не ссылаются (нулевой пробел)."""
    return re.sub(r"([@#])(?=\w)", lambda m: m.group(1) + _ZWSP, text)


def _code(text: str) -> str:
    """Встроенный код Markdown: внутри `@`/`#N` инертны; обратные кавычки → `'`."""
    return f"`{text.replace('`', "'")}`" if text else "—"


def _longest_backticks(lines: list[str]) -> int:
    runs = (len(m) for line in lines for m in re.findall(r"`+", line))
    return max(runs, default=0)


def _fit(head: str, tail: list[str], foot: str) -> str:
    """Собрать тело; не влезает в `BODY_LIMIT` — срезать начало хвоста."""
    fence = "`" * max(3, _longest_backticks(tail) + 1)
    dropped = 0
    while True:
        note = t("… (обрезано {n} строк)\n").format(n=dropped) if dropped else ""
        out = (
            f"{head}\n\n{t('## Вывод')}\n\n{fence}\n{note}"
            + "\n".join(tail[dropped:])
            + f"\n{fence}\n\n{foot}"
        )
        if len(out) <= BODY_LIMIT or dropped >= len(tail):
            return out[:BODY_LIMIT]
        dropped += max(1, (len(out) - BODY_LIMIT) // 200)


def _run_facts(run_id: str, note: str) -> dict[str, str]:
    path = rs.run_dir(run_id)
    try:
        raw = json.loads((path / "run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raw = {}
    ops = raw.get("ops") or {}
    last = list(ops)[-1] if ops else ""
    last_status = (ops.get(last) or {}).get("status", "") if last else ""
    try:
        stop = (path / "stop-reason.txt").read_text(encoding="utf-8").strip()
    except OSError:
        stop = ""
    return {
        "run_id": run_id,
        "status": str(raw.get("status", t("не читается"))),
        "wave": str(raw.get("wave")),
        "pr": str(raw.get("pr")),
        "last_op_name": last,
        "last_op": f"{last} {last_status}".strip() or t("нет"),
        "stop_reason": stop,
        "note": note,
    }


def _versions() -> dict[str, str]:
    out = {"devtools": _cmd(["git", "-C", str(DEVTOOLS), "rev-parse", "HEAD"])}
    try:
        components = load_components()
    except (OSError, ValueError, InstallError) as exc:
        out["components"] = t("нет ({reason})").format(reason=exc)
        components = []
    for comp in components:
        head = _cmd(
            ["git", "-C", str(DEVTOOLS.parent / comp.name), "rev-parse", "HEAD"]
        )
        out[comp.name] = t("пин {pin}, HEAD {head}").format(
            pin=comp.sha[:12], head=head[:12]
        )
    for tool in _TOOLS:
        out[tool] = _cmd([tool, "--version"])
    out["os"] = f"{platform.platform()} {platform.machine()}"
    out["python"] = sys.version.split()[0]
    return out


def _cmd(argv: list[str]) -> str:
    """Первая строка вывода команды; сбой — «нет (<причина>)»."""
    try:
        done = subprocess.run(
            argv, capture_output=True, text=True, check=False, timeout=15
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return t("нет ({reason})").format(reason=exc)
    text = (done.stdout or done.stderr).strip().splitlines()
    first = text[0] if text else ""
    if done.returncode == 0:
        return first
    return t("нет (код {code}: {first})").format(code=done.returncode, first=first)


def _config_line() -> str:
    try:
        cfg = df_config.load()
    except df_config.ConfigError as exc:
        return t("конфиг не читается: {error}").format(error=exc)
    acc = cfg.accounts
    return f"mode = {cfg.mode}; human = {acc.human}; agent = {acc.agent}"


# --- отправка ---------------------------------------------------------------

Gh = Callable[[list[str], Path | None, str | None], subprocess.CompletedProcess]
#: «да». Русская раскладка (`н` на клавише `y`) сюда НЕ входит: «н» читается и
#: как «нет», а ответ решает публичную отправку — неоднозначное = отказ
YES = ("y", "yes", "да", "д")
BROKEN_INPUT_STOP = "ввод не читается — отчёт не отправлен"
PUBLIC_WARNING = (
    "отчёт уйдёт ПУБЛИЧНО; в хвосте — строки dfl и раннера, они могут называть "
    "файлы и PR целевого репо и пересказывать ошибки git/gh; скрыты только "
    "известные формы секретов и домашний каталог — перечитайте отчёт выше "
    "перед отправкой"
)
LOG_WARNING = (
    "отчёт уйдёт ПУБЛИЧНО; в хвосте — вывод git, gh, раннера и ревью целевого "
    "репо (код, имена файлов и PR); скрыты только известные формы секретов и "
    "домашний каталог — перечитайте отчёт выше перед отправкой"
)
WITH_LOG_HINT = (
    "полный вывод дочерних процессов (git, gh, ревью) из лога в отчёт не "
    "включён; добавить: dfl report --with-log"
)
PRINT_HINT = "используйте dfl report --print и пришлите вывод сами"


class ReportError(Exception):
    """Отчёт не отправлен — причина и что сделать (код 2)."""


def real_gh(
    argv: list[str], profile: Path | None, body: str | None = None
) -> subprocess.CompletedProcess:
    """`gh <argv>` с `GH_CONFIG_DIR=<profile>` (или по умолчанию), тело в stdin."""
    env = dict(os.environ)
    if profile is not None:
        env["GH_CONFIG_DIR"] = str(profile)
    try:
        return subprocess.run(
            ["gh", *argv],
            input=body,
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(argv, 1, "", str(exc))


def run_report(
    cwd: Path,
    *,
    print_only: bool,
    with_log: bool = False,
    gh: Gh = real_gh,
    ask: Callable[[str], str | None] | None = None,
    is_tty: Callable[[], bool] = sys.stdin.isatty,
) -> int:
    """`dfl report`: показать отчёт; после «y» в терминале — issue или комментарий.

    `with_log` — хвост из лога вызова, с выводом дочерних процессов.

    Отказ (нет терминала, ошибка `gh`) — блок `refusal` в stderr, код 2."""
    try:
        return _report(cwd, print_only, with_log, gh, ask or _terminal_ask, is_tty)
    except ReportError as exc:
        print(refusal("dfl report", str(exc)), file=sys.stderr)
        return 2


def _terminal_ask(question: str) -> str | None:
    """Ответ из терминала; битый ввод — повтор, не трассировка (devtools#834)."""
    return read_line(question, stop_message=t(BROKEN_INPUT_STOP))


def _report(
    cwd: Path,
    print_only: bool,
    with_log: bool,
    gh: Gh,
    ask: Callable[[str], str | None],
    is_tty: Callable[[], bool],
) -> int:
    rec = load_record(cwd)
    if rec is None:
        print(t("записанного сбоя нет — отправлять нечего"))
        return 0
    rep = build(rec, collect_facts(rec), with_log=with_log)
    print(f"{rep.title}\n\n{rep.body}")
    if has_log_tail(rec) and not with_log:
        print(f"\n{t(WITH_LOG_HINT)}")
    if print_only:
        return 0
    if not is_tty():
        raise ReportError(
            t(
                "отчёт не отправлен: нет терминала для подтверждения — "
                "подтвердите отправку в терминале или используйте dfl report --print"
            )
        )
    repo = report_repo()
    profile = _profile()
    duplicate = _find_duplicate(rep, repo, gh, profile)
    from_log = with_log and has_log_tail(rec)
    print(f"\n{t(LOG_WARNING if from_log else PUBLIC_WARNING)}")
    question = (
        t("Добавить комментарий к {url}? [y/N] ").format(url=duplicate[1])
        if duplicate
        else t("Отправить в {repo} как публичное issue? [y/N] ").format(repo=repo)
    )
    try:
        answer = ask(question)
    except (EOFError, KeyboardInterrupt):
        answer = None
        print()
    if answer is None or answer.strip().lower() not in YES:
        print(t("не отправлено"))
        return 0
    if duplicate:
        argv = ["issue", "comment", str(duplicate[0]), "-R", repo]
        url = _gh_ok(gh, [*argv, "--body-file", "-"], profile, rep.body)
    else:
        argv = ["issue", "create", "-R", repo, "--title", rep.title]
        url = _gh_ok(gh, [*argv, "--body-file", "-"], profile, rep.body)
    print(t("отправлено: {url}").format(url=url))
    return 0


def _find_duplicate(
    rep: Report, repo: str, gh: Gh, profile: Path | None
) -> tuple[int, str] | None:
    """Открытое issue с тем же отпечатком в заголовке: (номер, URL)."""
    out = _gh_ok(
        gh,
        [
            "issue",
            "list",
            "-R",
            repo,
            "--state",
            "open",
            "--search",
            f'"fp {rep.fp}" in:title',
            "--json",
            "number,url,title",
        ],
        profile,
        None,
    )
    try:
        items = json.loads(out or "[]")
    except ValueError as exc:
        raise ReportError(
            t("ответ gh issue list не разобран: {error} — {hint}").format(
                error=exc, hint=t(PRINT_HINT)
            )
        ) from exc
    marker = f"(fp {rep.fp})"
    for item in items if isinstance(items, list) else []:
        if isinstance(item, dict) and marker in str(item.get("title", "")):
            return int(item["number"]), str(item["url"])
    return None


def _gh_ok(gh: Gh, argv: list[str], profile: Path | None, body: str | None) -> str:
    done = gh(argv, profile, body)
    if done.returncode != 0:
        detail = (done.stderr or done.stdout or "").strip().splitlines()
        reason = detail[-1] if detail else t("код {code}").format(code=done.returncode)
        raise ReportError(f"gh {' '.join(argv[:2])}: {reason} — {t(PRINT_HINT)}")
    return (done.stdout or "").strip()


def report_repo() -> str:
    """`owner/name` репо devtools, из которого установлен `dfl` (его `origin`).

    Отчёт уходит туда, откуда пришёл код: у установки по памятке это репо
    разработчиков DarkFactory, у форка — сам форк."""
    done = subprocess.run(
        ["git", "-C", str(DEVTOOLS), "remote", "get-url", "origin"],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        if done.returncode != 0:
            raise TargetsError(done.stderr.strip() or t("нет origin"))
        return slug_from_url(done.stdout.strip())
    except TargetsError as exc:
        raise ReportError(
            t("репо для отчётов не определено: {error} — {hint}").format(
                error=exc, hint=t(PRINT_HINT)
            )
        ) from exc


def _profile() -> Path | None:
    """Профиль `gh` человека из конфига; конфиг не читается — `gh` по умолчанию."""
    try:
        return df_config.load().accounts.human_gh_config_dir
    except df_config.ConfigError:
        return None
