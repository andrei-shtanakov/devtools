# Sequential Bundle Node Approval by Waves — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The `spec-loop` runner authorizes the bundle by DAG levels; after each level — a mechanical steward gate over the profile projection, mandatory edge-check, an §I12 request whose candidate-PR carries the author's bytes; six human acts per bundle; reopening the top node marks lower ones `stale` and blocks progression.

**Architecture:** The runner gets a cycle over levels (`state.wave`) with per-wave ops and a branch per wave from base; `approve_node` gets the `source_sha` mode (node bytes from the wave branch commit) and the base composition rule "level prefix" with `state.authoring == "waves"`; edge-check grows to include a coordinator and a publish adapter, which also gives the candidate-PR an approving review; the finalize-PR is attested by the runner on resume; `--reopen` is an explicit command.

**Tech Stack:** Python 3.12, `uv run --frozen pytest`; harnesses `tests/test_governance_runner.py` (FakeOps) and `tests/test_governance_approve_node.py` (real git + fake forge); steward `gate-check --candidate` (neighboring repo, read-only); edge-check `governance/edge_check/`.

**Spec:** `docs/superpowers/specs/2026-09-22-sequential-node-approval-design.md` (accepted; D1 signed 2026-09-22 — six acts, mapping table to three gates). **Pair converged** 2026-09-22 (local Codex cycle, 3 rounds).

## Global Constraints

- Waves = DAG levels: W1 charter, W2 requirements, W3 behaviour-spec, W4 design + acceptance, W5 decomposition (S1); `wave_of(node) = level(node) + 1`.
- The §I12 pin contract (pin = blob of the entire file upstream with envelope) and the steward gate **do not change** (D1).
- The §I12 ledger does not change: `wave`/`step`/`attempt` — pass/level/attempt; intent over the **full** composition; `approve_node` receives the **full** DAG; truncation is only in the base composition check (S3, S4a).
- Two switches: `op["source_sha"]` — source of node bytes; `state.authoring == "waves"` — composition rule (S4).
- Wave candidate is merged only by a human; finalize — by the agent after runner attestation (S6, S8).
- Edge-check is mandatory: `FAIL`/`PENDING` (code 1) and `ERROR`/inability (code 3) — `stopped_review`, no bypass (S6).
- Edge-check evidence is written to the run directory and ledger; into the request branch — only the publish adapter (S6/S7).
- Wave branch `spec/<ws>-behaviour-w<k>` from base via `ops.switch_to`; `materialize-brief` per-wave (S9/S10).
- Nothing is deleted or rewritten automatically; `--reopen` is an explicit command (D2, S11).
- Commits in Russian, trailers `Epic: eco.dark-factory` and `Co-Authored-By` in the final block; code PR — regular agentic merge (no harness paths or authority-root in diff), except tasks touching `profiles/` (authority-root) — none in this plan: projection is written to the run directory.
- The old path "one bundle-PR" remains operational at each step of the plan (S13: run.json without `authoring` = legacy).
- **Order with approval-policy plan:** this plan is executed AFTER merging the code from `2026-09-22-approver-policy-trusted-source.md` (parameter `start_request(..., policy=)`, `af.policy_snapshot`, `_join_target` come from there); the item `@id:sequential-node-approval` gets `@blocked_by:todo://devtools/approver-policy-trusted-source` on the same PR as this plan (spec branch), and removes it when the producer is closed.
- **Wave numbering — 1-based, as in the spec** (W1..W5): `state.wave ∈ 1..5` in wave mode (`0` — not wave mode), `level(node) = wave − 1`, `wave_of(node) = level(node) + 1`; op keys, projection directories, and branches — `…-w1`…`…-w5`; `waiting_human_merge(wave=1)`. In all plan formulas "level" is the 0-based DAG index, "wave" is the 1-based number.

---

### Task 1: DAG levels and composition prefix — `bundle_dag`

**Files:**
- Modify: `governance/bundle_dag.py` (after `node_filenames`; `check_bundle_composition` 109–158)
- Modify: `governance/approve_node.py:133-146` (`_levels` → delegates to `bundle_dag.levels`)
- Test: `tests/test_governance_bundle_dag.py` (new) + existing `_levels` tests in `tests/test_governance_approve_node.py` remain green

**Interfaces:**
- Produces: `bundle_dag.levels(dag) -> dict[str, int]`; `bundle_dag.dag_upto(dag, level: int) -> tuple[...]` (nodes of levels ≤ level, same order); `bundle_dag.wave_count(dag) -> int`; `check_bundle_composition(target_dir, bundle_dir, dag, *, mode: str = "full")` — `mode="waves"`: no directory ⇒ empty composition; actual composition must be a **level prefix** (`dag_upto(dag, m)` for some m ≥ −1), otherwise `RuntimeError` with the named "gap"; returns `m` (in `full` mode — previous behavior, returns max level).

- [ ] **Step 1: Failing tests**

```python
# tests/test_governance_bundle_dag.py
from pathlib import Path
import pytest
from governance import bundle_dag

DAG = bundle_dag.BUNDLE_DAG


def test_levels_match_dag_topology() -> None:
    assert bundle_dag.levels(DAG) == {
        "charter": 0, "requirements": 1, "behaviour-spec": 2,
        "design": 3, "acceptance": 3, "decomposition": 4,
    }
    assert bundle_dag.wave_count(DAG) == 5


def test_dag_upto_is_a_level_prefix() -> None:
    assert [f for f, _ in bundle_dag.dag_upto(DAG, 1)] == ["00-charter.md", "10-requirements.md"]
    assert bundle_dag.dag_upto(DAG, -1) == ()
    assert bundle_dag.dag_upto(DAG, 4) == DAG


def _bundle(tmp_path: Path, names: list[str]) -> Path:
    b = tmp_path / "spec"; b.mkdir()
    for n in names:
        (b / n).write_text("---\nnode: x\n---\n", encoding="utf-8")
    return b


def test_waves_mode_accepts_level_prefix_and_missing_dir(tmp_path: Path) -> None:
    assert bundle_dag.check_bundle_composition(str(tmp_path), "spec", DAG, mode="waves") == -1
    _bundle(tmp_path, ["00-charter.md", "10-requirements.md"])
    assert bundle_dag.check_bundle_composition(str(tmp_path), "spec", DAG, mode="waves") == 1


def test_waves_mode_refuses_a_hole_in_levels(tmp_path: Path) -> None:
    _bundle(tmp_path, ["00-charter.md", "15-behaviour-spec.md"])
    with pytest.raises(RuntimeError, match="prefix"):
        bundle_dag.check_bundle_composition(str(tmp_path), "spec", DAG, mode="waves")


def test_full_mode_is_unchanged(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="bundle directory"):
        bundle_dag.check_bundle_composition(str(tmp_path), "spec", DAG)
    _bundle(tmp_path, [f for f, _ in DAG])
    assert bundle_dag.check_bundle_composition(str(tmp_path), "spec", DAG) == 4
```

