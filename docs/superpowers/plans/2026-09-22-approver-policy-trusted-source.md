# §I12 Signing Policy from `approval-policy` Repository — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Allowlist of accounts whose merge creates a node signature is read from repository `andrei-shtanakov/approval-policy` by pinned commit SHA; environment and CLI cannot override it; a version change while a live request exists terminates it with a reason.

**Architecture:** Source coordinates are an SSOT file under authority-root; two GraphQL facts in `Ops` (version by path, content by SHA); `approval_facts.policy_snapshot` assembles a snapshot with five machine refusals; phase 1 of `approve_node` pins the snapshot in the request (`policy`), phase 2 re-reads by pin and verifies; `human-merge.sh` verifies the login and pin against the same source via shared `ssot_env.sh`.

**Tech Stack:** Python 3.12, `uv run --frozen pytest`, `gh api graphql`, POSIX sh. Bench `tests/test_governance_approve_node.py` (real git + fake forge), `gh` stub in `tests/test_human_merge.py`.

**Spec:** `docs/superpowers/specs/2026-09-22-approver-policy-trusted-source-design.md` (spec converged; §9 — owner confirmation of clarification D3).

## Global Constraints

- Policy repository: `andrei-shtanakov/approval-policy`, branch `main`, file `policy/approvers.env`, key `AUTHORIZED_APPROVER_ACCOUNTS` (S1, S4).
- Version = SHA of the last commit on `main` that touched `policy/approvers.env` (S5).
- Variable `AUTHORIZED_APPROVER_ACCOUNTS` in the environment — named refusal at any phase, request is preserved (S7).
- Policy reading — via operator's default `gh` profile, not `~/.config/review` (S9).
- Policy fingerprint: `POLICY_SCHEME = "v1"`, `v1:` + sha1 of sorted comma-separated list — do not change (§3.2).
- `Authorization.source` = `github:<repo>@<sha>:<path>` (§4.4).
- Request without `policy` field at phase 2 — `invalidated` (§4.6).
- Commits: messages in Russian, trailers `Epic: eco.dark-factory` and `Co-Authored-By` in the final block.
- PR pair merged by **human** (`human-merge.sh` and `contracts/authority-root/` in diff).
- Tests: `uv run --frozen pytest <file> -q`; full run ~10 minutes.

---

### Task 1: Bootstrap of the Policy Repository (external effect — only with owner confirmation)

**Files:**
- External repository `andrei-shtanakov/approval-policy` (created with `gh`)

**Interfaces:**
- Produces: repository with `policy/approvers.env` and `README.md` on `main`; ruleset per S3; zero co-authors.

- [ ] **Step 1: Obtain explicit owner confirmation.** Creating a repository is an external effect; without an owner's word ("create it") this task is not executed; other plan tasks do not depend on it (tests use fakes).

- [ ] **Step 2: Create repository and files**

```bash
mkdir -p /tmp/approval-policy/policy && cd /tmp/approval-policy
cat > policy/approvers.env <<'EOF'
# Allowlist of accounts whose merge of a candidate-PR creates a bundle node signature (§I12).
# Changed only by the repository owner; devtools reads the file by commit SHA
# of the last commit that touched this path.
AUTHORIZED_APPROVER_ACCOUNTS=andrei-shtanakov
EOF
cat > README.md <<'EOF'
# approval-policy

Signing policy for governance-bundle nodes (§I12 devtools). The sole
source of `AUTHORIZED_APPROVER_ACCOUNTS`.

- Changed by: owner, PR to `main`. No collaborators by design.
- Read by: devtools (`governance/approval_facts.policy_snapshot`,
  `human-merge.sh`) by SHA of the last commit that touched
  `policy/approvers.env`.
- Fleet rule: `prograph-vault/authored/rules/approver-policy.md`.
EOF
git init -q -b main && git add -A && git commit -qm "policy: AUTHORIZED_APPROVER_ACCOUNTS=andrei-shtanakov"
gh repo create andrei-shtanakov/approval-policy --public --source . --push
```

- [ ] **Step 3: `main` Ruleset (S3)**

```bash
gh api -X POST repos/andrei-shtanakov/approval-policy/rulesets --input - <<'EOF'
{"name":"main","target":"branch","enforcement":"active",
 "conditions":{"ref_name":{"include":["refs/heads/main"],"exclude":[]}},
 "rules":[{"type":"deletion"},{"type":"non_fast_forward"},
          {"type":"required_linear_history"},
          {"type":"pull_request","parameters":{"required_approving_review_count":0,
           "dismiss_stale_reviews_on_push":false,"require_code_owner_review":false,
           "require_last_push_approval":false,"required_review_thread_resolution":false}}],
 "bypass_actors":[]}
EOF
```

- [ ] **Step 4: Verify access and reading**

```bash
gh api repos/andrei-shtanakov/approval-policy/collaborators --jq '.[].login'   # only andrei-shtanakov
gh api graphql -f query='query($o:String!,$n:String!,$q:String!,$p:String!){repository(owner:$o,name:$n){ref(qualifiedName:$q){target{... on Commit{history(first:1,path:$p){nodes{oid}}}}}}}' -F o=andrei-shtanakov -F n=approval-policy -F q=refs/heads/main -F p=policy/approvers.env --jq '.data.repository.ref.target.history.nodes[0].oid'
```
Expected: owner login; 40-character SHA.

---

### Task 2: SSOT of Source Coordinates Under authority-root

**Files:**
- Create: `contracts/approval-policy-source/v1/source.env`
- Modify: `contracts/authority-root/v1/paths.env` (one line `AUTHORITY_ROOT_PREFIXES=`)
- Create: `ssot_env.sh` (shared shell reader; `merge-pr.sh` migrated to it)
- Modify: `merge-pr.sh` (function `ssot_key` replaced with `. "$script_dir/ssot_env.sh"`)
- Test: `tests/test_governance_authority_root.py`, `tests/test_merge_pr.py` (existing `ssot_key` tests must stay green)

**Interfaces:**
- Produces: `contracts/approval-policy-source/v1/source.env` with keys `APPROVAL_POLICY_REPO`, `APPROVAL_POLICY_REF`, `APPROVAL_POLICY_PATH`; shell function `ssot_key <file> <key> <what>` from `ssot_env.sh` (requires `die` to be defined).

- [ ] **Step 1: Failing test — prefix under authority-root**

```python
# tests/test_governance_authority_root.py
def test_approval_policy_source_is_authority_root() -> None:
    """Coordinates of the signing policy source the agent may not redirect
    via its own PR under an agent merge (spec approval-policy S8)."""
    assert "contracts/approval-policy-source/" in authority_root.prefixes()
    assert authority_root.touched(
        ["contracts/approval-policy-source/v1/source.env"]
    ) == ["contracts/approval-policy-source/v1/source.env"]
```

- [ ] **Step 2: Run** `uv run --frozen pytest tests/test_governance_authority_root.py -q -k approval_policy_source` — FAIL (prefix missing).

- [ ] **Step 3: Create SSOT and add prefix**

`contracts/approval-policy-source/v1/source.env`:
```
# Coordinates of the signing policy source §I12 (spec 2026-09-22-approver-policy-trusted-source, S8).
# File is authority-root: PR changing it is merged by a human.
APPROVAL_POLICY_REPO=andrei-shtanakov/approval-policy
APPROVAL_POLICY_REF=main
APPROVAL_POLICY_PATH=policy/approvers.env
```

`contracts/authority-root/v1/paths.env` — append ` contracts/approval-policy-source/` to the end of `AUTHORITY_ROOT_PREFIXES` value.

- [ ] **Step 4: Extract `ssot_key` into `ssot_env.sh`**

