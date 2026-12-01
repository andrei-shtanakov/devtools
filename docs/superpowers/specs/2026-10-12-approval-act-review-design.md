---
title: Approval act via human approve (approval-act-review) — design
status: approved
rev: 18
date: 2026-11-01
owner: andrei-shtanakov
canonical_path: devtools/docs/superpowers/specs/2026-10-12-approval-act-review-design.md
branch: spec/approval-act-review
---

# Approval act via human approve

> **Canonical instance** (moved after signing rev 14). History of work up to convergence —
> working cowork catalog `_cowork_output/2026-10-12-approval-act-review/` (dev-only, not present in clones).
> Comparison of current mechanics against the code — `current-state.md` nearby; basis — report
> `_cowork_output/2026-10-12-df-roles-probe/report.md`. Review rounds — `review-rN.md`.
>
> **rev 2** (per `review-r1.md`, 8 findings): moment of decision fixation — forge fact (§8, R1-1);
> read consistency (§5.5, R1-2); approval envelope outside protected files (§9.1, R1-3,
> **requires owner decision**); pin of both policies (§6, R1-4); re-confirmation does not revive
> a live request (§6, R1-5); old `merge` requests executable until drained (§10, R1-6);
> self-hash projections by version (§7, R1-7); partial GraphQL response (§5.5, R1-8).
>
> **rev 3** (per `review-r2.md`: R1-4/5/7/8 closed; R1-1/2/3/6 partially; new R2-1…4):
> restoring review state at time T via prior state of dismissed review (§5.3, R1-1);
> order "delivery first, then review passes" (§5.5, R1-2); node request manifest inside
> the approved commit (§2, §7, R2-1); two separate hash invariants (D2, R2-3); D3(a) requires
> `human` classification (R2-4); envelope requirements (§9.1, R1-3); D7 inclusion order (§10,
> R1-6). **Temporal semantics of policies (R2-2) — third finding of class "decision time": per rule
> decomposed as a combination table in §8.1, mechanism choice — Q6 to owner.**
>
> **rev 4** (owner decisions 12.10, §13): Q1 audit without retroactive cancellation, stopping —
> a separate explicit action; Q2 discovery — pinned dependency on steward; Q3
> `AUTHORIZED_MERGER_ACCOUNTS`; Q4 one approve; Q5 envelope outside protected paths, mode — only
> from manifest, no fallback to frontmatter; **Q6 — policy activation history only from forge facts
> (merge PR into anchored branch), committer date not used** (§6.1). Rev 4 proposal for review:
> actor policy moves to the same trusted source as the approver policy — one activation rule
> and one pin (§6).
>
> **rev 5** (owner decisions on rev 4 proposals + `review-r3.md`: 9 closed, 3 partially,
> 5 new R4-1…5): pin = one commit SHA of the full policy set, local copies are not fallback (§6);
> `ACT_MODE` — source of permitted mode, unified mode admission before reader selection for both
> paths, transition rules without rollback (§10, R4-4); unified migration barrier (§10, R1-6);
> current node generation — by delivery order on base branch (§9.1, R1-3); rebase-merge prohibited
> in policy source, activation order — by first-parent (§6.1, R4-2, R4-5). **Trust model for
> policy source history (R4-1, R4-3) — Q7 to owner**; §6.1 text written per recommended model and
> marked.
>
> **rev 6** (Q7 decision — variant (a) with owner clarifications): trusted premises and
> verifiable facts separated (§6.1); guarantee formulation; perimeter covers all write paths,
> set of verified identities not taken from the verified policy; inaccessible setting ≠ absence
> of rights (`bypass_actors`); separate install/read checks; perimeter loss requires human trust
> restoration (§6.2–6.3).
>
> **rev 7** (per `review-r4.md`: 15 closed, 2 partially, NEW-1…5): durable perimeter registry
> and recovery protocol (§6.3, NEW-1); legacy era before product mode introduction (§10, NEW-2);
> head of merged PR — from `head.sha`/`headRefOid`, not from merge event (§5.4, NEW-3, verified
> on stand); **mode — by product** within unified policy set, draining area = mode area (§6, §10,
> NEW-4, Q8); unified `activation_commit` pin scheme (NEW-5); indirect merge detection limit (§6.1,
> remaining R4-1).
>
> **rev 8** (per `review-r5.md`: 21/22 closed, remaining — recovery protocol): incident signals
> checked before each decision, matched by `incident_id` (§6.3, R5-1); applying recovery record
> to history — new anchor and quarantine of unconfirmed interval (§6.4, R5-2); consequence of
> unified pin for live requests of other products explicitly named (§6, Q9).
>
> **rev 9** (per `review-r6.md`: 21/24 closed; R6-1…3 — third consecutive round in perimeter
> recovery mechanism, R6-4 — Q9 scope). **Mechanism replaced, not patched:** instead of
> signal-issues, `incident_id` and quarantine inside one history — **trust epoch log**,
> ordered by list position and written only by humans (§6.3–6.4). Issue no longer part of
> protocol (agent can remove label — R6-1); order — position in log, not issue number (R6-3);
> anchor — each epoch has its own, requirement "old bootstrap in chain" removed (R6-2). Q9
> narrowed to new contract requests (R6-4).
>
> **rev 10** (per `review-r7.md`: 26/28 closed; R7-1, R7-2 — inside epoch log): epoch has
> both boundaries — closed one verified in its own `anchor…last_confirmed` range with
> `valid_until`, open one — `anchor…HEAD`; boundary case table (§6.4); the only permitted
> log mutation — atomic closing of the last epoch (§6.3).
>
> **rev 11** (per `review-r8.md`: 29/30 closed; R8-1 — same-second timestamps for reviews,
> third form of "equal timestamps" class): **one common temporal ambiguity rule** for all T
> comparisons (§8.2) instead of separate caveats; `PENDING` without `submitted_at` excluded
> before comparison (§5.2–5.3, R8-2).
>
> **rev 12** (per `review-r9.md`: 30/32 closed; R9-1 — private same-second caveats remained
> unconditional): §8.2 — **the sole normative algorithm**; all specific locations and acceptance
> reference it with condition "if outcomes differ"; positive vectors added (insignificant dismissal,
> first `merge` record in delivery second).
>
> **rev 13** (per `review-r10.md`: 32/33 closed; R10-1 — joint enumeration of same-timestamp
> events): §8.2 enumerates **all admissible orderings of the full group** of events with
> timestamp T, not each event separately; R9 remainder — e3, e6, №20, №42 reduced to condition
> "if outcomes differ".
>
> **rev 14 — SIGNED by owner 12.10** (rev 13 converged in `review-r11.md`: 34/34 closed,
> 0 new). Q8 and Q9 confirmed with clarifications (§6, §10, §13); requirement for policy change
> preview passed to spec B (§12). "Converged" — design consistency, not implementation readiness;
> live acceptance M3 is mandatory before enabling the new path by default.
>
> **rev 15** (owner decisions 13.10 upon plan signing; edit per owner directive, not new design):
> `allow_rebase_merge` at runtime — four states (§6.2 b); rebase-merge detection limit —
> single-commit indistinguishable from squash, prohibition remains part of human perimeter (§6.1
> p. 2, §8 №11, §11.1 №28); destructive acceptance scenarios — only on stand, with evidence
> acceptance conditions (§11.1); plan execution — subagent-driven only (§13).
>
> **rev 16** (spec B design, owner decisions 13.10; draft before pair A rev 16 + B rev 1
> convergence): **trust root — separate install repo `df-trust`** (`source.env`, `epochs.yaml`)
> instead of devtools files; protected local binding (host, `repository_id`, branch) and reading
> by fixed SHA snapshot (§6.1 p. 1, §6.3); in v1 **both trust sources are public**, content
> read without credentials, private sources not supported (App-reader proposed in draft cancelled);
> self-report — by each process for credentials it holds (§6.2); violations — perimeter event log
> in protected install storage (§6.3); `modes.yaml` stays in `approval-policy` (unified pin);
> migration (§6.5); link to spec B (§9.4).
>
> **rev 16 — SIGNED by owner 13.10** together with spec B rev 7 (pair converged in round r7
> of working directory `_cowork_output/2026-10-13-df-installer/`).
>
> **rev 17** (16.10, editorial, together with spec B rev 8): public installer command —
> `darkfactory` (name `df` conflicts with standard OS command). Internal names `df`,
> paths `/opt/df`, `/etc/df` and schema identifiers unchanged. No semantic changes.
>
> **rev 18** (01.11, owner decision C-1 — "C-1 — yes, read-only token for history"; occasion —
> anonymous quota 60 requests/h vs reading history of both sources before each decision):
> reading history and content of trust sources may go through a **dedicated read-only
> token**, named by the protected install binding; token is a held credential and
> covered by self-report; configured but broken token → `unavailable`, no fallback to anonymous
> reading; no key in binding — anonymous reading, as in rev 16 (§6.2, §9.4, §13).
> Trust sources still public only; rev 16 formulations above — history.
> Owner decision C-2 ("C-2 — yes, add in rev 18"): the policy source branch anchored in
> `df-trust/source.env` must be the default branch of `approval-policy`, otherwise `unavailable`
> (steward M0 constraint O11; §6.1 p. 1, §13).

