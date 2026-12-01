# criteria-closure/v1: response verification against v1 schemas — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the devtools consumer (`criteria_check` / `criteria_close`) accepts the `spec-runner verify --criteria` response strictly against the published `criteria-closure/v1` schemas (spec-runner B2a, #627 @ `3a1b9aa`) and recomputes everything verifiable in it against its own bytes at `product_sha` — while the oracle remains unavailable until the spec-runner release with the `verify --criteria` command (B2b).

**Architecture:** schemas and reference responses are vendored as a pinned copy; oracle availability is decoupled from vendoring (`MIN_SPEC_RUNNER_VERSION=pending`). The new `criteria_product` module reads the product config at `product_sha` from git objects (roots, environment) and computes `content_sha256` §6.1; `criteria_check` receives the error-kind table, response parsing by branch and exit code, status recomputation §3.7 and completeness checks by `node_id`/exclusions; `criteria_close` is assembled from these parts, with the G6 key derived from the response (C.4).

**Tech Stack:** Python 3.12, `jsonschema` (already in the governance group), `git` via `subprocess`, pytest; `uv run --frozen --group governance`.

**Spec:** norm — `docs/superpowers/specs/2026-09-28-bundle-criteria-oracle-design.md` (rev 10; §3.1 G6, §4, §5.1–5.4); producer contract — spec-runner `docs/superpowers/specs/2026-09-29-criteria-closure-verify-design.md` @ `3a1b9aa` (rev 4: §3.2 codes, §3.3 environment, §3.4 roots, §3.5 collection/exclusions, §3.7 statuses, §4 format, §6.1 `content_sha256`, §6.2); our conditions — devtools#491 (A, B.6, C.1–C.4), spec-runner#623 (closed). TODO item: `@id:criteria-closure-v1-signoff`.

## Global Constraints

- Source of schemas and references — spec-runner @ `3a1b9aa2…` (full SHA obtained via `git -C ../spec-runner rev-parse 3a1b9aa`): `schemas/criteria-closure/v1/{request,response}.schema.json`, `tests/fixtures/criteria-closure/v1/responses/{answer,error-blocked,error-retryable,not-applicable}.json`. Bytes — `git show <sha>:<path>`, not modified.
- Oracle is unavailable until the release with `verify --criteria`: `MIN_SPEC_RUNNER_VERSION=pending` ⇒ `oracle_available() is False` for any installed spec-runner. The version number will be set by the PR that vendors the producer's `min-spec-runner.env` (design §4: «The release PR for X writes …»).
- Producer exit codes: 0 — answer; 2 — error, `retryable: true` (step failure, retryable); 3 — error, `retryable: false` (`blocked` closure); any other — step failure. The `not_applicable` branch is not released in v1 — receiving it is a protocol violation.
- Error kind → `(retryable, exit)` — own table covering all 21 kinds (design §3.2); mismatch between exit code and kind — step failure.
- Nothing from the response is accepted at face value if it can be recomputed against bytes at `product_sha`: `product_roots.declared/files`, `environment.groups/extras`, `lock_sha256`, `content_sha256`, run `outcome`, selector and BEH statuses.
- Product bytes are read from `product_sha` git objects (`git show`, `git ls-tree`), not from the working tree.
- `owner_repo` in the request — always `owner/name` (`state.repo_slug`).
- Token owners — definitions per parser §1.4 in **all** tracked `.py` files at `product_sha` outside product files. Named boundary (fail-closed): a non-test function with a token (helper, script) is also an «owner»; since pytest did not collect it, BEH does not receive `traced` — the token must be removed from the non-test.
- `issue_console.py` and `governance/discovery_contract/**` — do not touch; `.github/` — do not touch (otherwise human merge).
- Full test suite green in both modes: `uv run --frozen pytest -q` and `GOVERNANCE_REQUIRED=1 uv run --frozen --group governance pytest -q`; `uv run --frozen --group=selfcheck ruff check .` and `ruff format --check .` clean.

## Review Focus

1. Infinite retryable error (`clone-failed` on non-UTF-8 paths, `collection-failed` with `-p no:xdist` before B2b) — `criteria-close` on exit 2 fails the step and does **not** write the key; the operator sees the kind and `detail`, not a silent loop. Test: Task 7, `test_retryable_error_is_step_failure_without_key`.
2. Token owner is in a `skipped`/`ignored` file, its test (or one parameter) is `deselected`, or the file is outside `test_items` and `collection_excluded` (outside `testpaths`) — BEH does not receive `traced`, even if another selector is traced. Owners are searched across all tracked `.py` at `product_sha`, not `test_files` from the response. Tests: Task 5 `test_excluded_owner_blocks_traced`, `test_partially_deselected_parametrized_blocks_traced`; Task 7 `test_owner_missing_from_test_files_blocks_through_close` (through `criteria_close`, without a manual `owners_map`).
3. A parameterized test lost one `node_id` with the same definition — completeness failure, not traced. Test: Task 5, `test_lost_parametrized_node_id_refused`.
4. pytest collected the definition from a different `if/else` branch (different `line`) — the owner definition was not collected ⇒ BEH not traced. Test: Task 5, `test_definition_from_other_branch_is_not_owner`.
5. Second run is empty (no product lines), first run is complete — selector not traced (merging across runs is prohibited §3.7). Test: Task 4, `test_empty_second_run_is_not_traced`.
6. A run collected the wrong test (empty, foreign, extra `node_id`) — failure, not traced; product overlapping with tests — failure (§3.4). Tests: Task 6 `test_run_must_collect_exactly_its_selector`, `test_product_overlapping_tests_is_refused`.

---

## File Structure

| file | responsibility |
|---|---|
| `contracts/criteria-closure/v1/{PIN,manifest.json,request.schema.json,response.schema.json}` | vendored schemas (create) |
| `contracts/criteria-closure/v1/fixtures/responses/{PIN,manifest.json,*.json}` | vendored reference responses (create; own copy, like `fixtures/ownership/`) |
| `contracts/criteria-closure/v1/min-spec-runner.env` | `MIN_SPEC_RUNNER_VERSION=pending` (modify) |
| `contracts/criteria-closure/v1/README.md` | copy status (modify) |
| `governance/criteria_contract.py` | `pending`, default upstream schema path (modify) |
| `governance/criteria_product.py` | **new**: reading product config at `product_sha`, roots §3.4, environment §3.3, `content_sha256` §6.1, product function body lines |
| `governance/criteria_check.py` | kind table, response parsing by branch, §3.7 recomputation, completeness and exclusions, `validate_answer` (rewrite the check) |
| `governance/criteria_close.py` | request with `repo_slug`, 0/2/3 branching, G6 key from response (modify `_measure`) |
| `tests/test_governance_criteria_contract.py`, `tests/test_governance_criteria_product.py` (new), `tests/test_governance_criteria_check.py`, `tests/test_governance_criteria_close.py` | tests |

Order: Task 1 → 2 → 3 → 4 → 5 → 6 → 7. Task 3 (`criteria_product`) does not depend on 2 and can run in parallel with it.

---

### Task 1: Vendoring schemas and references, oracle remains unavailable

**Files:**
- Create: `contracts/criteria-closure/v1/PIN`, `manifest.json`, `request.schema.json`, `response.schema.json`
- Create: `contracts/criteria-closure/v1/fixtures/responses/PIN`, `manifest.json`, `answer.json`, `error-blocked.json`, `error-retryable.json`, `not-applicable.json`
- Modify: `contracts/criteria-closure/v1/min-spec-runner.env`, `contracts/criteria-closure/v1/README.md`
- Modify: `governance/criteria_contract.py`
- Test: `tests/test_governance_criteria_contract.py`

**Interfaces:**
- Produces: `criteria_contract.MinVersion(version: str | None)`; `read_min_version()` → `MinVersion(None)` for `pending`; `oracle_available(installed, minimum, *, is_vendored) -> bool` (False when `minimum.version is None`); `drift_findings(..., upstream_path="schemas/criteria-closure/v1")`; `RESPONSES_DIR = CONTRACT_DIR / "fixtures/responses"`.

- [ ] **Step 1: Copy upstream bytes**