Create `ssot_env.sh` with the body of function `ssot_key` from `merge-pr.sh` (lines from the comment "Call ONLY as …" through `printf '%s\n' "$_value"`) without changing the body; at the top of the file:
```sh
# ssot_env.sh — shell half of SSOT KEY=VALUE parsing (see governance/ssot_env.py).
# Sourced with `. "$script_dir/ssot_env.sh"` AFTER defining `die`.
# There must be no third copy of the format: python and this file are both halves.
```
In `merge-pr.sh` at the function definition location: `. "$script_dir/ssot_env.sh"`. `script_dir` in `merge-pr.sh` is defined below the function — move the line `script_dir=$(cd "$(dirname "$0")" && pwd)` above the include. Docstrings naming "`ssot_key` in `merge-pr.sh`" and "two halves" (`governance/ssot_env.py:3`, `tests/test_ssot_env_format.py:3`), — update to `ssot_env.sh`; `tests/test_ssot_env_format.py` runs the real `merge-pr.sh --print-globs` and must stay green.

- [ ] **Step 5: Run** `uv run --frozen pytest tests/test_governance_authority_root.py tests/test_merge_pr.py -q` — PASS (including existing `test_every_harness_input_is_authority_root_but_the_kit`: difference `harness − authority` does not change).

- [ ] **Step 6: Commit** `git add contracts/ ssot_env.sh merge-pr.sh tests/test_governance_authority_root.py && git commit -m "feat(governance): policy source coordinates — SSOT under authority-root; ssot_key into shared ssot_env.sh"`

---

### Task 3: Two GraphQL Forge Facts in `Ops`

**Files:**
- Modify: `governance/ops.py` (`Ops` protocol next to `remote_branch_head_fact`, line 173; `RealOps` next to implementation, line 1259; query constants next to `_REMOTE_BRANCH_HEAD_QUERY`, line 34)
- Test: `tests/test_governance_ops_policy_facts.py` (new; `subprocess.run` is stubbed)

**Interfaces:**
- Produces: `Ops.policy_version_fact(repo_slug: str, branch: str, path: str) -> Fact[str]` — `FOUND(sha)` / `ABSENT` (no branch or history by path is empty) / `UNAVAILABLE`; `Ops.repo_file_fact(repo_slug: str, sha: str, path: str) -> Fact[str]` — `FOUND(text)` / `ABSENT` (no commit or path) / `UNAVAILABLE` (failure, binary, truncated).

- [ ] **Step 1: Failing tests**

```python
# tests/test_governance_ops_policy_facts.py
"""GraphQL facts of signing policy: absence is distinguishable from unavailability."""
from __future__ import annotations

import json
import subprocess

from governance.facts import Outcome
from governance.ops import RealOps

REPO, BRANCH, PATH, SHA = "o/policy", "main", "policy/approvers.env", "a" * 40


def _gh(monkeypatch, payload: dict | None, rc: int = 0) -> list[list[str]]:
    calls: list[list[str]] = []

    def fake_run(argv, **kwargs):
        calls.append(list(argv))
        out = json.dumps(payload) if payload is not None else ""
        return subprocess.CompletedProcess(argv, rc, stdout=out, stderr="boom" if rc else "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    return calls


def test_version_found_is_last_commit_touching_the_path(monkeypatch) -> None:
    calls = _gh(monkeypatch, {"data": {"repository": {"ref": {"target": {"history": {"nodes": [{"oid": SHA}]}}}}}})
    fact = RealOps().policy_version_fact(REPO, BRANCH, PATH)
    assert fact.outcome is Outcome.FOUND and fact.value == SHA
    assert "-F" in calls[0] and f"p={PATH}" in calls[0], "history is requested BY PATH"


def test_version_absent_when_branch_missing_or_history_empty(monkeypatch) -> None:
    _gh(monkeypatch, {"data": {"repository": {"ref": None}}})
    assert RealOps().policy_version_fact(REPO, BRANCH, PATH).outcome is Outcome.ABSENT
    _gh(monkeypatch, {"data": {"repository": {"ref": {"target": {"history": {"nodes": []}}}}}})
    assert RealOps().policy_version_fact(REPO, BRANCH, PATH).outcome is Outcome.ABSENT


def test_version_unavailable_on_rc_or_odd_shape(monkeypatch) -> None:
    _gh(monkeypatch, None, rc=1)
    assert RealOps().policy_version_fact(REPO, BRANCH, PATH).outcome is Outcome.UNAVAILABLE
    _gh(monkeypatch, {"data": {"repository": None}})
    assert RealOps().policy_version_fact(REPO, BRANCH, PATH).outcome is Outcome.UNAVAILABLE


def test_file_found_absent_unavailable(monkeypatch) -> None:
    _gh(monkeypatch, {"data": {"repository": {"object": {"file": {"object": {"text": "K=v\n", "isBinary": False, "isTruncated": False}}}}}})
    fact = RealOps().repo_file_fact(REPO, SHA, PATH)
    assert fact.outcome is Outcome.FOUND and fact.value == "K=v\n"
    _gh(monkeypatch, {"data": {"repository": {"object": None}}})
    assert RealOps().repo_file_fact(REPO, SHA, PATH).outcome is Outcome.ABSENT
    _gh(monkeypatch, {"data": {"repository": {"object": {"file": None}}}})
    assert RealOps().repo_file_fact(REPO, SHA, PATH).outcome is Outcome.ABSENT
    _gh(monkeypatch, {"data": {"repository": {"object": {"file": {"object": {"text": None, "isBinary": True, "isTruncated": False}}}}}})
    assert RealOps().repo_file_fact(REPO, SHA, PATH).outcome is Outcome.UNAVAILABLE
```

- [ ] **Step 2: Run** `uv run --frozen pytest tests/test_governance_ops_policy_facts.py -q` — FAIL (`AttributeError`).

- [ ] **Step 3: Implementation**

Constants (next to `_REMOTE_BRANCH_HEAD_QUERY`):
```python
_POLICY_VERSION_QUERY = (
    "query($o:String!,$n:String!,$q:String!,$p:String!){"
    "repository(owner:$o,name:$n){ref(qualifiedName:$q){target{"
    "... on Commit{history(first:1,path:$p){nodes{oid}}}}}}}"
)
_REPO_FILE_QUERY = (
    "query($o:String!,$n:String!,$s:GitObjectID!,$p:String!){"
    "repository(owner:$o,name:$n){object(oid:$s){"
    "... on Commit{file(path:$p){object{"
    "... on Blob{text isBinary isTruncated}}}}}}}"
)
```

`Ops` protocol (after `remote_branch_head_fact`):
```python
    def policy_version_fact(
        self, repo_slug: str, branch: str, path: str
    ) -> Fact[str]: ...

    def repo_file_fact(self, repo_slug: str, sha: str, path: str) -> Fact[str]: ...
```

