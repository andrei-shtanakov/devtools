# Behaviour Runner Core (stage B1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Step-by-step runner of the behaviour-spec pipeline (S0–S8) on top of the stage A
governance core: killable/resumable, with policy sources for merge_gate axes, honest
`waiting_human_merge`/`merged_unverified` states and a CLI entry point. TUI — stage B2.

**Architecture:** Three new modules in `governance/`: `policy_sources` (Authority and
Safety axes from the vendored copy of steward policy and CLAUDE.md of the target repo),
`run_state` (write-ahead operations log + atomic `run.json` in
`devtools/out/governance-runs/<run-id>/`), `ops` (protocol of external effects
git/gh/review/codex/gate-check: RealOps — thin subprocess wrappers, FakeOps in
tests) and `runner` (S0–S8 machine with reconciliation before each external effect).
Gate S4 — `bundle_state.candidate_state` from stage A; authority S7 — `merge_gate.decide`.

**Tech Stack:** Python ≥3.12; uv group `governance` (steward pin already in place,
console script `gate-check` available in venv — for S8); yaml — transitively from
steward (only in the group); gh CLI; `review-pr.sh` (S6); `codex exec` (S2/S3).

**Spec:** `docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md`
(v4, GO). Stage B1 covers §4 (runner), §5 (S0–S8 without TUI), §6 (axis sources),
§12 p.3 + S8; console (§4 console.py) — stage B2.

## Global Constraints

- Branch `feat/behaviour-runner-core`; commits with trailer
  `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.
- External effects ONLY through the `Ops` protocol; not a single direct subprocess in
  `runner.py` — otherwise tests and reconciliation lose their purpose.
- Each step with an external effect: `pending → started → completed` in the log +
  reconciliation by actual state BEFORE the repeated effect (spec §4).
- Fail-closed everywhere: unknown/empty/non-zero exit never read as
  green (spec §8).
- Runner writes only under `devtools/out/governance-runs/<run-id>/` (plus
  `.steward/` in the target checkout — ignored operational state S8, spec §4).
- Tests: `uv run --frozen --group governance pytest tests/test_governance_*.py -q`;
  line length ≤ 88 (len() in characters, not awk).
- steward policy — as a vendored pinned copy
  (`contracts/steward-actor-policy/v1/`), integrity by sha256 from PIN;
  mismatch = `Safety(None, "unknown")`, not exception.

---

### Task 1: Vendor steward-actor-policy + policy_sources.py (+ tick TODO stage A)

**Files:**
- Create: `contracts/steward-actor-policy/v1/approval-policy.yaml` (copy from
  `../steward/profiles/approval-policy.yaml` — steward checkout at the pin commit)
- Create: `contracts/steward-actor-policy/v1/PIN`
- Create: `governance/policy_sources.py`
- Test: `tests/test_governance_policy_sources.py`
- Modify: `TODO.md` (item `@id:behaviour-governance-core` → `[x]` with "PR #87")
- Create: `docs/superpowers/plans/2026-08-30-behaviour-runner-core.md` (this plan,
  already untracked — commit it)

**Interfaces:**
- Produces: `load_safety(actor: str = "ai-prosto") -> Safety` (type from
  `governance.merge_gate`); `repo_authority(target_dir: Path) -> str | None`
  ("Merge: human" in CLAUDE.md → `"human"`, otherwise None);
  `ecosystem_authority() -> str` (no fleet config yet → `"agent"`, ECO-011
  transitional rule); `build_authority(target_dir, run_override) -> Authority`.

- [ ] **Step 1: Vendor copy**

```bash
cd ~/labs/all_ai_orchestrators/devtools
git switch -c feat/behaviour-runner-core
mkdir -p contracts/steward-actor-policy/v1
cp ../steward/profiles/approval-policy.yaml contracts/steward-actor-policy/v1/
shasum -a 256 contracts/steward-actor-policy/v1/approval-policy.yaml | \
  awk '{print $1 "  approval-policy.yaml  steward@4a1c7c44a85accf609b40cb14115eccefb26f6c2"}' \
  > contracts/steward-actor-policy/v1/PIN
