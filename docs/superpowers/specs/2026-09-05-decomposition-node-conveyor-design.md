# The decomposition node in the behaviour pipeline (spec 3 of the "full team-exp" series)

Date: 2026-09-05. Status: draft, under the owner's review.
Series: spec 3; it is built ON spec 1 (the design node,
`docs/superpowers/specs/2026-09-05-design-node-conveyor-design.md`,
merged as devtools#142). The spec can be reviewed/approved in parallel with
the implementation of spec 1; the IMPLEMENTATION comes strictly after (see §7).

## 1. Motivation (evidence from live runs)

Today the decomposition is done by the mechanics of `task_bridge`: one task per
BEH group by the file of the checked_by target. The measured price of one
workstream (WS-spec-runner-341, 18 tasks):

- **4 tasks out of 18 degenerated into waivers** (TASK-007/011/012/013 —
  "the behaviour is already delivered by the architectural tasks"): the cut
  does not distinguish an implementation task from a verification task, and
  every check cost a paid red probe (~$1–2) and a run cycle.
- **A linear Depends on through independent halves** — a finding of the review
  of the tasks PR spec-runner#343: a failure of one Feature half would have
  buried the other; it was fixed by hand.
- **The generator's bugs** are collected in devtools#123 (the Traces format,
  owner_role, the dependency graph) — some are already closed by hand in the
  WS-341 spec, but the generator was not touched.

The decomposition node moves the cut into an artifact under a gate and an
approval: the tech-lead role decides the set of tasks, the types
(implement/verify), the dependency graph and the parallelism — BEFORE the
tasks spec is generated; task_bridge becomes a translator of a decided
decomposition, not a decider.

## 2. The form of the node (steward pin)

From `steward/profiles/team-exp.yaml` (the same pin as spec 1):

```yaml
- {id: decomposition, template: decomposition.md, owner_role: tech-lead,
   upstream: [design, acceptance]}
- {id: tasks, owner_role: stream-owner, upstream: [decomposition],
   delegate: spec-runner, per: workstream}
compile:
  decomposition: {to: maestro, artifact: project.yaml}
```

The deviations of our reduced profile (documented in a comment):

- `upstream: [design]` — acceptance is cut off (it will come with spec 4; then
  the upstream will widen to the steward form).
- `compile: decomposition → maestro/project.yaml` — is NOT implemented:
  our lane is Mode-2 (direct spec-runner runs without Maestro); the line
  stays in the steward form, and with us the compilation of decomposition is
  absent deliberately (see §8).

The bundle file is `30-decomposition.md` (the numbering convention; 25-… goes
to acceptance).

## 3. The content contract of `30-decomposition.md`

Frontmatter: `spec_stage: decomposition`, `status: draft`,
`owner_role: tech-lead`, `traces_to: [design]`,
`upstream_hashes: {design: "<blob 20-design.md>"}`,
`dt_contract_version: 2` (the version of the DT DIALECT, not of the document —
see §3b.4).

Mandatory sections (a machine grammar — the source for generating tasks):

1. **Задачи** (Tasks) — each one:

   ```
   #### DT-NN: <title> · type: implement|verify · owner: <role>
   scenarios: [BEH-…]            # the scenarios covered, ≥1
   depends_on: [DT-…]            # may be empty; THE EDGES ARE THE SOURCE OF TRUTH
   delivered_by: [DT-…]          # REQUIRED for type: verify, otherwise forbidden
   parallel_group: <name|solo>   # the label of an independent branch of the graph
   delivers: [...]               # the deliverables, REQUIRED under v2, see §3b
   tdd_waiver: <class> · sanction: <id>   # OPTIONAL, see §3a
   <prose: subject, boundaries>
   ```