- [ ] **Step 2: Run** `uv run --frozen pytest tests/test_governance_bundle_dag.py -q` — FAIL.

- [ ] **Step 3: Implementation**

```python
def levels(dag) -> dict[str, int]:
    """Node level: 0 at root, otherwise 1 + max over direct upstream (§I12 `K`)."""
    out: dict[str, int] = {}
    for fname, ups in dag:
        out[node_id(fname)] = 1 + max((out[u] for u in ups), default=-1)
    return out


def wave_count(dag) -> int:
    return max(levels(dag).values(), default=-1) + 1


def dag_upto(dag, level: int):
    """Nodes of levels ≤ level — a DAG prefix by level, order preserved."""
    lv = levels(dag)
    return tuple((fname, ups) for fname, ups in dag if lv[node_id(fname)] <= level)


def check_bundle_composition(target_dir, bundle_dir, dag, *, mode: str = "full") -> int:
    bundle = Path(target_dir) / bundle_dir
    declared = {fname for fname, _ in dag}
    known = {fname for fname, _ in BUNDLE_DAG}
    if not bundle.is_dir():
        if mode == "waves":
            return -1        # wave mode: no directory yet — empty composition
        raise RuntimeError(...)   # previous text unchanged
    actual = {p.name for p in bundle.glob("*.md") if p.name in known}
    if mode == "waves":
        lv = levels(dag)
        top = max((lv[node_id(f)] for f in actual), default=-1)
        prefix = {fname for fname, _ in dag_upto(dag, top)}
        if actual != prefix:
            raise RuntimeError(
                f"bundle composition {sorted(actual)} is not a DAG level prefix "
                f"(expected {sorted(prefix)} for levels ≤ {top}): "
                "gap in levels — wave run cannot continue"
            )
        return top
    if actual != declared:
        raise RuntimeError(...)   # previous text
    return max(levels(dag).values())
```
In `approve_node.py` replace the body of `_levels` with `return bundle_dag.levels(dag)` (name and calls stay the same). `check_bundle_composition` is called from seven more places in `task_bridge` (via alias `_check_bundle_composition`) with an ignored return value — compatibility is maintained via the default `mode="full"`; the test `test_full_mode_is_unchanged` pins this, plus in `tests/test_governance_task_bridge.py` one guard test: a call without `mode` on a full bundle passes, on an incomplete bundle — the same previous `RuntimeError`.

- [ ] **Step 4: Run** `uv run --frozen pytest tests/test_governance_bundle_dag.py tests/test_governance_approve_node.py -q -k "levels or composition"` — PASS.

- [ ] **Step 5: Commit** `git add governance/bundle_dag.py governance/approve_node.py tests/test_governance_bundle_dag.py && git commit -m "feat(bundle_dag): DAG levels, composition prefix, and waves composition check mode"`

---

### Task 2: Run state — `authoring` and `wave`

**Files:**
- Modify: `governance/run_state.py` (`RunState` after `allow_legacy_dt`; `new_run`; `validate_authoring`)
- Modify: `governance/runner.py:267-348` (`start(..., authoring: str = "legacy")`)
- Test: `tests/test_governance_run_state.py` (existing file; add tests)

**Interfaces:**
- Produces: `RunState.authoring: str = "legacy"` (`"legacy"` | `"waves"`), `RunState.wave: int = 0` (current wave number 1..5 in wave mode; `0` — not wave mode), `run_state.validate_authoring(value)`, `new_run(..., authoring="legacy")`, `runner.start(..., authoring="legacy")`; old `run.json` files without fields are read through defaults.

- [ ] **Step 1: Failing tests**

```python
def test_run_state_defaults_to_legacy_authoring(tmp_path, runs_root) -> None:
    state = rs.new_run(subject="s", repo="r", repo_slug="o/r", ws_id="WS", target_dir=str(tmp_path),
                       bundle_dir="spec", profile="profiles/team-exp.yaml", run_id="r-1")
    assert state.authoring == "legacy" and state.wave == 0   # 0 — not wave mode
    rs.save(state)
    assert rs.load("r-1").authoring == "legacy"


def test_waves_authoring_is_persisted(tmp_path, runs_root) -> None:
    state = rs.new_run(subject="s", repo="r", repo_slug="o/r", ws_id="WS", target_dir=str(tmp_path),
                       bundle_dir="spec", profile="profiles/team-exp.yaml", run_id="r-2", authoring="waves")
    rs.save(state)
    assert rs.load("r-2").authoring == "waves"


def test_unknown_authoring_is_refused() -> None:
    with pytest.raises(ValueError, match="authoring"):
        rs.validate_authoring("chunks")
```

- [ ] **Step 2: Run** — FAIL.

- [ ] **Step 3: Implementation** — in `RunState`: `authoring: str = "legacy"` and `wave: int = 0` with a comment (S13: without the field — the previous path; in waves `runner.start` sets `wave = 1`); `_ALLOWED_AUTHORING = ("legacy", "waves")`, `validate_authoring`; `new_run(..., authoring="legacy")` calls validation and passes the field; `runner.start(..., authoring="legacy")` validates BEFORE `_reserve_run_id` (like `merge_authority`) and passes to `new_run`.

- [ ] **Step 4: Run** `uv run --frozen pytest tests/test_governance_run_state.py tests/test_governance_runner.py -q` — PASS.

- [ ] **Step 5: Commit** `git add governance/run_state.py governance/runner.py tests/test_governance_run_state.py && git commit -m "feat(run_state): waves authoring mode and wave number in run state"`

---

### Task 3: Profile projection onto a wave

**Files:**
- Modify: `governance/policy_sources.py` (after `target_profile_declares`)
- Test: `tests/test_governance_policy_sources.py` (existing; add)

**Interfaces:**
- Produces: `wave_profile_dir(target_dir: str, profile: str, wave: int, run_dir: Path) -> Path` — copies `<target_dir>/<dirname(profile)>/` entirely to `<run_dir>/profile-w<wave>/`, truncates the profile copy to nodes of levels ≤ `wave − 1` (by `upstream` of the profile — levels are computed from it, not from `BUNDLE_DAG`), writes `<run_dir>/profile-w<wave>/PROJECTION.sha256` (sha256 of each copied source file) and returns the path of the truncated profile; `verify_wave_profile_dir(target_dir, profile, projected: Path, level: int) -> list[str]` — discrepancies between the COPY (what steward reads) and the pinned source bytes: siblings — by copy digest, truncated profile — as expected transformation of the pinned full profile, extra/missing files in the copy — also a discrepancy (empty = match).

- [ ] **Step 1: Failing tests**

