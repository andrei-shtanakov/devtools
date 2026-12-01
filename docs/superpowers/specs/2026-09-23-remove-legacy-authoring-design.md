# Removing the legacy authoring path (S13) — design

**Date:** 2026-09-23. **Subject:** S13 of the sequential-node-approval spec —
"default after two live runs — waves; **legacy path is removed in a separate
item**". Default switched in PR #375; this document is about the second step.

**Status:** agreed by owner 2026-09-23 (D1–D5 accepted, three clarifications —
to D1, D3 and acceptance — incorporated before agreement). Code — after.

## 1. Why This Isn't Just `git rm`

Execution is removed, but **history is not**. In the ledger at time of writing:

| mode | status | runs |
|---|---|---|
| legacy | `completed` | 13 |
| legacy | `merged_unverified` | 1 |
| waves | `completed` | 2 |

`merged_unverified` — a **terminally constructed** status (`runner.py:14`:
"forever, with remediation-issue per ADR-ECO-006"), and it's also read by
the WS-lock (`_blocking_merged_unverified`): while such a run exists for a
`ws_id`, a neighboring one can't start. So legacy ledgers participate in
decisions **today**, even though their execution is dead.

Hence the boundary: **legacy execution is removed, legacy reading remains**.

## 2. What Exactly Is Removed (D1)

**Pipeline steps that live only in the legacy path.** The list is exact,
verified against call sites, not from memory (note to first draft: said
"five", listed six — these are different sets and needed to be distinguished).

**Five** steps in the `_LEGACY_STEPS` tuple that are absent from `_WAVE_STEPS`
and have NO direct call sites in code — reachable only through the tuple:

| step | what it did |
|---|---|
| `_step_push` | pushed the bundle branch (waves push per wave step) |
| `_step_pr` | created the bundle PR |
| `_step_ready` | removed draft from the bundle PR |
| `_step_review` | reviewed the bundle PR |
| `_step_verdict` | parsed the verdict |

**Sixth, but not a tuple step:** `_step_merge` — not in `_LEGACY_STEPS`, reachable
from exactly one place, `_step_verdict` (`runner.py:3247`). Removed along
with it, but on a different basis: not "legacy path step", but "sole caller
goes away".

**`_step_s8` stays — it's shared.** Both modes reach it through op
`merge` (`runner.py:388`), and in waves that op writes `_next_wave`
(`runner.py:1016`, `merged=True, waves=<n>`), not `_step_merge`. Therefore
removing `_step_merge` doesn't break the s8 seam — but that's exactly the
place where the change could break waves silently, and Task 3 of the plan
must present an S8 run on a wave run after removal.

Also remaining shared: `interview`, `branch`, `materialize_brief`,
`authoring`, `commit`, `gate` — in both tuples.

**Branches.** 16 occurrences of `_waves(state)` in `runner.py` collapse into
the wave branch. The predicate `_waves` itself goes away with the last branch.

**CLI.** `--legacy` in `spec-loop`; `--authoring {legacy,waves}` in the runner
reduces to no choice.

## 3. What Remains (D2)

- **The `authoring` field and its deserialization default `"legacy"`.** It
  describes what a run WAS, not what it can become. Removing it would
  reinterpret 14 historical runs as waves — and GitHub fact recovery would
  look for candidate-PRs where there was a bundle-PR.
- **Full ledger reading:** `rs.load`, `all_run_ids`, WS-lock, console,
  `check-plan-fields`. None of them need to know the path was removed.
- **Evidence and run artifacts** — untouched.

The invariant this expresses: **removing a path doesn't change the past**.

## 4. Resume of an Unfinished Legacy Run (D3)

**Explicit refusal, no migration** is proposed.

The argument — ledger count above: runs needing resume — **zero**. Thirteen
`completed` (don't need resume), one `merged_unverified` (terminally constructed,
fixed by remediation-issue, not resume). Migration would be code for a case
that doesn't exist — and that code would never be executed, meaning it would be
unverifiable by construction.

