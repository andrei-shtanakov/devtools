# Decomposition Node of the Pipeline — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fifth node `decomposition` (owner tech-lead) in the behaviour pipeline:
DT-grammar of tasks with implement/verify types and a dependency graph, graph
invariant gate, task_bridge as a translator of the resolved decomposition.

**Architecture:** Mirror of the design-node mechanics (spec 1, merged #142,
implementation #145): authoring step in `_AUTHOR_STEPS`, data-driven edge in
`_GATE_EDGES`, pure module guard `decomposition_guard.py` (DT parser +
graph invariants, reused by S4 and the bridge), node in `_BUNDLE_DAG`
(anchor derived from DAG automatically). tasks-spec generation transitions from
BEH-grouping to "1 DT = 1 task"; `--legacy-bundle` generalized bool →
`3|4` with an exact bundle composition check.

**Tech Stack:** Python stdlib (following governance/ canon — no steward import in
runner, no pydantic), pytest, FakeOps fixtures.

**Spec:** `docs/superpowers/specs/2026-09-05-decomposition-node-conveyor-design.md`
(merged PR #144). The plan argues from it; conflicts are resolved in favor of the spec.

## Global Constraints

- Bundle file — exactly `30-decomposition.md`; frontmatter:
  `spec_stage: decomposition`, `status: draft`, `owner_role: tech-lead`,
  `traces_to: [design]`, `upstream_hashes: {design: "<blob 20-design.md>"}`.
- DT heading — exactly `#### DT-NN: <name> · type: implement|verify ·
  owner: <role>`; metadata lines `scenarios:`/`depends_on:`/
  `delivered_by:`/`parallel_group:` (spec §3).
- `runner.py` does NOT import steward and does NOT import task_bridge; guards —
  pure functions over strings (design_guard canon).
- verify-DT before delivery of spec-runner#367 ⇒ fail-closed refusal from bridge with
  text about the blocker (issue OPEN at plan time); implement path is fully functional.
- `--legacy-bundle` accepts VALUE 3|4; flag without value ⇒ parser refusal;
  check of exact actual bundle composition (declared 3 — exactly 00/10/15 present;
  declared 4 — exactly +20; otherwise ⇒ refusal). "By longest existing" is prohibited.
- `profiles/` — authority-root (ADR-ECO-004 I2): this plan's PR is merged by a human.
- ruff — only on own modified files (unpinned uvx-ruff corrupts others;
  spec 1 SDD-ledger ruling). Tests:
  `uv run --frozen --group governance python -m pytest tests/ -q` with explicit
  exit code check (not via pipe).
- Lesson from PR #145 (major): entity block in the parser is bounded by the NEXT
  section of level 1–3, not only the next heading of the same entity;
  near-miss headings and duplicate ids — findings from day one, not silence.
- Line length 88; type hints; docstrings on public.

## File map

- Create: `governance/decomposition_guard.py` — DT parser + graph invariants
  (pure functions; THE ONLY new unit).
- Modify: `profiles/team-exp.yaml` (+node), `governance/ops.py` (DSL),
  `governance/runner.py` (step, preflight, S4), `governance/console_model.py`
  (PIPELINE_KEYS), `governance/task_bridge.py` (DAG, legacy=3|4, DT-generation),
  `TODO.md` (blocker checkbox), `README.md`/`Makefile` (docs).
- Tests: `tests/test_governance_decomposition_guard.py` (create),
  `tests/test_governance_profile.py`, `tests/test_governance_runner.py`,
  `tests/test_governance_console_model.py`, `tests/test_governance_task_bridge.py`.

Machine interpretation of the invariant "summary tasks behind group tails" (spec §3 gives
no "summary task" marker — we lock in the DERIVABLE condition, verifiable mechanically;
major of round 4): a task is considered a "summary" if it depends on members of TWO OR
MORE foreign groups — it merges them. Only for such a task the rule applies: for EACH
merged group G its `depends_on` must include ALL sinks of G (DT tasks of group G that
nobody within G depends on) — otherwise the merge starts before G's tail. A point edge
to ONE foreign group (implement→implement "I only need the parser") — is legitimate and
requires no extra edges: §3 prohibits exactly artificial serialization, and enforcing it
via gate would mean mechanically reproducing the motivating defect of §1 (linear Depends
on through independent halves, spec-runner#343 review). KNOWN COST of the heuristic
(minor of round 5, intentionally recorded): a task with two POINT edges into two different
groups by the "≥2 groups" threshold reads as a summary and gets the requirement for all
sinks of both groups — the imposed edge in that case is the cost of the absent explicit
summary task marker in the §3 grammar. Removing the cost —
a marker in the grammar (e.g., `type: summary`) — a spec extension,
owner's decision; the question is noted in the PR description of the plan. IMPORTANT (major
of terminal plan review): `solo` — is NOT a common group name, but a flag
"task on its own"; each solo-task forms its OWN single group (key `solo:<dt_id>`),
otherwise two independent solo-tasks would read as one branch and the sinks rule
would give unsatisfiable findings (dependency on a foreign solo would require a
dependency on ALL solos — up to a cycle). Second exception (minor of round 2, spec §3
names verify→delivered_by as an independent legitimate kind of cross-group edge):
edges covered by `delivered_by` of the same task are EXCLUDED from the sinks check —
verify follows its verified task pointwise; requiring all sinks of a foreign group from
it would impose artificial serialization that §3 explicitly prohibits.

---

### Task 1: team-exp profile + cross-repo blocker checkbox

**Files:**
- Modify: `profiles/team-exp.yaml`
- Modify: `TODO.md`
- Test: `tests/test_governance_profile.py`

**Interfaces:**
- Produces: node `decomposition` in the profile (id, template, owner_role
  tech-lead, upstream `[design]`), `tasks.upstream: [decomposition]` —
  read later by preflight (Task 5) and the real steward test.

- [ ] **Step 1: Red test — profile carries decomposition, tasks intercepted**

In `tests/test_governance_profile.py` in the existing real-steward test
(`load_profile(Path("profiles/team-exp.yaml"), …)`) add/replace asserts:

Real-steward test uses only `graph.topo_order()` (no access to node attributes
— minor plan review: node API in tree tests is NOT used, don't invent it):

```python
    assert graph.topo_order() == [
        "charter", "requirements", "behaviour-spec", "design",
        "decomposition", "tasks",
    ]
```

Node attributes are verified where they are now (`yaml.safe_load` test
`test_team_exp_profile_has_design_node` in the same file) — extend it:

```python
    assert nodes["decomposition"]["owner_role"] == "tech-lead"
    assert nodes["decomposition"]["upstream"] == ["design"]
    assert nodes["tasks"]["upstream"] == ["decomposition"]
```

The existing assert `nodes["tasks"]["upstream"] == ["design"]` in this
test is REPLACED with `["decomposition"]` (minor plan review — otherwise
undeclared red).

- [ ] **Step 2: Run — FAIL** (node not in YAML).

Run: `uv run --frozen --group governance python -m pytest tests/test_governance_profile.py -q; echo RC=$?`

- [ ] **Step 3: Edit `profiles/team-exp.yaml`**

After the design node, before tasks:

```yaml
  - id: decomposition
    template: decomposition.md
    owner_role: tech-lead
    # steward form: upstream: [design, acceptance]; acceptance trimmed
    # (coming in spec 4). compile: decomposition→maestro/project.yaml NOT
    # implemented (our Mode-2 lane) — deliberate deviation, spec §2/§8.
    upstream: [design]
```

and in the tasks node: `upstream: [decomposition]` (intercept from design;
remove the spec 1 comment line "temporary design").

- [ ] **Step 4: Run — PASS.** Full set too
  (`pytest tests/ -q; echo RC=$?`) — PIPELINE_KEYS check must NOT go red
  (profile is not read by pipeline lists).

- [ ] **Step 5: Waiting checkbox in TODO.md** (spec §7a — created at
  implementation start):

```markdown
- [ ] verify-DT in decomposition bridge enabled after delivery of verify-first @id:decomposition-verify-first-unblock @owner:github:andrei-shtanakov @blocked_by:spec-runner#367
```

(Major of round 3: tags — ONLY inline on the `- [ ]` line (TODO.md rule
"parser parses the item strictly line-by-line and does not see continuations");
identifier — `@id:` tag, not a `slug:` string. Tag on a continuation would give
DT-TAG-ON-CONTINUATION + PF-ID-MISSING, and the spec-runner#367 reference would
not reach the issue-graph — PF-BLOCKER-STALE would never fire.)

- [ ] **Step 6: Commit**

```bash
git add profiles/team-exp.yaml TODO.md tests/test_governance_profile.py
git commit -m "feat(profile): decomposition node (tech-lead, upstream design), tasks intercepted"
```

---

### Task 2: Authoring DSL for decomposition (ops.py)

**Files:**
- Modify: `governance/ops.py` (dicts `_AUTHOR_FILENAMES`, `_AUTHOR_DSL`)
- Test: `tests/test_governance_ops.py`

**Interfaces:**
- Consumes: dicts `_AUTHOR_FILENAMES`/`_AUTHOR_DSL` (entry format — same as
  `"design"` there).
- Produces: key `"decomposition"` in both; Task 5 references kind
  `"decomposition"` in `_AUTHOR_STEPS`.

- [ ] **Step 1: Red test**

```python
def test_author_dsl_covers_decomposition() -> None:
    from governance.ops import _AUTHOR_DSL, _AUTHOR_FILENAMES

    assert _AUTHOR_FILENAMES["decomposition"] == "30-decomposition.md"
    dsl = _AUTHOR_DSL["decomposition"]
    for token in (
        "spec_stage: decomposition", "owner_role: tech-lead",
        "traces_to: [design]", "#### DT-NN:", "type: implement|verify",
        "scenarios:", "depends_on:", "delivered_by:", "parallel_group:",
    ):
        assert token in dsl
```

- [ ] **Step 2: Run — FAIL** (KeyError).

- [ ] **Step 3: Entries in dicts**

`_AUTHOR_FILENAMES`: `"decomposition": "30-decomposition.md",`.
`_AUTHOR_DSL` (following the design entry pattern; prompt text — verbatim):

```python
    "decomposition": (
        "YAML frontmatter (required): spec_stage: decomposition, "
        "status: draft, owner_role: tech-lead, traces_to: [design], "
        "upstream_hashes: {design: \"<hash20>\"} where <hash20> is the "
        "output of `git hash-object <bundle_dir>/20-design.md`. "
        "The document MUST contain these sections: Tasks, Graph Invariants, "
        "Order and Parallelism, Out of Scope. Tasks: every task "
        "is a heading exactly `#### DT-NN: <title> · type: "
        "implement|verify · owner: <role>` followed by metadata lines "
        "`scenarios: [BEH-…]` (>=1, BEH ids from 15-behaviour-spec.md), "
        "`depends_on: [DT-…]` (may be empty list; these edges are the "
        "single source of truth for ordering), `delivered_by: [DT-…]` "
        "(REQUIRED for type: verify, FORBIDDEN for type: implement), "
        "`parallel_group: <name|solo>`, then a prose paragraph (subject, "
        "boundaries). Every BEH-* of the bundle MUST be covered by "
        "exactly one DT (no gaps, no duplicates). delivered_by MUST be a "
        "subset of the transitive closure of depends_on. checked_by "
        "target files of different DTs MUST NOT intersect (single owner "
        "per test file). The graph MUST be acyclic; do NOT add an "
        "artificial linear chain — only real dependencies. Only a task "
        "that depends on members of TWO OR MORE other parallel_groups "
        "(it merges them) MUST depend on ALL sink tasks of EACH such "
        "group; a point edge into a single foreign group is legitimate "
        "and requires no extra edges. Order and Parallelism: which groups may "
        "run concurrently (operator documentation). Out of Scope: what is "
        "deliberately not decomposed. Forbidden: do not invent BEH ids; "
        "do not reopen design decisions; do not write implementation "
        "code."
    ),
```

- [ ] **Step 4: Run — PASS.**

- [ ] **Step 5: Commit**

```bash
git add governance/ops.py tests/test_governance_ops.py
git commit -m "feat(ops): decomposition authoring DSL — DT grammar"
```

---

### Task 3: decomposition_guard — DT grammar parser

**Files:**
- Create: `governance/decomposition_guard.py`
- Test: `tests/test_governance_decomposition_guard.py` (create)

**Interfaces:**
- Produces (Tasks 4, 6, 8 consume):
  - `@dataclass(frozen=True) DtTask: dt_id: str; title: str; type: str;
    owner: str; scenarios: tuple[str, ...]; depends_on: tuple[str, ...];
    delivered_by: tuple[str, ...]; parallel_group: str`
  - `parse_dt_tasks(text: str) -> tuple[list[DtTask], list[str]]` —
    (tasks, findings of the form: near-miss heading, duplicate DT-id, missing
    required metadata line, scenarios empty, invalid type).

- [ ] **Step 1: Red tests** (new file; canon —
  `tests/test_governance_design_guard.py`: strings only):

```python
"""Unit tests for governance.decomposition_guard: DT parser and graph
invariants. No git/FS — strings only."""

from __future__ import annotations

from governance.decomposition_guard import DtTask, parse_dt_tasks

DT_OK = (
    "#### DT-01: Parser · type: implement · owner: dev\n"
    "scenarios: [BEH-01, BEH-02]\n"
    "depends_on: []\n"
    "parallel_group: core\n"
    "Subject prose.\n"
    "\n"
    "#### DT-02: Parser check · type: verify · owner: qa\n"
    "scenarios: [BEH-03]\n"
    "depends_on: [DT-01]\n"
    "delivered_by: [DT-01]\n"
    "parallel_group: core\n"
    "Prose.\n"
)


def test_parse_two_tasks() -> None:
    tasks, findings = parse_dt_tasks(DT_OK)
    assert findings == []
    assert [t.dt_id for t in tasks] == ["DT-01", "DT-02"]
    assert tasks[0] == DtTask(
        dt_id="DT-01", title="Parser", type="implement", owner="dev",
        scenarios=("BEH-01", "BEH-02"), depends_on=(),
        delivered_by=(), parallel_group="core",
    )
    assert tasks[1].delivered_by == ("DT-01",)


def test_near_miss_heading_is_a_finding() -> None:
    """Lesson from PR #145 minors: a DT-like heading that misses the strict
    grammar is a finding, not a silent exclusion."""
    bad = "#### DT-03 Parser · type: implement · owner: dev\n"  # no colon
    tasks, findings = parse_dt_tasks(bad)
    assert tasks == []
    assert any("DT-03" in f and "grammar" in f for f in findings)


def test_duplicate_dt_id_is_a_finding() -> None:
    dup = DT_OK + "\n#### DT-01: Duplicate · type: implement · owner: dev\n" \
        "scenarios: [BEH-04]\ndepends_on: []\nparallel_group: solo\n"
    _tasks, findings = parse_dt_tasks(dup)
    assert any("DT-01" in f and "times" in f for f in findings)


def test_missing_scenarios_is_a_finding() -> None:
    bad = (
        "#### DT-05: Empty · type: implement · owner: dev\n"
        "depends_on: []\nparallel_group: solo\n"
    )
    _tasks, findings = parse_dt_tasks(bad)
    assert any("DT-05" in f and "scenarios" in f for f in findings)


def test_block_ends_at_next_section() -> None:
    """Lesson from PR #145 major: a DT block ends at the next level 1–3 section
    — metadata of another section is not read as one's own."""
    text = (
        "#### DT-01: Lone · type: implement · owner: dev\n"
        "scenarios: [BEH-01]\ndepends_on: []\nparallel_group: solo\n"
        "\n## Graph Invariants\n\nparallel_group: garbage\n"
    )
    tasks, findings = parse_dt_tasks(text)
    assert findings == []
    assert tasks[0].parallel_group == "solo"
```

- [ ] **Step 2: Run — FAIL** (module missing).

- [ ] **Step 3: Module**

```python
"""Decomposition node guard: DT grammar and graph invariants (spec
2026-09-05-decomposition-node §3). Pure functions over strings — no
git/FS/steward; reused by S4 gate (runner) and bridge
(task_bridge). Module canon — governance/design_guard.py."""

from __future__ import annotations

import re
from dataclasses import dataclass

_DT_HEAD_RE = re.compile(
    r"^####\s+(DT-\d+):\s*(.+?)\s*·\s*type:\s*(implement|verify)"
    r"\s*·\s*owner:\s*(\S+)\s*$",
    re.M,
)
# near-miss: starts like a DT heading but did not pass strict grammar
_DT_NEAR_RE = re.compile(r"^####\s+(DT-\d+)\b.*$", re.M)
_SECTION_RE = re.compile(r"^#{1,3}\s", re.M)


def _list_field(block: str, name: str) -> tuple[str, ...] | None:
    m = re.search(rf"^{name}:\s*\[([^\]]*)\]\s*$", block, re.M)
    if m is None:
        return None
    inner = m.group(1).strip()
    if not inner:
        return ()
    return tuple(part.strip() for part in inner.split(","))


@dataclass(frozen=True)
class DtTask:
    """One decomposition node task (heading #### DT-NN)."""

    dt_id: str
    title: str
    type: str
    owner: str
    scenarios: tuple[str, ...]
    depends_on: tuple[str, ...]
    delivered_by: tuple[str, ...]
    parallel_group: str


def parse_dt_tasks(text: str) -> tuple[list[DtTask], list[str]]:
    """DT grammar → (tasks, form findings).

    Form findings (not graph — graph in graph_findings): near-miss
    heading, duplicate DT-id, missing scenarios/depends_on/
    parallel_group, empty scenarios. Task block is bounded by the next
    DT-heading OR the next level 1–3 section (lesson from PR #145 major
    — document tail is not read as metadata of the last task).
    """
    findings: list[str] = []
    strict = {m.start() for m in _DT_HEAD_RE.finditer(text)}
    for near in _DT_NEAR_RE.finditer(text):
        if near.start() not in strict:
            findings.append(
                f"{near.group(1)}: heading does not conform to the DT machine "
                "grammar (`#### DT-NN: <title> · type: "
                "implement|verify · owner: <role>`)"
            )
    matches = list(_DT_HEAD_RE.finditer(text))
    seen: dict[str, int] = {}
    tasks: list[DtTask] = []
    for idx, m in enumerate(matches):
        dt_id = m.group(1)
        seen[dt_id] = seen.get(dt_id, 0) + 1
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        block = text[m.end() : end]
        section = _SECTION_RE.search(block)
        if section is not None:
            block = block[: section.start()]
        scenarios = _list_field(block, "scenarios")
        depends_on = _list_field(block, "depends_on")
        delivered_by = _list_field(block, "delivered_by") or ()
        group_m = re.search(r"^parallel_group:\s*(\S+)\s*$", block, re.M)
        if scenarios is None or not scenarios:
            findings.append(f"{dt_id}: scenarios line is absent or empty")
        if depends_on is None:
            findings.append(f"{dt_id}: depends_on line is absent")
        if group_m is None:
            findings.append(f"{dt_id}: parallel_group line is absent")
        tasks.append(DtTask(
            dt_id=dt_id, title=m.group(2), type=m.group(3),
            owner=m.group(4), scenarios=scenarios or (),
            depends_on=depends_on or (), delivered_by=delivered_by,
            parallel_group=group_m.group(1) if group_m else "",
        ))
    for dt_id, count in seen.items():
        if count > 1:
            findings.append(
                f"{dt_id}: declared {count} times (expected exactly one)"
            )
    return tasks, findings
```

- [ ] **Step 4: Run — PASS.**

- [ ] **Step 5: Commit**

```bash
git add governance/decomposition_guard.py tests/test_governance_decomposition_guard.py
git commit -m "feat(decomposition_guard): DT grammar parser with form findings"
```

---

### Task 4: decomposition_guard — graph invariants

**Files:**
- Modify: `governance/decomposition_guard.py`
- Test: `tests/test_governance_decomposition_guard.py`

**Interfaces:**
- Consumes: `parse_dt_tasks` (Task 3).
- Produces: `graph_findings(behaviour_text: str, decomposition_text: str)
  -> list[str]` — SINGLE entry point for S4 (Task 6) and bridge (Task 8);
  includes form findings from parse_dt_tasks. Internal BEH parser
  `_parse_beh_bindings(text) -> dict[str, tuple[str | None, str | None]]`
  (beh_id → (target_file, kind); target — file, `::selector` dropped).

- [ ] **Step 1: Red tests** (behaviour-text fixture — mini-DSL as in
  `tests/test_governance_task_bridge.py`; binding is exactly the same grammar
  `**checked_by** … kind: … target: …`):

```python
BEH = (
    "#### BEH-01: One\n**checked_by** `kind: integration` "
    "`target: tests/test_a.py::test_one`\n\n"
    "#### BEH-02: Two\n**checked_by** `kind: integration` "
    "`target: tests/test_a.py::test_two`\n\n"
    "#### BEH-03: Three\n**checked_by** `kind: e2e` "
    "`target: tests/test_b.py::test_three`\n"
)


def test_clean_graph_no_findings() -> None:
    from governance.decomposition_guard import graph_findings
    dt = (
        "#### DT-01: A · type: implement · owner: dev\n"
        "scenarios: [BEH-01, BEH-02]\ndepends_on: []\n"
        "parallel_group: core\n\n"
        "#### DT-02: B · type: implement · owner: dev\n"
        "scenarios: [BEH-03]\ndepends_on: []\nparallel_group: side\n"
    )
    assert graph_findings(BEH, dt) == []


def test_uncovered_and_double_covered_beh() -> None:
    from governance.decomposition_guard import graph_findings
    dt = (
        "#### DT-01: A · type: implement · owner: dev\n"
        "scenarios: [BEH-01, BEH-03]\ndepends_on: []\n"
        "parallel_group: core\n\n"
        "#### DT-02: B · type: implement · owner: dev\n"
        "scenarios: [BEH-03]\ndepends_on: []\nparallel_group: side\n"
    )
    findings = graph_findings(BEH, dt)
    assert any("BEH-02" in f and "not covered" in f for f in findings)
    assert any("BEH-03" in f and "twice" in f for f in findings)


def test_cycle_is_a_finding() -> None:
    from governance.decomposition_guard import graph_findings
    dt = (
        "#### DT-01: A · type: implement · owner: dev\n"
        "scenarios: [BEH-01, BEH-02]\ndepends_on: [DT-02]\n"
        "parallel_group: core\n\n"
        "#### DT-02: B · type: implement · owner: dev\n"
        "scenarios: [BEH-03]\ndepends_on: [DT-01]\nparallel_group: core\n"
    )
    assert any("cycle" in f for f in graph_findings(BEH, dt))


def test_verify_requires_delivered_by_and_closure() -> None:
    from governance.decomposition_guard import graph_findings
    # verify without delivered_by
    dt1 = (
        "#### DT-01: A · type: implement · owner: dev\n"
        "scenarios: [BEH-01, BEH-02]\ndepends_on: []\n"
        "parallel_group: core\n\n"
        "#### DT-02: V · type: verify · owner: qa\n"
        "scenarios: [BEH-03]\ndepends_on: [DT-01]\nparallel_group: core\n"
    )
    assert any(
        "DT-02" in f and "delivered_by" in f for f in graph_findings(BEH, dt1)
    )
    # delivered_by outside transitive closure of depends_on
    dt2 = dt1.replace(
        "depends_on: [DT-01]\nparallel_group: core\n",
        "depends_on: []\ndelivered_by: [DT-01]\nparallel_group: core\n",
    )
    assert any(
        "DT-02" in f and "closure" in f for f in graph_findings(BEH, dt2)
    )


def test_delivered_by_forbidden_for_implement() -> None:
    from governance.decomposition_guard import graph_findings
    dt = (
        "#### DT-01: A · type: implement · owner: dev\n"
        "scenarios: [BEH-01, BEH-02, BEH-03]\ndepends_on: []\n"
        "delivered_by: [DT-01]\nparallel_group: core\n"
    )
    assert any(
        "DT-01" in f and "forbidden" in f for f in graph_findings(BEH, dt)
    )


def test_single_owner_of_test_file() -> None:
    from governance.decomposition_guard import graph_findings
    # BEH-01 and BEH-02 live in the same tests/test_a.py but in different DT
    dt = (
        "#### DT-01: A · type: implement · owner: dev\n"
        "scenarios: [BEH-01, BEH-03]\ndepends_on: []\n"
        "parallel_group: core\n\n"
        "#### DT-02: B · type: implement · owner: dev\n"
        "scenarios: [BEH-02]\ndepends_on: []\nparallel_group: side\n"
    )
    assert any(
        "tests/test_a.py" in f and "single-owner" in f
        for f in graph_findings(BEH, dt)
    )


def test_unknown_references_are_findings() -> None:
    from governance.decomposition_guard import graph_findings
    dt = (
        "#### DT-01: A · type: implement · owner: dev\n"
        "scenarios: [BEH-01, BEH-02, BEH-03, BEH-99]\n"
        "depends_on: [DT-77]\nparallel_group: core\n"
    )
    findings = graph_findings(BEH, dt)
    assert any("BEH-99" in f for f in findings)
    assert any("DT-77" in f for f in findings)


def test_solo_tasks_are_independent_singleton_groups() -> None:
    """Major review finding (2 rounds): two solo-DT — not one shared group;
    an edge into one of them does not require a dependency on the other. The fixture
    distributes DT across DIFFERENT checked_by files (BEH-01+BEH-02 live in
    tests/test_a.py and therefore must be in ONE DT — otherwise the test
    would have gone red on its own single-owner invariant, round 2)."""
    from governance.decomposition_guard import graph_findings
    beh4 = BEH + (
        "\n#### BEH-04: Four\n**checked_by** `kind: e2e` "
        "`target: tests/test_c.py::test_four`\n"
    )
    dt = (
        "#### DT-01: S1 · type: implement · owner: dev\n"
        "scenarios: [BEH-01, BEH-02]\ndepends_on: []\n"
        "parallel_group: solo\n\n"
        "#### DT-02: Core · type: implement · owner: dev\n"
        "scenarios: [BEH-03]\ndepends_on: [DT-01]\nparallel_group: core\n\n"
        "#### DT-03: S2 · type: implement · owner: dev\n"
        "scenarios: [BEH-04]\ndepends_on: [DT-02]\nparallel_group: solo\n"
    )
    assert graph_findings(beh4, dt) == []


def test_delivered_by_edge_exempt_from_sinks_rule() -> None:
    """Round 2 minor: verify with depends_on=[DT-01] and delivered_by=[DT-01]
    into an external group with two sinks — NOT a sinks finding."""
    from governance.decomposition_guard import graph_findings
    beh4 = BEH + (
        "\n#### BEH-04: Four\n**checked_by** `kind: e2e` "
        "`target: tests/test_c.py::test_four`\n"
    )
    dt = (
        "#### DT-01: A1 · type: implement · owner: dev\n"
        "scenarios: [BEH-01, BEH-02]\ndepends_on: []\n"
        "parallel_group: core\n\n"
        "#### DT-02: A2 · type: implement · owner: dev\n"
        "scenarios: [BEH-03]\ndepends_on: []\nparallel_group: core\n\n"
        "#### DT-03: V · type: verify · owner: qa\n"
        "scenarios: [BEH-04]\ndepends_on: [DT-01]\n"
        "delivered_by: [DT-01]\nparallel_group: qa\n"
    )
    assert not any("sinks" in f for f in graph_findings(beh4, dt))


def test_point_edge_into_single_foreign_group_is_legitimate() -> None:
    """Round 4 major: edge into ONE foreign group with two sinks — not
    a finding; requiring all sinks would impose artificial
    serialization (motivating defect §1)."""
    from governance.decomposition_guard import graph_findings
    beh4 = BEH + (
        "\n#### BEH-04: Four\n**checked_by** `kind: e2e` "
        "`target: tests/test_c.py::test_four`\n"
    )
    dt = (
        "#### DT-01: Parser · type: implement · owner: dev\n"
        "scenarios: [BEH-01, BEH-02]\ndepends_on: []\n"
        "parallel_group: core\n\n"
        "#### DT-02: CLI · type: implement · owner: dev\n"
        "scenarios: [BEH-03]\ndepends_on: []\nparallel_group: core\n\n"
        "#### DT-03: API · type: implement · owner: dev\n"
        "scenarios: [BEH-04]\ndepends_on: [DT-01]\nparallel_group: api\n"
    )
    assert not any("sinks" in f for f in graph_findings(beh4, dt))


def test_cross_group_dependency_must_cover_all_sinks() -> None:
    """Machine rule "summaries behind group tails" (plan file map):
    an edge into a foreign group requires depending on ALL its sinks."""
    from governance.decomposition_guard import graph_findings
    beh4 = BEH + (
        "\n#### BEH-04: Four\n**checked_by** `kind: e2e` "
        "`target: tests/test_c.py::test_four`\n"
    )
    dt = (
        "#### DT-01: A1 · type: implement · owner: dev\n"
        "scenarios: [BEH-01]\ndepends_on: []\nparallel_group: core\n\n"
        "#### DT-02: A2 · type: implement · owner: dev\n"
        "scenarios: [BEH-02]\ndepends_on: []\nparallel_group: core\n\n"
        "#### DT-03: B · type: implement · owner: dev\n"
        "scenarios: [BEH-03]\ndepends_on: []\nparallel_group: side\n\n"
        # summary: depends on DT-01 (group core), but not on DT-02 —
        # the second sink of core
        "#### DT-04: Summary · type: implement · owner: dev\n"
        "scenarios: [BEH-04]\ndepends_on: [DT-01, DT-03]\n"
        "parallel_group: solo\n"
    )
    assert any(
        "DT-04" in f and "DT-02" in f for f in graph_findings(beh4, dt)
    )
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation** (add to `decomposition_guard.py`):

```python
# The same strict grammar as the bridge's _BEH_HEADER (`: <title>`
# required) — round 4 minor: a discrepancy (guard sees `#### BEH-02` without
# colon, bridge does not) would give a green gate and an empty task in
# the tasks-spec.
_BEH_HEAD_RE = re.compile(r"^####\s+(BEH-\d+):\s*\S", re.M)
_BEH_NEAR_RE = re.compile(r"^####\s+(BEH-\d+)\b", re.M)
_BEH_CHECKED_RE = re.compile(
    r"\*\*checked_by\*\*.*?`kind:\s*(\S+?)`.*?`target:\s*(\S+?)`"
)


def _parse_beh_bindings(text: str) -> dict[str, tuple[str | None, str | None]]:
    """beh_id → (checked_by target file, kind); `::selector` dropped.

    A duplicate of task_bridge._CHECKED grammar (actual bridge constant name)
    is intentional and pinned by a consistency test
    (test_beh_binding_grammar_matches_task_bridge): the guard must remain
    a clean module without importing task_bridge (design_guard canon), and
    grammar discrepancies are caught by the test, not the reviewer. Takes
    the LAST occurrence of checked_by in the block — same as the line-by-line
    bridge parse, where a new line overwrites the previous one (round 2 minor:
    "first vs last" discrepancy would skip single-owner
    for a stale target).
    """
    heads = list(_BEH_HEAD_RE.finditer(text))
    result: dict[str, tuple[str | None, str | None]] = {}
    for idx, m in enumerate(heads):
        end = heads[idx + 1].start() if idx + 1 < len(heads) else len(text)
        block = text[m.start() : end]
        checked = None
        for checked in _BEH_CHECKED_RE.finditer(block):
            pass  # last occurrence — same as bridge
        if checked is None:
            result[m.group(1)] = (None, None)
        else:
            target = checked.group(2).split("::", 1)[0]
            result[m.group(1)] = (target, checked.group(1))
    return result


def _transitive_deps(
    start: str, edges: dict[str, tuple[str, ...]]
) -> set[str]:
    seen: set[str] = set()
    stack = list(edges.get(start, ()))
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        stack.extend(edges.get(node, ()))
    return seen


def graph_findings(behaviour_text: str, decomposition_text: str) -> list[str]:
    """DT graph invariants (spec §3) + parser form findings.

    Check order is fixed, findings accumulate (gate shows all at once,
    not one by one). Empty list — graph is valid.
    """
    tasks, findings = parse_dt_tasks(decomposition_text)
    bindings = _parse_beh_bindings(behaviour_text)
    ids = {t.dt_id for t in tasks}
    edges = {t.dt_id: t.depends_on for t in tasks}

    # near-miss BEH headings in behaviour-spec — same standard as for
    # DT (Global Constraints): broken heading is a finding, not silence
    strict_beh = {m.start() for m in _BEH_HEAD_RE.finditer(behaviour_text)}
    for near in _BEH_NEAR_RE.finditer(behaviour_text):
        if near.start() not in strict_beh:
            findings.append(
                f"{near.group(1)}: behaviour-spec heading does not conform to "
                "the BEH machine grammar (`#### BEH-NN: <title>`)"
            )

    # references to non-existing
    for t in tasks:
        for ref in (*t.depends_on, *t.delivered_by):
            if ref not in ids:
                findings.append(f"{t.dt_id}: reference to non-existing {ref}")
        for beh in t.scenarios:
            if beh not in bindings:
                findings.append(
                    f"{t.dt_id}: scenario {beh} absent from behaviour-spec"
                )

    # BEH surjection without duplicates
    coverage: dict[str, list[str]] = {}
    for t in tasks:
        for beh in t.scenarios:
            coverage.setdefault(beh, []).append(t.dt_id)
    for beh in bindings:
        owners = coverage.get(beh, [])
        if not owners:
            findings.append(f"{beh}: not covered by any DT task")
        elif len(owners) > 1:
            findings.append(
                f"{beh}: covered twice or more ({', '.join(owners)})"
            )

    # single-owner test file
    file_owner: dict[str, str] = {}
    for t in tasks:
        for beh in t.scenarios:
            target, _kind = bindings.get(beh, (None, None))
            if target is None:
                continue
            prior = file_owner.get(target)
            if prior is not None and prior != t.dt_id:
                findings.append(
                    f"{target}: single-owner violated — checked_by target owned by "
                    f"{prior} and {t.dt_id}"
                )
            file_owner.setdefault(target, t.dt_id)

    # verify/implement contract delivered_by + transitive closure
    for t in tasks:
        if t.type == "verify":
            if not t.delivered_by:
                findings.append(
                    f"{t.dt_id}: type: verify without delivered_by"
                )
            else:
                closure = _transitive_deps(t.dt_id, edges)
                outside = [d for d in t.delivered_by if d not in closure]
                if outside:
                    findings.append(
                        f"{t.dt_id}: delivered_by "
                        f"({', '.join(outside)}) outside transitive "
                        "closure of depends_on"
                    )
        elif t.delivered_by:
            findings.append(
                f"{t.dt_id}: delivered_by forbidden for type: implement"
            )

    # acyclicity (DFS with colors)
    WHITE, GRAY, BLACK = 0, 1, 2
    color = dict.fromkeys(ids, WHITE)

    def _visit(node: str) -> bool:
        color[node] = GRAY
        for nxt in edges.get(node, ()):
            if nxt not in color:
                continue
            if color[nxt] == GRAY:
                return True
            if color[nxt] == WHITE and _visit(nxt):
                return True
        color[node] = BLACK
        return False

    if any(color[n] == WHITE and _visit(n) for n in sorted(ids)):
        findings.append("depends_on: graph has a cycle")

    # edges into a foreign group — from ALL its sinks
    groups: dict[str, set[str]] = {}

    def _group_key(task: DtTask) -> str:
        # solo — task on its own: its own lone group,
        # not a shared branch of all solo tasks (major review finding)
        if task.parallel_group == "solo":
            return f"solo:{task.dt_id}"
        return task.parallel_group

    for t in tasks:
        groups.setdefault(_group_key(t), set()).add(t.dt_id)
    dependents: dict[str, set[str]] = {i: set() for i in ids}
    for t in tasks:
        for dep in t.depends_on:
            if dep in dependents:
                dependents[dep].add(t.dt_id)
    for t in tasks:
        foreign = {
            dep for dep in t.depends_on
            if dep in ids
        }
        by_group: dict[str, set[str]] = {}
        own_key = _group_key(t)
        # edges justified by delivered_by are excluded from the sinks rule
        # (verify is targeted at what it checks — spec §3, round 2 minor)
        foreign -= set(t.delivered_by)
        for dep in foreign:
            dep_group = next(
                g for g, members in groups.items() if dep in members
            )
            if dep_group != own_key:
                by_group.setdefault(dep_group, set()).add(dep)
        if len(by_group) < 2:
            # point-edge into one foreign group — not a "summary" (round 4
            # major): the sinks rule applies only to a task that
            # summarizes two or more foreign groups
            continue
        for g, deps in by_group.items():
            sinks = {
                member for member in groups[g]
                if not (dependents[member] & groups[g])
            }
            missing = sinks - set(t.depends_on)
            if missing:
                findings.append(
                    f"{t.dt_id}: depends on group {g} but not all its "
                    f"sinks (missing: {', '.join(sorted(missing))})"
                )
    return findings
```

- [ ] **Step 4: BEH grammar consistency test with bridge**

```python
def test_beh_binding_grammar_matches_task_bridge() -> None:
    """The checked_by regex duplicate is pinned: both sides read one
    fixture identically — including a block with TWO checked_by lines
    (new line overwriting old: both sides must take the last one)."""
    from governance.decomposition_guard import _parse_beh_bindings
    from governance.task_bridge import parse_behaviour

    double = BEH + (
        "\n#### BEH-05: Five\n**checked_by** `kind: e2e` "
        "`target: tests/test_old.py::test_five`\n"
        "**checked_by** `kind: integration` "
        "`target: tests/test_new.py::test_five`\n"
    )
    scenarios = parse_behaviour(double)
    bindings = _parse_beh_bindings(double)
    # two-way id-set check (round 4 minor: guard must not recognize
    # headings that the bridge does not see, and vice versa)
    assert {sc.beh_id for sc in scenarios} == set(bindings)
    for sc in scenarios:
        target, kind = bindings[sc.beh_id]
        expected = (
            sc.checked_target.split("::", 1)[0]
            if sc.checked_target else None
        )
        assert target == expected
        assert kind == (sc.checked_kind if sc.checked_target else None)
```

(The bridge's public parser is `parse_behaviour` —
`governance/task_bridge.py:118`; verify attributes `checked_target`/`checked_kind`
against the actual `Scenario` shape before writing asserts.)

- [ ] **Step 5: Run — PASS; full suite; ruff on own files.**

- [ ] **Step 6: Commit**

```bash
git add governance/decomposition_guard.py tests/test_governance_decomposition_guard.py
git commit -m "feat(decomposition_guard): DT graph invariants — surjection, single-owner, verify-contract, acyclicity, group sinks"
```

---

### Task 5: runner — authoring step, console, preflight

**Files:**
- Modify: `governance/runner.py` (`_AUTHOR_STEPS`, preflight in
  `_step_authoring`)
- Modify: `governance/console_model.py` (`PIPELINE_KEYS`)
- Test: `tests/test_governance_runner.py`,
  `tests/test_governance_console_model.py`

**Interfaces:**
- Consumes: kind `"decomposition"` in `ops._AUTHOR_DSL` (Task 2);
  `target_profile_declares` (policy_sources, already exists).
- Produces: step `("author-decomposition", "decomposition",
  "30-decomposition.md")` in `_AUTHOR_STEPS` — Task 6 gates its artifact.

- [ ] **Step 1: Red tests**

```python
def test_author_steps_include_decomposition_after_design() -> None:
    keys = [k for k, _, _ in runner._AUTHOR_STEPS]
    assert keys.index("author-design") < keys.index("author-decomposition")
    assert runner._AUTHOR_STEPS[-1] == (
        "author-decomposition", "decomposition", "30-decomposition.md"
    )
```

In test_governance_console_model.py the existing bidirectional order test
(`test_pipeline_keys_cover_every_author_step_in_order`) will go red on its own when
`_AUTHOR_STEPS` is edited without editing `PIPELINE_KEYS` — run and see FAIL of both.

Preflight (reusing the Task 8 spec 1 mechanics): next to the existing
`test_start_stops_preflight_when_target_profile_lacks_design` —

```python
def test_start_stops_preflight_when_target_profile_lacks_decomposition(
    tmp_path: Path, runs_root, monkeypatch,
) -> None:
    """target with 4-node profile (design present, decomposition absent) ⇒
    stopped_preflight BEFORE any authoring call."""
    ops = FakeOps(facts=GREEN_PR_FACTS)
    kwargs = _start_kwargs(tmp_path, "r-preflight-no-decomp", ops)
    _write_four_node_profile(Path(kwargs["target_dir"]))  # helper: spec 1 profile
    # (charter..design) WITHOUT decomposition node

    state = runner.start(**kwargs)

    assert state.status == "stopped_preflight"
    assert ops.authored == []
```

(Helper `_write_four_node_profile` — copy of `_write_stale_profile` with design;
`_start_kwargs` already materializes the actual 5-node profile — after
Task 1 edit rename/update the regression `test_start_preflight_silent_on_four_node_profile`
to the current 5-node one.)

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Edits**

`runner.py`: `_AUTHOR_STEPS` += fourth row
`("author-decomposition", "decomposition", "30-decomposition.md")`.
Preflight in `_step_authoring` — generalization of a single check to a tuple
(design stays, lesson "check guards upcoming authoring" preserved):

```python
    authoring_pending = any(
        op_status(state, key) != "completed" for key, _, _ in _AUTHOR_STEPS
    )
    if authoring_pending:
        for node in ("design", "decomposition"):
            if not target_profile_declares(
                state.target_dir, state.profile, node
            ):
                print(
                    f"_step_authoring: {state.target_dir}/{state.profile} "
                    f"does not declare node {node!r} — "
                    f"{PREFLIGHT_PROCEDURE_HINT}"
                )
                state.status = "stopped_preflight"
                save(state)
                return False
```

`console_model.py`: insert `"author-decomposition"` in `PIPELINE_KEYS`
between `"author-design"` and `"commit"`.

Runner test infrastructure (minor plan review — otherwise the full suite
falls with KeyError, not asserts): `FakeOps.author` in
`tests/test_governance_runner.py` holds a dict literal kind → filename
(four keys) — add `"decomposition": "30-decomposition.md"` and
file generation with valid frontmatter (design pin — blob hash of
`20-design.md` fixture, as neighboring kinds do with their own upstreams).
Supplement the green bundle fixtures for start() tests with a valid
`30-decomposition.md` (DT covering the BEH fixture) — HERE, not in Task 6.

- [ ] **Step 4: Run — PASS (both test files + full suite).**

- [ ] **Step 5: Commit**

```bash
git add governance/runner.py governance/console_model.py \
  tests/test_governance_runner.py tests/test_governance_console_model.py
git commit -m "feat(runner): author-decomposition step + preflight for both nodes + console"
```

---

### Task 6: runner — S4 decomposition guards

**Files:**
- Modify: `governance/runner.py` (`_GATE_EDGES`, `_step_gate`)
- Test: `tests/test_governance_runner.py`

**Interfaces:**
- Consumes: `decomposition_guard.graph_findings` (Task 4); existing
  `_GATE_EDGES`-loop, DSL-EMPTY-tuple, GC-COMPLETENESS mechanics.
- Produces: findings `GC-COMPLETENESS(decomposition)`,
  `GC-UNPINNED/GC-STALE(prospective)` for decomposition→design edge,
  `GC-DSL-EMPTY(prospective)` for 30-decomposition.md,
  `GC-DT-GRAPH: <finding>` — all stop S4 (`stopped_gate`).

- [ ] **Step 1: Red tests** (following the canon of design guard tests nearby —
  `_design_pin_ops` helpers; write mirrored `_decomposition_*`):

```python
def test_gate_stops_when_decomposition_missing_from_bundle(...):
    # 5-node profile, bundle without 30-decomposition.md ⇒ stopped_gate,
    # findings contains "GC-COMPLETENESS(decomposition)"

def test_gate_decomposition_unpinned_edge_stops(...):
    # 30-decomposition.md with traces_to: [design], without pin ⇒ GC-UNPINNED

def test_gate_decomposition_stale_pin_stops(...):
    # design pin is stale ⇒ GC-STALE

def test_gate_decomposition_undeclared_design_edge_stops(...):
    # traces_to without design ⇒ GC-UNPINNED "design edge not declared"

def test_gate_decomposition_dsl_empty_stops(...):
    # file without a single `#### DT-` ⇒ GC-DSL-EMPTY with form `#### DT-NN: …`

def test_gate_dt_graph_finding_stops(...):
    # valid DSL, but BEH-02 not covered ⇒ stopped_gate,
    # findings contains "GC-DT-GRAPH" and "BEH-02"
```

(Full bodies — copy of neighboring design tests with file/node substitution;
bundle fixtures supplemented with valid 30-decomposition.md on green paths IMMEDIATELY —
all existing 4-node green-path runner-test fixtures must be supplemented with the file
and pin, otherwise they will fall on the new guards: this IS PART of this step.)

- [ ] **Step 2: Run — FAIL on new tests, record failures of old green paths
  (expected until fixture edits).**

- [ ] **Step 3: Edits**

`_GATE_EDGES` += `("30-decomposition.md", "design", "20-design.md", True)`.
GC-COMPLETENESS — generalize the design block to a loop:

```python
    node_paths: dict[str, Path] = {}
    for node, node_file in (
        ("design", "20-design.md"),
        ("decomposition", "30-decomposition.md"),
    ):
        node_paths[node] = Path(state.target_dir) / state.bundle_dir / node_file
        node_required = target_profile_declares(
            state.target_dir, state.profile, node
        )
        if node_required and not node_paths[node].exists():
            ...  # existing finding text with node/node_file substitution
```

Further in `_step_gate` the GC-DESIGN-COVERAGE guard uses `design_path` —
switch it to `node_paths["design"]` (minor plan review: removing the name
without updating the consumer would give NameError on every run); the
GC-DT-GRAPH guard (below) takes `node_paths["decomposition"]` from there too.

DSL-EMPTY tuple += entry:

```python
        (
            "30-decomposition.md",
            r"^####\s+DT-\d+:",
            "DT tasks",
            "#### DT-NN: <name> · type: implement|verify · owner: <role>",
        ),
```

Graph guard — after the GC-DESIGN-COVERAGE block, same pattern
(existence guards for both files are explicit):

```python
    beh_path = Path(state.target_dir) / state.bundle_dir / "15-behaviour-spec.md"
    decomp_path = (
        Path(state.target_dir) / state.bundle_dir / "30-decomposition.md"
    )
    if beh_path.exists() and decomp_path.exists():
        graph = [
            f"error GC-DT-GRAPH: {finding}"
            for finding in decomposition_guard.graph_findings(
                beh_path.read_text(encoding="utf-8"),
                decomp_path.read_text(encoding="utf-8"),
            )
        ]
        if graph:
            (run_dir(state.run_id) / "gate-findings.txt").write_text(
                "\n".join(graph) + "\n", encoding="utf-8"
            )
            state.status = "stopped_gate"
            save(state)
            return False
```

Import: `from governance import decomposition_guard` next to design_guard.

- [ ] **Step 4: Update green fixtures** (valid 30-decomposition.md with
  correct design pin and DT covering the BEH fixtures). Separately (minor
  of round 2): helper `tests/test_governance_runner.py::_repin_design`
  rewrites 20-design.md from current requirements/behaviour — its blob
  changes, and the design pin inside 30-decomposition.md becomes stale (GC-STALE),
  and the DT of the old fixture reference missing BEH (GC-DT-GRAPH).
  Extend the helper to repin the ENTIRE chain (rename to
  `_repin_bundle`: repin design AND regenerate/repin
  30-decomposition.md with DT coverage of the POST-edit behaviour-spec) and
  switch both resume tests that call it after behaviour-spec substitution
  to the new helper. The existing consistency test
  `test_gate_edges_derived_from_bundle_dag` will go red until Task 7
  (edge in `_GATE_EDGES` exists, in `_BUNDLE_DAG` not yet): mark it
  xfail with `@pytest.mark.xfail(reason="DAG edge comes in Task 7",
  strict=True)` AND REMOVE it in Task 7 (strict=True will remind — test
  will fail as XPASS).

- [ ] **Step 5: Run — PASS (except strict-xfail).**

- [ ] **Step 6: Commit**

```bash
git add governance/runner.py tests/test_governance_runner.py
git commit -m "feat(runner): S4 decomposition guards — edge, completeness, DSL, DT graph"
```

---

### Task 7: task_bridge — DAG + `--legacy-bundle=3|4`

**Files:**
- Modify: `governance/task_bridge.py`
- Test: `tests/test_governance_task_bridge.py`,
  `tests/test_governance_runner.py` (xfail removal + derived required +
  mirror deliver-preflight-test live THERE — minor of round 3)

**Interfaces:**
- Consumes: `_BUNDLE_DAG`/`_ANCHOR_*` (derived, not hardcoded);
  signatures `stamp_bundle_approved`/`conform_approved`/`deliver`/
  `deliver_conform` with current `legacy_bundle: bool`.
- Produces: `_BUNDLE_DAG` with fifth node (anchor automatically —
  decomposition); parameter `legacy_bundle: int | None = None` (None —
  full DAG; 3 — prefix charter..behaviour; 4 — prefix ..design) in ALL
  four functions and CLI; `_check_bundle_composition(target_dir, bundle_dir,
  dag) -> None` (RuntimeError on inexact composition). Task 8 consumes
  the full DAG.

- [ ] **Step 1: Red tests**

```python
def test_bundle_dag_terminates_at_decomposition() -> None:
    from governance import task_bridge as tb
    assert tb._BUNDLE_DAG[-1] == ("30-decomposition.md", ("design",))
    assert tb._ANCHOR_NODE_ID == "decomposition"


def test_legacy_bundle_exact_composition() -> None:
    # directory with exactly 00/10/15/20 (4 nodes):
    #   legacy_bundle=4  ⇒ stamp passes, anchor design
    #   legacy_bundle=3  ⇒ RuntimeError (composition mismatch)
    #   legacy_bundle=None ⇒ RuntimeError of transition mode with procedure
    #     (text: finish authoring 30-decomposition.md OR --legacy-bundle)
    ...


def test_legacy_flag_requires_value() -> None:
    from governance.task_bridge import main
    with pytest.raises(SystemExit):
        main(["--run-id", "r-x", "--legacy-bundle"])  # without value — refusal
```

(Full body of the composition test — following existing
`stamp_bundle_approved`/`conform_approved` legacy-path tests: they already
materialize bundles in tmp_path; rewrite them from bool to 3|4 — these
existing tests will fall on the signature change, their update is included here.)

- [ ] **Step 2: Run — FAIL; remove strict-xfail from Task 6 AND update
  derived `required` in `test_gate_edges_derived_from_bundle_dag`**
  (major plan review: the test derives the 4th element as
  `task_bridge._node_id(fname) == "design"` — for 30-decomposition.md this
  gives False against True in `_GATE_EDGES`; replace derivation with
  `task_bridge._node_id(fname) in {"design", "decomposition"}` — the
  decomposition edge is REQUIRED, the flag must not be lowered: fail-open on
  an undeclared edge).

- [ ] **Step 3: Edits**

`_BUNDLE_DAG` += `("30-decomposition.md", ("design",))` (anchor constants
will be recalculated by derivation). Replace `_BUNDLE_DAG_LEGACY`/`_LEGACY_ANCHOR_*`
with a function:

```python
def _dag_for(legacy_bundle: int | None) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """None — full DAG; 3|4 — exact prefix. Other value — ValueError."""
    if legacy_bundle is None:
        return _BUNDLE_DAG
    if legacy_bundle in (3, 4):
        return _BUNDLE_DAG[:legacy_bundle]
    raise ValueError(f"legacy_bundle: expected 3 or 4, got {legacy_bundle!r}")


def _check_bundle_composition(
    target_dir: str, bundle_dir: str,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
) -> None:
    """Declared composition must match actual EXACTLY (spec §4:
    'by longest existing' is prohibited — would paint an
    unfinished bundle green)."""
    declared = {fname for fname, _ in dag}
    known = {fname for fname, _ in _BUNDLE_DAG}
    actual = {
        p.name for p in (Path(target_dir) / bundle_dir).glob("*.md")
        if p.name in known
    }
    if actual != declared:
        raise RuntimeError(
            f"bundle composition {sorted(actual)} does not match declared "
            f"{sorted(declared)}: finish authoring missing nodes or "
            "pass --legacy-bundle=3|4 with the EXACT actual composition"
        )
```

In all four functions: parameter `legacy_bundle: int | None = None`
and `dag = _dag_for(legacy_bundle)`; anchors — `dag[-1][0]` /
`_node_id(dag[-1][0])` instead of the pair of module constants `_LEGACY_*`.
WHERE to call `_check_bundle_composition` (major plan review — PR #96 acceptance
invariant "bundle read strictly AFTER base checkout"):

- in `deliver` — AFTER `ops.is_dirty` and `ops.checkout_and_pull`, exactly
  where the bundle existence guards live now (no "first thing": before checkout
  the bundle directory may not exist, and composition would be judged against
  an arbitrary checkout state);
- in `deliver_conform` (minor of round 5: there is NO dirty guard there — its
  absence is an intentional docstring invariant — nor checkout, nor
  existence guards) — AT THE START of the function, BEFORE `ops.ensure_branch`:
  a composition refusal must not leave a created approve-branch in target;
- in `stamp_bundle_approved`/`conform_approved` — at the start of the function
  (they are called AFTER checkout — from deliver wrappers or by tests with
  materialized directory).

Profile preflight in `deliver` (MAJOR of round 2 — spec §4 requires
fail-closed decomposition preflight in start/resume/DELIVER): existing
check is hardcoded to `design` node — extend to the SET of nodes in
the active DAG:

```python
    if profile is not None:  # None-guard of existing code preserved:
        # target_profile_declares(target_dir, None, …) — TypeError, not
        # fail-closed False (minor of round 3)
        for node in ("design", "decomposition"):
            if any(
                _node_id(fname) == node for fname, _ in dag
            ) and not target_profile_declares(target_dir, profile, node):
                raise RuntimeError(...)  # existing text, node substitution
```

(node↔file mapping — existing `_node_id`; the point is —
exactly the nodes in the chosen `dag` are checked, so
`--legacy-bundle=3` does not require design, `=4` requires design but not
decomposition, full DAG requires both). Mirror test
`test_deliver_refuses_when_target_profile_lacks_decomposition` — next to
the existing design variant; the existing design-variant fixture
(bundle with only 15/20) is extended to a composition passing
`_check_bundle_composition`, IN THIS SAME step.

Boolean branches in `deliver` (minor of round 2 — `if legacy_bundle:` is true
also for int 4, which would go into the behaviour-spec-branch with a FALSE design pin =
blob of 15-behaviour-spec.md and empty design_text): rewrite BOTH branches to
DAG data — `anchor_path = base / dag[-1][0]`; existence guard and blob —
from the actual anchor `dag[-1]`; the special `if legacy_bundle:` /
`if not legacy_bundle:` branches are removed entirely.

Existing NON-legacy delivery/conform tests materialize 4-node bundles and will
fall on the composition check — their fixtures are supplemented with valid
30-decomposition.md IN THIS SAME step (at minimum:
`test_deliver_reads_bundle_only_after_base_checkout` — file added
inside its checkout_and_pull hook, `test_deliver_dirty_target_refuses`,
`test_conform_refuses_draft`; grep bundle_dir fixtures).
CLI:

```python
    parser.add_argument(
        "--legacy-bundle", type=int, choices=(3, 4), default=None,
        help="exact legacy bundle composition: 3 (up to design) or 4 (up to "
        "decomposition); no flag — full DAG; value is required",
    )
```

(`action="store_true"` removed; argparse will refuse the flag without a value itself.)

- [ ] **Step 4: Run — PASS; full suite.**

- [ ] **Step 5: Commit**

```bash
git add governance/task_bridge.py tests/test_governance_task_bridge.py \
  tests/test_governance_runner.py
git commit -m "feat(task_bridge): decomposition node in DAG; --legacy-bundle=3|4 with exact composition check"
```

---

### Task 8: task_bridge — task generation from DT grammar

**Files:**
- Modify: `governance/task_bridge.py` (`render_tasks`, `deliver`)
- Test: `tests/test_governance_task_bridge.py`

**Interfaces:**
- Consumes: `decomposition_guard.parse_dt_tasks`/`graph_findings` (Task 3/4),
  `Scenario` with `beh_id/title/checked_target/checked_kind`, full DAG (Task 7).
- Produces: `render_tasks_dt(ws_id, subject, bundle_path, scenarios,
  dt_tasks, generated_at, anchor_blob, design_text) -> str`; `deliver` on
  full DAG reads 30-decomposition.md and follows DT path; legacy paths (3|4)
  use existing `render_tasks` unchanged.

- [ ] **Step 1: Red tests**

```python
def test_render_dt_one_task_per_dt_with_bindings_and_edges() -> None:
    # DT-01 (BEH-01+BEH-02, group core), DT-02 (BEH-03, depends_on [DT-01])
    # ⇒ exactly TASK-001, TASK-002; TASK-001 checklist carries both BEH and
    # "group check: tests/test_a.py (kind: integration) green on
    # BEH-01, BEH-02"; TASK-002 carries "**Depends on:** [TASK-001]";
    # NO artificial chain: DT without depends_on gets no Depends on
    ...


def test_render_dt_frontmatter_traces_decomposition_from_birth() -> None:
    # render (not conform!) immediately writes traces_to: [decomposition] and
    # upstream_hashes: {decomposition: "<blob 30-decomposition.md>"}
    ...


def test_verify_dt_fails_closed_until_spec_runner_367() -> None:
    # DT with type: verify ⇒ deliver/render_tasks_dt raises RuntimeError,
    # text contains: "verify-first", "spec-runner#367", "@blocked_by"
    ...


def test_dt_path_skips_merge_featureless(...) -> None:
    # two DT with checked_by targets in the same file are NOT merged by bridge —
    # such input must be rejected by graph_findings BEFORE render
    # (deliver calls graph_findings and raises RuntimeError with the list)
    ...
```

(Full bodies — following neighboring render_tasks tests: build
scenarios fixture via existing behaviour-text parser, DT-text —
as a literal; asserts — on result substrings.)

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

`render_tasks_dt` — new function next to `render_tasks` (legacy render is NOT
touched — `--legacy-bundle` paths use it):

```python
def render_tasks_dt(
    ws_id: str,
    subject: str,
    bundle_path: str,
    scenarios: list[Scenario],
    dt_tasks: list[decomposition_guard.DtTask],
    generated_at: str,
    anchor_blob: str,
    design_text: str = "",
) -> str:
    """tasks.md from resolved decomposition: 1 DT = 1 task.

    Bridge is a TRANSLATOR (spec §1): task composition, types and edges are resolved
    by the tech-lead node and verified by the gate; here only BEH →
    checked_by join and depends_on → Depends on translation.
    _merge_featureless_by_target_file heuristic is NOT applied on this path —
    its invariant moved to the gate (single-owner, GC-DT-GRAPH).
    """
    verify_dts = [t.dt_id for t in dt_tasks if t.type == "verify"]
    if verify_dts:
        raise RuntimeError(
            f"verify-DT ({', '.join(verify_dts)}) require verify-first mode "
            "spec-runner#367 — not yet delivered "
            "(@blocked_by:spec-runner#367, checkbox in TODO.md devtools); "
            "implement-DT work fully"
        )
    by_beh = {sc.beh_id: sc for sc in scenarios}
    number = {t.dt_id: idx for idx, t in enumerate(dt_tasks, start=1)}
    # file header — same as in render_tasks (frontmatter with
    # traces_to: [decomposition] and anchor_blob pin; extract shared
    # header-helper to avoid duplicating literal strings)
    lines = _render_header(ws_id, subject, generated_at, anchor_blob,
                           anchor_node_id="decomposition")
    lines += _render_resolutions_section(design_text)
    for t in dt_tasks:
        group = [by_beh[b] for b in t.scenarios if b in by_beh]
        beh_ids = [g.beh_id for g in group]
        bindings: list[str] = []
        for g in group:
            if g.checked_target:
                pair = f"{g.checked_target} (kind: {g.checked_kind})"
                if pair not in bindings:
                    bindings.append(pair)
        check = (
            f"group check: {', '.join(bindings)} green on "
            f"{', '.join(beh_ids)}"
            if bindings
            else f"group check {', '.join(beh_ids)} defined and green"
        )
        idx = number[t.dt_id]
        lines += [
            f"### TASK-{idx:03d}: {t.title}",
            "P2 | TODO   Est: 0.5d",
            "",
            f"Implement scenarios {', '.join(beh_ids)} ({t.dt_id}, "
            f"group {t.parallel_group}).",
            f"Source: {bundle_path}#{t.dt_id}",
        ]
        if t.depends_on:
            deps = ", ".join(
                f"TASK-{number[d]:03d}" for d in t.depends_on if d in number
            )
            lines.append(f"**Depends on:** [{deps}]")
        lines += ["", "**Checklist:**"]
        lines += [f"- [ ] implement {g.beh_id}: {g.title}" for g in group]
        traces = []
        for g in group:
            traces += [x for x in g.traces if x not in traces]
        lines += [
            f"- [ ] {check}",
            "",
            f"**Traces to:** [{', '.join(traces)}]" if traces else "",
            "",
        ]
    return "\n".join(line for line in lines if line is not None) + "\n"
```

(`_render_header` — extract from current `render_tasks` the actual header/frontmatter
lines into a shared helper; on extraction `render_tasks` behavior is preserved
byte-for-byte — render regression tests already guard this.)

`deliver`: on full DAG (`legacy_bundle is None`) read
`30-decomposition.md`, call `graph_findings(behaviour_text,
decomposition_text)` — non-empty list ⇒ RuntimeError with its text (bridge
does not render an invalid graph even bypassing S4, deliver is also called directly).
WHERE to place validations (minor of round 4): reading both texts, `graph_findings` AND
the "are there verify-DT" check are performed immediately AFTER
`checkout_and_pull`/existence-guards and BEFORE `ensure_branch`/
`stamp_bundle_approved` — refusal on the today's standard path (verify-DT with
OPEN spec-runner#367) must not leave target on a foreign branch with
uncommitted stamp, blocking repeat delivery by the dirty guard.
verify-DT refusal from `render_tasks_dt` stays (guards direct render calls),
but in `deliver` it is duplicated as an early check BEFORE mutations; after the
stamp only the anchor pin remains to be taken and render called.
Test: verify-DT ⇒ RuntimeError AND `ops.ensure_branch` was not called,
bundle files unchanged. Then `parse_dt_tasks` and `render_tasks_dt`. Anchor pin — blob of
30-decomposition.md (anchor — `dag[-1]`, Task 7). SOURCE of `design_text`
(minor of round 2): "Open questions resolutions" section is rendered from
`20-design.md`, which is read SEPARATELY from the anchor (after anchor change
the `design_path` expression via `_ANCHOR_FILENAME` would feed
`parse_design_resolutions` the decomposition text — the section would silently
disappear) — but ONLY when `20-design.md` is in the active `dag`; with
`--legacy-bundle=3` the file does not exist by construction and `design_text = ""` (minor
of round 3 — this semantics was held by the removed boolean branch; legacy delivery
regression test requires absence of the resolutions section). Expectations of existing
deliver-tests are updated here: `traces_to == ['decomposition']`, resolutions section
still present. Legacy paths (3|4) — existing `render_tasks`, anchor —
terminal of the corresponding DAG prefix.

- [ ] **Step 4: Run — PASS; full suite.**

- [ ] **Step 5: Commit**

```bash
git add governance/task_bridge.py tests/test_governance_task_bridge.py
git commit -m "feat(task_bridge): task generation from DT grammar (1 DT = 1 task), verify fail-closed"
```

---

### Task 9: End-to-end smoke + docs

**Files:**
- Modify: `tests/test_governance_runner.py` (smoke)
- Modify: `README.md`, `Makefile`

**Interfaces:**
- Consumes: everything above; existing end-to-end smoke of the 4-node run (T9
  of spec 1 plan) — template.

- [ ] **Step 1: Smoke test** (following existing end-to-end T9):
  FakeOps run start→…→completed on 5-node profile with valid bundle
  (all pins, DT covering BEH), then deliver → tasks-spec: asserts on
  `traces_to: [decomposition]`, tasks by DT, Depends on edges. Negative
  half-round: same bundle with uncovered BEH ⇒ stopped_gate with GC-DT-GRAPH.

- [ ] **Step 2: Run — PASS on first try** (everything already implemented;
  failure = found a seam, fix for real).

- [ ] **Step 3: Docs**: README — line about `governance/decomposition_guard.py`
  in module list; `--legacy-bundle` help/README — mention values 3|4 and
  exact composition.

- [ ] **Step 4: Full suite + ruff on own files; explicit RC.**

- [ ] **Step 5: Commit**

```bash
git add tests/test_governance_runner.py README.md Makefile
git commit -m "test: end-to-end smoke of 5-node pipeline; docs: decomposition_guard and legacy-bundle=3|4"
```

---

## Self-Review (performed while writing)

1. **Spec coverage:** §2 profile — Task 1; §3 grammar/invariants — Task
   3/4; §4 table: profiles — Task 1, runner — Task 5/6, ops — Task 2,
   console — Task 5, guard — Task 3/4, task_bridge — Task 7/8, transition
   mode — Task 7; §5 tests — distributed across tasks 1:1; §7a blocker —
   Task 1 (checkbox) + Task 8 (fail-closed). `conform_approved` anchor already
   derived from DAG (implementation #145) — Task 7 inherits, no separate edit
   needed (clarification to §4: "generalized by this spec" already happened in
   spec 1 by the implementation fact).
2. **Placeholders:** "..." appear ONLY where the plan explicitly names
   a neighboring template and requires a copy with substitution (full bodies in
   the canons nearby); formulas, regexes, signatures and finding texts — verbatim.
3. **Type consistency:** `parse_dt_tasks -> tuple[list[DtTask], list[str]]`
   is uniform in Task 3/4/8; `graph_findings(behaviour_text, decomposition_text)`
   is uniform in Task 4/6/8; `legacy_bundle: int | None` is uniform in Task 7/8;
   `render_tasks_dt` declared in Task 8 and consumed only there and in smoke.
