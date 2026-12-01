# Live Acceptance of Wave Node Approval Mode (devtools `@id:waves-live-acceptance`)

**Date:** 2026-09-22. **Run:** `stray-md-disables-i8-for-legacy-v1-20260922-51772c`,
`authoring: waves`, `merge_authority: human` (hardcoded).
**Target:** `devtools` (own repo), clone `out/live/devtools-173` @ `ed5573c`.
**Subject:** real open defect devtools#173 — a stray `.md` in the bundle directory
silently disables §I8 verification for legacy-v1. Not a filler.
**Brief:** `out/discovery-briefs/stray-md-i8/discovery-brief-customer.md`,
customer-frame, `generated_by: operator` (written by fleet agent following the
previous live acceptance example), blob `9c9ad4a0…`; clearance verified with `inspect_brief` before
launch — gate passed, zero blocking questions.

Spec: `docs/superpowers/specs/2026-09-22-sequential-node-approval-design.md`,
acceptance criterion §6.3. This is the **first** of two live runs after which S13
provides for flipping the default to `waves`; the default remains `legacy`.

## Four Criteria §6.3

| criterion | expectation | fact |
|---|---|---|
| human acts on bundle | 6 | **6** (5 candidate + 0 finalize; sixth — tasks-spec merge ahead) |
| edge-check evidence and its review on each candidate | on all | **5 of 5**, review by `ai-prosto` with marker `ai-prosto-edge-check` |
| paid model reviews on candidate/finalize | 0 | **0** — prose-only scope attestation on all five finalize |
| node edits after approval without `--reopen` | 0 | **0** |

## Signatures (ledger `run.json`, verified against forge facts)

| request | nodes | candidate | `merged_by` | envelope | `merged_by` |
|---|---|---|---|---|---|
| approve-1-0-1 | charter | #348 | andrei-shtanakov | #349 | ai-prosto |
| approve-1-1-1 | requirements | #350 | andrei-shtanakov | #351 | ai-prosto |
| approve-1-2-1 | behaviour-spec | #352 | andrei-shtanakov | #353 | ai-prosto |
| approve-1-3-1 | **design + acceptance** | #354 | andrei-shtanakov | #355 | ai-prosto |
| approve-1-4-1 | decomposition | #356 | andrei-shtanakov | #357 | ai-prosto |

Five requests on six nodes: W4 approves `design`+`acceptance` pair in one request.
Agent/human distinguisher is clean: no candidate merged by agent, no envelope by human.

Approval policy was read from a repository created the same morning:
`github:andrei-shtanakov/approval-policy@12d198fb…:policy/approvers.env`,
fingerprint `v1:31bf16586b6cfbb69a29b23d8850bfe57931d99b` — the same in all five requests.

## Edge-check: 24 rounds, 26 findings, zero false

| wave | nodes | rounds | findings |
|---|---|---|---|
| W1 | charter | 1 | — |
| W2 | requirements | 3 | 2 major, 2 minor |
| W3 | behaviour-spec | 7 | 1 major, 8 minor |
| W4 | design + acceptance | 4 | 1 major, 3 minor |
| W5 | decomposition | 9 | 3 major, 6 minor |

All five edges — `PASS`:
`charter-vs-customer-brief`, `requirements-vs-charter`,
`behaviour-vs-requirements`, `design-vs-requirements-behaviour` +
`acceptance-vs-requirements-behaviour`, `decomposition-vs-design-acceptance`.
Absent basis named explicitly, not dissolved into "all matched":
`charter-vs-engineer-brief` → `N/A` per rule `R0-no-engineer-brief`, model not called.

**None of the findings turned out to be false, and all were caught BEFORE the human act.**

## What the Run Showed — About Mechanics

1. **devtools#277 reproduced live, on the wave circuit.** `--approve-node`
   publishes scope attestation (step added after the last acceptance — works) and
   **immediately** tries to merge finalize, receiving
   `405 Required status check "test" is in progress`. Failure is correct and
   fail-closed, but the wrapper does not wait for checks it cannot bypass.
   Observed on each of the five waves. Operator workaround: wait for green and
   repeat `resume`.
2. **Pause text names the wrong PR.** After finalize merge failure the button prints
   `wave=N/5: waiting for human merge of candidate-PR #<candidate>`, even though
   candidate was already merged by human and finalize-PR is what's being waited on.
   Diagnostics sends the human to do what has been done.
3. **`edge-findings.txt` survives the state it described.** The file showed findings from
   the previous round after a gate stop and after a failed launch. For `gate-findings.txt`
   this class is closed (`@id:gate-findings-stale-on-green`), for edge — not.
4. **`spec-loop` deliberately does not continue `stopped_*`** (rc=2, no hidden retries) —
   the entry after a bundle fix is different: `behaviour-run resume`. This is correct
   behavior; the error was in the operator's launch wrapper.
5. **Tasks-spec delivery goes from `spec-loop`, not from `behaviour-run resume`.**
   A run taken to `completed` by the runner remains without tasks-PR until the next
   button press.

## What the Run Showed — About Authoring (cost of 24 rounds)

Findings are distributed non-randomly, and three classes contributed more than half:

- **Criterion verifiable by reading source** (R3/R4). Behaviour-spec for an internal
  library defect is naturally written in terms of function names — and each such
  criterion does not turn red, i.e. is not tested. Authoring brief takeaway: nodes for
  an internal defect should be written in operational output language from the start,
  leaving unit-level to design stage.
- **Obligation without trace** (R3). Design and decomposition created commitments
  not required by any FR/NFR or AC. Naming the missing trace as an honest caveat
  **does not help** — the finding returns; cure is removal.
- **Edit unit larger than derivation unit.** The removed decision survived in a
  neighboring paragraph, table or heading: the guard in the module map, DEL-36 in
  the range and "out of scope", task count and red order after merging DT-02 into DT-01.
  Five of nine rounds on W5 — exactly this.

## Resolved Three-Rule Conflict (owner decision)

On W5 three rules converged: deterministic gate (`GC-DT-GRAPH`: for `type: verify` the
owner of the observed file must be in the `depends_on` closure), design ("Red-design frame",
step 2: BEH-07 is red BEFORE the filter delivery) and decomposition invariants (single
scenario coverage, single test-file owner). Cannot satisfy simultaneously: a verify-task is
authored on an already-green tree.

Owner decision — **merge DT-02 into DT-01**, preserving the red → green order inside the task;
`--reopen design` was not needed because #354 locks the red order, not a separate red-test delivery.
Outcome: three tasks (DT-01 implement, DT-03 mutations, DT-04 diff), both test files at one owner,
red BEH-07 held by task mode (`type: implement` without `tdd_waiver`), not by a delivery document
without a trace.

## Delivery

Tasks-spec: **PR #358**, `spec/stray-md-disables-i8-for-legacy-v1-20260922-tasks.md`,
draft, 3 DT-tasks, 37 items, `Delivers:` carries DEL-01…DEL-28.
Next human boundary — tasks-spec approval.

## Conclusion

The wave circuit operated correctly on substance: the human gate moved inside authoring,
each node approved against the already-signed parent, no node was edited after approval,
zero paid reviews on envelopes. For the default flip (S13) a second live run is needed; until then
the default remains `legacy`.