Refusal form: `resume` on a run with `authoring != "waves"` finishes with a
named reason — that the path was removed, when and by what decision, and what
to do (run is complete/terminal; if needed — a new wave run). Silent failure
or `KeyError` on a missing step — not allowed.

**Refusal occurs BEFORE any side effects** (owner clarification
2026-09-23). The check is at the very beginning of `resume`, before:

- ledger is written — neither `save(state)`, nor op reset, nor status change;
- git is touched — neither `fetch`, nor `switch`, nor branch creation in
  target-dir;
- evidence is written — neither finding files, nor run artifacts.

The refusal must be observably traceless: snapshot of `run.json` before and after
the call is identical byte-for-byte. This is the same property that §I5 requires
of a no-op, verified the same way — by byte comparison, not prose.

**`merged_unverified` retains its current effect on WS-lock.** Removing the path
doesn't change the status or its interpretation: while such a run exists for a
`ws_id`, a neighboring one can't start — same as today.

**Verification-child: explicit refusal, named as a decision, not a
consequence** (owner decision 2026-09-23, second draft). `verify()` creates a
child via `new_run` without `authoring`, meaning the child inherits the default
`"legacy"` — and under the general rule its resume refuses. This is not a side
effect that can be attributed to "it was already broken": today's breakage (such
resume doesn't do S8, it takes the child into the step cycle from S1) only
describes what exists and doesn't define the desired behavior.

Delivery decision:

- refusal **explicit and before side effects**, like all others per D3;
- **automatically changing `authoring` for the child is not allowed** — that
  would rewrite the run's provenance to pass the guard, exactly the past
  reinterpretation that D2 forbids;
- **reading and blocking from `merged_unverified` are preserved** unchanged;
- **verification recovery is a separate task**, beyond this delivery:
  devtools#384. The only live `merged_unverified` (§8) stays as-is.

