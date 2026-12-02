# DarkFactory config — plan 3c-3: tasks, `spec-runner run`, acceptance without merge

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** in a `test` run after `completed`, the pipeline automatically processes tasks up to a verified
PR with code. Steps: tasks-PR → `spec approve tasks` → approve-PR → `spec-runner run
--integration-pr` → acceptance of integration-PR **without merge**. Result — an open PR, verified
head, and URL in the log. Merging the PR with code remains with the colleague.

**Exact result:** `make spec-loop …` on a `test` run in `completed` status on a green
path completes with the line "Code PR ready: <URL> … merge is yours (test)" and exit code 0, without
human actions. A repeat call on the same PR head makes no paid calls and merges nothing.
`strict` does not change, except for shared debts from Task 1.

**Architecture:** new chain — module `governance/auto_tasks.py`. It is called by
`spec_loop._deliver_phase` only when `state.mode == "test"`. Each step is a journal
`run.json` operation with write-ahead (`op_start` before the effect) and idempotent retry by record and forge
facts. Spec-PRs (tasks and approve) are merged by existing `Ops.human_merge` (`human-merge.sh
--expect-head`) after waiting for required checks — same as candidate in 3c-2. Acceptance — new
mode `accept_pr.accept(..., test=NoMergeAccept(...))`: review → verdict from marker to journal →
waiting for checks → stop **before** merge. All changes are not authority-root and not harness: PR is merged by
agent without `--authority-override`.

**Tech Stack:** Python 3.12 (uv), pytest; spec-runner 5.0.0 (CLI `spec approve`, `run`).

