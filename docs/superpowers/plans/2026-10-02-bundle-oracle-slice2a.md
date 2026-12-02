# Bundle oracle, slice 2a — signature and stamp — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Closing `traced` is no longer acceptance in itself: a proposal with a policy snapshot, merging the proposal PR (by a human from the snapshot if there are human criteria), predicate §3.5 from forge facts, an agent stamp-PR `status: accepted`; the `[x]` gate requires a stamp.

**Architecture:** The `[x]` gate verifies stamp provenance via the `governance/acceptance_provenance.py` module (forge and git history facts, policy from a trusted source by pin, graph by pin). Pure decisions — new module `governance/criteria_accept.py` (proposal and stamp texts, predicate from collected facts, stamp verification) and `criteria_graph.human_criteria`. Acceptance is driven by **a single `_advance` function from forge facts** in `governance/criteria_close.py`: each call reads the PR state and performs the next step; local state — only write-ahead of intentions (own commit head, PR number, attestation fact) and recorded outcomes. Gate — `governance/closure_gate.py`. Ops receives one field (`state`) in `prs_by_head_prefix`.

**Tech Stack:** Python 3.12+, pytest, real git in temporary directories (test "forge"), uv.

**Spec:** `docs/superpowers/specs/2026-09-28-bundle-criteria-oracle-design.md` — §7.2a (scope of this plan, authority), §3.2 (stamp verification, `FORBIDDEN env/source` in any phase), §3.4–3.5 (proposal, predicate, snapshot), §7.1 (gate).

**Review pair, round 1** (`scratchpad/s2a-review-r1.md`, fresh Claude reviewer: Codex blocked by permissions classifier, owner decision 2026-10-02): B1 (resume by local `merged` flag, three forms) → mechanism replaced — `_advance` from forge facts; B2/M2 (head from `ls-remote`, not own) → head is own commit, written before PR creation, adoption only for same form; M1 (flag from `human_pending`) → `human_criteria` by graph; M3 (existing tests break) → Task 3 fixture-only and explicit list of adaptations before product code; M4 (gate trusts text) → named boundary in spec + stamp field verification, provenance in CI — 2b; m1–m5 — handled in place.

**Owner review 2026-10-02** (#544): provenance check — in 2a (Task 7 rewritten: gate checks act linked to closure; Task 9 — CI wiring via `.github/`, human merge); bypass by old format removed (slice 1 file without `status` is green only with graph at pin without human criteria; unread graph — red); migration of unfinished slice 1 closure — separate proposal branch, handling of old PR, end-to-end test without re-measurement (Tasks 4–6).

**Rounds 4–5 and authority-root decision** (`s2a-review-r4.md`, `r5.md`): R4-B1 (pin from agent file hid manual criteria) → rule "pin is current bundle" in both `traced` branches; R5-M1 (inverted compare semantics) → `ahead`/`identical` = in ref history + unit test; owner 2026-10-02 — gate and its rule modules in authority-root (Task 7b), gate decoupled from `ops.py`, **code PR merged by human**.

**Threat model 2a — owner decision 2026-10-02 (after round 8):** the gate protects against agent errors and violations of the standard process. It is not a security boundary against an agent deliberately modifying the CI execution environment. Authority-root and launch isolation are additional protective measures. Closing individual methods of deliberate environment substitution has stopped: in 2a — M8-1 (module name, `__pycache__`, `pycache_prefix`), M8-2 (`--no-config`), M8-4 (`charter_guard` same form), M8-5 (`[x]` canonical parsing); M8-3 and subsequent substitution methods — input to structural task `bundle-oracle-trusted-gate` (TODO, §7.2b), do not block 2a. Forge protection against a malicious agent as of 2026-10-02 is not provided (verified: approval is closed by `ai-prosto`, bypass `always` for admin role and three apps, agent environment has access to owner profile; owner act 2026-10-02 made `oracle-gates` a mandatory ruleset check alongside `test` — this does not close the listed paths) — spec §7.2a p.6.

**Round 7 — enumeration of forms** (`s2a-review-r7.md`; second finding of class "unprotected code in gate process" → stop, mechanism instead of instance). Class A (code in gate process): A1 `governance.*` — invariant; A2 module at repo root shadows stdlib/`yaml` via `sys.path[0]` (M7-1) — launch `python -I` with repo root **at the end** of `sys.path`; A3 repo dependencies (`pyproject.toml`/`uv.lock`, their `.pth`) — gate in isolated environment: stdlib + `pyyaml==6.0.3`, versions in protected workflow; A4 env/`sitecustomize` — `-I` + protected workflow; A5 lazy import (m7-4) — AST scan. Invariant 7b — same launch form: repo modules in gate process ⊆ authority-root, third-party ⊆ {`yaml`}. Class B (path to `[x]` without signature): n/a, `status`, stale pin, downgrade/deletion/rename of charter (`deletion_findings`), two charters, `@id` rename, broken frontmatter — closed; `plan_item` rebinding (M7-2) — `plan_item` is immutable for schema 2 charter against base, like `code` (Task 7, `charter_guard`).

**Round 6** (`s2a-review-r6.md`, 0/2 major): M6-1 (gate pulled `ops`/`facts` via `approval_facts` — unprotected code in gate process) → `policy_rule.py`, `governance/__init__.py` in list, invariant "import closure ⊆ authority-root"; M6-2 (n/a — path to `[x]` without signature, outcome decided by unprotected `criteria_contract`) → reason dictionary closed, `spec-runner-version`/`schema-1` always red, `language` — graph check by pin, `oracle_released` removed from gate; m6-2 CRLF, m6-1/m6-5 — handled in place.

**Round 3** (`scratchpad/s2a-review-r3.md`): `VERDICT: converged`; minor R3-m1 (inherited slice 1 `pr`) fixed without a new round — `_propose` resets `pr`/`attested`/`closed`; the boundary of the path to the stamp for a red slice 1 file is named in §7.2a p.6.

**Round 2** (`scratchpad/s2a-review-r2.md`, 0 blocker / 3 major): B-M1 (human flag from text, fail-open without field) → flag passed to `_propose` from graph of nodes at pin; B-M2 (after Task 6 `test_new_measurement_closes_stale_pr` fails) → adaptation named in Task 6; B-M3 (file/node absence collapsed to "not established", run locks) → `_path_fact` distinguishes "absent" from "not read", head checked first; minor: live acceptance Step 3 (exit 2, not 4, on polygon; now Task 10), `_close_stale` skips keys with outcome, `find_pr`/`candidate_template` exceptions → step refusal, "Update branch" named as boundary and warning in PR, gate boundary for slice 1 files and "no executor" in 2a — in spec.

## Global Constraints

- There is no stop/acceptance bypass flag and none should be added (`--skip-criteria` and equivalents are forbidden by spec §3.3).
- The signing act is human; the agent processes the signature and issues the stamp. A PR with human criteria is created with labels `criteria-close,human-merge-required` **in the same** `create_pr` call (no window without the label).
- Agent merge — only `Ops.merge` (→ `merge-pr.sh`) and only against the **recorded own head**; no direct `gh pr merge`/merge-API in code.
- Predicate — one function `criteria_accept.predicate`; acceptance — one function `_advance` on all paths (first pass, resume, PR merged by anyone).
- Unestablished fact (`UNAVAILABLE`, `None`, rc ≠ 0, unrecorded head) — step refusal without transition, **never** `rejected`/`superseded`.
- A key with a proposal is never re-published via slice 1 (`_publish`).
- Exit codes for `criteria-close`: 0 — accepted / published (`blocked`, `not-applicable`); 2 — step or command refusal; 4 — waiting for human merge; 5 — acceptance terminally rejected/stale for this key; 6 — key measured (including already accepted).
- Stamp = proposal text where `status: proposed → accepted` and `accepted_merge`, `accepted_pr` are added; nothing else.
- Neighboring repos read-only; do not read `_cowork_output` from code; uv, not pip; do not call real `gh`/`claude`/`codex` in tests.
- Line length 88, ruff + pyrefly clean; full set: `GOVERNANCE_REQUIRED=1 uv run --frozen --group governance pytest -q -p no:cacheprovider`.

## Review Focus

1. Human merged the proposal PR, default tip moved forward by merge commit, operator checkout at old `product_sha` → acceptance resume requires no checkout and does not re-measure → `test_resume_after_human_merge_needs_no_checkout` (Task 5).
2. Proposal PR closed without merge — on **any** path — → `rejected (closed)`, retry of the same key — exit 5, no new PR → `test_closed_proposal_is_rejected_on_both_paths` (Task 5).
3. Transient failure (review, `gh pr view`, fetch) at any step → step refusal 2, no outcome, retry recovers; human signature is not buried → `test_review_failure_on_human_path_is_retried_not_buried`, `test_unreadable_pr_facts_is_step_refusal_then_resume` (Task 5).
4. Stamp-PR merged but file in default is not equal to stamp or deleted → new stamp-PR, not `accepted` → `test_tampered_stamp_reissues_stamp_pr`, `test_deleted_closure_reissues_stamp_pr` (Task 6).
5. Retry after `accepted` on human path → exit 6, no publication (not rollback `accepted → proposed`) → `test_rerun_after_human_acceptance_publishes_nothing` (Task 6).

## Execution

- Separate worktree from `origin/master`, branch `feat/bundle-oracle-slice2a` (not the main `devtools/` checkout — parallel sessions).
- Execution (owner decision): **via subagents** — fresh executor and reviewer per task; Tasks 4–6 strictly sequential; after Task 8 — full integration review of the whole branch (strongest model).
- Dependencies: 2 after 1; 3 is independent (tests only); 4 after 1 and 3; 5 after 2 and 4; 6 after 5; 7 after 1; 7b after 7; 8 after 6 and 7b; 9 after merging code PR; 10 — after merging Task 9 (live acceptance, owner acts).
- **Two PRs, both merged by human.** Code (Tasks 1–8, 7b) modifies authority-root (`contracts/authority-root/`, `governance/` gate rule modules — Task 7b) — `merge-pr.sh` refuses categorically, **human merge** (devtools CI green and without token: devtools has no schema 2 charters with `[x]`, provenance check does not trigger there). Task 9 modifies `.github/workflows/ci.yml` — separate PR with label `human-merge-required`, **human merge**.

---

### Task 1: `criteria_accept` (texts, predicate, stamp verification) and `human_criteria` by graph

**Files:**
- Create: `governance/criteria_accept.py`
- Modify: `governance/criteria_graph.py` (function `human_criteria`)
- Test: `tests/test_governance_criteria_accept.py`, `tests/test_governance_criteria_graph.py`

**Interfaces:**
- Consumes: `governance.frontmatter.split_frontmatter`, `join_frontmatter` (round-trip is exact, key order preserved — verified on polygon `oracle-positive`).
- Produces:
  - constants `STATUS_PROPOSED = "proposed"`, `STATUS_ACCEPTED = "accepted"`, `TERMINAL = ("rejected", "superseded")`, `EXIT_WAITING_HUMAN = 4`, `EXIT_TERMINAL = 5`, `LABEL = "criteria-close"`, `HUMAN_LABELS = "criteria-close,human-merge-required"`;
  - `text_sha256(text: str) -> str`;
  - `proposal_text(closure_text: str, policy_source: str) -> str`;
  - `stamp_text(proposal: str, *, merge_oid: str, pr: int) -> str` (ValueError if `status` ≠ `proposed`);
  - `@dataclass(frozen=True) class Proposal: head: str | None; base: str; text_sha256: str; human: bool; accounts: frozenset[str]` (`head is None` — head not recorded → `unavailable`, never compared to empty string);
  - `@dataclass(frozen=True) class AcceptFacts: state: str | None; head: str | None; base: str | None; merged_by: str | None; merge_oid: str | None; merged_blob_sha256: str | None; nodes_fresh: bool | None; approval_pr_open: bool | None; product_on_tip: bool | None; agent_login: str | None`;
  - `@dataclass(frozen=True) class Verdict: kind: str; reason: str` — `kind` ∈ `waiting | stamping | rejected | superseded | unavailable`;
  - `predicate(p: Proposal, f: AcceptFacts) -> Verdict`;
  - `check_stamp(expected: str, actual: str | None) -> str` — `valid | invalid | unavailable` (`""` — file absent, established → `invalid`; `None` — not read → `unavailable`);
  - `criteria_graph.human_criteria(graph: Graph) -> int` — non-Won't BEH with `waived` or non-executable `kind` plus non-Won't AC with `verification ≠ test` (spec §7.2a p.1: by graph, not by derived AC status).

- [ ] **Step 1: Write the failing tests**

```python
"""criteria_accept — pure decisions for slice 2a (spec §7.2a, §3.2, §3.5)."""

from dataclasses import replace

import pytest

from governance import criteria_accept as ca
from governance.frontmatter import split_frontmatter

CLOSURE = (
    "---\nworkstream: ws\ncode: ENC\nproduct_sha: abc\nclosure: traced\n"
    "human_pending: 0\n---\n# Workstream Closure\n\nbody\n"
)
SOURCE = "github:o/approval-policy@" + "a" * 40 + ":policy/approvers.env"


def _p(human=False, accounts=("owner",)):
    return ca.Proposal(
        head="h1",
        base="master",
        text_sha256="s1",
        human=human,
        accounts=frozenset(accounts),
    )


def _f(**over):
    base = ca.AcceptFacts(
        state="MERGED",
        head="h1",
        base="master",
        merged_by="ai-prosto",
        merge_oid="m1",
        merged_blob_sha256="s1",
        nodes_fresh=True,
        approval_pr_open=False,
        product_on_tip=True,
        agent_login="ai-prosto",
    )
    return replace(base, **over)


def test_proposal_text_adds_status_and_source_keeps_body():
    text = ca.proposal_text(CLOSURE, SOURCE)
    meta, body = split_frontmatter(text)
    assert meta["status"] == "proposed" and meta["policy_source"] == SOURCE
    assert body == split_frontmatter(CLOSURE)[1]
    assert list(meta)[:2] == ["workstream", "code"]


def test_stamp_differs_from_proposal_only_by_three_fields():
    prop = ca.proposal_text(CLOSURE, SOURCE)
    stamp = ca.stamp_text(prop, merge_oid="m1", pr=7)
    pm, pb = split_frontmatter(prop)
    sm, sb = split_frontmatter(stamp)
    assert pb == sb
    assert sm["status"] == "accepted"
    assert (sm["accepted_merge"], sm["accepted_pr"]) == ("m1", 7)
    assert {k: v for k, v in sm.items() if k not in ("status", "accepted_merge", "accepted_pr")} == {
        k: v for k, v in pm.items() if k != "status"
    }


def test_stamp_refuses_non_proposal():
    with pytest.raises(ValueError):
        ca.stamp_text(CLOSURE, merge_oid="m1", pr=7)


def test_test_only_merged_by_agent_is_stamping():
    assert ca.predicate(_p(), _f()).kind == "stamping"


def test_test_only_merged_by_snapshot_account_is_stamping():
    assert ca.predicate(_p(), _f(merged_by="owner")).kind == "stamping"


def test_human_merged_by_snapshot_account_is_stamping():
    assert ca.predicate(_p(human=True), _f(merged_by="owner")).kind == "stamping"


@pytest.mark.parametrize("login", ["ai-prosto", "stranger"])
def test_human_merged_by_agent_or_outsider_is_rejected(login):
    """§8.4 p.5: human criterion, merge not by a human from the snapshot."""
    v = ca.predicate(_p(human=True), _f(merged_by=login))
    assert v.kind == "rejected" and "act" in v.reason


def test_human_with_agent_listed_in_policy_still_rejected():
    v = ca.predicate(_p(human=True, accounts=("owner", "ai-prosto")), _f())
    assert v.kind == "rejected"


def test_test_only_outsider_rejected():
    assert ca.predicate(_p(), _f(merged_by="stranger")).kind == "rejected"


@pytest.mark.parametrize(
    ("over", "kind", "word"),
    [
        ({"state": "OPEN"}, "waiting", "open"),
        ({"state": "CLOSED"}, "rejected", "closed"),
        ({"head": "h2"}, "rejected", "head-moved"),
        ({"base": "main"}, "rejected", "base"),
        ({"merged_blob_sha256": "s2"}, "rejected", "blob"),
        ({"nodes_fresh": False}, "superseded", "bundle"),
        ({"approval_pr_open": True}, "superseded", "approval"),
        ({"product_on_tip": False}, "superseded", "product"),
    ],
)
def test_predicate_table(over, kind, word):
    v = ca.predicate(_p(), _f(**over))
    assert v.kind == kind and word in v.reason


@pytest.mark.parametrize(
    "over",
    [
        {"state": None},
        {"state": "WEIRD"},
        {"head": None},
        {"merged_blob_sha256": None},
        {"nodes_fresh": None},
        {"approval_pr_open": None},
        {"product_on_tip": None},
        {"merged_by": None},
        {"merge_oid": None},
    ],
)
def test_unestablished_fact_is_unavailable_never_terminal(over):
    assert ca.predicate(_p(), _f(**over)).kind == "unavailable"


def test_human_needs_agent_login_to_exclude_it():
    v = ca.predicate(_p(human=True), _f(merged_by="owner", agent_login=None))
    assert v.kind == "unavailable"


def test_test_only_outsider_with_unknown_agent_is_unavailable():
    """Agent account not recognized — 'outsider' not positively established."""
    v = ca.predicate(_p(), _f(merged_by="stranger", agent_login=None))
    assert v.kind == "unavailable"


def test_check_stamp():
    assert ca.check_stamp("x", "x") == "valid"
    assert ca.check_stamp("x", "y") == "invalid"
    assert ca.check_stamp("x", "") == "invalid"  # file absent in default
    assert ca.check_stamp("x", None) == "unavailable"


def test_foreign_head_wins_over_unread_blob():
    """Review round 2 B-M3: head is positively foreign — rejected, not unavailable."""
    v = ca.predicate(_p(), _f(head="h2", merged_blob_sha256=None))
    assert v.kind == "rejected" and "head-moved" in v.reason


def test_absent_closure_in_merge_commit_is_rejected():
    v = ca.predicate(_p(), _f(merged_blob_sha256=""))
    assert v.kind == "rejected" and "blob" in v.reason


def test_unrecorded_head_is_unavailable_not_head_moved():
    """Review pair B2: unrecorded head — not 'head-moved'."""
    p = replace(_p(), head=None)
    assert ca.predicate(p, _f()).kind == "unavailable"
```

In `tests/test_governance_criteria_graph.py`:

```python
REQ_H = "#### FR-01: A\n**Priority**: Should\n#### FR-02: B\n**Priority**: Won't\n"
BEH_H = (
    "#### BEH-01: a\n`traces: [FR-01]`\n"
    "- **checked_by**: `status: planned` `kind: unit` `owner: qa`\n"
    "#### BEH-02: b\n`traces: [FR-01]`\n"
    "- **checked_by**: `status: planned` `kind: manual` `owner: qa`\n"
    "#### BEH-03: c\n`traces: [FR-01]`\n"
    "- **checked_by**: `status: waived` `kind: unit` `owner: qa`\n"
    "#### BEH-04: d\n`traces: [FR-02]`\n"
    "- **checked_by**: `status: planned` `kind: manual` `owner: qa`\n"
)
ACC_H = (
    "#### AC-01: a · verification: test\ntraces: [FR-01]\n"
    "scenarios: [BEH-01, BEH-02, BEH-03]\n"
    "#### AC-02: b · verification: manual\ntraces: [FR-02]\nscenarios: [BEH-04]\n"
)


def test_human_criteria_counts_graph_not_ac_status():
    """Review pair M1: AC-01 with status unconfirmed does not hide manual BEH-02 and
    waived BEH-03; Won't (BEH-04, AC-02) is not counted."""
    g = cgr.build_graph(REQ_H, BEH_H, ACC_H)
    assert cgr.derive_ac(g.acs["AC-01"], g, {"BEH-01": "unconfirmed"}) == "unconfirmed"
    assert cgr.human_criteria(g) == 2
```

(In this file the graph module is imported as `cgr`.)

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run -q --frozen --group governance pytest tests/test_governance_criteria_accept.py tests/test_governance_criteria_graph.py -q -p no:cacheprovider`
Expected: FAIL — `ImportError: cannot import name 'criteria_accept'` and `AttributeError: … 'human_criteria'`.

- [ ] **Step 3: Write the implementation**

```python
"""criteria_accept — acceptance of `traced` closure, slice 2a (spec §7.2a).

Pure decisions without side effects: proposal and stamp text (§3.4),
predicate for transition to `stamping` from collected forge facts (§3.5), and stamp
check (§3.2). Facts are collected and actions performed by `criteria_close`.

Facts rule (as in `approval_facts`): only a positively established fact triggers
`rejected`/`superseded`; `None` — 'not established' and gives
`unavailable` (step refusal without transition), not terminal.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from governance.frontmatter import join_frontmatter, split_frontmatter

STATUS_PROPOSED = "proposed"
STATUS_ACCEPTED = "accepted"
TERMINAL = ("rejected", "superseded")
EXIT_WAITING_HUMAN = 4
EXIT_TERMINAL = 5
LABEL = "criteria-close"
HUMAN_LABELS = "criteria-close,human-merge-required"


def text_sha256(text: str) -> str:
    """sha256 of file text (UTF-8) — identity of proposal and stamp."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def proposal_text(closure_text: str, policy_source: str) -> str:
    """Closure file + `status: proposed` and policy snapshot source (§7.2a p.1)."""
    meta, body = split_frontmatter(closure_text)
    return join_frontmatter(
        {**meta, "status": STATUS_PROPOSED, "policy_source": policy_source}, body
    )


def stamp_text(proposal: str, *, merge_oid: str, pr: int) -> str:
    """Stamp: exactly the proposal with `status: accepted` and merge reference (§3.2)."""
    meta, body = split_frontmatter(proposal)
    if meta.get("status") != STATUS_PROPOSED:
        raise ValueError(f"stamp is issued from a proposal, not from {meta.get('status')!r}")
    return join_frontmatter(
        {
            **meta,
            "status": STATUS_ACCEPTED,
            "accepted_merge": merge_oid,
            "accepted_pr": pr,
        },
        body,
    )


@dataclass(frozen=True)
class Proposal:
    """Recorded proposal: what exactly and against which snapshot is signed."""

    head: str | None
    base: str
    text_sha256: str
    human: bool
    accounts: frozenset[str]


@dataclass(frozen=True)
class AcceptFacts:
    """Forge and git facts for predicate; `None` — fact not established."""

    state: str | None
    head: str | None
    base: str | None
    merged_by: str | None
    merge_oid: str | None
    merged_blob_sha256: str | None
    nodes_fresh: bool | None
    approval_pr_open: bool | None
    product_on_tip: bool | None
    agent_login: str | None


@dataclass(frozen=True)
class Verdict:
    """`waiting | stamping | rejected | superseded | unavailable` + reason."""

    kind: str
    reason: str = ""


def _unavailable(what: str) -> Verdict:
    return Verdict("unavailable", f"not established: {what}")


def predicate(p: Proposal, f: AcceptFacts) -> Verdict:
    """Predicate §3.5: identity (1), oracle freshness (2), act (3)."""
    if f.state == "OPEN":
        return Verdict("waiting", "proposal PR is open — merge has not happened yet")
    if f.state == "CLOSED":
        return Verdict("rejected", "closed — proposal PR closed without merge")
    if f.state != "MERGED":
        return _unavailable(f"PR state ({f.state!r})")
    identity = _identity(p, f)
    if identity is not None:
        return identity
    fresh = _freshness(f)
    if fresh is not None:
        return fresh
    return _act(p, f)


def _identity(p: Proposal, f: AcceptFacts) -> Verdict | None:
    """`merged_blob_sha256 == ""` — file absent in merge commit (established)."""
    if p.head is None:
        return _unavailable("proposal head not recorded")
    if f.head is not None and f.head != p.head:  # head-first check (review round 2)
        return Verdict("rejected", f"head-moved: merged {f.head}, proposed {p.head}")
    if f.head is None or f.base is None or f.merged_blob_sha256 is None:
        return _unavailable("PR head/base or file in merge-commit")
    if f.base != p.base:
        return Verdict("rejected", f"base: PR in {f.base}, proposal in {p.base}")
    if f.merged_blob_sha256 != p.text_sha256:
        return Verdict("rejected", "blob: file in merge-commit ≠ proposed")
    return None


def _freshness(f: AcceptFacts) -> Verdict | None:
    if f.nodes_fresh is None or f.approval_pr_open is None or f.product_on_tip is None:
        return _unavailable("oracle freshness (nodes, approval PR, product_sha)")
    if not f.nodes_fresh:
        return Verdict("superseded", "bundle: nodes on tip ≠ bundle_pin bytes")
    if f.approval_pr_open:
        return Verdict("superseded", "approval: workstream approval branch PR is open")
    if not f.product_on_tip:
        return Verdict("superseded", "product: product_sha is not an ancestor of tip")
    return None


def _act(p: Proposal, f: AcceptFacts) -> Verdict:
    if f.merged_by is None or f.merge_oid is None:
        return _unavailable("merge act (mergedBy/mergeCommit)")
    if p.human:
        if f.agent_login is None:
            return _unavailable("agent account (to exclude from signatories)")
        if f.merged_by == f.agent_login or f.merged_by not in p.accounts:
            return Verdict(
                "rejected", f"act: {f.merged_by} — not a human from policy snapshot"
            )
        return Verdict("stamping")
    if f.merged_by in p.accounts or f.merged_by == f.agent_login:
        return Verdict("stamping")
    if f.agent_login is None:
        return _unavailable("agent account (merger outside snapshot)")
    return Verdict("rejected", f"act: {f.merged_by} — neither agent nor snapshot account")


def check_stamp(expected: str, actual: str | None) -> str:
    """Stamp check §3.2: file in default is exactly the expected stamp."""
    if actual is None:
        return "unavailable"
    return "valid" if actual == expected else "invalid"
```

In `governance/criteria_graph.py` after `test_behs`:

```python
def human_criteria(graph: Graph) -> int:
    """Criteria signed by a human (spec §7.2a p.1): non-Won't BEH with
    `waived` or non-executable `kind` and non-Won't AC with `verification ≠ test`.
    Counted by graph, not by derived AC status: `unconfirmed` in AC
    precedes `human` (`derive_ac`) and would hide a manual criterion."""
    behs = sum(
        1
        for b in graph.behs.values()
        if b.priority != "Won't" and (b.waived or b.kind not in EXEC_KINDS)
    )
    acs = sum(
        1
        for a in graph.acs.values()
        if a.priority != "Won't" and a.verification != "test"
    )
    return behs + acs
```

- [ ] **Step 4: Run tests to verify they pass**

Run: command from Step 2.
Expected: PASS (all). Then `uv run -q --frozen --group=selfcheck ruff format governance/criteria_accept.py tests/test_governance_criteria_accept.py && uv run -q --frozen --group=selfcheck ruff check governance tests && uv run -q --frozen --group selfcheck pyrefly check governance/criteria_accept.py` — clean.

- [ ] **Step 5: Commit**

```bash
git add governance/criteria_accept.py governance/criteria_graph.py tests/test_governance_criteria_accept.py tests/test_governance_criteria_graph.py
git commit -m "criteria_accept: proposal, predicate §3.5, stamp check; human_criteria by graph"
```

---

### Task 2: `prs_by_head_prefix` carries `state`; fact "approval branch PR is open"

**Files:**
- Modify: `governance/ops.py` (`RealOps.prs_by_head_prefix`: GraphQL query and returned dict)
- Modify: `governance/criteria_close.py` (new function `_approval_pr_open`)
- Test: `tests/test_governance_ops.py`, `tests/test_governance_criteria_close.py`

**Interfaces:**
- Consumes: `approval_branches.candidate_template()` → `"spec/{ws_id}-approve-{wave}-{step}-{attempt}"` (finalize = same prefix + `-final`).
- Produces: elements of `prs_by_head_prefix` receive key `"state"` (`OPEN|CLOSED|MERGED` as from GitHub); `criteria_close._approval_pr_open(ops, state) -> bool | None` (None — fact not established).

- [ ] **Step 1: Write the failing tests**

In `tests/test_governance_ops.py`, in `test_prs_by_head_prefix_paginates_all_states_and_filters`: add `"state": "OPEN"` to node #41 and `"state": "MERGED"` to node #12, and at the end of the test:

```python
    assert [item["state"] for item in result] == ["OPEN", "MERGED"]
    query = next(a for a in argv if a.startswith("query="))
    assert "headRefName state" in query
```

In `tests/test_governance_criteria_close.py`:

```python
@pytest.mark.parametrize(
    ("prs", "expected"),
    [
        ([], False),
        ([{"state": "MERGED"}, {"state": "CLOSED"}], False),
        ([{"state": "MERGED"}, {"state": "OPEN"}], True),
        ([{"state": None}], None),
    ],
)
def test_approval_pr_open(prs, expected):
    class O:
        def prs_by_head_prefix(self, slug, prefix):
            assert prefix == "spec/ws-approve-"
            return prs

    class S:
        ws_id = "ws"
        repo_slug = "o/r"

    assert cc._approval_pr_open(O(), S()) is expected


def test_approval_pr_open_unavailable_on_error():
    class O:
        def prs_by_head_prefix(self, slug, prefix):
            raise RuntimeError("gh api rc=1")

    class S:
        ws_id = "ws"
        repo_slug = "o/r"

    assert cc._approval_pr_open(O(), S()) is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run -q --frozen --group governance pytest tests/test_governance_ops.py tests/test_governance_criteria_close.py -q -p no:cacheprovider -k "prs_by_head_prefix or approval_pr_open"`
Expected: FAIL — `KeyError: 'state'` and `AttributeError: ... '_approval_pr_open'`.

- [ ] **Step 3: Implement**

In `governance/ops.py`, `RealOps.prs_by_head_prefix`: in the query `"nodes{number title body headRefName}"` → `"nodes{number title body headRefName state}"`; in `found.append({...})` add `"state": item.get("state"),`. In the docstring add a line: `state` — as returned by GitHub (`OPEN|CLOSED|MERGED`); interpreted by the caller.

In `governance/criteria_close.py` — import `approval_branches` in the shared `from governance import (...)` and function in the publish section:

```python
def _approval_pr_open(ops: Ops, state) -> bool | None:
    """Whether an approval branch PR for the workstream is open (§3.5 p.2); None — not established.

    Prefix — from SSOT approval branch template (`approval_branches`), shared by
    candidate and finalize; unknown PR state — not 'closed' but None."""
    try:
        template = approval_branches.candidate_template()
        prefix = template[: template.index("{wave}")].replace("{ws_id}", state.ws_id)
        prs = ops.prs_by_head_prefix(state.repo_slug, prefix)
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError):
        return None
    states = [pr.get("state") for pr in prs]
    if any(s not in ("OPEN", "CLOSED", "MERGED") for s in states):
        return None
    return "OPEN" in states
