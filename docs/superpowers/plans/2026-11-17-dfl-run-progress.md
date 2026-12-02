# Visible implementation phase progress for dfl (#765) — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** While `ops.spec_runner(...)` is running, the `dfl` window shows task event lines and a live per-second countdown of the current task; at the end — a summary "done N of M · time".

**Architecture:** Pure core `governance/run_progress.py` (DB path, tasks from `tasks.md`, read-only DB snapshot, snapshot diff → events, texts) + `Watcher` observer (deterministic `tick(now)`; thread just calls it once per second) + `watched(call, …)` wrapper around the blocking runner call. Output — via `notice` (`DFL_SCREEN_FD`), live line — `\r…\x1b[K` to screen fd, only if it is a TTY and level < PASSTHROUGH. Both paths (`auto_tasks._spec_run`, `flow._step_code_run`) wrap their call.

**Tech Stack:** Python 3.12 stdlib (`sqlite3`, `threading`), pytest.

**Spec:** `docs/superpowers/specs/2026-11-17-dfl-run-progress-design.md`

## Global Constraints

- Events — on a new line: `▶ {TASK} «{title}» — started`, `✓ {TASK} done · {time}`, `↻ {TASK} «{title}» — attempt {N}`, `✗ {TASK} failed: {first error line}`.
- Live line: `  {TASK} · {N} of {M} · {time}`; once per second; only TTY and level < 3.
- Time: `MM:SS`, from one hour — `H:MM:SS`.
- Summary: `implementation: done {N} of {M} · {time}`. No cost.
- DB — read-only only (`file:{path}?mode=ro`, URI); read error — skip tick.
- DB not appeared within 30s — one line `progress unavailable: no {path}`.
- Events before this run's start are not printed (baseline snapshot at start).
- Observer never fails the run and never changes the runner return code.
- `governance` does not import `lite`; output level — from `DFL_VERBOSITY` (`lite.output.VERBOSITY_ENV`).

## Review Focus