**Spec:** `docs/superpowers/specs/2026-11-07-darkfactory-config-design.md` §5.3 p.3
(tasks and run automatically; "Acceptance without merge", review f9cd546 R1), p.5 (clone path from
target list record), p.7 ("positive result required… on the current head,
recorded in the journal"; "on `resume` on the same head, the recorded verdict is used"), §5.7.
Previous plan: `docs/superpowers/plans/2026-11-09-darkfactory-config-plan3c2-auto-waves.md`.

## Executor decisions (owner to verify)

1. **Merging spec-PR in `test`.** These are tasks-PR `spec/<ws>-tasks` and approve-PR
   `spec/<ws>-tasks-approve`; in `strict` they are merged by a human. In `test`:
   - `gh pr ready` for draft;
   - waiting for required checks (`approve_node._await_required_checks`, the same predicate
     as for finalize);
   - `Ops.human_merge(..., --expect-head)`.

   Before merging, the journal operation write-ahead writes
   `tasks_skip = "human task approval not required (test)"`, and the same phrase
   is printed. `merge-pr.sh` is not used: it requires a review-circuit approve, and reviewing
   spec-PR in `test` is not required (exploration 3c, Q3).
2. **Repo without CI checks.** An empty rollup is read as `pending` (fail-closed,
   `pr_checks.checks_state`). This means in a repo with no checks the chain (and candidate after
   Task 1) will stop after `40 × 30 s` with the named reason. Relaxing the predicate in `test` was
   not done: the spec does not name such a skip. **Owner:** either `dfl init-repo` (plan 4)
   must set up at least one check, or a named skip
   "no checks (test)" is introduced in `test`.
3. **`spec-runner run`.** Command: `spec-runner run --all --strict --spec-prefix=<ws>-
   --integration-pr`, cwd — `state.target_dir`. The code PR is the only **new** open
   PR with head `spec-runner/run-*`: the set of open such PRs is recorded write-ahead before the run.
   0 or ≥2 new — stop with named reason.
4. **Acceptance in `test` without run journal (CLI `make accept-pr`).** Same ritual without merge,
   result only in output. The journal is written by the `auto_tasks` chain, which has a run.
   The CLI target in `test` is taken from `targets.toml` (`user_targets.lookup`), not from
   `workspace.root/<repo>`.
5. **Out of scope, with reason:**
   - Criteria closure (`acceptance_provenance`: test-coordinates → 404, `login == agent`).
     It runs after merging the code PR, i.e., outside the automatic chain D3.
     Consumer `closure_gate` runs in the target CI without DarkFactory config (strict). The question
     is moved to plan 4 along with README.
   - Harness debts in one owner PR ("3c-H"):
     - `TEST_RELAXATIONS` banner lines for tasks and acceptance;
     - scope attestation text in `review-pr.sh`;
     - `act_barrier` exit code 2 vs 3 in the doc;
     - `df_config.mode_or_strict()` instead of three copies of "no file = strict";
     - act identity registry for test branches 3c-2.

## Global Constraints

- `strict` does not change: every new behavior branch is under `state.mode == "test"` (in
  `accept_pr` — under `test is not None`); strict-call signatures do not change, new
  kwargs — with default values.
- Do not touch authority-root/harness paths: `contracts/`, `governance/act_*`,
  `governance/acceptance_provenance*`, `governance/df_config*`, `governance/policy_rule*`,
  `review-pr.sh`, `merge-pr.sh`, `human-merge.sh`, `tests/test_act_*`, `tests/harness_trust*`,
  `tests/conftest*` (full list — `contracts/authority-root/v1/paths.env:202`).
- New `subprocess.run` in `governance/` — only with a literal program as the first argv element
  from `allowed_literal_programs` (`git`, `gh`, `spec-runner`); otherwise
  `tests/test_author_sandbox_invariant.py` goes red, and its contract is authority-root. After each
  task, this test is run explicitly.
- Named skip strings — verbatim, as constants:
  - `TASKS_SKIP_TEST = "human task approval not required (test)"`
    (`governance/auto_tasks.py`);
  - `ACCEPT_NO_MERGE_TEST = "PR merge with code — up to you (test)"`
    (`governance/accept_pr.py`).
- Journal operation keys — verbatim: `tasks-merge`, `tasks-approve`, `approve-merge`,
  `spec-run`, `code-accept`.
- `Ops` test doubles must accept new kwargs (CI — Linux, some tests skip locally without steward): full set —
  `PYTHONPATH=<…>/steward/src uv run pytest -q -p no:cache`.
- Ruff — `uvx ruff check` / `uvx ruff format --check`; pyrefly — as in 3c-2 (rsync to
  scratch, `--python-interpreter-path <worktree>/.venv/bin/python`).

## Review Focus

1. Repeat `make spec-loop` after a failure in the middle of the chain (between tasks-PR merge and `spec
   approve`, between `run` and PR record). Expected: resume from the first incomplete
   step, without a second PR, without a second `spec-runner run`, if the PR is already open. Tests — in Task 2
   and Task 3.
2. Colleague pushed a fix to the code PR after acceptance. Expected: repeat sees new head and
   does a new review; the old verdict is not counted. Test — in Task 4.
3. Review returned 0, but the marker has `verdict=request-changes`, there is no marker, or it is on another
   head. Expected: stop with reason, not "PR ready". Test — in Task 4.
4. Red or incomplete checks on spec-PR or candidate. Expected: stop with check
   names, without merge. Tests — in Task 1 and Task 2.
5. Two open integration-PRs (old abandoned + new). Expected: only the new one is taken
   (not from the recorded "before" set); if there are two new — stop. Test — in Task 3.

---

### Task 1: 3c-2 debts — checks before auto-merge candidate, `prev` on re-attestation, mode in `rs.load`

**Files:**
- Modify: `governance/runner.py` (`_auto_merge_candidate` ~1224, `_attest_finalize` ~1300)
- Modify: `governance/run_state.py` (`load` ~296)
- Test: `tests/test_governance_runner.py`, `tests/test_governance_run_state.py` (if file
  does not exist — test in `tests/test_governance_runner.py`)
- Test (new): `tests/test_governance_test_mode_reach.py`

**Interfaces:**
- Consumes: `approve_node._await_required_checks(state, ops, pr, head, *, kind) ->
  MergeRefusal | None`; `run_state.validate_mode(mode) -> None` (raises `ValueError`).
- Produces: nothing new for subsequent tasks.

- [ ] **Step 1: Write the failing tests**

```python
def test_test_mode_candidate_waits_checks_before_merge(...):
    # edge PASS on head, rollup [{"name": "ci", "conclusion": "FAILURE"}]
    # → ops.human_merge not called; state.status == "stopped_merge_refused";
    # stop text contains "ci"
def test_test_mode_candidate_merges_after_green_checks(...):
    # rollup SUCCESS → human_merge called exactly once with (repo, pr, head)
def test_reattest_keeps_prev_when_head_unreadable(...):
    # attestation on old head h1 (review_exit 0), finalize head changed,
    # pr_head on re-attestation raises RuntimeError
    # → state.ops[att_key]["prev"] == {"head": h1, "review_exit": 0}
def test_load_rejects_unknown_mode(tmp_path, monkeypatch):
    # run.json with "mode": "fast" → rs.load raises ValueError with "fast" in text
```

`tests/test_governance_test_mode_reach.py`:

```python
def test_test_run_creates_no_review_v1_requests():
    # act_node.creation(state_test, ops, deps(settings=ActSettings(True, False)),
    #                   act_status.TEST_LIVE_POLICY).act is None
```

This fixes the conclusion of review #721: the `review/v1` path (`act_node._finalize`, calls
to `finalize_merge_policy` without `mode`) is unreachable in `test`. No change to `governance/act_node.py`
needed.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest -q tests/test_governance_runner.py -k "waits_checks or after_green or keeps_prev" tests/test_governance_test_mode_reach.py`
Expected: FAIL (merge without checks; `prev` absent; `load` accepts "fast"). The unreachability test should pass immediately — it is a fixation test, not a TDD red.

- [ ] **Step 3: Implement**
- `_auto_merge_candidate` performs steps in order:
  1. verifies edge verdict;
  2. writes write-ahead `act_skip`;
  3. calls `an._await_required_checks(state, ops, pr, head, kind="candidate-PR")`. On
     refusal — `_stop_with_comment(state, ops, "stopped_merge_refused", <wave, PR, refusal reason>)`,
     `return False`;
  4. only after this calls `human_merge`.
- `_attest_finalize` receives `prev`. It needs to be recorded in `op_start` on first start
  (`_ensure_started(state, att_key, **fields)` with new parameter `**fields`), so that stop on
  unreadable head does not lose it. On `op_complete` `prev` stays as before.
- `rs.load` calls `validate_mode(state.mode)` after construction. Callers already catch
  `ValueError` (`act_barrier`, `console*`, `spec_loop` — verified).

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest -q tests/test_governance_runner.py tests/test_governance_test_mode_reach.py tests/test_author_sandbox_invariant.py`
Expected: PASS