```

- [ ] **Step 4: Run tests to verify they pass**

Run: same command as in Step 2, then `uv run -q --frozen --group governance pytest tests/test_governance_spec_loop.py -q -p no:cacheprovider` (the only other consumer of `prs_by_head_prefix`; it does not read the new field).
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add governance/ops.py governance/criteria_close.py tests/test_governance_ops.py tests/test_governance_criteria_close.py
git commit -m "ops: prs_by_head_prefix carries state; criteria_close: approval PR open fact"
```

---

### Task 3: test forge on real git — fixture only, product unchanged

Goal: before any product changes, migrate `criteria_close` tests to a forge
that actually merges PRs into `origin/master`, and prove that the slice 1 set
is green on it. Otherwise Tasks 4–6 cannot distinguish their breakage from
fixture breakage (review pair M3).

**Files:**
- Modify: `tests/test_governance_criteria_close.py` (`_ops`, `_oracle_on`, `_commit`, new `SNAP`, `_forge_merge`, `_land`; adaptations listed below)

**Interfaces:**
- Produces (for Tasks 4–6): `_ops(verify)` — FakeOps with fields `forge_prs: dict[int, dict]`, `approval_prs: list[dict]`, `pr_facts_error: str | None`; `merge` merges the PR into `origin/master` as `ai-prosto`; `pr_facts` returns PR facts; `agent_login() == "ai-prosto"`; `is_ancestor` — real git. `_forge_merge(ops, pr, login)` — "UI" merge by any account. `_land(target) -> str` — checkout catches up to `origin/master`, returns HEAD. `SNAP` — policy snapshot `{"owner-human"}`; `_oracle_on(monkeypatch, snapshot=None)` also patches `approval_facts.policy_snapshot`.

- [ ] **Step 1: Fixture**

Imports at the top of the file: `from governance import approval_facts as af`, `from governance.facts import Fact, Outcome`. Replace `_ops`, `_oracle_on`, `_commit` and add:

```python
SNAP = af.PolicySnapshot(
    "owner/approval-policy",
    "main",
    "policy/approvers.env",
    "a" * 40,
    frozenset({"owner-human"}),
    af.policy_fingerprint({"owner-human"}),
)


def _forge_merge(ops, pr, login):
    """Forge PR merge: --no-ff of PR branch into origin master from a separate clone."""
    rec = ops.forge_prs[pr]
    target = Path(rec["dir"])
    clone = target.parent / "forge"
    if not clone.exists():
        origin = _git(target, "remote", "get-url", "origin")
        subprocess.run(
            ["git", "clone", "-q", origin, str(clone)], check=True, capture_output=True
        )
    _git(clone, "fetch", "-q", "origin")
    _git(clone, "checkout", "-q", "-B", "master", "origin/master")
    head = _git(clone, "rev-parse", f"origin/{rec['branch']}")
    _git(clone, "merge", "-q", "--no-ff", "-m", f"Merge PR #{pr}", head)
    _git(clone, "push", "-q", "origin", "master")
    rec["facts"] = {
        "state": "MERGED",
        "headRefOid": head,
        "baseRefName": "master",
        "mergedBy": {"login": login},
        "mergedAt": "2026-10-02T00:00:00Z",
        "mergeCommit": {"oid": _git(clone, "rev-parse", "HEAD")},
    }


def _ops(verify=(0, "")):
    from tests.test_governance_runner import FakeOps

    class _Ops(FakeOps):
        def create_pr(
            self, target_dir, repo_slug, branch, title, body, label, *, draft=False
        ):
            self.calls.append(("create_pr", branch, label))
            number = 100 + len(self.existing_prs)
            self.existing_prs[branch] = number
            head = _git(target_dir, "ls-remote", "origin", f"refs/heads/{branch}")
            self.forge_prs[number] = {
                "dir": target_dir,
                "branch": branch,
                "facts": {
                    "state": "OPEN",
                    "headRefOid": head.split()[0],
                    "baseRefName": "master",
                },
            }
            return number

        def find_pr(self, repo_slug, branch):
            """Like `gh pr list --state open`: closed/merged PR is not found."""
            self.calls.append(("find_pr", branch))
            pr = self.existing_prs.get(branch)
            if pr is None or pr not in self.forge_prs:
                return pr
            return pr if self.forge_prs[pr]["facts"]["state"] == "OPEN" else None

        def close_pr(self, repo_slug, pr, comment):
            self.calls.append(("close_pr", pr))
            if pr in self.forge_prs:
                self.forge_prs[pr]["facts"]["state"] = "CLOSED"
            return True

        def criteria_verify(self, target_dir, request_path):
            self.calls.append(("criteria_verify", request_path))
            return self.verify

        def merge(self, repo_name, pr, sha, base=None):
            self.calls.append(("merge", pr, sha))
            if not self.merge_ok:
                return self.merge_code
            self.merged.append((pr, sha))
            _forge_merge(self, pr, "ai-prosto")
            return 0

        def pr_facts(self, repo_slug, pr):
            self.calls.append(("pr_facts", pr))
            if self.pr_facts_error:
                raise RuntimeError(self.pr_facts_error)
            return dict(self.forge_prs[pr]["facts"])

        def agent_login(self):
            return "ai-prosto"

        def prs_by_head_prefix(self, repo_slug, branch_prefix):
            return list(self.approval_prs)

        def is_ancestor(self, target_dir, sha, ref):
            rc = subprocess.run(
                ["git", "-C", target_dir, "merge-base", "--is-ancestor", sha, ref],
                capture_output=True,
            ).returncode
            return {0: True, 1: False}.get(rc)

    ops = _Ops()
    ops.verify = verify
    ops.forge_prs = {}
    ops.approval_prs = []
    ops.pr_facts_error = None
    return ops


def _oracle_on(monkeypatch, snapshot=None):
    monkeypatch.setattr(cc.task_bridge, "spec_runner_version", lambda: "4.5.0")
    monkeypatch.setattr(cc.criteria_contract, "vendored", lambda *a: True)
    monkeypatch.setattr(
        cc.criteria_contract, "read_min_version", lambda *a: ctr.MinVersion("4.5.0")
    )
    fact = snapshot or Fact(Outcome.FOUND, SNAP, "stub")
    monkeypatch.setattr(
        cc.approval_facts, "policy_snapshot", lambda ops, *, pinned_sha: fact
    )


def _land(target):
    """Operator checkout catches up to origin/master (forge merged closure/stamp)."""
    _git(target, "pull", "-q", "--ff-only", "origin", "master")
    return _git(target, "rev-parse", "HEAD")


def _commit(target, path, text):
    _land(target)  # forge may have merged a PR: commit on top of live tip
    (Path(target) / path).parent.mkdir(parents=True, exist_ok=True)
    (Path(target) / path).write_text(text)
    _git(target, "add", path)
    _git(target, "commit", "-qm", f"edit {path}")
    return _git(target, "rev-parse", "HEAD")
```

