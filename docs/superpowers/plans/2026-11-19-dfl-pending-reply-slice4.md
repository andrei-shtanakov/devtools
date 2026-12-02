# dfl: question out / answer in — slice 4 (personal path without a terminal) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Without a terminal the personal path interview is conducted by Claude sessions (skill): `dfl run` posts a waiting question "brief needed", the skill writes a conversation log via `dfl note`, submits the brief via `dfl brief`, `dfl` itself builds the summary and asks "Correct?" via `dfl reply`; brief remarks at the pause are accepted without a terminal too.

**Architecture:** New module `lite/personal/remote_interview.py` — personal path interview without a terminal on top of the same `interview.jsonl` log, the same brief checks (`brief_problems`, `demote_uncovered`) and the same limits as the terminal `interviewer.py`; common logic "accept brief or return problems" extracted from `interviewer._settle_brief` into a pure function. Protocol `lite/pending.py` gets two kinds: `interview-personal` (brief needed; answer — `dfl note`/`dfl brief`, not `dfl reply`) and `brief-confirm` ("Correct?" on a summary built by `dfl`). `lite/personal/flow.py` without a terminal calls the remote interview instead of the terminal one.

**Tech Stack:** Python 3.12, stdlib, pytest; `uv run --frozen --group governance pytest`.

**Spec:** `docs/superpowers/specs/2026-11-17-dfl-skill-desktop-design.md` (§5.1, §5.2 "Personal path", §5.3, §5.6 pp.1–3, §6 p.4, §7). Slices 1–3 — `docs/superpowers/plans/2026-11-17-dfl-pending-reply-slice1.md`, `…-slice2.md`, `2026-11-19-dfl-pending-reply-slice3.md` (merged).

## Decisions (confirmed by owner on 19.11 in conversation; §8 of the spec left them to the builder)

- **R1. "Brief needed" — `interview-personal` question.** Without a terminal the interview step posts it (key `brief`, text — `NEED_BRIEF` with subject) and `dfl run` exits with code 0 and a wait line. `data` record: `subject`, `transcript` (absolute path `interview.jsonl`), `prompt` (absolute path `prompts/interviewer.md` for run language), `lang`, `questions`, `max_questions` (= `MAX_QUESTIONS`), `checks_in_row`, `max_checks_in_row`. `dfl reply` to it — refusal `PERSONAL_REPLY_REFUSAL` (answer — `dfl note`/`dfl brief`).
- **R2. Log — `dfl note`.** `dfl note --id <id> --role agent|human --text '…' [--option '…' …]`: agent reply written as `{"role":"agent","kind":"ask","text":…, "options":[…]}`, human — `{"role":"human","text":…}`, to the same `interview.jsonl`. Only while waiting for `interview-personal` with this id (otherwise `pending.NO_PENDING`/`pending.STALE`). Agent question beyond `MAX_QUESTIONS` — refusal `CAP_REFUSAL` (collect the brief). `--option` on human — refusal. Empty text — refusal.
- **R3. Brief — `dfl brief`, but not a record.** `dfl brief --id <id> --file brief.json [--accept-uncovered]` (file — `brief_from_json` object, without `{"brief": …}` wrapper). Wrong form — refusal `DflError` with text `FormError`. Then — shared with terminal function `settle(...)`: forced (question limit, `MAX_CHECKS_IN_ROW` checks in a row, or `--accept-uncovered`) — functions without criterion and remaining problems in "To clarify"; otherwise problems → agent `brief` + `check` replies in log (like terminal), problem output line by line, **code 1**. Brief without goals or functions → `agent/brief` reply in log, output `NOTHING_TO_BUILD_REMOTE`, code 1. Accepted → draft `brief-draft.json` in run directory, `agent/summary` reply with `render_brief` in log, `brief-confirm` question instead of `interview-personal`, summary output and wait line, code 0.
- **R4. "Correct?" — `brief-confirm` via `dfl reply`.** Question text — summary + `"\n\n"` + `interviewer.CONFIRM`; id — hash of the text, so the answer is bound exactly to the shown summary. `dfl reply` accepts any non-empty text. Next `dfl run`: "1"/word from `interviewer.YES_WORDS` → brief from draft is recorded as in terminal (`flow._write_brief`), draft deleted; otherwise → human reply `FIX_PREFIXES[lang] + <text without prefix "fix:"/"2">` (like `interviewer._correction`, bare "2" — `dfl reply` refusal: correction required in words), draft deleted, `interview-personal` again.
- **R5. Terminal wins.** Terminal interview (`flow._interview` when `ctx.tty()`) before start removes `pending.json`, `replies.json` and `brief-draft.json` (`remote_interview.reset`) and continues the same log (RF-1 already exists). Terminal behavior does not change.
- **R6. Brief remarks at pause — without a terminal too.** `pending._check_review` no longer refuses remarks to `brief`; `accepts` of brief pause question — same as other stages. In `flow._review` the "brief is only edited in terminal" branch is removed: remark goes `_brief_by_owner` → `append_correction` (already idempotent) → `_interview`, which without a terminal posts `interview-personal`; `mark_applied` — only after confirmed brief (previous order). No separate `brief-remarks`/`--revise` from spec §5.6 p.1 — same mechanism (owner decision).
- **R7. `dfl interview --json` for personal run**: `{"track":"personal","subject","questions","max_questions","checks_in_row","draft": <brief object or null>,"uncovered": [ids of functions without criterion in draft]}`. Text `dfl interview` for personal — same information as strings.
- **R8. No paid `dfl` calls on this path**: interview agent without a terminal is not called (tests — fake agent that fails on call).