- [ ] **Step 5: Commit** — `fix(runner): test-mode candidate waits required checks; keep prev attestation; validate run mode on load`

---

### Task 2: `auto_tasks` — merge tasks-PR, `spec approve`, merge approve-PR

**Files:**
- Create: `governance/auto_tasks.py`
- Modify: `governance/ops.py` — `Ops` protocol + `RealOps`: `mark_ready`, `spec_runner`
- Test (new): `tests/test_governance_auto_tasks.py`; `tests/test_governance_ops.py`

**Interfaces:**
- Consumes:
  - `task_bridge.deliver_for_run(state, ops) -> int` (idempotent; returns same PR on completed
    `tasks-deliver`);
  - `task_bridge.check_approved(target_dir, ws_id, bundle_dir)` (RuntimeError if not
    approved);
  - `task_bridge.approve_command(ws_id) -> str`;
  - `task_bridge.deliver_approve(state, ops) -> int`;
  - `approve_node._await_required_checks`;
  - `Ops.human_merge(repo, pr, sha, *, target_dir)`;
  - `Ops.checkout_and_pull(target_dir, branch)`;
  - `Ops.pr_facts(slug, pr)`.
- Produces:
  - `Ops.mark_ready(repo_slug: str, pr: int) -> bool` — `gh pr ready <pr> -R <slug>`,
    `True` on rc 0.
  - `Ops.spec_runner(target_dir: str, args: list[str]) -> int` —
    `subprocess.run(["spec-runner", *args], cwd=target_dir, check=False).returncode`.
  - `auto_tasks.TASKS_SKIP_TEST: str`.
  - `auto_tasks.run_chain(state: RunState, ops: Ops, tasks_pr: int) -> int` — 0 when code PR
    is verified; 1 — stop (reason in output). In this task the chain stops after
    `approve-merge` with `return 0`, Task 3 and Task 4 continue it.
  - `auto_tasks._merge_spec_pr(state, ops, key: str, pr: int, kind: str) -> bool`.

- [ ] **Step 1: Write the failing tests** (`tests/test_governance_auto_tasks.py`, double
  `_ChainOps` with call recording, PR facts — dicts `{"state", "isDraft", "headRefOid",
  "statusCheckRollup"}`):

