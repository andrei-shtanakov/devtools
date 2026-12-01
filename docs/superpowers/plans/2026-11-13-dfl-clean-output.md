# Clean dfl output — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** By default `dfl` shows 1–3 lines: the step result and the action
required from the human. The `-v`/`-vv`/`-vvv` flags add hints,
state, and full output. Full output is always written to a log, shown by
`dfl log`.

**Architecture:** Verbosity level and level-based printing live in
`lite/output.py`, the `say` function duplicates each line to the current log.
`lite/runlog.py` handles log files, rotation, and capturing the runner's and
its children's output via `os.dup2` to a file. `lite/dfl.py` parses flags, opens
the log, wraps runner calls, formulates the step result itself, and adds the
`log` command. `lite/report.py` takes the output tail from the log.

**Tech Stack:** Python 3.12, stdlib (`os.dup2`, `argparse`), pytest (`capfd`
for fd-level checks), uv, ruff, pyrefly.

**Spec:** `docs/superpowers/specs/2026-11-13-dfl-clean-output-design.md`

## Global Constraints

- `governance/runner.py` and other runner modules are not changed. The `make`
  path remains as before.
- Exit codes and pipeline step logic do not change.
- Levels: 0 — no flag, `-v`=1, `-vv`=2, `-vvv`=3. More than 3 is treated as 3.
- `DFL_VERBOSITY=0..3` sets the default level, the flag takes precedence. An invalid
  value is treated as 0 and prints one warning line.
- Flags are accepted both before and after the subcommand: `dfl -v run`, `dfl run -vv`.
- Only `run`, `answer`, `correct`, `init-repo` write a log. Path —
  `$XDG_STATE_HOME/darkfactory/logs/<repo_key>/<name>.log`, where `repo_key` is
  `lite.failure_log.repo_key`. 20 logs per repo are kept. The log from `last.json`
  (`log_path`) is not removed by rotation.
- At any level, always visible: test mode line, refusal as a block, required
  human action, text of the waiting question, and on failure — `details: dfl log`.
- When capturing, `GH_PROMPT_DISABLED=1` and
  `GIT_TERMINAL_PROMPT=0` are set in the environment.
- Lines for humans — in Russian, in the style of existing `dfl` lines.
  Identifiers and file names — in English.
- Owner login literals in code are forbidden (`test_no_owner_identities`).
- Tests run only over `tests/test_lite_*.py` and
  `tests/test_df_config.py`, the full set is not run:
  `uv run pytest tests/test_lite_*.py tests/test_df_config.py -q`. Before
  each commit: `uv run ruff format`, `uv run ruff check`, and
  `uv run pyrefly check` on changed files.

## Review Focus

1. Ctrl-C or exception while capture is active and a child is still writing: fd 1 and 2
   are restored, "interrupted" is visible on screen, exit code 130. Test in Task 2.
2. Screen closed (stdout is a pipe with closed read end, as with `| head`):
   capture does not hang or crash, output goes to file. Test in Task 2.
3. Log directory is not writable: `dfl` works, prints one line
   "log not writing: …" and runs without capture, as at level 3. Test in Task 3.
4. Two `dfl` calls in a row within one second: log names are different,
   rotation does not touch the fresh log. Test in Task 2.
5. Child writes non-UTF-8 bytes: `dfl log` and `dfl report` do not crash
   (`errors="replace"`). Test in Task 5.

---

### Task 1: Levels and `say` in `lite/output.py`; test mode line

**Files:**
- Modify: `lite/output.py`
- Modify: `governance/df_config.py` (next to `test_banner`)
- Test: `tests/test_lite_output.py`, `tests/test_df_config.py`

**Interfaces:**
- Produces:
  - `set_verbosity(level: int) -> None` — clamps to 0..3;
  - `verbosity() -> int`;
  - `set_sink(sink: TextIO | None) -> None` — current log, `None` — no log;
  - `say(text: str, level: int = 0, *, err: bool = False) -> None`;
  - `verbosity_from_env(env: Mapping[str, str]) -> tuple[int, str | None]` —
    returns level and warning or `None`;
  - `df_config.test_banner_line(cfg: DfConfig) -> str | None`.

`say` works as follows:

