# E2: Need Stage Invoked From a Run — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `make spec-loop … ARGS='--need --frame customer --stakeholder <role>'` starts a discovery interview from a run, halts in persistent `waiting_interview`, resumes on a repeat of the same command, and passes the finished brief into the pipeline by way of E1.

**Architecture:** The stage lives inside the runner (`_step_interview` before `_step_branch`), session coordinates are in `RunState.interview`, discovery calls go through three `Ops` port methods with a unified `DiscoveryReply` form; pure logic (transport contract, join verification, printable commands) is extracted into a new module `governance/interview.py` without side effects. `spec_loop` adds need-flag preflight, `--new-run --ws-id`, and a dispatcher for two new statuses.

**Tech Stack:** Python 3.12, stdlib (`json`, `shlex`, `os.replace`), pytest, existing `governance.brief_input`, `governance.run_state`, `governance.runner`, `governance.spec_loop`, `governance.ops`; neighbor's discovery CLI via `uv run --frozen --project`.

**Spec:** `docs/superpowers/specs/2026-09-15-need-stage-design.md` (accepted) + three clarifications from PR #244 comment (roles on attach — set `participant_role`; `--new-run` without ambiguity guard; `traces_to` for customer — without path elements), incorporated into the spec as revision 5 in Task 11.

## Global Constraints

- Only the customer route is executed; `--frame engineer` refuses **before run-id** with text "engineer route awaits discovery#49" (spec D6). The `discovery_start` port already accepts `upstream_path: str | None` and refuses on a non-empty value with the same text.
- Direct writes to `$DISCOVERY_HOME` and reading `header.json` are forbidden; verifications — only against the public envelope and rendered brief.
- `discovery start` — exactly once per run; repeat with an existing ledger — only `status` (orphan-attach — `brief` to tmp first).
- All need-flags (`--frame`, `--stakeholder`, `--traces-to`, `--session`, `--new-run`) without `--need` — refusal; `--brief`/legacy unchanged.
- Discovery codes: `1 > 2 > 20 > 10 > 11 > 0`; `code = process.returncode` for a valid contract, otherwise synthetic `1` with canonical synthetic envelope.
- Printable commands — via `shlex.quote`.
- Tests by layers: runner+FakeOps, spec_loop, RealOps, opt-in smoke. Negative controls on three guards: role verification on attach, `brief` code 0 requirement, byte comparison on recovery.
- CI commands: `uv run --frozen pytest -q`; `uv run --frozen --group governance pytest tests/test_governance_steward_surface.py tests/test_governance_stale_adapter.py tests/test_governance_bundle_state.py -q`; `make plan-check-selftest`; `make plan-check`.
- Commits — with `Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>`. Branch `feat/need-stage` from `master`.

---

## File Structure

| file | responsibility |
|---|---|
| `governance/interview.py` (create) | pure helpers: `DiscoveryReply`, `parse_reply` (transport contract), `InterviewSpec`, `answer_command`/`supersede_template`, `attach_findings` (join verification by brief), `H1` |
| `governance/run_state.py` (modify) | field `interview: dict \| None`, parameter `new_run(interview=…)` |
| `governance/ops.py` (modify) | protocol `Ops.discovery_start/status/brief`, `RealOps` — argv + `parse_reply` |
| `governance/runner.py` (modify) | `start(..., interview_spec=…)`, `_step_interview`, handling `waiting_interview`/`stopped_interview` in `resume`, `attach_session` |
| `governance/spec_loop.py` (modify) | need-flags and preflight, `--new-run --ws-id`, dispatcher for new statuses, hints |
| `tests/test_governance_interview.py` (create) | helpers and transport |
| `tests/test_governance_runner.py` (modify) | state machine, crash-recovery, attach |
| `tests/test_governance_spec_loop.py` (modify) | CLI-preflight, dispatcher, `--new-run` |
| `tests/test_governance_ops.py` (modify) | argv for three commands |
| `tests/test_discovery_smoke.py` (create) | opt-in smoke with real discovery |
| `docs/superpowers/specs/2026-09-15-need-stage-design.md` (modify) | revision 5 |
| `TODO.md` (modify) | status of item `spec-loop-need-stage` |

---

### Task 1: `governance/interview.py` — `DiscoveryReply` and Transport Contract

**Files:**
- Create: `governance/interview.py`
- Test: `tests/test_governance_interview.py`

**Interfaces:**
- Produces: `DiscoveryReply(code: int, envelope: dict, stderr: str)` (frozen dataclass); `parse_reply(returncode: int, stdout: str, stderr: str) -> DiscoveryReply`; constant `SYNTHETIC_REASON_PREFIX = "discovery boundary:"`; `KNOWN_CODES = (0, 1, 2, 10, 11, 20)`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_governance_interview.py
from __future__ import annotations

import json

import pytest

from governance import interview


def _envelope(**over):
    base = {
        "lifecycle": "awaiting_input", "gate": "unknown", "readiness": "unknown",
        "next_action": {"session_id": "s-1", "question_id": "Q-01",
                        "coverage_key": "goals", "question_text": "?"},
        "findings": [], "readiness_findings": [],
        "operation": {"status": "ok", "reason": ""},
    }
    base.update(over)
    return base


def test_valid_contract_keeps_process_returncode() -> None:
    reply = interview.parse_reply(20, json.dumps(_envelope()), "")
    assert reply.code == 20
    assert reply.envelope["next_action"]["session_id"] == "s-1"


@pytest.mark.parametrize("stdout", ["", "not json", "[1,2]", "42"])
def test_unparsable_or_non_object_stdout_is_synthetic_one(stdout: str) -> None:
    reply = interview.parse_reply(0, stdout, "boom")
    assert reply.code == 1
    assert reply.envelope["operation"]["status"] == "unknown"
    assert reply.envelope["operation"]["reason"].startswith(
        interview.SYNTHETIC_REASON_PREFIX
    )
    assert reply.envelope["lifecycle"] == "unknown"
    assert reply.stderr == "boom"


def test_missing_required_field_is_synthetic_one() -> None:
    env = _envelope()
    del env["readiness_findings"]
    reply = interview.parse_reply(20, json.dumps(env), "")
    assert reply.code == 1
    assert "readiness_findings" in reply.envelope["operation"]["reason"]


def test_unknown_returncode_is_synthetic_one() -> None:
    reply = interview.parse_reply(7, json.dumps(_envelope()), "")
    assert reply.code == 1
    assert "7" in reply.envelope["operation"]["reason"]


def test_code_20_without_session_or_question_is_synthetic_one() -> None:
    env = _envelope(next_action={"question_id": "Q-01"})
    reply = interview.parse_reply(20, json.dumps(env), "")
    assert reply.code == 1
    assert "session_id" in reply.envelope["operation"]["reason"]