## 0. Essence and explicit architecture change

Today the human act on two paths — brief approval and bundle node approval (§I12) —
is **merge PR by human account**; proof — `mergedBy`. The spec changes the act to
**human approve-review on a specific head SHA and specific request**; merge only **delivers**
the approved content and can be performed by an agent (GitHub App).

This is an **architecture change**, not a field replacement:

1. **A common fact reader appears.** Today all three paths (devtools node, devtools brief,
   discovery approve) read `mergedBy`/`mergeCommit` from GitHub each with their own code, and
   `approval-facts/v2` steward is consumed only by steward itself. After the spec, reading and
   normalizing **review** and **delivery** facts is performed by one implementation owned by
   steward; devtools and discovery call it.
2. **steward becomes owner of the common GitHub read implementation** within this migration.
3. **Act is separated from delivery.** "Who merged" remains for audit and merge rights verification,
   but is no longer a signature.
4. **Node approval envelope moves out of protected files** (§9.1, proposal) — otherwise
   automatic finalization is impossible under CODEOWNERS protection.

## 1. Basis

Spike 12.10 on stand `andrei-shtanakov/df-roles-probe` (personal account):

- GitHub App approve is counted by ruleset as required review; App merges;
  `merged_by` = `<slug>[bot]` (REST) / `Bot` (GraphQL); author cannot approve their own PR;
- in the verified configuration agent denial on the human path was achieved via
  `require_code_owner_review` + CODEOWNERS on human-path files; CODEOWNERS must
  own `/.github/`;
- after human approve the App merged the human-path PR — on personal account GitHub does not
  restrict who clicks merge. With "human approve" act this is a normal scenario.

## 2. Terms

| Term | Meaning |
|---|---|
| **Request** | An approval request **recorded inside the approved commit**: for brief — `approval-request.yaml` in brief-PR; for nodes — manifest `workstreams/<ws-id>/approvals/requests/<request-id>.yaml` in candidate-PR. Fixes act mode, request identifier, nodes, content hashes, upstream pins and pins of both policies (§6). Read **from head SHA** approved by human; entry in `run.json`, PR body and envelope — mirrors only, discrepancy with manifest → rejection |
| **Act** | Valid human approve-review from `human_approvers` on request head SHA |
| **Delivery** | PR merge, upon which approved bytes ended up in a merge commit reachable from base |
| **Fixation moment** | `merged_at` of delivery — forge fact (§8) |
| **Facts** | Established GitHub observations, normalized by common reader; contain no decisions |
| **Decision** | Consumer conclusion from facts + request + policies |
| **Live request** | Request without a fixed decision |
| **Historical proof** | Fixed decision verifiable retroactively |

## 3. Decisions

**D1. Act = human approve on request head SHA.** At fixation moment (§8) valid only if:
(a) login has **effective** review (§5.3) in state `APPROVED`;
(b) its `commit_id` = request head SHA = PR head at merge time; (c) before fixation moment it was
not dismissed (§5.4, `review_dismissed` events); (d) login ∈ `human_approvers` by approver policy
pin (§6); (e) steward classifies login as `human` by actor policy pin (§6) and `type_hint` ≠
`Bot` — a bot cannot be an approver under any list.
PR status `reviewDecision: APPROVED` is insufficient.

**D2. Pipeline continuation = valid act + delivery.** Approve on unmerged PR does not advance
run (`waiting_delivery`). Delivery: PR is merged, merge commit is reachable from base, and
**two separate invariants** hold for each approved path (squash-safe):
- **I-bytes:** `git_blob(merge_commit, path) = git_blob(head, path)` — exactly approved bytes
  delivered;
- **I-content:** `self_hash_v(head, path) = request.content_hash[path]`, where `self_hash_v` —
  act version projection (§7; node — `node_approval.self_hash`, brief — `sha256:` projection
  `discovery/approval.py`) — approved bytes match the request.
Substituting one invariant for the other is prohibited: `self_hash` cuts out the envelope and
does not prove byte immutability, while git blob SHA does not equal request hash.

**D3. Merger — separate permission check.** Delivery counted only if merger is —
(a) login from `human_approvers` **and** `actor_class = human` by actor policy pin **and**
`type_hint ≠ Bot`; or (b) actor with `actor_class = agent` **and** in `merger` role allowlist (§6).
Actor with `actor_class = agent` passes **only** via (b), even if erroneously added to
`human_approvers`. Classification and permission — separate checks. Otherwise delivery not counted,
run halts, reason in evidence.

**D4. Common read implementation — in steward; decisions — with consumers.** steward library
returns facts (§5). Node request binding, permissions, ledger, candidate, envelope — devtools;
brief request binding, permissions, brief stamp — discovery. GitHub reading performed **in
consumer process**; evidence file — result record, never source of authority: any decision
(including historical) is re-established from forge facts (§8).

**D5. Policy pins unified across all paths**, with staleness rule (§6). Eliminates current
divergence: devtools checks against pinned version (`brief_provenance.py:190`), discovery — against
current (`discovery/cli.py:466`).

**D6. The full evidence set is versioned** (§7). Mode selected explicitly by marker; new code
does not guess version and does not turn merge into approve.

**D7. Product repo requirements** (delivered by installer, spec B; mandatory for acceptance A):
ruleset on default branch with `dismiss_stale_reviews_on_push: true`,
`require_last_push_approval: true`, `require_code_owner_review: true`; CODEOWNERS assigns
as owners of human-path files **only** logins from `human_approvers` and owns `/.github/`.
This is the first line of defense; request meaning and bytes are checked by devtools/discovery.
"Last push approval" does not itself reset old approves — D1(b) verifies `commit_id` independently.

## 4. Ownership

| Part | Owner | Responsibility |
|---|---|---|
| Facts contract, GitHub-reader, review and delivery normalization, fixtures and collection vectors | **steward** | v3 schema, library, contract tests; steward release gate migrates in the same change |
| Node request binding, permissions, ledger, candidate, envelope | **devtools** | §I12, waves, `approve_node`, `node_approval`, `approval_ledger` |
| Brief request binding, permissions, brief stamp | **discovery** | `discovery approve` |
| Cross-cutting spec, migration, coordination, acceptance | **devtools** | this document |

**Library delivery (Q2).** devtools — existing pinned git dependency on steward.
discovery — **same kind of pinned git dependency** on steward (transitively adds `typer`,
`jsonschema` — accepted by owner). Vendored copy not used unless a specific obstacle is shown.
GitHub transport injected as parameter (for §5.6 vectors). Second independent review logic
implementation is not permitted.

## 5. Facts contract `approval-facts/v3`

### 5.1. Version

Directory `steward/contracts/approval-facts/v3/`; `v2/` frozen (steward rule). Two records —
`review` and `delivery`. v2 merge fields (`identity`, `type_hint`, `actor_class`) move to
`delivery.merged_by`.

### 5.2. `review` record

| Field | Meaning |
|---|---|
| `repository`, `pr`, `observed_at` | address and time |
| `head_sha`, `base_ref`, `pr_state` | head, base, state |
| `reviews[]` | all reviews: `review_id`, `login`, `type_hint`, `state`, `commit_id`, `submitted_at`. For `PENDING` `submitted_at` is normally absent/`null` (GitHub); for submitted reviews it is mandatory |
| `dismissals[]` | dismissal events from timeline: `review_id`, `actor`, `created_at`, **`previous_state`** (review state before dismissal; GraphQL `ReviewDismissedEvent.previousReviewState`) |
| `effective[]` | §5.3 normalization by login |
| `complete` | `true` only when §5.5 protocol fulfilled |

### 5.3. Effective review normalization (fact, not decision)

Normalization computed **at moment T** in two steps.

0. **Discard unsubmitted.** Reviews in state `PENDING` (without `submitted_at`) are excluded
   **before** any comparisons with T. Submitted review without `submitted_at` → `unavailable`.
1. **Restore each review state at T.** Comparisons with T — per rule §8.2 (equal timestamps
   with second precision do not order events). Review with `submitted_at > T` discarded.
   For the rest: if there is a dismissal with `created_at < T` — state `DISMISSED`;
   if dismissal `> T` — state `previous_state` from dismissal event (GitHub after dismissal
   returns `state = DISMISSED`, original taken only from event); otherwise — review `state`.
   Dismissal without `previous_state` or review in `DISMISSED` without dismissal event → `unavailable`.
2. **Select effective.** For login: last by `submitted_at` (on tie — by `review_id`) review
   whose restored state ∈ {`APPROVED`, `CHANGES_REQUESTED`, `DISMISSED`}. `COMMENTED`, `PENDING`
   do not change effective state. Last dismissed review makes effective `DISMISSED` — earlier
   `APPROVED` is **not** restored.

