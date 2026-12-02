# dfl run: pipeline resume and orphan test files — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** an orphan file in `verifies` stops the gate; repeating `dfl run` with an open partial integration-PR shows a project banner and stops, instead of creating a new branch.

**Architecture:** Defect 2 — move `_orphan_verifies_findings` from non-fatal to `graph_findings` (both paths and `task_bridge.deliver` get it automatically). Defect 1 — new module `governance/run_resume.py` (pure functions: candidates, task counter, texts), called by `governance/auto_tasks._spec_run` (enterprise) and `lite/personal/flow._step_code_run` (personal path).

**Tech Stack:** Python 3.12, stdlib, pytest; `uv run pytest`, `uv run ruff`, `uv run pyrefly check`.

**Spec:** `docs/superpowers/specs/2026-11-16-dfl-run-resume-design.md`

## Global Constraints

- Two PRs in devtools: PR-A = Task 1 (branch `fix/orphan-verifies-fatal`), PR-B = Tasks 2–4 (branch `feat/dfl-run-resume`). No authority-root files in the plan; if needed — stop and separate PR to human.
- Do not edit spec-runner (neighboring repo); its continuation mode — spec-runner#678, outside the plan. Currently implementing only the "spec-runner can't" branch (spec §3.4).
- Human-facing strings — in Russian, as in neighboring code; strings ≤ 88 characters.
- Stop — with existing mechanisms: `ctx.stop(...)` on the personal path, `_stop(...)` on enterprise. No new exit codes.
- Stop with open partial PR — **always**, no threshold (owner decision §7). Closed PR = start over (normal run).
- Do not rely on `failed_prs` for candidate selection (spec §3.3).

## Review Focus

1. Recorded non-zero code + partial PR that the person **closed** → normal runner restart, no banner (Task 3/4 test `..._closed_partial_pr_reruns`).
2. Previous attempt outcome not observed (`exit`/`run_exit` not recorded) — previous "may be partial" stop, no banner (existing tests must stay green).
3. PR head does not start with `spec-runner/run-` — not a candidate (Task 2 `test_candidates_ignore_foreign_head`).
4. tasks.md on the branch is not readable (fetch=False or show_file=None) — banner without counter, stop anyway (Task 2/3 tests).
5. Orphan with `::` selector (`tests/x.py::test_a`), whose file belongs to a task — not a finding (Task 1 `test_orphan_selector_of_owned_file_is_not_finding`).

---

### Task 1: orphan in `verifies` — `graph_findings` error (PR-A)

**Files:**
- Modify: `governance/decomposition_guard.py` (`_ORPHAN_VERIFIES_TARGET_MARKER` ~32, `_orphan_verifies_findings` ~614, `non_fatal_findings` ~647, `graph_findings` ~663 + docstring)
- Modify: `governance/runner.py` ~4215–4240 (`warnings = [... non_fatal_findings ...]` block and its comment)
- Modify: `governance/task_bridge.py` ~2094 (comment about non-fatal finding)
- Test: `tests/test_governance_decomposition_guard.py`, `tests/test_governance_runner.py`, `tests/test_lite_personal_check.py`

**Interfaces:**
- Produces: `graph_findings(...)` now includes orphan lines; `non_fatal_findings` removed (only consumer — runner).

- [ ] **Step 1: tests.** In `test_governance_decomposition_guard.py`:
  - `test_orphan_verifies_is_graph_finding` — bundle where a verify-task (form DT-15 sdd-runner) has two files in `verifies`: one — the `checked_by` target of a task from its closure, the second (`tests/contract/test_run_state_schema.py`) — owned by no one. `graph_findings(beh, decomp)` contains exactly one line with `"DT-15"` and `"tests/contract/test_run_state_schema.py"` and substring `"checked_by"` and `"remove"`.
  - `test_orphan_selector_of_owned_file_is_not_finding` — `verifies: tests/x.py::test_a`, `tests/x.py` — `checked_by` target of a task in the closure → `graph_findings == []`.
  - Existing tests for `non_fatal_findings` — migrate to `graph_findings` (same finding content) or delete if they specifically tested "non-fatal" behavior.
  - In `test_lite_personal_check.py`: `test_orphan_verifies_is_decomposition_problem` — `decomposition_problems(...)` on the personal path with the same form returns a problem with the orphan path.
  - In `test_governance_runner.py`: test(s) expecting `warning GC-DT-GRAPH` and gate passing — rewrite: gate stops, orphan line in gate-findings as error.
