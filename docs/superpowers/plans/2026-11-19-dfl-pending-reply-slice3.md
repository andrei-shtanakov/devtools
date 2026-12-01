# dfl: question out / answer in — slice 3 (enterprise interview without terminal) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Without a terminal, the enterprise interview is conducted externally (by the skill): `dfl run` posts a waiting interview question (`interview-question`, `interview-topup`, `interview-repair`) with topic coverage and a layout prompt, the skill returns the structured answer via `dfl answer --items`, skip and feasibility verdict — `dfl reply`; interview state — `dfl interview --json`.

**Architecture:** New module `lite/interview_remote.py` computes the next interview question from discovery state (`discovery status` + `SessionView`) and pass marks (`interview-pass.json` in the run directory) and applies answers. Answer layout is done by the session's Claude using the same prompt that goes to the nested agent today (`structure.build_prompt`); form check, id assignment, merge with the holder's answer and YAML are done by `dfl` using the same code (`structure`, `gate_repair.appended`). The slice 1 protocol (`lite/pending.py`) gets three kinds and question recording with additional data.

**Tech Stack:** Python 3.12, stdlib, pyyaml, pytest; `uv run --frozen --group governance pytest`.

**Spec:** `docs/superpowers/specs/2026-11-17-dfl-skill-desktop-design.md` (§5.1, §5.2 "Enterprise", §5.6 p.4, §6 p.3, §7). Slices 1–2 — `docs/superpowers/plans/2026-11-17-dfl-pending-reply-slice1.md`, `docs/superpowers/plans/2026-11-18-dfl-pending-reply-slice2.md` (merged).

## Builder decisions (§8 of spec left these to the builder)

- **R1. Layout is provided by the skill in agent form, not YAML.** `dfl answer --items f.json --id <id>`: file — `{"text": "<human words>", "items": [...]}` in the agent response schema `structure.build_prompt` (prefix/ref/id/traces/priority/…). `dfl` checks `form_errors` and `criterion_errors` (violation — refuse with error text, code 2; criterion — builder hypothesis, skill always has one), merges updates (`_merged`), assigns id and assembles YAML (`to_payload`). This way layout rules and ids are not copied into the skill (§5.2 "without a second copy of rules"). The old `dfl answer --file answer.yaml` remains.
- **R2. Prompt — same source.** Question record carries `prompt` = `structure.build_prompt(question, HUMAN_PLACEHOLDER, view)`, `HUMAN_PLACEHOLDER = "<<human answer>>"`.
- **R3. Skip and verdict — `dfl reply`.** For all three kinds a skip word is accepted (`interview_chat.SKIP_WORDS`); for GC-05 verdict (`interview-repair` with key `verdict:FR-NN`) — any non-empty text ("yes" and agreement per `gate_repair._agrees` — `resolved`, otherwise `open` with words). Record `X` is built by `dfl`, as in `gate_repair._fill_verdicts`.
- **R4. One pass per call, as in terminal.** Skip/fix marks for topup and repair items — in `interview-pass.json` in the run directory; when no items remain, `dfl run` clears the marks and runs the step again; stopped incomplete again — same stop output, next `dfl run` starts a new pass.
- **R5. Interview question in `waiting_interview` status is posted silently**: `dfl run` output unchanged (old `_say_question`/`ANSWER_HINT`), skill reads `dfl pending --json` after each `dfl run`. Topup and repair (today without terminal — stop only) print `pending.wait_line`.
- **R6. Terminal wins.** Interview conversation in terminal (`dfl._converse`) and any successful `dfl answer --file` remove `pending.json` and `interview-pass.json` (`pending.discard`, `interview_remote.clear_marks`).

## Global Constraints

- Terminal behavior unchanged: existing tests (`tests/test_lite_dfl.py`, `tests/test_lite_interview_chat.py`, `tests/test_lite_gate_repair.py`, `tests/test_lite_structure.py`, `tests/test_lite_interview_state.py`, `tests/test_lite_pending.py`, `tests/test_lite_dfl_owner_review.py`, `tests/test_lite_dfl_pending.py`) pass **without modification**. If a test fails — change code, not test.
- Enterprise path always in Russian (`dfl._enterprise_language`); new strings — Russian constants, not added to `i18n_en` catalog.
- Waiting for human — code 0; refusal — `DflError` (code 2) with reason.
- No paid `dfl` calls on new path: layout done by skill; `structure`/`gate_repair` agent not called without terminal (test — fake agent that fails on call).
- Human does not see JSON, YAML, or item ids in the question text (`Question.text`); ids — only in the record data for skill.
- `ruff check`, `ruff format --check`, full `pytest` green.

