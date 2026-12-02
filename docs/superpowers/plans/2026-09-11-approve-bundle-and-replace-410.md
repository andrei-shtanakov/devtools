# Bundle approval and replacement of spec-runner#410

Operator runbook, 2026-09-11. One-time: describes the first production use of
§I12 — bundle node approvals as a human act — on the workstream
`verify-first-file-scope-group-targets-20260908`.

Context: §I12 delivered in full (devtools PRs #188, #191, #194), quarantine lifted.
Delivery no longer has the right to approve bundle nodes: the only transition
`draft|stale → approved` is the `--approve-node` command, and the signature is taken
from `mergedBy`/`mergedAt` of the candidate-PR merge by a human. Contract — SSOT
`docs/superpowers/specs/2026-09-09-tasks-supersede-contract-design.md`, §I12.

Verified at writing time: spec-runner is clean and on `master`, no requests or waves
in the run ledger, bundle is complete (6 nodes), so `--legacy-bundle` is not needed.

run-id: `verify-first-file-scope-group-targets-20260908-6d07d5`
Working directory: `devtools/`. Flag `--legacy-bundle` NOT needed — bundle is complete, 6 nodes.

## Step 0 — mandatory, otherwise the first merge is wasted

    export AUTHORIZED_APPROVER_ACCOUNTS=andrei-shtanakov
    gh label create human-merge-required -R andrei-shtanakov/spec-runner \
      --description "PR merged by human (§I12)" --color B60205

Two things, both verified 2026-09-11 — and they break DIFFERENT calls, this matters.
The label breaks the first call. The variable breaks the **second one**, after you have
already spent a human merge: the allowlist is only read when classifying the merge fact.
Success of the first call does NOT confirm the variable is set.

**The variable** not set, and an empty list means not "not configured" but "nobody can
sign": the merge is classified FORBIDDEN, the request will go to `invalidated`, and
the PR will have to be created again. Keep it exported in all calls below.

**Label `human-merge-required` does not exist in spec-runner** — verified, this is the
first production use of `--approve-node`, the loop has never created an approval-PR there.
Publishing a candidate calls `gh pr create --label human-merge-required`; without the label
`gh` returns a non-zero code, and **a bare traceback** comes out (`main` only catches
`RuntimeError`), and the request has already been written to the ledger by that point —
the write happens before publishing. Create the label before the first command.

## What we are approving

All six nodes. charter and requirements look `approved`, but were signed before §I12
and do not carry `approved_content_hash` — this is migration debt, the gate will not pass them.

| level | nodes | current status |
|---|---|---|
| 1 | charter | approved (migration debt) |
| 2 | requirements | approved (migration debt) |
| 3 | behaviour-spec | draft |
| 4 | design + acceptance | stale, stale |
| 5 | decomposition | draft |

Level 4 — ONE request for two nodes: while the candidate-PR is open, the second call
adds the node to the same request. That means not 12 merges but 10.

## Cycle for each level

1. `make behaviour-tasks ARGS='--run-id verify-first-file-scope-group-targets-20260908-6d07d5 --approve-node <node-id>'`
   → creates candidate-PR in spec-runner, prints its number.
2. **Merge the candidate-PR with your account.** This is the approval act.
   Via the web interface or `gh pr merge <N> --repo andrei-shtanakov/spec-runner`
   from your profile. **`--repo` is required**: the working directory here is
   `devtools/`, and `gh` without it resolves the number by the current directory's remote,
   i.e. in devtools. This is not just "not found": if the number matches,
   the merge will go to a foreign PR, and devtools is an authority-root repo.
   NOT via `merge-pr.sh` — it deliberately rejects such branches.
3. Repeat the same step 1 command → records the signature, creates the finalizing PR.
4. **Merge the finalizing PR** with the same account.
5. **The same command a third time** — and this call cannot be skipped. Merging the
   finalizing PR does not close the request: it stays live at step
   `AWAIT_FINALIZE_MERGE`, and only the third call advances it to `completed`.
   This call is also the only place where the **envelope** is verified: `approved_by` and
   `approved_at` in base against the recorded merge facts. Pins were already verified in the
   second call; the envelope check is exclusive because the node in `approval_pending`
   does not reach it until before the envelope merge. The gate predicate does not perform
   it — it only checks for a non-empty signature. Skip it — the check will never run, and
   the requests will stay `started` forever and on the next pass over the same run will
   produce an extra confusing round.
6. Next level.

## Full sequence

    export AUTHORIZED_APPROVER_ACCOUNTS=andrei-shtanakov
    R=verify-first-file-scope-group-targets-20260908-6d07d5

    # level 1
    make behaviour-tasks ARGS="--run-id $R --approve-node charter"        # → candidate-PR, merge it
    make behaviour-tasks ARGS="--run-id $R --approve-node charter"        # → finalize-PR, merge it
    make behaviour-tasks ARGS="--run-id $R --approve-node charter"        # → request completed + envelope check

    # level 2
    make behaviour-tasks ARGS="--run-id $R --approve-node requirements"   # → candidate-PR, merge it
    make behaviour-tasks ARGS="--run-id $R --approve-node requirements"   # → finalize-PR, merge it
    make behaviour-tasks ARGS="--run-id $R --approve-node requirements"   # → request completed + envelope check

    # level 3
    make behaviour-tasks ARGS="--run-id $R --approve-node behaviour-spec" # → candidate-PR, merge it
    make behaviour-tasks ARGS="--run-id $R --approve-node behaviour-spec" # → finalize-PR, merge it
    make behaviour-tasks ARGS="--run-id $R --approve-node behaviour-spec" # → request completed + envelope check

    # level 4 — two nodes, ONE request
    make behaviour-tasks ARGS="--run-id $R --approve-node design"         # → candidate-PR
    make behaviour-tasks ARGS="--run-id $R --approve-node acceptance"     # → appends to THE SAME PR; merge it
    make behaviour-tasks ARGS="--run-id $R --approve-node design"         # → finalize-PR, merge it
    make behaviour-tasks ARGS="--run-id $R --approve-node design"         # → request completed + envelope check

    # level 5
    make behaviour-tasks ARGS="--run-id $R --approve-node decomposition"  # → candidate-PR, merge it
    make behaviour-tasks ARGS="--run-id $R --approve-node decomposition"  # → finalize-PR, merge it
    make behaviour-tasks ARGS="--run-id $R --approve-node decomposition"  # → request completed + envelope check

## Replacing #410 — after all six are approved

**Close #410 manually first** — verified 2026-09-11: it has a submitted review
from `copilot-pull-request-reviewer[bot]` and **3 unresolved review threads**.
The replacement guard `_check_replacement_target` fails closed on both: any submitted
review outside `REPLACEMENT_REVIEW_ALLOWLIST` (empty by default) and any
unresolved thread. It will fire before §I5 and the gate, and instead of the line below you
will get RC 1 "it has a submitted review … Close the PR manually … and retry".
The standard exit is exactly this:

    gh pr close 410 --repo andrei-shtanakov/spec-runner \
      --comment "Withdrawn by replace-transition §I10: v5 reissue reset the task execution state. Replacement — with the next revision."

Then:

    make behaviour-tasks ARGS="--run-id $R --supersede --replace-revision 5 \
      --reason 'v5 reissue reset the task execution state; PR #410 withdrawn'"

Expected in output — exactly this line, and this is NOT an error:

    §I5 comparison was not performed (comparison: unavailable): previous delivery did not record content_anchor

Why exactly this: the baseline for the replacement is not v5 but the **historical v1** (PR #392).
Revisions 3 and 4 are excluded as replaced, 5 — as the one being replaced, 2 — abandoned; what
remains is the `tasks-deliver` record, and it has no `content_anchor` field at all. This delivery
will record the baseline already v2, and from then on the comparison will be normal. If the line
is different — especially about an "epoch" or "changed" — stop and show the output: this is not
the case described here.

## If something went wrong

- the refusal names the debt nodes and the procedure — read it, it is complete;
- "fact not established, repeat the call" — **do not construct the reason yourself**: the mechanism
  deliberately does not name it, because a named guess leads to fixing something that is not broken.
  A retry does not close or delete anything, but "no records" is not a guarantee: a durable write
  may have landed before an unconfirmed network step.
  A retry does not always converge either. **If the same message came again — read WHICH check it
  names**: the text always prints it, and a deadlock is distinguished from a non-deadlock only by
  that, not by the general wording.
  Not a deadlock and fixable by hand, e.g. an unconfirmed closure of a foreign PR
  (insufficient rights — close it with an account that has rights, and the retry will pass). A
  deadlock — incomplete merge facts (no `mergedBy.login`, merge via integration, not by account):
  the request is permanently at the waiting step, there is no way to create a new candidate —
  the proposal branch is unreachable while a request is live over the node, and there is no CLI
  transition that terminates an approval request (`--abandon-revision` is about reissue revisions,
  not about requests). Two exits there, both manual: editing the request record in `run.json` —
  the exception to the rule below — or a new run with a different `--run-id`;
- request went to `invalidated` — this is terminal, only one exit: repeat `--approve-node`
  for the same node, a new candidate will be created;
- do not delete or edit anything in `run.json` manually — records are immutable after writing.
  **The only exception** the mechanism names itself: a corrupted or incomplete wave `intent`.
  Its refusal prints exactly two procedures — fix the wave record in `run.json` or start a
  new run with a different `--run-id`; there is no third one, the mechanism does not repair
  the wave record.