```bash
SHA=$(git -C ../spec-runner rev-parse 3a1b9aa)
D=contracts/criteria-closure/v1
for f in request response; do git -C ../spec-runner show $SHA:schemas/criteria-closure/v1/$f.schema.json > $D/$f.schema.json; done
mkdir -p $D/fixtures/responses
for f in answer error-blocked error-retryable not-applicable; do git -C ../spec-runner show $SHA:tests/fixtures/criteria-closure/v1/responses/$f.json > $D/fixtures/responses/$f.json; done
printf 'SOURCE: spec-runner @ %s\n' "$SHA" > $D/PIN
printf 'SOURCE: spec-runner @ %s\n' "$SHA" > $D/fixtures/responses/PIN
python3 - <<'EOF'
import hashlib, json, pathlib
for d, names in [("contracts/criteria-closure/v1", ["request.schema.json", "response.schema.json"]),
                 ("contracts/criteria-closure/v1/fixtures/responses",
                  ["answer.json", "error-blocked.json", "error-retryable.json", "not-applicable.json"])]:
    m = {n: hashlib.sha256((pathlib.Path(d) / n).read_bytes()).hexdigest() for n in names}
    (pathlib.Path(d) / "manifest.json").write_text(json.dumps(m, indent=2, sort_keys=True) + "\n")
EOF
```

- [ ] **Step 2: Write failing tests**

```python
# tests/test_governance_criteria_contract.py (add)
from governance import criteria_contract as cc


def test_vendored_copy_is_consistent():
    assert cc.integrity_findings() == []
    assert cc.vendored()


def test_responses_copy_is_consistent():
    assert cc.integrity_findings(cc.RESPONSES_DIR) == []


def test_pending_min_version_keeps_oracle_unavailable():
    """Schemas vendored, but verify --criteria command not yet released (B2b):
    oracle unavailable for any installed spec-runner."""
    minimum = cc.read_min_version()
    assert minimum.version is None
    assert not cc.oracle_available("99.0.0", minimum, is_vendored=True)


def test_numeric_min_version_gates_as_before(tmp_path):
    env = tmp_path / "min.env"
    env.write_text("MIN_SPEC_RUNNER_VERSION=4.5.0\n")
    m = cc.read_min_version(env)
    assert cc.oracle_available("4.5.0", m, is_vendored=True)
    assert not cc.oracle_available("4.4.9", m, is_vendored=True)


def test_drift_reads_schemas_from_schemas_dir(tmp_path):
    """Upstream holds schemas in schemas/criteria-closure/v1, not in contracts/."""
    import inspect

    sig = inspect.signature(cc.drift_findings)
    assert sig.parameters["upstream_path"].default == "schemas/criteria-closure/v1"
```

- [ ] **Step 3: Run — fail**

Run: `uv run --frozen --group governance pytest tests/test_governance_criteria_contract.py -q`
Expected: FAIL — `RESPONSES_DIR` missing, `version` = `"0.0.0"`, default `upstream_path` = `contracts/…`.

- [ ] **Step 4: Implementation**

`min-spec-runner.env`:

```
# Minimum spec-runner version with `verify --criteria` (spec-runner#603).
# pending — command not yet released (v1 schemas vendored with B2a, command — B2b):
# oracle unavailable for any installed spec-runner. The number will be set by the PR
# vendoring the producer's min-spec-runner.env (design §4).
MIN_SPEC_RUNNER_VERSION=pending
```

`governance/criteria_contract.py`:

```python
RESPONSES_DIR = CONTRACT_DIR / "fixtures/responses"


@dataclass(frozen=True)
class MinVersion:
    version: str | None  # None — command not yet released (`pending`)


def read_min_version(path: Path = CONTRACT_DIR / "min-spec-runner.env") -> MinVersion:
    for line in path.read_text().splitlines():
        key, _, value = line.strip().partition("=")
        if key == "MIN_SPEC_RUNNER_VERSION":
            value = value.strip()
            return MinVersion(None if value == "pending" else value)
    raise ValueError(f"{path}: no MIN_SPEC_RUNNER_VERSION")


def oracle_available(
    installed: str | None, minimum: MinVersion, *, is_vendored: bool
) -> bool:
    """Oracle available: contract vendored, command released and machine's
    spec-runner meets minimum."""
    if not is_vendored or installed is None or minimum.version is None:
        return False
    return _parts(installed) >= _parts(minimum.version)
```

and in `drift_findings` default `upstream_path: str = "schemas/criteria-closure/v1"` (docstring: «schemas are in `schemas/…`, references and ownership fixtures are in `tests/fixtures/…`»).

`README.md`: replace the paragraph «Currently only `min-spec-runner.env` is here» with the status: v1 schemas and references vendored @ `3a1b9aa` (B2a), `vendored()` — True, but `MIN_SPEC_RUNNER_VERSION=pending` keeps the oracle unavailable until the release with `verify --criteria`; references — a separate copy `fixtures/responses/` with its own `PIN`/`manifest.json` (upstream `tests/fixtures/criteria-closure/v1/responses/`).

- [ ] **Step 5: Run — green; check drift against neighbor**

Run: `uv run --frozen --group governance pytest tests/test_governance_criteria_contract.py tests/test_governance_criteria_close.py -q`
Expected: PASS (the `criteria_close` tests expecting `not-applicable: spec-runner-version` remain green: oracle is unavailable).

Run:
```bash
uv run --frozen --group governance python -c "from pathlib import Path; from governance.criteria_contract import *; print(drift_findings(CONTRACT_DIR, Path('../spec-runner'), ci=True)); print(drift_findings(RESPONSES_DIR, Path('../spec-runner'), ci=True, upstream_path='tests/fixtures/criteria-closure/v1/responses'))"
```
Expected: `([], [])` twice.

- [ ] **Step 6: Commit**

```bash
git add contracts/criteria-closure/v1 governance/criteria_contract.py tests/test_governance_criteria_contract.py
git commit -m "criteria-closure/v1: vendor schemas + response goldens @ spec-runner 3a1b9aa; oracle pending"
```

---

### Task 2: Error-kind table and response parsing by branch and exit code

**Files:**
- Modify: `governance/criteria_check.py` (`parse_response`, new `ERROR_KINDS`, `Parsed`)
- Test: `tests/test_governance_criteria_check.py`

**Interfaces:**
- Consumes: `criteria_contract.RESPONSES_DIR`, `CONTRACT_DIR / "response.schema.json"`.
- Produces:
  - `ERROR_KINDS: dict[str, tuple[bool, int]]` — kind → (retryable, exit), 21 entries;
  - `@dataclass(frozen=True) class Parsed: response: dict; branch: Literal["answer", "error"]; retryable: bool`;
  - `parse_response(code: int, stdout: str, schema: dict | None) -> tuple[Parsed | None, str | None]`.

- [ ] **Step 1: Failing tests against references**

```python
import json

import pytest

from governance import criteria_check as ch
from governance import criteria_contract as cc

SCHEMA = json.loads((cc.CONTRACT_DIR / "response.schema.json").read_text())


def golden(name: str) -> str:
    return (cc.RESPONSES_DIR / f"{name}.json").read_text()


def test_error_kinds_cover_schema_enum():
    enum = SCHEMA["definitions"]["error_kind"]["enum"]
    retryable = set(SCHEMA["definitions"]["retryable_kinds"]["enum"])
    assert set(ch.ERROR_KINDS) == set(enum)
    for kind, (retry, exit_code) in ch.ERROR_KINDS.items():
        assert retry == (kind in retryable)
        assert exit_code == (2 if retry else 3)


@pytest.mark.parametrize(
    ("code", "name", "branch", "retryable"),
    [(0, "answer", "answer", False), (3, "error-blocked", "error", False),
     (2, "error-retryable", "error", True)],
)
def test_goldens_parse(code, name, branch, retryable):
    parsed, why = ch.parse_response(code, golden(name), SCHEMA)
    assert why is None
    assert (parsed.branch, parsed.retryable) == (branch, retryable)


@pytest.mark.parametrize(
    ("code", "name", "why"),
    [
        (2, "answer", "exit code 2 for answer"),
        (0, "error-blocked", "exit code 0 for error"),
        (2, "error-blocked", "kind product-roots-undeclared requires code 3"),
        (3, "error-retryable", "kind product-sha-absent requires code 2"),
        (0, "not-applicable", "not_applicable not released in v1"),
        (1, "answer", "exit code 1 outside 0/2/3"),
    ],
)
def test_branch_and_exit_must_agree(code, name, why):
    parsed, got = ch.parse_response(code, golden(name), SCHEMA)
    assert parsed is None and why in got


def test_schema_is_required():
    parsed, why = ch.parse_response(0, golden("answer"), None)
    assert parsed is None and "schema" in why
```