- if `verbosity() >= level`, prints to `sys.stdout` or `sys.stderr` (when
  `err`);
- regardless of level, if there is a sink: first `sys.stdout.flush()` and
  `sys.stderr.flush()`, then `sink.write(text + "\n")` and `sink.flush()`.

- [ ] **Step 1: Write the failing tests**

```python
def test_say_respects_level(capsys):
    set_verbosity(0); set_sink(None)
    say("result"); say("hint", 1)
    assert capsys.readouterr().out == "result\n"

def test_say_always_writes_sink(capsys):
    buf = io.StringIO(); set_verbosity(0); set_sink(buf)
    say("hidden", 3, err=True)
    assert capsys.readouterr().err == "" and buf.getvalue() == "hidden\n"
    set_sink(None)

def test_set_verbosity_clamps():
    set_verbosity(7); assert verbosity() == 3
    set_verbosity(-1); assert verbosity() == 0

@pytest.mark.parametrize("raw,level,warned", [
    ("", 0, False), ("2", 2, False), ("9", 3, False), ("abc", 0, True)])
def test_verbosity_from_env(raw, level, warned):
    got, warn = verbosity_from_env({"DFL_VERBOSITY": raw} if raw else {})
    assert got == level and (warn is not None) == warned
```

In `tests/test_df_config.py`:

```python
def test_test_banner_line_counts_relaxations(...):  # test config like neighboring tests
    line = df_config.test_banner_line(cfg)
    assert line == (f"test mode: {len(df_config.TEST_RELAXATIONS)} "
                    "checks relaxed — list: dfl status -v")

def test_test_banner_line_strict_none(...):
    assert df_config.test_banner_line(strict_cfg) is None
```

The value `"9"` in the test is treated as 3: the upper limit is a clamp, not
an invalid value. Only what is not a non-negative integer is considered invalid.

- [ ] **Step 2: Run them, expect FAIL** (ImportError/AttributeError)

`uv run pytest tests/test_lite_output.py tests/test_df_config.py -q`

- [ ] **Step 3: Implement.** Level and sink state — module-level variables.
  `test_banner` is not changed.

- [ ] **Step 4: Run, expect PASS**; ruff, pyrefly.

- [ ] **Step 5: Commit** `feat(lite): verbosity levels and say; test mode line`

---

### Task 2: `lite/runlog.py` — logs, rotation, capture

**Files:**
- Create: `lite/runlog.py`
- Test: `tests/test_lite_runlog.py`

**Interfaces:**
- Consumes: `lite.failure_log.repo_key`, and also `_home_state` or the
  `XDG_STATE_HOME` rule from `record_path`. Repeat the same rule: absolute
  `XDG_STATE_HOME`, otherwise `~/.local/state`.
- Produces:
  - `KEEP = 20`;
  - `log_dir(cwd: Path, env: Mapping[str, str] = os.environ) -> Path`;
  - `@dataclass class RunLog: path: Path; fh: TextIO`;
  - `open_log(cwd: Path, command: str, header: str, *, protect: Path | None) -> RunLog`.
    Creates directory `0o700`. File name —
    `<UTC %Y%m%dT%H%M%S%fZ>-<command>.log`, file is opened for appending
    (`encoding="utf-8"`, `errors="replace"`). The first line written is
    `# <header>`. Then `prune(dir, KEEP, protect)`.
  - `close_log(log: RunLog, code: int) -> None` — writes as last line
    `# exit code: <code>` and closes the file.
  - `prune(directory: Path, keep: int, protect: Path | None) -> None` —
    deletes the oldest by name, except `protect`.
  - `@contextmanager captured(log: RunLog | None, level: int) -> Iterator[None]`:
    - when `log is None` or `level >= 3` — pass-through;
    - otherwise: flush `sys.stdout`/`sys.stderr`, `log.fh.flush()`, `dup` fd 1 and 2,
      `dup2(log.fh.fileno(), 1/2)`, in `os.environ`
      `GH_PROMPT_DISABLED=1` and `GIT_TERMINAL_PROMPT=0`;
    - in `finally`: flush, restore fd and environment (previous values or
      their absence), close duplicates.
  - `@dataclass class LogInfo: path: Path; command: str; code: int | None`;
  - `list_logs(cwd: Path) -> list[LogInfo]` — from oldest to newest. Command
    is taken from the file name, exit code — from the last line `# exit code: N`, if
    absent — `None`.
  - `read_log(path: Path) -> str` — `errors="replace"`.