```python
def test_wave_profile_is_a_level_prefix_of_the_target_profile(tmp_path) -> None:
    target = tmp_path / "t"; (target / "profiles").mkdir(parents=True)
    src = Path("profiles/team-exp.yaml").read_text(encoding="utf-8")   # devtools' own
    (target / "profiles/team-exp.yaml").write_text(src, encoding="utf-8")
    for sib in ("roles.yaml", "gate-catalog.yaml", "approval-policy.yaml", "arch-policy.yaml"):
        (target / "profiles" / sib).write_text(f"# {sib}\n", encoding="utf-8")
    run_dir = tmp_path / "run"
    projected = policy_sources.wave_profile_dir(str(target), "profiles/team-exp.yaml", 2, run_dir)   # W2 → levels ≤ 1
    data = yaml.safe_load(projected.read_text(encoding="utf-8"))
    assert [a["id"] for a in data["artifacts"]] == ["charter", "requirements"]
    assert projected.parent.name == "profile-w2"
    assert (projected.parent / "roles.yaml").read_text() == "# roles.yaml\n"
    verify = policy_sources.verify_wave_profile_dir
    assert verify(str(target), "profiles/team-exp.yaml", projected, 1) == []
    # Negative control over the COPY (review #343, R1): steward reads exactly it.
    (projected.parent / "roles.yaml").write_text("# changed copy\n", encoding="utf-8")
    assert verify(str(target), "profiles/team-exp.yaml", projected, 1) == ["roles.yaml"]
    (projected.parent / "roles.yaml").write_text("# roles.yaml\n", encoding="utf-8")
    projected.write_text(projected.read_text() + "# tampered\n", encoding="utf-8")
    assert verify(str(target), "profiles/team-exp.yaml", projected, 1) == ["team-exp.yaml"]
    (projected.parent / "extra.yaml").write_text("x: 1\n", encoding="utf-8")
    assert "extra.yaml" in verify(str(target), "profiles/team-exp.yaml", projected, 1)


def test_wave_profile_pins_source_bytes_read_before_copy(tmp_path, monkeypatch) -> None:
    """Source file changed between reading and writing the copy does not replace the pin:
    the copy is built from the same bytes that were pinned (R1)."""
    ...  # monkeypatch Path.write_bytes so that after the first read of roles.yaml
         # the source changes; the manifest and copy must agree with each other


def test_wave_profile_last_wave_equals_source_artifacts(tmp_path) -> None:
    ... # wave 5 (levels ≤ 4) → all six bundle nodes; delegate `tasks` (level 5) is cut off — upstream is closed
```

- [ ] **Step 2: Run** — FAIL.

- [ ] **Step 3: Implementation**

```python
def _profile_levels(artifacts: list[dict]) -> dict[str, int]:
    """Levels from the profile's `upstream`; `artifacts` order is not assumed
    topological (steward sorts itself) — computed to a fixed point."""
    by_id = {a["id"]: a.get("upstream", []) for a in artifacts}
    lv: dict[str, int] = {}
    pending = set(by_id)
    while pending:
        ready = [i for i in pending if all(u in lv for u in by_id[i])]
        if not ready:
            raise RuntimeError(f"profile: cycle or unknown upstream among {sorted(pending)}")
        for i in ready:
            lv[i] = 1 + max((lv[u] for u in by_id[i]), default=-1)
            pending.discard(i)
    return lv


def wave_profile_dir(target_dir: str, profile: str, wave: int, run_dir: Path) -> Path:
    level = wave - 1                       # waves are 1-based, DAG levels are 0-based
    src_dir = Path(target_dir) / Path(profile).parent
    dst_dir = run_dir / f"profile-w{wave}"
    if dst_dir.exists():
        shutil.rmtree(dst_dir)
    # Source bytes are read ONCE and pinned BEFORE copying: the copy
    # is built from the same bytes that are pinned, not from a file that
    # may have changed between copytree and hashing (review #343, R1).
    sources = {p.name: p.read_bytes() for p in src_dir.iterdir() if p.is_file()}
    dst_dir.mkdir(parents=True)
    for name, data in sources.items():
        (dst_dir / name).write_bytes(data)
    (dst_dir / "PROJECTION.sha256").write_text(
        "".join(f"{hashlib.sha256(d).hexdigest()}  {n}\n" for n, d in sorted(sources.items())),
        encoding="utf-8")
    projected = dst_dir / Path(profile).name
    projected.write_bytes(_truncate_profile(sources[Path(profile).name], level))
    return projected


def _truncate_profile(source: bytes, level: int) -> bytes:
    """Deterministic transformation of the full profile to a projection of levels ≤ level."""
    data = yaml.safe_load(source.decode("utf-8"))
    lv = _profile_levels(data["artifacts"])
    data["artifacts"] = [a for a in data["artifacts"] if lv[a["id"]] <= level]
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True).encode("utf-8")


def verify_wave_profile_dir(target_dir: str, profile: str, projected: Path, level: int) -> list[str]:
    """Discrepancies between what steward will read (COPY) and what was pinned.

    Compares the COPY bytes of each sibling against the pinned digest in PROJECTION.sha256
    (not the sources — a change in sources after copying does not corrupt the projection,
    but a change in the copy does); the truncated profile is compared as the expected
    transformation of the pinned full profile; an extra file in the copy or a missing
    one — also a discrepancy.
    """
    dst_dir = projected.parent
    recorded = {n: d for d, n in (line.split("  ", 1) for line in
                (dst_dir / "PROJECTION.sha256").read_text(encoding="utf-8").splitlines())}
    bad: list[str] = []
    profile_name = Path(profile).name
    for name, digest in recorded.items():
        copy = dst_dir / name
        if not copy.exists():
            bad.append(name); continue
        if name == profile_name:
            src = (Path(target_dir) / Path(profile).parent / name).read_bytes()
            if hashlib.sha256(src).hexdigest() != digest or copy.read_bytes() != _truncate_profile(src, level):
                bad.append(name)
        elif hashlib.sha256(copy.read_bytes()).hexdigest() != digest:
            bad.append(name)
    extra = {p.name for p in dst_dir.iterdir() if p.is_file()} - set(recorded) - {"PROJECTION.sha256"}
    return sorted(bad + sorted(extra))
```
Tradeoff S5 — in docstring: the gate judges by the copy that the runner writes; sha256 keeps the copy equal to the target; target state — `--upto` at steward (neighbor request — Task 12).

- [ ] **Step 4: Run** — PASS. **Step 5: Commit** `git add governance/policy_sources.py tests/test_governance_policy_sources.py && git commit -m "feat(policy_sources): wave profile projection with sha256 sibling verification"`

---

### Task 4: Ledger — `source_sha` in the request

**Files:**
- Modify: `governance/approval_ledger.py:359-421`
- Test: `tests/test_governance_approval_ledger.py`

**Interfaces:**
- Produces: `start_request(..., policy=None, source_sha: str | None = None)`; the record carries `"source_sha": source_sha` (None — bytes from base, as today).

