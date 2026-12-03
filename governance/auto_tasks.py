"""Цепочка после завершённого прогона в `mode = "test"` (план 3c-3).

Раннер сам проходит человеческую границу утверждения tasks-спеки: мерж
tasks-PR (ready, обязательные проверки, `human-merge.sh`), `spec-runner spec
approve tasks`, мерж approve-PR. Каждый шаг — операция `run.json`,
write-ahead: повтор `make spec-loop` продолжает с места остановки.
Стоп — строка `spec-loop (test): <причина>` и код 1; статус прогона не
меняется (цепочка идёт ПОСЛЕ прогона).
"""

from __future__ import annotations

import contextlib
import os
import subprocess

from governance import accept_pr, run_progress, run_resume
from governance import approve_node as an
from governance import run_state as rs
from governance import task_bridge as tb
from governance.ops import Ops
from governance.pr_checks import NO_CHECKS_TEST
from governance.review_verdict import positive_on, record_review
from governance.run_state import RunState, op_complete, op_start, op_status, save

TASKS_SKIP_TEST = "утверждение задач человеком не требуется (test)"
#: язык строк цепочки: enterprise-путь говорит по-английски (#769, срез 3)
LANG = "en"


def _stop(reason: str) -> bool:
    """Печатает причину стопа; `False` — цепочка встала."""
    print(f"spec-loop (test): {reason}")
    return False


def _complete(state: RunState, key: str, **extra: object) -> None:
    """`op_complete`, сохраняя поля стартовой записи (write-ahead не теряется).

    `op_complete` заменяет запись целиком, поэтому `pr`/`head`/`tasks_skip`
    переносятся явно.
    """
    kept = {k: v for k, v in state.ops.get(key, {}).items() if k != "status"}
    op_complete(state, key, **{**kept, **extra})


def _mode_gate(state: RunState) -> bool:
    """Defense in depth: цепочка работает только в `test` при живом конфиге."""
    if state.mode != "test":
        return _stop(f"the chain is only for test mode, the run is {state.mode}")
    refusal = rs.mode_refusal(state)
    if refusal is not None:
        return _stop(refusal)
    return True


def _pull(state: RunState, ops: Ops) -> bool:
    try:
        ops.checkout_and_pull(state.target_dir, state.base_ref or "master")
    except RuntimeError as exc:
        return _stop(f"checkout/pull {state.target_dir} failed: {exc}")
    return True


def _read_facts(ops: Ops, state: RunState, pr: int) -> dict | None:
    try:
        facts = ops.pr_facts(state.repo_slug, pr)
    except Exception as exc:  # noqa: BLE001 - любая ошибка форджи = стоп
        _stop(f"the facts of PR #{pr} were not read: {exc}")
        return None
    if not isinstance(facts, dict):
        _stop(f"the facts of PR #{pr} were not read: the forge answer is not an object")
        return None
    return facts


def _checks_refusal(
    state: RunState, ops: Ops, pr: int, head: str, kind: str, key: str
) -> str | None:
    """Причина отказа ожидания проверок либо `None` (зелёные или пропуск).

    Именованный пропуск «проверок нет (test)» пишется в операцию `key`.
    """

    def record_skip(_reason: str) -> None:
        state.ops[key]["checks_skip"] = NO_CHECKS_TEST
        save(state)

    try:
        refusal = an._await_required_checks(
            state, ops, pr, head, kind=kind, on_no_checks=record_skip
        )
    except RuntimeError as exc:
        return f"the facts of {kind} #{pr} are not established: {exc} — retry"
    return refusal.reason if refusal is not None else None


