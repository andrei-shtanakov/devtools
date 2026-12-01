# Acceptance node in the behaviour conveyor (spec 4 of the "full team-exp" series)

Date: 2026-09-07. Status: draft, pending owner review.
Series: spec 4; builds on specs 1 (design, merged devtools#142,
implementation #145) and 3 (decomposition, merged #144, implementation #147).
Completes the main circuit of the team-exp profile: after this spec the conveyor
carries all nodes of the steward pin, except the deliberately unimplemented compile.

## 1. Motivation

Today acceptance lives in two places and neither is an artifact under a gate:

- acceptance criteria are spread across requirements (`*Acceptance criterion*:` —
  prose inside FR, not machine-extractable) and the charter (AC numbering exists
  only there, and even there only as a list);
- the decision "what counts as delivered" is made by the task implementer at the
  moment of a green test — the QA role is not represented in the conveyor at all,
  the distinction between "test passed" and "acceptance criterion met" is not
  formalized.

Battle evidence from WS-367: AC-11 of the charter diverged from NFR-01 of
requirements on the baseline ($10.26 vs $5.80) and was caught only by the
terminal reviewer on round 3 of the tasks-spec — there is no gate cross-checking
acceptance assertions between nodes. The acceptance node makes acceptance a
separate QA artifact with machine grammar and a coverage gate.

## 2. Node form (steward pin)

From `steward/profiles/team-exp.yaml` (same pin as specs 1/3):

```yaml
- {id: acceptance,    template: acceptance.md,    owner_role: qa,
   upstream: [requirements, behaviour-spec]}
- {id: decomposition, template: decomposition.md, owner_role: tech-lead,
   upstream: [design, acceptance]}
```

No deviations from steward form for the node itself — acceptance upstreams
are taken in full (both edges, like design). The only change to a neighbor:
`decomposition.upstream` is extended `[design]` →
`[design, acceptance]` — this is the one-line change that §7 of spec 3
pre-assigned to "the second of specs 3/4".

Bundle file — `25-acceptance.md` (numeric convention: between 20-design and
30-decomposition; file ORDER does not dictate authoring order — acceptance
does not depend on design, see §4 on topology).

## 3. Content contract `25-acceptance.md`

Frontmatter: `spec_stage: acceptance`, `status: draft`,
`owner_role: qa`, `traces_to: [requirements, behaviour-spec]`,
`upstream_hashes: {requirements: "<blob 10-requirements.md>",
behaviour-spec: "<blob 15-behaviour-spec.md>"}`.

Mandatory sections (machine grammar — source for the gate and the reference
section of the tasks-spec):

1. **Acceptance criteria** — each:

   ```
   #### AC-NN: <title> · verification: test|manual|metric
   traces: [FR-…|NFR-…]          # covered requirements (both ID classes
                                 # from requirements), ≥1
   scenarios: [BEH-…]            # reference scenarios; REQUIRED when
                                 # verification: test, otherwise optional
   <prose: observable indicator of fulfillment, boundaries>
   ```

   - `verification: test` — criterion is proven by green scenarios from
     `scenarios` (which already carry checked_by bindings in behaviour-spec);
   - `verification: manual` — criterion is verified by a human according to the
     named observable indicator (prose must name WHAT to observe);
   - `verification: metric` — criterion compares a measured value against a
     declared baseline; prose must name the number source
     (artifact/constant), not embed the number in the criterion.

2. **Coverage invariants** (checked by gate):
   - every `Must` requirement in requirements of BOTH classes (FR and NFR)
     is covered by at least one AC (`Should` and below — at qa's discretion,
     non-coverage is not a finding); NFR is a first-class object of acceptance:
     the motivation of the node (§1) is exactly the NFR-01 divergence, and
     `verification: metric` gets a legal upstream (major of round 2);
   - each AC traces only to existing FR/NFR; `scenarios` — only to existing BEH;
     IDs in references and headings carry a suffix of at most one lowercase letter
     (`[a-z]?` — class BEH-18a, PR #148):
     reference grammar `FR-\d+[a-z]?`/`NFR-\d+[a-z]?`/`BEH-\d+[a-z]?`;
   - input set authenticity (major of round 2, canon design_guard):
     near-miss on the requirements side — heading `#### FR-NN`/
     `#### NFR-NN` without a recognized `**Priority**: …` line — finding
     ("input set unreliable"); EMPTY set of Must requirements — finding,
     if 25-acceptance.md has no explicit declaration line
     `No Must requirements in input set` (silent "nothing to check" is
     indistinguishable from a grammar miss);
   - AC-ids are unique; near-miss heading — finding (lessons from PR #145/#148:
     block boundaries — next section of level 1–3; id suffix — at most
     one lowercase letter, `[a-z]?`);
   - `verification: test` without a non-empty `scenarios` — finding (a test
     criterion must name its scenarios).
3. **Acceptance threshold** — which ACs must be fulfilled before declaring the
   workstream delivered (default: all with `verification: test`;
   manual/metric — by enumeration). Prose section, not machine-judged —
   the consumer is a human at the final acceptance.
4. **Out of scope** — what is deliberately not an acceptance criterion.

The charter AC numbering does NOT migrate automatically: the acceptance node
is authored fresh from requirements/behaviour (charter is not in upstream —
outdated charter numbers are not pulled into acceptance, the class of divergence
AC-11/NFR-01 from §1 is closed by making this node the sole source of acceptance).

## 4. Changes (devtools, by seams of specs 1/3 — all data-driven)

Topology: acceptance does NOT depend on design (upstream — requirements and
behaviour-spec, like design), so in the authoring/stamp order it can come before
or after design; fixed AFTER design (file order = authoring order, fewer
surprises to the operator), and edges tell the truth about independence.

| File | Change |
|---|---|
| `profiles/team-exp.yaml` | +acceptance node (form §2, FULL upstreams `[requirements, behaviour-spec]`); `decomposition.upstream: [design, acceptance]`; deviation comment narrows to "compile not implemented" |
| `governance/runner.py` | `_AUTHOR_STEPS` += `("author-acceptance", "acceptance", "25-acceptance.md")` BETWEEN author-design and author-decomposition; preflight cycle `("design", "decomposition")` += `"acceptance"` (IN BOTH runner._step_authoring AND THE SECOND tuple in task_bridge.deliver — minor of round 2: deliver-preflight keeps its own list of active DAG nodes); `_GATE_EDGES` += THREE required edges: `("25-acceptance.md", "requirements", …, True)`, `("25-acceptance.md", "behaviour-spec", …, True)` AND `("30-decomposition.md", "acceptance", "25-acceptance.md", True)` — test-derivation from `_BUNDLE_DAG` builds expectation for ALL (file, upstream) pairs, including the new upstream of decomposition (major of review round 1); GC-COMPLETENESS cycle node_paths += `("acceptance", "25-acceptance.md")`; DSL-EMPTY tuple += (pattern `^####\s+AC-\d+` OR declaration string `No Must requirements in input set` — like design with its empty Q-set declaration; form for message `#### AC-NN: <title> · verification: …`); new local guard `GC-AC-COVERAGE` — invariants §3 via `acceptance_guard.coverage_findings(requirements_text, behaviour_text, acceptance_text)` |
| `governance/ops.py` | `_AUTHOR_FILENAMES["acceptance"]`, `_AUTHOR_DSL["acceptance"]` — contract §3 with AC grammar (canon from design/decomposition records; prompt language style — English); `_AUTHOR_DSL["decomposition"]` IS UPDATED for the second upstream: `traces_to: [design, acceptance]`, `upstream_hashes: {design: "<hash20>", acceptance: "<hash25>"}` (canon of the two-pin design) — otherwise authored 30-decomposition.md would stop at S4 on GC-UNPINNED for the new required edge after all paid calls (minor of round 1) |
| `governance/console_model.py` | `PIPELINE_KEYS` += `author-acceptance` between author-design and the commit chain of decomposition; the two-way order test already catches insertions |
| `governance/acceptance_guard.py` (new) | clean module (canon design_guard/decomposition_guard): `parse_ac_criteria(text) -> tuple[list[AcCriterion], list[str]]` (frozen dataclass: ac_id, title, verification, traces, scenarios) + `coverage_findings(req_text, beh_text, acc_text) -> list[str]`; Must-parser — by grammar `#### FR-NN:`/`#### NFR-NN:` + `**Priority**: Must` requirements, near-miss heading without recognized Priority — finding, empty Must set — finding without explicit declaration; near-miss/duplicates/block boundaries from day one (lessons from PR #145/#148) |
| `governance/task_bridge.py` | `_BUNDLE_DAG`: += `("25-acceptance.md", ("requirements", "behaviour-spec"))` BEFORE decomposition; decomposition node — `("30-decomposition.md", ("design", "acceptance"))` (second pin; two-pin stamp mechanism already exists for design). `--legacy-bundle` extends to `3|4|5` (3 = before design; 4 = +design; 5 = +decomposition WITHOUT acceptance — current era, all existing 5-node bundles; full DAG = 6 nodes) — same exact-composition check; NOTE: legacy=5 — composition `00/10/15/20/30` (without 25), NOT a DAG prefix by file order — `_dag_for` for 5 must return the current 5-node DAG (decomposition with upstream `("design",)`), not a slice of the new one. BOTH DT-specific branches of `deliver` (validation of `graph_findings` + choice of `render_tasks_dt` vs `render_tasks`) are translated from literal `legacy_bundle is None` to the criterion "decomposition node is in the active DAG" (canon already in file — that's how design_text branches): legacy=5 carries a resolved decomposition and MUST go the DT-path with graph validation — otherwise silent regression: invalid graph is delivered silently, and tasks is rendered with BEH-grouping with _merge_featureless instead of 1 DT = 1 task and without Mode: verify_first (major of review round 1); reference section of tasks-spec: after "Resolutions of open questions" renders "Acceptance criteria (acceptance level)" from 25-acceptance.md (id, verification, titles; full text lives in the bundle) — on legacy paths the section is absent |
| transitional mode | bundle without 25-acceptance.md ⇒ same fail-closed RuntimeError with procedure (re-author or `--legacy-bundle=5`); dictionary `3|4` hardcoded in SIX operator texts — update all (minors of rounds 2–3): RuntimeError text `_check_bundle_composition`, `ValueError` in `_dag_for`, help `--legacy-bundle` CLI, `make help` line in Makefile, PR body `deliver_conform`, README table |

Rollout of target profiles — decision from Task 8 of spec 1: fail-closed preflight;
neighbor profiles are updated to 6-node ones in separate PRs (authority-root,
human merge) before the first run with acceptance.

Impact on decomposition gate: GC-DT-GRAPH is unchanged (DT grammar of scenarios
is the BEH axis); the DT↔AC link is not introduced by this spec (see §8).

## 5. Tests

- Profile: acceptance node, both upstreams; `decomposition.upstream ==
  [design, acceptance]`; real-steward topo_order from 7 nodes.
- AC grammar: parse all three verification types; near-miss/duplicate/block
  boundaries; test without scenarios ⇒ form finding.
- Coverage: uncovered Must-FR ⇒ finding; uncovered Must-NFR ⇒
  finding; AC with `traces: [NFR-…]` is legal; covered Should not required;
  reference to non-existent FR/NFR/BEH ⇒ finding; near-miss FR/NFR without
  recognized Priority ⇒ finding; empty Must set without
  declaration line ⇒ finding, with declaration ⇒ clean.
- S4: edges acceptance→requirements and →behaviour-spec — UNPINNED/STALE/
  undeclared separately (local guard, canon of spec 1); missing
  node ⇒ GC-COMPLETENESS(acceptance); DSL-EMPTY; GC-AC-COVERAGE
  integration.
- Bridge: decomposition with two pins (design + acceptance) is stamped
  topologically; tasks-spec carries reference AC section; `--legacy-bundle=5`
  accepts exactly composition `00/10/15/20/30` and does NOT accept 6-node;
  `--legacy-bundle=5` goes DT-path: invalid DT graph ⇒ RuntimeError
  from graph_findings, valid ⇒ render_tasks_dt (DT provenance in tasks,
  Mode: verify_first for verify-DT) — not legacy render;
  `=4`/`=3` do not regress (without 30 — previous render_tasks); full DAG
  without 25-acceptance.md ⇒ RuntimeError with procedure.
- S4: edge decomposition→acceptance — UNPINNED/STALE/undeclared on par
  with edges acceptance→requirements/behaviour-spec.
- Consistency of PIPELINE_KEYS ↔ _AUTHOR_STEPS and `_GATE_EDGES` ↔ `_BUNDLE_DAG`
  are green after editing all sides (derived required: `_node_id in
  {"design", "decomposition", "acceptance"}` — acceptance edges are required).
- Preflight acceptance: target profile without node ⇒ stopped_preflight before
  first paid call; deliver-preflight — nodes of active DAG.
- End-to-end smoke: 6-node run start→completed→deliver, tasks-spec
  with AC section; negative half-round — uncovered Must-FR ⇒ stopped_gate
  with GC-AC-COVERAGE.

## 6. Artifact map — delta to §6 of specs 1/3

| Stage | Owner | Artifact | Status |
|---|---|---|---|
| acceptance | qa | `25-acceptance.md` (AC criteria, verification, threshold) | this spec |
| decomposition | tech-lead | receives second upstream pin (acceptance) | change by this spec |
| tasks | stream-owner | + reference section "Acceptance criteria" | bridge change by this spec |

## 7. Dependencies and parallelism

- **Spec 4 ← specs 1+3 (implementation):** hard — same data-driven
  lists (`_AUTHOR_STEPS`/`_GATE_EDGES`/`_BUNDLE_DAG`/preflight cycles),
  which they created; all reduces to adding lines to existing structures
  + new guard module.
- **Spec 4 ⊥ spec 2 (interview/proposal, disputatio):** full; spec 2 is
  authored/reviewed in parallel, integration into the operator button —
  after the main circuit is finalized (owner decision 2026-09-07).
- **After spec 4:** full smoke of chain charter→requirements→behaviour→
  design→acceptance→decomposition→tasks, then `make spec-loop` + launch
  via button as a thin operator wrapper (owner order).

## 8. Out of scope

Steward-compile; migration of charter AC lists from old bundles; DT↔AC link
in the decomposition grammar (possible future edge "DT delivers AC-NN" —
separate decision after the first live run); final machine acceptance of
the workstream against the §3.3 threshold (today threshold is a document
for humans); steward changes; spec 2.