`cc.approval_facts` will appear in the module in Task 4; until then the line `monkeypatch.setattr(cc.approval_facts, …)` will fail. Therefore in this task — temporarily via a `raising=False`-safe form:

```python
    if hasattr(cc, "approval_facts"):
        monkeypatch.setattr(
            cc.approval_facts, "policy_snapshot", lambda ops, *, pinned_sha: fact
        )
```

(in Task 4 `if hasattr` is removed — the module is always imported).

- [ ] **Step 2: Run the whole file and apply the enumerated adaptations**

Run: `uv run -q --frozen --group governance pytest tests/test_governance_criteria_close.py -q -p no:cacheprovider`

Expected failures (review pair M3) and **only permitted** adaptation forms:

| form | where | fix |
|---|---|---|
| (a) retry without `product_sha` after successful run: HEAD ≠ tip | `test_same_content_second_measure_is_g6`, `test_same_content_new_response_refused`, `test_g6_pre_check_sees_new_test_file_same_machine` (retry on "unchanged content") | `_land(target)` before the repeated `cc.run` |
| (b) manual ff-merge of closure branch over forge-merged | all blocks "`fetch origin <branch>` → `merge --ff-only origin/<branch>` → `push origin master`" (`…another_machine_refused`, `…new_test_file_cross_machine`, `test_fixed_helper_refusal_from_another_machine`) | block replaced by `merged = _land(target)` (if SHA needed below) or `_land(target)` |
| (c) second `ops` instance shares PR with first | `test_response_level_error_publish_failure_is_retried_not_burned` (`ops2.existing_prs = ops.existing_prs`) | add `ops2.forge_prs = ops.forge_prs` |
| (d) `_commit` after merged PR | `…noop_outside_py…`, `…fixed_helper_outside_key…`, `…revert_of_outside_py…`, `test_new_pytest_ini_buys_remeasure_not_g6` etc. | covered by `_land` inside `_commit` (Step 1) — no test changes |

Expected after adaptations: whole file PASS on **unchanged** product. A failure
outside the table is a fixture or product finding: stop and record `Ruling:` in
the ledger, do not adjust the test.

- [ ] **Step 3: Commit**

```bash
git add tests/test_governance_criteria_close.py
git commit -m "tests: forge on real git for criteria_close (slice 2a, no product changes)"
```

---

### Task 4: proposal phase — own commit, adoption of same form, policy snapshot

**Files:**
- Modify: `governance/criteria_close.py` (`render_closure` + `human_criteria`, call in `_measure`; `_push_closure` → returns head; `_adopt_branch` → head or None with form check; new `_materialize`, `_snapshot_record`, `_propose`, `_policy_config_refusal`; imports `os`, `approval_facts`, `criteria_accept`, `Outcome`)
- Test: `tests/test_governance_criteria_close.py`

**Interfaces:**
- Consumes: Task 1 (`criteria_accept.*`, `criteria_graph.human_criteria`), Task 3 (fixture).
- Produces:
  - `render_closure(..., human_criteria: int | None = None)` — writes `human_criteria` to frontmatter if not None;
  - `_push_closure(state, branch, text, closure) -> str` — head of own commit;
  - `_adopt_branch(state, branch, text) -> str | None` — head of branch on origin if it is one commit on top of an ancestor of `origin/<base>`, modifying only the closure file, with exactly this text; branch absent — None; different form — `CloseError`;
  - `_materialize(state, branch, text, closure) -> str` — adopt or push, return head;
  - `_proposal_branch(state, key) -> str` — `<key branch>-proposal`;
  - `_propose(state, ops, run_id, key, text, *, human: bool) -> dict` — also writes `slice1_pr` (slice 1 PR number from record or None); `human` is computed by the caller from the graph of nodes at pin (spec §7.2a p.1; file field is not the source — review round 2 B-M1); record `measured[key]["proposal"] = {"text", "sha256", "human", "base", "branch", "head": None, "policy": {repo, ref, path, sha, fingerprint, source, accounts: [...]}}` (write-ahead, immutable; retry returns recorded);
  - `_policy_config_refusal() -> str | None` — `FORBIDDEN env`/`source` locally, no network.

- [ ] **Step 1: Write the failing tests**

```python
TRACED = "---\nclosure: traced\nproduct_sha: abc\nhuman_criteria: {n}\n---\nbody\n"


def test_render_writes_human_criteria():
    from governance.criteria_check import Outcome as O

    text = cc.render_closure(
        O("traced", {"BEH-01": "traced"}, {"AC-01": "traced"}),
        ws_id="ws",
        code="ENC",
        bundle_pin="p",
        product_sha="s",
        response_sha="r",
        spec_runner_version="4.5.0",
        host="h",
        human_criteria=2,
    )
    assert split_frontmatter(text)[0]["human_criteria"] == 2


def test_materialize_pushes_own_single_file_commit(tmp_path, monkeypatch):
    state, target, pin = _env(tmp_path, monkeypatch)
    head = cc._materialize(state, "criteria-close/x", "text\n", "traced")
    _git(target, "fetch", "-q", "origin", "criteria-close/x")
    rel = "workstreams/ws/spec/90-acceptance-closure.md"
    assert _git(target, "diff", "--name-only", f"{head}^", head) == rel
    assert _git(target, "rev-parse", f"{head}^") == pin
    assert cc._materialize(state, "criteria-close/x", "text\n", "traced") == head


@pytest.mark.parametrize("extra_file", [True, False])
def test_adopt_refuses_foreign_shape(tmp_path, monkeypatch, extra_file):
    """Review pair M2: only our commit of form §7.2a p.1 is adopted."""
    state, target, pin = _env(tmp_path, monkeypatch)
    rel = "workstreams/ws/spec/90-acceptance-closure.md"
    _git(target, "checkout", "-q", "-b", "foreign")
    (target / rel).write_text("text\n" if extra_file else "other\n")
    if extra_file:
        (target / "pkg/m.py").write_text("def f():\n    return 7\n")
    _git(target, "add", "-A")
    _git(target, "commit", "-qm", "foreign")
    _git(target, "push", "-q", "origin", "HEAD:refs/heads/criteria-close/x")
    _git(target, "checkout", "-q", "master")
    with pytest.raises(cc.CloseError):
        cc._materialize(state, "criteria-close/x", "text\n", "traced")


def test_propose_records_snapshot_and_human_flag(tmp_path, monkeypatch):
    state, _target, _pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    p = cc._propose(state, _ops(), "run-1", "k", TRACED.format(n=0), human=True)
    meta, _ = split_frontmatter(p["text"])
    assert meta["status"] == "proposed" and meta["policy_source"] == SNAP.source
    assert p["human"] is True and p["head"] is None and p["base"] == "master"
    assert p["policy"]["accounts"] == ["owner-human"]
    assert p["sha256"] == criteria_accept.text_sha256(p["text"])
    _oracle_on(monkeypatch, snapshot=Fact(Outcome.UNAVAILABLE, None, "network"))
    assert cc._propose(state, _ops(), "run-1", "k", TRACED.format(n=0), human=False) == p


def test_propose_drops_inherited_slice1_pr(tmp_path, monkeypatch):
    """Review round 3 R3-m1: slice 1 PR in key record — not the proposal PR."""
    state, _target, _pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    cc._record("run-1", "k", closure="traced", text="t", pr=7, attested=True)
    p = cc._propose(state, _ops(), "run-1", "k", TRACED.format(n=0), human=True)
    e = cc._entry("run-1", "k")
    assert e["pr"] is None and e["attested"] is False and e["closed"] is False
    assert e["slice1_pr"] == 7 and p["branch"].endswith("-proposal")


def test_propose_flag_from_argument_not_from_text(tmp_path, monkeypatch):
    """Review round 2 B-M1: text without human_criteria (record from before 2a) does not
    open the test-only path — flag is given by the graph."""
    state, _target, _pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    legacy = "---\nclosure: traced\nproduct_sha: abc\n---\nbody\n"
    assert cc._propose(state, _ops(), "run-1", "k", legacy, human=True)["human"] is True


@pytest.mark.parametrize(
    "kind",
    [af.POLICY_REFUSAL_ENV, af.POLICY_REFUSAL_SOURCE, af.POLICY_REFUSAL_ABSENT, af.POLICY_REFUSAL_EMPTY],
)
def test_propose_refuses_forbidden_policy(tmp_path, monkeypatch, kind):
    state, _target, _pin = _env(tmp_path, monkeypatch)
    refusal = Fact(Outcome.FORBIDDEN, af.PolicyRefusal(kind, "no"), "no")
    _oracle_on(monkeypatch, snapshot=refusal)
    with pytest.raises(cc.CloseError) as exc:
        cc._propose(state, _ops(), "run-1", "k", TRACED.format(n=0), human=False)
    waiting = kind in (af.POLICY_REFUSAL_ABSENT, af.POLICY_REFUSAL_EMPTY)
    assert ("wait: policy" in str(exc.value)) is waiting
    assert "proposal" not in (cc._entry("run-1", "k") or {})


def test_propose_unavailable_policy_is_step_refusal(tmp_path, monkeypatch):
    state, _target, _pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch, snapshot=Fact(Outcome.UNAVAILABLE, None, "network"))
    with pytest.raises(cc.CloseError, match="not established"):
        cc._propose(state, _ops(), "run-1", "k", TRACED.format(n=0), human=False)


def test_policy_config_refusal(monkeypatch):
    monkeypatch.delenv(af.APPROVER_ALLOWLIST_ENV, raising=False)
    assert cc._policy_config_refusal() is None
    monkeypatch.setenv(af.APPROVER_ALLOWLIST_ENV, "x")
    assert "set" in cc._policy_config_refusal()
    monkeypatch.delenv(af.APPROVER_ALLOWLIST_ENV)

    def broken():
        raise RuntimeError("broken source.env")

    monkeypatch.setattr(cc.approval_facts, "policy_source", broken)
    assert "broken" in cc._policy_config_refusal()
```

(`criteria_accept` to import in test: `from governance import criteria_accept`.)

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run -q --frozen --group governance pytest tests/test_governance_criteria_close.py -q -p no:cacheprovider -k "human_criteria or materialize or adopt_refuses or propose or policy_config"`
Expected: FAIL — `TypeError` on `human_criteria=`, no `_materialize`/`_propose`/`_policy_config_refusal`.

- [ ] **Step 3: Implement**

Imports: `import os`; in `from governance import (...)` add `approval_facts`, `criteria_accept`; `from governance.facts import Outcome`. In the Task 3 fixture remove `if hasattr(cc, "approval_facts")`.

`render_closure`: parameter `human_criteria: int | None = None`; in the `else:` branch (Outcome) after `meta.update(closure=..., human_pending=human)`:

```python
        if human_criteria is not None:
            meta["human_criteria"] = human_criteria
```

`_measure`, `render_closure(...)` call at the end — add
`human_criteria=criteria_graph.human_criteria(graph) if roots is not None else None,`
(the error-response branch `roots is None` — closure is `blocked`, no acceptance).

`_push_closure` — return head: before `finally` after the steps loop:

```python
        return _git(wt, "rev-parse", "HEAD").stdout.strip()
```

and annotation `-> str`.

`_adopt_branch` — replace entirely:

```python
def _adopt_branch(state, branch: str, text: str) -> str | None:
    """Head of branch on origin, if it is our commit (§7.2a p.1): one commit
    on top of ancestor of origin/<base>, modifying only the closure file, with exactly this
    text. Branch absent — None; different form — refusal (review pair M2: 'head
    matched' proves 'diff is only this file' only for our own commit)."""
    ref = f"refs/heads/{branch}"
    if not _git(
        state.target_dir, "ls-remote", "--exit-code", "origin", ref
    ).stdout.strip():
        return None
    base = state.base_ref or "master"
    local = f"refs/criteria-close/{branch}"
    if _git(
        state.target_dir, "fetch", "--quiet", "origin", f"+{ref}:{local}", base
    ).returncode:
        raise CloseError(f"fetch {branch} failed")
    rel = f"{state.bundle_dir}/{CLOSURE_NAME}"
    shown = _git(state.target_dir, "show", f"{local}:{rel}")
    names = _git(state.target_dir, "diff", "--name-only", f"{local}^", local)
    parent_ok = (
        _git(
            state.target_dir, "merge-base", "--is-ancestor", f"{local}^", f"origin/{base}"
        ).returncode
        == 0
    )
    if (
        shown.returncode != 0
        or shown.stdout != text
        or names.returncode != 0
        or names.stdout.split() != [rel]
        or not parent_ok
    ):
        raise CloseError(
            f"branch {branch} on origin is not our commit (one commit on top of "
            f"origin/{base}, only {rel}, this text) — delete it "
            f"(`git push origin --delete {branch}`) and retry"
        )
    return _git(state.target_dir, "rev-parse", local).stdout.strip()


def _materialize(state, branch: str, text: str, closure: str) -> str:
    """Branch with own commit of form §7.2a p.1: adopt or push."""
    head = _adopt_branch(state, branch, text)
    return head if head is not None else _push_closure(state, branch, text, closure)
```

In `_publish` (slice 1, `blocked`/`not-applicable`): `if not _adopt_branch(state, branch, text):` → `if _adopt_branch(state, branch, text) is None:`.

New functions (publish section):

```python
def _policy_config_refusal() -> str | None:
    """`FORBIDDEN env`/`source` in any phase, and after merge (§3.2, §7.2a p.3):
    both checks are local and do not touch the network."""
    if os.environ.get(approval_facts.APPROVER_ALLOWLIST_ENV) is not None:
        return (
            f"{approval_facts.APPROVER_ALLOWLIST_ENV} is set in the environment — "
            "this variable is no longer a source for signature policy; unset it"
        )
    try:
        approval_facts.policy_source()
    except RuntimeError as exc:
        return f"policy source configuration is not readable: {exc}"
    return None


def _snapshot_record(snap: approval_facts.PolicySnapshot) -> dict:
    """Full snapshot (§3.5, R3'): `as_record()` does not write accounts — we write them."""
    return {
        **snap.as_record(),
        "source": snap.source,
        "accounts": sorted(snap.accounts),
    }


def _propose(state, ops: Ops, run_id: str, key: str, text: str, *, human: bool) -> dict:
    """Proposal before push (§7.2a p.1): write-ahead, immutable. `human` —
    from graph of nodes at pin (caller), not from file field: a record measured
    before 2a does not carry the field, and its absence would open the test-only path."""
    entry = _entry(run_id, key) or {}
    if entry.get("proposal"):
        return entry["proposal"]
    fact = approval_facts.policy_snapshot(ops, pinned_sha=None)
    if fact.outcome is Outcome.UNAVAILABLE:
        raise CloseError(f"policy snapshot not established: {fact.detail}")
    snap = fact.value
    if fact.outcome is not Outcome.FOUND or not isinstance(
        snap, approval_facts.PolicySnapshot
    ):
        kind = getattr(snap, "kind", "")
        waiting = kind in (
            approval_facts.POLICY_REFUSAL_ABSENT,
            approval_facts.POLICY_REFUSAL_EMPTY,
        )
        raise CloseError(
            ("wait: policy — " if waiting else "") + f"signature policy: {fact.detail}"
        )
    body = criteria_accept.proposal_text(text, snap.source)
    proposal = {
        "text": body,
        "sha256": criteria_accept.text_sha256(body),
        "human": human,
        "base": state.base_ref or "master",
        "branch": _proposal_branch(state, key),
        "head": None,
        "policy": _snapshot_record(snap),
    }
    # Record published by slice 1 carries `pr` for the slice 1 PR on the key branch —
    # the proposal has its own branch and PR (owner decision: migration). Old
    # PR is remembered (`slice1_pr`) and handled by `_advance`.
    _record(
        run_id,
        key,
        proposal=proposal,
        slice1_pr=entry.get("pr"),
        pr=None,
        attested=False,
        closed=False,
    )
    return proposal


def _proposal_branch(state, key: str) -> str:
    """Proposal branch for 2a — not the slice 1 key branch (which may hold
    a published slice 1 file that `_materialize` will not adopt)."""
    return _branch(state, key) + "-proposal"
```

- [ ] **Step 4: Run tests**

Run: command from Step 2, then the whole file.
Expected: new tests — PASS; whole file — PASS (product still publishes `traced` via slice 1 path: `_propose` is not yet called by anyone).

- [ ] **Step 5: Commit**

```bash
git add governance/criteria_close.py tests/test_governance_criteria_close.py
git commit -m "criteria_close: proposal — own commit, adoption of same form, policy snapshot"
```

---

### Task 5: `_advance` — acceptance from forge facts; routing `run`/`_measure`

**Files:**
- Modify: `governance/criteria_close.py` (`_close_stale` from `_publish`, `_pr_state`, `_open_pr`, `_show_or_none`, `_accept_facts`, `_proposal_view`, `_advance`, `_settled`, `_pending_acceptance`, stub `_stamp`; `run`; both `known` branches in `_measure`)
- Test: `tests/test_governance_criteria_close.py`

**Interfaces:**
- Consumes: Task 1, Task 2 (`_approval_pr_open`), Task 4 (`_propose`, `_materialize`, `_policy_config_refusal`), `approval_facts.read_pr/merge_event`.
- Produces: `_advance(state, ops, run_id, key, bundle_pin) -> int`; records `measured[key]`: `proposal.head`, `pr`, `branch`, `attested: bool`, `merge: {"oid", "by"}`, `merged: True` (when predicate passes), `acceptance: {"state", "reason"}`; `_stamp(state, ops, run_id, key) -> int` (stub, implementation — Task 6).

- [ ] **Step 1: Write the failing tests**

```python
BEH_HUMAN = BEH + (
    "#### BEH-02: operator reads report\n`traces: [FR-01]`\n"
    "- **checked_by**: `status: planned` `kind: manual` `owner: qa`\n"
)
ACC_HUMAN = ACC + (
    "#### AC-02: report · verification: manual\ntraces: [FR-01]\n"
    "scenarios: [BEH-02]\n"
)
REQ_SHOULD = "#### FR-01: A\n**Priority**: Should\n"
BEH_MIXED = BEH + (
    "#### BEH-02: manual\n`traces: [FR-01]`\n"
    "- **checked_by**: `status: planned` `kind: manual` `owner: qa`\n"
)
ACC_MIXED = "#### AC-01: a · verification: test\ntraces: [FR-01]\nscenarios: [BEH-01, BEH-02]\n"
SPEC = "workstreams/ws/spec"


