# Design Pipeline Node — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Node `design` (owner_role: architects, file `20-design.md`) in the
behaviour pipeline: authoring S2, gates S4 (both edges, Q coverage),
console, pin DAG in task_bridge, transitional mode for legacy bundles.

**Architecture:** All along existing seams: profile → runner table →
ops-DSL → console list → bridge. New mechanics only in S4-guards
(data-driven edge list instead of two hardcoded + Q coverage guard)
and in the stamp (DAG instead of a linear chain).

**Tech Stack:** Python stdlib + pyyaml (already in governance group), pytest.

**Spec:** `docs/superpowers/specs/2026-09-05-design-node-conveyor-design.md`

## Global Constraints

- Node shape — steward team-exp pin: `{id: design, template: design.md,
  owner_role: architects, upstream: [requirements, behaviour-spec]}`.
  Role — exactly `architects`.
- Bundle file — `20-design.md`; frontmatter: `spec_stage: design`,
  `status: draft`, `owner_role: architects`,
  `traces_to: [requirements, behaviour-spec]`, `upstream_hashes` with
  BOTH pins.
- runner without steward import (guards — stdlib + blob_sha1, as now).
- Re-pinning/stamps — via frontmatter parser, not text replacement.
- Q grammar (both sides): `- **Q-NN · owner_role: <role> ·
  blocking: true|false.** <text>` in requirements; in design —
  `#### Q-NN · owner_role: architects · resolution: resolved|deferred`
  (+ line `reason: <…>` when deferred); empty input set — only with
  explicit line `No open architectural questions (input set is empty)`.
- Test command: `uv run --frozen --group governance python -m pytest
  tests/ -q` (devtools); lint `uv run ruff format` + `check`.

---

### Task 1: Profile — design node

**Files:**
- Modify: `profiles/team-exp.yaml`
- Test: `tests/test_governance_profile.py` (create if no profile test file exists;
  otherwise append to the existing one)

**Interfaces:**
- Produces: node `design` in profile `artifacts`; `tasks.upstream:
  [design]`. Consumers: bundle_state (required), gate-check, Task 4/5.

- [ ] **Step 1: test — profile contains design and new tasks upstream**

```python
from pathlib import Path

import yaml


def test_team_exp_profile_has_design_node():

    prof = yaml.safe_load(Path("profiles/team-exp.yaml").read_text(encoding="utf-8"))
    nodes = {a["id"]: a for a in prof["artifacts"]}
    d = nodes["design"]
    assert d["owner_role"] == "architects"
    assert d["upstream"] == ["requirements", "behaviour-spec"]
    assert d["template"] == "design.md"
    assert nodes["tasks"]["upstream"] == ["design"]
```

- [ ] **Step 2: Run — FAIL (node missing)**
- [ ] **Step 3: Edit profile** — after behaviour-spec:

```yaml
  - {id: design, template: design.md, owner_role: architects,
     upstream: [requirements, behaviour-spec]}
```

`tasks.upstream: [behaviour-spec]` → `[design]`. Update the header comment:
now trimmed are only acceptance/decomposition; deviation
`tasks.upstream: [design]` (in full — `[decomposition]`, coming in spec 3).

- [ ] **Step 4: Run — PASS**
- [ ] **Step 5: commit** `feat(profile): design node in team-exp pipeline`.
  WARNING: `profiles/` — authority-root (\_AUTHORITY\_PREFIXES
  accept-pr): implementation PR touching the profile is merged by a HUMAN.

### Task 2: ops — DSL design and Q grammar in requirements

**Files:**
- Modify: `governance/ops.py` (`_AUTHOR_FILENAMES`, `_AUTHOR_DSL`)
- Test: `tests/test_governance_ops_author.py` (append to existing
  author tests; if no file — find `ops.author` tests and append there)

**Interfaces:**
- Produces: `_AUTHOR_FILENAMES["design"] == "20-design.md"`;
  `_AUTHOR_DSL["design"]` — full contract of spec §4;
  `_AUTHOR_DSL["requirements"]` extended with Q grammar.
- Consumes: nothing new.

- [ ] **Step 1: tests — prompt contract**

