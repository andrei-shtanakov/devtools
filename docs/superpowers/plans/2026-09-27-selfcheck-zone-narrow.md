# selfcheck zone-narrow — Implementation Plan (spec rev 5.8)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** an unresolved-launch zone without a literal suffix stops exempting from dead and gives a P7 cap. Manual tools are declared in `[[operator]]` and become roots. TODO item — `selfcheck-zone-narrow`.

**Architecture:** targeted changes to S1 and S2:
- `Zone.suffix`;
- `NodeFacts.dir_zone` and P7 cap in `classify`;
- `Config.operator`;
- `RepoTarget.operator`;
- `usage-graph` — roots from `operator`, finding `selfcheck/operator-missing`, hint in `suggestion` for `doc-only`.

**Tech Stack:** Python ≥3.12, pytest. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-09-25-selfcheck-design.md`, **rev 5.8**:
§2.3 (step 2, P7, D10/D10b/D17), §3.2.2, §3.2.3, §3.2.5, §4.3 (config hash).

## Genre

Like the S1 and S2 plans:
- **Normative:** test (full code below), "Interfaces", Global Constraints, traceability table.
- **Non-normative:** sketches.
- **Red phase run** 2026-09-27 (after pair review round 1): build fails on `NodeFacts.__init__() got an unexpected keyword argument 'dir_zone'`; ruff clean. The reviewer assembled the implementation from the sketch in a scratch copy: test passes, and in the S1/S2 suite only `logic_version == 2` fails (named above).

## Global Constraints

- `USAGE_GRAPH.logic_version` = 3: dead logic changes, the comparability key must see this (§4.3).
- Behavior that does not change:
  - zones with literal suffix — still an exemption (D10);
  - `usage-graph/unresolved-exec` finding on the caller is preserved for both zone kinds;
  - zone composition (graph) does not change, so S1 graph-level tests (`test_graph_resolver`, `test_graph_final_review`) remain valid.
- In `tests/selfcheck/test_graph_final_review.py` the `protected()` helper docstring "inside an unresolved-launch zone" no longer means "not a dead candidate". Fix to "in a zone (a suffix zone exempts, a caller-dir zone caps at P7 — never confirmed)"; do not change assertions. Read `test_form_is_never_a_false_dead` as "never a false `confirmed`": C1 a and f forms in rev 5.8 give dead `likely` with P7 — pinning this is deferred together with #410, not in this task.
- **Normative test change for S2:** `tests/selfcheck/test_fleet_run.py::test_usage_graph_logic_version_bumped` expects `2` → `3` (logic changes again, §4.3). This is the only S1/S2 test that changes.
- `[[operator]]` applies only to its own repo (field `repo`): an entry for another repo does not make a same-name file a root and does not give `operator-missing` (pair review r1, M1).
- Everything else — same as S1 and S2: absolute paths, `ruff`/`pyrefly` green, no `_cowork_output`.

## Interfaces (normative)

```python
# selfcheck/graph/model.py
@dataclass(frozen=True)
class Zone:
    caller: Location
    members: frozenset[str]
    reason: str
    suffix: bool = False          # True: literal-suffix zone (exempts); False: caller dir (P7)

# selfcheck/graph/classify.py
@dataclass(frozen=True)
class NodeFacts:
    ...                           # unchanged fields, then
    dir_zone: bool = False        # → cap "P7" (after P5/P6)
    # (no new classify parameter: operator roots arrive as Node.root in the graph)
    # in_zone = member of a suffix zone; dir_zone = member of a caller-dir zone only
    # doc-only dead: suggestion mentions "[[operator]]"

# selfcheck/config.py
@dataclass(frozen=True)
class OperatorEntry:
    repo: str      # the manifest git_dir, exact; unknown to the manifest → exit 4 (checked in main)
    path: str      # from that repo's root, exact
    reason: str
@dataclass(frozen=True)
class Config:
    ...
    operator: tuple[OperatorEntry, ...] = ()   # [[operator]]; missing repo|path|reason → ConfigError
    # Config.sha1 already covers the whole file

# selfcheck/probes/base.py
class RepoTarget:
    ...
    operator: tuple[str, ...] = ()   # paths of THIS repo's [[operator]] entries
def _analyzer_config_hash(target) -> str   # material gains "operator": sorted(target.operator)
                                           # (paths of this repo; a reason edit is not a new key)

