# Replacement of a rejected first tasks-spec delivery (§I10 for v1)

Date: 2026-09-28. Status: **agreed, rev 3.2** (Q-1 resolved by owner
2026-09-28, implementation approved) — spec + plan pair, polished
locally, delivered in one PR. rev 3 — per second round of local review
(5 major, 5 minor: S8 on the resumption path, exact p.1 of the predicate, place of
reopen check, feasibility of Q-1(a), strict base read, MERGED-v1
after replacement, error wrapping at the action location, repeat responses, transfer of
closure facts, `spec-loop` after replacement). rev 2 — per local critical review
rev 1 (1 blocker, 7 major): the state "no successful delivery" derived from
the ledger, not from the action (rev 1 worked for a single attempt); S8 evidence; gate
"closed by human" delegated to owner (Q-1); source of closure facts; race with
reopen; check "spec not in base"; version per §I10; test hygiene.
Order — owner decision 2026-09-28: first devtools#445 (merged,
`a6347bd`), then this action; first live customer — devtools#171.

## 1. Why

The owner closed tasks-PR of the first delivery of two workstreams **without approval and not
by mistake**: #309 and #373, 2026-09-23 — "the queue of unexecuted specs is growing
faster than it is executed... if one is needed — it is reissued by running again".
Bundles remained approved, subjects — open.

"Reissued by running again" is currently **not achievable** by any `task_bridge` action
(verified on `a6347bd`):

| Action | On `tasks-deliver: {completed, pr: 373}` with CLOSED-unmerged #373 |
|---|---|
| regular delivery (`--run-id`, `spec-loop`) | "already delivered: PR #373", RC 0 and approve hint for the closed PR (`deliver_for_run`) |
| `--supersede` | `_reconcile_v1`: "PR #373 of first delivery closed without merge — branch rejected by human; reissue fail-closed" |
| `--supersede --replace-revision 1` | `_validate_replacement`: "only a reissue revision can be replaced (N ≥ 2)" |
| `--abandon-revision 1` | v1 not among `tasks-deliver-v<N>` — nothing to abandon |

The docstring of `_validate_replacement` refers this case to "regular delivery",
but it returns the closed PR. A workstream with a rejected first delivery is
poisoned forever. This is the second instance of the class (after §I10 for N ≥ 2) —
the mechanism is being fixed.

## 2. Boundaries

**In scope:** ledger state "no successful delivery" and delivery from it;
explicit action transitioning the rejected v1 to this state; action log; race with
reopen; contract §I6/§I10 edits and docstrings.

**Out of scope:** manually editing ledgers #309/#373; replacement of an **open** PR v1
with the mechanism (§3.1); rewriting bundle approval; unifying "judgment by content key"
(§7).

## 3. State "No Successful Delivery" (NSD)

Key rev 2 decision: the special delivery path is activated by **a ledger property**,
not by a specific action. Otherwise it works for exactly one attempt:
an abandoned v2 (base shift, `--abandon-revision 2`) or a PR v2 closed by the owner
return the workstream to the dead end of "no deliveries yet".

**NSD predicate** (computed in `deliver_superseded` after reconciliation, at the same place
where today `prev is None` causes rejection):

1. the ledger has at least one delivery record with status `completed`, and
   **every** such record is in `_replaced_revisions(state, discharged) ∪
   {skip}`; at the same time `tasks-deliver` is not `started` (a failed first delivery
   whose PR `spec/<ws>-tasks` may have been created is handled by `deliver_for_run`,
   not NSD — otherwise a `spec/<ws>-tasks-v2` would open alongside it). Empty ledger —
   previous rejection "no deliveries yet";
2. `_last_delivery(state, skip, discharged)` returns `None` (follows from
   p.1; checked as an assertion, not as input);
3. **spec `spec/<ws-id>-tasks.md` is not in base** — checked with strict
   primitive `show_file_for_carry(base_sha, …)`, which distinguishes "text",
   "provably absent" and "exception" (`show_file` confuses "no file" with a failed
   `git show` and would be open to error). Read error — rejection. File exists —
   fail-closed rejection:
   "spec exists in base but no delivery in ledger — ledger and base diverge".
   Without this check `supersedes: null` would overwrite a delivered spec without
   the §I11 transfer.

Delivery in NSD state:

