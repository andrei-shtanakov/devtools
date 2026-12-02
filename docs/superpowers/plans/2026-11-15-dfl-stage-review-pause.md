# dfl: pause to review artifact after stage — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Optional pause after a stage (personal and enterprise paths): link to the document, remarks in terminal, agent rewrites, edge-check re-runs, then "continue".

**Architecture:** Shared core `lite/review_pause.py` (stage selection, pause screen, remarks journal, question about removed ids, PR section). Personal path — pause inside `lite/personal/flow.py`. Enterprise — runner stops with status `waiting_owner_review` after PASS edge-check of a wave, remarks loop is run by `lite/dfl.py` (following the `stopped_review` → `_resolve_rounds` pattern). Default — DarkFactory config field (authority-root, separate PR), flag `dfl run --review`.

**Tech Stack:** Python 3.12, uv, pytest, ruff, pyrefly.

**Spec:** `docs/superpowers/specs/2026-11-15-dfl-stage-review-pause-design.md` (approved by owner 15.11).

**Precondition:** implementation starts after merging PR #774 (personal path); plan branch is rebased onto `origin/master` with it.

## Global Constraints

- Without the pause enabled, behavior of both paths is byte-identical to before; existing tests are not modified (except mechanical ones — new field with default).
- Authority-root: `governance/df_config.py` changes only in Task 2, on a separate branch and PR merged by human; other tasks do not touch authority-root.
- Stages: personal — `brief`, `design`, `decomposition`; enterprise — `charter`, `requirements`, `behaviour-spec`, `design`, `acceptance`, `decomposition`.
- "Continue" — only a full line, case-insensitive: `continue`, `yes`, `ok`, `1`.
- Pause — after PASS (or accepted-despite) edge-check, before next step; unlimited rounds.
- Without terminal — stop with hint, not skip; `/stop`, Ctrl-C, EOF on pause — pause (code 0).
- Human-facing strings — in Russian; line length 88; ruff + pyrefly clean.

## Review Focus

1. Ctrl-C after recording remarks, before rewriting → next `dfl run` plays out the round with recorded remarks, without asking them again.
2. Agent deleted item with id on remark → question "delete <id>? 1. yes · 2. no"; "no" → file restored, agent retried with "<id> do not delete".
3. Enterprise "continue" without remarks → resume without resetting `commit/gate-candidate/edge` (no repeated paid check); with remarks → reset and full wave recheck.
4. Run started not via `dfl` (`spec_loop` directly) does not stop at pause (empty list).
5. Stage name foreign to current path in config silently has no effect; in flag — refuse with list of allowed values.

---

### Task 1: Pause core

**Files:**
- Create: `lite/review_pause.py`
- Test: `tests/test_lite_review_pause.py`

**Interfaces:**
- Produces:
  - `PERSONAL_STAGES = ("brief", "design", "decomposition")`, `ENTERPRISE_STAGES = ("charter", "requirements", "behaviour-spec", "design", "acceptance", "decomposition")`, `DONE_WORDS = frozenset({"continue", "yes", "ok", "1"})`, `REMARKS = "review-remarks.jsonl"`.
  - `class ReviewError(Exception)`.
  - `def parse_flag(value: str, stages: tuple[str, ...]) -> tuple[str, ...]` — `"all"` → all `stages`, `"none"`/`""` → `()`, otherwise comma-separated list; unknown name → `ReviewError` with allowed values list.
  - `def from_config(names: tuple[str, ...], stages: tuple[str, ...]) -> tuple[str, ...]` — intersection with `stages` (foreign names silently dropped).
  - `@dataclass(frozen=True) class Remark: stage: str; text: str; applied: bool`
  - `def pending(run_dir: Path, stage: str) -> list[Remark]`, `def record(run_dir: Path, stage: str, text: str) -> None` (applied=False), `def mark_applied(run_dir: Path, stage: str) -> None`, `def all_remarks(run_dir: Path) -> list[Remark]` — journal as JSON lines.
  - `def ask(stage_label: str, paths: list[Path], *, read: Read) -> str | None` — prints screen per spec §4.2 (line "stage «…» is ready and passed check — please review:", `file://<abs>` links one per line, hint), reads `read_answer(read, quick=lambda s: s.strip().casefold() in DONE_WORDS)`; returns `""` for "continue", remark text, `None` for `/stop`/EOF.
  - `def confirm_removals(ids: list[str], *, read: Read) -> set[str]` — for each id question "delete <id>? 1. yes · 2. no"; returns allowed ones; `None` from read → empty set.
  - `def pr_section(run_dir: Path) -> str` — `## Owner Remarks` with list "stage: text" (applied), empty — `""`.