**REVISED 2026-09-24 (devtools#384).** The decision "refuse the child" was made
when the alternative was silently rewriting `authoring` to pass the guard. That
remains forbidden, but a third option was found: the child INHERITS the parent's
mode and carries a TRANSFERRED merge fact (`merge=completed` with `source` link
to the parent op), and the guard judges it not by mode but by the full admission
predicate. Current edition —
`docs/superpowers/specs/2026-09-24-verification-child-s8-only-design.md`
§2a; this paragraph is left as decision history, not as a rule.

## 4a. Ledger Recovery from Bundle-PR (D3a, owner decision 2026-09-23)

An entry into legacy execution that wasn't in the first draft of the list:
`spec_loop.recover_run_from_github` builds a **new** ledger from a bundle-PR
using GitHub facts and puts it at the `waiting_human_merge` boundary so the
runner completes the run. This is not reading history — it's execution.

**Decision: explicit refusal, not function deletion.** Historical runs' bundle-PRs
remain on the forge; an operator might call `spec-loop` on such a repo, and
a clear "path removed" is more useful than "run not found" that a silently
removed function would give them.

- **Detection is fully preserved**: branch matching the pattern, uniqueness of
  candidate, title connection to subject, canonical `run-id` in body. This is
  diagnostics that makes the refusal specific — it names the PR, branch and
  run-id of the former run.
- **Reconstruction is absent**: refusal occurs BEFORE creating the ledger and
  any records.
- **Order matters**: wave recovery first. A historical bundle-PR must not shadow
  a live wave run by its presence — the refusal would be formally correct and
  practically harmful. This is a separate test subject, not a consequence:
  the coexistence test holds both outputs in one forge response.

## 5. Fate of `--waves` (D4)

The flag becomes meaningless (one mode), but **stays accepted**: it's in docs,
in `Makefile`, in operator habits and in two evidence documents. Refusing it
would cost more than a no-op. `--legacy` — conversely, **named refusal**: accepted
by the parser and refuses with a reason, so the operator reads "path removed",
not `unrecognized arguments` and doesn't go looking for a typo.

Lifetime of both — until a separate decision; this document doesn't set it.

## 6. Tests: What Must Survive Removal (D5)

The main risk of the change is not in code but in tests: about sixty legacy
mentions in three files, and among them are hidden **compatibility guards** that
look like legacy tests but check history reading. Deleting them would be a
silent loss of coverage.

Must remain (list — subject of agreement, not final):

- `test_ledger_without_authoring_field_still_reads_as_legacy` — S13 invariant
  on deserialization;
- WS-lock test on `merged_unverified` — decision is made from legacy ledger;
- console render for a legacy run;
- new guard: **resume of legacy run refuses with named reason** (D3).

The separation rule from the first draft — "a test that **executes** the legacy
path goes away; a test that **reads** a legacy ledger stays" — was written before
scope was measured, and on the measured scope turned out to be incorrect.

**Measurement (2026-09-23).** Removing the tuple is emulated by switching the
`authoring` default in `runner.start`. Full set in this form: **130 red out
of 234** in `tests/test_governance_runner.py`, in other files — none. First
static analysis of these 130 by criterion "touches
`push`/`pr`/`ready`/`review`/`verdict`/`merge` or awaits `waiting_human_merge`"
splits them **65 / 65**.

The second half isn't occupied by the legacy path: it's the gate grammar and
`delivers`-source resolution, DT contract, disp backend with slug pin and anchors,
all of S8 (sync with default branch, `merged_unverified`, remediation-issue)
and the entirety of `verify`/WS-lock. None of these subjects leave the product —
these tests only go red because they reached their subject via the legacy pipeline.
Deleting them on the basis of failure would remove guards from live code.

**Separation rule (second draft).** Analysis is by the TESTED BEHAVIOR, not by
failure, and each test has exactly one of three outcomes:

| outcome | when | confirmed by |
|---|---|---|
| **carry** | subject is preserved, meaning unchanged | green after mode switch AND red on planted mutation of subject |
| **rewrite for waves** | subject is preserved, but legacy wiring doesn't lead to it | same, after rewriting |
| **delete** | subject is the removed behavior itself | absent; deletion named explicitly |

Green after mode switch — **candidate** for carry, not a conclusion: a test
may go green vacuously, never reaching its subject. Mutation confirms. Remaining
red — **not proof** of belonging to the removed: disp, gate and dirty-guard showed
the opposite.

Final counts must converge **both by name and by parametrized cases** — 130
names and 50 failing from resume guard are counted on different bases, and an
unreconciled balance would hide a loss.

## 7. Acceptance

1. `grep -c "_waves(" governance/runner.py` → 0; `_LEGACY_STEPS` absent.
2. Full set green; test count falls on removed legacy executions and grows on
   new guards.
3. Console and WS-lock on REAL 14 historical ledgers run without errors —
   **reading without modifying originals**: run goes against a copy of the
   directory (or with `RUNS_ROOT` pointing to the copy), `out/governance-runs`
   itself stays untouched. Live data is not a test stand, and acceptance may not
   change it.
4. **Same cases fixed in reproducible fixtures** (owner clarification
   2026-09-23): real ledgers check compatibility ONCE, on this machine; fixtures
   preserve the check for CI and for the next change. Without them the live check
   dies with the session. Fixtures are taken from real records (minimal set of
   fields for each class: `completed` legacy, `merged_unverified`, waves), not
   invented.
5. `spec-loop --legacy` — refusal with named reason, not traceback.
6. `behaviour-run resume --run-id <legacy>` — refusal with named reason AND
   byte-identical `run.json`.

## 8. What This Document Doesn't Decide

- Timing of removing `--waves` as an accepted flag.
- Fate of run `WS-SMOKE-001-a1` (`merged_unverified`): it stays as-is, its
  remediation is a separate subject.