Mandatory counter-examples in §5.6: `APPROVED → CHANGES_REQUESTED → dismiss second` ⇒ effective
`DISMISSED`, not `APPROVED`; `APPROVED` dismissed after T ⇒ at T effective `APPROVED`;
`APPROVED` + `PENDING` without `submitted_at` ⇒ effective `APPROVED`; dismissal or approve
with timestamp equal to T ⇒ per §8.2.

### 5.4. `delivery` record

| Field | Meaning |
|---|---|
| `merged`, `merge_commit`, `merged_at` | merge fact |
| `merged_by` | `{identity, type_hint, actor_class}` (classification per actor policy pin) |
| `head_at_merge` | head of merged PR: REST `pulls/{n}.head.sha` = GraphQL `PullRequest.headRefOid` (must match; read in both passes). **Not** from merge event: `MergedEvent.commit` = `merge_commit` (for squash — squash result). Verified on stand: PR #1, #4 |
| `in_base` | merge commit is reachable from base |
| `paths[]` | path → blob in merge commit and blob at given head SHA |
| `complete` | all reads performed per §5.5 |

### 5.5. Read protocol and failures

**Final decision** read in fixed order:
(1) **delivery**: is PR merged, `merge_commit`, `merged_at`, `head_at_merge` — if not merged,
result is `waiting_delivery`, and **no preliminary review result is reused for admission**; (2)
first full pass: all review pages and all timeline event pages (`reviewed`, `review_dismissed`,
`merged`); (3) second full pass of the same and re-read of delivery. `complete = true` only if
two passes produced **identical** sets (`review_id`, `state`, `commit_id`, dismissal events with
`previous_state`) and delivery unchanged. Otherwise `unavailable: unstable`. Decision computed
at slice `T = merged_at` (§8), so post-merge review changes do not affect it, while pre-merge
changes must be visible in both passes — after delivery reviews before `T` are already immutable
(except dismissal events with `created_at > T`, which the slice discards).

`unavailable` with reason (never "empty list"): incomplete pagination; HTTP 401/403/404/5xx;
timeout; **GraphQL response with `errors` at any HTTP status**, including `200` with partial
`data`; missing required fields; unknown `state` value; missing `commit_id`;
bot login form inconsistency (`<slug>[bot]`/`<slug>`) after actor policy normalization. Consumer
treats `unavailable` as advancement failure (fail-closed).
Requirement preserves current steward producer guarantee (`approvalfacts/producer.py:78,103`).

### 5.6. Common checks (steward, mandatory)

**Collection** vectors with substituted transport, not just schema: incomplete pagination; access
error; head change during read; **review dismissal and new `CHANGES_REQUESTED` between pages with
unchanged head**; **dismissal after second pass but before delivery** (decision must not rely on
pre-merge reads); `200 + partial data + errors` with visible `APPROVED`;
T restoration (both counter-examples §5.3); dismissal without `previous_state`; multiple reviews
from same login (`APPROVED→CHANGES_REQUESTED`, `CHANGES_REQUESTED→APPROVED`,
`APPROVED(old)→APPROVED(new)`, `APPROVED→COMMENTED`); dismissal before and after `merged_at`;
two bot login forms; squash and merge-commit for `paths[]`. Vectors vendored by consumers and run
in their CI.

## 6. Policies: source, pin and staleness

**One trusted source for both policies** (rev 4 proposal). Today approver policy lives in
`approval-policy` repo (`policy/approvers.env`), and actor policy — in vendored devtools copy
(`contracts/steward-actor-policy/v1`, `policy_sources.py:33`) and in
`steward/profiles/approval-policy.yaml`. For the approval act only the version in the trusted
source becomes normative:

| File in `approval-policy` | What it provides |
|---|---|
| `policy/approvers.env` | `AUTHORIZED_APPROVER_ACCOUNTS` (= `human_approvers`), `AUTHORIZED_MERGER_ACCOUNTS` (Q3) |
| `policy/modes.yaml` | `ACT_MODE` **by product**: `<owner>/<repo>: merge \| review` (§10, Q8). Product without entry — mode undefined |
| `policy/actors.yaml` | `human_identities`, `agent_identities` for `classify_actor` (`steward/gatecheck/approval.py:96`) |

**Local copies do not participate in the act.** Actor policy copies in devtools
(`contracts/steward-actor-policy/v1`) and steward (`profiles/approval-policy.yaml`) are retained
**only for the steward release gate** (`gate-check --stage release`) — this is a separate scope.
Approval act verification never reads them under any conditions, including as fallback when source
is unavailable (unavailability = `unavailable`). Updating the local installation activates nothing
(§6.1). Loader rejects intersection `human_identities ∩ agent_identities` (currently not
prohibited). Overlap with `AUTHORIZED_MERGER_ACCOUNTS` verified separately from classification (D3).

**Consequence of unified pin (Q9).** Any policy set activation — including changing `ACT_MODE`
of another product or editing the approver list — changes the active activation, and **all live
requests of the new contract** (`review/v1`, pin `activation_commit`) from all products of that
source receive `policy_changed` (new request and approve required). No per-product isolation in
v1: this is a conscious cost of the atomic pin. **Legacy requests** (without marker) retain the
old staleness rule — version changes only when `approvers.env` changes (`discovery/policy.py:108`,
`devtools/governance/approval_facts.py:309`), so changing another product's `ACT_MODE` does not
affect them; they still comply with the transition barrier of their **own** product (§10 barrier).
Completed lawful acts (deliveries admitted on their own T) are not retroactively cancelled (Q1).

Consequence explicitly accepted by owner: adding a product or switching its mode may require
new requests and human approves in **other** products. Policy change tool (spec B) must before
activation show this effect — list of affected live requests; if the list is incomplete
(unreachable product, partial read), this is shown as incomplete, not as absence of consequences.

Request fixes **one pin** — unified scheme across all carriers (node manifest,
`approval-request.yaml` v2, `run.json`, envelope, evidence):
`policy{repo, branch, activation_commit, files_sha256}`, where `activation_commit` — activation
`merge_commit` §6.1 (a neutral branch commit is not an activation and cannot be a pin).
Approvers, mergers, actor classification and `ACT_MODE` read **from this one commit**;
branch is not re-resolved between reads; reading any policy file from a different commit
(version mixing) → rejection. `files_sha256` — integrity check of the read set only,
not version identity. References to "pins of both policies" in prior revisions mean this single pin.

**Live request.** At each check the pin must match the current activation; otherwise
`invalidated: policy_changed` (existing devtools rule `approve_node.py:1890-1903`
extended to discovery and to actor policy). Continuation — **only via new request and
new approve** (`--repropose`). Comment `policy-reconfirm` does **not** revive a live request:
it remains a separate mechanism for admitting already-approved upstream while preserving P/W/C
distinction (`brief_provenance.py:250,285`).

**Historical proof.** Request pin must match the activation **in effect at merge time** (§6.1);
current activation does not affect the verdict. Otherwise the historical rule would bypass
policy change before delivery (§8.1, rows 4–5).

### 6.1. Activation history (Q6; trust model — Q7)

Commit time (`committer date`, `author date`) **is not used**: this is the commit creation time,
not the time the version appeared in the trusted branch, and it is set arbitrarily (`GIT_COMMITTER_DATE`).

**Trust model — human perimeter (Q7, resolved).**

> **v1 Guarantee.** With continuous preservation of the human perimeter since bootstrap, an agent
> cannot independently change the policy or its history. The reader verifies available facts and
> history structure, but **does not prove** absence of prior credential compromise or hidden admin
> rollback.

| | Content | Who ensures |
|---|---|---|
| **Trusted premises** (not verified at runtime) | perimeter continuously preserved since bootstrap (current rights snapshot does not prove agent was not given write access yesterday); agent has no human credentials, deploy keys or other write automation to source; admin did not covertly change protection | policy owner; at install — human check (§6.2) |
| **Verifiable facts** (each read) | history form (p. 2–5 below); self-report of rights for each credential the process holds (§6.2 b); available source settings | steward library + consumer; violation or mandatory read failure → `unavailable` |

Reader verifies **form** of history (each first-parent link — `merge_commit` of a merged PR;
direct push and multi-commit rebase-merge give links without PR; absence of rebase-merge not
proved by form — p. 2),
but does not detect history rewrite by someone with admin rights (force-push to ancestor with
preserved bootstrap is indistinguishable from honest history — R4-3). Such a rollback
**is prevented by the active ruleset in absence of suitable bypass**; reader does not guarantee
detecting covert administrative protection change.

