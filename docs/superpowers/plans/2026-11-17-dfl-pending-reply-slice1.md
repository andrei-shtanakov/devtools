# dfl: question out / answer in — slice 1 (protocol, "continue" pause, manual checks) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `dfl` without a terminal does not hit "run in terminal" at the review pause and manual checks: records the question, stops with code 0, accepts the answer via `dfl reply` command, and continues on the next `dfl run`.

**Architecture:** New module `lite/pending.py` — question object, waiting-question file and recorded-answers file in the run directory, answer validation by kind. Waiting spots receive an "asker" (`Ask = Callable[[Question], str | None]`): in terminal — as before, without terminal — `pending.asker(run_dir)` (recorded answer exists → returns it; none → question recorded, `None`). Commands `dfl pending` / `dfl reply` — thin wrappers.

**Tech Stack:** Python 3.12, stdlib (`json`, `hashlib`, `dataclasses`), pytest; run `uv run --frozen --group governance pytest`.

**Spec:** `docs/superpowers/specs/2026-11-17-dfl-skill-desktop-design.md` (§5.1, §5.5, §6 p.1). Slices 2–5 — separate plans.

## Global Constraints

- Terminal behavior does not change: existing screen/dialog tests (`tests/test_lite_review_pause.py`, `tests/test_lite_manual_ask.py`, `tests/test_lite_personal_review.py`, `tests/test_lite_dfl_owner_review.py`, `tests/test_lite_dfl_review.py`, `tests/test_lite_dfl_personal.py`) pass **without modifications**.
- Waiting for human — code 0, not failure; `dfl reply` refusal — code 2 via `DflError` (like other `dfl` refusals).
- All human-facing strings — in English, in the style of neighboring constants.
- Terminal wins: in terminal the question is asked live, waiting question is dismissed. Already-recorded (`dfl reply`) answer — human's answer: taken in terminal too.
- No repeated paid calls on continuation (in slice 1 there are no agent spots before the question — verified in slice 2).
- `ruff check`, `ruff format --check` (`uv run --frozen --group selfcheck`) and full `pytest` are green.

## Review Focus

- `dfl reply` with id of previous question (question changed while human was thinking) — refusal "question has changed: dfl pending", answer not recorded. → Task 1, Task 2.
- Answer recorded (`dfl reply`), and the next `dfl run` launched in terminal — recorded answer is used, not asked again. → Task 3.
- Manual check "with caveat" without caveat text — `reply` refusal; "not done" without note — accepted. → Task 1.
- Review-pause remarks without terminal (not supported in slice 1) — `reply` refuses with hint "remarks — in terminal: dfl run", "continue" is accepted. → Task 1, Task 4.
- Personal and enterprise run at one repo — `pending`/`reply` take the same run that `dfl run` would choose (personal first, RF-4). → Task 2.

---

### Task 1: `lite/pending.py` — question, storage, answer validation

**Files:**
- Create: `lite/pending.py`
- Test: `tests/test_lite_pending.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Question: kind: str; key: str; text: str; options: tuple[str, ...] = (); links: tuple[str, ...] = (); accepts: str = ""` and property `id -> str` = `f"{kind}:{key}:{sha256(text)[:8]}"`.
  - `REVIEW = "review"`, `MANUAL = "manual"` — slice 1 kinds.
  - `PENDING_FILE = "pending.json"`, `REPLIES_FILE = "replies.json"`.
  - `Ask = Callable[[Question], str | None]`.
  - `def asker(run_dir: Path) -> Ask` — has answer for `q.id` in `replies.json` → delete from there, remove `pending.json`, return text; none → write `pending.json` (`as_dict(q)` + `run_dir`-independent fields + `"at"` ISO time), return `None`.
  - `def load(run_dir: Path) -> dict | None` — waiting question or `None` (corrupt file = `None`).
  - `def clear(run_dir: Path) -> None`.
  - `def check(kind: str, text: str) -> str | None` — refusal reason or `None`.
  - `def record(run_dir: Path, qid: str, text: str) -> None` — raises `PendingError` if `load()` is empty or its id ≠ `qid`, or `check()` returned a reason; otherwise answer into `replies.json`.
  - `class PendingError(Exception)`.
  - `def wait_line(q: Question) -> str` — `"awaiting answer: {first line of text} — question: dfl pending; answer: dfl reply --id {q.id} --text '…'"`.
  - `def parse_manual(text: str) -> dict` — `{"verdict", "note"}` by words from `manual_ask._WORDS` (move `_WORDS` to public `VERDICT_WORDS` there, `manual_ask` references it).