def _env_human(tmp_path, monkeypatch):
    return _env(
        tmp_path,
        monkeypatch,
        extra={f"{SPEC}/15-behaviour-spec.md": BEH_HUMAN, f"{SPEC}/25-acceptance.md": ACC_HUMAN},
    )


def _proposal_pr(ops):
    return min(ops.forge_prs)


def _key():
    (key,) = cc._load("run-1")["measured"]
    return key


def test_human_criterion_waits_for_human_merge(tmp_path, monkeypatch, capsys):
    _state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    assert cc.run("run-1", ops) == 4
    p = cc._entry("run-1", _key())["proposal"]
    assert ("create_pr", p["branch"], "criteria-close,human-merge-required") in ops.calls
    assert p["head"] == ops.forge_prs[_proposal_pr(ops)]["facts"]["headRefOid"]
    assert any(c[0] == "review" for c in ops.calls) and not ops.merged
    assert "human" in capsys.readouterr().out


def test_human_flag_by_graph_not_ac_status(tmp_path, monkeypatch):
    """Review pair M1: Should-AC unconfirmed + manual BEH — still human."""
    _state, target, pin = _env(
        tmp_path,
        monkeypatch,
        extra={
            f"{SPEC}/10-requirements.md": REQ_SHOULD,
            f"{SPEC}/15-behaviour-spec.md": BEH_MIXED,
            f"{SPEC}/25-acceptance.md": ACC_MIXED,
        },
    )
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin, status="unconfirmed"))))
    assert cc.run("run-1", ops) == 4
    assert not ops.merged


def test_human_flag_ignores_missing_field_in_text(tmp_path, monkeypatch):
    """Review round 2 B-M1: text without human_criteria (as in slice 1 record) —
    flag still from graph: exit 4, agent does not merge."""
    _state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    real = cc.render_closure

    def legacy(*a, **k):
        k.pop("human_criteria", None)
        return real(*a, **k)

    monkeypatch.setattr(cc, "render_closure", legacy)
    ops = _ops((0, json.dumps(_response(target, pin))))
    assert cc.run("run-1", ops) == 4
    assert not ops.merged


def test_node_deleted_on_tip_supersedes(tmp_path, monkeypatch):
    """Review round 2 B-M3: node absent on tip — superseded, not a permanent refusal."""
    _state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    assert cc.run("run-1", ops) == 4
    pr = _proposal_pr(ops)
    _forge_merge(ops, pr, "owner-human")
    clone = Path(ops.forge_prs[pr]["dir"]).parent / "forge"
    _git(clone, "rm", "-q", f"{SPEC}/25-acceptance.md")
    _git(clone, "commit", "-qm", "drop node")
    _git(clone, "push", "-q", "origin", "master")
    assert cc.run("run-1", ops) == 5
    acc = cc._entry("run-1", _key())["acceptance"]
    assert acc["state"] == "superseded" and "bundle" in acc["reason"]


def test_human_merge_by_snapshot_account_records_merge(tmp_path, monkeypatch):
    _state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    assert cc.run("run-1", ops) == 4
    _forge_merge(ops, _proposal_pr(ops), "owner-human")
    cc.run("run-1", ops)
    e = cc._entry("run-1", _key())
    assert e["merge"]["by"] == "owner-human" and e["merged"] is True


def test_resume_after_human_merge_needs_no_checkout(tmp_path, monkeypatch):
    """Review Focus 1: tip moved forward, checkout on old product_sha."""
    _state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    assert cc.run("run-1", ops) == 4
    _forge_merge(ops, _proposal_pr(ops), "owner-human")
    calls = sum(1 for c in ops.calls if c[0] == "criteria_verify")
    cc.run("run-1", ops)
    assert _git(target, "rev-parse", "HEAD") == pin
    assert sum(1 for c in ops.calls if c[0] == "criteria_verify") == calls
    assert cc._entry("run-1", _key())["merge"]["by"] == "owner-human"


def test_human_pr_still_open_keeps_waiting(tmp_path, monkeypatch):
    _state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    assert cc.run("run-1", ops) == 4
    assert cc.run("run-1", ops) == 4
    assert sum(1 for c in ops.calls if c[0] == "create_pr") == 1
    assert sum(1 for c in ops.calls if c[0] == "review") == 1  # attestation recorded


def test_human_criterion_merged_by_outsider_is_rejected(tmp_path, monkeypatch):
    """§8.4 p.5 by test: polygon has no third account."""
    _state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    assert cc.run("run-1", ops) == 4
    _forge_merge(ops, _proposal_pr(ops), "stranger")
    assert cc.run("run-1", ops) == 5
    assert cc._entry("run-1", _key())["acceptance"]["state"] == "rejected"
    assert not any("-stamp" in c[1] for c in ops.calls if c[0] == "create_pr")


@pytest.mark.parametrize("human", [True, False])
def test_closed_proposal_is_rejected_on_both_paths(tmp_path, monkeypatch, capsys, human):
    """Review Focus 2 / review pair B1(b)."""
    env = _env_human if human else _env
    _state, target, pin = env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    ops.merge_ok = False  # test-only: harness refused, PR stayed open
    assert cc.run("run-1", ops) == (4 if human else 2)
    ops.forge_prs[_proposal_pr(ops)]["facts"]["state"] = "CLOSED"
    assert cc.run("run-1", ops) == 5
    assert cc.run("run-1", ops) == 5
    assert sum(1 for c in ops.calls if c[0] == "create_pr") == 1
    assert "closed" in capsys.readouterr().out


def test_test_only_merged_by_human_goes_to_predicate(tmp_path, monkeypatch):
    """Review pair B1(a): polygon has no review-kit — proposal PR merged by human."""
    _state, target, pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    ops.merge_ok = False
    assert cc.run("run-1", ops) == 2
    _forge_merge(ops, _proposal_pr(ops), "owner-human")
    cc.run("run-1", ops)
    assert cc._entry("run-1", _key())["merge"]["by"] == "owner-human"
    assert sum(1 for c in ops.calls if c[0] == "create_pr" and "-stamp" not in c[1]) == 1


def test_review_failure_on_human_path_is_retried_not_buried(tmp_path, monkeypatch):
    """Review Focus 3 / review pair B2."""
    _state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    ops.review_exit = 1
    assert cc.run("run-1", ops) == 2
    assert cc._entry("run-1", _key())["proposal"]["head"]  # own head already recorded
    ops.review_exit = 0
    assert cc.run("run-1", ops) == 4
    _forge_merge(ops, _proposal_pr(ops), "owner-human")
    cc.run("run-1", ops)
    e = cc._entry("run-1", _key())
    assert e["merge"]["by"] == "owner-human"
    assert e.get("acceptance", {}).get("state") != "rejected"


def test_unreadable_pr_facts_is_step_refusal_then_resume(tmp_path, monkeypatch):
    _state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    assert cc.run("run-1", ops) == 4
    _forge_merge(ops, _proposal_pr(ops), "owner-human")
    ops.pr_facts_error = "gh: network"
    assert cc.run("run-1", ops) == 2
    assert "acceptance" not in cc._entry("run-1", _key())
    ops.pr_facts_error = None
    cc.run("run-1", ops)
    assert cc._entry("run-1", _key())["merge"]["by"] == "owner-human"


def test_open_approval_pr_supersedes(tmp_path, monkeypatch):
    _state, target, pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    ops.approval_prs = [{"state": "OPEN", "number": 9}]
    assert cc.run("run-1", ops) == 5
    acc = cc._entry("run-1", _key())["acceptance"]
    assert acc["state"] == "superseded" and "approval" in acc["reason"]


def test_policy_env_refuses_command_in_any_phase(tmp_path, monkeypatch, capsys):
    """Review pair m1: FORBIDDEN env — command refusal also after PR is opened."""
    _state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    assert cc.run("run-1", ops) == 4
    _forge_merge(ops, _proposal_pr(ops), "owner-human")
    monkeypatch.setenv(af.APPROVER_ALLOWLIST_ENV, "x")
    assert cc.run("run-1", ops) == 2
    assert "command refusal" in capsys.readouterr().out
    assert "merge" not in cc._entry("run-1", _key())


def test_slice1_pr_close_failure_is_step_refusal(tmp_path, monkeypatch):
    """R4-m3/R5 m-a: slice 1 PR did not close — step refusal, retry tries again."""
    state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    nodes = cc._bundle_at_pin(state, pin)
    charter = cc.charter_guard.read_charter(nodes["00-charter.md"])
    key, closure, text = cc._measure(
        state, ops, "run-1", charter, nodes, pin, pin, "4.5.0", "h"
    )
    ops.review_exit = 1
    assert cc._publish(state, ops, "run-1", key, text, closure) == 2
    old_pr = cc._entry("run-1", key)["pr"]
    ops.review_exit = 0
    ops.close_pr = lambda slug, pr, comment: False
    assert cc.run("run-1", ops) == 2
    assert not cc._entry("run-1", key).get("slice1_done")
    assert cc._entry("run-1", key)["pr"] is None  # proposal not yet opened
    assert ops.forge_prs[old_pr]["facts"]["state"] == "OPEN"


def test_new_content_after_rejection_measures_again(tmp_path, monkeypatch):
    """Terminal — only for its own key (§7.2a p.5): run is not locked."""
    _state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    assert cc.run("run-1", ops) == 4
    ops.forge_prs[_proposal_pr(ops)]["facts"]["state"] = "CLOSED"
    assert cc.run("run-1", ops) == 5
    changed = _commit(target, "pkg/m.py", "def f():\n    return 99\n")
    _git(target, "push", "-q", "origin", "master")
    ops.verify = (0, json.dumps(_response(target, changed, bundle_pin=pin)))
    assert cc.run("run-1", ops, product_sha=changed) == 4
    assert sum(1 for c in ops.calls if c[0] == "create_pr") == 2
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run -q --frozen --group governance pytest tests/test_governance_criteria_close.py -q -p no:cacheprovider -k "waits_for_human or by_graph or missing_field or node_deleted or records_merge or needs_no_checkout or still_open or outsider or both_paths or merged_by_human or not_buried or unreadable_pr or supersedes or any_phase or after_rejection"`
Expected: FAIL — `traced` still published via slice 1 path.

- [ ] **Step 3: Implement**

`_publish`: extract the stale PR closure loop into a function and call it from `_publish` in the same place:

```python
def _close_stale(state, ops: Ops, run_id: str, key: str) -> None:
    """Stale unmerged PRs for other keys are closed (I1, slice 1)."""
    branch = _branch(state, key)
    for other_key, other in _load(run_id)["measured"].items():
        if (
            other_key != key
            and other.get("pr")
            and not other.get("merged")
            and not other.get("closed")
            and not other.get("acceptance")  # accepted key — PR is no longer "stale"
        ):
            ops.close_pr(
                state.repo_slug, other["pr"], f"stale: new measurement {branch}"
            )
            _record(run_id, other_key, closed=True)
```

New functions:

```python
def _show_or_none(repo: str, ref: str, path: str) -> str | None:
    proc = _git(repo, "show", f"{ref}:{path}")
    return proc.stdout if proc.returncode == 0 else None


def _path_fact(repo: str, ref: str, path: str) -> str | None:
    """File at revision: text; "" — path absent (established by `ls-tree`); None —
    not read. Absence is a fact, not 'not established' (review round 2
    B-M3: otherwise a deleted node/file would lock the run with a permanent step refusal)."""
    listed = _git(repo, "ls-tree", ref, "--", path)
    if listed.returncode:
        return None
    if not listed.stdout.strip():
        return ""
    return _show_or_none(repo, ref, path)


def _pr_state(ops: Ops, repo_slug: str, pr: int) -> tuple[str | None, dict]:
    """PR state from forge facts; None — not established (§I12 rule)."""
    fact = approval_facts.read_pr(ops, repo_slug, pr)
    if fact.outcome is not Outcome.FOUND or not isinstance(fact.value, dict):
        return None, {}
    st = fact.value.get("state")
    return (st if st in ("OPEN", "CLOSED", "MERGED") else None), fact.value


def _open_pr(state, ops: Ops, branch: str, title: str, body: str, labels: str) -> int:
    """Open PR for branch or new one; labels — in the same create call."""
    try:
        pr = ops.find_pr(state.repo_slug, branch)
    except (subprocess.CalledProcessError, OSError, RuntimeError) as exc:
        raise CloseError(f"search for PR of branch {branch} failed: {exc}") from exc
    if pr is not None:
        return pr
    try:
        return ops.create_pr(
            state.target_dir, state.repo_slug, branch, title, body, labels
        )
    except (subprocess.CalledProcessError, OSError, RuntimeError) as exc:
        detail = (getattr(exc, "stderr", "") or str(exc)).strip()
        raise CloseError(
            f"gh pr create failed for {branch} (labels {labels} and permissions in "
            f"{state.repo_slug}?): {detail[-300:]}"
        ) from exc


def _accept_facts(
    state, ops: Ops, p: dict, raw: dict, bundle_pin: str
) -> criteria_accept.AcceptFacts:
    """Facts for predicate §3.5; any uncollected — None (→ unavailable)."""
    base = p["base"]
    event = approval_facts.merge_event(raw)
    login = oid = None
    if event.outcome is Outcome.FOUND and event.value is not None:
        login, oid = event.value.login, event.value.commit
    fetched = _git(state.target_dir, "fetch", "--quiet", "origin", base).returncode == 0
    rel = f"{state.bundle_dir}/{CLOSURE_NAME}"
    blob = nodes = None
    if fetched and oid:
        merged = _path_fact(state.target_dir, oid, rel)
        blob = (
            None
            if merged is None
            else ""
            if merged == ""
            else criteria_accept.text_sha256(merged)
        )
    if fetched:
        pairs = [
            (
                _show_or_none(state.target_dir, bundle_pin, f"{state.bundle_dir}/{n}"),
                _path_fact(state.target_dir, f"origin/{base}", f"{state.bundle_dir}/{n}"),
            )
            for n in _NODES
        ]
        if all(a is not None and b is not None for a, b in pairs):
            nodes = all(a == b for a, b in pairs)  # "" (node absent) ≠ pin bytes
    product = split_frontmatter(p["text"])[0].get("product_sha")
    on_tip = (
        ops.is_ancestor(state.target_dir, product, f"origin/{base}")
        if fetched and isinstance(product, str)
        else None
    )
    return criteria_accept.AcceptFacts(
        state=raw.get("state"),
        head=raw.get("headRefOid"),
        base=raw.get("baseRefName"),
        merged_by=login,
        merge_oid=oid,
        merged_blob_sha256=blob,
        nodes_fresh=nodes,
        approval_pr_open=_approval_pr_open(ops, state),
        product_on_tip=on_tip,
        agent_login=ops.agent_login(),
    )


def _proposal_view(p: dict) -> criteria_accept.Proposal:
    return criteria_accept.Proposal(
        head=p["head"],
        base=p["base"],
        text_sha256=p["sha256"],
        human=p["human"],
        accounts=frozenset(p["policy"]["accounts"]),
    )


def _settled(e: dict) -> int | None:
    """Terminal acceptance for key — exit 5, without publication (§7.2a p.5).

    Accepted key does not reach here: when predicate passes `merged=True` is written,
    and previous G6 branches return 6 with their own diagnostics (incl.
    'files outside key changed', #540); unfinished acceptance continues
    before measurement (`_pending_acceptance`). Thus no form of key with
    proposal reaches `_publish` (review pair B1(c))."""
    acc = e.get("acceptance") or {}
    if acc.get("state") in criteria_accept.TERMINAL:
        print(f"criteria-close: acceptance {acc['state']}: {acc['reason']}")
        return criteria_accept.EXIT_TERMINAL
    return None


def _pending_acceptance(run_id: str) -> str | None:
    """Key with unfinished acceptance: proposal exists, no outcome, not stale."""
    for key, e in _load(run_id)["measured"].items():
        if e.get("proposal") and not e.get("acceptance") and not e.get("closed"):
            return key
    return None


def _advance(state, ops: Ops, run_id: str, key: str, bundle_pin: str) -> int:
    """Key acceptance from forge facts (§7.2a pp.2–5): one step per call-phase.

    Locally — only intentions (own head, PR number, attestation) and
    outcomes; 'is PR merged' is read from forge on every call (review pair B1)."""
    refusal = _policy_config_refusal()
    if refusal is not None:
        print(f"criteria-close: command refusal — {refusal}")
        return 2
    e = _entry(run_id, key) or {}
    settled = _settled(e)
    if settled is not None:
        return settled
    if (e.get("acceptance") or {}).get("state") == "accepted":
        return 0
    if e.get("merge"):
        return _stamp(state, ops, run_id, key)
    p = e["proposal"]
    if e.get("slice1_pr") and not e.get("slice1_done"):
        # slice 1 migration: previous PR on key branch is replaced by proposal
        st, _ = _pr_state(ops, state.repo_slug, e["slice1_pr"])
        if st is None:
            print(f"criteria-close: step refusal — slice 1 PR #{e['slice1_pr']} not read")
            return 2
        if st == "OPEN" and not ops.close_pr(
            state.repo_slug,
            e["slice1_pr"],
            f"replaced by acceptance proposal {p['branch']} (slice 2a)",
        ):
            # R4-m3: an open slice 1 PR could be merged by human — conflict with
            # proposal and head-moved; without confirmed closure — retry
            print(f"criteria-close: step refusal — slice 1 PR #{e['slice1_pr']} not closed")
            return 2
        _record(run_id, key, slice1_done=True)
    if not p.get("head"):
        p["head"] = _materialize(state, p["branch"], p["text"], "traced")
        _record(run_id, key, proposal=p)
    if not e.get("pr"):
        labels = criteria_accept.HUMAN_LABELS if p["human"] else criteria_accept.LABEL
        pr = _open_pr(
            state,
            ops,
            p["branch"],
            f"criteria-close: {state.ws_id} — acceptance proposal",
            "Acceptance proposal (slice 2a): status: proposed, snapshot "
            f"{p['policy']['source']}. Do not press 'Update branch': new "
            "head — rejected (head-moved), only exit via --repropose (2b).",
            labels,
        )
        _record(run_id, key, pr=pr, branch=p["branch"])
        e = _entry(run_id, key) or {}
    st, raw = _pr_state(ops, state.repo_slug, e["pr"])
    if st is None:
        print(f"criteria-close: step refusal — state of PR #{e['pr']} not read")
        return 2
    if st == "OPEN":
        if not e.get("attested"):
            if ops.review(state.repo, e["pr"]) != 0:
                return 2
            _record(run_id, key, attested=True)
        if p["human"]:
            print(
                f"criteria-close: PR #{e['pr']} proposal awaits merge by human "
                f"from policy snapshot ({p['policy']['source']})"
            )
            return criteria_accept.EXIT_WAITING_HUMAN
        if ops.merge(state.repo, e["pr"], p["head"]) != 0:
            return 2
        st, raw = _pr_state(ops, state.repo_slug, e["pr"])
        if st != "MERGED":
            print(f"criteria-close: step refusal — PR #{e['pr']} not yet merged; retry")
            return 2
    v = criteria_accept.predicate(
        _proposal_view(p), _accept_facts(state, ops, p, raw, bundle_pin)
    )
    if v.kind in criteria_accept.TERMINAL:
        _record(run_id, key, acceptance={"state": v.kind, "reason": v.reason})
        print(f"criteria-close: acceptance {v.kind}: {v.reason}")
        return criteria_accept.EXIT_TERMINAL
    if v.kind != "stamping":
        print(f"criteria-close: step refusal — {v.reason}; retry")
        return 2
    event = approval_facts.merge_event(raw).value
    _record(
        run_id,
        key,
        merged=True,
        merge={"oid": event.commit, "by": event.login},
    )
    return _stamp(state, ops, run_id, key)