1. **Trust root — install repo `df-trust`** (rev 16). It contains `source.env` (`repo`, `branch`
   of policy source, `bootstrap_activation`, `POLICY_ADMINS`) and `epochs.yaml` log (§6.3).
   Bootstrap is anchored by human at install and establishes initial trust outside the verifiable
   policy (new policy does not legitimize its own appearance).
   - **Binding** to `df-trust` — protected local install configuration (spec B §3.7,
     `trust.toml`, root owner): GitHub host, numeric `repository_id`, branch; v1 transport —
     public only (both trust repos are public; private — unsupported profile).
     Reader does not trust arbitrary `origin` of working checkout and **does not follow** default
     branch changes; agent cannot override binding via CLI, env or product configuration.
     Root change — separate human operation with full new check (§6.2 a).
   - **Reading by snapshot.** Reader gets trusted `df-trust` branch, fixes its SHA and reads
     `source.env` and all versions of `epochs.yaml` (file history by first-parent of that branch)
     from this snapshot; performs log transition check (§6.3) relative to it. Trust root SHA is
     recorded in decision evidence **separately** from policy set pin (`activation_commit`).
     Required data unavailability → `unavailable`; **no fallback read from devtools or working tree**.
   - **Policy source branch = default branch** (rev 18, owner decision C-2; steward M0 constraint O11).
     The `approval-policy` branch anchored by human (`APPROVAL_POLICY_BRANCH` in `df-trust/source.env`)
     must be the default branch of the `approval-policy` repo; otherwise — `unavailable` (not a
     perimeter violation and not another branch). Changing the source default branch therefore
     stops decisions until human updates the anchoring (by activating `source.env` in `df-trust`).
     This rule applies only to `approval-policy`; `df-trust` is still read by binding branch and
     does not follow default branch.
   - **`df-trust` — separate perimeter** (§6.2): neither machine user, nor product App, nor
     publisher App have write access or bypass there. Policy source damage does not give rights
     to rewrite the recovery log. Prohibition of covert human rollback remains a trusted premise
     of the human perimeter — the new repo does not eliminate this problem.
2. **Activation = PR merge into trusted branch**, changing policy files, by **merge-commit or
   squash** method. Rebase-merge in policy source **prohibited** (repo setting `allow_rebase_merge =
   false`): with rebase first-parent gets multiple commits per PR, and rule p. 4
   would declare a lawful PR a direct push (R4-2). Prohibition — **trusted premise of human
   perimeter**: mandatory check — by human at install (§6.2 a); runtime sees the setting not
   always (§6.2 b, four states). **Detection limit:** history form (p. 4) catches multi-commit
   rebase-merge — its intermediate commits are not `merge_commit_sha` of any PR. Single-commit
   rebase-merge leaves no trace: `merge_commit_sha` of such PR — commit to which base branch was
   updated (documented GitHub API semantics; not live-tested), commit ↔ PR link check passes, and
   by form it is indistinguishable from squash. Form check detects certain violations but **does
   not prove absence of rebase-merge**. Activation facts: PR number, `merge_commit`, `merged_at`,
   `files_sha256` in `merge_commit`. Version identified by **activation**, not bytes: return to
   prior bytes — new activation and **does not revive** prior requests.
3. **Initial version** — `bootstrap_activation` event. History before it is not restored.
4. **History form.** First-parent chain **of epoch range** of the verified activation (§6.4:
   open — `anchor…HEAD`, closed — `anchor…last_confirmed`; for epoch 1 anchor is `bootstrap_activation`):
   each chain commit — `merge_commit` of a PR merged into this branch (commit → PR link via API and
   reverse check `PR.merge_commit_sha`). First-parent commit without PR whose `merge_commit_sha`
   equals this commit, absence of anchor of verified epoch in its range (§6.4), incomplete
   pagination → `unavailable`.
   **Detection limit:** indirect merge (PR commits got into branch via direct push) may give a
   commit on first-parent formally linked to a PR; graph position does not prove delivery method.
   Reader detects only commit ↔ PR link mismatch; direct push inside perimeter excluded by premise
   (ruleset "PR only" without suitable bypass, §6.1 trust model), not by check.
   Commits not changing policy files — neutral links (also must be PR merges).
5. **Activation order — by first-parent, not by time.** Activation at moment T — **last by
   first-parent** activation with `merged_at < T`. If `merged_at` of activations contradicts their
   first-parent order (later in chain has smaller time) → `unavailable`. If activation has
   `merged_at = T` (forge timestamps — second precision) — per §8.2: if decision outcomes with
   version before and after differ → `ambiguous_event_order`, otherwise outcome accepted. Multiple
   activations in same second `< T` resolved by first-parent order (R4-5).
   Same-timestamp events across different repositories do not prove order.
6. **Where it lives.** History reader — part of common steward library (§5), facts — `policy_history`
   record of v3 contract with `unavailable` rules of §5.5.

*Alternative for Q7 (not recommended for v1):* without perimeter — each activation must carry
a human act (approve + merge per D1–D3 rules) **on the previous** trusted activation,
plus an external monotonic activation control log to detect history truncation. Provides
protection also against an agent with write access to source, but introduces recursive check
and a new trusted log.

### 6.2. Perimeter: check at install and at each read

**Perimeter scope.** Any write path to source available to agent: machine user, role App and
their install tokens, human credentials on execution machine, deploy keys, CI/automation with
write rights, ruleset bypass. **Set of verified identities not taken from verified policy version:**
check formulated as allowlist — every principal with write, admin or bypass rights in source
must be in the **policy administrator list** anchored by human at bootstrap (`df-trust/source.env`,
key `POLICY_ADMINS` — same as `policy_admins` in this spec).
Perimeter covers **both** trust repos — `approval-policy` and `df-trust`; their perimeters are
independent. Agent removing itself from `agent_identities` therefore changes nothing.

**(a) At install — human, full check** (`darkfactory setup-trust`, spec B §6.2, in human
context): collaborators and their rights, teams, deploy keys, installed Apps, trusted branch
rulesets **including `bypass_actors`** (GitHub returns merge settings only to caller with write
rights to ruleset), no force-push or deletion, PR only, `allow_rebase_merge = false`. Result —
install evidence; this is a check record, not a source of authority.

**(b) At each read — consumer, available checks.** Agent is **not given** administrative
credentials for diagnostics. Checks what is visible without them:
- self-report: **each process checks credentials it holds** (rev 16), mandatory only for its
  own decision. Token (PAT machine user and other process tokens):
  `GET /repos/{approval-policy}` and `GET /repos/{df-trust}` **with this token** — `permissions.push`,
  `maintain`, `admin` must be `false`; missing field, 404 or error → `unavailable`
  (not `false`); token type supportability (field `permissions` on public repo without access)
  confirmed by spec B §6.3 spike. App key (held only by spec B publisher): JWT and **install**
  permissions — App installed on `approval-policy` or `df-trust` → violation; install is checked,
  not the issued token (narrowed token does not make safe a key that can issue a write token).
  Derivative install token issued to another process covered by key holder's install check;
  self-report on sources using this token not checked. Context distribution — spec B §6.1;
- history form §6.1 p. 2–5;
- trusted branch ruleset readable with `Metadata: read`: presence of force-push/deletion prohibition
  and PR requirement;
- `allow_rebase_merge` from `GET /repos/{policy}` — four states: `false` — setting verified;
  `true` — perimeter violation; `null` or field absent **in correct response** (GitHub shows
  merge settings only to caller with write rights, which agent lacks) — unverified premise:
  decision not blocked, recorded in decision evidence, check — by human at install (a);
  request error or incorrect response → `unavailable`, not converted to valid `null`.

**Reading content of trust sources** (v1; rev 18 — owner decision C-1): both trust repos
are public; transport set by protected install configuration (spec B §6.1), not by the
executor's request or environment. Reading history and content goes either **without credentials**,
or via dedicated **read-only history token** — if named by protected install binding
(a `gh` profile, separate from agent and merge profiles; token without write rights: fine-grained PAT
"public repositories (read-only)" without repository access, or classic PAT without scopes;
created by human, key does not pass through agent). Token taken only from this profile, not from
`GH_TOKEN`/`GITHUB_TOKEN` or executor environment; it goes only in `Authorization` header of
read requests — not in argv, child process environment, diagnostics or cache.
Transport guarantees same as anonymous: `GET` only, no redirects or proxies, cache —
in process memory only and only for objects by SHA, bytes verified against tree blob-oid.
- **History token — held credential**: self-report (b) mandatory for it on both trust repos,
  **with the same token value** used for reads (token obtained once per decision; one transport
  object — for all decision reads, including log and STALE repeats): self-report performed
  by history transport itself (`GET /repos/{repo}` with same header).
  History token not passed to any child process; the only child call — reading token from
  profile (`gh auth token`, value on stdout). Write rights on history token —
  perimeter violation, like any process token.
- **No key in binding** — read without credentials (rev 16 behavior). **Key present**, but profile
  absent, token not read or self-report not clean → `unavailable` with reason; **no fallback to
  anonymous reading** — a silently stopped token would hide both quota failure and self-report.
- **Trust source transport builds decision input itself — only from protected binding**;
  from outside (from calling code, environment, pre-collected objects) it is not accepted.
  History token self-report record is created from the same input using the same token value;
  history token credential passed by caller → `unavailable`.
- `gh` with empty profile may return a github.com token from system keyring of another profile.
  This is not a bypass: self-report checks the value actually used by transport, so a substituted
  write-capable token — perimeter violation, not silent privilege escalation.