## Review Focus

- `dfl answer --items` with `--id` of an old question (skill answered stale) — refuse `pending.STALE`, discovery not called. → Task 4.
- Item with `id` not in session, or traces to non-existent id — refuse with `form_errors` text, nothing sent. → Task 4.
- Topup: human skipped a topic, next `dfl run` does not ask it again in the same pass, but a new pass (after a step) — asks. → Task 3.
- Human answered in terminal (`dfl answer` via conversation) while `interview-question` was pending — record removed, `dfl pending` — "no questions" or new question. → Task 3.
- GC-05 verdict with two `dfl reply` for two FRs — two `X` records with different numbers, both in the feasibility holder's answer. → Task 2.

---

### Task 1: `lite/pending.py` — interview kinds, record with data, answer check

**Files:**
- Modify: `lite/pending.py`
- Test: `tests/test_lite_pending_interview.py` (new)

**Interfaces:**
- Produces:
  - `INTERVIEW_QUESTION = "interview-question"`, `INTERVIEW_TOPUP = "interview-topup"`, `INTERVIEW_REPAIR = "interview-repair"`, `INTERVIEW_KINDS = frozenset({...three...})`.
  - `def post(run_dir: Path, q: Question, data: Mapping | None = None) -> None` — record question (what `asker` does today after a failed `take`, including resetting `replies.json` on question change) plus field `"data": dict(data)` if `data`; `asker` rewritten via `post` without behavior change.
  - `check(kind, text, rec)` for interview kinds: skip word (`lite.interview_chat.SKIP_WORDS`, case-insensitive) — accepted; `INTERVIEW_REPAIR` with `rec["key"]` on `verdict:` — any non-empty text; otherwise `INTERVIEW_REFUSAL = "substantive answer: dfl answer --items <file> --id {qid}; here — only 'skip'"` (formatted with `qid=rec["id"]`). Import `interview_chat` — inside function if otherwise import cycle.
- Consumes: slice 1 (`Question`, `take`, `asker`, `record`, `check`).

- [ ] **Step 1: Failing tests** — `test_post_writes_data_and_keeps_asker_behaviour` (record contains `id`, `kind`, `data`; `asker` behaves as before: repeated same question does not reset `replies.json`, different question — resets); `test_interview_reply_accepts_skip_only` (`"skip"`, `"Skip"` → `None`; `"FR-01 …"` → `INTERVIEW_REFUSAL` with id); `test_verdict_reply_accepts_text` (`key="verdict:FR-03"`, `"yes"` and `"need cache"` → `None`, `"  "` → refusal).
- [ ] **Step 2:** `uv run --frozen --group governance pytest tests/test_lite_pending_interview.py -q` — FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** New file and `tests/test_lite_pending.py` — PASS.
- [ ] **Step 5:** Commit `dfl: interview question kinds in pending (#766 slice 3)`.

### Task 2: `lite/interview_remote.py` — next question, coverage, marks, applying reply

**Files:**
- Create: `lite/interview_remote.py`
- Modify: `lite/gate_repair.py` (extract verdict record building into `verdict_entry`; `_fill_verdicts` calls it — behavior byte-identical)
- Test: `tests/test_lite_interview_remote.py`