def test_synthetic_envelope_has_protocol_shape() -> None:
    reply = interview.parse_reply(0, "", "")
    assert set(reply.envelope) == set(interview.REQUIRED_FIELDS)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --frozen pytest -q tests/test_governance_interview.py`
Expected: FAIL — `ModuleNotFoundError: governance.interview`

- [ ] **Step 3: Write minimal implementation**

```python
# governance/interview.py
"""Need stage (E2): pure helpers without side effects.

Spec: docs/superpowers/specs/2026-09-15-need-stage-design.md.
Transport contract (§6): `code = process.returncode` for a valid
discovery contract; any invalid form — synthetic 1 with a canonical
synthetic envelope of the protocol shape. This is a boundary consistency check,
NOT a second evaluator of the neighbor's `protocol.exit_code`.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

KNOWN_CODES: tuple[int, ...] = (0, 1, 2, 10, 11, 20)
REQUIRED_FIELDS: tuple[str, ...] = (
    "lifecycle", "gate", "readiness", "next_action",
    "findings", "readiness_findings", "operation",
)
SYNTHETIC_REASON_PREFIX = "discovery boundary:"


@dataclass(frozen=True)
class DiscoveryReply:
    """Response from one discovery CLI call after boundary check."""

    code: int
    envelope: dict
    stderr: str


def synthetic_envelope(reason: str) -> dict:
    """Canonical envelope for synthetic code 1 (protocol shape)."""
    return {
        "lifecycle": "unknown", "gate": "unknown", "readiness": "unknown",
        "next_action": {}, "findings": [], "readiness_findings": [],
        "operation": {
            "status": "unknown",
            "reason": f"{SYNTHETIC_REASON_PREFIX} {reason}",
        },
    }


def parse_reply(returncode: int, stdout: str, stderr: str) -> DiscoveryReply:
    """Boundary check: valid contract -> process code, otherwise synthetic 1."""
    try:
        envelope = json.loads(stdout) if stdout.strip() else None
    except json.JSONDecodeError as exc:
        return DiscoveryReply(1, synthetic_envelope(f"stdout is not JSON ({exc})"), stderr)
    if not isinstance(envelope, dict):
        return DiscoveryReply(1, synthetic_envelope("stdout is not a JSON object"), stderr)
    missing = [f for f in REQUIRED_FIELDS if f not in envelope]
    if missing:
        return DiscoveryReply(
            1, synthetic_envelope(f"missing required fields {missing}"), stderr
        )
    if returncode not in KNOWN_CODES:
        return DiscoveryReply(
            1, synthetic_envelope(f"unknown code {returncode}"), stderr
        )
    if returncode == 20:
        action = envelope.get("next_action")
        if not isinstance(action, dict) or not all(
            isinstance(action.get(k), str) and action.get(k)
            for k in ("session_id", "question_id")
        ):
            return DiscoveryReply(
                1,
                synthetic_envelope(
                    "code 20 without next_action.session_id/question_id"
                ),
                stderr,
            )
    return DiscoveryReply(returncode, envelope, stderr)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run --frozen pytest -q tests/test_governance_interview.py`
Expected: PASS (6 tests)

- [ ] **Step 5: Commit**

```bash
git add governance/interview.py tests/test_governance_interview.py
git commit -m "feat(interview): DiscoveryReply and discovery boundary transport contract (E2, Task 1)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>"
```

---

### Task 2: `interview.py` — Coordinates, Printable Commands, Attach Verification

**Files:**
- Modify: `governance/interview.py`
- Test: `tests/test_governance_interview.py`

**Interfaces:**
- Produces: `InterviewSpec(frame: str, stakeholder_role: str, target: str, traces_to: str | None, upstream_blob: str | None)` with method `as_state() -> dict` (all fields + `session_id: None`, `brief_rel: "brief-input/00-discovery/brief.md"`, `started_at`, `completed_at: None`); `answer_command(session_id, role, answer_file="answer.yaml") -> str`; `supersede_template(session_id, role) -> str` (contains literal `<QUESTION_ID>`); `h1_line(target, frame) -> str`; `attach_findings(brief_text: str, spec: InterviewSpec) -> list[str]` (empty = match); `brief_coordinate_findings(brief_text, spec) -> list[str]` (no roles — standard `brief` 0 path).

- [ ] **Step 1: Write the failing tests**

```python
# add to tests/test_governance_interview.py
import shlex
import yaml  # already a devtools dependency (used by governance)


def _spec(**over):
    base = dict(frame="customer", stakeholder_role="product owner",
                target="owner/alpha", traces_to=None, upstream_blob=None)
    base.update(over)
    return interview.InterviewSpec(**base)


def _brief(frame="customer", target="owner/alpha", roles=(), traces=()):
    meta = {"interview": {"frame": frame,
                          "sessions": [{"participant_role": r} for r in roles]},
            "traces_to": list(traces), "status": "draft"}
    return (
        "---\n" + yaml.safe_dump(meta, allow_unicode=True) + "---\n\n"
        + interview.h1_line(target, frame) + "\n\n## Goals\n"
    )


def test_answer_command_is_shell_safe() -> None:
    cmd = interview.answer_command("s-1", "product owner", "my answer.yaml")
    assert cmd.startswith("discovery answer --session s-1 --role ")
    assert shlex.split(cmd)[shlex.split(cmd).index("--role") + 1] == "product owner"
    assert "--file" in cmd and "my answer.yaml" in shlex.split(cmd)


def test_supersede_template_keeps_question_placeholder() -> None:
    cmd = interview.supersede_template("s-1", "qa")
    assert "--question <QUESTION_ID>" in cmd and "--supersede" in cmd


def test_attach_accepts_empty_or_exact_role_set() -> None:
    spec = _spec()
    assert interview.attach_findings(_brief(), spec) == []
    assert interview.attach_findings(_brief(roles=("product owner",)), spec) == []
    # same participant twice in the list is not allowed by the render, but
    # roles set <= {stakeholder} is the contract criterion, not the render
    assert interview.attach_findings(
        _brief(roles=("product owner", "product owner")), spec
    ) == []


def test_attach_rejects_foreign_or_extra_role() -> None:
    spec = _spec()
    assert interview.attach_findings(_brief(roles=("qa",)), spec)
    assert interview.attach_findings(_brief(roles=("product owner", "qa")), spec)


def test_attach_rejects_h1_frame_and_traces_mismatch() -> None:
    spec = _spec()
    assert interview.attach_findings(_brief(target="owner/beta"), spec)
    assert interview.attach_findings(_brief(frame="engineer"), spec)
    # customer: path element in traces_to — mismatch (like E1)
    assert interview.attach_findings(_brief(traces=("up.md",)), spec)
    # KB references for customer are valid
    assert interview.attach_findings(_brief(traces=("[[kb-note]]",)), spec) == []


def test_brief_coordinates_ignore_roles() -> None:
    spec = _spec()
    assert interview.brief_coordinate_findings(_brief(roles=("qa",)), spec) == []
    assert interview.brief_coordinate_findings(_brief(target="owner/beta"), spec)


def test_engineer_traces_must_equal_recorded_ref() -> None:
    spec = _spec(frame="engineer", traces_to="customer.md")
    assert interview.brief_coordinate_findings(
        _brief(frame="engineer", traces=("customer.md",)), spec) == []
    assert interview.brief_coordinate_findings(
        _brief(frame="engineer", traces=("other.md",)), spec)
    assert interview.brief_coordinate_findings(
        _brief(frame="engineer", traces=()), spec)


def test_as_state_carries_pins_and_no_session() -> None:
    st = _spec().as_state()
    assert st["session_id"] is None and st["completed_at"] is None
    assert st["brief_rel"] == "brief-input/00-discovery/brief.md"
    assert st["stakeholder_role"] == "product owner"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --frozen pytest -q tests/test_governance_interview.py`
Expected: FAIL — `AttributeError: module 'governance.interview' has no attribute 'InterviewSpec'`

- [ ] **Step 3: Write minimal implementation**

```python
# add to governance/interview.py
import re
import shlex
from datetime import datetime, timezone

import yaml

BRIEF_REL = "brief-input/00-discovery/brief.md"
_FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n", re.S)


@dataclass(frozen=True)
class InterviewSpec:
    """Interview coordinates fixed at start (spec §4)."""

    frame: str
    stakeholder_role: str
    target: str
    traces_to: str | None
    upstream_blob: str | None

    def as_state(self) -> dict:
        return {
            "session_id": None,
            "frame": self.frame,
            "stakeholder_role": self.stakeholder_role,
            "target": self.target,
            "traces_to": self.traces_to,
            "upstream_blob": self.upstream_blob,
            "brief_rel": BRIEF_REL,
            "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "completed_at": None,
        }

    @classmethod
    def from_state(cls, st: dict) -> "InterviewSpec":
        return cls(
            frame=st["frame"], stakeholder_role=st["stakeholder_role"],
            target=st["target"], traces_to=st.get("traces_to"),
            upstream_blob=st.get("upstream_blob"),
        )


def h1_line(target: str, frame: str) -> str:
    """Exact H1 form of the discovery render (`render.py:371`)."""
    return f"# Discovery Brief — {target} ({frame}-frame)"


def answer_command(session_id: str, role: str, answer_file: str = "answer.yaml") -> str:
    """Exact stakeholder answer command (D1); shell-safe."""
    return " ".join([
        "discovery", "answer", "--session", shlex.quote(session_id),
        "--role", shlex.quote(role), "--file", shlex.quote(answer_file),
    ])


def supersede_template(session_id: str, role: str) -> str:
    """Re-answer template for 10/11: human substitutes question_id."""
    return " ".join([
        "discovery", "answer", "--session", shlex.quote(session_id),
        "--role", shlex.quote(role), "--question", "<QUESTION_ID>",
        "--supersede", "--file", shlex.quote("answer.yaml"),
    ])


def _parse_brief(text: str) -> tuple[dict, str | None]:
    """(frontmatter, first H1 line) — no contract validation."""
    m = _FRONTMATTER_RE.match(text)
    meta = yaml.safe_load(m.group(1)) if m else {}
    if not isinstance(meta, dict):
        meta = {}
    h1 = next((ln for ln in text.splitlines() if ln.startswith("# ")), None)
    return meta, h1


def _traces(meta: dict) -> list[str]:
    raw = meta.get("traces_to") or []
    return [raw] if isinstance(raw, str) else [t for t in raw if isinstance(t, str)]


def _is_path_ref(ref: str) -> bool:
    return ref.endswith(".md") and not ref.startswith("[[")


def brief_coordinate_findings(brief_text: str, spec: InterviewSpec) -> list[str]:
    """Check H1 / frame / traces_to — standard `brief` 0 path (no roles: D3)."""
    meta, h1 = _parse_brief(brief_text)
    findings: list[str] = []
    expected_h1 = h1_line(spec.target, spec.frame)
    if h1 != expected_h1:
        findings.append(f"H1 {h1!r} != {expected_h1!r}")
    frame = (meta.get("interview") or {}).get("frame") if isinstance(
        meta.get("interview"), dict) else None
    if frame != spec.frame:
        findings.append(f"interview.frame {frame!r} != {spec.frame!r}")
    paths = [t for t in _traces(meta) if _is_path_ref(t)]
    if spec.frame == "customer" and paths:
        findings.append(f"customer-brief with path traces_to {paths!r}")
    if spec.frame == "engineer" and paths != [spec.traces_to]:
        findings.append(f"traces_to {paths!r} != [{spec.traces_to!r}]")
    return findings


def attach_findings(brief_text: str, spec: InterviewSpec) -> list[str]:
    """Check on `--session` attach: coordinates + roles (§5.3)."""
    findings = brief_coordinate_findings(brief_text, spec)
    meta, _ = _parse_brief(brief_text)
    sessions = (meta.get("interview") or {}).get("sessions") or []
    roles = {
        s.get("participant_role") for s in sessions if isinstance(s, dict)
    }
    if not roles <= {spec.stakeholder_role}:
        findings.append(
            f"participant roles {sorted(r for r in roles if r)!r} not subset of "
            f"{{{spec.stakeholder_role!r}}}"
        )
    return findings
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run --frozen pytest -q tests/test_governance_interview.py`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add governance/interview.py tests/test_governance_interview.py
git commit -m "feat(interview): InterviewSpec, shell-safe answer commands, coordinate and attach verification (E2, Task 2)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>"
```

---

### Task 3: `RunState.interview`

**Files:**
- Modify: `governance/run_state.py` (fields of `RunState` after `disp_anchor_dir`; `new_run`)
- Test: `tests/test_governance_run_state.py`

**Interfaces:**
- Produces: `RunState.interview: dict | None = None`; `new_run(..., interview: dict | None = None)`.

- [ ] **Step 1: Write the failing test**

```python
# add to tests/test_governance_run_state.py
def test_new_run_carries_interview_state_and_old_ledgers_load(runs_root) -> None:
    from governance import run_state as rs
    st = rs.new_run(
        subject="s", repo="alpha", repo_slug="o/alpha", ws_id="WS-1",
        target_dir="/tmp/x", bundle_dir="spec",
        profile="profiles/team-exp.yaml", run_id="r-int",
        interview={"session_id": None, "frame": "customer"},
    )
    rs.save(st)
    assert rs.load("r-int").interview == {"session_id": None, "frame": "customer"}
    # old run.json without the field loads via default
    raw = (rs.run_dir("r-int") / "run.json").read_text(encoding="utf-8")
    import json
    data = json.loads(raw); del data["interview"]
    (rs.run_dir("r-int") / "run.json").write_text(json.dumps(data), encoding="utf-8")
    assert rs.load("r-int").interview is None
```

(If the file has no `runs_root` fixture — copy from `tests/test_governance_runner.py:438`: `monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")`.)

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run --frozen pytest -q tests/test_governance_run_state.py -k interview_state`
Expected: FAIL — `TypeError: new_run() got an unexpected keyword argument 'interview'`

- [ ] **Step 3: Write minimal implementation**

```python
# governance/run_state.py — after field disp_anchor_dir in RunState:
    # Need stage coordinates (E2, spec §4): session_id, frame,
    # stakeholder_role, target, traces_to, upstream_blob, brief_rel,
    # started_at, completed_at. None — run without interview (E1/legacy).
    interview: dict | None = None

# in new_run: parameter
    interview: dict | None = None,
# and in RunState(...) constructor: interview=interview,
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run --frozen pytest -q tests/test_governance_run_state.py`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add governance/run_state.py tests/test_governance_run_state.py
git commit -m "feat(run_state): interview field (E2, Task 3)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>"
```

---

### Task 4: `Ops.discovery_*` Port and `RealOps`

**Files:**
- Modify: `governance/ops.py` (protocol `Ops` next to `author_disp`; `RealOps` after `author_disp`)
- Test: `tests/test_governance_ops.py`

**Interfaces:**
- Produces:
  ```python
  def discovery_start(self, frame: str, target: str, traces_to: str | None,
                      upstream_path: str | None, cwd: str) -> interview.DiscoveryReply
  def discovery_status(self, session_id: str, cwd: str) -> interview.DiscoveryReply
  def discovery_brief(self, session_id: str, out_path: str, cwd: str) -> interview.DiscoveryReply
  ```
  `cwd` — run directory (`run_dir`). `ENGINEER_BLOCKED = "engineer route awaiting discovery#49 (upstream accept at start)"`.

- [ ] **Step 1: Write the failing tests**

```python
# add to tests/test_governance_ops.py (using ops_mod, RealOps, monkeypatch as in the file)
def _capture(monkeypatch, returncode=20, stdout=None):
    from types import SimpleNamespace
    seen: list[dict] = []
    payload = stdout if stdout is not None else json.dumps({
        "lifecycle": "awaiting_input", "gate": "unknown", "readiness": "unknown",
        "next_action": {"session_id": "s-9", "question_id": "Q-01"},
        "findings": [], "readiness_findings": [],
        "operation": {"status": "ok", "reason": ""}})

    def fake_run(argv, **kwargs):
        seen.append({"argv": list(argv), **kwargs})
        return SimpleNamespace(returncode=returncode, stdout=payload, stderr="")

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    return seen


def test_discovery_start_argv_and_boundary(monkeypatch, tmp_path):
    seen = _capture(monkeypatch)
    reply = RealOps().discovery_start("customer", "o/alpha", None, None, str(tmp_path))
    argv = seen[0]["argv"]
    assert argv[:5] == ["uv", "run", "--frozen", "--project",
                        str(ops_mod.DEVTOOLS_ROOT.parent / "discovery")]
    assert argv[5:] == ["discovery", "start", "--frame", "customer", "--target", "o/alpha"]
    assert seen[0]["cwd"] == str(tmp_path)
    assert seen[0]["capture_output"] is True and seen[0]["text"] is True
    assert reply.code == 20 and reply.envelope["next_action"]["session_id"] == "s-9"


def test_discovery_start_engineer_traces_to_argv(monkeypatch, tmp_path):
    seen = _capture(monkeypatch)
    RealOps().discovery_start("engineer", "o/alpha", "customer.md", None, str(tmp_path))
    assert seen[0]["argv"][-2:] == ["--traces-to", "customer.md"]


def test_discovery_start_refuses_upstream_until_inbox(monkeypatch, tmp_path):
    seen = _capture(monkeypatch)
    reply = RealOps().discovery_start(
        "engineer", "o/alpha", "customer.md", str(tmp_path / "customer.md"), str(tmp_path))
    assert seen == []  # neighbor not called
    assert reply.code == 1 and "discovery#49" in reply.envelope["operation"]["reason"]


def test_discovery_status_and_brief_argv(monkeypatch, tmp_path):
    seen = _capture(monkeypatch, returncode=0, stdout=json.dumps({
        "lifecycle": "complete", "gate": "pass", "readiness": "ready",
        "next_action": {}, "findings": [], "readiness_findings": [],
        "operation": {"status": "ok", "reason": ""}}))
    RealOps().discovery_status("s-9", str(tmp_path))
    RealOps().discovery_brief("s-9", str(tmp_path / "out.md"), str(tmp_path))
    assert seen[0]["argv"][5:] == ["discovery", "status", "--session", "s-9"]
    assert seen[1]["argv"][5:] == ["discovery", "brief", "--session", "s-9",
                                   "--out", str(tmp_path / "out.md")]


def test_discovery_reply_is_synthetic_on_bad_stdout(monkeypatch, tmp_path):
    _capture(monkeypatch, returncode=0, stdout="garbage")
    reply = RealOps().discovery_status("s-9", str(tmp_path))
    assert reply.code == 1
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --frozen pytest -q tests/test_governance_ops.py -k discovery`
Expected: FAIL — `AttributeError: 'RealOps' object has no attribute 'discovery_start'`

- [ ] **Step 3: Write minimal implementation**

```python
# governance/ops.py — import at top alongside other governance imports:
from governance import interview as _interview

ENGINEER_BLOCKED = "engineer route awaiting discovery#49 (upstream accept at start)"

# in class Ops(Protocol), after author_disp:
    def discovery_start(
        self, frame: str, target: str, traces_to: str | None,
        upstream_path: str | None, cwd: str,
    ) -> _interview.DiscoveryReply: ...

    def discovery_status(self, session_id: str, cwd: str) -> _interview.DiscoveryReply: ...

    def discovery_brief(
        self, session_id: str, out_path: str, cwd: str
    ) -> _interview.DiscoveryReply: ...

# in class RealOps, after author_disp:
    def _discovery(self, args: list[str], cwd: str) -> _interview.DiscoveryReply:
        """One call to the neighbor's discovery CLI + boundary check (spec §6).

        `--frozen --project`: same approach as disputatio (`author_disp`).
        stdout captured in full — one envelope per call; stderr
        preserved for diagnostics but not part of the contract.
        """
        argv = [
            "uv", "run", "--frozen", "--project",
            str(DEVTOOLS_ROOT.parent / "discovery"), "discovery", *args,
        ]
        done = subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
        return _interview.parse_reply(done.returncode, done.stdout, done.stderr)

    def discovery_start(
        self, frame: str, target: str, traces_to: str | None,
        upstream_path: str | None, cwd: str,
    ) -> _interview.DiscoveryReply:
        """`discovery start`. `upstream_path` — durable copy from run_dir; until
        discovery#49 the neighbor does not accept upstream — refusal BEFORE call,
        with the same text as spec-loop preflight (port unchanged after unblocking)."""
        if upstream_path is not None:
            return _interview.DiscoveryReply(
                1, _interview.synthetic_envelope(ENGINEER_BLOCKED), ""
            )
        args = ["start", "--frame", frame, "--target", target]
        if traces_to:
            args += ["--traces-to", traces_to]
        return self._discovery(args, cwd)

    def discovery_status(self, session_id: str, cwd: str) -> _interview.DiscoveryReply:
        return self._discovery(["status", "--session", session_id], cwd)

    def discovery_brief(
        self, session_id: str, out_path: str, cwd: str
    ) -> _interview.DiscoveryReply:
        return self._discovery(
            ["brief", "--session", session_id, "--out", out_path], cwd
        )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run --frozen pytest -q tests/test_governance_ops.py -k discovery`
Expected: PASS (5 tests)

- [ ] **Step 5: Commit**

```bash
git add governance/ops.py tests/test_governance_ops.py
git commit -m "feat(ops): discovery_start/status/brief port with boundary check; upstream until discovery#49 — refusal (E2, Task 4)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>"
```

---

### Task 5: `runner.start(interview_spec=...)` — Interview Start Without Branch

**Files:**
- Modify: `governance/runner.py` (`start`, `advance` — first step `_step_interview`), `tests/test_governance_runner.py` (`FakeOps`)
- Test: `tests/test_governance_runner.py`

**Interfaces:**
- Consumes: `interview.InterviewSpec`, `interview.DiscoveryReply`, `Ops.discovery_*` (Tasks 1-4).
- Produces: `start(..., interview_spec: interview.InterviewSpec | None = None)`; `_step_interview(state, ops) -> bool`; `FakeOps.discovery: list[tuple[str, interview.DiscoveryReply]]` — reply queue `("start"|"status"|"brief", reply)`; `FakeOps.discovery_calls: list[tuple]`; statuses `"waiting_interview"`, `"stopped_interview"`; `INTERVIEW_START = "interview-start"`, `INTERVIEW_BRIEF = "interview-brief"`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_governance_runner.py — extend FakeOps (fields + methods):
    discovery: list[tuple[str, Any]] = field(default_factory=list)
    discovery_calls: list[tuple] = field(default_factory=list)

    def _discovery_reply(self, kind: str):
        assert self.discovery and self.discovery[0][0] == kind, (
            f"unexpected discovery call {kind!r}; queue {self.discovery!r}")
        return self.discovery.pop(0)[1]

    def discovery_start(self, frame, target, traces_to, upstream_path, cwd):
        self.discovery_calls.append(("start", frame, target, traces_to, upstream_path))
        return self._discovery_reply("start")

    def discovery_status(self, session_id, cwd):
        self.discovery_calls.append(("status", session_id))
        return self._discovery_reply("status")

    def discovery_brief(self, session_id, out_path, cwd):
        self.discovery_calls.append(("brief", session_id, out_path))
        reply = self._discovery_reply("brief")
        # stand writes artifact on codes 0/10/11/20, like the neighbor
        if reply.code in (0, 10, 11, 20):
            Path(out_path).write_text(self.brief_text, encoding="utf-8")
        return reply

    brief_text: str = ""

# module helpers (next to _start_kwargs):
from governance import interview as iv

def _reply(code, **over):
    env = {"lifecycle": "awaiting_input", "gate": "unknown", "readiness": "unknown",
           "next_action": {"session_id": "s-1", "question_id": "Q-01"},
           "findings": [], "readiness_findings": [],
           "operation": {"status": "ok", "reason": ""}}
    if code == 0:
        env.update(lifecycle="complete", gate="pass", readiness="ready", next_action={})
    if code in (10, 11):
        env.update(lifecycle="complete", gate="fail" if code == 10 else "pass",
                   readiness="incomplete", next_action={},
                   findings=[{"rule": "GC-04", "message": "x"}])
    if code in (1, 2):
        env.update(lifecycle="unknown", operation={"status": "refused", "reason": "boom"})
    env.update(over)
    return iv.DiscoveryReply(code, env, "")

def _need_spec(**over):
    base = dict(frame="customer", stakeholder_role="po", target="owner/alpha",
                traces_to=None, upstream_blob=None)
    base.update(over)
    return iv.InterviewSpec(**base)


def test_need_start_20_waits_without_branch(tmp_path, runs_root) -> None:
    ops = FakeOps(discovery=[("start", _reply(20))])
    state = runner.start(**_start_kwargs(tmp_path, "r-need-1", ops), interview_spec=_need_spec())
    assert state.status == "waiting_interview"
    assert state.interview["session_id"] == "s-1"
    assert state.ops["interview-start"]["status"] == "completed"
    assert ops.discovery_calls == [("start", "customer", "owner/alpha", None, None)]
    assert not any(c[0] in ("is_dirty", "ensure_branch") for c in ops.calls)
    assert state.branch == ""
    assert rs.load("r-need-1").status == "waiting_interview"


@pytest.mark.parametrize("code", [1, 2, 0, 10, 11])
def test_need_start_non_20_stops_without_session(tmp_path, runs_root, code) -> None:
    ops = FakeOps(discovery=[("start", _reply(code))])
    state = runner.start(**_start_kwargs(tmp_path, f"r-need-{code}", ops),
                         interview_spec=_need_spec())
    assert state.status == "stopped_interview"
    assert state.interview["session_id"] is None
    assert state.ops["interview-start"]["status"] == "started"
    assert not any(c[0] in ("is_dirty", "ensure_branch") for c in ops.calls)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --frozen pytest -q tests/test_governance_runner.py -k need_start`
Expected: FAIL — `TypeError: start() got an unexpected keyword argument 'interview_spec'`

- [ ] **Step 3: Write minimal implementation**

```python
# governance/runner.py — import:
from governance import interview as iv

INTERVIEW_START = "interview-start"
INTERVIEW_BRIEF = "interview-brief"

# start(): parameter `interview_spec: iv.InterviewSpec | None = None`.
# Mutual exclusion check — NEXT TO validate_merge_authority/
# validate_author_backend, BEFORE _reserve_run_id (otherwise refusal
# leaves an empty run.json stub; start() — public API):
    if interview_spec is not None and brief_source is not None:
        raise ValueError("--need and --brief are mutually exclusive")
# new_run(...):
    state = new_run(..., brief=brief_descriptor,
                    interview=interview_spec.as_state() if interview_spec else None)

# advance(): steps = (_step_interview, _step_branch, ...)

def _interview_stop(state: RunState, reason: str) -> bool:
    """Persistent stop of Need stage; coordinates and session_id are not modified."""
    print(f"_step_interview: {reason}")
    state.status = "stopped_interview"
    save(state)
    return False


def _print_answer_hint(state: RunState, reply: iv.DiscoveryReply) -> None:
    action = reply.envelope.get("next_action", {})
    print(f"_step_interview: question {action.get('question_id')}: "
          f"{action.get('question_text', '')}")
    print("answer outside spec-loop and repeat the command:")
    print("  " + iv.answer_command(
        state.interview["session_id"], state.interview["stakeholder_role"]))


def _step_interview(state: RunState, ops: Ops) -> bool:
    """S0.5 — Need stage (spec §5). Run without interview passes through."""
    if state.interview is None or state.interview.get("completed_at"):
        return True
    spec = iv.InterviewSpec.from_state(state.interview)
    cwd = str(run_dir(state.run_id))
    if op_status(state, INTERVIEW_START) != "completed":
        if state.interview.get("session_id") is None and op_status(
            state, INTERVIEW_START) == "started":
            # orphan: session may have been created without being recorded — no discovery call
            state.status = "stopped_interview"
            save(state)
            print("_step_interview: session may have been created without being recorded — "
                  "attach it: --session <id>, or --new-run --ws-id <fresh-id>")
            return False
        _ensure_started(state, INTERVIEW_START)
        if spec.frame == "engineer" and spec.upstream_blob is None:
            return _interview_stop(state, ENGINEER_BLOCKED_TEXT)
        reply = ops.discovery_start(
            spec.frame, spec.target, spec.traces_to,
            _upstream_path(state, spec), cwd,
        )
        if reply.code != 20:
            return _interview_stop(
                state, f"start returned {reply.code}: "
                f"{reply.envelope['operation'].get('reason', '')}")
        state.interview["session_id"] = reply.envelope["next_action"]["session_id"]
        state.status = "waiting_interview"
        op_complete(state, INTERVIEW_START, session_id=state.interview["session_id"])
        _print_answer_hint(state, reply)
        return False
    return _interview_poll(state, ops, spec, cwd)   # Task 6


def _upstream_path(state: RunState, spec: iv.InterviewSpec) -> str | None:
    if spec.frame != "engineer":
        return None
    return str(run_dir(state.run_id) / "brief-input" / "00-discovery" / spec.traces_to)

ENGINEER_BLOCKED_TEXT = "engineer route awaiting discovery#49 (upstream accept at start)"
```

For now `_interview_poll` is a stub `return _interview_stop(state, "poll not implemented")` (Task 6 replaces it).

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run --frozen pytest -q tests/test_governance_runner.py -k need_start`
Expected: PASS (6 tests)

- [ ] **Step 5: Run the whole runner file to confirm no regressions**

Run: `uv run --frozen pytest -q tests/test_governance_runner.py`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add governance/runner.py tests/test_governance_runner.py
git commit -m "feat(runner): Need stage start — waiting_interview without branch; start!=20 — stopped_interview without session (E2, Task 5)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>"
```

---

### Task 6: `resume` and `status` Polling (20 / 10, 11 / 1, 2 / foreign session_id)

**Files:**
- Modify: `governance/runner.py` (`resume`, `_interview_poll`)
- Test: `tests/test_governance_runner.py`

**Interfaces:**
- Consumes: Task 5.
- Produces: `resume(run_id, ops)` for `waiting_interview`/`stopped_interview` (with recorded `session_id`) sets `running` and calls `advance` -> `_step_interview` -> `_interview_poll`; for `stopped_interview` without `session_id` returns state without calling discovery. `INTERVIEW_FINDINGS = "interview-findings.txt"`.

- [ ] **Step 1: Write the failing tests**

```python
def _waiting_run(tmp_path, runs_root, run_id, extra_replies):
    ops = FakeOps(discovery=[("start", _reply(20)), *extra_replies])
    state = runner.start(**_start_kwargs(tmp_path, run_id, ops), interview_spec=_need_spec())
    assert state.status == "waiting_interview"
    return ops, state


def test_status_20_from_waiting_keeps_ledger_bytes(tmp_path, runs_root, capsys) -> None:
    ops, _ = _waiting_run(tmp_path, runs_root, "r-w20", [("status", _reply(20))])
    before = (rs.run_dir("r-w20") / "run.json").read_bytes()
    state = runner.resume("r-w20", ops)
    assert state.status == "waiting_interview"
    assert (rs.run_dir("r-w20") / "run.json").read_bytes() == before
    assert "discovery answer --session s-1 --role po" in capsys.readouterr().out


def test_status_20_with_foreign_session_id_stops(tmp_path, runs_root) -> None:
    ops, _ = _waiting_run(tmp_path, runs_root, "r-w-foreign",
                          [("status", _reply(20, next_action={"session_id": "s-9", "question_id": "Q-02"}))])
    assert runner.resume("r-w-foreign", ops).status == "stopped_interview"


@pytest.mark.parametrize("code", [10, 11])
def test_status_10_11_stops_with_findings_and_template(tmp_path, runs_root, code, capsys) -> None:
    ops, _ = _waiting_run(tmp_path, runs_root, f"r-w{code}", [("status", _reply(code))])
    state = runner.resume(f"r-w{code}", ops)
    assert state.status == "stopped_interview"
    assert "GC-04" in (rs.run_dir(f"r-w{code}") / "interview-findings.txt").read_text()
    assert "--question <QUESTION_ID> --supersede" in capsys.readouterr().out


def test_stopped_then_status_20_returns_to_waiting(tmp_path, runs_root) -> None:
    ops, _ = _waiting_run(tmp_path, runs_root, "r-s20",
                          [("status", _reply(10)), ("status", _reply(20))])
    assert runner.resume("r-s20", ops).status == "stopped_interview"
    state = runner.resume("r-s20", ops)
    assert state.status == "waiting_interview"
    assert not (rs.run_dir("r-s20") / "interview-findings.txt").exists()


@pytest.mark.parametrize("code", [1, 2])
def test_status_1_2_stops_and_keeps_session(tmp_path, runs_root, code) -> None:
    ops, _ = _waiting_run(tmp_path, runs_root, f"r-e{code}", [("status", _reply(code))])
    state = runner.resume(f"r-e{code}", ops)
    assert state.status == "stopped_interview"
    assert state.interview["session_id"] == "s-1"


def test_orphan_stop_resume_does_not_call_discovery(tmp_path, runs_root, capsys) -> None:
    ops = FakeOps(discovery=[("start", _reply(2))])
    runner.start(**_start_kwargs(tmp_path, "r-orphan", ops), interview_spec=_need_spec())
    state = runner.resume("r-orphan", ops)
    assert state.status == "stopped_interview"
    assert [c for c in ops.discovery_calls if c[0] != "start"] == []
    assert "--session" in capsys.readouterr().out
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --frozen pytest -q tests/test_governance_runner.py -k "status_ or orphan_stop"`
Expected: FAIL (resume does not know new statuses / poll stub)

- [ ] **Step 3: Write minimal implementation**

```python
# runner.resume(): before `if state.status == "stopped_author":`
    if state.status in ("waiting_interview", "stopped_interview"):
        if state.interview and state.interview.get("session_id") is None:
            # orphan — no discovery call (§5.2)
            print("resume: Need stage without recorded session — attach it: "
                  "--session <id>, or --new-run --ws-id <fresh-id>")
            return state
        state.status = "running"
        save(state)
        return advance(state, ops)

INTERVIEW_FINDINGS = "interview-findings.txt"


def _interview_poll(state, ops, spec, cwd) -> bool:
    session_id = state.interview["session_id"]
    findings_file = run_dir(state.run_id) / INTERVIEW_FINDINGS
    if op_status(state, INTERVIEW_BRIEF) != "new":
        return _interview_publish(state, ops, spec, cwd)   # Task 7/8
    reply = ops.discovery_status(session_id, cwd)
    return _interview_after_reply(state, ops, spec, cwd, reply, "status")


def _interview_after_reply(state, ops, spec, cwd, reply, call) -> bool:
    """Common transition table for `status` and `brief` (§5.1)."""
    session_id = state.interview["session_id"]
    findings_file = run_dir(state.run_id) / INTERVIEW_FINDINGS
    reason = reply.envelope.get("operation", {}).get("reason", "")
    if reply.code == 20:
        next_action = reply.envelope.get("next_action", {})
        if next_action.get("session_id") != session_id:
            return _interview_stop(state, "next_action.session_id != recorded session")
        findings_file.unlink(missing_ok=True)
        state.ops.pop(INTERVIEW_BRIEF, None)
        state.status = "waiting_interview"
        save(state)
        _print_answer_hint(state, reply)
        return False
    if reply.code in (10, 11):
        findings_file.write_text(json.dumps(
            {"findings": reply.envelope["findings"],
             "readiness_findings": reply.envelope["readiness_findings"]},
            ensure_ascii=False, indent=2), encoding="utf-8")
        print("repeat answer for findings (substitute question_id yourself):")
        print("  " + iv.supersede_template(session_id, spec.stakeholder_role))
        return _interview_stop(state, f"{call} returned {reply.code}: findings in {findings_file}")
    if reply.code in (1, 2):
        return _interview_stop(state, f"{call} returned {reply.code}: {reason}")
    assert reply.code == 0
    if call == "status":
        return _interview_publish(state, ops, spec, cwd)   # Task 7
    return True  # brief 0 is handled by the caller (Task 7)
```

`import json` at the top of the file if not already there. `_interview_publish` is currently a stub `return _interview_stop(state, "publish not implemented")`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run --frozen pytest -q tests/test_governance_runner.py -k "status_ or orphan_stop or need_start"`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add governance/runner.py tests/test_governance_runner.py
git commit -m "feat(runner): resume of Need stage — status polling: 20 waits, 10/11 stop with findings, 1/2 stop, foreign session stop, orphan without call (E2, Task 6)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>"
```

---

### Task 7: Brief Publication — `status` 0 -> `brief` -> E1

**Files:**
- Modify: `governance/runner.py` (`_interview_publish`)
- Test: `tests/test_governance_runner.py`

**Interfaces:**
- Consumes: `brief_input.inspect_brief`, `iv.brief_coordinate_findings`, `_step_materialize_brief` (E1, unchanged).
- Produces: `_interview_publish(state, ops, spec, cwd) -> bool`; on success `state.brief`, `state.interview["completed_at"]`, `running`, continuation of S1.

- [ ] **Step 1: Write the failing tests**

```python
def _need_brief_text(target: str = "owner/alpha", roles=("po",)) -> str:
    """Brief as rendered by discovery: existing gate-passing
    `_need_brief_text()` of this module (tests/test_governance_runner.py:487)
    + H1 `iv.h1_line(target, "customer")` after frontmatter + `sessions` block,
    REPLACED with the given roles (empty tuple -> `sessions: []`)."""
    base = _customer_brief_text()
    old_sessions = "  sessions:\n    - participant_role: product-owner\n"
    assert base.count(old_sessions) == 1
    new_sessions = (
        "  sessions:\n" + "".join(f"    - participant_role: {r}\n" for r in roles)
        if roles else "  sessions: []\n"
    )
    text = base.replace(old_sessions, new_sessions)
    head, body = text.split("---\n\n", 1)
    return head + "---\n\n" + iv.h1_line(target, "customer") + "\n\n" + body


def test_status_0_brief_0_publishes_and_continues_by_e1(tmp_path, runs_root) -> None:
    ops = FakeOps(discovery=[("start", _reply(20)), ("status", _reply(0)), ("brief", _reply(0))],
                  brief_text=_need_brief_text(),
                  review_exit=0, facts=GREEN_PR_FACTS, files=GREEN_BUNDLE_FILES)
    runner.start(**_start_kwargs(tmp_path, "r-pub", ops), interview_spec=_need_spec())
    state = runner.resume("r-pub", ops)
    assert state.interview["completed_at"]
    assert state.brief and state.brief["frame"] == "customer"
    brief = rs.run_dir("r-pub") / "brief-input" / "00-discovery" / "brief.md"
    assert brief.exists() and not brief.with_name(".brief.tmp").exists()
    assert state.ops["interview-brief"]["status"] == "completed"
    # E1: source layer materialized into bundle and charter received brief_context
    assert state.ops["materialize-brief"]["status"] == "completed"
    assert any(c[0] == "author" and c[1] == "charter" for c in ops.calls)


def test_brief_20_returns_to_waiting_without_publish(tmp_path, runs_root) -> None:
    ops = FakeOps(discovery=[("start", _reply(20)), ("status", _reply(0)), ("brief", _reply(20))],
                  brief_text=_need_brief_text())
    runner.start(**_start_kwargs(tmp_path, "r-b20", ops), interview_spec=_need_spec())
    state = runner.resume("r-b20", ops)
    assert state.status == "waiting_interview" and state.brief is None
    d = rs.run_dir("r-b20") / "brief-input" / "00-discovery"
    assert not (d / "brief.md").exists() and not (d / ".brief.tmp").exists()
    assert "interview-brief" not in state.ops


@pytest.mark.parametrize("code", [10, 11, 1, 2])
def test_brief_non_zero_stops_without_publish(tmp_path, runs_root, code) -> None:
    ops = FakeOps(discovery=[("start", _reply(20)), ("status", _reply(0)), ("brief", _reply(code))],
                  brief_text=_need_brief_text())
    runner.start(**_start_kwargs(tmp_path, f"r-b{code}", ops), interview_spec=_need_spec())
    state = runner.resume(f"r-b{code}", ops)
    assert state.status == "stopped_interview" and state.brief is None
    assert not (rs.run_dir(f"r-b{code}") / "brief-input" / "00-discovery" / "brief.md").exists()


def test_brief_0_failing_inspect_or_coordinates_stops(tmp_path, runs_root) -> None:
    ops = FakeOps(discovery=[("start", _reply(20)), ("status", _reply(0)), ("brief", _reply(0))],
                  brief_text=_need_brief_text(target="owner/beta"))
    runner.start(**_start_kwargs(tmp_path, "r-bad", ops), interview_spec=_need_spec())
    state = runner.resume("r-bad", ops)
    assert state.status == "stopped_interview" and state.brief is None
    assert not (rs.run_dir("r-bad") / "brief-input" / "00-discovery" / "brief.md").exists()
    assert not any(c[0] in ("is_dirty", "ensure_branch") for c in ops.calls)


def test_brief_0_with_second_participant_role_is_accepted(tmp_path, runs_root) -> None:
    """D3: role — a declaration; second participant is valid on the standard path."""
    ops = FakeOps(discovery=[("start", _reply(20)), ("status", _reply(0)), ("brief", _reply(0))],
                  brief_text=_need_brief_text(roles=("po", "qa")),
                  review_exit=0, facts=GREEN_PR_FACTS, files=GREEN_BUNDLE_FILES)
    runner.start(**_start_kwargs(tmp_path, "r-two", ops), interview_spec=_need_spec())
    assert runner.resume("r-two", ops).brief is not None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --frozen pytest -q tests/test_governance_runner.py -k "brief_ or status_0"`
Expected: FAIL (publish stub)

- [ ] **Step 3: Write minimal implementation**

```python
def _interview_publish(state, ops, spec, cwd) -> bool:
    """`status` 0 -> `brief` to tmp -> inspect -> replace -> state.brief (§5.1/§7)."""
    from datetime import datetime, timezone
    session_id = state.interview["session_id"]
    out_dir = run_dir(state.run_id) / "brief-input" / "00-discovery"
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / ".brief.tmp"
    final = out_dir / "brief.md"
    _ensure_started(state, INTERVIEW_BRIEF)
    tmp.unlink(missing_ok=True)
    reply = ops.discovery_brief(session_id, str(tmp), cwd)
    if reply.code != 0:
        tmp.unlink(missing_ok=True)
        return _interview_after_reply(state, ops, spec, cwd, reply, "brief")
    try:
        text = tmp.read_text(encoding="utf-8")
    except OSError as exc:
        return _interview_stop(state, f"brief tmp unreadable: {exc}")
    findings = iv.brief_coordinate_findings(text, spec)
    if findings:
        return _interview_stop(state, "brief coordinates: " + "; ".join(findings))
    try:
        source = brief_input.inspect_brief(tmp)
    except brief_input.BriefInputError as exc:
        return _interview_stop(state, f"brief fails inspect_brief: {exc}")
    os.replace(tmp, final)
    source = brief_input.inspect_brief(final)   # descriptor — by durable path
    state.brief = source.as_state()
    state.interview["completed_at"] = datetime.now(timezone.utc).isoformat(
        timespec="seconds")
    state.status = "running"
    op_complete(state, INTERVIEW_BRIEF, brief_blob=dict(source.source_blobs))
    return True
```

`_step_materialize_brief` E1 reads `run_dir/brief-input` via `inspect_materialized(intake_root, ".")` — `brief.md` is at `00-discovery/brief.md` = `PRIMARY_REL`, nothing to change.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run --frozen pytest -q tests/test_governance_runner.py -k "brief_ or status_0 or need"`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add governance/runner.py tests/test_governance_runner.py
git commit -m "feat(runner): Need stage brief publication — tmp -> inspect -> replace -> state.brief -> S1 via E1; brief 20/10/11/1/2 without publication (E2, Task 7)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>"
```

---

### Task 8: `interview-brief` Crash Recovery and `--session` Attach

**Files:**
- Modify: `governance/runner.py` (`_interview_publish` — three windows; `attach_session`)
- Test: `tests/test_governance_runner.py`

**Interfaces:**
- Produces: `attach_session(run_id: str, session_id: str, ops) -> RunState` (public function, calls spec_loop); on failure raises `ValueError` with findings.

- [ ] **Step 1: Write the failing tests**

```python
def _published_run(tmp_path, runs_root, run_id, brief_text=None):
    ops = FakeOps(discovery=[("start", _reply(20)), ("status", _reply(0)), ("brief", _reply(0))],
                  brief_text=brief_text or _need_brief_text(),
                  review_exit=0, facts=GREEN_PR_FACTS, files=GREEN_BUNDLE_FILES)
    runner.start(**_start_kwargs(tmp_path, run_id, ops), interview_spec=_need_spec())
    state = runner.resume(run_id, ops)   # status 0 -> brief 0 -> replace -> brief.md
    assert state.brief is not None
    assert (rs.run_dir(run_id) / "brief-input/00-discovery/brief.md").exists()
    return ops


def _crash_after(state_run_id, brief_present: bool, tmp_present: bool):
    """Crash simulation: op started, no descriptor."""
    st = rs.load(state_run_id)
    st.brief = None; st.interview["completed_at"] = None; st.status = "running"
    st.ops["interview-brief"] = {"status": "started"}
    rs.save(st)
    d = rs.run_dir(state_run_id) / "brief-input" / "00-discovery"
    d.mkdir(parents=True, exist_ok=True)
    if not brief_present: (d / "brief.md").unlink(missing_ok=True)
    if tmp_present: (d / ".brief.tmp").write_text("stale", encoding="utf-8")


def test_crash_without_tmp_or_brief_re_renders(tmp_path, runs_root) -> None:
    ops = _published_run(tmp_path, runs_root, "r-c0")
    _crash_after("r-c0", brief_present=False, tmp_present=False)
    ops.discovery = [("brief", _reply(0))]
    state = runner.resume("r-c0", ops)
    assert state.brief is not None and state.ops["interview-brief"]["status"] == "completed"


def test_crash_with_stale_tmp_re_renders(tmp_path, runs_root) -> None:
    ops = _published_run(tmp_path, runs_root, "r-c1")
    _crash_after("r-c1", brief_present=False, tmp_present=True)
    ops.discovery = [("brief", _reply(0))]
    state = runner.resume("r-c1", ops)
    assert state.brief is not None
    assert not (rs.run_dir("r-c1") / "brief-input/00-discovery/.brief.tmp").exists()


def test_crash_after_replace_reconciles_by_re_render_equality(tmp_path, runs_root) -> None:
    ops = _published_run(tmp_path, runs_root, "r-c2")
    before = (rs.run_dir("r-c2") / "brief-input/00-discovery/brief.md").read_bytes()
    _crash_after("r-c2", brief_present=True, tmp_present=False)
    ops.discovery = [("brief", _reply(0))]          # same brief_text => bytes equal
    state = runner.resume("r-c2", ops)
    assert state.brief is not None
    assert (rs.run_dir("r-c2") / "brief-input/00-discovery/brief.md").read_bytes() == before
    # re-render goes into SECOND tmp (§5.5), not into brief.md or .brief.tmp
    assert [c for c in ops.discovery_calls if c[0] == "brief"][-1][2].endswith(".brief.reconcile.tmp")


def test_crash_after_replace_with_diverged_render_stops(tmp_path, runs_root) -> None:
    ops = _published_run(tmp_path, runs_root, "r-c3")
    _crash_after("r-c3", brief_present=True, tmp_present=False)
    ops.brief_text = _need_brief_text(roles=("po", "qa"))   # different bytes
    ops.discovery = [("brief", _reply(0))]
    state = runner.resume("r-c3", ops)
    assert state.status == "stopped_interview" and state.brief is None


def test_crash_after_replace_requires_code_0_on_re_render(tmp_path, runs_root) -> None:
    ops = _published_run(tmp_path, runs_root, "r-c4")
    _crash_after("r-c4", brief_present=True, tmp_present=False)
    ops.discovery = [("brief", _reply(20))]
    assert runner.resume("r-c4", ops).status == "stopped_interview"


def test_attach_session_only_for_orphans_and_verifies_brief(tmp_path, runs_root) -> None:
    ops = FakeOps(discovery=[("start", _reply(2))], brief_text=_need_brief_text(roles=()))
    runner.start(**_start_kwargs(tmp_path, "r-att", ops), interview_spec=_need_spec())
    ops.discovery = [("brief", _reply(20))]
    state = runner.attach_session("r-att", "s-77", ops)
    assert state.interview["session_id"] == "s-77"
    assert state.ops["interview-start"]["status"] == "completed"
    # re-attach with recorded id — refusal
    with pytest.raises(ValueError):
        runner.attach_session("r-att", "s-78", ops)


def test_attach_session_rejects_foreign_role(tmp_path, runs_root) -> None:
    ops = FakeOps(discovery=[("start", _reply(1))], brief_text=_need_brief_text(roles=("qa",)))
    runner.start(**_start_kwargs(tmp_path, "r-att-bad", ops), interview_spec=_need_spec())
    ops.discovery = [("brief", _reply(20))]
    with pytest.raises(ValueError):
        runner.attach_session("r-att-bad", "s-77", ops)
    assert rs.load("r-att-bad").interview["session_id"] is None


@pytest.mark.parametrize("code", [1, 2])
def test_attach_session_rejects_render_codes_1_2(tmp_path, runs_root, code) -> None:
    ops = FakeOps(discovery=[("start", _reply(1))], brief_text=_need_brief_text(roles=()))
    runner.start(**_start_kwargs(tmp_path, f"r-att-{code}", ops), interview_spec=_need_spec())
    ops.discovery = [("brief", _reply(code))]
    with pytest.raises(ValueError):
        runner.attach_session(f"r-att-{code}", "s-77", ops)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --frozen pytest -q tests/test_governance_runner.py -k "crash_ or attach_session"`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

```python
# in _interview_publish, right after _ensure_started(...) and before tmp.unlink:
    if op_status(state, INTERVIEW_BRIEF) == "started" and final.exists() \
            and state.brief is None:
        return _interview_reconcile_published(state, ops, spec, cwd, final)

def _interview_reconcile_published(state, ops, spec, cwd, final) -> bool:
    """§5.5: brief.md exists, no descriptor — re-render must be 0 and
    byte-identical to the durable file; then complete without re-replace."""
    from datetime import datetime, timezone
    probe = final.with_name(".brief.reconcile.tmp")
    probe.unlink(missing_ok=True)
    reply = ops.discovery_brief(state.interview["session_id"], str(probe), cwd)
    try:
        if reply.code != 0:
            return _interview_stop(
                state, f"recovery: re-render returned {reply.code}, "
                "session has diverged from published state")
        if not probe.exists():
            return _interview_stop(state, "recovery: re-render did not write artifact")
        if probe.read_bytes() != final.read_bytes():
            return _interview_stop(
                state, "recovery: re-render does not match durable brief.md")
    finally:
        probe.unlink(missing_ok=True)
    text = final.read_text(encoding="utf-8")
    findings = iv.brief_coordinate_findings(text, spec)
    if findings:
        return _interview_stop(state, "recovery: coordinates: " + "; ".join(findings))
    try:
        source = brief_input.inspect_brief(final)
    except brief_input.BriefInputError as exc:
        return _interview_stop(state, f"recovery: inspect_brief: {exc}")
    state.brief = source.as_state()
    state.interview["completed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    state.status = "running"
    op_complete(state, INTERVIEW_BRIEF, brief_blob=dict(source.source_blobs), reconciled=True)
    return True


def attach_session(run_id: str, session_id: str, ops: Ops) -> RunState:
    """§5.3: orphan attach. Only when interview-start == started and
    session_id is None; verified against the rendered brief (codes 0/10/11/20)."""
    state = load(run_id)
    if state.interview is None:
        raise ValueError("run has no Need stage")
    if state.interview.get("session_id") is not None:
        raise ValueError("session_id already recorded — session replacement is forbidden")
    if op_status(state, INTERVIEW_START) != "started":
        raise ValueError("attach is only allowed when interview-start == started")
    spec = iv.InterviewSpec.from_state(state.interview)
    probe = run_dir(run_id) / "brief-input" / ".attach.tmp"
    probe.parent.mkdir(parents=True, exist_ok=True)
    reply = ops.discovery_brief(session_id, str(probe), str(run_dir(run_id)))
    # `cmd_brief` on the neighbor writes the artifact (`write_artifact`) BEFORE `_emit` for any
    # code except session load failure (discovery `cli.py:267-283`); 1/2 —
    # attach refusal, missing file — also refusal, not traceback.
    try:
        if reply.code not in (0, 10, 11, 20):
            raise ValueError(f"render of session {session_id} returned {reply.code}")
        if not probe.exists():
            raise ValueError(f"render of session {session_id} did not write artifact")
        findings = iv.attach_findings(probe.read_text(encoding="utf-8"), spec)
    finally:
        probe.unlink(missing_ok=True)
    if findings:
        raise ValueError("session does not match run coordinates: " + "; ".join(findings))
    state.interview["session_id"] = session_id
    state.status = "waiting_interview"
    op_complete(state, INTERVIEW_START, session_id=session_id, attached=True)
    return state
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run --frozen pytest -q tests/test_governance_runner.py -k "crash_ or attach_session or need or brief_ or status_"`
Expected: PASS

- [ ] **Step 5: Commit the implementation FIRST**

```bash
git add governance/runner.py tests/test_governance_runner.py
git commit -m "feat(runner): interview-brief crash recovery (three windows, re-render, bytes) and attach_session for orphans (E2, Task 8)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>"
```

- [ ] **Step 6: Negative controls — AFTER commit, rollback from committed state**

Each mutant: edit -> focused test -> `git checkout -- governance/runner.py` (restores the committed implementation, not an empty file).

- Mutant A: in `attach_session` replace `if findings:` with `if False:` -> `uv run --frozen pytest -q tests/test_governance_runner.py -k attach_session_rejects_foreign_role` red.
- Mutant B: in `_interview_reconcile_published` replace `if reply.code != 0:` with `if False:` -> `-k crash_after_replace_requires_code_0` red.
- Mutant C: there replace `if probe.read_bytes() != final.read_bytes():` with `if False:` -> `-k crash_after_replace_with_diverged_render_stops` red.

After three rollbacks `git status` must be clean. Record the result in the task report (three test names and "red"); if any mutant survives — it is a test defect, fix the test and commit separately.

---

### Task 9: `spec_loop` — Need Flags and Preflight

**Files:**
- Modify: `governance/spec_loop.py` (argparse, preflight in `main` before run-id)
- Test: `tests/test_governance_spec_loop.py`

**Interfaces:**
- Consumes: `iv.InterviewSpec`, `brief_input.inspect_brief`, `ops.ENGINEER_BLOCKED`.
- Produces: `build_interview_spec(args, repo_slug) -> iv.InterviewSpec | None` (pure; raises `SpecLoopError`); `runner.start(..., interview_spec=...)`; `_LoopEnv._start` in tests records `interview_spec`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_governance_spec_loop.py — _LoopEnv._start: add to rs.new_run
#   interview=(kwargs["interview_spec"].as_state() if kwargs.get("interview_spec") else None)
# and status: if interview — "waiting_interview", otherwise as before. `_start`
# does NOT save the ledger (as now); tests that need a found run
# create it saved — via `_make_need_run` (below) or `_mk_run`.
from governance import interview as iv


def _make_need_run(env, run_id_suffix="", status="waiting_interview", session="s-1",
                   stakeholder="product owner"):
    st = rs.new_run(subject="Fleet Inbox", repo="alpha", repo_slug="owner/alpha",
                    ws_id="ws-a" + run_id_suffix, target_dir=str(env.target),
                    bundle_dir="workstreams/ws-a/spec", profile="profiles/team-exp.yaml",
                    run_id="r-a" + run_id_suffix, merge_authority="human",
                    interview={**iv.InterviewSpec("customer", stakeholder, "owner/alpha",
                                                  None, None).as_state(), "session_id": session})
    st.status = status
    st.ops["interview-start"] = {"status": "completed" if session else "started"}
    rs.save(st)
    return st


def _need(*extra):
    return ["--subject", "Fleet Inbox", "--repo", "alpha", "--need",
            "--frame", "customer", "--stakeholder", "product owner", *extra]


def test_need_customer_starts_with_interview_spec(runs_root, tmp_path, monkeypatch, capsys):
    env = _LoopEnv(monkeypatch, tmp_path)
    rc = spec_loop.main(_need())
    assert rc == 0
    spec = env.calls[0][1]["interview_spec"]
    assert (spec.frame, spec.stakeholder_role, spec.target) == ("customer", "product owner", "owner/alpha")
    assert spec.traces_to is None
    assert "waiting_interview" in capsys.readouterr().out


@pytest.mark.parametrize("argv,needle", [
    (["--subject", "s", "--repo", "alpha", "--need", "--frame", "customer"], "--stakeholder"),
    (["--subject", "s", "--repo", "alpha", "--need", "--stakeholder", "r"], "--frame"),
    (["--subject", "s", "--repo", "alpha", "--frame", "customer"], "--need"),
    (["--subject", "s", "--repo", "alpha", "--stakeholder", "r"], "--need"),
    (["--subject", "s", "--repo", "alpha", "--session", "s-1"], "--need"),
    (["--subject", "s", "--repo", "alpha", "--new-run", "--ws-id", "x"], "--need"),
    (_need("--traces-to", "c.md"), "customer"),
    (_need("--brief", "x.md"), "--brief"),
    (["--subject", "s", "--repo", "alpha", "--need", "--frame", "engineer",
      "--stakeholder", "r", "--traces-to", "c.md"], "discovery#49"),
])
def test_need_preflight_refuses_before_run_id(runs_root, tmp_path, monkeypatch, capsys, argv, needle):
    env = _LoopEnv(monkeypatch, tmp_path)
    rc = spec_loop.main(argv)
    assert rc == 1
    assert env.calls == [] and rs.all_run_ids() == []
    assert needle in capsys.readouterr().out


def test_need_without_stakeholder_explains_rule_and_brief_route(runs_root, tmp_path, monkeypatch, capsys):
    _LoopEnv(monkeypatch, tmp_path)
    spec_loop.main(["--subject", "s", "--repo", "alpha", "--need", "--frame", "customer"])
    out = capsys.readouterr().out
    assert "real stakeholder" in out and "--brief" in out


def test_need_repeat_with_other_coordinates_refuses(runs_root, tmp_path, monkeypatch, capsys):
    env = _LoopEnv(monkeypatch, tmp_path)
    _make_need_run(env)   # saved ledger in waiting_interview, stakeholder "product owner"
    rc = spec_loop.main(["--subject", "Fleet Inbox", "--repo", "alpha", "--need",
                         "--frame", "customer", "--stakeholder", "qa"])
    assert rc == 1 and "coordinates" in capsys.readouterr().out
    assert env.calls == []


def test_need_against_run_without_interview_refuses(runs_root, tmp_path, monkeypatch, capsys):
    env = _LoopEnv(monkeypatch, tmp_path)
    _mk_run("r-legacy", "Fleet Inbox", target_dir=str(env.target), status="waiting_human_merge")
    rc = spec_loop.main(_need())
    assert rc == 1 and "--new-run --ws-id" in capsys.readouterr().out
    assert env.calls == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --frozen pytest -q tests/test_governance_spec_loop.py -k need`
Expected: FAIL — `argparse unrecognized arguments: --need`

- [ ] **Step 3: Write minimal implementation**

```python
# spec_loop.py — argparse (after --brief):
    parser.add_argument("--need", action="store_true",
                        help="Need stage: discovery interview from a run (E2)")
    parser.add_argument("--frame", choices=["customer", "engineer"])
    parser.add_argument("--stakeholder", help="real stakeholder role (declaration)")
    parser.add_argument("--traces-to", help="approved customer-brief for engineer")
    parser.add_argument("--session", help="recovery: attach discovery session")
    parser.add_argument("--new-run", action="store_true",
                        help="new run when one exists (only before S1), requires --ws-id")

NEED_ONLY = ("frame", "stakeholder", "traces_to", "session", "new_run")
STAKEHOLDER_RULE = (
    "Need stage requires a real stakeholder — "
    "provide --stakeholder <role> (declaration, not verification); without a stakeholder "
    "use the brief input path: --brief <path>"
)


def build_interview_spec(args, repo_slug: str) -> iv.InterviewSpec | None:
    """Preflight of need-flags — all before run-id (spec §3)."""
    given = [f for f in NEED_ONLY if getattr(args, f)]
    if not args.need:
        if given:
            raise SpecLoopError(
                f"flags {['--' + g.replace('_', '-') for g in given]} exist "
                "only together with --need")
        return None
    if args.brief:
        raise SpecLoopError("--need and --brief are mutually exclusive")
    if not args.frame:
        raise SpecLoopError("--need requires explicit --frame customer|engineer")
    if not args.stakeholder:
        raise SpecLoopError(STAKEHOLDER_RULE)
    if args.new_run and (args.run_id or args.session):
        raise SpecLoopError("--new-run is mutually exclusive with --run-id and --session")
    if args.new_run and not args.ws_id:
        raise SpecLoopError("--new-run requires --ws-id <fresh-id>")
    if args.frame == "customer":
        if args.traces_to:
            raise SpecLoopError("customer-frame does not accept --traces-to")
        return iv.InterviewSpec("customer", args.stakeholder, repo_slug, None, None)
    if not args.traces_to:
        raise SpecLoopError("engineer-frame requires --traces-to <approved customer-brief>")
    raise SpecLoopError(ops_mod.ENGINEER_BLOCKED)   # D6, until discovery#49
```

In `main` order: `entry = manifest_repo_entry(...)` -> `interview_spec =
build_interview_spec(args, entry.repo_slug)` -> and only then `supplied_brief =
inspect_brief(...)`: mutual exclusion `--need`/`--brief` is checked by
arguments BEFORE reading the brief file (otherwise a non-existent `x.md` would fail
on reading rather than preflight). After `runner.start(...)`:

```python
        if started.status == "waiting_interview":
            print("interview started — answer the stakeholder outside spec-loop and "
                  f"repeat: make spec-loop ... ARGS='--need ... --run-id {started.run_id}'")
            return 0
```

When a `state` is found:

```python
        if state is not None and interview_spec is not None:
            if state.interview is None:
                raise SpecLoopError(
                    "run has no Need stage (created via --brief/legacy or "
                    "recovered from GitHub) — new: --need ... --new-run --ws-id <fresh-id>")
            recorded = iv.InterviewSpec.from_state(state.interview)
            if (recorded.frame, recorded.stakeholder_role, recorded.traces_to) != (
                    interview_spec.frame, interview_spec.stakeholder_role, interview_spec.traces_to):
                raise SpecLoopError(
                    "interview coordinates are fixed by start "
                    f"(frame={recorded.frame}, stakeholder={recorded.stakeholder_role!r}, "
                    f"traces_to={recorded.traces_to!r}) — to change them: --new-run --ws-id")
```

In the `runner.start(...)` call add `interview_spec=interview_spec`; in `values` — strings `"need-frame"` and `"stakeholder"`. `import governance.ops as ops_mod` and `from governance import interview as iv` at the top.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run --frozen pytest -q tests/test_governance_spec_loop.py`
Expected: PASS (all, including old ones)

- [ ] **Step 5: Commit**

```bash
git add governance/spec_loop.py tests/test_governance_spec_loop.py
git commit -m "feat(spec-loop): need-flags and preflight before run-id — --frame/--stakeholder only with --need, customer without traces-to, engineer until discovery#49 refuses, repeat coordinates (E2, Task 9)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>"
```

---

### Task 10: `spec_loop` — Dispatcher for New Statuses, `--session`, `--new-run --ws-id`

**Files:**
- Modify: `governance/spec_loop.py` (`_dispatch`, `_report_state`, search/`--new-run`, E1 hint)
- Test: `tests/test_governance_spec_loop.py`

**Interfaces:**
- Consumes: `runner.resume`, `runner.attach_session` (Task 8).
- Produces: exit codes per §5.2; after `--new-run` print `--run-id <new>`; `--run-id` together with `--need` is allowed.

- [ ] **Step 1: Write the failing tests**

```python
# `_make_need_run` — helper from Task 9 (already in the file).

def test_waiting_interview_resume_still_waiting_exits_0(runs_root, tmp_path, monkeypatch):
    env = _LoopEnv(monkeypatch, tmp_path)
    st = _make_need_run(env)
    env.resume_result = st
    assert spec_loop.main(_need()) == 0
    assert [c[0] for c in env.calls] == ["resume"]
    # answer command is printed by runner (`_print_answer_hint`), spec_loop does not
    # duplicate it; here runner.resume is stubbed — only exit code is verified


def test_stopped_interview_with_session_resumes_and_exits_1_if_still_stopped(runs_root, tmp_path, monkeypatch):
    env = _LoopEnv(monkeypatch, tmp_path)
    st = _make_need_run(env, status="stopped_interview")
    env.resume_result = st
    assert spec_loop.main(_need()) == 1
    assert [c[0] for c in env.calls] == ["resume"]


def test_stopped_interview_orphan_prints_recovery_without_resume(runs_root, tmp_path, monkeypatch, capsys):
    env = _LoopEnv(monkeypatch, tmp_path)
    _make_need_run(env, status="stopped_interview", session=None)
    assert spec_loop.main(_need()) == 1
    assert env.calls == []
    out = capsys.readouterr().out
    assert "--session" in out and "--new-run --ws-id" in out


def test_session_attach_calls_attach_then_resume(runs_root, tmp_path, monkeypatch):
    env = _LoopEnv(monkeypatch, tmp_path)
    st = _make_need_run(env, status="stopped_interview", session=None)
    attached = []
    def _attach(run_id, session_id, ops):
        attached.append((run_id, session_id)); st.interview["session_id"] = session_id
        st.status = "waiting_interview"; rs.save(st); return st
    monkeypatch.setattr(spec_loop.runner, "attach_session", _attach)
    env.resume_result = st
    assert spec_loop.main(_need("--session", "s-77")) == 0
    assert attached == [("r-a", "s-77")] and [c[0] for c in env.calls] == ["resume"]


def test_new_run_requires_pre_s1_runs_and_prints_run_id(runs_root, tmp_path, monkeypatch, capsys):
    env = _LoopEnv(monkeypatch, tmp_path)
    _make_need_run(env, status="stopped_interview")
    _make_need_run(env, run_id_suffix="2", status="waiting_interview")   # two matches — ambiguity guard NOT applied
    rc = spec_loop.main(_need("--new-run", "--ws-id", "ws-fresh"))
    assert rc == 0
    assert env.calls[0][0] == "start" and env.calls[0][1]["ws_id"] == "ws-fresh"
    out = capsys.readouterr().out
    assert f"--run-id {env.calls[0][1]['run_id']}" in out
    assert rs.load("r-a").status == "stopped_interview"   # old ledgers not touched


def test_new_run_refused_when_a_match_reached_s1(runs_root, tmp_path, monkeypatch, capsys):
    env = _LoopEnv(monkeypatch, tmp_path)
    st = _make_need_run(env, status="waiting_human_merge"); st.branch = "spec/ws-a-behaviour"; rs.save(st)
    assert spec_loop.main(_need("--new-run", "--ws-id", "ws-fresh")) == 1
    assert env.calls == [] and "--run-id" in capsys.readouterr().out


def test_need_with_run_id_on_repeat_is_allowed(runs_root, tmp_path, monkeypatch):
    env = _LoopEnv(monkeypatch, tmp_path)
    st = _make_need_run(env); env.resume_result = st
    assert spec_loop.main(_need("--run-id", "r-a")) == 0

# E1 hint is covered by existing `test_existing_run_rejects_different_brief`
# after updating its assertion (:685) to `"without --need impossible" in out`.
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --frozen pytest -q tests/test_governance_spec_loop.py -k "interview or new_run or session_attach or e1_hint"`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

```python
# _dispatch: before `if state.status == "waiting_human_merge":`
    if state.status in ("waiting_interview", "stopped_interview"):
        if state.interview and state.interview.get("session_id") is None:
            print("spec-loop: Need stage without recorded session (start did not reach "
                  "recording). Attach the session: repeat the command with --session <id>; "
                  f"or new run: --new-run --ws-id <fresh-id> (old run-id {state.run_id})")
            return 1
        after = runner.resume(state.run_id, ops)
        if after.status == "waiting_interview":
            return 0
        if after.status == "stopped_interview":
            print(f"spec-loop: interview stopped — findings: "
                  f"out/governance-runs/{after.run_id}/interview-findings.txt; "
                  "answer and repeat the command")
            return 1
        if after.status == "waiting_human_merge":
            print(f"bundle PR #{after.pr} created ({after.repo_slug}) — merge it and repeat make spec-loop")
            return 0
        if after.status == "completed":
            return _deliver_phase(after, ops)
        return _report_state(after)

# main: AFTER `ops = _real_ops()` and after `recover_run_from_github` (state
# is final) and before `_print_values`/`_dispatch`:
        if args.session:
            if state is None:
                raise SpecLoopError("--session attaches a session to an existing run, but there is none")
            state = runner.attach_session(state.run_id, args.session, ops)   # ValueError -> SpecLoopError
# search: if args.new_run — matches = find_runs(...); do NOT apply guard
# "multiple runs — --run-id"; instead:
        if args.new_run:
            past_s1 = [st for st in matches if st.status not in ("waiting_interview", "stopped_interview")]
            if past_s1:
                raise SpecLoopError(
                    "--new-run is forbidden: run(s) with these (repo, subject) have already reached S1: "
                    + ", ".join(f"--run-id {st.run_id} [{st.status}]" for st in past_s1))
            for st in matches:
                print(f"spec-loop: prior run {st.run_id} remains ({st.status}), "
                      f"discovery session: {(st.interview or {}).get('session_id')}")
            state = None
# E1 hint (spec_loop.py:680 and :717 "create new workstream with different
# --ws-id") — honest replacement, without reference to --new-run (it only exists
# with --need): "run with these (repo, subject) exists (run-id ..., status ...);
# continue it without --brief or choose --run-id; new run with the same
# subject without --need is impossible — remove/rename the ledger manually".
# Existing assert tests/test_governance_spec_loop.py:685
# (`"different --ws-id" in out`) replace with `"without --need impossible" in out`.
```

`ValueError` from `attach_session` — wrap in `SpecLoopError(str(exc))`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run --frozen pytest -q tests/test_governance_spec_loop.py`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add governance/spec_loop.py tests/test_governance_spec_loop.py
git commit -m "feat(spec-loop): dispatcher waiting/stopped_interview (0/1), orphan without session, --session attach, --new-run --ws-id only before S1 without ambiguity guard, E1 hint (E2, Task 10)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>"
```

---

### Task 11: Opt-in Smoke With Real Discovery, Spec Revision 5, TODO, CI

**Files:**
- Create: `tests/test_discovery_smoke.py`
- Modify: `docs/superpowers/specs/2026-09-15-need-stage-design.md`, `TODO.md`

- [ ] **Step 1: Write the smoke test (opt-in)**

```python
# tests/test_discovery_smoke.py
"""Opt-in smoke test for Need stage with REAL discovery (spec §8).

