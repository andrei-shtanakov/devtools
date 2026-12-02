# Manual checks at the end of a dfl run (#771) — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** before "pipeline finished" `dfl` asks the owner about each check of `kind: manual`, records the answers, posts a single comment in the PR with the results, and opens an issue for each "not done" — in both enterprise and personal paths.

**Architecture:** Pure core `governance/manual_checks.py` (collecting checks from the bundle, texts, recording, posting via `Ops`) shared by both paths; human question — `lite/manual_ask.py` (governance does not depend on `lite`). Enterprise is integrated in `lite/dfl.py` (`_engineer_step`, `_finished`, `_next_hint`, `status`) outside `runlog.captured`; personal — in `lite/personal/flow._step_code_pr`. The "new run" mark is set at run creation; old runs skip the step.

**Tech Stack:** Python 3.12, pytest, `gh` via `governance/ops.RealOps`.

**Spec:** `docs/superpowers/specs/2026-11-16-dfl-manual-checks-design.md`

## Global Constraints

- Question per one check, form (§3.3): `Manual check {BEH} ({TASK}): "{title}"` / `steps: {doc}` / `1. done · 2. not done · 3. accept with caveat`.
- Answer is final; record is not changed; PR comment — snapshot (§3.5).
- Issue — only for "not done", without `inbox` label (§5).
- One comment per run in the PR, with all answers (§3.4).
- Run without manual checks — no output, no question (anti-goal).
- New runs only: mark at creation (§5, owner decision).
- Same in `test` and `strict`.
- Repeating `dfl run` does not duplicate issue or comment (anti-goal).
- `ruff` via `uv run --group selfcheck ruff …`; tests `uv run --group governance pytest`.

## Review Focus

1. Repeat after failure between `create_issue` and saving the record — a second issue should not appear (search by marker, Task 3 `test_publish_recovers_issue_by_marker`).
2. Stop word in the middle of answers — answers already given are saved, repeat asks only the remaining ones (Task 4 `test_settle_stop_word_keeps_given_answers`).
3. Bundle not readable (no file / corrupted) — stop with reason, not "no checks" (Task 4 `test_settle_unreadable_bundle_stops`).
4. Old run (`manual_checks=False`) with completed `code-accept` — byte-identical behavior to before (Task 5 `test_old_run_finished_without_questions`, Task 6 `test_old_personal_run_merged_without_questions`).
5. Waived DT and BEH covered by two DTs — no question / one question (Task 1 `test_collect_skips_waived_dt`, `test_collect_one_question_per_beh`).

---

### Task 1: Core — collecting checks and texts

**Files:**
- Create: `governance/manual_checks.py`
- Test: `tests/test_governance_manual_checks.py`

**Interfaces:**
- Consumes: `task_bridge.parse_behaviour(text) -> list[Scenario]` (`beh_id, title, checked_kind, checked_target`), `decomposition_guard.parse_dt_tasks(text) -> (list[DtTask], list[str])` (`dt_id, scenarios, waiver`); task number — `TASK-{idx:03d}`, idx — DT order starting at 1 (like `render_tasks_dt`).
- Produces:
  - `@dataclass(frozen=True) ManualCheck(beh_id: str, title: str, task_id: str, steps: str | None)`
  - `DONE, NOT_DONE, CAVEAT = "done", "not_done", "caveat"`
  - `collect(behaviour_text: str, decomposition_text: str) -> list[ManualCheck]` — by DT in file order, BEH from `t.scenarios` with `checked_kind == "manual"`; DT with `waiver` is skipped; BEH once (first DT). Parse error — `ValueError` to caller.
  - `question(check: ManualCheck) -> str` — form from Global Constraints; no `steps:` line when `steps is None`.
  - `issue_marker(run_id, beh_id) -> str` = `<!-- dfl-manual-check run={run_id} beh={beh_id} -->`
  - `issue_title(check) -> str` = `Manual check not done: {beh_id} — {title}`
  - `issue_body(check, answer: dict, *, run_id: str, pr_url: str) -> str` — first line is marker; then requirement, task, steps, owner comment, PR, run.
  - `comment_marker(run_id) -> str` = `<!-- dfl-manual-checks run={run_id} -->`
  - `pr_comment(checks, answers: dict[str, dict], *, run_id: str) -> str` — marker + table `| BEH | task | answer | caveat / comment | issue |`, answer in words `done / not done / with caveat`.
  - `summary(checks, answers, closed: frozenset[int] = frozenset()) -> str` — `""` if no "not done"/"with caveat"; otherwise `manual checks — not done: N (BEH-39 → issue #24); with caveat: M` (empty parts omitted); issue from `closed` → becomes `done later: K (BEH-39, issue #24 closed)`.
  - Record (`record: dict`, one form in both paths): `{"status": "started"|"completed", "checks": [asdict…], "answers": {beh: {"verdict", "note", "at", "issue"}}, "commented": bool}`; `pending(enabled: bool, record: Mapping | None) -> bool` = `enabled and (record is None or record.get("status") != "completed")`; `unanswered(record) -> list[ManualCheck]`.