- [ ] **Step 1: Failing test** — `test_request_records_source_sha`: `start_request(..., source_sha="c"*40)` → `ops[key]["source_sha"] == "c"*40`; without the argument — `None`.
- [ ] **Step 2: Run** — FAIL. **Step 3:** parameter + field with comment (spec S2/S4: source of node bytes for the wave request — the wave branch commit). **Step 4:** PASS. **Step 5: Commit** `git commit -m "feat(ledger): source_sha — source of wave request node bytes"`

---

### Task 5: `approve_node` — `source_sha` mode and wave composition rule

**Files:**
- Modify: `governance/approve_node.py` (`approve_node` 234–290; `_propose` 290–372; `_base_text` 183–190; `_carried_text` 895–930; `_sync_branch_to_snapshot` 940–1000; `_cascade_stale` 1062–1100; `_candidate_body` 1152–1170; public function `propose_from_source(...)`)
- Test: `tests/test_governance_approve_node.py` (harness gets helper `authored_branch(world, nodes)`: commits nodes to branch `spec/WS-T1-behaviour-w<k>` from base, returns SHA)

**Interfaces:**
- Consumes: Task 1 (`check_bundle_composition(mode=)`), Task 4 (`source_sha`).
- Produces: `approve_node.propose_from_source(state, ops, node_ids: list[str], source_sha: str, *, legacy_bundle=None) -> ApprovalOutcome` — request over nodes of one level, bytes from `source_sha`; `approve_node(...)` (by node) — as today, but with `state.authoring == "waves"` base composition is checked `mode="waves"`; `_node_text(ops, state, op, fname)` — bytes from `op["source_sha"]`, if set, otherwise from `_base_text`.

- [ ] **Step 1: Failing tests**

```python
def authored_branch(world: World, wave: int, files: dict[str, str]) -> str:
    """Wave branch (1-based) from base with author node bytes; → commit SHA."""
    branch = f"spec/{WS_ID}-behaviour-w{wave}"
    _git(world.target, "switch", "-q", "-C", branch, "master")
    for fname, text in files.items():
        (world.target / BUNDLE / fname).write_text(text, encoding="utf-8")
    _git(world.target, "add", "-A")
    _git(world.target, "commit", "-qm", f"author wave {wave}")
    _git(world.target, "push", "-q", "-u", "origin", branch)
    sha = _git(world.target, "rev-parse", "HEAD")
    _git(world.target, "switch", "-q", "master")
    return sha


@pytest.fixture()
def waves_world(tmp_path, monkeypatch) -> World:
    """Like `world`, but base is EMPTY (no bundle directory) and authoring=waves."""
    ...  # copy of world fixture without writing nodes in seed; state.authoring = "waves"


def test_w1_candidate_carries_authored_bytes_from_source_sha(waves_world: World) -> None:
    w = waves_world
    sha = authored_branch(w, 1, {"00-charter.md": _node_text("charter", body="Charter v1.")})
    outcome = an.propose_from_source(w.state, w.ops, ["charter"], sha)
    key, op = only_request(w)
    assert op["source_sha"] == sha and op["nodes"] == ["charter"]
    branch = w.forge.prs[op["candidate_pr"]]["branch"]
    text = _show(w.target, f"origin/{branch}:{BUNDLE}/00-charter.md")
    assert "Charter v1." in text and "status: approval_pending" in text
    merge_pr(w, op["candidate_pr"])
    an.approve_node(w.state, w.ops, "charter")           # finalize
    w.sync()
    assert w.base_meta("00-charter.md")["status"] == na.STATUS_APPROVED
    assert w.state.ops[key]["status"] == al.STATUS_COMPLETED


def test_w2_pins_the_approved_charter_from_base(waves_world: World) -> None:
    ...  # W1 as above; then requirements on w1 branch with upstream_hashes on charter from base;
         # propose_from_source(["requirements"], sha) → merge → finalize → approved; pin == charter blob in base


def test_composition_prefix_rule_accepts_reopen_and_stale_reapproval(waves_world: World) -> None:
    ...  # W1..W3 approved; propose_from_source(["requirements"], sha2) over new text →
         # candidate carries stale for behaviour-spec (cascade over existing file),
         # design/acceptance absent — _cascade_stale skips them; after merge/finalize
         # approve_node(state, ops, "behaviour-spec") without source_sha — bytes from base, base composition
         # (levels ≤ 2) accepted by prefix rule, request is published


def test_missing_lower_nodes_keep_read_dag_state_unresolved(waves_world: World) -> None:
    ...  # W1 approved; an.read_dag_state(...) → unresolved (delivery gate not passable)
```

- [ ] **Step 2: Run** — FAIL (`propose_from_source` does not exist; `check_bundle_composition` refuses empty base).

- [ ] **Step 3: Implementation**

1. `approve_node()`: `mode = "waves" if state.authoring == "waves" else "full"`; `bundle_dag.check_bundle_composition(state.target_dir, state.bundle_dir, dag, mode=mode)`.
2. `_node_text(ops, state, op, fname) -> str`: if `op.get("source_sha")` — `ops.show_file(state.target_dir, op["source_sha"], _rel(state, fname))` (None → `_unresolved`), otherwise `_base_text`. `_carried_text` and `_snapshot_is_published` (in the source text part) read through it; `_carried_text` with `source_sha`: `version = max(version in base if file is in base, version in source) + 1` (S4e).
3. `_cascade_stale`: `if not path.exists(): continue` with comment (S4b — lower level nodes not yet in base).
4. `_sync_branch_to_snapshot` with `source_sha`: source layer (`state.brief["source_paths"]`, if `state.brief`) is copied from `source_sha` (`ops.show_file_bytes`) and added to `changed` with `force_paths` (S4d); node files — as today from `_carried_text`.
5. `propose_from_source(state, ops, node_ids, source_sha, *, legacy_bundle=None)`: `dag`, `is_dirty`, `checkout_and_pull(base)`, `check_bundle_composition(mode="waves")`, `_settle_requests_outside_dag`; guard "all `node_ids` on the same level" (otherwise `RuntimeError` "dependent levels in one candidate are forbidden"); for each node — **same guards as in `_propose`**: `_require_upstream_ready(state, ops, dag, node)` (upstream `approved` in base) and `_require_no_reopened_pr(state, ops, node)`; `self_hash` over text from `source_sha`; `upstream_blobs` — `bundle_inputs.direct_blobs(state, ops, dag, node, ref)`, where for nodes with DAG-upstream `ref = base_ref` (upstream in base), and for charter (no DAG-upstream, only source layer) `ref = source_sha` — source layer hashed by ref in BYTES and compared to descriptor, `known_texts` not used (it hashes text and would give a false FORBIDDEN); approval policy — `_join_target` + `af.policy_snapshot` as in `_propose`; `_close_obsolete_wave`/`_wave_for`; `start_request(..., policy=..., source_sha=source_sha)` with the first node, `extend_request` for the rest; `_publish_candidate(push=False)` — see Task 8; returns `ApprovalOutcome(request=key)`. Tests: "W2 when charter not `approved` in base → `RuntimeError` from `_require_upstream_ready`, request not created"; "node with open terminal request PR → refused by `_require_no_reopened_pr`".
6. `_candidate_body`: line `run-id: {state.run_id}` (S2, m3) and, with `policy`, `policy: …` (approval-policy plan).
7. `_publish_candidate(..., push: bool = True)` — with `push=False` returns after `_sync_branch_to_snapshot` (commit and `record_head_sha` done, PR not created); the adapter (Task 8) appends the evidence commit, overwrites `head_sha`, pushes, and calls `_publish_candidate(push=True)` to create/adopt the PR (which will adopt/create a PR by the recorded `head_sha`).

