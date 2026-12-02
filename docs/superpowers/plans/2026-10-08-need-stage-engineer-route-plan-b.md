# Engineer route for Need stage — implementation plan, part B (integration)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** on top of part A (`2026-10-08-need-stage-engineer-route-plan-a.md`) — customer
`--brief-only`, engineer-preflight, engineer-stage of the runner, E1 check, wrappers
`brief-propose`/`brief-approve`, brief-PR verification in `human-merge.sh`, smoke and TODO.

**Architecture:** spec-loop receives flags and preflight (before run-id); runner — engineer-
branch of Need stage (write-ahead id, re-check before each neighbor call and before
publication, recovery only via `status`); E1 verifies the source layer against
`upstream_blob`; wrappers `governance/brief_tools.py` hold no ledger —
recovered by reading the forge.

**Tech Stack:** same as in part A.

**Spec:** `docs/superpowers/specs/2026-09-15-need-stage-design.md`, revision 7, **§11**.

**Verified by execution.** Tasks 7–14 were executed in a disposable worktree on top of
verified part A (tip `724ea12`); the code and tests below were inserted by a generator from
verified commits (`c4e97a3` … `8654c34`), already including review fixes for part B
(rounds 1–3: B1–B5 and B5 finalization). Each task was run with its own tests
and mutation verification of key conditions; full set — see execution log
(`_cowork_output/2026-10-08-e2-engineer-route/plan-exec/LOG.md`, dev-only), patches there too.
Run the full set with group `governance` (`GOVERNANCE_REQUIRED=1`).

## Global Constraints

All constraints from part A apply, plus:

- Engineer evidence — forge facts only; from `run.json` only `approval_pr` (act address)
  and `upstream_blob` (reference bytes of the copy) participate in the decision (§11.1.2).
- Engineer re-check (`_engineer_guard`) — before EACH neighbor call and before
  irreversible brief publication; after `completed_at` the policy is not re-checked
  (§11.10 Q2), source-layer bytes are (E1).
- "Orphan" rule (`session_id is None`) — customer only: engineer stopped by re-check
  before the first `start` — continue.
- `brief_tools` CLI codes: 0 — result available; 1 — refused; 2 — fact not established
  (retry); 3 — request check failed (`check-merge`).
- `create_pr` accepts optional keyword `base` (backward compatible).

## Review Focus

- **Policy changed DURING brief render** (between `brief` and `os.replace`):
  no publication — Task 9, `test_policy_change_during_render_blocks_publication`.
- **Consistent local tampering** (`upstream.md`, `upstream_blob` and `approval` report
  rewritten together): stop on copy verification against forge act — Task 9,
  `test_consistent_local_tamper_cannot_pass`.
- **During `approve` a new policy version and its confirmation appeared**: both
  "before" and "after" pass, versions differ — refused — Task 12,
  `test_policy_switch_to_reconfirmed_version_during_approve`.
- **Found brief-PR with same form but about a different run** (`run_id`, `ws_id`,
  pin — not a version): refused, not "result already exists" — Task 11,
  `test_found_pr_with_foreign_content_refuses`.
- **Two concurrent `start` calls with the same id at the neighbor** without our lock: live measurement
  (`discovery@94c88cc`) — same upstream: `[20, 20]`, `[1, 20]`, `[20, 20]`; different
  upstream (each signed with its own `stamp`): `[20, 20]`, `[1, 20]`, `[1, 20]` — both sessions
  "created" in some runs; recorded as xfail-smoke T52, awaiting discovery#63 p.3 —
  Task 14. Our run lock (part A) excludes this case within devtools.
- **brief-PR branch moved between check and PR creation** (same set of paths, different
  commit): not "success" — Task 11, `test_branch_moved_between_check_and_pr_is_not_success`;
  merge script merges only the verified SHA — Task 13.

---

## File Structure (part B)

| File | Responsibility |
|---|---|
| `governance/interview.py` | `brief_only`, `UPSTREAM_NAME`/`UPSTREAM_REL`, `engineer_session_id`, `EngineerIntake` |
| `governance/brief_input.py` | `check_customer_upstream(path, data)` — single implementation for E1 and preflight |
| `governance/spec_loop.py` | `--brief-only`, `--approval-pr`, `engineer_preflight`, `brief_ready` in output |
| `governance/runner.py` | `brief_ready`, durable copy, engineer stage, `_LOCK_FD`, E1 check |
| `governance/ops.py` | `create_pr(..., base=None)` |
| `governance/brief_tools.py` | `propose`, `approve`, `check_merge`, CLI |
| `human-merge.sh` | branch `brief/*` → `brief_tools check-merge` |
| `Makefile` | `brief-propose`, `brief-approve` |
| `TODO.md`, `CLAUDE.md` | items Q3–Q5, discovery#63; `human-merge.sh` line |
| `tests/test_brief_tools.py`, `tests/test_engineer_route_smoke.py` | new |
| `tests/fixtures/discovery_approval/engineer-brief.md` | engineer brief passing E1 alongside signed upstream |

---

### Task 7: Customer `--brief-only` → terminal `brief_ready`

**Files:**
- Modify: `governance/interview.py`, `governance/spec_loop.py`, `governance/runner.py`
- Test: `tests/test_governance_runner.py`, `tests/test_governance_spec_loop.py`

**Interfaces:**
- Produces: `InterviewSpec.brief_only: bool = False`; status `"brief_ready"`;
  `interview.brief_blob`; `runner._interview_complete(state, spec, final, source, **result)`;
  `spec_loop._brief_ready(state) -> int` (prints `make brief-propose RUN=…`, code 0).

- [ ] **Step 1: Tests** (T5–T11; first transition to `brief_ready` after resume; repeat without
effects across the entire `run_dir` tree; failure — in `run_state.save` when writing status):

```diff
diff --git a/tests/test_governance_runner.py b/tests/test_governance_runner.py
index 12a8caa..a7c0c76 100644
--- a/tests/test_governance_runner.py
+++ b/tests/test_governance_runner.py
@@ -9401,3 +9401,95 @@ def test_verify_holds_child_lock_through_s8(  # review of part A, A2
     child = locked_runner.verify(parent_id, ops, "r-s8-lockc")
     assert seen == ["tried", "busy"]  # concurrent process did not enter S8 of the child
     assert child.status == "completed"
+
+
+# --- §11.2: customer --brief-only → terminal brief_ready (Task 7, part B) ---
+
+
+def _brief_only_ops(extra: list | None = None) -> FakeOps:
+    return FakeOps(
+        discovery=[
+            ("start", _reply(20)),
+            ("status", _reply(0)),
+            ("brief", _reply(0)),
+            *(extra or []),
+        ],
+        brief_text=_need_brief_text(),
+    )
+
+
+def _run_tree(run_id: str) -> dict[str, bytes]:
+    root = rs.run_dir(run_id)
+    return {str(p): p.read_bytes() for p in root.rglob("*") if p.is_file()}
+
+
+_GIT_CALLS = ("is_dirty", "ensure_branch", "switch_to", "checkout_and_pull")
+
+
+def test_brief_only_publication_ends_in_brief_ready(tmp_path, runs_root) -> None:  # T7
+    ops = _brief_only_ops()
+    locked_runner.start(
+        **_start_kwargs(tmp_path, "r-bo", ops),
+        interview_spec=_need_spec(brief_only=True),
+    )
+    state = locked_runner.resume("r-bo", ops)
+    assert state.status == "brief_ready"
+    assert state.interview["completed_at"] and state.interview["brief_blob"]
+    assert state.brief is not None and state.branch == ""
+    assert not any(c[0] in _GIT_CALLS for c in ops.calls)
+    assert rs.load("r-bo").status == "brief_ready"
+
+
+def test_brief_ready_resume_has_no_effects(tmp_path, runs_root) -> None:  # T8
+    ops = _brief_only_ops()
+    locked_runner.start(
+        **_start_kwargs(tmp_path, "r-bo2", ops),
+        interview_spec=_need_spec(brief_only=True),
+    )
+    locked_runner.resume("r-bo2", ops)
+    tree = _run_tree("r-bo2")
+    before = (len(ops.calls), len(ops.discovery_calls))
+    again = locked_runner.resume("r-bo2", ops)
+    assert again.status == "brief_ready"
+    assert _run_tree("r-bo2") == tree
+    assert (len(ops.calls), len(ops.discovery_calls)) == before
+
+
+def test_crash_before_brief_ready_write_recovers_to_brief_ready(  # T9
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    ops = _brief_only_ops(extra=[("brief", _reply(0))])
+    locked_runner.start(
+        **_start_kwargs(tmp_path, "r-bo3", ops),
+        interview_spec=_need_spec(brief_only=True),
+    )
+    real_save = rs.save
+
+    def die_on_brief_ready(state):
+        if state.status == "brief_ready":
+            raise SystemExit("crash")
+        real_save(state)
+
+    monkeypatch.setattr(rs, "save", die_on_brief_ready)
+    with pytest.raises(SystemExit):
+        locked_runner.resume("r-bo3", ops)
+    monkeypatch.setattr(rs, "save", real_save)
+    persisted = rs.load("r-bo3")
+    assert persisted.ops["interview-brief"]["status"] == "started"
+    assert persisted.interview["completed_at"] is None
+    assert (rs.run_dir("r-bo3") / "brief-input/00-discovery/brief.md").exists()
+    state = locked_runner.resume("r-bo3", ops)
+    assert state.status == "brief_ready"
+    assert state.ops["interview-brief"].get("reconciled") is True
+
+
+def test_customer_without_brief_only_still_goes_to_s1(
+    tmp_path, runs_root
+) -> None:  # T10
+    ops = _brief_only_ops()
+    locked_runner.start(
+        **_start_kwargs(tmp_path, "r-nobo", ops), interview_spec=_need_spec()
+    )
+    state = locked_runner.resume("r-nobo", ops)
+    assert state.status != "brief_ready"
+    assert any(c[0] in _GIT_CALLS for c in ops.calls)
```

```diff
diff --git a/tests/test_governance_spec_loop.py b/tests/test_governance_spec_loop.py
index 3bac3cc..1b9ab4f 100644
--- a/tests/test_governance_spec_loop.py
+++ b/tests/test_governance_spec_loop.py
@@ -1629,3 +1629,95 @@ def test_wave_recovery_locks_before_reading_or_writing_ledger(
         assert spec_loop.main(["--subject", "Fleet Inbox", "--repo", "alpha"]) == 1
     assert rs.all_run_ids() == []  # ledger not written outside the lock
     assert "another process" in capsys.readouterr().out
+
+
+# --- §11.2: --brief-only (Task 7, part B) ---
+
+
+@pytest.mark.parametrize(
+    ("argv", "needle"),
+    [
+        (["--subject", "s", "--repo", "alpha", "--brief-only"], "--need"),
+        (_need("--brief-only", "--session", "s-1"), "--brief-only"),
+        (_need("--brief-only", "--brief", "x.md"), "--brief"),
+        (
+            [
+                "--subject",
+                "s",
+                "--repo",
+                "alpha",
+                "--need",
+                "--frame",
+                "engineer",
+                "--stakeholder",
+                "r",
+                "--brief-only",
+            ],
+            "--brief-only",
+        ),
+    ],
+    ids=["without-need", "with-session", "with-brief", "engineer"],
+)
+def test_brief_only_invalid_combinations_refuse_before_run(  # T5
+    runs_root, tmp_path, monkeypatch, capsys, argv, needle
+) -> None:
+    env = _LoopEnv(monkeypatch, tmp_path)
+    assert spec_loop.main(argv) == 1
+    assert env.calls == [] and rs.all_run_ids() == []
+    assert needle in capsys.readouterr().out
+
+
+def test_brief_only_customer_starts_with_flag(  # T5 twin
+    runs_root, tmp_path, monkeypatch
+) -> None:
+    env = _LoopEnv(monkeypatch, tmp_path)
+    assert spec_loop.main(_need("--brief-only")) == 0
+    assert env.calls[0][1]["interview_spec"].brief_only is True
+
+
+def test_repeat_with_other_brief_only_refuses(  # T6
+    runs_root, tmp_path, monkeypatch, capsys
+) -> None:
+    env = _LoopEnv(monkeypatch, tmp_path)
+    _make_need_run(env)  # run started without --brief-only
+    before = (rs.run_dir("r-a") / "run.json").read_bytes()
+    assert spec_loop.main(_need("--brief-only")) == 1
+    assert "brief_only" in capsys.readouterr().out
+    assert env.calls == []
+    assert (rs.run_dir("r-a") / "run.json").read_bytes() == before
+
+
+def test_new_run_allowed_next_to_brief_ready(  # T11
+    runs_root, tmp_path, monkeypatch
+) -> None:
+    env = _LoopEnv(monkeypatch, tmp_path)
+    _make_need_run(env, status="brief_ready")
+    assert spec_loop.main(_need("--new-run", "--ws-id", "ws-eng")) == 0
+    assert env.calls[0][0] == "start" and env.calls[0][1]["ws_id"] == "ws-eng"
+
+
+def test_brief_ready_on_entry_prints_next_step_without_resume(
+    runs_root, tmp_path, monkeypatch, capsys
+) -> None:
+    env = _LoopEnv(monkeypatch, tmp_path)
+    st = _make_need_run(env, status="brief_ready")
+    st.interview["brief_only"] = True
+    rs.save(st)
+    assert spec_loop.main(_need("--brief-only")) == 0
+    assert env.calls == []
+    assert "make brief-propose RUN=r-a" in capsys.readouterr().out
+
+
+def test_first_transition_to_brief_ready_prints_next_step(  # P14
+    runs_root, tmp_path, monkeypatch, capsys
+) -> None:
+    env = _LoopEnv(monkeypatch, tmp_path)
+    st = _make_need_run(env)
+    st.interview["brief_only"] = True
+    rs.save(st)
+    done = rs.load("r-a")
+    done.status = "brief_ready"
+    env.resume_result = done
+    assert spec_loop.main(_need("--brief-only")) == 0
+    assert [c[0] for c in env.calls] == ["resume"]
+    assert "make brief-propose RUN=r-a" in capsys.readouterr().out
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

```diff
diff --git a/governance/interview.py b/governance/interview.py
index e8bf452..66ee931 100644
--- a/governance/interview.py
+++ b/governance/interview.py
@@ -99,6 +99,8 @@ class InterviewSpec:
     target: str
     traces_to: str | None
     upstream_blob: str | None
+    #: customer `--brief-only` (§11.2): after brief — terminal `brief_ready`.
+    brief_only: bool = False
 
     def as_state(self) -> dict:
         return {
@@ -108,6 +110,7 @@ class InterviewSpec:
             "target": self.target,
             "traces_to": self.traces_to,
             "upstream_blob": self.upstream_blob,
+            "brief_only": self.brief_only,
             "brief_rel": BRIEF_REL,
             "started_at": datetime.now(UTC).isoformat(timespec="seconds"),
             "completed_at": None,
@@ -121,6 +124,7 @@ class InterviewSpec:
             target=st["target"],
             traces_to=st.get("traces_to"),
             upstream_blob=st.get("upstream_blob"),
+            brief_only=bool(st.get("brief_only", False)),
         )
```

```diff
diff --git a/governance/spec_loop.py b/governance/spec_loop.py
index 05ade23..3e59c82 100644
--- a/governance/spec_loop.py
+++ b/governance/spec_loop.py
@@ -267,7 +267,7 @@ def _origin_url(target_dir: str | Path) -> str:
     return out.stdout.strip()
 
 
