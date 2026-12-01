# dfl run: visible progress during the implementation phase (#765)

Status: design, owner decisions from discussion 17.11.
Issue: devtools#765. Related: #766 (process control from Claude Code /
Desktop — next step, this design is its basis).

## 1. Why

In the live sdd-runner run (14.11) after the gates `dfl run` launched
`spec-runner run --all --strict --spec-prefix=… --integration-pr`, and the terminal
was silent for hours. Under `dfl` runner output goes to the call log, on screen — one
hint `TUI_HINT` ("progress in another terminal: spec-runner tui …").
What the owner needed to know at that moment (their words): **which task is running,
how many are left and whether the process is stuck**.

## 2. Goals, non-goals, anti-goals

**Goals**
- While implementation is running, the `dfl` window shows the runner's event history —
  **one new line per event** (owner's decision: "to see the history").
- The last line — **live countdown from the start of the current task**, updated
  every second, without extra words (owner's decision: "not 5 minutes, let alone 10"). It also shows "N of M" so "how many are left" is always visible.
- Both paths: enterprise and personal (both launch the runner via `Ops.spec_runner`).

**Non-goals**
- Cost — not shown (owner's decision 17.11: "not needed for now").
- Runner control from the window (pause, stop) — no.
- Fixing spec-runner — no (neighbor repo); everything is read from its stable
  contracts.
- Replacing `spec-runner tui` — no, it stays for details.

**Anti-goals**
- Progress slows down or breaks the runner (DB locks, observer crash fails the run).
- Countdown ticks when the runner has already died — a false "alive" signal.
- Event lines are lost or duplicated on a repeat `dfl run`.

## 3. Behavior

### 3.1 Event lines (history)

New line, at the moment of event:

```
▶ TASK-004 "find command" — started
✓ TASK-004 done · 18:42
↻ TASK-005 "reliability threshold" — attempt 2
✗ TASK-005 failed: <first error line>
```

- "started" — task moved to `running`;
- "done · MM:SS" (or "H:MM:SS") — `success`, time since task start;
- "attempt N" — new attempt of the same task after failure;
- "failed" — task `failed`; text — first line of `attempts.error`.

### 3.2 Live line (countdown)

Last line of the window, redrawn in place every second:

```
  TASK-005 · 5 of 16 · 03:17
```

- countdown — from `started_at` of the current task; "N of M" — current task number and total
  tasks in the run;
- between tasks (none `running`) — countdown from end of previous, without
  task number (my choice; builder may refine the form);
- **countdown runs only while the runner process is alive**. Runner finished —
  live line is erased, then normal `dfl` output (result/stop as now).
  A growing countdown without new events is itself the "taking long" signal — no words
  (owner's decision).

### 3.3 Result

After runner finishes, one line: `implementation: N of M done · H:MM:SS`
(total time), then — as now (PR, stop, manual checks #771).
Cost not shown.

### 3.4 Without a terminal

No TTY (output to file, CI) — only event lines and result; no live line
(`\r`-redraw in a file is garbage).

## 4. Data sources (my decisions)

- **spec-runner state file** `.executor-state.db` (SQLite) — declared
  stable ecosystem contract (`spec-runner/docs/state-schema.md`):
  `tasks(task_id, status, started_at, completed_at)` and
  `attempts(task_id, success, error, timestamp)` — all `stable`. Path — per
  spec-runner default for `--spec-prefix` (builder verifies against its `config.py`).
- **Task names and count** — from the run's `tasks.md` (dfl knows and
  renders it anyway), not from the DB.
- Reading **read-only** (`file:…?mode=ro`, URI), short queries,
  polling ~1–2 s; DB missing or busy — skip the tick, not an error.
- Observer — background thread alongside the blocking `ops.spec_runner(...)` call:
  reads DB, compares to previous tick snapshot, prints events;
  separate tick every second redraws the live line. Any observer error is suppressed (one line to log),
  run is not affected.
- Output to screen — via `notice` / `DFL_SCREEN_FD` (under `dfl` the runner's stdout
  is intercepted to log); live line — only when screen is a terminal.
- Repeat `dfl run` (run continuation, #767): events that existed before this
  launch start are not reprinted — snapshot is taken at runner start.

## 4a. Design review decisions (mine)

- **Counters.** M — all tasks in the run's `tasks.md`. "Done N" in result
  includes tasks done before the stop (like banner #767: "done 14 of
  16"). "N of M" in live line — ordinal number of current task in progress:
  done + 1. `skipped` counts as done (runner won't do it again).
- **DB path** — spec-runner default rule
  (`spec/.executor-{prefix}state.db`) plus `state_file` key from its config
  (root, legacy `spec/executor.config.yaml`, wrapper `executor:`);
  `change_id` dfl doesn't use. DB not appeared in 30s after start —
  one line `progress unavailable: no <path>` (wrong path shouldn't look like
  a silently healthy run); runner continues.
- **Task retry.** Live countdown — from start of current attempt ("↻ attempt N" line is itself the reset); "done · MM:SS" — full task time from first start in this launch.
- **Foundation for #766.** Observer delivers events to a receiver (callable);
  printing to screen is one of the receivers. #766 will attach its own.
- **`-vvv` (PASSTHROUGH).** Runner output goes directly to screen — only event
  lines, without live line (otherwise redraw interferes with output).

## 5. Connection to other work

- `TUI_HINT` remains as a startup line (for details), but is no longer the only one.
- #766 (access from Claude Code / Desktop) reuses the same event observer as the
  notification source.

## 6. Left for the builder

- Module and names (shared for both paths, like `governance/run_resume.py`).
- Exact time format (MM:SS / H:MM:SS), symbols ▶ ✓ ↻ ✗.
- DB polling period within 1–2 s.
