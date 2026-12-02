# Semantic review of bundle nodes — `edge-check`

Date: 2026-09-21. Status: draft (agreed by sections with owner in session
2026-09-21; awaiting owner text review). Epic: `eco.dark-factory` (decision 3
from 2026-09-20).

Foundations:
- architecture plan — `prograph-vault/authored/notes/2026-09-13-pipeline-interview-to-implementation-plan.md`;
- owner decisions 2026-09-20 —
  `prograph-vault/authored/notes/2026-09-20-pipeline-and-polygon-decisions.md`,
  primarily decision 4 (sequential node approval), decision 5
  (bundle documents as oracle), decision 8 (discovery approval brief circuit);
- actionable item — `TODO.md` `@id:bundle-edge-check`.

Purpose: introduce explicit semantic review of bundle nodes before human
gates and publish a verifiable checklist pinned to a specific head SHA.

## 1. Goal and Boundary

### 1.1. What is observed today

Bundle documents receive no semantic review on PRs. After the review scope router
was rolled out, `workstreams/*/spec/*` paths are declared prose
(`contracts/review-scope/v1/prose-paths.env:18`), and a prose-only PR receives
a scope-attestation — "approve without a single model glance"
(`review-pr.sh:959` and below). Step S6 of the run (`governance/runner.py:2235`,
`_step_review` → `Ops.review` → `review-pr.sh`) sees exit code 0 on such a PR
and continues. The steward mechanical gate meanwhile works and checks structure:
references exist (`GC-TRACE`), pins are fresh (`GC-STALE`), every Must/Should
requirement is covered by a scenario, commitment or waiver with a named reason
(`GC-BEH-COVERAGE`), a scenario has a declared check (`GC-CHECK-PLANNED`).

Result: **structural connections** are verified, **semantic correspondence**
is not. "Scenario references FR-03" is proven; "scenario actually implements
FR-03 and doesn't introduce unjustified obligations" — it isn't.

The comparison baseline for this spec is exactly today's scope-attestation without
LLM verification. Eight rounds of terminal review on the bundle
`durable-continuation-checkpoint-evidence-20260915` and fourteen more rounds
of rework — a historical example of document consistency
(`docs/evidence/2026-09-15-need-stage-live-run.md`), which happened **before**
the router; this work is not motivated by savings relative to it.

### 1.2. What is introduced

A check "node against its declared foundations under declared rules",
performed before the human gate of decision 4, and a published checklist
whose applicability is proven for a specific PR head SHA.

### 1.3. What this work is not

- Not an authoring cycle: the tool doesn't edit documents and doesn't manage
  convergence. The cycle stays with the existing authoring path and disputatio.
- Not a replacement for the mechanical gate: structural checks stay with the gate;
  repeating them with a model call pays for what's already proven computationally.
- Not a review of diffs: the subject is the document and its foundations as a whole,
  not a change.
- **`PASS` does not mean `approved`.** The human gate remains a human act;
  the checklist and findings are what they read before making a decision.
- Cascading changes don't disappear: pinning foundations doesn't let them
  change unnoticed, but revising an already-approved document still requires
  checking the actuality of dependent results (§6.3).

## 2. Decisions