-NEED_ONLY = ("frame", "stakeholder", "traces_to", "session", "new_run")
+NEED_ONLY = ("frame", "stakeholder", "traces_to", "session", "new_run", "brief_only")
 STAKEHOLDER_RULE = (
     "Need stage is launched only with a real stakeholder — "
     "specify --stakeholder <role> (declaration, not a check); without "
@@ -300,10 +300,22 @@ def build_interview_spec(args, repo_slug: str) -> iv.InterviewSpec | None:
         raise SpecLoopError("--new-run is mutually exclusive with --run-id and --session")
     if args.new_run and not args.ws_id:
         raise SpecLoopError("--new-run requires --ws-id <fresh-id>")
+    if args.brief_only and (args.frame != "customer" or args.session):
+        raise SpecLoopError(
+            "--brief-only is only valid with --need --frame customer and without "
+            "--session (§11.2)"
+        )
     if args.frame == "customer":
         if args.traces_to:
             raise SpecLoopError("customer frame does not accept --traces-to")
-        return iv.InterviewSpec("customer", args.stakeholder, repo_slug, None, None)
+        return iv.InterviewSpec(
+            "customer",
+            args.stakeholder,
+            repo_slug,
+            None,
+            None,
+            brief_only=bool(args.brief_only),
+        )
     if not args.traces_to:
         raise SpecLoopError(
             "engineer frame requires --traces-to <approved customer-brief>"
@@ -809,8 +821,19 @@ def _report_state(state: rs.RunState) -> int:
     return 1
 
 
+def _brief_ready(state: rs.RunState) -> int:
+    """`brief_ready` (§11.2): terminal; print next step, exit code 0."""
+    print(
+        "spec-loop: brief ready (brief_ready) — next step: "
+        f"make brief-propose RUN={state.run_id}"
+    )
+    return 0
+
+
 def _dispatch(state: rs.RunState, ops, lock: run_lock.RunLock) -> int:
     """Action based on the actual status of the found run."""
+    if state.status == "brief_ready":
+        return _brief_ready(state)
     if state.status == "waiting_human_merge":
         after = runner.resume(state.run_id, ops, lock=lock)
         if after.status == "waiting_human_merge":
@@ -828,6 +851,8 @@ def _dispatch(state: rs.RunState, ops, lock: run_lock.RunLock) -> int:
             # whether the call reached runner.
             return _report_interview_stop(state)
         after = runner.resume(state.run_id, ops, lock=lock)
+        if after.status == "brief_ready":
+            return _brief_ready(after)
         if after.status == "waiting_interview":
             return 0
         if after.status == "stopped_interview":
@@ -865,6 +890,11 @@ def main(argv: list[str] | None = None) -> int:
     )
     parser.add_argument("--traces-to", help="approved customer-brief for engineer")
     parser.add_argument("--session", help="recovery: attach discovery session")
+    parser.add_argument(
+        "--brief-only",
+        action="store_true",
+        help="customer: after brief — terminal brief_ready, without S1 (§11.2)",
+    )
     parser.add_argument(
         "--new-run",
         action="store_true",
@@ -978,7 +1008,8 @@ def main(argv: list[str] | None = None) -> int:
             past_s1 = [
                 st
                 for st in matches
-                if st.status not in ("waiting_interview", "stopped_interview")
+                if st.status
+                not in ("waiting_interview", "stopped_interview", "brief_ready")
             ]
             if past_s1:
                 raise SpecLoopError(
@@ -1081,16 +1112,23 @@ def main(argv: list[str] | None = None) -> int:
                     "--new-run --ws-id <fresh-id>"
                 )
             recorded = iv.InterviewSpec.from_state(state.interview)
-            if (recorded.frame, recorded.stakeholder_role, recorded.traces_to) != (
+            if (
+                recorded.frame,
+                recorded.stakeholder_role,
+                recorded.traces_to,
+                recorded.brief_only,
+            ) != (
                 interview_spec.frame,
                 interview_spec.stakeholder_role,
                 interview_spec.traces_to,
+                interview_spec.brief_only,
             ):
                 raise SpecLoopError(
                     "interview coordinates are fixed by start "
                     f"(frame={recorded.frame}, "
                     f"stakeholder={recorded.stakeholder_role!r}, "
-                    f"traces_to={recorded.traces_to!r}) — to change: "
+                    f"traces_to={recorded.traces_to!r}, "
+                    f"brief_only={recorded.brief_only}) — to change: "
                     "--new-run --ws-id"
                 )
 
@@ -1210,6 +1248,8 @@ def main(argv: list[str] | None = None) -> int:
         if started.status == "waiting_human_merge":
             print(_pause_message(started))
             return 0
+        if started.status == "brief_ready":
+            return _brief_ready(started)
         if started.status == "completed":
             return _deliver_phase(started, ops)
         if started.status == "stopped_interview":
```

```diff
diff --git a/governance/runner.py b/governance/runner.py
index 93e423c..0b4c0bd 100644
--- a/governance/runner.py
+++ b/governance/runner.py
@@ -83,7 +83,7 @@ from governance.run_state import (
     validate_merge_authority,
 )
 from governance.spec_runner_contract import target_selector_policy
-from governance.stale_adapter import blob_sha1
+from governance.stale_adapter import blob_sha1, blob_sha1_bytes
 
 _ROLLUP_GREEN = {"SUCCESS", "NEUTRAL", "SKIPPED"}
 
@@ -891,6 +891,9 @@ def resume(run_id: str, ops: Ops, *, lock: rl.RunLock) -> RunState:
     """
     rl.require(lock, run_id)
     state = load(run_id)
+    if state.status == "brief_ready":
+        # Terminal (§11.2): no steps, no neighbor, no records.
+        return state
     if state.status == "merged_unverified":
         raise ValueError(
             f"run {run_id!r} — merged_unverified permanently; create "
@@ -1784,9 +1787,7 @@ def _interview_publish(
     _interview_of(state)["completed_at"] = datetime.now(UTC).isoformat(
         timespec="seconds"
     )
-    state.status = "running"
-    op_complete(state, INTERVIEW_BRIEF, brief_blob=dict(source.source_blobs))
-    return True
+    return _interview_complete(state, spec, final, source)
 
 
 def _interview_reconcile_published(
@@ -1839,11 +1840,29 @@ def _interview_reconcile_published(
     _interview_of(state)["completed_at"] = datetime.now(UTC).isoformat(
         timespec="seconds"
     )
-    state.status = "running"
-    op_complete(
-        state, INTERVIEW_BRIEF, brief_blob=dict(source.source_blobs), reconciled=True
-    )
-    return True
+    return _interview_complete(state, spec, final, source, reconciled=True)
+
+
+def _interview_complete(
+    state: RunState,
+    spec: iv.InterviewSpec,
+    final: Path,
+    source: brief_input.BriefSource,
+    **result: object,
+) -> bool:
+    """Brief publication complete: S1 or terminal `brief_ready` (§11.2).
+
+    Status and `op_complete` are written in ONE `run.json` record: death before it
+    leaves `interview-brief` in `started` with durable `brief.md` — repeat
+    goes via §5.5 reconciliation and arrives here again.
+    """
+    if spec.brief_only:
+        _interview_of(state)["brief_blob"] = blob_sha1_bytes(final.read_bytes())
+        state.status = "brief_ready"
+    else:
+        state.status = "running"
+    op_complete(state, INTERVIEW_BRIEF, brief_blob=dict(source.source_blobs), **result)
+    return not spec.brief_only
 
 
 def attach_session(
@@ -3854,6 +3873,8 @@ def _print_status(state: RunState) -> None:
     print(f"pr:            {state.pr if state.pr is not None else '-'}")
     if state.remediated_by:
         print(f"remediated_by: {state.remediated_by}")
+    if state.status == "brief_ready":
+        print(f"next:          make brief-propose RUN={state.run_id}")
     print("ops:")
     for key in sorted(state.ops):
         op = state.ops[key]
```

- [ ] **Step 4: Run — PASS** — `uv run --frozen --group governance pytest tests/test_governance_runner.py tests/test_governance_spec_loop.py -q -k "brief_only or brief_ready or need_preflight"`; mutations: transition on publication, preflight combinations, `--new-run` alongside `brief_ready` — caught; explicit terminal in `resume` — equivalent mutant (without it `advance` still executes no steps outside `running`), left as a guard (verified).

- [ ] **Step 5: Commit** — `feat(need): customer --brief-only → terminal brief_ready (§11.2)`.

---

### Task 8: Engineer-preflight in spec-loop

**Files:**
- Modify: `governance/interview.py`, `governance/brief_input.py`, `governance/spec_loop.py`,
  `governance/runner.py` (`start(..., engineer_intake=…)`, `_write_engineer_upstream`)
- Test: `tests/test_governance_spec_loop.py`, `tests/test_governance_runner.py`

**Interfaces:**
- Consumes: part A — `brief_provenance.read_act/check_operator_brief/check_policy`,
  `Act.as_record()`, `tests/forge_fake.consistent_world`.
- Produces: `iv.UPSTREAM_NAME = "upstream.md"`, `iv.UPSTREAM_REL`,
  `iv.engineer_session_id(run_id)`, `iv.EngineerIntake(buffer, blob, approval,
  approval_pr, source_path)`; `brief_input.check_customer_upstream(path, data)`;
  `spec_loop.engineer_preflight(path, approval_pr, repo_slug, ops) -> EngineerIntake`;
  `runner.start(..., engineer_intake: iv.EngineerIntake | None = None, …)`.

- [ ] **Step 1: Tests** (T12, T13; T14–T22, T25–T27, T31 — via FULL input `spec_loop.main`
over all sets from `tests/provenance_cases.py` of part A (Task 4): a new defect form there
is automatically checked here too; each case — refusal with code 1 before run-id, no calls,
reason in output; counterpart — consistent world, code 0 (T17 — exact mirror of merge);
T21a/T21b — common `DEFECTS` set; T23 — PR fact and forge query carry no body/labels;
T24 — target is a real git checkout with correct origin and FORGED local history
("merged" brief and request, branch `brief/WS-1`); real `_origin_url` reads origin, any
other git call fails; decision — by forge (genuine act accepted, tampered — not); T32,
T33; repeat with different `--approval-pr`; `--session` with engineer):

```diff
diff --git a/tests/test_governance_spec_loop.py b/tests/test_governance_spec_loop.py
index 1b9ab4f..34628bf 100644
--- a/tests/test_governance_spec_loop.py
+++ b/tests/test_governance_spec_loop.py
@@ -938,8 +938,9 @@ def test_need_customer_starts_with_interview_spec(
                 "--traces-to",
                 "c.md",
             ],
-            "discovery#49",
+            "--approval-pr",
         ),
+        (_need("--approval-pr", "7"), "--approval-pr"),
     ],
 )
 def test_need_preflight_refuses_before_run_id(
@@ -1721,3 +1722,398 @@ def test_first_transition_to_brief_ready_prints_next_step(  # P14
     assert spec_loop.main(_need("--brief-only")) == 0
     assert [c[0] for c in env.calls] == ["resume"]
     assert "make brief-propose RUN=r-a" in capsys.readouterr().out
+
+
+# --- §11.4.1–§11.4.2: engineer-preflight (Task 8, part B) ---
+
+from tests.forge_fake import (  # noqa: E402
+    DRAFT,
+    POLICY_PATH,
+    SIGNED,
+    P,
+    consistent_world,
+)
+
+ENGINEER_REPO = "owner/alpha"
+
+
+def _engineer_ops(monkeypatch):
+    """Forge world + empty candidate-PR search (main recovery path)."""
+    forge = consistent_world(monkeypatch)
+    forge.prs_by_head_prefix = lambda repo_slug, prefix: []  # type: ignore[attr-defined]
+    monkeypatch.setattr(spec_loop, "_real_ops", lambda: forge)
+    return forge
+
+
+def _operator(
+    tmp_path: Path, text: str = SIGNED, name: str = "customer-brief.md"
+) -> str:
+    path = tmp_path / name
+    path.write_bytes(text.encode("utf-8"))
+    return str(path)
+
+
+def test_engineer_preflight_accepts_consistent_world(tmp_path, monkeypatch) -> None:
+    forge = consistent_world(monkeypatch)
+    intake = spec_loop.engineer_preflight(_operator(tmp_path), 7, ENGINEER_REPO, forge)
+    assert intake.buffer == SIGNED.encode() and intake.approval_pr == 7
+    assert intake.approval["act_policy_sha"] == P
+
+
+def test_operator_symlink_read_once(tmp_path, monkeypatch) -> None:  # T33
+    forge = consistent_world(monkeypatch)
+    real = tmp_path / "real.md"
+    real.write_text(SIGNED, encoding="utf-8")
+    link = tmp_path / "link.md"
+    link.symlink_to(real)
+    reads: list[str] = []
+    original = Path.read_bytes
+
+    def spy(self: Path) -> bytes:
+        reads.append(str(self))
+        return original(self)
+
+    monkeypatch.setattr(Path, "read_bytes", spy)
+    intake = spec_loop.engineer_preflight(str(link), 7, ENGINEER_REPO, forge)
+    real.write_text("substitution after read", encoding="utf-8")
+    assert reads == [str(link)] and intake.buffer == SIGNED.encode()
+
+
+@pytest.mark.parametrize(
+    ("case", "needle"),
+    [
+        ("draft", "approved"),
+        ("no-hash", "migration"),
+        ("edited", "self_hash"),
+        ("crlf", "CR"),
+        ("frame-engineer", "upstream not valid"),
+        ("merger-out", "merger_not_in_act_policy"),
+        ("bundle-pr", "pr_files"),
+        ("forge-down", "retry"),
+    ],
+)
+def test_engineer_preflight_refusals(tmp_path, monkeypatch, case, needle) -> None:
+    forge = consistent_world(monkeypatch)
+    text = SIGNED
+    if case == "draft":
+        text = DRAFT
+    elif case == "no-hash":
+        text = SIGNED.replace("approved_content_hash: ", "x_hash: ")
+    elif case == "edited":
+        text = SIGNED.replace("## Goals", "## Goals\n\nedit after signing\n", 1)
+    elif case == "crlf":
+        text = SIGNED.replace("\n", "\r\n")
+    elif case == "frame-engineer":
+        text = SIGNED.replace("frame: customer", "frame: engineer")
+    elif case == "merger-out":
+        forge.files[(P, POLICY_PATH)] = "AUTHORIZED_APPROVER_ACCOUNTS=other\n"
+    elif case == "bundle-pr":
+        forge.set_pr(files=forge.prs[7].files + (("x/30-decomposition.md", "added"),))
+    elif case == "forge-down":
+        forge.unavailable_facts.add("pr")
+    with pytest.raises(spec_loop.SpecLoopError) as exc:
+        spec_loop.engineer_preflight(_operator(tmp_path, text), 7, ENGINEER_REPO, forge)
+    assert needle in str(exc.value)
+    if case == "forge-down":
+        assert "not approved" not in str(exc.value)
+
+
+def test_engineer_preflight_reads_no_local_git(tmp_path, monkeypatch) -> None:  # T24
+    # FakeForge does not implement any git methods of Ops: any local git read
+    # would raise AttributeError — decision is made only from the forge.
+    forge = consistent_world(monkeypatch)
+    spec_loop.engineer_preflight(_operator(tmp_path), 7, ENGINEER_REPO, forge)
+
+
+def _engineer_args(*extra: str) -> list[str]:
+    return [
+        "--subject",
+        "Fleet Inbox",
+        "--repo",
+        "alpha",
+        "--need",
+        "--frame",
+        "engineer",
+        "--stakeholder",
+        "product owner",
+        *extra,
+    ]
+
+
+def test_engineer_new_run_passes_intake_and_upstream_blob(
+    runs_root, tmp_path, monkeypatch
+) -> None:
+    env = _LoopEnv(monkeypatch, tmp_path)
+    _engineer_ops(monkeypatch)
+    rc = spec_loop.main(
+        _engineer_args("--traces-to", _operator(tmp_path), "--approval-pr", "7")
+    )
+    assert rc == 0
+    kwargs = env.calls[0][1]
+    spec = kwargs["interview_spec"]
+    assert (spec.frame, spec.traces_to) == ("engineer", "upstream.md")
+    intake = kwargs["engineer_intake"]
+    assert spec.upstream_blob == intake.blob and intake.buffer == SIGNED.encode()
+
+
+def test_engineer_preflight_refusal_creates_no_run(
+    runs_root, tmp_path, monkeypatch, capsys
+) -> None:
+    env = _LoopEnv(monkeypatch, tmp_path)
+    _engineer_ops(monkeypatch)
+    rc = spec_loop.main(
+        _engineer_args("--traces-to", _operator(tmp_path, DRAFT), "--approval-pr", "7")
+    )
+    assert rc == 1 and env.calls == [] and rs.all_run_ids() == []
+
+
+def test_engineer_next_to_customer_run_needs_new_run(  # T12
+    runs_root, tmp_path, monkeypatch, capsys
+) -> None:
+    env = _LoopEnv(monkeypatch, tmp_path)
+    _make_need_run(env, status="brief_ready")
+    _engineer_ops(monkeypatch)
+    rc = spec_loop.main(
+        _engineer_args("--traces-to", _operator(tmp_path), "--approval-pr", "7")
+    )
+    assert rc == 1 and env.calls == []
+    assert "--new-run --ws-id" in capsys.readouterr().out
+    rc = spec_loop.main(
+        _engineer_args(
+            "--traces-to",
+            _operator(tmp_path),
+            "--approval-pr",
+            "7",
+            "--new-run",
+            "--ws-id",
+            "ws-eng",
+        )
+    )
+    assert rc == 0 and env.calls[0][1]["ws_id"] == "ws-eng"
+
+
+def test_engineer_session_flag_refused(
+    runs_root, tmp_path, monkeypatch, capsys
+) -> None:
+    env = _LoopEnv(monkeypatch, tmp_path)
+    rc = spec_loop.main(
+        _engineer_args("--traces-to", "x.md", "--approval-pr", "7", "--session", "s")
+    )
+    assert rc == 1 and env.calls == []
+    assert "--session" in capsys.readouterr().out
+
+
+def test_engineer_repeat_with_other_approval_pr_refuses(
+    runs_root, tmp_path, monkeypatch, capsys
+) -> None:
+    env = _LoopEnv(monkeypatch, tmp_path)
+    st = rs.new_run(
+        subject="Fleet Inbox",
+        repo="alpha",
+        repo_slug="owner/alpha",
+        ws_id="ws-eng",
+        target_dir=str(env.target),
+        bundle_dir="workstreams/ws-eng/spec",
+        profile="profiles/team-exp.yaml",
+        run_id="r-eng",
+        merge_authority="human",
+        interview={
+            **iv.InterviewSpec(
+                "engineer", "product owner", "owner/alpha", "upstream.md", "b" * 40
+            ).as_state(),
+            "session_id": "s-r-eng-e",
+            "approval_pr": 7,
+        },
+    )
+    st.status = "waiting_interview"
+    rs.save(st)
+    before = (rs.run_dir("r-eng") / "run.json").read_bytes()
+    _engineer_ops(monkeypatch)
+    rc = spec_loop.main(
+        _engineer_args("--traces-to", _operator(tmp_path), "--approval-pr", "8")
+    )
+    assert rc == 1 and env.calls == []
+    assert "--approval-pr" in capsys.readouterr().out
+    assert (rs.run_dir("r-eng") / "run.json").read_bytes() == before
+
+
+# --- review of part B, round 1 (B5): preflight matrix at spec-loop level ---
+
+from tests.approval_request_cases import DEFECTS  # noqa: E402
+from tests.forge_fake import C1, DIR, MERGE  # noqa: E402
+from tests.provenance_cases import (  # noqa: E402
+    ACT_DEFECTS,
+    ACT_UNAVAILABLE,
+    OPERATOR_DEFECTS,
+    POLICY_DEFECTS,
+    POLICY_UNAVAILABLE,
+    ids,
+)
+
+_REQ = f"{DIR}/approval-request.yaml"
+
+#: Full set of predicate defects (Task 4) — through full spec-loop entry:
+#: a new form in `tests/provenance_cases.py` is checked here automatically.
+_PREFLIGHT_DEFECTS = (
+    [(f"act-{i}", spoil, SIGNED, reason) for i, spoil, reason in ACT_DEFECTS]
+    + [(f"operator-{i}", spoil, text, r) for i, spoil, text, r in OPERATOR_DEFECTS]
+    + [(f"policy-{i}", spoil, SIGNED, reason) for i, spoil, reason in POLICY_DEFECTS]
+)
+#: Upstream gate (§11.4.2 p.1) fires before reading the act.
+_GATE_FIRST = {"operator-draft", "operator-crlf"}
+
+
+def _main_engineer(tmp_path, monkeypatch, spoil=None, text: str = SIGNED):
+    """Full entry of `spec_loop.main` engineer run over the forge world."""
+    env = _LoopEnv(monkeypatch, tmp_path)
+    forge = _engineer_ops(monkeypatch)
+    if spoil is not None:
+        spoil(forge)
+    operator = _operator(tmp_path, text)
+    rc = spec_loop.main(_engineer_args("--traces-to", operator, "--approval-pr", "7"))
+    return env, rc
+
+
+@pytest.mark.parametrize(
+    ("case", "spoil", "text", "reason"),
+    _PREFLIGHT_DEFECTS,
+    ids=[d[0] for d in _PREFLIGHT_DEFECTS],
+)
+def test_engineer_main_refuses_every_provenance_defect(  # T14–T22, T25–T27
+    runs_root, tmp_path, monkeypatch, capsys, case, spoil, text, reason
+) -> None:
+    env, rc = _main_engineer(tmp_path, monkeypatch, spoil, text)
+    out = capsys.readouterr().out
+    assert rc == 1 and env.calls == [] and rs.all_run_ids() == []
+    assert ("upstream not valid" if case in _GATE_FIRST else f"{reason}:") in out
+
+
+def test_engineer_main_accepts_consistent_world(  # matrix twin; T17
+    runs_root, tmp_path, monkeypatch
+) -> None:
+    # Fixture envelope is an exact mirror of the merge; who wrote it is not checked.
+    env, rc = _main_engineer(tmp_path, monkeypatch)
+    assert rc == 0 and [c[0] for c in env.calls] == ["start"]
+
+
+@pytest.mark.parametrize("fact", ACT_UNAVAILABLE + POLICY_UNAVAILABLE)
+def test_engineer_main_unavailable_each_fact(  # T31
+    runs_root, tmp_path, monkeypatch, capsys, fact
+) -> None:
+    env, rc = _main_engineer(
+        tmp_path, monkeypatch, lambda f: f.unavailable_facts.add(fact)
+    )
+    out = capsys.readouterr().out
+    assert rc == 1 and env.calls == [] and rs.all_run_ids() == []
+    assert "retry" in out and "not approved" not in out
+
+
+@pytest.mark.parametrize("spoiled", [False, True], ids=["authentic", "merger-out"])
+def test_engineer_main_decides_by_forge_not_local_git(  # T24
+    runs_root, tmp_path, monkeypatch, spoiled
+) -> None:
+    """Goal — a real git checkout with correct origin, but with FORGED local
+    history: "merged" brief and request, branch brief/WS-1. Real
+    `_origin_url` reads origin; any other git call fails. Decision —
+    exactly by forge: genuine act accepted, forged one — not."""
+    import subprocess
+
+    from governance import approval_request as _ar
+    from tests.forge_fake import request as _request
+
+    real_origin = spec_loop._origin_url
+    env = _LoopEnv(monkeypatch, tmp_path)
+    monkeypatch.setattr(spec_loop, "_origin_url", real_origin)
+    target = env.target
+    (target / ".git").rmdir()
+    forged = target / DIR
+    forged.mkdir(parents=True)
+    (forged / "brief.md").write_text(SIGNED, encoding="utf-8")
+    (forged / "approval-request.yaml").write_text(
+        _ar.render(_request()), encoding="utf-8"
+    )
+    for argv in (
+        ["init", "-q", "-b", "main"],
+        ["remote", "add", "origin", "git@github.com:owner/alpha.git"],
+        ["add", "-A"],
+        ["-c", "user.name=h", "-c", "user.email=h@x", "commit", "-qm", "Merge #7"],
+        ["branch", "brief/WS-1"],
+    ):
+        subprocess.run(["git", "-C", str(target), *argv], check=True)
+    real_run = subprocess.run
+    origin_reads: list[list[str]] = []
+
+    def only_origin(argv, *args, **kwargs):
+        if argv[0] == "git":
+            assert argv[-3:] == ["remote", "get-url", "origin"], argv
+            origin_reads.append(argv)
+        return real_run(argv, *args, **kwargs)
+
+    monkeypatch.setattr(subprocess, "run", only_origin)
+    forge = _engineer_ops(monkeypatch)
+    if spoiled:
+        ACT_DEFECTS[ids(ACT_DEFECTS).index("merger-out-of-p")][1](forge)
+    rc = spec_loop.main(
+        _engineer_args("--traces-to", _operator(tmp_path), "--approval-pr", "7")
+    )
+    assert origin_reads  # real origin read path was taken
+    assert rc == (1 if spoiled else 0)
+
+
+def test_preflight_facts_carry_no_pr_body_or_labels() -> None:  # T23
+    """PR labels/body changed after merge do not change the decision: the PR fact
+    does not carry them and the forge query does not read them — proof is only in the commit."""
+    import dataclasses
+
+    from governance import brief_facts
+
+    names = {f.name for f in dataclasses.fields(brief_facts.BriefPrFacts)}
+    assert not names & {"body", "labels", "title"}
+    query = brief_facts._BRIEF_PR_QUERY
+    assert "labels" not in query and "body" not in query and "title" not in query
+
+
+def test_engineer_preflight_valid_reconfirm_passes(
+    tmp_path, monkeypatch
+) -> None:  # T27
+    forge = consistent_world(monkeypatch)
+    forge.add_policy(C1)
+    forge.reconfirm(C1)
+    assert spec_loop.engineer_preflight(_operator(tmp_path), 7, ENGINEER_REPO, forge)
+
+
+@pytest.mark.parametrize(
+    "spoil",
+    [
+        ("gate-fail", lambda t: t.replace("gate_passed: true", "gate_passed: false")),
+        ("path-traces", lambda t: t.replace("traces_to: []", "traces_to: [notes.md]")),
+        (
+            "blocking",
+            lambda t: t.replace(
+                "blocking_open_questions: 0", "blocking_open_questions: 2"
+            ),
+        ),
+    ],
+    ids=lambda v: v[0] if isinstance(v, tuple) else v,
+)
+def test_engineer_preflight_upstream_gate_refusals(
+    tmp_path, monkeypatch, spoil
+) -> None:  # T32
+    forge = consistent_world(monkeypatch)
+    text = spoil[1](SIGNED)
+    assert text != SIGNED
+    with pytest.raises(spec_loop.SpecLoopError, match="upstream not valid"):
+        spec_loop.engineer_preflight(_operator(tmp_path, text), 7, ENGINEER_REPO, forge)
+
+
+@pytest.mark.parametrize(("case", "mutate", "_m"), DEFECTS, ids=[d[0] for d in DEFECTS])
+def test_engineer_preflight_ambiguous_merged_request(  # T21a/T21b through preflight
+    tmp_path, monkeypatch, case, mutate, _m
+) -> None:
+    from governance import approval_request as _ar
+    from tests.forge_fake import request as _request
+
+    forge = consistent_world(monkeypatch)
+    forge.files[(MERGE, _REQ)] = mutate(_ar.render(_request()))
+    with pytest.raises(spec_loop.SpecLoopError, match="request_invalid"):
+        spec_loop.engineer_preflight(_operator(tmp_path), 7, ENGINEER_REPO, forge)
```

```diff
diff --git a/tests/test_governance_runner.py b/tests/test_governance_runner.py
index a7c0c76..92ff7da 100644
--- a/tests/test_governance_runner.py
+++ b/tests/test_governance_runner.py
@@ -9493,3 +9493,45 @@ def test_customer_without_brief_only_still_goes_to_s1(
     state = locked_runner.resume("r-nobo", ops)
     assert state.status != "brief_ready"
     assert any(c[0] in _GIT_CALLS for c in ops.calls)
+
+
+# --- §11.4.4: durable upstream.md from preflight buffer (Task 8, part B) ---
+
+
+def _engineer_intake(buffer: bytes = b"---\nupstream\n") -> iv.EngineerIntake:
+    return iv.EngineerIntake(
+        buffer=buffer,
+        blob=blob_sha1_bytes(buffer),
+        approval={"pr": 7, "self_hash": "sha256:x"},
+        approval_pr=7,
+        source_path="/op/customer-brief.md",
+    )
+
+
+def test_start_writes_upstream_copy_from_intake_buffer(tmp_path, runs_root) -> None:
+    intake = _engineer_intake()
+    ops = FakeOps(discovery=[("start", _reply(1))])
+    state = locked_runner.start(
+        **_start_kwargs(tmp_path, "r-eng-copy", ops),
+        interview_spec=_need_spec(
+            frame="engineer", traces_to="upstream.md", upstream_blob=intake.blob
+        ),
+        engineer_intake=intake,
+    )
+    copy = rs.run_dir("r-eng-copy") / iv.UPSTREAM_REL
+    assert copy.read_bytes() == intake.buffer
+    assert state.interview["approval_pr"] == 7
+    assert state.interview["upstream_source"] == "/op/customer-brief.md"
+    assert state.interview["approval"]["pr"] == 7
+
+
+def test_start_refuses_intake_blob_mismatch(tmp_path, runs_root) -> None:
+    intake = _engineer_intake()
+    with pytest.raises(ValueError, match="upstream_blob"):
+        locked_runner.start(
+            **_start_kwargs(tmp_path, "r-eng-bad", FakeOps()),
+            interview_spec=_need_spec(
+                frame="engineer", traces_to="upstream.md", upstream_blob="0" * 40
+            ),
+            engineer_intake=intake,
+        )
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

```diff
diff --git a/governance/interview.py b/governance/interview.py
index 66ee931..71a8066 100644
--- a/governance/interview.py
+++ b/governance/interview.py
@@ -87,6 +87,32 @@ def parse_reply(returncode: int, stdout: str, stderr: str) -> DiscoveryReply:
 
 
 BRIEF_REL = "brief-input/00-discovery/brief.md"
+#: Name of the accepted upstream copy at the neighbor and ours (§11.4.4): fixed.
+UPSTREAM_NAME = "upstream.md"
+UPSTREAM_REL = "brief-input/00-discovery/upstream.md"
+
+
+def engineer_session_id(run_id: str) -> str:
+    """Caller-assigned engineer session id (§11.4.5): determined from the run."""
+    return f"s-{run_id}-e"
+
+
+@dataclass(frozen=True)
+class EngineerIntake:
+    """Result of engineer-preflight (§11.4.2): verified buffer and act report.
+
+    `buffer` — operator file bytes, read ONCE; the durable copy
+    is written only from them. `approval` — `Act.as_record()` (report, not trust
+    source: on re-checks the act is derived from the forge by `approval_pr`).
+    """
+
+    buffer: bytes
+    blob: str
+    approval: dict
+    approval_pr: int
+    source_path: str
+
+
 _FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
```

```diff
diff --git a/governance/brief_input.py b/governance/brief_input.py
index 66a31f5..8785e5d 100644
--- a/governance/brief_input.py
+++ b/governance/brief_input.py
@@ -182,6 +182,35 @@ def _reject_customer_path_traces(meta: dict[str, object]) -> None:
         )
 
 
+def check_customer_upstream(path: Path, data: bytes) -> None:
+    """Customer brief is valid as engineer upstream (E1 and engineer-preflight §11.4.2 p.1).
+
+    Bytes already read by the caller (preflight reads the operator file ONCE):
+    UTF-8 without CR, gate pass/`gate_passed`/blockers (`_gate`), `frame: customer`,
+    without path-based `traces_to`, `status: approved`. Signature provenance is NOT
+    checked here — that is `brief_provenance` (§11.4.2 p.2–7).
+    """
+    if b"\r" in data:
+        raise BriefInputError(f"upstream {path} uses CR/CRLF; LF required")
+    try:
+        text = data.decode("utf-8")
+    except UnicodeError as exc:
+        raise BriefInputError(f"upstream {path} is not UTF-8: {exc}") from exc
+    customer = _gate(path, text)
+    interview = customer.meta.get("interview") or {}
+    frame = interview.get("frame") if isinstance(interview, dict) else None
+    if frame != "customer":
+        raise BriefInputError(
+            f"engineer upstream {path.name!r} has frame={frame!r}, expected customer"
+        )
+    _reject_customer_path_traces(customer.meta)
+    if customer.meta.get("status") != "approved":
+        raise BriefInputError(
+            f"engineer upstream {path.name!r} is not approved: "
+            f"status={customer.meta.get('status')!r}"
+        )
+
+
 def inspect_brief(path: Path) -> BriefSource:
     """Validate an input brief and resolve its effective requirements source."""
     path = path.resolve()
@@ -210,25 +239,7 @@ def inspect_brief(path: Path) -> BriefSource:
     if customer_path is None:
         raise BriefInputError(f"customer upstream {ref!r} is not resolvable")
     customer_data = _read_bytes(customer_path)
-    customer_text = _decode(customer_data)
-    customer = _gate(customer_path, customer_text)
-    customer_interview = customer.meta.get("interview") or {}
-    customer_frame = (
-        customer_interview.get("frame")
-        if isinstance(customer_interview, dict)
-        else None
-    )
-    if customer_frame != "customer":
-        raise BriefInputError(
-            f"engineer upstream {ref!r} has frame={customer_frame!r}, "
-            "expected customer"
-        )
-    _reject_customer_path_traces(customer.meta)
-    if customer.meta.get("status") != "approved":
-        raise BriefInputError(
-            f"engineer upstream {ref!r} is not approved: "
-            f"status={customer.meta.get('status')!r}"
-        )
+    check_customer_upstream(customer_path, customer_data)
     requirements_rel = f"00-discovery/{ref}"
     return BriefSource(
         frame="engineer",
```

```diff
diff --git a/governance/spec_loop.py b/governance/spec_loop.py
index 3e59c82..bc01db2 100644
--- a/governance/spec_loop.py
+++ b/governance/spec_loop.py
@@ -60,13 +60,14 @@ import subprocess
 import sys
 import tomllib
 from collections.abc import Callable
-from dataclasses import dataclass
+from dataclasses import dataclass, replace
 from datetime import date
 from pathlib import Path
 
 from governance import (
     approval_branches,
     brief_input,
+    brief_provenance,
     bundle_dag,
     charter_guard,
     run_lock,
@@ -75,9 +76,9 @@ from governance import (
 )
 from governance import approval_ledger as al
 from governance import interview as iv
-from governance import ops as ops_mod
 from governance import run_state as rs
 from governance.ops import DEVTOOLS_ROOT, RealOps
+from governance.stale_adapter import blob_sha1_bytes
 
 WORKSPACE_ROOT = DEVTOOLS_ROOT.parent
 MANIFEST_PATH = (
@@ -267,7 +268,15 @@ def _origin_url(target_dir: str | Path) -> str:
     return out.stdout.strip()
 
 
-NEED_ONLY = ("frame", "stakeholder", "traces_to", "session", "new_run", "brief_only")
+NEED_ONLY = (
+    "frame",
+    "stakeholder",
+    "traces_to",
+    "session",
+    "new_run",
+    "brief_only",
+    "approval_pr",
+)
 STAKEHOLDER_RULE = (
     "Need stage is launched only with a real stakeholder — "
     "specify --stakeholder <role> (declaration, not a check); without "
@@ -306,8 +315,10 @@ def build_interview_spec(args, repo_slug: str) -> iv.InterviewSpec | None:
             "--session (§11.2)"
         )
     if args.frame == "customer":
-        if args.traces_to:
-            raise SpecLoopError("customer frame does not accept --traces-to")
+        if args.traces_to or args.approval_pr is not None:
+            raise SpecLoopError(
+                "customer frame does not accept --traces-to and --approval-pr"
+            )
         return iv.InterviewSpec(
             "customer",
             args.stakeholder,
@@ -316,11 +327,59 @@ def build_interview_spec(args, repo_slug: str) -> iv.InterviewSpec | None:
             None,
             brief_only=bool(args.brief_only),
         )
-    if not args.traces_to:
+    if not args.traces_to or args.approval_pr is None:
         raise SpecLoopError(
-            "engineer frame requires --traces-to <approved customer-brief>"
+            "engineer frame requires --traces-to <signed customer-brief> and "
+            "--approval-pr <brief-PR number> (§11.4.1)"
         )
-    raise SpecLoopError(ops_mod.ENGINEER_BLOCKED)  # D6, before discovery#49
+    if args.session:
+        raise SpecLoopError(
+            "--session for engineer is forbidden: session id is written before the call (§11.4.5)"
+        )
+    # Neighbor receives `--upstream <durable upstream.md>`; portable reference
+    # of the final brief — `upstream.md`. `upstream_blob` is set by preflight.
+    return iv.InterviewSpec(
+        "engineer", args.stakeholder, repo_slug, iv.UPSTREAM_NAME, None
+    )
+
+
+def _refusal_text(refusal: brief_provenance.Refusal) -> str:
+    return refusal.detail if refusal.retry else f"{refusal.reason}: {refusal.detail}"
+
+
+def engineer_preflight(
+    path: str, approval_pr: int, repo_slug: str, ops
+) -> iv.EngineerIntake:
+    """§11.4.2: operator file is read ONCE; everything — over the buffer and forge facts.
+
+    Before run-id, before ledger, before neighbor call. Failure — `SpecLoopError`; when
+    a forge fact is unavailable, the message says "retry", not "not approved".
+    """
+    try:
+        buffer = Path(path).read_bytes()
+    except OSError as exc:
+        raise SpecLoopError(f"{path}: not readable ({exc})") from exc
+    try:
+        brief_input.check_customer_upstream(Path(path), buffer)
+    except brief_input.BriefInputError as exc:
+        raise SpecLoopError(f"upstream not valid: {exc}") from exc
+    act = brief_provenance.read_act(ops, repo_slug, approval_pr)
+    if isinstance(act, brief_provenance.Refusal):
+        raise SpecLoopError(_refusal_text(act))
+    text = buffer.decode("utf-8")
+    for refusal in (
+        brief_provenance.check_operator_brief(act, text),
+        brief_provenance.check_policy(ops, act),
+    ):
+        if isinstance(refusal, brief_provenance.Refusal):
+            raise SpecLoopError(_refusal_text(refusal))
+    return iv.EngineerIntake(
+        buffer=buffer,
+        blob=blob_sha1_bytes(buffer),
+        approval=act.as_record(),
+        approval_pr=approval_pr,
+        source_path=str(path),
+    )
 
 
 def find_runs(repo: str, subject: str) -> list[rs.RunState]:
@@ -888,7 +947,15 @@ def main(argv: list[str] | None = None) -> int:
     parser.add_argument(
         "--stakeholder", help="real stakeholder role (declaration)"
     )
-    parser.add_argument("--traces-to", help="approved customer-brief for engineer")
+    parser.add_argument(
+        "--traces-to", help="engineer: signed customer-brief (operator file)"
+    )
+    parser.add_argument(
+        "--approval-pr",
+        type=int,
+        default=None,
+        help="engineer: brief-PR number — upstream approval act (§11.4.1)",
+    )
     parser.add_argument("--session", help="recovery: attach discovery session")
     parser.add_argument(
         "--brief-only",
@@ -1131,6 +1198,12 @@ def main(argv: list[str] | None = None) -> int:
                     f"brief_only={recorded.brief_only}) — to change: "
                     "--new-run --ws-id"
                 )
+            if state.interview.get("approval_pr") != args.approval_pr:
+                raise SpecLoopError(
+                    "brief-PR of the act is fixed by start (--approval-pr "
+                    f"{state.interview.get('approval_pr')}) — to change: "
+                    "--new-run --ws-id"
+                )
 
         if args.session:
             # Intentional position (ruling 3, controller Task 10): AFTER
@@ -1175,6 +1248,13 @@ def main(argv: list[str] | None = None) -> int:
             }
             _print_values(values)
             return _dispatch(state, ops, held[state.run_id])
+        engineer_intake = None
+        if interview_spec is not None and interview_spec.frame == "engineer":
+            # §11.4.2: before run-id, before ledger, before neighbor call.
+            engineer_intake = engineer_preflight(
+                args.traces_to, args.approval_pr, entry.repo_slug, ops
+            )
+            interview_spec = replace(interview_spec, upstream_blob=engineer_intake.blob)
         ws_id = args.ws_id or ws_id_for(args.subject, date.today())
         rs.validate_id_component(ws_id, label="ws_id")
         collisions = []
@@ -1232,6 +1312,7 @@ def main(argv: list[str] | None = None) -> int:
             author_backend=args.author_backend,
             brief_source=supplied_brief,
             interview_spec=interview_spec,
+            engineer_intake=engineer_intake,
             authoring="legacy" if args.legacy else "waves",
             code=args.code,
             plan_item=args.plan_item,
```

```diff
diff --git a/governance/runner.py b/governance/runner.py
index 0b4c0bd..d2eadba 100644
--- a/governance/runner.py
+++ b/governance/runner.py
@@ -335,6 +335,7 @@ def start(
     author_backend: str = "codex",
     brief_source: brief_input.BriefSource | None = None,
     interview_spec: iv.InterviewSpec | None = None,
+    engineer_intake: iv.EngineerIntake | None = None,
     allow_legacy_dt: bool = False,
     authoring: str = "waves",
     code: str | None = None,
@@ -432,10 +433,33 @@ def start(
         code=code,
         plan_item=plan_item,
     )
+    if engineer_intake is not None:
+        _write_engineer_upstream(state, engineer_intake)
     save(state)
     return advance(state, ops, lock=lock)
 
 
+def _write_engineer_upstream(state: RunState, intake: iv.EngineerIntake) -> None:
+    """§11.4.4: durable `upstream.md` — from preflight buffer, atomically, before `start`.
+
+    `upstream_blob` is already set in interview coordinates (from the same buffer);
+    `approval` — report; `approval_pr` — address from which the act is re-read
+    from the forge on every re-check (§11.1.2).
+    """
+    if state.interview is None or state.interview.get("frame") != "engineer":
+        raise ValueError("engineer_intake without engineer interview coordinates")
+    if blob_sha1_bytes(intake.buffer) != state.interview.get("upstream_blob"):
+        raise ValueError("upstream_blob of coordinates ≠ preflight buffer")
+    target = run_dir(state.run_id) / iv.UPSTREAM_REL
+    target.parent.mkdir(parents=True, exist_ok=True)
+    tmp = target.with_name(".upstream.tmp")
+    tmp.write_bytes(intake.buffer)
+    os.replace(tmp, target)
+    state.interview["approval"] = dict(intake.approval)
+    state.interview["approval_pr"] = intake.approval_pr
+    state.interview["upstream_source"] = intake.source_path
+
+
 def advance(state: RunState, ops: Ops, *, lock: rl.RunLock) -> RunState:
     """Executes steps S1..S8 until stop (non-``running`` status) or end.
```

Intermediate state (verified): after task 8 the engineer run starts, but the stage
stops at the port (both `traces_to` and `upstream_path` passed) — resolved in
task 9; suite is green.

- [ ] **Step 4: Run — PASS** — `uv run --frozen --group governance pytest tests/test_governance_spec_loop.py -q` → 171 passed; matrix mutations via `main`: removing `check_operator_brief` (6 cases fail; draft and CRLF are cut earlier by upstream gate), removing `check_policy` (12), reading local git in preflight (T24) — caught; prior mutations: `approval_pr` check on repeat, preflight call in `main`, `check_operator_brief`, blob check in `start` — 4/4 caught (verified).

- [ ] **Step 5: Commit** — `feat(need): engineer-preflight by forge facts (§11.4.1–§11.4.2)`.

---

### Task 9: Engineer stage — write-ahead id, re-checks, recovery

**Files:**
- Modify: `governance/runner.py` (`_LOCK_FD`, `advance`, `_interview_stop` writes
  `interview.stop_reason`, `_step_interview` → `_step_interview_engineer`,
  `_engineer_recover`, `_engineer_guard`, `_engineer_source_mismatch`, re-checks in
  `_interview_poll`/`_interview_publish`/`_interview_reconcile_published`, "orphan"
  rule in `resume`, `attach_session` refusal for engineer; removed `_upstream_path` and
  `ENGINEER_BLOCKED`), `governance/ops.py` (`ENGINEER_BLOCKED` constant removed),
  `governance/spec_loop.py` ("orphan" rule — customer only)
- Create: `tests/fixtures/discovery_approval/engineer-brief.md`
- Test: `tests/test_governance_runner.py`, `tests/test_governance_spec_loop.py`

**Interfaces:**
- Produces: `stopped_interview` reasons in `interview.stop_reason` with machine prefix
  (`upstream_blob_mismatch`, `session_id_mismatch`, `session_unverifiable`,
  `session_state_unknown`, `upstream_policy_drift` and `Refusal` act reasons).
- Runner `FakeOps`: `forge` (forge fact delegation), `lock_fds`,
  `discovery_hook(kind, session_id)`.

Fixture engineer brief (passes E1 alongside signed `upstream.md`: GC-05 —
all Must-FR upstream mentioned; GC-12 — date after upstream approval):

```markdown
---
spec_stage: discovery
status: draft
version: 1
generated_by: discovery-runtime
generated_at: '2026-10-09T00:00:00Z'
validation: pass
owner_role: architect
schema: discovery-brief
schema_version: 1
feeds: [system-assessment, tech-selection]
interview:
  frame: engineer
  sessions:
    - participant_role: po
coverage:
  systems: covered
  interfaces: covered
  constraints: covered
  arch_preferences: covered
  risks: covered
  feasibility_review: covered
  gate_passed: true
open_questions: 0
blocking_open_questions: 0
conflicts: 0
traces_to: [upstream.md]
---

# Discovery Brief — owner/alpha (engineer frame)

- **S-01** System
- **IF-01** `traces: [S-01]` Interface
- **CON-01** Constraint
- **AP-01** `traces: [S-01, CON-01]` Preference
- **RK-01** Risk

## Feasibility

- FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, and FR-08 are feasible.
```

- [ ] **Step 1: Tests** (write-ahead before call; `upstream.md`/`--session-id`/`lock_fd` in
`start`; T28–T30, T34, T36, T39, T41, T42; policy change during render;
consistent local tampering; stop before `start` — continue; `--session` for engineer —
refused; B2 — `session_id` deleted/nulled after write-ahead — stop `session_id_mismatch`
(empty id allowed only while `interview-start` operation is in `new` status); B4 — `lock_fd`
passed to EVERY neighbor call, including `attach_session`; T38 for git/gh children —
class, not instance: across all `governance/` `pass_fds` exists only at the discovery port and
`close_fds=False` is nowhere; real `RealOps` paths (git, gh) under lock — probe stub on
`PATH` does not see the lock file among its descriptors, positive probe control —
explicitly passed descriptor is visible):

```diff
diff --git a/tests/test_governance_runner.py b/tests/test_governance_runner.py
index 92ff7da..5e6a95d 100644
--- a/tests/test_governance_runner.py
+++ b/tests/test_governance_runner.py
@@ -27,6 +27,7 @@ from governance import interview as iv
 from governance import run_state as rs
 from governance.stale_adapter import blob_sha1, blob_sha1_bytes
 from tests import locked_runner
+from tests.forge_fake import C1, C2, SIGNED, consistent_world
 from tests.governance_fixtures.bundles import make_bundle, make_profile
 
 GREEN_PR_FACTS: dict[str, Any] = {
@@ -175,6 +176,12 @@ class FakeOps:
     calls: list[tuple] = field(default_factory=list)
     # Discovery response queue: ("start"|"status"|"brief", DiscoveryReply).
     discovery: list[tuple[str, Any]] = field(default_factory=list)
+    #: Forge stand for engineer route (§11.4.2–§11.4.3); facts are delegated.
+    forge: Any = None
+    #: `lock_fd` passed to neighbor calls (§11.4.5).
+    lock_fds: list[int | None] = field(default_factory=list)
+    #: Called AT THE MOMENT of neighbor access: (kind, kwargs) → None.
+    discovery_hook: Any = None
     discovery_calls: list[tuple] = field(default_factory=list)
     # Text that `discovery_brief` writes to `out_path` at codes 0/10/11/20.
     brief_text: str = ""
@@ -575,15 +582,48 @@ class FakeOps:
         session_id=None,
         lock_fd=None,
     ):
-        self.discovery_calls.append(("start", frame, target, traces_to, upstream_path))
+        call = ("start", frame, target, traces_to, upstream_path)
+        self.discovery_calls.append(call if session_id is None else (*call, session_id))
+        self.lock_fds.append(lock_fd)
+        if self.discovery_hook is not None:
+            self.discovery_hook("start", session_id)
         return self._discovery_reply("start")
 
     def discovery_status(self, session_id, cwd, *, lock_fd=None):
         self.discovery_calls.append(("status", session_id))
+        self.lock_fds.append(lock_fd)
+        if self.discovery_hook is not None:
+            self.discovery_hook("status", session_id)
         return self._discovery_reply("status")
 
+    # Forge facts of engineer route — delegation to `FakeForge`.
+    def _forge(self) -> Any:
+        assert self.forge is not None, "forge fact without forge stand"
+        return self.forge
+
+    def brief_pr_fact(self, repo_slug, pr):
+        return self._forge().brief_pr_fact(repo_slug, pr)
+
+    def default_branch_fact(self, repo_slug):
+        return self._forge().default_branch_fact(repo_slug)
+
+    def pr_comments_fact(self, repo_slug, pr):
+        return self._forge().pr_comments_fact(repo_slug, pr)
+
+    def repo_file_fact(self, repo_slug, sha, path):
+        return self._forge().repo_file_fact(repo_slug, sha, path)
+
+    def policy_version_fact(self, repo_slug, branch, path):
+        return self._forge().policy_version_fact(repo_slug, branch, path)
+
+    def policy_version_fact_at(self, repo_slug, ref, path, sha):
+        return self._forge().policy_version_fact_at(repo_slug, ref, path, sha)
+
     def discovery_brief(self, session_id, out_path, cwd, *, lock_fd=None):
         self.discovery_calls.append(("brief", session_id, out_path))
+        self.lock_fds.append(lock_fd)
+        if self.discovery_hook is not None:
+            self.discovery_hook("brief", session_id)
         reply = self._discovery_reply("brief")
         # Stand writes artifact at codes 0/10/11/20, like the neighbor.
         if reply.code in (0, 10, 11, 20):
@@ -9342,34 +9382,6 @@ def test_interview_of_without_coordinates_is_an_explicit_error() -> None:
         runner._interview_of(state)
 
 
-def test_upstream_path_engineer_frame_needs_traces_to() -> None:
-    state = SimpleNamespace(run_id="r-eng")
-    spec = _need_spec(frame="engineer", traces_to=None)
-    with pytest.raises(ValueError, match="traces_to"):
-        runner._upstream_path(state, spec)
-    assert runner._upstream_path(state, _need_spec()) is None
-
-
-@pytest.mark.parametrize(
-    "brief",
-    [{}, {"source_paths": []}, {"source_blobs": {}}],
-)
-def test_source_layer_guard_stops_on_incomplete_descriptor(monkeypatch, brief) -> None:
-    """Review #530 (major): a descriptor without source_paths/source_blobs must not
-    produce green S3 — the guard stops the step without checking anything."""
-    from types import SimpleNamespace
-
-    stops: list[str] = []
-    monkeypatch.setattr(
-        runner, "_brief_stop", lambda state, msg: stops.append(msg) or False
-    )
-    state = SimpleNamespace(brief=brief, target_dir="t", bundle_dir="b", run_id="r")
-    ops = SimpleNamespace(rev_parse=lambda *a: "h", blob_in_commit=lambda *a: None)
-
-    assert runner._source_layer_committed(state, ops) is False
-    assert stops and "absent" in stops[0]
-
-
 def test_verify_holds_child_lock_through_s8(  # review of part A, A2
     tmp_path: Path, runs_root, monkeypatch
 ) -> None:
@@ -9510,7 +9522,9 @@ def _engineer_intake(buffer: bytes = b"---\nupstream\n") -> iv.EngineerIntake:
 
 def test_start_writes_upstream_copy_from_intake_buffer(tmp_path, runs_root) -> None:
     intake = _engineer_intake()
-    ops = FakeOps(discovery=[("start", _reply(1))])
+    # Buffer is not a brief: stage re-check will stop the run before the neighbor;
+    # the subject of the test is the durable copy and interview fields written BEFORE the first step.
+    ops = FakeOps(forge=consistent_world())
     state = locked_runner.start(
         **_start_kwargs(tmp_path, "r-eng-copy", ops),
         interview_spec=_need_spec(
@@ -9535,3 +9549,415 @@ def test_start_refuses_intake_blob_mismatch(tmp_path, runs_root) -> None:
             ),
             engineer_intake=intake,
         )
+
+
+# --- §11.4.3–§11.4.5: engineer stage (Task 9, part B) ---
+
+ENGINEER_BRIEF = (
+    Path(__file__).parent / "fixtures" / "discovery_approval" / "engineer-brief.md"
+).read_text(encoding="utf-8")
+
+
+def _eng_reply(code: int, run_id: str, **over) -> iv.DiscoveryReply:
+    if code == 20:
+        over.setdefault(
+            "next_action", {"session_id": f"s-{run_id}-e", "question_id": "Q-01"}
+        )
+    return _reply(code, **over)
+
+
+def _engineer_run(tmp_path, monkeypatch, run_id, replies, forge=None):
+    forge = forge or consistent_world(monkeypatch)
+    ops = FakeOps(discovery=list(replies), forge=forge, brief_text=ENGINEER_BRIEF)
+    buffer = SIGNED.encode("utf-8")
+    state = locked_runner.start(
+        **_start_kwargs(tmp_path, run_id, ops),
+        interview_spec=_need_spec(
+            frame="engineer",
+            traces_to="upstream.md",
+            upstream_blob=blob_sha1_bytes(buffer),
+        ),
+        engineer_intake=iv.EngineerIntake(
+            buffer=buffer,
+            blob=blob_sha1_bytes(buffer),
+            approval={"pr": 7, "self_hash": "report-only"},
+            approval_pr=7,
+            source_path="/op/customer-brief.md",
+        ),
+    )
+    return ops, state
+
+
+def _stop_reason(run_id: str) -> str:
+    return str(rs.load(run_id).interview.get("stop_reason", ""))
+
+
+def test_engineer_start_uses_upstream_session_id_and_lock_fd(
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    ops, state = _engineer_run(
+        tmp_path, monkeypatch, "r-e1", [("start", _eng_reply(20, "r-e1"))]
+    )
+    assert state.status == "waiting_interview"
+    call = ops.discovery_calls[0]
+    assert call[0] == "start" and call[3] is None  # traces_to is not sent to neighbor
+    assert call[4].endswith("brief-input/00-discovery/upstream.md")
+    assert call[5] == "s-r-e1-e"
+    assert ops.lock_fds == [ops.lock_fds[0]] and isinstance(ops.lock_fds[0], int)
+    assert state.ops["interview-start"]["status"] == "completed"
+
+
+def test_engineer_session_id_is_written_before_start(
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    seen: list[object] = []
+
+    def hook(kind, session_id):
+        if kind == "start":
+            persisted = rs.load("r-e2")
+            seen.append(persisted.interview["session_id"])
+            seen.append(persisted.ops["interview-start"]["status"])
+
+    forge = consistent_world(monkeypatch)
+    ops = FakeOps(
+        discovery=[("start", _eng_reply(20, "r-e2"))],
+        forge=forge,
+        discovery_hook=hook,
+    )
+    buffer = SIGNED.encode()
+    locked_runner.start(
+        **_start_kwargs(tmp_path, "r-e2", ops),
+        interview_spec=_need_spec(
+            frame="engineer",
+            traces_to="upstream.md",
+            upstream_blob=blob_sha1_bytes(buffer),
+        ),
+        engineer_intake=iv.EngineerIntake(
+            buffer, blob_sha1_bytes(buffer), {}, 7, "/op/b.md"
+        ),
+    )
+    assert seen == ["s-r-e2-e", "started"]
+
+
+def test_upstream_copy_tamper_stops_before_neighbor(  # T34
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    ops, _ = _engineer_run(
+        tmp_path, monkeypatch, "r-e3", [("start", _eng_reply(20, "r-e3"))]
+    )
+    (rs.run_dir("r-e3") / iv.UPSTREAM_REL).write_text("tampered", encoding="utf-8")
+    calls = len(ops.discovery_calls)
+    state = locked_runner.resume("r-e3", ops)
+    assert state.status == "stopped_interview"
+    assert len(ops.discovery_calls) == calls
+    assert _stop_reason("r-e3").startswith("upstream_blob_mismatch")
+
+
+def test_consistent_local_tamper_cannot_pass(  # T30 + P1 review r1
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    """Substitution of upstream.md, upstream_blob and approval IN AGREEMENT with each other
+    does not pass: the durable copy is verified against the act re-derived from the forge."""
+    ops, _ = _engineer_run(
+        tmp_path, monkeypatch, "r-e4", [("start", _eng_reply(20, "r-e4"))]
+    )
+    forged = SIGNED.replace("## Goals", "## Goals\n\nforeign goal\n", 1).encode()
+    (rs.run_dir("r-e4") / iv.UPSTREAM_REL).write_bytes(forged)
+    st = rs.load("r-e4")
+    st.interview["upstream_blob"] = blob_sha1_bytes(forged)
+    st.interview["approval"]["self_hash"] = "sha256:forged"
+    rs.save(st)
+    calls = len(ops.discovery_calls)
+    state = locked_runner.resume("r-e4", ops)
+    assert state.status == "stopped_interview"
+    assert len(ops.discovery_calls) == calls
+    assert _stop_reason("r-e4").startswith("operator_brief")
+
+
+def test_policy_drift_between_visits_stops(  # T29-scenario
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    ops, _ = _engineer_run(
+        tmp_path, monkeypatch, "r-e5", [("start", _eng_reply(20, "r-e5"))]
+    )
+    ops.forge.add_policy(C1)
+    calls = len(ops.discovery_calls)
+    state = locked_runner.resume("r-e5", ops)
+    assert state.status == "stopped_interview"
+    assert len(ops.discovery_calls) == calls
+    assert _stop_reason("r-e5").startswith("upstream_policy_drift")
+
+
+def test_reconfirm_resume_drift_sequence(
+    tmp_path, runs_root, monkeypatch
+) -> None:  # T28
+    ops, _ = _engineer_run(
+        tmp_path,
+        monkeypatch,
+        "r-e6",
+        [("start", _eng_reply(20, "r-e6")), ("status", _eng_reply(20, "r-e6"))],
+    )
+    ops.forge.add_policy(C1)
+    assert locked_runner.resume("r-e6", ops).status == "stopped_interview"
+    ops.forge.reconfirm(C1)
+    assert locked_runner.resume("r-e6", ops).status == "waiting_interview"
+    ops.forge.add_policy(C2)
+    assert locked_runner.resume("r-e6", ops).status == "stopped_interview"
+    assert _stop_reason("r-e6").startswith("upstream_policy_drift")
+
+
+def test_policy_change_during_render_blocks_publication(  # P4 review r1
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    ops, _ = _engineer_run(
+        tmp_path,
+        monkeypatch,
+        "r-e7",
+        [
+            ("start", _eng_reply(20, "r-e7")),
+            ("status", _eng_reply(0, "r-e7")),
+            ("brief", _eng_reply(0, "r-e7")),
+        ],
+    )
+
+    def drift_on_brief(kind, session_id):
+        if kind == "brief":
+            ops.forge.add_policy(C1)
+
+    ops.discovery_hook = drift_on_brief
+    state = locked_runner.resume("r-e7", ops)
+    assert state.status == "stopped_interview"
+    assert not (rs.run_dir("r-e7") / "brief-input/00-discovery/brief.md").exists()
+    assert _stop_reason("r-e7").startswith("upstream_policy_drift")
+
+
+def test_engineer_publication_reaches_s1_with_upstream_source(
+    tmp_path, runs_root, monkeypatch
+) -> None:  # T43 (publication)
+    ops, _ = _engineer_run(
+        tmp_path,
+        monkeypatch,
+        "r-e8",
+        [
+            ("start", _eng_reply(20, "r-e8")),
+            ("status", _eng_reply(0, "r-e8")),
+            ("brief", _eng_reply(0, "r-e8")),
+        ],
+    )
+    state = locked_runner.resume("r-e8", ops)
+    assert state.interview["completed_at"]
+    blobs = dict(state.brief["source_blobs"])
+    assert blobs["discovery-customer"] == blob_sha1_bytes(SIGNED.encode())
+
+
+def test_session_id_mismatch_stops(tmp_path, runs_root, monkeypatch) -> None:  # T36
+    ops, _ = _engineer_run(
+        tmp_path, monkeypatch, "r-e9", [("start", _eng_reply(20, "r-e9"))]
+    )
+    st = rs.load("r-e9")
+    st.interview["session_id"] = "s-other"
+    rs.save(st)
+    calls = len(ops.discovery_calls)
+    assert locked_runner.resume("r-e9", ops).status == "stopped_interview"
+    assert len(ops.discovery_calls) == calls
+    assert _stop_reason("r-e9").startswith("session_id_mismatch")
+
+
+@pytest.mark.parametrize("code", [20, 0, 10, 11])
+def test_recovery_with_existing_session_is_unverifiable(  # T39
+    tmp_path, runs_root, monkeypatch, code
+) -> None:
+    run_id = f"r-ea{code}"
+    ops, _ = _engineer_run(
+        tmp_path,
+        monkeypatch,
+        run_id,
+        [("start", _eng_reply(1, run_id)), ("status", _eng_reply(code, run_id))],
+    )
+    state = locked_runner.resume(run_id, ops)
+    assert state.status == "stopped_interview"
+    assert [c[0] for c in ops.discovery_calls] == ["start", "status"]
+    assert _stop_reason(run_id).startswith("session_unverifiable")
+    assert state.interview["session_id"] == f"s-{run_id}-e"
+
+
+def test_recovery_unknown_status_is_hard_stop(
+    tmp_path, runs_root, monkeypatch
+) -> None:  # T41
+    ops, _ = _engineer_run(
+        tmp_path,
+        monkeypatch,
+        "r-eb",
+        [("start", _eng_reply(1, "r-eb")), ("status", _reply(1))],
+    )
+    state = locked_runner.resume("r-eb", ops)
+    assert state.status == "stopped_interview"
+    assert [c[0] for c in ops.discovery_calls] == ["start", "status"]
+    assert _stop_reason("r-eb").startswith("session_state_unknown")
+
+
+@pytest.mark.parametrize(
+    "traces", ["[upstream.md, other.md]", "[brief.md]", "[customer.md]"]
+)
+def test_engineer_brief_must_trace_only_upstream(  # T42
+    tmp_path, runs_root, monkeypatch, traces
+) -> None:
+    run_id = "r-ec" + str(abs(hash(traces)) % 1000)
+    ops, _ = _engineer_run(
+        tmp_path,
+        monkeypatch,
+        run_id,
+        [
+            ("start", _eng_reply(20, run_id)),
+            ("status", _eng_reply(0, run_id)),
+            ("brief", _eng_reply(0, run_id)),
+        ],
+    )
+    ops.brief_text = ENGINEER_BRIEF.replace(
+        "traces_to: [upstream.md]", f"traces_to: {traces}"
+    )
+    state = locked_runner.resume(run_id, ops)
+    assert state.status == "stopped_interview"
+    assert not (rs.run_dir(run_id) / "brief-input/00-discovery/brief.md").exists()
+
+
+def test_guard_stop_before_start_is_resumable(  # not an "orphan"
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    forge = consistent_world(monkeypatch)
+    forge.unavailable_facts.add("pr")
+    ops, state = _engineer_run(
+        tmp_path, monkeypatch, "r-ed", [("start", _eng_reply(20, "r-ed"))], forge=forge
+    )
+    assert state.status == "stopped_interview" and ops.discovery_calls == []
+    forge.unavailable_facts.clear()
+    assert locked_runner.resume("r-ed", ops).status == "waiting_interview"
+
+
+def test_attach_session_refused_for_engineer(tmp_path, runs_root, monkeypatch) -> None:
+    ops, _ = _engineer_run(
+        tmp_path, monkeypatch, "r-ee", [("start", _eng_reply(1, "r-ee"))]
+    )
+    with pytest.raises(ValueError, match="engineer"):
+        locked_runner.attach_session("r-ee", "s-x", ops)
+
+
+# --- review of part B, round 1: B2, B4 ---
+
+
+@pytest.mark.parametrize("value", ["s-other", None, "", "removed"])
+def test_session_id_tamper_after_start_stops(  # T36 (B2)
+    tmp_path, runs_root, monkeypatch, value
+) -> None:
+    run_id = "r-sid-" + str(abs(hash(str(value))) % 1000)
+    ops, _ = _engineer_run(
+        tmp_path, monkeypatch, run_id, [("start", _eng_reply(20, run_id))]
+    )
+    st = rs.load(run_id)
+    if value == "removed":
+        del st.interview["session_id"]
+    else:
+        st.interview["session_id"] = value
+    rs.save(st)
+    calls = len(ops.discovery_calls)
+    assert locked_runner.resume(run_id, ops).status == "stopped_interview"
+    assert len(ops.discovery_calls) == calls
+    assert _stop_reason(run_id).startswith("session_id_mismatch")
+
+
+def test_attach_session_passes_lock_fd(tmp_path, runs_root) -> None:  # B4
+    ops = FakeOps(
+        discovery=[("start", _reply(1)), ("brief", _reply(20))],
+        brief_text=_need_brief_text(),
+    )
+    locked_runner.start(
+        **_start_kwargs(tmp_path, "r-att-fd", ops), interview_spec=_need_spec()
+    )
+    locked_runner.attach_session("r-att-fd", "s-1", ops)
+    assert ops.lock_fds and isinstance(ops.lock_fds[-1], int)
+
+
+def test_every_neighbor_call_in_engineer_flow_passes_lock_fd(  # T38 (production call sites)
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    ops, _ = _engineer_run(
+        tmp_path,
+        monkeypatch,
+        "r-fds",
+        [
+            ("start", _eng_reply(20, "r-fds")),
+            ("status", _eng_reply(0, "r-fds")),
+            ("brief", _eng_reply(0, "r-fds")),
+        ],
+    )
+    locked_runner.resume("r-fds", ops)
+    assert len(ops.lock_fds) == 3 and all(isinstance(fd, int) for fd in ops.lock_fds)
+
+
+def test_only_the_discovery_port_passes_descriptors() -> None:  # T38 (git/gh-children)
+    """Class, not instance: in all of `governance/` descriptors are passed to children
+    only by the discovery port (`RealOps._discovery`); `close_fds=False` is nowhere —
+    git/gh-children do not inherit the run lock (`O_CLOEXEC` + close_fds)."""
+    import ast
+
+    passing: set[str] = set()
+    root = Path(runner.__file__).parent
+    for path in sorted(root.glob("*.py")):
+        tree = ast.parse(path.read_text(encoding="utf-8"))
+        for func in ast.walk(tree):
+            if not isinstance(func, ast.FunctionDef | ast.AsyncFunctionDef):
+                continue
+            for call in ast.walk(func):
+                if not isinstance(call, ast.Call):
+                    continue
+                for kw in call.keywords:
+                    if kw.arg == "pass_fds":
+                        passing.add(f"{path.name}:{func.name}")
+                    if kw.arg == "close_fds":
+                        raise AssertionError(f"close_fds in {path.name}:{func.name}")
+    assert passing == {"ops.py:_discovery"}
+
+
+_FD_PROBE = """#!{python}
+import os, sys
+lock = os.stat(os.environ["PROBE_LOCK"])
+held = []
+for name in os.listdir("/dev/fd"):
+    try:
+        st = os.fstat(int(name))
+    except OSError:
+        continue
+    if (st.st_dev, st.st_ino) == (lock.st_dev, lock.st_ino):
+        held.append(name)
+with open(os.environ["PROBE_OUT"], "a", encoding="utf-8") as out:
+    out.write(os.path.basename(sys.argv[0]) + ":" + ",".join(held) + "\\n")
+"""
+
+
+def test_git_and_gh_children_do_not_hold_the_lock(  # T38 (git/gh-children)
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    """Real RealOps paths (`is_dirty` → git, `_graphql_repository` → gh) under
+    acquired lock: child does not see the open lock file."""
+    import subprocess
+    import sys
+
+    from governance.ops import RealOps
+
+    bin_dir = tmp_path / "bin"
+    bin_dir.mkdir()
+    for name in ("git", "gh"):
+        stub = bin_dir / name
+        stub.write_text(_FD_PROBE.format(python=sys.executable), encoding="utf-8")
+        stub.chmod(0o755)
+    out = tmp_path / "probe.txt"
+    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
+    monkeypatch.setenv("PROBE_OUT", str(out))
+    with run_lock.run_lock("r-fd") as lock:
+        monkeypatch.setenv("PROBE_LOCK", str(run_lock.lock_path("r-fd")))
+        RealOps().is_dirty(str(tmp_path))
+        RealOps()._graphql_repository("query{viewer{login}}")
+        # Positive probe control: an explicitly passed descriptor is visible to it.
+        subprocess.run([str(bin_dir / "git")], pass_fds=(lock.fd,), check=True)
+    lines = out.read_text(encoding="utf-8").splitlines()
+    assert lines == ["git:", "gh:", f"git:{lock.fd}"]
```

```diff
diff --git a/tests/test_governance_spec_loop.py b/tests/test_governance_spec_loop.py
index 34628bf..17ca7e4 100644
--- a/tests/test_governance_spec_loop.py
+++ b/tests/test_governance_spec_loop.py
@@ -2117,3 +2117,36 @@ def test_engineer_preflight_ambiguous_merged_request(  # T21a/T21b through pr
     forge.files[(MERGE, _REQ)] = mutate(_ar.render(_request()))
     with pytest.raises(spec_loop.SpecLoopError, match="request_invalid"):
         spec_loop.engineer_preflight(_operator(tmp_path), 7, ENGINEER_REPO, forge)
+
+
+def test_engineer_stop_without_session_is_not_an_orphan(  # Task 9
+    runs_root, tmp_path, monkeypatch
+) -> None:
+    """Re-check stop BEFORE first `start` (e.g., forge unavailable):
+    engineer `session_id` is still empty, but this is not an orphan — repeat goes via resume."""
+    env = _LoopEnv(monkeypatch, tmp_path)
+    st = rs.new_run(
+        subject="Fleet Inbox",
+        repo="alpha",
+        repo_slug="owner/alpha",
+        ws_id="ws-eng",
+        target_dir=str(env.target),
+        bundle_dir="workstreams/ws-eng/spec",
+        profile="profiles/team-exp.yaml",
+        run_id="r-eng",
+        merge_authority="human",
+        interview={
+            **iv.InterviewSpec(
+                "engineer", "product owner", "owner/alpha", "upstream.md", "b" * 40
+            ).as_state(),
+            "approval_pr": 7,
+        },
+    )
+    st.status = "stopped_interview"
+    rs.save(st)
+    env.resume_result = st
+    _engineer_ops(monkeypatch)
+    spec_loop.main(
+        _engineer_args("--traces-to", _operator(tmp_path), "--approval-pr", "7")
+    )
+    assert [c[0] for c in env.calls] == ["resume"]
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

```diff
diff --git a/governance/runner.py b/governance/runner.py
index d2eadba..42ee704 100644
--- a/governance/runner.py
+++ b/governance/runner.py
@@ -18,6 +18,7 @@ PR to human (`waiting_human_merge`), S8 does not start by
 from __future__ import annotations
 
 import argparse
+import contextvars
 import hashlib
 import json
 import os
@@ -36,6 +37,7 @@ from governance import (
     acceptance_guard,
     authority_root,
     brief_input,
+    brief_provenance,
     bundle_dag,
     bundle_inputs,
     charter_guard,
@@ -56,7 +58,6 @@ from governance.frontmatter import split_frontmatter
 from governance.merge_gate import PrFacts
 from governance.ops import (
     _AUTHOR_DSL,
-    ENGINEER_BLOCKED,
     Ops,
     RealOps,
     disp_agent,
@@ -491,14 +492,25 @@ def advance(state: RunState, ops: Ops, *, lock: rl.RunLock) -> RunState:
     if op_status(state, "merge") == "completed":
         _step_s8(state, ops)
         return state
-    for step in _STEPS:
-        if state.status != "running":
-            break
-        if not step(state, ops):
-            break
+    token = _LOCK_FD.set(lock.fd)
+    try:
+        for step in _STEPS:
+            if state.status != "running":
+                break
+            if not step(state, ops):
+                break
+    finally:
+        _LOCK_FD.reset(token)
     return state
 
 
+#: Lock file descriptor of the current `advance` (§11.4.5): steps calling
+#: the neighbor pass it in `pass_fds`, without changing step signatures.
+_LOCK_FD: contextvars.ContextVar[int | None] = contextvars.ContextVar(
+    "_LOCK_FD", default=None
+)
+
+
 # --- Wave mode (spec sequential-node-approval, S9/S10/S13) ----------
 
 
@@ -942,7 +954,11 @@ def resume(run_id: str, ops: Ops, *, lock: rl.RunLock) -> RunState:
         _reconcile_pr_merged_out_of_band(state, ops, lock=lock)
         return state
     if state.status in ("waiting_interview", "stopped_interview"):
-        if state.interview and state.interview.get("session_id") is None:
+        if (
+            state.interview
+            and state.interview.get("frame") != "engineer"
+            and state.interview.get("session_id") is None
+        ):
             # Orphan — Need stage coordinates without a session: we do not
             # call discovery, operator attaches manually (spec §5.2).
             print(
@@ -1648,9 +1664,14 @@ def _interview_of(state: RunState) -> dict:
 
 
 def _interview_stop(state: RunState, reason: str) -> bool:
-    """Persistent stop of Need stage; coordinates and session_id are not modified."""
+    """Persistent stop of Need stage; coordinates and session_id are not modified.
+
+    Reason is written to `interview.stop_reason` in the same record: for engineer
+    it is machine-generated (`upstream_blob_mismatch: …`, `session_unverifiable: …`).
+    """
     print(f"_step_interview: {reason}")
     state.status = "stopped_interview"
+    _interview_of(state)["stop_reason"] = reason
     save(state)
     return False
 
@@ -1669,15 +1690,6 @@ def _print_answer_hint(state: RunState, reply: iv.DiscoveryReply) -> None:
     )
 
 
-def _upstream_path(state: RunState, spec: iv.InterviewSpec) -> str | None:
-    """Path of upstream-blob for engineer frame; `None` for others."""
-    if spec.frame != "engineer":
-        return None
-    if spec.traces_to is None:
-        raise ValueError("engineer-frame without traces_to: upstream-blob not found")
-    return str(run_dir(state.run_id) / "brief-input" / "00-discovery" / spec.traces_to)
-
-
 def _interview_poll(
     state: RunState, ops: Ops, spec: iv.InterviewSpec, cwd: str
 ) -> bool:
@@ -1696,7 +1708,10 @@ def _interview_poll(
     session_id = _interview_of(state)["session_id"]
     if op_status(state, INTERVIEW_BRIEF) != "new":
         return _interview_publish(state, ops, spec, cwd)
-    reply = ops.discovery_status(session_id, cwd)
+    guard = _engineer_guard(state, ops, spec)
+    if guard is not None:
+        return _interview_stop(state, guard)
+    reply = ops.discovery_status(session_id, cwd, lock_fd=_LOCK_FD.get())
     return _interview_after_reply(state, ops, spec, cwd, reply, "status")
 
 
@@ -1790,7 +1805,10 @@ def _interview_publish(
     ):
         return _interview_reconcile_published(state, ops, spec, cwd, final)
     tmp.unlink(missing_ok=True)
-    reply = ops.discovery_brief(session_id, str(tmp), cwd)
+    guard = _engineer_guard(state, ops, spec)
+    if guard is not None:
+        return _interview_stop(state, guard)
+    reply = ops.discovery_brief(session_id, str(tmp), cwd, lock_fd=_LOCK_FD.get())
     if reply.code != 0:
         tmp.unlink(missing_ok=True)
         return _interview_after_reply(state, ops, spec, cwd, reply, "brief")
@@ -1805,8 +1823,17 @@ def _interview_publish(
         brief_input.inspect_brief(tmp)
     except brief_input.BriefInputError as exc:
         return _interview_stop(state, f"brief does not pass inspect_brief: {exc}")
+    # §11.4.3/P4: policy and upstream could have changed DURING render —
+    # re-check immediately before irreversible publication.
+    guard = _engineer_guard(state, ops, spec)
+    if guard is not None:
+        tmp.unlink(missing_ok=True)
+        return _interview_stop(state, guard)
     os.replace(tmp, final)
     source = brief_input.inspect_brief(final)  # descriptor — by durable path
+    mismatch = _engineer_source_mismatch(spec, source)
+    if mismatch is not None:
+        return _interview_stop(state, mismatch)
     state.brief = source.as_state()
     _interview_of(state)["completed_at"] = datetime.now(UTC).isoformat(
         timespec="seconds"
@@ -1831,7 +1858,12 @@ def _interview_reconcile_published(
     """
     probe = final.with_name(".brief.reconcile.tmp")
     probe.unlink(missing_ok=True)
-    reply = ops.discovery_brief(_interview_of(state)["session_id"], str(probe), cwd)
+    guard = _engineer_guard(state, ops, spec)
+    if guard is not None:
+        return _interview_stop(state, guard)
+    reply = ops.discovery_brief(
+        _interview_of(state)["session_id"], str(probe), cwd, lock_fd=_LOCK_FD.get()
+    )
     try:
         if reply.code != 0:
             return _interview_stop(
@@ -1860,6 +1892,9 @@ def _interview_reconcile_published(
         source = brief_input.inspect_brief(final)
     except brief_input.BriefInputError as exc:
         return _interview_stop(state, f"recovery: inspect_brief: {exc}")
+    guard = _engineer_guard(state, ops, spec) or _engineer_source_mismatch(spec, source)
+    if guard is not None:
+        return _interview_stop(state, guard)
     state.brief = source.as_state()
     _interview_of(state)["completed_at"] = datetime.now(UTC).isoformat(
         timespec="seconds"
@@ -1910,6 +1945,10 @@ def attach_session(
     state = load(run_id)
     if state.interview is None:
         raise ValueError("run has no Need stage")
+    if state.interview.get("frame") == "engineer":
+        raise ValueError(
+            "--session for engineer is forbidden: session id is written before the call (§11.4.5)"
+        )
     if state.interview.get("session_id") is not None:
         raise ValueError("session_id already recorded — session replacement is forbidden")
     if op_status(state, INTERVIEW_START) != "started":
@@ -1919,7 +1958,9 @@ def attach_session(
     spec = iv.InterviewSpec.from_state(state.interview)
     probe = run_dir(run_id) / "brief-input" / ".attach.tmp"
     probe.parent.mkdir(parents=True, exist_ok=True)
-    reply = ops.discovery_brief(session_id, str(probe), str(run_dir(run_id)))
+    reply = ops.discovery_brief(
+        session_id, str(probe), str(run_dir(run_id)), lock_fd=lock.fd
+    )
     # `cmd_brief` of the neighbor writes artifact (`write_artifact`) BEFORE `_emit` at
     # any code except session load failure (discovery `cli.py:267-283`);
     # 1/2 — attach failure, missing file — also failure, not
@@ -1966,6 +2007,8 @@ def _step_interview(state: RunState, ops: Ops) -> bool:
     # Stage entry — single point through which all
     # routes pass.
     (run_dir(state.run_id) / INTERVIEW_FINDINGS).unlink(missing_ok=True)
+    if spec.frame == "engineer":
+        return _step_interview_engineer(state, ops, spec, cwd)
     if op_status(state, INTERVIEW_START) != "completed":
         if (
             state.interview.get("session_id") is None
@@ -1982,14 +2025,8 @@ def _step_interview(state: RunState, ops: Ops) -> bool:
             )
             return False
         _ensure_started(state, INTERVIEW_START)
-        if spec.frame == "engineer" and spec.upstream_blob is None:
-            return _interview_stop(state, ENGINEER_BLOCKED)
         reply = ops.discovery_start(
-            spec.frame,
-            spec.target,
-            spec.traces_to,
-            _upstream_path(state, spec),
-            cwd,
+            spec.frame, spec.target, spec.traces_to, None, cwd, lock_fd=_LOCK_FD.get()
         )
         if reply.code != 20:
             return _interview_stop(
@@ -2005,6 +2042,110 @@ def _step_interview(state: RunState, ops: Ops) -> bool:
     return _interview_poll(state, ops, spec, cwd)
 
 
+def _step_interview_engineer(
+    state: RunState, ops: Ops, spec: iv.InterviewSpec, cwd: str
+) -> bool:
+    """§11.4.5: engineer — write-ahead id, re-check, `start`/recovery."""
+    guard = _engineer_guard(state, ops, spec)
+    if guard is not None:
+        return _interview_stop(state, guard)
+    if op_status(state, INTERVIEW_START) == "completed":
+        return _interview_poll(state, ops, spec, cwd)
+    sid = iv.engineer_session_id(state.run_id)
+    if op_status(state, INTERVIEW_START) == "started":
+        return _engineer_recover(state, ops, cwd, sid)
+    # Write-ahead: id and `interview-start: started` — in one record BEFORE the call.
+    _interview_of(state)["session_id"] = sid
+    op_start(state, INTERVIEW_START, session_id=sid)
+    reply = ops.discovery_start(
+        "engineer",
+        spec.target,
+        None,
+        str(run_dir(state.run_id) / iv.UPSTREAM_REL),
+        cwd,
+        session_id=sid,
+        lock_fd=_LOCK_FD.get(),
+    )
+    if reply.code != 20 or reply.envelope["next_action"].get("session_id") != sid:
+        reason = reply.envelope.get("operation", {}).get("reason", "")
+        return _interview_stop(state, f"start returned {reply.code}: {reason}")
+    state.status = "waiting_interview"
+    op_complete(state, INTERVIEW_START, session_id=sid)
+    _print_answer_hint(state, reply)
+    return False
+
+
+def _engineer_recover(state: RunState, ops: Ops, cwd: str, sid: str) -> bool:
+    """§11.4.5 recovery: `status` only; no second `start`.
+
+    20/0/10/11 — session with our id exists, but its upstream cannot be verified
+    via public interface (discovery#63): stop. Other — unknown: stop.
+    """
+    reply = ops.discovery_status(sid, cwd, lock_fd=_LOCK_FD.get())
+    if reply.code in (20, 0, 10, 11):
+        print(
+            "_step_interview: session with run id exists, but its upstream cannot "
+            "be verified via public interface (discovery#63) — to continue: "
+            "--new-run --ws-id <fresh-id>"
+        )
+        return _interview_stop(state, f"session_unverifiable: status {reply.code}")
+    print(
+        "_step_interview: session state unknown — check discovery launch "
+        "and $DISCOVERY_HOME and retry the command, or --new-run "
+        "--ws-id <fresh-id>"
+    )
+    reason = reply.envelope.get("operation", {}).get("reason", "")
+    return _interview_stop(state, f"session_state_unknown: {reason}")
+
+
+def _engineer_guard(state: RunState, ops: Ops, spec: iv.InterviewSpec) -> str | None:
+    """§11.4.3–§11.4.5: before EVERY neighbor access and before publication.
+
+    Nothing from `run.json`, except the act address (`approval_pr`) and reference
+    `upstream_blob`, participates in the decision: the durable copy is re-read and
+    verified against the act re-derived from the forge (§11.1.2). Customer — `None`.
+    """
+    if spec.frame != "engineer":
+        return None
+    interview = _interview_of(state)
+    expected = iv.engineer_session_id(state.run_id)
+    recorded = interview.get("session_id")
+    # Empty id is allowed only BEFORE write-ahead of first `start`; after — exactly
+    # `s-<run_id>-e` (deleted/reset id does not redirect the run).
+    if recorded is None and op_status(state, INTERVIEW_START) != "new":
+        return "session_id_mismatch: id deleted after write-ahead"
+    if recorded is not None and recorded != expected:
+        return f"session_id_mismatch: {recorded!r} ≠ {expected!r}"
+    copy = run_dir(state.run_id) / iv.UPSTREAM_REL
+    try:
+        data = copy.read_bytes()
+    except OSError as exc:
+        return f"upstream_blob_mismatch: upstream.md not readable ({exc})"
+    if blob_sha1_bytes(data) != spec.upstream_blob:
+        return "upstream_blob_mismatch: durable upstream.md ≠ upstream_blob"
+    act = brief_provenance.read_act(ops, state.repo_slug, int(interview["approval_pr"]))
+    if isinstance(act, brief_provenance.Refusal):
+        return f"{act.reason}: {act.detail}"
+    for refusal in (
+        brief_provenance.check_operator_brief(act, data.decode("utf-8")),
+        brief_provenance.check_policy(ops, act),
+    ):
+        if isinstance(refusal, brief_provenance.Refusal):
+            return f"{refusal.reason}: {refusal.detail}"
+    return None
+
+
+def _engineer_source_mismatch(
+    spec: iv.InterviewSpec, source: brief_input.BriefSource
+) -> str | None:
+    """Published source layer carries exactly the pinned upstream (T43)."""
+    if spec.frame != "engineer":
+        return None
+    if dict(source.source_blobs).get("discovery-customer") != spec.upstream_blob:
+        return "upstream_blob_mismatch: source layer of brief ≠ upstream_blob"
+    return None
+
+
 def _step_branch(state: RunState, ops: Ops) -> bool:
     """S1: branch `spec/<ws_id>-behaviour`; `ensure_branch` is idempotent.
```

```diff
diff --git a/governance/ops.py b/governance/ops.py
index 5a4a69e..280c13f 100644
--- a/governance/ops.py
+++ b/governance/ops.py
@@ -35,7 +35,6 @@ from governance.decomposition_guard import DELIVERABLE_KINDS
 from governance.facts import Fact, Outcome, unavailable
 
 DEVTOOLS_ROOT = Path(__file__).resolve().parent.parent
-ENGINEER_BLOCKED = "engineer route awaits discovery#49 (upstream intake at start)"
 REVIEW_GH_CONFIG_DIR = Path.home() / ".config" / "review"
 
 _PR_URL_RE = re.compile(r"/pull/(\d+)")
```

```diff
diff --git a/governance/spec_loop.py b/governance/spec_loop.py
index bc01db2..281fd22 100644
--- a/governance/spec_loop.py
+++ b/governance/spec_loop.py
@@ -902,7 +902,11 @@ def _dispatch(state: rs.RunState, ops, lock: run_lock.RunLock) -> int:
             return _deliver_phase(after, ops)
         return _report_state(after)
     if state.status in ("waiting_interview", "stopped_interview"):
-        if state.interview and state.interview.get("session_id") is None:
+        if (
+            state.interview
+            and state.interview.get("frame") != "engineer"
+            and state.interview.get("session_id") is None
+        ):
             # Orphan — Need stage coordinates without a recorded session.
             # `runner.resume` would also refuse to call discovery, but the button
             # checks this ITSELF and does not make the call at all (ruling 2, Task 10):
```

- [ ] **Step 4: Run — PASS** — `uv run --frozen --group governance pytest tests/test_governance_runner.py tests/test_governance_spec_loop.py -q` → 449 passed (verified on task revision); mutations: `close_fds=False` in gh call + inherited descriptor — caught by both T38 tests; `check_operator_brief` in re-check, re-check before publication, copy blob check, id check, write-ahead, recovery-without-start, `lock_fd` in `start`, "orphan" rule (runner and spec-loop) — caught (verified; for the "orphan" rule the test is selected explicitly — narrow `-k` did not catch it).

- [ ] **Step 5: Commit** — `feat(need): engineer stage — write-ahead id, re-checks, recovery (§11.4.3–§11.4.5)`.

---

### Task 10: E1 verifies `upstream.md` source layer against `upstream_blob`

**Files:**
- Modify: `governance/runner.py` (`_step_materialize_brief`)
- Test: `tests/test_governance_runner.py`

- [ ] **Step 1: Tests** (T43: intact upstream — passes; tampering after publication —
`stopped_author`; descriptor ≠ `upstream_blob` — `upstream_blob_mismatch`; plus the
engineer-stage matrix from part B review (B5): T28 — confirmation chain after the second one, T29 —
forged local confirmation does not mask drift, T30 — act address in ledger is re-read
from forge, confirmation deleted OR edited after resume —
drift stop (mutation "edit not counted" caught), T35 — policy change
after `completed_at` does not stop (Q2), T41 — `status` without envelope — hard stop):

```diff
diff --git a/tests/test_governance_runner.py b/tests/test_governance_runner.py
index 5e6a95d..7ab0d3f 100644
--- a/tests/test_governance_runner.py
+++ b/tests/test_governance_runner.py
@@ -9961,3 +9961,177 @@ def test_git_and_gh_children_do_not_hold_the_lock(  # T38 (git/gh-children
         subprocess.run([str(bin_dir / "git")], pass_fds=(lock.fd,), check=True)
     lines = out.read_text(encoding="utf-8").splitlines()
     assert lines == ["git:", "gh:", f"git:{lock.fd}"]
+
+
+# --- §11.4.4 in E1: source layer carries the pinned upstream (Task 10, part B) ---
+
+
+def _published_engineer(tmp_path, monkeypatch, run_id):
+    ops, _ = _engineer_run(
+        tmp_path,
+        monkeypatch,
+        run_id,
+        [
+            ("start", _eng_reply(20, run_id)),
+            ("status", _eng_reply(0, run_id)),
+            ("brief", _eng_reply(0, run_id)),
+        ],
+    )
+    return ops, locked_runner.resume(run_id, ops)
+
+
+def _findings(run_id: str) -> str:
+    path = rs.run_dir(run_id) / "brief-findings.txt"
+    return path.read_text(encoding="utf-8") if path.exists() else ""
+
+
+def _rerun_e1(run_id: str, ops) -> object:
+    st = rs.load(run_id)
+    st.status = "running"
+    st.ops.pop(runner.wave_key(st, "materialize-brief"), None)
+    rs.save(st)
+    return locked_runner.resume(run_id, ops)
+
+
+def test_e1_proceeds_with_intact_upstream(
+    tmp_path, runs_root, monkeypatch
+) -> None:  # T43
+    ops, state = _published_engineer(tmp_path, monkeypatch, "r-f1")
+    assert state.interview["completed_at"]
+    assert "upstream_blob_mismatch" not in _findings("r-f1")
+    _rerun_e1("r-f1", ops)
+    assert "upstream_blob_mismatch" not in _findings("r-f1")
+
+
+def test_e1_refuses_tampered_upstream_after_publication(  # T43 twin
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    ops, _ = _published_engineer(tmp_path, monkeypatch, "r-f2")
+    (rs.run_dir("r-f2") / iv.UPSTREAM_REL).write_text("tampered", encoding="utf-8")
+    after = _rerun_e1("r-f2", ops)
+    assert after.status == "stopped_author"
+    assert "GC-BRIEF-SOURCE" in _findings("r-f2")
+
+
+def test_e1_refuses_descriptor_not_matching_upstream_blob(
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    ops, _ = _published_engineer(tmp_path, monkeypatch, "r-f3")
+    st = rs.load("r-f3")
+    st.interview["upstream_blob"] = "0" * 40
+    rs.save(st)
+    after = _rerun_e1("r-f3", ops)
+    assert after.status == "stopped_author"
+    assert "upstream_blob_mismatch" in _findings("r-f3")
+
+
+# --- review of part B, round 1 (B5): engineer stage matrix ---
+
+
+def test_reconfirm_sequence_continues_after_second_reconfirm(  # T28 fully
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    ops, _ = _engineer_run(
+        tmp_path,
+        monkeypatch,
+        "r-g1",
+        [
+            ("start", _eng_reply(20, "r-g1")),
+            ("status", _eng_reply(20, "r-g1")),
+            ("status", _eng_reply(20, "r-g1")),
+        ],
+    )
+    ops.forge.add_policy(C1)
+    assert locked_runner.resume("r-g1", ops).status == "stopped_interview"
+    ops.forge.reconfirm(C1, created="2026-10-09T00:00:00Z")
+    assert locked_runner.resume("r-g1", ops).status == "waiting_interview"
+    ops.forge.add_policy(C2)
+    assert locked_runner.resume("r-g1", ops).status == "stopped_interview"
+    ops.forge.reconfirm(C2, created="2026-10-10T00:00:00Z")
+    assert locked_runner.resume("r-g1", ops).status == "waiting_interview"
+
+
+def test_forged_local_confirmation_does_not_mask_drift(  # T29
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    ops, _ = _engineer_run(
+        tmp_path, monkeypatch, "r-g2", [("start", _eng_reply(20, "r-g2"))]
+    )
+    ops.forge.add_policy(C1)
+    st = rs.load("r-g2")
+    st.interview["approval"]["act_policy_sha"] = C1
+    st.interview["working_policy"] = C1
+    st.ops["upstream-policy-reconfirm"] = {"status": "completed", "to": C1}
+    rs.save(st)
+    calls = len(ops.discovery_calls)
+    assert locked_runner.resume("r-g2", ops).status == "stopped_interview"
+    assert len(ops.discovery_calls) == calls
+    assert _stop_reason("r-g2").startswith("upstream_policy_drift")
+
+
+def test_act_address_changed_in_ledger_is_rechecked_from_forge(  # T30
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    ops, _ = _engineer_run(
+        tmp_path, monkeypatch, "r-g3", [("start", _eng_reply(20, "r-g3"))]
+    )
+    st = rs.load("r-g3")
+    st.interview["approval_pr"] = 99  # no such brief-PR exists
+    rs.save(st)
+    calls = len(ops.discovery_calls)
+    assert locked_runner.resume("r-g3", ops).status == "stopped_interview"
+    assert len(ops.discovery_calls) == calls
+
+
+@pytest.mark.parametrize("how", ["deleted", "edited"])
+def test_reconfirm_deleted_or_edited_on_resume_stops(
+    tmp_path, runs_root, monkeypatch, how
+) -> None:  # T30
+    import dataclasses
+
+    ops, _ = _engineer_run(
+        tmp_path,
+        monkeypatch,
+        "r-g4",
+        [("start", _eng_reply(20, "r-g4")), ("status", _eng_reply(20, "r-g4"))],
+    )
+    ops.forge.add_policy(C1)
+    ops.forge.reconfirm(C1)
+    assert locked_runner.resume("r-g4", ops).status == "waiting_interview"
+    if how == "deleted":
+        ops.forge.comments[7] = []
+    else:  # edited after resume — no longer counts
+        ops.forge.comments[7] = [
+            dataclasses.replace(c, last_edited_at="2026-10-09T02:00:00Z")
+            for c in ops.forge.comments[7]
+        ]
+    assert locked_runner.resume("r-g4", ops).status == "stopped_interview"
+    assert _stop_reason("r-g4").startswith("upstream_policy_drift")
+
+
+def test_policy_change_after_completed_at_does_not_stop(  # T35 (Q2)
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    ops, state = _published_engineer(tmp_path, monkeypatch, "r-g5")
+    assert state.interview["completed_at"]
+    ops.forge.add_policy(C1)
+    after = _rerun_e1("r-g5", ops)
+    assert after.status != "stopped_interview"
+    assert "upstream_blob_mismatch" not in _findings("r-g5")
+
+
+def test_recovery_status_without_envelope_is_hard_stop(  # T41
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    no_envelope = iv.parse_reply(2, "", "")  # neighbor argparse error without stdout
+    assert no_envelope.code == 1
+    ops, _ = _engineer_run(
+        tmp_path,
+        monkeypatch,
+        "r-g6",
+        [("start", _eng_reply(1, "r-g6")), ("status", no_envelope)],
+    )
+    state = locked_runner.resume("r-g6", ops)
+    assert state.status == "stopped_interview"
+    assert [c[0] for c in ops.discovery_calls] == ["start", "status"]
+    assert _stop_reason("r-g6").startswith("session_state_unknown")
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

```diff
diff --git a/governance/runner.py b/governance/runner.py
index 42ee704..1fb5639 100644
--- a/governance/runner.py
+++ b/governance/runner.py
@@ -2229,6 +2229,15 @@ def _step_materialize_brief(state: RunState, ops: Ops) -> bool:
             state,
             "durable intake bytes do not match descriptor in run.json",
         )
+    interview = state.interview or {}
+    if interview.get("frame") == "engineer" and dict(source.source_blobs).get(
+        "discovery-customer"
+    ) != interview.get("upstream_blob"):
+        # §11.4.4: source layer carries exactly the pinned upstream, also after
+        # publication (Q2: policy is no longer re-checked, bytes — yes).
+        return _brief_stop(
+            state, "upstream_blob_mismatch: upstream.md of source layer ≠ upstream_blob"
+        )
 
     if op_status(state, key) == "completed":
         try:
```

- [ ] **Step 4: Run — PASS** — `uv run --frozen --group governance pytest tests/test_governance_runner.py -q -k "e1_ or upstream or reconfirm or policy or recovery or forged or act_address"` → 28 passed; check mutation — caught (verified).

- [ ] **Step 5: Commit** — `feat(need): E1 verifies upstream.md source layer against upstream_blob (§11.4.4)`.

---

### Task 11: `brief-propose`

**Files:**
- Create: `governance/brief_tools.py` (`propose`, CLI), `tests/test_brief_tools.py`
- Modify: `governance/ops.py` (`create_pr(..., base=None)`), `Makefile`

**Interfaces:**
- Produces: `brief_branch(ws_id)`, `proposal_dir(state)`, `expected_request(state,
  brief_text, policy_sha)`, `propose(run_id, ops) -> int`, `BriefToolError(retry)`.

- [ ] **Step 1: Tests** (T47 — each window of §11.3 p.4, incl. open PR without drift (no
warning) and with drift (pin kept, drift reported); T48 — one table of foreign content forms
(`run_id`, `ws_id`, `policy.repo|ref|path`, `purpose`, brief bytes, no request,
pin — not a version, extra file) run over ALL three recovery paths — merged
PR, open PR, branch without PR — with refusal reason check and absence of commit/push/PR;
counterpart — untouched content on each path; T49 — preconditions; unavailability —
retry; dirty tree — refused before git; T21b — common request defect set for found PR;
B3: set of changed paths verified BEFORE push (extra path, e.g. from pre-commit, —
refused without push); compare and recovery — by SHA of verified head, not branch name;
head of created/found PR must match the verified one; push or PR creation failure —
retry, repeat creates only PR without new commit):

```diff
diff --git a/tests/test_brief_tools.py b/tests/test_brief_tools.py
new file mode 100644
index 0000000..6463f5c
--- /dev/null
+++ b/tests/test_brief_tools.py
@@ -0,0 +1,493 @@
+"""Brief-route wrappers (§11.3, §11.5, §11.3 p.6) on the forge stand."""
+
+from __future__ import annotations
+
+from dataclasses import dataclass, field, replace
+from pathlib import Path
+
+import pytest
+
+from governance import approval_request as ar
+from governance import brief_tools as bt
+from governance import interview as iv
+from governance import run_state as rs
+from governance.brief_facts import BriefPrFacts
+from governance.facts import Fact, Outcome, unavailable
+from governance.stale_adapter import blob_sha1_bytes
+from tests.forge_fake import (
+    BASE,
+    C1,
+    DIR,
+    DRAFT,
+    HEAD,
+    MERGE,
+    REPO,
+    FakeForge,
+    P,
+    consistent_world,
+    request,
+)
+
+RUN_ID = "WS-1-abc123"
+BRANCH = "brief/WS-1"
+FILES = ((f"{DIR}/brief.md", "added"), (f"{DIR}/{ar.FILE_NAME}", "added"))
+
+
+@dataclass
+class ToolOps(FakeForge):
+    """Forge stand + git effects of wrappers (log `calls`)."""
+
+    calls: list[tuple] = field(default_factory=list)
+    remote_heads: dict[str, str] = field(default_factory=dict)
+    dirty: bool = False
+    next_pr: int = 42
+    push_error: str | None = None
+
+    def remote_branch_head_fact(self, repo_slug: str, branch: str) -> Fact[str]:
+        if "remote" in self.unavailable_facts:
+            return unavailable("remote")
+        sha = self.remote_heads.get(branch)
+        if sha is None:
+            return Fact(Outcome.ABSENT, None, "no branch")
+        return Fact(Outcome.FOUND, sha, "branch")
+
+    def is_dirty(self, target_dir: str) -> bool:
+        return self.dirty
+
+    def fetch_branch(self, target_dir: str, branch: str) -> bool:
+        self.calls.append(("fetch_branch", branch))
+        return True
+
+    def switch_to(self, target_dir: str, branch: str, start_point: str) -> None:
+        self.calls.append(("switch_to", branch, start_point))
+
+    def commit_paths(self, target_dir, paths, message, force_paths=()) -> None:
+        self.calls.append(("commit_paths", tuple(paths)))
+        root = Path(target_dir)
+        for path in paths:
+            self.files[(HEAD, path)] = (root / path).read_text(encoding="utf-8")
+
+    create_error: str | None = None
+    #: Head with which the forge will open the PR (branch shift between check and PR).
+    pr_head: str | None = None
+
+    #: Paths that the local commit changes beyond the proposal (hook, etc.).
+    extra_changed: tuple[str, ...] = ()
+
+    def changed_paths(self, target_dir: str, base_branch: str):
+        committed = next(c for c in reversed(self.calls) if c[0] == "commit_paths")
+        return BASE, [*committed[1], *self.extra_changed]
+
+    def head_sha(self, target_dir: str, branch: str) -> str:
+        return HEAD
+
+    def push_branch(self, target_dir: str, branch: str) -> None:
+        if self.push_error:
+            raise RuntimeError(self.push_error)
+        self.calls.append(("push_branch", branch))
+        self.remote_heads[branch] = HEAD
+        self.compare[(BASE, branch)] = FILES
+
+    def create_pr(
+        self,
+        target_dir,
+        repo_slug,
+        branch,
+        title,
+        body,
+        label,
+        *,
+        draft=False,
+        base=None,
+    ) -> int:
+        if self.create_error:
+            raise RuntimeError(self.create_error)
+        self.calls.append(("create_pr", branch, label, base, body))
+        head = self.pr_head or self.remote_heads.get(branch, HEAD)
+        self.prs[self.next_pr] = BriefPrFacts(
+            self.next_pr, "OPEN", base or "", branch, head, FILES, None, None, None
+        )
+        return self.next_pr
+
+
+@pytest.fixture()
+def runs_root(tmp_path, monkeypatch) -> Path:
+    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
+    return tmp_path / "runs"
+
+
+def _brief_ready_run(
+    tmp_path: Path, status: str = "brief_ready", text: str = DRAFT
+) -> None:
+    target = tmp_path / "target"
+    target.mkdir(exist_ok=True)
+    state = rs.new_run(
+        subject="s",
+        repo="alpha",
+        repo_slug=REPO,
+        ws_id="WS-1",
+        target_dir=str(target),
+        bundle_dir="workstreams/WS-1/spec",
+        profile="profiles/team-exp.yaml",
+        run_id=RUN_ID,
+        merge_authority="human",
+        interview={
+            **iv.InterviewSpec(
+                "customer", "po", REPO, None, None, brief_only=True
+            ).as_state(),
+            "session_id": "s-1",
+            "brief_blob": blob_sha1_bytes(text.encode()),
+        },
+    )
+    state.status = status
+    brief = rs.run_dir(RUN_ID) / iv.BRIEF_REL
+    brief.parent.mkdir(parents=True, exist_ok=True)
+    brief.write_text(text, encoding="utf-8")
+    rs.save(state)
+
+
+def _ops(monkeypatch, *, with_pr: bool = False) -> ToolOps:
+    world = consistent_world(monkeypatch)
+    ops = ToolOps()
+    ops.files.update(world.files)
+    ops.policy_versions.update(world.policy_versions)
+    ops.policy_head = world.policy_head
+    if with_pr:
+        ops.prs.update(world.prs)
+    return ops
+
+
+# --- §11.3: brief-propose (Task 11) ---
+
+
+def test_nothing_exists_creates_two_file_pr(
+    tmp_path, runs_root, monkeypatch
+) -> None:  # T47
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch)
+    assert bt.propose(RUN_ID, ops) == 42
+    assert ("switch_to", BRANCH, BASE) in ops.calls  # from immutable forge base SHA
+    commit = next(c for c in ops.calls if c[0] == "commit_paths")
+    assert sorted(commit[1]) == sorted(p for p, _ in FILES)
+    pr = next(c for c in ops.calls if c[0] == "create_pr")
+    assert pr[1:4] == (BRANCH, "human-merge-required", "main")
+    assert f"policy: andrei-shtanakov/approval-policy@{P}" in pr[4]
+    written = ar.parse(ops.files[(HEAD, f"{DIR}/{ar.FILE_NAME}")])
+    assert written == request()
+
+
+def test_merged_pr_with_our_content_is_reported(
+    tmp_path, runs_root, monkeypatch, capsys
+) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch, with_pr=True)
+    assert bt.propose(RUN_ID, ops) == 7
+    assert not any(c[0] in ("create_pr", "push_branch") for c in ops.calls)
+    assert "already merged" in capsys.readouterr().out
+
+
+def test_open_pr_with_drifted_pin_keeps_pin_and_warns(
+    tmp_path, runs_root, monkeypatch, capsys
+) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch, with_pr=True)
+    ops.prs[7] = replace(
+        ops.prs[7], state="OPEN", merged_by=None, merged_at=None, merge_commit=None
+    )
+    ops.add_policy(C1)  # current version moved ahead
+    assert bt.propose(RUN_ID, ops) == 7
+    out = capsys.readouterr().out
+    assert "open" in out and "--repropose" in out
+    assert not any(c[0] == "create_pr" for c in ops.calls)
+
+
+def test_open_pr_without_drift_is_reported_without_warning(  # T47
+    tmp_path, runs_root, monkeypatch, capsys
+) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch, with_pr=True)
+    ops.prs[7] = replace(
+        ops.prs[7], state="OPEN", merged_by=None, merged_at=None, merge_commit=None
+    )
+    assert bt.propose(RUN_ID, ops) == 7
+    out = capsys.readouterr().out
+    assert "open" in out and "WARNING" not in out
+    assert not any(c[0] in ("create_pr", "push_branch") for c in ops.calls)
+
+
+def test_closed_pr_refuses_with_repropose_hint(
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch, with_pr=True)
+    ops.prs[7] = replace(
+        ops.prs[7], state="CLOSED", merged_by=None, merged_at=None, merge_commit=None
+    )
+    with pytest.raises(bt.BriefToolError, match="--repropose"):
+        bt.propose(RUN_ID, ops)
+
+
+def test_branch_without_pr_creates_only_pr(tmp_path, runs_root, monkeypatch) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch)
+    ops.remote_heads[BRANCH] = HEAD
+    ops.compare[(BASE, HEAD)] = FILES
+    assert bt.propose(RUN_ID, ops) == 42
+    assert not any(c[0] in ("commit_paths", "push_branch") for c in ops.calls)
+
+
+def test_branch_without_pr_after_base_moved_is_still_ours(
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch)
+    ops.default_branch = replace(ops.default_branch, sha="f2" * 20)  # base moved ahead
+    ops.remote_heads[BRANCH] = HEAD
+    ops.compare[("f2" * 20, HEAD)] = FILES  # compare judges from merge-base
+    assert bt.propose(RUN_ID, ops) == 42
+
+
+def test_branch_with_foreign_files_refuses(tmp_path, runs_root, monkeypatch) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch)
+    ops.remote_heads[BRANCH] = HEAD
+    ops.compare[(BASE, HEAD)] = FILES + (("x.txt", "added"),)
+    with pytest.raises(bt.BriefToolError, match="foreign"):
+        bt.propose(RUN_ID, ops)
+
+
+def test_foreign_file_in_base_refuses(tmp_path, runs_root, monkeypatch) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch)
+    ops.files[(BASE, f"{DIR}/brief.md")] = "foreign brief"
+    with pytest.raises(bt.BriefToolError, match="foreign"):
+        bt.propose(RUN_ID, ops)
+    assert not any(c[0] == "switch_to" for c in ops.calls)
+
+
+def test_two_prs_on_branch_is_ambiguous(tmp_path, runs_root, monkeypatch) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch, with_pr=True)
+    ops.prs[8] = ops.prs[7]
+    with pytest.raises(bt.BriefToolError, match="ambiguous"):
+        bt.propose(RUN_ID, ops)
+
+
+_REQ = f"{DIR}/{ar.FILE_NAME}"
+_BRIEF = f"{DIR}/brief.md"
+
+
+def _request_at(**changes):
+    return lambda ops, sha: ops.files.__setitem__(
+        (sha, _REQ), ar.render(request(**changes))
+    )
+
+
+def _extra_file(ops, sha) -> None:
+    if 7 in ops.prs:
+        ops.set_pr(files=FILES + (("x.txt", "added"),))
+    else:
+        ops.compare[(BASE, HEAD)] = FILES + (("x.txt", "added"),)
+
+
+#: (id, corruption of proposal content by its SHA, refusal phrase) — T48.
+_FOREIGN = [
+    ("run_id", _request_at(run_id="WS-1-other"), "not about this run"),
+    ("ws_id", _request_at(ws_id="WS-2"), "not about this run"),
+    ("policy_repo", _request_at(policy_repo="o/other"), "not about this run"),
+    ("policy_ref", _request_at(policy_ref="dev"), "not about this run"),
+    ("policy_path", _request_at(policy_path="x.env"), "not about this run"),
+    (
+        "purpose",
+        lambda ops, sha: ops.files.__setitem__(
+            (sha, _REQ),
+            ops.files[(sha, _REQ)].replace("discovery-brief-approval\n", "x\n", 1),
+        ),
+        "request of found proposal",
+    ),
+    (
+        "brief_bytes",
+        lambda ops, sha: ops.files.__setitem__((sha, _BRIEF), DRAFT + "\n"),
+        "≠ run's brief",
+    ),
+    ("no_request", lambda ops, sha: ops.files.pop((sha, _REQ)), "without brief or request"),
+    (
+        "not_a_version",
+        lambda ops, sha: ops.policy_versions.__setitem__(P, False),
+        "not a version",
+    ),
+    ("extra_file", _extra_file, "foreign"),
+]
+#: Recovery paths §11.3 p.4: (id, SHA, where the proposal lies).
+_PATHS = ["merged-pr", "open-pr", "branch-without-pr"]
+
+
+def _proposal_world(monkeypatch, path: str) -> tuple[ToolOps, str]:
+    if path == "branch-without-pr":
+        ops = _ops(monkeypatch)
+        ops.remote_heads[BRANCH] = HEAD
+        ops.compare[(BASE, HEAD)] = FILES
+        return ops, HEAD
+    ops = _ops(monkeypatch, with_pr=True)
+    if path == "open-pr":
+        ops.prs[7] = replace(
+            ops.prs[7], state="OPEN", merged_by=None, merged_at=None, merge_commit=None
+        )
+        return ops, HEAD
+    return ops, MERGE
+
+
+@pytest.mark.parametrize("path", _PATHS)
+def test_found_proposal_with_our_content_is_ours(  # T48 twin
+    tmp_path, runs_root, monkeypatch, path
+) -> None:
+    _brief_ready_run(tmp_path)
+    ops, _ = _proposal_world(monkeypatch, path)
+    assert bt.propose(RUN_ID, ops) == (42 if path == "branch-without-pr" else 7)
+    assert not any(c[0] in ("commit_paths", "push_branch") for c in ops.calls)
+
+
+@pytest.mark.parametrize("path", _PATHS)
+@pytest.mark.parametrize(
+    ("spoil", "phrase"),
+    [(f, p) for _, f, p in _FOREIGN],
+    ids=[i for i, _, _ in _FOREIGN],
+)
+def test_found_proposal_with_foreign_content_refuses(  # T48 (each field — a pair)
+    tmp_path, runs_root, monkeypatch, path, spoil, phrase
+) -> None:
+    _brief_ready_run(tmp_path)
+    ops, sha = _proposal_world(monkeypatch, path)
+    spoil(ops, sha)
+    with pytest.raises(bt.BriefToolError, match=phrase):
+        bt.propose(RUN_ID, ops)
+    effects = ("create_pr", "commit_paths", "push_branch")
+    assert not any(c[0] in effects for c in ops.calls)
+
+
+@pytest.mark.parametrize("bad", ["not_ready", "approved", "blob"])
+def test_run_preconditions(tmp_path, runs_root, monkeypatch, bad) -> None:  # T49
+    if bad == "not_ready":
+        _brief_ready_run(tmp_path, status="waiting_interview")
+    elif bad == "approved":
+        from tests.forge_fake import SIGNED
+
+        _brief_ready_run(tmp_path, text=SIGNED)
+    else:
+        _brief_ready_run(tmp_path)
+        (rs.run_dir(RUN_ID) / iv.BRIEF_REL).write_text(DRAFT + "\n", encoding="utf-8")
+    with pytest.raises(bt.BriefToolError):
+        bt.propose(RUN_ID, _ops(monkeypatch))
+
+
+def test_forge_unavailable_is_retry(tmp_path, runs_root, monkeypatch) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch)
+    ops.unavailable_facts.add("find")
+    with pytest.raises(bt.BriefToolError) as exc:
+        bt.propose(RUN_ID, ops)
+    assert exc.value.retry
+
+
+def test_dirty_target_refuses_before_git(tmp_path, runs_root, monkeypatch) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch)
+    ops.dirty = True
+    with pytest.raises(bt.BriefToolError, match="dirty"):
+        bt.propose(RUN_ID, ops)
+    assert not any(c[0] == "switch_to" for c in ops.calls)
+
+
+# --- review of part B, round 1: B3 and failure windows (T47/T48) ---
+
+from tests.approval_request_cases import DEFECTS  # noqa: E402
+
+
+def test_branch_moved_between_check_and_pr_is_not_success(  # B3
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch)
+    ops.remote_heads[BRANCH] = HEAD
+    ops.compare[(BASE, HEAD)] = FILES
+    ops.pr_head = "f0" * 20  # branch shifted to the same set of paths
+    with pytest.raises(bt.BriefToolError, match="NOT valid"):
+        bt.propose(RUN_ID, ops)
+
+
+def test_recovery_compares_files_at_the_checked_sha(  # B3
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch)
+    ops.remote_heads[BRANCH] = HEAD
+    ops.compare[(BASE, BRANCH)] = FILES  # by branch name — not valid
+    with pytest.raises(bt.BriefToolError):  # compare by HEAD SHA not set → retry
+        bt.propose(RUN_ID, ops)
+    ops.compare[(BASE, HEAD)] = FILES
+    assert bt.propose(RUN_ID, ops) == 42
+
+
+def test_push_failure_is_retry_and_rerun_recovers(
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch)
+    ops.push_error = "rejected: fetch first"
+    with pytest.raises(bt.BriefToolError) as exc:
+        bt.propose(RUN_ID, ops)
+    assert exc.value.retry and not any(c[0] == "create_pr" for c in ops.calls)
+    ops.push_error = None
+    assert bt.propose(RUN_ID, ops) == 42
+
+
+def test_create_pr_failure_then_rerun_creates_only_pr(
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch)
+    ops.create_error = "HTTP 502"
+    with pytest.raises(bt.BriefToolError) as exc:
+        bt.propose(RUN_ID, ops)
+    assert exc.value.retry and BRANCH in ops.remote_heads
+    ops.create_error = None
+    ops.compare[(BASE, HEAD)] = FILES
+    commits = sum(1 for c in ops.calls if c[0] == "commit_paths")
+    assert bt.propose(RUN_ID, ops) == 42
+    assert (
+        sum(1 for c in ops.calls if c[0] == "commit_paths") == commits
+    )  # without new commit
+
+
+@pytest.mark.parametrize("field", ["policy_ref", "policy_path"])
+def test_found_pr_with_foreign_policy_coordinates_refuses(  # T48 (fields ref/path)
+    tmp_path, runs_root, monkeypatch, field
+) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch, with_pr=True)
+    value = "dev" if field == "policy_ref" else "x.env"
+    ops.files[(MERGE, f"{DIR}/{ar.FILE_NAME}")] = ar.render(request(**{field: value}))
+    with pytest.raises(bt.BriefToolError):
+        bt.propose(RUN_ID, ops)
+
+
+@pytest.mark.parametrize(("case", "mutate", "_m"), DEFECTS, ids=[d[0] for d in DEFECTS])
+def test_found_pr_with_ambiguous_request_refuses(  # T21b through propose
+    tmp_path, runs_root, monkeypatch, case, mutate, _m
+) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch, with_pr=True)
+    ops.files[(MERGE, f"{DIR}/{ar.FILE_NAME}")] = mutate(ar.render(request()))
+    with pytest.raises(bt.BriefToolError):
+        bt.propose(RUN_ID, ops)
+
+
+def test_local_commit_with_extra_path_refuses_before_push(  # B3 (before push)
+    tmp_path, runs_root, monkeypatch
+) -> None:
+    _brief_ready_run(tmp_path)
+    ops = _ops(monkeypatch)
+    ops.extra_changed = (".pre-commit-generated",)
+    with pytest.raises(bt.BriefToolError, match="not a proposal"):
+        bt.propose(RUN_ID, ops)
+    assert not any(c[0] == "push_branch" for c in ops.calls)
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

