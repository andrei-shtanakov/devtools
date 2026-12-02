# Acceptance Pipeline Node — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sixth node `acceptance` (owner qa) in the behaviour pipeline:
AC grammar of acceptance criteria with Must-coverage gate for FR/NFR, second
upstream pin for decomposition, `--legacy-bundle=3|4|5`, AC reference section
in the tasks-spec.

**Architecture:** Mirror of the design/decomposition node mechanics (specs 1/3,
implementations #145/#147): rows in data-driven lists (`_AUTHOR_STEPS`,
`_GATE_EDGES`, `_BUNDLE_DAG`, preflight loops, DSL-EMPTY, GC-COMPLETENESS)
plus a new pure module `acceptance_guard.py`. Special points: legacy=5 is NOT
a slice of the new DAG (a separate variant with the old decomposition upstream);
DT branching in deliver migrates from `legacy_bundle is None` to DAG composition.

**Tech Stack:** Python stdlib (governance/ canon — no steward import in
runner, no pydantic), pytest, FakeOps fixtures.

**Spec:** `docs/superpowers/specs/2026-09-07-acceptance-node-conveyor-design.md`
(merged PR #153). Conflicts resolved in favor of the spec.

## Global Constraints

- Bundle file — exactly `25-acceptance.md`; frontmatter: `spec_stage:
  acceptance`, `status: draft`, `owner_role: qa`, `traces_to:
  [requirements, behaviour-spec]`, `upstream_hashes: {requirements:
  "<blob 10>", behaviour-spec: "<blob 15>"}`.
- AC heading — exactly `#### AC-NN: <title> · verification:
  test|manual|metric`; metadata lines `traces: [FR-…|NFR-…]` (≥1),
  `scenarios: [BEH-…]` (required when verification: test).
- Id grammar in references/headings: suffix `[a-z]?`
  (`FR-\d+[a-z]?`/`NFR-\d+[a-z]?`/`BEH-\d+[a-z]?`/`AC-\d+[a-z]?`) —
  class BEH-18a, PR #148.
- Declaration line for empty Must set (verbatim):
  `Must-требований во входном наборе нет` (kept verbatim — protocol string not translated).
- Guards — pure functions over strings (design_guard canon); runner WITHOUT
  steward/task_bridge import.
- Lessons from PR #145/#148/#152: entity block ends at sections level 1–3;
  near-miss headings and duplicate ids are findings; NEAR-regexes are wide
  (`[^\s:]*`), strict ones are exact.
- legacy=5 — exact composition `00/10/15/20/30`; `_dag_for(5)` returns
  the OLD 5-node variant (decomposition upstream `("design",)`), not
  a slice of the new DAG.
- `profiles/` — authority-root: PR for this plan is merged by a human.
- ruff — only own files; tests `uv run --frozen --group governance
  python -m pytest tests/ -q` with explicit RC (no pipe); 88 chars.

## File Map

- Create: `governance/acceptance_guard.py`,
  `tests/test_governance_acceptance_guard.py`.
- Modify: `profiles/team-exp.yaml`, `governance/ops.py`,
  `governance/runner.py`, `governance/console_model.py`,
  `governance/task_bridge.py`, `README.md`, `Makefile`.
- Tests: `tests/test_governance_profile.py`, `tests/test_governance_ops.py`,
  `tests/test_governance_runner.py`, `tests/test_governance_console_model.py`,
  `tests/test_governance_task_bridge.py`.

---

### Task 1: Profile team-exp — acceptance node, second decomposition upstream

**Files:**
- Modify: `profiles/team-exp.yaml`
- Test: `tests/test_governance_profile.py`

**Interfaces:**
- Produces: node `acceptance` (owner_role qa, template acceptance.md,
  upstream `[requirements, behaviour-spec]`),
  `decomposition.upstream: [design, acceptance]` — read by preflight
  (Task 5/7) and real-steward test.

- [ ] **Step 1: Failing tests**

Real-steward test (`graph.topo_order()`), new expected order:

```python
    assert graph.topo_order() == [
        "charter", "requirements", "behaviour-spec", "design",
        "acceptance", "decomposition", "tasks",
    ]
```

(If steward places acceptance topologically before design — both are valid,
there are no edges between them: then the assert is on the set and the order of PAIRS
(design < decomposition, acceptance < decomposition); record
the actual steward output in the report.)

yaml test (`test_team_exp_profile_has_design_node` and the neighboring
decomposition test) — add/replace:

```python
    assert nodes["acceptance"]["owner_role"] == "qa"
    assert nodes["acceptance"]["upstream"] == ["requirements", "behaviour-spec"]
    assert nodes["decomposition"]["upstream"] == ["design", "acceptance"]
```

(The existing assert `nodes["decomposition"]["upstream"] == ["design"]`
IS REPLACED.)

- [ ] **Step 2: Run — FAIL.**

Run: `uv run --frozen --group governance python -m pytest tests/test_governance_profile.py -q; echo RC=$?`

- [ ] **Step 3: Edit `profiles/team-exp.yaml`**

Between design and decomposition:

```yaml
  - id: acceptance
    template: acceptance.md
    owner_role: qa
    upstream: [requirements, behaviour-spec]
```

In the decomposition node: `upstream: [design, acceptance]`; narrow the
deviation comment to "compile (decomposition→maestro, tasks→spec-runner
at steward) not implemented — Mode-2 lane" (spec §2/§8, acceptance no longer
trimmed). Also update the HEADER comment of the profile (top of file) —
after the edit it must not assert a trimmed composition that contradicts the
actual state (minor from round 1: re-read the header and align with the
6-node reality).

- [ ] **Step 4: Run — PASS; full suite** (PIPELINE_KEYS consistency check
  does not redden — profile is not read by pipeline lists).