- [ ] **Step 2: Run — fail**

Run: `uv run --frozen --group governance pytest tests/test_governance_criteria_check.py -q -k "kinds or goldens or agree or schema_is_required"`
Expected: FAIL — `ERROR_KINDS`/`Parsed` not defined.

- [ ] **Step 3: Implementation** (replaces the previous `parse_response`; delete old tests `test_parse_response_refusals`, `test_parse_response_schema_violation`, covered by new ones)

```python
from typing import Literal

# Producer design §3.2: kind determines retryable and exit code. Own
# table, not reading schema: we check exit code against kind ourselves.
ERROR_KINDS: dict[str, tuple[bool, int]] = {
    **dict.fromkeys(
        (
            "request-invalid", "owner-repo-mismatch", "product-sha-absent",
            "clone-failed", "environment-sync-failed", "unsupported-runtime",
            "collection-config-outside-checkout", "collection-failed", "timeout",
        ),
        (True, 2),
    ),
    **dict.fromkeys(
        (
            "lock-not-current", "environment-selection-invalid", "collection-error",
            "collection-mutated-checkout", "product-roots-undeclared",
            "product-roots-empty", "product-roots-invalid", "product-roots-no-python",
            "product-roots-overlap-tests", "definition-unresolved", "selector-absent",
            "distributed-execution",
        ),
        (False, 3),
    ),
}


@dataclass(frozen=True)
class Parsed:
    response: dict
    branch: Literal["answer", "error"]
    retryable: bool


def parse_response(
    code: int, stdout: str, schema: dict | None
) -> tuple[Parsed | None, str | None]:
    """First failure line §5.3: code, JSON, schema, branch vs exit code."""
    import json

    import jsonschema

    if code not in (0, 2, 3):
        return None, f"exit code {code} outside 0/2/3"
    if schema is None:
        return None, "response schema not vendored"
    if not stdout.strip():
        return None, "response is empty"
    try:
        resp = json.loads(stdout)
    except json.JSONDecodeError as exc:
        return None, f"response not JSON: {exc}"
    try:
        jsonschema.validate(resp, schema)
    except jsonschema.ValidationError as exc:
        return None, f"response does not match schema: {exc.message}"
    if "not_applicable" in resp:
        return None, "not_applicable not released in v1 (design §4)"
    if "error" in resp:
        if code == 0:
            return None, "exit code 0 for error"
        kind = resp["error"]["kind"]
        retry, want = ERROR_KINDS[kind]
        if code != want:
            return None, f"kind {kind} requires code {want}, got {code}"
        return Parsed(resp, "error", retry), None
    if code != 0:
        return None, f"exit code {code} for answer"
    return Parsed(resp, "answer", False), None
```

- [ ] **Step 4: Run — green**

Run: `uv run --frozen --group governance pytest tests/test_governance_criteria_check.py -q`
Expected: new tests PASS; old `validate_response` tests relying on the previous form are still green (rewritten in Task 6).

- [ ] **Step 5: Commit**

```bash
git add governance/criteria_check.py tests/test_governance_criteria_check.py
git commit -m "criteria_check: v1 error-kind table, response branch vs exit code (0/2/3)"
```

---

### Task 3: `criteria_product` — product config, roots, environment and `content_sha256` at `product_sha`

**Files:**
- Create: `governance/criteria_product.py`
- Test: `tests/test_governance_criteria_product.py`

**Interfaces:**
- Produces:
  - `class ProductError(ValueError)`;
  - `@dataclass(frozen=True) class Tree: repo: Path; sha: str` with methods `blob(path) -> bytes | None`, `entries() -> dict[str, tuple[str, str]]` (path → (mode, blob sha));
  - `read_declaration(tree: Tree) -> Declaration` where `Declaration(roots: tuple[str, ...], groups: tuple[str, ...] | None, extras: tuple[str, ...])` (normalized and sorted);
  - `resolve_roots(tree, roots) -> tuple[str, ...]` — tracked regular `.py` files under roots, sorted;
  - `content_sha256(tree, decl, lock_sha256, test_files, excluded_paths) -> str` per §6.1;
  - `function_body_lines(tree, files) -> dict[str, set[int]]`;
  - `tracked_py(tree) -> tuple[str, ...]` — all tracked regular `.py` at `product_sha` (token owner candidates regardless of the response inventory).

- [ ] **Step 1: Failing tests on a real git repo in a temporary directory**

```python
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from governance import criteria_product as cp


def _repo(tmp_path: Path, files: dict[str, str]) -> cp.Tree:
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    for cmd in (["init", "-q"], ["add", "-A"],
                ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(tmp_path), *cmd], check=True)
    sha = subprocess.run(["git", "-C", str(tmp_path), "rev-parse", "HEAD"],
                         capture_output=True, text=True, check=True).stdout.strip()
    return cp.Tree(tmp_path, sha)


CONFIG = "criteria:\n  product_roots: [pkg/, ./tool.py]\n  environment:\n    groups: [Gov_X]\n    extras: [cli]\n"


def test_declaration_is_normalised(tmp_path):
    tree = _repo(tmp_path, {"spec-runner.config.yaml": CONFIG, "pkg/a.py": "", "tool.py": ""})
    decl = cp.read_declaration(tree)
    assert decl.roots == ("pkg", "tool.py")
    assert decl.groups == ("gov-x",) and decl.extras == ("cli",)


def test_undeclared_groups_are_none_not_empty(tmp_path):
    tree = _repo(tmp_path, {"spec-runner.config.yaml": "criteria:\n  product_roots: [pkg]\n",
                            "pkg/a.py": ""})
    decl = cp.read_declaration(tree)
    assert decl.groups is None and decl.extras == ()


@pytest.mark.parametrize("roots", ["[/abs]", "[a/../b]", "[pkg, pkg/]", "[]"])
def test_bad_declarations_refused(tmp_path, roots):
    tree = _repo(tmp_path, {"spec-runner.config.yaml": f"criteria:\n  product_roots: {roots}\n",
                            "pkg/a.py": ""})
    with pytest.raises(cp.ProductError):
        cp.read_declaration(tree)


def test_resolve_roots_tracked_py_only(tmp_path):
    tree = _repo(tmp_path, {"spec-runner.config.yaml": CONFIG, "pkg/a.py": "", "pkg/b.txt": "",
                            "pkg/sub/c.py": "", "tool.py": ""})
    assert cp.resolve_roots(tree, ("pkg", "tool.py")) == ("pkg/a.py", "pkg/sub/c.py", "tool.py")


def test_content_sha256_matches_design_6_1(tmp_path):
    files = {"spec-runner.config.yaml": CONFIG, "pkg/a.py": "x = 1\n", "tool.py": "",
             "pyproject.toml": "[project]\nname='p'\n", "tests/test_a.py": "def test_a(): pass\n",
             "tests/skip/test_s.py": "def test_s(): pass\n"}
    tree = _repo(tmp_path, files)
    decl = cp.read_declaration(tree)
    got = cp.content_sha256(tree, decl, "c" * 64, ["tests/test_a.py"], ["tests/skip"])
    paths = sorted({"pkg/a.py", "tool.py", "tests/test_a.py", "pyproject.toml",
                    "tests/skip/test_s.py"}, key=lambda p: p.encode())
    obj = {"v": 1, "product_roots": ["pkg", "tool.py"], "lock": "c" * 64,
           "environment": {"groups": ["gov-x"], "extras": ["cli"]},
           "files": [[p, hashlib.sha256(files[p].encode()).hexdigest()] for p in paths]}
    want = hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True).encode("ascii")).hexdigest()
    assert got == want


def test_tracked_py_lists_every_regular_py(tmp_path):
    tree = _repo(tmp_path, {"pkg/a.py": "", "tests/skip/test_s.py": "", "notes.txt": ""})
    assert cp.tracked_py(tree) == ("pkg/a.py", "tests/skip/test_s.py")


def test_function_body_lines(tmp_path):
    src = "X = 1\n\ndef f():\n    a = 1\n    return a\n"
    tree = _repo(tmp_path, {"pkg/a.py": src})
    assert cp.function_body_lines(tree, ["pkg/a.py"]) == {"pkg/a.py": {4, 5}}
```