## Global Constraints

- Terminal behavior does not change: `tests/test_lite_personal_interviewer.py`, `tests/test_lite_personal_flow.py`, `tests/test_lite_dfl_personal.py`, `tests/test_lite_english_personal.py` pass **without changes**. Exception — asserts that lock in terminal refusal to brief remarks (`tests/test_lite_pending.py:144,150-157`, `tests/test_lite_personal_review_remote.py:169-172`): they change under R6, and only them.
- Personal path is bilingual: every new string the human or skill sees — a constant in Russian, output via `i18n.t`, with translation in `lite/i18n_en.py`; language — run language (`PERSONAL_COMMANDS` gets `note` and `brief`).
- Waiting for a human — code 0; refusal — `DflError` (code 2) with reason; brief with problems — code 1 (not a refusal: skill fixes and submits again).
- Writing to log, draft and `pending.json` — under the run's `run_lock`, like `dfl reply`.
- Human doesn't see JSON; summary "Correct?" is built only by `dfl` (`render_brief`).
- `ruff check`, `ruff format --check` (`uv run --frozen --group selfcheck`), full `pytest` are green.

## Review Focus

- Skill submitted brief, human answered "yes", but between `dfl brief` and `dfl run` skill submitted **another** brief: `brief-confirm` id changed, "yes" answer to previous summary is not applied to the new brief (answer lost — `pending.post` with new id clears `replies.json`). → Task 1.
- `dfl note` after question became `brief-confirm` (skill continued conversation without waiting for "Correct?") — refusal `STALE`, log untouched. → Task 3.
- Human answered "2" on "Correct?" without text — `dfl reply` refuses with request to write correction; "fix: not once a week" → reply "fix: not once a week" (without double prefix). → Task 1.
- Terminal `dfl run` with hanging `brief-confirm`: draft and question cleared, terminal interviewer continues from log (last reply — `summary`), summary not asked twice without new agent move. → Task 2.
- Brief pause without terminal, remark via `dfl reply`, then brief submitted and confirmed — brief pause shows again (remark marked applied once), not jumping straight to design. → Task 2.

---

### Task 1: protocol and remote interview core

**Files:**
- Modify: `lite/pending.py` (kinds, answer validation)
- Modify: `lite/personal/interviewer.py` (extract `settle`)
- Create: `lite/personal/remote_interview.py`
- Modify: `lite/i18n_en.py`
- Test: `tests/test_lite_personal_remote_interview.py`, `tests/test_lite_pending.py` (R6 asserts only)