```python
def test_tasks_pr_ready_checks_merge_then_pull():
    # PR draft OPEN, rollup SUCCESS → calls in order:
    # mark_ready(slug, T), human_merge(repo, T, head, target_dir=...),
    # checkout_and_pull(target_dir, base)
    # state.ops["tasks-merge"] == {"status": "completed", "pr": T, "head": head,
    #                              "tasks_skip": TASKS_SKIP_TEST}
def test_tasks_skip_written_before_merge():
    # human_merge raises → state.ops["tasks-merge"]["tasks_skip"] already written,
    # status == "started"
def test_red_checks_stop_without_merge(capsys):
    # rollup FAILURE "lint" → run_chain == 1, human_merge not called, "lint" in output
def test_already_merged_tasks_pr_is_not_merged_again():
    # facts state MERGED → neither mark_ready nor human_merge; operation completed
def test_spec_approve_runs_only_when_not_approved(monkeypatch):
    # check_approved raises → ops.spec_runner(target_dir,
    #   ["spec", "approve", "tasks", "--profile", <p>, "--spec-prefix", f"{ws}-"]);
    # check_approved passes → spec_runner not called
def test_approve_pr_merged_with_same_gate():
    # deliver_approve → A; A passes _merge_spec_pr under key "approve-merge"
def test_resume_after_crash_between_merge_and_approve():
    # tasks-merge completed, tasks-approve absent → retry starts from approve,
    # mark_ready/human_merge for T not called
def test_spec_approve_nonzero_stops(capsys):
    # spec_runner → 3 → run_chain == 1, "spec approve" and "3" in output
```

`tests/test_governance_ops.py`:

```python
def test_mark_ready_argv(fake_run):   # ["gh","pr","ready","7","-R","o/r"]
def test_spec_runner_argv_and_cwd(fake_run):  # argv[0] == "spec-runner", cwd == target_dir
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest -q tests/test_governance_auto_tasks.py tests/test_governance_ops.py -k "auto_tasks or mark_ready or spec_runner"`
Expected: FAIL — `ModuleNotFoundError: governance.auto_tasks` / `AttributeError: mark_ready`

- [ ] **Step 3: Implement**
- `run_chain` order:
  1. `_merge_spec_pr(state, ops, "tasks-merge", tasks_pr, "tasks-PR")`;
  2. `tasks-approve`:
     - `check_approved`, and on `RuntimeError` — `ops.spec_runner(target_dir,
       approve_command(ws).split()[1:])`;
     - rc ≠ 0 — stop;
     - then `deliver_approve(state, ops)` → A, number recorded in operation;
  3. `_merge_spec_pr(state, ops, "approve-merge", A, "approve-PR")`.
- `_merge_spec_pr` performs steps in order:
  1. completed operation — `True`;
  2. PR facts: `MERGED` → `op_complete` without effects;
  3. `CLOSED` → stop "PR closed without merge — resolve manually";
  4. `op_start(state, key, pr=pr, head=head, tasks_skip=TASKS_SKIP_TEST)`;
  5. if `isDraft` — `mark_ready` (`False` → stop);
  6. wait for checks;
  7. `human_merge(state.repo, pr, head, target_dir=state.target_dir)` (rc ≠ 0 → stop with
     code);
  8. `checkout_and_pull(state.target_dir, state.base_ref or "master")`;
  9. `op_complete`;
  10. print `f"{kind} #{pr} merged — {TASKS_SKIP_TEST}"`.
- Stop = print `f"spec-loop (test): {reason}"` and `return 1`. Run status stays
  `completed`: the chain runs after the run, repeat `make spec-loop` continues it.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest -q tests/test_governance_auto_tasks.py tests/test_governance_ops.py tests/test_author_sandbox_invariant.py`
Expected: PASS

- [ ] **Step 5: Commit** — `feat(auto_tasks): test-mode tasks approval chain (ready+checks+merge, spec approve)`

---

### Task 3: `spec-runner run` and wiring the chain into `spec_loop`

**Files:**
- Modify: `governance/auto_tasks.py` (step `spec-run`)
- Modify: `governance/spec_loop.py` (`_deliver_phase` ~951)
- Test: `tests/test_governance_auto_tasks.py`, `tests/test_governance_spec_loop.py`

**Interfaces:**
- Consumes: `Ops.spec_runner` (Task 2); `Ops.prs_by_head_prefix(slug, prefix) -> list[dict]`
  (`number`, `headRefName`, `state`).
- Produces: `auto_tasks._spec_run(state, ops) -> int | None` — integration-PR number or
  `None` (stop printed). `run_chain` after `approve-merge` calls it.

- [ ] **Step 1: Write the failing tests**

```python
def test_spec_run_argv_and_new_pr_found():
    # prs_by_head_prefix before run: [{"number": 5, "state": "OPEN", ...}],
    # after — [5 OPEN, 9 OPEN] → spec_runner called with
    # ["run", "--all", "--strict", f"--spec-prefix={ws}-", "--integration-pr"];
    # state.ops["spec-run"] == {"status": "completed", "before": [5], "pr": 9, "exit": 0}
