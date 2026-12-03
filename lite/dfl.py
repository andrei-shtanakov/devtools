"""`dfl` — одна команда коллеги: customer → бриф → engineer (режим test).

`dfl run` — идемпотентный шаг вперёд по журналу прогонов репо в `--cwd`:
бриф-интервью, предложение брифа, после мержа брифа — одобрение и
engineer-прогон, затем проверенный PR с кодом. `dfl answer --file <f>` —
ответ на вопрос интервью (закреплённым discovery) и снова шаг `dfl run`.
В терминале (`stdin` — tty) `dfl run` и `dfl answer` без `--file` ведут
интервью разговором (`lite.interview_chat`): вопрос, ответ своими словами,
уточнения, отправка — до конца интервью, затем обычный шаг конвейера.
`dfl abandon` — бросить незаконченный конвейер (каталоги прогонов уходят в
`out/governance-runs-abandoned/<время>/`, обратимо; активный личный прогон —
первым, в `out/personal-runs-abandoned/<время>/`). `dfl status` — только
журнал, без форджи и эффектов. Конвейер исполняется в процессе
(`spec_loop.main`, `brief_tools.main`).
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import traceback
from collections.abc import Callable, Mapping
from contextlib import ExitStack, redirect_stdout
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, cast

import yaml

from governance import brief_tools as bt
from governance import df_config, run_lock, runner, spec_loop, user_targets
from governance import interview as iv
from governance import manual_checks as mc
from governance import run_state as rs
from governance.author_launch import AuthorCall, LaunchOutcome, launch_author
from governance.edge_check.check import run_check
from governance.facts import Outcome
from governance.ops import Ops, RealOps
from governance.review_remarks import stage_labels
from lite import edge_resolve as er
from lite import failure_log as fl
from lite import gate_labels, i18n, pending, run_language, runlog
from lite import gate_repair as gr
from lite import gate_repair_v13 as gv
from lite import interview_chat as ic
from lite import interview_remote as ir
from lite import interview_view as iview
from lite import manual_ask as ma
from lite import owner_review as orv
from lite import review_pause as rp
from lite import stop_findings as sf
from lite import structure as st
from lite.i18n import t
from lite.init_repo import DEVTOOLS, InitError, init_repo, real_gh
from lite.interview_state import InterviewStateError, SessionView, load_session
from lite.output import (
    refusal,
    say,
    set_sink,
    set_verbosity,
    verbosity,
    verbosity_from_env,
)
from lite.personal import flow as personal_flow
from lite.personal import remote_interview
from lite.personal import state as personal_state
from lite.pipeline import (
    CHAIN_STOPPED_HINT,
    accepted_url,
    chain_open,
    code_merged,
    merged_unreviewed,
)
from lite.report import run_report
from lite.tee import tee_output

ENGINEER_SUFFIX = bt.ENGINEER_SUFFIX
ABANDON_HINT = "dfl abandon бросит его"
NEXT_SUBJECT_HINT = "новая тема: dfl run --subject '<тема>'"
WAITING = "waiting_interview"
REPORT_HINT = "отчёт разработчикам: dfl report"
# Ненулевой код как штатный шаг протокола, а не сбой: `dfl brief` с проблемами.
EXPECTED_EXITS: frozenset[tuple[str, int]] = frozenset({("brief", 1)})
ANSWER_HINT = "ответьте: dfl answer --file answer.yaml"
ANSWER_FORMAT = """\
файл ответа — YAML: text (ответ своими словами) и entries (пункты темы —
только они засчитываются в покрытие интервью; id — с префикса темы вопроса):
  text: |
    команда печатает версию пакета
  entries:
    - id: FR-01
      body: команда smoke --version печатает версию и выходит с кодом 0
      traces: [G-01, J-01]
      Priority: Must
      Acceptance: вывод «smoke <версия>», код выхода 0
поправить уже данный ответ: dfl answer --question <id вопроса> --supersede --file f
(команду `discovery answer …` выше не запускайте — dfl answer сделает это сам)"""
CHAT_HARNESS_REFUSAL = (
    "интервью разговором требует harness.author = claude — используйте "
    "dfl answer --file answer.yaml"
)
NO_TTY_REFUSAL = "без терминала: dfl answer --file answer.yaml"
ITEMS_FORM = (
    'файл раскладки — JSON {"text": "<слова человека>", "items": [...]}; '
    "пункты — в схеме промпта из dfl pending --json"
)
ITEMS_PAIR = (
    "--items и --id — только вместе: dfl answer --items <файл> --id <id вопроса "
    "из dfl pending>"
)
ITEMS_ALONE = "--items несовместим с --file, --question и --supersede"
ITEMS_REFUSAL = "раскладка не принята: {errors}"
ITEMS_NOT_CONTENT = (
    "ждущий вопрос — не вопрос интервью с раскладкой: ответ через dfl reply"
)
ITEMS_STALE = (
    "интервью прогона {run_id} уже не ждёт ответа (статус {status}) — "
    "устаревший вопрос снят; dfl status покажет, что дальше"
)
CRITERION_WORDS = (
    "ответ без слов (голое «нет», «не так») не записывается: "
    "скажите своими словами, что имелось в виду, или пропустите — "
    "dfl reply --id {qid} --text пропустить"
)
REPAIR_IDS = "нужны обновления пунктов из {ids}, без новых и чужих пунктов"
TRACES_TARGETS = (
    "пункт {n}: связи {eid} — непустой список действующих пунктов {allowed} "
    "(не годится: {bad})"
)
NO_INTERVIEW_REFUSAL = "интервью не идёт — начните: dfl run --subject '<тема>'"
CHAT_STOPPED = "интервью прервано — продолжить: dfl run"
INTERRUPTED = "прервано"
# причина стопа раннера по findings: `_interview_after_reply`, ветка 10/11
INCOMPLETE_STOP_RE = re.compile(r"(status|brief) вернул 1[01]: ")
INTERVIEW_COMPLETED_REFUSAL = (
    "интервью завершено, бриф уже собран — поправка в бриф не попадёт"
)
INIT_FILES = (
    "profiles/team-exp.yaml",
    "scripts/review/local.sh",
    "spec-runner.config.yaml",
)
# команды, исполняющие шаг конвейера или discovery: только они пишут лог вызова
LOGGED_COMMANDS = frozenset({"run", "answer", "correct", "init-repo"})
LOG_HINT = "подробно: dfl log"
BRIEF_READY_HINT = "dfl run — откроет PR брифа (или покажет открытый) на ваш мерж"
# статусы, после которых конвейер стоит до действия человека (кроме URL
# проверенного PR и остановленной цепочки — их узнают по `ops`)
HUMAN_STEP_STATUSES = frozenset({"brief_ready", "waiting_human_merge"})
NOT_CONVERGED_HINT = (
    "дальше: dfl run — ещё круг (платные вызовы), правка файла руками или dfl abandon"
)
SCREEN_MARK = "уровень 3: вывод раннера шёл на экран"
STEP_CODE = "шаг завершился с кодом {code}"
TRACK_QUESTION = "Что это за проект?"
TRACK_OPTIONS = (
    "Личный — для себя (возможно, с близким кругом)",
    "Enterprise — заказчик, команда, регламенты",
)
TRACKS = ("personal", "enterprise")  # в порядке `TRACK_OPTIONS`
TRACK_RETRY = "ответьте номером: 1 или 2"
TRACK_STOPPED = "прогон не начат — повторите dfl run --subject '<тема>'"
TRACK_PERSONAL_TAKEN = (
    "тема «{subject}» уже есть у enterprise-конвейера (идёт или закончен), "
    "--track personal не применим — продолжить её: dfl run --subject "
    "'{subject}' без --track; личный проект заведите под другой темой "
    "(или сначала dfl abandon)"
)
ABANDON_ENTERPRISE_LEFT = (
    "незаконченный enterprise-конвейер репо не тронут — бросить и его: "
    "повторите dfl abandon"
)
ABANDON_ENTERPRISE_UNKNOWN = (
    "enterprise-конвейеры репо не проверены — журнал прогона не читается "
    "(dfl status назовёт его)"
)
ABANDON_PERSONAL_LEFT = (
    "открытые PR прогона (spec-PR, integration-PR), ветка "
    "spec/{ws_id}-personal и файлы {bundle_dir} в репо не тронуты — "
    "уберите их сами; вернуть прогон — перенести каталог обратно в {root}"
)
TRACK_ENTERPRISE_TAKEN = (
    "тема «{subject}» ведётся личным путём (прогон {run_id}), --track enterprise "
    "не применим — продолжить её: dfl run без --track; enterprise-конвейер для "
    "неё — сначала dfl abandon, затем dfl run --subject '<тема>' --track enterprise"
)
TRACK_NEEDS_SUBJECT = (
    "--track требует --subject: активного личного прогона в репо нет — "
    "dfl run --subject '<тема>' --track personal"
)
REVIEW_FIXED = (
    "этапы с паузой на просмотр зафиксированы при старте прогона: {recorded} — "
    "продолжить: dfl run без --review; другой выбор — сначала dfl abandon, "
    "затем dfl run --subject '<тема>' --review <этапы>"
)
TRACK_NO_TTY_HINT = (
    "тип проекта не спрошен (нет терминала) — enterprise; личный проект: "
    "dfl run --subject '…' --track personal"
)
#: хэши файлов волны на момент показа паузы (экран или ссылки без терминала):
#: «дальше» после ручной правки сверяется с ними (final review #768, I1)
REVIEW_SHOWN = "review-shown.json"
#: узлы паузы волны, на которые «дальше» уже получено без терминала (#766)
REVIEW_ACKED = "review-acked.json"
#: команды, продолжающие активный личный прогон: язык вызова — его язык (#769)
PERSONAL_COMMANDS = frozenset(
    {"run", "abandon", "pending", "reply", "note", "brief", "interview"}
)
#: `dfl note`/`dfl brief`/личный `dfl interview` без личного прогона (#766 срез 4)
NO_PERSONAL_RUN = "нет личного прогона, ждущего бриф — dfl status"
BRIEF_FILE_REFUSAL = "не прочитать бриф из {path}: {error}"
TEST_MODE_ONLY = (
    "dfl работает только в режиме test (mode = {mode}) — "
    'поставьте mode = "test" в {path} '
    "(install.sh существующий конфиг не переписывает) или работайте "
    "через make"
)
LOCK_BUSY = "{exc} — дождитесь конца dfl run и повторите"
NOT_REGISTERED = "{cwd} не зарегистрирован — сначала dfl run в этом каталоге"
LANG_REFUSAL = "неизвестный язык ({error}) — допустимы: {langs}"
LANG_MISMATCH = (
    "прогон {run_id} ведётся на языке {stored} — {requested} из --lang/DFL_LANG "
    "не применён"
)
LANG_INVALID = (
    "прогон {run_id}: язык {raw!r} в run.json не поддерживается — продолжаю на ru"
)
LANG_FILE_INVALID = (
    "прогон {run_id}: язык в dfl-language.json не читается или не поддерживается "
    "— продолжаю на ru"
)
#: команды, продолжающие enterprise-прогон: язык вызова — его язык (#769)
ENTERPRISE_COMMANDS = frozenset(
    {"run", "answer", "abandon", "pending", "reply", "interview", "correct"}
)
#: строка баннера test по-английски; русская — `df_config.test_banner_line`
BANNER_LINE_EN = "test mode: {count} checks relaxed — list: dfl status -v"
OWNER_REVIEW_PAUSED = "просмотр этапа «{label}» прерван — продолжить: dfl run"
#: «замечаний edge-check нет» в промпте правки по замечаниям владельца
_NO_FINDINGS = {"ru": "нет", "en": "none"}
OWNER_NEEDS_CLAUDE = (
    "замечания на паузе поддерживаются только с автором claude "
    "(harness.author = claude); откройте {links} и продолжите: dfl run"
)

#: этапы с паузой по пути (`--track`); без пути — оба
TRACK_STAGES = {"personal": rp.PERSONAL_STAGES, "enterprise": rp.ENTERPRISE_STAGES}
ALL_STAGES = tuple(dict.fromkeys(rp.PERSONAL_STAGES + rp.ENTERPRISE_STAGES))
REVIEW_NEEDS_CLAUDE = (
    "--review: пауза на просмотр этапа работает только с автором claude "
    "(harness.author = claude) — поставьте его в конфиге или запустите без --review"
)
REVIEW_CONFIG_DROPPED = (
    "[review] pause_after не действует: пауза на просмотр этапа работает только "
    "с автором claude (harness.author = claude) — прогон идёт без пауз"
)

# лог текущего вызова; путь переживает закрытие лога — его читает `_record`,
# который `cli` выполняет после выхода из `main`
_LOG: runlog.RunLog | None = None
_LOG_PATH = ""


class DflError(Exception):
    """Отказ `dfl` с причиной и следующим шагом (код 2)."""


class NoUnfinished(DflError):
    """Отказ: незаконченного прогона в репо нет (узнаётся по типу, не по
    тексту — текст зависит от языка вызова)."""


# Отказы с причиной «причина — что сделать»: печатаются блоком `refusal`.
REFUSALS: tuple[type[Exception], ...] = (
    DflError,
    df_config.ConfigError,
    user_targets.TargetsError,
    InitError,
)


def _lock_busy(exc: run_lock.LockBusy) -> str:
    """Отказ «прогон занят» на языке вызова (#769)."""
    busy = t(run_lock.BUSY).format(run_id=exc.run_id)
    return t(LOCK_BUSY).format(exc=busy)


def cli(argv: list[str] | None = None) -> int:
    """Точка входа обёртки `dfl`: вывод дублируется в запись сбоя.

    Неперехваченное исключение печатается traceback'ом, как прежде, с кодом 1,
    и последней строкой — подсказка `dfl report`. Ctrl-C — одна строка
    «прервано», код 130, без трассировки и записи сбоя. Запись сбоя — после
    выхода из `tee_output`: только тогда вывод дочитан целиком. Хвост
    (строка «прервано», подсказка, запись сбоя) — на языке вызова; затем
    язык процесса возвращается прежний."""
    pending: list[Callable[[list[str]], None]] = []
    previous = i18n.current()
    try:
        with tee_output() as tail:
            try:
                code = _main(argv, defer=pending)
            except KeyboardInterrupt:
                print(f"\n{t(INTERRUPTED)}", file=sys.stderr)
                code = 130
            except Exception:  # noqa: BLE001 — верхний уровень: traceback, код 1
                traceback.print_exc()
                print(t(REPORT_HINT), file=sys.stderr)
                code = 1
        for job in pending:
            job(tail.lines())
        return code
    finally:
        i18n.set_language(previous)


def main(
    argv: list[str] | None = None,
    *,
    defer: list[Callable[[list[str]], None]] | None = None,
) -> int:
    """CLI: `--cwd <dir>` и `run` | `answer` | `interview` | `correct` | `abandon`
    | `status` | `init-repo` | `report` | `log`.

    Ненулевой код и исключение пишут запись сбоя (`lite.failure_log`),
    кроме пар `(команда, код)` из `EXPECTED_EXITS` — штатных шагов протокола
    (`dfl brief` с кодом 1: в брифе есть что поправить); для них нет ни
    записи, ни подсказок. Ненулевой код печатает `подробно: dfl log` (вызов писал лог) и подсказку
    `dfl report` (уровень ≥ 1 или без лога). С
    `defer` запись откладывается: `cli` выполнит её с полным хвостом вывода;
    без него — пишется сразу с пустым хвостом. Язык вызова не переживает
    вызов: на выходе возвращается прежний язык процесса; отложенная запись
    выполняется на языке вызова."""
    previous = i18n.current()
    try:
        return _main(argv, defer=defer)
    finally:
        i18n.set_language(previous)


def _main(
    argv: list[str] | None = None,
    *,
    defer: list[Callable[[list[str]], None]] | None = None,
) -> int:
    """Тело `main`; язык вызова после выхода остаётся установленным — его
    возвращают `main` и `cli`."""
    global _LOG_PATH
    raw = list(sys.argv[1:] if argv is None else argv)
    # язык прошлого вызова не наследуется; до `_call_language` (справка,
    # предупреждение `_set_level`, `report`/`log` без прогона) — язык из
    # `--lang`/`DFL_LANG`, иначе `en`
    i18n.set_language(_help_language(raw, os.environ))
    parser = _parser()  # строки справки переводятся при сборке парсера
    args = parser.parse_args(raw)
    _set_level(args)
    _LOG_PATH = ""
    cwd = Path(args.cwd)
    if args.command == "report":  # до режима test: сломанный конфиг — тоже сбой
        return run_report(cwd, print_only=args.print_only, with_log=args.with_log)
    if args.command == "log":  # как report: без режима test, лога и регистрации
        return run_log(cwd, list_only=args.list_only, nth=args.nth)
    before = fl.snapshot_runs()

    def record(code: int, exc: BaseException | None) -> None:
        job = functools.partial(_record, args, cwd, raw, code, exc, before)
        if defer is None:
            job([])
        else:
            defer.append(_in_language(i18n.current(), job))

    code = 1
    try:
        try:
            code, refused = _dispatch(args, cwd, raw)
        except KeyboardInterrupt:
            code = 130
            raise
        except Exception as exc:
            record(1, exc)
            raise
        if code != 0 and (args.command, code) not in EXPECTED_EXITS:
            record(code, refused)
            _failure_hint()
        return code
    finally:
        _close_log(code)


def _in_language(
    lang: str, job: Callable[[list[str]], None]
) -> Callable[[list[str]], None]:
    """Отложенная работа `job` на языке `lang` — языке вызова в момент,
    когда её отложили."""

    def run(lines: list[str]) -> None:
        with i18n.language(lang):
            job(lines)

    return run


def run_log(cwd: Path, *, list_only: bool, nth: int) -> int:
    """`dfl log`: последний лог (или N-й с конца) целиком либо список логов."""
    infos = runlog.list_logs(cwd)
    if not infos:
        say(t("логов нет"))
        return 0
    if list_only:
        for info in reversed(infos):
            say(_list_line(info))
        return 0
    if not 1 <= nth <= len(infos):
        message = t(
            "логов {n}, а запрошен {nth}-й с конца — dfl log --list покажет все"
        ).format(n=len(infos), nth=nth)
        say(refusal("dfl log", message), 0, err=True)
        return 2
    info = infos[-nth]
    say(runlog.read_log(info.path).rstrip("\n"))
    if info.code:
        say(t(REPORT_HINT))
    return 0


def _list_line(info: runlog.LogInfo) -> str:
    stamp = datetime.strptime(info.path.name[:15], "%Y%m%dT%H%M%S").replace(tzinfo=UTC)
    code = "—" if info.code is None else info.code
    return t("{stamp} {command} код {code}").format(
        stamp=f"{stamp.astimezone():%Y-%m-%d %H:%M:%S}", command=info.command, code=code
    )


def _set_level(args: argparse.Namespace) -> None:
    """Уровень подробности: флаги `-v` до и после подкоманды складываются;
    без флагов — `DFL_VERBOSITY` (неверное значение — одна строка
    предупреждения и уровень 0)."""
    flags = (args.verbose_root or 0) + (args.verbose or 0)
    if args.verbose_root is not None or args.verbose is not None:
        set_verbosity(flags)
        return
    level, warning = verbosity_from_env(os.environ)
    set_verbosity(level)
    if warning is not None:
        say(warning, 0, err=True)


def _failure_hint() -> None:
    """Ненулевой код: с логом — `подробно: dfl log` (и `dfl report` с `-v`),
    без лога — прежняя подсказка `dfl report`."""
    if not _LOG_PATH:
        say(t(REPORT_HINT), 0, err=True)
        return
    say(t(LOG_HINT), 0, err=True)
    say(t(REPORT_HINT), 1, err=True)


def _open_log(args: argparse.Namespace, cwd: Path, raw: list[str]) -> None:
    """Лог вызова для `LOGGED_COMMANDS`; не пишется — предупреждение, без лога."""
    global _LOG, _LOG_PATH
    if args.command not in LOGGED_COMMANDS:
        return
    header = t("dfl {argv} уровень {level}").format(
        argv=" ".join(_public_argv(raw)), level=verbosity()
    )
    last = fl.load(cwd)
    protect = Path(last.log_path) if last is not None and last.log_path else None
    try:
        _LOG = runlog.open_log(cwd, args.command, header, protect=protect)
    except OSError as err:
        say(t("лог не пишется: {err}").format(err=err), 0, err=True)
        return
    _LOG_PATH = str(_LOG.path)
    set_sink(_LOG.fh)
    if verbosity() >= runlog.PASSTHROUGH_LEVEL:
        say(t(SCREEN_MARK), 4)


def _close_log(code: int) -> None:
    """Код выхода в лог, лог закрыт; путь остаётся в `_LOG_PATH`."""
    global _LOG
    set_sink(None)
    if _LOG is None:
        return
    log, _LOG = _LOG, None
    try:
        runlog.close_log(log, code)
    except OSError as err:
        say(t("лог не дописан: {err}").format(err=err), 0, err=True)


def _record(
    args: argparse.Namespace,
    cwd: Path,
    raw: list[str],
    code: int,
    exc: BaseException | None,
    before: fl.RunsSnapshot,
    lines: list[str],
) -> None:
    """Записать сбой; собственная ошибка записи — одна строка, не traceback."""
    try:
        run_ids, note = fl.changed_runs(before, fl.snapshot_runs(), cwd)
        cause = fl.cause_from(exc, run_ids, lines, refusals=REFUSALS)
        fl.write(
            cwd,
            fl.FailureRecord(
                command=args.command,
                argv=_public_argv(raw),
                exit_code=code,
                time=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                output_tail=lines,
                run_ids=run_ids,
                runs_note=note,
                cwd_repo=_origin_slug(cwd),
                cause=cause,
                log_path=_LOG_PATH,
                verbosity=verbosity(),
            ),
        )
    except OSError as err:
        print(t("запись сбоя не удалась: {err}").format(err=err), file=sys.stderr)


#: текст ответа `dfl reply` не попадает в запись сбоя и `dfl report`
HIDDEN_TEXT = "…"


def _public_argv(raw: list[str]) -> list[str]:
    """argv без `--cwd`; у `--file` — только имя файла, `--text` скрыт
    (обе формы: `--x v`, `--x=v`)."""
    out: list[str] = []
    skip = False
    for i, arg in enumerate(raw):
        if skip:
            skip = False
            continue
        if arg == "--cwd":
            skip = True
            continue
        if arg.startswith("--cwd="):
            continue
        if arg.startswith(("--file=", "--items=")):
            flag, _, value = arg.partition("=")
            arg = f"{flag}={Path(value).name}"  # noqa: PLW2901
        elif i > 0 and raw[i - 1] in ("--file", "--items"):
            arg = Path(arg).name  # noqa: PLW2901
        elif arg.startswith("--text="):
            arg = "--text=" + HIDDEN_TEXT  # noqa: PLW2901
        elif i > 0 and raw[i - 1] == "--text":
            arg = HIDDEN_TEXT  # noqa: PLW2901
        out.append(arg)
    return out


def _origin_slug(cwd: Path) -> str:
    try:
        done = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
        )
        return (
            user_targets.slug_from_url(done.stdout.strip())
            if done.returncode == 0
            else ""
        )
    except (OSError, ValueError, user_targets.TargetsError):
        return ""


