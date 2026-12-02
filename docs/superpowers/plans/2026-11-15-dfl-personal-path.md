# dfl: personal path — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `dfl run` for a personal project: free-form interview → lightweight brief → design → decomposition → spec-runner → integration-PR for the human, without waves and question banks.

**Architecture:** Personal path — a separate orchestrator `lite/personal/` on top of existing parts (`launch_author`, `edge_check.check.run_check`, the findings core `lite/edge_resolve`, `task_bridge.render_tasks_dt`, `Ops`). Wave runner, `RunState`, `BUNDLE_DAG`, and profiles are not changed. Personal run state — its own file outside `RUNS_ROOT`.

**Tech Stack:** Python 3.12, uv, pytest, ruff, pyrefly; agent — `claude -p --safe-mode --tools ""` (`lite.structure.claude_agent`).

**Spec:** `docs/superpowers/specs/2026-11-15-dfl-personal-path-design.md` (approved by owner 15.11).

## Global Constraints

- Only `test` mode (`lite/dfl.py:466` already rejects outside it); enterprise path does not change behavior: existing full chain tests are not modified.
- Authority-root is not touched (`contracts/authority-root/v1/paths.env`): neither `governance/bundle_dag.py`, nor `profiles/`, nor `governance/author_launch.py`.
- Neighboring repos (discovery, discovery-toolkit, spec-runner) are not modified.
- Human-facing strings — in Russian; code, file names — in English. Line length 88.
- After each task: `uv run --with ruff ruff format` + `ruff check`, `uvx pyrefly check <changed files>` → 0 errors, task tests green.
- Brief — exactly the §4.3 spec format; interview cap `MAX_QUESTIONS = 20`; findings resolution — `edge_resolve.MAX_ROUNDS` (2).

## Ruling (deviations from spec, to report to owner)

1. **Separate orchestrator instead of `PERSONAL_DAG` + `profiles/personal.yaml`** (spec §4.4 "Implementation in code"). Reason: the chain is hardcoded in ~6 places in the runner, `run_level`/`deliver`/`run_chain` are tied to waves and the full DAG; a separate path does not touch authority-root and doesn't risk enterprise. Cost of error: in case of future path merging — porting the orchestrator into the runner.
2. **Two PRs, not one.** spec-runner forks the integration branch from the base branch and reads `spec/<ws>-tasks.md` from it (spec-runner `git_ops.py:649`, `cli.py:352-386`), there is no base flag. So brief+design+decomposition+`tasks.md` goes in a spec-PR, which the **agent merges** (like a tasks-PR in `test` currently, `auto_tasks._merge_spec_pr`), and the human only merges the final integration-PR. Human acts — one, as the owner decided. Cost of error: extra PR in repo history.
3. **`tasks.md` of the personal path is unmanaged (without frontmatter)**, run `spec-runner run --all --no-strict …`: spec-runner's approval gate applies only to a managed `tasks.md` (`cli.py:288-304`), and brief approval already exists ("yes" in conversation).
4. **Task check markup** (spec §6 left to builder): decomposition carries a `## Checks` section of `#### BEH-NN` blocks with the same grammar as behaviour-spec (`**checked_by**` with `kind`/`target`), plus a line `**Criteria:** FR-01/1, …`; DT-blocks — grammar `decomposition_guard.parse_dt_tasks`. This reuses `parse_behaviour`, `graph_findings`, `render_tasks_dt` without changes.

## Review Focus

1. Ctrl-C in the middle of interview or resolution → next `dfl run` continues from the same question/step, does not restart from scratch and does not throw a traceback.
2. Interview agent returned non-JSON or JSON of wrong form → one retry to agent with reason, then stop to human "agent did not respond in form; repeat dfl run" — without traceback.
3. Dirty target tree or foreign branch before spec-PR → stop with named reason before any git effects.
4. Repo has both enterprise run and personal → `dfl run` without `--subject` continues the active personal run, enterprise runs and their reading (`_readable_runs`) are not broken.
5. Edge-check returned `ERROR`/instrument refusal → these are not findings: stop "edge check did not complete", without questions to human and without node rewriting.

Test for each line — in the owner task (marked `RF-n`).

---

### Task 1: resolve core without `RunState`