**Interfaces:**
- Consumes: Task 1; `SessionView`, `interview_chat.current_question`, `gate_repair` (`NO_CRITERION_RE`, `NO_SYSTEM_RE`, `NO_VERDICT_RE`, `_ids`, `_feasibility_holder`, `must_bodies`, `appended`, `_agrees`), `structure.build_prompt`, `structure.TOPIC_LABELS`, `interview_view._finding_text`.
- Produces:
  - `PASS_FILE = "interview-pass.json"`; `def load_marks(run_dir: Path) -> dict[str, list[str]]` (`{"skipped": [...], "done": [...]}`, no file — empty), `def mark(run_dir: Path, key: str, how: str) -> None` (`how` ∈ `"skipped"`, `"done"`), `def clear_marks(run_dir: Path) -> None`.
  - `def coverage(view: SessionView) -> list[dict]` — by frame topics in required order, then optional: `{"key", "label", "required": bool, "covered": bool, "entries": [{"id", "body", "fields"}]}`.
  - `def findings(view: SessionView) -> list[dict]` — `{"raw": str, "text": <_finding_text>}`.
  - `def next_question(reply: DiscoveryReply, view: SessionView, marks: dict, *, incomplete: bool, upstream: str) -> tuple[Question, dict] | None` — order: (1) code 20 → `INTERVIEW_QUESTION`, `key` = question_id, `text` = `"Question {n} ({label}): {text}"` (like `interview_chat._answer_question`); (2) `incomplete` and topic from `view.uncovered_required()` with prefix and holder (`interview_chat._holder_question`), not in `skipped` → `INTERVIEW_TOPUP`, `key` = `topic:{key}`, text `"Missing: {label} — {TOP_UP_HINT}"`; (3) findings `reply.envelope["findings"]` in gate_repair order: GC-08 → `criterion:{eid}` (text: `CRITERIA_INTRO` + `: «{body}»`), GC-13 → one question `traces:{ids comma-separated}` (`TRACES_INTRO`), GC-05 → one each `verdict:{FR}` (`"{FR} «{label}» — {VERDICT_HINT}"`, label from `must_bodies(upstream)`); keys from `skipped`/`done` skipped. `data`: `{"topic", "label", "holder": qid|None, "entries": [records `entry_record` of fixed items], "coverage", "findings", "prompt": build_prompt(...)|None (for verdict — None), "answer": command string}`. No items — `None`.
  - `def apply_reply(rec: Mapping, text: str, view: SessionView, *, send: Send, resend: Send) -> str | None` — skip: question — `send(qid, to_payload(text, [], view))`, topup/repair — `mark skipped` done by caller; verdict — `resend(holder, appended(held, payload with verdict_entry))`. Returns discovery refusal reason or `None`.
  - `gate_repair.verdict_entry(fr: str, text: str, number: int) -> dict` (`id X-NN`, `body`, `target`, `status`).

- [ ] **Step 1: Failing tests** on fake `SessionView`/`DiscoveryReply` (like `tests/test_lite_gate_repair.py`, `tests/test_lite_interview_chat.py`): `test_question_from_code_20` (kind, key, text, `data.prompt` contains `<<human answer>>` and field rules); `test_topup_after_incomplete_skips_marked`; `test_repair_order_criterion_traces_verdict`; `test_verdict_reply_builds_x_entry_to_feasibility_holder`; `test_two_verdicts_get_distinct_numbers` (Review Focus); `test_none_when_all_marked`; `test_marks_roundtrip_and_clear`; `test_coverage_lists_required_then_optional`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Implement; `gate_repair` — only extract `verdict_entry`.
- [ ] **Step 4:** New tests and `tests/test_lite_gate_repair.py` without modifications — PASS.
- [ ] **Step 5:** Commit `dfl: interview questions without terminal — computation and application (#766 slice 3)`.

### Task 3: `dfl run` without terminal — posting interview question, pass, terminal wins

**Files:**
- Modify: `lite/dfl.py` (`run`, new `_remote_interview`, `_converse`, `answer`)
- Test: `tests/test_lite_dfl_interview_remote.py`

**Interfaces:**
- Consumes: Tasks 1–2; `_waiting_run`, `_stopped_incomplete`, `_sender`, `_discovery_status`, `load_session`, `_upstream_text`.
- Produces: `def _remote_interview(target: user_targets.UserTarget, subject: str | None, role: str, code: int) -> int` — called in `run` after a step in the branch without conversation (not `chatting`); algorithm:
  1. Run (`_waiting_run(..., incomplete=True)`); none — return `code`.
  2. Loop: `next_question(...)`; has answer `pending.take(rd, q)` → `apply_reply` (+ `mark` for topup/repair; discovery refusal — `DflError` with reason) and repeat; no answer → `pending.post(rd, q, data)`; for topup/repair `say(pending.wait_line(q))`; return 0.
  3. No questions: answer applied and run `waiting_interview` (interview finished) or pass exhausted at `stopped_interview` → `clear_marks`, `_step` once, return its code (incomplete again — same output).
  - `_converse` at start: `pending.discard(rd)`, `clear_marks(rd)`; `answer(... file ...)` after accepted by discovery — same.