- [ ] **Step 5: Commit**

```bash
git add profiles/team-exp.yaml tests/test_governance_profile.py
git commit -m "feat(profile): acceptance node (qa), second upstream for decomposition"
```

---

### Task 2: Authoring DSL — acceptance + two-pin decomposition

**Files:**
- Modify: `governance/ops.py`
- Test: `tests/test_governance_ops.py`

**Interfaces:**
- Produces: key `"acceptance"` in `_AUTHOR_FILENAMES`/`_AUTHOR_DSL`;
  updated `_AUTHOR_DSL["decomposition"]` (traces_to
  `[design, acceptance]`, two pins).

- [ ] **Step 1: Failing tests**

```python
def test_author_dsl_covers_acceptance() -> None:
    from governance.ops import _AUTHOR_DSL, _AUTHOR_FILENAMES

    assert _AUTHOR_FILENAMES["acceptance"] == "25-acceptance.md"
    dsl = _AUTHOR_DSL["acceptance"]
    for token in (
        "spec_stage: acceptance", "owner_role: qa",
        "traces_to: [requirements, behaviour-spec]",
        "#### AC-NN:", "verification: test|manual|metric",
        "traces:", "scenarios:",
        "Must-требований во входном наборе нет",  # verbatim protocol string
    ):
        assert token in dsl


def test_decomposition_dsl_carries_acceptance_pin() -> None:
    from governance.ops import _AUTHOR_DSL

    dsl = _AUTHOR_DSL["decomposition"]
    assert "traces_to: [design, acceptance]" in dsl
    assert "<hash25>" in dsl
    assert "25-acceptance.md" in dsl
```

The existing `test_author_dsl_covers_decomposition` (minor from plan round 2:
token substring `"traces_to: [design]"` in its list will no longer
match) — update the token to `"traces_to: [design, acceptance]"`.

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Entries**

`_AUTHOR_FILENAMES`: `"acceptance": "25-acceptance.md",`.
`_AUTHOR_DSL["acceptance"]` (verbatim, canon from design entry):

```python
    "acceptance": (
        "YAML frontmatter (required): spec_stage: acceptance, "
        "status: draft, owner_role: qa, traces_to: [requirements, "
        "behaviour-spec], upstream_hashes: {requirements: \"<hash10>\", "
        "behaviour-spec: \"<hash15>\"} where <hash10> and <hash15> are "
        "the outputs of `git hash-object <bundle_dir>/10-requirements.md` "
        "and `git hash-object <bundle_dir>/15-behaviour-spec.md`. "
        "The document MUST contain these sections: Acceptance Criteria, "
        "Coverage Invariants, Acceptance Threshold, Out of Scope. Acceptance "
        "Criteria: every criterion is a heading exactly `#### AC-NN: "
        "<title> · verification: test|manual|metric` followed by "
        "metadata lines `traces: [FR-…|NFR-…]` (>=1, ids from "
        "10-requirements.md, both classes are legal) and `scenarios: "
        "[BEH-…]` (REQUIRED for verification: test — the criterion is "
        "proven by those green scenarios; optional otherwise), then a "
        "prose paragraph naming the observable sign of fulfilment. "
        "verification: manual — the prose MUST name what a human "
        "observes; verification: metric — the prose MUST name the "
        "SOURCE of the number (artifact or named constant), never "
        "hard-code the number in the criterion. Every Must-priority "
        "requirement (FR and NFR alike) MUST be covered by at least one "
        "AC; Should and below are at qa's discretion. If the input set "
        "of Must requirements is empty, the document MUST instead carry "
        "the exact line `Must-требований во входном наборе нет` (kept verbatim — protocol string not translated). "
        "Acceptance Threshold: which ACs must hold before the workstream is "
        "declared delivered (default: all with verification: test; "
        "manual/metric — by enumeration). Out of Scope: what is "
        "deliberately not an acceptance criterion. Forbidden: do not "
        "migrate the charter's AC numbering (this node is the single "
        "source of acceptance, authored fresh from requirements/"
        "behaviour); do not invent FR/NFR/BEH ids; do not restate "
        "requirements as criteria without an observable sign."
    ),
```

`_AUTHOR_DSL["requirements"]` — ADDITIONAL edit (major from round 1
plan review: the current contract requires `**Priority**` only for FR —
the Must-coverage gate would stop a conformant bundle after six paid
calls): extend the NFR fragment with a mandatory priority line —
`Non-functional requirements use `#### NFR-NN: <title>` followed by the
same `**Priority**: Must` (or Should) line` (take the exact old wording
from ops.py:~196 and replace with the full fragment). Test:

```python
def test_requirements_dsl_mandates_priority_for_nfr() -> None:
    from governance.ops import _AUTHOR_DSL

    dsl = _AUTHOR_DSL["requirements"]
    nfr_part = dsl.split("NFR-NN")[1]
    assert "**Priority**" in nfr_part
