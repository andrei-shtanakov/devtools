# dfl: question out / answer in — slice 2 (owner remarks, edge-check resolution) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Without a terminal, `dfl` accepts stage remarks via `dfl reply`, revises the stage, posts the "Delete D-02?" question and edge-check resolution questions as pending questions (`pending.json`, code 0), and continuation on the next `dfl run` does not repeat the paid work done before the question, while the round limit is the same as in the terminal.

**Architecture:** The slice 1 protocol (`lite/pending.py`: `Question`, `asker`, `take`, `record`, `check`) gets two new question kinds and answer validation against the recorded question. Place 4 (`lite/owner_review.py`) saves the result of a paid revision (candidate) in the run directory before posting the question and picks it up on continuation. Place 5 (`lite/edge_resolve.py`) asks via `Ask`, triage is already cached (`cache_dir=run_dir`), decisions are already written to the journal immediately; the round number and findings of a pending round are saved in the run directory so continuation does not do an extra paid check and does not reset the limit.

**Tech Stack:** Python 3.12, stdlib, pytest; `uv run --frozen --group governance pytest`.

**Spec:** `docs/superpowers/specs/2026-11-17-dfl-skill-desktop-design.md` (§5.1, §5.6 p.5, §6 p.2, §7). Slice 1 — `docs/superpowers/plans/2026-11-17-dfl-pending-reply-slice1.md` (merged, #803/#804).

## Global Constraints

- Terminal behavior is unchanged: existing screen/dialog tests (`tests/test_lite_review_pause.py`, `tests/test_lite_owner_review.py`, `tests/test_lite_edge_resolve.py`, `tests/test_lite_personal_review.py`, `tests/test_lite_dfl_owner_review.py`, `tests/test_lite_dfl_review.py`, `tests/test_lite_dfl_personal.py`, `tests/test_lite_personal_flow.py`) pass **without modification**. If a test fails — change the code, not the test.
- Waiting for human — code 0 and line `pending.wait_line(q)`; `dfl reply` refusal — `PendingError` (code 2 via `DflError`, as in slice 1).
- Terminal wins: in a terminal, `pending.take(run_dir, q)` first (a recorded `dfl reply` — the human's answer), otherwise live input, after live input `pending.discard(run_dir)`.
- Paid calls on continuation: N cycles of `dfl run` → `dfl reply` without terminal = the same number of triage, rewrite and check calls as one terminal pass with the same answers (§7). Counters — `PaidCalls`/`ctx.calls` of fakes.
- The revision candidate and pending round state are written **only when the question has been posted to `pending.json`**; a purely terminal run does not create them (byte-identical previous behavior).
- Remarks on the **brief** of the personal path without terminal are still not accepted (`REVIEW_REFUSAL`) — this is slice 4 (§5.6 p.1).
- Texts in Russian, in the style of neighboring constants; `ruff check`, `ruff format --check`, full `pytest` green.

## Review Focus

- Human answered the first of two "Delete …?" questions, the second is waiting — the next `dfl run` does not call the author again and does not re-ask the first. → Task 2.
- The stage file was edited by hand while the "Delete …?" question was waiting — the candidate is not picked up (sha `before` differs), the pending question is cleared, revision from scratch. → Task 2.
- `dfl reply` with a number outside the range of edge-question options or "disagree:" without a reason — refused, answer not recorded. → Task 1.
- Waiting on the second resolution round: continuation stays on the second round (the "accept anyway" option is offered in `test`), does not start from the first. → Task 4.
- Node was edited by hand while waiting for an edge question (personal path) — saved findings are not used, check from scratch. → Task 4.

---

### Task 1: `lite/pending.py` — new kinds and validation against the recorded question

**Files:**
- Modify: `lite/pending.py`
- Test: `tests/test_lite_pending.py` (new tests only; existing ones — without modification)

**Interfaces:**
- Produces:
  - `REMARKS_CONFIRM = "remarks-confirm"`, `EDGE = "edge"`.
  - `def check(kind: str, text: str, rec: Mapping | None = None) -> str | None` — `rec` — the recorded question (`load()`); `record()` passes it.
    - `REVIEW`: the word "done" (`REVIEW_DONE_WORDS`) — accepted; non-empty text — accepted as remarks, **except** `rec["key"] == "brief"` → `REVIEW_REFUSAL`; empty — `REVIEW_REFUSAL`.
    - `REMARKS_CONFIRM`: accepts `{"1", "yes", rec["options"][0]}` and `{"2", "no", "keep", "keep as was"}` (case-insensitive); otherwise `CONFIRM_REFUSAL = "answer: 1/{yes} or 2/keep"`.
    - `EDGE`: a number `1..len(rec["options"])`; `"own: …"`/`"disagree: …"` with non-empty remainder (prefixes and comparison like `edge_resolve._starts`: case and "yo" do not matter); otherwise `EDGE_REFUSAL = "answer: option number 1–{n}, \"own: …\" or \"disagree: <why>\""`.
  - `def is_done(text: str) -> bool` — `text.strip().casefold() in REVIEW_DONE_WORDS`.
- Consumes: nothing new.

- [ ] **Step 1: Failing tests**

```python
def _rec(kind, key="design", options=()):
    return {"kind": kind, "key": key, "options": list(options)}

def test_review_reply_accepts_remarks_except_brief():
    assert pending.check(pending.REVIEW, "remove D-02", _rec(pending.REVIEW)) is None
    assert pending.check(pending.REVIEW, "done", _rec(pending.REVIEW)) is None
    assert pending.check(pending.REVIEW, "remove", _rec(pending.REVIEW, "brief")) == pending.REVIEW_REFUSAL
    assert pending.check(pending.REVIEW, "  ", _rec(pending.REVIEW)) == pending.REVIEW_REFUSAL

def test_confirm_reply_words():
    rec = _rec(pending.REMARKS_CONFIRM, "design:D-02", ("delete", "keep"))
    for ok in ("1", "2", "Delete", "yes", "keep as was"):
        assert pending.check(pending.REMARKS_CONFIRM, ok, rec) is None
    assert pending.check(pending.REMARKS_CONFIRM, "drop", rec) is not None  # word from another question

def test_edge_reply_range_and_prefixes():
    rec = _rec(pending.EDGE, "a/b/R1", ("option A", "option B"))
    assert pending.check(pending.EDGE, "2", rec) is None
    assert pending.check(pending.EDGE, "3", rec) is not None
    assert pending.check(pending.EDGE, "Own: otherwise", rec) is None
    assert pending.check(pending.EDGE, "disagree:", rec) is not None
    assert pending.check(pending.EDGE, "skip", rec) is not None

def test_record_checks_against_recorded_question(tmp_path):
    q = pending.Question(pending.EDGE, "a/b/R1", "remark", options=("A",))
    pending.asker(tmp_path)(q)
    with pytest.raises(pending.PendingError):
        pending.record(tmp_path, q.id, "2")
    pending.record(tmp_path, q.id, "1")
```

- [ ] **Step 2:** `uv run --frozen --group governance pytest tests/test_lite_pending.py -q` — FAIL (no `EDGE`, `REMARKS_CONFIRM`).
- [ ] **Step 3:** Implement; `record()` calls `check(kind, text, current)`.
- [ ] **Step 4:** Same run and `tests/test_lite_dfl_pending.py` — PASS.
- [ ] **Step 5:** Commit `dfl pending: remarks-confirm and edge kinds, remarks via reply (#766 slice 2)`.

---

### Task 2: `lite/owner_review.py` — revision candidate and "Delete …?" question without terminal

**Files:**
- Modify: `lite/owner_review.py`, `lite/review_pause.py`
- Test: `tests/test_lite_owner_review_remote.py` (new)

**Interfaces:**
- Consumes: Task 1 (`REMARKS_CONFIRM`, `Question`, `Ask`, `take`, `discard`, `wait_line`).
- Produces:
  - `WAITING = "waiting"` — new outcome of `revise_by_owner`; detail — `pending.wait_line(q)`.
  - `CANDIDATE_FILE = "owner-revise.json"`.
  - `def revise_by_owner(path, text, *, revise, read, ask: pending.Ask | None = None, store: Path | None = None) -> tuple[str, str]` — new parameters are keyword-only; with `ask is None and store is None` behavior is byte-identical to before.
  - `review_pause.confirm_question(stage: str, item: str, kind: str, title: str) -> pending.Question` — `kind=REMARKS_CONFIRM`, `key=f"{stage}:{item}"`, `text` — the same string `_QUESTIONS[kind][0].format(named=…)`, `options=(agreement word, "keep")`.
  - `review_pause.confirm_remote(items, *, stage, titles, kinds, ask, answers: dict[str, bool]) -> set[str] | None` — for each id without an answer in `answers`, calls `ask`; answer — in `answers` (caller saves), `None` — question posted. Result — resolved ids, when all are answered.
- Candidate (`store / CANDIDATE_FILE`): `{"path": path.name, "before": sha256(before), "decisions": text, "after": <text after first revision>, "answers": {id: bool}}`.
  - Written after the first revision, only if further questions are needed and `ask` is set (or in terminal when `pending` is recorded — terminal continues the candidate).
  - Picked up if `path`, `before` and `decisions` match: `after` is written to file, `revise` is not called.
  - Not matched — deleted, `pending.discard(store)` (old revision's question), revision from scratch.
  - Deleted on any final outcome (`ACCEPTED`, `UNCLEAR`, `FAILED`); on `WAITING` the stage file is returned to `before`, candidate remains.
- Repeat (second `revise` call with `KEEP_NOTE`) — in the same call where all answers arrived; no questions after it (as now).

- [ ] **Step 1: Failing tests** (fake `revise` counts calls and writes pre-set text)

```python
def test_remote_confirm_waits_and_keeps_candidate(tmp_path): ...
    # first call: revise 1 time, result WAITING, file = before,
    # pending.json of remarks-confirm kind for first id, owner-revise.json exists

def test_resume_takes_candidate_without_second_revise(tmp_path): ...
    # dfl reply "1" for first id → second call: revise not called,
    # question for second id; reply "2" → third call: repeat with KEEP_NOTE
    # (revise.calls == 2 total), ACCEPTED, no candidate

def test_candidate_dropped_when_file_edited(tmp_path): ...
    # file corrected manually between calls → candidate and pending removed,
    # revise called again

def test_terminal_takes_recorded_confirm(tmp_path): ...
    # pending recorded, reply "1", call with ask=None, read without lines →
    # answer taken from replies.json, input not read

def test_without_store_behaviour_unchanged(tmp_path): ...
    # ask=None, store=None → owner-revise.json not created
```

- [ ] **Step 2:** `uv run --frozen --group governance pytest tests/test_lite_owner_review_remote.py tests/test_lite_owner_review.py tests/test_lite_review_pause.py -q` — new tests FAIL, old tests PASS.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Same run — PASS.
- [ ] **Step 5:** Commit `owner_review: revision candidate and deletion question without terminal (#766 slice 2)`.

---

### Task 3: place 4 in both paths — remarks via `dfl reply`

**Files:**
- Modify: `lite/review_pause.py` (`ask_remote`), `lite/personal/flow.py` (`_pause_answer`, pause loop ~l.479, `_revise_by_owner`), `lite/dfl.py` (`_owner_node`, `_owner_answer_remote`)
- Test: `tests/test_lite_personal_review_remote.py`, `tests/test_lite_dfl_owner_review_remote.py` (new)

**Interfaces:**
- Consumes: Task 1 (`is_done`), Task 2 (`WAITING`, parameters `ask`/`store`).
- Produces:
  - `rp.ask_remote(...) -> str | None`: `""` — "done" (`pending.is_done`), text — remarks, `None` — waiting.
  - Personal path: remarks without terminal are recorded (`rp.record`) and revised (`_revise_by_owner` with `ask=pending.asker(rd)`, `store=rd`); `NO_TTY` stop for incomplete remarks is removed for `design`/`decomposition` stages (kept for `brief`).
  - `WAITING` → `_stop_wait(ctx, detail)` (code 0); `ctx.stopped` is not set.
  - Enterprise: `_owner_node` with `ask` revises the same way; `WAITING` → `say(detail)`, code 0; "forward" is remembered in `review-acked.json` only for "forward", not for remarks.

- [ ] **Step 1: Failing tests** — on fakes of each path, without terminal:
  - `test_remarks_by_reply_revise_and_continue` — pause → `reply "remove D-02"` → `dfl run`: revision (1 author call), "Delete D-02 …?" question in `pending.json`, code 0 → `reply "1"` → `dfl run`: author not called, stage re-checked, pause again (like terminal after revision) → `reply "done"` → stage passed. Result `calls.revise == 1`.
  - `test_brief_remarks_by_reply_refused` (personal) — `dfl reply` with text at brief pause → refused with `REVIEW_REFUSAL`.
  - `test_remote_cycle_paid_calls_equal_terminal` — same scenario in terminal (input: "remove D-02", "1", "done") and without terminal: identical paid call counters.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** New tests and all tests from Global Constraints — PASS.
- [ ] **Step 5:** Commit `dfl: stage remarks via dfl reply in both paths (#766 slice 2)`.

---

### Task 4: place 5 — edge-check resolution questions without terminal, round is preserved

**Files:**
- Modify: `lite/edge_resolve.py`, `lite/dfl.py` (`_resolve_rounds`, `_resolve`, `_run_chatting`), `lite/personal/flow.py` (edge loop ~l.350)
- Test: `tests/test_lite_edge_resolve_remote.py`, `tests/test_lite_dfl_edge_remote.py` (new)

**Interfaces:**
- Consumes: Task 1 (`EDGE`, `check`).
- Produces (in `lite/edge_resolve.py`):
  - `Outcome.WAITING = "waiting"` — question posted, run is waiting.
  - `resolve(..., ask: pending.Ask | None = None)`, `resolve_scope(..., ask: pending.Ask | None = None)`.
  - `def edge_question(q: _Question, question: str) -> pending.Question` — `kind=EDGE`, `key="/".join(finding.key)`, `text` — lines printed by `_ask` before the options list (remark, "same rule…", question), `options` — `_option_line` of each option and `offer` if present, `accepts=ANSWER_HELP`.
  - `_ask`: with `ask` — answer from `ask(q)`, `None` → waiting; in terminal first `pending.take(scope.run_dir, q)`, otherwise live input (after live input `pending.discard`). Answer is parsed by the same `_parse`.
  - `WAIT_FILE = "edge-wait.json"`, `{slot: {"round": int, "node": sha256 | null, "findings": [...]}}`, where `slot` — `f"wave-{wave}"` (enterprise) or `f"node-{kind}"` (personal). Functions `wait_load(run_dir, slot) -> dict | None`, `wait_save(run_dir, slot, data) -> None`, `wait_clear(run_dir, slot) -> None`. Findings — `dataclasses.asdict(Finding)` and back.
- Round rules (§5.6 p.5):
  - `WAITING` → save the current round number (enterprise) / round, node sha and findings (personal).
  - Any other outcome, convergence or limit — `wait_clear`.
  - On start: if record exists → continue from its round.
  - Enterprise: with a pending edge question (`pending.load(rd)["kind"] == EDGE`), `_run_chatting` does not do the initial `_step` (otherwise a paid recheck of an unchanged node).
  - Personal: with matching node sha, saved findings are used instead of `check_node` (without `ctx.calls.check += 1`); sha does not match — record and question cleared, normal check.
- Without terminal, personal path passes `ask=pending.asker(rd)`, enterprise — `pending.asker(rs.run_dir(...))` when `not _is_tty()`.
- `WAITING`: personal path — `_stop_wait(ctx, wait_line)`; enterprise — `say(wait_line)`, code 0, without "what to fix" (`_say_next`).

- [ ] **Step 1: Failing tests**
  - `test_edge_question_written_without_tty` — `resolve_scope` with `ask=pending.asker(rd)`: `WAITING`, `pending.json` of kind `edge` with options, triage 1 time, no rewrite.
  - `test_edge_resume_no_repaid_triage_or_check` (both paths) — reply «1» → `dfl run`: triage from cache (`calls.triage` does not grow), check before rewrite not called, rewrite 1.
  - `test_waiting_on_second_round_keeps_round` — waiting on round 2 in `test`: continuation offers "accept anyway" (option `OVERRIDE_OFFER` in `options`), after it round 1 does not start.
  - `test_personal_edited_node_drops_saved_findings` — node sha changed → check from scratch, pending question cleared.
  - `test_edge_remote_paid_calls_equal_terminal` — counters equal terminal pass with the same answers.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** New tests and all tests from Global Constraints — PASS.
- [ ] **Step 5:** Commit `dfl: edge-check resolution without terminal, round saved in run directory (#766 slice 2)`.

---

### Task 5: documentation and end-to-end check

**Files:**
- Modify: `README.md` (section on `dfl pending`/`dfl reply`), `docs/darkfactory-for-colleagues.md` (accepted answer forms for `dfl reply`), `lite/dfl.py` (`--help` on `reply`: list of kinds)

- [ ] **Step 1:** README and quick-reference: which answers `dfl reply` accepts for `review` (remarks in words, except brief on personal path), `remarks-confirm`, `edge`; that continuation does not repeat paid work.
- [ ] **Step 2:** `uv run --frozen --group selfcheck ruff check . && uv run --frozen --group selfcheck ruff format --check .` and full `uv run --frozen --group governance pytest -q` — green.
- [ ] **Step 3:** Commit `docs: dfl reply — remarks, deletion question, edge-check resolution (#766 slice 2)`.
