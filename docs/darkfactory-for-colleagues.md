# DarkFactory for colleagues

A quick-start guide for a developer who is installing DarkFactory on their own Mac or
Linux and running it against their own repo. No knowledge of the ecosystem is required.

## What you get

One command, `dfl run --subject '…'`, runs the full chain:

1. a "customer" agent interviews you on the topic (questions appear in the terminal,
   you answer in text — see "Interview: how to answer");
2. from the interview a brief is prepared, `dfl run` opens a PR with the brief;
3. you merge the brief yourself;
4. `dfl run` approves the brief and starts the engineering run: it splits into
   waves and tasks on its own and launches `spec-runner run`;
5. the output is a reviewed PR with code. **Merging the code is your job** — the agent
   does not merge it.

Each `dfl run` call makes exactly one step forward and prints what comes next.

## What you need

- macOS or Linux (`install.sh` will refuse any other OS). On both — only `test` mode:
  the authoring sandbox (strict mode) exists only on macOS;
- `git`, `gh` (signed in: `gh auth login`), `uv`, `claude` (signed in), `make`,
  `jq` (on Linux these are usually installed via the `make` and `jq` packages);
- one GitHub account: it is the author, the reviewer, and the human (see "What is
  disabled");
- `sudo` is NOT needed for DarkFactory itself (only for the packages below).

## Before installation

Install any missing programs and sign in to `gh` and `claude`. Skip what is already
present; check: `git --version`, `gh --version`, `uv --version`, `claude --version`,
`make --version`, `jq --version`.

**macOS** (via [Homebrew](https://brew.sh)):

```sh
xcode-select --install          # git and make, if not yet installed
brew install gh jq uv
curl -fsSL https://claude.ai/install.sh | bash
```

**Linux** (Ubuntu/Debian; on other distributions use the same packages with your
package manager):

```sh
sudo apt update && sudo apt install -y git make jq gh
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -fsSL https://claude.ai/install.sh | bash
```

If `gh` is not in your distribution's repository or is too old, install it following the
[official instructions](https://github.com/cli/cli/blob/trunk/docs/install_linux.md).

**Sign in** (on both OSes):

```sh
gh auth login      # GitHub.com, HTTPS; use the account you will work with
claude             # on first run it will offer to sign in; then /exit
```

Verify that everything is reachable from a fresh terminal: `uv` and `claude` install to
`~/.local/bin` — if the commands are not found, add that directory to `PATH`
(a line in `~/.zshrc` or `~/.bashrc`) and open a new terminal.

Two pitfalls encountered in a live installation:

- **Working over `ssh` without a login shell.** `ssh host 'command'` does not read
  `~/.bashrc`, so `~/.local/bin` is not in `PATH` — `dfl`, `uv`, `claude` will be
  "not found". Use a login shell: `ssh host 'bash -lc "dfl status"'`.
- **Multiple copies of `gh`.** An old copy in `~/.local/bin` shadows the system one.
  `which -a gh` will show all; keep only one fresh copy.

## Installation

```sh
git clone https://github.com/andrei-shtanakov/devtools ~/darkfactory/devtools \
  && sh ~/darkfactory/devtools/install.sh
```

`install.sh` checks the OS (macOS or Linux), the presence of `git`, `gh`, `uv`,
`claude`, `make`, `jq`, and that you are signed in to `gh`, then sets up the devtools
environment (`uv sync --frozen`) and runs the installer. The installer clones the repos
pinned in `lite/components.toml` next to devtools (into `~/darkfactory/`):

- `discovery` — installed as a catalog dependency (`uv sync`);
- `spec-runner` — installed as a tool (`uv tool install`), provides `spec-runner run`.

It then writes a config and wrapper:

- config `~/.config/darkfactory/config.toml` (mode `test`, your GitHub login for all
  roles). The login is taken from `--login`, otherwise from `gh api user` (confirmed
  with a prompt; `--yes` skips the prompt if the login was auto-detected). An existing
  config is not overwritten; if it is not in `test` mode, a warning is printed;
- wrapper `~/.local/bin/dfl`. If that directory is not in `PATH`, the installer will
  print the `export PATH=…` line for your shell.

Options: `sh install.sh --login <login> --yes`.

## Repo preparation: `dfl init-repo`

From your repo's directory (it must be on the default branch, with a clean tree and
`origin` on GitHub):

```sh
cd ~/code/my-repo
dfl init-repo
```

If `origin/HEAD` is missing (the repo was set up via `git init` and `git remote add`
rather than `git clone`), `dfl` will run `git remote set-head origin -a` itself and
say so. `dfl` rejection messages appear in a separate block: command and exit code,
"reason" and "what to do".

The command opens a PR with DarkFactory templates (profiles, review-kit, spec-runner
config), attaches the `human-merge-required` label, and asks you to **merge it
yourself**. If a prep PR is already open, a repeated call finds it and does not create
a duplicate; a foreign PR on the same branch is a rejection.

The PR also appends any missing `.gitignore` lines for caches left behind by task
execution (`__pycache__/`, `*.pyc`, `.venv/`, `.pytest_cache/`, `.ruff_cache/`):
without them the working tree is dirty after a run and PR acceptance stops. Your
existing lines are not touched; if everything is already there the file is not changed,
and if `.gitignore` does not exist it is created.

Rejections (exit code 2, with reason):

- the default branch **requires reviews**: mandatory approving-review or code-owner
  review (branch rules and rulesets). While the agent runs under your account, GitHub
  will not let you approve your own PR, so such a rule blocks every merge. `dfl` does
  not modify someone else's branch protection — remove the requirement yourself. If
  the rules could not be read (no permissions, `gh` error), that is also a rejection,
  not "no rules": check `gh auth status`;
- files at the destination already exist in the repo (conflict) — nothing was created,
  rename or remove them; `.gitignore` is considered a conflict only if it is not a
  regular file (a symlink or directory);
- leftovers from an interrupted run: branch `darkfactory/init-repo` exists locally or
  on origin without a PR. Clean up:

  ```sh
  git branch -D darkfactory/init-repo
  git push origin --delete darkfactory/init-repo
  ```

## Running

A new pipeline `dfl run --subject` starts only in a prepared repo: the `dfl init-repo`
PR has been merged and pulled (`git pull`) — the working tree contains
`profiles/team-exp.yaml`, `scripts/review/local.sh`, and `spec-runner.config.yaml`.
Otherwise: rejection "repo not prepared: missing … — run dfl init-repo first, merge
its PR, and git pull".

```sh
cd ~/code/my-repo
dfl run --subject 'add CSV export of reports'   # interview: question, you answer in text
# … an empty line submits the answer; repeat until the end of the interview (/stop — pause,
#   dfl run — resume; dfl interview — what has been collected so far) …
# then dfl run opens the brief PR automatically
# merge the brief PR in GitHub
dfl run                                          # approval + engineering run
# the engineering run may also ask questions — answer in the same conversation
dfl run                                          # (after a stop) continue
dfl status                                       # list runs and what comes next
```

## How much dfl prints

By default `dfl` is quiet: 1–3 result lines per call. If an action is required from
you (merge a PR, answer a question), it is always visible. Verbosity is controlled by
the `-v` flag (before or after the subcommand: `dfl -v run`, `dfl run -vv`); flags
accumulate, above three means the same as three.

| Level | What appears on screen |
|---|---|
| 0 (no flag) | test-mode line; step result; required action; rejection as "reason / what to do"; interview questions and replies as a conversation; on failure — reason and `details: dfl log` (for commands without a log — `report to developers: dfl report`) |
| 1 (`-v`) | same, plus command hints: `dfl status`, `dfl interview`, `dfl correct`, `dfl report`, "new topic: dfl run --subject …", `dfl abandon` |
| 2 (`-vv`) | same, plus brief state: run id, frame, status, PR and wave number if any, and which steps the runner completed in this call (from the run log) |
| 3 (`-vvv`) | everything: full test banner, runner and child-process output live, runner hints (`make …`, `discovery answer …`) |

The default level can be set via `DFL_VERBOSITY=0..3` (the flag takes precedence). An
invalid value is treated as 0 and prints one warning line.

Example `dfl run` output at level 0. Brief awaiting your merge:

```text
test mode: 11 checks relaxed — list: dfl status -v

brief awaiting your merge: https://github.com/<owner>/<repo>/pull/7 — after merging run dfl run again
```

Stop with a reason (non-zero exit code):

```text
test mode: 11 checks relaxed — list: dfl status -v

run <id> stopped: <reason from stop-reason.txt>
details: dfl log
```

Runner and child-program output does not go to the screen, but nothing is lost: it is
written to the call log.

- `dfl log` — full log of the last call; `dfl log -n 2` — the second-to-last;
  `dfl log --list` — list (time, command, exit code). No logs: "no logs".
  If the shown call ended with a non-zero code, a reminder
  `report to developers: dfl report` appears at the end. `dfl log -n N` where N
  exceeds the number of logs is a rejection (exit code 2); `dfl log --list` shows all.
- Logs are written by `dfl run`, `dfl answer`, `dfl correct`, and `dfl init-repo`;
  `dfl status`, `dfl interview`, `dfl abandon`, `dfl log`, and `dfl report` do not,
  so `dfl status` after a failure does not replace "the last log".
- The last 20 logs per repo are retained (the log referenced by the last-failure
  entry is not deleted).
- `dfl status -v` adds the full list of test-mode relaxations and the config path;
  `dfl status -vv` adds the operation statuses for each run.

## Interview: how to answer

The interview is a conversation in the terminal. `dfl run --subject '…'` prints a
question, you answer in plain text, `dfl` asks the next one — until the interview
is complete, then it moves on (brief). No YAML or item IDs are needed.

```text
Question 1 (goals): Why is the report export needed and for whom?
(empty line to send)
> For accounting, once a month.
· Columns: date, amount, counterparty.
·
… thinking · 00:07
Question 2 (user tasks): …
```

- **Answer** — any text over multiple lines: first line after `>`, continuation after
  `·` (the answer is not sent yet, `dfl` awaits more input); **an empty line** ends and
  sends the answer. While the agent processes the answer, a `… thinking · MM:SS` line
  runs at the bottom — no input needed then. An empty answer does not skip the question
  — the same question will be asked again.
- **Clarification.** If the agent needs more details, it asks
  `Clarification: …` — answer in the same way. At most two clarifications per question.
- **Skip.** An answer of "skip" or "don't know" (to a question or clarification) moves
  on with what is available. "Skip" directly on a question is passed through as-is,
  without calling the agent.
- **Pause.** `/stop` on its own line, Ctrl-D, or Ctrl-C interrupts the interview
  (`interview paused — resume: dfl run`); nothing is lost, `dfl run` resumes from the
  same question. Ctrl-C while the agent is processing an answer or waiting for
  `discovery` does the same: the unsent answer is not recorded, the question will come
  again. Ctrl-C at any other time (e.g. during a pipeline step) prints "interrupted",
  without a traceback.
- The agent distributes the answer to items (goals, features, criteria…) silently, on
  its own. If parsing fails, it prints "could not parse the answer — please rephrase"
  or "answer not accepted — answer the question again", and the same question
  reappears.
- If an answer extends an already-recorded item (e.g. a question "what can wait?"
  about a feature's priority), the agent extends that item rather than creating a
  second one.
- **Top-up topics.** When all questions have been asked but mandatory topics are not
  covered (e.g. they were skipped), `dfl` asks about each one: `Missing: <topic> —
  describe it in your own words ("skip" — leave as is)`. The answer is appended to
  whatever was already given for that topic. Top-up happens once per conversation; if
  something remains unanswered, the next `dfl run` offers it again.
- **Acceptance criteria.** All topics are covered, but a feature or non-functional
  requirement has no way to verify it is fulfilled — the brief will not pass
  validation. In that case, after the questions, the agent proposes how to verify each
  such item using your own words from the interview, and `dfl` shows:
  `"<item>": check — <hypothesis>. Is that right? …`. "yes" (also "Yes.", "yes, that's
  right") — record it. If you meant something different, say it in your own words (a
  bare "no" prompts `dfl` to ask once for words): those words are recorded verbatim as
  your preference, the agent proposes a check again and records it without a second
  question (you will see `recorded: …`). If the agent could not propose it again, your
  words are still recorded, and the check will be proposed on the next `dfl run`. No
  numbers are expected from you: if a check requires a value you did not state, the
  agent creates an open question for the analyst or engineer (`find: …`). "skip" —
  leave the item as is; both it and any item the agent could not handle will be asked
  again by `dfl run`.
- **Engineer interview: links and verdicts.** The engineer brief validation requires
  each interface to be linked to a system, and each architectural preference to a
  system or constraint; and that every mandatory feature from the customer brief has a
  feasibility verdict. If that is not the case, after the questions `dfl` shows the
  proposed links (`"interface" → "system"`) and asks "Record like this?", then per
  feature: `FR-NN "…" — feasible as is?`. "yes" — feasible; any other answer is
  recorded as a discrepancy between the customer and the engineer (an open conflict in
  the brief; it does not fail validation).
- Each answer, clarification, and correction is at least one paid `claude` call
  (sometimes more: a retry if the agent replied in the wrong format or `discovery` did
  not accept what was collected).
- The conversation works only in a terminal and when `harness.author = claude` in the
  config. In a terminal without `claude`, `dfl run` prints a hint and exits with a
  rejection: "conversational interview requires harness.author = claude — use
  dfl answer --file answer.yaml".

The engineering run (after the brief is merged) may also ask questions — they appear in
the same conversation. You can also return to the interview with `dfl answer` (without
`--file`): it drives the conversation and immediately takes the `dfl run` step.

### What has been collected: `dfl interview`

```sh
dfl interview
```

Prints the topic, the current question (or "no more questions"), and the interview
topics with `[x]` for covered and `[ ]` for outstanding ones; below each — the current
items as `FR-01 body — Must; criterion: …; → G-01`. At the bottom, if something
prevents readiness, a "Blocking readiness" block in plain words. No agent call is
needed; the command changes nothing and works in any run status that has an interview.
Multiple pipelines: use `--subject '<topic>'`.

### Correcting collected data: `dfl correct`

```sh
dfl correct 'not weekly, but monthly'
```

One correction in plain text, without a conversation: the agent finds the affected
items and updates them. It prints what changed, as `FR-01: "was" → "now"` (for
fields — `FR-01 Priority: "…" → "…"`). If the correction is unclear, the agent does
not guess: it prints `Clarify: … — repeat dfl correct '<text with clarification>'`,
changing nothing; repeat the command with the clarification. If it did not understand
at all — "did not understand what to fix — please rephrase". Requires
`harness.author = claude`; at least one paid `claude` call. Multiple pipelines:
use `--subject '<topic>'`. When the interview is already finished and the brief is
assembled, a correction is rejected: "interview complete, brief already assembled —
the correction will not reach the brief" (`dfl interview` still works).

### Writing YAML yourself: `dfl answer --file`

For scripts and those who want to control the items manually. Without a terminal
(script, CI, input not from a terminal) there is no conversation — `dfl run` places
the question in `dfl pending` and prints "awaiting answer: <question> …" (see "Without
a terminal" below); `dfl answer --file answer.yaml` works there too, while `dfl answer`
without `--file` is rejected ("no terminal: dfl answer --file answer.yaml"). In a
terminal `dfl run` prints the question and a hint "answer: dfl answer --file
answer.yaml"; without `harness.author = claude` it exits with a rejection (see above).
Runner lines `discovery answer …` and hints `make …` do not appear on screen (they are
in the call log — `dfl log`; on screen only with `-vvv`) — do not run them: `discovery`
is not in `PATH`, the needed call is made by `dfl answer`.

The answer is a YAML file: `text:` — your answer in plain words, `entries:` — items for
the question's topic. **Interview coverage is counted only from `entries:`**: the
interview does not finish on `text:` alone, no matter how much you answer. Item `id` has
a topic prefix (goals `G-`, personas `P-`, tasks `J-`, features `FR-`, non-functionals
`NFR-`, constraints `CON-`, metrics `M-`, out-of-scope `OUT-`); `FR` — with `traces`
to `G`/`J`, `Priority`, and `Acceptance`; `NFR` — with `Acceptance` or `Target`;
`M` — with `traces` to `G`:

```yaml
text: |
  The report is needed by accounting once a month; columns: date, amount, counterparty.
entries:
  - id: FR-01
    body: monthly report export to CSV with columns date, amount, counterparty
    traces: [G-01, J-01]
    Priority: Must
    Acceptance: file opens in a spreadsheet editor, three columns, one row per transaction
```

Then:

```sh
dfl answer --file answer.yaml
```

`dfl answer --file` passes the file to the pinned `discovery` (the one installed by
`install.sh`) and immediately takes the next `dfl run` step: prints the next question
or, when questions are finished, moves on (brief). Write a fresh answer for each
question (you can overwrite the same file). If `discovery` does not accept the answer
(e.g. `text:` key is missing), the rejection names the reason — fix the file and
repeat `dfl answer --file answer.yaml`. To correct an already-given answer:
`dfl answer --question <question-id> --supersede --file answer.yaml` (id from the
`question <id>` line in the runner output); `--question` and `--supersede` only work
together with `--file`. `dfl status` shows "next: answer: dfl answer --file
answer.yaml" while the run is waiting for an answer.

## Without a terminal (`dfl pending` / `dfl reply`)

When `dfl run` is not at a terminal (script, CI, the Claude Code Desktop skill — see
["Via Claude Code Desktop"](#via-claude-code-desktop) below), the question on which
the run is waiting for a human does not disappear: it is recorded in the run. You can
also use this manually:

```sh
dfl pending [--json]                  # which question is waiting for an answer (and its id)
dfl reply --id <id> --text '…'        # record an answer
dfl run                               # continue with this answer
```

`dfl status` also shows a "awaiting answer: …" line (one per unfinished run); after
`dfl reply`, both `pending` and `status` print "answer recorded — continue: dfl run".
An answer is valid only for the question that is currently waiting: if the run moved on
to a different question, the previous answer is not applied. Flags must be written in
full (`--text`, not `--te`). Currently supported:

- review pause (`review`): "next"; at design and decomposition stages — also remarks in
  plain words (for a personal-track brief — "next" only, remarks to a brief in the
  terminal);
- deletion/removal/edit confirmation (`remarks-confirm`: "Delete D-02 …?", "Drop Must
  …?", "Accept edit …?"): `1`, the question word, or "yes" to confirm; `2`, "keep",
  or "no" to decline;
- edge-check findings resolution (`edge`): option number, "own: …", or
  "disagree: <why>";
- manual checks (`manual`): `1` or `passed`; `2` or `failed[: note]`; `3` or
  `passed with caveat: <text>`.

The answer is validated immediately: an unrecognised answer is rejected by `dfl reply`
with a hint, and the question remains waiting. Resuming does not repeat already-paid
work: a stage edit is saved (`owner-revise.json`), edge-check resolution is taken from
cache, the round number and the waiting-round findings are remembered
(`edge-wait.json`). If a stage file was edited manually, the saved edit is discarded
and recomputed. A node edited manually while an edge-check question is waiting resets
the saved findings on the personal track (re-check); in enterprise, such an edit is
caught by the wave re-check after rewriting.

Enterprise interview without a terminal — also via `dfl pending`: interview question,
top-up of an uncovered topic, and fixing brief-validation findings. Substantive
answer — `dfl answer --items <file> --id <id>` (layout, built by the skill from the
`prompt` in `dfl pending --json`) or `dfl answer --file`; "skip" and feasibility
verdicts — `dfl reply`. Customer questions per brief contract v1.3: requirement
category, process/data/quality/operations owners, who and by which date will confirm
assumptions — `dfl reply` as text; speed and cost expectations and a missing
translation table row — `dfl answer --items` (for speed/cost you can also
`dfl reply "unknown"`). If `dfl run` is running in a terminal, it simply asks the same
question live.

Personal track without a terminal: the interview is driven by the skill. Cycle:
`dfl run` → `dfl pending --json` → `dfl note --id <id> --role agent|human --text '…'`
for each reply (agent question options use `--option '…'`, one flag per option) →
`dfl brief --id <id> --file brief.json` → the user sees a "Correct?" summary built by
`dfl` itself → `dfl reply --id <id> --text yes` → `dfl run`. If the brief has
problems, `dfl brief` exits with code 1 and lists them — the skill fixes the brief and
resubmits; `--accept-uncovered` accepts the brief as-is: features without a criterion
and all validation remarks go into "To clarify". Any answer other than "yes" (or "1")
is a correction: the interview continues and the brief is assembled again. Corrections
are written in plain words: a bare "2" or "fix:" without text is not accepted by
`dfl reply`. Remarks to the brief at a review pause (`--review brief`) are also
accepted via `dfl reply`.

## Via Claude Code Desktop

`install.sh` (see [Installation](#installation)) also installs the `darkfactory` skill
to `~/.claude/skills/darkfactory` (it contains a `.installed-by-darkfactory` file; the
installer prints `Skill: <path>`). If a directory with that name already exists but was
not created by the installer, the installation refuses and overwrites nothing. A
repeated `install.sh` replaces the skill directory entirely — your edits inside it will
be lost. Restart Claude Code Desktop after installation, otherwise it will not see the
skill. The skill allows itself `dfl` calls without confirmation
(`allowed-tools: Bash(dfl:*)`); if Desktop still asks permission for each `dfl`, that
is not a bug — allow it.

To start: open the repo you are working on in Desktop (not devtools) and write, for
example: "new DarkFactory topic: <what you want to do>". Claude then drives the
conversation: asks which track (personal or enterprise), runs `dfl run`, relays
questions, records your answers via `dfl reply` / `dfl answer` / `dfl note` /
`dfl brief`, and runs `dfl run` again. To resume later: "continue the dfl run" or
"what is dfl waiting for" (looks at `dfl status` and `dfl pending`). The table of
"which question takes which answer" lives in
[`skills/darkfactory/reference.md`](../skills/darkfactory/reference.md) and is not
repeated here.

What is important to know:

- Claude names options and hints as suggestions. If you agreed, the record says
  "accepted suggestion: …", not "you said".
- The skill does not merge or close PRs. Where your merge is needed (e.g. the
  enterprise brief PR, the code integration-PR), `dfl` prints "merge <link>"; the
  skill gives that link, says what to look at, and waits for your "merged". Spec-PRs on
  the personal track in test mode are merged by `dfl` itself, as in the terminal.
- Long steps: every `dfl run` and `dfl answer --items` is run in the background by the
  skill and waits for the completion notification — otherwise the tool would time out
  mid-paid-call. While the step runs, the skill does not call other state-changing
  `dfl` commands. Before `dfl run` after your "yes" on "Correct?", it warns: this run
  may pass design, tasks, spec-PR, and code execution without stopping — tens of
  minutes or more. No live progress; for "how's it going" the skill uses
  `dfl status -v`.
- A `dfl` rejection is shown as-is; the skill suggests the step from "what to do" and
  does not look for workarounds or write run files by hand.
- The terminal path is unchanged: `dfl run` in the terminal works as before, and both
  approaches can be alternated within one run.

## Abandoning the pipeline: `dfl abandon`

If the pipeline cannot be continued (the brief PR was closed without merging, the
interview went off track, the stop cannot be resolved) or is simply no longer needed:

```sh
dfl abandon
```

Its run directories (customer and engineering) are moved to
`~/darkfactory/devtools/out/governance-runs-abandoned/<UTC time>/` — this is
reversible: move the directory back to `out/governance-runs/`. Open pipeline PRs
(brief, tasks) are not touched by `dfl abandon` — close them yourself. After this
`dfl run --subject` starts a new topic. If there are several unfinished pipelines,
use `dfl abandon --subject '<topic>'`. An actively-running pipeline (`dfl run` in
another terminal) cannot be abandoned — rejection.

- `dfl run --stakeholder <role>` changes the interviewer role (default `customer`).
- `dfl status` only reads the run log: no forge calls, no side effects.
- After a break (closed the terminal, stopped for a reason) simply run `dfl run`.
- When the code is reviewed, `dfl run` prints: "code PR reviewed: <url>; merge is on
  you". If the code PR was merged before acceptance validated its head (e.g. acceptance
  failed and you merged it yourself), `dfl run` prints "code PR merged without
  automatic acceptance: <url>; pipeline finished". If review approved the head but
  acceptance did not complete (e.g. red checks) and you merged the PR yourself —
  "code PR merged by human after approving review, acceptance incomplete: <url>;
  pipeline finished".
- `dfl status` for a finished pipeline prints "merge <url> — pipeline finished; new
  topic: dfl run --subject '<topic>'", and if the merge is already recorded — "pipeline
  finished (<url> merged); new topic: …". The "new topic" tail only appears if the repo
  has no other unfinished pipeline. A merge made after "reviewed" is not tracked by
  `dfl`: the pipeline is finished regardless.
- Parallel pipelines in one repo are not supported: while a run is not finished, a new
  `--subject` is rejected ("repo pipeline not finished … new topic does not start").
  Continue it with `dfl run` without `--subject` or abandon it with `dfl abandon`.
  If there are several unfinished ones, `dfl run` asks you to choose a topic.
- An unreadable run log blocks `dfl run`: the rejection names the directory. Fix it or
  remove it and retry.
- Brief PR closed without merging — the pipeline cannot be continued: `dfl run` rejects
  and names `dfl abandon`.
- Stop before the end of the engineering run — a line with the reason and
  `stopped_…` status in `dfl status`; resolve the reason and run `dfl run` again.
- Stops after the engineering run (task merge, `spec-runner run`, code PR check) do not
  change the status: the run stays `completed`, and both `dfl status` and the `dfl run`
  result print "pipeline stopped after the run — reason in the call log (dfl log);
  repeat dfl run". The pipeline is finished only when `dfl run` has printed
  "next: merge … — pipeline finished", "code PR reviewed: …", or one of the
  "code PR merged …; pipeline finished" messages.

`dfl` runs only in `test` mode; with any other `mode` it will reject. To enable test,
set `mode = "test"` in `~/.config/darkfactory/config.toml` manually — `install.sh`
does not overwrite an existing config, and reinstalling will not help.

## What is disabled in test mode

Test mode **deliberately relaxes protections**: it is for one person with one account,
not for team use. `dfl` prints one line on every invocation:
`test mode: 11 checks relaxed — list: dfl status -v`; the full list is in
`dfl status -v` and at level `-vvv`. Disabled:

- the approval policy repo is not used: the approver is accounts.human
- authoring sandbox: claude runs as a plain user process (no sandbox-exec, no admission, no keychain token)
- target allowlist: the target is from targets.toml next to the config, the fleet manifest is optional
- review approval: verdict is published as a comment (GitHub does not allow you to approve your own PR), verdict is mandatory
- df trust root (/etc/df/trust.toml) is not used: act — by merge (pre-migration mode)
- human act not required (test): candidate-PR is merged by the runner after green checks
- actor class not applied (test): finalize does not check the actor class; kill switch is active
- human task approval not required (test): tasks-PR, spec approve, and approve-PR are handled by the runner
- code PR merge is on you (test): acceptance validates the code PR but does not merge it
- no checks (test): the PR has no .github/workflows and no checks — no CI wait; CI checks outside GitHub Actions that arrive after 2 minutes are not counted
- single GitHub account: accounts.human may coincide with accounts.agent

In plain words: one account for everything; no authoring sandbox (it exists only in
strict mode) — the author agent runs with your permissions; task and candidate-PR
approval is automatic; reviews come as comments, not approvals.

Repo without CI: if a PR has no checks and `.github/workflows` on its head has no
files, after several polls with an empty check list the pipeline skips the wait with a
note "no checks (test)". Workflows exist but no checks yet — waits as normal.

Limitation: if the repo's CI runs outside GitHub Actions (external status or App) and
its checks arrive after 2 minutes, in test mode this reads as "no checks" and
spec/candidate-PRs are merged without them. The fix is a workflow in
`.github/workflows` (then the pipeline waits) or strict mode.

## Stops at semantic checks (edge-check)

Each specification wave is reviewed by a model reviewer (edge-check). The run stops
with status `stopped_review`, and `dfl` prints a summary ("semantic node check: 1
blocking finding, 6 recommendations"), the findings themselves, and what to fix: the
node file in the bundle, the target checkout, and the wave branch. Only blocking
findings (`blocker`, `major`) and an unrated rule item fail the check; `minor` are
recommendations and can be left. A stop with no blocking findings is called out by
`dfl` ("stopped with no blocking findings") without suggesting a file edit: run
`dfl run` again; if it repeats — `dfl report`.

### Resolving findings in conversation

In a terminal with `harness.author = claude`, `dfl run` does not simply stop — it
walks through the blocking findings with you:

1. The agent sorts the findings. Editorial ones (phrasing, typo, imprecision) it fixes
   itself; real decisions ("what matters more", "should we remove the requirement") are
   asked one by one — 2–3 options, one recommended. Besides those you can always
   answer "own: …", "disagree: <why>", or "skip" (stop, resume later with `dfl run`).
   If an option deletes or downgrades a requirement, that is stated in the option
   itself ("deletes: …; downgrades: …").
2. The author rewrites the node file. If it removed a requirement or downgraded a Must
   without your choosing that, the rewrite is rolled back, the file is restored, and
   the run stops with the name of that item.
3. The check repeats within the same call. At most 2 rounds per wave per call; `dfl`
   prints the number of paid calls (and when the resolution ended in a stop).
   If it did not converge — summary and choice: another round (`dfl run`), manual file
   edit, or `dfl abandon`.

Your answers are recorded in the run log `edge-decisions.jsonl` and remain effective
after a stop: the next `dfl run` does not ask what you already answered, and a chosen
deletion or requirement downgrade stays allowed.

"Disagree" is recorded in the node as "Owner decision: … Reason: …", so the reviewer
can see your decision.

Test mode only: if the same finding reappears after "disagree" (node already rewritten,
finding persists) or this is the last round, an option "accept the node despite the
finding" is added. Acceptance is bound to the rule, severity, and the exact node text
and is recorded in the run log `edge-decisions.jsonl`; it is also named in the
candidate-PR description. If the node text changes after acceptance (rewritten or
edited manually), the acceptance stops being effective: `dfl` asks again, explains why
("node text changed after your acceptance"), and offers to accept again. In strict mode
this option is not available.

Acceptance overrides the entire rule verdict, not a single finding. If one rule
produced multiple findings for the same node text (e.g. "goal G-03 not covered" and
"goal G-05 not covered"), `dfl` still asks about each finding separately with its own
options, and adds an option "accept the node despite all 2 findings of rule R1
(overrides their answers; …)" to each such question. Choosing it skips the remaining
questions for that rule, and any answers already given for it stop being effective.
Findings of this rule that the agent will fix itself are listed under the first question.

Acceptance despite is only possible for a FAIL that the reviewer fully explained with
findings. If that is not the case, `dfl` names the reason once and does not offer the
option: "rule item of edge … not rated — repeat the check", "edge … with no blocking
findings — fix the node per findings", "edge … check did not complete (ERROR) — repeat
the check". An inapplicable edge (N/A) does not block acceptance: it is counted as
passed. `dfl` only advises re-checking where it can help.

If after acceptance you answer the same rule differently, the acceptance is revoked —
for `dfl` and for the pipeline alike.

The agent does not edit recommendations (`minor`).

The author agent receives the edge rules for its own node in the assignment, so there
are fewer findings on the first try.

Example (level 0):

```
semantic node check: 2 blocking findings, 3 recommendations
will fix myself: 1; questions for you: up to 1
finding R4 major (10-requirements.md:[12, 14]): deadline of FR-03 not aligned with limit of FR-05
What matters more — the deadline or the limit?
  1. keep limit 100, remove deadline, downgrades: FR-03 (recommended)
  2. keep deadline, remove limit, deletes: FR-05
"own: …" · "disagree: <why>" · "skip" — stop
> 1
node rewritten (10-requirements.md): 2 findings; re-checking
```

The previous behaviour (no resolution, "fix the file yourself": edit the node file, do
not commit — the runner commits — repeat `dfl run`) is preserved where resolution is
not applicable: no terminal or `harness.author` is not `claude`; reviewer failure;
FAIL without findings; gate stop. If the check did not complete (reviewer failure:
crashed, returned wrong format; no rule set), `dfl` prints "semantic node check failed
— reviewer error, nothing wrong with your file" and suggests repeating `dfl run`;
details with `-v`. For a bundle gate stop (`stopped_gate`) the reason names the file
with the gate output; the output itself with `-v`. Each round is a paid call. Known
limitation (devtools#728): the reviewer is non-deterministic and its rules may pull the
same spot in different directions. Two automatic rounds are run by `dfl` itself; if the
same finding still returns (the summary writes "repeating — sign of devtools#728"), do
not run `dfl run` again for yet another round — abandon the run (`dfl abandon`) or
report it.

## Not supported in test mode

`criteria-close` (closing criteria) is not supported in test mode.

## Updates and stops

- Update: `sh ~/darkfactory/devtools/install.sh` again (after `git pull` in devtools).
  It moves components to the pinned commits and rewrites `dfl`; the config is not
  touched.
- Reinstalling **rejects mid-run**: "Unfinished DarkFactory runs: …" (exit code 2) —
  components are not updated in the middle of a run. An unfinished run includes a
  `completed` engineering run whose post-run chain has not reached a reviewed code PR.
  Finish them (`dfl run`) or abandon them (`dfl abandon`) in the repo directory and
  retry.
- Also rejected (before any changes: all component clones are checked at once) when
  there are local changes in a component clone, when the branch is non-standard
  (expected: detached HEAD on the pinned commit), or when `origin` does not match.
- `git` failure (no network, no access) — rejection with the git error text; check
  the network and access and repeat `install.sh`. A failed fresh clone is deleted;
  a retry starts fresh.
- `--yes` without a `gh` login and running without a terminal (cannot prompt for
  login) — rejection "provide --login <login>".

## If something is broken: `dfl report`

Every failed `dfl` call is remembered (the last failure in that repo). If the call
wrote a log, the last line at level 0 is `details: dfl log`; the hint
`report to developers: dfl report` appears with `-v`, for calls without a log, and on
`dfl` crashes.

```sh
dfl report             # show the report and ask whether to send
dfl report --print     # just show it (e.g. to paste in a chat)
dfl report --with-log  # same but the tail comes from the call log, with git, gh, review output
```

`dfl report` prints the full report and asks
`Send to <repo> as a public issue? [y/N]`, where `<repo>` is the devtools repo you
installed DarkFactory from (by this guide — `andrei-shtanakov/devtools`). Only `y`
sends: the issue is opened **publicly** from your GitHub account (the `gh` profile from
`accounts.human_gh_config_dir`). If the same failure already has an open issue, the
question becomes "Add a comment to …?" — the duplicate goes there, not as a new issue.
Without a terminal the report is not sent.

The report contains: command and exit code, reason, where the run stopped (status, last
operation, `stop-reason.txt`), tail of the failed call's output, versions of devtools,
components, `claude`, `gh`, `uv`, `git`, OS, and mode with logins from the config.
The home directory is replaced with `~`; only known secret patterns are redacted
(GitHub, GitLab, AWS, Anthropic, Slack, JWT tokens, passwords in `key=…` form, private
key blocks) — code and filenames from review and `git` output remain as-is. **Not
included:** agent transcripts, bundle files, brief, interview answers, environment
variables. Before pressing `y`, read the report: redaction is a safeguard, not a
guarantee.

The output tail by default covers `dfl` and runner (Python-level) lines, **without
child-program output** (`spec-runner`, `git`, `gh`, review): they may contain code and
filenames from the target repo, and the report is public. If that output is needed for
diagnosis, add `--with-log`: the report then includes the last 200 lines of the failed
call's log (`dfl log`; for a call with `-vvv` there is no runner log — the tail is as
before). When a log exists but the flag is absent, `dfl report` reminds you with a line
`full child-process output (git, gh, review) from the log not included; add:
dfl report --with-log`. The default runner lines may also name files and PRs of the
target repo and quote `git`/`gh` errors.

`dfl report` works even with a broken config — that is also a failure worth reporting.
