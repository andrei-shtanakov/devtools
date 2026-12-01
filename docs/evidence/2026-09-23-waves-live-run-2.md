# Live Acceptance of Wave Mode, Run 2 of 2 (devtools `@id:waves-live-acceptance`)

**Date:** 2026-09-23. **Run:** `i5-traceless-noop-after-abandon-20260923-3e0ea3`,
`authoring: waves`, `merge_authority: human` (hardcoded), status — `completed`.
**Target:** `devtools`, clone `out/live/devtools-171` @ `ead354d` — tree **with
fix #362**.
**Subject:** real open defect devtools#171 — §I5 declares no-op traceability a
verifiable property, but there is a reachable path where `run.json` has already been
rewritten yet the operator is told that re-publishing was not performed.
**Brief:** `out/discovery-briefs/i5-traceless-noop/discovery-brief-customer.md`,
customer-frame, `generated_by: operator`; clearance verified with `inspect_brief` before launch.

Run 1 — `docs/evidence/2026-09-22-waves-live-run.md`.

## Key Difference Between the Two Runs

Both fulfilled all four §6.3 criteria. But **they fulfilled them differently**, and
exactly this difference makes the second acceptance meaningful rather than repetitive:

| | run 1 (2026-09-22) | run 2 (2026-09-23) |
|---|---|---|
| tree | before fix #362 | after fix #362 |
| `405` failures on finalize merge | **5 of 5** waves | **0 of 5** |
| manual `resume` due to non-green checks | 5 | **0** |
| operator's external script | **present** — waited for green and repeated `resume` | **not launched** |
| envelopes merged by agent | 5, each after a workaround | **5 consecutively, autonomously** |
| edge-check rounds | 24 | 18 |

Run 1 showed that the circuit **reaches completion with operator assistance on each wave**. Run 2 showed that it completes **on its own**. The first is insufficient for the default flip: what is being certified is the unassisted circuit.

## Signatures (ledger, verified against forge facts)

| request | nodes | candidate | `merged_by` | envelope | `merged_by` |
|---|---|---|---|---|---|
| approve-1-0-1 | charter | #363 | andrei-shtanakov | #364 | ai-prosto |
| approve-1-1-1 | requirements | #365 | andrei-shtanakov | #366 | ai-prosto |
| approve-1-2-1 | behaviour-spec | #367 | andrei-shtanakov | #368 | ai-prosto |
| approve-1-3-1 | **design + acceptance** | #369 | andrei-shtanakov | #370 | ai-prosto |
| approve-1-4-1 | decomposition | #371 | andrei-shtanakov | #372 | ai-prosto |

Agent/human distinguisher is clean: no candidate merged by agent, no envelope by human.

## Four Criteria §6.3

| criterion | expectation | fact |
|---|---|---|
| human acts on bundle | 6 | **6** |
| edge-check evidence and its review on each candidate | on all | **5 of 5** |
| paid model reviews on candidate/finalize | 0 | **0** (prose-only scope attestation everywhere) |
| node edits after approval without `--reopen` | 0 | **0** |

All five edges — `PASS`.

## Edge-check: 18 rounds

| wave | nodes | rounds |
|---|---|---|
| W1 | charter | 1 |
| W2 | requirements | 8 |
| W3 | behaviour-spec | 3 |
| W4 | design + acceptance | 5 |
| W5 | decomposition | 1 |

**Wave 2's eight rounds are almost entirely authoring, not textual:** of eight
rounds only two caught the original text, the rest — consequences of my own fixes.
The observation worth recording: the circuit catches not just the first text, but also
**fix regressions**, which is for the acceptance more a property than a cost.

Three classes that contributed more than half of findings across both runs:

- **criterion verifiable by reading, not by observation** (R3/R4);
- **obligation without trace** — and separately the fact that an honest caveat about
  the missing trace does NOT remove the finding: cure is removing the obligation;
- **edit unit larger than derivation unit** — the removed decision survives in a
  neighboring paragraph, table or heading.

Fourth class, observed only in the second run: **a fix eliminating form introduces a
substantive error**. Twice a criterion's wording was changed without rechecking against
the scenarios it must cover (NFR-05 received an unsatisfiable condition; a reference to
BEH-18 justified an obligation that it does not directly require).

## Two Failures That Were Not Findings

- **`invalid_line_range`** (wave 2): reviewer referenced lines 353–358 in a 356-line
  file, and the wave verdict was voided. Failure is fail-closed and substantively correct —
  a finding with a non-existent address does not count — but the cost of a two-line miss
  is a lost entire round. Did not reproduce again.
- **Word form in pin** (wave 4): `S-obligation` was pinned as
  `reconciliation record`, while the prescribed formulation in the same design reads
  "possibility of **recording** reconciliation §I3" — the substring is absent. The requirement
  would have failed on text written following its own instruction. Pin moved to the
  immutable part `reconciliation §I3`.

## Declared Deviation

Wave 4 design declared a deviation from **BEH-21** (signed in wave 3):
the scenario asks for a formulation about an unestablished fact on all three inputs,
but the mechanism gives it only on `base_sha` — on the other two the fact is established
by the call, and "not established" would be a lie about its own state.
Deviation declared in design with reason; `--reopen behaviour-spec` was not requested by owner,
wave 4 candidate was merged together with it.

## Delivery

Tasks-spec: **PR #373**, draft. Approval — a separate owner decision.

## Conclusion

S13 condition (two live runs) is fulfilled, and the second run removed what was missing
from the first: the circuit completes a wave on its own. Flipping the default to `waves`
and removing the old path are **separate steps and a separate owner decision**;
S13 explicitly separates them ("default after two live runs — waves; old path removed in a
separate item").