- Consumes: `governance.manual_checks` (`DONE`, `NOT_DONE`, `CAVEAT`), verdict words from `lite.manual_ask` (move `_WORDS` to public `VERDICT_WORDS` there, `manual_ask` references it).

- [ ] **Step 1: Failing tests**

```python
def test_question_id_stable_and_content_bound():
    a = pending.Question(pending.REVIEW, "design", "design stage ready")
    assert a.id == pending.Question(pending.REVIEW, "design", "design stage ready").id
    assert a.id != pending.Question(pending.REVIEW, "design", "different text").id
    assert a.id.startswith("review:design:")

def test_asker_writes_pending_then_returns_recorded_reply(tmp_path):
    q = pending.Question(pending.REVIEW, "design", "please review")
    ask = pending.asker(tmp_path)
    assert ask(q) is None
    assert pending.load(tmp_path)["id"] == q.id
    pending.record(tmp_path, q.id, "done")
    assert ask(q) == "done"
    assert pending.load(tmp_path) is None
    assert ask(q) is None  # answer consumed — question recorded again

def test_record_refuses_stale_id(tmp_path):
    pending.asker(tmp_path)(pending.Question(pending.REVIEW, "a", "x"))
    with pytest.raises(pending.PendingError, match="question has changed"):
        pending.record(tmp_path, "review:a:00000000", "done")

def test_record_refuses_without_pending(tmp_path):
    with pytest.raises(pending.PendingError, match="no question"):
        pending.record(tmp_path, "review:a:00000000", "done")

def test_check_review_accepts_only_done_words_in_slice1():
    assert pending.check(pending.REVIEW, "done") is None
    assert "in terminal" in pending.check(pending.REVIEW, "fix requirements")

def test_check_manual():
    assert pending.check(pending.MANUAL, "1") is None
    assert pending.check(pending.MANUAL, "not done") is None
    assert pending.check(pending.MANUAL, "3") is not None  # caveat without text
    assert pending.check(pending.MANUAL, "with caveat: Chrome only") is None
    assert pending.check(pending.MANUAL, "maybe") is not None
    assert pending.parse_manual("2: email not received") == {
        "verdict": mc.NOT_DONE, "note": "email not received"}
```

- [ ] **Step 2:** `uv run --frozen --group governance pytest tests/test_lite_pending.py -q` → FAIL (module missing).
- [ ] **Step 3:** Implement `lite/pending.py` per Interfaces. File writes — via temp file and `os.replace`. "Continue" words for review — `review_pause.DONE_WORDS`. Refusal texts: `"no question waiting for answer — dfl pending"`, `"question has changed — dfl pending"`, review remarks: `"stage remarks are only accepted in terminal for now: dfl run; to continue without remarks — \"done\""`, manual: `"answer: 1/done, 2/not done[: note], 3/with caveat: <text>"`.
- [ ] **Step 4:** same pytest → PASS; `tests/test_lite_manual_ask.py` → PASS without modifications.
- [ ] **Step 5:** Commit `feat(dfl): lite/pending — question out / answer in (#766)`.

### Task 2: commands `dfl pending` and `dfl reply`

**Files:**
- Modify: `lite/dfl.py` (`_parser`, subcommand dispatcher ~line 446, new `pending_cmd`, `reply_cmd`, `_pending_dir`)
- Test: `tests/test_lite_dfl_pending.py`