```diff
diff --git a/governance/brief_tools.py b/governance/brief_tools.py
new file mode 100644
index 0000000..18e73a8
--- /dev/null
+++ b/governance/brief_tools.py
@@ -0,0 +1,316 @@
+"""Brief-route wrappers (need-stage spec §11.3, §11.5, §11.3 p.6).
+
+`propose` — brief-PR (brief + approval request) from customer run in
+`brief_ready`; `approve` — mirror of human merge via
+`discovery approve`; `check-merge` — brief-PR request check before
+human merge (`human-merge.sh`). No wrapper has a ledger:
+proposal state is in the forge, repeat recovers by reading it.
+
+CLI: `python -m governance.brief_tools {propose,approve,check-merge} …`;
+Exit codes: 0 — result available; 1 — refusal; 2 — fact not established (retry);
+3 — request check refusal (`check-merge`).
+"""
+
+from __future__ import annotations
+
+import argparse
+import subprocess
+import sys
+from pathlib import Path
+
+from governance import (
+    approval_facts,
+    approval_request,
+    brief_input,
+    discovery_approval,
+    policy_rule,
+)
+from governance import interview as iv
+from governance import run_lock as rl
+from governance import run_state as rs
+from governance.approval_request import ApprovalRequest
+from governance.facts import Outcome
+from governance.stale_adapter import blob_sha1_bytes
+
+LABEL = "human-merge-required"
+APPROVED_REL = "brief-approval/customer-brief.md"
+
+
+class BriefToolError(RuntimeError):
+    """Wrapper refusal; `retry` — forge fact not established."""
+
+    def __init__(self, message: str, *, retry: bool = False) -> None:
+        super().__init__(message)
+        self.retry = retry
+
+
+def brief_branch(ws_id: str) -> str:
+    """Branch of brief-PR (§11.3 p.2)."""
+    return f"brief/{ws_id}"
+
+
+def proposal_dir(state: rs.RunState) -> str:
+    """Proposal directory in target repo: `<bundle_dir>/00-discovery`."""
+    return f"{state.bundle_dir}/00-discovery"
+
+
+def expected_request(
+    state: rs.RunState, brief_text: str, policy_sha: str
+) -> ApprovalRequest:
+    """Request of this run with pin `policy_sha` (§11.3 p.3)."""
+    repo, ref, path = policy_rule.policy_source()
+    return ApprovalRequest(
+        brief_self_hash=discovery_approval.self_hash(brief_text),
+        policy_repo=repo,
+        policy_ref=ref,
+        policy_path=path,
+        policy_sha=policy_sha,
+        run_id=state.run_id,
+        ws_id=state.ws_id,
+    )
+
+
+def _fact(fact, what: str):
+    if fact.outcome is Outcome.UNAVAILABLE:
+        raise BriefToolError(f"{what}: {fact.detail} — retry", retry=True)
+    return fact
+
+
+def _current_policy(ops) -> str:
+    snapshot = approval_facts.policy_snapshot(ops, pinned_sha=None)
+    _fact(snapshot, "signing policy")
+    if snapshot.outcome is not Outcome.FOUND:
+        raise BriefToolError(f"signing policy not established: {snapshot.detail}")
+    return snapshot.value.sha
+
+
+def _ready_brief(state: rs.RunState) -> tuple[bytes, str]:
+    """§11.3 p.1: `brief_ready`, blob matches, brief passes E1, `status: draft`."""
+    if state.status != "brief_ready":
+        raise BriefToolError(
+            f"run {state.run_id} has status {state.status}, brief_ready required "
+            "(customer --brief-only)"
+        )
+    path = rs.run_dir(state.run_id) / iv.BRIEF_REL
+    data = path.read_bytes()
+    if blob_sha1_bytes(data) != (state.interview or {}).get("brief_blob"):
+        raise BriefToolError(
+            "brief.md of run ≠ brief_blob — brief modified after publication"
+        )
+    try:
+        brief_input.inspect_brief(path)
+    except brief_input.BriefInputError as exc:
+        raise BriefToolError(f"brief does not pass inspect_brief: {exc}") from exc
+    text = data.decode("utf-8")
+    if discovery_approval.verify(text) != discovery_approval.DEBT_STATUS:
+        raise BriefToolError("brief already carries signature — nothing to propose")
+    return data, text
+
+
+def _matches(
+    ops, state: rs.RunState, sha: str, files, brief_text: str, dir_: str
+) -> str:
+    """Found proposal is OURS (§11.3 p.4); return its original policy pin.
+
+    File list, brief bytes and ALL request fields except `policy.sha`
+    are compared with expected; `policy.sha` — policy source version.
+    """
+    if set(files) != _expected_files(dir_) or len(files) != 2:
+        raise BriefToolError(f"found proposal changes {list(files)} — foreign")
+    brief = _fact(
+        ops.repo_file_fact(state.repo_slug, sha, f"{dir_}/{approval_request.BRIEF}"),
+        "proposal brief",
+    )
+    req_text = _fact(
+        ops.repo_file_fact(
+            state.repo_slug, sha, f"{dir_}/{approval_request.FILE_NAME}"
+        ),
+        "proposal request",
+    )
+    if brief.outcome is not Outcome.FOUND or req_text.outcome is not Outcome.FOUND:
+        raise BriefToolError(f"proposal @{sha} without brief or request — foreign")
+    if brief.value != brief_text:
+        raise BriefToolError("brief of found proposal ≠ run brief — foreign")
+    try:
+        req = approval_request.parse(req_text.value)
+    except approval_request.RequestError as exc:
+        raise BriefToolError(f"request of found proposal: {exc}") from exc
+    if req != expected_request(state, brief_text, req.policy_sha):
+        raise BriefToolError("request of found proposal is not about this run — foreign")
+    repo, ref, path = policy_rule.policy_source()
+    version = _fact(ops.policy_version_fact_at(repo, ref, path, req.policy_sha), "pin")
+    if version.value is not True:
+        raise BriefToolError(f"proposal pin {req.policy_sha} — not a policy version")
+    return req.policy_sha
+
+
+def _existing_pr(ops, state, number: int, brief_text: str, dir_: str) -> int:
+    facts = _fact(ops.brief_pr_fact(state.repo_slug, number), f"PR #{number}").value
+    sha = facts.merge_commit if facts.state == "MERGED" else facts.head_sha
+    pin = _matches(ops, state, sha, facts.files, brief_text, dir_)
+    if facts.state == "CLOSED":
+        raise BriefToolError(
+            f"brief-PR #{number} closed without merge — new proposal: --repropose "
+            "(outside E2)"
+        )
+    if facts.state == "MERGED":
+        print(
+            f"brief-PR #{number} already merged — next step: "
+            f"make brief-approve RUN={state.run_id} PR={number}"
+        )
+        return number
+    print(f"brief-PR #{number} open")
+    if pin != _current_policy(ops):
+        print(
+            f"WARNING: request policy pin {pin} ≠ current version — "
+            "human-merge will refuse before merge; --repropose required (outside E2)"
+        )
+    return number
+
+
+def _expected_files(dir_: str) -> set[tuple[str, str]]:
+    return {
+        (f"{dir_}/{approval_request.BRIEF}", "added"),
+        (f"{dir_}/{approval_request.FILE_NAME}", "added"),
+    }
+
+
+def _create(ops, state, branch: str, data: bytes, brief_text: str, dir_: str) -> int:
+    default = _fact(
+        ops.default_branch_fact(state.repo_slug), "default branch"
+    ).value
+    for name in (approval_request.BRIEF, approval_request.FILE_NAME):
+        present = _fact(
+            ops.repo_file_fact(state.repo_slug, default.sha, f"{dir_}/{name}"),
+            f"{dir_}/{name} in base",
+        )
+        if present.outcome is Outcome.FOUND:
+            raise BriefToolError(f"base already has {dir_}/{name} — foreign brief")
+    target = Path(state.target_dir)
+    if ops.is_dirty(state.target_dir):
+        raise BriefToolError(f"{target} is dirty — proposal not created")
+    request = expected_request(state, brief_text, _current_policy(ops))
+    ops.fetch_branch(state.target_dir, default.name)
+    ops.switch_to(state.target_dir, branch, default.sha)
+    paths = [f"{dir_}/{approval_request.BRIEF}", f"{dir_}/{approval_request.FILE_NAME}"]
+    (target / dir_).mkdir(parents=True, exist_ok=True)
+    (target / paths[0]).write_bytes(data)
+    (target / paths[1]).write_text(approval_request.render(request), encoding="utf-8")
+    ops.commit_paths(
+        state.target_dir,
+        paths,
+        f"brief: approval request for discovery-brief {state.ws_id}",
+    )
+    # Before push (review of part B, B3): local commit over base changes exactly
+    # two proposal paths; its SHA — what the future PR must carry.
+    _, changed = ops.changed_paths(state.target_dir, default.name)
+    if sorted(changed) != sorted(paths):
+        raise BriefToolError(f"proposal commit changes {changed} — not a proposal")
+    head = ops.head_sha(state.target_dir, branch)
+    try:
+        ops.push_branch(state.target_dir, branch)
+    except RuntimeError as exc:
+        raise BriefToolError(
+            f"push {branch} failed ({exc}) — retry: make brief-propose "
+            f"RUN={state.run_id}",
+            retry=True,
+        ) from exc
+    return _open_pr(ops, state, branch, default, request.policy_sha, head)
+
+
+def _open_pr(ops, state, branch: str, default, policy_sha: str, head: str) -> int:
+    """PR on branch verified by SHA `head`; head of created PR must be it.
+
+    Branch is mutable: between check and creation it could have been shifted. PR with
+    a different head is not declared a result — this is a failure with the PR number.
+    """
+    repo = policy_rule.policy_source()[0]
+    body = (
+        "Discovery-brief approval act (D5): merging this PR with human account from "
+        "signing policy — this is the brief signature, not governance-node approval.\n\n"
+        f"policy: {repo}@{policy_sha}\n\n"
+        "If target ruleset requires approving review — before merge: "
+        f"`sh review-pr.sh {state.repo} <this PR>`.\n"
+        "Merge: `make human-merge ARGS='<repo> <this PR>'`; then "
+        f"`make brief-approve RUN={state.run_id} PR=<this PR>`.\n"
+    )
+    try:
+        number = ops.create_pr(
+            state.target_dir,
+            state.repo_slug,
+            branch,
+            f"brief: approval of discovery-brief {state.ws_id}",
+            body,
+            LABEL,
+            base=default.name,
+        )
+    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
+        raise BriefToolError(
+            f"PR not created ({exc}) — retry: make brief-propose RUN={state.run_id} "
+            "(branch already on forge, retry will only create PR)",
+            retry=True,
+        ) from exc
+    created = _fact(ops.brief_pr_fact(state.repo_slug, number), f"PR #{number}").value
+    if created.head_sha != head:
+        raise BriefToolError(
+            f"brief-PR #{number} created with head {created.head_sha}, checked "
+            f"{head} — branch was shifted; proposal is NOT valid, resolve manually"
+        )
+    print(f"brief-PR #{number} created")
+    return number
+
+
+def propose(run_id: str, ops) -> int:
+    """§11.3: brief-PR from `brief_ready`; repeat recovers via the forge."""
+    with rl.run_lock(run_id):
+        state = rs.load(run_id)
+        data, brief_text = _ready_brief(state)
+        dir_ = proposal_dir(state)
+        branch = brief_branch(state.ws_id)
+        found = _fact(ops.find_brief_pr_fact(state.repo_slug, branch), "branch PR").value
+        if len(found) > 1:
+            raise BriefToolError(f"ambiguous: branch {branch} has multiple PRs {found}")
+        if found:
+            return _existing_pr(ops, state, found[0], brief_text, dir_)
+        head = ops.remote_branch_head_fact(state.repo_slug, branch)
+        _fact(head, f"branch {branch}")
+        if head.outcome is Outcome.FOUND:
+            # Window "push exists, no PR": file list and content — both by
+            # ONE immutable head SHA (review of part B, B3).
+            default = _fact(
+                ops.default_branch_fact(state.repo_slug), "default branch"
+            ).value
+            files = _fact(
+                ops.compare_files_fact(state.repo_slug, default.sha, head.value),
+                "diff",
+            ).value
+            pin = _matches(ops, state, head.value, files, brief_text, dir_)
+            return _open_pr(ops, state, branch, default, pin, head.value)
+        return _create(ops, state, branch, data, brief_text, dir_)
+
+
+def main(argv: list[str] | None = None) -> int:
+    """CLI for brief-route wrappers."""
+    parser = argparse.ArgumentParser(prog="brief_tools")
+    sub = parser.add_subparsers(dest="command", required=True)
+    p_propose = sub.add_parser("propose", help="brief-PR from customer run")
+    p_propose.add_argument("--run", required=True)
+    args = parser.parse_args(argv)
+    from governance.ops import RealOps
+
+    ops = RealOps()
+    try:
+        if args.command == "propose":
+            propose(args.run, ops)
+            return 0
+    except rl.LockBusy as exc:
+        print(f"brief-tools: {exc}", file=sys.stderr)
+        return 1
+    except BriefToolError as exc:
+        print(f"brief-tools: {exc}", file=sys.stderr)
+        return 2 if exc.retry else 1
+    return 1
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

```diff
diff --git a/governance/ops.py b/governance/ops.py
index 280c13f..415ccab 100644
--- a/governance/ops.py
+++ b/governance/ops.py
@@ -171,6 +171,7 @@ class Ops(Protocol):
         label: str,
         *,
         draft: bool = False,
