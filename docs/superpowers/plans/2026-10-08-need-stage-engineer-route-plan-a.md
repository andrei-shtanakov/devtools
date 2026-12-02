# Engineer route for Need stage — implementation plan, part A (foundation)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** foundation of the engineer route: vendored self-hash of the neighbor, strict approval
request, forge facts, act and policy predicates, run locking, and discovery port.
Part B (`2026-10-08-need-stage-engineer-route-plan-b.md`) builds on it
the spec-loop/runner integration, wrappers, and `human-merge.sh`.

**Architecture:** clean modules (`discovery_approval`, `approval_request`,
`brief_provenance`) on top of an extended `Ops` port (forge facts mixin
`brief_facts`); run locking — one per process entry, runner functions require
a `RunLock` token.

**Tech Stack:** Python 3.12 (as CI devtools, `requires-python = ">=3.12"`), `uv`, pytest, PyYAML, `gh` (GraphQL/REST), `fcntl.flock`.

**Spec:** `docs/superpowers/specs/2026-09-15-need-stage-design.md`, revision 7, **§11**
(references "§11.x" point there).

**Verified by execution.** Each task in this part was executed in a one-off worktree
from `36107f3`; code and tests below were inserted from verified files by generator (not
rewritten by hand). Commands, results, and revisions — in the execution log
(`_cowork_output/2026-10-08-e2-engineer-route/plan-exec/LOG.md`, dev-only), with patches
for reproduction there as well. Full test suite must be run with the `governance` group:
`GOVERNANCE_REQUIRED=1 uv run --frozen --group governance pytest -q` — without it, runner tests are skipped silently.

## Global Constraints

- Only `uv` (`uv run --frozen …`), never `pip`.
- Tests: `GOVERNANCE_REQUIRED=1 uv run --frozen --group governance pytest -q`.
- Linting: `uv run --frozen --group selfcheck ruff format .` and `… ruff check .` — clean.
- pyrefly (`uv run --frozen --group selfcheck pyrefly check`): no new errors, except
  `missing-import` (a) in vendored copies of the neighbor (bytes are not modified) and (b) in imports
  of the neighbor module `tools/` from `tools/`/`tests/` — same pattern as the existing
  `check_discovery_vendor`. Do NOT add `[tool.pyrefly]` to `pyproject.toml`: it
  disables the basic preset (measured: 28 → 1028 errors).
- Line length — 88.
- Neighboring repos (discovery, approval-policy) — read-only; requests to the neighbor —
  discovery#63.
- Provenance evidence — forge facts only; `run.json` and local git
  are not used as a source (§11.1.2).
- Historical policy — `repo_file_fact` by SHA + `policy_rule.policy_accounts`;
  `policy_snapshot(pinned_sha=…)` for historical versions is not used (it
  refuses `superseded` before reading content).
- Policy reconfirmation line — exactly `policy-reconfirm: <repo>@<sha>`.
- Approval request schema — `discovery-brief-approval-request/v1`, file `approval-request.yaml`.
- All SHAs in tests — 40 hex (strict request parsing otherwise rejects the whole world).
- In zsh a variable before `:` is wrapped in curly braces (`"${REV}:path"`): `$REV:s…` —
  substitution modifier.

## Review Focus

- **Incomplete forge response page** (no `pageInfo`, cursor stuck, PR head
  changed between pages): expected — `UNAVAILABLE`, not "what was read" —
  Task 3, `test_incomplete_pages_unavailable`.
- **Reconfirmation comment edited or deleted after continuation**:
  the next recheck sees `W` unchanged — Task 4,
  `test_edited_or_deleted_reconfirm_stops_counting`.
- **Forge failure while judging reconfirmation**: "retry", not "no reconfirmation"
  (otherwise false drift or continuation on previous `W`) — Task 4,
  `test_unavailable_while_judging_reconfirm_is_retry`.
- **Two `make spec-loop` of the same run from different terminals**: the second exits with code 1,
  without reading `run.json` — Task 5, `test_second_entry_exits_before_reading_state`.
- **Parent killed, neighbor child process alive**: lock holds until child exits —
  Task 5, `test_lock_survives_parent_death_via_pass_fds`.

---

## File Structure (Part A)

| File | Responsibility |
|---|---|
| `contracts/discovery-approval/v1/{approval.py,hashing.py,gate_check.py,PINNED.txt}` | byte-for-byte copies of discovery + pin |
| `governance/discovery_approval.py` | copy loader: `self_hash`, `verify`, constants |
| `tools/check_discovery_approval_vendor.py` | consistency / provenance / drift of the copy |
| `tools/gen_discovery_approval_fixture.py` | dev: sign fixture with real discovery |
| `governance/approval_request.py` | strict approval request parsing and rendering + CLI `check` |
| `governance/brief_facts.py` | fact types and `BriefFactsMixin` mixin for `RealOps` |
| `governance/ops.py` | `RealOps(BriefFactsMixin)`, Protocol signatures, discovery port |
| `governance/brief_provenance.py` | act predicates (§11.4.2) and policy predicates (§11.4.3) |
| `governance/run_lock.py` | `run_lock(run_id)`, `RunLock` token, `require` |
| `governance/runner.py`, `governance/spec_loop.py` | token in runner functions, locking at entry |
| `tests/forge_fake.py` | forge stand and consistent world |
| `tests/approval_request_cases.py` | shared set of approval request cases (all consumers) |
| `tests/locked_runner.py` | runner calls under lock for tests |

---

### Task 1: Vendored self-hash of the neighbor

**Files:**
- Create: `contracts/discovery-approval/v1/approval.py`, `hashing.py`, `gate_check.py`,
  `PINNED.txt`
- Create: `governance/discovery_approval.py`, `tools/check_discovery_approval_vendor.py`,
  `tools/gen_discovery_approval_fixture.py`
- Create: `tests/fixtures/discovery_approval/{draft-brief.md,signed-brief.md,signed-brief.json}`
- Modify: `pyproject.toml` (`[tool.ruff] extend-exclude`)
- Modify: `.github/workflows/discovery-contract-integrity.yml` — both copy guarantees in CI
  following `check_discovery_vendor` pattern: `consistency` and `provenance` in PR, `drift` on
  schedule (added during implementation: execution plan missed this)
- Test: `tests/test_discovery_approval.py`

**Interfaces:**
- Produces: `discovery_approval.self_hash(text: str) -> str`;
  `discovery_approval.verify(text: str) -> str | None`; `NotABrief`; `VendorError`;
  `SELF_HASH_KEY`, `DEBT_STATUS`, `DEBT_UNSIGNED`, `DEBT_MIGRATION`, `DEBT_SELF_HASH`;
  `load_module(path, expected_digest)`; `VENDOR`.

- [ ] **Step 1: Copy neighbor files and record pin** (from devtools root)

```bash
# Pin — full verified SHA; neighbor checkout is read-only (`git show`).
SRC=../discovery; REV=94c88cc55ae29aa005855bbebf6f4ae6244a6f3b; V=contracts/discovery-approval/v1
mkdir -p "$V" tests/fixtures/discovery_approval
git -C "$SRC" show "${REV}:src/discovery/approval.py" > "$V/approval.py"
git -C "$SRC" show "${REV}:src/discovery/hashing.py" > "$V/hashing.py"
git -C "$SRC" show "${REV}:src/discovery/contract/gate_check.py" > "$V/gate_check.py"
{ echo "upstream: andrei-shtanakov/discovery"; echo "commit: ${REV}"
  for f in approval.py hashing.py gate_check.py; do
    echo "$f $(shasum -a 256 "$V/$f" | cut -d' ' -f1)"; done; } > "$V/PINNED.txt"
```

Verified pin (`discovery@94c88cc`):

```text
upstream: andrei-shtanakov/discovery
commit: 94c88cc55ae29aa005855bbebf6f4ae6244a6f3b
approval.py 4e8e919920e95858b95edfe7bb7a3ffa47ff6cc2109626a6505d718335e7d1fd
hashing.py fff45f4a1865b8652b037612c08582fa22a3e555afc4b81a1e098a0c50c09dfb
gate_check.py f226ab93f6f4b54f161c459746b589fe9a49c8d04f91a53eb55cb185a8c54524
```

Add `"contracts/discovery-approval/v1",` to `pyproject.toml` (`[tool.ruff] extend-exclude`) — copies are not reformatted by the linter.

- [ ] **Step 2: Fixture signed by the real `discovery approve` command**

The brief draft is vendored into devtools as-is — `tests/fixtures/discovery_approval/draft-brief.md`:

```markdown
---
schema: discovery-brief
schema_version: 1
spec_stage: discovery
status: draft
generated_by: discovery-runtime
generated_at: '2026-09-15T10:55:06Z'
validation: pass
interview:
  frame: customer
  sessions:
  - participant_role: spec-runner-owner
coverage:
  goals: covered
  personas: covered
  jobs: covered
  functions: covered
  nfr: covered
  constraints: covered
  success_metrics: covered
  out_of_scope: covered
  risks: missing
  gate_passed: true
open_questions: 0
blocking_open_questions: 0
conflicts: 0
traces_to: []
---

# Discovery Brief — andrei-shtanakov/spec-runner (customer frame)

## Goals

- **G-01** Allow safely resuming or auditing an interrupted spec-runner run from another machine without repeating already-paid calls and without losing facts that determine the next permitted step
- **G-02** Provide a machine-addressable evidence trail for every paid call and every run completion, including failed, blocked, early-stop, and crash-unknown paths
- **G-03** Make run recovery and independent audit by run_id a standard and unambiguous operation after complete loss of the original working directory

## Personas

- **P-01** spec-runner operator who launches, monitors, and resumes long-running runs
- **P-02** Repository or workstream owner who pays for calls and approves budget, waiver, and remedy decisions
- **P-03** Independent reviewer or auditor who checks run progress and results without access to the original machine
- **P-04** Platform and security owner responsible for access, redaction, and retention of private checkpoint and evidence artifacts

## Jobs-to-be-done

- **J-01** When a long-running run is interrupted due to machine shutdown, terminal close, or CI-runner termination, I want to resume it from the last confirmed boundary so I can continue without silently repeating an already-paid call
  traces: [G-01, G-03]
- **J-02** When a workstream is handed off to another operator or moved to a new working directory, I want to restore continuation-state and the next permitted step by run_id without manually reconstructing claims and authority decisions
  traces: [G-01, G-03]
- **J-03** When I review spending and outcomes of runs for the week, I want to get a complete evidence trail of success, failed, blocked, refusal, and crash-unknown paths to confirm the cost and justification of every continuation
  traces: [G-02, G-03]

## Functional Requirements

- **FR-01** Assign each CLI run one globally unique run_id and link all calls, attempts, checkpoints, evidence, and completion to it
  **Priority**: Must
  **Acceptance**: One full UUIDv4 is created exactly once per invocation and is present unchanged in structlog/OTel, audit, call records, checkpoint manifest, evidence bundle, and run closure; pipeline_id is stored separately
  traces: [J-01, J-02, J-03]
- **FR-02** Record a durable intent before every paid subprocess and forbid launch without confirmed write
  **Priority**: Must
  **Acceptance**: Before the process starts, a confirmed call-start exists with run_id, call_id, stage/provenance, policy identity, and optional task/attempt; a failure after call-start without a result leaves an open call and does not allow silent retry
  traces: [J-01, J-03]
- **FR-03** Publish a consistent continuation checkpoint after every state change required for resumption
  **Priority**: Must
  **Acceptance**: After attempts, checkpoints, claims, verify-evidence, waiver, remedy, and budget authorization a new checkpoint is available; a test with WAL-only write restores from checkpoint and fails on a simple copy of the main DB
  traces: [J-01, J-02]
- **FR-04** Include in the continuation checkpoint Git material and work-in-progress without which the next step cannot be reproduced
  **Priority**: Must
  **Acceptance**: After deleting the original directory, published commits/refs, local-only commits, dirty or untracked work, and runner-created rescue stash are restored; lock, stop files, and temporary worktrees are not restored
  traces: [J-01, J-02]
- **FR-05** Restore a run by run_id in a new working directory and compute the next safe step
  **Priority**: Must
  **Acceptance**: Restoration at a different absolute path returns active claims, budget authority, effective TDD namespace, and WIP; a mismatch in repository, config, or namespace refuses before the paid call and claims gate
  traces: [J-01, J-02, G-03]
- **FR-06** Publish immutable evidence for every paid call and terminal task attempt regardless of outcome
  **Priority**: Must
  **Acceptance**: Task execution, review, plan --full, and gated planning create addressable call records; success, failed, blocked, timeout, and infrastructure error contain identity, cost, bounded/redacted prompt and result or their digests
  traces: [J-03, G-02]
- **FR-07** Create a separate immutable run-closure record for every normal completion or early stop
  **Priority**: Must
  **Acceptance**: completed, no-ready, validation failure, budget or policy refusal, session timeout, infrastructure error, and operator stop create a closure with reason and ids of the latest checkpoint/evidence; a run-start without closure is treated as crash/unknown
  traces: [J-01, J-03]
- **FR-08** Preserve continuation-relevant mutations in an emergency durable spool when the main state DB fails
  **Priority**: Must
  **Acceptance**: An SQLite error on attempt write saves payload and ordering/join keys to spool and is recovered by a new process; simultaneous DB and spool failure stops execution until the next paid call
  traces: [J-01, J-03]
- **FR-09** Give the operator and auditor a read-surface by run_id without needing to restore the entire working directory
  **Priority**: Should
  **Acceptance**: By run_id one can retrieve the latest checkpoint, closure, open calls, list of attempts, and evidence references with outcomes and cost; data is readable from another machine without access to the original clone
  traces: [J-02, J-03]

## Non-Functional

- **NFR-01** Do not lose any confirmed continuation-relevant mutation
  **Target**: RPO 0 for records confirmed by DB, spool, or artifact store; 1000 fault-injection failures at each write-ahead boundary yield 0 lost confirmed mutations and 0 silent retries
  traces: [FR-02, FR-03, FR-08]
- **NFR-02** Do not add significant latency before paid calls and between steps
  **Target**: Durable call-start acknowledgement p95 <= 1 s and p99 <= 3 s; a new checkpoint for the reference workload is available off-machine p95 <= 60 s with a healthy store
  traces: [FR-02, FR-03]
- **NFR-03** Restore a run fast enough for a normal operator handoff
  **Target**: Full restoration of a set up to 1 GiB in a new directory takes <= 15 min at >= 100 Mbit/s; after loading, validation and computation of the next safe step take <= 60 s
  traces: [FR-04, FR-05]
- **NFR-04** Detect corruption, incompleteness, and substitution of any published artifact
  **Target**: 100% of manifest, checkpoint, WIP, and evidence files have SHA-256; changing any byte or the absence of a required file gives fail-closed before restore, paid call, or claims gate
  traces: [FR-03, FR-04, FR-05, FR-06, FR-07]
- **NFR-05** Protect private source, prompts, and provider output
  **Target**: TLS 1.2+ encryption in transit and AES-256 or equivalent managed encryption at rest; access only to explicitly assigned roles; a test corpus of 100 secrets yields 0 known secrets in published bounded logs
  traces: [FR-06, FR-09]
- **NFR-06** Limit the volume of published prompt and result logs without losing proof of the original bytes
  **Target**: No more than 1 MiB redacted prompt and 4 MiB redacted result per call; on truncation, SHA-256 of the full original content, original size, and an explicit truncated marker are retained
  traces: [FR-06]
- **NFR-07** Have predictable retention and timely deletion of private artifacts
  **Target**: By default checkpoints are retained until closure plus 30 days, evidence and closure — 180 days; policy is configurable in the range 7–365 days, authorized deletion completes within 24 h and leaves an audit record without the deleted content
  traces: [FR-03, FR-06, FR-07]

## Constraints

- **CON-01** Until the full FR-01–FR-08 set is implemented and accepted, the feature is considered experimental; a partial slice cannot be labeled as a safe run resumption.

- **CON-02** The implementation must embed into the existing spec-runner loop: SQLite with WAL, tasks.md, Git state of the workstream, current subprocess calls to providers, claims, TDD namespace, waivers, and budget authorizations.

- **CON-03** The paid provider contract cannot be changed, nor can idempotency be assumed. If the confirmation of a call result is lost, that call remains open/unknown and requires a human decision.

- **CON-04** Checkpoint, evidence, prompts, provider output, SQLite, and WIP cannot be automatically placed in the product Git. Only a private, explicitly authorized store with access control, secret redaction, and a retention policy is acceptable for them.

- **CON-05** The first version must not require a separate always-on control-plane or on-call team. Publishing, restoration, and audit must be performed by the existing operator via deterministic commands with an unambiguous result.

- **CON-06** The checkpoint and evidence format must be versioned and portable between absolute paths and machines; local paths, temporary worktrees, lock files, and process identity cannot be part of the portable contract.

- **CON-07** Existing incomplete runs without the new evidence contract cannot be automatically declared restorable. Only an explicit legacy mode or fail-closed with an explanation of missing guarantees is acceptable for them.

- **CON-08** Any new costs for an external artifact store require separate owner approval. Storage and transfer costs must be attributable by run_id and available for audit together with the cost of paid calls.


## Success Metrics

- **M-01** In a matrix of at least 20 monthly restore-drills after full deletion of the original directory, 100% of runs stopped at a closed durable boundary are restored at a different path and resumed from the exact next step; lost confirmed mutations and repeated paid calls — 0.

  traces: [G-01, G-03]
- **M-02** In 100% of restore-drills with an intentionally left open call, restoration returns unknown/needs-human before any call repetition; automatic or hidden retries — 0.

  traces: [G-01, G-03]
- **M-03** For 100% of paid calls in new runs, exactly one durable call-start and an unambiguous outcome are found by run_id: either a closure or an explicitly open unknown state; calls without classification — 0.

  traces: [G-02]
- **M-04** For 100% of normally completed, failed, blocked, refused, and early-stop runs, an immutable closure is published; the absence of a closure is always detected and classified as crash/unknown.

  traces: [G-02]
- **M-05** At least three real active runs are handed off to another checkout or another machine and resumed without manually reconstructing claims, checkpoints, verify-evidence, waivers, budget authority, or Git/WIP.

  traces: [G-01, G-03]
- **M-06** In a monthly independent sample of at least ten runs, an auditor without access to the original working directory determines in 100% of cases the result, cost, authorizations used, and the next safe step or the reason it cannot be proven.

  traces: [G-02, G-03]
- **M-07** Over three months, 0 cases of publishing checkpoint or evidence to the product Git, 0 known secret leaks, and 0 restorations that continued after a mismatch in identity, digest, or authority are recorded.

  traces: [G-01, G-02, G-03]

## Out of Scope

- **OUT-01** Do not build a new scheduler, distributed orchestrator, always-on control-plane, worker queue, or automatic failover mechanism between machines.

- **OUT-02** Do not promise exactly-once execution on the paid provider side, do not cancel or deduplicate already-sent requests. Spec-runner records a durable call-start and stops an open call as unknown; the decision to retry is made by a human.

- **OUT-03** Do not implement a custom object store, IAM, key encryption, or retention service. These functions are provided by the chosen infrastructure; spec-runner is responsible for correct integration, manifest, hashes, access, and deletion per its public contract.

- **OUT-04** Do not replace Git or become a universal backup tool for the repository or machine. Git continues to store the product history; a checkpoint captures only the material and state needed to continue a specific run_id.

- **OUT-05** Do not save full OS images, virtualenvs, tool caches, temporary worktrees, locks, processes, or arbitrary files outside the run boundary. Dependency versions and identity can be pinned for verification, but their installation remains the responsibility of the existing bootstrap/tooling.

- **OUT-06** Do not reinvent the rules for claims, TDD namespace, waiver, remedy, budget approval, or review. These are defined by the existing spec-runner and governance contracts; a checkpoint only saves and re-checks their effective state on restore.

- **OUT-07** Do not automatically migrate old runs without the new write-ahead and evidence contract, and do not retroactively declare them restorable. Only diagnostics and a manual path are acceptable for legacy; not an invented guarantee.

- **OUT-08** Do not build cross-project dashboards, cost trends, capacity planning, billing, or portfolio analytics in this workstream. In scope remains only the by-run_id readable state, evidence, and cost as specified by FR-09.

- **OUT-09** Do not guess or automatically repair a corrupted checkpoint, missing evidence, mismatched identity, or unknown next step. The correct result for such cases is stopped/needs-human with a precise reason.

- **OUT-10** Do not guarantee indefinite retention or bypass approved deletion, access, or legal-hold rules. The lifecycle of artifacts is bounded by the accepted retention policy and its auditable procedures.
```

The generator `tools/gen_discovery_approval_fixture.py` runs `discovery.cli.main(["approve", …])`
in full; only the forge composition point `cli.build_forge` is replaced — the same way as in
the discovery tests themselves (`tests/test_approve_cli.py`); merge facts and policy are set
in the script; discovery HEAD must match the full SHA from `PINNED.txt`:

```python
"""Dev-only: sign fixture T40 with the real `discovery approve` command.

Run from the discovery checkout at the pinned commit (`PINNED.txt` of the vendored copy):

    cd ../discovery
    uv run --frozen python -I <devtools>/tools/gen_discovery_approval_fixture.py \\
        <devtools>/tests/fixtures/discovery_approval <pinned-sha>

`approve` runs in full (`discovery.cli.main`); only the forge composition point
`cli.build_forge` is replaced — the same way as in the discovery tests themselves:
merge facts and policy are set explicitly below. The draft is taken from
`<fixtures>/draft-brief.md` (vendored into devtools together with the fixture).
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from discovery.forge import PullRequest

from discovery import approval, cli, policy

TARGET_REPO = "owner/alpha"
BRIEF_PATH = "workstreams/WS-1/spec/00-discovery/brief.md"
HUMAN = "andrei-shtanakov"
MERGED_AT = "2026-10-08T10:00:00Z"
MERGE_SHA = "d1" * 20
POLICY_SHA = "a1" * 20
POLICY_REPO = "andrei-shtanakov/approval-policy"


@dataclass
class _Forge:
    """Forge facts for one act; `calls` — what `approve` asked."""

    draft: str
    calls: list[tuple] = field(default_factory=list)

    def pull_request(self, repo: str, number: int) -> PullRequest:
        self.calls.append(("pull_request", repo, number))
        return PullRequest("MERGED", HUMAN, MERGED_AT, MERGE_SHA)

    def pull_request_files(self, repo: str, number: int) -> list[str]:
        self.calls.append(("pull_request_files", repo, number))
        return [BRIEF_PATH]

    def file_at(self, repo: str, commit: str, path: str) -> str | None:
        self.calls.append(("file_at", repo, commit, path))
        if repo == POLICY_REPO:
            return f"{policy.ALLOWLIST_KEY}={HUMAN}\n"
        return self.draft

    def latest_commit_touching(self, repo: str, ref: str, path: str) -> str | None:
        self.calls.append(("latest_commit_touching", repo, ref, path))
        return POLICY_SHA


def main() -> int:
    fixtures, pinned = Path(sys.argv[1]), sys.argv[2]
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    if head != pinned:
        print(f"discovery HEAD {head} ≠ pin {pinned}", file=sys.stderr)
        return 2
    os.environ.pop(policy.ALLOWLIST_KEY, None)
    draft = (fixtures / "draft-brief.md").read_text(encoding="utf-8")
    forge = _Forge(draft)
    cli.build_forge = lambda: forge  # type: ignore[assignment]
    with tempfile.TemporaryDirectory() as tmp:
        brief = Path(tmp) / BRIEF_PATH
        brief.parent.mkdir(parents=True)
        brief.write_text(draft, encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(
                [
                    "approve",
                    str(brief),
                    "--repo",
                    TARGET_REPO,
                    "--pr",
                    "7",
                    "--path",
                    BRIEF_PATH,
                ]
            )
        if code != 0:
            print(f"approve returned {code}: {out.getvalue()}", file=sys.stderr)
            return 2
        signed = brief.read_text(encoding="utf-8")
    (fixtures / "signed-brief.md").write_text(signed, encoding="utf-8")
    meta = {
        "discovery_commit": pinned,
        "approve_exit": code,
        "self_hash": approval.self_hash(draft),
        "verify_signed": approval.verify(signed),
        "verify_draft": approval.verify(draft),
        "merge_event": {"login": HUMAN, "merged_at": MERGED_AT, "commit": MERGE_SHA},
        "forge_calls": [list(c) for c in forge.calls],
    }
    (fixtures / "signed-brief.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

The generator is run from a ONE-OFF clone of discovery at the pinned SHA — the neighbor
checkout is not modified (no `checkout`, no `worktree`):

```bash
PIN=94c88cc55ae29aa005855bbebf6f4ae6244a6f3b
TMP=$(mktemp -d)
git clone -q --no-checkout ../discovery "$TMP/discovery"
git -C "$TMP/discovery" checkout -q "$PIN"
(cd "$TMP/discovery" && uv run --frozen python -I \
   "$OLDPWD/tools/gen_discovery_approval_fixture.py" "$OLDPWD/tests/fixtures/discovery_approval" "$PIN")
