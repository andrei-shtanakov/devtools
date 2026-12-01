---
traces_to:
- design
spec_stage: tasks
status: approved
version: 3
generated_by: claude-session
generated_at: '2026-09-30T18:00:00+04:00'
source_prompt_version: ''
validation: warn
approved_by: andrei-shtanakov
approved_at: '2026-09-30T14:54:53Z'
owner_role: stream-owner
---

## Milestone 1: selfcheck findings for devtools — production layer (run 2026-09-30)

The `make selfcheck` run on 2026-09-30 (`out/selfcheck/20260930T123348Z-8b671a`)
yielded 2114 findings. Review with the owner the same day: noise (complexity, test
ARG/pyrefly/jscpd/vulture, textual callbacks, intentional globs) is suppressed by
class entries in `selfcheck.toml` (selfcheck spec §2.4, separate PR), and
.github hygiene (zizmor) went to a separate PR with human merge. Here —
the production layer: dead code (T1), Optional without narrowing (T2), minor
ruff bugs (T3; adding rules to CI — separate operator PR), remaining pyrefly in production code (T4).

Common rules for all tasks:
- behaviour does not change except where explicitly named in the task; each site is its own
  deliberate choice, not a mass replacement;
- finding ids (`sc-…`) are stable: after the task they are absent in a fresh run
  (`make selfcheck ARGS='--probe <probe>'` from the devtools root; report —
  `out/selfcheck/<run>/report.json`, field `findings[].id`);
- do not touch `issue_console.py`, vendored `governance/discovery_contract/**`, and
  `harness_files` paths in the spec-runner config;