Content reading and self-report — separate operations: reading without credentials or with
history token does not prove absence of rights on other credentials. Extending product App
install to trust sources is prohibited. **Private trust sources not supported** in v1 and history
token does not open them (App-reader proposed and cancelled by owner decision 13.10); repo
identity checks (`repository_id`, `df-trust` name from binding) unchanged.

**Unavailable ≠ confirmed.** Field not returned by API to caller (e.g., `bypass_actors` without
ruleset write rights) — **not an empty list** and not confirmation of bypass absence. Unverifiable
in (b) perimeter preservation remains a trusted premise (§6.1), not a runtime check result.
Detected violation or mandatory available read failure → `unavailable`.

### 6.3. Trust epoch log

**Log** — `epochs.yaml` in `df-trust` repo (rev 16; edits only via PR merged by human,
ruleset — PR only, no force-push or deletion; agent cannot modify it). This is an ordered list
of epochs; order — **position in list**. **Exactly one mutation is permitted** — atomic transition
in one PR: fill missing `last_confirmed`, `valid_until`, `closed_reason` for the **last open** epoch
and add the next epoch. Changing `epoch`/`anchor`, editing closed entries, deletion and
reordering are prohibited; log validator (each consumer at read — over entire file history
in fixed snapshot §6.1 p. 1; `df-trust` CI — at PR) verifies new version against previous one
and rejects any other transition (`unavailable`).

| Epoch field | Meaning |
|---|---|
| `epoch` | monotonically increasing number (1, 2, …) — equals position |
| `anchor` | epoch trust anchor: for epoch 1 — `bootstrap_activation`; for subsequent — `trusted_point` chosen by human (descendant of old history or new bootstrap after a break) |
| `last_confirmed` | only for **closed** epoch: last activation up to which perimeter in this epoch confirmed by human |
| `valid_until` | only for closed epoch: forge moment after which epoch policy no longer applies — `merged_at` of first unconfirmed activation after `last_confirmed`, or if none — time of violation detection. Set by human, copying forge fact |
| `closed_reason` | only for closed epoch: violation description (free text, investigation references) |

Current epoch — last in list; it is open (without `last_confirmed`). Closing and opening —
only by the described atomic transition; anchor cannot be rolled back, new epoch always at end.

**Violation detection by consumer.** Consumer detecting a violation (self-report §6.2 b, form
indicator) records a **perimeter event** in the durable transactional install event log (rev 16,
mechanism replaced marker file; storage, writer, operations and state machine — spec B §6.1).
Event log namespace — **trust root identity** (host, `repository_id` and `df-trust` branch);
epoch numbers compared only within it. Event epoch number — number of the last epoch of this
root **at registration time** (conservative; detection time stored separately); if epoch log
at that moment is unavailable, event is recorded incomplete (`pending`) and blocks until
completed with epoch number at completion time. Root decisions prohibited while there is
an incomplete event or event with number ≥ last epoch number. Consumer notifies human via
any channel; notification channel — **not part of protocol**. In development mode event log
is in `$XDG_STATE_HOME/darkfactory/perimeter/` without agent protection guarantees, but in
same format.

**Propagation guarantee.** **Within install**: recorded event is mandatory for all its consumers
(shared event log). **Between installs** (other machines not reading this log) — they stop
when (a) they themselves detected a violation or (b) human closed the epoch in epoch log;
until human write they **are not required** to stop — this is a v1 limitation, not a promise.
Epoch log read from forge (anchored `df-trust` branch,
snapshot §6.1 p. 1) before each decision; unavailability → `unavailable`.

### 6.4. Decision considering epochs

**Epoch range.** Open epoch: first-parent from `anchor` to current branch head. Closed
epoch: first-parent from `anchor` to `last_confirmed` — **its own fixed range**; reachability
from current head is not required, and commits after `last_confirmed` are not checked in it.
History form (§6.1 p. 4) verified on epoch range. If closed epoch range objects are unavailable
on forge (e.g., deleted after history rewrite) → `unavailable`: this is a limitation, not a
substantive rejection.

For delivery at moment T:
1. **Delivery epoch** — epoch E with highest number where `merged_at(anchor(E)) < T`
   (for open — no upper bound; for closed — with condition `T < valid_until(E)`).
2. **Activation at T** determined per §6.1 p. 5 **only within range E**.
3. If T falls **strictly inside** interval between `valid_until(E)` and `merged_at(anchor(E+1))`
   → rejection (policy undefined; recovery does not legitimize). Coincidence of T with either
   boundary — per §8.2 (both orders; different outcomes → `ambiguous_event_order`).

| # | Case | Result |
|---|---|---|
| e1 | T in open epoch, activation at T within its range | normal check §6, §8 |
| e2 | T in closed E, `T < valid_until(E)`, activation ≤ `last_confirmed` | valid; check in range E (lawful old act) |
| e3 | T in closed E, **strictly** `valid_until(E) < T < merged_at(anchor(E+1))` | rejection (inter-epoch interval); boundary equality — e6 |
| e4 | Lawful old act E1; after it direct push X, recovery with anchor H (descendant) | valid: X outside range E1 (`anchor…last_confirmed`) |
| e5 | Lawful old act E1; recovery with new bootstrap H in unrelated history | valid if E1 range objects available; otherwise `unavailable` |
| e6 | T equal to `valid_until(E)` or `merged_at(anchor(E+1))` within second | per §8.2: if outcomes on either side of boundary differ → `ambiguous_event_order`; if same (e.g., act rejected or admitted in both) — that outcome |
| e7 | Act in open E2 with anchor — new bootstrap | check from H; old bootstrap not required |

Rules identical for all consumers and installs: log read from forge before each decision.

### 6.5. Trust root migration (rev 16)

Files `contracts/approval-policy-source/v2/{source.env, epochs.yaml}` in devtools were not
put into operation (plan step H2 not performed), so history migration is not needed. Rules:
- contract `contracts/approval-policy-source/v2/README.md` in devtools describes format of
  `df-trust` files and binding; the files themselves are not in devtools and will not appear;
- existing `act_source.load_source()` (reads devtools file) **is removed from decision path**:
  contract source reader — only `df-trust` read by binding and snapshot; test prohibits calling
  old path from decision; parsing (`parse_source`, `parse_journal`) unchanged;
- owner's own install (fleet) creates its own `df-trust` following same rules; devtools files
  "as profile" not supported.

Tests: root substitution (different `repository_id` or branch with same name, default branch
change, binding from env/CLI) → rejection; snapshot mixing (log and `source.env` from different
SHAs) → rejection; file history unavailable → `unavailable`.

## 7. Evidence versioning

| Carrier | Today | After |
|---|---|---|
| Facts | direct `gh` reads | `approval-facts/v3` |
| `approval-request.yaml` | `discovery-brief-approval-request/v1` | `…/v2`: `act: review/v1`, activation pin `policy{repo, branch, activation_commit, files_sha256}` |
| Node request manifest | none (request — `run.json` + PR body) | `workstreams/<ws-id>/approvals/requests/<request-id>.yaml` in candidate commit: `act: review/v1`, `request_id`, nodes, `content_hash`, upstream pins, pin `policy{repo, branch, activation_commit, files_sha256}` (§6) |
| `request` in `run.json` | no marker | manifest mirror + links `review_id`, `review_commit`, `delivery{merge_commit, merged_at, merged_by}` |
| Node envelope | node frontmatter: `approved_by = merged_by` | `workstreams/<ws-id>/approvals/<node>.yaml` (§9.1), derivative record |
| Brief frontmatter | `approver = merged_by` | + `approval_act: review/v1`, `approval_review_id`, `delivered_by`, `delivered_at` |

**Sole source of mode and pins — request in approved commit** (node manifest,
`approval-request.yaml` of brief). Ledger markers and frontmatter must match it;
mismatch = rejection. No marker = `merge` mode.

**self-hash projections are versioned.** For each act version a set of fields excluded from
`self_hash` is defined (currently — `node_approval.py:84`, `discovery/approval.py:43`).
For `review/v1` excludes all stamp fields (`approval_act`, `approval_review_id`,
`delivered_by`, `delivered_at` and former ones). Invariant: **hash before stamp = hash after stamp**.
Unknown marker version = rejection **before** hash computation (currently `discovery/approval.py:144`
would accept unknown marker with recomputed hash — this is closed). All readers updated,
including vendored `discovery-approval` copy in devtools. Old evidence not rehashed.

## 8. Fixation moment and review dismissal

**Decision fixation moment = `merged_at` of delivery** — immutable forge fact, not a local
record. Decision (including historical, after restart) re-established as: normalization §5.3
**at `merged_at` moment** per full reviews and timeline events; D1 checked on this slice;
head at merge time (`head_at_merge`) = request head; then D2–D3.

Consequences:
- **dismissal before `merged_at`** — act at fixation moment invalid → delivery not counted,
  run halts (new request/approve; merged content without act — rejection with reason);