| Step | Behavior |
|---|---|
| §I12 approval gate | as usual (§3.4) |
| S8 evidence | reads `s8-gate-verdicts.jsonl` of the run and passes to `deliver(s8_verdicts=…)`, same as `deliver_for_run`; no file — rejection before effects. NSD revision is the first to reach base and must carry the promised evidence. **NSD flag is written to the intent** (`nsd: true`), and the `started`-revision resumption path (`continue`, which calls `deliver` itself and doesn't reach the predicate) passes S8 with the same helper |
| §I5 (no-op) | not applied: no delivered content; intent `comparison: unavailable` |
| §I8 (same DAG) | not performed; statement of the same form as #443: `§I8 comparison was not performed (comparison: unavailable): no previous successful delivery`; `dag_source: "none"` |
| §I6 (version) | `version: 1` — see §3.1 |
| §I11 (execution transfer) | nothing to transfer |
| `supersedes` | `null` — assertion verified by p.3 of the predicate |
| §I10 closure/cleanup | existing mechanism already skips non-OPEN PRs and `replaces_branch: null` — no code needed |

### 3.1. Version in NSD

In NSD there is no delivered spec in base, and `version = 1`: contract §I10 already
says that the version is counted from base, not from the withdrawn proposal, and
"may carry the same number". The rejected proposal number is intentionally repeated —
revision and `replaces_*` distinguish two proposals, not the version.

## 4. Action: `--supersede --replace-revision 1 --reason "<text>"`

Command form — existing replace-transition §I10; what is new — **N = 1 is allowed
if and only if the first delivery PR is closed without merge**. For N ≥ 2 the §I10 rules
do not change (NSD chains from §3 work for them automatically).

### 4.1. When allowed (all checks before any single effect)

1. **v1 exists and is intact:** `ops["tasks-deliver"]` `completed` with an intact `pr`; no
   `pr` — `_missing_pr` (#170/#439).
2. **PR state — from the forge:** `pr_facts(pr).state` = `CLOSED`. `MERGED` —
   rejection with `--supersede` hint; `OPEN` — rejection with manual exit "close the
   PR yourself, with explanation, and retry" (currently at this point an erroneous "no
   head_sha"); call error — rejection with diagnostics, not traceback
   (`RealOps.pr_facts` raises `CalledProcessError` bypassing `except
   RuntimeError` in `main`). Wrapped **at the action location**
   (`_validate_replacement`), not in `RealOps`: `pr_facts` has 26 calls in
   `governance/`, and this action has no right to change their behavior.
3. **Closure facts — in one GraphQL query:** `timelineItems(itemTypes:
   [CLOSED_EVENT, REOPENED_EVENT, HEAD_REF_DELETED_EVENT], last: 3)` together with
   `state`/`closedAt`. The last element from `ClosedEvent`/`ReopenedEvent`
   must be `ClosedEvent`; its `actor.login` and `createdAt` are recorded
   (`HeadRefDeletedEvent` is only needed for Q-1(a) variant). Empty / last is `ReopenedEvent` / query failed —
   fail-closed rejection. (REST `issues/<n>/events` rejected: pages of 30 from
   oldest to newest and no atomicity with `state`.)
4. **Gate "closed by human"** — Q-1 decision (§8): variant (a) with exit
   via explicit owner confirmation.
5. **Reason is required:** without a non-empty `--reason` — CLI rejection.
6. **v1 is last in history:** existing "replacing mid-history" check — unchanged.

### 4.2. What is recorded

New revision `tasks-deliver-v<M>` (M = max + 1; v1 is not mutated, §I4),
write-ahead intent:

```
replaces_revision:   1
replaces_pr:         373
replaces_branch:     null          # v1 has no branch
replacement_reason:  "<operator text>"
replaces_closed_by:  "andrei-shtanakov"          # actor of last ClosedEvent
replaces_closed_at:  "2026-09-23T09:44:23Z"      # its createdAt
supersedes:          null          # NSD, p.3 verified
```

### 4.3. What is reissued

The revision is generated **fresh by current `task_bridge` from the current bundle on
a fresh base**, not copied from the closed PR: review #171 (2026-09-28)
showed that the old tasks-spec was outdated in details (line numbers, v1 fixture
after #439, §I8 statement after #443). Rendering is deterministic by intent (§I3).

### 4.4. Repeats and chains

- Repeat while the new revision is `started` replays it (replace mechanics);
  the next one is not started.
- Explicit `--replace-revision 1` with an already recorded v1 replacement: if replacement M
  **is not abandoned and its PR is not closed** — explanation "first delivery already replaced
  by revision M (PR #…)", no new revision started; if M is abandoned —
  continuation per the item below (inherited obligation); if PR M is closed —
  rejection with `--replace-revision M` hint.
- Abandoned replacement revision (base shift / `--abandon-revision`) — the next
  revision inherits the obligation (`_pending_replacement`) and is delivered in
  NSD (§3). **Closure facts are transferred with the obligation**: the
  `_pending_replacement` key tuple is extended with `replaces_closed_by`/
  `replaces_closed_at` (transfer test) — otherwise the next revision loses them.
- PR of the replacement revision also closed by owner — `--replace-revision M`, delivery
  again in NSD (§3).

## 5. Race with reopen

A reopened PR v1 after replacement means two open PRs for one spec;
a merged one — discharges the withdrawal retroactively (`_discharged_replacements`), and
v1 is considered a delivery again (this is existing §I10 semantics of "withdrawn PR
merged" and remains so).

Rules and **check location** (location affects reachability: the reconciliation
loop itself returns the replacement revision M PR with code 0, `return_pr`):

- **`--supersede`:** check — **before the reconciliation loop**, immediately after
  `_validate_replacement` (only reads there, no effects). There is a record with
  `replaces_revision: 1`, and PR v1:
  - **OPEN** — fail-closed: "PR #… of first delivery reopened after replacement
    by revision M — close it or resolve revision M explicitly";
  - **MERGED**, and M is **alive** (`started`, or `completed` with open PR) —
    fail-closed with procedure: base already has spec v1, and M carries
    `supersedes: null` and `version: 1` — guaranteed add/add conflict
    of the same path. Exit the check names: for `started` M —
    `--abandon-revision M`, then `--supersede`; for open PR M —
    close it, then `--replace-revision M`. Abandoned M and M with closed
    PR are not considered alive, and the check **does not hold them**: otherwise the named
    procedure would not remove the rejection, while §I10 requires rejection "exactly once and
    with a procedure". After discharge (`_discharged_replacements`) v1
    is a delivery again, and regular reissue follows;
- **`deliver_for_run`** (and `spec-loop`, which goes through it) — inside
  the `completed` branch, **before** the early return (§I12 gate is below and
  does not interfere). With undischarged replacement of v1 the closed PR v1 **is not returned**:
  - M `completed`, PR M open or merged — returns PR M with line
    "first delivery replaced by revision M" (RC 0, `spec-loop` does not lock);
  - M `started` — rejection "complete `--supersede`";
  - PR M closed — rejection with `--replace-revision M` hint;
  - PR v1 reopened — same fail-closed as in `--supersede`.

## 6. Bundle approval

The action reissues **only the tasks-spec**. Node approval remains in force while
the node bytes in base match the approved ones — this is judged by existing gate
§I12, the common start of all deliveries. Bundle was edited after approval — gate
rejects, new approval needed; the action does not bypass it.

## 7. Contract and docstrings

- **§I10:** paragraph "v1 CANNOT be replaced" → rule §4.1 (N = 1 only for
  CLOSED-unmerged; OPEN — rejection with manual exit); new subsection "No Successful
  Delivery (NSD)" — §3 of this spec, including S8 and spec-in-base check.
- **§I6:** case "no delivered spec in base" → `version = 1` (reference to
  §I10).
- **§I3:** unchanged — v1 does not enter the reconciliation cycle, withdrawal is read
  forward-reference via `_replaced_revisions`; reopen race — §5.
- **Docstrings:** `_validate_replacement` (promise of "regular delivery"),
  `_check_replacement_target` (message for N = 1 with OPEN).
- **Not edited** (rev 1 proposed erroneously): `_reconcile_v1` — not reachable with
  forward-reference; `_replacement_close`/`_replacement_cleanup` —
  already return early on non-OPEN and `replaces_branch: null`.

## 8. Q-1 — gate "closed by human" (owner decision 2026-09-28)

The action rests on the assertion "the first delivery was rejected by a human". The forge fact
"CLOSED" does not prove it: GitHub closes PRs automatically on head branch deletion
(the fleet has branch cleaners — salvage, runner #379), and the PR may have been closed by an agent.
§I10 explicitly acknowledges: "closed by human" and "closed by us" are indistinguishable from forge facts.

**Decision: variant (a) — rejection by default, exit via owner confirmation.**

- **Gate.** Rejection if the `actor` of the last `ClosedEvent` is the agent account, or
  if the closure is immediately preceded by a `HeadRefDeletedEvent` by the same actor
  (earlier or at the same second).
- **Agent account — from configuration, not from code:** `gh api user` under the agent
  profile (`REVIEW_GH_CONFIG_DIR`, default `~/.config/review` — same
  source as `merge-pr.sh`). Failed to determine — fail-closed rejection.
- **Exit — `--owner-confirm`.**  Without an exit, the bare gate would repeat the class
  deadlock the action removes: a closed PR cannot be "closed again by human".
  With the flag the action proceeds even with a triggered gate, if the **calling account**
  (`gh api user` under the calling profile) is not the agent account. The revision log
  records `replacement_confirmed_by: <calling login>` alongside
  `replaces_closed_by`: "closed by X, replacement confirmed by owner Y". Flag under
  the agent account — rejection. Without a triggered gate the flag changes nothing except
  the confirmation record.
- **Honest boundary.** This is defense-in-depth, not a boundary: an agent session
  closing a PR or running the action via `gh` under the owner profile gives the
  owner actor. The gate catches mechanical closure from the agent account and
  closure by branch deletion; confirmation is distinguishable in the log (like
  `merge-pr.sh`: the rule is observable, the real boundary is on the forge).
- **Verified on the live customer:** #373 — `closed` 2026-09-23T09:44:23Z
  (andrei-shtanakov), `head_ref_deleted` 10:46:55Z (same) — deletion after
  closure, gate passes without `--owner-confirm`. #309 — same order.

## 9. Negative twins (required tests)

"No effect" is verified against `ops.calls` — no `close_pr`, no `ensure_branch`,
`commit_paths`, `push_branch`, `create_draft_pr` — and byte-for-byte against `run.json`.
(`ops.touched` is unsuitable for this: only `last_commit_touching` is written.)
Twins that are red today (rejection `n < 2`, parser rejection) check
**the diagnostic text** of the new rule, otherwise they would be green before the fix. Fixture
for the main scenario — **without spec in base or tree** (default
`_SupersedeOps` responds that spec v1 is in base — that is not the correct
post-state).

| Input | Outcome |
|---|---|
| **#373-like**: v1 closed by owner to trim the queue, reason provided — **main scenario** | revision delivered in NSD: fields §4.2, `version: 1`, §I8 statement, S8 in PR, v1 byte-for-byte unchanged |
| PR v1 merged | rejection with `--supersede` hint |
| PR v1 open | rejection with manual exit (text) |
| `pr_facts` fails | rejection with diagnostics, not traceback |
| v1 has no `pr` | `_missing_pr` |
| no `--reason` | CLI rejection (new rule text) |
| last timeline — `ReopenedEvent` / empty | fail-closed rejection |
| closed by agent / closure preceded by branch deletion | rejection with `--owner-confirm` hint |
| same + `--owner-confirm` from non-agent account | action proceeds, `replacement_confirmed_by` recorded |
| `--owner-confirm` from agent account | rejection |
| agent account cannot be determined (no profile / `gh api user` failed) | fail-closed rejection |
| order #373 (branch deletion after owner closure) | gate passes without flag |
| spec in base at NSD | rejection "ledger and base diverge" |
| no S8 verdicts of run | rejection before effects |
| repeat with `started` replacement revision | replayed, no new one, **S8 passed to `deliver`** |
| v1 `started` + `--supersede` | previous rejection (handled by `deliver_for_run`), NSD not activated |
| empty ledger + `--supersede` | previous rejection "no deliveries yet" |
| base read failed during spec check | rejection, not "no spec" |
| M `completed` with open PR, v1 reopened | rejection, not `returned M` |
| v1 merged after replacement, M alive | rejection with procedure; **after completing the procedure the next action proceeds** (regular reissue from v1) |
| `--replace-revision 1` with abandoned M / with closed PR M | continuation / `--replace-revision M` hint |
| inherited obligation | `replaces_closed_by/at` transferred |
| repeat with already recorded v1 replacement | explanation, no new one |
| replacement revision abandoned → next `--supersede` | NSD delivery with inherited obligation |
| PR of replacement revision closed → `--replace-revision M` | NSD delivery |
| PR v1 reopened after replacement | fail-closed on `--supersede` and on `deliver_for_run` |
| `deliver_for_run` after replacement: M `completed` / `started` / PR M closed | PR M with replacement line / "complete" rejection / `--replace-revision M` hint; never "delivered: PR #373" |
| bundle edited after approval | §I12 gate rejection |
| N ≥ 2 | §I10 unchanged (existing tests) |

## 10. Acceptance

Live — on devtools#171 (`i5-traceless-noop-after-abandon-20260923`, PR #373):
action → tasks-PR → review → owner approve → spec-runner run per scheme #173.
Second instance (#309) is not needed: subject eliminated by S13 (#276 closed).

## 11. Observation, not task

Three places judge "has this content already been checked" by content key: gate
§I12 (`approved_content_hash`), edge-check (key D9, #445) and selfcheck S5 judge
verdict cache. Unifying them is a separate decision; this action relies on
the existing gate §I12 and introduces no new judgment.
