# Tasks-spec reissue (supersede) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Authorized reissue of a tasks-spec after correction of the parent bundle — a new delivery generation with its own branch, its own PR and its own ledger entry.

**Architecture:** `tasks-deliver-v<N>` revisions in `run.json` (old entries are immutable, forward link via `supersedes`); prospective post-stamp anchor as delivery identity; provenance correction-PR as the stamp signature source; reconciliation and commit restoration tables as explicit transitions, not "continue from step N".

**Tech Stack:** Python stdlib + PyYAML (`governance/` canon), pytest,
FakeOps/`_StubOps` fixtures.

**Spec:** `docs/superpowers/specs/2026-09-09-tasks-supersede-contract-design.md`
(merged PR #163). Conflicts resolved in favor of spec.

## Global Constraints

- Revision key is exactly `tasks-deliver-v<N>`; `N` is derived FROM THE LEDGER
  (maximum existing revision + 1), not from branch names.
- Terminal revision statuses — only `completed` and `abandoned`. There is NO
  `superseded` status: the link is expressed by `supersedes: <N>` field in the new revision.
- Completed revisions and op `tasks-deliver` (v1) are NEVER overwritten.
- Equal anchor — success (RC 0) and tracelessness: `run.json` before and after
  matches byte-for-byte.
- No automatic merges; reissue opens a PR and stops.
- Order inside delivery does not change: dirty-guard → `checkout_and_pull` →
  existence/composition/preflight/DT-graph → `ensure_branch` → stamp → render →
  commit → push → `create_draft_pr`.
- `git` checkout is not a delivery effect; tracelessness refers to `run.json`.
- Style — neighboring code canon; 88 chars; no ruff gate in repo.
- Tests: `uv run --frozen --group governance python -m pytest tests/ -q; echo RC=$?`.

## File map

- Modify: `governance/task_bridge.py` (revisions, prospective stamp,
  provenance, reconciliation, CLI flags), `governance/ops.py` (new
  read-only git/gh operations), `README.md` (flag descriptions).
- Test: `tests/test_governance_task_bridge.py` (all new scenarios),
  `tests/test_governance_ops.py` (new Ops-method contract).

---

### Task 1: Ops — read-only primitives for provenance and restoration

**Files:**
- Modify: `governance/ops.py`
- Test: `tests/test_governance_ops.py`

**Interfaces:**
- Produces (consumed by Tasks 2–7):
  - `Ops.last_commit_touching(target_dir: str, rel_path: str) -> str | None`
  - `Ops.prs_containing_commit(repo_slug: str, sha: str) -> list[dict]`
  - `Ops.rev_parse(target_dir: str, ref: str) -> str | None`
  - `Ops.blob_in_commit(target_dir: str, sha: str, rel_path: str) -> str | None`
  - `Ops.commit_parent(target_dir: str, sha: str) -> str | None`

- [ ] **Step 1: Red tests** (`tests/test_governance_ops.py`)

```python
def test_ops_protocol_declares_provenance_primitives() -> None:
    from governance.ops import Ops

    for name in (
        "last_commit_touching", "prs_containing_commit",
        "rev_parse", "blob_in_commit", "commit_parent",
    ):
        assert hasattr(Ops, name), name


def test_real_ops_last_commit_touching_returns_none_without_history(
    tmp_path,
) -> None:
    """Empty repo: `git log` gives rc != 0, but the honest answer is "no history"."""
    import subprocess
    from governance.ops import RealOps

    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    assert RealOps().last_commit_touching(str(tmp_path), "nope.md") is None
```

- [ ] **Step 2: Run — FAIL.**

Run: `uv run --frozen --group governance python -m pytest tests/test_governance_ops.py -q; echo RC=$?`

- [ ] **Step 3: Implementation in `governance/ops.py`**

Add declarations to `Ops` protocol, add implementations to `RealOps`. Neighbor canon: `subprocess.run(..., capture_output=True, text=True)`, rc != 0 —
`RuntimeError` with stderr text (transient failure is NOT equal to "no data").

```python
    def last_commit_touching(self, target_dir: str, rel_path: str) -> str | None:
        """SHA of the last commit that changed rel_path; None — not changed.

        HEAD is checked FIRST: in a repo without commits `git log`
        exits with rc != 0, and treating that as failure would mean refusing
        where the honest answer is "no history" (review comment PR #164).
        """
        if self.rev_parse(target_dir, "HEAD") is None:
            return None
        done = subprocess.run(
            ["git", "-C", target_dir, "log", "-1", "--format=%H", "--", rel_path],
            capture_output=True, text=True,
        )
        if done.returncode != 0:
            raise RuntimeError(
                f"last_commit_touching: git log rc={done.returncode}: "
                f"{done.stderr.strip()}"
            )
        sha = done.stdout.strip()
        return sha or None

    def prs_containing_commit(self, repo_slug: str, sha: str) -> list[dict]:
        """PRs containing the commit (gh API). Request failure — RuntimeError.

        Endpoint returns REST form: `state: open|closed`, `merged_at`,
        `merge_commit_sha`, and `merged_by` comes as **null** even for
        a merged PR (verified on live response, review comment #164).
        Therefore only shape normalization here: snake_case → expected
        keys, `state` → OPEN|CLOSED|MERGED based on `merged_at`. Signature
        (`mergedBy`) is fetched separately via `pr_facts` — see Task 3.
        """
        done = subprocess.run(
            ["gh", "api", f"repos/{repo_slug}/commits/{sha}/pulls",
             "--jq", "[.[] | {number, "
                     "state: (if .merged_at then \"MERGED\" "
                     "else (.state | ascii_upcase) end), "
                     "baseRefName: .base.ref, mergedAt: .merged_at, "
                     "mergeCommit: .merge_commit_sha}]"],
            capture_output=True, text=True,
        )
        if done.returncode != 0:
            raise RuntimeError(
                f"prs_containing_commit: gh api rc={done.returncode}: "
                f"{done.stderr.strip()}"
            )
        try:
            found = json.loads(done.stdout or "[]")
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"prs_containing_commit: invalid JSON: {done.stdout!r}"
            ) from exc
        return found

    def rev_parse(self, target_dir: str, ref: str) -> str | None:
        """SHA of ref; None — ref not found (normal case, not a failure)."""
        done = subprocess.run(
            ["git", "-C", target_dir, "rev-parse", "--verify", "--quiet", ref],
            capture_output=True, text=True,
        )
        return done.stdout.strip() or None

    def blob_in_commit(
        self, target_dir: str, sha: str, rel_path: str
    ) -> str | None:
        """Blob hash of file in commit; None — file not in it."""
        done = subprocess.run(
            ["git", "-C", target_dir, "rev-parse", f"{sha}:{rel_path}"],
            capture_output=True, text=True,
        )
        return done.stdout.strip() if done.returncode == 0 else None

    def commit_parent(self, target_dir: str, sha: str) -> str | None:
        """SHA of first parent; None — root commit or commit not found."""
        done = subprocess.run(
            ["git", "-C", target_dir, "rev-parse", "--verify", "--quiet",
             f"{sha}^1"],
            capture_output=True, text=True,
        )
        return done.stdout.strip() or None
```

- [ ] **Step 4: Run — PASS; full suite.**

- [ ] **Step 5: Commit**

```bash
git add governance/ops.py tests/test_governance_ops.py
git commit -m "feat(ops): read-only provenance and commit restoration primitives"
```

---

### Task 2: Revisions in ledger — numbering, reading, writing intent

**Files:**
- Modify: `governance/task_bridge.py`
- Test: `tests/test_governance_task_bridge.py`

**Interfaces:**
- Produces:
  - `_REVISION_PREFIX = "tasks-deliver-v"`
  - `_revisions(state) -> list[tuple[int, dict]]` — (N, op) in ascending N order
  - `_last_delivery(state) -> tuple[int, dict] | None` — last delivery entry:
    max revision or v1-op `tasks-deliver`; N=1 for v1
  - `_next_revision(state) -> int` — max(N) + 1, minimum 2
  - `_start_revision(state, n, intent: dict) -> None` — write-ahead
    `op_start` equivalent with full intent
  - `_complete_revision(state, n, **result) -> None`
  - `_abandon_revision(state, n, reason: str) -> None`

- [ ] **Step 1: Red tests**

```python
def test_revision_numbering_starts_at_two_and_grows(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch)
    assert tb._next_revision(state) == 2
    tb._complete_revision(state, 2, pr=10, anchor="a")
    assert tb._next_revision(state) == 3


def test_last_delivery_prefers_highest_revision(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch)
    n, op = tb._last_delivery(state)
    assert (n, op["pr"]) == (1, 5)
    tb._complete_revision(state, 2, pr=10, anchor="a")
    n2, op2 = tb._last_delivery(state)
    assert (n2, op2["pr"]) == (2, 10)


def test_start_revision_records_full_intent(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch)
    tb._start_revision(state, 2, {
        "branch": "spec/WS-alpha-7-tasks-v2",
        "base_sha": "deadbeef",
        "prospective_anchor": "anchor2",
        "approval_pr": 77,
        "tasks_version": 3,
        "dag": ["00-charter.md"],
        "dag_source": "previous_delivery",
        "supersedes": 1,
        "expected_generated_at": "2026-09-09T10:00:00+03:00",
        "tasks_blob": "blob2",
    })
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["status"] == "started"
    assert saved["revision"] == 2
    assert saved["head_sha"] is None
    assert saved["supersedes"] == 1
    assert saved["base_sha"] == "deadbeef"


def test_abandon_revision_is_terminal_and_keeps_reason(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch)
    tb._start_revision(state, 2, {"branch": "b", "base_sha": "s"})
    tb._abandon_revision(state, 2, "operator closed PR #99")
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["status"] == "abandoned"
    assert "PR #99" in saved["reason"]


def test_completed_v1_op_is_never_rewritten(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch)
    before = dict(state.ops["tasks-deliver"])
    tb._complete_revision(state, 2, pr=10, anchor="a")
    assert rs.load("r-recon").ops["tasks-deliver"] == before
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation** (in `governance/task_bridge.py`, next to
      `deliver_for_run`)

```python
#: Reissue revision key. v1 lives under the historical `tasks-deliver`
#: (spec §I4): renaming it would mean rewriting the ledger.
_REVISION_PREFIX = "tasks-deliver-v"
_V1_KEY = "tasks-deliver"


def _revisions(state: RunState) -> list[tuple[int, dict]]:
    """(N, op) of all reissue revisions in ascending N order."""
    found: list[tuple[int, dict]] = []
    for key, op in state.ops.items():
        if not key.startswith(_REVISION_PREFIX):
            continue
        suffix = key[len(_REVISION_PREFIX):]
        if suffix.isdigit():
            found.append((int(suffix), op))
    return sorted(found)


def _last_delivery(state: RunState) -> tuple[int, dict] | None:
    """Last delivery entry: highest revision or v1; None — no deliveries.

    Revisions with status `abandoned` are skipped: they delivered nothing,
    and comparing anchor with them is not possible.
    """
    for n, op in reversed(_revisions(state)):
        if op.get("status") != "abandoned":
            return n, op
    v1 = state.ops.get(_V1_KEY)
    return (1, v1) if v1 else None


def _next_revision(state: RunState) -> int:
    """Next N: max from ledger + 1, minimum 2 (v1 is historical)."""
    revs = _revisions(state)
    return (revs[-1][0] + 1) if revs else 2


def _start_revision(state: RunState, n: int, intent: dict) -> None:
    """Write-ahead revision intent (§I4): written BEFORE the single effect."""
    state.ops[f"{_REVISION_PREFIX}{n}"] = {
        "status": "started", "revision": n, "head_sha": None, **intent,
    }
    save(state)


def _complete_revision(state: RunState, n: int, **result: object) -> None:
    state.ops[f"{_REVISION_PREFIX}{n}"] = {
        **state.ops.get(f"{_REVISION_PREFIX}{n}", {"revision": n}),
        "status": "completed", **result,
    }
    save(state)


def _abandon_revision(state: RunState, n: int, reason: str) -> None:
    """Terminal `abandoned` with reason — reason is stored forever."""
    key = f"{_REVISION_PREFIX}{n}"
    if key not in state.ops:
        raise RuntimeError(f"revision {n} not in ledger — nothing to abandon")
    if state.ops[key].get("status") == "completed":
        raise RuntimeError(
            f"revision {n} completed (PR #{state.ops[key].get('pr')}) — "
            "completed entry is not mutated"
        )
    state.ops[key] = {**state.ops[key], "status": "abandoned", "reason": reason}
    save(state)
```

- [ ] **Step 4: Run — PASS; full suite.**

- [ ] **Step 5: Commit**

```bash
git add governance/task_bridge.py tests/test_governance_task_bridge.py
git commit -m "feat(bridge): reissue revisions in ledger — numbering, intent, terminal statuses"
```

---

### Task 3: Provenance correction-PR

**Files:**
- Modify: `governance/task_bridge.py`
- Test: `tests/test_governance_task_bridge.py`

**Interfaces:**
- Consumes: `Ops.last_commit_touching`, `Ops.prs_containing_commit` (Task 1).
- Produces: `_resolve_correction_pr(state, ops, anchor_rel, base_ref,
  approval_pr: int | None) -> tuple[int, str, str]` → `(pr, approved_by,
  approved_at)`; any obstacle — `RuntimeError`.

- [ ] **Step 1: Red tests**

```python
class _ProvOps(_StubOps):
    def __init__(self, commit="c1", prs=None):
        super().__init__()
        self.commit, self.prs = commit, (prs if prs is not None else [])

    def last_commit_touching(self, target_dir, rel_path):
        return self.commit

    def prs_containing_commit(self, repo_slug, sha):
        return self.prs

    def pr_facts(self, repo_slug, pr):
        # Signature lives HERE, not in the commit's PR list (review #164).
        return {
            "state": "MERGED", "baseRefName": "master",
            "mergedAt": "2026-09-09T05:00:00Z",
            "mergedBy": {"login": "andrei-shtanakov"},
        }


_MERGED_PR = {
    "number": 403, "state": "MERGED", "baseRefName": "master",
    "mergedAt": "2026-09-09T05:00:00Z", "mergedBy": "andrei-shtanakov",
    "mergeCommit": "c1",
}


def test_provenance_single_merged_candidate(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    pr, by, at = tb._resolve_correction_pr(
        state, _ProvOps(prs=[_MERGED_PR]),
        "workstreams/WS-alpha-7/spec/30-decomposition.md", "master", None,
    )
    assert (pr, by) == (403, "andrei-shtanakov")
    assert at.startswith("2026-09-09")


def test_provenance_zero_candidates_refuses(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    with pytest.raises(RuntimeError, match="no signature source"):
        tb._resolve_correction_pr(
            state, _ProvOps(prs=[]), "a/b.md", "master", None
        )


def test_provenance_two_candidates_refuses(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    other = {**_MERGED_PR, "number": 999}
    with pytest.raises(RuntimeError, match="no signature source"):
        tb._resolve_correction_pr(
            state, _ProvOps(prs=[_MERGED_PR, other]), "a/b.md", "master", None
        )


def test_provenance_no_commit_touching_anchor_refuses(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    with pytest.raises(RuntimeError, match="not changed"):
        tb._resolve_correction_pr(
            state, _ProvOps(commit=None), "a/b.md", "master", None
        )


def test_provenance_explicit_flag_is_verified_not_trusted(
    tmp_path, monkeypatch
):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)

    class _Explicit(_ProvOps):
        def pr_facts(self, repo_slug, pr):
            return {"state": "OPEN", "baseRefName": "master"}

    with pytest.raises(RuntimeError, match="not merged"):
        tb._resolve_correction_pr(
            state, _Explicit(), "a/b.md", "master", 500
        )
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

```python
def _resolve_correction_pr(
    state: RunState,
    ops: Ops,
    anchor_rel: str,
    base_ref: str,
    approval_pr: int | None,
) -> tuple[int, str, str]:
    """PR that delivered correction → (number, approved_by, approved_at).

    Spec §I7: stamp signature comes from the correction-PR, not the original
    bundle-PR — otherwise the stamp claims the current bytes were approved by
    someone who approved a different version. Zero or more than one candidates — refusal:
    no guessing allowed. `--approval-pr` replaces SEARCH (steps 1–3), but not
    VERIFICATION (step 4).
    """
    if approval_pr is None:
        sha = ops.last_commit_touching(state.target_dir, anchor_rel)
        if sha is None:
            raise RuntimeError(
                f"{anchor_rel} not changed in {base_ref} history — "
                "correction not found, no signature source"
            )
        candidates = [
            p for p in ops.prs_containing_commit(state.repo_slug, sha)
            if p.get("state") == "MERGED" and p.get("baseRefName") == base_ref
        ]
        if len(candidates) != 1:
            raise RuntimeError(
                f"commit {sha[:7]} linked to {len(candidates)} merged "
                f"PRs in {base_ref} — no signature source; name PR "
                "explicitly: --approval-pr <n>"
            )
        number = candidates[0]["number"]
        # Signature — separate request: commits/<sha>/pulls endpoint returns
        # merged_by: null even for a merged PR (review #164).
        facts = ops.pr_facts(state.repo_slug, number)
        if facts.get("state") != "MERGED":
            raise RuntimeError(
                f"PR #{number} found by commit, but its state "
                f"{facts.get('state')!r} — no signature source"
            )
        merged_by = (facts.get("mergedBy") or {}).get("login")
        merged_at = facts.get("mergedAt")
    else:
        number = approval_pr
        facts = ops.pr_facts(state.repo_slug, number)
        if facts.get("state") != "MERGED":
            raise RuntimeError(
                f"--approval-pr {number}: PR not merged "
                f"(state={facts.get('state')!r}) — same check as "
                "automatic search"
            )
        if facts.get("baseRefName") != base_ref:
            raise RuntimeError(
                f"--approval-pr {number}: targets "
                f"{facts.get('baseRefName')!r}, not {base_ref!r}"
            )
        merged_by = (facts.get("mergedBy") or {}).get("login")
        merged_at = facts.get("mergedAt")
    if not merged_by or not merged_at:
        raise RuntimeError(
            f"PR #{number}: no mergedBy/mergedAt — stamp signature incomplete"
        )
    return number, merged_by, merged_at
```

- [ ] **Step 4: Run — PASS; full suite.**

- [ ] **Step 5: Commit**

```bash
git add governance/task_bridge.py tests/test_governance_task_bridge.py
git commit -m "feat(bridge): provenance correction-PR — search, verification, explicit --approval-pr"
```

---

### Task 4: Prospective stamp and anchor

**Files:**
- Modify: `governance/task_bridge.py`
- Test: `tests/test_governance_task_bridge.py`

**Interfaces:**
- Consumes: `stamp_bundle_approved` (existing), `_dag_for`, `_node_id`.
- Produces: `_prospective_anchor(target_dir, bundle_dir, approved_by,
  approved_at, legacy_bundle) -> str` — blob hash of terminal node AFTER
  stamp, computed WITHOUT writing to disk.

- [ ] **Step 1: Red tests**

```python
def test_prospective_anchor_matches_real_stamp(tmp_path) -> None:
    """Prospective anchor equals what the actual stamp will produce."""
    from governance import task_bridge as tb
    from governance.stale_adapter import blob_sha1

    target = _target(tmp_path)
    prospective = tb._prospective_anchor(
        str(target), "workstreams/WS-alpha-7/spec", "ai-prosto",
        "2026-09-09T05:00:00Z", None,
    )
    tb.stamp_bundle_approved(
        str(target), "workstreams/WS-alpha-7/spec", "ai-prosto",
        "2026-09-09T05:00:00Z",
    )
    actual = blob_sha1(
        (target / "workstreams/WS-alpha-7/spec/30-decomposition.md")
        .read_text(encoding="utf-8")
    )
    assert prospective == actual


def test_prospective_anchor_writes_nothing(tmp_path) -> None:
    from governance import task_bridge as tb
    from governance.stale_adapter import blob_sha1

    target = _target(tmp_path)
    anchor_file = target / "workstreams/WS-alpha-7/spec/30-decomposition.md"
    before = blob_sha1(anchor_file.read_text(encoding="utf-8"))
    tb._prospective_anchor(
        str(target), "workstreams/WS-alpha-7/spec", "ai-prosto",
        "2026-09-09T05:00:00Z", None,
    )
    after = blob_sha1(anchor_file.read_text(encoding="utf-8"))
    assert before == after
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

`stamp_bundle_approved` writes files to disk. The prospective variant must
go through the same transformations without writing. Implementation — via a temporary
copy of the bundle directory (`tempfile.TemporaryDirectory`), where stamp is executed
physically but outside the working tree:

```python
def _prospective_anchor(
    target_dir: str,
    bundle_dir: str,
    approved_by: str,
    approved_at: str,
    legacy_bundle: int | None = None,
) -> str:
    """blob of terminal node AFTER stamp, without writing to working tree.

    Spec §I2: compare the bytes that will go into the PR and after merge
    land in base, but stamp is an effect. So the bundle is copied to a temporary
    directory, stamped THERE, and hash taken from there; working tree not
    touched at all (verified by test `..._writes_nothing`).
    """
    dag = _dag_for(legacy_bundle)
    with tempfile.TemporaryDirectory(prefix="prospective-stamp-") as tmp:
        shadow = Path(tmp) / "target"
        (shadow / bundle_dir).mkdir(parents=True)
        for fname, _ in dag:
            src = Path(target_dir) / bundle_dir / fname
            (shadow / bundle_dir / fname).write_text(
                src.read_text(encoding="utf-8"), encoding="utf-8"
            )
        stamp_bundle_approved(
            str(shadow), bundle_dir, approved_by, approved_at,
            legacy_bundle=legacy_bundle,
        )
        anchor_file = shadow / bundle_dir / dag[-1][0]
        return blob_sha1(anchor_file.read_text(encoding="utf-8"))
```

Import of `tempfile` and `shutil` is not needed beyond the file's stdlib set (`tempfile`
add to module start next to existing imports).

- [ ] **Step 4: Run — PASS; full suite.**

- [ ] **Step 5: Commit**

```bash
git add governance/task_bridge.py tests/test_governance_task_bridge.py
git commit -m "feat(bridge): prospective post-stamp anchor without writing to working tree"
```

---

### Task 5: Previous delivery DAG reconciliation

**Files:**
- Modify: `governance/task_bridge.py`
- Test: `tests/test_governance_task_bridge.py`

**Interfaces:**
- Produces: `_previous_dag(state, prev_op, target_dir, bundle_dir) ->
  tuple[tuple[tuple[str, tuple[str, ...]], ...] | None, str]` →
  `(dag, dag_source)`, where `dag_source ∈ {"previous_delivery",
  "derived_from_spec", "unavailable"}`.

- [ ] **Step 1: Red tests**

```python
def test_previous_dag_from_revision_record(tmp_path, monkeypatch) -> None:
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    prev = {"dag": [list(x) for x in tb._BUNDLE_DAG]}
    dag, source = tb._previous_dag(
        state, prev, state.target_dir, state.bundle_dir
    )
    assert source == "previous_delivery"
    assert dag == tb._BUNDLE_DAG


def test_previous_dag_derived_from_bundle_composition(
    tmp_path, monkeypatch
) -> None:
    """Legacy-v1 without dag record: directory composition matches exactly one
    _dag_for variant."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    dag, source = tb._previous_dag(
        state, {"pr": 5}, state.target_dir, state.bundle_dir
    )
    assert source == "derived_from_spec"
    assert dag == tb._BUNDLE_DAG


def test_previous_dag_unavailable_when_composition_matches_nothing(
    tmp_path, monkeypatch
) -> None:
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    (Path(state.target_dir) / state.bundle_dir / "99-alien.md").write_text("x")
    dag, source = tb._previous_dag(
        state, {"pr": 5}, state.target_dir, state.bundle_dir
    )
    assert (dag, source) == (None, "unavailable")
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

```python
def _previous_dag(
    state: RunState,
    prev_op: dict,
    target_dir: str,
    bundle_dir: str,
) -> tuple[tuple[tuple[str, tuple[str, ...]], ...] | None, str]:
    """DAG of previous delivery + where it came from (spec §I8).

    The `dag` record in a revision captures the CHOICE, not evidence; for
    legacy-v1 the composition is derived from the bundle directory and must match
    EXACTLY one of `_dag_for(None|3|4|5)` — `--legacy-bundle=5` is
    a separate variant, not a prefix of the full DAG.
    """
    recorded = prev_op.get("dag")
    if recorded:
        return tuple((f, tuple(u)) for f, u in recorded), "previous_delivery"
    present = {
        p.name for p in (Path(target_dir) / bundle_dir).iterdir()
        if p.is_file() and p.suffix == ".md"
    }
    matches = [
        _dag_for(v) for v in (None, 3, 4, 5)
        if {f for f, _ in _dag_for(v)} == present
    ]
    if len(matches) == 1:
        return matches[0], "derived_from_spec"
    return None, "unavailable"
```

- [ ] **Step 4: Run — PASS; full suite.**

- [ ] **Step 5: Commit**

```bash
git add governance/task_bridge.py tests/test_governance_task_bridge.py
git commit -m "feat(bridge): derive and reconcile active DAG of previous delivery"
```

---

### Task 6: Revision reconciliation and commit restoration

**Files:**
- Modify: `governance/task_bridge.py`
- Test: `tests/test_governance_task_bridge.py`

**Interfaces:**
- Consumes: Task 1 (`rev_parse`, `blob_in_commit`, `commit_parent`), Task 2.
- Produces:
  - `_reconcile_revision(state, ops, n, op, base_sha) -> str` — decision:
    `"return_pr"`, `"continue"`, `"complete"`, `"abandon_and_next"`,
    or `RuntimeError` (fail-closed);
  - `_recover_commit(state, ops, op) -> str | None` — SHA of accepted/
    created commit per table §I3.1 (None — no commit yet).

- [ ] **Step 1: Red tests** (spec §I3 table — one test per row)

```python
def test_reconcile_completed_open_pr_returns_it(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {"status": "completed", "pr": 42, "base_sha": "s"}
    ops = _ReconOps(existing_pr=42)
    assert tb._reconcile_revision(state, ops, 2, op, "s") == "return_pr"


def test_reconcile_started_open_pr_same_base_continues(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {"status": "started", "base_sha": "s", "head_sha": "h",
          "tasks_blob": "b", "branch": "spec/WS-alpha-7-tasks-v2"}

    class _Ops(_ReconOps):
        def __init__(self):
            super().__init__(existing_pr=7)

        def pr_facts(self, repo_slug, pr):
            return {"state": "OPEN", "headRefOid": "h"}

    assert tb._reconcile_revision(state, _Ops(), 2, op, "s") == "continue"


def test_reconcile_started_open_pr_shifted_base_fails_closed(
    tmp_path, monkeypatch
):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {"status": "started", "base_sha": "old", "head_sha": "h",
          "branch": "b"}

    class _Ops(_ReconOps):
        def __init__(self):
            super().__init__(existing_pr=7)

        def pr_facts(self, repo_slug, pr):
            return {"state": "OPEN", "headRefOid": "h"}

    with pytest.raises(RuntimeError, match="--abandon-revision"):
        tb._reconcile_revision(state, _Ops(), 2, op, "new")


def test_reconcile_closed_unmerged_fails_closed(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {"status": "started", "base_sha": "s", "branch": "b"}

    class _Ops(_ReconOps):
        def __init__(self):
            super().__init__(existing_pr=7)

        def pr_facts(self, repo_slug, pr):
            return {"state": "CLOSED"}

    with pytest.raises(RuntimeError, match="rejected"):
        tb._reconcile_revision(state, _Ops(), 2, op, "s")


def test_reconcile_identity_mismatch_fails_closed(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {"status": "started", "base_sha": "s", "head_sha": "mine",
          "branch": "b"}

    class _Ops(_ReconOps):
        def __init__(self):
            super().__init__(existing_pr=7)

        def pr_facts(self, repo_slug, pr):
            return {"state": "OPEN", "headRefOid": "someone-else"}

    with pytest.raises(RuntimeError, match="identity"):
        tb._reconcile_revision(state, _Ops(), 2, op, "s")


def test_reconcile_started_no_pr_shifted_base_abandons(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {"status": "started", "base_sha": "old", "branch": "b"}
    ops = _ReconOps(existing_pr=None)
    assert tb._reconcile_revision(state, ops, 2, op, "new") == "abandon_and_next"


def test_recover_commit_accepts_matching_local_commit(tmp_path, monkeypatch):
    """head_sha: null, but matching commit exists — accepted, not recreated."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {"head_sha": None, "base_sha": "base1", "tasks_blob": "blob1",
          "branch": "spec/WS-alpha-7-tasks-v2"}

    class _Ops(_ReconOps):
        def rev_parse(self, target_dir, ref):
            return "commit1" if "tasks-v2" in ref else None

        def commit_parent(self, target_dir, sha):
            return "base1"

        def blob_in_commit(self, target_dir, sha, rel_path):
            return "blob1"

    assert tb._recover_commit(state, _Ops(), op) == "commit1"


def test_recover_commit_refuses_foreign_commit(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {"head_sha": None, "base_sha": "base1", "tasks_blob": "blob1",
          "branch": "spec/WS-alpha-7-tasks-v2"}

    class _Ops(_ReconOps):
        def rev_parse(self, target_dir, ref):
            return "commitX" if "tasks-v2" in ref else None

        def commit_parent(self, target_dir, sha):
            return "OTHER-BASE"

        def blob_in_commit(self, target_dir, sha, rel_path):
            return "blob1"

    with pytest.raises(RuntimeError, match="foreign commit"):
        tb._recover_commit(state, _Ops(), op)
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

```python
def _reconcile_revision(
    state: RunState, ops: Ops, n: int, op: dict, base_sha: str
) -> str:
    """Decision per spec §I3 table. Return — transition name, not action.

    Branch name does NOT prove ownership: someone else's work may be
    under it, so for each live PR `headRefOid` is checked against
    the recorded `head_sha` from intent.
    """
    branch = op.get("branch")
    pr = ops.find_pr(state.repo_slug, branch, any_state=True) if branch else None
    pr_state = ops.pr_facts(state.repo_slug, pr).get("state") if pr else None
    if pr is not None and pr_state not in ("OPEN", "MERGED"):
        raise RuntimeError(
            f"PR #{pr} for branch {branch} closed without merge — branch rejected "
            "by human; reissue fail-closed"
        )
    if pr is not None and op.get("head_sha"):
        actual_head = ops.pr_facts(state.repo_slug, pr).get("headRefOid")
        if actual_head and actual_head != op["head_sha"]:
            raise RuntimeError(
                f"identity mismatch: PR #{pr} is at "
                f"{actual_head[:7]}, revision {n} intent — "
                f"{op['head_sha'][:7]}; someone else's work is under the same branch name"
            )
    if op.get("status") == "completed":
        return "return_pr"
    same_base = op.get("base_sha") == base_sha
    if pr is not None and pr_state == "MERGED":
        return "complete"
    if pr is not None and pr_state == "OPEN":
        if same_base:
            return "continue"
        raise RuntimeError(
            f"revision {n} started from a different base, and its PR #{pr} is open: "
            f"cannot continue (PR branched from {op.get('base_sha', '?')[:7]}), "
            "and cannot open a second open PR. Close it explicitly: "
            f"--abandon-revision {n}"
        )
    return "continue" if same_base else "abandon_and_next"


def _recover_commit(state: RunState, ops: Ops, op: dict) -> str | None:
    """Table §I3.1: commit and head_sha record are not atomic.

    Return: SHA of commit to push (already created or
    accepted), or None — no commit yet, delivery creates it itself.
    """
    branch, head = op.get("branch"), op.get("head_sha")
    local = ops.rev_parse(state.target_dir, branch) if branch else None
    if head:
        if local and local != head:
            raise RuntimeError(
                f"remote/local head of branch {branch} = {local[:7]}, "
                f"intent — {head[:7]}: branch was moved externally"
            )
        return head
    if local is None:
        return None
    rel = f"spec/{state.ws_id}-tasks.md"
    parent = ops.commit_parent(state.target_dir, local)
    blob = ops.blob_in_commit(state.target_dir, local, rel)
    if parent == op.get("base_sha") and blob == op.get("tasks_blob"):
        return local
    raise RuntimeError(
        f"foreign commit in branch {branch}: parent {parent!r} / blob "
        f"{blob!r} do not match revision intent"
    )
```

- [ ] **Step 4: Run — PASS; full suite.**

- [ ] **Step 5: Commit**

```bash
git add governance/task_bridge.py tests/test_governance_task_bridge.py
git commit -m "feat(bridge): revision reconciliation and commit restoration per spec tables"
```

---

### Task 7: `deliver_superseded` — reissue assembly

**Files:**
- Modify: `governance/task_bridge.py`
- Test: `tests/test_governance_task_bridge.py`

**Interfaces:**
- Consumes: Task 2–6.
- Produces: `deliver_superseded(state, ops, legacy_bundle=None,
  approval_pr=None) -> int | None` — PR number, or `None` on traceless
  no-op (§I5).

- [ ] **Step 1: Red tests**

```python
def test_supersede_equal_anchor_is_traceless_noop(tmp_path, monkeypatch):
    """Equal anchor: RC-success, run.json byte-for-byte unchanged."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    anchor = tb._prospective_anchor(
        state.target_dir, state.bundle_dir, "ai-prosto",
        "2026-09-09T05:00:00Z", None,
    )
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5,
                                  "anchor": anchor}
    rs.save(state)
    before = (rs.run_dir("r-recon") / "run.json").read_bytes()
    result = tb.deliver_superseded(state, _ProvOps(prs=[_MERGED_PR]))
    after = (rs.run_dir("r-recon") / "run.json").read_bytes()
    assert result is None
    assert before == after


def test_supersede_changed_anchor_opens_new_branch_and_pr(
    tmp_path, monkeypatch
):
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5,
                                  "anchor": "OLD-DIFFERENT"}
    rs.save(state)
    ops = _SupersedeOps(prs=[_MERGED_PR])
    pr = tb.deliver_superseded(state, ops)
    assert pr == 77
    assert ("ensure_branch", "spec/WS-alpha-7-tasks-v2") in ops.calls
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["status"] == "completed"
    assert saved["supersedes"] == 1
    assert saved["approval_pr"] == 403
    assert rs.load("r-recon").ops["tasks-deliver"]["pr"] == 5   # v1 intact


def test_supersede_version_is_monotonic(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    (Path(state.target_dir) / "spec").mkdir(exist_ok=True)
    (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").write_text(
        "---\nspec_stage: tasks\nversion: 4\n---\n", encoding="utf-8"
    )
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5,
                                  "anchor": "OLD"}
    ops = _SupersedeOps(prs=[_MERGED_PR])
    tb.deliver_superseded(state, ops)
    text = (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").read_text()
    assert "version: 5" in text


def test_supersede_dag_mismatch_fails_closed(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {
        "status": "completed", "pr": 5, "anchor": "OLD",
        "dag": [["00-charter.md", []], ["10-requirements.md", ["charter"]]],
    }
    rs.save(state)
    with pytest.raises(RuntimeError, match="different delivery"):
        tb.deliver_superseded(state, _SupersedeOps(prs=[_MERGED_PR]))


def test_supersede_legacy_without_anchor_records_unavailable(
    tmp_path, monkeypatch
):
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5}  # without anchor
    rs.save(state)
    tb.deliver_superseded(state, _SupersedeOps(prs=[_MERGED_PR]))
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["comparison"] == "unavailable"
```

`_SupersedeOps` — stub based on `_ProvOps`, adding `rev_parse`/
`commit_parent`/`blob_in_commit` (all `None`) and `find_pr` → `None`.

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

```python
def deliver_superseded(
    state: RunState,
    ops: Ops,
    legacy_bundle: int | None = None,
    approval_pr: int | None = None,
) -> int | None:
    """Authorized reissue of tasks-spec (spec 2026-09-09).

    Order: base sync → provenance → prospective anchor →
    reconciliation (§I5, §I8) → intent → delivery into NEW branch. Returns
    None — traceless no-op: upstream not changed.
    """
    if state.status != "completed":
        raise RuntimeError(
            f"run {state.run_id!r} has status {state.status!r}, need "
            "'completed'"
        )
    if ops.is_dirty(state.target_dir):
        raise RuntimeError(
            f"target_dir {state.target_dir!r} is dirty — reissue not started"
        )
    base_ref = state.base_ref or "master"
    ops.checkout_and_pull(state.target_dir, base_ref)
    base_sha = ops.rev_parse(state.target_dir, "HEAD")

    prev = _last_delivery(state)
    if prev is None:
        raise RuntimeError(
            "no deliveries yet — nothing to reissue; normal delivery "
            "runs without --supersede"
        )
    prev_n, prev_op = prev

    # Unfinished revision is reconciled BEFORE any new effects.
    for n, op in reversed(_revisions(state)):
        if op.get("status") == "started":
            decision = _reconcile_revision(state, ops, n, op, base_sha)
            if decision == "abandon_and_next":
                _abandon_revision(
                    state, n,
                    f"base shifted ({op.get('base_sha', '?')[:7]} → "
                    f"{base_sha[:7]}), no open PR",
                )
            break

    dag, dag_source = _previous_dag(
        state, prev_op, state.target_dir, state.bundle_dir
    )
    active = _dag_for(legacy_bundle)
    if dag is not None and dag != active:
        raise RuntimeError(
            "active DAG composition differs from previous delivery — "
            "this is not a reissue, but a different delivery"
        )
    anchor_rel = f"{state.bundle_dir}/{active[-1][0]}"
    approval, approved_by, approved_at = _resolve_correction_pr(
        state, ops, anchor_rel, base_ref, approval_pr
    )
    prospective = _prospective_anchor(
        state.target_dir, state.bundle_dir, approved_by, approved_at,
        legacy_bundle,
    )
    recorded_anchor = prev_op.get("anchor")
    if recorded_anchor is not None and recorded_anchor == prospective:
        print(
            "upstream not changed — reissue not needed "
            f"(anchor {prospective[:7]})"
        )
        return None

    n = _next_revision(state)
    generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
    version = _previous_tasks_version(state) + 1
    branch = f"spec/{state.ws_id}-tasks-v{n}"
    intent = {
        "branch": branch,
        "base_sha": base_sha,
        "prospective_anchor": prospective,
        "approval_pr": approval,
        "tasks_version": version,
        "dag": [[f, list(u)] for f, u in active],
        "dag_source": dag_source,
        "supersedes": prev_n,
        "expected_generated_at": generated_at,
        "tasks_blob": None,      # filled after render, before commit
    }
    if recorded_anchor is None:
        # Spec §6: comparison was not possible — record this IN THE LEDGER.
        intent["comparison"] = "unavailable"
        print(
            "previous delivery did not record anchor — comparison not "
            "performed (comparison: unavailable)"
        )
    _start_revision(state, n, intent)
    pr = deliver(
        target_dir=state.target_dir,
        repo_slug=state.repo_slug,
        ws_id=state.ws_id,
        subject=state.subject,
        bundle_dir=state.bundle_dir,
        base_ref=base_ref,
        ops=ops,
        approved_by=approved_by,
        approved_at=approved_at,
        generated_at=generated_at,
        legacy_bundle=legacy_bundle,
        profile=state.profile,
        branch=branch,
        version=version,
    )
    _complete_revision(
        state, n, pr=pr, anchor=prospective,
        head_sha=ops.rev_parse(state.target_dir, branch),
    )
    return pr
```

`deliver()` receives two new optional parameters — `branch` (defaults to
today's `f"spec/{ws_id}-tasks"`) and `version` (defaults to `1`).
Forwarding them to the renderer is part of this step; the renderer signature
`render_tasks_dt`/`render_tasks` does not change, version is substituted where
today the string `"version: 1"` is hardcoded.

`_previous_tasks_version(state)` — reads `version:` from
`spec/<ws-id>-tasks.md` in fresh base; file absent or frontmatter not
parseable — `RuntimeError` (fail-closed, §I6 + minor review #161).

- [ ] **Step 4: Run — PASS; full suite.**

- [ ] **Step 5: Commit**

```bash
git add governance/task_bridge.py tests/test_governance_task_bridge.py
git commit -m "feat(bridge): deliver_superseded — reissue into new branch with revision in ledger"
```

---

### Task 8: CLI, README and end-to-end scenario

**Files:**
- Modify: `governance/task_bridge.py` (main), `README.md`
- Test: `tests/test_governance_task_bridge.py`

**Interfaces:**
- Consumes: Task 7.
- Produces: flags `--supersede`, `--approval-pr <n>`, `--abandon-revision <n>`.

- [ ] **Step 1: Red tests**

```python
def test_cli_supersede_calls_deliver_superseded(tmp_path, monkeypatch, capsys):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch)
    called = {}
    monkeypatch.setattr(
        tb, "deliver_superseded",
        lambda s, o, legacy_bundle=None, approval_pr=None: called.setdefault(
            "args", (s.run_id, approval_pr)
        ) or 77,
    )
    monkeypatch.setattr(tb, "RealOps", lambda: object())
    assert tb.main(["--run-id", "r-recon", "--supersede"]) == 0
    assert called["args"] == ("r-recon", None)


def test_cli_supersede_noop_is_success(tmp_path, monkeypatch, capsys):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    _recon_state(tmp_path, monkeypatch)
    monkeypatch.setattr(
        tb, "deliver_superseded",
        lambda s, o, legacy_bundle=None, approval_pr=None: None,
    )
    monkeypatch.setattr(tb, "RealOps", lambda: object())
    assert tb.main(["--run-id", "r-recon", "--supersede"]) == 0


def test_cli_abandon_revision_marks_and_returns_zero(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch)
    tb._start_revision(state, 2, {"branch": "b", "base_sha": "s"})
    assert tb.main([
        "--run-id", "r-recon", "--abandon-revision", "2",
        "--reason", "PR closed manually",
    ]) == 0
    assert rs.load("r-recon").ops["tasks-deliver-v2"]["status"] == "abandoned"


def test_cli_abandon_revision_requires_reason(tmp_path, monkeypatch, capsys):
    from governance import task_bridge as tb

    with pytest.raises(SystemExit):
        tb.main(["--run-id", "r", "--abandon-revision", "2"])
```

- [ ] **Step 2: Run — FAIL.**

- [ ] **Step 3: Implementation**

In `main`: three new arguments and branches BEFORE existing paths.

```python
    parser.add_argument(
        "--supersede", action="store_true",
        help="reissue tasks-spec after upstream correction: new "
             "branch spec/<ws-id>-tasks-v<N>, new PR, separate revision in "
             "ledger; equal anchor — successful no-op without changes",
    )
    parser.add_argument(
        "--approval-pr", type=int, default=None,
        help="explicit correction-PR for stamp signature, when automation gives "
             "zero or multiple candidates; verified the same way",
    )
    parser.add_argument(
        "--abandon-revision", type=int, default=None,
        help="move an unfinished reissue revision to terminal "
             "abandoned (requires --reason)",
    )
    parser.add_argument("--reason", default=None, help="reason for --abandon-revision")
```

```python
    if args.abandon_revision is not None:
        if not args.reason:
            parser.error("--abandon-revision requires --reason")
        _abandon_revision(state, args.abandon_revision, args.reason)
        print(f"revision {args.abandon_revision} marked abandoned")
        return 0
    if args.supersede:
        try:
            pr = deliver_superseded(
                state, ops, legacy_bundle=args.legacy_bundle,
                approval_pr=args.approval_pr,
            )
        except RuntimeError as exc:
            print(f"task_bridge: {exc}")
            return 1
        if pr is None:
            return 0
        print(f"reissued tasks-spec delivered: PR #{pr}")
        return 0
```

README: a row in the tools table about the three flags, one sentence
each.

- [ ] **Step 4: Run — PASS; full suite.**

- [ ] **Step 5: Commit**

```bash
git add governance/task_bridge.py tests/test_governance_task_bridge.py README.md
git commit -m "feat(bridge): reissue CLI — --supersede, --approval-pr, --abandon-revision"
```

---

## Self-Review (performed during authoring)

1. **Spec coverage:** I1 — Task 7 (branch name `-v<N>`) + Task 2 (numbering from
   ledger); I2 — Task 4; I3 — Task 6 (both tables); I4 — Task 2 (intent,
   v1 immutability, `supersedes`); I5 — Task 7 (traceless no-op with
   byte-for-byte check); I6 — Task 7 (`_previous_tasks_version` + forwarding
   `version`); I7 — Task 3; I8 — Task 5; I9 — Task 7/8 (no merges anywhere);
   §6 compatibility — Task 7 (`comparison: "unavailable"`); §4 behavior
   table — tests in Task 6–8.
2. **Placeholders:** no formulas or rejection texts as "TBD"; each step
   carries code or an exact command.
3. **Type consistency:** `_last_delivery → tuple[int, dict] | None`
   (Task 2 → 7), `_previous_dag → (dag|None, str)` (Task 5 → 7),
   `_reconcile_revision → str` (Task 6 → 7), `deliver_superseded →
   int | None` (Task 7 → 8), `_prospective_anchor → str` (Task 4 → 7),
   `_resolve_correction_pr → (int, str, str)` (Task 3 → 7).