```

`_AUTHOR_DSL["decomposition"]` — edit the existing entry: replace the fragment
`traces_to: [design], upstream_hashes: {design: \"<hash20>\"} where
<hash20> is the output of ...20-design.md` with the two-pin form
(design-entry canon with two hashes):

```
traces_to: [design, acceptance], upstream_hashes: {design: "<hash20>",
acceptance: "<hash25>"} where <hash20> and <hash25> are the outputs of
`git hash-object <bundle_dir>/20-design.md` and
`git hash-object <bundle_dir>/25-acceptance.md`
```

(Take the exact old wording from the file; replace with the full fragment,
not word by word.)

- [ ] **Step 4: Run — PASS; full suite.**

- [ ] **Step 5: Commit**

```bash
git add governance/ops.py tests/test_governance_ops.py
git commit -m "feat(ops): authoring DSL for acceptance + two-pin decomposition"
```

---

### Task 3: acceptance_guard — AC grammar parser

**Files:**
- Create: `governance/acceptance_guard.py`
- Test: `tests/test_governance_acceptance_guard.py` (create)

**Interfaces:**
- Produces (consumed by Task 4/6/8):
  - `@dataclass(frozen=True) AcCriterion: ac_id: str; title: str;
    verification: str; traces: tuple[str, ...]; scenarios: tuple[str, ...]`
  - `parse_ac_criteria(text: str) -> tuple[list[AcCriterion], list[str]]`
    — (criteria, form findings).

- [ ] **Step 1: Failing tests** (new file; canon —
  tests/test_governance_decomposition_guard.py, strings only):

```python
"""Unit tests for governance.acceptance_guard: AC parser and Must coverage.
No git/FS — strings only."""

from __future__ import annotations

from governance.acceptance_guard import AcCriterion, parse_ac_criteria

AC_OK = (
    "#### AC-01: Run as first action · verification: test\n"
    "traces: [FR-01, NFR-01]\n"
    "scenarios: [BEH-01]\n"
    "Observable sign: live run before paid call.\n"
    "\n"
    "#### AC-02: Manual console check · verification: manual\n"
    "traces: [FR-02]\n"
    "Operator sees verify stage in status.\n"
)


def test_parse_two_criteria() -> None:
    crits, findings = parse_ac_criteria(AC_OK)
    assert findings == []
    assert [c.ac_id for c in crits] == ["AC-01", "AC-02"]
    assert crits[0] == AcCriterion(
        ac_id="AC-01", title="Run as first action",
        verification="test", traces=("FR-01", "NFR-01"),
        scenarios=("BEH-01",),
    )
    assert crits[1].scenarios == ()


def test_near_miss_heading_is_a_finding() -> None:
    bad = "#### AC-03 Without colon · verification: test\n"
    crits, findings = parse_ac_criteria(bad)
    assert crits == []
    assert any("AC-03" in f and "grammar" in f for f in findings)


def test_unknown_suffix_form_is_a_finding() -> None:
    bad = AC_OK + "\n#### AC-02X: Garbage suffix · verification: test\n"
    _crits, findings = parse_ac_criteria(bad)
    assert any("AC-02X" in f for f in findings)


def test_duplicate_ac_id_is_a_finding() -> None:
    dup = AC_OK + (
        "\n#### AC-01: Duplicate · verification: manual\ntraces: [FR-01]\n"
    )
    _crits, findings = parse_ac_criteria(dup)
    assert any("AC-01" in f and "times" in f for f in findings)


def test_test_verification_requires_scenarios() -> None:
    bad = (
        "#### AC-05: Test without scenarios · verification: test\n"
        "traces: [FR-01]\n"
    )
    _crits, findings = parse_ac_criteria(bad)
    assert any("AC-05" in f and "scenarios" in f for f in findings)


def test_empty_traces_is_a_finding() -> None:
    bad = (
        "#### AC-06: Without traces · verification: manual\n"
        "traces: []\n"
    )
    _crits, findings = parse_ac_criteria(bad)
    assert any("AC-06" in f and "traces" in f for f in findings)


def test_block_ends_at_next_section() -> None:
    text = (
        "#### AC-01: Lone · verification: manual\n"
        "traces: [FR-01]\n"
        "\n## Acceptance Threshold\n\nscenarios: [BEH-99]\n"
    )
    crits, findings = parse_ac_criteria(text)
    assert findings == []
    assert crits[0].scenarios == ()
```

- [ ] **Step 2: Run — FAIL** (module missing).

- [ ] **Step 3: Module**

```python
"""Acceptance node guard: AC grammar and Must-requirements coverage (spec
2026-09-07-acceptance-node §3). Pure functions over strings — no
git/FS/steward; consumers — S4 gate (runner) and bridge (task_bridge).
Canon — governance/design_guard.py and governance/decomposition_guard.py."""

from __future__ import annotations

import re
from dataclasses import dataclass

_AC_HEAD_RE = re.compile(
    r"^####\s+(AC-\d+[a-z]?):\s*(.+?)\s*·\s*verification:\s*"
    r"(test|manual|metric)\s*$",
    re.M,
)
# NEAR catches any AC-like heading (lessons PR #145/#148): unknown
# id/string form — a form finding, not silence.
_AC_NEAR_RE = re.compile(r"^####\s+(AC-[^\s:]*)", re.M)
_SECTION_RE = re.compile(r"^#{1,3}\s", re.M)

#: Verbatim declaration of an empty Must set (spec §3).
EMPTY_MUST_DECLARATION = "Must-требований во входном наборе нет"


def _list_field(block: str, name: str) -> tuple[str, ...] | None:
    m = re.search(rf"^{name}:\s*\[([^\]]*)\]\s*$", block, re.M)
    if m is None:
        return None
    inner = m.group(1).strip()
    if not inner:
        return ()
    return tuple(part.strip() for part in inner.split(","))


@dataclass(frozen=True)
class AcCriterion:
    """One acceptance criterion (heading #### AC-NN)."""

    ac_id: str
    title: str
    verification: str
    traces: tuple[str, ...]
    scenarios: tuple[str, ...]


def parse_ac_criteria(text: str) -> tuple[list[AcCriterion], list[str]]:
    """AC grammar → (criteria, form findings).

    Form findings: near-miss heading, duplicate AC-id, empty/missing
    traces, `verification: test` without non-empty scenarios. Criterion block
    is bounded by the next AC-heading OR a level 1–3 section (lesson
    PR #145 — document tail is not read as metadata of the last AC).
    """
    findings: list[str] = []
    strict = {m.start() for m in _AC_HEAD_RE.finditer(text)}
    for near in _AC_NEAR_RE.finditer(text):
        if near.start() not in strict:
            findings.append(
                f"{near.group(1)}: heading does not conform to the AC machine "
                "grammar (`#### AC-NN: <title> · verification: "
                "test|manual|metric`)")
            )
    matches = list(_AC_HEAD_RE.finditer(text))
    seen: dict[str, int] = {}
    crits: list[AcCriterion] = []
    for idx, m in enumerate(matches):
        ac_id = m.group(1)
        seen[ac_id] = seen.get(ac_id, 0) + 1
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        block = text[m.end() : end]
        section = _SECTION_RE.search(block)
        if section is not None:
            block = block[: section.start()]
        traces = _list_field(block, "traces")
        scenarios = _list_field(block, "scenarios") or ()
        if not traces:
            findings.append(
                f"{ac_id}: traces line is absent or empty (every "
                "criterion must cover at least one requirement)"
            )
        if m.group(3) == "test" and not scenarios:
            findings.append(
                f"{ac_id}: verification: test without non-empty scenarios — "
                "test criterion must name its scenarios"
            )
        crits.append(AcCriterion(
            ac_id=ac_id, title=m.group(2), verification=m.group(3),
            traces=traces or (), scenarios=scenarios,
        ))
    for ac_id, count in seen.items():
        if count > 1:
            findings.append(
                f"{ac_id}: declared {count} times (expected exactly one)"
            )
    return crits, findings
