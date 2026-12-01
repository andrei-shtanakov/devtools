# Arch-Evidence Freshness Watch Implementation Plan

> **HISTORICAL RECORD (implemented PR #26, 2026-08-04).** The launchd scheduler
> mentioned here was EXPLICITLY interim and removed 2026-08-08: targets
> `arch-freshness-schedule`/`-unschedule` and the plist template deleted (devtools#38).
> The active watch — scheduled-workflow `arch-evidence-freshness` in steward
> (schedule with the obligation owner; independent freshness reader of runs —
> robin-runtime#42). Commands in Task 9 referencing the scheduler no longer
> exist — do not execute. `make arch-freshness`/`-read` remain as local diagnostics.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Scheduled READ-ONLY sensor executing `todo://steward/arch-evidence-freshness-watch`: upstream-drift of both vendored prograph schemas in steward + freshness of the WS-005 evidence pair, with a durable status file and reader-derived `unknown`.

**Architecture:** A single stdlib script `check-arch-evidence-freshness.py` (pattern `check-release-drift.py`): the run mode atomically writes a status file to `out/` and (under a flag) escalates an inbox-issue in steward; `--read` mode — an independent consumer that turns an expired/absent status into `unknown`. Drift comparison — against `origin/<default>` prograph (via `git ls-remote --symref` + `fetch`), never against the working tree. Scheduler — launchd (EXPLICITLY interim), plist template + make targets.

**Tech Stack:** Python 3.11+ stdlib only; pytest (uv dev group); git CLI; gh CLI (only in `--escalate`); launchd.

## Global Constraints

- Source plan item: `TODO.md` `@id:arch-evidence-freshness-watch` — its text is the spec; acceptance from it is mandatory.
- READ-ONLY to neighboring repos (invariant #1 `CLAUDE.md`). `git fetch` of a neighbor is allowed (established behavior of `make fetch`); any writes to working trees/indices of neighbors are prohibited.
- The sensor NEVER writes status `unknown` — only `clean|drift|stale|unavailable`. `unknown` is output by the reader.
- `stale` = evidence absent/expired; `unavailable` = comparison did not happen (upstream/clone unavailable/git error).
- Drift compares upstream `origin/<default-branch>` (resolved SHA is recorded), NOT local prograph checkout — lesson from two-contract-guarantees.
- Comparative comparison ⇒ surface is ours: before file-by-file comparison — check "upstream added a file to the contract directory that isn't in the copy" (added-under-excluded-name).
- Unexpected exception = exit 4 WITHOUT writing the status file (partial truth is worse than expiry; expiry will be caught by the reader). Never map a crash to a code meaning drift/stale/unavailable — lesson dispatcher#110.
- Status file write is atomic (tmp in the same directory + `os.replace`).
- Escalation only under `--escalate`; dedup key — title prefix `arch-evidence-freshness-watch:<class>`; issue body carries `slug:`/`from:` (ADR-ECO-006). gh failure is recorded in the status file, does not break the run.
- Tests without network and without real neighbors: fixture workspace in a temporary directory; gh — monkeypatch.
- Script name with hyphens (repo convention) ⇒ tests import via importlib (conftest fixture).
- Injectable clock: flag `--now <ISO>`; in production — real UTC.
- All times — UTC ISO-8601; parsing `datetime.fromisoformat` (Python 3.11 understands `Z`).
- Commits — after each task; messages in repo style, `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.

## Actual Paths (verified 2026-08-04)

- Vendored pairs in steward: `contracts/prograph-intended-graph/v1/{schema.json,PIN}`, `contracts/prograph-conformance-report/v1/{schema.json,PIN}`. PIN format: `key: value` lines (`source: prograph@8deb730 contracts/intended-graph/v1/schema.json`, `sha256: …`, `vendored: …`, `purpose: …`).
- Upstream in prograph: `contracts/intended-graph/v1/schema.json`, `contracts/conformance-report/v1/schema.json`.
- Evidence pair: `steward/workstreams/WS-005-gate-verdicts/spec/intended-graph.yaml` + `conformance-report.json`; in the report `snapshot.indexed_at` (freshness) and `generated_at` (for the signal "manifest is newer than the report").
- Status file: `devtools/out/arch-evidence-freshness/status.json` (`out/` already in `.gitignore`).

## File Structure

- Create: `check-arch-evidence-freshness.py` — the entire sensor (run + reader + escalation). One file — repo convention (top-level checkers).
- Create: `tests/arch_freshness_fixtures.py` — fixture workspace builder (fake prograph + bare "GitHub" + fake steward).
- Create: `tests/conftest.py` — importlib loading of the hyphenated script (fixture `sensor`).
- Create: `tests/test_arch_evidence_freshness.py` — full acceptance.
- Create: `templates/com.devtools.arch-evidence-freshness.plist` — launchd template with placeholders.
- Modify: `Makefile` — targets `arch-freshness`, `arch-freshness-read`, `arch-freshness-schedule`, `arch-freshness-unschedule` + help.
- Modify: `CLAUDE.md` — row in the "Tools" table.

---

### Task 1: Fixture workspace

**Files:**
- Create: `tests/arch_freshness_fixtures.py`
- Test: `tests/test_arch_evidence_freshness.py` (first test — builder self-check)

**Interfaces:**
- Produces: `make_workspace(tmp: Path, *, now: datetime, report_age_hours: int = 1) -> Workspace`; `Workspace` (dataclass): `.root` (directory with `prograph/`, `steward/`), `.prograph`, `.steward`, `.seed` (upstream working clone), `.canon` (bare repo, plays GitHub); `upstream_change(ws, relpath: str, content: bytes, msg: str)` — commit to canon via seed; `git(cwd, *args) -> str`.

- [ ] **Step 1: Write the builder**

```python
"""arch_freshness_fixtures — fixture polyrepo-workspace for sensor tests.

Builds in a temporary directory: bare repo canon (plays GitHub-remote prograph),
its clone prograph inside workspace, and steward with vendored copies + PIN +
evidence pair WS-005. All times are supplied externally — no real clocks here.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

SCHEMA_INTENDED = b'{"$id": "intended-graph/v1", "type": "object"}\n'
SCHEMA_REPORT = b'{"$id": "conformance-report/v1", "type": "object"}\n'
UPSTREAM_DIRS = {
    "intended-graph": "contracts/intended-graph/v1",
    "conformance-report": "contracts/conformance-report/v1",
}
VENDORED_DIRS = {
    "intended-graph": "contracts/prograph-intended-graph/v1",
    "conformance-report": "contracts/prograph-conformance-report/v1",
}
EVIDENCE_DIR = "workstreams/WS-005-gate-verdicts/spec"


def git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True, text=True, check=True,
    )
    return proc.stdout.strip()


def _init_repo(path: Path) -> None:
    path.mkdir(parents=True)
    git(path, "init", "-b", "master")
    git(path, "config", "user.email", "fixture@test")
    git(path, "config", "user.name", "fixture")


@dataclass
class Workspace:
    root: Path      # workspace: contains prograph/ and steward/
    prograph: Path  # local clone of canon
    steward: Path
    seed: Path      # upstream working clone (for "on GitHub" edits)
    canon: Path     # bare repo, plays origin


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def make_workspace(
    tmp: Path, *, now: datetime, report_age_hours: int = 1
) -> Workspace:
    root = tmp / "ws"
    root.mkdir()

    seed = tmp / "seed"
    _init_repo(seed)
    schemas = {"intended-graph": SCHEMA_INTENDED, "conformance-report": SCHEMA_REPORT}
    for name, rel in UPSTREAM_DIRS.items():
        target = seed / rel / "schema.json"
        target.parent.mkdir(parents=True)
        target.write_bytes(schemas[name])
    git(seed, "add", "-A")
    git(seed, "commit", "-m", "contracts v1")

    canon = tmp / "prograph-canon.git"
    subprocess.run(
        ["git", "clone", "--bare", "--quiet", str(seed), str(canon)], check=True
    )
    subprocess.run(
        ["git", "clone", "--quiet", str(canon), str(root / "prograph")], check=True
    )
    prograph = root / "prograph"

    steward = root / "steward"
    _init_repo(steward)
    pinned = git(seed, "rev-parse", "--short", "HEAD")
    for name, rel in VENDORED_DIRS.items():
        vdir = steward / rel
        vdir.mkdir(parents=True)
        (vdir / "schema.json").write_bytes(schemas[name])
        sha = hashlib.sha256(schemas[name]).hexdigest()
        (vdir / "PIN").write_text(
            f"source: prograph@{pinned} {UPSTREAM_DIRS[name]}/schema.json\n"
            f"sha256: {sha}\nvendored: 2026-08-03\npurpose: test fixture\n"
        )
    evidence = steward / EVIDENCE_DIR
    evidence.mkdir(parents=True)
    (evidence / "intended-graph.yaml").write_text("components: []\n")
    report_time = now - timedelta(hours=report_age_hours)
    (evidence / "conformance-report.json").write_text(json.dumps({
        "schema": "conformance-report/v1",
        "generated_at": _iso(report_time),
        "snapshot": {"indexed_at": _iso(report_time), "id": 1, "complete": True},
    }))
    git(steward, "add", "-A")
    git(steward, "commit", "-m", "vendored contracts + WS-005 evidence")
    return Workspace(root, prograph, steward, seed, canon)


def upstream_change(ws: Workspace, relpath: str, content: bytes, msg: str) -> None:
    """An "on GitHub" edit: commit to seed + push to canon. ws.prograph clone is not touched."""
    target = ws.seed / relpath
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    git(ws.seed, "add", "-A")
    git(ws.seed, "commit", "-m", msg)
    git(ws.seed, "push", "--quiet", str(ws.canon), "master:master")
```

- [ ] **Step 2: Write the builder self-check test**

```python
# tests/test_arch_evidence_freshness.py
from __future__ import annotations

import json
from datetime import datetime, timezone

from arch_freshness_fixtures import (
    EVIDENCE_DIR, Workspace, git, make_workspace, upstream_change,
)

NOW = datetime(2026, 8, 4, 12, 0, tzinfo=timezone.utc)


def test_fixture_builds_polyrepo_workspace(tmp_path):
    ws = make_workspace(tmp_path, now=NOW)
    assert (ws.prograph / "contracts/intended-graph/v1/schema.json").is_file()
    assert (ws.steward / "contracts/prograph-intended-graph/v1/PIN").is_file()
    report = json.loads(
        (ws.steward / EVIDENCE_DIR / "conformance-report.json").read_text()
    )
    assert report["snapshot"]["indexed_at"] == "2026-08-04T11:00:00Z"
    upstream_change(
        ws, "contracts/intended-graph/v1/schema.json", b"{}\n", "mutate"
    )
    # canon got a new commit, local clone has not yet
    assert git(ws.seed, "rev-parse", "HEAD") != git(ws.prograph, "rev-parse", "HEAD")
```

- [ ] **Step 3: Run** — `uv run --frozen pytest tests/test_arch_evidence_freshness.py -v`, expecting: PASS.
- [ ] **Step 4: Commit** — `git add tests/ && git commit -m "test: fixture polyrepo-workspace for arch-freshness sensor"`

---

### Task 2: Script skeleton, conftest loading, parse_pin and clock

**Files:**
- Create: `check-arch-evidence-freshness.py`
- Create: `tests/conftest.py`
- Test: `tests/test_arch_evidence_freshness.py`

**Interfaces:**
- Produces: module object via pytest fixture `sensor`; in it: `parse_pin(text: str) -> dict[str, str]`; `parse_iso(s: str) -> datetime` (aware UTC); `iso(dt: datetime) -> str`; constants `SENSOR_VERSION`, `STATUS_SCHEMA = "arch-evidence-freshness-status/v1"`, `CLASS_ORDER = {"clean": 0, "unavailable": 1, "stale": 2, "drift": 3}`, `VENDORED` (tuples `(name, vendored_rel, upstream_rel)`), `EVIDENCE_REL`; `Finding` (dataclass: `check: str`, `cls: str` — in JSON serialized with key `class`, `detail: str`).

- [ ] **Step 1: conftest**

```python
# tests/conftest.py
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "check-arch-evidence-freshness.py"


@pytest.fixture(scope="session")
def sensor():
    spec = importlib.util.spec_from_file_location("arch_freshness_sensor", _SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["arch_freshness_sensor"] = mod
    spec.loader.exec_module(mod)
    return mod
```

- [ ] **Step 2: Tests parse_pin / clock (failing: no script)**

```python
def test_parse_pin_reads_key_value_lines(sensor):
    pin = sensor.parse_pin(
        "source: prograph@8deb730 contracts/intended-graph/v1/schema.json\n"
        "sha256: abc\nvendored: 2026-08-03\npurpose: x\n"
    )
    assert pin["source"].startswith("prograph@8deb730")
    assert pin["sha256"] == "abc"


def test_parse_iso_handles_zulu(sensor):
    dt = sensor.parse_iso("2026-08-04T12:00:00Z")
    assert dt.tzinfo is not None
    assert sensor.iso(dt) == "2026-08-04T12:00:00Z"
```

- [ ] **Step 3: Verify they fail** (`FileNotFoundError` in conftest).
- [ ] **Step 4: Script skeleton**

```python
#!/usr/bin/env python3
"""check-arch-evidence-freshness.py — freshness/drift sensor for arch-evidence (v0.1).

Home: devtools/. Executes the scheduled obligation
todo://steward/arch-evidence-freshness-watch ("outside this repo CI" — here):
  A. upstream-drift of both steward vendored prograph schemas — comparison with
     origin/<default> prograph (resolved SHA is recorded), NOT with working tree;
     before per-file comparison — check for upstream-surface expansion.
  B. freshness of WS-005 evidence pair (intended-graph.yaml + conformance-report.json)
     by snapshot.indexed_at + "manifest newer than report" signal.

Two status layers (do not mix): the sensor writes only the RUN status —
clean|drift|stale|unavailable (stale = evidence missing/expired,
unavailable = comparison did not happen). The sensor NEVER writes `unknown`:
that is the reader's derived status (--read) — an expired or missing
status file by next_expected_at reads as unknown, not as the last green.
Therefore an unexpected crash = exit 4 WITHOUT writing status file: expiry will be
caught by the reader; a partial write would lie.

READ-ONLY: on red — inbox-issue in steward (ADR-ECO-006, only under
--escalate) with a dedup key in the title `arch-evidence-freshness-watch:<class>`;
no automatic re-vendor.

Usage:
    ./check-arch-evidence-freshness.py --workspace ..            # run
    ./check-arch-evidence-freshness.py --workspace .. --escalate # run + issue
    ./check-arch-evidence-freshness.py --read                    # reader
Exit: run 0=clean, 1=findings found, 4=sensor crash;
      reader 0=clean, 1=non-clean, 2=unknown.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import traceback
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

SENSOR_VERSION = "0.1.0"
STATUS_SCHEMA = "arch-evidence-freshness-status/v1"
CLASS_ORDER = {"clean": 0, "unavailable": 1, "stale": 2, "drift": 3}
DEDUP_PREFIX = "arch-evidence-freshness-watch"

VENDORED = (
    ("intended-graph", "steward/contracts/prograph-intended-graph/v1",
     "contracts/intended-graph/v1"),
    ("conformance-report", "steward/contracts/prograph-conformance-report/v1",
     "contracts/conformance-report/v1"),
)
EVIDENCE_REL = "steward/workstreams/WS-005-gate-verdicts/spec"
DEFAULT_STATUS = Path(__file__).resolve().parent / "out/arch-evidence-freshness/status.json"


@dataclass
class Finding:
    check: str
    cls: str  # clean|drift|stale|unavailable — sensor layer, unknown never occurs
    detail: str

    def as_json(self) -> dict[str, str]:
        return {"check": self.check, "class": self.cls, "detail": self.detail}


def parse_pin(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        if sep and key.strip():
            out[key.strip()] = value.strip()
    return out


def parse_iso(s: str) -> datetime:
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sh(args: list[str], cwd: Path, timeout: int = 60) -> tuple[int, bytes, str]:
    """(code, stdout-bytes, stderr-text); binary absent/timeout — code -1."""
    try:
        proc = subprocess.run(args, cwd=cwd, capture_output=True, timeout=timeout)
        return proc.returncode, proc.stdout, proc.stderr.decode(errors="replace")
    except (FileNotFoundError, subprocess.TimeoutExpired) as err:
        return -1, b"", str(err)
```

- [ ] **Step 5: Run both tests** — PASS.
- [ ] **Step 6: Commit** — `git commit -m "feat: arch-freshness sensor skeleton — PIN, clock, constants"`

---

### Task 3: Upstream resolution (default branch, fetch, unavailable)

**Files:**
- Modify: `check-arch-evidence-freshness.py`
- Test: `tests/test_arch_evidence_freshness.py`

**Interfaces:**
- Produces: `resolve_upstream(prograph: Path) -> tuple[dict | None, Finding | None]` — success: (`{"remote": str, "default_branch": str, "head_sha": str}`, None); unavailable: (None, Finding(cls="unavailable")). After success, `head_sha` objects are guaranteed in the local clone (fetch was performed). `upstream_bytes(prograph: Path, sha: str, relpath: str) -> bytes | None` (None = file not in tree); `upstream_ls(prograph: Path, sha: str, reldir: str) -> list[str]` (file names).

- [ ] **Step 1: Tests**

```python
def test_resolve_upstream_reports_moving_default_branch(sensor, tmp_path):
    ws = make_workspace(tmp_path, now=NOW)
    upstream_change(ws, "contracts/intended-graph/v1/schema.json", b"{}\n", "move")
    up, finding = sensor.resolve_upstream(ws.prograph)
    assert finding is None
    # sees exactly canon-HEAD, not the lagging local checkout
    assert up["head_sha"] == git(ws.seed, "rev-parse", "HEAD")
    assert up["default_branch"] == "master"
    assert sensor.upstream_bytes(
        ws.prograph, up["head_sha"], "contracts/intended-graph/v1/schema.json"
    ) == b"{}\n"
    assert sensor.upstream_ls(
        ws.prograph, up["head_sha"], "contracts/intended-graph/v1"
    ) == ["schema.json"]


def test_resolve_upstream_unavailable_when_remote_gone(sensor, tmp_path):
    ws = make_workspace(tmp_path, now=NOW)
    import shutil
    shutil.rmtree(ws.canon)
    up, finding = sensor.resolve_upstream(ws.prograph)
    assert up is None
    assert finding.cls == "unavailable"
    assert "prograph" in finding.check
```

- [ ] **Step 2: Verify they fail** (AttributeError).
- [ ] **Step 3: Implementation**

```python
def resolve_upstream(prograph: Path) -> tuple[dict | None, "Finding | None"]:
    if not (prograph / ".git").exists():
        return None, Finding("upstream:prograph", "unavailable",
                             f"prograph clone not found: {prograph}")
    code, out, err = sh(["git", "ls-remote", "--symref", "origin", "HEAD"], prograph)
    if code != 0:
        return None, Finding("upstream:prograph", "unavailable",
                             f"origin unreachable: {err.strip() or code}")
    branch = head_sha = None
    for line in out.decode().splitlines():
        if line.startswith("ref:"):
            branch = line.split()[1].removeprefix("refs/heads/")
        elif line.endswith("HEAD"):
            head_sha = line.split()[0]
    if not branch or not head_sha:
        return None, Finding("upstream:prograph", "unavailable",
                             "ls-remote did not return HEAD/symref")
    code, _, err = sh(["git", "fetch", "--quiet", "origin", branch], prograph)
    if code != 0:
        return None, Finding("upstream:prograph", "unavailable",
                             f"fetch origin/{branch} failed: {err.strip()}")
    code, out, _ = sh(["git", "remote", "get-url", "origin"], prograph)
    remote = out.decode().strip() if code == 0 else "?"
    return {"remote": remote, "default_branch": branch, "head_sha": head_sha}, None


def upstream_bytes(prograph: Path, sha: str, relpath: str) -> bytes | None:
    code, out, _ = sh(["git", "cat-file", "blob", f"{sha}:{relpath}"], prograph)
    return out if code == 0 else None


def upstream_ls(prograph: Path, sha: str, reldir: str) -> list[str]:
    code, out, _ = sh(
        ["git", "ls-tree", "--name-only", sha, "--", reldir.rstrip("/") + "/"],
        prograph,
    )
    if code != 0:
        return []
    return sorted(Path(line).name for line in out.decode().splitlines() if line)
```

- [ ] **Step 4: Run** — PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat: upstream prograph resolution — symref+fetch, unavailable on inaccessibility"`

---

### Task 4: Drift check of vendored schemas + surface expansion

**Files:**
- Modify: `check-arch-evidence-freshness.py`
- Test: `tests/test_arch_evidence_freshness.py`

**Interfaces:**
- Consumes: `resolve_upstream`, `upstream_bytes`, `upstream_ls`, `VENDORED`, `Finding`.
- Produces: `check_vendored(workspace: Path, up: dict) -> tuple[list[Finding], dict]` — findings only non-clean; second element — `pins`: `{name: {"source": str, "sha256": str}}` for the `resolved` block of the status file.

- [ ] **Step 1: Tests**

```python
def _resolved(sensor, ws):
    up, finding = sensor.resolve_upstream(ws.prograph)
    assert finding is None
    return up


def test_vendored_clean_when_copies_match_upstream(sensor, tmp_path):
    ws = make_workspace(tmp_path, now=NOW)
    findings, pins = sensor.check_vendored(ws.root, _resolved(sensor, ws))
    assert findings == []
    assert set(pins) == {"intended-graph", "conformance-report"}
    assert pins["intended-graph"]["source"].startswith("prograph@")


def test_vendored_drift_when_upstream_schema_changed(sensor, tmp_path):
    ws = make_workspace(tmp_path, now=NOW)
    upstream_change(
        ws, "contracts/intended-graph/v1/schema.json", b'{"v": 2}\n', "evolve"
    )
    findings, _ = sensor.check_vendored(ws.root, _resolved(sensor, ws))
    assert [f.cls for f in findings] == ["drift"]
    assert findings[0].check == "schema-drift:intended-graph"


def test_vendored_drift_when_upstream_adds_file_to_surface(sensor, tmp_path):
    # added-under-excluded-name: a file beyond our copy does not silently drop
    ws = make_workspace(tmp_path, now=NOW)
    upstream_change(
        ws, "contracts/conformance-report/v1/examples.json", b"[]\n", "add file"
    )
    findings, _ = sensor.check_vendored(ws.root, _resolved(sensor, ws))
    assert [f.cls for f in findings] == ["drift"]
    assert findings[0].check == "surface:conformance-report"
    assert "examples.json" in findings[0].detail
```

- [ ] **Step 2: Verify they fail.**
- [ ] **Step 3: Implementation**

```python
def check_vendored(workspace: Path, up: dict) -> tuple[list[Finding], dict]:
    findings: list[Finding] = []
    pins: dict[str, dict[str, str]] = {}
    prograph = workspace / "prograph"
    for name, vendored_rel, upstream_rel in VENDORED:
        vdir = workspace / vendored_rel
        pin_file = vdir / "PIN"
        if not vdir.is_dir() or not pin_file.is_file():
            findings.append(Finding(
                f"vendored:{name}", "unavailable",
                f"no vendored copy/PIN: {vdir}"))
            continue
        pin = parse_pin(pin_file.read_text())
        pins[name] = {"source": pin.get("source", "?"),
                      "sha256": pin.get("sha256", "?")}
        # 1) surface expansion — BEFORE per-file comparison
        ours = sorted(p.name for p in vdir.iterdir()
                      if p.is_file() and p.name != "PIN")
        theirs = upstream_ls(prograph, up["head_sha"], upstream_rel)
        extra = sorted(set(theirs) - set(ours))
        if extra:
            findings.append(Finding(
                f"surface:{name}", "drift",
                f"upstream added to {upstream_rel}: {', '.join(extra)} — "
                "surface expanded, a recount would not have seen it"))
        # 2) per-file comparison of our surface
        for fname in ours:
            theirs_bytes = upstream_bytes(
                prograph, up["head_sha"], f"{upstream_rel}/{fname}")
            if theirs_bytes is None:
                findings.append(Finding(
                    f"schema-drift:{name}", "drift",
                    f"{fname} disappeared from upstream {upstream_rel}"))
            elif theirs_bytes != (vdir / fname).read_bytes():
                findings.append(Finding(
                    f"schema-drift:{name}", "drift",
                    f"{fname}: origin/{up['default_branch']} "
                    f"({up['head_sha'][:9]}) differs from copy — "
                    "a deliberate re-vendor PR in steward is needed"))
    return findings, pins
```

- [ ] **Step 4: Run** — PASS (note: the fixture path `vendored_rel` in the script starts with `steward/` — matches the fixture).
- [ ] **Step 5: Commit** — `git commit -m "feat: vendored schema drift + upstream surface expansion check"`

---

### Task 5: Freshness of WS-005 evidence pair

**Files:**
- Modify: `check-arch-evidence-freshness.py`
- Test: `tests/test_arch_evidence_freshness.py`

**Interfaces:**
- Consumes: `EVIDENCE_REL`, `parse_iso`, `sh`, `Finding`.
- Produces: `check_evidence(workspace: Path, now: datetime, max_age_days: int) -> list[Finding]`. Stale signals: report/manifest absent or unreadable; `snapshot.indexed_at` older than `max_age_days`; manifest committed (or dirty) after report's `generated_at`.

- [ ] **Step 1: Tests**

```python
from datetime import timedelta


def test_evidence_fresh_is_clean(sensor, tmp_path):
    ws = make_workspace(tmp_path, now=NOW, report_age_hours=1)
    assert sensor.check_evidence(ws.root, NOW, 30) == []


def test_evidence_stale_by_age(sensor, tmp_path):
    ws = make_workspace(tmp_path, now=NOW, report_age_hours=31 * 24)
    findings = sensor.check_evidence(ws.root, NOW, 30)
    assert [f.cls for f in findings] == ["stale"]
    assert findings[0].check == "evidence-age:conformance-report"


def test_evidence_stale_when_manifest_newer_than_report(sensor, tmp_path):
    ws = make_workspace(tmp_path, now=NOW, report_age_hours=1)
    manifest = ws.steward / EVIDENCE_DIR / "intended-graph.yaml"
    manifest.write_text("components: [{id: new}]\n")
    git(ws.steward, "add", "-A")
    git(ws.steward, "commit", "-m", "manifest evolves")
    findings = sensor.check_evidence(ws.root, NOW, 30)
    assert [f.cls for f in findings] == ["stale"]
    assert findings[0].check == "manifest-newer:intended-graph.yaml"


def test_evidence_missing_report_is_stale(sensor, tmp_path):
    ws = make_workspace(tmp_path, now=NOW)
    (ws.steward / EVIDENCE_DIR / "conformance-report.json").unlink()
    findings = sensor.check_evidence(ws.root, NOW, 30)
    assert [f.cls for f in findings] == ["stale"]
    assert findings[0].check == "evidence-missing:conformance-report"
```

- [ ] **Step 2: Verify they fail.**
- [ ] **Step 3: Implementation**

```python
def _manifest_changed_after(steward: Path, rel: str, cutoff: datetime) -> str | None:
    """Description of manifest change after cutoff, or None. Dirty state also counts."""
    code, out, _ = sh(["git", "status", "--porcelain", "--", rel], steward)
    if code == 0 and out.decode().strip():
        return "manifest modified and not committed (not reflected in report)"
    code, out, _ = sh(["git", "log", "-1", "--format=%cI", "--", rel], steward)
    if code != 0 or not out.decode().strip():
        return None
    committed = parse_iso(out.decode().strip())
    if committed > cutoff:
        return f"manifest committed {iso(committed)} — after the report {iso(cutoff)}"
    return None


def check_evidence(workspace: Path, now: datetime, max_age_days: int) -> list[Finding]:
    findings: list[Finding] = []
    evidence = workspace / EVIDENCE_REL
    steward = workspace / "steward"
    report_path = evidence / "conformance-report.json"
    manifest_rel = str(Path(EVIDENCE_REL).relative_to("steward") / "intended-graph.yaml")
    if not (evidence / "intended-graph.yaml").is_file():
        findings.append(Finding("evidence-missing:intended-graph.yaml", "stale",
                                "WS-005 manifest not found"))
    if not report_path.is_file():
        findings.append(Finding("evidence-missing:conformance-report", "stale",
                                f"report not found: {report_path}"))
        return findings
    try:
        report = json.loads(report_path.read_text())
        indexed_at = parse_iso(report["snapshot"]["indexed_at"])
        generated_at = parse_iso(report["generated_at"])
    except (ValueError, KeyError, TypeError) as err:
        findings.append(Finding("evidence-unreadable:conformance-report", "stale",
                                f"report cannot be parsed: {err}"))
        return findings
    age = now - indexed_at
    if age > timedelta(days=max_age_days):
        findings.append(Finding(
            "evidence-age:conformance-report", "stale",
            f"snapshot.indexed_at={iso(indexed_at)} older than {max_age_days}d "
            f"(age {age.days}d)"))
    newer = _manifest_changed_after(steward, manifest_rel, generated_at)
    if newer:
        findings.append(Finding("manifest-newer:intended-graph.yaml", "stale", newer))
    return findings
```

- [ ] **Step 4: Run** — PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat: WS-005 evidence pair freshness — age, absence, manifest newer than report"`

---

### Task 6: Full run — status file, exit codes, crash path

**Files:**
- Modify: `check-arch-evidence-freshness.py`
- Test: `tests/test_arch_evidence_freshness.py`

**Interfaces:**
- Consumes: everything above.
- Produces: `run_sensor(workspace: Path, status_path: Path, now: datetime, max_age_days: int, next_expected_hours: int, escalate: bool) -> int` (exit code 0/1; escalation — Task 8, here the parameter is accepted and when `True` calls `escalate_findings` that Task 8 will define; until Task 8 — stub `def escalate_findings(...): return []`); `write_status_atomic(path: Path, payload: dict) -> None`; `overall(findings) -> str` (max by `CLASS_ORDER`, `clean` when empty); `main(argv) -> int` with argparse (`--workspace`, `--status-file`, `--now`, `--max-age-days` default 30, `--next-expected-hours` default 26, `--escalate`, `--read`) and crash guard (exit 4, status file untouched).

- [ ] **Step 1: Tests**

```python
def _run(sensor, ws, tmp_path, *extra):
    status = tmp_path / "status.json"
    code = sensor.main([
        "--workspace", str(ws.root), "--status-file", str(status),
        "--now", "2026-08-04T12:00:00Z", *extra,
    ])
    return code, status


def test_clean_run_writes_full_status_and_exits_0(sensor, tmp_path):
    ws = make_workspace(tmp_path, now=NOW)
    code, status_path = _run(sensor, ws, tmp_path)
    assert code == 0
    status = json.loads(status_path.read_text())
    assert status["schema"] == "arch-evidence-freshness-status/v1"
    assert status["status"] == "clean" and status["findings"] == []
    assert status["completed_at"] == "2026-08-04T12:00:00Z"
    assert status["next_expected_at"] == "2026-08-05T14:00:00Z"  # +26h
    for key in ("host", "sensor_version", "started_at", "resolved", "escalations"):
        assert key in status
    assert status["resolved"]["upstream"]["default_branch"] == "master"
    assert "intended-graph" in status["resolved"]["pins"]


def test_drift_run_exits_1_with_drift_status(sensor, tmp_path):
    ws = make_workspace(tmp_path, now=NOW)
    upstream_change(ws, "contracts/intended-graph/v1/schema.json", b"{}\n", "m")
    code, status_path = _run(sensor, ws, tmp_path)
    assert code == 1
    status = json.loads(status_path.read_text())
    assert status["status"] == "drift" and status["classes"] == ["drift"]


def test_unavailable_never_reads_as_clean(sensor, tmp_path):
    ws = make_workspace(tmp_path, now=NOW)
    import shutil
    shutil.rmtree(ws.canon)
    code, status_path = _run(sensor, ws, tmp_path)
    assert code == 1
    assert json.loads(status_path.read_text())["status"] == "unavailable"


def test_crash_exits_4_and_leaves_status_untouched(sensor, tmp_path, monkeypatch):
    ws = make_workspace(tmp_path, now=NOW)
    status = tmp_path / "status.json"
    status.write_text('{"prior": true}')
    monkeypatch.setattr(
        sensor, "resolve_upstream",
        lambda *_: (_ for _ in ()).throw(RuntimeError("boom")))
    code = sensor.main([
        "--workspace", str(ws.root), "--status-file", str(status),
        "--now", "2026-08-04T12:00:00Z",
    ])
    assert code == 4
    assert json.loads(status.read_text()) == {"prior": True}  # not overwritten
```

- [ ] **Step 2: Verify they fail.**
- [ ] **Step 3: Implementation**

```python
def overall(findings: list[Finding]) -> str:
    if not findings:
        return "clean"
    return max((f.cls for f in findings), key=lambda c: CLASS_ORDER[c])


def write_status_atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def escalate_findings(workspace, classes, findings, host):  # Task 8 will replace
    return []


def run_sensor(workspace: Path, status_path: Path, now: datetime,
               max_age_days: int, next_expected_hours: int,
               escalate: bool) -> int:
    started = now
    findings: list[Finding] = []
    resolved: dict = {"workspace": str(workspace), "pins": {}}
    up, up_finding = resolve_upstream(workspace / "prograph")
    if up_finding:
        findings.append(up_finding)
    else:
        resolved["upstream"] = up
        vendored_findings, pins = check_vendored(workspace, up)
        findings.extend(vendored_findings)
        resolved["pins"] = pins
    findings.extend(check_evidence(workspace, now, max_age_days))
    classes = sorted({f.cls for f in findings}, key=lambda c: -CLASS_ORDER[c])
    host = socket.gethostname()
    escalations = (escalate_findings(workspace, classes, findings, host)
                   if escalate and classes else [])
    write_status_atomic(status_path, {
        "schema": STATUS_SCHEMA,
        "sensor_version": SENSOR_VERSION,
        "host": host,
        "started_at": iso(started),
        "completed_at": iso(now),
        "next_expected_at": iso(now + timedelta(hours=next_expected_hours)),
        "status": overall(findings),
        "classes": classes,
        "findings": [f.as_json() for f in findings],
        "resolved": resolved,
        "escalations": escalations,
    })
    for f in findings:
        print(f"[{f.cls}] {f.check}: {f.detail}")
    print(f"status: {overall(findings)} -> {status_path}")
    return 0 if not findings else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path,
                        default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--status-file", type=Path, default=DEFAULT_STATUS)
    parser.add_argument("--now", default=None,
                        help="ISO time 'now' (tests); default UTC now")
    parser.add_argument("--max-age-days", type=int, default=30)
    parser.add_argument("--next-expected-hours", type=int, default=26)
    parser.add_argument("--escalate", action="store_true")
    parser.add_argument("--read", action="store_true",
                        help="reader mode: unknown on expiry")
    args = parser.parse_args(argv)
    now = parse_iso(args.now) if args.now else datetime.now(timezone.utc)
    if args.read:
        return read_status(args.status_file, now)  # Task 7
    try:
        return run_sensor(args.workspace.resolve(), args.status_file, now,
                          args.max_age_days, args.next_expected_hours,
                          args.escalate)
    except Exception:  # crash ≠ verdict: do not touch status file, expiry caught by reader
        traceback.print_exc()
        return 4


if __name__ == "__main__":
    sys.exit(main())
```

Until Task 7, add stub `def read_status(path, now): return 2` so the module loads.

- [ ] **Step 4: Run all tests** — PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat: sensor run — atomic status file, exit 0/1, crash=4 without write"`

---

### Task 7: Reader — reader-derived unknown

**Files:**
- Modify: `check-arch-evidence-freshness.py` (replace stub `read_status`)
- Test: `tests/test_arch_evidence_freshness.py`

**Interfaces:**
- Consumes: `STATUS_SCHEMA`, `parse_iso`, `iso`.
- Produces: `read_status(path: Path, now: datetime) -> int` — prints one verdict line; exit 0=clean, 1=non-clean (fresh, but drift/stale/unavailable), 2=unknown (no file / unparseable / foreign schema / `now > next_expected_at`).

- [ ] **Step 1: Tests**

```python
def test_reader_unknown_when_no_status_file(sensor, tmp_path, capsys):
    code = sensor.read_status(tmp_path / "absent.json", NOW)
    assert code == 2
    assert "unknown" in capsys.readouterr().out


def test_reader_unknown_when_overdue_even_if_last_run_was_clean(
    sensor, tmp_path, capsys
):
    ws = make_workspace(tmp_path, now=NOW)
    _, status_path = _run(sensor, ws, tmp_path)  # clean, next_expected +26h
    late = NOW + timedelta(hours=27)
    assert sensor.read_status(status_path, late) == 2
    out = capsys.readouterr().out
    assert "unknown" in out and "next_expected_at" in out


def test_reader_clean_when_fresh_and_clean(sensor, tmp_path):
    ws = make_workspace(tmp_path, now=NOW)
    _, status_path = _run(sensor, ws, tmp_path)
    assert sensor.read_status(status_path, NOW + timedelta(hours=1)) == 0


def test_reader_nonclean_when_fresh_with_drift(sensor, tmp_path):
    ws = make_workspace(tmp_path, now=NOW)
    upstream_change(ws, "contracts/intended-graph/v1/schema.json", b"{}\n", "m")
    _, status_path = _run(sensor, ws, tmp_path)
    assert sensor.read_status(status_path, NOW + timedelta(hours=1)) == 1
```

- [ ] **Step 2: Verify they fail** (stub always 2 → clean/nonclean cases fail).
- [ ] **Step 3: Implementation**

```python
def read_status(path: Path, now: datetime) -> int:
    """Reader. unknown is output by THIS side: the sensor never writes it."""
    try:
        status = json.loads(path.read_text())
        schema = status["schema"]
        next_expected = parse_iso(status["next_expected_at"])
        verdict = status["status"]
    except (OSError, ValueError, KeyError, TypeError) as err:
        print(f"unknown: status file absent/unparseable ({err}) — {path}")
        return 2
    if schema != STATUS_SCHEMA:
        print(f"unknown: foreign status file schema {schema!r} — {path}")
        return 2
    if now > next_expected:
        print(f"unknown: status expired (next_expected_at={iso(next_expected)}, "
              f"now={iso(now)}) — last verdict {verdict!r} does not count")
        return 2
    print(f"{verdict}: run {status.get('completed_at')} host="
          f"{status.get('host')} classes={status.get('classes')}")
    return 0 if verdict == "clean" else 1
```

- [ ] **Step 4: Run** — PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat: status reader — expiry/absence ⇒ unknown, exit 2"`

---

### Task 8: Escalation — inbox-issue in steward with dedup key

**Files:**
- Modify: `check-arch-evidence-freshness.py` (replace stub `escalate_findings`, add `_gh`)
- Test: `tests/test_arch_evidence_freshness.py`

**Interfaces:**
- Consumes: `DEDUP_PREFIX`, `sh`, `Finding`.
- Produces: `_gh(args: list[str]) -> tuple[int, str]` (single call point for gh — tests monkeypatch it); `steward_repo_slug(steward: Path) -> str | None` (parses `owner/name` from origin URL); `escalate_findings(workspace: Path, classes: list[str], findings: list[Finding], host: str) -> list[dict]` — one record per class: `{"class", "action": "created"|"exists"|"error", "detail"}`.

- [ ] **Step 1: Tests**

```python
def test_escalation_off_by_default_never_calls_gh(sensor, tmp_path, monkeypatch):
    ws = make_workspace(tmp_path, now=NOW)
    upstream_change(ws, "contracts/intended-graph/v1/schema.json", b"{}\n", "m")
    calls = []
    monkeypatch.setattr(sensor, "_gh", lambda a: calls.append(a) or (0, "[]"))
    code, status_path = _run(sensor, ws, tmp_path)  # without --escalate
    assert code == 1 and calls == []
    assert json.loads(status_path.read_text())["escalations"] == []


def test_escalation_creates_issue_with_dedup_key_and_adr006_fields(
    sensor, tmp_path, monkeypatch
):
    ws = make_workspace(tmp_path, now=NOW)
    upstream_change(ws, "contracts/intended-graph/v1/schema.json", b"{}\n", "m")
    calls = []

    def fake_gh(args):
        calls.append(args)
        if args[:2] == ["issue", "list"]:
            return 0, "[]"
        return 0, "https://github.com/o/steward/issues/7"

    monkeypatch.setattr(sensor, "_gh", fake_gh)
    monkeypatch.setattr(sensor, "steward_repo_slug", lambda p: "o/steward")
    code, status_path = _run(sensor, ws, tmp_path, "--escalate")
    esc = json.loads(status_path.read_text())["escalations"]
    assert esc == [{"class": "drift", "action": "created",
                    "detail": "https://github.com/o/steward/issues/7"}]
    create = next(a for a in calls if a[:2] == ["issue", "create"])
    title = create[create.index("--title") + 1]
    body = create[create.index("--body") + 1]
    assert title.startswith("arch-evidence-freshness-watch:drift")
    assert "slug: arch-evidence-freshness-watch" in body
    assert "from: devtools#arch-evidence-freshness-watch" in body


def test_escalation_dedup_skips_when_open_issue_exists(sensor, tmp_path, monkeypatch):
    ws = make_workspace(tmp_path, now=NOW)
    upstream_change(ws, "contracts/intended-graph/v1/schema.json", b"{}\n", "m")

    def fake_gh(args):
        if args[:2] == ["issue", "list"]:
            return 0, json.dumps([{
                "number": 5,
                "title": "arch-evidence-freshness-watch:drift — old",
                "url": "https://github.com/o/steward/issues/5",
            }])
        raise AssertionError("create must not be called")

    monkeypatch.setattr(sensor, "_gh", fake_gh)
    monkeypatch.setattr(sensor, "steward_repo_slug", lambda p: "o/steward")
    _, status_path = _run(sensor, ws, tmp_path, "--escalate")
    esc = json.loads(status_path.read_text())["escalations"]
    assert esc[0]["action"] == "exists" and "5" in esc[0]["detail"]


def test_escalation_gh_failure_recorded_not_raised(sensor, tmp_path, monkeypatch):
    ws = make_workspace(tmp_path, now=NOW)
    upstream_change(ws, "contracts/intended-graph/v1/schema.json", b"{}\n", "m")
    monkeypatch.setattr(sensor, "_gh", lambda a: (-1, "no gh"))
    monkeypatch.setattr(sensor, "steward_repo_slug", lambda p: "o/steward")
    code, status_path = _run(sensor, ws, tmp_path, "--escalate")
    assert code == 1  # findings present; gh failure does not become a crash
    esc = json.loads(status_path.read_text())["escalations"]
    assert esc[0]["action"] == "error"
```

- [ ] **Step 2: Verify they fail.**
- [ ] **Step 3: Implementation**

```python
def _gh(args: list[str]) -> tuple[int, str]:
    """Single call point for gh — tests replace it."""
    code, out, err = sh(["gh", *args], Path.cwd(), timeout=60)
    return code, out.decode(errors="replace").strip() if code == 0 else err.strip()


def steward_repo_slug(steward: Path) -> str | None:
    code, out, _ = sh(["git", "remote", "get-url", "origin"], steward)
    if code != 0:
        return None
    import re
    match = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?$", out.decode().strip())
    return match.group(1) if match else None


def escalate_findings(workspace: Path, classes: list[str],
                      findings: list[Finding], host: str) -> list[dict]:
    records: list[dict] = []
    repo = steward_repo_slug(workspace / "steward")
    if repo is None:
        return [{"class": c, "action": "error",
                 "detail": "steward origin not determined"} for c in classes]
    for cls in classes:
        prefix = f"{DEDUP_PREFIX}:{cls}"
        code, out = _gh(["issue", "list", "-R", repo, "--label", "inbox",
                         "--state", "open", "--limit", "100",
                         "--json", "number,title,url"])
        if code != 0:
            records.append({"class": cls, "action": "error", "detail": out})
            continue
        try:
            existing = [i for i in json.loads(out or "[]")
                        if i["title"].startswith(prefix)]
        except (ValueError, KeyError, TypeError) as err:
            records.append({"class": cls, "action": "error",
                            "detail": f"issue list cannot be parsed: {err}"})
            continue
        if existing:
            records.append({"class": cls, "action": "exists",
                            "detail": f"#{existing[0]['number']} already open"})
            continue
        lines = "\n".join(f"- `{f.check}`: {f.detail}"
                          for f in findings if f.cls == cls)
        body = (
            f"slug: {DEDUP_PREFIX}\n"
            f"from: devtools#{DEDUP_PREFIX}\n\n"
            f"devtools auto-sensor (host `{host}`) detected class `{cls}`:\n\n"
            f"{lines}\n\n"
            "Action — a deliberate re-vendor/refresh PR in steward; sensor "
            "is READ-ONLY and changes nothing itself. Status file: "
            "`devtools/out/arch-evidence-freshness/status.json`.\n"
        )
        title = f"{prefix} — devtools auto-sensor, host {host}"
        code, out = _gh(["issue", "create", "-R", repo, "--label", "inbox",
                         "--title", title, "--body", body])
        records.append({"class": cls,
                        "action": "created" if code == 0 else "error",
                        "detail": out})
    return records
```

- [ ] **Step 4: Run the full suite** — PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat: escalation inbox-issue in steward — dedup by class, gh failure doesn't crash the run"`

---

### Task 9: Makefile, launchd template, CLAUDE.md, live smoke test

**Files:**
- Modify: `Makefile`
- Create: `templates/com.devtools.arch-evidence-freshness.plist`
- Modify: `CLAUDE.md` (row in the "Tools" table)

**Interfaces:**
- Consumes: CLI from Task 6/7.
- Produces: targets `arch-freshness` (run without escalation), `arch-freshness-read`, `arch-freshness-schedule`, `arch-freshness-unschedule`.

- [ ] **Step 1: Makefile** — add to `help`:

```
	@echo "  make arch-freshness       — drift/freshness arch-evidence (steward↔prograph), without escalation"
	@echo "  make arch-freshness-read  — status reader: expiry ⇒ unknown (exit 2)"
	@echo "  make arch-freshness-schedule   — launchd agent (INTERIM-scheduler), daily"
	@echo "  make arch-freshness-unschedule — remove launchd agent"
```

targets (and extend `.PHONY`):

```
arch-freshness:      ; @python3 ./check-arch-evidence-freshness.py --workspace ..
arch-freshness-read: ; @python3 ./check-arch-evidence-freshness.py --read

PLIST_LABEL := com.devtools.arch-evidence-freshness
PLIST_DST   := $(HOME)/Library/LaunchAgents/$(PLIST_LABEL).plist
arch-freshness-schedule:
	@mkdir -p out/arch-evidence-freshness
	@sed -e "s|@DEVTOOLS_DIR@|$(CURDIR)|g" \
	     templates/$(PLIST_LABEL).plist > $(PLIST_DST)
	@launchctl unload $(PLIST_DST) 2>/dev/null || true
	@launchctl load $(PLIST_DST)
	@echo "launchd agent loaded (INTERIM-scheduler): $(PLIST_DST)"
arch-freshness-unschedule:
	@launchctl unload $(PLIST_DST) 2>/dev/null || true
	@rm -f $(PLIST_DST)
	@echo "launchd agent removed"
```

- [ ] **Step 2: plist template** (`templates/com.devtools.arch-evidence-freshness.plist`):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<!-- INTERIM-scheduler (owner decision 2026-08-04): until CI appears in
     devtools (@id:ci-selftest-and-plan-check). A powered-off machine will not run
     the sensor and will not report this — so the STATUS READER outputs unknown
     by next_expected_at, not the scheduler. -->
<plist version="1.0">
<dict>
  <key>Label</key><string>com.devtools.arch-evidence-freshness</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/env</string>
    <string>python3</string>
    <string>@DEVTOOLS_DIR@/check-arch-evidence-freshness.py</string>
    <string>--workspace</string><string>@DEVTOOLS_DIR@/..</string>
    <string>--escalate</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key>
    <string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
  </dict>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>9</integer><key>Minute</key><integer>40</integer></dict>
  <key>StandardOutPath</key>
  <string>@DEVTOOLS_DIR@/out/arch-evidence-freshness/launchd.log</string>
  <key>StandardErrorPath</key>
  <string>@DEVTOOLS_DIR@/out/arch-evidence-freshness/launchd.log</string>
</dict>
</plist>
```

- [ ] **Step 3: CLAUDE.md** — add row to the "Tools" table:

```
| `check-arch-evidence-freshness.py` | drift of steward vendored prograph schemas + freshness of WS-005 evidence; `--read` — expiry ⇒ unknown |
```

- [ ] **Step 4: Live smoke test** (real workspace, network required):

```
python3 ./check-arch-evidence-freshness.py --workspace ..
python3 ./check-arch-evidence-freshness.py --read
```

Expected: the run prints an honest status (clean — or real findings, then read and evaluate, do not suppress), `--read` returns 0/1 consistently. `make arch-freshness` and `make arch-freshness-read` work from the devtools directory.

- [ ] **Step 5: Commit** — `git commit -m "feat: make targets, launchd template (interim) and CLAUDE.md row"`

---

### Task 10: Final — full suite, PR

- [ ] **Step 1:** `uv run --frozen pytest -v` — full suite green (including existing characterization tests).
- [ ] **Step 2:** Push branch, `gh pr create` with body: what was done, compliance with `@id:arch-evidence-freshness-watch` acceptance (4 synthetic cases + reader tests + crash path), what is NOT closed — "two scheduled runs" (operational acceptance after merge and `make arch-freshness-schedule`; TODO item stays open until then).
- [ ] **Step 3:** Work through Copilot review; merge — human.

## Self-Review

- TODO item acceptance is covered: drift (Task 4/6), stale (Task 5), unavailable (Task 3/6), added-under-excluded-name (Task 4), reader "expiry ⇒ unknown" (Task 7), dedup key `arch-evidence-freshness-watch:<class>` (Task 8), status file with all item fields — host/started/completed/next_expected_at/pins/status/version (Task 6), launchd interim (Task 9). "Two scheduled runs" — operational acceptance, named in PR body (Task 10), TODO item not closed by this PR.
- Status layers separated: `overall()` knows only 4 classes; `unknown` exists solely in `read_status`.
- Types consistent: `Finding.cls` serialized as `class` via `as_json`; `run_sensor` — only writer of the status file; `read_status(path, now) -> int` matches between Task 6 (call in `main`) and Task 7 (definition).
- two-contract-guarantees pitfall closed: comparison with `origin/<default>` by SHA from `ls-remote`, local checkout not involved; Task 3 test explicitly checks "sees canon-HEAD, not the stale clone".
- dispatcher#110 pitfall closed: crash → 4, not 1; Task 6 test checks both the code and the untouched status file.