```python
def test_design_author_dsl_contract():
    from governance.ops import _AUTHOR_DSL, _AUTHOR_FILENAMES

    assert _AUTHOR_FILENAMES["design"] == "20-design.md"
    dsl = _AUTHOR_DSL["design"]
    for needle in (
        "spec_stage: design",
        "owner_role: architects",
        "traces_to: [requirements, behaviour-spec]",
        "resolution: resolved|deferred",
        "reason:",
        "No open architectural questions (input set is empty)",
    ):
        assert needle in dsl, needle


def test_requirements_dsl_declares_q_grammar():
    from governance.ops import _AUTHOR_DSL

    dsl = _AUTHOR_DSL["requirements"]
    assert "Q-NN" in dsl and "owner_role" in dsl and "blocking" in dsl
```

- [ ] **Step 2: FAIL**
- [ ] **Step 3: Edit ops.py.** `_AUTHOR_FILENAMES` += design.
  `_AUTHOR_DSL["design"]` (single concatenated string, neighbor style):
  frontmatter requirement with TWO pins (`upstream_hashes:
  {requirements: "<hash10>", behaviour-spec: "<hash15>"}` via
  `git hash-object` of both files); required sections per spec §4
  (Q Resolutions by grammar / Mechanics / Red-design bounds / Module map /
  Out of scope); prohibitions (do not reopen product decisions,
  not code line-by-line, do not multiply Q without owner_role). In
  `_AUTHOR_DSL["requirements"]` add: «Every open
  question MUST be a bullet `- **Q-NN · owner_role: <role> · blocking:
  true|false.** <text>`; architect-level questions use owner_role:
  architects and are the design stage's input set.»
- [ ] **Step 4: PASS; ruff; commit**
  `feat(ops): DSL for design node + machine Q grammar in requirements`

### Task 3: S2 and console — author-design in both lists + consistency check

**Files:**
- Modify: `governance/runner.py:49` (`_AUTHOR_STEPS`),
  `governance/console_model.py:19` (`PIPELINE_KEYS`)
- Test: `tests/test_governance_console_model.py` (+ list consistency check;
  hard-coded PIPELINE_KEYS order in existing test ~:98 update),
  `tests/test_governance_runner.py` — FIXTURES: closed
  `FakeOps.author` dicts (file names and bodies) get branch
  `design` with canonical 20-design.md, otherwise all S2-tests fail
  KeyError — fix IN THIS task, not in a catch-all

**Interfaces:**
- Produces: step `author-design` between `author-behaviour` and `commit` in
  BOTH lists; consistency test catching future nodes in the series.

- [ ] **Step 1: consistency test**

```python
def test_pipeline_keys_cover_every_author_step_in_order():
    from governance.console_model import PIPELINE_KEYS
    from governance.runner import _AUTHOR_STEPS

    author_keys = [k for k, _, _ in _AUTHOR_STEPS]
    in_console = [k for k in PIPELINE_KEYS if k in set(author_keys)]
    assert in_console == author_keys, (
        "PIPELINE_KEYS and runner._AUTHOR_STEPS have diverged — console will show "
        "incorrect current step (FR-04)"
    )
```

and a current-step test: run with status `stopped_author` on
`author-design` (all previous ops completed) ⇒ `_current_step ==
"author-design"`, op visible in `run_detail`.

- [ ] **Step 2: FAIL (two ways: no step; after runner edit —
  list mismatch)**
- [ ] **Step 3: edits.** `_AUTHOR_STEPS` +=
  `("author-design", "design", "20-design.md")` (after behaviour).
  `PIPELINE_KEYS`: insert `"author-design"` after
  `"author-behaviour"`.
- [ ] **Step 4: PASS; commit**
  `feat(runner+console): author-design step and list consistency check`

### Task 4: S4 — design edges, absence guard, Q coverage

**Files:**
- Modify: `governance/runner.py` (`_step_gate`: edge loop ~line 798,
  DSL-empty block ~840; new Q coverage guard; node absence guard)
- Create: `governance/design_guard.py` — Q parser for requirements/design
  (pure functions, stdlib re; separate module — reused by
  task_bridge in Task 5)
- Test: `tests/test_governance_runner.py` — append to EXISTING
  S4-tests in this file (do not create new file);
  `tests/test_governance_bundle_state.py` (or existing
  bundle_state-tests file) — required read-model test

**Interfaces:**
- Produces: `design_guard.parse_requirements_questions(text) ->
  dict[str, str]` (Q-id → owner_role); `design_guard.
  parse_design_resolutions(text) -> dict[str, tuple[str, str | None]]`
  (Q-id → (state, reason)); `design_guard.coverage_findings(
  req_text, design_text) -> list[str]`.
