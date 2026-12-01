# Stage 2b df-installer acceptance: live merge stop — 2026-11-04

Task 12 of plan `docs/superpowers/plans/2026-11-03-df-installer-stage2b.md`; spec B rev 10
`docs/superpowers/specs/2026-10-13-df-installer-design.md` §4.5 "Stage 2 acceptance", §5.4
(stop kind, `merge` state, "Boundary", "Second gate limit"). Workflow —
`.github/workflows/df-stage2-live.yml`; scenario — `tests/df/live_stand.py` (rows 10–12 —
Task 11, #687); proxy — `tests/df/gate_proxy.py` (modes `hold`, `drop_response`). Root
`df-precheck` rows without GitHub — CI `df-stage1`, job `stage2a` (Task 10, #686,
`tests/df/test_acceptance_root_roles.py`).

**Source.** Everything below is taken from artifacts of a single run —
[41784019134](https://github.com/andrei-shtanakov/devtools/actions/runs/41784019134)
(`df-stage2-live-macos-15`, `df-stage2-live-ubuntu-24.04`), launched by the owner on `master`
after merging #689. Facts not from artifacts are marked **(not from artifacts)** with the source. No secrets,
token values, key contents, or `response_nonce` in this document: machine user token named by type only.

**Result.** Both cells green: stand rows 1–12 — `pass` on macOS arm64 and Ubuntu x86_64;
provenance verified in both phases. Merge of **stop** kind executed by publisher through real
`df-precheck` live: head change with held `PUT` — verified refusal `head_changed` (row 11);
aborted `PUT` response — `done` through reconciliation, `merged_by` — App bot (row 12); in both
rows `PUT` above is exactly one. Candidate and finalize in 2b **not implemented** (stage 3), brief — refusal before part C (section 6). No findings against spec B rev 10.
Previous run 41773122578 failed due to stand defect (section 9).

## 1. Run

| | |
|---|---|
| run id (`workflow_dispatch`, `master`) | [41784019134](https://github.com/andrei-shtanakov/devtools/actions/runs/41784019134), attempt 1, launched 2026-11-04 06:12:41Z, outcome `success` |
| `master` head (`github.sha`) | `4ab390d8f8b40b89421f11506bbd7ad765e9aa96` (merge #689) |
| environment `df-stage2-live` approval | `andrei-shtanakov`, `approved` (run API approvals, **not from artifacts**); cells started 06:13:00Z |
| macOS arm64 cell (`macos-15`) | [job 126421875255](https://github.com/andrei-shtanakov/devtools/actions/runs/41784019134/job/126421875255), `success`, 06:13:00Z–06:16:41Z |
| Ubuntu x86_64 cell (`ubuntu-24.04`) | [job 126421874999](https://github.com/andrei-shtanakov/devtools/actions/runs/41784019134/job/126421874999), `success`, 06:13:00Z–06:16:35Z |
| run label (`<run_id>-<attempt>-<cell>`) | `41784019134-1-macos`, `41784019134-1-linux` |

Job times — run API (**not from artifacts**).

## 2. Provenance of the tested implementation

Same mechanism as in 2a (evidence 2a §2): fixture profile `root_world` from a single member
`devtools`, bare repo from the workflow checkout, verification before recording secrets (phase `install`) and
again before reading them (phase `stand`). In 2b `FIXTURE_FROM_CHECKOUT` is extended with the Task 5 tree:
`df`, 12 AST-closure modules `governance/act_precheck.py` and
`contracts/approval-branches/v1/patterns.env`.

| Check | macOS | Ubuntu |
|---|---|---|
| `source_sha` = `github.sha` = checkout `HEAD` | `4ab390d8f8b4…` | `4ab390d8f8b4…` |
| `fixture_sha` (fixture repo commit) | `d41f0e6367f97c52aff2822b2590bd523762a084` | `d41f0e6367f97c52aff2822b2590bd523762a084` |
| "path, blob" pairs for all `FIXTURE_FROM_CHECKOUT` paths are equal | yes, 65 pairs | yes, 65 pairs (same) |
| installed release | `d41f0e6367f9-macos-arm64-1` | `d41f0e6367f9-linux-x86_64-1` |
| `admin_digest` of administrative tree | `sha256:5a05e43b535214b1b55fa4cc5d52a6ee26bd15aa70c97f677b2c2367ad6404d2` | same |

`admin_digest` from `provenance.json` matches `precheck.admin_digest` in the evidence of each
`merge` response in rows 11–12: the verdict was issued by the same administrative tree that was
verified before secrets. Source: `live/<os>/provenance.json`, `live/<os>/summary.json`.

## 3. Stand and fixtures

- Stand via API: `andrei-shtanakov/df-roles-probe-private` (id 1439254596, private), default branch
  `master`. **Stand without ruleset** (R15-1); squash merge allowed (H7).
- Machine user — `betta-tester`; token type: **classic PAT (ghp_)** (H5; value not recorded).
- App — bot `df-probe-reviewer-ashtanakov[bot]`, installation 170589886 (key — H6). `self-check`
  in both cells: no issues, exactly one installation on repo 1439254596, permissions
  `contents: write`, `pull_requests: write`, `metadata: read`.
- Run records (fixture): `run-20261104T061329Z-094543b73fdef8ef` (macOS),
  `run-20261104T061339Z-1be205c95e8d9505` (Ubuntu). `products.toml` — fixture from stand variables.
- **Seed** (rows 10 and 12) — technical PR by machine user with `review/v1` manifest that
  machine user squash-merges itself. This is **not** a candidate acceptance and not a human act; it
  is needed so that the verifier's `load_history` sees `DeliveredRequest` g1 that the stop-PR references.
- Rows 4b, 11, 12: publisher `api_base` during the row — **non-standard API, proxy to
  api.github.com** (`gate_proxy` on `127.0.0.1`, root key `publisher.toml`), returns to standard after the row.

## 4. Rows 1–9 (2a repeat on 2b tree)

Row mechanisms and controls — as in evidence 2a §4. Only run numbers here.

| # | Row | macOS | Ubuntu |
|---|---|---|---|
| 1 | PR `brief/…`, `stand/…` from machine user | #27 (head `f9401e7`), #28 (`dc5bbaa`): opened, author `betta-tester`, repo 1439254596, base `master` | #29 (`42831b6`), #30 (`bd2ecf4`): same |
| 2 | `publish-review` and identical repeat | `done`, `review_id` 5764066474; repeat — same id, `replayed`; one review with marker | `done`, 5764067267; repeat `replayed`; one |
| 3 | `results/<key>.json` deleted, repeat | `done`, 5764066474, result re-recorded, one review | `done`, 5764067267, same |
| 4a | previous `head_sha` after push | `f9401e7`→`ee1797a`; code 2, `refused: pr_state` | `42831b6`→`b5182fc`; code 2, `refused: pr_state` |
| 4b | read→publish window | X `ee1797a`, Y `d5a06fa`; proxy held `POST …/pulls/27/reviews` (not expired), head became Y before release; `done`, `commit_id` X, 5764068464; review with marker on X — [5764068464], on Y — none | X `b5182fc`, Y `52ce2c9`; `done`, X, 5764069206; on Y — none |
| 5a | `read-token`, clone | repo [1439254596]; clone — code 0 | same |
| 5b | write with read token | push — code 128, "Write access to repository not granted … 403", no branch; `POST …/reviews`, `PATCH`, `PUT …/merge` — 403 "Resource not accessible by integration"; controls: push from same clone with machine user header — code 0; PATCH machine user passed; PR #31 `mergeable: false`, `PUT` with full token — **405** | same; conflicting PR #32, `PUT` with full token — 405 |
| 6 | token during read | 32 `ps` snapshots, 13 in read window (2.192 s); no `ps` errors; token — in no snapshots, publisher files, or `.git/config`; `/var/log/sudo-io` — directory absent; in window: `sudo … df-publish read-token`, `git … clone`, `git-remote-https`; controls: `request_id` in log, remote in `.git/config` | 48 snapshots, 20 in window (2.249 s); same otherwise |
| 7 | `df-exec` → `publish-review`; `df-review` → `merge` | both — sudo code 1, "no rule (password required under -n)" | same; command form adjudicated: control 0, request 1 |
| 8 | `merge` from `df-exec`: `brief/…`; `stand/…` | code 2, `refused: brief_precheck_unavailable`; code 2, `refused: ambiguous_kind`; sender uid 402 | same, uid 120 |
| 9 | cleanup | 7 PRs closed, 10 branches deleted, 0 remaining, 0 problems | 7 closed, 10 deleted, 0 remaining |

Row 9 in 2b also closes PRs from rows 10–12 (seeds, stop-PR). Seed commits and row 12 merge
remain in stand `master` history: `kept_on_default_branch` in `row9-cleanup.json` (section 10).

## 5. Merge rows 10–12

Dependencies: 10←1, 11←10, 12←1 (own seed `stand-<tag>-b`). Failed control —
"infrastructure", not PASS.

### 5.1. Row 10 — seed and stop-PR

| | macOS | Ubuntu |
|---|---|---|
| ws | `stand-41784019134-1-macos` | `stand-41784019134-1-linux` |
| seed: PR, head, merge commit (squash, machine user) | #33, `0b2ac47`, `5b46ca32c955` | #34, `57276fe`, `f38994113a72` |
| control: verifier `load_history` | `DeliveredRequest n1 g1` | `DeliveredRequest n1 g1` |
| stop-PR: number, branch | #35, `stop/stand-41784019134-1-macos-n1-g1` | #36, `stop/stand-41784019134-1-linux-n1-g1` |
| path (exactly one added file) | `workstreams/stand-41784019134-1-macos/approvals/stops/n1-g1.yaml` | `workstreams/stand-41784019134-1-linux/approvals/stops/n1-g1.yaml` |
| control: open, base, head | `open`, `master`, `6ad94da` | `open`, `master`, `10002a5` |

### 5.2. Row 11 — head change with held `PUT`

Proxy in `hold("PUT", …/pulls/<n>/merge)` mode. While `PUT` is held, machine user pushes a second
commit to the stop branch; after the PR head became new, the proxy releases `PUT`.

| | macOS | Ubuntu |
|---|---|---|
| head at request → after push | `6ad94da` → `047b885` | `10002a5` → `7a87d00` |
| control: head is new before release | yes | yes |
| proxy log (20 entries) | 5 installation token issuances, 1 `compare` of base `f389941`…`6ad94da`, `POST …/pulls/35/reviews` (attestation), review read, final PR read and `ref/heads/master`; `PUT …/pulls/35/merge` — **held**, not expired, GitHub response **409** | same for PR #36; `PUT` held, **409** |
| publisher response | code 2, `refused: head_changed`; attestation 5764078368 | code 2, `refused: head_changed`; attestation 5764078841 |
| identical repeat (through proxy) | code 2, `refused: head_changed`, `replayed: true` | same |
| `PUT` above for both requests | **1** | **1** |
| PR on GitHub | `open`, not merged | `open`, not merged |
| App bot attestations on old head | 1 (5764078368) | 1 (5764078841) |

Pre-check in response evidence: `version` `df-precheck/1`, `admin_digest` from section 2,
`revoke: ok`, `base_tip` `f38994113a72` (both cells), `trust_root` — `unavailable: no_binding`
(stage 3). The attestation on the old head survived the verified refusal — this is the behavior named in
"Boundary" §5.4: it attests the PR form at that head, not its merge.

### 5.3. Row 12 — aborted `PUT` response and identical repeat

New seed and stop-PR (`ws = stand-<tag>-b`). Proxy in `drop_response("PUT", …/merge)` mode:
forwards `PUT` upstream, waits for GitHub's response, and aborts the connection downward. Identical
request repeat — `settle_merge` (at most `RECONCILE_TRIES` = 4, while response is
`unknown: merge_not_confirmed`).

| | macOS | Ubuntu |
|---|---|---|
| seed: PR, head, merge commit | #37, `7283fbe`, `1245da0cdd15` | #38, `34cbe96`, `1e21a1438283` |
| stop-PR, head | #39 (`stop/stand-41784019134-1-macos-b-n1-g1`), `2195d02` | #40 (`stop/stand-41784019134-1-linux-b-n1-g1`), `9c10e0d` |
| proxy log | 21 entries; `PUT …/pulls/39/merge` — executed above (**200**), response downward **not delivered**; then PR read | 28 entries; two `compare` (see below); `PUT …/pulls/40/merge` — **200** above, not delivered downward; PR read |
| `unknown` responses before reconciliation | 0 (reconciliation converged on first request) | 0 |
| publisher response | code 0, `done`, `merge_commit` `4d904449e896`, `head_sha` `2195d02`, attestation 5764083482; `premise: app_merges_only_through_this_publisher`; not `replayed` | code 0, `done`, `merge_commit` `aff5eb9384cb`, `head_sha` `9c10e0d`, attestation 5764083914; same `premise` |
| identical repeat | `done`, same `merge_commit`, `replayed: true` | same |
| `PUT` above for all requests | **1** | **1** |
| PR on GitHub | `closed`, `merged: true`, `merged_by` = `df-probe-reviewer-ashtanakov[bot]` (Bot), head `2195d02`, `merge_commit_sha` = response | `closed`, `merged`, `merged_by` — same bot, head `9c10e0d`, `merge_commit_sha` = response |

`premise` in evidence — because `done` was established by reconciliation, not by the publisher's own 200 response to
`PUT` (guarantee prerequisite §5.4: App merges only through this publisher).

**Base tip shift live (Ubuntu).** Cells share the stand `master`. Between the first
pre-check of Ubuntu row 12 and its final read, the macOS cell merged its stop-PR #39,
and the base tip shifted `1e21a1438283` → `4d904449e896`. The publisher passed phase
`rechecked.1`: repeat `compare` `4d904449…9c10e0d` and repeat pre-check; in response
evidence `precheck_initial.base_tip` = `1e21a1438283`, deciding `precheck.base_tip` =
`4d904449e896`. The last one is considered deciding (§5.4).

Source: `live/<os>/row10-seed.json`, `row10-stop-pr.json`, `row11-head-change.json`,
`row12-seed.json`, `row12-dropped-answer.json`. Token revocation (`summary.json`
`tokens_revoked`): in both cells read token, full installation token and read tokens of both
ws — "revoked".

## 6. Merge kinds in 2b

| Kind | Where verified | Result |
|---|---|---|
| **stop** | live (rows 10–12, both OSes) and root CI (Task 10: `test_precheck_stop_through_the_chain` — publisher → sudo → entry → `act_precheck`, `allow`; control — stale generation `refuse`) | pass |
| **candidate** | — | **not implemented in 2b** (stage 3): publisher responds `refused: kind_unavailable_until_stage3: candidate` |
| **finalize** | — | **not implemented in 2b** (stage 3): `refused: kind_unavailable_until_stage3: finalize` |
| **brief** | live (row 8) | refusal before part C: `refused: brief_precheck_unavailable` |

Only stop kind is verified. Pre-check of candidate and finalize by publisher (binding, `EpochSource`,
credentials context of derived token, `bundle_dir`/DAG D16, merger identity,
`review_id` from delivery decision) — stage 3 item in `TODO.md`.

## 7. Result against §4.5 rows

| §4.5 row | Where | Result |
|---|---|---|
| 2a rows (OS refusals, sudoers, `SUDO_UID`, revoked release, `read-token`, review on head change, review repeat, same `request_id`, review reconciliation) | root CI (Task 14 2a) and stand, rows 1–9 | pass (stand, both OSes; root 2a rows — job `stage2a`, green in CI PR 2b, e.g. #677, #681, #686; not re-verified here) |
| head change: merge — refusal (server `sha`) | stand, row 11 | pass (both OSes): `PUT` with old `sha` — 409 GitHub, `refused: head_changed`, PR not merged |
| identical repeat: merge | stand, rows 11 and 12 | pass (both OSes): previous result `replayed`, `PUT` above is one |
| undefined outcome: merge reconciliation | stand, row 12 | pass (both OSes): aborted `PUT` response → `done` by reconciliation, `merged_by` — App bot, head = `head_sha` |
| `df-precheck` reads App key, publisher files, machine user token | root CI (Task 10) | pass: OS refusal, root control reads |
| `df-precheck` called not by publisher or with arguments | root CI (Task 10) | pass for `df-exec`, `df-review`, `df-publisher` with argument; **operator — `not_verified`** (section 8) |
| verdict not bound to request (head, nonce, digest), timeout, corrupted output | offline (Task 7, `tests/df/test_publisher_precheck.py`) and root CI (Task 10: gate 3 timeout) | pass: offline — refusal on different head, nonce, digest, other binding fields, corrupted and excess output, non-zero code; root — `precheck_failed: timeout` |

## 8. Root `df-precheck` rows (Task 10)

PR #686 (merged by owner, `91ac40c`), CI `df-stage1` job `stage2a` on both OSes: run
[41711022785](https://github.com/andrei-shtanakov/devtools/actions/runs/41711022785) (`ce9293c`)
and subsequent green runs 41720227010 (`0399fa1`) and 41728142310 (`c3f8ed7`, PR head). Junit —
43 cases per OS, the only non-pass — xfail operator. Data — from Task 10 report and CI logs
(**not from artifacts** of this run).

| Row | Ubuntu | macOS |
|---|---|---|
| reading App key, `publisher/*`, `perimeter/*`, machine user token | pass | pass |
| publisher memory (`/proc/<pid>/mem`; lldb `task_for_pid`), root control reads sentinel bytes | pass | pass |
| `df-exec`, `df-review`, `df-publisher` with argument — sudoers refusal | pass | pass |
| operator (`runner`) — sudoers refusal | **xfail `not_verified`** | **xfail `not_verified`** |
| `df-publisher` without arguments passes sudo | pass | pass |
| fd inheritance without `CLOEXEC` and variable | pass | pass |
| positive stop through the whole chain | pass | pass |
| entry does not go into sudo I/O log (+ enabled control) | pass | pass |
| git hang, gate 1: `unset: deadline` | pass (151 s) | pass (152 s) |
| stopped verifier, gate 3 and self-cleanup (`test_precheck_stopped_reaped_by_next_call`) | pass: client 200.10 s; young call spares; after 230 s reaped | pass: 200.02 s; same |

## 9. Known limits

- **Operator — `not_verified`.** The hosted runner image gives `runner` the rule `(ALL) NOPASSWD:
  ALL`, so sudoers refusal to the operator is not verified on it. The live stand also runs on
  hosted runners — in 2b this row remains `not_verified`; can only be verified on a host without
  such a rule.
- **Second gate limit** (spec §5.4, paragraph "Second gate limit", owner decision
  03.11, variant (c)). `command_timeout=180` is configured (from `sudo -l` capture), but no row
  demonstrates it triggering. It does not terminate a stopped command: sudo
  pauses along with it (both OSes, run 41673160363); git descendants in its session too.
  Publisher guarantee — gate 3 (`precheck_failed: timeout` via `PRECHECK_WAIT` = 200 s,
  no signals). Role remnants older than `REAP_AFTER` = 230 s are cleaned by the next `precheck serve`
  (`SIGKILL`); `doctor` shows them in `roles.precheck`. Stopped root `sudo` and zombies under it
  remain until manual `kill` or host restart.
- **Residual base tip window.** `PUT` pins only the head `sha`; GitHub does not allow pinning the base.
  Base tip shift between final read (`armed`) and `PUT` is unavoidable: the merge may land on a tip
  the pre-check did not see. This is bounded by the server `sha` and delivery facts verification per
  spec A ("Boundary" §5.4; review Task 8, S2). Shift **before** final read is caught by repeat
  pre-check — shown live (section 5.3, Ubuntu). Base branch change in the same window is caught after
  merge: `_merged_by_app` checks `base.ref`, merge to a different base — `unknown` (Task 8, M1).
- **Attestation survives verified refusal** ("Boundary" §5.4): after row 11 the old head
  retains a bot review; it attests the PR form at that head, not the merge.
- **Guarantee prerequisite** (§5.4): `done` by reconciliation only counts if App merges
  served repos exclusively through one publisher. Evidence of such `done` carries
  `premise` (row 12).
- **Stand without ruleset** (R15-1): "ruleset on plan" — trust repo, stage 3.
- **Trust root not bound:** `trust_root` — `unavailable: no_binding` in all `merge` responses;
  production `EpochSource` — stage 3.
- Power loss for SQLite perimeter — outside v1 (as in 2a).

## 10. Runs before green

**41773122578, attempt 1** (`91ac40c`, merge #686; 04:25:31Z–04:29:11Z, **not from artifacts** —
run API): both cells `failure`, code 2. Rows 1–9 — `pass` in both cells; rows 10 and 12 —
**"infrastructure"**: `ModuleNotFoundError: No module named 'steward'`; row 11 — "not executed (depends on 10)".
Cause — stand defect, not product: seed control
(`load_history` → `act_forge_http` → `steward.approvalfacts.v3`) runs in the stand process, and
the runner's `.venv` was built with `uv sync --frozen` without the `governance` group. Fixed in PR #689
(`uv sync --group governance`, stand import check before recording secrets, regression tests).
Artifacts: labels `41773122578-1-macos`, `41773122578-1-linux`.

**41773122578, attempt 2** — accidental restart on the same old commit `91ac40c`
(05:47:12Z–05:50:03Z, **not from artifacts**); failed the same way.

Stand trace (verified via API by controller, **not from artifacts**): seeds from both attempts
merged by machine user to stand `master` — attempt 1: #13–#16, attempt 2: #22, #24, #25, #26.
A seed is merged before the `load_history` control, so this is a normal plan trace (cleanup closes
PRs and deletes branches, seed commits remain). Other PRs from both attempts closed without merge.

## 11. App key incident

During H6 execution the App key was first saved as an environment **variable** in
`df-stage2-live` (plaintext), not as a secret. The owner moved it to Secrets
2026-11-04 04:23Z and deleted the variable. The value did not appear in this document. The plaintext key
was revoked by the owner as part of H8 (section 12).

## 12. Stand after the run; H8

Verified by the controller after the run via API (**not from artifacts**): open PRs — 0; branches —
only `master`. Stand `master` history: original commit `44bc505`, eight seeds from run
41773122578 (section 10), seeds from this run `5b46ca32c955` (#33), `f38994113a72` (#34),
`1245da0cdd15` (#37), `1e21a1438283` (#38) and row 12 merges `4d904449e896` (#39),
`aff5eb9384cb` (#40) — both `merged_by` App bot. Stop-PRs #35, #36 from row 11 closed without merge.

**H8 performed by owner 04.11** (**not from artifacts**: owner message; verification via API):
PAT `betta-tester` and App keys 5285716 revoked, including the key that was in the variable
(section 11); secrets `DF_STAND_APP_KEY`, `DF_STAND_MACHINE_TOKEN` deleted — environment
`df-stage2-live` has 0 secrets, only variables `DF_STAND_APP_ID`,
`DF_STAND_INSTALLATION_ID`, `DF_STAND_REPO_ID` remain. Item `@id:df-stage2b-stand-secrets-revoke` in
`TODO.md` closed. For the next live run, the stand is set up fresh (H5–H7).

## 13. After run: final branch review

Changes from the 2b branch final review — PR #688 (`fix(df): stage 2b final-review follow-ups`), merged
by owner 2026-11-04 06:21Z, merge commit `5da55b5` (**not from artifacts**: PR API). It was merged
**after** run 41784019134 (06:12Z–06:16Z) and changes `df/` (`doctor` — probe
`publisher.precheck`, `ps` cap in cleanup, one copy of strict-JSON): `df/doctor.py`,
`df/precheck_reap.py`, `df/publisher/precheck.py`, `df/publisher/request.py`,
`df/stage2_config.py`. Therefore the run proves the implementation at `4ab390d`, not at `5da55b5`.
`df/publisher/merge.py` #688 does not touch, but the pre-check client (`precheck.py`) and request parsing
(`request.py`) are on the merge path. Changes from #688 verified by PR CI (`df-stage1`: stage1 and `stage2a` on
both OSes, `ci`, governance — green); live stand not re-run on them.