Run: DEVTOOLS_DISCOVERY_SMOKE=1 uv run --frozen pytest -q tests/test_discovery_smoke.py
Without the variable — skip: normal pytest does not depend on the neighbor.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest
import yaml

from governance import brief_input, interview as iv
from governance.ops import RealOps

pytestmark = pytest.mark.skipif(
    not os.environ.get("DEVTOOLS_DISCOVERY_SMOKE"),
    reason="opt-in: DEVTOOLS_DISCOVERY_SMOKE=1",
)

_ANSWERS = {  # coverage of required customer-frame keys with synthetic entries
    "goals": {"text": "goal", "entries": [{"id": "G-01", "body": "reduce acceptance time"}]},
    "functions": {"text": "function", "entries": [{"id": "FR-01", "body": "one button",
                  "Priority": "Must", "Acceptance": "run starts with one command",
                  "traces": ["G-01"]}]},
}


def _answer_for(coverage_key: str) -> dict:
    return _ANSWERS.get(coverage_key, {"text": f"answer for {coverage_key}"})


def test_real_discovery_customer_loop(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DISCOVERY_HOME", str(tmp_path / "home"))
    ops = RealOps()
    cwd = str(tmp_path)
    reply = ops.discovery_start("customer", "owner/smoke", None, None, cwd)
    assert reply.code == 20, reply
    session = reply.envelope["next_action"]["session_id"]
    for _ in range(60):   # loop through ALL frame question bank
        action = reply.envelope["next_action"]
        answer = tmp_path / "answer.yaml"
        answer.write_text(yaml.safe_dump(_answer_for(action.get("coverage_key", "")),
                                         allow_unicode=True), encoding="utf-8")
        ops._discovery(["answer", "--session", session, "--role", "po",
                        "--file", str(answer)], cwd)
        reply = ops.discovery_status(session, cwd)
        if reply.code != 20:
            break
    assert reply.code in (0, 11), reply   # 11 = gate pass, readiness incomplete — also bank terminal
    out = tmp_path / "brief.md"
    assert ops.discovery_brief(session, str(out), cwd).code == reply.code
    text = out.read_text(encoding="utf-8")
    spec = iv.InterviewSpec("customer", "po", "owner/smoke", None, None)
    assert iv.brief_coordinate_findings(text, spec) == []
    # render determinism (§5.5): second render is byte-identical
    out2 = tmp_path / "brief2.md"
    ops.discovery_brief(session, str(out2), cwd)
    assert out2.read_bytes() == out.read_bytes()
    if reply.code == 0:
        brief_input.inspect_brief(out)
```

- [ ] **Step 2: Run smoke locally once and record the outcome**

Run: `DEVTOOLS_DISCOVERY_SMOKE=1 uv run --frozen pytest -q tests/test_discovery_smoke.py -x`
Expected: PASS or an honest report of which required bank key is not covered by synthetic answers (then supplement `_ANSWERS` from `readiness_findings` — do not weaken assertions). Without the variable: `1 skipped`.

- [ ] **Step 3: Spec revision 5 and TODO**

In the spec: §5.3 — criterion by `sessions` as set `participant_role` subset of `{stakeholder}`; §5.4 — with `--new-run` ambiguity guard is not applied; §5.1/§5.3 — `traces_to` as in E1 (customer: without path elements; engineer: exactly one, equal to the recorded one); header: "revision 5 — implementation PR #<n>". In `TODO.md` item `spec-loop-need-stage` add line "Code — PR #<n>; checkbox — after live acceptance §9 of spec".

- [ ] **Step 4: Full CI commands**

Run:
```bash
uv run --frozen pytest -q
uv run --frozen --group governance pytest tests/test_governance_steward_surface.py tests/test_governance_stale_adapter.py tests/test_governance_bundle_state.py -q
make plan-check-selftest
make plan-check
```
Expected: all green; record actual numbers in the PR description.

- [ ] **Step 5: Commit and open PR**

```bash
git add tests/test_discovery_smoke.py docs/superpowers/specs/2026-09-15-need-stage-design.md TODO.md
git commit -m "test(smoke): opt-in run of Need stage with real discovery; spec revision 5; TODO (E2, Task 11)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>"
git push -u origin feat/need-stage
gh pr create --base master --title "feat(governance): E2 — Need stage invoked from run (spec-loop --need, customer)" --body-file <description with check counts, negative controls, spec link and restriction "engineer until discovery#49">
```

PR does not touch harness paths — terminal review and agent merge via `merge-pr.sh`. Live acceptance (§9 of spec) — separately, on owner's signal, with a real stakeholder.

---

## Self-review

- **Spec coverage:** §3 preflight -> Task 9; §4 state -> Task 3/5; §5.1 table -> Task 5/6/7; §5.2 dispatcher -> Task 10; §5.3 attach -> Task 8/10; §5.4 `--new-run` -> Task 10; §5.5 crash -> Task 8; §5.6 upstream_blob — engineer is blocked (D6), port ready (Task 4), re-verification not implemented until discovery#49 (recorded in Task 4/9); §6 port and transport -> Task 1/4; §7 -> Task 7; §8 matrix -> Task 1-10; smoke -> Task 11; §9 live acceptance — out of plan, on owner's signal.
- **Placeholder scan:** no TBD/TODO; Task 5/6 stubs are explicitly replaced in Task 6/7.
- **Type consistency:** `DiscoveryReply(code, envelope, stderr)`, `InterviewSpec(frame, stakeholder_role, target, traces_to, upstream_blob)`, `discovery_start(frame, target, traces_to, upstream_path, cwd)`, `attach_session(run_id, session_id, ops)`, statuses `waiting_interview`/`stopped_interview`, op-keys `interview-start`/`interview-brief` — consistent across all tasks.