```

Before copying, verify that the steward checkout is on the pin:
`git -C ../steward rev-parse master` == `4a1c7c44…` (otherwise BLOCKED — ask
the controller).

- [ ] **Step 2: Failing tests**

```python
"""Axes of merge_gate from real sources (spec §6): vendored policy + CLAUDE.md."""

from __future__ import annotations

from pathlib import Path

import pytest

from governance.merge_gate import Authority, Safety
from governance.policy_sources import (
    build_authority,
    ecosystem_authority,
    load_safety,
    repo_authority,
)


def test_safety_from_vendored_copy() -> None:
    s = load_safety("ai-prosto")
    assert isinstance(s, Safety)
    # today's policy fact: flag False, ai-prosto not in the lists -> unknown
    assert s.agent_merge_allowed is False
    assert s.actor_class == "unknown"


def test_safety_integrity_mismatch_is_unknown(tmp_path: Path, monkeypatch) -> None:
    bad = tmp_path / "v1"
    bad.mkdir()
    (bad / "approval-policy.yaml").write_text("agent_merge_allowed: true\n")
    (bad / "PIN").write_text("0" * 64 + "  approval-policy.yaml  x\n")
    monkeypatch.setattr("governance.policy_sources.CONTRACT_DIR", bad)
    s = load_safety("ai-prosto")
    assert s.agent_merge_allowed is None and s.actor_class == "unknown"


