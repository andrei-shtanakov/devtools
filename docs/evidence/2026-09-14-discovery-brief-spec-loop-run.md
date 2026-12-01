# Live Acceptance E1 — `spec-loop --brief` on spec-runner#485

Date: 2026-09-14. Plan item: `TODO.md` `@id:spec-loop-brief-input` (E1 of the
"interview → implementation" plan, vault 2026-09-13). Plan: `docs/superpowers/plans/2026-09-13-discovery-brief-input.md`
(Task 8, live sequence). E1 code: devtools#219 (merge `e2aea14`).

## Summary

The full path was traversed: engineer-frame discovery → brief → `make spec-loop --brief`
→ bundle-PR with source layer → §I12 (6 nodes) → tasks-PR → owner approve →
`run --all --strict` to terminal result (4/4 tasks `success`, integration-PRs
#508, #509, #512, #513 accepted via `make accept-pr`). Execution cost per
spec-runner ledger: $49.23.

Pipeline artifacts (brief, bundle, tasks-spec, task code) were authored by agents
under gates. Manual acts of two kinds, both listed in the body: (1) boundaries
declared by the plan — brief approval, bundle merge, §I12, approve tasks-spec,
authorization of `conftest.py` fix; (2) operator interventions **outside** the plan's
boundaries — fix commits per terminal review findings on integration-PRs #509 and #512
and formatting of red-file TASK-001 (`tdd repair`). The second kind is the cost of
acceptance, not its norm; each case is named with sha.

Found and closed along the way (each finding — an issue/PR, not a workaround):

| finding | class | closure |
|---|---|---|
| source layer `00-discovery/` did not make it into commit S3 (target ignore rule) | defect E1 devtools | devtools#220 (force-add + fail-closed blob check) |
| 12 human merges on bundle (§I12 candidate + finalize) | process cost | owner decision → devtools#221 `@id:finalize-pr-agent-merge-default` |
| `--approve-node` without `AUTHORIZED_APPROVER_ACCOUNTS` invalidates the request | operator error | memory/runbook; extra candidate #492 |
| RED-absorption does not run `ruff format`; green red-file must not be touched | spec-runner class | spec-runner#507; cure via `tdd repair` |
| conftest-guard replaced `Popen` with a function — lazy `mcp` import in isolation was red | pre-existing test defect | spec-runner#510 → #511 (owner authorization) |
| review timeout 15 min on ~1000-line diff | instrument limit | retry passed; observation |
| `run_task` spawned wrong argv from what the simulator verified | major in task code | fix commit on #509 |
| E2E "lost stop": inverted predicate, attempt marker by DB size | major in task tests | fix commit on #512, mutant planting |
| discovery response text does not render (entries only) | discovery runtime observation | candidate for discovery inbox |

## Run Declaration

| | |
|---|---|
| Subject | spec-runner#485 "MCP: unify launch scope for run_task, stop and read tools" (source — owner plan 2026-09-14 + issue text) |
| Target repo | `andrei-shtanakov/spec-runner`; clean clone `devtools/out/live/spec-runner-e1` @ `0159103` (merge #489) |
| devtools | `master` @ `e2aea14` (merge #219 — E1 code) |
| discovery | `master` @ `5c6e52f`, working tree clean; vendored pin upstream `ee93092f` |
| Roles | interviewer — fleet agent (Claude, this session); stakeholder — repo owner; **answers transcribed by agent from owner's written plan and issue #485**, without LLM generation; customer-brief approval by owner = transcription verification |
| `DISCOVERY_HOME` | default `~/.discovery` (production); engineer-frame rehearsal — in scratch-home, not in evidence |

## Phase A — customer frame (completed 2026-09-14)

| | |
|---|---|
| session | `s-95dad36c2db3` |
| questions issued | 19 (full bank, 9 topics) |
| journal events | 40: 19 `question_asked`, 20 `answer_recorded`, 1 `answer_superseded` (NFR-03 reconciled with NFR-02: soak 20× — separate `slow` test) |
| envelope | `lifecycle: complete`, `gate: pass`, `readiness: ready`, exit 0 |
| brief | `out/discovery-briefs/spec-runner-485/discovery-brief-customer.md` |
| `brief_sha256` | `fa9c9935ea34d2c5918715e54ee55dbc42ed6fd38454cb3b79b78fd314bf8e17` (status: draft) |
| `journal_sha256` | `acab9a5d6459d14e490472cf269054a308b97b11179e8f23b5e9dbb8db4c5143` |
| independent lint (vendored gate devtools) | `PASS (0 errors, 0 warnings)` |
| content | G-01..03, P-01..03, J-01..03, FR-01..06 Must + FR-07/08 Should + FR-09 Could, NFR-01..03, CON-01..04, M-01/02, OUT-01..04, RK-01/02, Q-01/02 (architect, non-blocking), no conflicts |

Answers (transcript) — `answers/customer/*.yaml`; interview driver — scratch `interview.sh`
(status → answer by `next_action.question_id`, branching by exit code, not `&&`).

## Engineer-Frame Rehearsal (scratch, not evidence)

Scratch `DISCOVERY_HOME`, copy of customer-brief with `status: approved` for rehearsal only.
15 questions, 6 topics → `lifecycle: complete`, `gate: pass`, `readiness: ready`; vendored gate `PASS`;
`governance.brief_input.inspect_brief` accepted pair: `frame=engineer`,
`source_paths=['00-discovery/brief.md', '00-discovery/discovery-brief-customer.md']`.

**Discovery runtime finding (candidate for discovery inbox):** free `text` of answer does not
render into brief — only `entries`. Therefore feasibility verdict "ok" per Must-FR (GC-05:
id mentioned in body) cannot be given as prose; in the first run GC-05 failed on FR-01/02/05/06,
even though verdicts were in `text`. Solution: verdicts live in AP-records ("implements FR-NN").
Engineer frame promises verdict "ok / X / Q", but runtime gives only X/Q + other records.



## Phase B — engineer frame and spec-loop (completed 2026-09-14)

Customer-brief approval by owner (message in session) recorded in frontmatter:
`status: approved`, `approved_by`/`approver: andrei-shtanakov`, `approved_at: '2026-09-14'`,
`owner_role: product`; vendored gate PASS; `brief_sha256` (approved) —
`6e1ea895a81cdc94ac0ba1edbda8b0e82867baee5894106b3733890172d660a0`.

| | |
|---|---|
| engineer session (production `~/.discovery`) | `s-3725ab6f59e1` |
| questions | 15 (6 topics), exit 0: `complete` / `pass` / `ready` |
| engineer brief | `discovery-brief-engineer.md`, sha256 `7c8affdc50b560fa23145eca5bf1fd27a84ca82595814e1a2923eaf70b060921` |
| `journal_sha256` | `d1cbb43ad8d90d61c8d305108c7bc84fcf350fbe85c62d14ebb8d18af672a849` |
| E1 intake | `inspect_brief`: frame engineer, `source_paths` `[00-discovery/brief.md, 00-discovery/discovery-brief-customer.md]`, blobs `39e8c625…` / `4d7900d7…` |
| target checkout | clean clone `out/live/spec-runner-e1` @ `0159103` (merge #489) |
| command | `make spec-loop SUBJECT="MCP launch scope (spec-runner#485)" REPO=spec-runner ARGS="--brief …/discovery-brief-engineer.md --target-dir …/out/live/spec-runner-e1"` |
| run-id / ws-id | `mcp-launch-scope-spec-runner-485-20260914-4712d0` / `mcp-launch-scope-spec-runner-485-20260914` |
| ops | branch → materialize-brief (blobs = descriptor) → author ×6 (charter/requirements with BriefContext) → commit → gate-candidate (0 err) → push → pr → ready → review |
| bundle-PR | spec-runner#490, head `81c07d7` → fix `d6a1364` |
| review round 1 (ai-prosto, claude-opus-5) | request-changes: 1 major + 4 minor (+2 Copilot) — see reply in PR |
| review round 2 | **approve** on `d6a1364`; CI green (lint, typecheck, test 3.11–3.13, governance/gate, review-kit-integrity) |
| run status | `waiting_human_merge` — S7 per policy: merge by owner |

### Live Acceptance Finding — defect E1 (devtools), closed in a separate PR

Source layer was materialized in the working tree but **did not make it into commit S3**: spec-runner's `.gitignore`
holds `workstreams/*/spec/*` with carve-out only `!*.md`; subdirectory `00-discovery/`
is not under carve-out, `git add -- <bundle_dir>` skipped it silently, bundle-PR left without
the files whose blobs the charter pins (reviewer caught it as "source files missing from tree").
Fix: `RealOps.commit_paths(force_paths=…)` — `git add -f` file-by-file for source files, and
fail-closed blob check for source layer files in HEAD after commit (`stopped_author`, push does not go);
regressions — planting ops without `-f` and real git with target's ignore rule. In the live PR files
were added with `git add -f` in a fix commit, blobs matched charter pins.

### Other Round 1 Findings (valid, accepted)

- major: E2E FR-05 observed "second task not started", which is vacuous for `run --task`
  (single task, marker check only before it, `cli.py:1273`) — redefined to deterministic
  variant + two-outcome invariant.
- `spec_governance` representable by run-only flags `--strict/--no-strict`; `--profile` for `run`
  does not exist (reviewer was wrong on that half).
- lock file: `.executor-state.lock`, text `PID:/Started:`, not JSON; tracked `spec/.gitignore`
  not in tree; BEH-07(c)/DT-03 reference to foreign test removed.


## Phase C — bundle merge, §I12, tasks-PR, approve, execution (2026-09-14)

| step | fact |
|---|---|
| bundle-PR #490 merge | owner → `1c910dd` |
| `make spec-loop` (repeat) | merge reconciliation, S8 gate on `1c910dd` (0 error, 2 warn GC-STAGE), delivery failed as expected: DAG not approved |
| §I12, charter | candidate #492 (merge without `AUTHORIZED_APPROVER_ACCOUNTS` — request invalidated, operator error) → candidate #493 → finalize #494 |
| §I12, requirements | #495 → #496 |
| §I12, behaviour-spec | #497 → #498 |
| §I12, design | #499 → #500 |
| §I12, acceptance | #501 → #502 |
| §I12, decomposition | #503 → #504 (`480f000`) |
| ritual cost | 6 nodes × 2 PR = 12 human merges (+1 erroneous) — owner decision: finalize merged by agent by default, human finalize merge by config, trigger by command — devtools#221, `@id:finalize-pr-agent-merge-default` |
| approved charter | `status: approved`, version 3, source pins `discovery-brief`/`discovery-customer` preserved through approval |
| `make spec-loop` (repeat) | `completed`; tasks-PR #505 (draft): `spec/mcp-launch-scope-spec-runner-485-20260914-tasks.md` (4 tasks = DT-01…04, pin `decomposition: 8c3f26c2…`) + `workstreams/…/evidence/s8-gate-verdicts.jsonl` in one commit |
| review #505 | approve, 1 minor (S8 snapshot pre-approval — contract E0.6b, answered) → merged by wrapper → `d15be92` |
| approve tasks | owner in clone `out/live/spec-runner-e1`: `spec approve tasks` → v2, approved_by andrei-shtanakov 07:33:04Z |
| conform-approve | bridge → PR #506 (frontmatter: approved, validation pass) → review approve → merge → `ddcf7dd` |
| preflight | clone: ready (main checkout: FAIL prefixless-db — empty schema from 2026-09-12, not touched) |
| launch | `uv run --frozen spec-runner --spec-prefix=mcp-launch-scope-spec-runner-485-20260914- run --all --strict` in clone @ `ddcf7dd`, detached (start_new_session + caffeinate), log `out/live/run-485.log`, 11:37 local |

## Phase D — spec-runner execution (2026-09-14)

| task | facts |
|---|---|
| TASK-001 (DT-01) | run `559bb1c8`: attempts 1–3 → LINT_FAILURE (`ruff format --check` on red file; RED-absorption without format — **spec-runner#507**), $12.99, `on_task_failure: stop`. Cure: `ruff format` red + commit `be0195d` → `tdd repair --commit be0195d` (line `ef5fe283` → `f999517a`, red re-confirmed; commit without repair → `claim violated`). retry `e9b43e09` failed before repair; retry `065613d1`: green `1642f7c` green, review **timeout 15 min** → "review not_run", blocked (reviewer's partial fixes saved as patch); retry `ed8c229f`: green, REVIEW_FIXED (`5c5742a`), verify, done — 567 s; per ledger total 6 attempts, $22.36 (retry `ed8c229f` — sixth). Integration branch didn't open (checkout base over uncommitted reviewer fixes) → PR from task branch **#508** → `make accept-pr` |
| TASK-002 (DT-02) | run `cf4a1929`: 1 attempt, $11.06, RED → green → REVIEW_FIXED → done in 1298 s; merged into integration branch `spec-runner/run-20260914-152431` → integration-PR **#509** → `make accept-pr` |
| TASK-003 (DT-03, verify_first) | replay `tests/test_lazy_mcp_import.py` in worktree: exit 1 → classified `test_failure` → RED-authoring without `TDD_SELECTOR` ($2.23) → stop. Cause **pre-existing** (reproduced on `ddcf7dd` before TASK-001): conftest-guard replaces `subprocess.Popen` with a function, lazy `mcp` import in isolation fails `TypeError` — **spec-runner#510**. Detail evidence in state DB (`verify_evidence` id=1, commit `f60e32ad`) |
| #509 (TASK-002) review | round 1: major — `run_task` verified argv from `child_argv`, but passed the previous shortened command to `Popen` (fail-open on representable fields) + 3 minor + 2 Copilot; operator fix-commit `93a9037` (spawn == validated argv; refinement Q-01 through serializer; `Irreproducible` without values; end-to-end BEH-14), mypy clean, 3171 passed; round 2 — network timeout GitHub API; round 3 — approve, merge `2a5d61a` |
| #510 / #511 | owner authorized `tests/conftest.py` fix outside workstream: `_belted_popen` → `Popen` subclass with failure in `__init__`, regressions (signability, negative control, isolated `test_lazy_mcp_import.py` run); review approve without findings, squash-merge |
| TASK-004 (DT-04) | `run --task TASK-004 --strict` @ `2a5d61a`, run `f6a4ff7b`; attempt 1 — **timeout 30 min** (`task_timeout_minutes: 30`) in green, 11 files rescued to stash; attempt 2 started 17:38 |
| TASK-004, attempt 2 | green in 18 min, tests/lint green, review **REVIEW_FAILED** (`ready_file` without `spec_prefix` — real bug; coverage gap `publish_ready_file`/`clear_ready_file`) → stop |
| TASK-004, retry (`--timeout 60`) | run `597e8c32`: green with finding context, tests, REVIEW_PASSED, done in 652 s ($11.65 total) → integration-PR **#512** |
| #512 review, round 1 | major — "lost stop" predicate inverted, attempt marker = DB size (always non-empty) + 2 minor (BEH-26 without failure branches and README claim; false guard reference in BEH-27). Operator fix-commit `ed0a207`: `_outcome_after_stop` by ledger, outcomes (i)/(ii), soak by verdict (12/8 on 20 iterations), failure branches under `--change`, `_assert_fixture_agent`, README about `.executor-progress.txt`. Planting: unconditional `clear_stop_file` before pre-task check → immediate/survives/soak red; ready↔clear swap unobservable (microsecond window) |
| TASK-003, retry after #511 | run `2e426fd3`: verify-first of all three group files green (2/19/23 members), green confirmation, REVIEW_PASSED, done in 500 s → integration-PR **#513** |
| #513 (TASK-003) | accept-pr: approve, merge `f770cac` |
| #512 (TASK-004), rounds 2–3 | round 2: approve on `ed0a207`, but CI red — same race branch (b) BEH-26 (`TASK-999` returns `started`, since ready is published before task lookup); fix `de6aa14` — early exit with real child through `child_entry` with `exit 3`; full `-m "not slow"` 3195 passed rc=0; rounds 3–6 outcome — in line below |
| state | all four tasks `success`; total per ledger $49.23 (TASK-001 $22.36 / TASK-002 $11.06 / TASK-003 $4.17 / TASK-004 $11.65) |
| #512 (TASK-004), rounds 3–6 | rounds 3–5: "base moved" failure with live `origin/master` = verdict base — `merge-pr.sh` checks pin against GitHub `baseRefOid`, not updated without update-branch (**devtools#223**); `PUT /pulls/512/update-branch` → head `7bff651`, round 6: approve, merge `7d3def0` |
| terminal state | spec-runner master `7d3def0`; `spec-runner status`: 4/4 `success`, tasks-spec 4/4 DONE, `sync OK`; clone clean (5 runner rescue-stash — attempt remnants, work merged) |

## What the Acceptance Showed About the Pipeline

- E1 works end-to-end: source layer travels in bundle, charter pins survive §I12, tasks are derived from approved DAG, S8-verdict travels in tasks-PR (E0.6b), run resumes with the same button after each human boundary.
- Human acts — 17 (brief approval, bundle merge, 12 §I12 merges + 1 erroneous, approve tasks, conftest fix authorization) — the bottleneck is named and recorded as a decision (devtools#221).
- Instrument classes cost money: TASK-001 — 6 attempts ($22.36) due to #507 and review timeout; TASK-003 — $4.17 on pre-existing test defect (#510); TASK-004 — 3 attempts (30-min timeout, REVIEW_FAILED on real bug). None of the stops required a waiver.
- Operator errors in session: `AUTHORIZED_APPROVER_ACCOUNTS` not set (extra candidate #492); pipe swallowed pytest rc before push (twice); race branch (b) BEH-26 in my fix-commit (caught by CI and full run).