+        base: str | None = None,
     ) -> int: ...
 
     def create_draft_pr(
@@ -1550,8 +1551,12 @@ class RealOps(BriefFactsMixin):
         label: str,
         *,
         draft: bool = False,
+        base: str | None = None,
     ) -> int:
-        """gh pr create [--draft] [--label <label>] -R <slug>; number from URL.
+        """gh pr create [--draft] [--label <label>] [--base <base>] -R <slug>; number from URL.
+
+        `base` — explicit base (brief-PR, §11.3): without it gh takes the default branch
+        at call time, and the caller already read it from the forge.
 
         Empty ``label`` is not passed at all (owner decision 2026-08-31:
         label `codex-review` is no longer applied — it triggered a paid
@@ -1572,6 +1577,7 @@ class RealOps(BriefFactsMixin):
         """
         draft_args = ["--draft"] if draft else []
         label_args = ["--label", label] if label else []
+        base_args = ["--base", base] if base else []
         done = subprocess.run(
             [
                 "gh",
@@ -1587,6 +1593,7 @@ class RealOps(BriefFactsMixin):
                 "--body",
                 body,
                 *label_args,
+                *base_args,
             ],
             cwd=target_dir,
             capture_output=True,
```

```diff
diff --git a/Makefile b/Makefile
index e82c967..c6af73f 100644
--- a/Makefile
+++ b/Makefile
@@ -16,7 +16,7 @@ WORKSPACE ?= ..
 MANIFEST ?= $(WORKSPACE)/ai-orchestrators-workspace/workspace-manifest.toml
 
 .DEFAULT_GOAL := help
-.PHONY: help status fetch pull dirty branches bootstrap drift conformance catalog-fixtures graph-drift plan-check plan-check-selftest todo-context todo-work plan-check-fixture inbox issues morning evening snapshot fleet-report today salvage config-policy install arch-freshness arch-freshness-read behaviour-run spec-loop behaviour-console behaviour-tasks accept-pr preflight edge-check selfcheck selfcheck-dogfood criteria-close conductor
+.PHONY: help status fetch pull dirty branches bootstrap drift conformance catalog-fixtures graph-drift plan-check plan-check-selftest todo-context todo-work plan-check-fixture inbox issues morning evening snapshot fleet-report today salvage config-policy install arch-freshness arch-freshness-read behaviour-run spec-loop behaviour-console behaviour-tasks brief-propose brief-approve accept-pr preflight edge-check selfcheck selfcheck-dogfood criteria-close conductor
 
 help:
 	@echo "Targets:"
@@ -51,6 +51,7 @@ help:
 	@echo "  make behaviour-run ARGS=… — governance runner CLI: start|resume|verify|status (uv + governance group)"
 	@echo "  make criteria-close ARGS='--run <id> [--product-sha <sha>]' — workstream closure by bundle oracle (slice 2a: proposal → merge (human for manual criteria) → stamp accepted; exits 0/2/4/5/6; no bypass flag)"
 	@echo "  make spec-loop SUBJECT='…' REPO=… — operator button: start → bundle merge (human) → node approval (human, --approve-node) → repeat same command → deliver tasks-spec → approve (human); merge-authority strictly human, ambiguities — fail-closed (--run-id/--ws-id via ARGS)"
+	@echo "  make brief-propose RUN=<customer-run> — brief-PR (brief + approval request) from a run in brief_ready; merge — human (make human-merge), then make brief-approve (need-stage spec §11.3)"
 	@echo "  make spec-loop … ARGS='--legacy' — REFUSED with named reason (S13, 2026-09-23): old bundle-PR path removed from execution; --waves accepted and changes nothing; historical ledgers read as before (make behaviour-console)"
 	@echo "  make spec-loop ARGS='--need --frame customer --stakeholder <role>' — Need stage instead of ready --brief: launches discovery interview, run parks in waiting_interview and prints stakeholder reply command; reply outside spec-loop and repeat same command with --run-id <id> (engineer frame refused until discovery#49)"
 	@echo "  make behaviour-console ARGS=… — governance console TUI (uv + governance group)"
@@ -105,6 +106,7 @@ behaviour-console: ; @uv run --frozen --group governance python -m governance.co
 behaviour-tasks: ; @uv run --frozen --group governance python -m governance.task_bridge $(ARGS)
 accept-pr: ; @uv run --frozen python -m governance.accept_pr $(ARGS)
 human-merge: ; @sh ./human-merge.sh $(ARGS)
+brief-propose: ; @uv run --frozen python -m governance.brief_tools propose --run "$(RUN)"
 preflight: ; @uv run --frozen python ./spec_run_preflight.py $(ARGS)
 edge-check:  ; @uv run --frozen python ./edge_check.py $(ARGS)
 conductor: ; @uv run --frozen python -m conductor $(ARGS) --root $(WORKSPACE)
```

- [ ] **Step 4: Run — PASS** — `uv run --frozen --group governance pytest tests/test_brief_tools.py -q` → 69 passed; mutations (request fields, brief bytes, foreign file in base, dirty tree, `base`, `brief_ready`, pin — not a version, ambiguity; after B3 — path check before push, PR head check) — caught (verified).

- [ ] **Step 5: Commit** — `feat(need): brief-propose — brief-PR with request, recovery by forge (§11.3)`.

---

### Task 12: `brief-approve`

**Files:**
- Modify: `governance/brief_tools.py` (`approve`, `_judge_approve`, CLI), `Makefile`
- Test: `tests/test_brief_tools.py`

**Interfaces:**
- Produces: `approve(run_id, pr, ops) -> Path` (signed file
  `run_dir/brief-approval/customer-brief.md`); `APPROVED_REL`.

- [ ] **Step 1: Tests** (T44, T44a, T44b, T45 for each code, T46 — policy change during
call and unavailability after; idempotent repeat; foreign file in place; PR from another run;
T45 — code 0, but written envelope does not mirror merge — refused; T21b — common
request defect set; T37 — `brief-propose`/`brief-approve`
with busy lock: code 1, `run.json` not read, run tree byte-for-byte unchanged):

```diff
diff --git a/tests/test_brief_tools.py b/tests/test_brief_tools.py
index 6463f5c..38ffe3e 100644
--- a/tests/test_brief_tools.py
+++ b/tests/test_brief_tools.py
@@ -42,6 +42,30 @@ class ToolOps(FakeForge):
     dirty: bool = False
     next_pr: int = 42
     push_error: str | None = None
+    #: (code, what to write to file or None, reason) — `discovery approve` reply.
+    approve_reply: tuple[int, str | None, str] = (0, None, "")
+    approve_calls: int = 0
+    after_approve: object = None
+
+    def discovery_approve(self, brief_path, repo, pr, path, cwd, *, lock_fd=None):
+        from governance import interview as _iv
+
+        self.approve_calls += 1
+        code, text, reason = self.approve_reply
+        if text is not None:
+            Path(brief_path).write_text(text, encoding="utf-8")
+        if callable(self.after_approve):
+            self.after_approve()
+        envelope = {
+            "lifecycle": "complete",
+            "gate": "fail" if code == 10 else "pass",
+            "readiness": "incomplete" if code == 11 else "ready",
+            "next_action": {},
+            "findings": [],
+            "readiness_findings": [],
+            "operation": {"status": "refused" if code == 2 else "ok", "reason": reason},
+        }
+        return _iv.DiscoveryReply(code, envelope, "")
 
     def remote_branch_head_fact(self, repo_slug: str, branch: str) -> Fact[str]:
         if "remote" in self.unavailable_facts:
@@ -491,3 +515,195 @@ def test_local_commit_with_extra_path_refuses_before_push(  # B3 (before push)
     with pytest.raises(bt.BriefToolError, match="not a proposal"):
         bt.propose(RUN_ID, ops)
     assert not any(c[0] == "push_branch" for c in ops.calls)
+
+
+# --- §11.5: brief-approve (Task 12) ---
+
+from governance import spec_loop  # noqa: E402
+from tests.forge_fake import SIGNED  # noqa: E402
+
+
+@pytest.fixture()
+def approve_env(tmp_path, runs_root, monkeypatch):
+    _brief_ready_run(tmp_path)
+    return _ops(monkeypatch, with_pr=True)
+
+
+def _signed_path() -> Path:
+    return rs.run_dir(RUN_ID) / bt.APPROVED_REL
+
+
+def test_approve_success_prints_engineer_command(approve_env, capsys) -> None:  # T44
+    approve_env.approve_reply = (0, SIGNED, "")
+    path = bt.approve(RUN_ID, 7, approve_env)
+    assert path == _signed_path() and path.read_text(encoding="utf-8") == SIGNED
+    out = capsys.readouterr().out
+    assert "--frame engineer" in out and "--approval-pr 7" in out and "--new-run" in out
+
+
+@pytest.mark.parametrize(
+    ("reply", "phrase"),
+    [
+        ((1, None, "boom"), "unknown"),
+        ((2, DRAFT, "brief_bytes_diverged"), "draft"),
+        ((2, None, "approver_not_authorized"), "not modified"),
+        ((10, SIGNED, ""), "signature written"),
+        ((11, SIGNED, ""), "signature written"),
+        ((0, None, ""), "does not mirror"),
+        (
+            (0, SIGNED.replace("approver: andrei-shtanakov", "approver: someone"), ""),
+            "does not mirror",
+        ),
+    ],
+    ids=[
+        "code1",
+        "diverged",
+        "refused",
+        "code10",
+        "code11",
+        "code0-unsigned",
+        "code0-foreign-envelope",
+    ],
+)
+def test_approve_failures_print_no_engineer_command(  # T45
+    approve_env, capsys, reply, phrase
+) -> None:
+    approve_env.approve_reply = reply
+    with pytest.raises(bt.BriefToolError, match=phrase):
+        bt.approve(RUN_ID, 7, approve_env)
+    assert "--frame engineer" not in capsys.readouterr().out
+
+
+def test_policy_moved_during_approve(approve_env) -> None:  # T46
+    approve_env.approve_reply = (0, SIGNED, "")
+    approve_env.after_approve = lambda: approve_env.add_policy(C1)
+    with pytest.raises(bt.BriefToolError, match="not confirmed"):
+        bt.approve(RUN_ID, 7, approve_env)
+
+
+def test_policy_unavailable_after_approve(approve_env) -> None:  # T46
+    approve_env.approve_reply = (0, SIGNED, "")
+    approve_env.after_approve = lambda: approve_env.unavailable_facts.add("policy")
+    with pytest.raises(bt.BriefToolError, match="not confirmed"):
+        bt.approve(RUN_ID, 7, approve_env)
+
+
+def test_drift_before_first_approve_then_reconfirm(approve_env, capsys) -> None:  # T44a
+    approve_env.add_policy(C1)
+    with pytest.raises(bt.BriefToolError, match="policy-reconfirm:"):
+        bt.approve(RUN_ID, 7, approve_env)
+    assert approve_env.approve_calls == 0
+    approve_env.reconfirm(C1)
+    approve_env.approve_reply = (0, SIGNED, "")
+    assert bt.approve(RUN_ID, 7, approve_env) == _signed_path()
+
+
+def test_drift_after_approve_blocks_engineer_until_reconfirm(  # T44b
+    approve_env, tmp_path
+) -> None:
+    approve_env.approve_reply = (0, SIGNED, "")
+    path = bt.approve(RUN_ID, 7, approve_env)
+    approve_env.add_policy(C1)
+    with pytest.raises(spec_loop.SpecLoopError, match="upstream_policy_drift"):
+        spec_loop.engineer_preflight(str(path), 7, REPO, approve_env)
+    approve_env.reconfirm(C1)
+    assert (
+        spec_loop.engineer_preflight(str(path), 7, REPO, approve_env).approval_pr == 7
+    )
+
+
+def test_repeat_after_success_is_idempotent(approve_env) -> None:
+    approve_env.approve_reply = (0, SIGNED, "")
+    bt.approve(RUN_ID, 7, approve_env)
+    before = _signed_path().read_bytes()
+    assert bt.approve(RUN_ID, 7, approve_env) == _signed_path()
+    assert _signed_path().read_bytes() == before
+
+
+@pytest.mark.parametrize("command", ["propose", "approve"])
+def test_busy_run_exits_1_before_reading_state(  # T37 (brief-propose/brief-approve)
+    tmp_path, runs_root, monkeypatch, command
+) -> None:
+    from governance import run_lock
+
+    _brief_ready_run(tmp_path)
+    before = {p: p.read_bytes() for p in rs.run_dir(RUN_ID).rglob("*") if p.is_file()}
+
+    def no_load(run_id):
+        raise AssertionError("run.json read while lock was held")
+
+    monkeypatch.setattr(rs, "load", no_load)
+    argv = [command, "--run", RUN_ID] + (["--pr", "7"] if command == "approve" else [])
+    with run_lock.run_lock(RUN_ID):
+        assert bt.main(argv) == 1
+    after = {p: p.read_bytes() for p in rs.run_dir(RUN_ID).rglob("*") if p.is_file()}
+    assert after == before
+
+
+def test_foreign_file_in_place_refuses(approve_env) -> None:
+    _signed_path().parent.mkdir(parents=True, exist_ok=True)
+    _signed_path().write_text(DRAFT + "\nforeign content\n", encoding="utf-8")
+    with pytest.raises(bt.BriefToolError, match="foreign"):
+        bt.approve(RUN_ID, 7, approve_env)
+    assert approve_env.approve_calls == 0
+
+
+def test_pr_of_another_run_refuses(approve_env) -> None:
+    approve_env.set_pr(
+        files=(
+            ("workstreams/WS-9/spec/00-discovery/brief.md", "added"),
+            (f"workstreams/WS-9/spec/00-discovery/{ar.FILE_NAME}", "added"),
+        )
+    )
+    for name in ("brief.md", ar.FILE_NAME):
+        approve_env.files[(MERGE, f"workstreams/WS-9/spec/00-discovery/{name}")] = (
+            approve_env.files[(MERGE, f"{DIR}/{name}")]
+        )
+    with pytest.raises(bt.BriefToolError, match="not this run's brief"):
+        bt.approve(RUN_ID, 7, approve_env)
+
+
+@pytest.mark.parametrize(("case", "mutate", "_m"), DEFECTS, ids=[d[0] for d in DEFECTS])
+def test_browser_merged_ambiguous_request_refuses(
+    approve_env, case, mutate, _m
+) -> None:  # T21a/b
+    key = (MERGE, f"{DIR}/{ar.FILE_NAME}")
+    approve_env.files[key] = mutate(ar.render(request()))
+    with pytest.raises(bt.BriefToolError):
+        bt.approve(RUN_ID, 7, approve_env)
+    assert approve_env.approve_calls == 0
+
+
+def test_policy_switch_to_reconfirmed_version_during_approve(
+    approve_env,
+) -> None:  # T46
+    """During the call a new version C1 AND its confirmation appeared: check
+    "before" (P) and "after" (C1) both pass, but versions differ — signature could have been
+    written under either. Caught only by "before/after" comparison."""
+    approve_env.approve_reply = (0, SIGNED, "")
+
+    def switch() -> None:
+        approve_env.add_policy(C1)
+        approve_env.reconfirm(C1)
+
+    approve_env.after_approve = switch
+    with pytest.raises(bt.BriefToolError, match="changed during approve"):
+        bt.approve(RUN_ID, 7, approve_env)
+
+
+@pytest.mark.parametrize(
+    ("reason", "writes", "phrase"),
+    [
+        ("pr_not_merged", None, "not modified"),
+        ("approver_not_authorized", None, "not modified"),
+        ("brief_not_in_pr", None, "not modified"),
+        ("brief_bytes_diverged", DRAFT, "draft"),
+    ],
+)
+def test_approve_each_refusal_reason(
+    approve_env, capsys, reason, writes, phrase
+) -> None:  # T45
+    approve_env.approve_reply = (2, writes, reason)
+    with pytest.raises(bt.BriefToolError, match=phrase):
+        bt.approve(RUN_ID, 7, approve_env)
+    assert "--frame engineer" not in capsys.readouterr().out
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

```diff
diff --git a/governance/brief_tools.py b/governance/brief_tools.py
index 18e73a8..d6b88df 100644
--- a/governance/brief_tools.py
+++ b/governance/brief_tools.py
@@ -14,6 +14,7 @@ CLI: `python -m governance.brief_tools {propose,approve,check-merge} …`;
 from __future__ import annotations
 
 import argparse
+import os
 import subprocess
 import sys
 from pathlib import Path
@@ -22,6 +23,7 @@ from governance import (
     approval_facts,
     approval_request,
     brief_input,
+    brief_provenance,
     discovery_approval,
     policy_rule,
 )
@@ -289,12 +291,122 @@ def propose(run_id: str, ops) -> int:
         return _create(ops, state, branch, data, brief_text, dir_)
 
 
+def _policy_or_fail(ops, act: brief_provenance.Act) -> str:
+    got = brief_provenance.check_policy(ops, act)
+    if isinstance(got, brief_provenance.Refusal):
+        raise BriefToolError(got.detail, retry=got.retry)
+    return got.current
+
+
+def _engineer_command(state: rs.RunState, pr: int, path: Path) -> str:
+    return (
+        f"make spec-loop SUBJECT='{state.subject}' REPO={state.repo} ARGS='--need "
+        f"--frame engineer --new-run --ws-id {state.ws_id}-eng --stakeholder "
+        f"<role> --traces-to {path} --approval-pr {pr}'"
+    )
+
+
+def approve(run_id: str, pr: int, ops) -> Path:
+    """§11.5: mirror of human brief-PR merge via `discovery approve`.
+
+    Success requires ALL together: forge act, policy before and after call
+    of the same version, code 0 and re-read file, honestly mirroring the merge.
+    Returns path of the signed file (engineer run input).
+    """
+    with rl.run_lock(run_id) as lock:
+        state = rs.load(run_id)
+        act = brief_provenance.read_act(ops, state.repo_slug, pr)
+        if isinstance(act, brief_provenance.Refusal):
+            raise BriefToolError(act.detail, retry=act.retry)
+        if act.dir != proposal_dir(state):
+            raise BriefToolError(f"PR #{pr} approves {act.dir}, not this run's brief")
+        own = (rs.run_dir(run_id) / iv.BRIEF_REL).read_text(encoding="utf-8")
+        if discovery_approval.self_hash(own) != act.brief_self_hash:
+            raise BriefToolError(f"request PR #{pr} — not about this run's brief")
+        before = _policy_or_fail(ops, act)
+        target = rs.run_dir(run_id) / APPROVED_REL
+        merged = _fact(
+            ops.repo_file_fact(
+                state.repo_slug, act.merge_commit, f"{act.dir}/{approval_request.BRIEF}"
+            ),
+            "brief of merge commit",
+        )
+        if merged.outcome is not Outcome.FOUND:
+            raise BriefToolError(f"brief not found in merge commit: {merged.detail}")
+        if target.exists():
+            current = target.read_text(encoding="utf-8")
+            if discovery_approval.self_hash(current) != act.brief_self_hash:
+                raise BriefToolError(f"{target}: foreign file is in place")
+        else:
+            target.parent.mkdir(parents=True, exist_ok=True)
+            tmp = target.with_name(".customer-brief.tmp")
+            tmp.write_text(merged.value, encoding="utf-8")
+            os.replace(tmp, target)
+        reply = ops.discovery_approve(
+            str(target),
+            state.repo_slug,
+            pr,
+            f"{act.dir}/{approval_request.BRIEF}",
+            str(rs.run_dir(run_id)),
+            lock_fd=lock.fd,
+        )
+        try:
+            after = _policy_or_fail(ops, act)
+        except BriefToolError as exc:
+            raise BriefToolError(
+                f"result not confirmed: signature could have been written under "
+                f"undetermined policy ({exc})",
+                retry=exc.retry,
+            ) from exc
+        if after != before:
+            raise BriefToolError(
+                f"result not confirmed: policy changed during approve "
+                f"({before} → {after}); signature could have been written — retry"
+            )
+        _judge_approve(reply, target, act)
+        print("signed; next step:")
+        print("  " + _engineer_command(state, pr, target))
+        return target
+
+
+def _judge_approve(reply, target: Path, act: brief_provenance.Act) -> None:
+    """Call code — hint for the message; truth — the re-read file (§11.5 p.5)."""
+    reason = reply.envelope.get("operation", {}).get("reason", "")
+    if reply.code == 1:
+        raise BriefToolError(f"approve result unknown: {reason}", retry=True)
+    if reply.code == 2:
+        if reason == "brief_bytes_diverged":
+            raise BriefToolError(
+                "approve: bytes diverged from merged — file rolled back to draft"
+            )
+        raise BriefToolError(f"approve refused ({reason}) — file not modified")
+    if reply.code in (10, 11):
+        axis = "linter rejects brief" if reply.code == 10 else "readiness=incomplete"
+        raise BriefToolError(
+            f"approve returned {reply.code}: signature written, but {axis} — engineer "
+            "will not accept such upstream"
+        )
+    data = target.read_bytes()
+    refusal = brief_provenance.check_operator_brief(act, data.decode("utf-8"))
+    if refusal is not None:
+        raise BriefToolError(
+            f"approve returned 0, but envelope does not mirror merge: {refusal.detail}"
+        )
+    try:
+        brief_input.check_customer_upstream(target, data)
+    except brief_input.BriefInputError as exc:
+        raise BriefToolError(f"signed brief is not valid as upstream: {exc}") from exc
+
+
 def main(argv: list[str] | None = None) -> int:
     """CLI for brief-route wrappers."""
     parser = argparse.ArgumentParser(prog="brief_tools")
     sub = parser.add_subparsers(dest="command", required=True)
     p_propose = sub.add_parser("propose", help="brief-PR from customer run")
     p_propose.add_argument("--run", required=True)
+    p_approve = sub.add_parser("approve", help="mirror of brief-PR merge")
+    p_approve.add_argument("--run", required=True)
+    p_approve.add_argument("--pr", required=True, type=int)
     args = parser.parse_args(argv)
     from governance.ops import RealOps
 
@@ -303,6 +415,9 @@ def main(argv: list[str] | None = None) -> int:
         if args.command == "propose":
             propose(args.run, ops)
             return 0
+        if args.command == "approve":
+            approve(args.run, args.pr, ops)
+            return 0
     except rl.LockBusy as exc:
         print(f"brief-tools: {exc}", file=sys.stderr)
         return 1
```

```diff
diff --git a/Makefile b/Makefile
index c6af73f..da7c5a3 100644
--- a/Makefile
+++ b/Makefile
@@ -52,6 +52,7 @@ help:
 	@echo "  make criteria-close ARGS='--run <id> [--product-sha <sha>]' — workstream closure by bundle oracle (slice 2a: proposal → merge (human for manual criteria) → stamp accepted; exits 0/2/4/5/6; no bypass flag)"
 	@echo "  make spec-loop SUBJECT='…' REPO=… — operator button: start → bundle merge (human) → node approval (human, --approve-node) → repeat same command → deliver tasks-spec → approve (human); merge-authority strictly human, ambiguities — fail-closed (--run-id/--ws-id via ARGS)"
 	@echo "  make brief-propose RUN=<customer-run> — brief-PR (brief + approval request) from a run in brief_ready; merge — human (make human-merge), then make brief-approve (need-stage spec §11.3)"
+	@echo "  make brief-approve RUN=<customer-run> PR=<brief-PR> — after human brief-PR merge: discovery approve, policy check before and after, print engineer run command (§11.5)"
 	@echo "  make spec-loop … ARGS='--legacy' — REFUSED with named reason (S13, 2026-09-23): old bundle-PR path removed from execution; --waves accepted and changes nothing; historical ledgers read as before (make behaviour-console)"
 	@echo "  make spec-loop ARGS='--need --frame customer --stakeholder <role>' — Need stage instead of ready --brief: launches discovery interview, run parks in waiting_interview and prints stakeholder reply command; reply outside spec-loop and repeat same command with --run-id <id> (engineer frame refused until discovery#49)"
 	@echo "  make behaviour-console ARGS=… — governance console TUI (uv + governance group)"
@@ -107,6 +108,7 @@ behaviour-tasks: ; @uv run --frozen --group governance python -m governance.task
 accept-pr: ; @uv run --frozen python -m governance.accept_pr $(ARGS)
 human-merge: ; @sh ./human-merge.sh $(ARGS)
 brief-propose: ; @uv run --frozen python -m governance.brief_tools propose --run "$(RUN)"
+brief-approve: ; @uv run --frozen python -m governance.brief_tools approve --run "$(RUN)" --pr "$(PR)"
 preflight: ; @uv run --frozen python ./spec_run_preflight.py $(ARGS)
 edge-check:  ; @uv run --frozen python ./edge_check.py $(ARGS)
 conductor: ; @uv run --frozen python -m conductor $(ARGS) --root $(WORKSPACE)
```

- [ ] **Step 4: Run — PASS** — `uv run --frozen --group governance pytest tests/test_brief_tools.py -q` → 105 passed (T45 — each neighbor refusal reason separately; T37 — "read before lock" mutation caught); mutations (policy after, policy before, file judgment at code 0, code 11, run directory, foreign file) — caught (verified; "policy after" caught only by the test for new version AND confirmation appearing during call).

- [ ] **Step 5: Commit** — `feat(need): brief-approve — act mirror with policy check before and after (§11.5)`.

---

### Task 13: `human-merge.sh` verifies brief-PR request by head SHA

**Files:**
- Modify: `governance/brief_tools.py` (`check_merge`, `MergeRefused`, CLI `check-merge`),
  `human-merge.sh`
- Test: `tests/test_brief_tools.py`, `tests/test_human_merge.py` (`uv` stub)

- [ ] **Step 1: Tests** (T50 — each refusal before merge, incl. extra file and policy
coordinates `repo`/`ref`/`path` individually; head change — retry; unavailability —
retry; T21b; body/labels not involved; CLI codes; shell: check by head and merge with same
SHA, checker code 2/3 — no merge, human profile, T50a — candidate and other PRs
do not call checker; B1 — CLI `check-merge` prints to stdout ONLY the policy pin, script
takes it into `brief_pin`, checks 40 hex and for `brief/*` requires `current == brief_pin`,
uses `brief_pin` as merge version; garbage in stdout — no merge):

```diff
diff --git a/tests/test_brief_tools.py b/tests/test_brief_tools.py
index 38ffe3e..9a18751 100644
--- a/tests/test_brief_tools.py
+++ b/tests/test_brief_tools.py
@@ -707,3 +707,109 @@ def test_approve_each_refusal_reason(
     with pytest.raises(bt.BriefToolError, match=phrase):
         bt.approve(RUN_ID, 7, approve_env)
     assert "--frame engineer" not in capsys.readouterr().out
+
+
+# --- §11.3 p.6: check-merge before human merge (Task 13) ---
+
+
+@pytest.fixture()
+def open_pr(monkeypatch) -> ToolOps:
+    ops = _ops(monkeypatch, with_pr=True)
+    ops.prs[7] = replace(
+        ops.prs[7], state="OPEN", merged_by=None, merged_at=None, merge_commit=None
+    )
+    return ops
+
+
+def test_check_merge_accepts_consistent_head(open_pr) -> None:  # T50
+    assert bt.check_merge(REPO, 7, HEAD, open_pr) == P
+
+
+@pytest.mark.parametrize(
+    "spoil",
+    [
+        "no-request",
+        "one-file",
+        "modified",
+        "two-dirs",
+        "coords",
+        "coords-ref",
+        "coords-path",
+        "extra-file",
+        "self-hash",
+        "pin-drift",
+        "not-open",
+        "not-brief-branch",
+        "wrong-base",
+    ],
+)
+def test_check_merge_refusals(open_pr, spoil) -> None:  # T50 (each — a pair with accepts)
+    req_key, brief_key = (HEAD, f"{DIR}/{ar.FILE_NAME}"), (HEAD, f"{DIR}/brief.md")
+    if spoil == "no-request":
+        del open_pr.files[req_key]
+    elif spoil == "one-file":
+        open_pr.set_pr(files=(FILES[0],))
+    elif spoil == "modified":
+        open_pr.set_pr(files=((FILES[0][0], "modified"), FILES[1]))
+    elif spoil == "two-dirs":
+        open_pr.set_pr(files=(("a/00-discovery/brief.md", "added"), FILES[1]))
+    elif spoil == "coords":
+        open_pr.files[req_key] = ar.render(request(policy_repo="o/other"))
+    elif spoil == "coords-ref":
+        open_pr.files[req_key] = ar.render(request(policy_ref="dev"))
+    elif spoil == "coords-path":
+        open_pr.files[req_key] = ar.render(request(policy_path="x.env"))
+    elif spoil == "extra-file":
+        open_pr.set_pr(files=FILES + (("x.txt", "added"),))
+    elif spoil == "self-hash":
+        open_pr.files[brief_key] = DRAFT + "\nedit\n"
+    elif spoil == "pin-drift":
+        open_pr.add_policy(C1)
+    elif spoil == "not-open":
+        open_pr.set_pr(state="CLOSED")
+    elif spoil == "not-brief-branch":
+        open_pr.set_pr(head_ref="feature/x")
+    elif spoil == "wrong-base":
+        open_pr.set_pr(base_ref="side")
+    with pytest.raises(bt.MergeRefused):
+        bt.check_merge(REPO, 7, HEAD, open_pr)
+
+
+@pytest.mark.parametrize(("case", "mutate", "_m"), DEFECTS, ids=[d[0] for d in DEFECTS])
+def test_check_merge_ambiguous_request(open_pr, case, mutate, _m) -> None:  # T21b
+    open_pr.files[(HEAD, f"{DIR}/{ar.FILE_NAME}")] = mutate(ar.render(request()))
+    with pytest.raises(bt.MergeRefused):
+        bt.check_merge(REPO, 7, HEAD, open_pr)
+
+
+def test_check_merge_head_changed_is_retry(open_pr) -> None:  # T50
+    with pytest.raises(bt.BriefToolError) as exc:
+        bt.check_merge(REPO, 7, "9" * 40, open_pr)
+    assert exc.value.retry and not isinstance(exc.value, bt.MergeRefused)
+
+
+@pytest.mark.parametrize("fact", ["pr", "file", "policy", "default"])
+def test_check_merge_unavailable_is_retry(open_pr, fact) -> None:  # T50
+    open_pr.unavailable_facts.add(fact)
+    with pytest.raises(bt.BriefToolError) as exc:
+        bt.check_merge(REPO, 7, HEAD, open_pr)
+    assert exc.value.retry
+
+
+def test_check_merge_ignores_body_and_labels(open_pr) -> None:  # T50, T23
+    # The brief-PR fact contract carries neither body nor labels: proof is only in
+    # the head content; a "correct" body does not save an invalid request.
+    open_pr.files[(HEAD, f"{DIR}/{ar.FILE_NAME}")] = ar.render(request(ws_id="WS-2"))
+    assert "body" not in BriefPrFacts.__dataclass_fields__
+    assert bt.check_merge(REPO, 7, HEAD, open_pr) == P  # ws_id does not link to the run
+
+
+@pytest.mark.parametrize(("exc", "code"), [("MergeRefused", 3), ("retry", 2)])
+def test_check_merge_cli_exit_codes(monkeypatch, capsys, exc, code) -> None:
+    def fake(repo, pr, head, ops):
+        if exc == "MergeRefused":
+            raise bt.MergeRefused("no")
+        raise bt.BriefToolError("network", retry=True)
+
+    monkeypatch.setattr(bt, "check_merge", fake)
+    assert bt.main(["check-merge", "--repo", REPO, "--pr", "7", "--head", HEAD]) == code
```

```diff
diff --git a/tests/test_human_merge.py b/tests/test_human_merge.py
index 002f8d6..056669a 100644
--- a/tests/test_human_merge.py
+++ b/tests/test_human_merge.py
@@ -50,6 +50,14 @@ esac
 """
 
 
+#: `uv` stub: call log (with cwd and profile) and brief-PR checker exit code.
+UV_STUB = """#!/usr/bin/env bash
+echo "cwd=$(pwd) GH_CONFIG_DIR=${GH_CONFIG_DIR:-} uv $*" >> "$GH_STUB_LOG"
+[ "${UV_STUB_EXIT:-0}" = 0 ] && echo "${UV_STUB_PIN:-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa}"
+exit "${UV_STUB_EXIT:-0}"
+"""
+
+
 class Fleet:
     def __init__(self, tmp_path: Path) -> None:
         self.fleet_root = tmp_path / "fleet"
@@ -79,6 +87,9 @@ class Fleet:
         gh = self.stub_bin / "gh"
         gh.write_text(GH_STUB)
         gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
+        uv = self.stub_bin / "uv"
+        uv.write_text(UV_STUB)
+        uv.chmod(uv.stat().st_mode | stat.S_IXUSR)
 
     def env(self, **extra: str) -> dict[str, str]:
         env = os.environ.copy()
@@ -285,3 +296,79 @@ def test_unknown_repo_and_bad_args(fleet: Fleet) -> None:
         check=False,
     )
     assert res.returncode == 2