def test_safety_missing_copy_is_unknown(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("governance.policy_sources.CONTRACT_DIR", tmp_path / "no")
    s = load_safety("ai-prosto")
    assert s.agent_merge_allowed is None and s.actor_class == "unknown"


def test_repo_authority_reads_claude_md(tmp_path: Path) -> None:
    (tmp_path / "CLAUDE.md").write_text("## Git workflow\n- Merge: human\n")
    assert repo_authority(tmp_path) == "human"
    (tmp_path / "CLAUDE.md").write_text("ordinary text without a declaration\n")
    assert repo_authority(tmp_path) is None
    assert repo_authority(tmp_path / "no-such") is None


def test_ecosystem_default_is_agent() -> None:
    assert ecosystem_authority() == "agent"


def test_build_authority_only_tightens(tmp_path: Path) -> None:
    (tmp_path / "CLAUDE.md").write_text("- Merge: human\n")
    a = build_authority(tmp_path, run_override=None)
    assert a == Authority(ecosystem="agent", repo="human", run=None)
    assert a.effective() == "human"
    b = build_authority(tmp_path / "empty", run_override="human")
    assert b.run == "human" and b.effective() == "human"
```

Run: `uv run --frozen --group governance pytest tests/test_governance_policy_sources.py -q`
→ FAIL (no module).

- [ ] **Step 3: Implementation `governance/policy_sources.py`**

```python
"""Axes of merge_gate from real sources (spec §6).

Axis 1 (requested authority, ADR-ECO-011): the fleet ecosystem config does not
yet exist (its schema is fixed by the issue-runner arc) — per the ECO-011
transitional rule, absence of a declaration reads as default "agent". Repo level —
the line "Merge: human" in target repo CLAUDE.md. A run can only tighten (run_override).

Axis 2 (safety, steward): vendored pinned copy of approval-policy slice
(contracts/steward-actor-policy/v1/, integrity via sha256 from PIN). Any
mismatch/absence = Safety(None, "unknown") — fail-closed, merge_gate
will send such a verdict to human itself. yaml — transitive dependency of steward pin,
lives only in the governance uv-group.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import yaml

from governance.merge_gate import Authority, Safety

CONTRACT_DIR = (
    Path(__file__).resolve().parent.parent
    / "contracts"
    / "steward-actor-policy"
    / "v1"
)
_HUMAN_LINE = re.compile(r"(?m)^\s*[-*]?\s*Merge:\s*human\b")


def load_safety(actor: str = "ai-prosto") -> Safety:
    """Steward policy slice from the vendored copy; failure = unknown."""
    policy = CONTRACT_DIR / "approval-policy.yaml"
    pin = CONTRACT_DIR / "PIN"
    try:
        expected = pin.read_text().split()[0]
        data = policy.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            return Safety(agent_merge_allowed=None, actor_class="unknown")
        doc = yaml.safe_load(data.decode("utf-8"))
        allowed = doc.get("agent_merge_allowed")
        if not isinstance(allowed, bool):
            return Safety(agent_merge_allowed=None, actor_class="unknown")
        agents = {str(x) for x in doc.get("agent_identities") or []}
        humans = {str(x) for x in doc.get("human_identities") or []}
        key = f"github:{actor}"
        if key in humans:
            actor_class = "human"
        elif key in agents:
            actor_class = "agent"
        else:
            actor_class = "unknown"
        return Safety(agent_merge_allowed=allowed, actor_class=actor_class)
    except (OSError, ValueError, yaml.YAMLError, AttributeError):
        return Safety(agent_merge_allowed=None, actor_class="unknown")


def repo_authority(target_dir: Path) -> str | None:
    """"Merge: human" in target repo CLAUDE.md -> human; otherwise None."""
    claude = Path(target_dir) / "CLAUDE.md"
    try:
        text = claude.read_text(encoding="utf-8")
    except OSError:
        return None
    return "human" if _HUMAN_LINE.search(text) else None


def ecosystem_authority() -> str:
    """Fleet config does not exist yet: absence of declaration = agent (ECO-011)."""
    return "agent"


def build_authority(target_dir: Path, run_override: str | None) -> Authority:
    return Authority(
        ecosystem=ecosystem_authority(),
        repo=repo_authority(target_dir),
        run=run_override,
    )
```

Verify the exact yaml keys (`agent_identities`/`human_identities` — lists of strings
`github:<login>` or another form) against the actual content of the vendored copy;
if the format is different (e.g., mappings) — adapt the parsing and test
`test_safety_from_vendored_copy` to match the fact, do NOT change the invariant
"not in lists → unknown".

- [ ] **Step 4: TODO tick + green run + commit**

In `TODO.md` change the line `- [ ] Governance core (stage A)…` → `- [x] …; PR #87`.

```bash
uv run --frozen --group governance pytest tests/test_governance_policy_sources.py -q
git add contracts/steward-actor-policy/ governance/policy_sources.py \
  tests/test_governance_policy_sources.py TODO.md \
  docs/superpowers/plans/2026-08-30-behaviour-runner-core.md
git commit -m "feat(governance): policy_sources — merge_gate axes from vendored policy and CLAUDE.md

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: `run_state.py` — operations log and atomic run.json

**Files:**
- Create: `governance/run_state.py`
- Test: `tests/test_governance_run_state.py`

**Interfaces:**
- Produces:

```python
RUNS_ROOT: Path  # devtools/out/governance-runs
@dataclass
class RunState:
    run_id: str; subject: str; repo: str; repo_slug: str; ws_id: str
    target_dir: str; bundle_dir: str; profile: str
    merge_authority: str | None   # run-level, tightening only (None|"human")
    status: str    # running|waiting_human_merge|stopped_review|merged_unverified|completed
    branch: str; pr: int | None; head: str | None
    ops: dict[str, dict]          # key -> {"status": pending|started|completed, ...result}
    remediated_by: str | None

def new_run(subject, repo, repo_slug, ws_id, target_dir, bundle_dir, profile,
            run_id, merge_authority=None) -> RunState   # run_id is supplied externally
def run_dir(run_id) -> Path
def save(state) -> None            # temp+os.replace, atomic
def load(run_id) -> RunState
def op_status(state, key) -> str   # "new" if key is absent
def op_start(state, key) -> None   # writes started AND SAVES (write-ahead)
def op_complete(state, key, **result) -> None  # completed + result + save
```

- [ ] **Step 1: Failing tests** (`tests/test_governance_run_state.py`)

```python
"""Runner operations log: write-ahead, atomicity, resume (spec §4)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from governance import run_state as rs


@pytest.fixture()
def runs_root(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path)
    return tmp_path


def _mk(runs_root) -> rs.RunState:
    s = rs.new_run(
        subject="test feature", repo="alpha", repo_slug="owner/alpha",
        ws_id="WS-T1", target_dir="/tmp/alpha", bundle_dir="workstreams/WS-T1/spec",
        profile="profiles/team-exp.yaml", run_id="r-0001",
    )
    rs.save(s)
    return s


def test_roundtrip(runs_root) -> None:
    s = _mk(runs_root)
    loaded = rs.load("r-0001")
    assert loaded == s
    assert loaded.status == "running" and loaded.ops == {}


def test_write_ahead_persists_started(runs_root) -> None:
    s = _mk(runs_root)
    rs.op_start(s, "branch")
    on_disk = rs.load("r-0001")
    assert rs.op_status(on_disk, "branch") == "started"  # written BEFORE the effect


def test_op_complete_stores_result(runs_root) -> None:
    s = _mk(runs_root)
    rs.op_start(s, "pr")
    rs.op_complete(s, "pr", number=87)
    on_disk = rs.load("r-0001")
    assert on_disk.ops["pr"]["status"] == "completed"
    assert on_disk.ops["pr"]["number"] == 87


def test_atomic_no_partial_file(runs_root) -> None:
    s = _mk(runs_root)
    rs.save(s)
    files = list(rs.run_dir("r-0001").iterdir())
    assert [f.name for f in files] == ["run.json"]
    assert json.loads((rs.run_dir("r-0001") / "run.json").read_text())


def test_run_override_only_tightens(runs_root) -> None:
    with pytest.raises(ValueError):
        rs.new_run(subject="s", repo="a", repo_slug="o/a", ws_id="w",
                   target_dir="/t", bundle_dir="b", profile="p",
                   run_id="r-2", merge_authority="agent")
```

Run → FAIL. **Step 2: Implementation** — dataclass + `asdict`/`json`; `new_run`
validates `merge_authority in (None, "human")` (loosening upper levels is prohibited —
spec §6); `save`: `run_dir.mkdir(parents=True)`, `tempfile.mkstemp` in the same
directory + `os.replace`; `op_start`/`op_complete` mutate `state.ops` and call
`save` (write-ahead — spec §4). **Step 3:** green run. **Step 4:** commit
`feat(governance): run_state — write-ahead run log` (+trailer).

---

### Task 3: `ops.py` — external effects protocol + RealOps

**Files:**
- Create: `governance/ops.py`
- Test: `tests/test_governance_ops.py`

**Interfaces:**
- Produces: `class Ops(Protocol)` with methods (all — single point of external
  effects; signatures verbatim):

```python
ensure_branch(target_dir: str, branch: str) -> None      # create if absent
head_sha(target_dir: str, branch: str) -> str
push_branch(target_dir: str, branch: str) -> None
find_pr(repo_slug: str, branch: str) -> int | None
create_draft_pr(target_dir: str, repo_slug: str, branch: str,
                title: str, body: str, label: str) -> int
mark_ready(repo_slug: str, pr: int) -> None
review(repo_name: str, pr: int) -> int                   # exit code of review-pr.sh
pr_facts(repo_slug: str, pr: int) -> dict                # raw gh-JSON
pr_files(repo_slug: str, pr: int) -> list[str]
unresolved_threads(repo_slug: str, pr: int) -> bool | None  # None = could not determine
merge(repo_slug: str, pr: int, sha: str) -> bool         # PUT from ai-prosto
comment(repo_slug: str, pr: int, body: str) -> None
author(target_dir: str, kind: str, subject: str, bundle_dir: str) -> int
gate_check_s8(target_dir: str, bundle_dir: str, profile: str) -> int
create_issue(repo_slug: str, title: str, body: str) -> int
```

  and `class RealOps` (subprocess wrappers). FakeOps lives in runner tests
  (Task 4), not here.

- [ ] **Step 1: Command construction tests** — RealOps tested by intercepting
  argv (monkeypatch `governance.ops.subprocess.run` to a fake returning
  given stdout/returncode), WITHOUT live calls:

```python
"""RealOps: exact external-effect commands (spec §5/§8)."""
```

Cases (each — a separate test verifying argv and result parsing):
1. `merge` → command `gh api -X PUT repos/<slug>/pulls/<pr>/merge -f merge_method=merge -f sha=<sha>` and env contains `GH_CONFIG_DIR=~/.config/review` (actor — ai-prosto, ADR-ECO-011 D3); returncode 0 → True, non-0 → False (not exception);
2. `review` → `["sh", str(<devtools>/review-pr.sh), repo_name, str(pr)]`, cwd=devtools root; return = returncode as-is (0/1/2/3/4);
3. `create_draft_pr` → `gh pr create --draft --label codex-review …` (label required — spec §5 S5) with `-R <slug>`; number extracted from stdout URL;
4. `gate_check_s8` → command `[<venv>/bin/gate-check or "gate-check", "--bundle", <bundle>, "--profile", <profile>, "--emit-verdicts"]`, cwd=target_dir; EXACT CLI flags — verify with `gate-check --help` of the pinned script (installed in venv) and record actual flags in the test — this is a mini-characterization;
5. `author` → `codex exec --ephemeral --sandbox workspace-write <prompt>`, cwd=target_dir; prompt contains kind, subject and bundle_dir;
6. `unresolved_threads` → gh GraphQL query reviewThreads; query error → None (not False!);
7. `create_issue` → `gh issue create -R <slug> --label inbox …`.

- [ ] **Step 2: Implementation RealOps** — thin methods, each ≤15 lines;
  `pr_facts` = `gh pr view <pr> -R <slug> --json mergeable,mergeStateStatus,statusCheckRollup,isDraft,headRefOid,baseRefName,state,mergedAt`;
  no interpretations in ops (interpretation — in runner). Run `gate-check --help`
  once during implementation and record the actual CLI signature in the method
  docstring. **Step 3:** green run. **Step 4:** commit
  `feat(governance): ops — external effects protocol and RealOps` (+trailer).

---

### Task 4: `runner.py` — S0–S7 state machine with reconciliation

**Files:**
- Create: `governance/runner.py`
- Test: `tests/test_governance_runner.py` (+ FakeOps here)

**Interfaces:**
- Consumes: run_state (T2), Ops (T3), `policy_sources.build_authority`/
  `load_safety` (T1), `bundle_state.candidate_state`, `merge_gate.decide`.
- Produces:

```python
def start(subject, repo, repo_slug, ws_id, target_dir, bundle_dir, profile,
          run_id, ops, merge_authority=None) -> RunState   # S0 + advance()
def advance(state, ops) -> RunState   # executes steps until stop/completion
def facts_from(pr_facts: dict, files: list[str], threads: bool | None) -> PrFacts
```

Steps and their op-keys: `branch`(S1) → `author-charter`/`author-requirements`(S2) →
`author-behaviour`(S3) → `gate-candidate`(S4) → `push`+`pr`(S5) →
`ready`+`review`(S6) → `verdict`+`merge`(S7). Each step: if op completed —
skip; if started — reconciliation first (see below), then decide.

**Reconciliation (spec §4, verbatim in code):**
- `branch` started: `ensure_branch` is idempotent by design (create-if-absent);
- `pr` started: `find_pr(slug, branch)` — found → op_complete with its number,
  do not open a second PR;
- `review` started: exit unknown → restart `review` (review-pr.sh inherits verdict
  by fp — repeat is cheap);
- `merge` started: `pr_facts.state == MERGED` → op_complete, otherwise retry
  merge with the same sha (PUT with sha is safe under a race).

**S2/S3:** for each of `charter`/`requirements`/`behaviour-spec`: if file
`<bundle_dir>/<NN>-<kind>.md` already exists — op_complete(skipped=True), otherwise
`ops.author(...)`; exit != 0 → status `stopped_author`, stop.

**S4:** `candidate_state(profile, bundle)`; `error_count > 0` → status
`stopped_gate`, findings in `run_dir/gate-findings.txt`, stop. `required_absent`
does not block, but is written to the op result (spec: node selection per stage is the
consumer's responsibility; for B1 pipeline the required nodes — charter/requirements/
behaviour-spec — are guaranteed by S2/S3).

**S6:** `ops.review(repo, pr)`; exit 0 → op_complete(exit=0); exit 1 →
`comment` ("review found findings, run stopped") + status `stopped_review`;
2/3 → comment ("tool did not complete") + `stopped_review`; 4 → op reset to
pending (head moved — retry all of S6 on next advance).

**S7:** `authority = build_authority(target_dir, state.merge_authority)`;
`safety = load_safety()`; `facts = facts_from(...)`; `verdict = decide(...)`.
`agent` → `ops.merge(slug, pr, head)`; True → op_complete + transition to S8 phase
(Task 5); False → comment + `waiting_human_merge`. `human`/`refuse` → comment
with reason + status `waiting_human_merge` (refuse — `stopped_gate`).

**`facts_from` mapping (fail-closed):** rollup: non-empty list and all
conclusion ∈ {SUCCESS, NEUTRAL, SKIPPED} → "green"; empty list → "empty";
any FAILURE/… → "red"; otherwise "unknown". mergeable: "MERGEABLE" → "mergeable",
"CONFLICTING" → "conflicting", otherwise "unknown". behind_base: from
mergeStateStatus == "BEHIND". unresolved_threads: None → True (could not determine
= treat as unresolved). diff_class: all paths under bundle_dir/ or docs/ →
"document", otherwise "code". touches_authority_root: path starts with ".github/"
or "profiles/".

- [ ] **Step 1: FakeOps + failing tests.** FakeOps — a class with a scenario
  (dict fields: existing_branches, existing_prs, review_exit, facts, merge_ok,
  authored=[], comments=[], merged=[]), each method writes to a call log.
  Tests (minimum):

1. `test_happy_path_agent_merge` — clean run: FakeOps with review_exit=0,
   green facts; monkeypatch `load_safety` → Safety(True, "agent") and
   `candidate_state` → BundleState with error_count=0; result: merge called with head,
   status after S7 — continuation to S8 (in B1-test Task 4: op "merge" completed);
2. `test_today_reality_waits_human` — WITHOUT monkeypatch safety (real
   vendored copy: allowed=False) → merge NOT called, comment left,
   status waiting_human_merge;
3. `test_review_request_changes_stops` — review_exit=1 → stopped_review,
   merge not called;
4. `test_resume_does_not_duplicate_pr` — first advance killed after PR creation
   (op "pr" started, FakeOps.existing_prs contains it); second advance —
   `create_draft_pr` NOT called a second time, number taken from find_pr;
5. `test_gate_red_stops` — candidate_state → error_count=2 → stopped_gate,
   PR not created;
6. `test_author_skips_existing_files` — bundle files exist →
   ops.author not called;
7. `test_facts_from_fail_closed` — table: empty rollup → "empty",
   threads=None → unresolved True, file outside bundle_dir → "code".

- [ ] **Step 2: Implementation** per description above; `advance` — a loop over steps with
  early exit on any non-running status. **Step 3:** green run +
  regression of all governance tests. **Step 4:** commit
  `feat(governance): runner S0–S7 — idempotent machine with reconciliation`.

---

### Task 5: S8 + `merged_unverified` + child verification-run

**Files:**
- Modify: `governance/runner.py`, `governance/run_state.py` (field already present)
- Test: `tests/test_governance_runner.py` (addition)

**Interfaces:**
- Produces: `resume(run_id, ops) -> RunState` (after human merge:
  `waiting_human_merge` + pr_facts.state==MERGED → S8); `verify(parent_run_id,
  ops, run_id) -> RunState` (child run with `remediated_by`, executes only S8).

S8 logic (op `gate-authoritative`): `ops.gate_check_s8(...)`; exit 0 → status
`completed`. Non-0 → status `merged_unverified` FOREVER (spec §5):
- gate-check output → `run_dir/s8-findings.txt`;
- `ops.create_issue(repo_slug, …)` — remediation-issue per ADR-ECO-006: body
  starts with `slug: beh-remediation-<ws_id>` and `from: devtools#<run_id>`,
  then findings; inbox label (already built into create_issue);
- original run never transitions to completed; repeated `advance`/`resume`
  on merged_unverified — refusal with hint "create a verification-run";
- `verify(...)`: new RunState (remediated_by=parent, same coordinates),
  directly S8; exit 0 → completed (for the CHILD), parent untouched.

Tests: happy S8 → completed; s8 fail → merged_unverified + issue created with
`slug:`/`from:` in body + repeated advance rejected; verify child reaches
completed, parent stays merged_unverified; resume from waiting_human_merge with
MERGED fact goes to S8, with OPEN — stays waiting. Commit
`feat(governance): S8 authoritative + merged_unverified + verification-run`.

---

### Task 6: CLI, make target, README/TODO, final checks

**Files:**
- Modify: `governance/runner.py` (block `main()` + `if __name__`), `Makefile`,
  `README.md`, `TODO.md`

**Interfaces:**
- Produces: `uv run --frozen --group governance python -m governance.runner
  start|resume|verify|status …`; make target `behaviour-run`.

- [ ] **Step 1: CLI** — argparse subcommands:
  `start --subject … --repo … --repo-slug … --ws-id … --target-dir …
  [--bundle-dir workstreams/<ws>/spec] [--profile profiles/team-exp.yaml]
  [--merge-authority human] [--run-id …]` (run_id defaults to:
  `f"{ws_id}-{os.urandom(3).hex()}"`);
  `resume --run-id`; `verify --parent --run-id`; `status --run-id` (print
  run.json in human-readable format). All commands construct RealOps.
- [ ] **Step 2: Makefile** — `behaviour-run: ; @uv run --frozen --group governance python -m governance.runner $(ARGS)`
  + help string. README: short block in the governance section (start/resume/verify,
  where runs are stored, that S7 today goes to waiting_human_merge because
  agent_merge_allowed=false — data-driven, not code). TODO: extend item
  `@id:behaviour-runner` with "B1 (runner) — PR #<this>; B2 (console) — next".
- [ ] **Step 3: Final checks**

```bash
python3 -m py_compile governance/*.py
uv run --frozen --group governance pytest -q          # whole repo
uv sync --frozen && uv run --frozen pytest -q          # skip-hygiene without group
uv sync --frozen --group governance                    # restore venv
# line length: python len() for all new/edited files
```

- [ ] **Step 4: Commit + push + PR** (`gh pr create`, body: what/what was involved/what's not closed — B2 console, ecosystem-config, steward identities issue).
  Acceptance and merge — by controller: `review-pr.sh --dry-run --write-verdict` →
  `--use-verdict` → **merge by ai-prosto** (live DarkFactory test after ruleset
  rework).
