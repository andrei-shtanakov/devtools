---
name: darkfactory
description: Drives DarkFactory by conversation, no terminal — calls only `dfl`. Use when the user says "new DarkFactory topic", "continue the dfl run", "what is dfl waiting for", "DarkFactory".
allowed-tools: Bash(dfl:*)
---

# DarkFactory without a terminal

The user drives a DarkFactory topic via conversation with you; you call `dfl` (the
`~/.local/bin/dfl` wrapper) and relay questions and answers. Rules, checks, gates and
paid calls live inside `dfl` — you only carry the conversation: hints, answer layout,
explanations.

**Language.** Talk to the user in their language (Russian or English).
`--lang ru|en` only works on the personal track. The enterprise track always runs in
Russian: translate questions to the user, pass answer words (`пропустить`, `неизвестно`,
`да`…) to `dfl` in Russian, and write the verbatim `text` field exactly as the user said
it. Full details in `reference.md`.

Reference: `reference.md` next to this file — which question takes which answer,
`dfl pending --json` fields, exit codes. User questions about the topic (what is a brief,
edge-check, manual checks, test mode) — answer from the memo
`<devtools>/docs/darkfactory-for-colleagues.md`, do not make things up. `<devtools>` is
the devtools clone: by default `~/darkfactory/devtools`; exact path is in the `cd "…"` line
of `~/.local/bin/dfl`.

## Prohibitions

- Do not write bundle files, node files, run logs by hand (`pending.json`, `replies.json`,
  `interview.jsonl`, brief in the run directory, etc.) — everything only through `dfl`
  commands.
- Do not merge or close PRs, do not approve reviews — that is a human act on GitHub:
  give the link and wait for their word.
- Do not call `make behaviour-run`, `spec-runner`, `discovery`, `governance.*` and
  `lite.*` modules directly — only `dfl`.
- A `dfl` rejection (code 2, "reason" / "what to do") — show the reason to the user in
  plain words and suggest the step from "what to do". Do not work around it another way.
- Do not invent commands or flags: only those in this file and `reference.md`
  (`dfl <command> --help` — to verify).

## Readiness

1. `command -v dfl`. Not found — check `test -x ~/.local/bin/dfl`: file exists —
   `~/.local/bin` is not in `PATH`; call `~/.local/bin/dfl` by full path and tell the
   user to fix `PATH` (`install.sh` prints a hint). No file — DarkFactory is not installed:
   hint at installation (`git clone https://github.com/andrei-shtanakov/devtools ~/darkfactory/devtools`
   and `sh ~/darkfactory/devtools/install.sh`; then see the memo, section "Installation").