def _merge_spec_pr(state: RunState, ops: Ops, key: str, pr: int, kind: str) -> bool:
    """Ready → проверки → `human-merge.sh` → pull; `False` — стоп."""
    if not _mode_gate(state):
        return False
    if op_status(state, key) == "completed":
        return True
    facts = _read_facts(ops, state, pr)
    if facts is None:
        return False
    head = str(facts.get("headRefOid") or "")
    pr_state = facts.get("state")
    if pr_state == "MERGED":
        # Возобновление после падения между мержем и завершением: запись
        # (с `tasks_skip`) сохраняется, база подтягивается до продолжения.
        if key not in state.ops:
            op_start(state, key, pr=pr, head=head)
        if not _pull(state, ops):
            return False
        _complete(state, key)
        return True
    if pr_state == "CLOSED":
        return _stop(f"{kind} #{pr} is closed without a merge — resolve manually")
    if not head:
        return _stop(f"{kind} #{pr}: the PR head (headRefOid) is not established")
    # Write-ahead: отметка пропуска — до эффектов.
    op_start(state, key, pr=pr, head=head, tasks_skip=TASKS_SKIP_TEST)
    if facts.get("isDraft") and not ops.mark_ready(state.repo_slug, pr):
        return _stop(f"{kind} #{pr}: gh pr ready failed")
    reason = _checks_refusal(state, ops, pr, head, kind, key)
    if reason is not None:
        return _stop(f"{kind} #{pr} is not merged — {reason}")
    rc = ops.human_merge(state.repo, pr, head, target_dir=state.target_dir)
    if rc != 0:
        return _stop(
            f"{kind} #{pr} is not merged — human-merge.sh returned {rc} "
            f"(--expect-head {head[:8]})"
        )
    if not _pull(state, ops):
        return False
    _complete(state, key)
    print(f"{kind} #{pr} merged — {TASKS_SKIP_TEST}")
    return True


def _approve_tasks(state: RunState, ops: Ops) -> bool:
    """`spec approve tasks`, если штампа нет; затем approve-PR (`tasks-approve`)."""
    key = "tasks-approve"
    if not _mode_gate(state):
        return False
    if op_status(state, key) == "completed":
        return True
    op_start(state, key)
    try:
        tb.check_approved(state.target_dir, state.ws_id, state.bundle_dir)
    except RuntimeError:
        args = tb.approve_command(state.ws_id).split()[1:]
        rc = ops.spec_runner(state.target_dir, args)
        if rc != 0:
            return _stop(f"spec approve tasks returned {rc}")
    try:
        approve_pr = tb.deliver_approve(state, ops)
    except subprocess.CalledProcessError as exc:
        return _stop(
            f"delivery of approve-PR: git returned {exc.returncode} — the "
            "stamp in the working tree is kept, retry"
        )
    except RuntimeError as exc:
        return _stop(f"delivery of approve-PR: {exc}")
    _complete(state, key, pr=approve_pr)
    return True


RUN_BRANCH_PREFIX = run_resume.RUN_BRANCH_PREFIX


def _run_prs(state: RunState, ops: Ops) -> list[dict] | None:
    """PR веток прогона раннера; `None` — форджа недоступна (стоп)."""
    try:
        return ops.prs_by_head_prefix(state.repo_slug, RUN_BRANCH_PREFIX)
    except RuntimeError as exc:
        _stop(f"the list of PRs {RUN_BRANCH_PREFIX}* was not read: {exc}")
        return None


def _open_numbers(prs: list[dict]) -> list[int]:
    return sorted(int(p["number"]) for p in prs if p.get("state") == "OPEN")


def _open_run_prs(state: RunState, ops: Ops) -> list[int] | None:
    """Номера OPEN integration-PR раннера; `None` — форджа недоступна (стоп)."""
    prs = _run_prs(state, ops)
    return None if prs is None else _open_numbers(prs)