rm -rf "$TMP"
```

Expected `signed-brief.json` (verified: `approve` returned 0; signed bytes
matched `approval.stamp` of the same event):

```json
{
  "discovery_commit": "94c88cc55ae29aa005855bbebf6f4ae6244a6f3b",
  "approve_exit": 0,
  "self_hash": "sha256:b7bd55ff95fe7dfe79faf1d2ea4501b4f2df4299034f7f428ca4b333ad271571",
  "verify_signed": null,
  "verify_draft": "debt_status",
  "merge_event": {
    "login": "andrei-shtanakov",
    "merged_at": "2026-10-08T10:00:00Z",
    "commit": "d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1"
  },
  "forge_calls": [
    [
      "pull_request",
      "owner/alpha",
      7
    ],
    [
      "latest_commit_touching",
      "andrei-shtanakov/approval-policy",
      "main",
      "policy/approvers.env"
    ],
    [
      "file_at",
      "andrei-shtanakov/approval-policy",
      "a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1",
      "policy/approvers.env"
    ],
    [
      "pull_request_files",
      "owner/alpha",
      7
    ],
    [
      "file_at",
      "owner/alpha",
      "d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1",
      "workstreams/WS-1/spec/00-discovery/brief.md"
    ]
  ]
}
```

- [ ] **Step 3: Tests**

```python
"""Vendored self-hash of discovery (spec need-stage §11.4.2, T40)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from governance import discovery_approval as da

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import check_discovery_approval_vendor as vendor  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "discovery_approval"


def _load(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


def test_self_hash_matches_producer_on_signed_fixture() -> None:
    expected = json.loads(_load("signed-brief.json"))
    assert da.self_hash(_load("signed-brief.md")) == expected["self_hash"]
    assert da.self_hash(_load("draft-brief.md")) == expected["self_hash"]


def test_crlf_variant_has_the_same_hash() -> None:
    signed = _load("signed-brief.md")
    assert da.self_hash(signed.replace("\n", "\r\n")) == da.self_hash(signed)


def test_verify_agrees_with_producer() -> None:
    expected = json.loads(_load("signed-brief.json"))
    assert da.verify(_load("signed-brief.md")) == expected["verify_signed"]
    assert da.verify(_load("draft-brief.md")) == expected["verify_draft"]


def test_not_a_brief_is_raised() -> None:
    with pytest.raises(da.NotABrief):
        da.self_hash("no frontmatter")


def test_loader_refuses_unknown_discovery_import(tmp_path: Path) -> None:
    src = (da.VENDOR / "approval.py").read_bytes()
    bad = tmp_path / "approval.py"
    bad.write_bytes(src + b"\nfrom discovery.render import render_brief\n")
    import hashlib

    with pytest.raises(da.VendorError, match="import"):
        da.load_module(bad, hashlib.sha256(bad.read_bytes()).hexdigest())


def test_loader_refuses_digest_mismatch(tmp_path: Path) -> None:
    bad = tmp_path / "approval.py"
    bad.write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(da.VendorError, match="sha256"):
        da.load_module(bad, "0" * 64)


def test_vendor_consistency_ok() -> None:
    assert vendor.verify("consistency").status == "ok"


def test_vendor_consistency_detects_dropped_pin(tmp_path: Path, monkeypatch) -> None:
    for name in ("approval.py", "hashing.py", "gate_check.py"):
        (tmp_path / name).write_bytes((vendor.CONTRACT / name).read_bytes())
    pinned = (vendor.CONTRACT / "PINNED.txt").read_text(encoding="utf-8")
    kept = [ln for ln in pinned.splitlines() if not ln.startswith("hashing.py")]
    (tmp_path / "PINNED.txt").write_text("\n".join(kept) + "\n", encoding="utf-8")
    monkeypatch.setattr(vendor, "CONTRACT", tmp_path)
    verdict = vendor.verify("consistency")
    assert verdict.status == "failed" and "hashing.py" in verdict.detail


def test_vendor_provenance_matching_copy_passes() -> None:
    def fetch(_commit: str, rel: str) -> bytes:
        return (vendor.CONTRACT / rel).read_bytes()

    assert vendor.verify("provenance", fetch=fetch).status == "ok"


def test_vendor_provenance_unreachable_is_unknown() -> None:
    assert vendor.verify("provenance", fetch=lambda *_: None).status == "unknown"


def test_vendor_provenance_mismatch_fails() -> None:
    assert vendor.verify("provenance", fetch=lambda *_: b"x").status == "failed"


def test_vendor_drift_equal_moved_unknown() -> None:
    commit, _ = vendor.read_pinned()
    assert vendor.drift(fetch=lambda *_: commit.encode()).status == "ok"
    assert vendor.drift(fetch=lambda *_: b"b" * 40).status == "failed"
    assert vendor.drift(fetch=lambda *_: None).status == "unknown"
```

- [ ] **Step 4: Run — FAIL** — `uv run --frozen pytest tests/test_discovery_approval.py -q`:
`ModuleNotFoundError: governance.discovery_approval`.

- [ ] **Step 5: Loader**

```python
"""Self-hash of a discovery brief — a pinned copy of the neighbor's code (spec §11.4.2).

Copies in `contracts/discovery-approval/v1/` are byte-for-byte equal to the discovery
files at the commit from `PINNED.txt`. The `discovery` package does not exist in devtools
and never will, so copies are not imported as a package: the loader checks the sha256 of each
copy against the pin, replaces EXACTLY three known import lines with the copy modules,
and executes the source in an isolated module. Any other
`from discovery…`/`import discovery…` line — refusal: a new import in the neighbor means
the copy is no longer self-contained, and silently computing the hash is not permitted.
"""

from __future__ import annotations

import hashlib
import re
import sys
import types
from pathlib import Path
from typing import Any

VENDOR = (
    Path(__file__).resolve().parent.parent / "contracts" / "discovery-approval" / "v1"
)
#: Value of `discovery.render.GENERATED_BY`; `render.py` is not vendored (it pulls
#: in the entire renderer); divergence is caught by the test on the fixture signed by the neighbor.
GENERATED_BY = "discovery-runtime"
_IMPORTS = {
    "from discovery.contract.gate_check import split_frontmatter": "gate_check",
    "from discovery.hashing import canonical_answer_bytes": "hashing",
    "from discovery.render import GENERATED_BY": "render",
}
_DISCOVERY_IMPORT = re.compile(r"^\s*(from|import)\s+discovery\b", re.MULTILINE)


class VendorError(RuntimeError):
    """Copy did not match the pin or is no longer self-contained."""


def _alias(name: str) -> str:
    return f"governance._discovery_vendor_{name}"


def pins() -> dict[str, str]:
    """SHA-256 pin by copy filename (from `PINNED.txt`)."""
    found: dict[str, str] = {}
    for line in (VENDOR / "PINNED.txt").read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].endswith(".py"):
            found[parts[0]] = parts[1]
    return found


def load_module(path: Path, expected_digest: str) -> types.ModuleType:
    """Execute copy `path` after sha256 verification and replacement of known imports."""
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected_digest:
        raise VendorError(f"{path.name}: sha256 {digest} ≠ pin {expected_digest}")
    source = data.decode("utf-8")
    for line, name in _IMPORTS.items():
        imported = line.rsplit(" ", 1)[-1]
        source = source.replace(line, f"from {_alias(name)} import {imported}")
    if _DISCOVERY_IMPORT.search(source):
        raise VendorError(
            f"{path.name}: unknown import discovery — copy is not self-contained"
        )
    module = types.ModuleType(_alias(path.stem))
    module.__file__ = str(path)
    sys.modules[module.__name__] = module
    exec(compile(source, str(path), "exec"), module.__dict__)  # noqa: S102
    return module


def _bootstrap() -> Any:
    expected = pins()
    for name in ("approval.py", "hashing.py", "gate_check.py"):
        if name not in expected:
            raise VendorError(f"PINNED.txt does not pin {name}")
    render = types.ModuleType(_alias("render"))
    setattr(render, "GENERATED_BY", GENERATED_BY)
    sys.modules[render.__name__] = render
    load_module(VENDOR / "hashing.py", expected["hashing.py"])
    load_module(VENDOR / "gate_check.py", expected["gate_check.py"])
    return load_module(VENDOR / "approval.py", expected["approval.py"])


_approval: Any = _bootstrap()
NotABrief: type[Exception] = _approval.NotABrief
SELF_HASH_KEY: str = _approval.SELF_HASH_KEY
DEBT_STATUS: str = _approval.DEBT_STATUS
DEBT_UNSIGNED: str = _approval.DEBT_UNSIGNED
DEBT_MIGRATION: str = _approval.DEBT_MIGRATION
DEBT_SELF_HASH: str = _approval.DEBT_SELF_HASH


def self_hash(text: str) -> str:
    """Neighbor's self-hash (`approval.self_hash`) over `text`; `NotABrief` if no frontmatter."""
    return str(_approval.self_hash(text))


def verify(text: str) -> str | None:
    """Why `text` is not honestly approved under the neighbor's rule; `None` — approved."""
    result = _approval.verify(text)
    return None if result is None else str(result)
```

- [ ] **Step 6: Copy verifier**

```python
"""Verify the vendored discovery approval copy (`contracts/discovery-approval/v1`).

consistency — files match the digests recorded in PINNED.txt (NOT their origin).
provenance  — files are the bytes of upstream discovery at the pinned commit;
              unreachable upstream is unknown, never ok.
drift       — has upstream discovery moved past the pin?

Exit: 0 ok · 1 failed · 3 unknown. Same contract as check_discovery_vendor.py;
the network layer is reused from it, only the surface and the paths differ.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path
from typing import Literal

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_discovery_vendor as base  # noqa: E402

REPO = "andrei-shtanakov/discovery"
#: Manifest key → path inside upstream discovery.
UPSTREAM_PATH = {
    "approval.py": "src/discovery/approval.py",
    "hashing.py": "src/discovery/hashing.py",
    "gate_check.py": "src/discovery/contract/gate_check.py",
}
EXPECTED_SURFACE = frozenset(UPSTREAM_PATH)


def resolve_dest() -> Path:
    """Configured destination (DISCOVERY_APPROVAL_VENDOR_DEST) or devtools' copy."""
    env_dest = os.environ.get("DISCOVERY_APPROVAL_VENDOR_DEST")
    if env_dest:
        return Path(env_dest)
    root = Path(__file__).resolve().parent.parent
    return root / "contracts" / "discovery-approval" / "v1"


CONTRACT = resolve_dest()


def read_pinned() -> tuple[str, dict[str, str]]:
    """Commit and per-file digests from PINNED.txt."""
    commit, manifest = "", {}
    for line in (CONTRACT / "PINNED.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("commit:"):
            commit = line.split(":", 1)[1].strip()
        elif line and not line.startswith("upstream:"):
            rel, digest = line.rsplit(" ", 1)
            manifest[rel] = digest
    return commit, manifest


def github_fetch(commit: str, rel: str) -> bytes | None:
    """Upstream blob of manifest key `rel` at `commit`."""
    saved = base.CONTENTS_API
    base.CONTENTS_API = (
        f"https://api.github.com/repos/{REPO}/contents/{{rel}}?ref={{commit}}"
    )
    try:
        return base.github_fetch(commit, UPSTREAM_PATH[rel])
    finally:
        base.CONTENTS_API = saved


def github_head_fetch(commit: str, rel: str) -> bytes | None:
    """Upstream discovery default-branch HEAD sha."""
    saved = (base.REPO_API, base.COMMITS_API)
    base.REPO_API = f"https://api.github.com/repos/{REPO}"
    base.COMMITS_API = f"https://api.github.com/repos/{REPO}/commits/{{ref}}"
    try:
        return base.github_head_fetch(commit, rel)
    finally:
        base.REPO_API, base.COMMITS_API = saved


def verify(
    mode: Literal["consistency", "provenance"], fetch: base.Fetcher | None = None
) -> base.Verdict:
    """Consistency against PINNED.txt or provenance against upstream."""
    commit, manifest = read_pinned()
    missing = EXPECTED_SURFACE - set(manifest)
    if missing:
        return base.Verdict(
            "failed", "PINNED.txt does not cover: " + ", ".join(sorted(missing))
        )
    if mode == "consistency":
        drifted = [
            rel
            for rel, digest in manifest.items()
            if hashlib.sha256((CONTRACT / rel).read_bytes()).hexdigest() != digest
        ]
        if drifted:
            return base.Verdict("failed", f"files differ from PINNED.txt: {drifted}")
        return base.Verdict("ok", f"{len(manifest)} files match their digests")
    fetch = fetch or github_fetch
    mismatched: list[str] = []
    for rel in manifest:
        blob = fetch(commit, rel)
        if blob is None:
            return base.Verdict("unknown", f"upstream unreachable while reading {rel}")
        if blob != (CONTRACT / rel).read_bytes():
            mismatched.append(rel)
    if mismatched:
        return base.Verdict(
            "failed", f"differ from upstream@{commit[:8]}: {mismatched}"
        )
    return base.Verdict("ok", f"bytes identical to upstream@{commit[:8]}")


def drift(fetch: base.Fetcher | None = None) -> base.Verdict:
    """Has upstream discovery moved past the pin?"""
    commit, _ = read_pinned()
    head = (fetch or github_head_fetch)("HEAD", "HEAD")
    if head is None:
        return base.Verdict("unknown", "upstream HEAD unreachable")
    head_sha = head.decode("utf-8").strip()
    if head_sha == commit:
        return base.Verdict("ok", f"pin matches upstream HEAD {head_sha[:8]}")
    return base.Verdict("failed", f"pin {commit[:8]} is behind upstream {head_sha[:8]}")


def main() -> int:
    """CLI: `check_discovery_approval_vendor.py {consistency|provenance|drift}`."""
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["consistency", "provenance", "drift"])
    args = parser.parse_args()
    try:
        verdict = drift() if args.mode == "drift" else verify(args.mode)
    except OSError as exc:
        verdict = base.Verdict("failed", f"cannot read vendored copy: {exc}")
    print(f"{verdict.status}: {verdict.detail}")
    return {"ok": 0, "failed": 1}.get(verdict.status, 3)


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 7: Run — PASS** — `uv run --frozen pytest tests/test_discovery_approval.py tests/test_discovery_vendor.py -q` → 20 passed (verified).

- [ ] **Step 8: Commit** — `feat(need): vendored self-hash of discovery (§11.4.2)`.

---

### Task 2: Strict approval request

**Files:**
- Create: `governance/approval_request.py`, `tests/approval_request_cases.py`
- Test: `tests/test_approval_request.py`

**Interfaces:**
- Produces: `ApprovalRequest` (frozen: `brief_self_hash`, `policy_repo`, `policy_ref`,
  `policy_path`, `policy_sha`, `run_id`, `ws_id`); `render(req) -> str`;
  `parse(text) -> ApprovalRequest` (`RequestError`); `FILE_NAME`, `SCHEMA`, `PURPOSE`,
  `BRIEF`; CLI `python -m governance.approval_request check <file>` (0 / 3).
- Produces (tests): `tests/approval_request_cases.py` — `GOOD`, `DEFECTS` (id, corruption,
  reason fragment), `POLICY_SHA`. The same set is run by all approval request consumers
  (T21b): Task 4 (`read_act`), Part B — `brief-approve` and `check-merge`.

- [ ] **Step 1: Shared set of cases**

```python
"""Shared set of request cases (T21a/T21b): every consumer runs ALL.

`GOOD` — a valid request; `DEFECTS` — (id, text-corruption function, fragment
of reason). The twin of each corruption is `GOOD` itself: it must pass in the same place.
"""

from __future__ import annotations

from collections.abc import Callable

from governance import approval_request as ar

POLICY_SHA = "a1" * 20

GOOD = ar.ApprovalRequest(
    brief_self_hash="sha256:" + "b" * 64,
    policy_repo="andrei-shtanakov/approval-policy",
    policy_ref="main",
    policy_path="policy/approvers.env",
    policy_sha=POLICY_SHA,
    run_id="WS-1-abc123",
    ws_id="WS-1",
)

Mutation = Callable[[str], str]

DEFECTS: list[tuple[str, Mutation, str]] = [
    ("dup-top", lambda t: t + "purpose: discovery-brief-approval\n", "dup"),
    ("dup-policy", lambda t: t.replace("  sha:", "  ref: main\n  sha:"), "dup"),
    ("second-doc", lambda t: t + "---\nschema: x\n", "document"),
    ("extra-key", lambda t: t + "extra: '1'\n", "key"),
    ("missing-key", lambda t: t.replace('run_id: "WS-1-abc123"\n', ""), "key"),
    ("short-sha", lambda t: t.replace(POLICY_SHA, POLICY_SHA[:39]), "40 hex"),
    ("crlf", lambda t: t.replace("\n", "\r\n"), "CR"),
    (
        "purpose",
        lambda t: t.replace("purpose: discovery-brief-approval", "purpose: x"),
        "purpose",
    ),
    ("brief", lambda t: t.replace("brief: brief.md", "brief: x.md"), "brief"),
    (
        "schema",
        lambda t: t.replace("discovery-brief-approval-request/v1", "v0"),
        "schema",
    ),
    (
        "list-value",
        lambda t: t.replace('run_id: "WS-1-abc123"', "run_id: [1]"),
        "string",
    ),
    ("non-str-key", lambda t: t + "? [a, b]\n: x\n", "scalar"),
    ("int-key", lambda t: t + "1: x\n", "string"),
    ("not-yaml", lambda t: t + "policy: [\n", "YAML"),
]
```

- [ ] **Step 2: Tests**

```python
"""Discovery-brief approval request: one strict parse (§11.3 p.3a)."""

from __future__ import annotations

import subprocess
import sys

import pytest

from governance import approval_request as ar
from tests.approval_request_cases import DEFECTS, GOOD


def test_render_parse_roundtrip_is_exact() -> None:
    text = ar.render(GOOD)
    assert ar.parse(text) == GOOD
    assert ar.render(ar.parse(text)) == text


def test_render_key_order_is_fixed() -> None:
    keys = [
        ln.split(":")[0]
        for ln in ar.render(GOOD).splitlines()
        if not ln.startswith(" ")
    ]
    assert keys == [
        "schema",
        "purpose",
        "brief",
        "brief_self_hash",
        "policy",
        "run_id",
        "ws_id",
    ]


@pytest.mark.parametrize(
    ("case", "mutate", "match"), DEFECTS, ids=[d[0] for d in DEFECTS]
)
def test_each_defect_refuses_twin_passes(case, mutate, match) -> None:
    good = ar.render(GOOD)
    assert ar.parse(good) == GOOD
    with pytest.raises(ar.RequestError, match=match):
        ar.parse(mutate(good))


def test_cli_check_codes(tmp_path) -> None:
    good = tmp_path / "ok.yaml"
    good.write_text(ar.render(GOOD), encoding="utf-8")
    bad = tmp_path / "bad.yaml"
    bad.write_text(ar.render(GOOD) + "1: x\n", encoding="utf-8")
    run = [sys.executable, "-m", "governance.approval_request", "check"]
    assert subprocess.run([*run, str(good)], check=False).returncode == 0
    done = subprocess.run([*run, str(bad)], check=False, capture_output=True, text=True)
    assert done.returncode == 3 and "rejected" in done.stderr


@pytest.mark.parametrize(
    "value",
    ["123", "yes", "null", "true", "1e3", "~", "a: b", "it's", 'say "hi"', "cyrillic"],
)
def test_yaml_like_ids_roundtrip_as_strings(value) -> None:  # review part A, A5
    from dataclasses import replace

    req = replace(GOOD, run_id=value, ws_id=value)
    assert ar.parse(ar.render(req)) == req


@pytest.mark.parametrize("newline", ["\r\n", "\r"], ids=["crlf", "cr"])
def test_cli_refuses_cr_at_file_boundary(tmp_path, newline) -> None:  # A6
    path = tmp_path / "crlf.yaml"
    path.write_bytes(ar.render(GOOD).replace("\n", newline).encode("utf-8"))
    run = [sys.executable, "-m", "governance.approval_request", "check", str(path)]
    done = subprocess.run(run, check=False, capture_output=True, text=True)
    assert done.returncode == 3 and "CR" in done.stderr
```

- [ ] **Step 3: Run — FAIL** (no module).

- [ ] **Step 4: Implementation**

