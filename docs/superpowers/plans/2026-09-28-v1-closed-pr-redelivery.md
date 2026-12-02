# Replacement of a rejected first delivery (§I10 for v1) — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A workstream whose first-delivery tasks-PR was closed by a human without merging
is re-issued via the move `--supersede --replace-revision 1 --reason …`; delivery from
a ledger state of "no successful delivery" (NSD) works on any chain of
replacements and rejections, not just one attempt.

**Spec:** `docs/superpowers/specs/2026-09-28-v1-closed-pr-redelivery-design.md`
(rev 3.2) — agreed by owner 2026-09-28, Q-1 = (a) with `--owner-confirm`.

**Tech Stack:** Python 3.12, `uv run --frozen --group governance pytest -q`
(without group, bridge tests silently skip), branch → PR → terminal review.

## Global Constraints

- Bridge files on master are not ruff-formatted — **do not reformat**; `ruff
  check` compare against the master set (zero new warnings); pyrefly — on
  modified files only.
- "No effect" — by `ops.calls` (no `close_pr`, `ensure_branch`,
  `commit_paths`, `push_branch`, `create_draft_pr`) and byte-by-byte by
  `run.json`; `ops.touched` is unsuitable for this.
- The twin, red and before the fix, checks the **text** of the new rule's
  diagnostics.
- For N ≥ 2 behavior is unchanged: existing §I10 tests — regression.
- `_reconcile_v1`, `_replacement_close`, `_replacement_cleanup` **are not
  modified** (spec §7): with a forward reference they are unreachable / already exit early.
- Each task leaves the full test suite green.

---

### Task 0: Agreement (owner decision)

- [x] Q-1 resolved 2026-09-28: variant (a) + exit `--owner-confirm` (call not
  from under agent account, record `replacement_confirmed_by`); agent account —
  from profile (`REVIEW_GH_CONFIG_DIR`), not from code; #373 verified — passes.
  Go signal for implementation received.

### Task 1: Forge facts — closure and `pr_facts` errors

**Files:** `governance/ops.py` (protocol `Ops`, `RealOps`); fakes in all
test modules implementing `Ops` (task_bridge, runner, spec_loop,
approval_facts, accept_pr, approve_node — verify pyrefly on each).

- [x] **Step 1 (red):** `RealOps.pr_closure(repo_slug, pr)` — one GraphQL
  query `timelineItems(itemTypes:[CLOSED_EVENT, REOPENED_EVENT,
  HEAD_REF_DELETED_EVENT], last: 3)` + `state`; last of
  Closed/Reopened — `ClosedEvent` → `{"closed_by", "closed_at"}` (for Q-1(a)
  — sign of `HeadRefDeletedEvent` by same actor earlier or in the same
  second; fixture with #373 order — gate passes); `ReopenedEvent` /
  empty / call error → `None`. `subprocess.run` replacement, as in neighboring
  `RealOps` tests.
- [x] **Step 2 (red):** `pr_facts` error on the move path → `RuntimeError` with
  diagnostics; wrapper **in `_validate_replacement`**, not in `RealOps`
  (26 `pr_facts` calls in `governance/` behavior unchanged).
- [x] **Step 3 (green):** implementation; fakes get configurable
  `pr_closure`.

### Task 2: NSD predicate and delivery from it

**Files:** `governance/task_bridge.py` (`deliver_superseded`, new
`_no_successful_delivery`, S8-read in shared helper with `deliver_for_run`).

- [x] **Step 1 (red):** fixture **without spec in base and in tree**; ledger where
  the only delivery was revoked (`replaces_revision: 1`, not discharged).
  Expected: delivery in NSD — `supersedes: null`, `version: 1`, §I8 word with
  prefix `(comparison: unavailable)`, `dag_source: "none"`, S8 verdicts
  passed to `deliver`.
- [x] **Step 2 (red):** spec in base exists with NSD → reject "ledger and base
  diverge"; reading base failed → reject (strict `show_file_for_carry`, not
  `show_file`); no effect.
