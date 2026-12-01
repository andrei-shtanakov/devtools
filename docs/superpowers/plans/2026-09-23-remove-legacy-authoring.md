# Removal of legacy authoring path (S13) — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the legacy authoring path (full bundle in one PR) is removed from
execution; historical ledgers are still readable, and an attempt to execute the
legacy path refuses with a named reason.

**Spec:** `docs/superpowers/specs/2026-09-23-remove-legacy-authoring-design.md`
— **agreed by owner 2026-09-23**; Task 0 closed.

**Tech Stack:** Python 3.12, `uv run --frozen pytest`, branch → PR → review.

## Global Constraints

- Execution is removed, NOT history: the `authoring` field and its deserialization
  default `"legacy"` remain (D2).
- A test that EXECUTES the legacy path — is deleted; a test that READS a legacy
  ledger — stays (D5).
- Each task leaves the suite green: full run after each.
- Commits in Russian, trailers `Epic: eco.dark-factory` and `Co-Authored-By`.

---

### Task 0: Spec agreement (external effect — owner decision)

- [x] **Step 1: Get decision on D1–D5.** Received 2026-09-23:
  D1–D5 supported, three clarifications added (exact list of steps in D1;
  tracelessness of refusal in D3; acceptance on ledger copies + fixtures).
  Go signal for execution received in a separate owner line; merging this
  PR was not counted as that signal. Decisions: resume legacy — refusal (D3); `--waves` —
  accepted as no-op (D4); history read guards survive the cleanup (D5).

---

### Tasks 1–3 — second edition (2026-09-23)

The first edition put the resume guard first: "the guard is written while the code being
removed is still in place — otherwise there is nothing to verify it against when red". The
argument is correct and preserved, but the order did not follow from it. The guard makes
the legacy path unreachable via `resume`, and **50 tests turn red in the same commit** —
the suite stops being green exactly where the plan promised the opposite. Volume measurement
(spec §6): removing the tuple drops **130 tests out of 234**, and by the first analysis
**half of them guard code that will survive the whole task**.

Hence three deliveries instead of six tasks. Three PRs — **the structure of work, not
permission for three paid review rounds**: the budget is confirmed by the owner separately.

---

### Task 1: Coverage of preserved behavior moves to waves

**While the legacy path is still working** — otherwise there is nothing to verify the
transfer against.

- [ ] **Step 1: Breakdown by behavior.** Each of the 130 gets exactly one
  outcome — transfer / rewrite under waves / deletion (spec §6, table).
  Failure color is not an outcome. Annotation — in the PR body.
- [ ] **Step 2: Transfer.** Candidate — green after switching mode;
  **confirmation — mutation of the subject**, not green color: a test can go green
  without reaching what it was testing.
- [ ] **Step 3: Rewrite.** The subject is preserved, the old wiring does not reach it —
  the wiring is rewritten for a wave run. Same two steps: green, then red on mutation.
- [ ] **Step 4: Balance.** Counts converge by name AND by parametrized cases;
  discrepancy is explained by name.
- [ ] **Step 5: Run + Commit.** Full suite green; production not touched.

Subjects to watch especially (they inflated the volume): gate grammar and
`delivers`-source resolution, DT-contract, disp-backend (slug pin,
anchors, foreign pipeline-dir), S8 fully, `verify`/WS-lock.

---

### Task 2: Refusal guards

**Files:** `governance/runner.py`, `governance/spec_loop.py`, tests

- [ ] **Step 1: Resume guard.** Written and verified on red (commit
  27fa69c, not in master): check at the very start of `resume`, before reconciliation,
  ledger write, git and evidence.
- [ ] **Step 1a: Tracelessness** — a separate test: `run.json` byte-for-byte
  the same. "Refused" and "refused without trace" are different properties, the second
  breaks silently.
- [ ] **Step 2: `--legacy` — named refusal** with the same named reason;
  `--waves` is accepted and changes nothing (D4).
- [ ] **Step 3: Verification child — explicitly defined behavior** (spec
  §4). Refusal before side effects; `authoring` is NOT automatically changed
  for the child; reading and locking from `merged_unverified` are preserved.
  The test asserts exactly this, not "it happened this way".
- [x] **Step 3a: Separate task created** — devtools#384, restoring
  verification for `merged_unverified` (outside this delivery's scope, spec
  §4/§8). Creating the issue is not permission to begin implementation.