- [ ] **Step 2: Run — fail** (`ModuleNotFoundError: governance.criteria_product`).

Run: `uv run --frozen --group governance pytest tests/test_governance_criteria_product.py -q`

- [ ] **Step 3: Implementation**

```python
"""criteria_product — product bytes at product_sha (contract v1 §3.3, §3.4, §6.1).

devtools does not trust roots, environment and response digest at face value: reads
product config by the same rule as the producer, from git objects at
`product_sha`, and recalculates itself (devtools#491, spec-runner#623).
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import yaml

CONFIG_FILES = ("spec-runner.config.yaml", "spec/executor.config.yaml")
_NAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")


class ProductError(ValueError):
    """Product config at product_sha is unacceptable — response could not have been correct."""


@dataclass(frozen=True)
class Tree:
    repo: Path
    sha: str

    def _git(self, *args: str) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(["git", "-C", str(self.repo), *args],
                              capture_output=True, check=False)

    def blob(self, path: str) -> bytes | None:
        proc = self._git("show", f"{self.sha}:{path}")
        return proc.stdout if proc.returncode == 0 else None

    def entries(self) -> dict[str, tuple[str, str]]:
        proc = self._git("ls-tree", "-r", "-z", self.sha)
        if proc.returncode != 0:
            raise ProductError(f"ls-tree {self.sha[:12]}: {proc.stderr.decode().strip()}")
        out: dict[str, tuple[str, str]] = {}
        for raw in proc.stdout.split(b"\0"):
            if not raw:
                continue
            meta, _, rel = raw.partition(b"\t")
            mode, _kind, obj = meta.decode().split()
            out[rel.decode("utf-8", errors="surrogateescape")] = (mode, obj)
        return out


@dataclass(frozen=True)
class Declaration:
    roots: tuple[str, ...]
    groups: tuple[str, ...] | None
    extras: tuple[str, ...]


def _norm_name(raw: object) -> str:
    if not isinstance(raw, str) or not _NAME.match(raw):
        raise ProductError(f"group/extra name {raw!r} not per PEP 735/685")
    return re.sub(r"[-_.]+", "-", raw).lower()


def _names(raw: object, what: str) -> tuple[str, ...]:
    if not isinstance(raw, list):
        raise ProductError(f"criteria.environment.{what} — not a list")
    names = [_norm_name(n) for n in raw]
    if len(set(names)) != len(names):
        raise ProductError(f"criteria.environment.{what}: duplicate after normalization")
    return tuple(sorted(names))


def _norm_root(raw: object) -> str:
    if not isinstance(raw, str) or not raw or raw.startswith("/"):
        raise ProductError(f"product_root {raw!r}: empty or absolute path")
    parts = [p for p in raw.replace("\\", "/").split("/") if p not in ("", ".")]
    if not parts or ".." in parts:
        raise ProductError(f"product_root {raw!r}: outside repo")
    return "/".join(parts)


def read_declaration(tree: Tree) -> Declaration:
    for rel in CONFIG_FILES:
        raw = tree.blob(rel)
        if raw is not None:
            break
    else:
        raise ProductError("no spec-runner config at product_sha")
    data = yaml.safe_load(raw.decode("utf-8")) or {}
    data = data.get("executor", data) if isinstance(data, dict) else {}
    crit = data.get("criteria") if isinstance(data, dict) else None
    if not isinstance(crit, dict) or not isinstance(crit.get("product_roots"), list):
        raise ProductError("criteria.product_roots not declared")
    roots = [_norm_root(r) for r in crit["product_roots"]]
    if not roots:
        raise ProductError("criteria.product_roots is empty")
    if len(set(roots)) != len(roots):
        raise ProductError("criteria.product_roots: duplicate after normalization")
    env = crit.get("environment") or {}
    if not isinstance(env, dict):
        raise ProductError("criteria.environment — not a mapping")
    groups = _names(env["groups"], "groups") if "groups" in env else None
    extras = _names(env.get("extras", []), "extras")
    return Declaration(tuple(sorted(roots)), groups, extras)


def resolve_roots(tree: Tree, roots: tuple[str, ...]) -> tuple[str, ...]:
    entries = tree.entries()
    out: set[str] = set()
    for root in roots:
        hits = [p for p in entries if p == root or p.startswith(root + "/")]
        if not hits:
            raise ProductError(f"product_root {root!r} not present at product_sha")
        for p in hits:
            mode = entries[p][0]
            if mode == "120000":
                raise ProductError(f"product_root {root!r}: symlink {p}")
            if mode.startswith("100") and p.endswith(".py"):
                out.add(p)
    return tuple(sorted(out))


def _under(entries: dict[str, tuple[str, str]], path: str) -> set[str]:
    return {p for p in entries
            if (p == path or p.startswith(path.rstrip("/") + "/")) and p.endswith(".py")}


def content_sha256(
    tree: Tree,
    decl: Declaration,
    lock_sha256: str,
    test_files: list[str],
    excluded_paths: list[str],
) -> str:
    """§6.1: files = roots ∪ test_files ∪ pyproject.toml ∪ .py under skipped/ignored."""
    entries = tree.entries()
    files = set(resolve_roots(tree, decl.roots)) | set(test_files) | {"pyproject.toml"}
    for path in excluded_paths:
        files |= _under(entries, path)
    rows = []
    for path in sorted(files, key=lambda p: p.encode()):
        data = tree.blob(path)
        if data is None:
            raise ProductError(f"{path} not present at product_sha")
        rows.append([path, hashlib.sha256(data).hexdigest()])
    obj = {
        "v": 1,
        "product_roots": list(decl.roots),
        "lock": lock_sha256,
        "environment": {
            "groups": list(decl.groups) if decl.groups is not None else None,
            "extras": list(decl.extras),
        },
        "files": rows,
    }
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def tracked_py(tree: Tree) -> tuple[str, ...]:
    """All tracked regular .py files — we search for token owners in them, not in
    test_files of response: an excluded or collection-invisible file is also an owner."""
    return tuple(sorted(p for p, (mode, _) in tree.entries().items()
                        if mode.startswith("100") and p.endswith(".py")))


def function_body_lines(tree: Tree, files: list[str]) -> dict[str, set[int]]:
    """Product function/method body lines (G0 rev 8) from bytes at product_sha."""
    out: dict[str, set[int]] = {}
    for path in files:
        data = tree.blob(path)
        if data is None:
            continue
        try:
            parsed = ast.parse(data)
        except SyntaxError:
            out[path] = set()
            continue
        lines: set[int] = set()
        for node in ast.walk(parsed):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
                lines.update(range(node.body[0].lineno, (node.end_lineno or 0) + 1))
        out[path] = lines
    return out
```

- [ ] **Step 4: Run — green**

Run: `uv run --frozen --group governance pytest tests/test_governance_criteria_product.py -q`
Expected: PASS. Then `uv run --frozen --group=selfcheck ruff check governance/criteria_product.py` — clean; `pyrefly check governance/criteria_product.py` — 0 errors.

- [ ] **Step 5: Commit**

```bash
git add governance/criteria_product.py tests/test_governance_criteria_product.py
git commit -m "criteria_product: product config, roots, environment, content_sha256 at product_sha"
```

---

### Task 4: Status recomputation §3.7 by runs

**Files:**
- Modify: `governance/criteria_check.py` (new `run_outcome`, `selector_status`, `beh_status`)
- Test: `tests/test_governance_criteria_check.py`

**Interfaces:**
- Consumes: `function_lines: dict[str, set[int]]` (Task 3 `function_body_lines`).
- Produces:
  - `run_outcome(phases: dict[str, str]) -> str` — `passed|failed|skipped`;
  - `selector_status(sel: dict, function_lines) -> tuple[str, str | None]`;
  - `beh_status(selector_results: list[tuple[str, str | None]]) -> tuple[str, str | None]`.

- [ ] **Step 1: Failing tests**