| # | Decision |
|---|---|
| D1 | The check unit is a node with **all** its foundations, not a document pair: "design covers behaviour" and "design doesn't contradict requirements" — one judgment |
| D2 | The edge set is derived from the run profile (`upstream` of the artifact), plus declared bindings of the discovery plane and implementation stage; edge count is not in code |
| D3 | The rules catalog in v1 lives in `devtools`, beside the check executor; copies in target repos are not created |
| D4 | Isolation: contents of prepared copies are passed in the request, no tools are given to the reviewer, working directory is an empty temporary directory outside the workspace; no network tools, only the model call transport is allowed |
| D5 | Metadata is written by the tool, not the model: `inputs`, hashes, `absence`, `rules`, `context`, `reviewer`. The model returns results by rule items and findings; the tool checks the response schema, references to input files, and validity of line numbers |
| D6 | Four result states: `PASS`, `FAIL`, `N/A`, `ERROR`, the last with a machine `error_code`. `PENDING` — state of a check at the coordinator, not in the result record |
| D7 | `N/A` is determined by the applicability rule **before** the model call and carries `absence` (path relative to bundle root + rule id authorizing absence). Missing mandatory input — `ERROR`, not `N/A`. Read error is not counted as absence |
| D8 | Two identities: `check_identity` (ordered rules + reviewer instructions + request template + response interpretation rules + severity policy) and an identifier with hash of the profile that determines the edge composition |
| D9 | Result key — subject (set of files with roles), ordered set of foundations with roles and hashes, applicability decision, `check_identity`. Temporary paths and check time are not in the key |
| D10 | A key may have multiple attempts (`attempt_id`); the active result — **last completed attempt**, historical `PASS` search is prohibited |
| D11 | Invalidation is a consequence of the key, not a separate reset graph; chain readiness the coordinator computes separately from result actuality |
| D12 | Trust — to origin, not location: active results are read from the ledger of the trusted check process, not writable by the authoring agent. Evidence in the PR branch is a portable report, not an approve basis and not a check input |
| D12a | **How D12 is currently enforced — defense-in-depth, not a boundary** (devtools#448). No write inaccessibility in the layout: the authoring agent (`claude --dangerously-skip-permissions`) writes anywhere by absolute path, and the run directory outside the target tree (or inside it on self-target) doesn't change anything. What holds is the runner tripwire: every authoring agent invocation (`ops.author`, `ops.author_disp`) is wrapped in a sha256 snapshot of all `edge-check/` files of its own run before and after, absence of the directory and file is also a state. Divergence = plant: directory goes to quarantine `edge-check.tampered-<UTC>` (coordinator reads exact path `edge-check`, quarantine is unreachable), planted content is not reused, edges are rechecked at cost; `stopped_author` status is written first; output of the caught invocation (node file, with disp — also pipeline directory, plus files of sibling nodes of the wave changed during the call window) is transferred to run quarantine `tampered-<UTC>` — otherwise the skip-branch would accept it on resume as a ready node; resume re-authors the node. **Not covered:** writing to `edge-check/` outside the authoring call window — by other runner invocations themselves (discovery S0, `ops.review` on finalize), to `edge-check/` of another run, and by agents outside the runner (spec-runner executors). Candidate "reuse only on file hash matching the runner record" (devtools#469 p.1) was removed 2026-09-29 as already implemented: reuse requires a consistent pair — edge file and `ledger.jsonl` row with the same D9 key. **Write boundary of the authoring claude call — sandbox v1** (devtools#469 p.2, live acceptance 2026-10-12/13, `docs/evidence/2026-10-12-author-sandbox-live-acceptance.md`; design `2026-09-29-author-agent-sandbox-design.md`): on macOS the call runs under `sandbox-exec`, write — only to a fresh call directory outside the devtools checkout; `run_dir` of the run, including `edge-check/` and ledger, is outside the agent's write access; the node file into the bundle is transferred by the runner. This is a sandbox with limited guarantees, not full agent isolation (§17 of the sandbox design). The tripwire above remains a belt over it. Guarantee — against the authoring agent during the call and its descendants; spawn site inventory and delegation invariant protect against direct and accidental boundary bypass, **not** against intentionally malicious PRs changing unprotected runner code — residual risk of PR review (Q2, §19 p.3 of the sandbox design). **Not covered by the sandbox, by name:** disp (run with `author_backend=disp`, flag `--author-backend disp` — refusal "disp outside v1"); codex and any harness other than claude — authoring by them refuses at the launch boundary, their review (`review-pr.sh`, edge-check) and interactive work are not restricted; spec-runner executors (spec-runner#600); other agents outside the wrapper — discovery S0, edge-check reviewer, `ops.review`; writing to `edge-check/` outside the authoring call window (see above); and limits of §17 of the sandbox design — reading secrets outside the closed list, open network, GitHub API via found tokens, model token, descendants that outlived the call, Apple Events, runner reading previous bundle contents. Outside macOS (VPS) authoring is absent — refusal before the call |
| D13 | Applicability to SHA is proven by reading the blob on the chosen commit and recalculating the same SHA-256 that was computed during the check, plus verifying the entry type and mode and confirming declared absences |
| D14 | Publication: first an evidence commit, then fixing the final SHA, then verification, then review. After submission the head is re-verified |
| D15 | Return codes are taken from the existing runner dictionary; no new values are introduced. Code 0 requires, among other things, successful review delivery |
| D16 | Transfer of the checklist into the published verdict is allowed only if the changed paths of the PR lie entirely within the declared surface (bundle files + permitted evidence) |
| D17 | Document size — warning; inability to pass the full declared input — `ERROR` without truncation |
| D18 | Integration with disputatio (edge-check as its verification step) — out of scope, separate request to the neighbor |
| D19 | Implementation verification ("tests and code ← task with its acceptance criteria") — a dependent delivery stage: not claimed as implemented until addressable acceptance criteria appear (decision 5); not substituted by guesswork from the text |

## 3. Components and Boundaries

**`edge-check`.** Performs one check: prepares the declared input,
calls one reviewer in isolation (D4), validates the response, records the result.
Doesn't edit documents, doesn't manage convergence, doesn't publish, doesn't
decide on severity policy.

**Bundle coordinator.** Owns check state: knows the edge composition by
profile, finds active results by key, computes missing, stale and unready ones,
launches needed checks, assembles the checklist. Doesn't check anything itself
and doesn't edit documents; returning `FAIL` to authoring is the caller's or
operator's responsibility.

**Publishing adapter.** Owns PR applicability confirmation: verifies inputs
against the chosen commit tree, publishes one review and returns a return code
to the existing circuit. Doesn't run checks itself — returns the list of
non-applicable ones to the coordinator.

**Disputatio.** Remains an authoring tool (type `document`: "author ↔ reviewer"
cycle to convergence, circuit checklist declared by operator, round and token
limits declared). Connecting `edge-check` as its verification step requires
work on the neighbor's side: adapters there are wrappers of agent CLIs with
role permissions (reviewer by default allowed `Read`/`Grep`/`Glob`/`git`/`pytest`/`ruff`),
while the `verifier` package gives a static guarantee of no agent CLIs.
`edge-check` doesn't fit either lane, so in v1 it's self-sufficient (D18).

## 4. One Check

### 4.1. Input and Isolation

Input is **declared**, not assembled by traversing the tree: the subject (set of
files with roles — one for a document, code and tests for implementation),
foundations in the declared order, rules. Everything else is not input; missing
declared foundation — `ERROR`, not a guess.

Isolation is provided by the call structure: contents of copies are passed in
the request, no tools are given, working directory is an empty temporary directory
outside the workspace (otherwise CLI would pick up `CLAUDE.md` from neighboring
trees). Copies are ordinary files, without external links. Automatic loading of
user settings and MCP is disabled by mode flags; the actual launch configuration
is verified by a test (§9.1), not taken on faith.

Claim that follows and that the spec makes: **all explicitly passed inputs and
check configuration are fixed**.

### 4.2. Division of labor between tool and model

Model returns: result by each rule item, findings (class, location, statement).
Tool: prepares input, computes hashes, writes metadata, validates response schema,
checks that references lead to input files and line numbers are valid, applies
severity policy and derives the overall verdict. Classifying a finding — the
model's judgment; class validity and result computation — mechanics.

### 4.3. Result schema

| Field | Content |
|---|---|
| `schema_version` | record schema version |
| `edge` | check identifier (node type + foundation types) |
| `subject[]` | role, path relative to bundle root, SHA-256 of prepared copy, size |
| `bases[]` | same for each foundation, in declared order |
| `absence[]` | path and id of the applicability rule authorizing absence |
| `check_identity` | hash of the checking configuration (D8) |
| `profile` | identifier and hash of the profile from which the edge composition was derived |
| `rules` | set identifier and ordered list of items |
| `criteria[]` | `{id, status, reason}` for each rule item |
| `findings[]` | `{rule_id, class, location: {path, lines}, statement}` |
| `verdict` | `PASS` \| `FAIL` \| `N/A` \| `ERROR` |
| `error_code` | machine code on `ERROR` |
| `reason` | mandatory on `N/A` and `ERROR` |
| `context` | measured request size: units, counting method or estimate, reserve for response, declared ceiling |
| `reviewer` | harness and its version, actually known model identifier, effort |
| `attempt_id`, `started_at`, `finished_at` | attempt and its boundaries |

An empty `findings[]` itself proves nothing — completeness of the check is
shown by `criteria[]`. A missing mandatory item or invalid model response — `ERROR`.

### 4.4. States and their addressees

| State | What it means | To whom |
|---|---|---|
| `PASS` | no blocking findings; each item is fulfilled or failed only by advisory remarks (devtools#728) | human — as material for the gate |
| `FAIL` | semantic mismatch with location indication | document author |
| `N/A` | check inapplicable per declared rule, absence confirmed | no one; counted as completed |
| `ERROR` | check not completed | by `error_code`: timeout — limited retry on unchanged inputs; missing declared foundation — fix the input definition; exceeded ceiling — operator decision |

Neither `FAIL`, nor `ERROR`, nor `PENDING` give a positive outcome and code 0.

## 5. Edge Catalog and Rules

### 5.1. Edge composition

The profile declares `upstream` for each artifact — that is the graph. For
`team-exp` within the bundle this gives six checks: requirements ← charter;
behaviour ← requirements; design ← requirements + behaviour; acceptance ←
requirements + behaviour; decomposition ← design + acceptance; tasks ←
decomposition. For `lite` (three nodes) — two. Edge count is not in code.

Three connections the profile doesn't know, and they are declared in the catalog
on par with derived ones, without special code branches:

- engineer brief ← customer brief (discovery plane);
- charter ← engineer brief + customer brief (discovery/bundle junction);
- tests and code ← task with its acceptance criteria (unit — task; §10).

### 5.2. Rule binding

For the combination "node type + foundation types" a compatible rule set must
exist. A combination without a set — configuration error with the named
combination, not a silent check skip.

### 5.3. Example set — "behaviour ← requirements"

```
R1  each Must/Should requirement gets a substantive implementation:
    scenario, justified commitment, or waiver with a named reason
R2  behaviour doesn't introduce unjustified obligations and doesn't contradict
    requirements; behaviour refinement itself is permissible
R3  scenario is observable from outside: doesn't describe internal structure
R4  scenario wording admits a single reading
```

The rule "no blocking findings" is not part of the semantic checklist: this is
a computed condition of the final verdict, not a model judgment. Item order
is part of `check_identity`.

### 5.4. Severity policy

Declared together with the catalog: which finding classes give `FAIL`, which
remain remarks at `PASS`. The tool applies it mechanically. Policy is stronger
than item status (devtools#728): an item `fail` whose all findings are advisory
doesn't fail the result. Not covered by this and giving `FAIL` are an item without
findings or without a reason, an item `insufficient` ("input insufficient"), and
an unknown status — the unknown isn't silenced by an advisory. The sign of input
shortage is a status in the response structure, not words in the reason.

## 6. Coordinator

### 6.1. Key and Attempts

A result is addressed by D9 key. "Node checked" independent of the key is not
a claim. A key may have multiple attempts; the active one is the last completed
(D10). `ERROR` allows retry on unchanged inputs; batch mode retry policy is
declared with the catalog.

### 6.2. Invalidation

No separate reset mechanism. Editing requirements changes the foundation hash
at behaviour, design and acceptance — their results stop being found by key and
are shown as `PENDING`. Transitivity is automatic: rewritten behaviour changes
its own hash, and design and acceptance have a mismatched foundation. The saved
`PASS` is not deleted: for its own inputs it remains valid.

### 6.3. Actuality versus Readiness

These are different quantities. After editing requirements the decomposition check
may remain actual (design and acceptance haven't changed), but the chain isn't
ready because there's `PENDING` upstream. The coordinator computes both and shows
both; batch run observes dependency order.

Changing the profile changes the **composition** of checks: the coordinator
rebuilds the list, and surviving nodes with the same foundations find their results
by previous keys. The checklist as a whole is different — it describes a different
graph.

### 6.4. Modes

- **Node-by-node** (main): after authoring a node its check is run;
  `FAIL` returns the node to the authoring path.
- **Batch**: rebuild composition by profile, find missing and
  `PENDING`, run only those. Doesn't require authoring and doesn't change documents.

### 6.5. State

During authoring, active results live in the trusted check process ledger (D12).
When delivering a bundle, results and the assembled checklist go inside the same
PR, in `workstreams/<ws-id>/evidence/` — this doesn't affect the gate surface
(gate works on the `spec/` catalog), and the precedent is set by S8 verdicts
(E0.6b). No separate evidence-PR is created.

**Named tradeoff.** On another machine there is no trusted ledger, so checks
are re-run. Evidence in the PR remains a portable report and doesn't become an
approve basis under any conditions.

## 7. Integration with Run and Human Gates

Decision 4 moves the human gate inside authoring: three gates — after
`10-requirements`, after `15-behaviour-spec`, after the pair `20-design` +
`25-acceptance`; `30-decomposition` closes together with the bundle. The edge
check runs **before** the corresponding gate, and the human gets the checklist
and findings for the decision.

Relationship of states to the act: `PASS` — material for the decision, not the
decision itself. `FAIL` doesn't reach the gate — the node is returned to the
author. Reopening an already-approved node remains an explicit operator act (`stale`
+ rewriting), after which dependent check results are verified for actuality per
§6.2–6.3.

## 8. Publication

**Trust.** Active results come from the trusted process ledger.
JSON lying in the PR branch the adapter doesn't read: it only writes there.
Three consequences follow: the PR author can't plant a `PASS` for themselves,
evidence doesn't enter its own check inputs, and recording a result doesn't change
its key.

**Applicability verification** (D13) goes against the chosen commit tree, even
if the working directory already differs. Mismatch — the checkbox is published as
`PENDING`, the saved result remains valid for its own inputs, the reason is
returned to the coordinator. The adapter doesn't re-run checks itself.

**Order:** evidence commit → fixing final SHA → input verification →
review publication → head re-verification. Own SHA is not written inside the
commit. If the head moved after submission, the review remains evidence about the
previous commit, code 4 is returned, and a positive result doesn't apply to the
new head. Subsequent merge is pinned to the verified SHA (`merge-pr.sh
--expect-head`, already called that way by the runner).

**Marker** — own, doesn't reuse the kit marker (the kit has its own
deduplication, budget and stop rule). Carries the run identifier, SHA and
identity of the final checklist. A delivered `CHANGES_REQUESTED` by a human
isn't extinguished by a synthetic approve and doesn't allow bypassing the active
blocking policy.

**Attestation replacement scope** (D16): checklist transfer is allowed only if
the changed PR paths lie entirely within the declared surface. An extraneous
path — transfer refusal and regular review, by the same technique the vendor-copy
attestation refuses a PR carrying something beyond kit members.

**Codes** (D15), from the runner dictionary (`governance/runner.py:2235` and below):

| Code | Condition | What the runner does |
|---|---|---|
| 0 | all mandatory checks are applicable to SHA and gave `PASS`/`N/A`, review delivered | continues; merge gate requires exactly `review_exit == 0` |
| 1 | there is `FAIL` or `PENDING` | stop `stopped_review` |
| 3 | instrumental class: `ERROR`, invalid model response, exceeded ceiling, publication failure | stop "instrument did not work" |
| 4 | head moved between verification and publication | reset `gate-candidate`/`push`/`ready`, replay S4 |

No unknown values are introduced: unrecognized code the runner treats as 4.

## 9. Acceptance

### 9.1. Deterministic mechanics tests

Checked by regular tests, without model involvement: hash computation and
verification; `check_identity` with permuted rule items; input ceiling (`ERROR`,
not truncation); ignoring evidence from the PR branch; return codes and their
priority with combinations of states; publication races (head moved before
submission; after submission); actual reviewer launch configuration — absence of
tools and automatic instruction loading.

Boundaries, each with expected state and exact code: absence of mandatory
input; file appearance after `N/A`; ledger inaccessibility to the authoring agent;
active attempt selection with a previous `PASS`; unready upstream with actual
downstream `PASS`; extraneous path in PR; publication failure.

The bait test (undeclared file beside the bundle) is in the set, but doesn't
count as an isolation proof: the model might not read the file even having the
ability. A reference to an undeclared file gives `ERROR` only when its content
is necessary for the check; a plain reference link doesn't block the review.

### 9.2. Judgment quality — on a labeled corpus

Detection of semantic mismatches is checked by a corpus containing both
defective and correct examples; misses and false blockings are measured.
One successful model response doesn't prove stability.

Thresholds `blocking_recall` and false blocking ratios are declared **before**
the run. The steward review-eval harness is reused as the instrument, but the
corpus suitability is confirmed separately: diff review cases don't necessarily
check document correspondence to foundations, and a separate labeling is needed
for edges.

### 9.3. Operational verification

The first live bundle is an additional check, not a readiness criterion.
Three numbers are taken, each with a declared interpretation:

1. **unique confirmed findings** caught node-by-node — problems found, not a proven
   count of prevented rounds;
2. **cost** of checks together with change volume, time and retries;
   the previous bundle is a reference, not a controlled experiment;
3. **post-publication findings**, analyzed by cause: reviewer miss, missing rule
   or foundation, new change, implementation defect outside the check subject.
   A nonzero number by itself doesn't prove graph incompleteness.

**Tool readiness criterion** — passed mechanics checks (§9.1) and reached
declared quality thresholds (§9.2).

## 10. Out of Scope and Dependencies

- **Integration with disputatio** (D18): requires on the neighbor's side either
  an adapter with a closed input, or a third lane between agent CLIs and
  deterministic `verifier`. Goes as a request by ADR-ECO-006 after v1 acceptance.
- **Implementation verification** (D19): depends on addressable acceptance criteria
  (decision 5 from 2026-09-20 — `25-acceptance.md` today is a document, not a set
  of addressable criteria). Document checks are set up earlier and don't wait for it.
- **Executable isolation** with a mounted staging: needed if input stops fitting
  in the request; a separate decision, not a silent extension.
- **Copies of the rules catalog in target repos**: not created in v1 (D3).
- **Brief approval circuit**: belongs to discovery (decision 8), here it's only
  read as an applicability condition — and `approved` is required only for the
  engineer upstream, and its absence doesn't turn to `N/A`.