**Files:**
- Modify: `lite/edge_resolve.py`
- Test: `tests/test_lite_edge_resolve.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Scope: run_dir: Path; target_dir: str; bundle_dir: str; wave: int; can_override: bool; filenames: Mapping[str, str]` — `filenames`: node kind → filename (wave path passes `_AUTHOR_FILENAMES`).
  - `def resolve_scope(scope: Scope, findings: list[ej.Finding], *, read: Read, agent: Agent, revise: Revise, round_no: int, calls: PaidCalls | None = None) -> Outcome` — everything that `resolve` currently does after getting findings.
  - `resolve(state, …)` stays with its previous signature: builds `Scope` from `state` (`rs.run_dir(state.run_id)`, `state.target_dir`, `state.bundle_dir`, `state.wave`, `state.mode == "test"`, `_AUTHOR_FILENAMES`), gets findings `applicable_findings(state)` and calls `resolve_scope`.

- [ ] **Step 1: test** `test_resolve_scope_without_run_state`: same world as `test_decision_option_recorded_and_passed_to_revise`, but call `er.resolve_scope(scope, findings, read=…, agent=…, revise=…, round_no=1)` with `Scope` assembled from fixture directories, and `filenames={"design": "20-design.md"}`; expectation — `Outcome.REVISED`, decision in journal `ej.load(run_dir, wave)`.
- [ ] **Step 2:** `uv run pytest tests/test_lite_edge_resolve.py -q` → new test FAIL (`resolve_scope` missing).
- [ ] **Step 3:** extract body; replace all `state.*` accesses inside the core with `Scope` fields; `_AUTHOR_FILENAMES` in the check "finding file is a node of its kind" → `scope.filenames`.
- [ ] **Step 4:** `uv run pytest tests/test_lite_edge_resolve.py tests/test_lite_dfl*.py -q` → all green, existing tests not modified.
- [ ] **Step 5:** commit `refactor(edge_resolve): resolve_scope core without RunState (#764)`.

### Task 2: personal run state

**Files:**
- Create: `lite/personal/__init__.py`, `lite/personal/state.py`
- Test: `tests/test_lite_personal_state.py`

**Interfaces:**
- Produces:
  - `PERSONAL_ROOT = rs.RUNS_ROOT.parent / "personal-runs"`
  - `STEPS = ("interview", "design", "decomposition", "spec-pr", "code-run", "code-pr", "done")`
  - `@dataclass class PersonalRun: run_id: str; ws_id: str; subject: str; repo: str; repo_slug: str; target_dir: str; bundle_dir: str; step: str = "interview"; base_ref: str = "master"; spec_pr: int | None = None; code_pr: int | None = None; stop_reason: str = ""`
  - `def new_personal_run(subject: str, repo: str, repo_slug: str, target_dir: str, today: date) -> PersonalRun` — `ws_id = spec_loop.ws_id_for(subject, today)`, `run_id = f"{ws_id}-{secrets.token_hex(3)}"`, `bundle_dir = f"workstreams/{ws_id}/spec"`.
  - `def run_dir(run_id: str) -> Path`, `def save(run: PersonalRun) -> None` (atomic, `run.json`), `def load(run_id: str) -> PersonalRun` (unknown keys ignored), `def active_for(repo_slug: str) -> PersonalRun | None` (last by mtime with `step != "done"`).

- [ ] **Step 1: tests** `test_roundtrip`, `test_load_ignores_unknown_keys`, `test_active_for_skips_done`, `test_personal_root_outside_runs_root` (`PERSONAL_ROOT != rs.RUNS_ROOT` and not inside it).
- [ ] **Step 2:** run → FAIL (module missing).
- [ ] **Step 3:** implementation; root replaced in tests via monkeypatch `PERSONAL_ROOT`.
- [ ] **Step 4:** `uv run pytest tests/test_lite_personal_state.py -q` → PASS.
- [ ] **Step 5:** commit `feat(personal): personal run state`.

### Task 3: lightweight brief

**Files:**
- Create: `lite/personal/brief.py`
- Test: `tests/test_lite_personal_brief.py`

