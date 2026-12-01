# Human Approval Act — Implementation Plan (devtools)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task (owner decision 13.10: subagent-driven only, protocol — section «Owner Decisions», item 3; `executing-plans` does not apply). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** migrate the human approval act on the «bundle node (§I12)» and «brief» paths from PR merge
by human account to human approve-review by request head SHA; merge becomes delivery and
is performed by the agent.

**Architecture:** decision computed by pure functions over forge facts (`approval-facts/v3`
steward), pinned policy set (`approval-policy` at `activation_commit`), trust epoch journal
and request manifest in approved commit. Everything new in devtools — modules `governance/act_*`
(under authority-root). Equal timestamps resolved by one mechanism (§8.2) via object
`Clock`, which every «before T?» check queries uniformly. Old `merge` path executable until
drained; new one enabled per product via `ACT_MODE` and migration barrier.

**Tech Stack:** Python ≥3.12, stdlib + `pyyaml`; `steward` (pinned git dependency, group
`governance`) — shared facts reader; pytest; ruff; pyrefly.

**Spec:** `docs/superpowers/specs/2026-10-12-approval-act-review-design.md` (rev 14, signed
by owner 2026-10-12; rev 15 — clarifications per owner decisions 13.10; rev 18 — owner decision
C-1, 01.11: read-only history token, §6.2). Plan argues with spec, does not replace it: implementer reads both.

## Global Constraints

- Act = effective `APPROVED` of login from `human_approvers` on `commit_id` = request head =
  `head_at_merge`; `reviewDecision` not used (spec D1).
- Decision computed at `T = merged_at`; any comparison with T — only via `Clock.precedes`
  (§8.2); no unconditional rejections due to equal seconds.
- Group of equal timestamps exceeding 8 events (including delivery) → `ambiguous_event_order`.
- `unavailable` — never an «empty list»; an unestablished fact does not bury the request
  (rule `governance/approval_facts.py`: only an established fact moves to `invalidated`).
  Outcome types: `Rejected(code, detail)` — established rejection (request may be
  invalidated); `act_time.Unavailable(reason)` and `act_time.Ambiguous()` — not established,
  request is alive. Converting `Unavailable` to `Rejected` is forbidden.
- Ambiguity (§8.2) determined by **verdict**, not by evidence: evidence fields of
  outcomes (`review_id`, `login`, `detail`) declared `field(compare=False)`.
- Admission (§10) performed **before** reader selection on both paths; old code gets
  control only after `OLD_READER`.
- All policy files read from **one** `activation_commit`; mixing versions — refusal.
- Local copies of actor policy (`contracts/steward-actor-policy/v1`) never read by act,
  including as fallback.
- `ACT_MODE` with no product record → refusal; reverse switch `review → merge` →
  `unavailable`.
- Request mode selected **only** by manifest in approved commit; fallback to node
  frontmatter for `review/v1` is forbidden.
- Epoch journal: the only permitted mutation — atomic closure of the last open epoch +
  addition of the next one.
- Local installation config (`act.toml`) can only stop request creation; it cannot permit
  anything.
- `_cowork_output/` is not read by code (workspace rule).
- **Import contract without `governance`** (`ci.yml:27`, review #499): any `governance/act_*`
  imports without steward — steward imported only inside functions that need it. A test
  that needs steward starts with `pytest.importorskip("steward")` **before** importing
  dependent modules; shared `tests/act_cases.py` does not import steward (factory with M0 types —
  separate `tests/act_check_cases.py`). CI already runs both passes: without group and with
  `--group governance` + `GOVERNANCE_REQUIRED=1` (`ci.yml:28–36`, `tests/conftest.py`) — the second
  drops skip on missing steward, so tests don't disappear silently.
- New modules — `governance/act_*.py`; prefix `governance/act_` added to
  `contracts/authority-root/v1/paths.env` (Task 1) → all plan PRs merged by human.
- Lines ≤ 88 chars, type hints, docstrings for public functions; `uv run ruff check`,
  `uv run ruff format`, `pyrefly check` after each task.

## Owner Decisions at Plan Signing (13.10)

Two prior deviations from the letter of spec rev 14 were permitted by the owner on 13.10; spec clarified to rev 15
(§6.1 item 2, §6.2 b, §8 №11, §11.1 №28 and stand-line rule, §13). Plan follows rev 15.

1. **`allow_rebase_merge` — four states (spec §6.2 b).** Measured 2026-10-12:
   `GET /repos/andrei-shtanakov/approval-policy` from `ai-prosto` (rights `pull` without `push`) returns
   `allow_rebase_merge: null` — GitHub shows merge settings only to callers with write
   permission, which the agent is denied by its perimeter. Runtime rule:
   - `false` — setting verified;
   - `true` — perimeter violation (marker §6.3, `Unavailable`);
   - `null` or field absent **in a valid response** — unverified premise: decision
     does not block, recorded in `Trust.unverified`; mandatory check — by human on
     installation (§6.2 a);
   - request error or invalid response (not object, value not `bool`/`null`) —
     `Unavailable` without marker; not converted to valid `null`.

   **Detection limit (owner correction to plan rev 9).** History form catches only
   multi-commit rebase-merge: its intermediate commits are not first-parent of
   `merge_commit_sha` of any PR → `HistoryViolation`. Single-commit rebase-merge leaves no trace:
   GitHub returns in `merge_commit_sha` the commit to which the base branch advanced
   (documented API semantics; not verified by live test), so commit ↔ PR verification
   passes, and by form it is indistinguishable from squash. History form check detects
   certain violations, but **does not prove absence of rebase-merge**; the prohibition remains
   part of the human perimeter. Single-commit case captured by vector (M0) and
   acceptance line №28.
2. **Destructive scenarios — stand-only (spec §11.1).** Scenarios №21, 28, 29, 33–37,
   39, 45 are not run on the real product: the real `approval-policy` is not damaged for acceptance.
   Their phase 1 evidence is accepted under Task 18 conditions (implementation SHAs and
   stand config, mechanism matching real installation, «verified on stand» mark with link,
   safe perimeter checks and end-to-end path — on product).
3. **Execution — subagent-driven** (`superpowers:subagent-driven-development`): fresh
   implementer and independent reviewer per task; dependent tasks — sequentially; after
   fixes review repeats on **current** code (verdict from previous version not
   carried over). At the end of each part (A, B, C) and before Task 19 — overall integration review
   of the full approval path (request → approve → admission → decision → delivery → envelope →
   node/brief): local task reviews do not replace it.

Gates before part B retained: published M0 → detailing tasks 11–17 against actual
API → review of updated plan → implementation.

## Spec A rev 16 Revision (13.10, spec B design)

The trust root moves from devtools files to a separate `df-trust` installation repo with a protected
binding `/etc/df/trust.toml` and snapshot-based reading (spec A rev 16 §6.1 item 1, §6.3, §6.5);
in v1 both trust sources are public, self-report — by process credentials (§6.2). Changed in plan:
H2 (bootstrap `df-trust` instead of devtools files), Task 12a items 1 and 3, Task 18 stand.
Part A (merged, #613) does not change in the analysis: `parse_source`/`parse_journal` independent from
transport; `load_source()` moved out of the decision path in Task 12a (test for absence of call
from decision path). Part B detailing at the gates accounts for these changes and spec B
(`2026-10-13-df-installer-design.md`):
- in v1 both trust sources **public**, content reading without credentials; no App reader
  (C-1, 01.11, spec rev 18 §6.2: either read-only history token from binding — Task 11c);
- self-report — by each process via credentials it holds (spec B §6.1): `df-exec` —
  machine user token on **both** trust repos; publisher — product App installation;
- **two deployments** (spec B §5.4): in owner fleet before spec B, Task 15a applies —
  App-mode `merge-pr.sh` only for candidate/brief `review/v1`, finalize and stop by old
  ADR-ECO-011 D5 path; in `df` installation all four merge types by publisher per normative
  routing table of spec B §5.4. Rules not mixed in one installation;
- `TrustRoot` traverses to final records: `record_review_act` (node), `ActV2` (brief), publisher
  response, Task 18 acceptance lines;
- perimeter violations — perimeter event journal (spec A rev 16 §6.3, spec B §6.1) instead of
  part A marker files; written by publisher (`record-violation`), separate task at part B gates.

## Review Focus

1. **Fixture with `Z` and with `+00:00`/fractional seconds** — timestamps of one event arriving from REST
   and GraphQL in different notation must compare as equal (Task 3, `parse_ts`).
2. **Bot login in two forms** (`slug[bot]` from REST, `slug` from GraphQL) for merger —
   classification must give the same result; otherwise D3 depends on transport (Task 7, test
   `test_merger_bot_forms_agree`).
3. **Approve on old commit + approve on new head from same login** — the last one is considered
   effective, and `commit_id` of the old one must not «catch up» (Task 7,
   `test_latest_review_commit_wins`).
4. **Empty `paths` in manifest** — a request without a single approved path cannot pass D2
   vacuously (Task 5, `test_manifest_without_nodes_refused`).
5. **Repeat run after partial run** — envelope already recorded, finalize not merged:
   second run does not create a second envelope of a different generation (Task 13,
   `test_finalize_resume_reuses_envelope`).

---

## Order and Dependencies

| Part | Tasks | Depends on | Output |
|---|---|---|---|
| A — pure core | 1–10, 5a | nothing (steward only `classify_actor`, already pinned) | PR devtools #1 (authority-root → human) |
| A' — journal CLI | 10a | Part A merged | PR devtools (authority-root → human) |
| H — human steps | H1–H2 | 10a merged | PR in `approval-policy`, repo `df-trust` + binding `/etc/df/trust.toml` |
| B — node integration | 11, 11a, 11b, 12, 12a, 14, 11c, 13, 13a, 15, 15a, 16 (execution order — revision 31.10; 11c — owner decision C-1, 01.11) | **M0 steward** released (v0.2.0, `68f46a9`, 31.10); H1–H2 | PR devtools #2 |
| C — brief path | 17 | **M2 discovery** | PR devtools #3 |
| D — live acceptance M3 | 18 | B, C | evidence in devtools |
| E — default M4 | 19 | D passed | PR devtools #4 |

**Gates before part B.** Tasks 12a (test bodies), 13–17 (including 13a, 15a) defined by rules, interfaces and
test list, not full code:
they interleave with `approve_node.py` (2600 lines) and depend on the actual M0 release API. Before
starting part B the implementer checks «M0 Interface» against the steward release and in any case
updates this plan (Tasks 11–17) with a separate commit before code — at the same level of detail
as tasks 1–12 (full test and implementation code), and runs it through the same local review
circle as this pair. **31.10:** M0 released (steward v0.2.0); detailing done in revision
«Part B revision per M0 release, 31.10» (start of part B); review of updated plan — before code.

Parts M0 (steward) and M2 (discovery) — in their own repos, via inbox-issues with interface from section
«M0 Interface» below. This plan does not implement them. M0 released 31.10 (steward#211); section below —
actual release API and comparison with prior expectations.

### M0 Interface (steward v0.2.0 release, 68f46a9)

Release: tag `v0.2.0` = `68f46a9b2e5cfe9ecd1f09524e986c3f687f4155` (steward#211, release announcement
31.10). Consumer guide — `steward/docs/approval-facts-v3.md`; normative spec —
`steward/docs/superpowers/specs/2026-10-30-approval-facts-v3-design.md`. Pin — **full SHA**
in `[tool.uv.sources]`, tag — label (guide, «Vendoring», item 1).

devtools imports `steward.approvalfacts.v3` **only** in `governance/act_facts.py`
(Task 11a) and only inside functions (import contract without `governance` group). Exception — vector
tests (`run_vector`, `replay_transport`) and `tests/act_check_cases.py`. steward package import does
not perform I/O (`tests/approvalfacts/v3/test_api.py::test_import_has_no_io` in steward).

Actual names (`v3.__all__`) used by devtools:

```python
from steward.approvalfacts import v3

EventKey = tuple[str, str]  # ("review", "<id>") | ("dismissal", "<review_id>")

@dataclass(frozen=True)
class Review:            # login — GraphQL form: for bots without "[bot]" (O9)
    review_id: str; login: str; type_hint: str; state: str
    commit_id: str; submitted_at: str | None   # canon YYYY-MM-DDTHH:MM:SSZ

@dataclass(frozen=True)
class Dismissal:
    review_id: str; actor: str; created_at: str; previous_state: str | None

@dataclass(frozen=True)
class ReviewFacts:
    repository: str; pr: int; head_sha: str; base_ref: str; pr_state: str
    reviews: tuple[Review, ...]; dismissals: tuple[Dismissal, ...]

@dataclass(frozen=True)
class PathBlob:
    path: str; blob_at_merge: str | None; blob_at_head: str     # O1

@dataclass(frozen=True)
class Delivery:
    merged: bool; merge_commit: str | None; merged_at: str | None
    merged_by_login: str | None; merged_by_type_hint: str | None
    head_at_merge: str | None; in_base: bool; paths: tuple[PathBlob, ...]

@dataclass(frozen=True)
class Unavailable:
    reason: str          # "<code>" | "<code>: <detail>"; code ∈ UNAVAILABLE_CODES (O5)
    @property
    def code(self) -> str: ...

@dataclass(frozen=True)
class Activation:
    pr: int; merge_commit: str; merged_at: str        # merged_at — from PR, not commit
    files_sha256: dict[str, str]                      # hex; absent file — no key (O3)

@dataclass(frozen=True)
class HistoryViolation:
    reason: str          # "<code>: <detail>"; code ∈ HISTORY_VIOLATION_CODES
    @property
    def code(self) -> str: ...

UNAVAILABLE_CODES: frozenset[str]          # 24 codes, closed dictionary
HISTORY_VIOLATION_CODES: frozenset[str]    # commit_without_pr, rebase_intermediate,
                                           # pr_base_mismatch, anchor_not_reached
POLICY_FILES = ("policy/approvers.env", "policy/modes.yaml", "policy/actors.yaml")

class Transport(Protocol):
    def send(self, request: Request) -> Response: ...
Request(method, path, op=None, variables=None, query=None)
Response(status: int | None, body=None, link=None, error=None)
GhTransport(gh_config_dir: Path | None = None, *, timeout: float = 60)   # O10
replay_transport(spec: Mapping) -> ReplayTransport

def read_act_facts(transport, repo: str, pr: int, *, paths: Sequence[str]
                   ) -> tuple[Delivery, ReviewFacts | None] | Unavailable: ...
def read_open_review(transport, repo: str, pr: int) -> ReviewFacts | Unavailable: ...
def effective_reviews(facts: ReviewFacts, t: str, *, before: frozenset[EventKey]
                      ) -> dict[str, Review] | Unavailable: ...   # t not in canon → ValueError (O8)
def read_policy_history(transport, repo: str, branch: str, *, anchor: str,
                        until: str | None, files: Sequence[str] = POLICY_FILES
                        ) -> tuple[Activation, ...] | HistoryViolation | Unavailable: ...
def read_activation(transport, repo: str, merge_commit: str, *,
                    files: Sequence[str] = POLICY_FILES) -> Activation | Unavailable: ...
def run_vector(vector: Mapping) -> VectorOutcome      # VectorOutcome(problems, requests).ok
```

Steward gates (`gate-check`, same M0 release, O4/O14): `--act-mode legacy|review` **required**
(without it — code 2; API `collect_bundle(graph, spec_dir, *, act_mode)` without it — `TypeError`);
`--node-status <file.json>` = `{"snapshot_digest": "sha256:…", "nodes": {node: status}}` only
with `--act-mode review`; `gate-check --print-snapshot-digest [--candidate] <dir>` prints
snapshot digest (without `--act-mode`). Provider response — `approved` | `not_approved:<reason>` |
`unavailable:<reason>`. Gate catalog v3 (`profiles/gate-catalog.yaml`, `version: 3`) — codes
`GC-ACT-MODE-CONFLICT`, `GC-ACT-PROVIDER-MISSING`, `GC-ACT-NOT-APPROVED`.

**Transport rule** (guide, "Transport"; steward §12 p. 1): act facts
(`read_act_facts`, `read_open_review`) — GraphQL, only `GhTransport` with agent profile token;
history and activation (`read_policy_history`, `read_activation`) — REST only and **must**
be read without credentials. `GhTransport` without token returns `Response(status=None)` →
`Unavailable: transport`, so devtools implements its own anonymous REST transport
(`governance/act_anon.py`, Task 11b). **C-1 (01.11, spec rev 18 §6.2):** same transport with
read-only history token from the protected binding (Task 11c); the credentials library does not
verify this, and the letter of the steward guide ("must work without credentials", "token is not
offered to the consumer") was derived from the old §6.2 and is outdated — inbox-issue steward#232 (section
"Owner decision 01.11 (C-1)"). **Resolved 02.11:** steward#232 closed (steward #233, `ef0e511`, text only: history transport may carry a read-only token), no repin needed. Any exception from a library call — "fact not
established", like `Unavailable`, never a permission (guide, "Transport"; adapter catches
`Exception` at each call boundary).

**Expectations vs release reconciliation.** Left column — former section "M0 Interface (expected)"
(plan revision before 31.10); "O" — deviation number in steward §10 / guide.

| devtools expectation | What was released | Consequence for devtools tasks |
|---|---|---|
| `PathBlob.blob_at_merge: str` | `str \| None` — established deletion (O1) | unchanged: `DeliveryView.blobs` from Part A already carries `(None, sha)` → `Rejected(I_BYTES)` (Part A notes, p. 5). Task 11a — mapping test |
| `read_policy_history(..., anchor, until)` | + `files=POLICY_FILES` (O2), same for `read_activation` | call unchanged; Task 11a passes `act_policy.POLICY_FILES` explicitly and test verifies it against `v3.POLICY_FILES` |
| `files_sha256` format not specified | hex without prefix; absent file — no key (O3) | Task 12a: set with absent file → `Unavailable` (same outcome as `PolicyError` from Part A); bytes of set read by devtools verified against `files_sha256` steward (mismatch → `Unavailable`) |
| `node_status: Callable[[str], str] \| None` at gates | `NodeStatus = Callable[[str, Snapshot], str]`; CLI `--act-mode`/`--node-status`/`--print-snapshot-digest` (O4) | Task 14: provider is responsible for the **snapshot** that steward reads (§12 p. 3), file carries `snapshot_digest`; negative twin "same answer with changed bytes" |
| `Unavailable.reason: str` | `"<code>[: detail]"` + `.code` + closed dictionary (O5) | adapter copies `reason` verbatim to `act_time.Unavailable`; branching by `code` — only for `HistoryViolation` vs `Unavailable` (different types), codes `rebase_intermediate`/`commit_without_pr` are not distinguished in the decision (§12 p. 5) |
| vectors of one form `{transport, repo, pr, t, before, expect}` | `kind` + subdirectories `open_review/`, `history/`, `activation/`; keys `expect.waiting_delivery`, `expect.delivery`, `expect.effective_commit` (O6) | Task 11a: entire `contracts/approval-facts/v3/` vendored (79 vectors), traversal recursive; run **only** via `v3.run_vector` (M0-J, MUST) + separate adapter verification on the same exchanges |
| `replay_transport`, `verify_vendored_vectors` from steward | `replay_transport` exists, `verify_vendored_vectors` absent — copy-integrity on consumer (O7) | Task 11a: own verification via `MANIFEST.json` in both directions + sha256 of the manifest itself in `PINNED.txt` + equality of vendor pin and `[tool.uv.sources]` (upstream-drift) |
| `effective_reviews` → `Unavailable` on non-canonical `t` | `ValueError` (O8) | adapter formats `t` from `Clock.t` (`parse_ts` already normalized) and still catches the exception → `Unavailable` |
| `merged_by_login` form not specified | GraphQL form without `[bot]` (O9) | unchanged in core: `act_policy.classify` and `same_login` already treat `slug[bot]` ≡ `slug` (Review Focus 2); factory `tests/act_check_cases.py` switches to `"df-reviewer"` |
| "`v3.GhTransport(...)` or equivalent" | `GhTransport(gh_config_dir=None, *, timeout=60)` (O10) | Task 11a `act_facts.gh_transport(path)`; profile — `~/.config/review` (`REVIEW_GH_CONFIG_DIR`) |
| history by **pinned** branch | branch must be the default branch of the source, otherwise `branch_not_default` (O11) | `APPROVAL_POLICY_BRANCH` in `df-trust/source.env` must equal default branch of `approval-policy` (fail-closed on change; since rev 18 — spec §6.1 p. 1 requirement, owner decision C-2); df-trust is read by its own function on the pinned branch (spec §6.1 p. 1 "does not follow default branch change") — steward is not called there. Note to H1/H2 |
| — | O12 removed in r2 | — |
| rejection stage for `previous_state`/`submitted_at`/`DISMISSED` without event not specified | rejection at **read**; `effective_reviews` repeats the checks (O13) | Task 12: context factory must supply complete facts — a withdrawn review in `DISMISSED` state (otherwise `malformed` in both orders and instead of `Ambiguous` would get `Unavailable`) |
| gates without new parameter work as before | `act_mode` required, breaking (O14) | **Task 11 in the same commit as the pin**: all `gate-check` and `collect_bundle` calls get explicit `legacy`; Task 14 replaces it with the admission result of the product + provider |
| unresolved actor not covered | `actor_unresolved` at read for the **entire** PR — any review author, dismissal actor, merger (O15) | request with deleted user among reviewers is permanently `Unavailable` (request alive, but no decision) → standard exit `--repropose` (Task 13a also names this case); text `_unresolved` in Task 13 names the code |
| `read_open_review` — "same two passes" | as expected; `pr_state` as-is, `headRefOid` part of pass equality | Task 13/15: head from facts verified against `--head`; `pr_state` adjudicated by consumer |
| `read_activation(transport, repo, merge_commit)` | does not check branch; commit without PR → `no_pr_for_commit` | Task 12a: anchor time — only `read_activation`; anchor belonging to the branch proven by range history |
| gates receive provider "node review/v1 without provider — not approved" | `GC-ACT-PROVIDER-MISSING` under `review` without provider; under `legacy` — detector `GC-ACT-MODE-CONFLICT` by `<spec>/../approvals/` | Task 14: under `review` provider required; `legacy` allowed only when product has no `review` mode |
| — (note §12 p. 2) | gate-catalog v3 arrives with pin | Task 11: re-vendor `profiles/gate-catalog.yaml` to `version: 3` in the same commit |
| — (steward#211 response, p. 6) | live `approval-policy` now — one root direct commit: `read_policy_history(main, anchor=<this commit>)` → `HistoryViolation: commit_without_pr` | no activations until H1 (fail-closed). After H1 anchor = merge-commit of PR H1, root is not in the `anchor…HEAD` chain, so the root itself will not become a violation. Live checks of Part B (Task 18) — only after H1/H2; unit tests — on replay exchanges. Note to H1 |

---

## Part A — Pure Core (without M0)

### Task 1: `act_*` Framework, authority-root, source contract v2

**Files:**
- Modify: `contracts/authority-root/v1/paths.env` (add `governance/act_`)
- Create: `contracts/approval-policy-source/v2/README.md`
- Create: `governance/act_source.py`
- Test: `tests/test_act_source.py`

**Interfaces:**
- Produces: `SourceV2(repo: str, branch: str, bootstrap_activation: str,
  policy_admins: frozenset[str])`; `parse_source(text: str) -> SourceV2` (raises
  `SourceError`); `SOURCE_V2_FILE: Path`; `load_source() -> SourceV2`.

- [ ] **Step 1: Write the failing test**

```python
"""Policy source contract v2 (spec §6.1 p. 1, §6.2)."""

from __future__ import annotations

import pytest

from governance.act_source import SourceError, parse_source

GOOD = """\
APPROVAL_POLICY_REPO=owner/approval-policy
APPROVAL_POLICY_BRANCH=main
BOOTSTRAP_ACTIVATION=0123456789abcdef0123456789abcdef01234567
POLICY_ADMINS=owner, second-admin
"""


def test_parses_all_keys() -> None:
    src = parse_source(GOOD)
    assert src.repo == "owner/approval-policy"
    assert src.branch == "main"
    assert src.bootstrap_activation.startswith("0123")
    assert src.policy_admins == frozenset({"owner", "second-admin"})


@pytest.mark.parametrize(
    "broken",
    [
        GOOD.replace("BOOTSTRAP_ACTIVATION=0123456789abcdef", "BOOTSTRAP_ACTIVATION=zz"),
        GOOD.replace("POLICY_ADMINS=owner, second-admin", "POLICY_ADMINS= , "),
        GOOD + "APPROVAL_POLICY_BRANCH=other\n",
        GOOD.replace("APPROVAL_POLICY_REPO=owner/approval-policy\n", ""),
    ],
    ids=["short-sha", "empty-admins", "duplicate-key", "missing-repo"],
)
def test_refuses_broken_source(broken: str) -> None:
    with pytest.raises(SourceError):
        parse_source(broken)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_act_source.py -v`
Expected: FAIL — `ModuleNotFoundError: governance.act_source`

- [ ] **Step 3: Write minimal implementation**

```python
"""Trusted policy source coordinates v2 (spec §6.1 p. 1, §6.2).

File `contracts/approval-policy-source/v2/source.env` — authority-root:
pinned by a human during bootstrap and establishes initial trust OUTSIDE
the verifiable policy. `policy_admins` — allowlist of principals with write
access to the source; the set of verifiable identities is not taken from
the verifiable policy version (§6.2).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from governance import ssot_env

SOURCE_V2_FILE = (
    Path(__file__).resolve().parent.parent
    / "contracts"
    / "approval-policy-source"
    / "v2"
    / "source.env"
)
_SHA = re.compile(r"\A[0-9a-f]{40}\Z")
_KEYS = (
    "APPROVAL_POLICY_REPO",
    "APPROVAL_POLICY_BRANCH",
    "BOOTSTRAP_ACTIVATION",
    "POLICY_ADMINS",
)


class SourceError(ValueError):
    """Source contract unreadable — configuration failure, not a fact."""


@dataclass(frozen=True)
class SourceV2:
    """Human-pinned policy source coordinates."""

    repo: str
    branch: str
    bootstrap_activation: str
    policy_admins: frozenset[str]


def _one(text: str, key: str) -> str:
    lines = ssot_env.definition_lines(text, key)
    if len(lines) != 1 or not lines[0].strip():
        raise SourceError(f"{key}: expected exactly one non-empty line")
    return lines[0].strip()


def parse_source(text: str) -> SourceV2:
    """Parse `source.env` v2; any ambiguity — `SourceError`."""
    values = {key: _one(text, key) for key in _KEYS}
    if not _SHA.match(values["BOOTSTRAP_ACTIVATION"]):
        raise SourceError("BOOTSTRAP_ACTIVATION: full 40-character SHA required")
    admins = frozenset(
        part.strip() for part in values["POLICY_ADMINS"].split(",") if part.strip()
    )
    if not admins:
        raise SourceError("POLICY_ADMINS: empty admin allowlist")
    return SourceV2(
        values["APPROVAL_POLICY_REPO"],
        values["APPROVAL_POLICY_BRANCH"],
        values["BOOTSTRAP_ACTIVATION"],
        admins,
    )


def load_source() -> SourceV2:
    """Contract from devtools repo; file absent — `SourceError` (bootstrap not done)."""
    try:
        return parse_source(SOURCE_V2_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SourceError(
            f"{SOURCE_V2_FILE} not found — v2 source bootstrap not completed (step H2)"
        ) from exc
```

`ssot_env.definition_lines(text, key)` returns values already without `KEY=` and without leading/trailing
whitespace, skipping comments (`governance/ssot_env.py:33`).

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_act_source.py -v`
Expected: PASS (5 tests)

- [ ] **Step 5: Authority-root + README**

Add ` governance/act_` to the end of the `AUTHORITY_ROOT_PREFIXES=` line in
`contracts/authority-root/v1/paths.env` (the prefix list is space-separated; keep one line).
Add `"governance/act_",` to `_HARNESS_PREFIXES` in `governance/accept_pr.py:85` (with comment:
«review/v1 approval act — checker runs inside merge wrapper (`act_premerge`), same
category as `brief_merge_check`»). `tests/harness_trust.py` verifies **both** lists
(`test_every_harness_input_is_authority_root_but_the_kit`) — cannot add to only one.
Create `contracts/approval-policy-source/v2/README.md`:

```markdown
# approval-policy-source v2

Trusted policy source coordinates for the `review/v1` act
(spec `docs/superpowers/specs/2026-10-12-approval-act-review-design.md` §6).

- `source.env` — repo, branch, `BOOTSTRAP_ACTIVATION`, `POLICY_ADMINS`; written by human (step H2).
- `epochs.yaml` — trust epoch journal (§6.3); only mutation — atomic closure
  of the last epoch + addition of the next; validator — `governance/act_epochs.py`.

Directory under authority-root: PR that changes it is merged by human. `v1/` stays for legacy path.
```

Run: `uv run pytest tests -k "authority_root or harness" -q`
Expected: PASS (existing guards accept the new prefix; if a test pins the exact prefix list,
update its expected list in the same commit).

- [ ] **Step 6: Commit**

```bash
git add governance/act_source.py tests/test_act_source.py \
  contracts/approval-policy-source/v2/README.md contracts/authority-root/v1/paths.env \
  governance/accept_pr.py
git commit -m "feat(act): policy source contract v2 and authority-root for act_*"
```

### Task 2: Trust Epoch Journal

**Files:**
- Create: `governance/act_epochs.py`
- Test: `tests/test_act_epochs.py`

**Interfaces:**
- Produces: `Epoch(epoch: int, anchor: str, last_confirmed: str | None,
  valid_until: str | None, closed_reason: str | None)` with `.closed: bool`;
  `parse_journal(text: str) -> tuple[Epoch, ...]`;
  `check_transition(prev: tuple[Epoch, ...], new: tuple[Epoch, ...]) -> None`;
  both raise `JournalError`.

- [ ] **Step 1: Write the failing test**

```python
"""Epoch journal (spec §6.3): form and the only allowed mutation."""

from __future__ import annotations

import dataclasses

import pytest

from governance.act_epochs import Epoch, JournalError, check_transition, parse_journal

A1 = "a" * 40
A2 = "b" * 40
LC = "c" * 40

ONE_OPEN = f"""\
schema: approval-policy-epochs/v1
epochs:
  - epoch: 1
    anchor: {A1}
"""

CLOSED_AND_OPEN = f"""\
schema: approval-policy-epochs/v1
epochs:
  - epoch: 1
    anchor: {A1}
    last_confirmed: {LC}
    valid_until: "2026-10-20T10:00:00Z"
    closed_reason: "issued to agent, devtools#000"
  - epoch: 2
    anchor: {A2}
"""


def test_parses_open_journal() -> None:
    (only,) = parse_journal(ONE_OPEN)
    assert only == Epoch(1, A1, None, None, None)
    assert not only.closed


def test_parses_closed_then_open() -> None:
    first, second = parse_journal(CLOSED_AND_OPEN)
    assert first.closed and not second.closed


@pytest.mark.parametrize(
    "text",
    [
        "schema: approval-policy-epochs/v1\nepochs: []\n",
        ONE_OPEN.replace("epoch: 1", "epoch: 2"),
        CLOSED_AND_OPEN.replace("    closed_reason: \"issued to agent, devtools#000\"\n", ""),
        CLOSED_AND_OPEN + f"  - epoch: 3\n    anchor: {A1}\n",
        ONE_OPEN.replace("approval-policy-epochs/v1", "approval-policy-epochs/v9"),
        ONE_OPEN.replace("epoch: 1", "epoch: true"),
        ONE_OPEN.replace("epoch: 1", "epoch: 1.0"),
    ],
    ids=["empty", "number-not-position", "half-closed", "two-open", "unknown-schema",
         "bool-number", "float-number"],
)
def test_refuses_malformed(text: str) -> None:
    with pytest.raises(JournalError):
        parse_journal(text)


def test_atomic_close_and_append_allowed() -> None:
    check_transition(parse_journal(ONE_OPEN), parse_journal(CLOSED_AND_OPEN))


def test_identity_transition_allowed() -> None:
    journal = parse_journal(CLOSED_AND_OPEN)
    check_transition(journal, journal)


def test_editing_closed_epoch_refused() -> None:
    prev = parse_journal(CLOSED_AND_OPEN)
    edited = (dataclasses.replace(prev[0], closed_reason="overwritten"), prev[1])
    with pytest.raises(JournalError):
        check_transition(prev, edited)


def test_moving_anchor_refused() -> None:
    prev = parse_journal(ONE_OPEN)
    with pytest.raises(JournalError):
        check_transition(prev, (dataclasses.replace(prev[0], anchor=A2),))


def test_deleting_epoch_refused() -> None:
    prev = parse_journal(CLOSED_AND_OPEN)
    with pytest.raises(JournalError):
        check_transition(prev, prev[:1])


def test_append_without_closing_refused() -> None:
    prev = parse_journal(ONE_OPEN)
    with pytest.raises(JournalError):
        check_transition(prev, (prev[0], Epoch(2, A2, None, None, None)))
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_act_epochs.py -v`
Expected: FAIL — `ModuleNotFoundError: governance.act_epochs`

- [ ] **Step 3: Write minimal implementation**

```python
"""Trust epoch journal `approval-policy-source/v2/epochs.yaml` (spec §6.3).

Epoch order — position in list; number must equal position. All epochs
except the last are closed (filled `last_confirmed`, `valid_until`,
`closed_reason`), the last is open. The only allowed mutation —
atomic transition: close the last open and add the next.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import yaml

SCHEMA = "approval-policy-epochs/v1"
_CLOSING = ("last_confirmed", "valid_until", "closed_reason")


class JournalError(ValueError):
    """Journal unreadable or transition disallowed → `unavailable`."""


@dataclass(frozen=True)
class Epoch:
    """One trust epoch."""

    epoch: int
    anchor: str
    last_confirmed: str | None = None
    valid_until: str | None = None
    closed_reason: str | None = None

    @property
    def closed(self) -> bool:
        """Epoch closed by human."""
        return self.last_confirmed is not None


def _epoch(raw: object, position: int) -> Epoch:
    if not isinstance(raw, dict) or set(raw) - {"epoch", "anchor", *_CLOSING}:
        raise JournalError(f"epoch #{position}: unknown form {raw!r}")
    number = raw.get("epoch")
    if type(number) is not int or number != position:
        raise JournalError(f"epoch #{position}: number {number!r} ≠ position (int)")
    anchor = raw.get("anchor")
    if not isinstance(anchor, str) or len(anchor) != 40:
        raise JournalError(f"epoch #{position}: anchor must be a full SHA")
    closing = [raw.get(key) for key in _CLOSING]
    if any(v is not None for v in closing) and not all(
        isinstance(v, str) and v for v in closing
    ):
        raise JournalError(f"epoch #{position}: partially closed")
    return Epoch(position, anchor, *closing)


def parse_journal(text: str) -> tuple[Epoch, ...]:
    """Parse and validate journal form."""
    data = yaml.safe_load(text)
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise JournalError(f"journal schema is not {SCHEMA}")
    raw = data.get("epochs")
    if not isinstance(raw, list) or not raw:
        raise JournalError("journal without epochs")
    epochs = tuple(_epoch(item, i) for i, item in enumerate(raw, start=1))
    if any(not e.closed for e in epochs[:-1]) or epochs[-1].closed:
        raise JournalError("exactly the last epoch must be open")
    return epochs


def check_transition(prev: tuple[Epoch, ...], new: tuple[Epoch, ...]) -> None:
    """Verify new journal version against previous (CI and every consumer)."""
    if new == prev:
        return
    if len(new) != len(prev) + 1 or new[: len(prev) - 1] != prev[:-1]:
        raise JournalError("only allowed: closing last epoch + new epoch")
    closed, last = new[len(prev) - 1], prev[-1]
    reopened = replace(closed, last_confirmed=None, valid_until=None, closed_reason=None)
    if reopened != last or not closed.closed:
        raise JournalError("closure must change only closing fields")
    if new[-1].closed:
        raise JournalError("added epoch must be open")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_act_epochs.py -v`
Expected: PASS (13 tests)

- [ ] **Step 5: Commit**

```bash
git add governance/act_epochs.py tests/test_act_epochs.py
git commit -m "feat(act): trust epoch journal — form and atomic transition (§6.3)"
```

### Task 3: Unified Equal-Timestamp Rule (`Clock`, enumeration §8.2)

**Files:**
- Create: `governance/act_time.py`
- Test: `tests/test_act_time.py`

**Interfaces:**
- Produces: `parse_ts(value: str) -> datetime`; `EventKey = tuple[str, str]`;
  `Clock(t: datetime, before: frozenset[EventKey])` with `.precedes(key, stamp) -> bool`;
  `Ambiguous` (frozen, `reason="ambiguous_event_order"`); `Unavailable(reason: str)` —
  common type "fact not established" for all `act_*`; `MAX_GROUP = 8`;
  `before_sets(group, requires) -> list[frozenset[EventKey]]`;
  `resolve(t, group, requires, decide) -> R | Ambiguous`.

Enumeration equivalence: decision outcome depends only on **which** group events
precede delivery — events before T are ordered by their own deterministic rules
(reviews of one login — `review_id`, §5.3; activations — first-parent). Therefore all linear orders
of G project onto «before delivery» sets, downward closed by dependencies **within the group**:
dependency on an event outside the group is already ordered by its own timestamp (it is before T —
an event cannot depend on a later one). Test `test_matches_brute_force_linear_orders`
proves set equality (spec §8.2 item 4).

**Verdicts** are compared: outcomes — frozen dataclasses with witness fields declared as
`field(compare=False)`. With a single verdict the outcome of the "all group events before delivery"
order is returned (the full set is always allowed) — its witness is valid in at least one allowed order.

- [ ] **Step 1: Write the failing test**

```python
"""§8.2: same-second events have no order; enumeration of compatible orders."""

from __future__ import annotations

import itertools
import random
from dataclasses import dataclass, field

from governance.act_time import (
    MAX_GROUP,
    Ambiguous,
    Clock,
    before_sets,
    parse_ts,
    resolve,
)

T = "2026-10-12T10:00:00Z"
APPROVE = ("review", "1")
DISMISS = ("dismissal", "1")


def test_parse_ts_normalises_forms() -> None:
    assert parse_ts("2026-10-12T10:00:00Z") == parse_ts("2026-10-12T10:00:00.700+00:00")


def test_clock_orders_by_stamp_then_membership() -> None:
    clock = Clock(parse_ts(T), frozenset({APPROVE}))
    assert clock.precedes(("x", "1"), parse_ts("2026-10-12T09:59:59Z"))
    assert not clock.precedes(("x", "1"), parse_ts("2026-10-12T10:00:01Z"))
    assert clock.precedes(APPROVE, parse_ts(T))
    assert not clock.precedes(DISMISS, parse_ts(T))


def test_before_sets_respect_dependencies() -> None:
    sets = before_sets([APPROVE, DISMISS], {DISMISS: frozenset({APPROVE})})
    assert frozenset({DISMISS}) not in sets
    assert len(sets) == 3


def test_dependency_outside_group_is_satisfied() -> None:
    """Approve before T (outside group), dismissal at T — "dismissal before delivery" is valid."""
    sets = before_sets([DISMISS], {DISMISS: frozenset({APPROVE})})
    assert frozenset({DISMISS}) in sets


@dataclass(frozen=True)
class _Verdict:
    verdict: str
    witness: str = field(compare=False, default="")


def test_same_verdict_different_witness_not_ambiguous() -> None:
    """Alice and Bob approve in advance; Alice's dismissal at T — act holds in any order."""
    d_alice = ("dismissal", "alice")

    def decide(clock: Clock) -> _Verdict:
        return _Verdict("accepted", "bob" if d_alice in clock.before else "alice")

    result = resolve(parse_ts(T), [d_alice], {}, decide)
    assert result == _Verdict("accepted")
    assert isinstance(result, _Verdict) and result.witness == "bob"


def _brute(group, requires):
    seen = set()
    for order in itertools.permutations([*group, "D"]):
        pos = {e: i for i, e in enumerate(order)}
        if all(pos[p] < pos[e] for e, ps in requires.items() for p in ps):
            seen.add(frozenset(e for e in group if pos[e] < pos["D"]))
    return seen


def test_matches_brute_force_linear_orders() -> None:
    rng = random.Random(7)
    outside = ("e", "outside")
    for _ in range(40):
        group = [("e", str(i)) for i in range(rng.randint(0, 5))]
        requires = {
            e: frozenset(p for p in [outside, *group[:i]] if rng.random() < 0.3)
            for i, e in enumerate(group)
        }
        inside = {e: ps - {outside} for e, ps in requires.items()}
        assert set(before_sets(group, requires)) == _brute(group, inside)


def test_single_outcome_accepted() -> None:
    assert resolve(parse_ts(T), [APPROVE], {}, lambda clock: "ok") == "ok"


def test_differing_outcomes_ambiguous() -> None:
    result = resolve(parse_ts(T), [APPROVE], {}, lambda clock: APPROVE in clock.before)
    assert result == Ambiguous()


def test_two_dismissals_same_second_ambiguous() -> None:
    """Case #49: both dismissals at T — there exists an order "both before T" (no act)."""
    d_alice, d_bob = ("dismissal", "alice"), ("dismissal", "bob")

    def decide(clock: Clock) -> bool:
        return not ({d_alice, d_bob} <= clock.before)

    assert resolve(parse_ts(T), [d_alice, d_bob], {}, decide) == Ambiguous()


def test_group_over_cap_ambiguous_without_deciding() -> None:
    group = [("e", str(i)) for i in range(MAX_GROUP)]  # + delivery = 9

    def explode(clock: Clock) -> str:
        raise AssertionError("enumeration must not execute")

    assert resolve(parse_ts(T), group, {}, explode) == Ambiguous()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_act_time.py -v`
Expected: FAIL — `ModuleNotFoundError: governance.act_time`

- [ ] **Step 3: Write minimal implementation**

```python
"""Unified equal-timestamp ambiguity rule (spec §8.2).

Forge timestamps have second precision; events with the same timestamp have
no order. Every "before T?" comparison in all act checks goes through
`Clock.precedes`: an event with timestamp T is considered to precede delivery
exactly when its key belongs to the considered `before` set.
`resolve` enumerates all valid sets and accepts the outcome only if it is unique.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import combinations

EventKey = tuple[str, str]
MAX_GROUP = 8
AMBIGUOUS = "ambiguous_event_order"


def parse_ts(value: str) -> datetime:
    """Forge timestamp → aware UTC with sub-second parts dropped."""
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError(f"timestamp without timezone: {value!r}")
    return stamp.astimezone(UTC).replace(microsecond=0)


@dataclass(frozen=True)
class Ambiguous:
    """Verdicts differ across allowed orders → `unavailable`."""

    reason: str = AMBIGUOUS


@dataclass(frozen=True)
class Unavailable:
    """Fact not established: no decision made, request stays open."""

    reason: str


@dataclass(frozen=True)
class Clock:
    """Moment T and the chosen set of group events standing before delivery."""

    t: datetime
    before: frozenset[EventKey] = frozenset()

    def precedes(self, key: EventKey, stamp: datetime) -> bool:
        """Event `key` with timestamp `stamp` precedes delivery."""
        return stamp < self.t or (stamp == self.t and key in self.before)


def before_sets(
    group: Sequence[EventKey], requires: Mapping[EventKey, frozenset[EventKey]]
) -> list[frozenset[EventKey]]:
    """All group event sets, downward closed by group dependencies.

    Dependency on an event outside the group is satisfied: it is ordered by its
    own timestamp. Result order — ascending by size; last — full set.
    """
    members = frozenset(group)
    found: list[frozenset[EventKey]] = []
    for size in range(len(group) + 1):
        for combo in combinations(group, size):
            chosen = frozenset(combo)
            if all(requires.get(e, frozenset()) & members <= chosen for e in chosen):
                found.append(chosen)
    return found


def resolve[R: Hashable](
    t: datetime,
    group: Sequence[EventKey],
    requires: Mapping[EventKey, frozenset[EventKey]],
    decide: Callable[[Clock], R],
) -> R | Ambiguous:
    """Outcome per §8.2: single verdict or `Ambiguous`.

    Returns the outcome of the full set — witness of one allowed order;
    outcome equality ignores witnesses.
    """
    if len(group) + 1 > MAX_GROUP:
        return Ambiguous()
    outcomes = [decide(Clock(t, before)) for before in before_sets(group, requires)]
    if len(set(outcomes)) != 1:
        return Ambiguous()
    return outcomes[-1]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_act_time.py -v`
Expected: PASS (11 tests)

- [ ] **Step 5: Commit**

```bash
git add governance/act_time.py tests/test_act_time.py
git commit -m "feat(act): unified equal-timestamp rule — Clock and group enumeration (§8.2)"
```

### Task 4: Pinned Policy Set

**Files:**
- Create: `governance/act_policy.py`
- Test: `tests/test_act_policy.py`

**Interfaces:**
- Consumes: `steward.gatecheck.approval.ApprovalPolicy`, `classify_actor` (already in steward pin
  `b77ee0d`).
- Produces: `POLICY_FILES: tuple[str, ...]`; `PolicySet(activation_commit, approvers,
  mergers, modes, humans, agents, files_sha256)`; `parse_policy_set(activation_commit: str,
  files: Mapping[str, bytes]) -> PolicySet` (raises `PolicyError`);
  `classify(ps: PolicySet, login: str, type_hint: str | None) -> str`
  (`human|agent|unknown`); `mode_for(ps, product: str) -> str | None`.

- [ ] **Step 1: Write the failing test**

Shared set fixtures — `tests/act_cases.py` (pattern of `tests/approval_request_cases.py`):

```python
"""Shared fixtures for act_* tests: policy set on one commit."""


def code(outcome: object) -> str:
    """Refusal code or outcome type name — for exact asserts (code outside `==`)."""
    return getattr(outcome, "code", type(outcome).__name__)


COMMIT = "d" * 40
FILES = {
    "policy/approvers.env": (
        b"AUTHORIZED_APPROVER_ACCOUNTS=alice\n"
        b"AUTHORIZED_MERGER_ACCOUNTS=df-reviewer[bot]\n"
    ),
    "policy/modes.yaml": (
        b"schema: approval-policy-modes/v1\n"
        b"modes:\n  owner/product-a: merge\n  owner/product-b: review\n"
    ),
    "policy/actors.yaml": (
        b"version: 1\nhuman_identities: [github:alice]\n"
        b"agent_identities: [github:df-reviewer, github:ai-prosto]\n"
    ),
}
```

`tests/test_act_policy.py`:

```python
"""Policy set from one activation_commit (spec §6, Q3, Q8)."""

from __future__ import annotations

import pytest

from governance.act_policy import PolicyError, classify, mode_for, parse_policy_set
from tests.act_cases import COMMIT, FILES


def test_parses_whole_set() -> None:
    ps = parse_policy_set(COMMIT, FILES)
    assert ps.approvers == frozenset({"alice"})
    assert ps.mergers == frozenset({"df-reviewer[bot]"})
    assert mode_for(ps, "owner/product-b") == "review"
    assert mode_for(ps, "owner/unknown") is None
    assert set(ps.files_sha256) == set(FILES)


def test_classification_uses_set_not_local_copy() -> None:
    pytest.importorskip("steward")
    ps = parse_policy_set(COMMIT, FILES)
    assert classify(ps, "alice", "User") == "human"
    assert classify(ps, "ai-prosto", "User") == "agent"
    assert classify(ps, "stranger", "User") == "unknown"


def test_merger_bot_forms_agree() -> None:
    """Review Focus 2: `slug[bot]` (REST) and `slug` (GraphQL) — same identity."""
    pytest.importorskip("steward")
    ps = parse_policy_set(COMMIT, FILES)
    assert classify(ps, "df-reviewer[bot]", "Bot") == classify(ps, "df-reviewer", "Bot")


def test_intersection_of_humans_and_agents_refused() -> None:
    files = dict(FILES)
    files["policy/actors.yaml"] = (
        b"version: 1\nhuman_identities: [github:alice]\n"
        b"agent_identities: [github:alice]\n"
    )
    with pytest.raises(PolicyError, match="intersection"):
        parse_policy_set(COMMIT, files)


@pytest.mark.parametrize("missing", sorted(FILES))
def test_missing_file_refused(missing: str) -> None:
    files = {k: v for k, v in FILES.items() if k != missing}
    with pytest.raises(PolicyError):
        parse_policy_set(COMMIT, files)


def test_unknown_mode_value_refused() -> None:
    files = dict(FILES)
    files["policy/modes.yaml"] = (
        b"schema: approval-policy-modes/v1\nmodes:\n  owner/product-a: maybe\n"
    )
    with pytest.raises(PolicyError):
        parse_policy_set(COMMIT, files)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run --group governance pytest tests/test_act_policy.py -v`
Expected: FAIL — `ModuleNotFoundError: governance.act_policy`

Run (contract without group): `uv run pytest tests/test_act_policy.py -v` — after implementation
classification tests are `SKIPPED (steward)`, the rest PASS.

- [ ] **Step 3: Write minimal implementation**

```python
"""Pinned policy set for the `review/v1` act (spec §6, Q3, Q8).

Approvers, mergers, product modes and actor classification are read
from ONE source activation commit. Local copies of actor policy
(`contracts/steward-actor-policy/v1`, `steward/profiles/…`) this module does not
read under any circumstances. `files_sha256` — integrity check of
the read set, not version identity.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass

import yaml

from governance import ssot_env

APPROVERS_FILE = "policy/approvers.env"
MODES_FILE = "policy/modes.yaml"
ACTORS_FILE = "policy/actors.yaml"
POLICY_FILES = (APPROVERS_FILE, MODES_FILE, ACTORS_FILE)
MODES_SCHEMA = "approval-policy-modes/v1"
MODES = ("merge", "review")


class PolicyError(ValueError):
    """Policy set is incomplete or contradictory → refusal (`unavailable`)."""


@dataclass(frozen=True)
class PolicySet:
    """Policy on one `activation_commit`."""

    activation_commit: str
    approvers: frozenset[str]
    mergers: frozenset[str]
    modes: Mapping[str, str]
    humans: frozenset[str]
    agents: frozenset[str]
    files_sha256: Mapping[str, str]


def _accounts(text: str, key: str) -> frozenset[str]:
    lines = ssot_env.definition_lines(text, key)
    if len(lines) != 1:
        raise PolicyError(f"{APPROVERS_FILE}: {key} — expected exactly one line")
    accounts = frozenset(p.strip() for p in lines[0].split(",") if p.strip())
    if not accounts:
        raise PolicyError(f"{APPROVERS_FILE}: {key} is empty")
    return accounts


def _modes(text: str) -> dict[str, str]:
    data = yaml.safe_load(text)
    if not isinstance(data, dict) or data.get("schema") != MODES_SCHEMA:
        raise PolicyError(f"{MODES_FILE}: schema is not {MODES_SCHEMA}")
    modes = data.get("modes")
    if not isinstance(modes, dict) or any(
        not isinstance(k, str) or v not in MODES for k, v in modes.items()
    ):
        raise PolicyError(f"{MODES_FILE}: modes — mapping repo → merge|review")
    return dict(modes)


def _identities(data: dict, field: str) -> frozenset[str]:
    value = data.get(field)
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise PolicyError(f"{ACTORS_FILE}: {field} — list of strings")
    return frozenset(value)


def parse_policy_set(activation_commit: str, files: Mapping[str, bytes]) -> PolicySet:
    """Parse set; any missing file or contradiction — `PolicyError`."""
    missing = [name for name in POLICY_FILES if name not in files]
    if missing:
        raise PolicyError(f"in {activation_commit} missing {', '.join(missing)}")
    text = {name: files[name].decode("utf-8") for name in POLICY_FILES}
    actors = yaml.safe_load(text[ACTORS_FILE])
    if not isinstance(actors, dict) or actors.get("version") != 1:
        raise PolicyError(f"{ACTORS_FILE}: expected version: 1")
    humans = _identities(actors, "human_identities")
    agents = _identities(actors, "agent_identities")
    if humans & agents:
        raise PolicyError(f"{ACTORS_FILE}: intersection human/agent {sorted(humans & agents)}")
    return PolicySet(
        activation_commit,
        _accounts(text[APPROVERS_FILE], "AUTHORIZED_APPROVER_ACCOUNTS"),
        _accounts(text[APPROVERS_FILE], "AUTHORIZED_MERGER_ACCOUNTS"),
        _modes(text[MODES_FILE]),
        humans,
        agents,
        {name: hashlib.sha256(files[name]).hexdigest() for name in POLICY_FILES},
    )


def _identity(login: str) -> str:
    return f"github:{login.removesuffix('[bot]')}"


def classify(ps: PolicySet, login: str, type_hint: str | None) -> str:
    """Actor class per set (steward `classify_actor`): human|agent|unknown."""
    from steward.gatecheck.approval import ApprovalPolicy, classify_actor

    policy = ApprovalPolicy(1, ps.humans, ps.agents)
    return classify_actor(_identity(login), type_hint, policy)


def mode_for(ps: PolicySet, product: str) -> str | None:
    """`ACT_MODE[product]`; no entry — `None` (no default mode)."""
    return ps.modes.get(product)


def same_login(a: str, b: str) -> bool:
    """Logins equal up to bot form (`slug[bot]` ≡ `slug`)."""
    return a.removesuffix("[bot]") == b.removesuffix("[bot]")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run --group governance pytest tests/test_act_policy.py -v`
Expected: PASS (9 tests)

- [ ] **Step 5: Commit**

```bash
git add governance/act_policy.py tests/test_act_policy.py tests/act_cases.py
git commit -m "feat(act): pinned policy set — approvers, mergers, modes, actors"
```

### Task 5: Node Request Manifest `review/v1`

**Files:**
- Create: `governance/act_request.py`
- Test: `tests/test_act_request.py`

**Interfaces:**
- Produces: `ACT_REVIEW_V1 = "review/v1"`; `PolicyPin(repo, branch, activation_commit,
  files_sha256)`; `NodeEntry(path, content_hash, generation)`;
  `NodeRequest(request_id, ws_id, product, nodes: Mapping[str, NodeEntry], upstream_pins,
  policy: PolicyPin)`; `manifest_path(ws_id, request_id) -> str`;
  `render_manifest(req) -> str`; `parse_manifest(text) -> NodeRequest` (raises
  `RequestError`); `ledger_view(req) -> dict` (request fields in `run.json`);
  `mirror_mismatch(req, request_key: str, ledger_op: dict, pr_body: str) -> str | None`.

`upstream_pins` is mandatory for **every** node (empty mapping is only allowed for a node with no
upstream in DAG — this is verified by Task 13 against the DAG); missing key — refusal, not «no dependencies».

- [ ] **Step 1: Write the failing test**

```python
"""Node request manifest in the approved commit (spec §2, §7)."""

from __future__ import annotations

import pytest

from governance.act_request import (
    NodeEntry,
    NodeRequest,
    PolicyPin,
    RequestError,
    ledger_view,
    manifest_path,
    mirror_mismatch,
    parse_manifest,
    render_manifest,
)

PIN = PolicyPin("owner/approval-policy", "main", "e" * 40, {"policy/approvers.env": "1" * 64})
REQ = NodeRequest(
    request_id="approve-2-1-1",
    ws_id="ws-7",
    product="owner/product-b",
    nodes={"requirements": NodeEntry("workstreams/ws-7/requirements.md", "f" * 40, 3)},
    upstream_pins={"requirements": {"charter": "a" * 40}},
    policy=PIN,
)


def test_round_trip() -> None:
    assert parse_manifest(render_manifest(REQ)) == REQ


def test_path_is_inside_workstream() -> None:
    assert manifest_path("ws-7", "approve-2-1-1") == (
        "workstreams/ws-7/approvals/requests/approve-2-1-1.yaml"
    )


def test_unknown_act_refused_before_anything_else() -> None:
    text = render_manifest(REQ).replace("act: review/v1", "act: review/v2")
    with pytest.raises(RequestError, match="review/v2"):
        parse_manifest(text)


def test_manifest_without_nodes_refused() -> None:
    """Review Focus 4: empty request does not pass D2 vacuously."""
    empty = NodeRequest(REQ.request_id, REQ.ws_id, REQ.product, {}, {}, PIN)
    with pytest.raises(RequestError, match="node"):
        parse_manifest(render_manifest(empty))


BODY = f"act: review/v1\npolicy-activation: {PIN.activation_commit}\n"


def test_mirror_matches() -> None:
    assert mirror_mismatch(REQ, "approve-2-1-1", ledger_view(REQ), BODY) is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("policy", {**PIN.as_record(), "activation_commit": "0" * 40}),
        ("content_hashes", {"requirements": "0" * 40}),
        ("upstream_pins", {"requirements": {}}),
        ("generations", {"requirements": 9}),
        ("act", None),
    ],
)
def test_mirror_rewritten_field_detected(field: str, value: object) -> None:
    """Acceptance #13: any rewritten mirror in run.json — refusal."""
    op = {**ledger_view(REQ), field: value}
    assert field in (mirror_mismatch(REQ, "approve-2-1-1", op, BODY) or "")


@pytest.mark.parametrize(
    "extra",
    ["act: merge\n", f"policy-activation: {'0' * 40}\n", "act: review/v1\n"],
    ids=["contradicting-act", "contradicting-pin", "duplicate-same"],
)
def test_body_duplicates_detected(extra: str) -> None:
    """Body mirror: each key exactly once and equal to manifest."""
    assert mirror_mismatch(REQ, "approve-2-1-1", ledger_view(REQ), BODY + extra)


def test_mirror_other_request_key_detected() -> None:
    assert mirror_mismatch(REQ, "approve-9-9-9", ledger_view(REQ), BODY)


def test_missing_upstream_pins_refused() -> None:
    text = render_manifest(REQ).replace("upstream_pins:", "upstream_pinz:")
    with pytest.raises(RequestError, match="upstream"):
        parse_manifest(text)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_act_request.py -v`
Expected: FAIL — `ModuleNotFoundError: governance.act_request`

- [ ] **Step 3: Write minimal implementation**

```python
"""Node request manifest `review/v1` (spec §2, §7).

The request is written INSIDE the approved commit:
`workstreams/<ws-id>/approvals/requests/<request-id>.yaml`. It is
the sole source of mode and pins; `run.json`, PR body and envelope —
mirrors, divergence from manifest — refusal. Unknown act version —
refusal before any computation.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import yaml

SCHEMA = "node-approval-request/v1"
ACT_REVIEW_V1 = "review/v1"


class RequestError(ValueError):
    """Manifest unreadable or wrong form → refusal without approval."""


@dataclass(frozen=True)
class PolicyPin:
    """Single policy set pin (§6)."""

    repo: str
    branch: str
    activation_commit: str
    files_sha256: Mapping[str, str]

    def as_record(self) -> dict[str, object]:
        """Form for manifest and ledger."""
        return {
            "repo": self.repo,
            "branch": self.branch,
            "activation_commit": self.activation_commit,
            "files_sha256": dict(self.files_sha256),
        }


@dataclass(frozen=True)
class NodeEntry:
    """Request node: path, hash of approved bytes (`self_hash`), generation."""

    path: str
    content_hash: str
    generation: int


@dataclass(frozen=True)
class NodeRequest:
    """Node request as stored in the approved commit."""

    request_id: str
    ws_id: str
    product: str
    nodes: Mapping[str, NodeEntry]
    upstream_pins: Mapping[str, Mapping[str, str]]
    policy: PolicyPin


def manifest_path(ws_id: str, request_id: str) -> str:
    """Manifest path in the product repo."""
    return f"workstreams/{ws_id}/approvals/requests/{request_id}.yaml"


def render_manifest(req: NodeRequest) -> str:
    """Manifest YAML; key order is fixed for a stable diff."""
    data = {
        "schema": SCHEMA,
        "act": ACT_REVIEW_V1,
        "request_id": req.request_id,
        "ws_id": req.ws_id,
        "product": req.product,
        "nodes": {
            node: {"path": e.path, "content_hash": e.content_hash,
                   "generation": e.generation}
            for node, e in sorted(req.nodes.items())
        },
        "upstream_pins": {n: dict(p) for n, p in sorted(req.upstream_pins.items())},
        "policy": req.policy.as_record(),
    }
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


def _node(name: str, raw: object) -> NodeEntry:
    if not isinstance(raw, dict):
        raise RequestError(f"node {name}: unknown form")
    path, digest, gen = raw.get("path"), raw.get("content_hash"), raw.get("generation")
    if not isinstance(path, str) or not isinstance(digest, str):
        raise RequestError(f"node {name}: missing path/content_hash")
    if not isinstance(gen, int) or gen < 1:
        raise RequestError(f"node {name}: generation — integer ≥ 1")
    return NodeEntry(path, digest, gen)


def _pin(raw: object) -> PolicyPin:
    if not isinstance(raw, dict):
        raise RequestError("policy: no pin")
    files = raw.get("files_sha256")
    fields = [raw.get(k) for k in ("repo", "branch", "activation_commit")]
    if not all(isinstance(v, str) and v for v in fields) or not isinstance(files, dict):
        raise RequestError("policy: incomplete pin")
    return PolicyPin(*fields, dict(files))  # type: ignore[arg-type]


def parse_manifest(text: str) -> NodeRequest:
    """Parse manifest; act is checked FIRST."""
    data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise RequestError("manifest is not a mapping")
    if data.get("act") != ACT_REVIEW_V1:
        raise RequestError(f"unknown act version: {data.get('act')!r}")
    if data.get("schema") != SCHEMA:
        raise RequestError(f"manifest schema is not {SCHEMA}")
    nodes_raw = data.get("nodes")
    if not isinstance(nodes_raw, dict) or not nodes_raw:
        raise RequestError("request has no nodes")
    ids = [data.get(k) for k in ("request_id", "ws_id", "product")]
    if not all(isinstance(v, str) and v for v in ids):
        raise RequestError("missing request_id/ws_id/product")
    pins = data.get("upstream_pins")
    if not isinstance(pins, dict) or set(pins) != set(nodes_raw):
        raise RequestError("upstream_pins must list every node in the request")
    if not all(isinstance(p, dict) for p in pins.values()):
        raise RequestError("upstream_pins: node value must be a mapping")
    return NodeRequest(
        *ids,  # type: ignore[arg-type]
        nodes={str(n): _node(str(n), raw) for n, raw in nodes_raw.items()},
        upstream_pins={str(n): dict(p) for n, p in pins.items()},
        policy=_pin(data.get("policy")),
    )


def ledger_view(req: NodeRequest) -> dict[str, object]:
    """Request fields in `run.json` — manifest mirror."""
    return {
        "act": ACT_REVIEW_V1,
        "nodes": sorted(req.nodes),
        "content_hashes": {n: e.content_hash for n, e in req.nodes.items()},
        "generations": {n: e.generation for n, e in req.nodes.items()},
        "upstream_pins": {n: dict(p) for n, p in req.upstream_pins.items()},
        "policy": req.policy.as_record(),
    }


def mirror_mismatch(
    req: NodeRequest, request_key: str, ledger_op: dict, pr_body: str
) -> str | None:
    """First mirror divergence (`run.json`, PR body) from manifest or `None`."""
    if request_key != req.request_id:
        return f"request key {request_key} ≠ manifest request_id {req.request_id}"
    for field, value in ledger_view(req).items():
        got = ledger_op.get(field)
        if field == "nodes":
            got = sorted(got or [])
        if got != value:
            return f"run.json: {field} diverges from manifest"
    expected = {"act": ACT_REVIEW_V1, "policy-activation": req.policy.activation_commit}
    for key, value in expected.items():
        found = [
            line.split(":", 1)[1].strip()
            for line in pr_body.splitlines()
            if line.split(":", 1)[0].strip() == key and ":" in line
        ]
        if found != [value]:
            return f"PR body: {key} — expected exactly one line {value!r}, got {found!r}"
    return None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_act_request.py -v`
Expected: PASS (15 tests)

- [ ] **Step 5: Commit**

```bash
git add governance/act_request.py tests/test_act_request.py
git commit -m "feat(act): node request manifest review/v1 and mirror verification (§2, §7)"
```

### Task 5a: Versioned Node Self-Hash Projection (§7)

**Files:**
- Create: `governance/act_projection.py`
- Test: `tests/test_act_projection.py`

**Interfaces:**
- Consumes: `governance.node_approval.APPROVAL_ENVELOPE_KEYS`, `self_hash`;
  `governance.frontmatter.split_frontmatter`, `join_frontmatter`;
  `governance.stale_adapter.blob_sha1`.
- Produces: `REVIEW_V1_STAMP_KEYS`; `self_hash_v(text: str, act: str | None) -> str`
  (raises `ProjectionError` for unknown version **before** text parsing). `act=None` — legacy,
  byte-identical result to `node_approval.self_hash` (old evidence is not
  rehashed). Task 13 computes `head_self_hashes` only through `self_hash_v`.

- [ ] **Step 1: Write the failing test**

```python
"""Self-hash projections by act version (spec §7)."""

from __future__ import annotations

import pytest

from governance import act_projection
from governance.act_projection import ProjectionError, self_hash_v
from governance.node_approval import self_hash

NODE = "---\nid: requirements\nstatus: draft\nversion: 2\n---\nNode body.\n"
STAMPED = (
    "---\nid: requirements\nstatus: draft\nversion: 2\napproval_act: review/v1\n"
    "approval_review_id: '11'\ndelivered_by: df-reviewer[bot]\n"
    "delivered_at: '2026-10-12T10:00:00Z'\n---\nNode body.\n"
)


def test_legacy_projection_unchanged() -> None:
    assert self_hash_v(NODE, None) == self_hash(NODE)


def test_review_v1_hash_same_before_and_after_stamp() -> None:
    assert self_hash_v(NODE, "review/v1") == self_hash_v(STAMPED, "review/v1")


@pytest.mark.parametrize("marker", ["review/v9", "merge"])
def test_foreign_marker_in_node_refused(marker: str) -> None:
    """Marker in frontmatter is unknown or contradicts manifest — refusal before hash."""
    with pytest.raises(ProjectionError):
        self_hash_v(STAMPED.replace("approval_act: review/v1", f"approval_act: {marker}"),
                    "review/v1")


def test_unknown_act_refused_before_parsing(monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(text: str) -> tuple[dict, str]:
        raise AssertionError("text must not be parsed")

    monkeypatch.setattr(act_projection, "split_frontmatter", explode)
    with pytest.raises(ProjectionError, match="review/v9"):
        self_hash_v(NODE, "review/v9")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_act_projection.py -v`
Expected: FAIL — `ModuleNotFoundError: governance.act_projection`

- [ ] **Step 3: Write minimal implementation**

```python
"""Node self-hash projections by act version (spec §7).

Each version has its own set of excluded fields. Invariant: hash before
stamp = hash after stamp. Unknown version — refusal before computation.
"""

from __future__ import annotations

from governance.frontmatter import join_frontmatter, split_frontmatter
from governance.node_approval import APPROVAL_ENVELOPE_KEYS
from governance.stale_adapter import blob_sha1

REVIEW_V1_STAMP_KEYS = (
    "approval_act",
    "approval_review_id",
    "delivered_by",
    "delivered_at",
)
_EXCLUDED: dict[str | None, tuple[str, ...]] = {
    None: APPROVAL_ENVELOPE_KEYS,
    "review/v1": APPROVAL_ENVELOPE_KEYS + REVIEW_V1_STAMP_KEYS,
}


class ProjectionError(ValueError):
    """Unknown act version — hash not computed."""


def self_hash_v(text: str, act: str | None) -> str:
    """Hash of the node's own part in the `act` version projection.

    Marker `approval_act` in frontmatter, if present, must be a known
    version and match `act` (mode from manifest) — otherwise refusal before hash.
    Absence of stamp is allowed (node before finalization).
    """
    if act not in _EXCLUDED:
        raise ProjectionError(f"unknown act version: {act!r}")
    meta, body = split_frontmatter(text)
    marker = meta.get("approval_act")
    if marker is not None and (marker not in _EXCLUDED or marker != act):
        raise ProjectionError(f"node marker {marker!r} ≠ request mode {act!r}")
    for key in _EXCLUDED[act]:
        meta.pop(key, None)
    return blob_sha1(join_frontmatter(meta, body))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_act_projection.py tests/test_governance_node_approval.py -v`
Expected: PASS (5 new + existing without changes)

- [ ] **Step 5: Commit**

```bash
git add governance/act_projection.py tests/test_act_projection.py
git commit -m "feat(act): versioned node self-hash projection, refusal before hash (§7)"
```

### Task 6: Mode Admission (§10)

**Files:**
- Create: `governance/act_admission.py`
- Test: `tests/test_act_admission.py`

**Interfaces:**
- Consumes: `Clock` (Task 3); `ACT_REVIEW_V1` (Task 5).
- Produces: `ModeEvent(key: EventKey, at: datetime, mode: str)` — activation changing
  `ACT_MODE[P]`, in first-parent order; `Admitted(reader: str)` with `reader ∈
  {"legacy", "merge", "review"}`; `Refused(reason: str)` — established refusal;
  `admit(request_act: str | None, mode_history: Sequence[ModeEvent], clock: Clock)
  -> Admitted | Refused | Unavailable` — reverse switch `review → merge` gives
  `Unavailable` (spec §10: policy invalid for act until corrected, request stays alive).

- [ ] **Step 1: Write the failing test**

```python
"""Unified mode admission before reader selection (spec §10, R4-4)."""

from __future__ import annotations

from governance.act_admission import Admitted, ModeEvent, Refused, admit
from governance.act_time import Clock, Unavailable, parse_ts

T = parse_ts("2026-10-12T10:00:00Z")
EARLY = parse_ts("2026-10-01T00:00:00Z")
LATE = parse_ts("2026-10-20T00:00:00Z")
M_MERGE = ModeEvent(("activation", "m1"), EARLY, "merge")
M_REVIEW = ModeEvent(("activation", "m2"), parse_ts("2026-10-05T00:00:00Z"), "review")


def test_before_first_mode_entry_is_legacy() -> None:
    late_mode = ModeEvent(("activation", "m1"), LATE, "merge")
    assert admit(None, [late_mode], Clock(T)) == Admitted("legacy")


def test_marker_before_first_mode_entry_refused() -> None:
    assert isinstance(admit("review/v1", [], Clock(T)), Refused)


def test_merge_mode_admits_only_unmarked() -> None:
    assert admit(None, [M_MERGE], Clock(T)) == Admitted("merge")
    assert isinstance(admit("review/v1", [M_MERGE], Clock(T)), Refused)


def test_review_mode_admits_only_marked() -> None:
    """Case #24: v1 request after review activation — refusal."""
    assert admit("review/v1", [M_MERGE, M_REVIEW], Clock(T)) == Admitted("review")
    assert isinstance(admit(None, [M_MERGE, M_REVIEW], Clock(T)), Refused)


def test_reverse_switch_unavailable() -> None:
    """Case #26: review → merge in v1 not supported — unavailable, not refusal."""
    back = ModeEvent(("activation", "m3"), parse_ts("2026-10-06T00:00:00Z"), "merge")
    result = admit(None, [M_MERGE, M_REVIEW, back], Clock(T))
    assert isinstance(result, Unavailable) and "reverse" in result.reason


def test_removed_mode_entry_refused() -> None:
    removed = ModeEvent(("activation", "m3"), parse_ts("2026-10-06T00:00:00Z"), "")
    result = admit(None, [M_MERGE, removed], Clock(T))
    assert isinstance(result, Refused) and "absent" in result.reason


def test_mode_activation_in_delivery_second_uses_clock() -> None:
    same = ModeEvent(("activation", "m2"), T, "review")
    before = Clock(T, frozenset({same.key}))
    assert admit(None, [M_MERGE, same], Clock(T)) == Admitted("merge")
    assert isinstance(admit(None, [M_MERGE, same], before), Refused)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_act_admission.py -v`
Expected: FAIL — `ModuleNotFoundError: governance.act_admission`

- [ ] **Step 3: Write minimal implementation**

```python
"""Act mode admission — before reader selection, for both paths (spec §10).

`mode_history` — source activations that changed `ACT_MODE[P]`, in
first-parent order; the first of them — "P mode activation" (legacy epoch boundary).
Equal second with delivery resolved via `Clock` (§8.2) — caller
enumerates orders via `act_time.resolve`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from governance.act_request import ACT_REVIEW_V1
from governance.act_time import Clock, EventKey, Unavailable


@dataclass(frozen=True)
class ModeEvent:
    """Activation that set `ACT_MODE[P] = mode`."""

    key: EventKey
    at: datetime
    mode: str


@dataclass(frozen=True)
class Admitted:
    """Which reader checks delivery."""

    reader: str


@dataclass(frozen=True)
class Refused:
    """Admission refusal with reason."""

    reason: str


def admit(
    request_act: str | None, mode_history: Sequence[ModeEvent], clock: Clock
) -> Admitted | Refused | Unavailable:
    """Steps 1–5 admission §10."""
    effective = [e for e in mode_history if clock.precedes(e.key, e.at)]
    if not effective:
        if request_act is None:
            return Admitted("legacy")
        return Refused("review/v1 request before first ACT_MODE entry for product")
    modes = [e.mode for e in effective]
    if modes[-1] not in ("merge", "review"):
        return Refused("ACT_MODE for product absent or unknown")
    if "review" in modes and modes[-1] != "review":
        return Unavailable("reverse switch review → merge not supported")
    if modes[-1] == "merge":
        if request_act is None:
            return Admitted("merge")
        return Refused("ACT_MODE=merge: only unmarked request is allowed")
    if request_act == ACT_REVIEW_V1:
        return Admitted("review")
    return Refused(f"ACT_MODE=review: request {request_act or 'without marker'} — need new one")
```

`mode_history` is built in Task 12 from activations: an activation enters the list when
`mode_for(policy_at_activation, P)` differs from the previous value, including `None → merge`;
an activation that **deleted** entry P enters as `ModeEvent(..., mode="")`.

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_act_admission.py -v`
Expected: PASS (8 tests)

- [ ] **Step 5: Commit**

```bash
git add governance/act_admission.py tests/test_act_admission.py
git commit -m "feat(act): mode admission before reader selection (§10)"
```

### Task 7: D1–D3 Decision over Facts

**Files:**
- Create: `governance/act_decision.py`
- Test: `tests/test_act_decision.py`

**Interfaces:**
- Consumes: `Clock`, `PolicySet`, `classify`, `same_login`, `NodeRequest`.
- Produces (local mirrors of M0 types so core does not depend on steward until Task 11):
  `ReviewView(review_id, login, type_hint, state, commit_id)`;
  `DeliveryView(merged, merge_commit, merged_at, merged_by_login, merged_by_type_hint,
  head_at_merge, in_base, blobs: Mapping[str, tuple[str, str]])`;
  `Accepted(merge_commit, merged_by, review_id, login)` — `review_id`/`login` —
  witnesses (`compare=False`); `Rejected(code, detail)` — both fields are witnesses
  (`compare=False`): all refusals are equal as verdict, tests verify `.code`;
  codes `D1_NO_ACT`, `HEAD_MOVED`, `NOT_IN_BASE`, `I_BYTES`, `I_CONTENT`, `D3_MERGER`;
  `WaitingDelivery()`;
  `decide(*, request: NodeRequest, head_sha: str, delivery: DeliveryView,
  effective: Mapping[str, ReviewView], head_self_hashes: Mapping[str, str],
  policy: PolicySet) -> Accepted | Rejected | WaitingDelivery`.

`effective` — result of steward `effective_reviews` at the current `Clock` (in tests — ready
mapping). `head_self_hashes` — byte hashes of nodes at head, computed by the caller through
`act_projection.self_hash_v(text, "review/v1")` (Task 5a).

- [ ] **Step 1: Write the failing test**

```python
"""D1–D3 at slice T (spec §3)."""

from __future__ import annotations

import dataclasses

import pytest

pytest.importorskip("steward")  # decide → classify → steward classify_actor

from governance.act_decision import (  # noqa: E402
    D3_MERGER,
    I_BYTES,
    I_CONTENT,
    Accepted,
    DeliveryView,
    Rejected,
    ReviewView,
    WaitingDelivery,
    decide,
)
from governance.act_policy import parse_policy_set
from governance.act_request import NodeEntry, NodeRequest, PolicyPin
from tests.act_cases import COMMIT, FILES, code

HEAD = "1" * 40
PATH = "workstreams/ws-7/requirements.md"
REQ = NodeRequest(
    "approve-2-1-1", "ws-7", "owner/product-b",
    {"requirements": NodeEntry(PATH, "h" * 40, 1)}, {},
    PolicyPin("owner/approval-policy", "main", COMMIT, {}),
)
DELIVERY = DeliveryView(
    merged=True, merge_commit="m" * 40, merged_at="2026-10-12T10:00:00Z",
    merged_by_login="df-reviewer[bot]", merged_by_type_hint="Bot",
    head_at_merge=HEAD, in_base=True, blobs={PATH: ("b" * 40, "b" * 40)},
)
APPROVE = ReviewView("11", "alice", "User", "APPROVED", HEAD)
POLICY = parse_policy_set(COMMIT, FILES)


def run(**over):
    args = dict(
        request=REQ, head_sha=HEAD, delivery=DELIVERY, effective={"alice": APPROVE},
        head_self_hashes={PATH: "h" * 40}, policy=POLICY,
    )
    args.update(over)
    return decide(**args)


def test_happy_path_accepted() -> None:
    result = run()
    assert result == Accepted("m" * 40, "df-reviewer[bot]")
    assert isinstance(result, Accepted)
    assert (result.review_id, result.login) == ("11", "alice")


def test_not_merged_waits() -> None:
    assert run(delivery=dataclasses.replace(DELIVERY, merged=False)) == WaitingDelivery()


@pytest.mark.parametrize(
    "effective",
    [
        {"alice": dataclasses.replace(APPROVE, commit_id="0" * 40)},
        {"alice": dataclasses.replace(APPROVE, state="DISMISSED")},
        {"mallory": dataclasses.replace(APPROVE, login="mallory")},
        {"alice": dataclasses.replace(APPROVE, type_hint="Bot")},
        {},
    ],
    ids=["stale-commit", "dismissed", "not-approver", "bot-hint", "no-review"],
)
def test_d1_refusals(effective) -> None:
    assert isinstance(run(effective=effective), Rejected)


def test_latest_review_commit_wins() -> None:
    """Review Focus 3: effective — latest; old commit_id is not carried forward."""
    newer_on_old = dataclasses.replace(APPROVE, review_id="12", commit_id="0" * 40)
    assert isinstance(run(effective={"alice": newer_on_old}), Rejected)


def test_head_moved_before_merge_rejected() -> None:
    moved = dataclasses.replace(DELIVERY, head_at_merge="2" * 40)
    assert isinstance(run(delivery=moved), Rejected)


def test_bytes_and_content_are_separate_invariants() -> None:
    """Acceptance #18: I-bytes and I-content — distinct outcomes."""
    bytes_moved = dataclasses.replace(DELIVERY, blobs={PATH: ("c" * 40, "b" * 40)})
    assert code(run(delivery=bytes_moved)) == I_BYTES
    assert code(run(head_self_hashes={PATH: "x" * 40})) == I_CONTENT


def test_merger_human_approver_allowed() -> None:
    human = dataclasses.replace(DELIVERY, merged_by_login="alice", merged_by_type_hint="User")
    assert isinstance(run(delivery=human), Accepted)


def test_agent_in_approvers_but_not_merger_refused() -> None:
    """Acceptance #16 / D3: agent only passes through merger allowlist."""
    files = dict(FILES)
    files["policy/approvers.env"] = (
        b"AUTHORIZED_APPROVER_ACCOUNTS=alice,ai-prosto\n"
        b"AUTHORIZED_MERGER_ACCOUNTS=df-reviewer[bot]\n"
    )
    policy = parse_policy_set(COMMIT, files)
    agent = dataclasses.replace(
        DELIVERY, merged_by_login="ai-prosto", merged_by_type_hint="User"
    )
    assert code(run(delivery=agent, policy=policy)) == D3_MERGER


def test_not_in_base_rejected() -> None:
    assert isinstance(run(delivery=dataclasses.replace(DELIVERY, in_base=False)), Rejected)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run --group governance pytest tests/test_act_decision.py -v`
Expected: FAIL — `ModuleNotFoundError: governance.act_decision`

- [ ] **Step 3: Write minimal implementation**

```python
"""Act and delivery decision: D1–D3 at slice T (spec §3, §8).

Pure function: facts are already normalized at the current `Clock` (steward
`effective_reviews`), policy — set on request pin, verified by caller
for match with activation at T. No forge reads here.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from governance.act_policy import PolicySet, classify, same_login
from governance.act_request import NodeRequest

D1_NO_ACT = "d1_no_act"
HEAD_MOVED = "head_moved"
NOT_IN_BASE = "not_in_base"
I_BYTES = "i_bytes"
I_CONTENT = "i_content"
D3_MERGER = "d3_merger"


@dataclass(frozen=True)
class ReviewView:
    """Effective review of login at T (restored state)."""

    review_id: str
    login: str
    type_hint: str
    state: str
    commit_id: str


@dataclass(frozen=True)
class DeliveryView:
    """Delivery: merge facts and blob pairs (merge, head) by path."""

    merged: bool
    merge_commit: str | None
    merged_at: str | None
    merged_by_login: str | None
    merged_by_type_hint: str | None
    head_at_merge: str | None
    in_base: bool
    blobs: Mapping[str, tuple[str, str]]


@dataclass(frozen=True)
class Accepted:
    """Act is valid, delivery is counted; approve — witness."""

    merge_commit: str
    merged_by: str
    review_id: str = field(default="", compare=False)
    login: str = field(default="", compare=False)


@dataclass(frozen=True)
class Rejected:
    """Established refusal. Verdict — the refusal fact itself; `code` and `detail` —
    witnesses (different refusal reasons in different orders §8.2 — one
    «refusal» verdict, not ambiguity). Branch on `code` only
    after `resolve`."""

    code: str = field(compare=False)
    detail: str = field(default="", compare=False)


@dataclass(frozen=True)
class WaitingDelivery:
    """PR not merged — nothing advances."""


Decision = Accepted | Rejected | WaitingDelivery


def _act(head_sha: str, effective, policy) -> ReviewView | None:
    for login, review in sorted(effective.items()):
        if (
            review.state == "APPROVED"
            and review.commit_id == head_sha
            and login in policy.approvers
            and review.type_hint != "Bot"
            and classify(policy, login, review.type_hint) == "human"
        ):
            return review
    return None


def _merger_ok(policy: PolicySet, login: str, hint: str | None) -> bool:
    actor = classify(policy, login, hint)
    if actor == "agent":
        return any(same_login(login, m) for m in policy.mergers)
    return actor == "human" and hint != "Bot" and login in policy.approvers


def _delivery_refusal(
    request: NodeRequest, head_sha: str, d: DeliveryView, self_hashes
) -> Rejected | None:
    if d.head_at_merge != head_sha:
        return Rejected(HEAD_MOVED, f"head at merge {d.head_at_merge} ≠ {head_sha}")
    if not d.in_base:
        return Rejected(NOT_IN_BASE, "merge commit not reachable from base")
    for entry in request.nodes.values():
        at_merge, at_head = d.blobs.get(entry.path, (None, None))
        if at_merge is None or at_merge != at_head:
            return Rejected(I_BYTES, f"{entry.path} delivered with wrong bytes")
        if self_hashes.get(entry.path) != entry.content_hash:
            return Rejected(I_CONTENT, f"{entry.path} does not match request")
    return None


def decide(
    *,
    request: NodeRequest,
    head_sha: str,
    delivery: DeliveryView,
    effective: Mapping[str, ReviewView],
    head_self_hashes: Mapping[str, str],
    policy: PolicySet,
) -> Decision:
    """D1–D3 for one slice; order — delivery, act, bytes, merger."""
    if not delivery.merged:
        return WaitingDelivery()
    act = _act(head_sha, effective, policy)
    if act is None:
        return Rejected(D1_NO_ACT, f"no valid human approve at {head_sha}")
    refusal = _delivery_refusal(request, head_sha, delivery, head_self_hashes)
    if refusal is not None:
        return refusal
    login = delivery.merged_by_login or ""
    if not _merger_ok(policy, login, delivery.merged_by_type_hint):
        return Rejected(D3_MERGER, f"merger {login or '?'} has no delivery right")
    return Accepted(delivery.merge_commit or "", login, act.review_id, act.login)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run --group governance pytest tests/test_act_decision.py -v`
Expected: PASS (14 tests)

- [ ] **Step 5: Commit**

```bash
git add governance/act_decision.py tests/test_act_decision.py
git commit -m "feat(act): D1–D3 decision and I-bytes/I-content invariants (§3)"
```

### Task 8: Node Envelope, Generation History and Stops

**Files:**
- Create: `governance/act_envelope.py`
- Test: `tests/test_act_envelope.py`

**Interfaces:**
- Consumes: `NodeRequest`, `PolicyPin`, `manifest_path`.
- Produces:
  `Envelope(node, request_id, generation, manifest_path, head_sha, self_hash, upstream_pins,
  merge_commit, review_id, policy)` — `policy` — `PolicyPin.as_record()` (single pin schema §6);
  `envelope_path(ws_id, node) -> str`; `render_envelope(env) -> str`;
  `parse_envelope(text) -> Envelope` (raises `EnvelopeError`);
  `StopRecord(node, generation, reason)`; `stop_path(ws_id, node, generation) -> str`;
  `render_stop(rec) -> str`; `parse_stop(text) -> StopRecord`;
  `DeliveredRequest(merge_commit, head_sha, request: NodeRequest)`;
  `DeliveredStop(merge_commit, stop: StopRecord)`;
  `History = Sequence[DeliveredRequest | DeliveredStop]` (first-parent of base, oldest first);
  `current_event(history, node) -> DeliveredRequest | DeliveredStop | None`;
  `generation_refusal(history, node) -> str | None`;
  `next_generation(history, node) -> int`;
  `envelope_refusal(env, history, node, node_self_hash, upstream_pins, review_id)
  -> str | None`.

Further-use stop (spec §8, Q1; case #25) — explicit human action
`--reopen <node>` in `review/v1` mode delivers a **stop record**
`workstreams/<ws>/approvals/stops/<node>-g<generation>.yaml`. The record can only revoke
approval, so its delivery by agent merge is safe. Effective approval — the last
first-parent event of the node; stop makes the node "not approved" until a new request with
a greater generation is delivered. Node generations across history strictly increase; violation — refusal.

- [ ] **Step 1: Write the failing test**

```python
"""Node envelope and generation history (spec §9.1 (a), §8, cases #17, 23, 25, 31)."""

from __future__ import annotations

import dataclasses

from governance.act_envelope import (
    DeliveredRequest,
    DeliveredStop,
    Envelope,
    StopRecord,
    current_event,
    envelope_path,
    envelope_refusal,
    generation_refusal,
    next_generation,
    parse_envelope,
    parse_stop,
    render_envelope,
    render_stop,
    stop_path,
)
from governance.act_request import NodeEntry, NodeRequest, PolicyPin, manifest_path

PIN = PolicyPin("o/approval-policy", "main", "e" * 40, {})
PINS = {"charter": "a" * 40}


def _req(rid: str, gen: int, digest: str = "h" * 40) -> NodeRequest:
    return NodeRequest(
        rid, "ws-7", "o/p", {"req": NodeEntry("workstreams/ws-7/req.md", digest, gen)},
        {"req": dict(PINS)}, PIN,
    )


OLD = DeliveredRequest("1" * 40, "a1" * 20, _req("approve-2-1-1", 1))
NEW = DeliveredRequest("2" * 40, "a2" * 20, _req("approve-2-1-2", 2))
STOP2 = DeliveredStop("3" * 40, StopRecord("req", 2, "reopened by human"))
AGAIN = DeliveredRequest("4" * 40, "a4" * 20, _req("approve-2-1-3", 3))


def _env(delivered: DeliveredRequest, review_id: str = "21") -> Envelope:
    req = delivered.request
    return Envelope(
        node="req", request_id=req.request_id, generation=req.nodes["req"].generation,
        manifest_path=manifest_path("ws-7", req.request_id), head_sha=delivered.head_sha,
        self_hash="h" * 40, upstream_pins=dict(PINS), merge_commit=delivered.merge_commit,
        review_id=review_id, policy=PIN.as_record(),
    )


def test_round_trips_and_paths() -> None:
    assert parse_envelope(render_envelope(_env(NEW))) == _env(NEW)
    assert parse_stop(render_stop(STOP2.stop)) == STOP2.stop
    assert envelope_path("ws-7", "req") == "workstreams/ws-7/approvals/req.yaml"
    assert stop_path("ws-7", "req", 2) == "workstreams/ws-7/approvals/stops/req-g2.yaml"


def test_current_event_is_last_delivered() -> None:
    assert current_event([OLD, NEW], "req") is NEW
    assert current_event([OLD, NEW, STOP2], "req") is STOP2
    assert current_event([OLD, NEW], "other") is None


def test_valid_envelope_accepted() -> None:
    assert envelope_refusal(_env(NEW), [OLD, NEW], "req", "h" * 40, PINS, "21") is None


def test_missing_envelope_not_approved_without_fallback() -> None:
    """Case #23."""
    reason = envelope_refusal(None, [OLD, NEW], "req", "h" * 40, PINS, "21")
    assert reason and "no envelope" in reason


def test_previous_generation_same_bytes_refused() -> None:
    """Case #31."""
    reason = envelope_refusal(_env(OLD), [OLD, NEW], "req", "h" * 40, PINS, "21")
    assert reason and "generat" in reason


def test_other_node_envelope_refused() -> None:
    """Case #17."""
    other = dataclasses.replace(_env(NEW), node="design")
    assert envelope_refusal(other, [OLD, NEW], "req", "h" * 40, PINS, "21")


def test_reopen_with_unchanged_content_stops_approval() -> None:
    """Acceptance #25: stop is an explicit action; previous envelope is no longer valid."""
    reason = envelope_refusal(_env(NEW), [OLD, NEW, STOP2], "req", "h" * 40, PINS, "21")
    assert reason and "stop" in reason


def test_new_generation_after_stop_approved() -> None:
    history = [OLD, NEW, STOP2, AGAIN]
    assert envelope_refusal(_env(AGAIN), history, "req", "h" * 40, PINS, "21") is None
    assert next_generation(history, "req") == 4


def test_non_monotonic_generation_refused() -> None:
    stale = DeliveredRequest("5" * 40, "a5" * 20, _req("approve-2-1-4", 2))
    assert generation_refusal([OLD, NEW, stale], "req")


def test_envelope_with_other_policy_pin_refused() -> None:
    swapped = dataclasses.replace(_env(NEW), policy={**PIN.as_record(), "branch": "x"})
    assert envelope_refusal(swapped, [OLD, NEW], "req", "h" * 40, PINS, "21")


def test_node_bytes_changed_refused() -> None:
    assert envelope_refusal(_env(NEW), [OLD, NEW], "req", "z" * 40, PINS, "21")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_act_envelope.py -v`
Expected: FAIL — `ModuleNotFoundError: governance.act_envelope`

- [ ] **Step 3: Write minimal implementation**

```python
"""Node `review/v1` approval envelope and generation history (spec §9.1 (a), Q5, Q1).

Envelope `workstreams/<ws-id>/approvals/<node>.yaml` lies outside
CODEOWNERS paths: written by agent finalize. It is NOT an authority source:
mode, product, node and generation are established through delivery history
of the base branch (requests and stop records); envelope must only match the
current event. Missing or mismatching envelope — «not
approved», no fallback to frontmatter.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass

import yaml

from governance.act_request import NodeRequest, manifest_path

ENVELOPE_SCHEMA = "node-approval-envelope/v1"
STOP_SCHEMA = "node-approval-stop/v1"


class EnvelopeError(ValueError):
    """Envelope or stop record unreadable → «not approved»."""


@dataclass(frozen=True)
class Envelope:
    """Node approval identity (§9.1 item 1) with single policy pin."""

    node: str
    request_id: str
    generation: int
    manifest_path: str
    head_sha: str
    self_hash: str
    upstream_pins: Mapping[str, str]
    merge_commit: str
    review_id: str
    policy: Mapping[str, object]


@dataclass(frozen=True)
class StopRecord:
    """Explicit stop of further use of generation approval."""

    node: str
    generation: int
    reason: str


@dataclass(frozen=True)
class DeliveredRequest:
    """Delivered candidate: merge commit, approved head and its manifest."""

    merge_commit: str
    head_sha: str
    request: NodeRequest


@dataclass(frozen=True)
class DeliveredStop:
    """Delivered stop record."""

    merge_commit: str
    stop: StopRecord


Event = DeliveredRequest | DeliveredStop


def envelope_path(ws_id: str, node: str) -> str:
    """Envelope path in the product repo."""
    return f"workstreams/{ws_id}/approvals/{node}.yaml"


def stop_path(ws_id: str, node: str, generation: int) -> str:
    """Stop record path."""
    return f"workstreams/{ws_id}/approvals/stops/{node}-g{generation}.yaml"


def _dump(schema: str, data: dict) -> str:
    return yaml.safe_dump({"schema": schema, **data}, sort_keys=False, allow_unicode=True)


def _load(text: str, schema: str) -> dict:
    data = yaml.safe_load(text)
    if not isinstance(data, dict) or data.pop("schema", None) != schema:
        raise EnvelopeError(f"schema is not {schema}")
    return data


def render_envelope(env: Envelope) -> str:
    """Envelope YAML."""
    data = asdict(env)
    data["upstream_pins"] = dict(env.upstream_pins)
    data["policy"] = dict(env.policy)
    return _dump(ENVELOPE_SCHEMA, data)


def parse_envelope(text: str) -> Envelope:
    """Parse envelope; unknown form — `EnvelopeError`."""
    try:
        return Envelope(**_load(text, ENVELOPE_SCHEMA))
    except TypeError as exc:
        raise EnvelopeError(f"envelope: {exc}") from exc


def render_stop(rec: StopRecord) -> str:
    """Stop record YAML."""
    return _dump(STOP_SCHEMA, asdict(rec))


def parse_stop(text: str) -> StopRecord:
    """Parse stop record."""
    try:
        return StopRecord(**_load(text, STOP_SCHEMA))
    except TypeError as exc:
        raise EnvelopeError(f"stop record: {exc}") from exc


def _touches(event: Event, node: str) -> bool:
    if isinstance(event, DeliveredStop):
        return event.stop.node == node
    return node in event.request.nodes


def _generation(event: Event, node: str) -> int:
    if isinstance(event, DeliveredStop):
        return event.stop.generation
    return event.request.nodes[node].generation


def current_event(history: Sequence[Event], node: str) -> Event | None:
    """Current node event: last in first-parent order."""
    for event in reversed(history):
        if _touches(event, node):
            return event
    return None


def generation_refusal(history: Sequence[Event], node: str) -> str | None:
    """Node request generations strictly increase; stop — same generation."""
    last = 0
    for event in history:
        if not _touches(event, node):
            continue
        gen = _generation(event, node)
        if isinstance(event, DeliveredStop):
            if gen != last:
                return f"node {node}: stop of generation {gen}, current is {last}"
        elif gen <= last:
            return f"node {node}: generation {gen} not greater than previous {last}"
        last = gen
    return None


def next_generation(history: Sequence[Event], node: str) -> int:
    """Generation of the next node request."""
    gens = [_generation(e, node) for e in history if _touches(e, node)]
    return max(gens, default=0) + 1


def _expected(current: DeliveredRequest, node: str, review_id: str) -> Envelope:
    req = current.request
    return Envelope(
        node=node,
        request_id=req.request_id,
        generation=req.nodes[node].generation,
        manifest_path=manifest_path(req.ws_id, req.request_id),
        head_sha=current.head_sha,
        self_hash=req.nodes[node].content_hash,
        upstream_pins=dict(req.upstream_pins[node]),
        merge_commit=current.merge_commit,
        review_id=review_id,
        policy=req.policy.as_record(),
    )


def envelope_refusal(
    env: Envelope | None,
    history: Sequence[Event],
    node: str,
    node_self_hash: str,
    upstream_pins: Mapping[str, str],
    review_id: str,
) -> str | None:
    """«Not approved» reason or `None` (§9.1 item 0a, 1, 2; §8 stop)."""
    broken = generation_refusal(history, node)
    if broken is not None:
        return broken
    current = current_event(history, node)
    if current is None:
        return f"node {node}: no delivered review/v1 request"
    if isinstance(current, DeliveredStop):
        return f"node {node}: approval of generation {current.stop.generation} stopped"
    if env is None:
        return f"node {node}: no envelope — not approved"
    expected = _expected(current, node, review_id)
    if env.node != node:
        return f"envelope of node {env.node} substituted for {node}"
    if env.generation != expected.generation or env.request_id != expected.request_id:
        return f"node {node}: envelope of a different generation ({env.generation})"
    if env != expected:
        return f"node {node}: envelope does not match request manifest"
    if node_self_hash != expected.self_hash or dict(upstream_pins) != expected.upstream_pins:
        return f"node {node}: bytes or upstream pins changed after approval"
    return None
```

`review_id` — from the decision re-established against forge facts for `current.merge_commit`
(§9.1 item 1): the caller (Task 14) runs `act_check.check_delivery` for this delivery and
passes `Accepted.review_id`; decision is not `Accepted` — node is «not approved».

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_act_envelope.py -v`
Expected: PASS (12 tests)

- [ ] **Step 5: Commit**

```bash
git add governance/act_envelope.py tests/test_act_envelope.py
git commit -m "feat(act): node envelope, generation history and stop records (§9.1, §8)"
```

### Task 9: Perimeter — detection marker and rights self-report

**Files:**
- Create: `governance/act_perimeter.py`
- Test: `tests/test_act_perimeter.py`

**Interfaces:**
- Consumes: `Epoch` (Task 2).
- Produces: `marker_path(source_repo: str, state_home: Path) -> Path`;
  `record_violation(source_repo, epoch_no, detail, state_home) -> None`;
  `blocked(source_repo, epochs, state_home) -> str | None`;
  `permissions_refusal(permissions: Mapping[str, object] | None) -> str | None`.

- [ ] **Step 1: Write the failing test**

```python
"""Perimeter (spec §6.2 b, §6.3): marker and self-report of permissions."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from governance.act_epochs import Epoch
from governance.act_perimeter import blocked, permissions_refusal, record_violation

SRC = "owner/approval-policy"
E1 = (Epoch(1, "a" * 40),)
E2 = (Epoch(1, "a" * 40, "c" * 40, "2026-10-20T10:00:00Z", "x"), Epoch(2, "b" * 40))


def test_no_marker_not_blocked(tmp_path: Path) -> None:
    assert blocked(SRC, E1, tmp_path) is None


def test_marker_blocks_until_newer_epoch(tmp_path: Path) -> None:
    """Case #36: restart preserves block until epoch with higher number."""
    record_violation(SRC, 1, "push=true on token", tmp_path)
    assert blocked(SRC, E1, tmp_path)
    assert blocked(SRC, E2, tmp_path) is None


def test_unreadable_marker_blocks(tmp_path: Path) -> None:
    record_violation(SRC, 1, "x", tmp_path)
    next(tmp_path.rglob("*.json")).write_text("{", encoding="utf-8")
    assert blocked(SRC, E2, tmp_path)


@pytest.mark.parametrize("epoch", [0, -1, True, 1.5, "1", None, "broken"])
def test_malformed_marker_epoch_blocks(tmp_path: Path, epoch: object) -> None:
    """Malformed epoch number in marker blocks, not unblocks."""
    path = tmp_path / "darkfactory" / "perimeter" / "owner__approval-policy.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"epoch": epoch}), encoding="utf-8")
    assert blocked(SRC, E2, tmp_path)


def test_late_writer_does_not_lower_marker(tmp_path: Path) -> None:
    """P4-2: E2 detected, late writer E1 does not unblock E2."""
    record_violation(SRC, 2, "detected in E2", tmp_path)
    record_violation(SRC, 1, "late E1", tmp_path)
    assert blocked(SRC, E2, tmp_path)


def test_corrupt_marker_not_overwritten(tmp_path: Path) -> None:
    record_violation(SRC, 1, "x", tmp_path)
    next(tmp_path.rglob("*.json")).write_text("{", encoding="utf-8")
    record_violation(SRC, 1, "repeat", tmp_path)
    assert blocked(SRC, E2, tmp_path)


def test_write_permissions_refused() -> None:
    """Acceptance #29."""
    assert permissions_refusal({"push": True, "maintain": False, "admin": False})


def test_missing_permissions_is_not_confirmation() -> None:
    """Acceptance #33: unavailable ≠ confirmed."""
    assert permissions_refusal(None)
    assert permissions_refusal({"push": False})


def test_read_only_passes() -> None:
    assert permissions_refusal({"push": False, "maintain": False, "admin": False}) is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_act_perimeter.py -v`
Expected: FAIL — `ModuleNotFoundError: governance.act_perimeter`

- [ ] **Step 3: Write minimal implementation**

```python
"""Policy source perimeter (spec §6.2 b, §6.3).

A consumer that detects a violation writes a durable marker with the current
epoch number and refuses all source decisions until an epoch with a larger
number appears in the journal. The human notification channel is not part of
the protocol. A broken marker blocks (fail-closed).
"""

from __future__ import annotations

import fcntl
import json
from collections.abc import Mapping, Sequence
from pathlib import Path

from governance.act_epochs import Epoch

_WRITE = ("push", "maintain", "admin")


def marker_path(source_repo: str, state_home: Path) -> Path:
    """`$XDG_STATE_HOME/darkfactory/perimeter/<owner>__<repo>.json`."""
    return state_home / "darkfactory" / "perimeter" / (
        source_repo.replace("/", "__") + ".json"
    )


def _marked_epoch(path: Path) -> int | None:
    """Marker epoch number; `None` — marker broken (blocks)."""
    try:
        marked = json.loads(path.read_text(encoding="utf-8")).get("epoch")
    except (OSError, ValueError, AttributeError):
        return None
    if type(marked) is not int or marked < 1:
        return None
    return marked


def record_violation(
    source_repo: str, epoch_no: int, detail: str, state_home: Path
) -> None:
    """Write marker monotonically: `flock` stores the maximum detection epoch.

    A late writer with a smaller epoch does not lower the marker; a broken marker is not
    overwritten (it already blocks — only human can remove it).
    """
    path = marker_path(source_repo, state_home)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_suffix(".lock"), "w", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if path.exists():
            current = _marked_epoch(path)
            if current is None or current >= epoch_no:
                return
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"epoch": epoch_no, "detail": detail}, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp.replace(path)


def blocked(source_repo: str, epochs: Sequence[Epoch], state_home: Path) -> str | None:
    """Source blocking reason or `None`."""
    path = marker_path(source_repo, state_home)
    if not path.exists():
        return None
    marked = _marked_epoch(path)
    if marked is None:
        return f"perimeter marker {path} unreadable — source is blocked"
    if epochs[-1].epoch > marked:
        return None
    return (
        f"perimeter violation detected in epoch {marked}; waiting for epoch with larger "
        "number in journal (§6.3)"
    )


def permissions_refusal(permissions: Mapping[str, object] | None) -> str | None:
    """Credential rights self-report on source: write → refusal; missing field → refusal."""
    if permissions is None or any(k not in permissions for k in _WRITE):
        return "credential rights on source not established (unavailable ≠ confirmed)"
    granted = [k for k in _WRITE if permissions[k] is not False]
    if granted:
        return f"process credential has {', '.join(granted)} on policy source"
    return None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_act_perimeter.py -v`
Expected: PASS (15 tests)

- [ ] **Step 5: Commit**

```bash
git add governance/act_perimeter.py tests/test_act_perimeter.py
git commit -m "feat(act): perimeter marker and credential rights self-report (§6.2–6.3)"
```

### Task 10: Installation Settings `act.toml`

**Files:**
- Create: `governance/act_settings.py`
- Test: `tests/test_act_settings.py`

**Interfaces:**
- Produces: `ActSettings(review_v1: bool, draining: bool)`;
  `load_settings(config_home: Path) -> ActSettings`; `DEFAULT_REVIEW_V1 = False`
  (Task 19 changes to `True`).

- [ ] **Step 1: Write the failing test**

```python
"""Local settings only restrict, never permit (§10)."""

from __future__ import annotations

from pathlib import Path

import pytest

from governance.act_settings import ActSettings, SettingsError, load_settings


def _write(home: Path, text: str) -> None:
    (home / "darkfactory").mkdir(parents=True)
    (home / "darkfactory" / "act.toml").write_text(text, encoding="utf-8")


def test_absent_file_gives_defaults(tmp_path: Path) -> None:
    assert load_settings(tmp_path) == ActSettings(review_v1=False, draining=False)


def test_reads_flags(tmp_path: Path) -> None:
    _write(tmp_path, 'review_v1 = true\nact_migration = "draining"\n')
    assert load_settings(tmp_path) == ActSettings(review_v1=True, draining=True)


@pytest.mark.parametrize("text", ['act_migration = "open"\n', "review_v1 = 1\n", "x = 1\n"])
def test_unknown_values_refused(tmp_path: Path, text: str) -> None:
    _write(tmp_path, text)
    with pytest.raises(SettingsError):
        load_settings(tmp_path)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_act_settings.py -v`
Expected: FAIL — `ModuleNotFoundError: governance.act_settings`

- [ ] **Step 3: Write minimal implementation**

```python
"""Local act installation settings (spec §10, «migration barrier» item 1).

`review_v1` — create new requests in `review/v1` mode where
`ACT_MODE[P] = review`; `act_migration = "draining"` — do not create new
unmarked requests. Both only restrict: the admission mode is determined by policy.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_REVIEW_V1 = False
_KEYS = {"review_v1", "act_migration"}


class SettingsError(ValueError):
    """Settings unreadable — configuration refusal."""


@dataclass(frozen=True)
class ActSettings:
    """Installation flags."""

    review_v1: bool
    draining: bool


def load_settings(config_home: Path) -> ActSettings:
    """`$XDG_CONFIG_HOME/darkfactory/act.toml`; file absent — defaults."""
    path = config_home / "darkfactory" / "act.toml"
    if not path.exists():
        return ActSettings(DEFAULT_REVIEW_V1, False)
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    if set(data) - _KEYS:
        raise SettingsError(f"{path}: unknown keys {sorted(set(data) - _KEYS)}")
    review = data.get("review_v1", DEFAULT_REVIEW_V1)
    migration = data.get("act_migration", "off")
    if not isinstance(review, bool) or migration not in ("off", "draining"):
        raise SettingsError(f"{path}: review_v1 — bool, act_migration — off|draining")
    return ActSettings(review, migration == "draining")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_act_settings.py -v`
Expected: PASS (5 tests)

- [ ] **Step 5: Lint, types, full suite, commit**

Run: `uv run ruff format governance/act_*.py tests/test_act_*.py && uv run ruff check governance tests && pyrefly check && uv run --group governance pytest -q`
Expected: no lint errors, pyrefly clean, whole suite green.

```bash
git add governance/act_settings.py tests/test_act_settings.py
git commit -m "feat(act): local installation settings — review_v1 and draining (§10)"
```

**End of Part A → PR devtools #1** (`feat/act-review-core`): authority-root, human merge.
Review — `review-pr.sh … --dry-run --write-verdict`, then `--use-verdict`.

---

## Part A' — Journal Verification CLI (before H2)

### Task 10a: `act_epochs --check-transition` and `df-trust` CI template

**Files:**
- Modify: `governance/act_epochs.py` (`main()`; CLI)
- Create: `templates/df-trust/.github/workflows/epochs.yml` (template for `df-trust` repo)
- Test: `tests/test_act_epochs_cli.py`

**Interfaces:** `python governance/act_epochs.py --check-transition <base-sha> --file epochs.yaml
--source-env source.env` in a git checkout of `df-trust`; codes: 0 — allowed, 1 — invalid transition
or bootstrap, 2 — unavailable `BASE_SHA`/argument parsing error.

Algorithm — H2 item 3 (bootstrap without file in existing base commit → exactly one open
epoch 1 with anchor `BOOTSTRAP_ACTIVATION` from `source.env` of the same head; file exists → `check_transition`;
`git cat-file -e <base>^{commit}` failed → 2). Workflow template: `BASE_SHA` —
`github.event.pull_request.base.sha || github.event.before`, `git fetch --no-tags --depth=1 origin
"$BASE_SHA"`, run CLI from **pinned devtools release** (checkout devtools by SHA, `uv run
--frozen`), not from PR tree.

- [ ] **Step 1:** tests (temporary git repo): prohibited anchor change → 1; editing closed epoch →
  1; valid atomic closure → 0; bootstrap without file in existing base commit → 0;
  bootstrap with wrong anchor → 1; two epochs in bootstrap → 1; non-existent `BASE_SHA` → 2.
- [ ] **Step 2:** RED → **Step 3:** implementation → **Step 4:** GREEN; ruff, pyrefly.
- [ ] **Step 5:** commit + PR (authority-root → human).

---

## Part H — Human Steps (between A and B)

### H1: Policy Set in `approval-policy`

Done by human (not agent — agent has no write access to source by design):

1. PR to `approval-policy`:
   - `policy/approvers.env` += `AUTHORIZED_MERGER_ACCOUNTS=<App>[bot]` (for current fleet — for now
     `ai-prosto`, variant B will come with spec B);
   - `policy/actors.yaml` — ported from `steward/profiles/approval-policy.yaml` (`version: 1`,
     `human_identities`, `agent_identities`), without intersections;
   - `policy/modes.yaml` — `schema: approval-policy-modes/v1`, `modes:` all existing
     fleet products with value `merge` (Q8: first entry for existing product — `merge`).
     List — from `ai-orchestrators-workspace/workspace-manifest.toml`; test stand
     `andrei-shtanakov/df-roles-probe: review` (new product).
2. Repo settings for `approval-policy`: `allow_rebase_merge = false`; ruleset on `main`: PRs only,
   no force-push or delete, no bypass.
3. Merge by merge-commit. Record `merge_commit` of this PR — this is `bootstrap_activation`.
4. For acceptance M3 (Task 18, phase 1) — separate test source
   `andrei-shtanakov/df-roles-probe-policy` with the same file composition, same settings, own
   bootstrap; destructive acceptance scenarios are allowed there. And test trust root
   `andrei-shtanakov/df-roles-probe-trust` (spec A rev 16; Task 18).

**Note on M0 release (31.10)** — consequences for H1/H2, not new steps:
- live `approval-policy` now — one root direct commit without PR: `read_policy_history` from
  it — `HistoryViolation: commit_without_pr` (steward#211 response, p. 6). First activation
  appears only with PR merge of H1 p. 3; `BOOTSTRAP_ACTIVATION` — merge-commit of this PR, **not**
  the root commit (root-anchor would give history form violation and perimeter event on the first
  decision). The `anchor…HEAD` chain from H1 merge-commit does not include the root;
- `APPROVAL_POLICY_BRANCH` in `df-trust/source.env` must equal the default branch of
  `approval-policy` (O11: otherwise every history read — `Unavailable: branch_not_default`;
  since rev 18 — spec §6.1 p. 1 requirement, owner decision C-2);
- H2 p. 4 binding — installer `df/trust/v1` format (`schema`, `host`,
  `df_trust_repository_id`, `df_trust_full_name`, `df_trust_branch`,
  `approval_policy_repository_id`, `transport = "public"`); also parsed by `act_trust` (R-6).

### H2: Bootstrap of Trust Root `df-trust` (spec A rev 16)

By human, per spec B §6.2 (bootstrap order); for owner's fleet — their own `df-trust`.

1. Create a **public** repo `andrei-shtanakov/df-trust` (v1: both trust sources are public;
   private not supported — spec A rev 16 §6.2, spec B §2.3). Initial base — one commit.
   Verify public visibility of both `approval-policy` (H1): existing private source — **stop** with
   showing publishable content; only a separate human action opens it, billing plan does not select visibility.
2. Default branch ruleset: PRs only, no force-push or delete, `bypass_actors` empty or from
   `POLICY_ADMINS`; `allow_rebase_merge = false`. Neither machine user nor product App have access.
3. PR with files (merged by human):
   - `source.env`:

```
APPROVAL_POLICY_REPO=andrei-shtanakov/approval-policy
APPROVAL_POLICY_BRANCH=main
BOOTSTRAP_ACTIVATION=<merge_commit from H1 item 3>
POLICY_ADMINS=andrei-shtanakov
```

   - `epochs.yaml`:

```yaml
schema: approval-policy-epochs/v1
epochs:
  - epoch: 1
    anchor: <same merge_commit>
```

   - CI `df-trust` — journal transition verification, executed from the pinned devtools release, not from
     PR tree. Delivered **Task 10a before H2** (CLI, workflow template, tests); H2 refers to
     its pin. Algorithm (implements Task 10a):
     - `BASE_SHA` — **immutable** SHA (`github.event.pull_request.base.sha || github.event.before`),
       before checking `git fetch --no-tags --depth=1 origin "$BASE_SHA"`;
     - `git cat-file -e <base-sha>^{commit}` failed → code 2, CI refusal;
     - file `epochs.yaml` **exists** in base commit → `check_transition(parse(prev), parse(new))`;
     - file **absent in existing** base commit (`git ls-tree` empty) → only
       **bootstrap** is allowed: new journal — exactly one open epoch 1 with anchor `BOOTSTRAP_ACTIVATION` from
       `source.env` of the same commit; otherwise non-zero code;
     - tests: prohibited anchor change → non-zero; editing closed epoch → non-zero; valid
       atomic closure → 0; bootstrap in existing base commit without file → 0; bootstrap
       with wrong anchor → non-zero; non-existent `BASE_SHA` → 2.
4. Binding `/etc/df/trust.toml` (root): `host`, `df_trust_repository_id` (numeric),
   `df_trust_branch`, `approval_policy_repository_id`; transport — only `public` (v1: both trust repos
   are public; before publishing human sees the content — spec B §2.3).
5. Full perimeter verification of both trust repos by human (spec A §6.2 a) → evidence.

CLI pin — merge commit of Task 10a. Tests (in Part B, Task 12a): both snapshot files are parsed by `parse_source` / `parse_journal`,
`epochs[0].anchor == source.bootstrap_activation`.

---

## Part B — Node Integration (after M0 steward)

### Part B Revision per M0 Release, 10/31

Part B gates (section «Order and Dependencies»): M0 released (steward v0.2.0 = `68f46a9`,
steward#211). This commit verifies «M0 Interface» against the release and details tasks 11–16, 12a, 13a,
15a to Part A level. What changed and why:

1. **«M0 Interface»** — actual API and verification table (O1–O15, notes §12, reply #211).
2. **Task 11 split into three**: 11 — steward pin and compatibility of existing calls
   `gate-check`/`collect_bundle` (`--act-mode` required, O14, breaking — without this pin drops
   the whole set), re-vendor gate-catalog v3; 11a — `act_facts` adapter, contract vendor, strict
   vector run through `v3.run_vector` (M0-J, steward request); 11b — anonymous REST transport
   `act_anon` (steward does not provide it, and `GhTransport` without a token — `Unavailable: transport`).
3. **Task 12** — code merged into plan earlier; M0 fixes (dismissed review in `DISMISSED`, merger in
   GraphQL form, binding `product` of manifest to delivery repo — Part A notes p. 7,
   `LegacyAccepted.evidence`, `_requires` and removal of mode record — p. 3, 4) and missing lines
   §8.1/§11.1 as full code.
4. **Task 12a** — rewritten for spec A rev 16: `df-trust` snapshot from binding
   `/etc/df/trust.toml`, perimeter events journal (storage and client already merged in installer
   stage 2a — `df/publisher/perimeter.py`, `df/perimeter_client.py`), Part A marker files removed
   from code. The separate "perimeter events journal" task required by the previous revision is
   closed by stage 2a; the plan retains the consumer adapter (`act_journal`).
5. **Execution order within Part B changes**: Task 14 (history and status) goes **before** Task 13
   — the previous revision of Task 13 already relied on `load_history`/`node_status` from Task 14,
   meaning numbers diverged from dependencies. `DeliveryContext` assembly moved to `act_context` (Task 12a)
   so both 13 and 14 consume it.
6. **Task 13** — owner question on p. 9 of Part A notes (stopping a non-active generation)
   **resolved by owner 01.11: variant (B)** with unified history state computation
   (`act_envelope.node_history`, Task 13 Step 8); see "Owner Decisions 01.11".
7. **Task 15** — `act_premerge` queries the perimeter journal like every consumer (spec §6.3):
   narrow client `act_journal_wire` (Task 12a, Step 5b) — same format and blocking rule without
   importing `df/`, so the merge wiring chain stays in `_HARNESS_PREFIXES` (R-16). A violation
   found by pre-check is recorded; a block from another consumer stops the merge.
8. **Part B live checks** — only after H1/H2: live `approval-policy` currently has one root direct
   commit, no activations (reply #211, p. 6). **Binding is a deployment prerequisite**
   (revision b1, B1-5): product mode is derived from `ACT_MODE` history by trust root; without file
   `/etc/df/trust.toml` mode is "not set" (step stop, request creation refused), not legacy. Until
   PR devtools #2 is merged, the binding is set on every machine where the node path or runner runs;
   in tests outside `act_*` mode is substituted by `tests/conftest.py` (`mode_probe` → `PRE_MIGRATION`).
   **Runner `gh` profile is the second prerequisite** (review d5): for a private product
   `REVIEW_GH_CONFIG_DIR` (default `~/.config/review`) is authenticated on github.com with
   product read access — admission check takes a fresh base snapshot via HTTPS through
   `gh auth git-credential`, not through the clone's `origin`/SSH; otherwise refused (fail closed). Public
   product is read anonymously.

Part B listings verified during revision: all full modules parse with `ast`, `ruff --select F`
finds no undefined names; line length is applied by `ruff format` during implementation (after
formatting, individual string literals longer than 88 remain — the implementer wraps them).

**Part B execution order:** 11 → 11a → 11b → 12 → 12a → 14 → 11c → 13 → 13a → 15 → 15a → 16
(11c — owner decision C-1, 01.11: immediately after Task 14 whose `real_deps` it changes). All
tasks — one PR devtools #2 (authority-root, human merge); each commit step keeps the full
suite green (`uv run pytest -q` and `uv run --group governance pytest -q` with
`GOVERNANCE_REQUIRED=1`).

**Plan executor decisions** (spec is silent, choice forced; reviewer may contest):

| # | Decision | Why | Cost if wrong |
|---|---|---|---|
| R-1 | **removed by revision b1** (B1-5): spec literally — mode from `ACT_MODE` history (§6.1, §10); no binding — mode is not set (`Unavailable`), not legacy | — | — |
| R-2 | `df-trust` snapshot reader — own (REST transport of trust sources in one of two modes, choice — secured binding `/etc/df/trust.toml`: no `history_gh_config_dir` key — anonymous (`AnonTransport()`), key present — read-only history token of the profile from that key (`AnonTransport(token=…)`), token not obtained — `Unavailable` without a single request and without anonymous read; transport built only by `load_trust` via `history_transport` factory from binding, not accepted from outside; Task 11c, spec rev 18 §6.2; reads: `repositories/{id}` → name, head of pinned branch, first-parent traversal, `epochs.yaml` versions by `contents?ref=`); repo name must match `df_trust_full_name` of binding | steward only reads `approval-policy` and requires default branch (O11), while spec §6.1 item 1 forbids following `df-trust` default branch | renaming `df-trust` gives `Unavailable` until binding is changed by human (conservative) |
| R-3 | Anonymous response cache — in-process memory only, only for SHA-invariant paths (`commits/{sha}`, `git/trees/{sha}`, `git/blobs/{oid}`, `contents/…?ref={sha}`) | disk is written by an agent of the same user: a substituted commit response (parents) would hide a direct push, and commit contents cannot be verified by SHA via REST | without history token: at 60 anonymous requests/h limit, several decisions per hour → `Unavailable: http`. **C-1 resolved by owner 01.11** (section «Owner Decision 01.11 (C-1)»): with binding key — read-only history token, 5000 requests/h; cache rule the same (Task 11c) |
| R-4 | **removed by revision b1** (B1-4): `HistoryViolation` in any epoch range — perimeter event and refusal (§6.3); independent of range age | — | — |
| R-5 | Perimeter journal in owner fleet — dev mode: same `df.publisher.perimeter` storage in `$XDG_STATE_HOME/darkfactory/perimeter/root/var/lib/df/perimeter/`; in `df` installation (has `/opt/df/libexec/df-publish`) — publisher client (`df.perimeter_client`); without `df` run context — `Unavailable`. Event contains the real `approval_policy_repository_id` from binding (B1-18) | spec §6.3: «in dev mode … same format»; format — stage 2a schema; installer `Layout` path not configurable for arbitrary directory | in `df` installation before epoch source is connected (installer stage 3, owner decision 10/26) all decisions — `Unavailable: no_binding`; Part B works in owner fleet |
| R-6 | Own strict `trust.toml` parser in `act_trust` (same keys, `O_NOFOLLOW`, root owner, not writable by group/all); test verifies outcome against `df.stage2_config.parse_trust` on same fixtures | `act_trust` is part of `act_premerge` chain (merge wiring), while `df.stage2_config` pulls half a dozen `df/` modules not in `_HARNESS_PREFIXES` | two parsers of the same file; divergence caught by equality test, not review |
| R-7 | **removed by revision b1** (B1-4): journal required in pre-check too — via `act_journal_wire` (R-16) | — | — |
| R-8 | **narrowed b1** (B1-9): node history — first-parent of base; request — commit that added manifest; request head — `headRefOid` from PR merge-commit facts (`prs_containing_commit` + `pr_facts`), not second parent — squash supported; head object fetched via `refs/pull/N/head`. Editing or deleting manifest/stop after delivery → history `Unavailable` | spec requires manifest in approved head (§9.1 (a) item 0) and forbids rewriting delivered content; merge form is not restricted by contract | editing a delivered request blocks workstream history until resolved by human (fail-closed) |
| R-9 | **mechanism b1, b2** (B1-3, B2-1): node without `review/v1` event gets status only through old approval provenance — frontmatter signature placed by finalize-PR of old request **of this workstream**, node — among its candidate files with `approval_pending` in its head, candidate merged by same account at same time, and admission verdict before activation — result of **full old contract**: byte part (`legacy_contract_refusal`) and `approve_node._legacy_outcome` — published snapshot, pin `approval-policy-source/v1` from request record in run ledger, fingerprint, `authorized_signature` by old allowlist (b3, B3-1); each link has its own refusal code; no request record or pin — refusal, policy unavailable — `unavailable`, never `approved` | rule — spec §9.1 (a) item 3 and :747, no fallback to «no event»; only the chain mechanism remains for the plan | chain relies on SSOT of branch forms; renaming form without migration gives `legacy_provenance` (fail-closed) |
| R-10 | **mechanism b1** (B1-5): `gate-check` S4/S8 — `--act-mode` by `product_mode` (mode history): `review` → provider; `PRE_MIGRATION`/`merge` → `legacy`; record deleted, rollback `review → merge`, no binding, unread history → step stop | O14 requires admission result; spec §10 forbids deriving mode from a single current value | product in `merge` with already delivered `review/v1` request (impossible per §10 barrier) hits `GC-ACT-MODE-CONFLICT` — fail-closed |
| R-11 | **extended b1** (B1-15): envelope check after finalize merge — byte equality with `render_envelope(expected)` on finalize merge-commit **and** reachability of that commit from base (`is_ancestor`); `reopen` — presence and identity of `StopRecord` in stop-PR, reachability of its merge-commit | previous revision referenced Task 14 from Task 13; delivery to the right base is part of «envelope in base» assertion | none |
| R-12 | Vendored `contracts/approval-facts/` — in authority-root and `_HARNESS_PREFIXES` | act-core test data protected the same way as the tests themselves `tests/test_act_*` (Part A notes, line 10) | PR changing only vectors is merged by human |
| R-13 | **resolved by owner 01.11 (B-1)**: hybrid — bytes of all `approvals/` in DAG hash as optimization; before each no-op §I5, `review/v1` nodes re-verified (`Statuses.of`), hash alone does not give no-op | — | — |
| R-14 | `--repropose` for brief moves from Task 13a to Task 17 | brief request with activation pin (`v2`) only appears with M2 discovery — nothing to repropose before that | until Part C, the exit for a brief is a new request via `brief-propose` |
| R-15 | **strengthened b1** (B1-13): barrier considers a merged legacy-candidate cleared only if every node given to candidate for approval (`approval_pending` in its head, composition — independent of finalize) is signed by this or a later act in base; empty composition — live item; node pins are not judged | §10 item 2 asks «delivered or invalidated», not «node without debt»; pin drift after a valid act — node debt | a node with pin debt passes the barrier and stalls at the delivery gate |
| R-16 | Merge pre-check writes perimeter journal via narrow client `act_journal_wire`: in `df` installation — publisher protocol `df/publisher-request/v1` (`sudo -n -u df-publisher df-publish`), in dev mode — same SQLite storage (block rule and `pending` insert in `BEGIN IMMEDIATE`); format match keeps test on a single db file | spec §6.3 requires journal at every consumer; merge wiring chain cannot include `df/` without changing the review process for those paths (owner decision, not plan) | second writer of the same storage: schema divergence caught by equality test with `df.publisher.perimeter`, `pending` epoch number assigned by full journal |
| R-17 | Judged object identity — one per object: `RequestIdentity(product, ws_id, request_id)` + DAG node paths + manifest bytes in approved head; for envelope — all `Envelope` fields; for old act — workstream, node in candidate, bytes, old pins; migration marker — `<!-- act-migrated: <product>/<ws_id>/<request_id> -->`. Registry maintained by task reviewer; meta-test (`tests/test_act_identity_table.py`, Task 16) verifies classification by «check-refusal is the place of judgment» rule (form detector — cross-check, doesn't prove completeness), exact reason per row via AST, and new checks for changed functions; each row traversal — mandatory mutation pass Task 16 Step 4a | revisions b1 and b2 found places checking only part of components (B1-1/2/13/14/15, B2-1/B2-3) — second round of same class; spec does not define marker format | old-form markers (`approve-W-K-A` without product and workstream) are not accepted by barrier — re-issued with `--invalidate` |

**Spec questions** (plan does not absorb; list — in revision report): C-1 — anonymous REST
(spec §6.2, 60 requests/h per IP) vs reading both trust source histories before **every**
decision: estimated 20–40 requests per decision without cross-process cache; **resolved by owner
01.11** — read-only history token (spec rev 18 §6.2; section "Owner Decision 01.11 (C-1)",
Task 11c). C-2 — O11 (policy source branch must be default branch) — new constraint not in §6.1;
absorbed as fail-closed precondition H1/H2, but should be added to the spec; **resolved by owner
01.11** — added to spec rev 18 §6.1 p. 1 (section "Owner Decision 01.11 (C-1)", p. C-2),
no new task. C-3 — §9.1 (a) p. 4
("derived status from verified envelope" in the canonical DAG hash) requires forge reads in
`_content_anchor`, which currently does not do them; **resolved by owner 01.11 (B-1 below)**: hash
remains local, verified status is queried before each no-op.


### Fixes from review b1

Review `plan-review-b1` (3 blocker, 12 major, 3 minor). Signed spec is mandatory: plan does not
resolve deviations. R-1, R-4, R-7 removed (spec literally), R-13 converted to owner question
B-1, R-8–R-11 and R-15 rewritten per spec; new R-16, R-17 — mechanisms, not deviations.

- **B1-1, B1-2, B1-13, B1-14, B1-15 — one class**: judgment verified only part of object identity.
  One identity per object introduced (`governance/act_identity.py`, Task 12a Step 5a; R-17) and
  table below; for each missing component — a negative twin.
- **B1-3**: legacy node — only old approval provenance + admission (`LegacyProbe`, Task 14;
  R-9); no fallback to «no `review/v1` event».
- **B1-4**: journal required everywhere, including pre-check (`act_journal_wire`, R-16);
  `HistoryViolation` of any epoch — perimeter event (R-4 removed).
- **B1-5**: product mode — `act_trust.product_mode` by `ACT_MODE` history: `PRE_MIGRATION` (record
  never existed) is distinct from deleted record, `review → merge` rollback and binding loss
  (`Unavailable`); single point `act_status.mode_probe` for gates, DAG and request creation.
- **B1-6**: C-3 — owner question B-1; default variant hashes all `approvals/` files
  (no supersede hole), test «same node bytes, new generation — different hash, no-op does not hide».
- **B1-7, B1-8 — one class**: `Ops` surface change did not reach all call sites. Two
  static traversals: `test_every_gate_check_site_names_act_mode` (Task 11 — all calls,
  overrides and forwardings of `gate_check_*`) and `test_new_ops_surface_reached_only_behind_mode_probe`
  (Task 14 — new `Ops` methods only from `act_*`, history reads outside `act_*` — only behind
  `mode_probe`).
- **B1-9**: request head — from PR facts (squash supported), full cycle test «squash → read →
  `--repropose`» (Task 13a).
- **B1-10**: `load_anchor_times` reads all anchors, `load_ranges` — all epochs with anchor ≤ t;
  integration test of loader with admission for epoch 2 transition (Task 12a).
- **B1-11**: derived App token does not self-report: pre-check in App mode runs with
  `GH_TOKEN=""`, App installations verified at key holder (`app_installations`), other
  credentials — as usual; end-to-end test App → `act_premerge` → `load_trust` (Task 15a).
- **B1-12**: both App self-report lists — all pages with completeness check, otherwise `Unavailable`;
  HTTP without redirects (`_NoRedirect`).
- **B1-16**: JWT test verifies signature without run clocks, `iat`/`exp` — separately.
- **B1-17**: Task 13 commit composition listed for each decision variant on Part A item 9.
- **B1-18**: journal event contains the real `approval_policy_repository_id`; event fields test.

**Judged object identity — classification by rule, detector — cross-check**
(revisions b3–b5). Registry — `tests/test_act_identity_table.py` (Task 16); maintained by task reviewer:
refusal form detector catches typical forms (return/assignment `Unavailable`/`Rejected`/…, `cls(...,
error=…)`, «refusal | None», `raise`), but completeness is not proven — refusal of other form added manually.
Composition: 224 definitions (13 Part B modules and 18 additions to existing
modules) and 15 new checks inside modified existing functions (`MODIFIED_EXISTING`,
key `<function>#<check>`); `JUDGMENT` — 135 places, 258 lines; `NOT_JUDGMENT` — 104.
Row = component × check function × check literal (exactly one in its source) ×
twin × assertion literal (enters via AST into `assert` about result or `pytest.raises(match=)`).

| Judgment location | Component → check function |
|---|---|
| `act_facts._call` | library_exception |
| `act_facts._own` | steward_unavailable |
| `act_anon.AnonTransport.send` | memo_only_sha, relative_get |
| `act_anon._response` | size_limit |
| `act_anon.AnonTransport._fetch` | transport_failure |
| `act_anon.contents_bytes` | blob_oid, absent, unreadable |
| `act_check.check_delivery` | product → `act_check._pinned_policy`, act_head → `act_decision.decide` |
| `act_check.live_policy_refusal` | current_activation |
| `act_check._admission` | mode_after_review, marker_before_bootstrap |
| `act_check._epoch_at` | interepoch_gap |
| `act_check._span` | activation_order |
| `act_check._pinned_policy` | activation_pin, mixed_set |
| `act_check._decide` | approver → `act_decision.decide`, dismissal → `act_decision.decide`, merger → `act_decision.decide`, bytes → `act_decision._delivery_refusal`, content → `act_decision._delivery_refusal` |
| `act_check._legacy_verdict` | legacy_missing |
| `act_trust.parse_binding` | transport, keys, ids |
| `act_trust.load_binding` | owner, absent |
| `act_trust._get` | http_status |
| `act_trust._named` | full_name, public |
| `act_trust._chain` | commit_identity |
| `act_trust._journal_versions` | journal_deleted |
| `act_trust._checked_epochs` | bootstrap_first, transition |
| `act_trust.read_trust_snapshot` | head_named |
| `act_trust.gh_get` | gh_failed, not_json |
| `act_trust._self_report` | push_on_policy, push_on_df_trust, unreadable |
| `act_trust._rulesets` | pull_request_rule |
| `act_trust._rebase` | rebase_true, rebase_hidden |
| `act_trust._register` | violation_event |
| `act_trust._snapshot_for_decision` | blocked, stale |
| `act_trust.load_trust` | violation_wins |
| `act_trust.policy_set` | bytes_vs_activation, actors_file |
| `act_trust.load_ranges` | history_violation, unknown_anchor |
| `act_trust._modes` | unread_set |
| `act_trust.product_mode` | never_entered, removed, rolled_back, prior_epoch |
| `act_trust.current_activation` | open_epoch |
| `act_journal.ForgeEpochs.head` | root |
| `act_journal._status_of` | snapshot_identity, state |
| `act_journal.DevJournal._open` | store |
| `act_journal.DevJournal.status` | stale → `act_journal._status_of`, lost → `act_journal.DevJournal._open` |
| `act_journal.DevJournal.record` | store_refused |
| `act_journal.InstalledJournal.status` | df_run → `act_journal.journal_for` |
| `act_journal.InstalledJournal.record` | refused |
| `act_journal.journal_for` | df_run |
| `act_journal_wire.WireJournal._call` | garbled |
| `act_journal_wire.WireJournal.status` | snapshot_identity |
| `act_journal_wire.WireJournal.record` | refused |
| `act_journal_wire.DevStoreJournal._open` | restore, missing |
| `act_journal_wire.DevStoreJournal.status` | blocking |
| `act_journal_wire.DevStoreJournal.record` | insert_failed |
| `act_journal_wire.journal_for_premerge` | df_run |
| `act_context.delivery_verdict` | not_merged, legacy_only_unmarked |
| `act_identity.manifest_refusal` | product, ws_id, request_id |
| `act_identity.paths_refusal` | node_in_dag, node_path |
| `act_identity.head_manifest_refusal` | in_head, bytes |
| `act_status.pr_for_merge` | exactly_one |
| `act_status._pr_head` | head_fetched |
| `act_status._event` | request:path, request:no_pr, immutable, stop:ws_id, stop:path |
| `act_status.load_history` | base_unread |
| `act_status.Decider._binding` | identity, head_manifest, upstream_pins |
| `act_status.Decider.__call__` | memo_key, memo_request |
| `act_status.Decider.trust` | binding |
| `act_status.Decider._head_hashes` | head_bytes |
| `act_status.Decider._decide` | merge_commit, head_sha |
| `act_status.Decider.legacy` | contract_result |
| `act_status.candidate_identity` | ssot_roundtrip |
| `act_status.legacy_contract_refusal` | pending, bytes, hash_field, pins |
| `act_status.LegacyProbe.__call__` | edit_in_history, signature_commit |
| `act_status.LegacyProbe._finalize_branch` | via_pr, finalize_form |
| `act_status.LegacyProbe._candidate` | ws_id, candidate_exists, candidate_merged, candidate_merger, candidate_time, ledger_record, ledger_candidate, ledger_node |
| `act_status.LegacyProbe._offered` | node_in_candidate |
| `act_status.LegacyProbe._verdict` | admission |
| `act_status.LegacyProbe._verdict.contract` | byte_contract |
| `act_status.Statuses.of` | memo_node |
| `act_status.Statuses.is_review` | no_event |
| `act_status.Statuses._legacy` | debt_first |
| `act_status.Statuses._compute` | stop, upstream, delivery_verdict |
| `act_status.Statuses._envelope` | envelope:node → `act_envelope.envelope_refusal`, envelope:request_id → `act_envelope.envelope_refusal`, envelope:generation → `act_envelope.envelope_refusal`, envelope:manifest_path → `act_envelope.envelope_refusal`, envelope:head_sha → `act_envelope.envelope_refusal`, envelope:self_hash → `act_envelope.envelope_refusal`, envelope:upstream_pins → `act_envelope.envelope_refusal`, envelope:merge_commit → `act_envelope.envelope_refusal`, envelope:review_id → `act_envelope.envelope_refusal`, envelope:policy → `act_envelope.envelope_refusal`, ws_id → `act_envelope.envelope_refusal`, node_bytes → `act_envelope.envelope_refusal`, current_pins → `act_envelope.envelope_refusal`, generation → `act_envelope.envelope_refusal` |
| `act_status._blobs.read` | inputs_unread |
| `act_status.live_policy` | binding |
| `act_status.gate_run` | legacy_mode, snapshot_digest |
| `act_node.creation` | mode_unset, draining, review_v1_off |
| `act_node._manifest` | parseable |
| `act_node._binding_refusal` | identity, upstream_pins |
| `act_node._check_marked` | act_mirror |
| `act_node.route` | merged_unmarked_mode |
| `act_node._open` | mode, live_pin, head, act |
| `act_node._legacy.verdict` | halt |
| `act_node._head_hashes` | head_bytes |
| `act_node._merged` | rejected |
| `act_node._record_act` | recorded_act |
| `act_node.envelope_commit_defect` | paths, bytes |
| `act_node._finalize` | commit_made |
| `act_node._reconcile_finalize` | envelope:node, envelope:request_id, envelope:generation, envelope:manifest_path, envelope:head_sha, envelope:self_hash, envelope:upstream_pins, envelope:merge_commit, envelope:review_id, envelope:policy |
| `act_node._require_in_base` | in_base |
| `act_node.reopen` | none, other_node, other_generation, other_reason, in_base, current_event_after, already_stopped |
| `act_node.repropose` | unknown, completed |
| `act_premerge.request_of_branch` | form |
| `act_premerge._trust` | binding, journal, app_unknown, app_violation |
| `act_premerge._live` | mode_unset, not_review |
| `act_premerge._check` | identity, manifest_present, merger, skew, reread |
| `act_premerge._act` | head_sha, act |
| `act_app_token._pages` | completeness, total_count |
| `act_app_token._token` | token |
| `act_app_token.app_identity` | app, installation |
| `act_app_token.installations_refusal` | trust_repo, second_page |
| `act_barrier._marked` | absent, unparsed, foreign |
| `act_barrier._migrated` | author, edited, identity |
| `act_barrier._signed` | status, signer |
| `act_barrier._candidate_nodes` | pending |
| `act_barrier._legacy_resolved` | finalize_merged, node_in_base, nodes_found |
| `act_barrier._judge` | brief_open, brief_merged, open_unmarked |
| `act_barrier._local_brief_stamp` | run, file |
| `act_barrier._local_items` | live_local, unreadable |
| `act_barrier.live_unmarked` | draining, attestation, pagination |
| `act_barrier.live_review_requests` | product_gaps |
| `act_barrier.invalidate` | human, ws_id |
| `approve_node._legacy_outcome` | old_allowlist, old_pin_missing, old_pin_substituted, old_pin_unavailable, old_pin_superseded, snapshot_published |
| `approval_ledger.successor_of` | single_successor |
| `act_barrier._identity` | request_form |
| `ops.RealOps.first_parent_changes` | git_failed |
| `approve_node._propose#act_incompatible` | act |
| `approve_node._propose#other_pin` | policy_pin |
| `approve_node._propose#status_unavailable` | status |
| `approve_node._propose#successor_joins_live` | successor |
| `approve_node.read_dag_state#mode_unset` | mode |
| `approve_node.read_dag_state#status_unavailable` | status |
| `approve_node.read_dag_state#review_debt` | debt |
| `approve_node._require_upstream_ready#mode_unset` | mode |
| `approve_node._require_upstream_ready#upstream_unavailable` | status |
| `approve_node._require_upstream_ready#upstream_not_approved` | debt |
| `approve_node._try_agent_merge#form` | form |
| `runner._step_gate#act_mode_unset` | mode |
| `runner._step_s8#act_mode_unset` | mode |
| `act_envelope.envelope_refusal#bytes` | bytes |
| `act_envelope.envelope_refusal#pins` | pins |
| `ops.RealOps.pr_body_fact` | gh_failed |

**`Ops` surface change rule** (B1-7/B1-8): every task changing a signature or adding an `Ops`
method carries a static traversal of all call sites, overrides and forwardings in
`governance/` and `tests/` — the list of locations is verified against the tree at task execution, not from
plan memory.

**B-1 — resolved by owner 01.11** (revision b1, B1-6; spec question C-3) — canonical DAG hash
for `review/v1` nodes. Owner's words: "B-1 — local content hash is acceptable as optimization,
but it does not replace the approval check. Before a successful no-op for review/v1 the current
admission is verified." Hybrid accepted (Task 14): variant (b) — hash as optimization — plus fresh check
`Statuses.of` of `review/v1` nodes before each success without full path (`act_status.noop_refusal`). Question
history (before decision). Spec §9.1 (a) p. 4: "derived status from verified envelope enters the canonical projection".

- **(a) Spec literally** — `_content_anchor` gets the verified status `Statuses.of` and
  substitutes it for the `status` of the `review/v1` node. Consequences: trusted context and forge reads
  in all four `_content_anchor` locations (currently without forge), every no-op §I5 spends
  anonymous quota (C-1; after 01.11 decision — history token quota if configured, Task 11c);
  forge unavailability — `Unavailable` instead of no-op.
- **(b) Bytes of all workstream `approvals/` files** (envelopes, manifests, stops) in the hash manifest.
  Consequences: without forge; any new generation, stop, supersede changes the hash — no-op will not
  hide an admission change; hash also changes from bytes not affecting admission (extra §I5 round,
  not a skip).
- **Implementer's recommendation was (b)** — same guarantee "admission change not hidden", without
  forge reads in `_content_anchor`; cost — extra rounds. Step `_canonical_dag_hash` Task 14 was marked
  "awaiting owner decision B-1"; listing — variant (b), test
  `test_canonical_hash_sees_new_generation_and_stops` passes for both variants.

### Fixes from review b2

Review `plan-review-b2` (1 blocker, 3 major); 15 of 18 b1 findings closed, B1-3, B1-6, B1-9 —
partially. B2-1 and B2-3 — second round of «judged object identity» class, so the mechanism is
fixed, not instances: table R-17 rebuilt from listings (each function with positive
judgment × each component → twin through that entry), table data — in meta-test
`tests/test_act_identity_table.py` (Task 16), which fails on a row without a test, on a missing
test and on a new function with positive judgment marker outside the table.

- **B2-1**: `LegacyProbe` ties old act to run workstream (branch form — circular
  substitution in SSOT), to node (among candidate files with `approval_pending` in its head) and to its
  bytes and pins (`legacy_contract_refusal`); `Decider.legacy(pr, contract)` returns the result
  of this check — no unconditional `LegacyAccepted` in code. Twins: foreign workstream, node not from
  candidate, node not on approval, modified bytes, signature under different pins, contract via
  `Decider.legacy`.
- **B2-2**: `approvals/` directory for hash — from workstream identity via producer
  (`envelope_path(ws_id, …)`), not from `bundle_dir`; twins `bundle_dir=spec`, foreign workstream and
  root `approvals/`; value with `approvals/` — epoch `v3`, incomparable with `v2`, so
  `_delivered_content_anchor` without `approvals/` gives `comparison: unavailable`, not a false
  match.
- **B2-3**: added places `_event` (request and stop), `Decider` memory and `Statuses.of`,
  `Statuses._envelope` for all envelope fields, `envelope_commit_defect`, `_reconcile_finalize` for
  all envelope fields, `reopen` (foreign node, generation, bytes, out of base, plus verification of active
  event by re-read history), pre-check (`product`, facts head); table above.
- **B2-4**: end-to-end squash test synchronizes target before reading history; separate test
  of loading squash head missing from clone (`git clone --no-local`), and its twin without
  `refs/pull/N/head` — `Unavailable` (`_pr_head` after failed load no longer returns
  the head).
- **Side note**: `_surface_offenders` verifies that `mode_probe` is called as a top-level
  function statement (not in a branch/loop/`try`/lambda) and **before** the first history read;
  why this is sufficient — in Task 14.
- `tests/harness_trust.py` already removes leading environment assignments — the caveat about editing
  a protected file in Task 15a is removed.

### Fixes from Review b3

Review `plan-review-b3` (1 blocker, 3 major); B1-3, B2-1, B2-3 — partially. Third round of one
class — mechanism changes: judgment location registry became exhaustive, counterparts — precise.

- **B3-1**: old path executes the FULL old contract with the same code as the old path
  (`approve_node._legacy_outcome` extracted in Task 14 Step 3a — previously `LegacyProbe`, Task 13 consumes it):
  published snapshot, pin `approval-policy-source/v1` from request record in run ledger
  (record must name this candidate and this node), fingerprint, `authorized_signature`
  of merger per old allowlist. End-to-end counterparts through `LegacyProbe → Decider.legacy →
  delivery_verdict → check_delivery`: merger outside old allowlist, pin absent / substituted /
  unavailable / replaced by new version, snapshot not published, no request record / about different
  candidate / without node. Consequence (migration question, not plan): a node approved on another
  installation or whose ledger is lost, in `review` product gets `not_approved:legacy_no_ledger_record`
  and is re-approved via a `review/v1` request.
- **B3-2**: name-markers replaced by exhaustive classification: all top-level functions and methods of
  13 Part B modules — exactly in `JUDGMENT` (with components and counterparts) or `NOT_JUDGMENT` (with
  reason); markers — only cross-check. Added locations named by review
  (`Decider._binding`, `legacy_contract_refusal`, `_require_in_base`, `act_premerge._check`,
  `act_barrier._signed`, `_judge`, `_local_brief_stamp`, `live_unmarked`) and all other judgment
  locations in `act_check`, `act_trust`, journals, `act_context`, `act_identity`, `act_anon`,
  `act_app_token`; new counterparts where they were missing (`current_activation`,
  `candidate_identity`, `_manifest`, `_local_items`, `_local_brief_stamp`, `_signed` by status).
- **B3-3**: each old act check has its own code (`act_status.NO_EDIT … PINS` and
  `_legacy_outcome` codes), counterpart verifies exactly it, input constructed so all previous checks
  pass. `_binding_refusal`: component substituted in the head manifest itself with correct mirrors —
  refusal is exactly `_binding_refusal` with component reason. Envelope and barrier counterparts
  verify exact reason. `reopen`: counterpart "new node event between first read and stop check".
- **B3-4**: `reopen[other_reason]` and neighboring substitutions lie in OPEN stop-PR that `reopen`
  itself merges after the first history read; already delivered stop — separate idempotency test.
- **Mutation pass** (scratch): legacy path — 24 mutations, barrier — 25; disabling each
  check is killed by at least one counterpart (49/49). Survivors in the first pass closed:
  `finalize` open/closed without merge (new counterpart), `brief-PR OPEN` (exact text of item);
  unreachable old code account check removed (guaranteed by early merger check).

### Fixes from Review b4

Review `plan-review-b4` (4 major; B2-3, B3-2, B3-3 — partially, entire "classification and
counterparts" class). Remaining class properties made mechanical:

- **B3-5 (composition)**: registry assembled from final code of all tasks, including 13a
  (`_create_successor`, `repropose`) and definitions Part B adds to existing
  modules (`EXISTING_ADDITIONS`: `ops._gate_check_exe`, `_act_args`, `Ops`/`RealOps` ×
  `gate_snapshot_digest`/`first_parent_changes`/`pr_body_fact`; `approval_ledger.record_review_act`,
  `audit_events`, `record_audit`, `successor_of`; `act_decision.find_act`, `merger_allowed`;
  `act_envelope.expected_envelope`; `act_settings.config_home`; `approve_node._legacy_outcome`,
  `_review_debt`). AST traversal is recursive, with qualified names; delegating closures
  classified (`LegacyProbe._verdict.contract`, `_blobs.read`, `act_node._legacy.verdict` —
  judgment locations; `app_installations.check`, `real_deps.journal`,
  `InstalledJournal.status.reload`, `_gate_statuses.text_of` — no, with reason). Modified
  existing functions (not additions) judge through Part B judgment locations they call:
  `approve_node._advance`/`_propose`/`read_dag_state`/`_require_upstream_ready` → `act_node.route`,
  `mode_probe`, `Statuses`; `_try_agent_merge(form=)` → `envelope_commit_defect`;
  `_reconcile_candidate` → `_legacy_outcome`; `runner._step_gate`/`_step_s8` → `gate_run`;
  `task_bridge._canonical_dag_hash`/`_content_anchor` — hash (B-1), not judgment;
  `act_envelope.envelope_refusal` — envelope checks (counterparts `Statuses._envelope`).
- **B3-6 (classification rule)**: `NOT_JUDGMENT` is valid only if the body has no conditional
  path to refusal (`raise`, `return Unavailable/Rejected/Violation/_Stop/LegacyHalt`,
  `_unresolved`, `_invalidate`, response `unavailable:`/`not_approved:`, conditional `return False`,
  form "refusal | None"); meta-test verifies this for each definition. Audit of previous
  `NOT_JUDGMENT` by rule moved 25 definitions to `JUDGMENT`: `_status_of`, `_record_act`, `_open`
  (named by review) and `act_facts._call`/`_own`, `act_check._epoch_at`/`_span`, `act_trust._get`/
  `gh_get`/`_register`/`_modes`, `act_journal.ForgeEpochs.head`/`DevJournal._open`/`record`/
  `InstalledJournal.record`, `act_journal_wire.WireJournal._call`/`record`/
  `DevStoreJournal._open`/`record`, `act_status.load_history`/`Decider._head_hashes`,
  `act_node._head_hashes`/`_finalize`, `act_app_token._token`, `act_barrier._identity`; first
  visible to recursive traversal and composition — `_blobs.read`, `_legacy.verdict`,
  `LegacyProbe._verdict.contract`, `RealOps.first_parent_changes`/`pr_body_fact`, `successor_of`,
  `_legacy_outcome`, `repropose`.
  False positives — `GUARD_EXEMPT` (3, with reason).
- **B3-7/B3-8 (exact reason)**: each row has a check literal (exactly once in its function source) and
  counterpart assertion literal; meta-test verifies both and rejects assertions
  not naming the reason (only type/exit code). Checks sharing one reason are separated:
  `envelope_refusal` (bytes / pins), `act_barrier._marked`/`_migrated`/`_signed`/
  `_local_brief_stamp` (`Unmarked(reason)`, reason codes), `Decider._binding` (`identity` /
  `copy`). Specific review cases: `upstream_pins` — ledger mirror consistent with manifest,
  only `_binding_refusal` fires; `_act × head_sha` — approve is on `--head`, refusal only by
  head check; `app_identity` — other responses succeed, reason `GET /app: HTTP 403`;
  `_require_in_base × stop` removed (reopen calls `_in_base` itself; row `reopen × in_base`).
  `request_of_branch` — unreachable finalize suffix check removed (full pattern match covers it). `act_premerge` counterparts verify reason in stderr.
- **Mutation pass** (scratch, all rows with executable counterpart — 200 of 240; 40 rows
  `test_act_node.py`/`test_act_repropose.py` require `World` stand): disabling check (condition
  → `False`, for "accepting" checks and closures — prescribed substitution) caught by counterpart
  assertion in 164 rows (138 automatically, 26 by prescribed substitution); in 36 rows disabling
  condition crashes production code with exception (structural check) or is not applicable
  (exception handler) — for these, reason substitution (operator O3) caught by counterpart
  assertion in all 36. Survivors 0, unhandled errors 0. Bytecode cleared between mutants
  (`-B`, `__pycache__`): in b3 pass this was not done, its numbers may have been inflated.
- Reference to Task 13 in Task 12 explanation corrected to Task 14 Step 3a.

### Fixes from Review b5

Review `plan-review-b5` (3 major, 1 minor; B2-3, B3-2, B3-3, B3-6, B3-8 — partially). Meta-test
guarantees aligned with what it actually checks:

- **B3-9**: in `JUDGMENT` — `Decider.trust`, `act_anon._response` and `AnonTransport._fetch` (with
  counterparts); new checks inside modified existing functions — `MODIFIED_EXISTING` with
  keys `<function>#<check>`: `_propose` (incompatible act, different pin, unset status, successor
  with live request), `read_dag_state` (mode, status, review/v1 debt),
  `_require_upstream_ready` (mode, upstream not set / not approved), `_try_agent_merge#form`,
  `runner._step_gate`/`_step_s8` (mode not set), `envelope_refusal` (bytes / pins); other
  modified functions — with reason "no new check". Fragments `_require_upstream_ready`,
  `_step_s8` and successor checks written as code (literals pinned). Detector extended with
  assigned refusals and `cls(..., error=…)`; plan text and registry docstring no longer
  assert completeness — detector is a cross-check, registry maintained by task reviewer.
- **B3-10**: reason-to-assertion link — via AST: literal or related name
  (assignment, `parametrize` parameter, module constant, derived names) enters `assert`
  about result or `pytest.raises(match=)`; mechanism self-check — 8 counterparts
  (`test_reason_link_mechanism`: literal only in assignment, only in comment, constant
  without use, only exit code — refusal; in `assert`, via name, `match=` — accepted).
- **B3-11**: counterparts check result type before accessing fields (`ForgeEpochs.head`,
  `_rebase`, direct counterparts `_call`/`_own`); for structural checks — bypass operators with
  correct data (`BYPASS` in `tests/act_mutation.py`), O3 counts only as reason check and does not close the row; unreachable `check_delivery` check "not merged" (duplicated by `decide`) removed from rows; production code not changed for mutations.
- **B3-12**: Task 16 Step 4a — mandatory `tests/act_mutation.py` pass over ALL rows, including
  53 rows on `World` stand and runner; result committed to SDD workspace
  (`docs/superpowers/plans/2026-10-12-approval-act-review.runs/`); `survived`/`error`/`n/a`/not-run
  row blocks commit, exception — only `RULED` record with reason.
- **Mutation pass during revision** (scratch, -B): 205 of 258 rows executable — 201 closed
  by bypass (144 condition → `False`, 57 `BYPASS`), 4 in `RULED` (journal storage unavailable /
  lost, no lock file, PR not merged — no data to continue); no survivors, no errors. 53 rows (`World`, runner, modified function checks) — Step 4a.

### Fixes from review b6

Review `plan-review-b6` (5 major, all in b5 diff). These five only:

- **B6-1**: `_require_upstream_ready` fragment passes local `text` of the function
  (`_review_debt(up, text, verdict)`), not `texts[up]` from `read_dag_state`. Verified
  by substituting the fragment into the real Part A function (scratch): mode not set, upstream
  `unavailable:`, upstream not approved (debt reason `review_v1`) and `pre_migration` (previous
  Part A behavior) — 4 passed.
- **B6-2**: `act_incompatible` / `other_pin` counterparts built on two nodes of the same step
  (`design` and `acceptance` — both waiting on `behaviour-spec`): `_level_three` approves
  charter → requirements → behaviour-spec on `pre_migration`, then mode `review` and statuses
  of three nodes "approved"; live request over `design` created with one act/activation, `acceptance`
  joined by another — guard refusal, no skip. Successor counterpart calls approval of
  `acceptance` with `predecessor=…` over which no live request exists — execution does not reach `_advance`,
  new guard refuses. Production routing unchanged.
- **B6-3**: `asserts_reason` analyzes only `Assert.test` (`Assert.msg` message
  excluded); `assert "LITERAL"` rejected; literal must be compared against an expression
  derived from result (name from call, attribute/subscript/call over it; `in`/`==`,
  `startswith`/`endswith` over derived, `raises(match=)`). Self-checks extended with three
  negatives: reason only in `assert` message, reason via name only in message,
  tautology `assert "REASON"`. Counterparts relying on message or literal without
  comparison to result rewritten (`memo_only_sha`, `memo_request`, `head_sha`,
  `ssot_roundtrip`, `stale`, `violation_wins`, barrier marker).
- **B6-4**: `tests/act_mutation.py --check` — operator applicability to ALL rows without
  counterparts; Step 4a starts with it. During revision **259/259**: 249 — by scratch code (186
  condition → `False`, 58 `BYPASS`, 5 `RULED`), 10 rows `<function>#<check>` — by AST
  of plan fragments (scratch has no Part B hooks; 9 condition → `False`, 1 `BYPASS`). Check
  function lookup — over all same-name definitions, not the first one (protocol and
  implementation with one name; in scratch this gave a false `n/a` for `RealOps.pr_body_fact`). Found and fixed: `act_node._manifest:
  parseable` (`except RequestError`) — `BYPASS` "unreadable manifest = no manifest"
  (`return None`): counterpart expects `invalidated` with reason "manifest … unreadable";
  `_try_agent_merge#form` (IfExp `form() if form is not None`, literal not in condition) — `BYPASS`
  `defect = None` (no form defect → agent merge).
- **B6-5**: row `check_delivery × not_merged` restored (counterpart
  `test_not_merged_waits`: `check_delivery(context(merged=False)) == WaitingDelivery()`).
  Disabling guard does not reach `decide`: `parse_ts(None)` crashes earlier — bypass with
  correct data would substitute the merge fact itself, so row is in `RULED` with that reason.
  Previous b5 explanation ("unreachable, duplicated by `decide`") was incorrect.
- **Mutations of affected rows** (scratch, -B): 11 closed (9 condition → `False`, 2 `BYPASS`),
  `not_merged` — `ruled`; `act_node._manifest:parseable`, `_try_agent_merge#form` and
  runner/`_propose` rows — on `World` stand / with Part B hooks, run — Step 4a.

### Fix from Review b7

Review `plan-review-b7` (B6-1/2/4/5 closed, B6-3 partially; 1 major):

- **B7-1**: `asserts_reason` tracks provenance of sides. Comparison is credited only
  if one side is rooted (base of `Name`/`Attribute`/`Subscript`/`Call` chain) in an observed
  value — local computation result, fixture or collector (`seen = []`), — and the other
  contains a literal or a name linked to it. Sides from pure expectations (literal, names
  linked to it without computation, module constants, local data from literals, `dict(…)`)
  are rejected. Conjuncts — only via `and`; `or`, `not`, IfExp and other forms are not
  credited (fail closed); `!=`/`not in`/`is not` — only when the registry literal
  covers the entire comparison with its operator. Self-checks: 20 (was 11) — added both
  Codex counterexamples (`expected["reason"] == expected["reason"]`,
  `assert True or got.reason == "REASON"`), `!=`, `not`, IfExp, `dict(…)`-expectation,
  constant vs literal; positive — `and` conjunct, `startswith`. One counterpart rewritten:
  `test_read_dag_state_review_debt` (generator in `any(...)` — unsupported form →
  explicit debt selection and reason comparison).

### Owner Decisions 01.11

Owner's words (01.11), verbatim:

> "P. 9 — B, with unified history state computation. B-1 — local content hash is acceptable
> as optimization, but it does not replace the approval check. Before a successful no-op for review/v1
> the current admission is verified."

- **Part A notes p. 9 → variant (B)** (Task 13 Step 8 — from "awaiting decision" to a concrete step):
  `act_envelope.node_history(history, node) -> NodeHistory(current, generation, top, ignored)` —
  single pass over node records; a request with generation not greater than active and a stop of a non-
  active generation (or without an accepted request) are ignored with reason, do not become
  an event and do not advance the generation. `current_event`, `next_generation`, `envelope_refusal`,
  `Statuses` (`of`, `is_review`, `_stopped`), `act_node.reopen`, `act_node.generation_of` derive
  from it; `generation_refusal` removed. Part A tests `test_non_monotonic_generation_refused`
  → `test_non_monotonic_request_ignored`, `test_stop_of_other_generation_refused` →
  `test_stop_of_other_generation_is_noop`; new — stop without request, request `g+1` after
  ignored record, consumer agreement (`test_history_consumers_agree`: 10 histories,
  `test_statuses_agree_with_node_history`: 5), stop does not make node of old path `review`;
  Task 14 test `test_ignored_record_then_next_generation_approves`. Variant (A) text — only
  as a decision history.
- **B-1 → hybrid** (Task 14, `_canonical_dag_hash` step — from "awaiting decision" to concrete):
  bytes of all `approvals/` workstream in DAG hash remain an optimization; before a traceless no-op
  §I5 the current admission is re-queried. Tests: same hash + node approved → no-op; same hash
  + stop delivered / review revoked / trusted context unavailable / mode not set → no-op absent,
  gate called; product pre-migration — statuses not read.
- **Fixes from d1** (review `plan-review-d1`, 2 major of one class — "another successful exit without
  fresh admission check"; second class instance → list, not a patch). Owner rule
  "before a successful no-op for review/v1 the current admission is verified" applied to **any
  successful early exit**: hash no-op, step repeat by saved `completed`, wave transition by
  completed request, return of already delivered PR, repeat delivery from intent,
  frontmatter proposal no-op. Single check point — `act_status.noop_refusal(state, ops,
  dag, nodes)` (Task 14): each named node with event `review/v1` — `approved` by
  `statuses_at_base`; mode not set / not `approved` / `unavailable:` — no success (fail
  closed); product not in `review` — previous rules, statuses not read (quota C-1 — one
  status read per such product exit in `review`). D1-1: `_propose` refuses on
  `Unavailable` mode immediately after `mode_probe`, before any no-op. D1-2: saved green S4/S8
  with unconfirmed admission is re-executed.

  List of successful early exits in paths Part B touches (`runner.py`,
  `task_bridge.py`, `approve_node.py`, `act_node.py` listings; verified against master `a16e305`):

  | # | Location | What it skips | Admission check | Test | Run status on refusal |
  |---|---|---|---|---|---|
  | 1 | `task_bridge.deliver_superseded`, no-op §I5 (equal `content_anchor`) | republication and §I12 gate | `_admission_refusal` before no-op; not confirmed — §I12 gate by previous rules | `test_review_noop_with_fresh_approval`, `test_review_noop_refused_without_fresh_approval[stop_delivered/act_revoked/trust_unavailable]`, `…_when_mode_unset` | unchanged (run `completed`; refusal — §I12 delivery gate, not run step) |
  | 2 | `deliver_superseded`, repeat `--replace-revision 1` | new revision, gate | `_require_admission` before `return repeated` | `test_stored_success_requires_admission[v1_replacement]` | unchanged (`completed`): refusal pertains to delivery, run status does not assert it |
  | 3 | `deliver_superseded`, `return_pr` (revision `completed`, PR open) | new revision, gate | `_require_admission` before return | `…[returned_pr]` | same |
  | 4 | `deliver_superseded`, `complete` (revision PR merged) | gate | same | `…[returned_merged]` | same |
  | 5 | `deliver_superseded`, `continue` with open PR | gate | same | `…[returned_open]` | same |
  | 6 | `deliver_superseded`, repeat delivery from intent (`started`, no PR) | §I12 gate (judged when intent was recorded) | `_require_admission` before `_recover_commit` (before effect) | `…[redo_intent]` | same |
  | 7 | `deliver_superseded`, open v1 | new revision, gate | `_require_admission` before return | `…[returned_v1]` | same |
  | 8 | `task_bridge.deliver_for_run`, `op completed` (incl. v1 replacement response) | §I12 gate | `_require_admission` after `pr` check | `…[for_run_completed]`, `test_for_run_completed_returns_pr_with_admission` | same |
  | 9 | `deliver_for_run`, existing PR adopted by branch | §I12 gate | `_require_admission` before `return existing` | `…[for_run_adopted]` | same |
  | 10 | `runner._step_gate`, saved `completed` S4 | steward S4 gate | `noop_refusal` on nodes at levels below wave; absent — gate re-runs | `test_s4_completed_gate_rerun_without_admission[stop_delivered/admission_unavailable]`, `test_s4_completed_gate_kept_with_admission` | already `running` (S4 runs only inside `advance` when `running`); `op_start` writes state before gate |
  | 11 | `runner._step_s8`, saved `completed`/`exit=0` | authoritative S8 gate | `noop_refusal` on all nodes; absent — gate re-runs | `test_s8_completed_gate_rerun_without_admission[…]`, `test_s8_completed_gate_kept_with_admission` | **`running` — saved until checkout and gate (d2, D2-2)**; previously stayed `completed` |
  | 12 | `runner._next_wave` (resume on completed request ~1058, two exits of `_finalize_wave`) | admission of wave nodes before next | `noop_refusal` on wave nodes; absent — `stopped_review` | `test_next_wave_needs_admission[…]` | `stopped_review` — `_stop_with_comment` saves status first |
  | 13 | `approve_node._propose`, mode `Unavailable` | any no-op | refusal immediately after `mode_probe` (D1-1) | `test_frontmatter_noop_refused_when_mode_unavailable` | not applicable (CLI); in runner — `_finalize_wave` → `stopped_review`/`stopped_stale` |
  | 14 | `approve_node._propose`, frontmatter no-op in product `review` (node without event) | provenance of old act (§9.1 (a) p. 3) | `Statuses.of` — not `approved` → new request; `unavailable:` → refusal | `test_frontmatter_noop_in_review_needs_status` | same |
  | 15 | `approve_node._propose`, `review/v1` node no-op | — | already `Statuses.of == approved` (Task 13) | `test_review_noop_needs_current_status` | same |
  | 16 | `approve_node.propose_from_source` | — | no successful exit without record; `creation` refuses on `Unavailable` before recording | — | — |
  | 17 | `approve_node` old finalize completions (`_reconcile_finalize`, "already in base") | — | only requests without marker; in product `review` `route` does not pass them to old code | — | — |
  | 18 | `act_node._reconcile_finalize` — "nodes approved" after finalize merge (race: stop delivered between act and merge) | approval announcement | `noop_refusal` on request nodes after envelope reconciliation: request completes, but no success — `RuntimeError` with actual state | `test_stop_between_act_and_finalize_merge_not_reported_approved` | request `completed`; in runner `_finalize_wave._approve` → `stopped_stale` (non-terminal) |
  | 19 | `act_node.reopen` "stop already delivered", `repropose` of completed | — | success — admission revocation / refusal, not approval | — | — |
  | 20 | other runner `completed` exits (`_step_wave_branch`, `_step_materialize_brief`, `_step_authoring`, `_step_commit`, `_step_edge`, `_step_candidate`, interview), `advance` on `merge completed` | — | admission not judged; next judging step — #10–12 | — | — |
  | 21 | `task_bridge.deliver_approve` | — | tasks-spec stamp, bundle nodes not judged (§I12, table) | — | — |

  Rows 1–14 and 18 — with check (15 places; 12 new in d1, row 18 — team-lead decision on
  stop/finalize race), remaining 6 — analyzed and require no checks (reason in row).
- **Fixes from d2** (review `plan-review-d2`): D2-1 — admission check sees **fresh base**: in
  one point, `act_status.noop_refusal`, before `statuses_at_base` — `fresh_base` (`git fetch
  origin <base>` → snapshot `origin/<base>`, `statuses_at_base(..., ref=…)`); update failure —
  refusal ("fresh base: …"), local possibly stale branch not read. Tests: local
  base "approved", stop delivered to origin → no success for S4, S8, `_next_wave`; `fetch`
  failed → no success (same three places). D2-2 — S8 on lost admission saves
  non-terminal `running` until checkout and gate; regression via `advance`: checkout crashes after
  detection — run not `completed`. "Run status on refusal" column above: terminal status
  leak was only in S8 (row 11); in bridge run stays `completed`
  intentionally — refusal pertains to delivery, not to run step.
- **Fixes from d3** (review `plan-review-d3`; second round of "fresh snapshot — not fresh product base"
  class → mechanism replaced): `act_status.fresh_base` returns **SHA**, not ref name.
  Source — `Ops.fetch_snapshot(target_dir, repo_slug, branch)`: `origin` must name exactly
  `repo_slug` (after `insteadOf`; lagging fork / foreign repo — refusal), explicit refspec
  `+refs/heads/<base>:refs/act/fresh/<base>` (independent of `remote.origin.fetch`), value —
  SHA of fetched object; URL not included in diagnostics. This SHA — **single snapshot** of all
  admission check reads: `_statuses(…, snapshot=)` passes it to `load_history` and `LegacyProbe`
  (previously local `state.base_ref` stayed there), `statuses_at_base(…, ref=)` — to bytes and
  node inputs. End-to-end tests on real git without substituting `statuses_at_base`: product with
  delivered stop and stale clone — `noop_refusal` sees stop, local
  base would give "approved"; non-standard `remote.origin.fetch` — snapshot fresh;
  `origin` → fork — refusal; product unavailable / no `origin` — refusal; ref records —
  history and provenance read only by snapshot SHA; S4, S8, `_next_wave` on same stand
  give no success.
- **Fixes from d4** (review `plan-review-d4`; simplification instead of parsing `origin`):
  - snapshot source — `RealOps._snapshot_url(repo_slug)` = `https://github.com/<repo_slug>.git`;
    clone `origin` not read or parsed; `repo_slug` must have form `owner/repo`
    (local path, `file://`, `..`, option — refusal without launching git); URL rewrite via
    `url.*.insteadOf` (`git ls-remote --get-url`) — refusal; local source — only
    override `_snapshot_url` in test subclass (`ProductOps`), neither config nor
    environment sets it;
  - `act_status.fresh_base` — context manager: unique call ref
    `refs/act/fresh/<uuid>` holds object until end of all admission check reads (`with` in
    `noop_refusal`) and deleted in `finally` (`Ops.drop_ref`);
  - `git fetch --quiet --no-tags --no-write-fetch-head --refmap= <url> +refs/heads/<base>:<ref>`;
    foreign branches (incl. `local-keep` from `remote.origin.fetch` mapping) and tracking refs
    not touched, `FETCH_HEAD` not written — test; `--refmap=` with URL source is redundant (git does not
    apply `remote.*.fetch` to fetch by URL, verified) — registry row in `RULED`;
  - read recording test extended: history, provenance, node bytes, envelope and direct inputs — one
    snapshot SHA, other reads — only by history commit SHAs;
  - interleaved calls (one — from lagging source) hold their own refs and read their own SHAs.
- **Fixes from d5** (review `plan-review-d5`: TOCTOU `insteadOf` and credentials for private
  product; team-lead decision — isolated snapshot repository):
  - `Ops.snapshot_open` creates a temporary bare repository (`mkdtemp`, deleted in `finally`
    `fresh_base`, including on exception) with `objects/info/alternates` pointing to product objects — nothing
    is written to the product repository (no refs, no `FETCH_HEAD`, no config);
  - each snapshot git call — `--git-dir=<temporary>` and environment from allowlist
    (`PATH`, `HOME`, locale, `TMPDIR`, certificates) + `GIT_CONFIG_NOSYSTEM=1`,
    `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_TERMINAL_PROMPT=0`, empty `GIT_ASKPASS`; no
    `GIT_*` from outside; temporary repository config — ours, without `url.*`: rewriting the source
    via product repository, global config or `GIT_CONFIG_*` is entirely impossible —
    separate `insteadOf` pre-check removed;
  - credentials: `-c credential.helper=` (reset) and `-c credential.helper=!gh auth
    git-credential` with `GH_CONFIG_DIR` of runner's profile (`REVIEW_GH_CONFIG_DIR`, like other
    `gh` agent calls); public product — anonymous; token not in argv or diagnostics;
  - all admission check reads (history, `LegacyProbe`, bytes, inputs, squash-PR head refetch) — via
    `SnapshotOps` (temporary repository + snapshot SHA). `SnapshotOps` — deny-by-default: five
    snapshot git methods and forge allowlist `SNAPSHOT_FORGE_METHODS` (`brief_pr_fact`, `find_pr`,
    `pr_facts`, `prs_containing_commit`, `repo_file_fact`, `policy_version_fact` — verified against
    all calls inside the check); any other method — `AttributeError` with method name, so
    new git read inside the check fails loudly instead of reading the clone. Tests: non-overridden
    git methods (`blob_in_commit`, `commit_files`, `checkout_and_pull`, `is_ancestor`, …) —
    refusal; meta-check — no allowlist method accepts `target_dir` or runs `git`;
  - tests: `insteadOf` injection into clone config, into global, via `GIT_CONFIG_COUNT`, into clone
    config between snapshot creation and fetch, inherited `GIT_DIR` — snapshot fresh; fetch command
    isolated (environment, helper reset, canonical URL); private product — token
    only from helper, global helper not involved; token not in argv or diagnostics;
    `gh` profile without token — public product read, request not interactive; snapshot
    deleted on exception; interleaved snapshots independent; end-to-end stale clone tests
    preserved;
  - deployment precondition (runner `gh` profile for private product) — in p. 8 above and in
    Task 14 next to `/etc/df/trust.toml` binding.
- **Fixes from d6** (review `plan-review-d6`: which credentials authenticate the snapshot fetch):
  D6-2 — snapshot git processes receive a fresh empty `HOME` (directory `home` inside the
  temporary snapshot directory, deleted with it) and `XDG_CONFIG_HOME` inside it; path of
  `REVIEW_GH_CONFIG_DIR` profile is resolved to absolute BEFORE HOME substitution and passed to
  the helper as `GH_CONFIG_DIR`. Regression: foreign `~/.netrc` and `~/.gitconfig` (with credential helper)
  in real HOME do not participate — snapshot fetch sees empty HOME, `gh` profile — absolute path.
- **Residual risk D6-1** (accepted by team-lead decision, not redesigned): `GH_CONFIG_DIR`
  does not isolate the system keyring — with empty profile `gh auth git-credential` may return
  the shared github.com token from keyring (`TokenFromKeyring("github.com")`), and the private product
  will be read with a broader token than the review profile has. Admission check integrity does not
  depend on who is reading: URL is canonical (`https://github.com/<repo_slug>.git`),
  content is addressed by snapshot SHA, reads — only from it; worst case —
  reading private product with a broader token (credential hygiene), not bypassing
  admission. Follow-up work (TODO): own credential helper reading token only from
  profile (`hosts.yml` of the profile), without keyring fallback — `gh` stores tokens in shared keyring with
  host key; trigger — requirement for credential isolation between profiles.
- **Task 16 registry**: `act_envelope.node_history` (3), `act_status.noop_refusal` (4 + 2 d2 + 2 d3),
  `act_status.fresh_base` (2), `ops.SnapshotOps.__getattr__` (1, deny), `ops.RealOps._snapshot_url` (1),
  `_credential_helper` (1),
  `_snapshot_env` (6, of which 2 — empty HOME and absolute profile, d6), `_snapshot_git` (1), `ops.RealOps.snapshot_open` (4, of which `--refmap=`/
  `FETCH_HEAD` — `RULED`),
  `runner._step_s8#run_status` (1),
  `task_bridge._require_admission` (1), `deliver_superseded#…` (7), `deliver_for_run#…` (2),
  `runner._step_gate#completed_admission`, `runner._step_s8#completed_admission`,
  `runner._next_wave#admission`, `approve_node._propose#mode_unavailable`,
  `#legacy_noop_review`; `current_event`/`next_generation` — in `MODIFIED_EXISTING`,
  `task_bridge._admission_refusal` — in `NOT_JUDGMENT` (delegates). Operator applicability —
  303/303 (291 by scratch code, 12 by AST fragments); new row mutations: 8 (p. 9, B-1) + 17
  (d1, executable in scratch) — all closed; `_propose#…` (2) — on `World` stand, Step 4a.
- **Spec letter**: B-1 now matches goal §9.1 (a) p. 4 (verified status queried before no-op),
  although status is not part of the hash projection itself; §9.1 p. 0a ("last delivered
  candidate whose manifest includes the node") in variant (B) reads as "last **accepted**" — spec
  wording fix proposed in revision report, plan does not resolve it.

### Owner Decision 01.11 (C-1)

Owner's words (01.11), verbatim:

> "C-1 — yes, read-only token for history"

> "C-2 — yes, add in rev 18"

**C-2** (same, 01.11): steward M0 O11 constraint — `approval-policy` branch pinned by
human (`APPROVAL_POLICY_BRANCH` in `df-trust/source.env`) must be default branch of
`approval-policy` repo, otherwise `unavailable` — added to spec rev 18 as requirement §6.1 p. 1; changing
default branch halts decisions until human fixes the pinning. No new task:
plan already absorbs O11 fail-closed — `act_facts.history` (Task 11a, `branch_not_default` →
`Unavailable`), H1/H2 precondition, "history by pinned branch" verification row in "M0 Interface";
§6.1 reference added there. `df-trust` snapshot (R-2) still read by binding branch,
not by default branch. Below — C-1.

Occasion — spec question C-1 (revision 31.10; minor 2 of paid review #666): history of both
trust sources (`approval-policy` via steward v3 transport; `df-trust` snapshot via
`act_trust.read_trust_snapshot` — first-parent ≤ `MAX_CHAIN` = 500, ~3 requests per link) read
anonymously via REST (`act_anon.AnonTransport`); anonymous GitHub quota — 60 requests/h per IP, one
decision — ~20–40+ requests and grows with `df-trust` history → each decision `Unavailable: http`
(fail-closed, but main path stalls). Spec — rev 18 §6.2, §9.4, §13. Controller rules
(R1–R9) by which Task 11c is written:

- **R1 — transport.** History and content reads of trust sources — REST with dedicated
  read-only token ("history token"), same protocol and guarantees as `AnonTransport`
  (only `GET` of relative path, no proxies or redirects, memory only by SHA,
  blob-oid in `contents_bytes`, `_REPO`/40-hex checks). Single code path: `AnonTransport(token=…)`.
  Token — only in `Authorization` header; not in argv, child process environment,
  diagnostics, memory keys, exceptions.
- **R2 — token source.** Protected binding (`act_trust.load_binding`: root, not writable by
  group/all) gets optional key `history_gh_config_dir` — `gh` profile `history` directory.
  Token — `gh auth token --hostname github.com` under `GH_CONFIG_DIR=<directory>`,
  environment cleaned as in `gh_get`; not from `GH_TOKEN`/`GITHUB_TOKEN`/executor environment.
  Launch location passes `allowed_literal_programs` rule (`gh`) of `spawn-sites.toml` contract
  (R-22); invariant test stays green without editing the contract.
  Residual risk D6-1 (empty profile → github.com token from system keyring) limited by R3:
  self-report uses same value as reads (obtained once per decision; one transport for all decision, journal and STALE reads), so
  substituted token with write access — a violation, not a bypass.
- **R3 — self-report.** History token — a retained credential: `profile:history` record
  created by `load_trust` from the same token value as the transport (not `act_trust.credentials()`,
  decision after c1-r6); self-report §6.2 (b) on both trust repos (`push`/`maintain`/
  `admin` — `false`; no field, 404, error → `Unavailable`); write access — perimeter violation.
- **R4 — token type.** Fine-grained PAT «public repositories (read-only)» without repository access
  or classic PAT without scopes; quota 5000 requests/h; created by human (keys and PAT
  do not pass through agent), human installer step.
- **R5 — no key ≠ broken key.** No key — anonymous transport (v1 unchanged). Key
  exists but profile absent / token unreadable / self-report unclean → `Unavailable` with reason;
  **no silent fallback to anonymous reading**.
- **R6 — public only.** Token does not open private sources (§6.2 remains); identity checks
  (`repository_id`, `df_trust_full_name`) unchanged; reading with token does not prove absence of
  rights at other credentials.
- **R7 — scope.** History transport serves history and activations of `approval-policy`
  (`act_facts.history`/`activation`), `df-trust` snapshot (`read_trust_snapshot`, anchor times,
  `ForgeEpochs`), ruleset and `allow_rebase_merge`. Product reads and PR GraphQL facts
  (`gh_transport` with agent token) unchanged.
- **R8 — installer side** (controller decision 01.11): key parsing in
  `df/stage2_config.py` (`parse_trust`: optional key, only absolute path; schema
  remains `df/trust/v1`, files without key are valid) — **in Task 11c**; key recording
  `darkfactory setup-trust`, `darkfactory doctor` check and human step «create `history`
  profile» — handoff to installer stage 2b/3 (item in `TODO.md`). On host with old
  `df` version human does not write the key (prior `parse_trust` rejects unknown key); act side
  must work with binding without key (R5).
- **R9 — place in plan.** New Task 11c, executed immediately after Task 14 (before 13): 11 → 11a →
  11b → 12 → 12a → 14 → **11c** → 13 → 13a → 15 → 15a → 16. Changes `act_anon`, `act_trust`
  (binding key, `history_transport` factory, `load_trust` builds transport itself — controller
  decision after c1-r6), `act_context`, key parsing in `df/stage2_config.py` (R8) and
  `act_status` Task 14; Task 13+ not affected (Task 15 `act_premerge` listings updated to new
  signatures).

**Plan executor decisions within R1–R9** (spec and rules were silent; **R-18, R-19, R-22 accepted
by controller 01.11**, R-18 added to spec text §6.2):

| # | Decision | Why | Cost if wrong |
|---|---|---|---|
| R-18 | `profile:history` self-report goes **via the history transport itself** (`GET repos/{repo}` with same `Authorization`), not `gh api`; `gh_get` for `profile:history` refuses. Review c1-r4/c1-r6 (controller decisions): `load_trust` builds transport from binding itself, creates `profile:history` self-report record from same token value and executes `_history_self_report(transport, snap)` with same object used for all history reads; `readers.as_credential` is never called for it | R1 forbids token in child process environment, and `gh_get` passes token credential via `GH_TOKEN`; R2 requires same value as reads — transport provides it by construction | second self-report method (REST instead of `gh api`); response format divergence caught by same `permissions_refusal` |
| R-19 | Broken configured token → `history_transport` returns `Unavailable(f"history token: {reason}")`, `load_trust` returns it before first request (after c1-r6 `RefusedTransport` not needed: only `load_trust` builds transport) | no read path can go anonymous — anonymous transport is not built at all when key exists | no |
| R-23 | **One transport per decision** (C7-01, controller decision): perimeter journal re-reads snapshot with same transport object that `load_trust` built. `read_trust_snapshot(transport, binding)` puts transport in `TrustSnapshot.transport`; `DevJournal.status/record(snap)` passes `snap.transport` to `ForgeEpochs.via(...)`; `ForgeEpochs(binding)` re-reads `read_trust_snapshot(<this transport>, binding)`, does not build transport or read token; `STALE` retries (up to three) — with same transport | spec §6.2: transport builds decision input only from binding; second token read would give an unreported credential | no; `InstalledJournal` and narrow journal (`act_journal_wire`) do not re-read snapshot in this process (publisher is a separate process with its own reads) |
| R-20 | Profile exists only if `<directory>/hosts.yml` is a file; otherwise `Unavailable` **before** launching `gh` | R5 («no profile» → `Unavailable`); without the directory `gh auth token` would return keyring token (D6-1) | profile with token only in keyring without `hosts.yml` not recognized — refusal, not expansion |
| R-21 | Key value — absolute path; token — `[A-Za-z0-9_]+`, otherwise `Unavailable` without value in reason | relative path would resolve from executor cwd; token form excludes control characters in header | GitHub new-format token with other characters will give `Unavailable` until form is updated |
| R-22 | `gh auth token` launch location passes `allowed_literal_programs` rule (`gh`) of `spawn-sites.toml` contract, like `gh_get`; no named record | `tests/test_author_sandbox_invariant.py::violations` counts only non-literal programs: `[[site]]` record for literal `gh` would give «1 in list, 0 found» — red test | location passes by contract rule, not by record; argv and environment held by Task 11c test, `test_spawn_and_dynamic_load_sites_match_the_contract` — green without contract edit |

**Steward instruction outdated** (`steward/docs/approval-facts-v3.md:79–86`, «Policy history:
own anonymous REST transport», and «Notes §12» item 1): «must work without
credentials», «token not offered to consumer» derived from prior §6.2 devtools. Library
credentials not checked, steward code unchanged; text fix — at steward, inbox-issue
**steward#232** (sent by controller). **Resolved 02.11:** steward#232 closed (steward #233, `ef0e511`, text only: history transport may carry read-only token), no re-pin needed.
### Task 11: Pin steward v0.2.0, gate-check call compatibility, gate-catalog v3

**Files:**
- Modify: `pyproject.toml` (`[tool.uv.sources] steward rev`), `uv.lock`
- Modify: `profiles/gate-catalog.yaml` (re-vendor from `steward@68f46a9`)
- Modify: `governance/ops.py` (`Ops.gate_check_s8`, `Ops.gate_check_candidate`, new
  `Ops.gate_snapshot_digest`; `RealOps` — same)
- Modify: `governance/runner.py` (`_step_gate` ~3275, `_step_s8` ~4024 — explicit `act_mode`)
- Modify: `governance/bundle_state.py:70` (`collect_bundle(..., act_mode="legacy")`)
- Modify (tests — calls, stubs and forwardings; full list — static traversal below, revision
  b1, B1-7): `tests/test_governance_ops.py:316,341` (direct `gate_check_s8` calls + argv checks),
  `tests/test_governance_runner.py:514,522` (stubs), `:1692–1696,2893–2897` (forwarding to
  `RealOps`), `tests/test_governance_sandbox_live.py:855–860` (forwarding),
  `tests/test_governance_waves_e2e.py:206,209`,
  `tests/test_governance_bundle_state.py:375,387`, `tests/test_governance_stale_adapter.py:32,53,68`,
  `tests/test_governance_steward_surface.py` (all `collect_bundle` calls)
- Test: `tests/test_governance_gate_act_mode.py` (new)

**Interfaces:**
- Consumes: steward v0.2.0 (`gate-check --act-mode`, `collect_bundle(..., *, act_mode)`,
  gate-catalog v3).
- Produces:
  `Ops.gate_check_s8(target_dir, bundle_dir, profile, *, act_mode: str, node_status: str | None = None) -> tuple[int, str]`;
  `Ops.gate_check_candidate(target_dir, bundle_dir, profile, *, act_mode: str, node_status: str | None = None) -> tuple[int, str]`;
  `Ops.gate_snapshot_digest(target_dir, bundle_dir, *, candidate: bool) -> tuple[int, str]`
  (`gate-check --print-snapshot-digest [--candidate] <dir>`; Task 14). `act_mode` — without
  default: each caller names the admission result itself (O14). Before Task 14 both runner
  steps pass `"legacy"` — before Part B there are no `review/v1` requests anywhere, and this is the same outcome
  that admission would give.

gate-check call sites in devtools (full list from `git grep -nE "gate-check|gatecheck"`
excluding `docs/`, `tests/`): `RealOps.gate_check_s8` (`ops.py:2105`, runner S8, `runner.py:4024`),
`RealOps.gate_check_candidate` (`ops.py:2154`, runner S4, `runner.py:3275`),
`bundle_state.candidate_state` → `collect_bundle` (`bundle_state.py:70`, console). Other
mentions — comments and vendored discovery brief linter (`gate_check.py` — a different
tool). Outside devtools — dispatcher and spec-runner (their inbox requests managed by steward, §12 item 2).

- [ ] **Step 1: Write the failing test** — `tests/test_governance_gate_act_mode.py`:

```python
"""gate-check calls carry --act-mode (approval-facts v3 §7.2, O14)."""

from __future__ import annotations

import ast
import inspect
import subprocess
from pathlib import Path

import pytest
import yaml

from governance import ops as ops_mod
from governance.ops import Ops, RealOps

ROOT = Path(__file__).resolve().parent.parent


class _Done:
    def __init__(self) -> None:
        self.returncode = 0
        self.stdout = "ok\n"
        self.stderr = ""


@pytest.fixture()
def argv(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    seen: list[list[str]] = []

    def run(cmd, **_kw):  # noqa: ANN001, ANN003 — subprocess.run substitute
        seen.append(list(cmd))
        return _Done()

    monkeypatch.setattr(ops_mod.subprocess, "run", run)
    return seen


@pytest.mark.parametrize("name", ["gate_check_s8", "gate_check_candidate"])
def test_act_mode_has_no_default(name: str) -> None:
    for owner in (Ops, RealOps):
        param = inspect.signature(getattr(owner, name)).parameters["act_mode"]
        assert param.kind is inspect.Parameter.KEYWORD_ONLY
        assert param.default is inspect.Parameter.empty


def test_s8_passes_act_mode(argv: list[list[str]]) -> None:
    RealOps().gate_check_s8("/t", "spec", "p.yaml", act_mode="legacy")
    assert argv[-1][-2:] == ["--act-mode", "legacy"]
    assert "--emit-verdicts" in argv[-1]


def test_candidate_passes_mode_and_provider(argv: list[list[str]]) -> None:
    RealOps().gate_check_candidate(
        "/t", "spec", "p.yaml", act_mode="review", node_status="/r/ns.json"
    )
    cmd = argv[-1]
    assert cmd[cmd.index("--act-mode") + 1] == "review"
    assert cmd[cmd.index("--node-status") + 1] == "/r/ns.json"
    assert "--candidate" in cmd


def test_snapshot_digest_needs_no_mode(argv: list[list[str]]) -> None:
    RealOps().gate_snapshot_digest("/t", "spec", candidate=True)
    assert argv[-1][1:] == ["--print-snapshot-digest", "--candidate", "spec"]
    assert "--act-mode" not in argv[-1]


def test_every_collect_bundle_call_names_act_mode() -> None:
    """steward-API call without act_mode — TypeError on v0.2.0 pin; caught statically."""
    offenders: list[str] = []
    for path in [*ROOT.glob("governance/**/*.py"), *ROOT.glob("tests/**/*.py")]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and getattr(node.func, "id", getattr(node.func, "attr", "")) == "collect_bundle"
                and not any(k.arg == "act_mode" for k in node.keywords)
            ):
                offenders.append(f"{path.relative_to(ROOT)}:{node.lineno}")
    assert offenders == []


GATE_METHODS = ("gate_check_s8", "gate_check_candidate")


def _gate_offenders(root: Path) -> list[str]:
    """All call sites and overrides of `Ops` methods whose signature changed."""
    offenders: list[str] = []
    for path in [*root.glob("governance/**/*.py"), *root.glob("tests/**/*.py")]:
        rel = path.relative_to(root)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in GATE_METHODS:
                kwonly = {a.arg for a in node.args.kwonlyargs}
                if not {"act_mode", "node_status"} <= kwonly or node.args.kwarg is not None:
                    offenders.append(f"{rel}:{node.lineno} def {node.name}")
                for inner in ast.walk(node):  # forwarding must carry both arguments
                    if (isinstance(inner, ast.Call) and isinstance(inner.func, ast.Attribute)
                            and inner.func.attr == node.name
                            and not {"act_mode", "node_status"}
                            <= {k.arg for k in inner.keywords}):
                        offenders.append(f"{rel}:{inner.lineno} forwarding {node.name}")
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in GATE_METHODS
                    and "act_mode" not in {k.arg for k in node.keywords}):
                offenders.append(f"{rel}:{node.lineno} call {node.func.attr}")
    return sorted(set(offenders))


def test_every_gate_check_site_names_act_mode() -> None:
    """B1-7: all call sites, overrides and forwardings of `gate_check_*` —
    statically, so a missed stub doesn't surface as `TypeError` in another test."""
    assert _gate_offenders(ROOT) == []


def test_gate_catalog_is_v3_with_act_gates() -> None:
    data = yaml.safe_load((ROOT / "profiles/gate-catalog.yaml").read_text("utf-8"))
    assert data["version"] == 3
    acts = {"GC-ACT-MODE-CONFLICT", "GC-ACT-PROVIDER-MISSING", "GC-ACT-NOT-APPROVED"}
    assert acts <= set(data["gates"])
    assert all(data["gates"][g]["status"] == "active" for g in acts)


def test_cli_refuses_without_act_mode(tmp_path: Path) -> None:
    """Live CLI of pinned steward: without --act-mode — code 2 (O14)."""
    pytest.importorskip("steward")
    exe = ROOT / ".venv" / "bin" / "gate-check"
    if not exe.exists():
        pytest.skip("gate-check not installed in .venv")
    done = subprocess.run(
        [str(exe), str(tmp_path)], capture_output=True, text=True, check=False
    )
    assert done.returncode == 2
    assert "--act-mode is required" in done.stdout + done.stderr
```

`gates` in catalog v3 — mapping `code → {obligation, status, title, stages}` (verified against
`steward@68f46a9:profiles/gate-catalog.yaml`).

Static traversal `test_every_gate_check_site_names_act_mode` (revision b1, rule «class, not
instance»): on today's tree it enumerates exactly these locations — `governance/ops.py:306,312`
(`Ops`), `:2105,2154` (`RealOps`), `governance/runner.py:3275,4024`,
`tests/test_governance_ops.py:316,341`, `tests/test_governance_runner.py:514,522,1692/1696,
2893/2897`, `tests/test_governance_sandbox_live.py:855/859/860`,
`tests/test_governance_waves_e2e.py:206,209` (verified by running the traversal on `devtools@HEAD` of plan
branch). Each of them is fixed in this same commit; a new stub or call without `act_mode` fails
here, not as `TypeError` in another test.

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run --group governance pytest tests/test_governance_gate_act_mode.py -v`
Expected: FAIL — `KeyError: 'act_mode'` (signatures), `assert offenders == []`
(six files), `assert data["version"] == 3` (currently 2).

- [ ] **Step 3: Bump the pin and re-vendor the catalog**

```bash
WT=$(git rev-parse --show-toplevel)
STEWARD=$WT/../steward          # neighboring checkout, read-only
REV=68f46a9b2e5cfe9ecd1f09524e986c3f687f4155
git -C "$STEWARD" cat-file -e "$REV^{commit}"
sed -i '' "s/^steward = { git = \"https:\/\/github.com\/andrei-shtanakov\/steward\", rev = \"[0-9a-f]*\" }/steward = { git = \"https:\/\/github.com\/andrei-shtanakov\/steward\", rev = \"$REV\" }/" pyproject.toml
grep -n "^steward = " pyproject.toml     # → rev = "68f46a9b…4155"
uv lock --upgrade-package steward
git -C "$STEWARD" show "$REV:profiles/gate-catalog.yaml" > profiles/gate-catalog.yaml
git diff --stat profiles/gate-catalog.yaml   # → only v2→v3 composition (+GC-ACT-*)
```

(GNU sed — without `''` after `-i`.) Catalog — byte-for-byte copy of upstream (same method as
`2d2c2bc`); no devtools edits in it.

- [ ] **Step 4: Make every call name the act mode**

`governance/ops.py` — protocol (around `:306`):

```python
    def gate_check_s8(
        self,
        target_dir: str,
        bundle_dir: str,
        profile: str,
        *,
        act_mode: str,
        node_status: str | None = None,
    ) -> tuple[int, str]: ...

    def gate_snapshot_digest(
        self, target_dir: str, bundle_dir: str, *, candidate: bool
    ) -> tuple[int, str]: ...

    def gate_check_candidate(
        self,
        target_dir: str,
        bundle_dir: str,
        profile: str,
        *,
        act_mode: str,
        node_status: str | None = None,
    ) -> tuple[int, str]: ...
```

`RealOps` (replace bodies `:2105–2175`; docstrings preserved, pin paragraph expanded):

```python
def _gate_check_exe() -> str:
    exe = DEVTOOLS_ROOT / ".venv" / "bin" / "gate-check"
    return str(exe) if exe.exists() else "gate-check"


def _act_args(act_mode: str, node_status: str | None) -> list[str]:
    """`--act-mode` required on steward v0.2.0 pin (O14): result of
    caller's admission, steward does not derive it; provider — only for
    `review` (steward CLI itself refuses with code 2 on `legacy` + provider)."""
    args = ["--act-mode", act_mode]
    if node_status is not None:
        args += ["--node-status", node_status]
    return args
```

```python
    def gate_check_s8(
        self,
        target_dir: str,
        bundle_dir: str,
        profile: str,
        *,
        act_mode: str,
        node_status: str | None = None,
    ) -> tuple[int, str]:
        # (previous docstring + line: «`--act-mode` — required from steward v0.2.0»)
        done = subprocess.run(
            [
                _gate_check_exe(),
                bundle_dir,
                "--profile",
                profile,
                "--emit-verdicts",
                *_act_args(act_mode, node_status),
            ],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode, done.stdout + done.stderr

    def gate_snapshot_digest(
        self, target_dir: str, bundle_dir: str, *, candidate: bool
    ) -> tuple[int, str]:
        """`gate-check --print-snapshot-digest [--candidate] <dir>` (§7.2.3):
        snapshot digest to which the provider response is bound."""
        flags = ["--candidate"] if candidate else []
        done = subprocess.run(
            [_gate_check_exe(), "--print-snapshot-digest", *flags, bundle_dir],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode, done.stdout.strip() or done.stderr

    def gate_check_candidate(
        self,
        target_dir: str,
        bundle_dir: str,
        profile: str,
        *,
        act_mode: str,
        node_status: str | None = None,
    ) -> tuple[int, str]:
        # (previous docstring)
        done = subprocess.run(
            [
                _gate_check_exe(),
                "--candidate",
                bundle_dir,
                "--profile",
                profile,
                *_act_args(act_mode, node_status),
            ],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode, done.stdout + done.stderr
```

`governance/runner.py` — both calls (before Task 14):

```python
    rc, output = ops.gate_check_candidate(
        state.target_dir, state.bundle_dir, profile_arg, act_mode="legacy"
    )
```

```python
        exit_code, output = ops.gate_check_s8(
            state.target_dir, state.bundle_dir, state.profile, act_mode="legacy"
        )
```

`governance/bundle_state.py:70` (console — read-model without forge reads; no provider here
by construction, hence `legacy`, and a bundle with `review/v1` envelopes the console will show as
`GC-ACT-MODE-CONFLICT` finding — honestly: it does not compute act statuses; this is stated in the docstring):

```python
    artifacts, findings = collect_bundle(graph, bundle_dir, act_mode="legacy")
```

`Ops` stubs in tests accept the new argument (body unchanged, except those forwarding to
`RealOps` — they pass arguments through, see below), e.g.
`tests/test_governance_runner.py:514`:

```python
    def gate_check_candidate(
        self,
        target_dir: str,
        bundle_dir: str,
        profile: str,
        *,
        act_mode: str,
        node_status: str | None = None,
    ) -> tuple[int, str]:
        self.calls.append(("gate_check_candidate", bundle_dir))
        self.gate_modes.append(act_mode)
        ...
```

(`gate_modes: list[str] = field(default_factory=list)` in runner stub; runner test
`test_s4_and_s8_pass_legacy_until_act` updated: after running S4 and S8
`ops.gate_modes == ["legacy", "legacy"]`.) Other stubs — same signature edit without
`**_kw` unused arguments: `act_mode` name must be in signature so that the
stub fails if the caller did not pass it. Tests calling `collect_bundle` directly receive
`act_mode="legacy"`.

Forwarding stubs (`tests/test_governance_runner.py:1692,2893`,
`tests/test_governance_sandbox_live.py:855`) pass both arguments through unchanged:

```python
        def gate_check_candidate(
            self, target_dir, bundle_dir, profile, *, act_mode, node_status=None
        ):
            self.calls.append(("gate_check_candidate", bundle_dir))
            return RealOps().gate_check_candidate(
                target_dir, bundle_dir, profile, act_mode=act_mode, node_status=node_status
            )
```

(in `test_governance_sandbox_live.py:859–860` same — both the `RealOps()` branch and `super()`).
Direct calls `tests/test_governance_ops.py:316,341` receive `act_mode="legacy"`, and their
argv checks — tail `["--act-mode", "legacy"]` (real command characterization updated
along with the command).

- [ ] **Step 5: Run tests to verify they pass**

Run: `uv run --group governance pytest tests/test_governance_gate_act_mode.py tests/test_governance_ops.py tests/test_governance_runner.py tests/test_governance_sandbox_live.py tests/test_governance_bundle_state.py tests/test_governance_stale_adapter.py tests/test_governance_steward_surface.py tests/test_governance_waves_e2e.py -v`
Expected: PASS. Then the full suite in both modes:
`uv run pytest -q` and `GOVERNANCE_REQUIRED=1 uv run --group governance pytest -q` — PASS
(no `SKIPPED (steward)` in the second). `uv run ruff check . && uv run ruff format --check . &&
uv run pyrefly check` — clean.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml uv.lock profiles/gate-catalog.yaml governance/ops.py governance/runner.py \
  governance/bundle_state.py tests/test_governance_gate_act_mode.py tests/test_governance_ops.py \
  tests/test_governance_runner.py \
  tests/test_governance_sandbox_live.py tests/test_governance_waves_e2e.py \
  tests/test_governance_bundle_state.py tests/test_governance_stale_adapter.py \
  tests/test_governance_steward_surface.py
git commit -m "build(steward): pin v0.2.0 (approval-facts v3), --act-mode legacy in all gate-check calls, gate-catalog v3"
```

### Task 11a: `act_facts` adapter, contract v3 vendor, strict vectors

**Files:**
- Create: `contracts/approval-facts/v3/` (byte-for-byte copy from `steward@68f46a9`: `README.md`,
  `SCHEMA.json`, `MANIFEST.json`, `vectors/**`) + `contracts/approval-facts/v3/PINNED.txt`
- Create: `governance/act_facts.py`
- Modify: `contracts/authority-root/v1/paths.env`, `governance/accept_pr.py`
  (`_HARNESS_PREFIXES`), `tests/test_governance_authority_root.py` (expected set) —
  `+ contracts/approval-facts/` (plan executor decision R-12: act core test data protected
  the same way as the tests themselves `tests/test_act_*`, Part A notes, row 10)
- Test: `tests/test_act_facts.py`, `tests/test_act_facts_vectors.py`

**Interfaces:**
- Consumes: «M0 Interface (steward v0.2.0 release)»; Task 1–8 (`DeliveryView`, `ReviewView`,
  `Clock`, `parse_ts`, `SourceV2`, `POLICY_FILES`).
- Produces (`governance/act_facts.py`):
  `ActivationFact(pr: int, merge_commit: str, merged_at: datetime, files_sha256: Mapping[str, str])`;
  `HistoryBreak(reason: str)` — confirmed history format violation;
  `gh_transport(gh_config_dir: Path) -> Transport`;
  `read(transport, repo, pr, paths) -> tuple[DeliveryView, ReviewFacts | None] | Unavailable`
  (`None` — PR not merged, `waiting_delivery`; reviews not read);
  `open_review(transport, repo, pr) -> ReviewFacts | Unavailable`;
  `effective(facts, clock: Clock) -> dict[str, ReviewView] | Unavailable` — key — `review.login`
  (Part A notes, item 1);
  `event_stamps(facts) -> dict[EventKey, datetime]` (each timestamp via `parse_ts`, item 2);
  `review_requires(facts) -> dict[EventKey, frozenset[EventKey]]`;
  `history(transport, source: SourceV2, anchor: str, until: str | None) -> tuple[ActivationFact, ...] | HistoryBreak | Unavailable`;
  `activation(transport, source: SourceV2, merge_commit: str) -> ActivationFact | Unavailable`.
  All `Unavailable` — `act_time.Unavailable` with `reason` from steward verbatim (`"<code>[: detail]"`).

- [ ] **Step 1: Vendor the contract**

```bash
REV=68f46a9b2e5cfe9ecd1f09524e986c3f687f4155
rm -rf contracts/approval-facts/v3
git -C ../steward archive "$REV" contracts/approval-facts/v3 | tar -x -C .
( cd contracts/approval-facts/v3 && {
    printf 'upstream: andrei-shtanakov/steward\ncommit: %s\n' "$REV"
    for f in MANIFEST.json README.md SCHEMA.json; do
      printf '%s %s\n' "$f" "$(shasum -a 256 "$f" | cut -d' ' -f1)"
    done
  } > PINNED.txt )
find contracts/approval-facts/v3/vectors -type f | wc -l   # → 79
```

`paths.env`: append ` contracts/approval-facts/` to the `AUTHORITY_ROOT_PREFIXES=` line;
`accept_pr._HARNESS_PREFIXES` — after `"tests/act_cases",`:

```python
    # approval-facts v3 collection vectors — core act test data; substituting them
    # would weaken the check as much as editing the tests themselves (R-12).
    "contracts/approval-facts/",
```

`tests/test_governance_authority_root.py` — expected prefix set `+ "contracts/approval-facts/"`.

- [ ] **Step 2: Write the failing tests**

`tests/test_act_facts_vectors.py`:

```python
"""approval-facts v3 collection vectors (steward §5): strict run and devtools adapter.

Strict run — only `v3.run_vector` (decision M0-J, MUST): exact outcome
(including `unavailable` code), full exchange consumption and overall request order.
Adapter check — same exchanges via `act_facts`: field remapping does not lose or
invent facts.
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from pathlib import Path

import pytest

pytest.importorskip("steward")

from steward.approvalfacts import v3  # noqa: E402

from governance import act_facts  # noqa: E402
from governance.act_policy import POLICY_FILES  # noqa: E402
from governance.act_source import SourceV2  # noqa: E402
from governance.act_time import Clock, Unavailable, parse_ts  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "contracts/approval-facts/v3"
VECTORS = CONTRACT / "vectors"
ALL = sorted(p for p in VECTORS.rglob("*.json"))


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _kind(kind: str) -> list[Path]:
    return [p for p in ALL if _load(p)["kind"] == kind]


def _id(path: Path) -> str:
    return path.relative_to(VECTORS).as_posix()


def _pinned() -> dict[str, str]:
    lines = (CONTRACT / "PINNED.txt").read_text(encoding="utf-8").splitlines()
    pairs = [line.split(": ", 1) if ": " in line else line.split(" ", 1) for line in lines]
    return {k: v for k, v in pairs}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_vendored_set_is_complete() -> None:
    assert len(ALL) == 79


def test_copy_integrity_both_ways() -> None:
    """O7: copy-integrity — consumer guarantee (MANIFEST ↔ files, both ways)."""
    pinned = _pinned()
    for name in ("MANIFEST.json", "README.md", "SCHEMA.json"):
        assert _sha256(CONTRACT / name) == pinned[name], name
    expected = json.loads((CONTRACT / "MANIFEST.json").read_text("utf-8"))["vectors"]
    actual = {_id(p): _sha256(p) for p in VECTORS.rglob("*") if p.is_file()}
    assert actual == expected


def test_vendor_pin_equals_dependency_pin() -> None:
    """Upstream-drift: contract copy — from the same SHA as the dependency."""
    data = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))
    rev = data["tool"]["uv"]["sources"]["steward"]["rev"]
    assert _pinned()["commit"] == rev


def test_policy_files_are_stewards() -> None:
    assert POLICY_FILES == v3.POLICY_FILES


@pytest.mark.parametrize("path", ALL, ids=_id)
def test_vector_strict(path: Path) -> None:
    outcome = v3.run_vector(_load(path))
    assert outcome.ok, outcome.problems


def _code(got: object) -> str:
    assert isinstance(got, Unavailable), got
    return got.reason.split(":", 1)[0]


@pytest.mark.parametrize("path", _kind("act"), ids=_id)
def test_adapter_act(path: Path) -> None:
    spec = _load(path)
    expect = spec["expect"]
    transport = v3.replay_transport(spec["transport"])
    got = act_facts.read(transport, spec["repo"], spec["pr"], spec["paths"])
    if "unavailable" in expect:
        assert _code(got) == expect["unavailable"]
        return
    assert not isinstance(got, Unavailable), got
    delivery, facts = got
    if expect.get("waiting_delivery"):
        assert facts is None and delivery.merged is False
        assert delivery.merge_commit is None
        return
    assert facts is not None
    clock = Clock(parse_ts(spec["t"]), frozenset(tuple(k) for k in spec["before"]))
    eff = act_facts.effective(facts, clock)
    assert not isinstance(eff, Unavailable), eff
    assert {login: r.state for login, r in eff.items()} == expect["effective"]
    assert all(login == r.login for login, r in eff.items())
    for login, commit in expect.get("effective_commit", {}).items():
        assert eff[login].commit_id == commit
    for name, want in expect.get("delivery", {}).items():
        if name == "paths":
            pairs = {p["path"]: (p["blob_at_merge"], p["blob_at_head"]) for p in want}
            assert dict(delivery.blobs) == pairs
        else:
            assert getattr(delivery, name) == want, name


@pytest.mark.parametrize("path", _kind("open_review"), ids=_id)
def test_adapter_open_review(path: Path) -> None:
    spec = _load(path)
    got = act_facts.open_review(
        v3.replay_transport(spec["transport"]), spec["repo"], spec["pr"]
    )
    if "unavailable" in spec["expect"]:
        assert _code(got) == spec["expect"]["unavailable"]
        return
    clock = Clock(parse_ts(spec["t"]), frozenset(tuple(k) for k in spec["before"]))
    eff = act_facts.effective(got, clock)
    assert {k: r.state for k, r in eff.items()} == spec["expect"]["effective"]


def _source(spec: dict) -> SourceV2:
    branch = spec.get("branch", "main")
    return SourceV2(spec["repo"], branch, spec.get("anchor", "0" * 40), frozenset({"x"}))


def _as_record(a: act_facts.ActivationFact) -> dict:
    return {
        "pr": a.pr,
        "merge_commit": a.merge_commit,
        "merged_at": a.merged_at.strftime(act_facts.STAMP),
        "files_sha256": dict(a.files_sha256),
    }


@pytest.mark.parametrize("path", _kind("history"), ids=_id)
def test_adapter_history(path: Path) -> None:
    spec = _load(path)
    assert tuple(spec["files"]) == POLICY_FILES  # adapter always reads the same set
    got = act_facts.history(
        v3.replay_transport(spec["transport"]),
        _source(spec),
        spec["anchor"],
        spec["until"],
    )
    expect = spec["expect"]
    if "unavailable" in expect:
        assert _code(got) == expect["unavailable"]
    elif "violation" in expect:
        assert isinstance(got, act_facts.HistoryBreak)
        assert got.reason.split(":", 1)[0] == expect["violation"]
    else:
        assert isinstance(got, tuple)
        assert [_as_record(a) for a in got] == expect["activations"]


@pytest.mark.parametrize("path", _kind("activation"), ids=_id)
def test_adapter_activation(path: Path) -> None:
    spec = _load(path)
    assert tuple(spec["files"]) == POLICY_FILES  # adapter always reads the same set
    got = act_facts.activation(
        v3.replay_transport(spec["transport"]), _source(spec), spec["merge_commit"]
    )
    if "unavailable" in spec["expect"]:
        assert _code(got) == spec["expect"]["unavailable"]
    else:
        assert isinstance(got, act_facts.ActivationFact)
        assert _as_record(got) == spec["expect"]["activation"]


def test_review_focus_3_latest_review_commit_wins() -> None:
    """Review Focus 3 with M0 vectors (Part A notes, p. 10)."""
    spec = _load(VECTORS / "login_approved_old_then_new.json")
    _, facts = act_facts.read(
        v3.replay_transport(spec["transport"]), spec["repo"], spec["pr"], spec["paths"]
    )
    eff = act_facts.effective(facts, Clock(parse_ts(spec["t"])))
    for login, commit in spec["expect"]["effective_commit"].items():
        assert eff[login].commit_id == commit


def test_review_focus_2_bot_login_two_forms() -> None:
    spec = _load(VECTORS / "bot_login_two_forms.json")
    assert v3.run_vector(spec).ok
    got = act_facts.read(
        v3.replay_transport(spec["transport"]), spec["repo"], spec["pr"], spec["paths"]
    )
    assert not isinstance(got, Unavailable)
    assert not got[0].merged_by_login.endswith("[bot]")  # O9: GraphQL form
```

All release `history/`/`activation/` vectors declare `files = POLICY_FILES` (verified): adapter
always passes this set (§6 "one set"), and the test asserts this, not skips it.

`tests/test_act_facts.py` (adapter behavior outside vectors):

```python
"""act_facts adapter: translation of steward outcomes and exception boundary."""

from __future__ import annotations

from datetime import UTC

import pytest

pytest.importorskip("steward")

from steward.approvalfacts import v3  # noqa: E402

from governance import act_facts  # noqa: E402
from governance.act_source import SourceV2  # noqa: E402
from governance.act_time import Clock, Unavailable, parse_ts  # noqa: E402

HEAD = "1" * 40
SOURCE = SourceV2("owner/approval-policy", "main", "a" * 40, frozenset({"owner"}))


def _facts(*reviews: v3.Review, dismissals: tuple[v3.Dismissal, ...] = ()) -> v3.ReviewFacts:
    return v3.ReviewFacts("owner/p", 7, HEAD, "main", "MERGED", reviews, dismissals)


class _Raising:
    def send(self, request: v3.Request) -> v3.Response:
        raise OSError("socket closed")


def test_library_exception_is_unavailable() -> None:
    """steward instruction: exception — «fact not established», not permission."""
    got = act_facts.read(_Raising(), "owner/p", 7, ["a.md"])
    assert isinstance(got, Unavailable)
    assert "OSError" in got.reason


def test_caller_error_is_unavailable_too() -> None:
    """`repo` not owner/name — ValueError in steward; boundary translates to Unavailable."""
    got = act_facts.history(_Raising(), SourceV2("bad", "main", "a" * 40, frozenset({"o"})),
                            "a" * 40, None)
    assert isinstance(got, Unavailable)


def test_effective_keys_by_review_login() -> None:
    facts = _facts(v3.Review("11", "alice", "User", "APPROVED", HEAD, "2026-10-12T09:00:00Z"))
    eff = act_facts.effective(facts, Clock(parse_ts("2026-10-12T10:00:00Z")))
    assert list(eff) == ["alice"] and eff["alice"].login == "alice"
    assert eff["alice"].commit_id == HEAD


def test_call_turns_exception_into_unavailable() -> None:
    """b5/B3-11 (`_call`): library exception — own `Unavailable` with exception name."""
    def boom():
        raise OSError("socket")

    got = act_facts._call("read_act_facts", boom)
    assert isinstance(got, Unavailable)
    assert got.reason == "steward read_act_facts: OSError: socket"


def test_own_translates_steward_unavailable() -> None:
    """b5/B3-11 (`_own`): `v3.Unavailable` translated to own type with same reason."""
    got = act_facts._own(v3.Unavailable("transport"))
    assert isinstance(got, Unavailable) and got.reason == "transport"
    assert act_facts._own("value") == "value"


def test_steward_unavailable_reason_kept_verbatim() -> None:
    """Dismissal of a review not in DISMISSED — `malformed` (O13), code preserved."""
    facts = _facts(
        v3.Review("11", "alice", "User", "APPROVED", HEAD, "2026-10-12T09:00:00Z"),
        dismissals=(v3.Dismissal("11", "bob", "2026-10-12T09:30:00Z", "APPROVED"),),
    )
    got = act_facts.effective(facts, Clock(parse_ts("2026-10-12T10:00:00Z")))
    assert isinstance(got, Unavailable)
    assert got.reason.startswith("malformed")


def test_event_stamps_are_normalised_for_clock() -> None:
    """Part A notes, item 2: Clock accepts every adapter timestamp."""
    facts = _facts(
        v3.Review("11", "alice", "User", "DISMISSED", HEAD, "2026-10-12T09:00:00Z"),
        dismissals=(v3.Dismissal("11", "bob", "2026-10-12T10:00:00Z", "APPROVED"),),
    )
    stamps = act_facts.event_stamps(facts)
    clock = Clock(parse_ts("2026-10-12T10:00:00Z"))
    for key, stamp in stamps.items():
        assert stamp.tzinfo is UTC and stamp.microsecond == 0
        clock.precedes(key, stamp)  # does not raise ValueError
    assert act_facts.review_requires(facts) == {
        ("dismissal", "11"): frozenset({("review", "11")})
    }


def test_before_carries_only_review_keys() -> None:
    """Activation and epoch-boundary keys are not passed to steward in Clock.before."""
    facts = _facts(v3.Review("11", "alice", "User", "APPROVED", HEAD, "2026-10-12T10:00:00Z"))
    clock = Clock(
        parse_ts("2026-10-12T10:00:00Z"),
        frozenset({("review", "11"), ("activation", "p" * 40)}),
    )
    eff = act_facts.effective(facts, clock)
    assert eff["alice"].state == "APPROVED"
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `uv run --group governance pytest tests/test_act_facts.py tests/test_act_facts_vectors.py -v`
Expected: FAIL — `ImportError: cannot import name 'act_facts' from 'governance'`; strict vectors
(`test_vector_strict`) and copy integrity already PASS — they do not depend on the adapter.

- [ ] **Step 4: Write the adapter**

```python
"""Single import point for the shared steward facts reader (spec D4, §5).

Other `act_*` modules see only their own types (`DeliveryView`,
`ReviewView`, `ActivationFact`, `HistoryBreak`) and `act_time.Unavailable`:
steward API changes only touch this file. steward is imported
inside functions (`_v3()`) so the module loads without the governance group
(contract `ci.yml:27`). Any exception from a library call — «fact not
established» (steward instruction, «Transport»), never permission.
No second implementation of review logic here — only field mapping.

The caller chooses the transport (steward rule §12 item 1): act facts —
`gh_transport` (GraphQL with token), history and activation — anonymous
`act_anon.AnonTransport`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from governance.act_decision import DeliveryView, ReviewView
from governance.act_policy import POLICY_FILES
from governance.act_source import SourceV2
from governance.act_time import Clock, EventKey, Unavailable, parse_ts

#: Steward timestamp canon (`YYYY-MM-DDTHH:MM:SSZ`).
STAMP = "%Y-%m-%dT%H:%M:%SZ"
_REVIEW_KEYS = ("review", "dismissal")


@dataclass(frozen=True)
class ActivationFact:
    """Source activation: PR, merge commit, PR merge time, file sha256."""

    pr: int
    merge_commit: str
    merged_at: datetime
    files_sha256: Mapping[str, str]


@dataclass(frozen=True)
class HistoryBreak:
    """Confirmed history format violation (steward `HistoryViolation`).

    `reason` — `"<code>: <detail>"`; codes are not distinguished by decision (§12 item 5).
    """

    reason: str


def _v3() -> Any:
    from steward.approvalfacts import v3

    return v3


def _call[T](what: str, fn: Callable[[], T]) -> T | Unavailable:
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001 — library boundary (steward instruction)
        return Unavailable(f"steward {what}: {type(exc).__name__}: {exc}")


def _own(got: Any) -> Any:
    """`v3.Unavailable` → `act_time.Unavailable` with same reason; other values — as-is."""
    if isinstance(got, _v3().Unavailable):
        return Unavailable(got.reason)
    return got


def gh_transport(gh_config_dir: Path) -> Any:
    """Act facts transport: `gh api` under `gh_config_dir` profile (O10)."""
    return _v3().GhTransport(gh_config_dir, timeout=60)


def _delivery(d: Any) -> DeliveryView:
    return DeliveryView(
        merged=d.merged,
        merge_commit=d.merge_commit,
        merged_at=d.merged_at,
        merged_by_login=d.merged_by_login,
        merged_by_type_hint=d.merged_by_type_hint,
        head_at_merge=d.head_at_merge,
        in_base=d.in_base,
        blobs={p.path: (p.blob_at_merge, p.blob_at_head) for p in d.paths},
    )


def read(
    transport: Any, repo: str, pr: int, paths: Sequence[str]
) -> tuple[DeliveryView, Any | None] | Unavailable:
    """Delivery and review facts at `T = merged_at` (steward §3.3, spec §5.5).

    Not merged — `(DeliveryView(merged=False, …), None)`: reviews not read,
    preliminary admission result is not reused.
    """
    v3 = _v3()
    got = _own(
        _call(
            "read_act_facts",
            lambda: v3.read_act_facts(transport, repo, pr, paths=tuple(paths)),
        )
    )
    if isinstance(got, Unavailable):
        return got
    delivery, facts = got
    return _delivery(delivery), facts


def open_review(transport: Any, repo: str, pr: int) -> Any | Unavailable:
    """Review facts for open PR (two passes §3.4); decision based on them is not final."""
    v3 = _v3()
    return _own(_call("read_open_review", lambda: v3.read_open_review(transport, repo, pr)))


def effective(facts: Any, clock: Clock) -> dict[str, ReviewView] | Unavailable:
    """Effective reviews at `clock` (steward §3.5); key — `review.login`."""
    v3 = _v3()
    stamp = clock.t.strftime(STAMP)
    before = frozenset(k for k in clock.before if k[0] in _REVIEW_KEYS)
    got = _own(
        _call(
            "effective_reviews",
            lambda: v3.effective_reviews(facts, stamp, before=before),
        )
    )
    if isinstance(got, Unavailable):
        return got
    return {
        r.login: ReviewView(r.review_id, r.login, r.type_hint, r.state, r.commit_id)
        for r in got.values()
    }


def event_stamps(facts: Any) -> dict[EventKey, datetime]:
    """Review and dismissal event timestamps — for the equal-timestamp group (§8.2)."""
    stamps: dict[EventKey, datetime] = {}
    for r in facts.reviews:
        if r.submitted_at is not None:
            stamps[("review", r.review_id)] = parse_ts(r.submitted_at)
    for d in facts.dismissals:
        stamps[("dismissal", d.review_id)] = parse_ts(d.created_at)
    return stamps


def review_requires(facts: Any) -> dict[EventKey, frozenset[EventKey]]:
    """Review submission precedes its dismissal (§8.2 item 2)."""
    return {
        ("dismissal", d.review_id): frozenset({("review", d.review_id)})
        for d in facts.dismissals
    }


def _activation(a: Any) -> ActivationFact:
    return ActivationFact(a.pr, a.merge_commit, parse_ts(a.merged_at), dict(a.files_sha256))


def history(
    transport: Any, source: SourceV2, anchor: str, until: str | None
) -> tuple[ActivationFact, ...] | HistoryBreak | Unavailable:
    """Source branch activations `anchor…until` by first-parent (steward §3.7).

    Transport — anonymous (`act_anon`); branch must be the source's default branch
    (O11), otherwise `Unavailable: branch_not_default`.
    """
    v3 = _v3()
    got = _own(
        _call(
            "read_policy_history",
            lambda: v3.read_policy_history(
                transport,
                source.repo,
                source.branch,
                anchor=anchor,
                until=until,
                files=POLICY_FILES,
            ),
        )
    )
    if isinstance(got, Unavailable):
        return got
    if isinstance(got, v3.HistoryViolation):
        return HistoryBreak(got.reason)
    return tuple(_activation(a) for a in got)


def activation(
    transport: Any, source: SourceV2, merge_commit: str
) -> ActivationFact | Unavailable:
    """Single activation fact (epoch anchor); does not check the branch — history does that."""
    v3 = _v3()
    got = _own(
        _call(
            "read_activation",
            lambda: v3.read_activation(
                transport, source.repo, merge_commit, files=POLICY_FILES
            ),
        )
    )
    if isinstance(got, Unavailable):
        return got
    return _activation(got)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `uv run --group governance pytest tests/test_act_facts.py tests/test_act_facts_vectors.py tests/test_governance_authority_root.py -v`
Expected: PASS (79 strict vectors + adapter by kind). Without group:
`uv run pytest tests/test_act_facts.py -q` → `SKIPPED (steward)`, collection without errors
(`import governance.act_facts` does not pull steward). ruff, pyrefly — clean.

- [ ] **Step 6: Commit**

```bash
git add contracts/approval-facts governance/act_facts.py contracts/authority-root/v1/paths.env \
  governance/accept_pr.py tests/test_governance_authority_root.py tests/test_act_facts.py \
  tests/test_act_facts_vectors.py
git commit -m "feat(act): approval-facts/v3 adapter, contract vendor @ steward 68f46a9, strict vectors via run_vector"
```

### Task 11b: Anonymous REST transport `act_anon`

> **C-1 (01.11):** task text — as merged; same transport receives an optional read-only
> history token in Task 11c (`AnonTransport(token=…)`, spec rev 18 §6.2). Claims below «without
> `Authorization`» are correct for transport without token.

**Files:**
- Create: `governance/act_anon.py`
- Test: `tests/test_act_anon.py`

**Interfaces:**
- Consumes: `v3.Transport` protocol (`send(Request) -> Response`), implementation contract —
  steward instruction, "Policy history: own anonymous REST transport".
- Produces: `AnonTransport(*, open_url: Callable | None = None, timeout: float = 30.0)` with
  `send(request) -> Response` and journal `sent: list[str]` (paths that went to network — for estimating
  the 60/h limit in Task 18); `contents_bytes(transport, repo, path, ref) -> bytes | None |
  Unavailable` — file bytes in commit via `repos/{o}/{r}/contents/{path}?ref={sha}`
  (`None` — set to absent: 404 on existing commit; content verified against git-oid `sha`
  of response).

Rules (steward instruction): only `GET` of relative path, path passed as-is (already
encoded by library, may carry `?recursive=1` and `rel="next"` path); any HTTP response, including
non-2xx — `Response(status, body, link)`; body not JSON — `body=None`; delivery failure —
`Response(None, error=…)`; `send` does not throw exceptions. No `Authorization`, no redirects
(301 for renamed repo — status, library will give `http`), response ≤ 32 MiB. Cache — R-3.

- [ ] **Step 1: Write the failing tests** — `tests/test_act_anon.py`:

```python
"""Anonymous transport: steward protocol without credentials (spec §6.2)."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import urllib.error
from email.message import Message
from pathlib import Path

import pytest

pytest.importorskip("steward")

from steward.approvalfacts import v3  # noqa: E402

from governance import act_anon  # noqa: E402
from governance.act_time import Unavailable  # noqa: E402

VECTORS = Path(__file__).resolve().parent.parent / "contracts/approval-facts/v3/vectors"


class _Answer(io.BytesIO):
    def __init__(self, status: int, body: object, link: str | None) -> None:
        super().__init__(json.dumps(body).encode() if body is not None else b"")
        self.status = status
        self.headers = Message()
        if link is not None:
            self.headers["Link"] = link


class _Fake:
    """Substitute for `opener.open`: responses by full URL; request header log."""

    def __init__(self, routes: dict[str, tuple[int, object, str | None]]) -> None:
        self.routes = routes
        self.headers: list[dict[str, str]] = []

    def __call__(self, req, timeout: float):  # noqa: ANN001
        self.headers.append(dict(req.header_items()))
        status, body, link = self.routes[req.full_url]
        if status >= 300:
            hdrs = Message()
            if link is not None:
                hdrs["Link"] = link
            raise urllib.error.HTTPError(
                req.full_url, status, "x", hdrs, io.BytesIO(json.dumps(body).encode())
            )
        return _Answer(status, body, link)


def _get(path: str) -> v3.Request:
    return v3.Request("GET", path)


def test_no_credentials_ever() -> None:
    fake = _Fake({act_anon.API + "repos/o/r": (200, {"default_branch": "main"}, None)})
    resp = act_anon.AnonTransport(open_url=fake).send(_get("repos/o/r"))
    assert resp.status == 200 and resp.body == {"default_branch": "main"}
    assert all("Authorization" not in h for h in fake.headers)


def test_non_2xx_is_a_response_not_an_exception() -> None:
    fake = _Fake({act_anon.API + "repos/o/r/commits/" + "a" * 40: (404, {"m": "x"}, None)})
    resp = act_anon.AnonTransport(open_url=fake).send(_get("repos/o/r/commits/" + "a" * 40))
    assert (resp.status, resp.body) == (404, {"m": "x"})


def test_redirect_is_not_followed() -> None:
    fake = _Fake({act_anon.API + "repos/o/r": (301, {"url": "elsewhere"}, None)})
    assert act_anon.AnonTransport(open_url=fake).send(_get("repos/o/r")).status == 301


def test_oversized_response_refused(monkeypatch) -> None:
    """b5 (`_response`): response exceeds limit — `Response(None, error=…)`, body not read."""
    monkeypatch.setattr(act_anon, "MAX_BODY", 8)
    fake = _Fake({act_anon.API + "repos/o/r": (200, {"x": "0123456789"}, None)})
    resp = act_anon.AnonTransport(open_url=fake).send(_get("repos/o/r"))
    assert resp.status is None and resp.error == "anon: response exceeds 8 bytes"


def test_transport_failure_is_status_none() -> None:
    def broken(req, timeout):  # noqa: ANN001
        raise TimeoutError("slow")

    resp = act_anon.AnonTransport(open_url=broken).send(_get("repos/o/r"))
    assert resp.status is None and "TimeoutError" in resp.error


@pytest.mark.parametrize(
    "request_",
    [
        v3.Request("POST", "graphql", op="x", query="query{}"),
        v3.Request("GET", "/repos/o/r"),
        v3.Request("GET", "https://evil/x"),
        v3.Request("GET", "repos/o/r x"),
    ],
)
def test_only_relative_get(request_: v3.Request) -> None:
    resp = act_anon.AnonTransport(open_url=_Fake({})).send(request_)
    assert resp.status is None and "only GET of relative path" in resp.error


def test_link_and_query_passed_through() -> None:
    path = "repos/o/r/commits/" + "b" * 40 + "/pulls?per_page=100"
    fake = _Fake({act_anon.API + path: (200, [], '<https://api.github.com/x?page=2>; rel="next"')})
    resp = act_anon.AnonTransport(open_url=fake).send(_get(path))
    assert resp.link == '<https://api.github.com/x?page=2>; rel="next"'


def test_memo_only_for_sha_addressed_paths() -> None:
    commit = "repos/o/r/commits/" + "c" * 40
    pulls = commit + "/pulls?per_page=100"
    fake = _Fake({act_anon.API + commit: (200, {}, None), act_anon.API + pulls: (200, [], None)})
    t = act_anon.AnonTransport(open_url=fake)
    for _ in range(2):
        t.send(_get(commit))
        t.send(_get(pulls))
    assert t.sent == [commit, pulls, pulls], "_IMMUTABLE: cache — only SHA-addressed paths"


def test_library_reads_activation_through_it() -> None:
    """Protocol compatible: steward reads activation vector through our transport."""
    spec = json.loads((VECTORS / "activation/ok.json").read_text("utf-8"))
    routes = {
        act_anon.API + ex["request"]["path"]: (
            ex["response"]["status"],
            ex["response"].get("body"),
            ex["response"].get("link"),
        )
        for ex in spec["transport"]["exchanges"]
    }
    got = v3.read_activation(
        act_anon.AnonTransport(open_url=_Fake(routes)),
        spec["repo"],
        spec["merge_commit"],
        files=tuple(spec["files"]),
    )
    assert not isinstance(got, v3.Unavailable), got
    assert got.merge_commit == spec["merge_commit"]


def _contents(raw: bytes, *, sha: str | None = None) -> dict:
    oid = hashlib.sha1(b"blob %d\x00" % len(raw) + raw).hexdigest()
    return {
        "type": "file",
        "encoding": "base64",
        "content": base64.b64encode(raw).decode(),
        "sha": sha or oid,
    }


def test_contents_bytes_checked_against_blob_oid() -> None:
    ref = "d" * 40
    url = act_anon.API + f"repos/o/r/contents/policy/modes.yaml?ref={ref}"
    t = act_anon.AnonTransport(open_url=_Fake({url: (200, _contents(b"modes: {}\n"), None)}))
    assert act_anon.contents_bytes(t, "o/r", "policy/modes.yaml", ref) == b"modes: {}\n"
    bad = act_anon.AnonTransport(
        open_url=_Fake({url: (200, _contents(b"x", sha="e" * 40), None)})
    )
    got = act_anon.contents_bytes(bad, "o/r", "policy/modes.yaml", ref)
    assert isinstance(got, Unavailable) and "content does not equal blob" in got.reason


def test_contents_absent_vs_unreadable() -> None:
    ref = "d" * 40
    url = act_anon.API + f"repos/o/r/contents/epochs.yaml?ref={ref}"
    gone = act_anon.AnonTransport(open_url=_Fake({url: (404, {"message": "Not Found"}, None)}))
    assert act_anon.contents_bytes(gone, "o/r", "epochs.yaml", ref) is None
    limit = act_anon.AnonTransport(open_url=_Fake({url: (403, {"message": "rate"}, None)}))
    got = act_anon.contents_bytes(limit, "o/r", "epochs.yaml", ref)
    assert isinstance(got, Unavailable) and ": HTTP 403" in got.reason
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --group governance pytest tests/test_act_anon.py -v`
Expected: FAIL — `ImportError: cannot import name 'act_anon' from 'governance'`.

- [ ] **Step 3: Write the transport**

```python
"""Anonymous REST transport for trust sources (spec §6.2, steward §12 item 1).

Implementation of `steward.approvalfacts.v3.Transport` protocol WITHOUT credentials:
`GET https://api.github.com/<path>` without `Authorization`, without redirects,
with a response size limit. Any HTTP response — `Response(status, body,
link)`, library classifies; delivery failure — `Response(None,
error=…)`; `send` does not throw (steward instruction, «Transport»).

Cache (plan decision R-3) — in process memory only and only for paths
immutable by SHA: a replaced-on-disk commit response would hide a direct push,
and commit content cannot be verified via REST response.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any
from urllib.parse import quote

from governance.act_time import Unavailable

API = "https://api.github.com/"
MAX_BODY = 32 << 20
TIMEOUT = 30.0
#: Path that is not a relative API path: flag, absolute, nested URL,
#: backslash, whitespace character (same class as `GhTransport`).
_UNSAFE_PATH = re.compile(r"\A[-/]|://|\\|\s")
_IMMUTABLE = re.compile(
    r"\Arepos/[^/?]+/[^/?]+/(?:commits/[0-9a-f]{40}"
    r"|git/trees/[0-9a-f]{40}(?:\?recursive=1)?"
    r"|git/blobs/[0-9a-f]{40}"
    r"|contents/[^?]+\?ref=[0-9a-f]{40})\Z"
)
_HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "devtools-act-anon",
}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def _default_open() -> Callable[..., Any]:
    return urllib.request.build_opener(_NoRedirect).open


def _response(cls: Any, status: int, stream: Any, link: str | None) -> Any:
    raw = stream.read(MAX_BODY + 1)
    if len(raw) > MAX_BODY:
        return cls(None, error=f"anon: response exceeds {MAX_BODY} bytes")
    try:
        body = json.loads(raw) if raw else None
    except ValueError:
        body = None
    return cls(status, body=body, link=link)


class AnonTransport:
    """steward `Transport` without credentials; `sent` — paths that went to the network."""

    def __init__(
        self, *, open_url: Callable[..., Any] | None = None, timeout: float = TIMEOUT
    ) -> None:
        self._open = open_url or _default_open()
        self._timeout = timeout
        self._memo: dict[str, Any] = {}
        self.sent: list[str] = []

    def send(self, request: Any) -> Any:
        """Single anonymous `GET`; non-`GET` and non-relative path — `status=None`."""
        from steward.approvalfacts.v3 import Response

        path = getattr(request, "path", "")
        if (
            getattr(request, "method", "") != "GET"
            or not isinstance(path, str)
            or not path
            or _UNSAFE_PATH.search(path)
        ):
            return Response(None, error=f"anon: only GET of relative path: {path!r}")
        if path in self._memo:
            return self._memo[path]
        resp = self._fetch(path, Response)
        if resp.status == 200 and _IMMUTABLE.match(path):
            self._memo[path] = resp
        return resp

    def _fetch(self, path: str, cls: Any) -> Any:
        self.sent.append(path)
        req = urllib.request.Request(API + path, method="GET", headers=_HEADERS)
        try:
            try:
                with self._open(req, timeout=self._timeout) as answer:
                    return _response(cls, answer.status, answer, answer.headers.get("Link"))
            except urllib.error.HTTPError as err:
                link = err.headers.get("Link") if err.headers is not None else None
                return _response(cls, err.code, err, link)
        except Exception as exc:  # noqa: BLE001 — send does not throw (steward instruction)
            return cls(None, error=f"anon: {type(exc).__name__}: {exc}")


def contents_bytes(
    transport: Any, repo: str, path: str, ref: str
) -> bytes | None | Unavailable:
    """Bytes of `path` in commit `ref`; `None` — confirmed absent (404).

    `ref` — SHA of an already-read commit: 404 then means «path absent», not
    «commit absent». Content must hash to the git-oid `sha` of the response.
    """
    from steward.approvalfacts.v3 import Request

    owner, _, name = repo.partition("/")
    api = (
        f"repos/{quote(owner, safe='')}/{quote(name, safe='')}/contents/"
        f"{quote(path)}?ref={ref}"
    )
    where = f"{repo}@{ref[:12]}:{path}"
    resp = transport.send(Request("GET", api))
    if resp.status == 404:
        return None
    body = resp.body
    if resp.status != 200 or not isinstance(body, dict):
        return Unavailable(f"{where}: HTTP {resp.status} {resp.error or ''}".rstrip())
    if body.get("type") != "file" or body.get("encoding") != "base64":
        return Unavailable(f"{where}: not a base64 file (type={body.get('type')!r})")
    try:
        raw = base64.b64decode(str(body.get("content", "")).replace("\n", ""), validate=True)
    except (binascii.Error, ValueError):
        return Unavailable(f"{where}: content not base64")
    if hashlib.sha1(b"blob %d\x00" % len(raw) + raw).hexdigest() != body.get("sha"):
        return Unavailable(f"{where}: content does not equal blob {body.get('sha')!r}")
    return raw
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run --group governance pytest tests/test_act_anon.py -v`
Expected: PASS. ruff, pyrefly — clean.

- [ ] **Step 5: Commit**

```bash
git add governance/act_anon.py tests/test_act_anon.py
git commit -m "feat(act): anonymous REST transport for trust sources for steward v3"
```

### Task 12: Full delivery check (`act_check`)

**Revisions per release M0 (31.10).** Task code was in the plan before M0; reconciliation with release changes: context factory (`tests/act_cases_facts.py` instead of `tests/act_check_cases.py` — name falls under protected prefix `tests/act_cases`; withdrawn review — in state `DISMISSED`, otherwise steward responds `malformed` in both orderings (O13); merger — in GraphQL form `df-reviewer` (O9));
`LegacyAccepted` carries old-code evidence (`evidence`, outside comparison) — written by `_reconcile_candidate` (Task 13); new refusal `REQUEST_BINDING` — manifest product must be the delivery repo (Part A notes, p. 7); missing rows §8.1/§11.1 — with full code (previously — "same approach"). `_decide` ordering and remaining code unchanged.

**Files:**
- Create: `governance/act_check.py`
- Create: `tests/act_cases_facts.py` (context factory; imports steward)
- Test: `tests/test_act_check.py`

**Interfaces:**
- Consumes: Tasks 2–8, 11a.
- Produces: `ActivationView(key: EventKey, merge_commit: str, at: datetime)` — key
  `("activation", merge_commit)`; **same key** at epoch anchor (one forge event — one
  key); `DeliveryContext(...)` (fields — in code below); `OLD_READER = Admitted("old")`;
  refusal codes `EPOCH_GAP`, `MARKER_BEFORE_MODE`, `ADMISSION`, `NO_MANIFEST`,
  `POLICY_SOURCE`, `MIXED_POLICY`, `REQUEST_BINDING`, `POLICY_CHANGED` (=
  `approval_facts.INVALIDATION_POLICY_CHANGED`);
  `LegacyAccepted(merged_by, evidence=None)` — old-path verdict (`evidence` — `compare=False`); `ctx.legacy: LegacyAccepted |
  Rejected | Unavailable | None` — **ready** old-code verdict of the consumer;
  `check_delivery(ctx) -> Accepted | LegacyAccepted | Rejected | WaitingDelivery |
  Unavailable | Ambiguous`; `live_policy_refusal(pin: PolicyPin, current_activation: str)
  -> str | None`.

**Full outcome in each ordering (§8.2 p. 3).** The old path is not a "route" but a verdict: in each
ordering where admission gives legacy/merge, `_decide` returns `ctx.legacy`. This verdict
**is computed by the consumer itself with its own old code before iteration** (§10: legacy
"verified by old code … and prior checks"), without side effects: for a node —
`approve_node._legacy_outcome` (Task 14 Step 3a: all `_reconcile_candidate` checks — published
composition, state, policy pin, signature — without `invalidate_request`), for a brief —
`brief_provenance.legacy_outcome` (Task 17: prior `read_act` on pin, without requiring
"pin = current"; upstream admission — separately per P/W/C). The old check is independent of event ordering in T
(it looks at merge and pin, not at time), so one value covers all orderings,
and there are no copies of rules in the core — completeness by construction. `resolve` compares full
verdicts; routing and ledger entries — **after** `resolve`. Counterexamples: `merge → review`
exactly at T, unmarked request; old verdict — refusal (merger outside allowlist **or**
incomplete published composition) → `Rejected` in both orderings, not `Ambiguous`.

`_decide(ctx, clock)` ordering (spec §6.4, §10, §6, §3):
1. Delivery epoch. Before epoch 1 anchor — proven pre-bootstrap legacy: request without marker →
   `OLD_READER`, with marker → `Rejected(MARKER_BEFORE_MODE)`. Inter-epoch interval →
   `Rejected(EPOCH_GAP)` for **any** request.
2. Epoch range (`ctx.ranges[epoch]`): not read → `Unavailable`; `merged_at`
   contradicts first-parent → `Unavailable`. Mode history and activation at T taken **only**
   from the delivery epoch range (e7: old history not required; e5: unavailable range of own
   epoch → `Unavailable`).
3. Admission per epoch range mode history → `Refused` → `Rejected(ADMISSION)`;
   `Unavailable` → `Unavailable`; legacy/merge → `OLD_READER` (both — old code, §10).
4. `review`: manifest present; `request.product` = delivery product (`ctx.product`); pin `repo/branch` = v2 source; `activation_commit` = activation at T;
   `files_sha256` = set; set read (`PolicySet`, not `Unavailable`).
5. `act_facts.effective` → `Unavailable` preserved as `Unavailable`; then `decide`.

- [ ] **Step 1: Write the failing tests**

Factory — in a **separate** `tests/act_cases_facts.py` (imports steward; `act_cases.py`
remains without it):

```python
"""Delivery check context factory (Task 12); imports steward.

Separate from `tests/act_cases.py` (import contract without governance); name with
prefix `tests/act_cases` — same protected chain (authority-root and
`_HARNESS_PREFIXES`).
"""

from datetime import datetime

from steward.approvalfacts import v3

from tests.act_cases import FILES

from governance.act_check import ActivationView, DeliveryContext
from governance.act_decision import DeliveryView
from governance.act_epochs import Epoch
from governance.act_policy import PolicySet, parse_policy_set
from governance.act_request import NodeEntry, NodeRequest, PolicyPin
from governance.act_source import SourceV2
from governance.act_time import Unavailable, parse_ts

PRODUCT = "owner/product-b"
HEAD = "1" * 40
PATH = "workstreams/ws-7/requirements.md"
DIGEST = "h" * 40
SOURCE = SourceV2("owner/approval-policy", "main", f"{'p1':0<40}", frozenset({"owner"}))


def ts(hms: str) -> str:
    return f"2026-10-12T{hms}Z"


def sha(name: str) -> str:
    return f"{name:0<40}"


def act(name: str, hms: str) -> ActivationView:
    return ActivationView(("activation", sha(name)), sha(name), parse_ts(ts(hms)))


def review(
    rid: str, login: str, hms: str | None, *, state: str = "APPROVED", commit: str = HEAD
) -> v3.Review:
    """Review in steward form: bot login without `[bot]` (O9)."""
    hint = "Bot" if login.startswith("df-") else "User"
    return v3.Review(rid, login, hint, state, commit, ts(hms) if hms else None)


def policy_files(mode: str | None, approvers: tuple[str, ...]) -> dict[str, bytes]:
    files = dict(FILES)
    modes = f"  {PRODUCT}: {mode}\n" if mode else "  owner/other: merge\n"
    files["policy/modes.yaml"] = (
        b"schema: approval-policy-modes/v1\nmodes:\n" + modes.encode()
    )
    humans = ", ".join(f"github:{a}" for a in approvers)
    files["policy/approvers.env"] = (
        f"AUTHORIZED_APPROVER_ACCOUNTS={','.join(approvers)}\n"
        "AUTHORIZED_MERGER_ACCOUNTS=df-reviewer[bot]\n"
    ).encode()
    files["policy/actors.yaml"] = (
        f"version: 1\nhuman_identities: [{humans}]\n"
        "agent_identities: [github:df-reviewer, github:ai-prosto]\n"
    ).encode()
    return files


def context(
    *,
    ranges: dict[int, tuple[ActivationView, ...] | Unavailable] | None = None,
    modes: dict[str, str | None] | None = None,
    pin: str = "p1",
    approve_at: str = "09:50:00",
    approve_commit: str = HEAD,
    reviews: tuple[v3.Review, ...] | None = None,
    dismissals: tuple[tuple[str, str], ...] = (),
    approvers: tuple[str, ...] = ("alice",),
    merged: bool = True,
    merged_at: str = "10:00:00",
    request_act: str | None = "review/v1",
    request_product: str = PRODUCT,
    epochs: tuple[Epoch, ...] = (Epoch(1, sha("p1")),),
    anchor_at: dict[str, datetime | Unavailable] | None = None,
    unreadable_sets: frozenset[str] = frozenset(),
    pin_digests: dict[str, str] | None = None,
    merger: tuple[str, str] = ("df-reviewer", "Bot"),
    blobs: dict[str, tuple[str | None, str]] | None = None,
    self_hash: str = DIGEST,
    legacy: object = None,
) -> DeliveryContext:
    ranges = ranges or {1: (act("p1", "08:00:00"),)}
    activations = [a for span in ranges.values() if isinstance(span, tuple) for a in span]
    modes = modes or {a.merge_commit: "review" for a in activations}
    sets: dict[str, PolicySet | Unavailable] = {
        a.merge_commit: (
            Unavailable("set not read")
            if a.merge_commit in unreadable_sets
            else parse_policy_set(
                a.merge_commit, policy_files(modes[a.merge_commit], approvers)
            )
        )
        for a in activations
    }
    pinned = sets.get(sha(pin))
    digests = pinned.files_sha256 if isinstance(pinned, PolicySet) else {}
    request = NodeRequest(
        "approve-2-1-1",
        "ws-7",
        request_product,
        {"requirements": NodeEntry(PATH, DIGEST, 1)},
        {"requirements": {}},
        PolicyPin(SOURCE.repo, SOURCE.branch, sha(pin), pin_digests or digests),
    )
    dismissed = {rid for rid, _ in dismissals}
    if reviews is None:
        state = "DISMISSED" if "11" in dismissed else "APPROVED"
        reviews = (review("11", "alice", approve_at, state=state, commit=approve_commit),)
    facts = v3.ReviewFacts(
        PRODUCT,
        7,
        HEAD,
        "main",
        "MERGED" if merged else "OPEN",
        reviews,
        tuple(v3.Dismissal(rid, "carol", ts(at), "APPROVED") for rid, at in dismissals),
    )
    delivery = (
        DeliveryView(
            True,
            "m" * 40,
            ts(merged_at),
            merger[0],
            merger[1],
            HEAD,
            True,
            blobs or {PATH: ("b" * 40, "b" * 40)},
        )
        if merged
        else DeliveryView(False, None, None, None, None, None, False, {})
    )
    return DeliveryContext(
        source=SOURCE,
        product=PRODUCT,
        request=request,
        request_act=request_act,
        head_sha=HEAD,
        delivery=delivery,
        facts=facts,
        head_self_hashes={PATH: self_hash},
        epochs=epochs,
        anchor_at=anchor_at or {sha("p1"): parse_ts(ts("08:00:00"))},
        ranges=ranges,
        policy_sets=sets,
        legacy=legacy,
    )
```

`tests/test_act_check.py`:

```python
"""Full delivery check at T (spec §6, §6.4, §8, §10)."""

from __future__ import annotations

import pytest

pytest.importorskip("steward")

from governance.act_check import (  # noqa: E402
    ADMISSION,
    EPOCH_GAP,
    POLICY_CHANGED,
    REQUEST_BINDING,
    LegacyAccepted,
    _requires,
    check_delivery,
    live_policy_refusal,
)
from governance.act_decision import Accepted, Rejected, WaitingDelivery  # noqa: E402
from governance.act_epochs import Epoch  # noqa: E402
from governance.act_request import PolicyPin  # noqa: E402
from governance.act_time import Ambiguous, Unavailable, parse_ts  # noqa: E402
from tests.act_cases import code  # noqa: E402
from tests.act_cases_facts import PATH, act, context, review, sha, ts  # noqa: E402

TWO_EPOCHS_GAP = (
    Epoch(1, sha("p1"), sha("p1"), ts("09:00:00"), "violation"),
    Epoch(2, sha("p2")),
)
ANCHORS = {sha("p1"): parse_ts(ts("08:00:00")), sha("p2"): parse_ts(ts("11:00:00"))}


def test_happy_path() -> None:
    """§8.1 #1 / acceptance #1."""
    assert isinstance(check_delivery(context()), Accepted)


def test_policy_changed_before_merge() -> None:
    """§8.1 #4, acceptance #8, #14."""
    ranges = {1: (act("p1", "08:00:00"), act("p2", "09:30:00"))}
    assert code(check_delivery(context(ranges=ranges))) == POLICY_CHANGED


def test_policy_changed_after_merge_accepted() -> None:
    """§8.1 #5, acceptance #15."""
    ranges = {1: (act("p1", "08:00:00"), act("p2", "10:30:00"))}
    assert isinstance(check_delivery(context(ranges=ranges)), Accepted)


def test_revert_to_same_bytes_is_new_activation() -> None:
    """§8.1 #12, acceptance #22."""
    ranges = {1: (act("p1", "08:00:00"), act("p2", "09:55:00"), act("p3", "09:56:00"))}
    assert code(check_delivery(context(ranges=ranges))) == POLICY_CHANGED


def test_two_activations_same_second_first_parent_wins() -> None:
    """Acceptance #30."""
    ranges = {1: (act("p1", "08:00:00"), act("p2", "09:00:00"), act("p3", "09:00:00"))}
    assert code(check_delivery(context(ranges=ranges, pin="p2"))) == POLICY_CHANGED
    assert isinstance(check_delivery(context(ranges=ranges, pin="p3")), Accepted)


def test_activation_same_second_differing_outcome_ambiguous() -> None:
    """§8.1 #10, acceptance #20."""
    ranges = {1: (act("p1", "08:00:00"), act("p2", "10:00:00"))}
    assert check_delivery(context(ranges=ranges)) == Ambiguous()


def test_mode_switch_same_second_ambiguous() -> None:
    """Acceptance #27."""
    ranges = {1: (act("p1", "08:00:00"), act("p2", "10:00:00"))}
    modes = {sha("p1"): "merge", sha("p2"): "review"}
    ctx = context(ranges=ranges, modes=modes, request_act=None,
                  legacy=LegacyAccepted("df-reviewer[bot]"))
    assert check_delivery(ctx) == Ambiguous()


def test_first_merge_entry_same_second_admitted() -> None:
    """Acceptance #27a."""
    ranges = {1: (act("p1", "08:00:00"), act("p2", "10:00:00"))}
    modes = {sha("p1"): None, sha("p2"): "merge"}
    ctx = context(ranges=ranges, modes=modes, request_act=None,
                  legacy=LegacyAccepted("df-reviewer[bot]"))
    assert check_delivery(ctx) == LegacyAccepted("df-reviewer[bot]")


@pytest.mark.parametrize("legacy_code", ["legacy_merger", "legacy_unpublished"])
def test_switch_in_t_rejected_both_sides_is_rejection(legacy_code: str) -> None:
    """P4-1: merge→review in T, unmarked request, old code refused (merger or
    incomplete composition) — refusal in both orderings → refusal, not ambiguity."""
    ranges = {1: (act("p1", "08:00:00"), act("p2", "10:00:00"))}
    modes = {sha("p1"): "merge", sha("p2"): "review"}
    ctx = context(ranges=ranges, modes=modes, request_act=None,
                  legacy=Rejected(legacy_code))
    assert code(check_delivery(ctx)) in (legacy_code, ADMISSION)


def test_rejected_for_different_reasons_is_one_verdict() -> None:
    """Approve in T + forbidden merger: D1 in one ordering, D3 in other — refusal, not
    ambiguity (§8.2: outcomes are compared)."""
    ctx = context(approve_at="10:00:00", merger=("stranger", "User"))
    assert code(check_delivery(ctx)) in ("d1_no_act", "d3_merger")


def test_policy_changed_constant_matches_ledger() -> None:
    from governance.approval_facts import INVALIDATION_POLICY_CHANGED

    assert POLICY_CHANGED == INVALIDATION_POLICY_CHANGED


def test_only_approve_in_merge_second_ambiguous() -> None:
    """Acceptance #47."""
    assert check_delivery(context(approve_at="10:00:00")) == Ambiguous()


def test_dismissal_in_merge_second_ambiguous() -> None:
    """Acceptance #46 — approve before T, dismissal in T."""
    assert check_delivery(context(dismissals=(("11", "10:00:00"),))) == Ambiguous()


def test_interepoch_gap_refused_for_review() -> None:
    """Acceptance #42 / e3."""
    ctx = context(epochs=TWO_EPOCHS_GAP, anchor_at=ANCHORS)
    assert code(check_delivery(ctx)) == EPOCH_GAP


def test_interepoch_gap_refused_for_unmarked_merge_mode() -> None:
    """e3 for old reader: OLD_READER not issued in gap."""
    modes = {sha("p1"): "merge"}
    ctx = context(epochs=TWO_EPOCHS_GAP, anchor_at=ANCHORS, modes=modes, request_act=None)
    assert code(check_delivery(ctx)) == EPOCH_GAP


def test_closed_epoch_legit_old_act() -> None:
    """Acceptance #41 / e2."""
    epochs = (Epoch(1, sha("p1"), sha("p1"), ts("12:00:00"), "later"), Epoch(2, sha("p2")))
    anchors = {sha("p1"): parse_ts(ts("08:00:00")), sha("p2"): parse_ts(ts("13:00:00"))}
    assert isinstance(check_delivery(context(epochs=epochs, anchor_at=anchors)), Accepted)


def test_new_epoch_does_not_need_old_range() -> None:
    """e7: act in E2, E1 range unavailable — check from E2 anchor."""
    epochs = (Epoch(1, sha("p0"), sha("p0"), ts("07:00:00"), "gap"), Epoch(2, sha("p1")))
    anchors = {sha("p0"): parse_ts(ts("06:00:00")), sha("p1"): parse_ts(ts("08:00:00"))}
    ranges = {1: Unavailable("objects deleted"), 2: (act("p1", "08:00:00"),)}
    ctx = context(epochs=epochs, anchor_at=anchors, ranges=ranges)
    assert isinstance(check_delivery(ctx), Accepted)


def test_new_epoch_cannot_restart_migration() -> None:
    """P2-1: E1 switched product to review; E2 starts with merge — reverse
    switch across epoch boundary → unavailable, not OLD_READER."""
    epochs = (Epoch(1, sha("p0"), sha("p0"), ts("07:00:00"), "gap"), Epoch(2, sha("p1")))
    anchors = {sha("p0"): parse_ts(ts("06:00:00")), sha("p1"): parse_ts(ts("08:00:00"))}
    ranges = {1: (act("p0", "06:00:00"),), 2: (act("p1", "08:00:00"),)}
    modes = {sha("p0"): "review", sha("p1"): "merge"}
    ctx = context(epochs=epochs, anchor_at=anchors, ranges=ranges, modes=modes,
                  request_act=None, pin="p1")
    assert isinstance(check_delivery(ctx), Unavailable)


def test_new_epoch_without_entry_after_review_refused() -> None:
    """P2-1: E2 without product entry after review in E1 → admission refusal."""
    epochs = (Epoch(1, sha("p0"), sha("p0"), ts("07:00:00"), "gap"), Epoch(2, sha("p1")))
    anchors = {sha("p0"): parse_ts(ts("06:00:00")), sha("p1"): parse_ts(ts("08:00:00"))}
    ranges = {1: (act("p0", "06:00:00"),), 2: (act("p1", "08:00:00"),)}
    modes = {sha("p0"): "review", sha("p1"): None}
    ctx = context(epochs=epochs, anchor_at=anchors, ranges=ranges, modes=modes,
                  request_act=None, pin="p1")
    assert code(check_delivery(ctx)) == ADMISSION


def test_merge_mode_in_new_epoch_needs_prior_history() -> None:
    """Without prior history merge mode in E2 cannot be checked → unavailable."""
    epochs = (Epoch(1, sha("p0"), sha("p0"), ts("07:00:00"), "gap"), Epoch(2, sha("p1")))
    anchors = {sha("p0"): parse_ts(ts("06:00:00")), sha("p1"): parse_ts(ts("08:00:00"))}
    ranges = {1: Unavailable("objects deleted"), 2: (act("p1", "08:00:00"),)}
    ctx = context(epochs=epochs, anchor_at=anchors, ranges=ranges,
                  modes={sha("p1"): "merge"}, request_act=None, pin="p1")
    assert isinstance(check_delivery(ctx), Unavailable)


def test_old_anchor_time_not_needed_for_new_epoch() -> None:
    """P1-4 / e7: E1 anchor time unavailable — E2 act is still checked."""
    epochs = (Epoch(1, sha("p0"), sha("p0"), ts("07:00:00"), "gap"), Epoch(2, sha("p1")))
    anchors = {sha("p0"): Unavailable("no object"), sha("p1"): parse_ts(ts("08:00:00"))}
    ranges = {1: Unavailable("objects deleted"), 2: (act("p1", "08:00:00"),)}
    ctx = context(epochs=epochs, anchor_at=anchors, ranges=ranges, pin="p1")
    assert isinstance(check_delivery(ctx), Accepted)


def test_unreadable_policy_after_t_does_not_block_act() -> None:
    """P2-2: activation set AFTER T unreadable — legitimate act accepted."""
    ranges = {1: (act("p1", "08:00:00"), act("p2", "11:00:00"))}
    ctx = context(ranges=ranges, unreadable_sets=frozenset({sha("p2")}))
    assert isinstance(check_delivery(ctx), Accepted)


def test_own_epoch_range_unavailable() -> None:
    """e5 without available own epoch objects → unavailable, not refusal."""
    ctx = context(ranges={1: Unavailable("objects deleted")})
    assert isinstance(check_delivery(ctx), Unavailable)


def test_unreadable_policy_set_is_unavailable() -> None:
    ctx = context(unreadable_sets=frozenset({sha("p1")}))
    assert isinstance(check_delivery(ctx), Unavailable)


def test_unmarked_after_review_mode_refused() -> None:
    """Acceptance #24."""
    assert code(check_delivery(context(request_act=None))) == ADMISSION


def test_anchor_and_activation_are_one_event() -> None:
    """Epoch anchor in delivery second — one event, not two independent ones."""
    epochs = (Epoch(1, sha("p0"), sha("p0"), ts("10:00:00"), "x"), Epoch(2, sha("p1")))
    anchors = {sha("p0"): parse_ts(ts("07:00:00")), sha("p1"): parse_ts(ts("10:00:00"))}
    ranges = {1: (act("p0", "07:00:00"),), 2: (act("p1", "10:00:00"),)}
    ctx = context(epochs=epochs, anchor_at=anchors, ranges=ranges, pin="p1")
    assert check_delivery(ctx) == Ambiguous()


def test_new_head_after_approve_is_no_act() -> None:
    """Acceptance #2: approve on previous commit."""
    ctx = context(approve_commit="2" * 40)
    assert code(check_delivery(ctx)) == "d1_no_act"


def test_dismissed_before_merge_rejected() -> None:
    """§8.1 #2 / acceptance #3."""
    ctx = context(dismissals=(("11", "09:55:00"),))
    assert code(check_delivery(ctx)) == "d1_no_act"


def test_dismissed_after_merge_accepted() -> None:
    """§8.1 #3: dismissal after T is absent in the slice (previous_state)."""
    ctx = context(dismissals=(("11", "10:30:00"),))
    assert isinstance(check_delivery(ctx), Accepted)


def test_approver_outside_list_rejected() -> None:
    """Acceptance #4."""
    ctx = context(reviews=(review("11", "mallory", "09:50:00"),))
    assert code(check_delivery(ctx)) == "d1_no_act"


def test_not_merged_waits() -> None:
    """Acceptance #5."""
    assert check_delivery(context(merged=False)) == WaitingDelivery()


def test_agent_outside_merger_list() -> None:
    """Acceptance #6 and #16: agent (or machine user) not in AUTHORIZED_MERGER_ACCOUNTS."""
    assert code(check_delivery(context(merger=("ai-prosto", "User")))) == "d3_merger"
    assert code(check_delivery(context(merger=("ai-prosto", "Bot")))) == "d3_merger"


def test_old_reader_without_legacy_verdict_unavailable() -> None:
    """b4: OLD_READER without computed old-code verdict — `Unavailable`, not refusal
    and not «accepted» (`_legacy_verdict`)."""
    got = check_delivery(context(merged_at="07:00:00", request_act=None, legacy=None))
    assert isinstance(got, Unavailable) and got.reason == "old check verdict not computed"


def test_activations_out_of_order_unavailable() -> None:
    """b4: `merged_at` of activations against first-parent — range not accepted (`_span`)."""
    ranges = {1: (act("p1", "09:00:00"), act("p2", "08:30:00"))}
    got = check_delivery(context(ranges=ranges))
    assert isinstance(got, Unavailable)
    assert got.reason == "merged_at of activations contradicts first-parent"


def test_before_bootstrap_unmarked_goes_to_old_reader() -> None:
    """Acceptance #7: delivery before epoch 1 anchor, request without marker — old code."""
    ctx = context(
        merged_at="07:00:00", request_act=None, legacy=LegacyAccepted("bob")
    )
    assert check_delivery(ctx) == LegacyAccepted("bob")


def test_before_bootstrap_marked_rejected() -> None:
    ctx = context(merged_at="07:00:00")
    assert code(check_delivery(ctx)) == "marker_before_mode"


def test_actors_only_change_is_policy_changed() -> None:
    """Acceptance #9: version — activation, not approvers file."""
    ranges = {1: (act("p1", "08:00:00"), act("p2", "09:00:00"))}
    assert code(check_delivery(context(ranges=ranges))) == POLICY_CHANGED


def test_bytes_and_content_are_distinct_refusals() -> None:
    """Acceptance #18 (D2): I-bytes and I-content — different outcomes."""
    moved = context(blobs={PATH: ("c" * 40, "b" * 40)})
    assert code(check_delivery(moved)) == "i_bytes"
    deleted = context(blobs={PATH: (None, "b" * 40)})  # O1: deleted in merge-commit
    assert code(check_delivery(deleted)) == "i_bytes"
    assert code(check_delivery(context(self_hash="z" * 40))) == "i_content"


@pytest.mark.parametrize(
    ("modes", "expected"),
    [
        ({"p1": "review", "p2": None}, ADMISSION),  # entry deleted → "" (item 4, #26)
        ({"p1": "review", "p2": "merge"}, Unavailable),  # reverse switch
    ],
)
def test_mode_entry_removed_or_reverted(modes: dict, expected: object) -> None:
    ranges = {1: (act("p1", "08:00:00"), act("p2", "09:00:00"))}
    ctx = context(
        ranges=ranges, modes={sha(k): v for k, v in modes.items()}, pin="p2"
    )
    got = check_delivery(ctx)
    if expected is Unavailable:
        assert isinstance(got, Unavailable)
    else:
        assert code(got) == expected


def test_mixed_policy_refused() -> None:
    """Acceptance #32: pin files_sha256 not from activation set."""
    ctx = context(pin_digests={"policy/approvers.env": "0" * 64})
    assert code(check_delivery(ctx)) == "mixed_policy"


def test_other_product_switch_does_not_touch_merge_product() -> None:
    """Acceptance #38: mode counted by delivery product."""
    ctx = context(
        modes={sha("p1"): "merge"}, request_act=None, legacy=LegacyAccepted("bob")
    )
    assert check_delivery(ctx) == LegacyAccepted("bob")


def test_live_pin_against_current_activation() -> None:
    """Acceptance #44 (live rule; calls Task 13/15)."""
    pin = PolicyPin("owner/approval-policy", "main", sha("p1"), {})
    assert live_policy_refusal(pin, sha("p1")) is None
    assert live_policy_refusal(pin, sha("p2")).startswith(POLICY_CHANGED)


def test_unrelated_dismissal_in_merge_second_accepted() -> None:
    """Acceptance #46a: dismissal of unauthorized login review in second T."""
    reviews = (
        review("11", "alice", "09:50:00"),
        review("12", "mallory", "09:40:00", state="DISMISSED"),
    )
    ctx = context(reviews=reviews, dismissals=(("12", "10:00:00"),))
    assert isinstance(check_delivery(ctx), Accepted)


def test_pending_review_ignored() -> None:
    """Acceptance #48."""
    reviews = (
        review("11", "alice", "09:50:00"),
        review("12", "alice", None, state="PENDING"),
    )
    assert isinstance(check_delivery(context(reviews=reviews)), Accepted)


def test_both_approvals_dismissed_at_t_ambiguous() -> None:
    """Acceptance #49: among the orders there is «both dismissals before T» — no act."""
    reviews = (
        review("11", "alice", "09:50:00", state="DISMISSED"),
        review("12", "bob", "09:51:00", state="DISMISSED"),
    )
    ctx = context(
        reviews=reviews,
        approvers=("alice", "bob"),
        dismissals=(("11", "10:00:00"), ("12", "10:00:00")),
    )
    assert check_delivery(ctx) == Ambiguous()


def test_manifest_product_must_be_delivery_repo() -> None:
    """Part A notes, item 7: another product's manifest is not judged by another's policy."""
    ctx = context(request_product="owner/other")
    assert code(check_delivery(ctx)) == REQUEST_BINDING


def test_requires_orders_review_and_same_second_activations() -> None:
    """Part A notes, item 3: submission → dismissal; activations of same second — first-parent."""
    ranges = {1: (act("p1", "08:00:00"), act("p2", "09:00:00"), act("p3", "09:00:00"))}
    ctx = context(ranges=ranges, dismissals=(("11", "09:55:00"),))
    req = _requires(ctx)
    assert req[("dismissal", "11")] == frozenset({("review", "11")})
    assert req[("activation", sha("p3"))] == frozenset({("activation", sha("p2"))})
    assert ("activation", sha("p2")) not in req
```

Rows not resolved in `check_delivery`: §8.1 #6, #8 and acceptance #8/#13/#44 — live
rule and mirrors (Task 13); #11/#21/#28/#29/#33–37/#45 — trusted context (Task 12a);
#19 (activation time = PR `merged_at`) — Task 12a
(`test_anchor_time_from_activation_not_commit_date`); #10/#25 — audit and stop (Task 13);
#17/#23/#31 — envelope and history (Task 14).

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --group governance pytest tests/test_act_check.py -v`
Expected: FAIL — `ImportError: cannot import name 'ActivationView'` (factory imports
`governance.act_check`)

- [ ] **Step 3: Write the implementation**

```python
"""Full delivery check at time T (spec §6, §6.4, §8, §10).

`_decide(ctx, clock)` traverses: epoch → range → admission → pin and
set → effective reviews → D1–D3. `check_delivery` iterates over all
permissible event sets of equal-timestamp group (`act_time.resolve`).
No forge reads here. Unestablished remains `Unavailable`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime

from governance import act_facts
from governance.act_admission import Admitted, ModeEvent, Refused, admit
from governance.act_decision import (
    Accepted,
    DeliveryView,
    Rejected,
    WaitingDelivery,
    decide,
)
from governance.act_epochs import Epoch
from governance.act_policy import PolicySet, mode_for
from governance.act_request import NodeRequest, PolicyPin
from governance.act_source import SourceV2
from governance.act_time import (
    Ambiguous,
    Clock,
    EventKey,
    Unavailable,
    parse_ts,
    resolve,
)

OLD_READER = Admitted("old")
EPOCH_GAP = "epoch_gap"
MARKER_BEFORE_MODE = "marker_before_mode"
ADMISSION = "admission"
NO_MANIFEST = "no_manifest"
POLICY_SOURCE = "policy_source"
MIXED_POLICY = "mixed_policy"
#: Manifest names a different product than the PR delivered (Part A notes, item 7).
REQUEST_BINDING = "request_binding"
#: Literal, not `approval_facts` import: that pulls `governance.ops`, and the
#: act_* import chain must stay under authority-root (Task 15). Equality with
#: `approval_facts.INVALIDATION_POLICY_CHANGED` held by test.
POLICY_CHANGED = "policy_changed"

Span = tuple["ActivationView", ...]


@dataclass(frozen=True)
class ActivationView:
    """Source activation; key coincides with epoch anchor key."""

    key: EventKey
    merge_commit: str
    at: datetime


@dataclass(frozen=True)
class DeliveryContext:
    """Everything the decision reads; assembled from forge (Task 12a, 13)."""

    source: SourceV2
    product: str
    request: NodeRequest | None
    request_act: str | None
    head_sha: str
    delivery: DeliveryView
    facts: object
    head_self_hashes: Mapping[str, str]
    epochs: tuple[Epoch, ...]
    anchor_at: Mapping[str, datetime | Unavailable]
    ranges: Mapping[int, Span | Unavailable]
    policy_sets: Mapping[str, PolicySet | Unavailable]
    legacy: "LegacyAccepted | Rejected | Unavailable | None" = None


@dataclass(frozen=True)
class LegacyAccepted:
    """Old path: consumer's old code recognized delivery by signature.

    `evidence` — what old code will write (`MergeEvent`, `Authorization`,
    Task 13); not part of verdict (§8.2: outcomes are compared).
    """

    merged_by: str
    evidence: object = field(default=None, compare=False)

Outcome = (
    Accepted | LegacyAccepted | Rejected | WaitingDelivery | Admitted | Unavailable | Ambiguous
)


def check_delivery(ctx: DeliveryContext) -> Outcome:
    """Delivery outcome per §8.2: single verdict or `Ambiguous`."""
    merged_at = ctx.delivery.merged_at
    if not ctx.delivery.merged or merged_at is None:
        return WaitingDelivery()
    t = parse_ts(merged_at)
    group = sorted(k for k, at in _stamps(ctx).items() if at == t)
    return resolve(t, group, _requires(ctx), lambda clock: _decide(ctx, clock))


def live_policy_refusal(pin: PolicyPin, current_activation: str) -> str | None:
    """Live request: pin must match current activation (§6)."""
    if pin.activation_commit == current_activation:
        return None
    return (
        f"{POLICY_CHANGED}: request pinned {pin.activation_commit}, "
        f"current is {current_activation}"
    )


def _activations(ctx: DeliveryContext) -> list[ActivationView]:
    return [a for span in ctx.ranges.values() if isinstance(span, tuple) for a in span]


def _stamps(ctx: DeliveryContext) -> dict[EventKey, datetime]:
    stamps = dict(act_facts.event_stamps(ctx.facts))
    stamps.update({a.key: a.at for a in _activations(ctx)})
    for e in ctx.epochs:
        anchor = ctx.anchor_at.get(e.anchor)
        if isinstance(anchor, datetime):
            stamps[("activation", e.anchor)] = anchor
        if e.valid_until is not None:
            stamps[("epoch_valid_until", str(e.epoch))] = parse_ts(e.valid_until)
    return stamps


def _requires(ctx: DeliveryContext) -> dict[EventKey, frozenset[EventKey]]:
    requires = dict(act_facts.review_requires(ctx.facts))
    for span in ctx.ranges.values():
        if not isinstance(span, tuple):
            continue
        for i, a in enumerate(span):
            same = frozenset(b.key for b in span[:i] if b.at == a.at)
            if same:
                requires[a.key] = requires.get(a.key, frozenset()) | same
    return requires


def _epoch_at(ctx: DeliveryContext, clock: Clock) -> Epoch | None | Rejected | Unavailable:
    """Delivery epoch: traversal from last epoch backwards (e7: old anchors not needed
    if a later one already precedes T)."""
    for epoch in reversed(ctx.epochs):
        anchor = ctx.anchor_at.get(epoch.anchor, Unavailable("anchor time not loaded"))
        if isinstance(anchor, Unavailable):
            return anchor
        if not clock.precedes(("activation", epoch.anchor), anchor):
            continue
        if epoch.valid_until is not None and clock.precedes(
            ("epoch_valid_until", str(epoch.epoch)), parse_ts(epoch.valid_until)
        ):
            return Rejected(EPOCH_GAP, "inter-epoch gap: policy undefined")
        return epoch
    return None


def _span(ctx: DeliveryContext, epoch: Epoch) -> Span | Unavailable:
    span = ctx.ranges.get(epoch.epoch, Unavailable(f"epoch {epoch.epoch} range absent"))
    if isinstance(span, Unavailable):
        return span
    if any(later.at < earlier.at for earlier, later in zip(span, span[1:])):
        return Unavailable("merged_at of activations contradicts first-parent")
    return span


def _until_t(span: Span, clock: Clock) -> Span:
    """Activations that can precede delivery: timestamp ≤ T (policy after T
    does not affect and is not loaded for completed act — spec §6, §8.1 #5)."""
    return tuple(a for a in span if a.at <= clock.t)


def _mode_events(
    ctx: DeliveryContext, activations: Span
) -> list[ModeEvent] | Unavailable:
    events: list[ModeEvent] = []
    previous = ""
    for a in activations:
        policy = ctx.policy_sets.get(a.merge_commit, Unavailable("set not loaded"))
        if isinstance(policy, Unavailable):
            return policy
        mode = mode_for(policy, ctx.product) or ""
        if mode != previous:
            events.append(ModeEvent(a.key, a.at, mode))
        previous = mode
    return events


def _earlier(ctx: DeliveryContext, epoch: Epoch, clock: Clock) -> Span | Unavailable:
    """Activations of all previous epochs (up to their `last_confirmed`), in order."""
    collected: list[ActivationView] = []
    for prior in ctx.epochs[: epoch.epoch - 1]:
        span = _span(ctx, prior)
        if isinstance(span, Unavailable):
            return span
        collected.extend(_until_t(span, clock))
    return tuple(collected)


def _mode_history(
    ctx: DeliveryContext, epoch: Epoch, own: Span, clock: Clock
) -> list[ModeEvent] | Unavailable:
    """Mode history on which admission depends.

    If `review` is active at T in own epoch — admission depends only on
    marker, and old history is not needed (e7). Otherwise (`merge`, no entry)
    outcome depends on full prior history — legacy boundary and reverse
    switch prohibition cross epoch boundaries; inaccessible prior history →
    `Unavailable` (epoch change does not allow restarting migration).
    """
    own_events = _mode_events(ctx, own)
    if isinstance(own_events, Unavailable):
        return own_events
    current = [e for e in own_events if clock.precedes(e.key, e.at)]
    if current and current[-1].mode == "review":
        return own_events
    prior = _earlier(ctx, epoch, clock)
    if isinstance(prior, Unavailable):
        return prior
    return _mode_events(ctx, prior + own)


def _admission(ctx: DeliveryContext, clock: Clock) -> Span | Outcome:
    epoch = _epoch_at(ctx, clock)
    if epoch is None:
        if ctx.request_act is None:
            return OLD_READER
        return Rejected(MARKER_BEFORE_MODE, "review/v1 request before source bootstrap")
    if isinstance(epoch, (Rejected, Unavailable)):
        return epoch
    span = _span(ctx, epoch)
    if isinstance(span, Unavailable):
        return span
    own = _until_t(span, clock)
    modes = _mode_history(ctx, epoch, own, clock)
    if isinstance(modes, Unavailable):
        return modes
    admission = admit(ctx.request_act, modes, clock)
    if isinstance(admission, Refused):
        return Rejected(ADMISSION, admission.reason)
    if isinstance(admission, Unavailable):
        return admission
    if admission.reader != "review":
        return OLD_READER
    return own


def _pinned_policy(ctx: DeliveryContext, span: Span, clock: Clock) -> PolicySet | Outcome:
    if ctx.request is None:
        return Rejected(NO_MANIFEST, "review/v1 without manifest in approved commit")
    if ctx.request.product != ctx.product:
        return Rejected(
            REQUEST_BINDING,
            f"manifest names {ctx.request.product}, delivered {ctx.product}",
        )
    pin = ctx.request.policy
    if (pin.repo, pin.branch) != (ctx.source.repo, ctx.source.branch):
        return Rejected(POLICY_SOURCE, f"pin points to {pin.repo}@{pin.branch}")
    seen = [a for a in span if clock.precedes(a.key, a.at)]
    if not seen:
        return Unavailable("no activation before T in epoch range")
    if pin.activation_commit != seen[-1].merge_commit:
        return Rejected(POLICY_CHANGED, f"active at T is {seen[-1].merge_commit}")
    policy = ctx.policy_sets.get(seen[-1].merge_commit, Unavailable("set not loaded"))
    if isinstance(policy, Unavailable):
        return policy
    if dict(pin.files_sha256) != dict(policy.files_sha256):
        return Rejected(MIXED_POLICY, "pin files_sha256 ≠ activation set")
    return policy


def _legacy_verdict(ctx: DeliveryContext) -> Outcome:
    """Consumer's old code verdict, computed before iteration."""
    if ctx.legacy is None:
        return Unavailable("old check verdict not computed")
    return ctx.legacy


def _decide(ctx: DeliveryContext, clock: Clock) -> Outcome:
    span = _admission(ctx, clock)
    if span == OLD_READER:
        return _legacy_verdict(ctx)
    if not isinstance(span, tuple):
        return span
    policy = _pinned_policy(ctx, span, clock)
    if not isinstance(policy, PolicySet):
        return policy
    effective = act_facts.effective(ctx.facts, clock)
    if isinstance(effective, Unavailable):
        return effective
    assert ctx.request is not None
    return decide(
        request=ctx.request,
        head_sha=ctx.head_sha,
        delivery=ctx.delivery,
        effective=effective,
        head_self_hashes=ctx.head_self_hashes,
        policy=policy,
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run --group governance pytest tests/test_act_check.py tests/test_act_*.py -v`
Expected: PASS. Without group: `uv run pytest tests/ -q` — `act_*` tests with steward
`SKIPPED (steward)`, collection without errors.

- [ ] **Step 5: Commit**

```bash
git add governance/act_check.py tests/test_act_check.py tests/act_cases_facts.py
git commit -m "feat(act): full delivery check at time T — epoch, admission, pin, D1–D3"
```

### Task 12a: Trusted context — `df-trust` root, perimeter, epoch ranges

**Files:**
- Create: `governance/act_trust.py` (binding, `df-trust` snapshot, self-reports, ruleset,
  `allow_rebase_merge`, anchor times, ranges and sets ≤ T)
- Create: `governance/act_journal.py` (perimeter event log for consumer; **not** in
  `act_premerge` chain — imports `df/`)
- Create: `governance/act_context.py` (delivery decision on top of trusted context — shared
  by Task 13 and Task 14)
- Create: `governance/act_identity.py` (identity of the judged object — revision b1)
- Create: `governance/act_journal_wire.py` (narrow journal client for `act_premerge`, without `df/` —
  revision b1)
- Modify: `governance/act_perimeter.py` — Part A marker files are removed (`marker_path`,
  `_marked_epoch`, `_write_marker`, `record_violation`, `blocked`, `PerimeterError`): mechanism
  replaced by event log (spec A rev 16 §6.3); `Violation`, `permissions_refusal` remain
- Modify: `tests/test_act_perimeter.py` — marker tests removed (rows `:26–112`, `:151–162`),
  `permissions_refusal` tests remain
- Test: `tests/test_act_trust.py`, `tests/test_act_journal.py`, `tests/test_act_context.py`,
  `tests/test_act_identity.py`, `tests/test_act_journal_wire.py`

**Interfaces:**
- Consumes: Tasks 1, 2, 4, 9 (`parse_source`, `parse_journal`, `check_transition`,
  `parse_policy_set`, `permissions_refusal`, `Violation`), 11a (`act_facts`), 11b (`act_anon`),
  12 (`ActivationView`, `DeliveryContext`, `check_delivery`); installer stage 2a —
  `df.publisher.perimeter` (`create_db`, `open_db`, `admit`, `record_violation`,
  `perimeter_status`, `EpochSource`, `Snapshot`), `df.publisher.request.parse`,
  `df.perimeter_client` (`status`, `sudo_call`, `RootId`, `TrustView`), `df.stage2_config.TrustBinding`.
- Produces (`act_trust`):
  `BINDING_PATH = Path("/etc/df/trust.toml")`; `Binding(host, df_trust_repository_id,
  df_trust_full_name, df_trust_branch, approval_policy_repository_id, transport)`;
  `parse_binding(text) -> Binding` (`TrustError`); `load_binding(path=None, *,
  owner_uid=0) -> Binding | None | Unavailable` (`None` — file absent; mode consumers
  read this as «mode not set», not legacy — revision b1, B1-5; `path=None` —
  `BINDING_PATH` at time of call);
  `TrustRoot(host, repository_id, branch, snapshot_sha)` with `.id_tuple`;
  `TrustSnapshot(root, full_name, source, epochs)`;
  `read_trust_snapshot(anon, binding) -> TrustSnapshot | Unavailable`;
  `Credential(label, gh_config_dir=None, token=None)`; `credentials(env, *, agent_dir, merge_dir=None)`;
  `gh_get(cred, path) -> Fact[object]` (self-report from credential);
  `Readers(anon, as_credential)`, `default_readers()`;
  `Journal` (protocol: `status(snap) -> "clear" | "blocked" | STALE | Unavailable`,
  `record(snap, source, detail) -> Unavailable | None`); `STALE = "stale_snapshot"`;
  `Trust(snapshot, unverified: tuple[str, ...])` + properties `source`, `epochs`, `root`;
  `load_trust(readers, binding, journal, *, creds) -> Trust | Unavailable` (journal required —
  revision b1);
  `load_anchor_times(anon, trust, t) -> dict[str, datetime | Unavailable]`;
  `load_ranges(anon, trust, anchor_at, t, journal) -> tuple[dict[int, Span | Unavailable],
  dict[str, PolicySet | Unavailable]] | Unavailable`;
  `policy_set(anon, source, activation: ActivationFact) -> PolicySet | Unavailable`;
  `current_activation(trust, ranges) -> ActivationView | Unavailable`;
  `PRE_MIGRATION`; `product_mode(trust, ranges, sets, product, now) -> str | Unavailable`
  (`PRE_MIGRATION` | `merge` | `review`; entry deletion, `review → merge` rollback, unread
  required history — `Unavailable`).
- Produces (`act_journal`): `ForgeEpochs(reread)` (implementation of `df.publisher.perimeter.EpochSource`
  on top of `read_trust_snapshot` — connected by installer stage 3, handoff in report);
  `DevJournal(state_home, run_id, reread, policy_repository_id)`; `InstalledJournal(df_run_id)`;
  `journal_for(*, state_home, run_id, reread, env, policy_repository_id) -> Journal | Unavailable`
  (R-5; id approval-policy — from binding, B1-18).
- Produces (`act_context`): `delivery_verdict(readers, trust, journal, *, product, pr, paths,
  request, request_act, head_sha, facts_transport, self_hashes, legacy) -> tuple[Outcome,
  DeliveryView | None]`.

Required `load_trust` checks before **every** decision, in order (spec A rev 16 §6.1–6.3;
any unavailable required read → `Unavailable` without perimeter event):
1. Binding (`load_binding`; not env, not CLI, not working tree) → `read_trust_snapshot`:
   `repositories/{df_trust_repository_id}` (name = `df_trust_full_name`, `private: false`),
   `repositories/{approval_policy_repository_id}` (name = `APPROVAL_POLICY_REPO` from snapshot `source.env`),
   head of **pinned** branch (`branches/{df_trust_branch}`; default branch not
   read), first-parent traversal to root (≤ 500 links), `epochs.yaml` versions via
   `contents?ref=<link>`: first — exactly one open epoch 1 with anchor `BOOTSTRAP_ACTIVATION`,
   each next — `check_transition`; file deletion after appearance — journal violation.
   Snapshot SHA — in `TrustRoot`. `act_source.load_source()` not called.
2. Perimeter event journal (required at every consumer, including `act_premerge` — narrow
   client `act_journal_wire`, revision b1): `blocked` → `Unavailable`; `STALE` → re-read snapshot and
   retry (at most three snapshots).
3. Self-report of **every** process credential (`credentials`: agent profile, actual merge profile,
   `GH_TOKEN`, `GITHUB_TOKEN`; duplicates — once; with Task 11c — also `profile:history`) on **both** trust repos:
   `permissions_refusal` → `Violation` (for any credential, overrides others' `Unavailable`) →
   event + `Unavailable`; otherwise `Unavailable` → `Unavailable` without event.
4. Ruleset of pinned branch of each trust repo: rule types ⊇ {`deletion`,
   `non_fast_forward`, `pull_request`}, otherwise violation (naming repo); `bypass_actors` not
   read and «no bypass» conclusion not made (#33).
5. `allow_rebase_merge` for `approval-policy` (anonymously; with Task 11c — history token if
   configured): four states (section «Owner
   decisions», item 1); `None`/no key → `Trust.unverified = ("allow_rebase_merge",)`.

`load_anchor_times(t)`: anchor time of **every** epoch — `merged_at` from `read_activation` (#19);
unavailable time — `Unavailable` value that only blocks the decision depending on it (e7;
revision b1, B1-10: admission with `merge`/no entry requires prior epoch mode history).
`load_ranges(t)`: history of all epochs with anchor `≤ t`; `HistoryBreak` in range of **any** epoch —
perimeter event + `Unavailable` (§6.3; revision b1 removed the closed-epoch exception); policy
sets — **only** for activations with `merged_at ≤ t` (set after T is not read: §6, §8.1 #5); set
bytes — from the same `merge_commit` and verified against steward `files_sha256` (mixing → `Unavailable`,
#32); file absent in activation (O3) → `Unavailable`.

Call order: historical delivery — `load_trust` → `load_anchor_times(merged_at)` →
`load_ranges(merged_at)` (done by `delivery_verdict`); open PR (`act_node`, `act_premerge`)
— same with `t = now`, current activation = `current_activation`, current product mode —
`product_mode` (Task 14 `live_policy`): without binding, on deleted entry, rollback or
unread history — `Unavailable` and stop, not legacy (revision b1, B1-5; binding — precondition
of Part B deployment).

- [ ] **Step 1: Write the failing tests**

`tests/test_act_trust.py`:

```python
"""Trusted context (spec A rev 16 §6.1–6.5; acceptance #19, 28, 29, 33–36, 39, 45)."""

from __future__ import annotations

import base64
import hashlib
import os
from pathlib import Path

import pytest

pytest.importorskip("steward")

from steward.approvalfacts import v3  # noqa: E402

from governance import act_facts, act_source, act_trust  # noqa: E402
from governance.act_epochs import Epoch  # noqa: E402
from governance.act_time import Unavailable, parse_ts  # noqa: E402
from governance.facts import Fact, Outcome, unavailable  # noqa: E402

DT = "owner/df-trust"
AP = "owner/approval-policy"
BOOT = "b" * 40
C0, C1, C2 = "0" * 40, "1" * 40, "2" * 40
SOURCE_ENV = (
    f"APPROVAL_POLICY_REPO={AP}\nAPPROVAL_POLICY_BRANCH=main\n"
    f"BOOTSTRAP_ACTIVATION={BOOT}\nPOLICY_ADMINS=owner\n"
)
J1 = f"schema: approval-policy-epochs/v1\nepochs:\n  - epoch: 1\n    anchor: {BOOT}\n"
J2 = (
    "schema: approval-policy-epochs/v1\nepochs:\n"
    f"  - epoch: 1\n    anchor: {BOOT}\n    last_confirmed: {BOOT}\n"
    "    valid_until: '2026-10-20T00:00:00Z'\n    closed_reason: x\n"
    f"  - epoch: 2\n    anchor: {'c' * 40}\n"
)
BINDING_TOML = (
    'schema = "df/trust/v1"\nhost = "github.com"\ndf_trust_repository_id = 11\n'
    f'df_trust_full_name = "{DT}"\ndf_trust_branch = "main"\n'
    'approval_policy_repository_id = 22\ntransport = "public"\n'
)


def _file(text: str) -> dict:
    raw = text.encode()
    oid = hashlib.sha1(b"blob %d\x00" % len(raw) + raw).hexdigest()
    return {"type": "file", "encoding": "base64",
            "content": base64.b64encode(raw).decode(), "sha": oid}


class Anon:
    """Stand anonymous transport: path → (status, body); path journal."""

    def __init__(self, routes: dict[str, tuple[int, object]]) -> None:
        self.routes = routes
        self.sent: list[str] = []

    def send(self, request: v3.Request) -> v3.Response:
        self.sent.append(request.path)
        if request.path not in self.routes:
            return v3.Response(None, error="stand: unexpected")
        status, body = self.routes[request.path]
        return v3.Response(status, body=body)


def trust_routes(*journals: str | None, rules: list[str] | None = None,
                 rebase: object = None, rebase_present: bool = True) -> dict:
    chain = [C0, C1, C2][: len(journals)]
    routes: dict[str, tuple[int, object]] = {
        "repositories/11": (200, {"full_name": DT, "private": False}),
        "repositories/22": (200, {"full_name": AP, "private": False}),
        f"repos/{DT}/branches/main": (200, {"commit": {"sha": chain[-1]}}),
        f"repos/{DT}/contents/source.env?ref={chain[-1]}": (200, _file(SOURCE_ENV)),
    }
    for i, sha in enumerate(chain):
        parents = [{"sha": chain[i - 1]}] if i else []
        routes[f"repos/{DT}/commits/{sha}"] = (200, {"sha": sha, "parents": parents})
        text = journals[i]
        routes[f"repos/{DT}/contents/epochs.yaml?ref={sha}"] = (
            (404, {"message": "Not Found"}) if text is None else (200, _file(text))
        )
    kinds = rules if rules is not None else ["deletion", "non_fast_forward", "pull_request"]
    for repo in (DT, AP):
        routes[f"repos/{repo}/rules/branches/main"] = (200, [{"type": k} for k in kinds])
    repo_body: dict = {"full_name": AP}
    if rebase_present:
        repo_body["allow_rebase_merge"] = rebase
    routes[f"repos/{AP}"] = (200, repo_body)
    return routes


def binding() -> act_trust.Binding:
    return act_trust.parse_binding(BINDING_TOML)


class Journal:
    def __init__(self, states: list[object] | None = None) -> None:
        self.states = states or ["clear"]
        self.records: list[tuple[str, str]] = []

    def status(self, snap: act_trust.TrustSnapshot) -> object:
        return self.states.pop(0) if len(self.states) > 1 else self.states[0]

    def record(self, snap: act_trust.TrustSnapshot, source: str, detail: str) -> None:
        self.records.append((source, detail))


def _perms(push: object = False) -> dict:
    return {"permissions": {"push": push, "maintain": False, "admin": False}}


def as_credential(answers: dict[tuple[str, str], Fact[object]]):
    def read(cred: act_trust.Credential, path: str) -> Fact[object]:
        return answers.get((cred.label, path), Fact(Outcome.FOUND, _perms(), "ok"))

    return read


AGENT = act_trust.Credential("profile:agent", gh_config_dir=Path("/x/review"))


def load(routes: dict, journal: Journal | None = None, creds=(AGENT,), answers=None):
    readers = act_trust.Readers(Anon(routes), as_credential(answers or {}))
    return act_trust.load_trust(readers, binding(), journal or Journal(), creds=creds)


# --- binding (R-6; without R-1 — revision b1) -----------------------------------


def test_binding_parse_agrees_with_installer() -> None:
    from df.stage2_config import parse_trust

    ours, theirs = binding(), parse_trust(BINDING_TOML)
    assert (ours.host, ours.df_trust_repository_id, ours.df_trust_full_name,
            ours.df_trust_branch, ours.approval_policy_repository_id) == (
        theirs.host, theirs.df_trust_repository_id, theirs.df_trust_full_name,
        theirs.df_trust_branch, theirs.approval_policy_repository_id)


@pytest.mark.parametrize(
    ("text", "match"),
    [(BINDING_TOML.replace('"public"', '"private"'), "only transport"),
     (BINDING_TOML + "extra = 1\n", "keys"),
     (BINDING_TOML.replace("df_trust_repository_id = 11", "df_trust_repository_id = 0"),
      "positive integers")],
    ids=["transport", "keys", "ids"],
)
def test_binding_rejects_bad_text(text: str, match: str) -> None:
    with pytest.raises(act_trust.TrustError, match=match):
        act_trust.parse_binding(text)


def test_binding_absent_is_none(tmp_path: Path) -> None:
    assert act_trust.load_binding(tmp_path / "trust.toml", owner_uid=os.getuid()) is None


def test_binding_symlink_or_foreign_owner_refused(tmp_path: Path) -> None:
    real = tmp_path / "real.toml"
    real.write_text(BINDING_TOML, encoding="utf-8")
    link = tmp_path / "trust.toml"
    link.symlink_to(real)
    assert isinstance(act_trust.load_binding(link, owner_uid=os.getuid()), Unavailable)
    foreign = act_trust.load_binding(real, owner_uid=os.getuid() + 1)
    assert isinstance(foreign, Unavailable) and "not root file" in foreign.reason
    assert isinstance(act_trust.load_binding(real, owner_uid=os.getuid()), act_trust.Binding)


# --- df-trust snapshot (§6.1 p. 1, §6.5, #45) --------------------------------


def test_snapshot_reads_both_files_from_one_sha() -> None:
    anon = Anon(trust_routes(None, J1, J2))
    snap = act_trust.read_trust_snapshot(anon, binding())
    assert isinstance(snap, act_trust.TrustSnapshot)
    assert snap.root == act_trust.TrustRoot("github.com", 11, "main", C2)
    assert [e.epoch for e in snap.epochs] == [1, 2]
    assert snap.source.bootstrap_activation == BOOT
    assert f"repos/{DT}/contents/source.env?ref={C2}" in anon.sent
    assert not any("default_branch" in p for p in anon.sent)


def test_rewritten_closed_epoch_in_history_unavailable() -> None:
    """Acceptance #45: any mutation except atomic close."""
    broken = J2.replace(f"anchor: {BOOT}\n    last", f"anchor: {'d' * 40}\n    last")
    snap = act_trust.read_trust_snapshot(Anon(trust_routes(J1, broken)), binding())
    assert isinstance(snap, Unavailable) and "invalid journal transition" in snap.reason


def test_first_version_must_be_bootstrap() -> None:
    snap = act_trust.read_trust_snapshot(Anon(trust_routes(J2)), binding())
    assert isinstance(snap, Unavailable) and "not bootstrap" in snap.reason


def test_journal_deleted_after_appearing_unavailable() -> None:
    snap = act_trust.read_trust_snapshot(Anon(trust_routes(J1, None)), binding())
    assert isinstance(snap, Unavailable) and "epochs.yaml deleted" in snap.reason


@pytest.mark.parametrize(
    ("patch", "reason"),
    [({"repositories/11": (200, {"full_name": "evil/df-trust", "private": False})},
      "binding —"),
     ({"repositories/11": (200, {"full_name": DT, "private": True})}, "public only"),
     ({"repositories/22": (200, {"full_name": "evil/approval-policy", "private": False})},
      "binding —")],
    ids=["df_trust_name", "private_root", "policy_name"],
)
def test_root_substitution_refused(patch: dict, reason: str) -> None:
    """§6.5: different repository_id/name, private root, source.env pointing to another source."""
    routes = {**trust_routes(None, J1), **patch}
    got = act_trust.read_trust_snapshot(Anon(routes), binding())
    assert isinstance(got, Unavailable) and reason in got.reason


def test_branch_head_unreadable_is_unavailable() -> None:
    """b4: forge response not 200 — `_get` refuses with path and code."""
    routes = {**trust_routes(None, J1), f"repos/{DT}/branches/main": (500, None)}
    got = act_trust.read_trust_snapshot(Anon(routes), binding())
    assert isinstance(got, Unavailable) and "branches/main: HTTP 500" in got.reason


def test_branch_head_not_named_is_unavailable() -> None:
    """b4: branch response without head SHA — snapshot not read further."""
    routes = {**trust_routes(None, J1), f"repos/{DT}/branches/main": (200, {"commit": {}})}
    got = act_trust.read_trust_snapshot(Anon(routes), binding())
    assert isinstance(got, Unavailable) and "main head not read" in got.reason


def test_commit_answer_for_other_sha_unavailable() -> None:
    """b4: response about a different commit in first-parent chain — `_chain` refuses."""
    routes = trust_routes(J1, J1)
    routes[f"repos/{DT}/commits/{C1}"] = (200, {"sha": C0, "parents": []})
    got = act_trust.read_trust_snapshot(Anon(routes), binding())
    assert isinstance(got, Unavailable) and "response about wrong commit" in got.reason


def test_gh_get_failures_are_unavailable(monkeypatch) -> None:
    """b4: `gh api` failed / response not JSON — `Unavailable` with path and credential."""
    class Done:
        def __init__(self, rc, out="", err=""):
            self.returncode, self.stdout, self.stderr = rc, out, err

    cred = act_trust.Credential("profile:agent", gh_config_dir=Path("/x/review"))
    monkeypatch.setattr(act_trust.subprocess, "run", lambda *a, **k: Done(1, err="boom"))
    failed = act_trust.gh_get(cred, "repos/o/p")
    assert failed.outcome is Outcome.UNAVAILABLE and "(profile:agent): boom" in failed.detail
    monkeypatch.setattr(act_trust.subprocess, "run", lambda *a, **k: Done(0, out="{"))
    garbled = act_trust.gh_get(cred, "repos/o/p")
    assert garbled.outcome is Outcome.UNAVAILABLE and "response not JSON" in garbled.detail


def test_unreadable_history_version_unavailable() -> None:
    routes = trust_routes(None, J1)
    routes[f"repos/{DT}/contents/epochs.yaml?ref={C0}"] = (403, {"message": "rate"})
    assert isinstance(act_trust.read_trust_snapshot(Anon(routes), binding()), Unavailable)


def test_load_source_not_called(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden() -> None:
        raise AssertionError("load_source in decision path")

    monkeypatch.setattr(act_source, "load_source", forbidden)
    assert isinstance(load(trust_routes(None, J1)), act_trust.Trust)


# --- perimeter (§6.2 b, §6.3) -----------------------------------------------


def test_clean_trust_carries_root_and_premise() -> None:
    trust = load(trust_routes(None, J1, rebase=None), Journal())
    assert isinstance(trust, act_trust.Trust)
    assert trust.root.snapshot_sha == C1
    assert trust.unverified == ("allow_rebase_merge",)


def test_blocked_journal_blocks() -> None:
    """Acceptance #36: perimeter event preserves block."""
    got = load(trust_routes(None, J1), Journal(["blocked"]))
    assert isinstance(got, Unavailable) and "perimeter blocked" in got.reason


def test_stale_snapshot_reloads() -> None:
    journal = Journal([act_trust.STALE, "clear"])
    got = load(trust_routes(None, J1), journal)
    assert isinstance(got, act_trust.Trust)
    assert journal.states == ["clear"]  # STALE consumed: snapshot re-read


def test_token_with_push_records_and_blocks() -> None:
    """Acceptance #29, #34 (discovering consumer)."""
    journal = Journal()
    tok = act_trust.Credential("env:GH_TOKEN", token="t")
    answers = {("env:GH_TOKEN", f"repos/{AP}"): Fact(Outcome.FOUND, _perms(True), "ok")}
    got = load(trust_routes(None, J1), journal, creds=(AGENT, tok), answers=answers)
    assert isinstance(got, Unavailable) and got.reason.startswith("perimeter violation: ")
    assert journal.records[0][0] == "approval-policy"
    assert journal.records[0][1].startswith("env:GH_TOKEN on ")


def test_merge_profile_with_push_on_df_trust() -> None:
    """P5-2: review profile clean, merge profile with push on df-trust."""
    journal = Journal()
    merge = act_trust.Credential("profile:merge", gh_config_dir=Path("/x/merge"))
    answers = {("profile:merge", f"repos/{DT}"): Fact(Outcome.FOUND, _perms(True), "ok")}
    got = load(trust_routes(None, J1), journal, creds=(AGENT, merge), answers=answers)
    assert isinstance(got, Unavailable) and journal.records[0][0] == "df-trust"
    assert journal.records[0][1].startswith("profile:merge on ")


def test_violation_wins_over_other_unavailable() -> None:
    journal = Journal()
    tok = act_trust.Credential("env:GH_TOKEN", token="t")
    answers = {
        ("profile:agent", f"repos/{AP}"): unavailable("404"),
        ("env:GH_TOKEN", f"repos/{DT}"): Fact(Outcome.FOUND, _perms(True), "ok"),
    }
    load(trust_routes(None, J1), journal, creds=(AGENT, tok), answers=answers)
    assert journal.records and journal.records[0][0] == "df-trust"


def test_self_report_404_is_unavailable_without_record() -> None:
    journal = Journal()
    answers = {("profile:agent", f"repos/{DT}"): unavailable("HTTP 404")}
    got = load(trust_routes(None, J1), journal, answers=answers)
    assert isinstance(got, Unavailable) and journal.records == []
    assert got.reason.startswith("self-report profile:agent")


def test_ruleset_without_pull_request_is_violation() -> None:
    journal = Journal()
    got = load(trust_routes(None, J1, rules=["deletion", "non_fast_forward"]), journal)
    assert isinstance(got, Unavailable) and journal.records and "no rules" in journal.records[0][1]


def test_missing_bypass_field_not_read() -> None:
    """Acceptance #33: runtime does not conclude «no bypass» — field not requested."""
    anon = Anon(trust_routes(None, J1))
    act_trust.load_trust(act_trust.Readers(anon, as_credential({})), binding(), Journal(),
                         creds=(AGENT,))
    assert not any("rulesets" in p or "bypass" in p for p in anon.sent)


def test_issue_signal_not_part_of_protocol() -> None:
    """Acceptance #39: issues not read at all."""
    anon = Anon(trust_routes(None, J1))
    act_trust.load_trust(act_trust.Readers(anon, as_credential({})), binding(), Journal(),
                         creds=(AGENT,))
    assert not any("/issues" in p for p in anon.sent)


def test_rebase_false_is_verified() -> None:
    trust = load(trust_routes(None, J1, rebase=False), Journal())
    assert trust.unverified == ()


def test_rebase_true_is_violation() -> None:
    journal = Journal()
    assert isinstance(load(trust_routes(None, J1, rebase=True), journal), Unavailable)
    assert journal.records and journal.records[0][1].endswith("allow_rebase_merge = true")


@pytest.mark.parametrize("present", [True, False])
def test_rebase_hidden_is_unverified_premise(present: bool) -> None:
    trust = load(trust_routes(None, J1, rebase=None, rebase_present=present), Journal())
    assert isinstance(trust, act_trust.Trust)  # type — before accessing fields (B3-11)
    assert trust.unverified == ("allow_rebase_merge",)


@pytest.mark.parametrize("answer", [(500, {"m": "x"}), (200, []), (200, {"allow_rebase_merge": "false"})])
def test_rebase_unreadable_is_unavailable(answer: tuple) -> None:
    journal = Journal()
    routes = trust_routes(None, J1)
    routes[f"repos/{AP}"] = answer
    assert isinstance(load(routes, journal), Unavailable) and journal.records == []


def test_credentials_deduplicate_and_list_what_process_holds(tmp_path: Path) -> None:
    review = tmp_path / "review"
    got = act_trust.credentials(
        {"GH_TOKEN": "a", "GITHUB_TOKEN": "a"}, agent_dir=review, merge_dir=review
    )
    assert [c.label for c in got] == ["profile:agent", "env:GH_TOKEN"]


# --- anchors and ranges (#19, #28, e7, §6; no R-4 — revision b1) ------------


def _trust(epochs: tuple[Epoch, ...], source_repo: str = AP, branch: str = "main",
           anchor: str = BOOT) -> act_trust.Trust:
    snap = act_trust.TrustSnapshot(
        act_trust.TrustRoot("github.com", 11, "main", C1), DT,
        act_source.SourceV2(source_repo, branch, anchor, frozenset({"owner"})), epochs,
    )
    return act_trust.Trust(snap, ())


def _activation(sha: str, at: str) -> act_facts.ActivationFact:
    return act_facts.ActivationFact(1, sha, parse_ts(at), {})


def test_anchor_time_from_activation_not_commit_date(monkeypatch) -> None:
    """Acceptance #19: anchor time — PR merged_at, not commit date."""
    monkeypatch.setattr(
        act_facts, "activation", lambda t, s, sha: _activation(sha, "2026-10-12T08:00:00Z")
    )
    times = act_trust.load_anchor_times(Anon({}), _trust((Epoch(1, BOOT),)),
                                        parse_ts("2026-10-12T10:00:00Z"))
    assert times == {BOOT: parse_ts("2026-10-12T08:00:00Z")}


def test_old_anchor_unavailable_is_kept_not_blocking(monkeypatch) -> None:
    """e7 + B1-10: all anchors are read; unavailable old one — value, not refusal."""
    def activation(t, s, sha):  # noqa: ANN001
        if sha == BOOT:
            return Unavailable("object_missing")
        return _activation(sha, "2026-10-12T08:00:00Z")

    monkeypatch.setattr(act_facts, "activation", activation)
    epochs = (Epoch(1, BOOT, BOOT, "2026-10-11T00:00:00Z", "x"), Epoch(2, "c" * 40))
    times = act_trust.load_anchor_times(Anon({}), _trust(epochs),
                                        parse_ts("2026-10-12T10:00:00Z"))
    assert isinstance(times[BOOT], Unavailable)
    assert times["c" * 40] == parse_ts("2026-10-12T08:00:00Z")


def _history_case(name: str) -> tuple[dict, act_trust.Trust]:
    import json

    root = Path(__file__).resolve().parent.parent
    spec = json.loads((root / "contracts/approval-facts/v3/vectors/history" / name)
                      .read_text("utf-8"))
    epochs = (Epoch(1, spec["anchor"]),)
    return spec, _trust(epochs, spec["repo"], spec["branch"], spec["anchor"])


@pytest.mark.parametrize(
    "name",
    ["rebase_multi_commit.json", "rebase_multi_commit_unassociated.json", "direct_push.json"],
)
def test_history_violation_records_event(name: str) -> None:
    """Acceptance #28 (multi-commit rebase-merge), #21 (direct push): HistoryViolation
    of open epoch → perimeter event, Unavailable."""
    spec, trust = _history_case(name)
    journal = Journal()
    got = act_trust.load_ranges(
        v3.replay_transport(spec["transport"]), trust,
        {spec["anchor"]: parse_ts("2026-01-01T00:00:00Z")},
        parse_ts("2027-01-01T00:00:00Z"), journal,
    )
    assert isinstance(got, Unavailable) and journal.records[0][0] == "approval-policy"
    assert got.reason.startswith("perimeter violation")


def test_single_commit_rebase_merge_not_detected(monkeypatch) -> None:
    """Acceptance #28, limit: single-commit rebase-merge accepted as squash."""
    spec, trust = _history_case("rebase_single_commit_accepted.json")
    monkeypatch.setattr(act_trust, "policy_set", lambda anon, source, a: Unavailable("stub"))
    journal = Journal()
    got = act_trust.load_ranges(
        v3.replay_transport(spec["transport"]), trust,
        {spec["anchor"]: parse_ts("2026-01-01T00:00:00Z")},
        parse_ts("2027-01-01T00:00:00Z"), journal,
    )
    assert not isinstance(got, Unavailable) and journal.records == []
    assert isinstance(got[0][1], tuple)


def test_closed_epoch_break_registers_event(monkeypatch) -> None:
    """§6.3 (revision b1, B1-4): history format violation in CLOSED
    confirmed epoch range — also a perimeter event and refusal."""
    monkeypatch.setattr(act_facts, "history",
                        lambda t, s, a, u: act_facts.HistoryBreak("commit_without_pr: x")
                        if u else (act_facts.ActivationFact(1, a, parse_ts("2026-10-12T08:00:00Z"), {}),))
    monkeypatch.setattr(act_trust, "policy_set", lambda anon, source, a: Unavailable("stub"))
    epochs = (Epoch(1, BOOT, BOOT, "2026-10-11T00:00:00Z", "x"), Epoch(2, "c" * 40))
    journal = Journal()
    got = act_trust.load_ranges(
        Anon({}), _trust(epochs),
        {BOOT: parse_ts("2026-10-01T00:00:00Z"), "c" * 40: parse_ts("2026-10-12T08:00:00Z")},
        parse_ts("2026-10-12T10:00:00Z"), journal,
    )
    assert isinstance(got, Unavailable)
    assert journal.records == [("approval-policy", "commit_without_pr: x")]


def test_unknown_anchor_time_makes_range_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(act_facts, "history", lambda t, s, a, u: pytest.fail("read"))
    got = act_trust.load_ranges(Anon({}), _trust((Epoch(1, BOOT),)),
                                {BOOT: Unavailable("object_missing")},
                                parse_ts("2026-10-12T10:00:00Z"), Journal())
    assert isinstance(got[0][1], Unavailable)
    assert got[0][1].reason == "epoch 1 anchor: object_missing"


# --- current product mode (§10; revision b1, B1-5) --------------------------


def _set(mode: str | None) -> object:
    from governance.act_policy import parse_policy_set
    from tests.act_cases import FILES

    modes = f"  owner/p: {mode}\n" if mode else "  owner/other: merge\n"
    return parse_policy_set(BOOT, {**FILES, "policy/modes.yaml":
                                   ("schema: approval-policy-modes/v1\nmodes:\n" + modes).encode()})


def _view(name: str, hms: str):
    from governance.act_check import ActivationView

    sha = f"{name:0<40}"
    return ActivationView(("activation", sha), sha, parse_ts(f"2026-10-12T{hms}Z"))


def _mode(modes: list[str | None], *, epochs=None, ranges=None):
    views = [_view(f"p{i}", f"0{i}:00:00") for i in range(len(modes))]
    sets = {v.merge_commit: _set(m) for v, m in zip(views, modes)}
    trust = _trust(epochs or (Epoch(1, views[0].merge_commit),))
    return act_trust.product_mode(trust, ranges or {1: tuple(views)}, sets, "owner/p",
                                  parse_ts("2026-10-12T12:00:00Z"))


def test_mode_never_entered_is_pre_migration() -> None:
    assert _mode([None, None]) == act_trust.PRE_MIGRATION


def test_current_activation_is_last_of_open_epoch_or_unavailable() -> None:
    """B3-2: «current activation» — last activation of OPEN epoch; empty or
    unread open epoch — `Unavailable`, not activation of closed one."""
    v0, v1, v2 = _view("p0", "01:00:00"), _view("p1", "02:00:00"), _view("p2", "03:00:00")
    epochs = (Epoch(1, v0.merge_commit, v0.merge_commit, "2026-10-12T02:30:00Z", "x"),
              Epoch(2, v2.merge_commit))
    trust = _trust(epochs)
    assert act_trust.current_activation(trust, {1: (v0, v1), 2: (v2,)}) == v2
    empty = act_trust.current_activation(trust, {1: (v0, v1), 2: ()})
    assert isinstance(empty, Unavailable) and empty.reason == "no activations in open epoch"
    assert isinstance(act_trust.current_activation(
        trust, {1: (v0, v1), 2: Unavailable("x")}), Unavailable)


def test_mode_current_values() -> None:
    assert _mode([None, "merge"]) == "merge"
    assert _mode([None, "merge", "review"]) == "review"


@pytest.mark.parametrize(("modes", "reason"), [
    (["merge", None], "deleted after first entry"),
    (["review", None], "deleted after first entry"),
    (["merge", "review", "merge"], "reverse switch review → merge"),
], ids=["merge_removed", "review_removed", "rolled_back"])
def test_mode_removed_or_rolled_back_is_unavailable(modes: list, reason: str) -> None:
    got = _mode(modes)
    assert isinstance(got, Unavailable) and reason in got.reason


def test_mode_history_with_unread_set_is_unavailable() -> None:
    """b4: activation set in mode history not read — `_modes` refuses."""
    views = [_view("p0", "00:00:00"), _view("p1", "01:00:00")]
    sets = {views[0].merge_commit: _set("merge")}  # no set for p1
    got = act_trust.product_mode(_trust((Epoch(1, views[0].merge_commit),)),
                                 {1: tuple(views)}, sets, "owner/p",
                                 parse_ts("2026-10-12T12:00:00Z"))
    assert isinstance(got, Unavailable) and got.reason.startswith(f"set {views[1].merge_commit[:12]}")


def test_mode_needs_prior_epoch_unless_review() -> None:
    v1, v2 = _view("p0", "01:00:00"), _view("p1", "02:00:00")
    epochs = (Epoch(1, v1.merge_commit, v1.merge_commit, "2026-10-12T01:30:00Z", "x"),
              Epoch(2, v2.merge_commit))
    sets = {v1.merge_commit: _set("review"), v2.merge_commit: _set("merge")}
    now = parse_ts("2026-10-12T12:00:00Z")
    gone = {1: Unavailable("object_missing"), 2: (v2,)}
    got = act_trust.product_mode(_trust(epochs), gone, sets, "owner/p", now)
    assert isinstance(got, Unavailable) and got.reason.startswith("mode history, epoch 1")
    full = {1: (v1,), 2: (v2,)}
    assert isinstance(act_trust.product_mode(_trust(epochs), full, sets, "owner/p", now),
                      Unavailable)  # review in E1, merge in E2 — rollback across epoch boundary
    sets[v2.merge_commit] = _set("review")
    assert act_trust.product_mode(_trust(epochs), gone, sets, "owner/p", now) == "review"


def test_history_read_failure_no_event(monkeypatch) -> None:
    monkeypatch.setattr(act_facts, "history", lambda t, s, a, u: Unavailable("http: 403"))
    journal = Journal()
    got = act_trust.load_ranges(Anon({}), _trust((Epoch(1, BOOT),)),
                                {BOOT: parse_ts("2026-10-12T08:00:00Z")},
                                parse_ts("2026-10-12T10:00:00Z"), journal)
    assert isinstance(got[0][1], Unavailable) and journal.records == []


def test_policy_sets_after_t_not_loaded(monkeypatch) -> None:
    acts = (_activation(BOOT, "2026-10-12T08:00:00Z"),
            _activation("e" * 40, "2026-10-12T11:00:00Z"))
    monkeypatch.setattr(act_facts, "history", lambda t, s, a, u: acts)
    loaded: list[str] = []
    monkeypatch.setattr(act_trust, "policy_set",
                        lambda anon, source, a: loaded.append(a.merge_commit) or Unavailable("x"))
    act_trust.load_ranges(Anon({}), _trust((Epoch(1, BOOT),)),
                          {BOOT: parse_ts("2026-10-12T08:00:00Z")},
                          parse_ts("2026-10-12T10:00:00Z"), Journal())
    assert loaded == [BOOT]


def _policy_routes(files: dict[str, str], commit: str) -> dict:
    return {f"repos/{AP}/contents/{name}?ref={commit}": (200, _file(text))
            for name, text in files.items()}


POLICY = {
    "policy/approvers.env": "AUTHORIZED_APPROVER_ACCOUNTS=alice\n"
                            "AUTHORIZED_MERGER_ACCOUNTS=df-reviewer[bot]\n",
    "policy/modes.yaml": "schema: approval-policy-modes/v1\nmodes:\n  owner/p: review\n",
    "policy/actors.yaml": "version: 1\nhuman_identities: [github:alice]\n"
                          "agent_identities: [github:df-reviewer]\n",
}


def _fact(files: dict[str, str]) -> act_facts.ActivationFact:
    digests = {k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()}
    return act_facts.ActivationFact(1, BOOT, parse_ts("2026-10-12T08:00:00Z"), digests)


def test_policy_set_from_one_commit() -> None:
    got = act_trust.policy_set(Anon(_policy_routes(POLICY, BOOT)),
                               _trust((Epoch(1, BOOT),)).source, _fact(POLICY))
    assert not isinstance(got, Unavailable) and got.modes == {"owner/p": "review"}


def test_policy_bytes_not_matching_activation_is_mixing() -> None:
    """Acceptance #32 for reader: bytes differ from what steward computed."""
    other = {**POLICY, "policy/modes.yaml": POLICY["policy/modes.yaml"] + "# x\n"}
    got = act_trust.policy_set(Anon(_policy_routes(other, BOOT)),
                               _trust((Epoch(1, BOOT),)).source, _fact(POLICY))
    assert isinstance(got, Unavailable) and got.reason.startswith("version mixing")


def test_activation_without_actors_file_unavailable() -> None:
    """O3: absent file not in files_sha256 → set incomplete."""
    partial = {k: v for k, v in POLICY.items() if k != "policy/actors.yaml"}
    got = act_trust.policy_set(Anon(_policy_routes(POLICY, BOOT)),
                               _trust((Epoch(1, BOOT),)).source, _fact(partial))
    assert isinstance(got, Unavailable) and got.reason.endswith(": no policy/actors.yaml")
```

`tests/test_act_journal.py` (perimeter event log in dev mode — same storage as stage 2a publisher;
installer client tested by substituting `sudo_call`):

```python
"""Consumer perimeter event log (spec A rev 16 §6.3; R-5)."""

from __future__ import annotations

import json
from pathlib import Path

from df.publisher import request as preq
from governance import act_journal, act_trust
from governance.act_epochs import Epoch
from governance.act_source import SourceV2
from governance.act_time import Unavailable

ROOT = act_trust.TrustRoot("github.com", 11, "main", "1" * 40)


def snap(epoch: int = 1, sha: str = "1" * 40) -> act_trust.TrustSnapshot:
    epochs = tuple(Epoch(i, "a" * 40) for i in range(1, epoch + 1))
    root = act_trust.TrustRoot("github.com", 11, "main", sha)
    return act_trust.TrustSnapshot(root, "owner/df-trust",
                                   SourceV2("owner/ap", "main", "a" * 40, frozenset({"o"})),
                                   epochs)


class Head:
    """Stand epoch source: current root snapshot or unavailability."""

    def __init__(self, current: object) -> None:
        self.current = current

    def __call__(self) -> object:
        return self.current


POLICY_ID = 22


def journal(tmp_path: Path, head: Head) -> act_journal.DevJournal:
    return act_journal.DevJournal(tmp_path.resolve(), "run-1", head, POLICY_ID)


def test_event_names_the_violated_repository(tmp_path: Path) -> None:
    """B1-18: approval-policy role event carries the approval-policy id, not df-trust."""
    import sqlite3

    j = journal(tmp_path, Head(snap(1)))
    j.record(snap(1), "approval-policy", "push by token")
    j.record(snap(1), "df-trust", "push by merge profile")
    db = j.layout.perimeter_dir / "events.sqlite"
    rows = sqlite3.connect(db).execute(
        "SELECT violated_role, violated_repository_id FROM events ORDER BY event_id"
    ).fetchall()
    assert rows == [("approval-policy", POLICY_ID), ("df-trust", 11)]


def test_clear_then_blocked_then_new_epoch(tmp_path: Path) -> None:
    head = Head(snap(1))
    j = journal(tmp_path, head)
    assert j.status(snap(1)) == "clear"
    assert j.record(snap(1), "approval-policy", "push by token") is None
    assert j.status(snap(1)) == "blocked"
    head.current = snap(2, "2" * 40)
    assert j.status(snap(2, "2" * 40)) == "clear"


def test_pending_blocks_until_epochs_known(tmp_path: Path) -> None:
    """Acceptance #36: epoch journal unavailable at registration → pending, blocks."""
    head = Head(Unavailable("df-trust: 403"))
    j = journal(tmp_path, head)
    assert j.record(snap(1), "df-trust", "x") is None
    assert isinstance(j.status(snap(1)), Unavailable)
    head.current = snap(1)
    assert j.status(snap(1)) == "blocked"  # pending resolved with epoch 1, blocks
    head.current = snap(2, "2" * 40)
    assert j.status(snap(2, "2" * 40)) == "clear"


def test_stale_snapshot_reported(tmp_path: Path) -> None:
    head = Head(snap(1, "2" * 40))
    assert journal(tmp_path, head).status(snap(1)) == act_trust.STALE


def test_corrupted_store_blocks(tmp_path: Path) -> None:
    """Part A notes item 12: corrupted store — fail-closed, new epoch does not clear."""
    head = Head(snap(1))
    j = journal(tmp_path, head)
    j.status(snap(1))
    db = j.layout.perimeter_dir / "events.sqlite"
    db.write_bytes(b"not a database")
    got = j.status(snap(1))
    assert isinstance(got, Unavailable) and got.reason.startswith("perimeter journal (dev): ")
    head.current = snap(2, "2" * 40)
    assert isinstance(j.status(snap(2, "2" * 40)), Unavailable)


def test_status_answer_about_other_snapshot_unavailable() -> None:
    """B3-6: journal response is not about the decision snapshot (different sha or epoch) — not `clear`."""
    for result in ({"state": "clear", "snapshot_sha": "9" * 40, "last_epoch": 1},
                   {"state": "clear", "snapshot_sha": "1" * 40, "last_epoch": 2}):
        got = act_journal._status_of(preq.Response("done", None, result), snap(1))
        assert isinstance(got, Unavailable) and got.reason == "perimeter: response is not about the decision snapshot"
    clear = {"state": "clear", "snapshot_sha": "1" * 40, "last_epoch": 1}
    assert act_journal._status_of(preq.Response("done", None, clear), snap(1)) == "clear"
    odd = act_journal._status_of(preq.Response("done", "x", {"state": "odd"}), snap(1))
    assert isinstance(odd, Unavailable) and odd.reason == "perimeter: x"


def test_forge_epochs_refuse_other_root() -> None:
    """b4: epoch source responds only about its own root."""
    epochs = act_journal.ForgeEpochs(Head(snap(1)))
    other = epochs.head(("github.com", 99, "main"))
    assert isinstance(other, act_journal.store.Unavailable) and other.reason == "root_mismatch"
    gone = act_journal.ForgeEpochs(Head(Unavailable("403")))
    lost = gone.head(ROOT.id_tuple)
    assert isinstance(lost, act_journal.store.Unavailable) and lost.reason == "df-trust: 403"


def test_dev_record_refused_by_store_is_unavailable(tmp_path: Path, monkeypatch) -> None:
    """b4: store refused to record event — `Unavailable` with its reason."""
    j = journal(tmp_path, Head(snap(1)))
    j.status(snap(1))

    def refuse(*a, **k):
        raise act_journal.store.Unavailable("integrity")

    monkeypatch.setattr(act_journal.store, "record_violation", refuse)
    got = j.record(snap(1), "df-trust", "x")
    assert isinstance(got, Unavailable) and got.reason == "perimeter journal (dev): integrity"


def test_installed_record_refused_is_unavailable(monkeypatch) -> None:
    """b4: publisher rejected the event — `Unavailable` with outcome and reason."""
    def call(data: bytes, layout=None, *, operation: str, timeout: float = 60.0) -> bytes:
        resp = {"schema": "df/publisher-response/v1", "outcome": "refused",
                "reason": "busy", "result": {}, "evidence": {}}
        return (json.dumps(resp) + "\n").encode()

    monkeypatch.setattr(act_journal.perimeter_client, "sudo_call", call)
    got = act_journal.InstalledJournal("run-7").record(snap(1), "df-trust", "x")
    assert isinstance(got, Unavailable) and got.reason == "record-violation: refused: busy"


def test_deleted_store_with_marker_is_lost(tmp_path: Path) -> None:
    head = Head(snap(1))
    j = journal(tmp_path, head)
    j.status(snap(1))
    (j.layout.perimeter_dir / "events.sqlite").unlink()
    got = j.status(snap(1))
    assert isinstance(got, Unavailable) and "lost" in got.reason


def test_installed_journal_requires_df_run(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(act_journal, "_publisher_present", lambda: True)
    got = act_journal.journal_for(state_home=tmp_path, run_id="r", reread=Head(snap()),
                                  env={}, policy_repository_id=POLICY_ID)
    assert isinstance(got, Unavailable) and "DF_RUN_ID" in got.reason
    dev = act_journal.journal_for(state_home=tmp_path, run_id="r", reread=Head(snap()),
                                  env={"DF_RUN_ID": "run-7"}, policy_repository_id=POLICY_ID)
    assert isinstance(dev, act_journal.InstalledJournal)


def test_dev_journal_without_publisher(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(act_journal, "_publisher_present", lambda: False)
    got = act_journal.journal_for(state_home=tmp_path, run_id="r", reread=Head(snap()),
                                  env={"DF_RUN_ID": "ignored"}, policy_repository_id=POLICY_ID)
    assert isinstance(got, act_journal.DevJournal)


def test_installed_record_sends_publisher_request(monkeypatch) -> None:
    sent: list[tuple[bytes, str]] = []

    def call(data: bytes, layout=None, *, operation: str, timeout: float = 60.0) -> bytes:
        sent.append((data, operation))
        resp = {"schema": "df/publisher-response/v1", "outcome": "done", "reason": None,
                "result": {"event_id": 1, "state": "registered", "epoch": 1},
                "evidence": {}}
        return (json.dumps(resp) + "\n").encode()

    monkeypatch.setattr(act_journal.perimeter_client, "sudo_call", call)
    assert act_journal.InstalledJournal("run-7").record(snap(1), "df-trust", "x") is None
    data, op = sent[0]
    req = preq.parse("record-violation", data)
    assert op == "record-violation" and req.fields["source"] == "df-trust"
```

`tests/test_act_context.py`:

```python
"""Delivery decision over trusted context (shared entry for Task 13/14)."""

from __future__ import annotations

import pytest

pytest.importorskip("steward")

from governance import act_context, act_facts, act_trust  # noqa: E402
from governance.act_check import LegacyAccepted  # noqa: E402
from governance.act_decision import Accepted, DeliveryView, WaitingDelivery  # noqa: E402
from governance.act_epochs import Epoch  # noqa: E402
from governance.act_policy import parse_policy_set  # noqa: E402
from governance.act_time import Unavailable, parse_ts  # noqa: E402
from tests.act_cases_facts import (  # noqa: E402
    HEAD,
    PATH,
    act,
    context,
    policy_files,
    sha,
    ts,
)

NOT_MERGED = DeliveryView(False, None, None, None, None, None, False, {})


def _trust(ctx) -> act_trust.Trust:
    snap = act_trust.TrustSnapshot(act_trust.TrustRoot("github.com", 11, "main", "1" * 40),
                                   "owner/df-trust", ctx.source, ctx.epochs)
    return act_trust.Trust(snap, ())


def _wire(monkeypatch, ctx, *, merged: bool = True) -> None:
    delivery = ctx.delivery if merged else NOT_MERGED
    monkeypatch.setattr(act_facts, "read",
                        lambda t, repo, pr, paths: (delivery, ctx.facts if merged else None))
    monkeypatch.setattr(act_trust, "load_anchor_times", lambda anon, trust, t: dict(ctx.anchor_at))
    monkeypatch.setattr(act_trust, "load_ranges",
                        lambda anon, trust, anchors, t, journal: (dict(ctx.ranges),
                                                                  dict(ctx.policy_sets)))


def _verdict(ctx, **kw):
    readers = act_trust.Readers(object(), lambda c, p: None)
    args = dict(product=ctx.product, pr=7, paths=[PATH], request=ctx.request,
                request_act=ctx.request_act, head_sha=HEAD, facts_transport=object(),
                self_hashes=lambda: dict(ctx.head_self_hashes), legacy=None)
    args.update(kw)
    return act_context.delivery_verdict(readers, _trust(ctx), None, **args)


def test_happy_path(monkeypatch) -> None:
    ctx = context()
    _wire(monkeypatch, ctx)
    outcome, delivery = _verdict(ctx)
    assert isinstance(outcome, Accepted) and delivery is ctx.delivery


def test_not_merged_waits_without_reading_ranges(monkeypatch) -> None:
    ctx = context()
    _wire(monkeypatch, ctx, merged=False)
    monkeypatch.setattr(act_trust, "load_ranges", lambda *a: pytest.fail("ranges"))
    assert _verdict(ctx)[0] == WaitingDelivery()


def test_legacy_computed_only_for_unmarked(monkeypatch) -> None:
    ctx = context(modes={sha("p1"): "merge"}, request_act=None)
    _wire(monkeypatch, ctx)
    calls: list[int] = []
    outcome, _ = _verdict(ctx, request=None, request_act=None,
                          legacy=lambda: calls.append(1) or LegacyAccepted("bob"))
    assert outcome == LegacyAccepted("bob") and calls == [1]


def test_unavailable_self_hash_is_unavailable(monkeypatch) -> None:
    ctx = context()
    _wire(monkeypatch, ctx)
    got = _verdict(ctx, self_hashes=lambda: Unavailable("hash not computed"))[0]
    assert isinstance(got, Unavailable) and got.reason == "hash not computed"


def test_ranges_unavailable_is_unavailable(monkeypatch) -> None:
    ctx = context(ranges={1: (act("p1", "08:00:00"),)})
    _wire(monkeypatch, ctx)
    monkeypatch.setattr(act_trust, "load_ranges", lambda *a: Unavailable("history"))
    got = _verdict(ctx)[0]
    assert isinstance(got, Unavailable) and got.reason == "history"


def test_loader_supplies_prior_epochs_for_merge_admission(monkeypatch) -> None:
    """B1-10: at `merge` at T, admission requires epoch 1 history — the real
    loader (`load_anchor_times` + `load_ranges`) provides it; before — Unavailable."""
    p0, p1 = sha("p0"), sha("p1")
    epochs = (Epoch(1, p0, p0, ts("07:00:00"), "gap"), Epoch(2, p1))
    times = {p0: parse_ts(ts("06:00:00")), p1: parse_ts(ts("08:00:00"))}
    monkeypatch.setattr(act_facts, "activation",
                        lambda t, s, c: act_facts.ActivationFact(1, c, times[c], {}))
    monkeypatch.setattr(act_facts, "history",
                        lambda t, s, a, u: (act_facts.ActivationFact(1, a, times[a], {}),))
    monkeypatch.setattr(act_trust, "policy_set", lambda anon, s, a: parse_policy_set(
        a.merge_commit, policy_files("merge", ("alice",))))
    ctx = context(request_act=None)
    monkeypatch.setattr(act_facts, "read", lambda t, repo, pr, paths: (ctx.delivery, ctx.facts))
    snap = act_trust.TrustSnapshot(act_trust.TrustRoot("github.com", 11, "main", "1" * 40),
                                   "owner/df-trust", ctx.source, epochs)
    outcome, _ = act_context.delivery_verdict(
        act_trust.Readers(object(), lambda c, p: None), act_trust.Trust(snap, ()), None,
        product=ctx.product, pr=7, paths=[], request=None, request_act=None, head_sha=HEAD,
        facts_transport=object(), self_hashes=lambda: {}, legacy=lambda: LegacyAccepted("bob"),
    )
    assert outcome == LegacyAccepted("bob")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --group governance pytest tests/test_act_trust.py tests/test_act_journal.py tests/test_act_context.py -v`
Expected: FAIL — `ImportError: cannot import name 'act_trust' from 'governance'`.

- [ ] **Step 3: Write `act_trust`**

```python
"""Trusted decision context: `df-trust` root, perimeter, epochs (spec A rev 16 §6).

Before EVERY decision: binding `/etc/df/trust.toml` → `df-trust` snapshot
(SHA fixed; `source.env` and all versions of `epochs.yaml` — from it) →
perimeter event journal (if passed) → self-report of every credential →
ruleset of both trust repos → `allow_rebase_merge`; then lazily — anchor
times and epoch ranges with sets ≤ T. Unavailable required read —
`Unavailable` without event; event — only for a confirmed violation.
`act_source.load_source()` (devtools file) is not called here (§6.5).

Module in the merge wiring chain (`act_premerge`): only `governance/act_*`,
`governance/facts`, `ssot_env`, stdlib. Perimeter journal — protocol
`Journal`; implementations (`act_journal`) pull `df/` and are not imported here.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import quote

from governance import act_facts
from governance.act_anon import AnonTransport, contents_bytes
from governance.act_check import ActivationView
from governance.act_epochs import Epoch, JournalError, check_transition, parse_journal
from governance.act_perimeter import Violation, permissions_refusal
from governance.act_policy import (
    POLICY_FILES,
    PolicyError,
    PolicySet,
    mode_for,
    parse_policy_set,
)
from governance.act_source import SourceError, SourceV2, parse_source
from governance.act_time import Unavailable
from governance.facts import Fact, Outcome, unavailable

BINDING_PATH = Path("/etc/df/trust.toml")
BINDING_SCHEMA = "df/trust/v1"
SUPPORTED_HOST = "github.com"
JOURNAL_FILE = "epochs.yaml"
SOURCE_FILE = "source.env"
MAX_CHAIN = 500
MAX_BINDING = 64 << 10
STALE = "stale_snapshot"
REQUIRED_RULES = frozenset({"deletion", "non_fast_forward", "pull_request"})
REBASE_PREMISE = "allow_rebase_merge"
_BINDING_KEYS = (
    "host",
    "df_trust_repository_id",
    "df_trust_full_name",
    "df_trust_branch",
    "approval_policy_repository_id",
    "transport",
)
Span = tuple[ActivationView, ...]


class TrustError(ValueError):
    """Trust root binding is unreadable — configuration refusal."""


@dataclass(frozen=True)
class Binding:
    """Protected binding `/etc/df/trust.toml` (spec B §3.7; R-6)."""

    host: str
    df_trust_repository_id: int
    df_trust_full_name: str
    df_trust_branch: str
    approval_policy_repository_id: int
    transport: str


@dataclass(frozen=True)
class TrustRoot:
    """Identity and snapshot of the trust root — in evidence of every decision."""

    host: str
    repository_id: int
    branch: str
    snapshot_sha: str

    @property
    def id_tuple(self) -> tuple[str, int, str]:
        """Perimeter event journal namespace (spec §6.3)."""
        return (self.host, self.repository_id, self.branch)


@dataclass(frozen=True)
class TrustSnapshot:
    """`source.env` and epoch journal from ONE fixed snapshot."""

    root: TrustRoot
    full_name: str
    source: SourceV2
    epochs: tuple[Epoch, ...]


@dataclass(frozen=True)
class Trust:
    """Trusted decision context; `unverified` — unverified preconditions."""

    snapshot: TrustSnapshot
    unverified: tuple[str, ...]

    @property
    def source(self) -> SourceV2:
        return self.snapshot.source

    @property
    def epochs(self) -> tuple[Epoch, ...]:
        return self.snapshot.epochs

    @property
    def root(self) -> TrustRoot:
        return self.snapshot.root


@dataclass(frozen=True)
class Credential:
    """Credential the process HOLDS: `gh` profile or environment token."""

    label: str
    gh_config_dir: Path | None = None
    token: str | None = None


class Journal(Protocol):
    """Installation perimeter event log (implementations — `act_journal`)."""

    def status(self, snap: TrustSnapshot) -> str | Unavailable:
        """`clear` | `blocked` | `STALE` (snapshot moved) | unavailable."""
        ...

    def record(self, snap: TrustSnapshot, source: str, detail: str) -> Unavailable | None:
        """Register a violation; epoch number assigned by writer."""
        ...


@dataclass(frozen=True)
class Readers:
    """Injectable reads: anonymous REST and GET on behalf of credential."""

    anon: Any
    as_credential: Callable[[Credential, str], Fact[object]]


def default_readers() -> Readers:
    """Live reads: `AnonTransport` and `gh api` under credential."""
    return Readers(AnonTransport(), gh_get)


# --- binding -------------------------------------------------------------------


def parse_binding(text: str) -> Binding:
    """Strict parse of `trust.toml` (same keys as `df.stage2_config`)."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise TrustError(f"trust.toml not TOML: {exc}") from exc
    if data.get("schema") != BINDING_SCHEMA:
        raise TrustError(f"trust.toml: schema is not {BINDING_SCHEMA}")
    if set(data) - {"schema"} != set(_BINDING_KEYS):
        raise TrustError(f"trust.toml: keys {sorted(data)}, required {list(_BINDING_KEYS)}")
    ids = ("df_trust_repository_id", "approval_policy_repository_id")
    if any(type(data[k]) is not int or data[k] <= 0 for k in ids):
        raise TrustError("trust.toml: repository_id — positive integers only")
    texts = ("host", "df_trust_full_name", "df_trust_branch")
    if any(not isinstance(data[k], str) or not data[k] for k in texts):
        raise TrustError("trust.toml: host/name/branch — non-empty strings")
    if data["transport"] != "public":
        raise TrustError("trust.toml: v1 supports only transport = \"public\"")
    return Binding(**{k: data[k] for k in _BINDING_KEYS})


def load_binding(
    path: Path | None = None, *, owner_uid: int = 0
) -> Binding | None | Unavailable:
    """Binding: regular file, no symlinks, owner `owner_uid`, not writable
    by group/all. File absent — `None` (product mode not set, not
    legacy — revision b1); anything else — `Unavailable`.

    `path=None` — `BINDING_PATH`, read at call time (tests replace the
    module attribute so that a developer machine with a real binding does
    not send them to the network)."""
    path = BINDING_PATH if path is None else path
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except FileNotFoundError:
        return None
    except OSError as exc:
        return Unavailable(f"binding {path}: {exc}")
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != owner_uid or st.st_mode & 0o022:
            return Unavailable(f"binding {path}: not root file without group/all write")
        raw = os.read(fd, MAX_BINDING + 1)
    except OSError as exc:
        return Unavailable(f"binding {path}: {exc}")
    finally:
        os.close(fd)
    try:
        return parse_binding(raw.decode("utf-8"))
    except (TrustError, UnicodeDecodeError) as exc:
        return Unavailable(f"binding {path}: {exc}")


# --- df-trust snapshot -----------------------------------------------------------


def _get(anon: Any, path: str) -> dict | list | Unavailable:
    from steward.approvalfacts.v3 import Request

    resp = anon.send(Request("GET", path))
    if resp.status != 200 or not isinstance(resp.body, (dict, list)):
        return Unavailable(f"{path}: HTTP {resp.status} {resp.error or ''}".rstrip())
    return resp.body


def _repo_path(full_name: str) -> str:
    owner, _, name = full_name.partition("/")
    return f"repos/{quote(owner, safe='')}/{quote(name, safe='')}"


def _named(anon: Any, repo_id: int, expected: str) -> str | Unavailable:
    body = _get(anon, f"repositories/{repo_id}")
    if isinstance(body, Unavailable):
        return body
    if not isinstance(body, dict) or body.get("full_name") != expected:
        got = body.get("full_name") if isinstance(body, dict) else body
        return Unavailable(f"repositories/{repo_id}: {got!r}, binding — {expected!r}")
    if body.get("private") is not False:
        return Unavailable(f"{expected}: v1 reads only public trust sources")
    return expected


def _chain(anon: Any, repo: str, head: str) -> list[str] | Unavailable:
    """First-parent from `head` to root; links from root to head."""
    chain: list[str] = []
    sha: str | None = head
    while sha is not None:
        if len(chain) == MAX_CHAIN:
            return Unavailable(f"{repo}: chain longer than {MAX_CHAIN}")
        body = _get(anon, f"{_repo_path(repo)}/commits/{sha}")
        if isinstance(body, Unavailable):
            return body
        parents = body.get("parents") if isinstance(body, dict) else None
        if not isinstance(body, dict) or body.get("sha") != sha or not isinstance(parents, list):
            return Unavailable(f"{repo}@{sha[:12]}: response is for wrong commit")
        chain.append(sha)
        first = parents[0].get("sha") if parents and isinstance(parents[0], dict) else None
        sha = first if isinstance(first, str) else None
    return chain[::-1]


def _journal_versions(
    anon: Any, repo: str, chain: Sequence[str]
) -> list[tuple[Epoch, ...]] | Unavailable:
    versions: list[tuple[Epoch, ...]] = []
    last: bytes | None = None
    for sha in chain:
        raw = contents_bytes(anon, repo, JOURNAL_FILE, sha)
        if isinstance(raw, Unavailable):
            return raw
        if raw is None:
            if versions:
                return Unavailable(f"{repo}@{sha[:12]}: {JOURNAL_FILE} deleted")
            continue
        if raw == last:
            continue
        try:
            versions.append(parse_journal(raw.decode("utf-8")))
        except (JournalError, UnicodeDecodeError) as exc:
            return Unavailable(f"{repo}@{sha[:12]}: {exc}")
        last = raw
    return versions


def _checked_epochs(
    versions: list[tuple[Epoch, ...]], source: SourceV2
) -> tuple[Epoch, ...] | Unavailable:
    if not versions:
        return Unavailable(f"snapshot has no {JOURNAL_FILE}")
    first = versions[0]
    if len(first) != 1 or first[0].closed or first[0].anchor != source.bootstrap_activation:
        return Unavailable("first journal version is not bootstrap with BOOTSTRAP_ACTIVATION")
    try:
        for prev, new in zip(versions, versions[1:]):
            check_transition(prev, new)
    except JournalError as exc:
        return Unavailable(f"disallowed journal transition: {exc}")
    return versions[-1]


def read_trust_snapshot(anon: Any, binding: Binding) -> TrustSnapshot | Unavailable:
    """Snapshot of pinned `df-trust` branch (§6.1 item 1): everything — from one SHA."""
    if binding.host != SUPPORTED_HOST:
        return Unavailable(f"binding: host {binding.host!r} not supported by v1")
    repo = _named(anon, binding.df_trust_repository_id, binding.df_trust_full_name)
    if isinstance(repo, Unavailable):
        return repo
    branch = quote(binding.df_trust_branch, safe="")
    body = _get(anon, f"{_repo_path(repo)}/branches/{branch}")
    if isinstance(body, Unavailable):
        return body
    commit = body.get("commit") if isinstance(body, dict) else None
    head = commit.get("sha") if isinstance(commit, dict) else None
    if not isinstance(head, str) or len(head) != 40:
        return Unavailable(f"{repo}: {binding.df_trust_branch} head not read")
    raw_source = contents_bytes(anon, repo, SOURCE_FILE, head)
    if not isinstance(raw_source, bytes):
        return raw_source or Unavailable(f"{repo}@{head[:12]}: no {SOURCE_FILE}")
    try:
        source = parse_source(raw_source.decode("utf-8"))
    except (SourceError, UnicodeDecodeError) as exc:
        return Unavailable(f"{repo}@{head[:12]}: {exc}")
    policy = _named(anon, binding.approval_policy_repository_id, source.repo)
    if isinstance(policy, Unavailable):
        return policy
    chain = _chain(anon, repo, head)
    if isinstance(chain, Unavailable):
        return chain
    versions = _journal_versions(anon, repo, chain)
    if isinstance(versions, Unavailable):
        return versions
    epochs = _checked_epochs(versions, source)
    if isinstance(epochs, Unavailable):
        return epochs
    root = TrustRoot(
        binding.host, binding.df_trust_repository_id, binding.df_trust_branch, head
    )
    return TrustSnapshot(root, repo, source, epochs)


# --- perimeter -------------------------------------------------------------------


def gh_get(cred: Credential, path: str) -> Fact[object]:
    """`gh api <path>` using THIS EXACT credential: env tokens are removed
    so the profile is not substituted by someone else's token."""
    env = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN")}
    if cred.token is not None:
        env["GH_TOKEN"] = cred.token
    if cred.gh_config_dir is not None:
        env["GH_CONFIG_DIR"] = str(cred.gh_config_dir)
    try:
        done = subprocess.run(
            ["gh", "api", path], env=env, capture_output=True, text=True,
            timeout=60, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return unavailable(f"gh api {path} ({cred.label}): {exc}")
    if done.returncode != 0:
        return unavailable(f"gh api {path} ({cred.label}): {done.stderr.strip()[:200]}")
    try:
        return Fact(Outcome.FOUND, json.loads(done.stdout), "ok")
    except ValueError:
        return unavailable(f"gh api {path} ({cred.label}): response not JSON")


def credentials(
    env: Mapping[str, str], *, agent_dir: Path, merge_dir: Path | None = None
) -> tuple[Credential, ...]:
    """What the process holds (not what is declared): agent profile, merge profile,
    `GH_TOKEN`, `GITHUB_TOKEN`; duplicates — once."""
    found = [Credential("profile:agent", gh_config_dir=agent_dir)]
    if merge_dir is not None and merge_dir.resolve() != agent_dir.resolve():
        found.append(Credential("profile:merge", gh_config_dir=merge_dir))
    for var in ("GH_TOKEN", "GITHUB_TOKEN"):
        token = env.get(var)
        if token and all(c.token != token for c in found):
            found.append(Credential(f"env:{var}", token=token))
    return tuple(found)


def _roles(snap: TrustSnapshot) -> tuple[tuple[str, str], ...]:
    return (("approval-policy", snap.source.repo), ("df-trust", snap.full_name))


Found = tuple[str, str] | Unavailable | None
"""Violation `(repo role, detail)`, unavailability or clean."""


def _self_report(readers: Readers, creds: Sequence[Credential], snap: TrustSnapshot) -> Found:
    gap: Unavailable | None = None
    for cred in creds:
        for role, repo in _roles(snap):
            fact = readers.as_credential(cred, _repo_path(repo))
            body = fact.value if fact.outcome is Outcome.FOUND else None
            perms = body.get("permissions") if isinstance(body, dict) else None
            verdict = permissions_refusal(perms if isinstance(perms, dict) else None)
            if isinstance(verdict, Violation):
                return role, f"{cred.label} at {repo}: {verdict.detail}"
            if isinstance(verdict, Unavailable) and gap is None:
                gap = Unavailable(f"self-report {cred.label} at {repo}: {fact.detail or verdict.reason}")
    return gap


def _rulesets(anon: Any, snap: TrustSnapshot) -> Found:
    branches = {"approval-policy": snap.source.branch, "df-trust": snap.root.branch}
    for role, repo in _roles(snap):
        branch = quote(branches[role], safe="")
        body = _get(anon, f"{_repo_path(repo)}/rules/branches/{branch}")
        if isinstance(body, Unavailable):
            return body
        if not isinstance(body, list):
            return Unavailable(f"{repo}: branch rules — not a list")
        kinds = {r.get("type") for r in body if isinstance(r, dict)}
        if missing := sorted(REQUIRED_RULES - kinds):
            return role, f"{repo}@{branches[role]}: no rules {missing}"
    return None


def _rebase(anon: Any, snap: TrustSnapshot) -> Found | str:
    """Four states (owner decisions 13.10, item 1); `REBASE_PREMISE` — unverified."""
    body = _get(anon, _repo_path(snap.source.repo))
    if isinstance(body, Unavailable):
        return body
    if not isinstance(body, dict):
        return Unavailable(f"{snap.source.repo}: response is not an object")
    value = body.get("allow_rebase_merge")
    if value is None:
        return REBASE_PREMISE
    if value is True:
        return "approval-policy", f"{snap.source.repo}: allow_rebase_merge = true"
    if value is False:
        return None
    return Unavailable(f"{snap.source.repo}: allow_rebase_merge = {value!r}")


def _register(journal: Journal, snap: TrustSnapshot, found: tuple[str, str]) -> Unavailable:
    """Detected violation — perimeter journal event (§6.3), then refusal."""
    role, detail = found
    failed = journal.record(snap, role, detail)
    if failed is not None:
        return Unavailable(f"perimeter violation ({detail}); registration: {failed.reason}")
    return Unavailable(f"perimeter violation: {detail}")


def _snapshot_for_decision(
    readers: Readers, binding: Binding, journal: Journal
) -> TrustSnapshot | Unavailable:
    for _ in range(3):
        snap = read_trust_snapshot(readers.anon, binding)
        if isinstance(snap, Unavailable):
            return snap
        state = journal.status(snap)
        if state == STALE:
            continue
        if isinstance(state, Unavailable):
            return Unavailable(f"perimeter journal: {state.reason}")
        if state != "clear":
            return Unavailable(f"root {snap.root.id_tuple}: perimeter blocked (§6.3)")
        return snap
    return Unavailable("df-trust snapshot advances faster than perimeter check")


def load_trust(
    readers: Readers,
    binding: Binding,
    journal: Journal,
    *,
    creds: Sequence[Credential],
) -> Trust | Unavailable:
    """Required checks before decision (items 1–5 Task 12a), with early exit.

    Perimeter journal is required for EVERY consumer, including merge
    precheck (revision b1: `act_journal_wire`): a block registered by another
    consumer is taken into account, and a violation detected here is preserved."""
    snap = _snapshot_for_decision(readers, binding, journal)
    if isinstance(snap, Unavailable):
        return snap
    unverified: tuple[str, ...] = ()
    for check in (
        lambda: _self_report(readers, creds, snap),
        lambda: _rulesets(readers.anon, snap),
        lambda: _rebase(readers.anon, snap),
    ):
        found = check()
        if found == REBASE_PREMISE:
            unverified = (REBASE_PREMISE,)
        elif isinstance(found, Unavailable):
            return found
        elif isinstance(found, tuple):
            return _register(journal, snap, found)
    return Trust(snap, unverified)


# --- anchors, ranges, sets -----------------------------------------------------------


def load_anchor_times(anon: Any, trust: Trust, t: datetime) -> dict[str, datetime | Unavailable]:
    """Anchor time of EVERY epoch (`merged_at` of activation, #19).

    Not lazy (revision b1, B1-10): admission at `merge`/no record at T
    requires mode history of all prior epochs (`act_check._mode_history`),
    and those ranges are read from anchors. e7 is preserved differently:
    unavailable time of an old anchor is stored as `Unavailable` and only
    blocks the decision that depends on it (`_epoch_at` goes backwards from
    the new epoch and does not reach the old anchor if the new one already
    precedes T). `t` — for symmetry with `load_ranges` and future traversal
    limit; does not affect reads.
    """
    del t
    times: dict[str, datetime | Unavailable] = {}
    for epoch in reversed(trust.epochs):
        got = act_facts.activation(anon, trust.source, epoch.anchor)
        times[epoch.anchor] = got if isinstance(got, Unavailable) else got.merged_at
    return times


def policy_set(anon: Any, source: SourceV2, activation: act_facts.ActivationFact) -> PolicySet | Unavailable:
    """Activation set: bytes from its `merge_commit`, checked against `files_sha256`."""
    files: dict[str, bytes] = {}
    for name in POLICY_FILES:
        digest = activation.files_sha256.get(name)
        if digest is None:
            return Unavailable(f"activation {activation.merge_commit[:12]}: no {name}")
        raw = contents_bytes(anon, source.repo, name, activation.merge_commit)
        if not isinstance(raw, bytes):
            return raw or Unavailable(f"{name} in {activation.merge_commit[:12]} not found")
        if hashlib.sha256(raw).hexdigest() != digest:
            return Unavailable(f"version mixing: {name} ≠ files_sha256 of activation")
        files[name] = raw
    try:
        return parse_policy_set(activation.merge_commit, files)
    except PolicyError as exc:
        return Unavailable(f"set {activation.merge_commit[:12]}: {exc}")


def load_ranges(
    anon: Any,
    trust: Trust,
    anchor_at: Mapping[str, datetime | Unavailable],
    t: datetime,
    journal: Journal,
) -> tuple[dict[int, Span | Unavailable], dict[str, PolicySet | Unavailable]] | Unavailable:
    """Epoch ranges with anchor ≤ t and activation sets ≤ t (§6.4).

    History form violation in range of ANY epoch — perimeter event and
    refusal (§6.3; revision b1 removed the closed-epoch exception). Partially
    read range — `Unavailable` value: the decision will only use it if it
    depends on it (e5, e7). Epoch with unknown anchor time — `Unavailable`.
    """
    ranges: dict[int, Span | Unavailable] = {}
    sets: dict[str, PolicySet | Unavailable] = {}
    for epoch in trust.epochs:
        at = anchor_at.get(epoch.anchor, Unavailable("anchor time not loaded"))
        if isinstance(at, Unavailable):
            ranges[epoch.epoch] = Unavailable(f"epoch {epoch.epoch} anchor: {at.reason}")
            continue
        if at > t:
            continue
        got = act_facts.history(anon, trust.source, epoch.anchor, epoch.last_confirmed)
        if isinstance(got, act_facts.HistoryBreak):
            return _register(journal, trust.snapshot, ("approval-policy", got.reason))
        if isinstance(got, Unavailable):
            ranges[epoch.epoch] = got
            continue
        ranges[epoch.epoch] = tuple(
            ActivationView(("activation", a.merge_commit), a.merge_commit, a.merged_at)
            for a in got
        )
        for a in got:
            if a.merged_at <= t and a.merge_commit not in sets:
                sets[a.merge_commit] = policy_set(anon, trust.source, a)
    return ranges, sets


PRE_MIGRATION = "pre_migration"
"""No `ACT_MODE[P]` record in any activation — old path (§10, legacy epoch)."""


def _modes(
    span: Span, sets: Mapping[str, PolicySet | Unavailable], product: str, now: datetime
) -> list[str] | Unavailable:
    found: list[str] = []
    for a in span:
        if a.at > now:
            continue
        policy = sets.get(a.merge_commit, Unavailable("activation set not loaded"))
        if isinstance(policy, Unavailable):
            return Unavailable(f"set {a.merge_commit[:12]}: {policy.reason}")
        found.append(mode_for(policy, product) or "")
    return found


def product_mode(
    trust: Trust,
    ranges: Mapping[int, Span | Unavailable],
    sets: Mapping[str, PolicySet | Unavailable],
    product: str,
    now: datetime,
) -> str | Unavailable:
    """Product mode NOW based on mode history (§10): `PRE_MIGRATION` | `merge` | `review`.

    Not "current value": deletion of a record after the first one (`""`), reverse
    switch `review → merge`, and partially read required history — `Unavailable`,
    not legacy (revision b1, B1-5). Current `review` does not depend on prior
    epochs (e7); otherwise the history of all epochs is needed.
    """
    open_span = ranges.get(trust.epochs[-1].epoch, Unavailable("no open epoch range"))
    if isinstance(open_span, Unavailable):
        return Unavailable(f"mode history: {open_span.reason}")
    current = _modes(open_span, sets, product, now)
    if isinstance(current, Unavailable):
        return current
    if current and current[-1] == "review":
        return "review"
    history: list[str] = []
    for epoch in trust.epochs:
        span = ranges.get(epoch.epoch)
        if span is None:
            continue  # epoch anchor later than now — epoch has not started
        if isinstance(span, Unavailable):
            return Unavailable(f"mode history, epoch {epoch.epoch}: {span.reason}")
        got = _modes(span, sets, product, now)
        if isinstance(got, Unavailable):
            return got
        history.extend(got)
    entered = [i for i, m in enumerate(history) if m]
    if not entered:
        return PRE_MIGRATION
    tail = history[entered[0]:]
    if tail[-1] == "":
        return Unavailable(f"ACT_MODE[{product}] deleted after first record (§10 item 2)")
    if "review" in tail:
        return Unavailable(f"ACT_MODE[{product}]: reverse switch review → merge")
    return "merge"


def current_activation(
    trust: Trust, ranges: Mapping[int, Span | Unavailable]
) -> ActivationView | Unavailable:
    """Last activation of open epoch — for a live request (§6)."""
    span = ranges.get(trust.epochs[-1].epoch, Unavailable("open epoch range not read"))
    if isinstance(span, Unavailable):
        return span
    if not span:
        return Unavailable("no activations in open epoch")
    return span[-1]
```

- [ ] **Step 4: Write `act_journal`**

```python
"""Perimeter event journal for consumer (spec A rev 16 §6.3, spec B §6.1).

Store and state machine — installer stage 2a (`df.publisher.perimeter`). In
a `df` installation (publisher wrapper present) the consumer asks the publisher
(`df.perimeter_client`); without it — dev mode: same store at
`$XDG_STATE_HOME/darkfactory/perimeter/root/…`, without agent protection
guarantee (spec §6.3; plan decision R-5). Module does NOT enter `act_premerge` chain.
"""

from __future__ import annotations

import json
import os
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path

from df import perimeter_client
from df.paths import Layout, default_layout
from df.publisher import perimeter as store
from df.publisher import request as preq
from df.stage2_config import TrustBinding
from governance.act_time import Unavailable
from governance.act_trust import STALE, TrustSnapshot

DEV_ROOT = Path("darkfactory") / "perimeter" / "root"
Reread = Callable[[], TrustSnapshot | Unavailable]


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _publisher_present() -> bool:
    return (default_layout().libexec / "df-publish").exists()


class ForgeEpochs:
    """Publisher `EpochSource` over reading `df-trust` snapshot from the forge."""

    def __init__(self, reread: Reread) -> None:
        self._reread = reread

    def head(self, root: tuple[str, int, str]) -> store.Snapshot | store.Unavailable:
        snap = self._reread()
        if isinstance(snap, Unavailable):
            return store.Unavailable(f"df-trust: {snap.reason}")
        if snap.root.id_tuple != tuple(root):
            return store.Unavailable("root_mismatch")
        return store.Snapshot(snap.root.snapshot_sha, snap.epochs[-1].epoch)


def _root_id(snap: TrustSnapshot) -> dict[str, object]:
    host, repository_id, branch = snap.root.id_tuple
    return {"host": host, "repository_id": repository_id, "branch": branch}


def _status_of(resp: preq.Response, snap: TrustSnapshot) -> str | Unavailable:
    if resp.outcome == "stale_snapshot":
        return STALE
    result = resp.result
    state = result.get("state")
    if state not in ("blocked", "clear"):
        return Unavailable(f"perimeter: {result.get('reason') or resp.reason}")
    if (result.get("snapshot_sha"), result.get("last_epoch")) != (
        snap.root.snapshot_sha,
        snap.epochs[-1].epoch,
    ):
        return Unavailable("perimeter: response is not about the decision snapshot")
    return str(state)


class DevJournal:
    """Dev mode: stage 2a store in user directory."""

    def __init__(
        self, state_home: Path, run_id: str, reread: Reread, policy_repository_id: int
    ) -> None:
        base = (state_home / DEV_ROOT).resolve()
        base.mkdir(parents=True, exist_ok=True)
        self.layout = Layout(base)
        self.run_id = run_id
        self.epochs = ForgeEpochs(reread)
        # real approval-policy id from binding: publisher uses it to write
        # `violated_repository_id` of approval-policy role event (B1-18)
        self.policy_repository_id = policy_repository_id

    def _open(self) -> store.Db | Unavailable:
        try:
            self.layout.perimeter_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            store.create_db(self.layout)  # created | present; lost/integrity — exception
            return store.open_db(self.layout)
        except (store.Unavailable, OSError) as exc:
            return Unavailable(f"perimeter journal (dev): {getattr(exc, 'reason', exc)}")

    def _request(self, op: str, fields: Mapping[str, object]) -> preq.Request:
        data = {
            "schema": preq.REQUEST_SCHEMA,
            "request_id": f"perimeter-{uuid.uuid4().hex}",
            "run_id": self.run_id,
            **fields,
        }
        return preq.parse(op, json.dumps(data, sort_keys=True).encode("utf-8"))

    def status(self, snap: TrustSnapshot) -> str | Unavailable:
        req = self._request(
            "perimeter-status",
            {"root_id": _root_id(snap), "expected_snapshot_sha": snap.root.snapshot_sha},
        )
        db = self._open()
        if isinstance(db, Unavailable):
            return db
        with db:
            try:
                store.admit(db, self.epochs, snap.root.id_tuple)
            except store.Unavailable as exc:
                return Unavailable(f"perimeter journal (dev): {exc.reason}")
            resp = store.perimeter_status(db.conn, req, self.epochs)
        return _status_of(resp, snap)

    def record(self, snap: TrustSnapshot, source: str, detail: str) -> Unavailable | None:
        req = self._request(
            "record-violation",
            {"root_id": _root_id(snap), "source": source, "observed_at": _now(),
             "detail": detail[: preq.MAX_DETAIL]},
        )
        host, repository_id, branch = snap.root.id_tuple
        binding = TrustBinding(host, repository_id, snap.full_name, branch,
                               self.policy_repository_id, "public")
        db = self._open()
        if isinstance(db, Unavailable):
            return db
        with db:
            try:
                store.admit(db, self.epochs, snap.root.id_tuple)
                store.record_violation(
                    db.conn, os.getuid(), req, f"dev:{req.request_id}", self.epochs, binding
                )
            except store.Unavailable as exc:
                return Unavailable(f"perimeter journal (dev): {exc.reason}")
        return None


class InstalledJournal:
    """`df` installation: publisher operations `perimeter-status` / `record-violation`."""

    def __init__(self, df_run_id: str, layout: Layout | None = None) -> None:
        self.run_id = df_run_id
        self.layout = layout

    def status(self, snap: TrustSnapshot) -> str | Unavailable:
        moved: list[bool] = []

        def reload() -> perimeter_client.TrustView:
            moved.append(True)
            raise RuntimeError("df-trust snapshot moved — re-read trust")

        got = perimeter_client.status(
            self.run_id,
            perimeter_client.RootId(*snap.root.id_tuple),
            perimeter_client.TrustView(snap.root.snapshot_sha, snap.epochs[-1].epoch),
            reload=reload,
            layout=self.layout,
        )
        if moved:
            return STALE
        if got.state == "unavailable":
            return Unavailable(f"perimeter: {got.reason}")
        return got.state

    def record(self, snap: TrustSnapshot, source: str, detail: str) -> Unavailable | None:
        data = {
            "schema": preq.REQUEST_SCHEMA,
            "request_id": f"perimeter-{uuid.uuid4().hex}",
            "run_id": self.run_id,
            "root_id": _root_id(snap),
            "source": source,
            "observed_at": _now(),
            "detail": detail[: preq.MAX_DETAIL],
        }
        try:
            raw = perimeter_client.sudo_call(
                json.dumps(data, sort_keys=True).encode("utf-8"),
                self.layout,
                operation="record-violation",
            )
            resp = preq.parse_response(raw.decode("utf-8").strip())
        except (OSError, preq.BadResponse) as exc:
            return Unavailable(f"record-violation: {exc}")
        if resp.outcome != "done":
            return Unavailable(f"record-violation: {resp.outcome}: {resp.reason}")
        return None


def journal_for(
    *, state_home: Path, run_id: str, reread: Reread, env: Mapping[str, str],
    policy_repository_id: int,
) -> DevJournal | InstalledJournal | Unavailable:
    """Journal of this process (R-5): `df` installation — publisher; otherwise dev."""
    if _publisher_present():
        df_run = env.get("DF_RUN_ID")
        if not df_run:
            return Unavailable("perimeter: df installation without run context (DF_RUN_ID)")
        return InstalledJournal(df_run)
    return DevJournal(state_home, run_id, reread, policy_repository_id)
```

`preq.BadResponse` and `preq.MAX_DETAIL` — names from `df/publisher/request.py` (verified: `MAX_DETAIL = 4000`,
`BadResponse` caught by `perimeter_client._ask`).

- [ ] **Step 5: Write `act_context`**

```python
"""Delivery decision over trusted context (shared entry for Task 13, 14).

Order §5.5: delivery first — not merged → `WaitingDelivery`, nothing
else is read; then anchor times and ranges at `T = merged_at`,
old code verdict (only for a request without marker), `check_delivery`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from governance import act_facts, act_trust
from governance.act_check import (
    DeliveryContext,
    LegacyAccepted,
    Outcome,
    check_delivery,
)
from governance.act_decision import DeliveryView, Rejected, WaitingDelivery
from governance.act_request import NodeRequest
from governance.act_time import Unavailable, parse_ts


def delivery_verdict(
    readers: act_trust.Readers,
    trust: act_trust.Trust,
    journal: act_trust.Journal | None,
    *,
    product: str,
    pr: int,
    paths: Sequence[str],
    request: NodeRequest | None,
    request_act: str | None,
    head_sha: str,
    facts_transport: Any,
    self_hashes: Callable[[], Mapping[str, str] | Unavailable],
    legacy: Callable[[], LegacyAccepted | Rejected | Unavailable] | None,
) -> tuple[Outcome, DeliveryView | None]:
    """Delivery outcome of PR `product#pr` and the read delivery."""
    got = act_facts.read(facts_transport, product, pr, paths)
    if isinstance(got, Unavailable):
        return got, None
    delivery, facts = got
    if facts is None or delivery.merged_at is None:
        return WaitingDelivery(), delivery
    t = parse_ts(delivery.merged_at)
    anchors = act_trust.load_anchor_times(readers.anon, trust, t)
    loaded = act_trust.load_ranges(readers.anon, trust, anchors, t, journal)
    if isinstance(loaded, Unavailable):
        return loaded, delivery
    ranges, sets = loaded
    hashes = self_hashes() if request is not None else {}
    if isinstance(hashes, Unavailable):
        return hashes, delivery
    ctx = DeliveryContext(
        source=trust.source,
        product=product,
        request=request,
        request_act=request_act,
        head_sha=head_sha,
        delivery=delivery,
        facts=facts,
        head_self_hashes=hashes,
        epochs=trust.epochs,
        anchor_at=anchors,
        ranges=ranges,
        policy_sets=sets,
        legacy=legacy() if request is None and legacy is not None else None,
    )
    return check_delivery(ctx), delivery
```

`act_check.Outcome` — outcome alias from Task 12 (already exported by the module).

- [ ] **Step 5a: Identity of judged objects** (revision b1, class B1-1/B1-2/B1-13/B1-14/B1-15 —
  "judgment location × components" table in part B revision). `governance/act_identity.py`:

```python
"""Identity of the judged act object (revision b1): one per object, one check.

Every judgment about a request, its delivery, or migration marker checks ALL
identity components, not just the ones at hand: product, workstream, request
key, node paths in the run DAG and manifest bytes in the approved head.
"Judgment location × components" table — part B revision; negative twin for
each component — `tests/test_act_identity.py`. Module is clean and enters the
`act_premerge` chain: only `act_request`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from governance.act_request import NodeRequest, manifest_path


@dataclass(frozen=True)
class RequestIdentity:
    """Whose request this is: delivery product, run workstream, ledger key."""

    product: str
    ws_id: str
    request_id: str

    @property
    def manifest_path(self) -> str:
        """Where the manifest must lie in the approved commit."""
        return manifest_path(self.ws_id, self.request_id)

    @property
    def migration_marker(self) -> str:
        """`act_migrated` marker of this and only this request (§10 item 2, B1-14)."""
        return f"<!-- act-migrated: {self.product}/{self.ws_id}/{self.request_id} -->"

    @property
    def memo_key(self) -> tuple[str, str, str]:
        """Verdict memo key: request, not commit (B1-2)."""
        return (self.product, self.ws_id, self.request_id)


def manifest_refusal(req: NodeRequest, ident: RequestIdentity) -> str | None:
    """Manifest names exactly this request of this workstream of this product."""
    for name, got, want in (
        ("product", req.product, ident.product),
        ("ws_id", req.ws_id, ident.ws_id),
        ("request_id", req.request_id, ident.request_id),
    ):
        if got != want:
            return f"manifest: {name} {got} ≠ {want}"
    return None


def paths_refusal(req: NodeRequest, expected: Mapping[str, str]) -> str | None:
    """Manifest nodes are active DAG nodes, each path is its path in the run."""
    for node, entry in sorted(req.nodes.items()):
        want = expected.get(node)
        if want is None:
            return f"manifest: node {node} not from active DAG"
        if entry.path != want:
            return f"manifest: node {node} path {entry.path} ≠ {want}"
    return None


def head_manifest_refusal(text_at_head: str | None, text_delivered: str) -> str | None:
    """Delivered manifest lies in approved head with same bytes (§9.1 (a) item 0)."""
    if text_at_head is None:
        return "manifest present in delivery but not in approved head"
    if text_at_head != text_delivered:
        return "delivery manifest ≠ approved head manifest"
    return None
```

`tests/test_act_identity.py`:

```python
"""Identity of judged objects: negative twins per component (b1)."""

from __future__ import annotations

import pytest

from governance.act_identity import (
    RequestIdentity,
    head_manifest_refusal,
    manifest_refusal,
    paths_refusal,
)
from governance.act_request import NodeEntry, NodeRequest, PolicyPin, render_manifest

ID = RequestIdentity("owner/p", "ws-7", "approve-2-1-1")
PIN = PolicyPin("owner/approval-policy", "main", "a" * 40, {})


def req(**kw: object) -> NodeRequest:
    base = dict(request_id="approve-2-1-1", ws_id="ws-7", product="owner/p",
                nodes={"requirements": NodeEntry("spec/10-r.md", "h", 1)},
                upstream_pins={"requirements": {}}, policy=PIN)
    base.update(kw)
    return NodeRequest(**base)  # type: ignore[arg-type]


def test_matching_manifest_passes() -> None:
    assert manifest_refusal(req(), ID) is None
    assert paths_refusal(req(), {"requirements": "spec/10-r.md"}) is None


@pytest.mark.parametrize("field", ["product", "ws_id", "request_id"])
def test_each_identity_component_is_checked(field: str) -> None:
    got = manifest_refusal(req(**{field: "other"}), ID)
    assert got is not None and f"manifest: {field} other" in got


def test_node_outside_dag_and_wrong_path() -> None:
    outside = paths_refusal(req(), {})
    assert outside is not None and "not from active DAG" in outside
    moved = paths_refusal(req(), {"requirements": "spec/other.md"})
    assert moved is not None and "path" in moved


def test_manifest_only_in_delivery_or_changed() -> None:
    text = render_manifest(req())
    assert head_manifest_refusal(text, text) is None
    absent = head_manifest_refusal(None, text)
    assert absent is not None and "not in approved head" in absent
    changed = head_manifest_refusal(text + "# x\n", text)
    assert changed is not None and "≠" in changed


def test_marker_and_memo_carry_full_identity() -> None:
    other_ws = RequestIdentity("owner/p", "ws-8", "approve-2-1-1")
    assert ID.migration_marker != other_ws.migration_marker
    assert ID.memo_key != other_ws.memo_key
    assert ID.manifest_path == "workstreams/ws-7/approvals/requests/approve-2-1-1.yaml"
```

- [ ] **Step 5b: Narrow journal client for the merge harness** (revision b1, B1-4: spec §6.3
  requires a journal for every consumer; `act_journal` pulls `df/`, while the `act_premerge`
  chain is only `_HARNESS_PREFIXES`). `governance/act_journal_wire.py` — same journal without
  `df/` import: in an installation — publisher protocol, in dev mode — same SQLite store (reading
  the blocking rule, inserting `pending` event; `pending → registered(E)` completion is done by
  the full journal on the decision path). Format equivalence is maintained by a test with both
  clients on the same DB file (plan decision R-16).

```python
"""Narrow perimeter journal client for merge harness (revision b1, spec §6.3).

`act_premerge` is executed by `merge-pr.sh`, and its import chain is only
protected `_HARNESS_PREFIXES`; the full journal (`act_journal`) pulls `df/`.
This module — same journal without `df/`: in a `df` installation — publisher
protocol `df/publisher-request/v1` over `sudo -n -u df-publisher …/df-publish`;
in dev mode — same SQLite store: blocking rule (event `pending` or
`registered(E)` with `E ≥` last epoch) and `pending` event insertion in one
transaction. `pending` epoch number is assigned by the full journal on the
decision path. Format equivalence is maintained by `tests/test_act_journal_wire.py`.
"""

from __future__ import annotations

import fcntl
import json
import os
import sqlite3
import stat
import subprocess
import sys
import time
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from governance.act_time import Unavailable
from governance.act_trust import STALE, TrustSnapshot

REQUEST_SCHEMA = "df/publisher-request/v1"
RESPONSE_SCHEMA = "df/publisher-response/v1"
PUBLISHER = "df-publisher"
SUDO = "/usr/bin/sudo"
PUBLISH = Path("/opt/df/libexec/df-publish")
#: Dev mode store directory — same as `act_journal.DevJournal`.
DEV_BASE = Path("darkfactory/perimeter/root/var/lib/df/perimeter")
DB_NAME, LOCK, MARKER, RESTORE_INTENT = "events.sqlite", "db.lock", "created", "restore.intent"
BUSY_TIMEOUT_MS = 5000
LOCK_WAIT = 5.0
MAX_DETAIL = 4000
_BLOCKING = (
    "SELECT event_id FROM events WHERE root_host = ? AND root_repository_id = ? "
    "AND root_branch = ? AND (state = 'pending' OR (state = 'registered' AND epoch >= ?))"
)
_LOCK_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _root_id(snap: TrustSnapshot) -> dict[str, object]:
    host, repository_id, branch = snap.root.id_tuple
    return {"host": host, "repository_id": repository_id, "branch": branch}


class WireJournal:
    """`df` installation: publisher operations `perimeter-status` and `record-violation`."""

    def __init__(self, df_run_id: str, *, run: Callable[..., Any] = subprocess.run) -> None:
        self.run_id = df_run_id
        self._run = run

    def _call(self, op: str, fields: Mapping[str, object]) -> dict | Unavailable:
        data = {
            "schema": REQUEST_SCHEMA,
            "request_id": f"perimeter-{uuid.uuid4().hex}",
            "run_id": self.run_id,
            **fields,
        }
        argv = [SUDO, "-n", "-u", PUBLISHER, str(PUBLISH), op]
        try:
            done = self._run(argv, input=json.dumps(data, sort_keys=True).encode("utf-8"),
                             capture_output=True, timeout=60, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return Unavailable(f"{op}: publisher call failed: {exc}")
        lines = done.stdout.decode("utf-8", "replace").splitlines()
        try:
            resp = json.loads(lines[0]) if len(lines) == 1 else None
        except ValueError:
            resp = None
        if not isinstance(resp, dict) or resp.get("schema") != RESPONSE_SCHEMA:
            return Unavailable(f"{op}: publisher response not parsed (code {done.returncode})")
        return resp

    def status(self, snap: TrustSnapshot) -> str | Unavailable:
        resp = self._call("perimeter-status", {
            "root_id": _root_id(snap), "expected_snapshot_sha": snap.root.snapshot_sha})
        if isinstance(resp, Unavailable):
            return resp
        if resp.get("outcome") == "stale_snapshot":
            return STALE
        result = resp.get("result") if resp.get("outcome") == "done" else None
        state = result.get("state") if isinstance(result, dict) else None
        if state not in ("blocked", "clear"):
            reason = result.get("reason") if isinstance(result, dict) else resp.get("reason")
            return Unavailable(f"perimeter: {reason}")
        if (result.get("snapshot_sha"), result.get("last_epoch")) != (
            snap.root.snapshot_sha, snap.epochs[-1].epoch):
            return Unavailable("perimeter: response is not about the decision snapshot")
        return str(state)

    def record(self, snap: TrustSnapshot, source: str, detail: str) -> Unavailable | None:
        resp = self._call("record-violation", {
            "root_id": _root_id(snap), "source": source, "observed_at": _now(),
            "detail": detail[:MAX_DETAIL]})
        if isinstance(resp, Unavailable):
            return resp
        if resp.get("outcome") != "done":
            return Unavailable(f"record-violation: {resp.get('outcome')}: {resp.get('reason')}")
        return None


class DevStoreJournal:
    """Dev mode: same store as `act_journal.DevJournal`, without `df/`."""

    def __init__(self, state_home: Path, run_id: str, policy_repository_id: int) -> None:
        self.base = state_home / DEV_BASE
        self.run_id = run_id
        self.policy_repository_id = policy_repository_id

    def _open(self) -> tuple[int, sqlite3.Connection] | Unavailable:
        if (self.base / RESTORE_INTENT).exists():
            return Unavailable("perimeter journal (dev): restore_incomplete")
        db = self.base / DB_NAME
        try:
            if not stat.S_ISREG(os.lstat(db).st_mode):
                return Unavailable("perimeter journal (dev): integrity")
            fd = os.open(self.base / LOCK, _LOCK_FLAGS)
        except FileNotFoundError:
            lost = (self.base / MARKER).exists()
            return Unavailable(f"perimeter journal (dev): {'lost' if lost else 'not created'}")
        except OSError as exc:
            return Unavailable(f"perimeter journal (dev): {exc}")
        deadline = time.monotonic() + LOCK_WAIT
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    os.close(fd)
                    return Unavailable("perimeter journal (dev): busy")
                time.sleep(0.02)
        try:
            conn = sqlite3.connect(f"{db.as_uri()}?mode=rw&nofollow=1", uri=True,
                                   isolation_level=None)
            conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
            conn.execute("PRAGMA synchronous = EXTRA")
            if sys.platform == "darwin":
                conn.execute("PRAGMA fullfsync = ON")
            if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise sqlite3.DatabaseError("integrity_check")
            admission = conn.execute(
                "SELECT value FROM meta WHERE key = 'admission'").fetchone()
            if admission is None or admission[0] != "ready":
                conn.close()
                os.close(fd)
                return Unavailable("perimeter journal (dev): restore_pending")
        except sqlite3.Error as exc:
            os.close(fd)
            return Unavailable(f"perimeter journal (dev): {exc}")
        return fd, conn

    def status(self, snap: TrustSnapshot) -> str | Unavailable:
        opened = self._open()
        if isinstance(opened, Unavailable):
            return opened
        fd, conn = opened
        try:
            rows = conn.execute(_BLOCKING, (*snap.root.id_tuple, snap.epochs[-1].epoch)).fetchall()
        except sqlite3.Error as exc:
            return Unavailable(f"perimeter journal (dev): {exc}")
        finally:
            conn.close()
            os.close(fd)
        return "blocked" if rows else "clear"

    def record(self, snap: TrustSnapshot, source: str, detail: str) -> Unavailable | None:
        opened = self._open()
        if isinstance(opened, Unavailable):
            return opened
        fd, conn = opened
        key = f"perimeter-{uuid.uuid4().hex}"
        violated = (self.policy_repository_id if source == "approval-policy"
                    else snap.root.repository_id)
        provenance = json.dumps({"snapshot_sha": snap.root.snapshot_sha,
                                 "unavailable": "epoch_assigned_on_completion"},
                                sort_keys=True)
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "INSERT INTO events (root_host, root_repository_id, root_branch, "
                "request_key, request_id, run_id, sender, violated_role, "
                "violated_repository_id, detected_by, observed_at, registered_at, "
                "state, epoch, provenance, detail) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', NULL, ?, ?)",
                (*snap.root.id_tuple, f"premerge:{key}", key, self.run_id, os.getuid(),
                 source, violated, f"sender:{os.getuid()}", _now(), _now(), provenance,
                 detail[:MAX_DETAIL]),
            )
            conn.execute("COMMIT")
        except sqlite3.Error as exc:
            return Unavailable(f"perimeter journal (dev): event not recorded: {exc}")
        finally:
            conn.close()
            os.close(fd)
        return None


def journal_for_premerge(
    *, env: Mapping[str, str], state_home: Path, run_id: str, policy_repository_id: int
) -> WireJournal | DevStoreJournal | Unavailable:
    """Same choice as `act_journal.journal_for` (R-5): publisher present — protocol."""
    if PUBLISH.exists():
        df_run = env.get("DF_RUN_ID")
        if not df_run:
            return Unavailable("perimeter: df installation without run context (DF_RUN_ID)")
        return WireJournal(df_run)
    return DevStoreJournal(state_home, run_id, policy_repository_id)
```

`tests/test_act_journal_wire.py`:

```python
"""Narrow journal client: format equivalence with df/ on the same DB file (b1, R-16)."""

from __future__ import annotations

import json
from pathlib import Path

from df.publisher import request as preq
from governance import act_journal, act_journal_wire
from governance.act_epochs import Epoch
from governance.act_source import SourceV2
from governance.act_time import Unavailable
from governance.act_trust import STALE, TrustRoot, TrustSnapshot


def snap(epoch: int = 1, sha: str = "1" * 40) -> TrustSnapshot:
    return TrustSnapshot(TrustRoot("github.com", 11, "main", sha), "owner/df-trust",
                         SourceV2("owner/ap", "main", "a" * 40, frozenset({"o"})),
                         tuple(Epoch(i, "a" * 40) for i in range(1, epoch + 1)))


class Head:
    def __init__(self, current: object) -> None:
        self.current = current

    def __call__(self) -> object:
        return self.current


def pair(tmp_path: Path, head: Head):
    full = act_journal.DevJournal(tmp_path.resolve(), "run-1", head, 22)
    narrow = act_journal_wire.DevStoreJournal(tmp_path.resolve(), "run-1", 22)
    return full, narrow


def test_same_directory_as_full_journal(tmp_path: Path) -> None:
    full, narrow = pair(tmp_path, Head(snap()))
    assert narrow.base == full.layout.perimeter_dir


def test_missing_store_is_unavailable(tmp_path: Path) -> None:
    _, narrow = pair(tmp_path, Head(snap()))
    got = narrow.status(snap())
    assert isinstance(got, Unavailable) and got.reason.endswith("not created")
    assert isinstance(narrow.record(snap(), "df-trust", "x"), Unavailable)


def test_narrow_pending_blocks_and_full_journal_completes_it(tmp_path: Path) -> None:
    head = Head(snap(1))
    full, narrow = pair(tmp_path, head)
    assert full.status(snap(1)) == "clear"           # full journal creates the DB
    assert narrow.status(snap(1)) == "clear"
    assert narrow.record(snap(1), "approval-policy", "push by merge profile") is None
    assert narrow.status(snap(1)) == "blocked"       # pending blocks
    assert full.status(snap(1)) == "blocked"         # DB intact, pending → registered(1)
    head.current = snap(2, "2" * 40)
    assert full.status(snap(2, "2" * 40)) == "clear"
    assert narrow.status(snap(2, "2" * 40)) == "clear"


def test_registered_by_full_journal_seen_by_narrow(tmp_path: Path) -> None:
    head = Head(snap(1))
    full, narrow = pair(tmp_path, head)
    full.record(snap(1), "df-trust", "x")
    assert narrow.status(snap(1)) == full.status(snap(1)) == "blocked"


def test_restore_intent_and_corruption_unavailable(tmp_path: Path) -> None:
    full, narrow = pair(tmp_path, Head(snap()))
    full.status(snap())
    (narrow.base / "restore.intent").write_text("x")
    got = narrow.status(snap())
    assert isinstance(got, Unavailable) and got.reason.endswith("restore_incomplete")
    (narrow.base / "restore.intent").unlink()
    (narrow.base / "events.sqlite").write_bytes(b"not a database")
    assert isinstance(narrow.status(snap()), Unavailable)


class Run:
    def __init__(self, response: dict) -> None:
        self.response, self.calls = response, []

    def __call__(self, argv, *, input, capture_output, timeout, check):  # noqa: A002
        self.calls.append((argv, input))

        class Done:
            returncode = 0
            stdout = (json.dumps(self.response) + "\n").encode()

        return Done()


def _resp(outcome: str, result: dict) -> dict:
    return {"schema": "df/publisher-response/v1", "outcome": outcome, "reason": None,
            "result": result, "evidence": {}}


def test_wire_requests_parse_as_publisher_requests() -> None:
    run = Run(_resp("done", {"state": "clear", "reason": None, "snapshot_sha": "1" * 40,
                             "last_epoch": 1, "events": []}))
    wire = act_journal_wire.WireJournal("run-7", run=run)
    assert wire.status(snap()) == "clear"
    wire.record(snap(), "approval-policy", "x")
    (argv1, data1), (argv2, data2) = run.calls
    assert argv1[-1] == "perimeter-status" and argv2[-1] == "record-violation"
    assert preq.parse("perimeter-status", data1).fields["expected_snapshot_sha"] == "1" * 40
    assert preq.parse("record-violation", data2).fields["source"] == "approval-policy"


def test_wire_stale_and_foreign_snapshot() -> None:
    stale = act_journal_wire.WireJournal("r", run=Run(_resp("stale_snapshot", {})))
    assert stale.status(snap()) == STALE
    foreign = act_journal_wire.WireJournal("r", run=Run(_resp("done", {
        "state": "clear", "reason": None, "snapshot_sha": "9" * 40, "last_epoch": 1})))
    got = foreign.status(snap())
    assert isinstance(got, Unavailable) and got.reason == "perimeter: response is not about the decision snapshot"


def test_wire_garbled_or_refused_answers_unavailable() -> None:
    """b4: publisher response not parsed / record not accepted — `Unavailable` with reason."""
    class Garbled(Run):
        def __call__(self, argv, *, input, capture_output, timeout, check):  # noqa: A002
            class Done:
                returncode = 1
                stdout = b"not json\n"
            return Done()

    garbled = act_journal_wire.WireJournal("r", run=Garbled({}))
    got = garbled.status(snap())
    assert isinstance(got, Unavailable) and "publisher response not parsed" in got.reason
    refused = act_journal_wire.WireJournal("r", run=Run({**_resp("refused", {}), "reason": "busy"}))
    got = refused.record(snap(), "df-trust", "x")
    assert isinstance(got, Unavailable) and got.reason == "record-violation: refused: busy"


def test_record_insert_failure_is_unavailable(tmp_path: Path, monkeypatch) -> None:
    """b4: event insertion into store failed — `Unavailable`, not "recorded"."""
    import os
    import sqlite3

    full, narrow = pair(tmp_path, Head(snap()))
    full.status(snap())

    class Refusing:
        def execute(self, sql, *args):
            if sql.startswith("INSERT"):
                raise sqlite3.OperationalError("disk I/O error")

        def close(self):
            pass

    monkeypatch.setattr(narrow, "_open", lambda: (os.open(os.devnull, os.O_RDONLY), Refusing()))
    got = narrow.record(snap(), "df-trust", "x")
    assert isinstance(got, Unavailable) and "event not recorded" in got.reason


def test_premerge_selection_follows_publisher_presence(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(act_journal_wire, "PUBLISH", tmp_path / "df-publish")
    dev = act_journal_wire.journal_for_premerge(env={}, state_home=tmp_path, run_id="r",
                                                policy_repository_id=22)
    assert isinstance(dev, act_journal_wire.DevStoreJournal)
    (tmp_path / "df-publish").write_text("")
    got = act_journal_wire.journal_for_premerge(
        env={}, state_home=tmp_path, run_id="r", policy_repository_id=22)
    assert isinstance(got, Unavailable) and "DF_RUN_ID" in got.reason
    assert isinstance(act_journal_wire.journal_for_premerge(
        env={"DF_RUN_ID": "run-7"}, state_home=tmp_path, run_id="r",
        policy_repository_id=22), act_journal_wire.WireJournal)
```

- [ ] **Step 6: Remove the marker files of Part A** — `governance/act_perimeter.py` after editing
(full file):

```python
"""Credential permission self-report on trust sources (spec §6.2 b).

Part A marker files are removed: violation registration is handled by the
installation perimeter event journal (spec A rev 16 §6.3; `governance/act_journal.py`).
Here — only self-report classification: violation (`Violation`) and
unestablished fact (`Unavailable`) — different outcomes of §6.2 b / §6.3.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from governance.act_time import Unavailable

_WRITE = ("push", "maintain", "admin")


@dataclass(frozen=True)
class Violation:
    """Established perimeter violation: the caller records the event."""

    detail: str


def permissions_refusal(
    permissions: Mapping[str, object] | None,
) -> Violation | Unavailable | None:
    # (body and docstring — unchanged, `act_perimeter.py:115–136`)
    ...
```

Marker tests are removed from `tests/test_act_perimeter.py`; `git grep -n
"record_violation\|marker_path\|act_perimeter.blocked" governance tests` after editing — only
`df/` (publisher's own `record_violation`) and new modules.

- [ ] **Step 7: Run tests to verify they pass**

Run: `uv run --group governance pytest tests/test_act_trust.py tests/test_act_journal.py tests/test_act_context.py tests/test_act_identity.py tests/test_act_journal_wire.py tests/test_act_perimeter.py -v`
Expected: PASS. Then `uv run pytest -q` (without group: `test_act_trust`, `test_act_context` —
`SKIPPED (steward)`; `test_act_journal` passes — `df/` stdlib) and full set with group. ruff,
pyrefly — clean.

- [ ] **Step 8: Commit**

```bash
git add governance/act_trust.py governance/act_journal.py governance/act_context.py \
  governance/act_identity.py governance/act_journal_wire.py governance/act_perimeter.py \
  tests/test_act_trust.py tests/test_act_journal.py tests/test_act_context.py \
  tests/test_act_identity.py tests/test_act_journal_wire.py tests/test_act_perimeter.py
git commit -m "feat(act): trusted context — df-trust snapshot, perimeter journal, epoch ranges (spec A rev 16 §6)"
```

### Task 11c: Read-only history token

Executed **after Task 14, before Task 13** (owner decision C-1, 01.11; "Part B execution order"):
modifies `act_status` Task 14 (`real_deps`, `live_policy`) and `act_context` Task 12a;
`act_premerge` listings in Task 15 are already written for the new signatures. Basis — spec rev 18 §6.2 and
section "Owner decision 01.11 (C-1)" (R1–R9, R-18…R-23).

**Mechanism — decision entry builds the trust source transport itself** (controller decision after
review c1-r6: four consecutive rounds found holes in externally assembled connection verification —
C3-01, C4-01, C5-01/02, C6-01/02; surface removed, not verified). `act_trust.load_trust`
does not accept trust source transport in any form: it builds it from the protected binding
via single factory `history_transport`, creates the `profile:history` self-report entry from the
same token value, and executes the self-report with the same transport object. Only
low-level I/O seams are injectable: `open_url` (network) and `token_source` (process `gh auth token`).
`Readers` no longer carries transport — only `as_credential` for self-reporting other credentials.

**Files:**
- Modify: `governance/act_anon.py` (`AnonTransport(token=…)`, token masking in delivery failure text)
- Modify: `governance/act_trust.py` (binding key `history_gh_config_dir`, `history_token`,
  `history_transport`; `load_trust(..., open_url=None, token_source=None)` builds transport itself,
  `_creds_refusal`, `_history_self_report`; `TrustSnapshot.transport`, property `Trust.transport`;
  `Readers(as_credential)` without `anon`; `default_readers()` → `Readers(gh_get)`;
  `load_anchor_times(trust, t)`, `load_ranges(trust, anchor_at, t, journal)` — transport from
  `trust`; `Credential.token` without `repr`; `transport_fact`; `gh_get` refusal for `profile:history`)
- Modify: `governance/act_context.py` (`delivery_verdict`: `load_anchor_times(trust, t)`,
  `load_ranges(trust, …)` instead of `readers.anon`)
- Modify: `governance/act_journal.py` (R-23, C7-01: `ForgeEpochs(binding)` + `via(transport)`
  instead of `reread`; `DevJournal(state_home, run_id, binding, policy_repository_id)` passes
  `snap.transport` to `ForgeEpochs.via` in `status`/`record`; `journal_for(..., binding=…)` instead
  of `reread=…`)
- Modify: `governance/act_status.py` (Task 14: `real_deps` — `journal_for(..., binding=binding)`;
  `live_policy` — new signatures `load_anchor_times`/`load_ranges`)
- Modify: `governance/act_facts.py` (only module docstrings `:12–13` and `history` `:171`:
  "anonymous" → "trust source transport built by `load_trust` (Task 11c)")
- Modify: `df/stage2_config.py` (R8, controller decision 01.11: `TrustBinding.history_gh_config_dir`,
  `parse_trust` accepts optional key; schema `df/trust/v1` unchanged)
- Modify: `TODO.md` (handoff item R8 — see "Out of scope")
- Unchanged: `contracts/author-sandbox/v1/spawn-sites.toml` — `gh auth token` location passes
  `allowed_literal_programs` rule (R-22); `tests/test_author_sandbox_invariant.py` stays
  green without changes
- Test: `tests/test_act_anon.py`, `tests/test_act_trust.py`, `tests/test_act_context.py`,
  `tests/test_act_journal.py` (migration of `ForgeEpochs`/`journal_for` to `binding`),
  `tests/df/test_stage2_config.py`; Create: `tests/test_act_wiring.py` (transport construction
  outside factory detector and known assembly locations registry `WIRING_SITES`)

**Interfaces:**
- Consumes: 11b (`AnonTransport`, `contents_bytes`, `_HEADERS`, `_default_open`), 12a (`Binding`,
  `parse_binding`, `_BINDING_KEYS`, `load_binding`, `Credential`, `credentials`, `gh_get`,
  `_GH_ENV_DROPPED`, `SUPPORTED_HOST`, `Readers`, `default_readers`, `_self_report`, `load_trust`,
  `read_trust_snapshot`, `load_anchor_times`, `load_ranges`, `act_context.delivery_verdict`),
  14 (`act_status.real_deps`, `live_policy`, `Deps`); installer stage 1 (`df.config._check_keys`,
  `_need`, `ConfigError`).
- Produces (`df.stage2_config`): `TrustBinding(..., transport, history_gh_config_dir: str | None =
  None)` — `__post_init__`: `None` or string with `PurePosixPath(value).is_absolute()`, otherwise
  `ConfigError("history_gh_config_dir: must be an absolute path")`; `parse_trust` —
  `_check_keys(data, _TRUST_KEYS, {"history_gh_config_dir"}, "trust.toml")`. No
  `trust.toml` writer in `df/` — parsing change only.
- Produces (`act_anon`):
  `AnonTransport(*, open_url: Callable[..., Any] | None = None, timeout: float = TIMEOUT,
  token: str | None = None)` — with token every request carries `Authorization: Bearer <token>`,
  without token no header; rest (only `GET` of relative path, without redirects and
  proxy, `MAX_BODY`, cache `_IMMUTABLE`, `sent`) — as in 11b; `Response.error` does not
  contain token (`***`).
- Produces (`act_trust`):
  `HISTORY_KEY = "history_gh_config_dir"`, `HISTORY_LABEL = "profile:history"`;
  `HISTORY_NOT_WIRED = "self-report: credential not from the closed set credentials()"`;
  `Binding(host, df_trust_repository_id, df_trust_full_name, df_trust_branch,
  approval_policy_repository_id, transport, history_gh_config_dir: Path | None = None)`;
  `parse_binding(text) -> Binding` — `HISTORY_KEY` optional, if present — absolute path
  (`TrustError`); `load_binding` — unchanged;
  `history_token(config_dir: Path) -> str | Unavailable`;
  `history_transport(binding: Binding, *, open_url: Callable[..., Any] | None = None,
  token_source: Callable[[Path], str | Unavailable] | None = None) -> AnonTransport |
  Unavailable` — **the only** place where trust source transport is built;
  `TrustSnapshot(root, full_name, source, epochs, transport=None)` — `transport` declared
  `field(default=None, repr=False, compare=False)`; set by `read_trust_snapshot(transport,
  binding)` (transport with which snapshot was read); `Trust.transport` — property
  `self.snapshot.transport` (no separate field);
  `load_trust(readers, binding, journal, *, creds, open_url=None, token_source=None) -> Trust |
  Unavailable`;
  `load_anchor_times(trust, t)`, `load_ranges(trust, anchor_at, t, journal)` — read
  `trust.transport` (parameter `anon` removed);
  `Readers(as_credential: Callable[[Credential, str], Fact[object]])`; `default_readers() ->
  Readers` (`Readers(gh_get)`);
  `Credential(label, gh_config_dir=None, token=None)` — `token` declared `field(default=None,
  repr=False)`;
  `transport_fact(transport, cred: Credential, path: str) -> Fact[object]`;
  `credentials(env, *, agent_dir, merge_dir=None)` — unchanged (no history token in it).
- Produces (`act_journal`): `ForgeEpochs(binding: Binding)` with `via(transport) -> None` and
  `head(root)` — `read_trust_snapshot(<transport from via>, binding)`; without `via` —
  `store.Unavailable("decision transport not passed")`; `DevJournal(state_home, run_id, binding,
  policy_repository_id)`; `journal_for(*, state_home, run_id, binding, env,
  policy_repository_id)`. Protocol `Journal` (`status`, `record`) unchanged.

Rules (R1–R7). `history_transport`: no key → fresh `AnonTransport(open_url=open_url)`,
`token_source` not called; key `D` → `(token_source or history_token)(D)` **exactly once**:
`Unavailable` → `Unavailable(f"history token: {reason}")` with no requests (R5, R-19 — token
failure visible in reason); string → `AnonTransport(open_url=open_url, token=<value>)`.
`load_trust` in order: "no credentials" (as in 12a) → `_creds_refusal(creds)` → transport
`history_transport(binding, …)` → snapshot and journal (`read_trust_snapshot(transport, …)`) →
`_self_report(readers, creds, snap)` (only passed credentials, `readers.as_credential`) →
with key — `_history_self_report(transport, snap)` → `_rulesets(transport, …)` →
`_rebase(transport, …)` → `Trust(snap, unverified)`. Anchor times, ranges and policy sets
read `trust.transport` (R7) — no other transport for the decision. Token value does not
enter any `Unavailable` reason, `Fact.detail`, or `repr`.

- **The `profile:history` self-report entry is created only inside `load_trust`** — from the same
  token value used to build the transport: self-report executes `_history_self_report(transport,
  snap)` — `GET repos/{approval-policy}` and `GET repos/{df-trust}` **with this object**
  (`transport_fact` → `permissions_refusal`; violation — event and refusal, otherwise `Unavailable` with
  `profile:history` label and repo). `readers.as_credential` is not called for it (R-18).
- **Closed set of credential forms** (`_creds_refusal`, only form check, before I/O): exactly
  the forms of `credentials()` are allowed — `profile:agent`, `profile:merge` (has
  `gh_config_dir`, no `token`), `env:GH_TOKEN`, `env:GITHUB_TOKEN` (has `token`, no
  `gh_config_dir`). Any other credential — with `profile:history` label, unknown label, or
  token under profile label — → `Unavailable(HISTORY_NOT_WIRED)`, no requests and no
  `token_source` calls.
- **R-23 — one transport per decision** (C7-01). The perimeter journal re-reads the
  `df-trust` head during `journal.status`/`record` inside `load_trust` (and on `STALE` retries, up to
  three snapshots). It does this **with the same transport object**: the snapshot carries the transport
  (`TrustSnapshot.transport`), `DevJournal` passes it to `ForgeEpochs.via`, and `ForgeEpochs`
  stores only the binding. Neither the journal nor the snapshot retry builds transport or calls
  `token_source`: exactly one token read per decision.

- [ ] **Step 1: Write the failing tests** — `tests/test_act_anon.py`. Tests from 11b holding
  transport guarantees receive parameter `kw` (`KW` below) and build transport
  `AnonTransport(open_url=…, **kw)` (`_anon(routes, **kw)`): `test_redirect_is_not_followed`,
  `test_oversized_response_refused`, `test_only_relative_get`, `test_link_and_query_passed_through`,
  `test_memo_only_for_sha_addressed_paths`, `test_memo_negatives`, `test_memo_returns_copies`,
  `test_library_reads_activation_through_it`, `test_contents_bytes_bound_to_tree_blob_oid`,
  `test_contents_bytes_checked_against_blob_oid`, `test_absent_only_from_full_tree`,
  `test_contents_404_with_path_in_tree_is_unavailable`, `test_truncated_tree_is_unavailable_not_absent`,
  `test_unreadable_commit_is_unavailable`, `test_bad_repo_slug_sends_nothing`,
  `test_contents_bytes_rejects_non_sha_ref`, `test_real_opener_does_not_follow_redirects`,
  `test_env_proxy_is_ignored`. `_Redirector` additionally writes the path of each request to
  `_Redirector.seen` (cleared in test): `test_real_opener_does_not_follow_redirects[token-…]`
  asserts `_Redirector.seen == [f"/repos/o/r/{code}"]` — request with header not repeated to
  `Location`. `test_no_credentials_ever` remains without parameter (anonymous branch). New tests:

```python
TOKEN = "ghp_History0token"
KW = pytest.mark.parametrize("kw", [{}, {"token": TOKEN}], ids=["anon", "token"])
COMMIT = "repos/o/r/commits/" + "c" * 40


@pytest.mark.parametrize(
    ("kw", "auth"), [({}, None), ({"token": TOKEN}, f"Bearer {TOKEN}")], ids=["anon", "token"]
)
def test_token_only_in_authorization_header(kw: dict, auth: str | None) -> None:
    """R1: token — only the `Authorization` header; without token no header."""
    fake = _Fake({act_anon.API + "repos/o/r": (200, {"id": 1}, None)})
    act_anon.AnonTransport(open_url=fake, **kw).send(_get("repos/o/r"))
    headers = fake.headers[0]
    assert headers.get("Authorization") == auth
    assert all(TOKEN not in v for k, v in headers.items() if k != "Authorization")


def test_token_never_in_error_sent_or_memo() -> None:
    """R1: delivery failure text, `sent` log, memory keys and `repr` — no token."""

    def leaky(req, timeout):  # noqa: ANN001
        raise OSError(f"proxy said: {dict(req.header_items())}")

    resp = act_anon.AnonTransport(open_url=leaky, token=TOKEN).send(_get(COMMIT))
    assert resp.status is None and TOKEN not in resp.error and "***" in resp.error
    t = act_anon.AnonTransport(
        open_url=_Fake({act_anon.API + COMMIT: (200, {}, None)}), token=TOKEN
    )
    t.send(_get(COMMIT))
    assert t.sent == [COMMIT] and list(t._memo) == [COMMIT]
    assert TOKEN not in repr(t)
```

`tests/test_act_trust.py` (imports extended with `io`, `json`, `subprocess`, `from dataclasses
import replace`, `from types import SimpleNamespace`, `from email.message import Message`, `act_anon` in `governance` import;
`DF_TOKEN_ENV` — five names of `_GH_ENV_DROPPED`). **Migration of 12a tests** to new signatures (without
changing their assertions): `_Wire` stand (below) placed alongside `Anon`; `load` helper —
`act_trust.load_trust(act_trust.Readers(as_credential(answers or {})), binding(), journal or
Journal(), creds=creds, open_url=_Wire(routes))`; `test_missing_bypass_field_not_read`,
`test_issue_signal_not_part_of_protocol`, `test_load_trust_without_credentials_unavailable` —
`wire = _Wire(...)`, `open_url=wire`, paths from `[p for p, _ in wire.calls]` instead of `anon.sent`;
calls `load_anchor_times(anon, trust, t)` / `load_ranges(anon, trust, …)` →
`load_anchor_times(_via(trust, anon), t)` / `load_ranges(_via(trust, anon), …)`, where
`_via(trust, anon) = replace(trust, snapshot=replace(trust.snapshot, transport=anon))`.
`tests/test_act_journal.py`: `ForgeEpochs(Head(...))` → `ForgeEpochs(binding())` with
`monkeypatch.setattr(act_journal, "read_trust_snapshot", lambda t, b: …)` and `via(object())`;
`journal_for(..., reread=…)` → `journal_for(..., binding=binding())`; new
`test_forge_epochs_without_transport_unavailable` (without `via` → `store.Unavailable("decision transport not passed")`,
`read_trust_snapshot` not called). `tests/test_act_context.py:73,165`: `act_trust.Readers(lambda c, p:
None)`. New tests:

```python
TOKEN = "ghp_History0token"
HISTORY_TOML = BINDING_TOML + 'history_gh_config_dir = "/etc/df/gh-history"\n'
DF_TOKEN_ENV = (
    "GH_TOKEN", "GITHUB_TOKEN", "GH_HOST", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN"
)


class _Done:
    def __init__(self, rc: int, out: str = "", err: str = "") -> None:
        self.returncode, self.stdout, self.stderr = rc, out, err


class _Answer(io.BytesIO):
    def __init__(self, status: int, body: object) -> None:
        super().__init__(json.dumps(body).encode())
        self.status, self.headers = status, Message()


class _Wire:
    """`open_url` of a real `AnonTransport` over `trust_routes` routes;
    log of `(path, headers)` for each outgoing request."""

    def __init__(self, routes: dict) -> None:
        self.routes, self.calls = routes, []

    def __call__(self, req, timeout: float):  # noqa: ANN001
        path = req.full_url.removeprefix(act_anon.API)
        self.calls.append((path, dict(req.header_items())))
        return _Answer(*self.routes[path])


class _Tokens:
    """`token_source`: call log; values — in turn (last one repeats)."""

    def __init__(self, *values: object) -> None:
        self.values, self.calls = list(values), []

    def __call__(self, config_dir: Path) -> object:
        self.calls.append(config_dir)
        return self.values[min(len(self.calls), len(self.values)) - 1]


def _profile(tmp_path: Path) -> Path:
    profile = tmp_path / "gh-history"
    profile.mkdir()
    (profile / "hosts.yml").write_text("github.com:\n  user: reader\n")
    return profile


def _with_history(tmp_path: Path) -> act_trust.Binding:
    return replace(binding(), history_gh_config_dir=tmp_path / "gh-history")


def _self_reported(routes: dict) -> dict:
    """`GET repos/{repo}` responses with `permissions` — for transport self-report (R-18)."""
    routes[f"repos/{DT}"] = (200, {"full_name": DT, **_perms()})
    routes[f"repos/{AP}"] = (200, {**routes[f"repos/{AP}"][1], **_perms()})
    return routes


def _decide(b, routes_or_wire, *, creds=(AGENT,), tokens=None, readers=None, journal=None):
    """`load_trust` only through `open_url`/`token_source` seams."""
    wire = routes_or_wire if isinstance(routes_or_wire, _Wire) else _Wire(routes_or_wire)
    got = act_trust.load_trust(
        readers or act_trust.Readers(as_credential({})), b, journal or Journal(),
        creds=creds, open_url=wire, token_source=tokens or _Tokens(TOKEN),
    )
    return got, wire


def test_binding_history_key_optional() -> None:
    assert binding().history_gh_config_dir is None
    got = act_trust.parse_binding(HISTORY_TOML)
    assert got.history_gh_config_dir == Path("/etc/df/gh-history")


@pytest.mark.parametrize("value", ['""', '"gh-history"', "1"], ids=["empty", "relative", "int"])
def test_binding_history_key_must_be_absolute_path(value: str) -> None:
    with pytest.raises(act_trust.TrustError, match="history_gh_config_dir — absolute path"):
        act_trust.parse_binding(BINDING_TOML + f"history_gh_config_dir = {value}\n")


def test_binding_history_key_agrees_with_installer() -> None:
    """R-6 + R8: both parsers accept the key with the same value and reject the same
    invalid values (absolute path — and only it)."""
    from df.config import ConfigError
    from df.stage2_config import parse_trust

    ours, theirs = act_trust.parse_binding(HISTORY_TOML), parse_trust(HISTORY_TOML)
    assert ours.history_gh_config_dir == Path(theirs.history_gh_config_dir)
    assert parse_trust(BINDING_TOML).history_gh_config_dir is None
    for value in ('""', '"gh-history"', "1"):
        text = BINDING_TOML + f"history_gh_config_dir = {value}\n"
        with pytest.raises(act_trust.TrustError):
            act_trust.parse_binding(text)
        with pytest.raises(ConfigError, match="history_gh_config_dir"):
            parse_trust(text)


def test_history_token_spawn_argv_and_env(monkeypatch, tmp_path: Path) -> None:
    """R2: `gh auth token --hostname github.com` under profile; env — same as `gh_get`."""
    seen: list[tuple[list[str], dict[str, str]]] = []

    def run(argv, *, env, **kw):  # noqa: ANN001, ANN003
        seen.append((argv, env))
        return _Done(0, out=TOKEN + "\n")

    for var in DF_TOKEN_ENV:
        monkeypatch.setenv(var, "stray")
    monkeypatch.setattr(act_trust.subprocess, "run", run)
    assert act_trust.history_token(_profile(tmp_path)) == TOKEN
    argv, env = seen[0]
    assert argv == ["gh", "auth", "token", "--hostname", "github.com"]
    assert not set(DF_TOKEN_ENV) & set(env)
    assert env["GH_CONFIG_DIR"] == str(tmp_path / "gh-history")


SECRET = "ghp_Leak0secret"


@pytest.mark.parametrize(
    ("case", "answer", "reason"),
    [
        ("missing", None, "history token profile"),
        ("no_hosts", None, "history token profile"),
        ("exit", _Done(1, out=SECRET, err=f"bad {SECRET}"),
         "gh auth token (profile:history): exit code 1"),
        ("empty", _Done(0, out="\n", err=SECRET), "gh auth token (profile:history): empty output"),
        ("form", _Done(0, out=f"{SECRET} extra\n"),
         "gh auth token (profile:history): output not in token form"),
        ("oserror", OSError(f"exec failed: {SECRET}"), "gh auth token (profile:history): OSError"),
        ("timeout", subprocess.TimeoutExpired(["gh"], 60, output=SECRET, stderr=SECRET),
         "gh auth token (profile:history): TimeoutExpired"),
    ],
    ids=["missing", "no_hosts", "exit", "empty", "form", "oserror", "timeout"],
)
def test_history_token_failures_are_unavailable(
    monkeypatch, tmp_path: Path, case: str, answer: object, reason: str
) -> None:
    """R5 / R-20, R-21, C1-02: no profile — `gh` not launched (keyring); reason —
    fixed string with exit code or exception class name, no stdout, no
    stderr, no exception text (secret — in each of them)."""
    profile = tmp_path / "gh-history"
    if case == "no_hosts":
        profile.mkdir()
    elif case != "missing":
        _profile(tmp_path)

    def run(*a, **k):  # noqa: ANN002, ANN003
        if answer is None:
            pytest.fail("gh launched without profile")
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(act_trust.subprocess, "run", run)
    got = act_trust.history_token(profile)
    assert isinstance(got, Unavailable) and reason in got.reason
    assert SECRET not in got.reason


@pytest.mark.parametrize("answer", [
    _Done(1, out=SECRET, err=SECRET), _Done(0, out=f"{SECRET} x"),
    OSError(SECRET), subprocess.TimeoutExpired(["gh"], 60, output=SECRET, stderr=SECRET),
], ids=["exit", "form", "oserror", "timeout"])
def test_history_token_error_absent_from_final_reason(monkeypatch, tmp_path, answer) -> None:
    """C1-02: and in the final decision reason (`history_transport` → `load_trust`, real
    `history_token` by default) no secret; no requests."""
    _profile(tmp_path)

    def run(*a, **k):  # noqa: ANN002, ANN003
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(act_trust.subprocess, "run", run)
    wire = _Wire({})
    got = act_trust.load_trust(act_trust.Readers(as_credential({})), _with_history(tmp_path),
                               Journal(), creds=(AGENT,), open_url=wire)
    assert isinstance(got, Unavailable) and "history token: gh auth token" in got.reason
    assert SECRET not in got.reason and wire.calls == []


def test_credential_repr_hides_token() -> None:
    assert "s3cret" not in repr(act_trust.Credential("env:GH_TOKEN", token="s3cret"))


def test_gh_get_refuses_history_profile(monkeypatch) -> None:
    """R-18: history token self-report does not go through `gh` (token does not go into env)."""
    monkeypatch.setattr(act_trust.subprocess, "run", lambda *a, **k: pytest.fail("gh"))
    cred = act_trust.Credential("profile:history", gh_config_dir=Path("/etc/df/gh-history"))
    got = act_trust.gh_get(cred, "repos/o/p")
    assert got.outcome is Outcome.UNAVAILABLE
    assert "only through history transport" in got.detail


def test_transport_fact_failure_is_unavailable() -> None:
    cred = act_trust.Credential("profile:history")
    got = act_trust.transport_fact(Anon({"repos/o/p": (403, {"message": "x"})}), cred, "repos/o/p")
    assert got.outcome is Outcome.UNAVAILABLE
    assert got.detail.startswith("GET repos/o/p (profile:history): HTTP 403")


def test_transport_fact_passes_body_exactly() -> None:
    """C1-01: successful response body goes into `Fact` unchanged."""
    body = {"full_name": AP, "permissions": {"push": True, "maintain": False,
            "admin": False, "pull": True}, "extra": [1, {"k": None}]}
    cred = act_trust.Credential("profile:history")
    got = act_trust.transport_fact(Anon({"repos/o/p": (200, body)}), cred, "repos/o/p")
    assert got.outcome is Outcome.FOUND and got.value == body


# --- decision entry builds transport itself (C6, controller decision) ---------------


def test_history_transport_built_from_binding(monkeypatch, tmp_path: Path) -> None:
    """(a) No key — anonymous, `token_source` not called. Key `D` — exactly one call to
    `token_source(D)`, all decision requests with this token, `profile:history` self-report
    on both repos — with the same transport; `Trust.transport` — same object."""
    monkeypatch.setattr(act_trust.subprocess, "run", lambda *a, **k: pytest.fail("gh"))
    tokens = _Tokens(TOKEN, "ghp_Second0value")
    got, wire = _decide(binding(), _self_reported(trust_routes(None, J1)), tokens=tokens)
    assert isinstance(got, act_trust.Trust) and tokens.calls == [] and wire.calls
    assert all("Authorization" not in h for _, h in wire.calls)
    got, wire = _decide(
        _with_history(tmp_path), _self_reported(trust_routes(None, J1)), tokens=tokens
    )
    assert isinstance(got, act_trust.Trust)
    assert tokens.calls == [tmp_path / "gh-history"]
    assert all(h.get("Authorization") == f"Bearer {TOKEN}" for _, h in wire.calls)
    assert {p for p, _ in wire.calls} >= {f"repos/{AP}", f"repos/{DT}"}
    assert isinstance(got.transport, act_anon.AnonTransport)
    assert {p for p, _ in wire.calls} == set(got.transport.sent)


@pytest.mark.parametrize("keyed", [False, True], ids=["no_key", "key"])
@pytest.mark.parametrize(
    "extra",
    [
        act_trust.Credential("profile:history", gh_config_dir=Path("/etc/df/gh-history")),
        act_trust.Credential("profile:history", token="t"),
        act_trust.Credential("env:OTHER_TOKEN", token="t"),
        act_trust.Credential("profile:agent", gh_config_dir=Path("/x"), token="t"),
        act_trust.Credential("env:GH_TOKEN", gh_config_dir=Path("/x"), token="t"),
        act_trust.Credential("profile:agent"),
        act_trust.Credential("profile:merge"),
        act_trust.Credential("env:GH_TOKEN"),
        act_trust.Credential("env:GITHUB_TOKEN"),
    ],
    ids=["history_dir", "history_token", "unknown_label", "profile_with_token", "env_with_dir",
         "agent_without_dir", "merge_without_dir", "gh_token_without_token",
         "github_token_without_token"],
)
def test_caller_history_credential_refused_before_io(tmp_path, keyed: bool, extra) -> None:
    """(b) Credential outside closed set of `credentials()` forms → `HISTORY_NOT_WIRED`:
    no requests, `token_source` not called."""
    tokens = _Tokens(TOKEN)
    b = _with_history(tmp_path) if keyed else binding()
    got, wire = _decide(b, trust_routes(None, J1), creds=(AGENT, extra), tokens=tokens)
    assert isinstance(got, Unavailable) and got.reason == act_trust.HISTORY_NOT_WIRED
    assert wire.calls == [] and tokens.calls == []


@pytest.mark.parametrize("keyed", [False, True], ids=["no_key", "key"])
def test_injected_transport_cannot_reach_trust_reads(tmp_path, keyed: bool) -> None:
    """(c) Object resembling old `Readers` with transport (`anon`, `history`) — its
    transport receives no trust source requests; all reads — through
    `open_url` of transport built by `load_trust`."""

    class Recorder:
        def __init__(self) -> None:
            self.sent: list[str] = []

        def send(self, request):  # noqa: ANN001
            self.sent.append(request.path)
            return v3.Response(200, body={})

    stale = Recorder()
    readers = SimpleNamespace(
        anon=stale, history=act_trust.Credential("profile:history"),
        as_credential=as_credential({}),
    )
    b = _with_history(tmp_path) if keyed else binding()
    got, wire = _decide(b, _self_reported(trust_routes(None, J1)), readers=readers)
    assert isinstance(got, act_trust.Trust)
    assert stale.sent == [] and wire.calls and got.transport is not stale


@pytest.mark.parametrize("stale_first", [False, True], ids=["clear", "stale_then_clear"])
def test_one_token_per_decision_through_journal(monkeypatch, tmp_path, stale_first: bool) -> None:
    """C7-01: real journal path (`journal_for` → `DevJournal` → `ForgeEpochs.head`) and
    `STALE` retry: `token_source` called exactly once per decision, every request — with T1,
    T2 does not appear in any header. Same `_Tokens` stands in place of
    default `history_token` — transport construction in re-reading would have called it."""
    from governance import act_journal

    tokens = _Tokens(TOKEN, "ghp_Second0value")
    monkeypatch.setattr(act_trust, "history_token", tokens)
    monkeypatch.setattr(act_trust.subprocess, "run", lambda *a, **k: pytest.fail("gh"))
    monkeypatch.setattr(act_journal, "_publisher_present", lambda: False)
    b = _with_history(tmp_path)
    journal = act_journal.journal_for(
        state_home=tmp_path / "state", run_id="r", binding=b, env={}, policy_repository_id=22
    )
    if stale_first:  # first journal response — STALE: load_trust re-reads snapshot
        real_status = journal.status
        answers = [act_trust.STALE]
        monkeypatch.setattr(
            journal, "status", lambda snap: answers.pop() if answers else real_status(snap)
        )
    got, wire = _decide(b, _self_reported(trust_routes(None, J1)), tokens=tokens,
                        journal=journal)
    assert isinstance(got, act_trust.Trust)
    assert tokens.calls == [tmp_path / "gh-history"]
    assert all(h.get("Authorization") == f"Bearer {TOKEN}" for _, h in wire.calls)
    assert not any("ghp_Second0value" in str(h) for _, h in wire.calls)
    heads = [p for p, _ in wire.calls if p == f"repositories/11"]
    assert len(heads) >= (2 if stale_first else 1)


@pytest.fixture()
def history_world(monkeypatch, tmp_path: Path):
    """Key in binding; agent profile — stand; `gh` forbidden.
    Returns `load(routes, journal) -> Trust | Unavailable`."""
    monkeypatch.setattr(act_trust.subprocess, "run", lambda *a, **k: pytest.fail("gh"))

    def run(routes: dict, journal: Journal) -> object:
        return _decide(_with_history(tmp_path), routes, journal=journal)[0]

    return run


@pytest.mark.parametrize(("repo", "role"), [(AP, "approval-policy"), (DT, "df-trust")])
def test_history_self_report_push_is_violation(history_world, repo: str, role: str) -> None:
    """R3, C1-01: `GET repos/{repo}` response via history transport with `push: true` —
    perimeter violation for this repo (event + refusal)."""
    routes = _self_reported(trust_routes(None, J1))
    routes[f"repos/{repo}"] = (200, {**routes[f"repos/{repo}"][1], **_perms(True)})
    journal = Journal()
    got = history_world(routes, journal)
    assert isinstance(got, Unavailable) and got.reason.startswith("perimeter violation: ")
    assert len(journal.records) == 1 and journal.records[0][0] == role
    assert journal.records[0][1].startswith(f"profile:history on {repo}: ")


@pytest.mark.parametrize("repo", [AP, DT])
@pytest.mark.parametrize(
    ("answer", "tail"),
    [
        ((200, {"full_name": "x"}), "credential permissions on source not obtained"),
        ((403, {"message": "Forbidden"}), "HTTP 403"),
    ],
    ids=["no_permissions", "http_403"],
)
def test_history_self_report_unreadable_is_unavailable(
    history_world, repo: str, answer: tuple, tail: str
) -> None:
    """R3, C1-01: no `permissions` or HTTP 403 via history transport — `Unavailable`
    without event, with credential label and repo."""
    routes = _self_reported(trust_routes(None, J1))
    routes[f"repos/{repo}"] = answer
    journal = Journal()
    got = history_world(routes, journal)
    assert isinstance(got, Unavailable) and journal.records == []
    assert f"self-report profile:history on {repo}: " in got.reason
    assert got.reason.endswith(tail)


def test_as_credential_never_called_for_history(tmp_path) -> None:
    """`readers.as_credential` receives only the passed non-history credentials."""
    asked: list[str] = []

    def recorder(cred: act_trust.Credential, path: str) -> Fact[object]:
        asked.append(cred.label)
        return Fact(Outcome.FOUND, _perms(), "ok")

    got, _ = _decide(_with_history(tmp_path), _self_reported(trust_routes(None, J1)),
                     readers=act_trust.Readers(recorder))
    assert isinstance(got, act_trust.Trust)
    assert asked == ["profile:agent", "profile:agent"]


@pytest.mark.parametrize(
    "why", ["history token profile /etc/df/gh-history not found", "gh auth token: exit 1"]
)
def test_broken_history_token_no_anonymous_fallback(tmp_path, why: str) -> None:
    """R5 / R-19, negative counterpart: key present, no token — no requests."""
    got, wire = _decide(_with_history(tmp_path), trust_routes(None, J1),
                        tokens=_Tokens(Unavailable(why)))
    assert isinstance(got, Unavailable) and got.reason == f"history token: {why}"
    assert wire.calls == []


# --- self-report matrix (C2-01: mechanism instead of point tests) ------------------
# Rows — credential kinds, columns — self-report states for one repo. Four kinds
# passed by `credentials()`, `profile:history` created by `load_trust` (key in binding).
# `gh_get` — recording stand. Non-clean cell differs from clean ONLY
# in state of that credential.

KINDS = ("profile:agent", "profile:merge", "profile:history", "env:GH_TOKEN", "env:GITHUB_TOKEN")
STATES = ("push", "no_permissions", "http_403")
CELLS = [(k, s, r) for k in KINDS for s in STATES for r in (AP, DT)]
ROLE = {AP: "approval-policy", DT: "df-trust"}


def _gh_answer(state: str, repo: str) -> Fact[object]:
    return {
        "push": Fact(Outcome.FOUND, _perms(True), "ok"),
        "no_permissions": Fact(Outcome.FOUND, {"full_name": repo}, "ok"),
        "http_403": unavailable(f"gh api repos/{repo}: HTTP 403"),
    }[state]


def _wire_answer(routes: dict, state: str, repo: str) -> tuple[int, object]:
    return {
        "push": (200, {**routes[f"repos/{repo}"][1], **_perms(True)}),
        "no_permissions": (200, {"full_name": repo}),
        "http_403": (403, {"message": "Forbidden"}),
    }[state]


def _matrix(monkeypatch, tmp_path: Path, cell: tuple[str, str, str] | None):
    """One `load_trust` run with all five kinds; `cell` — (kind, state, repo)
    of the single deviation or `None` (all clean)."""
    seen: list[tuple[act_trust.Credential, str]] = []
    kind, state, repo = cell or (None, None, None)

    def gh_get(cred: act_trust.Credential, path: str) -> Fact[object]:
        seen.append((cred, path))
        if cred.label == kind and path == f"repos/{repo}":
            return _gh_answer(state, repo)
        return Fact(Outcome.FOUND, _perms(), "ok")

    monkeypatch.setattr(act_trust, "gh_get", gh_get)
    monkeypatch.setattr(act_trust.subprocess, "run", lambda *a, **k: pytest.fail("gh"))
    routes = _self_reported(trust_routes(None, J1))
    if kind == "profile:history":
        routes[f"repos/{repo}"] = _wire_answer(routes, state, repo)
    creds = act_trust.credentials(
        {"GH_TOKEN": "tok-gh", "GITHUB_TOKEN": "tok-github"},
        agent_dir=tmp_path / "review", merge_dir=tmp_path / "merge",
    )
    journal = Journal()
    got, wire = _decide(_with_history(tmp_path), routes, creds=creds,
                        readers=act_trust.default_readers(), journal=journal)
    return got, journal, seen, creds, wire


def test_self_report_matrix_clean_routes_every_credential(monkeypatch, tmp_path) -> None:
    """Clean row: decision obtained; every passed credential reached `gh_get` AS THE SAME
    object for both repos; history — only via transport, with token header."""
    got, journal, seen, creds, wire = _matrix(monkeypatch, tmp_path, None)
    assert isinstance(got, act_trust.Trust) and journal.records == []
    assert {c.label for c in creds} == set(KINDS) - {"profile:history"}
    assert all(c.label != "profile:history" for c, _ in seen)
    for cred in creds:
        assert [p for c, p in seen if c is cred] == [f"repos/{AP}", f"repos/{DT}"]
    assert {p for p, h in wire.calls if h.get("Authorization") == f"Bearer {TOKEN}"} >= {
        f"repos/{AP}", f"repos/{DT}"
    }


@pytest.mark.parametrize(("kind", "state", "repo"), CELLS,
                         ids=[f"{k}-{s}-{ROLE[r]}" for k, s, r in CELLS])
def test_self_report_matrix_cell(monkeypatch, tmp_path, kind: str, state: str, repo: str) -> None:
    """Each non-clean cell: `push` — violation with event for exactly this credential and
    repo; `no_permissions`/`http_403` — `Unavailable` without event with credential label."""
    got, journal, seen, creds, _ = _matrix(monkeypatch, tmp_path, (kind, state, repo))
    assert isinstance(got, Unavailable)
    if kind != "profile:history":  # routing: this credential's self-report reached gh_get
        assert any(c.label == kind and p == f"repos/{repo}" for c, p in seen)
    if state == "push":
        assert got.reason.startswith("perimeter violation: ")
        assert journal.records == [(ROLE[repo], journal.records[0][1])]
        assert journal.records[0][1].startswith(f"{kind} on {repo}: ")
    else:
        assert journal.records == []
        assert f"self-report {kind} on {repo}: " in got.reason
```

`tests/df/test_stage2_config.py` (alongside `test_trust_unknown_key`; `TRUST` — file fixture):

```python
HISTORY = 'history_gh_config_dir = "/etc/df/gh-history"\n'


def test_trust_history_key_absent_unchanged() -> None:
    b = parse_trust(TRUST.format(transport="public"))
    assert b.history_gh_config_dir is None and b.root_id == ("github.com", 5, "main")


def test_trust_history_key_absolute_path() -> None:
    b = parse_trust(TRUST.format(transport="public") + HISTORY)
    assert b.history_gh_config_dir == "/etc/df/gh-history"


@pytest.mark.parametrize("value", ['""', '"gh-history"', '"./gh"', "1"],
                         ids=["empty", "relative", "dot", "int"])
def test_trust_history_key_rejects_bad_path(value: str) -> None:
    with pytest.raises(ConfigError, match="history_gh_config_dir: must be an absolute path"):
        parse_trust(TRUST.format(transport="public") + f"history_gh_config_dir = {value}\n")
```

`test_trust_unknown_key` remains: other unknown keys are rejected.

`tests/test_act_wiring.py` (new; **detector, not proof of completeness**: completeness is given by
the fact that `load_trust` does not accept transport from outside):

```python
"""Trust source transport is built only by `act_trust.history_transport` (C-1, C6).

DETECTOR, NOT PROOF OF COMPLETENESS. Scanner looks in `governance/` for
`AnonTransport` construction outside the factory in three forms: direct call, attribute
(`act_anon.AnonTransport(...)`) and via alias `from … import AnonTransport as T`.
Assignments and other bypasses it does not catch and need not: transport built
anywhere else does not reach the decision — `load_trust` builds its own. Registry
`WIRING_SITES` — known production locations for assembling decision dependencies; test runs
each through `load_trust` with history key (cross-check, not completeness).
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("steward")

from governance import act_status, act_trust  # noqa: E402
from governance.act_time import Unavailable  # noqa: E402
from tests.test_act_trust import (  # noqa: E402
    AP, J1, TOKEN, Journal, _perms, _self_reported, _Tokens, _Wire, as_credential, trust_routes,
)

ROOT = Path(__file__).resolve().parent.parent
ENV = {"REVIEW_GH_CONFIG_DIR": "/x/review", "MERGE_GH_CONFIG_DIR": "/x/merge"}
Site = Callable[[Path], tuple[act_trust.Readers, tuple[act_trust.Credential, ...]]]
_CTOR = "AnonTransport"
#: The only permitted construction location — excluded by name.
_FACTORY = frozenset({"governance/act_trust.py::history_transport"})


def _status_site(tmp_path: Path):
    state = SimpleNamespace(repo_slug="o/p", ws_id="w", target_dir=str(tmp_path), run_id="r")
    env = {**ENV, "XDG_CONFIG_HOME": str(tmp_path / "cfg"), "XDG_STATE_HOME": str(tmp_path)}
    deps = act_status.real_deps(state, env=env)
    return deps.readers, deps.creds


#: `<file>::<function>` → assembly of decision dependencies by this location. Task 15 adds
#: required row `governance/act_premerge.py::real_deps`.
WIRING_SITES: dict[str, Site] = {
    "governance/act_status.py::real_deps": _status_site,
}


def _constructions(rel: str, text: str) -> set[str]:
    """Locations of `AnonTransport` construction in three recognizable forms in one module."""
    tree = ast.parse(text)
    names = {_CTOR} | {
        a.asname
        for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
        for a in node.names if a.name == _CTOR and a.asname
    }
    found: set[str] = set()
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for node in ast.walk(fn):
            f = node.func if isinstance(node, ast.Call) else None
            if (isinstance(f, ast.Name) and f.id in names) or (
                isinstance(f, ast.Attribute) and f.attr == _CTOR
            ):
                found.add(f"{rel}::{fn.name}")
    return found - _FACTORY


@pytest.mark.parametrize(
    "src",
    [
        "from governance.act_anon import AnonTransport\ndef f():\n    AnonTransport()\n",
        "from governance import act_anon\ndef f():\n    act_anon.AnonTransport(token='t')\n",
        "from governance.act_anon import AnonTransport as T\ndef f():\n    T()\n",
    ],
    ids=["direct", "attribute", "import_alias"],
)
def test_detector_sees_claimed_forms(src: str) -> None:
    assert _constructions("governance/x.py", src) == {"governance/x.py::f"}


def test_detector_excludes_only_the_factory() -> None:
    src = ("from governance.act_anon import AnonTransport\n"
           "def history_transport(b):\n    return AnonTransport()\n"
           "def default_readers():\n    return AnonTransport()\n")
    assert _constructions("governance/act_trust.py", src) == {
        "governance/act_trust.py::default_readers"
    }


def test_no_trust_transport_outside_factory() -> None:
    found = {
        site
        for path in sorted((ROOT / "governance").rglob("*.py"))
        if path.name != "act_anon.py"
        for site in _constructions(path.relative_to(ROOT).as_posix(), path.read_text("utf-8"))
    }
    assert found == set()


@pytest.mark.parametrize("site", sorted(WIRING_SITES))
def test_wiring_site_decides_with_history_token(monkeypatch, tmp_path: Path, site: str) -> None:
    """Location assembly passes closed set of credential forms, and history token with `push`
    on source gives perimeter violation, not decision."""
    with_key = act_trust.Binding(
        "github.com", 11, "owner/df-trust", "main", 22, "public", tmp_path / "gh-history"
    )
    routes = _self_reported(trust_routes(None, J1))
    routes[f"repos/{AP}"] = (200, {**routes[f"repos/{AP}"][1], **_perms(True)})
    monkeypatch.setattr(act_trust, "load_binding", lambda *a, **k: with_key)
    monkeypatch.setattr(act_trust, "gh_get", as_credential({}))
    readers, creds = WIRING_SITES[site](tmp_path)
    got = act_trust.load_trust(readers, with_key, Journal(), creds=creds,
                               open_url=_Wire(routes), token_source=_Tokens(TOKEN))
    assert isinstance(got, Unavailable)
    assert got.reason.startswith("perimeter violation: profile:history on ")
```

Calls in tests are not scanned; `act_anon.py` — class definition, not construction location.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --group governance pytest tests/test_act_anon.py tests/test_act_trust.py tests/test_act_context.py tests/df/test_stage2_config.py tests/test_act_wiring.py -v`
Expected: FAIL — `TypeError: AnonTransport.__init__() got an unexpected keyword argument 'token'`,
`TypeError: load_trust() got an unexpected keyword argument 'open_url'`, `AttributeError: …
'history_token'`, `TrustError: trust.toml: keys …` on `HISTORY_TOML`, `ConfigError: trust.toml:
unknown key 'history_gh_config_dir'`. Tests 11b with `[anon]` — PASS (guarantees untouched).

- [ ] **Step 3: Transport with the history token** — `governance/act_anon.py` (module docstring:
  "without credentials or with read-only history token, spec rev 18 §6.2"):

```python
class AnonTransport:
    """`Transport` steward of trust sources: without credentials or with read-only
    history token (spec rev 18 §6.2); built only by `act_trust.history_transport`;
    `sent` — paths sent to the network."""

    def __init__(
        self,
        *,
        open_url: Callable[..., Any] | None = None,
        timeout: float = TIMEOUT,
        token: str | None = None,
    ) -> None:
        self._open = open_url or _default_open()
        self._timeout = timeout
        self._token = token
        auth = {} if token is None else {"Authorization": f"Bearer {token}"}
        self._headers = _HEADERS | auth
        self._memo: dict[str, Any] = {}
        self.sent: list[str] = []

    # send — unchanged; _fetch builds request with `headers=self._headers`, and
    # delivery failure — `cls(None, error=self._mask(f"anon: {type(exc).__name__}: {exc}"))`

    def _mask(self, text: str) -> str:
        """Token value in failure text — `***` (R1)."""
        return text if self._token is None else text.replace(self._token, "***")
```

Redirects are not followed (`_NoRedirect`), environment proxies are not used
(`ProxyHandler({})`) — so the token header does not go to `Location` or into proxy;
`API` — `https://api.github.com/`, transport has no other host.

- [ ] **Step 4: Binding key, token, factory, decision entry** — `governance/act_trust.py`
  (imports: `re`, `field` from `dataclasses`):

```python
HISTORY_KEY = "history_gh_config_dir"
HISTORY_LABEL = "profile:history"
HISTORY_NOT_WIRED = "self-report: credential not from the closed set credentials()"
_TOKEN_FORM = re.compile(r"[A-Za-z0-9_]+")
#: Closed set of `credentials()` forms: label → (has gh_config_dir, has token).
_CRED_SHAPES = {
    "profile:agent": (True, False),
    "profile:merge": (True, False),
    "env:GH_TOKEN": (False, True),
    "env:GITHUB_TOKEN": (False, True),
}


@dataclass(frozen=True)
class Binding:
    """Protected binding `/etc/df/trust.toml` (spec B §3.7; R-6; C-1 — `HISTORY_KEY`)."""

    host: str
    df_trust_repository_id: int
    df_trust_full_name: str
    df_trust_branch: str
    approval_policy_repository_id: int
    transport: str
    history_gh_config_dir: Path | None = None


@dataclass(frozen=True)
class Credential:
    """Credential the process HOLDS: `gh` profile or environment token."""

    label: str
    gh_config_dir: Path | None = None
    token: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Readers:
    """Self-report of passed credentials (`gh api` under each). No trust source
    transport here: `load_trust` builds it (Task 11c, C6)."""

    as_credential: Callable[[Credential, str], Fact[object]]


@dataclass(frozen=True)
class TrustSnapshot:
    """`source.env` and epoch journal from ONE snapshot; `transport` — what read it."""

    root: TrustRoot
    full_name: str
    source: SourceV2
    epochs: tuple[Epoch, ...]
    transport: Any = field(default=None, repr=False, compare=False)


# Trust: same fields; new property
#     @property
#     def transport(self) -> Any:
#         return self.snapshot.transport


def default_readers() -> Readers:
    """Live self-report: `gh api` under credential."""
    return Readers(gh_get)


def history_transport(
    binding: Binding,
    *,
    open_url: Callable[..., Any] | None = None,
    token_source: Callable[[Path], str | Unavailable] | None = None,
) -> AnonTransport | Unavailable:
    """Single place where trust source transport is built (C-1, C6):
    no key — anonymous; key `D` — token `(token_source or history_token)(D)`
    exactly once; failure — `Unavailable(f"history token: {reason}")`."""


def _creds_refusal(creds: Sequence[Credential]) -> Unavailable | None:
    """Every credential — form from `_CRED_SHAPES`, otherwise `HISTORY_NOT_WIRED`."""


def _history_self_report(transport: Any, snap: TrustSnapshot) -> Found:
    """Self-report of `profile:history` via decision transport: `GET repos/{repo}`
    for both trust repos via `transport_fact`, verdict — `permissions_refusal`;
    violation `(role, f"profile:history on {repo}: …")`, unavailability
    `Unavailable(f"profile:history self-report on {repo}: …")`."""


def load_trust(
    readers: Readers,
    binding: Binding,
    journal: Journal,
    *,
    creds: Sequence[Credential],
    open_url: Callable[..., Any] | None = None,
    token_source: Callable[[Path], str | Unavailable] | None = None,
) -> Trust | Unavailable:
    """Required checks before decision (12a) on transport it builds itself
    (order — Task 11c rules)."""


def transport_fact(transport: Any, cred: Credential, path: str) -> Fact[object]:
    """`GET <path>` via decision transport; not 200 or not object — `unavailable(
    f"GET {path} ({cred.label}): HTTP {status} {error}")`."""


def history_token(config_dir: Path) -> str | Unavailable:
    """Token of `history` profile: `gh auth token --hostname github.com` under
    `GH_CONFIG_DIR=<config_dir>`, env without `_GH_ENV_DROPPED`, `timeout=60`.
    `<config_dir>/hosts.yml` not a file — `Unavailable` BEFORE running `gh` (R-20).

    Safe reason format (C1-02): only fixed strings
    `f"gh auth token ({HISTORY_LABEL}): " + <tail>`, where tail — `exit code
    {rc}` | `empty output` | `output not in token form` | `{type(exc).__name__}`
    (`OSError`, `TimeoutExpired`). stdout, stderr and `str(exc)` never
    appear in reason — not in full, not as a slice."""
```

`parse_binding`: key check — `set(_BINDING_KEYS) <= keys <= set(_BINDING_KEYS) | {HISTORY_KEY}`
(message preserves «keys …» — registry string `keys`); value of `HISTORY_KEY`, if present, —
`str` with `Path(value).is_absolute()`, otherwise `TrustError(f"trust.toml: {HISTORY_KEY} — absolute
path")`; in `Binding` — `Path(value)` or `None`. `gh_get` first line refuses
`profile:history` (`unavailable(f"gh api {path} ({HISTORY_LABEL}): history token self-report —
only via history transport")`). `_snapshot_for_decision`, `_rulesets`, `_rebase` receive
transport as argument instead of `readers.anon`; `load_anchor_times(trust, t)` and `load_ranges(trust,
anchor_at, t, journal)` read `trust.transport` (and pass it to `act_facts.activation`/
`history`, `policy_set`); `_self_report` — unchanged (receives only forms
`_CRED_SHAPES`). `act_context.delivery_verdict` — `load_anchor_times(trust, t)`,
`load_ranges(trust, anchors, t, journal)`.

- [ ] **Step 4a: Installer parser** — `df/stage2_config.py` per Produces (`df.stage2_config`):
  field `history_gh_config_dir: str | None = None` last in `TrustBinding`, check in
  `__post_init__`, optional key in `_check_keys`, value `data.get(...)` to constructor.
  Schema and other keys unchanged; `TrustBinding` consumers (`df/run_start.py`,
  `df/publisher/perimeter.py`) do not read the field.

- [ ] **Step 5: `act_journal` and `act_status` of Task 14** — `governance/act_journal.py` per
  Produces (`act_journal`): `DevJournal.status(snap)` and `record(snap, …)` with first line
  `self.epochs.via(snap.transport)`; `Reread` type is removed. `governance/act_status.py`: in
  `real_deps` journal closure — `act_journal.journal_for(state_home=…, run_id=…,
  binding=binding, env=env, policy_repository_id=…)` (was `reread=lambda:
  act_trust.read_trust_snapshot(readers.anon, binding)`; `readers` closure argument no longer
  used, `Deps.journal` signature unchanged); `Deps(readers=act_trust.default_readers(), …,
  creds=act_trust.credentials(env, agent_dir=agent, merge_dir=merge), …)` — signatures unchanged;
  in `live_policy` — `act_trust.load_anchor_times(trust, now)`, `act_trust.load_ranges(trust,
  anchors, now, journal)`. `real_deps` docstring: "Live dependencies: binding, `gh` self-report,
  journal (R-5); trust source transport built by `load_trust` (Task 11c)". `act_facts`
  docstrings — per Files.

- [ ] **Step 6: Run tests to verify they pass**

Run: `uv run --group governance pytest tests/test_act_anon.py tests/test_act_trust.py tests/test_act_context.py tests/test_act_journal.py tests/test_act_status.py tests/df/test_stage2_config.py tests/test_act_wiring.py tests/test_author_sandbox_invariant.py -v`
Expected: PASS (`test_spawn_and_dynamic_load_sites_match_the_contract` — without contract edit,
R-22). Then full suite: `uv run pytest -q` and `GOVERNANCE_REQUIRED=1 uv run --group governance
pytest -q`. ruff, pyrefly — clean.

- [ ] **Step 7: Mutation pass** — in scratch copy (`git worktree add` to temp dir), one
  mutation per named test run; surviving mutant blocks commit, table "mutation →
  failing test" — in PR description. **Precondition:** Step 6 baseline run all green, including
  the full matrix (`test_self_report_matrix_*`, 31 cases); mutation counts only if
  test fails on a routing, refusal or event assertion (`assert` after
  `load_trust`/`gh_get` in test body), not on stand assembly (`_matrix`, `_decide`, fixtures) —
  in PR description each mutation names the failing `assert` line (C3-02):

  | # | Mutation | Must fail |
  |---|---|---|
  | 1 | `__init__`: `Authorization` header not added / always added | `test_token_only_in_authorization_header[token]` / `[anon]` |
  | 2 | `_mask` returns text as-is | `test_token_never_in_error_sent_or_memo` |
  | 4 | `parse_binding`: key required / any extra key allowed / absolute path check removed | `test_binding_history_key_optional` / `test_binding_rejects_bad_text[keys]` / `test_binding_history_key_must_be_absolute_path` |
  | 5 | `history_token`: no `hosts.yml` check / no env cleanup / no exit code check / empty / form | `…_failures_are_unavailable[missing,no_hosts]` / `test_history_token_spawn_argv_and_env` / `[exit]` / `[empty]` / `[form]` |
  | 5a | `history_token`: `done.stderr`, `done.stdout` or `str(exc)` added to reason (removing safe format C1-02) | `test_history_token_failures_are_unavailable[exit,empty,form,oserror,timeout]`, `test_history_token_error_absent_from_final_reason` |
  | 6 | `history_transport`: token failure → anonymous transport / token read on absent key | `test_broken_history_token_no_anonymous_fallback`, `test_history_token_error_absent_from_final_reason` / `test_history_transport_built_from_binding` |
  | M1 | `load_trust` takes transport from caller (`getattr(readers, "anon", None) or history_transport(...)`) | `test_injected_transport_cannot_reach_trust_reads[no_key,key]` |
  | M2 | `load_trust` skips `_history_self_report` | `test_history_self_report_push_is_violation`, `test_self_report_matrix_cell[profile:history-push-…]`, `test_wiring_site_decides_with_history_token` |
  | M3 | token read twice, transport built with second value (`token_source(D)` repeated) | `test_history_transport_built_from_binding` (`tokens.calls == [D]`, header `Bearer TOKEN`) |
  | M5 | `ForgeEpochs.head` builds transport itself (`history_transport(self._binding)`) instead of `via` / `STALE` repeat in `_snapshot_for_decision` builds new transport | `test_one_token_per_decision_through_journal[clear]` / `[stale_then_clear]` (`tokens.calls == [D]`, no `ghp_Second0value` in headers) |
  | M4 | `_creds_refusal`, individually: (i) removed entirely; (ii) no label check in `_CRED_SHAPES`; (iii) no `gh_config_dir` requirement for profile; (iv) no `token` requirement for env; (v) no `token` ban for profile; (vi) no `gh_config_dir` ban for env | (i) all `test_caller_history_credential_refused_before_io` cases; (ii) `[…-history_dir,history_token,unknown_label]`; (iii) `[…-agent_without_dir,merge_without_dir]`; (iv) `[…-gh_token_without_token,github_token_without_token]`; (v) `[…-profile_with_token]`; (vi) `[…-env_with_dir]` |
  | 7 | `profile:history` self-report via `readers.as_credential` instead of transport | `test_as_credential_never_called_for_history`, `test_history_self_report_push_is_violation` |
  | 7a | `transport_fact` replaces `permissions` with clean ones (`push/maintain/admin = false`) | `test_history_self_report_push_is_violation[approval-policy,df-trust]`, `test_transport_fact_passes_body_exactly` |
  | 7b | `_self_report`: for passed credentials ready clean `permissions` instead of `readers.as_credential` | `test_self_report_matrix_cell[profile:agent-…]`, `[profile:merge-…]`, `[env:GH_TOKEN-…]`, `[env:GITHUB_TOKEN-…]` (all states), `test_self_report_matrix_clean_routes_every_credential` |
  | 7c | `_self_report` replaces credential object with copy or loses one type | `test_self_report_matrix_clean_routes_every_credential` (object identity and set membership assertions) |
  | 8 | `gh_get` refusal for `profile:history` removed | `test_gh_get_refuses_history_profile` |
  | 10 | `Credential.token` with `repr=True` | `test_credential_repr_hides_token` |
  | 11 | `transport_fact`: status not checked | `test_transport_fact_failure_is_unavailable`, `test_history_self_report_unreadable_is_unavailable[http_403-…]` |
  | 12 | detector: does not expand `import … as` / does not see attribute call / excludes file, not factory | `test_detector_sees_claimed_forms[import_alias]` / `[attribute]` / `test_detector_excludes_only_the_factory` |
  | 13 | `parse_trust`: key not in optional | `test_trust_history_key_absolute_path`, `test_binding_history_key_agrees_with_installer` |
  | 14 | `TrustBinding.__post_init__`: absolute path check removed | `test_trust_history_key_rejects_bad_path[empty,relative,dot]` |

  Registry rows for Task 16 (`tests/test_act_identity_table.py` created in Task 16, comes
  later — its implementer adds these rows; Task 16 listing is marked):
  new judgment sites `act_trust.history_token` (`profile`, `exit`, `empty`, `form`, `spawn`;
  mutations 5, 5a), `act_trust.history_transport` (`token_unavailable` — test
  `test_broken_history_token_no_anonymous_fallback`, mutation 6), `act_trust._creds_refusal`
  (`shape` — `HISTORY_NOT_WIRED`, test `test_caller_history_credential_refused_before_io`, mutation
  M4), `act_trust._history_self_report` (`violation` — `isinstance(verdict, Violation)`, test
  `test_history_self_report_push_is_violation`, mutations M2, 7, 7a; `unreadable` — test
  `test_history_self_report_unreadable_is_unavailable`, mutation 11), `act_trust.transport_fact`
  (`http`); new rows `act_trust.parse_binding#history_path`,
  `act_trust.gh_get#history_label`, `act_trust.load_trust#own_transport` (`MODIFIED_EXISTING`,
  test `test_injected_transport_cannot_reach_trust_reads`, mutations M1, M3); string literal
  `parse_binding/keys` — per new key check; `act_trust.default_readers` remains
  `NOT_JUDGMENT` (`_BUILD`); `act_journal.ForgeEpochs.head#no_transport` (`MODIFIED_EXISTING`,
  test `test_forge_epochs_without_transport_unavailable`); in `NOT_JUDGMENT` —
  `act_journal.ForgeEpochs.via` (`_BUILD`), `act_trust.Trust.transport` (`_BUILD`),
  `act_anon.AnonTransport._mask` (text masking; no refusal). Mutation rows go into mandatory Task 16 Step 4a pass.

- [ ] **Step 8: Commit**

```bash
git add governance/act_anon.py governance/act_trust.py governance/act_context.py \
  governance/act_journal.py governance/act_status.py governance/act_facts.py \
  df/stage2_config.py TODO.md tests/test_act_anon.py tests/test_act_trust.py \
  tests/test_act_context.py tests/test_act_journal.py tests/df/test_stage2_config.py \
  tests/test_act_wiring.py
git commit -m "feat(act): read-only history token for trust sources (C-1, spec rev 18 §6.2)"
```

**Out of scope:**
- **R8, installer side** — handoff to installer stage 2b/3 (spec B): writing key
  `darkfactory setup-trust`, profile and self-report check `darkfactory doctor`, human step
  «create PAT (R4) and `history` profile: `GH_CONFIG_DIR=<dir> gh auth login --hostname
  github.com --with-token`». Key parsing (`parse_trust`) — already in this task. Task creates
  devtools `TODO.md` item (`slug: df-trust-history-token`). **Human does not write key on
  host with `df` version before this task**: old `parse_trust` rejects unknown key
  (`darkfactory doctor`, publisher and `run_start` will fail on binding parse); without key act
  works anonymously (R5).
- **steward instruction** (`docs/approval-facts-v3.md:79–86`, «Notes §12» item 1) is stale —
  inbox-issue steward#232 (sent by controller); steward code unchanged. **Resolved 02.11:** steward#232 closed (steward #233, `ef0e511`, text only: history transport may carry read-only token), no repin needed.
- Live quota measurement (5000/h, `x-ratelimit-remaining` remainder per decision) — in Task 18 acceptance
  together with `Trust.transport.sent` log.

### Task 13: Node path — common entry, request creation, ledger, finalize to envelope, stop, audit

Executed after Task 14 (its `load_history`, `Statuses`, `Deps`, `mode_probe`/`live_policy`).
Revision b1: B1-5 (mode by history, without R-1), B1-1 (binding via `act_identity`), B1-15
(delivery of envelope and stop to DB), B1-17 (complete commit composition).

**Files:**
- Create: `governance/act_node.py` (all new node logic; `approve_node` only branches)
- Modify: `governance/approve_node.py` — `_advance` ~1627 (common entry), `_propose` ~366 and
  `propose_from_source` ~664 (creation mode), `_sync_branch_to_snapshot` ~1192 (manifest in
  candidate commit), `_publish_candidate` ~1410 / `_candidate_body` ~1491 / `_policy_ref` ~866
  (label, body, texts), `_try_agent_merge` ~2451 (`form=`); `_legacy_outcome` — from Task 14
  (Step 3a)
- Modify: `governance/approval_ledger.py` (`start_request(..., act, generations)`,
  `extend_request(..., generation)`, `record_review_act`, `record_audit`, `audit_events`)
- Modify: `governance/act_decision.py` (public `find_act`), `governance/act_envelope.py`
  (public `expected_envelope`; Step 8 — `node_history`, removal of `generation_refusal`)
- Modify: `governance/act_status.py` (Step 8 — `Statuses._compute` without `generation_refusal`)
- Modify: `governance/ops.py` (`Ops.pr_body_fact` + `RealOps`)
- Modify: `governance/runner.py` (`reopen` ~1172 — stop before wave; `resume` ~899 — audit;
  `_print_status` ~4093 — audit events)
- Test: `tests/test_act_node.py`, `tests/test_act_ops_body.py`; `tests/test_act_envelope.py` (two
  Part A expectation edits, Step 8) and `tests/test_act_status.py` (Step 8);
  `tests/test_governance_approve_node.py`,
  `tests/test_governance_approval_ledger.py`, `tests/test_governance_runner.py` — no expectation
  edits (old path regression)

**Interfaces:**
- Consumes: Tasks 5, 5a, 8, 10, 11a, 12, 12a, 14.
- Produces:
  `act_node.HUMAN_APPROVAL_LABEL = "human-approval-required"`, `WAITING_HUMAN_APPROVAL`,
  `WAITING_DELIVERY`; `act_node.DEPS_FACTORY: Callable[[RunState], act_status.Deps]` (substitution point);
  `act_node.Creation(act: str | None, pin: PolicyPin | None, history: History)`;
  `act_node.creation(state, ops, deps) -> Creation` (refusals — `RuntimeError`; unresolved —
  `_unresolved`);
  `act_node.request_of(state, dag, op, key) -> NodeRequest`;
  `act_node.manifest_file(state, dag, op, key) -> tuple[str, str] | None`;
  `act_node.label_for(op) -> str`;
  `act_node.route(state, ops, dag, op, key, step) -> ApprovalOutcome | None` — `None` means "old
  code continues" and returned only: no candidate-PR; PR open/closed without manifest;
  merged without manifest in `PRE_MIGRATION` product (mode by history, B1-5); `LegacyAccepted`
  after `resolve`;
  `act_node.envelope_commit_defect(state, ops, expected, head) -> str | None`;
  `act_node.reopen(state, ops, dag, node) -> str | None` (`None` — node has no active
  `review/v1` approval);
  `act_node.audit_late_dismissals(state, ops, key, deps=None) -> int`;
  `approval_ledger.record_review_act(state, key, accepted, delivery, activation_commit,
  unverified, trust_root) -> None` (no defaults); `approval_ledger.record_audit(state, key,
  event) -> bool`, `approval_ledger.audit_events(state, key) -> list[dict]`;
  `act_decision.find_act(head_sha, effective, policy) -> ReviewView | None`;
  `act_envelope.expected_envelope(current, node, review_id) -> Envelope`;
  `act_envelope.node_history(history, node) -> NodeHistory` (`current`, `generation`, `top`,
  `ignored: tuple[Ignored, ...]`), `act_envelope.Ignored(event, reason)`; removed —
  `act_envelope.generation_refusal` (Step 8);
  `Ops.pr_body_fact(repo_slug, pr) -> Fact[str]`.

**Part A notes p. 9 — owner decision 01.11: variant (B).** Owner's words (01.11):

> "P. 9 — B, with unified history state computation. B-1 — local content hash is acceptable
> as optimization, but it does not replace approval check. Before a successful no-op for review/v1
> current admission is verified."

Essence: one delivered stop with a **non-active** generation number, or a request with
a **non-increasing** generation (both — first-parent DB records, cannot be rewritten) per Part A
code (`act_envelope.generation_refusal`) made a node "not approved" permanently. Per decision such records
are **ignored**: they do not become node events and do not advance the active generation; the next
request with a larger generation approves the node as usual. Node history state is computed
**once** — `act_envelope.node_history(history, node) -> NodeHistory(current, generation, top,
ignored)` (Step 8); `current_event`, `next_generation`, `envelope_refusal`, `Statuses`
(`of`/`is_review`/`_stopped`), `act_node.reopen` and `generation_of` derive from it;
`generation_refusal` removed — no second skip rule anywhere. The stop written by
`act_node.reopen` always carries the active generation (`node_history(...).current`).

Decision history (before decision): variant (A) — "block stays", exit — new workstream;
rejected: one DB record — node denial of service. Risk (B), accepted by owner:
history may carry a record not created by this code (only removing or ignoring);
it grants no authority.

**Common entry (spec §10 "before reader selection, for both paths"; §2 "mode — from manifest").**
Routing — in `_advance`, before selection of any step except creation:

```python
def _advance(state, ops, dag, op, key):
    step = al.next_step(op)
    if step is not al.Step.CREATE_CANDIDATE:
        from governance import act_node

        routed = act_node.route(state, ops, dag, op, key, step)
        if routed is not None:
            return routed
    ...  # previous code unchanged
```

`route` in order: (1) PR facts (`_pr_facts`), head `headRefOid`, state; (2) manifest from
**PR head** (`ops.repo_file_fact(slug, head, manifest_path(ws, key))`: `FOUND` → `parse_manifest`,
`RequestError` → `invalidate_request`; `ABSENT` → no marker; `UNAVAILABLE` → `_unresolved`);
(3) mirrors: `op.get("act") == "review/v1"` ⇔ manifest present, otherwise `invalidated` (acceptance #13,
P1-2); for `review/v1` — `mirror_mismatch(req, key, op, body)` (body — `pr_body_fact`) and run binding —
`act_identity` (`RequestIdentity(state.repo_slug, state.ws_id, key)`:
`manifest_refusal`, `paths_refusal` per paths `_rel(state, _filename(dag, n))`) and
`upstream_pins[n]` = `bundle_inputs.direct_blobs(..., ref=head)`; divergence → `invalidated`; (4) PR open without manifest → `None`; open with manifest → live
rule (`live_policy_refusal` against `act_status.live_policy`), then `open_review` + D1
(`find_act`) on head: no act → `WAITING_HUMAN_APPROVAL`; act found → `ops.merge` (wiring,
Task 15 precheck) → `WAITING_DELIVERY`; (5) closed without merge → `None`; (6) merged: without
manifest — `mode_probe`: product pre-migration (`PRE_MIGRATION`: no `ACT_MODE[P]` record
ever) → `None` — admission on empty mode history gives same legacy outcome (§10);
`Unavailable` (no binding, deleted record, rollback) → `_unresolved`; otherwise `delivery_verdict`
(Task 12a) with `legacy` =
`_legacy_outcome` (only for unmarked request) → `LegacyAccepted` → `None`; `Accepted` →
`record_review_act` (idempotent) → finalize; `Rejected` → `invalidated: <code>: <detail>`;
`Ambiguous` → `_unresolved` with `--repropose` exit; `Unavailable` → `_unresolved` (for
`actor_unresolved` (O15) text names `--repropose`: PR facts will not change). For post-merge steps
(`FINALIZE`, `AWAIT_FINALIZE_MERGE`) `route` executes the same p. 1–6 on the merged
candidate head at **every** entry — decision is reestablished from facts, not taken from `op`.

**Request creation.** `act_node.creation(state, ops, deps, live)` before first record, `live` —
`mode_probe` (revision b1): `Unavailable` → creation refusal (`_unresolved`, not legacy);
`PRE_MIGRATION`/`merge` → no marker (unless `draining`); `review` and `settings.review_v1` →
`review/v1` (node generation — `next_generation(history, node)`, pin — current activation and its
`files_sha256`); `review` without `review_v1` → creation refusal with reason; `merge`/no record on
`draining` → creation refusal without marker. Joining a live step request — only same
act version and same pin. Manifest written to candidate commit (`_sync_branch_to_snapshot`), in
`op` — `ledger_view(req)` (fields `act`, `generations`, `policy` = pin); PR body — lines
`act: review/v1`, `policy-activation: <sha>`; label `human-approval-required`.

**Finalize `review/v1`.** Only from `route`. Envelopes `envelope_path(ws, node)` — content
`render_envelope(expected_envelope(DeliveredRequest(merge_commit, head, req), node, review_id))`;
node frontmatter untouched. Finalize-PR merge — previous ADR-ECO-011 D5 path
(`finalize_merge_policy`, scope-attestation, `_try_agent_merge`), but form check —
`envelope_commit_defect`: commit touches exactly the request node envelope paths, each content —
expected. After finalize merge — envelopes read **at finalize merge-commit** and verified
byte-by-byte, the merge-commit itself must be reachable from base (`is_ancestor`; B1-15) — otherwise
`invalidated`; unresolvable reachability — `_unresolved` (R-11). Retry after failure takes saved `finalize_head_sha`
(no second envelope, Review Focus 5).

**Reopen.** `runner.reopen` as first step (after local refusals and dirty-tree check,
before `state` edit) calls `act_node.reopen`: node has active event — delivered
`review/v1` request → separate PR `stop/<ws-id>-<node>-g<gen>` with single file
`stop_path(ws, node, gen)` (generation — active), agent merge (`merge-pr.sh`; approving
review verified before call, like finalize), verified `state=MERGED`, stop-PR merge-commit
reachable from base and carries exactly the expected `StopRecord(node, gen, …)` record per `stop_path`
(B1-15), and re-read base history (`load_history`) names exactly this stop at this merge-commit as
the node's active event (revision b2: "stopped" judgment — same entry as status);
before this `reopen` refuses and node remains approved. Retry finds its stop-PR by branch.

**Late dismissal audit (§8, acceptance #10).** `audit_late_dismissals` — on run `resume` and on
`--approve-node` call for finished `review/v1` requests: dismissals with `created_at > merged_at` →
`record_audit(key, {"event": "review_dismissed_after_delivery", "review_id", "at"})`, idempotent
per `review_id`. Terminal request record not mutated (§I4): audit events live in adjacent
record `state.ops["audit-<key>"]` (its key not parsed as request — `requests` requires exactly
three numbers after `approve-`). `_print_status` shows them.

- [ ] **Step 1: Write the failing tests** — `tests/test_act_node.py`:

```python
"""review/v1 node path (Task 13; acceptance #1, 8, 10, 13, 24; Review Focus 5)."""

from __future__ import annotations

import subprocess
from dataclasses import fields, replace
from pathlib import Path

import pytest

pytest.importorskip("steward")

from steward.approvalfacts import v3  # noqa: E402

from governance import act_context, act_facts, act_node, act_status, act_trust  # noqa: E402
from governance import approval_ledger as al  # noqa: E402
from governance import approve_node as an  # noqa: E402
from governance import node_approval as na  # noqa: E402
from governance.act_check import ActivationView  # noqa: E402
from governance.act_decision import Accepted, DeliveryView, Rejected, ReviewView  # noqa: E402
from governance.act_envelope import (  # noqa: E402
    DeliveredRequest,
    Envelope,
    StopRecord,
    envelope_path,
    parse_envelope,
    render_envelope,
    render_stop,
    stop_path,
)
from governance.act_epochs import Epoch  # noqa: E402
from governance.act_policy import parse_policy_set  # noqa: E402
from governance.act_request import (  # noqa: E402
    NodeEntry,
    NodeRequest,
    PolicyPin,
    manifest_path,
    parse_manifest,
    render_manifest,
)
from governance.act_settings import ActSettings  # noqa: E402
from governance.act_source import SourceV2  # noqa: E402
from governance.act_time import Ambiguous, Unavailable, parse_ts  # noqa: E402
from governance.facts import Fact, Outcome  # noqa: E402
from tests.act_cases import FILES  # noqa: E402
from tests.test_governance_approve_node import (  # noqa: E402
    SLUG,
    WS_ID,
    Ops,
    World,
    _git,
    drive_to_approved,
    _make_world,
    _show,
    approve,
    merge_pr,
)

ACT = "a" * 40
NOW = parse_ts("2026-10-12T12:00:00Z")
SOURCE = SourceV2("owner/approval-policy", "main", ACT, frozenset({"owner"}))
MODES = f"schema: approval-policy-modes/v1\nmodes:\n  {SLUG}: review\n".encode()
POLICY = parse_policy_set(ACT, {**FILES, "policy/modes.yaml": MODES})
ROOT = act_trust.TrustRoot("github.com", 11, "main", "s" * 40)


def trust(unverified: tuple[str, ...] = ()) -> act_trust.Trust:
    snap = act_trust.TrustSnapshot(ROOT, "owner/df-trust", SOURCE, (Epoch(1, ACT),))
    return act_trust.Trust(snap, unverified)


class BodyOps(Ops):
    """approve_node stand + PR body and manifest files from origin (stand's forge
    returns only policy files via `repo_file_fact`)."""

    def pr_body_fact(self, repo_slug: str, pr: int) -> Fact[str]:
        return Fact(Outcome.FOUND, self.forge.prs[pr]["body"], "ok")

    def repo_file_fact(self, repo_slug, sha, path):
        if "/approvals/requests/" not in path:
            return super().repo_file_fact(repo_slug, sha, path)
        done = subprocess.run(
            ["git", "-C", str(self.forge.origin), "show", f"{sha}:{path}"],
            capture_output=True, text=True, check=False,
        )
        if done.returncode != 0:
            return Fact(Outcome.ABSENT, None, "file absent")
        return Fact(Outcome.FOUND, done.stdout, "ok")

    def prs_containing_commit(self, repo_slug, sha):
        return [{"number": n, "state": "MERGED", "mergeCommit": sha}
                for n, rec in self.forge.prs.items()
                if (rec.get("mergeCommit") or {}).get("oid") == sha]


class Stand:
    """Trust and review facts substitutes; `verdict` — candidate delivery outcome."""

    def __init__(self, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
        self.world = world
        self.settings = ActSettings(review_v1=True, draining=False)
        self.binding: object = object()
        self.mode = "review"
        self.mode_unset: str | None = None  # reason for Unavailable product mode
        self.unverified: tuple[str, ...] = ()
        self.effective: dict[str, ReviewView] = {}
        self.verdict: object = None
        self.dismissals: tuple[v3.Dismissal, ...] = ()
        monkeypatch.setattr(act_node, "DEPS_FACTORY", lambda state: self.deps())
        monkeypatch.setattr(act_status, "mode_probe", lambda state, deps=None: self.probe())
        monkeypatch.setattr(act_facts, "open_review", lambda t, repo, pr: self.facts(pr))
        monkeypatch.setattr(act_facts, "effective", lambda facts, clock: dict(self.effective))
        monkeypatch.setattr(act_context, "delivery_verdict", self.deliver)
        monkeypatch.setattr(act_status.Decider, "trust", lambda d: trust(self.unverified))

    def deps(self) -> act_status.Deps:
        return act_status.Deps(readers=None, binding=self.binding, journal=lambda r, b: None,
                               creds=(), gh=None, now=lambda: NOW, sleep=lambda s: None,
                               settings=self.settings)

    def probe(self) -> act_status.LivePolicy | Unavailable:
        return Unavailable(self.mode_unset) if self.mode_unset else self.live()

    def live(self) -> act_status.LivePolicy:
        policy = POLICY if self.mode == "review" else parse_policy_set(ACT, FILES)
        activation = ActivationView(("activation", ACT), ACT, parse_ts("2026-10-12T08:00:00Z"))
        return act_status.LivePolicy(self.mode, trust(self.unverified), None, activation, policy)

    def facts(self, pr: int) -> v3.ReviewFacts:
        head = self.world.forge.head_of(self.world.forge.prs[pr]["branch"])
        return v3.ReviewFacts(SLUG, pr, head, "master", "OPEN", (), self.dismissals)

    def approve_head(self, pr: int) -> None:
        head = self.world.forge.head_of(self.world.forge.prs[pr]["branch"])
        self.effective = {"alice": ReviewView("11", "alice", "User", "APPROVED", head)}

    def deliver(self, readers, trust_, journal, *, product, pr, paths, request, request_act,
                head_sha, facts_transport, self_hashes, legacy):
        rec = self.world.forge.prs[pr]
        delivery = DeliveryView(True, rec["mergeCommit"]["oid"], rec["mergedAt"],
                                "df-reviewer", "Bot", head_sha, True, {})
        if self.verdict is not None:
            return self.verdict, delivery
        if request is None:
            return legacy(), delivery
        return Accepted(delivery.merge_commit, "df-reviewer", "11", "alice"), delivery


@pytest.fixture()
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> World:
    w = _make_world(tmp_path, monkeypatch, seed_nodes=True)
    return replace(w, ops=BodyOps(w.forge))


@pytest.fixture()
def stand(world: World, monkeypatch: pytest.MonkeyPatch) -> Stand:
    return Stand(world, monkeypatch)


def _candidate(world: World) -> tuple[str, dict, int]:
    first = approve(world, "charter")
    key = first.request
    op = world.state.ops[key]
    return key, op, op["candidate_pr"]


# --- creation ----------------------------------------------------------------------


def test_review_request_carries_manifest_label_and_body(world: World, stand: Stand) -> None:
    key, op, pr = _candidate(world)
    rec = world.forge.prs[pr]
    assert rec["label"] == act_node.HUMAN_APPROVAL_LABEL
    head = world.forge.head_of(rec["branch"])
    req = parse_manifest(_show(world.target, f"{head}:{manifest_path(WS_ID, key)}"))
    assert req.nodes["charter"].generation == 1
    assert req.policy.activation_commit == ACT
    assert op["act"] == "review/v1" and op["generations"] == {"charter": 1}
    assert "act: review/v1" in rec["body"] and f"policy-activation: {ACT}" in rec["body"]


def test_draining_refuses_unmarked_creation(world: World, stand: Stand) -> None:
    stand.mode, stand.settings = "merge", ActSettings(review_v1=False, draining=True)
    with pytest.raises(RuntimeError, match="draining"):
        approve(world, "charter")
    assert al.requests(world.state) == []


def test_review_mode_without_review_v1_refuses(world: World, stand: Stand) -> None:
    stand.settings = ActSettings(review_v1=False, draining=False)
    with pytest.raises(RuntimeError, match="review_v1"):
        approve(world, "charter")


def test_unset_mode_refuses_creation(world: World, stand: Stand) -> None:
    """B1-5: no binding / deleted record / rollback — not legacy, but creation refusal."""
    stand.mode_unset = "no trust root binding"
    with pytest.raises(RuntimeError, match="act mode"):
        approve(world, "charter")
    assert al.requests(world.state) == []


def test_pre_migration_keeps_legacy_creation(world: World, stand: Stand) -> None:
    stand.mode = act_trust.PRE_MIGRATION
    key, op, pr = _candidate(world)
    assert op.get("act") is None
    assert world.forge.prs[pr]["label"] == an.HUMAN_MERGE_LABEL


# --- open PR ---------------------------------------------------------------------


def test_open_without_approve_waits(world: World, stand: Stand) -> None:
    key, op, pr = _candidate(world)
    out = approve(world, "charter")
    assert act_node.WAITING_HUMAN_APPROVAL in out.message
    assert world.forge.merge_calls == []


def test_open_with_approve_merges_by_agent(world: World, stand: Stand) -> None:
    key, op, pr = _candidate(world)
    stand.approve_head(pr)
    out = approve(world, "charter")
    assert act_node.WAITING_DELIVERY in out.message
    assert world.forge.merge_calls[0][0] == pr
    assert world.forge.prs[pr]["state"] == "MERGED"


def test_open_candidate_head_moved_between_reads(world: World, stand: Stand,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    """B3-6 (`_open`): review facts named on a different head than PR head — request alive,
    agent merge not called."""
    key, op, pr = _candidate(world)
    stand.approve_head(pr)
    monkeypatch.setattr(act_facts, "open_review", lambda t, repo, n: v3.ReviewFacts(
        SLUG, n, "0" * 40, "master", "OPEN", (), ()))
    with pytest.raises(RuntimeError, match="moved between reads"):
        approve(world, "charter")
    assert world.forge.prs[pr]["state"] == "OPEN"
    assert world.state.ops[key]["status"] == al.STATUS_STARTED


def test_open_candidate_in_merge_mode_refused(world: World, stand: Stand) -> None:
    """B3-6 (`_open`): review/v1 request, but product mode is currently not review — not merged."""
    key, op, pr = _candidate(world)
    stand.approve_head(pr)
    stand.mode = "merge"
    with pytest.raises(RuntimeError, match="product mode is currently — merge"):
        approve(world, "charter")
    assert world.forge.prs[pr]["state"] == "OPEN"


def _level_three(world: World, stand: Stand, monkeypatch: pytest.MonkeyPatch) -> None:
    """Stand up to step where `design` and `acceptance` — two nodes of one step with shared
    upstream (`requirements`, `behaviour-spec`): upstream carried old path before
    migration; their status in review product — "approved" (judged by `LegacyProbe` doubles,
    here — only join checks)."""
    stand.mode = act_trust.PRE_MIGRATION
    for node in ("charter", "requirements", "behaviour-spec"):
        drive_to_approved(world, node)
    real_of = act_status.Statuses.of
    monkeypatch.setattr(act_status.Statuses, "of", lambda self, node: (
        act_status.APPROVED if node in ("charter", "requirements", "behaviour-spec")
        else real_of(self, node)))


def _child_of_charter() -> str:
    dag = an.bundle_dag.dag_for(None)
    return next(an.bundle_dag.node_id(f) for f, ups in dag if "charter" in ups)


def test_join_live_legacy_request_refused(world: World, stand: Stand,
                                          monkeypatch: pytest.MonkeyPatch) -> None:
    """b5/b6 (`approve_node._propose#act_incompatible`): live step request without marker
    (`design`, pre-migration) and new `review/v1` (`acceptance`, same step) cannot be
    joined into one."""
    _level_three(world, stand, monkeypatch)
    first = approve(world, "design")  # unmarked request above step
    stand.mode = "review"
    with pytest.raises(RuntimeError, match="they cannot be joined into one request"):
        approve(world, "acceptance")
    assert world.state.ops[first.request]["status"] == al.STATUS_STARTED
    assert world.state.ops[first.request]["nodes"] == ["design"]


def test_join_request_pinned_to_other_activation_refused(world: World, stand: Stand,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    """b5/b6 (`approve_node._propose#other_pin`): live step request (`design`, review/v1)
    pinned another activation — `acceptance` of same step cannot be appended to it."""
    _level_three(world, stand, monkeypatch)
    stand.mode = "review"
    first = approve(world, "design")
    newer = ActivationView(("activation", "b" * 40), "b" * 40, NOW)
    monkeypatch.setattr(act_status, "mode_probe", lambda state, deps=None: replace(
        stand.live(), activation=newer))
    with pytest.raises(RuntimeError, match="pinned another activation"):
        approve(world, "acceptance")
    assert world.state.ops[first.request]["nodes"] == ["design"]


def test_review_status_unavailable_blocks_proposal(world: World, stand: Stand,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    """b5 (`approve_node._propose#status_unavailable`): review/v1 node status not set —
    request not created, not "frontmatter debt"."""
    monkeypatch.setattr(act_status.Statuses, "is_review", lambda self, node: True)
    monkeypatch.setattr(act_status.Statuses, "of", lambda self, node: "unavailable:history")
    with pytest.raises(RuntimeError, match="charter node status: unavailable:history"):
        approve(world, "charter")
    assert al.requests(world.state) == []


def test_read_dag_state_mode_unset(world: World, stand: Stand) -> None:
    """b5 (`approve_node.read_dag_state#mode_unset`)."""
    stand.mode_unset = "no trust root binding"
    got = an.read_dag_state(world.state, world.ops, an.bundle_dag.dag_for(None))
    assert got.unresolved == "product act mode: no trust root binding"


def test_read_dag_state_status_unavailable(world: World, stand: Stand,
                                           monkeypatch: pytest.MonkeyPatch) -> None:
    """b5 (`approve_node.read_dag_state#status_unavailable`)."""
    monkeypatch.setattr(act_status.Statuses, "of", lambda self, node: "unavailable:history")
    got = an.read_dag_state(world.state, world.ops, an.bundle_dag.dag_for(None))
    assert got.unresolved == "unavailable:history"


def test_read_dag_state_review_debt(world: World, stand: Stand,
                                    monkeypatch: pytest.MonkeyPatch) -> None:
    """b5 (`approve_node.read_dag_state#review_debt`): not approved — review/v1 debt."""
    monkeypatch.setattr(act_status.Statuses, "of", lambda self, node: "not_approved:act:d1_no_act")
    got = an.read_dag_state(world.state, world.ops, an.bundle_dag.dag_for(None))
    debts = [d for d in got.debts if d.kind == na.DEBT_REVIEW_V1]
    assert len(debts) == 1 and debts[0].reason == "act:d1_no_act"


@pytest.mark.parametrize("verdict,match", [
    (None, "product act mode \\(upstream"),
    ("unavailable:history", "upstream charter of node .*: unavailable:history"),
    ("not_approved:act:d1_no_act", "upstream charter not approved \\(review/v1\\)"),
], ids=["mode_unset", "upstream_unavailable", "upstream_not_approved"])
def test_upstream_readiness_in_review(world: World, stand: Stand, monkeypatch: pytest.MonkeyPatch,
                                      verdict, match: str) -> None:
    """b5 (`approve_node._require_upstream_ready#…`): upstream readiness in review product —
    per review/v1 status, not per frontmatter."""
    if verdict is None:
        stand.mode_unset = "no binding"
    else:
        monkeypatch.setattr(act_status.Statuses, "of", lambda self, node: verdict)
    with pytest.raises(RuntimeError, match=match):
        approve(world, _child_of_charter())


def test_finalize_form_defect_blocks_agent_merge(world: World, stand: Stand,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    """b5 (`approve_node._try_agent_merge#form`): envelope commit form defect — finalize
    agent merge not performed, reason — form defect."""
    key, pr = _deliver(world, stand)
    monkeypatch.setattr(act_node, "envelope_commit_defect",
                        lambda *a: "envelope commit touches extra path")
    outcome = approve(world, "charter")
    assert "envelope commit touches extra path" in outcome.message
    final = world.state.ops[key]["finalize_pr"]
    assert world.forge.prs[final]["state"] == "OPEN"


def test_live_request_with_old_pin_invalidated(world: World, stand: Stand, monkeypatch) -> None:
    """Acceptance #8, #9, #44: live request pin ≠ current activation."""
    key, op, pr = _candidate(world)
    newer = ActivationView(("activation", "b" * 40), "b" * 40, NOW)
    monkeypatch.setattr(act_status, "mode_probe", lambda state, deps=None: replace(
        stand.live(), activation=newer))
    with pytest.raises(RuntimeError, match="policy_changed"):
        approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_INVALIDATED


# --- delivery ------------------------------------------------------------------------


def _deliver(world: World, stand: Stand) -> tuple[str, int]:
    key, op, pr = _candidate(world)
    stand.approve_head(pr)
    approve(world, "charter")  # agent merge of candidate
    return key, pr


def test_accepted_records_act_and_completes_with_envelope(world: World, stand: Stand) -> None:
    """Acceptance #1: act credited, envelope delivered, request completed."""
    stand.unverified = ("allow_rebase_merge",)
    key, pr = _deliver(world, stand)
    approve(world, "charter")
    op = world.state.ops[key]
    assert op["status"] == al.STATUS_COMPLETED
    assert op["review_id"] == "11" and op["approved_by"] == "alice"
    assert op["unverified_premises"] == ["allow_rebase_merge"]
    assert op["trust_root"]["snapshot_sha"] == ROOT.snapshot_sha
    world.sync()
    assert (world.target / envelope_path(WS_ID, "charter")).is_file()


def test_verified_premise_written_as_empty_list(world: World, stand: Stand) -> None:
    key, pr = _deliver(world, stand)
    approve(world, "charter")
    assert world.state.ops[key]["unverified_premises"] == []


def test_rejected_delivery_invalidates(world: World, stand: Stand) -> None:
    key, pr = _deliver(world, stand)
    stand.verdict = Rejected("d3_merger", "merger outside allowlist")
    with pytest.raises(RuntimeError, match="d3_merger"):
        approve(world, "charter")
    assert world.state.ops[key]["reason"].startswith("d3_merger")


@pytest.mark.parametrize("verdict", [Unavailable("http: 502"), Ambiguous()])
def test_undecided_delivery_keeps_request_alive(world: World, stand: Stand, verdict) -> None:
    key, pr = _deliver(world, stand)
    stand.verdict = verdict
    with pytest.raises(RuntimeError) as err:
        approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_STARTED
    if isinstance(verdict, Ambiguous):
        assert "--repropose" in str(err.value)
    stand.verdict = None
    approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_COMPLETED


def test_legacy_candidate_merged_after_review_activation_refused(world: World,
                                                                 stand: Stand) -> None:
    """Acceptance #24: candidate without manifest after review activation — admission, through
    real step dispatcher."""
    stand.mode = act_trust.PRE_MIGRATION
    key, op, pr = _candidate(world)  # unmarked request
    merge_pr(world, pr)
    stand.mode = "review"
    stand.verdict = Rejected("admission", "ACT_MODE=review: unmarked request")
    with pytest.raises(RuntimeError, match="admission"):
        approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_INVALIDATED


def test_frontmatter_noop_refused_when_mode_unavailable(world: World, stand: Stand) -> None:
    """d1 (D1-1): node honestly approved per frontmatter, act mode not set — refusal immediately
    after `mode_probe`, before any no-op (no success without current admission)."""
    stand.mode = act_trust.PRE_MIGRATION
    drive_to_approved(world, "charter")
    stand.mode_unset = "no trust root binding"
    with pytest.raises(RuntimeError, match="product act mode .node charter.: no binding"):
        approve(world, "charter")


def test_frontmatter_noop_in_review_needs_status(world: World, stand: Stand,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    """d1: product in `review`, node without `review/v1` event honestly approved per frontmatter —
    no-op only with current status (old act provenance, §9.1 (a) p. 3); otherwise —
    new request, not no-op."""
    stand.mode = act_trust.PRE_MIGRATION
    drive_to_approved(world, "charter")
    stand.mode = "review"
    monkeypatch.setattr(act_status.Statuses, "of", lambda self, node: act_status.APPROVED)
    noop = approve(world, "charter")
    assert noop.message == "charter: honestly approved — nothing to approve (no-op)"
    monkeypatch.setattr(act_status.Statuses, "of",
                        lambda self, node: "not_approved:legacy_provenance")
    outcome = approve(world, "charter")
    assert outcome.request is not None and outcome.request in world.state.ops


def test_review_noop_needs_current_status(world: World, stand: Stand,
                                          monkeypatch: pytest.MonkeyPatch) -> None:
    """d1: `review/v1` node no-op — only per current `Statuses.of`; stop delivered
    after approval gives new request, not no-op."""
    monkeypatch.setattr(act_status.Statuses, "is_review", lambda self, node: node == "charter")
    monkeypatch.setattr(act_status.Statuses, "of", lambda self, node: act_status.APPROVED)
    noop = approve(world, "charter")
    assert noop.message == "charter: honestly approved (review/v1) — no-op"
    monkeypatch.setattr(act_status.Statuses, "of", lambda self, node: "not_approved:stopped:g1")
    outcome = approve(world, "charter")
    assert outcome.request is not None and outcome.request in world.state.ops


def test_merged_unmarked_with_unset_mode_stays_alive(world: World, stand: Stand) -> None:
    """B1-5: merged without marker, product mode not set (rollback review → merge) —
    request alive, old code does not continue."""
    stand.mode = act_trust.PRE_MIGRATION
    key, op, pr = _candidate(world)
    merge_pr(world, pr)
    stand.mode_unset = "ACT_MODE: reverse switch review → merge"
    with pytest.raises(RuntimeError, match="act mode"):
        approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_STARTED


def test_act_removed_from_ledger_with_manifest_in_head(world: World, stand: Stand) -> None:
    """Acceptance #13 / P1-2: `act` mirror removed, manifest in head — refusal."""
    key, pr = _deliver(world, stand)
    world.state.ops[key].pop("act")
    with pytest.raises(RuntimeError, match="act mirror in run.json diverges"):
        approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_INVALIDATED


def _rewrite_manifest(world: World, op: dict, key: str, change) -> None:
    """Replace manifest in candidate head (branch at origin) — before approve and merge."""
    branch = op["branch"]
    _git(world.human, "fetch", "-q", "origin")
    _git(world.human, "switch", "-qC", branch, f"origin/{branch}")
    path = world.human / manifest_path(WS_ID, key)
    path.write_text(render_manifest(change(parse_manifest(path.read_text()))))
    _git(world.human, "commit", "-qam", "tamper manifest")
    _git(world.human, "push", "-q", "origin", branch)


def test_unreadable_manifest_in_head_invalidates(world: World, stand: Stand) -> None:
    """B3-2: manifest file in head exists but cannot be parsed — request invalidated
    (`_manifest`), not "without marker"."""
    key, op, pr = _candidate(world)
    branch = op["branch"]
    _git(world.human, "fetch", "-q", "origin")
    _git(world.human, "switch", "-qC", branch, f"origin/{branch}")
    (world.human / manifest_path(WS_ID, key)).write_text("schema: [broken\n")
    _git(world.human, "commit", "-qam", "broken manifest")
    _git(world.human, "push", "-q", "origin", branch)
    stand.approve_head(pr)
    with pytest.raises(RuntimeError, match="manifest in approved commit cannot be read"):
        approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_INVALIDATED


BINDING_TWINS = {
    # component → (manifest replacement, exact `_binding_refusal` reason)
    "product": (lambda r: replace(r, product="owner/other"), "manifest: product owner/other"),
    "ws_id": (lambda r: replace(r, ws_id="ws-other"), "manifest: ws_id ws-other"),
    "node_path": (lambda r: replace(r, nodes={n: NodeEntry("elsewhere/x.md", e.content_hash,
                                                           e.generation)
                                              for n, e in r.nodes.items()}),
                  "manifest: node path"),
    "upstream_pins": (lambda r: replace(r, upstream_pins={n: {"charter": "f" * 40}
                                                          for n in r.upstream_pins}),
                      "upstream-pins"),
}


@pytest.mark.parametrize("component", sorted(BINDING_TWINS))
def test_foreign_identity_binding_invalidates(world: World, stand: Stand,
                                              component: str) -> None:
    """B1-1/B1-14/B3-3: identity component replaced in the HEAD manifest itself, with
    other items correct (key, `act`/policy mirrors, manifest path) — refusal is exactly
    `_binding_refusal` with that component's reason."""
    change, reason = BINDING_TWINS[component]
    key, op, pr = _candidate(world)
    _rewrite_manifest(world, op, key, change)
    if component == "upstream_pins":
        # ledger mirror aligned with replaced manifest (B3-7): single
        # divergence — manifest against direct head inputs, i.e. `_binding_refusal`
        world.state.ops[key]["upstream_pins"] = {n: {"charter": "f" * 40} for n in op["nodes"]}
    stand.approve_head(pr)
    with pytest.raises(RuntimeError, match=reason):
        approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_INVALIDATED


def test_recorded_act_differs_from_decision_unresolved(world: World, stand: Stand) -> None:
    """B3-6 (`_record_act`): a different act recorded in ledger than current decision — stop,
    record is not overwritten and request is not advanced."""
    key, pr = _deliver(world, stand)
    world.forge.agent_merge_rc_seq = [3]  # finalize not merged: act recorded, request alive
    approve(world, "charter")
    world.state.ops[key]["review_id"] = "99"
    with pytest.raises(RuntimeError, match="recorded act 99/"):
        approve(world, "charter")
    assert world.state.ops[key]["review_id"] == "99"


def test_legacy_halt_is_unresolved(world: World, stand: Stand,
                                   monkeypatch: pytest.MonkeyPatch) -> None:
    """b4 (`_legacy.verdict`): old code did not establish fact — request alive, its reason."""
    stand.mode = act_trust.PRE_MIGRATION
    key, op, pr = _candidate(world)
    merge_pr(world, pr)
    stand.mode = "merge"
    monkeypatch.setattr(an, "_legacy_outcome", lambda *a: an.LegacyHalt("policy unavailable"))
    with pytest.raises(RuntimeError, match="policy unavailable"):
        approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_STARTED


def test_envelope_commit_not_made_is_refused(world: World, stand: Stand,
                                             monkeypatch: pytest.MonkeyPatch) -> None:
    """b4 (`_finalize`): envelope commit did not happen (HEAD unresolvable) — refusal,
    `finalize_head_sha` not recorded."""
    key, pr = _deliver(world, stand)
    real = world.ops.rev_parse
    monkeypatch.setattr(world.ops, "rev_parse",
                        lambda target, ref: None if ref == "HEAD" else real(target, ref))
    with pytest.raises(RuntimeError, match="envelope commit did not happen"):
        approve(world, "charter")
    assert world.state.ops[key].get("finalize_head_sha") is None


def test_head_hashes_unreadable_node_unavailable(world: World) -> None:
    """b4 (`act_node._head_hashes`): node bytes in head cannot be read — `Unavailable`."""
    req = NodeRequest("approve-1-0-1", WS_ID, SLUG,
                      {"charter": NodeEntry("spec/00-charter.md", "h", 1)}, {"charter": {}},
                      PolicyPin("owner/approval-policy", "main", ACT, {}))

    class _Ops:
        def show_file(self, target, ref, path):
            return None

    got = act_node._head_hashes(world.state, _Ops(), req, "h" * 40)
    assert isinstance(got, Unavailable) and got.reason.endswith(f"in {'h' * 12} unreadable")


def test_finalize_resume_reuses_envelope(world: World, stand: Stand) -> None:
    """Review Focus 5: envelope written, finalize not merged — no second envelope."""
    key, pr = _deliver(world, stand)
    world.forge.agent_merge_rc_seq = [3]  # first agent finalize merge refused
    approve(world, "charter")
    head = world.state.ops[key]["finalize_head_sha"]
    approve(world, "charter")
    op = world.state.ops[key]
    assert op["finalize_head_sha"] == head and op["status"] == al.STATUS_COMPLETED


def test_crash_after_finalize_merge_before_complete(world: World, stand: Stand,
                                                    monkeypatch) -> None:
    key, pr = _deliver(world, stand)
    real = al.complete_request
    calls: list[int] = []

    def flaky(state, k):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("crashed before complete")
        real(state, k)

    monkeypatch.setattr(al, "complete_request", flaky)
    with pytest.raises(RuntimeError, match="crashed"):
        approve(world, "charter")
    approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_COMPLETED
    assert len([n for n, r in world.forge.prs.items() if r["branch"].endswith("-final")]) == 1


def test_stop_between_act_and_finalize_merge_not_reported_approved(
        world: World, stand: Stand, monkeypatch: pytest.MonkeyPatch) -> None:
    """Owner decision 01.11 (stop/finalize race): generation stop delivered between
    act and finalize merge — request completed (envelope in base), but «approved» is
    not declared: response names the actual node state."""
    key, pr = _deliver(world, stand)
    monkeypatch.setattr(act_status.Statuses, "is_review", lambda self, node: True)
    monkeypatch.setattr(act_status.Statuses, "of", lambda self, node: "not_approved:stopped:g1")
    with pytest.raises(RuntimeError, match="nodes not approved — node charter: not_approved:stopped:g1"):
        approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_COMPLETED


def test_finalize_merged_outside_base_invalidates(world: World, stand: Stand) -> None:
    """B1-15: envelope correct, but finalize merge-commit unreachable from base — not «in base»."""
    key, pr = _deliver(world, stand)
    world.ops.is_ancestor = lambda target, sha, ref: False  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="not into base"):
        approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_INVALIDATED


def _substitute(env: Envelope, field: str) -> object:
    """Different value of same type for envelope component."""
    value = getattr(env, field)
    if isinstance(value, int):
        return value + 7
    if isinstance(value, str):
        return value + "-x"
    return {**dict(value), "x": "y"}


@pytest.mark.parametrize("field", [f.name for f in fields(Envelope)])
def test_finalize_delivered_envelope_component_substituted_invalidates(
        world: World, stand: Stand, monkeypatch: pytest.MonkeyPatch, field: str) -> None:
    """B2-3: finalize merge-commit carries envelope with substituted component — request
    not completed (entry `_reconcile_finalize`)."""
    key, pr = _deliver(world, stand)
    real, path = world.ops.show_file, envelope_path(WS_ID, "charter")

    def tampered(target: str, ref: str, p: str) -> str | None:
        text = real(target, ref, p)
        fpr = world.state.ops[key].get("finalize_pr")
        merged = (world.forge.prs.get(fpr) or {}).get("mergeCommit") if fpr else None
        if p != path or text is None or not merged or ref != merged["oid"]:
            return text
        env = parse_envelope(text)
        return render_envelope(replace(env, **{field: _substitute(env, field)}))

    monkeypatch.setattr(world.ops, "show_file", tampered)
    with pytest.raises(RuntimeError, match="wrong envelope"):
        approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_INVALIDATED


@pytest.mark.parametrize("touched,content", [
    ([envelope_path(WS_ID, "charter"), "spec/00-charter.md"], "x"),  # extra path
    ([], "x"),  # no envelope in commit
    ([envelope_path("ws-other", "charter")], "x"),  # envelope of another workstream
    ([envelope_path(WS_ID, "charter")], "y"),  # wrong content
], ids=["extra_path", "missing", "ws_id", "bytes"])
def test_envelope_commit_defect_twins(world: World, touched: list[str], content: str) -> None:
    """B2-3: envelope commit form — exactly the envelope paths of this
    workstream's request nodes with expected bytes (entry `envelope_commit_defect`)."""
    class _Ops:
        def commit_files(self, target, head):
            return touched

        def show_file(self, target, ref, path):
            return content

    assert act_node.envelope_commit_defect(world.state, _Ops(), {"charter": "x"},
                                           "h" * 40) is not None
    ok = act_node.envelope_commit_defect(
        world.state, type("_Ok", (), {"commit_files": lambda s, t, h: [
            envelope_path(WS_ID, "charter")], "show_file": lambda s, t, r, p: "x"})(),
        {"charter": "x"}, "h" * 40)
    assert ok is None


# --- audit and reopen ----------------------------------------------------------------


def test_late_dismissal_audited_once(world: World, stand: Stand) -> None:
    """Acceptance #10: decision unchanged, one audit event."""
    key, pr = _deliver(world, stand)
    approve(world, "charter")
    stand.dismissals = (v3.Dismissal("11", "alice", "2030-01-01T00:00:00Z", "APPROVED"),)
    assert act_node.audit_late_dismissals(world.state, world.ops, key) == 1
    assert act_node.audit_late_dismissals(world.state, world.ops, key) == 0
    assert al.audit_events(world.state, key)[0]["event"] == "review_dismissed_after_delivery"
    assert world.state.ops[key]["status"] == al.STATUS_COMPLETED


def test_reopen_writes_stop_of_current_generation(world: World, stand: Stand) -> None:
    key, pr = _deliver(world, stand)
    approve(world, "charter")
    msg = act_node.reopen(world.state, world.ops, an.bundle_dag.dag_for(None), "charter")
    assert msg is not None and "g1" in msg
    stop_prs = [r for r in world.forge.prs.values() if r["branch"].startswith("stop/")]
    assert len(stop_prs) == 1 and stop_prs[0]["state"] == "MERGED"
    again = act_node.reopen(world.state, world.ops, an.bundle_dag.dag_for(None), "charter")
    assert again is None  # active event — already a stop


@pytest.mark.parametrize("record", ["none", "other_node", "other_generation", "other_reason"])
def test_reopen_refuses_stop_pr_without_record(world: World, stand: Stand,
                                               record: str) -> None:
    """B1-15/B2-3/B3-4: an OPEN PR with substitution lies on the stop-PR branch (no file /
    stop of another node / another generation / other bytes). First history read
    sees the active request; `reopen` finds this PR, merges it and only AFTER
    merge checks the record — substitution caught by record check, not early exit."""
    key, pr = _deliver(world, stand)
    approve(world, "charter")
    branch = f"stop/{WS_ID}-charter-g1"
    _git(world.human, "fetch", "-q", "origin")
    _git(world.human, "switch", "-qc", branch, "origin/master")
    files = {
        "none": {"unrelated.txt": "x\n"},
        "other_node": {stop_path(WS_ID, "scope", 1): render_stop(StopRecord("scope", 1, "r"))},
        "other_generation": {stop_path(WS_ID, "charter", 2):
                             render_stop(StopRecord("charter", 2, "r"))},
        "other_reason": {stop_path(WS_ID, "charter", 1):
                         render_stop(StopRecord("charter", 1, "wrong reason"))},
    }[record]
    for rel, text in files.items():
        (world.human / rel).parent.mkdir(parents=True, exist_ok=True)
        (world.human / rel).write_text(text)
    _git(world.human, "add", "-A")
    _git(world.human, "commit", "-qm", "not a stop")
    _git(world.human, "push", "-q", "origin", branch)
    stop_pr = world.ops.create_pr(str(world.target), SLUG, branch, "t", "b", "")
    assert world.forge.prs[stop_pr]["state"] == "OPEN"  # substitution — before reopen merge
    with pytest.raises(RuntimeError, match="stop record"):
        act_node.reopen(world.state, world.ops, an.bundle_dag.dag_for(None), "charter")
    assert world.forge.prs[stop_pr]["state"] == "MERGED"  # check — after merge


def test_reopen_already_delivered_stop_is_idempotent(world: World, stand: Stand) -> None:
    """B3-4: stop already delivered — `--reopen` repeat does nothing and
    no new stop-PR created (early exit on active event — normal)."""
    key, pr = _deliver(world, stand)
    approve(world, "charter")
    assert act_node.reopen(world.state, world.ops, an.bundle_dag.dag_for(None), "charter")
    before = len(world.forge.prs)
    assert act_node.reopen(world.state, world.ops, an.bundle_dag.dag_for(None),
                           "charter") is None
    assert len(world.forge.prs) == before


def test_reopen_new_event_between_read_and_stop_check(world: World, stand: Stand,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    """B3-3: between first history read and stop check a new
    node event arrived in DB (next generation request) — `reopen` does not report the stop."""
    key, pr = _deliver(world, stand)
    approve(world, "charter")
    real = act_status.load_history
    calls: list[int] = []

    def racing(ops, state, base):
        history = real(ops, state, base)
        calls.append(1)
        if len(calls) < 2 or isinstance(history, Unavailable):
            return history
        current = next(e for e in reversed(history) if isinstance(e, DeliveredRequest))
        entry = current.request.nodes["charter"]
        newer = replace(current.request, request_id="approve-9-9-9",
                        nodes={"charter": replace(entry, generation=entry.generation + 1)})
        return (*history, DeliveredRequest("n" * 40, "h" * 40, newer))

    monkeypatch.setattr(act_status, "load_history", racing)
    with pytest.raises(RuntimeError, match="not this stop"):
        act_node.reopen(world.state, world.ops, an.bundle_dag.dag_for(None), "charter")


def test_reopen_refuses_stop_pr_outside_base(world: World, stand: Stand) -> None:
    """B2-3: stop record correct, but stop-PR merge-commit unreachable from base."""
    key, pr = _deliver(world, stand)
    approve(world, "charter")
    world.ops.is_ancestor = lambda target, sha, ref: False  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="not into base"):
        act_node.reopen(world.state, world.ops, an.bundle_dag.dag_for(None), "charter")


def test_reopen_of_legacy_node_is_old_path(world: World, stand: Stand) -> None:
    assert act_node.reopen(world.state, world.ops, an.bundle_dag.dag_for(None), "charter") \
        is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --group governance pytest tests/test_act_node.py -v`
Expected: FAIL — `ImportError: cannot import name 'act_node' from 'governance'`.

- [ ] **Step 3: Ledger** (`governance/approval_ledger.py`)

```python
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from governance.act_decision import Accepted, DeliveryView
    from governance.act_trust import TrustRoot

#: Adjacent audit record of the request: terminal record is not mutated (§I4),
#: audit events arrive after completion. Key is not parsed as a
#: request (`requests` requires exactly three numbers after `approve-`).
AUDIT_PREFIX = "audit-"
```

`start_request` — two new named parameters (default — unmarked request, previous
behavior):

```python
    act: str | None = None,
    generations: dict[str, int] | None = None,
```

and in the record after `"source_sha": source_sha,`:

```python
        # Request mode — mirror of manifest in candidate commit (§7); None —
        # unmarked request. Divergence from manifest — refusal (act_node).
        **({"act": act, "generations": dict(generations or {})} if act else {}),
```

`extend_request(..., generation: int | None = None)` — when `generation is not None` also writes
`generations={**op["generations"], node_id: generation}`. New functions:

```python
def record_review_act(
    state: RunState,
    key: str,
    accepted: Accepted,
    delivery: DeliveryView,
    activation_commit: str,
    unverified: tuple[str, ...],
    trust_root: TrustRoot,
) -> None:
    """act review/v1 and delivery — in one write (spec §7, `run.json`).

    Top-level `merged_by`/`merged_at`/`merge_commit`/`authorization`
    required: `next_step` advances request to FINALIZE by them.
    `unverified` always written, empty — as `[]`.
    """
    _update(
        state,
        key,
        merged_by=accepted.merged_by,
        merged_at=delivery.merged_at,
        merge_commit=accepted.merge_commit,
        authorization={
            "login": accepted.login,
            "policy": activation_commit,
            "source": f"review/v1:{accepted.review_id}",
        },
        review_id=accepted.review_id,
        review_commit=delivery.head_at_merge,
        approved_by=accepted.login,
        delivery={
            "merge_commit": accepted.merge_commit,
            "merged_at": delivery.merged_at,
            "merged_by": accepted.merged_by,
        },
        unverified_premises=list(unverified),
        trust_root={
            "host": trust_root.host,
            "repository_id": trust_root.repository_id,
            "branch": trust_root.branch,
            "snapshot_sha": trust_root.snapshot_sha,
        },
    )


def audit_events(state: RunState, key: str) -> list[dict]:
    """Request audit events (late dismissal), in record order."""
    return list((state.ops.get(AUDIT_PREFIX + key) or {}).get("events", []))


def record_audit(state: RunState, key: str, event: dict) -> bool:
    """Append audit event; repeat of same `review_id` — False (idempotent)."""
    events = audit_events(state, key)
    if any(e.get("review_id") == event.get("review_id") for e in events):
        return False
    state.ops[AUDIT_PREFIX + key] = {"status": "completed", "events": [*events, dict(event)]}
    save(state)
    return True
```

- [ ] **Step 4: Small public seams**

`governance/act_decision.py` — public name for D1 of open PR (Task 13, 15):

```python
def find_act(
    head_sha: str, effective: Mapping[str, ReviewView], policy: PolicySet
) -> ReviewView | None:
    """Valid human approve on `head_sha` (D1) — for a live request."""
    return _act(head_sha, effective, policy)
```

`governance/act_envelope.py`:

```python
def expected_envelope(current: DeliveredRequest, node: str, review_id: str) -> Envelope:
    """Envelope that must lie in base for the active request (finalize)."""
    return _expected(current, node, review_id)
```

`governance/ops.py` — protocol and `RealOps`:

```python
    def pr_body_fact(self, repo_slug: str, pr: int) -> Fact[str]: ...
```

```python
    def pr_body_fact(self, repo_slug: str, pr: int) -> Fact[str]:
        """PR body (mirror of `review/v1` manifest): FOUND / UNAVAILABLE."""
        done = subprocess.run(
            ["gh", "pr", "view", str(pr), "-R", repo_slug, "--json", "body", "--jq", ".body"],
            capture_output=True, text=True, check=False,
        )
        if done.returncode != 0:
            return unavailable(f"PR #{pr} body: {done.stderr.strip()[:200]}")
        return Fact(Outcome.FOUND, done.stdout.rstrip("\n"), "ok")
```

Failure twin of `pr_body_fact` (revision b4: function with check — judgment location) —
`tests/test_act_ops_body.py`:

```python
"""PR body via `gh` (`RealOps.pr_body_fact`, Task 13; revision b4)."""

from __future__ import annotations

from governance import ops as ops_mod
from governance.facts import Outcome
from governance.ops import RealOps


class _Done:
    def __init__(self, rc: int, out: str = "", err: str = "") -> None:
        self.returncode, self.stdout, self.stderr = rc, out, err


def test_pr_body_unreadable_is_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(ops_mod.subprocess, "run", lambda *a, **k: _Done(1, err="no network"))
    got = RealOps().pr_body_fact("owner/p", 7)
    assert got.outcome is Outcome.UNAVAILABLE and got.detail == "PR #7 body: no network"


def test_pr_body_read(monkeypatch) -> None:
    monkeypatch.setattr(ops_mod.subprocess, "run", lambda *a, **k: _Done(0, out="act: review/v1\n"))
    got = RealOps().pr_body_fact("owner/p", 7)
    assert got.outcome is Outcome.FOUND and got.value == "act: review/v1"
```

Isolation of tests outside `act_*` (`tests/conftest.py`) — already in Task 14 (revision b1, B1-8).

- [ ] **Step 5: Write `act_node`**

```python
"""Node path `review/v1`: common entry, creation, finalize to envelope, stop, audit.

`approve_node` only branches here (§2: mode — from manifest in approved
commit; §10: admission before reader selection). Delivery decision —
`act_context.delivery_verdict` on top of trusted context; old code
receives control after `LegacyAccepted` (or when no marker and PR not
merged). Unresolved fact does not bury the request (`_unresolved`).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn

from governance import act_context, act_facts, act_status, act_trust, bundle_dag, bundle_inputs
from governance import approval_facts as af
from governance import approval_ledger as al
from governance import approve_node as an
from governance.act_check import LegacyAccepted, live_policy_refusal
from governance.act_decision import Accepted, Rejected, find_act
from governance.act_envelope import (
    DeliveredRequest,
    DeliveredStop,
    StopRecord,
    current_event,
    envelope_path,
    expected_envelope,
    next_generation,
    render_envelope,
    render_stop,
    stop_path,
)
from governance.act_identity import RequestIdentity, manifest_refusal, paths_refusal
from governance.act_projection import ProjectionError, self_hash_v
from governance.act_request import (
    ACT_REVIEW_V1,
    NodeEntry,
    NodeRequest,
    PolicyPin,
    RequestError,
    manifest_path,
    mirror_mismatch,
    parse_manifest,
    render_manifest,
)
from governance.act_time import AMBIGUOUS, Ambiguous, Clock, Unavailable
from governance.approval_facts import Disposition
from governance.facts import Outcome
from governance.ops import Ops
from governance.run_state import RunState

HUMAN_APPROVAL_LABEL = "human-approval-required"
WAITING_HUMAN_APPROVAL = "waiting_human_approval"
WAITING_DELIVERY = "waiting_delivery"
DEPS_FACTORY: Callable[[RunState], act_status.Deps] = act_status.real_deps
Dag = tuple[tuple[str, tuple[str, ...]], ...]


@dataclass(frozen=True)
class Creation:
    """New request mode: `act=None` — no marker; `review/v1` — with pin and history."""

    act: str | None
    pin: PolicyPin | None
    history: tuple


# --- creation ------------------------------------------------------------------------


def creation(state: RunState, ops: Ops, deps: act_status.Deps,
             live: act_status.LivePolicy | Unavailable) -> Creation:
    """Creation mode per current product mode (`mode_probe`) and settings (§10, Task 10).

    Unset mode (no binding, deleted record, rollback) — creation
    refusal, not unmarked request (revision b1, B1-5)."""
    settings = deps.settings
    assert settings is not None
    if isinstance(live, Unavailable):
        raise an._unresolved(f"act mode of product: {live.reason}")
    if live.mode != "review":
        if settings.draining:
            raise RuntimeError(_DRAINING)
        return Creation(None, None, ())
    if not settings.review_v1:
        raise RuntimeError(
            f"ACT_MODE[{state.repo_slug}] = review, but review_v1 in act.toml is off — "
            "request not created (§10): enable review_v1 or wait for M4 default"
        )
    history = act_status.load_history(ops, state, an._base_ref(state))
    if isinstance(history, Unavailable):
        raise an._unresolved(f"node request history: {history.reason}")
    pin = PolicyPin(
        live.trust.source.repo,
        live.trust.source.branch,
        live.activation.merge_commit,
        dict(live.policy.files_sha256),
    )
    return Creation(ACT_REVIEW_V1, pin, history)


_DRAINING = (
    "act_migration = draining: unmarked requests not created (§10 item 1) — "
    "wait for ACT_MODE=review activation for the product"
)


def generation_of(made: Creation, node: str) -> int:
    """Node generation in new request — from full history (§9.1 p. 0a)."""
    return next_generation(made.history, node)


def request_of(state: RunState, dag: Dag, op: Mapping, key: str) -> NodeRequest:
    """`review/v1` request from ledger record (inverse of `ledger_view`)."""
    pin = op["policy"]
    nodes = {
        n: NodeEntry(an._rel(state, an._filename(dag, n)), op["content_hashes"][n],
                     op["generations"][n])
        for n in op["nodes"]
    }
    return NodeRequest(
        key, state.ws_id, state.repo_slug, nodes,
        {n: dict(op["upstream_pins"][n]) for n in op["nodes"]},
        PolicyPin(pin["repo"], pin["branch"], pin["activation_commit"],
                  dict(pin["files_sha256"])),
    )


def manifest_file(state: RunState, dag: Dag, op: Mapping, key: str) -> tuple[str, str] | None:
    """Manifest path and text for candidate commit; `None` — unmarked request."""
    if op.get("act") != ACT_REVIEW_V1:
        return None
    return manifest_path(state.ws_id, key), render_manifest(request_of(state, dag, op, key))


def label_for(op: Mapping) -> str:
    """candidate-PR label: act = approve (`review/v1`) or human merge."""
    return HUMAN_APPROVAL_LABEL if op.get("act") == ACT_REVIEW_V1 else an.HUMAN_MERGE_LABEL


# --- common entry -------------------------------------------------------------------


def _manifest(state: RunState, ops: Ops, head: str, key: str) -> NodeRequest | None:
    fact = ops.repo_file_fact(state.repo_slug, head, manifest_path(state.ws_id, key))
    if fact.outcome is Outcome.ABSENT:
        return None
    if fact.outcome is not Outcome.FOUND or fact.value is None:
        raise an._unresolved(f"request {key} manifest in {head[:12]} — {fact.detail}")
    try:
        return parse_manifest(fact.value)
    except RequestError as exc:
        _invalidate(state, key, f"manifest in approved commit cannot be read: {exc}")


def _invalidate(state: RunState, key: str, reason: str) -> NoReturn:
    al.invalidate_request(state, key, reason)
    raise RuntimeError(
        f"{reason}. Request {key} — invalidated; continuation — new request "
        f"(`--repropose {key}`)"
    )


def _binding_refusal(state: RunState, ops: Ops, dag: Dag, op: Mapping, req: NodeRequest,
                     head: str, key: str) -> str | None:
    ident = RequestIdentity(state.repo_slug, state.ws_id, key)
    expected = {bundle_dag.node_id(f): an._rel(state, f) for f, _ in dag}
    refusal = manifest_refusal(req, ident) or paths_refusal(req, expected)
    if refusal is not None:
        return refusal
    ops.fetch_branch(state.target_dir, op["branch"])
    for node in req.nodes:
        fact = bundle_inputs.direct_blobs(state, ops, dag, node, head)
        if fact.outcome is not Outcome.FOUND or fact.value is None:
            if fact.outcome is Outcome.FORBIDDEN:
                return f"direct inputs {node}: {fact.detail}"
            raise an._unresolved(f"direct inputs {node} in {head[:12]} — {fact.detail}")
        if dict(req.upstream_pins[node]) != fact.value:
            return f"manifest: upstream-pins {node} ≠ direct inputs in {head[:12]}"
    return None


def _check_marked(state, ops, dag, op, key, pr: int, head: str) -> NodeRequest | None:
    req = _manifest(state, ops, head, key)
    if (op.get("act") == ACT_REVIEW_V1) != (req is not None):
        _invalidate(state, key, "act mirror in run.json diverges from manifest in PR head")
    if req is None:
        return None
    body = ops.pr_body_fact(state.repo_slug, pr)
    if body.outcome is not Outcome.FOUND or body.value is None:
        raise an._unresolved(f"candidate-PR #{pr} body — {body.detail}")
    for refusal in (
        mirror_mismatch(req, key, op, body.value),
        _binding_refusal(state, ops, dag, op, req, head, key),
    ):
        if refusal is not None:
            _invalidate(state, key, refusal)
    return req


def route(state: RunState, ops: Ops, dag: Dag, op: dict, key: str,
          step: al.Step) -> an.ApprovalOutcome | None:
    """Common entry before step selection; `None` — old code continues (see Interfaces)."""
    pr = op.get("candidate_pr")
    if pr is None:
        return None
    facts = an._pr_facts(state, ops, pr)
    head = facts.get("headRefOid")
    if not isinstance(head, str) or len(head) != 40:
        raise an._unresolved(f"candidate-PR #{pr} head not named")
    where = an._disposition(facts, pr)
    req = _check_marked(state, ops, dag, op, key, pr, head)
    if where is Disposition.OPEN:
        return None if req is None else _open(state, ops, op, key, pr, head, req)
    if where is Disposition.CLOSED_UNMERGED:
        return None
    deps = DEPS_FACTORY(state)
    if req is None:
        live = act_status.mode_probe(state, deps)
        if isinstance(live, Unavailable):
            raise an._unresolved(f"act mode of product: {live.reason}")
        if live.mode == act_trust.PRE_MIGRATION:
            # ACT_MODE[P] record never existed: admission at T — legacy (§10),
            # same outcome full enumeration would give; old code continues
            return None
    return _merged(state, ops, dag, op, key, pr, head, req, facts, deps)


def _open(state, ops, op, key, pr: int, head: str, req: NodeRequest) -> an.ApprovalOutcome:
    deps = DEPS_FACTORY(state)
    live = act_status.mode_probe(state, deps)
    if isinstance(live, Unavailable):
        raise an._unresolved(f"act mode of product: {live.reason}")
    if live.mode != "review":
        raise an._unresolved(f"review/v1 request, but product mode is currently — {live.mode}")
    refusal = live_policy_refusal(req.policy, live.activation.merge_commit)
    if refusal is not None:
        _invalidate(state, key, refusal)
    facts = act_facts.open_review(deps.gh, state.repo_slug, pr)
    if isinstance(facts, Unavailable):
        raise an._unresolved(f"candidate-PR #{pr} review: {facts.reason}")
    if facts.head_sha != head:
        raise an._unresolved(f"PR #{pr} head moved between reads")
    effective = act_facts.effective(facts, Clock(deps.now()))
    if isinstance(effective, Unavailable):
        raise an._unresolved(f"effective reviews PR #{pr}: {effective.reason}")
    act = find_act(head, effective, live.policy)
    if act is None:
        return an.ApprovalOutcome(
            f"{WAITING_HUMAN_APPROVAL}: candidate-PR #{pr} waiting for human approve from "
            f"human_approvers on head {head[:12]}. Request {key} alive",
            request=key,
        )
    code = ops.merge(state.repo, pr, head, None)
    if code != 0:
        hint = an._MERGE_CODE_HINTS.get(code, "merge not performed")
        return an.ApprovalOutcome(
            f"approve {act.login} exists, agent delivery refused with code {code}: {hint}. "
            f"Request {key} alive",
            request=key,
        )
    return an.ApprovalOutcome(
        f"{WAITING_DELIVERY}: candidate-PR #{pr} delivered by agent after approve "
        f"{act.login}; repeat call — delivery decision and envelope",
        request=key,
    )


def _legacy(state, ops, dag, op, key, facts) -> Callable[[], object]:
    def verdict() -> object:
        got = an._legacy_outcome(state, ops, dag, op, key, facts)
        return Unavailable(got.text) if isinstance(got, an.LegacyHalt) else got

    return verdict


def _head_hashes(state: RunState, ops: Ops, req: NodeRequest, head: str):
    hashes: dict[str, str] = {}
    for entry in req.nodes.values():
        text = ops.show_file(state.target_dir, head, entry.path)
        if text is None:
            return Unavailable(f"{entry.path} in {head[:12]} unreadable")
        try:
            hashes[entry.path] = self_hash_v(text, ACT_REVIEW_V1)
        except ProjectionError as exc:
            return Unavailable(str(exc))
    return hashes


def _merged(state, ops, dag, op, key, pr, head, req, facts, deps) -> an.ApprovalOutcome | None:
    decider = act_status.Decider(state, ops, deps, dag)
    trust = decider.trust()
    if isinstance(trust, Unavailable):
        raise an._unresolved(f"trusted context: {trust.reason}")
    outcome, delivery = act_context.delivery_verdict(
        deps.readers, trust, decider.journal,
        product=state.repo_slug, pr=pr,
        paths=sorted(e.path for e in req.nodes.values()) if req else [],
        request=req, request_act=ACT_REVIEW_V1 if req else None, head_sha=head,
        facts_transport=deps.gh,
        self_hashes=lambda: _head_hashes(state, ops, req, head),
        legacy=_legacy(state, ops, dag, op, key, facts),
    )
    if isinstance(outcome, LegacyAccepted):
        return None
    if isinstance(outcome, Rejected):
        _invalidate(state, key, f"{outcome.code}: {outcome.detail}")
    if isinstance(outcome, Ambiguous):
        raise an._unresolved(
            f"{AMBIGUOUS}: outcome depends on event ordering within the merge second — facts will "
            f"not change; standard exit — `--repropose {key}`"
        )
    if isinstance(outcome, Unavailable):
        tail = (" — PR facts will not change; exit — `--repropose`"
                if outcome.reason.startswith("actor_unresolved") else "")
        raise an._unresolved(f"{outcome.reason}{tail}")
    if not isinstance(outcome, Accepted) or req is None or delivery is None:
        raise an._unresolved(f"candidate-PR #{pr} delivery not established")
    _record_act(state, key, req, outcome, delivery, trust)
    current = DeliveredRequest(outcome.merge_commit, head, req)
    expected = {n: render_envelope(expected_envelope(current, n, outcome.review_id))
                for n in req.nodes}
    return _finalize(state, ops, dag, key, expected)


def _record_act(state, key, req, accepted, delivery, trust) -> None:
    op = state.ops[key]
    if op.get("review_id") is None:
        al.record_review_act(state, key, accepted, delivery, req.policy.activation_commit,
                             trust.unverified, trust.root)
        return
    if (op["review_id"], op["merge_commit"]) != (accepted.review_id, accepted.merge_commit):
        raise an._unresolved(
            f"request {key}: recorded act {op['review_id']}/{op['merge_commit']}, current "
            f"decision — {accepted.review_id}/{accepted.merge_commit}"
        )


# --- finalize ------------------------------------------------------------------------


def envelope_commit_defect(state: RunState, ops: Ops, expected: Mapping[str, str],
                           head: str) -> str | None:
    """Envelope commit — exactly the request node envelope paths with expected content."""
    touched = ops.commit_files(state.target_dir, head)
    if touched is None:
        return f"envelope commit {head[:12]} unreadable"
    want = {envelope_path(state.ws_id, n): text for n, text in expected.items()}
    if set(touched) != set(want):
        return f"envelope commit touches {sorted(touched)}, expected exactly {sorted(want)}"
    for path, text in sorted(want.items()):
        if ops.show_file(state.target_dir, head, path) != text:
            return f"{path}: content not equal to expected envelope"
    return None


def _finalize(state, ops, dag, key, expected: Mapping[str, str]) -> an.ApprovalOutcome:
    op = state.ops[key]
    if op.get("finalize_pr") is not None:
        return _reconcile_finalize(state, ops, dag, key, expected)
    branch, head = op["finalize_branch"], op.get("finalize_head_sha")
    paths = sorted(envelope_path(state.ws_id, n) for n in expected)
    if head is None:
        ops.switch_to(state.target_dir, branch, an._base_ref(state))
        for node, text in expected.items():
            path = Path(state.target_dir) / envelope_path(state.ws_id, node)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        ops.commit_paths(state.target_dir, paths,
                         f"spec: {state.ws_id} — review/v1 envelope of nodes {', '.join(expected)}")
        head = ops.rev_parse(state.target_dir, "HEAD")
        if head is None:
            raise RuntimeError("envelope commit did not happen: HEAD unresolvable")
        al.record_finalize_head_sha(state, key, head)
    else:
        an._switch_to_request_branch(state, ops, branch, head)
    ops.push_branch(state.target_dir, branch)
    who, why = an.finalize_merge_policy(state.target_dir)
    pr = an._adopt_or_create_pr(
        state, ops, branch, head,
        f"spec: {state.ws_id} — review/v1 envelope of nodes {', '.join(expected)}",
        f"Approval envelope of nodes {', '.join(expected)} (spec §9.1 (a)).\n\n"
        f"Act — approve {op['approved_by']} on candidate-PR #{op['candidate_pr']} head "
        f"(review {op['review_id']}); this PR grants no authority.",
        an.HUMAN_MERGE_LABEL if who == "human" else "",
    )
    al.record_finalize_pr(state, key, pr)
    if who == "human":
        return an.ApprovalOutcome(
            f"envelope created PR #{pr}; human merges ({why}). Request {key} alive",
            request=key,
        )
    return _agent_merge(state, ops, dag, key, expected, pr, head)


def _agent_merge(state, ops, dag, key, expected, pr: int, head: str) -> an.ApprovalOutcome:
    reason = an._try_agent_merge(
        state, ops, dag, state.ops[key], list(expected), pr, head,
        form=lambda: envelope_commit_defect(state, ops, expected, head),
    )
    if reason is None:
        return _reconcile_finalize(state, ops, dag, key, expected)
    return an.ApprovalOutcome(
        f"envelope created PR #{pr}; {reason.reason}. Request {key} alive", request=key
    )


def _reconcile_finalize(state, ops, dag, key, expected) -> an.ApprovalOutcome:
    op = state.ops[key]
    pr = op["finalize_pr"]
    facts = an._pr_facts(state, ops, pr)
    where = an._disposition(facts, pr)
    if where is Disposition.OPEN:
        head = op.get("finalize_head_sha")
        if head is not None and an.finalize_merge_policy(state.target_dir)[0] == "agent":
            return _agent_merge(state, ops, dag, key, expected, pr, str(head))
        return an.ApprovalOutcome(f"envelope PR #{pr} open — waiting for merge", request=key)
    if where is Disposition.CLOSED_UNMERGED:
        _invalidate(state, key, f"envelope PR #{pr} closed without merge")
    event = af.merge_event(facts)
    if event.outcome is not Outcome.FOUND or event.value is None:
        raise an._unresolved(f"envelope PR #{pr} merge-commit — {event.detail}")
    commit = event.value.commit
    _require_in_base(state, ops, key, commit, f"envelope PR #{pr}")
    for node, text in expected.items():
        got = ops.show_file(state.target_dir, commit, envelope_path(state.ws_id, node))
        if got is None:
            raise an._unresolved(f"envelope {node} at {commit[:12]} unreadable")
        if got != text:
            _invalidate(state, key, f"envelope PR #{pr} delivered wrong envelope for node {node}")
    an._ensure_finalize_identity(state, ops, key, op)
    al.complete_request(state, key)
    # owner decision 01.11 (stop/finalize race): request completed — envelope in base, — but
    # "approved" declared only with current admission; stop delivered between
    # act and finalize merge — actual state instead of success.
    refusal = act_status.noop_refusal(state, ops, dag, list(expected))
    if refusal is not None:
        raise RuntimeError(
            f"review/v1 envelope in base (PR #{pr}), request {key} completed, but nodes not "
            f"approved — {refusal}"
        )
    return an.ApprovalOutcome(
        f"review/v1 envelope in base (PR #{pr}): nodes {', '.join(expected)} approved, "
        f"request {key} completed",
        request=key,
    )


def _in_base(state: RunState, ops: Ops, commit: str) -> bool | None:
    """merge-commit reachable from fresh base (B1-15); `None` — not established."""
    ops.checkout_and_pull(state.target_dir, an._base_ref(state))
    return ops.is_ancestor(state.target_dir, commit, an._base_ref(state))


def _require_in_base(state: RunState, ops: Ops, key: str, commit: str, what: str) -> None:
    reached = _in_base(state, ops, commit)
    if reached is None:
        raise an._unresolved(f"{what}: reachability of {commit[:12]} from base")
    if not reached:
        _invalidate(state, key, f"{what} not merged into base {an._base_ref(state)}")


# --- reopen and audit ----------------------------------------------------------------

STOP_REASON = "node {node} reopen"


def reopen(state: RunState, ops: Ops, dag: Dag, node: str) -> str | None:
    """Stop active `review/v1` approval before new wave (§8, Q1)."""
    base = an._base_ref(state)
    ops.checkout_and_pull(state.target_dir, base)
    history = act_status.load_history(ops, state, base)
    if isinstance(history, Unavailable):
        raise an._unresolved(f"node request history: {history.reason}")
    current = current_event(history, node)
    if not isinstance(current, DeliveredRequest):
        return None
    gen = current.request.nodes[node].generation
    branch = f"stop/{state.ws_id}-{node}-g{gen}"
    path = stop_path(state.ws_id, node, gen)
    record = render_stop(StopRecord(node, gen, STOP_REASON.format(node=node)))
    found = af.search_pr(ops, state.repo_slug, branch, any_state=True)
    if found.outcome is Outcome.UNAVAILABLE:
        raise an._unresolved(f"searching stop-PR on branch {branch} — {found.detail}")
    if found.outcome is Outcome.ABSENT:
        ops.switch_to(state.target_dir, branch, base)
        file = Path(state.target_dir) / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(record, encoding="utf-8")
        ops.commit_paths(state.target_dir, [path], f"spec: {state.ws_id} — stop {node} g{gen}")
        ops.push_branch(state.target_dir, branch)
        head = ops.rev_parse(state.target_dir, "HEAD") or ""
        pr = ops.create_pr(state.target_dir, state.repo_slug, branch,
                           f"spec: {state.ws_id} — approval stop {node} g{gen}",
                           f"Stop record (spec §8, Q1): `{path}`. Revokes only.", "")
    else:
        pr = int(found.value or 0)
        head = an.pr_head(state, ops, pr) or ""
    facts = an._pr_facts(state, ops, pr)
    if an._disposition(facts, pr) is Disposition.OPEN:
        missing = an._missing_approving_review(state, ops, pr)
        if missing is not None:
            raise RuntimeError(f"{missing}; then retry --reopen {node}")
        code = ops.merge(state.repo, pr, head, None)
        if code != 0:
            raise RuntimeError(
                f"stop-PR #{pr}: agent merge refused with code {code} — stop not "
                f"delivered, node {node} remains approved; retry --reopen"
            )
        facts = an._pr_facts(state, ops, pr)
    if an._disposition(facts, pr) is not Disposition.MERGED:
        raise RuntimeError(f"stop-PR #{pr} not merged — node {node} remains approved")
    event = af.merge_event(facts)
    if event.outcome is not Outcome.FOUND or event.value is None:
        raise an._unresolved(f"stop-PR #{pr} merge-commit — {event.detail}")
    # stop delivery proven by base, not PR state (B1-15)
    reached = _in_base(state, ops, event.value.commit)
    if reached is None:
        raise an._unresolved(f"stop-PR #{pr}: reachability from base")
    if not reached:
        raise RuntimeError(f"stop-PR #{pr} merged not into base — node {node} remains approved")
    if ops.show_file(state.target_dir, event.value.commit, path) != record:
        raise RuntimeError(
            f"stop-PR #{pr} does not carry stop record {path} of node {node} generation {gen} — "
            "node remains approved; resolve PR manually"
        )
    # positive judgment «stopped» — same input as status (B2-3): active
    # node event in base history — exactly this stop at this merge-commit
    after = act_status.load_history(ops, state, base)
    if isinstance(after, Unavailable):
        raise an._unresolved(f"history after stop-PR #{pr}: {after.reason}")
    stopped = DeliveredStop(event.value.commit,
                            StopRecord(node, gen, STOP_REASON.format(node=node)))
    if current_event(after, node) != stopped:
        raise RuntimeError(
            f"stop-PR #{pr}: active node {node} event in base — not this stop "
            f"g{gen}; resolve manually"
        )
    return f"stop {path} (g{gen}) delivered in PR #{pr}"


def audit_late_dismissals(state: RunState, ops: Ops, key: str,
                          deps: act_status.Deps | None = None) -> int:
    """Dismissals after completed `review/v1` request delivery → audit events (§8)."""
    op = state.ops[key]
    if op.get("act") != ACT_REVIEW_V1 or op.get("status") != al.STATUS_COMPLETED:
        return 0
    deps = deps or DEPS_FACTORY(state)
    facts = act_facts.open_review(deps.gh, state.repo_slug, op["candidate_pr"])
    if isinstance(facts, Unavailable):
        return 0  # audit not read; decision does not depend on it
    merged_at = op["merged_at"]
    written = 0
    for d in facts.dismissals:
        if d.created_at > merged_at and al.record_audit(state, key, {
            "event": "review_dismissed_after_delivery",
            "review_id": d.review_id,
            "at": d.created_at,
        }):
            written += 1
    return written
```

(Timestamps — canonical `YYYY-MM-DDTHH:MM:SSZ`: string comparison matches temporal, like steward.)

- [ ] **Step 6: Branch `approve_node`**

`_advance` — fragment above. `_try_agent_merge` — named `form`:

```python
def _try_agent_merge(state, ops, dag, op, nodes, pr, head, *,
                     form: Callable[[], str | None] | None = None) -> MergeRefusal | None:
    ...
    defect = form() if form is not None else _envelope_form_defect(state, ops, dag, op, nodes, head)
```

`_propose` — right after `upstream_blobs = …` (`:375`), before debt block (node status in product
`review` — not frontmatter):

```python
    from governance import act_node, act_status

    deps = act_node.DEPS_FACTORY(state)
    live = act_status.mode_probe(state, deps)  # once: both status and creation mode
    if isinstance(live, Unavailable):  # d1 (D1-1): before any no-op — mode unknown
        raise _unresolved(f"act mode of product (node {node_id}): {live.reason}")
    statuses = (act_status.statuses_at_base(state, ops, dag, live, deps)
                if live.mode == "review" else None)
```

after `_require_no_reopened_pr(...)`, before `self_hash`:

```python
    made = act_node.creation(state, ops, deps, live)  # Unavailable — refusal before record
```

and replacement of `debt = na.node_debt(...)` / no-op / pins block (`:376–386`):

```python
    if statuses is not None and statuses.is_review(node_id):
        verdict = statuses.of(node_id)
        if verdict == act_status.APPROVED:
            return ApprovalOutcome(f"{node_id}: honestly approved (review/v1) — no-op")
        if verdict.startswith("unavailable:"):
            raise _unresolved(f"node status {node_id}: {verdict}")
        debt = _review_debt(node_id, text, verdict)
    else:
        debt = na.node_debt(node_id, text, upstream_blobs)
        if debt is None and statuses is not None:
            # d1: product in `review` — frontmatter without debt is only premise (§9.1 (a) item 3);
            # no-op only on current node status (old act provenance)
            verdict = statuses.of(node_id)
            if verdict.startswith("unavailable:"):
                raise _unresolved(f"node {node_id} status without review/v1 event: {verdict}")
            if verdict != act_status.APPROVED:
                debt = _review_debt(node_id, text, verdict)
        if debt is None:
            return ApprovalOutcome(f"{node_id}: honestly approved — nothing to approve (no-op)")
        if debt.kind in (na.DEBT_PINS, na.DEBT_UNKNOWN_STATUS):
            raise RuntimeError(debt.render())
```

(The «guards before first record» order is preserved: `mode_probe`, `statuses_at_base` and `creation`
only read. Unset mode refuses **right after `mode_probe`**, before any no-op
(review d1, D1-1): old version left `statuses=None` and gave no-op by frontmatter.
Every successful early exit of `_propose` for product in `review` goes via `Statuses.of` — list
in revision section «Owner decisions 01.11».)

Joining and recording:

```python
    if joined is not None and joined[1].get("act") != made.act:
        raise RuntimeError(
            f"live step request {al.request_key(*joined[0])} — act "
            f"{joined[1].get('act') or 'no marker'}, new — {made.act or 'no marker'}: "
            "they cannot be joined; wait for its termination"
        )
    if made.act is None:
        snapshot = _pinned_policy(state, ops, joined, node_id)
        policy_record = snapshot.as_record()
    else:
        policy_record = made.pin.as_record()
        if joined is not None and joined[1]["policy"] != policy_record:
            raise RuntimeError(
                f"live request {al.request_key(*joined[0])} pinned another policy "
                "activation — node not appended; wait for its policy_changed / --repropose"
            )
    generation = act_node.generation_of(made, node_id) if made.act else None
    ...
        al.extend_request(state, key, node_id, self_hash, upstream_blobs, generation=generation)
    ...
        key = al.start_request(
            ..., policy=policy_record, act=made.act,
            generations={node_id: generation} if made.act else None,
        )
```

`propose_from_source` — same technique: `live = act_status.mode_probe(state, deps)`,
`made = act_node.creation(state, ops, deps, live)` before first record;
`generations = {n: act_node.generation_of(made, n) for n in node_ids}` for `review/v1`;
`start_request(..., act=made.act, generations={first: generations[first]})`,
`extend_request(..., generation=generations[node])`.

`_sync_branch_to_snapshot` — before `forced = _sync_source_layer(...)`:

```python
    from governance import act_node

    manifest = act_node.manifest_file(state, dag, op, key)
    if manifest is not None:
        rel, text = manifest
        path = Path(state.target_dir) / rel
        if not (path.is_file() and path.read_text(encoding="utf-8") == text):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            changed.append(rel)
```

`_publish_candidate` — `_adopt_or_create_pr(..., label=act_node.label_for(op))`; final
message for `review/v1`: «submitted for approval, candidate-PR #N. Approval — human approve
from human_approvers on this PR head; after approve retry call — agent will deliver PR».
`_candidate_body` for `op["act"] == "review/v1"`:

```python
    if op.get("act") == "review/v1":
        policy = op["policy"]
        return "\n".join([
            f"Proposal for approval of bundle {state.ws_id} nodes (§I12, act review/v1).",
            "",
            "**Approval act — human approve from `human_approvers` on this PR head.** "
            "Agent merges after act; human merge does not create signature.",
            "",
            f"Nodes: {', '.join(op['nodes'])}.",
            f"run-id: {state.run_id}",
            "act: review/v1",
            f"policy-activation: {policy['activation_commit']}",
            *(["", f"Reason: {debt.reason}."] if debt is not None else []),
        ])
```

`_policy_ref(op)` — for `review/v1`: `f"policy {op['policy']['repo']}@{op['policy']['activation_commit']} (review/v1)"`.

`_reconcile_candidate` already sits on top of `_legacy_outcome` — extraction moved to Task 14
(Step 3a, revision b3: `LegacyProbe` must execute the same full old contract); here
`_legacy_outcome` is only consumed (`act_node._legacy`).

- [ ] **Step 7: Runner hooks**

`governance/runner.py`, `reopen` — after dirty-tree check, before `state.wave = …`:

```python
    from governance import act_node

    stopped = act_node.reopen(state, ops, dag, node)
    if stopped is not None:
        print(f"reopen: {stopped}")
```

`resume` — at the start, after loading state:

```python
    from governance import act_node

    for nums, op in al.requests(state):
        if op.get("act") == "review/v1" and op.get("status") == al.STATUS_COMPLETED:
            act_node.audit_late_dismissals(state, ops, al.request_key(*nums))
```

`_print_status` — after `ops:` list (events already in `state.ops["audit-…"]`, no separate print
needed: key printed by common loop; line `audit-approve-…` with `events=[…]` is
the event display).

Runner test (`tests/test_governance_runner.py`): `test_reopen_stops_review_node_before_wave` —
`act_node.reopen` substituted with one raising `RuntimeError` → `runner.reopen` refuses, `state.wave`
and wave ops untouched.

- [ ] **Step 8: Unified node history state — item 9, variant (B) (owner decision 01.11)**

`governance/act_envelope.py` — `current_event`, `generation_refusal`, `next_generation` (~196–223)
replaced by one computation; `generation_refusal` removed (no consumers outside `act_envelope`,
`act_status` and `tests/test_act_envelope.py` — verified against master tree `a16e305`):

```python
@dataclass(frozen=True)
class Ignored:
    """Node record that did not become its event (Part A notes item 9, variant (B))."""

    event: Event
    reason: str


@dataclass(frozen=True)
class NodeHistory:
    """Active node history state — single computation (owner
    decision 01.11): `current` — active event; `generation` — generation of last accepted
    request (0 — none); `top` — largest generation among ALL node records, including
    ignored (`next_generation` exceeds it: new file won't match existing);
    `ignored` — records that did not become events, with reason."""

    current: Event | None
    generation: int
    top: int
    ignored: tuple[Ignored, ...]


def node_history(history: History, node: str) -> NodeHistory:
    """One pass through node records, oldest first. Request with generation not greater than
    active and stop of non-active generation are ignored: do not become
    event and do not advance generation — grant no authority and do not lock node."""
    current: Event | None = None
    last = top = 0
    ignored: list[Ignored] = []
    for event in history:
        if not _touches(event, node):
            continue
        gen = _generation(event, node)
        top = max(top, gen)
        if isinstance(event, DeliveredStop) and (gen != last or last == 0):
            reason = f"node {node}: stop of generation {gen}, active {last}"
            ignored.append(Ignored(event, reason))
            continue
        if isinstance(event, DeliveredRequest) and gen <= last:
            reason = f"node {node}: generation {gen} not greater than previous {last}"
            ignored.append(Ignored(event, reason))
            continue
        if isinstance(event, DeliveredRequest):
            last = gen
        current = event
    return NodeHistory(current, last, top, tuple(ignored))


def current_event(history: History, node: str) -> Event | None:
    """Active node event — from `node_history`."""
    return node_history(history, node).current


def next_generation(history: History, node: str) -> int:
    """Generation of next node request — from `node_history`."""
    return node_history(history, node).top + 1
```

`envelope_refusal` — first three lines (`broken = generation_refusal(...)` / `if broken ...` /
`return broken`) removed: node event — `current_event` (i.e. `node_history`), envelope
checks unchanged.

`governance/act_status.py` (Task 14 listing) — `generation_refusal` removed from `governance.act_envelope` import,
three lines removed from `Statuses._compute`: `broken = generation_refusal(...)` /
`if broken is not None:` / `return f"not_approved:{broken}"`. `is_review`, `_stopped` and
`_compute` take event via `current_event` — i.e. from same `node_history`;
`act_node.reopen` (event and stop generation) and `act_node.generation_of` (`next_generation`)
— too. No other record skip locations: rule lives in one function.

`tests/test_act_envelope.py` (Part A tests) — `generation_refusal` replaced by
`node_history` in import; `test_non_monotonic_generation_refused` replaced with:

```python
def test_non_monotonic_request_ignored() -> None:
    """Part A notes item 9, variant (B) (owner decision 01.11): request with generation not
    greater than active — not a node event; active event and generation unchanged."""
    stale = DeliveredRequest("5" * 40, "a5" * 20, _req("approve-2-1-4", 2))
    state = node_history([OLD, NEW, stale], "req")
    assert state.current is NEW and state.generation == 2
    assert len(state.ignored) == 1
    assert state.ignored[0].reason == "node req: generation 2 not greater than previous 2"
    assert envelope_refusal(_env(NEW), [OLD, NEW, stale], "req", "h" * 40, PINS, "21") is None
```

`test_stop_of_other_generation_refused` replaced with (together with new agreement tests):

```python
def test_stop_of_other_generation_is_noop() -> None:
    """Item 9 (B): stop of non-active generation nothing to revoke — ignored."""
    stale = DeliveredStop("3" * 40, StopRecord("req", 1, "wrong generation"))
    state = node_history([OLD, NEW, stale], "req")
    assert state.current is NEW
    assert len(state.ignored) == 1
    assert state.ignored[0].reason == "node req: stop of generation 1, active 2"
    assert envelope_refusal(_env(NEW), [OLD, NEW, stale], "req", "h" * 40, PINS, "21") is None


def test_stop_before_any_request_ignored() -> None:
    """Item 9 (B): node stop without accepted request — not an event; node remains without
    event (old path), next generation — above record."""
    stray = DeliveredStop("3" * 40, StopRecord("req", 1, "foreign record"))
    state = node_history([stray], "req")
    assert state.current is None and state.generation == 0
    assert len(state.ignored) == 1
    assert state.ignored[0].reason == "node req: stop of generation 1, active 0"
    assert next_generation([stray], "req") == 2


def test_ignored_request_then_next_generation_is_current() -> None:
    """Item 9 (B): after ignored record request `g+1` — active event."""
    stale = DeliveredRequest("5" * 40, "a5" * 20, _req("approve-2-1-4", 2))
    history = [OLD, NEW, stale, AGAIN]
    assert node_history(history, "req").current is AGAIN
    assert envelope_refusal(_env(AGAIN), history, "req", "h" * 40, PINS, "21") is None
    assert next_generation(history, "req") == 4


STRAY_STOP = DeliveredStop("6" * 40, StopRecord("req", 9, "foreign generation"))
STALE_REQ = DeliveredRequest("5" * 40, "a5" * 20, _req("approve-2-1-4", 1))


@pytest.mark.parametrize("history", [
    [], [OLD], [OLD, NEW], [OLD, NEW, STOP2], [OLD, NEW, STOP2, AGAIN], [STRAY_STOP],
    [OLD, STRAY_STOP], [OLD, NEW, STALE_REQ], [OLD, NEW, STOP2, STALE_REQ, AGAIN],
    [OLD, NEW, STOP2, STOP2],
], ids=["empty", "one", "two", "stopped", "after_stop", "stray_stop", "stop_other_gen",
        "stale_request", "stale_then_next", "double_stop"])
def test_history_consumers_agree(history: list) -> None:
    """Owner decision 01.11: single state computation — `current_event`,
    `next_generation` and `envelope_refusal` derived from `node_history`, no second skip rule."""
    state = node_history(history, "req")
    assert current_event(history, "req") is state.current
    assert next_generation(history, "req") == state.top + 1
    reason = envelope_refusal(_env(NEW), history, "req", "h" * 40, PINS, "21")
    if state.current is None:
        assert reason == "node req: no delivered review/v1 request"
    elif isinstance(state.current, DeliveredStop):
        gen = state.current.stop.generation
        assert reason == f"node req: approval of generation {gen} stopped"
    else:
        assert (reason is None) is (state.current is NEW)
```

`tests/test_act_status.py` — imports from `governance.act_envelope` add `next_generation`,
`node_history`; tests:

```python
STRAY = DeliveredStop("d" * 40, StopRecord("behaviour-spec", 7, "foreign generation"))


def _beh(rid: str, merge: str, gen: int) -> DeliveredRequest:
    return delivered(rid, merge, {"behaviour-spec": (H_BEH, gen)},
                     {"behaviour-spec": {"requirements": "blob-req"}})


def test_ignored_record_then_next_generation_approves() -> None:
    """Part A notes item 9, variant (B) (owner decision 01.11): ignored
    records (stop of foreign generation, request with non-increasing generation) do not lock node —
    previous generation approval active, next request `g+1` approves node."""
    (r1, r2), snap = both_approved()
    history = (r1, r2, STRAY, _beh("approve-3-1-1", "c" * 40, 1))
    assert statuses(history, snap).of("behaviour-spec") == "approved"
    gen = next_generation(history, "behaviour-spec")
    r4 = _beh("approve-4-1-1", "e" * 40, gen)
    history = (*history, r4)
    assert "envelope of different generation" in statuses(history, snap).of("behaviour-spec")
    snap.files[envelope_path(WS, "behaviour-spec")] = envelope(r4, "behaviour-spec")
    assert statuses(history, snap).of("behaviour-spec") == "approved"


@pytest.mark.parametrize("tail", ["none", "stray_stop", "stale_request", "own_stop",
                                  "stray_then_own_stop"])
def test_statuses_agree_with_node_history(tail: str) -> None:
    """Owner decision 01.11: `Statuses` derives node event from same `node_history`
    as `current_event`/`envelope_refusal`/`reopen`, — no second skip rule."""
    (r1, r2), snap = both_approved()
    own = DeliveredStop("e" * 40, StopRecord("behaviour-spec", 1, "reopened"))
    extra = {"none": (), "stray_stop": (STRAY,), "own_stop": (own,),
             "stale_request": (_beh("approve-3-1-1", "c" * 40, 1),),
             "stray_then_own_stop": (STRAY, own)}[tail]
    history = (r1, r2, *extra)
    state = node_history(history, "behaviour-spec")
    st = statuses(history, snap)
    assert st.is_review("behaviour-spec") is (state.current is not None)
    expected = ("approved" if state.current is r2 else
                f"not_approved:stopped:g{state.current.stop.generation}")
    assert st.of("behaviour-spec") == expected


def test_stray_stop_does_not_make_legacy_node_review() -> None:
    """Item 9 (B): node stop without `review/v1` event — not an event; node stays on
    old path with same answer as without record (DoS with one record impossible)."""
    _history, snap = both_approved()
    stray = DeliveredStop("d" * 40, StopRecord("requirements", 1, "foreign record"))
    st = statuses((stray,), snap)
    assert st.is_review("requirements") is False
    assert st.of("requirements") == statuses((), snap).of("requirements")
```

- [ ] **Step 9: Run tests to verify they pass**

Run: `uv run --group governance pytest tests/test_act_node.py tests/test_act_envelope.py tests/test_act_status.py tests/test_governance_approve_node.py tests/test_governance_approval_ledger.py tests/test_governance_runner.py -v`
Expected: PASS; existing old-path tests — no expectation changes (`tests/conftest.py`
Task 14 gives pre-migration product: `route` for unmarked request returns `None`,
`_legacy_outcome` keeps old texts); Part A `test_act_envelope.py` tests change
expectations of exactly two tests (Step 8, item 9 (B)). Full set in both modes, ruff, pyrefly.

- [ ] **Step 10: Commit**

```bash
git add governance/act_node.py governance/approve_node.py governance/approval_ledger.py \
  governance/act_decision.py governance/act_envelope.py governance/ops.py governance/runner.py \
  governance/act_status.py \
  tests/test_act_node.py tests/test_act_ops_body.py tests/test_governance_runner.py \
  tests/test_act_envelope.py tests/test_act_status.py
git commit -m "feat(act): review/v1 node path — common entry admission, manifest request, envelope, stop, audit"
```

### Task 13a: `--repropose` — node request reissue

**Files:**
- Modify: `governance/act_node.py` (`repropose`)
- Modify: `governance/approve_node.py` (`approve_node(..., predecessor=None)`, `_propose`,
  `propose_from_source` — pass-through of `predecessor`)
- Modify: `governance/approval_ledger.py` (`start_request(..., predecessor=None)`, `successor_of`)
- Modify: `governance/task_bridge.py` (CLI `--repropose <request-key>`, mutually exclusive with
  other actions like `--approve-node`)
- Test: `tests/test_act_repropose.py`

Spec §6 and Task 13 name `--repropose` as standard exit (`policy_changed`, `Ambiguous`,
permanently unresolvable — incl. `actor_unresolved` for entire PR (O15), `act_migrated`); no such
command exists today. **Brief** (`brief_tools repropose`) moves to Task 17: brief `v2` request with
activation pin appears only with M2 discovery (plan executor decision R-14 — without `v2`
nothing to reissue; cost — before Part C brief exit is unchanged, new request manually via
`brief-propose`).

Rules (without rewriting terminal records — `approval_ledger._update` forbids):
- **Predecessor terminal** (`invalidated:*`, `abandoned`): record untouched; its still-open
  PRs closed (`_close_if_open` with reason from record — otherwise
  `_require_no_reopened_pr` will block new candidate); **successor** created — new request
  (`next_attempt`, new branch, current pin) with field `predecessor: <key>`.
- **Predecessor alive** (merged candidate with permanent `Ambiguous`/`Unavailable`; open
  candidate with old pin): permitted transition live → `invalidate_request(key, "reproposed:
  <reason>")`, open PR closed (`_close_if_open`), then successor.
- **`completed`** — refusal: completed approval not reissued, stop — `--reopen`.
- Predecessor evidence (`review_id`, `delivery`, audit) stays in its record.
- Recovery: repeated `--repropose <key>` finds successor (`successor_of`) and continues
  it, does not create second one.
- Generation history not filtered by act validity (§9.1 p. 0a): candidate delivered without
  valid act — last node event, node "not approved", rollback to earlier generation forbidden;
  `next_generation` — from full history (Task 14 already counts this way).
- No path turns a previous request into approved.

- [ ] **Step 1: Write the failing tests** — `tests/test_act_repropose.py`:

```python
"""--repropose: request successor without rewriting terminal record (§6, Task 13)."""

from __future__ import annotations

import copy
from dataclasses import replace
from pathlib import Path

import pytest

pytest.importorskip("steward")

from governance import act_node, act_status  # noqa: E402
from governance import approval_ledger as al  # noqa: E402
from governance import approve_node as an  # noqa: E402
from governance.act_check import ActivationView  # noqa: E402
from governance.act_decision import Accepted, Rejected  # noqa: E402
from governance.act_envelope import (  # noqa: E402
    DeliveredRequest,
    envelope_path,
    next_generation,
)
from governance.act_time import Ambiguous, Unavailable  # noqa: E402
from tests.test_act_node import NOW, BodyOps, Stand  # noqa: E402
from tests.test_governance_approve_node import (  # noqa: E402
    SLUG,
    World,
    _git,
    _make_world,
    approve,
)


@pytest.fixture()
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> World:
    w = _make_world(tmp_path, monkeypatch, seed_nodes=True)
    return replace(w, ops=BodyOps(w.forge))


@pytest.fixture()
def stand(world: World, monkeypatch: pytest.MonkeyPatch) -> Stand:
    return Stand(world, monkeypatch)


def _repropose(world: World, key: str):
    return act_node.repropose(world.state, world.ops, key)


def test_after_policy_changed_successor_carries_predecessor(world, stand, monkeypatch):
    first = approve(world, "charter")
    key = first.request
    newer = ActivationView(("activation", "b" * 40), "b" * 40, NOW)
    monkeypatch.setattr(act_status, "mode_probe",
                        lambda s, d=None: replace(stand.live(), activation=newer))
    with pytest.raises(RuntimeError, match="policy_changed"):
        approve(world, "charter")
    before = copy.deepcopy(world.state.ops[key])
    out = _repropose(world, key)
    succ = al.successor_of(world.state, key)
    assert succ is not None and world.state.ops[succ]["predecessor"] == key
    assert world.state.ops[key] == before  # terminal record not touched
    assert world.state.ops[succ]["policy"]["activation_commit"] == "b" * 40
    assert out.request == succ


def test_persistent_ambiguous_merged_candidate(world, stand):
    first = approve(world, "charter")
    key = first.request
    stand.approve_head(world.state.ops[key]["candidate_pr"])
    approve(world, "charter")  # agent delivery
    stand.verdict = Ambiguous()
    with pytest.raises(RuntimeError, match="--repropose"):
        approve(world, "charter")
    _repropose(world, key)
    assert world.state.ops[key]["status"] == al.STATUS_INVALIDATED
    assert world.state.ops[key]["reason"].startswith("reproposed:")
    assert al.successor_of(world.state, key) is not None


def _squash_pr(world: World, pr: int, *, login: str = "alice") -> str:
    """Human merges candidate by squash: one parent, PR head — only in
    `refs/pull/N/head` and PR facts (B1-9)."""
    rec, clone = world.forge.prs[pr], world.forge.merger
    assert clone is not None
    _git(clone, "fetch", "-q", "origin")
    _git(clone, "switch", "-q", "master")
    _git(clone, "reset", "-q", "--hard", "origin/master")
    _git(clone, "merge", "-q", "--squash", f"origin/{rec['branch']}")
    _git(clone, "commit", "-qm", f"PR #{pr} (squash)")
    sha = _git(clone, "rev-parse", "HEAD")
    _git(clone, "push", "-q", "origin", "master",
         f"refs/remotes/origin/{rec['branch']}:refs/pull/{pr}/head")
    rec.update(state="MERGED", mergedBy={"login": login}, mergedAt=NOW,
               mergeCommit={"oid": sha})
    return sha


def test_squash_delivery_read_and_repropose_cycle(world, stand):
    """B1-9: squash delivery read by history (head from PR facts, not from second
    parent), permanent Ambiguous leads to --repropose, successor created."""
    first = approve(world, "charter")
    key = first.request
    pr = world.state.ops[key]["candidate_pr"]
    stand.approve_head(pr)
    _squash_pr(world, pr)
    # history reader uses LOCAL base: sync target first (B2-4)
    world.ops.checkout_and_pull(world.state.target_dir, "master")
    history = act_status.load_history(world.ops, world.state, "master")
    assert not isinstance(history, Unavailable)
    delivered = [e for e in history if isinstance(e, DeliveredRequest)]
    assert [e.request.request_id for e in delivered] == [key]
    assert delivered[0].head_sha == world.ops.pr_facts(SLUG, pr)["headRefOid"]
    stand.verdict = Ambiguous()
    with pytest.raises(RuntimeError, match="--repropose"):
        approve(world, "charter")
    _repropose(world, key)
    assert world.state.ops[key]["reason"].startswith("reproposed:")
    succ = al.successor_of(world.state, key)
    assert succ is not None and world.state.ops[succ]["predecessor"] == key


def test_open_candidate_is_closed_before_successor(world, stand):
    first = approve(world, "charter")
    key = first.request
    pr = world.state.ops[key]["candidate_pr"]
    _repropose(world, key)
    assert world.forge.prs[pr]["state"] == "CLOSED"
    assert world.state.ops[key]["status"] == al.STATUS_INVALIDATED


def test_interrupted_repropose_creates_exactly_one_successor(world, stand, monkeypatch):
    first = approve(world, "charter")
    key = first.request
    real = act_node._create_successor
    calls: list[int] = []

    def flaky(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("crashed after invalidation")
        return real(*args, **kwargs)

    monkeypatch.setattr(act_node, "_create_successor", flaky)
    with pytest.raises(RuntimeError, match="crashed"):
        _repropose(world, key)
    _repropose(world, key)
    _repropose(world, key)  # repeat advances same successor
    succs = [k for k, op in world.state.ops.items() if op.get("predecessor") == key]
    assert len(succs) == 1


def test_unknown_request_refused(world, stand):
    """b4 (`repropose`): key not in ledger — refusal, successor not created."""
    with pytest.raises(RuntimeError, match="not in ledger"):
        _repropose(world, "approve-9-9-9")


def test_two_successors_refused(world, stand):
    """b4 (`approval_ledger.successor_of`): two successors for one request — resolve manually."""
    first = approve(world, "charter")
    key = first.request
    for other in ("approve-8-8-1", "approve-8-8-2"):
        world.state.ops[other] = {**world.state.ops[key], "predecessor": key}
    with pytest.raises(RuntimeError, match="multiple successors"):
        al.successor_of(world.state, key)


def test_successor_refused_when_step_has_live_request(world, stand, monkeypatch):
    """b5/b6 (`approve_node._propose#successor_joins_live`): no request over `acceptance`, but
    its step has a live one (`design`) — successor not created and not joined to it."""
    from tests.test_act_node import _level_three

    _level_three(world, stand, monkeypatch)
    stand.mode = "review"
    first = approve(world, "design")
    with pytest.raises(RuntimeError, match="already exists — advance it"):
        an.approve_node(world.state, world.ops, "acceptance", predecessor="approve-9-9-9")
    assert world.state.ops[first.request]["nodes"] == ["design"]


def test_completed_request_refused(world, stand):
    first = approve(world, "charter")
    key = first.request
    stand.approve_head(world.state.ops[key]["candidate_pr"])
    approve(world, "charter")
    approve(world, "charter")
    assert world.state.ops[key]["status"] == al.STATUS_COMPLETED
    with pytest.raises(RuntimeError, match="--reopen"):
        _repropose(world, key)


def test_delivered_without_act_is_last_event_no_rollback() -> None:
    """R1/g1 approved, R2/g2 delivered without valid act with same bytes:
    node «not approved», R1 envelope rejected, next generation — 3."""
    from tests.test_act_status import H_REQ, Snapshot, delivered, envelope, statuses

    r1 = delivered("approve-1-0-1", "a" * 40, {"requirements": (H_REQ, 1)})
    r2 = delivered("approve-1-0-2", "b" * 40, {"requirements": (H_REQ, 2)})
    files = {"spec/10-requirements.md": "---\nspec_stage: requirements\nstatus: "
             "approval_pending\nversion: 2\n---\nbody\n",
             envelope_path("ws-7", "requirements"): envelope(r1, "requirements")}

    def decide(event: DeliveredRequest):
        return (Accepted("a" * 40, "df-reviewer", "11", "alice")
                if event is r1 else Rejected("d1_no_act"))

    st = statuses((r1, r2), Snapshot(files, {}), decide=decide)
    assert st.of("requirements") == "not_approved:act:d1_no_act"
    assert next_generation((r1, r2), "requirements") == 3
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --group governance pytest tests/test_act_repropose.py -v`
Expected: FAIL — `AttributeError: module 'governance.act_node' has no attribute 'repropose'`.

- [ ] **Step 3: Implement**

`governance/approval_ledger.py`:

```python
def successor_of(state: RunState, key: str) -> str | None:
    """Key of successor request (`predecessor == key`); `None` — none."""
    found = [request_key(*nums) for nums, op in requests(state)
             if op.get("predecessor") == key]
    if len(found) > 1:
        raise RuntimeError(f"request {key} has multiple successors {found} — resolve manually")
    return found[0] if found else None
```

`start_request(..., predecessor: str | None = None)` — in record `"predecessor": predecessor`
(only if given: `**({"predecessor": predecessor} if predecessor else {})`).

`governance/approve_node.py`: `approve_node(state, ops, node_id, *, legacy_bundle=None,
predecessor: str | None = None)` passes `predecessor` to `_propose(..., predecessor=...)`, which passes
to `al.start_request(..., predecessor=predecessor)` (when joining live step request
successor not created: `predecessor` with `joined is not None` — `RuntimeError` «live step request
already exists — advance it»); `propose_from_source(..., predecessor=None)` — same.

`governance/approve_node.py`, `_propose` — before joining live step request (new
Part B check; registry — `approve_node._propose#successor_joins_live`):

```python
    if predecessor is not None and joined is not None:  # first of join checks
        raise RuntimeError(
            f"live step request {al.request_key(*joined[0])} already exists — advance it, "
            f"successor {predecessor} not created"
        )
```

`governance/act_node.py`:

```python
def _create_successor(state: RunState, ops: Ops, key: str, op: Mapping) -> an.ApprovalOutcome:
    """New request over predecessor nodes; current pin taken by `creation`."""
    nodes = list(op["nodes"])
    if op.get("source_sha"):
        return an.propose_from_source(state, ops, nodes, op["source_sha"], predecessor=key)
    outcome = an.approve_node(state, ops, nodes[0], predecessor=key)
    for node in nodes[1:]:
        outcome = an.approve_node(state, ops, node)
    return outcome


def repropose(state: RunState, ops: Ops, key: str) -> an.ApprovalOutcome:
    """`--repropose <key>`: request successor; terminal record not rewritten."""
    op = state.ops.get(key)
    if op is None:
        raise RuntimeError(f"request {key} not in ledger")
    if op.get("status") == al.STATUS_COMPLETED:
        raise RuntimeError(
            f"request {key} completed — approval not reissued; to stop it — "
            "`--reopen <node>`"
        )
    successor = al.successor_of(state, key)
    if successor is not None:
        first = state.ops[successor]["nodes"][0]
        return an.approve_node(state, ops, first)
    reason = op.get("reason") or "request reissue (--repropose)"
    for pr in (op.get("candidate_pr"), op.get("finalize_pr")):
        # predecessor's open PR would block new candidate
        # (`_require_no_reopened_pr`) and remain mergeable
        if pr is not None:
            an._close_if_open(state, ops, pr, key, reason)
    if al.is_live(op):
        al.invalidate_request(state, key, "reproposed: standard request reissue")
    return _create_successor(state, ops, key, state.ops[key])
```

`governance/task_bridge.py` — argument alongside `--approve-node`:

```python
    parser.add_argument(
        "--repropose",
        default=None,
        metavar="REQUEST-KEY",
        help="reissue node approval request (approve-W-K-A) as new request with "
        "current pin: standard exit after policy_changed, ambiguous_event_order "
        "and unresolvable «fact not established»; prior record not rewritten",
    )
```

and branch (in mutually exclusive actions list — like `--approve-node`):

```python
    if args.repropose is not None:
        from governance import act_node

        try:
            outcome = act_node.repropose(state, ops, args.repropose)
        except RuntimeError as exc:
            print(f"task_bridge: {exc}")
            return 1
        print(outcome.message)
        return 0
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run --group governance pytest tests/test_act_repropose.py tests/test_act_node.py tests/test_governance_approve_node.py tests/test_governance_task_bridge.py -v`
Expected: PASS. Full set, ruff, pyrefly.

- [ ] **Step 5: Commit**

```bash
git add governance/act_node.py governance/approve_node.py governance/approval_ledger.py \
  governance/task_bridge.py tests/test_act_repropose.py
git commit -m "feat(act): --repropose — node request successor preserving predecessor evidence"
```

### Task 14: Node status — history, envelope, provenance, gate provider, DAG hash

Executed **before** Task 13 (revision order 31.10): Task 13 relies on `load_history`,
`Statuses`, `Deps` and `live_policy`/`mode_probe` from this task. Revision b1: B1-1, B1-2, B1-3, B1-5,
B1-6, B1-8, B1-9 — see «Review b1 fixes».

**Files:**
- Create: `governance/act_status.py`
- Modify: `governance/ops.py` (`Ops.first_parent_changes`, `Ops.snapshot_open/_reader/_close` +
  `RealOps`; `SnapshotRepo`, `SnapshotOps` — isolated base snapshot, d5)
- Modify: `governance/act_settings.py` (`config_home(env)` — Part A notes, p. 11)
- Modify: `governance/act_envelope.py` (`envelope_refusal`: "bytes" and "pins" reasons separately)
- Modify: `governance/node_approval.py` (`DEBT_REVIEW_V1`)
- Modify: `governance/approve_node.py` (`_legacy_outcome` + `LegacyHalt` extracted from
  `_reconcile_candidate` ~1787 — Step 3a; `read_dag_state` ~480, `_require_upstream_ready` ~939)
- Modify: `governance/runner.py` (`_step_gate` S4 ~3275, `_step_s8` ~4024 — mode and provider;
  saved green gate S4/S8 and `_next_wave` ~1300 — current admission, d1)
- Modify: `governance/task_bridge.py` (`_canonical_dag_hash` ~1138 — `approvals/` bytes as
  optimization; `_admission_refusal`/`_require_admission` — current admission before no-op §I5
  `deliver_superseded` and before each success on saved result; B-1, owner decision 01.11, d1)
- Modify: `tests/conftest.py` — isolation of act paths for tests outside `act_*` (moved here from
  Task 13: from this task old paths call `mode_probe`)
- Test: `tests/test_act_status.py`, `tests/test_act_legacy.py`, `tests/test_act_gate.py`;
  extend `tests/test_governance_runner.py` (S4 stop on unset mode) and
  `tests/test_governance_task_bridge.py` (DAG hash)

**Interfaces:**
- Consumes: Tasks 5, 5a, 8 (`parse_manifest`, `manifest_path`, `self_hash_v`, `envelope_refusal`,
  `generation_refusal` — before Task 13 Step 8, then `node_history`, `current_event`, `parse_envelope`, `parse_stop`, `envelope_path`,
  `stop_path`), 11, 11a, 12, 12a (`act_trust` with `product_mode`, `act_context.delivery_verdict`,
  `act_journal`, `act_identity`).
- Produces:
  `Ops.first_parent_changes(target_dir, ref) -> list[tuple[str, tuple[str, ...], tuple[tuple[str, str], ...]]] | None`;
  `act_settings.config_home(env) -> Path`;
  `act_status.load_history(ops, state, base_ref) -> History | Unavailable` — request = first-parent
  commit that **added** the manifest; approved commit head — from delivery PR facts
  (`pr_for_merge` + `pr_facts.headRefOid`; merge and squash — B1-9); editing/deleting history record
  after delivery → `Unavailable` (R-8, narrowed b1);
  `act_status.Deps(readers, binding, journal, creds, gh, now, sleep, settings)`,
  `act_status.real_deps(state, env=None) -> Deps`;
  `act_status.Decider(state, ops, deps, dag, *, trust=None, journal=None)` — `(DeliveredRequest)
  -> Outcome`; memory — by full request identity (B1-2); before steward verdict — identity and
  binding (`act_identity`: product/workstream/key, DAG node paths, same manifest bytes in
  approved head, upstream-pins = direct head inputs; otherwise `Rejected(REQUEST_BINDING)`, B1-1);
  `Decider.legacy(pr, contract: Callable[[], Outcome]) -> Outcome` — old delivery admission,
  before activation — result of `contract()` (B2-1);
  `act_status.LegacyProbe(state, ops, base_ref, decide_legacy, dag)` — provenance of old
  approval and FULL old contract (B1-3, B2-1, B3-1); refusal codes — constants
  `act_status.NO_EDIT … PINS` (one per check); `act_status.legacy_contract_refusal(candidate_text, base_text) -> str | None`,
  `act_status.candidate_identity(branch) -> tuple[str, str] | None`;
  `act_status.Statuses(*, dag, ws_id, history, node_path, text_of, blobs_of, decide, legacy)` —
  `of(node) -> str`, `is_review(node) -> bool`;
  `act_status.statuses_at_base(state, ops, dag, live, deps=None) -> Statuses`;
  `act_status.LivePolicy(mode, trust, journal, activation, policy)` (`mode` —
  `PRE_MIGRATION` | `merge` | `review`), `act_status.live_policy(state, deps) -> LivePolicy |
  Unavailable`, `act_status.mode_probe(state, deps=None)` — single entry point "product mode now";
  `act_status.gate_run(state, ops, dag, *, candidate, out, deps=None) -> tuple[str, str | None] | Unavailable`;
  `act_status.pr_for_merge(ops, slug, merge_commit) -> int | Unavailable`;
  `act_status.REQUEST_BINDING`; `node_approval.DEBT_REVIEW_V1 = "review_v1"`;
  `act_status.noop_refusal(state, ops, dag, nodes=None, deps=None) -> str | None` — single entry
  "current admission before success without full path" (B-1, d1), on fresh base snapshot
  `act_status.fresh_base(state, ops)` — context manager: `(SHA of product base branch
  repo_slug, snapshot-read Ops)` or `Unavailable`; snapshot deleted on exit (d2–d5);
  `statuses_at_base(..., *, ref=None)` — `ref` becomes sole snapshot for history,
  provenance, bytes and inputs;
  `Ops.snapshot_open(target_dir, repo_slug, branch) -> Fact[SnapshotRepo]` (temporary bare
  repo with `alternates` on product objects, fetch `https://github.com/<repo_slug>.git` in
  isolated environment, credential helper — `gh` runner profile),
  `Ops.snapshot_reader(repo) -> Ops`, `Ops.snapshot_close(repo)`;
  `task_bridge._admission_refusal(state, ops, legacy_bundle) -> str | None`,
  `task_bridge._require_admission(state, ops, legacy_bundle, done) -> None`.

**Product mode now** (§6.1, §10; revision b1, B1-5): `live_policy` — binding required
(none — `Unavailable`), mode — `act_trust.product_mode` by **history** of mode: no record
ever → `PRE_MIGRATION` (legacy era, old path); `merge` → old path; `review` → path
`review/v1`; deleting record after first, rollback `review → merge`, unread required history →
`Unavailable` — stop with reason, not legacy. All paths outside `act_*` (gates S4/S8, `read_dag_state`,
`_require_upstream_ready`, request creation, Task 13 common entry) query `mode_probe`. Consequence
of spec, not plan decision: on every machine where node path or runner executes, binding
`/etc/df/trust.toml` (H2 item 4) required — otherwise all these paths stop; order «H1–H2 before Part B»
already in «Order and dependencies» table. **Second deployment prerequisite** (review d5): for
a private product the runner's `gh` profile (`REVIEW_GH_CONFIG_DIR`, default
`~/.config/review`) is authenticated on github.com with product read access — base snapshot for
admission check is fetched via HTTPS through `gh auth git-credential`, not through `origin`/SSH clone;
without this every product admission check in `review` is a refusal (fail closed). Public product
is read anonymously. Snapshot git processes receive an empty snapshot `HOME`: `~/.netrc` and `~/.gitconfig`
of the real HOME do not participate (review d6). Residual risk D6-1 (fallback `gh` to shared keyring)
— in the revision section "owner decisions 01.11".

**Status rules** (§9.1 p. 0a–4) — only for product in `review`: node event — latest on
first-parent base (delivered request with manifest, stop record; supersede — later
request; event and records that did not become the event — single computation `act_envelope.node_history`
after Task 13 Step 8, p. 9 (B), owner decision 01.11; before it — `generation_refusal`). Event exists:
stop → request identity and binding +
its delivery verdict (`Decider`) → `envelope_refusal` by **snapshot** bytes → each direct upstream
`approved` (recursively); stopped upstream — `not_approved:upstream_stopped:<A>`. **No
event** (§9.1 (a) p. 3, B1-3): frontmatter without debt (`node_debt`) — mere prerequisite; approval
given only by `LegacyProbe`: last edit of node file in first-parent base — record of its current
signature; its PR — finalize of old request (branch form from SSOT) of **run workstream**; node —
among candidate files of that request and in its head `approval_pending`; candidate merged by this
account at that time; candidate delivery passes admission (`Decider.legacy`; before activation
`ACT_MODE[P]` — `OLD_READER`, and then verdict is **full old contract result**: byte
part `legacy_contract_refusal` (extracted bytes = base bytes, hash field equals them, signature pins
= extraction pins) and `approve_node._legacy_outcome` — same code that judges old path
(published snapshot, pinned `approval-policy-source/v1` from request record in run ledger,
its fingerprint, `authorized_signature` of merger per old allowlist); request record in
ledger absent, it concerns different candidate or did not export node — refusal (`legacy_no_ledger_record` etc.);
pin or policy unavailable — `unavailable`; after activation — `Rejected(admission)`;
revisions b2, b3: B2-1, B3-1). Chain mechanism — plan implementer
decision R-9 (rule — spec). Provider is responsible for snapshot that steward reads
(§12 p. 3): S4 — wave working-tree bytes, S8 and delivery gate — base.

**Canonical DAG hash and no-op §I5 — B-1, resolved by owner 01.11** (question to spec C-3). Owner's words
(01.11): «B-1 — local content hash is acceptable as optimization, but does not replace
approval check. Before successful no-op for review/v1 current admission is checked.»
Hybrid: (1) hash manifest includes blobs of **all** `approvals/` files of workstream — envelopes,
request manifests (`requests/`), stop records (variant (b), Step 5 listing): new generation,
stop, supersede change hash without forge reads; product without `approvals/` retains old value;
(2) equal hash for `review/v1` nodes does NOT give no-op on its own. Class is wider than hash (review d1):
**any successful early exit** — no-op §I5, step repeat on saved result (`completed`
S4/S8), wave transition on completed request, returning already-delivered PR, no-op proposal on
frontmatter — for product in `review` requires current admission. One point —
`act_status.noop_refusal(state, ops, dag, nodes)`: each named node with `review/v1` event —
`approved` by `statuses_at_base` (trusted context §9.1); mode unset, not `approved`,
`unavailable:` — reason, no success (fail closed); product not in `review` — old rules,
statuses not read. Full list of locations (site × what it bypasses × where check × test) — in
revision section «Owner decisions 01.11»; code — Step 5 (bridge, runner) and Task 13 (`_propose`).
Spec letter: §9.1 (a) item 4 requires that admission change not be hidden behind no-op, —
verified status asked before each success without full path. Cost — quota C-1: each
such product exit in `review` reads trusted context and forge facts for `review/v1` nodes
(like one delivery gate run).

- [ ] **Step 1: Write the failing tests**

`tests/test_act_status.py`:

```python
"""Node review/v1 status (§9.1; acceptance #17, 23, 25, 31; cascade, supersede; b1)."""

from __future__ import annotations

import os
import subprocess
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("steward")

from governance import act_context, act_status, bundle_inputs  # noqa: E402
from governance.act_decision import Accepted, Rejected  # noqa: E402
from governance.act_envelope import (  # noqa: E402
    DeliveredRequest,
    DeliveredStop,
    Envelope,
    StopRecord,
    envelope_path,
    parse_envelope,
    render_envelope,
    render_stop,
    stop_path,
)
from governance.act_projection import self_hash_v  # noqa: E402
from governance.act_request import (  # noqa: E402
    NodeEntry,
    NodeRequest,
    PolicyPin,
    manifest_path,
    render_manifest,
)
from governance.act_time import Ambiguous, Unavailable  # noqa: E402
from governance.facts import Fact, Outcome  # noqa: E402
from governance.ops import RealOps  # noqa: E402

WS = "ws-7"
SLUG = "owner/p"
DAG = (("10-requirements.md", ()), ("15-behaviour-spec.md", ("requirements",)))
FILES = {"requirements": "10-requirements.md", "behaviour-spec": "15-behaviour-spec.md"}
PIN = PolicyPin("owner/approval-policy", "main", "p" * 40, {"policy/modes.yaml": "0" * 64})


def node_text(name: str, body: str = "body", status: str = "approval_pending") -> str:
    return f"---\nspec_stage: {name}\nstatus: {status}\nversion: 2\n---\n{body}\n"


def request(rid: str, nodes: dict[str, tuple[str, int]], pins=None, *,
            path_of=None, product: str = SLUG, ws_id: str = WS) -> NodeRequest:
    path_of = path_of or (lambda n: f"spec/{FILES[n]}")
    entries = {n: NodeEntry(path_of(n), h, g) for n, (h, g) in nodes.items()}
    return NodeRequest(rid, ws_id, product, entries, pins or {n: {} for n in nodes}, PIN)


def envelope(event: DeliveredRequest, node: str, review_id: str = "11") -> str:
    req = event.request
    return render_envelope(Envelope(
        node=node, request_id=req.request_id, generation=req.nodes[node].generation,
        manifest_path=manifest_path(req.ws_id, req.request_id), head_sha=event.head_sha,
        self_hash=req.nodes[node].content_hash, upstream_pins=dict(req.upstream_pins[node]),
        merge_commit=event.merge_commit, review_id=review_id, policy=req.policy.as_record(),
    ))


class Snapshot:
    """Snapshot bytes: path → text; direct node inputs — dict."""

    def __init__(self, files: dict[str, str], blobs: dict[str, dict[str, str]]) -> None:
        self.files, self.blobs = files, blobs

    def text(self, path: str) -> str | None:
        return self.files.get(path)


def statuses(history, snap: Snapshot, decide=None, legacy=None) -> act_status.Statuses:
    return act_status.Statuses(
        dag=DAG, ws_id=WS, history=history,
        node_path=lambda n: f"spec/{FILES[n]}",
        text_of=snap.text, blobs_of=lambda n: snap.blobs.get(n, {}),
        decide=decide or (lambda event: Accepted("m" * 40, "df-reviewer", "11", "alice")),
        legacy=legacy or (lambda path, text: "approved"),
    )


REQ_TEXT = node_text("requirements")
BEH_TEXT = node_text("behaviour-spec")
H_REQ, H_BEH = self_hash_v(REQ_TEXT, "review/v1"), self_hash_v(BEH_TEXT, "review/v1")


def delivered(rid: str, merge: str, nodes: dict, pins=None) -> DeliveredRequest:
    return DeliveredRequest(merge, "h" * 40, request(rid, nodes, pins))


def both_approved() -> tuple[tuple, Snapshot]:
    r1 = delivered("approve-1-0-1", "a" * 40, {"requirements": (H_REQ, 1)})
    r2 = delivered("approve-2-1-1", "b" * 40, {"behaviour-spec": (H_BEH, 1)},
                   {"behaviour-spec": {"requirements": "blob-req"}})
    files = {"spec/10-requirements.md": REQ_TEXT, "spec/15-behaviour-spec.md": BEH_TEXT,
             envelope_path(WS, "requirements"): envelope(r1, "requirements"),
             envelope_path(WS, "behaviour-spec"): envelope(r2, "behaviour-spec")}
    snap = Snapshot(files, {"behaviour-spec": {"requirements": "blob-req"}})
    return (r1, r2), snap


def test_review_nodes_approved_from_envelopes() -> None:
    history, snap = both_approved()
    st = statuses(history, snap)
    assert (st.of("requirements"), st.of("behaviour-spec")) == ("approved", "approved")


def test_missing_envelope_not_approved_even_if_frontmatter_says_approved() -> None:
    """Acceptance #23: no fallback on frontmatter."""
    history, snap = both_approved()
    del snap.files[envelope_path(WS, "behaviour-spec")]
    snap.files["spec/15-behaviour-spec.md"] = node_text("behaviour-spec", status="approved")
    assert statuses(history, snap).of("behaviour-spec").startswith("not_approved:")


def test_envelope_of_other_node_substituted() -> None:
    """Acceptance #17."""
    history, snap = both_approved()
    snap.files[envelope_path(WS, "behaviour-spec")] = snap.files[envelope_path(WS, "requirements")]
    assert statuses(history, snap).of("behaviour-spec").startswith("not_approved:")


def test_previous_generation_envelope_with_same_bytes_refused() -> None:
    """Acceptance #31, supersede: second request with same content — needs its envelope."""
    (r1, r2), snap = both_approved()
    r3 = delivered("approve-3-1-1", "c" * 40, {"behaviour-spec": (H_BEH, 2)},
                   {"behaviour-spec": {"requirements": "blob-req"}})
    assert "envelope of different generation" in statuses((r1, r2, r3), snap).of("behaviour-spec")
    snap.files[envelope_path(WS, "behaviour-spec")] = envelope(r3, "behaviour-spec")
    assert statuses((r1, r2, r3), snap).of("behaviour-spec") == "approved"


def test_stop_makes_node_not_approved() -> None:
    """Acceptance #25: stop — explicit action, act not revoked retroactively."""
    (r1, r2), snap = both_approved()
    stop = DeliveredStop("d" * 40, StopRecord("behaviour-spec", 1, "reopened"))
    assert statuses((r1, r2, stop), snap).of("behaviour-spec") == "not_approved:stopped:g1"


def test_stopped_upstream_with_unchanged_bytes_blocks_downstream() -> None:
    (r1, r2), snap = both_approved()
    stop = DeliveredStop("d" * 40, StopRecord("requirements", 1, "reopened"))
    st = statuses((r1, r2, stop), snap)
    assert st.of("behaviour-spec") == "not_approved:upstream_stopped:requirements"


def test_cascade_by_pins_without_a_history_record() -> None:
    history, snap = both_approved()
    snap.blobs["behaviour-spec"] = {"requirements": "blob-req-v2"}
    assert statuses(history, snap).of("behaviour-spec") == (
        "not_approved:node behaviour-spec: upstream-pins changed after approval")


@pytest.mark.parametrize("verdict", [Unavailable("http: 502"), Ambiguous()])
def test_undecided_delivery_is_unavailable(verdict) -> None:
    history, snap = both_approved()
    st = statuses(history, snap, decide=lambda event: verdict)
    assert st.of("requirements").startswith("unavailable:")


def test_rejected_delivery_not_approved() -> None:
    history, snap = both_approved()
    st = statuses(history, snap, decide=lambda event: Rejected("d1_no_act"))
    assert st.of("requirements") == "not_approved:act:d1_no_act"


def test_history_unavailable_is_unavailable() -> None:
    _, snap = both_approved()
    assert statuses(Unavailable("git"), snap).of("requirements").startswith("unavailable:")


def test_legacy_node_needs_provenance_not_frontmatter() -> None:
    """B1-3 (§9.1 (a) item 3): node without review/v1 event with honest frontmatter
    approved ONLY if provenance+admission of old act established."""
    r2 = delivered("approve-2-1-1", "b" * 40, {"behaviour-spec": (H_BEH, 1)},
                   {"behaviour-spec": {"requirements": "blob-req"}})
    legacy = node_text("requirements", status="approved").replace(
        "version: 2\n", "version: 2\napproved_by: bob\napproved_at: '2026-01-01T00:00:00Z'\n"
        f"approved_content_hash: {H_REQ}\n")
    files = {"spec/10-requirements.md": legacy, "spec/15-behaviour-spec.md": BEH_TEXT,
             envelope_path(WS, "behaviour-spec"): envelope(r2, "behaviour-spec")}
    snap = Snapshot(files, {"behaviour-spec": {"requirements": "blob-req"}})
    refused = statuses((r2,), snap, legacy=lambda path, text: "not_approved:legacy_admission:x")
    assert refused.of("requirements") == "not_approved:legacy_admission:x"
    assert refused.of("behaviour-spec") == "not_approved:upstream:requirements"
    proven = statuses((r2,), snap, legacy=lambda path, text: "approved")
    assert (proven.of("requirements"), proven.of("behaviour-spec")) == ("approved", "approved")
    # `is_review` — same distinction for paths outside provider (approve_node)
    assert (proven.is_review("requirements"), proven.is_review("behaviour-spec")) == (False, True)


def test_legacy_probe_not_called_for_debt_node() -> None:
    _, snap = both_approved()
    snap.files["spec/10-requirements.md"] = node_text("requirements", status="draft")
    st = statuses((), snap, legacy=lambda path, text: pytest.fail("provenance"))
    assert st.of("requirements") == "not_approved:debt_status"


ENVELOPE_SUBSTITUTES = {
    "node": "behaviour-spec",
    "request_id": "approve-9-9-9",
    "generation": 7,
    "manifest_path": "workstreams/ws-8/approvals/requests/approve-1-0-1.yaml",
    "head_sha": "e" * 40,
    "self_hash": "sha256:" + "0" * 64,
    "upstream_pins": {"charter": "f" * 40},
    "merge_commit": "f" * 40,
    "review_id": "99",
}


@pytest.mark.parametrize("field", [*sorted(ENVELOPE_SUBSTITUTES), "policy"])
def test_envelope_component_substituted_not_approved(field: str) -> None:
    """B2-3: substituting ANY envelope component with rest correct — not approved
    (entry `Statuses.of` → `_envelope`)."""
    history, snap = both_approved()
    path = envelope_path(WS, "requirements")
    env = parse_envelope(snap.files[path])
    value = (ENVELOPE_SUBSTITUTES[field] if field != "policy" else
             {k: ("z" * 40 if isinstance(v, str) else v) for k, v in env.policy.items()})
    snap.files[path] = render_envelope(replace(env, **{field: value}))
    reason = ("substituted" if field == "node" else "of different generation"
              if field in ("generation", "request_id") else "does not match manifest")
    got = statuses(history, snap).of("requirements")
    assert got.startswith("not_approved:") and reason in got  # reason of THIS check (b3)


def test_envelope_of_other_workstream_not_used() -> None:
    """B2-3: node envelope only in approvals/ of another workstream — not approved."""
    history, snap = both_approved()
    snap.files[envelope_path("ws-8", "requirements")] = snap.files.pop(
        envelope_path(WS, "requirements"))
    assert "no envelope" in statuses(history, snap).of("requirements")


@pytest.mark.parametrize("order", [("requirements", "behaviour-spec"),
                                   ("behaviour-spec", "requirements")],
                         ids=["approved_first", "refused_first"])
def test_statuses_memo_is_per_node(order) -> None:
    """B2-3: `Statuses.of` memory — per node: verdict of one not given to another."""
    history, snap = both_approved()
    del snap.files[envelope_path(WS, "behaviour-spec")]
    st = statuses(history, snap)
    got = {node: st.of(node) for node in order}
    assert got["requirements"] == "approved"
    assert "no envelope" in got["behaviour-spec"]


def test_provider_twin_changed_candidate_bytes_not_approved() -> None:
    """§12 item 3 steward: same answer with changed candidate bytes — not approved."""
    history, snap = both_approved()
    snap.files["spec/15-behaviour-spec.md"] = node_text("behaviour-spec", body="other")
    assert statuses(history, snap).of("behaviour-spec") == (
        "not_approved:node behaviour-spec: node bytes changed after approval")


# --- historical Decider: identity and binding (B1-1, B1-2) ---------------------


class _DecideOps:
    """Ops for Decider: manifest in merge-commit and in head, commit PR."""

    def __init__(self, delivered: dict[str, str], head: dict[str, str | None]) -> None:
        self.delivered, self.head = delivered, head

    def show_file(self, target, ref, path):
        return self.delivered.get(path) if ref == "m" * 40 else None

    def repo_file_fact(self, slug, sha, path):
        text = self.head.get(path)
        return Fact(Outcome.FOUND, text, "ok") if text else Fact(Outcome.ABSENT, None, "absent")

    def prs_containing_commit(self, slug, sha):
        return [{"number": 7, "state": "MERGED", "mergeCommit": sha}]


def _decider(monkeypatch, ops, *, blobs=None, delivered_by: str = "m" * 40,
             seen: list | None = None) -> act_status.Decider:
    state = SimpleNamespace(repo_slug=SLUG, ws_id=WS, target_dir="/t", bundle_dir="spec",
                            run_id="r", base_ref="master")
    monkeypatch.setattr(bundle_inputs, "direct_blobs",
                        lambda state, ops, dag, node, ref: Fact(Outcome.FOUND, blobs or {}, "ok"))

    def verdict(*a, **k):
        if seen is not None:
            seen.append(k)
        return (Accepted("m" * 40, "df-reviewer", "11", "alice"),
                SimpleNamespace(merge_commit=delivered_by))

    monkeypatch.setattr(act_context, "delivery_verdict", verdict)
    deps = act_status.Deps(readers=None, binding=object(), journal=None, creds=(), gh=None,
                           now=None, sleep=None, settings=None)
    return act_status.Decider(state, ops, deps, DAG, trust=object(), journal=None)


def _event(req: NodeRequest) -> DeliveredRequest:
    return DeliveredRequest("m" * 40, "h" * 40, req)


def test_decider_accepts_bound_manifest(monkeypatch) -> None:
    req = request("approve-1-0-1", {"requirements": (H_REQ, 1)})
    text = render_manifest(req)
    path = manifest_path(WS, req.request_id)
    got = _decider(monkeypatch, _DecideOps({path: text}, {path: text}))(_event(req))
    assert isinstance(got, Accepted)


@pytest.mark.parametrize("case", ["absent_in_head", "changed_in_head", "foreign_path",
                                  "foreign_product", "foreign_ws", "head_other_request",
                                  "pins_changed"])
def test_decider_refuses_unbound_manifest(monkeypatch, case: str) -> None:
    """B1-1/B2-3: manifest only in merge-commit / different in head / node path not in DAG /
    foreign product / foreign workstream / head has manifest of another request / upstream-pins ≠
    direct inputs of head — established refusal via historical Decider."""
    kw = {"foreign_path": {"path_of": lambda n: "elsewhere/x.md"},
          "foreign_product": {"product": "owner/other"},
          "foreign_ws": {"ws_id": "ws-8"}}.get(case, {})
    reason = {"absent_in_head": "not in approved head",
              "changed_in_head": "≠ approved head manifest",
              "foreign_path": "manifest: node path", "foreign_product": "manifest: product",
              "foreign_ws": "manifest: ws_id",
              "head_other_request": "≠ approved head manifest",
              "pins_changed": "upstream-pins"}[case]
    req = request("approve-1-0-1", {"requirements": (H_REQ, 1)}, **kw)
    text = render_manifest(req)
    path = manifest_path(WS, req.request_id)
    other = render_manifest(request("approve-1-0-2", {"requirements": (H_REQ, 1)}))
    head = {"absent_in_head": {path: None}, "changed_in_head": {path: text + "# x\n"},
            "head_other_request": {path: other}}.get(case, {path: text})
    blobs = {"charter": "f" * 40} if case == "pins_changed" else None
    got = _decider(monkeypatch, _DecideOps({path: text}, head), blobs=blobs)(_event(req))
    assert isinstance(got, Rejected) and got.code == act_status.REQUEST_BINDING
    assert reason in got.detail  # reason of THIS check (b4)


def test_decider_judges_review_on_event_head(monkeypatch) -> None:
    """B2-3: review judged on delivered event head, not on anything else."""
    req = request("approve-1-0-1", {"requirements": (H_REQ, 1)})
    text, path = render_manifest(req), manifest_path(WS, req.request_id)
    seen: list = []
    _decider(monkeypatch, _DecideOps({path: text}, {path: text}), seen=seen)(_event(req))
    assert seen[0]["head_sha"] == "h" * 40 and seen[0]["request"] == req


def test_decider_delivery_of_other_merge_commit_unavailable(monkeypatch) -> None:
    """B2-3: PR delivered different merge-commit than history event — not Accepted."""
    req = request("approve-1-0-1", {"requirements": (H_REQ, 1)})
    text, path = render_manifest(req), manifest_path(WS, req.request_id)
    got = _decider(monkeypatch, _DecideOps({path: text}, {path: text}),
                   delivered_by="n" * 40)(_event(req))
    assert isinstance(got, Unavailable) and f"delivered {'n' * 40}" in got.reason


def test_decider_without_binding_trust_unavailable() -> None:
    """b5 (`Decider.trust`): no binding — trust not loaded, `Unavailable` with reason."""
    state = SimpleNamespace(repo_slug=SLUG, ws_id=WS, target_dir="/t", bundle_dir="spec")
    deps = act_status.Deps(readers=None, binding=None, journal=None, creds=(), gh=None,
                           now=None, sleep=None, settings=None)
    got = act_status.Decider(state, object(), deps, DAG).trust()
    assert isinstance(got, Unavailable)
    assert got.reason == "no trust root binding (§6.1 item 1)"


def test_decider_head_bytes_unreadable_unavailable(monkeypatch) -> None:
    """b4: node bytes in approved head unreadable — projection hash not computed."""
    req = request("approve-1-0-1", {"requirements": (H_REQ, 1)})
    decider = _decider(monkeypatch, _DecideOps({}, {}))
    got = decider._head_hashes(_event(req))
    assert isinstance(got, Unavailable) and got.reason == f"spec/10-requirements.md in {'h' * 12} unreadable"


def test_blobs_reader_unavailable_names_node(monkeypatch) -> None:
    """b4: direct node inputs not read — reason names node."""
    monkeypatch.setattr(bundle_inputs, "direct_blobs", lambda *a: Fact(
        Outcome.UNAVAILABLE, None, "object unavailable"))
    got = act_status._blobs(SimpleNamespace(), object(), DAG, "master")("requirements")
    assert isinstance(got, Unavailable)
    assert got.reason == "direct inputs requirements: object unavailable"


def test_decider_memo_key_carries_full_identity(monkeypatch) -> None:
    """B2-3: memory key — product, workstream, request and merge-commit; different merge-commit
    of same request is judged anew."""
    req = request("approve-1-0-1", {"requirements": (H_REQ, 1)})
    text, path = render_manifest(req), manifest_path(WS, req.request_id)
    seen: list = []
    ops = _DecideOps({path: text}, {path: text})
    ops.show_file = lambda target, ref, p: text  # manifest delivered by both commits
    decider = _decider(monkeypatch, ops, seen=seen)
    decider(_event(req))
    decider(DeliveredRequest("n" * 40, "h" * 40, req))
    assert set(decider._memo) == {(SLUG, WS, "approve-1-0-1", "m" * 40),
                                  (SLUG, WS, "approve-1-0-1", "n" * 40)}
    assert len(seen) == 2


@pytest.mark.parametrize("order", [(0, 1), (1, 0)], ids=["good_first", "bad_first"])
def test_decider_memo_is_per_request_not_per_commit(monkeypatch, order) -> None:
    """B1-2: два манифеста одного merge-коммита — вердикт каждого свой."""
    good = request("approve-1-0-1", {"requirements": (H_REQ, 1)})
    bad = request("approve-1-0-2", {"requirements": (H_REQ, 2)},
                  path_of=lambda n: "elsewhere/x.md")
    texts = {manifest_path(WS, r.request_id): render_manifest(r) for r in (good, bad)}
    decider = _decider(monkeypatch, _DecideOps(texts, texts))
    events = [_event(good), _event(bad)]
    got = {events[i].request.request_id: decider(events[i]) for i in order}
    assert isinstance(got["approve-1-0-1"], Accepted)
    assert isinstance(got["approve-1-0-2"], Rejected)
    assert got["approve-1-0-2"].code == act_status.REQUEST_BINDING


# --- base history (merge and squash, B1-9) — real git ----------------------------


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


class GitOps(RealOps):
    """Настоящий git + форджа стенда: PR по merge-коммиту и его голова."""

    def __init__(self, prs: dict[str, tuple[int, str]]) -> None:
        self.prs = prs  # merge-коммит → (номер PR, голова)

    def prs_containing_commit(self, slug, sha):
        hit = self.prs.get(sha)
        return [] if hit is None else [{"number": hit[0], "state": "MERGED", "mergeCommit": sha}]

    def pr_facts(self, slug, pr):
        head = next(h for n, h in self.prs.values() if n == pr)
        return {"headRefOid": head}


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    r = tmp_path / "p"
    subprocess.run(["git", "init", "-q", "-b", "master", str(r)], check=True)
    _git(r, "config", "user.email", "t@e.st")
    _git(r, "config", "user.name", "t")
    (r / "README.md").write_text("x\n")
    _git(r, "add", "-A")
    _git(r, "commit", "-qm", "init")
    return r


def _state(repo: Path) -> SimpleNamespace:
    return SimpleNamespace(repo_slug=SLUG, ws_id=WS, target_dir=str(repo))


def _branch(repo: Path, branch: str, files: dict[str, str]) -> str:
    _git(repo, "switch", "-qc", branch)
    for path, text in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", branch)
    head = _git(repo, "rev-parse", "HEAD")
    _git(repo, "switch", "-q", "master")
    return head


def _merge(repo: Path, branch: str) -> str:
    _git(repo, "merge", "-q", "--no-ff", branch, "-m", f"Merge {branch}")
    return _git(repo, "rev-parse", "HEAD")


def _squash(repo: Path, branch: str) -> str:
    _git(repo, "merge", "-q", "--squash", branch)
    _git(repo, "commit", "-qm", f"{branch} (squash)")
    return _git(repo, "rev-parse", "HEAD")


def test_history_from_first_parent(repo: Path) -> None:
    req = request("approve-1-0-1", {"requirements": (H_REQ, 1)})
    head = _branch(repo, "cand", {manifest_path(WS, req.request_id): render_manifest(req)})
    m1 = _merge(repo, "cand")
    _branch(repo, "final", {envelope_path(WS, "requirements"): "ignored: true\n"})
    _merge(repo, "final")
    stop = StopRecord("requirements", 1, "r")
    _branch(repo, "stop", {stop_path(WS, "requirements", 1): render_stop(stop)})
    m3 = _merge(repo, "stop")
    got = act_status.load_history(GitOps({m1: (7, head)}), _state(repo), "master")
    assert got == (DeliveredRequest(m1, head, req), DeliveredStop(m3, stop))


def test_history_supports_squash_delivery(repo: Path) -> None:
    """B1-9: голова одобренного коммита — из фактов PR, второй родитель не нужен."""
    req = request("approve-1-0-1", {"requirements": (H_REQ, 1)})
    head = _branch(repo, "cand", {manifest_path(WS, req.request_id): render_manifest(req)})
    sq = _squash(repo, "cand")
    got = act_status.load_history(GitOps({sq: (7, head)}), _state(repo), "master")
    assert got == (DeliveredRequest(sq, head, req),)


@pytest.mark.parametrize("pull_ref", [True, False])
def test_history_fetches_squash_head_absent_locally(tmp_path: Path, pull_ref: bool) -> None:
    """B2-4: squash-голова есть только в `refs/pull/N/head` форджи — в клоне её нет;
    читатель догружает её; без такого ref — `Unavailable`, а не «голова есть»."""
    origin = tmp_path / "origin"
    subprocess.run(["git", "init", "-q", "-b", "master", str(origin)], check=True)
    _git(origin, "config", "user.email", "t@e.st")
    _git(origin, "config", "user.name", "t")
    (origin / "README.md").write_text("x\n")
    _git(origin, "add", "-A")
    _git(origin, "commit", "-qm", "init")
    req = request("approve-1-0-1", {"requirements": (H_REQ, 1)})
    head = _branch(origin, "cand", {manifest_path(WS, req.request_id): render_manifest(req)})
    sq = _squash(origin, "cand")
    if pull_ref:
        _git(origin, "update-ref", "refs/pull/7/head", head)
    _git(origin, "branch", "-D", "cand")
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", "--no-local", f"file://{origin}", str(clone)],
                   check=True)
    absent = subprocess.run(["git", "-C", str(clone), "cat-file", "-e", f"{head}^{{commit}}"],
                            check=False)
    assert absent.returncode != 0  # головы в клоне действительно нет
    got = act_status.load_history(GitOps({sq: (7, head)}), _state(clone), "master")
    if pull_ref:
        assert got == (DeliveredRequest(sq, head, req),)
        _git(clone, "cat-file", "-e", f"{head}^{{commit}}")
    else:
        assert isinstance(got, Unavailable) and "не догружена" in got.reason


def test_history_manifest_commit_without_pr_unavailable(repo: Path) -> None:
    req = request("approve-1-0-1", {"requirements": (H_REQ, 1)})
    _branch(repo, "cand", {manifest_path(WS, req.request_id): render_manifest(req)})
    _squash(repo, "cand")
    got = act_status.load_history(GitOps({}), _state(repo), "master")
    assert isinstance(got, Unavailable) and "нужен ровно один" in got.reason


def test_manifest_edited_after_delivery_unavailable(repo: Path) -> None:
    req = request("approve-1-0-1", {"requirements": (H_REQ, 1)})
    path = manifest_path(WS, req.request_id)
    head = _branch(repo, "cand", {path: render_manifest(req)})
    m1 = _merge(repo, "cand")
    (repo / path).write_text(render_manifest(req) + "# x\n")
    _git(repo, "commit", "-qam", "edit")
    got = act_status.load_history(GitOps({m1: (7, head)}), _state(repo), "master")
    assert isinstance(got, Unavailable) and "запись истории изменена после доставки" in got.reason


@pytest.mark.parametrize("component", ["request_id", "ws_id"])
def test_history_manifest_off_its_path_unavailable(repo: Path, component: str) -> None:
    """B2-3: манифест лежит по пути другой заявки / манифест чужого воркстрима в
    approvals/ этого — событие не принимается (вход `_event`)."""
    req = request("approve-1-0-1", {"requirements": (H_REQ, 1)},
                  ws_id="ws-8" if component == "ws_id" else WS)
    path = manifest_path(WS, "approve-1-0-2" if component == "request_id" else "approve-1-0-1")
    head = _branch(repo, "cand", {path: render_manifest(req)})
    m1 = _merge(repo, "cand")
    got = act_status.load_history(GitOps({m1: (7, head)}), _state(repo), "master")
    assert isinstance(got, Unavailable) and "манифест лежит не по своему пути" in got.reason


@pytest.mark.parametrize("component", ["node", "generation"])
def test_history_stop_off_its_path_unavailable(repo: Path, component: str) -> None:
    """B2-3: запись остановки не по пути своего узла/поколения — не остановка."""
    stop = StopRecord("requirements", 1, "r")
    path = (stop_path(WS, "behaviour-spec", 1) if component == "node"
            else stop_path(WS, "requirements", 2))
    _branch(repo, "stop", {path: render_stop(stop)})
    _merge(repo, "stop")
    got = act_status.load_history(GitOps({}), _state(repo), "master")
    assert isinstance(got, Unavailable) and "остановка лежит не по своему пути" in got.reason


def test_history_stop_edited_after_delivery_unavailable(repo: Path) -> None:
    stop = StopRecord("requirements", 1, "r")
    path = stop_path(WS, "requirements", 1)
    _branch(repo, "stop", {path: render_stop(stop)})
    _merge(repo, "stop")
    (repo / path).write_text(render_stop(StopRecord("requirements", 1, "другая")))
    _git(repo, "commit", "-qam", "edit stop")
    got = act_status.load_history(GitOps({}), _state(repo), "master")
    assert isinstance(got, Unavailable) and "запись истории изменена после доставки" in got.reason


def test_history_unreadable_base_unavailable() -> None:
    """b4: first-parent базы не прочитан — история `Unavailable`, не пустая."""
    class _Ops:
        def first_parent_changes(self, target_dir, ref):
            return None

    got = act_status.load_history(_Ops(), SimpleNamespace(target_dir="/t", ws_id=WS), "master")
    assert isinstance(got, Unavailable) and got.reason == "история master: first-parent не прочитан"


def test_history_stop_of_other_workstream_ignored(repo: Path) -> None:
    """B2-3: остановка в approvals/ другого воркстрима — не событие этого."""
    stop = StopRecord("requirements", 1, "r")
    _branch(repo, "stop", {stop_path("ws-8", "requirements", 1): render_stop(stop)})
    _merge(repo, "stop")
    assert act_status.load_history(GitOps({}), _state(repo), "master") == ()


def test_first_parent_unreadable_is_none(tmp_path: Path) -> None:
    """b4: `git log` не прочитан (не репозиторий) — `None`, а не пустая история."""
    assert RealOps().first_parent_changes(str(tmp_path), "master") is None


def test_pr_for_merge_needs_exactly_one() -> None:
    class _Ops:
        def __init__(self, prs):
            self.prs = prs

        def prs_containing_commit(self, slug, sha):
            return self.prs

    m = "m" * 40
    assert act_status.pr_for_merge(_Ops([{"number": 7, "state": "MERGED", "mergeCommit": m}]),
                                   "o/p", m) == 7
    got = act_status.pr_for_merge(_Ops([]), "o/p", m)
    assert isinstance(got, Unavailable) and "нужен ровно один" in got.reason


def test_config_home_resolution() -> None:
    """Заметки части A, п. 11: то же правило, что заявлено discovery (M2)."""
    from governance.act_settings import config_home

    assert config_home({"XDG_CONFIG_HOME": "/cfg"}) == Path("/cfg")
    assert config_home({"XDG_CONFIG_HOME": "relative"}) == Path.home() / ".config"
    assert config_home({}) == Path.home() / ".config"


class ProductOps(GitOps):
    """Git и форджа стенда; источник снимка базы — локальный репозиторий продукта.
    Единственный путь к локальному источнику — переопределение `_snapshot_url` в тесте."""

    def __init__(self, prs, product: Path) -> None:
        super().__init__(prs)
        self.product = product

    def _snapshot_url(self, repo_slug: str) -> str:
        return str(self.product)


def remote_stop_world(tmp_path: Path, node: str = "requirements",
                      fname: str = "10-requirements.md") -> tuple[Path, Path, ProductOps]:
    """d3–d4: репозиторий продукта с доставленной заявкой `review/v1` узла и его конвертом;
    локальный клон снят ДO того, как в продукт доставлена остановка (база клона устарела).
    Возвращает (продукт, клон, ops с форджей стенда и источником снимка — продуктом)."""
    origin = tmp_path / "owner" / "p"
    origin.parent.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "master", str(origin)], check=True)
    _git(origin, "config", "user.email", "t@e.st")
    _git(origin, "config", "user.name", "t")
    (origin / "README.md").write_text("x\n")
    _git(origin, "add", "-A")
    _git(origin, "commit", "-qm", "init")
    text = node_text(node)
    req = request("approve-1-0-1", {node: (self_hash_v(text, "review/v1"), 1)},
                  path_of=lambda n: f"spec/{fname}")
    head = _branch(origin, "cand", {f"spec/{fname}": text,
                                    manifest_path(WS, req.request_id): render_manifest(req)})
    merge = _merge(origin, "cand")
    _branch(origin, "final", {envelope_path(WS, node): envelope(DeliveredRequest(merge, head, req),
                                                                node)})
    _merge(origin, "final")
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", str(origin), str(clone)], check=True)
    _branch(origin, "stop", {stop_path(WS, node, 1): render_stop(StopRecord(node, 1, "переоткрыт"))})
    _merge(origin, "stop")
    return origin, clone, ProductOps({merge: (11, head)}, origin)


def review_live(monkeypatch) -> None:
    """Продукт в `review`; доверенный вердикт доставки — «принят» (стенд без форджи).
    `statuses_at_base` и чтения git — настоящие."""
    live = SimpleNamespace(mode="review", trust=None, journal=None)
    monkeypatch.setattr(act_status, "mode_probe", lambda state, deps=None: live)
    monkeypatch.setattr(act_status, "real_deps", lambda state, env=None: None)
    monkeypatch.setattr(act_status.Decider, "__call__",
                        lambda self, event: Accepted("m" * 40, "df-reviewer", "11", "alice"))


def clone_state(clone: Path, **over) -> SimpleNamespace:
    fields = {"repo_slug": SLUG, "ws_id": WS, "target_dir": str(clone), "bundle_dir": "spec",
              "base_ref": "master", "brief": None}
    return SimpleNamespace(**{**fields, **over})


def _refs(repo: Path) -> str:
    return _git(repo, "for-each-ref", "--format=%(refname) %(objectname)")


STOPPED = "узел requirements: not_approved:stopped:g1"


def test_noop_refusal_reads_fresh_product_base(tmp_path: Path, monkeypatch) -> None:
    """d3 (D3-1): локальная база клона устарела — по ней узел «approved»; проверка допуска
    берёт свежий снимок продукта и видит остановку, без подмены `statuses_at_base`."""
    _origin, clone, ops = remote_stop_world(tmp_path)
    review_live(monkeypatch)
    state = clone_state(clone)
    stale = act_status.statuses_at_base(state, ops, DAG, act_status.mode_probe(state), None)
    assert stale.of("requirements") == "approved"
    assert act_status.noop_refusal(state, ops, DAG, ["requirements"]) == STOPPED


def test_snapshot_leaves_product_repo_untouched(tmp_path: Path, monkeypatch) -> None:
    """d4–d5: снимок — во временном репозитории: ref'ы клона (в т. ч. `local-keep` из
    mapping `remote.origin.fetch`), его `config` и `FETCH_HEAD` не тронуты; снимок свежий."""
    _origin, clone, ops = remote_stop_world(tmp_path)
    _git(clone, "branch", "local-keep")
    _git(clone, "config", "remote.origin.fetch", "+refs/heads/master:refs/heads/local-keep")
    config = clone / ".git" / "config"
    refs_before, config_before = _refs(clone), config.read_text()
    review_live(monkeypatch)
    assert act_status.noop_refusal(clone_state(clone), ops, DAG, ["requirements"]) == STOPPED
    assert _refs(clone) == refs_before
    assert config.read_text() == config_before
    fetch_head = clone / ".git" / "FETCH_HEAD"
    assert fetch_head.exists() is False


def test_snapshot_ignores_origin_of_the_clone(tmp_path: Path, monkeypatch) -> None:
    """d4 (D3-3): `origin` клона не читается — отстающая копия с совпадающим суффиксом пути
    (`…/stale/owner/p`) свежести не подменяет; снимок — из источника продукта."""
    _origin, clone, ops = remote_stop_world(tmp_path)
    stale = tmp_path / "stale" / "owner" / "p"
    subprocess.run(["git", "clone", "-q", "--bare", str(clone), str(stale)], check=True)
    _git(clone, "remote", "set-url", "origin", str(stale))
    review_live(monkeypatch)
    assert act_status.noop_refusal(clone_state(clone), ops, DAG, ["requirements"]) == STOPPED


def test_injected_git_config_and_env_have_no_effect(tmp_path: Path, monkeypatch) -> None:
    """d5 (TOCTOU D3-3): `url.*.insteadOf` на отстающую копию — в config клона, в
    глобальном (`GIT_CONFIG_GLOBAL`), через `GIT_CONFIG_COUNT/KEY/VALUE`, и в config клона
    МЕЖДУ созданием снимка и fetch; унаследованный `GIT_DIR` — ничего не меняет: снимок
    свежий, источник — продукт."""
    from governance import ops as ops_mod

    origin, clone, ops = remote_stop_world(tmp_path)
    stale = tmp_path / "stale" / "owner" / "p"
    subprocess.run(["git", "clone", "-q", "--bare", str(clone), str(stale)], check=True)
    rule = (f"url.{stale}.insteadOf", str(origin))
    _git(clone, "config", *rule)
    glob = tmp_path / "global.gitconfig"
    glob.write_text(f'[url "{stale}"]\n\tinsteadOf = {origin}\n')
    for key, value in {"GIT_CONFIG_GLOBAL": str(glob), "GIT_CONFIG_COUNT": "1",
                       "GIT_CONFIG_KEY_0": rule[0], "GIT_CONFIG_VALUE_0": rule[1],
                       "GIT_DIR": str(stale)}.items():
        monkeypatch.setenv(key, value)
    real_run = subprocess.run

    def run(cmd, **kw):
        done = real_run(cmd, **kw)
        if "init" in cmd:  # между созданием снимка и fetch
            real_run(["git", "-C", str(clone), "config", "--add", *rule],
                     env={"PATH": os.environ["PATH"]}, check=True)
        return done

    monkeypatch.setattr(ops_mod.subprocess, "run", run)
    review_live(monkeypatch)
    assert act_status.noop_refusal(clone_state(clone), ops, DAG, ["requirements"]) == STOPPED


def test_production_snapshot_command_is_isolated(tmp_path: Path, monkeypatch) -> None:
    """d4–d5: боевой источник — только `https://github.com/<repo_slug>.git`; `origin` не
    спрашивается; fetch — во временном репозитории, credential helper сброшен и задан
    явно (`gh` профиля runner'а), окружение — из allowlist без `GIT_*` извне, запросов нет."""
    from governance import ops as ops_mod

    _origin, clone, _ops = remote_stop_world(tmp_path)
    profile = tmp_path / "review-profile"
    monkeypatch.setenv("REVIEW_GH_CONFIG_DIR", str(profile))
    monkeypatch.setenv("GIT_DIR", "/elsewhere")
    calls: list[tuple[list[str], dict]] = []
    real_run = subprocess.run

    def run(cmd, **kw):
        calls.append((cmd, kw.get("env") or {}))
        if "fetch" in cmd:
            return subprocess.CompletedProcess(cmd, 128, "", "")
        return real_run(cmd, **kw)

    monkeypatch.setattr(ops_mod.subprocess, "run", run)
    got = RealOps().snapshot_open(str(clone), "owner/p", "master")
    cmd, env = next((c, e) for c, e in calls if "fetch" in c)
    assert cmd[cmd.index("--refmap=") + 1] == "https://github.com/owner/p.git"
    assert cmd[2:6] == ["-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential"]
    isolation = tuple(env.get(k) for k in ("GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL",
                                            "GIT_TERMINAL_PROMPT", "GH_CONFIG_DIR"))
    assert isolation == ("1", os.devnull, "0", str(profile))
    assert [k for k in env if k.startswith("GIT_") and k not in ISOLATION] == []
    assert not any("origin" in c for c, _e in calls)
    assert got.detail == "fetch owner/p master: код 128"


ISOLATION = {"GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL", "GIT_TERMINAL_PROMPT", "GIT_ASKPASS"}


@pytest.mark.parametrize("slug", ["file:///tmp/stale/owner/p", "/tmp/stale/owner/p",
                                  "../owner/p", "owner/p/extra", "-uowner/p", "owner/.."],
                         ids=["file_url", "local_path", "dotdot", "extra", "dash", "dot_repo"])
def test_snapshot_rejects_non_slug_source(tmp_path: Path, monkeypatch, slug: str) -> None:
    """d4: в источник снимка не попадает ни локальный путь, ни `file://`, ни что-либо,
    кроме `owner/repo`; git не запускается."""
    from governance import ops as ops_mod

    monkeypatch.setattr(ops_mod.subprocess, "run", lambda *a, **k: pytest.fail("git"))
    got = RealOps().snapshot_open(str(tmp_path), slug, "master")
    assert got.detail == f"repo_slug {slug!r} — не owner/repo"


def test_noop_refusal_refuses_unfetchable_product(tmp_path: Path, monkeypatch) -> None:
    """d3: репозиторий продукта не отвечает (путь исчез) — отказ, а не локальная база;
    временный снимок удалён."""
    origin, clone, ops = remote_stop_world(tmp_path)
    origin.rename(tmp_path / "owner" / "gone")
    review_live(monkeypatch)
    got = act_status.noop_refusal(clone_state(clone), ops, DAG, ["requirements"])
    assert got == "свежая база: снимок owner/p@master: fetch owner/p master: код 128"


def test_interleaved_snapshots_are_independent(tmp_path: Path) -> None:
    """d4–d5 (D3-4): два чередующихся вызова на одном клоне — один из отстающего источника;
    у каждого свой временный репозиторий и свой SHA; после выхода оба удалены."""
    origin, clone, fresh_ops = remote_stop_world(tmp_path)
    stale = tmp_path / "stale" / "owner" / "p"
    subprocess.run(["git", "clone", "-q", "--bare", str(clone), str(stale)], check=True)
    stale_ops = ProductOps(fresh_ops.prs, stale)
    state = clone_state(clone)
    with act_status.fresh_base(state, fresh_ops) as a, act_status.fresh_base(state, stale_ops) as b:
        dirs = [a[1].repo.git_dir, b[1].repo.git_dir]
        assert (a[0], b[0]) == (_git(origin, "rev-parse", "master"), _git(stale, "rev-parse", "master"))
        assert len(set(dirs)) == 2
    assert [Path(d).exists() for d in dirs] == [False, False]


def test_snapshot_removed_on_exception(tmp_path: Path) -> None:
    """d5: исключение внутри проверки — временный репозиторий снимка всё равно удалён."""
    _origin, clone, ops = remote_stop_world(tmp_path)
    seen: list[str] = []
    with pytest.raises(RuntimeError, match="сбой чтения"):
        with act_status.fresh_base(clone_state(clone), ops) as snapshot:
            seen.append(snapshot[1].repo.git_dir)
            raise RuntimeError("сбой чтения")
    assert Path(seen[0]).exists() is False


class CredentialOps(ProductOps):
    """Шов теста: credential helper — скрипт, отдающий токен; никакого другого пути."""

    def __init__(self, prs, product: Path, helper: str) -> None:
        super().__init__(prs, product)
        self.helper = helper

    def _credential_helper(self) -> str:
        return self.helper


TOKEN = "ghs_TEST_TOKEN_SECRET"


def token_helper(tmp_path: Path) -> str:
    """Helper-скрипт: токен — из файла (как у `gh`), не в собственном тексте helper'а."""
    secret = tmp_path / "token"
    secret.write_text(TOKEN)
    return (f'!f() {{ test "$1" = get && echo username=x-access-token && '
            f'echo "password=$(cat {secret})"; }}; f')


def test_private_product_credentials_come_only_from_the_helper(tmp_path: Path,
                                                               monkeypatch) -> None:
    """d5 (D3-6): приватный продукт — учётные данные отдаёт только явно заданный helper,
    без интерактивного запроса; helper глобальной конфигурации не участвует."""
    _origin, _clone, ops = remote_stop_world(tmp_path)
    glob = tmp_path / "global.gitconfig"
    glob.write_text("[credential]\n\thelper = \"!echo password=FOREIGN\"\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(glob))
    cred = CredentialOps(ops.prs, ops.product, token_helper(tmp_path))
    git_dir = tmp_path / "probe.git"
    subprocess.run(["git", "init", "-q", "--bare", str(git_dir)], check=True)
    done = cred._snapshot_git(str(git_dir), "credential", "fill",
                              stdin="protocol=https\nhost=github.com\npath=owner/p.git\n\n")
    assert f"password={TOKEN}" in done.stdout


def test_token_never_in_argv_or_diagnostics(tmp_path: Path, monkeypatch) -> None:
    """d5: fetch приватного продукта не удался — токена нет ни в argv, ни в диагностике."""
    from governance import ops as ops_mod

    _origin, clone, ops = remote_stop_world(tmp_path)
    cred = CredentialOps(ops.prs, ops.product, token_helper(tmp_path))
    cred._snapshot_url = lambda slug: "https://127.0.0.1:9/owner/p.git"  # отказ соединения
    argv: list[str] = []
    real_run = subprocess.run
    monkeypatch.setattr(ops_mod.subprocess, "run",
                        lambda cmd, **kw: argv.extend(cmd) or real_run(cmd, **kw))
    got = cred.snapshot_open(str(clone), "owner/p", "master")
    assert got.outcome is Outcome.UNAVAILABLE
    assert TOKEN not in " ".join(argv) + got.detail


def test_public_product_works_without_gh_token(tmp_path: Path, monkeypatch) -> None:
    """d5: профиль `gh` без токена — публичный (здесь локальный) продукт читается анонимно,
    helper не мешает; запрос учётных данных не интерактивен и завершается отказом."""
    _origin, clone, ops = remote_stop_world(tmp_path)
    monkeypatch.setenv("REVIEW_GH_CONFIG_DIR", str(tmp_path / "empty-profile"))
    review_live(monkeypatch)
    assert act_status.noop_refusal(clone_state(clone), ops, DAG, ["requirements"]) == STOPPED
    git_dir = tmp_path / "probe.git"
    subprocess.run(["git", "init", "-q", "--bare", str(git_dir)], check=True)
    failing = CredentialOps(ops.prs, ops.product, "!false")
    done = failing._snapshot_git(str(git_dir), "credential", "fill",
                                 stdin="protocol=https\nhost=github.com\npath=owner/p.git\n\n")
    assert done.returncode != 0


class RecordingGitOps(ProductOps):
    """Git стенда: любое чтение git мимо снимка (по `target_dir` клона) — записывается."""

    def __init__(self, prs, product: Path) -> None:
        super().__init__(prs, product)
        self.outside: list[str] = []

    def first_parent_changes(self, target_dir, ref):
        self.outside.append(f"first_parent {ref}")
        return super().first_parent_changes(target_dir, ref)

    def show_file(self, target_dir, ref, path):
        self.outside.append(f"show {ref}:{path}")
        return super().show_file(target_dir, ref, path)


def test_admission_reads_only_the_snapshot(tmp_path: Path, monkeypatch) -> None:
    """d3–d5: внутри проверки допуска история, provenance старого акта, байты узла,
    конверт и прямые входы читаются из временного репозитория снимка по OДНOМУ SHA; мимо
    снимка (клоном продукта) не читается ничего."""
    from governance import ops as ops_mod

    origin, clone, base_ops = remote_stop_world(tmp_path)
    ops = RecordingGitOps(base_ops.prs, origin)
    reads: list[tuple[str, str]] = []
    for name in ("first_parent_changes", "show_file", "show_file_bytes"):
        real = getattr(ops_mod.SnapshotOps, name)

        def record(self, target_dir, ref, *rest, _real=real):
            reads.append((ref, rest[0] if rest else ""))
            return _real(self, target_dir, ref, *rest)

        monkeypatch.setattr(ops_mod.SnapshotOps, name, record)
    review_live(monkeypatch)
    state = clone_state(clone)
    with act_status.fresh_base(state, ops) as (snapshot, reader):
        statuses = act_status.statuses_at_base(state, reader, DAG, act_status.mode_probe(state),
                                               None, ref=snapshot)
        statuses.of("requirements")
        statuses.blobs_of("behaviour-spec")  # прямой вход — requirements
        statuses.legacy("spec/15-behaviour-spec.md", BEH_TEXT)  # provenance
    assert ops.outside == []
    snapshot_refs = {snapshot}
    node_reads = {ref for ref, path in reads
                  if path in ("", "spec/10-requirements.md", envelope_path(WS, "requirements"))}
    assert node_reads == snapshot_refs
    assert all(len(ref) == 40 and set(ref) <= set("0123456789abcdef") for ref, _p in reads)


@pytest.mark.parametrize("name", ["blob_in_commit", "commit_files", "checkout_and_pull",
                                  "is_ancestor", "show_repo_file_bytes"])
def test_snapshot_ops_denies_unlisted_methods(tmp_path: Path, name: str) -> None:
    """d5 (deny-by-default): метод вне пяти git-методов снимка и allowlist форджи —
    `AttributeError` с именем метода; клон не читается."""
    _origin, clone, ops = remote_stop_world(tmp_path)
    with act_status.fresh_base(clone_state(clone), ops) as (_sha, reader):
        with pytest.raises(AttributeError, match=f"{name!r} не разрешён"):
            getattr(reader, name)


def test_snapshot_forge_allowlist_reads_no_clone() -> None:
    """d5: каждый метод allowlist форджи `SnapshotOps` — метод `RealOps` без `target_dir` и
    без запуска `git`: локальный клон он прочитать не может."""
    import inspect

    from governance import ops as ops_mod

    readers = [name for name in sorted(ops_mod.SNAPSHOT_FORGE_METHODS)
               if "target_dir" in inspect.signature(getattr(RealOps, name)).parameters
               or '"git"' in inspect.getsource(getattr(RealOps, name))]
    assert readers == []


def test_foreign_home_credentials_have_no_effect(tmp_path: Path, monkeypatch) -> None:
    """d6 (D6-2): чужие `~/.netrc` и `~/.gitconfig` настоящего HOME не участвуют — процессы
    git снимка получают пустой `HOME` (и `XDG_CONFIG_HOME`) внутри временного каталога
    снимка; профиль `gh` передаётся абсолютным путём, разрешённым ДO подмены HOME."""
    from governance import ops as ops_mod

    _origin, clone, ops = remote_stop_world(tmp_path)
    home = tmp_path / "real-home"
    home.mkdir()
    (home / ".netrc").write_text("machine github.com login x-access-token password FOREIGN\n")
    (home / ".gitconfig").write_text('[credential]\n\thelper = "!echo password=FOREIGN"\n')
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("REVIEW_GH_CONFIG_DIR", "~/.config/review")
    seen: list[tuple[str, list[str], bool, str]] = []
    real_run = subprocess.run

    def run(cmd, **kw):
        if "fetch" in cmd:
            env = kw["env"]
            seen.append((Path(env["HOME"]).name, sorted(os.listdir(env["HOME"])),
                         Path(env.get("XDG_CONFIG_HOME", "")).parent == Path(env["HOME"]),
                         env["GH_CONFIG_DIR"]))
        return real_run(cmd, **kw)

    monkeypatch.setattr(ops_mod.subprocess, "run", run)
    review_live(monkeypatch)
    assert act_status.noop_refusal(clone_state(clone), ops, DAG, ["requirements"]) == STOPPED
    expected = [("home", [], True, str((home / ".config" / "review").resolve()))]
    snapshot_home = list(seen)
    assert snapshot_home == expected
```

`tests/test_act_legacy.py`:

```python
"""Provenance старого одобрения: отрицательные двойники (§9.1 (а) п. 3; b1 B1-3, b2 B2-1,
b3 B3-1/B3-3).

Сквозной путь — настоящие `LegacyProbe → Decider.legacy → delivery_verdict →
check_delivery → approve_node._legacy_outcome`; подменены только факты форджи,
снимок старой политики и контекст доверия (до активации — `OLD_READER`). Каждый
двойник ломает ровно один компонент при прочих верных и проверяет ТOЧНЫЙ код
своей проверки.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("steward")

from governance import act_status  # noqa: E402
from governance import approval_branches as ab  # noqa: E402
from governance import approval_facts as af  # noqa: E402
from governance import node_approval as na  # noqa: E402
from governance.act_check import LegacyAccepted  # noqa: E402
from governance.act_decision import Rejected  # noqa: E402
from governance.brief_facts import BriefPrFacts  # noqa: E402
from governance.facts import Fact, Outcome  # noqa: E402
from governance.ops import RealOps  # noqa: E402
from tests.act_cases_facts import PRODUCT, context, sha  # noqa: E402
from tests.test_act_context import _trust, _wire  # noqa: E402

NODE = "spec/10-requirements.md"
DAG = (("10-requirements.md", ()),)
CAND = ab.candidate_branch("ws-7", 1, 0, 1)
FINAL = ab.finalize_branch("ws-7", 1, 0, 1)
AT = "2026-09-10T08:00:00Z"
PSHA, FP = "e" * 40, "fp-1"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def _text(status: str, by: str = "", at: str = "", body: str = "тело",
          pins: dict | None = None) -> str:
    pin_lines = "".join(f"  {k}: '{v}'\n" for k, v in (pins or {}).items())
    pins_block = f"upstream_hashes:\n{pin_lines}" if pin_lines else "upstream_hashes: {}\n"
    text = (f"---\nspec_stage: requirements\nstatus: {status}\nversion: 2\n"
            f"approved_by: '{by}'\napproved_at: '{at}'\n{pins_block}"
            f"approved_content_hash: ''\n---\n{body}\n")
    return text.replace("approved_content_hash: ''",
                        f"approved_content_hash: '{na.self_hash(text)}'")


def code(got: str) -> str:
    """Код проверки из ответа провайдера `not_approved:<код>:<деталь>`."""
    assert got.startswith("not_approved:"), got
    rest = got.removeprefix("not_approved:")
    return ":".join(rest.split(":")[:2]) if rest.startswith("legacy_admission:") \
        else rest.split(":")[0]


class World:
    """Настоящий git: candidate (approval_pending) → finalize (подпись) → база;
    леджер прогона с записью заявки и её пином старой политики."""

    def __init__(self, tmp: Path, *, final_body: str = "тело",
                 final_pins: dict | None = None) -> None:
        r = self.repo = tmp / "p"
        subprocess.run(["git", "init", "-q", "-b", "master", str(r)], check=True)
        _git(r, "config", "user.email", "t@e.st")
        _git(r, "config", "user.name", "t")
        (r / "spec").mkdir()
        (r / NODE).write_text(_text("draft"))
        _git(r, "add", "-A")
        _git(r, "commit", "-qm", "seed")
        self.seed = _git(r, "rev-parse", "HEAD")
        _git(r, "switch", "-qc", CAND)
        pending = _text(na.STATUS_APPROVAL_PENDING)
        (r / NODE).write_text(pending)
        _git(r, "commit", "-qam", "candidate")
        self.cand_head = _git(r, "rev-parse", "HEAD")
        _git(r, "switch", "-qc", FINAL)
        (r / NODE).write_text(_text("approved", "alice", AT, final_body, final_pins))
        _git(r, "commit", "-qam", "envelope")
        _git(r, "switch", "-q", "master")
        _git(r, "merge", "-q", "--no-ff", CAND, "-m", "Merge candidate")
        self.cand_merge = _git(r, "rev-parse", "HEAD")
        _git(r, "merge", "-q", "--no-ff", FINAL, "-m", "Merge finalize")
        self.signed = _git(r, "rev-parse", "HEAD")
        self.base_text = (r / NODE).read_text()
        self.final_branch = FINAL
        self.cand_files: tuple = ((NODE, "MODIFIED"),)
        self.cand_head_ref = self.cand_head
        self.candidate: dict | None = {"state": "MERGED", "mergedBy": {"login": "alice"},
                                       "mergedAt": AT}
        self.signed_by_pr: dict[str, int] = {self.signed: 6}
        self.ledger: dict = {"approve-1-0-1": {
            "candidate_pr": 5, "nodes": ["requirements"], "branch": CAND,
            "content_hashes": {"requirements": na.self_hash(pending)},
            "upstream_pins": {"requirements": {}},
            "policy": {"sha": PSHA, "fingerprint": FP},
        }}
        self.allowlist = frozenset({"alice"})
        self.policy: object = None  # иначе — исход policy_snapshot
        self.mode = "merge"  # режим продукта на T мержа candidate (merge — OLD_READER)


class Ops(RealOps):
    """git настоящий; форджа — PR по merge-коммиту, ветки и файлы PR, candidate."""

    def __init__(self, w: World) -> None:
        self.w = w

    def prs_containing_commit(self, slug, sha_):
        pr = self.w.signed_by_pr.get(sha_)
        return [] if pr is None else [{"number": pr, "state": "MERGED", "mergeCommit": sha_}]

    def brief_pr_fact(self, slug, pr):
        branch, files = ((self.w.final_branch, ((NODE, "MODIFIED"),)) if pr == 6
                         else (CAND, self.w.cand_files))
        return Fact(Outcome.FOUND, BriefPrFacts(pr, "MERGED", "master", branch, "h" * 40,
                                                files, None, None, None), "ok")

    def find_pr(self, slug, branch, *, any_state=False):
        return 5 if self.w.candidate is not None and branch == CAND else None

    def pr_facts(self, slug, pr):
        return {**(self.w.candidate or {}), "headRefOid": self.w.cand_head_ref,
                "mergeCommit": {"oid": self.w.cand_merge}}


@pytest.fixture()
def world(tmp_path: Path) -> World:
    return World(tmp_path)


def judge(w: World, monkeypatch: pytest.MonkeyPatch, text: str | None = None) -> str:
    """Сквозной вызов провайдера по узлу без события `review/v1`."""
    snapshot = af.PolicySnapshot("owner/approval-policy", "main", "ALLOWLIST", PSHA,
                                 w.allowlist, FP)
    monkeypatch.setattr(af, "policy_snapshot", lambda ops, pinned_sha: w.policy or Fact(
        Outcome.FOUND, snapshot, "ok"))
    ctx = context(modes={sha("p1"): w.mode}, request_act=None)
    _wire(monkeypatch, ctx)
    state = SimpleNamespace(repo_slug=PRODUCT, ws_id="ws-7", target_dir=str(w.repo),
                            bundle_dir="spec", brief=None, ops=w.ledger, run_id="r",
                            base_ref="master")
    deps = act_status.Deps(readers=SimpleNamespace(anon=object()), binding=object(),
                           journal=None, creds=(), gh=object(), now=None, sleep=None,
                           settings=None)
    ops = Ops(w)
    decider = act_status.Decider(state, ops, deps, DAG, trust=_trust(ctx), journal=None)
    probe = act_status.LegacyProbe(state, ops, "master", decider.legacy, DAG)
    return probe(NODE, w.base_text if text is None else text)


def test_proven_legacy_act_before_activation_is_approved(world, monkeypatch) -> None:
    assert judge(world, monkeypatch) == "approved"


# --- provenance (LegacyProbe.__call__ / _finalize_branch / _candidate) ---------------


def test_no_edit_of_node_in_history_refused(world, monkeypatch) -> None:
    """B3-3: файла узла нет в истории базы (подпись не из базы) — `__call__`."""
    state = SimpleNamespace(repo_slug=PRODUCT, ws_id="ws-7", target_dir=str(world.repo))
    probe = act_status.LegacyProbe(state, Ops(world), "master", lambda pr, c: c(), DAG)
    assert code(probe("spec/99-absent.md", world.base_text)) == act_status.NO_EDIT


def test_candidate_identity_round_trips_ssot_form() -> None:
    """B3-2: форма candidate — только круговая подстановка в SSOT-шаблон."""
    assert act_status.candidate_identity(CAND) == ("ws-7", "approve-1-0-1")
    assert act_status.candidate_identity(FINAL) is None
    assert act_status.candidate_identity("spec/ws-7-approve-01-0-1") is None
    assert act_status.candidate_identity("feat/ws-7-approve-1-0-1") is None


def test_frontmatter_signature_differs_from_last_edit(world, monkeypatch) -> None:
    """Подпись frontmatter ≠ записи последней правки — отказ `__call__`, не позже."""
    text = world.base_text.replace("approved_by: 'alice'", "approved_by: 'bob'")
    assert code(judge(world, monkeypatch, text)) == act_status.NOT_SIGNATURE


def test_signature_not_through_pr_refused(world, monkeypatch) -> None:
    world.signed_by_pr = {}
    assert code(judge(world, monkeypatch)) == act_status.NOT_VIA_PR


def test_signature_without_finalize_pr_refused(world, monkeypatch) -> None:
    world.final_branch = "feat/forged"
    assert code(judge(world, monkeypatch)) == act_status.NOT_FINALIZE


def test_finalize_of_other_workstream_refused(world, monkeypatch) -> None:
    """B2-1: finalize/candidate чужого воркстрима — не акт этого узла."""
    world.final_branch = ab.finalize_branch("ws-8", 1, 0, 1)
    assert code(judge(world, monkeypatch)) == act_status.FOREIGN_WS


@pytest.mark.parametrize("candidate,expected", [
    (None, act_status.NO_CANDIDATE),
    ({"state": "CLOSED", "mergedBy": {"login": "alice"}, "mergedAt": AT},
     act_status.CANDIDATE_NOT_MERGED),
    ({"state": "MERGED", "mergedBy": {"login": "bob"}, "mergedAt": AT},
     act_status.CANDIDATE_MERGER),
    ({"state": "MERGED", "mergedBy": {"login": "alice"}, "mergedAt": "2026-09-10T09:00:00Z"},
     act_status.CANDIDATE_TIME),
], ids=["absent", "not_merged", "other_merger", "other_time"])
def test_candidate_absent_or_not_matching_signature(world, monkeypatch, candidate,
                                                    expected) -> None:
    world.candidate = candidate
    assert code(judge(world, monkeypatch)) == expected


def test_node_not_in_candidate_refused(world, monkeypatch) -> None:
    """B2-1: узел не среди файлов candidate — candidate его не выносил."""
    world.cand_files = (("spec/20-design.md", "MODIFIED"),)
    assert code(judge(world, monkeypatch)) == act_status.NOT_IN_CANDIDATE


@pytest.mark.parametrize("case,expected", [
    ("absent", act_status.NO_LEDGER),
    ("other_candidate", act_status.LEDGER_CANDIDATE),
    ("node_absent", act_status.LEDGER_NODE),
], ids=["absent", "other_candidate", "node_absent"])
def test_ledger_record_binds_candidate_and_node(world, monkeypatch, case, expected) -> None:
    """B3-1: пин старой политики — только из записи ЭТOЙ заявки леджера прогона."""
    op = world.ledger["approve-1-0-1"]
    if case == "absent":
        world.ledger.clear()
    elif case == "other_candidate":
        op["candidate_pr"] = 9
    else:
        op["nodes"] = ["design"]
    assert code(judge(world, monkeypatch)) == expected


# --- байтовая часть старого контракта (legacy_contract_refusal) ----------------------


def test_node_not_pending_in_candidate_refused(world, monkeypatch) -> None:
    """B2-1: в голове candidate узел не `approval_pending` — не было заявки на него."""
    world.cand_head_ref = world.seed
    assert code(judge(world, monkeypatch)) == act_status.NOT_PENDING


def test_node_bytes_changed_by_finalize_refused(tmp_path, monkeypatch) -> None:
    """B2-1: подписаны не те байты, что выносились (правка тела в finalize)."""
    assert code(judge(World(tmp_path, final_body="другое тело"), monkeypatch)) == \
        act_status.BYTES


def test_hash_field_not_matching_base_bytes_refused(world, monkeypatch) -> None:
    text = world.base_text.replace("approved_content_hash: '", "approved_content_hash: 'x")
    w = world
    (w.repo / NODE).write_text(text)
    _git(w.repo, "commit", "-qam", "tamper hash field")  # правка = новая подпись?
    w.signed_by_pr = {_git(w.repo, "rev-parse", "HEAD"): 6}
    assert code(judge(w, monkeypatch, text)) == act_status.HASH_FIELD


def test_signature_under_changed_pins_refused(tmp_path, monkeypatch) -> None:
    """B2-1: подпись под другими пинами, чем выносились."""
    w = World(tmp_path, final_pins={"charter": "d" * 40})
    assert code(judge(w, monkeypatch)) == act_status.PINS


# --- старый код авторизации (approve_node._legacy_outcome), B3-1 -------------------


def test_merger_outside_old_allowlist_refused(world, monkeypatch) -> None:
    """Подпись согласована, но мержер не в закреплённой версии allowlist — отказ."""
    world.allowlist = frozenset({"bob"})
    assert code(judge(world, monkeypatch)) == "legacy_signature"


def test_old_pin_missing_refused(world, monkeypatch) -> None:
    world.ledger["approve-1-0-1"].pop("policy")
    assert code(judge(world, monkeypatch)) == "legacy_unpinned"


def test_old_pin_substituted_is_unavailable(world, monkeypatch) -> None:
    """Прочитан не тот снимок, что закрепляла заявка (отпечаток) — не установлено."""
    world.ledger["approve-1-0-1"]["policy"]["fingerprint"] = "fp-other"
    assert judge(world, monkeypatch).startswith("unavailable:политика")


def test_old_pin_unavailable_is_unavailable(world, monkeypatch) -> None:
    world.policy = Fact(Outcome.UNAVAILABLE, None, "approval-policy: 502")
    assert judge(world, monkeypatch).startswith("unavailable:политика подписи")


def test_old_pin_superseded_is_policy_changed(world, monkeypatch) -> None:
    refusal = af.PolicyRefusal(af.POLICY_REFUSAL_SUPERSEDED, "версия сменилась")
    world.policy = Fact(Outcome.FORBIDDEN, refusal, "superseded")
    assert code(judge(world, monkeypatch)) == "policy_changed"


def test_snapshot_not_published_in_candidate_refused(world, monkeypatch) -> None:
    """Старый код: в голове candidate узел не в форме снимка заявки (хеш леджера)."""
    world.ledger["approve-1-0-1"]["content_hashes"]["requirements"] = "sha:other"
    assert code(judge(world, monkeypatch)) == "legacy_unpublished"


# --- admission и сам Decider.legacy ---------------------------------------------------


def test_candidate_delivered_after_activation_refused(world, monkeypatch) -> None:
    """Заявка без манифеста, доставленная после ACT_MODE=review, — отказ admission."""
    world.mode = "review"
    assert code(judge(world, monkeypatch)).startswith("legacy_admission:")


def test_decider_legacy_returns_contract_result(monkeypatch) -> None:
    """B2-1: `Decider.legacy` отдаёт результат старой проверки, не безусловный
    `LegacyAccepted` (настоящий `delivery_verdict`, OLD_READER)."""
    ctx = context(modes={sha("p1"): "merge"}, request_act=None)
    _wire(monkeypatch, ctx)
    state = SimpleNamespace(repo_slug=PRODUCT, ws_id="ws-7", target_dir="/t",
                            bundle_dir="spec")
    deps = act_status.Deps(readers=SimpleNamespace(anon=object()), binding=object(),
                           journal=None, creds=(), gh=object(), now=None, sleep=None,
                           settings=None)
    decider = act_status.Decider(state, object(), deps, (), trust=_trust(ctx), journal=None)
    refused = Rejected(act_status.PINS, "пины")
    assert decider.legacy(5, lambda: refused) is refused
    assert decider.legacy(5, lambda: LegacyAccepted("alice")) == LegacyAccepted("alice")
```

`tests/test_act_gate.py`:

```python
"""Режим gate-check S4/S8 и провайдер статуса узла (O4, O14, §12 п. 2–3; R-10; b1)."""

from __future__ import annotations

import ast
import json
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("steward")

from governance import act_status, act_trust  # noqa: E402
from governance.act_time import Unavailable  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class _State:
    repo_slug = "owner/p"
    ws_id = "ws-7"
    target_dir = "/t"
    bundle_dir = "spec"
    run_id = "r"
    base_ref = "master"


def _deps(binding) -> act_status.Deps:
    # журнал отвечает отказом с собственной причиной: отключённая проверка выше него
    # даёт ДРУГУЮ причину, а не исключение (b4, мутационная изоляция)
    return act_status.Deps(readers=None, binding=binding,
                           journal=lambda readers, b: Unavailable("журнал стенда"), creds=(),
                           gh=None, now=None, sleep=None, settings=None)


def _live(mode: str) -> act_status.LivePolicy:
    return act_status.LivePolicy(mode, "trust", "j", None, None)


def _real_probe(monkeypatch) -> None:
    """Снять подмену `tests/conftest.py`: проверяется настоящий `live_policy`."""
    monkeypatch.setattr(act_status, "mode_probe",
                        lambda state, deps=None: act_status.live_policy(state, deps))


def test_no_binding_is_unavailable_not_legacy(tmp_path: Path, monkeypatch) -> None:
    """B1-5: потеря привязки — не «до миграции»: стоп, файл провайдера не пишется."""
    _real_probe(monkeypatch)
    got = act_status.gate_run(_State(), object(), (), candidate=True,
                              out=tmp_path / "ns.json", deps=_deps(None))
    assert isinstance(got, Unavailable) and not (tmp_path / "ns.json").exists()
    assert got.reason.startswith("нет привязки корня доверия")


def test_unreadable_binding_stops(tmp_path: Path, monkeypatch) -> None:
    _real_probe(monkeypatch)
    got = act_status.gate_run(_State(), object(), (), candidate=True,
                              out=tmp_path / "ns.json", deps=_deps(Unavailable("perm")))
    assert isinstance(got, Unavailable)


@pytest.mark.parametrize("mode", [act_trust.PRE_MIGRATION, "merge"])
def test_pre_migration_and_merge_are_legacy(tmp_path: Path, monkeypatch, mode: str) -> None:
    monkeypatch.setattr(act_status, "mode_probe", lambda state, deps=None: _live(mode))
    class _Ops:  # если проверка режима отключена — дайджест «не прочитан», не исключение
        def gate_snapshot_digest(self, target_dir, bundle_dir, *, candidate):
            return 1, "no digest"

    got = act_status.gate_run(_State(), _Ops(), (), candidate=False,
                              out=tmp_path / "ns.json", deps=_deps(object()))
    assert got == ("legacy", None)


def test_snapshot_digest_failure_stops(tmp_path: Path, monkeypatch) -> None:
    """b4: `gate-check --print-snapshot-digest` упал — стоп шага, провайдер не пишется."""
    monkeypatch.setattr(act_status, "mode_probe", lambda state, deps=None: _live("review"))

    class _Ops:
        def gate_snapshot_digest(self, target_dir, bundle_dir, *, candidate):
            return 2, "boom"

    got = act_status.gate_run(_State(), _Ops(), (), candidate=True,
                              out=tmp_path / "ns.json", deps=_deps(object()))
    assert isinstance(got, Unavailable) and not (tmp_path / "ns.json").exists()
    assert got.reason == "gate-check --print-snapshot-digest: код 2: boom"


def test_mode_unavailable_stops(tmp_path: Path, monkeypatch) -> None:
    """Удалённая запись / откат review → merge — стоп шага, не legacy (B1-5)."""
    monkeypatch.setattr(act_status, "mode_probe",
                        lambda state, deps=None: Unavailable("обратное переключение"))
    got = act_status.gate_run(_State(), object(), (), candidate=True,
                              out=tmp_path / "ns.json", deps=_deps(object()))
    assert isinstance(got, Unavailable)


def test_review_mode_writes_provider_bound_to_digest(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(act_status, "mode_probe", lambda state, deps=None: _live("review"))
    monkeypatch.setattr(act_status, "_gate_statuses",
                        lambda state, ops, dag, deps, live: {"requirements": "approved"})

    class _Ops:
        def gate_snapshot_digest(self, target_dir, bundle_dir, *, candidate):
            assert candidate is True
            return 0, "sha256:" + "a" * 64

    out = tmp_path / "ns.json"
    got = act_status.gate_run(_State(), _Ops(), (), candidate=True, out=out,
                              deps=_deps(object()))
    assert got == ("review", str(out))
    assert json.loads(out.read_text()) == {
        "snapshot_digest": "sha256:" + "a" * 64, "nodes": {"requirements": "approved"}}


def test_cli_accepts_provider_file_and_reports_not_approved(tmp_path: Path) -> None:
    """Живой CLI пиненого steward: файл провайдера нашей формы принят; неодобренный
    узел — GC-ACT-NOT-APPROVED, без провайдера — GC-ACT-PROVIDER-MISSING."""
    from tests.governance_fixtures.bundles import make_bundle, make_profile

    exe = ROOT / ".venv" / "bin" / "gate-check"
    if not exe.exists():
        pytest.skip("gate-check not installed in .venv")
    profile = make_profile(tmp_path)
    bundle = make_bundle(tmp_path, behaviour_ok=True)
    digest = subprocess.run([str(exe), "--print-snapshot-digest", "--candidate", str(bundle)],
                            capture_output=True, text=True, check=True).stdout.strip()
    ns = tmp_path / "ns.json"
    ns.write_text(json.dumps({"snapshot_digest": digest,
                              "nodes": {"requirements": "not_approved:нет конверта"}}))
    run = [str(exe), "--candidate", str(bundle), "--profile", str(profile), "--act-mode",
           "review"]
    with_provider = subprocess.run([*run, "--node-status", str(ns)],
                                   capture_output=True, text=True, check=False)
    assert with_provider.returncode == 1
    assert "GC-ACT-NOT-APPROVED" in with_provider.stdout + with_provider.stderr
    without = subprocess.run(run, capture_output=True, text=True, check=False)
    assert "GC-ACT-PROVIDER-MISSING" in without.stdout + without.stderr


NEW_OPS = {"first_parent_changes", "pr_body_fact", "gate_snapshot_digest", "snapshot_open",
           "snapshot_reader", "snapshot_close"}
HISTORY = {"statuses_at_base", "load_history", "Decider"}
_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)


def _called(node: ast.AST) -> str:
    func = node.func if isinstance(node, ast.Call) else None
    return func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")


def _calls_here(stmt: ast.stmt) -> list[ast.Call]:
    """Вызовы в выражениях самого оператора — без вложенных функций и лямбд."""
    found: list[ast.Call] = []
    stack: list[ast.AST] = [stmt]
    while stack:
        node = stack.pop()
        if isinstance(node, ast.Call):
            found.append(node)
        stack.extend(c for c in ast.iter_child_nodes(node) if not isinstance(c, _SCOPES))
    return found


def _probe_line(fn: ast.FunctionDef) -> int | None:
    """Строка БЕЗУСЛOВНOГO `mode_probe`: оператор верхнего уровня тела функции
    (присваивание или выражение), а не ветка `if`/цикла/`try`/лямбды."""
    for stmt in fn.body:
        if isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.Expr, ast.Return)) and any(
                _called(c) == "mode_probe" for c in _calls_here(stmt)):
            return stmt.lineno
    return None


def _surface_offenders(root: Path) -> list[str]:
    """Новые методы `Ops` части B — только из `governance/act_*`; чтение истории вне
    `act_*` — только ПOСЛЕ безусловного `mode_probe` той же функции."""
    offenders: list[str] = []
    for path in root.glob("governance/**/*.py"):
        if path.name.startswith("act_"):
            continue
        rel = path.relative_to(root)
        for fn in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(fn, ast.FunctionDef):
                continue
            calls = [c for c in ast.walk(fn) if isinstance(c, ast.Call)]
            new = sorted({_called(c) for c in calls} & NEW_OPS)
            if new:
                offenders.append(f"{rel}:{fn.lineno} {fn.name}: {new}")
            history = [c.lineno for c in calls if _called(c) in HISTORY]
            if not history:
                continue
            probe = _probe_line(fn)
            if probe is None or min(history) <= probe:
                offenders.append(f"{rel}:{fn.lineno} {fn.name}: история не после "
                                 "безусловного mode_probe")
    return offenders


def test_new_ops_surface_reached_only_behind_mode_probe() -> None:
    """B1-8 (class B1-7): `Ops` stubs of old tests do not know new methods — so
    no path that tests outside `act_*` traverse with
    `tests/conftest.py` (`mode_probe` → `PRE_MIGRATION`) should call them. New call outside `act_*`
    or history read bypassing `mode_probe` fails here, not as `AttributeError` in
    someone else's test."""
    assert _surface_offenders(ROOT) == []
```

Extension of `tests/test_governance_runner.py` (same stand as `test_gate_red_stops`):

```python
def test_s8_stops_when_act_mode_unset(tmp_path: Path, runs_root, monkeypatch, capsys) -> None:
    """b5 (`runner._step_s8#act_mode_unset`): act mode not set on S8 — step
    stops (resumable), authoritative gate not called."""
    from governance import act_status, runner
    from governance.act_time import Unavailable

    ops = FakeOps()
    state = locked_runner.start(**_start_kwargs(tmp_path, "r-act-s8", ops))
    monkeypatch.setattr(act_status, "gate_run",
                        lambda *a, **k: Unavailable("df-trust: HTTP 403"))
    before = len(ops.calls)
    assert runner._step_s8(state, ops) is False
    assert "S8: act mode not set — df-trust: HTTP 403" in capsys.readouterr().out
    assert not any(c[0] == "gate_check_s8" for c in ops.calls[before:])


def test_s4_stops_when_act_mode_unset(tmp_path: Path, runs_root, monkeypatch) -> None:
    """B1-5/B1-8: act mode not set — S4 stop with reason, steward gate not called."""
    from governance import act_status
    from governance.act_time import Unavailable

    monkeypatch.setattr(act_status, "gate_run",
                        lambda *a, **k: Unavailable("df-trust: HTTP 403"))
    ops = FakeOps()
    state = locked_runner.start(**_start_kwargs(tmp_path, "r-act-gate", ops))
    assert state.status == "stopped_gate"
    findings = (rs.run_dir("r-act-gate") / "gate-findings.txt").read_text(encoding="utf-8")
    assert "GC-ACT-UNAVAILABLE(devtools)" in findings and "HTTP 403" in findings
    assert ops.gate_modes == []


FRESH = "f" * 40  # SHA of fresh product base snapshot (`Ops.snapshot_open`)


def _review_admission(monkeypatch, ops, remote: dict[str, str], *, fetched: bool = True,
                      local: dict[str, str] | None = None) -> None:
    """Product in `review`. Statuses depend on the base snapshot: fresh SHA — `remote`, local
    branch — `local` (default «approved»: stale base does not see the stop)."""
    from governance import act_status
    from governance.facts import Fact, Outcome, unavailable
    from governance.ops import SnapshotRepo

    live = SimpleNamespace(mode="review")
    monkeypatch.setattr(act_status, "mode_probe", lambda state, deps=None: live)
    snapshot = (Fact(Outcome.FOUND, SnapshotRepo("/none", FRESH, "u"), "ok") if fetched
                else unavailable("fetch: code 128"))
    monkeypatch.setattr(ops, "snapshot_open", lambda target_dir, slug, branch: snapshot,
                        raising=False)
    monkeypatch.setattr(ops, "snapshot_reader", lambda repo: ops, raising=False)
    monkeypatch.setattr(ops, "snapshot_close", lambda repo: None, raising=False)
    stale = local if local is not None else {node: "approved" for node in remote}

    def at_base(state, ops_, dag, live_, deps=None, *, ref=None):
        verdicts = remote if ref == FRESH else stale
        return SimpleNamespace(is_review=lambda node: node in verdicts,
                               of=lambda node: verdicts[node])

    monkeypatch.setattr(act_status, "statuses_at_base", at_base)


def _wave_state(tmp_path: Path, run_id: str, wave: int) -> tuple[rs.RunState, FakeOps]:
    ops = FakeOps(s8_exit=0)
    state = _wave_run_at_s8(tmp_path, run_id, ops)
    state.wave = wave
    return state, ops


def _gate_rerun(*_args, **_kwargs):
    raise RuntimeError("gate S4 rerun")


def _checkout_fails(*_args):
    raise RuntimeError("base checkout: gate rerun")


ADMISSION_LOST = ["not_approved:stopped:g1", "unavailable:df-trust: HTTP 403"]


@pytest.mark.parametrize("verdict", ADMISSION_LOST, ids=["stop_delivered", "admission_unavailable"])
def test_s4_completed_gate_rerun_without_admission(tmp_path, runs_root, monkeypatch, capsys,
                                                   verdict: str) -> None:
    """Owner decision 01.11 (d1, D1-2): re-entry into S4 with saved green gate —
    after delivered stop of a lower-level node or when approval unavailable the gate
    executes again, not skipped."""
    from governance import runner

    state, ops = _wave_state(tmp_path, "r-adm-s4", wave=2)
    state.ops[runner.wave_key(state, "gate-candidate")] = {"status": "completed"}
    _review_admission(monkeypatch, ops, {"charter": verdict})
    monkeypatch.setattr(runner, "wave_profile_dir", _gate_rerun)
    with pytest.raises(RuntimeError, match="gate S4 rerun"):
        runner._step_gate(state, ops)
    assert f"review/v1 approval not confirmed (node charter: {verdict})" in capsys.readouterr().out


def test_s4_completed_gate_kept_with_admission(tmp_path, runs_root, monkeypatch) -> None:
    """d1: approval confirmed — saved S4 skipped, as before."""
    from governance import runner

    state, ops = _wave_state(tmp_path, "r-adm-s4-ok", wave=2)
    state.ops[runner.wave_key(state, "gate-candidate")] = {"status": "completed"}
    _review_admission(monkeypatch, ops, {"charter": "approved"})
    monkeypatch.setattr(runner, "wave_profile_dir", _gate_rerun)
    assert runner._step_gate(state, ops) is True


@pytest.mark.parametrize("verdict", ADMISSION_LOST, ids=["stop_delivered", "admission_unavailable"])
def test_s8_completed_gate_rerun_without_admission(tmp_path, runs_root, monkeypatch, capsys,
                                                   verdict: str) -> None:
    """d1 (D1-2): re-entry into S8 with saved `exit=0` — after delivered stop
    or when approval unavailable gate executes again (here — before base checkout)."""
    from governance import runner

    state, ops = _wave_state(tmp_path, "r-adm-s8", wave=5)
    state.ops["gate-authoritative"] = {"status": "completed", "exit": 0, "output": ""}
    _review_admission(monkeypatch, ops, {"design": verdict})
    monkeypatch.setattr(ops, "checkout_and_pull", _checkout_fails)
    assert runner._step_s8(state, ops) is False
    assert state.ops["gate-authoritative"]["status"] == "started"
    assert f"review/v1 approval not confirmed (node design: {verdict})" in capsys.readouterr().out


def test_s8_completed_gate_kept_with_admission(tmp_path, runs_root, monkeypatch) -> None:
    """d1: approval confirmed — saved `exit=0` completes S8, as before."""
    from governance import runner

    state, ops = _wave_state(tmp_path, "r-adm-s8-ok", wave=5)
    state.ops["gate-authoritative"] = {"status": "completed", "exit": 0, "output": ""}
    _review_admission(monkeypatch, ops, {"design": "approved"})
    assert runner._step_s8(state, ops) is True


@pytest.mark.parametrize("verdict", ADMISSION_LOST, ids=["stop_delivered", "admission_unavailable"])
def test_next_wave_needs_admission(tmp_path, runs_root, monkeypatch, verdict: str) -> None:
    """d1: wave transition through completed request — only with current approval of wave nodes;
    otherwise `stopped_review`, same wave."""
    from governance import runner

    state, ops = _wave_state(tmp_path, "r-adm-next", wave=1)
    _review_admission(monkeypatch, ops, {"charter": verdict})
    monkeypatch.setattr(runner, "advance", lambda state, ops, *, lock: state)
    got = runner._next_wave(state, ops, lock=None)
    assert (got.status, got.wave) == ("stopped_review", 1)


def _site_s4(state, ops, monkeypatch) -> str:
    from governance import runner

    state.ops[runner.wave_key(state, "gate-candidate")] = {"status": "completed"}
    monkeypatch.setattr(runner, "wave_profile_dir", _gate_rerun)
    try:
        runner._step_gate(state, ops)
    except RuntimeError:
        return "no_success"
    return "success"


def _site_s8(state, ops, monkeypatch) -> str:
    from governance import runner

    state.ops["gate-authoritative"] = {"status": "completed", "exit": 0, "output": ""}
    monkeypatch.setattr(ops, "checkout_and_pull", _checkout_fails)
    return "success" if runner._step_s8(state, ops) else "no_success"


def _site_next_wave(state, ops, monkeypatch) -> str:
    from governance import runner

    monkeypatch.setattr(runner, "advance", lambda state, ops, *, lock: state)
    got = runner._next_wave(state, ops, lock=None)
    return "no_success" if got.status == "stopped_review" else "success"


#: Site → (outcome, wave, node, whose approval is queried).
ADMISSION_SITES = {"s4": (_site_s4, 2, "charter"), "s8": (_site_s8, 5, "design"),
                   "next_wave": (_site_next_wave, 1, "charter")}


@pytest.mark.parametrize("site", sorted(ADMISSION_SITES))
def test_remote_stop_with_stale_local_base_no_success(tmp_path, runs_root, monkeypatch,
                                                      site: str) -> None:
    """d2 (D2-1): local base stale («approved»), stop already delivered to origin —
    check reads fresh snapshot, no success."""
    outcome, wave, node = ADMISSION_SITES[site]
    state, ops = _wave_state(tmp_path, f"r-adm-stale-{site}", wave=wave)
    _review_admission(monkeypatch, ops, {node: "not_approved:stopped:g1"})
    assert outcome(state, ops, monkeypatch) == "no_success"


@pytest.mark.parametrize("site", sorted(ADMISSION_SITES))
def test_admission_refused_when_base_not_refreshed(tmp_path, runs_root, monkeypatch,
                                                   site: str) -> None:
    """d2 (D2-1): fresh base snapshot not obtained (`fetch` failed) — no success, even though
    local base says «approved»."""
    outcome, wave, node = ADMISSION_SITES[site]
    state, ops = _wave_state(tmp_path, f"r-adm-fetch-{site}", wave=wave)
    _review_admission(monkeypatch, ops, {node: "approved"}, fetched=False)
    assert outcome(state, ops, monkeypatch) == "no_success"


def test_s8_lost_admission_run_not_completed_when_checkout_fails(tmp_path, runs_root,
                                                                 monkeypatch) -> None:
    """d2 (D2-2): run `completed`, saved S8 `exit=0`, approval lost; base checkout
    after detection fails — run does not remain `completed` (status saved before checkout)."""
    state, ops = _wave_state(tmp_path, "r-adm-s8-status", wave=5)
    state.status = "completed"
    state.ops["gate-authoritative"] = {"status": "completed", "exit": 0, "output": ""}
    rs.save(state)
    _review_admission(monkeypatch, ops, {"design": "not_approved:stopped:g1"})
    monkeypatch.setattr(ops, "checkout_and_pull", _checkout_fails)
    got = locked_runner.advance(state, ops)
    assert got.status == "running"
    assert rs.load("r-adm-s8-status").status == "running"


@pytest.mark.parametrize("site", sorted(ADMISSION_SITES))
def test_stale_clone_remote_stop_end_to_end(tmp_path, runs_root, monkeypatch, site: str) -> None:
    """d3 (D3-1): real git — `charter` stop delivered to product, local clone
    stale; `statuses_at_base` and reads not replaced — S4, S8, `_next_wave` give no success."""
    from tests.test_act_status import WS, clone_state, remote_stop_world, review_live

    outcome, wave, _node = ADMISSION_SITES[site]
    _origin, clone, git_ops = remote_stop_world(tmp_path / "git", node="charter",
                                                fname="00-charter.md")
    state, _fake = _wave_state(tmp_path, f"r-adm-e2e-{site}", wave=wave)
    for name, value in vars(clone_state(clone, ws_id=WS)).items():
        setattr(state, name, value)
    rs.save(state)
    review_live(monkeypatch)
    assert outcome(state, git_ops, monkeypatch) == "no_success"
```

Extension of `tests/test_governance_task_bridge.py` (B-1, owner decision 01.11):

```python
def _canon_bundle(root: Path, rel: str) -> tuple:
    dag = task_bridge._dag_for(None)
    bundle = root / rel
    bundle.mkdir(parents=True)
    for fname, _ in dag:
        (bundle / fname).write_text(f"---\nstatus: approved\n---\n{fname}\n")
    return dag


@pytest.mark.parametrize("rel", ["workstreams/ws-7/spec", "spec"])
def test_canonical_hash_sees_new_generation_and_stops(tmp_path: Path, rel: str) -> None:
    """B1-6/B2-2: new manifest (generation with same node bytes and old envelope)
    and stop record change the hash for ANY `bundle_dir` — the `approvals/` directory is taken
    from workstream identity (producer path), not from `bundle_dir`; empty or
    absent `approvals/` — previous value."""
    dag = _canon_bundle(tmp_path, rel)

    def canon() -> str:
        return task_bridge._canonical_dag_hash(str(tmp_path), rel, dag, ws_id="ws-7")

    before = canon()
    assert before == task_bridge._canonical_dag_hash(str(tmp_path), rel, dag)
    approvals = tmp_path / "workstreams/ws-7/approvals"
    approvals.mkdir(parents=True, exist_ok=True)
    assert canon() == before
    (approvals / "requirements.yaml").write_text("envelope: r1\n")
    with_envelope = canon()
    (approvals / "requests").mkdir()
    (approvals / "requests" / "approve-3-1-1.yaml").write_text("act: review/v1\n")
    with_new_generation = canon()
    assert len({before, with_envelope, with_new_generation}) == 3
    (approvals / "stops").mkdir()
    (approvals / "stops" / "requirements-g1.yaml").write_text("stop\n")
    assert canon() != with_new_generation


def test_canonical_hash_ignores_other_workstream_approvals(tmp_path: Path) -> None:
    """B2-2: `approvals/` of a foreign workstream and repo root are not included in this hash."""
    rel = "spec"
    dag = _canon_bundle(tmp_path, rel)
    before = task_bridge._canonical_dag_hash(str(tmp_path), rel, dag, ws_id="ws-7")
    for other in ("workstreams/ws-8/approvals/requests", "approvals/requests"):
        (tmp_path / other).mkdir(parents=True)
        (tmp_path / other / "approve-1-0-1.yaml").write_text("act: review/v1\n")
    assert task_bridge._canonical_dag_hash(str(tmp_path), rel, dag, ws_id="ws-7") == before


def test_canonical_hash_with_approvals_is_a_new_epoch(tmp_path: Path) -> None:
    """B2-2: value with `approvals/` bytes is incomparable with value without them
    (`v3` vs `v2`): `_delivered_content_anchor`, which doesn't see `approvals/` head,
    gives `comparison: unavailable`, not the false «content is the same»."""
    rel = "workstreams/ws-7/spec"
    dag = _canon_bundle(tmp_path, rel)
    plain = task_bridge._canonical_dag_hash(str(tmp_path), rel, dag)
    (tmp_path / "workstreams/ws-7/approvals").mkdir()
    (tmp_path / "workstreams/ws-7/approvals/requirements.yaml").write_text("e\n")
    acted = task_bridge._canonical_dag_hash(str(tmp_path), rel, dag, ws_id="ws-7")
    assert plain.startswith("v2:") and acted.startswith("v3:")
    assert not task_bridge._comparable_anchors(plain, acted)


def _review_mode(monkeypatch, verdicts: dict[str, str]) -> None:
    """Product in `review`; `statuses_at_base` responds with given node statuses."""
    from contextlib import nullcontext
    from types import SimpleNamespace

    from governance import act_status

    live = SimpleNamespace(mode="review")
    monkeypatch.setattr(act_status, "mode_probe", lambda state, deps=None: live)

    class _Statuses:
        def is_review(self, node: str) -> bool:
            return node in verdicts

        def of(self, node: str) -> str:
            return verdicts[node]

    monkeypatch.setattr(act_status, "fresh_base",
                        lambda state, ops: nullcontext(("f" * 40, ops)))
    monkeypatch.setattr(act_status, "statuses_at_base",
                        lambda state, ops, dag, live, deps=None, *, ref=None: _Statuses())


def _equal_anchor_state(tmp_path: Path, monkeypatch):
    """Delivery record with the same `content_anchor` as the current tree (hash not changed)."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {
        "status": "completed", "pr": 5, "anchor": "БЛOБ-ДOСТАВКИ-v1",
        "content_anchor": tb._content_anchor(state.target_dir, state.bundle_dir, None),
    }
    rs.save(state)
    return state


def _gate_reached(*_args):
    raise RuntimeError("gate §I12 called")


def test_review_noop_with_fresh_approval(tmp_path, monkeypatch) -> None:
    """В-1 (решение владельца 01.11): хеш не менялся и узел `review/v1` одобрен сейчас —
    бесследный no-op §I5 прежний."""
    from governance import task_bridge as tb

    _review_mode(monkeypatch, {"requirements": "approved"})
    state = _equal_anchor_state(tmp_path, monkeypatch)
    monkeypatch.setattr(tb, "_approved_dag_or_refuse", _gate_reached)
    assert tb.deliver_superseded(state, _ProvOps(prs=[_MERGED_PR])) == tb.SupersedeResult("noop")


@pytest.mark.parametrize("verdict", [
    "not_approved:stopped:g1",
    "not_approved:act:d1_no_act",
    "unavailable:df-trust: HTTP 403",
], ids=["stop_delivered", "act_revoked", "trust_unavailable"])
def test_review_noop_refused_without_fresh_approval(tmp_path, monkeypatch, capsys,
                                                    verdict: str) -> None:
    """В-1: хеш не менялся, но допуск узла `review/v1` отозван (остановка, ревью
    отозвано) или не проверяется (доверенный контекст недоступен) — no-op не объявляется,
    дальше гейт §I12 по прежним правилам."""
    from governance import task_bridge as tb

    _review_mode(monkeypatch, {"requirements": verdict})
    state = _equal_anchor_state(tmp_path, monkeypatch)
    monkeypatch.setattr(tb, "_approved_dag_or_refuse", _gate_reached)
    with pytest.raises(RuntimeError, match="gate §I12 called"):
        tb.deliver_superseded(state, _ProvOps(prs=[_MERGED_PR]))
    out = capsys.readouterr().out
    assert f"traceless no-op denied (node requirements: {verdict})" in out


def test_review_noop_refused_when_mode_unset(tmp_path, monkeypatch, capsys) -> None:
    """В-1: режим акта не установлен (нет привязки) — no-op не объявляется."""
    from governance import act_status
    from governance import task_bridge as tb
    from governance.act_time import Unavailable

    monkeypatch.setattr(act_status, "mode_probe",
                        lambda state, deps=None: Unavailable("no binding"))
    state = _equal_anchor_state(tmp_path, monkeypatch)
    monkeypatch.setattr(tb, "_approved_dag_or_refuse", _gate_reached)
    with pytest.raises(RuntimeError, match="gate §I12 called"):
        tb.deliver_superseded(state, _ProvOps(prs=[_MERGED_PR]))
    assert "traceless no-op denied (product act mode: no binding)" in capsys.readouterr().out


def test_noop_without_review_nodes_reads_no_statuses(tmp_path, monkeypatch) -> None:
    """В-1: продукт до миграции — правило §I5 прежнее, статусы не читаются (квота С-1)."""
    from governance import act_status
    from governance import task_bridge as tb

    monkeypatch.setattr(act_status, "statuses_at_base",
                        lambda *a, **k: pytest.fail("statuses for pre-migration product"))
    state = _equal_anchor_state(tmp_path, monkeypatch)
    assert tb.deliver_superseded(state, _ProvOps(prs=[_MERGED_PR])) == tb.SupersedeResult("noop")


def _for_run_completed(tmp_path: Path, monkeypatch) -> int:
    """Delivery already recorded as `completed` — repeat returns its PR."""
    state = _recon_state(tmp_path, monkeypatch, op={"status": "completed", "pr": 5})
    return task_bridge.deliver_for_run(state, _ReconOps())


#: Successful exits by saved result (d1): scenario — existing test for this outcome.
_STORED_SUCCESS = {
    "for_run_completed": lambda tp, mp, cs: _for_run_completed(tp, mp),
    "for_run_adopted": lambda tp, mp, cs: test_deliver_for_run_adopts_existing_pr_by_branch(tp, mp),
    "returned_pr": lambda tp, mp, cs: test_supersede_returns_existing_pr_when_revision_completed(tp, mp),
    "returned_merged": lambda tp, mp, cs: test_supersede_completes_started_revision_with_merged_pr(tp, mp),
    "returned_open": lambda tp, mp, cs: test_supersede_resumes_started_revision_with_open_pr(tp, mp),
    "returned_v1": lambda tp, mp, cs: test_supersede_returns_open_pr_of_first_delivery(tp, mp),
    "v1_replacement": lambda tp, mp, cs: test_replace_v1_repeat_after_live_replacement_explains(
        "OPEN", tp, mp, cs),
    "redo_intent": lambda tp, mp, cs: test_supersede_resumes_started_revision_without_pr(tp, mp),
}


def test_for_run_completed_returns_pr_with_admission(tmp_path, monkeypatch) -> None:
    """d1: approval confirmed (pre-migration product) — repeat returns recorded PR."""
    assert _for_run_completed(tmp_path, monkeypatch) == 5


@pytest.mark.parametrize("site", sorted(_STORED_SUCCESS))
def test_stored_success_requires_admission(tmp_path, monkeypatch, capsys, site: str) -> None:
    """Owner decision 01.11 (d1): success by saved result — return of already
    delivered PR, repeat delivery from intent — for product in `review` only with
    current approval of `review/v1` nodes; otherwise refusal, no success."""
    from governance import act_status

    monkeypatch.setattr(act_status, "noop_refusal",
                        lambda *a, **k: "node requirements: not_approved:stopped:g1")
    with pytest.raises(RuntimeError, match="review/v1 approval not confirmed — node requirements"):
        _STORED_SUCCESS[site](tmp_path, monkeypatch, capsys)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --group governance pytest tests/test_act_status.py tests/test_act_legacy.py tests/test_act_gate.py -v`
Expected: FAIL — `ImportError: cannot import name 'act_status' from 'governance'`.

- [ ] **Step 3: Add the git primitive and `config_home`**

`governance/ops.py` — protocol and `RealOps`:

```python
    def first_parent_changes(
        self, target_dir: str, ref: str
    ) -> list[tuple[str, tuple[str, ...], tuple[tuple[str, str], ...]]] | None: ...

    def snapshot_open(
        self, target_dir: str, repo_slug: str, branch: str
    ) -> Fact[SnapshotRepo]: ...

    def snapshot_reader(self, repo: SnapshotRepo) -> Ops: ...

    def snapshot_close(self, repo: SnapshotRepo) -> None: ...
```

Isolated product base snapshot (review d3–d5): module-level `_REPO_SLUG`,
`_SNAPSHOT_ENV_KEEP`, `SnapshotRepo`, `SNAPSHOT_FORGE_METHODS`, `SnapshotOps` (deny-by-default),
`_SNAPSHOT_FETCH`, `_parse_first_parent`
(next to `_ISSUE_URL_RE`; imports — `import tempfile`, `import uuid`,
`from dataclasses import dataclass`). Clone `origin`, its `config`, global and system
git configuration and `GIT_*` environment do not enter the snapshot; another source — only
override of `_snapshot_url` in a test subclass:

```python
#: Product `repo_slug` form: `owner/repo` per GitHub naming rules — nothing that git would accept
#: as a path, scheme or option.
_REPO_SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/(?!\.\.?$)[A-Za-z0-9_.-]+")
#: Base snapshot git environment — only these variables (review d5): no external `GIT_*`.
_SNAPSHOT_ENV_KEEP = ("PATH", "LANG", "LC_ALL", "TMPDIR", "SSL_CERT_FILE", "SSL_CERT_DIR")


@dataclass(frozen=True)
class SnapshotRepo:
    """Isolated product base snapshot (review d5, d6): temporary directory — bare repository
    `repo.git` (`objects/info/alternates` → product objects; nothing written to product) and
    empty `home` for snapshot git processes; base branch SHA and canonical source URL."""

    git_dir: str
    sha: str
    url: str


#: Base `Ops` methods that `SnapshotOps` passes through: only forge (network, `gh`), none
#: reads local clone (review d5, deny-by-default). Any other method — refusal.
SNAPSHOT_FORGE_METHODS = frozenset({
    "brief_pr_fact", "find_pr", "pr_facts", "prs_containing_commit", "repo_file_fact",
    "policy_version_fact",
})


class SnapshotOps:
    """`Ops` on top of snapshot, deny-by-default: five git methods — from temporary snapshot
    repository with isolated environment (`target_dir` of call not used), forge methods
    from `SNAPSHOT_FORGE_METHODS` — base `Ops`; any other method — `AttributeError`:
    new git read inside approval check fails loudly, not reads clone."""

    def __init__(self, base: RealOps, repo: SnapshotRepo) -> None:
        self._base, self.repo = base, repo

    def __getattr__(self, name: str) -> object:
        if name in SNAPSHOT_FORGE_METHODS:
            return getattr(self._base, name)
        raise AttributeError(
            f"SnapshotOps: method {name!r} not allowed inside approval check "
            "(deny-by-default: git — only from snapshot, other — forge from allowlist)"
        )

    def _git(self, *args: str, text: bool = True) -> subprocess.CompletedProcess:
        return self._base._snapshot_git(self.repo.git_dir, *args, text=text)

    def first_parent_changes(
        self, target_dir: str, ref: str
    ) -> list[tuple[str, tuple[str, ...], tuple[tuple[str, str], ...]]] | None:
        done = self._git("log", "--first-parent", "--reverse", "--diff-merges=first-parent",
                         "--no-renames", "--name-status", "--format=%x00%H %P", ref)
        return _parse_first_parent(done.stdout) if done.returncode == 0 else None

    def show_file(self, target_dir: str, ref: str, path: str) -> str | None:
        done = self._git("show", f"{ref}:{path}")
        return done.stdout if done.returncode == 0 else None

    def show_file_bytes(self, target_dir: str, ref: str, path: str) -> bytes | None:
        done = self._git("show", f"{ref}:{path}", text=False)
        return done.stdout if done.returncode == 0 else None

    def rev_parse(self, target_dir: str, ref: str) -> str | None:
        return self._git("rev-parse", "--verify", "--quiet", ref).stdout.strip() or None

    def fetch_branch(self, target_dir: str, branch: str) -> bool:
        """Догрузка ref'а (голова squash-PR `refs/pull/N/head`) — в снимок, тем же
        изолированным fetch из канонического источника."""
        ref = branch if branch.startswith("refs/") else f"refs/heads/{branch}"
        done = self._git(*_SNAPSHOT_FETCH, self.repo.url,
                         f"+{ref}:refs/snap/extra/{uuid.uuid4().hex}")
        return done.returncode == 0


#: Fetch снимка: без тегов, без `FETCH_HEAD`, без отображения `remote.*.fetch`.
_SNAPSHOT_FETCH = ("fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--refmap=")


def _parse_first_parent(
    stdout: str,
) -> list[tuple[str, tuple[str, ...], tuple[tuple[str, str], ...]]]:
    """Parse `git log --first-parent --name-status --format=%x00%H %P`."""
    rows: list[tuple[str, tuple[str, ...], tuple[tuple[str, str], ...]]] = []
    for chunk in stdout.split("\x00")[1:]:
        lines = [ln for ln in chunk.splitlines() if ln.strip()]
        commit, *parents = lines[0].split()
        changes = tuple(
            (ln.split("\t", 1)[0], ln.split("\t", 1)[1]) for ln in lines[1:] if "\t" in ln
        )
        rows.append((commit, tuple(parents), changes))
    return rows
```

Methods of `RealOps`:

```python
    def _snapshot_url(self, repo_slug: str) -> str:
        """Source of product base snapshot — canonical URL from `repo_slug` (review d4).

        `origin` of clone is not read: it may point to a fork or copy. Another
        source — only method override in test subclass (local stand);
        neither config nor environment defines it."""
        return f"https://github.com/{repo_slug}.git"

    def _credential_helper(self) -> str:
        """The only credential helper for snapshot fetch — `gh` runner profile (d5)."""
        return "!gh auth git-credential"

    def _snapshot_env(self, home: Path) -> dict[str, str]:
        """Isolated git environment for snapshot (d5, d6): variables — from allowlist,
        no system/global config, no interactive prompts; `HOME` and
        `XDG_CONFIG_HOME` — empty snapshot directory (no `~/.netrc`, no `~/.gitconfig`, no
        foreign `gh` of real HOME); `gh` — runner profile (`REVIEW_GH_CONFIG_DIR`, like
        other `gh` agent calls), absolute path resolved BEFORE HOME substitution."""
        env = {k: os.environ[k] for k in _SNAPSHOT_ENV_KEEP if k in os.environ}
        profile = Path(os.environ.get("REVIEW_GH_CONFIG_DIR") or REVIEW_GH_CONFIG_DIR)
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="", SSH_ASKPASS="",
                   HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"),
                   GH_CONFIG_DIR=str(profile.expanduser().resolve()), GH_PROMPT_DISABLED="1")
        return env

    def _snapshot_git(self, git_dir: str, *args: str, text: bool = True,
                      stdin: str | None = None) -> subprocess.CompletedProcess:
        """git over snapshot: `--git-dir` of temporary repository, isolated environment
        with empty `HOME` of snapshot (adjacent `home` directory), credential helper reset and
        set explicitly. Token does not appear in argv (helper delivers it via stdin/stdout git)."""
        return subprocess.run(
            ["git", f"--git-dir={git_dir}", "-c", "credential.helper=",
             "-c", f"credential.helper={self._credential_helper()}", *args],
            capture_output=True, text=text, input=stdin, check=False,
            env=self._snapshot_env(Path(git_dir).parent / "home"),
        )

    def snapshot_open(
        self, target_dir: str, repo_slug: str, branch: str
    ) -> Fact[SnapshotRepo]:
        """Fresh isolated snapshot of branch `branch` of product `repo_slug` (review d3–d5).

        Temporary bare repository (own `config` without `url.*`; product objects — via
        `objects/info/alternates`, nothing written to product); fetch from
        `_snapshot_url(repo_slug)` in isolated environment; SHA of fetched object.
        Product repo configuration, global and system, `GIT_*` environment do not
        affect source and fetch. Failure — `Unavailable`, temporary directory deleted;
        URL and token do not appear in diagnostics."""
        if not _REPO_SLUG.fullmatch(repo_slug):
            return unavailable(f"repo_slug {repo_slug!r} — не owner/repo")
        root = tempfile.mkdtemp(prefix="act-snapshot-")
        git_dir, home = str(Path(root) / "repo.git"), Path(root) / "home"
        home.mkdir()
        try:
            common = subprocess.run(
                ["git", "-C", target_dir, "rev-parse", "--path-format=absolute",
                 "--git-common-dir"],
                capture_output=True, text=True, check=False, env=self._snapshot_env(home),
            )
            if common.returncode != 0 or not common.stdout.strip():
                return unavailable("product repository unreadable")
            init = self._snapshot_git(git_dir, "init", "--quiet", "--bare", "--template=")
            if init.returncode != 0:
                return unavailable(f"snapshot not created: code {init.returncode}")
            alternates = Path(git_dir) / "objects" / "info" / "alternates"
            alternates.write_text(f"{common.stdout.strip()}/objects\n", encoding="utf-8")
            url = self._snapshot_url(repo_slug)
            done = self._snapshot_git(git_dir, *_SNAPSHOT_FETCH, url,
                                      f"+refs/heads/{branch}:refs/snap/base")
            if done.returncode != 0:
                return unavailable(f"fetch {repo_slug} {branch}: code {done.returncode}")
            sha = self._snapshot_git(git_dir, "rev-parse", "--verify", "--quiet",
                                     "refs/snap/base^{commit}").stdout.strip()
            if not sha:
                return unavailable(f"snapshot {repo_slug} {branch} not resolvable")
            repo, root = SnapshotRepo(git_dir, sha, url), ""
            return Fact(Outcome.FOUND, repo, "ok")
        finally:
            if root:
                shutil.rmtree(root, ignore_errors=True)

    def snapshot_reader(self, repo: SnapshotRepo) -> SnapshotOps:
        """`Ops` reading git only from snapshot (history, bytes, inputs, PR heads)."""
        return SnapshotOps(self, repo)

    def snapshot_close(self, repo: SnapshotRepo) -> None:
        """Delete temporary snapshot directory (repository and empty `home`)."""
        shutil.rmtree(Path(repo.git_dir).parent, ignore_errors=True)
```

```python
    def first_parent_changes(
        self, target_dir: str, ref: str
    ) -> list[tuple[str, tuple[str, ...], tuple[tuple[str, str], ...]]] | None:
        """First-parent `ref` (oldest first): commit, parents, changes against
        FIRST parent (`--diff-merges=first-parent`, no renames).

        No pathspec intentionally: path-based history simplification would hide merge-commit,
        TREESAME to the second parent — exactly the candidate delivery. `None` —
        git did not respond (fact not established)."""
        done = subprocess.run(
            ["git", "-C", target_dir, "log", "--first-parent", "--reverse",
             "--diff-merges=first-parent", "--no-renames", "--name-status",
             "--format=%x00%H %P", ref],
            capture_output=True, text=True, check=False,
        )
        if done.returncode != 0:
            return None
        return _parse_first_parent(done.stdout)
```

`governance/act_settings.py`:

```python
def config_home(env: Mapping[str, str]) -> Path:
    """`$XDG_CONFIG_HOME` (absolute only, as required by XDG), otherwise `~/.config`.

    The same rule must be applied by discovery for `act.toml` (M2, Part A notes
    item 11) — a discrepancy would cause draining at only one of the two.
    """
    raw = env.get("XDG_CONFIG_HOME", "")
    return Path(raw) if raw and Path(raw).is_absolute() else Path.home() / ".config"
```

(`from collections.abc import Mapping` in imports.) `node_approval.py` — after `DEBT_SELF_HASH`:
`DEBT_REVIEW_V1 = "review_v1"`.

`tests/conftest.py` — act path isolation for tests outside `act_*` (developer machine with
real binding does not send them to the network; stand product — pre-migration, §10 legacy epoch, same
admission outcome as an empty mode journal would give). `act_*` tests replace `mode_probe` themselves:

```python
@pytest.fixture(autouse=True)
def _act_isolation(monkeypatch: pytest.MonkeyPatch, tmp_path_factory) -> None:
    from governance import act_status, act_trust

    monkeypatch.setattr(act_trust, "BINDING_PATH",
                        tmp_path_factory.getbasetemp() / "no-trust.toml")
    pre = act_status.LivePolicy(act_trust.PRE_MIGRATION, None, None, None, None)
    monkeypatch.setattr(act_status, "mode_probe", lambda state, deps=None: pre)
```

- [ ] **Step 3a: Extract `approve_node._legacy_outcome`** (moved from Task 13, revision b3,
  B3-1: `LegacyProbe` executes FULL old contract through same code, not parallel
  partial check). Old path behavior does not change: `_reconcile_candidate` is built on top of
  clean function with old texts; this is held by existing tests
  `tests/test_governance_approve_node.py` without changes.

`_reconcile_candidate` on top of `_legacy_outcome` — new clean function and its halt type:

```python
@dataclass(frozen=True)
class LegacyHalt:
    """Old path did not establish fact: `text` — former message; `wrap` — via
    `_unresolved` (otherwise former `RuntimeError` with same text)."""

    text: str
    wrap: bool = True


_LEGACY_UNPUBLISHED = "legacy_unpublished"
_LEGACY_UNPINNED = "legacy_unpinned"
_LEGACY_SIGNATURE = "legacy_signature"


def _legacy_outcome(state, ops, dag, op, key, facts) -> LegacyAccepted | Rejected | LegacyHalt:
    """Old code verdict on merged candidate without side effects (Task 12)."""
    pr = op["candidate_pr"]
    published = _snapshot_is_published(state, ops, dag, op, facts.get("headRefOid"))
    if published is None:
        return LegacyHalt(f"proposal composition in PR #{pr} head — object unavailable "
                          "or head not named")
    if not published:
        return Rejected(_LEGACY_UNPUBLISHED,
                        f"в голове PR #{pr} ({facts.get('headRefOid')}) лежат не все узлы "
                        f"снимка заявки ({', '.join(op['nodes'])}), а PR уже закрыт либо "
                        "вмержен: предъявлено человеку было не то, что заявка выносит")
    event = af.merge_event(facts)
    if event.outcome is not Outcome.FOUND or event.value is None:
        return LegacyHalt(f"merge act of candidate-PR #{pr} — {event.detail}")
    pinned = op.get("policy")
    if not pinned:
        return Rejected(_LEGACY_UNPINNED,
                        "request did not pin policy version (old format, §4.6)")
    policy = af.policy_snapshot(ops, pinned_sha=pinned["sha"])
    if policy.outcome is Outcome.UNAVAILABLE:
        return LegacyHalt(f"signature policy for merge of PR #{pr}: {policy.detail}")
    if policy.outcome is Outcome.FORBIDDEN:
        refusal = policy.value
        assert isinstance(refusal, af.PolicyRefusal)
        if refusal.kind == af.POLICY_REFUSAL_SUPERSEDED:
            return Rejected(af.INVALIDATION_POLICY_CHANGED,
                            f"{af.INVALIDATION_POLICY_CHANGED}: {refusal.detail}")
        return LegacyHalt(f"{refusal.detail}. Request {key} alive, merge fact not recorded; "
                          "fix source/environment and retry", wrap=False)
    snapshot = policy.value
    assert isinstance(snapshot, af.PolicySnapshot)
    if snapshot.fingerprint != pinned["fingerprint"]:
        return LegacyHalt(
            f"policy {snapshot.source}: read differs from what request {key} pinned "
            f"(fingerprint {snapshot.fingerprint} ≠ {pinned['fingerprint']}) — substitution or "
            "read path failure; request alive, nothing recorded", wrap=False)
    signature = af.authorized_signature(event.value, snapshot)
    if signature.outcome is Outcome.FORBIDDEN:
        return Rejected(_LEGACY_SIGNATURE, signature.detail)
    return LegacyAccepted(event.value.login, evidence=(event.value, signature.value))


#: Old path refusal texts — same as `_reconcile_candidate` wrote before extraction.
_LEGACY_RAISE = {
    _LEGACY_UNPUBLISHED: "PR #{pr} completed not on request {key} proposal — some of its nodes "
    "were not shown to human. Request invalidated; recovery: new candidate over "
    "same nodes",
    _LEGACY_UNPINNED: "request {key} did not pin policy version — invalidated; "
    "recovery: new candidate over same nodes",
    af.INVALIDATION_POLICY_CHANGED: "{detail}. Request {key} — invalidated; re-establishing "
    "authorization — new candidate over same nodes",
    _LEGACY_SIGNATURE: "{detail}. Request {key} — invalidated; recovery: new "
    "candidate over same nodes, merge with allowlist account will give correct signature",
}
```

Tail of `_reconcile_candidate` after `OPEN` branch (replacing `:1840–1928`):

```python
    event = af.merge_event(facts)
    if published and event.outcome is Outcome.ABSENT:
        al.abandon_request(state, key, f"candidate-PR #{pr} closed without merge — not approved")
        return ApprovalOutcome(...)  # прежний текст без изменений
    verdict = _legacy_outcome(state, ops, dag, op, key, facts)
    if isinstance(verdict, LegacyHalt):
        raise _unresolved(verdict.text) if verdict.wrap else RuntimeError(verdict.text)
    if isinstance(verdict, Rejected):
        al.invalidate_request(state, key, verdict.detail)
        detail = verdict.detail.removeprefix(f"{verdict.code}: ")
        raise RuntimeError(_LEGACY_RAISE[verdict.code].format(pr=pr, key=key, detail=detail))
    merged, authorization = verdict.evidence
    al.record_merge(state, key, merged, authorization)
    return _finalize(state, ops, dag, state.ops[key], key, facts)
```

(`published` is still computed before branching by state; with `published is None` old code
refused before `OPEN` branch — this order is preserved: `_legacy_outcome` repeats it only for
merged PR.) Imports: `from governance.act_check import LegacyAccepted`,
`from governance.act_decision import Rejected`.

`governance/act_envelope.py`, `envelope_refusal` — the single «bytes or pins» check is split into
two with different reasons (revision b4: each check has its own reason, twin checks exactly it):

```python
    if node_self_hash != expected.self_hash:
        return f"node {node}: node bytes changed after approval"
    if dict(upstream_pins) != expected.upstream_pins:
        return f"node {node}: upstream-pins changed after approval"
```

- [ ] **Step 4: Write `act_status`**

```python
"""Node `review/v1` status: base delivery history, delivery verdict, envelope (§9.1).

Node approval is established by first-parent base history (requests and
stops), not the envelope: envelope must match the active event.
Node without `review/v1` event in product under `ACT_MODE=review` is judged by old
predicate ONLY after established old act provenance and admission
of its delivery (§9.1 (a) item 3; revision b1, B1-3). Answer — in steward provider
format: `approved` | `not_approved:<reason>` | `unavailable:<reason>` (O4).
"""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from governance import act_context, act_facts, act_trust, approval_branches, bundle_dag
from governance import bundle_inputs
from governance import node_approval as na
from governance.act_check import LegacyAccepted
from governance.act_decision import Accepted, Rejected
from governance.act_envelope import (
    DeliveredRequest,
    DeliveredStop,
    EnvelopeError,
    History,
    current_event,
    envelope_path,
    envelope_refusal,
    generation_refusal,
    parse_envelope,
    parse_stop,
    stop_path,
)
from governance.act_identity import (
    RequestIdentity,
    head_manifest_refusal,
    manifest_refusal,
    paths_refusal,
)
from governance.act_projection import ProjectionError, self_hash_v
from governance.act_request import ACT_REVIEW_V1, RequestError, manifest_path, parse_manifest
from governance.act_settings import ActSettings, config_home, load_settings
from governance.act_time import Ambiguous, Unavailable
from governance.facts import Outcome as FactOutcome
from governance.frontmatter import split_frontmatter
from governance.ops import Ops
from governance.run_state import RunState

APPROVED = "approved"
REQUEST_BINDING = "request_binding"
Dag = tuple[tuple[str, tuple[str, ...]], ...]
Rows = list[tuple[str, tuple[str, ...], tuple[tuple[str, str], ...]]]


def _rel(state: RunState, fname: str) -> str:
    return f"{state.bundle_dir}/{fname}"


def _node_paths(state: RunState, dag: Dag) -> dict[str, str]:
    return {bundle_dag.node_id(f): _rel(state, f) for f, _ in dag}


def pr_for_merge(ops: Ops, slug: str, merge_commit: str) -> int | Unavailable:
    """The only merged PR whose merge-commit is `merge_commit` (merge and squash)."""
    try:
        prs = ops.prs_containing_commit(slug, merge_commit)
    except RuntimeError as exc:
        return Unavailable(f"PR of merge-commit {merge_commit[:12]}: {exc}")
    found = [p["number"] for p in prs
             if p.get("state") == "MERGED" and p.get("mergeCommit") == merge_commit]
    if len(found) != 1:
        return Unavailable(f"merge-commit {merge_commit[:12]}: PR {found} (need exactly one)")
    return int(found[0])


def _pr_head(ops: Ops, state: RunState, pr: int) -> str | Unavailable:
    try:
        head = ops.pr_facts(state.repo_slug, pr).get("headRefOid")
    except (RuntimeError, OSError, ValueError) as exc:
        return Unavailable(f"head of PR #{pr}: {exc}")
    if not isinstance(head, str) or len(head) != 40:
        return Unavailable(f"head of PR #{pr} not named")
    if ops.rev_parse(state.target_dir, f"{head}^{{commit}}") is None:
        ops.fetch_branch(state.target_dir, f"refs/pull/{pr}/head")  # squash: head вне базы
        if ops.rev_parse(state.target_dir, f"{head}^{{commit}}") is None:
            return Unavailable(f"head of PR #{pr} {head[:12]} not fetched (refs/pull/{pr}/head)")
    return head


# --- история ------------------------------------------------------------------------


def _event(
    ops: Ops, state: RunState, commit: str, status: str, path: str
) -> DeliveredRequest | DeliveredStop | Unavailable | None:
    requests_dir = f"workstreams/{state.ws_id}/approvals/requests/"
    stops_dir = f"workstreams/{state.ws_id}/approvals/stops/"
    if not path.startswith((requests_dir, stops_dir)):
        return None  # envelopes and other — not history events
    where = f"{commit[:12]}:{path}"
    if status != "A":
        return Unavailable(f"{where}: history record changed after delivery ({status})")
    text = ops.show_file(state.target_dir, commit, path)
    if text is None:
        return Unavailable(f"{where}: unreadable")
    if path.startswith(requests_dir):
        try:
            req = parse_manifest(text)
        except RequestError as exc:
            return Unavailable(f"{where}: {exc}")
        if req.ws_id != state.ws_id or manifest_path(req.ws_id, req.request_id) != path:
            return Unavailable(f"{where}: manifest not at its own path")
        # head of approved commit — from PR delivery facts (merge and squash, B1-9)
        pr = pr_for_merge(ops, state.repo_slug, commit)
        if isinstance(pr, Unavailable):
            return pr
        head = _pr_head(ops, state, pr)
        if isinstance(head, Unavailable):
            return head
        return DeliveredRequest(commit, head, req)
    try:
        stop = parse_stop(text)
    except EnvelopeError as exc:
        return Unavailable(f"{where}: {exc}")
    if stop_path(state.ws_id, stop.node, stop.generation) != path:
        return Unavailable(f"{where}: stop not at its own path")
    return DeliveredStop(commit, stop)


def load_history(ops: Ops, state: RunState, base_ref: str) -> History | Unavailable:
    """Delivered requests and stops by first-parent of base, oldest first."""
    rows = ops.first_parent_changes(state.target_dir, base_ref)
    if rows is None:
        return Unavailable(f"history {base_ref}: first-parent not read")
    events: list[DeliveredRequest | DeliveredStop] = []
    for commit, _parents, changes in rows:
        for status, path in changes:
            event = _event(ops, state, commit, status, path)
            if isinstance(event, Unavailable):
                return event
            if event is not None:
                events.append(event)
    return tuple(events)


# --- dependencies and delivery verdict ---------------------------------------------


@dataclass(frozen=True)
class Deps:
    """External reads of act path; tests replace entirely."""

    readers: Any
    binding: Any  # act_trust.Binding | None | Unavailable
    journal: Callable[[Any, Any], Any]  # (readers, binding) -> Journal | Unavailable
    creds: tuple[act_trust.Credential, ...]
    gh: Any
    now: Callable[[], datetime]
    sleep: Callable[[float], None]
    settings: ActSettings | None


def real_deps(state: RunState, env: Mapping[str, str] | None = None) -> Deps:
    """Live dependencies: binding, anonymous REST, agent profile, journal (R-5)."""
    env = dict(os.environ) if env is None else env
    agent = Path(env.get("REVIEW_GH_CONFIG_DIR") or Path.home() / ".config" / "review")
    merge = Path(env["MERGE_GH_CONFIG_DIR"]) if env.get("MERGE_GH_CONFIG_DIR") else None
    state_home = Path(env.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")

    def journal(readers: Any, binding: act_trust.Binding) -> Any:
        from governance import act_journal

        return act_journal.journal_for(
            state_home=state_home,
            run_id=state.run_id,
            reread=lambda: act_trust.read_trust_snapshot(readers.anon, binding),
            env=env,
            policy_repository_id=binding.approval_policy_repository_id,
        )

    binding = act_trust.load_binding()
    # Task 11c (C-1, executed after this task): `journal_for(..., binding=binding)` —
    # journal re-reads snapshot with decision transport (R-23); transport built by `load_trust`.
    return Deps(
        readers=act_trust.default_readers(),
        binding=binding,
        journal=journal,
        creds=act_trust.credentials(env, agent_dir=agent, merge_dir=merge),
        gh=act_facts.gh_transport(agent) if isinstance(binding, act_trust.Binding) else None,
        now=lambda: datetime.now(UTC).replace(microsecond=0),
        sleep=time.sleep,
        settings=load_settings(config_home(env)),
    )


class Decider:
    """Delivery verdict of request from history; trust loaded once.

    Memoized by full request identity (`RequestIdentity` + merge-commit),
    not by commit: one commit can deliver multiple manifests (B1-2).
    Before steward verdict — identity and binding (B1-1): manifest names this
    request of this workstream of product of run, its nodes and paths — from run DAG,
    same bytes in approved head, upstream-pins = direct inputs in head.
    """

    def __init__(self, state: RunState, ops: Ops, deps: Deps, dag: Dag, *,
                 trust: act_trust.Trust | None = None, journal: Any = None) -> None:
        self.state, self.ops, self.deps, self.dag = state, ops, deps, dag
        self.paths = _node_paths(state, dag)
        self._trust: act_trust.Trust | Unavailable | None = trust
        self._journal = journal
        self._memo: dict[tuple[str, ...], Any] = {}

    @property
    def journal(self) -> Any:
        """Perimeter journal on which trust is loaded (after `trust()`)."""
        return self._journal

    def trust(self) -> act_trust.Trust | Unavailable:
        """Trusted context — once per call (items 1–5 Task 12a)."""
        if self._trust is None:
            binding = self.deps.binding
            if binding is None:
                self._trust = Unavailable("no trust root binding (§6.1 item 1)")
            elif isinstance(binding, Unavailable):
                self._trust = binding
            else:
                journal = self.deps.journal(self.deps.readers, binding)
                if isinstance(journal, Unavailable):
                    self._trust = journal
                else:
                    self._journal = journal
                    self._trust = act_trust.load_trust(
                        self.deps.readers, binding, journal, creds=self.deps.creds
                    )
        return self._trust

    def _head_hashes(self, event: DeliveredRequest) -> dict[str, str] | Unavailable:
        hashes: dict[str, str] = {}
        for entry in event.request.nodes.values():
            text = self.ops.show_file(self.state.target_dir, event.head_sha, entry.path)
            if text is None:
                return Unavailable(f"{entry.path} in {event.head_sha[:12]} unreadable")
            try:
                hashes[entry.path] = self_hash_v(text, ACT_REVIEW_V1)
            except ProjectionError as exc:
                return Unavailable(str(exc))
        return hashes

    def _binding(self, event: DeliveredRequest, ident: RequestIdentity) -> Any:
        """`Rejected(REQUEST_BINDING)` — установленное несовпадение; `Unavailable`; `None`."""
        req = event.request
        identity = manifest_refusal(req, ident) or paths_refusal(req, self.paths)
        if identity is not None:
            return Rejected(REQUEST_BINDING, identity)
        delivered = self.ops.show_file(self.state.target_dir, event.merge_commit,
                                       ident.manifest_path)
        head = self.ops.repo_file_fact(self.state.repo_slug, event.head_sha,
                                       ident.manifest_path)
        if delivered is None or head.outcome is FactOutcome.UNAVAILABLE:
            return Unavailable(f"manifest {req.request_id}: not read ({head.detail})")
        copy = head_manifest_refusal(
            head.value if head.outcome is FactOutcome.FOUND else None, delivered)
        if copy is not None:
            return Rejected(REQUEST_BINDING, copy)
        for node in req.nodes:
            fact = bundle_inputs.direct_blobs(self.state, self.ops, self.dag, node,
                                              event.head_sha)
            if fact.outcome is FactOutcome.FORBIDDEN:
                return Rejected(REQUEST_BINDING, f"direct inputs {node}: {fact.detail}")
            if fact.outcome is not FactOutcome.FOUND or fact.value is None:
                return Unavailable(f"direct inputs {node} in {event.head_sha[:12]}: {fact.detail}")
            if dict(req.upstream_pins[node]) != fact.value:
                return Rejected(REQUEST_BINDING, f"upstream-pins {node} ≠ direct inputs in head")
        return None

    def __call__(self, event: DeliveredRequest) -> Any:
        ident = RequestIdentity(self.state.repo_slug, self.state.ws_id,
                                event.request.request_id)
        key = (*ident.memo_key, event.merge_commit)
        if key not in self._memo:
            self._memo[key] = self._decide(event, ident)
        return self._memo[key]

    def _decide(self, event: DeliveredRequest, ident: RequestIdentity) -> Any:
        refused = self._binding(event, ident)
        if refused is not None:
            return refused
        trust = self.trust()
        if isinstance(trust, Unavailable):
            return trust
        pr = pr_for_merge(self.ops, self.state.repo_slug, event.merge_commit)
        if isinstance(pr, Unavailable):
            return pr
        outcome, delivery = act_context.delivery_verdict(
            self.deps.readers, trust, self._journal,
            product=self.state.repo_slug, pr=pr,
            paths=sorted(e.path for e in event.request.nodes.values()),
            request=event.request, request_act=ACT_REVIEW_V1, head_sha=event.head_sha,
            facts_transport=self.deps.gh, self_hashes=lambda: self._head_hashes(event),
            legacy=None,
        )
        if delivery is not None and delivery.merge_commit != event.merge_commit:
            return Unavailable(f"PR #{pr} delivered {delivery.merge_commit}, not {event.merge_commit}")
        return outcome

    def legacy(self, pr: int, contract: Callable[[], Any]) -> Any:
        """Admission of old delivery (`request=None`): before activation — RESULT
        of old check `contract()` (`LegacyAccepted` | `Rejected` | `Unavailable`),
        never unconditional `LegacyAccepted` (revision b2, B2-1)."""
        trust = self.trust()
        if isinstance(trust, Unavailable):
            return trust
        outcome, _ = act_context.delivery_verdict(
            self.deps.readers, trust, self._journal, product=self.state.repo_slug, pr=pr,
            paths=[], request=None, request_act=None, head_sha="",
            facts_transport=self.deps.gh, self_hashes=lambda: {}, legacy=contract,
        )
        return outcome


# --- provenance of old approval (§9.1 (a) item 3) ----------------------------------

LEGACY_CONTRACT = "legacy_contract"
#: Old act failure codes — one per check (revision b3: twin checks
#: exactly its own code, input constructed so all previous checks pass).
NO_EDIT, NOT_SIGNATURE = "legacy_no_edit", "legacy_not_signature_commit"
NOT_VIA_PR, NOT_FINALIZE = "legacy_signature_not_pr", "legacy_signature_not_finalize"
FOREIGN_WS, NO_CANDIDATE = "legacy_foreign_workstream", "legacy_no_candidate"
CANDIDATE_NOT_MERGED = "legacy_candidate_not_merged"
CANDIDATE_MERGER, CANDIDATE_TIME = "legacy_candidate_merger", "legacy_candidate_time"
NOT_IN_CANDIDATE = "legacy_node_not_in_candidate"
NO_LEDGER, LEDGER_CANDIDATE = "legacy_no_ledger_record", "legacy_ledger_other_candidate"
LEDGER_NODE = "legacy_ledger_node_absent"
NOT_PENDING, BYTES = "legacy_not_pending", "legacy_bytes"
HASH_FIELD, PINS = "legacy_hash_field", "legacy_pins"
#: Old code codes (`approve_node._legacy_outcome`): snapshot publication,
#: pinned policy, signature by former allowlist.
OLD_CODES = ("legacy_unpublished", "legacy_unpinned", "policy_changed", "legacy_signature")
_CANDIDATE = re.compile(r"spec/(?P<ws>.+)-approve-(?P<w>\d+)-(?P<k>\d+)-(?P<a>\d+)")


def candidate_identity(branch: str) -> tuple[str, str] | None:
    """`(ws_id, request_key)` of candidate branch; form verified by circular
    substitution into SSOT template (`approval_branches.candidate_branch`)."""
    m = _CANDIDATE.fullmatch(branch)
    if m is None:
        return None
    w, k, a = int(m["w"]), int(m["k"]), int(m["a"])
    if approval_branches.candidate_branch(m["ws"], w, k, a) != branch:
        return None
    return m["ws"], f"approve-{w}-{k}-{a}"


def legacy_contract_refusal(candidate_text: str, base_text: str) -> tuple[str, str] | None:
    """Byte part of old contract (checks 3–4 of `_verify_nodes_in_base`):
    node was `approval_pending` in candidate; own bytes in base — those that
    were submitted, and hash field equals them; signature pins — submission pins. `(code, detail)`."""
    cand, _ = split_frontmatter(candidate_text)
    base, _ = split_frontmatter(base_text)
    if cand.get("status") != na.STATUS_APPROVAL_PENDING:
        return NOT_PENDING, "node was not pending approval in candidate (approval_pending)"
    recomputed = na.self_hash(base_text)
    if na.self_hash(candidate_text) != recomputed:
        return BYTES, "node bytes in base ≠ those submitted in candidate"
    if base.get(na.SELF_HASH_KEY) != recomputed:
        return HASH_FIELD, f"{na.SELF_HASH_KEY} ≠ recomputed base bytes"
    if dict(cand.get("upstream_hashes") or {}) != dict(base.get("upstream_hashes") or {}):
        return PINS, "signature pins ≠ submission pins"
    return None


def _no(code: str, detail: str) -> str:
    return f"not_approved:{code}:{detail}"


class LegacyProbe:
    """Node without `review/v1` event in `review` product: prove old act IN FULL.

    Chain (plan executor decision R-9, mechanism; rule — spec), each
    link — its own code: last edit of node file in first-parent base — record
    of ITS current signature; its PR — finalize of old run workstream request;
    request candidate merged by this account at this time; node — among candidate
    files; request record in run ledger names this candidate and this
    node. Verdict `legacy` admission (`Decider.legacy`) — FULL old contract:
    byte part (`legacy_contract_refusal`) and `approve_node._legacy_outcome`
    (published snapshot, pinned `approval-policy-source/v1`, its
    fingerprint, `authorized_signature` of merger by former allowlist; revision b3,
    B3-1). No pin or policy — refusal/`unavailable`, never `approved`.
    """

    def __init__(self, state: RunState, ops: Ops, base_ref: str,
                 decide_legacy: Callable[[int, Callable[[], Any]], Any], dag: Dag) -> None:
        self.state, self.ops, self.base_ref, self.dag = state, ops, base_ref, dag
        self.decide_legacy = decide_legacy
        self._rows: Rows | None = None

    def _changes(self) -> Rows | None:
        if self._rows is None:
            self._rows = self.ops.first_parent_changes(self.state.target_dir, self.base_ref)
        return self._rows

    def __call__(self, node_path: str, text: str) -> str:
        meta = split_frontmatter(text)[0]
        by, at = meta.get("approved_by"), meta.get("approved_at")
        rows = self._changes()
        if rows is None:
            return "unavailable:base history not read"
        commit = next((c for c, _p, ch in reversed(rows)
                       if any(path == node_path for _s, path in ch)), None)
        if commit is None:
            return _no(NO_EDIT, "no node edit in base history")
        signed = self.ops.show_file(self.state.target_dir, commit, node_path)
        signed_meta = split_frontmatter(signed)[0] if signed is not None else {}
        if (signed_meta.get("status"), signed_meta.get("approved_by"),
                signed_meta.get("approved_at")) != (na.STATUS_APPROVED, by, at):
            return _no(NOT_SIGNATURE, "last node edit — not its signature")
        return self._candidate(node_path, text, commit, str(by), str(at))

    def _finalize_branch(self, commit: str) -> str:
        """Branch of finalize-PR that merged signature commit; `unavailable:`/`not_approved:`."""
        slug = self.state.repo_slug
        try:
            prs = self.ops.prs_containing_commit(slug, commit)
        except RuntimeError as exc:
            return f"unavailable:PR of signature commit {commit[:12]}: {exc}"
        merged = [p["number"] for p in prs
                  if p.get("state") == "MERGED" and p.get("mergeCommit") == commit]
        if not merged:
            return _no(NOT_VIA_PR, "signature not committed via merged PR")
        if len(merged) > 1:
            return f"unavailable:signature commit is merge-commit of PR {merged}"
        facts = self.ops.brief_pr_fact(slug, int(merged[0]))
        if facts.outcome is not FactOutcome.FOUND or facts.value is None:
            return f"unavailable:signature PR #{merged[0]}: {facts.detail}"
        if not approval_branches.is_finalize(facts.value.head_ref):
            return _no(NOT_FINALIZE, f"signature not committed via finalize-PR (#{merged[0]})")
        return facts.value.head_ref

    def _candidate(self, node_path: str, text: str, commit: str, by: str, at: str) -> str:
        slug = self.state.repo_slug
        branch = self._finalize_branch(commit)
        if branch.startswith(("unavailable:", "not_approved:")):
            return branch
        candidate_branch = branch.removesuffix(approval_branches.finalize_suffix())
        ident = candidate_identity(candidate_branch)
        if ident is None or ident[0] != self.state.ws_id:
            return _no(FOREIGN_WS, f"finalize not of workstream {self.state.ws_id} "
                                   f"request ({candidate_branch})")
        key = ident[1]
        try:
            candidate = self.ops.find_pr(slug, candidate_branch, any_state=True)
            facts_c = self.ops.pr_facts(slug, candidate) if candidate is not None else {}
        except RuntimeError as exc:
            return f"unavailable:candidate {candidate_branch}: {exc}"
        if candidate is None:
            return _no(NO_CANDIDATE, f"no candidate-PR {candidate_branch}")
        if facts_c.get("state") != "MERGED":
            return _no(CANDIDATE_NOT_MERGED, f"candidate #{candidate} not merged")
        if (facts_c.get("mergedBy") or {}).get("login") != by:
            return _no(CANDIDATE_MERGER, f"candidate #{candidate} not merged by {by}")
        if facts_c.get("mergedAt") != at:
            return _no(CANDIDATE_TIME, f"candidate #{candidate} merge not at {at}")
        offered = self._offered(candidate, node_path)
        if offered.startswith(("unavailable:", "not_approved:")):
            return offered
        op = self.state.ops.get(key)
        if op is None:
            return _no(NO_LEDGER, f"run ledger has no request {key} — cannot pin old "
                                  "policy")
        if op.get("candidate_pr") != candidate:
            return _no(LEDGER_CANDIDATE, f"ledger request {key} — candidate "
                                         f"#{op.get('candidate_pr')}, not #{candidate}")
        node = bundle_dag.node_id(node_path.rsplit("/", 1)[-1])
        if node not in op.get("nodes", ()):
            return _no(LEDGER_NODE, f"ledger request {key} did not submit node {node}")
        return self._verdict(candidate, by, offered, text, op, key, facts_c)

    def _verdict(self, candidate: int, by: str, offered: str, text: str, op: Mapping,
                 key: str, facts_c: Mapping) -> str:
        from governance import approve_node as an  # lazy: approve_node calls act_status

        def contract() -> Any:
            refusal = legacy_contract_refusal(offered, text)
            if refusal is not None:
                return Rejected(*refusal)
            got = an._legacy_outcome(self.state, self.ops, self.dag, dict(op), key,
                                     dict(facts_c))
            return Unavailable(got.text) if isinstance(got, an.LegacyHalt) else got

        verdict = self.decide_legacy(candidate, contract)
        if isinstance(verdict, LegacyAccepted):
            return APPROVED  # old code account = `by`: `_legacy_outcome` takes it from facts_c
        if isinstance(verdict, Rejected):
            own = verdict.code.startswith("legacy_") or verdict.code in OLD_CODES
            return _no(verdict.code if own else f"legacy_admission:{verdict.code}",
                       verdict.detail or verdict.code)
        return f"unavailable:{getattr(verdict, 'reason', type(verdict).__name__)}"

    def _offered(self, candidate: int, node_path: str) -> str:
        """Node text in candidate head — only if node is among candidate files."""
        files = self.ops.brief_pr_fact(self.state.repo_slug, candidate)
        if files.outcome is not FactOutcome.FOUND or files.value is None:
            return f"unavailable:files of candidate #{candidate}: {files.detail}"
        if node_path not in {path for path, _change in files.value.files}:
            return _no(NOT_IN_CANDIDATE, f"node not from candidate #{candidate}")
        head = _pr_head(self.ops, self.state, candidate)
        if isinstance(head, Unavailable):
            return f"unavailable:{head.reason}"
        offered = self.ops.show_file(self.state.target_dir, head, node_path)
        if offered is None:
            return f"unavailable:node in candidate head {head[:12]} unreadable"
        return offered


# --- node status -------------------------------------------------------------------


class Statuses:
    """Node statuses of one snapshot; memoized per node (recursion by upstream)."""

    def __init__(
        self, *, dag: Dag, ws_id: str, history: History | Unavailable,
        node_path: Callable[[str], str], text_of: Callable[[str], str | None],
        blobs_of: Callable[[str], Mapping[str, str] | Unavailable],
        decide: Callable[[DeliveredRequest], Any],
        legacy: Callable[[str, str], str],
    ) -> None:
        self.dag, self.ws_id, self.history = dag, ws_id, history
        self.node_path, self.text_of, self.blobs_of = node_path, text_of, blobs_of
        self.decide, self.legacy = decide, legacy
        self._memo: dict[str, str] = {}

    def of(self, node: str) -> str:
        """Provider answer for node."""
        if node not in self._memo:
            self._memo[node] = self._compute(node)
        return self._memo[node]

    def is_review(self, node: str) -> bool:
        """Node has `review/v1` event in history (unknown — also yes)."""
        if isinstance(self.history, Unavailable):
            return True
        return current_event(self.history, node) is not None

    def _upstreams(self, node: str) -> tuple[str, ...]:
        for fname, ups in self.dag:
            if bundle_dag.node_id(fname) == node:
                return ups
        return ()

    def _stopped(self, node: str) -> bool:
        if isinstance(self.history, Unavailable):
            return False
        return isinstance(current_event(self.history, node), DeliveredStop)

    def _legacy(self, node: str) -> str:
        text = self.text_of(self.node_path(node))
        pins = self.blobs_of(node)
        if text is None:
            return "not_approved:no node file"
        if isinstance(pins, Unavailable):
            return f"unavailable:{pins.reason}"
        debt = na.node_debt(node, text, dict(pins))
        if debt is not None:
            return f"not_approved:{debt.kind}"
        return self.legacy(self.node_path(node), text)

    def _compute(self, node: str) -> str:
        if isinstance(self.history, Unavailable):
            return f"unavailable:{self.history.reason}"
        current = current_event(self.history, node)
        if current is None:
            return self._legacy(node)
        broken = generation_refusal(self.history, node)
        if broken is not None:
            return f"not_approved:{broken}"
        if isinstance(current, DeliveredStop):
            return f"not_approved:stopped:g{current.stop.generation}"
        verdict = self.decide(current)
        if isinstance(verdict, (Unavailable, Ambiguous)):
            return f"unavailable:{verdict.reason}"
        if not isinstance(verdict, Accepted):
            return f"not_approved:act:{getattr(verdict, 'code', type(verdict).__name__)}"
        refusal = self._envelope(node, current, verdict.review_id)
        if refusal is not None:
            return refusal
        for up in self._upstreams(node):
            status = self.of(up)
            if status.startswith("unavailable:"):
                return f"unavailable:upstream:{up}"
            if status != APPROVED:
                kind = "upstream_stopped" if self._stopped(up) else "upstream"
                return f"not_approved:{kind}:{up}"
        return APPROVED

    def _envelope(self, node: str, current: DeliveredRequest, review_id: str) -> str | None:
        text = self.text_of(self.node_path(node))
        if text is None:
            return "not_approved:нет файла узла"
        raw = self.text_of(envelope_path(self.ws_id, node))
        try:
            env = parse_envelope(raw) if raw is not None else None
            own = self_hash_v(text, ACT_REVIEW_V1)
        except (EnvelopeError, ProjectionError) as exc:
            return f"not_approved:{exc}"
        pins = self.blobs_of(node)
        if isinstance(pins, Unavailable):
            return f"unavailable:{pins.reason}"
        assert not isinstance(self.history, Unavailable)
        refusal = envelope_refusal(env, self.history, node, own, pins, review_id)
        return None if refusal is None else f"not_approved:{refusal}"


def _blobs(state: RunState, ops: Ops, dag: Dag, ref: str | None):
    def read(node: str) -> Mapping[str, str] | Unavailable:
        fact = bundle_inputs.direct_blobs(state, ops, dag, node, ref)
        if fact.outcome is not FactOutcome.FOUND or fact.value is None:
            return Unavailable(f"прямые входы {node}: {fact.detail}")
        return fact.value

    return read


def _statuses(state: RunState, ops: Ops, dag: Dag, live: LivePolicy, deps: Deps, *,
              text_of: Callable[[str], str | None], ref: str | None,
              snapshot: str) -> Statuses:
    """`snapshot` — единственный снимок базы для истории и provenance старого акта (d3);
    `ref` — входы узлов (`None` — рабочее дерево S4), `text_of` — байты узлов."""
    decider = Decider(state, ops, deps, dag, trust=live.trust, journal=live.journal)
    paths = _node_paths(state, dag)
    return Statuses(
        dag=dag, ws_id=state.ws_id, history=load_history(ops, state, snapshot),
        node_path=paths.__getitem__, text_of=text_of, blobs_of=_blobs(state, ops, dag, ref),
        decide=decider, legacy=LegacyProbe(state, ops, snapshot, decider.legacy, dag),
    )


def statuses_at_base(state: RunState, ops: Ops, dag: Dag, live: LivePolicy,
                     deps: Deps | None = None, *, ref: str | None = None) -> Statuses:
    """Статусы по базе для гейта доставки и предложений (`read_dag_state`).

    Только для продукта в `review` (`live.mode`); иначе путь старый (§10). `ref` — снимок
    базы вместо локальной ветки (SHA от `fresh_base`, d3): им читаются история, provenance,
    байты и входы узлов — всё."""
    base = ref or state.base_ref or "master"
    return _statuses(state, ops, dag, live, deps or real_deps(state),
                     text_of=lambda path: ops.show_file(state.target_dir, base, path),
                     ref=base, snapshot=base)


# --- current product mode (§10; revision b1, B1-5) --------------------------


@dataclass(frozen=True)
class LivePolicy:
    """Текущая активация открытой эпохи, её набор и режим продукта (живое правило §6)."""

    mode: str  # act_trust.PRE_MIGRATION | "merge" | "review"
    trust: Any  # act_trust.Trust
    journal: Any
    activation: Any  # act_check.ActivationView
    policy: Any  # act_policy.PolicySet


def live_policy(state: RunState, deps: Deps) -> LivePolicy | Unavailable:
    """Режим продукта сейчас по истории режима (`act_trust.product_mode`).

    Нет привязки, удалённая запись, откат `review → merge`, недочитанная
    нужная история — `Unavailable`, а не legacy (§6.1, §10; ревизия b1)."""
    if deps.binding is None:
        return Unavailable("нет привязки корня доверия /etc/df/trust.toml (§6.1 п. 1) — "
                           "режим продукта не установлен")
    if isinstance(deps.binding, Unavailable):
        return deps.binding
    journal = deps.journal(deps.readers, deps.binding)
    if isinstance(journal, Unavailable):
        return journal
    trust = act_trust.load_trust(deps.readers, deps.binding, journal, creds=deps.creds)
    if isinstance(trust, Unavailable):
        return trust
    now = deps.now()
    anchors = act_trust.load_anchor_times(deps.readers.anon, trust, now)  # 11c: (trust, now)
    loaded = act_trust.load_ranges(deps.readers.anon, trust, anchors, now, journal)  # 11c: (trust, …)
    if isinstance(loaded, Unavailable):
        return loaded
    ranges, sets = loaded
    mode = act_trust.product_mode(trust, ranges, sets, state.repo_slug, now)
    if isinstance(mode, Unavailable):
        return mode
    current = act_trust.current_activation(trust, ranges)
    if isinstance(current, Unavailable):
        return current
    policy = sets.get(current.merge_commit, Unavailable("набор текущей активации не прочитан"))
    if isinstance(policy, Unavailable):
        return policy
    return LivePolicy(mode, trust, journal, current, policy)


def mode_probe(state: RunState, deps: Deps | None = None) -> LivePolicy | Unavailable:
    """Единая точка «режим продукта сейчас» для путей вне `act_*` (гейты, DAG, создание).

    Тесты вне `act_*` подменяют её на `PRE_MIGRATION` (`tests/conftest.py`)."""
    return live_policy(state, deps or real_deps(state))


@contextmanager
def fresh_base(state: RunState, ops: Ops) -> Iterator[tuple[str, Ops] | Unavailable]:
    """Свежий изолированный снимок базы продукта для проверки допуска (ревью d2–d5):
    `(SHA ветки <base> репозитория state.repo_slug, Ops чтений из снимка)` или
    `Unavailable`. Снимок — временный репозиторий (`Ops.snapshot_open`): живёт до конца
    блока `with`, то есть до конца всех чтений проверки, затем удаляется — и при
    исключении. Все чтения проверки идут через отданные `Ops` и этот SHA."""
    base = state.base_ref or "master"
    fact = ops.snapshot_open(state.target_dir, state.repo_slug, base)
    if fact.outcome is not FactOutcome.FOUND or fact.value is None:
        yield Unavailable(f"снимок {state.repo_slug}@{base}: {fact.detail}")
        return
    repo = fact.value
    try:
        yield repo.sha, ops.snapshot_reader(repo)
    finally:
        ops.snapshot_close(repo)


def noop_refusal(state: RunState, ops: Ops, dag: Dag, nodes: Iterable[str] | None = None,
                 deps: Deps | None = None) -> str | None:
    """Почему успех без полного пути не допускается, или `None` (решение владельца 01.11).

    Любой успешный ранний выход — бесследный no-op §I5, повтор шага по сохранённому
    результату, переход волны по завершённой заявке, возврат уже доставленного PR — для
    продукта в `review` требует актуального допуска: каждый названный узел (`None` — все узлы
    DAG) с событием `review/v1` — `approved` по `statuses_at_base` на свежем снимке базы
    продукта (доверенный контекст, §9.1). Режим не установлен, снимок не получен, узел не
    `approved` или статус недоступен — причина (fail closed); продукт не в `review` —
    `None`, прежние правила. Все чтения — внутри `with fresh_base(...)`, через `Ops` снимка. Цена — квота С-1."""
    live = mode_probe(state, deps)
    if isinstance(live, Unavailable):
        return f"режим акта продукта: {live.reason}"
    if live.mode != "review":
        return None
    with fresh_base(state, ops) as snapshot:  # d2–d5: изолированный свежий снимок продукта
        if isinstance(snapshot, Unavailable):
            return f"свежая база: {snapshot.reason}"
        ref, reader = snapshot
        statuses = statuses_at_base(state, reader, dag, live, deps, ref=ref)
        wanted = None if nodes is None else set(nodes)
        for fname, _upstreams in dag:
            node = bundle_dag.node_id(fname)
            if (wanted is not None and node not in wanted) or not statuses.is_review(node):
                continue
            verdict = statuses.of(node)
            if verdict != APPROVED:
                return f"узел {node}: {verdict}"
    return None


# --- гейты steward (R-10) -----------------------------------------------------------


def _gate_statuses(state: RunState, ops: Ops, dag: Dag, deps: Deps,
                   live: LivePolicy) -> dict[str, str]:
    worktree = Path(state.target_dir)

    def text_of(path: str) -> str | None:
        file = worktree / path
        return file.read_text(encoding="utf-8") if file.is_file() else None

    st = _statuses(state, ops, dag, live, deps, text_of=text_of, ref=None,
                   snapshot=state.base_ref or "master")
    paths = _node_paths(state, dag)
    return {node: st.of(node) for node, path in paths.items() if (worktree / path).is_file()}


def gate_run(
    state: RunState, ops: Ops, dag: Dag, *, candidate: bool, out: Path,
    deps: Deps | None = None,
) -> tuple[str, str | None] | Unavailable:
    """Режим `gate-check` по режиму продукта (R-10) и файл провайдера (§12 п. 3)."""
    live = mode_probe(state, deps)
    if isinstance(live, Unavailable):
        return live
    if live.mode != "review":
        return "legacy", None  # PRE_MIGRATION или merge — старый читатель (§10)
    rc, digest = ops.gate_snapshot_digest(state.target_dir, state.bundle_dir, candidate=candidate)
    if rc != 0 or not digest.startswith("sha256:"):
        return Unavailable(f"gate-check --print-snapshot-digest: код {rc}: {digest}")
    nodes = _gate_statuses(state, ops, dag, deps or real_deps(state), live)
    out.write_text(
        json.dumps({"snapshot_digest": digest, "nodes": nodes}, sort_keys=True),
        encoding="utf-8",
    )
    return "review", str(out)
```

- [ ] **Step 5: Wire the readers**

`governance/approve_node.py`, `read_dag_state` — before the node loop:

```python
    from governance import act_status

    live = act_status.mode_probe(state)
    if isinstance(live, Unavailable):
        return DagState(None, unresolved=f"режим акта продукта: {live.reason}")
    statuses = (act_status.statuses_at_base(state, ops, dag, live)
                if live.mode == "review" else None)
```

and in the loop instead of the unconditional `na.node_debt(...)`:

```python
        if statuses is not None:
            verdict = statuses.of(node)
            if verdict.startswith("unavailable:"):
                return DagState(None, unresolved=verdict)
            if verdict != act_status.APPROVED:
                debts.append(_review_debt(node, texts[node], verdict))
            continue
```

```python
def _review_debt(node: str, text: str, verdict: str) -> na.NodeDebt:
    """Долг узла в продукте `review`: причина — ответ статуса, процедура — новая заявка."""
    status = split_frontmatter(text)[0].get("status")
    return na.NodeDebt(
        node, status, na.DEBT_REVIEW_V1, verdict.removeprefix("not_approved:"),
        f"--approve-node {node} (заявка review/v1: approve человека по head)",
    )
```

`_require_upstream_ready` — same approach (new Part B checks; registry —
`approve_node._require_upstream_ready#mode_unset|upstream_unavailable|upstream_not_approved`):

```python
    from governance import act_status

    live = act_status.mode_probe(state)
    if isinstance(live, Unavailable):
        raise _unresolved(f"режим акта продукта (upstream {node_id}): {live.reason}")
    statuses = (act_status.statuses_at_base(state, ops, dag, live)
                if live.mode == "review" else None)
    for up in _upstreams(dag, node_id):
        text = _base_text(ops, state, _filename(dag, up))
        if statuses is not None:
            verdict = statuses.of(up)
            if verdict.startswith("unavailable:"):
                raise _unresolved(f"upstream {up} узла {node_id}: {verdict}")
            if verdict != act_status.APPROVED:
                raise RuntimeError(f"upstream {up} не одобрен (review/v1): "
                                   f"{_review_debt(up, text, verdict).reason}")
            continue
        debt = na.node_debt(  # прежний код без изменений
            up,
            text,
            _base_upstream_blobs(ops, state, dag, up),
            awaiting_merge_pr=_pr_awaiting_merge(state, up),
        )
        ...  # прежние `continue` / `RuntimeError` без изменений
```

In words: one `mode_probe`; `Unavailable` → `_unresolved`;
`review` — `statuses_at_base(...).of(up)`: `approved` — ready, `unavailable:*` — `_unresolved`,
other — former `RuntimeError` with `_review_debt(...).reason`; `PRE_MIGRATION`/`merge` — former
`node_debt`. `from governance.act_time import Unavailable` — add to module imports. For a product before
migration and in `merge` mode history is not read (`first_parent_changes` is not called) — `Ops` stubs in existing
tests (`tests/test_governance_task_bridge.py:366` `_StubOps` and subclasses) do not change; this is
verified by the full Step 6 run, and the entire class — by the static traversal
`tests/test_act_gate.py::test_new_ops_surface_reached_only_behind_mode_probe` (revision b1,
B1-8 as class B1-7): new Part B `Ops` methods (`first_parent_changes`, `pr_body_fact`,
`gate_snapshot_digest`) are called only from `governance/act_*`, while `statuses_at_base`/
`load_history`/`Decider` outside `act_*` — only below the **unconditional** `mode_probe` of the same function
(top-level body statement, not a branch of `if`/loop/`try`/lambda; revision b2). Why order
and unconditionality suffice: `mode_probe` outside `act_*` — the only point replaced by
`tests/conftest.py`; if it ran first and returned `PRE_MIGRATION`, all three places
(`_propose`, `read_dag_state`, `_require_upstream_ready`) per the listings branch on
`live.mode == "review"` before reading history.

`governance/runner.py`, `_step_gate` — instead of `act_mode="legacy"` from Task 11:

```python
    from governance import act_status
    from governance.act_time import Unavailable

    gate = act_status.gate_run(
        state, ops, _wave_dag(), candidate=True,
        out=run_dir(state.run_id) / "node-status-s4.json",
    )
    if isinstance(gate, Unavailable):
        (run_dir(state.run_id) / "gate-findings.txt").write_text(
            f"error GC-ACT-UNAVAILABLE(devtools): режим акта не установлен — {gate.reason}\n",
            encoding="utf-8",
        )
        state.status = "stopped_gate"
        save(state)
        return False
    act_mode, provider = gate
    rc, output = ops.gate_check_candidate(
        state.target_dir, state.bundle_dir, profile_arg, act_mode=act_mode,
        node_status=provider,
    )
```

`_step_s8` — same with `candidate=False`, file `node-status-s8.json`; unavailability — `print`
the reason and `return False` (step is resumable, like other S8 stops):

```python
    if isinstance(gate, Unavailable):
        print(f"S8: режим акта не установлен — {gate.reason}; шаг остановлен (resumable)")
        return False
```

`governance/task_bridge.py`, `_canonical_dag_hash` — B-1 (owner decision 01.11), part (1):
`approvals/` bytes as optimization. The `approvals/` directory — **from workstream identity**, via the producer path
(`act_envelope.envelope_path`), not from `bundle_dir` (revision b2, B2-2: with `--bundle-dir spec`
`base.parent / "approvals"` would read `<repo>/approvals/`). The signature gets keyword parameter
`ws_id: str | None = None`; `_content_anchor(..., *, ws_id=None)` forwards it; calls
`task_bridge.py:2585` and `:4510` pass `ws_id=state.ws_id`, call `:2333` (inside
`_delivered_content_anchor`) — without it (see below). After the node loop, before source paths:

```python
    acted = False
    if ws_id is not None:
        approvals = Path(target_dir) / PurePosixPath(envelope_path(ws_id, "_")).parent
        if approvals.is_dir():
            for path in sorted(p for p in approvals.rglob("*") if p.is_file()):
                rel = path.relative_to(approvals).as_posix()
                lines.append(f"approvals {rel} {blob_sha1_bytes(path.read_bytes())}")
                acted = True
```

and at the end — `version = _CANON_VERSION_ACT if acted else _CANON_VERSION` (`_CANON_VERSION_ACT =
"v3"`): the value with `approvals/` bytes — a new canonicalization epoch, incomparable with `v2`
(`_comparable_anchors` is already set up this way). `_delivered_content_anchor` builds the shadow tree only
from DAG head-commit files and does not pass `ws_id`: for a product in `review` its value is `v2`,
current — `v3`, comparison — `comparison: unavailable` (the same documented fail-open as when
head is unavailable), not a false "content unchanged". Import: `from governance.act_envelope import
envelope_path`, `PurePosixPath` — already in the module.

(the `_canonical_dag_hash` docstring is extended with a paragraph: "`review/v1`: bytes of all files
`workstreams/<ws-id>/approvals/` — envelopes, manifests, stops — are included in the hash, epoch `v3`
(B-1); equal hash alone does not give no-op for `review/v1` nodes — `_admission_refusal`".)

`governance/task_bridge.py`, B-1 part (2) and d1 — current admission before success without full
path. Two functions (before `deliver_superseded`; `_dag_for` — already in module, import `act_status`
local, as in other paths outside `act_*`, — no import cycle):

```python
def _admission_refusal(
    state: RunState, ops: Ops, legacy_bundle: int | None
) -> str | None:
    """Актуальный допуск узлов `review/v1` бандла перед успехом без полного пути
    (решение владельца 01.11) — `act_status.noop_refusal` по DAG прогона."""
    from governance import act_status

    return act_status.noop_refusal(state, ops, _dag_for(legacy_bundle))


def _require_admission(
    state: RunState, ops: Ops, legacy_bundle: int | None, done: str
) -> None:
    """Успех по сохранённому результату (доставка уже есть) — только при актуальном
    допуске узлов `review/v1`; иначе отказ (fail closed), сохранённое не меняется."""
    refusal = _admission_refusal(state, ops, legacy_bundle)
    if refusal is not None:
        raise RuntimeError(f"{done}, но допуск review/v1 не подтверждён — {refusal}")
```

`deliver_superseded` (~4510–4542): the traceless no-op condition is extracted into name `traceless` (the comment
about `replace_fields` — unchanged), and no-op requires confirmed admission:

```python
    traceless = (
        # (прежний комментарий про `replace_fields` — без изменений)
        not replace_fields and comparable and recorded_content == content
    )
    # В-1 (решение владельца 01.11): равный хеш — оптимизация, допуск узлов
    # `review/v1` проверяется заново перед no-op; не подтверждён — дальше гейт
    # §I12 (`read_dag_state`) по прежним правилам: долг — отказ, недоступно — стоп.
    unconfirmed = _admission_refusal(state, ops, legacy_bundle) if traceless else None
    if unconfirmed is not None:
        print(
            "апстрим не менялся, но допуск review/v1 не подтверждён — "
            f"бесследного no-op нет ({unconfirmed})"
        )
    if traceless and unconfirmed is None:
        ...  # прежнее тело no-op: печать, `_debt_notice`, `return SupersedeResult("noop")`
```

Successes on saved result (d1) — the `_require_admission(...)` line **before** each one:

| Location (master `a16e305`) | Insertion |
|---|---|
| `deliver_for_run`, `op completed` (~2514; covers both return of v1 replacement and `return pr_done`) | after `if pr_done is None: raise _missing_pr(state)`: `_require_admission(state, ops, legacy_bundle, f"tasks spec already delivered (PR #{pr_done})")` |
| `deliver_for_run`, PR found by branch (~2557) | before `return existing`: `_require_admission(state, ops, legacy_bundle, f"accepted existing PR #{existing}")` |
| `deliver_superseded`, repeat of `--replace-revision 1` (~4282) | before `return repeated`: `_require_admission(state, ops, legacy_bundle, f"returning PR #{repeated.pr} of first-delivery replacement")` |
| `deliver_superseded`, `return_pr` (~4336) | before `return SupersedeResult("returned", pr)`: `… f"returning PR #{pr} of revision {n}"` |
| `deliver_superseded`, `complete` (MERGED, ~4350) | before return: `… f"returning merged PR #{pr} of revision {n}"` |
| `deliver_superseded`, `continue` with open PR (~4377) | before return: `… f"returning open PR #{pr} of revision {n}"` |
| `deliver_superseded`, repeat delivery from intent (`started`, no PR, ~4385) | before `_recover_commit(...)` (before any effect): `… f"repeat delivery of revision {n} from intent"` |
| `deliver_superseded`, open v1 (~4489) | before `return SupersedeResult("returned", v1_pr)`: `… f"returning PR #{v1_pr} of first delivery"` |

Refusal — `RuntimeError` "<what>, but review/v1 admission not confirmed — <reason>"; saved state is not
changed. Existing tests of these outcomes — unchanged: `tests/conftest.py` gives a pre-migration product,
`noop_refusal` returns `None` without reading statuses.

`governance/runner.py` (d1, D1-2) — saved green gate and wave transition. `_step_gate` — instead of
`if op_status(state, key) == "completed": return True`:

```python
    key = wave_key(state, "gate-candidate")
    if op_status(state, key) == "completed":
        # Решение владельца 01.11: сохранённый зелёный гейт — успех без полного пути;
        # для `review/v1` — только при актуальном допуске судимых им узлов (уровни
        # ниже волны), иначе гейт заново по прежним правилам.
        from governance import act_status

        settled = [n for n, level in bundle_dag.levels(_wave_dag()).items()
                   if level < _wave_level(state)]
        refusal = act_status.noop_refusal(state, ops, _wave_dag(), settled)
        if refusal is None:
            return True
        print(f"S4: сохранённый гейт не принят — допуск review/v1 не подтверждён "
              f"({refusal}); гейт заново")
        op_start(state, key)
```

`_step_s8` — before `if gate_op is not None and gate_op["status"] == "completed":` (existing
`gate_op = state.ops.get(key)` — first line of the fragment):

```python
    gate_op = state.ops.get(key)

    if gate_op is not None and gate_op["status"] == "completed" and gate_op.get("exit") == 0:
        # Решение владельца 01.11: сохранённый зелёный S8 — успех без полного пути;
        # для `review/v1` — только при актуальном допуске всех узлов, иначе гейт заново.
        from governance import act_status

        refusal = act_status.noop_refusal(state, ops, _wave_dag())
        if refusal is not None:
            print(f"S8: сохранённый гейт не принят — допуск review/v1 не подтверждён "
                  f"({refusal}); гейт заново")
            # d2: допуск утрачен — прогон не завершён; нетерминальный статус сохраняется
            # (`op_start` пишет состояние) ДO любого шага, способного упасть
            state.status = "running"
            op_start(state, key)
            gate_op = state.ops[key]
```

`_next_wave` (~1300; three calls — resume on completed request ~1058 and two in `_finalize_wave`) —
as the first lines of the body:

```python
    from governance import act_status

    dag = _wave_dag()
    wave_nodes = [n for n, level in bundle_dag.levels(dag).items()
                  if level == _wave_level(state)]
    refusal = act_status.noop_refusal(state, ops, dag, wave_nodes)
    if refusal is not None:
        # Решение владельца 01.11: переход по завершённой заявке — успех по сохранённому
        # результату; для `review/v1` — только при актуальном допуске узлов волны.
        _stop_with_comment(
            state, ops, "stopped_review",
            f"волна {state.wave}: заявка завершена, но допуск review/v1 не подтверждён — "
            f"{refusal}; разберите узел (`--reopen`/`--repropose`), затем resume",
        )
        return state
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `uv run --group governance pytest tests/test_act_status.py tests/test_act_legacy.py tests/test_act_gate.py tests/test_governance_runner.py tests/test_governance_approve_node.py tests/test_governance_node_approval.py tests/test_governance_task_bridge.py -v`
Expected: PASS. Existing tests — without expectation changes: `tests/conftest.py` gives a pre-migration product,
the old path does not read history. Full set in both modes (`uv run pytest -q`;
`GOVERNANCE_REQUIRED=1 uv run --group governance pytest -q`), ruff, pyrefly.

- [ ] **Step 7: Commit**

```bash
git add governance/act_status.py governance/ops.py governance/act_settings.py \
  governance/act_envelope.py \
  governance/node_approval.py governance/approve_node.py governance/runner.py \
  governance/task_bridge.py tests/conftest.py tests/test_act_status.py tests/test_act_legacy.py \
  tests/test_act_gate.py tests/test_governance_runner.py tests/test_governance_task_bridge.py
git commit -m "feat(act): статус узла review/v1 — история, provenance, провайдер gate-check, режим S4/S8, хеш DAG"
```

### Task 15: Agent delivery of candidate `review/v1` — pre-merge check and second boundary

**Files:**
- Create: `governance/act_premerge.py` (authority-root and `_HARNESS_PREFIXES` by prefix
  `governance/act_`)
- Modify: `governance/act_decision.py` (public `merger_allowed` — D3 before merge)
- Modify: `governance/act_projection.py` (remove `TODO(Part B, Task 15 …)` — see below)
- Modify: `merge-pr.sh` (block `case "$head_ref"` ~381, function `has_label`, environment
  of pre-merge check)
- Modify: `tests/harness_trust.py` (run form with `--group governance`; `has_label` in
  `SAFE_COMMANDS`)
- Test: `tests/test_act_premerge.py`; extend `tests/test_merge_pr.py` (stub `uv`)
- Modify: `tests/test_act_wiring.py` (Task 11c) — **required** registry line
  `"governance/act_premerge.py::real_deps": _premerge_site`: `_premerge_site(tmp_path)` calls
  `act_premerge.real_deps(args, env=ENV)` with `args.merge_profile="/x/merge"`, `args.repo`,
  `args.pr` and returns `(deps.readers, deps.creds)`;
  `test_wiring_site_decides_with_history_token[…act_premerge…]` asserts that the pre-merge check build
  passes through a closed set of credentials forms and refuses a history token with `push` (C2-02;
  transport is built by `load_trust`, Task 11c). `act_premerge` does not build `AnonTransport` transport —
  otherwise `test_no_trust_transport_outside_factory` would fail

**Interfaces:**
- Consumes: Tasks 4, 5, 7 (`find_act`), 11a, 11b, 11c (`load_trust` builds transport itself,
  `load_anchor_times(trust, t)`, `load_ranges(trust, …)`, `Readers(as_credential)`,
  `WIRING_SITES`), 12 (`live_policy_refusal`), 12a (`load_binding`,
  `load_trust` **with journal** — `act_journal_wire.journal_for_premerge`, `load_anchor_times`,
  `load_ranges(..., journal)`, `product_mode`, `current_activation`, `act_identity`).
- Produces: launch **as a file** from `merge-pr.sh`:
  `uv run --frozen --exact --group governance --no-config --no-env-file python -I
  "$script_dir/governance/act_premerge.py" --repo <slug> --pr <n> --head <sha> --head-ref <branch>
  `--merge-profile <dir> --merger <login> --merger-type User|Bot` → `0` — merge allowed (boundary
  held), `3` — refusal, `2` — not established. `main(argv, deps=None) -> int`;
  `PremergeDeps(readers, gh, binding, journal, now, sleep, creds, installations=None)`
  (`installations` — self-report of App installations at the key holder, populated by Task 15a);
  `real_deps(args, env=None)`; `request_of_branch(head_ref) ->
  tuple[str, str] | None` (`(ws_id, request_key)` from the form `contracts/approval-branches/v1`);
  `act_decision.merger_allowed(policy, login, hint) -> bool`.

Import chain of `act_premerge` — `governance/__init__`, `governance/act_*` (except `act_journal`,
`act_node`, `act_status`, `act_context`; **including** `act_journal_wire` — narrow perimeter journal,
revision b1, R-16), `governance/facts`, `governance/ssot_env`, vendored
`contracts/approval-branches/` (data), third-party `steward`, `yaml` per `uv.lock`. **Not included:**
`df/` (journal — via `act_journal_wire`, not via `df.perimeter_client`), `governance/ops`,
`approval_facts`, `approval_branches`,
`node_approval`, `stale_adapter` (pre-merge check does not compute self-hash: `act_projection` is not
imported). Hence item 8 of Part A notes applies as follows: `node_approval`/`stale_adapter` in
the wiring chain are absent — `tests/harness_trust.py` invariant verifies this, and if a future edit
pulls them in, the test will require adding them to authority-root and `_HARNESS_PREFIXES`; `TODO` in
`act_projection.py` is replaced by this reference.

`merge-pr.sh` currently unconditionally refuses (`die 3`) the candidate branch. New rule: candidate
**with** label `human-approval-required` → pre-merge check; `0` → then existing guards and merge with pin
`sha=<head>`; `3` → `die 3`; other → `die 2`. Candidate **without** label — `die 3`, as currently
(legacy act — human merge). Label `human-merge-required` still refuses (guard below).

`act_premerge` in order: (1) branch → `RequestIdentity(product, ws_id, request_id)`, else 3;
(2) binding: none → 3 (`review/v1` request without trust root), unavailable → 2; perimeter journal
unavailable → 2; (3) `load_trust(readers, binding, journal)` — journal **required** (spec §6.3;
revision b1 removed R-7): block already registered by another consumer → 2; violation discovered here
is registered (`_register`) → 2; non-empty `Trust.unverified` → lines
`unverified premise: <name>` in stderr, do not block merge; (3a) App mode (Task 15a): self-report
of key-holder installations — violation is registered in the journal → 2, unknown → 2; (4)
`product_mode` from full mode history (B1-5): `review` → continue, `PRE_MIGRATION`/`merge` → 3,
`Unavailable` (record deletion, rollback `review → merge`, unread history) → 2; current
activation of the open epoch and its set; (5) manifest in `--head` (agent GraphQL profile,
`contents_bytes` via `GhTransport`): none → 3, `act_identity.manifest_refusal` (identity from
branch, not from manifest) → 3; (6) `live_policy_refusal` → 3; (7) D3 in advance
(`merger_allowed(policy, --merger, --merger-type)`) → else 3; (8) `open_review` + D1
(`find_act`) on `--head`: facts head ≠ `--head` → 3, no act → 3; (9) **boundary**: last
event that can influence the decision — maximum `submitted_at` of reviews, `created_at` of dismissals,
`merged_at` of open epoch activations; wait until `max + 2s`; waiting > 10s → 2 ("clocks
diverge"); (10) repeat reads of reviews and current activation — something changed → 2. Final
decision by `check_delivery` after delivery (Task 13) — pre-merge check is not the signature.

- [ ] **Step 1: Write the failing tests**

`tests/test_act_premerge.py`:

```python
"""Предпроверка агентской доставки candidate review/v1 (§8.2; Task 15)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

pytest.importorskip("steward")

from steward.approvalfacts import v3  # noqa: E402

from governance import act_facts, act_premerge, act_trust  # noqa: E402
from governance.act_check import ActivationView  # noqa: E402
from governance.act_decision import ReviewView  # noqa: E402
from governance.act_epochs import Epoch  # noqa: E402
from governance.act_policy import parse_policy_set  # noqa: E402
from governance.act_request import NodeEntry, NodeRequest, PolicyPin, render_manifest  # noqa: E402
from governance.act_source import SourceV2  # noqa: E402
from governance.act_time import Unavailable, parse_ts  # noqa: E402
from governance.facts import Fact, Outcome  # noqa: E402
from tests.act_cases import FILES  # noqa: E402

SLUG = "owner/p"
HEAD = "1" * 40
ACT = "a" * 40
BRANCH = "spec/ws-7-approve-2-1-1"
NOW = parse_ts("2026-10-12T12:00:00Z")
MODES = f"schema: approval-policy-modes/v1\nmodes:\n  {SLUG}: review\n".encode()
POLICY = parse_policy_set(ACT, {**FILES, "policy/modes.yaml": MODES})
SNAP = act_trust.TrustSnapshot(
    act_trust.TrustRoot("github.com", 11, "main", "s" * 40), "owner/df-trust",
    SourceV2("owner/approval-policy", "main", ACT, frozenset({"owner"})), (Epoch(1, ACT),))
BINDING = act_trust.Binding("github.com", 11, "owner/df-trust", "main", 22, "public")
REAL_LOAD_TRUST = act_trust.load_trust
CLEAN = {"admin": False, "maintain": False, "push": False}


def manifest(pin: str = ACT, request_id: str = "approve-2-1-1", ws_id: str = "ws-7",
             product: str = SLUG) -> str:
    return render_manifest(NodeRequest(
        request_id, ws_id, product, {"requirements": NodeEntry("spec/10-r.md", "h", 1)},
        {"requirements": {}},
        PolicyPin("owner/approval-policy", "main", pin, dict(POLICY.files_sha256))))


class Journal:
    """Журнал периметра: регистрация блокирует следующие решения (§6.3)."""

    def __init__(self, state: str = "clear") -> None:
        self.state, self.recorded = state, []

    def status(self, snap):
        return self.state

    def record(self, snap, source, detail):
        self.recorded.append((source, detail))
        self.state = "blocked"
        return None


class World:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.unverified: tuple[str, ...] = ()
        self.trust: object = None
        self.activation_at = "2026-10-12T08:00:00Z"
        self.approve_at = "2026-10-12T11:59:00Z"
        self.manifest: object = manifest()
        self.reads: list[v3.ReviewFacts] = []
        self.slept: list[float] = []
        self.clock = [NOW]
        self.journal: object = Journal()
        self.installations = None
        self.creds: tuple[act_trust.Credential, ...] = ()
        self.perms: dict[str, dict] = {}
        self.monkeypatch = monkeypatch
        monkeypatch.setattr(act_trust, "load_trust", lambda *a, **k: self.trust or
                            act_trust.Trust(SNAP, self.unverified))
        monkeypatch.setattr(act_trust, "load_anchor_times", lambda *a: {ACT: parse_ts(
            self.activation_at)})
        monkeypatch.setattr(act_trust, "load_ranges", lambda *a: (
            {1: (ActivationView(("activation", ACT), ACT, parse_ts(self.activation_at)),)},
            {ACT: POLICY}))
        monkeypatch.setattr(act_premerge, "_manifest_text", lambda *a: self.manifest)
        monkeypatch.setattr(act_facts, "open_review", lambda *a: self.next_facts())
        monkeypatch.setattr(act_facts, "effective", lambda facts, clock: {
            r.login: ReviewView(r.review_id, r.login, r.type_hint, r.state, r.commit_id)
            for r in facts.reviews})

    def real_perimeter(self) -> None:
        """Настоящий `load_trust`: снимок подменён, журнал и самоотчёт — свои."""
        self.monkeypatch.setattr(act_trust, "load_trust", REAL_LOAD_TRUST)
        self.monkeypatch.setattr(act_trust, "read_trust_snapshot", lambda anon, b: SNAP)
        self.monkeypatch.setattr(act_trust, "_rulesets", lambda anon, snap: None)
        self.monkeypatch.setattr(act_trust, "_rebase", lambda anon, snap: None)

    def as_credential(self, cred, path):
        perms = self.perms.get(cred.label, CLEAN)
        return Fact(Outcome.FOUND, {"permissions": perms}, "ok")

    def next_facts(self) -> v3.ReviewFacts:
        if self.reads:
            return self.reads.pop(0)
        review = v3.Review("11", "alice", "User", "APPROVED", HEAD, self.approve_at)
        return v3.ReviewFacts(SLUG, 7, HEAD, "master", "OPEN", (review,), ())

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.clock[0] = self.clock[0] + timedelta(seconds=seconds)

    def run(self, *extra: str) -> int:
        deps = act_premerge.PremergeDeps(
            readers=act_trust.Readers(self.as_credential), gh=object(),
            binding=BINDING, journal=self.journal, now=lambda: self.clock[0],
            sleep=self.sleep, creds=self.creds, installations=self.installations)
        argv = ["--repo", SLUG, "--pr", "7", "--head", HEAD, "--head-ref", BRANCH,
                "--merge-profile", "/x/review", "--merger", "df-reviewer[bot]",
                "--merger-type", "Bot", *extra]
        return act_premerge.main(argv, deps=deps)


@pytest.fixture()
def world(monkeypatch: pytest.MonkeyPatch) -> World:
    return World(monkeypatch)


def test_clean_premerge_passes(world: World) -> None:
    assert world.run() == 0 and world.slept == []


def test_recent_approve_waits_past_second(world: World) -> None:
    """Approve 1 с назад → сон до max + 2 с."""
    world.approve_at = "2026-10-12T11:59:59Z"
    assert world.run() == 0
    assert world.slept == [1.0]


def test_recent_activation_waits(world: World) -> None:
    world.activation_at = "2026-10-12T11:59:59Z"
    assert world.run() == 0 and world.slept == [1.0]


def test_clock_skew_beyond_ten_seconds_unset(world: World, capsys) -> None:
    world.approve_at = "2026-10-12T12:00:20Z"
    assert world.run() == 2 and "часы расходятся" in capsys.readouterr().err


def test_stale_pin_refused(world: World, capsys) -> None:
    world.manifest = manifest(pin="b" * 40)
    assert world.run() == 3 and "policy_changed" in capsys.readouterr().err


@pytest.mark.parametrize("field", ["request_id", "ws_id", "product"])
def test_manifest_of_other_identity_refused(world: World, capsys, field: str) -> None:
    """Идентичность (product, ws_id, request_id) — по ветке и `--repo`, не по манифесту."""
    world.manifest = manifest(**{field: {"request_id": "approve-2-1-2", "ws_id": "ws-8",
                                         "product": "owner/other"}[field]})
    assert world.run() == 3 and f"манифест: {field}" in capsys.readouterr().err


def test_review_facts_head_differs_refused(world: World, capsys) -> None:
    """B2-3/B3-8: ревью-факты PR названы на другой голове, чем `--head` мержа; approve
    человека в фактах есть на голове `--head` — отказ только проверкой головы."""
    review = v3.Review("11", "alice", "User", "APPROVED", HEAD, world.approve_at)
    world.reads = [v3.ReviewFacts(SLUG, 7, "2" * 40, "master", "OPEN", (review,), ())]
    assert world.run() == 3 and "≠ --head" in capsys.readouterr().err


def test_no_approve_refused(world: World, capsys) -> None:
    world.reads = [v3.ReviewFacts(SLUG, 7, HEAD, "master", "OPEN", (), ())]
    assert world.run() == 3 and "нет approve человека" in capsys.readouterr().err


def test_reread_sees_dismissal_unset(world: World, capsys) -> None:
    world.approve_at = "2026-10-12T11:59:59Z"
    first = world.next_facts()
    dismissed = replace(first, reviews=(replace(first.reviews[0], state="DISMISSED"),),
                        dismissals=(v3.Dismissal("11", "carol", "2026-10-12T12:00:01Z",
                                                 "APPROVED"),))
    world.reads = [first, dismissed]
    assert world.run() == 2 and "изменились за время ожидания" in capsys.readouterr().err


def test_merger_outside_allowlist_refused(world: World, capsys) -> None:
    assert world.run("--merger", "stranger", "--merger-type", "User") == 3
    assert "не пройдёт D3" in capsys.readouterr().err


def test_no_manifest_refused(world: World, capsys) -> None:
    world.manifest = None
    assert world.run() == 3 and "нет манифеста" in capsys.readouterr().err


@pytest.mark.parametrize("mode,code", [
    (act_trust.PRE_MIGRATION, 3), ("merge", 3),
    (Unavailable("ACT_MODE: обратное переключение review → merge"), 2),
], ids=["pre_migration", "merge", "unset"])
def test_product_mode_gate(world: World, monkeypatch, capsys, mode, code: int) -> None:
    """B1-5: режим — по истории; неустановленный (удаление, откат) — 2, не отказ-legacy."""
    monkeypatch.setattr(act_trust, "product_mode", lambda *a: mode)
    assert world.run() == code
    reason = "режим продукта: " if code == 2 else "— не review"
    assert reason in capsys.readouterr().err


def test_existing_block_stops_premerge(world: World, capsys) -> None:
    """B1-4: блок, зарегистрированный другим потребителем, останавливает мерж."""
    world.real_perimeter()
    world.journal = Journal("blocked")
    assert world.run() == 2
    assert "заблокирован" in capsys.readouterr().err


def test_detected_violation_registered_and_blocks_restart(world: World, capsys) -> None:
    """B1-4: нарушение, найденное предпроверкой, записано; повторный запуск видит блок."""
    world.real_perimeter()
    world.creds = (act_trust.Credential("env:GH_TOKEN", token="ghp_x"),)
    world.perms = {"env:GH_TOKEN": {"admin": True, "maintain": True, "push": True}}
    assert world.run() == 2
    assert world.journal.recorded and world.journal.recorded[0][0] == "approval-policy"
    capsys.readouterr()
    world.perms = {}
    assert world.run() == 2
    assert "заблокирован" in capsys.readouterr().err


def test_journal_unavailable_is_unset(world: World, capsys) -> None:
    world.journal = Unavailable("журнал периметра (dev): integrity")
    assert world.run() == 2 and "журнал периметра: " in capsys.readouterr().err


def test_app_installation_violation_recorded(world: World, capsys) -> None:
    """B1-11: установка App на репо доверия — у держателя ключа; событие журнала, 2."""
    world.installations = lambda binding: ("df-trust", "установка App 9 видит df-trust (11)")
    assert world.run() == 2
    assert world.journal.recorded == [("df-trust", "установка App 9 видит df-trust (11)")]
    assert act_premerge.REGISTERED in capsys.readouterr().err


def test_app_installations_unknown_is_unset(world: World, capsys) -> None:
    world.installations = lambda binding: Unavailable("GET /app/installations: HTTP 502")
    assert world.run() == 2 and world.journal.recorded == []
    assert "установки App: " in capsys.readouterr().err


def test_no_binding_refused(world: World, monkeypatch, capsys) -> None:
    deps = act_premerge.PremergeDeps(
        readers=act_trust.Readers(world.as_credential), gh=object(), binding=None,
        journal=Unavailable("нет привязки"), now=lambda: NOW, sleep=world.sleep, creds=())
    argv = ["--repo", SLUG, "--pr", "7", "--head", HEAD, "--head-ref", BRANCH,
            "--merge-profile", "/x", "--merger", "m", "--merger-type", "Bot"]
    assert act_premerge.main(argv, deps=deps) == 3
    assert "без корня доверия" in capsys.readouterr().err


def test_unverified_premise_printed_but_not_blocking(world, capsys) -> None:
    world.unverified = ("allow_rebase_merge",)
    assert world.run() == 0
    assert "unverified premise: allow_rebase_merge" in capsys.readouterr().err


@pytest.mark.parametrize("branch,expected", [
    ("spec/ws-7-approve-2-1-1", ("ws-7", "approve-2-1-1")),
    ("spec/ws-7-approve-2-1-1-final", None),
    ("feat/x", None),
])
def test_request_of_branch(branch: str, expected) -> None:
    assert act_premerge.request_of_branch(branch) == expected


def test_premerge_chain_has_no_df_and_no_projection() -> None:
    """R-16 и п. 8 заметок части A: цепочка обвязки — без df/ и без node_approval,
    но с узким журналом периметра."""
    from pathlib import Path

    from tests.harness_trust import closure

    files, problems, _third = closure(Path(__file__).resolve().parent.parent,
                                      "governance/act_premerge.py")
    assert problems == []
    assert "governance/act_journal_wire.py" in files
    assert not any(f.startswith("df/") for f in files)
    assert not {"governance/node_approval.py", "governance/stale_adapter.py",
                "governance/ops.py", "governance/act_journal.py"} & files
```

Addition to `tests/test_merge_pr.py` — `uv` stub alongside the `gh` stub (in the `fleet` fixture,
the stub directory is already in `PATH`):

```python
UV_STUB = """#!/usr/bin/env bash
echo "uv GH_TOKEN=[${GH_TOKEN-}] $*" >> "$GH_STUB_LOG"
exit "${UV_STUB_RC:-0}"
"""
```

```python
def _candidate(**env: str) -> dict[str, str]:
    return {"GH_STUB_HEADREF": approval_branches.candidate_branch("ws-42", 3, 2, 1), **env}


def test_review_candidate_premerge_ok_merges_with_pin(fleet: Fleet) -> None:
    res = fleet.run(**_candidate(GH_STUB_LABELS="human-approval-required"))
    assert res.returncode == 0, res.stderr
    assert any("act_premerge.py" in c and "--group governance" in c for c in fleet.calls())
    assert any(f"sha={HEAD_SHA}" in c for c in fleet.merge_calls())


def test_review_candidate_premerge_refusal_is_3(fleet: Fleet) -> None:
    res = fleet.run(**_candidate(GH_STUB_LABELS="human-approval-required", UV_STUB_RC="3"))
    assert res.returncode == 3 and fleet.merge_calls() == []


@pytest.mark.parametrize("rc", ["2", "1", "127"])
def test_review_candidate_premerge_unset_is_2(fleet: Fleet, rc: str) -> None:
    res = fleet.run(**_candidate(GH_STUB_LABELS="human-approval-required", UV_STUB_RC=rc))
    assert res.returncode == 2 and fleet.merge_calls() == []


def test_unlabelled_candidate_still_refused(fleet: Fleet) -> None:
    res = fleet.run(**_candidate())
    assert res.returncode == 3 and "candidate-PR" in res.stderr
    assert not any("act_premerge" in c for c in fleet.calls())


def test_review_candidate_with_human_merge_label_refused(fleet: Fleet) -> None:
    labels = "human-approval-required\nhuman-merge-required"
    res = fleet.run(**_candidate(GH_STUB_LABELS=labels))
    assert res.returncode == 3 and fleet.merge_calls() == []
```

(`fleet.calls()` — the log of all stub log lines; if the fixture only has `merge_calls()`,
the implementer adds `calls()` alongside — the same log file.)

File isolation test (real subprocess, separate environment):

```python
def test_premerge_runs_as_isolated_file(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parent.parent
    env = {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"],
           "UV_PROJECT_ENVIRONMENT": str(tmp_path / "venv")}
    done = subprocess.run(
        ["uv", "run", "--frozen", "--exact", "--group", "governance", "--no-config",
         "--no-env-file", "python", "-I", str(root / "governance/act_premerge.py"), "--help"],
        cwd=root, env=env, capture_output=True, text=True, check=False, timeout=600,
    )
    assert done.returncode == 0, done.stderr
    probe = subprocess.run(
        ["uv", "run", "--frozen", "--exact", "--group", "governance", "--no-config",
         "--no-env-file", "python", "-I", "-c", "import steward.approvalfacts.v3"],
        cwd=root, env=env, capture_output=True, text=True, check=False, timeout=600,
    )
    assert probe.returncode == 0, probe.stderr
```

(in `tests/test_act_premerge.py`, with `import os, subprocess` and `from pathlib import Path`;
marked `@pytest.mark.slow` if the marker is registered in `pyproject.toml`, otherwise — a regular test.)

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run --group governance pytest tests/test_act_premerge.py tests/test_merge_pr.py -v`
Expected: FAIL — `ImportError: cannot import name 'act_premerge'`; new `test_merge_pr` tests
fail with `returncode == 3` (the wrapper still unconditionally refuses candidate).

- [ ] **Step 3: Implement**

`governance/act_decision.py`:

```python
def merger_allowed(policy: PolicySet, login: str, hint: str | None) -> bool:
    """D3 до мержа: тот же предикат, что `decide` применит к фактической доставке."""
    return _merger_ok(policy, login, hint)
```

`governance/act_premerge.py`:

```python
"""Предпроверка агентской доставки candidate `review/v1` (спека §8.2, §9.1).

Этот файл ИСПOЛНЯЕТ `merge-pr.sh` — файлом, в своём окружении:
`uv run --frozen --exact --group governance --no-config --no-env-file python -I
<этот файл> …` (форму распознаёт `tests/harness_trust.py`). Цепочка импортов —
только защищённые `governance/act_*`, `facts`, `ssot_env`; журнал периметра —
узкий клиент `act_journal_wire` (без `df/`, ревизия b1): уже зарегистрированный
блок останавливает мерж, обнаруженное здесь нарушение регистрируется. Коды:
0 — мерж разрешён (граница секунды выдержана), 3 — отказ, 2 — не установлено.
Предпроверка не подпись: окончательно решает `check_delivery` (Task 13).
"""

from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, "") and "governance" not in sys.modules:
    # Исполнение файлом под `python -I`: пакет — явно по пути, без дерева в
    # sys.path (тот же приём, что `brief_merge_check.py`).
    import importlib.util

    _pkg_dir = Path(__file__).resolve().parent
    _spec = importlib.util.spec_from_file_location(
        "governance", _pkg_dir / "__init__.py", submodule_search_locations=[str(_pkg_dir)]
    )
    assert _spec is not None and _spec.loader is not None
    _pkg = importlib.util.module_from_spec(_spec)
    sys.modules["governance"] = _pkg
    _spec.loader.exec_module(_pkg)

import argparse  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import time  # noqa: E402
from collections.abc import Callable, Sequence  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from datetime import UTC, datetime, timedelta  # noqa: E402
from typing import Any  # noqa: E402

from governance import act_facts, act_journal_wire, act_trust, ssot_env  # noqa: E402
from governance.act_anon import contents_bytes  # noqa: E402
from governance.act_check import live_policy_refusal  # noqa: E402
from governance.act_decision import find_act, merger_allowed  # noqa: E402
from governance.act_identity import RequestIdentity, manifest_refusal  # noqa: E402
from governance.act_request import RequestError, parse_manifest  # noqa: E402
from governance.act_time import Clock, Unavailable, parse_ts  # noqa: E402

EXIT_OK, EXIT_UNSET, EXIT_REFUSED = 0, 2, 3
GAP = timedelta(seconds=2)
MAX_WAIT = 10.0
PATTERNS = Path(__file__).resolve().parent.parent / "contracts/approval-branches/v1/patterns.env"
AGENT_GH_CONFIG_DIR = Path(
    os.environ.get("REVIEW_GH_CONFIG_DIR") or Path.home() / ".config" / "review"
)
REGISTERED = " — событие записано в журнал периметра; мерж не выполнен"

Installations = Callable[[act_trust.Binding], "act_trust.Found"]
"""Самоотчёт установок App у держателя ключа (Task 15a); `None` — режим профиля."""


class _Stop(Exception):
    def __init__(self, code: int, text: str) -> None:
        super().__init__(text)
        self.code = code


@dataclass(frozen=True)
class PremergeDeps:
    """Внешние чтения предпроверки; тесты подменяют целиком."""

    readers: act_trust.Readers
    gh: Any
    binding: Any  # Binding | None | Unavailable
    journal: Any  # act_trust.Journal | Unavailable — по привязке
    now: Callable[[], datetime]
    sleep: Callable[[float], None]
    creds: tuple[act_trust.Credential, ...]
    installations: Installations | None = None


def request_of_branch(head_ref: str) -> tuple[str, str] | None:
    """`(ws_id, request_key)` по форме candidate из SSOT `patterns.env`; finalize — нет."""
    text = PATTERNS.read_text(encoding="utf-8")
    template = ssot_env.definition_lines(text, "APPROVAL_CANDIDATE_TEMPLATE")[0].strip()
    pattern = re.escape(template)  # полное совпадение: finalize (`…-final`) не подходит
    for name, group in (("ws_id", r"(?P<ws_id>.+?)"), ("wave", r"(?P<wave>\d+)"),
                        ("step", r"(?P<step>\d+)"), ("attempt", r"(?P<attempt>\d+)")):
        pattern = pattern.replace(re.escape("{" + name + "}"), group)
    match = re.fullmatch(pattern, head_ref)
    if match is None:
        return None
    return match["ws_id"], f"approve-{match['wave']}-{match['step']}-{match['attempt']}"


def _manifest_text(deps: PremergeDeps, repo: str, head: str, path: str) -> str | None | Unavailable:
    raw = contents_bytes(deps.gh, repo, path, head)
    return raw.decode("utf-8") if isinstance(raw, bytes) else raw


def _live(deps: PremergeDeps, trust: act_trust.Trust, product: str):
    """Текущая активация, её набор и режим продукта по ПOЛНOЙ истории (B1-5)."""
    now = deps.now()
    anchors = act_trust.load_anchor_times(trust, now)  # Task 11c: транспорт — из `trust`
    loaded = act_trust.load_ranges(trust, anchors, now, deps.journal)
    if isinstance(loaded, Unavailable):
        raise _Stop(EXIT_UNSET, f"история источника политики: {loaded.reason}")
    ranges, sets = loaded
    mode = act_trust.product_mode(trust, ranges, sets, product, now)
    if isinstance(mode, Unavailable):
        raise _Stop(EXIT_UNSET, f"режим продукта: {mode.reason}")
    if mode != "review":
        raise _Stop(EXIT_REFUSED, f"ACT_MODE[{product}] = {mode} — не review")
    current = act_trust.current_activation(trust, ranges)
    if isinstance(current, Unavailable):
        raise _Stop(EXIT_UNSET, f"текущая активация: {current.reason}")
    policy = sets.get(current.merge_commit, Unavailable("набор текущей активации не прочитан"))
    if isinstance(policy, Unavailable):
        raise _Stop(EXIT_UNSET, policy.reason)
    span = ranges[trust.epochs[-1].epoch]
    if isinstance(span, Unavailable):
        raise _Stop(EXIT_UNSET, f"диапазон открытой эпохи: {span.reason}")
    return current, policy, span


def _boundary(facts: Any, span: Sequence[Any]) -> datetime:
    stamps = [a.at for a in span]
    stamps += [parse_ts(r.submitted_at) for r in facts.reviews if r.submitted_at]
    stamps += [parse_ts(d.created_at) for d in facts.dismissals]
    return max(stamps)


def _trust(deps: PremergeDeps) -> act_trust.Trust:
    """Привязка, журнал, проверки периметра; App — самоотчёт установок (B1-11)."""
    if deps.binding is None:
        raise _Stop(EXIT_REFUSED, "заявка review/v1 без корня доверия (нет /etc/df/trust.toml)")
    if isinstance(deps.binding, Unavailable):
        raise _Stop(EXIT_UNSET, deps.binding.reason)
    if isinstance(deps.journal, Unavailable):
        raise _Stop(EXIT_UNSET, f"журнал периметра: {deps.journal.reason}")
    trust = act_trust.load_trust(deps.readers, deps.binding, deps.journal, creds=deps.creds)
    if isinstance(trust, Unavailable):
        raise _Stop(EXIT_UNSET, trust.reason)
    if deps.installations is not None:
        found = deps.installations(deps.binding)
        if isinstance(found, Unavailable):
            raise _Stop(EXIT_UNSET, f"установки App: {found.reason}")
        if found is not None:
            failed = deps.journal.record(trust.snapshot, found[0], found[1])
            tail = REGISTERED if failed is None else f"; регистрация: {failed.reason}"
            raise _Stop(EXIT_UNSET, f"нарушение периметра: {found[1]}{tail}")
    for name in trust.unverified:
        print(f"unverified premise: {name}", file=sys.stderr)
    return trust


def _check(args: argparse.Namespace, deps: PremergeDeps) -> None:
    branch = request_of_branch(args.head_ref)
    if branch is None:
        raise _Stop(EXIT_REFUSED, f"ветка {args.head_ref!r} — не форма candidate")
    ident = RequestIdentity(args.repo, *branch)
    trust = _trust(deps)
    current, policy, span = _live(deps, trust, args.repo)
    text = _manifest_text(deps, args.repo, args.head, ident.manifest_path)
    if isinstance(text, Unavailable):
        raise _Stop(EXIT_UNSET, f"манифест: {text.reason}")
    if text is None:
        raise _Stop(EXIT_REFUSED, f"в {args.head[:12]} нет манифеста {ident.request_id}")
    try:
        req = parse_manifest(text)
    except RequestError as exc:
        raise _Stop(EXIT_REFUSED, f"манифест: {exc}") from exc
    refusal = manifest_refusal(req, ident) or live_policy_refusal(req.policy, current.merge_commit)
    if refusal is not None:
        raise _Stop(EXIT_REFUSED, refusal)
    if not merger_allowed(policy, args.merger, args.merger_type):
        raise _Stop(EXIT_REFUSED, f"мержер {args.merger} не пройдёт D3")
    facts = _act(args, deps, policy)
    wait = (_boundary(facts, span) + GAP - deps.now()).total_seconds()
    if wait > MAX_WAIT:
        raise _Stop(EXIT_UNSET, f"граница секунды через {wait:.0f} с — часы расходятся")
    if wait > 0:
        deps.sleep(wait)
    again = act_facts.open_review(deps.gh, args.repo, args.pr)
    current2, _policy2, _span2 = _live(deps, trust, args.repo)
    if again != facts or current2 != current:
        raise _Stop(EXIT_UNSET, "ревью или текущая активация изменились за время ожидания")


def _act(args: argparse.Namespace, deps: PremergeDeps, policy: Any) -> Any:
    facts = act_facts.open_review(deps.gh, args.repo, args.pr)
    if isinstance(facts, Unavailable):
        raise _Stop(EXIT_UNSET, f"ревью PR #{args.pr}: {facts.reason}")
    if facts.head_sha != args.head:
        raise _Stop(EXIT_REFUSED, f"голова PR {facts.head_sha[:12]} ≠ --head {args.head[:12]}")
    effective = act_facts.effective(facts, Clock(deps.now()))
    if isinstance(effective, Unavailable):
        raise _Stop(EXIT_UNSET, effective.reason)
    if find_act(args.head, effective, policy) is None:
        raise _Stop(EXIT_REFUSED, f"нет approve человека на {args.head[:12]}")
    return facts


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="act_premerge")
    for name in ("--repo", "--head", "--head-ref", "--merge-profile", "--merger"):
        p.add_argument(name, required=True)
    p.add_argument("--pr", required=True, type=int)
    p.add_argument("--merger-type", required=True, choices=("User", "Bot"))
    return p


def real_deps(args: argparse.Namespace, env: dict[str, str] | None = None) -> PremergeDeps:
    """Боевые чтения: GraphQL под профилем агента, привязка, журнал, самоотчёт `gh`;
    транспорт источников доверия строит `load_trust` (Task 11c)."""
    env = dict(os.environ) if env is None else env
    binding = act_trust.load_binding()
    journal: Any = Unavailable("нет привязки")
    if isinstance(binding, act_trust.Binding):
        journal = act_journal_wire.journal_for_premerge(
            env=env,
            state_home=Path(env.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"),
            run_id=f"merge-pr:{args.repo}#{args.pr}",
            policy_repository_id=binding.approval_policy_repository_id,
        )
    return PremergeDeps(
        readers=act_trust.default_readers(),
        gh=act_facts.gh_transport(AGENT_GH_CONFIG_DIR),
        binding=binding,
        journal=journal,
        now=lambda: datetime.now(UTC).replace(microsecond=0),
        sleep=time.sleep,
        creds=act_trust.credentials(env, agent_dir=AGENT_GH_CONFIG_DIR,
                                    merge_dir=Path(args.merge_profile)),
    )


def main(argv: Sequence[str] | None = None, deps: PremergeDeps | None = None) -> int:
    """CLI предпроверки; см. докстринг модуля."""
    args = _parser().parse_args(argv)
    deps = deps or real_deps(args)
    try:
        _check(args, deps)
    except _Stop as stop:
        print(f"act_premerge: {stop}", file=sys.stderr)
        return stop.code
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
```

`merge-pr.sh` — a function next to `die`:

```sh
#: Лейбл-рубильник «акт — approve человека, доставляет агент» (review/v1).
HUMAN_APPROVAL_LABEL="human-approval-required"
#: Своё окружение предпроверки (как у brief_merge_check в human-merge.sh).
premerge_env="${HOME}/.cache/devtools/act-premerge-venv"

has_label() {
    _want="$1"
    _saved_ifs="$IFS"
    IFS='
'
    for _label in $labels; do
        if [ "$_label" = "$_want" ]; then
            IFS="$_saved_ifs"
            return 0
        fi
    done
    IFS="$_saved_ifs"
    return 1
}
```

and the guard block:

```sh
# shellcheck disable=SC2254
case "$head_ref" in
    $finalize_glob) : ;;
    $candidate_glob)
        has_label "$HUMAN_APPROVAL_LABEL" || die 3 "PR ${slug}#${pr}: ветка \
'$head_ref' — candidate-PR шага одобрения (§I12). Его мерж человеком из allowlist \
И ЕСТЬ акт одобрения узлов; агентский мерж сжёг бы заявку впустую. Мержит человек."
        # review/v1: акт — approve человека; доставка агентом после предпроверки
        # (спека §8.2, §9.1). Исполняется ФАЙЛOМ в своём окружении.
        premerge_rc=0
        premerge_out=$(cd "$script_dir" && UV_PROJECT_ENVIRONMENT="$premerge_env" \
            uv run --frozen --exact --group governance --no-config --no-env-file \
            python -I "$script_dir/governance/act_premerge.py" \
            --repo "$slug" --pr "$pr" --head "$head_oid" --head-ref "$head_ref" \
            --merge-profile "$MERGE_GH_CONFIG_DIR" --merger "$login" \
            --merger-type "$merger_type") || premerge_rc=$?
        [ -n "$premerge_out" ] && echo "$premerge_out" >&2
        case "$premerge_rc" in
            0) : ;;
            3) die 3 "PR ${slug}#${pr}: предпроверка акта review/v1 отказала — мерж не выполняется" ;;
            *) die 2 "PR ${slug}#${pr}: предпроверка акта не установила факт (код $premerge_rc) — повторите" ;;
        esac ;;
esac
```

`merger_type` — `User` in profile mode (machine user account); App mode (Task 15a) sets it to
`Bot`. The label loop below (`HUMAN_MERGE_LABEL`) is rewritten using `has_label` — same behavior.

`tests/harness_trust.py`: `"has_label"` — in `SAFE_COMMANDS` (a function of the script itself, its body
is checked by the same parser); the new launch form is a separate rule, the old one is not relaxed:

```python
_PY_UV_GOV = re.compile(
    r"^uv run --frozen --exact --group governance --no-config --no-env-file "
    r'python -I "\$script_dir/([^"]+\.py)"(\s.*)?$'
)
```

and in `_scan` it is recognized as `Launch(script, "py-uv", path)` (same requirements for the chain and
`UV_DEPENDENCY_FILES`).

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run --group governance pytest tests/test_act_premerge.py tests/test_merge_pr.py tests/test_harness_trust.py -v`
(the harness test file is the one that imports `tests/harness_trust.py`: `git grep -l harness_trust tests/`).
Expected: PASS. `shellcheck merge-pr.sh` — clean. Full suite, ruff, pyrefly.

- [ ] **Step 5: Commit**

```bash
git add governance/act_premerge.py governance/act_decision.py governance/act_projection.py \
  merge-pr.sh tests/harness_trust.py tests/test_act_premerge.py tests/test_merge_pr.py \
  tests/test_act_wiring.py
git commit -m "feat(merge-pr): доставка candidate review/v1 агентом после предпроверки и границы секунды"
```

### Task 15a: `merge-pr.sh` in the context of a GitHub App

**Files:**
- Create: `governance/act_app_token.py` (JWT → slug and installation token; authority-root by prefix)
- Modify: `merge-pr.sh` (identity preflight ~263–274), `governance/act_premerge.py` (App installation
  self-report: `--app-id`, `--app-key`), `pyproject.toml`/`uv.lock` (`pyjwt[crypto]` in the
  `governance` group; already in `conductor`)
- Test: `tests/test_act_app_token.py`; `tests/test_merge_pr.py`

**Interfaces:**
- Produces: `python -I governance/act_app_token.py --app-id <id> --key <path> --repo <slug>` (same
  launch form as Task 15) → stdout two lines: `<slug>[bot]` and the installation token for the target
  repo; exit codes 0 / 2; `app_identity(app_id, key, repo, *, http, now) -> tuple[str, str] |
  Unavailable`; `installations_refusal(app_id, key, trust_repos, *, http, now) -> Found`
  (`(role, detail)` | `Unavailable` | `None`; App installation on `approval-policy` or `df-trust` —
  violation; spec A rev 16 §6.2; both lists — all pages, B1-12);
  `act_premerge.app_installations(app_id, key, *, http=None) -> Installations`; `act_premerge`
  accepts `--app-id <id> --app-key <path>` (both or neither).

Positive scenario №1 and M3 require the candidate to be delivered by App. The current preflight
`merge-pr.sh:269` calls `gh api user`, but an App installation token receives 403 from it (spike;
spec §9.4). In the owner's fleet before spec B, this mode applies (section "Spec A rev 16 Revision"):
App mode for the wrapper only for candidate `review/v1` (brief — Task 17), finalize and stop — by the
former ADR-ECO-011 D5 profile. In the `df` installer the publisher merges (installer stage 2b), this
mode is not used there.

Rules:
- App mode is activated by `MERGE_APP_ID` and `MERGE_APP_KEY` (path to the key in
  `$XDG_CONFIG_HOME/darkfactory/apps/`); without them — previous mode (`gh api user` = `AGENT_LOGIN`).
- App mode is only allowed for PRs with the `human-approval-required` label on the candidate branch;
  other PRs with these variables set — `die 2` ("App mode only for candidate review/v1"), not a silent
  fallback to the profile.
- Preflight in App mode: `act_app_token.py` → `login=<slug>[bot]`, `merger_type=Bot`,
  `GH_TOKEN=<installation token>` for all subsequent `gh` calls by the wrapper (`gh_a` sets
  `GH_TOKEN` instead of `GH_CONFIG_DIR`). The match of `<slug>[bot]` with `AUTHORIZED_MERGER_ACCOUNTS`
  of the current activation is checked by `act_premerge` (`merger_allowed`).
- App self-report (Task 12a, spec §6.2): the derived installation token does **not** go through
  `_self_report` — the spec exempts it from self-report; the key holder is checked instead. Therefore
  `merge-pr.sh` launches `act_premerge` with `GH_TOKEN=""` (the installation token is not passed to
  the precheck process, `credentials` does not see it), and `act_premerge --app-id/--app-key` reads
  App installations (`GET /app/installations`, `GET /installation/repositories` with metadata token,
  all pages) — an installation that sees `approval-policy` or `df-trust` by the binding's
  `repository_id` is a violation: a perimeter journal event (Task 15, `act_journal_wire`) and exit
  code 2; incomplete list or unknown installation permissions — 2. Other process credentials
  (`GITHUB_TOKEN`, profiles) self-report as usual (revision b1, B1-11).

- [ ] **Step 1: Write the failing tests** — `tests/test_act_app_token.py` (HTTP replaced by a
  response factory, JWT verified with `jwt.decode` using the public key of the test pair):

```python
"""Личность App и самоотчёт установок (спека §9.4, §6.2; Task 15a)."""

from __future__ import annotations

import urllib.request

import pytest

jwt = pytest.importorskip("jwt")
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402

from governance import act_app_token  # noqa: E402
from governance.act_time import Unavailable  # noqa: E402

TRUST = {"approval-policy": 22, "df-trust": 11}
INST = "/app/installations?per_page=100&page={}"
REPOS = "/installation/repositories?per_page=100&page={}"


@pytest.fixture()
def key(tmp_path):
    pk = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    path = tmp_path / "app.pem"
    path.write_bytes(pk.private_bytes(serialization.Encoding.PEM,
                                      serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()))
    return path, pk.public_key()


class Http:
    """Oтветы по `(метод, путь)`; репо установки — по её токену (`visible`)."""

    def __init__(self, routes: dict, visible: dict[int, list[int]] | None = None) -> None:
        self.routes, self.visible, self.seen = routes, visible or {}, []

    def __call__(self, method: str, path: str, auth: str, body: dict | None = None):
        self.seen.append((method, path, auth))
        if (method, path) in self.routes:
            return self.routes[(method, path)]
        if path == REPOS.format(1) and auth.startswith("token ghs_"):
            ids = self.visible.get(int(auth.removeprefix("token ghs_")), [])
            return 200, {"total_count": len(ids), "repositories": [{"id": i} for i in ids]}
        return 502, None


def _installs(*pages: list[dict]) -> dict:
    """Маршруты списка установок по страницам и токены метаданных для каждой."""
    routes: dict = {("GET", INST.format(n)): (200, page) for n, page in enumerate(pages, 1)}
    for page in pages:
        for item in page:
            routes[("POST", f"/app/installations/{item['id']}/access_tokens")] = (
                201, {"token": f"ghs_{item['id']}"})
    return routes


def _repos(ids: list[int], total: int | None = None) -> dict:
    return {("GET", REPOS.format(1)): (200, {"total_count": len(ids) if total is None
                                             else total,
                                             "repositories": [{"id": i} for i in ids]})}


def test_identity_uses_jwt_not_gh_user(key) -> None:
    path, public = key
    http = Http({
        ("GET", "/app"): (200, {"slug": "df-probe-reviewer"}),
        ("GET", "/repos/o/p/installation"): (200, {"id": 9}),
        ("POST", "/app/installations/9/access_tokens"): (201, {"token": "ghs_x"}),
    })
    got = act_app_token.app_identity(5285716, path, "o/p", http=http, now=1_700_000_000)
    assert got == ("df-probe-reviewer[bot]", "ghs_x")
    # Подпись проверяется; срок — отдельно от часов прогона (ревизия b1, B1-16).
    claims = jwt.decode(http.seen[0][2].removeprefix("Bearer "), public, algorithms=["RS256"],
                        options={"verify_exp": False, "verify_iat": False})
    assert claims["iss"] == "5285716"
    assert (claims["iat"], claims["exp"]) == (1_700_000_000 - 60, 1_700_000_000 + 540)
    assert not any(p == "/user" for _, p, _ in http.seen)


def test_identity_unreadable_is_unavailable(key) -> None:
    """B3-8: ответ `/app` не принят — отказ этой проверки; установка и токен отвечают
    успешно, чтобы отключённая проверка не была подменена следующей."""
    http = Http({("GET", "/app"): (403, {"message": "x"}),
                 ("GET", "/repos/o/p/installation"): (200, {"id": 9}),
                 ("POST", "/app/installations/9/access_tokens"): (201, {"token": "ghs_x"})})
    got = act_app_token.app_identity(1, key[0], "o/p", http=http, now=0)
    assert isinstance(got, Unavailable) and got.reason == "GET /app: HTTP 403"


def test_installation_unreadable_is_unavailable(key) -> None:
    """Установка App на целевой репо не прочитана — отказ этой проверки."""
    http = Http({("GET", "/app"): (200, {"slug": "df"}),
                 ("GET", "/repos/o/p/installation"): (404, None),
                 ("POST", "/app/installations/9/access_tokens"): (201, {"token": "ghs_x"})})
    got = act_app_token.app_identity(1, key[0], "o/p", http=http, now=0)
    assert isinstance(got, Unavailable) and got.reason == "установка App на o/p: HTTP 404"


def test_installation_on_trust_repo_is_violation(key) -> None:
    http = Http({**_installs([{"id": 9}]), **_repos([7, 22])})
    got = act_app_token.installations_refusal(1, key[0], TRUST, http=http, now=0)
    assert got == ("approval-policy", "установка App 9 видит approval-policy (22)")


def test_installations_clean(key) -> None:
    http = Http({**_installs([{"id": 9}]), **_repos([7])})
    assert act_app_token.installations_refusal(1, key[0], TRUST, http=http, now=0) is None


def test_installation_token_refused_is_unavailable(key) -> None:
    """b4: токен метаданных установки не выдан — список не проверен, не «чисто»."""
    http = Http({("GET", INST.format(1)): (200, [{"id": 9}])})  # POST access_tokens → 502
    got = act_app_token.installations_refusal(1, key[0], TRUST, http=http, now=0)
    assert isinstance(got, Unavailable) and got.reason == "токен установки 9: HTTP 502"


def test_violation_on_second_installations_page(key) -> None:
    """B1-12: установка на репо доверия на второй странице не теряется."""
    first = [{"id": 1000 + n} for n in range(100)]
    http = Http(_installs(first, [{"id": 9}]), visible={9: [11]})
    got = act_app_token.installations_refusal(1, key[0], TRUST, http=http, now=0)
    assert got == ("df-trust", "установка App 9 видит df-trust (11)")


def test_full_last_page_requires_empty_next(key) -> None:
    """Ровно 100 установок: полнота — по пустой следующей странице, не по догадке."""
    page = [{"id": n} for n in range(1, 101)]
    http = Http(_installs(page))  # страница 2 не отвечает (502)
    got = act_app_token.installations_refusal(1, key[0], TRUST, http=http, now=0)
    assert isinstance(got, Unavailable) and "стр. 2" in got.reason
    http = Http({**_installs(page), ("GET", INST.format(2)): (200, [])})
    assert act_app_token.installations_refusal(1, key[0], TRUST, http=http, now=0) is None


def test_repositories_total_mismatch_is_unavailable(key) -> None:
    http = Http({**_installs([{"id": 9}]), **_repos([7], total=150)})
    got = act_app_token.installations_refusal(1, key[0], TRUST, http=http, now=0)
    assert isinstance(got, Unavailable) and "total_count" in got.reason


def test_http_does_not_follow_redirects() -> None:
    """B1-12: 3xx возвращается кодом — запрос с Authorization на новый адрес не идёт."""
    handler = act_app_token._NoRedirect()
    req = urllib.request.Request("https://api.github.com/app",
                                 headers={"Authorization": "Bearer x"})
    assert handler.redirect_request(req, None, 302, "Found", {},
                                    "https://evil.example/app") is None
    assert any(isinstance(h, act_app_token._NoRedirect)
               for h in act_app_token._OPENER.handlers)


# --- сквозной App → act_premerge → load_trust (ревизия b1, B1-11) -------------------

def _app_world(monkeypatch, key, env: dict[str, str], visible: dict[int, list[int]]):
    from pathlib import Path

    from governance import act_premerge, act_trust
    from tests.test_act_premerge import World

    world = World(monkeypatch)
    world.real_perimeter()
    world.creds = act_trust.credentials(env, agent_dir=Path("/x/review"),
                                        merge_dir=Path("/x/merge"))
    world.perms = {"env:GH_TOKEN": {}}  # токен установки: `permissions` в ответе нет
    world.installations = act_premerge.app_installations(
        1, key[0], http=Http(_installs([{"id": 9}]), visible))
    return world


def test_app_mode_premerge_clean(monkeypatch, key) -> None:
    """Запуск с `GH_TOKEN=""`: производный токен не держится и не самоотчитывается."""
    world = _app_world(monkeypatch, key, {"GH_TOKEN": ""}, {9: [7]})
    assert world.run() == 0 and world.journal.recorded == []


def test_app_token_leaked_into_env_is_unset(monkeypatch, key, capsys) -> None:
    """Двойник: токен установки в `GH_TOKEN` — самоотчёт невозможен (§6.2), 2."""
    world = _app_world(monkeypatch, key, {"GH_TOKEN": "ghs_inst"}, {9: [7]})
    assert world.run() == 2 and world.journal.recorded == []
    assert "самоотчёт env:GH_TOKEN" in capsys.readouterr().err


def test_app_installation_on_policy_repo_registered(monkeypatch, key) -> None:
    world = _app_world(monkeypatch, key, {"GH_TOKEN": ""}, {9: [22]})
    assert world.run() == 2
    assert [r[0] for r in world.journal.recorded] == ["approval-policy"]
```

`tests/test_merge_pr.py`: App mode — `gh api user` is not called (stub log), `uv` is called with
`act_app_token.py` and then `act_premerge.py … --merger <slug>[bot] --merger-type Bot --app-id …
--app-key …`, and the stub log line for `act_premerge.py` carries `GH_TOKEN=[]` (the Task 15 `uv`
stub writes the value; B1-11), while the subsequent `gh` merge call carries the installation
`GH_TOKEN`; App mode on a PR without the label → 2; previous mode (without `MERGE_APP_*`) unchanged
(existing tests green). The `uv` stub in App tests prints two lines (`UV_STUB_OUT`) per
`act_app_token.py` call.

- [ ] **Step 2: Run** `uv run --group governance pytest tests/test_act_app_token.py tests/test_merge_pr.py -v` → FAIL

- [ ] **Step 3: Implement** — `governance/act_app_token.py`:

```python
"""Личность GitHub App для обвязки мержа (спека §9.4) и самоотчёт установок (§6.2).

Исполняется `merge-pr.sh` файлом (форма Task 15). JWT — `pyjwt[crypto]`
(группа governance, пин в uv.lock); HTTP — stdlib `urllib`, без перенаправлений.
"""

from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, "") and "governance" not in sys.modules:
    import importlib.util

    _pkg_dir = Path(__file__).resolve().parent
    _spec = importlib.util.spec_from_file_location(
        "governance", _pkg_dir / "__init__.py", submodule_search_locations=[str(_pkg_dir)]
    )
    assert _spec is not None and _spec.loader is not None
    _pkg = importlib.util.module_from_spec(_spec)
    sys.modules["governance"] = _pkg
    _spec.loader.exec_module(_pkg)

import argparse  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
import urllib.error  # noqa: E402
import urllib.request  # noqa: E402
from collections.abc import Callable, Mapping  # noqa: E402

from governance.act_time import Unavailable  # noqa: E402

API = "https://api.github.com"
PER_PAGE = 100
MAX_PAGES = 50
Http = Callable[..., tuple[int, object]]
Found = tuple[str, str] | Unavailable | None
"""Как `act_trust.Found`: нарушение `(роль репо, деталь)`, недоступность или чисто."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """3xx не исполняется: ответ возвращается кодом (Authorization не уезжает)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _http(method: str, path: str, auth: str, body: dict | None = None) -> tuple[int, object]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        "Accept": "application/vnd.github+json", "Authorization": auth,
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "devtools-act-app"})
    try:
        with _OPENER.open(req, timeout=30) as answer:
            return answer.status, json.loads(answer.read() or b"null")
    except urllib.error.HTTPError as err:
        return err.code, None
    except (OSError, ValueError) as exc:
        return 0, str(exc)


def _pages(http: Http, path: str, auth: str, field: str | None) -> list | Unavailable:
    """Все страницы списка: до первой неполной страницы (полнота по построению).

    `field` — ключ списка в объекте с `total_count` (тогда сумма сверяется с
    ним); `None` — ответ сам список. Больше `MAX_PAGES` — `Unavailable`."""
    items: list = []
    total: object = None
    for page in range(1, MAX_PAGES + 1):
        status, data = http("GET", f"{path}?per_page={PER_PAGE}&page={page}", auth)
        chunk = data.get(field) if field and isinstance(data, dict) else data
        if status != 200 or not isinstance(chunk, list):
            return Unavailable(f"GET {path} (стр. {page}): HTTP {status}")
        if field:
            total = data.get("total_count") if isinstance(data, dict) else None
        items.extend(chunk)
        if len(chunk) < PER_PAGE:
            if field and total != len(items):
                return Unavailable(f"GET {path}: {len(items)} из total_count={total!r}")
            return items
    return Unavailable(f"GET {path}: больше {MAX_PAGES} страниц")


def _jwt(app_id: int, key: Path, now: int) -> str:
    import jwt

    claims = {"iat": now - 60, "exp": now + 540, "iss": str(app_id)}
    return jwt.encode(claims, key.read_bytes(), algorithm="RS256")


def _token(http: Http, bearer: str, installation: int, body: dict | None = None) -> str | Unavailable:
    status, data = http("POST", f"/app/installations/{installation}/access_tokens", bearer, body)
    token = data.get("token") if isinstance(data, dict) else None
    if status != 201 or not isinstance(token, str):
        return Unavailable(f"токен установки {installation}: HTTP {status}")
    return token


def app_identity(app_id: int, key: Path, repo: str, *, http: Http = _http,
                 now: int | None = None) -> tuple[str, str] | Unavailable:
    """`(<slug>[bot], токен установки на repo)` — личность без `gh api user` (403)."""
    bearer = "Bearer " + _jwt(app_id, key, int(time.time()) if now is None else now)
    status, data = http("GET", "/app", bearer)
    slug = data.get("slug") if isinstance(data, dict) else None
    if status != 200 or not isinstance(slug, str) or not slug:
        return Unavailable(f"GET /app: HTTP {status}")
    status, data = http("GET", f"/repos/{repo}/installation", bearer)
    installation = data.get("id") if isinstance(data, dict) else None
    if status != 200 or type(installation) is not int:
        return Unavailable(f"установка App на {repo}: HTTP {status}")
    token = _token(http, bearer, installation)
    if isinstance(token, Unavailable):
        return token
    return f"{slug}[bot]", token


def installations_refusal(app_id: int, key: Path, trust_repos: Mapping[str, int], *,
                          http: Http = _http, now: int | None = None) -> Found:
    """Установка App, видящая репо доверия, — нарушение `(роль, деталь)` (§6.2:
    проверяется держатель ключа, не производный токен). Oба списка — со всеми
    страницами (ревизия b1, B1-12); неполный — `Unavailable`, не «чисто»."""
    bearer = "Bearer " + _jwt(app_id, key, int(time.time()) if now is None else now)
    installations = _pages(http, "/app/installations", bearer, None)
    if isinstance(installations, Unavailable):
        return installations
    for item in installations:
        ident = item.get("id") if isinstance(item, dict) else None
        if type(ident) is not int:
            return Unavailable("установка без id")
        token = _token(http, bearer, ident, {"permissions": {"metadata": "read"}})
        if isinstance(token, Unavailable):
            return token
        repos = _pages(http, "/installation/repositories", f"token {token}", "repositories")
        if isinstance(repos, Unavailable):
            return Unavailable(f"репо установки {ident}: {repos.reason}")
        seen = {r.get("id") for r in repos if isinstance(r, dict)}
        for role, repo_id in trust_repos.items():
            if repo_id in seen:
                return role, f"установка App {ident} видит {role} ({repo_id})"
    return None


def main(argv: list[str] | None = None) -> int:
    """CLI для `merge-pr.sh`: две строки — `<slug>[bot]` и токен; иначе код 2."""
    p = argparse.ArgumentParser(prog="act_app_token")
    p.add_argument("--app-id", required=True, type=int)
    p.add_argument("--key", required=True, type=Path)
    p.add_argument("--repo", required=True)
    args = p.parse_args(argv)
    got = app_identity(args.app_id, args.key, args.repo)
    if isinstance(got, Unavailable):
        print(f"act_app_token: {got.reason}", file=sys.stderr)
        return 2
    print(got[0])
    print(got[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

(Pagination — both lists are read until the first incomplete page (`per_page=100`); for
`/installation/repositories` the total is compared against `total_count`; more than `MAX_PAGES`
pages, any page error, or a mismatch — `Unavailable`, not "clean" (revision b1, B1-12). Redirects
are not followed: `_NoRedirect` returns a 3xx code — the `Authorization` header does not leak to
another host.)

`merge-pr.sh` — profile:

```sh
app_mode=0
if [ -n "${MERGE_APP_ID:-}" ] || [ -n "${MERGE_APP_KEY:-}" ]; then
    [ -n "${MERGE_APP_ID:-}" ] && [ -n "${MERGE_APP_KEY:-}" ] || die 2 "App-режим: \
нужны оба MERGE_APP_ID и MERGE_APP_KEY"
    app_mode=1
fi
```

preflight (instead of `gh api user` when `app_mode=1`; the call itself — after reading PR facts, because
App mode eligibility depends on the label and branch form):

```sh
if [ "$app_mode" -eq 1 ]; then
    case "$head_ref" in
        $candidate_glob) has_label "$HUMAN_APPROVAL_LABEL" || die 2 "App-режим только для \
candidate review/v1 (метка $HUMAN_APPROVAL_LABEL)" ;;
        *) die 2 "App-режим только для candidate review/v1" ;;
    esac
    app_out=$(cd "$script_dir" && UV_PROJECT_ENVIRONMENT="$premerge_env" \
        uv run --frozen --exact --group governance --no-config --no-env-file \
        python -I "$script_dir/governance/act_app_token.py" \
        --app-id "$MERGE_APP_ID" --key "$MERGE_APP_KEY" --repo "$slug") \
        || die 2 "App-режим: личность App не установлена"
    login=$(printf '%s\n' "$app_out" | sed -n '1p')
    GH_TOKEN=$(printf '%s\n' "$app_out" | sed -n '2p')
    export GH_TOKEN
    merger_type="Bot"
fi
```

`gh_a()` in App mode does not set `GH_CONFIG_DIR` (the token is `GH_TOKEN`). Checks
`${#GH_TOKEN} -gt 0` and login form (`*[bot]`) — `die 2`. Launching precheck (Task 15 block) in
App mode — as a separate line of the same form, with empty `GH_TOKEN` and the App key:

```sh
        if [ "$app_mode" -eq 1 ]; then
            premerge_out=$(cd "$script_dir" && GH_TOKEN="" \
                UV_PROJECT_ENVIRONMENT="$premerge_env" \
                uv run --frozen --exact --group governance --no-config --no-env-file \
                python -I "$script_dir/governance/act_premerge.py" \
                --repo "$slug" --pr "$pr" --head "$head_oid" --head-ref "$head_ref" \
                --merge-profile "$MERGE_GH_CONFIG_DIR" --merger "$login" \
                --merger-type "$merger_type" \
                --app-id "$MERGE_APP_ID" --app-key "$MERGE_APP_KEY") || premerge_rc=$?
        else
            premerge_out=$(…форма Task 15 без изменений…) || premerge_rc=$?
        fi
```

(`tests/harness_trust.py:151–158` already strips all leading environment assignments before checking
the launch form — the `GH_TOKEN=""` prefix does not require editing the protected file; verified by
review b2.)

`governance/act_premerge.py` — App mode (function before `_parser`; `_parser` and `real_deps`):

```python
def app_installations(app_id: int, key: Path, *, http: Any = None) -> Installations:
    """Самоотчёт установок App у держателя ключа (§6.2; ревизия b1, B1-11).

    Производный токен установки предпроверка не держит (`merge-pr.sh` запускает
    её с `GH_TOKEN=""`), поэтому `_self_report` его не опрашивает; прочие
    credentials процесса (`GITHUB_TOKEN`, профили) проверяются как обычно."""
    from governance import act_app_token

    def check(binding: act_trust.Binding) -> act_trust.Found:
        repos = {"approval-policy": binding.approval_policy_repository_id,
                 "df-trust": binding.df_trust_repository_id}
        extra = {} if http is None else {"http": http}
        return act_app_token.installations_refusal(app_id, key, repos, **extra)

    return check
```

```python
    p.add_argument("--app-id", type=int, default=None)
    p.add_argument("--app-key", type=Path, default=None)
```

in `main` after parsing: `(args.app_id is None) != (args.app_key is None)` → `parser.error`
("App mode: both --app-id and --app-key are required"); `real_deps` adds
`installations=app_installations(args.app_id, args.app_key) if args.app_id is not None else
None`.

- [ ] **Step 4: Run** → PASS; `shellcheck merge-pr.sh`; full suite.
- [ ] **Step 5: Commit**

```bash
git add merge-pr.sh governance/act_app_token.py governance/act_premerge.py pyproject.toml \
  uv.lock tests/test_merge_pr.py tests/test_act_app_token.py
git commit -m "feat(merge-pr): App-режим — личность через JWT и токен установки, самоотчёт установок"
```

### Task 16: Migration barrier and affected-requests report

**Files:**
- Create: `governance/act_barrier.py` (+ `make act-barrier` in `Makefile`)
- Create: `tests/act_mutation.py` (mandatory mutation pass over the registry, Step 4a); its
  result — `docs/superpowers/plans/2026-10-12-approval-act-review.runs/act-mutation-<sha>.json`
  (SDD branch workspace, committed together with the task)
- Test: `tests/test_act_barrier.py`; `tests/test_act_identity_table.py` (meta-test of the
  identity table for all of Part B, revision b2 — the last task of Part B, when all judgment
  sites are already in the code)

**Interfaces:**
- Consumes: Tasks 10 (`act_settings`), 12a (`act_identity`), 13 (`approval_branches`), 14
  (`live_policy`); `Ops.prs_by_head_prefix` (full PR history, GraphQL with pagination; failure —
  `RuntimeError`), `Ops.pr_facts`, `Ops.repo_file_fact`, `Ops.brief_pr_fact` (PR files),
  `Ops.default_branch_fact`, `Ops.pr_comments_fact`, `Ops.comment`.
- Produces: `BarrierReport(items: tuple[str, ...], complete: bool, gaps: tuple[str, ...])`;
  `live_unmarked(product, ops, *, humans, confirmed, attested, draining, runs) -> BarrierReport`;
  `live_review_requests(products, ops) -> BarrierReport`;
  `invalidate(product, ops, pr, *, humans, caller) -> str`;
  CLI `python -m governance.act_barrier --product owner/repo [--confirm-resolved <pr>]…
  [--attest-drained <installation>]… [--invalidate <pr>] [--json]`; exits: 0 — empty and
  complete; 1 — live requests exist (prints); 3 — incomplete (prints gaps). Calls `darkfactory
  setup-repo apply` (spec B) in human context — twice: before proposing the activation PR and
  immediately before merging it.

Completeness — **from the forge**, local ledgers — additionally (another installation is not
locally visible):
1. All PRs of the product (`prs_by_head_prefix(product, "")`; failure — `gaps`) in candidate,
   finalize (`approval_branches`) or `brief/*` form.
2. OPEN candidate/finalize without a **valid** `review/v1` manifest of this request at the head
   (strict `parse_manifest` + `act_identity.manifest_refusal` by identity
   `(product, ws_id, request_id)` from the branch; invalid YAML, wrong workstream or key — not
   a marker; revision b1, B1-13), OPEN brief-PR (v1 request; `v2` — Task 17) → `items`. MERGED
   legacy-candidate **is resolved** only if its finalize is merged and **every node submitted to
   the candidate for approval** — the candidate diff files with `status: approval_pending` at its
   head, the composition is established independently of finalize — carries `status: approved`
   with this candidate's signature (`approved_by = mergedBy`, `approved_at = mergedAt`) or the
   signature of a later act (`approved_at > mergedAt` — node covered later) in the base head;
   empty composition — `items` ("resolve manually"); otherwise — `items`
   ("merged-but-unrecorded / pending-finalize"); unestablished composition or head — `gaps`.
   Node pins are not judged by the barrier (plan implementer decision R-15: pin drift after a
   legitimate old act is the node's debt, not a live request; the cost — a node with such debt
   will pass the barrier and hit the delivery gate). The finalize branch name and its composition
   are not considered during parsing.
3. Explicit invalidation (§10 p. 2, `act_migrated`): `--invalidate <pr>` (human context)
   writes the `RequestIdentity.migration_marker` comment to the PR —
   `<!-- act-migrated: <product>/<ws_id>/<request-key> -->`; the barrier accepts the marker only
   verbatim for this PR's identity, from a login in `human_approvers` of the **current
   activation** and without edits (`last_edited_at is None`); the local ledger receives
   `invalidated: act_migrated` only in a run with the same `(repo_slug, ws_id)` (B1-14: the same
   key in a different workstream — a different request).
4. MERGED brief-PR with v1 request: the stamp lives only in the installation's `run_dir`; without
   local evidence (a run with `interview.approval == {repo: product, pr}` and the file
   `brief-approval/customer-brief.md`) — `items` with the note "requires human confirmation",
   removed only by `--confirm-resolved <pr>` (flag — human context CLI only).
5. Local ledgers (`rs.all_run_ids`/`rs.load` for product runs): a live request without a marker
   that hasn't yet reached a PR — `items`; unreadable ledger — `gaps`.
6. Completeness preconditions: `act_settings.load_settings(config_home(env)).draining` (otherwise
   `gaps` "draining not enabled" — an empty list without stopping creation proves nothing) and
   `--attest-drained <installation>…` (otherwise `gaps` "draining of other installations not
   confirmed").

`live_review_requests` (Q9 preview for spec B): live `review/v1` requests for all products of the
source — OPEN candidates with manifests; unavailable product → `gaps`; empty list with `gaps`
— never "no consequences".

- [ ] **Step 1: Write the failing tests** — `tests/test_act_barrier.py`:

```python
"""Барьер миграции по форджу (§10, Q9; Task 16)."""

from __future__ import annotations

import pytest

from governance import act_barrier
from governance import approval_branches as ab
from governance import run_state as rs
from governance.act_identity import RequestIdentity
from governance.act_request import NodeEntry, NodeRequest, PolicyPin, render_manifest
from governance.brief_facts import BriefPrFacts, DefaultBranch, PrComment
from governance.facts import Fact, Outcome

P = "owner/p"
HEAD = "1" * 40
TIP = "9" * 40
CAND = ab.candidate_branch("ws-7", 2, 1, 1)
FINAL = ab.finalize_branch("ws-7", 2, 1, 1)
NODE = "workstreams/ws-7/spec/10-requirements.md"
NODE2 = "workstreams/ws-7/spec/20-design.md"
IDENT = RequestIdentity(P, "ws-7", "approve-2-1-1")
MARK = IDENT.migration_marker
PENDING = "---\nstatus: approval_pending\n---\nbody\n"


@pytest.fixture(autouse=True)
def _runs(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Локальные леджеры — только стенда, не настоящего out/governance-runs."""
    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")


def manifest(ws_id: str = "ws-7", request_id: str = "approve-2-1-1", product: str = P) -> str:
    return render_manifest(NodeRequest(
        request_id, ws_id, product, {"requirements": NodeEntry(NODE, "h", 1)},
        {"requirements": {}}, PolicyPin("owner/approval-policy", "main", "a" * 40, {})))


def signed(by: str = "alice", at: str = "2026-10-01T10:00:00Z") -> str:
    return f"---\nstatus: approved\napproved_by: {by}\napproved_at: '{at}'\n---\nbody\n"


class Ops:
    def __init__(self, prs: list[dict], **kw: object) -> None:
        self.prs = prs
        self.files: dict[tuple[str, str], str] = {(HEAD, NODE): PENDING, **kw.get("files", {})}
        self.manifests: dict[str, str] = kw.get("manifests", {})  # head sha -> текст
        self.comments: dict[int, list[PrComment]] = kw.get("comments", {})
        self.pr_files: dict[int, tuple] = kw.get("pr_files", {})
        self.fail_list = kw.get("fail_list", False)
        self.posted: list[tuple[int, str]] = []

    def prs_by_head_prefix(self, slug: str, prefix: str) -> list[dict]:
        if self.fail_list:
            raise RuntimeError("graphql: pagination broken")
        return self.prs

    def pr_facts(self, slug: str, pr: int) -> dict:
        rec = next(p for p in self.prs if p["number"] == pr)
        return {"headRefOid": rec.get("head", HEAD), "mergedBy": {"login": "alice"},
                "mergedAt": "2026-10-01T10:00:00Z", "state": rec["state"]}

    def repo_file_fact(self, slug: str, sha: str, path: str) -> Fact[str]:
        if "/approvals/requests/" in path:
            text = self.manifests.get(sha)
        else:
            text = self.files.get((sha, path))
        return Fact(Outcome.FOUND, text, "ok") if text else Fact(Outcome.ABSENT, None, "absent")

    def brief_pr_fact(self, slug: str, pr: int) -> Fact[BriefPrFacts]:
        files = self.pr_files.get(pr, ((NODE, "MODIFIED"),))
        return Fact(Outcome.FOUND, BriefPrFacts(pr, "MERGED", "master", CAND, HEAD, files,
                                                "ai-prosto", "2026-10-01T10:05:00Z",
                                                "f" * 40), "ok")

    def default_branch_fact(self, slug: str) -> Fact[DefaultBranch]:
        return Fact(Outcome.FOUND, DefaultBranch("master", TIP), "ok")

    def pr_comments_fact(self, slug: str, pr: int) -> Fact[list[PrComment]]:
        return Fact(Outcome.FOUND, self.comments.get(pr, []), "ok")

    def comment(self, slug: str, pr: int, body: str) -> None:
        self.posted.append((pr, body))


def run(ops: Ops, **kw: object) -> act_barrier.BarrierReport:
    args = dict(humans=frozenset({"alice"}), confirmed=frozenset(), attested=("fleet",),
                draining=True, runs=())
    args.update(kw)
    return act_barrier.live_unmarked(P, ops, **args)


def pr(number: int, branch: str, state: str, **kw: object) -> dict:
    return {"number": number, "headRefName": branch, "state": state, "title": "", "body": "",
            **kw}


def test_identity_only_for_request_branches() -> None:
    """b4: идентичность заявки — только у веток формы candidate/finalize."""
    assert act_barrier._identity(P, CAND) == IDENT
    assert act_barrier._identity(P, FINAL) == IDENT
    assert act_barrier._identity(P, "brief/ws-7") is None


def test_without_attestation_incomplete() -> None:
    got = run(Ops([]), attested=())
    assert got.items == () and not got.complete
    assert got.gaps == ("draining других установок не подтверждён (--attest-drained)",)


def test_clean_and_attested_complete() -> None:
    got = run(Ops([]))
    assert got == act_barrier.BarrierReport((), True, ())


def test_draining_off_incomplete() -> None:
    got = run(Ops([]), draining=False)
    assert not got.complete and got.gaps == ("draining не включён (act.toml act_migration)",)


@pytest.mark.parametrize("branch,item", [
    (CAND, "#5 candidate OPEN без маркера: манифеста нет в голове; маркера миграции нет"),
    (FINAL, "#5 finalize OPEN без маркера: манифеста нет в голове; маркера миграции нет"),
    ("brief/ws-7", "#5 brief-PR OPEN — заявка v1 без маркера"),
], ids=["candidate", "finalize", "brief"])
def test_open_unmarked_stage_is_live(branch: str, item: str) -> None:
    """`_marked` × NO_MANIFEST_FILE (candidate/finalize); `_judge` × brief OPEN."""
    assert run(Ops([pr(5, branch, "OPEN")])).items == (item,)


def test_open_review_candidate_is_not_a_barrier() -> None:
    got = run(Ops([pr(5, CAND, "OPEN")], manifests={HEAD: manifest()}))
    assert got.items == ()


@pytest.mark.parametrize("text,reason", [
    ("act: review/v1\n", "манифест не разобран"),  # не манифест: строгий разбор
    ("schema: [не yaml\n", "манифест не разобран"),
    (manifest(ws_id="ws-8"), "манифест чужой заявки: манифест: ws_id"),
    (manifest(request_id="approve-2-1-2"), "манифест чужой заявки: манифест: request_id"),
    (manifest(product="owner/q"), "манифест чужой заявки: манифест: product"),
], ids=["not_manifest", "bad_yaml", "ws_id", "request_id", "product"])
def test_malformed_or_foreign_manifest_is_not_a_marker(text: str, reason: str) -> None:
    """B1-13/B1-14/b4: найденный файл — ещё не манифест этой заявки; причина — своя."""
    got = run(Ops([pr(5, CAND, "OPEN")], manifests={HEAD: text}))
    assert len(got.items) == 1 and reason in got.items[0]


def test_merged_legacy_with_signed_node_is_resolved() -> None:
    ops = Ops([pr(5, CAND, "MERGED"), pr(6, FINAL, "MERGED")],
              files={(TIP, NODE): signed()})
    assert run(ops).items == ()


def test_merged_legacy_without_signature_in_base_is_live() -> None:
    ops = Ops([pr(5, CAND, "MERGED"), pr(6, FINAL, "MERGED")],
              files={(TIP, NODE): signed(by="bob", at="2026-09-01T00:00:00Z")})
    assert run(ops).items == (f"#5 candidate MERGED: {NODE} — подпись другого акта "
                              "— merged-but-unrecorded",)


def test_unapproved_node_in_base_is_live() -> None:
    """B3-3: подпись этого акта есть, но статус узла в базе — не `approved` (`_signed`)."""
    text = signed().replace("status: approved", "status: approval_pending")
    ops = Ops([pr(5, CAND, "MERGED"), pr(6, FINAL, "MERGED")], files={(TIP, NODE): text})
    items = run(ops).items
    assert len(items) == 1 and "статус узла в базе не approved" in items[0]


def test_node_covered_later_is_resolved() -> None:
    ops = Ops([pr(5, CAND, "MERGED"), pr(6, FINAL, "MERGED")],
              files={(TIP, NODE): signed(by="bob", at="2026-10-05T00:00:00Z")})
    assert run(ops).items == ()


def test_partial_finalize_leaves_candidate_live() -> None:
    """B1-13: candidate отдал два узла; finalize подписал один — заявка не разобрана."""
    ops = Ops([pr(5, CAND, "MERGED"), pr(6, FINAL, "MERGED")],
              pr_files={5: ((NODE, "MODIFIED"), (NODE2, "MODIFIED")),
                        6: ((NODE, "MODIFIED"),)},
              files={(HEAD, NODE2): PENDING, (TIP, NODE): signed()})
    got = run(ops)
    assert got.items == (f"#5 candidate MERGED: {NODE2} — узла нет в базе "
                         "— merged-but-unrecorded",)


def test_empty_finalize_does_not_resolve() -> None:
    """B1-13: состав берётся из candidate, а не из (пустого) finalize."""
    ops = Ops([pr(5, CAND, "MERGED"), pr(6, FINAL, "MERGED")], pr_files={6: ()})
    assert run(ops).items == (f"#5 candidate MERGED: {NODE} — узла нет в базе "
                              "— merged-but-unrecorded",)


def test_candidate_without_pending_nodes_is_live() -> None:
    ops = Ops([pr(5, CAND, "MERGED"), pr(6, FINAL, "MERGED")],
              files={(HEAD, NODE): signed()})
    got = run(ops)
    assert len(got.items) == 1 and "узлов на одобрении не найдено" in got.items[0]


@pytest.mark.parametrize("finalize", [None, "OPEN", "CLOSED"], ids=["absent", "open", "closed"])
def test_merged_candidate_without_finalize_is_live(finalize: str | None) -> None:
    """B3-3: finalize нет / открыт / закрыт без мержа — заявка не разобрана."""
    prs = [pr(5, CAND, "MERGED")] + ([pr(6, FINAL, finalize)] if finalize else [])
    got = run(Ops(prs, files={(TIP, NODE): signed()}))
    assert got.items[0] == ("#5 candidate MERGED без смёрженного finalize — "
                            "pending-finalize")


def test_human_migration_marker_resolves() -> None:
    marker = PrComment("c1", "alice", MARK, "2026-10-10T00:00:00Z", None)
    assert run(Ops([pr(5, CAND, "OPEN")], comments={5: [marker]})).items == ()


@pytest.mark.parametrize("comment,reason", [
    (PrComment("c1", "ai-prosto", MARK, "t", None), "маркер не от human_approvers"),
    (PrComment("c1", "alice", MARK, "t", "2026-10-11"), "маркер правлен"),
    (PrComment("c1", "alice", "<!-- act-migrated: approve-2-1-1 -->", "t", None),
     "маркер не этой заявки"),
    (PrComment("c1", "alice", RequestIdentity(P, "ws-8", "approve-2-1-1").migration_marker,
               "t", None), "маркер не этой заявки"),
    (PrComment("c1", "alice", RequestIdentity(P, "ws-7", "approve-9-9-9").migration_marker,
               "t", None), "маркер не этой заявки"),
    (PrComment("c1", "alice", RequestIdentity("owner/q", "ws-7", "approve-2-1-1")
               .migration_marker, "t", None), "маркер не этой заявки"),
], ids=["author", "edited", "old_form", "ws_id", "request_id", "product"])
def test_marker_must_be_human_unedited_and_this_request(comment: PrComment, reason: str) -> None:
    """B1-14/b4: маркер агента, правленый, старой формы или с чужой идентичностью —
    отвергнут с причиной своей проверки."""
    got = run(Ops([pr(5, CAND, "OPEN")], comments={5: [comment]}))
    assert len(got.items) == 1 and got.items[0].endswith(reason)


def test_merged_brief_needs_human_confirmation() -> None:
    ops = Ops([pr(7, "brief/ws-7", "MERGED")])
    got = run(ops)
    assert len(got.items) == 1 and "--confirm-resolved 7" in got.items[0]
    assert run(ops, confirmed=frozenset({7})).items == ()


def _brief_runs(monkeypatch, tmp_path, runs: dict[str, tuple[dict, bool]]) -> None:
    """Локальные прогоны: `interview.approval` и наличие штампа брифа."""
    from types import SimpleNamespace

    states = {rid: SimpleNamespace(interview={"approval": approval}, repo_slug=P,
                                   ws_id="ws-7", ops={}) for rid, (approval, _s) in runs.items()}
    for rid, (_a, stamped) in runs.items():
        if stamped:
            (tmp_path / rid / "brief-approval").mkdir(parents=True)
            (tmp_path / rid / "brief-approval" / "customer-brief.md").write_text("x")
    monkeypatch.setattr(rs, "all_run_ids", lambda: list(states))
    monkeypatch.setattr(rs, "load", lambda rid: states[rid])
    monkeypatch.setattr(rs, "run_dir", lambda rid: tmp_path / rid)


@pytest.mark.parametrize("approval,stamped,reason", [
    ({"repo": P, "pr": 7}, True, None),
    ({"repo": "owner/q", "pr": 7}, True, "нет прогона с interview.approval этого PR"),
    ({"repo": P, "pr": 8}, True, "нет прогона с interview.approval этого PR"),
    ({"repo": P, "pr": 7}, False, "нет файла штампа брифа"),
], ids=["match", "other_product", "other_pr", "no_stamp"])
def test_local_brief_stamp_binds_product_pr_and_file(monkeypatch, tmp_path, approval,
                                                     stamped, reason) -> None:
    """B3-2/B3-3: штамп брифа доказывает разбор только своего продукта, своего PR и при
    наличии файла штампа (`_local_brief_stamp`); причина отказа — своя."""
    _brief_runs(monkeypatch, tmp_path, {"r1": (approval, stamped)})
    got = run(Ops([pr(7, "brief/ws-7", "MERGED")]))
    if reason is None:
        assert got.items == ()
    else:
        assert len(got.items) == 1 and reason in got.items[0]


def test_local_live_request_without_pr_is_item(monkeypatch) -> None:
    """B3-2: живая заявка локального леджера без маркера, не дошедшая до PR — пункт
    (`_local_items`); заявка другого продукта — нет."""
    from types import SimpleNamespace

    from governance import approval_ledger as al

    states = {"r1": SimpleNamespace(repo_slug=P), "r2": SimpleNamespace(repo_slug="owner/q")}
    monkeypatch.setattr(rs, "load", lambda rid: states[rid])
    monkeypatch.setattr(al, "live_requests", lambda state: [((2, 1, 1), {})])
    got = run(Ops([]), runs=("r1", "r2"))
    assert got.items == ("r1:approve-2-1-1 — заявка без маркера до PR",)


def test_unreadable_local_ledger_incomplete(monkeypatch) -> None:
    """B3-2: нечитаемый леджер прогона — пробел полноты, а не «пусто» (`live_unmarked`)."""
    def broken(run_id):
        raise ValueError("битый run.json")

    monkeypatch.setattr(rs, "load", broken)
    got = run(Ops([]), runs=("r1",))
    assert not got.complete and "леджер r1 не читается" in got.gaps[0]


def test_broken_pagination_incomplete() -> None:
    got = run(Ops([], fail_list=True))
    assert not got.complete and got.items == ()
    assert got.gaps == ("список PR owner/p неполон: graphql: pagination broken",)


def test_invalidate_posts_marker_for_human_only() -> None:
    ops = Ops([pr(5, CAND, "OPEN")])
    act_barrier.invalidate(P, ops, 5, humans=frozenset({"alice"}), caller="alice")
    assert ops.posted == [(5, MARK)]
    with pytest.raises(RuntimeError, match="human_approvers"):
        act_barrier.invalidate(P, ops, 5, humans=frozenset({"alice"}), caller="ai-prosto")


def test_invalidate_touches_only_selected_workstream(monkeypatch) -> None:
    """B1-14: тот же ключ approve-2-1-1 в двух воркстримах — инвалидируется один."""
    from types import SimpleNamespace

    from governance import approval_ledger as al

    states = {"r7": SimpleNamespace(repo_slug=P, ws_id="ws-7",
                                    ops={"approve-2-1-1": {"status": al.STATUS_STARTED}}),
              "r8": SimpleNamespace(repo_slug=P, ws_id="ws-8",
                                    ops={"approve-2-1-1": {"status": al.STATUS_STARTED}})}
    hit: list[str] = []
    monkeypatch.setattr(rs, "all_run_ids", lambda: list(states))
    monkeypatch.setattr(rs, "load", lambda run_id: states[run_id])
    monkeypatch.setattr(al, "invalidate_request",
                        lambda state, key, reason: hit.append(state.ws_id))
    act_barrier.invalidate(P, Ops([pr(5, CAND, "OPEN")]), 5, humans=frozenset({"alice"}),
                           caller="alice")
    assert hit == ["ws-7"]


def test_review_preview_unavailable_product_incomplete() -> None:
    good = Ops([pr(5, CAND, "OPEN")], manifests={HEAD: manifest()})
    bad = Ops([], fail_list=True)
    got = act_barrier.live_review_requests({"owner/p": good, "owner/b": bad})
    assert len(got.items) == 1 and not got.complete
    assert got.gaps == ("owner/b: список PR неполон — graphql: pagination broken",)
```

Identity table meta-test (revisions b2–b4, R-17: exhaustive classification of Part B definitions
by the rule "check-refusal = judgment site", exact reason per row; the table in the revision section
is a human-readable copy) — `tests/test_act_identity_table.py`:

```python
"""Таблица идентичности судимых объектов: исчерпывающая классификация определений
части B (ревизии b2–b4, R-17; правило «класс, а не экземпляр»).

Механизм (ревизия b4), каждое свойство — отдельный мета-тест:

1. Состав. Рекурсивный обход AST (вложенные функции и классы, `async def`,
   определения под `if`/`try`) всех модулей части B и перечисленных дополнений
   части B в существующие модули; каждое определение — ровно в одном реестре.
2. Классификация по правилу, а не по имени. `NOT_JUDGMENT` допустим, только если в
   собственном теле функции нет условного пути к отказу (`raise`, `return
   Unavailable/Rejected/Violation/_Stop/LegacyHalt`, `cls(..., error=…)`,
   `_unresolved`, `_invalidate`, ответ `unavailable:`/`not_approved:`, условный
   `return False`, форма «отказ | None», отказ, присвоенный имени и возвращённый
   позже); ложные срабатывания — `GUARD_EXEMPT` с причиной. Детектор — ПЕРЕКРЁСТНАЯ
   проверка формы, а не доказательство полноты: отказ иной формы (доменный объект,
   вызов помощника, вернувший отказ) он не видит. Реестр ведёт ревьюер задачи: каждое
   новое определение части B и каждая новая проверка внутри изменённой существующей
   функции (`MODIFIED_EXISTING`) вносятся руками при ревью, с двойником.
3. Точная причина. Строка `JUDGMENT` = компонент × функция проверки × литерал
   проверки (встречается в её исходнике ровно один раз — то есть принадлежит одной
   проверке) × двойник × литерал утверждения: по AST литерал (или имя, связанное с
   ним) входит в `assert` о результате либо в `pytest.raises(..., match=…)` —
   утверждение только о типе или коде выхода не засчитывается; механизм проверяется
   собственными отрицательными двойниками (`test_reason_link_mechanism`).
4. Маркеры положительного суждения — перекрёстная проверка (`MARKERS`).

Мутационная проверка строк (обойти проверку → двойник падает на утверждении, а не
исключением) обязательна перед коммитом Task 16 по ВСЕМ строкам, включая стенд
`World` (`tests/act_mutation.py`, Task 16 Step 4a).
"""

# ruff: noqa: E501 — таблица данных: строка = место × компонент × тест, перенос её не читается

from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MODULES = ("act_facts", "act_anon", "act_check", "act_trust", "act_journal", "act_context",
           "act_identity", "act_journal_wire", "act_status", "act_node", "act_premerge",
           "act_app_token", "act_barrier")
#: Oпределения, которые часть B добавляет в существующие модули (полный перечень по
#: листингам Tasks 11–16); изменённые существующие функции — в разделе ревизии плана.
EXISTING_ADDITIONS = {
    "ops": ("_gate_check_exe", "_act_args", "Ops.gate_snapshot_digest",
            "RealOps.gate_snapshot_digest", "Ops.first_parent_changes",
            "RealOps.first_parent_changes", "Ops.pr_body_fact", "RealOps.pr_body_fact",
            "RealOps._snapshot_url", "RealOps._credential_helper", "RealOps._snapshot_env",
            "RealOps._snapshot_git", "Ops.snapshot_open", "RealOps.snapshot_open",
            "Ops.snapshot_reader", "RealOps.snapshot_reader", "Ops.snapshot_close",
            "RealOps.snapshot_close", "SnapshotOps.__init__", "SnapshotOps.__getattr__",
            "SnapshotOps._git", "SnapshotOps.first_parent_changes", "SnapshotOps.show_file",
            "SnapshotOps.show_file_bytes", "SnapshotOps.rev_parse", "SnapshotOps.fetch_branch",
            "_parse_first_parent"),
    "approval_ledger": ("record_review_act", "audit_events", "record_audit", "successor_of"),
    "act_decision": ("find_act", "merger_allowed"),
    "act_envelope": ("expected_envelope", "node_history"),
    "task_bridge": ("_admission_refusal", "_require_admission"),
    "act_settings": ("config_home",),
    "approve_node": ("_legacy_outcome", "_review_debt"),
}
#: Изменённые частью B СУЩЕСТВУЮЩИЕ функции (не дополнения): новая проверка — кортеж имён,
#: каждое — ключ `JUDGMENT` `<функция>#<имя>`; новой проверки нет — причина строкой. Список
#: ведёт ревьюер задачи (детектор формы его не доказывает); сверено с листингами Tasks 11–16.
MODIFIED_EXISTING = {
    "approve_node._propose": ("act_incompatible", "other_pin", "status_unavailable",
                              "successor_joins_live", "mode_unavailable",
                              "legacy_noop_review"),
    "approve_node.read_dag_state": ("mode_unset", "status_unavailable", "review_debt"),
    "approve_node._require_upstream_ready": ("mode_unset", "upstream_unavailable",
                                             "upstream_not_approved"),
    "approve_node._try_agent_merge": ("form",),
    "runner._step_gate": ("act_mode_unset", "completed_admission"),
    "runner._step_s8": ("act_mode_unset", "completed_admission", "run_status"),
    "runner._next_wave": ("admission",),
    "act_envelope.envelope_refusal": ("bytes", "pins"),
    "approve_node._advance": "маршрутизация в `act_node.route` до выбора шага; своей проверки нет",
    "approve_node._reconcile_candidate": "проверки вынесены в `_legacy_outcome` (Task 14 Step 3a), новых нет",
    "approve_node.propose_from_source": "делегирует `act_node.creation` (место суждения); своей проверки нет",
    "approve_node._sync_branch_to_snapshot": "пишет манифест из `act_node.manifest_file`; проверок нет",
    "approve_node.approve_node": "пробрасывает `predecessor` в `_propose`; проверок нет",
    "approval_ledger.start_request": "пишет поле `predecessor`; проверок нет",
    "task_bridge._canonical_dag_hash": "хеш (В-1), не суждение",
    "task_bridge._content_anchor": "пробрасывает `ws_id`; не суждение",
    "task_bridge.deliver_superseded": ("review_noop", "replacement_repeat", "returned_pr",
                                       "returned_merged", "returned_open", "redo_intent",
                                       "returned_v1"),
    "task_bridge.deliver_for_run": ("completed", "adopted"),
    "act_envelope.current_event": "выводится из `node_history` (п. 9 (Б), 01.11); своей проверки нет",
    "act_envelope.next_generation": "выводится из `node_history` (п. 9 (Б), 01.11); своей проверки нет",
    "ops.RealOps.gate_check_s8": "аргументы `--act-mode`/`--node-status`; не суждение",
    "ops.RealOps.gate_check_candidate": "аргументы `--act-mode`/`--node-status`; не суждение",
    "bundle_state.candidate_state": "`act_mode=\"legacy\"` в `collect_bundle`; не суждение",
}

S, N, L = "tests/test_act_status.py", "tests/test_act_node.py", "tests/test_act_legacy.py"
E, TB = "tests/test_act_envelope.py", "tests/test_governance_task_bridge.py"
RN = "tests/test_governance_runner.py"
P, B, C = "tests/test_act_premerge.py", "tests/test_act_barrier.py", "tests/test_act_check.py"
T, J, W = "tests/test_act_trust.py", "tests/test_act_journal.py", "tests/test_act_journal_wire.py"
I, A, G = "tests/test_act_identity.py", "tests/test_act_anon.py", "tests/test_act_gate.py"
X, K, F = "tests/test_act_context.py", "tests/test_act_app_token.py", "tests/test_act_facts.py"
RP, OB = "tests/test_act_repropose.py", "tests/test_act_ops_body.py"
ENVELOPE_FIELDS = ("node", "request_id", "generation", "manifest_path", "head_sha",
                   "self_hash", "upstream_pins", "merge_commit", "review_id", "policy")
ENV_CHECK = {"node": "подставлен для", "request_id": "конверт другого поколения",
             "generation": "конверт другого поколения"}


def r(component, check, lit, twin, tlit=None):
    """Строка: компонент, функция проверки, литерал проверки, двойник, литерал assert."""
    return (component, check, lit, twin, lit if tlit is None else tlit)


JUDGMENT = {
    # --- act_facts: граница библиотеки steward
    "act_facts._call": (r("library_exception", "act_facts._call", "except Exception",
                          f"{F}::test_call_turns_exception_into_unavailable",
                          '"steward read_act_facts: OSError: socket"'),),
    "act_facts._own": (r("steward_unavailable", "act_facts._own", "isinstance(got, _v3().Unavailable)",
                         f"{F}::test_own_translates_steward_unavailable", '"transport"'),),
    # --- act_anon
    "act_anon.AnonTransport.send": (
        r("memo_only_sha", "act_anon.AnonTransport.send", "_IMMUTABLE.match(path)",
          f"{A}::test_memo_only_for_sha_addressed_paths", "t.sent == [commit, pulls, pulls]"),
        r("relative_get", "act_anon.AnonTransport.send", "_UNSAFE_PATH.search(path)",
          f"{A}::test_only_relative_get", '"только GET относительного пути"'),
    ),
    "act_anon._response": (r("size_limit", "act_anon._response", "len(raw) > MAX_BODY",
                             f"{A}::test_oversized_response_refused", '"anon: ответ больше 8 байт"'),),
    "act_anon.AnonTransport._fetch": (r("transport_failure", "act_anon.AnonTransport._fetch",
                                        "except Exception as exc",
                                        f"{A}::test_transport_failure_is_status_none", '"TimeoutError"'),),
    "act_anon.contents_bytes": (
        r("blob_oid", "act_anon.contents_bytes", "содержимое не равно blob",
          f"{A}::test_contents_bytes_checked_against_blob_oid"),
        r("absent", "act_anon.contents_bytes", "resp.status == 404",
          f"{A}::test_contents_absent_vs_unreadable", "is None"),
        r("unreadable", "act_anon.contents_bytes", "resp.status != 200",
          f"{A}::test_contents_absent_vs_unreadable", ": HTTP 403"),
    ),
    # --- act_check / act_decision (Task 12)
    "act_check.check_delivery": (
        r("not_merged", "act_check.check_delivery", "not ctx.delivery.merged",
          f"{C}::test_not_merged_waits", "WaitingDelivery()"),
        r("product", "act_check._pinned_policy", "ctx.request.product != ctx.product",
          f"{C}::test_manifest_product_must_be_delivery_repo", "REQUEST_BINDING"),
        r("act_head", "act_decision.decide", "if act is None",
          f"{C}::test_new_head_after_approve_is_no_act", '"d1_no_act"'),
    ),
    "act_check.live_policy_refusal": (r("current_activation", "act_check.live_policy_refusal",
                                        "pin.activation_commit == current_activation",
                                        f"{C}::test_live_pin_against_current_activation",
                                        "POLICY_CHANGED"),),
    "act_check._admission": (
        r("mode_after_review", "act_check._admission", "isinstance(admission, Refused)",
          f"{C}::test_unmarked_after_review_mode_refused", "ADMISSION"),
        r("marker_before_bootstrap", "act_check._admission", "ctx.request_act is None",
          f"{C}::test_before_bootstrap_marked_rejected", '"marker_before_mode"'),
    ),
    "act_check._epoch_at": (r("interepoch_gap", "act_check._epoch_at", "epoch.valid_until is not None",
                              f"{C}::test_interepoch_gap_refused_for_review", "EPOCH_GAP"),),
    "act_check._span": (r("activation_order", "act_check._span", "later.at < earlier.at",
                          f"{C}::test_activations_out_of_order_unavailable",
                          "merged_at активаций противоречит first-parent"),),
    "act_check._pinned_policy": (
        r("activation_pin", "act_check._pinned_policy",
          "pin.activation_commit != seen[-1].merge_commit",
          f"{C}::test_policy_changed_before_merge", "POLICY_CHANGED"),
        r("mixed_set", "act_check._pinned_policy", "dict(pin.files_sha256) != dict(policy.files_sha256)",
          f"{C}::test_mixed_policy_refused", '"mixed_policy"'),
    ),
    "act_check._decide": (
        r("approver", "act_decision.decide", "if act is None",
          f"{C}::test_approver_outside_list_rejected", '"d1_no_act"'),
        r("dismissal", "act_decision.decide", "if act is None",
          f"{C}::test_dismissed_before_merge_rejected", '"d1_no_act"'),
        r("merger", "act_decision.decide", "not _merger_ok(policy, login",
          f"{C}::test_agent_outside_merger_list", '"d3_merger"'),
        r("bytes", "act_decision._delivery_refusal", "if at_merge != at_head",
          f"{C}::test_bytes_and_content_are_distinct_refusals", '"i_bytes"'),
        r("content", "act_decision._delivery_refusal",
          "self_hashes[entry.path] != entry.content_hash",
          f"{C}::test_bytes_and_content_are_distinct_refusals", '"i_content"'),
    ),
    "act_check._legacy_verdict": (r("legacy_missing", "act_check._legacy_verdict", "ctx.legacy is None",
                                    f"{C}::test_old_reader_without_legacy_verdict_unavailable",
                                    "вердикт старой проверки не вычислен"),),
    # --- act_trust (Task 12a)
    "act_trust.parse_binding": (
        r("transport", "act_trust.parse_binding", 'data["transport"] != "public"',
          f"{T}::test_binding_rejects_bad_text[transport]", '"только transport"'),
        r("keys", "act_trust.parse_binding", 'set(data) - {"schema"} != set(_BINDING_KEYS)',
          f"{T}::test_binding_rejects_bad_text[keys]", '"ключи"'),
        r("ids", "act_trust.parse_binding", "data[k] <= 0",
          f"{T}::test_binding_rejects_bad_text[ids]", '"положительные целые"'),
    ),
    "act_trust.load_binding": (
        r("owner", "act_trust.load_binding", "st.st_uid != owner_uid",
          f"{T}::test_binding_symlink_or_foreign_owner_refused", "не файл root"),
        r("absent", "act_trust.load_binding", "except FileNotFoundError",
          f"{T}::test_binding_absent_is_none", "is None"),
    ),
    "act_trust._get": (r("http_status", "act_trust._get", "resp.status != 200",
                         f"{T}::test_branch_head_unreadable_is_unavailable", "branches/main: HTTP 500"),),
    "act_trust._named": (
        r("full_name", "act_trust._named", 'body.get("full_name") != expected',
          f"{T}::test_root_substitution_refused[df_trust_name]", '"привязка —"'),
        r("public", "act_trust._named", 'body.get("private") is not False',
          f"{T}::test_root_substitution_refused[private_root]", '"только публичные"'),
    ),
    "act_trust._chain": (r("commit_identity", "act_trust._chain", 'body.get("sha") != sha',
                           f"{T}::test_commit_answer_for_other_sha_unavailable", "ответ не о том коммите"),),
    "act_trust._journal_versions": (r("journal_deleted", "act_trust._journal_versions", "if versions:",
                                      f"{T}::test_journal_deleted_after_appearing_unavailable",
                                      "epochs.yaml удалён"),),
    "act_trust._checked_epochs": (
        r("bootstrap_first", "act_trust._checked_epochs",
          "first[0].anchor != source.bootstrap_activation",
          f"{T}::test_first_version_must_be_bootstrap", "не bootstrap"),
        r("transition", "act_trust._checked_epochs", "except JournalError",
          f"{T}::test_rewritten_closed_epoch_in_history_unavailable", "недопустимый переход журнала"),
    ),
    "act_trust.read_trust_snapshot": (r("head_named", "act_trust.read_trust_snapshot",
                                        "len(head) != 40",
                                        f"{T}::test_branch_head_not_named_is_unavailable",
                                        '"голова main не прочитана"'),),
    "act_trust.gh_get": (
        r("gh_failed", "act_trust.gh_get", "done.returncode != 0",
          f"{T}::test_gh_get_failures_are_unavailable", "(profile:agent): boom"),
        r("not_json", "act_trust.gh_get", "except ValueError",
          f"{T}::test_gh_get_failures_are_unavailable", "ответ не JSON"),
    ),
    "act_trust._self_report": (
        r("push_on_policy", "act_trust._self_report", "isinstance(verdict, Violation)",
          f"{T}::test_token_with_push_records_and_blocks", 'startswith("env:GH_TOKEN на ")'),
        r("push_on_df_trust", "act_trust._self_report", "isinstance(verdict, Violation)",
          f"{T}::test_merge_profile_with_push_on_df_trust", 'startswith("profile:merge на ")'),
        r("unreadable", "act_trust._self_report", "isinstance(verdict, Unavailable) and gap is None",
          f"{T}::test_self_report_404_is_unavailable_without_record",
          'startswith("самоотчёт profile:agent")'),
    ),
    "act_trust._rulesets": (r("pull_request_rule", "act_trust._rulesets",
                              "missing := sorted(REQUIRED_RULES - kinds)",
                              f"{T}::test_ruleset_without_pull_request_is_violation", '"нет правил"'),),
    "act_trust._rebase": (
        r("rebase_true", "act_trust._rebase", "if value is True",
          f"{T}::test_rebase_true_is_violation", '"allow_rebase_merge = true"'),
        r("rebase_hidden", "act_trust._rebase", "if value is None",
          f"{T}::test_rebase_hidden_is_unverified_premise", '("allow_rebase_merge",)'),
    ),
    "act_trust._register": (r("violation_event", "act_trust._register", "нарушение периметра: {detail}",
                              f"{T}::test_token_with_push_records_and_blocks",
                              'startswith("нарушение периметра: ")'),),
    "act_trust._snapshot_for_decision": (
        r("blocked", "act_trust._snapshot_for_decision", 'state != "clear"',
          f"{T}::test_blocked_journal_blocks", '"периметр заблокирован"'),
        r("stale", "act_trust._snapshot_for_decision", "state == STALE",
          f"{T}::test_stale_snapshot_reloads", '["clear"]'),
    ),
    "act_trust.load_trust": (r("violation_wins", "act_trust.load_trust", "isinstance(found, tuple)",
                               f"{T}::test_violation_wins_over_other_unavailable", '"df-trust"'),),
    "act_trust.policy_set": (
        r("bytes_vs_activation", "act_trust.policy_set",
          "hashlib.sha256(raw).hexdigest() != digest",
          f"{T}::test_policy_bytes_not_matching_activation_is_mixing", '"смешение версий"'),
        r("actors_file", "act_trust.policy_set", "if digest is None",
          f"{T}::test_activation_without_actors_file_unavailable", '": нет policy/actors.yaml"'),
    ),
    "act_trust.load_ranges": (
        r("history_violation", "act_trust.load_ranges", "isinstance(got, act_facts.HistoryBreak)",
          f"{T}::test_history_violation_records_event", '"нарушение периметра"'),
        r("unknown_anchor", "act_trust.load_ranges", "якорь эпохи {epoch.epoch}",
          f"{T}::test_unknown_anchor_time_makes_range_unavailable", '"якорь эпохи 1: object_missing"'),
    ),
    "act_trust._modes": (r("unread_set", "act_trust._modes", "набор {a.merge_commit[:12]}",
                           f"{T}::test_mode_history_with_unread_set_is_unavailable",
                           'startswith(f"набор {views[1].merge_commit[:12]}")'),),
    "act_trust.product_mode": (
        r("never_entered", "act_trust.product_mode", "if not entered",
          f"{T}::test_mode_never_entered_is_pre_migration", "PRE_MIGRATION"),
        r("removed", "act_trust.product_mode", 'tail[-1] == ""',
          f"{T}::test_mode_removed_or_rolled_back_is_unavailable[merge_removed]",
          '"удалён после первой записи"'),
        r("rolled_back", "act_trust.product_mode", '"review" in tail',
          f"{T}::test_mode_removed_or_rolled_back_is_unavailable[rolled_back]",
          '"обратное переключение review → merge"'),
        r("prior_epoch", "act_trust.product_mode", "история режима, эпоха",
          f"{T}::test_mode_needs_prior_epoch_unless_review", '"история режима, эпоха 1"'),
    ),
    "act_trust.current_activation": (r("open_epoch", "act_trust.current_activation", "if not span",
                                       f"{T}::test_current_activation_is_last_of_open_epoch_or_unavailable",
                                       '"в открытой эпохе нет активаций"'),),
    # --- журналы периметра
    "act_journal.ForgeEpochs.head": (r("root", "act_journal.ForgeEpochs.head",
                                       "snap.root.id_tuple != tuple(root)",
                                       f"{J}::test_forge_epochs_refuse_other_root", '"root_mismatch"'),),
    "act_journal._status_of": (
        r("snapshot_identity", "act_journal._status_of", "ответ не о снимке решения",
          f"{J}::test_status_answer_about_other_snapshot_unavailable"),
        r("state", "act_journal._status_of", 'state not in ("blocked", "clear")',
          f"{J}::test_status_answer_about_other_snapshot_unavailable", '"периметр: x"'),
    ),
    "act_journal.DevJournal._open": (r("store", "act_journal.DevJournal._open",
                                       "except (store.Unavailable, OSError)",
                                       f"{J}::test_corrupted_store_blocks",
                                       'startswith("журнал периметра (dev): ")'),),
    "act_journal.DevJournal.status": (
        r("stale", "act_journal._status_of", '"stale_snapshot"',
          f"{J}::test_stale_snapshot_reported", "act_trust.STALE"),
        r("lost", "act_journal.DevJournal._open", "except (store.Unavailable, OSError)",
          f"{J}::test_deleted_store_with_marker_is_lost", '"lost"'),
    ),
    "act_journal.DevJournal.record": (r("store_refused", "act_journal.DevJournal.record",
                                        "except store.Unavailable as exc",
                                        f"{J}::test_dev_record_refused_by_store_is_unavailable",
                                        '"журнал периметра (dev): integrity"'),),
    "act_journal.InstalledJournal.status": (r("df_run", "act_journal.journal_for", "if not df_run",
                                              f"{J}::test_installed_journal_requires_df_run",
                                              '"DF_RUN_ID"'),),
    "act_journal.InstalledJournal.record": (r("refused", "act_journal.InstalledJournal.record",
                                              'resp.outcome != "done"',
                                              f"{J}::test_installed_record_refused_is_unavailable",
                                              '"record-violation: refused: busy"'),),
    "act_journal.journal_for": (r("df_run", "act_journal.journal_for", "if not df_run",
                                  f"{J}::test_installed_journal_requires_df_run", '"DF_RUN_ID"'),),
    "act_journal_wire.WireJournal._call": (r("garbled", "act_journal_wire.WireJournal._call",
                                             'resp.get("schema") != RESPONSE_SCHEMA',
                                             f"{W}::test_wire_garbled_or_refused_answers_unavailable",
                                             '"ответ издателя не разобран"'),),
    "act_journal_wire.WireJournal.status": (r("snapshot_identity", "act_journal_wire.WireJournal.status",
                                              "ответ не о снимке решения",
                                              f"{W}::test_wire_stale_and_foreign_snapshot"),),
    "act_journal_wire.WireJournal.record": (r("refused", "act_journal_wire.WireJournal.record",
                                              'resp.get("outcome") != "done"',
                                              f"{W}::test_wire_garbled_or_refused_answers_unavailable",
                                              '"record-violation: refused: busy"'),),
    "act_journal_wire.DevStoreJournal._open": (
        r("restore", "act_journal_wire.DevStoreJournal._open", "(self.base / RESTORE_INTENT).exists()",
          f"{W}::test_restore_intent_and_corruption_unavailable", '"restore_incomplete"'),
        r("missing", "act_journal_wire.DevStoreJournal._open", "except FileNotFoundError",
          f"{W}::test_missing_store_is_unavailable", '"не создан"'),
    ),
    "act_journal_wire.DevStoreJournal.status": (r("blocking", "act_journal_wire.DevStoreJournal.status",
                                                  '"blocked" if rows else "clear"',
                                                  f"{W}::test_narrow_pending_blocks_and_full_journal_completes_it",
                                                  '"blocked"'),),
    "act_journal_wire.DevStoreJournal.record": (r("insert_failed", "act_journal_wire.DevStoreJournal.record",
                                                  "except sqlite3.Error as exc",
                                                  f"{W}::test_record_insert_failure_is_unavailable",
                                                  '"событие не записано"'),),
    "act_journal_wire.journal_for_premerge": (r("df_run", "act_journal_wire.journal_for_premerge",
                                                "if not df_run",
                                                f"{W}::test_premerge_selection_follows_publisher_presence",
                                                '"DF_RUN_ID"'),),
    # --- act_context
    "act_context.delivery_verdict": (
        r("not_merged", "act_context.delivery_verdict", "delivery.merged_at is None",
          f"{X}::test_not_merged_waits_without_reading_ranges", "WaitingDelivery()"),
        r("legacy_only_unmarked", "act_context.delivery_verdict", "if request is None and legacy is not None",
          f"{X}::test_legacy_computed_only_for_unmarked", "calls == [1]"),
    ),
    # --- act_identity
    "act_identity.manifest_refusal": tuple(
        r(c, "act_identity.manifest_refusal", "if got != want",
          f"{I}::test_each_identity_component_is_checked[{c}]", 'f"манифест: {field} other"')
        for c in ("product", "ws_id", "request_id")),
    "act_identity.paths_refusal": (
        r("node_in_dag", "act_identity.paths_refusal", "if want is None",
          f"{I}::test_node_outside_dag_and_wrong_path", '"не из активного DAG"'),
        r("node_path", "act_identity.paths_refusal", "if entry.path != want",
          f"{I}::test_node_outside_dag_and_wrong_path", '"путь узла"'),
    ),
    "act_identity.head_manifest_refusal": (
        r("in_head", "act_identity.head_manifest_refusal", "if text_at_head is None",
          f"{I}::test_manifest_only_in_delivery_or_changed", '"не в одобренном head"'),
        r("bytes", "act_identity.head_manifest_refusal", "if text_at_head != text_delivered",
          f"{I}::test_manifest_only_in_delivery_or_changed", '"≠"'),
    ),
    # --- act_status (Task 14)
    "act_status.pr_for_merge": (r("exactly_one", "act_status.pr_for_merge", "len(found) != 1",
                                  f"{S}::test_pr_for_merge_needs_exactly_one", '"нужен ровно один"'),),
    "act_status._pr_head": (r("head_fetched", "act_status._pr_head", "не догружена",
                              f"{S}::test_history_fetches_squash_head_absent_locally"),),
    "act_status._event": (
        r("request:path", "act_status._event", "манифест лежит не по своему пути",
          f"{S}::test_history_manifest_off_its_path_unavailable[ws_id]"),
        r("request:no_pr", "act_status._event", "if isinstance(pr, Unavailable)",
          f"{S}::test_history_manifest_commit_without_pr_unavailable", '"нужен ровно один"'),
        r("immutable", "act_status._event", 'if status != "A"',
          f"{S}::test_manifest_edited_after_delivery_unavailable", '"запись истории изменена после доставки"'),
        r("stop:ws_id", "act_status._event", "if not path.startswith((requests_dir, stops_dir))",
          f"{S}::test_history_stop_of_other_workstream_ignored", '== ()'),
        r("stop:path", "act_status._event", "остановка лежит не по своему пути",
          f"{S}::test_history_stop_off_its_path_unavailable[node]"),
    ),
    "act_status.load_history": (r("base_unread", "act_status.load_history", "if rows is None",
                                  f"{S}::test_history_unreadable_base_unavailable",
                                  '"история master: first-parent не прочитан"'),),
    "act_status.Decider._binding": (
        r("identity", "act_status.Decider._binding", "if identity is not None",
          f"{S}::test_decider_refuses_unbound_manifest[foreign_ws]", '"манифест: ws_id"'),
        r("head_manifest", "act_status.Decider._binding", "if copy is not None",
          f"{S}::test_decider_refuses_unbound_manifest[absent_in_head]", '"не в одобренном head"'),
        r("upstream_pins", "act_status.Decider._binding", "dict(req.upstream_pins[node]) != fact.value",
          f"{S}::test_decider_refuses_unbound_manifest[pins_changed]", '"upstream-пины"'),
    ),
    "act_status.Decider.__call__": (
        r("memo_key", "act_status.Decider.__call__", "key = (*ident.memo_key, event.merge_commit)",
          f"{S}::test_decider_memo_key_carries_full_identity", "decider._memo"),
        r("memo_request", "act_status.Decider.__call__", "key = (*ident.memo_key, event.merge_commit)",
          f"{S}::test_decider_memo_is_per_request_not_per_commit[good_first]",
          "act_status.REQUEST_BINDING"),
    ),
    "act_status.Decider.trust": (r("binding", "act_status.Decider.trust", "if binding is None",
                                   f"{S}::test_decider_without_binding_trust_unavailable",
                                   '"нет привязки корня доверия (§6.1 п. 1)"'),),
    "act_status.Decider._head_hashes": (r("head_bytes", "act_status.Decider._head_hashes", "if text is None",
                                          f"{S}::test_decider_head_bytes_unreadable_unavailable",
                                          "не читается"),),
    "act_status.Decider._decide": (
        r("merge_commit", "act_status.Decider._decide", "delivery.merge_commit != event.merge_commit",
          f"{S}::test_decider_delivery_of_other_merge_commit_unavailable", "доставил"),
        r("head_sha", "act_status.Decider._decide", "head_sha=event.head_sha",
          f"{S}::test_decider_judges_review_on_event_head", '"h" * 40'),
    ),
    "act_status.Decider.legacy": (r("contract_result", "act_status.Decider.legacy", "legacy=contract",
                                    f"{L}::test_decider_legacy_returns_contract_result", "is refused"),),
    "act_status.candidate_identity": (
        r("ssot_roundtrip", "act_status.candidate_identity",
          "approval_branches.candidate_branch(m[\"ws\"], w, k, a) != branch",
          f"{L}::test_candidate_identity_round_trips_ssot_form",
          'act_status.candidate_identity("spec/ws-7-approve-01-0-1") is None'),
    ),
    "act_status.legacy_contract_refusal": (
        r("pending", "act_status.legacy_contract_refusal", "return NOT_PENDING",
          f"{L}::test_node_not_pending_in_candidate_refused", "act_status.NOT_PENDING"),
        r("bytes", "act_status.legacy_contract_refusal", "return BYTES",
          f"{L}::test_node_bytes_changed_by_finalize_refused", "act_status.BYTES"),
        r("hash_field", "act_status.legacy_contract_refusal", "return HASH_FIELD",
          f"{L}::test_hash_field_not_matching_base_bytes_refused", "act_status.HASH_FIELD"),
        r("pins", "act_status.legacy_contract_refusal", "return PINS",
          f"{L}::test_signature_under_changed_pins_refused", "act_status.PINS"),
    ),
    "act_status.LegacyProbe.__call__": (
        r("edit_in_history", "act_status.LegacyProbe.__call__", "_no(NO_EDIT",
          f"{L}::test_no_edit_of_node_in_history_refused", "act_status.NO_EDIT"),
        r("signature_commit", "act_status.LegacyProbe.__call__", "_no(NOT_SIGNATURE",
          f"{L}::test_frontmatter_signature_differs_from_last_edit", "act_status.NOT_SIGNATURE"),
    ),
    "act_status.LegacyProbe._finalize_branch": (
        r("via_pr", "act_status.LegacyProbe._finalize_branch", "_no(NOT_VIA_PR",
          f"{L}::test_signature_not_through_pr_refused", "act_status.NOT_VIA_PR"),
        r("finalize_form", "act_status.LegacyProbe._finalize_branch", "_no(NOT_FINALIZE",
          f"{L}::test_signature_without_finalize_pr_refused", "act_status.NOT_FINALIZE"),
    ),
    "act_status.LegacyProbe._candidate": (
        r("ws_id", "act_status.LegacyProbe._candidate", "_no(FOREIGN_WS",
          f"{L}::test_finalize_of_other_workstream_refused", "act_status.FOREIGN_WS"),
        r("candidate_exists", "act_status.LegacyProbe._candidate", "_no(NO_CANDIDATE",
          f"{L}::test_candidate_absent_or_not_matching_signature[absent]", "act_status.NO_CANDIDATE"),
        r("candidate_merged", "act_status.LegacyProbe._candidate", "_no(CANDIDATE_NOT_MERGED",
          f"{L}::test_candidate_absent_or_not_matching_signature[not_merged]",
          "act_status.CANDIDATE_NOT_MERGED"),
        r("candidate_merger", "act_status.LegacyProbe._candidate", "_no(CANDIDATE_MERGER",
          f"{L}::test_candidate_absent_or_not_matching_signature[other_merger]",
          "act_status.CANDIDATE_MERGER"),
        r("candidate_time", "act_status.LegacyProbe._candidate", "_no(CANDIDATE_TIME",
          f"{L}::test_candidate_absent_or_not_matching_signature[other_time]",
          "act_status.CANDIDATE_TIME"),
        r("ledger_record", "act_status.LegacyProbe._candidate", "_no(NO_LEDGER",
          f"{L}::test_ledger_record_binds_candidate_and_node[absent]", "act_status.NO_LEDGER"),
        r("ledger_candidate", "act_status.LegacyProbe._candidate", "_no(LEDGER_CANDIDATE",
          f"{L}::test_ledger_record_binds_candidate_and_node[other_candidate]",
          "act_status.LEDGER_CANDIDATE"),
        r("ledger_node", "act_status.LegacyProbe._candidate", "_no(LEDGER_NODE",
          f"{L}::test_ledger_record_binds_candidate_and_node[node_absent]", "act_status.LEDGER_NODE"),
    ),
    "act_status.LegacyProbe._offered": (r("node_in_candidate", "act_status.LegacyProbe._offered",
                                          "_no(NOT_IN_CANDIDATE",
                                          f"{L}::test_node_not_in_candidate_refused",
                                          "act_status.NOT_IN_CANDIDATE"),),
    "act_status.LegacyProbe._verdict": (r("admission", "act_status.LegacyProbe._verdict",
                                          'f"legacy_admission:{verdict.code}"',
                                          f"{L}::test_candidate_delivered_after_activation_refused",
                                          '"legacy_admission:"'),),
    "act_status.LegacyProbe._verdict.contract": (r("byte_contract", "act_status.LegacyProbe._verdict.contract",
                                                   "if refusal is not None",
                                                   f"{L}::test_node_bytes_changed_by_finalize_refused",
                                                   "act_status.BYTES"),),
    "act_status.Statuses.of": (r("memo_node", "act_status.Statuses.of", "if node not in self._memo",
                                 f"{S}::test_statuses_memo_is_per_node[approved_first]", '"нет конверта"'),),
    "act_status.Statuses.is_review": (r("no_event", "act_status.Statuses.is_review",
                                        "current_event(self.history, node) is not None",
                                        f"{S}::test_legacy_node_needs_provenance_not_frontmatter",
                                        '== (False, True)'),),
    "act_status.Statuses._legacy": (r("debt_first", "act_status.Statuses._legacy", "if debt is not None",
                                      f"{S}::test_legacy_probe_not_called_for_debt_node",
                                      '"not_approved:debt_status"'),),
    "act_envelope.node_history": (  # п. 9 (Б), решение владельца 01.11
        r("stop_generation", "act_envelope.node_history",
          "isinstance(event, DeliveredStop) and (gen != last or last == 0)",
          f"{E}::test_stop_of_other_generation_is_noop",
          '"узел req: остановка поколения 1, действует 2"'),
        r("stop_without_request", "act_envelope.node_history",
          "isinstance(event, DeliveredStop) and (gen != last or last == 0)",
          f"{E}::test_stop_before_any_request_ignored",
          '"узел req: остановка поколения 1, действует 0"'),
        r("request_generation", "act_envelope.node_history",
          "isinstance(event, DeliveredRequest) and gen <= last",
          f"{E}::test_non_monotonic_request_ignored",
          '"узел req: поколение 2 не больше прежнего 2"'),
    ),
    "act_status.fresh_base": (
        r("snapshot_unavailable", "act_status.fresh_base",
          "fact.outcome is not FactOutcome.FOUND or fact.value is None",
          f"{RN}::test_admission_refused_when_base_not_refreshed[s4]", '"no_success"'),
        r("closed", "act_status.fresh_base", "ops.snapshot_close(repo)",
          f"{S}::test_snapshot_removed_on_exception", "Path(seen[0]).exists() is False"),
    ),
    "ops.RealOps._snapshot_url": (r("canonical", "ops.RealOps._snapshot_url",
                                    'f"https://github.com/{repo_slug}.git"', f"{S}::test_production_snapshot_command_is_isolated",
                                    '"https://github.com/owner/p.git"'),),
    "ops.RealOps._credential_helper": (r("gh_profile", "ops.RealOps._credential_helper",
                                         '"!gh auth git-credential"', f"{S}::test_production_snapshot_command_is_isolated",
                                         '"credential.helper=!gh auth git-credential"'),),
    "ops.RealOps._snapshot_env": (  # d5: изолированное окружение git снимка
        r("allowlist", "ops.RealOps._snapshot_env", "for k in _SNAPSHOT_ENV_KEEP if k in os.environ",
          f"{S}::test_injected_git_config_and_env_have_no_effect", "STOPPED"),
        r("no_global", "ops.RealOps._snapshot_env", "GIT_CONFIG_GLOBAL=os.devnull", f"{S}::test_production_snapshot_command_is_isolated",
          '"0", str(profile)'),
        r("no_prompt", "ops.RealOps._snapshot_env", 'GIT_TERMINAL_PROMPT="0"', f"{S}::test_production_snapshot_command_is_isolated",
          '"0", str(profile)'),
        r("empty_home", "ops.RealOps._snapshot_env", "HOME=str(home)",
          f"{S}::test_foreign_home_credentials_have_no_effect",
          "snapshot_home == expected"),
        r("profile_resolved", "ops.RealOps._snapshot_env", "profile.expanduser().resolve()",
          f"{S}::test_foreign_home_credentials_have_no_effect",
          "snapshot_home == expected"),
        r("runner_profile", "ops.RealOps._snapshot_env", 'os.environ.get("REVIEW_GH_CONFIG_DIR")', f"{S}::test_production_snapshot_command_is_isolated",
          '"0", str(profile)'),
    ),
    "ops.RealOps._snapshot_git": (r("helper_reset", "ops.RealOps._snapshot_git",
                                    '"credential.helper="', f"{S}::test_production_snapshot_command_is_isolated",
                                    '"credential.helper=!gh auth git-credential"'),),
    "ops.SnapshotOps.__getattr__": (r("deny", "ops.SnapshotOps.__getattr__",
                                      "if name in SNAPSHOT_FORGE_METHODS",
                                      f"{S}::test_snapshot_ops_denies_unlisted_methods[blob_in_commit]",
                                      "не разрешён"),),
    "ops.RealOps.snapshot_open": (  # d3–d5: свежий изолированный снимок базы продукта
        r("slug_shape", "ops.RealOps.snapshot_open", "not _REPO_SLUG.fullmatch(repo_slug)",
          f"{S}::test_snapshot_rejects_non_slug_source[local_path]", "не owner/repo"),
        r("fetch_failed", "ops.RealOps.snapshot_open", "done.returncode != 0",
          f"{S}::test_noop_refusal_refuses_unfetchable_product",
          '"свежая база: снимок owner/p@master: fetch owner/p master: код 128"'),
        r("own_repo", "ops.RealOps.snapshot_open", 'tempfile.mkdtemp(prefix="act-snapshot-")',
          f"{S}::test_interleaved_snapshots_are_independent", "len(set(dirs)) == 2"),
        r("refmap", "ops.RealOps.snapshot_open", "*_SNAPSHOT_FETCH, url",
          f"{S}::test_snapshot_leaves_product_repo_untouched", "_refs(clone) == refs_before"),
    ),
    "act_status.noop_refusal": (  # В-1, d1, d2 — решение владельца 01.11
        r("stale_base", "act_status.noop_refusal", "isinstance(snapshot, Unavailable)",
          f"{RN}::test_admission_refused_when_base_not_refreshed[s8]", '"no_success"'),
        r("fresh_ref", "act_status.noop_refusal", "ref=ref",
          f"{RN}::test_stale_clone_remote_stop_end_to_end[next_wave]", '"no_success"'),
        r("history_snapshot", "act_status._statuses", "load_history(ops, state, snapshot)",
          f"{S}::test_noop_refusal_reads_fresh_product_base", "STOPPED"),
        r("legacy_snapshot", "act_status._statuses",
          "LegacyProbe(state, ops, snapshot, decider.legacy, dag)",
          f"{S}::test_admission_reads_only_the_snapshot", "node_reads == snapshot_refs"),
        r("mode_unset", "act_status.noop_refusal", "isinstance(live, Unavailable)",
          f"{TB}::test_review_noop_refused_when_mode_unset",
          '"бесследного no-op нет (режим акта продукта: нет привязки)"'),
        r("stopped", "act_status.noop_refusal", "verdict != APPROVED",
          f"{TB}::test_review_noop_refused_without_fresh_approval[stop_delivered]",
          '"not_approved:stopped:g1"'),
        r("act_revoked", "act_status.noop_refusal", "verdict != APPROVED",
          f"{TB}::test_review_noop_refused_without_fresh_approval[act_revoked]",
          '"not_approved:act:d1_no_act"'),
        r("unavailable", "act_status.noop_refusal", "verdict != APPROVED",
          f"{TB}::test_review_noop_refused_without_fresh_approval[trust_unavailable]",
          '"unavailable:df-trust: HTTP 403"'),
    ),
    "task_bridge._require_admission": (r("refused", "task_bridge._require_admission",
                                         "if refusal is not None",
                                         f"{TB}::test_stored_success_requires_admission[returned_pr]",
                                         '"допуск review/v1 не подтверждён — узел requirements"'),),
    "act_status.Statuses._compute": (
        r("stop", "act_status.Statuses._compute", "isinstance(current, DeliveredStop)",
          f"{S}::test_stop_makes_node_not_approved", '"not_approved:stopped:g1"'),
        r("upstream", "act_status.Statuses._compute", "if status != APPROVED",
          f"{S}::test_stopped_upstream_with_unchanged_bytes_blocks_downstream",
          '"not_approved:upstream_stopped:requirements"'),
        r("delivery_verdict", "act_status.Statuses._compute", "not isinstance(verdict, Accepted)",
          f"{S}::test_rejected_delivery_not_approved", '"not_approved:act:d1_no_act"'),
    ),
    "act_status.Statuses._envelope": (
        *(r(f"envelope:{f}", "act_envelope.envelope_refusal",
            ENV_CHECK.get(f, "конверт не совпадает с манифестом заявки"),
            f"{S}::test_envelope_component_substituted_not_approved[{f}]", "reason in got")
          for f in ENVELOPE_FIELDS),
        r("ws_id", "act_envelope.envelope_refusal", "нет конверта — не одобрен",
          f"{S}::test_envelope_of_other_workstream_not_used", '"нет конверта"'),
        r("node_bytes", "act_envelope.envelope_refusal", "байты узла изменились после одобрения",
          f"{S}::test_provider_twin_changed_candidate_bytes_not_approved"),
        r("current_pins", "act_envelope.envelope_refusal", "upstream-пины изменились после одобрения",
          f"{S}::test_cascade_by_pins_without_a_history_record"),
        r("generation", "act_envelope.envelope_refusal", "конверт другого поколения",
          f"{S}::test_previous_generation_envelope_with_same_bytes_refused"),
    ),
    "act_status._blobs.read": (r("inputs_unread", "act_status._blobs.read", "прямые входы {node}",
                                 f"{S}::test_blobs_reader_unavailable_names_node",
                                 '"прямые входы requirements: объект недоступен"'),),
    "act_status.live_policy": (r("binding", "act_status.live_policy", "deps.binding is None",
                                 f"{G}::test_no_binding_is_unavailable_not_legacy",
                                 '"нет привязки корня доверия"'),),
    "act_status.gate_run": (
        r("legacy_mode", "act_status.gate_run", 'live.mode != "review"',
          f"{G}::test_pre_migration_and_merge_are_legacy", '("legacy", None)'),
        r("snapshot_digest", "act_status.gate_run", 'not digest.startswith("sha256:")',
          f"{G}::test_snapshot_digest_failure_stops", '"gate-check --print-snapshot-digest: код 2: boom"'),
    ),
    # --- act_node (Task 13, 13a)
    "act_node.creation": (
        r("mode_unset", "act_node.creation", "isinstance(live, Unavailable)",
          f"{N}::test_unset_mode_refuses_creation", '"режим акта"'),
        r("draining", "act_node.creation", "if settings.draining",
          f"{N}::test_draining_refuses_unmarked_creation", "draining"),
        r("review_v1_off", "act_node.creation", "if not settings.review_v1",
          f"{N}::test_review_mode_without_review_v1_refuses", "review_v1"),
    ),
    "act_node._manifest": (r("parseable", "act_node._manifest", "except RequestError",
                             f"{N}::test_unreadable_manifest_in_head_invalidates",
                             '"манифест в одобренном коммите не читается"'),),
    "act_node._binding_refusal": (
        r("identity", "act_node._binding_refusal", "if refusal is not None",
          f"{N}::test_foreign_identity_binding_invalidates[ws_id]", '"манифест: ws_id ws-other"'),
        r("upstream_pins", "act_node._binding_refusal", "dict(req.upstream_pins[node]) != fact.value",
          f"{N}::test_foreign_identity_binding_invalidates[upstream_pins]", '"upstream-пины"'),
    ),
    "act_node._check_marked": (r("act_mirror", "act_node._check_marked",
                                 '(op.get("act") == ACT_REVIEW_V1) != (req is not None)',
                                 f"{N}::test_act_removed_from_ledger_with_manifest_in_head",
                                 '"зеркало act в run.json расходится"'),),
    "act_node.route": (r("merged_unmarked_mode", "act_node.route", "live.mode == act_trust.PRE_MIGRATION",
                         f"{N}::test_merged_unmarked_with_unset_mode_stays_alive", '"режим акта"'),),
    "act_node._open": (
        r("mode", "act_node._open", 'live.mode != "review"',
          f"{N}::test_open_candidate_in_merge_mode_refused", '"а режим продукта сейчас — merge"'),
        r("live_pin", "act_node._open", "refusal is not None",
          f"{N}::test_live_request_with_old_pin_invalidated", '"policy_changed"'),
        r("head", "act_node._open", "facts.head_sha != head",
          f"{N}::test_open_candidate_head_moved_between_reads", '"сдвинулась между чтениями"'),
        r("act", "act_node._open", "if act is None",
          f"{N}::test_open_without_approve_waits", "WAITING_HUMAN_APPROVAL"),
    ),
    "act_node._legacy.verdict": (r("halt", "act_node._legacy.verdict", "isinstance(got, an.LegacyHalt)",
                                   f"{N}::test_legacy_halt_is_unresolved", '"политика недоступна"'),),
    "act_node._head_hashes": (r("head_bytes", "act_node._head_hashes", "if text is None",
                                f"{N}::test_head_hashes_unreadable_node_unavailable", "не читается"),),
    "act_node._merged": (r("rejected", "act_node._merged", "isinstance(outcome, Rejected)",
                           f"{N}::test_legacy_candidate_merged_after_review_activation_refused",
                           "STATUS_INVALIDATED"),),
    "act_node._record_act": (r("recorded_act", "act_node._record_act",
                               '(op["review_id"], op["merge_commit"]) != (accepted.review_id',
                               f"{N}::test_recorded_act_differs_from_decision_unresolved",
                               '"записан акт 99/"'),),
    "act_node.envelope_commit_defect": (
        r("paths", "act_node.envelope_commit_defect", "set(touched) != set(want)",
          f"{N}::test_envelope_commit_defect_twins[extra_path]", "is not None"),
        r("bytes", "act_node.envelope_commit_defect", "ops.show_file(state.target_dir, head, path) != text",
          f"{N}::test_envelope_commit_defect_twins[bytes]", "is not None"),
    ),
    "act_node._finalize": (r("commit_made", "act_node._finalize", "if head is None:\n            raise",
                             f"{N}::test_envelope_commit_not_made_is_refused",
                             '"коммит конверта не состоялся"'),),
    "act_node._reconcile_finalize": (
        *(r(f"envelope:{f}", "act_node._reconcile_finalize", "if got != text",
            f"{N}::test_finalize_delivered_envelope_component_substituted_invalidates[{f}]",
            '"не тот конверт"') for f in ENVELOPE_FIELDS),
        r("current_admission", "act_node._reconcile_finalize", "if refusal is not None",
          f"{N}::test_stop_between_act_and_finalize_merge_not_reported_approved",
          '"узлы не одобрены — узел charter: not_approved:stopped:g1"'),
    ),
    "act_node._require_in_base": (r("in_base", "act_node._require_in_base", "if not reached",
                                    f"{N}::test_finalize_merged_outside_base_invalidates", '"не в базу"'),),
    "act_node.reopen": (
        *(r(c, "act_node.reopen", "ops.show_file(state.target_dir, event.value.commit, path) != record",
            f"{N}::test_reopen_refuses_stop_pr_without_record[{c}]", '"записи остановки"')
          for c in ("none", "other_node", "other_generation", "other_reason")),
        r("in_base", "act_node.reopen", "смёржен не в базу — узел",
          f"{N}::test_reopen_refuses_stop_pr_outside_base", '"не в базу"'),
        r("current_event_after", "act_node.reopen", "current_event(after, node) != stopped",
          f"{N}::test_reopen_new_event_between_read_and_stop_check", '"не эта остановка"'),
        r("already_stopped", "act_node.reopen", "not isinstance(current, DeliveredRequest)",
          f"{N}::test_reopen_already_delivered_stop_is_idempotent", "is None"),
    ),
    "act_node.repropose": (
        r("unknown", "act_node.repropose", "if op is None",
          f"{RP}::test_unknown_request_refused", '"нет в леджере"'),
        r("completed", "act_node.repropose", 'op.get("status") == al.STATUS_COMPLETED',
          f"{RP}::test_completed_request_refused", '"--reopen"'),
    ),
    # --- act_premerge (Task 15)
    "act_premerge.request_of_branch": (
        r("form", "act_premerge.request_of_branch", "if match is None",
          f"{P}::test_request_of_branch", '"feat/x"'),
    ),
    "act_premerge._trust": (
        r("binding", "act_premerge._trust", "deps.binding is None",
          f"{P}::test_no_binding_refused", '"без корня доверия"'),
        r("journal", "act_premerge._trust", "isinstance(deps.journal, Unavailable)",
          f"{P}::test_journal_unavailable_is_unset", '"журнал периметра: "'),
        r("app_unknown", "act_premerge._trust", "установки App: ",
          f"{P}::test_app_installations_unknown_is_unset", '"установки App: "'),
        r("app_violation", "act_premerge._trust", "if found is not None",
          f"{P}::test_app_installation_violation_recorded", "act_premerge.REGISTERED"),
    ),
    "act_premerge._live": (
        r("mode_unset", "act_premerge._live", "isinstance(mode, Unavailable)",
          f"{P}::test_product_mode_gate[unset]", '"режим продукта: "'),
        r("not_review", "act_premerge._live", 'if mode != "review"',
          f"{P}::test_product_mode_gate[merge]", '"— не review"'),
    ),
    "act_premerge._check": (
        r("identity", "act_premerge._check", "if refusal is not None",
          f"{P}::test_manifest_of_other_identity_refused[ws_id]", 'f"манифест: {field}"'),
        r("manifest_present", "act_premerge._check", "if text is None",
          f"{P}::test_no_manifest_refused", '"нет манифеста"'),
        r("merger", "act_premerge._check", "not merger_allowed(policy, args.merger",
          f"{P}::test_merger_outside_allowlist_refused", '"не пройдёт D3"'),
        r("skew", "act_premerge._check", "wait > MAX_WAIT",
          f"{P}::test_clock_skew_beyond_ten_seconds_unset", '"часы расходятся"'),
        r("reread", "act_premerge._check", "again != facts or current2 != current",
          f"{P}::test_reread_sees_dismissal_unset", '"изменились за время ожидания"'),
    ),
    "act_premerge._act": (
        r("head_sha", "act_premerge._act", "facts.head_sha != args.head",
          f"{P}::test_review_facts_head_differs_refused", '"≠ --head"'),
        r("act", "act_premerge._act", "find_act(args.head, effective, policy) is None",
          f"{P}::test_no_approve_refused", '"нет approve человека"'),
    ),
    # --- act_app_token (Task 15a)
    "act_app_token._pages": (
        r("completeness", "act_app_token._pages", "status != 200 or not isinstance(chunk, list)",
          f"{K}::test_full_last_page_requires_empty_next", '"стр. 2"'),
        r("total_count", "act_app_token._pages", "field and total != len(items)",
          f"{K}::test_repositories_total_mismatch_is_unavailable", '"total_count"'),
    ),
    "act_app_token._token": (r("token", "act_app_token._token", "status != 201",
                               f"{K}::test_installation_token_refused_is_unavailable",
                               '"токен установки 9: HTTP 502"'),),
    "act_app_token.app_identity": (
        r("app", "act_app_token.app_identity", "status != 200 or not isinstance(slug, str)",
          f"{K}::test_identity_unreadable_is_unavailable", '"GET /app: HTTP 403"'),
        r("installation", "act_app_token.app_identity", "type(installation) is not int",
          f"{K}::test_installation_unreadable_is_unavailable", '"установка App на o/p: HTTP 404"'),
    ),
    "act_app_token.installations_refusal": (
        r("trust_repo", "act_app_token.installations_refusal", "if repo_id in seen",
          f"{K}::test_installation_on_trust_repo_is_violation", '"установка App 9 видит approval-policy (22)"'),
        r("second_page", "act_app_token.installations_refusal", "if repo_id in seen",
          f"{K}::test_violation_on_second_installations_page", '"установка App 9 видит df-trust (11)"'),
    ),
    # --- act_barrier (Task 16)
    "act_barrier._marked": (
        r("absent", "act_barrier._marked", "Unmarked(NO_MANIFEST_FILE)",
          f"{B}::test_open_unmarked_stage_is_live[candidate]", "манифеста нет в голове"),
        r("unparsed", "act_barrier._marked", "Unmarked(f\"{MANIFEST_UNPARSED}",
          f"{B}::test_malformed_or_foreign_manifest_is_not_a_marker[bad_yaml]", '"манифест не разобран"'),
        r("foreign", "act_barrier._marked", "if refusal is not None",
          f"{B}::test_malformed_or_foreign_manifest_is_not_a_marker[ws_id]",
          '"манифест чужой заявки: манифест: ws_id"'),
    ),
    "act_barrier._migrated": (
        r("author", "act_barrier._migrated", "c.author not in humans",
          f"{B}::test_marker_must_be_human_unedited_and_this_request[author]", '"маркер не от human_approvers"'),
        r("edited", "act_barrier._migrated", "c.last_edited_at is not None",
          f"{B}::test_marker_must_be_human_unedited_and_this_request[edited]", '"маркер правлен"'),
        r("identity", "act_barrier._migrated", "c.body.strip() != ident.migration_marker",
          f"{B}::test_marker_must_be_human_unedited_and_this_request[ws_id]", '"маркер не этой заявки"'),
    ),
    "act_barrier._signed": (
        r("status", "act_barrier._signed", 'meta.get("status") != "approved"',
          f"{B}::test_unapproved_node_in_base_is_live", '"статус узла в базе не approved"'),
        r("signer", "act_barrier._signed", "later > at",
          f"{B}::test_merged_legacy_without_signature_in_base_is_live", "подпись другого акта"),
    ),
    "act_barrier._candidate_nodes": (r("pending", "act_barrier._candidate_nodes", 'meta.get("status") == PENDING',
                                       f"{B}::test_candidate_without_pending_nodes_is_live",
                                       '"узлов на одобрении не найдено"'),),
    "act_barrier._legacy_resolved": (
        r("finalize_merged", "act_barrier._legacy_resolved", 'final["state"] != "MERGED"',
          f"{B}::test_merged_candidate_without_finalize_is_live[open]", '"pending-finalize"'),
        r("node_in_base", "act_barrier._legacy_resolved", "text.outcome is not Outcome.FOUND",
          f"{B}::test_partial_finalize_leaves_candidate_live", "узла нет в базе"),
        r("nodes_found", "act_barrier._legacy_resolved", "if not nodes",
          f"{B}::test_candidate_without_pending_nodes_is_live", '"узлов на одобрении не найдено"'),
    ),
    "act_barrier._judge": (
        r("brief_open", "act_barrier._judge", "brief-PR OPEN — заявка v1 без маркера",
          f"{B}::test_open_unmarked_stage_is_live[brief]"),
        r("brief_merged", "act_barrier._judge", "if stamp is None",
          f"{B}::test_merged_brief_needs_human_confirmation", '"--confirm-resolved 7"'),
        r("open_unmarked", "act_barrier._judge", "OPEN без маркера: {marked.reason}",
          f"{B}::test_open_unmarked_stage_is_live[finalize]", "OPEN без маркера: манифеста нет в голове"),
    ),
    "act_barrier._local_brief_stamp": (
        r("run", "act_barrier._local_brief_stamp",
          'approval.get("repo") == product and approval.get("pr") == number',
          f"{B}::test_local_brief_stamp_binds_product_pr_and_file[other_product]",
          '"нет прогона с interview.approval этого PR"'),
        r("file", "act_barrier._local_brief_stamp", "stamped.is_file()",
          f"{B}::test_local_brief_stamp_binds_product_pr_and_file[no_stamp]", '"нет файла штампа брифа"'),
    ),
    "act_barrier._local_items": (
        r("live_local", "act_barrier._local_items", 'op.get("act") is None and op.get("candidate_pr") is None',
          f"{B}::test_local_live_request_without_pr_is_item", '"r1:approve-2-1-1 — заявка без маркера до PR"'),
        r("unreadable", "act_barrier._local_items", "леджер {run_id} не читается",
          f"{B}::test_unreadable_local_ledger_incomplete", '"леджер r1 не читается"'),
    ),
    "act_barrier.live_unmarked": (
        r("draining", "act_barrier.live_unmarked", "if not draining",
          f"{B}::test_draining_off_incomplete", '"draining не включён (act.toml act_migration)"'),
        r("attestation", "act_barrier.live_unmarked", "if not attested",
          f"{B}::test_without_attestation_incomplete", '"draining других установок не подтверждён'),
        r("pagination", "act_barrier.live_unmarked", "список PR {product} неполон",
          f"{B}::test_broken_pagination_incomplete", '"список PR owner/p неполон'),
    ),
    "act_barrier.live_review_requests": (r("product_gaps", "act_barrier.live_review_requests",
                                           "{product}: список PR неполон",
                                           f"{B}::test_review_preview_unavailable_product_incomplete",
                                           '"owner/b: список PR неполон'),),
    "act_barrier.invalidate": (
        r("human", "act_barrier.invalidate", "if caller not in humans",
          f"{B}::test_invalidate_posts_marker_for_human_only", '"human_approvers"'),
        r("ws_id", "act_barrier.invalidate", "(state.repo_slug, state.ws_id) != (ident.product, ident.ws_id)",
          f"{B}::test_invalidate_touches_only_selected_workstream", 'hit == ["ws-7"]'),
    ),
    # --- дополнения части B в существующие модули
    "approve_node._legacy_outcome": (
        r("old_allowlist", "approve_node._legacy_outcome", "signature.outcome is Outcome.FORBIDDEN",
          f"{L}::test_merger_outside_old_allowlist_refused", '"legacy_signature"'),
        r("old_pin_missing", "approve_node._legacy_outcome", "if not pinned",
          f"{L}::test_old_pin_missing_refused", '"legacy_unpinned"'),
        r("old_pin_substituted", "approve_node._legacy_outcome", 'snapshot.fingerprint != pinned["fingerprint"]',
          f"{L}::test_old_pin_substituted_is_unavailable", '"unavailable:политика"'),
        r("old_pin_unavailable", "approve_node._legacy_outcome", "policy.outcome is Outcome.UNAVAILABLE",
          f"{L}::test_old_pin_unavailable_is_unavailable", '"unavailable:политика подписи"'),
        r("old_pin_superseded", "approve_node._legacy_outcome", "refusal.kind == af.POLICY_REFUSAL_SUPERSEDED",
          f"{L}::test_old_pin_superseded_is_policy_changed", '"policy_changed"'),
        r("snapshot_published", "approve_node._legacy_outcome", "if not published",
          f"{L}::test_snapshot_not_published_in_candidate_refused", '"legacy_unpublished"'),
    ),
    "approval_ledger.successor_of": (r("single_successor", "approval_ledger.successor_of", "len(found) > 1",
                                       f"{RP}::test_two_successors_refused", '"несколько преемников"'),),
    "act_barrier._identity": (r("request_form", "act_barrier._identity", "if m is None",
                                f"{B}::test_identity_only_for_request_branches", '"brief/ws-7") is None'),),
    "ops.RealOps.first_parent_changes": (r("git_failed", "ops.RealOps.first_parent_changes",
                                           "if done.returncode != 0",
                                           f"{S}::test_first_parent_unreadable_is_none",
                                           '"master") is None'),),
    # --- новые проверки части B внутри изменённых существующих функций (ключ `<функция>#<проверка>`)
    "approve_node._propose#act_incompatible": (r("act", "approve_node._propose",
                                                 'joined[1].get("act") != made.act',
                                                 f"{N}::test_join_live_legacy_request_refused",
                                                 '"в одну заявку они не соединяются"'),),
    "approve_node._propose#other_pin": (r("policy_pin", "approve_node._propose",
                                          'joined[1]["policy"] != policy_record',
                                          f"{N}::test_join_request_pinned_to_other_activation_refused",
                                          '"закрепила другую активацию"'),),
    "approve_node._propose#status_unavailable": (r("status", "approve_node._propose",
                                                   "статус узла {node_id}: {verdict}",
                                                   f"{N}::test_review_status_unavailable_blocks_proposal",
                                                   '"статус узла charter: unavailable:история"'),),
    "approve_node._propose#successor_joins_live": (r("successor", "approve_node._propose",
                                                     "predecessor is not None and joined is not None",
                                                     f"{RP}::test_successor_refused_when_step_has_live_request",
                                                     '"уже есть — продвиньте её"'),),
    "approve_node.read_dag_state#mode_unset": (r("mode", "approve_node.read_dag_state",
                                                 "unresolved=f\"режим акта продукта: {live.reason}\"",
                                                 f"{N}::test_read_dag_state_mode_unset",
                                                 '"режим акта продукта: нет привязки корня доверия"'),),
    "approve_node.read_dag_state#status_unavailable": (r("status", "approve_node.read_dag_state",
                                                         'if verdict.startswith("unavailable:")',
                                                         f"{N}::test_read_dag_state_status_unavailable",
                                                         '"unavailable:история"'),),
    "approve_node.read_dag_state#review_debt": (r("debt", "approve_node.read_dag_state",
                                                  "debts.append(_review_debt(node, texts[node], verdict))",
                                                  f"{N}::test_read_dag_state_review_debt",
                                                  '"act:d1_no_act"'),),
    "approve_node._require_upstream_ready#mode_unset": (r("mode", "approve_node._require_upstream_ready",
                                                          "режим акта продукта (upstream {node_id})",
                                                          f"{N}::test_upstream_readiness_in_review[mode_unset]",
                                                          "режим акта продукта"),),
    "approve_node._require_upstream_ready#upstream_unavailable": (r("status", "approve_node._require_upstream_ready",
                                                                    "upstream {up} узла {node_id}: {verdict}",
                                                                    f"{N}::test_upstream_readiness_in_review[upstream_unavailable]",
                                                                    "upstream charter узла"),),
    "approve_node._require_upstream_ready#upstream_not_approved": (r("debt", "approve_node._require_upstream_ready",
                                                                     "не одобрен (review/v1)",
                                                                     f"{N}::test_upstream_readiness_in_review[upstream_not_approved]",
                                                                     "не одобрен"),),
    "approve_node._try_agent_merge#form": (r("form", "approve_node._try_agent_merge",
                                             "form() if form is not None",
                                             f"{N}::test_finalize_form_defect_blocks_agent_merge",
                                             '"коммит конверта трогает лишний путь"'),),
    "runner._step_gate#act_mode_unset": (r("mode", "runner._step_gate", "GC-ACT-UNAVAILABLE(devtools)",
                                           "tests/test_governance_runner.py::test_s4_stops_when_act_mode_unset"),),
    "runner._step_s8#act_mode_unset": (r("mode", "runner._step_s8", "S8: режим акта не установлен",
                                         "tests/test_governance_runner.py::test_s8_stops_when_act_mode_unset"),),
    'task_bridge.deliver_superseded#replacement_repeat': (r("admission", 'task_bridge.deliver_superseded', 'f"возврат PR #{repeated.pr} замены первой доставки"',
        f"{TB}::test_stored_success_requires_admission[v1_replacement]",
        '"допуск review/v1 не подтверждён — узел requirements"'),),
    'task_bridge.deliver_superseded#returned_pr': (r("admission", 'task_bridge.deliver_superseded', 'f"возврат PR #{pr} ревизии {n}"',
        f"{TB}::test_stored_success_requires_admission[returned_pr]",
        '"допуск review/v1 не подтверждён — узел requirements"'),),
    'task_bridge.deliver_superseded#returned_merged': (r("admission", 'task_bridge.deliver_superseded', 'f"возврат вмерженного PR #{pr} ревизии {n}"',
        f"{TB}::test_stored_success_requires_admission[returned_merged]",
        '"допуск review/v1 не подтверждён — узел requirements"'),),
    'task_bridge.deliver_superseded#returned_open': (r("admission", 'task_bridge.deliver_superseded', 'f"возврат открытого PR #{pr} ревизии {n}"',
        f"{TB}::test_stored_success_requires_admission[returned_open]",
        '"допуск review/v1 не подтверждён — узел requirements"'),),
    'task_bridge.deliver_superseded#redo_intent': (r("admission", 'task_bridge.deliver_superseded', 'f"повтор доставки ревизии {n} из намерения"',
        f"{TB}::test_stored_success_requires_admission[redo_intent]",
        '"допуск review/v1 не подтверждён — узел requirements"'),),
    'task_bridge.deliver_superseded#returned_v1': (r("admission", 'task_bridge.deliver_superseded', 'f"возврат PR #{v1_pr} первой доставки"',
        f"{TB}::test_stored_success_requires_admission[returned_v1]",
        '"допуск review/v1 не подтверждён — узел requirements"'),),
    'task_bridge.deliver_for_run#completed': (r("admission", 'task_bridge.deliver_for_run', 'f"tasks-спека уже доставлена (PR #{pr_done})"',
        f"{TB}::test_stored_success_requires_admission[for_run_completed]",
        '"допуск review/v1 не подтверждён — узел requirements"'),),
    'task_bridge.deliver_for_run#adopted': (r("admission", 'task_bridge.deliver_for_run', 'f"принят существующий PR #{existing}"',
        f"{TB}::test_stored_success_requires_admission[for_run_adopted]",
        '"допуск review/v1 не подтверждён — узел requirements"'),),
    "runner._step_gate#completed_admission": (r("admission", "runner._step_gate", "refusal is None",
        "tests/test_governance_runner.py::test_s4_completed_gate_rerun_without_admission[stop_delivered]",
        '"гейт S4 заново"'),),
    "runner._step_s8#completed_admission": (r("admission", "runner._step_s8", "refusal is not None",
        "tests/test_governance_runner.py::test_s8_completed_gate_rerun_without_admission[stop_delivered]",
        '"started"'),),
    "runner._step_s8#run_status": (r("status", "runner._step_s8", 'state.status = "running"',
        f"{RN}::test_s8_lost_admission_run_not_completed_when_checkout_fails", '"running"'),),
    "runner._next_wave#admission": (r("admission", "runner._next_wave", "refusal is not None",
        "tests/test_governance_runner.py::test_next_wave_needs_admission[stop_delivered]",
        '"stopped_review"'),),
    "approve_node._propose#mode_unavailable": (r("mode", "approve_node._propose",
        "режим акта продукта (узел {node_id})",
        f"{N}::test_frontmatter_noop_refused_when_mode_unavailable",
        '"режим акта продукта .узел charter.: нет привязки"'),),
    "approve_node._propose#legacy_noop_review": (r("status", "approve_node._propose",
        "debt is None and statuses is not None",
        f"{N}::test_frontmatter_noop_in_review_needs_status",
        "outcome.request in world.state.ops"),),
    "task_bridge.deliver_superseded#review_noop": (r("noop", "task_bridge.deliver_superseded",
                                                     "traceless and unconfirmed is None",
                                                     f"{TB}::test_review_noop_refused_without_fresh_approval[stop_delivered]",
                                                     '"гейт §I12 вызван"'),),
    "act_envelope.envelope_refusal#bytes": (r("bytes", "act_envelope.envelope_refusal",
                                              "байты узла изменились после одобрения",
                                              f"{S}::test_provider_twin_changed_candidate_bytes_not_approved"),),
    "act_envelope.envelope_refusal#pins": (r("pins", "act_envelope.envelope_refusal",
                                             "upstream-пины изменились после одобрения",
                                             f"{S}::test_cascade_by_pins_without_a_history_record"),),
    "ops.RealOps.pr_body_fact": (r("gh_failed", "ops.RealOps.pr_body_fact", "done.returncode != 0",
                                   f"{OB}::test_pr_body_unreadable_is_unavailable", '"тело PR #7: no network"'),),
}


_ADAPTER = "адаптер чтения steward: перевод исхода библиотеки; отказ не порождает (его порождает `_call`/`_own`)"
_HELPER = "вычисляет вход суждения без собственной проверки-отказа; судит вызывающий вход"
_BUILD = "строит значение/запрос; проверок-отказов нет"
_IO = "транспорт/ввод-вывод без проверки-отказа"
NOT_JUDGMENT = {
    "task_bridge._admission_refusal": "делегирует `act_status.noop_refusal` (место суждения)",
    **{f"act_facts.{n}": _ADAPTER for n in (
        "_v3", "gh_transport", "_delivery", "read", "open_review", "effective", "event_stamps",
        "review_requires", "_activation", "history", "activation")},
    "act_anon._NoRedirect.redirect_request": "транспортная политика (3xx не исполняется); отказа об объекте нет",
    "act_anon._default_open": _IO,
    "act_anon.AnonTransport.__init__": _BUILD,
    **{f"act_check.{n}": _HELPER for n in (
        "_activations", "_stamps", "_requires", "_until_t", "_mode_events", "_earlier",
        "_mode_history")},
    "act_trust.TrustRoot.id_tuple": _BUILD, "act_trust.Trust.source": _BUILD,
    "act_trust.Trust.epochs": _BUILD, "act_trust.Trust.root": _BUILD,
    "act_trust.Journal.status": "протокол (Protocol); суждение — у реализаций",
    "act_trust.Journal.record": "протокол (Protocol); запись, не суждение",
    # С-1: `act_trust.default_readers` остаётся `_BUILD` и после Task 11c (`Readers(gh_get)`);
    # места суждения Task 11c — в её Step 7
    "act_trust.default_readers": _BUILD, "act_trust._repo_path": _BUILD,
    "act_trust.credentials": "перечень того, что процесс держит; судит `_self_report`",
    "act_trust._roles": _BUILD,
    "act_trust.load_anchor_times": "собирает времена якорей; недоступность — значение, судит `_epoch_at`",
    "act_journal._now": _BUILD,
    "act_journal._publisher_present": "наличие файла издателя; выбор — `journal_for`",
    "act_journal.ForgeEpochs.__init__": _BUILD, "act_journal._root_id": _BUILD,
    "act_journal.DevJournal.__init__": _BUILD, "act_journal.DevJournal._request": _BUILD,
    "act_journal.InstalledJournal.__init__": _BUILD,
    "act_journal.InstalledJournal.status.reload": "обратный вызов клиента издателя: отмечает сдвиг снимка (STALE решает `status`)",
    "act_identity.RequestIdentity.manifest_path": _BUILD,
    "act_identity.RequestIdentity.migration_marker": _BUILD,
    "act_identity.RequestIdentity.memo_key": _BUILD,
    "act_journal_wire._now": _BUILD, "act_journal_wire._root_id": _BUILD,
    "act_journal_wire.WireJournal.__init__": _BUILD, "act_journal_wire.DevStoreJournal.__init__": _BUILD,
    "act_status._rel": _BUILD, "act_status._node_paths": _BUILD,
    "act_status._no": "форматирует ответ провайдера `not_approved:<код>:<деталь>`; проверок нет",
    "act_status.real_deps": _BUILD, "act_status.real_deps.journal": _BUILD,
    "act_status.Decider.__init__": _BUILD, "act_status.Decider.journal": _BUILD,
    "act_status.LegacyProbe.__init__": _BUILD, "act_status.LegacyProbe._changes": _IO,
    "act_status.Statuses.__init__": _BUILD, "act_status.Statuses._upstreams": _BUILD,
    "act_status.Statuses._stopped": "выбирает текст причины для уже решённого отказа (`_compute`)",
    "act_status._blobs": "фабрика читателя (`_blobs.read` — место суждения)",
    "act_status._statuses": _BUILD, "act_status.statuses_at_base": _BUILD,
    "act_status.mode_probe": "точка подмены для тестов вне act_*; суждение — `live_policy`",
    "act_status._gate_statuses": "собирает статусы для провайдера; суждения — `Statuses`",
    "act_status._gate_statuses.text_of": _IO,
    "act_node.generation_of": _BUILD, "act_node.request_of": _BUILD,
    "act_node.manifest_file": _BUILD, "act_node.label_for": _BUILD,
    "act_node._invalidate": "терминальная запись без условия; причина — у вызывающего",
    "act_node._legacy": "фабрика вердикта старого кода (`_legacy.verdict` — место суждения)",
    "act_node._agent_merge": "оркестровка агентского мержа; форма — `envelope_commit_defect`",
    "act_node._in_base": "отвечает фактом достижимости (`bool | None`); отказ — `_require_in_base`/`reopen`",
    "act_node.audit_late_dismissals": "аудит; решения не меняет (приёмка №10)",
    "act_node._create_successor": "оркестровка: создаёт преемника через `approve_node`; проверок нет",
    "act_premerge._Stop.__init__": _BUILD,
    "act_premerge._boundary": "вычисляет момент границы; расхождение часов судит `_check`",
    "act_premerge._manifest_text": _IO,
    "act_premerge.app_installations": "фабрика проверки; суждение — `installations_refusal`",
    "act_premerge.app_installations.check": "делегирует `act_app_token.installations_refusal`",
    "act_premerge._parser": _BUILD, "act_premerge.real_deps": _BUILD,
    "act_premerge.main": "отображение исхода `_check` в код выхода",
    "act_app_token._NoRedirect.redirect_request": "транспортная политика; отказа об объекте нет",
    "act_app_token._http": _IO, "act_app_token._jwt": _BUILD,
    "act_app_token.main": "CLI вокруг `app_identity`",
    "act_barrier._kind": "классификация формы ветки; суждения — `_judge`",
    "act_barrier._head": _IO,
    "act_barrier.main": "CLI вокруг `live_unmarked`/`invalidate`",
    # дополнения части B в существующие модули
    "ops._gate_check_exe": _BUILD, "ops._act_args": _BUILD,
    "ops.Ops.gate_snapshot_digest": "протокол", "ops.Ops.first_parent_changes": "протокол",
    "ops.Ops.pr_body_fact": "протокол", "ops.Ops.snapshot_open": "протокол",
    "ops.Ops.snapshot_reader": "протокол", "ops.Ops.snapshot_close": "протокол",
    "ops.RealOps.snapshot_reader": _BUILD, "ops.RealOps.snapshot_close": _IO,
    "ops.SnapshotOps.__init__": _BUILD,
    "ops.SnapshotOps._git": _IO, "ops.SnapshotOps.first_parent_changes": _IO,
    "ops.SnapshotOps.show_file": _IO, "ops.SnapshotOps.show_file_bytes": _IO,
    "ops.SnapshotOps.rev_parse": _IO, "ops.SnapshotOps.fetch_branch": _IO,
    "ops._parse_first_parent": "разбор вывода `git log`; не суждение",
    "ops.RealOps.gate_snapshot_digest": "возвращает код и вывод CLI; судит `gate_run`",
    "approval_ledger.record_review_act": "запись акта; проверок нет",
    "approval_ledger.audit_events": _BUILD,
    "approval_ledger.record_audit": "идемпотентная запись события аудита (повтор — `False`, не отказ)",
    "act_decision.find_act": "делегирует `_act` (часть A); `None` — нет акта, судит вызывающий",
    "act_decision.merger_allowed": "делегирует `_merger_ok` (часть A)",
    "act_envelope.expected_envelope": _BUILD,
    "act_settings.config_home": "правило пути XDG; относительный путь — откат на дефолт, не отказ",
    "approve_node._review_debt": _BUILD,
}

#: Ложные срабатывания детектора проверок-отказов: путь, похожий на отказ, отказом
#: о судимом объекте не является (функция остаётся в NOT_JUDGMENT).
GUARD_EXEMPT = {
    "act_status.Statuses._stopped": "`False` — «не остановлен», выбор текста причины",
    "approval_ledger.record_audit": "`False` — событие уже записано (идемпотентность)",
    "act_node.manifest_file": "`None` — заявка без маркера (legacy), не отказ",
}


#: Перекрёстная проверка: функция с признаком положительного суждения — в JUDGMENT.
MARKERS = {"APPROVED", "Accepted", "LegacyAccepted", "complete_request"}
REFUSE_CALLS = {"Unavailable", "Rejected", "Violation", "_Stop", "unavailable", "_unresolved",
                "_invalidate", "_no", "LegacyHalt"}
CONDITIONAL = (ast.If, ast.IfExp, ast.While, ast.For, ast.Try, ast.ExceptHandler, ast.BoolOp)
SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
#: Утверждения, которые не называют причину конкретной проверки.
GENERIC = {"Unavailable", "isinstance", "== 2", "== 3", "== 0", "not_approved:", "unavailable:"}


def _walk(module: str) -> dict[str, tuple[ast.AST, str]]:
    """Квалифицированное имя → (определение, исходник модуля), рекурсивно."""
    src = (ROOT / "governance" / f"{module}.py").read_text(encoding="utf-8")
    found: dict[str, tuple[ast.AST, str]] = {}

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = f"{prefix}.{child.name}"
                if not isinstance(child, ast.ClassDef):
                    found.setdefault(name, (child, src))
                visit(child, name)
            else:
                visit(child, prefix)

    visit(ast.parse(src), module)
    return found


def _definitions() -> dict[str, tuple[ast.AST, str]]:
    found: dict[str, tuple[ast.AST, str]] = {}
    for module in MODULES:
        found.update(_walk(module))
    for module, names in EXISTING_ADDITIONS.items():
        defs = _walk(module)
        for name in names:
            found[f"{module}.{name}"] = defs.get(f"{module}.{name}", (None, ""))
    return found


_ANY: dict[str, tuple[ast.AST, str]] = {}


def _function(qualified: str) -> tuple[ast.AST | None, str]:
    module = qualified.split(".")[0]
    if not any(k.startswith(module + ".") for k in _ANY):
        _ANY.update(_walk(module))
    node, src = _ANY.get(qualified, (None, ""))
    return node, (ast.get_source_segment(src, node) or "") if node is not None else ""


def _refusal_paths(fn: ast.AST) -> list[int]:
    """Строки условных путей к отказу в собственном теле функции."""
    found: list[int] = []

    def refusing(value: ast.AST | None) -> bool:
        if isinstance(value, ast.Call):
            func = value.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            # доменный отказ вида `cls(None, error=…)` (ответ транспорта) — тоже отказ (b5)
            return name in REFUSE_CALLS or any(kw.arg == "error" for kw in value.keywords)
        if isinstance(value, ast.Constant):
            return value.value is False or (isinstance(value.value, str)
                                            and value.value.startswith(("unavailable:", "not_approved:")))
        if isinstance(value, ast.JoinedStr) and value.values and isinstance(value.values[0], ast.Constant):
            return str(value.values[0].value).startswith(("unavailable:", "not_approved:"))
        return isinstance(value, ast.Tuple) and any(refusing(e) for e in value.elts)

    def visit(node: ast.AST, conditional: bool) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, SCOPES):
                continue
            inside = conditional or isinstance(node, CONDITIONAL)
            if inside and (isinstance(child, ast.Raise)
                           or (isinstance(child, ast.Return) and refusing(child.value))
                           # отказ, присвоенный имени/атрибуту и возвращённый позже (b5)
                           or (isinstance(child, (ast.Assign, ast.AnnAssign)) and refusing(child.value))
                           or (isinstance(child, ast.Call) and refusing(child)
                               and isinstance(node, ast.Expr))):
                found.append(child.lineno)
            visit(child, inside)

    visit(fn, False)
    return found + _refusal_or_none(fn)


def _refusal_or_none(fn: ast.AST) -> list[int]:
    """Форма «отказ | None»: функция возвращает и `None`, и значение, и хотя бы один из
    возвратов — условный (отказ-строка, кортеж нарушения, `None` как «не установлено»)."""
    returns: list[tuple[bool, bool, int]] = []

    def visit(node: ast.AST, conditional: bool) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, SCOPES):
                continue
            inside = conditional or isinstance(node, CONDITIONAL)
            if isinstance(child, ast.Return):
                none = child.value is None or (isinstance(child.value, ast.Constant)
                                               and child.value.value is None)
                returns.append((inside, none, child.lineno))
            visit(child, inside)

    visit(fn, False)
    if {none for _c, none, _l in returns} != {True, False}:
        return []
    return [line for inside, _none, line in returns if inside]


ROWS = [(site, *row) for site, rows in JUDGMENT.items() for row in rows]


def _twin(ref: str) -> tuple[ast.FunctionDef | None, str, str]:
    path, name = ref.split("::")
    file = ROOT / path
    if not file.is_file():
        return None, "", ""
    src = file.read_text(encoding="utf-8")
    tree = ast.parse(src)
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef)
               and n.name == name.split("[")[0]), None)
    if fn is None:
        return None, "", src
    start = min([d.lineno for d in fn.decorator_list] + [fn.lineno])
    return fn, "\n".join(src.splitlines()[start - 1:fn.end_lineno]), src


def test_every_definition_classified_exactly_once() -> None:
    defs = _definitions()
    missing = sorted(q for q, (node, _s) in defs.items() if node is None)
    assert missing == [], f"дополнения части B не найдены в коде: {missing}"
    judged = {k for k in JUDGMENT if "#" not in k}
    plain = set(NOT_JUDGMENT)
    assert sorted(set(defs) - judged - plain) == [], "определения вне реестров"
    assert sorted(judged & plain) == [], "определения в обоих реестрах"
    assert sorted((judged | plain) - set(defs)) == [], "реестр называет исчезнувшие определения"


def test_modified_functions_audited() -> None:
    """b5 (B3-9): новые проверки внутри изменённых существующих функций — в `JUDGMENT`."""
    guards = {k for k in JUDGMENT if "#" in k}
    expected = {f"{func}#{g}" for func, entry in MODIFIED_EXISTING.items()
                if isinstance(entry, tuple) for g in entry}
    assert sorted(guards ^ expected) == [], "ключи `<функция>#<проверка>` ≠ MODIFIED_EXISTING"
    missing = sorted(f for f in MODIFIED_EXISTING if _function(f)[0] is None)
    assert missing == [], f"изменённые функции не найдены: {missing}"
    assert [f for f, e in MODIFIED_EXISTING.items() if isinstance(e, str) and not e.strip()] == []


def test_not_judgment_has_no_refusal_guard() -> None:
    """Правило b4: проверка-отказ в собственном теле — значит место суждения."""
    defs = _definitions()
    guarded = {q: _refusal_paths(defs[q][0]) for q in NOT_JUDGMENT}
    assert sorted(q for q, lines in guarded.items() if lines and q not in GUARD_EXEMPT) == []
    assert sorted(q for q in GUARD_EXEMPT if not guarded.get(q)) == [], "устаревшие исключения"


def test_every_judgment_has_rows_and_exemption_a_reason() -> None:
    assert [s for s, rows in JUDGMENT.items() if not rows] == []
    assert [s for s, why in NOT_JUDGMENT.items() if not why.strip()] == []


@pytest.mark.parametrize("site,component,check,lit,twin,tlit", ROWS,
                         ids=[f"{r[0]}:{r[1]}" for r in ROWS])
def test_row_check_literal_belongs_to_one_check(site, component, check, lit, twin, tlit) -> None:
    """(a) литерал проверки — в исходнике функции проверки ровно один раз."""
    node, src = _function(check)
    assert node is not None, f"{site} × {component}: функции проверки {check} нет"
    assert src.count(lit) == 1, f"{check}: литерал {lit!r} встречается {src.count(lit)} раз"


def asserts_reason(fn: ast.FunctionDef, module_src: str, tlit: str) -> bool:
    """Причина участвует в проверяемом условии о результате (b5–b7, B3-10/B6-3/B7-1).

    Разбирается только `Assert.test` (не сообщение `msg`), на конъюнкты `and`. Конъюнкт —
    сравнение `==`/`in`/`is` (или `startswith`/`endswith`) с происхождением сторон:
    наблюдаемая сторона укоренена (база цепочки атрибутов/подписок/вызовов) в локальном
    значении или вызове, а не в ожиданиях; ожидания — литерал и имена, связанные с ним без
    вычисления (присваивание, `parametrize`, константы модуля). Принимается: (а) наблюдаемая
    сторона без литерала против стороны с литералом; (б) литерал называет наблюдаемое
    выражение (`decider._memo`) против чистого ожидания; (в) литерал — всё сравнение
    (`… is None`) с наблюдаемой и ожидаемой сторонами; либо литерал (имя) в
    `pytest.raises(..., match=…)`. Fail closed: сравнение только ожиданий, `or`, `not`, IfExp,
    `!=`/`not in`, тавтология, утверждение только о типе — не засчитываются."""
    def seg(node: ast.AST) -> str:
        return ast.get_source_segment(module_src, node) or ""

    pure = {"str", "repr", "len", "list", "tuple", "set", "frozenset", "sorted", "dict",
            "bool", "int"}

    def no_call(node: ast.AST) -> bool:
        """Нет вычисления вне лямбд и конструкторов данных (`dict(…)` — данные)."""
        stack = [node]
        while stack:
            n = stack.pop()
            if isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id in pure):
                return False
            stack.extend(c for c in ast.iter_child_nodes(n) if not isinstance(c, ast.Lambda))
        return True

    def names_of(targets: list[ast.AST]) -> set[str]:
        """Только имена (в т. ч. в распаковке), не базы атрибутов/подписок."""
        out: set[str] = set()
        for t in targets:
            if isinstance(t, ast.Name):
                out.add(t.id)
            elif isinstance(t, (ast.Tuple, ast.List)):
                out |= names_of(list(t.elts))
        return out

    def assigns(scope: list[ast.AST]) -> list[tuple[set[str], ast.AST]]:
        return [(names_of(n.targets if isinstance(n, ast.Assign) else [n.target]), n.value)
                for n in scope if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None]

    own, module = assigns(list(ast.walk(fn))), assigns(ast.parse(module_src).body)
    constants = {n for names, _ in module for n in names}  # данные модуля — не наблюдение
    bound: set[str] = set()  # ожидания: связанные с литералом данные (без вычисления)
    for names, value in own + module:
        if tlit in seg(value) and no_call(value):
            bound |= names
    for dec in fn.decorator_list:
        if isinstance(dec, ast.Call) and "parametrize" in ast.unparse(dec.func) and tlit in seg(dec):
            first = dec.args[0]
            names = (first.value if isinstance(first, ast.Constant) else
                     ",".join(e.value for e in getattr(first, "elts", []) if isinstance(e, ast.Constant)))
            bound |= {n.strip() for n in str(names).split(",")}
    changed = True
    while changed:  # имена, выведенные из ожиданий без вычисления (`a, b = TABLE[c]`)
        changed = False
        for names, value in own:
            if no_call(value) and {n.id for n in ast.walk(value) if isinstance(n, ast.Name)} & bound:
                if not names <= bound:
                    bound |= names
                    changed = True

    # локальные данные без вычисления (`commit = "…"`) — ожидание; пустой контейнер — сборщик,
    # который наполняет проверяемый код (`seen = []`), — наблюдение
    empty = (ast.List(elts=[]), ast.Dict(keys=[], values=[]))
    data: set[str] = set()
    changed = True
    while changed:  # данные — из литералов и других данных, не из наблюдаемых имён
        changed = False
        for names, value in own:
            local = {t.id for c in ast.walk(value) if isinstance(c, ast.comprehension)
                     for t in ast.walk(c.target) if isinstance(t, ast.Name)}
            refs = {r.id for r in ast.walk(value) if isinstance(r, ast.Name)} - local
            if (no_call(value) and ast.dump(value) not in {ast.dump(e) for e in empty}
                    and refs <= bound | constants | data | pure and not names <= data):
                data |= names
                changed = True

    def rooted(node: ast.AST) -> bool:
        """Наблюдаемое: корень цепочки — локальное значение/фикстура или вызов, не ожидание."""
        if isinstance(node, ast.Name):
            return node.id not in bound | constants | data
        if isinstance(node, (ast.Tuple, ast.List)):
            return bool(node.elts) and all(rooted(e) for e in node.elts)
        if isinstance(node, (ast.Attribute, ast.Subscript)):
            return rooted(node.value)
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in pure:
                return any(rooted(a) for a in node.args)
            return rooted(node.func)
        return False

    def mentions(node: ast.AST) -> bool:
        return tlit in seg(node) or any(isinstance(n, ast.Name) and n.id in bound
                                        for n in ast.walk(node))

    def root(node: ast.AST) -> str | None:
        while isinstance(node, (ast.Attribute, ast.Subscript, ast.Call)):
            node = node.func if isinstance(node, ast.Call) else node.value
        return node.id if isinstance(node, ast.Name) else None

    def inputs_only(node: ast.AST) -> bool:
        """Oжидания в наблюдаемой стороне — только аргументы вызова (входы), не её корень."""
        args = {id(n) for c in ast.walk(node) if isinstance(c, ast.Call)
                for a in [*c.args, *(k.value for k in c.keywords)] for n in ast.walk(a)}
        return all(id(n) in args for n in ast.walk(node)
                   if isinstance(n, ast.Name) and n.id in bound)

    def observed(node: ast.AST) -> bool:
        return rooted(node) and tlit not in seg(node) and inputs_only(node)

    def expectation(node: ast.AST) -> bool:
        return no_call(node) and not any(isinstance(n, ast.Name) and rooted(n)
                                         for n in ast.walk(node))

    def conjuncts(e: ast.AST) -> list[ast.AST]:
        if isinstance(e, ast.BoolOp) and isinstance(e.op, ast.And):
            return [c for v in e.values for c in conjuncts(v)]
        return [e]

    def checks_reason(e: ast.AST) -> bool:
        if isinstance(e, ast.Compare):
            sides = [e.left, *e.comparators]
            pairs = [(a, b) for a in sides for b in sides if a is not b]
            if tlit in seg(e) and not any(tlit in seg(s) for s in sides):
                # литерал — всё сравнение вместе с оператором (`… is not None`, `x is refused`):
                # наблюдаемая сторона против ожидания или значения с другим корнем
                return any(observed(a) and (expectation(b) or root(b) not in (None, root(a)))
                           for a, b in pairs)
            if not all(isinstance(op, (ast.Eq, ast.In, ast.Is)) for op in e.ops):
                return False
            return (any(observed(a) and mentions(b) and (no_call(b) or tlit in seg(b))
                        for a, b in pairs)
                    or any(rooted(a) and tlit in seg(a) and expectation(b) for a, b in pairs))
        if (isinstance(e, ast.Call) and isinstance(e.func, ast.Attribute)
                and e.func.attr in ("startswith", "endswith")):
            return observed(e.func.value) and (tlit in seg(e) or any(mentions(a) for a in e.args))
        return False

    for node in ast.walk(fn):
        if isinstance(node, ast.Assert) and any(checks_reason(c) for c in conjuncts(node.test)):
            return True
        if isinstance(node, ast.Call) and "raises" in ast.unparse(node.func):
            if any(kw.arg == "match" and mentions(kw.value) for kw in node.keywords):
                return True
    return False


def _assert_src(body: str, module: str = "") -> bool:
    """Вспомогательное для самопроверки механизма: тело теста → asserts_reason."""
    src = module + "\n\ndef test_twin(x):\n" + "\n".join("    " + ln for ln in body.splitlines())
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef))
    return asserts_reason(fn, src, "REASON_VAL")


@pytest.mark.parametrize("body,module,expected", [
    ('got = f()\nassert got.reason == "REASON_VAL"', "", True),
    ('expected = "REASON_VAL"\ngot = f()\nassert got.reason == expected', "", True),
    ('with pytest.raises(E, match="REASON_VAL"):\n    f()', "", True),
    ('expected = "REASON_VAL"\ngot = f()\nassert isinstance(got, Unavailable)', "", False),
    ('got = f()  # REASON_VAL\nassert isinstance(got, Unavailable)', "", False),
    ('got = f()\nassert isinstance(got, Unavailable)', 'REASON = "REASON_VAL"', False),
    ('got = f()\nassert got.reason == REASON', 'REASON = "REASON_VAL"', True),
    ('unused = "REASON_VAL"\nassert f() == 3', "", False),
    ('got = f()\nassert isinstance(got, Unavailable), "REASON_VAL"', "", False),
    ('expected = "REASON_VAL"\ngot = f()\nassert isinstance(got, Unavailable), expected', "", False),
    ('assert "REASON_VAL"', "", False),
    ('expected = {"reason": "REASON_VAL"}\ngot = f()\nassert isinstance(got, Unavailable)\n'
     'assert expected["reason"] == expected["reason"]', "", False),
    ('got = f()\nassert True or got.reason == "REASON_VAL"', "", False),
    ('got = f()\nassert got.reason != "REASON_VAL"', "", False),
    ('got = f()\nassert not got.reason == "REASON_VAL"', "", False),
    ('got = f()\nassert got.reason == "REASON_VAL" if x else True', "", False),
    ('got = f()\nassert isinstance(got, Unavailable) and got.reason == "REASON_VAL"', "", True),
    ('got = f()\nassert got.reason.startswith("REASON_VAL")', "", True),
    ('expected = dict(reason="REASON_VAL")\nassert expected["reason"] == "REASON_VAL"', "", False),
    ('assert REASON == "REASON_VAL"', 'REASON = "REASON_VAL"', False),
], ids=["literal_in_assert", "bound_name", "raises_match", "assignment_only",
        "comment_only", "module_constant_unused", "module_constant_used", "exit_code_only",
        "message_only", "bound_in_message", "tautology", "expected_vs_expected", "or_true_branch",
        "not_equal", "negated", "ifexp", "and_conjunct", "startswith", "expected_dict_call",
        "constant_vs_literal"])
def test_reason_link_mechanism(body: str, module: str, expected: bool) -> None:
    """B3-10: самопроверка механизма (b) на отрицательных и положительных двойниках."""
    assert _assert_src(body, module) is expected


@pytest.mark.parametrize("site,component,check,lit,twin,tlit", ROWS,
                         ids=[f"{r[0]}:{r[1]}" for r in ROWS])
def test_row_twin_asserts_exact_reason(site, component, check, lit, twin, tlit) -> None:
    """(b) двойник утверждает именно причину своей проверки (связь — по AST)."""
    fn, text, module_src = _twin(twin)
    assert fn is not None, f"{site} × {component}: двойника {twin} нет"
    assert tlit.strip() not in GENERIC, f"{twin}: утверждение {tlit!r} не называет причину"
    assert asserts_reason(fn, module_src, tlit), f"{twin}: {tlit!r} не входит в утверждение"
    if "[" in twin:
        param = twin.split("[", 1)[1].rstrip("]")
        marks = [d for d in fn.decorator_list if "parametrize" in ast.unparse(d)]
        assert marks, f"{twin}: параметр назван, а тест не параметризован"
        literal_ids = [[e.value for e in kw.value.elts if isinstance(e, ast.Constant)]
                       for d in marks if isinstance(d, ast.Call) for kw in d.keywords
                       if kw.arg == "ids" and isinstance(kw.value, ast.List)]
        if literal_ids:
            assert any(param in ids for ids in literal_ids), f"{twin}: такого id нет"


def test_markers_imply_judgment() -> None:
    def body_names(node: ast.AST) -> set:
        body = ast.Module(body=list(node.body), type_ignores=[])  # без аннотаций сигнатуры
        return {getattr(n, "id", getattr(n, "attr", None)) for n in ast.walk(body)}

    marked = sorted(q for q, (node, _s) in _definitions().items() if body_names(node) & MARKERS)
    assert [m for m in marked if m not in JUDGMENT] == []
```

- [ ] **Step 2: Run** `uv run pytest tests/test_act_barrier.py tests/test_act_identity_table.py -v`
  → FAIL (`ImportError`; meta-test — `act_barrier` not in the code yet).

- [ ] **Step 3: Implement** — `governance/act_barrier.py`:

```python
"""Барьер миграции акта по продукту (спека §10 «Единый барьер миграции», Q9).

Полнота выводится из форджи, локальные леджеры — дополнение (другую
установку локально не видно). Пустой отчёт без draining и без аттестации
других установок — не полнота (`gaps`). Вызывает `darkfactory setup-repo
apply` (спека B) в человеческом контексте дважды: перед предложением
активации и перед её мержем.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import SimpleNamespace

from governance import approval_branches as ab
from governance import approval_ledger as al
from governance import run_state as rs
from governance.act_identity import RequestIdentity, manifest_refusal
from governance.act_request import RequestError, parse_manifest
from governance.facts import Outcome
from governance.frontmatter import split_frontmatter

_CANDIDATE = re.compile(r"(?P<ws>.+)-approve-(?P<w>\d+)-(?P<k>\d+)-(?P<a>\d+)$")
PENDING = "approval_pending"


@dataclass(frozen=True)
class BarrierReport:
    """Живые заявки без маркера; `complete` — отчёт полон (нет `gaps`)."""

    items: tuple[str, ...]
    complete: bool
    gaps: tuple[str, ...]


def _kind(branch: str) -> str | None:
    if ab.is_finalize(branch):
        return "finalize"
    if ab.is_candidate(branch):
        return "candidate"
    return "brief" if branch.startswith("brief/") else None


def _identity(product: str, branch: str) -> RequestIdentity | None:
    """Полная идентичность заявки ветки candidate/finalize (B1-14)."""
    stem = branch.removeprefix("spec/").removesuffix(ab.finalize_suffix())
    m = _CANDIDATE.match(stem)
    if m is None:
        return None
    return RequestIdentity(product, m["ws"], f"approve-{m['w']}-{m['k']}-{m['a']}")


def _head(product: str, ops, number: int) -> str | None:
    head = ops.pr_facts(product, number).get("headRefOid")
    return head if isinstance(head, str) else None


@dataclass(frozen=True)
class Unmarked:
    """Не маркер — с причиной ЭТOЙ проверки (ревизия b4: у каждой проверки своя причина,
    двойник проверяет ровно её)."""

    reason: str


NOT_REQUEST_FORM = "ветка не формы заявки"
NO_MANIFEST_FILE = "манифеста нет в голове"
MANIFEST_UNPARSED = "манифест не разобран"
MANIFEST_FOREIGN = "манифест чужой заявки"
NO_MARKER = "маркера миграции нет"
MARKER_AUTHOR = "маркер не от human_approvers"
MARKER_EDITED = "маркер правлен"
MARKER_FOREIGN = "маркер не этой заявки"
SIGNED_STATUS = "статус узла в базе не approved"
SIGNED_OTHER = "подпись другого акта"
NODE_MISSING = "узла нет в базе"
NO_STAMP_RUN = "нет прогона с interview.approval этого PR"
NO_STAMP_FILE = "нет файла штампа брифа"


def _marked(product: str, ops, number: int, branch: str) -> bool | str | Unmarked:
    """Действительный манифест `review/v1` ЭТOЙ заявки в голове PR (B1-13): разобран
    строго и называет её идентичность — `True`; иначе `Unmarked(причина)`. Строка —
    факт не установлен."""
    ident = _identity(product, branch)
    if ident is None:
        return Unmarked(NOT_REQUEST_FORM)
    head = _head(product, ops, number)
    if head is None:
        return f"#{number}: голова не прочитана"
    fact = ops.repo_file_fact(product, head, ident.manifest_path)
    if fact.outcome is Outcome.UNAVAILABLE:
        return f"#{number}: манифест не прочитан — {fact.detail}"
    if fact.outcome is not Outcome.FOUND or fact.value is None:
        return Unmarked(NO_MANIFEST_FILE)
    try:
        req = parse_manifest(fact.value)
    except RequestError as exc:
        return Unmarked(f"{MANIFEST_UNPARSED}: {exc}")
    refusal = manifest_refusal(req, ident)
    if refusal is not None:
        return Unmarked(f"{MANIFEST_FOREIGN}: {refusal}")
    return True


def _migrated(product: str, ops, number: int, ident: RequestIdentity,
              humans: frozenset[str]) -> bool | str | Unmarked:
    """Маркер `act_migrated` именно этой заявки — дословно, от человека, без правок;
    отвергнутый маркер — `Unmarked` с причиной последней отвергнувшей проверки."""
    fact = ops.pr_comments_fact(product, number)
    if fact.outcome is not Outcome.FOUND or fact.value is None:
        return f"#{number}: комментарии не прочитаны — {fact.detail}"
    why = NO_MARKER
    for c in fact.value:
        if "act-migrated" not in c.body:
            continue
        if c.author not in humans:
            why = MARKER_AUTHOR
        elif c.last_edited_at is not None:
            why = MARKER_EDITED
        elif c.body.strip() != ident.migration_marker:
            why = MARKER_FOREIGN
        else:
            return True
    return Unmarked(why)


def _signed(text: str, by: str, at: str) -> str | None:
    """Подпись этого (или более позднего) акта в базе — `None`; иначе причина."""
    meta, _ = split_frontmatter(text)
    if meta.get("status") != "approved":
        return SIGNED_STATUS
    if meta.get("approved_by") == by and meta.get("approved_at") == at:
        return None
    later = meta.get("approved_at")
    if isinstance(later, str) and isinstance(at, str) and later > at:
        return None
    return SIGNED_OTHER


def _candidate_nodes(product: str, ops, number: int) -> list[str] | str:
    """Узлы, которые candidate отдал на одобрение: его файлы со `status:
    approval_pending` в его голове — независимо от того, что выбрал finalize (B1-13)."""
    files = ops.brief_pr_fact(product, number)
    head = _head(product, ops, number)
    if files.outcome is not Outcome.FOUND or files.value is None or head is None:
        return f"#{number}: состав или голова candidate не прочитаны"
    nodes: list[str] = []
    for path, _change in files.value.files:
        text = ops.repo_file_fact(product, head, path)
        if text.outcome is Outcome.UNAVAILABLE:
            return f"#{number}: {path} в голове candidate не прочитан"
        if text.outcome is Outcome.FOUND and text.value and path.endswith(".md"):
            meta, _ = split_frontmatter(text.value)
            if meta.get("status") == PENDING:
                nodes.append(path)
    return nodes


def _legacy_resolved(product: str, ops, number: int, branch: str,
                     by_branch: Mapping[str, dict]) -> str | tuple[str] | None:
    final = by_branch.get(branch + ab.finalize_suffix())
    if final is None or final["state"] != "MERGED":
        return f"#{number} candidate MERGED без смёрженного finalize — pending-finalize"
    nodes = _candidate_nodes(product, ops, number)
    if isinstance(nodes, str):
        return (nodes,)
    if not nodes:
        return f"#{number} candidate MERGED: узлов на одобрении не найдено — разберите вручную"
    facts = ops.pr_facts(product, number)
    by = (facts.get("mergedBy") or {}).get("login")
    at = facts.get("mergedAt")
    tip = ops.default_branch_fact(product)
    if tip.outcome is not Outcome.FOUND or tip.value is None:
        return (f"#{number}: голова базы не прочитана",)
    for path in nodes:
        text = ops.repo_file_fact(product, tip.value.sha, path)
        why = (NODE_MISSING if text.outcome is not Outcome.FOUND or text.value is None
               else _signed(text.value, by, at))
        if why is not None:
            return f"#{number} candidate MERGED: {path} — {why} — merged-but-unrecorded"
    return None


def _judge(product, ops, pr: dict, by_branch, humans, confirmed) -> str | None | tuple[str]:
    """Пункт отчёта, `None` — разобран, `(gap,)` — факт не установлен."""
    branch, state, number = pr["headRefName"], pr["state"], pr["number"]
    kind = _kind(branch)
    if kind is None or state == "CLOSED":
        return None
    ident = _identity(product, branch)
    unmigrated = NO_MARKER
    if ident is not None:
        migrated = _migrated(product, ops, number, ident, humans)
        if isinstance(migrated, str):
            return (migrated,)
        if migrated is True:
            return None
        unmigrated = migrated.reason
    if kind == "brief":
        if state == "OPEN":
            return f"#{number} brief-PR OPEN — заявка v1 без маркера"
        stamp = None if number in confirmed else _local_brief_stamp(product, number)
        if stamp is None:
            return None
        return (f"#{number} brief-PR MERGED — штамп не доказан локально ({stamp}); требует "
                f"подтверждения человека (--confirm-resolved {number})")  # пункт, не пробел
    marked = _marked(product, ops, number, branch)
    if isinstance(marked, str):
        return (marked,)
    if marked is True:
        return None
    if state == "OPEN":
        return f"#{number} {kind} OPEN без маркера: {marked.reason}; {unmigrated}"
    if kind == "finalize":
        return None  # судится вместе со своим candidate
    return _legacy_resolved(product, ops, number, branch, by_branch)


def _local_brief_stamp(product: str, number: int) -> str | None:
    """Локальное доказательство штампа брифа — `None`; иначе причина."""
    for run_id in rs.all_run_ids():
        try:
            state = rs.load(run_id)
        except (OSError, ValueError):
            continue
        approval = (state.interview or {}).get("approval") or {}
        if approval.get("repo") == product and approval.get("pr") == number:
            stamped = rs.run_dir(run_id) / "brief-approval" / "customer-brief.md"
            return None if stamped.is_file() else NO_STAMP_FILE
    return NO_STAMP_RUN


def _local_items(product: str, runs: Iterable[str]) -> tuple[list[str], list[str]]:
    items, gaps = [], []
    for run_id in runs:
        try:
            state = rs.load(run_id)
        except (OSError, ValueError) as exc:
            gaps.append(f"леджер {run_id} не читается: {exc}")
            continue
        if state.repo_slug != product:
            continue
        for nums, op in al.live_requests(state):
            if op.get("act") is None and op.get("candidate_pr") is None:
                items.append(f"{run_id}:{al.request_key(*nums)} — заявка без маркера до PR")
    return items, gaps


def live_unmarked(product: str, ops, *, humans: frozenset[str], confirmed: frozenset[int],
                  attested: Sequence[str], draining: bool, runs: Iterable[str]
                  ) -> BarrierReport:
    """Живые заявки без маркера продукта по форджу и локальным леджерам (§10 п. 2)."""
    items: list[str] = []
    gaps: list[str] = []
    if not draining:
        gaps.append("draining не включён (act.toml act_migration)")
    if not attested:
        gaps.append("draining других установок не подтверждён (--attest-drained)")
    try:
        prs = ops.prs_by_head_prefix(product, "")
    except RuntimeError as exc:
        gaps.append(f"список PR {product} неполон: {exc}")
        prs = []
    by_branch = {p["headRefName"]: p for p in prs}
    for pr in prs:
        verdict = _judge(product, ops, pr, by_branch, humans, confirmed)
        if isinstance(verdict, tuple):
            gaps.append(verdict[0])
        elif verdict is not None:
            items.append(verdict)
    local, local_gaps = _local_items(product, runs)
    return BarrierReport(tuple(items + local), not (gaps or local_gaps),
                         tuple(gaps + local_gaps))


def live_review_requests(ops_by_product: Mapping[str, object]) -> BarrierReport:
    """Живые заявки `review/v1` продуктов источника (предпросмотр Q9, спека B)."""
    items: list[str] = []
    gaps: list[str] = []
    for product, ops in ops_by_product.items():
        try:
            prs = ops.prs_by_head_prefix(product, "")
        except RuntimeError as exc:
            gaps.append(f"{product}: список PR неполон — {exc}")
            continue
        for pr in prs:
            if pr["state"] != "OPEN" or _kind(pr["headRefName"]) != "candidate":
                continue
            marked = _marked(product, ops, pr["number"], pr["headRefName"])
            if isinstance(marked, str):
                gaps.append(f"{product}{marked}")
            elif marked is True:
                items.append(f"{product}#{pr['number']} — живая заявка review/v1")
    return BarrierReport(tuple(items), not gaps, tuple(gaps))


def invalidate(product: str, ops, pr: int, *, humans: frozenset[str], caller: str) -> str:
    """`act_migrated` по форджу: маркер от человека из `human_approvers` (§10 п. 2)."""
    if caller not in humans:
        raise RuntimeError(f"{caller} не в human_approvers текущей активации — маркер не ставится")
    branch = next((p["headRefName"] for p in ops.prs_by_head_prefix(product, "")
                   if p["number"] == pr), None)
    ident = _identity(product, branch or "")
    if ident is None:
        raise RuntimeError(f"PR #{pr} не candidate/finalize заявки узла")
    ops.comment(product, pr, ident.migration_marker)
    for run_id in rs.all_run_ids():
        state = rs.load(run_id)
        if (state.repo_slug, state.ws_id) != (ident.product, ident.ws_id):
            continue  # тот же ключ в другом воркстриме — другая заявка (B1-14)
        op = state.ops.get(ident.request_id)
        if op is not None and al.is_live(op):
            al.invalidate_request(state, ident.request_id, "act_migrated")
    return ident.request_id
```

```python
def main(argv: Sequence[str] | None = None) -> int:
    """CLI барьера: 0 — пусто и полно; 1 — есть живые; 3 — неполно."""
    from governance import act_status
    from governance.act_settings import config_home, load_settings
    from governance.act_time import Unavailable
    from governance.ops import RealOps

    p = argparse.ArgumentParser(prog="act_barrier")
    p.add_argument("--product", required=True)
    p.add_argument("--confirm-resolved", type=int, action="append", default=[])
    p.add_argument("--attest-drained", action="append", default=[])
    p.add_argument("--invalidate", type=int)
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    ops = RealOps()
    probe = SimpleNamespace(repo_slug=args.product, run_id="act-barrier", base_ref=None)
    deps = act_status.real_deps(probe)  # type: ignore[arg-type]
    if deps.binding is None or isinstance(deps.binding, Unavailable):
        print("act_barrier: корень доверия не прочитан — барьер неполон", file=sys.stderr)
        return 3
    live = act_status.live_policy(probe, deps)  # type: ignore[arg-type]
    if isinstance(live, Unavailable):
        print(f"act_barrier: текущая активация — {live.reason}", file=sys.stderr)
        return 3
    humans = frozenset(live.policy.approvers)
    if args.invalidate is not None:
        key = invalidate(args.product, ops, args.invalidate, humans=humans,
                         caller=ops.caller_login() or "")
        print(f"act_migrated: {key}")
    report = live_unmarked(
        args.product, ops, humans=humans, confirmed=frozenset(args.confirm_resolved),
        attested=tuple(args.attest_drained),
        draining=load_settings(config_home(os.environ)).draining, runs=rs.all_run_ids(),
    )
    if args.json:
        print(json.dumps({"items": report.items, "complete": report.complete,
                          "gaps": report.gaps}, ensure_ascii=False))
    else:
        print("\n".join([*report.items, *(f"gap: {g}" for g in report.gaps)]))
    if not report.complete:
        return 3
    return 1 if report.items else 0


if __name__ == "__main__":
    sys.exit(main())
```

`human_approvers` — `PolicySet.approvers` of the current activation. `Makefile`: target `act-barrier` —
`uv run --group governance python -m governance.act_barrier $(ARGS)`.

**Barrier robustness before switching** (§10): draining holds until `review` is activated;
a second barrier call with new live requests or `complete=False` stops the activation merge (spec B
does this). A request delivered after switching while bypassing draining fails at admission (Task 12)
— a second line of defense, not a replacement for ordering.

- [ ] **Step 4: Run** → PASS; full suite; `uv run ruff check . && uv run pyrefly check`.

- [ ] **Step 4a: Mandatory mutation pass over ALL registry rows** (revision b5, B3-12) —
  including 40+ rows on the real `World` stand (`tests/test_act_node.py`,
  `tests/test_act_repropose.py`), check rows inside modified functions
  (`approve_node._propose#…`, `read_dag_state#…`, `_require_upstream_ready#…`,
  `_try_agent_merge#form`, `runner._step_gate#…`, `runner._step_s8#…`) and those run during plan
  revision. First — applicability of operators to ALL rows without running twins (b6, B6-4;
  expected `303/303`: at revision d6 (01.11) — 291 from scratch code and 12 rows
  `<function>#<check>` from plan fragment AST; `n/a` fixed by `BYPASS` operator or `RULED` entry,
  not by skipping):

  ```bash
  uv run --group governance python tests/act_mutation.py --check --out /tmp/act-mutation-check.json
  uv run --group governance python tests/act_mutation.py \
    --out docs/superpowers/plans/2026-10-12-approval-act-review.runs/act-mutation-$(git rev-parse --short HEAD).json
  ```

  Acceptance rule: each row — `closed` (twin failed on assertion with the check bypassed) or
  `ruled` (entry in `RULED` with reason, visible in the diff and accepted by the task reviewer).
  `survived`, `error`, `n/a` and an unrun row **block the commit**: fix the twin (result type —
  before accessing fields; isolation where bypass gives a different result, not an exception) or
  add a `BYPASS` operator with correct data. Substituting the reason (O3) does not close a row.
  The result file is committed.

  Mandatory decision-input mutations (Task 11c, C6): M1 — `load_trust` takes transport from the
  caller; M2 — skip `profile:history` self-report; M3 — second token read; M4 — removal of the
  closed-set of credentials forms. Each — against its own Task 11c tests and against
  `test_wiring_site_decides_with_history_token[<site>]` for **each** row of
  `tests/test_act_wiring.py::WIRING_SITES` (at Task 16 — `act_status.real_deps`,
  `act_premerge.real_deps`); a surviving mutant blocks the commit, same as registry rows.

`tests/act_mutation.py` — implementation:

```python
"""Oбязательный мутационный проход по строкам реестра идентичности (Task 16 Step 4a).

Для КАЖДOЙ строки `tests/test_act_identity_table.py::ROWS`, включая двойники на стенде
`World` (`tests/test_act_node.py`, `tests/test_act_repropose.py`) и проверки внутри
изменённых существующих функций (`<функция>#<проверка>`): обойти проверку и запустить
названный двойник отдельно. Итог строки:

- `closed` — двойник упал на утверждении (`AssertionError`, `DID NOT RAISE`, regex
  `match=`, `pytest.fail`);
- `survived` — двойник прошёл; `error` — упал иным исключением; `n/a` — оператор не
  применим. Любой из трёх БЛOКИРУЕТ коммит Task 16: двойник или оператор чинятся, либо
  строка вносится в `RULED` с причиной (решение ревьюера задачи, видно в диффе).

Oператоры обхода: по умолчанию — условие самого внутреннего `if`/IfExp с литералом
проверки → `False`; для проверок, без которых дальнейший код падает (несущие), для
«принимающих» проверок, памяти и замыканий — `BYPASS`: замена, дающая корректные данные
(проверка «пропустила», дальше — штатный путь). Подмена причины («МУТАНТ», O3) —
только проверка причины: инструмент её не применяет, обход ею НЕ закрывается.

Сначала `--check` — только применимость операторов ко ВСЕМ строкам, без двойников
(b6: должно быть N/N; `n/a` чинится оператором `BYPASS` или записью `RULED`). Затем
запуск: `uv run --group governance python tests/act_mutation.py --out <файл.json>`;
байткод не пишется и очищается перед каждым мутантом (иначе мутант той же длины в ту
же секунду исполнит код предыдущего).
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_act_identity_table import ROWS  # noqa: E402

#: Oбход с корректными данными: `site:component` → (фрагмент в функции проверки, замена).
BYPASS: dict[str, tuple[str, str]] = {
    'act_anon.AnonTransport._fetch:transport_failure': ('return cls(None, error=f"anon: {type(exc).__name__}: {exc}")',
        'return cls(200, body={}, link=None)'),
    'act_app_token._pages:completeness': ('return Unavailable(f"GET {path} (стр. {page}): HTTP {status}")',
        'return items'),
    'act_barrier._candidate_nodes:pending': ('meta.get("status") == PENDING',
        'True'),
    'act_barrier._identity:request_form': ('    if m is None:\n        return None',
        '    if m is None:\n        m = _CANDIDATE.match("ws-9-approve-9-9-9")'),
    'act_barrier._legacy_resolved:node_in_base': ('NODE_MISSING if',
        'None if'),
    'act_barrier._local_brief_stamp:file': ('stamped.is_file()',
        'True'),
    'act_barrier._local_brief_stamp:run': ('approval.get("repo") == product and approval.get("pr") == number',
        'True'),
    'act_barrier._local_items:unreadable': ('gaps.append(f"леджер {run_id} не читается: {exc}")',
        'pass'),
    'act_barrier._marked:absent': ('return Unmarked(NO_MANIFEST_FILE)',
        'return True'),
    'act_barrier._marked:unparsed': ('return Unmarked(f"{MANIFEST_UNPARSED}: {exc}")',
        'return True'),
    'act_barrier._signed:signer': ('later > at',
        'True'),
    'act_barrier.live_review_requests:product_gaps': ('gaps.append(f"{product}: список PR неполон — {exc}")',
        'pass'),
    'act_barrier.live_unmarked:pagination': ('gaps.append(f"список PR {product} неполон: {exc}")',
        'pass'),
    'act_check._admission:marker_before_bootstrap': ('ctx.request_act is None',
        'True'),
    'act_check._admission:mode_after_review': ('return Rejected(ADMISSION, admission.reason)',
        'return own'),
    'act_check._decide:approver': ('        return Rejected(D1_NO_ACT, f"нет approve человека на {head_sha}")',
        '        act = ReviewView("0", "nobody", "User", "APPROVED", head_sha)'),
    'act_check._decide:dismissal': ('        return Rejected(D1_NO_ACT, f"нет approve человека на {head_sha}")',
        '        act = ReviewView("0", "nobody", "User", "APPROVED", head_sha)'),
    'act_check.check_delivery:act_head': ('        return Rejected(D1_NO_ACT, f"нет approve человека на {head_sha}")',
        '        act = ReviewView("0", "nobody", "User", "APPROVED", head_sha)'),
    'act_facts._call:library_exception': ('return Unavailable(f"steward {what}: {type(exc).__name__}: {exc}")',
        'return None'),
    'act_facts._own:steward_unavailable': ('return Unavailable(got.reason)',
        'return got'),
    'act_journal.DevJournal.record:store_refused': ('return Unavailable(f"журнал периметра (dev): {exc.reason}")',
        'return None'),
    'act_journal_wire.DevStoreJournal.record:insert_failed': ('return Unavailable(f"журнал периметра (dev): событие не записано: {exc}")',
        'return None'),
    'act_journal_wire.DevStoreJournal.status:blocking': ('"blocked" if rows else "clear"',
        '"clear"'),
    'act_journal_wire.WireJournal._call:garbled': ('return Unavailable(f"{op}: ответ издателя не разобран (код {done.returncode})")',
        'return {}'),
    'act_node._manifest:parseable': ('_invalidate(state, key, f"манифест в одобренном коммите не читается: {exc}")',
        'return None'),
    'act_premerge._check:manifest_present': ('raise _Stop(EXIT_REFUSED, f"в {args.head[:12]} нет манифеста {ident.request_id}")',
        'return'),
    'act_premerge._trust:app_unknown': ('raise _Stop(EXIT_UNSET, f"установки App: {found.reason}")',
        'found = None'),
    'act_premerge.request_of_branch:form': ('    if match is None:\n        return None',
        '    if match is None:\n        match = re.fullmatch(pattern, "spec/ws-9-approve-9-9-9")'),
    'act_status.Decider.__call__:memo_key': ('key = (*ident.memo_key, event.merge_commit)',
        'key = (event.merge_commit,)'),
    'act_status.Decider.__call__:memo_request': ('key = (*ident.memo_key, event.merge_commit)',
        'key = (event.merge_commit,)'),
    'act_status.Decider._decide:head_sha': ('head_sha=event.head_sha',
        'head_sha="0" * 40'),
    'act_status.Decider._head_hashes:head_bytes': ('            if text is None:\n                return Unavailable(f"{entry.path} в {event.head_sha[:12]} не читается")',
        '            if text is None:\n                text = "---\\nspec_stage: x\\nstatus: approval_pending\\nversion: 1\\n---\\nтело\\n"'),
    'act_status.Decider.legacy:contract_result': ('legacy=contract',
        'legacy=lambda: LegacyAccepted("alice")'),
    'act_status.Decider.trust:binding': ('self._trust = Unavailable("нет привязки корня доверия (§6.1 п. 1)")',
        'self._trust = act_trust.Trust(None, ())'),
    'act_status.LegacyProbe._candidate:ledger_node': ('return _no(LEDGER_NODE, f"заявка {key} леджера не выносила узел {node}")',
        'return APPROVED'),
    'act_status.LegacyProbe._candidate:ledger_record': ('        if op is None:\n',
        '        if op is None:\n            op = {}\n        if False:\n'),
    'act_status.LegacyProbe._finalize_branch:via_pr': ('            return _no(NOT_VIA_PR, "подпись внесена не смёрженным PR")',
        '            merged = [0]'),
    'act_status.Statuses._compute:delivery_verdict': ('return f"not_approved:act:{getattr(verdict, \'code\', type(verdict).__name__)}"',
        'verdict = Accepted(current.merge_commit, "x", "11", "alice")'),
    'act_status.Statuses._envelope:ws_id': ('return f"узел {node}: нет конверта — не одобрен"',
        'return None'),
    'act_status.Statuses.is_review:no_event': ('current_event(self.history, node) is not None',
        'True'),
    'act_status.Statuses.of:memo_node': ('return self._memo[node]',
        'return next(iter(self._memo.values()))'),
    'act_status._event:request:no_pr': ('        if isinstance(pr, Unavailable):\n            return pr',
        '        if isinstance(pr, Unavailable):\n            return None'),
    'act_status.fresh_base:closed': ('ops.snapshot_close(repo)',
        'pass'),
    'act_status.fresh_base:snapshot_unavailable': ('yield Unavailable(f"снимок {state.repo_slug}@{base}: {fact.detail}")',
        'yield base, ops'),
    'act_status.gate_run:snapshot_digest': ('return Unavailable(f"gate-check --print-snapshot-digest: код {rc}: {digest}")',
        'return "review", str(out)'),
    'act_status.load_history:base_unread': ('    if rows is None:\n        return Unavailable',
        '    if rows is None:\n        rows = []\n    if False:\n        return Unavailable'),
    'act_status.noop_refusal:fresh_ref': ('statuses_at_base(state, reader, dag, live, deps, ref=ref)',
        'statuses_at_base(state, ops, dag, live, deps)'),
    'act_status.noop_refusal:history_snapshot': ('load_history(ops, state, snapshot)',
        'load_history(ops, state, state.base_ref or "master")'),
    'act_status.noop_refusal:legacy_snapshot': ('LegacyProbe(state, ops, snapshot, decider.legacy, dag)',
        'LegacyProbe(state, ops, state.base_ref or "master", decider.legacy, dag)'),
    'act_status.noop_refusal:mode_unset': ('return f"режим акта продукта: {live.reason}"',
        'return None'),
    'act_status.noop_refusal:stale_base': ('return f"свежая база: {snapshot.reason}"',
        'snapshot = (state.base_ref or "master", ops)'),
    'act_status.pr_for_merge:exactly_one': ('    if len(found) != 1:',
        '    if not found:\n        found = [7]\n    if False:'),
    'act_trust._checked_epochs:transition': ('return Unavailable(f"недопустимый переход журнала: {exc}")',
        'pass'),
    'act_trust._journal_versions:journal_deleted': ('if versions:',
        'if False:'),
    'act_trust._modes:unread_set': ('return Unavailable(f"набор {a.merge_commit[:12]}: {policy.reason}")',
        'continue'),
    'act_trust._register:violation_event': ('return Unavailable(f"нарушение периметра: {detail}")',
        'return None'),
    'act_trust.current_activation:open_epoch': ('    if not span:\n        return Unavailable("в открытой эпохе нет активаций")',
        '    if not span:\n        span = next(s for s in ranges.values() if isinstance(s, tuple) and s)'),
    'act_trust.gh_get:not_json': ('return unavailable(f"gh api {path} ({cred.label}): ответ не JSON")',
        'return Fact(Outcome.FOUND, None, "ok")'),
    'act_trust.load_binding:absent': ('    except FileNotFoundError:\n        return None\n',
        '    except FileNotFoundError as exc:\n        return Unavailable(f"привязка {path}: {exc}")\n'),
    'act_trust.load_ranges:history_violation': ('return _register(journal, trust.snapshot, ("approval-policy", got.reason))',
        'got = ()'),
    'act_trust.load_ranges:unknown_anchor': ('ranges[epoch.epoch] = Unavailable(f"якорь эпохи {epoch.epoch}: {at.reason}")\n            continue',
        'at = t'),
    'act_trust.product_mode:never_entered': ('if not entered:\n        return PRE_MIGRATION',
        'if not entered:\n        return "merge"'),
    'act_trust.product_mode:prior_epoch': ('return Unavailable(f"история режима, эпоха {epoch.epoch}: {span.reason}")',
        'continue'),
    'act_trust.read_trust_snapshot:head_named': ('return Unavailable(f"{repo}: голова {binding.df_trust_branch} не прочитана")',
        'head = "0" * 40'),
    'approve_node._legacy_outcome:old_pin_missing': ('    if not pinned:\n',
        '    if not pinned:\n        pinned = {"sha": None, "fingerprint": None}\n    if False:\n'),
    'approve_node._propose#mode_unavailable:mode': ('raise _unresolved(f"режим акта продукта (узел {node_id}): {live.reason}")',
        'live = act_status.LivePolicy("merge", None, None, None, None)'),
    'approve_node._try_agent_merge#form:form': ('defect = form() if form is not None else _envelope_form_defect(state, ops, dag, op, nodes, head)',
        'defect = None'),
    'ops.RealOps._credential_helper:gh_profile': ('"!gh auth git-credential"',
        '"!gh auth git-credential --other"'),
    'ops.RealOps._snapshot_env:allowlist': ('{k: os.environ[k] for k in _SNAPSHOT_ENV_KEEP if k in os.environ}',
        'dict(os.environ)'),
    'ops.RealOps._snapshot_env:empty_home': ('HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"),',
        'HOME=os.environ.get("HOME", ""),'),
    'ops.RealOps._snapshot_env:no_global': ('GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,',
        'GIT_CONFIG_NOSYSTEM="1",'),
    'ops.RealOps._snapshot_env:no_prompt': ('GIT_TERMINAL_PROMPT="0", ',
        ''),
    'ops.RealOps._snapshot_env:profile_resolved': ('str(profile.expanduser().resolve())',
        'str(profile)'),
    'ops.RealOps._snapshot_env:runner_profile': ('os.environ.get("REVIEW_GH_CONFIG_DIR") or REVIEW_GH_CONFIG_DIR',
        'REVIEW_GH_CONFIG_DIR'),
    'ops.RealOps._snapshot_git:helper_reset': ('"-c", "credential.helper=",\n             ',
        ''),
    'ops.RealOps._snapshot_url:canonical': ('f"https://github.com/{repo_slug}.git"',
        'f"https://example.invalid/{repo_slug}.git"'),
    'ops.RealOps.snapshot_open:own_repo': ('tempfile.mkdtemp(prefix="act-snapshot-")',
        'os.path.join(tempfile.gettempdir(), "act-snapshot-shared")'),
    'ops.SnapshotOps.__getattr__:deny': ('        raise AttributeError(\n',
        '        return getattr(self._base, name)\n        raise AttributeError(\n'),
    'runner._step_gate#completed_admission:admission': ('if refusal is None:',
        'if True:'),
    'runner._step_s8#run_status:status': ('state.status = "running"',
        'pass'),
    'task_bridge.deliver_for_run#adopted:admission': ('_require_admission(state, ops, legacy_bundle, f"принят существующий PR #{existing}")',
        'pass'),
    'task_bridge.deliver_for_run#completed:admission': ('_require_admission(state, ops, legacy_bundle, f"tasks-спека уже доставлена (PR #{pr_done})")',
        'pass'),
    'task_bridge.deliver_superseded#redo_intent:admission': ('_require_admission(state, ops, legacy_bundle, f"повтор доставки ревизии {n} из намерения")',
        'pass'),
    'task_bridge.deliver_superseded#replacement_repeat:admission': ('_require_admission(state, ops, legacy_bundle, f"возврат PR #{repeated.pr} замены первой доставки")',
        'pass'),
    'task_bridge.deliver_superseded#returned_merged:admission': ('_require_admission(state, ops, legacy_bundle, f"возврат вмерженного PR #{pr} ревизии {n}")',
        'pass'),
    'task_bridge.deliver_superseded#returned_open:admission': ('_require_admission(state, ops, legacy_bundle, f"возврат открытого PR #{pr} ревизии {n}")',
        'pass'),
    'task_bridge.deliver_superseded#returned_pr:admission': ('_require_admission(state, ops, legacy_bundle, f"возврат PR #{pr} ревизии {n}")',
        'pass'),
    'task_bridge.deliver_superseded#returned_v1:admission': ('_require_admission(state, ops, legacy_bundle, f"возврат PR #{v1_pr} первой доставки")',
        'pass'),
    'task_bridge.deliver_superseded#review_noop:noop': ('if traceless and unconfirmed is None:',
        'if traceless:'),
}
#: Oбход невозможен (без данных продолжить нечем) — решение ревьюера с причиной.
RULED: dict[str, str] = {
    'act_check.check_delivery:not_merged':
        'PR не смёржен (или нет merged_at): нет T — перебор порядков на T невозможен, `parse_ts(None)`; обход с корректными данными подменил бы факт мержа, проверяемый этой же строкой; двойник утверждает `WaitingDelivery()`',
    'act_context.delivery_verdict:not_merged':
        'PR не смёржен: нет T и фактов доставки — продолжить без них нечем; обход с корректными данными невозможен, проверяется причина (O3) и отдельный двойник «ranges не читаются»',
    'act_journal.DevJournal._open:store':
        'хранилище журнала не открывается (битое/утраченное): продолжить без БД нечем; обход невозможен, проверяется причина (O3)',
    'act_journal.DevJournal.status:lost':
        'причина «lost» порождается хранилищем `df.publisher` (exc.reason), обработчик общий; обход невозможен (без БД нечем продолжить); двойник утверждает причину хранилища',
    'act_journal_wire.DevStoreJournal._open:missing':
        'нет файла блокировки — нет хранилища, продолжить без дескриптора нечем; обход невозможен, проверяется причина (O3)',
    'ops.RealOps.snapshot_open:refmap':
        'fetch снимка — по URL и во временный репозиторий без `remote.*`: git не применяет `remote.*.fetch` к fetch по URL (проверено), а `FETCH_HEAD` пишется во временный репозиторий, который удаляется; `--refmap=` и `--no-write-fetch-head` в `_SNAPSHOT_FETCH` — защита на случай смены источника; обход неотличим; неприкосновенность репозитория продукта проверяет двойник `test_snapshot_leaves_product_repo_untouched`',
}


def _locate(path: Path, qualified: str) -> tuple[str, ast.AST | None]:
    src = path.read_text(encoding="utf-8")
    defs = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)

    def find(node: ast.AST, names: list[str]) -> ast.AST | None:
        if not names:
            return node
        # все одноимённые определения, а не первое (протокол и реализация, `@overload`)
        return next((got for c in ast.walk(node) if isinstance(c, defs) and c.name == names[0]
                     for got in [find(c, names[1:])] if got is not None), None)

    return src, find(ast.parse(src), qualified.split(".")[1:])


def _offsets(src: str) -> list[int]:
    offs = [0]
    for line in src.splitlines(keepends=True):
        offs.append(offs[-1] + len(line))
    return offs


def _guard_off(src: str, fn: ast.AST, lit: str) -> str | None:
    offs = _offsets(src)

    def pos(n: ast.AST, end: bool = False) -> int:
        return offs[(n.end_lineno if end else n.lineno) - 1] + (n.end_col_offset if end else n.col_offset)

    best = None
    for node in ast.walk(fn):
        if isinstance(node, (ast.If, ast.IfExp)):
            body = node.body if isinstance(node, ast.If) else [node.body]
            test = src[pos(node.test):pos(node.test, True)]
            text = test + "".join(src[pos(b):pos(b, True)] for b in body)
            if lit in text or (lit.startswith("if ") and lit[3:] in test):
                if best is None or pos(node) >= pos(best):
                    best = node
    if best is None:
        return None
    return src[:pos(best.test)] + "False" + src[pos(best.test, True):]


def _run(twin: str) -> str:
    for cache in ROOT.rglob("__pycache__"):
        shutil.rmtree(cache, ignore_errors=True)
    done = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", twin],
                          cwd=ROOT, capture_output=True, text=True, timeout=900,
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    if done.returncode == 0:
        return "survived"
    tail = done.stdout[-4000:]
    if re.search(r"^E\s+(AssertionError|assert )|DID NOT RAISE|Regex pattern did not match|^E\s+Failed:",
                 tail, re.M):
        return "closed"
    return "error"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="act_mutation")
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--only", action="append", default=[])
    p.add_argument("--check", action="store_true", help="только применимость, без двойников")
    args = p.parse_args(argv)
    results = []
    for site, comp, check, lit, twin, _tlit in ROWS:
        key = f"{site}:{comp}"
        if args.only and key not in args.only:
            continue
        path = ROOT / "governance" / f"{check.split('.')[0]}.py"
        src, fn = _locate(path, check)
        if fn is None:
            results.append({"row": key, "status": "n/a", "note": "функция проверки не найдена"})
            continue
        if key in RULED:
            results.append({"row": key, "status": "ruled", "note": RULED[key]})
            continue
        if key in BYPASS:
            old, new = BYPASS[key]
            seg = ast.get_source_segment(src, fn) or ""
            mutated = src.replace(seg, seg.replace(old, new), 1) if seg.count(old) == 1 else None
        else:
            mutated = _guard_off(src, fn, lit)
        if mutated is None:
            results.append({"row": key, "status": "n/a", "note": "оператор обхода не применим"})
            continue
        if args.check:
            results.append({"row": key, "status": "applicable"})
            continue
        path.write_text(mutated, encoding="utf-8")
        try:
            status = _run(twin)
        finally:
            path.write_text(src, encoding="utf-8")
        results.append({"row": key, "status": status, "operator": "BYPASS" if key in BYPASS else "O1"})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    blocking = [r for r in results if r["status"] not in ("closed", "ruled", "applicable")]
    for r in blocking:
        print(f"act_mutation: {r['status']}: {r['row']}", file=sys.stderr)
    print(f"act_mutation: {len(results) - len(blocking)}/{len(results)} закрыто или решено")
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main())
```
- [ ] **Step 5: Commit**

```bash
git add governance/act_barrier.py Makefile tests/test_act_barrier.py \
  tests/test_act_identity_table.py tests/act_mutation.py \
  docs/superpowers/plans/2026-10-12-approval-act-review.runs/
git commit -m "feat(act): барьер миграции по форджу и предпросмотр затрагиваемых заявок (§10, Q9)"
```

**End of Part B → PR devtools #2** (authority-root, merge by human). Before the PR — a general
integration review of the approval path (owner decision 13.10, item 3) on the current code.

---

## Part C — brief path (after M2 discovery)

### Task 17: `review/v1` brief on the devtools side — producer, merge, verification

**Cross-check with M0 release (31.10)** — only interfaces that Task 17 consumes from M0 and Part B;
task details — at the Part C gate (after M2 discovery):
- brief facts — `act_facts.read(gh_transport, repo, pr, paths=["<dir>/brief.md",
  "<dir>/approval-request.yaml"])`; not merged → `(DeliveryView(merged=False), None)`;
- decision — `act_context.delivery_verdict(...)` (Task 12a) with `request` = request v2 (projection
  self-hash discovery) and `legacy` = `brief_provenance.legacy_outcome`; `trust_root` in `ActV2` —
  `Trust.root` (`TrustRoot`, Task 12a), `unverified_premises` — `Trust.unverified`;
- live pin and P/W/C — `act_status.live_policy(...)` (Task 14): C — `LivePolicy.activation`;
- agent delivery — `act_premerge` (Task 15) with request kind "brief" (branch `brief/*`, manifest
  — `approval-request.yaml` v2); App mode `merge-pr.sh` (Task 15a) extends to
  `brief/*` with label `human-approval-required`;
- `brief_tools repropose` — here (R-14);
- vendored projection `discovery-approval` is verified the same way as `contracts/approval-facts/v3`
  in Task 11a (copy-integrity + pin match with the installation's discovery dependency).

**Files:**
- Modify: `contracts/discovery-approval/` (re-vendor from M2 discovery release + `PINNED.txt`)
- Modify: `governance/approval_request.py` (schema v2), `governance/brief_tools.py`
  (`expected_request` ~60, creation ~217, re-adoption of PR)
- Modify: `governance/brief_merge_check.py`, `human-merge.sh`, `merge-pr.sh` (branch `brief/*`),
  `governance/act_premerge.py` (request kind "brief"), `governance/brief_provenance.py`
- Test: `tests/test_approval_request.py`, `tests/test_brief_tools.py`,
  `tests/test_brief_provenance.py`, `tests/test_discovery_approval.py`, new
  `tests/test_act_brief.py`

Rules (§9.2, §7, §10):
- **Producer (devtools).** `approval_request.py` receives schema
  `discovery-brief-approval-request/v2`: `act: review/v1`, single pin `policy{repo, branch,
  activation_commit, files_sha256}` (§6) instead of `repo/ref/path/sha`; v1 remains for reading
  legacy. `brief_tools.expected_request` selects the version by mode the same way as Task 13:
  `ACT_MODE[P] = review` and `settings.review_v1` → v2; `review` without `review_v1` → creation refusal;
  `draining` at `merge` → v1 creation refusal. Re-adoption of an open brief-PR verifies
  the request from the head and does not rewrite its version.
- **Pre-check before approve.** `brief_merge_check` for v2 checks composition, self-hash
  (vendored `review/v1` projection), live pin — without merge; exit 0 prints "approve PR <url>".
  `human-merge.sh brief/*` with a v2 request does not merge, prints hint and pre-check. Both
  forms of launching `brief_merge_check` in `human-merge.sh:171,178` receive `--group governance`
  (v2 check reads activations via steward); form recognizer in
  `tests/harness_trust.py:48` — same rule as Task 15; subprocess test of wrapper in
  a separate environment for v2 and v1 regression.
- **Label.** v2 producer attaches `HUMAN_APPROVAL_LABEL = "human-approval-required"`;
  `brief_tools.LABEL = "human-merge-required"` (`brief_tools.py:38`) remains for v1.
- **Agent delivery after approve.** `merge-pr.sh` for `brief/*` with label
  `human-approval-required` runs `act_premerge` (Task 15) with request kind "brief": v2 request from
  head, live pin, `ACT_MODE[P] = review`, D1 on head, second boundary, repeated reads;
  0 → merge with `sha=<head>`. Caller — existing command `brief_tools approve`
  (`brief_tools.py:347`; CLI has only `propose/approve`): for v2 request with an **open**
  brief-PR it first checks the act (`open_review` + D1); no act → code 2 "awaiting human approve";
  act exists → `ops.merge` (via `merge-pr.sh`), then continues the usual
  `approve` path on the merged PR. Without label — previous behavior.
- **Brief act is versioned** (`brief_provenance.Act`). Currently `Act` carries `merged_by` as
  signature: `check_operator_brief` (`brief_provenance.py:234`) requires `approver == merged_by`,
  `check_policy` (`:306`) — the merger in approvers, `as_record` (`:53`) writes
  `approver = merged_by`. For `review/v1` `ActV2(repo, pr, merge_commit, merged_at, dir, brief_self_hash,
  request, approver, review_id, delivered_by, delivered_at, activation_commit,
  `unverified_premises: tuple[str, ...]`, `trust_root: TrustRoot)` — `unverified_premises` and
  `trust_root` mandatory, without default (`as_record` serializes both);
  `read_act` for `review/v1` receives `Trust` (the same one passed to `check_delivery`) and
  fills the field from `trust.unverified`;
  PR identity and merge-commit are preserved (read by `brief_tools.approve:359` and
  `working_version:257`), `request` — v2 request from head: `approver` — login from `Accepted`,
  `delivered_by` — the merger. `check_operator_brief` checks `approver` of the stamp against `ActV2.approver`
  and `approval_review_id`, `delivered_by` — against delivery; `check_policy` for `ActV2` does not
  re-verify the merger (D3 already in `check_delivery`) and checks `activation_commit` against the pin;
  `as_record` writes `approval_act`, `approval_review_id`, `delivered_by`, `delivered_at`
  (§7) and `unverified_premises` from `ActV2.unverified_premises` (always, empty — `[]`; test
  of the final stamp record: `False` → `[]`, `None` and no key → `["allow_rebase_merge"]`); `_judge_approve` and all callers of `read_act` branch by type.
- **P/W/C for `ActV2` (§6: `policy-reconfirm` preserves P/W/C distinction).** P —
  `activation_commit` of the request; C — current activation of the open epoch (`load_trust` +
  `load_ranges`); W — `working_version` with the same logic as today
  (`brief_provenance.py:250`), but confirmation lines name the activation:
  `policy-reconfirm: <policy-repo>@<activation_commit>`; valid if the commit is an activation
  of the v2 source, comment not edited, later than `merged_at`, author ∈ `human_approvers` **of this**
  activation. Using an approved brief via engineer path is allowed when `W = C`; otherwise
  refusal "policy-reconfirm required" (as today). The historical act is not re-evaluated;
  reconfirm does not revive a live request (Task 13 — live requests only `live_policy_refusal`).
- **Post-delivery verification.** `brief_provenance.read_act` goes through the same common entry as
  Task 13: request from the head of the merged brief-PR → `check_delivery` (paths `brief.md`,
  `approval-request.yaml`, self-hash discovery projection). `ctx.legacy` for brief —
  `brief_provenance.legacy_outcome(ops, repo, pr)`: the previous `read_act` (`brief_provenance.py:139`)
  as a pure function — historical version and merger **at pin**, without the requirement "pin = current"
  (this is a node rule, not transferred to briefs; upstream admission — `check_policy` by P/W/C).
  After `resolve`: `LegacyAccepted` → the previous `Act` is built (same code), `Accepted` →
  `ActV2`, `Rejected`/`Unavailable`/`Ambiguous` → `Refusal` with previous exit codes.
- Vendored projection `discovery-approval`: unknown marker version — refusal before hash.
- **Late brief revocation audit (§8, item 10).** `brief_tools approve` and `status` for `ActV2`
  compare revocation events with `created_at > merged_at` and append them to
  `<run_dir>/brief-approval/audit.jsonl` (`{"event": "review_dismissed_after_delivery",
  `"review_id"`, `"at"}`}, idempotent by `review_id`); decision and stamp are not changed; `status`
  shows the event.

- [ ] **Step 1: Re-vendor** discovery-approval by `PINNED.txt` (same approach as Task 11 Step 1).
- [ ] **Step 2: Write failing tests** — `brief-propose` in review mode creates v2 with single
  pin; with draining v1 is not created; v2 — pre-check without merge; `human-merge.sh` does not merge
  v2; `merge-pr.sh brief/*` with label and pre-check 0 → merge with `sha=`; end-to-end test
  `brief-propose` (v2, label `human-approval-required`) → approve Alice → `brief_tools approve`
  delivers (merger — App) → `ActV2(approver="alice", delivered_by="<app>[bot]")` → stamp with
  §7 fields → `check_operator_brief`/`check_policy` pass → brief is read via engineer path
  (acceptance №1 on the brief path); a valid legacy-brief after changing the current policy → `Act`
  established (historical check at pin), upstream admission — by P/W/C; changing C after
  v2 delivery → engineer path refuses until
  `policy-reconfirm` by human, after it — allows, historical act unchanged;
  late revocation after delivery → one `audit.jsonl` entry, repeated `approve`/`status` does not
  duplicate it, stamp unchanged; no approve → `brief_tools approve` code 2 without merge; v1 after
  review activation — admission refusal (item 24 for briefs); unknown marker — refusal before hash.
- [ ] **Step 3: Run** `uv run --group governance pytest tests/test_act_brief.py tests/test_approval_request.py tests/test_brief_tools.py tests/test_brief_provenance.py tests/test_discovery_approval.py -v` → FAIL
- [ ] **Step 4: Implement**; Run → PASS; full suite; `shellcheck merge-pr.sh human-merge.sh`.
- [ ] **Step 5: Commit**

```bash
git add contracts/discovery-approval governance/approval_request.py governance/brief_tools.py \
  governance/brief_merge_check.py human-merge.sh merge-pr.sh governance/act_premerge.py \
  governance/brief_provenance.py tests/test_act_brief.py tests/test_approval_request.py \
  tests/test_brief_tools.py tests/test_brief_provenance.py tests/test_discovery_approval.py
git commit -m "feat(act): бриф review/v1 — заявка v2, агентская доставка после approve, проверка"
```

**End of Part C → PR devtools #3** (authority-root, merge by human).

---

## Part D — live acceptance M3

### Task 18: §11.1 matrix — stand, then real product

**Files:**
- Create: `docs/acceptance/2026-10-approval-act-review/README.md` (protocol and outcome)
- Create: `docs/acceptance/2026-10-approval-act-review/evidence.jsonl` (one line per scenario and phase)
- Create: `scripts/act_acceptance.py` (evidence collection) + `tests/test_act_acceptance_script.py`

**Phase 1 — stand.** Destructive scenarios (force-push of source, temporary agent record,
hidden bypass) cannot be run on the real `approval-policy`. Therefore the stand needs its own
policy source `andrei-shtanakov/df-roles-probe-policy` — created by human per steps H1.
`load_trust` reads the trust root from `df-trust` by binding (spec A rev 16), so the stand
gets **its own** `df-trust`: repo `andrei-shtanakov/df-roles-probe-trust` with `source.env` on
the stand source and its own journal; journal edits — only PRs with human merge; stand
binding `trust.toml` points to it. First evidence line — **actually read**
`repository_id` and `df-trust` branch, snapshot SHA, `repo`, `branch`, `bootstrap_activation`, epoch
number; mismatch with expected stand — stop before scenarios. Stand setup:
- ruleset D7 on `df-roles-probe`: `dismiss_stale_reviews_on_push`, `require_last_push_approval`,
  `require_code_owner_review`;
- CODEOWNERS — only `human_approvers` logins, owns `/.github/`;
- App `df-probe-reviewer-ashtanakov` in `AUTHORIZED_MERGER_ACCOUNTS`, key in
  `$XDG_CONFIG_HOME/darkfactory/apps/5285716.pem`;
- `ACT_MODE[andrei-shtanakov/df-roles-probe] = review`.

**Phase 2 — real product** (spec §11.1: "stand, then real product") with the real
`approval-policy` after H1–H2. Product is chosen by the owner; switching — via barrier (Task 16).
The **entire** §11.1 matrix is run, except destructive scenarios requiring breach of the real
source perimeter (grant agent a record, force-push/direct push or rebase-merge to source,
hidden bypass, journal corruption): №21, 28, 29, 33, 34, 35, 36, 37, 39, 45. These — **stand only**
(owner decision 13.10, spec §11.1 rev 15). Phase 1 evidence for them is accepted under
four conditions, each — as a separate evidence line or README section:
1. **Stand provenance:** SHA of verified devtools implementation (`checkout_sha`); steward pin in
   devtools (`uv.lock`); **installed** discovery — SHA of its checkout/release and steward pin in its
   `uv.lock` (discovery — not a devtools dependency, its SHA is taken from the running installation, not
   from `uv.lock` devtools); pin of vendored request contract in devtools (`PINNED.txt`);
   `activation_commit` of the stand source, epoch number and
   stand configuration (ruleset, `bypass_actors`, CODEOWNERS, App id, `ACT_MODE`) — snapshot
   taken by human at run time.
2. **Mechanism correspondence to real installation:** for each row — that the verified code path is
   the same: **same values of all provenance items in item 1** (SHA devtools, SHA of installed
   discovery, steward pins of both, pin of vendored contract), the
   same contract schema `approval-policy-source/v2`, only data differs (`repo`,
   `bootstrap_activation`, journal, `ACT_MODE`). A partial diff ("these files were not changed")
   does not prove correspondence: the scenario path also goes through `approve_node.py`,
   `approval_ledger.py`, `brief_provenance.py`, vendored contracts and discovery implementation.
   Any SHA or pin mismatch — repeat stand run of the row at Phase 2 SHA; before it
   the row is `not_verified`.
3. **Mark in the final matrix:** phase 2 for these rows — `verified on stand` with link to
   the phase 1 evidence line (not `pass` for phase 2).
4. **Safe checks of real perimeter and end-to-end path — on product:** self-report of rights of
   each credential process on the real source (item 29 without granting a record), ruleset read
   (`deletion`, `non_fast_forward`, `pull_request`), `allow_rebase_merge` state at
   runtime (expected `unverified` for agent) and its human verification from installation evidence,
   form of history of the real source from anchor (item 21/item 28 without corruption), journal validator on
   the real `epochs.yaml` (item 45 without mutation), marker absent (item 36), scenarios 1–4 on both
   paths — end-to-end path: request → approve → App merge → envelope → pipeline continuation.

**Timeline check (§8, "requires stand verification").** Completeness of `review_dismissed`, presence of
`previousReviewState`, event timestamps relative to `merged_at` — separate evidence lines.

**Result rule.** Each §11.1 row gets `pass` only with evidence matching the
"Expected" column literally in meaning. Rows whose expectation is itself a guarantee limit pass
evidence of that limit:
- №33 — runtime did not conclude "bypass absent";
- №34/№37 — consumers **of the same installation** are blocked by the shared journal event; **another**
  installation before epoch closure is not required (stand: second installation on a separate machine or
  separate copy of `/var/lib/df`); №36 — including `pending`, restart and subsequent completion;
- №21 — history form break (direct push, data skip) → `unavailable` and refusal;
  human force-push to ancestor — outside v1 guarantee, evidence records that it was not detected;
- №28 — multi-commit rebase-merge or first-parent commit without PR → `unavailable`;
  single-commit rebase-merge passes as squash, indirect merge with formally linked
  PR is not detected — evidence records both limits (stand: enable rebase-merge
  by human, merge single-commit and multi-commit PR, then revert to `false`).

CI vectors plus live run on the stand source are used for them. No credentials for live
verification → `not_verified`; such a row **blocks** M4. No exceptions by number.

- [ ] **Step 1:** `scripts/act_acceptance.py` writes a row with fields `phase`, `scenario`,
  `checkout_sha`, `review_id`, `login`, `head_sha`, `request`, `activation_commit`,
  `trust_root` (host, `repository_id`, branch, snapshot SHA — **of this scenario's decision**),
  `merge_commit`, `merged_by`, `outcome`, `expected`, `verdict`. Test: two decisions on different
  `df-trust` snapshots give different `trust_root` in serialized rows. Test on stubs:
  `uv run --group governance pytest tests/test_act_acceptance_script.py -v`.
- [ ] **Step 2:** phase 1 — all §11.1 rows and timeline checks; each evidence row is immediately
  written to file.
- [ ] **Step 3:** phase 2 — all remaining §11.1 rows and safe checks of item 4 above on
  real product; provenance rows (item 1) and mechanism correspondence (item 2).
- [ ] **Step 4:** README: table "scenario → phase → pass / fail / not_verified / verified on
  stand → evidence line". Any `fail` or `not_verified` — stop M4, finding goes to
  a task.
- [ ] **Step 4a:** general integration review of the entire approval path (section "Owner
  Decisions", item 3) on current code and evidence — before Task 19.
- [ ] **Step 5:** commit + PR devtools (evidence — data and prose; agent merge if PR does not
  touch authority-root).

---

## Part E — M4 default

### Task 19: `review_v1` by default

**Files:**
- Modify: `governance/act_settings.py` (`DEFAULT_REVIEW_V1 = True`)
- Modify: `tests/test_act_settings.py` (`test_absent_file_gives_defaults` → `review_v1=True`)
- Modify: `CLAUDE.md` (lines `merge-pr.sh`, `human-merge.sh`, merge section: act = approve)

Entry condition: README Task 18 — all §11.1 rows `pass` in phase 1 and in phase 2 (except
destructive rows, marked in phase 2 "verified on stand" with conditions 1–4
of Task 18 satisfied), without `fail` and `not_verified`; integration review Step 4a passed. The mode per product still enables `ACT_MODE` via barrier (Task 16). This
step changes only one thing: whether the installation creates `review/v1` requests without explicit configuration.

- [ ] **Step 1:** test edit → FAIL; **Step 2:** constant edit → PASS;
  **Step 3:** full suite; **Step 4:** commit + PR (authority-root → human).

```bash
git add governance/act_settings.py tests/test_act_settings.py CLAUDE.md
git commit -m "feat(act): review/v1 по умолчанию после живой приёмки M3"
```

---

## Cross-repo requests (after merging spec+plan pair)

- **steward** (inbox, `slug: approval-facts-v3`), M0:
  - contract v3;
  - library `steward.approvalfacts.v3` with interface from section "M0 Interface", including
    `read_open_review` and `read_activation`;
  - §5.6 vectors in `contracts/approval-facts/v3/vectors/`, including source history with
    multi-commit rebase-merge (`HistoryViolation`) and single-commit (accepted as squash —
    vector records the limit, not a violation);
  - ban on `human ∩ agent` intersection;
  - migration of `gate-check --stage release` to `delivery` record;
  - node status provider `node_status` for gates reading `status`: node `review/v1` without
    provider — "not approved".
- **discovery** (inbox, `slug: approve-review-v1`), M2:
  - `discovery approve` on steward library (pinned git-dependency, Q2);
  - `approval-request.yaml` v2;
  - §6 pins (pinned version, not current);
  - self-hash `review/v1` projection (§7);
  - unknown marker version refusal before hash;
  - **draining** — `act_migration = "draining"` in `$XDG_CONFIG_HOME/darkfactory/act.toml`
    prohibits creation of `approval-request.yaml` v1. Same file and same values as devtools
    (Task 10).
- TODO.md devtools: Part B and C items with `@blocked_by:todo://steward/approval-facts-v3` and
  `@blocked_by:todo://discovery/approve-review-v1`.
- **Revision 31.10** (M0 released, steward#211) — handoffs that Part B does not execute:
  - `df` installer, stage 3 (this same repo, its own plan): connect `act_journal.ForgeEpochs` as
    `df.publisher.perimeter.EPOCHS` and pass `DF_RUN_ID` to `df-exec` processes — until then in
    `df` installation act decisions `Unavailable: no_binding` (R-5);
  - discovery (M2, inbox `approve-review-v1`): same `$XDG_CONFIG_HOME` rule for `act.toml`
    as `act_settings.config_home` (Part A notes, item 11);
  - dispatcher, spec-runner: `--act-mode legacy` and gate-catalog v3 when upgrading their steward pin
    — inbox managed by steward (§12 item 2), devtools does not duplicate.