- Consumes: Task 1 profile (required node), Task 2 grammar.

- [ ] **Step 1: design_guard tests (unit, no git)** — parsing live form
  (`- **Q-04 · owner_role: architects · blocking: false.** …`);
  resolved/deferred+reason resolutions; findings: uncovered Q; deferred
  without reason; empty input set without declaration line ⇒ finding, with
  it ⇒ empty; product-Q not in input set.

```python
from governance.design_guard import coverage_findings

REQ = "- **Q-03 · owner_role: architects · blocking: false.** How?\n" \
      "- **Q-05 · owner_role: product · blocking: false.** Product.\n"
DSN_OK = "#### Q-03 · owner_role: architects · resolution: resolved\ntext\n"
DSN_DEF = "#### Q-03 · owner_role: architects · resolution: deferred\nreason: waiting for steward#147\n"

def test_coverage_clean():
    assert coverage_findings(REQ, DSN_OK) == []

def test_uncovered_question_is_a_finding():
    assert any("Q-03" in f for f in coverage_findings(REQ, "## Mechanics\n"))

def test_deferred_without_reason_is_a_finding():
    bad = DSN_DEF.replace("reason: waiting for steward#147\n", "")
    assert any("reason" in f for f in coverage_findings(REQ, bad))

def test_empty_input_set_needs_the_declaration_line():
    req = "- **Q-05 · owner_role: product · blocking: false.** Product.\n"
    assert coverage_findings(req, "## Mechanics\n")  # no declaration — finding
    ok = "No open architectural questions (input set is empty)\n"
    assert coverage_findings(req, ok) == []
```

- [ ] **Step 2: FAIL; implement design_guard.py; PASS**
- [ ] **Step 3: S4-guard tests (following existing pattern: RunState +
  fake ops):** (a) bundle without 20-design.md ⇒ `stopped_gate`, in
  gate-findings line `GC-COMPLETENESS(design)`; (b) design without
  requirements pin ⇒ GC-UNPINNED, without behaviour-spec pin ⇒ GC-UNPINNED —
  TWO separate tests; (c) stale for each pin separately ⇒ GC-STALE;
  (d) uncovered Q ⇒ `stopped_gate` with `GC-DESIGN-COVERAGE`.
- [ ] **Step 4: FAIL; edit `_step_gate`:**
  - edge loop — data extended with two tuples:
    `("20-design.md", "requirements", "10-requirements.md")`,
    `("20-design.md", "behaviour-spec", "15-behaviour-spec.md")`.
    Order is STRICT: first `path.exists()` / `upstream_path.exists()`,
    then `read_text` (no reading before checking); `continue`
    on missing node file is PERMITTED in the edge loop only because
    design absence is already stopped by GC-COMPLETENESS guard ABOVE
    in the code — the test asserts that completeness guard comes BEFORE the loop;
  - BEFORE the loop — absence guard: if the run profile contains
    required node design (our team-exp — does), but file is missing ⇒
    finding `error GC-COMPLETENESS(design): required node design
    absent from bundle (20-design.md)` (candidate_state stays with
    the console — local guard, per spec);
  - add to DSL-empty block:
    `("20-design.md", r"^#### Q-\d+ · |^No open architectural questions", "design resolutions")`;
  - after DSL-empty — coverage guard: `design_guard.coverage_findings(
    req_text, design_text)` → each finding with prefix
    `error GC-DESIGN-COVERAGE: …`.
- [ ] **Step 5: required bundle_state test (console read-model):**

```python
def test_bundle_state_requires_design():
    # candidate_state of 4-node profile: design in required;
    # bundle without 20-design.md ⇒ design in required_absent;
    # design with status: draft ⇒ not approved; after stamp approved.
```

  (full implementation — following existing bundle_state-tests;
  all three assertions verified.)
- [ ] **Step 6: PASS; `uv run ruff format governance tests && uv run
  ruff check --fix governance tests`; commit**
  `feat(runner): S4 design guards — edges, absence, Q coverage`

### Task 5: task_bridge — pin DAG, traces_to design, resolutions section

