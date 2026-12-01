# Behaviour Console (stage B2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Textual console on top of the stage B1 runner (run overview, run detail,
candidate bundle slice, launch resume/verify in tmux), disp authoring backend opt-in
and B1 acceptance follow-ups.

**Architecture:** `governance/console_model.py` — pure view-model functions
(read-only reads of RUNS_ROOT + bundle_state); `governance/console.py` — textual TUI
as a thin layer + non-TTY plain/JSON degradation (rule `tui.md`); actions are not
executed in the TUI process — a tmux session with `make behaviour-run` (pattern
issue_console). Authoring gets a switchable backend `codex|disp`.

**Tech Stack:** Python ≥3.12; uv group `governance` + new dependency
`textual` (in the group only); disp — called via `uv run --project ../disputatio`.

**Spec:** `docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md`
(v4 GO, §4 console.py, §5 S3-disp, OQ-1). Fact vs spec: disp does NOT have
`--mode document` (has `run --mode {develop,analyze}`, `pipeline`) — B2 uses
`run --mode develop`, the discrepancy goes as an inbox-issue to disputatio (OQ-1).

## Global Constraints

- Branch `feat/behaviour-console`; trailer `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.
- Console is read-only to runs and repos: NO mutations from the TUI process;
  the only effects are tmux sessions (issue_console pattern).
- textual — only in the `governance` group; test the model, not pixels;
  non-TTY → plain output, `NO_COLOR` respected, `--json` for machines (tui.md).
- Fail-closed is preserved: a corrupt run.json shows as `corrupt` in the list,
  not hidden and not crashing the console.
- Tests: `uv run --frozen --group governance pytest tests/test_governance_*.py -q`;
  line length ≤ 88 (len() by characters).

---

### Task 1: B1 acceptance follow-ups

**Files:**
- Modify: `governance/runner.py`
- Test: `tests/test_governance_runner.py`

**Interfaces:**
- Produces: fixed `start()` (validation BEFORE reservation); evidence hint
  in the S6 exit 1 stop comment.

- [ ] Validate `merge_authority` BEFORE `_reserve_run_id` in `start()` (currently
  an invalid value permanently reserves a run_id with an empty file — minor from
  acceptance #88). Test: `start(..., merge_authority="agent")` → ValueError AND
  run.json NOT created.
- [ ] The S6 stop comment at exit 1 is extended with an evidence hint of the
  "no files" class (spec §7): "Known false class 'no files' is refuted by
  `git cat-file -e <head>:<path>`; auto-rerun will appear after the machine-type
  finding in the steward kit". The head is substituted with the real one. Test: comment body
  contains `git cat-file -e <head>`.
- [ ] TDD, run, commit `fix(governance): B1 acceptance follow-ups — validation before reservation, evidence hint` (+trailer).

---

### Task 2: Authoring backend `codex|disp`

**Files:**
- Modify: `governance/ops.py` (new method), `governance/runner.py`,
  `governance/run_state.py` (field `author_backend: str = "codex"`)
- Test: `tests/test_governance_ops.py`, `tests/test_governance_runner.py`

**Interfaces:**
- Produces: `Ops.author_disp(target_dir: str, task: str) -> int` — RealOps:
  `["uv", "run", "--project", str(DEVTOOLS_ROOT.parent / "disputatio"), "disp",
  "run", "--mode", "develop", "--root", target_dir, task]`, return rc as-is;
  `RunState.author_backend` (`"codex"|"disp"`, validation in new_run); CLI
  `start --author-backend`; `_step_authoring` for the behaviour-spec node with
  `disp` backend calls `author_disp` with task text (subject + bundle path +
  DSL requirement: `#### BEH-NN`, `traces:`, `- **checked_by**:`), charter/
  requirements always codex (disp cycle makes sense for a polished document).
- [ ] Comment in `_step_authoring`: "spec §5 names `disp --mode document`
  — this mode does not exist in disp (fact 2026-08-30), using `run --mode develop`;
  alignment — inbox-issue disputatio (OQ-1)".
- [ ] Tests: argv author_disp (including --project path); runner with backend=disp —
  author_disp called only for the behaviour node; default codex unchanged;
  new_run rejects an unknown backend.
- [ ] TDD, run, commit `feat(governance): authoring backend codex|disp (disp run --mode develop, opt-in)` (+trailer).