- [ ] **Step 1: Write failing tests** — in `tests/test_governance_manual_checks.py`, on a small bundle of strings (scenarios `#### BEH-NN: title` + `**checked_by**` with `` `kind: manual` `` `` `target: docs/x.md` ``; DT-blocks in format `parse_dt_tasks`, see fixtures `tests/test_governance_task_bridge.py`):
  - `test_collect_manual_with_task_numbers` — BEH-02 manual in DT-02 → `[ManualCheck("BEH-02", "<title>", "TASK-002", "docs/x.md")]`; pytest-BEH not included.
  - `test_collect_skips_waived_dt`, `test_collect_one_question_per_beh`, `test_collect_none_when_no_manual` (`== []`).
  - `test_question_form` — exact text from Global Constraints; without `steps` — two lines.
  - `test_issue_body_starts_with_marker`, `test_pr_comment_has_marker_and_rows`.
  - `test_summary_empty_when_all_done`, `test_summary_not_done_and_caveat` (`"manual checks — not done: 1 (BEH-39 → issue #24); with caveat: 1"`), `test_summary_closed_issue_reads_done_later`.
  - `test_pending` — `(False, None) → False`, `(True, None) → True`, `(True, {"status": "completed"}) → False`.
- [ ] **Step 2:** `uv run --group governance pytest tests/test_governance_manual_checks.py -q` → FAIL (ImportError).
- [ ] **Step 3:** implement `governance/manual_checks.py` per Interfaces.
- [ ] **Step 4:** same run → PASS; `ruff check`/`format --check` clean.
- [ ] **Step 5:** commit `feat(dfl): manual_checks — bundle manual checks and texts (#771)`.

### Task 2: Ops — issue without label, search by marker, issue state

**Files:**
- Modify: `governance/ops.py` (Protocol `Ops` ~L432-434, `RealOps.create_issue`/`find_issue` ~L2775-2830)
- Test: `tests/test_governance_ops.py` (via `_install_fake_run`)

**Interfaces:**
- Produces:
  - `create_issue(self, repo_slug, title, body, *, labels: tuple[str, ...] = ("inbox",)) -> int` — `--label X` for each; `()` — no `--label`. Previous calls unchanged.
  - `find_issue(self, repo_slug, body_prefix, *, labels: tuple[str, ...] = ("inbox",), state: str = "open") -> int | None` — `--state {state}`, `--label` per `labels`; error contract unchanged (`RuntimeError`).
  - `issue_state(self, repo_slug: str, number: int) -> str | None` — `gh issue view N -R slug --json state` → `"OPEN"`/`"CLOSED"`; any error — `None` (status decoration, not stop).