- [ ] **Step 1: Failing tests** (fake `_discovery_status`/`_discovery_answer`/`load_session`, like `tests/test_lite_dfl.py`): `test_waiting_question_posted_silently` (stdout byte-identical without patch: same output as in existing question test; `pending.json` of kind `interview-question`); `test_topup_wait_line_and_skip_via_reply` (incomplete stop → wait_line; `dfl reply --id … --text skip`; `dfl run` → next topic, skipped not asked); `test_pass_exhausted_steps_once_and_new_pass_asks_again` (Review Focus); `test_terminal_chat_discards_pending` (Review Focus); `test_no_agent_called` (fake agent fails on call).
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** New tests and `tests/test_lite_dfl*.py` without modifications — PASS.
- [ ] **Step 5:** Commit `dfl: interview without terminal via pending (#766 slice 3)`.

### Task 4: `dfl answer --items f.json --id <id>`

**Files:**
- Modify: `lite/dfl.py` (parser `answer`, function `answer_items`), `lite/structure.py` (if needed — public `payload_from_items(text, raw: str, view) -> str` on top of `parse_items`/`form_errors`/`criterion_errors`/`_merged`/`to_payload`, raises `FormError` with error text)
- Test: `tests/test_lite_dfl_answer_items.py`

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces: `dfl answer --items <file> --id <question id>` (both required together; `--items` incompatible with `--file`/`--question`/`--supersede` — refuse). Under run_lock: recorded question (`pending.load`) absent or its `id` ≠ `--id` → `pending.STALE`/`pending.NO_PENDING`; kind not interview — refuse. File not JSON or no `text` — refuse with form hint. `payload_from_items` → `FormError` — refuse `"layout not accepted: {errors}"`. Kind `interview-question` → `send(qid, payload)`; topup → `resend(holder, appended(held, payload))`; repair `criterion:`/`traces:` — items must be updates to fixed ids (otherwise refuse), group by holder, `resend` each (`appended`), then `mark done`. Discovery refusal — `"discovery did not accept answer ({reason})"`. Success — `pending.clear(rd)` and `run(cwd, subject, role, chat=False)` (like `--file` branch).
- [ ] **Step 1: Failing tests:** `test_items_answer_question` (YAML sent with assigned `FR-NN`, `traces` with ref replaced by id); `test_items_stale_id_refused` (Review Focus, discovery not called); `test_items_bad_form_refused` (unknown id → `form_errors` text); `test_items_topup_appends_to_holder` (previous holder records preserved); `test_items_repair_criterion_updates_entry_and_marks_done`; `test_items_without_id_refused`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Implement; `--help` with new flags.
- [ ] **Step 4:** PASS + `tests/test_lite_dfl.py`, `tests/test_lite_structure.py` without modifications.
- [ ] **Step 5:** Commit `dfl: answer --items — skill layout validated by dfl (#766 slice 3)`.

### Task 5: `dfl interview --json`, end-to-end test, README

**Files:**
- Modify: `lite/dfl.py` (`interview(..., as_json)` and parser), `README.md` (section on `dfl pending`/`reply`: interview without terminal — 6–10 lines)
- Test: `tests/test_lite_dfl_interview_remote.py` (extend)

**Interfaces:**
- Produces: `dfl interview --json` → `{"run_id", "subject", "question": {"id", "topic", "label", "text"} | null, "coverage": coverage(view), "findings": findings(view), "readiness": view.readiness, "unavailable": str|null}`; without `--json` output unchanged.
- [ ] **Step 1: Failing tests:** `test_interview_json_shape`; `test_enterprise_interview_end_to_end_without_terminal` — on fake discovery: new run without terminal → question 1 → `answer --items` → question 2 → `reply skip` → end with incomplete topic → topup `answer --items` → GC-08 finding → `answer --items` with criterion → GC-05 finding → `reply yes` → next step; fake agent never called; all transitions only via `run/pending/reply/answer`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS, full `pytest`, `ruff`.
- [ ] **Step 5:** Commit `dfl: interview --json and end-to-end interview path without terminal (#766 slice 3)`.