- full test suite is green in both modes: `uv run --frozen pytest -q` and
  `GOVERNANCE_REQUIRED=1 uv run --frozen --group governance pytest -q`
  (lesson #508: test doubles break from signature changes — search the entire `tests/`, not just nearby).

### TASK-001: Remove dead code — Ops methods with no callers, function and field with no readers
P2 | ✅ DONE   Est: 2h

Production code does not call these methods and function and does not read the field; only
their test doubles remain.
Source: selfcheck 2026-09-30, vulture (owner decision 2026-09-30: T1)

**Checklist:**
- [x] `governance/ops.py`: remove `Ops.mark_ready` (sc-1e1172cc), `Ops.review_fresh` (sc-2a6fb65a), `Ops.pr_files` (sc-9906d4c7) from the protocol and their implementations `RealOps.mark_ready` (sc-30251235), `RealOps.review_fresh` (sc-f9b6832d), `RealOps.pr_files` (sc-18baa439); before removing, confirm by searching the entire repo (including `getattr` and string names) that there are no production calls
- [x] update the mention of `mark_ready` in the `governance/ops.py` docstring (≈ line 1520) so it doesn't reference the removed method
- [x] test doubles: remove the same-named methods from fakes (`tests/test_governance_runner.py`, `tests/test_governance_accept_pr.py`, `tests/test_governance_task_bridge.py`); checks like "`pr_files` was not called" (`test_governance_task_bridge.py` ≈ 5134, 5652) — rewrite so they still assert something (e.g. keep only `prs_containing_commit`), not become empty
- [x] `governance/spec_loop.py`: remove `_bundle_dir_from_pr_files` (sc-b30abbdb) together with its tests, if any
- [x] `governance/bundle_state.py`: remove field `BundleState.trace_matrix` (sc-0ffff1a5), call to `build_trace_matrix` and its import — the field has no readers; fix all places where `BundleState` is constructed (prod and tests); do not touch `tests/test_governance_steward_surface.py` (steward surface)
- [x] fresh run `make selfcheck ARGS='--probe vulture'`: listed ids absent
- [x] full test suite green in both modes

**Touches:** governance/ops.py, governance/spec_loop.py, governance/bundle_state.py, tests/test_governance_runner.py, tests/test_governance_accept_pr.py, tests/test_governance_task_bridge.py, tests/test_governance_spec_loop.py, tests/test_governance_bundle_state.py

### TASK-002: Optional without narrowing — explicit check instead of implicit invariant
P2 | ✅ DONE   Est: 4h

pyrefly sees access to a value with type `X | None` without a check. Where the
invariant is guaranteed by the flow — make it explicit (`assert x is not None,
"<what invariant>"` or early return); where `None` is genuinely reachable —
handle as an error with a clear message and add a test for that branch.
Silent `or {}`/`or []` instead of a check — not allowed: it hides a violated invariant.
Source: selfcheck 2026-09-30, pyrefly (owner decision 2026-09-30: T2)

**Checklist:**
- [x] `governance/runner.py` 1596, 1605, 1623, 1651, 1707, 1738, 1761, 1791 (sc-1b02ec57, sc-2277f58d, sc-0c3a6ee3, sc-2a1343ef, sc-2782520d, sc-59d3fe76, sc-07f3f36a, sc-2d337fe9): `state.interview`/path with type `| None` — narrow once at the function entry, not in every line
- [x] `todo_context.py` 197, 204, 214, 262, 373, 753 (sc-ba566fba, sc-c9b7837a, sc-5be61753, sc-5da7b0b6, sc-a29a9f7e, sc-a103940a): module imported as optional (`None` when absent) is used without check — check with a clear error "group/package X needed"; 628, 643, 644, 646, 648 (sc-575ab789, sc-343eddcf, sc-c6098c3d, sc-3a5bf8eb, sc-6e5e71f4): list `| None` — narrow
- [x] `governance/accept_pr.py` 402, 409 (sc-4626f709, sc-c131971e): `.detail` on `None`
- [x] `inbox.py` 359, 363, 367, 371, 375 (sc-2ae71bc5, sc-cd47da30, sc-43bf319b, sc-ace44377, sc-fed021c1): `dict[str, Path]` vs parameter `dict[str, Path | None]` — fix the annotation for `render` (`Mapping[str, Path | None]` is covariant over values), not cast the argument
- [x] `check-plan-fields.py` 624, 631 (sc-6a7df261, sc-abf2831d) and `check-arch-evidence-freshness.py` 443 (sc-92ddae1d): key/argument `| None` — narrow
- [x] `governance/spec_loop.py` 1183, 1185, 1187 (sc-ffb471ba, sc-8a07d0b7, sc-c2be1633): `ws_id`/`bundle_dir`/`run_id` "may be uninitialized" — false by flow (the branch with `state is not None` returns earlier); restructure so it is visible statically (initialize before branching or extract), without changing behaviour
- [x] for every `None` branch that after the fix becomes a genuinely reachable error — a test (for `inbox.py` and `check-plan-fields.py` there are no tests yet: `tests/test_inbox.py`, `tests/test_check_plan_fields.py` — new files)
- [x] fresh run `make selfcheck ARGS='--probe pyrefly'`: listed ids absent
- [x] full test suite green in both modes

**Touches:** governance/runner.py, todo_context.py, governance/accept_pr.py, inbox.py, check-plan-fields.py, check-arch-evidence-freshness.py, governance/spec_loop.py, tests/test_governance_runner.py, tests/test_todo_context.py, tests/test_governance_accept_pr.py, tests/test_inbox.py, tests/test_check_plan_fields.py, tests/test_arch_evidence_freshness.py, tests/test_governance_spec_loop.py

### TASK-003: Minor ruff bugs — zip without strict, raise without from, unused loop variables
P3 | ✅ DONE   Est: 2h

These rules are outside the CI set (`[tool.ruff.lint] select`); they are fixed in-place, and
afterwards the rule is added to `select` so the class doesn't return.
Source: selfcheck 2026-09-30, ruff (owner decision 2026-09-30: T3)

**Checklist:**
- [x] `B905` `zip()` without `strict=`: `governance/runner.py:2875` (sc-9e685662), `governance/task_bridge.py:1681` (sc-d29b43d6), `recent_changes.py:105` (sc-8b657e73), `salvage_scan.py:407, 409, 410` (sc-bfc2cbdf, sc-b02c2242, sc-6d397148) — for each site determine whether equal lengths are guaranteed by construction: yes → `strict=True`; no, and truncation is intentional → `strict=False` with a comment explaining why
- [x] `B904` `raise` in `except` without `from`: `check-plan-fields.py:101` (sc-17875ae9), `inbox.py:50` (sc-9ead2ff4) — `from exc` (or `from None` if the original error is noise — with a comment)
- [x] `B007` loop variable unused: `check-graph-registry-drift.py:177` (sc-fc740822), `governance/decomposition_guard.py:567, 953` (sc-7771e734, sc-b962027f), `selfcheck/graph/resolver.py:402` (sc-7da8536b) — `_` prefix or iterate over the needed part
- [x] `PLW2901` loop variable overwritten in body: `governance/design_guard.py:53` (sc-7bc83f35), `selfcheck/graph/build.py:357` (sc-b81488cc), `selfcheck/vendor.py:263, 281` (sc-1748378e, sc-129fae77) — new name for the transformed value
- [x] do NOT touch `pyproject.toml` (`harness_guard: strict`): adding `B905`/`B904`/`B007`/`PLW2901` to `select` — operator separate PR after this task; here — only so that `uv run --frozen --group=selfcheck ruff check . --select B905,B904,B007,PLW2901` (outside `issue_console.py` and `governance/discovery_contract/`) is clean
- [x] `uv run --frozen --group=selfcheck ruff check .` and `ruff format --check .` clean
- [x] full test suite green in both modes

**Touches:** governance/runner.py, governance/task_bridge.py, recent_changes.py, salvage_scan.py, check-plan-fields.py, inbox.py, check-graph-registry-drift.py, governance/decomposition_guard.py, selfcheck/graph/resolver.py, governance/design_guard.py, selfcheck/graph/build.py, selfcheck/vendor.py

### TASK-004: Remaining pyrefly in production code — tighten types or real bug
P3 | ✅ DONE   Est: 3h

Investigate each site: if the type is imprecise (value from JSON/TOML typed as
`object`) — narrow by checking data shape with an error on bad shape;
if it is a real bug — fix with a test reproducing it.
Source: selfcheck 2026-09-30, pyrefly (owner decision 2026-09-30: T4)

**Checklist:**
- [x] `governance/runner.py` 2847, 2869, 2870 (sc-9158d1d2, sc-6d419a81, sc-3e6da40e): `object` is iterated/`.values()` — narrow the data shape
- [x] `governance/approve_node.py:1269` (sc-604f66b9), `governance/ops.py:2097` (sc-5e75e2db), `governance/bundle_inputs.py:140` (sc-8644fa09): `object` not iterable / no `.items()` — narrow
- [x] `governance/ops.py:339` (sc-d86f21ed): returns tuple with `| None` while declared `tuple[str, str, str] | None` — either check all three values and return `None`, or fix the annotation if `None` inside the tuple is acceptable (decision — from callers)
- [x] `conductor/graph.py:275` (sc-0b320f5e): `dict(...)` from generator of tuples of unknown length — explicit key-value pairs
- [x] `selfcheck/llm.py:78, 190` (sc-e537caf4, sc-b63fbe0b) and `selfcheck/run.py:306` (sc-27fd589b): `None` subscriptable, `str.join` over heterogeneous values, unpacking kwargs of wrong type — narrow / cast explicitly
- [x] fresh run `make selfcheck ARGS='--probe pyrefly'`: listed ids absent
- [x] `uv run --frozen --group=selfcheck pytest tests/selfcheck -q` green (for changes in `selfcheck/`)
- [x] full test suite green in both modes

**Depends on:** [TASK-002]

**Touches:** governance/runner.py, governance/approve_node.py, governance/ops.py, governance/bundle_inputs.py, conductor/graph.py, selfcheck/llm.py, selfcheck/run.py, tests/test_governance_runner.py, tests/test_governance_approve_node.py, tests/test_governance_ops.py, tests/test_governance_bundle_inputs.py, tests/conductor/test_graph.py, tests/selfcheck/test_llm.py, tests/selfcheck/test_run.py