- [ ] **Step 1: failing tests:** `test_create_issue_without_labels_has_no_label_flag` (argv without `--label`), `test_create_issue_default_keeps_inbox`, `test_find_issue_all_states_without_label` (argv contains `--state all`, no `--label`), `test_issue_state_reads_state`, `test_issue_state_error_is_none`.
- [ ] **Step 2:** run `-k "create_issue or find_issue or issue_state"` → FAIL.
- [ ] **Step 3:** implement; update Protocol with same signatures. If `SnapshotOps`/method classification tests (`tests/test_act_identity_table.py`, `tests/test_act_status.py`) require accounting for the new method — put `issue_state` in the **forbidden** snapshot list (reading forge outside snapshot is not needed).
- [ ] **Step 4:** `uv run --group governance pytest tests/test_governance_ops.py tests/test_act_identity_table.py tests/test_act_status.py -q` → PASS.
- [ ] **Step 5:** commit `feat(ops): create_issue/find_issue with labels, issue_state (#771)`.

### Task 3: Publishing — issue and comment, idempotently

**Files:**
- Modify: `governance/manual_checks.py`
- Test: `tests/test_governance_manual_checks.py`

**Interfaces:**
- Consumes: Task 1 (texts, record), Task 2 (`create_issue(labels=())`, `find_issue(labels=(), state="all")`), `Ops.comment`, `Ops.pr_comments_fact(slug, pr) -> Fact[list[PrComment]]` (`.established`, `.value[i].body`).
- Produces: `publish(ops, record: dict, *, repo_slug: str, pr: int, pr_url: str, run_id: str, save: Callable[[], None]) -> None` — for each "not done" without `issue`: `find_issue(marker)`, otherwise `create_issue`; number into `answers[beh]["issue"]` and **immediately** `save()`. Then, if not `record["commented"]`: comment with `comment_marker` found (`pr_comments_fact` established) — do not post; otherwise `ops.comment(...)`; `record["commented"] = True`, `save()`. At the end `record["status"] = "completed"`, `save()`. `Ops` exceptions — to caller (caller stops).

- [ ] **Step 1: failing tests** (fake Ops — small class in test, writes calls):
  - `test_publish_creates_issue_only_for_not_done` (one `create_issue` with `labels=()`, number in record).
  - `test_publish_recovers_issue_by_marker` (`find_issue` returned 24 → `create_issue` not called, `issue == 24`).
  - `test_publish_comment_once` (second `publish` on same record → `comment` not called).
  - `test_publish_skips_comment_found_by_marker`.
  - `test_publish_saves_after_issue` (`save` called between `create_issue` and `comment`).
- [ ] **Step 2:** run → FAIL.  **Step 3:** implement.  **Step 4:** PASS + ruff.
- [ ] **Step 5:** commit `feat(dfl): publishing answers to manual checks (#771)`.

### Task 4: Human question and overall pass "answer and publish"

**Files:**
- Create: `lite/manual_ask.py`
- Test: `tests/test_lite_manual_ask.py`

**Interfaces:**
- Consumes: Task 1, 3; `lite.interview_chat.read_answer(read, *, quick)`, `Read`, `STOP_WORD`; `governance.auto_tasks.notice`.
- Produces:
  - `ask_one(check: ManualCheck, read: Read) -> dict | None` — prints `question(check)` via `notice`; answer `1`/`done` → `{"verdict": DONE, "note": ""}`; `2`/`not done` → then `what is observed (Enter — no comment):` → note; `3`/`with caveat`/`accept with caveat` → `caveat text:`, empty — repeat prompt; unrecognized answer — repeat question; `None` (stop/EOF) — `None`. Field `at` (ISO date) set by `settle`.
  - `NO_TTY = "{n} manual checks awaiting answer — run dfl run in terminal"`, `PAUSED = "manual check answers — later: dfl run"`.
  - `settle(record: dict, *, load_texts: Callable[[], tuple[str, str]], tty: bool, read: Read, ops, repo_slug: str, pr: int, pr_url: str, run_id: str, save: Callable[[], None]) -> str | None` — `None` = passed (record `completed`); string = stop reason (caller prints and exits with 0). Order: no `checks` in record → `collect(*load_texts())` (read/parse error → `"run bundle not readable: {exc} — retry dfl run"`), `status="started"`, `save()`; no checks → `completed`, `save()`, `None` with no output. Has unanswered and not `tty` → `NO_TTY`. Otherwise one by one: answer → into `answers` with `at`, `save()`; `None` → `PAUSED`. Then `publish(...)`; `Ops` exception → `"publishing answers failed: {exc} — retry dfl run"`.

