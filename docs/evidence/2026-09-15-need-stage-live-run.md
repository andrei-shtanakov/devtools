# Live Acceptance E2 — `spec-loop --need` on spec-runner#480

Date: 2026-09-15. Plan item: `TODO.md` `@id:spec-loop-need-stage` (E2 of the
"interview → implementation" plan, prograph-vault 2026-09-13). Spec:
`docs/superpowers/specs/2026-09-15-need-stage-design.md` §9. E2 code: devtools#246
(merge `72ca635`).

## Run Declaration

| | |
|---|---|
| subject | Durable continuation checkpoint and evidence for run/call/attempt (spec-runner#480) |
| repo / target | spec-runner, `andrei-shtanakov/spec-runner` |
| run-id | `durable-continuation-checkpoint-evidence-20260915-4c2a3e` |
| ws-id | `durable-continuation-checkpoint-evidence-20260915` |
| frame / stakeholder | customer / `spec-runner-owner` (operator declaration, D3) |
| author_backend | disp (behaviour node authoring via disputatio document pipeline) |
| devtools SHA | `72ca635` (master) |
| discovery SHA | `9baf5d6` (branch `docs/refresh-baseline-grounding-decision`, differs from master only in `TODO.md`) |
| spec-runner SHA | `6bd1dc3` (master, clean, = origin) |
| discovery session | `s-63347ea83272`, `$DISCOVERY_HOME` = `~/.discovery` (default) |

Interview roles: content of all 19 answers — stakeholder `spec-runner-owner`
(owner, in chat); transcription to YAML and `discovery answer` calls — operator
(devtools fleet agent). Transcript not published (plan §2.4); hash — below.

## Need Stage — Call Codes

| # | call | code | lifecycle / gate / readiness | next_action |
|---|---|---|---|---|
| 0 | `start --frame customer --target andrei-shtanakov/spec-runner` | 20 | awaiting_input / — / — | customer.goals.01 |
| 1–17 | `answer` ×17 (goals.01–03, personas.01–02, jobs.01–02, functions.01–03, nfr.01–02, constraints.01–02, success_metrics.01–02, out_of_scope.01) | 20 | awaiting_input / pass / incomplete → **ready** after out_of_scope.01 | next bank question |
| 18 | `answer` (out_of_scope.02) | 20 | awaiting_input / pass / ready | risks.01 |
| 19 | `answer` (risks.01) | **0** | complete / pass / ready | {} |
| — | `status` (button repeat) | 0 | complete / pass / ready | — |
| — | `brief --out …/.brief.tmp` | 0 | complete / pass / ready | — |

Brief records: G-01…03, P-01…04, J-01…03, FR-01…09 (8 Must, 1 Should),
NFR-01…07, CON-01…08, M-01…07, OUT-01…10; gate findings — 0 on each step.

## `waiting_interview` Pause — No Branch and No Worktree

Between `start` (code 20) and button repeat after code 0:

```
$ git -C spec-runner branch --list 'spec/*' | wc -l   → 0
$ git -C spec-runner worktree list | wc -l            → 1   (main checkout only)
$ ls out/governance-runs/durable-…-4c2a3e/            → run.json (status waiting_interview)
```

Checked twice: immediately after `start` and right before the button repeat.
Branch `spec/durable-continuation-checkpoint-evidence-20260915-behaviour`
appeared only after brief publication (S1).

## Brief Publication and Source-Layer Descriptor

| | |
|---|---|
| SHA-256 transcript (`journal.jsonl`, 38 events) | `e24b6b2effdf3e4c256ba88ef11ec56dafcb3c81e727e48657ce0b99ae74d0d5` |
| SHA-256 `brief.md` | `bd826c29d31d4a186f11f2fa1c8944eac46bf5dfc12a84caa61328a686cf2285` |
| git-blob `discovery-brief` (descriptor) | `3f6e98075ebcf037371445458cc3a2cd752dd830` |
| `interview.completed_at` | `2026-09-15T13:55:51+00:00` |
| descriptor | `frame: customer`, `primary: 00-discovery/brief.md`, `source_paths: [00-discovery/brief.md]` |
| ops | `interview-start` completed (session_id), `interview-brief` completed (brief_blob), `branch` completed, `materialize-brief` completed (same blobs) |

Brief remains `status: draft` (D5); `generated_at` = session `created_at`.

## Run Progress After Brief Publication

S1 (`branch`) and materialize-brief completed in the same button call
as brief publication (ops in table above); then — node authoring.

## Authoring: Charter, Requirements (codex path) and Behaviour Node via disp

Charter and requirements authored via standard path (`author-charter`,
`author-requirements` — completed, exit=0, skipped=False, both with
`brief_context`). First disp call on the behaviour node gave two defects
on our side — both in code that had not been tested live before this run
(PR #203/#242, checkbox `behaviour-document-runner-residuals` deliberately
waited for a live run):

| # | stop | reason | fix |
|---|---|---|---|
| D-1 | `stopped_author`, disp code 2: `[agents]/[limits] unsuitable: missing required key agents.author.adapter` | `_write_disp_doc_config` wrote empty `[agents.author]`/`[agents.reviewer]`/`[limits]`, treating them as "neighbor defaults"; per SPEC-002 §3.2 `adapter`/`model` are required for both roles, `[limits]` — four required integers | devtools PR #248 (agent-merge `fc07867`): `ops.disp_agent(role)` — adapter/model from operator harness layer (author ← `AUTHOR_*`, reviewer ← `REVIEW_*`; claude → `claude_code`, codex → `codex`; codex without model — stop with reason before calling neighbor), `[limits]` — values from `docs/document-pipeline.md` example |
| D-2 | `stopped_author`, disp code 2: `working tree not ready for run: … untracked paths outside .disputatio/` (`00-charter.md`, `10-requirements.md`) | runner was passing neighbor the bundle uncommitted; neighbor's document-pipeline (§2) on first PROPOSING does `reset --hard` + `clean` and fail-closed rejects any foreign untracked path | devtools PR #249 (agent-merge `b29d797`): before first `run` (not before `resume`) runner commits bundle and E1 source-layer by same procedure as S3 (`_commit_bundle`) |

Both stops are honest: status `stopped_author`, reason in log, pins
`disp_slug`/`disp_anchor_dir` in run.json written before first neighbor call
(`beh-durable-continuation-checkpoint-evidence-20260915`,
`<run-dir>/disp-anchors`), pipeline directory not created by neighbor ⇒ retry —
again `run`, not `resume` (exactly one retry path, #204 p.3). Button
`spec-loop` on `stopped_author` refused (continues only on
`waiting_human_merge`/`completed`), continuation — `make behaviour-run
ARGS='resume --run-id …'` after each fix.

After D-2 (resume on master `b29d797`): commit `4fcee1d` on branch
`spec/durable-continuation-checkpoint-evidence-20260915-behaviour` — three
files (`00-charter.md`, `00-discovery/brief.md` with `-f`, `10-requirements.md`,
1717 lines); directory `.disputatio/pipelines/beh-durable-continuation-checkpoint-evidence-20260915`
created by neighbor — pipeline started.

### Behaviour Node via disp — Pipeline Facts

| | |
|---|---|
| slug / directory | `beh-durable-continuation-checkpoint-evidence-20260915`, `spec-runner/.disputatio/pipelines/<slug>/` (at neighbor untracked, not in bundle) |
| adapters | author `claude_code` / `claude-opus-5`, reviewer `claude_code` / `claude-opus-5` (operator harness layer, PR #248) |
| anchor P9 | `<run-dir>/disp-anchors/a5323a965ad7679c` — outside target tree, pin `disp_anchor_dir` in run.json |
| phases | IDLE → DOC_LOOP (14:43:38Z) → EXPORTING (`document_converged`, 15:21:25Z) → DONE; `exported partial=false` |
| doc-session | `doc-r1`, outcome `converged`; 2 rounds (anti-sycophancy: round 1 does not close on approve) |
| neighbor commits on branch | `95d54f4` "disputatio: round 001" (+1105), `c8c0473` "disputatio: round 002" (+72/−17) |
| node | `15-behaviour-spec.md`, 1160 lines, blob `5cb4398372028daa2c0d9f0823f06c09b84e0c9c` |
| runner op | `author-behaviour` completed, exit=0, skipped=False |

Then runner continued normally: `author-design` completed (exit=0; upstream pins
on requirements/behaviour verified by `git hash-object`), `author-acceptance`
started.

## S3–S6: Commit, Gates, Bundle-PR, Review

| | |
|---|---|
| S3 `commit` | completed; source-layer `00-discovery/brief.md` in HEAD verified by blob (`3f6e9807…`) |
| S4 `gate-candidate` | completed, exit=0 (profile `profiles/team-exp.yaml`) |
| S5 `push`/`pr`/`ready` | completed; **bundle-PR spec-runner#522**, head `a39e77cc262a8b163f1e32bd9ceeae093b899750`, base `6bd1dc3`, 7 files, +5348 |
| S6 `review` | **stopped_review** — "instrument did not complete" (D-3) |

| # | stop | reason | fix |
|---|---|---|---|
| D-3 | `stopped_review`, kit code 2: `diff exceeds what is supported in one run: 7 file(s), 447260 bytes (limits 30 / 400000)` | bundle of seven nodes exceeded kit's byte default; kit suggests raising the limit explicitly (`local.sh --max-diff-bytes`), but `review-pr.sh` did not pass the flag — no recovery path; S6 runner (`RealOps.review` without parameters) even more so | devtools PR #250 (harness path, **merge by human**): `--max-diff-bytes N`/`--max-diff-files N`, env fallback `REVIEW_MAX_DIFF_BYTES`/`REVIEW_MAX_DIFF_FILES` for S6 runner; one set to both kit calls (fingerprint and full run); limit source — in verdict header. Review #250 — from trusted tree (driver origin/master, head via `FLEET_ROOT`), 2 rounds, "no findings" |

Stop is honest: comment "instrument did not complete" on PR #522, status
`stopped_review`, ops `gate-candidate`/`push`/`ready` saved (head did not move).
Continuation after merging #250:
`REVIEW_MAX_DIFF_BYTES=500000 make behaviour-run ARGS='resume --run-id durable-continuation-checkpoint-evidence-20260915-4c2a3e'`.

### S6, Round 1 (dry-run with raised limit, before merging #250)

Dry-run review of #522 from driver at PR #250 head (`--max-diff-bytes 500000`,
nothing published): **request-changes** — 2 major, 3 minor, all with evidence
in spec-runner code, both majors verified against tree before fix
(`_acquire_run_lock` — only `cmd_run` without `--force`, `cli.py:217`;
three paid sites `cli_plan.py:170/660/797`). Bundle fix on PR branch —
commit `a90bcf2` (5 nodes, +369/−130; `upstream_hashes` chain recomputed
and verified; `gate-check --candidate` 0 error(s)). Decisions put into
bundle requiring owner review: run-start point in dispatcher for all paying
subcommands (incl. `retry`/`watch`/`run --force`);
`plan:interactive` — third site; three new stop reasons and ninth closure
kind `idle_timeout` (additive, with CHANGELOG note); `run_claude_async`
proposed for removal with public export (no production calls).
Continuation after merging #250: resume from `stopped_review` resets the
commit→review range — S4 on new content, push, fresh review.

### S6, Round 2 (after merging #250, head `a90bcf2`)

Resume from `stopped_review` on master `0898d88` with `REVIEW_MAX_DIFF_BYTES=500000`:
range commit→review reset, S4 `gate-candidate` completed (exit=0) on
new content, S5 push — #522 head `a90bcf2`. Review S6 ran but publication
failed on final head check (`gh` GraphQL —
`dial tcp … i/o timeout`) → `stopped_review` "instrument did not complete", paid call verdict
lost (network incident, not circuit defect; retry via
`--dry-run --write-verdict` → `--use-verdict` to prevent second network failure
from losing the call). Round 2 verdict published from ai-prosto:
**request-changes** — 1 major (Q-12: `spec-runner reset` deletes DB with
open calls index without audit → open call repeats silently; verified:
`cli_info.py:568` `cmd_reset` → `state_file.unlink()`), 4 minor (exit
inventory for `run`, AC-30 and lock, label BEH-07 in charter/requirements,
task-history/audit-log vs SSOT #478). Five round 1 findings closed and
not repeated. Verdict header carries raised limit fact
(`--max-diff-bytes 500000 (flag)`). Round 2 fix — on PR branch (subagent).

Round 2 fix — commit `59a45a8` (6 nodes, +398/−172; `upstream_hashes`
chain 9/9 verified; `gate-check --candidate` rc=0), pushed manually
(S5 on resume — no-op). Bundle decisions requiring owner review: Q-12 —
two-branch start procedure (without `last_run_id` in DB, open calls rise from
store by new workstream index; `reset` does not become a paying subcommand);
`run` exit inventory — 16-row table, `RUN_STOP_REASONS` — six values, governance
gate — fourth start guard; `dry_run` — separate closure kind; `error_<kind>`
family (beyond findings: without it the "stop-reason outside dictionary — serialization
refusal" rule would crash closure on a regular failed run);
task-history/audit-log — in bundle as run slices via BEH-23 → AC-21 →
DT-13. Round 3 — dry-run with `--write-verdict`, publication `--use-verdict`.

### S6, Round 3 (head `59a45a8`)

**request-changes** — 1 major: closure kind not defined for paying
subcommands outside `_run_tasks_inner` (`retry`, `watch`, `doctor`, `plan`,
`review-pr`, `tdd *`, `budget authorize`, `restore`) — direct consequence
of round 1 decision (run-start in dispatcher for all paying subcommands) and
round 2 inventory built only for `run`. Inventory grew per round —
round 4 makes it complete upfront: all exits of all subcommands
`PAYING_SUBCOMMANDS` plus the general rule for deriving kind from handler outcome.
Five round 2 findings (1 major + 4 minor) closed and not repeated.

Round 3 fix — commit `bef9887` (5 nodes, +376/−41; chain 9/9; gate
rc=0), pushed. Inventory rebuilt for all ten paying subcommands
(`run` — three sites outside previous boundary; other nine — 56 sites
with file, line and outcome; `restore` — from design, subcommand not in tree
yet). Design §6.3 — general rule for deriving kind on unreported reason:
`completed` given only by the one cell "code 0 and work done";
`RUN_STOP_REASONS` does not grow, `CLOSURE_KINDS` grows (twelve
closure-only reasons). New BEH-46 (46 scenarios), AC-27, DT-10.
Owner uncertainty: `watch --tui` — daemon-thread sites report reason via
process-wide `RunContext` (new wiring, symmetric to `run --tui`).

### S6, Round 4 (head `bef9887`)

Diff grew to 534,863 bytes — kit refused on my own 500,000 limit before
the paid call (fp-mode), retry with `--max-diff-bytes 700000`.
**request-changes** — 1 major (`restore` checks open calls only by
the recoverable `run_id`, while FR-02 requires namespace-wide:
restore of an earlier run would silently repeat an open call of a later run), 3 minor
(classification of rc 2 for `plan --gated` as infrastructure_error; `evidence
close-call`/`purge` change continuation-state but are outside `PAYING_SUBCOMMANDS`;
BEH-05 recipe with actual `claude` name blocked by existing guard
`_no_real_agent_calls`). Round 3 exit inventory accepted.

Round 4 fix — commit `95ebf36` (chain 9/9; gate rc=0), pushed; PR diff —
7 files, +6539. Decisions: restore check namespace-wide by workstream index,
Q-12 branch discriminator — meta `continuation_index`
(`local`/`restored`) instead of `last_run_id`; open calls /
continuation-state path table — design §2.6 (15 rows, one place); rc 2 for `plan
--gated` → `spec_governance → policy_refusal`, interactive cycle without
stage → `no_ready`; `evidence close-call`/`purge` — in `PAYING_SUBCOMMANDS`;
guard `_no_real_agent_calls` moves to one name `paid_call._spawn`.
Owner uncertainties: restore of an earlier `run_id` refuses even without
an open call from a later run (rollback to early checkpoint closed as
operation — "different owner decision — one flag and one branch", §7.2);
two simultaneously live directories with the same `workstream_key` — FR-02 limit,
not closed; guard move changes harness test behavior.

### S6, Round 5 (head `95ebf36`)

First run killed by system due to OOM before verdict (paid call not lost —
no verdict file); retry detached. **request-changes** — 2 major high
confidence (`run` inventory misses path "task not done, stop not triggered" →
default `completed` on exit≠0; `error_<kind>` family keyed on non-existent kind
`infrastructure` — in tree's `ERROR_KINDS` there is `instrument`),
1 major medium (closure reasons for DT-09/DT-12 without edge to DT-10),
3 minor (kind vs reason in BEH-11/42, AC-08/38; paying subcommand count;
DT-02 edits file owned by DT-14). Five S6 rounds: each fix closes round
findings and opens 1–2 majors in next round in the same zone —
closure taxonomy §6.3. Decision on continuation — to owner.

Owner decision (2026-09-16): one round with mandate for simplification, hard
stop after it. Round 5 fix — commit `57fe973` (597/−810; full PR diff
6539 → 6326 insertions; chain 9/9; gate rc=0), pushed. Closure model:
five kinds (`completed`, `refused`, `failed`, `interrupted`, `crashed`),
one function from exit code and work outcome in dispatcher `finally`;
`reason` — free string; `note_stop`, `error_<kind>`, `CLOSURE_KINDS`
by stop-reasons, closure-only reasons and both site inventories deleted;
`RUN_STOP_REASONS` does not grow. Three distinctions lost (named in design,
FR-07, BEH-46): rule refusal vs instrument failure for subcommands without
attempts; code 1 vs 2 (stays in `exit_code`); timer vs "nothing to do".
Incorrect `status` on early stops — "Out of scope" as an explicit string.

### S6, Round 6 (head `57fe973`) — hard stop

First run: reviewer (`harness-claude`) exited with code 1 without verdict
(subscription spend limit; owner raised limit), retry. **request-changes**
— 1 major (kind `interrupted` not derivable from "how handler exited": in tree
SIGINT/SIGTERM do not terminate handler — `_signal_handler` in `main()` only
sets a flag), 3 minor (`error_kind` for gate refusal — `policy`, not
`hook_failure`; BEH-46 misses `watch` with red pre-run validation;
prose references to upstream node blobs outdated). Five major zones of
previous rounds closed: simplification worked — only one narrow mechanical
question remains. Per owner decision — stop; PR #522 in
request-changes, run `stopped_review`.

Owner decision: one targeted micro-round (four findings, no redesign).
First run of fixer subagent failed on monthly subscription spend limit
(owner raised it); retry — commit `3907996` (chain 9/9; gate rc=0),
pushed. Decisions: `interrupted` — variant (a), dispatcher reads
`executor._shutdown_requested` as third fact (caveat:
stop-marker does not go there; FR-07 and §6.3 p.(3) narrowed to "timer
or stop-marker"); `error_kind` for gate refusal — `policy`; `watch` with red
pre-run validation — in `completed` BEH-46 list; prose blob references
replaced with frontmatter reference. Round 7 — dry-run with `--write-verdict`.

### S6, Round 7 (head `3907996`) — stop

**request-changes** — 2 major (both in open calls / Q-12 zone, not closure:
`continuation_index: local` marker written by `RunContext.start()` before
the open calls procedure reads it — branch (2) after restore is unreachable;
procedure declared for `retry`/`watch`, but the only named site —
`_run_tasks_inner`, which they do not go through), 1 minor (acceptance references
removed note to upstream). Four round 6 findings closed; closure zone (§6.3)
no longer produces findings.
Owner decision 2026-09-16 — stop and hand off (see "Result" below).

### S6, Round 8 (after session resume 2026-09-17, head `2fec3f8`)

Owner decided to continue with a targeted fix of exactly three round 7 findings.
Fix — commit `2fec3f8` (decisions go wider than the two findings: `start()`
marker `continuation_index` no longer written there, set by the procedure itself on
successful branch (2); new named landmark `cli._run_start_gate` — shared
point for `run`/`retry`/`watch`, three sites). Chain 9/9, gate rc=0,
pushed. Three round 7 findings closed by fix (both major open calls zones
and minor outdated reference in acceptance); review returned to the same zone
with new finding: **request-changes** — 1 major high
confidence (rule "any later workstream run without open calls → `needs-human`
refusal" from round 4 makes the documented recovery path unreachable:
the door `evidence close-call` itself, which closes an open call, creates a later run
without open calls and thereby permanently blocks restore — BEH-09/AC-08
meanwhile claim that after close-call restore applies; internal contradiction
of three nodes), 1 major medium confidence (`restore` writes its run-start
to index before its own checks — falls under its own refusal rule), 2 minor
medium (`doctor` in ephemeral scratch project; guard move does not name
the failure type). Total eight S6 rounds, three major zones in turn: sites/lock
(1–2), closure (3–6), open calls (2, 4, 7, 8). Decision on continuation —
again to owner.

### Owner Edits and Manual Merge of #522 (2026-09-17, after round 8 — WITHOUT confirming review round)

Round 8 gave four findings: 1 major high confidence (round 4 rule
blocks restore through its own door `evidence close-call`), 1 major
medium confidence (`restore` writes its run-start to index before its own
checks — falls under its own rule), 2 minor (`doctor` in ephemeral
scratch project; guard move does not name failure type).

Owner worked ONLY on the round 4 rule finding themselves (commits
spec-runner `4104711` "exclude evidence close-call/purge from rule 'later run without open calls blocks restore'" and `d6f11c5`
"recompute upstream_hashes") and merged **spec-runner#522** directly from
GitHub (`973081b`, `mergedBy: andrei-shtanakov`) — bypassing S7 runner and
bypassing terminal review of these two commits. Three round 8 findings —
major medium confidence about `restore` and both minors — remained
unresolved; full text — in ai-prosto verdict on spec-runner#522
(head `2fec3f8` — that is round 8; previously here was erroneously `95ebf36`,
round 5 head). This is NOT an additional terminal review round — S6 round count
stays at eight (§ above). Fate of these three — section "Round 8 Leftovers: Follow-up 2026-09-18" below.

### D-4: resume from `stopped_review` did not reconcile out-of-band merge

Runner was in `stopped_review` (S6 red, op `review` = `started`).
Reconciliation "PR already `MERGED`" existed only for
`waiting_human_merge`/`stopped_merge_refused` — from `stopped_review` `resume`
would reset `commit`→`review` and try `push_branch` on a branch that
GitHub already deleted (`--delete-branch` at merge) — uncaught error.

| # | reason | fix |
|---|---|---|
| D-4 | "PR MERGED" reconciliation did not cover `stopped_gate`/`stopped_review`/`stopped_author` | devtools PR #253 (agent-merge `ce24cb8`, 4 review rounds): shared `_reconcile_pr_merged_out_of_band`, short-circuit in `advance()` on `op "merge" == completed` (covers non-terminal S8 failure too), `state.base_ref` from PR facts, dirty tree guard before transitioning to S8 (same as `task_bridge.deliver_for_run`) |

Resume after merging #253 (`make behaviour-run ARGS='resume --run-id
durable-continuation-checkpoint-evidence-20260915-4c2a3e'`, master
`ce24cb8`): reconciliation triggered on first attempt — `merge`
recorded (`merged=True`), `sync-default`/`gate-authoritative`
ran (exit=0) without replaying `review`/`push`/`commit`. **Run
`durable-continuation-checkpoint-evidence-20260915-4c2a3e` — `completed`.**

## Result

| §9 spec requirement | Fact |
|---|---|
| one `spec-loop --need --frame customer --stakeholder <role>` run on a real subject with a real stakeholder | done: spec-runner#480, stakeholder `spec-runner-owner`, 19 answers via `discovery answer` outside spec-loop |
| `waiting_interview` pause without branch/worktree/authoring; button repeat → `brief` → S1 per E1 | done (sections above: 0 `spec/*` branches, 1 worktree; descriptor, blobs) |
| devtools/discovery SHAs, session id, call codes, brief and transcript SHA-256 | recorded |
| stakeholder role, source-layer descriptor | recorded |
| bundle-/tasks-/approval-PR numbers, approved tasks-spec | **bundle-PR spec-runner#522** merged (`973081b`); **run `completed`** (S8 authoritative gate exit=0 on master); tasks-/approval-PR — **not yet created**, separate step `make behaviour-tasks` (E1 path) |
| `behaviour-document-runner-residuals`: disp used, `disp_slug`/`disp_anchor_dir` in evidence | done (section "Behaviour Node via disp"): pipeline converged in 2 rounds, node exported, pins in run.json |

Need stage, path to S5 and final bundle merge ran to completion.
Terminal bundle review took eight rounds (major zones alternated: sites
and lock → closure taxonomy → open calls procedure); seven closed by
subagent fixes on the PR branch, each with green `--candidate` gate
and verified `upstream_hashes` chain (commits `a90bcf2`, `59a45a8`,
`bef9887`, `95ebf36`, `57fe973`, `3907996`, `2fec3f8`). Round 8 closed
partially: owner by commits `4104711`/`d6f11c5` handled only 1 major high
confidence out of four findings and merged PR manually, bypassing S7 runner
and terminal review of these two commits — major medium confidence about
`restore` and 2 minors remained unresolved (ai-prosto verdict on #522,
head `2fec3f8`); addressed 2026-09-18 — two of three closed (#524/#526),
third (`doctor`) not closed, section below. Four devtools defects found
by live run, fixed and merged: #248, #249 — agent-merge; #250 — harness,
owner merge; #253 (merge reconciliation outside S7) — agent-merge, 4 review rounds.

By the letter of §9 spec, E2 acceptance is NOT complete: `waiting_human_merge`
not passed by runner (PR merged by human bypassing S7), tasks-/approval-PR
not created, no approved tasks-spec. What was proven by live run: Need stage
works from `start` to published brief and materialize without manual intervention;
disp authoring converges; S3–S6 (with found and fixed defects #248/#249/#250)
and S7/S8 reconciliation (after #253) bring run to `completed`. Checkbox
`spec-loop-need-stage` **remains open** — decision on its closure (including
decision to accept §9 as partially done) — to owner, as was recorded earlier
in this document. Three round 8 findings that were unresolved at #522 merge time
were addressed 2026-09-18: two closed (#524/#526), third (`doctor`) **not
closed** and moved to spec-runner#525 — section below. Next step regardless
of that decision — `make behaviour-tasks ARGS='--run-id
durable-continuation-checkpoint-evidence-20260915-4c2a3e'` (draft
tasks.md-spec from merged bundle, approve — human, §I12, node by node).

Pipeline lessons (not for this run): a 6.3k-line bundle in one disp pass —
beyond what terminal review confirms in a reasonable number of rounds;
kit limit had to be raised three times (default 400k → 500k → 700k during
run → 800k to continue). Candidate for plan: behaviour node size limit or
splitting into multiple PRs — separate TODO item per owner decision. Second
lesson — from D-4: "merge outside controlled path" reconciliation was only
implemented for the stops where it was first needed (`waiting_human_merge`),
not as a general runner property — generalize such guards to the whole input class,
not to the specific observed case.


## Round 8 Leftovers: Follow-up 2026-09-18

Three round 8 findings (ai-prosto verdict on spec-runner#522, head
`2fec3f8`), unresolved before manual bundle merge, were checked on
merged tree `ae0ed9e` — all three were live. Owner diffs
(`4104711` + `d6f11c5`, 3 and 3 files) touched exactly one finding of four.

| Round 8 finding | Result |
|---|---|
| [major, medium] `restore` writes its own run-start to index before its checks and falls under its own refusal rule | closed: spec-runner#524 (`312d7f0`, owner merge) + #526 (`ef8b32e`, agent-merge) |
| [minor] list of "costs" of moving autouse-guard to `paid_call._spawn` does not name the failure type | closed: #524 |
| [minor] `doctor` declared covered by seam "without changes", though paid call goes in ephemeral scratch project | **not closed**, moved to spec-runner#525 |

### What Was Found Beyond Round 8

The follow-up review found two defects that round 8 had not touched, both in
`master` at the start of work:

- **FR-05 contained a false statement in Must.** "A run of the same workstream started
  later than the recoverable one — also a refusal" — a rule the implementation must
  violate, otherwise closing an open call for recovery and then recovering is
  impossible by any path. Rewritten in #526.
- **Step 5 criterion was uncomputable.** Check (6) reads workstream index and
  `run-start.json`; there is no field "run added continuation-state" there, and
  indirect signs are inverted both ways (non-blocking door `evidence close-call`
  has a checkpoint, blocking `plan` does not). Key made a closed subcommand list plus
  acknowledged checkpoint, with mechanical completeness guard
  `set(PAYING_SUBCOMMANDS) == BLOCKING | NON_BLOCKING`.

### Accepted Gaps

- **spec-runner#525** — `doctor` site: `doctor` provenance not produced by
  any site, `task_id` of probe collides with real `TASK-001` of the project,
  probe checkpoints go to store of the caller (and thus probe can become a candidate
  for `restore` refusal "exit"), relative store-root moves with the scratch directory.
  Requires a named mechanism and module map edit — beyond text changes.
- **spec-runner#527** — checkpoint delivery window. Owner decision
  2026-09-18: fail-closed on unknowns is impossible (it makes the path
  "door `close-call` → restore" unreachable), therefore a run killed between
  mutation write and delivery does not block, and its edit is silently lost.
  Closed by narrowing the window — synchronous mutation-checkpoint ack
  for subcommands without a paid call.

### Cost

Fourteen paid terminal review rounds: five on #524, nine on #526.
Each round found a defect that otherwise would have gone into implementation;
the core rule was rewritten three times (list → list + checkpoint →
single acknowledged predicate), and each core rewrite opened a new hole in
the periphery. Pipeline lesson — same in form as the bundle size lesson above:
editing normative text in a zone where norms reference each other (requirements
↔ design ↔ behaviour ↔ acceptance ↔ decomposition) costs rounds proportional
to the number of places where the norm is repeated; cheaper where a conclusion
has one place and the rest are references.