**Files:**
- Modify: `governance/task_bridge.py` (`_BUNDLE_CHAIN` →
  `_BUNDLE_DAG`, `stamp_bundle_approved` ~line 355, `deliver`
  tasks-spec generation, `find`/render resolutions section)
- Test: `tests/test_governance_task_bridge.py`

**Interfaces:**
- Produces: `_BUNDLE_DAG: tuple[tuple[str, tuple[str, ...]], ...]` =
  `(("00-charter.md", ()), ("10-requirements.md", ("charter",)),
  ("15-behaviour-spec.md", ("requirements",)),
  ("20-design.md", ("requirements", "behaviour-spec")))` + mapping
  node-id → filename; stamp in this (topological) order, pin(s)
  of each node recalculated AFTER stamping all its upstream files.
- Consumes: `design_guard.parse_design_resolutions` (Task 4) for
  section generation.

- [ ] **Step 1: tests:** (a) stamp of 4-node bundle: after
  `stamp_bundle_approved` both design pins equal blob hashes of
  STAMPED requirements/behaviour-spec (recalculate in test
  blob_sha1 of files after stamp and compare with design frontmatter);
  (b) tasks-spec from `deliver`: `traces_to: [design]`,
  `upstream_hashes == {"design": <blob of stamped 20-design.md>}`;
  (c) section "Resolutions of open questions (design level…)" in tasks-spec
  generated from fixture 20-design.md (Q-03 resolution included in text),
  no handwritten version.
- [ ] **Step 2: FAIL**
- [ ] **Step 3: implementation.** Replace `_BUNDLE_CHAIN` with `_BUNDLE_DAG`
  (form above); stamp loop: accumulate `stamped_blobs: dict[node_id, sha]`,
  for a node with upstreams update ALL pins from already-computed blobs;
  `deliver`: traces_to/upstream_hashes from design; render section —
  `design_guard.parse_design_resolutions(design_text)` → markdown block
  (resolved: `- **Q-NN:** <first rationale paragraph>`; deferred:
  `- **Q-NN (deferred):** reason: …`).
- [ ] **Step 4: PASS; ruff; commit**
  `feat(task_bridge): pin DAG + tasks from design + resolution generation`

### Task 6: conform_approved preserves design

**Files:**
- Modify: `governance/task_bridge.py:405` (`conform_approved`)
- Test: `tests/test_governance_task_bridge.py`

- [ ] **Step 1: regression test:** tasks-spec approved with
  `traces_to: [design]` and correct 20-design.md pin; after
  `conform_approved` traces_to did NOT roll back to behaviour-spec, pin —
  current design (and manually changed traces_to: [behaviour-spec]
  normalizes TO design).
- [ ] **Step 2: FAIL (currently the function force-writes
  behaviour-spec)**
- [ ] **Step 3: edit:** anchor node = last node of `_BUNDLE_DAG`
  (design); `pin = blob_sha1(<bundle>/20-design.md)`;
  `meta["traces_to"] = ["design"]`, `upstream_hashes = {"design": pin}`.
  Do not hardcode the name a second time — derive from `_BUNDLE_DAG[-1]`.
- [ ] **Step 4: PASS; commit**
  `fix(task_bridge): conform_approved normalizes to design, not to behaviour-spec`

### Task 7: transition mode for legacy bundles

**Files:**
- Modify: `governance/task_bridge.py` (`stamp_bundle_approved`,
  `deliver`, CLI `main` — flag `--legacy-bundle`)
- Test: `tests/test_governance_task_bridge.py`

- [ ] **Step 1: tests:** (a) `stamp_bundle_approved` on 3-node bundle
  without flag ⇒ RuntimeError, text contains `20-design.md` and both
  procedures (author design; `--legacy-bundle`), NOT traceback from
  read_text; (b) with `legacy_bundle=True` ⇒ stamp on 3-node DAG prefix,
  tasks-spec `traces_to: [behaviour-spec]` (inherited behavior),
  no reading of 20-design.md.