`RealOps` (after `remote_branch_head_fact`):
```python
    def _graphql(self, query: str, **variables: str) -> dict | None:
        """`data.repository` from GraphQL response or None (any failure)."""
        argv = ["gh", "api", "graphql", "-f", f"query={query}"]
        for key, value in variables.items():
            argv += ["-F", f"{key}={value}"]
        done = subprocess.run(argv, capture_output=True, text=True)
        if done.returncode != 0:
            return None
        try:
            repository = json.loads(done.stdout)["data"]["repository"]
        except (json.JSONDecodeError, KeyError, TypeError):
            return None
        return repository if isinstance(repository, dict) else None

    def policy_version_fact(
        self, repo_slug: str, branch: str, path: str
    ) -> Fact[str]:
        """SHA of the last commit on `branch` that touched `path` (spec S5).

        `ref: null` — branch does not exist; empty history — file never
        existed at the path; deletion commit is included in history — absence
        is then caught by `repo_file_fact`. Any other form — UNAVAILABLE.
        """
        owner, name = repo_slug.split("/", 1)
        repository = self._graphql(
            _POLICY_VERSION_QUERY, o=owner, n=name, q=f"refs/heads/{branch}", p=path
        )
        if repository is None or "ref" not in repository:
            return unavailable(f"version {repo_slug}:{path}@{branch}: request failed")
        ref = repository["ref"]
        if ref is None:
            return Fact(Outcome.ABSENT, None, f"branch {branch} not found in {repo_slug}")
        try:
            nodes = ref["target"]["history"]["nodes"]
        except (KeyError, TypeError):
            return unavailable(f"version {repo_slug}:{path}@{branch}: unexpected form")
        if not nodes:
            return Fact(Outcome.ABSENT, None, f"{path} never existed in {repo_slug}@{branch}")
        oid = nodes[0].get("oid") if isinstance(nodes[0], dict) else None
        if not isinstance(oid, str) or not oid:
            return unavailable(f"version {repo_slug}:{path}@{branch}: empty SHA")
        return Fact(Outcome.FOUND, oid, f"{path}: last commit {oid}")

    def repo_file_fact(self, repo_slug: str, sha: str, path: str) -> Fact[str]:
        """Text of `path` at commit `sha`: FOUND / ABSENT / UNAVAILABLE."""
        owner, name = repo_slug.split("/", 1)
        repository = self._graphql(_REPO_FILE_QUERY, o=owner, n=name, s=sha, p=path)
        if repository is None or "object" not in repository:
            return unavailable(f"{repo_slug}@{sha}:{path}: request failed")
        commit = repository["object"]
        if commit is None:
            return Fact(Outcome.ABSENT, None, f"commit {sha} not found in {repo_slug}")
        entry = commit.get("file") if isinstance(commit, dict) else None
        if entry is None:
            return Fact(Outcome.ABSENT, None, f"{path} not found in {repo_slug}@{sha}")
        blob = entry.get("object") if isinstance(entry, dict) else None
        text = blob.get("text") if isinstance(blob, dict) else None
        if not isinstance(text, str) or blob.get("isBinary") or blob.get("isTruncated"):
            return unavailable(f"{repo_slug}@{sha}:{path}: content could not be read")
        return Fact(Outcome.FOUND, text, f"{path}@{sha} read")
```

- [ ] **Step 4: Run** `uv run --frozen pytest tests/test_governance_ops_policy_facts.py -q` — PASS.

- [ ] **Step 5: Commit** `git add governance/ops.py tests/test_governance_ops_policy_facts.py && git commit -m "feat(ops): GraphQL facts for signing policy — version by path and content by SHA"`

---

### Task 4: `approval_facts` — Policy Snapshot Instead of Environment Variable

**Files:**
- Modify: `governance/approval_facts.py` (block `APPROVER_ALLOWLIST_ENV` … `authorized_signature`, lines 195–300)
- Test: `tests/test_governance_approval_facts.py` (tests `test_allowlist_is_empty_by_default`, `test_configured_account_signs_and_review_circuit_never_does`, `test_allowlist_drops_empty_items` are replaced)

**Interfaces:**
- Produces:
  - `POLICY_SOURCE_FILE: Path` (= `contracts/approval-policy-source/v1/source.env`), `policy_source() -> tuple[str, str, str]` (repo, ref, path; `RuntimeError` on broken SSOT);
  - `PolicySnapshot(repo, ref, path, sha, accounts: frozenset[str], fingerprint: str)` (frozen dataclass) with `as_record() -> dict[str, str]` (without `accounts`);
  - `POLICY_REFUSAL_ENV/SOURCE/ABSENT/SUPERSEDED/EMPTY` — string `kind` values;
  - `PolicyRefusal(kind: str, detail: str, pinned: str | None = None, current: str | None = None)`;
  - `policy_snapshot(ops, *, pinned_sha: str | None) -> Fact[PolicySnapshot]` — `FOUND(snapshot)` / `FORBIDDEN` with `value=PolicyRefusal` / `UNAVAILABLE`;
  - `policy_fingerprint(accounts: Iterable[str]) -> str`;
  - `authorized_signature(event, snapshot) -> Fact[Authorization]`;
  - `approver_allowlist` removed.

- [ ] **Step 1: Failing tests** (replace three old tests)

```python
# tests/test_governance_approval_facts.py — replacing three tests about env
from dataclasses import dataclass, field
from governance.facts import Fact, Outcome, unavailable

SHA_A, SHA_B = "a" * 40, "b" * 40


@dataclass
class PolicyOps:
    """Policy forge fake: version by path and texts by SHA."""
    version: Fact = field(default_factory=lambda: Fact(Outcome.FOUND, SHA_A, ""))
    files: dict[str, Fact] = field(default_factory=lambda: {
        SHA_A: Fact(Outcome.FOUND, "AUTHORIZED_APPROVER_ACCOUNTS=andrei-shtanakov\n", ""),
    })
    calls: list[tuple] = field(default_factory=list)

    def policy_version_fact(self, repo, branch, path):
        self.calls.append(("version", repo, branch, path)); return self.version

    def repo_file_fact(self, repo, sha, path):
        self.calls.append(("file", repo, sha, path))
        return self.files.get(sha, Fact(Outcome.ABSENT, None, "not found"))


def test_snapshot_found_pins_sha_and_fingerprint(monkeypatch) -> None:
    monkeypatch.delenv(af.APPROVER_ALLOWLIST_ENV, raising=False)
    fact = af.policy_snapshot(PolicyOps(), pinned_sha=None)
    assert fact.outcome is Outcome.FOUND
    snap = fact.value
    assert snap.sha == SHA_A and snap.accounts == frozenset({"andrei-shtanakov"})
    assert snap.fingerprint == "v1:31bf16586b6cfbb69a29b23d8850bfe57931d99b"
    assert snap.repo == "andrei-shtanakov/approval-policy" and snap.path == "policy/approvers.env"


def test_env_variable_is_a_named_refusal_before_any_forge_call(monkeypatch) -> None:
    monkeypatch.setenv(af.APPROVER_ALLOWLIST_ENV, "andrei-shtanakov")
    ops = PolicyOps()
    fact = af.policy_snapshot(ops, pinned_sha=None)
    assert fact.outcome is Outcome.FORBIDDEN and fact.value.kind == af.POLICY_REFUSAL_ENV
    assert ops.calls == [], "forge was not reached"
    assert "approval-policy" in fact.detail and "account not in" not in fact.detail


def test_superseded_when_current_version_differs_from_pin(monkeypatch) -> None:
    monkeypatch.delenv(af.APPROVER_ALLOWLIST_ENV, raising=False)
    fact = af.policy_snapshot(PolicyOps(), pinned_sha=SHA_B)
    assert fact.outcome is Outcome.FORBIDDEN
    assert fact.value.kind == af.POLICY_REFUSAL_SUPERSEDED
    assert fact.value.pinned == SHA_B and fact.value.current == SHA_A


def test_empty_after_parsing_is_forbidden_not_found(monkeypatch) -> None:
    monkeypatch.delenv(af.APPROVER_ALLOWLIST_ENV, raising=False)
    ops = PolicyOps(files={SHA_A: Fact(Outcome.FOUND, "AUTHORIZED_APPROVER_ACCOUNTS= , ,\n", "")})
    fact = af.policy_snapshot(ops, pinned_sha=None)
    assert fact.outcome is Outcome.FORBIDDEN and fact.value.kind == af.POLICY_REFUSAL_EMPTY


def test_unavailable_version_or_file_keeps_outcome_unavailable(monkeypatch) -> None:
    monkeypatch.delenv(af.APPROVER_ALLOWLIST_ENV, raising=False)
    assert af.policy_snapshot(PolicyOps(version=unavailable("net")), pinned_sha=None).outcome is Outcome.UNAVAILABLE
    ops = PolicyOps(files={SHA_A: unavailable("net")})
    assert af.policy_snapshot(ops, pinned_sha=None).outcome is Outcome.UNAVAILABLE


def test_absent_branch_or_file_is_forbidden_absent(monkeypatch) -> None:
    monkeypatch.delenv(af.APPROVER_ALLOWLIST_ENV, raising=False)
    fact = af.policy_snapshot(PolicyOps(version=Fact(Outcome.ABSENT, None, "no branch")), pinned_sha=None)
    assert fact.outcome is Outcome.FORBIDDEN and fact.value.kind == af.POLICY_REFUSAL_ABSENT
    fact = af.policy_snapshot(PolicyOps(files={}), pinned_sha=None)
    assert fact.outcome is Outcome.FORBIDDEN and fact.value.kind == af.POLICY_REFUSAL_ABSENT


def test_signature_judges_login_against_snapshot(monkeypatch) -> None:
    monkeypatch.delenv(af.APPROVER_ALLOWLIST_ENV, raising=False)
    snap = af.policy_snapshot(PolicyOps(), pinned_sha=None).value
    assert isinstance(snap, af.PolicySnapshot)
    human = af.authorized_signature(MergeEvent("andrei-shtanakov", "2026-09-10T08:00:00Z", "abc"), snap)
    agent = af.authorized_signature(MergeEvent("ai-prosto", "2026-09-10T08:00:00Z", "abc"), snap)
    assert human.outcome is Outcome.FOUND
    assert human.value.source == f"github:andrei-shtanakov/approval-policy@{SHA_A}:policy/approvers.env"
    assert human.value.policy == snap.fingerprint
    assert agent.outcome is Outcome.FORBIDDEN and agent.established


def test_env_reader_is_gone() -> None:
    assert not hasattr(af, "approver_allowlist")
```