def _dispatch(
    args: argparse.Namespace, cwd: Path, raw: list[str]
) -> tuple[int, BaseException | None]:
    """Тело подкоманды: (код, отказ-исключение или `None`).

    Лог вызова открывается после строки режима test (её отказ лога не пишет);
    язык вызова — до неё (`_call_language`)."""
    try:
        i18n.set_language(_call_language(args, cwd))
        _require_test_mode(
            status_header=args.command == "status",
            quiet=args.command in ("pending", "interview") and args.json,
        )
        _open_log(args, cwd, raw)
        if args.command == "status":
            return status(cwd), None
        if args.command == "init-repo":
            return init_repo(cwd, DEVTOOLS, real_gh), None
        if args.command == "answer":
            code = answer(
                cwd,
                Path(args.file) if args.file else None,
                args.subject,
                args.stakeholder,
                question=args.question,
                supersede=args.supersede,
                items=Path(args.items) if args.items else None,
                item_id=args.id,
            )
            return code, None
        if args.command == "abandon":
            return abandon(cwd, args.subject), None
        if args.command == "interview":
            return interview(cwd, args.subject, as_json=args.json), None
        if args.command == "pending":
            return pending_cmd(cwd, args.subject, as_json=args.json), None
        if args.command == "reply":
            return reply_cmd(cwd, args.subject, args.id, _reply_text(args)), None
        if args.command == "note":
            code = note_cmd(
                cwd, args.subject, args.id, args.role, args.text, tuple(args.option)
            )
            return code, None
        if args.command == "brief":
            code = brief_cmd(
                cwd,
                args.subject,
                args.id,
                Path(args.file),
                accept_uncovered=args.accept_uncovered,
            )
            return code, None
        if args.command == "correct":
            return correct(cwd, args.text, args.subject), None
        code = run(
            cwd, args.subject, args.stakeholder, track=args.track, review=args.review
        )
        return code, None
    except REFUSALS as exc:
        say(refusal(f"dfl {args.command}", str(exc)), 0, err=True)
        return 2, exc


def _call_language(args: argparse.Namespace, cwd: Path) -> str:
    """Язык вызова до первого вывода: язык продолжаемого прогона (личного,
    иначе enterprise), иначе `--lang`, `DFL_LANG`, `en` (`i18n.resolve`).

    Недопустимый флаг/env — `DflError`, код 2; отказ — на языке, с которым
    вызов начался (`_main`): допустимое из пары `--lang`/`DFL_LANG`, иначе
    `en` (`_requested_language`). Расхождение
    с сохранённым языком и недопустимое сохранённое значение — одна строка
    предупреждения на языке прогона (stderr: `pending --json` чист)."""
    flag = getattr(args, "lang", None)
    raw_env = os.environ.get(i18n.ENV_VAR)
    env = {i18n.ENV_VAR: raw_env} if raw_env else {}  # пустая — как не задана
    found = _continued_language(args, cwd)
    try:
        lang = i18n.resolve(flag, env, None if found is None else found[1])
    except i18n.LanguageError as exc:
        langs = ", ".join(i18n.LANGS)
        raise DflError(t(LANG_REFUSAL).format(error=exc, langs=langs)) from exc
    requested = flag or raw_env
    if found is None:
        return lang
    run_id, _, invalid = found
    with i18n.language(lang):
        if invalid is not None:
            say(invalid, err=True)
        elif requested and requested != lang:
            message = t(LANG_MISMATCH).format(
                run_id=run_id, stored=lang, requested=requested
            )
            say(message, err=True)
    return lang


def _continued_language(
    args: argparse.Namespace, cwd: Path
) -> tuple[str, str, str | None] | None:
    """Прогон, который продолжит команда: (run_id, сохранённый язык,
    предупреждение о недопустимом сохранённом значении или `None`); прогона
    нет — `None`. Личный прогон важнее enterprise, как у `dfl run` (RF-4)."""
    run = _continued_run(args, cwd)
    if run is not None:
        # `load` уже заменил недопустимый язык на `ru` и сохранил исходный
        raw = run.invalid_language
        warn = None
        if raw is not None:
            with i18n.language(run.language):  # предупреждение — языком прогона
                warn = t(LANG_INVALID).format(run_id=run.run_id, raw=raw)
        return run.run_id, run.language, warn
    run_dir = _continued_enterprise(args, cwd)
    if run_dir is None:
        return None
    lang, invalid = run_language.read(run_dir)
    with i18n.language(lang):
        warn = t(LANG_FILE_INVALID).format(run_id=run_dir.name) if invalid else None
    return run_dir.name, lang, warn


def _continued_enterprise(args: argparse.Namespace, cwd: Path) -> Path | None:
    """Каталог enterprise-прогона, который продолжит команда, — без побочных
    эффектов (репо не регистрируется). Не установлен (репо не
    зарегистрировано, журнал не читается, тема не выбрана) — `None`: язык
    прогона команда всё равно выставит сама (`_enterprise_language`)."""
    if args.command not in ENTERPRISE_COMMANDS:
        return None
    try:
        repo = _registered_target(cwd).repo
    except (DflError, user_targets.TargetsError, OSError, ValueError):
        return None
    return _enterprise_dir(repo, getattr(args, "subject", None))


def _continued_run(
    args: argparse.Namespace, cwd: Path
) -> personal_state.PersonalRun | None:
    """Активный личный прогон, который продолжит команда, — без побочных
    эффектов: репо не регистрируется, предупреждения `active_for` о битых
    прогонах здесь глушатся (их напечатает сама команда)."""
    if args.command not in PERSONAL_COMMANDS:
        return None
    try:
        target = _registered_target(cwd)
        slug = user_targets.slug_from_url(target.repo_url)
    except (DflError, user_targets.TargetsError, OSError, ValueError):
        return None
    with redirect_stdout(io.StringIO()):
        return personal_state.active_for(slug, subject=args.subject)


def _reply_text(args: argparse.Namespace) -> str:
    """Текст ответа `dfl reply`: `--text` или содержимое `--file`."""
    if args.text is not None:
        return str(args.text)
    try:
        return Path(args.file).read_text(encoding="utf-8")
    except (OSError, ValueError) as exc:
        raise DflError(t("файл ответа не прочитан: {exc}").format(exc=exc)) from exc


def _help_language(argv: list[str], env: Mapping[str, str]) -> str:
    """Язык строк справки: argparse собирает их до разбора аргументов, поэтому
    `--lang` (`--lang en` и `--lang=en`, последний побеждает) ищется в argv
    заранее; иначе `DFL_LANG`, иначе `en`. Недопустимое значение
    пропускается (`_requested_language`): отказ даст разбор вызова
    (`_call_language`)."""
    found: str | None = None
    for i, arg in enumerate(argv):
        if arg == "--":
            break
        if arg == "--lang" and i + 1 < len(argv):
            found = argv[i + 1]
        elif arg.startswith("--lang="):
            found = arg.removeprefix("--lang=")
    return _requested_language(found, env.get(i18n.ENV_VAR))


def _requested_language(flag: str | None, env_lang: str | None) -> str:
    """Язык до того, как известен прогон: `--lang`, иначе `DFL_LANG`, иначе
    `en`. Недопустимое значение пропускается: с `DFL_LANG=ru` отказ на
    `--lang xx` остаётся русским."""
    for lang in (flag, env_lang):
        if lang in i18n.LANGS:
            return lang
    return i18n.DEFAULT_LANG


def _verbose_parent(dest: str) -> argparse.ArgumentParser:
    """`-v` (счётчик): до подкоманды и после неё — разные `dest`, складываются."""
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument(
        "-v",
        dest=dest,
        action="count",
        help=t("подробнее: -v подсказки, -vv состояние, -vvv всё как раньше"),
    )
    return parent


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dfl", parents=[_verbose_parent("verbose_root")], allow_abbrev=False
    )
    parser.add_argument("--cwd", required=True, help=t("каталог репо цели"))
    sub = parser.add_subparsers(dest="command", required=True)
    # без сокращений: `--te` вместо `--text` обходил бы скрытие в `_public_argv`
    add = functools.partial(
        sub.add_parser, parents=[_verbose_parent("verbose")], allow_abbrev=False
    )
    p_run = add("run", help=t("следующий шаг конвейера"))
    p_run.add_argument("--subject", help=t("тема нового прогона"))
    p_run.add_argument("--stakeholder", default="customer")
    p_run.add_argument(
        "--track", choices=TRACKS, help=t("тип проекта (без него — вопрос)")
    )
    p_run.add_argument(
        "--review",
        help=t(
            "этапы с паузой на просмотр: через запятую, all или none "
            "(без него — из конфига); только для нового прогона"
        ),
    )
    p_run.add_argument(
        "--lang",
        help=t(
            "язык вывода нового прогона: ru или en (без него — DFL_LANG, "
            "иначе en); продолжение — на языке прогона"
        ),
    )
    p_ans = add("answer", help=t("ответ на вопрос интервью и dfl run"))
    p_ans.add_argument(
        "--file",
        help=t("YAML-файл ответа (text: и entries:); без него — интервью разговором"),
    )
    p_ans.add_argument("--question", help=t("id вопроса (по умолчанию — текущий)"))
    p_ans.add_argument(
        "--supersede",
        action="store_true",
        help=t("заменить уже данный ответ на вопрос --question"),
    )
    p_ans.add_argument(
        "--items",
        help=t(
            "JSON-раскладка ответа скила (text и items) на ждущий вопрос "
            "интервью; только с --id"
        ),
    )
    p_ans.add_argument("--id", help=t("id ждущего вопроса из dfl pending (с --items)"))
    p_ans.add_argument("--subject", help=t("тема конвейера, если их несколько"))
    p_ans.add_argument("--stakeholder", default="customer")
    p_ab = add("abandon", help=t("бросить незаконченный конвейер"))
    p_ab.add_argument("--subject", help=t("тема конвейера, если их несколько"))
    p_iv = add("interview", help=t("что собрано в интервью"))
    p_iv.add_argument("--subject", help=t("тема конвейера, если их несколько"))
    p_iv.add_argument("--json", action="store_true", help=t("состояние как JSON"))
    p_cor = add("correct", help=t("поправить собранное текстом"))
    p_cor.add_argument("text", help=t("поправка, например: не раз в неделю, а в месяц"))
    p_cor.add_argument("--subject", help=t("тема конвейера, если их несколько"))
    p_pen = add("pending", help=t("вопрос, на котором прогон ждёт ответа"))
    p_pen.add_argument("--json", action="store_true", help=t("запись как JSON"))
    p_pen.add_argument("--subject", help=t("тема конвейера, если их несколько"))
    p_rpl = add(
        "reply",
        help=t(
            "ответ на ждущий вопрос: review, remarks-confirm, edge, manual, "
            "brief-confirm (затем dfl run)"
        ),
    )
    p_rpl.add_argument("--id", required=True, help=t("id вопроса из dfl pending"))
    src = p_rpl.add_mutually_exclusive_group(required=True)
    src.add_argument("--text", help=t("текст ответа"))
    src.add_argument("--file", help=t("файл с текстом ответа"))
    p_rpl.add_argument("--subject", help=t("тема конвейера, если их несколько"))
    p_note = add("note", help=t("реплика разговора личного прогона в журнал интервью"))
    p_note.add_argument("--id", required=True, help=t("id вопроса из dfl pending"))
    p_note.add_argument("--role", required=True, choices=("agent", "human"))
    p_note.add_argument("--text", required=True, help=t("текст реплики"))
    p_note.add_argument(
        "--option", action="append", default=[], help=t("вариант ответа (у agent)")
    )
    p_note.add_argument("--subject", help=t("тема конвейера, если их несколько"))
    p_brief = add("brief", help=t("сдать бриф личного прогона (затем dfl reply)"))
    p_brief.add_argument("--id", required=True, help=t("id вопроса из dfl pending"))
    p_brief.add_argument("--file", required=True, help=t("JSON-файл с брифом"))
    p_brief.add_argument(
        "--accept-uncovered",
        action="store_true",
        help=t(
            "принять бриф как есть: функции без критерия и все замечания "
            "проверки уйдут в «Уточнить»"
        ),
    )
    p_brief.add_argument("--subject", help=t("тема конвейера, если их несколько"))
    add("status", help=t("прогоны репо и что дальше"))
    add("init-repo", help=t("PR с шаблонами DarkFactory в репо"))
    p_rep = add(
        "report", help=t("отчёт о последнем сбое — разработчикам (issue в devtools)")
    )
    p_rep.add_argument(
        "--print",
        dest="print_only",
        action="store_true",
        help=t("только показать, не отправлять"),
    )
    p_rep.add_argument(
        "--with-log",
        action="store_true",
        help=t("хвост из лога вызова — с выводом git, gh и ревью"),
    )
    p_log = add("log", help=t("лог последнего вызова dfl"))
    p_log.add_argument("--list", dest="list_only", action="store_true")
    p_log.add_argument(
        "-n", dest="nth", type=int, default=1, help=t("N-й лог с конца (1 — последний)")
    )
    return parser


