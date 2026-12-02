# Behaviour Governance Core (stage A) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The core of the behaviour-spec pipeline in devtools: a steward package pin with
characterization tests for three public symbols, a clean `merge_gate`, prospective
stale adapter and `bundle_state` read model (candidate slice) — everything that the
stage B runner depends on.

**Architecture:** Package `devtools/governance/` (new, py modules + tests). The S4 gate
is implemented via direct calls to the pinned steward package (three symbols, no git-facts);
merge authority — a pure conjunction function of ADR-ECO-011 axes × steward safety gate ×
review verdict × PR facts. Runner/console/smoke — stage B, a separate plan after merging
the core (characterization may shift their design — hence this ordering).

**Tech Stack:** Python ≥3.12; uv dependency-group `governance` (pin
`steward @ git+…@4a1c7c4…`); pytest; standard devtools checks
(py_compile, line length 88, `uv run --frozen pytest`).

**Spec:** `docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md`
(copied to repo in Task 1 from
`../.claude/worktrees/token-consumption-monitoring-27eb23/_cowork_output/plans/2026-08-30-behaviour-spec-pipeline-design.md`,
revision v4, verdict GO; the plan argues from it).

## Global Constraints

- Branch: `feat/behaviour-governance-core`; direct commits to master are forbidden;
  commits — with trailer `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.
- steward pin: `4a1c7c44a85accf609b40cb14115eccefb26f6c2` (master on 2026-08-30);
  dependency ONLY in the `governance` group — regular devtools commands do not get
  typer/pyyaml/jsonschema (spec §3).
- S4 surface — exactly three symbols: `steward.gatecheck.checks.collect_bundle`,
  `steward.gatecheck.behaviour.check_behaviour_spec`,
  `steward.gatecheck.trace_matrix.build_trace_matrix`; internal
  `check_stale_cascade` is NOT imported (spec §3).
- Prospective stale — devtools adapter by local blob hashes; no injected
  git-facts, no substitution of `default_branch_files` (spec §3).
- `merge_gate` — a pure function, verdict `agent | human | refuse` with a mandatory
  reason; requested authority can only tighten; everything fail-closed (spec §6, §8).
- Tests: `uv run --frozen --group governance pytest tests/test_governance_*.py -q`,
  final — full `uv run --frozen --group governance pytest -q`.
- Line length ≤ 88 (measure by `len()` in characters, awk lies on Cyrillic).

---

### Task 1: Branch, spec in repo, uv group `governance`, steward pin

**Files:**
- Create: `docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md` (copy)
- Create: `docs/superpowers/plans/2026-08-30-behaviour-governance-core.md` (this plan)
- Modify: `pyproject.toml`
- Create: `governance/__init__.py` (empty, with a one-line package docstring)

**Interfaces:**
- Produces: working environment `uv run --frozen --group governance` with importable
  `steward.gatecheck`; branch and spec in repo for all subsequent tasks.

- [ ] **Step 1: Branch and spec**

```bash
cd ~/labs/all_ai_orchestrators/devtools
git switch -c feat/behaviour-governance-core
cp ../.claude/worktrees/token-consumption-monitoring-27eb23/_cowork_output/plans/2026-08-30-behaviour-spec-pipeline-design.md \
   docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md
```

(This plan is placed in `docs/superpowers/plans/` with the same commit — the file has already
been created by the controller, verify its presence.)

- [ ] **Step 2: pyproject — governance group**

In `pyproject.toml` bring the `[dependency-groups]` section to:

```toml
[dependency-groups]
dev = ["pytest>=8"]
# Only for the governance circuit (spec §3/§4): steward — content-check API S4,
# textual will be needed by console.py stage B. Normal devtools commands do not pull the group.
governance = [
    "steward @ git+https://github.com/andrei-shtanakov/steward@4a1c7c44a85accf609b40cb14115eccefb26f6c2",
]
```

- [ ] **Step 3: Lock and smoke import**

```bash
uv lock
uv run --frozen --group governance python -c \
  "from steward.gatecheck.checks import collect_bundle; \
   from steward.gatecheck.behaviour import check_behaviour_spec; \
   from steward.gatecheck.trace_matrix import build_trace_matrix; print('ok')"
```

Expected: `ok`. If the import fails — record the actual traceback in the report and
STOP (BLOCKED): the pin or package layout differs from the spec, this is a question for the controller.

- [ ] **Step 4: governance/__init__.py**

```python
"""Governance core of the behaviour-spec pipeline (spec in docs/superpowers/specs/)."""
```

- [ ] **Step 5: Commit**

```bash
git add docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md \
        docs/superpowers/plans/2026-08-30-behaviour-governance-core.md \
        pyproject.toml uv.lock governance/__init__.py
git commit -m "feat(governance): uv-group governance + steward pin 4a1c7c4 + spec v4

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: steward surface characterization tests

We prove the public surface and the `gate_id` set BEFORE the state machine (GO verdict,
final review instruction). Tests are written against the pin, not the neighboring checkout.

