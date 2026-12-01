# `dfl report` Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `dfl` records every failure, and `dfl report` after displaying and confirming delivers a failure report as a public issue (or comment on a duplicate) in `andrei-shtanakov/devtools`.

**Architecture:** Three new modules in `lite/`: `failure_log.py` (repo key, failure record, run snapshot, reason), `tee.py` (stdout/stderr duplication at descriptor level into a ring buffer), `report.py` (collection, sanitization, fingerprint, sending via `gh`). `lite/dfl.py` gets the `cli()` entry point (tee + `main`), a failure record wrapper in `main`, and a `report` subcommand handled before `_require_test_mode`.

**Tech Stack:** Python 3.12 stdlib (`os.pipe`, `threading`, `hashlib`, `json`, `re`), `gh` CLI, pytest.

**Spec:** `docs/superpowers/specs/2026-11-12-dfl-report-design.md`

## Global Constraints

- Report target repo — `andrei-shtanakov/devtools` (constant `REPORT_REPO`).
- Failure record: `$XDG_STATE_HOME/darkfactory/failures/<repo-key>/last.json`; without absolute `XDG_STATE_HOME` — `~/.local/state`.
- `<repo-key>` — first 16 hex of `sha256` of realpath of `git rev-parse --show-toplevel` from `--cwd`, not git — from realpath of `--cwd`.
- Output tail — last 200 lines.
- Issue/comment body — no longer than 65 536 characters; output tail is trimmed, with a note.
- Title: `[dfl-report] <command>: <reason, ≤80 chars> (fp <12hex>)`.
- Hint: line `report to developers: dfl report` — in stderr last, on non-zero code for any subcommand except `report`.
- No sending without terminal confirmation; without tty — do not send.
- Sending — with profile `accounts.human_gh_config_dir`, if config is readable, otherwise default `gh`.
- Transcripts, bundle files, `brief`, interview answers, env — not included in the report.
- `lite/` outside authority-root; tests do not make network calls (`gh` — substituted).

## Review Focus

1. Uncaught exception in a subcommand: colleague sees the same traceback and code 1, failure record exists — test in Task 3.
2. Failure before target registration (not test config, `--cwd` not git): record exists, key from `--cwd` — test in Task 3.
3. Broken config in `dfl report`: report assembled with "config unreadable" string, sending via default `gh` — test in Task 5.
4. Token in output (`ghp_…` in `gh` message) does not reach the issue body neither in a new issue nor in a comment — test in Task 4.
5. Output from child process (`subprocess.run(["sh","-c","echo x >&2"])`) gets into the tail, and stays on screen — test in Task 2.

---

### Task 1: Failure record and run snapshot (`lite/failure_log.py`)

**Files:**
- Create: `lite/failure_log.py`
- Test: `tests/test_lite_failure_log.py`

**Interfaces:**
- Produces:
  - `repo_key(cwd: Path) -> str`
  - `record_path(cwd: Path, env: Mapping[str, str] = os.environ) -> Path`
  - `@dataclass(frozen=True) class FailureRecord: command: str; argv: list[str]; exit_code: int; time: str; output_tail: list[str]; run_ids: list[str]; runs_note: str; cwd_repo: str; cause: str`
  - `write(cwd: Path, rec: FailureRecord) -> None` (atomic: tmp + `os.replace`, directories `0o700`)
  - `load(cwd: Path) -> FailureRecord | None` (no file or broken JSON — `None`)
  - `RunsSnapshot = dict[str, float]`; `snapshot_runs() -> RunsSnapshot` (`run_id` → mtime of `run.json`, via `rs.all_run_ids()`)
  - `changed_runs(before: RunsSnapshot, after: RunsSnapshot, cwd: Path) -> tuple[list[str], str]` — `(ids, note)`; no changed ones → the most recent run whose `target_dir` realpath matches the repo root, and note `"the call did not change it"`; none found either → `([], "")`
  - `cause_from(exc: BaseException | None, run_ids: list[str], tail: list[str]) -> str` — spec §5 order: refusal exception → "reason" (part before first " — " outside quotes, same delimiter as `lite.output`); `stop-reason.txt` of changed run — first line; other exception — `f"{type(exc).__name__}: {first line}"`; otherwise last non-empty line of `tail`; all empty — `"reason not recorded"`
  - `REFUSALS: tuple[type[BaseException], ...]` filled in Task 3 (`DflError`, `ConfigError`, `TargetsError`, `InitError`) — here as parameter `refusals` in `cause_from` with default `()`