```python
"""Discovery-brief approval request (spec need-stage §11.3 p.3–3a).

One normative parse for all consumers: brief-propose, human-merge.sh
(via `brief_tools check-merge`), brief-approve, and engineer-preflight.
An ambiguous request does not prove the act's intent, so the parse is stricter
than YAML: exactly one document, only string keys, duplicate keys are forbidden at
all levels (`safe_load` silently takes the last one), key set — exactly the v1 schema.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

FILE_NAME = "approval-request.yaml"
SCHEMA = "discovery-brief-approval-request/v1"
PURPOSE = "discovery-brief-approval"
BRIEF = "brief.md"
_TOP = ("schema", "purpose", "brief", "brief_self_hash", "policy", "run_id", "ws_id")
_POLICY = ("repo", "ref", "path", "sha")
_SHA = re.compile(r"\A[0-9a-f]{40}\Z")


class RequestError(ValueError):
    """Request is invalid or ambiguous."""


@dataclass(frozen=True)
class ApprovalRequest:
    """Parsed request; `policy_*` — coordinates and pin of the signing policy."""

    brief_self_hash: str
    policy_repo: str
    policy_ref: str
    policy_path: str
    policy_sha: str
    run_id: str
    ws_id: str


class _StrictLoader(yaml.SafeLoader):
    """SafeLoader: in every mapping a key is a string and appears exactly once."""


def _strict_mapping(loader: _StrictLoader, node: yaml.MappingNode) -> dict:
    seen: set[str] = set()
    for key_node, _ in node.value:
        if not isinstance(key_node, yaml.ScalarNode):
            raise RequestError("key is not a scalar")
        key = loader.construct_object(key_node)
        if not isinstance(key, str):
            raise RequestError(f"key {key!r} is not a string")
        if key in seen:
            raise RequestError(f"duplicate key {key!r}")
        seen.add(key)
    return loader.construct_mapping(node)


_StrictLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _strict_mapping,  # type: ignore[arg-type]
)


def _q(value: str) -> str:
    """String as a YAML scalar in double quotes (a JSON string is valid YAML):
    `"123"`, `"yes"`, `"null"` remain strings, not numbers/bool/None."""
    return json.dumps(value, ensure_ascii=False)


def render(req: ApprovalRequest) -> str:
    """Deterministic request bytes (fixed key order)."""
    return (
        f"schema: {SCHEMA}\n"
        f"purpose: {PURPOSE}\n"
        f"brief: {BRIEF}\n"
        f"brief_self_hash: {_q(req.brief_self_hash)}\n"
        "policy:\n"
        f"  repo: {_q(req.policy_repo)}\n"
        f"  ref: {_q(req.policy_ref)}\n"
        f"  path: {_q(req.policy_path)}\n"
        f"  sha: {_q(req.policy_sha)}\n"
        f"run_id: {_q(req.run_id)}\n"
        f"ws_id: {_q(req.ws_id)}\n"
    )


def _string(mapping: dict, key: str) -> str:
    value = mapping.get(key)
    if not isinstance(value, str) or not value:
        raise RequestError(f"{key}: expected a non-empty string, got {value!r}")
    return value


def _exact_keys(mapping: object, keys: tuple[str, ...], where: str) -> dict:
    if not isinstance(mapping, dict):
        raise RequestError(f"{where}: expected a mapping")
    if set(mapping) != set(keys):
        raise RequestError(f"{where}: keys {sorted(mapping)} ≠ schema {sorted(keys)}")
    return mapping


def parse(text: str) -> ApprovalRequest:
    """Strict parse; `RequestError` on any invalidity or ambiguity."""
    if "\r" in text:
        raise RequestError("CR in request: only LF is allowed")
    try:
        docs = list(yaml.load_all(text, Loader=_StrictLoader))  # noqa: S506
    except yaml.YAMLError as exc:
        raise RequestError(f"YAML parse error: {exc}") from exc
    if len(docs) != 1:
        raise RequestError(f"expected exactly one YAML document, got {len(docs)}")
    top = _exact_keys(docs[0], _TOP, "request")
    policy = _exact_keys(top["policy"], _POLICY, "policy")
    for key, expected in (("schema", SCHEMA), ("purpose", PURPOSE), ("brief", BRIEF)):
        if _string(top, key) != expected:
            raise RequestError(f"{key} {top[key]!r} ≠ {expected!r}")
    sha = _string(policy, "sha")
    if not _SHA.match(sha):
        raise RequestError(f"policy.sha {sha!r}: must be 40 hex")
    return ApprovalRequest(
        brief_self_hash=_string(top, "brief_self_hash"),
        policy_repo=_string(policy, "repo"),
        policy_ref=_string(policy, "ref"),
        policy_path=_string(policy, "path"),
        policy_sha=sha,
        run_id=_string(top, "run_id"),
        ws_id=_string(top, "ws_id"),
    )


def main(argv: list[str] | None = None) -> int:
    """`check <file>`: 0 — request is valid, 3 — rejected (reason in stderr)."""
    parser = argparse.ArgumentParser(prog="approval_request")
    parser.add_argument("command", choices=["check"])
    parser.add_argument("file")
    args = parser.parse_args(argv)
    try:
        # Bytes, not `read_text`: the latter normalises CRLF/CR before `parse`,
        # and the CR ban would be bypassed exactly at the file boundary.
        parse(Path(args.file).read_bytes().decode("utf-8"))
    except (RequestError, OSError, UnicodeError) as exc:
        print(f"request rejected: {exc}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 5: Run — PASS** — 29 passed (verified; including IDs like `"123"`/`"yes"`/`"null"`
serialized as strings, CLI refuses CRLF and standalone CR at file boundary).

- [ ] **Step 6: Commit** — `feat(need): strict approval request (§11.3 p.3a)`.

---

### Task 3: Forge facts and forge stand

**Files:**
- Create: `governance/brief_facts.py`
- Modify: `governance/ops.py` (import, `class RealOps(BriefFactsMixin)`, Protocol signatures
  after `repo_file_fact`)
- Create: `tests/forge_fake.py`
- Test: `tests/test_governance_ops_brief_facts.py`, `tests/test_governance_ops_policy_facts.py`
  (completeness of existing `repo_file_fact` responses)

**Interfaces:**
- Produces (`governance/brief_facts.py`): `BriefPrFacts`, `PrComment`,
  `DefaultBranch(name, sha)`; `BriefFactsMixin` methods (also — Protocol `Ops`):

```python
def brief_pr_fact(self, repo_slug: str, pr: int) -> Fact[BriefPrFacts]
def find_brief_pr_fact(self, repo_slug: str, head_ref: str) -> Fact[list[int]]
def default_branch_fact(self, repo_slug: str) -> Fact[DefaultBranch]
def pr_comments_fact(self, repo_slug: str, pr: int) -> Fact[list[PrComment]]
def policy_version_fact_at(self, repo_slug: str, ref: str, path: str, sha: str) -> Fact[bool]
def compare_files_fact(self, repo_slug: str, base: str, head: str) -> Fact[tuple[tuple[str, str], ...]]
```

- Produces (`tests/forge_fake.py`): `FakeForge` (same methods + `repo_file_fact`,
  `policy_version_fact`; convenience methods `add_policy`, `reconfirm`, `set_pr`);
  `consistent_world(monkeypatch)`; `request(**changes)`; constants `DRAFT`, `SIGNED`,
  `HUMAN`, `MERGED_AT`, `REPO`, `DIR`, `POLICY_REPO`, `P`, `C1`, `C2`, `MERGE`, `HEAD`,
  `BASE`, `PR`.

- [ ] **Step 1: Adapter tests on recorded `gh` responses**

```python
"""Forge facts for the brief-route (§11.4.6): RealOps adapter on recorded gh responses.

Responses are exactly what `gh` prints (for `--jq` — already extracted output).
Any form of incompleteness — UNAVAILABLE, not "what we managed to read".
"""

from __future__ import annotations

import json
import subprocess

import pytest

from governance.facts import Outcome
from governance.ops import RealOps

REPO = "o/target"
HEAD = "1" * 40
MERGE = "2" * 40
SHA = "3" * 40


