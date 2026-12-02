# Bundle oracle, slice 1 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Slice 1 §7.1 of the spec: schema 2 charter with code and `plan_item`, code registry, priority dictionary and orphans, qualified token, `**Scenarios:**` line in the bridge, `criteria-close` command (measurement via spec-runner, verification, closure file via agent PR) and `[x]` gate in devtools CI.

**Architecture:** Clean modules in `governance/`: `charter_guard` (charter grammar + registry), `criteria_tokens` (token ownership via AST), `criteria_graph` (BEH/AC graph, priorities, orphans, AC derivation), `criteria_check` (spec-runner response verification per §5.3), `closure_gate` (`[x]` rule). Orchestration — `criteria_close.py` on top of existing `Ops` (create_pr/review/merge). Everything that depends on spec-runner is opened only when **the oracle is available**: the contract is vendored (there is a `PIN`, the manifest converges — no separate flag) and `spec-runner --version` on the machine is ≥ `min-spec-runner.env`; otherwise honestly `not-applicable: spec-runner-version`, until spec-runner#603 is released.

**Tech Stack:** Python 3.12+, stdlib `ast`/`re`/`tomllib`/`json`, `jsonschema` (already a dependency), pytest; uv.

**Spec:** `docs/superpowers/specs/2026-09-28-bundle-criteria-oracle-design.md` (rev 9) + appendix `…-spec-runner-annex.md`.

## Global Constraints