- [x] **Step 2a (red):** exact item 1 of predicate — `tasks-deliver: started` +
  `--supersede` and empty ledger → previous rejections, NSD not activated.
- [x] **Step 3 (red):** no `s8-gate-verdicts.jsonl` → reject before effect.
- [x] **Step 4 (red):** chains — abandoned replacement revision (inherited
  obligation) and closed PR of replacement revision (`--replace-revision M`) → both
  delivered in NSD.
- [x] **Step 4a (red):** repeat with `started` NSD revision (path `continue`)
  → S8 passed to `deliver`.
- [x] **Step 5 (green):** predicate §3 of spec in place of today's
  `prev is None`; sign `nsd: true` in intent; S8-read — shared helper
  for `deliver_for_run`, NSD and `continue` path;
  `_pending_replacement` carries `replaces_closed_by/at` (test).

### Task 3: Move N = 1

**Files:** `governance/task_bridge.py` (`_validate_replacement`,
`_check_replacement_target`, CLI help).

- [x] **Step 1 (red):** main scenario **#373-like** — v1
  `completed`, PR closed by owner for queue trimming (`pr_closure` →
  owner), reason given → replacement revision with §4.2 spec fields, delivery in
  NSD (Task 2), v1 byte-identical.
- [x] **Step 2 (red):** §9 twins for the move — merged, open (manual exit text),
  `pr_facts` fails, no `pr`, no `--reason` (text),
  last timeline — `ReopenedEvent`, Q-1(a) agent actor / branch deletion
  (hint `--owner-confirm`); `--owner-confirm` from non-agent →
  passes with `replacement_confirmed_by`, from under agent → refuse; agent account
  cannot be determined → refuse; #373 order → passes without flag; repeat with
  `started` replacement; `--replace-revision 1` responses with
  live / abandoned replacement and with closed PR M (spec §4.4).
- [x] **Step 3 (green):** `n == 1` branch in `_validate_replacement`; Q-1
  gate with agent account from profile (`gh api user` under
  `REVIEW_GH_CONFIG_DIR`) and CLI flag `--owner-confirm`;
  `_check_replacement_target` message for N = 1 with OPEN; docstring without
  "regular delivery" promise; help `--replace-revision`.

### Task 4: Race with reopening

**Files:** `governance/task_bridge.py` (`deliver_for_run`,
`deliver_superseded`).

- [x] **Step 1 (red):** M `completed` with open PR, v1 reopened →
  reject on `--supersede`, not `returned M`; v1 merged after replacement with
  live M → reject with procedure, **and after executing the procedure next move
  passes** (abandoned M / M with closed PR do not hold the check); no effect.
- [x] **Step 2 (red):** `deliver_for_run` after v1 replacement: M `completed`
  (PR open/merged) → PR M with replacement string, RC 0; M `started` → reject
  "play out"; PR M closed → hint `--replace-revision M`; never
  "delivered: PR #373".
- [x] **Step 3 (green):** in `deliver_superseded` — **before reconciliation
  cycle**, after `_validate_replacement`; in `deliver_for_run` —
  inside `completed` branch before early return.

### Task 5: Mutations and contract

- [x] Mutations: each NSD predicate item, each §4.1 condition, S8, spec
  check in base, both §5 checks — killed by their own test.
- [x] Contract `2026-09-09-tasks-supersede-contract-design.md`: §I10 (v1 and
  NSD subsection), §I6 (`version = 1` in NSD) — per spec §7.

### Task 6: Live acceptance on devtools#171 (operator + owner)

- [x] Move on run `i5-traceless-noop-after-abandon-20260923-3e0ea3`
  (PR #373) → tasks-PR → terminal review → owner approve → spec-runner run
  per #173 schema (clone `.worktrees/devtools-run`; #171 bundle path
  in `harness_files` — via PR) → integration-PR → acceptance.
