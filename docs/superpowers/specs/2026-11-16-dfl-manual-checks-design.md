# dfl run: manual checks — owner question at end of run (#771)

Status: design, owner decisions from discussion 16.11.
Issue: devtools#771. Related: #765, #768 (review pause — answer question pattern), #792 (project
requirements journal — separated).

## 1. Why

A live run `sprc-runner-claude-agent-sdk-20261112-eng-d52f5f`
(ai-prosto/ssd-runner, test mode) reached "pipeline finished", PR #19
approved by review. Meanwhile TASK-018 (BEH-39: reliability threshold NFR-01 ≥ 9/10)
was formally closed only: the actual series was 4/10 → 6/10 → 6/10 → 5/10.

The pipeline doesn't execute `kind: manual` checks and doesn't require
evidence of their passing:

- `governance/task_bridge.py` intentionally drops manual targets from
  `**Verifies:**` — spec-runner doesn't run them and closes the task as DONE;
- counting of "human" criteria exists only in `criteria_close`
  (`make criteria-close`, manual call), `dfl run` doesn't call it;
- the personal path (`lite/personal/`) also declares `kind: manual` in
  decomposition (`lite/personal/prompts/decomposition.md`) and also stays silent.

The "pipeline finished" outcome reads as "requirements met". For
behavior that only a person can verify, this is untrue.

## 2. Goals, non-goals, anti-goals

**Goals**
- Before the words "pipeline finished" `dfl` stops and asks
  the owner for **every** manual check in the run. Both paths: enterprise and
  personal. Owner's decision.
- The answer is recorded and visible later in two places: `dfl status` and
  a comment in the code PR. Owner's decision.
- "Not done" is not lost: an issue is filed in the project repo. Owner's
  decision.

**Non-goals**
- Execute manual checks automatically or verify the person's answer.
  The owner's answer is itself the evidence.
- Block the code PR merge. The run finishes on any answer.
  Owner's decision: "finishes with an honest note".
- Launch a rework for unmet requirements. Owner chose issues,
  not a new run.
- Change `criteria_close` and enterprise workstream closure by oracle.

**Anti-goals** (failure, even if "it works")
- A run with an unmet manual check ends with a line where this isn't visible.
- A repeat `dfl run` after answers creates a second issue or second
  comment for the same check.
- A run without manual checks gets an extra step or question.

## 3. Behavior

### 3.1 When

After the code PR is verified (enterprise: `code-accept` finished with
URL; personal path: step before `done`) and before the final line "pipeline
finished" / "merge … — pipeline finished". Owner's decision: "at the end of
the run, before the words 'pipeline finished'".

In test mode the PR is usually not merged at this point — `dfl` writes "merge
…". The question is asked before the merge; the answer doesn't block the merge.

No manual checks — no step, everything as now.

### 3.2 What counts as a manual check

A run scenario (BEH) whose `checked_by` has `kind: manual`, and the task
(TASK/DT) that closes it. One check = one BEH. Source —
run bundle by pin, the same one from which `task_bridge` built tasks
(enterprise), and personal run bundle (personal path).

Waived scenarios — no question (they were consciously removed).

### 3.3 Question

One per check, in the style of review pause (#768, `lite/review_pause`,
`lite.interview_chat.read_answer`):

```
Manual check BEH-39 (TASK-018): "reliability threshold NFR-01 ≥ 9/10"
steps: docs/reliability-baseline-2026-11-15.md
1. done · 2. not done · 3. accept with caveat
```

- "accept with caveat" — followed by a request for a short caveat text
  (empty — repeat the question).
- "not done" — followed by an optional comment (what was observed,
  e.g., "5/10"); it goes into the issue.
- Stop word (`STOP_WORD` from the interview) — exit without answer: run stays at
  this step, next `dfl run` asks only **unanswered** ones.
- Non-interactive run (no TTY / `read` unavailable) — stop with reason
  "N manual checks awaiting answer — run dfl run in the terminal", without
  default answer.

### 3.4 What happens by answer

| Answer | Record | Action |
|---|---|---|
| done | status + PR | — (answer = evidence; link to steps document) |
| with caveat | status + PR, caveat text | — (requirement accepted with limitation) |
| not done | status + PR, comment | issue in project repo |

