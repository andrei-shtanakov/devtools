# dfl run: run continuation and orphan test files (#767)

Status: design, approved by owner in discussion 16.11 (text — under review).
Issue: devtools#767. Source — live sdd-runner run 14–15.11.

## 1. Why

In the live run spec-runner did TASK-001…014 on branch
`spec-runner/run-20261114-173445`. On TASK-015/016 it stopped: the
verify-tasks had `**Verifies:**` entries pointing to test files that no
implementation task creates. A repeat `dfl run` created a new branch from `main`,
work 001–014 wasn't there, and spec-runner refused
(`_refuse_rerun_of_success`). The only way out was the person manually
merging the run branch into `main`.

These are two different defects:

1. **Continuation.** A repeat launch doesn't continue the started branch.
2. **Orphan test files.** The decomposition gate sees such a file, but only issues
   a warning. The error is discovered only on execution, after three paid attempts.

## 2. Goals, non-goals, anti-goals

**Goals**
- A repeat `dfl run` after stopping mid-implementation continues the same
  run branch without a manual merge. Both paths: personal and enterprise.
- Before continuing, the owner sees which project and which branch is
  being continued and how many tasks are already done.
- A decomposition with a test file that no one creates doesn't reach
  execution: the author fixes it.

**Non-goals**
- A new `dfl` command for continuation. The owner decided that continuation
  is a normal repeat `dfl run`.
- Selecting a branch from multiple candidates interactively.
- Fixing spec-runner from this repo (neighbor repo, only issue).

**Anti-goals** (failure, even if "it works")
- Repeat silently creates a new branch and throws away done work.
- A partial integration-PR is accepted as a finished result.
- Continuing a branch that dfl doesn't know for certain belongs to this run.

## 3. Defect 1: run branch continuation

### 3.1 What is known now

- spec-runner on `--integration-pr` always creates a new
  `spec-runner/run-<time>` branch from main (`create_integration_branch`). No
  mode for continuing an existing branch.
- On non-zero code spec-runner still pushes a non-empty branch and
  opens a PR on it (`finalize_integration_branch`). So after a stop
  there's an open partial PR on the forge, and its head is the run branch.
- dfl already records this PR as new relative to `before`:
  enterprise — `state.ops["spec-run"]["failed_prs"]`
  (`governance/auto_tasks.py::_record_run_failure`); personal path —
  `run.before_prs` and `run.run_exit != 0` (`lite/personal/flow.py::_step_code_run`).
  Currently this PR is just added to `before` and ignored.

### 3.2 spec-runner (issue, not a fix)

Issue filed: spec-runner#678 (ai-prosto). Request: a way to launch
`run --all --integration-pr` on an **existing** run branch, e.g.
flag `--integration-branch=<branch>`. Expected behavior:
- branch is taken as-is (locally or from remote), no new one is created;
- tasks marked done in that branch's tasks.md are not re-executed;
  the `_refuse_rerun_of_success` refusal doesn't trigger because
  tasks.md is read from this branch;
- at the end the branch is pushed and the **already-open** PR on it is used, not
  a second one opened;
- a branch that doesn't exist — refusal with a clear reason, without forking.

The exact interface is for spec-runner to decide. dfl consumes it when it's out.

### 3.3 dfl: detection and banner

On repeat of the spec-runner launch step (both paths) dfl looks for an unfinished
run branch:
- candidate — an open `spec-runner/run-*` PR that's not in the recorded
  `before` of the previous attempt, with a recorded non-zero code for that attempt.
  One rule for both paths (shared helper): on the personal path this is
  `run.before_prs` + `run.run_exit`, on enterprise — `before` + `exit` of the
  `ops["spec-run"]` record. Not relying on `failed_prs`: between recording `exit` and
  `failed_prs` there can be an interruption. The previous attempt record is not overwritten
  because with a found candidate the runner isn't launched (`op_start` is not called);
- run branch = this PR's head; accepted only if starts with
  `spec-runner/run-`;
- more than one candidate — stop with a list, without choosing for the owner
  (from one attempt a new PR is one, so this is an anomaly, not normal);
- PR is closed — this is the person's decision to start over (which current
  stop texts also say: "close it and retry"): no continuation, normal
  launch, as now;
- previous attempt code not observed (`exit` not recorded) — previous behavior
  without changes: stop "PR may be partial, close and retry".

Reading tasks.md for the counter — through `Ops.show_file` by the PR branch ref
(remote-tracking, after `fetch` of that branch). tasks.md path — same as
the rest of the run code uses. Failed to read for any reason, including `fetch`
failure — banner without counter.