**Interfaces:**
- Produces:
  - `Goal(id: str, title: str, text: str)`, `Function(id: str, title: str, goals: tuple[str, ...], criteria: tuple[str, ...], words: str)`, `Context(users: str, auth: str, network: str, local: str, platform: str, other: str = "")`, `Brief(goals: tuple[Goal, ...], functions: tuple[Function, ...], context: Context, open_items: tuple[str, ...] = ())` — frozen.
  - `def brief_from_json(data: object) -> Brief` — `FormError` (from `lite.structure`) with reason on wrong form.
  - `def render_brief(b: Brief) -> str` — exactly the §4.3 spec markup (headers `## Goals`/`### G-01: …`, `## Functions`/`### FR-01: …`, `**Goals:**`, `**Acceptance Criteria:**`, `**Owner's Words:**`, `## Context` with five lines + "Other", `## Clarifications` only if non-empty).
  - `def brief_problems(b: Brief) -> list[str]` — §4.3 rules: ≥1 G; ≥1 FR; FR has ≥1 criterion and ≥1 reference to an existing G; ids `G-NN`/`FR-NN` unique and sequential from 01; five context fields non-empty.
  - `def demote_uncovered(b: Brief) -> Brief` — FR without criteria → line `"FR-NN <title>: no acceptance criteria"` in `open_items`, removed from `functions`.

- [ ] **Step 1: tests** `test_render_exact_format` (comparison with reference string for G-01, FR-01 with two criteria, context, without "Clarifications"), `test_render_open_items_section`, `test_problems_each_rule` (parametrize over each rule: reason text contains id), `test_from_json_rejects_bad_shape`, `test_demote_uncovered`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** implementation.
- [ ] **Step 4:** PASS.
- [ ] **Step 5:** commit `feat(personal): lightweight brief — format and validation`.

### Task 4: free-form interviewer

**Files:**
- Create: `lite/personal/interviewer.py`, `lite/personal/prompts/interviewer.md`
- Test: `tests/test_lite_personal_interviewer.py`

**Interfaces:**
- Consumes: `Brief`, `brief_from_json`, `brief_problems`, `demote_uncovered`, `render_brief` (Task 3); `run_dir` (Task 2); `read_answer`, `stdin_read`, `is_skip` (`lite/interview_chat.py`); `Agent`, `AgentUnavailable` (`lite/structure.py`).
- Produces:
  - `MAX_QUESTIONS = 20`
  - `def interview(run_dir: Path, subject: str, *, read: Read, agent: Agent) -> Brief | None` — `None` = human stopped (`/stop`, EOF, "skip" at confirmation) or agent did not respond in form twice in a row (message already printed).
  - Agent protocol (in prompt and parsing): response — one JSON object, either `{"ask": "<question>", "options": ["…", …]}` (options may be empty), or `{"brief": <brief_from_json object>}`.
  - Replies are written one JSON line at a time to `run_dir / "interview.jsonl"` (`{"role": "agent"|"human"|"check", "text": …}`); at start the file is read, and conversation continues from it (**RF-1**).

Prompt `interviewer.md` (content, wording — up to implementer): goal — close goals, functions with verifiable criteria and five context lines; one question per turn, chosen based on what has been said; options — when helpful; context is clarified as conversation proceeds, irrelevant things not asked; contradiction with something already said — next question specifically about it, with resolution options; prohibited: sponsor, approval, compliance, stakeholders, "before" metrics, budget, MoSCoW, Q-NN research; on "question limit reached" message — immediately `{"brief": …}`, functions without criteria — in `open_items`.

Logic `interview`: each turn — prompt + transcript → agent; `ask` → print question and options (`1. …`), read answer `read_answer(read, quick=str.isdigit)`, record; `brief` → `brief_problems`; has problems and questions < `MAX_QUESTIONS` → `check` reply with problems to agent (not human); after `MAX_QUESTIONS` questions — "question limit reached" is added to prompt, received brief goes through `demote_uncovered`; then summary `render_brief` and question "correct? 1. yes · 2. correct: <what>" — "1" → brief, "2…"/free text → human reply, conversation continues.

- [ ] **Step 1: tests** (scripted agent — list of response strings, scripted `read`):
  - `test_ask_then_brief_confirmed` — 2 questions, brief, "1" → returned `Brief`, in `interview.jsonl` 2+2 replies + summary.
  - `test_problems_go_back_to_agent_not_human` — first brief without FR criterion → next agent prompt contains problem text, human read nothing in between.
  - `test_cap_forces_summary_and_demotes` — 20 `ask` in a row → 21st prompt contains "question limit reached"; brief with FR without criterion → summary has "Clarifications" section.
  - `test_resume_from_transcript` (**RF-1**) — `interview.jsonl` with one question and answer → first prompt contains them, human is not asked again.
  - `test_malformed_agent_twice_stops` (**RF-2**) — two non-JSON responses → `None`, output contains "agent did not respond in form", no exception.
  - `test_paid_calls_reported` — after confirmation output contains "paid agent calls: N" with count of scripted agent calls (spec §4.2: calls are counted and visible).
  - `test_prompt_forbids_enterprise_topics` — text of `interviewer.md` contains "sponsor", "compliance", "contradicts".
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** implementation.
- [ ] **Step 4:** PASS.
- [ ] **Step 5:** commit `feat(personal): free-form interviewer`.