- [ ] **Step 1: Write the failing tests** (`capfd`, `XDG_STATE_HOME` → `tmp_path`)

```python
def test_captured_level0_hides_python_and_child(tmp_path, capfd):
    log = open_log(tmp_path, "run", "dfl run", protect=None)
    with captured(log, 0):
        print("runner-line"); sys.stdout.flush()
        subprocess.run(["sh", "-c", "echo child-line; echo child-err >&2"])
    print("after")
    close_log(log, 0)
    out, err = capfd.readouterr()
    assert "runner-line" not in out + err and "child-line" not in out + err
    assert "after" in out
    text = read_log(log.path)
    assert "runner-line" in text and "child-line" in text and "child-err" in text
    assert text.rstrip().endswith("# exit code: 0")

def test_captured_level3_passes_through(tmp_path, capfd): ...
    # same scenario with level=3: child-line on screen, not in log

def test_captured_restores_on_keyboardinterrupt(tmp_path, capfd):
    log = open_log(tmp_path, "run", "h", protect=None)
    with pytest.raises(KeyboardInterrupt):
        with captured(log, 0):
            raise KeyboardInterrupt
    print("visible"); sys.stdout.flush()
    assert "visible" in capfd.readouterr().out
    assert "GH_PROMPT_DISABLED" not in os.environ  # if not set before

def test_captured_with_closed_screen(tmp_path):
    # fd 1 → pipe with closed read end; inside captured print and child
    # do not raise BrokenPipeError, everything in log; fd 1 restored after exit
    ...

def test_prune_keeps_20_and_protected(tmp_path):
    # 22 files with increasing names; protect = the oldest
    # → protect and 20 newest remain (21 files)

def test_open_log_names_unique_back_to_back(tmp_path):
    a = open_log(tmp_path, "run", "h", protect=None)
    b = open_log(tmp_path, "run", "h", protect=None)
    assert a.path != b.path

def test_list_logs_parses_command_and_code(tmp_path): ...
    # closed with code 2 → code 2; unclosed → None; ordered by time
```

- [ ] **Step 2: Run, expect FAIL** (ModuleNotFoundError)

`uv run pytest tests/test_lite_runlog.py -q`

- [ ] **Step 3: Implement** per Interfaces.

- [ ] **Step 4: Run, expect PASS**; ruff, pyrefly.

- [ ] **Step 5: Commit** `feat(lite): dfl call log and runner output capture to file`

---

### Task 3: Flags, call log and capture in `dfl`; failure record

**Files:**
- Modify: `lite/dfl.py` (`main`, `_parser`, `_dispatch`, `_require_test_mode`,
  `_step`, `_engineer_step`, `_brief_step`, `_discovery`, `_record`)
- Modify: `lite/failure_log.py` (`FailureRecord`)
- Test: `tests/test_lite_dfl.py`, `tests/test_lite_failure_log.py`

**Interfaces:**
- Consumes: Task 1 (`set_verbosity`, `verbosity`, `set_sink`, `say`,
  `verbosity_from_env`, `test_banner_line`) and Task 2 (`open_log`, `close_log`,
  `captured`).
- Produces:
  - `LOGGED_COMMANDS = frozenset({"run", "answer", "correct", "init-repo"})`;
  - fields `FailureRecord.log_path: str = ""` and `FailureRecord.verbosity: int = 0`.
    Default values are needed so old records are readable;
  - module-level `_LOG: RunLog | None` for the current call. Read by `_record`.

Implementation rules:

- The `-v` flag is declared with `action="count"` in a parent parser. That
  parent is passed via `parents=` to both the root parser and each `add_parser`. Attributes
  get different names (`dest="verbose_root"` and `dest="verbose"`) and are
  summed. If there is no flag, the level is taken from `verbosity_from_env`, and
  the warning is printed via `say(..., 0, err=True)`.