```

- [ ] **Step 4: Run — PASS.**

- [ ] **Step 5: Commit**

```bash
git add governance/acceptance_guard.py tests/test_governance_acceptance_guard.py
git commit -m "feat(acceptance_guard): AC grammar parser with form findings"
```

---

### Task 4: acceptance_guard — Must-requirements coverage

**Files:**
- Modify: `governance/acceptance_guard.py`
- Test: `tests/test_governance_acceptance_guard.py`

**Interfaces:**
- Consumes: `parse_ac_criteria` (Task 3).
- Produces: `coverage_findings(req_text: str, beh_text: str,
  acc_text: str) -> list[str]` — single entry point for S4 (Task 6); includes
  form findings from parser. Internal: `_parse_requirements(req_text) ->
  tuple[dict[str, str], list[str]]` (id → priority, reliability
  findings), `_parse_beh_ids(beh_text) -> set[str]`.

- [ ] **Step 1: Failing tests**

```python
REQ = (
    "#### FR-01: First\n**Priority**: Must\ntext\n\n"
    "#### FR-02: Second\n**Priority**: Should\ntext\n\n"
    "#### NFR-01: Budget\n**Priority**: Must\ntext\n"
)
BEH = "#### BEH-01: One\ntext\n\n#### BEH-02: Two\ntext\n"


def test_clean_coverage() -> None:
    from governance.acceptance_guard import coverage_findings
    acc = (
        "#### AC-01: Feature · verification: test\n"
        "traces: [FR-01]\nscenarios: [BEH-01]\nprose\n\n"
        "#### AC-02: Budget · verification: metric\n"
        "traces: [NFR-01]\nnumber source — measurement artifact\n"
    )
    assert coverage_findings(REQ, BEH, acc) == []


def test_uncovered_must_fr_and_nfr_are_findings() -> None:
    from governance.acceptance_guard import coverage_findings
    acc = (
        "#### AC-01: Only FR · verification: test\n"
        "traces: [FR-01]\nscenarios: [BEH-01]\n"
    )
    findings = coverage_findings(REQ, BEH, acc)
    assert any("NFR-01" in f and "not covered" in f for f in findings)
    assert not any("FR-02" in f for f in findings)  # Should — not a finding


def test_unknown_references_are_findings() -> None:
    from governance.acceptance_guard import coverage_findings
    acc = (
        "#### AC-01: Broken references · verification: test\n"
        "traces: [FR-01, FR-99]\nscenarios: [BEH-01, BEH-99]\n"
    )
    findings = coverage_findings(REQ, BEH, acc)
    assert any("FR-99" in f for f in findings)
    assert any("BEH-99" in f for f in findings)


def test_near_miss_requirement_priority_is_a_finding() -> None:
    from governance.acceptance_guard import coverage_findings
    req = "#### FR-01: Without priority\nprose without Priority line\n"
    acc = "#### AC-01: X · verification: manual\ntraces: [FR-01]\n"
    findings = coverage_findings(req, BEH, acc)
    assert any(
        "FR-01" in f and "unreliable" in f for f in findings
    )


def test_empty_must_set_needs_declaration() -> None:
    from governance.acceptance_guard import coverage_findings
    req = "#### FR-01: Only Should\n**Priority**: Should\ntext\n"
    acc_without = (
        "#### AC-01: X · verification: manual\ntraces: [FR-01]\n"
    )
    assert any(
        "declarat" in f for f in coverage_findings(req, BEH, acc_without)
    )
    acc_with = acc_without + "\nMust-требований во входном наборе нет\n"
    assert coverage_findings(req, BEH, acc_with) == []
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation** (add to acceptance_guard.py):