- [ ] **Step 4: Run** `uv run --frozen pytest tests/test_governance_approve_node.py -q` — PASS (old tests — legacy mode — unchanged).

- [ ] **Step 5: Commit** `git add governance/approve_node.py tests/test_governance_approve_node.py && git commit -m "feat(approve_node): request over wave branch bytes (source_sha), level prefix rule, cascade over missing nodes"`

---

### Task 6: Edge-check slice 2 — wave coordinator

**Files:**
- Create: `governance/edge_check/coordinator.py`
- Modify: `contracts/edge-check/v1/rules/` — six new sets **in the same YAML form as `behaviour-vs-requirements.yaml`** and the same loader (`governance/edge_check/rules.py`): keys `edge`, `subject_role`, `basis_roles`, `items[id,text]`, `severity: {blocking: [blocker, major], advisory: [minor]}` (policy by FINDING CLASSES, as in slice 1 — per-rule severity scheme not known and not introduced), `applicability`. Loader constraint "multiple bases + applicability not supported" (`multi_basis_applicability_unsupported`) is worked around by splitting the charter edge into two, not by patching the loader. Content is normative for D4 (without a set, check = `ERROR`):
  - `requirements-vs-charter.yaml` — `subject_role: requirements`, `basis_roles: [charter]`, `applicability: []`; items: R1 "each goal, constraint and charter metric (`G-*`, `CON-*`, `M-*`) has at least one requirement that implements it or explicitly rejects it with a named reason"; R2 "no Must requirement contradicts charter constraints"; R3 "a requirement does not introduce a goal absent from charter without referencing it"; R4 "the wording of each Must/Should is externally verifiable: an observable outcome, not an internal mechanism".
  - `design-vs-requirements-behaviour.yaml` — `subject_role: design`, `basis_roles: [requirements, behaviour-spec]`, `applicability: []`; items: R1 "each Must requirement and each BEH scenario get a named mechanism (component, flow, decision) in design or an explicit refusal with reason"; R2 "design does not contradict requirements and scenarios and does not narrow them without declaration"; R3 "each design decision (`D-*`) is traceable to a requirement or scenario"; R4 "error states and authority boundaries from requirements are reflected in design".
  - `acceptance-vs-requirements-behaviour.yaml` — `subject_role: acceptance`, `basis_roles: [requirements, behaviour-spec]`, `applicability: []`; items: R1 "each BEH scenario is covered by at least one acceptance criterion (`AC-*`) with an observable outcome"; R2 "each Must-FR has a criterion distinguishing done from not done"; R3 "a criterion does not assert more than the scenario provides: no obligations outside requirements"; R4 "a criterion is verifiable without access to internal state".
  - `decomposition-vs-design-acceptance.yaml` — `subject_role: decomposition`, `basis_roles: [design, acceptance]`, `applicability: []`; items: R1 "each DT references the design decision or acceptance criterion it implements"; R2 "each acceptance criterion is closed by at least one DT (scenarios or `delivers`)"; R3 "a DT does not introduce obligations absent from design and acceptance"; R4 "DT dependencies are compatible with the order that design defines".
  - `charter-vs-customer-brief.yaml` — `subject_role: charter`, `basis_roles: [customer-brief]`, `applicability: []` (customer brief is mandatory: W1 has no other bases); items: R1 "each goal and constraint of the customer brief is reflected in charter or explicitly rejected with a reason"; R2 "charter does not introduce goals absent from the brief"; R3 "charter metrics are derivable from the brief".
  - `charter-vs-engineer-brief.yaml` — `subject_role: charter`, `basis_roles: [engineer-brief]`, `applicability: [{id: R0-no-engineer-brief, role: engineer-brief}]` (customer-route E2 without engineer brief — `N/A`, not `ERROR`); items: R1 "engineer brief clarifications (implementation constraints, boundaries) are reflected in charter"; R2 "charter does not contradict the engineer brief". Edge `engineer-brief-vs-customer-brief.yaml` already exists and is not duplicated.
  The coordinator (below) for the charter node outputs TWO edges (one per basis), for others — one with multiple bases as declared by the profile. Each set — test "catalog identity is stable" following the slice 1 test pattern (`check_identity` changes only with content).
- Test: `tests/test_governance_edge_check_coordinator.py`

**Interfaces:**
- Produces: `coordinator.edges_for_level(profile_artifacts: list[dict], level: int, *, has_engineer_brief: bool) -> list[Edge]` (`Edge(node, edge_id, bases: dict[role, node])` from profile `upstream`; for charter — `charter-vs-customer-brief` always and `charter-vs-engineer-brief` always (the second gives `N/A` via applicability when no engineer brief)); `coordinator.result_key(subject_files, bases_files, check_identity) -> str` (D9); `coordinator.run_level(state, run_dir, wave, profile_path, *, call=None) -> LevelResult` (`level = wave − 1` internally; `records: dict[tuple[node, edge_id], record]` — charter has TWO edges, a node-keyed dict would clobber one) (`records: dict[node, record]`, `verdict: "PASS" | "FAIL" | "ERROR"`, `exit_code: 0|1|3`) — writes `<run_dir>/edge-check/w<wave>/<node>--<edge_id>.json` (directory by wave number, like `profile-w<wave>`; one file per edge — charter has two) and ledger `<run_dir>/edge-check/ledger.jsonl` (D9 key, `attempt_id`, current result — last completed attempt D10).

- [ ] **Step 1: Failing tests** — three: (a) `edges_for_level` for team-exp gives at level 3 two edges (design, acceptance) with bases requirements+behaviour-spec, at level 0 — two charter edges (customer-brief, engineer-brief); (b) `run_level` with a fake `call` responding `PASS` for all, writes one file per edge and returns code 0; `FAIL` response for one — code 1, `verdict: FAIL`; `call` raises exception — code 3; (b′) W1: two charter edges — `PASS`+`N/A` (no engineer brief) → code 0 and two files, `FAIL`+`PASS` → code 1, both files present, `ERROR`; (c) repeated `run_level` with unchanged inputs gives new `attempt_id`, current result — the last one.
- [ ] **Step 2: Run** — FAIL. **Step 3:** implementation on top of `run_check` (`governance/edge_check/check.py`): subject — node file in the wave branch worktree, bases — upstream files **in base** (`ops.show_file` to temp dir) plus source layer for charter; `call` is forwarded. **Step 4:** PASS. **Step 5: Commit** `git commit -m "feat(edge_check): wave coordinator — edge composition from profile, result ledger"`