- [ ] **Step 1: failing tests** (`read` — line iterator):
  - `test_ask_one_done`, `test_ask_one_not_done_with_note`, `test_ask_one_caveat_requires_text` (`["3", "", "", "5/10 to SDK", ""]` → note `"5/10 to SDK"`), `test_ask_one_unknown_repeats`, `test_ask_one_stop_word_is_none`.
  - `test_settle_no_checks_is_silent` (`capsys` empty, record `completed`, Ops not called).
  - `test_settle_no_tty_stops` (= `NO_TTY.format(n=2)`).
  - `test_settle_stop_word_keeps_given_answers` (answer to first saved, second not; repeated `settle` asks only the second).
  - `test_settle_unreadable_bundle_stops` (`load_texts` raises `OSError` → reason starts with `run bundle not readable`).
  - `test_settle_publish_error_stops`.
- [ ] **Step 2:** FAIL.  **Step 3:** implement.  **Step 4:** PASS + ruff.
- [ ] **Step 5:** commit `feat(dfl): manual check question and answer pass (#771)`.

### Task 5: Enterprise — step in `dfl`, "finished", hint, status

**Files:**
- Modify: `governance/run_state.py` (`RunState` — field `manual_checks: bool = False` last; `new_run(..., manual_checks: bool = False)`), `governance/runner.py` (`start` → `new_run(..., manual_checks=True)`), `lite/dfl.py` (`_finished`, `_engineer_step`, `_next_hint`, `status`)
- Test: `tests/test_lite_dfl.py`

**Interfaces:**
- Consumes: Task 4 `settle`, Task 1 `pending`/`summary`, Task 2 `issue_state`. Record — `state.ops["manual-checks"]`; PR/URL — `state.ops["code-accept"]["result"]["pr"|"url"]`; bundle — `Path(target_dir)/bundle_dir/"15-behaviour-spec.md"` and `"30-decomposition.md"`.
- Produces (in `lite/dfl.py`): `_manual_pending(eng) -> bool` = `mc.pending(eng.manual_checks, eng.ops.get("manual-checks"))`; `_manual_step(eng) -> int | None` — calls `settle` **outside** `runlog.captured` with `read=ic.stdin_read`, `tty=_is_tty()`, `ops=_QuietOps(RealOps())`, `save=lambda: rs.save(eng)`; stop → `say(reason)`, `0`; passed — `None`.

Behavior:
- `_finished(cust, runs)` = url present **and** `not _manual_pending(eng)` → new topic in repo refuses until answered.
- `_engineer_step`: no url → `loop(...)`; after code 0 re-read run; url appeared and `_manual_pending` → `_manual_step`, then final line. Url present → first `_manual_step` (if pending), then previous three branches (`merged_unreviewed`, `code_merged`, "reviewed"), each with `"; " + summary`, if summary not empty.
- `_next_hint`: url present and `_manual_pending` → `"manual checks awaiting answer — dfl run"` (without "pipeline finished"); otherwise previous text + `"; " + summary` (if not empty).
- `status -v` (level 1): for a run with answers — one line per check `  {BEH} ({TASK}): {answer}[ — note][ → issue #N (open|closed)]`; issue state — `issue_state` only on `-v`; `closed` passed to `summary`.