- [ ] **Step 2:** `uv run pytest tests/test_governance_decomposition_guard.py tests/test_lite_personal_check.py -q` → new tests FAIL.
- [ ] **Step 3: implementation.** In `graph_findings` add `findings.extend(_orphan_verifies_findings(tasks, bindings))` (use variables already inside the function; if `bindings` is under a different name — use that). Finding text:
  `f"{t.dt_id}: verifies {f}: file is not produced by any task — give it to an implementation task via checked_by of its scenario, or remove from verifies"`.
  Delete `_ORPHAN_VERIFIES_TARGET_MARKER` if no longer used. Delete `non_fatal_findings` and the `warnings` block in runner (along with where `warnings` are written to gate-findings). Fix docstrings/comments that call an orphan non-fatal/warning (decomposition_guard module comment ~24–32, `graph_findings` docstring, runner, task_bridge ~2094). Keep the "legacy checked_by without verifies" argument.
- [ ] **Step 4:** `uv run pytest -q -x` (full set) → PASS; `uv run ruff check . && uv run ruff format --check . && uv run pyrefly check` → clean.
- [ ] **Step 5: commit** `fix(gate): orphan in verifies — gate error, not warning (#767)`.

---

### Task 2: `governance/run_resume.py` module (PR-B)

**Files:**
- Create: `governance/run_resume.py`
- Test: `tests/test_governance_run_resume.py`

**Interfaces:**
- Consumes: `governance.task_bridge._TASK_HEAD_RE`, `_TASK_META_RE` (tasks.md format, pinned by spec-runner parser); `RUN_BRANCH_PREFIX = "spec-runner/run-"` from `governance.auto_tasks` (if import creates a cycle — move the constant to `run_resume` and re-export from `auto_tasks`).
- Produces:
  - `resume_candidates(prs: list[dict], before: list[int]) -> list[tuple[int, str]]` — `(number, headRefName)` for PRs with `state == "OPEN"`, number not in `before`, and head starting with `RUN_BRANCH_PREFIX`; sorted by number.
  - `task_progress(text: str) -> tuple[int, int] | None` — `(done, total)`: total — count of `### <ID>: ` headers, done — blocks whose FIRST meta line (`_TASK_META_RE`) has status DONE (with or without emoji, case-insensitive); `None` if no headers.
  - `read_progress(ops, target_dir: str, branch: str, tasks_rel: str) -> tuple[int, int] | None` — `ops.fetch_branch(target_dir, branch)`; False → None; then `ops.show_file(target_dir, f"origin/{branch}", tasks_rel)`; None → None; otherwise `task_progress`. Any ops exception → None.
  - `banner(subject: str, repo_slug: str, branch: str, progress: tuple[int, int] | None) -> str` — exactly:
    ```
    ▶ continuing project «{subject}» · {repo_slug}
      branch {branch} · done {done} of {total} tasks
    ```
    when `progress is None` second line: `  branch {branch} · task counter could not be read`.
  - `resume_stop(branch: str, pr: int) -> str` — exactly:
    `f"cannot continue branch {branch}: spec-runner cannot continue a started branch (spec-runner#678), and dfl does not create a new one to avoid losing work. To continue — merge PR #{pr} into main and repeat dfl run; to start over — close PR #{pr} and repeat dfl run"`
  - `several_stop(prs: list[int]) -> str` — `f"several partial run integration-PRs are open: {', '.join(f'#{n}' for n in prs)} — close the extras and repeat dfl run"`.

- [ ] **Step 1: tests** (`tests/test_governance_run_resume.py`):
  - `test_candidates_open_new_run_prs` — prs `[{number:5,state:OPEN,headRefName:"spec-runner/run-1"},{number:3,state:OPEN,headRefName:"spec-runner/run-0"}]`, before `[3]` → `[(5, "spec-runner/run-1")]`.
  - `test_candidates_skip_closed` — state `CLOSED`/`MERGED` → `[]`.
  - `test_candidates_ignore_foreign_head` — head `feature/x` → `[]`.
  - `test_task_progress_counts_done` — three blocks `### TASK-001: a` / `P1 | ✅ DONE`, `### TASK-002: b` / `P1 | DONE`, `### TASK-003: c` / `P2 | TODO   Est: 0.5d` → `(2, 3)`.
  - `test_task_progress_no_tasks` → `None` for `"# empty\n"`.
  - `test_read_progress_fetch_false_is_none`, `test_read_progress_missing_file_is_none`, `test_read_progress_reads_origin_ref` (fake ops records ref `"origin/spec-runner/run-1"` and path).
  - `test_banner_with_and_without_progress` — both forms byte-for-byte as above.
  - `test_resume_stop_names_branch_pr_and_issue` — contains branch, `#7`, `spec-runner#678`, "close PR #7".
- [ ] **Step 2:** `uv run pytest tests/test_governance_run_resume.py -q` → FAIL (no module).
- [ ] **Step 3:** implement the module (stdlib, type hints, docstrings on public functions).
- [ ] **Step 4:** same run → PASS; ruff + pyrefly clean.
- [ ] **Step 5: commit** `feat(dfl): run_resume — continuation candidate, task counter, banner (#767)`.

---

### Task 3: enterprise — `auto_tasks._spec_run` (PR-B)