**Files:**
- Create: `tests/test_governance_steward_surface.py`
- Create: `tests/governance_fixtures/__init__.py` (empty)
- Create: `tests/governance_fixtures/bundles.py` (fixture bundle factories)

**Interfaces:**
- Consumes: pin from Task 1.
- Produces: `make_profile(tmp_path) -> Path` and
  `make_bundle(tmp_path, *, behaviour_ok: bool) -> Path` in
  `tests/governance_fixtures/bundles.py` — reused by Tasks 4 and 5;
  proven signatures: `collect_bundle(graph, spec_dir) -> (list[Artifact],
  list[Finding])`, `check_behaviour_spec(graph, artifacts) -> list[Finding]`,
  `build_trace_matrix(graph, artifacts) -> dict | None`; `Finding(severity,
  rule_id, artifact, message)`; `Artifact.meta.upstream_hashes:
  tuple[tuple[str, str], ...]`.

- [ ] **Step 1: Fixture factories**

`tests/governance_fixtures/bundles.py`:

```python
"""Factories for minimal profile and bundle for steward characterization tests.

Profile — trimmed team-exp: requirements -> behaviour-spec. Bundle files carry
frontmatter with spec_stage (node is determined by it, not by filename — spec §3).
"""

from __future__ import annotations

import hashlib
from pathlib import Path

PROFILE_YAML = """\
nodes:
  - {id: requirements, template: requirements.md, owner_role: analysts}
  - id: behaviour-spec
    template: behaviour-spec.md
    owner_role: analysts
    upstream: [requirements]
"""

ROLES_YAML = """\
roles:
  - {id: analysts, title: Analysts}
"""

REQUIREMENTS_MD = """\
---
spec_stage: requirements
status: approved
owner_role: analysts
---
# Requirements

## FR-1 (Must) User sees the list
"""

BEHAVIOUR_OK_MD = """\
---
spec_stage: behaviour-spec
status: draft
owner_role: analysts
traces_to: [requirements]
upstream_hashes:
  requirements: "{req_hash}"
---
# Behaviour

## BEH-01
Trace: FR-1
Checked-by: {{status: planned, kind: pytest, owner: qa, target: tests/test_x.py}}
"""

BEHAVIOUR_BAD_MD = """\
---
spec_stage: behaviour-spec
status: draft
owner_role: analysts
---
# Behaviour

## BEH-01
Scenario without Trace and without checked_by.
"""


def blob_hash(text: str) -> str:
    """git hash-object of content — pure stdlib, no git needed."""
    data = text.encode("utf-8")
    return hashlib.sha1(b"blob %d\x00%s" % (len(data), data)).hexdigest()


def make_profile(tmp_path: Path) -> Path:
    prof_dir = tmp_path / "profiles"
    prof_dir.mkdir(exist_ok=True)
    (prof_dir / "roles.yaml").write_text(ROLES_YAML)
    profile = prof_dir / "mini.yaml"
    profile.write_text(PROFILE_YAML)
    return profile


def make_bundle(tmp_path: Path, *, behaviour_ok: bool) -> Path:
    bundle = tmp_path / "spec"
    bundle.mkdir(exist_ok=True)
    (bundle / "10-requirements.md").write_text(REQUIREMENTS_MD)
    if behaviour_ok:
        text = BEHAVIOUR_OK_MD.format(req_hash=blob_hash(REQUIREMENTS_MD))
    else:
        text = BEHAVIOUR_BAD_MD
    (bundle / "15-behaviour-spec.md").write_text(text)
    (bundle / "notes.md").write_text("no frontmatter — should pass through\n")
    return bundle
```