2. **Инварианты графа** (Graph invariants; checked by the gate, the lessons
   of WS-341):
   - every BEH-* of the bundle is covered by exactly one task (a surjection
     without duplicates);
   - **a single owner of a test file**: the sets of checked_by targets
     (the files derived from scenarios through the binding of §4) of different
     DTs do not intersect — the protection of
     `_merge_featureless_by_target_file` is moved into the gate (otherwise the
     byte-lock of an early task stops a late one — the class of
     TASK-014/015 of WS-57);
   - a `verify` task is obliged to name `delivered_by: [DT-…]` AND
     `delivered_by ⊆ the transitive closure of depends_on` — a verify cannot
     be executed earlier than what it verifies;
   - the semantics of verify is NOT "red is not needed on the author's word"
     (delivery cannot be proven by a machine at authoring time — the truth is
     in the code). The mechanism is the CROSS-REPO SEAM
     **spec-runner#367 "verify-first"**
     (@blocked_by:spec-runner#367 for this part): an execution mode of
     spec-runner in which a task begins with a live run of the checked_by
     group with durable evidence (commit SHA, selector, config hash, the
     outcome `green | test-failure | instrument-error`); only `green` permits
     the green-only path, `test-failure` switches to ordinary TDD,
     `instrument-error`/unknown is a stop. The bridge generates verify tasks
     with the Mode/label of this mode; BEFORE spec-runner#367 is delivered,
     the generation of verify tasks is disabled fail-closed (a verify in DT ⇒
     a refusal of the bridge with a text about the blocker), the implement
     path works in full;
   - the graph is acyclic. `parallel_group` is a label of a branch, NOT a ban
     on edges: explicit cross-group edges (a verify after its delivered_by,
     summary tasks after the sinks of the groups) are permitted and mandatory
     where the invariants require them; only an ARTIFICIAL linear chain from
     the bridge is forbidden — the edges of the tasks spec come exactly from
     depends_on;
   - summary tasks (regressions/docs) depend on the sinks of all the groups
     they bring together (by explicit depends_on edges).
3. **Порядок и параллельность** (Order and parallelism) — which groups may be
   executed at the same time (the input for a future parallel spec-runner run;
   today it is documentation for the operator).
4. **Вне объёма** (Out of scope) — what is deliberately not cut into tasks.

## 3b. Deliverables (`delivers`)

**State: the section is delivered in full, including §3b.6.** It is executed
by `_AUTHOR_DSL["decomposition"]` (emits `dt_contract_version: 2` and the
`delivers` grammar), `decomposition_guard` (the version, the form, the
resolution of `sources`, the `covered_by` link), the S4 gate (the finding
`GC-DT-CONTRACT`) and `task_bridge` (the meta line `**Delivers:**`, the
checklist items, the postconditions after the render and after the §I11
carry-over).

§3b.6 is delivered by the `restates` field (the contract is below). The note
is kept cautious on purpose: its previous revision already once claimed "the
contract is delivered in full" when nobody executed §3b.6 — a reader who
needed exactly that would have decided that the mechanism exists and would
have looked for a defect in their own bundle. A statement of readiness here is
obliged to name what it consists of.

The order of delivery was fixed by the owner on 2026-09-21: the guard and the
barrier → the carry-over and the resolution of references → the new authoring.
Each barrier was removed TOGETHER with what makes it unnecessary, not earlier:
the bridge's barrier — by slice 2 together with the carry-over; the
transitional default `RunState.allow_legacy_dt: True` — by slice 3 together
with the authoring that emits the version.

The absence of a version does NOT switch on the compatibility mode — neither
in the document nor in an old `run.json` without this field. The operator
switches it on, explicitly: `start --allow-legacy-dt`. Old approved bundles are
not rewritten automatically and pass only through this declaration.

Owner decisions of 2026-09-21 (devtools#282, the draft and the review are in
`_cowork_output/proposals/decomposition-deliverables-contract/`). The occasion:
the first task of a generated spec ran into the review gate and cost **$7.00
and 39 minutes** for a single attempt — the agent carried out the checklist to
the letter, the reviewer judged by the "Subject" of the DT, and both were
right. What diverged was the task's obligation and the subject of its
delivery.

Extracting paths from the prose of the "Subject" is FORBIDDEN: with the author
of the request such a heuristic over-counted twice (13 out of 14, then 11 out
of 14), and they themselves called both proxies false. The prose describes the
delivery to a human; making it a machine input means changing the meaning of
the document after the fact.

### 3b.1. The form

```yaml
delivers:
  - id: DEL-01
    kind: capability
    statement: "evidence purge rejects a deletion when the mandatory actor is absent."
    sources:
      - "acceptance#AC-07"
    covered_by: BEH-33        # optional; see §3b.3
```

The three fields carry three different roles, and none of them replaces
another:

- `kind` — **classifies** the result (a capability, a module, a document,
  a configuration block; a closed vocabulary — a matter of implementation);
- `id` — **provides the link**: a stable key by which the task and the
  checklist refer to the result;
- `statement` — **sets the obligation**: it describes an OBSERVABLE result,
  not an action of the author and not the mere existence of a file.

Why `statement` is mandatory and the kind and the identifier are not enough:
they let one refer to the result, but do not say what confirms its presence.
Without it `kind: capability` + `id` will give the same non-binding line as
today's prose, only in a structural wrapper.

**Separation of responsibility.** The completeness and the verifiability of
the wording are assessed by the SEMANTIC review; the guard checks the FORM and
the CARRY-OVER. A deterministic structural guard does not prove completeness —
and must not pretend that it does: "an essential result" is a judgement. At the
same time an agent may perform the semantic check; "is not proven by the guard"
and "is not checked at all" are different things.

### 3b.2. An addressed reference to the source

`sources` is a list of references of the form `acceptance#AC-07`,
`design#<id>`, resolved INSIDE the bundle.

- Line numbers and heading text are NOT considered identifiers: both change
  under editing, and a reference is obliged to survive editing.
- If a design item has no stable ID — it must be added. This is part of the
  work, not an obstacle to it. A refinement (devtools#734, 2026-11-12): the
  author of decomposition writes exactly one file and does not edit other
  nodes, therefore adding an ID to the owning node is the work of reopening
  that node (`--reopen <node>`), not of authoring decomposition. Without a
  reopening the author refers to the closest DEFINED id of the owning node.
  The author's prompt lists the admissible targets (`node#id`, defined exactly
  once) from the same index by which the gate resolves them
  (`ops.bundle_node_index`); the decomposition node is not in the list — its
  file is the one the author writes — but a reference to an id defined in this
  file remains admissible.
- `traces_to` remains a link between DOCUMENTS; `sources` refines it for a
  single result. A second, parallel tracing system is not introduced.

**Which nodes are addressable** (a refinement of the contract, owner decision
of 2026-09-21). EVERY node of the declared composition of the bundle is
addressable — the very composition that `bundle_dag.dag_for(...)` returns —
and exactly it. A separate list of addressable nodes does not exist: it would
immediately diverge from the composition. Two consequences follow, and both
are intended:

- **charter is addressable.** The classes `CON-*` (constraints), `M-*`
  (success metrics), `OUT-*` (non-goals) and `RK-*` (risks) exist ONLY in it:
  further down the pipeline requirements carries FR/NFR, design — Q,
  acceptance — AC, behaviour-spec — BEH. Were charter not addressable, a
  deliverable that originates from a constraint or a metric would have no
  legitimate address in the bundle at all, and the author would be left to
  choose between a rejected reference and a silent loss of provenance. This is
  exactly what happened on the live run
  `review-pr-unreachable-base-coverage-20260921` (S4, five `GC-DT-CONTRACT`
  findings).
- **The zero node discovery (`00-discovery/brief.md`) is NOT addressable.** It
  is not part of the DAG composition; the addressability of discovery is a
  separate boundary of the contract, and it should not be widened along the
  way.

**The definition of an item is a `#### <ID>` heading, and there is exactly
one.** A mention of an id in prose is not a definition and creates no address.
Two headings with one id are two definitions: a reference to such an id is
rejected as AMBIGUOUS, not resolved by "the first one found". A choice between
two definitions is a judgement that the guard does not have, and a silent
resolution would send the reviewer to check against a source that the author
did not mean.

The guard checks the RESOLVABILITY of a reference — the node, the item and the
unambiguity; whether the reference is justified is a matter for the review.

### 3b.3. The carry-over into tasks and the checklist

On projection the task keeps the reference to `DEL-NN`. If an existing
checklist item already closes the result, it receives this link — **a new
duplicating item is not created**.

The link is obliged to be DECLARED, not guessed by the bridge from a path or a
similar text. A matching path is the same proxy that this whole section
renounces; applied to the duplicate check, it would be the same mistake from
the other side.

It is declared by the `covered_by` field of a `delivers` entry — the id of a
scenario of THE SAME DT (owner decision of 2026-09-21). By a separate field,
not by a fourth form of `sources`: `sources` answers "where the obligation
came from", `covered_by` — "what closes it", and merging them into one list
would make two different roles indistinguishable. The guard rejects a
`covered_by` that names a scenario outside the `scenarios` of this DT: the
annotation would have nothing to sit on, and the result would vanish silently
— the same defect against which the section was introduced, acquired through
the very mechanism of protection against it.

The projection into a task consists of two carriers. `**Delivers:** DEL-01, DEL-02`
is the machine index of the composition; the checklist item is the obligation
itself, because the prose of the DT is not substituted into the executor's
prompt at all (the precedent of §3a). The presence of an id in the meta line
does NOT prove the carry-over: what proves it is the bridge's postcondition,
which checks the composition of the meta line, the uniqueness of every item
and the presence of the full `statement` — and does this TWICE, after the
render and after the §I11 state carry-over, because between them lies a second
writer of the same text.

### 3b.4. Versioning of the DT dialect

What is versioned is the dialect, not the document: `dt_contract_version` in
the frontmatter.

| state | meaning |
|---|---|
| no version | the old format; admitted ONLY through the explicit compatibility mode and receives no guarantee of the carry-over of results |
| `2` | `delivers` is mandatory for every DT; `[]` is admissible as the author's explicit statement "there are no declared results" |
| the field does not parse or the version is unknown | **an error**, not a silent degradation |

The absence of the field does NOT prove legacy: the mode is determined by the
declared version. Otherwise "an old bundle" would become a universal excuse,
and the invariant would never be checked where it is needed most.

The new authoring emits version 2 right away (slice 3 is delivered); old
approved bundles are not rewritten automatically — they are accepted only by
the explicit operator compatibility mode, and it loudly announces that such a
bundle has no guarantee of the carry-over of results.

### 3b.5. Regressions mandatory for the implementation

- **DT-04 (negative control).** The module is necessary to both scenarios,
  the invariant is satisfied without a single added obligation. It is obliged
  to PASS: the declared result is carried over and does not produce a
  duplicate. At that, the absence of a duplicate is proven by an explicit link
  to the existing checklist item, not by a matching file or scenario.
- **Loss of a result (the mandatory failing example).** A DT whose declared
  result is lost in the carry-over — does not reach the checklist or loses the
  link to the original item. It is obliged to FAIL. Without it the check of the
  carry-over remains a statement about itself.
- Positive ones from the analysed bundle: DT-01 and DT-12 (the obligation was
  being lost). A boundary one: DT-03 — partial coverage with a deferred check
  in DT-05.

### 3b.6. A repeated obligation between tasks

The projection is obliged to take into account what has already been done:
`retention_days` 7–365 is declared both in the subject of DT-01 and in the
subject of DT-12, and the run of TASK-001 has already implemented it. An
unmarked item will make the agent either rewrite it or report on work that it
did not do.

**The carrier is `restates: DEL-NN`** in a `delivers` entry (owner decision of
2026-09-21). It is declared by a link, not derived from similar wordings: a
heuristic over the text is the same proxy that the whole section renounces.
The ids at that remain unique across the whole document.

The structural rules that the guard judges:

- the target exists and is declared by **another** DT;
- that DT lies in the transitive closure of `depends_on` — the same invariant
  as for `delivered_by` and `verifies`. Without the edge "already done" is not
  guaranteed: the tasks may run in parallel, and the mark will become a lie
  exactly when it is relied upon;
- the reference leads to the **original** obligation; chains of `restates`
  are forbidden — a chain would name a middleman instead of the task where the
  work was done;
- `restates` means a repeat of **the same** obligation; an extension or a new
  constraint is an independent result with its own id.

Whether two `statement`s really are about the same thing is a question of
meaning, and the review judges it. A structural guard pretending to be its
judge would only hide the question.

**The projection.** A repeat is brought into the checklist as a CHECK, not as
a statement of completion:
`- [ ] DEL-12 (capability): verify that <statement> — a restatement of obligation DEL-01 from TASK-001`.
The bridge has no right to write "DT-01 has already done this": an edge of the graph speaks about the order, not about
the result. The option "do not bring it in at all" was rejected — it would
violate the §3b invariant that an obligation is obliged to reach the executor.
With `covered_by` the same text goes into the chosen scenario item, without a
separate checkbox: two carriers of state for one result would diverge silently
in the §I11 carry-over.

### 3b.7. Ownership

The DT dialect of this pipeline belongs to **devtools**: here are the spec
(this section), the instruction to the producer
(`_AUTHOR_DSL["decomposition"]`, `governance/ops.py`), the parser
(`decomposition_guard`) and the bridge (`task_bridge`). The disputatio branch
is switched on only for `behaviour-spec` (`governance/runner.py`) and has
nothing to do with this node.

This is a statement about the dialect of THIS pipeline, not about the
ownership of the common SpecGraph model or of the steward profiles. A
cross-repo request is not required: it goes to a neighbour only on a concrete
change of ITS contract or consumer.

## 3a. The projection of a TDD waiver: a declaration in DT → the mode and the checklist of the task

**The whole section describes the state AFTER spec-runner#430** (merged, master
`fe638dd`). The former wordings — about `standard` before this delivery — are
removed entirely, not supplemented: a section that answers one question in two
ways makes the owner sign what they read first.