- [ ] **Step 1: failing tests** (helpers `_run`, `_accepted`, `_tty`; bundle — files in `target_dir` of run: test needs `target_dir=tmp_path`, if necessary parameter `_run(..., target_dir=…)`; `RealOps` replaced by fake, as in neighboring tests in file):
  - `test_old_run_finished_without_questions` — `manual_checks` default False, `code-accept` with url → output unchanged, `stdin_read` not called.
  - `test_new_run_asks_before_finished` — `manual_checks=True`, bundle with one manual check, tty, answers `["1", ""]` → output contains question and `PR with code reviewed`, record `completed`, comment published.
  - `test_new_run_no_tty_stops_with_hint` — without tty → `NO_TTY`, code 0, record not `completed`.
  - `test_unanswered_blocks_new_subject` — `--subject other` → code 2, `repo pipeline not finished`.
  - `test_not_done_creates_issue_and_honest_line` — answer `2` → `create_issue(labels=())`, final line contains `not done: 1 (BEH-… → issue #`.
  - `test_merged_unreviewed_also_asks` — "merged without automatic acceptance" branch also asks.
  - `test_hint_while_pending` — `_next_hint` = `manual checks awaiting answer — dfl run`.
  - `test_status_verbose_shows_issue_state` — `-v`, issue `CLOSED` → `done later`.
  - `tests/test_governance_runner.py`: `test_start_marks_manual_checks` — `start` creates run with `manual_checks is True`; old `run.json` without key loads with `False`.
- [ ] **Step 2:** FAIL.  **Step 3:** implement.  **Step 4:** `uv run --group governance pytest tests/test_lite_dfl.py tests/test_governance_runner.py tests/test_governance_run_state.py -q` → PASS + ruff.
- [ ] **Step 5:** commit `feat(dfl): enterprise — manual checks before "pipeline finished" (#771)`.

### Task 6: Personal path, documentation

**Files:**
- Modify: `lite/personal/state.py` (`PersonalRun`: `manual_checks: bool = False`, `manual: dict = field(default_factory=dict)`; `new_personal_run(..., manual_checks: bool = False)`), `lite/dfl.py:~697` (call `new_personal_run(..., manual_checks=True)`; line `personal run …` in `status` + summary), `lite/personal/flow.py` (`_step_code_pr`), `README.md` (subsection "Manual Checks" after "Pause to Review Stage"), `TODO.md` (item `@id:dfl-manual-checks` `[x]`)
- Test: `tests/test_lite_personal_flow.py`, `tests/test_lite_personal_state.py` (if exists; otherwise in flow tests)

**Interfaces:**
- Consumes: Task 4 `settle`; bundle — `Path(run.target_dir)/run.bundle_dir/"30-decomposition.md"` as **both** texts (`load_texts = lambda: (whole, whole)`); PR — `run.code_pr`, url `https://github.com/{repo_slug}/pull/{pr}`.

Behavior `_step_code_pr`: at the start, if `mc.pending(run.manual_checks, run.manual)` → `settle(run.manual, tty=ctx.tty(), read=ctx.read, ops=ctx.ops, save=lambda: save(run), …)`; reason → `ctx.stop(reason)`. Passed → previous logic; MERGED line — `integration-PR #{pr} merged — pipeline finished` + `"; " + summary` (if not empty). Question is asked while PR is open (before the "merge …" line).

- [ ] **Step 1: failing tests:**
  - `test_old_personal_run_merged_without_questions` (`manual_checks=False` — byte-identical to before).
  - `test_personal_asks_before_merge_line` — PR OPEN, tty, answer `1` → question, then `merge …`; record `completed`; FakeOps received `comment`.
  - `test_personal_no_tty_stops` — `stop_reason == NO_TTY.format(n=1)`, step stays `code-pr`.
  - `test_personal_merged_line_has_summary` — answer `2` → `create_issue`, line `merged — pipeline finished; manual checks — not done: 1 …`.
  - `test_personal_state_roundtrip_manual` — `save`/`load` preserve `manual_checks` and `manual`; old `run.json` without keys → `False`/`{}`.
  - FakeOps (`tests/test_lite_personal_flow.py`) extended with `comment`, `create_issue(…, labels=…)`, `find_issue(…, labels=…, state=…)`, `pr_comments_fact`.
- [ ] **Step 2:** FAIL.  **Step 3:** implement + README (how to answer, what each answer means, issue without label, answer is final, `dfl status -v`) + TODO.
- [ ] **Step 4:** `uv run --group governance pytest tests/test_lite_personal_flow.py tests/test_lite_dfl.py -q` → PASS; then full `uv run --group governance pytest -q` in background → green.
- [ ] **Step 5:** commit `feat(dfl): personal path — manual checks before "pipeline finished" (#771)`.
