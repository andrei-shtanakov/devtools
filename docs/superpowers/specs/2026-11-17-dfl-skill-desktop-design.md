# DarkFactory from Claude Code Desktop: a skill on top of step-by-step `dfl` (devtools#766)

Status: design draft, 2026-11-17. Owner decisions — from discussion on 17.11.

## 1. Why

Many colleagues work in Claude Desktop and don't work in a terminal. They need
a path from idea to implementation start without a terminal — through conversation,
where Claude doesn't just ask questions one by one, but **suggests answers, offers
options, explains, responds to counter-questions on the topic, and on request
shows what has been answered and what hasn't**. This also addresses the owner's critique
"the process feels like an exam" (demo 15.11).

The client — **Claude Code Desktop** (owner's decision): it runs on the user's machine,
sees the installed `dfl`, `gh`, `uv`, understands skills.
Cowork is not the goal (isolated machine without `dfl` and GitHub login).

## 2. Goals, non-goals, anti-goals

Goals:
- The `darkfactory` skill in Claude Code Desktop guides **both paths** — personal and
  enterprise — from a new topic to implementation start (personal: spec-PR merged;
  enterprise: W5 approved, tasks ready).
- The skill replaces the **conversational part** of `dfl`, not the checks: answers are written
  through discovery (enterprise) and through the same brief check (personal); the brief,
  stages and task spec pass through the same gates and edge-check.
- In the conversation: hints, options, explanations, answers to on-topic questions,
  "answered / not answered" list on request.
- Terminal `dfl` for the person doesn't change.

Non-goals (v1):
- Controlling long implementation from chat (point 3 of #766): the skill can launch
  implementation and show `dfl status -v` on request, but live progress,
  notifications, etc. are not in v1 — separate work after v1.
- MCP server (option B) — possible later on top of the same protocol.
- Cowork, Claude Desktop chat without shell.
- Bilingual support (#769) — after this work.

Anti-goals (failure, even if "it works"):
- Skill writes artifacts bypassing `dfl`/discovery (node files, bundle, logs
  manually) — the pipeline gets content that can't be trusted.
- Skill merges PRs or performs another human act for them. Merge — the person,
  on GitHub, via the link.
- An answer fabricated by Claude is recorded as said by the human without a trace
  (see §5.3).
- Bypassing the sandbox/author boundary (`author_launch`) — the skill only calls
  `dfl` entry points.

## 3. Approaches

- **A. Skill + step-by-step `dfl` mode — chosen by the owner.** `dfl` without a terminal
  doesn't wait for input: reaching a place where a human is needed, it writes the question and
  stops; the skill reads the question, discusses it with the person, returns the answer,
  calls `dfl run` again. Works in Claude Code Desktop and terminal Claude
  Code; substantive interview work — in the Claude session.
- **B. Same, entry — MCP server** with typed tools. Stricter
  format, works without shell, but an extra server and its connection for everyone;
  Claude Code Desktop shell already provides that. Deferred — can be built on top of A.
- **C. Skill runs interactive `dfl` and relays questions.** Rejected:
  Claude Code doesn't handle interactive input from another program; long `dfl run`
  gets cut off by the tool timeout (~10 min).

## 4. Human wait points (today)

| # | Point | Code | Without terminal now |
|---|---|---|---|
| 1 | Project type | `dfl._ask_track` | `--track` hint — **sufficient** |
| 2e | Enterprise interview: question, clarifications (≤2), topic top-up, gate GC-08/13/05 repair | `interview_chat.chat`, `gate_repair` | `dfl answer --file` (+`--question --supersede`) — **entry exists** |
| 2p | Personal path interview: agent leads conversation with options, brief, "Correct?" | `personal/interviewer.py` | **none** |
| 3 | Stage review pause | `review_pause.ask`, `personal/flow._review`, `dfl._owner_node` | stop "comments — dfl run in terminal" |
| 4 | Stage revision by owner comments, "Delete D-02?" | `owner_review.revise_by_owner`, `review_pause.confirm_removals` | terminal only |
| 5 | Edge-check findings resolution | `edge_resolve.resolve(_scope)` | terminal only |
| 6 | Manual checks | `manual_ask.settle` | stop "run dfl run in terminal" |
| 7 | PR merges (brief, stages, spec-PR, code) | — | **already works**: link + stop |

Points 3–6 receive input through a substituted `read` function, but print the question text
separately (`say`), and `read` sees only the prompt `> `. Therefore the
common mechanism is not "substitute `read`", but an **explicit question object** at each point.

## 5. Design

### 5.1. Protocol "question out / answer in"

- **Pending question** — a record in the run directory (`pending.json`): `id`
  (stable key of the point + question content), `kind` (`review`,
  `remarks-confirm`, `edge`, `manual`, `interview-enterprise`,
  `interview-personal`, …), `run_id`, question text, options (if any),
  paths/links to files for review, what's acceptable as an answer (option number,
  "own: …", "disagree: …", "done", …), time.
- **Without a terminal** a point, upon reaching a question without a ready answer, writes
  `pending.json` and `dfl run` completes with **code 0** (waiting for the person, not a failure),
  with the line "awaiting answer: <brief> — dfl pending / dfl reply".
- **`dfl pending [--json]`** — the pending question (or "none").
- **`dfl reply --id <id> (--text '…' | --file f)`** — validates the answer by `kind`
  immediately (number in range, non-empty reason for "disagree", etc.; rejection —
  with reason, as in terminal), records it to the run. Run doesn't move:
  then `dfl run`. Foreign/stale `id` — rejection.
- **Continuation without repeat paid calls.** `dfl run` passes the point
  again and takes the recorded answer by `id`. Agent work BEFORE the question
  (finding triage, rewriting a node per comments, options) is not
  repeated: its result must be saved before the question is recorded.
  Where this is already the case — leave it (personal path interviewer log; `triage`
  cache of edge-check in the run directory; manual check records); where not — save it
  (builder checks each point; known candidate —
  `owner_review.revise_by_owner` → `confirm_removals`).
- **Agent work for points 3–6 stays in `dfl`** (owner's decision): the skill
  only passes the question and answer, and explains. Paid calls and gates don't change.
- **Terminal wins.** `dfl run` in a terminal with a recorded question asks it
  live; the terminal answer clears `pending.json`. Both sides don't write
  simultaneously — run is locked (`run_lock`).

### 5.2. Interview

**Enterprise (2e).** The skill runs the conversation itself, on the current discovery question:
- `dfl pending --json` for `interview-enterprise` returns the question id, topic, text
  and **coverage** (required/optional topics, covered or not; after the interview ends —
  gate GC-08/13/05 findings by items).
- The session's Claude lays out the answer in `text:` + `entries:` (what today
  the nested `claude -p` in `lite/structure.py` does) and returns it via
  the existing `dfl answer --file` (`--question/--supersede` for top-ups and
  repairs). Discovery checks it; rejection — Claude corrects and retries, person
  sees a simple message.
- Layout rules (topic prefixes, traces FR→G/J, Priority, Acceptance,
  Target for NFR, M→G, etc.) the skill takes from the same source as the
  `structure.py` prompt — without a second copy of the rules (builder chooses the mechanism:
  `dfl` returns rules in `--json`, or the skill references the prompt file).

**Personal path (2p).** Interviewer — session's Claude:
- Questions and options Claude poses according to the meaning of `prompts/interviewer.md` (same
  source), assembles the brief in `brief_from_json` form.
- New command **`dfl brief --file brief.json --transcript t.jsonl`**:
  runs `brief_problems`/`demote_uncovered`, writes the conversation log to
  `interview.jsonl` in the same format and the brief — like `_write_brief`; returns brief
  problems to the skill (person doesn't see them, like today's `check` reply).
  Confirmation "Correct?" — in conversation, before the call.
- Terminal interviewer (`interviewer.interview`) doesn't change behavior;
  internal restructuring is acceptable, existing screen and dialog tests
  pass **without modifications**.

**"Answered / not answered" list** — on the person's request, from `dfl interview
--json`: enterprise — topic coverage and gate findings; personal — goals, functions
with/without criteria, "Clarify".

### 5.3. Whose words

Same rule as in `dfl` today: items are worded by the agent (`entries:` /
brief), alongside the person's verbatim words are stored (`text:` / `human`
log replies). If the person accepted Claude's suggestion ("yes, that", "second"), in
the verbatim field it writes "accepted suggestion: <suggestion text>" — like
"2. <option text>" in the personal path today. No new fields.

### 5.4. Skill

- Directory `skills/darkfactory/` in devtools (`SKILL.md` + reference);
  `install.sh` installs it to `~/.claude/skills/darkfactory` (update — same
  `install.sh`). That Claude Code Desktop reads user skills
  from there — to verify on the first step (live fact, not assumption).
- Cycle: `dfl status --json` → (new topic: explain and ask project type →
  `dfl run --subject … --track …`) → `dfl run` → has `pending` — conversation →
  `dfl reply` / `dfl answer --file` / `dfl brief` → `dfl run` … → PR for merge:
  link to person, wait for their "merged" → `dfl run`.
- Behavior in conversation: suggested answer and options are marked as a suggestion;
  explanation "why this question"; answers to on-topic questions — from the reference
  `docs/darkfactory-for-colleagues.md` and skill reference; answered list — on request.
- Skill prohibitions: don't manually edit bundle/node files and logs; don't merge or
  close PRs; don't call `make behaviour-run` and internal modules; on
  `dfl` rejection — show the reason to the person, don't work around it.
- Implementation start: skill says it takes long, launches `dfl run` in
  background; "how's it going" — `dfl status -v`. Nothing more in v1 (§2).

### 5.5. What changes in the terminal

Nothing in behavior. Visible: commands `pending`, `reply`, `brief` in `--help`;
`dfl status` shows the pending question; without terminal instead of "run in
terminal" — "awaiting answer: … dfl pending / dfl reply".

### 5.6. Clarifications after builder review (agent decisions, owner verifies on reading)

General principle: **rules and limits live in `dfl` and are tested; the skill carries
only conversation content** (hints, layout, explanations).

1. **Which artifacts the skill rewrites.** Interview artifacts (personal path brief;
   discovery answers) — written and rewritten by session's Claude; stage nodes
   (design, decomposition, wave nodes) — agent inside `dfl`, as today.
   Consequence for the personal path "brief" pause: the owner's comment does not go to
   `dfl`'s paid interviewer; `dfl run` without terminal sets pending
   `brief-remarks` (comment text), skill revises the brief with the person,
   confirms "Correct?" and returns `dfl brief --revise`: new brief replaces
   the old one, brief approval record in `APPROVALS` is lifted and set again
   via the normal pause path. Terminal path doesn't change.
2. **`dfl brief` and check.** Always returns problems (`brief_problems`),
   doesn't move anything itself. Forced transfer of functions without criteria to
   "Clarify" — only with explicit `dfl brief --accept-uncovered` (analogous to
   the terminal limit of 20 questions / 3 checks); skill offers it
   to the person when fixing doesn't work. **Any change to the brief after "Correct?"
   — a new "Correct?"**: no text the person hasn't seen goes into the bundle.
   Pending `interview-personal` — signal "brief needed" with topic and, on
   continuation, log.
3. **Personal interview log is written as it goes**, not in one piece: skill after
   each exchange calls `dfl note` (replies in `agent`/`human` format of
   `interview.jsonl`; person's counter-questions and explanations — also, as
   replies). Switching to terminal mid-interview continues the same log —
   terminal interviewer already knows how to continue from the log (RF-1). `check`
   writes `dfl brief`.
4. **Enterprise: interview management — in `dfl`.** Question order, top-up of
   uncovered topics (one pass, holder's `--supersede`) and repair by
   GC-08/13/05 (one pass; GC-05 — engineer's verdict) is managed by `dfl`: each
   step — pending of its kind (`interview-question`, `interview-topup`,
   `interview-repair`) with question/holder id, which the skill returns back to
   `dfl answer --file --question … [--supersede]`. Exit from
   `stopped_interview` — same `dfl run`. "≤2 clarifications" limit not needed in skill:
   clarifications are part of the conversation before submission, without paid calls.
5. **Round limits between calls.** Edge-check resolution round counters
   (`MAX_ROUNDS`, "accept despite" suggestion on the last round) and repeat
   rewrites by owner comments are stored in the run state per wave/stage,
   not in a local call variable: the pending → reply → `dfl run` cycle gives
   exactly the same limits and cost boundary as the terminal. Test: N cycles
   without terminal = same number of paid calls and same suggestion as one
   terminal pass.

### 5.7. Clarifications after slices 3–5 (2026-11-19): code is authoritative

Implementation diverged from §4, §5.4, and §5.6 in three places; where the text above
differs from this list, the code (`lite/dfl.py`, `lite/pending.py`,
`lite/personal/flow.py`) and skill `skills/darkfactory/` are authoritative:

1. **`dfl status --json` doesn't exist.** State — `dfl status` (`-v` for more detail),
   pending question — `dfl pending --json`, collected interview —
   `dfl interview --json`.
2. **`brief-remarks` and `dfl brief --revise` don't exist.** Comment on brief at pause
   — answer to the `review` question via `dfl reply` in words; the next `dfl run`
   appends it to the interview log as a correction and re-opens
   `interview-personal`. Skill reassembles the brief and submits via regular
   `dfl brief --id … --file …`, then — a new "Correct?" (`brief-confirm`).
3. **Skill's answer in enterprise interview — `dfl answer --items <file> --id <id>`**
   (JSON `text` + `items` by `data.prompt` schema, makes the next
   `dfl run` itself), not `dfl answer --file --question … [--supersede]`: holder
   and `--supersede` for top-up and repair chosen by `dfl` by `id`. `--file`
   remains for manual YAML in terminal.

## 6. Delivery order (proposal)

1. Protocol (`pending.json`, `dfl pending`, `dfl reply`) + points 3 and 6 (without
   agent work before the question).
2. Points 4 and 5 (saving agent work before the question).
3. Enterprise interview: `pending --json` with coverage and findings,
   `dfl interview --json`.
4. Personal path: `dfl brief`.
5. Skill, installation, reference; live run of both paths in Claude Code Desktop and
   one terminal run (regression).

## 7. Verification

- Tests for each point: without terminal → `pending.json` and code 0; `reply` with
  valid/invalid answer; continuation takes the answer and does **not** make repeat
  paid calls (fake agent counter).
- Terminal screen/dialog tests — without modifications.
- End-to-end test without terminal: personal and enterprise path on fakes to implementation
  start only via `run/pending/reply/answer/brief`.
- Live run: both paths in Claude Code Desktop by a no-terminal colleague (or
  owner in that role).

## 8. Left for the builder

Exact `pending.json` schema and `--json` outputs; `id` format; kind names;
mechanism for passing layout rules to the skill without a copy; skill reference structure;
exactly how agent work is saved at points 4–5.
