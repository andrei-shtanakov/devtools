# Live Acceptance of DT Deliverables Contract (devtools#282)

**Date:** 2026-09-21. **Run:** `s6-op-resume-devtools-276-20260921-2c43e7`.
**Target:** `devtools` (own repo, not a neighbor — PR with authored content goes
where we are owners), clone `out/live/devtools-282` @ `02cf71b`.
**Subject:** real open defect devtools#276, not a filler.

Before this run the entire pipeline had only been verified by unit tests. Three assertions
required live observation, and each was verified by repo judge verdicts, not
by the authoring model's self-report.

## Observation 1 — Authoring Emits the Contract

Generated `30-decomposition.md` (commit `261026d`):

| fact | value |
|---|---|
| `dt_contract_version: 2` in frontmatter | present |
| DT tasks | 3 |
| `delivers:` blocks | 3 of 3 |
| declared deliverables | 22 (DT-01: 4, DT-02: 14, DT-03: 4) |
| of which with `covered_by` | 14 |
| with `restates` | 0 (no repeats in this bundle) |

## Observation 2 — Gate Accepts Live Output

| judge | verdict |
|---|---|
| `dt_contract_findings` (node index from bundle files) | **0 errors, 0 warnings** |
| `parse_dt_tasks` — form findings | none |
| S4-gate of run | `gate-findings.txt` NOT created — no errors, no warnings |

Node index against which `sources` were resolved: requirements 22 ids,
design 6, behaviour-spec 20, acceptance 21, decomposition 3.

Absence of the findings file — incidental confirmation of slice 3: before the default flip
this run would have received a warning about legacy on every green gate.

## Observation 3 — Projection Arrives in Live tasks.md

Delivered as PR #309, `spec/s6-op-resume-devtools-276-20260921-tasks.md`:

| fact | value |
|---|---|
| tasks | 3 |
| `**Delivers:**` meta-lines | 3, totalling all 22 ids |
| own `- [ ] DEL-NN (kind): …` items | 8 |
| scenario items with annotation | 9 (carry 14 covered deliverables) |

8 own + 14 covered = 22 declared. None lost; the same assertion is independently
held by the bridge post-condition, which would have refused delivery on any loss.

## Full Path

| phase | fact |
|---|---|
| authoring 6 nodes → gate → bundle-PR | #296, review-circuit approve, merged by owner → `eb56e73` |
| §I12, charter | candidate #297 → finalize #298 |
| §I12, requirements | #299 → #300 |
| §I12, behaviour-spec | #301 → #302 |
| §I12, design | #303 → #304 |
| §I12, acceptance | #305 → #306 |
| §I12, decomposition | #307 → #308 |
| delivery | `completed`, tasks-PR #309 |

## Acceptance Findings

### 1. devtools#277 Confirmed Live, Six Times in a Row

Agent merge of finalize-PR was rejected by the forge **on every** one of the six nodes:
branch protection requires an approve and green `test`, while `merge-pr.sh` is called
immediately after PR creation, when checks are still `pending`/`queued`. The failure is
correct (exit 4, fail-closed), but it means the automated §I12 step never completes.

Workaround applied by operator manually: after creating finalize-PR publish a review
(`review-pr.sh` — PR is prose-only, scope attestation issued, model not called, budget not spent),
wait for green checks and then merge. Five of six finalize-PRs went this way (#300, #302, #304, #306, #308);
#298 was merged by owner before operator got to the merge.

This is not a protection bypass, but a missing step in the wrapper: it must wait for checks
and publish the attestation BEFORE attempting the merge. Item lives in #277.

### 2. Covered Deliverable Annotation Became Impractically Long

Behavior change introduced together with §3b.6 and NOT announced then: in slice 2
the annotation carried only the id (`(DEL-02)`), now — full deliverable text for ALL
covered ones, not just repeats
(`append(d.id)` → `append(_deliverable_text(d))`, `a286b91` → §3b.6).

On a live bundle this produces checklist lines under 370 characters: a single scenario item
carries the full statements of two covered deliverables.

Both sides have merit, and the choice is the owner's: the old form did not convey the
covered deliverable's obligation to the implementer at all (against §3b invariant),
the new one conveys it but makes the item hard to read.
