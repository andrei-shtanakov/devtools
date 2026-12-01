# Decomposition node in the behaviour pipeline (spec 3 of the "full team-exp" series)

Date: 2026-09-05. Status: draft, under owner review.
Series: spec 3; builds ON spec 1 (design node,
`docs/superpowers/specs/2026-09-05-design-node-conveyor-design.md`,
merged devtools#142). The spec can be reviewed/approved in parallel
with spec 1 implementation; IMPLEMENTATION — strictly after (see §7).

## 1. Motivation (production evidence)

Today decomposition is handled by `task_bridge` mechanics: one task per
BEH group per checked_by-target file. Measured cost of one workstream
(WS-spec-runner-341, 18 tasks):

- **4 tasks out of 18 degenerated into waivers** (TASK-007/011/012/013 —
  "behaviour already delivered by architectural tasks"): the slicing does not
  distinguish implementation task from verification task, each verification cost
  a paid red probe (~$1–2) and a run cycle.
- **Linear Depends on across independent halves** — review finding from
  tasks-PR spec-runner#343: failure of one Feature half would have killed
  the other; fixed by hand.
- **Generator bugs** collected in devtools#123 (Traces format, owner_role,
  dependency graph) — some already closed by hand in spec WS-341, but
  the generator was not touched.

The decomposition node moves the slicing into an artifact under a gate and approval:
the tech-lead role decides task composition, types (implement/verify), dependency
graph and parallelism — BEFORE generating the tasks spec; task_bridge
becomes a translator of the resolved decomposition, not a resolver.

## 2. Node shape (steward pin)

From `steward/profiles/team-exp.yaml` (same pin as spec 1):

```yaml
- {id: decomposition, template: decomposition.md, owner_role: tech-lead,
   upstream: [design, acceptance]}
- {id: tasks, owner_role: stream-owner, upstream: [decomposition],
   delegate: spec-runner, per: workstream}
compile:
  decomposition: {to: maestro, artifact: project.yaml}
```

Deviations of our trimmed profile (documented in a comment):

- `upstream: [design]` — acceptance is cut (will come in spec 4; then
  upstream will expand to the steward form).
- `compile: decomposition → maestro/project.yaml` — NOT implemented:
  our lane is Mode-2 (direct spec-runner runs without Maestro); the line
  remains in the steward form, we consciously omit decomposition compilation
  (see §8).

Bundle file — `30-decomposition.md` (number convention; 25-… goes to
acceptance).

## 3. Content contract of `30-decomposition.md`

Frontmatter: `spec_stage: decomposition`, `status: draft`,
`owner_role: tech-lead`, `traces_to: [design]`,
`upstream_hashes: {design: "<blob 20-design.md>"}`,
`dt_contract_version: 2` (DT-DIALECT version, not document version — see §3b.4).

Required sections (machine grammar — source for tasks generation):

1. **Tasks** — each:

   ```
   #### DT-NN: <name> · type: implement|verify · owner: <role>
   scenarios: [BEH-…]            # covered scenarios, ≥1
   depends_on: [DT-…]            # may be empty; EDGES ARE THE SOURCE OF TRUTH
   delivered_by: [DT-…]          # REQUIRED for type: verify, otherwise forbidden
   parallel_group: <name|solo>   # independent branch label
   delivers: [...]               # delivery results, REQUIRED at v2, see §3b
   tdd_waiver: <class> · sanction: <id>   # OPTIONAL, see §3a
   <prose: subject, boundaries>
   ```

