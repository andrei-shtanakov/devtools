# Wave run remembers its merge SHA — plan (prerequisite to #391)

**Spec:** `docs/superpowers/specs/2026-09-24-waves-merge-identity-design.md`
— not agreed at time of writing; Task 0 fixes that.

### Task 0: Contract field and source alignment

- [ ] **Step 1** — D1–D4: `head` source = **SHA of the FINALIZE merge**
  of the last wave's request, confirmed by the forge and recorded BEFORE
  `complete_request` (currently absent from the ledger — this is an addition, not a
  read). `merge_commit` candidate — proof of the approval act,
  it is NOT the source of `head`. Separate `tree_sha` field in
  `gate-authoritative` — SHA of the checkout COMMIT. Historical `head=None`
  values are not fixed by substitution.

### Task 1: Writing `head` in the wave path

- [ ] **Step 1: Failing test** — REAL path `candidate → finalize →
  S8`: `head` equals the SHA of the FINALIZE merge of the last request and does NOT equal
  `merge_commit` candidate. Different SHAs in the fixture are mandatory — otherwise
  the test cannot distinguish origin from non-emptiness.
- [ ] **Step 1a: Finalize-SHA write implementation** — confirmed by
  the forge, recorded in the request BEFORE `complete_request`: after completion
  the request is terminal.
- [ ] **Step 2: Failing test** — advancing the base between recording and
  a repeated entry does not change `head`.
- [ ] **Step 3: Implementation** — recording at the last wave transition to
  S8, before `_step_s8`; source — the ledger, not the forge.
- [ ] **Step 4: Run + Commit.**

### Task 2: `tree_sha` — run tree separately

- [ ] **Step 1: Failing test** — `gate-authoritative` carries `tree_sha`
  (SHA of the checkout COMMIT, not git-tree), and it differs from `head` when
  the base has moved. Plus: repeating a completed gate does NOT overwrite it.
- [ ] **Step 2: Implementation + Run + Commit.**

### Task 3: Tail

- [ ] **Step 1** — historical ledgers verified byte-by-byte before and after.
- [ ] **Step 2** — #391 is removed from waiting: the `head` check before
  creating the child and the failure test are done THERE, not here (they were
  planned twice in the first draft of the plan).