---

### Task 7: Runner — wave cycle (wave branch, level authoring, gate over projection, edge-check)

**Files:**
- Modify: `governance/runner.py` (`advance` 349–398; `_step_branch` 1167–1206; `_step_materialize_brief` 1207–1262; `_step_authoring` 1476–1690; `_step_commit` 1687; `_step_gate` 1804–2228; new `_step_edge`; `_STOPPED_RESET_OPS`)
- Test: `tests/test_governance_runner.py` (FakeOps: `switch_to`, `edge_results: dict[str, str]`, per-wave log)

**Interfaces:**
- Consumes: Task 2 (`state.authoring`, `state.wave`), Task 3 (`wave_profile_dir`, `verify_wave_profile_dir`), Task 6 (`coordinator.run_level`).
- Produces: in `waves` mode steps S1–S4 go by keys `branch-<w>`, `materialize-brief-<w>` (`w = state.wave`, 1-based), `author-<node>` (only level `state.wave − 1` nodes), `commit-<w>`, `gate-<w>`, `edge-<w>`; function `wave_key(base: str, wave: int) -> str`; predicate `_upstream_ready(state, ops, dag, level) -> str | None` (invariant 1: all nodes of levels < level are `approved` in base and none is `stale`; refusal text — the nodes); stops `stopped_stale`, `stopped_review` (edge), `stopped_gate` ("projection mismatch").

- [ ] **Step 1: Failing tests** (FakeOps.author writes nodes as today; `gate_candidate` — queue; new attribute `edge_results: dict[str, str] = {}` — verdict by node, default PASS)

```python
def test_waves_run_authors_only_level_zero_and_stops_at_edge_fail(tmp_path, runs_root):
    ops = FakeOps(edge_results={"charter": "FAIL"})
    state = runner.start(**_start_kwargs(tmp_path, "r-w-edge", ops), authoring="waves")
    assert ops.authored == ["charter"]
    assert state.wave == 1 and state.status == "stopped_review"
    assert (rs.run_dir("r-w-edge") / "edge-findings.txt").exists()
    assert state.ops["branch-1"]["status"] == "completed"
    assert ops.switched == [("spec/WS-1-behaviour-w1", "master")]


def test_waves_gate_uses_projected_profile_with_siblings(tmp_path, runs_root):
    ops = FakeOps()
    state = runner.start(**_start_kwargs(tmp_path, "r-w-gate", ops), authoring="waves")
    profile_arg = [c for c in ops.calls if c[0] == "gate_check_candidate"][0][2]
    assert profile_arg.endswith("profile-w1/team-exp.yaml")
    assert (Path(profile_arg).parent / "roles.yaml").exists()


def test_waves_local_completeness_is_by_level(tmp_path, runs_root):
    ops = FakeOps()
    state = runner.start(**_start_kwargs(tmp_path, "r-w-compl", ops), authoring="waves")
    assert state.status != "stopped_gate", "GC-COMPLETENESS with full profile would stop W1"


def test_waves_refuse_to_author_level_when_upstream_not_approved(tmp_path, runs_root):
    ops = FakeOps()
    state = runner.start(**_start_kwargs(tmp_path, "r-w-up", ops), authoring="waves")
    state.wave = 2; state.status = "running"; rs.save(state)   # W2: charter not approved in base
    result = runner.advance(state, ops)
    assert result.status == "stopped_stale" and "charter" in ops.comments[-1]
```

- [ ] **Step 2: Run** — FAIL.

- [ ] **Step 3: Implementation**

- `wave_key(base, wave)` → `f"{base}-{wave}"`; in `legacy` mode keys are as before (function returns `base`).
- `_step_branch`: in `waves` — `state.branch = f"spec/{ws}-behaviour-w{state.wave}"`, dirty guard, `ops.switch_to(target_dir, branch, base_ref or "master")` (**after** `checkout_and_pull(base)` — fresh base), op `branch-<w>`.
- `_step_materialize_brief`: key `materialize-brief-<w>`, body unchanged.
- `_step_authoring`: in `waves` before the loop — `_upstream_ready(state, ops, dag, level=state.wave - 1)`; refusal → `stopped_stale` with `_stop_with_comment`; loop only over `_AUTHOR_STEPS` with `levels[kind] == state.wave - 1`; `--reopen` (Task 10) removes the file and op in advance.
- `_step_commit`: key `commit-<w>`.
- `_step_gate`: in `waves` — `projected = wave_profile_dir(state.target_dir, state.profile, state.wave, run_dir)`, then `mismatch = verify_wave_profile_dir(state.target_dir, state.profile, projected, state.wave - 1)` IMMEDIATELY before calling the gate → `stopped_gate` "projection mismatch: …"; `gate_check_candidate(target_dir, bundle_dir, str(projected))`; local GC-COMPLETENESS — by `bundle_dag.dag_upto(dag, state.wave - 1)`; key `gate-<w>`.
- `_step_edge` (after gate): `(run_dir / "edge-findings.txt").unlink(missing_ok=True)`; `result = coordinator.run_level(state, run_dir, state.wave, projected, call=None)`; code 0 → `op_complete(edge-<w>)`; code 1 → findings file from `records[*].findings`, `stopped_review`; code 3 → findings with `error_code`, `stopped_review`. In `legacy`, the step is a no-op.
- `advance`: step list in `waves` — `_step_interview, _step_branch, _step_materialize_brief, _step_authoring, _step_commit, _step_gate, _step_edge, _step_candidate (Task 8)`; after `waiting_human_merge` of the wave — Task 9.
- `_STOPPED_RESET_OPS` — static dict, `resume` iterates it, and `_reset_stopped_author` pops static `_BUNDLE_EDIT_RESET_OPS`: both are replaced by function `reset_ops_for(state) -> tuple[str, ...]` — in `legacy` returns previous tuples, in `waves` — `commit-<w>`, `gate-<w>`, `edge-<w>` of the current wave (without `push`/`ready`/`review`); `stopped_stale: ()`. Tests of `_STOPPED_RESET_OPS` from legacy remain green: the dict is preserved as source for `legacy`.
- `console_model.PIPELINE_KEYS` — static tuple, covered by tests FR-04 (index `"commit"`) and `_REQUIRED_STEP_KEYS`: in Task 7 it is not touched — **between Task 7 and Task 11 the console shows wave progress incorrectly** (intermediate state named; legacy shows correctly); Task 11 introduces `pipeline_keys(state)` with the tuple preserved.