**The task.** Before #430 spec-runner had no waiver that is declared in
advance and respected by the gates: the only lever that removed the mandatory
baseline RED from an implement task was `Mode: standard`, and the decomposition
rejected it for a single reason — "a silent bypass of TDD without a durable
reason and a sanction".

#430 replaced this lever: an addressed waiver is declared machine-readably,
is parsed by spec-runner and removes **only** the baseline RED. The projection
is what carries the declaration from the bundle to the task.

**The declaration is machine-readable, in a separate field of the DT:**

```
tdd_waiver: characterisation · sanction: batch-approve-2026-09-09
negative_control: tests/test_store.py::test_purge_refuses_without_actor
```

The form and its justifications:

- **a separate field, not a reuse of an existing one.** All five
  machine-readable fields of a DT are lists of GRAPH REFERENCES (task ids,
  scenario ids, paths); a waiver is a category plus a reference to a sanction.
  Putting it into any of them would mean putting a non-reference into a field
  that the guard resolves as edges;
- **one line, not two keys.** "A class without a sanction" must not be a
  reachable state — and two keys make it reachable: exactly one half can be
  forgotten, and the forgotten half looks like the absence of the field. Here
  the line either parses as a whole, or it is a form finding;
- **the class is a CLOSED vocabulary.** Today it has one member —
  `characterisation` ("characterisation coverage of delivered behaviour").
  An unknown class is rejected; a new class requires an edit of this spec, as
  a new node status requires an edit of §I12. This is exactly what replaces
  the heuristic;