- [ ] **Step 2: Run** `uv run --frozen pytest tests/test_governance_approval_facts.py -q` — FAIL.

- [ ] **Step 3: Implementation** (replaces `approver_allowlist`, `policy_fingerprint()`, `authorized_signature(event)`)

```python
from collections.abc import Iterable
from pathlib import Path
from governance import ssot_env

APPROVER_ALLOWLIST_ENV = "AUTHORIZED_APPROVER_ACCOUNTS"   # key in approvers.env and name of S7 REFUSAL
POLICY_SOURCE_FILE = (
    Path(__file__).resolve().parent.parent / "contracts" / "approval-policy-source" / "v1" / "source.env"
)
POLICY_SCHEME = "v1"
POLICY_REFUSAL_ENV = "env"
POLICY_REFUSAL_SOURCE = "source"
POLICY_REFUSAL_ABSENT = "absent"
POLICY_REFUSAL_SUPERSEDED = "superseded"
POLICY_REFUSAL_EMPTY = "empty"
INVALIDATION_POLICY_CHANGED = "policy_changed"   # prefix of invalidated reason on version change


def policy_source() -> tuple[str, str, str]:
    """(repo, ref, path) from SSOT under authority-root; RuntimeError on corrupt file."""
    what = "SSOT of signing policy source"
    return (
        ssot_env.read_key(POLICY_SOURCE_FILE, "APPROVAL_POLICY_REPO", what),
        ssot_env.read_key(POLICY_SOURCE_FILE, "APPROVAL_POLICY_REF", what),
        ssot_env.read_key(POLICY_SOURCE_FILE, "APPROVAL_POLICY_PATH", what),
    )


def policy_fingerprint(accounts: Iterable[str]) -> str:
    payload = ",".join(sorted(accounts)).encode("utf-8")
    return f"{POLICY_SCHEME}:{hashlib.sha1(payload).hexdigest()}"


@dataclass(frozen=True)
class PolicySnapshot:
    repo: str
    ref: str
    path: str
    sha: str
    accounts: frozenset[str]
    fingerprint: str

    @property
    def source(self) -> str:
        return f"github:{self.repo}@{self.sha}:{self.path}"

    def as_record(self) -> dict[str, str]:
        return {"repo": self.repo, "ref": self.ref, "path": self.path,
                "sha": self.sha, "fingerprint": self.fingerprint}


@dataclass(frozen=True)
class PolicyRefusal:
    kind: str
    detail: str
    pinned: str | None = None
    current: str | None = None


PolicyFact = Fact[PolicySnapshot | PolicyRefusal]   # FOUND carries snapshot, FORBIDDEN — refusal


def _forbidden(kind: str, detail: str, **extra: str) -> PolicyFact:
    return Fact(Outcome.FORBIDDEN, PolicyRefusal(kind, detail, **extra), detail)


def policy_snapshot(ops: Ops, *, pinned_sha: str | None) -> PolicyFact:
    """Policy snapshot from repository (spec §4.2); check order — table §4.2."""
    if os.environ.get(APPROVER_ALLOWLIST_ENV) is not None:
        return _forbidden(
            POLICY_REFUSAL_ENV,
            f"{APPROVER_ALLOWLIST_ENV} is set in the environment, but the variable "
            "is no longer the policy source — the source is the approval-policy repository; "
            "unset the variable and retry",
        )
    try:
        repo, ref, path = policy_source()
    except RuntimeError as exc:
        return _forbidden(POLICY_REFUSAL_SOURCE, f"policy source configuration cannot be read: {exc}")
    version = ops.policy_version_fact(repo, ref, path)
    if version.outcome is Outcome.UNAVAILABLE:
        return unavailable(f"policy version {repo}:{path}@{ref} not established: {version.detail}")
    if version.outcome is Outcome.ABSENT:
        return _forbidden(POLICY_REFUSAL_ABSENT, f"policy source empty: {version.detail}")
    sha = version.value
    assert isinstance(sha, str)
    if pinned_sha is not None and sha != pinned_sha:
        return _forbidden(
            POLICY_REFUSAL_SUPERSEDED,
            f"policy changed: pinned {pinned_sha}, current {sha}",
            pinned=pinned_sha, current=sha,
        )
    content = ops.repo_file_fact(repo, sha, path)
    if content.outcome is Outcome.UNAVAILABLE:
        return unavailable(f"policy content {repo}@{sha}:{path} could not be read: {content.detail}")
    if content.outcome is Outcome.ABSENT:
        return _forbidden(POLICY_REFUSAL_ABSENT, f"{path} not found in version {sha}")
    text = content.value
    assert isinstance(text, str)
    lines = ssot_env.definition_lines(text, APPROVER_ALLOWLIST_ENV)
    if len(lines) != 1 or not lines[0]:
        reason = "key absent" if not lines else ("duplicate key" if len(lines) > 1 else "empty value")
        return _forbidden(POLICY_REFUSAL_EMPTY, f"{path}@{sha}: {reason} {APPROVER_ALLOWLIST_ENV} — nobody can sign")
    accounts = frozenset(part.strip() for part in lines[0].split(",") if part.strip())
    if not accounts:
        return _forbidden(POLICY_REFUSAL_EMPTY, f"{path}@{sha}: {APPROVER_ALLOWLIST_ENV} with no logins — nobody can sign")
    snapshot = PolicySnapshot(repo, ref, path, sha, accounts, policy_fingerprint(accounts))
    return Fact(Outcome.FOUND, snapshot, f"policy {snapshot.source}, fingerprint {snapshot.fingerprint}")


def authorized_signature(event: MergeEvent, snapshot: PolicySnapshot) -> Fact[Authorization]:
    if event.login in snapshot.accounts:
        return Fact(
            Outcome.FOUND,
            Authorization(event.login, snapshot.fingerprint, snapshot.source),
            f"{event.login} authorized by policy {snapshot.source}",
        )
    return Fact(
        Outcome.FORBIDDEN, None,
        f"merge by {event.login}: account not in policy {snapshot.source} — this merge does not create a signature",
    )
```
`_definition_lines` → public `definition_lines` in `ssot_env.py` (only caller — `read_key`, line 55). Consumers of `policy_snapshot` narrow `value` via `isinstance` (`PolicySnapshot` on `FOUND`, `PolicyRefusal` on `FORBIDDEN`) — contract `Fact(Generic[T])` upheld by type `PolicyFact`. Headers of `governance/ssot_env.py` ("two halves") and `tests/test_ssot_env_format.py` (`ssot_key` in `merge-pr.sh`) — update to `ssot_env.sh`. Docstrings — carry over arguments from the old ones (defense-in-depth boundary clarified: "within authority-root").