+
+
+# --- brief-PR (need-stage spec §11.3 p.6) ---
+
+
+def _uv_calls(fleet: Fleet) -> list[str]:
+    return [ln for ln in fleet.calls() if " uv " in f" {ln}"]
+
+
+def test_brief_pr_is_checked_by_head_then_merged_with_same_sha(fleet: Fleet) -> None:
+    res = fleet.run(GH_STUB_HEADREF="brief/WS-1", GH_STUB_BODY="")
+    assert res.returncode == 0, res.stderr
+    (uv,) = _uv_calls(fleet)
+    assert f"cwd={SCRIPT.parent}" in uv
+    assert (
+        "uv run --frozen python -m governance.brief_tools check-merge "
+        f"--repo andrei-shtanakov/demo --pr 7 --head {HEAD_SHA}"
+    ) in uv
+    assert fleet.merge_calls() and f"sha={HEAD_SHA}" in fleet.merge_calls()[0]
+
+
+@pytest.mark.parametrize("code", [2, 3])
+def test_brief_pr_refusal_stops_before_merge(fleet: Fleet, code: int) -> None:
+    res = fleet.run(GH_STUB_HEADREF="brief/WS-1", UV_STUB_EXIT=str(code))
+    assert res.returncode == code
+    assert fleet.merge_calls() == []
+    assert "request did not pass verification" in res.stderr
+
+
+def test_brief_pr_check_runs_under_human_profile(fleet: Fleet, tmp_path: Path) -> None:
+    profile = tmp_path / "gh-human"
+    profile.mkdir()
+    res = fleet.run(GH_STUB_HEADREF="brief/WS-1", HUMAN_GH_CONFIG_DIR=str(profile))
+    assert res.returncode == 0, res.stderr
+    (uv,) = _uv_calls(fleet)
+    assert f"GH_CONFIG_DIR={profile} uv" in uv
+
+
+def test_candidate_and_other_prs_do_not_call_the_brief_check(
+    fleet: Fleet,
+) -> None:  # T50a
+    assert fleet.run().returncode == 0  # candidate (stub default)
+    res = fleet.run(GH_STUB_HEADREF="feature/x", GH_STUB_BODY="")
+    assert res.returncode == 0, res.stderr
+    assert _uv_calls(fleet) == []
+
+
+def test_brief_pr_policy_moved_after_check_refuses(fleet: Fleet) -> None:  # B1
+    """Pin verified together with the request (UV_STUB_PIN) ≠ current version
+    read by shell later: merge is not performed."""
+    res = fleet.run(GH_STUB_HEADREF="brief/WS-1", GH_STUB_POLICY_SHA="b" * 40)
+    assert res.returncode == 3
+    assert fleet.merge_calls() == []
+    assert "after brief-PR check" in res.stderr
+
+
+def test_brief_pr_merger_is_authorized_by_the_checked_pin(fleet: Fleet) -> None:  # B1
+    res = fleet.run(GH_STUB_HEADREF="brief/WS-1")
+    assert res.returncode == 0, res.stderr
+    reads = [c for c in fleet.calls() if "api graphql" in c and "s=" in c]
+    assert reads and all("s=" + "a" * 40 in c for c in reads)
+
+
+def test_brief_pr_without_pin_from_checker_refuses(fleet: Fleet) -> None:
+    res = fleet.run(GH_STUB_HEADREF="brief/WS-1", UV_STUB_PIN="not-a-sha")
+    assert res.returncode == 2 and fleet.merge_calls() == []
+
+
+def test_brief_pr_head_race_then_recheck_of_new_head(fleet: Fleet) -> None:  # T50
+    first = fleet.run(GH_STUB_HEADREF="brief/WS-1", GH_STUB_MERGE_FAIL="1")
+    assert first.returncode == 4  # forge refused: head changed after check
+    new_head = "1" * 40
+    second = fleet.run(GH_STUB_HEADREF="brief/WS-1", GH_STUB_HEADOID=new_head)
+    assert second.returncode == 0, second.stderr
+    assert f"--head {new_head}" in _uv_calls(fleet)[-1]
+    assert f"sha={new_head}" in fleet.merge_calls()[-1]
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