def _stamp(state, ops: Ops, run_id: str, key: str) -> int:
    raise CloseError("stamp — Task 6")
```

(`event` is not None here: the predicate returned `stamping` only when `merged_by`
and `merge_oid` were established, and they were taken from the same `merge_event(raw)`.)

`run()` — as the first step inside the existing `try:` (before `nodes = …`):

```python
        pending = _pending_acceptance(run_id)
        if pending is not None:
            return _advance(state, ops, run_id, pending, bundle_pin)
```

and the tail:

```python
        key, closure, text = measured
        if closure == "traced":
            _close_stale(state, ops, run_id, key)
            graph = criteria_graph.build_graph(
                nodes["10-requirements.md"],
                nodes["15-behaviour-spec.md"],
                nodes["25-acceptance.md"],
            )
            human = criteria_graph.human_criteria(graph) > 0
            _propose(state, ops, run_id, key, text, human=human)
            return _advance(state, ops, run_id, key, bundle_pin)
        return _publish(state, ops, run_id, key, text, closure)
```

`_measure`, branch `if known is not None:` (pre-check) — as first lines:

```python
        k, e = known
        settled = _settled(e)
        if settled is not None:
            return settled
```

(remove the old `k, e = known` — it became the first line). Post-check:
insert before `if known is not None and not known[1].get("merged"):`

```python
    if known is not None:
        settled = _settled(known[1])
        if settled is not None:
            return settled
```

Docstring for `run`: "0 — accepted/published; 2 — step or command refusal; 4 —
waiting for human merge; 5 — acceptance rejected/stale for this key; 6 — key
measured". Module docstring: "No revisions, signature or stamp — that is slice 2" →
"Closing `traced` — acceptance proposal, human signature and stamp (slice 2a,
spec §7.2a): `_advance` from forge facts".

- [ ] **Step 4: Run tests**

Run: command from Step 2, then the whole file.
Expected: this task's tests PASS. Whole file: existing `traced` tests
expecting `== 0` now reach the `_stamp` stub and get 2 — expected until
Task 6 (their list: all where `traced` and `cc.run(...) == 0`). Others — PASS.

- [ ] **Step 5: Commit**

```bash
git add governance/criteria_close.py tests/test_governance_criteria_close.py
git commit -m "criteria_close: _advance — acceptance from forge facts, predicate §3.5, terminal on key"
```

---

### Task 6: stamp — own commit, merge by own head, verification

**Files:**
- Modify: `governance/criteria_close.py` (`_stamp` replacing stub; `_new_stamp`, `_base_closure`, `_check_and_accept`)
- Test: `tests/test_governance_criteria_close.py`

**Interfaces:**
- Consumes: Task 4 (`_materialize`), Task 5 (`_open_pr`, `_pr_state`, `_show_or_none`, `merge` record), `criteria_accept.stamp_text/check_stamp/LABEL`.
- Produces: `measured[key]["stamp"] = {"n", "branch", "head", "pr", "attested"}`; `acceptance.state = "accepted"` on `valid`.

- [ ] **Step 1: Write the failing tests**

```python
CLOSURE_REL = "workstreams/ws/spec/90-acceptance-closure.md"


def _stamp_prs(ops):
    return [c for c in ops.calls if c[0] == "create_pr" and "-stamp" in c[1]]


def test_test_only_honest_run_is_accepted(tmp_path, monkeypatch):
    """§8.4 p.7: honest run → acceptance PR, merge, stamp-PR → accepted."""
    _state, target, pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    assert cc.run("run-1", ops) == 0
    e = cc._entry("run-1", _key())
    assert e["acceptance"]["state"] == "accepted"
    _land(target)
    meta, _ = split_frontmatter((target / CLOSURE_REL).read_text())
    assert meta["status"] == "accepted" and meta["accepted_merge"] == e["merge"]["oid"]
    assert len(_stamp_prs(ops)) == 1 and _stamp_prs(ops)[0][2] == "criteria-close"
    stamp = e["stamp"]
    assert any(c == ("merge", stamp["pr"], stamp["head"]) for c in ops.calls)
    assert cc.run("run-1", ops) == 6


def test_human_path_accepted_after_human_merge(tmp_path, monkeypatch):
    _state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    assert cc.run("run-1", ops) == 4
    _forge_merge(ops, _proposal_pr(ops), "owner-human")
    assert cc.run("run-1", ops) == 0
    assert cc._entry("run-1", _key())["acceptance"]["state"] == "accepted"


def test_rerun_after_human_acceptance_publishes_nothing(tmp_path, monkeypatch):
    """Review Focus 5 / review pair B1(c): not a rollback accepted → proposed."""
    _state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    assert cc.run("run-1", ops) == 4
    _forge_merge(ops, _proposal_pr(ops), "owner-human")
    assert cc.run("run-1", ops) == 0
    created = sum(1 for c in ops.calls if c[0] == "create_pr")
    _land(target)
    assert cc.run("run-1", ops) == 6
    assert sum(1 for c in ops.calls if c[0] == "create_pr") == created


def test_stamp_pr_review_failure_resumes(tmp_path, monkeypatch):
    _state, target, pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    ops.fail_stamp_review = True

    def review(repo, pr):
        ops.calls.append(("review", pr))
        stamp = "-stamp" in ops.forge_prs[pr]["branch"]
        return 1 if stamp and ops.fail_stamp_review else 0

    ops.review = review
    assert cc.run("run-1", ops) == 2
    ops.fail_stamp_review = False
    assert cc.run("run-1", ops) == 0
    assert len(_stamp_prs(ops)) == 1


def test_stamp_merged_by_human_is_adopted(tmp_path, monkeypatch):
    """Polygon has no review-kit: stamp-PR merged by human — resume accepts."""
    _state, target, pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))

    def review(repo, pr):
        ops.calls.append(("review", pr))
        return 1 if "-stamp" in ops.forge_prs[pr]["branch"] else 0

    ops.review = review
    assert cc.run("run-1", ops) == 2
    _forge_merge(ops, max(ops.forge_prs), "owner-human")
    assert cc.run("run-1", ops) == 0


def _tamper(ops, pr, how):
    clone = Path(ops.forge_prs[pr]["dir"]).parent / "forge"
    f = clone / CLOSURE_REL
    if how == "edit":
        f.write_text(f.read_text() + "edit\n")
        _git(clone, "commit", "-qam", "tamper")
    else:
        _git(clone, "rm", "-q", CLOSURE_REL)
        _git(clone, "commit", "-qm", "delete")
    _git(clone, "push", "-q", "origin", "master")