```python
_REQ_HEAD_RE = re.compile(r"^####\s+((?:FR|NFR)-\d+[a-z]?):", re.M)
_REQ_NEAR_RE = re.compile(r"^####\s+((?:FR|NFR)-[^\s:]*)", re.M)
_PRIORITY_RE = re.compile(r"^\*\*Priority\*\*:\s*(\S+)", re.M)
_BEH_ID_RE = re.compile(r"^####\s+(BEH-\d+[a-z]?):", re.M)


def _parse_requirements(req_text: str) -> tuple[dict[str, str], list[str]]:
    """id → priority by strict grammar; reliability findings.

    Near-miss FR/NFR heading and heading without a recognized
    `**Priority**: …` line — findings "input set unreliable" (canon
    design_guard, major of spec review round 2): a grammar miss must
    not silently shrink the Must set.
    """
    findings: list[str] = []
    strict = {m.start() for m in _REQ_HEAD_RE.finditer(req_text)}
    for near in _REQ_NEAR_RE.finditer(req_text):
        if near.start() not in strict:
            findings.append(
                f"{near.group(1)}: requirements heading does not conform to "
                "machine grammar — input set unreliable"
            )
    heads = list(_REQ_HEAD_RE.finditer(req_text))
    priorities: dict[str, str] = {}
    for idx, m in enumerate(heads):
        end = heads[idx + 1].start() if idx + 1 < len(heads) else len(req_text)
        block = req_text[m.end() : end]
        pr = _PRIORITY_RE.search(block)
        if pr is None:
            findings.append(
                f"{m.group(1)}: **Priority**: line not recognized — "
                "input set unreliable"
            )
            continue
        priorities[m.group(1)] = pr.group(1)
    return priorities, findings


def _parse_beh_ids(beh_text: str) -> set[str]:
    return {m.group(1) for m in _BEH_ID_RE.finditer(beh_text)}


def coverage_findings(
    req_text: str, beh_text: str, acc_text: str
) -> list[str]:
    """Spec §3 invariants: Must-coverage FR/NFR + reference integrity.

    Findings accumulate (gate shows all at once); empty list —
    coverage is valid.
    """
    crits, findings = parse_ac_criteria(acc_text)
    priorities, req_findings = _parse_requirements(req_text)
    findings += req_findings
    beh_ids = _parse_beh_ids(beh_text)

    for c in crits:
        for ref in c.traces:
            if ref not in priorities:
                findings.append(
                    f"{c.ac_id}: reference to non-existing requirement {ref}"
                )
        for beh in c.scenarios:
            if beh not in beh_ids:
                findings.append(
                    f"{c.ac_id}: scenario {beh} absent from behaviour-spec"
                )

    covered: set[str] = set()
    for c in crits:
        covered.update(c.traces)
    must = [rid for rid, pr in priorities.items() if pr == "Must"]
    if not must:
        if EMPTY_MUST_DECLARATION not in acc_text:
            findings.append(
                "acceptance: Must-requirements set is empty, but "
                f"the declaration line \"{EMPTY_MUST_DECLARATION}\" is absent"
            )
        return findings
    for rid in must:
        if rid not in covered:
            findings.append(
                f"{rid}: Must-requirement not covered by any AC"
            )
    return findings
```

- [ ] **Step 4: Run — PASS; full suite; ruff on own files.**

- [ ] **Step 5: Commit**

```bash
git add governance/acceptance_guard.py tests/test_governance_acceptance_guard.py
git commit -m "feat(acceptance_guard): Must-coverage FR/NFR, input set reliability"
```

---

### Task 5: runner — authoring step, console, preflight, test infrastructure

**Files:**
- Modify: `governance/runner.py`, `governance/console_model.py`
- Test: `tests/test_governance_runner.py`,
  `tests/test_governance_console_model.py`

**Interfaces:**
- Consumes: kind `"acceptance"` in ops (Task 2).
- Produces: step `("author-acceptance", "acceptance", "25-acceptance.md")`
  BETWEEN author-design and author-decomposition.

- [ ] **Step 1: Failing tests**

```python
def test_author_steps_include_acceptance_between_design_and_decomposition() -> None:
    keys = [k for k, _, _ in runner._AUTHOR_STEPS]
    assert keys.index("author-design") < keys.index("author-acceptance")
    assert keys.index("author-acceptance") < keys.index("author-decomposition")
```

The bidirectional console test will redden itself when editing `_AUTHOR_STEPS`
without `PIPELINE_KEYS`. Preflight (following Task 5 canon from decomposition plan):

```python
def test_start_stops_preflight_when_target_profile_lacks_acceptance(
    tmp_path: Path, runs_root, monkeypatch,
) -> None:
    """target with 5-node profile (design+decomposition present, acceptance
    absent) ⇒ stopped_preflight BEFORE any authoring call."""
    ops = FakeOps(facts=GREEN_PR_FACTS)
    kwargs = _start_kwargs(tmp_path, "r-preflight-no-acc", ops)
    _write_five_node_profile(Path(kwargs["target_dir"]))  # helper: copy
    # _write_four_node_profile + decomposition node (upstream [design]),
    # WITHOUT acceptance

    state = runner.start(**kwargs)

    assert state.status == "stopped_preflight"
    assert ops.authored == []
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Edits**

`runner.py`: `_AUTHOR_STEPS` — insert
`("author-acceptance", "acceptance", "25-acceptance.md")` between design and
decomposition; preflight tuple `("design", "decomposition")` (line
~741) → `("design", "acceptance", "decomposition")`.
`console_model.py`: `PIPELINE_KEYS` — insert `"author-acceptance"`
between `"author-design"` and `"author-decomposition"`.

Test infrastructure IN THIS SAME task (lesson from decomposition plan round 2 —
otherwise the entire runner suite fails with KeyError):

- `FakeOps.author` — kind `"acceptance"` writes valid 25-acceptance.md:
  frontmatter with TWO correct pins (blob hashes of actual
  10-requirements.md and 15-behaviour-spec.md from fixture — design pattern) and
  body: one `#### AC-01: … · verification: manual` with `traces:` to
  an actual Must-FR in the fixture (see `_DEFAULT_REQUIREMENTS_BODY`; if
  no Must-requirements in fixture — declaration line
  `Must-требований во входном наборе нет` (verbatim) + AC with traces to existing
  FR) + all 4 required sections — valid ahead of time for Task 6 guards.