# selfcheck/graph/probe.py — USAGE_GRAPH.logic_version = 3
#   operator paths become roots IN THE GRAPH (Node replaced with root=True), so
#   classify and graph_payload both see them (payload "root": true); file roots
#   never get root-stale (§3.2.2 applies root-stale to non-file roots only)
#   for path in target.operator not in target.corpus:
#     Finding(rule="selfcheck/operator-missing", category="selfcheck", severity="medium",
#             confidence=CONFIRMED, owner_repo=repo, anchor=f"probe:{repo}#usage-graph",
#             locations=[Location(path, 1)], text_key=path,
#             suggestion="remove the [[operator]] entry or restore the file")
#   (a probe: anchor — its fate follows usage-graph@repo, independent of the --config path)

# selfcheck/run.py — after load_manifest: an [[operator]] repo not in the manifest's
#   git_dirs → ConfigError → exit 4; then
#   RepoTarget(..., operator=tuple(o.path for o in config.operator if o.repo == repo.name))
```

## Traceability table

| Spec | Requirement | Test |
|---|---|---|
| §2.3 step 2, D10 | suffix zone exempts | `test_p7_matrix[D10]`, `test_caller_dir_zone_caps_instead_of_exempting` (`kit/local.sh`) |
| §2.3 P7, D10b | dir zone → dead `likely`, cap P7; P7 combines with P5 | `test_p7_matrix[D10b]`, `[P7+P5]`, `test_caller_dir_zone_caps_instead_of_exempting` |
| §3.2.3 | zone kind is recorded; P7 does not depend on `fleet` (`complete` in test, but still `likely`); `unresolved-exec` preserved | `test_zone_kind_is_recorded`, `test_caller_dir_zone_caps_instead_of_exempting` |
| §3.2.5, D17 | `[[operator]]` — root (and in payload) | `test_operator_entry_is_a_root`, `test_run_reads_operator_from_config` |
| §3.2.5 | applies only to its own `repo` | `test_operator_entries_apply_to_their_repo_only` |
| §3.2.5 | entry without `repo`/`path`/`reason` or with `repo` outside manifest → code 4 | `test_operator_config_parsing`, `test_run_reads_operator_from_config` |
| §3.2.5 | entry pointing to missing path → `selfcheck/operator-missing` | `test_operator_on_a_missing_path_is_a_finding` |
| §3.2.5 | README does not replace the role: `doc-only` stays `candidate`, hint only on `doc-only` | `test_doc_only_dead_hints_at_operator` |
| §4.3 | `[[operator]]` in config hash; `logic_version` 3 | `test_operator_enters_the_analyzer_config_hash`, `test_usage_graph_logic_version_is_3` |
| acceptance | on devtools | Task 2 |

---

### Task 1: P7, zone kind, `[[operator]]`

**Files:**
- Modify: `selfcheck/graph/model.py`, `selfcheck/graph/resolver.py` (`_zone`
  gets `suffix=bool(pattern)`), `selfcheck/graph/classify.py`,
  `selfcheck/config.py`, `selfcheck/probes/base.py`,
  `selfcheck/graph/probe.py`, `selfcheck/run.py`,
  `tests/selfcheck/test_graph_final_review.py` (docstring only),
  `tests/selfcheck/test_fleet_run.py` (`logic_version` 2 → 3);
- Test: `tests/selfcheck/test_zone_narrow.py`.

- [ ] **Step 1: test:**

```python
"""zone-narrow (spec rev 5.8): caller-dir zone → cap P7; [[operator]] roots (§2.3, §3.2.3, §3.2.5)."""

from __future__ import annotations

from pathlib import Path

import pytest

from selfcheck.config import ConfigError, load_config
from selfcheck.corpus import list_corpus, materialize, release
from selfcheck.env import EnvInfo
from selfcheck.graph.build import build_graph
from selfcheck.graph.classify import NodeFacts, Surface, dead_confidence
from selfcheck.graph.probe import USAGE_GRAPH
from selfcheck.model import Confidence
from selfcheck.probes.base import (
    ProbeResult,
    RepoTarget,
    _analyzer_config_hash,
    canary_files,
    run_probe,
)
from selfcheck.roles import role_of
from selfcheck.run import main
from tests.selfcheck.helpers import (
    NOW,
    ago,
    fleet_ws,
    make_repo,
    plist_dir,
    workspace,
    write,
)

FULL = Surface("complete", "/sched", [])
L = Confidence.LIKELY