**Files:**
- Modify: `governance/auto_tasks.py` (`_open_run_prs` ~171, `_spec_run` ~213)
- Test: `tests/test_governance_auto_tasks.py`

**Interfaces:**
- Consumes: everything from Task 2. `state.subject`, `state.repo_slug`, `state.target_dir`, `state.ws_id`; tasks.md path — `f"spec/{state.ws_id}-tasks.md"`.

- [ ] **Step 1: tests** (extend fake `_ChainOps` with `fetch_branch`/`show_file`, `prs_by_head_prefix` returns `headRefName`):
  - `test_spec_run_failed_attempt_with_open_partial_pr_stops_with_banner` — `state.ops["spec-run"] = {"before": [], "exit": 1}`, open PR 9 `spec-runner/run-1`, tasks.md with 14/16 done → returns `None`; runner **not** called; stdout contains banner (`done 14 of 16 tasks`); stop reason = `resume_stop("spec-runner/run-1", 9)`; `ops["spec-run"]` record not overwritten (`before`/`exit` unchanged).
  - `test_spec_run_failed_attempt_closed_partial_pr_reruns` — same state, PR 9 `CLOSED` → runner called (previous behavior).
  - `test_spec_run_two_partial_prs_stop` — two candidates → stop `several_stop([9, 10])`, runner not called, no banner.
  - `test_spec_run_banner_without_progress` — `show_file` → None: banner with "task counter could not be read", same stop.
  - Existing tests where after non-zero code with an open new PR a runner restart was expected — rewrite to stop (decision §7); "retry will restart runner" in this scenario is no longer asserted.
- [ ] **Step 2:** `uv run pytest tests/test_governance_auto_tasks.py -q` → new FAIL.
- [ ] **Step 3: implementation.** `_open_run_prs` → return raw `list[dict]` OPEN or introduce nearby `_run_prs(state, ops) -> list[dict] | None` (one forge read per step); numbers for previous logic — from it. In `_spec_run` in the `previous is not None` branch, AFTER checking `exit == 0` and "exit not recorded", if `previous.get("exit")` — a non-zero number: `cands = resume_candidates(prs, old)`; `len(cands) > 1` → `_stop(several_stop(...))`, `return None`; `len(cands) == 1` → `print(banner(...read_progress(...)))`, `_stop(resume_stop(branch, pr))`, `return None`; empty → previous path (union `before`, restart).
- [ ] **Step 4:** full set `uv run pytest -q -x` → PASS; ruff + pyrefly clean.
- [ ] **Step 5: commit** `feat(dfl): enterprise — stop with banner instead of new run branch (#767)`.

---

### Task 4: personal path — `flow._step_code_run` (PR-B)

**Files:**
- Modify: `lite/personal/flow.py` (`_open_run_prs` ~859, `_step_code_run` ~867; texts ~881, ~894)
- Test: `tests/test_lite_personal_flow.py`

**Interfaces:**
- Consumes: everything from Task 2. `run.subject`, `run.repo_slug`, `run.target_dir`; tasks.md path — `TASKS_PATH.format(ws_id=run.ws_id)` (already in flow ~632). Banner — via `say(...)`.

- [ ] **Step 1: tests** (extend `FakeOps` similarly):
  - `test_code_run_failed_attempt_with_open_partial_pr_stops_with_banner` — `run.before_prs=[]`, `run.run_exit=1`, open PR 9 `spec-runner/run-1` → step returns False, `spec_runner` not called, output with banner, `run.stop_reason == resume_stop(...)`, `run.before_prs`/`run.run_exit` unchanged.
  - `test_code_run_failed_attempt_closed_partial_pr_reruns` — PR CLOSED → runner called.
  - `test_code_run_two_partial_prs_stop` — `several_stop`.
  - Stop text at `rc != 0` (~894) no longer promises "retry will restart runner" if a new PR is open after failure: replace with "repeat dfl run — dfl will show what was done" (update test checking this text, if any). At `rc != 0` without new PR — keep previous text.
- [ ] **Step 2:** `uv run pytest tests/test_lite_personal_flow.py -q` → new FAIL.
- [ ] **Step 3: implementation** — mirrors Task 3: when `run.before_prs is not None` and `run.run_exit not in (None, 0)`, check candidates before union/restart.
- [ ] **Step 4:** full set `uv run pytest -q -x` → PASS; ruff + pyrefly clean.
- [ ] **Step 5: commit** `feat(dfl): personal path — stop with banner instead of new run branch (#767)`.

---

### After tasks

- README (section about repeating `dfl run`, if any): one sentence about the banner and "close PR — start over." Included in Task 4 commit.
- TODO.md: item `dfl-run-resume-pass-branch @blocked_by:todo://spec-runner/integration-pr-resume-branch` — passing the branch to spec-runner, when #678 ships (spec §3.4 "can").