- [ ] **Step 4: Run** `uv run --frozen pytest tests/test_governance_approval_facts.py -q` — PASS. Rest of suite is red at this step (consumers) — expected until Task 6.

- [ ] **Step 5: Commit** `git add governance/approval_facts.py governance/ssot_env.py tests/test_governance_approval_facts.py && git commit -m "feat(governance): signing policy snapshot from approval-policy — five refusals, env not read"`

---

### Task 5: Ledger — `policy` in the Request

**Files:**
- Modify: `governance/approval_ledger.py:359-421` (`start_request`)
- Test: `tests/test_governance_approval_ledger.py`

**Interfaces:**
- Produces: `start_request(..., upstream_pins, policy: dict[str, str] | None = None)`; request record carries `"policy": policy` (dict with keys `repo, ref, path, sha, fingerprint` or `None` for old format — old format tests only).

- [ ] **Step 1: Failing test**

```python
def test_request_pins_policy_snapshot_write_ahead(state) -> None:
    key = al.start_request(
        state, "WS", 1, 0, 1, ["charter"], {"charter": "h"}, {"charter": {}},
        policy={"repo": "o/p", "ref": "main", "path": "policy/approvers.env",
                "sha": "a" * 40, "fingerprint": "v1:x"},
    )
    assert rs.load(state.run_id).ops[key]["policy"]["sha"] == "a" * 40
```
(state fixture name — same as in neighboring tests in the file; replace literal `"AUTHORIZED_APPROVER_ACCOUNTS"` in `_merge` with `"github:o/p@" + "a"*40 + ":policy/approvers.env"` and `source` expectation accordingly.)

- [ ] **Step 2: Run** — FAIL (`TypeError: unexpected keyword policy`).

- [ ] **Step 3: Implementation** — parameter `policy: dict[str, str] | None = None`, in record after `"upstream_pins"`: `"policy": dict(policy) if policy else None,` with comment "pinned version of signing policy (spec approval-policy §4.3); None — old format request, phase 2 declares it `invalidated` (§4.6)".

- [ ] **Step 4: Run** `uv run --frozen pytest tests/test_governance_approval_ledger.py -q` — PASS.

- [ ] **Step 5: Commit** `git add governance/approval_ledger.py tests/test_governance_approval_ledger.py && git commit -m "feat(ledger): request pins the signing policy version"`

---

### Task 6: `approve_node` — Phase 1 Pins, Phase 2 Re-reads by Pin

**Files:**
- Modify: `governance/approve_node.py` (`_propose` 290–372; `_publish_candidate`/`_candidate_body` 1104–1170; `_reconcile_candidate` 1384–1490; messages 1426–1437, 1852–1860)
- Test: `tests/test_governance_approve_node.py` (bench `Forge`/`Ops` 110–232; `world` fixture 252; tests 2428–2510 are rewritten)

**Interfaces:**
- Consumes: `af.policy_snapshot`, `af.PolicyRefusal`, `af.POLICY_REFUSAL_*`, `af.authorized_signature(event, snapshot)`, `al.start_request(..., policy=)`.
- Produces: request with `policy`; `authorization.source` of the form `github:…@<sha>:…`; candidate body with line `policy: <repo>@<sha>`.

- [ ] **Step 1: Bench — fake policy source**

In `Forge` add:
```python
    #: Signing policy source (spec approval-policy): version by path and
    #: texts by SHA; `mute` with keys "policy_version"/"policy_file" gives
    #: UNAVAILABLE. Replacing text under the same SHA models "read wrong content".
    policy_sha: str | None = "p" * 40
    policy_files: dict[str, str] = field(default_factory=lambda: {
        "p" * 40: f"AUTHORIZED_APPROVER_ACCOUNTS={HUMAN}\n",
    })
```
In `Ops`:
```python
    def policy_version_fact(self, repo_slug, branch, path):
        if "policy_version" in self.forge.mute:
            return unavailable("policy: no network")
        if self.forge.policy_sha is None:
            return Fact(Outcome.ABSENT, None, "policy absent")
        return Fact(Outcome.FOUND, self.forge.policy_sha, "ok")

    def repo_file_fact(self, repo_slug, sha, path):
        if "policy_file" in self.forge.mute:
            return unavailable("policy: no network")
        text = self.forge.policy_files.get(sha)
        if text is None:
            return Fact(Outcome.ABSENT, None, "file absent")
        return Fact(Outcome.FOUND, text, "ok")
```
Import `from governance.facts import Fact, Outcome, unavailable`. In `world` fixture replace line `monkeypatch.setenv(af.APPROVER_ALLOWLIST_ENV, HUMAN)` with `monkeypatch.delenv(af.APPROVER_ALLOWLIST_ENV, raising=False)`.

- [ ] **Step 2: Failing tests** (replace `test_empty_allowlist_refuses_before_any_candidate_is_created`, `test_empty_allowlist_refusal_is_not_about_the_merger`, `test_no_op_over_approved_node_survives_empty_allowlist`, `test_finalize_without_policy_refuses_and_keeps_the_request`; test `test_agent_merge_invalidates_and_names_the_allowlist` — replace `match=af.APPROVER_ALLOWLIST_ENV` with `match="approval-policy"`; in the test at 1600–1615 replace `setenv("")` with `world.forge.mute.add("policy_version")` and remove line `assert af.approver_allowlist() == frozenset()` — function no longer exists; expectation unchanged: phase 3 does not read the source)