1. Runner crashes/exits — live line is cleared, thread stopped, return code unchanged (Task 3 `test_watched_returns_runner_code_and_stops`).
2. DB locked by writer / corrupt / disappeared mid-run — skip tick, no exception (Task 1 `test_read_snapshot_unreadable_is_none`).
3. Retry: `started_at` shifted with status `running` — event "attempt N", countdown reset (Task 2 `test_retry_event_and_timer_reset`).
4. Continuing a run (#767): tasks `success` before start are not printed but count toward "done" (Task 2 `test_baseline_suppresses_old_events`).
5. Output to file (not TTY) — no `\r` at all (Task 3 `test_no_tty_no_live_line`).

---

### Task 1: Core — DB path, tasks, snapshot, texts

**Files:** Create `governance/run_progress.py`; Test `tests/test_governance_run_progress.py`

**Interfaces — Produces:**
- `state_db_path(target_dir: str, prefix: str) -> Path` — as spec-runner `config.py`: config `spec-runner.config.yaml` (root, flat) or legacy `spec/executor.config.yaml` (wrapper `executor:`); key `paths.state` (if set — prefix not applied), `paths.root` — relative path base; otherwise `spec/.executor-{prefix}state.db`. Unreadable config — default rule.
- `read_tasks(text: str) -> list[tuple[str, str]]` — `(id, title)` from `_TASK_HEAD_RE` headers (`### TASK-004: Title`) in file order.
- `@dataclass(frozen=True) TaskRow(status: str, started_at: str | None, completed_at: str | None, attempts: int, last_error: str | None)`; `read_snapshot(db: Path) -> dict[str, TaskRow] | None` — `tasks` + aggregate `attempts` (`COUNT(*)`, last error by `timestamp`), `mode=ro`; no file / `sqlite3.Error` — `None`.
- `fmt_duration(seconds: float) -> str`; `event_line(kind: str, task_id: str, title: str, *, seconds: float | None = None, attempt: int | None = None, error: str | None = None) -> str` (kind ∈ `started|done|retry|failed`); `live_line(task_id, ordinal, total, seconds) -> str`; `summary_line(done, total, seconds) -> str`; `UNAVAILABLE = "progress unavailable: no {path}"`.

- [ ] **Step 1: tests:** `test_state_db_path_default` (`/t/spec/.executor-WS-1-state.db`), `test_state_db_path_config_paths_state` (flat config `paths: {state: x/s.db}` → `/t/x/s.db`, no prefix), `test_state_db_path_legacy_wrapper`, `test_state_db_path_bad_yaml_default`, `test_read_tasks_titles_in_order`, `test_read_snapshot_rows` (real SQLite with `tasks`/`attempts` schema tables), `test_read_snapshot_missing_is_none`, `test_read_snapshot_unreadable_is_none` (garbage file), `test_fmt_duration` (`75 → "01:15"`, `3725 → "1:02:05"`), `test_event_lines_exact` (four forms from Global Constraints; error — first line), `test_live_and_summary_lines`.
- [ ] **Step 2:** `uv run --group governance pytest tests/test_governance_run_progress.py -q` → FAIL.
- [ ] **Step 3:** Implement. **Step 4:** PASS + ruff.
- [ ] **Step 5:** commit `feat(dfl): run_progress — DB path, snapshot, progress texts (#765)`.

### Task 2: Observer — events from snapshot diff, countdown

**Files:** Modify `governance/run_progress.py`; Test `tests/test_governance_run_progress.py`

**Interfaces — Produces:**
- `class Watcher(db: Path, tasks: list[tuple[str, str]], *, emit: Callable[[str], None], live: Callable[[str], None] | None, now: Callable[[], float] = time.time)`:
  - `begin(t: float) -> None` — baseline snapshot (no events), remember start.
  - `tick(t: float) -> None` — snapshot → events via `emit`: new `running` → `started`; `running` and `started_at` shifted or `attempts` grew without status change → `retry` (attempt = `attempts + 1`); → `success` → `done` (time from first seen start in this run, otherwise from `started_at`); → `failed` → `failed` (`last_error`). Then `live(...)` for the current `running` task: countdown from its `started_at` (naive ISO, local time; via `now`), ordinal = done + 1. No DB for 30s from `begin` — emit `UNAVAILABLE` once. Any exception inside — swallowed.
  - `summary(t: float) -> str` — `summary_line(done, M, t - begin)`; done = `success`/`skipped` in last snapshot (including those before start).
- An event per task is printed once per transition.

- [ ] **Step 1: tests** (SQLite in `tmp_path`, `now` — fake clock, `emit`/`live` — lists): `test_baseline_suppresses_old_events` (TASK-001 `success` before `begin` → no events, but `summary` counts it), `test_started_then_done_lines`, `test_retry_event_and_timer_reset`, `test_failed_line_has_first_error_line`, `test_live_line_counts_and_elapsed` (`"  TASK-002 · 2 of 3 · 00:05"`), `test_unavailable_once_after_30s`, `test_tick_swallows_errors` (`emit` raises → `tick` does not raise).
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS + ruff.
- [ ] **Step 5:** commit `feat(dfl): implementation progress observer (#765)`.

### Task 3: Screen and runner call wrapper

**Files:** Modify `governance/run_progress.py`; Test `tests/test_governance_run_progress.py`

**Interfaces — Produces:**
- `screen_live() -> Callable[[str], None] | None` — `None`, if `DFL_VERBOSITY` ≥ 3 or screen fd (from `DFL_SCREEN_FD`, otherwise 1) is not TTY (`os.isatty`); otherwise writes `"\r" + text + "\x1b[K"` to that fd (fd read at write time, `OSError` silenced). Paired `clear_live()` — `"\r\x1b[K"`.
- `watched(call: Callable[[], int], *, target_dir: str, prefix: str, tasks_rel: str, period: float = 1.0) -> int` — reads `tasks_rel` (no file — empty list, countdown without "of M": `M=0` → ordinal/total omitted), builds `Watcher(emit=notice, live=screen_live())`, `begin`, daemon thread `while not stop.wait(period): tick(time())`, calls `call()`, in `finally`: `stop.set()`, `join(timeout=2)`, final `tick`, `clear_live()` (if live was set), `notice(summary)`. Returns `call()` code as-is; `call()` exception — re-raised after stopping the thread.

- [ ] **Step 1: tests:** `test_watched_returns_runner_code_and_stops` (call writes task transitions to DB and returns 3 → code 3, thread not alive, output contains `▶`/`✓` and summary), `test_watched_propagates_exception_and_stops`, `test_no_tty_no_live_line` (`DFL_SCREEN_FD` — pipe → no `\r` in read output), `test_passthrough_no_live_line` (`DFL_VERBOSITY=3`), `test_live_line_on_tty` (pty via `os.openpty()` → output contains `\r  TASK-` and final `\r\x1b[K`).
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS + ruff.
- [ ] **Step 5:** commit `feat(dfl): progress on screen around runner call (#765)`.

### Task 4: Plug into both paths, documentation

**Files:** Modify `governance/auto_tasks.py` (`_spec_run`, `ops.spec_runner` call ~L295), `lite/personal/flow.py` (`_step_code_run` ~L924), `README.md` (subsection "Implementation progress" near "Manual checks…"), `TODO.md` (section #765, `@id:dfl-run-progress` `[x]`); Test `tests/test_governance_auto_tasks.py`, `tests/test_lite_personal_flow.py`

**Interfaces — Consumes:** Task 3 `watched`. Enterprise: `watched(lambda: ops.spec_runner(state.target_dir, _run_args(state)), target_dir=state.target_dir, prefix=f"{state.ws_id}-", tasks_rel=f"spec/{state.ws_id}-tasks.md")`; personal — same with `run` and `TASKS_PATH.format(ws_id=run.ws_id)`. `TUI_HINT` remains before the call.

- [ ] **Step 1: tests:** enterprise `test_spec_run_prints_progress_events` — fake `spec_runner` writes task `running→success` transition to `<target_dir>/spec/.executor-WS-1-state.db`, `tasks.md` with one task → output contains `✓ TASK-001 done` and `implementation: done 1 of 1`; RUN_ARGS and return code unchanged. Personal `test_code_run_prints_progress_summary` — same via `_advance`. Existing tests (fake without DB) — green: without DB summary `done 0 of N`, `progress unavailable` after 0s is not printed.
- [ ] **Step 2:** FAIL. **Step 3:** Plug in + README + TODO.
- [ ] **Step 4:** `uv run --group governance pytest tests/test_governance_run_progress.py tests/test_governance_auto_tasks.py tests/test_lite_personal_flow.py tests/test_lite_dfl.py -q` → PASS; full run in background → green.
- [ ] **Step 5:** commit `feat(dfl): implementation progress in both paths (#765)`.