Finding the branch, dfl prints the banner (form — owner's decision):

```
▶ continuing project "<subject>" · <repo_slug>
  branch <branch> · N of M tasks done
```

- `subject` and `repo_slug` come from run state (they exist in both:
  `RunState`, `PersonalRun`).
- N of M counted from tasks.md on this branch: M — all tasks, N —
  marked done. If tasks.md not read, the line comes without a counter
  ("branch … · task counter not read"), the run doesn't stop because of this.

### 3.4 dfl: what it does after the banner

- **spec-runner can continue** (interface from 3.2 is out): dfl passes
  it the branch. The same PR is taken as the result: on code 0 it's accepted
  as the run's integration-PR, on non-zero — record and stop, as now.
- **Can't yet** (now): dfl after the banner stops and explains:
  the branch can't be continued yet, it won't create a new one to avoid
  losing work. The text — what to do manually (merge the run branch
  into main and retry `dfl run`; or close the PR to start over) and
  link to spec-runner#678. Mechanism and exit code — existing path
  stops (`ctx.stop` on personal, `_stop` on enterprise), no new code.

How dfl knows spec-runner can continue (version check, flag in
`--help` or pin) — decided by the implementer when the interface is known.
Until it's available, only the "can't" branch is built.

## 4. Defect 2: orphan test files

### 4.1 What now

`decomposition_guard._orphan_verifies_findings` finds a `verifies` element
that is not a `checked_by` target of any task. Currently this is a
non-fatal finding: `non_fatal_findings` → `warning GC-DT-GRAPH` in
gate-findings.txt (`governance/runner.py` ~4235), the run doesn't stop.
The fatal closure check (`graph_findings`) only covers files that have an owner.
An orphan stops the gate only indirectly — when a task has no executable
targets left ("observability group not derived"). If there are other targets nearby,
like DT-15/DT-16, the orphan passes.

This was made a warning for old bundles where a file has a `checked_by` target
but no `verifies`. That argument doesn't apply to an orphan: such a
file will never appear.

### 4.2 Solution (owner 16.11)

- An orphan path in `verifies` — **gate error** in `graph_findings`. This
  way it's caught on both paths: enterprise (`_step_gate`, `task_bridge.deliver`)
  and personal (`lite/personal/check.py` → `_fix_invariants` loop).
- The error text names the task, file and both fixes: give the file to an
  implementation task via `checked_by` of its scenario, or remove it from `verifies`.
- **The author fixes it immediately**, like other graph errors, without asking
  the owner: enterprise run stops at the gate and rewrites the node, personal
  path — same `_fix_invariants` loop.
- The `::` selector slice before the comparison is preserved.
- Second caller of `graph_findings` — `task_bridge.deliver`: re-delivery of an old
  bundle with an orphan will now also fail. This is correct: such a bundle
  would have failed on execution anyway. The "old bundles" argument in
  comments was about `checked_by` without `verifies` — that's not touched, comments
  about the orphan warning should be updated.
- Personal path calls `graph_findings(checks, whole)` with section "## Checks"
  in the role of behavior text. `checked_by` bindings should be parsed from it
  the same way; the personal path test from 4.3 verifies this, not an assumption.
- `non_fatal_findings` and `warning GC-DT-GRAPH` output are no longer needed;
  remove them or leave empty — decided by the implementer (less code is better).

### 4.3 Tests

- Regression on sdd-runner form: a verify-task (like DT-15/DT-16) with files in
  `verifies` that exist in no `checked_by` → `graph_findings` is not empty, text
  contains the task and path.
- File with `::test` selector whose owner is in the bundle —
  no finding.
- Personal path: orphan goes to `_fix_invariants`, not to execution.

## 5. Work order

1. Issue in spec-runner (3.2), from ai-prosto.
2. PR for defect 2 (section 4) — independent, goes first.
3. PR for defect 1 on dfl side: detection, banner, stop with explanation
   (3.3, 3.4 "can't yet").
4. After spec-runner interface is out — PR with branch passing (3.4
   "can").

No authority-root files among those affected (governance/decomposition_guard.py,
governance/auto_tasks.py, governance/runner.py, lite/personal/*). If the
implementer finds that `df_config.py` or `profiles/` are needed — a separate
small PR merged by person.

## 6. Decisions I made (verify)

- Continuation candidate — only a PR that dfl itself recorded as partial in this run;
  branches found otherwise (by prefix on forge) are not continued. Reason —
  anti-goal "don't continue a foreign branch".
- If tasks.md on the branch wasn't read, banner comes without counter, run doesn't stop.
- Multiple candidates — stop, not selecting the latest.
- Candidate — by recorded `before` and previous attempt code, not by `failed_prs`.
- Closed partial PR = person's decision to start over.
- Old bundle with an orphan on re-delivery will also fail.

## 7. Owner decisions (16.11)

- Continuation is a normal repeat `dfl run`, no separate command.
- Banner — both topic and repo, in the form from 3.3.
- Orphan in `verifies` — gate error; author fixes immediately, without asking.
- Stop on open partial PR — **always**, without threshold "at least one task done".
  Starting over — close the PR. This replaces the current "repeat will restart the runner"
  for the case of non-zero code with a partial PR; texts and tests asserting this change.