def _require_test_mode(*, status_header: bool = False, quiet: bool = False) -> None:
    """Конфиг обязан быть в режиме test (иначе отказ); печать баннера.

    Полный баннер — на уровне 3; у `dfl status` (`status_header`) — уже с
    уровня 1, вместе с путём конфига."""
    cfg = df_config.load()
    if cfg.mode != "test":
        raise DflError(
            t(TEST_MODE_ONLY).format(
                mode=repr(cfg.mode), path=df_config.canonical_config_path()
            )
        )
    if quiet:  # машинный вывод (`pending --json`): без баннера в stdout
        return
    level = verbosity()
    full = level >= runlog.PASSTHROUGH_LEVEL or (status_header and level >= 1)
    if i18n.current() == "en":
        banner = _test_banner_en(cfg, full=full)
    elif full:
        banner = df_config.test_banner(cfg)
    else:
        banner = df_config.test_banner_line(cfg)
    if banner is not None:
        say(banner)
    if status_header:
        say(t("конфиг: {path}").format(path=df_config.canonical_config_path()), 1)
    say("")


def _test_banner_en(cfg: df_config.DfConfig, *, full: bool = False) -> str | None:
    """Баннер режима test по-английски из тех же фактов, что
    `df_config.test_banner` (`full`) и `test_banner_line`; strict — `None`."""
    if cfg.mode == "strict":
        return None
    if not full:
        return BANNER_LINE_EN.format(count=len(df_config.TEST_RELAXATIONS))
    items = "\n".join(f"  - {t(item)}" for item in df_config.TEST_RELAXATIONS)
    return f"{t(df_config.TEST_BANNER_HEADER)}\n{items}"


def run(
    cwd: Path,
    subject: str | None,
    role: str,
    *,
    chat: bool = True,
    track: str | None = None,
    review: str | None = None,
) -> int:
    """Один шаг конвейера для репо в `cwd`; код шага или 0/2 самого `dfl`.

    Сначала — личный путь (`_personal`): активный личный прогон продолжается,
    новая тема начинается вопросом о типе проекта (или `track`). Иначе — шаг
    enterprise-конвейера: в терминале (и `chat`) при `harness.author = claude`
    ждущий ответа прогон ведётся интервью разговором; иначе — подсказка
    `dfl answer --file`. `review` — этапы с паузой нового прогона
    (`resolve_review`); на продолжении он обязан совпасть с записанным.
    С автором не claude выход с паузы невозможен — `--review` с этапами
    отказывает сразу (RF-a)."""
    if _review_selected(review, track) and not _author_is_claude():
        raise DflError(t(REVIEW_NEEDS_CLAUDE))  # RF-a: до регистрации и эффектов
    if subject is not None and not any(ch.isalnum() for ch in subject):
        raise DflError(t(EMPTY_SUBJECT))  # до регистрации и эффектов
    target = user_targets.register(cwd)
    code = _personal(target, subject, track, review)
    if code is not None:
        return code
    if subject is None:
        _refuse_without_runs(target.repo)
    _enterprise_language(target.repo, subject)
    chatting = chat and _is_tty()
    if chatting and _author_is_claude():
        return _run_chatting(target, subject, role, review)
    remote = chat and not _is_tty() and _author_is_claude()
    if remote and _edge_waiting(target.repo, subject):
        code = _resolve_rounds(target, subject, role, 1, remote=True)
    else:
        code = _step(
            target, subject, role, chatting=False, review=review, resolving=remote
        )
        if remote:
            code = _resolve_rounds(target, subject, role, code, remote=True)
    if not _is_tty():  # `answer --file` в терминале — прежний терминальный путь
        code = _remote_interview(target, subject, role, code)
    if not _is_tty() and _owner_review_run(target.repo, subject) is not None:
        return _owner_review_rounds(target, subject, role, code, remote=True)
    if chatting and _waiting_run(target.repo, subject) is not None:
        raise DflError(t(CHAT_HARNESS_REFUSAL))
    _say_owner_review_wait(target.repo, subject, tty=chatting)
    return code


EMPTY_SUBJECT = (
    "в теме нет ни букв, ни цифр — назовите тему: dfl run --subject '<тема>'"
)
NO_RUN_REFUSAL = (
    "незаконченного прогона нет — первый запуск: dfl run --subject '<тема>'"
)


def _refuse_without_runs(repo: str) -> None:
    """Голый `dfl run` без незаконченного прогона — тот же отказ, что дал бы
    enterprise-путь (`_select_customer`), но на языке вызова: до переключения
    на язык прогона (`_enterprise_language`) прогона ещё нет. Нечитаемый журнал —
    без проверки: его отказ даст сам enterprise-путь (`_readable_runs`)."""
    runs, broken = _repo_runs(repo)
    if broken:
        return
    try:
        _select_customer(runs, None)
    except NoUnfinished:
        raise
    except DflError:
        return


def _enterprise_language(repo: str, subject: str | None) -> None:
    """Enterprise-путь идёт на языке своего прогона (`lite.run_language`), без
    оглядки на `--lang`/`DFL_LANG`: id вопроса — хэш текста, и ответ
    `dfl reply` из другого окружения иначе потерялся бы (ревью #769 I1).
    Прогона ещё нет (или он не выбран — отказ даст сама команда) — язык
    вызова остаётся: им начнётся новый прогон."""
    run_dir = _enterprise_dir(repo, subject)
    if run_dir is not None:
        _run_dir_language(run_dir)


def _enterprise_dir(repo: str, subject: str | None) -> Path | None:
    """Каталог enterprise-прогона, который продолжит шаг: engineer-прогон
    конвейера, если он есть, иначе customer; не установлен — `None`."""
    runs, broken = _repo_runs(repo)
    if broken:
        return None
    try:
        cust = _select_customer(runs, subject)
    except DflError:
        return None
    if cust is None:
        return None
    return rs.run_dir((_engineer_of(cust, runs) or cust).run_id)


def _run_dir_language(run_dir: Path) -> None:
    """Каталог не личного прогона — язык этого enterprise-прогона."""
    if run_dir.parent != personal_state.personal_root():
        i18n.set_language(run_language.load(run_dir))


def _store_language(known: frozenset[str], repo: str | None) -> None:
    """Запоминает язык прогонов репо, созданных шагом (их не было в `known`):
    новому customer-прогону — язык вызова, engineer-прогону — язык его
    конвейера (текущий в обоих случаях). Уже записанный язык не меняется.

    Запись — вспомогательный эффект: её сбой — одна строка в stderr, а не
    исключение, иначе из `finally` он подменил бы причину сбоя шага."""
    for run_id in sorted(set(rs.all_run_ids()) - known):
        state = _load_run(run_id)
        if state is None or state.repo != repo:
            continue
        try:
            run_language.store(rs.run_dir(run_id), i18n.current())
        except OSError as err:
            message = t("язык прогона {run_id} не записан: {err}")
            say(message.format(run_id=run_id, err=err), 0, err=True)


def _pending_dir(cwd: Path, subject: str | None, *, register: bool) -> Path | None:
    """Каталог прогона, который продолжит `dfl run`: активный личный, иначе
    enterprise (engineer-прогон, если он есть); прогона нет — `None`.
    Неоднозначность тем (`--subject`) — `DflError`, как у `dfl run`;
    `register=False` (`pending`) репо не регистрирует."""
    target = user_targets.register(cwd) if register else _registered_target(cwd)
    slug = user_targets.slug_from_url(target.repo_url)
    active = personal_state.active_for(slug, subject=subject)
    if active is not None:
        return personal_state.run_dir(active.run_id)
    runs, _ = _repo_runs(target.repo)
    try:
        cust = _select_customer(runs, subject)
    except NoUnfinished:
        return None
    if cust is None:
        return None
    return rs.run_dir((_engineer_of(cust, runs) or cust).run_id)


def _pending_lines(rec: dict, *, answered: bool = False) -> list[str]:
    """Вывод `dfl pending` по записи `pending.json`; ответ уже записан —
    вместо приглашения ответить `pending.ANSWERED`."""
    lines = [str(rec.get("text", ""))]
    for n, option in enumerate(rec.get("options") or [], start=1):
        lines.append(f"  {n}. {option}")
    lines += [t("ссылка: {link}").format(link=link) for link in rec.get("links") or []]
    if rec.get("accepts"):
        lines.append(t("принимается: {accepts}").format(accepts=rec["accepts"]))
    if answered:
        lines.append(t(pending.ANSWERED))
        return lines
    if rec.get("kind") == pending.INTERVIEW_PERSONAL:
        reply = t(pending.PERSONAL_ANSWER_HINT)
    else:
        reply = t("ответ: dfl reply --id {qid} --text '…'")
    lines.append(reply.format(qid=rec.get("id", "")))
    return lines