```python
from governance import criteria_check as ch

LINES = {"pkg/mod.py": {3, 4}}


def run(**over):
    base = {"result": "complete", "collected": ["t::a"],
            "phases": {"setup": "passed", "call": "passed", "teardown": "passed"},
            "outcome": "passed", "product_lines": [{"file": "pkg/mod.py", "lines": [3, 4]}],
            "product_line_count": 2, "process_operations": []}
    return {**base, **over}


def sel(*runs):
    return {"node_id": "t::a", "runs": list(runs)}


@pytest.mark.parametrize(("phases", "want"), [
    ({"setup": "passed", "call": "passed", "teardown": "passed"}, "passed"),
    ({"setup": "passed", "call": "passed", "teardown": "failed"}, "failed"),
    ({"setup": "passed", "call": "passed", "teardown": "skipped"}, "skipped"),
    ({"setup": "skipped", "call": "not-reached", "teardown": "passed"}, "skipped"),
])
def test_run_outcome_over_three_phases(phases, want):
    assert ch.run_outcome(phases) == want


def test_both_runs_traced():
    assert ch.selector_status(sel(run(), run()), LINES) == ("traced", None)


def test_empty_second_run_is_not_traced():
    empty = run(product_lines=[], product_line_count=0)
    assert ch.selector_status(sel(run(), empty), LINES) == ("unconfirmed", "no-product-execution")


def test_lines_outside_function_bodies_do_not_qualify():
    header = run(product_lines=[{"file": "pkg/mod.py", "lines": [1]}], product_line_count=1)
    assert ch.selector_status(sel(header, header), LINES)[1] == "no-product-execution"


def test_subprocess_only():
    child = run(product_lines=[], product_line_count=0, process_operations=["subprocess.Popen"])
    assert ch.selector_status(sel(child, child), LINES) == ("unconfirmed", "subprocess-only")


def test_error_run_wins():
    err = {"result": "error", "reason": "io", "detail": "x"}
    assert ch.selector_status(sel(run(), err), LINES) == ("error", "io")


def test_nondeterministic_vs_not_passed():
    failed = run(phases={"setup": "passed", "call": "failed", "teardown": "passed"}, outcome="failed")
    assert ch.selector_status(sel(run(), failed), LINES) == ("unconfirmed", "nondeterministic")
    assert ch.selector_status(sel(failed, failed), LINES) == ("unconfirmed", "not-passed")


def test_teardown_skipped_never_traced():
    t = run(phases={"setup": "passed", "call": "passed", "teardown": "skipped"}, outcome="skipped")
    assert ch.selector_status(sel(t, t), LINES) == ("unconfirmed", "not-passed")


def test_beh_precedence():
    assert ch.beh_status([]) == ("unconfirmed", "no-test")
    assert ch.beh_status([("traced", None), ("traced", None)]) == ("traced", None)
    assert ch.beh_status([("traced", None), ("error", "io")]) == ("error", "io")
    assert ch.beh_status([("unconfirmed", "subprocess-only"),
                          ("unconfirmed", "not-passed")]) == ("unconfirmed", "not-passed")
```

- [ ] **Step 2: Run — fail** (`AttributeError: run_outcome`).

- [ ] **Step 3: Implementation**

```python
_PRECEDENCE = ("not-passed", "nondeterministic", "no-product-execution", "subprocess-only")


def run_outcome(phases: dict[str, str]) -> str:
    """§3.7: passed — only if all three phases passed."""
    values = [phases["setup"], phases["call"], phases["teardown"]]
    if all(v == "passed" for v in values):
        return "passed"
    return "failed" if "failed" in values else "skipped"


def _qualifying(run: dict, function_lines: dict[str, set[int]]) -> int:
    return sum(
        1
        for block in run["product_lines"]
        for line in block["lines"]
        if line in function_lines.get(block["file"], set())
    )


def selector_status(sel: dict, function_lines: dict[str, set[int]]) -> tuple[str, str | None]:
    """§3.7 in order; both runs must pass each check."""
    runs = sel["runs"]
    for r in runs:
        if r["result"] == "error":
            return "error", r["reason"]
    outcomes = [run_outcome(r["phases"]) for r in runs]
    if any(o != "passed" for o in outcomes):
        same = runs[0]["phases"] == runs[1]["phases"]
        return "unconfirmed", "not-passed" if same else "nondeterministic"
    for r in runs:
        if _qualifying(r, function_lines) == 0:
            return "unconfirmed", (
                "subprocess-only" if r["process_operations"] else "no-product-execution"
            )
    return "traced", None


def beh_status(results: list[tuple[str, str | None]]) -> tuple[str, str | None]:
    if not results:
        return "unconfirmed", "no-test"
    if all(s == "traced" for s, _ in results):
        return "traced", None
    errors = [r for s, r in results if s == "error"]
    if errors:
        return "error", errors[0]
    reasons = {r for s, r in results if s == "unconfirmed"}
    return "unconfirmed", next(p for p in _PRECEDENCE if p in reasons)
```

- [ ] **Step 4: Run — green.**

Run: `uv run --frozen --group governance pytest tests/test_governance_criteria_check.py -q`

- [ ] **Step 5: Commit**

```bash
git add governance/criteria_check.py tests/test_governance_criteria_check.py
git commit -m "criteria_check: recompute run/selector/BEH status per §3.7 (both runs, three phases)"
```

---

### Task 5: Completeness by `node_id` and excluded token owners

**Files:**
- Modify: `governance/criteria_check.py` (new `owners`, `completeness_findings`, `blocked_owner_behs`)
- Test: `tests/test_governance_criteria_check.py`

**Interfaces:**
- Consumes: `criteria_tokens.owned_definitions(source) -> list[OwnedDefinition(qualname, line, tokens)]`.
- Produces:
  - `owners(test_sources: dict[str, str], code: str, beh_ids: list[str]) -> dict[str, set[tuple[str, str, int]]]` — BEH → {(file, qualname, line)};
  - `completeness_findings(response: dict, owners_map) -> list[str]` — completeness failures (executed as step failures);
  - `excluded_owner_behs(response: dict, owners_map) -> dict[str, str]` — BEH → reason «owner outside collection» (such BEH cannot be `traced`).

- [ ] **Step 1: Failing tests**

```python
SRC = "def test_a():\n    # ENC:BEH-01\n    assert 1\n"


def answer(test_items, beh_selectors, excluded=()):
    return {"test_items": test_items, "collection_excluded": list(excluded),
            "beh": [{"id": "ENC:BEH-01", "status": "traced", "selectors": beh_selectors}]}


def item(node, line=1, file="tests/test_a.py", qn="test_a"):
    return {"node_id": node, "definition": {"file": file, "qualname": qn, "line": line}}


def test_owners_by_file_qualname_line():
    assert ch.owners({"tests/test_a.py": SRC}, "ENC", ["BEH-01"]) == {
        "BEH-01": {("tests/test_a.py", "test_a", 1)}}


def test_lost_parametrized_node_id_refused():
    o = ch.owners({"tests/test_a.py": SRC}, "ENC", ["BEH-01"])
    items = [item("tests/test_a.py::test_a[1]"), item("tests/test_a.py::test_a[2]")]
    resp = answer(items, [item("tests/test_a.py::test_a[1]")])
    assert any("test_a[2]" in f for f in ch.completeness_findings(resp, o))


def test_selector_definition_must_equal_test_item():
    o = ch.owners({"tests/test_a.py": SRC}, "ENC", ["BEH-01"])
    resp = answer([item("tests/test_a.py::test_a")], [item("tests/test_a.py::test_a", line=9)])
    assert ch.completeness_findings(resp, o)


def test_definition_from_other_branch_is_not_owner():
    """Parser (§1.4, 'last definition wins') gives token def from
    `else` (line 6); pytest at runtime collected def from `if` (line 3) —
    owner not collected, BEH not traced."""
    src = ("import sys\nif sys.version_info >= (3,):\n    def test_a():\n        assert 1\n"
           "else:\n    def test_a():\n        # ENC:BEH-01\n        assert 1\n")
    o = ch.owners({"tests/test_a.py": src}, "ENC", ["BEH-01"])
    assert o == {"BEH-01": {("tests/test_a.py", "test_a", 6)}}
    resp = answer([item("tests/test_a.py::test_a", line=3)], [])
    assert "BEH-01" in ch.excluded_owner_behs(resp, o)
    assert ch.completeness_findings(resp, o) == []


@pytest.mark.parametrize("excluded", [
    {"how": "skipped", "path": "tests/test_a.py", "reason": "importorskip"},
    {"how": "ignored", "path": "tests"},
    {"how": "deselected", "node_id": "tests/test_a.py::test_a",
     "definition": {"file": "tests/test_a.py", "qualname": "test_a", "line": 1}},
])
def test_excluded_owner_blocks_traced(excluded):
    o = ch.owners({"tests/test_a.py": SRC}, "ENC", ["BEH-01"])
    resp = answer([], [], [excluded])
    assert "BEH-01" in ch.excluded_owner_behs(resp, o)


def test_partially_deselected_parametrized_blocks_traced():
    """One parameter collected, another deselected — definition has the same
    (file, qualname, line); collected neighbor does not hide the exclusion."""
    o = ch.owners({"tests/test_a.py": SRC}, "ENC", ["BEH-01"])
    dropped = {"how": "deselected", "node_id": "tests/test_a.py::test_a[2]",
               "definition": {"file": "tests/test_a.py", "qualname": "test_a", "line": 1}}
    resp = answer([item("tests/test_a.py::test_a[1]")], [item("tests/test_a.py::test_a[1]")],
                  [dropped])
    assert "BEH-01" in ch.excluded_owner_behs(resp, o)


def test_owner_outside_testpaths_blocks_traced():
    o = ch.owners({"tests/test_a.py": SRC}, "ENC", ["BEH-01"])
    assert "BEH-01" in ch.excluded_owner_behs(answer([], []), o)
```