def _partial_stop(
    state: RunState, ops: Ops, prs: list[dict], before: list[int]
) -> bool:
    """Открыт частичный PR упавшей попытки — плашка и стоп (#767).

    `True` — цепочка встала; `False` — частичного PR нет (человек закрыл
    его, чтобы начать заново), раннер перезапускается как раньше.
    """
    found = run_resume.resume_candidates(prs, before)
    if len(found) > 1:
        _screen_stop(run_resume.several_stop([n for n, _head in found], lang=LANG))
        return True
    if not found:
        return False
    pr, branch = found[0]
    tasks_rel = f"spec/{state.ws_id}-tasks.md"
    progress = run_resume.read_progress(ops, state.target_dir, branch, tasks_rel)
    notice(
        run_resume.banner(state.subject, state.repo_slug, branch, progress, lang=LANG)
    )
    _screen_stop(run_resume.resume_stop(branch, pr, lang=LANG))
    return True


def _screen_stop(reason: str) -> None:
    """`_stop`, но и на экран оператора: под `dfl` stdout — это лог, а
    действие («влейте / закройте PR») человек должен увидеть сразу."""
    notice(f"spec-loop (test): {reason}")


#: прогресс задач виден в окне dfl (devtools#765); TUI — по желанию, подробнее
TUI_HINT = (
    "spec-loop (test): реализация задач запущена · подробнее (необязательно), "
    "в каталоге проекта: spec-runner tui --spec-prefix={ws}-"
)


#: та же строка для цепочки enterprise (язык один — английский); текст равен
#: переводу `TUI_HINT` в каталоге `lite` (сверяет тест)
TUI_HINT_EN = (
    "spec-loop (test): task implementation started · details (optional), in "
    "the project directory: spec-runner tui --spec-prefix={ws}-"
)


#: см. `lite.runlog.SCREEN_FD_ENV` (governance не импортирует lite)
SCREEN_FD_ENV = "DFL_SCREEN_FD"


def notice(text: str) -> None:
    """Строка в stdout (под `dfl` — это лог) и, если `dfl` увёл вывод в лог,
    ещё и на экран оператора: подсказку нужно видеть сразу, не в `dfl log`."""
    print(text, flush=True)
    fd = os.environ.get(SCREEN_FD_ENV, "")
    if not fd.isdigit():
        return
    with contextlib.suppress(OSError):
        os.write(int(fd), f"{text}\n".encode())


def _run_args(state: RunState) -> list[str]:
    return [
        "run",
        "--all",
        "--strict",
        f"--spec-prefix={state.ws_id}-",
        "--integration-pr",
    ]


def _spec_run(state: RunState, ops: Ops) -> int | None:
    """`spec-runner run … --integration-pr`; номер нового PR либо `None` (стоп).

    PR берётся только после НАБЛЮДЁННОГО кода 0, который пишется в запись
    ДО чтения списка PR. Возобновление начатой операции:
    - `exit = 0` записан — новый PR подхватывается без второго запуска;
    - исход не наблюдён (падение) и новый PR открыт — стоп: PR мог быть
      частичным, его закрывает человек;
    - ненулевой код и открыт частичный PR — плашка проекта и стоп: spec-runner
      пока не продолжает начатую ветку, а новая потеряла бы сделанное
      (#767); закрытый человеком PR = начать заново;
    - иначе (нового PR нет) — раннер перезапускается, открытые
      `spec-runner/run-*` PR уходят в `before` и не принимаются.
    """
    key = "spec-run"
    if not _mode_gate(state):
        return None
    if op_status(state, key) == "completed":
        return state.ops[key]["pr"]
    prs = _run_prs(state, ops)
    if prs is None:
        return None
    current = _open_numbers(prs)
    previous = state.ops.get(key)
    before = current
    if previous is not None:
        old = list(previous.get("before", []))
        pending = [n for n in current if n not in old]
        if pending and previous.get("exit") == 0:
            return _take_new_pr(state, ops, key, pending)
        if pending and "exit" not in previous:
            partial = ", ".join(f"#{n}" for n in pending)
            _stop(
                f"the outcome of spec-runner run was not observed, "
                f"integration-PR {partial} is open — it may be partial and is "
                "not accepted; close it and retry (a retry restarts the runner)"
            )
            return None
        if previous.get("exit") not in (None, 0) and _partial_stop(
            state, ops, prs, old
        ):
            return None
        before = sorted(set(old) | set(current))
    op_start(state, key, before=before)
    notice(TUI_HINT_EN.format(ws=state.ws_id))
    rc = run_progress.watched(
        lambda: ops.spec_runner(state.target_dir, _run_args(state)),
        target_dir=state.target_dir,
        prefix=f"{state.ws_id}-",
        tasks_rel=f"spec/{state.ws_id}-tasks.md",
        emit=notice,
        lang=LANG,
    )  # события задач и живой отсчёт на экране (#765)
    if rc != 0:
        return _record_run_failure(state, ops, key, rc, before)
    # Write-ahead наблюдённого успеха: повтор подхватит PR без перезапуска.
    state.ops[key]["exit"] = 0
    save(state)
    after = _open_run_prs(state, ops)
    if after is None:
        return None
    return _take_new_pr(state, ops, key, [n for n in after if n not in before])


