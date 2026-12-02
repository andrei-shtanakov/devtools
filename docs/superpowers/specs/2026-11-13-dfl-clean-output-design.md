# Clean `dfl` output: verbosity levels and full log on demand

Date: 2026-11-13. Status: design draft. Package `lite/` (outside authority-root).

## 1. Why

A live `dfl` run on Linux (12–13.11) showed: too many lines on screen. There's the test mode banner as a list, service lines from the runner
(`_step_interview: …`, `wave N: …`, `resume: …`), output from child processes
(spec-runner, review-pr.sh, git, gh) and operator make-hints. The colleague needs
to understand two things: what happened and what they should do now. These lines drown that out.

Owner decision (13.11):

- Service info and state should be output via a separate command.
- Verbosity is selected by flag:
  - `-v` — with command hints;
  - `-vv` — with hints and minimal process state report;
  - `-vvv` — verbose, roughly as now.
- Without a flag the minimum remains.

## 2. Goals, non-goals, anti-goals

**Goals**

- By default 1–3 lines of result per `dfl` call on screen:
  - what happened;
  - if a human action is required — exactly which one (merge a PR, answer
    a question).
- Flags `-v`, `-vv`, `-vvv` add information in steps.
- Nothing is lost: full output (what used to go to screen) is always
  written to the call log. `dfl log` shows it afterwards.

**Non-goals**

- Change the runner and `make`-path output (`governance/runner.py` and others). The
  `make` path for the operator stays as-is.
- Change exit codes and pipeline step logic.
- Color, progress bars, localization.

**Anti-goals** (failure, even if formally works)

- Person doesn't see that they're expected to act. Waiting for a merge or answer and
  a failure with "what to do" are always shown, at any level.
- Interactive interview conversation (question, answer, clarifications) becomes
  invisible or hangs.
- A failure looks like success. Non-zero code always gives a reason line and path to
  the log.
- Test mode becomes invisible. One line about it remains at any level.

## 3. Levels

| Level | What appears on screen |
|---|---|
| 0 (no flag) | test mode line; step result; required action; failure as "reason / what to do" block; interview conversation questions and replies; on failure — reason and `details: dfl log` |
| 1 (`-v`) | same, plus command hints: `dfl status`, `dfl interview`, `dfl correct`, `dfl report`, "new topic: dfl run --subject …", `dfl abandon` |
| 2 (`-vv`) | same, plus brief state: run id, frame, status, PR and wave number if any, and which steps the runner passed in this call (from the run journal) |
| 3 (`-vvv`) | everything, as before this design: full test banner, runner and child process output live, runner hints (`make …`, `discovery answer …`) |

The boundary between levels 0 and 1: an action without which the pipeline stalls
is a **result**, not a hint, so it's visible at level 0. Example: "brief
is waiting for your merge: <url> — after merging run dfl run again". A hint is an
optional command that may help.