- [ ] **Step 2: Run — fail.**

- [ ] **Step 3: Implementation**

```python
def owners(
    test_sources: dict[str, str], code: str, beh_ids: list[str]
) -> dict[str, set[tuple[str, str, int]]]:
    """BEH → token-owner definitions per devtools parser (§1.4)."""
    out: dict[str, set[tuple[str, str, int]]] = {b: set() for b in beh_ids}
    for path, src in test_sources.items():
        for d in ct.owned_definitions(src):
            for b in beh_ids:
                if f"{code}:{b}" in d.tokens:
                    out[b].add((path, d.qualname, d.line))
    return out


def _def(entry: dict) -> tuple[str, str, int]:
    d = entry["definition"]
    return d["file"], d["qualname"], d["line"]


def completeness_findings(
    response: dict, owners_map: dict[str, set[tuple[str, str, int]]]
) -> list[str]:
    """B.6: BEH selectors = all node_id from test_items whose definition owns
    the token; selector definition = definition of its node_id in test_items."""
    items = {i["node_id"]: _def(i) for i in response["test_items"]}
    out: list[str] = []
    for b in response["beh"]:
        bid = b["id"].split(":", 1)[1]
        want = {n for n, d in items.items() if d in owners_map.get(bid, set())}
        got = {s["node_id"] for s in b["selectors"]}
        for n in sorted(want - got):
            out.append(f"{bid}: missing selector {n} (token owner collected)")
        for n in sorted(got - want):
            out.append(f"{bid}: extra selector {n}")
        for s in b["selectors"]:
            if s["node_id"] in items and _def(s) != items[s["node_id"]]:
                out.append(f"{bid}: selector definition {s['node_id']} ≠ test_items")
    return out


def _covers(path: str, file: str) -> bool:
    return file == path or file.startswith(path.rstrip("/") + "/")


def excluded_owner_behs(
    response: dict, owners_map: dict[str, set[tuple[str, str, int]]]
) -> dict[str, str]:
    """spec-runner#623 p.4: token owner excluded from collection or outside
    test_items (outside testpaths) — BEH does not get traced."""
    collected = {_def(i) for i in response["test_items"]}
    excluded = response["collection_excluded"]
    out: dict[str, str] = {}
    for bid, defs in owners_map.items():
        for d in sorted(defs):
            # explicit exclusions — BEFORE checking 'collected': a deselected parameter
            # is not hidden behind a collected neighbor with the same definition
            why = None
            for e in excluded:
                if e["how"] in ("skipped", "ignored") and _covers(e["path"], d[0]):
                    why = f"owner in excluded ({e['how']}) {e['path']}"
                elif e["how"] == "deselected" and e["definition"] and _def(e) == d:
                    why = f"owner's test deselected ({e['node_id']})"
                if why:
                    break
            if why is None and d not in collected:
                why = "owner not collected (outside test_items and collection_excluded)"
            if why is not None:
                out[bid] = f"{d[0]}::{d[1]}@{d[2]}: {why}"
                break
    return out
```

- [ ] **Step 4: Run — green.**

- [ ] **Step 5: Commit**

```bash
git add governance/criteria_check.py tests/test_governance_criteria_check.py
git commit -m "criteria_check: node_id completeness and excluded token owners (B.6, #623 p.4)"
```

---

### Task 6: `validate_answer` — full response verification

**Files:**
- Modify: `governance/criteria_check.py` — new `validate_answer`; delete `validate_response`, `roots_findings`, `_traced_selector_findings`, `expected_definitions`, `_ECHO`, `_LEVEL` and their tests (their checks moved to Tasks 3–5)
- Test: `tests/test_governance_criteria_check.py`

**Interfaces:**
- Consumes: Task 3 (`Declaration`, `resolve_roots`, `content_sha256` — computed values are passed as arguments), Task 4, Task 5.
- Produces:
  - `@dataclass(frozen=True) class Checked: problems: list[str]; beh_status: dict[str, str]; notes: dict[str, str]`;
  - `validate_answer(request, response, *, declared_roots, resolved_files, groups, extras, lock_sha, content_sha, function_lines, owners_map, installed) -> Checked`.

- [ ] **Step 1: Failing tests against the `answer.json` reference**

```python
def golden_answer():
    return json.loads(golden("answer"))


def ok_args(resp):
    return dict(
        declared_roots=("pkg",), resolved_files=("pkg/__init__.py", "pkg/mod.py"),
        groups=None, extras=(), lock_sha="c" * 64, content_sha="d" * 64,
        function_lines={"pkg/mod.py": {3, 4}},
        owners_map={"BEH-01": {("tests/test_mod.py", "test_run", 4)}, "BEH-02": set()},
        installed="4.5.0",
    )


def test_golden_answer_is_valid():
    resp = golden_answer()
    got = ch.validate_answer(resp["request"], resp, **ok_args(resp))
    assert got.problems == []
    assert got.beh_status == {"BEH-01": "traced", "BEH-02": "unconfirmed"}


@pytest.mark.parametrize(("mutate", "why"), [
    (lambda r, a: r["request"].update(code="XYZ"), "echo request"),
    (lambda r, a: a.update(declared_roots=("other",)), "product_roots.declared"),
    (lambda r, a: a.update(resolved_files=("pkg/mod.py",)), "product_roots.files"),
    (lambda r, a: a.update(groups=("test",)), "environment.groups"),
    (lambda r, a: a.update(lock_sha="e" * 64), "lock_sha256"),
    (lambda r, a: a.update(content_sha="e" * 64), "content_sha256"),
    (lambda r, a: a.update(installed="4.4.0"), "spec_runner_version"),
    (lambda r, a: r["beh"][0]["selectors"][0]["runs"][1].update(outcome="failed"), "outcome"),
    (lambda r, a: r["beh"][0].update(status="unconfirmed", reason="not-passed"), "status"),
    (lambda r, a: r["beh"][0]["selectors"][0]["runs"][0].update(product_line_count=5), "product_line_count"),
])
def test_answer_refusals(mutate, why):
    resp = golden_answer()
    args = ok_args(resp)
    mutate(resp, args)
    got = ch.validate_answer(ok_request(), resp, **args)
    assert any(why in p for p in got.problems), got.problems


def ok_request():
    return golden_answer()["request"]


@pytest.mark.parametrize(("run_idx", "collected"), [
    (0, []), (1, []), (0, ["tests/test_mod.py::test_other"]),
    (1, ["tests/test_mod.py::test_run", "tests/test_mod.py::test_other"]),
])
def test_run_must_collect_exactly_its_selector(run_idx, collected):
    resp = golden_answer()
    resp["beh"][0]["selectors"][0]["runs"][run_idx]["collected"] = collected
    got = ch.validate_answer(ok_request(), resp, **ok_args(resp))
    assert any("collected" in p for p in got.problems), got.problems


def test_product_overlapping_tests_is_refused():
    resp = golden_answer()
    args = ok_args(resp)
    args["resolved_files"] = ("pkg/__init__.py", "pkg/mod.py", "tests/test_mod.py")
    resp["product_roots"]["files"] = list(args["resolved_files"])
    got = ch.validate_answer(ok_request(), resp, **args)
    assert any("overlaps with tests" in p for p in got.problems)


def test_excluded_owner_downgrades_traced():
    resp = golden_answer()
    args = ok_args(resp)
    args["owners_map"]["BEH-01"].add(("tests/test_mod.py", "test_gone", 9))
    got = ch.validate_answer(ok_request(), resp, **args)
    assert got.problems == [] and got.beh_status["BEH-01"] == "unconfirmed"
    assert "BEH-01" in got.notes
```