RUNNER = (
    "import subprocess\n\ndef run(cfg):\n"
    "    subprocess.run([cfg.tool_path, '--json'])\n"
)
SCRIPT = 'if __name__ == "__main__":\n    pass\n'


def usage(
    tmp: Path, files: dict[str, str], operator: tuple[str, ...] = ()
) -> ProbeResult:
    repo = make_repo(tmp / "repo", files, date=ago(90))
    corpus = tuple(list_corpus(repo))
    copy = tmp / "run" / "src" / "repo"
    materialize(repo, corpus, copy, canary_files([USAGE_GRAPH]))
    target = RepoTarget(
        "repo",
        repo,
        copy,
        frozenset({"python"}),
        corpus,
        EnvInfo("no-env"),
        fleet="complete",
        sched_dir=tmp,
        now=NOW,
        operator=operator,
    )
    try:
        return run_probe(USAGE_GRAPH, target, tmp / "run" / "work")
    finally:
        release(copy)


def dead(res: ProbeResult) -> dict[str, object]:
    return {f.anchor: f for f in res.findings if f.rule.startswith("usage-graph/dead")}


def caps(finding) -> set[str]:
    return {e["detail"] for e in finding.evidence if e["kind"] == "cap"}


@pytest.mark.parametrize(
    ("row", "facts", "expected"),
    [
        ("D10", NodeFacts("orphan", False, True, True, 90, False), (None, [])),
        (
            "D10b",
            NodeFacts("orphan", False, False, True, 90, False, dir_zone=True),
            (L, ["P7"]),
        ),
        (
            "P7+P5",
            NodeFacts("orphan", False, False, True, 90, True, dir_zone=True),
            (L, ["P5", "P7"]),
        ),
    ],
    ids=lambda v: v if isinstance(v, str) else "",
)
def test_p7_matrix(row, facts, expected) -> None:
    assert dead_confidence(facts, FULL) == expected


def test_zone_kind_is_recorded(tmp_path: Path) -> None:
    write(
        tmp_path,
        {
            "suffix.sh": '#!/bin/sh\nsh "$kit/local.sh"\n',
            "local.sh": "#!/bin/sh\n",
            "tools/runner.py": RUNNER,
            "tools/tool.py": SCRIPT,
        },
    )
    files = ["suffix.sh", "local.sh", "tools/runner.py", "tools/tool.py"]
    g = build_graph(files, tmp_path, role_of, repo_name="r", sched_dir=None)
    kinds = {z.caller.path: z.suffix for z in g.zones}
    assert kinds == {"suffix.sh": True, "tools/runner.py": False}


def test_caller_dir_zone_caps_instead_of_exempting(tmp_path: Path) -> None:
    res = usage(
        tmp_path,
        {
            "tools/runner.py": RUNNER,
            "tools/tool.py": SCRIPT,
            "solo/alone.py": SCRIPT,
            "suffix.sh": '#!/bin/sh\nsh "$kit/local.sh"\n',
            "kit/local.sh": "#!/bin/sh\n",
        },
    )
    found = dead(res)
    tool = found["file:tools/tool.py"]
    assert tool.confidence is L and "P7" in caps(tool)  # visible, never confirmed
    assert found["file:solo/alone.py"].confidence is Confidence.CONFIRMED  # no zone
    assert "file:kit/local.sh" not in found  # suffix zone still exempts (D10)
    zone = [f for f in res.findings if f.rule == "usage-graph/unresolved-exec"]
    assert {f.anchor for f in zone} == {"file:tools/runner.py", "file:suffix.sh"}


def test_operator_entry_is_a_root(tmp_path: Path) -> None:
    files = {"tools/runner.py": RUNNER, "tools/tool.py": SCRIPT, "gen.py": SCRIPT}
    res = usage(tmp_path, files, operator=("tools/tool.py", "gen.py"))
    assert not {"file:tools/tool.py", "file:gen.py"} & set(dead(res))  # D17
    graph = res.extra["graph"]
    assert (
        graph["file:gen.py"]["root"] is True
    )  # a root everywhere, not only in classify
    assert not [f for f in res.findings if f.rule == "selfcheck/operator-missing"]


def test_operator_on_a_missing_path_is_a_finding(tmp_path: Path) -> None:
    res = usage(tmp_path, {"a.py": SCRIPT}, operator=("gone.sh",))
    (missing,) = [f for f in res.findings if f.rule == "selfcheck/operator-missing"]
    assert (missing.anchor, missing.text_key, missing.severity, missing.category) == (
        "probe:repo#usage-graph",
        "gone.sh",
        "medium",
        "selfcheck",
    )
    assert missing.suggestion  # says what to do: drop the entry or restore the file


