# DarkFactory for colleagues

Russian version (the original): [darkfactory-for-colleagues.md](darkfactory-for-colleagues.md).

A guide for a developer who installs DarkFactory on their own Mac or Linux
machine and runs it on their own repo. You do not need to know the ecosystem.

## What you get

One command, `dfl run --subject '…'`, drives the chain:

1. the "customer" agent interviews you on the subject (the questions are in the
   terminal, you answer with text, see "Interview: how to answer");
2. a brief is prepared from the interview, `dfl run` opens a PR with the brief;
3. you merge the brief yourself;
4. `dfl run` approves the brief and starts the engineering run: it splits
   itself into waves and tasks and launches `spec-runner run`;
5. the result is a checked PR with the code. **Merging the code is yours**, the
   agent does not merge it.

Every call of `dfl run` makes exactly one step forward and prints what is next.

## Output language

`dfl` prints English by default (since 2026-12-03; before that the default
was Russian). Russian is chosen for a run:

- the flag `--lang ru` of `dfl run` — for a new run:
  `dfl run --lang ru --subject '…'` (only `dfl run` has this flag);
- the variable `DFL_LANG=ru` — for a new run without the flag and for calls
  that continue no run (`dfl init-repo`, `dfl status` in a repo without runs,
  `dfl log`, the installer). `export DFL_LANG=ru` in `~/.zshrc` or `~/.bashrc`
  makes all of them Russian;
- the order for a new run: `--lang` → `DFL_LANG` → `en`. An invalid value is
  a refusal with code 2, printed in the language of the other source if that
  one is valid (`DFL_LANG=ru` with `--lang xx` — Russian), otherwise in
  English;
- the language is stored in the run. Every later call that continues the run
  (`dfl run`, `dfl answer`, `dfl reply`, `dfl pending`, `dfl interview`,
  `dfl correct`, `dfl abandon`) follows the language of the run; the flag and
  the variable do not change it. A mismatch gives one warning line in the
  language of the run, for example "run <id> is kept in language en — ru from
  --lang/DFL_LANG is not applied". A new run always records its language,
  `en` included; a run with no recorded language was started while Russian
  was the default and stays Russian;
- `dfl --help` follows `--lang`/`DFL_LANG`.

The English answer words (`yes`, `next`, `skip`, `don't know`, `/stop`, `own:`,
`disagree:`, `keep`, `unknown`, `fix:`, `passed`/`failed`/`passed with caveat`)
are accepted in both languages, and so are the Russian ones from the Russian
guide.

This guide quotes the English output. Some output is still Russian in an
English run; below it is quoted as it is printed:

- everything printed by `governance/`: the runner and its steps, node
  approval, the stop reason (the text after "run <id> stopped:" and the
  content of `stop-reason.txt`), the reasons why a finding cannot be accepted,
  the note `проверок нет (test)`, and all enterprise artifacts (the bundle
  nodes, PR bodies);
- the category words of the discovery gate in the translation table of the
  brief, in question keys and in the brief itself: `делать`, `не делать`,
  `стоить`, `доказывать`, `данные`, `приёмка`, `эксплуатация`, `передача`
  (the gate requires the Russian word; on the screen `dfl` shows the word
  with an English label in brackets after it — in the same order `do`,
  `not do`, `cost`, `prove`, `data`, `acceptance`, `operations`, `handover`);
- the last line of every call log, `# код выхода: N` ("exit code: N");
- the checks of `install.sh` itself made before the installer starts (the OS,
  missing programs, `gh` not logged in);
- text written by you, by discovery and by the agents.

## What you need

- macOS or Linux (on another OS `install.sh` refuses). On both — only the
  `test` mode: the authoring sandbox (strict mode) exists only on macOS;
- `git`, `gh` (logged in: `gh auth login`), `uv`, `claude` (logged in), `make`,
  `jq` (on Linux they usually come as the packages `make` and `jq`);
- one GitHub account: it is the author, the reviewer and the human at once
  (see "What is switched off");
- sudo is not needed for the DarkFactory installation itself (only for the
  packages below).

## Before installing

Install the missing programs and log in to `gh` and `claude`. Skip what you
already have; the check: `git --version`, `gh --version`, `uv --version`,
`claude --version`, `make --version`, `jq --version`.