"Not done" issue (one per check):
- title: `Manual check not done: BEH-39 — <name>`;
- body: requirement (scenario text), task, steps document, owner comment,
  link to code PR, run id; first line — marker
  for `Ops.find_issue` (idempotency), e.g.
  `<!-- dfl-manual-check run=<run_id> beh=BEH-39 -->`;
- account — same as other `dfl` records in the project repo (`Ops`).

Comment in code PR — one per run, with all answers (table
BEH · task · answer · caveat/comment · issue). Own marker for dedup.
Published — repeat `dfl run` doesn't duplicate it.

Confirmed by owner 16.11: issue only for "not done", not for "with caveat";
one shared comment in PR, not one per check.

### 3.5 Answer is final, journal append-only

Owner's decision 16.11. An answer record never changes: comment in
PR is a snapshot at acceptance time. Achieving the goal later — a **new** record
on top of the old one, not an edit:

```
BEH-39  16.11  not done (5/10) — answer at PR #19 acceptance → issue #24
BEH-39  20.12  done — issue #24 closed
```

Current check state — the last record. No one is obligated to remember the second record:
`dfl status` reads the issue state live, and a closed issue = "done" with a link.
`dfl` doesn't edit anything retroactively.

Overall project requirements journal (deferred, production bugs, new
issues) — a separate task devtools#792; this design doesn't do it and doesn't
block it.

### 3.6 Final line and `dfl status`

- All "done" — same line as before.
- Has "not done" / "with caveat" — honest line, e.g.:
  `merge <url> — pipeline finished; manual checks: 1 not done
  (BEH-39 → issue #24), 1 with caveat`.
- `dfl status` for the run shows the same summary; `-v` — per check on a
  line with caveat/comment and link to issue; for "not done"
  — live issue state (open / closed → "done later").

### 3.7 State

Answers are stored in the run state (enterprise: `state.ops[...]`; personal:
`PersonalRun`), before publication: answer recorded → issue (if needed) →
comment in PR → "finished". Each step is idempotent: repeat after failure
mid-publication completes the missing, without duplicating
(`find_issue` by marker, comment marker).

## 4. Modes

Same in `test` and `strict`; no test relaxation (confirmed by owner 16.11).
The issue item about "N checks relaxed" in test is removed.

## 5. Design review decisions (mine)

- **"Finished" = PR verified AND all manual checks answered.** While there are
  unanswered ones, the repo pipeline isn't finished: `dfl run --subject <new>` in
  the same repo fails just like for any unfinished chain.
- **Branches "merged by person without automatic acceptance"**
  (`merged_unreviewed`, `code_merged`, `auto_tasks._finish_merged`) —
  the question is asked there too: rule "before the words 'pipeline finished'".
- **Personal path — before merge**, like enterprise: question is asked at the
  `code-pr` step, while PR is open, before "merge …"; having answered, the owner merges. Already answered ones are not asked again.
- **Issue without `inbox` label.** `RealOps.create_issue` adds `inbox`
  ("neighbor request", ADR-ECO-006), which may not exist in a foreign repo. A
  call without the label is needed (parameter or separate `Ops` method). Idempotency —
  issue number in run state, saved immediately after creation;
  marker search — only for recovery if number wasn't saved.

**New runs only** (owner's decision 16.11). Runs whose pipeline
finished before the feature shipped (including `sprc-runner-…-d52f5f`) won't get
questions: `dfl run` on them behaves as now. Indicator — a mark in
run state that the new code puts at **creation** of the run;
a run without it is old, the step is skipped for it. ("By run end" mark wouldn't work:
an unfinished new run would also have none.) The old case the owner will verify again
on a new repo with a new task.

## 6. Left for the builder

- Exact step/op name and record form in state.
- Where exactly in the enterprise chain (`auto_tasks` / `lite/dfl.py`
  `_next_hint`) and personal (`flow._step_code_pr`) the step is inserted.
- Shared module for both paths (like `governance/run_resume.py` for #767)
  — desirable.
- Texts besides the forms fixed above.