def test_spec_run_two_new_prs_stop(capsys):   # after — 5, 9, 10 → None, "9" and "10" in output
def test_spec_run_no_new_pr_stop(capsys):     # exit 0, no new → None, reason about PR
def test_spec_run_nonzero_exit_stop(capsys):  # exit 2 → None, "2" in output, PR not searched
def test_spec_run_resume_with_pr_does_not_rerun():
    # spec-run started with before=[5], forge already has 9 OPEN → spec_runner NOT called,
    # operation completed with pr 9
def test_spec_run_completed_is_noop():  # completed → no ops calls at all
```

`tests/test_governance_spec_loop.py`:

```python
def test_deliver_phase_test_mode_runs_chain(monkeypatch):
    # state.mode == "test", deliver_for_run → 11 → auto_tasks.run_chain(state, ops, 11)
    # called; _APPROVE_HINT not printed
def test_deliver_phase_strict_unchanged(monkeypatch, capsys):
    # strict → run_chain not called, approve hint printed, rc 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest -q tests/test_governance_auto_tasks.py -k spec_run tests/test_governance_spec_loop.py -k deliver_phase`
Expected: FAIL

- [ ] **Step 3: Implement**
- `_spec_run` by record:
  1. `completed` → `pr`;
  2. `new`:
     - `before` = numbers of `OPEN` with prefix `spec-runner/run-`;
     - `op_start(state, "spec-run", before=before)`;
     - run `spec-runner run`;
  3. `started`: if new open PR already exists — no run, otherwise run;
  4. after run: rc ≠ 0 → stop with code;
  5. new = open − `before`: exactly one → `op_complete(..., pr=n, exit=rc)`, otherwise
     stop with list.
- `_deliver_phase`: after `deliver_for_run` when `state.mode == "test"` —
  `return auto_tasks.run_chain(state, ops, pr)` (the "tasks spec delivered" line stays),
  `strict` branch unchanged.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest -q tests/test_governance_auto_tasks.py tests/test_governance_spec_loop.py tests/test_author_sandbox_invariant.py`
Expected: PASS

- [ ] **Step 5: Commit** — `feat(auto_tasks): spec-runner run with integration PR; wire chain into spec-loop (test)`

---

### Task 4: acceptance without merge (`accept_pr` test) and last chain step

**Files:**
- Modify: `governance/accept_pr.py` (`accept`, `_accept_on_head`, `main`)
- Modify: `governance/auto_tasks.py` (step `code-accept`)
- Test: `tests/test_governance_accept_pr.py`, `tests/test_governance_auto_tasks.py`

**Interfaces:**
- Consumes:
  - `review_verdict.parse_marker(body) -> ReviewVerdict | None`;
  - `review_verdict.record_review(state, key, v)`;
  - `review_verdict.positive_on(state, key, head) -> bool`;
  - `Ops.latest_review_body(slug, pr)`;
  - `Ops.review(repo, pr, *, target_dir)`;
  - `user_targets.lookup(repo) -> UserTarget | None` (`.path`, `.repo_url`).
- Produces:
  - `accept_pr.ACCEPT_NO_MERGE_TEST: str`.
  - `@dataclass(frozen=True) class NoMergeAccept` with fields:
    - `known_positive: Callable[[str], bool]` — whether approve on this head is recorded;
    - `record_verdict: Callable[[ReviewVerdict], None]`;
    - `record_result: Callable[[dict], None]`.
  - `accept(..., test: NoMergeAccept | None = None) -> int` — in test 0 means "PR verified,
    not merged".
  - `auto_tasks._accept_code(state, ops, pr) -> int`.

- [ ] **Step 1: Write the failing tests** (`tests/test_governance_accept_pr.py`, double
  `_Ops` extended with `latest_review_body`; review in test — `review(repo, pr,
  target_dir=…)`):

```python
def test_test_accept_stops_before_merge(capsys):
    # review 0, body with marker verdict=approve on head0, rollup SUCCESS, MERGEABLE
    # → accept(..., test=t) == 0; ops.merge NOT called; t.record_result received
    # {"pr": 7, "url": "https://github.com/o/r/pull/7", "head": head0,
    #  "checks": "green", "merged": False};
    # ACCEPT_NO_MERGE_TEST and URL in output
