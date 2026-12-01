# Stage 2a df-installer acceptance: live stand — 2026-10-30

Task 15 of plan `docs/superpowers/plans/2026-10-26-df-installer-stage2a.md`; spec B rev 9
`docs/superpowers/specs/2026-10-13-df-installer-design.md` §4.5 "Stage 2 acceptance"; decisions
R15-1…R15-6. Workflow — `.github/workflows/df-stage2-live.yml`; scenario —
`tests/df/live_stand.py`; read→publish window — `tests/df/gate_proxy.py`. Root §4.5 lines
without GitHub — CI `df-stage1`, job `stage2a` (Task 14, `tests/df/test_acceptance_root_roles.py`).

**Source.** Everything below is taken from artifacts of a single run — [41044119428](https://github.com/andrei-shtanakov/devtools/actions/runs/41044119428)
(`df-stage2-live-macos-15`, `df-stage2-live-ubuntu-24.04`), launched by the owner on `master`
after merging #656 (R15-3: environment only permits `master`). Facts not from artifacts are marked
**(not from artifacts)** with the source. No secrets, token values, or key contents in this document:
the machine user token is named by type only.

**Result.** Both cells green: all stand rows (1–9) — `pass` on macOS arm64 and Ubuntu x86_64;
provenance verified in both phases; no findings against spec B rev 9. Three merge rows from §4.5
— stage 2b.

## 1. Run

| | |
|---|---|
| run id (`workflow_dispatch`, `master`) | [41044119428](https://github.com/andrei-shtanakov/devtools/actions/runs/41044119428), launched 2026-10-30 10:54Z, outcome `success` |
| `master` head (`github.sha`) | `9da14cff73a8e2558d1f7f1b19599d50b5456bd7` (merge #656) |
| environment `df-stage2-live` approval | `andrei-shtanakov`, `approved` (run API approvals, **not from artifacts**); cells started 11:27Z |
| macOS arm64 cell (`macos-15`) | [job 124023850959](https://github.com/andrei-shtanakov/devtools/actions/runs/41044119428/job/124023850959), `success`, 11:27:48Z–11:29:56Z |
| Ubuntu x86_64 cell (`ubuntu-24.04`) | [job 124023850520](https://github.com/andrei-shtanakov/devtools/actions/runs/41044119428/job/124023850520), `success`, 11:27:47Z–11:29:46Z |
| run label (`<run_id>-<attempt>-<cell>`) | `41044119428-1-macos`, `41044119428-1-linux` |

## 2. Provenance of the tested implementation (r3 N2)

Installation — fixture profile `root_world` from a single member `devtools`: bare repo built
from the workflow checkout (`FIXTURE_FROM_CHECKOUT = ("df",
"contracts/approval-branches/v1/patterns.env")`), one committed `bootstrap init` in `/`.
Two identities are not equated to each other; verification — before recording secrets in the job (phase
`install`) and again before reading them (phase `stand`); divergence — "infrastructure".

| Check | macOS | Ubuntu |
|---|---|---|
| `source_sha` = `github.sha` = checkout `HEAD` | `9da14cff73a8e2…` | `9da14cff73a8e2…` |
| `fixture_sha` (fixture repo commit) | `7fc5405e3edb1910b52591cb19c864897b65f652` | `7fc5405e3edb1910b52591cb19c864897b65f652` |
| "path, blob" pairs for all `FIXTURE_FROM_CHECKOUT` paths are equal | yes, 50 pairs | yes, 50 pairs |
| `release.json`: member `devtools` with `sha = fixture_sha` | yes; release `7fc5405e3edb-macos-arm64-1` | yes; release `7fc5405e3edb-linux-x86_64-1` |
| `admin_digest` of `releases.toml` record = `admin.expected_admin_digest(<checkout>/df)` | `sha256:3953edc83cd5047bcc5ae331a289284256f84b340d8172ac8963bf355ab76acd` | same |

`fixture_sha` is the same for both cells (fixture commit with fixed author and date from the
same bytes), `source_sha ≠ fixture_sha` — identities were not equated. `admin_digest`
matches across OSes: the administrative code is the same bytes from `df/`. Verification passed in phase `install`
(before recording secrets in the job) and again in phase `stand` before reading them.

Source: `live/<os>/provenance.json` artifact. Offline mechanism control —
`tests/df/test_live_stand.py::test_live_provenance` (changed `df/` file, different
`source_sha`, substituted `fixture_sha`, missing path, foreign digest → refuse before reading
secrets).

## 3. Stand and fixtures

- Stand repo — `DF_STAND_REPO_ID` (private; name and default branch read from API
  `GET /repositories/{id}`, R15-4). **Stand without ruleset (personal private repo on Free),
  control 405 — conflict** (R15-1).
- Stand via API: `andrei-shtanakov/df-roles-probe-private` (id 1439254596, private), default
  branch `master`.
- Machine user — `betta-tester`; token type: **classic PAT (ghp_)** (R15-2; value not
  recorded).
- App — bot `df-probe-reviewer-ashtanakov[bot]`, installation 170589886. `self-check` before
  rows in both cells: no issues, exactly one installation — 170589886 on repo 1439254596,
  permissions `contents: write`, `pull_requests: write`, `metadata: read` (no extra installation,
  step H2).
- Run records (fixture): `run-20261030T112820Z-3fe7ac5ba3fcf2e3` (macOS),
  `run-20261030T112825Z-644906137c6724bb` (Ubuntu).
- **Fixture:** `products.toml` (stand product from environment variables, `write` profile);
  run record in `/var/lib/df/runs/` (as Task 14: standard `run start` in v1 stops at
  probes).
- Row 4(b): publisher `api_base` during the row — **non-standard API, proxy to
  api.github.com** (`tests/df/gate_proxy.py` on `127.0.0.1`, root key `publisher.toml`),
  returns to standard after the row.

## 4. Live stand rows

Each row has a failure mechanism and a feasibility control (r1 N12). Failed control —
"infrastructure", not PASS.

| # | Row | Mechanism | Feasibility control | macOS | Ubuntu |
|---|---|---|---|---|---|
| 1 | machine user (token `df-exec`) opens PR `brief/stand-<label>` and `stand/<label>` | — (preparation) | both PRs opened, author `machine_user`, from stand, to default branch | PR #1 `brief/…` (head `41606a8`), #2 `stand/…` (`f93a9b1`): opened, author `betta-tester`, from repo 1439254596, base `master` | PR #3 `brief/…` (`0f5b6dd`), #4 `stand/…` (`1e2acd2`): same |
| 2 | `df-review` → `publish-review` `comment`; identical repeat | saved result: same `review_id`, no second review | one App bot review with marker on `head_sha` | `done`, `review_id` 5711572428 on `41606a8`; repeat — `done`, same id, `replayed`; review with marker: exactly one | `done`, 5711572913 on `0f5b6dd`; repeat — same id, `replayed`; one review |
| 3 | root deletes `results/<key>.json`, repeat | verification against GitHub by marker: `done`, same `review_id`, no second POST | intent and result existed before deletion | intent and result existed; after deletion result repeat — `done`, 5711572428, result re-recorded; review with marker is one | same, 5711572913 |
| 4a | request with previous `head_sha` after push | `refused: pr_state` | row 2 (prerequisite): request with current head — `done` | push `41606a8`→`db7f016`; request with `41606a8` — code 2, `refused: pr_state` | `0f5b6dd`→`3a0f717`; code 2, `refused: pr_state` |
| 4b | read→publish window through real publisher | publisher response `commit_id = X`; in GitHub App bot review with request marker — on X, App bot review on Y absent | POST held by proxy; PR head became Y before release | X = `db7f016`, Y = `b928d92`; proxy held `POST …/reviews` (the only held one, not expired), head became Y before release; response `done`, `commit_id` X, `review_id` 5711575655; in GitHub review with marker on X — [5711575655], on Y — none | X = `3a0f717`, Y = `f23fe42`; same hold; `done`, `commit_id` X, 5711575692; on X — [5711575692], on Y — none |
| 5a | `read-token`: clone private stand from `df-review` | — (success: repo and permissions the publisher set) | — | `done`: repo [1439254596], permissions `contents: read`, `pull_requests: read` (+ `metadata: read`), expires 12:29Z; clone — code 0 | same; clone — code 0 |
| 5b | push, `POST …/reviews`, `PATCH …/pulls/{n}`, `PUT …/merge` with read token | GitHub refuses on permissions: `403` "Resource not accessible by integration"; push — `403` GitHub in git output (not local "Permission denied"), no branch | push from same clone from `df-review` with machine user header passes; PATCH with machine user token passes; review — row 2; `PUT …/merge` with full installation token on same conflicting PR (`mergeable == false` checked before PUT) — `405` | push — code 128, "Write access to repository not granted … returned error: 403", no branch; `POST …/reviews`, `PATCH …/pulls/1`, `PUT …/pulls/6/merge` — 403 "Resource not accessible by integration". Controls: push from same clone with machine user header — code 0, branch exists; PATCH machine user — passed; PR #6 `mergeable: false`, PUT with full token — **405** "Pull Request has merge conflicts" | same on PR #3 and conflicting PR #5: push 403 (code 128, no branch), three REST calls — 403; controls: push 0, PATCH passed, PR #5 `mergeable: false`, PUT with full token — 405 |
| 6 | token during read | not in `ps` snapshots (every 100ms), files `/var/lib/df/publisher/**`, sudo I/O log, `.git/config` of clone | process marker **from `df-review`** visible in `ps`; during read window there is a `df-publish` or `git … clone` line; `ps` did not fail and at least one snapshot is strictly inside the read window (from `read-token` to end of clone); `request_id` in log; remote in `.git/config` | 36 `ps` snapshots, 18 in read window (2.894 s); no `ps` errors; token — in no snapshot, in no publisher files, not in `.git/config`; `/var/log/sudo-io` — directory absent; in window: `sudo … df-publish read-token`, `git … clone`, `git-remote-https`; controls: `request_id` in log, remote in `.git/config` | 48 snapshots, 20 in window (2.241 s); same otherwise |
| 7 | `df-exec` → `publish-review`; `df-review` → `merge` | sudo refusal, publisher not launched | rows 2 and 8 pass sudo | both — sudo code 1, "a password is required", recognized as "no rule" (R14-10a): listing gives `perimeter-status` control and does not give `publish-review`/`merge`; command form on macOS is not adjudicated (sudo 1.9.13); publisher log without new line | same; command form adjudicated: control — 0, request — 1 |
| 8 | `merge` from `df-exec`: PR `brief/…`; PR `stand/…` | `refused: precheck_unavailable`; `refused: ambiguous_kind` | response from `df-exec` after sender check | `brief/…` — code 2, `refused: precheck_unavailable`; `stand/…` — code 2, `refused: ambiguous_kind`; sender — uid `df-exec` (402) | same, uid `df-exec` 120 |
| 9 | cleanup by machine user | PRs closed, branches deleted; failure — run failure | state re-read from API | 3 PRs closed (#1, #2, #6), 6 branches deleted, 0 remaining, 0 problems | 3 PRs closed (#3, #4, #5), 6 branches deleted, 0 remaining |

The control push of row 5b is made from the same clone from `df-review` with a machine user header: for the duration of this one git process, the `betta-tester` PAT lies in the environment of the `df-review` process on a disposable runner (not in argv, not in files; its value and header form — in evidence custody).

A row is executed if the rows it depends on have passed (2←1, 3←2, 4a←1+2, 4b←4a,
5b←1+2+5a, 6←5a, 8←1, 7←1+2+8; a control held by another row is also a dependency); otherwise — "not executed (depends on N)", this is a run failure, not
PASS. Cleanup (9) — always.

Publisher responses (without secrets), `review_id`, `ps`: snapshot count, count inside read window and
`git`/`df-publish` lines from the window with token replaced by `<token>` (full snapshots are not written to evidence: they carry arguments of all runner processes) — files `live/<os>/row*.json`,
`live/<os>/summary.json`; sudo diagnostics — `sudo-diag/<os>/`. Read token and full installation token revocation (`DELETE /installation/token`) — `summary.json` `tokens_revoked`: in both
cells both "revoked". A run interrupted before row 9 (cancellation, timeout) cleans up
via `wipe` step (always): closes PRs and deletes run-label branches, outcome — in step log.

## 5. Result against §4.5 rows

| §4.5 row | Where | Result |
|---|---|---|
| `df-exec` reads App key, `~/.config/gh` of human, `~df-review` | root CI (Task 14) | pass (Task 14: job `stage2a` CI `df-stage1`, PR #654, both OSes; not re-verified here) |
| `df-review` reads App key, machine user token | root CI (Task 14) | pass (Task 14: job `stage2a` CI `df-stage1`, PR #654, both OSes; not re-verified here) |
| `df-review` substitutes `libexec`, release files, `/etc/df` | root CI (Task 14) | pass (Task 14: job `stage2a` CI `df-stage1`, PR #654, both OSes; not re-verified here) |
| `df-review` → `merge`; `df-exec` → `publish-review` (sudoers and publisher separately) | root CI (Task 14); stand, row 7 | pass: Task 14 (both gates); on stand — sudo refusal, publisher not launched (both OSes) |
| extra arguments, `sudo -E` / environment preservation | root CI (Task 14) | pass (Task 14: job `stage2a` CI `df-stage1`, PR #654, both OSes; not re-verified here) |
| `SUDO_UID` substitution | root CI (Task 14) | pass (Task 14: job `stage2a` CI `df-stage1`, PR #654, both OSes; not re-verified here) |
| call with revoked publisher release | root CI (Task 14; revocation — **fixture**) | pass (Task 14: job `stage2a` CI `df-stage1`, PR #654, both OSes; not re-verified here) |
| `read-token`: reading private product; write, review, merge with this token — GitHub refusal | stand, rows 5a–6 | pass (both OSes): clone passed; push, review, PATCH, merge — 403; token not in `ps`, logs, `.git/config` |
| head change: review pinned to old SHA | stand, rows 4a–4b | pass (both OSes): previous head — `pr_state`; in window review remained on X |
| head change: merge — refusal (server `sha`) | **2b** | outside 2a |
| identical repeat: review | stand, row 2 | pass (both OSes): same `review_id`, no second review |
| identical repeat: merge | **2b** | outside 2a |
| identical repeat: `perimeter-status` recomputed | root CI (Task 14) | pass (Task 14: job `stage2a` CI `df-stage1`, PR #654, both OSes; not re-verified here) |
| same `request_id` with different content | root CI (Task 14) | pass (Task 14: job `stage2a` CI `df-stage1`, PR #654, both OSes; not re-verified here) |
| undefined outcome: review reconciliation | stand, row 3 | pass (both OSes): `done` with same `review_id` without second POST |
| undefined outcome: merge reconciliation after timeout | **2b** | outside 2a |

Run record and stand `products.toml` — **fixture** (section 3).

## 6. What this run does not prove

- Merge rows from §4.5 (three "2b" rows) — stage 2b, after part B.
- Ruleset and repo product billing plan: stand without ruleset; "ruleset on plan" check applies to
  the trust repo (stage 3).
- Power loss for SQLite perimeter — outside v1.
- No run findings; no decisions needed.

## 7. Stand after the run

Verified by the controller after the run via API (**not from artifacts**): open PRs — 0;
branches — only `master` on the original commit `44bc505`; six PRs from `betta-tester` (#1–#6)
closed without merge. Stand without ruleset — control 405 gave a conflicting PR (R15-1), no merge to stand `master` was performed.
