# `dfl report`: delivering colleague errors to devtools — design

Date: 2026-11-12. Status: draft awaiting owner approval.

## 1. Why

Colleagues install DarkFactory (`install.sh`, `dfl`) on their machines and test repos.
When `dfl` stops, everything needed for investigation lives only on the
colleague's machine: terminal output, `out/governance-runs/<run>/`, versions. Currently
the owner receives this manually — by pasting into chat or via ssh (live Linux run
11–12.11, `dfl init-repo` without `origin/HEAD` → devtools#744).

Goal — one command for the colleague, after which the owner has **information
sufficient to start investigating the error** (owner's wording), without
communicating with the colleague.

## 2. Owner decisions

- The report — not the full run journal, but sufficient to start investigating.
- Colleagues are running DarkFactory on **test** repos for now.
- Reports go as **public issues in `andrei-shtanakov/devtools`** — publicity
  accepted. The `atp` umbrella is private, colleagues don't have access there.

## 3. Goals, non-goals, anti-goals

**Goals**

1. `dfl report` collects a report about the last `dfl` failure in the current repo,
   shows it in full and after confirmation opens an issue in devtools
   from the colleague's account (the `gh` that's already logged in).
2. Repeating the same error doesn't create more issues: the report goes as a comment in an already
   open issue with the same fingerprint.
3. `dfl` failure and run stop suggest a command: "report to developers:
   `dfl report`".

**Non-goals (v1)**

- Automatic submission without the colleague's involvement, background submissions, telemetry.
- Agent transcripts, bundle, colleague's repo code in the report.
- Automatic fix from the report. Investigation is done by the owner or agent at
  the owner's request (§8).
- Working (private) repos: they need a different channel (§10).
- Reports for non-`dfl` paths (`make behaviour-run`, strict).

**Anti-goals** (failure, even if "it works")

- A token, file contents from the repo, or transcript leaked into the public issue.
- The colleague submitted a report without seeing it.
- The report exists but doesn't explain which step failed and why.
- Each repeat of the same error creates a new issue.

## 4. Colleague flow

```
$ dfl run
…
dfl run: failure (code 2)
  reason:     …
  what to do: …
  report to developers: dfl report

$ dfl report
<full report as it will be sent>
Send to andrei-shtanakov/devtools as a public issue? [y/N] y
issue: https://github.com/andrei-shtanakov/devtools/issues/NNN
```

- `dfl report` without a terminal (stdin not tty) — doesn't ask and **doesn't send**:
  prints the report and fails "confirm submission in a terminal or use
  `--print`". No "send without confirmation" flag (anti-goal 2).
- `dfl report --print` — just print (e.g., to paste into chat).
- `dfl report` doesn't require test mode or a working config: in `main` it's
  handled before `_require_test_mode` — a broken config also needs to be
  reportable.
- Submission — from the person's `gh` profile: `accounts.human_gh_config_dir` from config,
  if config is readable, otherwise default `gh`. `gh` not logged in or no
  network — failure (code 2) with hint `dfl report --print`.
- No recorded failure for this repo — "no recorded failure", code 0, nothing
  is submitted.
- Repeat: if an open issue with the same fingerprint (§7) is found, the question reads
  "Add comment to …/issues/NNN?", the answer is a link to the comment.

## 5. What is recorded on failure

`dfl` on each invocation of **any subcommand** (except `report` itself) with
a non-zero code records a **failure record** for the repo:
`$XDG_STATE_HOME/darkfactory/failures/<repo-key>/last.json` (default
`~/.local/state/darkfactory/…`). Overwritten by the last failure; a successful
invocation doesn't touch it (a report about yesterday's failure stays available).

`<repo-key>` — first 16 hex of `sha256` of the realpath of the git repo root
(`git rev-parse --show-toplevel` from `--cwd`), and if `--cwd` is not a git repo — from
the realpath of `--cwd` itself. The `user_targets` key (directory name) doesn't work: it's
registered only by `run` (`lite/dfl.py`), and a failure before registration (no
`origin`, config, `init-repo`) would remain unrecorded. The record is made by the wrapper
around the entire `main` body, including `_require_test_mode`.

Record fields:

| Field | Source |
|---|---|
| `command`, `argv` | `dfl` invocation (arguments as-is; `--file` — only the filename) |
| `exit_code`, `time` (UTC) | invocation |
| `output_tail` | last 200 lines of what the colleague saw in the terminal (stdout+stderr of the invocation), see below |
| `run_ids` | runs of the repo that the invocation created or modified: snapshot of `(run_id, mtime run.json)` of repo runs before and after the invocation; none changed — the latest run of the repo with a note "invocation didn't change it"; no runs — empty |
| `cause` | reason (below) |
| `cwd_repo` | `origin` slug of the repo |

**Reason** (for title and fingerprint), first found:

1. `dfl` failure (`DflError`, `ConfigError`, `TargetsError`, `InitError`) —
   the "reason" part of the `refusal` block;
2. `stop-reason.txt` of the run from `run_ids` modified by the invocation — first line;
3. uncaught exception — `<Type>: <first line of message>`
   (full traceback — in `output_tail`); the wrapper catches it, writes the
   record and re-raises; code and output for the colleague remain unchanged;
4. otherwise — last non-empty line of the invocation output.