```diff
diff --git a/governance/brief_tools.py b/governance/brief_tools.py
index d6b88df..084c16b 100644
--- a/governance/brief_tools.py
+++ b/governance/brief_tools.py
@@ -398,6 +398,63 @@ def _judge_approve(reply, target: Path, act: brief_provenance.Act) -> None:
         raise BriefToolError(f"signed brief is not valid as upstream: {exc}") from exc
 
 
+class MergeRefused(BriefToolError):
+    """brief-PR request did not pass verification before human merge (code 3)."""
+
+
+def check_merge(repo: str, pr: int, head: str, ops) -> str:
+    """§11.3 p.6: brief-PR check before merge by VERIFIED head `head`.
+
+    Request and brief are read by forge by `head`; caller pins merge with the same
+    SHA. PR body and labels are not involved in the decision. Returns policy pin.
+    """
+    facts = _fact(ops.brief_pr_fact(repo, pr), f"PR #{pr}").value
+    if facts.state != "OPEN":
+        raise MergeRefused(f"brief-PR #{pr} is not open ({facts.state})")
+    if facts.head_sha != head:
+        raise BriefToolError(
+            f"head of PR #{pr} — {facts.head_sha}, checked {head}: recheck",
+            retry=True,
+        )
+    if not facts.head_ref.startswith("brief/"):
+        raise MergeRefused(f"PR #{pr} — not a brief-PR ({facts.head_ref})")
+    default = _fact(ops.default_branch_fact(repo), "default branch").value
+    if facts.base_ref != default.name:
+        raise MergeRefused(f"base of PR #{pr} — {facts.base_ref}, not {default.name}")
+    dir_ = brief_provenance.files_dir(facts)
+    if isinstance(dir_, brief_provenance.Refusal):
+        raise MergeRefused(dir_.detail)
+    texts = {}
+    for name in (approval_request.FILE_NAME, approval_request.BRIEF):
+        fact = _fact(ops.repo_file_fact(repo, head, f"{dir_}/{name}"), name)
+        if fact.outcome is not Outcome.FOUND:
+            raise MergeRefused(f"head of PR has no {dir_}/{name}")
+        texts[name] = fact.value
+    try:
+        req = approval_request.parse(texts[approval_request.FILE_NAME])
+    except approval_request.RequestError as exc:
+        raise MergeRefused(f"request: {exc}") from exc
+    if (
+        req.policy_repo,
+        req.policy_ref,
+        req.policy_path,
+    ) != policy_rule.policy_source():
+        raise MergeRefused("policy coordinates of request ≠ SSOT")
+    try:
+        own = discovery_approval.self_hash(texts[approval_request.BRIEF])
+    except discovery_approval.NotABrief as exc:
+        raise MergeRefused(f"PR brief: {exc}") from exc
+    if own != req.brief_self_hash:
+        raise MergeRefused("brief_self_hash of request ≠ brief of the same head")
+    current = _current_policy(ops)
+    if req.policy_sha != current:
+        raise MergeRefused(
+            f"policy changed after proposal (pin {req.policy_sha}, "
+            f"current {current}) — merge would not create a valid act; --repropose"
+        )
+    return req.policy_sha
+
+
 def main(argv: list[str] | None = None) -> int:
     """CLI for brief-route wrappers."""
     parser = argparse.ArgumentParser(prog="brief_tools")
@@ -407,6 +464,10 @@ def main(argv: list[str] | None = None) -> int:
     p_approve = sub.add_parser("approve", help="mirror of brief-PR merge")
     p_approve.add_argument("--run", required=True)
     p_approve.add_argument("--pr", required=True, type=int)
+    p_check = sub.add_parser("check-merge", help="brief-PR request before merge")
+    p_check.add_argument("--repo", required=True)
+    p_check.add_argument("--pr", required=True, type=int)
+    p_check.add_argument("--head", required=True)
     args = parser.parse_args(argv)
     from governance.ops import RealOps
 
@@ -418,9 +479,19 @@ def main(argv: list[str] | None = None) -> int:
         if args.command == "approve":
             approve(args.run, args.pr, ops)
             return 0
+        if args.command == "check-merge":
+            pin = check_merge(args.repo, args.pr, args.head, ops)
+            # stdout — ONLY the verified pin: human-merge.sh takes it and
+            # uses it to authorize the merger (review of part B, B1).
+            print(f"brief-PR #{args.pr}: request valid", file=sys.stderr)
+            print(pin)
+            return 0
     except rl.LockBusy as exc:
         print(f"brief-tools: {exc}", file=sys.stderr)
         return 1
+    except MergeRefused as exc:
+        print(f"brief-tools: {exc}", file=sys.stderr)
+        return 3
     except BriefToolError as exc:
         print(f"brief-tools: {exc}", file=sys.stderr)
         return 2 if exc.retry else 1
```

