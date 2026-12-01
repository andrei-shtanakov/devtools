# Review scope router: prose-only PRs don't reach the model

Status: draft, pending owner approval
Date: 2026-09-18
Slice: A (wrapper). Slice B (kit) — in the next wave, see §6.

## 1. Measurement that drives the task

Fleet-wide measurement over 14 days, **by the shipped contract**
(`contracts/review-scope/v1/prose-paths.env`), not an approximate rule:

| repo | PR | prose | code | prose share |
|---|---|---|---|---|
| spec-runner | 158 | 60 | 98 | 38% |
| devtools | 58 | 18 | 40 | 31% |
| kapelle | 41 | 13 | 28 | 32% |
| discovery | 16 | 13 | 3 | 81% |
| prograph-vault | 10 | 8 | 2 | 80% |
| other 11 repos | 28 | 1 | 27 | 4% |
| **total** | **311** | **113** | **198** | **36%** |

About 22 PRs per day fleet-wide; the model reviewer stops being called on
roughly a third of them. The profile is heterogeneous: spec and notes repos
(`discovery`, `prograph-vault`) save four-fifths of calls, code repos
(`devtools`, `kapelle`) — about a third. Average diff 4–7 files, +300…950 lines:
the cost comes from the volume of calls, not the size of each one.

**Correction to the first draft of the spec.** The original had "~85% are prose"
based on `git diff --name-only | grep -qvE '\.(md|txt)$|^TODO'`. The number
turned out to be inverted: on this machine `grep -qv` doesn't agree with `grep -v` —
on the same input `grep -v` prints code paths, while `grep -qv` returns 1, meaning
"no code paths". Verified by direct comparison on `devtools@c9e047e` (files
`CLAUDE.md`, `TODO.md`, `review-pr.sh`, `tests/test_review_pr.py`). The lesson
is worth more than the number: a measurement that justifies a change must be
taken by the same rule that will go into production.

The `review-pr.sh` budget (1 full + 1 targeted) only runs on the published
channel. Local `scripts/review/local.sh` and pre-push hooks nobody counts:
on `steward#170` the result was 6 local rounds + 3 acceptance rounds = 9 model
calls on a single PR with zero blocking findings.

Owner decision 2026-09-18: **paid reviewer — code only**. Spec and plan format
is verified by a script against formal criteria (field presence, structure — like
an API test), not tokens; prose is not reviewed at all. Critical specs are
accepted by discussion in DarkFactory, not PR review.

## 2. What this slice does and does not do

**Does:** a binary skip in `devtools/review-pr.sh` — a PR where all paths
are classified as prose doesn't reach the model.

**Does not — and why.** The kit builds a diff as `git diff "$mb..$head_sha"`
(`steward/scripts/review/local.sh:528`), it has no pathspec flag. So filtering
the code subset inside a mixed diff from outside is impossible:
a PR where prose sits next to code goes to the reviewer in full, as today. That
is the subject of slice B. The cost of this limitation — the part of the savings
that only slice B captures: by the §1 measurement, prose PRs are 36%, and the
binary skip takes exactly all of them; mixed PRs remain fully paid.

**Not included:** `review-eval run`. The model comparison tool is broken out into
separate work with result storage; it doesn't participate in review workflows
(owner decision 2026-09-18).

## 3. Design

### D1. Path list — as data, in `contracts/review-scope/v1/prose-paths.env`