### Task 5: edge rules and node authoring

**Files:**
- Create: `contracts/edge-check/v1/rules/personal-design-vs-brief.yaml`, `contracts/edge-check/v1/rules/personal-decomposition-vs-design-brief.yaml`, `lite/personal/nodes.py`, `lite/personal/prompts/design.md`, `lite/personal/prompts/decomposition.md`
- Test: `tests/test_lite_personal_nodes.py`

**Interfaces:**
- Consumes: `PersonalRun`, `run_dir` (Task 2); `AuthorCall`, `launch_author`, `LaunchOutcome` (`governance/author_launch.py:317,682`).
- Produces:
  - `FILENAMES = {"brief": "00-brief.md", "personal-design": "20-design.md", "personal-decomposition": "30-decomposition.md"}`
  - `EDGES = {"personal-design": ("personal-design-vs-brief", [("brief", "00-brief.md")]), "personal-decomposition": ("personal-decomposition-vs-design-brief", [("design", "20-design.md"), ("brief", "00-brief.md")])}`
  - `def author_node(run: PersonalRun, kind: str, *, launch=launch_author) -> LaunchOutcome`
  - `def revise_node(call: AuthorCall, kind: str, subject: str, current: str, findings: str, decisions: str, *, launch=launch_author) -> LaunchOutcome` — signature `Revise` from `lite/edge_resolve.py`.

Rules: `subject_role` — `personal-design` / `personal-decomposition` (not `design`/`decomposition`: `rules_for(kind)` takes rules by `subject_role`, enterprise author must not get them); `basis_roles` — `[brief]` / `[design, brief]`; severity as in existing files. Points: design — each brief FR gets a mechanism; decisions account for five context lines; does not contradict brief. decomposition — each brief criterion `FR-NN/k` is covered by ≥1 check `#### BEH-NN` (`**Criteria:**`); each DT task is based on a design decision; each check has `checked_by` with `kind`/`target`.

Prompt `decomposition.md` fixes the markup from Ruling 4: section `## Checks` (blocks `#### BEH-NN: <what it checks>` + `**checked_by**` in grammar `task_bridge._CHECKED` + `**Criteria:** FR-01/1`) and section `## Tasks` (DT-blocks in grammar `decomposition_guard.parse_dt_tasks`, `scenarios` reference BEH-NN). Prompts receive their edge's rules as text (`load_rules` by `EDGES[kind][0]`).

- [ ] **Step 1: tests**:
  - `test_rules_load` — `load_rules` both edges, roles match `EDGES`.
  - `test_enterprise_author_rules_unchanged` — `rules_for("design")` and `rules_for("decomposition")` do not contain `personal-*` edges.
  - `test_author_node_call_and_prompt` — fake `launch` receives `AuthorCall(filename="20-design.md", bundle_dir=run.bundle_dir, …)`, prompt contains path to `00-brief.md` and edge rule text.
  - `test_revise_node_prompt_has_findings_and_decisions`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** implementation.
- [ ] **Step 4:** PASS + `uv run pytest tests -q -k "edge_check or author_rules"` green.
- [ ] **Step 5:** commit `feat(personal): edge rules and design/decomposition authoring`.

### Task 6: node check and decomposition invariants

**Files:**
- Create: `lite/personal/check.py`
- Test: `tests/test_lite_personal_check.py`

**Interfaces:**
- Consumes: `EDGES`, `FILENAMES` (Task 5); `Brief` (Task 3); `run_check` (`governance/edge_check/check.py:69`); `ej.blocking_findings` (`lite/edge_journal.py:81`); `parse_behaviour` (`governance/task_bridge.py:117`), `graph_findings` (`governance/decomposition_guard.py:663`).
- Produces:
  - `WAVES = {"personal-design": 1, "personal-decomposition": 2}`
  - `@dataclass(frozen=True) class NodeCheck: verdict: str; findings: list[ej.Finding]; failure: str` — `failure` non-empty on `ERROR`/instrument exception.
  - `def check_node(run: PersonalRun, kind: str, *, check=run_check) -> NodeCheck` — runs edge, writes record `{**result, "node": kind, "wave": WAVES[kind]}` into `run_dir/edge-check/w{wave}/{kind}--{edge_id}.json` (layout read by `ej.level_records`), findings — `ej.blocking_findings(run_dir, wave)`.
  - `def split_decomposition(text: str) -> tuple[str, str]` — (section `## Checks`, whole text).
  - `def decomposition_problems(text: str, brief: Brief) -> list[str]` — `graph_findings(checks, text)` + uncovered criteria `FR-NN/k` (k — criterion number from 1).