- [ ] **Step 1: Write the failing tests**

```python
def test_repo_key_same_for_subdir_of_git_repo(git_repo): ...
    # repo_key(git_repo) == repo_key(git_repo / "sub"); len == 16
def test_repo_key_non_git_uses_cwd(tmp_path): ...
    # repo_key(tmp_path/"a") != repo_key(tmp_path/"b")
def test_record_path_respects_absolute_xdg_state_home(tmp_path): ...
    # .../darkfactory/failures/<key>/last.json; relative XDG -> ~/.local/state
def test_write_then_load_roundtrip(tmp_path): ...
def test_load_missing_or_broken_is_none(tmp_path): ...
def test_changed_runs_detects_new_and_touched(runs_root): ...
def test_changed_runs_falls_back_to_latest_of_repo(runs_root): ...
    # note == "the call did not change it"
def test_cause_prefers_refusal_then_stop_reason_then_exception_then_tail(runs_root): ...
    # refusal "no 'a — b' — do" -> "no 'a — b'"
    # RuntimeError("boom\nx") -> "RuntimeError: boom"
    # tail ["", "last line", ""] -> "last line"; all empty -> "reason not recorded"
```

- [ ] **Step 2: Run** `uv run pytest tests/test_lite_failure_log.py -q` — FAIL (module missing).
- [ ] **Step 3: Implement** `lite/failure_log.py`. Extract the delimiter from `lite/output.py` into public `split_refusal(message) -> tuple[str, str, str]` and use it in both places.
- [ ] **Step 4: Run** `uv run pytest tests/test_lite_failure_log.py tests/test_lite_output.py -q` — PASS.
- [ ] **Step 5: Commit** `feat(dfl): failure record and run snapshot (lite/failure_log)`.

### Task 2: Output duplication (`lite/tee.py`)

**Files:**
- Create: `lite/tee.py`
- Test: `tests/test_lite_tee.py`

**Interfaces:**
- Produces: `@contextmanager def tee_output(max_lines: int = 200) -> Iterator[OutputTail]`; `class OutputTail: def lines(self) -> list[str]`.
- Behavior: on enter `sys.stdout/stderr.flush()`, `os.dup` descriptors 1 and 2, for each `os.pipe` + `os.dup2` to 1/2 and a reader thread, which writes bytes to the saved descriptor and appends lines to a shared `deque(maxlen=max_lines)` under a lock. On exit (and on exception) — flush, restore 1/2, close pipe ends, `join` threads, then `lines()` is full. Decoding `utf-8`, `errors="replace"`.

- [ ] **Step 1: Write the failing tests** (via `capfd`)

```python
def test_tee_keeps_screen_and_collects_python_and_child(capfd):
    with tee_output() as tail:
        print("py out"); print("py err", file=sys.stderr)
        subprocess.run(["sh", "-c", "echo child out; echo child err >&2"], check=True)
    out, err = capfd.readouterr()
    assert "py out" in out and "child out" in out
    assert "py err" in err and "child err" in err
    assert {"py out", "py err", "child out", "child err"} <= set(tail.lines())

def test_tee_keeps_last_n_lines(capfd): ...      # 250 lines, max_lines=200 -> last 200
def test_tee_restores_fds_on_exception(capfd): ...  # raise inside; after — print visible in capfd, tail filled
```