- kind `"decomposition"` in FakeOps — UPDATE: frontmatter now
  `traces_to: [design, acceptance]` with two pins (design + acceptance
  from actual fixture files).
- `_dt_smoke_decomposition_body`/`_DtSmokeOps` (fixtures for end-to-end
  decomposition smoke tests, minor from plan round 2: own kind decomposition,
  shared FakeOps does not cover them) — same two-pin frontmatter, plus
  kind `"acceptance"` in `_DtSmokeOps` with valid 25-acceptance.md.
- `_repin_bundle` — extend: repin design, THEN acceptance
  (requirements+behaviour), THEN decomposition (design+acceptance) —
  topological order.
- `_write_five_node_profile` — new helper;
  `test_start_preflight_silent_on_five_node_profile` → rename/
  update to actual 6-node profile.
- Exact `ops.authored == [...]` lists — add `"acceptance"` at its position.

- [ ] **Step 4: Run — PASS (full suite; S4 acceptance guards not yet
  introduced — Task 6, fixtures ready ahead of time).**

- [ ] **Step 5: Commit**

```bash
git add governance/runner.py governance/console_model.py \
  tests/test_governance_runner.py tests/test_governance_console_model.py
git commit -m "feat(runner): author-acceptance step + three-node preflight + console"
```

---

### Task 6: runner — S4 acceptance guards

**Files:**
- Modify: `governance/runner.py`
- Test: `tests/test_governance_runner.py`

**Interfaces:**
- Consumes: `acceptance_guard.coverage_findings` (Task 4).
- Produces: findings `GC-COMPLETENESS(acceptance)`, `GC-UNPINNED/GC-STALE`
  for three new edges, `GC-DSL-EMPTY` for 25-acceptance.md,
  `GC-AC-COVERAGE: <finding>` — all stop S4.

- [ ] **Step 1: Failing tests** (mirrors of decomposition guards, canon —
  `_decomposition_*` tests nearby):

```python
def test_gate_stops_when_acceptance_missing_from_bundle(...)
    # ⇒ stopped_gate, "GC-COMPLETENESS(acceptance)"
def test_gate_acceptance_unpinned_requirements_edge_stops(...)
def test_gate_acceptance_stale_behaviour_pin_stops(...)
def test_gate_acceptance_undeclared_edge_stops(...)
def test_gate_decomposition_acceptance_edge_unpinned_stops(...)
    # edge 30-decomposition.md → acceptance: pin removed ⇒ GC-UNPINNED
def test_gate_acceptance_dsl_empty_stops(...)
    # file without `#### AC-` AND without declaration line ⇒ GC-DSL-EMPTY
def test_gate_acceptance_dsl_declaration_line_passes_dsl_empty(...)
    # file with ONLY the declaration line (+AC not required) does NOT stop
    # on DSL-EMPTY (minor from spec review round 3)
def test_gate_ac_coverage_finding_stops(...)
    # valid DSL, uncovered Must-FR ⇒ stopped_gate with "GC-AC-COVERAGE"
```

(Full bodies — copies of neighboring tests with file/node substituted; asserts on
SPECIFIC finding text. The consistency test
`test_gate_edges_derived_from_bundle_dag` will redden — edges in
_GATE_EDGES come here, in _BUNDLE_DAG — Task 7: mark
`@pytest.mark.xfail(reason="DAG edges come in Task 7", strict=True)`,
Task 7 removes the mark.)

- [ ] **Step 2: Run — FAIL on new tests.**

- [ ] **Step 3: Edits**

`_GATE_EDGES` — three new edges INSERTED in `_BUNDLE_DAG` traversal order
(consistency test compares tuples BY EQUALITY —
appending to the end would leave it red, minor from round 1): two
acceptance edges — AFTER design edges and BEFORE `("30-decomposition.md",
"design", …)`; decomposition→acceptance edge — immediately AFTER
decomposition→design:

```python
    ("25-acceptance.md", "requirements", "10-requirements.md", True),
    ("25-acceptance.md", "behaviour-spec", "15-behaviour-spec.md", True),
    # (the existing decomposition→design edge remains between them)
    ("30-decomposition.md", "acceptance", "25-acceptance.md", True),
```

GC-COMPLETENESS loop node_paths += `("acceptance", "25-acceptance.md")`
(between design and decomposition). DSL-EMPTY tuple += entry:

```python
        (
            "25-acceptance.md",
            r"^####\s+AC-\d+[a-z]?:|^Must-требований во входном наборе нет",
            "acceptance criteria",
            "#### AC-NN: <title> · verification: test|manual|metric",
        ),
```

Guard GC-AC-COVERAGE — after GC-DT-GRAPH, same pattern (existence
of both inputs + acceptance explicit):

```python
    acc_path = node_paths["acceptance"]
    if req_path.exists() and beh_path.exists() and acc_path.exists():
        ac_cov = [
            f"error GC-AC-COVERAGE: {finding}"
            for finding in acceptance_guard.coverage_findings(
                req_path.read_text(encoding="utf-8"),
                beh_path.read_text(encoding="utf-8"),
                acc_path.read_text(encoding="utf-8"),
            )
        ]
        if ac_cov:
            (run_dir(state.run_id) / "gate-findings.txt").write_text(
                "\n".join(ac_cov) + "\n", encoding="utf-8"
            )
            state.status = "stopped_gate"
            save(state)
            return False