- [ ] **Step 3b: Remove 14 tests that the guard makes unreachable**
  (transferred from Task 3, owner decision 2026-09-23). They call `resume`
  of a legacy-mode run — exactly what the guard prohibits; keeping them would only be
  possible by bypassing the guard in tests, i.e. removing the barrier by the method
  it was placed against. Each of the 14 has already been individually assigned the
  outcome "deleted with behavior" in the Task 1 inventory. The other 18
  mode-labeled tests do not call resume and go to Task 3.
- [ ] **Step 4: Run + Commit.** Suite green — Task 1 has already moved coverage
  of preserved behavior off the legacy path.

---

### Task 3: Deletion

**Files:** `governance/runner.py`, `Makefile`, `CLAUDE.md`

- [ ] **Step 1** — five tuple steps (`_step_push`, `_step_pr`,
  `_step_ready`, `_step_review`, `_step_verdict`), `_step_merge` (goes away
  with its only caller) and `_LEGACY_STEPS` itself; `advance` runs the single
  tuple.
- [ ] **Step 1a: Show that the S8 seam is intact** — `_step_s8` is SHARED and reachable
  via op `merge`, which in waves writes `_next_wave`, not `_step_merge`.
  Wave run to `completed` after deletion — in the PR body. This is the place where
  the edit breaks waves SILENTLY.
- [ ] **Step 2** — 16 `_waves(state)` branches collapsed; predicate deleted;
  acceptance: `grep -c "_waves(" governance/runner.py` → 0.
- [ ] **Step 2a: Fate of the commenting branch `_stop_with_comment`**
  (owner decision 2026-09-23, from delivery 1 finding). It keys on
  `state.pr`, and `state.pr` is set by THE ONLY step — `_step_pr`,
  deleted by this task. Verify reachability after deletion:
  unreachable — delete the branch and its test
  (`test_stop_with_comment_saves_status_before_commenting`, which remained
  on the legacy path for this reason). **Populating `state.pr` with the candidate-PR
  number is NOT needed** — that is a behavior change, not legacy path deletion,
  and is not in S13 scope. The helper and its LIVE "no PR" branch (writes
  `stop-reason.txt`, prints reason) remain under coverage: guarded by
  `test_waves_resume_on_terminal_request_stops_stale`.
  The "status before comment" discipline on the live path is guarded by
  `test_wave_pause_saves_status_before_commenting` — a second implementation
  of the same property, in `_wave_pause`.
- [ ] **Step 1b: Close the entry via bundle-PR recovery** (spec
  §4a). `spec_loop.recover_run_from_github` — explicit refusal with named
  reason instead of reconstruction; recognition is preserved; order
  rearranged — wave recovery FIRST. Five tests
  `test_recover_*` broken down by subject: recognition checks preserved as-is,
  recovery expectations rewritten to refusal, case of coexisting bundle-PR
  and wave candidate added.
- [ ] **Step 2b: What becomes unreachable together with `_step_verdict`**
  (delivery 1 finding). The runner calls it ONCE each:
  `facts_from`, `merge_gate.decide`, `build_authority`, `load_safety`,
  `ops.pr_files`, `ops.unresolved_threads`. Verify by call sites, not from memory.
  `merge_gate`, `build_authority`, `load_safety` also live in
  `approve_node`/`policy_sources` — do NOT touch those; `facts_from` and two
  Ops primitives after step deletion are left without callers, and their fate
  is decided separately, not together. S13 scope — removing EXECUTION
  of the legacy path; cleanup of orphaned functions beyond that requires a
  separate owner decision.
- [ ] **Step 3** — delete ONLY tests that received the "deletion" outcome in
  Task 1. Count decrease is explained by name.
- [ ] **Step 4: Historical ledgers** — console and WS-lock on REAL
  `out/governance-runs` (14 legacy + 2 waves) **on a copy, do not touch originals**;
  plus reproducible fixtures for each class for CI: the live check dies with the session.
- [ ] **Step 5: Docs** — `Makefile` help, CLAUDE.md line: path deleted,
  date and decision named.
- [ ] **Step 6** — both refusals (`spec-loop --legacy`, `resume` legacy)
  shown by output in the PR body; TODO: S13 closed, evidence attached.