def test_test_accept_request_changes_marker_stops(capsys):
    # review 0, marker verdict=request-changes → 1, record_result not called
def test_test_accept_marker_on_other_head_stops():   # head in marker ≠ head0 → 1
def test_test_accept_no_marker_stops():               # body without marker → 1
def test_test_accept_known_verdict_skips_review():
    # t.known_positive(head0) → True → ops.review not called, merge not called, 0
def test_test_accept_red_checks_stop():               # FAILURE → 1, record_result not called
def test_strict_accept_unchanged_merges():            # test=None → ops.merge called as before
def test_main_test_mode_target_from_user_targets(monkeypatch, tmp_path):
    # config mode test, user_targets.lookup("r") → UserTarget(path=tmp_path/"r", ...)
    # → accept called with target_dir == str(tmp_path/"r") and test is not None
```

`tests/test_governance_auto_tasks.py`:

```python
def test_code_accept_records_verdict_and_result():
    # state.ops["code-accept"]["verdict"]["head"] == head0;
    # state.ops["code-accept"]["result"]["url"] == URL; status completed; run_chain == 0
def test_code_accept_same_head_no_paid_call():
    # completed on head0, current head is head0 → review not called; print URL; 0
def test_code_accept_new_head_reviews_again():
    # completed on h0, current head is h1 → operation reopened, review called on h1
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest -q tests/test_governance_accept_pr.py -k "test_accept or main_test_mode" tests/test_governance_auto_tasks.py -k code_accept`
Expected: FAIL

- [ ] **Step 3: Implement**
- In `_accept_on_head` when `test is not None`:
  1. if `known_positive(head0)` — skip review;
  2. otherwise `ops.review(repo, pr, target_dir=target_dir)` (rc ≠ 0 — as before);
  3. `parse_marker(ops.latest_review_body(slug, pr))`: not `approve` or not on `head0` —
     stop with named reason; otherwise `record_verdict`;
  4. waiting for checks and mergeability, head and base pins — same as `strict`;
  5. instead of `ops.merge` — `record_result({...})`, print
     `f"accept-pr (test): {url} — head {head0[:7]} verified, checks green; "
     f"{ACCEPT_NO_MERGE_TEST}"`, `return 0`.
- URL — `f"https://github.com/{repo_slug}/pull/{pr}"`.
- Harness and authority-root guards stay in both modes.
- `main`: when config mode is `test` (same method as `spec_loop._config_mode`) target is
  `user_targets.lookup(args.repo)`:
  - no record — rc 2 with registration command (`python -m governance.user_targets add
    <directory>`);
  - `test=NoMergeAccept(lambda _h: False, lambda _v: None, lambda _r: None)` — without journal,
    executor decision #4.
- `_accept_code` (key `code-accept`):
  1. current PR head (`pr_facts`);
  2. completed with `result.head == head` → print same result without calls, `return 0`;
  3. completed on another head → `op_start` anew (previous `result` → `prev`);
  4. `accept(state.repo, state.repo_slug, pr, ops, state.target_dir, test=NoMergeAccept(
     known_positive=lambda h: positive_on(state, "code-accept", h),
     record_verdict=lambda v: record_review(state, "code-accept", v),
     record_result=lambda r: op_complete(state, "code-accept", result=r, …)))`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest -q tests/test_governance_accept_pr.py tests/test_governance_auto_tasks.py tests/test_governance_review_verdict.py tests/test_author_sandbox_invariant.py`
Expected: PASS

- [ ] **Step 5: Commit** — `feat(accept_pr): test-mode acceptance without merge; chain records verified code PR`

---

## After tasks

- Full set with steward. Expected worktree-only failures: `test_runner_z14_*`,
  `test_create_call_dir_for_devtools_itself_as_target`.
- PR in devtools, review: `review-pr.sh --dry-run --write-verdict`, then `--use-verdict`.
  Merge — `merge-pr.sh --squash --delete-branch --expect-head <sha> --expect-base <base SHA>`
  by agent. If the diff unexpectedly touched authority-root — stop and investigate, do not apply the
  override flag by default.
- Harness debts and owner decisions — in report to user; plan "3c-H" is written on their
  "yes".