- [ ] **Step 1: tests**: `test_record_layout_read_by_journal` (fake `check` → FAIL with one major finding → `NodeCheck.findings` from `ej.blocking_findings`); `test_error_is_failure_not_findings` (**RF-5**: `verdict=ERROR` → `failure` non-empty, `findings == []`); `test_decomposition_problems_uncovered_criterion`; `test_decomposition_valid_sample` (reference decomposition in `tests/fixtures/personal/30-decomposition.md` → empty).
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** implementation.
- [ ] **Step 4:** PASS.
- [ ] **Step 5:** commit `feat(personal): node check and decomposition invariants`.

### Task 7: `tasks.md` for personal path

**Files:**
- Create: `lite/personal/tasks.py`
- Test: `tests/test_lite_personal_tasks.py`

**Interfaces:**
- Consumes: `split_decomposition` (Task 6); `parse_behaviour`, `render_tasks_dt` (`task_bridge.py:117,786`); `parse_dt_tasks` (`decomposition_guard.py:435`).
- Produces: `def render_personal_tasks(run: PersonalRun, decomposition_text: str, design_text: str, generated_at: str) -> str` — `render_tasks_dt(..., anchor_blob=None, design_text=design_text)` without frontmatter (Ruling 3: strip leading `---…---` block if `_render_header` produced one); `TASKS_PATH = "spec/{ws_id}-tasks.md"`.

- [ ] **Step 1: tests**: `test_one_task_per_dt_with_targets` (on Task 6 fixture: task count = DT count, each has `target` for its checks); `test_no_frontmatter` (text does not start with `---`).
- [ ] **Step 2:** FAIL. **Step 3:** implementation. **Step 4:** PASS.
- [ ] **Step 5:** commit `feat(personal): tasks.md from decomposition`.

### Task 8: step orchestrator

**Files:**
- Create: `lite/personal/flow.py`
- Test: `tests/test_lite_personal_flow.py`

**Interfaces:**
- Consumes: everything above; `Ops` (`governance/ops.py`: `is_dirty`, `current_branch`, `checkout_and_pull`, `switch_to`, `commit_paths`, `push_branch`, `create_pr`, `pr_facts`, `human_merge`, `spec_runner`, `prs_by_head_prefix`); `auto_tasks.notice`, `auto_tasks.TUI_HINT`, `auto_tasks.RUN_BRANCH_PREFIX`; `resolve_scope`, `Scope`, `MAX_ROUNDS`, `PaidCalls` (Task 1).
- Produces: `def advance(run: PersonalRun, ops: Ops, *, read: Read, agent: Agent, launch=launch_author, check=run_check) -> int` — executes steps as long as possible; 0 — reached `code-pr`/`done` or waiting for human, 1 — stop (`run.stop_reason` recorded and printed); after each step `save(run)`.

Steps (`run.step`):
1. `interview` → `interview(...)`; `None` → stop; otherwise `00-brief.md` = `render_brief` in `target_dir/bundle_dir`, record approval in `run_dir/approvals.jsonl` (`{"node": "brief", "how": "confirmed in conversation"}`) → `design`.
2. `design`, `decomposition` → if node file missing — `author_node`; `check_node`; `failure` → stop "edge check did not complete: …" (**RF-5**); `PASS` → next step; `FAIL` → up to `MAX_ROUNDS` cycles `resolve_scope(Scope(run_dir, target_dir, bundle_dir, wave=WAVES[kind], can_override=True, filenames=FILENAMES), findings, ...)` with recheck after `REVISED`; did not converge → stop. For `decomposition` after `PASS` — `decomposition_problems`; non-empty → stop with them.
3. `spec-pr` → guard (**RF-3**): `is_dirty` or `current_branch != base_ref` → stop before any git effects; `checkout_and_pull(base_ref)`, `switch_to(f"spec/{ws_id}-personal", base_ref)`, write `tasks.md`, `commit_paths([bundle_dir, TASKS_PATH])`, `push_branch`, `create_pr(..., label="")` → `run.spec_pr`; `human_merge(repo, pr, head)` (like `auto_tasks._merge_spec_pr` in test); ≠0 → stop "repeat dfl run"; `checkout_and_pull(base_ref)` → `code-run`.
4. `code-run` → `notice(TUI_HINT.format(ws=ws_id))`, `spec_runner(target_dir, ["run", "--all", "--no-strict", f"--spec-prefix={ws_id}-", "--integration-pr"])`; ≠0 → stop; new PR `spec-runner/run-*` → `run.code_pr` → `code-pr`.
5. `code-pr` → `pr_facts`: `MERGED` → `done` ("pipeline complete"), otherwise print "merge <url>" and 0.