```

Import `acceptance_guard` alongside neighbors. Update comment above `_GATE_EDGES`
("required-edges three") to: required — all design/acceptance/
decomposition edges (six).

- [ ] **Step 4: Run — PASS (except strict-xfail).**

- [ ] **Step 5: Commit**

```bash
git add governance/runner.py tests/test_governance_runner.py
git commit -m "feat(runner): S4 acceptance guards — three edges, completeness, DSL, Must-coverage"
```

---

### Task 7: task_bridge — DAG, second decomposition pin, --legacy-bundle=3|4|5

**Files:**
- Modify: `governance/task_bridge.py`, `Makefile`, `README.md`
- Test: `tests/test_governance_task_bridge.py`,
  `tests/test_governance_runner.py` (remove xfail + derived required)

**Interfaces:**
- Consumes: current `_BUNDLE_DAG`/`_dag_for(3|4)`/DT branching
  `legacy_bundle is None` (lines 804/838), deliver-preflight
  `("design", "decomposition")` (line 789).
- Produces: 6-node `_BUNDLE_DAG`; `_BUNDLE_DAG_LEGACY5` (separate
  tuple); `_dag_for` with 3|4|5; DT branching by DAG composition. Task 8
  consumes the full DAG.

- [ ] **Step 1: Failing tests**

```python
def test_bundle_dag_has_acceptance_and_two_pin_decomposition() -> None:
    from governance import task_bridge as tb
    assert ("25-acceptance.md", ("requirements", "behaviour-spec")) in tb._BUNDLE_DAG
    assert tb._BUNDLE_DAG[-1] == ("30-decomposition.md", ("design", "acceptance"))
    assert tb._ANCHOR_NODE_ID == "decomposition"


def test_dag_for_5_is_the_old_five_node_variant_not_a_slice() -> None:
    from governance.task_bridge import _dag_for
    dag5 = _dag_for(5)
    assert [f for f, _ in dag5] == [
        "00-charter.md", "10-requirements.md", "15-behaviour-spec.md",
        "20-design.md", "30-decomposition.md",
    ]
    # decomposition resolved BEFORE the acceptance era pins only design
    assert dag5[-1] == ("30-decomposition.md", ("design",))


def test_legacy_5_exact_composition() -> None:
    # directory 00/10/15/20/30: legacy=5 stamps; legacy=4 ⇒
    # RuntimeError (composition); None ⇒ RuntimeError transition mode
    # (text mentions: 25-acceptance.md and --legacy-bundle=5); 6-node
    # directory with legacy=5 ⇒ RuntimeError
    ...


def test_legacy_5_goes_dt_path_with_graph_validation(...)
    # major from spec review round 1: 5-node bundle with invalid DT graph
    # ⇒ RuntimeError from graph_findings (NOT silent legacy render);
    # valid ⇒ tasks-spec with DT provenance and Mode: verify_first at
    # verify-DT — render_tasks_dt, not render_tasks
    ...
```

(Full bodies of composition/DT tests — following existing legacy
tests; 3|4-tests themselves don't change, BUT migration of the existing suite
IS MANDATORY and is part of this step — major from plan review round 1:

- constant `ACCEPTANCE_MD` (valid 25-acceptance.md: two correct pins,
  AC-01 with traces to a Must-requirement in fixture or declaration line) and
  its placement in `_target(tmp_path)` — otherwise ALL full-DAG tests deliver/
  stamp/conform fail on `_check_bundle_composition`;
- asserts for committed-paths in deliver-tests += `25-acceptance.md`;
- `test_bundle_dag_terminates_at_decomposition` — assert form of
  terminal node to `("design", "acceptance")` (replacement, test from
  Step 1 of this Task duplicates it — merge);
- `test_dag_for_invalid_value_raises` and
  `test_legacy_flag_rejects_out_of_range_value` — value outside the NEW
  range (6 instead of 5), failure coverage preserved; in the first also
  `match="3 or 4"` → update to new ValueError text (dictionary 3|4|5);
- two deliver-tests with INLINE bundle inside `_LateOps.checkout_and_pull`
  (`test_deliver_reads_bundle_only_after_base_checkout` and
  `test_deliver_reads_design_only_after_base_checkout`) — add
  25-acceptance.md to their inline composition (minor from plan round 2: _target
  does not cover them);
- full DAG coverage stays on the full path — do NOT add `legacy_bundle=5`
  to existing tests (this would silently route the live check
  of two-pin decomposition/acceptance stamp to the legacy path).)

- [ ] **Step 2: Run — FAIL; remove strict-xfail from Task 6 and update
  derived required in test_gate_edges_derived_from_bundle_dag:**
  `_node_id(fname) in {"design", "decomposition", "acceptance"}`.

- [ ] **Step 3: Edits**

`_BUNDLE_DAG`: insert `("25-acceptance.md", ("requirements",
"behaviour-spec"))` before decomposition; decomposition node →
`("30-decomposition.md", ("design", "acceptance"))` (two-pin stamp
mechanic already exists — design). Separate variant (NOT a slice — major from
spec review round 1; composition `00/10/15/20/30`, decomposition of the old era
pins only design):

```python
_BUNDLE_DAG_LEGACY5: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("00-charter.md", ()),
    ("10-requirements.md", ("charter",)),
    ("15-behaviour-spec.md", ("requirements",)),
    ("20-design.md", ("requirements", "behaviour-spec")),
    ("30-decomposition.md", ("design",)),
)
```

`_dag_for`: `5 → _BUNDLE_DAG_LEGACY5`; `3|4 → _BUNDLE_DAG[:n]` (prefix of
new DAG up to design matches the old one); ValueError text
and docstring — dictionary 3|4|5. CLI: `choices=(3, 4, 5)`.

DT branching in deliver (lines 804 and 838): `legacy_bundle is None` →
`any(_node_id(fname) == "decomposition" for fname, _ in dag)` (canon —
design_text branching at line 831). Deliver-preflight (line 789):
`("design", "decomposition")` → `("design", "acceptance",
"decomposition")` (nodes checked against active dag — mechanic already
filters).

Operator texts — SIX places (minor from spec review round 3): RuntimeError text
`_check_bundle_composition`, ValueError `_dag_for`, help
`--legacy-bundle` CLI, `make help` Makefile, PR body `deliver_conform`,
README table — everywhere dictionary `3|4|5` with exact composition of each.

- [ ] **Step 4: Run — PASS; full suite without xfail.**

- [ ] **Step 5: Commit**

```bash
git add governance/task_bridge.py tests/test_governance_task_bridge.py \
  tests/test_governance_runner.py Makefile README.md