- Token: `(?<![A-Za-z0-9_])<CODE>:<ID>(?![A-Za-z0-9_])`, `CODE` = `^[A-Z]{2,6}$`.
- Schema 2 charter: frontmatter `schema: 2`, `code: <CODE>`, `plan_item: todo://<repo>/<id>` — both fields are required; `code` is immutable.
- Code registry — the schema 2 charters themselves (spec §1.2 rev 10): deletion/moving of a schema 2 charter is forbidden; collision — the later-merged violator by first-parent; code change — only by the violator.
- Priority dictionary is one: `Must | Should | Could | Won't`; priority — maximum over `traces`; empty/unresolvable trace — error.
- Orphan: BEH (except Won't) is not in `scenarios` of any non-Won't AC.
- test-BEH statuses: `traced` · `unconfirmed` (`no-test`, `no-product-execution`, `subprocess-only`, `not-passed`, `nondeterministic`) · `error` (`io`, `runner`); outcome §3.3: Must `unconfirmed`/`error` — stop; Should/Could `unconfirmed` — report row, `error` — stop.
- `closure` of a file: `traced | blocked | not-applicable`; n/a reasons: `schema-1 · language · spec-runner-version`.
- Closure file: `workstreams/<ws>/spec/90-acceptance-closure.md`.
- No bypass flag and do not add one (`--skip-criteria` and similar are forbidden by the spec).
- Neighboring repos are read-only; do not read `_cowork_output` from code; uv, not pip; do not invoke real `claude`/`codex` in tests.
- PR that modifies `.github/` is merged by a human (Task 9 is a separate PR).

## Review Focus

1. Schema 1 bundle (all current ones) — `criteria-close` and the `[x]` gate must pass with a visible `not-applicable: schema-1`, not fail and not be silent → test in Task 8 and Task 9.
2. spec-runner response valid in form, but with extra/missing BEH or `traced` without executed lines of function body → step failure, not green → tests in the negative table in Task 6.
3. Token in the body of a nested helper function inside a test or in the docstring of a non-test class → not counted for the test → test in Task 3.
4. `TODO.md` with an `[x]` item referenced by a schema 2 charter from a **different** workstream with the same `@id` twice (two charters for one item) → gate checks both closure files → test in Task 9.
5. Repeated `criteria-close` on the same content after `blocked` → refusal "key measured", without a new spec-runner call → test in Task 8.

## Execution (owner decision 2026-09-29)

- Separate worktree: `git -C /Users/Andrei_Shtanakov/labs/all_ai_orchestrators/devtools worktree add ../devtools-oracle-slice1 -b feat/bundle-oracle-slice1 spec/bundle-criteria-oracle` — not the main `devtools/` checkout (trap of a shared checkout with parallel sessions).
- Tasks 1–6 — natively, TDD. After Tasks 7–8 — **a separate fresh reviewer (opus) on the diff 7–8** before Task 9: `runner.py` — the most heavily loaded file (S13, waves, #445). Then a full branch check at the end.
- Dependencies: 2 after 1 (shared fixture bundle); 5 after 1 and 4; 6 after 2 and 3; 7 after 1 and 2 (both modify `runner.py` and `tests/test_governance_runner.py`); 8 after 4, 5, 6, 7; 9 after 1, 4 and 8 (gate test reads the real file from `render_closure`); 10 last.

---

### Task 1: `charter_guard` — schema 2 charter as code registry

> **Revision after review of tasks 7–8 (rev 10 of the spec, owner decision 2026-09-29).**
> The original task revision introduced the file `workstreams/codes.toml`; it did not
> reach the default branch (candidate only carries nodes) — removed. Module
> code — `governance/charter_guard.py` (commit `1a8db90`), tests —
> `tests/test_governance_charter_guard.py`. Below — the current contract.

**Files:**
- Create: `governance/charter_guard.py`
- Test: `tests/test_governance_charter_guard.py`

**Interfaces (Produces):**
- `CODE_RE`, `PLAN_ITEM_RE`, `CHARTER_GLOB = "workstreams/*/spec/00-charter.md"`
- `@dataclass(frozen=True) class Charter: schema: int; code: str | None; plan_item: str | None; malformed: bool = False`
- `read_charter(text) -> Charter` — no frontmatter → schema 1; frontmatter not parseable → `malformed` (finding, not schema 1)
- `charter_findings(charter, *, ws_id, todo_ids, repo) -> list[str]` — grammar §1.1, `plan_item` in TODO.md of its own repo
- `collision_findings(charters: dict[ws, Charter], *, order: dict[ws, int]) -> list[str]` — violator = later-merged (not merged — always)
- `deletion_findings(base: dict[path, Charter], head: dict[path, Charter]) -> list[str]` — deletion/moving of schema 2 is forbidden
- `code_change_findings(base, head, *, violator_in_base: bool) -> list[str]` — code change only by violator
- `stamp_charter(text, *, code, plan_item) -> str` — idempotent; malformed frontmatter → `ValueError`
- `charters_at(repo, ref) -> dict[path, Charter]` (git objects), `merge_order(repo, ref, paths) -> dict[path, int]` (`rev-list --first-parent`)
- `repo_findings(repo, base_ref) -> list[str]`, CLI `python -m governance.charter_guard --repo . --base <ref>` → exit 1 on findings

**Tests (all in `tests/test_governance_charter_guard.py`):** schema 1 without findings; no frontmatter — schema 1, malformed — finding; schema 2 requires code and plan_item; CODE form; plan_item in its own TODO.md; collision — violator is later-merged; collision with not-merged — it is the violator; deletion and moving of schema 2 — refusal, schema 1 — no; code is immutable except for the violator; stamp is idempotent and refuses on malformed; `repo_findings` on real git: order by first-parent and refusal on deleted charter.

---

### Task 2: priority dictionary and criteria graph with orphans

**Files:**
- Modify: `governance/acceptance_guard.py:98-150` (`_parse_requirements`: dictionary)
- Create: `governance/criteria_graph.py`
- Modify: `governance/runner.py` around line 2982 (orphan call next to `acceptance_guard.coverage_findings`)
- Test: `tests/test_governance_criteria_graph.py`, extend `tests/test_governance_acceptance_guard.py`

**Interfaces:**
- Consumes: `acceptance_guard.parse_ac_criteria(text) -> (list[AcCriterion], list[str])`, `acceptance_guard._parse_requirements(text) -> (dict[str,str], list[str])`.
- Produces (`criteria_graph`):
  - `PRIORITIES = ("Must", "Should", "Could", "Won't")`, `EXEC_KINDS = frozenset({"unit","integration","contract","e2e","atp"})`
  - `@dataclass(frozen=True) class Beh: id: str; kind: str; waived: bool; traces: tuple[str, ...]; priority: str | None`
  - `@dataclass(frozen=True) class Ac: id: str; verification: str; traces: tuple[str, ...]; scenarios: tuple[str, ...]; priority: str | None`
  - `@dataclass class Graph: behs: dict[str, Beh]; acs: dict[str, Ac]; errors: list[str]`
  - `build_graph(req_text: str, beh_text: str, acc_text: str) -> Graph`
  - `orphan_findings(graph: Graph) -> list[str]`
  - `test_behs(graph: Graph) -> list[Beh]` (executable `kind`, not `waived`)
  - `derive_ac(ac: Ac, graph: Graph, beh_status: dict[str, str]) -> str`

- [ ] **Step 1: Write the failing tests**

```python
"""criteria_graph: priority dictionary, priority by traces, orphans, AC derivation."""
from __future__ import annotations

from governance import acceptance_guard as ag
from governance import criteria_graph as cgr

REQ = """#### FR-01: A
**Priority**: Must

#### FR-02: B
**Priority**: Could

#### FR-03: C
**Priority**: Won't
"""
BEH = """#### BEH-01: one
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: unit` `owner: qa` `target: tests/t.py`

#### BEH-02: two
`traces: [FR-02, FR-01]`
- **checked_by**: `status: planned` `kind: manual` `owner: qa` `target: doc`

#### BEH-03: three
`traces: [FR-03]`
- **checked_by**: `status: waived` `kind: unit` `owner: qa` `target: tests/t.py`

#### BEH-04: four
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: unit` `owner: qa` `target: tests/t.py`

#### BEH-05: five
`traces: []`
- **checked_by**: `status: planned` `kind: unit` `owner: qa` `target: tests/t.py`

#### BEH-06: six
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: unit` `owner: qa` `target: tests/t.py`
"""
ACC = """#### AC-01: a · verification: test
traces: [FR-01]
scenarios: [BEH-01, BEH-02]

#### AC-02: b · verification: test
traces: [FR-03]
scenarios: [BEH-04]
"""


def test_could_and_wont_are_in_the_vocabulary():
    prio, findings = ag._parse_requirements(REQ)
    assert prio == {"FR-01": "Must", "FR-02": "Could", "FR-03": "Won't"}
    assert findings == []


def test_priority_is_max_of_traces_and_empty_trace_is_error():
    g = cgr.build_graph(REQ, BEH, ACC)
    assert g.behs["BEH-02"].priority == "Must"
    assert g.behs["BEH-03"].priority == "Won't"
    assert g.behs["BEH-05"].priority is None
    assert any("BEH-05" in e for e in g.errors)


def test_waived_wins_over_executable_kind():
    g = cgr.build_graph(REQ, BEH, ACC)
    assert g.behs["BEH-03"].waived
    assert [b.id for b in cgr.test_behs(g)] == ["BEH-01", "BEH-04", "BEH-05", "BEH-06"]


def test_orphans_both_forms():
    g = cgr.build_graph(REQ, BEH, ACC)
    orphans = cgr.orphan_findings(g)
    # form 1: Must-BEH-04 only in Won't-AC (AC-02 traces FR-03) → orphan
    assert g.behs["BEH-04"].priority == "Must"
    assert any("BEH-04" in f for f in orphans)
    # form 2: BEH-06 outside all ACs → orphan
    assert any("BEH-06" in f for f in orphans)
    # BEH-03 is Won't itself → not an orphan
    assert not any("BEH-03" in f for f in orphans)
    assert not any("BEH-01" in f for f in orphans)


def test_derive_ac_table():
    g = cgr.build_graph(REQ, BEH, ACC)
    ac = g.acs["AC-01"]
    assert cgr.derive_ac(ac, g, {"BEH-01": "traced"}) == "human"  # BEH-02 manual
    g2 = cgr.build_graph(REQ, BEH.replace("`kind: manual`", "`kind: unit`"), ACC)
    ac2 = g2.acs["AC-01"]
    assert cgr.derive_ac(ac2, g2, {"BEH-01": "traced", "BEH-02": "traced"}) == "traced"
    assert cgr.derive_ac(ac2, g2, {"BEH-01": "traced", "BEH-02": "unconfirmed"}) == "unconfirmed"
    assert cgr.derive_ac(ac2, g2, {"BEH-01": "error", "BEH-02": "unconfirmed"}) == "error"
    manual = cgr.Ac("AC-09", "manual", ("FR-01",), (), "Must")
    assert cgr.derive_ac(manual, g2, {}) == "human"
```

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/test_governance_criteria_graph.py -q`
Expected: FAIL — `Could` produces a finding "outside the Must|Should dictionary", module `criteria_graph` is missing.

- [ ] **Step 3: Implement**

In `governance/acceptance_guard.py` replace the dictionary check:

```python
        if pr.group(1) not in ("Must", "Should", "Could", "Won't"):
            findings.append(
                f"{rid}: **Priority** value: {pr.group(1)} outside "
                "dictionary Must|Should|Could|Won't — input set is unreliable"
            )
            continue
```

Create `governance/criteria_graph.py`:

```python
"""criteria_graph — typed BEH/AC graph of a bundle (spec §1.5–1.7, §5.2).

Priority is derived from traces (maximum), empty/unresolvable trace —
error. Orphan — BEH (except Won't) outside scenarios of all non-Won't ACs.
AC statuses are derived only here (§5.2).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from governance import acceptance_guard as ag

PRIORITIES = ("Must", "Should", "Could", "Won't")
EXEC_KINDS = frozenset({"unit", "integration", "contract", "e2e", "atp"})
_BEH_HEAD = re.compile(r"^####\s+(BEH-\d+[a-z]?):", re.M)
_TRACES = re.compile(r"`traces:\s*\[([^\]]*)\]`")
_CHECKED = re.compile(r"\*\*checked_by\*\*:(.*)$", re.M)
_FIELD = re.compile(r"`(\w+):\s*([^`]*)`")


@dataclass(frozen=True)
class Beh:
    id: str
    kind: str
    waived: bool
    traces: tuple[str, ...]
    priority: str | None


@dataclass(frozen=True)
class Ac:
    id: str
    verification: str
    traces: tuple[str, ...]
    scenarios: tuple[str, ...]
    priority: str | None


@dataclass
class Graph:
    behs: dict[str, Beh]
    acs: dict[str, Ac]
    errors: list[str] = field(default_factory=list)


def _max_priority(refs: tuple[str, ...], prio: dict[str, str]) -> str | None:
    found = [prio[r] for r in refs if r in prio]
    if not refs or len(found) != len(refs):
        return None
    return min(found, key=PRIORITIES.index)


def _parse_behs(beh_text: str, prio: dict[str, str], errors: list[str]) -> dict[str, Beh]:
    heads = list(_BEH_HEAD.finditer(beh_text))
    out: dict[str, Beh] = {}
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(beh_text)
        block = beh_text[m.end():end]
        tr = _TRACES.search(block)
        traces = tuple(x.strip() for x in tr.group(1).split(",") if x.strip()) if tr else ()
        cb = _CHECKED.search(block)
        fields = dict(_FIELD.findall(cb.group(1))) if cb else {}
        kind = fields.get("kind", "").strip()
        priority = _max_priority(traces, prio)
        if priority is None:
            errors.append(f"{m.group(1)}: empty or unresolvable trace {list(traces)}")
        if kind not in EXEC_KINDS | {"manual"}:
            errors.append(f"{m.group(1)}: unknown kind {kind!r}")
        out[m.group(1)] = Beh(
            id=m.group(1), kind=kind, waived=fields.get("status", "").strip() == "waived",
            traces=traces, priority=priority,
        )
    return out


def build_graph(req_text: str, beh_text: str, acc_text: str) -> Graph:
    """Graph from bytes of three nodes (read by pin by the caller)."""
    prio, errors = ag._parse_requirements(req_text)
    behs = _parse_behs(beh_text, prio, errors)
    crits, ac_findings = ag.parse_ac_criteria(acc_text)
    errors += ac_findings
    acs: dict[str, Ac] = {}
    for c in crits:
        priority = _max_priority(tuple(c.traces), prio)
        if priority is None:
            errors.append(f"{c.ac_id}: empty or unresolvable trace {list(c.traces)}")
        acs[c.ac_id] = Ac(c.ac_id, c.verification, tuple(c.traces), tuple(c.scenarios), priority)
    return Graph(behs, acs, errors)


def orphan_findings(graph: Graph) -> list[str]:
    """§1.7: every non-Won't BEH is in scenarios of at least one non-Won't AC."""
    live = {s for a in graph.acs.values() if a.priority not in (None, "Won't") for s in a.scenarios}
    return [
        f"{b.id}: orphan — not in scenarios of any non-Won't AC"
        for b in graph.behs.values()
        if b.priority != "Won't" and b.id not in live
    ]


def test_behs(graph: Graph) -> list[Beh]:
    """Test criteria: executable kind and not waived (waived takes precedence)."""
    return [b for b in graph.behs.values() if b.kind in EXEC_KINDS and not b.waived]


def derive_ac(ac: Ac, graph: Graph, beh_status: dict[str, str]) -> str:
    """Table §5.2."""
    if ac.verification != "test":
        return "human"
    statuses = []
    for s in ac.scenarios:
        beh = graph.behs.get(s)
        if beh is None:
            return "error"
        if beh.waived or beh.kind == "manual":
            statuses.append("human")
        else:
            statuses.append(beh_status.get(s, "error"))
    if "error" in statuses:
        return "error"
    if "unconfirmed" in statuses:
        return "unconfirmed"
    if "human" in statuses:
        return "human"
    return "traced"
```

Ruling note: `test_behs` name starts with `test_` — pytest may treat it as a test on import in a test module. In tests import the full module (`from governance import criteria_graph as cgr`), as above, not the function name.

In `governance/runner.py` (block "Must-coverage guard of acceptance", around lines 2978–2995) texts are currently read inline inside the call, and findings accumulate in `ac_cov`. Read the texts once and add orphans to the same list, before `if ac_cov:`:

```python
    acc_path = node_paths["acceptance"]
    if req_path.exists() and beh_path.exists() and acc_path.exists():
        req_text = req_path.read_text(encoding="utf-8")
        beh_text = beh_path.read_text(encoding="utf-8")
        acc_text = acc_path.read_text(encoding="utf-8")
        ac_cov = [
            f"error GC-AC-COVERAGE: {finding}"
            for finding in acceptance_guard.coverage_findings(req_text, beh_text, acc_text)
        ]
        ac_cov += [
            f"error GC-ORPHAN: {finding}"
            for finding in criteria_graph.orphan_findings(
                criteria_graph.build_graph(req_text, beh_text, acc_text)
            )
        ]
        if ac_cov:
            ...  # unchanged: gate-findings.txt, stopped_gate
```

Import `from governance import criteria_graph` at the top of runner.py. The gate runs on every pass through wave W4 and later — including after `--reopen` 15: reopen drives lower levels through re-approval, and this block executes again over the new 15 and the former 25.

Runner test (in `tests/test_governance_runner.py`, following the nearest test with `GC-AC-COVERAGE` — grep `GC-AC-COVERAGE`): same stand, but 15-behaviour-spec adds `BEH-99` with a trace to Must-FR and without an AC → `state.status == "stopped_gate"` and `gate-findings.txt` contains the line `error GC-ORPHAN: BEH-99`. Second test — reopen scenario: 25 is unchanged, 15 is rewritten with a new BEH → same stop.

- [ ] **Step 4: Run the tests**

Run: `uv run pytest tests/test_governance_criteria_graph.py tests/test_governance_acceptance_guard.py tests/test_governance_runner.py -q -k "graph or acceptance or ORPHAN or orphan"` then without `-k`
Expected: PASS. If the `acceptance_guard` test expected a finding on `Could` — update its expectation to the new dictionary (this is an intentional spec §1.5 change).

- [ ] **Step 5: Commit**

```bash
git add governance/acceptance_guard.py governance/criteria_graph.py governance/runner.py tests/test_governance_criteria_graph.py tests/test_governance_acceptance_guard.py
git commit -m "feat(governance): criteria_graph — Must|Should|Could|Won't dictionary, priority by traces, orphans"
```

---

### Task 3: `criteria_tokens` — qualified token and AST ownership

**Files:**
- Create: `governance/criteria_tokens.py`
- Test: `tests/test_governance_criteria_tokens.py`

**Interfaces:**
- Produces:
  - `token_re(code: str, cid: str) -> re.Pattern`
  - `ANY_TOKEN: re.Pattern` (groups: code, ID)
  - `definition_tokens(source: str) -> dict[str, frozenset[str]]` — qualname of test function/method → set of tokens `CODE:ID` it owns.

- [ ] **Step 1: Write the failing tests (form table)**

```python
"""criteria_tokens: token boundary and AST ownership (spec §1.3–1.4)."""
from __future__ import annotations

from governance import criteria_tokens as ct


def test_boundary():
    r = ct.token_re("ENC", "BEH-03")
    assert r.search("# ENC:BEH-03 x")
    for bad in ("XENC:BEH-03", "ENC:BEH-030", "ENC:BEH-03a", "ENC:BEH-03_"):
        assert not r.search(bad)


SRC = '''
"""ENC:BEH-09 module header does not count"""

def helper():
    # ENC:BEH-08 helper owns this, not a test
    return 1

def test_plain():
    # ENC:BEH-01
    assert helper() == 1

def test_outer():
    def inner():
        # ENC:BEH-07 nested helper owns this
        return 2
    assert inner() == 2

class TestGroup:
    """ENC:BEH-02 class-level token goes to every test method"""

    def test_red_neighbour(self):
        assert False

    def test_green(self):
        # ENC:BEH-03 only this method
        assert True

@decorator  # ENC:BEH-04 decorator line counts
def test_decorated():
    pass

@pytest.mark.parametrize("x", [1, 2])
def test_param(x):
    # ENC:BEH-05 one definition, every collected param selector
    assert x
'''


def test_ownership_table():
    got = ct.definition_tokens(SRC)
    assert got["test_plain"] == {"ENC:BEH-01"}
    assert got["test_outer"] == frozenset()
    assert got["TestGroup.test_red_neighbour"] == {"ENC:BEH-02"}
    assert got["TestGroup.test_green"] == {"ENC:BEH-02", "ENC:BEH-03"}
    assert got["test_decorated"] == {"ENC:BEH-04"}
    assert got["test_param"] == {"ENC:BEH-05"}
    assert "helper" not in got
    assert all("ENC:BEH-09" not in v for v in got.values())
```

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/test_governance_criteria_tokens.py -q`
Expected: FAIL — module is missing.

- [ ] **Step 3: Implement**

```python
"""criteria_tokens — qualified token CODE:ID and its owner.

Spec §1.3–1.4: a token belongs to the most deeply nested definition; the
definition scope — lines from the first decorator to end_lineno minus nested
def/class (comments are not visible in AST — count by lines). A class-scope
token goes to all its test methods; a method token does not propagate to the class.
"""
from __future__ import annotations

import ast
import re

ANY_TOKEN = re.compile(
    r"(?<![A-Za-z0-9_])([A-Z]{2,6}):((?:BEH|AC)-\d+[a-z]?)(?![A-Za-z0-9_])"
)
_DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def token_re(code: str, cid: str) -> re.Pattern[str]:
    """Regex for a single qualified token with boundaries."""
    return re.compile(rf"(?<![A-Za-z0-9_]){re.escape(code)}:{re.escape(cid)}(?![A-Za-z0-9_])")


def _span(node: ast.AST) -> tuple[int, int]:
    decos = getattr(node, "decorator_list", [])
    start = decos[0].lineno if decos else node.lineno
    return start, node.end_lineno or node.lineno


def _walk(body: list[ast.stmt], prefix: str, out: list[tuple[str, ast.AST]]) -> None:
    for node in body:
        if isinstance(node, _DEFS):
            qn = f"{prefix}{node.name}"
            out.append((qn, node))
            _walk(node.body, f"{qn}.", out)


def definition_tokens(source: str) -> dict[str, frozenset[str]]:
    """qualname of test function/method → tokens it owns."""
    tree = ast.parse(source)
    defs: list[tuple[str, ast.AST]] = []
    _walk(tree.body, "", defs)
    lines = source.splitlines()
    owner: dict[int, str] = {}
    # most deeply nested owner: later (nested) ones overwrite lines
    for qn, node in defs:
        start, end = _span(node)
        for ln in range(start, end + 1):
            owner[ln] = qn
    owned: dict[str, set[str]] = {qn: set() for qn, _ in defs}
    for ln, text in enumerate(lines, start=1):
        qn = owner.get(ln)
        if qn is None:
            continue
        for m in ANY_TOKEN.finditer(text):
            owned[qn].add(f"{m.group(1)}:{m.group(2)}")
    kinds = {qn: node for qn, node in defs}
    result: dict[str, frozenset[str]] = {}
    for qn, node in defs:
        if isinstance(node, ast.ClassDef) or not node.name.startswith("test"):
            continue
        parent = qn.rpartition(".")[0]
        tokens = set(owned[qn])
        if parent and isinstance(kinds.get(parent), ast.ClassDef):
            tokens |= owned[parent]
        result[qn] = frozenset(tokens)
    return result
```

Correctness check for "most deeply nested": `_walk` adds the parent before children, so when filling `owner` the lines of the nested definition overwrite the parent's lines — the most deeply nested one remains the owner. Lines of the class header (`class TestGroup:` and docstring) belong to the class; lines of methods — to the methods.

- [ ] **Step 4: Run the tests**

Run: `uv run pytest tests/test_governance_criteria_tokens.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add governance/criteria_tokens.py tests/test_governance_criteria_tokens.py
git commit -m "feat(governance): criteria_tokens — qualified token and AST ownership"
```

---

### Task 4: vendored `criteria-closure/v1` (minimum version and integrity)

**Files:**
- Create: `contracts/criteria-closure/v1/min-spec-runner.env`
- Create: `contracts/criteria-closure/v1/README.md`
- Create: `governance/criteria_contract.py`
- Test: `tests/test_governance_criteria_contract.py`

**Interfaces:**
- Produces:
  - `CONTRACT_DIR = Path(__file__).resolve().parent.parent / "contracts/criteria-closure/v1"`
  - `@dataclass(frozen=True) class MinVersion: version: str`
  - `read_min_version(path: Path = CONTRACT_DIR / "min-spec-runner.env") -> MinVersion`
  - `vendored(contract_dir: Path = CONTRACT_DIR) -> bool` — "released" is derived: there is a `PIN` and `integrity_findings` is empty (no separate flag — nothing can get out of sync)
  - `oracle_available(installed: str | None, minimum: MinVersion, *, is_vendored: bool) -> bool`
  - `integrity_findings(contract_dir: Path = CONTRACT_DIR) -> list[str]` — no `PIN` → empty (contract not yet vendored — expected state); `PIN` present → requires `manifest.json` and matching sha256 for each of its files.
  - `drift_findings(contract_dir: Path, upstream: Path | None, *, ci: bool) -> tuple[list[str], list[str]]` → (errors, notes): not vendored → empty; `PIN` = `SOURCE: spec-runner @ <sha>`; each manifest file is compared against `git -C <upstream> show <sha>:contracts/criteria-closure/v1/<name>`; `upstream` absent/not git → on `ci` error, locally note `not-checked`.

- [ ] **Step 1: Write the failing tests**

```python
"""criteria_contract: min-spec-runner.env and integrity of the vendored copy."""
from __future__ import annotations

import hashlib
import json

from governance import criteria_contract as cc


def write_min(d, v="4.3.0"):
    (d / "min-spec-runner.env").write_text(f"MIN_SPEC_RUNNER_VERSION={v}\n")


def test_not_vendored_means_unavailable(tmp_path):
    write_min(tmp_path)
    mv = cc.read_min_version(tmp_path / "min-spec-runner.env")
    assert mv == cc.MinVersion("4.3.0")
    assert cc.integrity_findings(tmp_path) == []
    assert not cc.vendored(tmp_path)
    assert not cc.oracle_available("9.9.9", mv, is_vendored=False)


def test_vendored_requires_matching_manifest(tmp_path):
    write_min(tmp_path)
    schema = tmp_path / "response.schema.json"
    schema.write_text("{}")
    (tmp_path / "PIN").write_text("SOURCE: spec-runner @ abc1234\n")
    assert cc.integrity_findings(tmp_path) != [] and not cc.vendored(tmp_path)  # no manifest
    (tmp_path / "manifest.json").write_text(json.dumps(
        {"response.schema.json": hashlib.sha256(b"{}").hexdigest()}))
    assert cc.integrity_findings(tmp_path) == [] and cc.vendored(tmp_path)
    mv = cc.read_min_version(tmp_path / "min-spec-runner.env")
    assert cc.oracle_available("4.3.0", mv, is_vendored=True)
    assert cc.oracle_available("4.10.1", mv, is_vendored=True)
    assert not cc.oracle_available("4.2.9", mv, is_vendored=True)
    assert not cc.oracle_available(None, mv, is_vendored=True)
    schema.write_text("{ }")
    assert cc.integrity_findings(tmp_path) != [] and not cc.vendored(tmp_path)


def _upstream(tmp_path, content: bytes) -> tuple[Path, str]:
    import subprocess
    up = tmp_path / "up"
    d = up / "contracts/criteria-closure/v1"
    d.mkdir(parents=True)
    (d / "response.schema.json").write_bytes(content)
    subprocess.run(["git", "init", "-q", str(up)], check=True)
    subprocess.run(["git", "-C", str(up), "add", "."], check=True)
    subprocess.run(["git", "-C", str(up), "-c", "user.email=t@t", "-c", "user.name=t",
                    "commit", "-qm", "x"], check=True)
    sha = subprocess.run(["git", "-C", str(up), "rev-parse", "HEAD"], capture_output=True,
                         text=True, check=True).stdout.strip()
    return up, sha


def _vendor(d, sha, content: bytes):
    write_min(d)
    (d / "response.schema.json").write_bytes(content)
    (d / "PIN").write_text(f"SOURCE: spec-runner @ {sha}\n")
    (d / "manifest.json").write_text(json.dumps(
        {"response.schema.json": hashlib.sha256(content).hexdigest()}))


def test_drift_against_pinned_upstream(tmp_path):
    up, sha = _upstream(tmp_path, b"{}")
    vend = tmp_path / "v"
    vend.mkdir()
    _vendor(vend, sha, b"{}")
    assert cc.drift_findings(vend, up, ci=True) == ([], [])
    _vendor(vend, sha, b'{"x": 1}')
    errors, _ = cc.drift_findings(vend, up, ci=True)
    assert errors


def test_drift_missing_upstream_is_error_in_ci_note_locally(tmp_path):
    vend = tmp_path / "v"
    vend.mkdir()
    _vendor(vend, "a" * 40, b"{}")
    errors, _ = cc.drift_findings(vend, None, ci=True)
    assert errors
    errors, notes = cc.drift_findings(vend, None, ci=False)
    assert errors == [] and any("not-checked" in n for n in notes)


def test_shipped_contract_is_not_vendored_yet():
    assert not cc.vendored()
    assert cc.integrity_findings() == []
```

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/test_governance_criteria_contract.py -q`
Expected: FAIL — module is missing.

- [ ] **Step 3: Implement**

`contracts/criteria-closure/v1/min-spec-runner.env`:

```
# Minimum spec-runner version with `verify --criteria` (spec-runner#603).
# "Released" is not a flag: the oracle is available when PIN and a converging
# manifest.json are present here (schema vendoring — separate PR); until then devtools responds
# not-applicable: spec-runner-version. The value below is updated by the same PR.
MIN_SPEC_RUNNER_VERSION=0.0.0
```

`contracts/criteria-closure/v1/README.md`: three paragraphs — schema owner (spec-runner, ticket #603), what lives here before and after release, two guarantees (integrity — `integrity_findings` in CI; drift — separate check by ref from `PIN`, in CI the absence of input is an error, locally — `not-checked`).

`governance/criteria_contract.py`:

```python
"""criteria_contract — vendored copy of criteria-closure/v1 (spec §5.4).

"Released" is derived from data: PIN is present and the manifest converges. No separate
flag — nothing can get out of sync.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

CONTRACT_DIR = Path(__file__).resolve().parent.parent / "contracts/criteria-closure/v1"


@dataclass(frozen=True)
class MinVersion:
    version: str


def read_min_version(path: Path = CONTRACT_DIR / "min-spec-runner.env") -> MinVersion:
    for line in path.read_text().splitlines():
        key, _, value = line.strip().partition("=")
        if key == "MIN_SPEC_RUNNER_VERSION":
            return MinVersion(value.strip())
    raise ValueError(f"{path}: no MIN_SPEC_RUNNER_VERSION")


def integrity_findings(contract_dir: Path = CONTRACT_DIR) -> list[str]:
    """No PIN — not vendored (empty); present — manifest.json and sha256 match."""
    if not (contract_dir / "PIN").exists():
        return []
    manifest_path = contract_dir / "manifest.json"
    if not manifest_path.exists():
        return ["criteria-closure/v1: PIN present but no manifest.json"]
    out: list[str] = []
    for name, digest in sorted(json.loads(manifest_path.read_text()).items()):
        path = contract_dir / name
        if not path.exists():
            out.append(f"criteria-closure/v1: {name} from manifest is missing")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            out.append(f"criteria-closure/v1: {name} did not match manifest")
    return out


def vendored(contract_dir: Path = CONTRACT_DIR) -> bool:
    return (contract_dir / "PIN").exists() and not integrity_findings(contract_dir)


def _parts(version: str) -> tuple[int, ...]:
    return tuple(int(p) for p in version.split(".") if p.isdigit())


def drift_findings(contract_dir: Path, upstream: Path | None, *, ci: bool) -> tuple[list[str], list[str]]:
    """Drift of the copy from upstream by ref from PIN (second vendoring guarantee)."""
    import subprocess

    if not (contract_dir / "PIN").exists():
        return [], []
    sha = (contract_dir / "PIN").read_text().split("@")[-1].strip()
    if upstream is None or not (upstream / ".git").exists():
        msg = "criteria-closure/v1: upstream spec-runner unavailable"
        return ([msg], []) if ci else ([], [f"{msg} — not-checked"])
    errors: list[str] = []
    manifest = json.loads((contract_dir / "manifest.json").read_text())
    for name in sorted(manifest):
        proc = subprocess.run(
            ["git", "-C", str(upstream), "show", f"{sha}:contracts/criteria-closure/v1/{name}"],
            capture_output=True,
        )
        if proc.returncode != 0:
            errors.append(f"criteria-closure/v1: {name} not in upstream @ {sha[:7]}")
        elif proc.stdout != (contract_dir / name).read_bytes():
            errors.append(f"criteria-closure/v1: {name} diverged from upstream @ {sha[:7]}")
    return errors, []


def oracle_available(installed: str | None, minimum: MinVersion, *, is_vendored: bool) -> bool:
    """Oracle is available: contract is vendored and machine's spec-runner is at least minimum."""
    if not is_vendored or installed is None:
        return False
    return _parts(installed) >= _parts(minimum.version)
```

- [ ] **Step 4: Run the tests**

Run: `uv run pytest tests/test_governance_criteria_contract.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add contracts/criteria-closure governance/criteria_contract.py tests/test_governance_criteria_contract.py
git commit -m "feat(contracts): criteria-closure/v1 — minimum spec-runner version, vendoring derived from PIN"
```

---

### Task 5: bridge — `**Scenarios:**` line under version pin

**Files:**
- Modify: `governance/task_bridge.py` — function `render_tasks_dt` (line ~709; task render block at lines ~1010–1030)
- Test: `tests/test_governance_task_bridge.py` (new tests at the end)

**Interfaces:**
- Consumes: `charter_guard.read_charter(text) -> Charter`, `criteria_contract.read_min_version() -> MinVersion`, `criteria_contract.oracle_available(installed, minimum, *, is_vendored) -> bool`, `criteria_contract.vendored() -> bool`.
- Produces: keyword-only parameter `render_tasks_dt(..., scenarios_code: str | None = None)`; with `scenarios_code` a task gets the line `**Scenarios:** ENC:BEH-01, ENC:BEH-02` immediately before `**Traces to:**`. The caller (the `deliver` path of the bridge) passes `scenarios_code=charter.code` only if it is a schema 2 charter **and** `oracle_available(spec_runner_version(), read_min_version(), is_vendored=vendored())`; otherwise `None` (today always `None` — contract is not vendored).
- Produces: `spec_runner_version() -> str | None` in `task_bridge.py` — `spec-runner --version` (subprocess, 30 s timeout), first line matching `\d+\.\d+\.\d+`; no binary/error — `None`.

- [ ] **Step 1: Write the failing tests**

Find in `tests/test_governance_task_bridge.py` an existing test calling `render_tasks_dt` on a minimal bundle (grep `render_tasks_dt(`), copy its input and add:

```python
def test_scenarios_line_rendered_only_with_code(<existing fixtures>):
    text = task_bridge.render_tasks_dt(<same args as the existing test>, scenarios_code="ENC")
    block = text.split("**Traces to:**")[0]
    assert "**Scenarios:** ENC:BEH-01" in block
    plain = task_bridge.render_tasks_dt(<same args>)
    assert "**Scenarios:**" not in plain


def test_spec_runner_version_absent_binary(monkeypatch):
    monkeypatch.setenv("PATH", "")
    assert task_bridge.spec_runner_version() is None
```

(`<existing fixtures>`/`<same args>` — literally the same as the found existing test; no new fixture bundles.)

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/test_governance_task_bridge.py -q -k "scenarios_line or spec_runner_version"`
Expected: FAIL — unknown keyword `scenarios_code`, no `spec_runner_version`.

- [ ] **Step 3: Implement**

Add `*, scenarios_code: str | None = None` to the `render_tasks_dt` signature (if the keyword-only marker is already present — just the parameter). In the task render block where `lines += [f"- [ ] {check}", "", ("**Traces to:** " ...)]` is assembled, insert before `**Traces to:**`:

```python
            (
                "**Scenarios:** "
                + ", ".join(f"{scenarios_code}:{g.beh_id}" for g in group)
                if scenarios_code
                else None
            ),
```

(`None` filtering is already in place: `"\n".join(line for line in lines if line is not None)`). And the function:

```python
_VERSION_RE = re.compile(r"(\d+\.\d+\.\d+)")


def spec_runner_version() -> str | None:
    """Version of the installed spec-runner or None (no binary/error)."""
    try:
        proc = subprocess.run(
            ["spec-runner", "--version"], capture_output=True, text=True, timeout=30
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = _VERSION_RE.search(proc.stdout + proc.stderr)
    return m.group(1) if proc.returncode == 0 and m else None
```

At the `render_tasks_dt` call site in the bridge's delivery path (grep `render_tasks_dt(` in `task_bridge.py`) read the bundle charter (`<bundle_dir>/00-charter.md`) and pass:

```python
    charter = charter_guard.read_charter(charter_text)
    scenarios_code = (
        charter.code
        if charter.schema == 2
        and criteria_contract.oracle_available(
            spec_runner_version(), criteria_contract.read_min_version(),
            is_vendored=criteria_contract.vendored(),
        )
        else None
    )
```

- [ ] **Step 4: Run the tests**

Run: `uv run pytest tests/test_governance_task_bridge.py -q`
Expected: PASS (including all previous bridge tests — today `scenarios_code` is always `None`, output does not change).

- [ ] **Step 5: Commit**

```bash
git add governance/task_bridge.py tests/test_governance_task_bridge.py
git commit -m "feat(task_bridge): **Scenarios:** line with qualified IDs under spec-runner version pin"
```

---

### Task 6: `criteria_check` — spec-runner response verification and outcome

**Files:**
- Create: `governance/criteria_check.py`
- Test: `tests/test_governance_criteria_check.py`

**Interfaces:**
- Consumes: `criteria_graph.Graph/build_graph/test_behs/derive_ac/orphan_findings`, `criteria_tokens.definition_tokens`, `jsonschema` (already a dependency).
- Produces:
  - `REASONS = {"unconfirmed": {"no-test","no-product-execution","subprocess-only","not-passed","nondeterministic"}, "error": {"io","runner"}}`
  - `expected_definitions(test_files: dict[str, str], code: str, beh_ids: list[str]) -> dict[str, set[tuple[str, str]]]` — BEH → {(file, qualname)} by devtools bytes
  - `validate_response(request: dict, response: dict, *, expected: dict[str, set[tuple[str, str]]], function_lines: dict[str, set[int]], lock_sha: str, content_sha: str) -> list[str]` — empty = valid; otherwise step failure reasons (§5.3)
  - `@dataclass(frozen=True) class Outcome: closure: str; beh_status: dict[str, str]; ac_status: dict[str, str]; stop_reasons: list[str]; report_rows: list[str]`
  - `outcome(graph: Graph, beh_status: dict[str, str]) -> Outcome` — table §3.3 + stop on Must-AC with derived `unconfirmed`/`error` (a Must-AC may reference a Should-BEH — without this it would pass without a stop)
  - `parse_response(code: int, stdout: str, schema: dict | None) -> tuple[dict | None, str | None]` → (response, failure reason): code ∉ {0, 3} → failure; empty stdout/not JSON → failure; with vendored schema — `jsonschema.validate`, violation → failure

- [ ] **Step 1: Write the failing tests (negative table §5.3 + outcome)**

```python
"""criteria_check: response verification (§5.3) and outcome (§3.3)."""
from __future__ import annotations

import copy

import pytest

from governance import criteria_check as ck
from governance import criteria_graph as cgr

REQ = "#### FR-01: A\n**Priority**: Must\n\n#### FR-02: B\n**Priority**: Should\n"
BEH = (
    "#### BEH-01: a\n`traces: [FR-01]`\n- **checked_by**: `status: planned` `kind: unit` `owner: qa` `target: t`\n\n"
    "#### BEH-02: b\n`traces: [FR-02]`\n- **checked_by**: `status: planned` `kind: unit` `owner: qa` `target: t`\n"
)
ACC = "#### AC-01: a · verification: test\ntraces: [FR-01]\nscenarios: [BEH-01]\n\n#### AC-02: b · verification: test\ntraces: [FR-02]\nscenarios: [BEH-02]\n"
TEST_SRC = "def test_a():\n    # ENC:BEH-01\n    assert 1\n\ndef test_b():\n    # ENC:BEH-02\n    assert 1\n"

REQUEST = {"protocol": 1, "owner_repo": "devtools", "workstream": "ws", "code": "ENC",
           "bundle_pin": "p" * 40, "product_sha": "s" * 40,
           "test_criteria": [{"id": "ENC:BEH-01", "verify_task": False}, {"id": "ENC:BEH-02", "verify_task": False}]}


def sel(qn, lines=(5,)):
    return {"node_id": f"tests/t.py::{qn}", "definition": {"file": "tests/t.py", "qualname": qn},
            "runs": [{"phase": "call", "outcome": "passed"}, {"phase": "call", "outcome": "passed"}],
            "product_lines": [{"file": "pkg/m.py", "line": n} for n in lines], "subprocess": False}


GOOD = {**{k: REQUEST[k] for k in ("protocol", "owner_repo", "workstream", "code", "bundle_pin", "product_sha")},
        "product_roots": ["pkg"], "environment": {"lock_sha256": "L", "python": "3.12", "pytest_plugins": []},
        "content_sha256": "C",
        "beh": [{"id": "ENC:BEH-01", "status": "traced", "selectors": [sel("test_a")]},
                {"id": "ENC:BEH-02", "status": "traced", "selectors": [sel("test_b")]}]}


def check(resp):
    expected = ck.expected_definitions({"tests/t.py": TEST_SRC}, "ENC", ["BEH-01", "BEH-02"])
    return ck.validate_response(REQUEST, resp, expected=expected,
                                function_lines={"pkg/m.py": {5, 6}}, lock_sha="L", content_sha="C")


def test_good_response_is_valid():
    assert check(GOOD) == []


def mutate(fn):
    r = copy.deepcopy(GOOD)
    fn(r)
    return r


@pytest.mark.parametrize("name,fn", [
    ("foreign product_sha", lambda r: r.update(product_sha="x" * 40)),
    ("missing BEH", lambda r: r["beh"].pop()),
    ("extra BEH", lambda r: r["beh"].append({"id": "ENC:BEH-09", "status": "traced", "selectors": [sel("test_a")]})),
    ("duplicate BEH", lambda r: r["beh"].append(copy.deepcopy(r["beh"][0]))),
    ("no environment", lambda r: r.pop("environment")),
    ("traced one run", lambda r: r["beh"][0]["selectors"][0]["runs"].pop()),
    ("traced not passed", lambda r: r["beh"][0]["selectors"][0]["runs"][1].update(outcome="failed")),
    ("traced zero body lines", lambda r: r["beh"][0]["selectors"][0].update(product_lines=[])),
    ("traced module-level line", lambda r: r["beh"][0]["selectors"][0].update(product_lines=[{"file": "pkg/m.py", "line": 1}])),
    ("traced subprocess-only", lambda r: r["beh"][0]["selectors"][0].update(subprocess=True, product_lines=[])),
    ("traced with reason", lambda r: r["beh"][0].update(reason="no-test")),
    ("unconfirmed without reason", lambda r: r["beh"][0].update(status="unconfirmed")),
    ("selector without token", lambda r: r["beh"][0]["selectors"].__setitem__(0, sel("test_b"))),
    ("incomplete definitions", lambda r: r["beh"][0].update(selectors=[])),
    ("lock mismatch", lambda r: r["environment"].update(lock_sha256="X")),
    ("content mismatch", lambda r: r.update(content_sha256="X")),
    ("error with beh", lambda r: r.update(error="collection")),
    ("not_applicable with beh", lambda r: r.update(not_applicable="language")),
    ("foreign bundle_pin", lambda r: r.update(bundle_pin="x" * 40)),
    ("foreign code", lambda r: r.update(code="XYZ")),
    ("no product_roots", lambda r: r.pop("product_roots")),
    ("no content_sha256", lambda r: r.pop("content_sha256")),
    ("error without reason", lambda r: r["beh"][0].update(status="error", selectors=[])),
])
def test_negative_table(name, fn):
    assert check(mutate(fn)) != [], name


PARAM_SRC = "@pytest.mark.parametrize('x', [1, 2])\ndef test_a(x):\n    # ENC:BEH-01\n    assert x\n"


def test_parametrized_selectors_share_one_definition():
    expected = ck.expected_definitions({"tests/t.py": PARAM_SRC}, "ENC", ["BEH-01"])
    assert expected == {"BEH-01": {("tests/t.py", "test_a")}}


@pytest.mark.parametrize("code,stdout,why", [
    (0, "", "empty"),
    (0, "not json", "JSON"),
    (2, "{}", "code"),
    (99, "{}", "code"),
])
def test_parse_response_refusals(code, stdout, why):
    resp, reason = ck.parse_response(code, stdout, None)
    assert resp is None and why in reason


def test_parse_response_schema_violation():
    schema = {"type": "object", "required": ["beh"]}
    resp, reason = ck.parse_response(0, "{}", schema)
    assert resp is None and "schema" in reason
    resp, reason = ck.parse_response(0, '{"beh": []}', schema)
    assert resp == {"beh": []} and reason is None


def test_orphan_blocks_closure():
    beh = BEH + "\n#### BEH-03: c\n`traces: [FR-01]`\n- **checked_by**: `status: planned` `kind: unit` `owner: qa` `target: t`\n"
    g = cgr.build_graph(REQ, beh, ACC)
    out = ck.outcome(g, {"BEH-01": "traced", "BEH-02": "traced", "BEH-03": "traced"})
    assert out.closure == "blocked" and any("BEH-03" in r for r in out.stop_reasons)


def test_must_ac_over_should_beh_stops():
    acc = "#### AC-01: a · verification: test\ntraces: [FR-01]\nscenarios: [BEH-01, BEH-02]\n\n#### AC-02: b · verification: test\ntraces: [FR-02]\nscenarios: [BEH-02]\n"
    g = cgr.build_graph(REQ, BEH, acc)
    out = ck.outcome(g, {"BEH-01": "traced", "BEH-02": "unconfirmed"})
    assert out.ac_status["AC-01"] == "unconfirmed"
    assert out.closure == "blocked" and any("AC-01" in r for r in out.stop_reasons)


def test_outcome_must_unconfirmed_stops_should_reports():
    g = cgr.build_graph(REQ, BEH, ACC)
    ok = ck.outcome(g, {"BEH-01": "traced", "BEH-02": "unconfirmed"})
    assert ok.closure == "traced" and ok.stop_reasons == []
    assert any("BEH-02" in r for r in ok.report_rows)
    stop = ck.outcome(g, {"BEH-01": "unconfirmed", "BEH-02": "traced"})
    assert stop.closure == "blocked" and any("BEH-01" in r for r in stop.stop_reasons)
    err = ck.outcome(g, {"BEH-01": "traced", "BEH-02": "error"})
    assert err.closure == "blocked"


def test_graph_errors_block():
    g = cgr.build_graph(REQ, BEH.replace("`traces: [FR-02]`", "`traces: []`"), ACC)
    assert ck.outcome(g, {"BEH-01": "traced", "BEH-02": "traced"}).closure == "blocked"
```

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/test_governance_criteria_check.py -q`
Expected: FAIL — module is missing.

- [ ] **Step 3: Implement**

```python
"""criteria_check — verification of criteria-closure/v1 response (spec §5.3) and outcome (§3.3).

Producer totals and AC statuses are not accepted: devtools recalculates from
its own bytes (definition completeness, function bodies, lock, content).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from governance import criteria_graph as cgr
from governance import criteria_tokens as ct

REASONS = {
    "unconfirmed": {"no-test", "no-product-execution", "subprocess-only", "not-passed", "nondeterministic"},
    "error": {"io", "runner"},
}
_ECHO = ("protocol", "owner_repo", "workstream", "code", "bundle_pin", "product_sha")
_LEVEL = ("product_roots", "environment", "content_sha256")


def expected_definitions(
    test_files: dict[str, str], code: str, beh_ids: list[str]
) -> dict[str, set[tuple[str, str]]]:
    """BEH → test definitions carrying its token (by devtools bytes)."""
    out: dict[str, set[tuple[str, str]]] = {b: set() for b in beh_ids}
    for path, src in test_files.items():
        for qn, tokens in ct.definition_tokens(src).items():
            for b in beh_ids:
                if f"{code}:{b}" in tokens:
                    out[b].add((path, qn))
    return out


def _traced_selector_findings(bid: str, s: dict, function_lines: dict[str, set[int]]) -> list[str]:
    out: list[str] = []
    runs = [r for r in s.get("runs", []) if r.get("phase") == "call"]
    if len(runs) < 2 or any(r.get("outcome") != "passed" for r in runs):
        out.append(f"{bid}: traced without two passed in call phase ({s.get('node_id')})")
    body = [p for p in s.get("product_lines", []) if p.get("line") in function_lines.get(p.get("file"), set())]
    if not body:
        out.append(f"{bid}: traced without executed product function body lines ({s.get('node_id')})")
    if s.get("subprocess") and not body:
        out.append(f"{bid}: traced with execution only in subprocess ({s.get('node_id')})")
    return out


def validate_response(
    request: dict, response: dict, *, expected: dict[str, set[tuple[str, str]]],
    function_lines: dict[str, set[int]], lock_sha: str, content_sha: str,
) -> list[str]:
    """Empty — response is valid; otherwise step failure reasons."""
    out: list[str] = []
    for key in _ECHO:
        if response.get(key) != request.get(key):
            out.append(f"echo {key} did not match request")
    if response.get("error") is not None or response.get("not_applicable") is not None:
        if response.get("beh"):
            out.append("error/not_applicable at response level together with beh")
        return out
    for key in _LEVEL:
        if key not in response:
            out.append(f"missing field {key}")
    env = response.get("environment") or {}
    if env.get("lock_sha256") != lock_sha:
        out.append("sha256 lock did not match")
    if response.get("content_sha256") != content_sha:
        out.append("content_sha256 did not match")
    code = request["code"]
    want = [c["id"] for c in request["test_criteria"]]
    got = [b.get("id") for b in response.get("beh", [])]
    if sorted(got) != sorted(want) or len(set(got)) != len(got):
        out.append(f"BEH set in response {got} ≠ request {want}")
        return out
    for b in response["beh"]:
        bid = b["id"].split(":", 1)[1]
        status, reason = b.get("status"), b.get("reason")
        if status == "traced":
            if reason is not None:
                out.append(f"{bid}: traced with reason")
        elif status in REASONS:
            if reason not in REASONS[status]:
                out.append(f"{bid}: {status} without valid reason")
            continue
        else:
            out.append(f"{bid}: status {status!r} outside dictionary")
            continue
        defs = {(s["definition"]["file"], s["definition"]["qualname"]) for s in b.get("selectors", [])}
        if defs != expected.get(bid, set()):
            out.append(f"{bid}: selector definitions {sorted(defs)} ≠ definitions with token {code}:{bid}")
        for s in b.get("selectors", []):
            out += _traced_selector_findings(bid, s, function_lines)
    return out


@dataclass(frozen=True)
class Outcome:
    closure: str
    beh_status: dict[str, str]
    ac_status: dict[str, str]
    stop_reasons: list[str] = field(default_factory=list)
    report_rows: list[str] = field(default_factory=list)


def outcome(graph: cgr.Graph, beh_status: dict[str, str]) -> Outcome:
    """Table §3.3: Must unconfirmed/error and any error — stop."""
    stops = [f"graph: {e}" for e in graph.errors] + [f"orphan: {o}" for o in cgr.orphan_findings(graph)]
    rows: list[str] = []
    for beh in cgr.test_behs(graph):
        st = beh_status.get(beh.id, "error")
        if st == "traced":
            continue
        line = f"{beh.id} ({beh.priority}): {st}"
        if st == "error" or beh.priority == "Must":
            stops.append(line)
        else:
            rows.append(line)
    acs = {a.id: cgr.derive_ac(a, graph, beh_status) for a in graph.acs.values()}
    for a in graph.acs.values():
        if a.priority == "Must" and acs[a.id] in ("unconfirmed", "error"):
            stops.append(f"{a.id} (Must): {acs[a.id]}")
    return Outcome("blocked" if stops else "traced", dict(beh_status), acs, stops, rows)


def parse_response(code: int, stdout: str, schema: dict | None) -> tuple[dict | None, str | None]:
    """First failure line §5.3: code, emptiness, JSON, schema (if vendored)."""
    import json

    import jsonschema

    if code not in (0, 3):
        return None, f"exit code {code} outside agreed 0/3"
    if not stdout.strip():
        return None, "response is empty"
    try:
        resp = json.loads(stdout)
    except json.JSONDecodeError as exc:
        return None, f"response not JSON: {exc}"
    if schema is not None:
        try:
            jsonschema.validate(resp, schema)
        except jsonschema.ValidationError as exc:
            return None, f"response does not match schema: {exc.message}"
    return resp, None
```

`function_lines` is built by the caller (Task 8) from its own bytes at `product_sha`: for each file in product roots — set of line numbers inside bodies of `FunctionDef`/`AsyncFunctionDef` (from `body[0].lineno` to `end_lineno`), not at module level and not in class bodies outside methods (G0 rev 8).

- [ ] **Step 4: Run the tests**

Run: `uv run pytest tests/test_governance_criteria_check.py -q`
Expected: PASS (17 negative rows + positive + outcome).

- [ ] **Step 5: Commit**

```bash
git add governance/criteria_check.py tests/test_governance_criteria_check.py
git commit -m "feat(governance): criteria_check — response verification §5.3 and outcome §3.3"
```

---

### Task 7: runner — schema 2 charter during authoring

**Files:**
- Modify: `governance/run_state.py` (class `RunState`: fields `code: str | None = None`, `plan_item: str | None = None`)
- Modify: `governance/spec_loop.py` (arguments `--code`, `--plan-item` for a new run)
- Modify: `governance/runner.py` — `_step_authoring` (after authoring the charter node) and commit path list
- Test: `tests/test_governance_runner.py`, `tests/test_governance_spec_loop.py`

**Interfaces:**
- Consumes: `charter_guard.stamp_charter`; `Ops.charter_codes_elsewhere(target_dir, repo_slug, base_ref, own_ws) -> dict[code, ws]` (collision prevention: live default tip + open candidate W1).
- Produces: a new run with `code`+`plan_item` produces a schema 2 charter (stamp also on resume path, idempotent); a code already taken on the live tip or in an open W1 — `stopped_preflight` before the stamp; unavailability of the fact — also a stop. **Revision after review 7–8** — code in commit `1a8db90`; regression on real git — `tests/test_governance_waves_realgit.py`. Run without them — previous behavior (schema 1), so live and historical runs do not break.

- [ ] **Step 1: Write the failing tests**

In `tests/test_governance_runner.py` next to existing `_step_authoring` tests (grep `_step_authoring`) — following the nearest test using `FakeOps` and a temporary target:

```python
def test_authoring_stamps_schema2_charter_and_registers_code(tmp_path):
    state, ops = <build like the nearest _step_authoring test>, 
    state.code, state.plan_item = "ENC", "todo://devtools/oracle"
    runner._step_authoring(state, ops)
    charter = (Path(state.target_dir) / state.bundle_dir / "00-charter.md").read_text()
    assert charter_guard.read_charter(charter) == charter_guard.Charter(2, "ENC", "todo://devtools/oracle")
    reg = charter_guard.load_registry((Path(state.target_dir) / "workstreams/codes.toml").read_text())
    assert reg["ENC"]["workstream"] == state.ws_id


def test_authoring_without_code_keeps_schema1(tmp_path):
    state, ops = <same>
    runner._step_authoring(state, ops)
    charter = (Path(state.target_dir) / state.bundle_dir / "00-charter.md").read_text()
    assert charter_guard.read_charter(charter).schema == 1
```

In `tests/test_governance_spec_loop.py`: `--code ENC --plan-item todo://devtools/oracle` end up in `RunState` of the new run; `--code enc` → `SpecLoopError` with "CODE".

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/test_governance_runner.py tests/test_governance_spec_loop.py -q -k "schema2 or schema1 or plan_item or code"`
Expected: FAIL — fields/arguments missing.

- [ ] **Step 3: Implement**

`RunState`: two fields with default value `None` (`run_state.save/load` serialization already works via `dataclasses.asdict`/constructor — verify that if loading is strict about keys, missing ones are accepted as `None`).

`spec_loop.py`: `parser.add_argument("--code")`, `parser.add_argument("--plan-item")`; when creating a new run validate `charter_guard.CODE_RE`/`PLAN_ITEM_RE` (error — `SpecLoopError` with text "CODE ^[A-Z]{2,6}$" / "plan_item todo://<repo>/<id>") and pass to `RunState`.

`runner._step_authoring`: immediately after the `charter` node is written by authoring (branch where `00-charter.md` is written), when `state.code and state.plan_item`:

```python
        charter_path = Path(state.target_dir) / state.bundle_dir / "00-charter.md"
        charter_path.write_text(
            charter_guard.stamp_charter(
                charter_path.read_text(encoding="utf-8"),
                code=state.code, plan_item=state.plan_item,
            ),
            encoding="utf-8",
        )
        registry = Path(state.target_dir) / charter_guard.REGISTRY_PATH
        registry.parent.mkdir(parents=True, exist_ok=True)
        current = registry.read_text() if registry.exists() else ""
        if state.code not in charter_guard.load_registry(current):
            registry.write_text(charter_guard.register_code(
                current, code=state.code, ws_id=state.ws_id,
                approved=datetime.date.today().isoformat(),
            ))
```

and add `charter_guard.REGISTRY_PATH` to the list of paths that `_step_commit` passes to `ops.commit_paths` for the charter wave (grep `commit_paths(` in runner.py; registry path — only when `state.code`). Taken code (`ValueError` from `register_code`) — `_stop_with_comment(state, ops, "stopped_preflight", f"code {state.code} taken: …")`.

Ruling note: `approved` = authoring stamp date, not the approval merge date — the registry records code reservation; immutability is checked by `charter_guard` on every PR.

- [ ] **Step 4: Run the tests**

Run: `uv run pytest tests/test_governance_runner.py tests/test_governance_spec_loop.py -q`
Expected: PASS, including all previous tests (runs without `--code` are unchanged).

- [ ] **Step 5: Commit**

```bash
git add governance/run_state.py governance/spec_loop.py governance/runner.py tests/test_governance_runner.py tests/test_governance_spec_loop.py
git commit -m "feat(runner): schema 2 charter — code and plan_item during authoring, code registry entry"
```

---

### Task 8: `criteria_close` — closure command (slice 1)

**Files:**
- Create: `governance/criteria_close.py`
- Modify: `governance/ops.py` (Protocol + `RealOps`: `criteria_verify(target_dir: str, request_path: str) -> tuple[int, str]`)
- Modify: `Makefile` (target `criteria-close`, help line)
- Test: `tests/test_governance_criteria_close.py`

**Interfaces:**
- Consumes: `run_state.load(run_id) -> RunState`, `runner._verified_result_sha(state) -> str | None`, `charter_guard.read_charter`, `criteria_graph.build_graph/test_behs`, `criteria_check.expected_definitions/validate_response/outcome/parse_response`, `criteria_contract.read_min_version/oracle_available/vendored`, `governance.frontmatter.join_frontmatter`, `task_bridge.spec_runner_version`, `spec_runner_contract.target_selector_policy`, `Ops.create_pr/review/merge/find_pr/push_branch/commit_paths/ensure_branch/head_sha`.
- Produces:
  - `decide_not_applicable(charter: Charter, selector_policy, installed: str | None, minimum: MinVersion, *, is_vendored: bool) -> str | None` (`schema-1` · `language` · `spec-runner-version` · `None`)
  - `render_closure(outcome_or_na, *, ws_id, code, bundle_pin, product_sha, response_sha: str | None, spec_runner_version: str | None, host: str) -> str` — text of `90-acceptance-closure.md` with frontmatter `closure`, `not_applicable_reason`, `human_pending`, `spec_runner_version`, `host`, `bundle_pin`, `product_sha`, counters and table
  - `run(run_id: str, ops: Ops, *, product_sha: str | None = None) -> int` — 0 = closure file published (any `closure`), 2 = step failure (invalid response, no pin), 6 = key already measured
  - State: `out/criteria-close/<run_id>/state.json` — `{"measured": {"<bundle_pin>:<content_sha>": "<closure>"}, "pending": {...write-ahead...}}`

- [ ] **Step 1: Write the failing tests**

```python
"""criteria_close: slice 1 — not-applicable, duplicate key, closure file, publication."""
from __future__ import annotations

from governance import charter_guard as cg
from governance import criteria_close as cc
from governance import criteria_contract as ctr

MIN = ctr.MinVersion("4.3.0")


def test_not_applicable_order():
    ch1 = cg.Charter(1, None, None)
    ch2 = cg.Charter(2, "ENC", "todo://devtools/x")
    assert cc.decide_not_applicable(ch1, None, "9.9.9", MIN, is_vendored=True) == "schema-1"
    exunit = type("P", (), {"name": "exunit"})()
    assert cc.decide_not_applicable(ch2, exunit, "9.9.9", MIN, is_vendored=True) == "language"
    assert cc.decide_not_applicable(ch2, None, "9.9.9", MIN, is_vendored=False) == "spec-runner-version"
    assert cc.decide_not_applicable(ch2, None, "4.2.0", MIN, is_vendored=True) == "spec-runner-version"
    assert cc.decide_not_applicable(ch2, None, "4.3.0", MIN, is_vendored=True) is None


def test_closure_file_frontmatter_records_version_and_host():
    text = cc.render_closure("spec-runner-version", ws_id="ws", code=None, bundle_pin="p" * 40,
                             product_sha="s" * 40, response_sha=None,
                             spec_runner_version="4.2.0", host="pr0sto.net")
    assert "closure: not-applicable" in text and "not_applicable_reason: spec-runner-version" in text
    meta, _ = split_frontmatter(text)  # parseable — no bare "-"
    assert meta["spec_runner_version"] == "4.2.0" and meta["host"] == "pr0sto.net"
    assert meta["code"] is None and meta["response_sha256"] is None
    assert "Oracle not applicable" in text


def test_remeasure_same_key_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(cc, "STATE_ROOT", tmp_path)
    cc._record_measured("run-1", "PIN:CONTENT", "blocked")
    assert cc._already_measured("run-1", "PIN:CONTENT") == "blocked"
    assert cc._already_measured("run-1", "PIN:OTHER") is None


def test_run_publishes_not_applicable_closure_for_schema1(<FakeOps-based fixture: completed run state with schema-1 bundle>):
    rc = cc.run("run-1", ops)
    assert rc == 0
    assert ops.existing_prs  # PR created (FakeOps.create_pr writes existing_prs)
    assert any("90-acceptance-closure.md" in p for p in ops.committed[-1][1])
    assert any(c[0] == "review" for c in ops.calls)  # scope attestation
    assert ops.merged  # agent merge
```

(Fixture for the last test — `FakeOps` from `tests/test_governance_runner.py` as-is: it already writes `existing_prs` (create_pr), `committed` (commit_paths), `calls` with `("review", pr)` and `merged`; its `reviews` field — different (returns `pr_reviews`), do not use; `run_state` is replaced via `monkeypatch.setattr(cc.run_state, "load", lambda rid: state)`, `runner._verified_result_sha` — `lambda s: "p"*40`.)

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/test_governance_criteria_close.py -q`
Expected: FAIL — module is missing.

- [ ] **Step 3: Implement**

```python
"""criteria_close — workstream closure by bundle oracle, slice 1 (spec §7.1).

Measurement (spec-runner verify --criteria) → verification (§5.3) → outcome (§3.3) →
closure file `workstreams/<ws>/spec/90-acceptance-closure.md` via agent PR
(created by operator account, scope attestation by ai-prosto, merge via merge-pr.sh).
No revisions, signature or stamp — that is slice 2. No bypass flag and there must not be one (spec §3.3).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import socket
import sys
from pathlib import Path

from governance import charter_guard, criteria_check, criteria_contract, criteria_graph
from governance import run_state, runner, spec_runner_contract, task_bridge
from governance.frontmatter import join_frontmatter, split_frontmatter
from governance.ops import Ops, RealOps

STATE_ROOT = Path(__file__).resolve().parent.parent / "out" / "criteria-close"
CLOSURE_NAME = "90-acceptance-closure.md"


def decide_not_applicable(charter, selector_policy, installed, minimum, *, is_vendored) -> str | None:
    """Order: schema 1 → language → oracle availability (vendoring and machine version)."""
    if charter.schema != 2:
        return "schema-1"
    if selector_policy is not None and selector_policy.name != "pytest":
        return "language"
    if not criteria_contract.oracle_available(installed, minimum, is_vendored=is_vendored):
        return "spec-runner-version"
    return None


def _state_path(run_id: str) -> Path:
    return STATE_ROOT / run_id / "state.json"


def _load(run_id: str) -> dict:
    p = _state_path(run_id)
    return json.loads(p.read_text()) if p.exists() else {"measured": {}}


def _save(run_id: str, data: dict) -> None:
    p = _state_path(run_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True))
    tmp.replace(p)


def _already_measured(run_id: str, key: str) -> str | None:
    return _load(run_id)["measured"].get(key)


def _record_measured(run_id: str, key: str, closure: str) -> None:
    data = _load(run_id)
    data["measured"][key] = closure
    _save(run_id, data)


def render_closure(result, *, ws_id, code, bundle_pin, product_sha, response_sha,
                   spec_runner_version, host) -> str:
    """Text of the closure file; result — Outcome or string not-applicable reason.

    Frontmatter is written by `join_frontmatter` (yaml.safe_dump): missing
    value — YAML null, not bare `-` (which split_frontmatter cannot parse).
    """
    meta: dict = {"workstream": ws_id, "code": code, "bundle_pin": bundle_pin,
                  "product_sha": product_sha, "response_sha256": response_sha,
                  "spec_runner_version": spec_runner_version, "host": host}
    if isinstance(result, str):
        meta.update(closure="not-applicable", not_applicable_reason=result, human_pending=0)
        body = [f"Oracle not applicable: `{result}` (spec §3.6). No criteria acceptance."]
    else:
        human = sum(1 for s in result.ac_status.values() if s == "human")
        traced = sum(1 for s in result.beh_status.values() if s == "traced")
        meta.update(closure=result.closure, human_pending=human)
        body = [
            f"Traced {traced} of {len(result.beh_status)} test criteria; awaiting human: {human}.",
            "`traced` does not assert that the test can fail (spec §4.1).",
            "", "## Stop", *([f"- {r}" for r in result.stop_reasons] or ["- none"]),
            "", "## Report", *([f"- {r}" for r in result.report_rows] or ["- none"]),
            "", "## AC", *[f"- {k}: {v}" for k, v in sorted(result.ac_status.items())],
        ]
    return join_frontmatter(meta, "# Workstream Closure\n\n" + "\n".join(body) + "\n")


def _publish(state, ops: Ops, text: str, closure: str) -> int:
    """Agent PR of the closure file: write-ahead branch, attestation, merge."""
    rel = f"{state.bundle_dir}/{CLOSURE_NAME}"
    branch = f"criteria-close/{state.ws_id}"
    existing = ops.find_pr(state.repo_slug, branch)
    if existing is None:
        ops.ensure_branch(state.target_dir, branch)
        (Path(state.target_dir) / rel).write_text(text, encoding="utf-8")
        ops.commit_paths(state.target_dir, [rel], f"criteria-close: {state.ws_id} — {closure}")
        ops.push_branch(state.target_dir, branch)
        pr = ops.create_pr(state.target_dir, state.repo_slug, branch,
                           f"criteria-close: {state.ws_id} — {closure}",
                           f"Workstream closure file (oracle slice 1). closure: {closure}.",
                           "criteria-close")
    else:
        pr = existing
    if ops.review(state.repo, pr) != 0:
        return 2
    head = ops.head_sha(state.target_dir, branch)
    return 0 if ops.merge(state.repo, pr, head) == 0 else 2
```

Remainder of `run(...)` (in the same file):

```python
def run(run_id: str, ops: Ops, *, product_sha: str | None = None) -> int:
    state = run_state.load(run_id)
    if state.status != "completed":
        print(f"criteria-close: run {run_id} has status {state.status!r}, need completed")
        return 2
    bundle_pin = runner._verified_result_sha(state)
    if bundle_pin is None:
        print("criteria-close: run has no result identity (finalize) — pin unknown")
        return 2
    bundle = Path(state.target_dir) / state.bundle_dir
    charter = charter_guard.read_charter((bundle / "00-charter.md").read_text(encoding="utf-8"))
    product_sha = product_sha or ops.head_sha(state.target_dir, "HEAD")
    installed = task_bridge.spec_runner_version()
    host = socket.gethostname()
    na = decide_not_applicable(
        charter, spec_runner_contract.target_selector_policy(state.target_dir),
        installed, criteria_contract.read_min_version(),
        is_vendored=criteria_contract.vendored(),
    )
    if na is not None:
        text = render_closure(na, ws_id=state.ws_id, code=charter.code,
                              bundle_pin=bundle_pin, product_sha=product_sha, response_sha=None,
                              spec_runner_version=installed, host=host)
        return _publish(state, ops, text, "not-applicable")
    return _measure_and_publish(state, ops, charter, bundle, bundle_pin, product_sha)
```

`_measure_and_publish` (same file) — unreachable before spec-runner release, but implemented in full and covered by a test with a substituted `ops.criteria_verify`:
1. `graph = criteria_graph.build_graph(<10>, <15>, <25>)` from bundle node texts;
2. `content_sha` = sha256 over sorted (path, bytes) of all `*.py` under `tests/` and product roots (product roots — unavailable from the response before the call, so key first by `tests/` + all tracked `*.py` outside `tests/`; ruling: this is a superset of product roots — stricter, not weaker); `key = f"{bundle_pin}:{content_sha}"`; `_already_measured` → return 6 with message "key measured (§3.1 G6): update the product";
3. request §5.1 → file in `STATE_ROOT/run_id/request.json`; `code, out = ops.criteria_verify(state.target_dir, request_path)`;
4. `response, why = criteria_check.parse_response(code, out, schema)` (`schema` — `response.schema.json` of vendored contract or `None`); `why` → print and 2 (repeat); response with `error` at response level (code 3) → `closure: blocked`; `expected` via `criteria_check.expected_definitions` over `tests/**/*.py`; `function_lines` — by AST of product roots from the response; `lock_sha` — sha256 of `uv.lock`; `problems = criteria_check.validate_response(...)` → non-empty: print and 2;
5. `beh_status = {b["id"].split(":")[1]: b["status"] for b in response["beh"]}`; `result = criteria_check.outcome(graph, beh_status)`; `_record_measured(run_id, key, result.closure)`; `render_closure(result, …, spec_runner_version=installed, host=host)`; `_publish(...)`.

`RealOps.criteria_verify`: `subprocess.run(["spec-runner", "verify", "--criteria", "--request", request_path, "--json"], cwd=target_dir, capture_output=True, text=True)` → `(returncode, stdout)`.

`main()`: `--run` (required), `--product-sha`; `return run(args.run, RealOps(), product_sha=args.product_sha)`. Makefile:

```make
criteria-close: ; @uv run --frozen python -m governance.criteria_close $(ARGS)
```

and help line: `make criteria-close ARGS='--run <id> [--product-sha <sha>]' — workstream closure by bundle oracle (slice 1: closure file via agent PR; no bypass flag)`.

- [ ] **Step 4: Run the tests**

Run: `uv run pytest tests/test_governance_criteria_close.py -q`
Expected: PASS. Add a `_measure_and_publish` test with `ops.criteria_verify` returning `(0, json.dumps(GOOD-like response))` — `closure: traced`, and with a response where Must-BEH is `unconfirmed` — `closure: blocked` (file is published in both cases), and a repeat of the same key → 6 without calling `criteria_verify`.

- [ ] **Step 5: Commit**

```bash
git add governance/criteria_close.py governance/ops.py Makefile tests/test_governance_criteria_close.py
git commit -m "feat(governance): criteria-close — workstream closure, slice 1"
```

---

### Task 9: `[x]` gate — `closure_gate` and CI steps (separate PR, merged by human)

**Files:**
- Create: `governance/closure_gate.py`
- Test: `tests/test_governance_closure_gate.py`
- Modify: `.github/workflows/ci.yml` (steps `charter_guard` and `closure_gate`) — **in a separate PR after merging Tasks 1–8**: touches `.github/`, merged by human

**Interfaces:**
- Consumes: `charter_guard.read_charter/PLAN_ITEM_RE`, `criteria_contract.vendored`, `governance.frontmatter.split_frontmatter`.
- Produces:
  - `gate_findings(repo: Path, *, is_vendored: bool) -> tuple[list[str], list[str]]` → (errors, warnings). The CI gate does not depend on the machine's spec-runner: blocking `not-applicable: spec-runner-version` — based on repo data (contract is vendored), version and `host` from the closure file are printed in the warning/error.
  - CLI `python -m governance.closure_gate --repo .` → exit 1 on errors; warnings are printed with a count.

- [ ] **Step 1: Write the failing tests (table §7.1)**

```python
"""closure_gate: [x] plan item requires a closure file (spec §7.1)."""
from __future__ import annotations

from pathlib import Path

import pytest

from governance import closure_gate as g

CH2 = "---\nschema: 2\ncode: {code}\nplan_item: todo://repo/{item}\n---\n"


def make(tmp_path: Path, *, done: bool, closure: str | None, item="oracle", ws="ws-a", code="ENC") -> Path:
    repo = tmp_path / "repo"
    (repo / f"workstreams/{ws}/spec").mkdir(parents=True, exist_ok=True)
    (repo / f"workstreams/{ws}/spec/00-charter.md").write_text(CH2.format(code=code, item=item))
    mark = "x" if done else " "
    (repo / "TODO.md").write_text(f"- [{mark}] item @id:{item}\n")
    if closure is not None:
        (repo / f"workstreams/{ws}/spec/90-acceptance-closure.md").write_text(f"---\n{closure}\n---\n")
    return repo


NA_SR = "closure: not-applicable\nnot_applicable_reason: spec-runner-version\nspec_runner_version: 4.2.0\nhost: mac"


@pytest.mark.parametrize("closure,is_vendored,red", [
    (None, False, True),
    ("closure: blocked", False, True),
    ("closure: traced\nhuman_pending: 0", False, False),
    ("closure: not-applicable\nnot_applicable_reason: schema-1", True, False),
    (NA_SR, False, False),
    (NA_SR, True, True),
])
def test_gate_table(tmp_path, closure, is_vendored, red):
    errors, _ = g.gate_findings(make(tmp_path, done=True, closure=closure), is_vendored=is_vendored)
    assert bool(errors) is red


def test_na_version_names_version_and_host_in_error_and_warning(tmp_path):
    errors, _ = g.gate_findings(make(tmp_path, done=True, closure=NA_SR), is_vendored=True)
    assert any("4.2.0" in e and "mac" in e for e in errors)
    _, warns = g.gate_findings(make(tmp_path, done=True, closure=NA_SR), is_vendored=False)
    assert any("4.2.0" in w and "mac" in w for w in warns)


def test_language_is_green_with_visible_warning(tmp_path):
    na = "closure: not-applicable\nnot_applicable_reason: language"
    errors, warns = g.gate_findings(make(tmp_path, done=True, closure=na), is_vendored=True)
    assert errors == [] and any("language" in w for w in warns)


def test_gate_reads_a_real_rendered_closure(tmp_path):
    from governance import criteria_close
    repo = make(tmp_path, done=True, closure=None)
    text = criteria_close.render_closure(
        "spec-runner-version", ws_id="ws-a", code=None, bundle_pin="p" * 40,
        product_sha="s" * 40, response_sha=None, spec_runner_version=None, host="mac")
    (repo / "workstreams/ws-a/spec/90-acceptance-closure.md").write_text(text)
    errors, warns = g.gate_findings(repo, is_vendored=False)
    assert errors == [] and warns


def test_open_item_is_not_checked(tmp_path):
    errors, _ = g.gate_findings(make(tmp_path, done=False, closure=None), is_vendored=False)
    assert errors == []


def test_warnings_visible_for_human_pending(tmp_path):
    _, warns = g.gate_findings(make(tmp_path, done=True, closure="closure: traced\nhuman_pending: 2"),
                               is_vendored=False)
    assert any("human" in w for w in warns)


def test_two_charters_same_item_both_checked(tmp_path):
    repo = make(tmp_path, done=True, closure="closure: traced\nhuman_pending: 0")
    make(tmp_path, done=True, closure=None, ws="ws-b", code="ABC")
    errors, _ = g.gate_findings(repo, is_vendored=False)
    assert any("ws-b" in e for e in errors)
```

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/test_governance_closure_gate.py -q`
Expected: FAIL — module is missing.

- [ ] **Step 3: Implement**

```python
"""closure_gate — slice 1 stop consumer: [x] plan item requires closure.

Spec §7.1: item @id:X is checked [x], and repo has a schema 2 charter with
plan_item todo://<repo>/X → 90-acceptance-closure.md must exist alongside it
and not be in state blocked. Gate lives in CI of the owner repo; check-plan-fields.py
(sensor without CI) may show the same only as a warning.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from governance import charter_guard, criteria_contract
from governance.frontmatter import split_frontmatter

_DONE = re.compile(r"^\s*- \[x\].*?@id:([A-Za-z0-9_.-]+)", re.M)


def gate_findings(repo: Path, *, is_vendored: bool) -> tuple[list[str], list[str]]:
    todo = repo / "TODO.md"
    done = set(_DONE.findall(todo.read_text())) if todo.exists() else set()
    errors: list[str] = []
    warns: list[str] = []
    for charter_path in sorted(repo.glob("workstreams/*/spec/00-charter.md")):
        ch = charter_guard.read_charter(charter_path.read_text())
        if ch.schema != 2 or not ch.plan_item:
            continue
        m = charter_guard.PLAN_ITEM_RE.match(ch.plan_item)
        if m is None or m.group(2) not in done:
            continue
        ws = charter_path.parent.parent.name
        closure_path = charter_path.parent / "90-acceptance-closure.md"
        if not closure_path.exists():
            errors.append(f"@id:{m.group(2)} [x], but {ws} has no closure file")
            continue
        meta, _ = split_frontmatter(closure_path.read_text())
        state = meta.get("closure")
        if state == "blocked":
            errors.append(f"@id:{m.group(2)} [x], but closure of {ws} is blocked")
        elif state == "traced":
            if int(meta.get("human_pending", 0)) > 0:
                warns.append(f"{ws}: human_pending={meta['human_pending']} — signature in slice 2")
        elif state == "not-applicable":
            reason = meta.get("not_applicable_reason")
            where = f"spec-runner {meta.get('spec_runner_version')} on {meta.get('host')}"
            if reason == "spec-runner-version" and is_vendored:
                errors.append(f"{ws}: not-applicable spec-runner-version ({where}) with vendored contract — re-run closure on machine with spec-runner ≥ min")
            elif reason == "spec-runner-version":
                warns.append(f"{ws}: oracle not applicable (spec-runner-version, {where})")
            else:
                warns.append(f"{ws}: oracle not applicable ({reason})")
        else:
            errors.append(f"{ws}: closure {state!r} outside dictionary traced|blocked|not-applicable")
    return errors, warns


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="closure_gate")
    parser.add_argument("--repo", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    errors, warns = gate_findings(args.repo.resolve(), is_vendored=criteria_contract.vendored())
    for w in warns:
        print(f"closure_gate: warning: {w}")
    if warns:
        print(f"closure_gate: {len(warns)} warnings")
    for e in errors:
        print(f"closure_gate: error: {e}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run the tests**

Run: `uv run pytest tests/test_governance_closure_gate.py -q`
Expected: PASS.

- [ ] **Step 5: Commit (in the code branch), then CI in a separate PR**

```bash
git add governance/closure_gate.py tests/test_governance_closure_gate.py
git commit -m "feat(governance): closure_gate — [x] plan item requires closure file"
```

Separate branch after code merge, `.github/workflows/ci.yml`, after the `make plan-check-selftest` step:

```yaml
      - run: uv run --frozen python -m governance.charter_guard --repo . --base "origin/${{ github.base_ref || 'master' }}"
      - run: uv run --frozen python -m governance.closure_gate --repo .
      - run: uv run --frozen python -c "import sys; from governance.criteria_contract import integrity_findings as f; r=f(); print(*r, sep='\n'); sys.exit(1 if r else 0)"
      - uses: actions/checkout@<same SHA as the first checkout in ci.yml>
        with: { repository: andrei-shtanakov/spec-runner, path: spec-runner-upstream, fetch-depth: 0 }
      - run: uv run --frozen python -c "import sys; from pathlib import Path; from governance.criteria_contract import CONTRACT_DIR, drift_findings as f; e,n=f(CONTRACT_DIR, Path('spec-runner-upstream'), ci=True); print(*e, *n, sep='\n'); sys.exit(1 if e else 0)"
```

(checkout of spec-runner upstream — second vendoring guarantee, drift; while the contract is not vendored, the step is a no-op. `actions/checkout` for `--base` needs `fetch-depth: 0` or an explicit `git fetch origin <base>` — add a step `git fetch --depth=1 origin "${{ github.base_ref || 'master' }}"` before `charter_guard`). PR is marked for human merge (touches `.github/`).

---

### Task 10: documentation, plan, steward ticket

**Files:**
- Modify: `CLAUDE.md` (row in the tools table: `criteria-close`, `charter_guard`, `closure_gate`)
- Modify: `TODO.md` (DarkFactory section: item `@id:bundle-docs-as-oracle` — link to spec and plan; new items `@id:bundle-oracle-slice1` and `@id:bundle-oracle-slice2`; waiting for spec-runner — `@blocked_by:spec-runner#603` on the live acceptance item of slice 1)
- External action: inbox issue in steward (spec §6: BEH parser `kind: unit` and suffix `[a-z]`, gate `schema: 2`/`code:`/`plan_item`/registry or vendoring `charter_guard`, orphans §1.7, note "product text property → `kind: manual`" in the 15-behaviour-spec template)

- [ ] **Step 1:** Edits to `CLAUDE.md` and `TODO.md` per the list above (item format — same as neighboring `TODO.md` items, tags on the same line as the checkbox).
- [ ] **Step 2:** `uv run --frozen python ./check-plan-fields.py --selftest` and `make plan-check` — no new errors for devtools.
- [ ] **Step 3:** Commit:

```bash
git add CLAUDE.md TODO.md
git commit -m "docs: bundle oracle — slice 1 in CLAUDE.md and TODO.md"
```

- [ ] **Step 4:** Steward ticket — `gh issue create -R andrei-shtanakov/steward --label inbox` with `slug: bundle-oracle-parsers`, `from: devtools`, §6 items and a link to the spec by commit; record the number in the `TODO.md` item (`@blocked_by:steward#N` where we are waiting).

---

## Slice 1 acceptance (not part of plan execution)

Slice 1 is closed only by a live run on spec-runner ≥ X (after spec-runner#603 and the PR vendoring schemas, `PIN` and `manifest.json`): items 1–4 of spec §8.4 and a red `[x]` gate with `closure: blocked`. Until then the code may be merged, but the item `@id:bundle-oracle-slice1` is not closed.