- [ ] **Step 1: tests** (fake `Ops`, agent, `launch`, `check`): `test_happy_path_to_code_pr` (all steps, Ops call order, `spec_runner` arguments exactly as above); `test_resume_each_step` (parametrize: `run.step` = each step → starts from it); `test_fail_then_revised_then_pass`; `test_not_converged_stops_after_max_rounds`; `test_dirty_tree_stops_before_git_effects` (**RF-3**: no calls to `switch_to`/`commit_paths`); `test_edge_error_stops_without_resolve` (**RF-5**); `test_code_pr_merged_marks_done`.
- [ ] **Step 2:** FAIL. **Step 3:** implementation. **Step 4:** PASS.
- [ ] **Step 5:** commit `feat(personal): personal path step orchestrator`.

### Task 9: connecting to `dfl`

**Files:**
- Modify: `lite/dfl.py`
- Test: `tests/test_lite_dfl_personal.py`

**Interfaces:**
- Consumes: `new_personal_run`, `active_for`, `save`, `load` (Task 2); `advance` (Task 8); `claude_agent` (`lite/structure.py:656`); `ic.stdin_read`.
- Produces:
  - `TRACK_QUESTION = "What is this project?"`, options `("Personal — for yourself (possibly with a close circle)", "Enterprise — client, team, regulations")`.
  - `dfl run --subject '<subject>' [--track personal|enterprise]`: without `--track` — question with options (answer by number, `read_answer(quick=str.isdigit)`); `personal` → `new_personal_run` + `advance`; `enterprise` → current path unchanged.
  - `dfl run` without `--subject`: if `active_for(repo_slug)` exists — `advance` on it (**RF-4**); otherwise — current path.
  - `dfl status`: with active personal run — line `personal run <run_id>: step <step>` (+ `stop_reason`, if set).
  - Branching — in `run()` before `_step` (`lite/dfl.py:497`); entire `advance` call — under `runlog.captured(_LOG, verbosity())`, like `_loop`.

- [ ] **Step 1: tests**: `test_track_question_personal_starts_personal` (answer "1" → `advance` called, `_step` not called); `test_track_flag_skips_question`; `test_enterprise_answer_keeps_old_path`; `test_resume_personal_without_subject` (**RF-4**: there is both an enterprise run in `RUNS_ROOT` and an active personal → `advance` called, `_readable_runs` does not crash); `test_status_shows_personal_step`.
- [ ] **Step 2:** FAIL. **Step 3:** implementation. **Step 4:** `uv run pytest tests/test_lite_dfl*.py -q` → PASS.
- [ ] **Step 5:** commit `feat(dfl): personal path — project type selection and continuation`.

### Task 10: documentation and full run

**Files:**
- Modify: `README.md` (`dfl` section), `docs/superpowers/specs/2026-11-15-dfl-personal-path-design.md` (§8: Ruling 1–2 note from plan)

- [ ] **Step 1:** README: paragraph "Personal project" — first question, free-form interview, what's in the brief, what the agent does on its own, where the human merges; `--track` flag.
- [ ] **Step 2:** full set `uv run pytest -q` → green; `ruff check`; `uvx pyrefly check lite/personal lite/dfl.py lite/edge_resolve.py` → 0 errors.
- [ ] **Step 3:** commit `docs(dfl): personal path (#764)`.

Live acceptance (owner, after merging): new personal project `dfl run --subject …` → interview without enterprise questions, contradiction clarified by question, brief confirmed "yes", design and decomposition passed edge-check, spec-PR merged by agent, integration-PR — to human.