- [ ] **Step 1: tests**: `test_parse_flag_all_none_list`, `test_parse_flag_unknown_lists_allowed`, `test_from_config_drops_foreign`, `test_journal_pending_then_applied`, `test_ask_done_word_single_line` (parametrize over `DONE_WORDS` and " Continue "), `test_ask_yes_but_is_remark` ("yes, but add X" + empty line → text), `test_ask_prints_file_links` (output contains `file:///…/20-design.md`), `test_ask_stop_returns_none`, `test_confirm_removals_yes_no`, `test_pr_section_lists_applied`.
- [ ] **Step 2:** `uv run pytest tests/test_lite_review_pause.py -q` → FAIL (module absent).
- [ ] **Step 3:** implementation (links printed via `auto_tasks.notice` to be visible under output capture; input — `lite.interview_chat.read_answer`).
- [ ] **Step 4:** PASS. **Step 5:** commit `feat(review): pause core for stage review (#768)`.

### Task 2: Config field `review.pause_after` (authority-root, separate PR)

**Files:**
- Modify: `governance/df_config.py` (`_TOP`, `_TABLES`, `DfConfig`, `parse`, string list validator, `_GETTERS`)
- Test: `tests/test_df_config.py` (or existing df_config test file)

**Interfaces:**
- Produces: `DfConfig.review_pause_after: tuple[str, ...] = ()`; table `[review]` optional (like `app`); `pause_after` — string list, otherwise `ConfigError`. Name unknown to both paths — reject at load (spec §7.5; `REVIEW_STAGES`, added in #786); foreign to path — filtered by `review_pause.from_config`.

- [ ] **Step 1: tests**: `test_review_table_optional`, `test_review_pause_after_parsed`, `test_review_pause_after_not_list_rejected`, `test_review_unknown_key_rejected`.
- [ ] **Step 2–4:** FAIL → implementation → PASS (+ existing df_config tests green).
- [ ] **Step 5:** commit on SEPARATE branch `feat/df-config-review-pause` from `origin/master`, `feat(df_config): [review] pause_after (#768)`; PR marked "authority-root — merged by human". Other tasks do not wait: they read field via `getattr(cfg, "review_pause_after", ())`.

### Task 3: Flag `--review` and run stage selection

**Files:**
- Modify: `lite/dfl.py` (parser `run`, `run(..., review=None)`, propagation to personal and enterprise path), `lite/personal/state.py` (`PersonalRun.review_pause: tuple[str, ...] = ()` — saved as list), `governance/run_state.py` (`RunState.review_pause: list[str] = field(default_factory=list)`, `new_run(..., review_pause=())`), `governance/spec_loop.py` (argument `--review-pause a,b` → `new_run`)
- Test: `tests/test_lite_dfl_review.py`, addition to `tests/test_governance_run_state.py`

**Interfaces:**
- Consumes: `parse_flag`, `from_config`, `PERSONAL_STAGES`, `ENTERPRISE_STAGES` (Task 1).
- Produces: `def resolve_review(flag: str | None, stages: tuple[str, ...]) -> tuple[str, ...]` in `lite/dfl.py` — flag overrides config (`df_config.load()` + `getattr(..., "review_pause_after", ())`); selection is fixed at run creation and does not change later (on resume a flag diverging from recorded — refuse with hint, like `--track`).

- [ ] **Step 1: tests**: `test_flag_overrides_config`, `test_config_default_used`, `test_flag_unknown_stage_refused`, `test_personal_run_stores_review`, `test_enterprise_argv_carries_review_pause` (spec_loop argv contains `--review-pause design`), `test_run_state_review_pause_default_empty` (old ledger without field is read), `test_resume_with_different_review_refused`, **RF-4** `test_spec_loop_direct_run_has_no_pause` (new run without `--review-pause` → `review_pause == []`).
- [ ] **Step 2–4:** FAIL → implementation → PASS (+ `tests/test_lite_dfl*.py`, `tests/test_governance_spec_loop.py`, `tests/test_governance_run_state.py`).
- [ ] **Step 5:** commit `feat(dfl): --review — stage selection with pause (#768)`.

### Task 4: Pause on personal path

**Files:**
- Modify: `lite/personal/flow.py` (`_step_interview` before transition to `design`, `_step_design`, `_step_decomposition` before step change; `_pr_body` — section from `pr_section`)
- Test: `tests/test_lite_personal_review.py`

**Interfaces:**
- Consumes: Task 1 (`ask`, `record`, `pending`, `mark_applied`, `confirm_removals`, `pr_section`); `revise_node` (`lite/personal/nodes.py`); `node_guard.weakened` (`lite/node_guard.py:39`); `interview` (`lite/personal/interviewer.py`) and remark record `{"role": "human", "text": "revise: …"}` in its journal.
- Produces: `def _review(ctx, stage: str, files: list[str]) -> bool` in `flow.py` — `True` — "continue" (step continues), `False` — stop/pause (`run.stop_reason` recorded for stop; for pause — 0 like interrupted interview).

Logic `_review` for `design`/`decomposition`: first `pending` (RF-1: unapplied remarks applied without asking); otherwise `ask`; "continue" → `True`; text → `record`; `revise_node(..., findings="none", decisions="- owner remark: <text>")`; `weakened(before, after, set(), set())` non-empty → `confirm_removals`; unallowed → file restored, retry `revise_node` with "<id> do not delete" (one retry; weakens again → stop "edit removes <id> — clarify remark"); then `_node` (edge-check + #762) again; `mark_applied`; `ask` again. For `brief`: remark → record "revise: <text>" in interview journal → `interview(...)` (reassembly and "Correct?") → `00-brief.md` overwritten → `mark_applied` → `ask` again. `read` returned `None` → pause (code 0, "continue: dfl run"); `read` unavailable (no terminal) → stop with hint "open <link>; remarks — dfl run in terminal".

- [ ] **Step 1: tests**: `test_no_pause_when_stage_not_selected` (behavior unchanged), `test_done_word_continues`, `test_remark_revises_and_rechecks` (revise called with remark, `check_node` repeated, pause shown again), **RF-2** `test_removal_asked_and_restored_on_no`, **RF-1** `test_pending_remark_applied_on_resume_without_asking`, `test_brief_remark_goes_to_interviewer`, `test_stop_on_pause_is_code_0`, `test_no_tty_stops_with_link_hint`, `test_spec_pr_body_has_owner_remarks`.
- [ ] **Step 2–4:** FAIL → implementation → PASS (+ `tests/test_lite_personal_*.py`).
- [ ] **Step 5:** commit `feat(personal): pause for stage review (#768)`.

### Task 5: Stopping enterprise wave at pause

**Files:**
- Modify: `governance/runner.py` (`_step_edge` after PASS `:4380-4382` and accepted-despite `:4383-4393`; `reset_ops_for` `:773-786`; `_STOPPED_RESET_OPS` `:840-860`; `resume` `:972`), `governance/spec_loop.py` (`WAVE_PAUSES` `:874` — new status does not auto-resume)
- Test: `tests/test_governance_review_pause.py`

**Interfaces:**
- Produces: status `WAITING_OWNER_REVIEW = "waiting_owner_review"`; op `review-pause-w<k>` (key via `wave_key(state, "review-pause")`) with fields `{"status": "completed"|…, "revised": bool}` — written by `dfl` (Task 6), read by runner.
  - `_step_edge`: if current wave nodes intersect `state.review_pause` and `review-pause-w<k>` is not `completed` → `state.status = WAITING_OWNER_REVIEW`, `save`, `return False` (before `_step_candidate`).
  - `resume` from `WAITING_OWNER_REVIEW`: op `completed` and `revised=False` → `running` without reset (RF-3: no repeated check); `revised=True` → reset `commit/gate-candidate/edge` of wave (like `stopped_review`) and pause op unfinished again (pause will show after recheck); op not `completed` → refuse "pause not passed — dfl run".

- [ ] **Step 1: tests**: `test_no_pause_without_review_list` (byte-identical step order), `test_pass_with_pause_stops_before_candidate` (no `propose_from_source` call), `test_override_also_pauses`, **RF-3** `test_resume_done_without_remarks_skips_recheck`, `test_resume_revised_resets_and_pauses_again`, `test_spec_loop_does_not_autoresume_waiting_owner_review`, `test_w4_pause_when_either_node_selected`.
- [ ] **Step 2–4:** FAIL → implementation → PASS (+ `tests/test_governance_runner.py`, `tests/test_governance_spec_loop.py`, `tests/test_governance_waves_e2e.py`).
- [ ] **Step 5:** commit `feat(runner): wave stop at review pause (#768)`.

### Task 6: Enterprise remarks loop in `dfl`

**Files:**
- Modify: `lite/dfl.py` (following `_resolve_rounds` `:525` / `_review_run` `:574` pattern: new loop `_owner_review_rounds`), `governance/approve_node.py` (`_candidate_body` `:1796` — `pr_section` section)
- Test: `tests/test_lite_dfl_owner_review.py`

**Interfaces:**
- Consumes: Task 1; Task 5 (`WAITING_OWNER_REVIEW`, op `review-pause-w<k>`); `RealOps().revise(call, kind, subject, current, findings, decisions)`; `node_guard.weakened`; `_author_steps_for(state)` (`runner.py:669`) — wave nodes and files; file path `Path(state.target_dir) / state.bundle_dir / filename`.
- Produces: `_owner_review_rounds(run, read) -> int` — while status is `WAITING_OWNER_REVIEW`: for each selected wave node `pending`/`ask` → "continue" or remark → `revise` + weakening guard + `confirm_removals` (as in Task 4) → `mark_applied`; then write op `review-pause-w<k>` (`completed`, `revised` = whether there were applied remarks in this round) and `_step` (resume). W4: both files shown in sequence; editing either → `revised=True` (wave rechecked entirely, pause will show both again).

- [ ] **Step 1: tests**: `test_waiting_owner_review_shows_wave_links`, `test_done_marks_op_not_revised_and_resumes`, `test_remark_revises_marks_revised`, **RF-1** `test_pending_applied_on_rerun`, **RF-2** `test_enterprise_removal_confirmed`, `test_stop_is_pause_code_0`, `test_no_tty_stop_hint`, `test_candidate_body_has_owner_remarks`.
- [ ] **Step 2–4:** FAIL → implementation → PASS (+ `tests/test_lite_dfl*.py`, `tests/test_governance_approve_node*.py`).
- [ ] **Step 5:** commit `feat(dfl): owner remarks at enterprise wave pause (#768)`.

### Task 7: Documentation and verification

**Files:**
- Modify: `README.md` (section `dfl`: "Pause to review stage" — `--review`, `[review] pause_after`, what human sees, "continue", remarks)

- [ ] **Step 1:** README paragraph based on actual behavior.
- [ ] **Step 2:** full suite `uv run pytest -q` → green (run by controller); ruff, pyrefly on changed files → clean.
- [ ] **Step 3:** commit `docs(dfl): pause to review stage (#768)`.

Live acceptance (owner): personal run with `--review design` — pause, remark, rewrite, "continue"; enterprise run with `--review requirements` — same up to candidate-PR.