- [ ] **Step 2: Run — fail.**

- [ ] **Step 3: Implementation**

```python
@dataclass(frozen=True)
class Checked:
    problems: list[str]
    beh_status: dict[str, str]
    notes: dict[str, str] = field(default_factory=dict)


def validate_answer(
    request: dict,
    response: dict,
    *,
    declared_roots: tuple[str, ...],
    resolved_files: tuple[str, ...],
    groups: tuple[str, ...] | None,
    extras: tuple[str, ...],
    lock_sha: str,
    content_sha: str,
    function_lines: dict[str, set[int]],
    owners_map: dict[str, set[tuple[str, str, int]]],
    installed: str | None,
) -> Checked:
    """§5.3: answer-verdict verified against devtools bytes; statuses are own."""
    out: list[str] = []
    if response["request"] != request:
        out.append("echo request did not match request")
    if response["spec_runner_version"] != installed:
        out.append(f"spec_runner_version {response['spec_runner_version']} ≠ {installed}")
    roots, env = response["product_roots"], response["environment"]
    if tuple(roots["declared"]) != declared_roots:
        out.append("product_roots.declared ≠ declaration at product_sha")
    if tuple(roots["files"]) != resolved_files:
        out.append("product_roots.files ≠ root expansion at product_sha")
    want_groups = list(groups) if groups is not None else None
    if env["groups"] != want_groups or env["extras"] != list(extras):
        out.append("environment.groups/extras ≠ product config")
    if env["lock_sha256"] != lock_sha:
        out.append("lock_sha256 ≠ uv.lock at product_sha")
    if response["content_sha256"] != content_sha:
        out.append("content_sha256 ≠ §6.1 recalculation")
    want = sorted(c["id"] for c in request["test_criteria"])
    got = sorted(b["id"] for b in response["beh"])
    if got != want:
        return Checked([*out, f"BEH set {got} ≠ request {want}"], {})
    tests_side = set(response["test_files"]) | {i["definition"]["file"] for i in response["test_items"]}
    overlap = sorted(set(resolved_files) & tests_side)
    if overlap:  # §3.4 product-roots-overlap-tests: test execution ≠ product execution
        out.append(f"product overlaps with tests: {overlap}")
    out += completeness_findings(response, owners_map)
    status: dict[str, str] = {}
    for b in response["beh"]:
        bid = b["id"].split(":", 1)[1]
        results = []
        for s in b["selectors"]:
            for i, r in enumerate(s["runs"]):
                if r["result"] != "complete":
                    continue
                if r["collected"] != [s["node_id"]]:
                    out.append(
                        f"{bid}: run {i + 1} collected {r['collected']} instead of [{s['node_id']}]"
                    )
                if run_outcome(r["phases"]) != r["outcome"]:
                    out.append(f"{bid}: run {i + 1} outcome ≠ phases ({s['node_id']})")
                if sum(len(p["lines"]) for p in r["product_lines"]) != r["product_line_count"]:
                    out.append(f"{bid}: product_line_count ≠ lines ({s['node_id']})")
            mine = selector_status(s, function_lines)
            if mine != (s["status"], s.get("reason")):
                out.append(f"{bid}: selector status {s['node_id']} ≠ recalculation {mine}")
            results.append(mine)
        mine_beh = beh_status(results)
        if mine_beh != (b["status"], b.get("reason")):
            out.append(f"{bid}: BEH status ≠ recalculation {mine_beh}")
        status[bid] = mine_beh[0]
    notes = excluded_owner_behs(response, owners_map)
    for bid in notes:
        if status.get(bid) == "traced":
            status[bid] = "unconfirmed"
    return Checked(out, status, notes)
```

- [ ] **Step 4: Run the entire test file** — new tests green, removed old-form checks are gone; `test_orphan_*`, `test_must_*`, `test_graph_errors_block` (function `outcome`) untouched and green.

Run: `uv run --frozen --group governance pytest tests/test_governance_criteria_check.py -q`

- [ ] **Step 5: Commit**

```bash
git add governance/criteria_check.py tests/test_governance_criteria_check.py
git commit -m "criteria_check: validate_answer against v1 — echo, roots, env, lock, content, own statuses"
```

---

### Task 7: `criteria_close` — request, 0/2/3 branching, G6 key from response

**Files:**
- Modify: `governance/criteria_close.py` (`_measure`; delete `_py_files`, `_content_sha`, `_is_test_file`, `_function_lines`, `_key` if no longer used)
- Test: `tests/test_governance_criteria_close.py`

**Interfaces:**
- Consumes: Task 2 `parse_response`/`Parsed`/`ERROR_KINDS`; Task 3 `Tree`, `read_declaration`, `resolve_roots`, `content_sha256`, `function_body_lines`, `ProductError`; Task 5 `owners`; Task 6 `validate_answer`/`Checked`.
- Produces: `_measure` behavior:
  - request with `owner_repo = state.repo_slug`;
  - exit 2 (`Parsed.retryable`) → print kind and `detail`, return 2, **key is not written**;
  - exit 3 → `blocked` closure with error kind, key `_tree_key` (as before);
  - answer → `validate_answer`; failure → 2; otherwise `outcome(graph, checked.beh_status)`, `notes` lines — into `report_rows`; key `f"{bundle_pin}:v1:{content_sha256}"` (C.4: from response);
  - G6 pre-check: for the stored input of the previous response (`decl`, `test_files`, `excluded_paths`, `lock`) recompute `content_sha256` on the new `product_sha`; matches the measured key → 6 without calling spec-runner.

- [ ] **Step 1: Failing tests** (to existing fixtures `test_governance_criteria_close.py`: `_env`, `_ops`, `_response`; rewrite `_response` to v1 format based on the `answer.json` reference with substitution of real `product_sha`, `bundle_pin`, roots and digest computed by `criteria_product`)

```python
def test_request_carries_owner_slug(tmp_path, monkeypatch):
    _, target, pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    cc.run("run-1", ops)
    sent = json.loads((cc.STATE_ROOT / "run-1" / "request.json").read_text())
    assert sent["owner_repo"] == "owner/alpha"


def test_retryable_error_is_step_failure_without_key(tmp_path, monkeypatch):
    _, target, pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    err = {"protocol": 1, "spec_runner_version": "4.5.0", "request": _request(target, pin),
           "error": {"kind": "clone-failed", "retryable": True, "detail": "x"}}
    assert cc.run("run-1", _ops((2, json.dumps(err)))) == 2
    assert cc._load("run-1")["measured"] == {}
    assert cc.run("run-1", _ops((2, json.dumps(err)))) == 2  # retry does not hit G6


def test_blocking_error_publishes_blocked(tmp_path, monkeypatch):
    _, target, pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    err = {"protocol": 1, "spec_runner_version": "4.5.0", "request": _request(target, pin),
           "error": {"kind": "lock-not-current", "retryable": False, "detail": "stale"}}
    assert cc.run("run-1", _ops((3, json.dumps(err)))) == 0
    meta, _ = split_frontmatter(_closure_on_origin(target, _ops()))
    assert meta["closure"] == "blocked"


def test_exit_code_contradicting_kind_is_refused(tmp_path, monkeypatch):
    _, target, pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    err = {"protocol": 1, "spec_runner_version": "4.5.0", "request": _request(target, pin),
           "error": {"kind": "lock-not-current", "retryable": False, "detail": "stale"}}
    assert cc.run("run-1", _ops((2, json.dumps(err)))) == 2


def test_owner_missing_from_test_files_blocks_through_close(tmp_path, monkeypatch):
    """Integration gap 1: BEH-01 traced via tests/test_a.py, but second
    token owner is in tests/extra/test_b.py which is not in
    test_files or test_items (outside testpaths) — closure blocked (Must)."""
    _, target, pin = _env(tmp_path, monkeypatch,
                          extra={"tests/extra/test_b.py": "def test_b():\n    # ENC:BEH-01\n    assert 1\n"})
    _oracle_on(monkeypatch)
    assert cc.run("run-1", _ops((0, json.dumps(_response(target, pin))))) == 0
    meta, _ = split_frontmatter(_closure_on_origin(target, _ops()))
    assert meta["closure"] == "blocked"


def test_same_content_second_measure_is_g6(tmp_path, monkeypatch):
    _, target, pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    assert cc.run("run-1", ops) == 0
    calls = sum(c[0] == "criteria_verify" for c in ops.calls)
    assert cc.run("run-1", ops) == 6
    assert sum(c[0] == "criteria_verify" for c in ops.calls) == calls  # G6 without call
```

