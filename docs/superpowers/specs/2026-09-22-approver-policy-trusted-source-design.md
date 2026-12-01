# Signing policy §I12 from a trusted source — `approval-policy`

Date: 2026-09-22. Status: **accepted** — spec and pair converged (local Codex
cycle), D3 clarification signed by owner 2026-09-22 (§2). PR devtools#341. Epic:
`eco.dark-factory`. Actionable item — `TODO.md`
`@id:approver-policy-trusted-source`.

Foundations:
- owner decision 2026-09-21 (in TODO item): trusted source, write-inaccessible
  to the party whose work it authorizes; three boundaries;
- owner decisions 2026-09-22 (§2 D1–D5): separate policy repository,
  commit SHA pin at candidate, re-read at finalize, refusal with preserved
  request and explicit reason on unavailability/empty/version change,
  transition to new version requires re-establishing authorization,
  CLI and environment do not override the list;
- rule `prograph-vault/authored/rules/approver-policy.md` (policy value;
  after this work the rule changes delivery method — request
  prograph-vault#147 is expanded, see §8);
- §I12 mechanics — `docs/superpowers/specs/2026-09-09-tasks-supersede-contract-design.md`;
- code: `governance/approval_facts.py` (`approver_allowlist`,
  `policy_fingerprint`, `authorized_signature`, `Authorization`),
  `governance/approve_node.py` (`_propose` — phase 1, including joining
  a live request via `extend_request`; `_reconcile_candidate` — phase 2;
  `_finalize` — phase 3), `governance/approval_ledger.py` (`start_request`,
  `extend_request`, `record_merge`, `next_step`, `TERMINAL_STATUSES`),
  `governance/ops.py` (`remote_branch_head_fact` — GraphQL, FOUND/ABSENT/
  UNAVAILABLE; `show_repo_file_bytes` — REST contents), `governance/ssot_env.py`
  (`read_key`), `governance/authority_root.py` +
  `contracts/authority-root/v1/paths.env`, `human-merge.sh`.

## 1. Goal and Boundary

### 1.1. What is observed today

The allowlist of accounts whose merge creates a node signature is read from the
environment variable `AUTHORIZED_APPROVER_ACCOUNTS` of the process that establishes
the merge fact (`approval_facts.approver_allowlist`). This is the same side whose
work the signature authorizes: if the agent runs finalization, it supplies the
policy itself. `Authorization.source` records the variable name, not a location
that someone else controls. An empty policy already refuses before candidate (#332)
and doesn't bury the request at phase 2 (#338) — both fixes are about passing the
value, not about its source. `human-merge.sh` checks the login against the same
variable.

### 1.2. What is introduced

The canonical list lives in a **separate policy repository** where the executor
(`ai-prosto` and any agent) cannot write, and changes are made by the owner.
The §I12 mechanics read the list from this repository by a **pinned commit SHA**:
candidate pins the version, finalize reads the same version and verifies the
current one hasn't changed. Environment and launch arguments don't set or
override the list.

The independence this provides — **from the executor's environment and CLI and
from the list itself**. From the checked devtools tree it is exactly as much as
authority-root: the source coordinates live in an SSOT file under authority-root
(§3.3), and a PR touching them is not reviewed or merged by the agent (`accept_pr`,
`merge-pr.sh`). No guard in devtools has full independence from the tree, and this
spec doesn't promise it.

### 1.3. What this work is not

- Not a change to the policy value: the list stays `andrei-shtanakov`.
- Not a security boundary on the forge side: the real boundary is repository rules.
- Not a change to phase 3 (`_finalize`): it verifies the integrity of the recorded
  decision and doesn't re-apply the allowlist.

## 2. Owner Decisions

| # | Decision | Date |
|---|---|---|
| D1 | Source is a separate policy repository; executor has no write access; changes are approved by the owner. An authority-root path inside devtools doesn't provide independence | 2026-09-22 |
| D2 | Candidate pins the policy version by commit SHA; finalize re-reads it from the trusted source | 2026-09-22 |
| D3 | Unavailability, empty content, or change in current version relative to the pinned one — refusal with preserved request and explicit reason | 2026-09-22 |
| D4 | Transition to a new version requires re-establishing authorization | 2026-09-22 |
| D5 | CLI and executor environment do not override the list | 2026-09-22 |
| D6 | Three implementation boundaries: source outside the checked tree with independent access control; environment and arguments don't override it; candidate and finalize use one pinned version, unavailable or changed — refusal with explicit reason | 2026-09-21 |

**D3 clarification — signed by owner 2026-09-22:** "confirmed change of the
trusted policy version terminates the request with a separate reason
`policy_changed`, preserving its history and evidence. After this, a new candidate
with the new policy version and re-authorization is allowed. Network issues,
source unavailability, and content mismatch with the pin keep the request
alive and block progression." The argument that grew into the clarification:
the literal "refusal with preserved request" on a version change locks the node
forever: a request with `candidate_pr` and without `merged_by` stays live
(`next_step` = `AWAIT_CANDIDATE_MERGE`), every invocation on the node goes to
`_reconcile_candidate` and gets the same refusal, and a new candidate (`_propose`)
can't be started while a live request exists, and an already-merged candidate-PR
can't be closed. So the spec distinguishes two cases: **unestablished** fact
(network, unavailable source, substitution on the read path) — refusal with
preservation, as D3 requires; **established** fact of version change (both versions
read) — request termination with reason, after which a new candidate is normally
available, which is exactly "re-establishing authorization" D4.

Spec decisions (added per instruction "add repository name and access
configuration to the design section"):

| # | Decision |
|---|---|
| S1 | Repository `andrei-shtanakov/approval-policy`, **public**. The list is not a secret — it's published in the vault rule; trust comes from write restriction, not secrecy. Making it private would add a second access dependency (`pull` for `ai-prosto`) — in personal repositories there are three permission tiers (`pull`/`push`/`admin`, measured 2026-09-19), and extra grants mean extra surface |
| S2 | No co-authors: `ai-prosto` is not added in any role; only the owner can write by virtue of ownership |
| S3 | Ruleset on `main`: deletion and force-push prohibition, linear history, changes only via PR, no bypass actors, no required reviews (sole writer is the owner; forge doesn't allow approving your own PR; requiring review would make the branch unmodifiable — the class "green for admin ≠ passable for non-admin") |
| S4 | Layout: `policy/approvers.env` with single key `AUTHORIZED_APPROVER_ACCOUNTS=<login>[,<login>…]` and `README.md`. `.env` format — because devtools has a fail-closed reader of this format (`ssot_env.read_key`: refuses on absent key, duplicate, empty value), and the same key is read by the vault rule |
| S5 | **Version = last commit of `main` that touched `policy/approvers.env`** (commit SHA; D2 satisfied). Not HEAD of `main`: a README edit would bury all live requests (review, finding 5). The file is read at this SHA |
| S6 | Version change with a live request: at phase 2 — established fact about the version pair → request `invalidated` with reason of the form `policy_changed: pinned X, current Y` (machine prefix `INVALIDATION_POLICY_CHANGED = "policy_changed"` — distinguishable from other reasons; request record including `policy`, `candidate_pr`, `head_sha` is preserved in full — history and evidence are not erased). Then — new candidate with new version and re-authorization. No re-pin command for a live request: it would turn an act under one policy into an act under another |
| S7 | `AUTHORIZED_APPROVER_ACCOUNTS` in the executor's environment **is not read**; a set variable — named refusal before any effect on any phase ("variable is no longer the policy source; source is approval-policy@…"), with request preservation: an operator who set it by the old rule must hear that the intent is not being executed |
| S8 | Source coordinates — SSOT file `contracts/approval-policy-source/v1/source.env` (`APPROVAL_POLICY_REPO`, `APPROVAL_POLICY_REF`, `APPROVAL_POLICY_PATH`), prefix added to `AUTHORITY_ROOT_PREFIXES`; read by `ssot_env.read_key` (python) and `ssot_key` — a function today only in `merge-pr.sh`; in `human-merge.sh` it is **moved to a shared file** `ssot_env.sh`, read by both scripts (a third copy of the format would drift, which is why `ssot_env` was created). Constants in `governance/` could be redirected by the agent via their own PR under agent merge (review, finding 2) |
| S9 | Policy reading goes under the **default operator profile** `gh` — the same one used to establish forge facts (`pr_facts`, `find_pr`, `remote_branch_head_fact`); profile `~/.config/review` (`ai-prosto`) remains only for publication acts (`merge`, `close_pr`, review). The repository is public, so any authenticated profile reads it; default chosen — because policy is a forge fact, not an act |

## 3. Source

### 3.1. Repository `andrei-shtanakov/approval-policy`

```
README.md
policy/approvers.env      # AUTHORIZED_APPROVER_ACCOUNTS=andrei-shtanakov
```

Bootstrap — a plan step with explicit owner confirmation (creating the
repository is an external effect):

1. `gh repo create andrei-shtanakov/approval-policy --public` with an initial
   commit of two files;
2. ruleset `main` per S3 (`deletion`, `non_fast_forward`,
   `required_linear_history`, `pull_request` without required reviews;
   `bypass_actors: []`);
3. no co-authors (S2); verification —
   `gh api repos/andrei-shtanakov/approval-policy/collaborators` returns
   only the owner;
4. read verification under the default operator profile:
   `gh api graphql` with queries from §4.1 returns SHA and content.

The repository did not exist on 2026-09-22 (`gh repo view` — 404); bootstrap
is the first plan step, before code.

### 3.2. What constitutes a version

Policy version — SHA of the last commit to `main` that changed
`policy/approvers.env` (S5). Content is read **at this SHA**: two reads of
the same version must return identical bytes.

The fingerprint (`policy_fingerprint`) continues to be calculated from the list
composition (`v1:` + sha1 of sorted list; for `andrei-shtanakov` —
`v1:31bf1658…`, recalculated) — it answers "is this the same policy by content"
and is compatible with past ledgers. SHA answers "is this the same source version"
and is written alongside.

### 3.3. Source coordinates (S8)

`contracts/approval-policy-source/v1/source.env`:

```
APPROVAL_POLICY_REPO=andrei-shtanakov/approval-policy
APPROVAL_POLICY_REF=main
APPROVAL_POLICY_PATH=policy/approvers.env
```

`contracts/approval-policy-source/` is included in `AUTHORITY_ROOT_PREFIXES`
(`contracts/authority-root/v1/paths.env`). It doesn't need to be in
`_HARNESS_PREFIXES` (`accept_pr`) — `accept_pr` doesn't read it; test
`test_every_harness_input_is_authority_root_but_the_kit` checks the
`harness − authority` difference and doesn't change from adding only the
authority prefix — no test change, a separate test for prefix presence is added.
A PR touching this file is not merged by the agent (`merge-pr.sh` — fourth
categorical refusal; `accept_pr` — stop before review).

## 4. Mechanics Contract

### 4.1. Forge facts

Two GraphQL requests (following `remote_branch_head_fact`: positive absence
distinguishable from unavailability, which REST-404 doesn't provide):

- **version**: `repository(owner,name){ ref(qualifiedName){ target { ...
  history(first:1, path:$path){ nodes { oid } } } } }` → `FOUND(sha)`;
  `repository` exists, `ref: null` — `ABSENT` (no branch); empty history
  (file never existed) — `ABSENT`; other — `UNAVAILABLE`;
- **content**: `repository{ object(oid:$sha){ ... on Commit { file(path:$path){
  object { ... on Blob { text isBinary isTruncated } } } } } }` → `FOUND(text)`;
  `object: null` — commit doesn't exist (`ABSENT` about version); `file: null` —
  path doesn't exist in this commit (`ABSENT` about file); `text: null`,
  `isBinary` or `isTruncated` — `UNAVAILABLE` (couldn't read, not "absent").
  Form `object(expression:"<sha>:<path>")` is not used: it returns `null` for
  both a nonexistent commit and an absent path, merging two cases.

`Ops` gets `policy_version_fact(repo, ref, path) -> Fact[str]` and
`repo_file_fact(repo, sha, path) -> Fact[str]`. `show_repo_file_bytes`
(REST, `None` on any failure) is not used for policy: it collapses
absence and unavailability into one. `remote_branch_head_fact` is not
reused directly because we need not the branch HEAD but the last commit by
path (S5); form and outcome boundaries are the same.

### 4.2. Policy snapshot

```
PolicySnapshot(repo, ref, path, sha, accounts: frozenset[str], fingerprint)
```

`policy_snapshot(ops, *, pinned_sha: str | None) -> Fact[PolicySnapshot]`:

| Step | Outcome |
|---|---|
| `AUTHORIZED_APPROVER_ACCOUNTS` set in environment | `FORBIDDEN(kind=env)` — S7, before accessing forge |
| coordinates (`source.env`) unreadable | `FORBIDDEN(kind=source)` — devtools configuration, not forge |
| version `UNAVAILABLE` | `UNAVAILABLE` |
| version `ABSENT` (no branch / file never existed; deletion commit `history(path:)` includes — then version exists, absence caught by content step) | `FORBIDDEN(kind=absent)` — established fact about source |
| `pinned_sha` given and version ≠ `pinned_sha` | `FORBIDDEN(kind=superseded, pinned, current)` |
| content `UNAVAILABLE` | `UNAVAILABLE` |
| content `ABSENT` with known SHA | `FORBIDDEN(kind=absent)` |
| `read_key` refuses (no key, duplicate, empty) **or value after parsing contains no logins** (`= , ,` passes `read_key` but gives empty set) | `FORBIDDEN(kind=empty, detail)` — "no one can sign"; `FOUND` with empty `accounts` impossible by construction |
| everything read | `FOUND(snapshot)` |

`kind` — machine distinguisher by which phases decide to preserve or
terminate the request (§4.4). No message mentions the merger's account.

### 4.3. Phase 1 — proposal

`_propose` reads the snapshot **before** the first record, and the path
depends on whether a new request is being created or the node is joining a
live one (`live_request_for_step` + `_still_accumulating`):

- **new request**: `policy_snapshot(ops, pinned_sha=None)`;
  `UNAVAILABLE` → `_unresolved`; any `FORBIDDEN` → `RuntimeError` with reason,
  nothing created; `FOUND` → `start_request(..., policy=…)` writes
  `policy: {repo, ref, path, sha, fingerprint}` by the same write-ahead;
- **joining** (`extend_request`): `policy_snapshot(ops,
  pinned_sha=op["policy"]["sha"])` — node joins only under the request's pin;
  `superseded` → refusal **without records** with text: "request K pinned to X,
  current is Y; complete or await termination of K, then new candidate"; request
  without `policy` (old format, §4.6) — same refusal; `FOUND` — fingerprint of
  the read pinned version is verified against `op["policy"]["fingerprint"]` (same
  check "read something different" as at phase 2), mismatch — refusal without
  records.

No-op and pin debt branches stay above the read (as in #332).

### 4.4. Phase 2 — establishing the merge fact

`_reconcile_candidate` after `merge_event` and before `authorized_signature`
reads `policy_snapshot(ops, pinned_sha=op["policy"]["sha"])`:

| Outcome | Action |
|---|---|
| `UNAVAILABLE` | `_unresolved` — request alive, nothing recorded |
| `FORBIDDEN(env)` | `RuntimeError` S7, request alive (phases 1 and 2 — different processes, lesson #338) |
| `FORBIDDEN(source)` | `RuntimeError` "source configuration unreadable", request alive — tool issue, not work |
| `FORBIDDEN(superseded)` | **`invalidate_request`** with reason `policy_changed: pinned X, current Y` (S6) and `RuntimeError` naming the transition: new candidate over same nodes with new version and re-authorization |
| `FORBIDDEN(absent)` / `FORBIDDEN(empty)` for pinned SHA | impossible for version read by phase 1 (SHA immutable); if it happened — `RuntimeError` with reason, request alive: this is substitution or read path failure, not a version fact |
| `FOUND` | check `snapshot.fingerprint == op["policy"]["fingerprint"]`; mismatch with same SHA — `RuntimeError` "read something different from what was pinned", request alive; matched — `authorized_signature(merged, snapshot)` |

`authorized_signature(event, snapshot)` — `FOUND(Authorization)` when login
is in `snapshot.accounts`, `FORBIDDEN` otherwise (as today, `invalidated`);
`UNAVAILABLE` branch with empty list (#338) goes away: empty list in
pinned version is not reachable (phase 1 refused it).

`Authorization.source` =
`github:andrei-shtanakov/approval-policy@<sha>:policy/approvers.env`;
`Authorization.policy` — snapshot fingerprint. Phase 3 is unchanged.

Operator messages (`_candidate_body`, texts in `_propose`,
`_reconcile_candidate`, `ApprovalOutcome`) name
`approval-policy@<sha>` instead of variable; candidate-PR body carries
string `policy: andrei-shtanakov/approval-policy@<sha>` — `human-merge.sh`
uses it to verify the version **before** merge (§4.5), so a policy change
doesn't burn a human act.

### 4.5. `human-merge.sh`

Script is authority-root. Verifies login against `policy/approvers.env`
from the policy repository, read via `gh api graphql` under the default profile
by SHA from the PR body (`policy: <repo>@<sha>`); before merge the script reads
the current version (S5) and refuses with code 3 if it ≠ pin: "policy changed
after candidate — merge won't create a signature; new candidate". Set
`AUTHORIZED_APPROVER_ACCOUNTS` — refusal S7 (code 3) before everything. Body
without `policy:` line — code 2: this is PR state (old-format candidate), not
actor authorization.

### 4.6. Old-format requests

A request without `policy` field at phase 2 — `invalidated` with reason "request
didn't pin policy version" and transition "new candidate": treating it as pinned
to the current version would re-authorize by the configuration at the time of
replay. No live requests of this format exist on 2026-09-22.

### 4.7. What no longer exists

`approver_allowlist()` and reading the variable from environment are deleted;
the constant name remains for the S7 refusal and the `approvers.env` key.
No local or vendored policy copy in devtools.

### 4.8. Ledger

```
"policy": {"repo": "...", "ref": "main", "path": "policy/approvers.env",
           "sha": "<40 hex>", "fingerprint": "v1:<sha1>"}
"authorization": {"login": "...", "policy": "v1:<sha1>",
                  "source": "github:<repo>@<sha>:policy/approvers.env"}
```

## 5. Changes by Module

| File | Change |
|---|---|
| `contracts/approval-policy-source/v1/source.env` (new), `contracts/authority-root/v1/paths.env` | source coordinates; prefix under authority-root; `test_every_harness_input_is_authority_root_but_the_kit` |
| `governance/ops.py` | `policy_version_fact`, `repo_file_fact` (GraphQL, §4.1) in protocol and `RealOps`; fakes in tests |
| `governance/approval_facts.py` | `PolicySnapshot`, `policy_snapshot`, `authorized_signature(event, snapshot)`, `policy_fingerprint(accounts)`; remove `approver_allowlist`; read coordinates via `ssot_env` |
| `governance/approval_ledger.py` | `start_request(..., policy)`; `extend_request` unchanged in form, but called only under pin (§4.3) |
| `governance/approve_node.py` | phase 1 (new/join), phase 2 (§4.4), §4.6; message texts and `_candidate_body` |
| `human-merge.sh`, `ssot_env.sh` (new, shared with `merge-pr.sh`), `tests/test_human_merge.py` | §4.5; stand already substitutes `gh` with stub in PATH — only env removed, stub gets GraphQL policy responses |
| `tests/test_governance_approve_node.py` | `world` fixture without `setenv`; `Forge` gets fake policy source (version, content, `mute` for `UNAVAILABLE`, content substitution for "read something different"); tests 2433–2510 rewritten under §4 |
| `tests/test_governance_approval_facts.py`, `tests/test_governance_approval_ledger.py` | `source`/env literals → snapshot |
| `docs/superpowers/specs/2026-09-09-tasks-supersede-contract-design.md` | outcome table: rows about empty default, policy change; rows 2069 and 2130–2131 ("retry classifies by allowlist current at retry time") → "by pinned version" |
| `docs/superpowers/specs/2026-09-15-need-stage-design.md` | D6 mentions env — footnote to this spec |
| `CLAUDE.md`, `README.md` | merge section: source is repository; defense-in-depth caveat refined to "as much as authority-root" |
| `TODO.md` | item closed by pair PR; **PR merged by human** — `human-merge.sh` and `contracts/authority-root/` in diff |

## 6. Tests (red without fix)

- phase 1 no network — `_unresolved`, request not created; with set variable —
  refusal before accessing `ops`; with unreadable `source.env` —
  refusal naming the file;
- phase 1 writes `policy.sha` = version read in that same call; README edit
  in policy repository doesn't change version (S5);
- joining under a foreign pin with changed version — refusal without records;
- phase 2 with version change — `invalidated` with both versions; new
  candidate created and completed under new pin;
- phase 2 with same SHA and matching fingerprint — merge of account from list
  completes request, `authorization.source` contains `@<sha>:`;
- phase 2 with substituted content under same SHA — refusal, request alive;
- phase 2 with set variable — refusal S7, request alive;
- request without `policy` — `invalidated` §4.6;
- empty/broken `approvers.env` in current version — phase 1 refuses before
  candidate, text names the key and repository, not the account;
- `human-merge.sh`: login not in list — code 3; version changed — code 3
  before merge; body without `policy:` — code 2; set variable — code 3;
- AST guard: `os.environ.get(APPROVER_ALLOWLIST_ENV` in `governance/` — only
  in the S7 check;
- authority-root: `contracts/approval-policy-source/` in the list (separate
  prefix presence test);
- `approvers.env` with value `, ,` — `FORBIDDEN(empty)`, not `FOUND`.

## 7. Out of Scope

- Automation of policy repository bootstrap.
- Moving other policies (steward actor-policy, `merge_policy`) to the same
  repository.
- Snapshot cache between calls: two reads per request.

## 8. Rollout Order

1. Pair PR (spec + plan) — devtools#341, prose, agent merge after
   scope-attestation.
2. Policy repository bootstrap — separate owner authorization
   (Task 1 of plan).
3. Code PR per plan — merged by human (`human-merge.sh` and authority-root in diff).
4. **No later than** code merge — vault rule update (prograph-vault#147 expanded):
   command `AUTHORIZED_APPROVER_ACCOUNTS=… make human-merge` after S7 is a
   command to refuse; rule names the repository and `make human-merge` without
   the variable.

## 9. Open Questions

None. D3 clarification signed 2026-09-22; S1–S9 — spec decisions, reviewed
together with it in PR #341.