- **dismissal in same second as `merged_at`** — per §8.2: if that dismissal affects existence of
  valid act → `ambiguous_event_order` (not "dismissal before merge"); if it does not affect
  (e.g., dismissed review of another, unauthorized login) — outcome accepted;
- **dismissal after `merged_at`** — decision not retroactively cancelled (absent in slice);
  event recorded as audit `review_dismissed_after_delivery` and surfaces in observation.
  **Stopping further use** of approved content — a separate explicit human action (for node —
  existing node reopening, branch `-r<n>`; for brief — new request), not a dismissal consequence (Q1);
- local snapshot not needed and not trusted: planted snapshot changes nothing, because decision
  always derived from timeline.

*Requires stand verification (vector M3):* completeness of `review_dismissed` events in timeline,
presence of `previousReviewState`, timestamps relative to `merged_at`.

### 8.2. General temporal ambiguity rule

Forge timestamps have second precision; events with equal timestamps **are not ordered**. Rule
applies to **all** comparisons with moment T (delivery) and between boundaries: reviews (`submitted_at`),
dismissals (`created_at`), policy activations (`merged_at`), epoch boundaries (`valid_until`,
`merged_at(anchor)`), product mode activation.

1. **Group.** G — all events with timestamp equal to T (reviews, dismissals, activations, epoch
   boundaries, mode activation), together with the delivery itself. Event relevant to decision
   but with different timestamp is ordered by its timestamp.
2. **Admissible orderings.** **All linear orderings of G** compatible with known dependencies are
   enumerated: review submission precedes its dismissal; activations on same branch — in first-parent
   order; events of same object — in their own order. No other ordering assumptions. Checking events
   one by one, treating the rest as "after T", is **prohibited** — it misses joint variants.
3. **Decision.** For each admissible ordering the full decision outcome is computed (§5.3, §6, §6.4,
   §10). Single common outcome accepted; different outcomes → `unavailable:
   ambiguous_event_order`. Asserting that an event provably preceded or followed delivery is not permitted.
4. **Enumeration limit.** If G has more than 8 events, enumeration not performed →
   `ambiguous_event_order` (conservative). Independent per-event enumeration permitted only as
   optimization with proven equivalence to full enumeration.
5. **This is the sole normative algorithm for equal timestamps.** All specific references (§5.3,
   §6.1 p. 5, §6.4 p. 3, e6, §8, legacy boundary and p. 5 admission in §10, acceptance) — its
   applications with the same condition "if outcomes differ"; there are no unconditional rejections
   due to same second alone in the spec.

**Practical consequence for merger.** Agent merge performed no earlier than 2 s after
`submitted_at` of valid approve and after the last event capable of affecting the decision
(`merge-pr.sh` waits for second boundary) — otherwise normal delivery risks
`ambiguous_event_order`.

### 8.1. Time and policies — combination table (R1-1, R1-2, R2-2 — one class)

Notation: A — human approve, M — merge (`merged_at`), C — policy change (either one),
D — review dismissal, R — first consumer read. Requirement: outcome determined **only** by
facts non-forgeable by agent and independent of when consumer first ran.

| # | Order | Should be | Rev 2 gave | How ensured (rev 4) |
|---|---|---|---|---|
| 1 | A → M → R | accepted | accepted | slice at M |
| 2 | A → D → M → R | rejection | rejection | slice at M (§5.3) |
| 3 | A → M → D → R | accepted + audit | **rejection** (approve disappeared) | `previous_state` (§5.3) |
| 4 | A → C → M → R | `policy_changed` | **accepted** (historical rule) | activation history §6.1 |
| 5 | A → M → C → R | accepted | undefined | activation history §6.1 |
| 6 | A → C → R → M | `policy_changed` | `policy_changed` | live rule §6 |
| 7 | A → R(before M) → D → M → R | rejection | depended on implementation | §5.5 order: delivery first |
| 8 | A(H) → pin change in `run.json`/PR body → M | pins from H | **accepted with foreign pins** | manifest in H (§2) |

Additional rows generated by §6.1 mechanism:

| # | Situation | Should be |
|---|---|---|
| 9 | Policy commit created before A, merged into trusted branch after M | activation after M → row 5 (accepted) |
| 10 | Policy activation and delivery merge with same `merged_at` | per §8.2: `ambiguous_event_order`, if outcome with version before/after differs; otherwise outcome accepted |
| 11 | First-parent commit without corresponding PR; multi-commit rebase-merge | first two — `unavailable` → rejection. Single-commit rebase-merge (indistinguishable from squash) and indirect merge with formally linked PR — outside detection, excluded by perimeter premise (§6.1 p. 2, p. 4) |
| 11a | Force-push of source branch to ancestor with preserved bootstrap | **not detected** by reader; prevented by active ruleset in absence of suitable bypass; reader does not guarantee detecting covert administrative protection change (§6.1) |
| 11b | Two activations P → Q with same `merged_at < T` | Q applies (first-parent order) |
| 12 | Policy X → Y → X (byte return) between A and M | pin = activation X₁, at M activation X₂ applies → `policy_changed` |

Owner decision (Q6): **policy activation history from forge trusted facts**; incompleteness or
ambiguity → rejection.

## 9. Changes by path

### 9.1. Bundle node (§I12, devtools)

- Candidate-PR label `human-merge-required` → `human-approval-required`; body carries
  `act: review/v1` and pin line `policy{…activation_commit…}` (manifest mirror).
- `_reconcile_candidate`: instead of `merge_event` — `review` + `delivery` facts; decision per D1–D3, §8.
- Candidate-PR merged by agent (`merge-pr.sh`) after valid act.
- Waiting states: `waiting_human_approval` / `waiting_delivery`.

**Approval envelope (Q5 — resolved: variant (a)).** Currently finalize-PR appends
`status/approved_by/approved_at` to node frontmatter (`approve_node.py:2279`) and merged by
agent after scope attestation (`approve_node.py:2404`). With D7 these files are under human
CODEOWNERS, and agent finalize is blocked: candidate-PR approve does not transfer to another PR.
Options:

- **(a) Envelope — separate file outside protected paths** (accepted): finalize writes
  `workstreams/<ws-id>/approvals/<node>.yaml`, not node frontmatter. File is not a source of
  authority (D4). Agent write is safe **only under conditions**:
  0. *Envelope — verifiable derivative record.* It does not select its own verification mode
     and does not carry binding on its own: product, workstream, node and generation established via
     **request manifest in approved commit**; envelope must only match it.
  0a. *Active generation — by delivery history, not by envelope.* Active node approval —
     **last by first-parent of base branch** delivered candidate commit whose manifest includes
     the node (accounting for delivered reopenings `-r<n>` and supersede). Manifest carries
     monotonic `generation` for node; envelope generation must match generation of this last
     manifest. `self_hash` and upstream pins match **does not** distinguish generations with same
     content (`version`/`status` outside self-hash, `node_approval.py:84`) — so generation
     chosen by history, not by content.
  1. *Envelope identity:* `request_id`, `generation`, request manifest path, head SHA, node `self_hash`,
     upstream pins, candidate `merge_commit`, `review_id`. Each status reader verifies that
     envelope relates to **current** node and current generation (checking node `self_hash` and
     upstream pins, as `node_debt` currently does, `node_approval.py:207`), and re-establishes
     act from forge facts per §8 via request manifest.
  2. *Rejections:* missing envelope = not approved; envelope failed re-establishment or relates
     to different node/generation (including **historically valid envelope of another node or prior
     generation** planted by agent) = rejection.
  3. *Mixed DAG and no fallback:* node mode determined **only** by its active approval request
     in forge history: candidate commit with manifest → `review/v1` (status only from envelope);
     candidate commit without manifest, merged **before `ACT_MODE=review` activation** (§6.1) →
     `merge` (old code, frontmatter). Missing or substituted envelope for `review/v1` mode node →
     "not approved", **no fallback to old frontmatter**. Request without manifest merged after
     `ACT_MODE=review` activation — rejection.
  4. *Status preserved in DAG hash:* canonical DAG hash in `task_bridge` intentionally considers
     `status` (`task_bridge.py:1167`); for `review/v1` canonical projection includes derivative
     status from verified envelope, so admission change is not hidden behind no-op.
  Node status readers (`node_approval`, steward gates, task_bridge) switch to envelope for `review/v1`.
- Rejected alternatives: second human approve on finalize-PR (6 → 12 acts per bundle);
  nodes outside CODEOWNERS (removes first line of defense).

### 9.2. Brief (discovery + devtools)

- `brief_merge_check` becomes a pre-check **before approve** (same composition, without merge);
  for `review/v1` mode `human-merge.sh brief/*` replaced by hint "approve PR <url>" +
  pre-check; merge — agent after act.
- `discovery approve` reads `approval-request.yaml` (currently does not read it), gets facts
  from common library, checks D1–D3 and §8 per §6 pins, stamps brief per §7 projection.