**Interfaces:**
- Consumes: Task 1 (`load`, `record`, `PendingError`).
- Produces:
  - `def _pending_dir(cwd: Path, subject: str | None) -> Path | None` — run directory that `dfl run` would continue: active personal (`personal_state.active_for(slug, subject=subject)` → `personal_state.run_dir(run_id)`), otherwise enterprise `_current_run(repo, subject)` → `rs.run_dir(run_id)`; engineer run with open manual checks — its directory (as `_engineer_step` selects).
  - `def pending_cmd(cwd: Path, subject: str | None, *, as_json: bool) -> int` — no question: "no questions" (json: `null`), code 0; has one: text, options, links, what is accepted, `dfl reply --id …` line (json: `pending.json` record as-is), code 0.
  - `def reply_cmd(cwd: Path, subject: str | None, qid: str, text: str) -> int` — under `run_lock.run_lock(run_id)`; `PendingError` → `DflError`; success: "answer recorded — continue: dfl run", code 0.
  - CLI: `dfl pending [--json] [--subject S]`; `dfl reply --id ID (--text T | --file F) [--subject S]`. `pending` and `reply` — do not add to `LOGGED_COMMANDS`.

- [ ] **Step 1: Failing tests** (run fixtures — as in `tests/test_lite_dfl_owner_review.py` / `test_lite_dfl_personal.py`):
  - `test_pending_none` — no question → output "no questions", code 0; `--json` → `null`.
  - `test_pending_shows_question_and_reply_hint` — recorded `Question(MANUAL, "BEH-01", "…")` → output contains text and `dfl reply --id manual:BEH-01:`.
  - `test_reply_records_and_hints_run` — code 0, `replies.json` contains answer, output "continue: dfl run".
  - `test_reply_stale_id_refused` — code 2, `replies.json` not created.
  - `test_pending_prefers_personal_run` — repo has both personal and enterprise run with questions → personal run's question is shown.
  - `test_reply_text_from_file` — `--file` with multiline text.
- [ ] **Step 2:** pytest → FAIL.
- [ ] **Step 3:** Implement per Interfaces.
- [ ] **Step 4:** `pytest tests/test_lite_dfl_pending.py tests/test_lite_dfl.py -q` → PASS.
- [ ] **Step 5:** Commit `feat(dfl): pending and reply commands (#766)`.

### Task 3: manual checks without terminal

**Files:**
- Modify: `lite/manual_ask.py` (`settle`, `is_wait`)
- Modify: `lite/dfl.py:1541` (`_manual_step`), `lite/personal/flow.py:~998` (`ma.settle` call)
- Test: `tests/test_lite_manual_ask_remote.py`

**Interfaces:**
- Consumes: Task 1 (`Question`, `MANUAL`, `asker`, `parse_manual`, `wait_line`, `clear`).
- Produces: `settle(..., tty: bool, read: Read, ask: pending.Ask | None = None, ...)` — `tty` → as before, but before the first question: recorded answer for `Question(MANUAL, beh_id, mc.question(check))` (if any) is taken instead of reading, `pending.clear`; not `tty` and `ask` is set → for each unanswered check `ask(q)`: `None` → return `pending.wait_line(q)`; text → `parse_manual`, save as terminal answer (`at`, `issue=None`), `save()`; not `tty` and `ask is None` → previous `NO_TTY`. `is_wait` recognizes the `wait_line` string too (prefix `"waiting for answer: "`).
  - Callers pass `ask=pending.asker(<run directory>)` (enterprise — `rs.run_dir(state.run_id)`, personal — `run_dir(run.run_id)`).

- [ ] **Step 1: Failing tests:**
  - `test_remote_first_call_writes_question_and_waits` — 2 checks, not tty → reason starts with "waiting for answer:", `is_wait` → True, `pending.load` — first check, `answers` empty.
  - `test_remote_reply_then_next_question` — `record(… "1")` → second `settle`: first answered `DONE`, waiting for second.
  - `test_remote_all_answered_publishes` — after two answers `settle` → `None`, fake `ops` received publication exactly once.
  - `test_recorded_reply_used_in_terminal` — recorded answer, `tty=True`, `read` fails on first check (`pytest.fail`) and answers "1" on second → both answered.
  - Regression: `tests/test_lite_manual_ask.py`, `tests/test_lite_dfl_manual*.py`, `tests/test_lite_personal_*` — without modifications.
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** PASS + regression.
- [ ] **Step 5:** Commit `feat(dfl): manual checks without terminal via dfl reply (#766)`.

