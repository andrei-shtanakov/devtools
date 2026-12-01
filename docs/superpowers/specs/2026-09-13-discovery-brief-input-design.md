# E1: governance pipeline input from discovery-brief

Date: 2026-09-13. Status: draft, under owner review.
Decision source: approved plan
`prograph-vault/authored/notes/2026-09-13-pipeline-interview-to-implementation-plan.md`,
§3 E1; executable item — `TODO.md`
`@id:spec-loop-brief-input`.

## 1. Goal and boundary

`make spec-loop` receives a new input `--brief <path>` and starts a normal
governance run not from a single `SUBJECT`, but from an already authored and
verifiable discovery-brief. The brief becomes the immutable source layer of that
same bundle-PR; charter and requirements must be derived from it and pin its bytes.

The author ≠ execute boundary is preserved literally:

- `discovery` conducts the interview and authors the brief, but does not open a product PR;
- `devtools` accepts the finished brief, validates it, transfers it to the target repo and
  opens the governance pipeline;
- E1 does not launch an interview. Invoking the Need stage and the `awaiting_input` pause — E2.

Normal `spec-loop` without `--brief` preserves the six-node bundle and previous
behavior. E1 does not make the new source mandatory for historical and manual runs.

## 2. Resolving the two frames

The plan requires a live acceptance of the engineer frame, but `G-NN`/`FR-NN`
records are defined only by the customer frame. These are not alternative interpretations:
an engineer-brief by contract must reference through `traces_to` an approved
customer-brief and contains system reality (`S/IF/CON/AP/RK`) plus
feasibility verdicts on upstream Must-FRs.

Therefore E1 accepts both legal inputs:

| primary frame | source of G/J/FR/NFR | additional context |
|---|---|---|
| `customer` | primary brief itself | none |
| `engineer` | exactly one approved customer-brief from `traces_to` | primary engineer-brief |

For engineer input it is not enough to pass only the primary file to the model:
FRs would have to be reinvented from feasibility prose. It is also not enough to
read the customer file only from the operator's machine: the bundle-PR would not
carry the source from which requirements were derived. Both files therefore go
into the bundle-PR.

The E1 adapter is intentionally narrower than the general GC-16: the engineer → customer
reference must be exactly one relative `*.md` path without an absolute path or `..`.
Multiple resolved customer sources are ambiguous; a non-portable reference cannot
become a durable source. Both outcomes — refusal before run-id, branch and paid author.

## 3. Vendored contract and input gate

An exact pinned copy from discovery-toolkit appears in devtools:

```text
governance/discovery_contract/
  DISCOVERY-BRIEF-CONTRACT.md
  gate_check.py
  PINNED.txt
```

Initial upstream pin — the one already proven by discovery runtime:
`ee93092fdfe6195c28c7392d85b41c6b94b9fe0a`. Vendored Python bytes are not
edited locally. Adaptation to spec-loop lives in a separate module
`governance/brief_input.py`.

Two separate guarantees repeat discovery, without one pretending to be the other:

1. PR-check: manifest covers all expected surface; local digests match `PINNED.txt`;
   when upstream is available, the same bytes are read from the tree at the pinned
   commit. Unavailable upstream = `unknown`, not `pass`.
2. Scheduled drift-check: upstream's default branch still points to the pin;
   shifted — failure, upstream unavailable — `unknown` and non-zero exit.

`gate_check.check(text, base_dir=path.parent)` runs before creating a run.
Pass means zero findings at level `error`; warnings do not become errors because
that would change the discovery contract. Field `validation: pass` is separately
verified by GC-15 itself.

For engineer input after the primary gate the adapter:

- extracts frame and portable path-ref;
- resolves the customer file by the same vendored gate rule;
- requires `interview.frame: customer` and `status: approved` at upstream;
- separately runs gate_check on the customer file;
- refuses on any error or ambiguity.

Diagnostics list `GC-NN`, ref and message; "gate-check failed to run/read YAML"
is never read as pass.

## 4. Source layer placement

The primary file is transferred byte-for-byte to:

```text
workstreams/<ws-id>/spec/00-discovery/brief.md
```

For engineer input the customer file is transferred byte-for-byte to
`00-discovery/<original traces_to path>`. The §2 restriction guarantees that
the path remains inside `00-discovery/`; therefore the unchanged primary brief
passes GC-12/GC-16 again in the target bundle. Collision with `brief.md`
or a second source file — fail-closed.

The source layer materializes via a new write-ahead op `materialize-brief` after
branch creation S1 and before the first author call S2. Commit S3 commits the entire
`bundle_dir`, so source and six authored nodes travel in one bundle-PR.
No separate brief-PR exists. Source files are added to the index one by one and
forcibly (`git add -f`): the target repo's ignore rules (`workstreams/*/spec/*`
with carve-out only `!*.md`) do not know about the `00-discovery/` subdirectory,
and an ordinary `git add -- <bundle_dir>` skipped it silently (live run
2026-09-14, spec-runner#490). After commit, the runner fail-closed verifies the
blob of each source file in HEAD against the descriptor: absence or mismatch ⇒
`stopped_author` with file name, push is not performed.

`RunState` receives a backward-compatible optional field `brief`:

```json
{
  "frame": "customer|engineer",
  "primary": "00-discovery/brief.md",
  "requirements_source": "00-discovery/brief.md|00-discovery/<ref>",
  "source_paths": ["..."],
  "source_blobs": {"discovery-brief": "<git-blob>", "discovery-customer": "<git-blob>"}
}
```

Actual bytes, not passed hashes, are the source of truth. On resume each
recorded blob is recomputed before author/commit; mismatch — stop.
After local ledger loss, E0.6a restores the descriptor from the files of the
MERGED bundle-PR and recomputes hashes, without inventing the original machine path.

Source files do not become nodes of the human approval DAG §I12:
discovery-gate and human approval of a governance node are different acts.
Engineer-brief may legitimately have `status: draft` with `validation: pass`,
so forcing `status: approved` or automatic §I12 approve would be a false signature.
The approval DAG remains charter → … → decomposition.

## 5. Charter pins and honest approvedness

In a brief-enabled run the charter carries source edges:

```yaml
traces_to: [discovery-brief]  # engineer: + discovery-customer
upstream_hashes:
  discovery-brief: "<blob 00-discovery/brief.md>"
  # engineer only:
  discovery-customer: "<blob resolved customer brief>"
```

These are supplemental upstreams of the charter, not new profile nodes. So they
do not disappear on `--approve-node charter`, the definition of direct input blobs
is extracted into a single function `bundle_inputs.direct_blobs(...)`. Used by:

- S4 prospective source gate;
- creation of approval intent and candidate bytes;
- final candidate/finalize comparison;
- `read_dag_state`, i.e., the delivery gate §I12.

None of these consumers compares charter pins with an empty dict or
overwrites them with only standard DAG upstreams. For a run without brief,
the function returns the previous empty charter upstream set and old bytes
are not changed.

The terminal anchor of the tasks spec already transitively sees the source:
requirements pins the charter blob, the further pin chain reaches decomposition.
`content_anchor` additionally includes canonical bytes of all `source_paths`;
otherwise it would cut out `upstream_hashes` as provenance and the first supersede
after a brief change would incorrectly treat the content as unchanged.

## 6. Authoring from source, not from model memory

`Ops.author` receives an optional `BriefContext`; only charter and requirements
prompts use it.

Customer input:

- charter reads primary and transfers G/J/CON/OUT/M/RK as the product frame;
- requirements reads primary, preserves all original `FR-NN`/`NFR-NN`, their
  Priority, Acceptance/Target and traces to existing G/J/CON.

Engineer input:

- both stages read approved customer source as the product source;
- primary engineer source adds S/IF/CON/AP/RK and feasibility constraints,
  but is not a license to invent or renumber FRs.

The prompt names absolute-within-target-repo paths, source blobs and the rule
"source IDs are immutable". The brief text is not inserted into argv in full:
the agent reads the already materialized files in the worktree, and the command
line does not become a second copy of the artifact.

After `10-requirements.md` appears or is discovered, but before the next paid
author call, a pure `brief_guard` checks:

- each source `FR-NN` appears in requirements exactly once;
- each source Must-FR remains Must;
- each source `NFR-NN` appears exactly once;
- downstream has not reused the source ID for a different class;
- requirements frontmatter carries the correct charter pin (existing gate)
  and charter carries source pins §5.

Exact semantic equality of free prose is not claimed mechanically:
the executable gate holds ID identity/completeness and priority, and terminal
review — the meaning of the transfer. A found discrepancy writes
`brief-findings.txt`, sets `stopped_author` and does not purchase behaviour/design/
acceptance/decomposition.

## 7. File changes

| File | Change |
|---|---|
| `governance/discovery_contract/*` | exact vendored copy + pin |
| `tools/check_discovery_vendor.py`, `.github/workflows/*` | integrity and scheduled drift; unknown is non-zero |
| `governance/brief_input.py` | intake, frame/source resolution, portable layout, source descriptors, pure coverage guard |
| `governance/run_state.py` | optional `brief`, backward-compatible load of old ledger |
| `governance/spec_loop.py` | `--brief`; preflight before run-id; recovery descriptor from bundle-PR |
| `governance/runner.py` | `materialize-brief` between branch and author; source guard immediately after requirements |
| `governance/ops.py` | BriefContext in charter/requirements prompts |
| `governance/bundle_inputs.py` | single supplemental source blobs calculator |
| `governance/approve_node.py`, `governance/task_bridge.py` | approval/delivery use single calculator; content_anchor includes source bytes |
| `README.md`, `Makefile`, `TODO.md` | CLI, E1 boundaries, live run evidence |

The `team-exp` profile is not changed: source is not a steward approval node.
Vendored discovery brief with `spec_stage: discovery` unknown to this profile
produces a standard `GC-STAGE warn`, not an error; mandatory pass of the brief itself
is held by a separate vendored gate before S1 and repeated source verification at S4.

## 8. Tests and acceptance

### Unit/contract

- customer pass; customer error; warning-only pass;
- engineer pass with exactly one approved customer upstream;
- engineer without upstream, with draft/non-customer upstream, multiple refs,
  absolute/`..` path — fail-closed before run-id;
- source bytes preserved exactly and pass gate from bundle layout again;
- Must-FR missing/downgraded/duplicated — named finding; all source FR/NFR
  transferred — pass;
- vendored manifest cannot be narrowed by removing a line; digest/provenance/drift;
  upstream unavailable = unknown, not pass.

### Runner/reconciliation

- branch → materialize-brief → author-charter in order;
- source mismatch on resume does not invoke author;
- requirements guard stops subsequent paid nodes;
- commit includes the entire source layer in the same bundle-PR;
- old ledger without `brief` and plain CLI without `--brief` are byte-for-byte identical;
- GitHub recovery restores source descriptor from MERGED bundle-PR;
- approval charter preserves and verifies supplemental pins on proposal,
  finalize and delivery;
- source change on supersede changes `content_anchor`.

### Live acceptance

1. `discovery` releases a real ready/pass engineer-brief with approved
   customer upstream.
2. `make spec-loop ... ARGS='--brief <engineer.md>'` creates a bundle-PR with
   both source files and six governance nodes.
3. After human merge and §I12 approve of all governance nodes, a tasks-PR is created;
   source pins remain in approved charter.
4. Tasks spec passes human approve/conform and is executed by spec-runner
   `run --strict` through terminal result.
5. Evidence records run-id, both PRs, source blobs, S8 verdict and spec-runner
   outcome; no manual editing of brief/governance nodes between stages.

## 9. Out of scope

Launching discovery/question cycle (`--need`, E2); customer interview of an external
product and ProductProposal (`--proposal`, E3); transcript storage; changing the
discovery or steward contract; turning source into an §I12 approval node;
semantic LLM-judge equality of prose; multiple customer upstreams;
cross-repo product Mode-2; migration of historical bundle/tasks specs.