- [ ] **Step 2: Run** `uv run pytest tests/test_lite_tee.py -q` — FAIL.
- [ ] **Step 3: Implement** `lite/tee.py`.
- [ ] **Step 4: Run** — PASS (on macOS; on Linux — same CI).
- [ ] **Step 5: Commit** `feat(dfl): output duplication at descriptor level (lite/tee)`.

### Task 3: `main` wrapper — failure record and hint

**Files:**
- Modify: `lite/dfl.py` (`main`, `__main__`), `lite/init_repo.py` (only if `InitError` export is needed — may already exist)
- Test: `tests/test_lite_dfl.py`

**Interfaces:**
- Consumes: Task 1 (`snapshot_runs`, `changed_runs`, `cause_from`, `write`, `FailureRecord`), Task 2 (`tee_output`, `OutputTail`).
- Produces:
  - `REPORT_HINT = "report to developers: dfl report"`
  - `def cli(argv: list[str] | None = None) -> int` — `with tee_output() as tail: return main(argv, tail=tail.lines)`; `__main__` calls `cli()`.
  - `def main(argv: list[str] | None = None, *, tail: Callable[[], list[str]] = lambda: []) -> int` — argument parsing; `report` (Task 5) — before wrapper; for others: `before = snapshot_runs()`, body as now in `try`; on non-zero code or exception — `write(cwd, FailureRecord(...))`, print `REPORT_HINT` to stderr; non-refusal exception is re-raised after recording (code and traceback unchanged). Failure to record failure (`OSError`) does not change the code and does not print traceback — one line in stderr "failure recording failed: …".
  - `failure_log.REFUSALS` — tuple of `dfl` refusals.
  - `argv` in record: value after `--file` replaced with filename only.
  - `cwd_repo` — `origin` slug or `""`.

- [ ] **Step 1: Write the failing tests** (fixture `env`, `XDG_STATE_HOME` in tmp)

```python
def test_refusal_writes_failure_record_and_hint(env, capsys):
    assert env.run("run") == 2                          # first run without --subject
    rec = failure_log.load(env.tmp / "target")
    assert rec.command == "run" and rec.exit_code == 2
    assert rec.cause.startswith("no unfinished run")
    assert capsys.readouterr().err.rstrip().endswith(dfl.REPORT_HINT)

def test_success_keeps_previous_record(env): ...         # failure, then successful status -> record unchanged
def test_failure_before_registration_is_recorded(env, monkeypatch): ...  # mode strict -> record exists
def test_unhandled_exception_recorded_and_reraised(env, monkeypatch): ...
    # replace dfl.status -> raise RuntimeError("boom"); pytest.raises(RuntimeError); rec.cause == "RuntimeError: boom"
def test_file_argument_reduced_to_name(env): ...          # answer --file /abs/x/answer.yaml -> "answer.yaml" in argv
def test_record_write_failure_keeps_exit_code(env, monkeypatch): ...
def test_cli_tail_contains_screen_output(env, capfd): ...  # dfl.cli([...]) -> rec.output_tail contains refusal line
```

- [ ] **Step 2: Run** `uv run pytest tests/test_lite_dfl.py -q` — new tests FAIL.
- [ ] **Step 3: Implement** in `lite/dfl.py`.
- [ ] **Step 4: Run** `uv run pytest tests/test_lite_dfl.py tests/test_lite_init_repo.py tests/test_lite_install.py -q` — PASS.
- [ ] **Step 5: Commit** `feat(dfl): record every call failure and dfl report hint`.

### Task 4: Report collection (`lite/report.py`, without sending)

**Files:**
- Create: `lite/report.py`
- Test: `tests/test_lite_report.py`