- **deriving a waiver from prose is FORBIDDEN.** Neither by the word "waiver"
  nor by any other feature of the text: the prose of the DT does not reach the
  executor at all (see the precedent below), and a feature derived by a
  heuristic is not a sanction — it is a guess about one;
- **one declaration per DT.** A repeated key is a form finding, like a
  duplicate DT id;
- **`sanction:` is a CLOSED grammar, not free text.** Otherwise the "sanction"
  field is decoration: `sanction: because we can` would pass on a par with a
  real decision. Exactly two forms are admissible:

  | Form | Meaning |
  |---|---|
  | `batch-approve-<YYYY-MM-DD>` | a dated owner decision; the date is obliged to be a CALENDAR date (`2026-13-45` is rejected, not accepted as a string of the right shape) |
  | `<repo>#<number>` | a reference to a PR or an issue of a repository (e.g. `spec-runner#425`) |

  Anything else is a form finding with the name of the DT and the list of the
  admissible forms.

- **`negative_control:` is the mandatory pair to `tdd_waiver`** (devtools#336,
  spec-runner#428). The value is ONE test selector (`file::test`, one token
  without spaces) that is obliged to turn red under a patch that breaks the
  property under check. Both sides of the pairing are findings: a waiver
  without a control is refused by spec-runner ≥ 3.0.0 before the first paid
  call, terminally, and the bridge prints the consumer's line ONLY from this
  declaration; a control without a waiver has no subject (a mirror of the
  refusal of the consumer's `validate`). The selector is obliged to lie in a
  file that the DT owns through the `checked_by` of its scenarios (the
  `graph_findings` check): the control proves that the NEW test of the task
  turns red, and a test in someone else's file says nothing about the work of
  this task. **The path of the patch is not declared in the DT** — the DT does
  not know the task number; the bridge derives it (below).

**The FORM is checked, not the existence.** The guard does not go and check
that the PR exists and that a decision of that date was made, and this is a
deliberate refusal, not something left unfinished: `decomposition_guard` is
pure functions over strings, both the gate and the bridge call it, and a
network inside it would make the gate's refusal depend on the availability of
the forge — that is, a collapsed outcome would start closing the door, which
§I12 does not permit here either. The form cuts off a typo and arbitrariness
(`sanction: because we can`); for the fact that the named decision was really
made the owner themselves answers — the signature under the sanction is
addressed and can be checked by a human. A date in the future is not rejected
either: "today" inside a pure function would make the guard's result depend on
the moment of launch.

**The conditions of the class `characterisation`** (all mandatory; the
checkable parts — by the gate, the rest — by the owner's sanction):

1. the behaviour is already delivered by the task's dependencies
   (`поведение уже доставлено зависимостями задачи`);
2. the task adds missing characterisation/acceptance coverage
   (`задача добавляет отсутствующее characterisation/acceptance-покрытие`);
3. an honest baseline RED is impossible
   (`честный baseline RED невозможен`);
4. the new test has a negative control proving it turns red when the
   property is violated (`новый тест имеет negative control, доказывающий,
   что он краснеет при нарушении свойства`);
5. the actual baseline-sha is recorded at the start of the task
   (`baseline-sha зафиксирован фактический на старте задачи`).

The list is **pinned by a test** (`test_waiver_conditions_match_the_contract`):
it reads these items from here and checks them against `WAIVER_CONDITIONS_EN`
(the English wording) and `WAIVER_CONDITIONS` (the Russian wording, quoted
above in parentheses; the bridge prints it in a Russian run) — the very
constants from which the bridge prints the checklist item. The pin was not
introduced for the sake of order: two revisions of the same conditions have
already diverged in wording ("is obliged to have" versus "has"), and diverged
silently — nobody executes prose. The second place where the conditions live
is therefore not "a duplicate for the reader" but a second evaluator of one
fact; the pin makes a divergence red.

**What the bridge does — FOUR lines** (three after spec-runner#430, the fourth
after spec-runner#428 / devtools#336). A DT with a declared waiver is
rendered:

- by the line `**Mode:** standard` — by the same line-by-line contract
  `MODE = r"\*\*Mode:\*\* (.+)"` by which `verify_first` is rendered;
- **by a machine-readable marker** `**TDD-waiver:** <class> · sanction: <id>` —
  a separate line next to it, in the form parsed by
  `spec_runner.task.TDD_WAIVER` (`\*\*TDD-waiver:\*\* (.+)`, the separator
  ` · `, values without spaces). It is this marker, not `Mode`, that makes the
  task waived by address on that side: the predicate of spec-runner is "the
  mode is `standard` AND the marker is parsed", therefore an ordinary
  `standard` stays untouched by construction;
- **by a negative control marker**
  `**Negative-control:** <path> :: <selector>` in the consumer's grammar
  (`spec_runner.task.NEGATIVE_CONTROL`;
  the separator ` :: ` WITH SPACES on both sides — `::` inside a pytest
  selector carries no spaces and is not affected by the split). The path is
  canonical and is derived by the bridge from the task number:
  `spec/negative-controls/<ws-id>/TASK-NNN.patch`. The workstream subdirectory
  is not decoration: a TASK-ID is unique only inside one tasks spec, and a
  target repo has several of them (spec-runner has five), and a flat path of
  two workstreams would overwrite each other. The patch is created and
  committed TOGETHER with the work by the executor; spec-runner reads it from
  the candidate commit;
- by a checklist item carrying **the class and ALL the conditions of the
  class** verbatim, as well as the path of the patch and the selector in
  words: the executor's prompt in spec-runner is built from the checklist, it
  does not read the meta line — without the item the executor would not learn
  where to put the patch and what is obliged to turn red under it. The item is
  still one: the control is condition 4 of the class named concretely, not a
  sixth condition;
- the `Source:` of the task points to the DT — that is, to the declaration
  itself, therefore the sanction is durable and addressable.

**Why the marker does not replace the checklist item.** The marker is
addressed to the MACHINE and removes exactly the baseline RED requirement; the
item is addressed to the HUMAN who reviews the task, and carries the
conditions of the class — including the negative control, which has no
executable gate anywhere (spec-runner#428). Remove the item — and the only
carrier of this condition disappears; remove the marker — and the task goes
off into the project mode with a RED that was not passed. These are two
different addressees and two different losses, therefore there are two lines,
not one.

**What #430 RETAINS** (a reference to the implementation, not a retelling of
its inventory — the full list of places is in the body of spec-runner#430): a
waiver removes **only** the mandatory baseline RED. Remaining in force: the
check of active claims at all three points (before the paid call, before the
merge, before the review), the block of frozen files **in the prompt of the
executor and of the reviewer**, and a durable record of the application of the
sanction (`waivers_applied`). What is left to the mandatory review of the task
is the negative control — there is no executable gate for it
(spec-runner#428).

**Why the conditions go as a checklist item, not as prose.** The precedent is
BEH-33 from DT-12: it was brought out as a separate item exactly because the
prose of the DT is not substituted into the executor's prompt. A condition
left as prose does not exist for the executor; a condition that became an item
they are obliged to tick. A waiver without the conditions in the checklist
would be the same silent bypass, only with a field in the bundle.

**What the gate guarantees** (`decomposition_guard`, fail-closed in both
directions). The wording is narrow on purpose — exactly what the code checks,
and not a word more: a contract that promises a check that does not exist
takes it off the reader, and the owner stops checking by hand what the machine
does not check. The precedent of an honest wording is the two-level guarantee
of `verifies` in `task_bridge.py` (a fatal invariant and, separately, a
non-fatal form recommendation, named as different in strictness).

- the declaration is parsed by the machine, exactly one per DT; the key is
  there but the form is not parsed — a finding, not silence;
- the class is from the closed vocabulary; `sanction` is from the closed
  grammar (see above);
- a waiver on `type: verify` is a refusal: verify has its own mode
  (`verify_first`);
- the `depends_on` of a DT with a waiver is **non-empty**;
- `negative_control` is declared exactly when `tdd_waiver` is declared, exactly
  one, parsed (one token without spaces), and its file is among the
  executable `checked_by` targets of the scenarios of this DT.

**What the gate does NOT check — and this is written down, not passed over in
silence:**

- **whether the dependencies are `DONE`.** The statuses of the tasks live in
  the delivered tasks spec; the gate receives the bundle as input, and the
  status is not observable from it at all. The gate checks the strongest
  STRUCTURAL fact that its input has — that the dependencies are declared (a
  DT without dependencies has nothing to deliver the behaviour with, so the
  declaration contradicts its own class). For the fact that the dependencies
  are really executed the **addressed sanction of the owner** answers. The
  contract deliberately does not introduce a check of the real `DONE`: it is
  possible only at the bridge on a re-issue (the previous delivery is visible
  there) and never covers the first delivery — that is, it would give a rule
  that works in half of the cases and looks as if it works always;
- **the authenticity of the sanction.** The form is checked, not the
  existence (the justification is above, in the part about the grammar);
- **`Mode: standard` in the delivered tasks spec.** The guarantee "`standard`
  occurs only on a DT with a waiver" is held **by the construction of the
  render**: the bridge is the only writer of the line `**Mode:**`, and writes
  it from the declaration in the DT. There is no check of what was written,
  and its absence here is not a hole but a consequence: the tasks spec is a
  derivative, not a source; should it get a second writer, the rule would have
  to be held by a check.

**The boundary — what is removed for a task waived by address.** Established
from the code of spec-runner AFTER #430 (reading, not editing):

- **only** the mandatory baseline RED is removed (the gate `tdd.red`
  answers `SKIPPED` — this is the very subject of the waiver);
- **`tdd.claims` is NOT removed.** Before #430 an ordinary `standard` skipped
  it at all three points — this was the main price — but a task waived by
  address is judged by the claims gate before the paid call, before the merge
  and before the review. ~~"Removes exactly TWO gates, including
  `tdd.claims`"~~ — a wording of the era before #430, removed;
- **the block of frozen files reaches** the prompt of the executor AND of the
  reviewer: an ordinary `standard` did not get it at all, and it was on this
  that the first revision of the guarantee was withdrawn;
- **the application of the sanction is written durably** (`waivers_applied`):
  what is removed, what remains in force, that there will be no lifecycle
  records;
- **it leaves** everything that does not depend on the mode: the `review` gate
  under `review_policy: required`, `post_done.run_tests`, `run_lint` with
  `lint_blocking`, `auto_commit`, `run_review`;
- **the negative control is executed by a gate of spec-runner ≥ 3.0.0** (#428,
  PR #565): the control is declared by the line `**Negative-control:**`,
  without it a waived task is refused before the paid call; before the paid
  review the harness applies the patch from the candidate commit and requires
  the declared test to be green on the clean candidate and red under the
  mutant; the verdict is written durably (`negative_controls`). ~~"there is no
  gate at all — condition 4 is held only by the checklist item"~~ — a wording
  of the era before #428, removed. What is left to the human at the review of
  the task: whether the mutant corresponds to the claimed property — the
  machine showed the distinction, but not that what is broken is exactly what
  is being checked.

At that the sanction is addressed: it is given to the listed DTs and does not
extend to the other tasks of the graph.

## 4. Changes (devtools, along the seams — the same ones that spec 1 opened)

| File | Edit |
|---|---|
| `profiles/team-exp.yaml` | +the decomposition node (the form of §2, upstream `[design]`); `tasks.upstream: [decomposition]` — a TAKEOVER from design (spec 1 put `[design]` as a temporary value) |
| `governance/runner.py` | `_AUTHOR_STEPS` += `("author-decomposition", "decomposition", "30-decomposition.md")` — EXPLICITLY after `author-design` and before `commit`; S4 guards: the edge decomposition → design (GC-UNPINNED/GC-STALE through the data-driven list), the guard of a missing required node, DSL-empty (`#### DT-\d`), the local graph guard — the FULL list of the invariants of §3: the BEH surjection (full AND single coverage), single-owner of checked_by targets, acyclicity, `delivered_by` is mandatory for verify and forbidden for implement, `delivered_by ⊆ the transitive closure of depends_on`, the validity of parallel_group labels and of summary tasks (edges to the sinks of the groups) |
| `governance/ops.py` | `_AUTHOR_FILENAMES["decomposition"]`, `_AUTHOR_DSL["decomposition"]` — the contract of §3 with the DT grammar |
| `governance/console_model.py` | `PIPELINE_KEYS` += `author-decomposition` after `author-design`, before `commit`; the reconciliation test of spec 1 compares the ORDER (the sequence of author keys), not the set — an insertion in the wrong place turns red |
| `governance/design_guard.py` → an extension or a neighbouring `governance/decomposition_guard.py` | the parser of the DT grammar + the checks of the graph invariants (pure functions; reused by the gate and the bridge) |
| `governance/task_bridge.py` | `_BUNDLE_DAG` += `("30-decomposition.md", ("design",))`; the generation of tasks is FROM the DT grammar (1 DT = 1 task): the heading; the checklist from scenarios, where the bridge JOINS BEH → checked_by from 15-behaviour-spec.md by id and keeps the target+kind pairs (the last checklist item is "group check: <target> (kind: <kind>) green on BEH-…", a decision of the acceptance of PR #100); Depends on from depends_on (the edges are the source of truth, an artificial linear chain is not added); verify ⇒ the Mode/label of the verify-first mode (spec-runner#367; before its delivery — a fail-closed refusal on a verify DT). `render_tasks`/`deliver` write `traces_to: [decomposition]` and the pin of 30-decomposition.md RIGHT AWAY — they do not wait for conform_approved. The heuristic `_merge_featureless_by_target_file` is switched off on the DT path — its invariant has MOVED into the gate (single-owner, §3), the legacy paths are not touched. `conform_approved` is GENERALISED BY THIS spec: the anchor is the terminal node of the active chain (spec 1 did NOT make such a derivation — there the design anchor is hardcoded; the false attribution is removed) |
| the transitional mode | a bundle with `20-design.md` but without `30-decomposition.md` ⇒ the same fail-closed RuntimeError with the procedure. The flag is GENERALISED to the parameterised `--legacy-bundle=3|4` and is CARRIED through all the paths: `deliver`, `stamp_bundle_approved`, `conform_approved`, `deliver_conform` and the CLI (both modes). The check is of the EXACT actual composition: the claimed prefix is obliged to match the existing set of bundle files exactly (claimed 3 — there are exactly 00/10/15; claimed 4 — exactly +20; anything else ⇒ a refusal). "By the longest existing one" is forbidden — it would paint an under-authored bundle green. Spec 1 defined only the 3-node variant — the attribution is corrected |

Gates/approval: the mechanics of spec 1 are reused (data-driven edges,
local guards in `_step_gate`); the only new thing is the graph guard.

The rollout of the target profiles is the same decision as Task 8 of the plan
of spec 1: the preflight
(`_target_profile_declares(target_dir, profile, "decomposition")`) is fail-closed in `start`/`resume`/`deliver`; the 4-node
profiles of the neighbours are updated to 5-node ones by separate PRs
(authority-root, a human merge) BEFORE the first run with decomposition.

## 5. Tests

- The profile: the decomposition node, `tasks.upstream: [decomposition]`.
- The DT grammar: the parse, the BEH coverage (an uncovered one ⇒ a finding;
  a double coverage ⇒ a finding), a cycle in depends_on ⇒ a finding, a verify
  without `delivered_by` ⇒ a finding, `delivered_by ⊄ the transitive closure
  of depends_on` ⇒ a finding, an intersection of the checked_by targets of two
  DTs (single-owner) ⇒ a finding.
- S4: the edge decomposition → design — UNPINNED/STALE separately;
  the absence of the node — the test hits the LOCAL guard of `_step_gate` (as
  in §5 of spec 1), not uncharacterised CLI code.
- The bridge: 1 DT = 1 task; the checklist keeps the target+kind pairs from
  the behaviour-spec (a join by BEH id); the tasks spec IS BORN with
  `traces_to: [decomposition]` and the pin of 30-decomposition.md (a test on
  `render_tasks`, not on conform); Depends on is translated exactly from
  depends_on — there is no artificial linear chain, the explicit cross-group
  edges are translated; a verify DT before the delivery of spec-runner#367 ⇒ a
  fail-closed refusal of the bridge with a text about the blocker; after it —
  a verify task carries the Mode/label of verify-first.
- The reconciliation PIPELINE_KEYS ↔ _AUTHOR_STEPS is green after the edit of
  both.
- The transitional mode: a 4-node bundle without decomposition ⇒ RuntimeError
  with the procedure; `--legacy-bundle=4` stamps by the 4-node composition;
  `--legacy-bundle=3` on a 4-node bundle ⇒ a refusal (an exact match of the
  composition, not a prefix); the same checks on the conform paths
  (`conform_approved`/`deliver_conform`); the flag without a value ⇒ a refusal
  of the parser.
- The order of the steps: the list reconciliation test compares the SEQUENCE
  of author keys (design before decomposition, both before commit).
- The decomposition preflight: a target profile without the node ⇒
  stopped_preflight/RuntimeError (a reuse of the mechanics of Task 8 of
  spec 1).
- `conform_approved`: the decomposition anchor (a regression of the rollback).

## 6. The artifact map — the delta to §6 of spec 1

| Stage | Owner | Artifact | Status |
|---|---|---|---|
| decomposition | tech-lead | `30-decomposition.md` (DT tasks, types, the graph, the groups) | this spec |
| tasks | stream-owner | generated FROM the DT grammar (not from the BEH grouping) | an edit of the bridge by this spec |
| steward-compile → project.yaml → Maestro | — | not implemented (Mode-2), the steward form is kept | out of scope |

## 7. Dependencies and parallelism (the matrix of spec 1, a refinement)

- **Spec 3 ← spec 1 (implementation):** a hard one — we touch the same
  `_AUTHOR_STEPS`/`PIPELINE_KEYS`/`_BUNDLE_DAG`/data-driven edges that spec 1
  CREATES. The review/approval of spec 3 is in parallel.
- **Spec 3 ⊥ spec 2 (interview/proposal, disputatio):** complete.
- **Spec 3 ↔ spec 4 (acceptance):** an intersection — the upstream of
  decomposition (`[design]` → `[design, acceptance]`) and the same table of
  edges; the order of implementing 3↔4 does not matter, but the second of
  them makes a one-line edit of the upstream of the first.

## 7a. The cross-repo seam (the blocker of the verify part)

`@blocked_by:spec-runner#367` — the verify-first mode (a live run of the group
before the agent call, durable evidence SHA/selector/config-hash, the outcomes
green|test-failure|instrument-error). Before the delivery: the implementation
of spec 3 is complete for implement DTs; verify DTs are rejected by the bridge
fail-closed. The waiting checkbox is created in the TODO.md of devtools at the
start of the implementation.

## 8. Out of scope

Steward-compile (project.yaml → Maestro); the parallel EXECUTION of groups by
spec-runner (today the groups are documentation of the order; the execution
is sequential); the acceptance node; edits of steward; the migration of old
bundles.