- [ ] **Step 4: Run** `uv run --frozen pytest tests/test_governance_runner.py -q` — PASS (legacy tests unchanged).

- [ ] **Step 5: Commit** `git commit -m "feat(runner): wave cycle — wave branch, level authoring, gate over projection, mandatory edge-check"`

---

### Task 8: Edge-check slice 3 — publish adapter and `_step_candidate`

**Files:**
- Create: `governance/edge_check/publish.py`
- Modify: `governance/runner.py` (new `_step_candidate`), `governance/ops.py` (`Ops.publish_review(repo_slug, pr, *, event: str, body: str, marker: str) -> bool` — `gh api pulls/<n>/reviews` under profile `~/.config/review`; protocol + RealOps + FakeOps)
- Test: `tests/test_governance_edge_check_publish.py`, `tests/test_governance_runner.py`

**Interfaces:**
- Consumes: Task 5 (`propose_from_source`, `_publish_candidate(push=False/True)`), Task 6 (`LevelResult`).
- Produces: `publish.publish_wave(state, ops, key, level_result) -> int` — (1) verifies surface D16: changed paths of the request commit ⊆ {node files of the request, `stale` cascade, `00-discovery/*` for W1} — otherwise `RuntimeError` before PR; (2) writes `workstreams/<ws>/evidence/edge-check/<node>--<edge_id>.json` (one file per edge) from coordinator records, commits in one commit on top of the request head, `al.record_head_sha` (overwrite), `ops.push_branch`; (3) `_publish_candidate(push=True)` creates/adopts the PR; (4) verify PR head == recorded `head_sha` (otherwise code 4); (5) `ops.publish_review(..., event="APPROVE", body=<checklist with identity and SHA>, marker="edge-check")` — only when `verdict == "PASS"`; a human's `CHANGES_REQUESTED` is not dismissed (reads `ops.pr_reviews`, if present — code 1); codes 0/1/3/4 from runner dict.
- `_step_candidate` (key `candidate-<w>`): base for preparation — `_base_ref(state)` (known run context; before the first candidate `state.base_ref` is empty and falls back to `master`, as in approve_node); `outcome = an.propose_from_source(state, ops, nodes_of_level, head_sha_of_branch)` — PR does NOT exist yet (`push=False`); `op_start(candidate-<w>, request=outcome.request)` — request key is written to op write-ahead (needed in Task 9, R3); `code = publish_wave(...)` — creates/adopts PR (step 3); **after** successful step 3 — `state.base_ref = pr_facts(candidate_pr)["baseRefName"] or "master"` (in waves nobody else sets it — legacy set it in `_step_verdict`); 0 → `waiting_human_merge` with `state.wave` and `candidate_pr` in comment; 4 → reset `gate-<w>`/`edge-<w>`, retry; 1/3 → `stopped_review`. Test of fresh W1: order of external calls `propose → publish(create PR) → pr_facts(<created PR number>)`, no `pr_facts(None)`.

- [ ] **Step 1: Failing tests** — approve_node harness (real git): after `propose_from_source` + `publish_wave` the request branch contains `evidence/edge-check/charter--charter-vs-customer-brief.json` and `…--charter-vs-engineer-brief.json`, request `head_sha` == branch head, PR has `APPROVED` review from reviewer login with marker `edge-check`; foreign path in request commit → `RuntimeError` before PR; repeated `publish_wave` (crash between push and review) is idempotent — criterion: request branch tree already contains `evidence/edge-check/*.json` with the same bytes ⇒ evidence commit is not created, `head_sha` does not change, only review is published. Runner (FakeOps): `_step_candidate` gives `waiting_human_merge` with comment naming the PR number and wave.
- [ ] **Step 2: Run** — FAIL. **Step 3:** implementation per interface. **Step 4:** PASS. **Step 5: Commit** `git commit -m "feat(edge_check): publish adapter — evidence in candidate, edge-check approving review, runner candidate step"`

---

### Task 9: Wave resume — candidate reconciliation, agentic finalize, next wave

**Files:**
- Modify: `governance/runner.py` (`resume` 451–545; `_reconcile_pr_merged_out_of_band` 547–609; new `_finalize_wave`; `_step_s8` entry after W5)
- Test: `tests/test_governance_runner.py` (FakeOps: `pr_reviews`, `approve_node_calls`) + end-to-end test on the approve_node harness

**Interfaces:**
- Consumes: Task 8; `an.approve_node` (finalize path), `ops.review` (finalize-PR attestation), `_missing_approving_review`.
- Produces: in `waves`: `resume` on `waiting_human_merge` finds the wave request **by saved key** — `state.ops[f"candidate-{wave}"]["request"]` (written write-ahead in `_step_candidate`, R2) — and reads its record `state.ops[key]` **including terminal statuses**: `completed` → wave already completed, only advance (`state.wave += 1`, exactly one transition, no repeated candidate/review); `abandoned`/`invalidated` → `stopped_stale`-like stop with reason ("wave request is terminal — new candidate via `--reopen`"); live → as below. Not `live_request_over` (excludes terminals — a crash between `complete_request` and saving the next wave would leave resume without a request) and not "last completed node request" (after `--reopen` a node has a history of attempts); `pr_facts(candidate_pr)`: OPEN → wait; MERGED (or merge fact already recorded) → `_finalize_wave`: `an.approve_node(state, ops, node)` (phase 2 + finalize-PR), then `ops.review(state.repo, finalize_pr)` (attestation; non-zero code → "finalize left to human", `waiting_human_merge` with reason) and repeated `approve_node` (agentic merge of finalize); request `completed` → `state.wave += 1`, `status = "running"`, `advance` (next wave) or after W5 (`state.wave > bundle_dag.wave_count(dag)`) — `_step_s8`. Reconciliation "merge outside runner" is keyed on `candidate_pr` of the request, not on `state.pr`.

- [ ] **Step 1: Failing tests** — (a) FakeOps: after `waiting_human_merge(wave=1)` mark candidate MERGED → `resume` calls approve_node twice and `review` on finalize, `state.wave == 2`, requirements are authored; (a′) approve_node harness: crash after `record_merge` (finalize-PR open, request at `AWAIT_FINALIZE_MERGE` step) → `resume` finds request by key from `candidate-<w>` and completes finalize; (a‴) crash/reload after `persist(completed)` and BEFORE `persist(state.wave += 1)`: `resume` makes exactly one transition to the next wave, `approve_node`/`review`/`create_pr` are not called again (FakeOps log empty for these keys); (a″) `state.base_ref` after `_step_candidate` equals `baseRefName` of the created candidate-PR, read AFTER its creation (FakeOps log: `create_pr` before `pr_facts`); (b) `review` on finalize returned 6 → status `waiting_human_merge`, comment "finalize left to human"; (c) end-to-end on approve_node harness: five waves → five human `merge_pr` → `read_dag_state` = approved DAG → `deliver_for_run` passes (number of human acts = 5 + approve tasks).
- [ ] **Step 2: Run** — FAIL. **Step 3:** implementation. **Step 4:** PASS. **Step 5: Commit** `git commit -m "feat(runner): wave resume — reconciliation by candidate, agentic finalize after attestation, advance to next level"`

