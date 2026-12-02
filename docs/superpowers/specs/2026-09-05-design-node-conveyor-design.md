# Design node in the behaviour conveyor (spec 1 of the "full team-exp" series)

Date: 2026-09-05. Status: draft, pending owner review.
Series: spec 1 of the conveyor completion plan up to full team-exp
(owner diagram 2026-09-05: interview → proposal → behaviour →
design → decomposition → implementation). Spec 2 (interview/proposal for
disputatio) — separate and later; the interview circuit already exists and is
not being built here.

## 1. Motivation (battle-tested evidence from WS-spec-runner-341)

The conveyor profile is deliberately trimmed to charter → requirements →
behaviour-spec → tasks; architectural questions are "deferred to design",
which does not exist. The cost, measured against one workstream:

- **Q-03/Q-04/Q-06** were deferred "to design" and closed manually: the operator
  added a "Resolutions of open questions" section to the tasks-spec preamble
  after a review finding in tasks-PR (spec-runner#343) — an artifact of a
  stage that does not exist was handcrafted in someone else's artifact.
- **TASK-014**: three consecutive rounds of unfit red; the solution was a "red
  design frame" in the checklist (owner decision, spec-runner PR #360) — a
  de-facto design decision taken ad-hoc mid-execution, at the cost of ~4 paid
  probes.
- **TASK-018**: 7 rounds of terminal review spec-runner#366 — design of
  pre-authoring adoption (gate applicability, ownership, preconditions for
  cleanliness) was effectively happening inside acceptance, at the cost of a
  paid review round per iteration.

The design node moves this work to where it is cheaper: into the bundle, before
execution, under the same gate circuit.

## 2. Node form (steward pin, nothing invented here)

Source of form — `steward/profiles/team-exp.yaml` (conveyor pin
steward@4a1c7c44; at implementation update pin and verify form):

```yaml
- {id: design, template: design.md, owner_role: architects,
   upstream: [requirements, behaviour-spec]}
```

Node name — `design` (rename design → architecture — open ADR question
in steward, not resolved here). Bundle file — `20-design.md` (bundle numeric
convention: 00/10/15/20).

Deviation from the full profile, documented in the profile comment:
`tasks.upstream` becomes `[design]` (in the full profile — `[decomposition]`;
decomposition will appear in spec 3 and will then intercept upstream). This is
the same class of deviation as the current `tasks.upstream: [behaviour-spec]`.

## 3. Changes (devtools, by seam)

| File | Change |
|---|---|
| `profiles/team-exp.yaml` | +design node (form §2); `tasks.upstream: [design]`; update deviation comment (acceptance/decomposition still deliberately trimmed) |
| `governance/runner.py` | `_AUTHOR_STEPS` += `("author-design", "design", "20-design.md")` — after behaviour, before tasks-delegate; resume semantics unchanged. Plus NEW gate mechanism S4 (see caveat below): prospective check of BOTH edges design → requirements and design → behaviour-spec; `GC-UNPINNED` and `GC-STALE` for EACH of the two pins; local content guard of the design node (grammar §4: Q coverage, states, named reasons) |
| `governance/ops.py` | (a) `_AUTHOR_FILENAMES["design"] = "20-design.md"`; `_AUTHOR_DSL["design"]` — content contract (§4) with canonical frontmatter (`spec_stage: design`, `owner_role: architects`, `traces_to: [requirements, behaviour-spec]`, both `upstream_hashes`). (b) `_AUTHOR_DSL["requirements"]` IS EXTENDED with machine-readable grammar of open questions — otherwise the guard of §4 coverage has no producer of the input set and it is vacuously green. Form — the one live bundles already use (WS-spec-runner-341): `- **Q-NN · owner_role: <role> · blocking: true\|false.** <text>`; design input set = all Q-* with `owner_role: architects` from 10-requirements.md, parsed by this grammar |
| `governance/bundle_state.py` | no changes expected: required nodes are read from the profile, `required_absent` goes into `candidate_state`. HONEST CAVEAT: the only production reader of `candidate_state` is the console view-model (`console_model.py`); S4 of the runner after migrating to CLI reads only rc `gate_check_candidate` + local guards. Therefore the absence of 20-design.md MUST be caught by a LOCAL GUARD in `_step_gate` (the same layer as GC-UNPINNED/GC-STALE), not assumed to be "automatic" — or characterise and prove that steward CLI itself marks the missing required node red, in which case no guard is needed |
| `governance/task_bridge.py` | the linear `_BUNDLE_CHAIN` becomes an upstream DAG: `charter: []`, `requirements: [charter]`, `behaviour-spec: [requirements]`, `design: [requirements, behaviour-spec]`. Stamp order must be topological: upstream files are changed FIRST, THEN both design pins are recalculated and written — otherwise the design → requirements pin stales immediately after stamping requirements. tasks-spec gets `traces_to: [design]` + `upstream_hashes.design`; the "Resolutions of open questions" section **is generated from 20-design.md**, not written by hand (closes bonus devtools#123). SEPARATELY: `conform_approved` today forcibly reverts the tasks-spec to `traces_to: [behaviour-spec]` — after approve it MUST PRESERVE `traces_to: [design]` and the current 20-design.md pin |
| `governance/console_model.py` | `PIPELINE_KEYS` += `author-design` — this is the SECOND, hardcoded copy of step order, not derivable from `runner._AUTHOR_STEPS`; without this fix the console will show `commit` as the current step when stopped on design authoring and won't show the op at all (FR-04 console violation). Plus consistency test of the two lists (§5) — so future specs in the series don't hit the same seam |
| `templates/` | not touched (stage template lives in the DSL prompt, as in the three existing nodes) |

Approval — no new mechanism (merge bundle-PR, stamp
`approved_by = mergedBy`). Gates — WITH NEW mechanism, and this needs to be
stated honestly: `gate-check --candidate` skips draft pins, and local
guards today are hardcoded exactly for the two existing edges
(requirements → charter, behaviour-spec → requirements). For design
added: prospective check of both its edges, `GC-UNPINNED`/
`GC-STALE` per pin and local content guard
(grammar §4). S8 gate-authoritative validates against steward pin as before.

## 4. Content contract `20-design.md` (authoring-prompt DSL)

Mandatory sections:

1. **Resolutions of open questions** — machine grammar, not just
   prose (local guard S4 parses it and checks COVERAGE — one
   resolution does not prove coverage of three input questions):

   ```
   #### Q-NN · owner_role: architects · resolution: resolved|deferred
   <rationale within the product-scope bounds of requirements>
   deferred ⇒ mandatory line `reason: <named-reason>`
   ```

   Input set is produced by the requirements grammar (§3, change to
   `_AUTHOR_DSL["requirements"]`): guard parses 10-requirements.md with the same
   form `Q-NN · owner_role: … · blocking: …` and takes questions with
   `owner_role: architects`. Guard cross-checks the Q-* set in 20-design.md
   against this input set:
   each input question must be present exactly once in state `resolved` or
   `deferred`+reason. If there are no architectural Qs — design must carry an
   explicit line `No open architectural questions (input set empty)`, and the
   guard accepts empty coverage only with that line.
2. **Mechanics** — insertion points (module/function), invocation forms,
   commit/evidence forms; what requirements deliberately do not fix
   ("subject of the design stage").
3. **Red design frames** — for tasks whose subject is a measurement/artifact/
   boundary (class TASK-014): what red must check live and what it must not
   assert (file existence etc.). Lesson from spec-runner#360, generalized.
4. **Map of affected modules** — files/subsystems that the implementation will
   touch; input for future decomposition.
5. **Out of scope** — what design deliberately leaves to the implementer.

Prohibitions (explicit in DSL): do not reopen product decisions from requirements;
do not describe code line-by-line (that is the implementer's job under TDD); do not
create new Q-* without owner_role.

### Transitional mode (bundles and runs created before the design node)

The repo already has merged 3-node bundles (WS-SMOKE-001). Rules:

- `stamp_bundle_approved`/`deliver` when `20-design.md` is absent —
  an informative fail-closed `RuntimeError` (like the existing one for a missing
  behaviour-spec), naming the procedure: author design in a separate PR to the
  bundle and retry, or explicit opt-in `--legacy-bundle` — stamp against the
  inherited 3-node chain (traces_to in tasks remains behaviour-spec). No silent
  node skipping.
- resume of a run started before the node, stopping at S4 due to missing design —
  standard stop, fixed by the same re-authoring; migration of old bundles is
  not mandatory.

## 5. Tests

- Characterisation S4: bundle without 20-design.md ⇒ run stops —
  via steward CLI characterisation (does it mark the required node red itself) or
  via new local guard `_step_gate`; test must hit S4 of the runner,
  NOT `candidate_state` of the console (required_absent there is a read-model).
- `bundle_state`: design in required, status model draft→approved.
- `task_bridge`: 4-node pin chain (repin after stamp), traces_to of
  tasks-spec = [design], generation of resolutions section from 20-design.md
  (fixture bundle with Q resolutions).
- Smoke S2: author-design creates exactly 20-design.md with canonical
  frontmatter (following existing author-smokes).
- Design node gates: absence of EACH of the two pins separately ⇒
  `GC-UNPINNED`; staleness of each pin separately ⇒ `GC-STALE`.
- Stamp: after changing both upstream files the recorded design pins are
  current (both recalculated, topological order).
- Local content guard: incomplete coverage of input Qs ⇒ failure;
  empty input Q set without explicit declaration line ⇒ failure, with it ⇒
  pass.
- `conform_approved`: tasks-spec after approve preserves
  `traces_to: [design]` and current 20-design.md pin (regression against
  today's forced revert to behaviour-spec).
- Q grammar in requirements: `_AUTHOR_DSL["requirements"]` requires
  machine form; input set parser reads the live form
  WS-spec-runner-341 (fixture with Q architects/product — only architects go
  into the set).
- Consistency of `console_model.PIPELINE_KEYS` ↔ `runner._AUTHOR_STEPS`
  (shared test, catching future nodes in the series too).
- Transitional mode: stamp on bundle without 20-design.md ⇒ informative
  RuntimeError with procedure (not traceback); `--legacy-bundle` ⇒ stamp
  against 3-node chain.

## 6. Artifact map by stage (end-to-end, fixed by owner requirement)

| Stage | Role owner | Artifact(s) | Lives in | Status today |
|---|---|---|---|---|
| interview | owner + agent | dialog/answers | disputatio circuit | exists (outside this series) |
| proposal | product | proposal document | disputatio doc-pipeline → PR | spec 2 (later) |
| charter | product | `00-charter.md` | `workstreams/<ws>/spec/` | exists |
| requirements | product | `10-requirements.md` (+Q product resolutions) | same | exists |
| behaviour-spec | product (reviewer qa) | `15-behaviour-spec.md` (BEH-*, checked_by, matrices) | same | exists |
| **design** | **architects** | **`20-design.md` (Q-* resolutions, mechanics, red frames, module map)** | **same** | **this spec** |
| acceptance | qa | `25-acceptance.md` | same | spec 4 (later) |
| decomposition | tech-lead | `30-decomposition.md`; input for steward-compile | same | spec 3 (later) |
| tasks | stream-owner | `spec/<ws>-tasks.md` (managed, draft→approved) | root `spec/` of target repo | exists |
| gate-check | steward (pin) | `.steward/gate_verdicts.jsonl` (gate-verdicts/v1, hash-chain) → `s8-gate-verdicts.jsonl` in run_dir | devtools `out/governance-runs/` | exists |
| implementation | spec-runner | task branches, integration-PR, tdd-evidence (checkpoints/claims/waivers), measurements | target repo | exists |
| panel | dispatcher | read-only display of verdicts | dispatcher | not connected (separate item) |

## 7. Independence and parallelism of the series specs

| Pair | File overlap | Verdict |
|---|---|---|
| (1) design ↔ (2) interview/proposal | none: (1) — devtools governance/profiles; (2) — disputatio + conveyor input BEFORE charter | fully parallel |
| (1) design ↔ (3) decomposition | `profiles/team-exp.yaml` (tasks.upstream), `runner._AUTHOR_STEPS`, `task_bridge` chain | sequential: (3) builds on (1); spec (3) can be written in parallel, implementation — after (1) |
| (1) design ↔ (4) acceptance | same seams, but acceptance node is orthogonal to design (upstream both from behaviour-spec) | specs parallel; implementation (4) can run parallel to (1) with profile-change discipline (different lines, one file — merge order matters) |
| (2) ↔ (3)/(4) | none | parallel |

## 8. Out of scope

Acceptance and decomposition nodes; steward-compile → project.yaml →
Maestro; dispatcher verdict panel; rename design → architecture
(ADR steward); changes to steward itself.