git commit -m "feat(task_bridge): acceptance node in DAG; --legacy-bundle=3|4|5; DT path by DAG composition"
```

---

### Task 8: task_bridge — AC reference section in tasks-spec

**Files:**
- Modify: `governance/task_bridge.py`
- Test: `tests/test_governance_task_bridge.py`

**Interfaces:**
- Consumes: `acceptance_guard.parse_ac_criteria` (Task 3); full DAG
  (Task 7); `_render_resolutions_section` (insertion point — immediately after).
- Produces: `_render_acceptance_section(acceptance_text: str) ->
  list[str]` — rendered in deliver on DAGs that carry acceptance
  (full DAG); no section on legacy paths.

- [ ] **Step 1: Failing tests**

```python
def test_acceptance_section_lists_criteria() -> None:
    from governance.task_bridge import _render_acceptance_section
    acc = (
        "#### AC-01: Run first · verification: test\n"
        "traces: [FR-01]\nscenarios: [BEH-01]\nprose\n\n"
        "#### AC-02: Budget · verification: metric\n"
        "traces: [NFR-01]\nprose\n"
    )
    lines = _render_acceptance_section(acc)
    joined = "\n".join(lines)
    assert "Acceptance Criteria (acceptance level)" in joined
    assert "- **AC-01** (test): Run first" in joined
    assert "- **AC-02** (metric): Budget" in joined


def test_acceptance_section_empty_input_renders_nothing() -> None:
    from governance.task_bridge import _render_acceptance_section
    assert _render_acceptance_section("") == []


def test_deliver_full_dag_embeds_acceptance_section(...)
    # deliver on 6-node bundle: tasks-spec contains AC section;
    # deliver with --legacy-bundle=5 does NOT contain it
    ...
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

```python
def _render_acceptance_section(acceptance_text: str) -> list[str]:
    """Reference section "Acceptance Criteria" of tasks-spec from AC-DSL.

    Only id, verification and title — full criterion text lives in
    25-acceptance.md of the bundle (spec §4); a task implementer only needs
    to know WHAT will be accepted. Empty input — no section.
    """
    crits, _findings = acceptance_guard.parse_ac_criteria(acceptance_text)
    if not crits:
        return []
    lines = ["## Acceptance Criteria (acceptance level)", ""]
    lines += [
        f"- **{c.ac_id}** ({c.verification}): {c.title}" for c in crits
    ]
    lines.append("")
    return lines
```

In `deliver`: acceptance_text is read from 25-acceptance.md ONLY when
the acceptance node is in the active dag (canon design_text; legacy — ""), section
is inserted after `_render_resolutions_section` in render_tasks_dt
(parameter `acceptance_text: str = ""` following design_text pattern).

- [ ] **Step 4: Run — PASS; full suite.**

- [ ] **Step 5: Commit**

```bash
git add governance/task_bridge.py tests/test_governance_task_bridge.py
git commit -m "feat(task_bridge): AC reference section in tasks-spec"
```

---

### Task 9: End-to-end smoke of 6-node chain + docs

**Files:**
- Modify: `tests/test_governance_runner.py`, `README.md`

**Interfaces:**
- Consumes: all of the above; pattern — `test_design_node_end_to_end_smoke` and
  6-node analogue of decomposition smoke.

- [ ] **Step 1: Smoke test**: FakeOps run start→completed on 6-node
  profile (charter→requirements→behaviour→design→acceptance→
  decomposition) + deliver → tasks-spec: asserts on traces_to
  [decomposition], AC section, DT tasks. Negative control: Must-FR
  without coverage ⇒ stopped_gate with GC-AC-COVERAGE.

- [ ] **Step 2: Run — PASS on first try** (failure = seam found,
  fix by substance, do not weaken asserts).

- [ ] **Step 3: Docs**: README — `governance/acceptance_guard.py` in module
  list; line about 6-node chain.

- [ ] **Step 4: Full suite + ruff on own files; explicit RC.**

- [ ] **Step 5: Commit**

```bash
git add tests/test_governance_runner.py README.md
git commit -m "test: end-to-end smoke of 6-node pipeline; docs: acceptance_guard"
```

---

## Self-Review (completed while writing)

1. **Spec coverage:** §2 profile — T1; §3 grammar/invariants — T3/T4;
   §4 table: profiles T1, runner T5/T6, ops T2 (including two-pin
   decomposition — minor from spec round 1), console T5, guard T3/T4,
   task_bridge T7/T8 (DT path by DAG composition — major from round 1; six
   operator texts — minor from round 3), transition mode T7; §5 tests
   distributed 1:1 (including DSL-EMPTY with declaration — minor from round 3;
   NFR-coverage and near-miss/empty set — major from round 2); §6 AC section —
   T8; smoke — T9.
2. **Placeholders:** "..." — only where the plan names a neighboring pattern and
   requires a copy with substitution; formulas/regexes/finding texts are verbatim.
3. **Type consistency:** `parse_ac_criteria -> tuple[list[AcCriterion],
   list[str]]` (T3/T4/T8); `coverage_findings(req, beh, acc)` (T4/T6);
   `_render_acceptance_section -> list[str]` (T8/T9); `_dag_for(5)` →
   `_BUNDLE_DAG_LEGACY5` (T7); derived required
   `{design, decomposition, acceptance}` (T6→T7).