def _incomplete_stop(state: RunState, ops: Ops, key: str, pr: int) -> bool:
    """Открытый PR прогона с несделанными задачами — плашка и стоп; `True` — стоп.

    Сверяется только приёмка нового PR: запись `completed`, принявшая
    частичный PR до этой сверки, сознательно не пересматривается —
    enterprise-путь в test-режиме, таких живых записей нет (ревью #805).
    """
    prs = _run_prs(state, ops)
    if prs is None:
        return True
    branch = run_resume.pr_branch(prs, pr)
    if branch is None:
        return False
    tasks_rel = f"spec/{state.ws_id}-tasks.md"
    progress = run_resume.read_progress(ops, state.target_dir, branch, tasks_rel)
    if progress is None:  # `exit = 0` остаётся: повтор сверит снова
        _screen_stop(run_resume.unread_stop(branch, pr, lang=LANG))
        return True
    if not run_resume.incomplete(progress):
        return False
    state.ops[key]["exit"] = run_resume.INCOMPLETE_EXIT
    save(state)
    notice(
        run_resume.banner(state.subject, state.repo_slug, branch, progress, lang=LANG)
    )
    _screen_stop(run_resume.resume_stop(branch, pr, lang=LANG))
    return True


def _take_new_pr(state: RunState, ops: Ops, key: str, new: list[int]) -> int | None:
    """Ровно один новый PR после кода 0 — операция завершена; иначе стоп.

    Задачи на ветке PR сделаны не все (штатная остановка раннера тоже даёт
    код 0) — запись становится упавшей попыткой, плашка и стоп (#767).
    """
    if len(new) == 1:
        if _incomplete_stop(state, ops, key, new[0]):
            return None
        _complete(state, key, pr=new[0], exit=0)
        return new[0]
    if new:
        _stop(
            f"spec-runner run: one new integration-PR was expected, "
            f"found {len(new)}: {new} — close the extra ones and retry"
        )
    else:
        _stop(
            "spec-runner run: no new integration-PR found — a retry restarts the runner"
        )
    return None


#: что даст повтор после ненулевого кода: с частичным PR — плашку и стоп
#: (#767), без него — перезапуск раннера
_RETRY_AFTER_FAIL = {
    True: "a retry shows what is done and does not create a new branch",
    False: "a retry restarts the runner",
}


def _record_run_failure(
    state: RunState, ops: Ops, key: str, rc: int, before: list[int]
) -> None:
    """Ненулевой код `spec-runner run`: `exit`/`failed_prs` в запись, стоп."""
    state.ops[key]["exit"] = rc
    save(state)
    after = _open_run_prs(state, ops)
    if after is None:
        return None
    failed = [n for n in after if n not in before]
    state.ops[key]["failed_prs"] = failed
    save(state)
    partial = ", ".join(f"#{n}" for n in failed) or "none"
    _stop(
        f"spec-runner run returned {rc}; partial integration-PRs: {partial} "
        f"— not accepted; resolve and retry ({_RETRY_AFTER_FAIL[bool(failed)]})"
    )
    return None


