# S7 Tail Control Run (@id:s7-control-run)

**Date:** 2026-09-21. **Run:** `review-pr-unreachable-base-coverage-20260921-3f8af3`.
**Target:** `devtools` (own repo), clone `out/live/devtools-s7` @ `1563a0e`.
**Subject:** real open tail `@id:review-scope-unreachable-base-coverage`
— uncovered `die 2` on unreachable base in `review-pr.sh`, not a filler.
**Entry:** `--brief` (not `--need`) — handwritten customer-brief that passed
vendored gate_check with 0 findings.
**Authoring harness:** `claude` / `claude-opus-5`, single pass, no automatic retries;
first failure — stop and investigate.

Subject of verification — §9.2 of the need-stage spec
(`docs/superpowers/specs/2026-09-15-need-stage-design.md`). Task execution is not part of the criterion.

## Round 1 — Stop at S4

All six authoring nodes — `exit 0` on first try; bundle (7 files,
1576 lines) committed locally. S4 gate failed with five findings of one class:

```
error GC-DT-CONTRACT: DT-01: delivers DEL-09 references charter#CON-01 —
  node 'charter' absent from bundle
  (known: acceptance, behaviour-spec, decomposition, design, requirements)
```

The other 42 `sources` references resolved (acceptance 18, behaviour-spec 9,
design 8, requirements 7). The instrument broke, not authoring: the gate listed
nodes from its own tuple, and `charter` was not in it, even though
`00-charter.md` was in the bundle. Classes `CON-*`, `M-*`, `OUT-*`, `RK-*`
exist ONLY in charter — meaning a deliverable originating from a constraint or
metric had no valid address in the bundle.

Fixed in **PR #313** (`81d0bae`): the index composition is derived from the declared
bundle composition (`bundle_dag.node_filenames()` over the active DAG), no second
node list remains; duplicate definition count reaches the reference check
(`node_id_counts`, reference to a doubly-defined id is rejected as ambiguous). Contract
clarified — §3b.2 of the decomposition-node spec.

### Bundle Migration

Commit `3dae57f` on the run branch. Formatting only: 14 `#### <ID>` headings
inserted ABOVE existing items, 0 original lines lost, all added non-empty lines
are headings (verified against committed original `966f151`). Thirteen items where
id was already at the start were promoted mechanically; `M-01` — owner's editorial
decision on where to place the definition, text verbatim. Six ids mentioned only inside
prose (`G-01/02`, `P-01/02`, `J-01/02`) were NOT promoted to definitions.

`upstream_hashes` recalculated cascadingly in topological `BUNDLE_DAG` order
— 8 pins in 5 nodes, replacement by pin line text. First attempt went through
`split_frontmatter`/`join_frontmatter` and rewrote
`traces_to: [charter]` to block style, stripping quotes from hashes; rolled back as
an edit to the authored text beyond the task.

## Round 2 — §9.2 by Item

| §9.2 criterion | fact |
|---|---|
| runner reached `waiting_human_merge` ON ITS OWN | yes, without intervention after green S4 |
| bundle-PR merge via `make human-merge` | #314, `merged_by=andrei-shtanakov`, head pinned with `--expect-head` |
| `resume` confirmed fact and transitioned to S8 | `merge: completed (merged=True)` |
| S8 `exit=0`, NOT `merged_unverified` | `gate-authoritative: completed (exit=0)`, `status: completed` |
| draft tasks-PR created | #328 (draft) |
| approved tasks-spec received | `status: approved`, `version: 2`, `approved_by: andrei-shtanakov`, `validation: pass`, `traces_to: [decomposition]`, pin on merged node |

Frontmatter normalization after approve — PR #329.

§I12 path: bundle-PR #314 → nodes #316→#317, #318→#319, #320→#321, #322→#323,
#324→#325, #326→#327 → tasks-PR #328 → conform #329.

## Negative Control — AGREED DEVIATION

The standard path (`waiting_human_merge` → human merge → reconciliation) was traversed
live. The bypass — merge outside runner from `stopped_review`/`stopped_author`/
`stopped_gate` — was NOT reproduced live. Instead, three regressions on
fixed SHA `81d0bae`:

- `test_resume_from_stopped_review_pr_merged_out_of_band_runs_s8`
- `test_resume_from_stopped_author_pr_merged_out_of_band_runs_s8`
- `test_resume_from_stopped_gate_pr_merged_out_of_band_runs_s8`

3 passed. **This is a deviation, not fulfillment**: the live bypass remains
unverified, and the run cannot be cited as evidence for §9.2 IN FULL.

## Human Acts — Nine Instead of Eight

1 bundle-PR merge + 6 §I12 candidate-PR merges + 1 tasks-spec approve +
**1 lost**: candidate #315 merged correctly, but the finalizing command was
run by an agent that had no `AUTHORIZED_APPROVER_ACCOUNTS` in its environment.
The circuit saw an empty allowlist, did not recognize the signature, request
`approve-1-0-1` — `invalidated`. Operator error, not process cost.

## Pipeline Findings

| # | observed defect | status |
|---|---|---|
| 1 | charter not addressable in `delivers.sources` | closed #313 |
| 2 | agent merge of finalize rejected by forge (6/6 nodes, exit 4) | devtools#277, confirmed again |
| 3 | `AUTHORIZED_APPROVER_ACCOUNTS` does not survive process boundary | new item |
| 4 | approval policy comes from verifier's environment | new item |
| 5 | green gate does not clear `gate-findings.txt` from previous round | new item |
| 6 | tasks-PR classified as code due to `evidence/*.jsonl` | new item |
| 7 | approval stamp reformats authored frontmatter | new item |
| 8 | Copilot showed up on #317 despite "OFF by default" rule | new item |

Details — in corresponding `TODO.md` items.

## Cost

Paid: **single authoring pass** of six nodes (claude-opus-5, all `exit=0`
on first try) and **one terminal review round** on PR #313 (approve, 0 findings).
Bundle-PR review and all six signature envelopes — free prose-only scope attestations
`kind=prose-only`: model not called, budget not spent. The instrument does not give a
dollar ceiling: `ops._author_argv` builds the call without `--max-budget-usd`.