**Interfaces:**
- Consumes: Task 1 (`FailureRecord`, `load`).
- Produces:
  - `REPORT_REPO = "andrei-shtanakov/devtools"`, `BODY_LIMIT = 65_536`
  - `fingerprint(rec: FailureRecord, last_op: str) -> str` — 12 hex `sha256` of `"\n".join([rec.command, last_op or "dfl", normalize(rec.cause)])`
  - `normalize(text: str) -> str` — replace with placeholders: URL → `<url>`, `'…'`/`"…"` → `<q>`, absolute paths and `~/…` → `<path>`, hex ≥7 → `<sha>`, `#\d+` and numbers → `<n>`
  - `redact(text: str, home: Path) -> str` — `home` → `~`; tokens `gh[pousr]_[A-Za-z0-9]{20,}`, `github_pat_[A-Za-z0-9_]{20,}`, `sk-ant-[A-Za-z0-9_-]{10,}`, `Bearer\s+\S+`, `xox[abp]-[A-Za-z0-9-]+`, `(?i)(token|secret|password)\s*[=:]\s*\S+` → `<hidden>` (for the last one — the value)
  - `@dataclass(frozen=True) class Report: title: str; body: str; fp: str`
  - `build(rec: FailureRecord, facts: Facts) -> Report`; `@dataclass(frozen=True) class Facts: runs: list[dict]; versions: dict[str, str]; config: str` — `collect_facts(rec: FailureRecord) -> Facts` collects real data (runs via `rs.load`, `stop-reason.txt`; versions: `git -C <devtools> rev-parse HEAD`, pins `lite/components.toml` and HEAD of clones, `claude/gh/uv/git --version`, `platform.platform()`, `platform.machine()`, `sys.version`; config: `mode` + `accounts.human/agent` or `"config unreadable: <reason>"`); unavailable version — `"unavailable (<reason>)"`, not exception.
  - Body — Markdown: `## Where it stopped`, `## Output` (code block), `## Versions`, `## Config`, last line `fp <12hex>`. `redact` — applied to entire body and title. Exceeds `BODY_LIMIT` — trim start of output tail, with line `… (N lines truncated)`.

- [ ] **Step 1: Write the failing tests**

```python
def test_fingerprint_stable_across_sha_path_number_quote(): ...
def test_fingerprint_differs_by_cause_and_command(): ...
@pytest.mark.parametrize("token", ["ghp_" + "a"*36, "gho_" + "b"*36, "github_pat_" + "c"*40,
    "sk-ant-api03-xyz123abc", "Bearer abc.def", "xoxb-123-abc", "TOKEN=abc123"])
def test_redact_hides_token(token): assert token not in redact(f"x {token} y", Path("/h"))
def test_redact_home_to_tilde(): ...
def test_build_title_and_sections(): ...   # title format, all 4 sections, fp as last line
def test_build_never_includes_transcripts(runs_root): ...  # file author-transcripts/… with marker -> marker not in body
def test_build_truncates_to_body_limit(): ...  # tail of 200 lines of 1000 chars -> len(body) <= BODY_LIMIT, "truncated" present
def test_collect_facts_broken_config(monkeypatch): ...  # df_config.load -> ConfigError -> config.startswith("config unreadable")
```

- [ ] **Step 2: Run** `uv run pytest tests/test_lite_report.py -q` — FAIL.
- [ ] **Step 3: Implement** `lite/report.py` (collection and rendering).
- [ ] **Step 4: Run** — PASS.
- [ ] **Step 5: Commit** `feat(dfl): report collection — sanitization, fingerprint, composition (lite/report)`.

### Task 5: `dfl report` — display, confirmation, sending; quick-reference

**Files:**
- Modify: `lite/report.py`, `lite/dfl.py` (`_parser`, `main`), `docs/darkfactory-for-colleagues.md`
- Test: `tests/test_lite_report.py`, `tests/test_lite_dfl.py`