### Task 4: review pause "continue" without terminal (both paths)

**Files:**
- Modify: `lite/review_pause.py` (new `def ask_remote(stage: str, stage_label: str, paths: list[Path], *, ask: pending.Ask) -> str | None`)
- Modify: `lite/personal/flow.py:_review` (`not ctx.tty()` branch)
- Modify: `lite/dfl.py` (`run` branch without terminal; `_owner_node`, `_owner_pause`, `_owner_review_rounds` — parameter `ask: pending.Ask | None = None`)
- Test: `tests/test_lite_review_pause_remote.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `ask_remote` — question `Question(REVIEW, stage, f"stage \"{label}\" done and passed review — please review", links=tuple(file://…))`, `accepts="done"`; `ask` returned `None` → `None`; otherwise `""` (answer "continue" — the only one `check` will pass).
  - Personal `_review`: without terminal instead of `NO_TTY` — `ask_remote(stage, label, paths, ask=pending.asker(rd))`; `None` → `ctx.run.stop_reason = wait_line(q)` (without `ctx.stopped`: code 0), `return False`; `""` → same branch as "continue" in terminal (brief: check against `brief.json`; node: `_edited_on_pause`).
  - Enterprise: `run()` without terminal when `_owner_review_run(...)` is not `None` → `_owner_review_rounds(target, subject, role, code, ask=pending.asker(rs.run_dir(state.run_id)))`; in `_owner_node` when `ask` is set and `batch` is empty — `rp.ask_remote` instead of `rp.ask`; `None` → print `wait_line`, code 0. Unanswered remarks (`batch` not empty) without terminal — previous `orv.NO_TTY` hint (fix — slice 2).
  - Terminal: before `rp.ask` recorded answer (if any) is used, `pending.clear(rd)`.

- [ ] **Step 1: Failing tests:**
  - `test_personal_pause_remote_waits_then_continues` — personal run at `design` pause, `tty=False`: `advance` → code 0, `stop_reason` starts with "waiting for answer:"; `record(… "done")`; `advance` → step passed the pause.
  - `test_enterprise_pause_remote_waits_then_continues` — run `WAITING_OWNER_REVIEW`, `dfl run` without terminal → code 0, `pending.json` with kind `review`; reply "done" → next `dfl run` writes op `runner.review_pause_passed`.
  - `test_pause_remote_w4_two_nodes` — W4 (design + acceptance): two questions in sequence, one per call.
  - `test_pause_manual_edit_then_done_rechecks` — personal: file edited manually after showing, "continue" via reply → recheck, as in terminal.
  - Regression: existing pause test files — without modifications.
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** PASS + regression.
- [ ] **Step 5:** Commit `feat(dfl): review pause "done" without terminal (#766)`.

### Task 5: `dfl status` and hint

**Files:**
- Modify: `lite/dfl.py` (`status`: line "waiting for answer: … — dfl pending" at level 0, if the run has `pending.json`)
- Modify: `docs/darkfactory-for-colleagues.md` (section about working without terminal: `dfl pending`, `dfl reply`, what is supported in slice 1)
- Test: `tests/test_lite_dfl_pending.py` (add), `tests/test_lite_docs.py` (if the command list is pinned there — extend)

- [ ] **Step 1: Failing test** `test_status_shows_pending` — run has a waiting question → `dfl status` contains "waiting for answer:" and "dfl pending".
- [ ] **Step 2:** FAIL. **Step 3:** implement, update hint. **Step 4:** full `uv run --frozen --group governance pytest -q` → PASS; `uv run --frozen --group selfcheck ruff check .` and `ruff format --check .` → clean.
- [ ] **Step 5:** Commit `docs(dfl): pending/reply in status and quick-reference (#766)`.