def test_doc_only_dead_hints_at_operator(tmp_path: Path) -> None:
    res = usage(
        tmp_path,
        {
            "README.md": "| `tool.sh` | generator |\n",
            "tool.sh": "#!/bin/sh\n",
            "orphan.sh": "#!/bin/sh\n",
        },
    )
    found = dead(res)
    finding = found["file:tool.sh"]
    assert {"kind": "class", "detail": "doc-only"} in finding.evidence
    assert finding.confidence is Confidence.CANDIDATE  # still a candidate (§3.2.5)
    assert "[[operator]]" in finding.suggestion  # a hint, not an exemption
    assert "[[operator]]" not in found["file:orphan.sh"].suggestion  # only doc-only


def test_operator_config_parsing(tmp_path: Path) -> None:
    good = tmp_path / "good.toml"
    good.write_text(
        '[[operator]]\nrepo = "devtools"\npath = "a.sh"\nreason = "manual gate"\n'
    )
    config = load_config(good)
    assert [(o.repo, o.path, o.reason) for o in config.operator] == [
        ("devtools", "a.sh", "manual gate")
    ]
    for body in (
        '[[operator]]\nrepo = "devtools"\npath = "a.sh"\n',  # no reason
        '[[operator]]\npath = "a.sh"\nreason = "r"\n',  # no repo
    ):
        bad = tmp_path / "bad.toml"
        bad.write_text(body)
        with pytest.raises(ConfigError):
            load_config(bad)


def test_operator_enters_the_analyzer_config_hash(tmp_path: Path) -> None:
    def target(operator: tuple[str, ...]) -> RepoTarget:
        return RepoTarget(
            "r",
            tmp_path,
            tmp_path,
            frozenset(),
            (),
            EnvInfo("no-env"),
            operator=operator,
        )

    assert _analyzer_config_hash(target(())) != _analyzer_config_hash(target(("a.sh",)))


def test_usage_graph_logic_version_is_3() -> None:
    assert USAGE_GRAPH.logic_version == 3


def test_run_reads_operator_from_config(tmp_path: Path) -> None:
    ws = workspace(tmp_path)
    (ws / "sc.toml").write_text(
        '[[operator]]\nrepo = "devtools"\npath = "orphan.py"\n'
        'reason = "run by operator"\n'
    )
    argv = [
        "--workspace", str(ws), "--manifest", str(ws / "m.toml"),
        "--out", str(ws / "out"), "--config", str(ws / "sc.toml"),
        "--probe", "usage-graph",
    ]  # fmt: skip
    assert main(argv) == 0
    import json

    (run,) = list((ws / "out").iterdir())
    doc = json.loads((run / "report.json").read_text())
    assert not [f for f in doc["findings"] if f["anchor"] == "file:orphan.py"]
    (ws / "bad.toml").write_text('[[operator]]\nrepo = "devtools"\nreason = "r"\n')
    argv[argv.index(str(ws / "sc.toml"))] = str(ws / "bad.toml")
    assert main(argv) == 4
    (ws / "typo.toml").write_text(
        '[[operator]]\nrepo = "devtols"\npath = "orphan.py"\nreason = "r"\n'
    )
    argv[argv.index(str(ws / "bad.toml"))] = str(ws / "typo.toml")
    assert main(argv) == 4  # an unknown repo would silently disable the entry


def test_operator_entries_apply_to_their_repo_only(tmp_path: Path) -> None:
    """Review r1 M1: entries of devtools neither root nor miss in another repo."""
    import json

    ws = fleet_ws(tmp_path, neighbours={"nb": {"orphan.py": SCRIPT}})
    (ws / "sc.toml").write_text(
        '[[operator]]\nrepo = "devtools"\npath = "orphan.py"\nreason = "r"\n'
        '[[operator]]\nrepo = "devtools"\npath = "attest.sh"\nreason = "r"\n'
    )
    argv = [
        "--workspace", str(ws), "--manifest", str(ws / "umbrella" / "m.toml"),
        "--out", str(ws / "out"), "--config", str(ws / "sc.toml"),
        "--probe", "usage-graph", "--sched-dir", str(plist_dir(tmp_path, ["/x"])),
        "--repo", "devtools", "--repo", "nb",
    ]  # fmt: skip
    assert main(argv) == 0
    (run,) = list((ws / "out").iterdir())
    doc = json.loads((run / "report.json").read_text())
    dead_by = {
        (f["owner_repo"], f["anchor"])
        for f in doc["findings"]
        if f["category"] == "dead"
    }
    assert ("devtools", "file:orphan.py") not in dead_by  # rooted in its repo
    assert ("nb", "file:orphan.py") in dead_by  # same name elsewhere: not rooted
    assert not [f for f in doc["findings"] if f["rule"] == "selfcheck/operator-missing"]