```python
POLICY_SHA_2 = "q" * 40


def test_candidate_pins_the_policy_version(world: World) -> None:
    approve(world, "charter")
    key, op = only_request(world)
    assert op["policy"]["sha"] == "p" * 40
    assert op["policy"]["fingerprint"] == "v1:31bf16586b6cfbb69a29b23d8850bfe57931d99b"
    body = world.forge.prs[op["candidate_pr"]]["body"]
    assert f"policy: andrei-shtanakov/approval-policy@{'p' * 40}" in body
    assert af.APPROVER_ALLOWLIST_ENV not in body


def test_env_variable_refuses_before_any_effect(world: World, monkeypatch) -> None:
    monkeypatch.setenv(af.APPROVER_ALLOWLIST_ENV, HUMAN)
    with pytest.raises(RuntimeError, match="no longer the source"):
        approve(world, "charter")
    assert world.state.ops == {} and world.forge.prs == {}


def test_unavailable_policy_is_unresolved_and_creates_nothing(world: World) -> None:
    world.forge.mute.add("policy_version")
    with pytest.raises(RuntimeError, match="fact not established"):
        approve(world, "charter")
    assert world.state.ops == {} and world.forge.prs == {}


def test_empty_policy_refuses_before_candidate_without_blaming_a_login(world: World) -> None:
    world.forge.policy_files["p" * 40] = "AUTHORIZED_APPROVER_ACCOUNTS= , ,\n"
    with pytest.raises(RuntimeError) as caught:
        approve(world, "charter")
    assert "nobody can sign" in str(caught.value)
    assert "account not in" not in str(caught.value)
    assert world.state.ops == {}


def test_no_op_over_approved_node_survives_unavailable_policy(world: World) -> None:
    drive_to_approved(world, "charter")
    world.sync()
    world.forge.mute.add("policy_version")
    assert "no-op" in approve(world, "charter").message


def test_policy_change_invalidates_and_new_candidate_pins_the_new_version(
    world: World,
) -> None:
    approve(world, "charter")
    key, op = only_request(world)
    merge_pr(world, op["candidate_pr"])
    world.forge.policy_sha = POLICY_SHA_2
    world.forge.policy_files[POLICY_SHA_2] = f"AUTHORIZED_APPROVER_ACCOUNTS={HUMAN}\n"
    with pytest.raises(RuntimeError) as caught:
        approve(world, "charter")
    assert "policy changed" in str(caught.value)
    record = world.state.ops[key]
    assert record["status"] == al.STATUS_INVALIDATED
    assert record["reason"].startswith("policy_changed:")
    assert record["authorization"] is None
    assert record["policy"]["sha"] == "p" * 40 and record["candidate_pr"] == op["candidate_pr"], "history saved"
    # re-establishing authorization — new candidate under new pin
    outcome = approve(world, "charter")
    assert outcome.request is not None and outcome.request != key
    assert world.state.ops[outcome.request]["policy"]["sha"] == POLICY_SHA_2
    merge_pr(world, world.state.ops[outcome.request]["candidate_pr"])
    approve(world, "charter")
    assert world.state.ops[outcome.request]["status"] == al.STATUS_COMPLETED


def test_substituted_content_under_same_sha_keeps_the_request(world: World) -> None:
    approve(world, "charter")
    key, op = only_request(world)
    merge_pr(world, op["candidate_pr"])
    world.forge.policy_files["p" * 40] = "AUTHORIZED_APPROVER_ACCOUNTS=someone-else\n"
    with pytest.raises(RuntimeError, match="read wrong content"):
        approve(world, "charter")
    assert al.is_live(world.state.ops[key])
    assert world.state.ops[key]["authorization"] is None


def test_env_variable_at_phase_two_refuses_and_keeps_the_request(
    world: World, monkeypatch
) -> None:
    approve(world, "charter")
    key, op = only_request(world)
    merge_pr(world, op["candidate_pr"])
    monkeypatch.setenv(af.APPROVER_ALLOWLIST_ENV, HUMAN)
    with pytest.raises(RuntimeError, match="no longer the source"):
        approve(world, "charter")
    assert al.is_live(world.state.ops[key])


def test_completed_request_records_policy_source(world: World) -> None:
    drive_to_approved(world, "charter")
    _, op = only_request(world)
    assert op["authorization"]["source"] == (
        f"github:andrei-shtanakov/approval-policy@{'p' * 40}:policy/approvers.env"
    )
    assert op["authorization"]["policy"] == op["policy"]["fingerprint"]


def test_legacy_request_without_policy_is_invalidated(world: World) -> None:
    approve(world, "charter")
    key, op = only_request(world)
    merge_pr(world, op["candidate_pr"])
    world.state.ops[key]["policy"] = None
    rs.save(world.state)
    with pytest.raises(RuntimeError, match="did not pin version"):
        approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_INVALIDATED


def test_join_reads_policy_under_the_live_request_pin(world: World) -> None:
    """design+acceptance — one level: the second node joins the first's request
    only under its pin; a changed version — refusal without records."""
    for node in ("charter", "requirements", "behaviour-spec"):
        drive_to_approved(world, node)
    world.sync()
    approve(world, "design")
    key, op = only_request(world)
    world.forge.policy_sha = POLICY_SHA_2
    world.forge.policy_files[POLICY_SHA_2] = f"AUTHORIZED_APPROVER_ACCOUNTS={HUMAN}\n"
    with pytest.raises(RuntimeError, match="policy changed"):
        approve(world, "acceptance")
    assert world.state.ops[key]["nodes"] == ["design"], "node not appended"
    assert al.is_live(world.state.ops[key])
```

- [ ] **Step 3: Run** `uv run --frozen pytest tests/test_governance_approve_node.py -q -k "policy or env_variable or legacy_request or join_reads"` — FAIL.

- [ ] **Step 4: Implementation — phase 1** (in `_propose`, replacing block `if not af.approver_allowlist(): raise …`, AFTER no-op/debt branches and BEFORE `_require_upstream_ready`)

```python
    # Signing policy is pinned BEFORE the first record (spec approval-policy
    # §4.3): new request — current version; joining a live one —
    # only under its pin. no-op and debt branches above are intentional: they
    # create nothing.
    # ONE "am I joining" decision, made before reading the policy and
    # reused below: a second definition would diverge from the first
    # (class `ApprovedDag`). Read-only: open wave, composition fingerprint check
    # (as in `_wave_for`), `live_request_for_step`,
    # `_still_accumulating`. Records (`_close_obsolete_wave`, `_wave_for`,
    # `extend_request`/`start_request`) — AFTER the snapshot (§4.3 "before first record").
    step = _levels(dag)[node_id]
    nodes = bundle_dag.composition(dag)
    fingerprint = bundle_dag.composition_fingerprint(nodes)
    joined = _join_target(state, ops, fingerprint, step)   # (nums, op) | None
    joined_pin = None
    if joined is not None:
        joined_policy = joined[1].get("policy")
        if not joined_policy:
            raise RuntimeError(
                f"live request {al.request_key(*joined[0])} did not pin the policy version "
                "(old format) — cannot join it; wait for it to be terminated "
                "(phase 2 will mark it invalidated) and retry"
            )
        joined_pin = joined_policy["sha"]
    policy = af.policy_snapshot(ops, pinned_sha=joined_pin)
    if policy.outcome is Outcome.UNAVAILABLE:
        raise _unresolved(f"signing policy for node {node_id}: {policy.detail}")
    if policy.outcome is Outcome.FORBIDDEN:
        assert isinstance(policy.value, af.PolicyRefusal)
        raise RuntimeError(_policy_refusal_text(policy.value, joined is not None))
    snapshot = policy.value
    assert isinstance(snapshot, af.PolicySnapshot)
    if joined is not None and snapshot.fingerprint != joined[1]["policy"]["fingerprint"]:
        raise RuntimeError(
            f"policy {snapshot.source}: read content does not match what request "
            f"{al.request_key(*joined[0])} had pinned — node not appended, nothing recorded"
        )
```
where
```python
def _join_target(state, ops, fingerprint: str, step: int):
    """Live request for the step in an OPEN wave with the same composition fingerprint,
    which the node will join; None — a new one will be created. Read-only mirror of the decision
    `_close_obsolete_wave` + `_wave_for` + `live_request_for_step` +
    `_still_accumulating` — without records."""
    wave = al.open_wave(state)
    if wave is None:
        return None
    record = al.wave_records(state).get(wave) or {}
    if _intent_of(record, wave)["fingerprint"] != fingerprint:   # fail-closed on corrupt record, like _close_obsolete_wave
        return None          # `_close_obsolete_wave` below will close it as obsolete
    joined = al.live_request_for_step(state, wave, step)
    if joined is None or not _still_accumulating(state, ops, joined[1]):
        return None
    return joined


def _policy_refusal_text(refusal: af.PolicyRefusal, joining: bool) -> str:
    if refusal.kind == af.POLICY_REFUSAL_SUPERSEDED and joining:
        return (
            f"{refusal.detail}; live request is pinned to old version — "
            "wait for it to be terminated by phase 2, then a new candidate"
        )
    return f"{refusal.detail}. Nothing created; retry after fixing the source"
```
Further down `_propose`, the existing block `_close_obsolete_wave` / `_wave_for` / `live_request_for_step` / `_still_accumulating` **is replaced** by using the already computed `joined`, `nodes`, `fingerprint`, `step`: `_close_obsolete_wave(state, nodes, fingerprint)`; `wave = _wave_for(state, nodes, fingerprint)`; if `joined is not None` — `extend_request` by its key, otherwise `start_request(..., policy=snapshot.as_record())`. Exact name of the fingerprint field in the wave record (`intent.fingerprint`) — take from `open_wave_record`/`_wave_for` during implementation — `_join_target` must read the same key that `_wave_for` writes; test: `_join_target` and `_propose` decision agree on three benches (open wave with same fingerprint; with different fingerprint; request with merged candidate → `_still_accumulating` False).