**Interfaces:**
- Consumes: Task 3 (`main`), Task 4 (`build`, `collect_facts`, `Report`).
- Produces:
  - `Gh = Callable[[list[str], Path | None], subprocess.CompletedProcess]` (argv, `GH_CONFIG_DIR` or `None`); `real_gh`.
  - `send(rep: Report, gh: Gh, profile: Path | None) -> str` — `gh issue list -R REPORT_REPO --state open --search "fp <fp> in:title" --json number,url,title`; match by substring `(fp <fp>)` in `title` → `gh issue comment <n> -R … --body-file -`, return comment URL; otherwise `gh issue create -R … --title … --body-file -` → issue URL. `gh` error → `ReportError` with reason and "— use dfl report --print".
  - `run_report(cwd: Path, *, print_only: bool, gh: Gh = real_gh, ask: Callable[[str], str] = input, is_tty: Callable[[], bool] = sys.stdin.isatty) -> int`: no record → `no recorded failure`, 0; print report (title + body); `print_only` → 0, no `gh`; not tty → refuse (code 2) "confirm sending in terminal or use --print"; question — `Send to andrei-shtanakov/devtools as public issue? [y/N] ` or when duplicate found `Add comment to <url>? [y/N] ` (duplicate search — before question); only `y`/`Y`/`yes` sends; colleague declines → "not sent", 0; success → print URL, 0.
  - profile: `df_config.load().accounts.human_gh_config_dir`, on `ConfigError` — `None`.
  - `_parser`: subcommand `report` with `--print` (`dest="print_only"`); `main` handles `report` before `_require_test_mode` and before the failure record wrapper; `report` refusals — via `refusal`, without `REPORT_HINT`.
- Quick-reference: section `## If something broke` (after "Updates and stopping"): `dfl report` shows the report and asks; sent as a public issue in devtools from your account; what is in it and what is not; `--print` — show only.

- [ ] **Step 1: Write the failing tests** (substituted `gh` writes calls to a list)

```python
def test_report_without_record_says_none(env, capsys): ...           # code 0, gh not called
def test_report_print_only_never_calls_gh(env_with_failure, capsys): ...
def test_report_no_tty_refuses_without_sending(env_with_failure): ...  # code 2, gh not called
def test_report_confirm_creates_issue(env_with_failure, capsys): ...  # ask -> "y"; argv contains issue create -R andrei-shtanakov/devtools; URL printed
def test_report_duplicate_goes_to_comment(env_with_failure): ...     # list returned title with (fp X) -> issue comment, not create
def test_report_decline_sends_nothing(env_with_failure): ...         # ask -> "" -> code 0, only list
def test_report_uses_human_profile_or_default(env_with_failure, monkeypatch): ...  # GH_CONFIG_DIR == human_gh_config_dir; ConfigError -> None
def test_report_works_with_broken_config(env_with_failure, monkeypatch): ...  # mode strict / broken config -> report prints
def test_report_gh_failure_suggests_print(env_with_failure): ...     # gh rc=1 -> code 2, "dfl report --print" in stderr
def test_report_token_not_in_sent_body(env_with_failure): ...        # tail with ghp_… -> body sent to gh without token (and in comment)
def test_report_does_not_overwrite_record(env_with_failure): ...     # report's own refusal does not write failure record
```

- [ ] **Step 2: Run** `uv run pytest tests/test_lite_report.py tests/test_lite_dfl.py -q` — FAIL.
- [ ] **Step 3: Implement** sending, subcommand, quick-reference section.
- [ ] **Step 4: Run** `uv run pytest tests/test_lite_*.py tests/test_df_config.py -q` and `uv run ruff check lite tests && uv run ruff format --check lite tests` — PASS.
- [ ] **Step 5: Commit** `feat(dfl): dfl report — display, confirmation, issue or comment in devtools`.

### Task 6: Live check (after PR review, before merge)

- [ ] On server (`ssh user@homelab 'bash -lc "…"'`, account `betta-tester`) — PR branch in `~/darkfactory/devtools`, `install.sh`.
- [ ] In repo without runs: `dfl run` → refusal, last line `report to developers: dfl report`.
- [ ] `dfl report --print` — report without tokens, no `/home/…` paths.
- [ ] Interactively (`ssh -t`) `dfl report` → `y` → issue in devtools; repeat `dfl run` + `dfl report` → comment on the same issue.
- [ ] Links to issue and comment — in PR body; close issue manually "verification #<PR>".
- [ ] Return server to master (`git switch master`, `install.sh`).
