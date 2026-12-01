# Terminal review policy for this repository

## Repository

devtools — home of the fleet agent: single control point of the ATP polyrepo workspace.
`governance/` — behaviour pipeline (runner S0–S8, accept_pr, task_bridge);
alongside — fleet checkers (plan-check, salvage, preflight) and the vendored
review kit (`scripts/review/`). The agent acts only indirectly: via PRs to other repos
and specs for spec-runner.

## Incremental spec-runner PRs — increment semantics (fleet invariant)

Some PRs here are per-task increments of spec-runner workstreams
(signs: files `workstreams/<ws>/spec/`, tests `tests/*_task_*_red.py`,
PR body references TASK-NN). For such PRs:

1. **Measure the increment against ITS task, not the full spec.** The workstream
   scope is cut into TASK-NN (tasks file `spec/WS-…-tasks.md`);
   behaviour attributed to a not-yet-executed later task is not a defect of this PR.
2. **Missing items explicitly attributed by the tasks file to a later TASK-NN are
   not a finding at all.** They may only be mentioned as an optional note with the
   TASK-NN name, outside the findings list. A finding "implementation is incomplete"
   without cross-checking the tasks file is invalid.
3. **A red `*_red.py` test is acceptable only with attribution.** The `_red.py`
   suffix alone justifies nothing; a red test is normal only when ALL three conditions
   are met: (a) the tested behaviour is explicitly attributed by the tasks file to the
   current or next task; (b) the test is not part of the mandatory green CI/gate of
   this PR; (c) its redness is expected by the TDD contract of this repo exactly.
   An unattributed or accidentally broken `*_red.py` is an ordinary finding.
4. **Everything else — with full strictness.** Correctness of the actual added code,
   security, repo conventions. Incrementality is a discount on completeness,
   not on quality.

## Local lenses

- Fail-closed guards in `governance/`: merge only from ai-prosto with head AND base
  branch pin; indeterminate state (unknown rollup, unresolvable ref, missing mandatory
  artifact) — stop, not success.
- Untrusted code execution: `review-pr.sh` and `scripts/review/` — executable harness;
  any extension of the paths from which code is executed before the review verdict —
  a blocker.
- `.github/` and `profiles/` — authority-root (ADR-ECO-004 I2): merged by a human only.
- Fleet checkers read siblings strictly read-only; writing to sibling repos —
  only via PR.