- [ ] **Step 2: FAIL**
- [ ] **Step 3: implementation:** parameter `legacy_bundle: bool = False`
  through ALL four entry points: `deliver`, `stamp_bundle_approved`,
  `conform_approved` AND `deliver_conform` (conform paths without the
  parameter would silently normalize legacy-spec to design); CLI `--legacy-bundle`
  in argparse `task_bridge.main` passed through to both modes (deliver and
  --conform-approve). POSITION of `20-design.md` existence guard —
  exactly where the existing 15-behaviour-spec.md guard is: AFTER
  `ops.checkout_and_pull` (PR #96 acceptance invariant: bundle is read
  only after base checkout — before it, the tree may be on an arbitrary
  branch and the guard would judge an unmerged revision), BEFORE
  `ops.ensure_branch` — "branch not created" is already satisfied.
  No file and not legacy ⇒ RuntimeError with procedure; legacy ⇒ DAG
  trimmed to first three nodes, tasks anchor — behaviour-spec (same in all
  four entry points).
- [ ] **Step 3b: conform-path and guard POSITION tests:**
  `conform_approved(..., legacy_bundle=True)` normalizes to
  behaviour-spec and does not read 20-design.md; without flag on legacy bundle ⇒
  same RuntimeError; `deliver` on bundle without 20-design.md fails BEFORE
  branch creation (assert: branch absent in `git branch`).
  DIFFERENTIATING position test (following
  `test_deliver_reads_bundle_only_after_base_checkout` pattern): fixture where
  20-design.md APPEARS only inside `checkout_and_pull` ⇒ guard must see it
  and NOT fail — pre-checkout position reddens this test.
- [ ] **Step 4: PASS; ruff; full devtools test suite; commit**
  `feat(task_bridge): transition mode --legacy-bundle`

### Task 8: profile source — fail-closed preflight and rollout

`gate-check --candidate` reads `profiles/team-exp.yaml` from
**target_dir**, and neighboring repos carry the OLD profile without design:
the old profile must not silently receive the global `author-design`.

**Files:**
- Modify: `governance/runner.py` (`start`/`resume`: profile preflight before
  S2; `_STOPPED_RESET_OPS`), `governance/task_bridge.py` (`deliver`)
- Test: `tests/test_governance_runner.py` — including FIXTURE
  `_start_kwargs`: target_dir receives materialized 4-node
  `profiles/team-exp.yaml` (+roles.yaml if needed), otherwise
  preflight will stop ALL existing start-tests — fixed in this task

- [ ] **Step 1: tests:** (a) target with profile WITHOUT design node ⇒
  `start` stops BEFORE authoring with status `stopped_preflight`
  and procedure message ("deliver updated profile to target via PR;
  profiles/ — authority-root, human merge");
  (b) target with 4-node profile ⇒ preflight silent; (c) `deliver` with
  same mismatch ⇒ RuntimeError with same procedure;
  (d) resume reconciliation: after profile "delivery" (fixture appends
  design node to target profile) `resume(run_id)` CONTINUES the run —
  `stopped_preflight` must be in `_STOPPED_RESET_OPS` (empty tuple,
  following `stopped_dirty` pattern), otherwise resume is a silent no-op
  (runner.py invariant: from any stopped_* — reconciliation).
- [ ] **Step 2: FAIL; implementation:** function
  `_target_profile_declares(target_dir, profile, node_id) -> bool` —
  reads EXACTLY the profile that `gate_check_candidate` will receive
  (`state.profile` in runner, `profile` argument in `deliver`), not
  hardcoded team-exp.yaml (CLI allows `--profile`); missing file/node ⇒
  False, read error ⇒ fail-closed False with text.
  Called in `start` (before S2), in `resume` (stopped_preflight reconciliation)
  and in `deliver`. `_STOPPED_RESET_OPS["stopped_preflight"] = ()`.
- [ ] **Step 3: PASS; commit** `feat(runner): target profile preflight
  — design node required`
- [ ] **Step 4 (procedure, not code):** rollout of updated profile to
  target repos — separate PRs in each target repo
  (authority-root ⇒ human merge), BEFORE the first 4-node run there.
  Record as checklist in the implementation PR description.

### Task 9: S2 smoke test + end-to-end verification

**Files:**
- Test: same location as existing runner author smoke tests

- [ ] **Step 1: smoke test:** fake ops.author writing canonical
  20-design.md ⇒ S2 run passes all four author steps in order,
  `author-design` completed, file in bundle; S4 on full 4-node
  fixture bundle (valid pins, covered Q) ⇒ green.
- [ ] **Step 2: run ENTIRE devtools test suite + ruff + (if
  configured) pyrefly/mypy; fix FAILs until green.**
- [ ] **Step 3: commit** `test: end-to-end smoke test for design node`