- Brief stamp lives in `<run_dir>/brief-approval/` (not in protected repo file) — no D7 conflict;
  when moving stamp to repo — same rule as §9.1(a).
- `brief_provenance.read_act` — selects verifying code by request marker.

### 9.3. steward

- Library and v3 contract (§5), vectors (§5.6), actor list intersection prohibition (§6).
- `gate-check --stage release` migrates to v3 (record `delivery`); v2 — history only.

### 9.4. Link to spec B

Roles: PR author — machine user, reviewer/merger — product App. App identity check — JWT and
install token, not `gh api user` (403, confirmed by spike). Only required here: merger passes D3;
role and token mechanics, publisher, install layout, trust root binding and read transport —
spec B (`2026-10-13-df-installer-design.md`). Spec B does not introduce its own trust interpretation:
trust root, self-report rules and snapshot reading are defined by this spec (§6.1–6.3, §6.5).
Binding key naming history token profile (§6.2, rev 18) — optional key of `df/trust/v1` schema
(files without it remain valid); its parsing and check (absolute path only) added to installer
along with the act. Recording key with `darkfactory setup-trust`, checking with `darkfactory doctor`
and human profile creation step — spec B work in installer stage 2b/3. On host with installer
version not knowing the key, human does not write it: prior parsing rejects unknown key.

## 10. Mode and migration

**Mode permitted by policy, fixed by request.** `ACT_MODE` in trusted source — source of
**permitted** mode. Marker in request (`act: review/v1` in node manifest and in
`approval-request.yaml` v2 of brief) fixes **what exactly the human approved**. Request mode must
correspond to `ACT_MODE` in effect **at delivery time** (§6.1, T = `merged_at`).

**Mode — by product (Q8, owner decision).** `ACT_MODE` set for each product repo in
`policy/modes.yaml` of unified set. This makes **switching scope equal to draining scope** (NEW-4):
one product switches, and barrier checks live requests of exactly that product.
Missing entry gives no default mode (admission step 2 below).

**Legacy era (NEW-2).** For product P boundary — activation first introducing entry
`ACT_MODE[P]` ("P mode activation"). Deliveries with `T` **strictly before** it and request
without marker — legacy: verified by old code with prior pins (`approval-policy-source/v1`) and
prior checks, without `ACT_MODE` requirement and without history before bootstrap. Delivery in
same second as P mode activation — per §8.2: if legacy admission before boundary and admission
after yield different outcome → `ambiguous_event_order`, otherwise outcome accepted. For existing
products first entry — `merge` (legitimizes incomplete old requests before barrier), for new
products — `review` immediately.

**Unified mode admission — before reader selection, for both paths** (R4-4):
1. Find delivery; if T is before P mode activation — legacy (above); otherwise determine
   `ACT_MODE[P]` at T per §6.1.
2. `ACT_MODE[P]` absent or unknown after P mode activation → rejection (old mode not implied).
3. `ACT_MODE = merge` at T → only request without marker admitted (node without manifest,
   `approval-request.yaml` v1 of brief), verified by old code.
4. `ACT_MODE = review` at T → only request with `review/v1` marker admitted; request without
   marker (including **new or previously opened brief-PR with v1**) → rejection without approval,
   new request required.
5. `ACT_MODE` activation has `merged_at = T` → per §8.2: admission computed for mode before and
   after it; different outcomes → `ambiguous_event_order`, same — outcome accepted.
6. Only after admission is reader selected (legacy or v3). Reader does not select mode.

**Transition rules.**
- Old act, completed (delivered) before switch, verified by old contract.
- Old candidate or brief-PR, merged after switch, receives no approval; new request required.
- **Reverse switch not supported in v1:** `ACT_MODE = merge` activation after `ACT_MODE = review`
  makes policy invalid for the act (`unavailable`) until corrected by new `review` activation.
  Return to old policy bytes does not revive prior requests (§6.1 p. 2).

**Unified migration barrier** (R1-6), strictly in order:
1. **Stop creating** `merge` requests: devtools and discovery refuse to create new requests
   without marker (install flag `act_migration: draining`; this is a local setting, so it
   only stops creation and permits nothing).
2. **Drain all live `merge` requests at all stages** — candidate OPEN, merged-but-unrecorded,
   pending-finalize, brief-PR OPEN, brief merged-but-unapproved: complete via old path or
   explicitly invalidate (`invalidated: act_migrated`, `--repropose`).
3. **Only then** — activate `ACT_MODE[P] = review` in source and enable D7 in product P repo.
   `darkfactory setup-repo apply` (spec B) refuses to enable D7 and to propose activation
   while **product P** has any live request without marker. Other products of same source are
   not affected by P switch — their mode remains their own.

| Step | Repo | Content | Output |
|---|---|---|---|
| M0 | steward | v3, library (stdlib), vectors, intersection prohibition, release gate migration | PR steward |
| M1 | devtools | steward pin; `review/v1` mode behind flag; markers, §7 projections; §9.1 envelope; old `merge` path executable | PR devtools (authority-root → human merge) |
| M2 | discovery | `discovery approve` on library, approval-request v2, §6 pins, §7 projections | PR discovery |
| M3 | — | live acceptance §11 on stand, timeline check (§8) | evidence in devtools |
| M4 | devtools | `review/v1` default | PR devtools |

Requests to neighbors — inbox-issues per ADR-ECO-006 after spec convergence.

## 11. Acceptance

### 11.1. Live matrix (stand `df-roles-probe`, then real product)

Scenarios 1–4 — **on both paths** (brief and bundle node).

**Destructive scenarios — stand only** (owner decision 13.10). Scenarios requiring perimeter
violation of source (giving agent write access, force-push/direct push or rebase-merge to source,
covert bypass, log corruption) — №21, 28, 29, 33–37, 39, 45 — not run on real product:
real `approval-policy` not damaged for acceptance. Stand evidence for them accepted with conditions:
(1) SHA of verified implementations and stand configuration recorded; (2) tested mechanism shown
to match real install (same implementation SHA and same dependency pins, same contract schema,
only data differs; otherwise — repeat stand run); (3) in final matrix row marked "verified on stand"
with evidence reference; (4) safe real perimeter checks (self-report of rights, ruleset,
`allow_rebase_merge`, history form, log validator without mutation) and end-to-end path performed on product.