```diff
diff --git a/human-merge.sh b/human-merge.sh
index 72c5264..6bdc5e2 100755
--- a/human-merge.sh
+++ b/human-merge.sh
@@ -139,6 +139,32 @@ head_ref=$(printf '%s\n' "$facts" | sed -n '5p')
 [ -n "$head_ref" ] && [ "$head_ref" != "null" ] \
     || die 2 "PR ${slug}#${pr}: head branch name not set — PR type unknown, merge is not performed"
 
+# brief-PR (need-stage spec §11.3 p.6): request is read by forge from the
+# VERIFIED head `head_oid`; merge below is pinned with the same sha= — a change
+# of head between check and merge fails on the forge side. PR body and
+# labels are not involved in the decision. The checker is run from the
+# devtools directory (where the governance package is) under the human profile.
+brief_pin=""
+case "$head_ref" in
+    brief/*)
+        if [ -n "$human_profile" ]; then
+            brief_pin=$(cd "$script_dir" && GH_CONFIG_DIR="$human_profile" uv run --frozen \
+                python -m governance.brief_tools check-merge \
+                --repo "$slug" --pr "$pr" --head "$head_oid") \
+                || die $? "brief-PR ${slug}#${pr}: request did not pass verification — merge is not performed"
+        else
+            brief_pin=$(cd "$script_dir" && uv run --frozen \
+                python -m governance.brief_tools check-merge \
+                --repo "$slug" --pr "$pr" --head "$head_oid") \
+                || die $? "brief-PR ${slug}#${pr}: request did not pass verification — merge is not performed"
+        fi
+        brief_pin=$(printf '%s\n' "$brief_pin" | tail -n 1)
+        case "$brief_pin" in
+            *[!0-9a-f]*|"") die 2 "brief-PR ${slug}#${pr}: checker did not return a policy pin" ;;
+        esac
+        [ "${#brief_pin}" -eq 40 ] || die 2 "brief-PR ${slug}#${pr}: policy pin is not 40 hex"
+        ;;
+esac
 # Login is verified against this policy version. For candidate-PR (branch form —
 # from the same SSOT as merge-pr.sh) version is FIXED by the request and written
 # in the body (`policy: <repo>@<sha>`, written by approve_node): current must
@@ -154,6 +180,12 @@ current=$(gh_h api graphql -f 'query=query($o:String!,$n:String!,$q:String!,$p:S
     --jq '.data.repository.ref.target.history.nodes[0].oid' 2>&1) \
     || die 2 "policy version $p_repo not read: $current"
 case "$head_ref" in
+    brief/*)
+        # Merger is authorized by the pin VERIFIED together with the request; if
+        # the current version moved after check — merge would not create a valid
+        # act (review of part B, B1).
+        [ "$current" = "$brief_pin" ] || die 3 "policy changed after brief-PR check (pin $brief_pin, current $current) — merge will not create a valid act"
+        version="$brief_pin" ;;
     $finalize_glob)
         # finalize — candidate form suffix, checked FIRST: otherwise
         # the candidate-glob would cover it too (same order as in merge-pr.sh).
```

- [ ] **Step 4: Run — PASS** — `uv run --frozen --group governance pytest tests/test_brief_tools.py tests/test_human_merge.py -q` → 170 passed; mutations (branch `brief/*` in script, policy pin, head, self-hash, base) — 5/5 caught (verified).

- [ ] **Step 5: Commit** — `feat(need): human-merge.sh verifies brief-PR request by head SHA (§11.3 p.6)`.

---

### Task 14: Smoke with real discovery, TODO, CLAUDE.md

**Files:**
- Create: `tests/test_engineer_route_smoke.py` (opt-in `DEVTOOLS_DISCOVERY_SMOKE=1`)
- Modify: `TODO.md`, `CLAUDE.md`

```diff
diff --git a/tests/test_engineer_route_smoke.py b/tests/test_engineer_route_smoke.py
new file mode 100644
index 0000000..d41bc13
--- /dev/null
+++ b/tests/test_engineer_route_smoke.py
@@ -0,0 +1,231 @@
+"""Opt-in smoke test for engineer route with REAL discovery (need-stage spec §11.7).
+
+Run: DEVTOOLS_DISCOVERY_SMOKE=1 uv run --frozen --group governance pytest -q
+tests/test_engineer_route_smoke.py
+Without the variable — skip: normal pytest does not depend on the neighbor. Neighbor is taken
+from the same place as `RealOps` takes it (`<devtools>/../discovery`).
+
+- T51: signed brief → `start --upstream --session-id` → question bank →
+  `brief`: final brief references exactly `upstream.md`.
+- T38: run lock lives as long as real `uv → discovery` lives,
+  even when the process that acquired it is killed.
+- T52: two concurrent `start` calls with the same id and different upstreams without our
+  lock — records neighbor behavior for discovery#63 p.3 (not a gate).
+"""
+
+from __future__ import annotations
+
+import os
+import signal
+import subprocess
+import sys
+import time
+from pathlib import Path
+
+import pytest
+import yaml
+
+from governance import brief_input, run_lock
+from governance import interview as iv
+from governance import run_state as rs
+from governance.ops import DEVTOOLS_ROOT, RealOps
+
+pytestmark = pytest.mark.skipif(
+    not os.environ.get("DEVTOOLS_DISCOVERY_SMOKE"),
+    reason="opt-in: DEVTOOLS_DISCOVERY_SMOKE=1",
+)
+
+FIX = Path(__file__).parent / "fixtures" / "discovery_approval"
+SIGNED = (FIX / "signed-brief.md").read_text(encoding="utf-8")
+MUST_FR = ", ".join(f"FR-0{i}" for i in range(1, 9))
+_ANSWERS = {
+    # GC-05 looks for Must-FR upstream id in the brief BODY; feasibility
+    # response text is not rendered into the body — verdict is carried by the system record.
+    "systems": {
+        "text": "system — runner",
+        "entries": [{"id": "S-01", "body": f"runner; feasible {MUST_FR}"}],
+    },
+    "interfaces": {
+        "text": "CLI",
+        "entries": [{"id": "IF-01", "body": "runner CLI", "traces": ["S-01"]}],
+    },
+    "constraints": {
+        "text": "no new dependencies",
+        "entries": [{"id": "CON-01", "body": "no new dependencies"}],
+    },
+    "arch_preferences": {
+        "text": "stdlib",
+        "entries": [{"id": "AP-01", "body": "stdlib", "traces": ["S-01", "CON-01"]}],
+    },
+    "risks": {"text": "races", "entries": [{"id": "RK-01", "body": "races"}]},
+    "feasibility_review": {"text": f"{MUST_FR} feasible"},
+}
+
+
+def _upstream(tmp_path: Path) -> str:
+    path = tmp_path / "run" / "upstream.md"
+    path.parent.mkdir(parents=True, exist_ok=True)
+    path.write_text(SIGNED, encoding="utf-8")
+    return str(path)
+
+
+def test_real_discovery_engineer_loop(tmp_path: Path, monkeypatch) -> None:  # T51
+    monkeypatch.setenv("DISCOVERY_HOME", str(tmp_path / "home"))
+    ops = RealOps()
+    cwd = str(tmp_path / "run")
+    upstream = _upstream(tmp_path)
+    reply = ops.discovery_start(
+        "engineer", "owner/smoke", None, upstream, cwd, session_id="s-smoke-e"
+    )
+    assert reply.code == 20, reply
+    assert reply.envelope["next_action"]["session_id"] == "s-smoke-e"
+    for _ in range(60):
+        action = reply.envelope["next_action"]
+        answer = tmp_path / "answer.yaml"
+        payload = _ANSWERS.get(
+            action.get("coverage_key", ""), {"text": f"answer {MUST_FR}"}
+        )
+        answer.write_text(yaml.safe_dump(payload, allow_unicode=True), "utf-8")
+        got = ops._discovery(
+            ["answer", "--session", "s-smoke-e", "--role", "po", "--file", str(answer)],
+            cwd,
+        )
+        assert got.code in (0, 20, 10, 11), got
+        reply = ops.discovery_status("s-smoke-e", cwd)
+        if reply.code != 20:
+            break
+    out = Path(cwd) / "brief.md"
+    final = ops.discovery_brief("s-smoke-e", str(out), cwd)
+    assert final.code == 0, final.envelope.get("findings")
+    meta = yaml.safe_load(out.read_text(encoding="utf-8").split("---\n")[1])
+    assert meta["traces_to"] == [iv.UPSTREAM_NAME]
+    spec = iv.InterviewSpec("engineer", "po", "owner/smoke", iv.UPSTREAM_NAME, None)
+    assert iv.brief_coordinate_findings(out.read_text(encoding="utf-8"), spec) == []
+    # E1 passes: brief alongside durable upstream.md — source layer of two files.
+    source = brief_input.inspect_brief(out)
+    assert source.source_paths == (
+        "00-discovery/brief.md",
+        "00-discovery/upstream.md",
+    )
+
+
+_HOLDER = """
+import subprocess, sys
+from pathlib import Path
+from governance import run_lock, run_state as rs
+rs.RUNS_ROOT = Path(sys.argv[1])
+read_fd, project, session = int(sys.argv[2]), sys.argv[3], sys.argv[4]
+with run_lock.run_lock("r-smoke") as lock:
+    child = subprocess.Popen(
+        ["uv", "run", "--frozen", "--project", project, "discovery", "answer",
+         "--session", session, "--role", "po", "--file", "-"],
+        stdin=read_fd, pass_fds=(lock.fd,), stdout=subprocess.DEVNULL,
+        stderr=subprocess.DEVNULL,
+    )
+    print(child.pid, flush=True)
+    child.wait()
+"""
+
+
+def test_lock_lives_while_real_discovery_lives(
+    tmp_path: Path, monkeypatch
+) -> None:  # T38
+    monkeypatch.setenv("DISCOVERY_HOME", str(tmp_path / "home"))
+    runs = tmp_path / "runs"
+    monkeypatch.setattr(rs, "RUNS_ROOT", runs)
+    reply = RealOps().discovery_start(
+        "customer", "owner/smoke", None, None, str(tmp_path)
+    )
+    session = reply.envelope["next_action"]["session_id"]
+    read_fd, write_fd = os.pipe()
+    holder = subprocess.Popen(
+        [
+            sys.executable,
+            "-c",
+            _HOLDER,
+            str(runs),
+            str(read_fd),
+            str(DEVTOOLS_ROOT.parent / "discovery"),
+            session,
+        ],
+        pass_fds=(read_fd,),
+        stdout=subprocess.PIPE,
+        text=True,
+        cwd=DEVTOOLS_ROOT,
+        env={**os.environ, "DISCOVERY_HOME": str(tmp_path / "home")},
+    )
+    os.close(read_fd)
+    assert holder.stdout is not None
+    holder.stdout.readline()  # uv → discovery started and waiting for stdin
+    time.sleep(1.0)
+    holder.send_signal(signal.SIGKILL)  # parent that acquired the lock is killed
+    holder.wait()
+    with pytest.raises(run_lock.LockBusy):  # discovery alive — lock is held
+        with run_lock.run_lock("r-smoke"):
+            pass
+    os.close(write_fd)  # EOF: discovery reads stdin to end and exits
+    deadline = time.monotonic() + 30
+    while True:
+        try:
+            with run_lock.run_lock("r-smoke"):
+                break
+        except run_lock.LockBusy:
+            assert time.monotonic() < deadline, "lock not released after exit"
+            time.sleep(0.2)
+
+
+def _signed_variant(name: str) -> str:
+    """Separate correctly signed upstream (neighbor's own `stamp` signature
+    over its own bytes): T52 requires DIFFERENT upstreams for two calls."""
+    from governance import discovery_approval as da
+
+    draft = (FIX / "draft-brief.md").read_text(encoding="utf-8") + "\n" * (
+        1 if name == "a" else 2
+    )
+    event = da._approval.MergeEvent(
+        "andrei-shtanakov", "2026-10-08T10:00:00Z", "c" * 40
+    )
+    return da._approval.stamp(draft, event)
+
+
+@pytest.mark.xfail(
+    strict=False, reason="discovery#63 p.3: reservation completion is not exclusive"
+)
+def test_concurrent_start_same_id_is_exclusive(
+    tmp_path: Path, monkeypatch
+) -> None:  # T52
+    home = tmp_path / "home"
+    monkeypatch.setenv("DISCOVERY_HOME", str(home))
+    project = str(DEVTOOLS_ROOT.parent / "discovery")
+    procs = []
+    for name in ("a", "b"):
+        upstream = tmp_path / name / "upstream.md"
+        upstream.parent.mkdir()
+        upstream.write_text(_signed_variant(name), encoding="utf-8")
+        procs.append(
+            subprocess.Popen(
+                [
+                    "uv",
+                    "run",
+                    "--frozen",
+                    "--project",
+                    project,
+                    "discovery",
+                    "start",
+                    "--frame",
+                    "engineer",
+                    "--target",
+                    "owner/smoke",
+                    "--upstream",
+                    str(upstream),
+                    "--session-id",
+                    "s-race",
+                ],
+                stdout=subprocess.PIPE,
+                stderr=subprocess.PIPE,
+                text=True,
+            )
+        )
+    codes = sorted(p.wait() for p in procs)
+    print(f"codes of two concurrent start calls: {codes}")
+    assert codes.count(20) == 1  # exclusivity — what discovery#63 asks for
```