**macOS** (through [Homebrew](https://brew.sh)):

```sh
xcode-select --install          # git and make, if they are not there yet
brew install gh jq uv
curl -fsSL https://claude.ai/install.sh | bash
```

**Linux** (Ubuntu/Debian; on other distributions — the same packages with
their own package manager):

```sh
sudo apt update && sudo apt install -y git make jq gh
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -fsSL https://claude.ai/install.sh | bash
```

If the distribution's repository has no `gh` or a very old one — install it
by the [official instructions](https://github.com/cli/cli/blob/trunk/docs/install_linux.md).

**Logging in** (on both OSes):

```sh
gh auth login      # GitHub.com, HTTPS; the account you are going to work under
claude             # the first launch offers to log in; then /exit
```

Check that everything is visible from a new terminal: `uv` and `claude` are
installed into `~/.local/bin` — if the commands are not found, add this
directory to `PATH` (a line in `~/.zshrc` or `~/.bashrc`) and reopen the
terminal.

Two traps met on a live installation:

- **Working over `ssh` without a login shell.** `ssh host 'command'` does not
  read `~/.bashrc`, and `~/.local/bin` does not get into `PATH` — `dfl`, `uv`,
  `claude` are "not found". Run through a login shell:
  `ssh host 'bash -lc "dfl status"'`.
- **Several copies of `gh`.** An old copy in `~/.local/bin` shadows the system
  one. `which -a gh` shows them all; leave one fresh copy.

## Installation

```sh
git clone https://github.com/andrei-shtanakov/devtools ~/darkfactory/devtools \
  && sh ~/darkfactory/devtools/install.sh
```

`install.sh` checks the OS (macOS or Linux), the presence of `git`, `gh`, `uv`,
`claude`, `make`, `jq` and the login to `gh`,
then installs the devtools environment (`uv sync --frozen`) and starts the
installer. The installer clones next to devtools (into `~/darkfactory/`) the
repos from `lite/components.toml`, each pinned to a specific commit:

- `discovery` — installed as a dependency of the directory (`uv sync`);
- `spec-runner` — installed as a tool (`uv tool install`), provides
  `spec-runner run`.

Then it writes the config and the wrapper:

- the config `~/.config/darkfactory/config.toml` (the `test` mode, your GitHub
  login for all roles). The login is taken from `--login`, otherwise from
  `gh api user` (confirmed with a question; `--yes` — no questions, if the
  login was determined). An existing config is not overwritten; if it is not
  in the `test` mode, there is a warning;
- the wrapper `~/.local/bin/dfl`. If this directory is not in `PATH`, the
  installer prints the line `export PATH=…` for your shell.

Options: `sh install.sh --login <login> --yes`.

## Preparing the repo: `dfl init-repo`

From the directory of your repo (it must be on the default branch, the tree
clean, `origin` on GitHub):

```sh
cd ~/code/my-repo
dfl init-repo
```

If there is no `origin/HEAD` (the repo was assembled with `git init` and
`git remote add`, not `git clone`), `dfl` runs `git remote set-head origin -a`
itself and says so. `dfl` prints refusals as a separate block: the command and
the code, "reason:" and "what to do:".

The command opens a PR with the DarkFactory templates (profiles, review-kit,
the spec-runner config), puts the label `human-merge-required` on it and asks
you to **merge it yourself**. A repeated call finds your own already open
setup PR and does not duplicate it; someone else's PR with this branch is
a refusal.

In `.gitignore` the PR adds the missing lines for the caches left by task
execution (`__pycache__/`, `*.pyc`, `.venv/`, `.pytest_cache/`,
`.ruff_cache/`): without them the tree is dirty after a run and the acceptance
of the code PR stops. Your lines are not touched; if everything is already
there, the file does not change, and if there is no `.gitignore` — it is
created.

Refusals (code 2, with a reason):

- the default branch **requires a review**: a required approving review or
  a code owner review (branch rules and rulesets). While the agent works under
  your own account, GitHub does not let you approve your own PR, so such
  a rule would block every merge. `dfl` does not change protection it does not
  own — remove the requirement yourself. If the rules could not be read (no
  rights, a `gh` error), that is a refusal too, not "no rules": check
  `gh auth status`;
- the repo already has the destination files (a conflict) — nothing was
  created, rename or delete them; `.gitignore` counts as a conflict only if it
  is not a regular file (a link or a directory);
- leftovers of an interrupted call: the branch `darkfactory/init-repo` locally
  or on origin without a PR. Cleanup:

  ```sh
  git branch -D darkfactory/init-repo
  git push origin --delete darkfactory/init-repo
  ```

## Launch

`dfl run --subject` starts a new pipeline only in a prepared repo: the PR of
`dfl init-repo` is merged and pulled (`git pull`) — the working tree has
`profiles/team-exp.yaml`, `scripts/review/local.sh` and
`spec-runner.config.yaml`. Otherwise a refusal: "the repo is not prepared: …
missing — first dfl init-repo, merge its PR and git pull".

```sh
cd ~/code/my-repo
dfl run --subject 'add report export to CSV'   # interview: a question, you answer with text
# … an empty line ends the answer; and so on to the end of the interview (/stop — pause,
#   dfl run — continue; dfl interview — what has been collected) …
# then dfl run opens the brief PR by itself
# merge the brief PR in GitHub
dfl run                                              # approval + the engineering run
# the engineering run asks questions too — answer in the same conversation
dfl run                                              # (after a stop) continue
dfl status                                           # runs of the repo and what is next
```

## How much `dfl` prints

By default `dfl` is quiet: 1–3 lines of result per call. If an action is
expected from you (merge a PR, answer a question), it is always visible. The
level of detail is chosen with the flag `-v` (before or after the subcommand:
`dfl -v run`, `dfl run -vv`); the flags add up, more than three is the same as
three.

| Level | What is on the screen |
|---|---|
| 0 (no flag) | the test mode line; the result of the step; the required action; a refusal as a block "reason: / what to do:"; the questions and turns of the interview as a conversation; on a failure — the reason and `details: dfl log` (for commands without a log — `report to the developers: dfl report`) |
| 1 (`-v`) | the same, plus hints on commands: `dfl status`, `dfl interview`, `dfl correct`, `dfl report`, "a new subject: dfl run --subject …", `dfl abandon` |
| 2 (`-vv`) | the same, plus a short state: the run id, frame, status, the PR number and the wave, if any, and which steps the runner passed in this call (by the run journal) |
| 3 (`-vvv`) | everything: the full test banner, the output of the runner and of child processes live, the runner's hints (`make …`, `discovery answer …`) |

The default level can be set with the variable `DFL_VERBOSITY=0..3` (the flag
is stronger). An invalid value counts as 0 and gives one warning line.

Examples of `dfl run` at level 0. The brief awaits your merge:

```text
test mode: 11 checks relaxed — list: dfl status -v

the brief awaits your merge: https://github.com/<owner>/<repo>/pull/7 — after the merge, dfl run again
```

A stop with a reason (a nonzero code; the reason itself comes from the runner
and is in Russian):

```text
test mode: 11 checks relaxed — list: dfl status -v

run <id> stopped: <reason from stop-reason.txt>
details: dfl log
```

The output of the runner and of child programs does not go to the screen, but
nothing is lost: the call log records it.

- `dfl log` — the whole log of the last call; `dfl log -n 2` — of the one
  before it; `dfl log --list` — the list (time, command, code). No logs —
  "no logs". If the call shown ended with a nonzero code, a reminder comes at
  the end: `report to the developers: dfl report`. `dfl log -n N` with N
  greater than the number of logs refuses (code 2); `dfl log --list` shows
  them all.
- A log is written by `dfl run`, `dfl answer`, `dfl correct` and
  `dfl init-repo`; `dfl status`, `dfl interview`, `dfl abandon`, `dfl log` and
  `dfl report` write none, so `dfl status` after a failure does not replace
  "the last log".
- The last 20 logs per repo are kept (the log that the record of the last
  failure refers to is not deleted).
- `dfl status -v` adds the full list of test relaxations and the path to the
  config, `dfl status -vv` — the operation statuses of every run.

## Interview: how to answer

The interview is a conversation in the terminal. `dfl run --subject '…'`
prints a question, you answer with plain text, `dfl` asks the next one — and
so on to the end of the interview, then it goes further by itself (the brief).
You need to see neither YAML nor item ids.

```text
Question 1 (goals): Why is the report export needed and for whom?
(empty line — send)
> For accounting, once a month.
· The columns are date, amount, counterparty.
·
… thinking · 00:07
Question 2 (user jobs): …
```

- **An answer** is any text of several lines: the first line goes under `>`,
  the continuation under `·` (the answer is not sent yet, `dfl` waits for
  input); **an empty line** ends the answer and sends it. While the agent
  parses the answer, the line `… thinking · MM:SS` runs at the bottom — no
  input is needed during that time. An empty answer does not skip the
  question — the question is repeated.
- **Clarification.** If the agent lacks details, it asks
  `Clarification: …` — answer the same way. No more than two clarifications
  per question.
- **Skip.** The answer "skip" or "don't know" (to a question or to
  a clarification) — we go on with what there is. "skip" given straight to
  a question goes as it is, without an agent call.
- **Pause.** `/stop` on a line of its own, Ctrl-D or Ctrl-C interrupt the
  interview (`interview interrupted — continue: dfl run`); nothing is lost,
  `dfl run` continues from the same question. Ctrl-C while the agent is
  working on the answer or waits for `discovery` is the same: the unsent
  answer is not recorded, the question comes again. Ctrl-C at any other time
  (for example, on a pipeline step) — the line “interrupted”, without
  a traceback.
- The agent lays the answer out into items (goals, functions, criteria…)
  silently, by itself. If it could not parse it, it prints "could not parse
  the answer — please rephrase" or "the answer was not accepted — answer the
  question again", and the same question comes again.
- If the answer adds to an item already recorded (for example, the question
  "what can wait?" about the importance of a function), the agent adds to
  that item instead of creating a second one like it.
- **Topping up topics.** If the questions are over and the required topics
  are not covered (for example, they were skipped), `dfl` asks about each:
  `Missing: <topic> — describe it in your own words (“skip” — leave it as
  is)`. The answer is appended to the answer already given on this topic. The
  top-up happens once per conversation; if something is still skipped, the
  next `dfl run` offers it again.
- **Check criteria.** All topics are covered, but a function or
  a non-functional requirement has no way to check that it is done — the
  brief will not pass the check. Then, after the questions, the agent itself
  proposes how to check each such item, from your words in the interview,
  and `dfl` shows: `“<item>”: check — <hypothesis>. Right? …`. "yes" (and
  "Yes.", "yes, right") — record it. If something else was meant — say it in
  your own words (on a bare "no" `dfl` asks for words once): these words are
  recorded verbatim into the item as your preference, the agent proposes the
  check again and records it without a second question (you will see the
  line `recorded: …`). If the agent could not propose again, your words are
  recorded anyway, and the next `dfl run` proposes the check. Numbers are not
  expected from you: if the check needs a value you did not name, the agent
  adds an open question for the analyst or the engineer (the line
  `to find: …`). "skip" — leave the item as it is; `dfl run` asks about it
  again, as well as about an item for which the agent could propose nothing.
- **The engineer interview: links and verdicts.** The check of the engineer
  brief requires every interface to be linked to a system, and every
  architecture preference — to a system or a constraint; and a feasibility
  verdict for every required function of the customer brief. If this is
  missing, after the questions `dfl` shows the proposed links
  (`«interface» → «system»`) and asks "Record it this way?", and then for
  every function: `FR-NN «…» — feasible as is?`. "yes" — feasible; any other
  answer is recorded as a divergence between the customer and the engineer
  (an open conflict of the brief, it does not fail the check).
- Every answer, clarification and correction is at least one paid call of
  `claude` (there can be more: a retry, if the agent did not answer in the
  format or `discovery` did not accept what was collected).
- The conversation works only in a terminal and with `harness.author = claude`
  in the config. In a terminal without `claude` `dfl run` prints a hint and
  ends with a refusal: "the interview as a conversation needs harness.author =
  claude — use dfl answer --file answer.yaml".

The engineering run (after the brief is merged) can ask questions too — they
go in the same conversation. You can also return to the interview with the
command `dfl answer` (without `--file`): it leads the conversation and at once
makes a `dfl run` step.

### What has been collected: `dfl interview`

```sh
dfl interview
```

It prints the subject, the current question (or "no more questions") and the
topics of the interview with the mark `[x]` on the covered ones and `[ ]` on
those not yet covered; under each — the items in force, of the form
`FR-01 body — Must; criterion: …; → G-01`. At the bottom, if something blocks
readiness, the block "Blocks readiness:" in plain words. No agent is needed,
the command changes nothing and works in any status of a run that has an
interview. Several pipelines — `--subject '<subject>'`.

### Correcting what was collected: `dfl correct`

```sh
dfl correct 'not once a week but once a month'
```

One correction with text, without a conversation: the agent finds the items
affected and corrects them. It prints what changed, in lines
`FR-01: «was» → «now»` (for fields — `FR-01 Priority: «…» → «…»`). If the
correction is unclear, the agent does not guess: it prints
`Clarify: … — repeat dfl correct '<text with the clarification>'`, changing
nothing; repeat the command with the clarification. If it did not understand
at all — "did not understand what to fix — please rephrase the correction". Requires
`harness.author = claude`; at least one paid call of `claude`. Several
pipelines — `--subject '<subject>'`. When the interview is already finished
and the brief is built, the correction refuses: "the interview is finished,
the brief is already built — the correction would not get into the brief"
(`dfl interview` still works then).

### Writing the YAML yourself: `dfl answer --file`

For scripts and for those who want to control the items by hand. Without
a terminal (a script, CI, input not from a terminal) there is no
conversation — `dfl run` puts the question into `dfl pending` and prints the
line "awaiting an answer: <question> …" (see "Without a terminal" below);
`dfl answer --file answer.yaml` works there too, while `dfl answer` without
`--file` refuses ("without a terminal: dfl answer --file answer.yaml"). In
a terminal `dfl run` prints the question and the hint "answer: dfl answer
--file answer.yaml"; without `harness.author = claude` — it ends with
a refusal (see above). The runner's lines `discovery answer …` and the hints
`make …` do not reach the screen (they are in the call log — `dfl log`; on
the screen — only with `-vvv`) — you do not need to run them: `discovery` is
not in `PATH`, the right call is made by `dfl answer`.

The answer is a YAML file: `text:` — the answer in your own words,
`entries:` — the items of the question's topic. **Interview coverage is
counted only by `entries:`**: on `text:` alone the interview never ends,
however much you answer. The `id` of an item starts with the prefix of the
topic (goals `G-`, personas `P-`, jobs `J-`, functions `FR-`, non-functional
`NFR-`, constraints `CON-`, metrics `M-`, out of scope `OUT-`); an `FR` — with
`traces` to `G`/`J`, `Priority` and `Acceptance`; an `NFR` — with `Acceptance`
or `Target`; an `M` — with `traces` to `G`:

```yaml
text: |
  Accounting needs the report once a month; the columns are date, amount, counterparty.
entries:
  - id: FR-01
    body: export of the monthly report to CSV with the columns date, amount, counterparty
    traces: [G-01, J-01]
    Priority: Must
    Acceptance: the file opens in a spreadsheet editor, three columns, a row per operation
```

Then:

```sh
dfl answer --file answer.yaml
```

`dfl answer --file` hands the file to the pinned `discovery` (the one
installed by `install.sh`) and at once makes the next `dfl run` step: it
prints the next question or, when the questions are over, goes further (the
brief). Write the answer anew for every question (the same file can be
rewritten). If `discovery` did not accept the answer (for example, there is
no `text:` key), the refusal names the reason — fix the file and repeat
`dfl answer --file answer.yaml`. To correct an answer already given:
`dfl answer --question <question id> --supersede --file answer.yaml` (the
id — from the line `вопрос <id>` of the runner's output, which is in
Russian); `--question` and `--supersede` work only together with `--file`.
`dfl status` shows "next: answer: dfl answer --file answer.yaml" while the
run awaits an answer.

## Without a terminal (`dfl pending` / `dfl reply`)

When `dfl run` is not at a terminal (a script, CI, the Claude Code Desktop
skill — see ["Through Claude Code Desktop"](#through-claude-code-desktop)
below), the question on which the run waits for a human is not lost: it is
recorded in the run.
Right now this can be used by hand too:

```sh
dfl pending [--json]                  # which question awaits an answer (and its id)
dfl reply --id <id> --text '…'        # record the answer
dfl run                               # continue with this answer
```

`dfl status` also shows the line "awaiting an answer: …" (every unfinished
run has its own); after `dfl reply` both `pending` and `status` write "answer
recorded — continue: dfl run". An answer fits only the question that is
waiting now: if the run has moved to another question, the former answer is
not applied. The flags are written in full (`--text`, not `--te`).
Supported now:

- the review pause (`review`): "next"; at the design and decomposition
  stages — also remarks in your own words (for the brief of the personal
  track — only "next", remarks on the brief are made in a terminal);
- the question about removing/dropping/changing (`remarks-confirm`: "Remove
  D-02 …?", "Drop Must …?", "Accept the change …?"): `1`, the word of the
  question (`remove`, `drop`, `accept`) or "yes" — confirm; `2`, "keep" or
  "no" — decline;
- the resolution of edge-check findings (`edge`): an option number,
  "own: …" or "disagree: <why>";
- manual checks (`manual`): `1` or `passed`; `2` or
  `failed[: note]`; `3` or `passed with caveat: <text>`.

The answer is checked at once: `dfl reply` rejects an unclear one with a hint,
and the question stays waiting. A continuation does not repeat work already
paid for: the revision of a stage is saved (`owner-revise.json`), the
edge-check resolution is taken from the cache, the round number and the
findings of the waiting round are remembered (`edge-wait.json`). If the file
of the stage was edited by hand, the saved revision is dropped and computed
again.
A node edited by hand while an edge-check question is waiting drops the saved
findings on the personal track (a fresh check); in enterprise such an edit is
caught by the recheck of the wave after the rewrite.
The enterprise interview without a terminal also goes through `dfl pending`:
an interview question, the top-up of an uncovered topic and the repair of the
findings of the brief check. An answer on the substance —
`dfl answer --items <file> --id <id>` (the layout, made by the skill from the
`prompt` of `dfl pending --json`) or `dfl answer --file`; "skip" and the
feasibility verdict — `dfl reply`. The questions to the customer under the
brief contract v1.3: the category of a requirement, the owners of
process/data/quality/operations, who confirms the assumptions and by what
date — `dfl reply` with text; the expectations for speed and cost and
a missing row of the translation table — `dfl answer --items` (to speed/cost
you can also give `dfl reply` "unknown").
If `dfl run` runs in a terminal, it simply asks the same question live.

The personal track without a terminal: the interview is led by the skill. The
cycle:
`dfl run` → `dfl pending --json` → `dfl note --id <id> --role agent|human
--text '…'` for every turn (for a question of the agent the answer options —
`--option '…'`, one flag per option) → `dfl brief --id <id> --file
brief.json` → the person is shown the summary "Correct?", which `dfl` builds
itself → `dfl reply --id <id> --text yes` → `dfl run`. If the brief has
problems, `dfl brief` exits with code 1 and lists them — the skill fixes the
brief and submits it again; `--accept-uncovered` accepts the brief as it is:
functions without a criterion and all remarks of the check go to "To
clarify". Any answer other than "yes" (or "1") is a fix: the interview
continues and the brief is built again. A fix is written in words: a bare "2"
or "fix:" without text is not accepted by `dfl reply`. Remarks on the brief
at the pause (`--review brief`) are also accepted through `dfl reply`.

## Through Claude Code Desktop

`install.sh` (see ["Installation"](#installation)) also installs, next to
`dfl`, the skill `darkfactory` into `~/.claude/skills/darkfactory` (it holds
the file `.installed-by-darkfactory`; the installer prints the line
`Skill: <path>`). If a directory with this name already exists but was not
created by the installer, the installation refuses and overwrites nothing.
A repeated `install.sh` replaces the skill directory entirely — your edits in
it are lost. After the installation restart Claude Code Desktop, otherwise it
does not see the skill. The skill allows itself calls of `dfl` without
confirmation (`allowed-tools: Bash(dfl:*)`); if Desktop still asks permission
for every `dfl`, this is not a failure — allow it.

How to start: open in Desktop the folder of the repo you work on (not
devtools) and write, for example: "a new subject for DarkFactory: <what you
want to do>". Then Claude leads the conversation: asks which track (personal
or enterprise), launches `dfl run`, retells the questions, records your
answers through `dfl reply` / `dfl answer` / `dfl note` / `dfl brief` and runs
`dfl run` again. To continue later: "continue the dfl run" or "what is dfl
waiting for" (it looks at `dfl status` and `dfl pending`). The table "which
question is answered with what" lives in
[`skills/darkfactory/reference.md`](../skills/darkfactory/reference.md) (in
Russian), it is not repeated here.

What is important to know:

- Claude calls options and hints its own proposals. If you agreed, the record
  gets `принято предложение: …` ("proposal accepted: …"; the skill writes
  this mark in Russian), not "you said".
- The skill neither merges nor closes PRs. Where your merge is needed (for
  example, the enterprise brief PR, the integration PR with the code), `dfl`
  prints "merge <link>"; the skill gives this link, says what to look at and
  waits for your "merged". The spec PR of the personal track in test mode is
  merged by `dfl` itself, as in the terminal.
- Long steps: the skill launches every `dfl run` and `dfl answer --items` in
  the background and waits for the completion notice — otherwise the tool
  would cut it off by timeout in the middle of a paid call. While a step is
  running, it does not call other `dfl` commands that change the run. Before
  `dfl run` after your "yes" to "Correct?" it warns: this launch may pass the
  design, the tasks, the spec PR and the code execution without stops — tens
  of minutes and more. There is no live progress; to "how is it going" the
  skill answers from `dfl status -v`.
- A refusal of `dfl` is shown by the skill as it is, with the step from "what
  to do:" offered; it looks for no workarounds and does not write run files
  by hand.
- The terminal way does not change: `dfl run` in a terminal works as before,
  both ways can be alternated on one run.

## Abandoning a pipeline: `dfl abandon`

If a pipeline cannot be continued (the brief PR was closed without a merge,
the interview went the wrong way, a stop cannot be sorted out) or it is
simply not needed:

```sh
dfl abandon
```

The directories of its runs (the customer one and the engineering one) move
to `~/darkfactory/devtools/out/governance-runs-abandoned/<UTC time>/` — this
is reversible: move the directory back to `out/governance-runs/`. The open
PRs of the pipeline (brief, tasks) are not touched by `dfl abandon` — close
them yourself. After this `dfl run --subject` starts a new subject again. If
there are several unfinished pipelines — `dfl abandon --subject '<subject>'`.
A run that is being executed right now (`dfl run` in another terminal) cannot
be abandoned — a refusal.

- `dfl run --stakeholder <role>` changes the role of the interviewee (the default is `customer`).
- `dfl status` only reads the run journal: it does not touch the forge, there are no side effects.
- After a break (the terminal was closed, a stop with a reason) simply `dfl run`.
- When the code is checked, `dfl run` prints: "the code PR is checked: <url>; merging is up to you".
  If the code PR was merged before the acceptance checked its head (for
  example, the acceptance refused and you merged it yourself), `dfl run`
  prints "the code PR is merged without automatic acceptance: <url>; the
  pipeline is finished". If the review of the head approved but the
  acceptance was not completed (for example, red checks) and you merged the
  PR yourself — "the code PR was merged by a human after an approving review,
  acceptance is not completed: <url>; the pipeline is finished".
- `dfl status` for a finished pipeline writes "merge <url> — the pipeline is
  finished; a new subject: dfl run --subject '<subject>'", and if the merge is
  already recorded — "the pipeline is finished (<url> merged); a new subject:
  …". The tail about a new subject is there only if the repo has no other
  unfinished pipeline. A merge made after "checked" is not tracked by `dfl`:
  the pipeline is finished anyway.
- There are no parallel pipelines in one repo: while a run is not finished,
  a new `--subject` refuses ("the pipeline of the repo is not finished … a new
  subject does not start"). Continue it with `dfl run` without `--subject` or
  abandon it with `dfl abandon`.
  If there are several unfinished ones, `dfl run` asks you to choose a subject.
- An unreadable run journal blocks `dfl run`: the refusal names the directory.
  Repair or remove it and repeat.
- The brief PR is closed without a merge — the pipeline cannot be continued:
  `dfl run` refuses and names `dfl abandon`.
- A stop before the end of the engineering run — a line with the reason and
  the status `stopped_…` in `dfl status`; sort out the reason and `dfl run`
  again.
- Stops after the engineering run (the merge of the tasks, `spec-runner run`,
  the check of the code PR) do not change the status: the run stays
  `completed`, and `dfl status` and the result of `dfl run` write "the
  pipeline stopped after the run — the reason is in the call log (dfl log);
  repeat dfl run". The pipeline is finished only when `dfl run` printed
  "next: merge … — the pipeline is finished", "the code PR is checked: …" or
  one of the messages "the code PR is merged …; the pipeline is finished" /
  "the code PR was merged by a human …; the pipeline is finished".

`dfl` works only in the `test` mode; with another `mode` it refuses. To switch
test on, set `mode = "test"` in `~/.config/darkfactory/config.toml`
yourself — `install.sh` does not overwrite an existing config, running the
installation again will not help.

## What is switched off in test mode

Test mode **deliberately relaxes the protections**: it is for one person with
one account, not for team operation. On every launch `dfl` prints one line,
`test mode: 11 checks relaxed — list: dfl status -v`;
the full list is in `dfl status -v` and at the level `-vvv`. Switched off:

- approval policy repo is not used: the approver is accounts.human
- authoring sandbox: claude runs as a regular user process (no sandbox-exec, admission or keychain)
- target allowlist: the target comes from targets.toml next to the config, the fleet manifest is optional
- review approval: the verdict is posted as a comment (GitHub does not let you approve your own PR), a verdict is required
- df trust root (/etc/df/trust.toml) is not used: the act is the merge (pre-migration mode)
- no human act required (test): the runner merges the candidate PR after green checks
- actor class is not enforced (test): finalize does not check the actor class; the kill switch still works
- no human task approval required (test): the runner handles the tasks PR, spec approve and the approve PR
- merging the code PR is up to you (test): acceptance checks the code PR but does not merge it
- no checks (test): the PR has no .github/workflows and no checks — CI is not awaited; CI checks outside GitHub Actions that arrive after 2 minutes are ignored
- one GitHub account: accounts.human may be the same as accounts.agent

In plain words: one account for everything; there is no authoring sandbox (it
exists only in strict mode) — the author agent works with your rights; the
approval of tasks and of the candidate PR happens automatically; the review
comes as comments, not as an approve.

A repo without CI: if the PR has no checks and `.github/workflows` at its head
has no files, after several polls with an empty list of checks the pipeline
skips the wait with the note `проверок нет (test)` ("no checks (test)"; the
note is written by the runner, in Russian). There are workflows but no checks
yet — it waits as usual.

A limitation: if the CI of the repo works outside GitHub Actions (an external
status or an App) and its checks arrive later than 2 minutes, in test this is
read as "no checks", and the spec/candidate PRs are merged without them. The
cure is a workflow in `.github/workflows` (then the pipeline waits) or strict
mode.

## Stops at the semantic check (edge-check)

Every wave of the specification is checked by a reviewer model (edge-check).
The run stops with the status `stopped_review`, and `dfl` prints a summary
("semantic check of the nodes: blocking findings 1, recommendations 6"), the
findings themselves and what to fix: the node file in the bundle, the checkout
of the target and the branch of the wave. Only the blocking ones (`blocker`,
`major`) and an unrated rule item fail the check; `minor` ones are
recommendations, they may be left. A stop without blocking findings is called
so by `dfl` ("failed without blocking findings") and it does not offer to
edit the file: repeat `dfl run`, if it repeats — `dfl report`.

### Resolving findings in a conversation

In a terminal with `harness.author = claude` `dfl run` does not just stop, it
resolves the blocking findings with you:

1. The agent sorts the findings. The editorial ones (wording, a typo, an
   inaccuracy) it fixes itself; the real decisions ("what matters more",
   "whether to remove a requirement") it asks you one at a time — 2–3
   options, one of them recommended. Besides them you can always answer
   "own: …", "disagree: <why>" or "skip" (stop, continue later with
   `dfl run`). If an option removes or downgrades a requirement, the option
   itself says so ("removes: …; downgrades: …").
2. The author rewrites the node file. If it removed a requirement or
   downgraded a Must and you did not choose that, the rewrite is rolled back,
   the file is restored, and the run stops naming this item.
3. The check is repeated in the same call. In one call — no more than
   2 rounds per wave; `dfl` prints the number of paid calls (also when the
   resolution ended with a stop). It did not converge — a summary and
   a choice: one more round (`dfl run`), editing the file by hand or
   `dfl abandon`.

Your answers are recorded in the run journal `edge-decisions.jsonl` and stay
in force after a stop too: the next `dfl run` does not ask what you have
already answered, and the removal or downgrade of a requirement that you
chose stays allowed.

"disagree" is recorded in the node as `Решение заказчика: … Причина: …`
("Customer's decision: … Reason: …"; an enterprise node is written in
Russian, a personal run in English writes "Owner's decision: … Reason: …"),
so that the reviewer sees your decision.

Only in test mode: if the same finding came back after "disagree" (the node
is already rewritten and the finding remains) or this is the last round, the
option "accept the node despite the finding" is added. The acceptance is tied
to the rule, the severity and the exact text of the node and is recorded in
the run journal `edge-decisions.jsonl`, and it is named in the description of
the candidate PR. If the node text changed after the acceptance (rewritten or
edited by hand), the acceptance stops being in force: `dfl` asks again,
explains why ("the node text changed after your acceptance") and offers to
accept again. In strict there is no such option.

The acceptance lifts the verdict of the rule as a whole, not one wording. If
one rule gave several findings on the same node text (for example, "goal G-03
is not covered" and "goal G-05 is not covered"), `dfl` still asks about every
finding separately, with its own options, and adds to every such question the
option "accept the node despite all 2 findings of rule R1 (overrides the
answers on them; …)". If you chose it, the other questions of this rule are
not asked, and the answers already given on it stop being in force. The
findings of this rule that the agent fixes itself are shown under the first
question.

Only a FAIL that the reviewer fully explained with findings can be accepted
despite. If that is not so, `dfl` names the reason once and does not offer
the option (these reasons come from `governance/` and are printed in
Russian): `пункт правил ребра … не оценён — повторите проверку` ("a rule
item of edge … is not rated — repeat the check"),
`ребро … без блокирующих замечаний — поправьте узел по замечаниям` ("edge …
has no blocking findings — fix the node by the findings"),
`проверка ребра … не состоялась (ERROR) — повторите проверку` ("the check of
edge … did not take place (ERROR) — repeat the check"). An inapplicable edge
(N/A) does not prevent the acceptance: it counts as passed. `dfl` advises
a repeated check only where it can help.

If after the acceptance you answered differently on the same rule, the
acceptance is withdrawn — both for `dfl` and for the pipeline.

The agent does not fix recommendations (`minor`).

The author itself gets the rules of the edges of its node in its assignment,
so there are fewer findings on the first attempt.

An example (level 0):

```
semantic check of the nodes: blocking findings 2, recommendations 3
I will fix these myself: 1; questions for you: up to 1
finding R4 major (10-requirements.md:[12, 14]): the deadline of FR-03 is not aligned with the limit of FR-05
What matters more — the deadline or the limit?
  1. keep the limit of 100, drop the deadline, downgrades: FR-03 (recommended)
  2. keep the deadline, remove the limit, removes: FR-05
option number — sent at once · “own: …” · “disagree: <why>” (empty line — send) · “skip” — stop
> 1
node rewritten (10-requirements.md): findings 2; checking again
```

The former behaviour (no resolution, "fix the file yourself": edit the node
file, do not commit — the runner commits by itself — and repeat `dfl run`)
remains where the resolution is not applicable: no terminal or
`harness.author` is not `claude`; a reviewer failure; a FAIL without
findings; a gate stop. If the check did not take place (a reviewer failure:
it crashed, answered not in the format; no rule set), `dfl` writes "the
semantic check of the nodes did not take place — a reviewer failure, your
file is not the cause" and offers to repeat `dfl run`; the details — with
`-v`. At a stop of the bundle gate (`stopped_gate`) the reason names the file
with the gate output, the output itself — with `-v`.
Every round is a paid call. A known limitation
(devtools#728): the reviewer is nondeterministic and its rules can pull one
spot in different directions. `dfl` makes two automatic rounds itself; if
after them the same finding still comes back (the summary writes "repeating —
a sign of devtools#728"), do not launch `dfl run` again for one more round,
abandon the run (`dfl abandon`) or report it.

## Not supported in test

`criteria-close` (closing the criteria) is not supported in test mode.

## Updating and stops

- Updating: `sh ~/darkfactory/devtools/install.sh` once more (after
  `git pull` in devtools). It moves the components to the pinned commits and
  rewrites `dfl`; it does not touch the config.
- A repeated installation **refuses in the middle of a run**: "There are
  unfinished DarkFactory runs: …" (code 2) — components are not updated in
  the middle of a run. Unfinished also means a `completed` engineering run
  whose chain after the run has not reached a checked code PR. Finish them
  (`dfl run`) or abandon them (`dfl abandon`) in the repo directory and
  repeat.
- Also a refusal (before any changes: all component clones are checked at
  once) on local changes in a component clone, on an unexpected branch
  (a detached HEAD at the pinned commit is expected) and on a mismatch of
  `origin`.
- A `git` failure (no network, no access) — a refusal with the text of the
  git error; check the network and the access and repeat `install.sh`.
  A failed fresh clone is deleted, the repeat starts anew.
- `--yes` without a login to `gh` and a launch without a terminal (the login
  cannot be asked) — a refusal "pass --login <login>".

## If something broke: `dfl report`

Every failed call of `dfl` remembers what happened (the last failure in this
repo). If the call wrote a log, the last line at level 0 is
`details: dfl log`; the hint `report to the developers: dfl report` comes with
`-v`, for calls without a log and on a crash of `dfl`.

```sh
dfl report             # show the report and ask whether to send it
dfl report --print     # only show (for example, to send it to a chat)
dfl report --with-log  # the same, but the tail is from the call log, with the output of git, gh, the review
```

`dfl report` prints the whole report and asks
`Send to <repo> as a public issue? [y/N]`, where `<repo>` is the devtools you
installed DarkFactory from (by this guide — `andrei-shtanakov/devtools`).
Only `y` sends: the issue is opened **publicly** from your GitHub account
(the `gh` profile from `accounts.human_gh_config_dir`). If the same failure
is already filed and not closed, the question is "Add a comment to …?" — the
repeat goes there, not into a new issue.
Without a terminal the report is not sent.

In the report: the command and the code, the reason, where the run stopped
(the status, the last operation, `stop-reason.txt`), the tail of the output of
the failed call, the versions of devtools, of the components, `claude`, `gh`,
`uv`, `git`, the OS and the mode with the logins from the config.
The home directory is replaced with `~`; only known forms of secrets are
hidden (GitHub, GitLab, AWS, Anthropic, Slack tokens, JWT, passwords in
`key=…`, private key blocks) — the code and the file names of the target repo
from the output of the review and of `git` stay as they are. **Not
included:** agent transcripts, bundle files, the brief, interview answers,
environment variables. Read the report before `y`: the hiding is a safety
net, not a guarantee.

The tail of the output by default is the lines of `dfl` and of the runner
(Python level), **without the output of child programs** (`spec-runner`,
`git`, `gh`, the review): it can contain code and file names of the target
repo, and the report is public. If it is needed for the analysis too, add
`--with-log`: then the last 200 lines of the log of the failed call go into
the report (`dfl log`; a call with `-vvv` has no runner log — the tail is the
former one). When there is a log but no flag, `dfl report` reminds of this
with the line
`the full output of child processes (git, gh, the review) from the log is not
included in the report; to add it: dfl report --with-log`. The runner's lines
by default can also name files and PRs of the target repo and retell `git`/`gh`
errors.

`dfl report` works with a broken config too — that is also a failure worth
reporting.