- `main` opens the log only for `LOGGED_COMMANDS`, after argument parsing and
  after the test mode line:
  - log header — `dfl <command> <_public_argv> level N`;
  - `protect` — `Path(fl.load(cwd).log_path)`, if present;
  - `set_sink(log.fh)`;
  - if level 3 — line `say("level 3: runner output was on screen", 4)`.
    Level 4 does not exist, so the line goes only to the log.
  - `finally` around `_dispatch`: `close_log(log, code)` and `set_sink(None)`.
- If `open_log` raised `OSError`, print
  `say(f"log not writing: {err}", 0, err=True)` and proceed without log.
  `captured(None, …)` — pass-through.
- Calls to `spec_loop.main` and `bt.main` in `_step`, `_engineer_step`, and
  `_brief_step` are wrapped in `with captured(_LOG, verbosity()):`.
- `_discovery` after `subprocess.run` calls `say(done.stdout, 3)` and
  `say(done.stderr, 3, err=True)` for non-empty ones.
- `_require_test_mode`:
  - at level 3 — `say(df_config.test_banner(cfg))`;
  - otherwise — `say(df_config.test_banner_line(cfg))`;
  - then an empty line, as before.
- Refusal in `_dispatch` goes through `say(refusal(...), 0, err=True)`.
- `REPORT_HINT` on non-zero code is printed via `say(REPORT_HINT, 1, err=True)`,
  and before it `say("details: dfl log", 0, err=True)`. The second line is printed
  only if the call wrote a log; without a log — the previous `REPORT_HINT` at level 0.
- `_record` writes `log_path=str(_LOG.path) if _LOG else ""` and `verbosity=verbosity()`.
  `_record` runs deferred, when the log is already closed: save the path before
  closing, in a variable next to `_LOG`.

Existing tests in `tests/test_lite_dfl.py` that check lines of level
≥1 (`REPORT_HINT`, `ANSWER_FORMAT`, hints) are updated to use `-v` in argv.
Their expectations do not change, except for `REPORT_HINT`. No executor ruling needed:
the spec §3 requires this.

- [ ] **Step 1: Write the failing tests** in `tests/test_lite_dfl.py`
  (fixture `env`; `spec_main` fixture prints `"runner-line"`; use
  `capfd`)

```python
def test_level0_hides_runner_output_and_logs_it(env, capfd):
    _run(env, ["run", "--subject", "t"])
    out, err = capfd.readouterr()
    assert "runner-line" not in out + err
    assert "test mode:" in out and "relaxed" in out
    [info] = runlog.list_logs(env.repo_path)  # fixture field name — as is
    assert "runner-line" in runlog.read_log(info.path)

def test_vvv_shows_runner_output_and_full_banner(env, capfd):
    _run(env, ["run", "-vvv", "--subject", "t"])
    out, _ = capfd.readouterr()
    assert "runner-line" in out and df_config.TEST_BANNER_HEADER in out

def test_flag_before_and_after_subcommand_add_up(env): ...
    # dfl -v run -v → verbosity() == 2 during step (spec_main records)

def test_env_verbosity_default_and_flag_wins(env, monkeypatch): ...
def test_env_verbosity_garbage_warns(env, monkeypatch, capfd): ...

def test_status_writes_no_log(env, ...):
    # dfl status → runlog.list_logs empty

def test_log_dir_unwritable_runs_without_log(env, monkeypatch, capfd):
    # XDG_STATE_HOME → file, not directory → "log not writing:" in err,
    # runner-line on screen, step code unchanged

def test_failure_record_has_log_path_and_level(env, ...):
    # spec_main returns 3 → fl.load(cwd).log_path exists, verbosity == 0;
    # in err "details: dfl log", REPORT_HINT absent; with -v — present

def test_discovery_output_goes_to_log_only(env, ...):
    # _discovery with substituted subprocess.run (stdout "disc-out") at level 0:
    # not on screen, in log
```

In `tests/test_lite_failure_log.py`: an old record without `log_path` and
`verbosity` is read by `load` with empty default values.

- [ ] **Step 2: Run, expect FAIL**

`uv run pytest tests/test_lite_dfl.py tests/test_lite_failure_log.py -q`

- [ ] **Step 3: Implement** per the rules above; fix the affected existing
  tests (`-v`).

- [ ] **Step 4: Run lite scope, expect PASS**

`uv run pytest tests/test_lite_*.py tests/test_df_config.py -q`