Request helper — the same as the one `_measure` builds, so the echo matches:

```python
def _request(target, pin):
    state = run_state.load("run-1")
    return {"protocol": 1, "owner_repo": state.repo_slug, "workstream": state.ws_id,
            "code": "ENC", "bundle_pin": pin,
            "product_sha": pin,  # in _env fixture product_sha == pin
            "test_criteria": [{"id": "ENC:BEH-01", "verify_task": False}]}
```

(`_env` receives parameter `extra: dict[str, str] | None` — additional target repo files before the `product_sha` commit. Update existing `_oracle_on`: `task_bridge.spec_runner_version` → `"4.5.0"` — the reference has `spec_runner_version: "4.5.0"`, and `validate_answer` checks it against the installed version; `read_min_version` → `MinVersion("4.5.0")`. Rewrite `_response` to v1: take `answer.json`, substitute `request = _request(target, pin)`, the fixture's `pkg` roots, `lock_sha256` from the fixture's `uv.lock` and `content_sha256` computed by `criteria_product.content_sha256` on `Tree(target, pin)`.)

- [ ] **Step 2: Run — fail.**

Run: `uv run --frozen --group governance pytest tests/test_governance_criteria_close.py -q`

- [ ] **Step 3: Implementation** — the core of the new `_measure` after building `request` (with `"owner_repo": state.repo_slug`):

```python
    code, out = ops.criteria_verify(state.target_dir, str(req_path))
    parsed, why = criteria_check.parse_response(code, out, _schema())
    if parsed is None:
        print(f"criteria-close: step failure — {why}")
        return 2
    resp = parsed.response
    if parsed.branch == "error" and parsed.retryable:
        e = resp["error"]
        print(f"criteria-close: retryable spec-runner failure — {e['kind']}: {e['detail']}")
        return 2  # key not written: retry is not a second measurement (C.4)
    if parsed.branch == "error":
        result: object = criteria_check.Outcome(
            "blocked", {}, {}, [f"response error: {resp['error']['kind']}: {resp['error']['detail']}"], []
        )
        closure, key, roots = "blocked", _tree_key(bundle_pin, root, product_sha), None
    else:
        tree = criteria_product.Tree(root, product_sha)
        try:
            decl = criteria_product.read_declaration(tree)
            files = criteria_product.resolve_roots(tree, decl.roots)
            lock = tree.blob("uv.lock")
            excluded = [e["path"] for e in resp["collection_excluded"] if e["how"] != "deselected"]
            lock_sha = hashlib.sha256(lock).hexdigest() if lock is not None else ""
            content = criteria_product.content_sha256(
                tree, decl, lock_sha, resp["test_files"], excluded
            )
        except criteria_product.ProductError as exc:
            print(f"criteria-close: spec-runner response rejected — {exc}")
            return 2
        # owners — over all tracked .py outside product, not from response inventory:
        # skipped/ignored/outside testpaths files are not in test_files
        sources = {
            p: (tree.blob(p) or b"").decode("utf-8", errors="replace")
            for p in criteria_product.tracked_py(tree) if p not in files
        }
        checked = criteria_check.validate_answer(
            request, resp,
            declared_roots=decl.roots, resolved_files=files,
            groups=decl.groups, extras=decl.extras,
            lock_sha=lock_sha, content_sha=content,
            function_lines=criteria_product.function_body_lines(tree, list(files)),
            owners_map=criteria_check.owners(sources, charter.code, tests),
            installed=installed,
        )
        if checked.problems:
            print("criteria-close: spec-runner response rejected:\n  " + "\n  ".join(checked.problems))
            return 2
        result = criteria_check.outcome(graph, checked.beh_status)
        result.report_rows.extend(f"{b}: {n}" for b, n in sorted(checked.notes.items()))
        closure, key, roots = result.closure, f"{bundle_pin}:v1:{content}", list(decl.roots)
        data = _load(run_id)
        data["inputs"] = {"test_files": resp["test_files"], "excluded": excluded}
        _save(run_id, data)
```

G6 pre-check (replaces `_key(...)` candidates before the call):

```python
    cands = [_tree_key(bundle_pin, root, product_sha)]
    inputs = _load(run_id).get("inputs")
    if inputs:
        tree = criteria_product.Tree(root, product_sha)
        try:
            decl = criteria_product.read_declaration(tree)
            lock = tree.blob("uv.lock")
            lock_sha = hashlib.sha256(lock).hexdigest() if lock is not None else ""
            cands.insert(0, f"{bundle_pin}:v1:" + criteria_product.content_sha256(
                tree, decl, lock_sha, inputs["test_files"], inputs["excluded"]))
        except criteria_product.ProductError:
            pass  # previous response input not applicable — measure again
```

The rest (`render_closure`, `_known`, `_publish`, writing `measured`) — unchanged; `render_closure(..., product_roots=roots)`.

- [ ] **Step 4: Run the file and the full suite**

Run: `uv run --frozen --group governance pytest tests/test_governance_criteria_close.py tests/test_governance_criteria_check.py tests/test_governance_criteria_product.py tests/test_governance_criteria_contract.py -q`
Expected: PASS.

Run (both CI modes): `uv run --frozen pytest -q` and `GOVERNANCE_REQUIRED=1 uv run --frozen --group governance pytest -q`
Expected: green; `ruff check .`, `ruff format --check .`, `pyrefly check governance/criteria_*.py` — clean.

- [ ] **Step 5: Commit**

```bash
git add governance/criteria_close.py tests/test_governance_criteria_close.py
git commit -m "criteria_close: v1 request slug, exit 0/2/3 branches, G6 key by answer (C.4)"
```

---

### Task 8: Spec, TODO and README — state after the slice

**Files:**
- Modify: `docs/superpowers/specs/2026-09-28-bundle-criteria-oracle-design.md` (§3.1 G6 — boundary C.3), `TODO.md` (item `@id:criteria-closure-v1-signoff`), `contracts/criteria-closure/v1/README.md`

- [ ] **Step 0 (C.3):** add a named boundary to spec §3.1 (G6): «Non-`.py` test data (JSON fixtures etc.) are not included in `content_sha256` (contract v1 §6.1): modifying such a file does not change the key and does not buy a remeasure; the flip side — a test whose outcome is decided by such data is measured against a key without them. The G6 key before measurement is built by devtools itself from the previous response input (C.4); an error response — key by the `product_sha` tree (`*.py` + measurement configs, #523).»

- [ ] **Step 1:** in `TODO.md` mark item `criteria-closure-v1-signoff` `[x]` with result «consumer aligned with v1 schemas @ 3a1b9aa (B2a); oracle `pending` until release with `verify --criteria`», remove `@blocked_by:spec-runner#623` (closed), keep `@blocked_by:spec-runner#603` only on the live acceptance item `bundle-oracle-slice1`; add item «set `MIN_SPEC_RUNNER_VERSION` and re-vendor the producer's `min-spec-runner.env` with B2b release» with `@blocked_by:spec-runner#603`.
- [ ] **Step 2:** `uv run --frozen python check-plan-fields.py` (or `make plan-check`) — no new errors.
- [ ] **Step 3: Commit**

```bash
git add TODO.md contracts/criteria-closure/v1/README.md docs/superpowers/specs/2026-09-28-bundle-criteria-oracle-design.md
git commit -m "todo: criteria-closure v1 consumer done; oracle pending until spec-runner verify --criteria"
```