```

- [ ] **Step 2:** `uv run --frozen pytest tests/selfcheck/test_zone_narrow.py -q`.
  Expected: build fails on `dir_zone`.
- [ ] **Step 3:** Implement per sketch; then full
  `SELFCHECK_REQUIRE_TOOLS=1 uv run --frozen --group selfcheck pytest tests/selfcheck -q`,
  `ruff`, `pyrefly`.
- [ ] **Step 4:** Expected: everything green. Commit
  `feat(selfcheck): caller-dir zone caps at P7; [[operator]] roots (rev 5.8)`.

**Sketch.**
- **`classify`.** `suffix_members` — members of zones with `suffix=True`,
  `dir_members` — members of zones with `suffix=False`. Node `in_zone = anchor in
  suffix_members`, `dir_zone = anchor in dir_members and not in_zone`.
- **`graph/probe.py`.** Before `classify`: for each path from
  `target.operator` that is in the graph, `g.nodes[a] =
  dataclasses.replace(node, root=True)`.
- **`dead_confidence`.** If `dir_zone` — add `"P7"` after `P5`/`P6`.
- **`suggestion`.** For `doc-only`: "mentioned in documentation — if this is
  a manual tool, add it to `[[operator]]` in selfcheck.toml". Otherwise previous.
- **`load_config`.** `data.get("operator", [])`: each entry needs `repo`,
  `path` and `reason` (otherwise `ConfigError(f"[[operator]] #{i}: missing …")`).

### Task 2: devtools `selfcheck.toml` and acceptance

**Files:** `selfcheck.toml`, `TODO.md` (`selfcheck-zone-narrow` → `[x]`).

- [ ] **Step 1:** add to `selfcheck.toml`:

```toml
[[operator]]
repo = "devtools"
path = "attest-vendor.sh"
reason = "re-vendor wave gate; run by operator (authority-root, #263)"

[[operator]]
repo = "devtools"
path = "discover_models.py"
reason = "model discovery per ADR-ECO-003a; run by operator, README"
```

  `gen_agents_toml.py` **is not** added (decision 2026-09-27: last substantive work
  — 10.07, output replaced by ADR-ECO-003 catalog). If it is abandoned,
  that is the first real selfcheck finding, and hiding it with a role is not needed.

  > **Revised by owner 2026-09-27 after investigating the finding (PR #416):**
  > the script is not abandoned, and the premise "output replaced by catalog" is wrong.
  > arbiter reads `config/agents.toml` at runtime (`arbiter-mcp/src/config.rs`),
  > routing policy per ADR-ECO-003 stays in it. The catalog replaced only the
  > key scaffold (`arbiter/scripts/gen_agents_scaffold.py`, ADR-ECO-003 #5),
  > which leaves `# TODO(policy)` instead of numbers. Only this script seeds
  > `cost_per_hour` and `avg_duration_min` from `benchmark_runs`, and it is
  > named by `prograph-vault/derived/contracts/add-new-agent-runbook.md`.
  > The finding worked as intended — it was investigated rather than hidden — and
  > the script was added to `[[operator]]`. Acceptance Step 2 below was performed
  > before the revision (#414) and describes the state at that moment.
- [ ] **Step 2: acceptance** — `make selfcheck ARGS="--fleet --sched-dir ~/Library/LaunchAgents"`.
  Expected:
  - `attest-vendor.sh` and `discover_models.py` without dead;
  - `gen_agents_toml.py` — dead class `doc-only`, confidence `candidate`
    (base `doc-only`; caps P5 from runbook in fleet and P7 only
    recorded in evidence), with `[[operator]]` hint in `suggestion`;
  - `unresolved-exec` findings on wide callers preserved;
  - `selfcheck/operator-missing` = 0;
  - exit code 0.

  Record the result in the acceptance note.
- [ ] **Step 3:** commit `chore(selfcheck): operator entries for devtools; zone-narrow done`.