- [ ] **Step 5: Commit** `feat(lite): dfl -v/-vv/-vvv, call log and runner output capture`

---

### Task 4: Step result, question on screen, hints and state by level, `status -v/-vv`

**Files:**
- Modify: `lite/dfl.py` (`run`, `_run_chatting`, `_step`, `_hint_if_waiting` →
  removed, `status`, new `_outcome`, `_state_lines`, `_say_question`)
- Test: `tests/test_lite_dfl.py`

**Interfaces:**
- Consumes: `say`, `verbosity`; `fl.snapshot_runs`, `fl.changed_runs`,
  `fl.cause_from`; `_next_hint`; `_discovery_status`; `ic.current_question`.
- Produces:
  - `_loop(argv: list[str], cwd: Path, *, chatting: bool) -> int` — unified
    wrapper for `spec_loop.main` calls, replacing direct calls in `_step`,
    `_engineer_step`, and `_brief_step`. Does the following:
    1. takes `before = fl.snapshot_runs()` and run ops before the step;
    2. executes `captured(...)` around `spec_loop.main(argv)`;
    3. from `fl.changed_runs(before, after, cwd)` takes the last changed
       run;
    4. prints step result `_outcome`, state `_state_lines`, and hint
       `_next_hint`.

    Thread `cwd` and `chatting` through `_step`: inner function
    signatures may be changed.
  - `_outcome(state: rs.RunState, code: int, *, chatting: bool) -> str | None`.
    Rules per spec §5:
    - `WAITING` and `chatting` → `None`: the question will be shown by the loop;
    - `WAITING` without chat → `None`, and the question is printed by `_say_question`;
    - `stopped_*` → `f"run {id} stopped: {cause}"`, where cause is the first
      line of `fl.cause_from(None, [id], [], refusals=REFUSALS)`;
    - `code != 0` without cause → `f"step finished with code {code}"`;
    - otherwise → `f"run {id}: {state.status}"`.

    Result is printed at level 0. When `code != 0`, the line `details: dfl log`
    is printed by `main` (Task 3). When `stopped_*` with `code == 0` it is printed by
    `_loop` itself. Per call — exactly one such line.
  - `_say_question(state: rs.RunState) -> None`. Prints at level 0 the text
    of the current question from `ic.current_question(_discovery_status(...))`, then
    `ANSWER_HINT`; `ANSWER_FORMAT` — at level 1. If the question could not be read
    (`None` or exception `InterviewStateError`/`OSError`), prints
    `f"run {id} waiting for answer; question: dfl interview"`.
  - `_state_lines(before_ops: dict, state: rs.RunState) -> list[str]` — level 2:
    - `f"{run_id} · {frame} · {status}"`, with `· PR #n` and `· wave w` appended if
      present;
    - `"steps: a, b"` — keys of `ops` whose status changed or appeared during
      the call;
    - if none — `"steps: —"`.
  - `_next_hint` is printed at level 1, as `f"next: {hint}"`.
  - `status`: at level 1 in the header — full `test_banner` and `config: <path>`
    (`df_config.canonical_config_path()`). At level 2 under each run —
    its `ops` as lines `f"  {key}: {status}"`. Level 0 is not changed.