- [ ] **Step 5: Implementation — text messages** — in `_publish_candidate` (line 1146), `_candidate_body` (1159), `_reconcile_candidate` (1430, 1435), finalization (1857) replace `af.APPROVER_ALLOWLIST_ENV` with `_policy_ref(op)`:
```python
def _policy_ref(op: dict) -> str:
    policy = op.get("policy") or {}
    if not policy:
        return "policy (old-format request)"
    return f"policy approval-policy@{policy['sha']}"
```
and in `_candidate_body` add after "Nodes: …" the line `f"policy: {policy['repo']}@{policy['sha']}"` **only when `op.get("policy")`** (resumption of `CREATE_CANDIDATE` for old format requests exists — `_advance`; without the guard — `TypeError`); read by `human-merge.sh`.

- [ ] **Step 6: Implementation — phase 2** (in `_reconcile_candidate` before `signature = af.authorized_signature(merged)`)

```python
    pinned = op.get("policy")
    if not pinned:
        al.invalidate_request(state, key, "request did not pin policy version (old format)")
        raise RuntimeError(
            f"request {key} did not pin policy version — invalidated; "
            "recovery: new candidate over the same nodes"
        )
    policy = af.policy_snapshot(ops, pinned_sha=pinned["sha"])
    if policy.outcome is Outcome.UNAVAILABLE:
        raise _unresolved(f"signing policy for PR #{pr} merge: {policy.detail}")
    if policy.outcome is Outcome.FORBIDDEN:
        refusal = policy.value
        assert refusal is not None
        if refusal.kind == af.POLICY_REFUSAL_SUPERSEDED:
            # Reason with machine prefix (owner decision 2026-09-22):
            # distinguishable from other invalidated; full request record is kept.
            al.invalidate_request(state, key, f"{af.INVALIDATION_POLICY_CHANGED}: {refusal.detail}")
            raise RuntimeError(
                f"{refusal.detail}. Request {key} — invalidated; re-establishing "
                "authorization — new candidate over the same nodes"
            )
        raise RuntimeError(
            f"{refusal.detail}. Request {key} is alive, merge fact not recorded; "
            "fix the source/environment and retry"
        )
    snapshot = policy.value
    assert snapshot is not None
    if snapshot.fingerprint != pinned["fingerprint"]:
        raise RuntimeError(
            f"policy {snapshot.source}: read content does not match what request "
            f"{key} had pinned (fingerprint {snapshot.fingerprint} ≠ {pinned['fingerprint']}) — "
            "substitution or read-path failure; request alive, nothing recorded"
        )
    signature = af.authorized_signature(merged, snapshot)
```
The `Outcome.UNAVAILABLE` branch on `signature` (added in #338) is removed — it is no longer reachable.

- [ ] **Step 7: Run** `uv run --frozen pytest tests/test_governance_approve_node.py -q` — PASS entirely (including `test_invalidated_request_recovers_end_to_end`).

- [ ] **Step 8: Commit** `git add governance/approve_node.py tests/test_governance_approve_node.py && git commit -m "feat(approve_node): phase 1 pins policy version, phase 2 re-reads by pin; version change — invalidated"`

---

### Task 7: `human-merge.sh` — Login and Pin Against the Policy Repository

**Files:**
- Modify: `human-merge.sh` (block "Allowlist — same env…" lines 84–97; usage; header)
- Test: `tests/test_human_merge.py` (`gh` stub gains `api graphql` branches; `AUTHORIZED_APPROVER_ACCOUNTS=HUMAN` removed from `env()`)

**Interfaces:**
- Consumes: `ssot_env.sh` (Task 2), `contracts/approval-policy-source/v1/source.env`.
- Produces: exit codes unchanged; new refusal 3 "policy changed after candidate"; refusal 2 "PR body without policy: line"; refusal 3 on set variable.

- [ ] **Step 1: Failing tests** (extend stub: add branches in `case "$*"`)

```bash
  *"api graphql"*)
    # Stub ignores --jq and prints already-extracted values — like the pr view branch.
    case "$*" in
      *history*) printf '%s\n' "${GH_STUB_POLICY_SHA:-pppppppppppppppppppppppppppppppppppppppp}" ;;
      *)         printf 'AUTHORIZED_APPROVER_ACCOUNTS=%s\n' "${GH_STUB_POLICY_ACCOUNTS:-andrei-shtanakov}" ;;
    esac ;;
```
and in the `pr view` branch add the fourth body line: `printf '%s\n' "${GH_STUB_BODY-policy: andrei-shtanakov/approval-policy@pppppppppppppppppppppppppppppppppppppppp}"` (the script requests `--json state,headRefOid,mergeStateStatus,body` and reads 4 lines; body — as a single line via `--jq '.body | gsub("\n";" ")'`).

```python
def test_login_outside_policy_is_refused(fleet: Fleet) -> None:
    done = fleet.run("demo", "7", GH_STUB_POLICY_ACCOUNTS="someone-else")
    assert done.returncode == 3 and "approval-policy" in done.stderr
    assert "/merge" not in fleet.gh_log.read_text()


def test_policy_changed_after_candidate_is_refused_before_merge(fleet: Fleet) -> None:
    done = fleet.run("demo", "7", GH_STUB_POLICY_SHA="q" * 40)
    assert done.returncode == 3 and "changed" in done.stderr
    assert "/merge" not in fleet.gh_log.read_text()


def test_body_without_policy_line_is_refused(fleet: Fleet) -> None:
    done = fleet.run("demo", "7", GH_STUB_BODY="no pin")
    assert done.returncode == 2 and "policy:" in done.stderr


def test_env_variable_is_refused(fleet: Fleet) -> None:
    done = fleet.run("demo", "7", AUTHORIZED_APPROVER_ACCOUNTS=HUMAN)
    assert done.returncode == 3 and "no longer the source" in done.stderr
```
Remove existing tests "empty allowlist — refusal 3"; "login not in list" — replace with `test_login_outside_policy_is_refused`. Code for "body without `policy:`" — **2** (PR state, not actor authorization); spec §4.5 said "refusal" without a code in one place and "code 3" in another — fix spec to 2 in the same PR.

- [ ] **Step 2: Run** `uv run --frozen pytest tests/test_human_merge.py -q` — FAIL.

- [ ] **Step 3: Implementation** — replace the allowlist block:

```sh
. "$script_dir/ssot_env.sh"
# Signing policy source is the approval-policy repository (spec
# 2026-09-22-approver-policy-trusted-source, §4.5). Environment variable
# is no longer the source: if set — refusal, so the old rule is not
# silently executed in an unintended way.
[ -z "${AUTHORIZED_APPROVER_ACCOUNTS+x}" ] || die 3 "AUTHORIZED_APPROVER_ACCOUNTS is set, but the variable is no longer the policy source — the source is the approval-policy repository; unset it"
src="$script_dir/contracts/approval-policy-source/v1/source.env"
p_repo=$(ssot_key "$src" APPROVAL_POLICY_REPO "SSOT of policy source") || exit $?
p_ref=$(ssot_key "$src" APPROVAL_POLICY_REF "SSOT of policy source") || exit $?
p_path=$(ssot_key "$src" APPROVAL_POLICY_PATH "SSOT of policy source") || exit $?
p_owner="${p_repo%%/*}"; p_name="${p_repo#*/}"
```
Extend PR read: `--json state,headRefOid,mergeStateStatus,body --jq '.state, .headRefOid, .mergeStateStatus, (.body // "" | gsub("\n";" "))'` (`// ""` — PR without body gives empty string, not a jq error), fourth line — `body`. Reading `text` via `--jq` when `file: null` prints the string `null` → refusal "without AUTHORIZED…" (code 3): this is acceptable for the script and is documented here. Pin from body:
```sh
pin=$(printf '%s\n' "$body" | sed -n 's/.*policy: [^@ ]*@\([0-9a-f]\{40\}\).*/\1/p' | head -n 1)
[ -n "$pin" ] || die 2 "PR ${slug}#${pr}: body has no 'policy: <repo>@<sha>' line — old-format candidate, new candidate needed"
current=$(gh_h api graphql -f 'query=query($o:String!,$n:String!,$q:String!,$p:String!){repository(owner:$o,name:$n){ref(qualifiedName:$q){target{... on Commit{history(first:1,path:$p){nodes{oid}}}}}}}' \
    -F "o=$p_owner" -F "n=$p_name" -F "q=refs/heads/$p_ref" -F "p=$p_path" \
    --jq '.data.repository.ref.target.history.nodes[0].oid' 2>&1) \
    || die 2 "policy version could not be read: $current"
[ "$current" = "$pin" ] || die 3 "policy changed after candidate (pinned $pin, current $current) — merge will not create a signature; new candidate needed"
text=$(gh_h api graphql -f 'query=query($o:String!,$n:String!,$s:GitObjectID!,$p:String!){repository(owner:$o,name:$n){object(oid:$s){... on Commit{file(path:$p){object{... on Blob{text}}}}}}}' \
    -F "o=$p_owner" -F "n=$p_name" -F "s=$pin" -F "p=$p_path" \
    --jq '.data.repository.object.file.object.text' 2>&1) \
    || die 2 "policy $p_repo@$pin could not be read: $text"
allow=$(printf '%s\n' "$text" | sed -n 's/^[[:space:]]*AUTHORIZED_APPROVER_ACCOUNTS=//p' | head -n 1 | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')
[ -n "$allow" ] || die 3 "policy $p_repo@$pin has no AUTHORIZED_APPROVER_ACCOUNTS — nobody can sign"
```
The `login` vs `$allow` verification loop — unchanged; refusal message: `"login '$login' is not in policy $p_repo@$pin ($allow)"`. Usage and header: "login must be in the approval-policy; environment variable — refusal". Order: first login (`gh_h api user`), then PR, then policy — same as now, so "profile not responding" is caught before network reads.

- [ ] **Step 4: Run** `uv run --frozen pytest tests/test_human_merge.py tests/test_merge_pr.py -q` — PASS.

- [ ] **Step 5: Commit** `git add human-merge.sh tests/test_human_merge.py && git commit -m "feat(human-merge): login and policy pin verified against approval-policy before merge"`

---

### Task 8: Documents, Guard, Full Run, PR

**Files:**
- Modify: `CLAUDE.md` (section "Merge — agent by default", note about `AUTHORIZED_APPROVER_ACCOUNTS`), `README.md` (variable mentions), `docs/superpowers/specs/2026-09-09-tasks-supersede-contract-design.md` (lines 2069, 2130–2131, line about empty default, line about merge outside allowlist), `docs/superpowers/specs/2026-09-15-need-stage-design.md:447` (footnote to new spec), `TODO.md` (item `approver-policy-trusted-source` → `[x] — PR #N`, and request prograph-vault#147 extended with comment), `tests/test_governance_approve_node.py` (AST guard)

- [ ] **Step 1: AST guard** (next to the existing AST check for `approve_node`, line ~2306)

```python
def test_no_module_reads_the_allowlist_from_the_environment() -> None:
    """The sole read of the variable — S7 refusal in policy_snapshot."""
    import ast, pathlib
    def names_the_key(node: ast.AST) -> bool:
        return (
            (isinstance(node, ast.Name) and node.id == "APPROVER_ALLOWLIST_ENV")
            or (isinstance(node, ast.Attribute) and node.attr == "APPROVER_ALLOWLIST_ENV")
            or (isinstance(node, ast.Constant) and node.value == "AUTHORIZED_APPROVER_ACCOUNTS")
        )

    hits = set()
    for path in pathlib.Path(an.__file__).parent.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            reads_env = (
                isinstance(node, ast.Call)
                and getattr(node.func, "attr", "") in ("get", "getenv")
                and any(names_the_key(a) for a in node.args)
            ) or (
                isinstance(node, ast.Subscript) and names_the_key(node.slice)
            )
            if reads_env:
                hits.add(path.name)
    assert hits == {"approval_facts.py"}, hits
```

- [ ] **Step 2: Document edits** — per spec §5 table: in §I12 line about empty default → "phase 1 refuses before candidate based on snapshot from approval-policy; at phase 2 emptiness is unreachable (SHA is immutable)"; lines 2069 and 2130–2131: "retry establishes fact against the pinned policy version, not the current"; new table row: "policy version changed between candidate and fact establishment | request → `invalidated` with both versions; new candidate pins the new version | ≠0".

- [ ] **Step 3: Full run** `uv run --frozen pytest -q` — expected PASS (≈10 min); `make plan-check-selftest` — OK.

- [ ] **Step 4: Commit** `git add CLAUDE.md README.md TODO.md docs/superpowers/specs/2026-09-09-tasks-supersede-contract-design.md docs/superpowers/specs/2026-09-15-need-stage-design.md docs/superpowers/specs/2026-09-22-approver-policy-trusted-source-design.md docs/superpowers/plans/2026-09-22-approver-policy-trusted-source.md tests/test_governance_approve_node.py && git commit -m "docs: signing policy read from approval-policy — CLAUDE.md, §I12, TODO"`

- [ ] **Step 5: Draft PR → TODO with number → ready.** Branch `spec/approver-policy-trusted-source` (spec already there). PR touches `human-merge.sh` and `contracts/authority-root/` — **merged by human** (`make human-merge` without the variable, after Task 1). Before merge — update vault rule (prograph-vault#147): command without `AUTHORIZED_APPROVER_ACCOUNTS=`, link to repository.

---

## Self-review

- **Spec coverage:** §3.1 bootstrap — Task 1; §3.3 SSOT + authority-root — Task 2; §4.1 facts — Task 3; §4.2 snapshot and refusal table — Task 4; §4.3 phase 1 and joining — Task 6 (Step 4); §4.4 phase 2, S6, fingerprint — Task 6 (Step 6); §4.5 human-merge — Task 7; §4.6 old format — Task 6; §4.7 removal of env-reading — Task 4 + guard Task 8; §4.8 ledger — Task 5; §5 documents — Task 8; §6 tests — per task; §8 rollout order — Task 8 Step 5.
- **No placeholders.** Names are consistent throughout: `policy_version_fact`, `repo_file_fact`, `policy_snapshot`, `PolicyRefusal.kind`, `POLICY_REFUSAL_*`, `start_request(..., policy=)`, `_policy_ref`, `_live_join_pin`.
- **Types:** `Fact[PolicySnapshot]` with `value: PolicyRefusal` on `FORBIDDEN` — the only place where `value` is not of the snapshot type; noted in Task 4 (`_forbidden`). If PR review considers this a violation of `Fact[T]` contract, introduce `Fact[PolicySnapshot | PolicyRefusal]`.