@pytest.mark.parametrize("old_merged_by_human", [False, True])
def test_slice1_unfinished_closure_migrates_without_remeasure(
    tmp_path, monkeypatch, old_merged_by_human
):
    """Owner decision: published, not agent-merged slice 1 closure
    (PR open or merged by human — R4-m4) → 2a proposal on own branch →
    signature → stamp, without re-measurement."""
    state, target, pin = _env_human(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    nodes = cc._bundle_at_pin(state, pin)
    charter = cc.charter_guard.read_charter(nodes["00-charter.md"])
    key, closure, text = cc._measure(
        state, ops, "run-1", charter, nodes, pin, pin, "4.5.0", "h"
    )
    ops.review_exit = 1
    assert cc._publish(state, ops, "run-1", key, text, closure) == 2  # slice 1
    old_pr = cc._entry("run-1", key)["pr"]
    if old_merged_by_human:
        _forge_merge(ops, old_pr, "owner-human")
        _land(target)
    ops.review_exit = 0
    assert cc.run("run-1", ops) == 4
    e = cc._entry("run-1", key)
    assert e["slice1_pr"] == old_pr
    assert (("close_pr", old_pr) in ops.calls) is not old_merged_by_human
    assert e["proposal"]["branch"].endswith("-proposal") and e["pr"] != old_pr
    _forge_merge(ops, e["pr"], "owner-human")
    assert cc.run("run-1", ops) == 0
    assert cc._entry("run-1", key)["acceptance"]["state"] == "accepted"
    assert sum(1 for c in ops.calls if c[0] == "criteria_verify") == 1


@pytest.mark.parametrize("how", ["edit", "delete"])
def test_tampered_or_deleted_stamp_reissues_stamp_pr(tmp_path, monkeypatch, how):
    """Review Focus 4 / review pair m4: different content or file absent → new stamp-PR."""
    _state, target, pin = _env(tmp_path, monkeypatch)
    _oracle_on(monkeypatch)
    ops = _ops((0, json.dumps(_response(target, pin))))
    real_merge = ops.merge
    done = {"x": False}

    def merge(repo, pr, sha, base=None):
        code = real_merge(repo, pr, sha, base)
        if code == 0 and "-stamp" in ops.forge_prs[pr]["branch"] and not done["x"]:
            done["x"] = True
            _tamper(ops, pr, how)
        return code

    ops.merge = merge
    assert cc.run("run-1", ops) == 2
    assert cc.run("run-1", ops) == 0
    stamps = [c[1] for c in _stamp_prs(ops)]
    assert len(stamps) == 2 and stamps[1].endswith("-stamp-2")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run -q --frozen --group governance pytest tests/test_governance_criteria_close.py -q -p no:cacheprovider -k "accepted or stamp or publishes_nothing or migrates"`
Expected: FAIL — `_stamp` stub ("stamp — Task 6", code 2).

- [ ] **Step 3: Implement** (replace stub)

```python
def _new_stamp(branch: str, n: int) -> dict:
    suffix = "-stamp" + ("" if n == 1 else f"-{n}")
    return {"n": n, "branch": branch + suffix, "head": None, "pr": None, "attested": False}


def _base_closure(state, base: str) -> str | None:
    """Closure file at default tip: text; "" — file absent (established);
    None — fetch/read failed."""
    if _git(state.target_dir, "fetch", "--quiet", "origin", base).returncode:
        return None
    return _path_fact(
        state.target_dir, f"origin/{base}", f"{state.bundle_dir}/{CLOSURE_NAME}"
    )


def _check_and_accept(state, run_id: str, key: str, expected: str, base: str) -> int | None:
    """Stamp check §3.2: valid → accepted (0); unavailable → 2; invalid → None."""
    check = criteria_accept.check_stamp(expected, _base_closure(state, base))
    if check == "valid":
        _record(run_id, key, acceptance={"state": "accepted", "reason": ""})
        print("criteria-close: accepted — status: accepted")
        return 0
    if check == "unavailable":
        print("criteria-close: step refusal — closure file in default not read; retry")
        return 2
    return None


def _stamp(state, ops: Ops, run_id: str, key: str) -> int:
    """Stamp (§3.2, §7.2a p.4): own commit, merge by own head, verification."""
    e = _entry(run_id, key) or {}
    p = e["proposal"]
    expected = criteria_accept.stamp_text(
        p["text"], merge_oid=e["merge"]["oid"], pr=e["pr"]
    )
    done = _check_and_accept(state, run_id, key, expected, p["base"])
    if done is not None:
        return done
    s = e.get("stamp") or _new_stamp(p["branch"], 1)
    if s["pr"] is not None:
        st, _ = _pr_state(ops, state.repo_slug, s["pr"])
        if st is None:
            print(f"criteria-close: step refusal — stamp-PR #{s['pr']} state not read")
            return 2
        if st in ("MERGED", "CLOSED"):  # merged into default without stamp or closed
            s = _new_stamp(p["branch"], s["n"] + 1)
    if not s["head"]:
        s["head"] = _materialize(state, s["branch"], expected, "accepted")
        _record(run_id, key, stamp=s)
    if s["pr"] is None:
        s["pr"] = _open_pr(
            state,
            ops,
            s["branch"],
            f"criteria-close: {state.ws_id} — stamp accepted",
            f"Acceptance stamp (slice 2a): proposal PR #{e['pr']}, merge "
            f"{e['merge']['oid']}.",
            criteria_accept.LABEL,
        )
        _record(run_id, key, stamp=s)
    if not s["attested"]:
        if ops.review(state.repo, s["pr"]) != 0:
            return 2
        s["attested"] = True
        _record(run_id, key, stamp=s)
    if ops.merge(state.repo, s["pr"], s["head"]) != 0:
        return 2
    done = _check_and_accept(state, run_id, key, expected, p["base"])
    if done is not None:
        return done
    print("criteria-close: stamp in default did not match — retry: a new stamp-PR will be created")
    return 2
```

(`ruff format` will wrap long lines; the meaning does not change.)

- [ ] **Step 4: Adapt and run the whole file**

The only adaptation of an existing test in this task (review round 2
B-M2): `test_new_measurement_closes_stale_pr` counts `create_pr` total; after
2a the second (`traced`) run also creates a stamp-PR. Replace the count with calls without
`-stamp` in the branch name:

```python
    assert len([c for c in ops.calls if c[0] == "create_pr" and "-stamp" not in c[1]]) == 2
```

Other existing tests are not changed; failure outside this — a finding (`Ruling:`).
Note for ledger (not a change): `test_post_check_unpublished_key_publishes_first_result`
after 2a goes through `_pending_acceptance`, not post-check — post-check
for `traced` remains covered only for records without a proposal (before 2a).

Run: `uv run -q --frozen --group governance pytest tests/test_governance_criteria_close.py tests/test_governance_criteria_accept.py tests/test_governance_criteria_graph.py -q -p no:cacheprovider`
Expected: PASS all, including existing `traced` tests that were hitting the stub in Task 5.

- [ ] **Step 5: Commit**

```bash
git add governance/criteria_close.py tests/test_governance_criteria_close.py
git commit -m "criteria_close: stamp — own commit, merge by own head, status: accepted"
```

---

### Task 7: `[x]` gate — stamp provenance and graph by pin

Owner decision 2026-10-02: provenance check — in 2a. The gate verifies
the act linked to this closure (spec §7.2a p.6), not the text.

**Files:**
- Create: `governance/acceptance_provenance.py`, `governance/policy_rule.py`
- Modify: `governance/charter_guard.py` (`plan_item_change_findings` in `repo_findings` — M7-2), `governance/approval_facts.py` (constants, `policy_source`, `policy_accounts` — re-export from `policy_rule`), `governance/closure_gate.py` (`traced` and `not-applicable` branches, `main`: `--repo-slug`, `RealForge`; without `criteria_contract`/`oracle_released`)
- Test: `tests/test_governance_acceptance_provenance.py`, `tests/test_governance_closure_gate.py`, `tests/test_governance_charter_guard.py`

**Interfaces:**
- Consumes: `criteria_accept.stamp_text`, `criteria_graph.build_graph/human_criteria`, `policy_rule.policy_source/policy_accounts`, `frontmatter.split_frontmatter`. **Not** `approval_facts`, `ops.py`, `facts.py`, `criteria_contract`: the entire gate import closure goes under authority-root and is checked by the invariant (Task 7b; review round 6 M6-1 — `approval_facts` at module level pulled `ops.py` and a chain of unprotected modules whose bodies execute in the gate process). Forge — via own `gh` calls, agent account — constant `AGENT_LOGIN`.
- Produces:
  - `governance/policy_rule.py` (depends only on `ssot_env`): `APPROVER_ALLOWLIST_ENV`, `POLICY_SOURCE_FILE`, `policy_source() -> (repo, ref, path)`, `policy_accounts(content) -> frozenset[str] | None`; `approval_facts` re-exports all four (its consumers are unchanged);
  - `acceptance_provenance.Forge` (Protocol): `pr_facts(slug, pr) -> dict | None`, `pr_files(slug, pr) -> list[str] | None`, `default_branch(slug) -> str | None`, `policy_file(repo, sha, path) -> str | None` — None always means "not established";
  - `RealForge` — via `gh` (`pr view --json state,baseRefName,mergeCommit,mergedBy|files`, `repo view --json defaultBranchRef`, `api repos/{repo}/contents/{path}?ref={sha}`, `api repos/{repo}/compare/{sha}...{ref}`);
  - `human_needed(repo: Path, spec_dir: str, bundle_pin: object) -> bool | None` — by graph of nodes at pin;
  - `stamp_findings(repo: Path, spec_dir: str, text: str, *, slug: str | None, forge: Forge | None, agent: str = AGENT_LOGIN) -> list[str]` — empty = stamp proved;
  - `closure_gate.gate_findings(repo, *, slug=None, forge=None)` — `oracle_released` parameter and `oracle_released()` function removed (M6-2).

- [ ] **Step 1: Write the failing tests** — `tests/test_governance_acceptance_provenance.py`

```python
"""[x] gate: stamp provenance (spec §7.2a p.6, owner decision 2026-10-02)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from governance import acceptance_provenance as ap
from governance import approval_facts as af
from governance import criteria_accept as ca

SPEC = "workstreams/ws/spec"
REL = f"{SPEC}/90-acceptance-closure.md"
REQ = "#### FR-01: A\n**Priority**: Must\n"
BEH_TEST = (
    "#### BEH-01: a\n`traces: [FR-01]`\n"
    "- **checked_by**: `status: planned` `kind: unit` `owner: qa`\n"
)
BEH_HUMAN = BEH_TEST + (
    "#### BEH-02: b\n`traces: [FR-01]`\n"
    "- **checked_by**: `status: planned` `kind: manual` `owner: qa`\n"
)
ACC_TEST = "#### AC-01: a · verification: test\ntraces: [FR-01]\nscenarios: [BEH-01]\n"
ACC_HUMAN = ACC_TEST + (
    "#### AC-02: b · verification: manual\ntraces: [FR-01]\nscenarios: [BEH-02]\n"
)
SHA = "a" * 40


def _git(repo, *args):
    return subprocess.run(
        [
            "git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t",
            "-c", "core.autocrlf=false", *args,
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _source():
    repo, _ref, path = af.policy_source()
    return f"github:{repo}@{SHA}:{path}"


class FakeForge:
    def __init__(self, merge, login, files=None, default="master", base="master"):
        self.facts = {
            "state": "MERGED",
            "baseRefName": base,
            "mergeCommit": {"oid": merge},
            "mergedBy": {"login": login},
        }
        self.files = files if files is not None else [REL]
        self.default = default
        self.down = False
        self.on_ref = True

    def pr_facts(self, slug, pr):
        return None if self.down else dict(self.facts)

    def pr_files(self, slug, pr):
        return None if self.down else list(self.files)

    def default_branch(self, slug):
        return None if self.down else self.default

    def policy_file(self, repo, sha, path):
        if self.down or sha != SHA or repo != af.policy_source()[0]:
            return None
        return f"{af.APPROVER_ALLOWLIST_ENV}=owner-human\n"

    def policy_on_ref(self, repo, sha, ref):
        return None if self.down else self.on_ref


def _signed(tmp_path, human=True, source=None):
    """Repo: bundle at pin → proposal (merge) → stamp. → (repo, merge, stamp)."""
    repo = tmp_path / "r"
    subprocess.run(["git", "init", "-q", "-b", "master", str(repo)], check=True)
    spec = repo / SPEC
    spec.mkdir(parents=True)
    (spec / "10-requirements.md").write_text(REQ)
    (spec / "15-behaviour-spec.md").write_text(BEH_HUMAN if human else BEH_TEST)
    (spec / "25-acceptance.md").write_text(ACC_HUMAN if human else ACC_TEST)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "bundle")
    pin = _git(repo, "rev-parse", "HEAD")
    closure = f"---\nclosure: traced\nbundle_pin: {pin}\n---\nbody\n"
    proposal = ca.proposal_text(closure, source or _source())
    (repo / REL).write_text(proposal)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "proposal")
    merge = _git(repo, "rev-parse", "HEAD")
    stamp = ca.stamp_text(proposal, merge_oid=merge, pr=7)
    (repo / REL).write_text(stamp)
    _git(repo, "commit", "-qam", "stamp")
    return repo, merge, stamp


def _check(repo, text, forge, slug="o/r"):
    return ap.stamp_findings(repo, SPEC, text, slug=slug, forge=forge)


def test_human_signed_stamp_is_green(tmp_path):
    repo, merge, stamp = _signed(tmp_path)
    assert _check(repo, stamp, FakeForge(merge, "owner-human")) == []


def test_test_only_agent_merge_is_green(tmp_path):
    repo, merge, stamp = _signed(tmp_path, human=False)
    assert _check(repo, stamp, FakeForge(merge, "ai-prosto")) == []


def test_agent_merge_with_human_criterion_is_red(tmp_path):
    repo, merge, stamp = _signed(tmp_path)
    assert _check(repo, stamp, FakeForge(merge, "ai-prosto"))


def test_outsider_merge_is_red(tmp_path):
    repo, merge, stamp = _signed(tmp_path, human=False)
    assert _check(repo, stamp, FakeForge(merge, "stranger"))


def test_fabricated_stamp_is_red(tmp_path):
    """Fabricated stamp: accepted_merge points not to the proposal."""
    repo, merge, stamp = _signed(tmp_path)
    pin = _git(repo, "rev-parse", "HEAD~2")
    fake = stamp.replace(merge, pin)
    assert _check(repo, fake, FakeForge(pin, "owner-human"))


def test_foreign_pr_is_red(tmp_path):
    """Reference to a foreign proposal: PR merged by human, but modifies a different file
    or its merge-commit is not accepted_merge."""
    repo, merge, stamp = _signed(tmp_path)
    assert _check(repo, stamp, FakeForge(merge, "owner-human", files=["other.md"]))
    assert _check(repo, stamp, FakeForge("b" * 40, "owner-human"))


def test_edited_after_signature_is_red(tmp_path):
    repo, merge, stamp = _signed(tmp_path)
    assert _check(repo, stamp.replace("body", "other body"), FakeForge(merge, "owner-human"))


def test_pr_into_other_branch_or_not_merged_is_red(tmp_path):
    repo, merge, stamp = _signed(tmp_path)
    assert _check(repo, stamp, FakeForge(merge, "owner-human", base="dev"))
    forge = FakeForge(merge, "owner-human")
    forge.facts["state"] = "CLOSED"
    assert _check(repo, stamp, forge)


def test_unavailable_forge_is_red(tmp_path):
    repo, merge, stamp = _signed(tmp_path)
    forge = FakeForge(merge, "owner-human")
    forge.down = True
    assert _check(repo, stamp, forge)
    assert _check(repo, stamp, None)
    assert _check(repo, stamp, FakeForge(merge, "owner-human"), slug=None)


def test_untrusted_policy_source_is_red(tmp_path):
    """Review round 4 R4-m2: foreign source — in the PROPOSAL itself (stamp is honest)."""
    evil = f"github:evil/policy@{SHA}:policy/approvers.env"
    repo, merge, stamp = _signed(tmp_path, source=evil)
    assert _check(repo, stamp, FakeForge(merge, "owner-human"))


def test_policy_sha_off_ref_is_red(tmp_path):
    """R4-m1: policy SHA not in APPROVAL_POLICY_REF history (branch, fork)."""
    repo, merge, stamp = _signed(tmp_path)
    forge = FakeForge(merge, "owner-human")
    forge.on_ref = False
    assert _check(repo, stamp, forge)


def _add_manual_ac(repo):
    spec = repo / SPEC
    (spec / "15-behaviour-spec.md").write_text(BEH_HUMAN)
    (spec / "25-acceptance.md").write_text(ACC_HUMAN)
    _git(repo, "commit", "-qam", "manual AC")


def test_stale_test_only_stamp_after_manual_ac_is_red(tmp_path):
    """Review round 4 R4-B1: test-only version stamp, then manual AC added to bundle
    — stamp not for current bundle."""
    repo, merge, stamp = _signed(tmp_path, human=False)
    _add_manual_ac(repo)
    assert _check(repo, stamp, FakeForge(merge, "ai-prosto"))


def test_old_test_only_pin_in_new_proposal_is_red(tmp_path):
    """R4-B1, attack: bundle already has manual AC, agent writes proposal with old
    test-only pin and merges it itself."""
    repo, _merge, _stamp = _signed(tmp_path, human=False)
    old_pin = _git(repo, "rev-parse", "HEAD~2")
    _add_manual_ac(repo)
    closure = f"---\nclosure: traced\nbundle_pin: {old_pin}\n---\nbody\n"
    proposal = ca.proposal_text(closure, _source())
    (repo / REL).write_text(proposal)
    _git(repo, "commit", "-qam", "proposal with old pin")
    merge = _git(repo, "rev-parse", "HEAD")
    stamp = ca.stamp_text(proposal, merge_oid=merge, pr=8)
    (repo / REL).write_text(stamp)
    _git(repo, "commit", "-qam", "stamp")
    assert _check(repo, stamp, FakeForge(merge, "ai-prosto"))
    assert ap.pin_current(repo, SPEC, old_pin) is False


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ('{"status": "ahead"}', True),
        ('{"status": "identical"}', True),
        ('{"status": "behind"}', False),
        ('{"status": "diverged"}', False),
        ('{"status": "weird"}', None),
        ("not json", None),
        (None, None),
    ],
)
def test_real_forge_policy_on_ref_semantics(monkeypatch, payload, expected):
    """R5-M1: sha...ref — `ahead`/`identical` mean 'sha is in history of ref'."""
    monkeypatch.setattr(ap, "_gh", lambda *a: payload)
    assert ap.RealForge().policy_on_ref("o/p", SHA, "main") is expected


def test_real_forge_policy_file_decodes_base64(monkeypatch):
    import base64 as b64

    body = b64.b64encode(f"{af.APPROVER_ALLOWLIST_ENV}=x\n".encode()).decode()
    monkeypatch.setattr(
        ap, "_gh", lambda *a: f'{{"encoding": "base64", "content": "{body}"}}'
    )
    expected = f"{af.APPROVER_ALLOWLIST_ENV}=x\n"
    assert ap.RealForge().policy_file("o/p", SHA, "p") == expected
    monkeypatch.setattr(ap, "_gh", lambda *a: None)
    assert ap.RealForge().policy_file("o/p", SHA, "p") is None


def test_crlf_nodes_are_current(tmp_path):
    """Review round 6 m6-2: CRLF node — not a false 'not current bundle'."""
    repo, _merge, _stamp = _signed(tmp_path)
    node = repo / SPEC / "10-requirements.md"
    node.write_bytes(REQ.replace("\n", "\r\n").encode())
    _git(repo, "commit", "-qam", "crlf")
    assert ap.pin_current(repo, SPEC, _git(repo, "rev-parse", "HEAD")) is True


def test_non_sha_refs_never_reach_git(tmp_path):
    """R4-m5: reference from file — SHA only (not a git option)."""
    repo, merge, stamp = _signed(tmp_path)
    assert _check(repo, stamp.replace(merge, "--output=x"), FakeForge(merge, "owner-human"))
    assert ap.human_needed(repo, SPEC, "--output=x") is None
    assert ap.pin_current(repo, SPEC, "--output=x") is None


@pytest.mark.parametrize(("human", "need"), [(True, True), (False, False)])
def test_human_needed_by_graph_at_pin(tmp_path, human, need):
    repo, _merge, _stamp = _signed(tmp_path, human=human)
    pin = _git(repo, "rev-parse", "HEAD~2")
    assert ap.human_needed(repo, SPEC, pin) is need
    assert ap.human_needed(repo, SPEC, "f" * 40) is None
    assert ap.human_needed(repo, SPEC, None) is None


def test_policy_accounts():
    key = af.APPROVER_ALLOWLIST_ENV
    assert af.policy_accounts(f"{key}=a, b\n") == frozenset({"a", "b"})
    assert af.policy_accounts("") is None
    assert af.policy_accounts(f"{key}= , \n") is None
    assert af.policy_accounts(f"{key}=a\n{key}=b\n") is None
```

In `tests/test_governance_closure_gate.py` — `test_done_forms_match_plan_fields`
rewrite to compare with canonical parsing (M8-5):

```python
@pytest.mark.parametrize(
    "line",
    [
        "- [X] item @id:oracle",
        "* [x] item @id:oracle",
        "-  [x] two spaces @id:oracle",
        "-\t[x] tab @id:oracle",
        "- [x] cf. `@id:other` @id:oracle",
        "- [x] item @id:other @id:oracle",
    ],
)
def test_done_forms_match_plan_fields(tmp_path, line):
    """M8-5: gate sees `[x]` exactly where `plan_fields` does — closed."""
    from plan_fields.parser import parse_todo

    repo = make(tmp_path, done=True, closure=None)
    (repo / "TODO.md").write_text(line + "\n")
    closed = {
        n["id"]
        for n in parse_todo(line + "\n", repo="repo")["nodes"]
        if n["declared_status"] == "closed"
    }
    assert g._closed_ids(repo) == closed
    errors, _ = g.gate_findings(repo)
    assert bool(errors) is ("oracle" in closed)
```

Then — remove `oracle_released` (M6-2):
delete `test_oracle_released_false_when_min_version_pending`,
`…_true_when_min_version_numeric`, `…_false_when_not_vendored`,
`test_na_spec_runner_version_not_flagged_while_oracle_pending` and helper
`vendor` if it is no longer used; in all `gate_findings` calls remove the
`oracle_released=` argument; `test_gate_table` — without the `oracle_released`
column, rows: no file → red; `blocked` → red; `traced` + `human_pending: 0` →
red (graph not read); n/a `schema-1` → red; `NA_SR` → red;
`test_na_spec_runner_version_flagged_once_oracle_released` rename to
`test_na_spec_runner_version_always_red` and clean the body from
`vendor`/`contract_dir` (`gate_findings` call via `make(..., closure=NA_SR)`);
delete the `vendor` helper and no longer needed `hashlib`/`json` imports;
`test_na_version_names_version_and_host_in_error_and_warning` — only
error (one call); `test_gate_reads_a_real_rendered_closure` — expect
`errors` non-empty (n/a `spec-runner-version`); `test_language_is_green_with_visible_warning`
— with patch `pin_current → True`, `human_needed → False`. New:

```python
@pytest.mark.parametrize(
    ("current", "need", "red"),
    [(True, False, False), (True, True, True), (True, None, True), (False, None, True), (None, None, True)],
)
def test_language_na_checks_graph(tmp_path, monkeypatch, current, need, red):
    monkeypatch.setattr(g.acceptance_provenance, "pin_current", lambda *a: current)
    monkeypatch.setattr(g.acceptance_provenance, "human_needed", lambda *a: need)
    na = "closure: not-applicable\nnot_applicable_reason: language\nbundle_pin: p"
    errors, _ = g.gate_findings(make(tmp_path, done=True, closure=na))
    assert bool(errors) is red


@pytest.mark.parametrize("reason", ["foo", "null", "''"])
def test_unknown_na_reason_is_red(tmp_path, reason):
    na = f"closure: not-applicable\nnot_applicable_reason: {reason}"
    errors, _ = g.gate_findings(make(tmp_path, done=True, closure=na))
    assert errors
```

Then — rule without `status` is now by graph
(in `make` there is no git repo → graph not read → **red**: “unread graph does not
mean 'no human criteria'”). Replace table row `test_gate_table`
`(“closure: traced\nhuman_pending: 0”, False, False)` with
`(“closure: traced\nhuman_pending: 0”, False, True)`; replace `test_warnings_visible_for_human_pending`
with `test_slice1_closure_without_graph_is_red` (expected: error
“bundle graph at pin not read”). Add:

```python
def test_slice1_test_only_closure_green_with_warning_by_graph(tmp_path, monkeypatch):
    monkeypatch.setattr(g.acceptance_provenance, "pin_current", lambda *a: True)
    monkeypatch.setattr(g.acceptance_provenance, "human_needed", lambda *a: False)
    errors, warns = g.gate_findings(
        make(tmp_path, done=True, closure="closure: traced\nbundle_pin: p"),
    )
    assert errors == [] and any("without stamp" in w for w in warns)


def test_slice1_closure_with_human_criteria_by_graph_is_red(tmp_path, monkeypatch):
    monkeypatch.setattr(g.acceptance_provenance, "pin_current", lambda *a: True)
    monkeypatch.setattr(g.acceptance_provenance, "human_needed", lambda *a: True)
    errors, _ = g.gate_findings(
        make(tmp_path, done=True, closure="closure: traced\nhuman_pending: 0"),
    )
    assert any("human signature not obtained" in e for e in errors)


def test_slice1_closure_for_stale_bundle_is_red(tmp_path, monkeypatch):
    """R4-B1 in old format: pin not on current bundle — red."""
    monkeypatch.setattr(g.acceptance_provenance, "pin_current", lambda *a: False)
    errors, _ = g.gate_findings(
        make(tmp_path, done=True, closure="closure: traced\nbundle_pin: p"),
    )
    assert any("not for current bundle" in e for e in errors)


@pytest.mark.parametrize(
    ("closure", "red"),
    [
        ("closure: traced\nstatus: proposed", True),
        ("closure: traced\nstatus: weird", True),
    ],
)
def test_traced_non_accepted_status_is_red(tmp_path, closure, red):
    errors, _ = g.gate_findings(
        make(tmp_path, done=True, closure=closure)
    )
    assert bool(errors) is red


def test_accepted_delegates_to_provenance(tmp_path, monkeypatch):
    seen = {}

    def fake(repo, spec_dir, text, *, slug, forge, **kw):
        seen.update(spec_dir=spec_dir, slug=slug, forge=forge)
        return ["no act"]

    monkeypatch.setattr(g.acceptance_provenance, "stamp_findings", fake)
    errors, _ = g.gate_findings(
        make(tmp_path, done=True, closure="closure: traced\nstatus: accepted"),
        slug="o/r",
        forge="F",
    )
    assert any("no act" in e for e in errors)
    assert seen == {"spec_dir": "workstreams/ws-a/spec", "slug": "o/r", "forge": "F"}
```

In `tests/test_governance_charter_guard.py` (M7-2: `plan_item` rebinding
removed the gate from the item):

```python
def test_plan_item_change_on_schema2_is_finding():
    base = cg.Charter(2, "ENC", "todo://alpha/x")
    assert cg.plan_item_change_findings("ws", base, cg.Charter(2, "ENC", "todo://alpha/y"))
    assert cg.plan_item_change_findings("ws", base, base) == []
    assert cg.plan_item_change_findings("ws", None, base) == []  # new charter
    assert cg.plan_item_change_findings("ws", cg.Charter(1, None, None), base) == []
```

(Module imported in this file as `cg` — verify against existing import.)

- [ ] **Step 2: Run to verify fail**

Run: `uv run -q --frozen --group governance pytest tests/test_governance_acceptance_provenance.py tests/test_governance_closure_gate.py tests/test_governance_charter_guard.py -q -p no:cacheprovider`
Expected: FAIL — no module `acceptance_provenance`, no `policy_accounts`, no `plan_item_change_findings`; gate without `status` still using `human_pending`.

- [ ] **Step 3: Implement**

`governance/policy_rule.py` (new; under authority-root, imports only `ssot_env`):

```python
"""policy_rule — source and accounts of signature policy (gate [x] rule).

Extracted from `approval_facts` (review round 6 M6-1): that module at module level
imports `ops`/`facts`, and the gate reading policy through it would execute
unprotected code. Here — only what decides trust: source coordinates
from SSOT under authority-root and account parsing.
"""

from __future__ import annotations

from pathlib import Path

from governance import ssot_env

#: Policy key in `policy/approvers.env` and env var name whose presence is
#: a refusal (approval-policy S7). Same name in two places — intentional.
APPROVER_ALLOWLIST_ENV = "AUTHORIZED_APPROVER_ACCOUNTS"

#: Policy source coordinates — SSOT under authority-root (S8).
POLICY_SOURCE_FILE = (
    Path(__file__).resolve().parent.parent
    / "contracts"
    / "approval-policy-source"
    / "v1"
    / "source.env"
)


def policy_source() -> tuple[str, str, str]:
    """(repo, ref, path) from SSOT under authority-root; RuntimeError on broken file."""
    what = "SSOT signature policy source"
    return (
        ssot_env.read_key(POLICY_SOURCE_FILE, "APPROVAL_POLICY_REPO", what),
        ssot_env.read_key(POLICY_SOURCE_FILE, "APPROVAL_POLICY_REF", what),
        ssot_env.read_key(POLICY_SOURCE_FILE, "APPROVAL_POLICY_PATH", what),
    )


def policy_accounts(content: str) -> frozenset[str] | None:
    """Policy accounts from `approvers.env` (same rule as `policy_snapshot`):
    no key, duplicate, or no logins — None."""
    lines = ssot_env.definition_lines(content, APPROVER_ALLOWLIST_ENV)
    if len(lines) != 1 or not lines[0]:
        return None
    accounts = frozenset(p.strip() for p in lines[0].split(",") if p.strip())
    return accounts or None
```

`governance/approval_facts.py`: replace definitions of `APPROVER_ALLOWLIST_ENV`,
`POLICY_SOURCE_FILE` and `policy_source` with a re-export (move their comments
to `policy_rule`):

```python
from governance.policy_rule import (  # noqa: F401 — re-export for consumers
    APPROVER_ALLOWLIST_ENV,
    POLICY_SOURCE_FILE,
    policy_accounts,
    policy_source,
)
```

Consumers of `approval_facts.policy_source`/`APPROVER_ALLOWLIST_ENV`
(`criteria_close`, `approve_node`, tests) are unchanged. Tests that patch
`approval_facts.policy_source` via `monkeypatch.setattr` continue to work
for code reading it through `approval_facts` (including `policy_snapshot`).

`governance/acceptance_provenance.py`:

```python
"""acceptance_provenance — stamp provenance for the [x] gate (spec §7.2a p.6).

Green only when the act linked to THIS closure is established:
stamp = signed proposal (in accepted_merge) with permitted changes;
PR accepted_pr of this repo is merged into default, its merge-commit = accepted_merge,
modifies exactly this file; policy — from trusted source by proposal pin;
human needed — by graph at bundle_pin; signatory
of proposal — human from snapshot (or, test-only, agent). Any
unestablished fact — finding (red).
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
from pathlib import Path
from typing import Protocol

from governance import criteria_accept, criteria_graph, policy_rule
from governance.frontmatter import split_frontmatter

#: Agent account. Here, not from `ops.py`: this module and everything that decides the
#: gate rule is under authority-root (owner decision 2026-10-02); `ops.py` is not
#: there, and its constant could be weakened by an agent PR.
AGENT_LOGIN = "ai-prosto"

CLOSURE_NAME = "90-acceptance-closure.md"
_NODES = ("10-requirements.md", "15-behaviour-spec.md", "25-acceptance.md")
_SOURCE = re.compile(r"^github:(?P<repo>[^@]+)@(?P<sha>[0-9a-f]{40}):(?P<path>.+)$")
_SHA = re.compile(r"^[0-9a-f]{40}$")  # references from file — SHA only, not git options


class Forge(Protocol):
    """Forge facts for the gate; None — not established."""

    def pr_facts(self, slug: str, pr: int) -> dict | None: ...

    def pr_files(self, slug: str, pr: int) -> list[str] | None: ...

    def default_branch(self, slug: str) -> str | None: ...

    def policy_file(self, repo: str, sha: str, path: str) -> str | None: ...

    def policy_on_ref(self, repo: str, sha: str, ref: str) -> bool | None: ...


def _gh(*args: str) -> str | None:
    try:
        done = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    except OSError:
        return None
    return done.stdout if done.returncode == 0 else None


def _gh_json(*args: str) -> object | None:
    out = _gh(*args)
    try:
        return json.loads(out) if out is not None else None
    except json.JSONDecodeError:
        return None


class RealForge:
    """Forge via `gh` (in CI — `GH_TOKEN`); any failure — None. Own
    calls, not `ops.py`: gate rule dependencies are under authority-root."""

    def pr_facts(self, slug: str, pr: int) -> dict | None:
        v = _gh_json(
            "pr", "view", str(pr), "-R", slug,
            "--json", "state,baseRefName,mergeCommit,mergedBy",
        )
        return v if isinstance(v, dict) else None

    def pr_files(self, slug: str, pr: int) -> list[str] | None:
        v = _gh_json("pr", "view", str(pr), "-R", slug, "--json", "files")
        files = v.get("files") if isinstance(v, dict) else None
        if not isinstance(files, list):
            return None
        paths = [f.get("path") for f in files if isinstance(f, dict)]
        return paths if all(isinstance(p, str) for p in paths) else None

    def default_branch(self, slug: str) -> str | None:
        v = _gh_json("repo", "view", slug, "--json", "defaultBranchRef")
        ref = v.get("defaultBranchRef") if isinstance(v, dict) else None
        name = ref.get("name") if isinstance(ref, dict) else None
        return name if isinstance(name, str) and name else None

    def policy_file(self, repo: str, sha: str, path: str) -> str | None:
        v = _gh_json("api", f"repos/{repo}/contents/{path}?ref={sha}")
        if not isinstance(v, dict) or v.get("encoding") != "base64":
            return None
        try:
            return base64.b64decode(str(v.get("content", ""))).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return None

    def policy_on_ref(self, repo: str, sha: str, ref: str) -> bool | None:
        """Policy SHA is in history of `ref`. GitHub compare `BASE...HEAD` gives
        status of HEAD relative to BASE: with BASE=sha, HEAD=ref 'sha is an ancestor of
        ref' ⇔ `ahead`/`identical` (review round 5 R5-M1: was reversed)."""
        v = _gh_json("api", f"repos/{repo}/compare/{sha}...{ref}?per_page=1")
        status = v.get("status") if isinstance(v, dict) else None
        if status in ("ahead", "identical"):
            return True
        if status in ("behind", "diverged"):
            return False
        return None


def _show(repo: Path, ref: str, path: str) -> str | None:
    try:
        # text=True — universal newlines, like `read_text` in `pin_current`
        # (review round 6 m6-2: otherwise CRLF node gave false red)
        done = subprocess.run(
            ["git", "-C", str(repo), "show", f"{ref}:{path}"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    except UnicodeDecodeError:  # R5 m-c: finding, not traceback
        return None
    return done.stdout if done.returncode == 0 else None


def pin_current(repo: Path, spec_dir: str, bundle_pin: object) -> bool | None:
    """Nodes at pin = nodes at the checked revision (gate working tree).

    Pin is written by the file author (for test-only — agent): without this check an old
    test-only pin or stale stamp would hide manual criteria of the current
    bundle (review round 4 R4-B1). None — not read."""
    if not isinstance(bundle_pin, str) or not _SHA.match(bundle_pin):
        return None
    for n in _NODES:
        at_pin = _show(repo, bundle_pin, f"{spec_dir}/{n}")
        here = repo / spec_dir / n
        if at_pin is None or not here.is_file():
            return None
        try:
            current = here.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return None
        if at_pin != current:
            return False
    return True


def human_needed(repo: Path, spec_dir: str, bundle_pin: object) -> bool | None:
    """Whether a human is needed — from graph of nodes at pin (§7.2a p.1); None — not read."""
    if not isinstance(bundle_pin, str) or not _SHA.match(bundle_pin):
        return None
    texts = [_show(repo, bundle_pin, f"{spec_dir}/{n}") for n in _NODES]
    if any(t is None for t in texts):
        return None
    req, beh, acc = (t or "" for t in texts)
    return criteria_graph.human_criteria(criteria_graph.build_graph(req, beh, acc)) > 0


def _trusted_accounts(source: object, forge: Forge) -> frozenset[str] | None:
    """Policy accounts at proposal pin — from SSOT source only."""
    m = _SOURCE.match(source) if isinstance(source, str) else None
    if m is None:
        return None
    try:
        repo, _ref, path = policy_rule.policy_source()
    except RuntimeError:
        return None
    if (m["repo"], m["path"]) != (repo, path):
        return None
    if forge.policy_on_ref(repo, m["sha"], _ref) is not True:
        return None
    content = forge.policy_file(repo, m["sha"], path)
    return policy_rule.policy_accounts(content) if content is not None else None


def stamp_findings(
    repo: Path,
    spec_dir: str,
    text: str,
    *,
    slug: str | None,
    forge: Forge | None,
    agent: str = AGENT_LOGIN,
) -> list[str]:
    """Empty — stamp proved by act linked to this closure.

    `agent` — agent account constant (`AGENT_LOGIN`); `criteria_close`
    predicate takes it from profile (`ops.agent_login()`). They can only
    diverge to a false red, not green (review round 4 R4-m7)."""
    rel = f"{spec_dir}/{CLOSURE_NAME}"
    try:
        meta, _ = split_frontmatter(text)
    except ValueError:
        return ["stamp frontmatter cannot be parsed"]
    merge, pr = meta.get("accepted_merge"), meta.get("accepted_pr")
    if not isinstance(merge, str) or not _SHA.match(merge) or not isinstance(pr, int):
        return ["stamp without accepted_merge (SHA) / accepted_pr"]
    proposal = _show(repo, merge, rel)
    if proposal is None:
        return [f"proposal at {merge[:12]} not read (git history?)"]
    try:
        expected = criteria_accept.stamp_text(proposal, merge_oid=merge, pr=pr)
    except ValueError:
        return [f"at {merge[:12]} not a proposal (status ≠ proposed)"]
    if expected != text:
        return ["stamp ≠ signed proposal (edited after signing?)"]
    if slug is None or forge is None:
        return ["forge/repository not established — provenance cannot be checked"]
    facts = forge.pr_facts(slug, pr)
    files = forge.pr_files(slug, pr)
    default = forge.default_branch(slug)
    if facts is None or files is None or default is None:
        return [f"PR #{pr} facts not obtained"]
    commit = facts.get("mergeCommit")
    oid = commit.get("oid") if isinstance(commit, dict) else None
    out = [
        why
        for bad, why in (
            (facts.get("state") != "MERGED", f"PR #{pr} not merged"),
            (facts.get("baseRefName") != default, f"PR #{pr} not merged into {default}"),
            (oid != merge, f"accepted_merge ≠ merge-commit of PR #{pr}"),
            (files != [rel], f"PR #{pr} modifies not only {rel}: {files}"),
        )
        if bad
    ]
    if out:
        return out
    pmeta, _ = split_frontmatter(proposal)
    current = pin_current(repo, spec_dir, pmeta.get("bundle_pin"))
    if current is None:
        return ["bundle nodes at proposal pin not read"]
    if not current:
        return ["stamp not for current bundle: nodes at pin ≠ nodes at revision"]
    accounts = _trusted_accounts(pmeta.get("policy_source"), forge)
    if accounts is None:
        return ["policy at proposal pin not read from trusted source"]
    need = human_needed(repo, spec_dir, pmeta.get("bundle_pin"))
    if need is None:
        return ["bundle graph at pin not read"]
    by = facts.get("mergedBy")
    login = by.get("login") if isinstance(by, dict) else None
    if not isinstance(login, str) or not login:
        return [f"signatory of PR #{pr} not established"]
    if need and (login == agent or login not in accounts):
        return [f"PR #{pr} merged by {login} — not a human from the policy snapshot"]
    if not need and login != agent and login not in accounts:
        return [f"PR #{pr} merged by {login} — neither agent nor snapshot account"]
    return []
```

`governance/charter_guard.py`, next to `code_change_findings` (same contract):

```python
def plan_item_change_findings(ws_id: str, base: Charter | None, head: Charter) -> list[str]:
    """`plan_item` of schema 2 charter is immutable against base, like `code`
    (review round 7 M7-2): rebinding removed the [x] gate from the item the
    bundle exists for — `[x]` without a signature in a single agent PR."""
    if base is None or base.schema != 2 or head.schema != 2:
        return []
    if base.plan_item == head.plan_item:
        return []
    return [
        f"{ws_id}: plan_item of schema 2 is immutable ({base.plan_item} → "
        f"{head.plan_item}); new item — new workstream"
    ]
```

In `repo_findings` — next to the `code_change_findings` call for the same pair
(base, head) — add `plan_item_change_findings` in the same way.

`governance/closure_gate.py`: imports `os`, `subprocess`; `from governance import charter_guard, criteria_contract` → `from governance import acceptance_provenance, charter_guard` (gate no longer needs `criteria_contract` — M6-2); delete the `oracle_released()` function. Signature
`gate_findings(repo: Path, *, slug: str | None = None, forge: acceptance_provenance.Forge | None = None)`.

`[x]` — by ecosystem canonical parsing (review round 8 M8-5: regexp
`_DONE` was skipping lines that `plan_fields` considers closed — two
spaces, tab, second `@id`). Delete `_DONE`; import `from plan_fields.parser import parse_todo` — to module header
(with other imports, ruff I001), function — at module level before
`gate_findings`:

```python
from plan_fields.parser import parse_todo


def _closed_ids(repo: Path) -> set[str]:
    """Closed TODO.md items — parsed the same way as dispatcher/fleet graph
    (`declared_status: closed`), not with own regex."""
    todo = repo / "TODO.md"
    if not todo.exists():
        return set()
    doc = parse_todo(todo.read_text(encoding="utf-8"), repo=repo.name)
    return {
        n["id"] for n in doc.get("nodes", []) if n.get("declared_status") == "closed"
    }
```

and `done = _closed_ids(repo)` instead of `set(_DONE.findall(...))`.

Replace the `elif state == "not-applicable":` branch (M6-2: "not applicable" — path
to `[x]` without signature, so the dictionary is closed and the graph is checked the same way):

```python
        elif state == "not-applicable":
            reason = meta.get("not_applicable_reason")
            where = f"spec-runner {meta.get('spec_runner_version')} on {meta.get('host')}"
            spec_dir = charter_path.parent.relative_to(repo).as_posix()
            if reason == "spec-runner-version":
                # oracle released with spec-runner v4.5.0 — always re-run
                errors.append(
                    f"{ws}: not-applicable spec-runner-version ({where}) — re-run "
                    "closure on a machine with spec-runner ≥ min"
                )
            elif reason == "schema-1":
                errors.append(
                    f"{ws}: schema 2 charter but closure is schema-1: re-run closure"
                )
            elif reason == "language":
                pin = meta.get("bundle_pin")
                current = acceptance_provenance.pin_current(repo, spec_dir, pin)
                need = (
                    acceptance_provenance.human_needed(repo, spec_dir, pin)
                    if current
                    else None
                )
                if current is False:
                    errors.append(f"{ws}: closure not for current bundle")
                elif need is None:
                    errors.append(f"{ws}: bundle graph at pin not read")
                elif need:
                    errors.append(
                        f"@id:{m.group(2)} [x], but {ws} has human criteria, "
                        "and oracle is not applicable (language) — signature path for n/a in 2b"
                    )
                else:
                    warns.append(f"{ws}: oracle not applicable (language)")
            else:
                errors.append(
                    f"{ws}: not_applicable_reason {reason!r} outside dictionary "
                    "language|schema-1|spec-runner-version"
                )
```
Replace the `elif state == "traced":` branch:

```python
        elif state == "traced":
            status = meta.get("status")
            spec_dir = charter_path.parent.relative_to(repo).as_posix()
            if status == "accepted":
                errors += [
                    f"{ws}: {why}"
                    for why in acceptance_provenance.stamp_findings(
                        repo,
                        spec_dir,
                        closure_path.read_text(),
                        slug=slug,
                        forge=forge,
                    )
                ]
            elif status is not None:
                errors.append(
                    f"@id:{m.group(2)} [x], but acceptance of {ws} not complete "
                    f"(status: {status!r} — no accepted stamp)"
                )
            else:
                pin = meta.get("bundle_pin")
                current = acceptance_provenance.pin_current(repo, spec_dir, pin)
                need = (
                    acceptance_provenance.human_needed(repo, spec_dir, pin)
                    if current
                    else None
                )
                if current is False:
                    errors.append(f"{ws}: closure not for current bundle (nodes at pin ≠ revision)")
                elif need is None:
                    errors.append(f"{ws}: bundle graph at pin not read — slice 1 closure without stamp")
                elif need:
                    errors.append(
                        f"@id:{m.group(2)} [x], but {ws} has human criteria — "
                        "human signature not obtained (slice 1 closure without stamp)"
                    )
                else:
                    warns.append(f"{ws}: slice 1 closure without stamp (test-only criteria)")
```

`main`: argument `--repo-slug` (default — `GITHUB_REPOSITORY`, then `owner/name` from `git remote get-url origin`, then None) and `forge=acceptance_provenance.RealForge()`:

```python
def _origin_slug(repo: Path) -> str | None:
    done = subprocess.run(
        ["git", "-C", str(repo), "remote", "get-url", "origin"],
        capture_output=True,
        text=True,
        check=False,
    )
    m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$", done.stdout.strip())
    return m.group(1) if done.returncode == 0 and m else None
```

```python
    parser.add_argument("--repo-slug")
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    slug = args.repo_slug or os.environ.get("GITHUB_REPOSITORY") or _origin_slug(repo)
    errors, warns = gate_findings(
        repo, slug=slug, forge=acceptance_provenance.RealForge()
    )
```

Module docstring: "From 2a `traced` is green only with a stamp proved by an act
(`acceptance_provenance`, spec §7.2a p.6); a slice 1 file without `status` —
green with a warning only when the graph at pin has no human criteria.
Requires git history and forge reading (in CI — Task 9)."

- [ ] **Step 4: Run tests** — command from Step 2. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add governance/acceptance_provenance.py governance/policy_rule.py governance/approval_facts.py governance/charter_guard.py governance/closure_gate.py tests/test_governance_acceptance_provenance.py tests/test_governance_closure_gate.py tests/test_governance_charter_guard.py
git commit -m "closure_gate: stamp provenance — act linked to closure (slice 2a)"
```

---

### Task 7b: authority-root — gate and modules defining its rule

Owner decision 2026-10-02: the gate enforces the requirement for human
signature, so changes to its rules are merged by a human; along with it — modules
through which the rule could be weakened.

**Files:**
- Modify: `contracts/authority-root/v1/paths.env` (prefixes + justification paragraph)
- Modify: `tests/test_governance_authority_root.py` (named list with a comment per line; import closure invariant)

| module | what it decides in the gate rule |
|---|---|
| `governance/closure_gate.py` | which `[x]` items are checked and how |
| `governance/acceptance_provenance.py` | stamp provenance, pin is current bundle, signatory |
| `governance/criteria_accept.py` | which fields the stamp may change (`stamp_text`) |
| `governance/criteria_graph.py` | whether a human is needed (`human_criteria`, `build_graph`) |
| `governance/acceptance_guard.py` | requirement priorities → what is Won't and falls out of the count |
| `governance/frontmatter.py` | parsing/serialization on which the "stamp = proposal" comparison depends |
| `governance/charter_guard.py` | which charters and plan items the gate sees |
| `governance/policy_rule.py` | policy source and signatory accounts (extracted from `approval_facts`) |
| `governance/ssot_env.py` | SSOT and policy file parser |
| `governance/__init__.py` | executed on any `governance.*` import |
| `governance/__pycache__/` | bytecode cache: unchecked-hash `.pyc` would substitute a module without modifying `.py` (M8-1) |

Prefixes in `paths.env` — **module name without `.py`** (`governance/closure_gate`,
`governance/acceptance_provenance`, …, `governance/__init__`): the prefix
covers both `.py`, package directory `governance/closure_gate/`, and extension
`governance/closure_gate.abi3.so` (M8-1). Side effect — files with the same name
start are also protected (`governance/criteria_graph_x.py`); this is stricter,
not weaker.

Deliberately outside the list (name in `paths.env` paragraph): `criteria_close.py`
(issues the proposal and stamp, but its weakening is caught by the gate itself via
forge facts); `approval_facts.py`, `ops.py`, `facts.py`, `criteria_contract.py` —
outside the gate import closure (Task 7: `policy_rule`, own `gh` calls,
`oracle_released` removed). The closure is verified by the invariant (defense-in-depth).
Named boundary: the interpreter, `pyyaml` and `plan-fields` (by pin) with their
**unpinned** transitive dependencies (`jsonschema`, `referencing`,
`rpds-py`, `attrs`, `typing_extensions`) — supply chain, input to
`bundle-oracle-trusted-gate`. Cost: future changes to
`frontmatter.py`, `charter_guard.py`, `criteria_graph.py` (used by the
runner and bridge) will also be merged by a human.

- [ ] **Step 1: Write the failing test** — in `tests/test_governance_authority_root.py` in the named list (next to `"governance/halt_gate.py"`; test `test_prefixes_read_from_the_ssot_file` verifies **set equality** with `paths.env`) add exactly the prefixes that Step 3 writes to `paths.env`: module names from the table **without `.py`** (`governance/closure_gate`, …, `governance/__init__`) and `governance/__pycache__/` — with a comment per line, "bundle oracle, slice 2a: [x] gate rule — human signature (owner decision 2026-10-02)", and the invariant (review round 6 M6-1: completeness — mechanically, not by table):

```python
#: Third-party in gate process — measured in round 9 (dev-venv): yaml (frontmatter)
#: and plan_fields with its imports (`plan_fields/__init__` → validator →
#: jsonschema). `_virtualenv` — `.pth` uv-venv artifact, not rule code.
#: Set growth — finding, not literal edit.
GATE_THIRD_PARTY = {
    "yaml",
    "_yaml",
    "plan_fields",
    "jsonschema",
    "jsonschema_specifications",
    "referencing",
    "rpds",
    "attr",
    "attrs",
    "typing_extensions",
}


def _gate_process_modules(root: Path) -> list[tuple[str, str]]:
    """(name, file) of modules loaded by gate in CI launch form (Task 9):
    `python -I` — without env, user site and cwd in sys.path; repo root — AT THE END
    of sys.path so a module at repo root does not shadow stdlib/`yaml` (M7-1)."""
    probe = (
        "import sys, runpy\n"
        f"sys.path.append({str(root)!r})\n"
        "import governance.closure_gate\n"
        "for n, m in sorted(sys.modules.items()):\n"
        "    f = getattr(m, '__file__', None)\n"
        "    if f: print(n, f)\n"
    )
    with tempfile.TemporaryDirectory() as pyc:
        out = subprocess.run(
            [sys.executable, "-I", "-X", f"pycache_prefix={pyc}", "-c", probe],
            cwd="/",
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
    return [tuple(line.split(" ", 1)) for line in out]


def test_gate_import_closure_is_authority_root() -> None:
    """Class 'unprotected code in gate process' (review rounds 6–8; threat model
    2a — defense-in-depth): repo modules loaded by gate ⊆
    authority-root and from `.py`; third-party — `GATE_THIRD_PARTY`;
    stdlib not shadowed by repo module. New import in rule module
    turns red here, not silently disappears."""
    root = Path(__file__).resolve().parent.parent
    mods = _gate_process_modules(root)
    in_repo = sorted(
        os.path.relpath(f, root)
        for _n, f in mods
        if Path(f).resolve().is_relative_to(root)
        and ".venv" not in Path(f).resolve().relative_to(root).parts
    )
    assert "governance/closure_gate.py" in in_repo
    assert "governance/acceptance_provenance.py" in in_repo
    unprotected = sorted(set(in_repo) - set(authority_root.touched(in_repo)))
    assert unprotected == [], unprotected
    assert all(rel.endswith(".py") for rel in in_repo), in_repo  # M8-1: not .so/.pyc
    third = sorted(
        {n.split(".")[0] for n, f in mods if "site-packages" in f} - {"_virtualenv"}
    )
    # Third-party in gate process: yaml (frontmatter) and plan_fields with its
    # imports (canonical [x] parsing, M8-5). Literal fixed by
    # probe measurement at task execution; growth — finding, not literal edit.
    assert set(third) <= GATE_THIRD_PARTY, third
    # A5 (m7-4): lazy imports inside functions of rule modules — also covered
    for rel in in_repo:
        tree = ast.parse((root / rel).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module == "governance":
                names = [f"governance.{a.name}" for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                if name.startswith("governance."):
                    path = name.replace(".", "/") + ".py"
                    assert authority_root.touched([path]) == [path], (rel, name)


def test_root_module_does_not_shadow_stdlib_in_gate_launch(tmp_path) -> None:
    """M7-1: in CI launch form the `re.py` module at repo root is not executed."""
    (tmp_path / "re.py").write_text("raise SystemExit('SHADOW')\n")
    probe = f"import sys; sys.path.append({str(tmp_path)!r}); import re; print(re.__file__)"
    out = subprocess.run(
        [sys.executable, "-I", "-c", probe],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert str(tmp_path) not in out


def test_criteria_close_stays_agent_mergeable() -> None:
    """Proposal/stamp issuance is not a gate rule: its weakening is caught by the gate."""
    assert authority_root.touched(["governance/criteria_close.py"]) == []
```

(Imports in the test file: `ast`, `os`, `subprocess`, `sys`, `tempfile`, `Path` — add if absent.)

- [ ] **Step 2: Run to verify fail**

Run: `uv run -q --frozen --group governance pytest tests/test_governance_authority_root.py tests/test_merge_pr.py -q -p no:cacheprovider`
Expected: FAIL — paths not in list.

- [ ] **Step 3: Implement** — in `paths.env` append table prefixes (module names without `.py` and `governance/__pycache__/`) to `AUTHORITY_ROOT_PREFIXES` and a comment paragraph (what each decides, what is deliberately outside the list and why, closure invariant, named supply chain boundary, cost). If the invariant reveals a module outside the table — that is a finding: either decouple the gate from it, or add it with justification (`Ruling:` in ledger).

- [ ] **Step 4: Run tests** — command from Step 2, then `GOVERNANCE_REQUIRED=1 uv run --frozen --group governance pytest -q -p no:cacheprovider` (list is read by `accept_pr`, runner and `merge-pr.sh`). Expected: PASS; `test_merge_pr` — new paths are not mentioned as literals in `merge-pr.sh`.

- [ ] **Step 5: Commit**

```bash
git add contracts/authority-root/v1/paths.env tests/test_governance_authority_root.py
git commit -m "authority-root: [x] gate and its rule modules — human merge (slice 2a)"
```

---

### Task 8: documentation, full run, code PR

**Files:**
- Modify: `CLAUDE.md` (row `governance/criteria_close.py` in the tools table), `Makefile` (help line `criteria-close`)

- [ ] **Step 1: Docs**

`CLAUDE.md`, row `governance/criteria_close.py`: after "file `90-acceptance-closure.md` by agent PR …" insert: "Slice 2a (spec §7.2a): closing `traced` — proposal (`status: proposed`, policy snapshot, own commit on branch `…-proposal`); PR with human criteria (`human_criteria` by graph) — label `human-merge-required`, merged by human from snapshot (exit 4 — waiting); acceptance driven by `_advance` from forge facts: predicate §3.5, stamp-PR `status: accepted`; exits 0/2/4/5/6; unfinished slice 1 closure migrates to proposal without re-measurement. `[x]` gate on `traced` verifies stamp provenance (`acceptance_provenance`: act linked to closure; policy by pin from SSOT; graph by pin) — requires git history and forge reading."

`CLAUDE.md`, section "Git workflow", paragraph "Merge — agent by default": "on
approve from review circuit and green required checks" → "on approve from
review circuit, green required checks **and green `oracle-gates`**
(`[x]` gate and `charter_guard`; while it is not mandatory in ruleset — by rule,
oracle spec §7.2a p.6)".

`Makefile`, help `criteria-close`: "(slice 1: closure file by agent PR; no bypass flag)" → "(slice 2a: proposal → merge (by human with manual criteria) → stamp accepted; exits 0/2/4/5/6; no bypass flag)".

- [ ] **Step 2: Full verification**

Run:
```bash
uv run -q --frozen --group=selfcheck ruff format --check . && uv run -q --frozen --group=selfcheck ruff check . && uv run -q --frozen --group selfcheck pyrefly check governance/criteria_accept.py governance/criteria_close.py governance/criteria_graph.py governance/closure_gate.py governance/acceptance_provenance.py governance/policy_rule.py governance/charter_guard.py governance/approval_facts.py governance/ops.py
GOVERNANCE_REQUIRED=1 uv run --frozen --group governance pytest -q -p no:cacheprovider
```
Expected: everything clean, set green.

- [ ] **Step 3: Integration review, commit, PR, review**

The code PR and CI PR (Task 9) descriptions **must carry verbatim** the threat model
formula and forge protection status (owner decision) — they are already in `--body` below;
do not shorten.

Before PR — full integration review of the whole branch (owner decision): fresh reviewer, strongest model, on `review-package` from `origin/master`; Critical/Important findings — one fix pass RED→GREEN.

```bash
git add CLAUDE.md Makefile
git commit -m "docs: criteria-close slice 2a — proposal, human signature, stamp, provenance in gate"
git push -u origin feat/bundle-oracle-slice2a
gh pr create --base master --label human-merge-required --title "criteria-close: slice 2a — human signature, stamp accepted, provenance in gate" --body "Bundle oracle slice 2a (spec §7.2a, plan docs/superpowers/plans/2026-10-02-bundle-oracle-slice2a.md): criteria_accept and human_criteria by graph; proposal — own commit on -proposal branch with policy snapshot and human-merge-required; _advance — acceptance from forge facts; migration of unfinished slice 1 closure; stamp-PR status: accepted; [x] gate — stamp provenance (acceptance_provenance). Exits 0/2/4/5/6. CI gate wiring (.github) — separate PR, human merge. Threat model: The gate protects against agent errors and standard process violations. It is not a security boundary against an agent deliberately modifying the CI execution environment. Authority-root and launch isolation are additional protective measures. Protection against a malicious agent is not yet provided: approval by ruleset is closed by ai-prosto, bypass always for admin role and three apps, agent environment has access to owner profile; oracle-gates became a mandatory ruleset check on 2026-10-02 (owner act), but the listed paths are not closed; structural task — bundle-oracle-trusted-gate."
```
Review — `review-pr.sh` two-phase (`--dry-run --write-verdict F`, then `--use-verdict F`); PR — with label `human-merge-required`, **human merge** (modifies authority-root: Task 7b).

---

### Task 9: CI gate wiring — `.github/`, separate PR, human merge

The gate in CI needs forge reading (PRs, their files, default branch, policy file) and
git history. History is already present (`fetch-depth: 0` in `oracle-gates`).

**Files:**
- Modify: `.github/workflows/ci.yml` (job `oracle-gates`: `permissions`; steps `closure_gate` (+`GH_TOKEN`) and `charter_guard` — isolated launch form)

- [ ] **Step 1: Edit**

In job `oracle-gates` add read-only permissions and token for the gate step:

```yaml
  oracle-gates:
    runs-on: ubuntu-latest
    # The [x] gate checks stamp provenance from forge facts (spec §7.2a p.6).
    permissions:
      contents: read
      pull-requests: read
    steps:
      ...
      - name: closure_gate
        env:
          GH_TOKEN: ${{ github.token }}
        # Isolated gate process (review rounds 7–8): environment — stdlib +
        # pyyaml + plan-fields, versions pinned HERE (protected path),
        # not in repo pyproject/uv.lock; `python -I` — without env, user site and cwd in
        # sys.path; repo root — at end of sys.path (root module does not shadow
        # stdlib). Module closure in this form is checked by invariant
        # tests/test_governance_authority_root.py (the form in ci.yml itself — not).
        run: >
          uv run --no-config --isolated --no-project --python 3.12
          --with pyyaml==6.0.3
          --with "plan-fields @ git+https://github.com/andrei-shtanakov/dispatcher@f7f2cbcbbffc8d83870848317228c0a3487780ec#subdirectory=packages/plan-fields"
          python -I -X pycache_prefix="$RUNNER_TEMP/pyc" -c "import runpy, sys;
          sys.path.append('.'); sys.argv = ['closure_gate', '--repo', '.'];
          runpy.run_module('governance.closure_gate', run_name='__main__')"
```

The `charter_guard` step (which anchors `plan_item`/tombstones/`code` — M8-4) —
same form:

```yaml
      - name: charter_guard
        env:
          BASE_SHA: ${{ github.event.pull_request.base.sha || github.event.before }}
        run: >
          uv run --no-config --isolated --no-project --python 3.12
          --with pyyaml==6.0.3
          python -I -X pycache_prefix="$RUNNER_TEMP/pyc" -c "import os, runpy, sys;
          sys.path.append('.');
          sys.argv = ['charter_guard', '--repo', '.', '--base', os.environ['BASE_SHA']];
          runpy.run_module('governance.charter_guard', run_name='__main__')"
```

(`--no-config` — M8-2: without it uv reads `uv.toml`/`[tool.uv]` from the repo and
installs wheels from the repo's index/`find-links`. The `plan-fields` pin — same SHA
as in `[tool.uv.sources]` devtools; pin mismatch — a finding.)

(`GITHUB_REPOSITORY` is set by Actions themselves — `--repo-slug` not needed. If
`uv run --isolated --no-project --with` is unavailable in the uv version from `setup-uv` —
equivalent: `uv venv --no-config` and `uv pip install --no-config pyyaml==6.0.3
"plan-fields @ git+…"` **with cwd outside the repo**, then `<venv>/bin/python -I -X
pycache_prefix=… -c …`; same rule: the gate environment is defined by the workflow, not the repo.)

- [ ] **Step 1b: Test** — in `tests/test_governance_authority_root.py`:

```python
def test_ci_plan_fields_pin_matches_pyproject() -> None:
    """m9-8: plan-fields pin in ci.yml (protected) == pin in pyproject (we edit)."""
    root = Path(__file__).resolve().parent.parent
    ci = set(re.findall(r"dispatcher@([0-9a-f]{40})", (root / ".github/workflows/ci.yml").read_text()))
    py = set(re.findall(r'rev = "([0-9a-f]{40})"', (root / "pyproject.toml").read_text()))
    assert ci and ci <= py, (ci, py)
```

(the test is included in the Task 9 PR — before it, there is no pin in `ci.yml`.)

- [ ] **Step 2: Verify locally**

Run (from devtools root) both step forms, substituting `$RUNNER_TEMP` → temp directory and `BASE_SHA` → `origin/master` — Expected: rc 0 for both (devtools has no schema-2 charters with `[x]`; charters unchanged). Then `uv run -q --frozen --group selfcheck zizmor .github/workflows/ci.yml` (or `actionlint`) — no new findings at error level.

- [ ] **Step 3: PR with human merge**

```bash
git switch -c ci/closure-gate-forge-read origin/master
git add .github/workflows/ci.yml
git commit -m "ci: [x] gate reads forge; closure_gate and charter_guard — isolated launch form (slice 2a)"
git push -u origin ci/closure-gate-forge-read
gh pr create --base master --label human-merge-required --title "ci: closure_gate reads forge (slice 2a)" --body "Stamp provenance check (acceptance_provenance) needs PR facts and policy file: permissions pull-requests: read and GH_TOKEN in closure_gate step. Both checks — isolated launch form (--no-config, python -I, pycache_prefix outside repo, root at end of sys.path). .github/ — human merge. Threat model: The gate protects against agent errors and standard process violations. It is not a security boundary against an agent deliberately modifying the CI execution environment. Authority-root and launch isolation are additional protective measures. Protection against a malicious agent is not yet provided: approval by ruleset is closed by ai-prosto, bypass always for admin role and three apps, agent environment has access to owner profile; oracle-gates became a mandatory ruleset check on 2026-10-02 (owner act), but the listed paths are not closed; structural task — bundle-oracle-trusted-gate."
```
Review — `review-pr.sh`; merge — **human** (agent does not merge a PR with `.github/` and label `human-merge-required`).

---

### Task 10: live acceptance 2a on polygon (after merging Tasks 1–9; acts — by owner)

Not code — a run. Bundles are prepared by the agent via PRs in polygon (variant B, log
`completed` manually), merges — owner (polygon has no review-kit, so
agent merges of proposal/stamp PRs there hit the review gate: exit 2, merge
by owner, resume — path `test_test_only_merged_by_human_goes_to_predicate`
and `test_stamp_merged_by_human_is_adopted`). **Automatic agent merge on
polygon is not tested** — state this separately in the final record.

- [ ] **Step 1: Label.** `gh label create human-merge-required -R DarkFactory-polygon/polygon` (if absent).
- [ ] **Step 2: test-only bundle** `oracle-stamp` (code `PLS`, 1 Must-BEH `kind: unit` with test calling `greet`) → PR → owner merges → log `polygon-oracle-stamp-<date>` → `make criteria-close` → proposal `status: proposed` on branch `…-proposal` (exit 2 on review) → owner merges proposal PR → resume → stamp-PR (exit 2 on review) → owner merges → resume → `accepted`, exit 0. `mergedBy` owner ∈ snapshot — test-only path allows it.
- [ ] **Step 3: bundle with human** `oracle-human` (code `PLH`, BEH-01 `kind: unit` + BEH-02 `kind: manual` in AC `verification: manual`) → PR → merge → log → `make criteria-close` → PR with labels `criteria-close` and `human-merge-required` created, attestation on polygon fails (no review-kit) → exit **2**, not 4 (on a repo with review-kit it would be 4) → owner merges proposal PR → resume → stamp-PR → owner merges → resume → `accepted`.
- [ ] **Step 4: Gate with provenance.** TODO polygon items of both workstreams `[x]` → `uv run python -m governance.closure_gate --repo <polygon>` (slug — from origin) = 0. Control check (do not commit): edit stamp body of `oracle-human` in working tree → red "stamp ≠ signed proposal"; `oracle-positive` (slice 1 file without `status`, graph at pin without human criteria) — green with warning, if its bundle's nodes on `main` polygon were not changed after pin `387d507` (verify with `git diff 387d507 HEAD -- workstreams/oracle-positive/spec/1* workstreams/oracle-positive/spec/2*` before step; otherwise expect red "not for current bundle" — rule R4-B1).
- [ ] **Step 5: Close** `bundle-oracle-slice2` in devtools TODO with wording including polygon PR numbers and pin; separately: "automatic agent merge on polygon was not tested (no review-kit; proposal and stamp PR merges — by owner)"; p.5 §8.4 — by tests (`test_human_criterion_merged_by_outsider_is_rejected`, `test_agent_merge_with_human_criterion_is_red`), polygon has no third account; p.6 — in 2b.