```diff
diff --git a/TODO.md b/TODO.md
index 7ab21b4..e40982e 100644
--- a/TODO.md
+++ b/TODO.md
@@ -1836,6 +1836,13 @@ spec-runner#334/#335/#336/#337; neighbors — dispatcher#251 (lint-hook).
       Need-stage spec aligned: file deletion is no longer
       tied to transition 20 in either table §5.1 or §5.3.
 - [ ] E2 Engineer route of Need stage: `--frame engineer --traces-to <approved customer-brief>` — preflight with explicit `status: approved` check, durable upstream copy in `brief-input/00-discovery/` with `upstream_blob`, `discovery_start(..., upstream_path)` to the copy; route refuses before run-id while not implemented @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:spec-loop-need-engineer-route
+      **Spec revision 7 (2026-10-08):** route — per §11 of need-stage spec
+      (option A: engineer as a separate run, `--approval-pr`, proofs
+      only via forge, write-ahead id, run lock); plan —
+      `docs/superpowers/plans/2026-10-08-need-stage-engineer-route-plan-{a,b}.md`.
+      Checkbox — after live acceptance §11.8 (provenance guarantee — only
+      engineer `--need`; non-recoverability after losing `start` response before
+      discovery#63 — accepted limitation).
       **Unblocked 2026-09-18.** Waited for p.1 of discovery#49 (upstream intake at
       `start --frame engineer`); neighbor delivered it via PR discovery#50
       (`49dbc2a`, master) together with p.2 — producer item
@@ -1867,6 +1874,10 @@ spec-runner#334/#335/#336/#337; neighbors — dispatcher#251 (lint-hook).
       of the route, same PR.
 
 - [ ] Discovery-brief approval circuit: name the act by which the brief gets `status: approved`, and where it is signed @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:discovery-brief-approval-act
+      **2026-10-08:** "neighbor has no approve subcommand" is outdated — discovery#57
+      delivered `discovery approve`. Remaining on our side — brief-PR with
+      request (`make brief-propose`), `make brief-approve`, request verification in
+      `human-merge.sh` (§11.3, §11.5 of spec); closes together with engineer-route.
       Today the customer → engineer chain within one run relies on
       manual frontmatter edit: `--need` releases brief with `status: draft`
       (D5 of need-stage design — it does not become `approved` automatically),
@@ -1895,6 +1906,14 @@ spec-runner#334/#335/#336/#337; neighbors — dispatcher#251 (lint-hook).
       Does not block code — makes engineer route unreachable without manual
       file edit.
 
+- [ ] Write-ahead session id for customer route too (currently — engineer only, §11.4.5; customer stays on `--session`, §5.3) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:need-customer-write-ahead-id
+- [ ] `--repropose` brief-PR: new proposal when previous was closed without merge or its policy pin is stale (§11.10 Q4, outside E2) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:brief-repropose
+- [ ] Known gap: E1 `--brief` with ready engineer-brief checks only `status: approved` in upstream, not signature provenance (§11 guarantee — only engineer `--need`, §11.10 Q5) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:e1-brief-engineer-provenance
+- [ ] Attaching an existing engineer session by accepted upstream fingerprint instead of `session_unverifiable` stop (§11.4.5) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:need-engineer-session-attach @blocked_by:discovery#63
+      Live measurement 2026-10-08 (smoke T52): two concurrent `start` calls with one id
+      gave `[20, 20]` in two of three runs — reservation completion race at
+      neighbor is real (discovery#63 p.3); our run lock closes it
+      only for own processes.
 - [x] S7 tail control run: a cheap `spec-loop --brief` on a tiny subject proves §9.2 of need-stage spec — the runner ITSELF reached `waiting_human_merge`, bundle-PR merged via `make human-merge` (human account from `AUTHORIZED_APPROVER_ACCOUNTS`, login check), `resume` confirmed the fact and transitioned to S8, S8 `exit=0` (not `merged_unverified`), draft tasks-PR created, approved tasks-spec received; negative control — merge bypassing runner is reconciled by `_reconcile_pr_merged_out_of_band`, not lost @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:s7-control-run — run `review-pr-unreachable-base-coverage-20260921-3f8af3`, this branch's PR
       **Standard path proven live.** Subject — a real open tail
       `@id:review-scope-unreachable-base-coverage`, input `--brief`, target —
```

```diff
diff --git a/CLAUDE.md b/CLAUDE.md
index 223fd57..65f5f83 100644
--- a/CLAUDE.md
+++ b/CLAUDE.md
@@ -52,7 +52,7 @@
 | `check-plan-fields.py` | cross-repo `@blocked_by` graph — catches an item waiting for one already shipped (failure mode R-03) |
 | `check-arch-evidence-freshness.py` | drift of vendored steward prograph-schemas + freshness evidence WS-005; `--read` — overdue ⇒ unknown |
 | `merge-pr.sh` | the only permitted path for agent merge (ADR-ECO-011) — a rule and defense-in-depth, not a security boundary: intentional bypass via direct merge-API is not prevented, the real boundary is only on the forge side (devtools#184); also for `accept-pr` and S7 runner via `Ops.merge`; the script itself and its SSOT `contracts/approval-branches/` are harness-paths (`_HARNESS_PREFIXES`): a PR that touches them is neither reviewed nor merged by the agent, otherwise the circuit would execute the guard from the tested tree. PR from a fork with `--delete-branch` — refusal before merge (fork branch lives in another repo); fourth categorical refusal — diff touching authority-root paths (list — SSOT `contracts/authority-root/v1/paths.env`, also read by `accept_pr` and runner): checks `ai-prosto` profile, refuses on candidate-branch approval requests §I12 and on label `human-merge-required` (finalize-form with ADR-ECO-011 D5 is not a refusal: merged by `--approve-node` pinned to its own envelope), merges directly via `PUT /pulls/{n}/merge` with head pin `sha=` (not `gh pr merge` — design decision 2026-08-30 §8: that one refuses on `BLOCKED` without checking bypass actor); `--expect-head`/`--expect-base` — caller pins, base without `--expect-base` is NOT checked and this is stated aloud; strategies — closed allowlist `--squash\|--merge\|--rebase` (+`--delete-branch`), no free passthrough. Approval branch forms are read from `contracts/approval-branches/v1/patterns.env` — the same file from which `governance/approval_branches.py` builds them |
-| `human-merge.sh` | HUMAN merge trigger on command (ADR-ECO-011 D6): merge from operator profile, `~/.config/review` — refusal; login verified against `approval-policy` by pin from candidate-PR body. **Does not bypass branch protection** — `--admin` absent and will not be added (devtools#277, owner decision 2026-09-23): under ruleset with required review, merge will only pass if PR has a review. In wave mode (the only one since 2026-09-23) it is always present — candidate carries approving edge-check review, and in two live acceptances `--admin` was never needed; the previous path where candidate had no review was removed from execution by the same decision. The command is not called "the only way to perform an act" — that would be a promise the circuit cannot keep |
+| `human-merge.sh` | HUMAN merge trigger on command (ADR-ECO-011 D6): for `brief/*` branches (brief-PR, need-stage spec §11.3 p.6) first `governance.brief_tools check-merge` verifies the approval request by head SHA (request from content, not from body/labels; policy pin == current), merge — pinned to the same head; merge from operator profile, `~/.config/review` — refusal; login verified against `approval-policy` by pin from candidate-PR body. **Does not bypass branch protection** — `--admin` absent and will not be added (devtools#277, owner decision 2026-09-23): under ruleset with required review, merge will only pass if PR has a review. In wave mode (the only one since 2026-09-23) it is always present — candidate carries approving edge-check review, and in two live acceptances `--admin` was never needed; the previous path where candidate had no review was removed from execution by the same decision. The command is not called "the only way to perform an act" — that would be a promise the circuit cannot keep |
 | `review-pr.sh` | terminal PR review run via review-kit of target repo + verdict publication as PR review from ai-prosto (profile `~/.config/review`); reviewer harness is configurable: `--harness claude\|codex` / env / `~/.config/ai-prosto/harness.env` (machine/subscription property, hardcoded default codex); to fresh kit (`local.sh --print-review-cmd`, steward @ a2d7e71) harness is passed via env `REVIEW_HARNESS`/`REVIEW_MODEL`, reviewer string taken from kit (`harness-claude --model …`); kit copy without harness layer only does codex (`REVIEW_CMD` as before), claude on it — refusal "re-vendor the kit" (shim `scripts/harness/claude-review` removed with wave devtools#228, step 2 devtools#222); `--dry-run` — show, do not post; opt-in `--dry-run --write-verdict <file>` → `--use-verdict <file>` transfers the same verified result without a second reviewer call only at exact `head + fp`. Kit diff limits (defaults `build-prompt.sh`: 400000 bytes / 30 files) are raised explicitly: `--max-diff-bytes N`/`--max-diff-files N` (flag > env `REVIEW_MAX_DIFF_BYTES`/`REVIEW_MAX_DIFF_FILES`); one set goes to both kit calls (fingerprint and full run), the fact of raising is printed in the verdict header; S6 runner takes limits from env of `make behaviour-run` call (`RealOps.review` without parameters). Marker literal `codex-terminal-review` — protocol name, NOT a binary: do not rename |
 | `attest-vendor.sh` | deterministic integrity attestation of review-kit vendor copy on wave re-vendor PR (owner decision 2026-09-19) — publishes `--approve` from `ai-prosto` (same profile as `review-pr.sh`), formally closing the approving-review requirement where there is no substantive review needed: subject — byte-for-byte copy of kit files from upstream. PR head materialization and publish profile — same technique as `review-pr.sh` (service ref `refs/attest/pr-<N>`, own, + temporary detached worktree, target repo working tree untouched). No fact determining the outcome comes from the checked PR tree: `# SOURCE: steward @ <sha>` from `scripts/review/PIN` of head (short SHA — format actually accepted in the fleet — resolves to a single commit via `git rev-parse --verify` against trusted `../steward`, Git itself refuses on ambiguous prefix and non-existent commit) — only a sanity provenance check (must exist and be an ancestor of `origin/master` steward), not a comparison anchor. Both PIN completeness (`checksum.sh`, EXTRACTED from CURRENT upstream, not from PR tree — otherwise a PR that narrowed its own checker copy would pass green), and byte/mode comparison (via git objects `ls-tree`: mode + blob-oid, not by checkout) run against CURRENT `origin/master` steward, not against the commit named in PIN — so rollback to an old but valid commit is substantively closed (old bytes won't match today's upstream), and a PR that didn't change the kit stays valid under any external movement of steward master; side effect: while a re-vendor wave is in flight, a real kit change in steward invalidates open wave PRs until re-run. PR range (`base`..head) must lie entirely within kit membership — a foreign path fails with code 3. Delivered `CHANGES_REQUESTED` from `ai-prosto` is not silenced by a synthetic approve; repeat on the same head is idempotent (dedup by own marker). Body names the honest count — N present of M upstream members (M — from `required_kit_default` of upstream `checksum.sh`), legitimately absent transitional member (`?path`, two-step kit membership re-vendor) is named explicitly, not dissolved into "all matched"; body contains ONLY own computed text (output of foreign, even upstream, code — only to stderr), guard before publish refuses on an extra `<!--` sequence. Marker — own (`ai-prosto-vendor-attestation`), without substring `<!-- codex-terminal-review `. **Only a PR consisting EXACTLY of kit members and its PIN is attested**: PR carrying anything else (e.g. `.github/codex/review-prompt.md` — repo data, intentionally outside inventory) fails with code 3 and remains subject to regular review. Exit codes: 0 — clean (or `--dry-run`, or dedup), 2 — configuration/arguments/PR state/publication/unestablished fact, 3 — verification failed (upstream not ancestor of trusted branch, PR touches paths outside kit, divergence from current upstream, red `checksum.sh`), 4 — head moved between check and publication |
 | `governance/criteria_close.py` | DarkFactory workstream closure by bundle oracle (`make criteria-close ARGS='--run <id> [--product-sha <sha>]'`, spec `docs/superpowers/specs/2026-09-28-bundle-criteria-oracle-design.md`): after task execution — `spec-runner verify --criteria` (contract `criteria-closure/v1` vendored @ spec-runner v4.5.0; oracle applicable when spec-runner ≥ 4.5.0 is installed, below — `not-applicable: spec-runner-version`), devtools verifies response by its own bytes, file `90-acceptance-closure.md` via agent PR from temporary worktree off `origin/<base>`; bundle read by pin, product — only clean checkout exactly at `product_sha`; no stop bypass flag. Slice 2a (spec §7.2a): `traced` closure — proposal (`status: proposed`, policy snapshot, own commit on branch `…-proposal`); PR with human criteria (`human_criteria` by graph) — label `human-merge-required`, human merges from snapshot (exit 4 — waiting); acceptance driven by `_advance` from forge facts: predicate §3.5, stamp-PR `status: accepted`; exits 0/2/4/5/6; unfinished slice 1 closure migrates to proposal without re-measurement. Gate `[x]` on `traced` checks stamp provenance (`acceptance_provenance`: act linked to closure; policy by pin from SSOT; graph by pin) — requires git history and forge reading. `charter_guard` — charter of scheme 2 (`code`, `plan_item`): code registry — the charters themselves (cannot delete/move, collision — later merged violator). `closure_gate` — `[x]` of plan item on `traced` requires stamp proven by `acceptance_provenance` (not just closure file not `blocked`, as in slice 1); n/a dict supported for `closed` too; `plan_item` is immutable — enforced by `charter_guard` |
```

- [ ] **Run** — `DEVTOOLS_DISCOVERY_SMOKE=1 uv run --frozen --group governance pytest tests/test_engineer_route_smoke.py -q -rxX` (neighbor — `<devtools>/../discovery`): T51 and T38 — PASS on `discovery@94c88cc` (T51 requires code 0 from `brief` and passing E1 alongside
`upstream.md`; T38 holds real `discovery answer --file -` on open stdin); T52 —
xfail on two DIFFERENT correctly signed upstreams: measurement `[20, 20]`, `[1, 20]`, `[1, 20]`
(verified). Without `DEVTOOLS_DISCOVERY_SMOKE=1` all three are skipped.

- [ ] **Commit** — `docs(need): engineer-route smoke, TODO Q3–Q5 and discovery#63`.

---

## Matrix §11.7 → test → task (both parts)

Explicit mapping (`plan-exec/tmap.py` in the execution log): for each T all functions
are listed whose checks close it; the script verifies that each function is at the
tip, and states the task in which it appeared, or "base" — the test existed before
E2 (regression). `[act-*]`/`[operator-*]`/`[policy-*]` — matrix parametrizations via
`spec_loop.main`. T38 (live smoke), T51, T52 — opt-in.

| T | Task | Test (`tests/…`) |
|---|---|---|
| T1 | 6 | `test_governance_ops.py::test_discovery_start_engineer_upstream_and_session_id` (6) |
| T2 | 6 | `test_governance_ops.py::test_discovery_start_upstream_with_traces_to_is_synthetic_1` (6) |
| T3 | 6 | `test_governance_ops.py::test_discovery_approve_impossible_forms_are_synthetic_1` (6)<br>`test_governance_ops.py::test_discovery_approve_argv_and_refusal_code` (6) |
| T4 | 3 | `test_governance_ops_brief_facts.py::test_files_pagination_followed` (3)<br>`test_governance_ops_brief_facts.py::test_incomplete_pages_unavailable` (3)<br>`test_governance_ops_brief_facts.py::test_page_without_pageinfo_unavailable` (3) |
| T5 | 7 | `test_governance_spec_loop.py::test_brief_only_invalid_combinations_refuse_before_run` (7)<br>`test_governance_spec_loop.py::test_brief_only_customer_starts_with_flag` (7) |
| T6 | 7 | `test_governance_spec_loop.py::test_repeat_with_other_brief_only_refuses` (7) |
| T7 | 7 | `test_governance_runner.py::test_brief_only_publication_ends_in_brief_ready` (7) |
| T8 | 7 | `test_governance_runner.py::test_brief_ready_resume_has_no_effects` (7)<br>`test_governance_spec_loop.py::test_brief_ready_on_entry_prints_next_step_without_resume` (7) |
| T9 | 7 | `test_governance_runner.py::test_crash_before_brief_ready_write_recovers_to_brief_ready` (7) |
| T10 | 7 | `test_governance_runner.py::test_customer_without_brief_only_still_goes_to_s1` (7) |
| T11 | base, 7 | `test_governance_spec_loop.py::test_new_run_allowed_next_to_brief_ready` (7)<br>`test_governance_spec_loop.py::test_new_run_refused_when_a_match_reached_s1` (base) |
| T12 | 8 | `test_governance_spec_loop.py::test_engineer_next_to_customer_run_needs_new_run` (8) |
| T13 | base | `test_governance_spec_loop.py::test_need_preflight_refuses_before_run_id` (base) |
| T14–T16, T18 | 4, 8 | `test_governance_spec_loop.py::test_engineer_main_refuses_every_provenance_defect[operator-*]` (8)<br>`test_governance_spec_loop.py::test_engineer_preflight_refusals` (8)<br>`test_brief_provenance.py::test_operator_brief_defects` (4) |
| T17 | 4, 8 | `test_governance_spec_loop.py::test_engineer_main_accepts_consistent_world` (8)<br>`test_brief_provenance.py::test_manual_envelope_mirroring_the_merge_is_accepted` (4) |
| T19, T20, T25 | 4, 8 | `test_governance_spec_loop.py::test_engineer_main_refuses_every_provenance_defect[act-*]` (8)<br>`test_brief_provenance.py::test_each_act_defect_refuses` (4) |
| T21 | 4, 8 | `test_governance_spec_loop.py::test_engineer_main_refuses_every_provenance_defect[act-coords-*]` (8)<br>`test_governance_spec_loop.py::test_engineer_preflight_ambiguous_merged_request` (8)<br>`test_brief_provenance.py::test_merged_request_defects_refuse` (4) |
| T21a | 4, 8, 12 | `test_governance_spec_loop.py::test_engineer_preflight_ambiguous_merged_request` (8)<br>`test_brief_tools.py::test_browser_merged_ambiguous_request_refuses` (12)<br>`test_brief_provenance.py::test_merged_request_defects_refuse` (4) |
| T21b | 2, 4, 8, 11, 12, 13 | `test_approval_request.py::*` (2)<br>`test_brief_provenance.py::test_merged_request_defects_refuse` (4)<br>`test_governance_spec_loop.py::test_engineer_preflight_ambiguous_merged_request` (8)<br>`test_brief_tools.py::test_found_pr_with_ambiguous_request_refuses` (11)<br>`test_brief_tools.py::test_browser_merged_ambiguous_request_refuses` (12)<br>`test_brief_tools.py::test_check_merge_ambiguous_request` (13) |
| T21c | 3, 8 | `test_governance_ops_brief_facts.py::test_policy_version_at_found` (3)<br>`test_governance_ops_brief_facts.py::test_policy_version_at_not_in_history` (3)<br>`test_governance_ops_brief_facts.py::test_policy_version_at_unavailable` (3)<br>`test_governance_spec_loop.py::test_engineer_main_refuses_every_provenance_defect[act-p-not-version]` (8) |
| T22 | 8 | `test_governance_spec_loop.py::test_engineer_main_refuses_every_provenance_defect[act-brief-hash]` (8)<br>`test_governance_spec_loop.py::test_engineer_main_refuses_every_provenance_defect[operator-*-other-brief]` (8) |
| T23 | 8 | `test_governance_spec_loop.py::test_preflight_facts_carry_no_pr_body_or_labels` (8) |
| T24 | 8 | `test_governance_spec_loop.py::test_engineer_main_decides_by_forge_not_local_git` (8)<br>`test_governance_spec_loop.py::test_engineer_preflight_reads_no_local_git` (8) |
| T26 | 4, 8 | `test_governance_spec_loop.py::test_engineer_main_refuses_every_provenance_defect[policy-drift-no-reconfirm]` (8)<br>`test_brief_provenance.py::test_drift_without_reconfirm_stops` (4) |
| T27 | 4, 8 | `test_governance_spec_loop.py::test_engineer_preflight_valid_reconfirm_passes` (8)<br>`test_governance_spec_loop.py::test_engineer_main_refuses_every_provenance_defect[policy-*]` (8)<br>`test_brief_provenance.py::test_valid_reconfirm_continues` (4)<br>`test_brief_provenance.py::test_each_policy_defect_refuses` (4) |
| T28 | 4, 9, 10 | `test_governance_runner.py::test_reconfirm_sequence_continues_after_second_reconfirm` (10)<br>`test_governance_runner.py::test_reconfirm_resume_drift_sequence` (9)<br>`test_brief_provenance.py::test_latest_reconfirm_wins` (4) |
| T29 | 9, 10 | `test_governance_runner.py::test_forged_local_confirmation_does_not_mask_drift` (10)<br>`test_governance_runner.py::test_policy_drift_between_visits_stops` (9) |
| T30 | 9, 10 | `test_governance_runner.py::test_act_address_changed_in_ledger_is_rechecked_from_forge` (10)<br>`test_governance_runner.py::test_consistent_local_tamper_cannot_pass` (9)<br>`test_governance_runner.py::test_reconfirm_deleted_or_edited_on_resume_stops` (10) |
| T31 | 4, 8 | `test_governance_spec_loop.py::test_engineer_main_unavailable_each_fact` (8)<br>`test_brief_provenance.py::test_unavailable_is_retry_not_rejection` (4)<br>`test_brief_provenance.py::test_policy_unavailable_is_retry` (4) |
| T32 | 8 | `test_governance_spec_loop.py::test_engineer_preflight_refusals` (8)<br>`test_governance_spec_loop.py::test_engineer_preflight_upstream_gate_refusals` (8) |
| T33 | 8 | `test_governance_spec_loop.py::test_operator_symlink_read_once` (8)<br>`test_governance_spec_loop.py::test_engineer_new_run_passes_intake_and_upstream_blob` (8)<br>`test_governance_runner.py::test_start_writes_upstream_copy_from_intake_buffer` (8)<br>`test_governance_runner.py::test_start_refuses_intake_blob_mismatch` (8) |
| T34 | 9 | `test_governance_runner.py::test_upstream_copy_tamper_stops_before_neighbor` (9) |
| T35 | 10 | `test_governance_runner.py::test_policy_change_after_completed_at_does_not_stop` (10) |
| T36 | 9 | `test_governance_runner.py::test_session_id_mismatch_stops` (9)<br>`test_governance_runner.py::test_session_id_tamper_after_start_stops` (9) |
| T37 | 5, 12 | `test_run_lock.py::test_second_entry_exits_before_reading_state` (5)<br>`test_run_lock.py::test_runner_cli_resume_exits_before_reading_state` (5)<br>`test_brief_tools.py::test_busy_run_exits_1_before_reading_state` (12) |
| T37a | 5 | `test_run_lock.py::test_runner_functions_refuse_without_token` (5) |
| T37b | 5 | `test_run_lock.py::test_state_is_reread_under_lock` (5) |
| T38 | 5, 9, 14 | `test_engineer_route_smoke.py::test_lock_lives_while_real_discovery_lives` (14)<br>`test_governance_runner.py::test_every_neighbor_call_in_engineer_flow_passes_lock_fd` (9)<br>`test_governance_runner.py::test_only_the_discovery_port_passes_descriptors` (9)<br>`test_governance_runner.py::test_git_and_gh_children_do_not_hold_the_lock` (9)<br>`test_run_lock.py::test_lock_survives_parent_death_via_pass_fds` (5)<br>`test_run_lock.py::test_other_children_do_not_inherit` (5) |
| T39 | 9 | `test_governance_runner.py::test_recovery_with_existing_session_is_unverifiable` (9) |
| T40 | 1 | `test_discovery_approval.py::*` (1) |
| T41 | 9, 10 | `test_governance_runner.py::test_recovery_unknown_status_is_hard_stop` (9)<br>`test_governance_runner.py::test_recovery_status_without_envelope_is_hard_stop` (10) |
| T42 | 9 | `test_governance_runner.py::test_engineer_brief_must_trace_only_upstream` (9) |
| T43 | 9, 10 | `test_governance_runner.py::test_e1_proceeds_with_intact_upstream` (10)<br>`test_governance_runner.py::test_e1_refuses_tampered_upstream_after_publication` (10)<br>`test_governance_runner.py::test_e1_refuses_descriptor_not_matching_upstream_blob` (10)<br>`test_governance_runner.py::test_engineer_publication_reaches_s1_with_upstream_source` (9) |
| T44 | 12 | `test_brief_tools.py::test_approve_success_prints_engineer_command` (12) |
| T44a | 12 | `test_brief_tools.py::test_drift_before_first_approve_then_reconfirm` (12) |
| T44b | 12 | `test_brief_tools.py::test_drift_after_approve_blocks_engineer_until_reconfirm` (12) |
| T45 | 12 | `test_brief_tools.py::test_approve_failures_print_no_engineer_command` (12)<br>`test_brief_tools.py::test_approve_each_refusal_reason` (12) |
| T46 | 12 | `test_brief_tools.py::test_policy_moved_during_approve` (12)<br>`test_brief_tools.py::test_policy_unavailable_after_approve` (12)<br>`test_brief_tools.py::test_policy_switch_to_reconfirmed_version_during_approve` (12) |
| T47 | 11 | `test_brief_tools.py::test_merged_pr_with_our_content_is_reported` (11)<br>`test_brief_tools.py::test_found_proposal_with_our_content_is_ours` (11)<br>`test_brief_tools.py::test_open_pr_without_drift_is_reported_without_warning` (11)<br>`test_brief_tools.py::test_open_pr_with_drifted_pin_keeps_pin_and_warns` (11)<br>`test_brief_tools.py::test_closed_pr_refuses_with_repropose_hint` (11)<br>`test_brief_tools.py::test_branch_without_pr_creates_only_pr` (11)<br>`test_brief_tools.py::test_branch_without_pr_after_base_moved_is_still_ours` (11)<br>`test_brief_tools.py::test_nothing_exists_creates_two_file_pr` (11)<br>`test_brief_tools.py::test_foreign_file_in_base_refuses` (11)<br>`test_brief_tools.py::test_two_prs_on_branch_is_ambiguous` (11)<br>`test_brief_tools.py::test_branch_with_foreign_files_refuses` (11)<br>`test_brief_tools.py::test_branch_moved_between_check_and_pr_is_not_success` (11)<br>`test_brief_tools.py::test_recovery_compares_files_at_the_checked_sha` (11)<br>`test_brief_tools.py::test_push_failure_is_retry_and_rerun_recovers` (11)<br>`test_brief_tools.py::test_create_pr_failure_then_rerun_creates_only_pr` (11)<br>`test_brief_tools.py::test_local_commit_with_extra_path_refuses_before_push` (11) |
| T48 | 11 | `test_brief_tools.py::test_found_proposal_with_foreign_content_refuses` (11)<br>`test_brief_tools.py::test_found_proposal_with_our_content_is_ours` (11)<br>`test_brief_tools.py::test_found_pr_with_foreign_policy_coordinates_refuses` (11) |
| T48a | 3 | `test_governance_ops_brief_facts.py::test_impossible_shapes_unavailable` (3)<br>`test_governance_ops_brief_facts.py::test_incomplete_pages_unavailable[head-moved]` (3) |
| T49 | 11 | `test_brief_tools.py::test_run_preconditions` (11) |
| T50 | 13 | `test_brief_tools.py::test_check_merge_accepts_consistent_head` (13)<br>`test_brief_tools.py::test_check_merge_refusals` (13)<br>`test_brief_tools.py::test_check_merge_ambiguous_request` (13)<br>`test_brief_tools.py::test_check_merge_head_changed_is_retry` (13)<br>`test_brief_tools.py::test_check_merge_unavailable_is_retry` (13)<br>`test_brief_tools.py::test_check_merge_ignores_body_and_labels` (13)<br>`test_brief_tools.py::test_check_merge_cli_exit_codes` (13)<br>`test_human_merge.py::test_brief_pr_is_checked_by_head_then_merged_with_same_sha` (13)<br>`test_human_merge.py::test_brief_pr_refusal_stops_before_merge` (13)<br>`test_human_merge.py::test_brief_pr_check_runs_under_human_profile` (13)<br>`test_human_merge.py::test_brief_pr_policy_moved_after_check_refuses` (13)<br>`test_human_merge.py::test_brief_pr_merger_is_authorized_by_the_checked_pin` (13)<br>`test_human_merge.py::test_brief_pr_without_pin_from_checker_refuses` (13)<br>`test_human_merge.py::test_brief_pr_head_race_then_recheck_of_new_head` (13) |
| T50a | base, 13 | `test_human_merge.py::test_candidate_and_other_prs_do_not_call_the_brief_check` (13)<br>`test_human_merge.py::test_merges_from_operator_profile_with_head_pin` (base)<br>`test_human_merge.py::test_policy_changed_after_candidate_is_refused_before_merge` (base)<br>`test_human_merge.py::test_body_without_policy_line_is_refused` (base)<br>`test_human_merge.py::test_head_pin_mismatch_refuses` (base)<br>`test_human_merge.py::test_non_approval_branch_needs_no_pin` (base)<br>`test_human_merge.py::test_env_variable_is_refused` (base) |
| T51 | 14 | `test_engineer_route_smoke.py::test_real_discovery_engineer_loop` (14) |
| T52 | 14 | `test_engineer_route_smoke.py::test_concurrent_start_same_id_is_exclusive` (14) |

## Self-Review of part B

- **§11 coverage:** §11.2 → Task 7; §11.3 → Task 11, 13; §11.4.1–§11.4.2 → Task 8;
  §11.4.3 → Task 9–10 (+ part A); §11.4.4 → Task 8–10; §11.4.5 → Task 9 (+ part A);
  §11.4.6 → part A + `create_pr(base)`; §11.5 → Task 12; §11.9 — discovery#63 (filed,
  live measurement T52 — as comment in issue and in TODO); §11.10 Q3–Q5 → TODO.
- **Tests §11.7:** every T1–T52 (with sub-items) has a test — table above; no T
  without a test.
- **Verified by execution:** each task on its own revision — ruff and its own tests (numbers in
  steps), mutations of key conditions; full set `GOVERNANCE_REQUIRED=1 uv run --frozen
  --group governance --group selfcheck pytest -q` on final tip A+B `8654c34` →
  **4784 passed, 9 skipped** (skips — opt-in neighbor probes, incl. three smokes of this plan);
  separate full run of part A — on `d952b16` (4502 passed, 6 skipped), before the test
  refactoring of Task 4 (`tests/provenance_cases.py`) which went into the A+B run; pyrefly — no new errors except
  `missing-import` for the vendored neighbor copy and dev tools `tools/`. Execution was on
  Python 3.13; CI devtools — 3.12: all new and affected test modules run on
  3.12 too → 1156 passed, 3 skipped (opt-in smoke).
- **NOT verified by execution (remains for implementation acceptance):** live acceptance §11.8 (after
  merging the implementation); `make brief-propose`/`brief-approve` and `human-merge.sh` against
  real GitHub — wrappers verified on forge stand and recorded `gh` responses;
  T38/T51/T52 executed manually in opt-in mode on `discovery@94c88cc`, in normal run
  — skip; T52 — xfail until discovery#63 p.3.