def _gh(monkeypatch, responses: list[tuple[int, object]]) -> list[list[str]]:
    calls: list[list[str]] = []
    queue = list(responses)

    def fake_run(argv, **kwargs):
        calls.append(list(argv))
        assert queue, f"unexpected call {argv}"
        rc, payload = queue.pop(0)
        out = payload if isinstance(payload, str) else json.dumps(payload)
        return subprocess.CompletedProcess(argv, rc, stdout=out, stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    return calls


def _page(nodes, has_next=False, cursor=None, key="files", **pr):
    node = {
        "state": "MERGED",
        "baseRefName": "main",
        "headRefName": "brief/WS-1",
        "headRefOid": HEAD,
        "mergedBy": {"login": "human"},
        "mergedAt": "2026-10-08T10:00:00Z",
        "mergeCommit": {"oid": MERGE},
        key: {
            "nodes": nodes,
            "pageInfo": {"hasNextPage": has_next, "endCursor": cursor},
        },
    }
    node.update(pr)
    return {"data": {"repository": {"pullRequest": node}}}


def _file(path, change="ADDED"):
    return {"path": path, "changeType": change}


def test_merged_pr_found(monkeypatch) -> None:
    _gh(monkeypatch, [(0, _page([_file("d/brief.md")]))])
    fact = RealOps().brief_pr_fact(REPO, 7)
    assert fact.outcome is Outcome.FOUND
    assert fact.value.files == (("d/brief.md", "added"),)
    assert fact.value.merge_commit == MERGE and fact.value.head_sha == HEAD


def test_files_pagination_followed(monkeypatch) -> None:
    calls = _gh(
        monkeypatch,
        [
            (0, _page([_file("d/brief.md")], has_next=True, cursor="c1")),
            (0, _page([_file("d/approval-request.yaml")])),
        ],
    )
    fact = RealOps().brief_pr_fact(REPO, 7)
    assert [f for f, _ in fact.value.files] == ["d/brief.md", "d/approval-request.yaml"]
    assert "c=c1" in calls[1]


@pytest.mark.parametrize(
    "pages",
    [
        [_page([_file("a")], has_next=True, cursor=None)],
        [
            _page([_file("a")], has_next=True, cursor="c1"),
            _page([], has_next=True, cursor="c1"),
        ],
        [
            _page([_file("a")], has_next=True, cursor="c1"),
            _page([], headRefOid="9" * 40),
        ],
    ],
    ids=["no-cursor", "cursor-stuck", "head-moved"],
)
def test_incomplete_pages_unavailable(monkeypatch, pages) -> None:
    _gh(monkeypatch, [(0, p) for p in pages])
    assert RealOps().brief_pr_fact(REPO, 7).outcome is Outcome.UNAVAILABLE


def test_page_without_pageinfo_unavailable(monkeypatch) -> None:
    page = _page([_file("a")])
    del page["data"]["repository"]["pullRequest"]["files"]["pageInfo"]
    _gh(monkeypatch, [(0, page)])
    assert RealOps().brief_pr_fact(REPO, 7).outcome is Outcome.UNAVAILABLE


@pytest.mark.parametrize(
    "over",
    [
        {"state": "OPEN"},
        {"mergedBy": None},
        {"state": "WEIRD"},
        {"headRefOid": None},
    ],
    ids=["open-with-merge", "merged-no-login", "unknown-state", "no-head"],
)
def test_impossible_shapes_unavailable(monkeypatch, over) -> None:  # T48a
    _gh(monkeypatch, [(0, _page([_file("a")], **over))])
    assert RealOps().brief_pr_fact(REPO, 7).outcome is Outcome.UNAVAILABLE


def test_open_pr_without_merge_fields_found(monkeypatch) -> None:
    page = _page(
        [_file("a")], state="OPEN", mergedBy=None, mergedAt=None, mergeCommit=None
    )
    _gh(monkeypatch, [(0, page)])
    fact = RealOps().brief_pr_fact(REPO, 7)
    assert fact.outcome is Outcome.FOUND and fact.value.merge_commit is None


def test_rc_failure_unavailable(monkeypatch) -> None:
    _gh(monkeypatch, [(1, "")])
    assert RealOps().brief_pr_fact(REPO, 7).outcome is Outcome.UNAVAILABLE


def _comment(**over):
    node = {
        "id": "C1",
        "author": {"login": "human"},
        "body": "policy-reconfirm: o/p@" + SHA,
        "createdAt": "2026-10-09T00:00:00Z",
        "lastEditedAt": None,
    }
    node.update(over)
    return node


def test_comments_found_with_null_edit(monkeypatch) -> None:
    _gh(monkeypatch, [(0, _page([_comment()], key="comments"))])
    fact = RealOps().pr_comments_fact(REPO, 7)
    assert fact.value[0].last_edited_at is None and fact.value[0].author == "human"


def test_comment_without_edit_field_unavailable(monkeypatch) -> None:
    node = _comment()
    del node["lastEditedAt"]
    _gh(monkeypatch, [(0, _page([node], key="comments"))])
    assert RealOps().pr_comments_fact(REPO, 7).outcome is Outcome.UNAVAILABLE


def test_find_brief_pr_all_states_and_limit(monkeypatch) -> None:
    calls = _gh(monkeypatch, [(0, [{"number": 9}, {"number": 3}])])
    fact = RealOps().find_brief_pr_fact(REPO, "brief/WS-1")
    assert fact.value == [3, 9]
    assert calls[0][calls[0].index("--state") + 1] == "all"
    _gh(monkeypatch, [(0, [{"number": n} for n in range(100)])])
    assert RealOps().find_brief_pr_fact(REPO, "b").outcome is Outcome.UNAVAILABLE


def test_default_branch_name_and_sha(monkeypatch) -> None:
    payload = {
        "data": {
            "repository": {
                "defaultBranchRef": {"name": "main", "target": {"oid": HEAD}}
            }
        }
    }
    _gh(monkeypatch, [(0, payload)])
    fact = RealOps().default_branch_fact(REPO)
    assert (fact.value.name, fact.value.sha) == ("main", HEAD)


def _touched(oid):
    return {
        "data": {
            "repository": {
                "object": {"history": {"nodes": [{"oid": oid}] if oid else []}}
            }
        }
    }


@pytest.mark.parametrize(
    ("status", "touched_oid", "expected"),
    [
        ("ahead", SHA, True),
        ("identical", SHA, True),
        ("ahead", "4" * 40, False),
        ("ahead", None, False),
    ],
    ids=["ancestor", "equal", "did-not-touch", "never-touched"],
)
def test_policy_version_at_found(
    monkeypatch, status, touched_oid, expected
) -> None:  # T21c
    _gh(monkeypatch, [(0, f"{status}\n"), (0, _touched(touched_oid))])
    fact = RealOps().policy_version_fact_at("o/policy", "main", "p.env", SHA)
    assert fact.outcome is Outcome.FOUND and fact.value is expected


@pytest.mark.parametrize("status", ["behind", "diverged"])
def test_policy_version_at_not_in_history(monkeypatch, status) -> None:  # T21c
    calls = _gh(monkeypatch, [(0, f"{status}\n")])
    fact = RealOps().policy_version_fact_at("o/policy", "main", "p.env", SHA)
    assert fact.outcome is Outcome.FOUND and fact.value is False
    assert len(calls) == 1
    assert calls[0][2] == f"repos/o/policy/compare/{SHA}...main"


@pytest.mark.parametrize(
    "responses", [[(1, "")], [(0, "weird\n")], [(0, "ahead\n"), (0, {"data": None})]]
)
def test_policy_version_at_unavailable(monkeypatch, responses) -> None:
    _gh(monkeypatch, responses)
    fact = RealOps().policy_version_fact_at("o/policy", "main", "p.env", SHA)
    assert fact.outcome is Outcome.UNAVAILABLE


def test_compare_files_and_cap(monkeypatch) -> None:
    _gh(monkeypatch, [(0, json.dumps([["d/brief.md", "added"]]))])
    assert RealOps().compare_files_fact(REPO, "a", "b").value == (
        ("d/brief.md", "added"),
    )
    _gh(monkeypatch, [(0, json.dumps([[f"f{i}", "added"] for i in range(300)]))])
    assert RealOps().compare_files_fact(REPO, "a", "b").outcome is Outcome.UNAVAILABLE


# --- incomplete response ≠ negative fact (review part A, A4) ---


def test_history_node_without_oid_is_unavailable(monkeypatch) -> None:
    payload = {"data": {"repository": {"object": {"history": {"nodes": [{}]}}}}}
    _gh(monkeypatch, [(0, "ahead\n"), (0, payload)])
    fact = RealOps().policy_version_fact_at("o/policy", "main", "p.env", SHA)
    assert fact.outcome is Outcome.UNAVAILABLE


@pytest.mark.parametrize(
    "payload", [{}, [{"number": "7"}], [{}]], ids=["obj", "str", "empty"]
)
def test_find_brief_pr_malformed_is_unavailable(monkeypatch, payload) -> None:
    _gh(monkeypatch, [(0, payload)])
    assert RealOps().find_brief_pr_fact(REPO, "b").outcome is Outcome.UNAVAILABLE


@pytest.mark.parametrize(
    "payload", [{}, [["only-one"]], [["", "added"]]], ids=["obj", "short", "empty"]
)
def test_compare_malformed_is_unavailable(monkeypatch, payload) -> None:
    _gh(monkeypatch, [(0, json.dumps(payload))])
    assert RealOps().compare_files_fact(REPO, "a", "b").outcome is Outcome.UNAVAILABLE


def test_comment_without_author_field_is_unavailable(monkeypatch) -> None:
    node = _comment()
    del node["author"]
    _gh(monkeypatch, [(0, _page([node], key="comments"))])
    assert RealOps().pr_comments_fact(REPO, 7).outcome is Outcome.UNAVAILABLE


def test_comment_with_deleted_author_is_found_unknown(monkeypatch) -> None:
    _gh(monkeypatch, [(0, _page([_comment(author=None)], key="comments"))])
    fact = RealOps().pr_comments_fact(REPO, 7)
    assert fact.outcome is Outcome.FOUND and fact.value[0].author == ""


@pytest.mark.parametrize("over", [{"mergedBy": "bad"}, {"mergeCommit": ["x"]}])
def test_merge_fields_of_wrong_type_are_unavailable(monkeypatch, over) -> None:
    _gh(monkeypatch, [(0, _page([_file("a")], **over))])
    assert RealOps().brief_pr_fact(REPO, 7).outcome is Outcome.UNAVAILABLE
```

- [ ] **Step 2: Run — FAIL** (`AttributeError: 'RealOps' object has no attribute 'brief_pr_fact'`).

- [ ] **Step 3: Types and mixin**

```python
"""Forge facts for brief-PR, comments, and policy versions (spec §11.4.6).

Each fact is a `Fact`: incompleteness (page without `pageInfo`, cursor without
progress, PR head changed between pages, list hit the limit)
yields `UNAVAILABLE`, not "what we managed to read". PR fields by state:
`merged_*` are required for `MERGED` and empty for `OPEN`/`CLOSED`.

Methods — mixin `BriefFactsMixin` to `RealOps`: they only need
`_graphql_repository` and `subprocess` (`gh`).
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from typing import Any

from governance.facts import Fact, Outcome, unavailable

PR_STATES = ("OPEN", "CLOSED", "MERGED")
#: `gh pr list` limit: a response of exactly this length does not prove completeness.
PR_LIST_LIMIT = 100
#: REST compare file cap: a response of this length does not prove completeness.
COMPARE_FILES_CAP = 300

_BRIEF_PR_QUERY = (
    "query($o:String!,$n:String!,$p:Int!,$c:String){"
    "repository(owner:$o,name:$n){pullRequest(number:$p){"
    "state baseRefName headRefName headRefOid mergedAt "
    "mergedBy{login} mergeCommit{oid} "
    "files(first:100,after:$c){nodes{path changeType} "
    "pageInfo{hasNextPage endCursor}}}}}"
)
_PR_COMMENTS_QUERY = (
    "query($o:String!,$n:String!,$p:Int!,$c:String){"
    "repository(owner:$o,name:$n){pullRequest(number:$p){headRefOid "
    "comments(first:100,after:$c){nodes{id author{login} body createdAt "
    "lastEditedAt} pageInfo{hasNextPage endCursor}}}}}"
)
_DEFAULT_BRANCH_QUERY = (
    "query($o:String!,$n:String!){repository(owner:$o,name:$n){"
    "defaultBranchRef{name target{oid}}}}"
)
#: Last commit touching `path` in history from `sha` inclusive.
_TOUCHED_QUERY = (
    "query($o:String!,$n:String!,$s:GitObjectID!,$p:String!){"
    "repository(owner:$o,name:$n){object(oid:$s){"
    "... on Commit{history(first:1,path:$p){nodes{oid}}}}}}"
)


@dataclass(frozen=True)
class BriefPrFacts:
    """PR facts that adjudicate a brief-PR (§11.4.2 p.3, §11.3 p.4)."""

    number: int
    state: str
    base_ref: str
    head_ref: str
    head_sha: str
    files: tuple[tuple[str, str], ...]
    merged_by: str | None
    merged_at: str | None
    merge_commit: str | None


@dataclass(frozen=True)
class PrComment:
    """PR comment; `last_edited_at` — `None` only if no edits were made."""

    id: str
    author: str
    body: str
    created_at: str
    last_edited_at: str | None


@dataclass(frozen=True)
class DefaultBranch:
    """Default branch and its immutable head at the time of reading."""

    name: str
    sha: str


def _nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value)


def _gh(args: list[str]) -> str | None:
    done = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    return done.stdout if done.returncode == 0 else None


class BriefFactsMixin:
    """Forge facts for the brief-route on top of the host's `_graphql_repository`."""

    def _graphql_repository(self, query: str, **variables: str) -> dict | None:
        raise NotImplementedError  # implemented by RealOps

    def _pr_pages(
        self, query: str, key: str, repo_slug: str, pr: int
    ) -> tuple[dict, list[Any]] | str:
        """All pages of the `key` PR list; a string — reason for incompleteness."""
        owner, name = repo_slug.split("/", 1)
        nodes: list[Any] = []
        first: dict | None = None
        cursor: str | None = None
        while True:
            variables = {"o": owner, "n": name, "p": str(pr)}
            if cursor is not None:
                variables["c"] = cursor
            repository = self._graphql_repository(query, **variables)
            node = (repository or {}).get("pullRequest")
            block = node.get(key) if isinstance(node, dict) else None
            if not isinstance(block, dict) or not isinstance(block.get("nodes"), list):
                return "request failed or response without list"
            info = block.get("pageInfo")
            if not isinstance(info, dict) or not isinstance(
                info.get("hasNextPage"), bool
            ):
                return "page without pageInfo — completeness not proven"
            if first is None:
                first = node
            elif node.get("headRefOid") != first.get("headRefOid"):
                return "PR head changed between pages"
            nodes.extend(block["nodes"])
            if not info["hasNextPage"]:
                return first, nodes
            nxt = info.get("endCursor")
            if not _nonempty(nxt) or nxt == cursor:
                return "cursor not advancing"
            cursor = nxt

    def brief_pr_fact(self, repo_slug: str, pr: int) -> Fact[BriefPrFacts]:
        """PR facts by state; a field the state doesn't have — UNAVAILABLE."""
        what = f"PR {repo_slug}#{pr}"
        got = self._pr_pages(_BRIEF_PR_QUERY, "files", repo_slug, pr)
        if isinstance(got, str):
            return unavailable(f"{what}: {got}")
        node, files = got
        state = node.get("state")
        heads = (
            node.get("baseRefName"),
            node.get("headRefName"),
            node.get("headRefOid"),
        )
        merged_by, merge_commit = node.get("mergedBy"), node.get("mergeCommit")
        if not all(v is None or isinstance(v, dict) for v in (merged_by, merge_commit)):
            return unavailable(f"{what}: mergedBy/mergeCommit is not an object")
        merged = (
            (merged_by or {}).get("login"),
            node.get("mergedAt"),
            (merge_commit or {}).get("oid"),
        )
        if state not in PR_STATES or not all(_nonempty(v) for v in heads):
            return unavailable(f"{what}: unexpected shape (state={state!r})")
        if state == "MERGED" and not all(_nonempty(v) for v in merged):
            return unavailable(f"{what}: MERGED without a complete merge event")
        if state != "MERGED" and any(v is not None for v in merged):
            return unavailable(f"{what}: {state} with merge fields")
        pairs: list[tuple[str, str]] = []
        for entry in files:
            path = entry.get("path") if isinstance(entry, dict) else None
            change = entry.get("changeType") if isinstance(entry, dict) else None
            if not _nonempty(path) or not _nonempty(change):
                return unavailable(f"{what}: malformed file node")
            pairs.append((str(path), str(change).lower()))
        facts = BriefPrFacts(
            number=pr,
            state=str(state),
            base_ref=str(heads[0]),
            head_ref=str(heads[1]),
            head_sha=str(heads[2]),
            files=tuple(pairs),
            merged_by=merged[0],
            merged_at=merged[1],
            merge_commit=merged[2],
        )
        return Fact(Outcome.FOUND, facts, f"{what} read")

    def pr_comments_fact(self, repo_slug: str, pr: int) -> Fact[list[PrComment]]:
        """All PR comments; a node without `lastEditedAt` field — UNAVAILABLE."""
        what = f"comments {repo_slug}#{pr}"
        got = self._pr_pages(_PR_COMMENTS_QUERY, "comments", repo_slug, pr)
        if isinstance(got, str):
            return unavailable(f"{what}: {got}")
        comments: list[PrComment] = []
        for c in got[1]:
            # A missing field is an incomplete response (UNAVAILABLE); an explicit `null`
            # is an established fact: `lastEditedAt: null` — no edits were made,
            # `author: null` — account deleted (author unknown, such an
            # attestation is invalid, but the fact about it is established).
            if not isinstance(c, dict) or not {"lastEditedAt", "author"} <= set(c):
                return unavailable(f"{what}: node without lastEditedAt/author")
            raw_author = c["author"]
            if raw_author is None:
                author = ""
            elif isinstance(raw_author, dict) and _nonempty(raw_author.get("login")):
                author = str(raw_author["login"])
            else:
                return unavailable(f"{what}: comment author could not be read")
            edited = c["lastEditedAt"]
            if not all(_nonempty(c.get(k)) for k in ("id", "body", "createdAt")) or (
                edited is not None and not _nonempty(edited)
            ):
                return unavailable(f"{what}: malformed comment node")
            comments.append(
                PrComment(
                    id=c["id"],
                    author=author,
                    body=c["body"],
                    created_at=c["createdAt"],
                    last_edited_at=edited,
                )
            )
        return Fact(Outcome.FOUND, comments, f"{len(comments)} comments")

    def find_brief_pr_fact(self, repo_slug: str, head_ref: str) -> Fact[list[int]]:
        """PR numbers (any state) with head `head_ref`."""
        out = _gh(
            [
                "pr",
                "list",
                "--repo",
                repo_slug,
                "--head",
                head_ref,
                "--state",
                "all",
                "--json",
                "number",
                "--limit",
                str(PR_LIST_LIMIT),
            ]
        )
        what = f"PRs for branch {head_ref}"
        try:
            items = json.loads(out or "x")
        except json.JSONDecodeError:
            return unavailable(f"{what}: request failed")
        if not isinstance(items, list) or not all(
            isinstance(i, dict) and type(i.get("number")) is int for i in items
        ):
            return unavailable(f"{what}: unexpected response shape")
        numbers = sorted(int(i["number"]) for i in items)
        if len(numbers) >= PR_LIST_LIMIT:
            return unavailable(f"{what}: hit the limit {PR_LIST_LIMIT}")
        return Fact(Outcome.FOUND, numbers, f"{len(numbers)} PR")

    def default_branch_fact(self, repo_slug: str) -> Fact[DefaultBranch]:
        """Default branch and the SHA of its head."""
        owner, name = repo_slug.split("/", 1)
        repository = self._graphql_repository(_DEFAULT_BRANCH_QUERY, o=owner, n=name)
        ref = (repository or {}).get("defaultBranchRef") or {}
        branch, sha = ref.get("name"), (ref.get("target") or {}).get("oid")
        if not _nonempty(branch) or not _nonempty(sha):
            return unavailable(f"default branch {repo_slug} could not be read")
        return Fact(Outcome.FOUND, DefaultBranch(str(branch), str(sha)), "read")

    def policy_version_fact_at(
        self, repo_slug: str, ref: str, path: str, sha: str
    ) -> Fact[bool]:
        """`sha` is a policy version: in the history of `ref` (or equal to its head) and changed `path`.

        `compare <sha>...<ref>`: `sha` — base, head of `ref` — head; base is an ancestor
        yields `ahead`, equality — `identical`; `behind`/`diverged` — not a version.
        "Changed `path`": the last commit touching `path` in history from `sha`
        inclusive is `sha` itself.
        """
        out = _gh(
            ["api", f"repos/{repo_slug}/compare/{sha}...{ref}", "--jq", ".status"]
        )
        status = (out or "").strip()
        if status not in ("ahead", "identical", "behind", "diverged"):
            return unavailable(f"compare {sha}...{ref}: not established")
        if status in ("behind", "diverged"):
            return Fact(Outcome.FOUND, False, f"{sha} not in history of {ref} ({status})")
        owner, name = repo_slug.split("/", 1)
        repository = self._graphql_repository(
            _TOUCHED_QUERY, o=owner, n=name, s=sha, p=path
        )
        commit = (repository or {}).get("object")
        try:
            nodes = commit["history"]["nodes"]
        except (KeyError, TypeError):
            return unavailable(f"history of {path} from {sha}: could not be read")
        if not isinstance(nodes, list) or (
            nodes
            and not (isinstance(nodes[0], dict) and _nonempty(nodes[0].get("oid")))
        ):
            return unavailable(f"history of {path} from {sha}: unexpected shape")
        touched = (
            bool(nodes) and isinstance(nodes[0], dict) and nodes[0].get("oid") == sha
        )
        return Fact(
            Outcome.FOUND, touched, f"{sha} {'changed' if touched else 'did not change'} {path}"
        )

    def compare_files_fact(
        self, repo_slug: str, base: str, head: str
    ) -> Fact[tuple[tuple[str, str], ...]]:
        """Files in the `base...head` range (REST compare); at the cap — UNAVAILABLE."""
        out = _gh(
            [
                "api",
                f"repos/{repo_slug}/compare/{base}...{head}",
                "--jq",
                "[.files[] | [.filename, .status]]",
            ]
        )
        try:
            rows = json.loads(out or "x")
        except json.JSONDecodeError:
            return unavailable(f"compare {base}...{head}: could not be read")
        if not isinstance(rows, list) or not all(
            isinstance(row, list) and len(row) == 2 and all(_nonempty(v) for v in row)
            for row in rows
        ):
            return unavailable(f"compare {base}...{head}: unexpected shape")
        pairs = tuple((str(f), str(s)) for f, s in rows)
        if len(pairs) >= COMPARE_FILES_CAP:
            return unavailable(f"compare {base}...{head}: cap {COMPARE_FILES_CAP}")
        return Fact(Outcome.FOUND, pairs, f"{len(pairs)} files")
```

- [ ] **Step 4: Connect to `ops.py`**

```diff
diff --git a/governance/ops.py b/governance/ops.py
index d2b8229..e6738fc 100644
--- a/governance/ops.py
+++ b/governance/ops.py
@@ -24,6 +24,12 @@ from typing import Protocol
 from urllib.parse import quote
 
 from governance import interview as _interview
+from governance.brief_facts import (
+    BriefFactsMixin,
+    BriefPrFacts,
+    DefaultBranch,
+    PrComment,
+)
 from governance.brief_input import descriptor_source_blobs, descriptor_source_paths
 from governance.decomposition_guard import DELIVERABLE_KINDS
 from governance.facts import Fact, Outcome, unavailable
@@ -224,6 +230,23 @@ class Ops(Protocol):
 
     def repo_file_fact(self, repo_slug: str, sha: str, path: str) -> Fact[str]: ...
 
+    # Brief-route facts (spec need-stage §11.4.6, `governance/brief_facts.py`).
+    def brief_pr_fact(self, repo_slug: str, pr: int) -> Fact[BriefPrFacts]: ...
+
+    def find_brief_pr_fact(self, repo_slug: str, head_ref: str) -> Fact[list[int]]: ...
+
+    def default_branch_fact(self, repo_slug: str) -> Fact[DefaultBranch]: ...
+
+    def pr_comments_fact(self, repo_slug: str, pr: int) -> Fact[list[PrComment]]: ...
+
+    def policy_version_fact_at(
+        self, repo_slug: str, ref: str, path: str, sha: str
+    ) -> Fact[bool]: ...
+
+    def compare_files_fact(
+        self, repo_slug: str, base: str, head: str
+    ) -> Fact[tuple[tuple[str, str], ...]]: ...
+
     def delete_remote_branch(self, repo_slug: str, branch: str) -> bool: ...
 
     def delete_local_branch(self, target_dir: str, branch: str) -> bool: ...
@@ -917,7 +940,7 @@ _AUTHOR_DSL = {
 }
 
 
-class RealOps:
+class RealOps(BriefFactsMixin):
     """RealOps: exact commands for external effects (spec §5/§8)."""
 
     def ensure_branch(self, target_dir: str, branch: str) -> None:
@@ -1961,15 +1984,26 @@ class RealOps:
         commit = repository["object"]
         if commit is None:
             return Fact(Outcome.ABSENT, None, f"commit {sha} not found in {repo_slug}")
-        entry = commit.get("file") if isinstance(commit, dict) else None
+        # Missing `file` field — incomplete response (or object is not a commit),
+        # not "file absent": only an explicit `file: null` — an established
+        # absence (engineer-route plan review, A8).
+        if not isinstance(commit, dict) or "file" not in commit:
+            return unavailable(f"{what}: response without file field")
+        entry = commit["file"]
         if entry is None:
             return Fact(Outcome.ABSENT, None, f"{path} absent at {repo_slug}@{sha}")
         blob = entry.get("object") if isinstance(entry, dict) else None
-        text = blob.get("text") if isinstance(blob, dict) else None
-        if not isinstance(text, str) or (
-            isinstance(blob, dict) and (blob.get("isBinary") or blob.get("isTruncated"))
+        # Full text is proven only by explicit `isBinary: false` and
+        # `isTruncated: false` with a string `text`: a missing field, `null`,
+        # or a different type — incomplete response, not "full text" (plan review, A10).
+        if (
+            not isinstance(blob, dict)
+            or not isinstance(blob.get("text"), str)
+            or blob.get("isBinary") is not False
+            or blob.get("isTruncated") is not False
         ):
             return unavailable(f"{what}: content could not be read")
+        text = blob["text"]
         return Fact(Outcome.FOUND, text, f"{path}@{sha} read")
 
     def local_branch_head_fact(self, target_dir: str, branch: str) -> Fact[str]:
```

Tests for `repo_file_fact` completeness — full enumeration of blob field forms (missing /
`null` / wrong type / string `"false"` / `true` / `false`): `FOUND` only for string
`text` and explicit `isBinary: false`, `isTruncated: false`; corrupted `file` record —
`UNAVAILABLE`:

```diff
diff --git a/tests/test_governance_ops_policy_facts.py b/tests/test_governance_ops_policy_facts.py
index b961b0d..e2fec8b 100644
--- a/tests/test_governance_ops_policy_facts.py
+++ b/tests/test_governance_ops_policy_facts.py
@@ -12,6 +12,8 @@ from __future__ import annotations
 import json
 import subprocess
 
+import pytest
+
 from governance.facts import Outcome
 from governance.ops import RealOps
 
@@ -116,3 +118,57 @@ def test_file_found_absent_unavailable(monkeypatch) -> None:
     assert RealOps().repo_file_fact(REPO, SHA, PATH).outcome is Outcome.UNAVAILABLE
     _gh(monkeypatch, None, rc=1)
     assert RealOps().repo_file_fact(REPO, SHA, PATH).outcome is Outcome.UNAVAILABLE
+
+
+def test_file_field_missing_is_unavailable_not_absent(monkeypatch) -> None:
+    """Incomplete response (`object: {}`) — UNAVAILABLE; ABSENT — only an explicit null."""
+    _gh(monkeypatch, {"data": {"repository": {"object": {}}}})
+    assert RealOps().repo_file_fact(REPO, SHA, PATH).outcome is Outcome.UNAVAILABLE
+
+
+_MISSING = object()
+_FORMS = {
+    "text": [_MISSING, None, 1, ["x"], "K=v\n"],
+    "isBinary": [_MISSING, None, 0, "false", True, False],
+    "isTruncated": [_MISSING, None, 0, "false", True, False],
+}
+
+
+def _blob(text, is_binary, is_truncated) -> dict:
+    blob = {}
+    for key, value in (
+        ("text", text),
+        ("isBinary", is_binary),
+        ("isTruncated", is_truncated),
+    ):
+        if value is not _MISSING:
+            blob[key] = value
+    return {"data": {"repository": {"object": {"file": {"object": blob}}}}}
+
+
+@pytest.mark.parametrize("text", _FORMS["text"])
+@pytest.mark.parametrize("is_binary", _FORMS["isBinary"])
+@pytest.mark.parametrize("is_truncated", _FORMS["isTruncated"])
+def test_file_fact_found_only_for_complete_text(
+    monkeypatch, text, is_binary, is_truncated
+) -> None:
+    """Exhaustive enumeration of field forms (plan review A8→A10): FOUND — only string text with
+    explicit `isBinary: false` and `isTruncated: false`; everything else — UNAVAILABLE."""
+    _gh(monkeypatch, _blob(text, is_binary, is_truncated))
+    fact = RealOps().repo_file_fact(REPO, SHA, PATH)
+    complete = text == "K=v\n" and is_binary is False and is_truncated is False
+    assert fact.outcome is (Outcome.FOUND if complete else Outcome.UNAVAILABLE)
+
+
+@pytest.mark.parametrize(
+    "obj",
+    [
+        {"file": {}},
+        {"file": {"object": None}},
+        {"file": "x"},
+        {"file": {"object": "x"}},
+    ],
+)
+def test_file_fact_malformed_entry_is_unavailable(monkeypatch, obj) -> None:
+    _gh(monkeypatch, {"data": {"repository": {"object": obj}}})
+    assert RealOps().repo_file_fact(REPO, SHA, PATH).outcome is Outcome.UNAVAILABLE
```

- [ ] **Step 5: Forge stand**

```python
"""Forge stand for the brief-route (§11.4.2–§11.4.3) and a consistent "world".

`FakeForge` implements the forge facts read by the act and policy predicates;
`consistent_world()` builds a world where everything lines up: brief-PR #7
is merged by the human from policy `P`, the merge-commit contains the brief and request,
the policy has not changed since. A test corrupts exactly one fact (pair rule §11.7).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path

from governance import approval_request as ar
from governance import discovery_approval as da
from governance.brief_facts import BriefPrFacts, DefaultBranch, PrComment
from governance.facts import Fact, Outcome, unavailable

FIX = Path(__file__).parent / "fixtures" / "discovery_approval"
DRAFT = (FIX / "draft-brief.md").read_text(encoding="utf-8")
SIGNED = (FIX / "signed-brief.md").read_text(encoding="utf-8")
HUMAN = "andrei-shtanakov"
MERGED_AT = "2026-10-08T10:00:00Z"
REPO = "owner/alpha"
DIR = "workstreams/WS-1/spec/00-discovery"
POLICY_REPO = "andrei-shtanakov/approval-policy"
POLICY_REF = "main"
POLICY_PATH = "policy/approvers.env"
P = "a1" * 20
C1 = "c1" * 20
C2 = "c2" * 20
MERGE = "d1" * 20
HEAD = "e1" * 20
BASE = "f1" * 20
PR = 7


@dataclass
class FakeForge:
    """Forge facts by fields; `unavailable_facts` drops selected facts."""

    prs: dict[int, BriefPrFacts] = field(default_factory=dict)
    files: dict[tuple[str, str], str] = field(default_factory=dict)
    comments: dict[int, list[PrComment]] = field(default_factory=dict)
    default_branch: DefaultBranch = field(
        default_factory=lambda: DefaultBranch("main", BASE)
    )
    policy_head: str = P
    #: sha → (in history of ref, changed the policy file)
    policy_versions: dict[str, bool] = field(default_factory=dict)
    compare: dict[tuple[str, str], tuple[tuple[str, str], ...]] = field(
        default_factory=dict
    )
    unavailable_facts: set[str] = field(default_factory=set)

    def _down(self, name: str) -> bool:
        return name in self.unavailable_facts

    def brief_pr_fact(self, repo_slug: str, pr: int) -> Fact[BriefPrFacts]:
        if self._down("pr") or pr not in self.prs:
            return unavailable(f"PR #{pr}")
        return Fact(Outcome.FOUND, self.prs[pr], "pr")

    def find_brief_pr_fact(self, repo_slug: str, head_ref: str) -> Fact[list[int]]:
        if self._down("find"):
            return unavailable("find")
        found = sorted(n for n, p in self.prs.items() if p.head_ref == head_ref)
        return Fact(Outcome.FOUND, found, "find")

    def default_branch_fact(self, repo_slug: str) -> Fact[DefaultBranch]:
        if self._down("default"):
            return unavailable("default")
        return Fact(Outcome.FOUND, self.default_branch, "default")

    def pr_comments_fact(self, repo_slug: str, pr: int) -> Fact[list[PrComment]]:
        if self._down("comments"):
            return unavailable("comments")
        return Fact(Outcome.FOUND, list(self.comments.get(pr, [])), "comments")

    def repo_file_fact(self, repo_slug: str, sha: str, path: str) -> Fact[str]:
        if self._down("file"):
            return unavailable("file")
        text = self.files.get((sha, path))
        if text is None:
            return Fact(Outcome.ABSENT, None, f"no {path}@{sha}")
        return Fact(Outcome.FOUND, text, "file")

    def policy_version_fact(self, repo_slug: str, branch: str, path: str) -> Fact[str]:
        if self._down("policy"):
            return unavailable("policy")
        return Fact(Outcome.FOUND, self.policy_head, "head")

    def policy_version_fact_at(
        self, repo_slug: str, ref: str, path: str, sha: str
    ) -> Fact[bool]:
        if self._down("history"):
            return unavailable("history")
        return Fact(Outcome.FOUND, self.policy_versions.get(sha, False), "history")

    def compare_files_fact(
        self, repo_slug: str, base: str, head: str
    ) -> Fact[tuple[tuple[str, str], ...]]:
        if self._down("compare") or (base, head) not in self.compare:
            return unavailable("compare")
        return Fact(Outcome.FOUND, self.compare[(base, head)], "compare")

    # World conveniences — not part of the Ops contract.
    def add_policy(self, sha: str, accounts: str = HUMAN, *, head: bool = True) -> None:
        """New policy version `sha` with membership `accounts`."""
        self.policy_versions[sha] = True
        self.files[(sha, POLICY_PATH)] = f"AUTHORIZED_APPROVER_ACCOUNTS={accounts}\n"
        if head:
            self.policy_head = sha

    def reconfirm(
        self,
        sha: str,
        *,
        author: str = HUMAN,
        created: str = "2026-10-09T00:00:00Z",
        edited: str | None = None,
        body: str | None = None,
    ) -> None:
        """Policy reconfirmation comment in the brief-PR."""
        text = body if body is not None else f"policy-reconfirm: {POLICY_REPO}@{sha}"
        self.comments.setdefault(PR, []).append(
            PrComment(
                f"C{len(self.comments.get(PR, []))}", author, text, created, edited
            )
        )

    def set_pr(self, **changes: object) -> None:
        """Replace fields of brief-PR #7."""
        self.prs[PR] = replace(self.prs[PR], **changes)  # type: ignore[arg-type]


def request(**changes: str) -> ar.ApprovalRequest:
    """World request (default — consistent)."""
    base = ar.ApprovalRequest(
        brief_self_hash=da.self_hash(DRAFT),
        policy_repo=POLICY_REPO,
        policy_ref=POLICY_REF,
        policy_path=POLICY_PATH,
        policy_sha=P,
        run_id="WS-1-abc123",
        ws_id="WS-1",
    )
    return replace(base, **changes)


def consistent_world(monkeypatch=None) -> FakeForge:
    """World where brief-PR #7 is a valid act of approving the fixture brief."""
    if monkeypatch is not None:
        monkeypatch.delenv("AUTHORIZED_APPROVER_ACCOUNTS", raising=False)
    forge = FakeForge()
    forge.prs[PR] = BriefPrFacts(
        number=PR,
        state="MERGED",
        base_ref="main",
        head_ref="brief/WS-1",
        head_sha=HEAD,
        files=((f"{DIR}/brief.md", "added"), (f"{DIR}/{ar.FILE_NAME}", "added")),
        merged_by=HUMAN,
        merged_at=MERGED_AT,
        merge_commit=MERGE,
    )
    for sha in (MERGE, HEAD):
        forge.files[(sha, f"{DIR}/brief.md")] = DRAFT
        forge.files[(sha, f"{DIR}/{ar.FILE_NAME}")] = ar.render(request())
    forge.add_policy(P)
    return forge
```

- [ ] **Step 6: Run — PASS** — `uv run --frozen pytest tests/test_governance_ops_brief_facts.py tests/test_governance_ops_policy_facts.py -q` → 226 passed (verified at task revision). Any kind of incomplete response —
`UNAVAILABLE`: no `pageInfo`/cursor stuck/head changed between pages; history node without `oid`; non-list for PR search and compare; comment node without `author`/`lastEditedAt` field (explicit `null` — established fact: account deleted / no edits). Existing `repo_file_fact` (also read by policy predicates): response without `file` field (`object: {}`) — `UNAVAILABLE`, not "file absent"; `ABSENT` — only explicit `file: null`; `text` not a string, `isBinary`/`isTruncated` not exactly `false` (including missing field) — `UNAVAILABLE`. `mergedBy`/`mergeCommit` not an object — `UNAVAILABLE`.

- [ ] **Step 7: Commit** — `feat(need): forge facts for brief-route and forge stand (§11.4.6)`.

---

### Task 4: Act and policy predicates

**Files:**
- Create: `governance/brief_provenance.py`
- Create: `tests/provenance_cases.py` (shared defect sets: also run by spec-loop input
  in Part B, Task 8)
- Test: `tests/test_brief_provenance.py`

**Interfaces:**
- Consumes: Task 1 (`self_hash`, `verify`), Task 2 (`parse`, `FILE_NAME`, `BRIEF`),
  Task 3 (facts), `policy_rule.policy_source()`, `policy_rule.policy_accounts()`,
  `approval_facts.policy_snapshot(ops, pinned_sha=None)`.
- Produces:

```python
@dataclass(frozen=True)
class Act: repo; pr; dir; merge_commit; merged_by; merged_at; brief_self_hash; act_policy_sha; request
    def as_record(self) -> dict[str, object]   # interview.approval (report)
@dataclass(frozen=True)
class Refusal: reason: str; detail: str; retry: bool = False
@dataclass(frozen=True)
class PolicyOk: current: str; working: str
def files_dir(facts: BriefPrFacts) -> str | Refusal
def read_act(ops, repo: str, pr: int) -> Act | Refusal
def check_operator_brief(act: Act, text: str) -> Refusal | None
def working_version(ops, act: Act) -> str | Refusal
def check_policy(ops, act: Act) -> PolicyOk | Refusal
def reconfirm_line(policy_repo: str, sha: str) -> str
```

Causes for `Refusal.reason`: `pr_not_merged`, `pr_wrong_base`, `pr_files`,
`request_invalid`, `request_coordinates`, `brief_hash`, `not_policy_version`,
`merger_not_in_act_policy`, `operator_brief`, `envelope_mismatch`, `policy_forbidden`,
`upstream_policy_drift`, `merger_not_in_current_policy`, `forge_unavailable`
(`retry=True`).

- [ ] **Step 1: Defect sets** — single source for predicates (here) and for the full
spec-loop input (Part B): `ACT_DEFECTS` (T19–T22, T25), `OPERATOR_DEFECTS` (T14–T18,
T22 — including an honestly signed DIFFERENT brief in the buffer and consistent "brief + request" in
a commit different from the buffer), `POLICY_DEFECTS` (T26, T27 — each twin by one
defect), `ACT_UNAVAILABLE`/`POLICY_UNAVAILABLE` (T31):

```python
"""Shared defect sets for act and policy (spec need-stage §11.7, T14–T27, T31).

Each case corrupts EXACTLY one fact of the consistent world `consistent_world()`.
One set is run by the predicates (`tests/test_brief_provenance.py`, Task 4) and by the full
spec-loop input (`tests/test_governance_spec_loop.py`, Task 8 part B): a new
defect form added here is verified at both levels at once.
"""

from __future__ import annotations

from collections.abc import Callable

from governance import approval_request as ar
from governance import discovery_approval as da
from tests.forge_fake import (
    C1,
    DIR,
    DRAFT,
    HUMAN,
    MERGE,
    MERGED_AT,
    POLICY_PATH,
    POLICY_REPO,
    PR,
    SIGNED,
    FakeForge,
    P,
    request,
)

Spoil = Callable[[FakeForge], None]

BRIEF = f"{DIR}/brief.md"
REQUEST = f"{DIR}/{ar.FILE_NAME}"
#: A different brief of the same format, honestly signed by the same merge event.
OTHER_DRAFT = DRAFT.replace("## Goals", "## Goals\n\nanother brief\n", 1)
OTHER_SIGNED = da._approval.stamp(
    OTHER_DRAFT, da._approval.MergeEvent(HUMAN, MERGED_AT, MERGE)
)


def _request_file(forge: FakeForge, **changes: str) -> None:
    forge.files[(MERGE, REQUEST)] = ar.render(request(**changes))


def _commit_other_brief(forge: FakeForge) -> None:
    """Brief and request in the merge-commit are consistent with each other, but the brief is different."""
    forge.files[(MERGE, BRIEF)] = OTHER_DRAFT
    _request_file(forge, brief_self_hash=da.self_hash(OTHER_DRAFT))


def _files(*files: tuple[str, str]) -> Spoil:
    return lambda f: f.set_pr(files=files)


#: (id, corruption, reason `read_act`) — T19–T22, T25.
ACT_DEFECTS: list[tuple[str, Spoil, str]] = [
    (
        "not-merged",
        lambda f: f.set_pr(
            state="OPEN", merged_by=None, merged_at=None, merge_commit=None
        ),
        "pr_not_merged",
    ),
    ("wrong-base", lambda f: f.set_pr(base_ref="side"), "pr_wrong_base"),
    ("only-brief", _files((BRIEF, "added")), "pr_files"),
    (
        "extra-file",
        lambda f: f.set_pr(files=f.prs[PR].files + (("x.txt", "added"),)),
        "pr_files",
    ),
    (
        "bundle-pr",
        lambda f: f.set_pr(
            files=f.prs[PR].files + (("x/30-decomposition.md", "added"),)
        ),
        "pr_files",
    ),
    ("modified", _files((BRIEF, "modified"), (REQUEST, "added")), "pr_files"),
    (
        "two-dirs",
        _files(
            ("a/00-discovery/brief.md", "added"),
            (f"b/00-discovery/{ar.FILE_NAME}", "added"),
        ),
        "pr_files",
    ),
    (
        "not-00-discovery",
        _files(("a/brief.md", "added"), (f"a/{ar.FILE_NAME}", "added")),
        "pr_files",
    ),
    (
        "coords-repo",
        lambda f: _request_file(f, policy_repo="o/other"),
        "request_coordinates",
    ),
    ("coords-ref", lambda f: _request_file(f, policy_ref="dev"), "request_coordinates"),
    (
        "coords-path",
        lambda f: _request_file(f, policy_path="x.env"),
        "request_coordinates",
    ),
    (
        "brief-hash",
        lambda f: f.files.__setitem__((MERGE, BRIEF), DRAFT + "\nedit\n"),
        "brief_hash",
    ),
    (
        "p-not-version",
        lambda f: f.policy_versions.__setitem__(P, False),
        "not_policy_version",
    ),
    (
        "merger-out-of-p",
        lambda f: f.files.__setitem__(
            (P, POLICY_PATH), "AUTHORIZED_APPROVER_ACCOUNTS=other\n"
        ),
        "merger_not_in_act_policy",
    ),
]


def _none(forge: FakeForge) -> None:
    return None


#: (id, world corruption, operator buffer, reason `check_operator_brief`) — T14–T18, T22.
OPERATOR_DEFECTS: list[tuple[str, Spoil, str, str]] = [
    ("draft", _none, DRAFT, "operator_brief"),
    (
        "no-hash",
        _none,
        SIGNED.replace("approved_content_hash", "x_hash"),
        "operator_brief",
    ),
    ("edited", _none, SIGNED + "\nedit\n", "operator_brief"),
    ("crlf", _none, SIGNED.replace("\n", "\r\n"), "operator_brief"),
    (
        "approver",
        _none,
        SIGNED.replace(f"approver: {HUMAN}", "approver: someone"),
        "envelope_mismatch",
    ),
    (
        "approved-at",
        _none,
        SIGNED.replace(
            "approved_at: '2026-10-08T10:00:00Z'",
            "approved_at: '2026-10-08T11:00:00Z'",
        ),
        "envelope_mismatch",
    ),
    # T22, second pair: honestly signed, but a DIFFERENT brief in the buffer.
    ("buffer-other-brief", _none, OTHER_SIGNED, "operator_brief"),
    # T22: brief and request in the commit are consistent, but this is not the buffer brief.
    ("commit-other-brief", _commit_other_brief, SIGNED, "operator_brief"),
]


def _reconfirm(sha: str = C1, **kwargs: str) -> Spoil:
    def spoil(forge: FakeForge) -> None:
        forge.add_policy(C1, f"{HUMAN},helper")
        forge.reconfirm(sha, **kwargs)

    return spoil


def _drift(forge: FakeForge) -> None:
    forge.add_policy(C1)


def _merger_out_of_c(forge: FakeForge) -> None:
    forge.add_policy(C1, "helper")
    forge.reconfirm(C1, author="helper")


#: (id, corruption, reason `check_policy`) — T26, T27 (each twin by one defect).
POLICY_DEFECTS: list[tuple[str, Spoil, str]] = [
    ("drift-no-reconfirm", _drift, "upstream_policy_drift"),
    ("author-not-in-policy", _reconfirm(author="stranger"), "upstream_policy_drift"),
    ("ai-prosto", _reconfirm(author="ai-prosto"), "upstream_policy_drift"),
    ("edited", _reconfirm(edited="2026-10-09T01:00:00Z"), "upstream_policy_drift"),
    (
        "before-merge",
        _reconfirm(created="2026-10-07T00:00:00Z"),
        "upstream_policy_drift",
    ),
    ("not-a-version", _reconfirm("9" * 40), "upstream_policy_drift"),
    ("points-to-p", _reconfirm(P), "upstream_policy_drift"),
    (
        "other-coords",
        _reconfirm(body=f"policy-reconfirm: o/other@{C1}"),
        "upstream_policy_drift",
    ),
    (
        "extra-text",
        _reconfirm(body=f"policy-reconfirm: {POLICY_REPO}@{C1} thank you"),
        "upstream_policy_drift",
    ),
    ("merger-out-of-c", _merger_out_of_c, "merger_not_in_current_policy"),
]

#: Facts whose unavailability means "retry" (T31): act and policy.
ACT_UNAVAILABLE = ["pr", "default", "file", "history"]
POLICY_UNAVAILABLE = ["comments", "policy"]


def ids(cases: list) -> list[str]:
    """Parametrization identifiers — first element of a case."""
    return [case[0] for case in cases]
```

- [ ] **Step 2: Predicate tests** (each corrupts exactly one fact of the consistent world)

```python
"""Act (§11.4.2) and policy (§11.4.3) predicates on the forge stand.

Each test corrupts EXACTLY one fact of the consistent world; the world itself is a twin
(`test_consistent_world_passes`).
"""

from __future__ import annotations

import pytest

from governance import approval_request as ar
from governance import brief_provenance as bp
from tests.approval_request_cases import DEFECTS
from tests.forge_fake import (
    C1,
    C2,
    MERGE,
    POLICY_REPO,
    PR,
    REPO,
    SIGNED,
    P,
    consistent_world,
    request,
)
from tests.provenance_cases import (
    ACT_DEFECTS,
    ACT_UNAVAILABLE,
    OPERATOR_DEFECTS,
    POLICY_DEFECTS,
    POLICY_UNAVAILABLE,
    REQUEST,
    ids,
)


@pytest.fixture()
def world(monkeypatch):
    return consistent_world(monkeypatch)


def _act(forge) -> bp.Act:
    act = bp.read_act(forge, REPO, PR)
    assert isinstance(act, bp.Act), act
    return act


def _refused(result, reason: str) -> None:
    assert isinstance(result, bp.Refusal), result
    assert result.reason == reason, result


def test_consistent_world_passes(world) -> None:
    act = _act(world)
    assert bp.check_operator_brief(act, SIGNED) is None
    ok = bp.check_policy(world, act)
    assert isinstance(ok, bp.PolicyOk) and ok.current == ok.working == P


def test_act_record_has_spec_fields(world) -> None:
    record = _act(world).as_record()
    assert set(record) == {
        "repo",
        "pr",
        "dir",
        "merge_commit",
        "approver",
        "approved_at",
        "self_hash",
        "act_policy_sha",
    }


def test_manual_envelope_mirroring_the_merge_is_accepted(world) -> None:  # T17
    # The fixture envelope is signed by the neighbor's `stamp`, but is indistinguishable
    # from a hand-written exact mirror: record authorship is not verified.
    assert bp.check_operator_brief(_act(world), SIGNED) is None


@pytest.mark.parametrize(("_id", "spoil", "reason"), ACT_DEFECTS, ids=ids(ACT_DEFECTS))
def test_each_act_defect_refuses(world, _id, spoil, reason) -> None:  # T19–T22, T25
    spoil(world)
    _refused(bp.read_act(world, REPO, PR), reason)


@pytest.mark.parametrize(("case", "mutate", "_m"), DEFECTS, ids=[d[0] for d in DEFECTS])
def test_merged_request_defects_refuse(world, case, mutate, _m) -> None:  # T21a/T21b
    world.files[(MERGE, REQUEST)] = mutate(ar.render(request()))
    _refused(bp.read_act(world, REPO, PR), "request_invalid")


@pytest.mark.parametrize("fact", ACT_UNAVAILABLE)
def test_unavailable_is_retry_not_rejection(world, fact) -> None:  # T31
    world.unavailable_facts.add(fact)
    got = bp.read_act(world, REPO, PR)
    _refused(got, "forge_unavailable")
    assert got.retry and "not approved" not in got.detail


@pytest.mark.parametrize(
    ("_id", "spoil", "text", "reason"), OPERATOR_DEFECTS, ids=ids(OPERATOR_DEFECTS)
)
def test_operator_brief_defects(
    world, _id, spoil, text, reason
) -> None:  # T14–T18, T22
    spoil(world)
    _refused(bp.check_operator_brief(_act(world), text), reason)


def test_drift_without_reconfirm_stops(world) -> None:  # T26
    world.add_policy(C1)
    got = bp.check_policy(world, _act(world))
    _refused(got, "upstream_policy_drift")
    assert bp.reconfirm_line(POLICY_REPO, C1) in got.detail


def test_valid_reconfirm_continues(world) -> None:  # T27
    world.add_policy(C1)
    world.reconfirm(C1)
    got = bp.check_policy(world, _act(world))
    assert isinstance(got, bp.PolicyOk) and got.working == C1


@pytest.mark.parametrize(
    ("_id", "spoil", "reason"), POLICY_DEFECTS, ids=ids(POLICY_DEFECTS)
)
def test_each_policy_defect_refuses(world, _id, spoil, reason) -> None:  # T26, T27
    spoil(world)
    _refused(bp.check_policy(world, _act(world)), reason)


def test_reconfirm_does_not_replace_merger_membership(world) -> None:  # T27
    world.add_policy(C1, "helper")
    world.reconfirm(C1, author="helper")
    _refused(bp.check_policy(world, _act(world)), "merger_not_in_current_policy")


def test_edited_or_deleted_reconfirm_stops_counting(world) -> None:  # Review Focus
    world.add_policy(C1)
    world.reconfirm(C1)
    assert isinstance(bp.check_policy(world, _act(world)), bp.PolicyOk)
    world.comments[PR] = []
    _refused(bp.check_policy(world, _act(world)), "upstream_policy_drift")


def test_latest_reconfirm_wins(world) -> None:  # T28 (logic)
    world.add_policy(C1)
    world.reconfirm(C1, created="2026-10-09T00:00:00Z")
    world.add_policy(C2)
    _refused(bp.check_policy(world, _act(world)), "upstream_policy_drift")
    world.reconfirm(C2, created="2026-10-10T00:00:00Z")
    assert bp.check_policy(world, _act(world)).working == C2


@pytest.mark.parametrize("fact", POLICY_UNAVAILABLE)
def test_policy_unavailable_is_retry(world, fact) -> None:
    act = _act(world)
    world.unavailable_facts.add(fact)
    got = bp.check_policy(world, act)
    _refused(got, "forge_unavailable")
    assert got.retry


def test_unavailable_while_judging_reconfirm_is_retry(world) -> None:  # P5
    world.add_policy(C1)
    world.reconfirm(C1)
    act = _act(world)
    world.unavailable_facts.add("history")
    got = bp.check_policy(world, act)
    _refused(got, "forge_unavailable")
    assert got.retry


def test_malformed_comments_stop_policy_with_retry(monkeypatch) -> None:
    """Adapter → policy chain: an incomplete response about confirmations does not
    allow continuing with the previous W — it requires a retry."""
    from governance.ops import RealOps
    from tests.test_governance_ops_brief_facts import _comment, _gh, _page

    world = consistent_world(monkeypatch)
    world.add_policy(C1)
    world.reconfirm(C1)
    act = bp.read_act(world, "owner/alpha", 7)
    assert isinstance(act, bp.Act)
    node = _comment()
    del node["author"]
    _gh(monkeypatch, [(0, _page([node], key="comments"))])
    world.pr_comments_fact = RealOps().pr_comments_fact  # type: ignore[method-assign]
    got = bp.check_policy(world, act)
    assert isinstance(got, bp.Refusal) and got.retry


def test_incomplete_read_of_later_reconfirm_policy_is_retry(monkeypatch) -> None:
    """A8: incomplete reading of late-confirmation membership does not allow
    continuing with the previous W — this is a retry, not "confirmation is invalid"."""
    from governance.facts import unavailable

    world = consistent_world(monkeypatch)
    world.add_policy(C1)
    world.reconfirm(C1, created="2026-10-09T00:00:00Z")
    world.add_policy(C2, head=False)
    world.reconfirm(C2, created="2026-10-10T00:00:00Z")
    act = bp.read_act(world, REPO, PR)
    assert isinstance(act, bp.Act)
    real = world.repo_file_fact

    def flaky(repo_slug, sha, path):
        if sha == C2:
            return unavailable("response missing file field")
        return real(repo_slug, sha, path)

    world.repo_file_fact = flaky  # type: ignore[method-assign]
    got = bp.check_policy(world, act)
    assert isinstance(got, bp.Refusal) and got.retry


@pytest.mark.parametrize(
    "blob",
    [
        {"text": "AUTHORIZED_APPROVER_ACCOUNTS=andrei-shtanakov\n"},
        {"text": "AUTHORIZED_APPROVER_ACCOUNTS=andrei-shtanakov\n", "isBinary": False},
        {
            "text": "AUTHORIZED_APPROVER_ACCOUNTS=andrei-shtanakov\n",
            "isBinary": None,
            "isTruncated": False,
        },
    ],
    ids=["no-flags", "no-truncated", "binary-null"],
)
def test_incomplete_policy_blob_of_later_reconfirm_is_retry(monkeypatch, blob) -> None:
    """A10, adapter RealOps.repo_file_fact → check_policy chain: incomplete response about
    late-confirmation membership — retry, not continuation with previous W."""
    import json
    import subprocess

    from governance.ops import RealOps

    world = consistent_world(monkeypatch)
    world.add_policy(C1)
    world.reconfirm(C1, created="2026-10-09T00:00:00Z")
    world.add_policy(C2, head=False)
    world.reconfirm(C2, created="2026-10-10T00:00:00Z")
    act = bp.read_act(world, REPO, PR)
    assert isinstance(act, bp.Act)
    real = world.repo_file_fact
    payload = {"data": {"repository": {"object": {"file": {"object": blob}}}}}

    def fake_run(argv, **kwargs):
        return subprocess.CompletedProcess(
            argv, 0, stdout=json.dumps(payload), stderr=""
        )

    def via_adapter(repo_slug, sha, path):
        if sha != C2:
            return real(repo_slug, sha, path)
        monkeypatch.setattr(subprocess, "run", fake_run)
        return RealOps().repo_file_fact(repo_slug, sha, path)

    world.repo_file_fact = via_adapter  # type: ignore[method-assign]
    got = bp.check_policy(world, act)
    assert isinstance(got, bp.Refusal) and got.retry
```

- [ ] **Step 3: Run — FAIL** (no module).

- [ ] **Step 4: Implementation**

```python
"""Provenance of the upstream engineer route — forge facts only (§11.4.2–§11.4.3).

`read_act` derives the act from the brief-PR: change form, request and brief from
the merge commit, act policy pin `P`. `check_operator_brief` compares bytes
of the file (operator's or durable copy) against the act. `check_policy` computes
the working version `W` from human confirmation comments and compares it with
the current `C`. Neither `run.json` nor local git is a source (§11.1.2).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath

import yaml

from governance import approval_facts, approval_request, discovery_approval, policy_rule
from governance.approval_request import ApprovalRequest
from governance.brief_facts import BriefPrFacts
from governance.facts import Outcome

RECONFIRM_PREFIX = "policy-reconfirm: "
_SHA = re.compile(r"\A[0-9a-f]{40}\Z")


@dataclass(frozen=True)
class Act:
    """Brief approval act derived from the forge."""

    repo: str
    pr: int
    dir: str
    merge_commit: str
    merged_by: str
    merged_at: str
    brief_self_hash: str
    act_policy_sha: str
    request: ApprovalRequest

    def as_record(self) -> dict[str, object]:
        """Record for `interview.approval` — a report, not a trust source."""
        return {
            "repo": self.repo,
            "pr": self.pr,
            "dir": self.dir,
            "merge_commit": self.merge_commit,
            "approver": self.merged_by,
            "approved_at": self.merged_at,
            "self_hash": self.brief_self_hash,
            "act_policy_sha": self.act_policy_sha,
        }


@dataclass(frozen=True)
class Refusal:
    """Predicate refusal; `retry` — fact not established ("retry")."""

    reason: str
    detail: str
    retry: bool = False


@dataclass(frozen=True)
class PolicyOk:
    """Policy allows continuation: current `current` == working `working`."""

    current: str
    working: str


def _unavailable(detail: str) -> Refusal:
    return Refusal(
        "forge_unavailable", f"forge fact not established — retry: {detail}", True
    )


def reconfirm_line(policy_repo: str, sha: str) -> str:
    """Exactly the string a human leaves as a comment (§11.4.3)."""
    return f"{RECONFIRM_PREFIX}{policy_repo}@{sha}"


def files_dir(facts: BriefPrFacts) -> str | Refusal:
    """Directory `…/00-discovery` if PR changes are exactly brief and request (`added`)."""
    paths = [PurePosixPath(p) for p, _ in facts.files]
    dirs = {str(p.parent) for p in paths}
    if (
        len(facts.files) != 2
        or {s for _, s in facts.files} != {"added"}
        or len(dirs) != 1
        or {p.name for p in paths}
        != {approval_request.BRIEF, approval_request.FILE_NAME}
        or PurePosixPath(next(iter(dirs))).name != "00-discovery"
    ):
        return Refusal(
            "pr_files",
            f"PR changes {list(facts.files)} != brief + request in a single …/00-discovery",
        )
    return next(iter(dirs))


def _version_refusal(ops, sha: str) -> Refusal | None:
    """`sha` is a policy version from the SSOT source (history of ref, touched file)."""
    repo, ref, path = policy_rule.policy_source()
    fact = ops.policy_version_fact_at(repo, ref, path, sha)
    if fact.outcome is Outcome.UNAVAILABLE:
        return _unavailable(fact.detail)
    if fact.value is not True:
        return Refusal("not_policy_version", f"{sha} is not a version of {repo}:{path}@{ref}")
    return None


def _accounts(ops, sha: str) -> frozenset[str] | Refusal:
    """Membership of version `sha` (historical read by SHA, §11.4.3)."""
    repo, _, path = policy_rule.policy_source()
    fact = ops.repo_file_fact(repo, sha, path)
    if fact.outcome is Outcome.UNAVAILABLE:
        return _unavailable(fact.detail)
    accounts = (
        policy_rule.policy_accounts(fact.value)
        if fact.outcome is Outcome.FOUND and isinstance(fact.value, str)
        else None
    )
    if accounts is None:
        return Refusal("not_policy_version", f"policy {sha}: membership not readable")
    return accounts


def _read_merged(ops, repo: str, sha: str, path: str) -> str | Refusal:
    fact = ops.repo_file_fact(repo, sha, path)
    if fact.outcome is Outcome.UNAVAILABLE:
        return _unavailable(fact.detail)
    if fact.outcome is not Outcome.FOUND or not isinstance(fact.value, str):
        return Refusal("pr_files", f"no {path}@{sha}")
    return fact.value


def read_act(ops, repo: str, pr: int) -> Act | Refusal:
    """§11.4.2 items 3–5 and 7: act from brief-PR, without operator file."""
    pr_fact = ops.brief_pr_fact(repo, pr)
    if pr_fact.outcome is Outcome.UNAVAILABLE:
        return _unavailable(pr_fact.detail)
    facts: BriefPrFacts = pr_fact.value
    if facts.state != "MERGED" or not facts.merge_commit:
        return Refusal("pr_not_merged", f"PR #{pr}: {facts.state}")
    default = ops.default_branch_fact(repo)
    if default.outcome is Outcome.UNAVAILABLE:
        return _unavailable(default.detail)
    if facts.base_ref != default.value.name:
        return Refusal(
            "pr_wrong_base",
            f"PR #{pr} merged into {facts.base_ref}, not into {default.value.name}",
        )
    dir_ = files_dir(facts)
    if isinstance(dir_, Refusal):
        return dir_
    req_text = _read_merged(
        ops, repo, facts.merge_commit, f"{dir_}/{approval_request.FILE_NAME}"
    )
    if isinstance(req_text, Refusal):
        return req_text
    brief_text = _read_merged(
        ops, repo, facts.merge_commit, f"{dir_}/{approval_request.BRIEF}"
    )
    if isinstance(brief_text, Refusal):
        return brief_text
    try:
        req = approval_request.parse(req_text)
    except approval_request.RequestError as exc:
        return Refusal("request_invalid", str(exc))
    if (
        req.policy_repo,
        req.policy_ref,
        req.policy_path,
    ) != policy_rule.policy_source():
        return Refusal("request_coordinates", "request policy coordinates != SSOT")
    try:
        merged_hash = discovery_approval.self_hash(brief_text)
    except discovery_approval.NotABrief as exc:
        return Refusal("brief_hash", f"content in merge commit is not a brief: {exc}")
    if merged_hash != req.brief_self_hash:
        return Refusal("brief_hash", "brief self-hash in commit != request")
    refusal = _version_refusal(ops, req.policy_sha)
    if refusal is not None:
        return refusal
    accounts = _accounts(ops, req.policy_sha)
    if isinstance(accounts, Refusal):
        return accounts
    if facts.merged_by not in accounts:
        return Refusal(
            "merger_not_in_act_policy",
            f"{facts.merged_by} not in act policy {req.policy_sha}",
        )
    return Act(
        repo=repo,
        pr=pr,
        dir=dir_,
        merge_commit=facts.merge_commit,
        merged_by=str(facts.merged_by),
        merged_at=str(facts.merged_at),
        brief_self_hash=merged_hash,
        act_policy_sha=req.policy_sha,
        request=req,
    )


def _frontmatter(text: str) -> dict:
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    try:
        meta = yaml.safe_load(text[4:end]) if end != -1 else None
    except yaml.YAMLError:
        return {}
    return meta if isinstance(meta, dict) else {}


def check_operator_brief(act: Act, text: str) -> Refusal | None:
    """§11.4.2 items 1 (CR), 2 (honest envelope) and 5–6 (link to act)."""
    if "\r" in text:
        return Refusal("operator_brief", "CR in file: LF required")
    try:
        own = discovery_approval.self_hash(text)
    except discovery_approval.NotABrief as exc:
        return Refusal("operator_brief", f"not a brief: {exc}")
    debt = discovery_approval.verify(text)
    if debt is not None:
        return Refusal("operator_brief", f"signature not honest ({debt})")
    if own != act.brief_self_hash:
        return Refusal("operator_brief", "file self-hash != merged brief")
    meta = _frontmatter(text)
    if (
        meta.get("approver") != act.merged_by
        or meta.get("approved_at") != act.merged_at
    ):
        return Refusal("envelope_mismatch", "envelope does not mirror the merge event")
    return None


def _candidate_sha(body: str, policy_repo: str) -> str | None:
    """SHA from the body if the body is exactly the confirmation string; otherwise None."""
    prefix = f"{RECONFIRM_PREFIX}{policy_repo}@"
    sha = body[len(prefix) :] if body.startswith(prefix) else ""
    if _SHA.match(sha) and body == reconfirm_line(policy_repo, sha):
        return sha
    return None


def working_version(ops, act: Act) -> str | Refusal:
    """`W`: SHA of the last valid confirmation, otherwise `P` (§11.4.3).

    An invalid confirmation (wrong string, edited, before merge, not
    a version, author outside the confirmed policy) is skipped; an unestablished
    fact about it — `Refusal(retry=True)`, not "no confirmation".
    """
    fact = ops.pr_comments_fact(act.repo, act.pr)
    if fact.outcome is Outcome.UNAVAILABLE:
        return _unavailable(fact.detail)
    policy_repo = policy_rule.policy_source()[0]
    working = act.act_policy_sha
    for comment in sorted(fact.value, key=lambda c: c.created_at):
        sha = _candidate_sha(comment.body, policy_repo)
        if (
            sha is None
            or comment.last_edited_at is not None
            or comment.created_at <= act.merged_at
        ):
            continue
        refusal = _version_refusal(ops, sha)
        if refusal is not None:
            if refusal.retry:
                return refusal
            continue
        accounts = _accounts(ops, sha)
        if isinstance(accounts, Refusal):
            if accounts.retry:
                return accounts
            continue
        if comment.author in accounts:
            working = sha
    return working


def check_policy(ops, act: Act) -> PolicyOk | Refusal:
    """§11.4.3 items 2–5: `W` from comments, `C` — current, merger in `C`."""
    snapshot = approval_facts.policy_snapshot(ops, pinned_sha=None)
    if snapshot.outcome is Outcome.UNAVAILABLE:
        return _unavailable(snapshot.detail)
    if snapshot.outcome is not Outcome.FOUND:
        return Refusal(
            "policy_forbidden", f"policy not established: {snapshot.detail}"
        )
    current = snapshot.value.sha
    working = working_version(ops, act)
    if isinstance(working, Refusal):
        return working
    if current != working:
        policy_repo = policy_rule.policy_source()[0]
        return Refusal(
            "upstream_policy_drift",
            f"policy changed: act {act.act_policy_sha}, working {working}, "
            f"current {current}; confirmation — human comment from "
            f"policy in PR #{act.pr}: {reconfirm_line(policy_repo, current)}",
        )
    if act.merged_by not in snapshot.value.accounts:
        return Refusal(
            "merger_not_in_current_policy", f"{act.merged_by} not in policy {current}"
        )
    return PolicyOk(current, working)
```

- [ ] **Step 5: Run — PASS** — `uv run --frozen pytest tests/test_brief_provenance.py -q` → 66 passed (verified; including the chain "RealOps adapter →
`check_policy`": incomplete reconfirmation response — retry, not continuation on old `W`).

- [ ] **Step 6: Mutation verification** — each mutation removes one check, the test
must fail (script `mutate_task4.sh` in execution log): `edited`,
`before-merge`, `author`, `base`, `retry-propagate`, `envelope`, `brief-hash`,
`act-policy`, `current-policy`, `drift` — 10/10 caught (verified).

- [ ] **Step 7: Commit** — `feat(need): act and policy predicates (§11.4.2–§11.4.3)`.

---

### Task 5: Run locking at process entry

**Files:**
- Create: `governance/run_lock.py`, `tests/locked_runner.py`
- Modify: `governance/runner.py` — `lock` (keyword-only, required) in `start`,
  `advance`, `resume`, `reopen`, `verify`, `attach_session` and internal
  `_resume_wave`, `_finalize_wave`, `_next_wave`, `_reconcile_pr_merged_out_of_band`;
  `rl.require(lock, …)` as first line of public functions; CLI `_main` → `_run_command`
  under lock
- Modify: `governance/spec_loop.py` — `main` (lock right after run selection and
  after recovery from GitHub, `run.json` re-read under it; new run —
  lock around `runner.start`), `_dispatch(state, ops, lock)`
- Modify (mechanically): `tests/test_governance_runner.py`,
  `tests/test_governance_waves_e2e.py`, `tests/test_halt_gate.py`,
  `tests/test_governance_historical_ledgers.py`, `tests/test_governance_approve_node.py`,
  `tests/test_governance_spec_loop.py`
- Test: `tests/test_run_lock.py`

**Interfaces:**
- Produces: `RunLock(run_id, fd)`, `LockBusy`, `run_lock(run_id)` (context manager),
  `lock_path(run_id)` (`<RUNS_ROOT>-locks/<run_id>.lock` — §11.4.5 in revision 7 clarification,
  owner's decision), `require(lock, run_id)` (`TypeError` without token, `ValueError` —
  wrong run). Guarantees (§11.4.5): path computed by one function; file not deleted on
  release (one inode); crash between lock acquisition and reservation does not
  create a run directory; two launches of the same `run_id` use the same file.
- Entry points in `spec_loop.main`: `--run-id` — lock before first `load`;
  search — EACH found run is locked and re-read before decisions on statuses
  (including `--new-run`); recovery from GitHub receives `acquire` callback and takes
  the lock as soon as `run_id` is known — before reading and writing the ledger.
- `verify` — the only function that creates a new run: it takes the CHILD lock
  itself right after selecting its id and holds it until the end of S8 (parent is held by entry).
- Call graph receiving the token (verified by `grep` over `governance/`): spec-loop
  (`runner.start`, `runner.resume` ×2, `runner.attach_session`), runner CLI
  (`start`/`resume`/`reopen`/`verify`), inside runner — all paths to `advance`
  (`start`, `resume`, `_resume_wave`, `_finalize_wave`, `reopen`, `_next_wave`,
  `_reconcile_pr_merged_out_of_band`). `verify` locks the PARENT (child — new
  `run_id`, S8 without `advance`). `console.py` calls the runner only via CLI subprocess —
  the lock is taken by the CLI.

- [ ] **Step 1: Lock module**

```python
"""Run locking (spec need-stage §11.4.5).

One lock per process entry point: entry points (spec-loop, runner CLI, brief-tools)
acquire it immediately after selecting a run and re-read `run.json` while holding it;
runner functions do not acquire it themselves but require a `RunLock` token. The lock
file lives next to `RUNS_ROOT`, not inside the run directory: an empty directory
without `run.json` would be considered a corrupted ledger by `find_runs`.

The descriptor is not inherited (`O_CLOEXEC` by default); it is passed to the neighbor
explicitly — `subprocess(..., pass_fds=(lock.fd,))`: as long as the process holding
the file descriptor is alive, the run is occupied, even if the parent has already died.
"""

from __future__ import annotations

import fcntl
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from governance import run_state as rs


@dataclass(frozen=True)
class RunLock:
    """Token: process holds the run lock for `run_id` via descriptor `fd`."""

    run_id: str
    fd: int


class LockBusy(RuntimeError):
    """Run is being executed by another process."""


def lock_path(run_id: str) -> Path:
    """Run lock file: `<RUNS_ROOT>-locks/<run_id>.lock`."""
    rs.validate_id_component(run_id, label="run_id")
    root = rs.RUNS_ROOT.with_name(rs.RUNS_ROOT.name + "-locks")
    return root / f"{run_id}.lock"


@contextmanager
def run_lock(run_id: str) -> Iterator[RunLock]:
    """Exclusive non-blocking run lock; busy — `LockBusy`."""
    path = lock_path(run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o644)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise LockBusy(f"run {run_id} is being executed by another process") from exc
        yield RunLock(run_id, fd)
    finally:
        os.close(fd)


def require(lock: RunLock, run_id: str) -> None:
    """Runner function is only executed under its run lock."""
    if not isinstance(lock, RunLock):
        raise TypeError("RunLock required: runner function — only under lock")
    if lock.run_id != run_id:
        raise ValueError(f"lock {lock.run_id!r} is not for run {run_id!r}")
```

- [ ] **Step 2: Token in runner** (signatures, passing, `require`, CLI)

```diff
diff --git a/governance/runner.py b/governance/runner.py
index ffec8a2..93e423c 100644
--- a/governance/runner.py
+++ b/governance/runner.py
@@ -47,6 +47,7 @@ from governance import (
 from governance import approval_ledger as al
 from governance import approve_node as an
 from governance import interview as iv
+from governance import run_lock as rl
 from governance.edge_check import coordinator as edge_coordinator
 from governance.edge_check import publish as edge_publish
 from governance.edge_check.rules import EdgeCheckError
@@ -338,9 +339,13 @@ def start(
     authoring: str = "waves",
     code: str | None = None,
     plan_item: str | None = None,
+    *,
+    lock: rl.RunLock,
 ) -> RunState:
     """S0: new run, then immediately `advance()` to stop/completion.
 
+    `lock` — lock for THIS `run_id`, acquired by the entry point (§11.4.5).
+
     `merge_authority`/`author_backend` are validated FIRST, BEFORE
     reserving `run_id` (B2 follow-up of B1 acceptance, minor from #88 —
     `author_backend` re-introduced by Task 2, final review I-3): clean
@@ -361,6 +366,7 @@ def start(
     WS-lock leaves no empty `run.json` stub for a failed
     `run_id`.
     """
+    rl.require(lock, run_id)
     validate_merge_authority(merge_authority)
     validate_author_backend(author_backend)
     validate_authoring(authoring)
@@ -427,10 +433,10 @@ def start(
         plan_item=plan_item,
     )
     save(state)
-    return advance(state, ops)
+    return advance(state, ops, lock=lock)
 
 
-def advance(state: RunState, ops: Ops) -> RunState:
+def advance(state: RunState, ops: Ops, *, lock: rl.RunLock) -> RunState:
     """Executes steps S1..S8 to stop (non-``running`` status) or end.
 
     Each step function decides itself whether to continue (``True``) or abort
@@ -452,6 +458,7 @@ def advance(state: RunState, ops: Ops) -> RunState:
     pre-merge ops (`review`, `author-*`) — the next resume would
     fall into the general step cycle and replay them uselessly on a merged PR.
     """
+    rl.require(lock, state.run_id)
     if state.status == "merged_unverified":
         raise ValueError(
             f"run {state.run_id!r} — merged_unverified is permanent; create "
@@ -836,7 +843,7 @@ def _refuse_legacy_resume(state: RunState) -> None:
     )
 
 
-def resume(run_id: str, ops: Ops) -> RunState:
+def resume(run_id: str, ops: Ops, *, lock: rl.RunLock) -> RunState:
     """Explicit resume of a saved run (spec §5).
 
     ``merged_unverified`` — refusal (permanent, see `advance`). From
@@ -882,6 +889,7 @@ def resume(run_id: str, ops: Ops) -> RunState:
     only status back to ``running``. Any other status — the usual
     `advance()`.
     """
+    rl.require(lock, run_id)
     state = load(run_id)
     if state.status == "merged_unverified":
         raise ValueError(
@@ -900,11 +908,11 @@ def resume(run_id: str, ops: Ops) -> RunState:
     else:
         _refuse_legacy_resume(state)
     if state.status != "completed":
-        resumed = _resume_wave(state, ops)
+        resumed = _resume_wave(state, ops, lock=lock)
         if resumed is not None:
             return resumed
     if state.status == "waiting_human_merge":
-        _reconcile_pr_merged_out_of_band(state, ops)
+        _reconcile_pr_merged_out_of_band(state, ops, lock=lock)
         return state
     if state.status in ("waiting_interview", "stopped_interview"):
         if state.interview and state.interview.get("session_id") is None:
@@ -918,7 +926,7 @@ def resume(run_id: str, ops: Ops) -> RunState:
             return state
         state.status = "running"
         save(state)
-        return advance(state, ops)
+        return advance(state, ops, lock=lock)
     if state.status == "stopped_author":
         # Review #253: `stopped_author` does NOT guarantee absence of PR — brief-
         # coverage inside `_step_authoring` (E1) runs on every
@@ -927,14 +935,14 @@ def resume(run_id: str, ops: Ops) -> RunState:
         # (resume from stopped_review/stopped_gate reaches here again).
         # `state.pr is None` inside reconciliation makes the call safe also
         # for a "genuine" stopped_author without a PR.
-        if _reconcile_pr_merged_out_of_band(state, ops):
+        if _reconcile_pr_merged_out_of_band(state, ops, lock=lock):
             return state
         _reset_stopped_author(state)
         state.status = "running"
         save(state)
-        return advance(state, ops)
+        return advance(state, ops, lock=lock)
     if state.status in _STOPPED_RESET_OPS:
-        if _reconcile_pr_merged_out_of_band(state, ops):
+        if _reconcile_pr_merged_out_of_band(state, ops, lock=lock):
             return state
         keys = reset_ops_for(state)
         _drop_findings_of(state, keys)
@@ -942,11 +950,11 @@ def resume(run_id: str, ops: Ops) -> RunState:
             state.ops.pop(key, None)
         state.status = "running"
         save(state)
-        return advance(state, ops)
-    return advance(state, ops)
+        return advance(state, ops, lock=lock)
+    return advance(state, ops, lock=lock)
 
 
-def _resume_wave(state: RunState, ops: Ops) -> RunState | None:
+def _resume_wave(state: RunState, ops: Ops, *, lock: rl.RunLock) -> RunState | None:
     """Resume of a wave run by the SAVED request key (review #343, R3).
 
     The wave request is read from `candidate-<w>` (`request`, write-ahead in
@@ -987,7 +995,7 @@ def _resume_wave(state: RunState, ops: Ops) -> RunState | None:
         return state
     status = op.get("status")
     if status == al.STATUS_COMPLETED:
-        return _next_wave(state, ops)
+        return _next_wave(state, ops, lock=lock)
     if status in al.TERMINAL_STATUSES:
         _stop_with_comment(
             state,
@@ -1004,7 +1012,7 @@ def _resume_wave(state: RunState, ops: Ops) -> RunState | None:
         # replays the same step — it is idempotent and knows its request.
         state.status = "running"
         save(state)
-        return advance(state, ops)
+        return advance(state, ops, lock=lock)
     if not op.get("merged_by"):
         facts = ops.pr_facts(state.repo_slug, pr)
         if facts.get("state") == "OPEN":
@@ -1016,10 +1024,12 @@ def _resume_wave(state: RunState, ops: Ops) -> RunState | None:
                 state.status = "waiting_human_merge"
                 save(state)
             return state
-    return _finalize_wave(state, ops, request)
+    return _finalize_wave(state, ops, request, lock=lock)
 
 
-def _finalize_wave(state: RunState, ops: Ops, request: str) -> RunState:
+def _finalize_wave(
+    state: RunState, ops: Ops, request: str, *, lock: rl.RunLock
+) -> RunState:
     """Finalize of a wave by the agent on resume (S8): phase 2 §I12 → scope attestation
     finalize-PR → repeated approve-node (agent merge) → next wave.
 
@@ -1062,7 +1072,7 @@ def _finalize_wave(state: RunState, ops: Ops, request: str) -> RunState:
         return state
     op = state.ops[request]
     if op["status"] == al.STATUS_COMPLETED:
-        return _next_wave(state, ops)
+        return _next_wave(state, ops, lock=lock)
     finalize_pr = op.get("finalize_pr")
     if finalize_pr is None:
         # No candidate merge act yet — waiting for a human.
@@ -1088,7 +1098,7 @@ def _finalize_wave(state: RunState, ops: Ops, request: str) -> RunState:
         return state
     op = state.ops[request]
     if op["status"] == al.STATUS_COMPLETED:
-        return _next_wave(state, ops)
+        return _next_wave(state, ops, lock=lock)
     _wave_pause(
         state,
         ops,
@@ -1099,7 +1109,9 @@ def _finalize_wave(state: RunState, ops: Ops, request: str) -> RunState:
     return state
 
 
-def reopen(run_id: str, node: str, ops: Ops, *, manual: bool = False) -> RunState:
+def reopen(
+    run_id: str, node: str, ops: Ops, *, manual: bool = False, lock: rl.RunLock
+) -> RunState:
     """`--reopen <node>` (S11, D2/D3): explicit reopening of an approved node.
 
     `state.wave` = node level + 1; wave branch — NEW name
@@ -1117,6 +1129,7 @@ def reopen(run_id: str, node: str, ops: Ops, *, manual: bool = False) -> RunStat
     closure), run after the last wave (op `merge` — reopening
     via a new run). Dirty tree — `stopped_dirty`.
     """
+    rl.require(lock, run_id)
     state = load(run_id)
     if _is_legacy_ledger(state):
         raise ValueError("--reopen — only for a run with authoring=waves")
@@ -1197,7 +1210,7 @@ def reopen(run_id: str, node: str, ops: Ops, *, manual: bool = False) -> RunStat
         return state
     state.status = "running"
     save(state)
-    return advance(state, ops)
+    return advance(state, ops, lock=lock)
 
 
 def _verified_result_sha(state: RunState) -> str | None:
@@ -1224,7 +1237,7 @@ def _verified_result_sha(state: RunState) -> str | None:
     return str(commit) if commit else None
 
 
-def _next_wave(state: RunState, ops: Ops) -> RunState:
+def _next_wave(state: RunState, ops: Ops, *, lock: rl.RunLock) -> RunState:
     """Exactly one transition: next wave or S8 after the last one.
 
     After the last wave, op `merge` is recorded — the same label "all
@@ -1239,14 +1252,16 @@ def _next_wave(state: RunState, ops: Ops) -> RunState:
             op_complete(state, "merge", merged=True, waves=state.wave)
         state.status = "running"
         save(state)
-        return advance(state, ops)
+        return advance(state, ops, lock=lock)
     state.wave += 1
     state.status = "running"
     save(state)
-    return advance(state, ops)
+    return advance(state, ops, lock=lock)
 
 
-def _reconcile_pr_merged_out_of_band(state: RunState, ops: Ops) -> bool:
+def _reconcile_pr_merged_out_of_band(
+    state: RunState, ops: Ops, *, lock: rl.RunLock
+) -> bool:
     """PR is already ``MERGED`` — a human merged directly, bypassing the runner.
 
     Common reconciliation for ``waiting_human_merge`` and any
@@ -1311,7 +1326,7 @@ def _reconcile_pr_merged_out_of_band(state: RunState, ops: Ops) -> bool:
         op_complete(state, "merge", merged=True)
     state.status = "running"
     save(state)
-    advance(state, ops)
+    advance(state, ops, lock=lock)
     return True
 
 
@@ -1354,7 +1369,9 @@ def _next_verify_run_id(parent_run_id: str) -> str:
     return f"{parent_run_id}-v{attempt}"
 
 
-def verify(parent_run_id: str, ops: Ops, run_id: str | None = None) -> RunState:
+def verify(
+    parent_run_id: str, ops: Ops, run_id: str | None = None, *, lock: rl.RunLock
+) -> RunState:
     """Child verification-run for the `merged_unverified` parent (spec §5).
 
     New ``RunState`` with the same coordinates (repo/ws_id/target_dir/
@@ -1387,6 +1404,7 @@ def verify(parent_run_id: str, ops: Ops, run_id: str | None = None) -> RunState:
     is validated as before (`_reserve_run_id` → `run_dir()` →
     `validate_id_component`).
     """
+    rl.require(lock, parent_run_id)
     parent = load(parent_run_id)
     if parent.status != "merged_unverified":
         raise ValueError(
@@ -1433,7 +1451,19 @@ def verify(parent_run_id: str, ops: Ops, run_id: str | None = None) -> RunState:
         )
     if run_id is None:
         run_id = _next_verify_run_id(parent_run_id)
+    # Child is a NEW run: `verify` itself acquires its lock, immediately after
+    # selecting the id and before publishing the ledger, and holds it until the end
+    # of S8 — otherwise `resume(<child>)` from another process would execute the
+    # same S8 in parallel (review part A, A2). The parent lock is held by the entry.
     _refuse_if_halted(parent.repo_slug)  # D2: last refusal before reservation
+    with rl.run_lock(run_id):
+        return _verify_child(parent, parent_run_id, run_id, ops)
+
+
+def _verify_child(
+    parent: RunState, parent_run_id: str, run_id: str, ops: Ops
+) -> RunState:
+    """Body of `verify` under child lock: reserve, ledger, merge transfer, S8."""
     _reserve_run_id(run_id)
     child = new_run(
         subject=parent.subject,
@@ -1816,7 +1846,9 @@ def _interview_reconcile_published(
     return True
 
 
-def attach_session(run_id: str, session_id: str, ops: Ops) -> RunState:
+def attach_session(
+    run_id: str, session_id: str, ops: Ops, *, lock: rl.RunLock
+) -> RunState:
     """§5.3: orphan attachment — session created without recording `session_id`.
 
     Allowed only when `interview-start` remained ``started`` and
@@ -1831,6 +1863,7 @@ def attach_session(run_id: str, session_id: str, ops: Ops) -> RunState:
     ``waiting_interview``, `interview-start` completes with
     ``attached=True``.
     """
+    rl.require(lock, run_id)
     state = load(run_id)
     if state.interview is None:
         raise ValueError("run has no Need stage")
@@ -3958,7 +3991,6 @@ def _main(argv: list[str] | None = None) -> int:
 
     ops = RealOps()
     if args.command == "start":
-        bundle_dir = args.bundle_dir or f"workstreams/{args.ws_id}/spec"
         # Default run_id is built from ws_id — validate ws_id BEFORE generation
         # (round 12): a corrupted ws_id would otherwise smuggle `../`/`/` into
         # the auto-generated run_id (it would also be caught by `run_dir()` there, but
@@ -3966,7 +3998,26 @@ def _main(argv: list[str] | None = None) -> int:
         if args.run_id is None:
             validate_id_component(args.ws_id, label="ws_id")
         run_id = args.run_id or f"{args.ws_id}-{os.urandom(3).hex()}"
-        state = start(
+        lock_id = run_id
+    elif args.command == "verify":
+        lock_id = args.parent
+    else:
+        lock_id = args.run_id
+    try:
+        with rl.run_lock(lock_id) as lock:
+            state = _run_command(args, ops, lock)
+    except rl.LockBusy as exc:
+        print(f"runner: {exc}", file=sys.stderr)
+        return 1
+    _print_status(state)
+    return 0
+
+
+def _run_command(args: argparse.Namespace, ops: Ops, lock: rl.RunLock) -> RunState:
+    """Mutating CLI subcommand under entry-point lock (§11.4.5)."""
+    if args.command == "start":
+        bundle_dir = args.bundle_dir or f"workstreams/{args.ws_id}/spec"
+        return start(
             subject=args.subject,
             repo=args.repo,
             repo_slug=args.repo_slug,
@@ -3974,22 +4025,19 @@ def _main(argv: list[str] | None = None) -> int:
             target_dir=args.target_dir,
             bundle_dir=bundle_dir,
             profile=args.profile,
-            run_id=run_id,
+            run_id=lock.run_id,
             ops=ops,
             merge_authority=args.merge_authority,
             author_backend=args.author_backend,
             allow_legacy_dt=args.allow_legacy_dt,
             authoring=args.authoring,
+            lock=lock,
         )
-    elif args.command == "resume":
-        state = resume(args.run_id, ops)
-    elif args.command == "reopen":
-        state = reopen(args.run_id, args.node, ops, manual=args.manual)
-    else:
-        state = verify(args.parent, ops, args.run_id)
-
-    _print_status(state)
-    return 0
+    if args.command == "resume":
+        return resume(args.run_id, ops, lock=lock)
+    if args.command == "reopen":
+        return reopen(args.run_id, args.node, ops, manual=args.manual, lock=lock)
+    return verify(args.parent, ops, args.run_id, lock=lock)
 
 
 if __name__ == "__main__":
```

- [ ] **Step 3: Lock at spec-loop entry**

```diff
diff --git a/governance/spec_loop.py b/governance/spec_loop.py
index 3740e1d..05ade23 100644
--- a/governance/spec_loop.py
+++ b/governance/spec_loop.py
@@ -52,12 +52,14 @@
 from __future__ import annotations
 
 import argparse
+import contextlib
 import os
 import re
 import shlex
 import subprocess
 import sys
 import tomllib
+from collections.abc import Callable
 from dataclasses import dataclass
 from datetime import date
 from pathlib import Path
@@ -67,6 +69,7 @@ from governance import (
     brief_input,
     bundle_dag,
     charter_guard,
+    run_lock,
     runner,
     task_bridge,
 )
@@ -366,9 +369,14 @@ def recover_wave_run_from_github(
     requested_ws_id: str | None,
     requested_bundle_dir: str | None,
     ops,
+    acquire: Callable[[str], None],
 ) -> rs.RunState | None:
     """Restore the WAVE run ledger from candidate-PR (S13).
 
+    `acquire(run_id)` — entry-point lock (§11.4.5): acquired immediately
+    once `run_id` is known, before reading the existing ledger and before
+    writing the restored one.
+
     Wave run has no bundle-PR; durable facts — PRs of request branches
     `(W, K, A)` and their finalization forms per `patterns.env` template.
     Last wave = maximum `(W, K, A)` among MERGED candidate;
@@ -477,6 +485,7 @@ def recover_wave_run_from_github(
             "restore the ledger manually"
         )
     run_id = run_ids.pop()
+    acquire(run_id)
     ws_id, _w, last_step, _a = max(merged)
     if run_id in rs.all_run_ids():
         raw = (rs.run_dir(run_id) / "run.json").read_text(encoding="utf-8")
@@ -800,10 +809,10 @@ def _report_state(state: rs.RunState) -> int:
     return 1
 
 
-def _dispatch(state: rs.RunState, ops) -> int:
+def _dispatch(state: rs.RunState, ops, lock: run_lock.RunLock) -> int:
     """Action based on the actual status of the found run."""
     if state.status == "waiting_human_merge":
-        after = runner.resume(state.run_id, ops)
+        after = runner.resume(state.run_id, ops, lock=lock)
         if after.status == "waiting_human_merge":
             print(_pause_message(after))
             return 0
@@ -818,7 +827,7 @@ def _dispatch(state: rs.RunState, ops) -> int:
             # orphan-state diagnostics must not depend on whether
             # the call reached the runner.
             return _report_interview_stop(state)
-        after = runner.resume(state.run_id, ops)
+        after = runner.resume(state.run_id, ops, lock=lock)
         if after.status == "waiting_interview":
             return 0
         if after.status == "stopped_interview":
@@ -910,6 +919,25 @@ def main(argv: list[str] | None = None) -> int:
         )
         return 2
 
+    locks = contextlib.ExitStack()
+    held: dict[str, run_lock.RunLock] = {}
+
+    def acquire(run_id: str) -> None:
+        """Run lock at entry (§11.4.5); repeated call — no-op."""
+        if run_id not in held:
+            held[run_id] = locks.enter_context(run_lock.run_lock(run_id))
+
+    def hold(run_id: str) -> rs.RunState:
+        """Lock and fresh state under it.
+
+        Candidate search (`find_runs`) reads ledgers without locking — otherwise
+        it cannot tell which ones to take; EVERY found run is then locked and
+        re-read, and all decisions on its status and coordinates come
+        only from this re-read `run.json`.
+        """
+        acquire(run_id)
+        return rs.load(run_id)
+
     try:
         # Intake must complete before run-id generation, GitHub calls and
         # any runner effects. The ledger will receive the descriptor, not this Path.
@@ -926,7 +954,7 @@ def main(argv: list[str] | None = None) -> int:
             brief_input.inspect_brief(Path(args.brief)) if args.brief else None
         )
         if args.run_id:
-            state = rs.load(args.run_id)
+            state = hold(args.run_id)
             if (state.repo, state.subject) != (args.repo, args.subject):
                 print(
                     f"spec-loop: run {args.run_id!r} carries "
@@ -937,7 +965,7 @@ def main(argv: list[str] | None = None) -> int:
                 return 1
             matches: list[rs.RunState] = [state]
         else:
-            matches = find_runs(args.repo, args.subject)
+            matches = [hold(st.run_id) for st in find_runs(args.repo, args.subject)]
 
         if args.new_run:
             # --new-run overrides the ambiguity guard for "--run-id" below:
@@ -1017,6 +1045,7 @@ def main(argv: list[str] | None = None) -> int:
                 requested_ws_id=args.ws_id,
                 requested_bundle_dir=args.bundle_dir,
                 ops=ops,
+                acquire=acquire,
             )
             if state is None:
                 # No wave candidate. If a bundle-PR of the old
@@ -1034,6 +1063,8 @@ def main(argv: list[str] | None = None) -> int:
                     ops=ops,
                 )
             recovered = state is not None
+            if state is not None:
+                state = hold(state.run_id)
         if recovered and supplied_brief is not None:
             raise SpecLoopError(
                 "run restored from GitHub does not accept --brief "
@@ -1074,7 +1105,9 @@ def main(argv: list[str] | None = None) -> int:
                     "for the run, and no run with these (repo, subject) was found"
                 )
             try:
-                state = runner.attach_session(state.run_id, args.session, ops)
+                state = runner.attach_session(
+                    state.run_id, args.session, ops, lock=held[state.run_id]
+                )
             except ValueError as exc:
                 raise SpecLoopError(str(exc)) from exc
 
@@ -1103,7 +1136,7 @@ def main(argv: list[str] | None = None) -> int:
                 "action": f"continuation ({state.status})",
             }
             _print_values(values)
-            return _dispatch(state, ops)
+            return _dispatch(state, ops, held[state.run_id])
         ws_id = args.ws_id or ws_id_for(args.subject, date.today())
         rs.validate_id_component(ws_id, label="ws_id")
         collisions = []
@@ -1146,6 +1179,7 @@ def main(argv: list[str] | None = None) -> int:
             "action": "start (new run)",
         }
         _print_values(values)
+        acquire(run_id)
         started = runner.start(
             subject=args.subject,
             repo=args.repo,
@@ -1163,6 +1197,7 @@ def main(argv: list[str] | None = None) -> int:
             authoring="legacy" if args.legacy else "waves",
             code=args.code,
             plan_item=args.plan_item,
+            lock=held[run_id],
         )
         print(f"run status: {started.status}")
         if started.status == "waiting_interview":
@@ -1185,6 +1220,11 @@ def main(argv: list[str] | None = None) -> int:
     except (SpecLoopError, brief_input.BriefInputError, FileNotFoundError) as exc:
         print(f"spec-loop: {exc}")
         return 1
+    except run_lock.LockBusy as exc:
+        print(f"spec-loop: {exc}")
+        return 1
+    finally:
+        locks.close()
 
 
 if __name__ == "__main__":
```

- [ ] **Step 4: Test helper and mechanical call rewriting**

```python
"""Runner calls under run lock — same as entry points (§11.4.5).

Runner functions require a `RunLock` token; tests that call them directly
acquire the lock here, just like spec-loop and the runner CLI.
"""

from __future__ import annotations

from typing import Any

from governance import run_lock as rl
from governance import runner


def start(**kwargs: Any) -> Any:
    with rl.run_lock(kwargs["run_id"]) as lock:
        return runner.start(**kwargs, lock=lock)


def resume(run_id: str, ops: Any) -> Any:
    with rl.run_lock(run_id) as lock:
        return runner.resume(run_id, ops, lock=lock)


def advance(state: Any, ops: Any) -> Any:
    with rl.run_lock(state.run_id) as lock:
        return runner.advance(state, ops, lock=lock)


def verify(parent_run_id: str, ops: Any, run_id: str | None = None) -> Any:
    with rl.run_lock(parent_run_id) as lock:
        return runner.verify(parent_run_id, ops, run_id, lock=lock)


def reopen(run_id: str, node: str, ops: Any, **kwargs: Any) -> Any:
    with rl.run_lock(run_id) as lock:
        return runner.reopen(run_id, node, ops, lock=lock, **kwargs)


def attach_session(run_id: str, session_id: str, ops: Any) -> Any:
    with rl.run_lock(run_id) as lock:
        return runner.attach_session(run_id, session_id, ops, lock=lock)
```

Runner calls `runner.{start,resume,advance,verify,reopen,attach_session}(` in test modules
are replaced with `locked_runner.<fn>(` (lines with backticks and comments are not
modified), the module gets `from tests import locked_runner` added:

```bash
python3 - <<'PY'
import re, pathlib
pat = re.compile(r"\brunner\.(start|resume|advance|verify|reopen|attach_session)\(")
for f in sorted(pathlib.Path("tests").glob("test_*.py")):
    lines = f.read_text(encoding="utf-8").split("\n")
    n = 0
    for i, line in enumerate(lines):
        if pat.search(line) and "`" not in line and not line.lstrip().startswith("#"):
            lines[i], k = pat.subn(lambda m: f"locked_runner.{m.group(1)}(", line)
            n += k
    if n:
        idx = max(i for i, l in enumerate(lines)
                  if l.startswith(("import ", "from ")) and "__future__" not in l
                  and i < next(j for j, l2 in enumerate(lines) if l2.startswith(("def ", "class ", "@"))))
        lines.insert(idx + 1, "from tests import locked_runner")
        f.write_text("\n".join(lines), encoding="utf-8")
        print(f, n)
PY
uv run --frozen --group selfcheck ruff check --fix tests && uv run --frozen --group selfcheck ruff format tests
```

Verified: 183 calls in five modules. Helpers live in a separate module — the modification does not
touch their bodies (no recursion). Fakes that replace runner functions in
`tests/test_governance_spec_loop.py` accept `*, lock` and check that it is a
`RunLock` for the correct run; the direct call to `runner._finalize_wave` in
`tests/test_governance_approve_node.py` is wrapped in `run_lock.run_lock(...)`:

In `tests/test_governance_runner.py` — `run_lock` added to the `from governance import (…)` block and
test for child lock retention in `verify` (competitor attempts to enter S8 of the child
EXACTLY once — otherwise recursion masks the missing lock; verified by mutation):

```python
def test_verify_holds_child_lock_through_s8(  # review part A, A2
    tmp_path: Path, runs_root, monkeypatch
) -> None:
    ops = FakeOps(
        review_exit=0, facts=GREEN_PR_FACTS, files=GREEN_BUNDLE_FILES, s8_exit=1
    )
    parent_id = "r-s8-lockp"
    parent = _wave_run_at_s8(tmp_path, parent_id, ops)
    runner._step_s8(parent, ops)
    assert parent.status == "merged_unverified"
    ops.s8_exit = 0
    seen: list[str] = []
    real_s8 = runner._step_s8

    def s8_with_competitor(state, ops_):
        # The competitor tries to enter EXACTLY once; if it entered (no child
        # lock), it will execute S8 itself — and this is visible in `seen`.
        if state.remediated_by and not seen:
            seen.append("tried")
            try:
                locked_runner.resume(state.run_id, ops_)
            except run_lock.LockBusy:
                seen.append("busy")
            else:
                seen.append("entered")
        return real_s8(state, ops_)

    monkeypatch.setattr(runner, "_step_s8", s8_with_competitor)
    child = locked_runner.verify(parent_id, ops, "r-s8-lockc")
    assert seen == ["tried", "busy"]  # competitor did not enter child S8
    assert child.status == "completed"
```

Tests for `spec_loop.main` paths (A1) and fakes:

```diff
diff --git a/tests/test_governance_spec_loop.py b/tests/test_governance_spec_loop.py
index df82b4c..3bac3cc 100644
--- a/tests/test_governance_spec_loop.py
+++ b/tests/test_governance_spec_loop.py
@@ -13,7 +13,7 @@ from pathlib import Path
 
 import pytest
 
-from governance import brief_input, spec_loop
+from governance import brief_input, run_lock, spec_loop
 from governance import interview as iv
 from governance import run_state as rs
 
@@ -478,6 +478,7 @@ class _LoopEnv:
         monkeypatch.setattr(spec_loop, "_real_ops", _NoRemoteRuns)
 
     def _start(self, **kwargs):
+        assert isinstance(kwargs.pop("lock"), run_lock.RunLock)
         self.calls.append(("start", kwargs))
         interview = (
             kwargs["interview_spec"].as_state()
@@ -511,7 +512,8 @@ class _LoopEnv:
                 state.interview["session_id"] = session_id
         return state
 
-    def _resume(self, run_id, ops):
+    def _resume(self, run_id, ops, *, lock):
+        assert isinstance(lock, run_lock.RunLock) and lock.run_id == run_id
         self.calls.append(("resume", run_id))
         return self.resume_result
 
@@ -1089,7 +1091,8 @@ def test_session_attach_calls_attach_then_resume(
     st = _make_need_run(env, status="stopped_interview", session=None)
     attached = []
 
-    def _attach(run_id, session_id, ops):
+    def _attach(run_id, session_id, ops, *, lock):
+        assert isinstance(lock, run_lock.RunLock) and lock.run_id == run_id
         attached.append((run_id, session_id))
         st.interview["session_id"] = session_id
         st.status = "waiting_interview"
@@ -1319,7 +1322,8 @@ def test_historical_bundle_pr_does_not_block_wave_recovery(
     _wave_recovery_env(tmp_path, monkeypatch, ops)
     seen: list[str] = []
 
-    def _resume(run_id, passed_ops):
+    def _resume(run_id, passed_ops, *, lock):
+        assert isinstance(lock, run_lock.RunLock) and lock.run_id == run_id
         state = rs.load(run_id)
         seen.append(run_id)
         assert state.authoring == "waves", "wave run was restored, not the old one"
@@ -1351,7 +1355,8 @@ def test_missing_ledger_recovers_wave_run_from_candidate_prs(
     _wave_recovery_env(tmp_path, monkeypatch, ops)
     seen: list[str] = []
 
-    def _resume(run_id, passed_ops):
+    def _resume(run_id, passed_ops, *, lock):
+        assert isinstance(lock, run_lock.RunLock) and lock.run_id == run_id
         state = rs.load(run_id)
         seen.append(run_id)
         assert state.authoring == "waves" and state.wave == 2
@@ -1560,3 +1565,67 @@ def test_bad_code_or_plan_item_refuses_before_runner(
     rc = spec_loop.main(["--subject", "Fleet Inbox", "--repo", "alpha", *extra])
     assert rc == 1
     assert env.calls == []
+
+
+# --- entry lock: real main paths (review part A, A1) ---
+
+
+def _spy_loads(monkeypatch) -> list[str]:
+    real = rs.load
+    seen: list[str] = []
+
+    def spy(run_id: str) -> rs.RunState:
+        seen.append(run_id)
+        return real(run_id)
+
+    monkeypatch.setattr(rs, "load", spy)
+    return seen
+
+
+def test_run_id_path_locks_before_first_load(
+    runs_root, tmp_path, monkeypatch, capsys
+) -> None:
+    env = _LoopEnv(monkeypatch, tmp_path)
+    _make_need_run(env)
+    loads = _spy_loads(monkeypatch)
+    with run_lock.run_lock("r-a"):
+        assert spec_loop.main(_need("--run-id", "r-a")) == 1
+    assert loads == [] and env.calls == []
+    assert "another process" in capsys.readouterr().out
+
+
+def test_search_path_decides_only_after_locking_every_match(
+    runs_root, tmp_path, monkeypatch, capsys
+) -> None:
+    env = _LoopEnv(monkeypatch, tmp_path)
+    _make_need_run(env, status="stopped_interview")
+    _make_need_run(env, run_id_suffix="2", status="waiting_interview")
+    with run_lock.run_lock("r-a2"):  # second match is busy with another process
+        assert spec_loop.main(_need("--new-run", "--ws-id", "ws-fresh")) == 1
+    assert env.calls == []  # "all before S1" decision not made without lock
+    assert "another process" in capsys.readouterr().out
+
+
+def test_new_run_check_uses_state_reread_under_lock(
+    runs_root, tmp_path, monkeypatch
+) -> None:
+    env = _LoopEnv(monkeypatch, tmp_path)
+    st = _make_need_run(env, status="stopped_interview")
+    stale = rs.load("r-a")
+    st.status = "waiting_human_merge"  # another process managed to reach S1
+    st.branch = "spec/ws-a-behaviour"
+    rs.save(st)
+    monkeypatch.setattr(spec_loop, "find_runs", lambda repo, subject: [stale])
+    assert spec_loop.main(_need("--new-run", "--ws-id", "ws-fresh")) == 1
+    assert env.calls == []
+
+
+def test_wave_recovery_locks_before_reading_or_writing_ledger(
+    runs_root, tmp_path, monkeypatch, capsys
+) -> None:
+    ops = _WaveRecoveryOps([_wave_pr(10, 1, 0, 1), _wave_pr(11, 1, 0, 1, final=True)])
+    _wave_recovery_env(tmp_path, monkeypatch, ops)
+    with run_lock.run_lock("fleet-inbox-20260901-a1b2c3"):
+        assert spec_loop.main(["--subject", "Fleet Inbox", "--repo", "alpha"]) == 1
+    assert rs.all_run_ids() == []  # ledger not written without lock
+    assert "another process" in capsys.readouterr().out
```

```diff
diff --git a/tests/test_governance_approve_node.py b/tests/test_governance_approve_node.py
index 956878e..5604a6e 100644
--- a/tests/test_governance_approve_node.py
+++ b/tests/test_governance_approve_node.py
@@ -26,13 +26,14 @@ import pytest
 from governance import approval_facts as af
 from governance import approval_ledger as al
 from governance import approve_node as an
-from governance import bundle_dag, bundle_inputs
+from governance import bundle_dag, bundle_inputs, run_lock
 from governance import merge_gate as mg
 from governance import node_approval as na
 from governance import run_state as rs
 from governance.facts import Fact, Outcome, unavailable
 from governance.frontmatter import join_frontmatter, split_frontmatter
 from governance.ops import RealOps
+from tests import locked_runner
 
 BUNDLE = "spec"
 WS_ID = "WS-T1"
@@ -3666,7 +3667,8 @@ def test_wave_finalize_resumes_from_await_finalize_merge(
     assert al.next_step(op) is al.Step.AWAIT_FINALIZE_MERGE
     finalize_pr = op["finalize_pr"]
     # wave resume: attestation publishes approval, repeat merges by agent.
-    resumed = runner._finalize_wave(w.state, w.ops, key)
+    with run_lock.run_lock(w.state.run_id) as lock:
+        resumed = runner._finalize_wave(w.state, w.ops, key, lock=lock)
     assert w.forge.review_calls == [finalize_pr]
     assert w.state.ops[key]["status"] == al.STATUS_COMPLETED
     assert resumed.wave == 2, "transition to next wave — exactly one"
@@ -3681,14 +3683,13 @@ def test_reopen_makes_a_new_branch_name_and_stale_is_reapproved_by_levels(
     `reopen` creates `…-w2-r1` from base without node file and its push does not
     give non-fast-forward; candidate over new text sets `stale`
     behaviour-spec; `stale_below_top_level` drives re-approval."""
-    from governance import runner
 
     w = waves_world
     for wave, files in enumerate(_WAVE_FILES[:3], 1):
         drive_wave(w, wave, files)
     assert w.forge.head_of("spec/WS-T1-behaviour-w2") is not None
 
-    stopped = runner.reopen(w.state.run_id, "requirements", w.ops, manual=True)
+    stopped = locked_runner.reopen(w.state.run_id, "requirements", w.ops, manual=True)
     assert stopped.status == "stopped_author" and stopped.wave == 2
     assert stopped.branch == "spec/WS-T1-behaviour-w2-r1"
     assert _git(w.target, "rev-parse", "--abbrev-ref", "HEAD") == stopped.branch
```

- [ ] **Step 5: Lock tests** (T37 — second spec-loop entry and CLI `runner resume` with
locked run: code 1, `run.json` not read; T37a, T37b, inheritance via `pass_fds`)

```python
"""Run locking (§11.4.5): one per entry, token required, inherited by neighbor."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from governance import run_lock, runner, spec_loop
from governance import run_state as rs
from tests import locked_runner


@pytest.fixture()
def runs_root(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "runs"
    monkeypatch.setattr(rs, "RUNS_ROOT", root)
    return root


def test_second_lock_on_same_run_is_busy(runs_root) -> None:
    with run_lock.run_lock("r-1"):
        with pytest.raises(run_lock.LockBusy):
            with run_lock.run_lock("r-1"):
                pass
    with run_lock.run_lock("r-1"):  # released — free again
        pass


def test_other_run_is_independent(runs_root) -> None:
    with run_lock.run_lock("r-1"), run_lock.run_lock("r-2"):
        pass


def test_lock_file_lives_outside_runs_root(runs_root) -> None:
    with run_lock.run_lock("r-1") as lock:
        assert not (runs_root / "r-1").exists()
        assert run_lock.lock_path("r-1").parent.name == "runs-locks"
        assert lock.run_id == "r-1"


def test_require_checks_token_and_run(runs_root) -> None:
    with run_lock.run_lock("r-1") as lock:
        run_lock.require(lock, "r-1")
        with pytest.raises(ValueError):
            run_lock.require(lock, "r-2")
    with pytest.raises(TypeError):
        run_lock.require(None, "r-1")  # type: ignore[arg-type]


def test_runner_functions_refuse_without_token(runs_root) -> None:  # T37a
    with pytest.raises(TypeError):
        runner.resume("r-1", object())  # type: ignore[call-arg]
    with run_lock.run_lock("r-2") as other:
        with pytest.raises(ValueError):
            runner.resume("r-1", object(), lock=other)  # type: ignore[arg-type]


_HOLDER = """
import sys, time, subprocess
from pathlib import Path
from governance import run_lock, run_state as rs
rs.RUNS_ROOT = Path(sys.argv[1])
with run_lock.run_lock("r-1") as lock:
    child = subprocess.Popen(
        [sys.executable, "-c", "import sys,time; print('ready', flush=True); time.sleep(30)"],
        pass_fds=(lock.fd,), stdout=subprocess.PIPE, text=True,
    )
    assert child.stdout.readline().strip() == "ready"
    print(child.pid, flush=True)
    time.sleep(30)
"""


def test_lock_survives_parent_death_via_pass_fds(runs_root, tmp_path) -> None:
    holder = subprocess.Popen(
        [sys.executable, "-c", _HOLDER, str(runs_root)],
        stdout=subprocess.PIPE,
        text=True,
        cwd=Path(__file__).resolve().parents[1],
    )
    assert holder.stdout is not None
    child_pid = int(holder.stdout.readline().strip())
    holder.kill()
    holder.wait()
    try:
        with pytest.raises(run_lock.LockBusy):  # child inherited the descriptor
            with run_lock.run_lock("r-1"):
                pass
    finally:
        os.kill(child_pid, signal.SIGKILL)
    deadline = time.monotonic() + 5
    while True:
        try:
            with run_lock.run_lock("r-1"):
                break
        except run_lock.LockBusy:
            assert time.monotonic() < deadline, "lock not released"
            time.sleep(0.05)


def test_other_children_do_not_inherit(runs_root) -> None:
    with run_lock.run_lock("r-1") as lock:
        done = subprocess.run(
            [sys.executable, "-c", f"import os; os.fstat({lock.fd})"],
            capture_output=True,
            check=False,
        )
    assert done.returncode != 0  # without pass_fds, descriptor is closed in child


def _waiting_run(tmp_path: Path) -> str:
    from tests.test_governance_runner import FakeOps, _need_spec, _reply, _start_kwargs

    ops = FakeOps(discovery=[("start", _reply(20))])
    locked_runner.start(
        **_start_kwargs(tmp_path, "r-busy", ops), interview_spec=_need_spec()
    )
    return "r-busy"


def test_second_entry_exits_before_reading_state(  # T37, Review Focus
    tmp_path, runs_root, monkeypatch, capsys
) -> None:
    run_id = _waiting_run(tmp_path)
    state = rs.load(run_id)
    real_load = rs.load
    loads: list[str] = []

    def spy(rid: str) -> rs.RunState:
        loads.append(rid)
        return real_load(rid)

    monkeypatch.setattr(spec_loop, "find_runs", lambda repo, subject: [state])
    monkeypatch.setattr(rs, "load", spy)
    monkeypatch.setattr(spec_loop, "build_interview_spec", lambda a, s: None)
    monkeypatch.setattr(
        spec_loop,
        "manifest_repo_entry",
        lambda text, repo: type(
            "E", (), {"repo_slug": "owner/alpha", "repo": "alpha"}
        )(),
    )
    monkeypatch.setattr(spec_loop, "MANIFEST_PATH", tmp_path / "m.toml")
    (tmp_path / "m.toml").write_text("", encoding="utf-8")
    with run_lock.run_lock(run_id):
        code = spec_loop.main(["--subject", state.subject, "--repo", "alpha"])
    assert code == 1
    assert "another process" in capsys.readouterr().out
    assert loads == []  # under someone else's lock, run.json was not read


def test_runner_cli_resume_exits_before_reading_state(  # T37 (CLI runner resume)
    tmp_path, runs_root, monkeypatch, capsys
) -> None:
    run_id = _waiting_run(tmp_path)
    before = (rs.run_dir(run_id) / "run.json").read_bytes()

    def no_load(rid: str) -> rs.RunState:
        raise AssertionError("run.json was read while lock was held")

    monkeypatch.setattr(rs, "load", no_load)
    monkeypatch.setattr(runner, "load", no_load)
    with run_lock.run_lock(run_id):
        assert runner.main(["resume", "--run-id", run_id]) == 1
    assert "another process" in capsys.readouterr().err
    assert (rs.run_dir(run_id) / "run.json").read_bytes() == before


def test_state_is_reread_under_lock(tmp_path, runs_root, monkeypatch) -> None:  # T37b
    run_id = _waiting_run(tmp_path)
    stale = rs.load(run_id)
    fresh = rs.load(run_id)
    fresh.status = "stopped_interview"
    rs.save(fresh)
    seen: list[str] = []
    monkeypatch.setattr(spec_loop, "find_runs", lambda repo, subject: [stale])
    monkeypatch.setattr(spec_loop, "build_interview_spec", lambda a, s: None)
    monkeypatch.setattr(
        spec_loop,
        "manifest_repo_entry",
        lambda text, repo: type(
            "E", (), {"repo_slug": "owner/alpha", "repo": "alpha"}
        )(),
    )
    monkeypatch.setattr(spec_loop, "MANIFEST_PATH", tmp_path / "m.toml")
    (tmp_path / "m.toml").write_text("", encoding="utf-8")
    monkeypatch.setattr(
        spec_loop, "_origin_url", lambda d: "git@github.com:owner/alpha.git"
    )
    monkeypatch.setattr(spec_loop, "_real_ops", lambda: object())
    monkeypatch.setattr(
        spec_loop, "_dispatch", lambda st, ops, lock: seen.append(st.status) or 0
    )
    assert spec_loop.main(["--subject", stale.subject, "--repo", "alpha"]) == 0
    assert seen == ["stopped_interview"]


# --- lock file guarantees (§11.4.5, revision 7 clarification) ---


def test_lock_file_is_not_removed_and_keeps_its_inode(runs_root) -> None:
    with run_lock.run_lock("r-1"):
        inode = run_lock.lock_path("r-1").stat().st_ino
    assert run_lock.lock_path("r-1").exists()  # release does not delete the file
    with run_lock.run_lock("r-1"):
        assert run_lock.lock_path("r-1").stat().st_ino == inode


def test_crash_between_lock_and_reservation_leaves_no_ledger(runs_root) -> None:
    with pytest.raises(RuntimeError):
        with run_lock.run_lock("r-crash"):
            raise RuntimeError("crash before _reserve_run_id")
    assert rs.all_run_ids() == []  # no run directory — no corrupted ledger
    assert spec_loop.find_runs("alpha", "s") == []
    with run_lock.run_lock("r-crash") as lock:  # re-launch succeeds
        assert lock.run_id == "r-crash"


def test_every_entry_uses_the_one_lock_path(runs_root, monkeypatch, tmp_path) -> None:
    opened: list[str] = []
    real_open = os.open

    def spy(path, *args, **kwargs):
        opened.append(str(path))
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(run_lock.os, "open", spy)
    with run_lock.run_lock("r-path"):
        pass
    assert opened == [str(run_lock.lock_path("r-path"))]
    for module in (spec_loop, runner):
        assert "lock_path" not in vars(module)  # entry points have no own paths
```

- [ ] **Step 6: Run — PASS** — `uv run --frozen --group governance pytest tests/test_run_lock.py -q` → 13 passed (mutation "CLI runner reads `run.json` before lock" caught); tests for `main` and `verify` paths — in
`tests/test_governance_spec_loop.py` and `tests/test_governance_runner.py` (diffs above);
mutation-verified: removing lock on `--run-id` path, on search, on
recovery, and in `verify` — each time a test fails; full set — log.

- [ ] **Step 7: Commit** — `feat(need): run lock at entry, RunLock token in runner (§11.4.5)`.

---

### Task 6: Discovery port — `session_id`, `lock_fd`, `approve`

**Files:**
- Modify: `governance/ops.py` — Protocol and `RealOps`: `_discovery` (`pass_fds`),
  `discovery_start`, `discovery_status`, `discovery_brief`, new `discovery_approve`
- Modify: `tests/test_governance_runner.py` — `FakeOps.discovery_*` signatures
- Test: `tests/test_governance_ops.py` (test of previous port refusal on `upstream_path`
  is replaced)

**Interfaces:**
- Produces:

```python
def discovery_start(self, frame: str, target: str, traces_to: str | None,
                    upstream_path: str | None, cwd: str, *,
                    session_id: str | None = None, lock_fd: int | None = None) -> DiscoveryReply
def discovery_status(self, session_id: str, cwd: str, *, lock_fd: int | None = None) -> DiscoveryReply
def discovery_brief(self, session_id: str, out_path: str, cwd: str, *, lock_fd: int | None = None) -> DiscoveryReply
def discovery_approve(self, brief_path: str, repo: str, pr: int, path: str, cwd: str, *,
                      lock_fd: int | None = None) -> DiscoveryReply
```

Parameter set — spec §11.4.6; `session_id` and `lock_fd` — keyword-only with
default `None`: existing calls (customer-path runner, smoke, tests) remain
valid, no intermediate task leaves the set red. Constant
`ENGINEER_BLOCKED` remains until Part B (it is still read by `spec_loop` and `runner`): this
task only removes the PORT refusal on non-empty `upstream_path` — the engineer route itself
still refuses in spec-loop preflight until Part B, Task 8.

- [ ] **Step 1: Tests** (T1–T3, argv `approve`, `pass_fds`) — replace
`test_discovery_start_refuses_upstream_until_inbox`:

```diff
diff --git a/tests/test_governance_ops.py b/tests/test_governance_ops.py
index 05b91eb..10a024d 100644
--- a/tests/test_governance_ops.py
+++ b/tests/test_governance_ops.py
@@ -2289,17 +2289,97 @@ def test_discovery_start_engineer_traces_to_argv(monkeypatch, tmp_path):
     assert seen[0]["argv"][-2:] == ["--traces-to", "customer.md"]
 
 
-def test_discovery_start_refuses_upstream_until_inbox(monkeypatch, tmp_path):
+def test_discovery_start_engineer_upstream_and_session_id(monkeypatch, tmp_path):
+    """T1 (§11.4.6): upstream goes via `--upstream`, without `--traces-to`; id — write-ahead."""
+    seen = _capture(monkeypatch)
+    RealOps().discovery_start(
+        "engineer",
+        "o/alpha",
+        None,
+        str(tmp_path / "upstream.md"),
+        str(tmp_path),
+        session_id="s-r-e",
+        lock_fd=7,
+    )
+    argv = seen[0]["argv"]
+    assert argv[argv.index("start") :] == [
+        "start",
+        "--frame",
+        "engineer",
+        "--target",
+        "o/alpha",
+        "--upstream",
+        str(tmp_path / "upstream.md"),
+        "--session-id",
+        "s-r-e",
+    ]
+    assert "--traces-to" not in argv
+    assert seen[0]["pass_fds"] == (7,)
+
+
+def test_discovery_without_lock_fd_passes_no_fds(monkeypatch, tmp_path):
+    seen = _capture(monkeypatch)
+    RealOps().discovery_start("customer", "o/alpha", None, None, str(tmp_path))
+    assert seen[0]["pass_fds"] == ()
+
+
+def test_discovery_start_upstream_with_traces_to_is_synthetic_1(monkeypatch, tmp_path):
+    """T2: both set — synthetic 1 BEFORE subprocess (port invariant)."""
     seen = _capture(monkeypatch)
     reply = RealOps().discovery_start(
         "engineer",
         "o/alpha",
         "customer.md",
-        str(tmp_path / "customer.md"),
+        str(tmp_path / "upstream.md"),
         str(tmp_path),
     )
-    assert seen == []  # neighbor not called
-    assert reply.code == 1 and "discovery#49" in reply.envelope["operation"]["reason"]
+    assert seen == []
+    assert reply.code == 1 and "--upstream" in reply.envelope["operation"]["reason"]
+
+
+@pytest.mark.parametrize(
+    ("code", "stdout"),
+    [(20, None), (0, "not json"), (2, "")],
+    ids=["approve-20", "not-json", "no-envelope"],
+)
+def test_discovery_approve_impossible_forms_are_synthetic_1(
+    monkeypatch, tmp_path, code, stdout
+):
+    """T3: 20 from approve — impossible form; without envelope — boundary."""
+    _capture(monkeypatch, returncode=code, stdout=stdout)
+    reply = RealOps().discovery_approve(
+        str(tmp_path / "b.md"), "o/alpha", 7, "d/brief.md", str(tmp_path)
+    )
+    assert reply.code == 1
+
+
+def test_discovery_approve_argv_and_refusal_code(monkeypatch, tmp_path):
+    envelope = {
+        "lifecycle": "complete",
+        "gate": "pass",
+        "readiness": "ready",
+        "next_action": {},
+        "findings": [],
+        "readiness_findings": [],
+        "operation": {"status": "refused", "reason": "brief_bytes_diverged"},
+    }
+    seen = _capture(monkeypatch, returncode=2, stdout=json.dumps(envelope))
+    reply = RealOps().discovery_approve(
+        str(tmp_path / "b.md"), "o/alpha", 7, "d/brief.md", str(tmp_path), lock_fd=5
+    )
+    argv = seen[0]["argv"]
+    assert argv[argv.index("approve") :] == [
+        "approve",
+        str(tmp_path / "b.md"),
+        "--repo",
+        "o/alpha",
+        "--pr",
+        "7",
+        "--path",
+        "d/brief.md",
+    ]
+    assert seen[0]["pass_fds"] == (5,)
+    assert reply.code == 2
 
 
 def test_discovery_status_and_brief_argv(monkeypatch, tmp_path):
```

- [ ] **Step 2: Run — FAIL** (`TypeError: discovery_start() got an unexpected keyword argument 'session_id'`).

- [ ] **Step 3: Implementation**

```diff
diff --git a/governance/ops.py b/governance/ops.py
index e6738fc..5a4a69e 100644
--- a/governance/ops.py
+++ b/governance/ops.py
@@ -278,14 +278,28 @@ class Ops(Protocol):
         traces_to: str | None,
         upstream_path: str | None,
         cwd: str,
+        *,
+        session_id: str | None = None,
+        lock_fd: int | None = None,
     ) -> _interview.DiscoveryReply: ...
 
     def discovery_status(
-        self, session_id: str, cwd: str
+        self, session_id: str, cwd: str, *, lock_fd: int | None = None
     ) -> _interview.DiscoveryReply: ...
 
     def discovery_brief(
-        self, session_id: str, out_path: str, cwd: str
+        self, session_id: str, out_path: str, cwd: str, *, lock_fd: int | None = None
+    ) -> _interview.DiscoveryReply: ...
+
+    def discovery_approve(
+        self,
+        brief_path: str,
+        repo: str,
+        pr: int,
+        path: str,
+        cwd: str,
+        *,
+        lock_fd: int | None = None,
     ) -> _interview.DiscoveryReply: ...
 
     def commit_paths(
@@ -2244,12 +2258,16 @@ class RealOps(BriefFactsMixin):
         claude = any(_harness_for(p)[0] == "claude" for p in ("AUTHOR", "REVIEW"))
         return _run_agent(argv, target_dir, claude=claude)
 
-    def _discovery(self, args: list[str], cwd: str) -> _interview.DiscoveryReply:
+    def _discovery(
+        self, args: list[str], cwd: str, lock_fd: int | None = None
+    ) -> _interview.DiscoveryReply:
         """One discovery CLI call to the neighbor + boundary check (spec §6).
 
         `--frozen --project`: same approach as disputatio (`author_disp`).
         stdout is captured in full — one envelope per call; stderr
-        is saved for diagnostics but is not part of the contract.
+        is saved for diagnostics but is not part of the contract. `lock_fd` —
+        run lock descriptor (§11.4.5): passed to the neighbor
+        (`pass_fds`), and the lock is held as long as its process is alive.
         """
         argv = [
             "uv",
@@ -2261,7 +2279,12 @@ class RealOps(BriefFactsMixin):
             *args,
         ]
         done = subprocess.run(
-            argv, cwd=cwd, capture_output=True, text=True, check=False
+            argv,
+            cwd=cwd,
+            capture_output=True,
+            text=True,
+            check=False,
+            pass_fds=(lock_fd,) if lock_fd is not None else (),
         )
         return _interview.parse_reply(done.returncode, done.stdout, done.stderr)
 
@@ -2272,28 +2295,70 @@ class RealOps(BriefFactsMixin):
         traces_to: str | None,
         upstream_path: str | None,
         cwd: str,
+        *,
+        session_id: str | None = None,
+        lock_fd: int | None = None,
     ) -> _interview.DiscoveryReply:
-        """`discovery start`. `upstream_path` — durable copy from run_dir; until
-        discovery#49 the neighbor does not accept upstream — refusal BEFORE call, same
-        text as spec-loop preflight (port after unlock does not change)."""
-        if upstream_path is not None:
+        """`discovery start` (§11.4.6). With `upstream_path` (durable copy from
+        run_dir) — `--upstream` and NO `--traces-to`: the neighbor itself puts
+        `upstream.md` first in `traces_to` and refuses on duplicates. Both set —
+        synthetic 1 before subprocess (port invariant)."""
+        if upstream_path is not None and traces_to is not None:
             return _interview.DiscoveryReply(
-                1, _interview.synthetic_envelope(ENGINEER_BLOCKED), ""
+                1,
+                _interview.synthetic_envelope(
+                    "upstream_path and traces_to together — upstream only goes "
+                    "via --upstream"
+                ),
+                "",
             )
         args = ["start", "--frame", frame, "--target", target]
-        if traces_to:
+        if upstream_path is not None:
+            args += ["--upstream", upstream_path]
+        elif traces_to:
             args += ["--traces-to", traces_to]
-        return self._discovery(args, cwd)
+        if session_id is not None:
+            args += ["--session-id", session_id]
+        return self._discovery(args, cwd, lock_fd)
 
-    def discovery_status(self, session_id: str, cwd: str) -> _interview.DiscoveryReply:
-        return self._discovery(["status", "--session", session_id], cwd)
+    def discovery_status(
+        self, session_id: str, cwd: str, *, lock_fd: int | None = None
+    ) -> _interview.DiscoveryReply:
+        return self._discovery(["status", "--session", session_id], cwd, lock_fd)
 
     def discovery_brief(
-        self, session_id: str, out_path: str, cwd: str
+        self, session_id: str, out_path: str, cwd: str, *, lock_fd: int | None = None
     ) -> _interview.DiscoveryReply:
         return self._discovery(
-            ["brief", "--session", session_id, "--out", out_path], cwd
+            ["brief", "--session", session_id, "--out", out_path], cwd, lock_fd
+        )
+
+    def discovery_approve(
+        self,
+        brief_path: str,
+        repo: str,
+        pr: int,
+        path: str,
+        cwd: str,
+        *,
+        lock_fd: int | None = None,
+    ) -> _interview.DiscoveryReply:
+        """`discovery approve` (§11.5): mirror of human merge into envelope.
+
+        Code 20 from `approve` — impossible form (interview does not run) =>
+        synthetic 1; code without envelope is caught by `parse_reply`."""
+        reply = self._discovery(
+            ["approve", brief_path, "--repo", repo, "--pr", str(pr), "--path", path],
+            cwd,
+            lock_fd,
         )
+        if reply.code == 20:
+            return _interview.DiscoveryReply(
+                1,
+                _interview.synthetic_envelope("approve returned 20 — impossible form"),
+                reply.stderr,
+            )
+        return reply
 
     @staticmethod
     def _ignored_files(target_dir: str, paths: list[str]) -> list[str]:
```

`FakeOps` of the runner accepts new keyword arguments (call log does not change):

```diff
diff --git a/tests/test_governance_runner.py b/tests/test_governance_runner.py
index c2153e5..12a8caa 100644
--- a/tests/test_governance_runner.py
+++ b/tests/test_governance_runner.py
@@ -564,15 +564,25 @@ class FakeOps:
         )
         return self.discovery.pop(0)[1]
 
-    def discovery_start(self, frame, target, traces_to, upstream_path, cwd):
+    def discovery_start(
+        self,
+        frame,
+        target,
+        traces_to,
+        upstream_path,
+        cwd,
+        *,
+        session_id=None,
+        lock_fd=None,
+    ):
         self.discovery_calls.append(("start", frame, target, traces_to, upstream_path))
         return self._discovery_reply("start")
 
-    def discovery_status(self, session_id, cwd):
+    def discovery_status(self, session_id, cwd, *, lock_fd=None):
         self.discovery_calls.append(("status", session_id))
         return self._discovery_reply("status")
 
-    def discovery_brief(self, session_id, out_path, cwd):
+    def discovery_brief(self, session_id, out_path, cwd, *, lock_fd=None):
         self.discovery_calls.append(("brief", session_id, out_path))
         reply = self._discovery_reply("brief")
         # Stand writes artifact on codes 0/10/11/20, like the neighbor.
```

- [ ] **Step 4: Run — PASS** — `uv run --frozen --group governance pytest tests/test_governance_ops.py -q -k discovery` → 11 passed; full set — log (verified).

- [ ] **Step 5: Commit** — `feat(need): discovery port — session_id, lock_fd, approve (§11.4.6)`.

---

## Self-Review of Part A

- **Spec coverage:** §11.4.2 → Task 1, 2, 4; §11.4.3 → Task 4; §11.4.5 (locking) →
  Task 5; §11.4.6 → Task 3, 6; §11.3 item 3a (strict request) → Task 2. Remaining §11 —
  Part B.
- **Tests §11.7 in Part A:** T1–T4 (Task 3, 6), T14–T27 and T31 at predicate level
  (Task 4; spec-loop level — Part B, Task 8), T21a/T21b (Task 2 + Task 4 on shared
  `DEFECTS` set), T21c (Task 3 adapter + Task 4), T37/T37a/T37b (Task 5), T40 (Task 1),
  T48a (Task 3). T38 via real discovery — Part B (smoke, opt-in).
- **Not executed in Part A:** live `gh`/GitHub call not performed — adapter verified
  on recorded responses; T38 via real `uv → discovery` chain — in Part B.