2. **Graph invariants** (checked by gate, lessons from WS-341):
   - every BEH-* in the bundle is covered by exactly one task (surjection without
     duplicates);
   - **single owner of a test file**: the sets of checked_by-targets
     (files derived from scenarios via binding §4) of different DTs must not
     intersect — moving the `_merge_featureless_by_target_file` protection
     to the gate (otherwise the byte-lock of an early task stops a later one —
     TASK-014/015 WS-57 class);
   - `verify` task must name `delivered_by: [DT-…]` AND
     `delivered_by ⊆ transitive closure of depends_on` — verify cannot be
     executed before what it verifies;
   - semantics of verify — NOT "red is not needed according to the author's words"
     (delivery cannot be proven mechanically at authoring — truth is in the code).
     Mechanism — CROSS-REPO SEAM **spec-runner#367 "verify-first"**
     (@blocked_by:spec-runner#367 for this part): a spec-runner execution mode
     where the task starts with a live run of the checked_by group with durable
     evidence (commit SHA, selector, config hash, outcome
     `green | test-failure | instrument-error`); only `green` permits the
     green-only path, `test-failure` transitions to normal TDD,
     `instrument-error`/unknown — stop. The bridge generates verify tasks
     with the Mode/label of this mode; BEFORE spec-runner#367 delivery, verify-task
     generation is disabled fail-closed (verify in DT ⇒ bridge error with
     blocker text), implement path works fully;
   - the graph is acyclic. `parallel_group` — branch label, NOT an edge prohibition:
     explicit cross-group edges (verify following its delivered_by, summaries
     following group tails) are permitted and required where invariants demand it;
     only ARTIFICIAL linear chains from the bridge are forbidden — task-spec edges
     come exactly from depends_on;
   - summary tasks (regressions/docs) depend on the tails of all groups they
     summarize (via explicit depends_on edges).
3. **Order and parallelism** — which groups can run simultaneously (input for
   future parallel spec-runner runs; today — documentation for the operator).
4. **Out of scope** — what is consciously not sliced.

## 3b. Delivery results (`delivers`)

**Status: section delivered in full, including §3b.6.** Implemented by
`_AUTHOR_DSL["decomposition"]` (emits `dt_contract_version: 2` and
`delivers` grammar), `decomposition_guard` (version, shape, `sources`
resolution, `covered_by` link), S4 gate (finding `GC-DT-CONTRACT`) and
`task_bridge` (meta-line `**Delivers:**`, checklist items, post-conditions
after render and after §I11 state transfer).

§3b.6 delivered with field `restates` (contract below). The note is kept
cautiously intentionally: its previous version already claimed "section delivered
in full" when §3b.6 was not implemented by anyone — a reader who specifically
needed it would conclude the mechanism existed and would look for a defect in
their own bundle. A completeness claim here must name the composition.

The delivery order was fixed by the owner on 2026-09-21: guard and barrier →
transfer and reference resolution → new authoring. Each barrier was removed
TOGETHER WITH what makes it unnecessary, not before: bridge barrier — in
slice 2 together with the transfer; transitional default `RunState.allow_legacy_dt: True` —
in slice 3 together with the authoring that emits the version.

The absence of a version does NOT enable compatibility mode — neither in the
document nor in an old `run.json` without that field. The operator enables it,
explicitly: `start --allow-legacy-dt`. Old approved bundles are not automatically
rewritten and pass only through that declaration.

Owner decisions 2026-09-21 (devtools#282, draft and review —
`_cowork_output/proposals/decomposition-deliverables-contract/`). Occasion:
the first task of the generated spec hit the review gate and cost **$7.00 and
39 minutes** for one attempt — the agent followed the checklist literally, the reviewer
judged by the DT "Subject", and both were right. The task obligation and the subject
of its delivery diverged.

Extracting paths from the prose "Subject" is FORBIDDEN: the request author's
heuristic overcounted twice (13 of 14, then 11 of 14), and he called both
proxies false himself. Prose describes delivery to humans; making it a machine
input means changing the document's meaning retroactively.

### 3b.1. Shape

```yaml
delivers:
  - id: DEL-01
    kind: capability
    statement: "evidence purge rejects deletion when mandatory actor is absent."
    sources:
      - "acceptance#AC-07"
    covered_by: BEH-33        # optional; see §3b.3
```

Three fields carry three different roles, and none replaces another:

- `kind` — **classifies** the result (capability, module, document,
  config block; closed vocabulary — subject of implementation);
- `id` — **provides the link**: a stable key by which the task and checklist
  reference the result;
- `statement` — **sets the obligation**: describes the OBSERVABLE result, not
  the author's action and not merely the presence of a file.

Why `statement` is required, and kind and identifier are not enough: they allow
referencing the result, but do not say what confirms its presence. Without it
`kind: capability` + `id` would give the same non-binding line as today's prose,
only in a structural wrapper.

**Separation of concerns.** Completeness and verifiability of the formulation
are assessed by SEMANTIC review; the guard checks SHAPE and TRANSFER. A deterministic
structural guard does not prove completeness — and must not pretend it does:
"material result" is a judgment. At the same time, semantic verification can be
performed by an agent; "not proven by the guard" and "not verified at all" are
different things.

### 3b.2. Targeted source reference

`sources` — list of references of the form `acceptance#AC-07`, `design#<id>`,
resolved WITHIN the bundle.

- Line numbers and heading text are NOT identifiers: both change on edit, and
  a reference must survive editing.
- If a design item has no stable ID — it needs to be added. This is part of
  the work, not an obstacle to it. Clarification (devtools#734, 2026-11-12):
  the decomposition author writes exactly one file and does not edit other nodes,
  so adding an ID to the owner node is work for reopening that node
  (`--reopen <node>`), not for authoring decomposition. Without reopening, the
  author references the nearest DEFINED id of the owner node. The author's prompt
  lists valid targets (`node#id`, defined exactly once) from the same index used
  by the gate to resolve them (`ops.bundle_node_index`);
  the decomposition node is not in the list — the author writes that file — but
  a reference to an id defined in that same file remains valid.
- `traces_to` remains a DOCUMENT link; `sources` refines it for
  an individual result. A second, parallel tracing system is not introduced.

**Which nodes are addressable** (contract clarification, owner decision
2026-09-21). Every node of the declared bundle composition is addressable —
exactly what `bundle_dag.dag_for(...)` returns, and nothing else.
A separate list of addressable nodes does not exist: it would immediately diverge
from the composition. Two consequences, both intentional:

- **charter is addressable.** Classes `CON-*` (constraints), `M-*` (success metrics),
  `OUT-*` (non-goals) and `RK-*` (risks) exist ONLY there:
  further down the pipeline, requirements carries FR/NFR, design — Q, acceptance —
  AC, behaviour-spec — BEH. If charter were not addressable, a delivery result
  originating from a constraint or metric would have no valid address in the bundle,
  and the author would be left choosing between a rejected reference and silently
  losing provenance. This is exactly what happened in the production run
  `review-pr-unreachable-base-coverage-20260921` (S4, five
  `GC-DT-CONTRACT` findings).
- **Zero node discovery (`00-discovery/brief.md`) is NOT addressable.** It is
  not part of the DAG; the addressability of discovery is a separate contract
  boundary, and expanding it incidentally is not appropriate.

**A point's definition is a heading `#### <ID>`, and there is exactly one.**
Mentioning an id in prose is not a definition and does not create an address. Two
headings with the same id are two definitions: a reference to such an id is rejected
as AMBIGUOUS, not resolved to "whichever comes first". Choosing between two
definitions is a judgment the guard does not have, and silent resolution would send
the reviewer to compare with a source the author did not intend.

The guard verifies RESOLVABILITY of the reference — node, item, and uniqueness;
the justification of the reference is a matter for review.

### 3b.3. Transfer to tasks and checklist

During projection the task retains the reference to `DEL-NN`. If an existing
checklist item already covers the result, it receives this link — **no new
duplicate item is created**.

The link must be DECLARED, not guessed by the bridge from a path or similar text.
Path matching is the same proxy this whole section rejects; applied to duplicate
checking, it would be the same error from the other side.

It is declared by the `covered_by` field of the `delivers` record — the id of a
scenario of THAT SAME DT (owner decision 2026-09-21). As a separate field, not
a fourth form of `sources`: `sources` answers "where did the obligation come from",
`covered_by` answers "what closes it", and merging them into one list would
make two distinct roles indistinguishable. The guard rejects `covered_by` naming
a scenario outside this DT's `scenarios`: the annotation would have nothing to
land on, and the result would silently disappear — the same defect the section
was created to prevent, acquired through the protection mechanism itself.

The projection into a task consists of two carriers. `**Delivers:** DEL-01, DEL-02`
— machine index of composition; the checklist item — the obligation itself, because
the DT prose is not substituted into the executor's prompt at all (precedent §3a).
Having the id in the transfer meta-line does NOT prove: proof comes from the bridge
post-condition, which verifies the meta-line composition, uniqueness of each item,
and the presence of a full `statement` — and does so TWICE, after render and after
§I11 state transfer, because between them lies a second writer of the same text.

### 3b.4. DT-dialect versioning

The dialect is versioned, not the document: `dt_contract_version` in frontmatter.

| state | value |
|---|---|
| no version | old format; allowed ONLY via explicit compatibility mode and receives no result-transfer guarantees |
| `2` | `delivers` is required at every DT; `[]` is valid as the author's explicit claim "no declared results" |
| field not parseable or version unknown | **error**, not silent degradation |

Absence of the field does NOT imply legacy: the mode is determined by the declared
version. Otherwise "old bundle" would become a universal excuse, and the invariant
would never be checked where it is most needed.

New authoring immediately emits version 2 (slice 3 delivered); old approved bundles
are not automatically rewritten — they are accepted only via the explicit operator
compatibility mode, which loudly announces that such a bundle has no result-transfer
guarantees.

### 3b.5. Regressions required for implementation

- **DT-04 (negative control).** The module is required by both scenarios,
  the invariant is satisfied without a single added obligation. Must
  PASS: the declared result is transferred and does not produce a duplicate. At the
  same time, the absence of a duplicate is proven by an explicit link to an existing
  checklist item, not by file or scenario match.
- **Result loss (required failing example).** A DT where a declared result
  is lost during transfer — does not reach the checklist or loses the link to the
  original item. Must FAIL. Without it, transfer verification remains a
  self-confirming assertion.
- Positive examples from the parsed bundle: DT-01 and DT-12 (obligation was lost).
  Boundary case: DT-03 — partial coverage with deferred verification in DT-05.

### 3b.6. Repeated obligation between tasks

The projection must account for already completed work: `retention_days` 7–365 is
declared in the subject of DT-01, in the subject of DT-12, and TASK-001 run already
implemented it. An unmarked item would force the agent to either rewrite it or
report on work they did not do.

**Carrier — `restates: DEL-NN`** in the `delivers` record (owner decision 2026-09-21).
Declared as a link, not derived from similar formulations: text heuristics are the
same proxy this whole section rejects. IDs remain unique throughout the document.

Structural rules judged by the guard:

- the target exists and is declared by **another** DT;
- this DT lies in the transitive closure of `depends_on` — the same invariant
  as `delivered_by` and `verifies`. Without the edge "already done" is not
  guaranteed: tasks may run in parallel, and the annotation would become a lie
  exactly when relied upon;
- the reference points to the **original** obligation; `restates` chains
  are forbidden — a chain would name the intermediary instead of the task where
  work was done;
- `restates` means repeating **the same** obligation; an extension or new
  constraint is an independent result with its own id.

Whether two `statement`s are about the same thing is a question of meaning, judged
by review. A structural guard pretending to be its judge would only hide the question.

**Projection.** A repeat is placed in the checklist as a VERIFICATION, not an
assertion of completion: `- [ ] DEL-12 (capability): verify that <statement> —
repeats obligation DEL-01 from TASK-001`. The bridge may not write "DT-01 already
did this": the graph edge speaks to order, not to result. The option "do not transfer
at all" was rejected — it would violate the §3b invariant that an obligation must
reach the executor. With `covered_by` the same text goes to the selected scenario
item, without a separate checkbox: two state carriers for one result would diverge
silently during §I11 transfer.

### 3b.7. Ownership

The DT dialect of this pipeline belongs to **devtools**: spec here (this section),
producer instructions (`_AUTHOR_DSL["decomposition"]`, `governance/ops.py`),
parser (`decomposition_guard`) and bridge (`task_bridge`).
The disputatio branch is included only for `behaviour-spec`
(`governance/runner.py`), unrelated to this node.

This is a claim about the dialect of THIS pipeline, not about ownership of the
general SpecGraph model or steward profiles. A cross-repo request is not required:
it goes to a neighbor only for a specific change to THEIR contract or consumer.

## 3a. TDD-waiver projection: declaration in DT → task mode and checklist

**The entire section describes the state AFTER spec-runner#430** (merged, master
`fe638dd`). Prior formulations — about `standard` before this delivery — are removed
in full, not supplemented: a section answering one question two ways forces the owner
to sign what they read first.

**Problem.** Before #430 spec-runner had no pre-declarable, gate-respected waiver:
the only lever removing the mandatory baseline-RED from an implement task was
`Mode: standard`, and decomposition rejected it for a single reason —
"silent TDD bypass without a durable reason and sanction".

#430 replaced that lever: a targeted waiver is declared machine-readably,
parsed by spec-runner, and removes **only** baseline-RED. Projection is what
carries the declaration from the bundle to the task.

**Declaration — machine-readable, in a separate DT field:**

```
tdd_waiver: characterisation · sanction: batch-approve-2026-09-09
negative_control: tests/test_store.py::test_purge_refuses_without_actor
```

Shape and rationale:

- **separate field, not reuse of existing ones.** All five machine-readable DT fields
  are lists of GRAPH REFERENCES (task ids, scenario ids, paths); waiver — a category
  plus a sanction reference. Putting it in any of them would mean putting a non-reference
  into a field the guard resolves as edges;
- **one line, not two keys.** "Class without sanction" should not be a reachable
  state — but two keys make it reachable: exactly half can be forgotten, and the
  forgotten half looks like the absent field. Here the line either parses fully
  or is a shape finding;
- **class — CLOSED vocabulary.** Today it has one member —
  `characterisation` ("characterisation coverage of delivered behaviour").
  An unknown class is rejected; a new class requires editing this spec, just as
  a new node status requires editing §I12. This is exactly what replaces the heuristic;
- **deriving a waiver from prose is FORBIDDEN.** Not from the word "waiver", nor
  any other text signal: DT prose does not reach the executor at all (see
  precedent below), and a signal derived by heuristic is not a sanction —
  it is a guess at one;
- **one declaration per DT.** A repeated key is a shape finding, like a duplicate DT-id;
- **`sanction:` — CLOSED grammar, not free text.** Otherwise the "sanction" field is
  decoration: `sanction: because I can` would pass alongside a real decision.
  Exactly two forms are permitted:

  | Form | Meaning |
  |---|---|
  | `batch-approve-<YYYY-MM-DD>` | dated owner decision; date must be CALENDAR-valid (`2026-13-45` is rejected, not accepted as a string of the right shape) |
  | `<repo>#<number>` | reference to a PR or issue in a repository (e.g. `spec-runner#425`) |

  Anything else — shape finding naming the DT and the permitted forms.

- **`negative_control:` — required pair to `tdd_waiver`** (devtools#336,
  spec-runner#428). Value — ONE test selector (`file::test`, one token without
  spaces), which must go red under a patch breaking the tested property. Both
  sides of the pair requirement are findings: a waiver without control causes
  spec-runner ≥ 3.0.0 to refuse before the first paid call, terminally,
  and the bridge prints the consumer line ONLY from this declaration;
  a control without a waiver has no subject (mirror of the consumer `validate`
  refusal). The selector must lie in a file this DT owns through `checked_by`
  of its scenarios (verified by `graph_findings`):
  the control proves that the NEW test from the task goes red, and a test in a
  foreign file says nothing about this task's work. **The patch path is NOT
  declared in the DT** — DT does not know the task number; the bridge derives it
  (below).

**SHAPE is verified, not existence.** The guard does not go to verify that the PR
exists and that the decision of that date was made, and this is a deliberate refusal,
not an oversight: `decomposition_guard` — pure functions over strings, called by
both the gate and the bridge, and network inside it would make gate failure dependent
on forge availability — meaning a failed outcome would begin closing the door, which
§I12 does not permit here. The shape cuts typos and arbitrariness
(`sanction: because I can`); that the named decision was actually made is the owner's
responsibility — the sanction signature is targeted and human-verifiable. A future
date is also not rejected: "today" inside a pure function would make the guard result
depend on the moment of execution.

**Conditions of the `characterisation` class** (all required, verifiable parts —
by gate, the rest — by owner sanction):

1. the behaviour is already delivered by the task's dependencies;
2. the task adds missing characterisation/acceptance coverage;
3. an honest baseline RED is impossible;
4. the new test has a negative control proving it goes red when the property is
   violated;
5. the baseline-sha is captured factually at task start.

The list is **pinned by a test** (`test_waiver_conditions_match_the_contract`):
it reads these items from here and compares them with `WAIVER_CONDITIONS` — the
same constant from which the bridge prints the checklist item. The pin was not
created for formality: two versions of the same conditions already diverged in
wording ("must have" vs "has"), and they diverged silently — nobody executes prose.
The second place where conditions live is therefore not a "duplicate for the reader"
but a second computer of the same fact; the pin makes divergence red.

**What the bridge does — FOUR lines** (three after spec-runner#430, the fourth
after spec-runner#428 / devtools#336). A DT with a declared waiver is rendered:

- with the line `**Mode:** standard` — the same line-by-line contract
  `MODE = r"\*\*Mode:\*\* (.+)"` used to render `verify_first`;
- with a **machine-readable marker** `**TDD-waiver:** <class> · sanction: <id>` —
  a separate line alongside, in the form parsed by
  `spec_runner.task.TDD_WAIVER` (`\*\*TDD-waiver:\*\* (.+)`, separator
  ` · `, values without spaces). It is this, not `Mode`, that makes the task
  specifically waived on the other side: the spec-runner predicate is "mode
  `standard` AND marker parsed", so ordinary `standard` remains untouched
  by construction;
- with a **negative control marker** `**Negative-control:** <path> ::
  <selector>` in the consumer grammar (`spec_runner.task.NEGATIVE_CONTROL`;
  separator ` :: ` WITH SPACES on both sides — `::` within a pytest selector
  carries no spaces and is not affected by the split). The path is canonical
  and derived by the bridge from the task number:
  `spec/negative-controls/<ws-id>/TASK-NNN.patch`. The workstream subdirectory
  is not decoration: TASK-ID is unique only within one tasks spec, and the
  target repo may have several (spec-runner has five), and a flat path of two
  workstreams would overwrite each other. The patch is created and committed
  TOGETHER with the work by the executor; spec-runner reads it from the
  candidate commit;
- with a checklist item carrying **the class and ALL class conditions** verbatim,
  plus the patch path and selector in prose: spec-runner's executor prompt is built
  from the checklist, it does not read the meta-line — without the item the
  executor would not know where to put the patch and what must go red under it.
  The item is still one: the control is condition 4 of the class, named concretely,
  not a sixth condition;
- `Source:` of the task points to the DT — that is, to the declaration itself,
  so the sanction is durable and addressable.

**Why the marker does not replace the checklist item.** The marker is addressed to
the MACHINE and removes exactly the baseline-RED requirement; the item is addressed
to the HUMAN who reviews the task, and carries the class conditions — including the
negative control, for which no executable gate exists anywhere (spec-runner#428).
Remove the item — and the sole carrier of that condition disappears; remove the
marker — and the task goes into project mode with an unpassed RED. These are two
different addressees and two different losses, so there are two lines, not one.

**What #430 RETAINS** (reference to implementation, not a retelling of its inventory —
full list of places in spec-runner#430 body): the waiver removes **only**
the mandatory baseline-RED. Still in force: active claims check at all three
points (before paid call, before merge, before review),
the frozen files block **in the executor and reviewer prompt**, and the durable
record of sanction application (`waivers_applied`). Negative control remains for
the task reviewer — no executable gate for it exists (spec-runner#428).

**Why conditions go as a checklist item, not as prose.** Precedent — BEH-33 from
DT-12: it is placed as a separate item precisely because DT prose is not substituted
into the executor's prompt. A condition left as prose does not exist for the executor;
a condition placed as an item, they must check. A waiver without conditions in the
checklist would be the same silent bypass, only with a field in the bundle.

**What the gate guarantees** (`decomposition_guard`, fail-closed in both directions).
Formulation is intentionally narrow — exactly what the code checks, and no more:
a contract that promises a check that does not exist removes it from the reader, and
the owner stops manually verifying what the machine does not. Precedent of honest
formulation — the two-level guarantee of `verifies` in
`task_bridge.py` (fatal invariant and separately non-fatal shape recommendation,
named with different strictness).

- the declaration is machine-parseable, exactly one per DT; key present, shape not
  parsed — finding, not silence;
- class — from closed vocabulary; `sanction` — from closed grammar
  (see above);
- waiver on `type: verify` — refusal: verify has its own mode (`verify_first`);
- `depends_on` of a DT with waiver is **non-empty**;
- `negative_control` is declared exactly when `tdd_waiver` is declared, exactly
  one, parsed (one token without spaces), and its file is among the
  executable `checked_by` targets of this DT's scenarios (verified by `graph_findings`).

**What the gate does NOT check — and this is recorded, not omitted:**

- **`DONE`-ness of dependencies.** Task statuses live in the delivered tasks spec;
  the gate receives a bundle, and status is not observable from it at all. The gate
  checks the strongest STRUCTURAL fact in its input — that dependencies are declared
  (a DT with no dependencies has nothing to deliver with, so the declaration
  contradicts its own class). That dependencies are actually executed is the
  responsibility of the **targeted owner sanction**. Verification of actual `DONE`
  is deliberately not established by the contract: it is only possible at the bridge
  during republication (the prior delivery is visible there) and never covers the
  first delivery — meaning it would create a rule that works in half the cases
  and appears to work always;
- **authenticity of the sanction.** Shape is verified, not existence
  (rationale — above, in the grammar section);
- **`Mode: standard` in the delivered tasks spec.** The guarantee "standard only
  appears on DTs with waivers" is maintained **by render construction**: the bridge
  is the sole writer of `**Mode:**` and writes it from the DT declaration.
  Verification of what is written does not exist, and its absence here is not a gap
  but a consequence: the tasks spec is a derivative, not a source; if it got a second
  writer, the rule would need to be held by a check.

**Boundary — what is removed for a specifically waived task.** Established from
spec-runner code AFTER #430 (reading, not editing):

- **only** the mandatory baseline-RED is removed (gate `tdd.red`
  responds `SKIPPED` — this is the subject of the waiver);
- **`tdd.claims` is NOT removed.** Before #430 ordinary `standard` skipped it
  at all three points — that was the main cost — but a specifically waived task
  is judged by the claims gate before the paid call, before merge, and before
  review. ~~"Removes exactly TWO gates, including `tdd.claims`"~~ —
  pre-#430 formulation, removed;
- **the frozen files block arrives** at both executor and reviewer prompt:
  ordinary `standard` did not receive it at all, and this is exactly what caused
  the first version of the guarantee to be retracted;
- **sanction application is written durable** (`waivers_applied`): what was removed,
  what remained in force, that lifecycle records will not exist;
- **retains** everything that does not depend on mode: `review` gate with
  `review_policy: required`, `post_done.run_tests`, `run_lint` with
  `lint_blocking`, `auto_commit`, `run_review`;
- **negative control is executed by gate spec-runner ≥ 3.0.0** (#428, PR
  #565): control declared with line `**Negative-control:**`, without it the
  waived task is refused before the paid call; before the paid review, the harness
  applies the patch from the candidate commit and requires that the declared test
  is green on the clean candidate and red under the mutant; verdict is written
  durable (`negative_controls`). ~~"no gate at all — condition 4 is held only
  by the checklist item"~~ — pre-#428 formulation, removed. What remains for
  the human on task review: correspondence of the mutant to the declared property —
  the machine showed distinction, but not that exactly what is tested is broken.

The sanction is targeted: it was given to the listed DTs and does not extend to
other tasks in the graph.

## 4. Changes (devtools, by seams — same ones spec 1 opened)

| File | Change |
|---|---|
| `profiles/team-exp.yaml` | +decomposition node (shape §2, upstream `[design]`); `tasks.upstream: [decomposition]` — INTERCEPT from design (spec 1 set `[design]` as temporary) |
| `governance/runner.py` | `_AUTHOR_STEPS` += `("author-decomposition", "decomposition", "30-decomposition.md")` — EXPLICITLY after `author-design` and before `commit`; S4 guards: decomposition → design edge (GC-UNPINNED/GC-STALE via data-driven list), required-node absence guard, DSL-empty (`#### DT-\d`), local graph guard — FULL list of §3 invariants: BEH surjection (complete AND single coverage), single-owner checked_by targets, acyclicity, `delivered_by` required at verify and forbidden at implement, `delivered_by ⊆ transitive closure of depends_on`, validity of parallel_group labels and summary tasks (edges to group tails) |
| `governance/ops.py` | `_AUTHOR_FILENAMES["decomposition"]`, `_AUTHOR_DSL["decomposition"]` — §3 contract with DT grammar |
| `governance/console_model.py` | `PIPELINE_KEYS` += `author-decomposition` after `author-design`, before `commit`; spec 1 comparison test compares ORDER (sequence of author-keys), not set — insertion in wrong place goes red |
| `governance/design_guard.py` → extension or neighboring `governance/decomposition_guard.py` | DT grammar parser + graph invariant checks (pure functions; reused by gate and bridge) |
| `governance/task_bridge.py` | `_BUNDLE_DAG` += `("30-decomposition.md", ("design",))`; task generation — FROM DT grammar (1 DT = 1 task): heading; checklist from scenarios, where bridge JOINS BEH → checked_by from 15-behaviour-spec.md by id and saves target+kind pairs (last checklist item — "group check: <target> (kind: <kind>) green on BEH-…", acceptance decision PR #100); Depends on from depends_on (edges are source of truth, artificial linear chain not added); verify ⇒ Mode/label of verify-first mode (spec-runner#367; until its delivery — fail-closed refusal on verify-DT). `render_tasks`/`deliver` IMMEDIATELY write `traces_to: [decomposition]` and pin 30-decomposition.md — do not wait for conform_approved. Heuristic `_merge_featureless_by_target_file` on DT paths is disabled — its invariant MOVED to gate (single-owner, §3), legacy paths untouched. `conform_approved` IS GENERALIZED BY THIS spec: anchor — terminal node of the active chain (spec 1 did NOT make this conclusion — there the anchor is hardcoded to design; false attribution removed) |
| transitional mode | bundle with `20-design.md` but without `30-decomposition.md` ⇒ same fail-closed RuntimeError with procedure. Flag IS GENERALIZED to parameterized `--legacy-bundle=3|4` and THREADED through all paths: `deliver`, `stamp_bundle_approved`, `conform_approved`, `deliver_conform` and CLI (both modes). Check — EXACT actual composition: declared prefix must match existing bundle file set exactly (declared 3 — exactly 00/10/15 exist; declared 4 — exactly +20; otherwise ⇒ refusal). "Longest existing" is forbidden — would color an under-authored bundle green. Spec 1 defined only the 3-node variant — attribution corrected |

Gates/approval: spec 1 mechanics reused (data-driven edges,
local guards in `_step_gate`); new — only the graph guard.

Rollout of target profiles — same decision as Task 8 of spec 1 plan:
preflight (`_target_profile_declares(target_dir, profile,
"decomposition")`) fail-closed in `start`/`resume`/`deliver`; 4-node
neighbor profiles are updated to 5-node by separate PRs (authority-root,
human merge) BEFORE the first run with decomposition.

## 5. Tests

- Profile: decomposition node, `tasks.upstream: [decomposition]`.
- DT grammar: parse, BEH coverage (uncovered ⇒ finding; double
  coverage ⇒ finding), cycle in depends_on ⇒ finding, verify without
  `delivered_by` ⇒ finding, `delivered_by ⊄ transitive closure of
  depends_on` ⇒ finding, intersection of checked_by targets of two DTs
  (single-owner) ⇒ finding.
- S4: decomposition → design edge — UNPINNED/STALE separately;
  missing node — test hits LOCAL guard `_step_gate` (as §5 of spec 1),
  not uncharacterized CLI code.
- Bridge: 1 DT = 1 task; checklist preserves target+kind pairs from
  behaviour-spec (join by BEH-id); tasks spec IS BORN with
  `traces_to: [decomposition]` and pin 30-decomposition.md (test on
  `render_tasks`, not on conform); Depends on is translated exactly from
  depends_on — no artificial linear chain, explicit cross-group edges
  are translated; verify-DT before spec-runner#367 delivery ⇒ fail-closed
  bridge refusal with blocker text; after — verify task carries
  Mode/label verify-first.
- PIPELINE_KEYS ↔ _AUTHOR_STEPS comparison green after editing both.
- Transitional mode: 4-node bundle without decomposition ⇒ RuntimeError with
  procedure; `--legacy-bundle=4` stamps by 4-node composition;
  `--legacy-bundle=3` on 4-node bundle ⇒ refusal (exact composition match,
  not prefix); same checks on conform paths
  (`conform_approved`/`deliver_conform`); flag without value ⇒ parser refusal.
- Step order: comparison test compares SEQUENCE of author-keys (design
  before decomposition, both before commit).
- Decomposition preflight: profile target without node ⇒ stopped_preflight/
  RuntimeError (reuse of spec 1 Task 8 mechanics).
- `conform_approved`: decomposition anchor (rollback regression).

## 6. Artifact map — delta to §6 of spec 1

| Stage | Owner | Artifact | Status |
|---|---|---|---|
| decomposition | tech-lead | `30-decomposition.md` (DT tasks, types, graph, groups) | this spec |
| tasks | stream-owner | generated FROM DT grammar (not from BEH grouping) | bridge change by this spec |
| steward-compile → project.yaml → Maestro | — | not implemented (Mode-2), steward shape retained | out of scope |

## 7. Dependencies and parallelism (spec 1 matrix, clarification)

- **Spec 3 ← spec 1 (implementation):** hard dependency — touching the same
  `_AUTHOR_STEPS`/`PIPELINE_KEYS`/`_BUNDLE_DAG`/data-driven edges that spec 1 CREATES.
  Review/approval of spec 3 — in parallel.
- **Spec 3 ⊥ spec 2 (interview/proposal, disputatio):** full independence.
- **Spec 3 ↔ spec 4 (acceptance):** intersection — decomposition upstream
  (`[design]` → `[design, acceptance]`) and the same edge table; implementation
  order 3↔4 is irrelevant, but the second of them makes a one-line upstream
  change to the first.

## 7a. Cross-repo seam (blocker for verify part)

`@blocked_by:spec-runner#367` — verify-first mode (live group run before
agent call, durable evidence SHA/selector/config-hash, outcomes
green|test-failure|instrument-error). Until delivery: spec 3 implementation
is fully functional for implement-DTs; verify-DTs are rejected by bridge fail-closed.
A checkbox wait is created in devtools TODO.md at the start of implementation.

## 8. Out of scope

Steward-compile (project.yaml → Maestro); parallel EXECUTION of groups
by spec-runner (today groups are order documentation; execution is sequential);
acceptance node; steward changes; migration of old bundles.