Lines that `dfl` already prints itself ("brief awaiting your merge…", "PR with
code reviewed…", "…pipeline finished") remain at level 0 via `say` without
changing the text.

- [ ] **Step 1: Write the failing tests**

```python
def test_waiting_without_tty_shows_question_text(env, monkeypatch, capfd):
    # spec_main moves run to waiting_interview; _discovery_status substituted
    # → reply with question "Who is your customer?"; _is_tty False
    _run(env, ["run", "--subject", "t"])
    out, _ = capfd.readouterr()
    assert "Who is your customer?" in out and ANSWER_HINT in out
    assert "question above" not in out and "text (answer in your own words)" not in out

def test_waiting_question_unreadable_points_to_interview(...): ...
def test_stopped_run_prints_cause_and_log_hint(env, capfd):
    # stop-reason.txt "no repo permissions" → "stopped: no repo permissions" and
    # "details: dfl log" at level 0
def test_level1_adds_next_hint(...): ...   # "next:" present with -v, absent without
def test_level2_adds_state_lines(...): ... # "steps:" with -vv, absent with -v
def test_brief_waiting_merge_visible_at_level0(...): ...
def test_chatting_waiting_prints_no_answer_hint(...): ...
def test_status_v_lists_relaxations_and_config(...): ...
def test_status_vv_lists_ops(...): ...
```

- [ ] **Step 2: Run, expect FAIL** — `uv run pytest tests/test_lite_dfl.py -q`

- [ ] **Step 3: Implement**; remove `_hint_if_waiting` and its call.

- [ ] **Step 4: Run lite scope, expect PASS**

- [ ] **Step 5: Commit** `feat(lite): dfl step result from log, question on screen, hints and state by level`

---

### Task 5: `dfl log` and report tail from log

**Files:**
- Modify: `lite/dfl.py` (subcommand `log`), `lite/report.py` (`build`/tail)
- Test: `tests/test_lite_dfl.py`, `tests/test_lite_report.py`

**Interfaces:**
- Consumes: `runlog.list_logs`, `runlog.read_log`, `FailureRecord.log_path` and
  `.verbosity`.
- Produces:
  - `dfl log [--list] [-n N]`. Works before `_require_test_mode`, like `report`:
    no registration or config required.
    - Without arguments prints the last log in full.
    - `-n N` prints the N-th from the end, `-n 1` — same as without arguments. If
      N is greater than the number of logs — refusal block `refusal` with exit code 2.
    - `--list` prints lines `f"{time} {command} code {code or '—'}"` from
      newest to oldest.
    - If there are no logs — `no logs`, exit code 0.
    - If the shown log was closed with a non-zero code, the last line is
      `REPORT_HINT`.
    - `dfl log` does not print the test mode line and does not write a log.
  - `report.tail_lines(rec: FailureRecord) -> list[str]`:
    - if `rec.log_path`, `rec.verbosity < 3`, and the file is readable — last
      200 lines of `read_log`, without `# …` header and exit code lines;
    - otherwise — `rec.output_tail`.

    Used instead of `rec.output_tail` in body assembly, with the same
    `redact` applied to it.

- [ ] **Step 1: Write the failing tests**

```python
def test_log_prints_last_and_report_hint_on_failure(env, capfd): ...
def test_log_n_and_list(env, capfd): ...
def test_log_n_too_large_refused(env, capfd): ...
def test_log_empty(env, capfd): ...          # "no logs", exit code 0
def test_log_non_utf8_bytes(env, capfd):
    # log contains b"\xff\xfe" from child → print without exception
```

In `tests/test_lite_report.py`:

```python
def test_tail_from_log_includes_child_output_redacted(tmp_path): ...
    # log with "child-line" and "token=ghp_abc" → body has child-line, no token
def test_tail_level3_uses_output_tail(tmp_path): ...
def test_tail_missing_log_uses_output_tail(tmp_path): ...
def test_tail_caps_200_lines(tmp_path): ...
```

- [ ] **Step 2: Run, expect FAIL**

- [ ] **Step 3: Implement**

- [ ] **Step 4: Run lite scope, expect PASS**

- [ ] **Step 5: Commit** `feat(lite): dfl log; dfl report tail from call log`

---

### Task 6: Documentation

**Files:**
- Modify: `docs/darkfactory-for-colleagues.md`
- Test: `tests/test_lite_docs.py`, if it checks the list of `dfl` commands.
  Add `log` and flags wherever commands are listed.

Add section "How much `dfl` prints to screen":

- verbosity level table from spec §3;
- `DFL_VERBOSITY`;
- `dfl log` and `--list`/`-n`;
- that the log stores 20 calls;
- example output of `dfl run` at level 0 in two cases: waiting for brief merge and
  stopping with a reason.

Mentions of `dfl report` should be extended: the tail is taken from the log. Line texts in
examples must match the code from Tasks 3–5.

- [ ] **Step 1:** if `test_lite_docs.py` checks commands — add
  expectation for `dfl log`, run, expect FAIL.
- [ ] **Step 2:** update the document; run `uv run pytest tests/test_lite_docs.py -q` → PASS.
- [ ] **Step 3: Commit** `docs: dfl output levels and dfl log`

Live check on server (homelab, df-linux-smoke) — after merging, per
spec §8.