---

### Task 10: `--reopen <node>` and `stopped_stale`

**Files:**
- Modify: `governance/runner.py` (`reopen(run_id, node, ops, *, manual: bool)`), `governance/task_bridge.py:3947-4030` (CLI `--reopen`, `--manual`), `governance/approve_node.py` (`stale_below_top_level(state, ops, dag) -> list[str]` — public predicate)
- Test: `tests/test_governance_runner.py`, `tests/test_governance_approve_node.py`

**Interfaces:**
- Produces: `runner.reopen(run_id, node, ops, manual=False) -> RunState`: `state.wave = level(node) + 1`; wave branch is created with a **new name** `spec/<ws>-behaviour-w<k>-r<n>` (`n` — reopen counter for the wave in `state.ops`, `reopen-<w>`: `count`), not by recreating `…-w<k>`: the previous author branch was already pushed and its history is not in base — `switch -C` + regular `push -u` would give non-fast-forward; `_step_branch` reads the name from `state.branch`; the node file is deleted from the worktree and `author-<node>` is reset; `manual` → `stopped_author` with hint; otherwise `advance` (authoring again → gate → candidate over new text; `_publish_candidate` cascades `stale` to lower nodes in base). `stale_below_top_level` — `stale` nodes in base below the top approved level; `_upstream_ready` uses it for `stopped_stale`; after re-approval by levels (requests without `source_sha`, Task 5) progression resumes.

- [ ] **Step 1: Failing tests** — approve_node harness: W1..W3 approved; `reopen(run_id, "requirements")` → FakeOps not applicable, harness is real git with origin: after W1..W3 remote branch `…-w2` exists; `reopen(run_id, "requirements")` creates `…-w2-r1` from base without `10-requirements.md` and pushes it without non-fast-forward (verified by real `git push`); after authoring (file written by test) and `propose_from_source` candidate carries `stale` for `15-behaviour-spec.md`; after merge/finalize `stale_below_top_level` == `["behaviour-spec"]`; `deliver_for_run` refuses; re-approval of behaviour-spec via request without `source_sha` → empty → progression.
- [ ] **Steps 2–5:** FAIL → implementation → PASS → `git commit -m "feat(runner): --reopen — explicit node reopening, stopped_stale and re-approval by levels"`

---

### Task 11: `spec-loop`, console, documents

**Files:**
- Modify: `governance/spec_loop.py` (flag `--waves` → `authoring="waves"`; pause messages name the wave and candidate-PR; recovery from GitHub facts for a wave run: `prs_by_head_prefix("spec/<ws-id>-approve-")` → candidates by glob `patterns.env`; "last wave" = maximum `(W, K, A)` from branch name among PRs with `state == MERGED`; body must carry `run-id:` (otherwise refuse "PR without run-id — can't recover"); OPEN candidate/finalize → refuse "approval in flight, recover after merge"; multiple MERGED with same `(W, K, A)` → refuse with list; zero — `None` (new run). Recovered ledger: `authoring=waves`, `wave = K + 1`, wave requests ≤ K — `completed` by MERGED finalize-PR fact; `_APPROVE_NODE_HINT` and docstring — two models), `governance/console_model.py` (`pipeline_keys(state)` — per-wave keys in wave mode with preserved tuple `PIPELINE_KEYS` for legacy and FR-04 tests; wave and edge-check display), `CLAUDE.md`, `README.md`, `docs/superpowers/specs/2026-09-09-tasks-supersede-contract-design.md` (§I12: wave request over wave branch bytes, acts table), `TODO.md`
- Test: `tests/test_governance_spec_loop.py`, `tests/test_governance_console_model.py`

- [ ] **Step 1: Failing tests** — `spec-loop --waves` starts a run with `authoring == "waves"`; pause prints `wave=<k>` and `candidate-PR #<n>`; recovery finds the run by the last wave candidate; console shows `edge-1 … edge-5`.
- [ ] **Steps 2–5:** FAIL → implementation → PASS → `git commit -m "feat(spec_loop,console): wave mode button, recovery by candidate, wave and edge-check display"`

---

### Task 12: Neighbor request, full run, PR, live acceptance

- [ ] **Step 1: Inbox issue in steward** (ADR-ECO-006): `slug: gate-check-upto-level`, `from: devtools#<PR>` — flag `gate-check --candidate --upto <node>` as target state instead of profile projection by copy (spec S5, §7).
- [ ] **Step 2: Full run** `uv run --frozen pytest -q` — PASS; `make plan-check-selftest` — OK.
- [ ] **Step 3: TODO** — `@id:sequential-node-approval` and `@id:bundle-edge-check` (slices 2–3) are closed by the code PR; traps — in the item body.
- [ ] **Step 4: Code PR** — branch `feat/sequential-node-approval`; review by terminal run (1 full + 1 targeted); agentic merge (no harness paths).
- [ ] **Step 5: Live acceptance** (spec §6.3): `make spec-loop … ARGS='--brief … --waves'` on a tiny subject; evidence `docs/evidence/<date>-waves-live-run.md`: 6 human acts, edge-check evidence and its review on each candidate, zero paid model reviews on candidate/finalize, zero node edits after approval without `--reopen`. Until two live runs the default remains `legacy` (S13).

---

## Self-review

- **Spec coverage:** S1/§3.3 — Task 1; S13 — Task 2, 11; S5 — Task 3, 7; S2/S4 — Task 4, 5; S6 — Task 6, 7; S7 — Task 8; S8/S10 — Task 9; S11/§3.4 — Task 10; S9 — Task 7, 10; S12/§6.3 — Task 9(c), 12; §7 projection risk — Task 12 Step 1.
- **Placeholders:** bodies of Task 6, 8, 9, 10, 11 are defined by interfaces and tests (implementation steps — "per interface"); tests for Task 5 (b–d) and Task 6 are described in words — the implementer expands them following the pattern (a). This is the deliberate detail level for the second and third slices, where the exact form depends on Tasks 5–7; before executing each such task the implementer writes out the test following the pattern and runs it red.
- **Types:** `wave_key(base, wave)`, `state.wave` (int, wave number, 1-based), `propose_from_source(state, ops, node_ids, source_sha)`, `LevelResult(records, verdict, exit_code)`, `publish_wave(state, ops, key, level_result) -> int` — end-to-end.
- **Order:** after each task the previous path (`authoring="legacy"`) works; the wave path becomes traversable end-to-end after Task 9.