---

### Task 3: `console_model.py` — view-model

**Files:**
- Create: `governance/console_model.py`
- Test: `tests/test_governance_console_model.py`

**Interfaces:**
- Produces (console and B2 tests rely on exactly):

```python
@dataclass(frozen=True)
class RunRow:
    run_id: str; ws_id: str; repo: str; status: str
    step: str          # first non-completed op-key or "—"
    pr: int | None; remediated_by: str | None

@dataclass(frozen=True)
class RunDetail:
    row: RunRow
    ops: tuple[tuple[str, str], ...]     # (key, status) in pipeline order
    findings: str                        # gate-findings.txt + s8-findings.txt (if present)
    verdict_reason: str | None           # from op verdict, if any

def list_runs() -> tuple[RunRow, ...]        # RUNS_ROOT; broken run.json -> status="corrupt"
def run_detail(run_id: str) -> RunDetail
def bundle_summary(target_dir: str, profile: str, bundle_dir: str) -> tuple[tuple[str, str], ...]
    # (node_id, status) from candidate_state; read errors -> [("error", <msg>)], not exception
def rows_to_json(rows) -> str; detail_to_json(detail) -> str
```

- [ ] Tests: list from 2 live + 1 corrupt run.json (corrupt is visible, doesn't crash);
  detail with and without findings files; bundle_summary on governance_fixtures
  fixtures (importorskip steward) and on a non-existent path (error line); step calculation.
- [ ] Read-only implementation (no ops/subprocess). TDD, run, commit
  `feat(governance): console_model — read-only view-model of runs and bundle` (+trailer).

---

### Task 4: `console.py` — textual TUI + non-TTY

**Files:**
- Modify: `pyproject.toml` (textual into governance group), `uv.lock`
- Create: `governance/console.py`
- Test: `tests/test_governance_console.py`

**Interfaces:**
- Produces: `python -m governance.console` — TUI: run table
  (RunRow columns), Enter → detail (ops log, findings, verdict reason,
  bundle_summary), keys: `r` resume, `v` verify (parent prompt), `q` quit;
  actions — `tmux new-session -d -s beh-<run_id> -c <devtools> "make behaviour-run ARGS='resume --run-id <id>'; exec $SHELL"`,
  repeat session → hint `tmux attach -t =beh-<run_id>` (exact target,
  issue_console lesson); non-TTY or `--json` → plain/JSON output of list_runs without
  textual import (lazy import textual inside the TUI branch — plain path
  works without textual installed).
- [ ] pyproject: `governance = ["steward", "textual>=1"]`; `uv lock`.
- [ ] Tests (model, not pixels): `--json` path (capsys, no TTY, textual not
  imported — monkeypatch sys.modules guard); tmux command built with
  `=`-target and make-ARGS (subprocess intercept); lazy textual loading
  (plain path with textual removed from sys.modules).
- [ ] TDD, run, commit `feat(governance): behaviour-console — textual TUI on top of view-model` (+trailer).

---

### Task 5: Wiring and final

**Files:**
- Modify: `Makefile` (`behaviour-console`), `README.md`, `TODO.md`

- [ ] `make behaviour-console: ; @uv run --frozen --group governance python -m governance.console $(ARGS)` + help.
- [ ] README: section on the console (keys, non-TTY, tmux actions).
- [ ] TODO: `@id:behaviour-runner` → `[x]` (B1 PR #88 + B2 PR #<this>);
  sub-item for the disputatio inbox-issue (`disp --mode document` vs fact) — new
  line `- [ ] inbox-issue to disputatio: mode for polishing a single document
  (OQ-1; spec named --mode document) @owner:github:andrei-shtanakov @id:disp-document-mode-issue`.
- [ ] Final checks: py_compile all governance/*.py; full
  `uv run --frozen --group governance pytest -q`; skip hygiene
  (`uv sync --frozen` without group → plain console path and tests live:
  `uv run --frozen pytest tests/test_governance_console_model.py tests/test_governance_console.py -q`
  → skip/pass without error; then `uv sync --frozen --group governance`);
  line length len().
- [ ] Commit `docs(governance): behaviour-console wiring + closing @id:behaviour-runner` (+trailer).
  Push/PR/acceptance/merge — controller (DarkFactory).