**Hint.** The line "report to developers: `dfl report`" is printed by the `main` wrapper
in stderr last on any non-zero code (not `refusal`), except when
`report` itself is called.

**Invocation output.** Main source — what the colleague saw: `dfl` failure,
runner messages, stop. Not all stops write `stop-reason.txt`
(`runner.py`, comment near the stop record), so the runner record alone is insufficient.
`dfl` duplicates **its own** output (`sys.stdout`/`sys.stderr` of the process — failures,
runner executing in the process, reprinted `git`/`gh` errors) to
a ring buffer; descriptors 1 and 2 are not touched.

Output of child processes (`spec-runner`, `claude`) writing directly to the terminal
does **not** go into the buffer — a correction from 2026-11-12 based on the final implementation review.
The first variant (replacing fd 1/2 with a pipe and reader threads) caused: `dfl` hanging
when the screen is closed (`dfl … | head`); child writing to a reused descriptor after
`dfl` exits; block buffering and shifted stdout/stderr order in child processes.
Price of the correction: on a failure inside `spec-runner` its own text won't be in the report — the runner
stop, its reason, and run journals on the colleague's machine remain. The failure record
is made after exiting the interception.

## 6. Report contents

The report is assembled at `dfl report` time from the failure record and machine state:

1. **Header:** command, code, time, repo slug.
2. **Where it stopped:** for each `run_id` from the record — `status`, `wave`,
   last operation in `ops` (JSON insertion order — this is the operation record order)
   and its status, `pr`; text from `stop-reason.txt`, if any.
3. **Output:** `output_tail` (200 lines, code block).
4. **Versions:** devtools commit (`git rev-parse HEAD` of the installed one), pins
   from `lite/components.toml` and actual HEAD of component clones, `claude --version`,
   `gh --version`, `uv --version`, `git --version`, OS and architecture, Python.
5. **Config:** `mode` and `[accounts]` logins — without profile paths and keys.
   Config not readable — line "config not readable: <reason>" (a frequent failure
   in itself), the report is assembled anyway.
6. **Fingerprint** (§7) as the last line.

Not included: transcripts (`author-transcripts/`), bundle files, `brief`, interview
answers, `answer.yaml` contents, environment variables.

**Redaction before showing** (applied to all report text):

- home directory → `~`;
- tokens by patterns (`gh[pousr]_…`, `github_pat_…`, `sk-ant-…`, `Bearer …`,
  `xox[abp]-…`, strings like `token = …`/`TOKEN=…`) → `<redacted>`;
- truncation to GitHub issue body limit (65 536 characters) with a note; output
  tail is cut first.

Redaction is a safety net, not a guarantee; the guarantee is showing the report to the colleague before submission.

## 7. Fingerprint and deduplication

Fingerprint — `sha256` of (`command`, last run operation name or
`"dfl"`, first line of the failure/stop "reason" after normalization: SHA,
numbers, paths, URLs, PR numbers and quoted content replaced with placeholders),
first 12 hex.

- Issue title: `[dfl-report] <command>: <reason, up to 80 characters> (fp <12hex>)`.
- Before creating, `dfl report` looks for an open issue in devtools with `fp <12hex>` in the
  title (`gh search issues` / `gh issue list --search`). Found —
  comment with the report; not found — new issue.
- Labels: the colleague doesn't have rights in devtools, can't set labels. Reports
  are recognized by the `[dfl-report]` prefix; the `dfl-report` label is added when investigating
  by the owner or agent (§8).

## 8. Processing at the owner's side

v1 — without automation on the devtools side:

- Find new ones: `gh issue list --search "[dfl-report] in:title" --state open`.
- Investigation — owner or agent on request ("investigate the reports"): read the report,
  reproduce, file a fix via the normal path (issue → PR), close the report
  with a link to the PR, add label `dfl-report`.
- Further (outside v1, by owner decision): scheduled investigation agent on VPS,
  integration with conductor. Trigger — a flow of reports inconvenient to investigate manually.

## 9. Left for the implementer

- Exact set of token patterns and fingerprint normalization rules — in code with
  tests for each pattern.
- Issue body format (Markdown), if it contains everything from §6.
- Module names: expected `lite/report.py` (collection, redaction, submission),
  `lite/failure_log.py` or part of `report.py` (failure record and output duplication)
  and edit to `lite/dfl.py`, notes
  `docs/darkfactory-for-colleagues.md` (section "If something broke").

## 10. Constraints and future work

- The report is public. For working repos this channel doesn't work: a private one is needed
  (a private report repo with colleague access, or file-based delivery). Decide when
  the first colleague with a working repo appears.
- The colleague's account is visible in the issue as the author — that's the feedback channel with them.
- GitHub API limits for issue creation from the colleague aren't considered (manual trigger).
- `make`/strict paths don't get reports.

## 11. Verification

- Tests: failure record on non-zero code and its absence on zero; output duplication
  including child process; redaction on each token pattern and on
  home directory; fingerprint is stable across different SHAs/paths/numbers and differs
  with different reasons; duplicate search → comment instead of issue; without tty — doesn't
  submit; `--print` — doesn't go to network; no record — code 0.
- Live verification: on the server (`betta-tester`) trigger a known failure
  (`dfl run` without `--subject` in a repo without runs), `dfl report` → issue in devtools,
  repeat → comment; close both manually.
