# DarkFactory: skill reference

Exact answer words, `dfl pending --json` fields, and exit codes. Source of truth is `dfl`:
on an unrecognised answer `dfl reply` rejects (code 2) with a hint, the question
remains waiting. Case does not matter.

Language: English words are accepted only where named below.
The enterprise track of `dfl` always runs in Russian, `--lang` has no effect there;
`неизвестно` and the words "no owner" are Russian only; categories are Russian words
from the "Repair" table. So on the enterprise track answer `dfl` with Russian words
(`пропустить`, `неизвестно`, `да`), translate for the user, and write the verbatim
`text` field in the user's exact words.

## Question kinds

| `kind` | What it asks | How to answer |
|---|---|---|
| `review` | Phase review pause (brief, design, decomposition): look at files from `links`. | `dfl reply --id <id> --text next` — phase is ready (`дальше`, `да`, `ок`, `1`, `next`, `yes`, `ok`, `done`). Otherwise — remarks as text (`--text '<remarks>'`); empty answer not accepted. |
| `remarks-confirm` | "Delete D-02 …?", "Drop Must …?", "Accept edit …?"; `options` — `[<word>, "оставить"]`. | Yes: `1`, `да`, `yes` or the question word (`удалить`/`remove`, `снять`/`drop`, `принять`/`accept`). No: `2`, `нет`, `оставить`, `оставить как было`, `keep`, `keep as it was`. |
| `edge` | Edge-check finding and resolution options in `options`. | Option number `1`…N; `own: <decision>`; `disagree: <why>`. Text is required after the prefix. |
| `manual` | Manual behaviour check (what to check by hand; `links` — where). | `1` / `выполнено` / `passed`; `2` / `не выполнено` / `failed`, can include a note: `failed: <what's wrong>`; `3` / `с оговоркой` / `принять с оговоркой` / `passed with caveat` — only with text: `passed with caveat: <text>`. |
| `interview-question` | Enterprise interview question (discovery). | On-topic — layout: `dfl answer --items <file> --id <id>`. Off-topic: `dfl reply --id <id> --text пропустить` (`пропустить`, `не знаю`, `skip`, `don't know`). |
| `interview-topup` | Coverage top-up for a mandatory topic ("Missing: …"). | Same as `interview-question`: `dfl answer --items <file> --id <id>` or `пропустить`. |
| `interview-repair` | Fix a brief check finding; meaning — by `key`. | See "Repair" below. |
| `interview-personal` | "Brief needed": you run the personal interview. | `dfl reply` does not accept it. Entries: `dfl note --id <id> --role agent\|human --text '…'` (`agent` has `--option '…'` for an option; each `agent` entry counts as a question, `human` does not); brief: `dfl brief --id <id> --file <brief.json>` (`--accept-uncovered` — only with the user's agreement). |
| `brief-confirm` | "Correct?" on the brief summary `dfl` built. | Agree: `1`, `да`, `верно`, `ок`, `yes`, `ok` (trailing punctuation doesn't matter). Any other text with words — a correction: `fix: <what>` or just plain text. Bare `2` or `fix:` without text — rejection. |

### Repair (`interview-repair`) by `key`

| `key` | Answer |
|---|---|
| `verdict:FR-NN` | Feasibility verdict: `dfl reply --id <id> --text да`, or explain what's wrong, or `пропустить`. |
| `category:<id>` | Requirement category in words: `скорость`, `стоимость`, `безопасность`, `регламент`, `вред людям`, `доступность`, `качество` (multiple allowed). `да` — accept the guess in `data.hypothesis` (suggest it as a proposal). |
| `owner:<domain>` | Owner: name/role in words or `неизвестно` (`никто`, `нет`, `пока нет`). |
| `assumptions` | Who and by what date will confirm assumptions — in words. |
| `nfr:perf`, `nfr:cost` | Speed/cost expectations: layout `dfl answer --items <file> --id <id>` or `dfl reply --id <id> --text неизвестно`. |
| others (`criterion:…`, `table:…`, traces) | Layout `dfl answer --items <file> --id <id>`. |

Each can be `пропустить` via `dfl reply`. A hint of which command to answer with is
in the question itself: `data.answer`, `accepts`.

Word answers for `verdict:`, `category:`, `owner:` and `assumptions` — `dfl reply`
accepts any non-empty text (code 0); the next `dfl run` parses them.
If it failed to parse (e.g. "category not recognised — answer in words (…)") it rejects
with a reason, the question waits again: ask the user and answer again.

## `dfl pending --json`

`null` — no question. Otherwise an object:

- `id` — pass to `--id` as-is; changes with the question.
- `kind` — kind (table above); `key` — question location (for repair — what to fix).
- `text` — question text for the user; `options` — options (number = position from 1);
  `links` — files/links to look at; `accepts` — what is accepted.
- `run_id`, `at` — run and time; `answered` — answer already recorded
  (then `dfl run`).
- `data` (not in all kinds):
  - enterprise interview: `topic`, `label` (topic), `holder`, `entries`
    (current items), `prompt` (rules and layout schema; substitute the user's words
    in place of `<<user's answer>>`), `answer` (which command to answer with),
    for category — `hypothesis`;
  - `interview-personal`: `subject`, `transcript` (path to the interview log file
    `interview.jsonl` — can be read, cannot be written), `prompt` (path to the
    interviewer prompt — read the file), `lang`, `questions` / `max_questions`,
    `checks_in_row` / `max_checks_in_row`.

Layout file for `dfl answer --items`: JSON
`{"text": "<user's words>", "items": [...]}`, items — in the schema from
`data.prompt`. Brief file for `dfl brief`: the object `goals` / `functions` /
`context` / `open_items` as in the "Brief" form from the interviewer prompt, without a
`{"brief": …}` wrapper.

## Exit codes

| Command | 0 | 1 | 2 |
|---|---|---|---|
| `dfl reply` | answer recorded — then `dfl run` | — | rejection: answer invalid, different question (`id` stale) or no question |
| `dfl answer --items` | layout accepted and next `dfl run` step done (then — its output and code) | `dfl run` step after accepted layout failed | rejection: layout not accepted, discovery did not accept, different question |
| `dfl note` | entry recorded | — | rejection: empty entry, `--option` for `human`, question limit, different question |
| `dfl brief` | brief accepted: summary, waiting for `brief-confirm` | brief problems listed — fix and resubmit (normal step) | rejection: file not JSON, wrong form, different question |
| `dfl run` | step done or waiting for user ("awaiting an answer") | step failed — reason in output | rejection with reason and "what to do" |

Rejections print as a block: command and code, "reason", "what to do".
Last call log — `dfl log`; a failure that is hard to understand — `dfl report`
(suggest it to the user, an issue will go to the developers).

## State

- `dfl status` — repo runs and what's next; `dfl status -v` — more detail.
- `dfl interview --json` — what has been collected in the interview (enterprise:
  `question`, `coverage`, `findings`, `readiness`; personal: `questions`,
  `max_questions`, `checks_in_row`, `draft`).
- Abandon a topic — `dfl abandon` (only at the user's request; it does not close
  open PRs).

For full cycle details see the memo `<devtools>/docs/darkfactory-for-colleagues.md`
(`<devtools>` — by default `~/darkfactory/devtools`, exact path is in the `cd "…"` line
of `~/.local/bin/dfl`), sections "Without a terminal (`dfl pending` / `dfl reply`)" and
"Via Claude Code Desktop".
