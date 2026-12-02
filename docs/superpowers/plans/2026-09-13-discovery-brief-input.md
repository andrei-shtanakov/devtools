# E1 discovery-brief input — Implementation Plan

**Goal:** `spec-loop --brief <path>` fail-closed accepts a customer or
engineer discovery-brief, delivers the full source layer in the same bundle-PR, and
builds charter/requirements with durable source pins.

**Spec:**
`docs/superpowers/specs/2026-09-13-discovery-brief-input-design.md`
(merged devtools#217). Where the plan and spec diverge, the spec takes precedence.

**Stack:** Python stdlib + PyYAML from the current project, pytest, GitHub Actions.
Neighboring repos read-only. Vendored bytes must not be edited.

## Global constraints

- Without `--brief`, public APIs, old ledgers, and the six-node DAG behave as before.
- Intake completes entirely before `_reserve_run_id`, branches, and paid author.
- `gate_check.py` and the contract — exact discovery-toolkit bytes at the pin from
  the spec; adaptation only outside the vendored directory.
- Primary and engineer-upstream are copied byte-for-byte; destination always under
  `<bundle_dir>/00-discovery/`.
- Source is not part of the human approval composition, but its blobs are
  supplemental upstream charter in all approval/delivery phases.
- No test proves absence of effect only by return code: verify ledger bytes and Ops calls.
- Each step: red test → minimal implementation → target suite → commit.

## Task 1. Vendored discovery contract and two copy guarantees

**Files:**

- Create: `governance/discovery_contract/{__init__.py,gate_check.py,DISCOVERY-BRIEF-CONTRACT.md,PINNED.txt}`
- Create: `tools/check_discovery_vendor.py`
- Create: `tests/test_discovery_vendor.py`
- Create: `.github/workflows/discovery-contract-integrity.yml`
- Create: `.github/workflows/discovery-contract-drift.yml`

**Red tests:**

- expected surface cannot be narrowed by editing `PINNED.txt`;
- consistency compares local sha256;
- provenance compares upstream blobs at the pinned commit;
- drift distinguishes equal / moved / unavailable;
- unavailable gives `unknown` and exit 3, not pass.

**Implementation:** transfer exact bytes from read-only
`../discovery/src/discovery/contract/` for contract/linter and pin on the original
discovery-toolkit commit. Checker repeats the discovery `consistency|provenance|drift`
interface, but paths are bound to devtools. Scheduled workflow runs drift; PR workflow
runs consistency+provenance.

**Verify:**

```bash
uv run --frozen --group dev pytest -q tests/test_discovery_vendor.py
uv run --frozen tools/check_discovery_vendor.py consistency
uv run --frozen tools/check_discovery_vendor.py provenance
```

## Task 2. Pure intake and portable source layout

**Files:**

- Create: `governance/brief_input.py`
- Create: `tests/test_governance_brief_input.py`

**Public interface:**

```python
@dataclass(frozen=True)
class BriefSource:
    frame: Literal["customer", "engineer"]
    primary_input: Path
    primary_rel: str
    requirements_input: Path
    requirements_rel: str
    source_paths: tuple[str, ...]
    source_blobs: tuple[tuple[str, str], ...]

def inspect_brief(path: Path) -> BriefSource: ...
def materialize(source: BriefSource, target_dir: Path, bundle_dir: str) -> None: ...
def inspect_materialized(target_dir: Path, bundle_dir: str) -> BriefSource: ...
```

`source_blobs` are computed via git blob sha1 on exact text bytes, not
sha256 manifest. `primary_rel` is always `00-discovery/brief.md`.

**Red matrix:** customer pass/error/warning; engineer good; absent/draft/
non-customer/multiple upstream; absolute/`..`/collision; binary/unreadable
input; exact copied bytes; repeated vendored gate from destination layout;
materialized mismatch.

**Implementation:** use public `check`/`parse_brief` vendored
module. Extract path ref from parsed meta, resolve without private import
from neighbor. Collect errors into `BriefInputError` with rules and refs.

## Task 3. Ledger and CLI intake before effects

**Files:**

- Modify: `governance/run_state.py`
- Modify: `governance/spec_loop.py`
- Modify: `tests/test_governance_run_state.py`
- Modify: `tests/test_governance_spec_loop.py`

**State:** add `brief: dict | None = None` as the last field; factory accepts the descriptor.
Old JSON without the field loads via dataclass default.
Descriptor is serializable and contains no bytes/Path.

**CLI:** `--brief` is only allowed on a new run. When a run is found:

- without flag, the continuation uses the ledger descriptor;
- the same flag must match the ledger source blobs;
- a different brief — fail-closed with a hint to create a different ws-id;
- a recovered run does not accept a new source retroactively.

Intake happens before run-id generation/calling `runner.start`. The resolved
values table prints frame and source paths.

**Recovery:** detect `<bundle>/00-discovery/brief.md` from the files of a MERGED
bundle-PR; call `inspect_materialized` again on base after checkout, record the
descriptor. Absent source means legacy run. Incomplete source layer — fail-closed, not legacy.

**Red checks:** invalid brief leaves `RUNS_ROOT` and Ops calls empty;
old ledger loads; mismatch rejected; recovery customer/engineer;
classic recovery unchanged.

## Task 4. Write-ahead materialization and prompts

**Files:**

- Modify: `governance/runner.py`
- Modify: `governance/ops.py`
- Modify: `governance/console_model.py`
- Modify: `tests/test_governance_runner.py`
- Modify: `tests/test_governance_ops.py`
- Modify: `tests/test_governance_console_model.py`

**Ordering:** `branch → materialize-brief → author-charter`. The new op is included in
the pipeline view only when `state.brief != None`; classic rows do not receive
a spurious required step.

Materialization verifies the descriptor against the source files immediately before
writing, writes source, then `op_complete` with blobs. If op is completed, resume
verifies destination bytes; mismatch stops before author.

`Ops.author(..., brief_context: dict | None = None)` adds source guidance
only for charter/requirements. Prompt names repo-relative paths and pins, does
not insert brief text. The other four prompts are byte-for-byte unchanged.

**Red checks:** exact order of calls/save; crash before/after copy; missing
source; changed input; charter/requirements prompt tokens; behaviour prompt
does not contain brief; no-brief old prompt exact.

## Task 5. Coverage guard before the next paid nodes

**Files:**

- Extend: `governance/brief_input.py`
- Extend: `tests/test_governance_brief_input.py`
- Modify: `governance/runner.py`
- Modify: `tests/test_governance_runner.py`

**Interface:** `requirements_findings(source_text, requirements_text) ->
list[str]` — pure.

**Rules:** strict/near-miss parser for FR/NFR blocks; source ID uniqueness;
each source FR/NFR exactly once downstream; each source Must-FR remains
Must. No semantic judge prose.

After completing/skipping author-requirements the runner calls the guard before
author-behaviour. Failure writes `brief-findings.txt`, sets
`stopped_author`, saves state; the next paid call is absent. Resume
after manual editing of requirements repeats the guard.

**Red checks:** missing/duplicate/demoted Must, missing Should FR, missing NFR,
near-miss; positive customer/engineer; assert call order and absent later
author calls.

## Task 6. Supplemental source pins in the full approval loop

**Files:**

- Create: `governance/bundle_inputs.py`
- Create: `tests/test_governance_bundle_inputs.py`
- Modify: `governance/approve_node.py`
- Modify: `governance/task_bridge.py`
- Modify: `tests/test_governance_approve_node.py`
- Modify: `tests/test_governance_task_bridge.py`

**SSOT:**

```python
def direct_blobs(state, ops, dag, node, ref) -> Fact[dict[str, str]]: ...
```

For node != charter or brief=None returns the previous DAG upstream blobs.
For brief-enabled charter adds descriptor source keys and reads bytes from
the same ref as standard upstream. Descriptor hash — expectation, not source.

Replace local computations in:

- proposal intent snapshot;
- candidate bytes (`upstream_hashes` always a full exact map);
- post-candidate and post-finalize checks;
- `read_dag_state`;
- task delivery approval gate.

S4 prospective guard also calls the same SSOT. Unavailable source —
unresolved, not debt and not pass.

**Mutation tests:** remove source pin; change source bytes; not saving
extra pin in candidate; compare with empty dict in finalize. Each mutant must
turn the corresponding test red. No-brief approval fixtures are unchanged.

## Task 7. Content anchor and PR-head reconciliation

**Files:**

- Modify: `governance/task_bridge.py`
- Modify: `tests/test_governance_task_bridge.py`

`_content_anchor` receives the source descriptor and appends canonical exact
source bytes after the standard six nodes. Source does not undergo
signature-stripping: this is an immutable foreign input, its entire frontmatter is
the content.

`_delivered_content_anchor` materializes source paths from the head PR together with
DAG nodes. Missing head/source ⇒ comparison unavailable by existing §6,
not a recalculation from current base.

All normal/supersede/replace paths pass `state.brief`. Direct legacy
`deliver` without state keeps the previous anchor.

**Red checks:** same bundle + changed brief changes anchor; provenance
charter re-pin without source change does not change source portion; reconciliation
reads source from `headRefOid`; missing source does not use base; no-op
supersede with unchanged source.

## Task 8. Documentation, full regression and live acceptance

**Files:**

- Modify: `README.md`, `Makefile`, `TODO.md`
- Create after live run:
  `docs/evidence/2026-09-*-discovery-brief-spec-loop-run.md`

README/Make help describe `--brief`, both frame semantics, and that E1 does not launch
an interview. TODO is closed only after code PR + live evidence.

**Static/full checks:**

```bash
git diff --check
UV_CACHE_DIR=/tmp/devtools-uv-cache make plan-check
UV_CACHE_DIR=/tmp/devtools-uv-cache make plan-check-selftest
UV_CACHE_DIR=/tmp/devtools-uv-cache uv run --frozen --group dev --group governance pytest -q
```

Ruff runs only if declared as a project dependency/CI command; do not substitute
with a random global binary.

**Live sequence:**

1. A real discovery engineer session produces a ready/pass brief with an approved
   customer upstream.
2. New clean target checkout; `spec-loop --brief` creates a bundle PR.
3. Human merges the bundle PR and candidate/finalize PRs for all six approval nodes.
4. Task bridge creates the tasks PR; verify source pins in approved charter and S8
   evidence.
5. Human approves tasks; conform; spec-runner strict to terminal result.
6. Evidence records sha, PR, run-id and commands without secrets.

Live steps with human merge/approve are not automated and are not counted as
green by a local mock.

## Delivery split

1. This plan PR — docs only, terminal review, agent merge.
2. Code PR tasks 1–7 + static part of 8. Workflow/authority-root paths may
   require human merge via `merge-pr.sh`; do not work around this restriction.
3. Live acceptance PR — evidence + closing TODO after real human boundaries.