**Interfaces:**
- Produces (`lite/pending.py`): `INTERVIEW_PERSONAL = "interview-personal"`, `BRIEF_CONFIRM = "brief-confirm"`; `check()` for `INTERVIEW_PERSONAL` — always `i18n.t(PERSONAL_REPLY_REFUSAL)`, `PERSONAL_REPLY_REFUSAL = "answer to this question — dfl note and dfl brief (brief is collected by skill)"`; for `BRIEF_CONFIRM` — empty or bare "2" → `i18n.t(CONFIRM_FIX_REFUSAL)`, `CONFIRM_FIX_REFUSAL = "answer: «yes» or correction in words"`; otherwise `None`. `_check_review` for `brief` accepts remarks (R6).
- Produces (`lite/personal/interviewer.py`): `settle(brief: Brief, entries: list[Entry], *, force: bool = False, lang: str = "ru") -> tuple[Brief | None, list[str]]` — forced (`force` or limits) → (brief with transfer to "To clarify", []); no problems → (brief, []); otherwise → (None, problems). `_settle_brief` rewritten through it, same behavior.
- Produces (`lite/personal/remote_interview.py`):
  - `DRAFT = "brief-draft.json"`; `NEED_BRIEF = "brief needed for «{subject}»: conversation is by skill — dfl note, then dfl brief"`; `CAP_REFUSAL`, `NOTHING_TO_BUILD_REMOTE`, `BRIEF_PROBLEMS = "brief not accepted — fix and resubmit:"` (texts for the first two — builder's choice, in Russian, with translation).
  - `step(run_dir: Path, subject: str, *, lang: str = "ru") -> Brief | None` — step without terminal: confirmed brief or `None` (question posted; caller prints wait line via `pending.wait_text`).
  - `note(run_dir: Path, qid: str, role: str, text: str, options: tuple[str, ...] = (), *, lang: str = "ru") -> None` — `pending.PendingError` on wrong/no question, `ValueError` on R2 violation.
  - `submit(run_dir: Path, qid: str, data: object, *, subject: str, accept_uncovered: bool = False, lang: str = "ru") -> Submitted` — `Submitted(ok: bool, problems: list[str], summary: str)`; `pending.PendingError` / `FormError` — like `note`.
  - `reset(run_dir: Path) -> None` — clear question, answers and draft (R5).
  - `status(run_dir: Path, subject: str) -> dict` — R7 data.

- [ ] **Step 1: Write the failing tests** (`tests/test_lite_personal_remote_interview.py`, fixture — `tmp_path` as run directory, brief — dict in `brief_from_json` form with one goal `G-01` and function `F-01` with criterion)

```python
def test_step_posts_need_brief(tmp_path):
    assert ri.step(tmp_path, "notes") is None
    rec = pending.load(tmp_path)
    assert rec["kind"] == pending.INTERVIEW_PERSONAL and "notes" in rec["text"]
    assert rec["data"]["transcript"] == str(tmp_path / "interview.jsonl")
    assert rec["data"]["max_questions"] == interviewer.MAX_QUESTIONS

def test_note_appends_and_caps(tmp_path): ...
    # agent+options → kind ask; human → plain; 21st ask → ValueError(CAP_REFUSAL), log untouched

def test_note_stale_refused(tmp_path): ...  # wrong id → PendingError(STALE)

def test_submit_problems_logged_code(tmp_path): ...
    # function without criterion → ok False, problems non-empty; log has agent/brief and check

def test_submit_forced_after_three_checks(tmp_path): ...  # 3 checks in a row → ok True, "To clarify"

def test_submit_accept_uncovered(tmp_path): ...

def test_submit_ok_posts_confirm_with_summary(tmp_path):
    # ok True; pending kind BRIEF_CONFIRM; text starts with render_brief(...) and
    # ends with interviewer.CONFIRM; DRAFT written; log has agent/summary

def test_confirm_yes_returns_brief(tmp_path): ...  # reply "yes" → step → Brief, DRAFT deleted, no pending

def test_confirm_fix_appends_correction(tmp_path):
    # reply "fix: once a month" → step → None; last reply
    # {"role":"human","text":"fix: once a month"}; kind again INTERVIEW_PERSONAL

def test_resubmit_drops_old_yes(tmp_path): ...  # Review Focus 1

def test_reply_bare_two_refused(tmp_path): ...  # pending.record(..., "2") → PendingError(CONFIRM_FIX_REFUSAL)

def test_no_agent_called(tmp_path): ...  # module does not import/call agent: monkeypatch interviewer._next_turn to failing
```

And in `tests/test_lite_pending.py` — R6 asserts: `pending.check(pending.REVIEW, "remove it", brief) is None`, empty answer on brief pause — `REVIEW_EMPTY_REFUSAL`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --frozen pytest -q tests/test_lite_personal_remote_interview.py tests/test_lite_pending.py`
Expected: FAIL (`ModuleNotFoundError: lite.personal.remote_interview`).

- [ ] **Step 3: Implement** — `settle` in `interviewer.py` (terminal tests without changes — verification), kinds and validations in `pending.py`, module `remote_interview.py`. Log — via `interviewer._Log` (not a second implementation). Draft — `asdict(brief)` JSON; read by `brief_from_json`. Correction — `interviewer._correction`-logic without reading (prefix stripped by same `_FIX_PREFIX`).

- [ ] **Step 4: Run tests**

Run: `uv run --frozen pytest -q tests/test_lite_personal_remote_interview.py tests/test_lite_pending.py tests/test_lite_personal_interviewer.py`
Expected: PASS; `test_lite_personal_interviewer.py` — without changes.

- [ ] **Step 5: Commit** — `dfl: remote personal path interview — core (interview-personal, brief-confirm) (#766 slice 4)`

---

### Task 2: interview step and brief pause without a terminal

**Files:**
- Modify: `lite/personal/flow.py` (`_interview`, `_review`)
- Modify: pause question module (`rp.question` — `accepts` for `brief`)
- Test: `tests/test_lite_personal_review_remote.py` (R6 asserts only + new tests), `tests/test_lite_personal_flow_remote.py` (new)

**Interfaces:**
- Consumes: `remote_interview.step`, `remote_interview.reset` (Task 1); `pending.wait_text`.
- Produces: `flow._interview(ctx, rd)` — without terminal: `step(...)` → `None` — `_stop_wait(ctx, pending.wait_text(rd))`, `False`; brief — `_write_brief`, `True`. In terminal — `reset(rd)`, then previous `interview(...)`.

- [ ] **Step 1: Write the failing tests** (`advance(..., tty=lambda: False)` on fakes from `tests/test_lite_personal_flow.py`; agent — failing fake)

```python
def test_no_tty_interview_posts_need_brief(...):
    # advance → 0; run.step == "interview"; pending kind INTERVIEW_PERSONAL;
    # stop_reason starts with "waiting for answer"

def test_no_tty_confirmed_brief_moves_to_design(...):
    # note/submit/record "yes" between two advance → 00-brief.md and brief.json
    # written as in terminal, APPROVALS — one approval line, step advanced

def test_tty_resets_remote_state(...):  # Review Focus 4
    # hanging brief-confirm + DRAFT; advance(tty=True) with terminal fake
    # interview → pending.json and DRAFT cleared before interview call

def test_no_tty_brief_remarks_reinterview(...):  # Review Focus 5
    # review_pause=("brief",); brief confirmed; pause → reply "add export"
    # → advance: log has "fix: add export", pending INTERVIEW_PERSONAL;
    # brief submitted and confirmed → advance: brief pause again (REVIEW), remark
    # marked applied once (rp.pending empty)
```

In `tests/test_lite_personal_review_remote.py:169-172` — R6 asserts: `accepts` of brief pause question — same as design; `dfl reply` with brief remark is recorded.

- [ ] **Step 2: Run to verify fail** — `uv run --frozen pytest -q tests/test_lite_personal_flow_remote.py tests/test_lite_personal_review_remote.py` → FAIL.

- [ ] **Step 3: Implement** — `_interview` per Interfaces; in `_review` remove branch `batch and stage == "brief" and not ctx.tty()`; `accepts` of brief pause — shared.

- [ ] **Step 4: Run** — `uv run --frozen pytest -q tests/test_lite_personal_*.py tests/test_lite_dfl_personal.py tests/test_lite_english_personal.py` → PASS, terminal tests — without changes.

- [ ] **Step 5: Commit** — `dfl: interview step and brief pause for personal path without terminal (#766 slice 4)`

---

### Task 3: `dfl note`, `dfl brief`, `dfl interview` commands for personal

**Files:**
- Modify: `lite/dfl.py` (parser, `_dispatch`, `PERSONAL_COMMANDS`, `interview`)
- Modify: `lite/i18n_en.py`
- Test: `tests/test_lite_dfl_personal_remote.py` (new; environment — like `tests/test_lite_dfl_pending.py`)

**Interfaces:**
- Consumes: `remote_interview.note/submit/status` (Task 1); `_pending_dir`, `run_lock`, `DflError`.
- Produces: `note_cmd(cwd, subject, qid, role, text, options) -> int` (0), `brief_cmd(cwd, subject, qid, path, *, accept_uncovered) -> int` (0 accepted / 1 problems / 2 refusal), `interview` for active personal run — R7. Subcommands: `note` (`--id` required, `--role {agent,human}` required, `--text` required, `--option` repeatable, `--subject`), `brief` (`--id`, `--file` required, `--accept-uncovered`, `--subject`). Only for active personal run; otherwise refusal `NO_PERSONAL_RUN = "no personal run waiting for brief — dfl status"`.

- [ ] **Step 1: Write the failing tests**

```python
def test_note_and_brief_cli_round_trip(env, ...):
    # run (no tty) → pending --json: kind interview-personal, data.prompt exists
    # note agent "What should happen?" --option a --option b → 0
    # note human "task list" → 0
    # brief --file bad (no functions) → 1, output "brief not accepted"
    # brief --file good → 0, output — summary; pending kind brief-confirm
    # reply "yes" → 0; run → brief written, step past interview

def test_note_after_confirm_posted_is_stale(env, ...): ...  # Review Focus 2, log untouched
def test_brief_bad_json_refused(env, ...): ...  # code 2, reason in stderr
def test_interview_json_personal(env, ...): ...  # R7 fields; draft after brief
def test_note_brief_in_english_run(env, ...): ...  # run --lang en: strings in English
def test_note_without_personal_run_refused(env, ...): ...
```

- [ ] **Step 2: Run to verify fail** — `uv run --frozen pytest -q tests/test_lite_dfl_personal_remote.py` → FAIL.

- [ ] **Step 3: Implement** — write under `run_lock.run_lock(run_dir.name)` (`LockBusy` → `_lock_busy`); `PendingError`/`ValueError`/`FormError` → `DflError`; brief file — `json.loads` (error — `DflError`); `help` for `reply` — append `brief-confirm`.

- [ ] **Step 4: Run** — `uv run --frozen pytest -q tests/test_lite_dfl*.py tests/test_lite_personal_*.py tests/test_lite_english_personal.py` → PASS.

- [ ] **Step 5: Commit** — `dfl: note and brief commands, interview --json for personal run (#766 slice 4)`

---

### Task 4: end-to-end test without a terminal and documentation

**Files:**
- Test: `tests/test_lite_dfl_personal_remote.py` (end-to-end)
- Modify: `README.md` (`dfl` section without a terminal), `docs/darkfactory-for-colleagues.md` (quick reference: personal path without a terminal)

- [ ] **Step 1: Write the failing test** — `test_personal_path_to_design_without_terminal`: new personal run without a terminal, only via `run/pending/note/brief/reply`, with a `brief` pause and one remark via `reply`; reached `design` step; interview agent — failing fake (zero paid interview calls); brief in bundle equals `render_brief` of confirmed brief.
- [ ] **Step 2: Run to verify fail/pass** — test must pass on Tasks 1–3 code; failure — defect there, fix code not test.
- [ ] **Step 3: Docs** — README and quick reference: skill cycle `run → pending → note… → brief → reply «yes» → run`; that `dfl` itself builds "Correct?" summary; `--accept-uncovered`; brief remarks without a terminal.
- [ ] **Step 4: Run** — `uv run --frozen pytest -q tests/test_lite_*.py` and `uv run --frozen --group selfcheck ruff check . && uv run --frozen --group selfcheck ruff format --check .` → PASS.
- [ ] **Step 5: Commit** — `dfl: personal path without terminal — end-to-end test and quick reference (#766 slice 4)`
