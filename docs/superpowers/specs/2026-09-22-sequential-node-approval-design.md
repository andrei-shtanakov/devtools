# Sequential bundle node approval — human gate inside authoring

Date: 2026-09-22. Status: **accepted** — spec converged (local Codex cycle, 4 rounds),
D1 clarification signed by owner 2026-09-22 (§2). Plan —
`docs/superpowers/plans/2026-09-22-sequential-node-approval.md`. Epic:
`eco.dark-factory`. Actionable item — `TODO.md` `@id:sequential-node-approval`.

Foundations:
- owner decision 2026-09-20, `prograph-vault/authored/notes/2026-09-20-pipeline-and-polygon-decisions.md`,
  decisions 4 and 5;
- owner decisions 2026-09-22 (§2 D1–D4);
- §I12 mechanics — `docs/superpowers/specs/2026-09-09-tasks-supersede-contract-design.md`
  (incl. "dependent levels in one candidate-PR are forbidden", "two PRs per
  level", wave = DAG pass with intent-fingerprint of composition);
- code: `governance/approve_node.py` (`approve_node` → `check_bundle_composition`,
  `_propose`, `_base_text`, `_carried_text`, `_publish_candidate`,
  `_sync_branch_to_snapshot`, `_cascade_stale`, `_invalidate_downstream`,
  `_require_upstream_ready`, `_reconcile_candidate`, `_finalize`,
  `_verify_nodes_in_base`, `_missing_approving_review`, `read_dag_state`),
  `governance/approval_ledger.py` (`open_wave_record`, `open_wave`,
  `_wave_for`, `live_request_for_step`, `reconcile_wave_after_approved_dag`),
  `governance/node_approval.py` (`node_debt`, condition 3 — pin by `blob_sha1`
  of the full upstream file, including the envelope), `governance/bundle_dag.py`
  (`BUNDLE_DAG`, `dag_for`, `check_bundle_composition`), `governance/runner.py`
  (`advance`, `_step_branch` — branch `spec/<ws>-behaviour` in the same
  `target_dir`, `_step_authoring`, `_step_gate`, `_step_pr`, `resume`,
  `_reconcile_pr_merged_out_of_band` via `state.pr`, `_STOPPED_RESET_OPS`),
  `governance/ops.py` (`gate_check_candidate` — `--profile <path>`; authoring
  agent pins upstream via `git hash-object` in worktree), `governance/spec_loop.py`
  (recovery from GitHub facts via MERGED bundle-PR), `governance/edge_check/`
  (package; CLI — `edge_check.py`), `contracts/review-scope/v1/prose-paths.env`;
- steward (read only): `cli.py` `_resolve_profile_path` accepts any YAML
  path, but `roles.yaml`, `gate-catalog.yaml`, `approval-policy.yaml`,
  `arch-policy.yaml` are anchored to the profile directory; `check_completeness`
  (REQ-202) — mandatory node without an artifact = error;
- edge-check — `docs/superpowers/specs/2026-09-21-edge-check-design.md`
  (D12 trusted process ledger, D14–D16 publication, §8 exit codes);
- S7 control run — `docs/evidence/2026-09-21-s7-control-run.md`
  (finding 6: tasks-PR is code-type due to `evidence/*.jsonl`).

## 1. Goal and Boundary

### 1.1. What Is Observed Today

All six nodes are written in one pass before the first approval, then one
bundle-PR, human merge (`waiting_human_merge`) and six §I12 acts over
bytes already lying in base. Authoring is sequential by data, the human
gate is one and at the end. On a bundle of ~6300 lines this cost eight
review rounds and fourteen for rework: while lower nodes were being written,
not one upper node was frozen.

### 1.2. What Is Introduced

Authoring is conducted in **waves**: nodes of wave k are written against
nodes of waves < k already `approved` in base. Wave gate = mechanical steward
check by profile projection + mandatory edge-check + §I12 request whose
**candidate-PR carries the authored bytes of the node** together with the
`approval_pending` envelope; human merge of candidate brings bytes into base
and is the approval act; finalize — by agent. There is no separate bundle-PR:
the last candidate closes the bundle.

Reopening an upper node is an explicit operator act (§3.4): lower nodes remain
in base, their approvals are marked `stale`, advancement is blocked, re-approval
— by levels, each after edge-check against the new version.

### 1.3. What This Work Is Not

- Not a partitioning of the run subject (removed by decision 4).
- Not a new signature: the act — merge of candidate by an account from the policy
  (§I12; policy source — spec `2026-09-22-approver-policy-trusted-source-design.md`).
- Not a change to the §I12 pin contract (condition 3 `node_debt`: pin = blob of the full
  upstream file, including the envelope) — see S1.
- Not a product oracle (`bundle-docs-as-oracle`, after this spec).
- Not a saving on paid authoring calls.

## 2. Owner Decisions

| # | Decision | Date |
|---|---|---|
| D1 | Three gates inside authoring: after `10-requirements`, after `15-behaviour-spec`, after the pair `20-design` + `25-acceptance`; `30-decomposition` closes together with the bundle | 2026-09-20 / 2026-09-22 |
| D2 | Reopening an upper node preserves lower artifacts, marks their approvals stale, and blocks advancement; nothing is deleted or automatically rewritten | 2026-09-22 |
| D3 | Re-approval of lower nodes — after verification against the new approved version of the upper one | 2026-09-22 |
| D4 | Edge-check — mandatory gate check; result is submitted as evidence; error or impossibility blocks transition; success does not replace human approval | 2026-09-22 |

**D1 clarification — signed by owner 2026-09-22:** "I accept six human acts.
Three logical gates are preserved; charter and requirements go through separate
candidates sequentially. §I12 pin contract and steward gate are not changed
to reduce the number of acts". Mapping of acts to gates — table below. The
argument: gate 1 "after requirements" mechanically consists of **two** human
acts: charter and requirements cannot ride in one candidate. The requirements
pin on charter is computed over bytes of the full charter file, including the
signature envelope, and the envelope only appears after charter finalize —
a pin computed in a shared candidate would never match base
(`_verify_nodes_in_base` → `invalidated`; §I12 explicitly forbids dependent
levels in one candidate). The alternative — change the pin definition to a hash
without the envelope — changes the §I12 contract (condition 3), GC-STALE steward
and the lesson from spec-runner#410; not chosen in this spec. The number of acts
per bundle therefore is **6** (S8), not 5.

**Six acts ↔ three gates D1:**

| Act | What the human merges | Logical gate D1 | What is frozen after the act |
|---|---|---|---|
| 1 | candidate W1 — `00-charter` | gate 1 "after requirements" (first half: charter — foundation of requirements) | charter `approved`, pinned |
| 2 | candidate W2 — `10-requirements` | gate 1 "after requirements" (second half, closes the gate) | requirements `approved`; behaviour-spec is authored against it |
| 3 | candidate W3 — `15-behaviour-spec` | gate 2 "after behaviour-spec" | behaviour-spec `approved`; design and acceptance are authored against it |
| 4 | candidate W4 — `20-design` + `25-acceptance` (one level request) | gate 3 "after the design + acceptance pair" | pair `approved`; decomposition is authored against it |
| 5 | candidate W5 — `30-decomposition` | terminal approval: "closes together with the bundle" (D1) | bundle fully `approved`; S8 and tasks delivery |
| 6 | approve tasks-spec (bridge, as today) | outside the bundle — delivery boundary | tasks-spec `approved`, spec-runner execution |

The number of human acts is **one more** than gates plus terminal acts (5), because gate 1 splits into two candidates; compared to today's minimum (7) — one less.

Spec decisions (reviewed by owner together with D1 clarification):

| # | Decision |
|---|---|
| S1 | **Authoring waves**: W1 = {charter}, W2 = {requirements}, W3 = {behaviour-spec}, W4 = {design, acceptance}, W5 = {decomposition}. Three gates D1 — these are the boundaries after W2, W3, W4; W1 — technical level (charter approved by its candidate before authoring requirements); W5 — terminal approval, closing the bundle. Waves correspond to DAG levels (`_levels`) one to one; no separate partitioning is introduced: levels are 0-based (DAG index), waves are 1-based — `wave_of(node) = level(node) + 1` |
| S2 | **Wave candidate carries authored bytes.** The source of node bytes for the request — **run branch commit** (SHA recorded in the request as the `source_sha` field), not the working directory and not base. `_propose`/`_carried_text`/`_candidate_text` read the node from this commit (`ops.show_file(target_dir, source_sha, path)`), self-hash is computed from it; `_verify_nodes_in_base` after merge compares base against the recorded one — as today. **W1-candidate also carries the discovery source layer** (`00-discovery/*`, `state.brief.source_paths`): this is the direct input of charter, which `direct_blobs` reads by ref in `_propose`, `_snapshot_is_published`, `_verify_nodes_in_base`, `read_dag_state`; `_sync_branch_to_snapshot` writes it from `source_sha` together with node files, and the D16 surface for W1 includes `00-discovery/*`. The candidate body carries `run-id` (today — only bundle-PR), otherwise S13 recovery won't find the run |
| S3 | **§I12 ledger is unchanged**: `wave` remains a DAG pass with intent-fingerprint of the **full** composition, `step` — DAG level, `attempt` — attempt number; branch names per `patterns.env` as today. **`approve_node` receives the full DAG; truncation — only in the base composition check** (S4a). The authoring wave number lives in the **run state** (`state.wave`, 1-based) and equals `level + 1` (level K in the request branch name — 0-based, as today); design+acceptance are combined via `live_request_for_step(W, K)`; `--reopen` inside an unfinished pass gives `approve-W-K-(A+1)`, after delivery (`complete_wave`) — new W |
| S4 | **`approve_node` on incomplete base**. Two independent switches: **node byte source** — request field `source_sha` (present → wave branch commit; absent → base, as today; re-approval of `stale` levels after `--reopen` goes via requests without `source_sha`); **composition rule** — `state.authoring == waves` (not the presence of `source_sha`: otherwise re-approval via base would require the full DAG, and `--reopen requirements` after W4 would wait for composition "≤ 0"). Changes: (a) `check_bundle_composition` in wave mode accepts base whose composition is a **DAG level prefix** (levels ≤ m for some m; empty composition when the directory is absent — today this is a configuration error devtools#168, for W1 the directory doesn't exist by construction), and a request over nodes of level ≤ m+1; one predicate covers W1..W5, `--reopen` and re-approval via base; (b) **only** `_cascade_stale` skips nodes absent from base (`_invalidate_downstream` does not read files — not changed); (c) `read_dag_state` **is unchanged**: an absent node remains `unresolved` — this is the only "entire DAG approved" predicate for the delivery gate, and skipping would make delivery passable on an incomplete bundle; (d) `_require_upstream_ready` unchanged (upstream must be `approved` in base); (e) `_snapshot_is_published`/`_sync_branch_to_snapshot` bring the request branch to bytes from `source_sha` (nodes + source layer) + envelope; source layer is committed via `force_paths` — the target's ignore rule `workstreams/*/spec/*` + `!*.md` doesn't let `00-discovery/` through without `-f`, as in `_commit_bundle`; (f) generation in `_carried_text` in `source_sha` mode — `max(version in base, version in source) + 1`, otherwise a re-authored file with `version: 1` would give candidate `2` with `approved` `2` in base ("one act — one generation" §I12) |
| S5 | **Steward gate by profile projection**: runner copies the `profiles/` directory of the target repo entirely into the run directory (profile and its siblings `roles.yaml`, `gate-catalog.yaml`, `approval-policy.yaml`, `arch-policy.yaml` — they are anchored to the profile directory), truncates the profile copy to levels ≤ `state.wave` and passes it via `--profile`. Compromise named: gate judges by the copy that the runner writes; therefore runner records sha256 of each copied file into the ledger and verifies them against target before the call — mismatch = `stopped_gate` "projection didn't match the profile". Target state — `--upto <node>` flag for steward (neighbor request via ADR-ECO-006 filed by plan; until then — copy). Truncation by levels gives upstream closure (`_validate_edges` steward) and drops the `tasks` delegate — `check_completeness` skips delegates. Preflight `_step_authoring` (node declared in the profile) reads the **full** target profile; local GC-COMPLETENESS runner — **by levels ≤ `state.wave`**, otherwise it would stop every wave before W4 |
| S6 | **Edge-check in wave gate** (D4): for each wave node — check against approved foundations in base by pins; `PASS` required; `FAIL`/`PENDING` → `stopped_review` with findings (edge-check exit code 1 §8 — stop name taken from edge-check, no second one introduced), `ERROR`/impossibility (code 3) → `stopped_review` with `error_code`, no bypass. Results `_step_edge` writes to the **run directory** (CLI `--out`) and ledger (D12), not into the target worktree — otherwise `approve_node` would refuse on `is_dirty`; into the request branch evidence `workstreams/<ws-id>/evidence/edge-check/<node>.json` only the publication adapter places it on top of the request head (S7, D14–D16) |
| S7 | **Review of candidate-PR = edge-check publication** (edge-check D16, slice 3): evidence `.json` — code per `prose-paths.env`, the candidate won't get a scope-attestation (S7-run, finding 6). Approving review on candidate publishes edge-check with its own marker, when the changed paths ⊆ {node files of the request, **cascade `stale` files of the same commit**, **`00-discovery/*` for W1**, `evidence/edge-check/`}; otherwise — refusal before PR. `_missing_approving_review` counts the last review of any login = APPROVED — this also closes the ruleset. **Order for multi-node wave and retries**: runner assembles the request for all wave nodes (`start_request` + `extend_request`) **before** a single push, then one evidence commit by the adapter on top of the request head, `head_sha` of the request is **overwritten** to it (otherwise retry `_publish_candidate` would stop on an ancestor and `push -u` would refuse non-ff), then one review on that head. **Account prerequisite**: candidate/finalize author (`gh pr create` under the default process account) ≠ `ai-prosto`, otherwise neither edge-check nor attestation would give an approving review — forge doesn't approve its own PR. The candidate receives no paid model review; there's no saving on paid calls — edge-check is itself the paid call per node |
| S8 | **Finalize by agent on resume**: runner after candidate merge itself publishes scope-attestation on finalize-PR (`Ops.review` = `review-pr.sh`, prose-only, without model) and repeats `--approve-node` — there's no fourth pause per wave. Non-zero `Ops.review` code on finalize (6 — stop rule/budget, 2 — device, delivered CHANGES_REQUESTED) = "finalize stays with the human", not `stopped_review`; forge refusal on merge (code 4) — as today, to human |
| S9 | **Branch per wave** `spec/<ws>-behaviour-w<k>` (on reopen — new name `…-w<k>-r<n>`, S11: the previous branch already pushed, recreation would give non-fast-forward), created from base at wave k entry (`fetch` + `ops.switch_to(branch, base_ref)` — `git switch -C <branch> <start_point>`; not `ensure_branch`, which branches from current HEAD): base holds upstreams with envelopes, authoring agent's pins (`git hash-object` in worktree) will match base (and are still overwritten from the request snapshot via base in `_carried_text`). Separate branch per wave, not recreation of one: `push_branch` — regular `git push -u`, rewritten history of one branch would give non-ff; wave branch is pushed (needed for `source_sha` for S13 recovery on another machine). Source layer (`materialize-brief`) is put in the worktree of **each** wave anew from the ledger (op `materialize-brief` becomes per-wave), otherwise the wave gate would get GC-BRIEF-SOURCE. Dirty tree on entry — `stopped_dirty`, nothing silently overwritten |
| S10 | **Per-wave ops**: `branch-<w>`, `materialize-brief-<w>`, `author-<node>` (as today), `commit-<w>`, `gate-<w>`, `edge-<w>`, `push-<w>`, `candidate-<w>`, `finalize-<w>`; `_STOPPED_RESET_OPS` extended by range of current wave. `state.pr` (bundle-PR) in wave mode is empty; merge reconciliation outside runner keys on `candidate_pr` of the current wave request from ledger, not on `state.pr`, and leads to wave finalize, not to S8. S8 (authoritative gate) — after finalize W5 |
| S11 | **Reopen** (D2/D3) — explicit operator command `make behaviour-run ARGS='--run-id … --reopen <node>'`: `state.wave` = node level + 1, wave branch created from base (S9); **node file is deleted from worktree and its `author-<node>` is reset** — otherwise `_step_authoring` would skip the existing (approved) file and candidate would go over old bytes; node is re-authored, or, with `--reopen … --manual`, run stops at `stopped_author` with a prompt, and operator edits the file themselves; then standard wave gate and candidate over it (with `source_sha`); `_publish_candidate` cascades `stale` on lower nodes already in base (D2: their bytes are not touched). Further run proceeds by levels: each `stale` level — edge-check against the new upper version + candidate over **the same bytes** with recalculated pins (rewriting — author's decision, again `--reopen`). **Cost named**: reopening requirements = 4 repeated human merges (W2 itself + W3, W4, W5) |
| S12 | **Number of human acts** per bundle: 5 candidate merges (W1–W5) + approve tasks-spec = **6**. Today's minimum: 1 bundle-PR merge + 5 candidates (design+acceptance in one request, §I12 allows independent level nodes) + 1 approve = 7; S7-run 21.09 — 9 (six single-node candidates, one lost) |
| S13 | **Mode**: `authoring: waves` in run.json at start; run.json without field = old path (one bundle-PR, `spec-loop` recovers it from MERGED bundle-PR — in waves there's no bundle-PR, GitHub facts recovery for a wave run goes via candidate-PR of the last wave, branch `spec/<ws>-approve-*`). Default after two live runs — waves; old path removed in a separate item |

## 3. State Machine

### 3.1. Run

```
running ─ W1: branch-1 (wave branch from base) ▶ materialize-brief-1 ▶ author(charter) ▶ commit-1 ▶ gate-1 ▶ edge-1 ▶ push-1
        ▶ candidate-1 (edge-check publishes review) ▶ waiting_human_merge(wave=1)
        │ human merges candidate
        ▶ resume: finalize-1 (finalize-PR attestation + approve-node by agent) ▶ approved in base
        ─ W2 … ▶ waiting_human_merge(wave=2) ▶ … ─ W5 … ▶ waiting_human_merge(wave=5)
        ▶ resume: finalize-5 ▶ S8 (authoritative gate) ▶ deliver tasks-PR
```

Stops inside a wave — existing (`stopped_author`, `stopped_gate`,
`stopped_review` — incl. edge-check, `stopped_dirty`, `stopped_preflight`)
plus `stopped_stale` (§3.4). Op reset on resume — by
`_STOPPED_RESET_OPS`, range `commit-<w>`…`candidate-<w>` of the current wave.

`waiting_human_merge` carries `wave`. Merge of candidate from `stopped_*` before
the candidate step (class #522) is caught by reconciliation via `candidate_pr`
of the wave request (S10).

### 3.2. Node

Statuses — existing (`draft` → `approval_pending` → `approved`, `stale`
cascade). New is only the time of entry into base: with its own candidate.

### 3.3. Invariants

1. A level k node is authored only when all nodes of levels < k are `approved` in
   base and no bundle node in base is `stale`; nodes in `approval_pending`
   (open candidate) — "not yet approved", run stops at
   `waiting_human_merge`, not at `stopped_stale`.
2. `upstream_hashes` pins are computed over bytes of `approved` upstream in base
   (S9 makes worktree equal to base on upstream).
3. Node edge-check is performed against the same basis bytes that are pinned
   (edge-check D13).
4. No step deletes or rewrites nodes **automatically** (D2);
   `stale` — a marker; rewriting can only be done by the author with explicit `--reopen`.
5. Candidate is merged only by a human (`merge-pr.sh` refuses on
   candidate branches by glob `patterns.env`).

### 3.4. Reopen and `stopped_stale`

`stopped_stale`: there is a `stale` node in base below the top `approved` level.
Reached only via `--reopen` (S11) or by someone's candidate over the upper
node (e.g., operator raised it manually via `approve_node`). Exit —
by levels: for each `stale` level edge-check + candidate + merge +
finalize; authoring new levels and tasks delivery refuse while there is
`stale` (delivery already refuses today: `read_dag_state` → `DEBT_STATUS`).

## 4. Changes by Module

| File | Change |
|---|---|
| `governance/bundle_dag.py` | `levels(dag)` public (today `_levels` in `approve_node`); `dag_upto(dag, level)`; `check_bundle_composition(..., mode="waves")` — level prefix, empty composition when directory absent; test: union of levels = composition |
| `governance/runner.py` | wave mode: `state.wave`, `state.authoring`; per-wave ops (S10); `_step_branch` — wave branch from base (S9), `materialize-brief` per-wave; `_step_authoring` — only `state.wave` nodes, preflight by full profile; `_step_gate` — projection (S5), local completeness by levels; `_step_edge` (S6); `_step_candidate` instead of `_step_pr` (via API `approve_node` with `source_sha`); `resume` — reconciliation via wave `candidate_pr`, finalize on resume (S8); `--reopen` (S11); `stopped_stale` |
| `governance/approve_node.py` | `source_sha` in request and S4 mode (a–f); `_candidate_body` carries `run-id`; `head_sha` overwrite after evidence commit (S7); `_missing_approving_review` and `read_dag_state` unchanged; `levels` moves to `bundle_dag` |
| `governance/approval_ledger.py` | `start_request(..., source_sha=None)`; record form otherwise unchanged |
| `governance/policy_sources.py` | `wave_profile_dir(target_dir, profile, level, run_dir) -> Path` + sha256 copy verification (S5) |
| `governance/edge_check/` | slice 2 (coordinator: key D9, attempts D10, freshness §6.3) and slice 3 (publication D14–D16 + candidate review S7) — plan tasks of this spec; `edge_check.py` — CLI as today |
| `governance/task_bridge.py` | unchanged (refusal on `stale` already exists — `DEBT_STATUS`) |
| `governance/spec_loop.py` | pause messages name wave and candidate-PR; GitHub facts recovery for wave run (S13); `_APPROVE_NODE_HINT`/docstring about three boundaries — updated |
| `governance/console_model.py` | wave, edge-check status by nodes |
| `CLAUDE.md`, `README.md`, `docs/superpowers/specs/2026-09-09-tasks-supersede-contract-design.md` | §I12: wave request over run branch bytes (`source_sha`); table of human acts |

## 5. Failures and Their Names

| Situation | Outcome |
|---|---|
| Level upstream not `approved` in base (candidate open) | `waiting_human_merge` of corresponding wave |
| `stale` node in base below top approved-level | `stopped_stale` (§3.4); tasks delivery — refusal `DEBT_STATUS` as today |
| edge-check `FAIL`/`PENDING` | `stopped_review`, findings in `edge-findings.txt` (file is cleared on step entry — class #338) |
| edge-check `ERROR` / no reviewer / incomplete input | `stopped_review` with `error_code`; no bypass (D4) |
| profile projection doesn't match target (sha256) | `stopped_gate` "projection didn't match" |
| steward gate red on projection | `stopped_gate` |
| run branch dirty on wave entry | `stopped_dirty` |
| wave candidate merged by agent | `invalidated` §I12 |
| candidate merged by human before the candidate step | reconciliation via `candidate_pr` (S10) |
| candidate paths outside the declared surface | refusal before PR (S7) |
| signing policy unavailable / changed | per approval-policy spec |

## 6. Acceptance

1. Unit: levels from DAG; profile projection = truncation of original with bytewise-equal siblings; invariants 1–4 red without fix; request with `source_sha` reads node from branch commit, not from base; `read_dag_state` on incomplete base still returns `unresolved` (regression B1 round 2); retry `_publish_candidate` after evidence commit does not give non-ff; composition rule accepts level-prefix base on `--reopen` and on re-approval without `source_sha`, refuses on "gap" in levels.
2. §I12 stand (`tests/test_governance_approve_node.py`, real git, base without lower nodes): five waves → five human merges → tasks-PR; `--reopen requirements` after W4 → `stale` on behaviour-spec, design, acceptance → `stopped_stale` → re-approval by levels with edge-check → continuation; reopen did not rewrite any lower file (bytes compared).
3. Live acceptance: `spec-loop --brief` on a tiny subject in wave mode; evidence — number of human acts (expected 6), edge-check evidence and its review on each candidate, zero paid model reviews on candidates/finalize, zero node file changes after approval without `--reopen`.

## 7. Risks and Tradeoffs

- **Profile projection by copy** (S5): gate judges by the copy that the runner writes; sha256 verification keeps the copy equal to target, but the device still reads not target. Target state — steward flag; until then the tradeoff is named and measurable.
- **Edge-check is paid**: one call per node per wave plus retries on re-approval; PR review is not paid by model (S7).
- **Five pauses** instead of one; `spec-loop` hides them behind repeating the command.
- **Reopen is costly** (S11): cascade by levels = up to four repeated merges. This is the price of D2/D3 with the unchanged pin contract.

## 8. Out of Scope

- Addressable acceptance criteria (`bundle-docs-as-oracle`).
- Edge-check integration with disputatio (D18).
- `--upto` flag for steward — neighbor request via plan; §I12 pin contract change.
- Old path removal — after two live runs (S13).

## 9. Open Questions

None. D1 clarification signed 2026-09-22 (six acts, pin contract unchanged);
S1–S13 — spec decisions.