def _accept_code(state: RunState, ops: Ops, pr: int) -> int:
    """Приёмка integration-PR без мержа (`code-accept`): 0 — проверен."""
    key = "code-accept"
    if not _mode_gate(state):
        return 1
    facts = _read_facts(ops, state, pr)
    if facts is None:
        return 1
    head = str(facts.get("headRefOid") or "")
    record = state.ops.get(key)
    if record is not None and record.get("status") == "completed":
        result = record.get("result") or {}
        if result.get("head") == head and result.get("url"):
            done = (
                "merged by a human without automatic acceptance; the pipeline is finished"
                if result.get("reviewed") is False
                else f"checked; {accept_pr.ACCEPT_NO_MERGE_TEST}"
            )
            print(f"spec-loop (test): {result.get('url')} — head {head[:7]} {done}")
            return 0
        if facts.get("state") == "MERGED":
            return _finish_merged(state, key, pr, head, prev=result)
        # Новая голова: прежний итог — в `prev`, вердикт не переносится.
        op_start(state, key, pr=pr, prev=result)
    elif facts.get("state") == "MERGED":
        return _finish_merged(state, key, pr, head, prev=None)
    elif record is None:
        op_start(state, key, pr=pr)
    test = accept_pr.NoMergeAccept(
        known_positive=lambda h: positive_on(state, key, h),
        record_verdict=lambda v: record_review(state, key, v),
        record_result=lambda r: _complete(state, key, result=r),
    )
    return accept_pr.accept(
        state.repo, state.repo_slug, pr, ops, state.target_dir, test=test
    )


def _finish_merged(
    state: RunState, key: str, pr: int, head: str, *, prev: dict | None
) -> int:
    """PR с кодом вмержен человеком до проверки этой головы: конвейер закончен.

    Мерж PR с кодом в test — за человеком; после него проверять нечего, а
    ревью вмерженного PR отказывает (живой прогон Linux 12.11: повтор
    `dfl run` стопил прогон). Итог — в форме `accept_pr._finish_no_merge`
    (`url` — признак конца для `lite.pipeline.accepted_url`), с честным
    `reviewed: False`: эту голову автоматическая приёмка не проверяла.
    Прежний итог, если был, уходит в `prev`.
    """
    url = f"https://github.com/{state.repo_slug}/pull/{pr}"
    record = state.ops.get(key)
    if record is None or record.get("status") == "completed":
        op_start(state, key, pr=pr, **({"prev": prev} if prev else {}))
    # Иначе started-запись живёт дальше: её `verdict` (ревью этой головы
    # состоялось, приёмка встала после него) и `prev` сохраняет `_complete`.
    reviewed = positive_on(state, key, head)
    _complete(
        state,
        key,
        result={
            "pr": pr,
            "url": url,
            "head": head,
            "merged": True,
            "reviewed": reviewed,
        },
    )
    how = (
        "after an approving review of this head, the acceptance is not finished"
        if reviewed
        else "without automatic acceptance of this head"
    )
    print(f"spec-loop (test): {url} merged by a human {how} — the pipeline is finished")
    return 0


def run_chain(state: RunState, ops: Ops, tasks_pr: int) -> int:
    """Цепочка до приёмки integration-PR: 0 — код проверен (не вмержен), 1 — стоп."""
    if not _mode_gate(state):
        return 1
    if not _merge_spec_pr(state, ops, "tasks-merge", tasks_pr, "tasks-PR"):
        return 1
    if not _approve_tasks(state, ops):
        return 1
    approve_pr = state.ops["tasks-approve"]["pr"]
    if not _merge_spec_pr(state, ops, "approve-merge", approve_pr, "approve-PR"):
        return 1
    run_pr = _spec_run(state, ops)
    if run_pr is None:
        return 1
    return _accept_code(state, ops, run_pr)