IMPORTANT: the exact frontmatter/Checked-by/Trace format may differ from what steward
accepts — this is exactly the subject of characterization. If `collect_bundle`/`check_…`
return unexpected findings, do NOT blindly adjust asserts: bring fixtures to the
format that steward accepts (see `steward/profiles/team-exp.yaml` and
steward's own tests at the pin), and record the actual format in the factory docstring.

- [ ] **Step 2: Characterization tests**

`tests/test_governance_steward_surface.py`:

```python
"""Characterization of the pinned steward: surface of three symbols and their gate_id.

Breaks on pin bump if steward changed its contract — this is intentional: stage B plan
is built on the proven surface (spec §12 p.0).
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("steward")

from steward.gatecheck.behaviour import check_behaviour_spec
from steward.gatecheck.checks import Artifact, Finding, collect_bundle
from steward.gatecheck.trace_matrix import build_trace_matrix
from steward.graph import load_profile
from steward.roles import load_roles_catalog

from tests.governance_fixtures.bundles import make_bundle, make_profile


def _graph(tmp_path: Path):
    profile = make_profile(tmp_path)
    roles = load_roles_catalog(profile.parent / "roles.yaml")
    return load_profile(profile, roles)


def test_collect_bundle_surface(tmp_path: Path) -> None:
    graph = _graph(tmp_path)
    bundle = make_bundle(tmp_path, behaviour_ok=True)
    artifacts, findings = collect_bundle(graph, bundle)
    assert all(isinstance(a, Artifact) for a in artifacts)
    assert all(isinstance(f, Finding) for f in findings)
    node_ids = {a.node_id for a in artifacts}
    assert {"requirements", "behaviour-spec"} <= node_ids
    # a file without frontmatter does not become a managed artifact
    assert not any(a.path == "notes.md" for a in artifacts)


def test_finding_shape_is_pinned(tmp_path: Path) -> None:
    graph = _graph(tmp_path)
    bundle = make_bundle(tmp_path, behaviour_ok=False)
    artifacts, _ = collect_bundle(graph, bundle)
    findings = check_behaviour_spec(graph, artifacts)
    assert findings, "a bad behaviour-spec must produce findings"
    f = findings[0]
    assert f.severity in ("error", "warn")
    assert isinstance(f.rule_id, str) and f.rule_id
    assert isinstance(f.artifact, str)
    assert isinstance(f.message, str)


def test_behaviour_gate_ids(tmp_path: Path) -> None:
    """Full set of gate_id that check_behaviour_spec yields on a bad bundle."""
    graph = _graph(tmp_path)
    bundle = make_bundle(tmp_path, behaviour_ok=False)
    artifacts, _ = collect_bundle(graph, bundle)
    ids = {f.rule_id for f in check_behaviour_spec(graph, artifacts)}
    # Expected set — from spec §7; record the actual set here as well.
    assert ids <= {"GC-BEH-TRACE", "GC-BEH-COVERAGE", "GC-CHECK-PLANNED"}, ids
    assert ids, "at least one GC-BEH-* must fire"


def test_good_bundle_is_clean(tmp_path: Path) -> None:
    graph = _graph(tmp_path)
    bundle = make_bundle(tmp_path, behaviour_ok=True)
    artifacts, collect_findings = collect_bundle(graph, bundle)
    beh_findings = check_behaviour_spec(graph, artifacts)
    errors = [
        f for f in [*collect_findings, *beh_findings] if f.severity == "error"
    ]
    assert errors == []


def test_trace_matrix_surface(tmp_path: Path) -> None:
    graph = _graph(tmp_path)
    bundle = make_bundle(tmp_path, behaviour_ok=True)
    artifacts, _ = collect_bundle(graph, bundle)
    matrix = build_trace_matrix(graph, artifacts)
    assert matrix is None or isinstance(matrix, dict)


def test_upstream_hashes_shape(tmp_path: Path) -> None:
    graph = _graph(tmp_path)
    bundle = make_bundle(tmp_path, behaviour_ok=True)
    artifacts, _ = collect_bundle(graph, bundle)
    beh = next(a for a in artifacts if a.node_id == "behaviour-spec")
    assert isinstance(beh.meta.upstream_hashes, tuple)
    pinned = dict(beh.meta.upstream_hashes)
    assert "requirements" in pinned
    assert len(pinned["requirements"]) == 40  # git blob sha1 hex
```

- [ ] **Step 3: Run; iterate fixtures until an honest green**

Run: `uv run --frozen --group governance pytest tests/test_governance_steward_surface.py -v`
Expected: initially likely FAIL due to fixture format — bring FIXTURES to
steward's contract (do NOT relax asserts), until it becomes PASS. Each discovery
about the format — into the `bundles.py` docstring. If the surface is actually different
(different symbol/field names) — STOP (BLOCKED), this changes the spec.

- [ ] **Step 4: Commit**

```bash
git add tests/governance_fixtures/ tests/test_governance_steward_surface.py
git commit -m "test(governance): pinned steward characterization — 3 symbols + GC-BEH gate_id

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: `merge_gate.py` — pure conjunction function

**Files:**
- Create: `governance/merge_gate.py`
- Test: `tests/test_governance_merge_gate.py`

**Interfaces:**
- Consumes: nothing from previous tasks (stdlib only).
- Produces (stage B relies on this verbatim):

```python
@dataclass(frozen=True)
class Authority:      # axis 1, ADR-ECO-011: each level only tightens
    ecosystem: str = "agent"          # "agent" | "human"; no config = "agent"
    repo: str | None = None            # None | "human" (the "Merge: human" line)
    run: str | None = None             # None | "human" (S0 declaration)

@dataclass(frozen=True)
class Safety:         # axis 2, steward policy slice (vendored copy)
    agent_merge_allowed: bool | None   # None = copy unavailable/drift -> unknown
    actor_class: str                   # "agent" | "human" | "unknown"

@dataclass(frozen=True)
class PrFacts:        # spec §8
    checks_rollup: str        # "green" | "red" | "empty" | "unknown"
    mergeable: str            # "mergeable" | "conflicting" | "unknown"
    behind_base: bool
    unresolved_threads: bool
    diff_class: str           # "document" | "code" | "research"
    touches_authority_root: bool

@dataclass(frozen=True)
class MergeVerdict:
    decision: str             # "agent" | "human" | "refuse"
    reason: str               # always non-empty

def decide(authority: Authority, safety: Safety,
           review_exit: int | None, facts: PrFacts) -> MergeVerdict: ...
```

- [ ] **Step 1: Table-driven tests (failing)**

`tests/test_governance_merge_gate.py`:

```python
"""Table-driven tests for merge_gate — "agent can" becomes "agent is allowed" (spec §9)."""

from __future__ import annotations

import pytest

from governance.merge_gate import Authority, MergeVerdict, PrFacts, Safety, decide

GOOD_FACTS = PrFacts(
    checks_rollup="green", mergeable="mergeable", behind_base=False,
    unresolved_threads=False, diff_class="document",
    touches_authority_root=False,
)
SAFE = Safety(agent_merge_allowed=True, actor_class="agent")
UNSAFE_TODAY = Safety(agent_merge_allowed=False, actor_class="agent")


def test_happy_path_agent() -> None:
    v = decide(Authority(), SAFE, 0, GOOD_FACTS)
    assert v == MergeVerdict("agent", v.reason)
    assert v.reason


def test_today_state_is_human_by_data() -> None:
    """Spec §6 regression: while agent_merge_allowed=false — autonomous branch is unreachable."""
    v = decide(Authority(), UNSAFE_TODAY, 0, GOOD_FACTS)
    assert v.decision == "human"
    assert "agent_merge_allowed" in v.reason


@pytest.mark.parametrize("auth", [
    Authority(ecosystem="human"),
    Authority(repo="human"),
    Authority(run="human"),
])
def test_any_level_tightens_to_human(auth: Authority) -> None:
    assert decide(auth, SAFE, 0, GOOD_FACTS).decision == "human"


@pytest.mark.parametrize("exit_code,expected", [
    (1, "human"),   # request-changes: findings -> human
    (2, "human"),   # tool did not complete
    (3, "human"),
    (4, "human"),   # head moved
    (None, "human"),  # review never arrived = unknown
])
def test_review_gate(exit_code: int | None, expected: str) -> None:
    assert decide(Authority(), SAFE, exit_code, GOOD_FACTS).decision == expected


def test_refuse_on_red_gate() -> None:
    facts = GOOD_FACTS.__class__(**{**GOOD_FACTS.__dict__, "checks_rollup": "red"})
    v = decide(Authority(), SAFE, 0, facts)
    assert v.decision == "refuse"


@pytest.mark.parametrize("field,value", [
    ("checks_rollup", "empty"),      # empty rollup != passed (spec §8)
    ("checks_rollup", "unknown"),
    ("mergeable", "unknown"),
    ("mergeable", "conflicting"),
    ("behind_base", True),
    ("unresolved_threads", True),    # seventh precondition
])
def test_fact_degradations_block_agent(field: str, value) -> None:
    facts = GOOD_FACTS.__class__(**{**GOOD_FACTS.__dict__, field: value})
    assert decide(Authority(), SAFE, 0, facts).decision == "human"


@pytest.mark.parametrize("diff_class", ["code", "research"])
def test_non_document_diff_forces_human(diff_class: str) -> None:
    """Runner safety guard (spec §6): merges only document-class diffs autonomously."""
    facts = GOOD_FACTS.__class__(**{**GOOD_FACTS.__dict__, "diff_class": diff_class})
    assert decide(Authority(), SAFE, 0, facts).decision == "human"


def test_authority_root_always_human() -> None:
    facts = GOOD_FACTS.__class__(
        **{**GOOD_FACTS.__dict__, "touches_authority_root": True})
    v = decide(Authority(), SAFE, 0, facts)
    assert v.decision == "human"
    assert "authority-root" in v.reason


@pytest.mark.parametrize("safety", [
    Safety(agent_merge_allowed=None, actor_class="agent"),   # copy unavailable
    Safety(agent_merge_allowed=True, actor_class="unknown"),  # actor not in lists
])
def test_safety_unknown_is_fail_closed(safety: Safety) -> None:
    assert decide(Authority(), safety, 0, GOOD_FACTS).decision == "human"


def test_reason_is_always_present() -> None:
    for v in (
        decide(Authority(), SAFE, 0, GOOD_FACTS),
        decide(Authority(run="human"), SAFE, 0, GOOD_FACTS),
        decide(Authority(), UNSAFE_TODAY, 1, GOOD_FACTS),
    ):
        assert v.reason.strip()
```

- [ ] **Step 2: Confirm red**

Run: `uv run --frozen --group governance pytest tests/test_governance_merge_gate.py -q`
Expected: FAIL (module missing).

- [ ] **Step 3: Implementation `governance/merge_gate.py`**

```python
"""Merge right: pure conjunction of axes (spec §6) and degradations (§8).

Order of checks = order of reasons in verdict: first what "no one can do"
(refuse), then what leaves the PR to human (human), and only on a fully
green set — agent. Function does not access the network and does not read disk.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Authority:
    """Axis 1 (ADR-ECO-011): each level can only tighten to human."""

    ecosystem: str = "agent"
    repo: str | None = None
    run: str | None = None

    def effective(self) -> str:
        if "human" in (self.ecosystem, self.repo, self.run):
            return "human"
        return "agent"


@dataclass(frozen=True)
class Safety:
    """Axis 2: steward policy slice from the vendored copy; None = unknown."""

    agent_merge_allowed: bool | None
    actor_class: str


@dataclass(frozen=True)
class PrFacts:
    checks_rollup: str
    mergeable: str
    behind_base: bool
    unresolved_threads: bool
    diff_class: str
    touches_authority_root: bool


@dataclass(frozen=True)
class MergeVerdict:
    decision: str
    reason: str


def decide(
    authority: Authority,
    safety: Safety,
    review_exit: int | None,
    facts: PrFacts,
) -> MergeVerdict:
    """Verdict agent | human | refuse; reason is mandatory (spec §4)."""
    if facts.checks_rollup == "red":
        return MergeVerdict("refuse", "red rollup of required checks")

    if facts.touches_authority_root:
        return MergeVerdict(
            "human", "diff touches authority-root paths (ADR-ECO-004 I2)"
        )
    if authority.effective() == "human":
        return MergeVerdict("human", "requested authority tightened to human")
    if safety.agent_merge_allowed is not True:
        return MergeVerdict(
            "human",
            "safety gate: agent_merge_allowed not raised or copy unavailable",
        )
    if safety.actor_class != "agent":
        return MergeVerdict(
            "human", f"actor of class {safety.actor_class!r} — fail-closed"
        )
    if review_exit != 0:
        return MergeVerdict(
            "human", f"review did not give an explicit approve (exit={review_exit!r})"
        )
    if facts.diff_class != "document":
        return MergeVerdict(
            "human", f"diff of class {facts.diff_class!r} — runner safety guard"
        )
    if facts.checks_rollup != "green":
        return MergeVerdict(
            "human", f"rollup {facts.checks_rollup!r} does not read as green"
        )
    if facts.mergeable != "mergeable":
        return MergeVerdict("human", f"mergeable={facts.mergeable!r}")
    if facts.behind_base:
        return MergeVerdict("human", "PR is behind base — update-branch needed")
    if facts.unresolved_threads:
        return MergeVerdict("human", "there are unresolved review threads")
    return MergeVerdict("agent", "all axes green: authority+safety+review+facts")
```

- [ ] **Step 4: Green run**

Run: `uv run --frozen --group governance pytest tests/test_governance_merge_gate.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add governance/merge_gate.py tests/test_governance_merge_gate.py
git commit -m "feat(governance): merge_gate — ECO-011 authority x safety x review x facts conjunction

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 4: Prospective stale adapter

A small devtools adapter (spec §3): `upstream_hashes` against local worktree blob hashes.
Removed when transitioning to the candidate-contract steward — semantics pinned by tests.
Internal `check_stale_cascade` is not imported.

**Files:**
- Create: `governance/stale_adapter.py`
- Test: `tests/test_governance_stale_adapter.py`

**Interfaces:**
- Consumes: `Artifact` (steward, proven from Task 2: `.path`, `.node_id`, `.text`,
  `.meta.upstream_hashes`), `blob_hash` from `tests/governance_fixtures/bundles.py`
  (implementation duplicated in adapter — test helper is not imported in prod code).
- Produces: `check_stale(artifacts: list[Artifact]) -> list[StaleFinding]`;
  `StaleFinding(artifact: str, upstream: str, pinned: str, actual: str | None)`;
  `blob_sha1(text: str) -> str`.

- [ ] **Step 1: Failing tests**

`tests/test_governance_stale_adapter.py`:

```python
"""Semantics of the prospective stale adapter (spec §3): pins against local content.

The adapter is temporary (until candidate-contract steward) — tests are its contract.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("steward")

from steward.gatecheck.checks import collect_bundle
from steward.graph import load_profile
from steward.roles import load_roles_catalog

from governance.stale_adapter import StaleFinding, blob_sha1, check_stale
from tests.governance_fixtures.bundles import (
    REQUIREMENTS_MD,
    blob_hash,
    make_bundle,
    make_profile,
)


def _artifacts(tmp_path: Path, *, behaviour_ok: bool = True):
    profile = make_profile(tmp_path)
    roles = load_roles_catalog(profile.parent / "roles.yaml")
    graph = load_profile(profile, roles)
    bundle = make_bundle(tmp_path, behaviour_ok=behaviour_ok)
    artifacts, _ = collect_bundle(graph, bundle)
    return bundle, artifacts


def test_blob_sha1_matches_git_hash_object() -> None:
    assert blob_sha1(REQUIREMENTS_MD) == blob_hash(REQUIREMENTS_MD)


def test_fresh_pins_give_no_findings(tmp_path: Path) -> None:
    _, artifacts = _artifacts(tmp_path)
    assert check_stale(artifacts) == []


def test_stale_pin_is_reported(tmp_path: Path) -> None:
    bundle, _ = _artifacts(tmp_path)
    req = bundle / "10-requirements.md"
    req.write_text(REQUIREMENTS_MD + "\n## FR-2 (Must) New requirement\n")
    # re-read bundle after edit
    profile = make_profile(tmp_path)
    roles = load_roles_catalog(profile.parent / "roles.yaml")
    graph = load_profile(profile, roles)
    artifacts, _ = collect_bundle(graph, bundle)
    findings = check_stale(artifacts)
    assert len(findings) == 1
    f = findings[0]
    assert isinstance(f, StaleFinding)
    assert f.upstream == "requirements"
    assert f.pinned != f.actual and f.actual is not None


def test_pin_to_absent_upstream_is_reported(tmp_path: Path) -> None:
    bundle, _ = _artifacts(tmp_path)
    (bundle / "10-requirements.md").unlink()
    profile = make_profile(tmp_path)
    roles = load_roles_catalog(profile.parent / "roles.yaml")
    graph = load_profile(profile, roles)
    artifacts, _ = collect_bundle(graph, bundle)
    findings = check_stale(artifacts)
    assert [f.upstream for f in findings] == ["requirements"]
    assert findings[0].actual is None  # "fact unavailable", not "matched"
```

- [ ] **Step 2: Red run**

Run: `uv run --frozen --group governance pytest tests/test_governance_stale_adapter.py -q`
Expected: FAIL (module missing).

- [ ] **Step 3: Implementation `governance/stale_adapter.py`**

```python
"""Prospective stale check against local worktree content (spec §3).

TEMPORARY adapter: steward has no public prospective-API, and its internal
stale cascade requires git-facts. We compare upstream_hashes pins of bundle artifacts
with blob-hashes of the actual content of those same artifacts. Remove when S4
switches to the steward candidate contract (`ref_kind: candidate`).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class StaleFinding:
    """One stale (or unverifiable) pin: artifact -> upstream."""

    artifact: str
    upstream: str
    pinned: str
    actual: str | None  # None = upstream artifact not in bundle (fail-closed)


def blob_sha1(text: str) -> str:
    """`git hash-object` of content — pure stdlib, no git needed."""
    data = text.encode("utf-8")
    return hashlib.sha1(b"blob %d\x00%s" % (len(data), data)).hexdigest()


def check_stale(artifacts: list[Any]) -> list[StaleFinding]:
    """Pins of each artifact against blob-hashes of upstream nodes in the same bundle."""
    by_node = {a.node_id: a for a in artifacts if a.node_id is not None}
    findings: list[StaleFinding] = []
    for artifact in artifacts:
        for upstream, pinned in artifact.meta.upstream_hashes:
            up = by_node.get(upstream)
            actual = blob_sha1(up.text) if up is not None else None
            if actual != pinned:
                findings.append(
                    StaleFinding(
                        artifact=artifact.path,
                        upstream=upstream,
                        pinned=pinned,
                        actual=actual,
                    )
                )
    return findings
```

- [ ] **Step 4: Green run**

Run: `uv run --frozen --group governance pytest tests/test_governance_stale_adapter.py -q`
Expected: PASS. If `test_blob_sha1_matches_git_hash_object` fails — fixture `blob_hash`
and the adapter diverged; fix the adapter (git hash-object semantics are primary).

- [ ] **Step 5: Commit**

```bash
git add governance/stale_adapter.py tests/test_governance_stale_adapter.py
git commit -m "feat(governance): prospective stale adapter based on local blob hashes

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 5: `bundle_state.py` — candidate-slice read model

**Files:**
- Create: `governance/bundle_state.py`
- Test: `tests/test_governance_bundle_state.py`

**Interfaces:**
- Consumes: three steward symbols (Task 2), `check_stale` (Task 4).
- Produces (stage B runner reads only this):

```python
@dataclass(frozen=True)
class NodeState:
    node_id: str
    status: str            # "absent" | "draft" | "candidate_valid" | "stale"
    findings: tuple[str, ...]   # human-readable "SEV rule_id: message"

@dataclass(frozen=True)
class BundleState:
    nodes: tuple[NodeState, ...]
    error_count: int
    trace_matrix: dict | None

def candidate_state(profile_path: Path, bundle_dir: Path) -> BundleState: ...
```

Authoritative slice (`on_default/approved`) — stage B (needs git/default branch);
`merged_unverified`/`waiting_human_merge` — run states, also stage B.

- [ ] **Step 1: Failing tests**

`tests/test_governance_bundle_state.py`:

```python
"""Candidate-slice bundle read model (spec §4): pure read, no git-facts."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("steward")

from governance.bundle_state import BundleState, NodeState, candidate_state
from tests.governance_fixtures.bundles import (
    REQUIREMENTS_MD,
    make_bundle,
    make_profile,
)


def test_good_bundle_is_candidate_valid(tmp_path: Path) -> None:
    profile = make_profile(tmp_path)
    bundle = make_bundle(tmp_path, behaviour_ok=True)
    state = candidate_state(profile, bundle)
    assert isinstance(state, BundleState)
    assert state.error_count == 0
    by_id = {n.node_id: n for n in state.nodes}
    assert by_id["behaviour-spec"].status == "candidate_valid"
    assert by_id["requirements"].status == "candidate_valid"


def test_bad_bundle_is_draft_with_findings(tmp_path: Path) -> None:
    profile = make_profile(tmp_path)
    bundle = make_bundle(tmp_path, behaviour_ok=False)
    state = candidate_state(profile, bundle)
    assert state.error_count > 0
    beh = next(n for n in state.nodes if n.node_id == "behaviour-spec")
    assert beh.status == "draft"
    assert beh.findings  # every line carries a rule_id
    assert any("GC-" in f for f in beh.findings)


def test_missing_node_is_absent(tmp_path: Path) -> None:
    profile = make_profile(tmp_path)
    bundle = make_bundle(tmp_path, behaviour_ok=True)
    (bundle / "15-behaviour-spec.md").unlink()
    state = candidate_state(profile, bundle)
    beh = next(n for n in state.nodes if n.node_id == "behaviour-spec")
    assert beh.status == "absent"


def test_stale_pin_marks_node_stale(tmp_path: Path) -> None:
    profile = make_profile(tmp_path)
    bundle = make_bundle(tmp_path, behaviour_ok=True)
    (bundle / "10-requirements.md").write_text(
        REQUIREMENTS_MD + "\n## FR-2 (Must) New\n"
    )
    state = candidate_state(profile, bundle)
    beh = next(n for n in state.nodes if n.node_id == "behaviour-spec")
    assert beh.status == "stale"
    assert state.error_count > 0  # stale blocks (spec §7: GC-STALE — zero allowed)


def test_no_git_facts_are_used(tmp_path: Path, monkeypatch) -> None:
    """Spec §3/§9 regression: candidate slice does not build GitFacts at all."""
    import steward.gatecheck.git_facts as gf

    def boom(*a, **k):  # noqa: ANN002, ANN003
        raise AssertionError("candidate_state must not touch git_facts")

    monkeypatch.setattr(gf, "GitFacts", boom)
    profile = make_profile(tmp_path)
    bundle = make_bundle(tmp_path, behaviour_ok=True)
    assert candidate_state(profile, bundle).error_count == 0
```

- [ ] **Step 2: Red run**

Run: `uv run --frozen --group governance pytest tests/test_governance_bundle_state.py -q`
Expected: FAIL (module missing).

- [ ] **Step 3: Implementation `governance/bundle_state.py`**

```python
"""Bundle read model, candidate slice (spec §3/§4).

Single place that knows the bundle layout. Content checks only:
three public symbols of the pinned steward + local stale adapter. No
git-facts — regression locked by test. Authoritative slice (default branch,
--emit-verdicts) — stage B.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from steward.gatecheck.behaviour import check_behaviour_spec
from steward.gatecheck.checks import collect_bundle
from steward.gatecheck.trace_matrix import build_trace_matrix
from steward.graph import load_profile
from steward.roles import load_roles_catalog

from governance.stale_adapter import check_stale


@dataclass(frozen=True)
class NodeState:
    node_id: str
    status: str
    findings: tuple[str, ...]


@dataclass(frozen=True)
class BundleState:
    nodes: tuple[NodeState, ...]
    error_count: int
    trace_matrix: dict | None


def candidate_state(profile_path: Path, bundle_dir: Path) -> BundleState:
    """Bundle state by its content (branch head; PR may not exist yet)."""
    roles = load_roles_catalog(Path(profile_path).parent / "roles.yaml")
    graph = load_profile(profile_path, roles)
    artifacts, findings = collect_bundle(graph, bundle_dir)
    findings = [*findings, *check_behaviour_spec(graph, artifacts)]
    stale = check_stale(artifacts)

    per_node: dict[str, list[str]] = {}
    for f in findings:
        artifact_node = _node_of(artifacts, f.artifact)
        per_node.setdefault(artifact_node, []).append(
            f"{f.severity} {f.rule_id}: {f.message}"
        )
    stale_nodes: set[str] = set()
    for s in stale:
        node = _node_of(artifacts, s.artifact)
        stale_nodes.add(node)
        per_node.setdefault(node, []).append(
            f"error GC-STALE(prospective): {s.artifact} pin {s.upstream} "
            f"{s.pinned[:8]} != {(s.actual or 'absent')[:8]}"
        )

    present = {a.node_id for a in artifacts if a.node_id is not None}
    nodes: list[NodeState] = []
    for node_id in _profile_node_ids(graph):
        node_findings = tuple(per_node.get(node_id, ()))
        if node_id not in present:
            status = "absent"
        elif node_id in stale_nodes:
            status = "stale"
        elif any(f.startswith("error") for f in node_findings):
            status = "draft"
        else:
            status = "candidate_valid"
        nodes.append(NodeState(node_id, status, node_findings))

    error_count = sum(
        1
        for fs in per_node.values()
        for f in fs
        if f.startswith("error")
    )
    matrix = build_trace_matrix(graph, artifacts)
    return BundleState(tuple(nodes), error_count, matrix)


def _node_of(artifacts: list, path: str) -> str:
    for a in artifacts:
        if a.path == path and a.node_id is not None:
            return a.node_id
    return path  # finding for unknown file is grouped by path


def _profile_node_ids(graph) -> list[str]:
    """Node order of the profile; exact SpecGraph attribute is fixed in Task 2."""
    return [node.id for node in graph.nodes]
```

NOTE for the implementer: `graph.nodes` / `node.id` — assumption about the
`SpecGraph` surface; if characterization Task 2 showed a different attribute — use it and
add a locking assert to Task 2 (this is the only permitted extension of Task 2).

- [ ] **Step 4: Green run + regression**

Run: `uv run --frozen --group governance pytest tests/test_governance_bundle_state.py tests/test_governance_steward_surface.py tests/test_governance_stale_adapter.py tests/test_governance_merge_gate.py -q`
Expected: PASS all.

- [ ] **Step 5: Commit**

```bash
git add governance/bundle_state.py tests/test_governance_bundle_state.py
git commit -m "feat(governance): bundle_state — candidate-slice read model without git-facts

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 6: Wiring, final checks, PR

**Files:**
- Modify: `README.md` (short section "Governance core (stage A)" in the table/section)
- Modify: `TODO.md` (item `@id:behaviour-governance-core` + waiting item for stage B)
- Checks: py_compile, full pytest, line length.

**Interfaces:**
- Consumes: all of the above.

- [ ] **Step 1: README**

Add a row to the README tools table:

```markdown
| `governance/` | behaviour-spec pipeline core (stage A): steward pin + characterization, merge_gate (axes ADR-ECO-011 × safety steward), prospective stale adapter, bundle_state; runner/TUI — stage B. Spec: docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md. Tests: `uv run --frozen --group governance pytest tests/test_governance_*.py` |
```

- [ ] **Step 2: TODO.md**

Add to the Fleet issue console section (or new `## Behaviour-spec pipeline`):

```markdown
## Behaviour-spec pipeline

- [ ] Governance core (stage A): steward pin + characterization, merge_gate, stale-adapter, bundle_state @owner:github:andrei-shtanakov @id:behaviour-governance-core — spec docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md (v4, GO)
- [ ] Runner + console (stage B): S0–S8, waiting_human_merge/merged_unverified, textual-TUI @owner:github:andrei-shtanakov @id:behaviour-runner @blocked_by:todo://devtools/behaviour-governance-core — plan is written after merging stage A (characterization may shift the design)
```

- [ ] **Step 3: Final checks**

```bash
python3 -m py_compile governance/__init__.py governance/merge_gate.py \
  governance/stale_adapter.py governance/bundle_state.py
uv run --frozen --group governance pytest -q
python3 - <<'EOF'
files = ["governance/merge_gate.py", "governance/stale_adapter.py",
         "governance/bundle_state.py", "governance/__init__.py",
         "tests/test_governance_merge_gate.py",
         "tests/test_governance_stale_adapter.py",
         "tests/test_governance_bundle_state.py",
         "tests/test_governance_steward_surface.py",
         "tests/governance_fixtures/bundles.py"]
bad = [(f, i) for f in files
       for i, l in enumerate(open(f), 1) if len(l.rstrip("\n")) > 88]
assert not bad, bad
print("88 ok")
EOF
```

Expected: compilation clean; ALL repo tests green (including existing — the governance
group must not break the normal `uv run --frozen pytest`, which has no steward installed:
that's why all governance tests have `pytest.importorskip("steward")`
— verify that without the group they skip: `uv run --frozen pytest tests/test_governance_merge_gate.py -q`
gives PASS, others — SKIP); no lines >88.

- [ ] **Step 4: Commit + push + PR (commit messages translated to English)**

```bash
git add README.md TODO.md
git commit -m "docs(governance): stage A wiring + plan items in TODO

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
git push -u origin feat/behaviour-governance-core
gh pr create --title "feat: behaviour governance core (stage A) — steward pin + merge_gate + bundle_state" --body "$(cat <<'EOF'
Spec: docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md (v4, GO, in this same PR); plan — docs/superpowers/plans/2026-08-30-behaviour-governance-core.md.

- uv governance group: steward@4a1c7c4 pin; characterization tests for three public symbols and GC-BEH gate_id set (spec §12 p.0).
- governance/merge_gate.py: pure conjunction of requested authority (ADR-ECO-011, tighten-only) × steward safety gate × review verdict × PR facts; tabular tests per spec §8 rows, including regression "today human by data".
- governance/stale_adapter.py: prospective stale by local blob hashes (temporary, until candidate-contract steward; semantics locked by tests).
- governance/bundle_state.py: candidate-slice read model without git-facts (regression — test with monkeypatch on GitFacts).
- Runner/console (S0–S8, TUI) — stage B, separate plan after merge: @id:behaviour-runner, @blocked_by stage A.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
EOF
)"
```

Review — per the process: `sh review-pr.sh devtools <pr> --dry-run --write-verdict <f>`,
then `--use-verdict`. Merge — per ADR-ECO-011 (agent from ai-prosto on approve; if
ai-prosto does not yet have write access — hand to owner with a comment).