2. Working directory — the target repo (the user's git repo, not devtools). `dfl` takes the
   repo from the current directory. Wrong directory — ask where the repo is.
3. Repo not prepared (error "repo not prepared") — `dfl init-repo` will open a PR with
   templates; the user must merge it and do `git pull`.

## Long commands

`dfl run` and `dfl answer --items` (which does the next `dfl run` itself) can take
tens of minutes or more: author calls, checks, task execution.
The Bash tool interrupts the command on timeout, and an interrupted step is a lost
and already-paid call. Therefore:

- run **every** `dfl run` and `dfl answer --items` in the background (Bash with
  `run_in_background`) and wait for the completion notification; then read the output
  and exit code — never in the foreground;
- while it is running, do not call other `dfl` commands that change state (`run`,
  `reply`, `answer`, `note`, `brief`, `abandon`) — the run lock will reject them;
  for "how's it going" — `dfl status -v`;
- there is no live progress or notifications from `dfl`: tell the user you are waiting.

## Cycle

1. `dfl status` — what exists and what comes next. The line "awaiting an answer" —
   go straight to step 4. Error "not registered" — no runs in this repo yet:
   not a failure, do not suggest `dfl report`, go to step 2. User immediately said
   "new topic…" — `dfl status` can be skipped.
2. **New topic.** Explain the two tracks and ask which one:
   - personal (`personal`) — for yourself: short interview, brief, tasks, code;
   - enterprise (`enterprise`) — project for a client: full discovery interview, phases
     with wave approvals.
   Then run in background: `dfl run --subject '<topic>' --track personal|enterprise`
   (personal: run language — `--lang ru|en`, matching the user's language).
3. Resume: background `dfl run`. Code 0 with "awaiting an answer" line —
   waiting for the user, not a failure.
4. `dfl pending --json` — which question is waiting (`kind`, `id`, `text`, `options`,
   `links`, `data`). `null` — no question: `dfl status` (what's next) or `dfl run`
   again. `"answered": true` — answer already recorded: `dfl run`.
5. Conversation with the user about the question (below), then answer with the command
   from `reference.md` by `kind`: `dfl reply --id <id> --text '…'`,
   `dfl note` / `dfl brief`, or background `dfl answer --items <file> --id <id>`.
6. Answer rejection (code 2) — reason in output; fix and retry, tell user in plain words
   if their input is needed.
7. After `dfl reply` / `dfl brief` — background `dfl run` and back to step 4. After
   `dfl answer --items` a second `dfl run` is not needed — go straight to step 4.

Multiple unfinished topics — add `--subject '<topic>'` to `dfl pending`, `dfl reply`,
`dfl note`, `dfl brief`, `dfl interview` (the "awaiting an answer" line already has it).

**PR to merge.** When `dfl` output asks to merge (line "merge <link> — then dfl run"):
give the user the link, say what to look at, and that merging is their act. Wait for
their word "merged", then `dfl run`. Do not merge yourself.
The spec-PR on the personal track in test mode `dfl` merges itself — that is not your
or the user's step.

## How to run the conversation

- Rephrase the question clearly; on "why this question" — explain what depends on the
  answer (from the memo and the question text).
- Hints and options are your **suggestions**: call them that
  ("I suggest: …", "option 1: …"). Do not present them as the user's decision.
- Links from `links` (phase files, PRs) — show the user if they ask about them.
- "What has already been answered / what remains" — `dfl interview --json` (enterprise:
  `coverage`, `findings`, `readiness`; personal: `questions`, `draft`); for the personal
  interview there is also a log — `data.transcript`, path to the file
  (`interview.jsonl`): can be read, cannot be written.
- Do not rush: clarifying questions to the user before submitting an answer are free.

## Whose words

You formulate items (layout, brief); alongside them the user's exact words are stored:
`text` in the enterprise layout, `human` entries in the personal interview log.
If the user accepted your suggestion ("yes, like that", "the second one"), write in the
verbatim field `accepted suggestion: <suggestion text>` — do not present your suggestion
as their words. Do not edit the user's own words.

## Enterprise interview

Questions come from `dfl` (discovery): `interview-question`, `interview-topup`
(coverage of a mandatory topic), `interview-repair` (fixing brief check findings).
1. Ask the user the question, listen; clarify if the answer is vague.
2. Answer by content: take `data.prompt` from `dfl pending --json`, substitute the
   user's words in place of `<<user's answer>>` and lay out the answer according to the
   rules and schema of that prompt. Write JSON `{"text": "<user's words>", "items":
   [...]}` to a temporary file outside the repo and run in background
   `dfl answer --items <file> --id <id>`. Rejection "layout not accepted" /
   "discovery not accepted" — fix the layout and retry; tell the user only if their
   words are needed.
3. "Skip", feasibility verdict, category, owner, assumptions, "unknown" —
   `dfl reply` (words and when they're checked — `reference.md`).

## Personal interview (`interview-personal`)

You are the interviewer. Questions — by the meaning of the prompt `data.prompt` (a path
to a file, read it); limit — `data.max_questions` questions
(`data.questions` already asked).
1. After **every** exchange — log it. Every `--role agent` entry counts as a question
   and uses the limit, `--role human` entries don't:
   - `dfl note --id <id> --role agent --text '<question>' --option '<option>'`
     (one `--option` per option) — only a real question to the user;
   - `dfl note --id <id> --role human --text '<user's answer verbatim>'` —
     answer, as well as counter-questions and remarks from the user.
   Do not log your explanations separately — weave them into the next question's text.
2. When you have enough: build the brief JSON in the "Brief" form from the prompt —
   **the object itself** `{"goals": …, "functions": …, "context": …, "open_items": …}`,
   without a wrapper `{"brief": …}` — to a temporary file outside the repo;
   `dfl brief --id <id> --file <brief.json>`.
3. Code 1 — brief not accepted, problems listed: this is a normal step. Fix
   (ask the user for missing info, `dfl note`) and submit again. Show the user the
   gist, not the technical list.
4. Can't fix it (e.g. a function has no verifiable criterion) — suggest the user accept
   as-is: functions without a criterion and remarks go to "To clarify". Only with their
   agreement: `dfl brief --id <id> --file <brief.json> --accept-uncovered`.
5. Code 0 — `dfl` built a summary and waits for "Correct?" (`brief-confirm`). Show the
   user the summary **from `dfl` output** in full, not your version. This question has
   a **new `id`** — take it from `dfl pending --json`. Correction — in their words
   (`dfl reply --id <id> --text 'fix: <what>'`), then `dfl run`.
   Any change to the brief after "Correct?" — a new "Correct?".
6. Agreement — `dfl reply --id <id> --text yes`. **Before** the next `dfl run` warn the
   user: this run may pass design, decomposition, check, spec-PR (which `dfl` merges
   itself) and task execution without stopping — tens of minutes or more, with paid
   calls (stops earlier only if a question appears: a check finding, a review pause).
   Then background `dfl run`; wait for the notification. End — an integration-PR that
   the user merges.