The rule lives as a contract file, not a literal in a script, for two reasons.
First: slice B becomes **a transfer of that same file** into the kit by vendoring,
not a second writing of the rule. Second: a literal path list in this repo has
already diverged silently once — comment `governance/runner.py:779` records
the analysis of that case ("the literal here was the second definition of the same
list, and it could diverge silently").

Format — like neighboring contracts (`authority-root/v1/paths.env`,
`approval-branches/v1/patterns.env`): `KEY=VALUE` lines, `#` comments,
the file is parsed, not executed.

**Clarification from the final review (2026-09-18).** The canonical format is
`governance/ssot_env.py`: one key — one line (a list of globs — space-separated
inside the value, not multiple lines for the same key); a duplicate key — parse
failure ("which value is real, the human decides, not the parser"), not
concatenation. `CODE_OVERRIDE` is mandatory: a truncated vendor copy without it
fails the same way as one without `PROSE`, not silently expanding prose to cover
the class of paths it protects. `CODE_OVERRIDE` also includes
`requirements*.txt`/`constraints*.txt` — otherwise a dependency pin bump would
go past the reviewer as `*.txt` prose.

### D2. Classification: prose is enumerated, code is everything else

The fence is set **on prose**. The inverse formulation ("review only
`.py`/`.sh`/`.ex`") would take `.github/workflows/*.yml`,
`approval-policy.yaml`, `patterns.env` out of review — a class where we have
already had a live defect: `merge-broker[bot]` in `approval-policy.yaml`: a line
that looks working and doesn't work.

Prose: `*.md`, `*.txt`, `TODO.md`, `docs/**`, `workstreams/**/spec/**`.

Back to code, regardless of extension: `.github/**`, `contracts/**`,
`eval/**`, `fixtures/**`, `schemas/**`. The rationale is not theoretical: on
`steward#170` both blocking gold-defects were in Markdown — these were data files
(corpus markup), not prose, and exactly on this boundary an allowlist errs most
naturally.

The file list source is `git diff --name-only <merge-base>..<head>` from the same
service worktree that the review sees: classification and verdict must look at
one state. Renames are checked on **both** paths; if at least one is code, the PR
is code.

**Fail-closed:** file list not retrieved or not parsed → PR is treated as code and
reviewed as today. Unproven prose is not let through.

### D3. Outcome for prose-only — scope-attestation, a separate governance entity

An APPROVE is published from ai-prosto. It closes step 3 **only together with
independently green required checks**: `governance/merge_gate.py:94` and `:102`
check `review_exit` and `checks_rollup` under separate conditions, so nothing new
needs to be invented — the circuit already separates these two facts.

Body:

```
## Automated scope attestation — prose-only

- PR: owner/repo#N, head `<sha>`
- classifier: `review-scope/v1`
- all changed paths classified as prose-only
- model reviewer was not called; content correctness of prose was not
  checked
- required CI checks remain a mandatory independent condition for merge

<!-- ai-prosto-scope-review version=1 kind=prose-only head=<sha> -->
```

The wording "verified by formal gates: …" is **forbidden** here: at the time of
publication `review-pr.sh` hasn't established that checks are green. Correct:
"verified by required CI before merge".

**The marker `codex-terminal-review` must not be used.** The stop rule reads
a published APPROVED with this marker as a completed model verdict and refuses
the next round (branch #259, `review-pr.sh:837`; test
`test_stop_rule_keys_on_published_approve`). With a shared marker, adding code to
a prose-only PR would require `--budget-override` — meaning an owner decision
out of nowhere.

Scope-attestation does not charge the budget: there was no model call, the
exit happens before `budget_charge`.

**Prose-only PR with a previously delivered `CHANGES_REQUESTED`** — a separate
outcome, and it's not a "recheck": the model is not called, scope-approve **is not
published**, the PR stays with the human. Publishing an attestation over a red
verdict would extinguish it with a synthetic approve; calling the reviewer would
violate invariant 1. A targeted recheck on such a PR is permissible exactly when
code has appeared in the current diff, i.e., the PR is no longer prose-only.

### D4. Last verdict — last review **with the marker**, not the last one overall

Both parsing locations (fingerprint dedup and stop rule) take
`[ .[][] | select(.user.login == ai-prosto) ] | last` and only then require
the marker — on branch #259 that's `review-pr.sh:671` and `:783`; on `master`
only the first exists, the second doesn't at all (§6). A review from ai-prosto
without a marker gives `"miss"` → `lr_state=""` → the stop rule sees nothing.

This is a defect right now, independent of scope-attestations, and it's bilateral:
both a red verdict (a synthetic approve would have overwritten `CHANGES_REQUESTED`)
and a green verdict (an extra paid round) become invisible.

**The fix — candidate selection and validation are separated, and this matters.**
The last review **that is a protocol candidate** is selected: the body has the
prefix `<!-- codex-terminal-review `. Only then is the selected candidate
validated strictly: exactly one full-format marker, `state` ∈
{`APPROVED`, `CHANGES_REQUESTED`}.

The difference is not cosmetic. The rule "last **valid** review" would skip a new
damaged or duplicated marker and resurrect the old verdict — meaning the stop rule
would decide by a verdict that has been superseded by a more recent protocol event.
Correct behavior: a damaged, duplicated or `DISMISSED` terminal-review stays a
`miss`, **backward search is not done**. Non-candidates (scope-attestations, any
ai-prosto reviews without the prefix) are skipped during selection and don't
affect the result.

Strictness of the validation itself is not weakened by one step: the body contains
the threshold output, i.e., model text that came from an untrusted diff.

### D5. `review-scope/v1` is not connected to `runner.diff_class`

In `governance/runner.py:771` a second prose classifier lives:
`diff_class = "document"`, if all files are under `bundle_dir/` or `docs/`. In
form it's similar, in power it's not: this is a guard for the automatic run,
deciding what the run **is authorized to merge by agent**. Connecting it to
`review-scope/v1` would expand this list, i.e., sneak a governance change in
under the guise of removing duplication. The two lists stay separate; the connection
is named here so the next reader doesn't "fix" it silently.

## 4. Invariants after the change

1. The model is not called on any PR where all paths are prose.
2. No PR with even one code path is let past the reviewer.
3. Unrecognized state (no file list, parse error) is reviewed.
4. Scope-attestation is never read as a model verdict: by any consumer of the
   `codex-terminal-review` marker.
5. A red model verdict is not overwritten by scope-attestation: a prose-only PR
   with a delivered `CHANGES_REQUESTED` receives no publication and stays with the
   human.
6. A protocol event does not resurrect a superseded verdict: a damaged, duplicated
   or `DISMISSED` terminal-review reads as `miss`, backward search is not done.
7. The budget is charged exactly for actual model calls — same as before this slice.

## 5. Acceptance

Tests (`tests/test_review_pr.py`, style of existing — `gh` gateway via stub):

1. PR entirely from prose → model not called, scope-attestation published,
   budget not charged.
2. Mixed diff → review as today, full round.
3. Classifier could not get file list → review as today.
4. `.md` inside `.github/`, `contracts/`, `eval/`, `fixtures/`, `schemas/`
   counts as code.
5. prose-only approve → code appears in new head → model runs **without**
   `--budget-override`: a scope-event does not close a round.
6. Previous `CHANGES_REQUESTED` + prose-only diff → nothing published,
   model not called, PR stays with human.
6a. ai-prosto review without marker (not a protocol candidate) doesn't hide
   an earlier terminal verdict: that one reads as before.
6b. New terminal-review with damaged, duplicated marker or in `DISMISSED`
   state → `miss`; earlier valid verdict does **not** resurrect.
7. Repeat on the same head is idempotent.
8. Rename from code-path to prose-path checks both paths and stays code.
9. Head changed before publication → exit 4, nothing published.

Live acceptance: first prose PR in the fleet after merge — in the review body
scope-attestation, no budget round in the journal.

## 6. Boundaries

**Dependency on devtools#259 — removed.** While #259 was open, D4 against
`master` was not physically implementable: the `lr_*` parser didn't exist there,
and a fix-commit inside that PR was planned. #259 was merged 2026-09-18 09:42 UTC
(`c9e047e`, `merged_by: andrei-shtanakov`), `lr_*` is now in `master` — the
fork collapsed, the entire slice goes in **one PR** from `master`. Task order is
preserved: D4 goes first, because the classifier and attestation rely on its parser.

**Slice B (next wave).** The same `prose-paths.env` is vendored into
`scripts/review/`, the rule moves into `local.sh` — covering three channels from
one point: `local.sh`, pre-push hook and `review-pr.sh`. The filtering of the code
subset inside a mixed diff also becomes possible there (§2). Cost — a re-vendor
wave across 24 repos; mechanics proven by the `fp` wave (22 PRs).

**Out of scope.** Formal linters for specs and plans (workstream-spec structure,
`spec-runner validate` as a mandatory gate, `check-plan-fields.py`) — separate
work: this slice only stops spending tokens on prose; what to verify it formally
is decided independently.
