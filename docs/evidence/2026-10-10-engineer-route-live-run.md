# Partial live acceptance E2 — engineer route of Need stage (§11.8)

**Status: partial acceptance, E2 not closed** (owner decision 2026-10-10). Not executed
live: review of brief-PR and `make human-merge` with approval-request check by head SHA.
Brief-PR was merged via web UI. Remaining step — on the next real brief-PR, item
`TODO.md` `@id:spec-loop-need-brief-human-merge-live`; its result is added here, E2 closure
— as a separate change.

Dates: 2026-10-09/10. Plan item: `TODO.md` `@id:spec-loop-need-engineer-route`.
Spec: `docs/superpowers/specs/2026-09-15-need-stage-design.md` §11 (revision 7),
criterion — §11.8. Code: #571, #572, #573, #574 (route), #575 and #578 (acceptance
target list), #579 (adapter defect found by this acceptance).

## Run declaration

| | |
|---|---|
| subject | minimal CLI with `--version` (tutorial subject, chosen by owner) |
| target | `spec-loop-sandbox` → `andrei-shtanakov/spec-loop-sandbox` (public sandbox; from `contracts/acceptance-targets/v1/targets.toml`, not from fleet manifest) |
| stakeholder | `owner` = owner `andrei-shtanakov` (in chat) |
| SHA devtools | `ecf31ce` (master, #579 merged) |
| SHA discovery | `94c88cc` (master) |
| discovery home | `~/.discovery` (default, `DISCOVERY_HOME` not set) |
| approval policy | `andrei-shtanakov/approval-policy@12d198fb4db9ed6fbb1c5b00af308eeb31e4ec22` (`policy/approvers.env`) |

Why sandbox and not `DarkFactory-polygon`: polygon is private in a free organization,
ruleset listing returns 403, and the kill switch
(`governance/halt_gate.py`) honestly refuses `refuse_unknown`. Owner chose not to
change polygon's visibility or the kill switch, and selected a separate public sandbox (#578).

**Interview answers — in role, on tutorial subject.** Subject chosen by owner to verify
the chain, not for a product need. Content of each answer — owner: agent prepared a draft,
owner confirmed it in chat ("confirm all, send it"), and only after that went `discovery answer`.
YAML transcription and calls — operator (fleet agent devtools). This is a real stakeholder
answering in role, not agent self-interview. But not a real customer's need either.

## Chain §11.1.1

### 1. customer `--brief-only` → `brief_ready`

| | |
|---|---|
| run-id | `cli-version-20261009-9c3274` (ws `cli-version-20261009`) |
| session | `s-a12676b66515`; `journal.jsonl` — 38 events, SHA-256 `e71e598ed9156f7712499803e455e3a1f597c9e916865ea8760baecc9b60f621` |
| answers | 19, gate pass on each step, readiness ready |
| brief records | G-01…02, P-01…02, J-01, FR-01…03 (FR-01/02 Must, FR-03 Should), NFR-01…03, CON-01…02, M-01, OUT-01…02 |
| result | `status: brief_ready`, `completed_at 2026-10-10T06:02:13Z`; no branches, worktree or authoring (terminal status §11.2) |
| brief | blob `58ed5bcfba79783b73e7e160c3a7535a6291fbfc`, SHA-256 `53a32a46d49d3d0fc49eee841a4912c4ffce1133189b91994dafa0a308ed07d0` |

### 2. brief-PR — `make brief-propose`

PR `andrei-shtanakov/spec-loop-sandbox#1`, branch `brief/cli-version-20261009`,
head `4475e191620dfb10818fe4df272cdb5cf4654a2a`. Exactly two added files in
`workstreams/cli-version-20261009/spec/00-discovery/`: `brief.md` (same blob
`58ed5bc…`) and `approval-request.yaml` (`brief_self_hash
sha256:fc416eb1…`, policy pin `12d198fb…`, run/ws id).

First `brief-propose` attempts did not pass, and this turned out to be defects:

- **#579 (merged):** a missing GraphQL file returns rc 1 with `NOT_FOUND`. The
  `repo_file_fact` adapter treated this as fact unavailability and always returned "retry".
  Fixed: ABSENT only when all errors are `NOT_FOUND` on
  `repository.object.file` and value there is null. Test built on a recorded live response.
- **#580 (open):** target has no `human-merge-required` label, and `gh pr create`
  fails. brief-propose responds "retry" instead of a named refusal. Label created by agent
  under owner's account, by explicit owner instruction; PR was created after that.

**Brief-PR review.** Terminal review `review-pr.sh` on brief-PR was not run. PR has an
automatic `copilot-pull-request-reviewer` comment (COMMENTED): it says `brief_self_hash`
"does not match on standard hashing". This is an incorrect reading: the discovery self-hash
is computed on the brief without the `approved_content_hash` field, not on raw file bytes.
Match confirmed by `brief-approve` and engineer-preflight —
both verify the hash against vendored `contracts/discovery-approval/v1`. The separate "review"
step §11.8 was not executed live.

### 3. Merge by human

PR #1 merged **via GitHub web UI**, not by the command
`make human-merge ARGS='spec-loop-sandbox 1'`: `mergedBy andrei-shtanakov`,
`2026-10-10T09:17:10Z`, merge commit `8c1a226744012325e87ea1c9f961a358a28a62c1`.
Owner reported doing this accidentally. Per §11.3 p.6 this is a valid signing path:
evidence — forge fact (merger from policy, PR composition, base), not the merge tool.
`brief-approve` re-verified the act in full.

**Consequence for acceptance:** `brief/*` branch in `human-merge.sh` (approval-request
check by head SHA before merge, T50/T50a) **was not executed live**. It is covered by
tests on the forge stand and recorded `gh` responses. Branch `brief/cli-version-20261009`
on the forge was not deleted after web merge.

### 4. `make brief-approve RUN=cli-version-20261009-9c3274 PR=1`

```
{"at":"2026-10-10T09:17:10Z","by":"andrei-shtanakov","head":"4475e19","merge":"8c1a226","state":"MERGED"}
signed; next step:
  make spec-loop SUBJECT='minimal CLI with --version' REPO=spec-loop-sandbox ARGS='--need --frame engineer --new-run --ws-id cli-version-20261009-eng --stakeholder <role> --traces-to …/cli-version-20261009-9c3274/brief-approval/customer-brief.md --approval-pr 1'
```

Signed brief is at
`out/governance-runs/cli-version-20261009-9c3274/brief-approval/customer-brief.md`:
`status: approved`, `approver: andrei-shtanakov`,
`approved_at 2026-10-10T09:17:10Z`, `approved_content_hash
sha256:fc416eb13b977b1c89fcd2db19c2f612d81c05823c4af6d83e253dd840c17d8b`, blob
`8dc05439bb60080d4c379b8326cae6e20a1ac14e`.

### 5. engineer `--need` — to brief publication and E1

Command — the one `brief-approve` printed, with `--stakeholder owner`.

| | |
|---|---|
| run-id | `cli-version-20261009-eng-c67061` (ws `cli-version-20261009-eng`) |
| session | `s-cli-version-20261009-eng-c67061-e` (write-ahead id §11.4.5); `journal.jsonl` — 30 events, SHA-256 `2dfffd05b78aa666adacb4b4ecce764e3c628be7c50a3b3f6bba8959eafcb693` |
| `interview.approval` | pr 1, merge `8c1a226`, approver `andrei-shtanakov`, `act_policy_sha 12d198fb…`, `self_hash sha256:fc416eb1…` |
| `upstream_blob` | `8dc05439bb60080d4c379b8326cae6e20a1ac14e` (= blob of signed brief) |
| answers | 15, gate pass, ready; records S-01, IF-01, CON-01…02, AP-01…02, RK-01 |
| brief | `traces_to: [upstream.md]`; blob `da91226f616058cd0ce820a1a8777afece527bdc` |
| ops | `interview-start`, `interview-brief`, `branch-1`, `materialize-brief-1` — all `completed` |

**E1 completed.** `run.json` `brief`:
`source_paths [00-discovery/brief.md, 00-discovery/upstream.md]`,
`requirements_source 00-discovery/upstream.md`,
`source_blobs.discovery-customer = 8dc05439…` (matches `upstream_blob`, verification
§11.4.4), `discovery-brief = da91226f…`. Source layer materialized in target as
`workstreams/cli-version-20261009-eng/spec/00-discovery/{brief.md,upstream.md}`:
`git hash-object` gives the same `da91226f…` and `8dc05439…`.

**Authoring S1 not started.** Run stopped:

```
_step_authoring: …/spec-loop-sandbox/profiles/team-exp.yaml does not declare node 'design' — deliver updated profile to target via PR; profiles/ — authority-root, merge by human
spec-loop: run 'cli-version-20261009-eng-c67061' in status 'stopped_preflight' — button does not continue it; no hidden retries.
```

Sandbox has no `profiles/team-exp.yaml`. Per owner decision (2026-10-10)
the profile is not delivered for authoring: engineer brief publication, E1 and
source-layer materialization are sufficient. **This is a refinement of criterion §11.8, not
a claim that S1 was completed in full.**

## Negative controls

### K1 — manual signature without self-hash → preflight refusal

Input — copy of signed brief without the single line
`approved_content_hash: …` (diff — one removed line). Everything else as in the production
engineer call: `--approval-pr 1`, ws `cli-version-20261009-neg1`. Run went before the engineer
run, when for this pair (repo, subject) only the customer run in `brief_ready` existed.

```
spec-loop: prior run cli-version-20261009-9c3274 remains (brief_ready), discovery session: s-a12676b66515
spec-loop: operator_brief: signature is not honest (migration)
```

`make` exit code 2 (`spec_loop.main` returned 1), `out/governance-runs` list before and after matches.

(First K1 attempt had a diff of two changes: removed line plus an extra trailing newline.
It was redone to change exactly one line, and is not counted.)

### K2 — merged PR of invalid composition → preflight refusal `pr_files`

**Replacement approved by owner 2026-10-10.** §11.8 named the control as
"bundle-PR on `--approval-pr`". Tested live: **merged PR of invalid composition**,
not a real bundle-PR: there is no bundle-PR in the sandbox, because authoring S1 was not started.
A merged bundle-PR in `read_act` would reach the same composition check
(`brief_provenance.files_dir`): PR must change exactly the brief and request in one `…/00-discovery`.
An unmerged one would refuse earlier, `pr_not_merged`.

PR `andrei-shtanakov/spec-loop-sandbox#2`: changes only `README.md` (modified),
base `master`, head `ec6c67e91694fd80572950b275efa94e0fc9fba2`. Merged by
owner, `2026-10-10T10:29:02Z`, merge `cbd2e21092861292edbd0e0d704a9363deee813d`.
Agent account `ai-prosto` in the sandbox has only `pull` and cannot create or merge PRs.

**Attempt 1 — did not reach engineer-preflight, not counted.** Call matched the production
engineer call in everything except `--approval-pr 2` and new ws-id
`cli-version-20261010-neg2`:

```
spec-loop: --new-run is forbidden: run(s) with these (repo, subject) have already reached S1: --run-id cli-version-20261009-eng-c67061 [stopped_preflight]
```

`make` exit code 2 (`spec_loop.main` returned 1, `make: *** Error 1`). The engineer run for this pair has already passed S1, and
the prohibition on repeated workstream (`spec_loop.main`, before engineer-preflight) stopped the call.
`out/governance-runs` list and `~/.discovery/sessions` listing before and after match.

**Attempt 2 — counted by owner.** Differences from attempt 1 — only
`SUBJECT='minimal CLI with --version (neg2)'` (instead of `'minimal CLI with
--version'`) and ws-id `cli-version-20261010-neg2`. Signed upstream is the same
(`…/cli-version-20261009-9c3274/brief-approval/customer-brief.md`),
`--stakeholder owner`, `--approval-pr 2`:

```
spec-loop: target andrei-shtanakov/spec-loop-sandbox — from acceptance target list
spec-loop: pr_files: PR changes [('README.md', 'modified')] ≠ brief + request in one …/00-discovery
make: *** [spec-loop] Error 1
```

`make` exit code 2 (`spec_loop.main` returned 1, `make: *** Error 1`). What was observed:

- `out/governance-runs` list before and after matches, no new or changed files
  under it (`find -newer` from a marker set before the run);
- `ls -laT ~/.discovery/sessions` listing before and after matches, no files newer than
  the marker under `~/.discovery`;
- in the sandbox checkout after the marker only `.git` changed (from operator's `git status`).

Absence of changes in `~/.discovery` — **observation**. By itself it does not
prove that the discovery process was not called. That discovery was not called before
the refusal follows from code (below).

**Why changing subject and ws-id does not affect the check (per code `ecf31ce`).**

- `engineer_preflight(path, approval_pr, repo_slug, ops)`
  (`governance/spec_loop.py:399`) accepts only the signed brief path,
  PR number, `repo_slug` and facts port. `subject` and `ws_id` are not passed to it.
  `repo_slug` is taken from `resolve_repo_entry(…, args.repo, …)`, i.e. by
  `REPO`, not by subject.
- Inside: file read → `check_customer_upstream` →
  `brief_provenance.read_act(ops, repo_slug, approval_pr)`. `read_act` order:
  "merged" → base = default branch → `files_dir` (`pr_files`) → request →
  coordinates → hash → policy and mergers. `pr_files` refusal comes before any
  merger and policy checks.
- In `main` subject and ws-id before preflight are used only for run selection:
  `find_runs(repo, subject)`, the `--new-run` prohibition and search for wave or prior
  bundle-PR by branch name (`recover_wave_run_from_github`,
  `recover_run_from_github`). None of these steps call discovery. If something were found,
  the call would go to run continuation, not to preflight.
- The same text `pr_files: …` is output by the runner's engineer guard
  (`runner._engineer_guard`, same `read_act`). Therefore the conclusion "preflight was reached"
  relies not on the text itself, but on two facts. First: for the pair
  (repo, `'… (neg2)'`) there are no runs, `find_runs` is empty, and the call does not reach the runner.
  Second: the `spec-loop:` prefix is a `SpecLoopError` from `main`, while
  the runner guard prints via `_interview_stop` with prefix `_step_interview:`.
- `run_id` is generated (`spec_loop.py:1333`) and the ledger is created only after
  successful preflight. Discovery calls go through the runner port of an already-created run.

Ledger for the control was not touched.

## Caveats §11.8

- **Guarantee scope (Q5).** Approval provenance guarantee — only for
  engineer entry via `--need`. Engineer entry via E1 `--brief` does not give it
  (`TODO.md` `@id:e1-brief-engineer-provenance`).
- **Recovery limitation (discovery#63).** Before receiving the neighbor's response, loss of a
  successful `start` response makes the engineer run unrecoverable: continuation — via
  `--new-run` with repeated interview (§11.4.5). Accepted by owner 2026-10-08. Did not manifest
  in this acceptance.

## Defects found by acceptance

| | status |
|---|---|
| #579 — `repo_file_fact`: NOT_FOUND on missing file gave permanent "retry" | merged |
| #580 — brief-propose without target label: "retry" instead of named refusal | open |
| #576 — `HaltedError` from kill switch in spec-loop gives traceback instead of refusal with non-zero code, no run, no ledger | open |
| #577 — stale manifest: fallback to target list with misleading reason (minor review #575) | open |

## Summary

| criterion §11.8 | result |
|---|---|
| customer `--brief-only` → `brief_ready` | completed |
| brief-PR (`make brief-propose`) | completed (after #579 and label creation) |
| brief-PR review | not executed live (only automatic Copilot comment) |
| merge by human | completed via web UI; `brief/*` branch in `human-merge.sh` not executed live |
| `make brief-approve` | completed |
| engineer before brief publication and E1 | **E1 completed; authoring S1 not started** (`stopped_preflight`, no `profiles/team-exp.yaml`) — criterion refinement accepted by owner |
| K1: signature without self-hash | `operator_brief` refusal, no run |
| K2: merged PR of invalid composition | `pr_files` refusal, no run (attempt 2; attempt 1 not counted) |

Brief-PR review and `make human-merge` — **not a criterion refinement, but an incomplete part
of acceptance**. E2 remains open until their live execution on the next real
brief-PR (`@id:spec-loop-need-brief-human-merge-live`).