Flags can appear before and after the subcommand: `dfl -v run` and `dfl run -vv`. Flags
stack; above 3 — same as 3. Environment variable `DFL_VERBOSITY=0..3`
sets the default level for those who always want `-v`; the flag is stronger.
An invalid variable value is treated as 0 and gives one warning line. *(Variable — design author's decision.)*

## 4. Test mode line

`df_config` gets `test_banner_line(cfg) -> str | None`. Example:

`test mode: N checks relaxed — list: dfl status -v`

N — number of `TEST_RELAXATIONS`. In strict the function returns `None`.

- `dfl` at levels 0–2 prints this one line.
- At level 3 the previous full `test_banner` (header and list) is printed.
- `dfl status -v` prints the full list in the header.

The runner banner (`runner._print_test_banner`, stderr) on the `dfl` path goes to
the log, like all runner output (§4.1). No duplicates on screen.

### 4.1. Call log and what leaves the screen

The log is written only by commands that execute a pipeline step or call
discovery: `run`, `answer`, `correct`, `init-repo`. Commands `status`,
`interview`, `abandon`, `log` and `report` don't write a log. Otherwise the first
`dfl status` after a failure would become "the last log". Path:

`$XDG_STATE_HOME/darkfactory/logs/<repo_key>/<UTC-time>-<command>.log`

`repo_key` is the same as in `lite.failure_log`. The log is opened in `main` after
argument parsing, one per call. An argparse parse error doesn't write a log.

The last 20 logs per repo are kept. Rotation doesn't delete the log referenced by the current
failure record (`last.json` → `log_path`). *(Command set and rotation rule — design author's decision.)*

**Interception boundary.** Only what executes the runner is intercepted:

- `spec_loop.main` calls;
- `brief_transition.main` calls.

This is roughly the places where `quiet_interview_hints` and `tee` currently work. During
such a call, at levels 0–2:

1. First, `sys.stdout` and `sys.stderr` are flushed.
2. Then descriptors 1 and 2 are redirected (`os.dup2`) to the log file opened
   for append.
3. After the call, including on exception and Ctrl-C (`finally`), the previous
   descriptors are restored, and the streams are flushed again.

Child processes inherit the file, not the screen. A child surviving the call
writes to the log, not to a reused descriptor.

Why this way and not a pipe with a thread. Interception via pipe was rejected by the final
review of `dfl report`: hanging when the screen is closed, writing to a reused
fd, and output order (`2026-11-12-dfl-report-design.md` §5). Redirect to a regular file
is free from all three problems: no thread or pipe, and when the screen is closed
writing goes to a file. Accepted limitation: if a child process asks something
interactively in the terminal, at levels 0–2 its question won't be visible.
No known such places on the `dfl` path: review, authoring and
`discovery` are non-interactive. For `gh` and `git` in interception,
`GH_PROMPT_DISABLED=1` and `GIT_TERMINAL_PROMPT=0` are set, so instead of a question there's a
failure with reason in the log. If this choice turns out to be wrong, the person will see
"silence" until timeout; remedy — `-vvv`.

At level 3 there's no interception: everything goes to screen as now. The log is still
written by `dfl`'s own lines and a note "level 3: runner output went to screen".
Combining live screen and file without pipe is impossible, and pipe was rejected.

Calls to discovery from `dfl` (`_discovery_answer`, `_discovery_status`, interview probe)
go through `subprocess.run(capture_output=True)`, and their output
is parsed. `dup2` doesn't affect them. Therefore their stdout and stderr are explicitly
appended to the log by `dfl` via `say(..., level=3)`: to screen — only at level 3.

Log order. `say` flushes `sys.stdout` and `sys.stderr` before writing to the
log, and the log is flushed after each write. This way `dfl` lines and child output
go in event order.

`dfl`'s own lines are always written to the log, regardless of level: result, hints,
state. So `dfl log` after a quiet run shows both the runner output
and what was on screen.

Interview conversation (`_run_chatting`, `_converse`) is not intercepted. Questions,
answers and clarifications go through regular `print` and `input` between step calls
that are intercepted. `quiet_interview_hints` remains: at level 3 runner hints are still
not needed, because the loop itself shows the question.

## 5. Step result at level 0

Previously the pipeline step result was printed by the runner. Now its output is in the log, so
`dfl` after the intercepted call formats the result itself from the run journal
(`rs.load`). It formats it with one function `_outcome(state, runs, code) -> str`,
next to `_next_hint`, using the same facts:

- `waiting_interview` and not a terminal (no chat).
  - `dfl` itself prints the current question text from `_discovery_status`, like
    `dfl interview` does, and then — "answer: dfl answer --file
    answer.yaml". This is level 0: without the question and action the pipeline stalls.
  - File format description (`ANSWER_FORMAT`) — level 1.
  - `_hint_if_waiting` is rewritten similarly. The phrase "to the question above" is removed:
    the runner's question is now in the log.
  - If the question wasn't read: "run <id> waiting for answer; question: dfl
    interview" and path to the log.
- `brief_ready`, and also messages "brief waiting for merge", "code PR reviewed" and
  "pipeline finished": existing `dfl` lines, unchanged.
- `stopped_*`: "run <id> stopped: <reason>". The reason is taken the same way
  as in `failure_log.cause_from` (stop-reason.txt, then exception message), truncated to one line.
  Followed by `details: dfl log`.
- Step code ≠ 0 without run or without reason: "step finished with code N —
  details: dfl log".
- Otherwise: "run <id>: <status>", and at level 1 — also `_next_hint`.
- Final review correction (anti-goal §2 is stronger than the previous point):
  states where the pipeline stalls pending a human action print their
  `_next_hint` at level 0 — verified code PR ("merge <url>"),
  `brief_ready` ("dfl run — will open brief PR …"), `waiting_human_merge` and
  a stopped chain after the engineer run (reason — in `dfl log`).
  A step that didn't change the run from `--run-id` prints "run <id> not changed by step: <status>"
  (without stop reason) and the same next step; waiting for answer on non-zero code adds
  "step finished with code N".

Failures (`refusal`) already have the form "reason / what to do" and are printed as-is
at any level. The `REPORT_HINT` hint on non-zero code moves to level 1. At level 0
instead it prints `details: dfl log`; `dfl log` at the end of output reminds about `dfl report`.

## 6. Commands

- **`dfl log [--list] [-n N]`** — new. Without arguments prints the last log
  for this repo in full. `-n N` prints the N-th from the end. `--list` prints the list
  of logs: time, command, code. No logs — one line "no logs", code 0. At the end
  of output there's a line "report to developers: dfl report" if the last
  call finished with non-zero code. `dfl log` itself doesn't write a log.
- **`dfl status`** — unchanged at level 0 (run lines and "next").
  `-v` adds the full list of test relaxations and path to config. `-vv`
  adds `ops` with their statuses per run (like runner's `print_status`,
  only for repo runs).
- **`dfl report`** — the output tail in the report comes from the call log on which
  the failure was recorded, not from the Python `tee` buffer. Same `redact` and same limit —
  last 200 lines. This way child process output also gets into the report:
  a delayed finding from the final review #746. The failure record gets the field
  `log_path` and call level. The tail from the log is taken only at levels 0–2.
  At level 3 the runner output went to screen, and it's not in the log. Then the
  previous `output_tail` from Python-`tee` is used — same as when no log exists (old
  record or command without a log).
  *(Design author's decision: the report is public. Child output may carry
  more sensitive content than `dfl`'s Python output; `redact` and
  `PUBLIC_WARNING` before submission remain, a separate point in review.)*
  **Correction (owner decision 2026-11-13, after #749):** tail from log — only
  with flag `dfl report --with-log`. By default — previous `output_tail`, without
  child process output; when a log exists `dfl report` reminds about the flag.

`tee` (Python level) stays as-is at all levels. It's the source of
`output_tail` for level 3, for commands without a log and for `dfl`'s own tracebacks.

## 7. What changes where

- `lite/output.py`:
  - process verbosity level (`set_verbosity`, `verbosity`);
  - `say(text, level=0, *, err=False)` — print if level ≥ `level`, and
    always write to current log;
  - `refusal` printed via `say(..., 0, err=True)`.
- `lite/runlog.py` (new):
  - log path and rotation;
  - `open_log(cwd, command) -> RunLog`;
  - context `captured(log)` — fd redirect at levels 0–2 and passthrough at 3;
  - `list_logs`, `read_log`.
- `lite/dfl.py`:
  - flags `-v` via shared parent parser (on `dfl` and each subcommand),
    `DFL_VERBOSITY`;
  - `captured(...)` around runner calls; discovery output — to log explicitly;
  - translate own `print` calls to `say` with levels per §3;
  - `_outcome`;
  - `log` subcommand;
  - `status -v/-vv`;
  - `log_path` in failure record.
- `governance/df_config.py`: `test_banner_line`. `test_banner` unchanged:
  the runner also prints it on the `make` path.
- `lite/report.py`: tail from log (§6).
- `docs/darkfactory-for-colleagues.md`: section on levels, `dfl log` and
  `DFL_VERBOSITY`; example output at level 0.
- `governance/runner.py` not touched.

## 8. Verification

Tests in `tests/lite/`. Each level is verified on the same
step scenario: a `spec_loop.main` stub prints to stdout and stderr and launches
a child `sh -c 'echo child'`. Verified:

- Level 0: no stub or child lines on screen. They are in the log. Result and
  test mode line on screen.
- Levels 1 and 2: hints and state are added, no runner output.
- Level 3: stub and child output on screen.
- Exception and KeyboardInterrupt inside interception: fd 1 and 2 restored (this
  is verified by writing to `sys.stdout` after exit), code 130 and "interrupted" line
  on screen.
- Waiting for merge, waiting for answer and failure visible at level 0.
- `dfl log`: last log, `-n`, `--list`, empty directory. Rotation: 21st log
  deletes the oldest.
- `DFL_VERBOSITY`: value, flag is stronger, garbage → 0 with warning.
- `dfl report`: tail from log, `redact` applied, old record without
  `log_path`.
- Interview conversation at level 0: question and replies visible. No discovery
  output on screen, it's in the log.
- Waiting for answer without terminal at level 0: question text on screen.
- `dfl status` after a failed `dfl run` doesn't create a log. `dfl log` shows
  the `run` log. Rotation doesn't delete the log from `last.json`.
- `dfl report` at level 3: tail from `output_tail`.

Live verification on the server (homelab, df-linux-smoke) at levels 0 and `-vvv`:

1. `dfl run`: interview → `/stop`.
2. `dfl log`.
3. Same step with `-vv`.

## 9. Left for the builder

- Exact wording of result and state lines (in English, in the style of
  existing `dfl` lines).
- Log filename format and `--list` line format.
- Distribution of existing `print` calls in `dfl.py` across levels, where §3 and §5
  leave a choice.