def pending_cmd(cwd: Path, subject: str | None, *, as_json: bool) -> int:
    """`dfl pending`: вопрос, на котором прогон ждёт человека (код 0)."""
    run_dir = _pending_dir(cwd, subject, register=False)
    if run_dir is not None:
        _run_dir_language(run_dir)
    rec = pending.load(run_dir) if run_dir is not None else None
    done = run_dir is not None and pending.answered(run_dir)
    if as_json:
        out = None if rec is None else {**rec, "answered": done}
        say(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    if rec is None:
        say(t("вопросов нет"))
        return 0
    for line in _pending_lines(rec, answered=done):
        say(line)
    return 0


def reply_cmd(cwd: Path, subject: str | None, qid: str, text: str) -> int:
    """`dfl reply`: записать ответ на ждущий вопрос `qid`; дальше — `dfl run`."""
    run_dir = _pending_dir(cwd, subject, register=True)
    if run_dir is None:
        raise DflError(t(pending.NO_PENDING))
    _run_dir_language(run_dir)
    try:
        with run_lock.run_lock(run_dir.name):
            pending.record(run_dir, qid, text)
    except run_lock.LockBusy as exc:
        raise DflError(_lock_busy(exc)) from exc
    except pending.PendingError as exc:
        raise DflError(str(exc)) from exc
    say(t(pending.ANSWERED))
    return 0


def _personal_run(cwd: Path, subject: str | None) -> personal_state.PersonalRun:
    """Активный личный прогон репо; нет — отказ `NO_PERSONAL_RUN`."""
    target = _registered_target(cwd)
    slug = user_targets.slug_from_url(target.repo_url)
    run = personal_state.active_for(slug, subject=subject)
    if run is None:
        raise DflError(t(NO_PERSONAL_RUN))
    return run


def note_cmd(
    cwd: Path,
    subject: str | None,
    qid: str,
    role: str,
    text: str,
    options: tuple[str, ...],
) -> int:
    """`dfl note`: реплика разговора в журнал интервью личного прогона."""
    run = _personal_run(cwd, subject)
    run_dir = personal_state.run_dir(run.run_id)
    try:
        with run_lock.run_lock(run_dir.name):
            remote_interview.note(
                run_dir, qid, role, text, options, lang=_run_language(run)
            )
    except run_lock.LockBusy as exc:
        raise DflError(_lock_busy(exc)) from exc
    except (pending.PendingError, ValueError) as exc:
        raise DflError(str(exc)) from exc
    say(t("реплика записана"))
    return 0


def _read_brief_file(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        message = t(BRIEF_FILE_REFUSAL).format(path=path, error=exc)
        raise DflError(message) from exc


def brief_cmd(
    cwd: Path,
    subject: str | None,
    qid: str,
    path: Path,
    *,
    accept_uncovered: bool,
) -> int:
    """`dfl brief`: сдать бриф; 0 — принят (ждём «Верно?»), 1 — проблемы."""
    run = _personal_run(cwd, subject)
    run_dir = personal_state.run_dir(run.run_id)
    data = _read_brief_file(path)
    try:
        with run_lock.run_lock(run_dir.name):
            done = remote_interview.submit(
                run_dir,
                qid,
                data,
                subject=run.subject,
                accept_uncovered=accept_uncovered,
                lang=_run_language(run),
            )
    except run_lock.LockBusy as exc:
        raise DflError(_lock_busy(exc)) from exc
    except (pending.PendingError, st.FormError) as exc:
        raise DflError(str(exc)) from exc
    if not done.ok:
        say(t(remote_interview.BRIEF_PROBLEMS))
        for problem in done.problems:
            say(problem)
        return 1
    say(done.summary)
    say(pending.wait_text(run_dir))
    return 0


def resolve_review(flag: str | None, stages: tuple[str, ...]) -> tuple[str, ...]:
    """Этапы с паузой нового прогона: флаг `--review` сильнее конфига
    (`[review] pause_after`); имя конфига, чужое пути, молча отбрасывается,
    неизвестное флагу — отказ с перечнем допустимых. Паузы конфига при
    авторе не claude отбрасываются с предупреждением (флаг отказывает `run`). Значение каноническое —
    порядок этапов пути, без повторов: его записывают и с ним сравнивают."""
    if flag is not None:
        try:
            chosen = rp.parse_flag(flag, stages)
        except rp.ReviewError as exc:
            raise DflError(str(exc)) from exc
    else:
        names = getattr(df_config.load(), "review_pause_after", ())
        chosen = rp.from_config(tuple(names), stages)
        if chosen and not _author_is_claude():
            say(t(REVIEW_CONFIG_DROPPED))  # RF-a: не блокирует прогон
            return ()
    return tuple(stage for stage in stages if stage in chosen)


def _review_selected(flag: str | None, track: str | None = None) -> bool:
    """Флаг `--review` выбирает хоть один этап (`all` или непустой список, не
    `none`); неизвестное имя — отказ «неизвестный этап» раньше проверки
    автора. Перечень допустимых — этапы пути `track`; путь не выбран — по
    обоим путям раздельно."""
    if flag is None or flag.strip().casefold() == "none":
        return False
    if flag.strip().casefold() == "all":
        return True
    stages = TRACK_STAGES.get(track or "")
    try:
        return bool(rp.parse_flag(flag, stages or ALL_STAGES))
    except rp.ReviewError as exc:
        if stages:
            raise DflError(str(exc)) from exc
        names = [n.strip() for n in flag.split(",") if n.strip()]
        unknown = ", ".join(n for n in names if n not in ALL_STAGES)
        raise DflError(
            t(
                "неизвестный этап: {unknown}; допустимы: личный путь: "
                "{personal}; enterprise: {enterprise}"
            ).format(
                unknown=unknown,
                personal=", ".join(rp.PERSONAL_STAGES),
                enterprise=", ".join(rp.ENTERPRISE_STAGES),
            )
        ) from exc


def _check_review(
    flag: str | None, recorded: tuple[str, ...] | list[str], stages: tuple[str, ...]
) -> None:
    """Продолжение прогона: `--review`, расходящийся с записанным, — отказ."""
    if flag is None or resolve_review(flag, stages) == tuple(recorded):
        return
    shown = ", ".join(recorded) or t("без пауз")
    raise DflError(t(REVIEW_FIXED).format(recorded=shown))


def _review_argv(stages: tuple[str, ...] | list[str]) -> list[str]:
    """`--review-pause a,b` для `spec_loop`; без пауз — argv прежний."""
    return ["--review-pause", ",".join(stages)] if stages else []


def _personal(
    target: user_targets.UserTarget,
    subject: str | None,
    track: str | None,
    review: str | None = None,
) -> int | None:
    """Код шага личного пути или `None` — дальше enterprise-путь.

    Без `subject` — активный личный прогон репо (RF-4: он важнее
    enterprise-прогонов). С `subject` — активный личный прогон той же темы;
    иначе новая тема: тип — `track`, вопрос (только в терминале и только для
    темы без enterprise-прогона), без терминала — enterprise, как прежде,
    с подсказкой про `--track personal`. Явный `--track`, противоречащий
    найденному (личный прогон при `enterprise`; `personal` без темы и без
    личного прогона), — отказ, а не молчаливое игнорирование."""
    slug = user_targets.slug_from_url(target.repo_url)
    active = personal_state.active_for(slug, subject=subject)
    if active is not None:
        if track == "enterprise":
            raise DflError(
                t(TRACK_ENTERPRISE_TAKEN).format(
                    subject=active.subject, run_id=active.run_id
                )
            )
        _check_review(review, active.review_pause, rp.PERSONAL_STAGES)
        # язык прогона, а не вызова: `_continued_run` мог прогон не найти
        # (клон под другим именем) — текст и id вопроса паузы не должны
        # зависеть от этого (ревью #809)
        with i18n.language(active.language):
            return _advance_personal(active)
    if subject is None:
        if track == "personal":
            raise DflError(t(TRACK_NEEDS_SUBJECT))
        return None
    new = _new_subject(target.repo, subject)
    if track == "personal" and not new:
        raise DflError(t(TRACK_PERSONAL_TAKEN).format(subject=subject))
    if track is None and new:
        if not _track_tty():
            say(t(TRACK_NO_TTY_HINT))
            return None
        track = _ask_track(ic.stdin_read)
        if track is None:
            say(t(TRACK_STOPPED))
            return 0
    if track != "personal":
        return None
    run = personal_state.new_personal_run(
        subject,
        target.repo,
        slug,
        str(target.path),
        date.today(),
        resolve_review(review, rp.PERSONAL_STAGES),
        manual_checks=True,
        language=i18n.current(),
    )
    personal_state.save(run)
    say(t("личный прогон {run_id}").format(run_id=run.run_id), 1)
    return _advance_personal(run)


def _track_tty() -> bool:
    """Можно спросить тип проекта: stdin — терминал (подменяется в тестах;
    отдельно от `_is_tty`, чтобы тесты разговора enterprise не получали
    вопроса)."""
    return sys.stdin.isatty()


def _new_subject(repo: str, subject: str) -> bool:
    """Темы нет среди customer-прогонов репо (их продолжение — без вопроса)."""
    runs, _ = _repo_runs(repo)
    return not any(_frame(s) == "customer" and s.subject == subject for s in runs)


def _ask_track(read: ic.Read) -> str | None:
    """Вопрос о типе проекта; ответ номером. `None` — EOF или `/стоп`."""
    while True:
        say(t(TRACK_QUESTION))
        for n, option in enumerate(TRACK_OPTIONS, start=1):
            say(f"{n}. {t(option)}")
        text = ic.read_answer(read, quick=str.isdigit)
        if text is None:
            return None
        text = text.strip()
        if text.isdigit() and 1 <= int(text) <= len(TRACKS):
            return TRACKS[int(text) - 1]
        say(t(TRACK_RETRY))


def _advance_personal(run: personal_state.PersonalRun) -> int:
    """`advance` с настоящими терминалом, агентом и эффектами.

    Под `runlog.captured` — каждый эффект (git/gh/spec-runner, автор узла,
    edge-check, агент), а не весь `advance`: вопросы интервью и разбора
    замечаний (`say` + `read`) идут на экран, как у `_run_chatting`, где
    разговор тоже вне перехвата."""
    return personal_flow.advance(
        run,
        cast(Ops, _QuietOps(RealOps())),
        read=ic.stdin_read,
        agent=_quiet(st.claude_agent(df_config.load().author_model)),
        launch=_quiet(launch_author),
        check=_quiet(run_check),
        remote=not _track_tty(),
    )


def _quiet[**P, R](fn: Callable[P, R]) -> Callable[P, R]:
    """`fn`, вызов которого идёт под `runlog.captured` (вывод потомков — в лог)."""

    @functools.wraps(fn)
    def call(*args: P.args, **kwargs: P.kwargs) -> R:
        with runlog.captured(_LOG, verbosity()):
            return fn(*args, **kwargs)

    return call


class _QuietOps:
    """Обёртка `Ops`: каждый метод — под `runlog.captured` (`_quiet`)."""

    def __init__(self, ops: object) -> None:
        self._ops = ops

    def __getattr__(self, name: str) -> object:
        attr = getattr(self._ops, name)
        return _quiet(attr) if callable(attr) else attr


def _run_chatting(
    target: user_targets.UserTarget,
    subject: str | None,
    role: str,
    review: str | None = None,
) -> int:
    """Шаг конвейера; ждёт ответа — интервью разговором и снова шаг.

    Прогон, остановленный неполным интервью (findings 10/11), тоже ведётся
    разговором (добор тем), но один раз за вызов: человек мог оставить темы
    пустыми. Подсказки раннера (`discovery answer …`, `make …`) не
    печатаются: вопрос показывает сам цикл.

    Ждёт ответа вопрос разбора edge-check (`pending.EDGE`) — начального шага
    нет: resume из `stopped_review` заново провёл бы платную проверку
    неизменного узла; разбор продолжает записанный круг."""
    if _edge_waiting(target.repo, subject):
        code = _resolve_rounds(target, subject, role, 1)
        return _owner_review_rounds(target, subject, role, code)
    with runner.quiet_interview_hints():
        code = _step(target, subject, role, chatting=True, review=review)
        incomplete = True
        while (state := _waiting_run(target.repo, subject, incomplete)) is not None:
            incomplete = False
            if _converse(state) is ic.ChatResult.STOPPED:
                say(t(CHAT_STOPPED))
                return 0
            code = _step(target, subject, role, chatting=True, review=review)
    code = _resolve_rounds(target, subject, role, code)
    return _owner_review_rounds(target, subject, role, code)


def _resolve_rounds(
    target: user_targets.UserTarget,
    subject: str | None,
    role: str,
    code: int,
    *,
    remote: bool = False,
) -> int:
    """Стоп edge-check с находками — разбор разговором и снова шаг, не больше
    `er.MAX_ROUNDS` кругов; не сошлось — сводка (спека Ц4).

    Разбор не начался или остановлен — прежняя подсказка «что править»
    (`_report_step` её отложил) и код шага. Вопрос ушёл в `pending.json`
    (`WAITING`, без терминала) — строка ожидания и код 0; номер круга
    хранится в `er.WAIT_FILE` (слот волны), следующий `dfl run` продолжает
    этот круг, а не начинает с первого (§5.6 п.5). `remote` — повторный шаг
    без разговора интервью."""
    seen: set[tuple[str, str, str]] = set()
    calls = er.PaidCalls()
    rounds: int | None = None
    while (state := _review_run(target.repo, subject)) is not None:
        rd, slot = rs.run_dir(state.run_id), _wave_slot(state)
        if rounds is None:
            rounds = _saved_rounds(rd, slot)
        keys = er.stop_keys(state)
        if rounds == er.MAX_ROUNDS and keys:
            er.wait_clear(rd, slot)
            _say_not_converged(keys, seen, calls)
            return code
        if remote and not _resolvable(state):
            # разбирать нечего: «что править» уже сказал шаг (`_report_step`)
            if calls.spent():
                say(calls.line())
            return code
        outcome = (
            _resolve(state, rounds + 1, calls)
            if rounds < er.MAX_ROUNDS
            else er.Outcome.NOT_APPLICABLE
        )
        if outcome is er.Outcome.WAITING:  # круг записан в слот (`_resolve`)
            say(pending.wait_text(rd, _reply_subject(state)))
            if calls.spent():
                say(calls.line())
            return 0
        er.wait_clear(rd, slot)
        if outcome not in (er.Outcome.REVISED, er.Outcome.OVERRIDDEN):
            _say_next(state)
            if calls.spent():
                say(calls.line())
            return code
        rounds += 1
        seen |= keys
        code = _step(target, subject, role, chatting=not remote, resolving=remote)
        if _edge_ran(state):
            calls.check += 1
        say(calls.line(), 1)
    return code


def _wave_slot(state: rs.RunState) -> str:
    """Слот ожидающего круга волны в `er.WAIT_FILE`."""
    return f"wave-{state.wave}"


def _saved_rounds(rd: Path, slot: str) -> int:
    """Кругов, пройденных до ожидающего: записанный круг ждёт ответа и ещё
    не пройден; записи нет — 0."""
    saved = er.wait_load(rd, slot) or {}
    try:
        return max(0, min(er.MAX_ROUNDS, int(saved.get("round", 1)) - 1))
    except (TypeError, ValueError):
        return 0


def _edge_waiting(repo: str, subject: str | None) -> bool:
    """Прогон стоит на разбираемом стопе проверки и ждёт ответа на вопрос
    разбора edge-check (`pending.EDGE`)."""
    state = _review_run(repo, subject)
    if state is None or not _resolvable(state):
        return False
    rec = pending.load(rs.run_dir(state.run_id)) or {}
    return rec.get("kind") == pending.EDGE


def _resolvable(state: rs.RunState) -> bool:
    """Стоп edge-check с находками, которые разбор может разобрать."""
    return state.status == sf.EDGE and er.applicable_findings(state) is not None


def _edge_ran(state: rs.RunState) -> bool:
    """Повторный шаг дошёл до edge-check волны `state`: op `edge-<w>` есть.

    `runner.resume` из `stopped_review` снимает этот op и файл стопа
    (`_STOPPED_RESET_OPS`, `_drop_findings_of`), заново op создаёт только
    `_step_edge`; стоп раньше (гейт, автор, коммит) — платной проверки не
    было."""
    try:
        now = rs.load(state.run_id)
    except (OSError, ValueError, TypeError):
        return False
    return runner.wave_key(state, "edge") in now.ops


def _review_run(repo: str, subject: str | None) -> rs.RunState | None:
    """Прогон конвейера (engineer, иначе customer) в `stopped_review` или `None`."""
    state = _current_run(repo, subject)
    return state if state is not None and state.status == sf.EDGE else None


def _current_run(repo: str, subject: str | None) -> rs.RunState | None:
    """Текущий прогон конвейера темы: engineer, иначе customer; нет — `None`."""
    runs, _ = _repo_runs(repo)
    try:
        cust = _select_customer(runs, subject)
    except DflError:
        return None
    if cust is None:
        return None
    return _engineer_of(cust, runs) or cust


# --- пауза просмотра enterprise-волны (#768) ---------------------------------


def _owner_review_rounds(
    target: user_targets.UserTarget,
    subject: str | None,
    role: str,
    code: int,
    *,
    remote: bool = False,
) -> int:
    """Пауза просмотра волны (`WAITING_OWNER_REVIEW`): замечания владельца
    к выбранным узлам, затем op паузы и шаг (resume) — пока прогон снова
    встаёт на паузу. Кругов без ограничения: каждый — решение человека.

    Правка сбрасывает проверку волны: повторный шаг проверяет её заново
    (стоп проверки — разбор `_resolve_rounds`), и пауза показывается снова.
    `/стоп` — код 0, стоп правки — 1; число платных вызовов печатается.

    `remote` — без терминала (#766): «дальше», замечания и ответы на вопрос
    об удалении приходят через `dfl reply` (`pending.asker` каталога
    прогона), вопрос ждёт — код 0. Стоп проверки после правки разбирается
    так же (`_resolve_rounds` с `remote`): вопрос разбора ждёт `dfl reply`,
    а не новой платной проверки при следующем `dfl run`."""
    calls = er.PaidCalls()
    while (state := _owner_review_run(target.repo, subject)) is not None:
        ask = pending.asker(rs.run_dir(state.run_id)) if remote else None
        stopped = _owner_pause(state, calls, ask)
        if stopped is not None:
            if calls.spent():
                say(calls.line())
            return stopped
        revised = _pause_revised(state.run_id)
        code = _step(target, subject, role, chatting=not remote, resolving=remote)
        if revised and _edge_ran(state):
            calls.check += 1
        if calls.spent():
            say(calls.line())
        code = _resolve_rounds(target, subject, role, code, remote=remote)
    return code


def _owner_review_run(repo: str, subject: str | None) -> rs.RunState | None:
    """Прогон на паузе просмотра, ещё не пройденной, или `None`."""
    state = _current_run(repo, subject)
    if state is None or state.status != runner.WAITING_OWNER_REVIEW:
        return None
    return None if runner.review_pause_passed(state) else state


def _pause_files(state: rs.RunState) -> list[tuple[str, Path]]:
    """Выбранные для просмотра узлы волны и их файлы в рабочем дереве."""
    bundle = Path(state.target_dir) / state.bundle_dir
    return [
        (kind, bundle / filename)
        for _key, kind, filename in runner._author_steps_for(state)
        if kind in state.review_pause
    ]


def _say_owner_review_wait(repo: str, subject: str | None, *, tty: bool) -> None:
    """Пауза без цикла замечаний не пропускается: подсказка со ссылками на
    файлы волны — без терминала или (`tty`) с автором не claude."""
    state = _owner_review_run(repo, subject)
    if state is None:
        return
    files = _pause_files(state)
    _remember_shown(state, files)
    links = orv.links(p for _k, p in files)
    if tty:
        say(t(OWNER_NEEDS_CLAUDE).format(links=links))
        return
    labels = stage_labels(i18n.current())
    label = ", ".join(labels[kind] for kind, _path in files)
    say(t(orv.NO_TTY).format(label=label, links=links))


def _owner_pause(
    state: rs.RunState, calls: er.PaidCalls, ask: pending.Ask | None = None
) -> int | None:
    """Один показ паузы: узлы волны по очереди (W4 — оба подряд). `None` —
    пауза пройдена и op записан; иначе код выхода."""
    files = _pause_files(state)
    _remember_shown(state, files)
    for stage, path in files:
        stopped = _owner_node(state, stage, path, calls, ask)
        if stopped is not None:
            return stopped
    _write_pause_op(state, complete=True)
    return None


def _owner_node(
    state: rs.RunState,
    stage: str,
    path: Path,
    calls: er.PaidCalls,
    ask: pending.Ask | None = None,
) -> int | None:
    """Узел на паузе: недоигранные замечания (RF-1: без вопроса) или ответ
    на экране паузы; правка принята — op помечен «правлено», затем
    замечания «применены». «Дальше» после ручной правки файла (хэш ≠
    снятому при показе) — тоже «правлено»: перепроверка и пауза снова.
    `ask` — без терминала (#766): «дальше» и замечания через `dfl reply`;
    вопрос об удалении ждёт ответа (`WAITING` — код 0), кандидат правки —
    в каталоге прогона. `None` — дальше; иначе код (0 — пауза)."""
    rd = rs.run_dir(state.run_id)
    label = stage_labels(i18n.current())[stage]
    batch = rp.pending(rd, stage)
    if not batch:
        answer = _owner_answer(state, stage, label, path, ask)
        if answer is None:
            return 0
        if not answer:
            if _edited_on_pause(state, stage, path):
                _write_pause_op(state, complete=False)  # перепроверка и пауза снова
            return None
        rp.record(rd, stage, answer)
        batch = rp.pending(rd, stage)
    say(t("замечания к этапу «{label}» — правка").format(label=label))
    outcome, detail = orv.revise_by_owner(
        path,
        orv.decisions(batch, lang=i18n.current()),
        revise=functools.partial(_owner_revise, state, stage, path, calls),
        read=ic.stdin_read,
        ask=ask,
        store=rd,
        stage=stage,
        lang=i18n.current(),  # указания автору — на языке прогона (ревью #860)
    )
    if outcome == orv.ACCEPTED:
        _write_pause_op(state, complete=False)  # до «применено»: правка не теряется
        rp.mark_applied(rd, stage, len(batch))
        if ask is not None:
            _ack(state, stage)  # узел этой паузы доигран: W4 — к следующему
        return None
    if outcome == orv.WAITING:
        say(detail)
        return 0
    if outcome == orv.PAUSED:
        say(t(OWNER_REVIEW_PAUSED).format(label=label))
        return 0
    if outcome == orv.UNCLEAR:
        rp.mark_dropped(rd, stage, len(batch))
        say(t(orv.UNCLEAR_REMARK).format(ids=detail))
        return 1
    say(t("{detail} — продолжить: dfl run").format(detail=detail))
    return 1


def _owner_answer(
    state: rs.RunState,
    stage: str,
    label: str,
    path: Path,
    ask: pending.Ask | None,
) -> str | None:
    """Ответ на экране паузы узла: `""` — «дальше»; `None` — пауза (строка
    о ней уже напечатана). Терминал: записанный `dfl reply` берётся вместо
    ввода, живой ответ снимает вопрос (терминал побеждает, спека §5.1)."""
    if ask is not None:
        return _owner_answer_remote(state, stage, label, path, ask)
    if stage in _acked(state):
        return ""
    rd = rs.run_dir(state.run_id)
    q = rp.question(stage, label, [path])
    recorded = pending.take(rd, q)
    if recorded is not None:
        return rp.reply_text(recorded)
    answer = rp.ask(label, [path], read=ic.stdin_read)
    if answer is None:
        say(t(OWNER_REVIEW_PAUSED).format(label=label))
        return None
    pending.discard(rd)
    return answer


def _acked_path(state: rs.RunState) -> Path:
    return rs.run_dir(state.run_id) / REVIEW_ACKED


def _acked(state: rs.RunState) -> list[str]:
    """Узлы волны, на которые «дальше» уже получено (W4: по одному на вызов)."""
    try:
        data = json.loads(_acked_path(state).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, dict) or data.get("wave") != state.wave:
        return []
    stages = data.get("stages")
    return [str(x) for x in stages] if isinstance(stages, list) else []


def _owner_answer_remote(
    state: rs.RunState,
    stage: str,
    label: str,
    path: Path,
    ask: pending.Ask,
) -> str | None:
    """Ответ узла без терминала: `""` — «дальше», текст — замечания.
    «Дальше» запоминается в `review-acked.json` — иначе второй узел W4
    вернул бы первый на вопрос; замечания — нет (узел ещё правится)."""
    acked = _acked(state)
    if stage in acked:
        return ""
    answer = rp.ask_remote(stage, label, [path], ask=ask)
    if answer is None:
        say(pending.wait_text(rs.run_dir(state.run_id), _reply_subject(state)))
        return None
    if not answer:
        _ack(state, stage)  # только «дальше»: узел с замечаниями ещё правится
    return answer


def _ack(state: rs.RunState, stage: str) -> None:
    """Запомнить узел волны, пройденный на этой паузе (`review-acked.json`)."""
    acked = _acked(state)
    if stage in acked:
        return
    _acked_path(state).write_text(
        json.dumps({"wave": state.wave, "stages": [*acked, stage]}) + "\n",
        encoding="utf-8",
    )


def _owner_revise(
    state: rs.RunState,
    stage: str,
    path: Path,
    calls: er.PaidCalls,
    before: str,
    decisions: str,
) -> str | None:
    """Один вызов автора по замечаниям владельца; сбой — причина."""
    calls.revise += 1
    call = AuthorCall(
        run_id=state.run_id,
        run_dir=os.path.realpath(rs.run_dir(state.run_id)),
        target_dir=state.target_dir,
        bundle_dir=state.bundle_dir,
        filename=path.name,
    )
    none = _NO_FINDINGS[i18n.current()]
    outcome = _revise(call, stage, state.subject, before, none, decisions)
    if outcome.code != 0:
        return t("правка {name} не состоялась: {why}").format(
            name=path.name, why=outcome.reason or outcome.code
        )
    return None


def _revise(
    call: AuthorCall,
    kind: str,
    subject: str,
    current: str,
    findings: str,
    decisions: str,
) -> LaunchOutcome:
    """Граница автора (подменяется в тестах)."""
    return RealOps().revise(call, kind, subject, current, findings, decisions)


def _pause_revised(run_id: str) -> bool:
    """Op паузы текущей волны несёт `revised` (правки за эту паузу)."""
    state = rs.load(run_id)
    op = state.ops.get(runner.wave_key(state, runner.REVIEW_PAUSE)) or {}
    return bool(op.get("revised"))


def _digest(path: Path) -> str:
    """sha256 файла; нет файла — пустая строка."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def _shown_digests(state: rs.RunState) -> dict[str, str]:
    """Хэши узлов текущей волны, снятые при первом показе паузы."""
    try:
        data = json.loads((rs.run_dir(state.run_id) / REVIEW_SHOWN).read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("wave") != state.wave:
        return {}
    digests = data.get("digests")
    return digests if isinstance(digests, dict) else {}


def _remember_shown(state: rs.RunState, files: list[tuple[str, Path]]) -> None:
    """Запомнить хэши узлов при первом показе паузы волны (повторный показ
    их не переписывает: правка между показами — тоже правка). Сбрасывает
    запись `_write_pause_op` при пройденной паузе."""
    digests = _shown_digests(state)
    for stage, path in files:
        digests.setdefault(stage, _digest(path))
    (rs.run_dir(state.run_id) / REVIEW_SHOWN).write_text(
        json.dumps({"wave": state.wave, "digests": digests}) + "\n",
        encoding="utf-8",
    )


def _edited_on_pause(state: rs.RunState, stage: str, path: Path) -> bool:
    """Файл узла изменён с первого показа паузы (ручная правка владельца)."""
    shown = _shown_digests(state).get(stage)
    return shown is not None and shown != _digest(path)


def _write_pause_op(state: rs.RunState, *, complete: bool) -> None:
    """Op паузы волны под блокировкой прогона: `started` с `revised=True`
    сразу после принятой правки (переживает `/стоп` до конца паузы),
    `completed` — когда пауза пройдена; `revised` не сбрасывается."""
    try:
        with run_lock.run_lock(state.run_id):
            now = rs.load(state.run_id)
            if now.status != runner.WAITING_OWNER_REVIEW or now.wave != state.wave:
                raise DflError(
                    t(
                        "прогон {run_id} уже не на паузе просмотра волны {wave} — "
                        "повторите dfl run"
                    ).format(run_id=state.run_id, wave=state.wave)
                )
            key = runner.wave_key(now, runner.REVIEW_PAUSE)
            revised = not complete or bool((now.ops.get(key) or {}).get("revised"))
            if complete:
                rs.op_complete(now, key, revised=revised)
                (rs.run_dir(now.run_id) / REVIEW_SHOWN).unlink(missing_ok=True)
                _acked_path(now).unlink(missing_ok=True)
            else:
                rs.op_start(now, key, revised=True)
    except run_lock.LockBusy as exc:
        raise DflError(_lock_busy(exc)) from exc


def _say_not_converged(
    keys: set[tuple[str, str, str]],
    seen: set[tuple[str, str, str]],
    calls: er.PaidCalls,
) -> None:
    """Сводка предела кругов: что осталось и повторяется ли (devtools#728)."""
    named = ", ".join("/".join(k) for k in sorted(keys)) or "—"
    line = t("не сошлось за {rounds} круга: {named}").format(
        rounds=er.MAX_ROUNDS, named=named
    )
    if keys & seen:
        line += t("; повторяются — признак devtools#728")
    say(line)
    say(calls.line())
    say(t(NOT_CONVERGED_HINT))


def _resolve(state: rs.RunState, round_no: int, calls: er.PaidCalls) -> er.Outcome:
    """Круг разбора с настоящими терминалом, агентом и границей автора;
    без терминала вопросы — через `dfl reply` (`pending.asker`). Партия
    ожидающего круга — из слота волны; `WAITING` — круг `round_no` и его
    партия записаны в слот (`_resolve_rounds` продолжит с него)."""
    rd, slot = rs.run_dir(state.run_id), _wave_slot(state)
    saved = er.wait_load(rd, slot) or {}
    waiting = er.Waiting(batch=str(saved.get("batch") or ""))
    outcome = er.resolve(
        state,
        read=ic.stdin_read,
        agent=st.claude_agent(df_config.load().author_model),
        revise=RealOps().revise,
        round_no=round_no,
        calls=calls,
        ask=None if _is_tty() else pending.asker(rd),
        waiting=waiting,
    )
    if outcome is er.Outcome.WAITING:
        data = {"round": round_no, "node": None, "findings": []}
        er.wait_save(rd, slot, {**data, "batch": waiting.batch})
    return outcome


def _is_tty() -> bool:
    """stdin — терминал (подменяется в тестах)."""
    return sys.stdin.isatty()


def _author_is_claude() -> bool:
    return df_config.load().author_harness == "claude"


def _waiting_run(
    repo: str, subject: str | None, incomplete: bool = False
) -> rs.RunState | None:
    """Прогон конвейера (engineer, иначе customer), ждущий ответа, или `None`;
    с `incomplete` — и остановленный неполным интервью."""
    runs, _ = _repo_runs(repo)
    try:
        cust = _select_customer(runs, subject)
    except DflError:
        return None
    if cust is None:
        return None
    state = _engineer_of(cust, runs) or cust
    if state.status == WAITING or (incomplete and _stopped_incomplete(state)):
        return state
    return None


def _stopped_incomplete(state: rs.RunState) -> bool:
    """Стоп стадии Need по findings discovery (10/11): интервью неполное."""
    reason = str((state.interview or {}).get("stop_reason", ""))
    return state.status == "stopped_interview" and bool(
        INCOMPLETE_STOP_RE.match(reason)
    )


def _converse(state: rs.RunState) -> ic.ChatResult:
    """Интервью разговором; сбой агента или состояния сессии — отказ `dfl`.

    Терминал побеждает (спека §5.1): разговор идёт под замком прогона —
    `dfl run` без терминала в это время получает отказ «прогон занят»; вопрос,
    ответы и отметки прохода без терминала снимаются. Внутри `_chat` замок
    прогона никто не берёт (discovery и агент — внешние процессы)."""
    try:
        with run_lock.run_lock(state.run_id):
            _drop_remote_files(rs.run_dir(state.run_id))
            return _chat(state)
    except run_lock.LockBusy as exc:
        raise DflError(_lock_busy(exc)) from exc
    except (ic.ChatError, InterviewStateError) as exc:
        raise DflError(str(exc)) from exc


def _chat(state: rs.RunState) -> ic.ChatResult:
    """Цикл интервью с настоящими терминалом, агентом и discovery."""
    cwd = rs.run_dir(state.run_id)
    return ic.chat(
        state,
        read=ic.stdin_read,
        agent=st.claude_agent(df_config.load().author_model),
        status=lambda session_id: _discovery_status(session_id, cwd),
        send=_sender(state),
        resend=_sender(state, supersede=True),
        load=load_session,
        upstream=lambda: _upstream_text(state),
        lang=i18n.current(),
    )


def _remote_interview(
    target: user_targets.UserTarget, subject: str | None, role: str, code: int
) -> int:
    """Интервью без терминала (#766 срез 3): после шага — вопрос в pending.

    Записанные ответы (`dfl reply`) применяются по одному, пока есть ответ на
    текущий вопрос; ответа нет — вопрос ставится в `pending.json` и
    объявляется строкой «ждёт ответа» (шаг без терминала вопрос не печатает:
    до применения ответов он показал бы уже отвеченный, devtools#814; добор
    и починка — код 0). Вопросов нет, а ответ применён (прогон ждёт ответа) или
    проход по неполному стопу исчерпан — отметки стираются, шаг ещё раз (один).
    После применённого ответа шаг, остановивший интервью неполным, начинает
    свежий проход — его первый пункт ставится со строкой «ждёт ответа»; после
    исчерпанного прохода снова неполный — прежний вывод стопа. Прогона, ждущего
    интервью, нет — устаревшие вопрос интервью и отметки снимаются
    (`_drop_stale_interview`); сессия не читается — `code` без изменений
    (отметки целы, лишнего шага нет)."""
    state = _waiting_run(target.repo, subject, incomplete=True)
    if state is None:
        _drop_stale_interview(target.repo, subject)
        return code
    try:
        posted, applied = _locked_pass(state)
    except _SessionUnreadable:
        return _say_unread(state, code)
    if posted is not None:
        say(pending.wait_line(posted, _reply_subject(state)))
        return 0 if posted.kind != pending.INTERVIEW_QUESTION or applied else code
    if state.status == WAITING and not applied:
        return _say_unread(state, code)  # ждёт, а вопроса discovery не дал
    stopped = _stopped_incomplete(state)
    if not stopped and not (applied and state.status == WAITING):
        return code
    ir.clear_marks(rs.run_dir(state.run_id))
    code = _step(target, subject, role, chatting=False)
    waiting = _waiting_run(target.repo, subject, incomplete=not stopped)
    if waiting is None:
        _drop_stale_interview(target.repo, subject)
        return code
    try:
        posted, _ = _locked_pass(waiting)  # ответов нет (сняты выше): постановка
    except _SessionUnreadable:
        return _say_unread(waiting, code)
    if posted is None:
        return _say_unread(waiting, code)  # ждёт, а вопроса discovery не дал
    say(pending.wait_line(posted, _reply_subject(waiting)))
    return 0 if posted.kind != pending.INTERVIEW_QUESTION else code


def _say_unread(state: rs.RunState, code: int) -> int:
    """Вопрос не поставлен (сессия или статус discovery не прочитались):
    шаг без терминала его не печатал — текст вопроса, если статус читается,
    иначе куда смотреть и (как `_report_step`) строка лога."""
    if state.status == WAITING and not _say_question(state):
        if code == 0 and _LOG is not None:
            say(t(LOG_HINT))
    return code


def _interview_live(state: rs.RunState) -> bool:
    """Интервью прогона ещё идёт: ждёт ответа или остановлено неполным."""
    return state.status == WAITING or _stopped_incomplete(state)


def _drop_stale_interview(repo: str, subject: str | None) -> None:
    """Интервью конвейера кончилось (вне `dfl run` без терминала — например,
    `dfl correct`): снять в каталогах его прогонов вопрос интервью, ответы на
    него и отметки прохода — `dfl pending` не покажет законченное интервью.
    Вопросы других видов не трогаются; прогон занят — снимет следующий вызов."""
    runs, _ = _repo_runs(repo)
    try:
        cust = _select_customer(runs, subject)
    except DflError:
        return
    if cust is None:
        return
    for state in (cust, _engineer_of(cust, runs)):
        if state is None or _interview_live(state):
            continue
        try:
            with run_lock.run_lock(state.run_id):
                _drop_interview_files(rs.run_dir(state.run_id))
        except run_lock.LockBusy:
            continue


def _drop_interview_files(rd: Path) -> None:
    """Снять вопрос интервью с ответами и отметки прохода (замок держит
    вызывающий); вопрос другого вида остаётся."""
    rec = pending.load(rd)
    if rec is not None and rec.get("kind") in pending.INTERVIEW_KINDS:
        pending.discard(rd)
    ir.clear_marks(rd)


class _SessionUnreadable(Exception):
    """Статус или сессия discovery не прочитались — не «вопросов нет»."""


def _locked_pass(state: rs.RunState) -> tuple[pending.Question | None, bool]:
    """`_remote_pass` под замком прогона; занят (разговор в терминале) —
    отказ «прогон занят»."""
    try:
        with run_lock.run_lock(state.run_id):
            return _remote_pass(state)
    except run_lock.LockBusy as exc:
        raise DflError(_lock_busy(exc)) from exc


def _remote_pass(state: rs.RunState) -> tuple[pending.Question | None, bool]:
    """Применить записанные ответы и поставить следующий вопрос (замок держит
    вызывающий). Итог — поставленный вопрос (`None` — вопросов нет) и был ли
    применён хоть один ответ; сессия не читается — `_SessionUnreadable`."""
    rd = rs.run_dir(state.run_id)
    session_id = str((state.interview or {}).get("session_id"))
    applied = False
    while True:
        try:
            reply = _discovery_status(session_id, rd)
            view = load_session(session_id)
        except (InterviewStateError, OSError, df_config.ConfigError) as exc:
            raise _SessionUnreadable(str(exc)) from exc
        where = {
            "incomplete": _stopped_incomplete(state),
            "upstream": _upstream_text(state),
        }
        if ir.table_rows_due(reply, view, ir.load_marks(rd), **where):
            # строки таблицы из `Preference` — без вопроса, раз за проход
            resend = _sender(state, supersede=True)
            gv.send_derived(session_id, resend, load_session)
            ir.mark(rd, ir.TABLE_AUTO, "done")
            continue
        found = ir.next_question(
            reply, view, ir.load_marks(rd), **where, lang=i18n.current()
        )
        if found is None:
            rec = pending.load(rd)  # вопрос, которого проход больше не ставит
            if rec is not None and rec.get("kind") in pending.INTERVIEW_KINDS:
                pending.discard(rd)
            return None, applied
        q, data = found
        text = pending.take(rd, q)
        if text is None:
            pending.post(rd, q, data)
            return q, applied
        _apply_remote(state, q, data, text, view)
        applied = True


def _apply_remote(
    state: rs.RunState, q: pending.Question, data: dict, text: str, view: SessionView
) -> None:
    """Применить ответ `dfl reply` на вопрос `q`; пункт добора или починки —
    отметка прохода. Отказ discovery или ответ не того вида — вопрос снова в
    `pending.json` (с данными `data`) и `DflError`."""
    rd = rs.run_dir(state.run_id)
    try:
        reason = ir.apply_reply(
            pending.as_dict(q),
            text,
            view,
            send=_sender(state),
            resend=_sender(state, supersede=True),
        )
    except ValueError as exc:
        pending.post(rd, q, data)
        raise DflError(str(exc)) from exc
    if reason is not None:
        pending.post(rd, q, data)
        raise DflError(
            t("discovery не принял ответ ({reason}) — dfl pending").format(
                reason=reason
            )
        )
    if q.kind != pending.INTERVIEW_QUESTION:
        how = "skipped" if ic.is_skip(text) else "done"
        ir.mark(rd, q.key, how)


def _drop_remote(state: rs.RunState) -> None:
    """Терминал победил: под замком снять устаревшие вопрос, ответы и отметки
    прохода без терминала (следующий `dfl run` поставит вопрос заново)."""
    try:
        with run_lock.run_lock(state.run_id):
            _drop_remote_files(rs.run_dir(state.run_id))
    except run_lock.LockBusy as exc:
        raise DflError(_lock_busy(exc)) from exc


def _drop_remote_files(rd: Path) -> None:
    """Снять вопрос, ответы и отметки прохода (замок держит вызывающий)."""
    pending.discard(rd)
    ir.clear_marks(rd)


def _upstream_text(state: rs.RunState) -> str:
    """customer-бриф engineer-прогона (`upstream.md`); нет — пусто."""
    try:
        return (rs.run_dir(state.run_id) / iv.UPSTREAM_REL).read_text("utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _sender(
    state: rs.RunState, *, supersede: bool = False
) -> Callable[[str, str], iv.DiscoveryReply]:
    """`send(question_id, yaml)`: временный файл в каталоге прогона →
    `discovery answer --question <id>` (`--supersede` — для поправок), файл
    удаляется."""
    interview = state.interview or {}
    session_id = str(interview.get("session_id"))
    role = str(interview.get("stakeholder_role"))
    cwd = rs.run_dir(state.run_id)

    def send(question_id: str, payload: str) -> iv.DiscoveryReply:
        fd, name = tempfile.mkstemp(prefix="answer-", suffix=".yaml", dir=cwd)
        path = Path(name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            return _discovery_answer(
                session_id, role, path, cwd, question=question_id, supersede=supersede
            )
        finally:
            path.unlink(missing_ok=True)

    return send


def _step(
    target: user_targets.UserTarget,
    subject: str | None,
    role: str,
    *,
    chatting: bool,
    review: str | None = None,
    resolving: bool = False,
) -> int:
    """Шаг enterprise-конвейера. Выбор этапов с паузой (`review`) пишется в
    новый customer-прогон и переходит в engineer-прогон (`_brief_step`).
    `resolving` — за шагом без разговора идёт разбор замечаний edge-check
    (`_resolve_rounds`): разбираемый стоп (`_resolvable`) — без подсказки
    «что править».

    Шаг сбросил стоп проверки (resume снял и заново провёл edge-check) —
    ждущий круг волны устарел: слот снят, новые находки — с круга 1."""
    before = _current_run(target.repo, subject)
    mark = _stop_mark(before)
    code = _step_once(
        target, subject, role, chatting=chatting, review=review, resolving=resolving
    )
    if before is not None and _stop_mark(before) != mark:
        er.wait_clear(rs.run_dir(before.run_id), _wave_slot(before))
    return code


def _stop_mark(state: rs.RunState | None) -> tuple[int, int] | None:
    """След файла стопа проверки (`edge-findings.txt`): resume его снимает,
    новая проверка пишет заново — след меняется."""
    if state is None:
        return None
    try:
        st_ = (rs.run_dir(state.run_id) / sf.FILE_OF_STATUS[sf.EDGE]).stat()
    except OSError:
        return None
    return (st_.st_ino, st_.st_mtime_ns)


def _step_once(
    target: user_targets.UserTarget,
    subject: str | None,
    role: str,
    *,
    chatting: bool,
    review: str | None,
    resolving: bool,
) -> int:
    """Тело `_step`: один шаг конвейера."""
    repo = target.repo
    loop = functools.partial(
        _loop, cwd=target.path, chatting=chatting, resolving=resolving
    )
    runs = _readable_runs(repo)
    cust = _select_customer(runs, subject)
    if cust is None:
        pause = resolve_review(review, rp.ENTERPRISE_STAGES)
        _require_init_files(target.path)
        return loop(
            ["--subject", str(subject), "--repo", repo, "--need", "--frame",
             "customer", "--stakeholder", role, "--brief-only",
             *_review_argv(pause)]
        )  # fmt: skip
    _check_review(review, cust.review_pause, rp.ENTERPRISE_STAGES)
    eng = _engineer_of(cust, runs)
    if eng is not None:
        return _engineer_step(eng, repo, loop)
    if cust.status != "brief_ready":
        return loop(
            ["--subject", cust.subject, "--repo", repo, "--run-id", cust.run_id]
        )
    return _brief_step(cust, role, loop)


def _loop(
    argv: list[str], cwd: Path, *, chatting: bool, resolving: bool = False
) -> int:
    """`spec_loop.main` под перехватом, затем итог шага по журналу прогона.

    Итог (`_outcome`) и вопрос интервью — уровень 0, подсказка `_next_hint` —
    1, состояние (`_state_lines`) — 2. `подробно: dfl log` при остановке с
    кодом 0 печатается здесь; при ненулевом коде — в `main`."""
    before = fl.snapshot_runs()
    before_ops = _ops_by_run() if verbosity() >= 2 else {}
    known = frozenset(rs.all_run_ids())
    try:
        with runlog.captured(_LOG, verbosity()):
            code = spec_loop.main(argv)
    finally:  # и при сбое шага: каталог нового прогона мог уже появиться
        _store_language(known, _argv_value(argv, "--repo"))
    run_ids, note = fl.changed_runs(before, fl.snapshot_runs(), cwd)
    # `note` — шаг прогонов не менял, и `changed_runs` назвал свежий прогон
    # репо наугад: его итог (старая причина стопа) был бы ложным итогом шага.
    # Прогон, названный в `--run-id`, известен и так — его состояние и
    # следующий шаг печатаются без причины стопа (resume без записи run.json)
    state = _load_run(run_ids[-1]) if run_ids and not note else None
    unchanged = _argv_run(argv) if state is None else None
    if unchanged is not None:
        line = _unchanged_outcome(unchanged, code)
        ops = before_ops.get(unchanged.run_id, {})
        _report_step(
            unchanged, code, ops, chatting=chatting, line=line, resolving=resolving
        )
        return code
    if state is None:
        if code != 0:
            say(t(STEP_CODE).format(code=code))
        return code
    line = _outcome(state, code)
    _report_step(
        state,
        code,
        before_ops.get(state.run_id, {}),
        chatting=chatting,
        line=line,
        resolving=resolving,
    )
    return code


def _argv_run(argv: list[str]) -> rs.RunState | None:
    """Прогон из `--run-id` в argv шага; нет флага или не читается — `None`."""
    run_id = _argv_value(argv, "--run-id")
    return None if run_id is None else _load_run(run_id)


def _argv_value(argv: list[str], flag: str) -> str | None:
    """Значение `flag` в argv шага; нет флага или значения — `None`."""
    if flag not in argv:
        return None
    i = argv.index(flag) + 1
    return argv[i] if i < len(argv) else None


def _unchanged_outcome(state: rs.RunState, code: int) -> str:
    """Итог шага, не изменившего прогон: статус без причины стопа."""
    line = t("прогон {run_id} шагом не изменён: {status}").format(
        run_id=state.run_id, status=state.status
    )
    if code == 0:
        return line
    return t("шаг завершился с кодом {code}; {line}").format(code=code, line=line)


def _report_step(
    state: rs.RunState,
    code: int,
    before_ops: dict[str, str],
    *,
    chatting: bool,
    line: str | None,
    resolving: bool = False,
) -> None:
    """Итог шага по уровням для прогона `state`: строка итога `line`, вопрос,
    состояние, следующий шаг (на уровне 0, если он — действие человека).

    Пауза просмотра — без строки итога и следующего шага: за шагом идёт
    экран паузы `_owner_review_rounds` (разговор) или строка со ссылками
    `_say_owner_review_wait` (без терминала, автор не claude)."""
    screen = _owner_pause_next(state, code)
    if line is not None and not screen:
        say(line)
    stop = sf.load(state.run_id, state.status)
    for text, level in sf.shown(stop) if stop is not None else []:
        say(text, level)
    # без терминала вопрос объявляет `_remote_interview` — после применения
    # записанных ответов (иначе здесь вышел бы уже отвеченный, devtools#814)
    unread = (
        state.status == WAITING
        and not chatting
        and _is_tty()
        and not _say_question(state)
    )
    stopped = state.status.startswith("stopped_")
    if (stopped or unread) and code == 0 and _LOG is not None:
        say(t(LOG_HINT))  # при code != 0 строку печатает `main`: одна на вызов
    if verbosity() >= 2:
        for text in _state_lines(before_ops, state):
            say(text, 2)
    if state.status == WAITING:
        return  # как отвечать — уже сказано (вопрос) или скажет цикл
    if chatting and state.status == sf.EDGE:
        return  # вместо «поправьте» — разбор; не начнётся — скажет он
    if resolving and _resolvable(state):
        return  # без терминала: разбор через `dfl reply`
    if screen:
        return
    _say_next(state)


def _owner_pause_next(state: rs.RunState, code: int) -> bool:
    """За шагом в этом же `dfl run` последует экран паузы просмотра или
    строка ожидания со ссылками (`run` печатает её после шага без разговора)."""
    return (
        code == 0
        and state.status == runner.WAITING_OWNER_REVIEW
        and not runner.review_pause_passed(state)
    )


def _say_next(state: rs.RunState) -> None:
    """Следующий шаг: на уровне 0, если он — действие человека."""
    hint = _next_hint(state, _repo_runs(state.repo)[0])
    if hint:
        say(t("дальше: {hint}").format(hint=hint), 0 if _awaits_human(state) else 1)


def _awaits_human(state: rs.RunState) -> bool:
    """Следующий шаг — действие человека: он виден на любом уровне (спека §2)."""
    return (
        _accepted_url(state) is not None
        or chain_open(state.mode, _frame(state), state.status, state.ops)
        or state.status in HUMAN_STEP_STATUSES
        or _edit_hint(state) is not None  # правка узла по находкам (#757)
    )


def _edit_hint(state: rs.RunState) -> str | None:
    """Что править по находкам проверки, на которой стоит прогон."""
    stop = sf.load(state.run_id, state.status)
    return sf.edit_hint(state, stop) if stop is not None else None


def _outcome(state: rs.RunState, code: int) -> str | None:
    """Строка итога шага (спека §5); `None` — прогон ждёт ответа: вопрос
    печатает `_say_question` или цикл интервью (при ненулевом коде — код)."""
    if state.status == WAITING:
        return t(STEP_CODE).format(code=code) if code != 0 else None
    if state.status.startswith("stopped_"):
        cause = fl.cause_from(None, [state.run_id], [], refusals=REFUSALS)
        # «причины нет» узнаётся в обеих формах: её мог перевести `failure_log`
        none = (fl.NO_CAUSE, t(fl.NO_CAUSE))
        first = cause.strip().splitlines()[0] if cause.strip() else fl.NO_CAUSE
        first = t(fl.NO_CAUSE) if first in none else first
        if first not in none or code == 0:
            return t("прогон {run_id} остановлен: {first}").format(
                run_id=state.run_id, first=first
            )
    if code != 0:
        return t(STEP_CODE).format(code=code)
    if state.status == runner.WAITING_OWNER_REVIEW:
        return t("прогон {run_id} ждёт просмотра этапа: dfl run").format(
            run_id=state.run_id
        )
    return t("прогон {run_id}: {status}").format(
        run_id=state.run_id, status=state.status
    )


def _say_question(state: rs.RunState) -> bool:
    """Текст текущего вопроса интервью и как ответить; не прочитался —
    куда смотреть вопрос (и `False`: лог назовёт вызывающий)."""
    question = None
    session_id = (state.interview or {}).get("session_id")
    if session_id:
        try:
            reply = _discovery_status(str(session_id), rs.run_dir(state.run_id))
            question = ic.current_question(reply)
        except (InterviewStateError, OSError, df_config.ConfigError):
            question = None  # нет закреплённого discovery — тоже «не прочитался»
    if question is None:
        say(
            t("прогон {run_id} ждёт ответа; вопрос: dfl interview").format(
                run_id=state.run_id
            )
        )
        return False
    say(question.text)
    say(t(ANSWER_HINT))
    say(t(ANSWER_FORMAT), 1)
    return True


def _state_lines(before_ops: dict[str, str], state: rs.RunState) -> list[str]:
    """Краткое состояние (уровень 2): прогон и шаги, пройденные за вызов."""
    head = f"{state.run_id} · {_frame(state) or '-'} · {state.status}"
    if state.pr is not None:
        head += f" · PR #{state.pr}"
    if state.wave:
        head += t(" · волна {wave}").format(wave=state.wave)
    now = _op_statuses(state)
    steps = [key for key, status in now.items() if before_ops.get(key) != status]
    listed = ", ".join(steps) if steps else "—"
    return [head, t("шаги: {steps}").format(steps=listed)]


def _op_statuses(state: rs.RunState) -> dict[str, str]:
    """`ops` прогона: ключ → статус операции."""
    return {
        key: str(op.get("status", "")) if isinstance(op, dict) else str(op)
        for key, op in state.ops.items()
    }


def _ops_by_run() -> dict[str, dict[str, str]]:
    """Статусы `ops` всех читаемых прогонов — снимок до шага."""
    try:
        run_ids = rs.all_run_ids()
    except (OSError, ValueError):
        return {}
    out: dict[str, dict[str, str]] = {}
    for run_id in run_ids:
        state = _load_run(run_id)
        if state is not None:
            out[run_id] = _op_statuses(state)
    return out


def _load_run(run_id: str) -> rs.RunState | None:
    """Журнал прогона или `None`, если не читается (итог — подсказка)."""
    try:
        return rs.load(run_id)
    except (OSError, ValueError, TypeError, KeyError):
        return None


def _readable_runs(repo: str) -> list[rs.RunState]:
    """Прогоны репо; нечитаемый журнал где угодно — отказ (Ruling 3)."""
    runs, broken = _repo_runs(repo)
    if broken:
        dirs = ", ".join(str(rs.run_dir(b)) for b in broken)
        raise DflError(
            t(
                "журнал прогона не читается: {dirs} — по нему не понять, закончен "
                "ли конвейер; почините или уберите каталог(и) и повторите dfl run"
            ).format(dirs=dirs)
        )
    return runs


def _require_init_files(top: Path) -> None:
    """Новый конвейер — только в репо, где влит PR `dfl init-repo` (Ruling 8)."""
    missing = [rel for rel in INIT_FILES if not (top / rel).is_file()]
    if missing:
        raise DflError(
            t(
                "репо не подготовлен: нет {missing} — сначала "
                "dfl init-repo, смержите его PR и git pull"
            ).format(missing=", ".join(missing))
        )


def _repo_runs(repo: str) -> tuple[list[rs.RunState], list[str]]:
    """Прогоны репо в порядке `run_id` и `run_id` нечитаемых журналов.

    Чей нечитаемый журнал — неизвестно, поэтому он возвращается всегда:
    вызывающий не вправе молча его пропустить (fail closed)."""
    out, broken = [], []
    for run_id in rs.all_run_ids():
        try:
            state = rs.load(run_id)
        except (OSError, ValueError, TypeError, KeyError):
            broken.append(run_id)
            continue
        if state.repo == repo:
            out.append(state)
    return out, broken


def _reply_subject(state: rs.RunState) -> str | None:
    """Тема для подсказки `dfl reply`: в репо несколько незаконченных тем —
    без неё `dfl pending`/`dfl reply` прогон не выберут (как `dfl status`)."""
    return state.subject if _several_subjects(_repo_runs(state.repo)[0]) else None


def _several_subjects(runs: list[rs.RunState]) -> bool:
    """В репо больше одного незаконченного конвейера (customer-прогона)."""
    unfinished = [s for s in runs if _frame(s) == "customer" and not _finished(s, runs)]
    return len(unfinished) > 1


def _frame(state: rs.RunState) -> str | None:
    return (state.interview or {}).get("frame")


def _engineer_of(cust: rs.RunState, runs: list[rs.RunState]) -> rs.RunState | None:
    ws = cust.ws_id + ENGINEER_SUFFIX
    return next((s for s in runs if s.ws_id == ws), None)


def _accepted_url(state: rs.RunState) -> str | None:
    """URL проверенного PR с кодом, если `code-accept` завершён с URL."""
    return accepted_url(state.ops)


def _finished(cust: rs.RunState, runs: list[rs.RunState]) -> bool:
    """PR с кодом проверен и ручные проверки отвечены (#771)."""
    eng = _engineer_of(cust, runs)
    return (
        eng is not None and _accepted_url(eng) is not None and not _manual_pending(eng)
    )


#: op записи ответов на ручные проверки (#771)
MANUAL_OP = "manual-checks"
MANUAL_HINT = "ждут ответа ручные проверки — dfl run"


def _manual_pending(state: rs.RunState) -> bool:
    return mc.pending(state.manual_checks, state.ops.get(MANUAL_OP))


def _manual_summary(state: rs.RunState, closed: frozenset[int] = frozenset()) -> str:
    record = state.ops.get(MANUAL_OP) or {}
    return mc.summary(mc.checks_of(record), record.get("answers") or {}, closed)


def _with_summary(line: str, state: rs.RunState) -> str:
    tail = _manual_summary(state)
    return f"{line}; {tail}" if tail else line


def _bundle_texts(state: rs.RunState) -> tuple[str, str]:
    bundle = Path(state.target_dir) / state.bundle_dir
    return (
        (bundle / "15-behaviour-spec.md").read_text(encoding="utf-8"),
        (bundle / "30-decomposition.md").read_text(encoding="utf-8"),
    )


def _manual_step(state: rs.RunState, url: str) -> int | None:
    """Ручные проверки перед «конвейер закончен» (#771), вне перехвата
    вывода: вопрос и ответ — на экране. `None` — пройдено; код — стоп."""
    result = (state.ops.get("code-accept") or {}).get("result") or {}
    pr = int(result.get("pr") or url.rstrip("/").rsplit("/", 1)[-1])
    record = state.ops.setdefault(MANUAL_OP, {})
    reason = ma.settle(
        record,
        load_texts=lambda: _bundle_texts(state),
        tty=_is_tty(),
        read=ic.stdin_read,
        ops=_QuietOps(_forge()),
        repo_slug=state.repo_slug,
        pr=pr,
        pr_url=url,
        run_id=state.run_id,
        save=lambda: _manual_save(state),
        run_dir=rs.run_dir(state.run_id),
        workdir=Path(state.target_dir),
    )
    if reason is None:
        return None
    say(reason)
    return 0 if ma.is_wait(reason) else 1


def _manual_save(state: rs.RunState) -> None:
    """Запись ответов под блокировкой поверх свежего run.json: человек думает
    сколько угодно, чужие записи прогона за это время не теряются."""
    try:
        with run_lock.run_lock(state.run_id):
            now = rs.load(state.run_id)
            now.ops[MANUAL_OP] = state.ops[MANUAL_OP]
            rs.save(now)
    except run_lock.LockBusy as exc:
        raise DflError(_lock_busy(exc)) from exc


def _select_customer(
    runs: list[rs.RunState], subject: str | None
) -> rs.RunState | None:
    """Customer-прогон для шага; `None` — начать новый (`subject` задан)."""
    customers = [s for s in runs if _frame(s) == "customer"]
    unfinished = [c for c in customers if not _finished(c, runs)]
    if subject is not None:
        same = [c for c in customers if c.subject == subject]
        if same:
            return next((c for c in same if c in unfinished), same[-1])
        if unfinished:
            names = ", ".join(c.run_id for c in unfinished)
            raise DflError(
                t(
                    "конвейер репо не закончен ({names}) — новая тема не "
                    "начинается; dfl run без --subject продолжит его, {abandon}"
                ).format(names=names, abandon=t(ABANDON_HINT))
            )
        return None
    if len(unfinished) == 1:
        return unfinished[0]
    if not unfinished:
        raise NoUnfinished(t(NO_RUN_REFUSAL))
    names = ", ".join(c.run_id for c in unfinished)
    raise DflError(
        t(
            "незаконченных прогонов несколько: {names} — выберите: "
            "dfl run --subject '<тема одного из них>' (то же для dfl answer, "
            "dfl abandon, dfl pending и dfl reply)"
        ).format(names=names)
    )


def _engineer_step(
    eng: rs.RunState, repo: str, loop: Callable[[list[str]], int]
) -> int:
    url = _accepted_url(eng)
    if url is None:
        code = loop(["--subject", eng.subject, "--repo", repo, "--run-id", eng.run_id])
        fresh = _load_run(eng.run_id) if code == 0 else None
        url = _accepted_url(fresh) if fresh is not None else None
        if fresh is None or url is None or not _manual_pending(fresh):
            return code
        eng = fresh  # приёмка завершилась этим шагом — ручные проверки сейчас
    if _manual_pending(eng):
        stopped = _manual_step(eng, url)
        if stopped is not None:
            return stopped
    say(_with_summary(_accepted_line(eng, url), eng))
    return 0


def _accepted_line(eng: rs.RunState, url: str) -> str:
    """Итог шага, когда PR с кодом уже проверен (до хвоста ручных проверок)."""
    if merged_unreviewed(eng.ops):
        return t(
            "PR с кодом вмержен без автоматической приёмки: {url}; конвейер закончен"
        ).format(url=url)
    if code_merged(eng.ops):
        # merged+reviewed пишет только auto_tasks._finish_merged: ревью этой
        # головы одобрило, но приёмка не завершилась (ревью #739)
        return t(
            "PR с кодом вмержен человеком после одобряющего ревью, приёмка "
            "не завершена: {url}; конвейер закончен"
        ).format(url=url)
    return t("PR с кодом проверен: {url}; мерж — за вами").format(url=url)


def _brief_step(cust: rs.RunState, role: str, loop: Callable[[list[str]], int]) -> int:
    """Бриф готов: предложение → мерж человеком → одобрение → engineer."""
    approved = (rs.run_dir(cust.run_id) / bt.APPROVED_REL).exists()
    if not approved:
        _refuse_closed_brief(cust)
        with runlog.captured(_LOG, verbosity()):
            code = bt.main(["propose", "--run", cust.run_id])
        if code != 0:
            say(t("бриф: propose завершился с кодом {code}").format(code=code))
            return code
    pr, merged = _brief_pr(cust)
    if not approved:
        if not merged:
            url = f"https://github.com/{cust.repo_slug}/pull/{pr}"
            say(
                t("бриф ждёт вашего мержа: {url} — после мержа снова dfl run").format(
                    url=url
                )
            )
            return 0
        with runlog.captured(_LOG, verbosity()):
            code = bt.main(["approve", "--run", cust.run_id, "--pr", str(pr)])
        if code != 0:
            say(t("бриф: approve завершился с кодом {code}").format(code=code))
            return code
    return loop([*bt.engineer_args(cust, pr, role), *_review_argv(cust.review_pause)])


def _refuse_closed_brief(cust: rs.RunState) -> None:
    """Brief-PR закрыт без мержа — конвейер не продолжить, только бросить."""
    ops = _forge()
    found = ops.find_brief_pr_fact(cust.repo_slug, bt.brief_branch(cust.ws_id))
    if found.outcome is Outcome.UNAVAILABLE or not found.value:
        return  # нет PR или факт не прочитан — решает propose
    for pr in found.value:
        facts = ops.brief_pr_fact(cust.repo_slug, pr)
        if facts.value is None or facts.value.state != "CLOSED":
            return
    raise DflError(
        t(
            "brief-PR {prs} закрыт без мержа — этот конвейер не "
            "продолжить; dfl abandon бросит его, затем dfl run --subject '<тема>'"
        ).format(prs=found.value)
    )


def _brief_pr(cust: rs.RunState) -> tuple[int, bool]:
    """Номер brief-PR и вмержен ли он — по фактам форджи."""
    ops = _forge()
    branch = bt.brief_branch(cust.ws_id)
    found = ops.find_brief_pr_fact(cust.repo_slug, branch)
    if found.outcome is Outcome.UNAVAILABLE or found.value is None:
        raise DflError(
            t("PR ветки {branch} не установлен ({detail}) — повторите").format(
                branch=branch, detail=found.detail
            )
        )
    if len(found.value) != 1:
        raise DflError(_brief_pr_count(branch, found.value))
    pr = found.value[0]
    facts = ops.brief_pr_fact(cust.repo_slug, pr)
    if facts.outcome is Outcome.UNAVAILABLE or facts.value is None:
        raise DflError(
            t("brief-PR #{pr} не прочитан ({detail}) — повторите").format(
                pr=pr, detail=facts.detail
            )
        )
    return pr, facts.value.state == "MERGED"


def _brief_pr_count(branch: str, prs: list[int]) -> str:
    """Отказ: у ветки брифа не один PR (ни одного или несколько)."""
    if not prs:
        return t(
            "у {branch} PR: нет — ожидался ровно один; "
            "разберитесь в репо и повторите dfl run"
        ).format(branch=branch)
    return t(
        "у {branch} PR: {prs} — ожидался ровно один; "
        "разберитесь в репо и повторите dfl run"
    ).format(branch=branch, prs=prs)


def _forge():
    """Чтение фактов форджи (подменяется в тестах)."""
    from governance.ops import RealOps

    return RealOps()


def status(cwd: Path) -> int:
    """Прогоны репо из журнала и следующий шаг; форджа и эффектов нет.

    Заголовок — на языке вызова; блок каждого прогона, личного и
    enterprise, — на языке этого прогона (#769)."""
    target = _registered_target(cwd)
    runs, broken = _repo_runs(target.repo)
    _enterprise_status(runs, broken)
    active_slug = user_targets.slug_from_url(target.repo_url)
    active = personal_state.active_for(active_slug)
    if active is not None:
        with i18n.language(_run_language(active)):
            _active_status(active)
    for done in personal_state.finished_for(active_slug):
        with i18n.language(_run_language(done)):
            _finished_status(done)
    return 0


def _run_language(run: personal_state.PersonalRun) -> str:
    """Сохранённый язык личного прогона (недопустимый — `ru`)."""
    return i18n.stored_language(run.language)[0]


def _enterprise_status(runs: list[rs.RunState], broken: list[str]) -> None:
    """`dfl status`: строки enterprise-прогонов журнала."""
    ambiguous = _several_subjects(runs)
    for run_id in broken:
        say(
            t("{run_id}  не читается: {path}").format(
                run_id=run_id, path=f"{rs.run_dir(run_id)}/run.json"
            )
        )
    for state in runs:
        lang = run_language.load(rs.run_dir(state.run_id))
        with i18n.language(lang):
            _run_status(state, runs, lang, ambiguous=ambiguous)


def _run_status(
    state: rs.RunState, runs: list[rs.RunState], lang: str, *, ambiguous: bool
) -> None:
    """`dfl status`: блок одного enterprise-прогона (язык уже выставлен)."""
    line = f"{state.run_id}  {_frame(state) or '-'}  {state.status}"
    hint = _next_hint(state, runs)
    say(t("{line}  дальше: {hint}").format(line=line, hint=hint) if hint else line)
    # у каждого прогона свой вопрос: при нескольких темах не теряется,
    # и подсказка называет тему — без неё pending/reply откажут
    pick = state.subject if ambiguous else None
    if waiting := pending.wait_text(rs.run_dir(state.run_id), pick):
        say(f"  {waiting}")
    if verbosity() >= 1:
        _manual_status(state.ops.get(MANUAL_OP) or {}, state.repo_slug, lang)
    for key, op_status in _op_statuses(state).items():
        say(f"  {key}: {op_status}", 2)


def _active_status(active: personal_state.PersonalRun) -> None:
    """`dfl status`: строка активного личного прогона."""
    line = t("личный прогон {run_id}: шаг {step}").format(
        run_id=active.run_id, step=active.step
    )
    # вопрос из `pending.json` точнее причины стопа (ответ мог быть записан)
    reason = (
        pending.wait_text(personal_state.run_dir(active.run_id)) or active.stop_reason
    )
    say(f"{line} — {reason}" if reason else line)
    if verbosity() >= 1:
        _manual_status(active.manual, active.repo_slug, _run_language(active))


def _finished_status(done: personal_state.PersonalRun) -> None:
    """`dfl status`: законченный личный прогон — только с ответами на ручные
    проверки (или их список при `-v`)."""
    lang = _run_language(done)
    answers = done.manual.get("answers") or {}
    tail = mc.summary(mc.checks_of(done.manual), answers, lang=lang)
    if not tail and not (verbosity() >= 1 and done.manual.get("checks")):
        return
    line = t("личный прогон {run_id}: закончен").format(run_id=done.run_id)
    say(f"{line}; {tail}" if tail else line)
    if verbosity() >= 1:
        _manual_status(done.manual, done.repo_slug, lang)


def _manual_status(record: dict, repo_slug: str, lang: str = "ru") -> None:
    """`dfl status -v`: строка на ручную проверку; состояние issue «не
    выполнено» — вживую (закрыт = выполнено позже, журнал только растёт).
    Слова вердиктов — на языке `lang` прогона (#769)."""
    answers = record.get("answers") or {}
    words = mc.verdict_words(lang)
    for check in mc.checks_of(record):
        answer = answers.get(check.beh_id)
        if answer is None:
            waits = t("ждёт ответа")
            say(f"  {check.beh_id} ({check.task_id}): {waits}", 1)
            continue
        line = f"  {check.beh_id} ({check.task_id}): "
        line += words.get(str(answer.get("verdict")), "?")
        if answer.get("note"):
            line += f" — {answer['note']}"
        issue = answer.get("issue")
        if issue:
            state = _forge().issue_state(repo_slug, int(issue))
            mark = {"CLOSED": "закрыт — выполнено позже", "OPEN": "открыт"}
            word = t(mark.get(str(state), "состояние не прочитано"))
            line += f" → issue #{issue} ({word})"
        say(line, 1)


def _registered_target(cwd: Path) -> user_targets.UserTarget:
    here = cwd.resolve()
    for target in user_targets.load().values():
        if here == target.path or target.path in here.parents:
            return target
    raise DflError(t(NOT_REGISTERED).format(cwd=cwd))


def _next_hint(state: rs.RunState, runs: list[rs.RunState]) -> str | None:
    url = _accepted_url(state)
    if url is not None and _manual_pending(state):
        return t(MANUAL_HINT)
    if url is not None:
        # конвейер закончен и без мержа: dfl run его не продолжает (ревью #739);
        # новую тему предлагаем, только если её не заблокирует другой конвейер
        done = _with_summary(
            t("конвейер закончен ({url} вмержен)").format(url=url)
            if code_merged(state.ops)
            else t("смержите {url} — конвейер закончен").format(url=url),
            state,
        )
        busy = any(_frame(c) == "customer" and not _finished(c, runs) for c in runs)
        return done if busy else f"{done}; {t(NEXT_SUBJECT_HINT)}"
    if chain_open(state.mode, _frame(state), state.status, state.ops):
        return _or_abandon(t(CHAIN_STOPPED_HINT))
    if _engineer_of(state, runs) is not None:
        return None  # бриф уже ушёл в engineer-прогон — шаг там
    if state.status == WAITING:
        return t(ANSWER_HINT)
    if state.status == "brief_ready":
        return t(BRIEF_READY_HINT)
    if state.status == "waiting_human_merge":
        if not state.pr:
            return t("смержите PR прогона, затем dfl run")
        what = f"https://github.com/{state.repo_slug}/pull/{state.pr}"
        return t("смержите {url}, затем dfl run").format(url=what)
    edit = _edit_hint(state)
    if edit is not None:
        return _or_abandon(edit)
    if state.status.startswith("stopped_"):
        return _or_abandon(t("разберите причину выше и dfl run"))
    return None


def _or_abandon(hint: str) -> str:
    """Подсказка с хвостом «(или dfl abandon бросит его)»."""
    return t("{hint} (или {abandon})").format(hint=hint, abandon=t(ABANDON_HINT))


def answer(
    cwd: Path,
    file: Path | None,
    subject: str | None,
    role: str,
    *,
    question: str | None = None,
    supersede: bool = False,
    items: Path | None = None,
    item_id: str | None = None,
) -> int:
    """Ответ на вопрос интервью конвейера, затем шаг `dfl run`.

    Без `question` — текущий вопрос; `supersede` заменяет уже данный ответ
    на вопрос `question` (discovery требует их вместе). Без `file` —
    интервью разговором (только в терминале, `harness.author = claude`).
    `items` с `item_id` — раскладка скила на ждущий вопрос (`answer_items`)."""
    if items is not None or item_id is not None:
        if file is not None or question or supersede:
            raise DflError(t(ITEMS_ALONE))
        if items is None or item_id is None:
            raise DflError(t(ITEMS_PAIR))
        return answer_items(cwd, items, item_id, subject, role)
    if file is None and (question or supersede):
        raise DflError(
            t(
                "--question и --supersede — только вместе с --file: "
                "dfl answer --question <id> --supersede --file answer.yaml"
            )
        )
    if supersede and not question:
        raise DflError(t("--supersede требует --question <id вопроса>"))
    if file is None and not _is_tty():
        raise DflError(t(NO_TTY_REFUSAL))
    if file is None and not _author_is_claude():
        raise DflError(t(CHAT_HARNESS_REFUSAL))
    target = user_targets.register(cwd)
    _enterprise_language(target.repo, subject)
    runs = _readable_runs(target.repo)
    cust = _existing_customer(runs, subject)
    eng = _engineer_of(cust, runs)
    state = eng if eng is not None else cust
    if state.status != WAITING:
        raise DflError(
            t(
                "прогон {run_id} не ждёт ответа (статус {status}) — "
                "dfl status покажет, что дальше"
            ).format(run_id=state.run_id, status=state.status)
        )
    if file is None:
        with runner.quiet_interview_hints():
            result = _converse(state)
        if result is ic.ChatResult.STOPPED:
            say(t(CHAT_STOPPED))
            return 0
        return run(cwd, cust.subject, role)
    path = file if file.is_absolute() else cwd / file
    if not path.is_file():
        raise DflError(
            t("нет файла ответа {path} — создайте его\n{form}").format(
                path=path, form=t(ANSWER_FORMAT)
            )
        )
    interview = state.interview or {}
    reply = _discovery_answer(
        str(interview.get("session_id")),
        str(interview.get("stakeholder_role")),
        path.resolve(),
        rs.run_dir(state.run_id),
        question=question,
        supersede=supersede,
    )
    if reply.code in (1, 2):
        reason = reply.envelope.get("operation", {}).get("reason", "")
        raise DflError(
            t(
                "discovery не принял ответ ({reason}) — исправьте {path} "
                "и повторите dfl answer"
            ).format(reason=reason, path=path)
        )
    _drop_remote(state)
    return run(cwd, cust.subject, role, chat=False)


def answer_items(
    cwd: Path, file: Path, qid: str, subject: str | None, role: str
) -> int:
    """`dfl answer --items`: раскладку скила (#766 срез 3, R1) проверяет и
    собирает `dfl` (`structure.payload_from_items`) и отправляет в discovery
    под замком прогона; затем шаг `dfl run` (уже без замка)."""
    target = user_targets.register(cwd)
    _enterprise_language(target.repo, subject)
    runs = _readable_runs(target.repo)
    cust = _existing_customer(runs, subject)
    state = _engineer_of(cust, runs) or cust
    path = file if file.is_absolute() else cwd / file
    try:
        with run_lock.run_lock(state.run_id):
            _apply_items(state, path, qid)
    except run_lock.LockBusy as exc:
        raise DflError(_lock_busy(exc)) from exc
    return run(cwd, cust.subject, role, chat=False)


def _apply_items(state: rs.RunState, path: Path, qid: str) -> None:
    """Применить раскладку `path` к ждущему вопросу `qid` (замок держит
    вызывающий). Успех — вопрос снят, пункт добора или починки отмечен
    сделанным; любой отказ — `DflError`, `pending.json` цел."""
    rd = rs.run_dir(state.run_id)
    rec = pending.load(rd)
    if rec is None:
        raise DflError(t(pending.NO_PENDING))
    kind, key = str(rec.get("kind", "")), str(rec.get("key", ""))
    if kind in pending.INTERVIEW_KINDS and not _interview_live(state):
        _drop_interview_files(rd)
        raise DflError(t(ITEMS_STALE).format(run_id=state.run_id, status=state.status))
    if rec.get("id") != qid:
        raise DflError(t(pending.STALE))
    if kind not in pending.INTERVIEW_KINDS or pending.takes_text(key):
        raise DflError(t(ITEMS_NOT_CONTENT))
    text, raw = _read_items(path)
    session_id = str((state.interview or {}).get("session_id"))
    try:
        view = load_session(session_id)
    except InterviewStateError as exc:
        raise DflError(t("сессия интервью не читается: {exc}").format(exc=exc)) from exc
    reason = _send_items(state, rec, text, raw, view)
    if reason is not None:
        raise DflError(t("discovery не принял ответ ({reason})").format(reason=reason))
    pending.clear(rd)
    if kind != pending.INTERVIEW_QUESTION:
        ir.mark(rd, key, "done")


def _read_items(path: Path) -> tuple[str, str]:
    """Файл раскладки → (слова человека, JSON как есть); не тот — `DflError`."""
    try:
        raw = path.read_text(encoding="utf-8")
        doc = json.loads(raw)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise DflError(
            t("файл {path} не прочитан как JSON\n{form}").format(
                path=path, form=t(ITEMS_FORM)
            )
        ) from exc
    text = doc.get("text") if isinstance(doc, dict) else None
    if not isinstance(text, str) or not text.strip():
        raise DflError(
            t('в {path} нет непустого "text"\n{form}').format(
                path=path, form=t(ITEMS_FORM)
            )
        )
    return text, raw


def _send_items(
    state: rs.RunState, rec: dict, text: str, raw: str, view: SessionView
) -> str | None:
    """Проверить раскладку и отправить: вопрос discovery — ответом на него;
    добор — дописать держателю; починка — по правилам терминала
    (`gate_repair`). Нарушение — отказ «раскладка не принята»; итог —
    причина отказа discovery или `None`."""
    kind, key = str(rec.get("kind", "")), str(rec.get("key", ""))
    try:
        if kind == pending.INTERVIEW_QUESTION:
            payload = st.payload_from_items(text, raw, view)
            return ir.discovery_refusal(_sender(state)(key, payload))
        holder = str((rec.get("data") or {}).get("holder") or "")
        if not holder:
            raise DflError(
                t("у вопроса нет ответа-держателя — dfl run поставит его заново")
            )
        if kind == pending.INTERVIEW_TOPUP:
            parts = [(holder, text, *_items_parts(text, raw, view))]
        elif key.startswith(("nfr:", "table:")):
            parts = [_v13_part(key, holder, text, raw, view)]
        elif key.startswith("criterion:"):
            eid = key.split(":", 1)[1]
            parts = [_criterion_part(eid, text, raw, view, str(rec.get("id", "")))]
        else:
            parts = _traces_parts(key, raw, view)
    except st.FormError as exc:
        raise DflError(t(ITEMS_REFUSAL).format(errors=exc)) from exc
    return _resend_parts(state, parts, view)


def _v13_part(
    key: str, holder: str, text: str, raw: str, view: SessionView
) -> tuple[str, str, list[dict], list[dict]]:
    """`nfr:<kind>` / `table:<категория>` как в терминале
    (`gate_repair_v13`): `NFR` без категории `kind` её получает, строка
    категории без строки агента — по первому пункту-ограничению; нечего
    дописать — отказ «не записано». Записи и строки — держателю `holder`."""
    doc = yaml.safe_load(st.payload_from_items(text, raw, view))
    how, arg = key.split(":", 1)
    if how == "nfr" and not gv.with_category(doc, arg):
        raise DflError(t(gv.NO_REQUIREMENT).format(label=t(gv.NUMERIC_LABELS[arg])))
    if how == "table" and not gv.with_row(doc, arg, text):
        raise DflError(t(gv.NO_CONSTRAINT).format(category=gate_labels.shown(arg)))
    entries = list(doc.get("entries") or [])
    return holder, text, entries, list(doc.get("translations") or [])


def _items_parts(
    text: str, raw: str, view: SessionView
) -> tuple[list[dict], list[dict]]:
    """Записи и строки таблицы `translations` ответа по раскладке
    (`structure.payload_from_items`; `ref` строк уже заменены id)."""
    doc = yaml.safe_load(st.payload_from_items(text, raw, view))
    return list(doc.get("entries") or []), list(doc.get("translations") or [])


def _criterion_part(
    eid: str, text: str, raw: str, view: SessionView, qid: str
) -> tuple[str, str, list[dict], list[dict]]:
    """GC-08 как `gate_repair._fill_criterion`: пункты — по правилам
    `gate_repair._criterion_items` (только критерий пункта и новые `Q`, на
    которые он ссылается). Согласие с гипотезой скила (`gate_repair._agrees`)
    — заметка «Критерий для …: <гипотеза>»; иные слова — в `Preference`,
    заметка «Уточнение к …». Слов нет (голое «нет», «не так», только id) —
    отказ с просьбой сказать словами (`qid` — вопрос в подсказке пропуска)."""
    record = view.entry_record(eid)
    agreed = gr._agrees(text)
    if not agreed:
        research = {e.id: e.body for e in view.entries if e.id.startswith("Q-")}
        words = gr._without_ids(text, research)
        if _bare_no(words):
            raise DflError(t(CRITERION_WORDS).format(qid=qid))
        record["Preference"] = gr._preference(record, words)
    items = gr._criterion_items(eid, record, view, raw)
    entries = yaml.safe_load(st.to_payload("", items, view))["entries"]
    if agreed:
        shown, _research = gr.shown_hypothesis(entries[0], entries[1:], view)
        note = t(gr.CRITERION_NOTE).format(body=record["body"], shown=shown)
    else:
        note = t(gr.WORDS_NOTE).format(body=record["body"], words=words)
    return view.holders[eid], note, entries, []


def _bare_no(words: str) -> bool:
    """Слов нет или только несогласие («нет», «не так») — как
    `gate_repair._confirmation`: такой ответ в `Preference` не пишется."""
    tokens = gr._tokens(words)
    return not tokens or (tokens[0] in gr.NO_WORDS and set(tokens) <= gr.NO_TAIL)


def _traces_parts(
    key: str, raw: str, view: SessionView
) -> list[tuple[str, str, list[dict], list[dict]]]:
    """GC-13 как `gate_repair._fill_traces`: из пункта берутся только
    `traces` (прочее — из записи), цели — действующие пункты допустимых
    префиксов (`gate_repair._TRACE_TARGETS`); обновляется непустое
    подмножество пунктов ключа (остальные — находки следующего прохода).
    Группы — по держателям (`view.holders`), заметка терминала."""
    wanted = key.split(":", 1)[1].split(",")
    items, _ask = st.parse_items(raw)
    known = {e.id for e in view.entries}
    errors = [] if items else [t(REPAIR_IDS).format(ids=", ".join(wanted))]
    groups: dict[str, list[dict]] = {}
    for n, item in enumerate(items, 1):
        eid = str(item.get("id", ""))
        if eid not in wanted:
            errors.append(t(REPAIR_IDS).format(ids=", ".join(wanted)))
            continue
        allowed = gr._TRACE_TARGETS[gr._prefix(eid)]
        bad = [
            t for t in item["traces"] if t not in known or gr._prefix(t) not in allowed
        ]
        if bad or not item["traces"]:
            errors.append(
                t(TRACES_TARGETS).format(
                    n=n, eid=eid, bad=", ".join(bad) or "—", allowed=", ".join(allowed)
                )
            )
            continue
        entry = {
            **view.entry_record(eid),
            "traces": list(dict.fromkeys(item["traces"])),
        }
        groups.setdefault(view.holders[eid], []).append(entry)
    if errors:
        raise st.FormError("; ".join(dict.fromkeys(errors)))
    note = t(gr.TRACES_NOTE)
    return [(qid, note, group, []) for qid, group in groups.items()]


def _resend_parts(
    state: rs.RunState,
    parts: list[tuple[str, str, list[dict], list[dict]]],
    view: SessionView,
) -> str | None:
    """Дописать каждому держателю его записи (замена по id), строки таблицы
    `translations` (замена по словам и ограничению) и заметку; текст,
    которым ответ держателя уже кончается (повтор после частичного отказа),
    не дублируется. Первый отказ discovery — его причина."""
    resend = _sender(state, supersede=True)
    for qid, note, entries, rows in parts:
        held = view.held_answer(qid)
        said = "" if str(held.get("text") or "").endswith(note) else note
        doc: dict[str, Any] = {"text": said, "entries": entries}
        if rows:
            doc["translations"] = rows
        part = yaml.safe_dump(doc, allow_unicode=True, sort_keys=False)
        reason = ir.discovery_refusal(resend(qid, gr.appended(held, part)))
        if reason is not None:
            return reason
    return None


def _existing_customer(runs: list[rs.RunState], subject: str | None) -> rs.RunState:
    """Незаконченный customer-прогон конвейера (`subject` выбирает из многих)."""
    cust = _select_customer(runs, subject)
    if cust is None or _finished(cust, runs):
        raise DflError(
            t("незаконченного конвейера с темой {subject!r} нет").format(
                subject=subject
            )
        )
    return cust


def _discovery_answer(
    session_id: str,
    role: str,
    file: Path,
    cwd: Path,
    *,
    question: str | None = None,
    supersede: bool = False,
) -> iv.DiscoveryReply:
    """`discovery answer` закреплённым discovery — как `RealOps._discovery`."""
    args = ["answer", "--session", session_id, "--role", role, "--file", str(file)]
    if question:
        args += ["--question", question]
    if supersede:
        args.append("--supersede")
    return _discovery(args, cwd)


def _discovery_status(session_id: str, cwd: Path) -> iv.DiscoveryReply:
    """`discovery status` сессии: журнал не меняется; 20 — ждёт ответа."""
    return _discovery(["status", "--session", session_id], cwd)


def _discovery(args: list[str], cwd: Path) -> iv.DiscoveryReply:
    """Вызов закреплённого discovery (его окружение) и проверка границы."""
    project = str(df_config.workspace_dir("discovery"))
    argv = ["uv", "run", "--frozen", "--project", project, "discovery", *args]
    done = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, check=False)
    if done.stdout:
        say(done.stdout.rstrip("\n"), 3)
    if done.stderr:
        say(done.stderr.rstrip("\n"), 3, err=True)
    return iv.parse_reply(done.returncode, done.stdout, done.stderr)


def interview(cwd: Path, subject: str | None, *, as_json: bool = False) -> int:
    """Состояние интервью текстом: вопрос, темы, пункты, что мешает готовности.

    Агент и терминал не нужны; работает в любом статусе прогона с сессией.
    `as_json` — то же данными для скила (`_interview_data`, #766 срез 3)."""
    personal = _personal_interview(cwd, subject, as_json=as_json)
    if personal is not None:
        return _personal_interview_out(personal, as_json)
    state = _interview_run(cwd, subject)
    _run_dir_language(rs.run_dir(state.run_id))
    session_id = str((state.interview or {}).get("session_id"))
    try:
        view = load_session(session_id)
    except InterviewStateError as exc:
        raise DflError(str(exc)) from exc
    reply = _discovery_status(session_id, rs.run_dir(state.run_id))
    if as_json:
        data = _interview_data(state, view, reply)
        say(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(t("Тема: {subject}").format(subject=state.subject))
    failure = _status_failure(reply)
    print(iview.render_view(view, ic.current_question(reply), failure))
    return 0


def _personal_interview(
    cwd: Path, subject: str | None, *, as_json: bool = False
) -> personal_state.PersonalRun | None:
    """Активный личный прогон для `dfl interview` (R7); иначе `None`. С
    `as_json` предупреждения `active_for` о битых прогонах уходят в stderr:
    stdout — только JSON."""
    with ExitStack() as stack:
        if as_json:
            stack.enter_context(redirect_stdout(sys.stderr))
        try:
            return _personal_run(cwd, subject)
        except DflError:
            return None


def _personal_interview_out(run: personal_state.PersonalRun, as_json: bool) -> int:
    data = remote_interview.status(personal_state.run_dir(run.run_id), run.subject)
    if as_json:
        say(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    say(t("Тема: {subject}").format(subject=run.subject))
    say(
        t("вопросов задано: {n} из {m}").format(
            n=data["questions"], m=data["max_questions"]
        )
    )
    say(t("проверок брифа подряд: {n}").format(n=data["checks_in_row"]))
    if data["draft"] is None:
        say(t("черновика брифа нет"))
        return 0
    say(t("черновик брифа есть"))
    return 0


def _interview_data(
    state: rs.RunState, view: SessionView, reply: iv.DiscoveryReply
) -> dict:
    """`dfl interview --json`: вопрос, покрытие тем, находки, готовность и
    причина сбоя `discovery status` (`unavailable`)."""
    q = ic.current_question(reply)
    question = (
        None
        if q is None
        else {
            "id": q.id,
            "topic": q.coverage_key,
            "label": st.topic_label(q.coverage_key),
            "text": q.text,
        }
    )
    return {
        "run_id": state.run_id,
        "subject": state.subject,
        "question": question,
        "coverage": ir.coverage(view),
        "findings": ir.findings(view),
        "readiness": view.readiness,
        "unavailable": _status_failure(reply),
    }


def _status_failure(reply: iv.DiscoveryReply) -> str | None:
    """Причина сбоя `discovery status`; None — вопрос есть или интервью кончилось."""
    if reply.code in (0, 10, 11, 20):
        return None
    return str(reply.envelope.get("operation", {}).get("reason", "") or "")


def correct(cwd: Path, text: str, subject: str | None) -> int:
    """Поправка собранных пунктов текстом (`harness.author = claude`).

    После конца интервью (`interview.completed_at`) — отказ: бриф уже собран,
    и поправка в журнале discovery в него не попадёт."""
    if not _author_is_claude():
        raise DflError(t(CHAT_HARNESS_REFUSAL))
    state = _interview_run(cwd, subject)
    _run_dir_language(rs.run_dir(state.run_id))
    if (state.interview or {}).get("completed_at"):
        raise DflError(t(INTERVIEW_COMPLETED_REFUSAL))
    agent = st.claude_agent(df_config.load().author_model)
    try:
        result = iview.correct(
            state,
            text,
            agent=agent,
            load=load_session,
            send=_sender(state, supersede=True),
            lang=i18n.current(),
        )
    except (iview.CorrectError, InterviewStateError) as exc:
        raise DflError(str(exc)) from exc
    if isinstance(result, st.Ask):
        say(
            t(
                "Уточните: {question} — повторите dfl correct '<текст с уточнением>'"
            ).format(question=result.question)
        )
        return 0
    say(str(result))
    return 0


def _interview_run(cwd: Path, subject: str | None) -> rs.RunState:
    """Прогон с сессией интервью: engineer, если она у него есть, иначе customer."""
    target = user_targets.register(cwd)
    runs = _readable_runs(target.repo)
    for cust in _interview_customers(runs, subject):
        for state in (_engineer_of(cust, runs), cust):
            if state is not None and (state.interview or {}).get("session_id"):
                return state
    raise DflError(t(NO_INTERVIEW_REFUSAL))


def _interview_customers(
    runs: list[rs.RunState], subject: str | None
) -> list[rs.RunState]:
    """Customer-прогоны кандидаты: выбранный как у `dfl answer`; без `subject`
    и без незаконченных конвейеров — все, новейший первым (интервью смотрят
    и после конца конвейера)."""
    customers = [s for s in runs if _frame(s) == "customer"]
    if subject is None and all(_finished(c, runs) for c in customers):
        return customers[::-1]
    cust = _select_customer(runs, subject)
    return [] if cust is None else [cust]


def abandon(cwd: Path, subject: str | None) -> int:
    """Бросить незаконченный конвейер: его прогоны — в каталог брошенных.

    Активный личный прогон (по `subject`, без него — последний) бросается
    первым, как `dfl run` первым продолжает его (RF-4)."""
    target = user_targets.register(cwd)
    slug = user_targets.slug_from_url(target.repo_url)
    personal = personal_state.active_for(slug, subject=subject)
    if personal is not None:
        rc = _abandon_personal(personal)
        if subject is None:
            left = _enterprise_unfinished(target.repo)
            if left is None:
                print(t(ABANDON_ENTERPRISE_UNKNOWN))
            elif left:
                print(t(ABANDON_ENTERPRISE_LEFT))
        return rc
    _enterprise_language(target.repo, subject)
    runs = _readable_runs(target.repo)
    cust = _existing_customer(runs, subject)
    wss = {cust.ws_id, cust.ws_id + ENGINEER_SUFFIX}
    moved = [s.run_id for s in runs if s.ws_id in wss]
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    dest = rs.RUNS_ROOT.parent / "governance-runs-abandoned" / stamp
    with ExitStack() as stack:
        for run_id in moved:
            try:
                stack.enter_context(run_lock.run_lock(run_id))
            except run_lock.LockBusy as exc:
                raise DflError(_lock_busy(exc)) from exc
        dest.mkdir(parents=True, exist_ok=False)
        for run_id in moved:
            shutil.move(str(rs.run_dir(run_id)), str(dest / run_id))
            print(
                t("брошен: {run_id} → {dest}").format(run_id=run_id, dest=dest / run_id)
            )
    print(
        t(
            "открытые PR конвейера (бриф, задачи) не тронуты — закройте их сами; "
            "вернуть прогон — перенести каталог обратно в {root}"
        ).format(root=rs.RUNS_ROOT)
    )
    return 0


def _enterprise_unfinished(repo: str) -> bool | None:
    """В репо есть незаконченный enterprise-конвейер (customer-прогон);
    `None` — не установлено (журнал не читается): подсказка после
    состоявшегося броска не меняет его исход (ревью #797)."""
    try:
        runs = _readable_runs(repo)
    except DflError:
        return None
    return any(_frame(s) == "customer" and not _finished(s, runs) for s in runs)


def _abandon_personal(run: personal_state.PersonalRun) -> int:
    """Личный прогон — в брошенные; PR, ветку и файлы бандла не трогает.
    Сообщения — на языке прогона."""
    dest = personal_state.abandon(run)
    with i18n.language(_run_language(run)):
        print(t("брошен: {run_id} → {dest}").format(run_id=run.run_id, dest=dest))
        print(
            t(ABANDON_PERSONAL_LEFT).format(
                ws_id=run.ws_id,
                bundle_dir=run.bundle_dir,
                root=personal_state.personal_root(),
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(cli())
