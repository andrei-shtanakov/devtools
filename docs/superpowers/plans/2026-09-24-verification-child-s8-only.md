# Verification child executes only S8 — plan (devtools#384)

**Spec:** `docs/superpowers/specs/2026-09-24-verification-child-s8-only-design.md`
— **not agreed at time of writing the plan**; Task 0 fixes that.

**Tech Stack:** Python 3.12, `uv run --frozen pytest -q`, branch → PR → review.

## Global Constraints

- Parent is not touched in any scenario — verified byte-by-byte.
- D3 revision (guard changes predicate) — part of the contract, not an implementation detail:
  proven by a test that the guard's coverage over historical runs has not decreased.
- Commits with trailers `Epic: eco.dark-factory` and `Co-Authored-By`.

---

### Task 0: Spec agreement (owner decision)

- [x] **Step 1** — D1, **D1a**, D2–D4. Key for agreement: child inherits parent's
  `authoring`, and the guard exclusion gives the **full predicate §2a** —
  `remediated_by` is non-empty AND parent is readable AND its status is
  `merged_unverified` AND `merge` is completed with `source ==
  remediated_by`. The phrasing "authoring work is still possible" from
  the first draft is REJECTED: by it twelve historical runs with completed
  `merge` would get an S8 restart. Child terminality is preserved.
  Without agreement, code does not start.

---

### Task 1: Foundation `merge=completed`

- [x] **Step 1: Failing test** — `verify()` fails if the parent's `merge` op
  is not `completed`; fail BEFORE creating the child directory.
- [x] **Step 2: Failing test** — child carries `merge` with a reference to
  the parent (`source: <parent_run_id>`), recorded BEFORE `gate_check_s8`
  (order in `ops.calls`).
- [x] **Step 3: Implementation + Run + Commit.**

---

### Task 2: Guard changes predicate

- [x] **Step 1: Failing test** — `resume` of a child after a non-terminal
  failure does NOT fail and executes only S8; journal contains no `author`,
  `create_draft_pr`, `merge`.
- [x] **Step 2: Failing tests (negative half)** — guard coverage has not decreased.
  Mandatory case — **historical legacy ledger WITH completed `merge`**
  (twelve such in `out/governance-runs`): it does NOT get an S8 restart,
  because its `remediated_by` is empty. Plus three fail-closed boundary
  cases: `merge` without `source`; `source` not equal to `remediated_by`;
  parent unreadable or not `merged_unverified`.
- [x] **Step 3: Implementation** — admission predicate: `remediated_by` non-empty
  AND parent readable AND its status `merged_unverified` AND `merge`
  completed with `source == remediated_by`. NOT "legacy and merge not
  completed": by that, twelve historical runs would get an S8 restart.
- [x] **Step 4: Run + Commit.**

---

### Task 3: `authoring` inheritance and ledger consumers

- [x] **Step 1** — `verify()` passes `authoring=parent.authoring`.
- [x] **Step 2: Failing test** — console shows child without
  placeholder lines; `_wave_pr` does not search for a candidate-PR in a legacy-cycle child.
- [x] **Step 3: Run + Commit.**

---

### Task 4: Full regression scenario

- [x] **Step 1** — one test covering the whole path: `checkout_and_pull`
  failure → save → **load ledger from disk** →
  `resume` → `completed`. Reusing an in-memory object is not allowed: that
  would test a live state field, not persistence.
- [x] **Step 2** — parent is byte-identical before and after.
- [x] **Step 3: Fix `_blocking_merged_unverified` per D4a.**
  Holder — cycle root (`merged_unverified` with empty `remediated_by`);
  children with PROVEN link are not holders, with unproven link — are holders
  (fail-closed, as §2a).
- [x] **Step 4: Lock regression IN FULL** — parent → failing child →
  successful sibling → new run with same `ws_id` is allowed; before success
  it is forbidden at every step.
- [x] **Step 4a: Negative cases of cycle membership.** Child with
  unreadable `remediated_by`; **readable root but contradictory
  `source`** — and separately: a successful sibling does NOT release such
  an independent blocker. Otherwise "lock released" and "blocker stopped counting"
  would be indistinguishable.
- [x] **Step 4b: Repeated `resume` of a completed child** — returns without
  effects: `gate_check_s8` and any other op are not called, `run.json`
  byte-identical. Verify via call log: status of the completed run matches before and after
  regardless of behavior.
- [x] **Step 5: Run + Commit.**

---

### Task 5: Docs and closure

- [x] **Step 1** — CLAUDE.md line about the verification child.
- [x] **Step 2** — spec S13 (§4) gets a reference to the D3 revision.
- [x] **Step 3** — devtools#384 closed, evidence attached.