| # | Scenario | Expected |
|---|---|---|
| 1 | Human approved request head, App merged | approval counted, **envelope delivered, pipeline continued**; evidence links `review_id`, login, head SHA, request, pin `activation_commit`, `merge_commit`, `merged_by` |
| 2 | New commit pushed after approve | old approve stale → rejection, waiting for new act |
| 3 | Review dismissed before delivery | rejection |
| 4 | Approved by login outside `human_approvers` | rejection |
| 5 | Approve exists, PR not merged | `waiting_delivery`, no advancement |
| 6 | Merged by bot-`agent` outside `merger` allowlist | delivery not counted |
| 7 | Old proof (act "merge"), delivered before P mode activation, including before bootstrap and `merged-but-unrecorded` | legacy era: verified by old code with prior pins, without `ACT_MODE` requirement |
| 8 | Approver policy changed between approve and delivery | `invalidated: policy_changed` |
| 9 | **Only** actor policy changed | `invalidated: policy_changed` |
| 10 | Review dismissed **after** delivery | decision unchanged; audit event; restart re-establishes same decision from timeline |
| 11 | Local decision snapshot planted | ignored; decision from forge facts |
| 12 | Live old `merge` request at each §10 stage, D7 enabled | §10 order followed: completed before D7 enabled or invalidated; enabling D7 with live request rejected |
| 13 | After approve agent rewrote pins/mode in `run.json` and PR body, H unchanged | pins and mode read from manifest in H; mirror mismatch — rejection |
| 14 | Policy changed before merge, consumer first ran after merge (§8.1 №4) | `policy_changed` |
| 15 | Policy changed after lawful merge before first read (§8.1 №5) | accepted (§6.1) |
| 16 | Machine user or App in `human_approvers`, outside `merger`, merges after human approve | delivery not counted (D3) |
| 17 | Agent planted historically valid envelope of another node or generation | rejection (§9.1 (a) p. 2) |
| 18 | Only envelope fields changed / only node bytes changed | I-bytes and I-content give expected different outcomes (D2) |
| 19 | Policy commit created earlier, delivered to trusted branch later | activation time = PR `merged_at`, not commit date |
| 20 | Policy activation and delivery merge with same timestamp | per §8.2: `ambiguous_event_order` if **outcomes** with versions before/after differ; if only versions differ but outcome same (e.g., only `actors.yaml` changed without affecting act) — outcome accepted |
| 21 | Trusted branch history form broken (direct push, missing data) | `unavailable` → rejection; force-push by human to ancestor — outside v1 guarantee (§6.1, Q7) |
| 22 | Policy returned to prior bytes between approve and merge | `policy_changed` (version = activation) |
| 23 | Node `review/v1` envelope missing or substituted | "not approved", no fallback to frontmatter |
| 24 | Candidate without manifest **or brief-PR with `approval-request.yaml` v1** (new and previously opened) merged after `ACT_MODE=review` activation | rejection at admission, before reader selection |
| 26 | `ACT_MODE` absent / unknown / switched back to `merge` | rejection / `unavailable` |
| 27 | `ACT_MODE` activation in same second as delivery, with differing admission (e.g., `merge`→`review` with v1 request) | `ambiguous_event_order` |
| 27a | First entry `ACT_MODE[P]=merge` in same second as lawful v1 request delivery (`approvers.env` unchanged) | admitted: legacy before boundary and `merge` after yield same outcome (§8.2) |
| 28 | Multi-commit rebase-merge or first-parent commit without corresponding PR in policy source; single-commit rebase-merge | first two — `unavailable`; single-commit rebase-merge passes check as squash, indirect merge with formally linked PR not detected — test records both limits. Runtime does not prove absence of rebase-merge (§6.1 p. 2) |
| 29 | Agent process credential with `push`/`admin` on source | self-report §6.2 (b) → `unavailable` |
| 30 | Two activations P → Q in same second, delivery later; requests pinned to P and Q | Q applies: request on P — `policy_changed`, on Q — accepted |
| 31 | Prior generation envelope planted with same node content | rejection (generation by delivery history, §9.1 p. 0a) |
| 32 | Policy files read from different commits (mixing) | rejection |
| 33 | Covert `bypass_actors` (not visible to consumer without ruleset write rights) | runtime does not conclude "no bypass"; detected only at install check (§6.2 a); test: absent field not treated as empty list |
| 34 | Agent temporarily given write to source, then revoked | without detection — outside guarantee (premise §6.1); detection → install perimeter event: **all consumers of this install** blocked (shared event log), including after rights revoked; other installs — after human closes epoch (§6.3) |
| 35 | Agent removed itself from `agent_identities` in new policy activation | perimeter check does not depend on `agent_identities` (allowlist `policy_admins`, credential self-report) — agent still checked; activation itself — only if perimeter passed |
| 36 | Restart of detecting consumer; including epoch log unavailable at registration time (`pending`) | perimeter event retains block until epoch with higher number appears; `pending` blocks until completed and then per epoch number at completion time |
| 37 | (a) Second consumer **of same install**; (b) **different install** / stale install | (a) blocked by shared event log event; (b) until human closes epoch — not required to stop (v1 limitation); after — `unavailable` for acts outside epochs, operation in new epoch |
| 38 | Product A switched to `review`, product B of same source has live old requests | B not affected: its `ACT_MODE[B] = merge`, requests completed per their own barrier |
| 39 | Signal-issue removed or deleted by agent | no effect: issue not part of protocol; block — only perimeter event log and epoch log |
| 40 | Two closed epochs, human closes them one by one; anchor not rolled back | order — position in log; current anchor — of last epoch |
| 41 | Lawful act in closed epoch: cases e2, e4, e5 §6.4 | valid (e5 — if range objects available), check in own epoch range |
| 42 | Act strictly in inter-epoch interval (e3), policy already fixed | rejection; only new request. At boundary (e6) — per §8.2 |
| 43 | New request in new epoch — anchor is descendant of prior history and anchor is new bootstrap after break; including on old install | accepted; history form from new epoch anchor, old bootstrap not required |
| 44 | `ACT_MODE` change of product A with live **review** request of product B | B request → `policy_changed` (Q9); live **legacy** B request not affected (№38) |
| 45 | Any log mutation other than atomic last epoch closing (editing closed entry, changing `anchor`, deletion, reordering) | validator → `unavailable` |
| 46 | Dismissal of **the only valid approve** in same second as merge | `ambiguous_event_order` |
| 49 | Alice and Bob approves valid beforehand; both dismissals with `created_at = T` | `ambiguous_event_order`: among admissible orderings there is "both before T" (no act) |
| 46a | In merge second dismissed review of another, unauthorized login; valid approve exists beforehand | act valid: outcome same in both orderings (§8.2) |
| 47 | **Single** valid approve with `submitted_at` equal to `merged_at` | `ambiguous_event_order`; agent merge waits 2 s |
| 48 | Valid approve + `PENDING` review without `submitted_at` | act valid; `PENDING` excluded before comparison |
| 25 | Dismissal after delivery, then explicit stop action (node reopening) | act not retroactively cancelled; further use stopped by action |

### 11.2. CI (without live credentials)

Collection vectors §5.6 at steward and consumers; D1–D3, §6–§8 on fact fixtures; §7 projections
(hash invariant, rejection of unknown version); actor list intersection. No credentials for
live checks → `not_verified`.

## 12. Out of scope

Installer and roles (spec B); organization account (separate stand check);
permission independence (separate OS context); dispatcher as fact consumer.
**Requirement for spec B** (from Q9): policy change preview shows affected live `review/v1`
requests of all products of source; incomplete list marked as incomplete.

## 13. Owner decisions (12.10; rev 14 signing — 12.10; rev 15 clarifications — 13.10; rev 16 signing — 13.10; C-1, C-2 — 01.11)

| Question | Decision |
|---|---|
| Q1 | Dismissal after delivery — audit without retroactive cancellation; stopping further use — separate explicit action |
| Q2 | discovery — pinned dependency on steward; vendored copy — only if obstacle shown |
| Q3 | `AUTHORIZED_MERGER_ACCOUNTS` in trusted `policy/approvers.env`; overlap checked separately from classification |
| Q4 | One valid human approve; quorum not introduced |
| Q5 | Envelope outside protected paths with all §9.1 conditions; mode only from manifest; no fallback |
| Q6 | Policy activation history from trusted forge facts; committer date not used; incompleteness or ambiguity — rejection |
| Rev 4 proposals | Accepted: actor policy in `approval-policy/policy/actors.yaml`, one commit SHA of set; `ACT_MODE` in source, `review/v1` marker in request, mode = policy at delivery time, no reverse switch |
| Q8 | `ACT_MODE` by product in `policy/modes.yaml` of unified pinned set. Existing product — first entry `merge`, then transition through migration barrier; new — `review`. Missing entry gives no default mode |
| Q9 | Any new set activation invalidates live `review/v1` requests of all source products; legacy requests — old staleness rule, but comply with own product transition boundary; completed lawful acts not cancelled. Consequence for other products explicitly accepted; preview in spec B must show it, incomplete list ≠ no consequences |
| Q7 | Human perimeter (a) with separated premises and verifiable facts, §6.1 guarantee formulation, full write path coverage, "unavailable ≠ confirmed", separated check and trust recovery after perimeter loss (§6.2–6.3). Recursive authorization and external log not introduced |
| Plan signing (13.10), `allow_rebase_merge` | Runtime — four states (§6.2 b): `false` — verified, `true` — violation, `null`/field absent in correct response — unverified premise, error or incorrect response — `unavailable`. History form does not prove absence of rebase-merge (single-commit indistinguishable from squash); prohibition — part of human perimeter (§6.1 p. 2) |
| Plan signing (13.10), acceptance | Destructive scenarios — stand only; stand evidence accepted with §11.1 conditions; safe real perimeter checks and end-to-end path — on product |
| Plan signing (13.10), execution | Subagent-driven only: fresh implementer and independent reviewer per task, dependent tasks sequentially, review after fixes — against current code; general integration review of full approval path at end. Gate before plan part B: published M0 → detailing against actual API → updated plan review → implementation |
| Spec B (13.10), trust root | Separate install repo `df-trust` (`source.env`, `epochs.yaml`); `modes.yaml` stays in `approval-policy`; protected binding (host, `repository_id`, branch), reading by SHA snapshot, root SHA — separately in evidence; no fallback read from devtools; `df-trust` perimeter independent; `load_source()` removed from decision path (§6.1, §6.3, §6.5) |
| Spec B (13.10), trust sources | In v1 both trust sources are public, read without credentials; private not supported, App-reader cancelled; self-report — by each process for its credentials, absent field/404/error → `unavailable`; product App on sources prohibited, install permissions checked (§6.2); violations — perimeter event log in protected install storage, namespace — trust root, epoch at registration (§6.3) |
| Spec B (13.10), trust repo ruleset | Required PR without required second approve by default; additional approve — explicit strengthening (spec B §6.2) |
| Spec B (13.10), agent false messages | Accepted for v1: message unverifiable by publisher blocks all install products with shared root — consciously accepted denial of service to group; narrowing to sending product rejected (would weaken response to real violation). Message gives no authority to approve, change policy, or lift block. Recovery: stop source → complete `pending`, check perimeter and consequences → close epoch → ensure all consumers see new state (spec B §7.5) |
| C-1 (01.11), history token | "C-1 — yes, read-only token for history". Reading history and content of trust sources — without credentials or via dedicated read-only token named by protected install binding (not executor environment); token is held credential, self-report with same value on both trust repos; no key — read without credentials; key present but token not obtained or self-report not clean — `unavailable`, no fallback to anonymous reading; private sources still not supported (§6.2). Clarifies "Spec B (13.10), trust sources" row regarding reading |
