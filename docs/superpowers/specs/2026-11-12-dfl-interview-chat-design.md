# `dfl` interview as a terminal conversation — design

Date: 2026-11-12. Status: draft awaiting owner approval. Reviewed
by a fresh implementer agent; their questions are closed by decisions from the design author
(§4, §5, §7, §8).

## 1. Why

Currently a colleague answers each interview question via a YAML file
(`dfl answer --file answer.yaml`): open an editor, recall the format, lay out
the answer into `G-`/`J-`/`FR-` items with `traces`, `Priority`, `Acceptance`,
save, run. A structure error — a `discovery` failure and a new round. There are
dozens of questions; by the owner's estimate, an interview that should take an hour stretches
into days. Laying out the answer into items is analyst work that an agent does better
than a person. Plus the runner output suggests the wrong command to the colleague
(`discovery answer --session … --role …` — they don't have it in their `PATH`).

Goal — **the interview as one terminal conversation**: a question on screen, a text answer,
the next question.

## 2. Owner decisions (2026-11-12)

1. The question is shown on screen, the person **answers with text**; no files or YAML.
2. **The agent lays out** the answer into items on its own; it **doesn't show** the breakdown after each answer.
3. A **command to view the current interview state** is needed: what is covered, which
   items are collected.
4. Correction — **by text** ("not once a week, but once a month").
5. **Hybrid:** the agent extracts meaning into the specified form, everything else (ids,
   references, required fields, YAML, submission, verification) is done by a script. A paid
   `claude` call per answer, clarification and correction — accepted.
6. Separately (outside this design, §9): test mode banner — one line;
   service info and state — via a separate command.

## 3. How `discovery` works (facts, pin `c7961b9`)

This determines what our agent must do.

- **Questions are not adaptive.** The next question is the first unanswered one from the bank
  `contract/frames/<frame>.md` in order; no LLM in `discovery`
  (`lifecycle.py:38-58`, `bank.py:149-170`). `next_action` carries `session_id`,
  `question_id` (`<frame>.<coverage_key>.NN`), `coverage_key`, `question_text`.
- **A topic is covered** if among the active items there is at least one with the topic's prefix
  (`render.py:154-173`); topic → prefix map — `FRAMES` in
  `contract/gate_check.py:18-45` (customer: goals `G`, personas `P`, jobs `J`,
  functions `FR`, nfr `NFR`, constraints `CON`, success_metrics `M`,
  out_of_scope `OUT`, risks `RK` — optional; engineer: systems `S`, interfaces `IF`,
  constraints `CON`, arch_preferences `AP`, risks `RK`, feasibility_review —
  covered by the fact of an answer).
- **An answer without an item of the required prefix doesn't cover the topic**, and `discovery` won't
  ask again: the question is considered answered, the interview moves on and at the end
  stops as not ready (live Linux run: 19 text answers, 8 topics not
  covered). This means **our agent must clarify about what's missing**, before submitting.
- **Answer receipt** (`payload.py`): `text` is required; `entries` — a list, `id`
  per `^[A-Z]+-\d+$`, `traces` — YAML list; duplicate id in one answer — failure;
  invalid file is rejected entirely (exit 1, `operation.status=unknown`).
- **Required item fields** are verified not at receipt, but by the brief linter
  (`gate_check.py:286-330`): `FR` — `traces` on existing `G`/`J`, `Priority`
  (Must|Should|Could|Won't) and `Acceptance`; `NFR` — `Acceptance` or `Target`;
  `M` — `traces` on `G`; `Q` — `owner_role`, `blocking`; `X` — `status`. The error
  surfaces only at the end, on the brief.
- **Active items**: the last answer to each question; the last declaration
  of each id wins entirely (`render.py:88-105`). To fix an item, re-declare its id;
  if it was declared in an answer to the same question — the answer is re-submitted
  entirely with `--question <id> --supersede` (otherwise `answer_conflict`).
- **Session state** — `$DISCOVERY_HOME/sessions/<id>/journal.jsonl`
  (default `~/.discovery/…`). No public command "show collected"; there are
  functions `discovery.render.effective_entries(events)` and
  `readiness(events, frame)`.

## 4. Colleague flow

```
$ dfl run --subject 'export reports to CSV'
Question 1 of ~N (goals): Why is this needed? What result counts as success?
> Accounting needs an operations export once a month to reconcile payments
> without manual copying.
>                                   ← empty line — answer finished
Clarification: how will we know the goal is achieved — what changes for accounting?
> Reconciliation for a month takes half an hour instead of a day.
>
Question 2 of ~N (users): …
```

- `dfl run` (and `dfl answer` without `--file`), when the run is waiting for an answer and **stdin is
  a terminal**, enters an interview loop: question → answer → (clarifications) → submit →
  next question — until the end of the interview; then the usual next pipeline step.
- Answer input — multiple lines, end — empty line. `Ctrl-D` or `/stop` —
  exit the loop; state is saved, `dfl run` continues from the current question.
- Agent clarifications — no more than **2 per question**. The person can answer "don't know"
  / "skip" — then whatever is there is submitted (the topic may remain
  uncovered; visible in the view command, §6).
- The loop runs **both interviews**: customer (before the brief) and engineer (after brief merge —
  a separate run with its own session; the loop starts on the next `dfl run`).
  The answerer's role — the one the run is going with (`--stakeholder`, default
  `customer`). A topic without a prefix (engineer `feasibility_review`) is covered by
  the answer itself: no items required, `text` is submitted.
- After the last answer the loop takes the same next step as `dfl answer` currently does after an answer
  (`run` — e.g., publishing a brief PR); no separate `dfl run` needed.
- The current question is taken from `discovery` by the loop (`discovery status` for the session — without
  journal changes), not from the runner output.
- Without a terminal (stdin not tty) behavior is as before: printing the question and hint
  `dfl answer --file answer.yaml`. **`dfl answer --file` is preserved** — for
  scripts and those who want to write YAML themselves. `--file` on `dfl answer`
  becomes optional: without it — the interview loop (terminal only);
  `--question`/`--supersede` still only together with `--file`.
- On screen — only the question, clarifications and next step. Runner hints
  `discovery answer …`/`make …` are not printed in the `dfl` path (§8).

## 5. Answer layout (hybrid)

For each answer:

1. **Agent** (one `claude -p` call) receives: question text, `coverage_key` and
   required prefix (from `FRAMES`), person's answer (with clarifications), active
   session items (id, topic, text — to reference `G`/`J` and avoid duplicates)
   and field rules (§3). Items can be of **any prefix of the frame topic**
   (an answer about goals often names jobs and functions too — the topic is credited for
   any item of its prefix); service `Q`/`X` items are not created by the agent. Returns
   **strict JSON** per schema, e.g.:
   `{"items": [{"prefix": "FR", "body": "...", "traces": ["G-01"],
   "priority": "Must", "acceptance": "..."}], "ask": "clarifying question or null"}`.
   The agent writes items **only from what was said**; what's not in the answer — doesn't invent,
   but asks via `ask`.
2. **Script** verifies and assembles:
   - JSON per schema (otherwise — one retry of the agent with the error text;
     a second failure — a message to the person "failed to parse the answer,
     please rephrase", without YAML or traceback);
   - there is at least one item of the required prefix (otherwise — clarification);
   - required fields by prefix (§3) and that `traces` point to existing
     ids (otherwise — clarification from the person if meaning is missing, or agent retry if
     the form is violated);
   - assigns ids: the next number of the prefix after **all ever declared**
     in the session journal (not just active) — replaced ids are not reused;
   - assembles YAML (`text` — person's answer verbatim, with clarifications;
     `entries` — items) and submits `discovery answer` (as currently
     `_discovery_answer`). `discovery` failure — agent retry with reason; to the person —
     only if the reason is in meaning.
**Submission and retries.** The answer is always sent with `--question <id of the current
question>`. If the loop interrupted after submission (disconnect, `Ctrl-D`), on
continuation `discovery status` will show the next question already — no retry
needed. `--supersede` — only for corrections (§7).

3. If the agent returned `ask` — show the question to the person, add the answer to the text,
   repeat step 1 (clarification limit — §4).

**Agent call** — the same `claude` as the colleague has, non-interactively:
`--safe-mode`, no tools (text answer only), model from `[harness]`
config (`model`); `harness.author` not `claude` — failure with hint
`dfl answer --file`. Input — prompt via stdin, output — JSON in stdout. This call —
not authoring a bundle node: it doesn't write files, doesn't go through `author_launch` and
lives in `lite/` (outside `governance/`, outside the sandbox process spawn site list).
`dfl` works only in test mode, where the author is already a plain user process; strict is not affected by this path.

## 6. Interview state view

Command `dfl interview` (name — §10) prints for the current run:

- topic and number of the current question;
- topics: covered / not covered (required and optional);
- collected items in human text by topic:
  `FR-01 monthly operations export to CSV — Must; criterion: file opens in
  Excel, one row per operation; → G-01`;
- what blocks readiness (`readiness_findings` in human terms).

Source — `discovery` itself at the pinned version: a small devtools script
runs in the `discovery` environment's interpreter (`uv run --frozen --project
<discovery> python -I <devtools script>`; neighbor's code is only read, not
changed) and returns JSON from `effective_entries`/`readiness` and
`FRAMES`. This is the internal `discovery` API (no public command) — the link is held by
a pin and a test on it; an inbox request for a public session view command is
filed in `discovery` (§9).

## 7. Corrections

`dfl correct '<text>'` (name — §10), e.g.
`dfl correct 'not once a week, but once a month'`:

1. The agent receives active items and the correction, returns changed items
   (with their ids) in the same JSON schema.
2. The script finds the **holder** of each item — the answer whose declaration of id
   is currently active (`entry_holders`, `render.py:127-138`), reassembles that
   answer **entirely** (unchanged items — as they were, changed ones — new) and
   submits `discovery answer --question <id> --supersede`.
3. Prints one line: what changed (`FR-01: "once a week" → "once a month"`). Didn't understand
   what to change — asks again.

## 8. Runner output in the `dfl` path

The minimum without which the conversation won't work: in the `dfl` path the runner doesn't print
`answer outside spec-loop … discovery answer --session …` and `make …` hints;
the interview question is shown by `dfl`. The `discovery answer` hint is printed by
`governance/runner.py` from `_print_answer_hint` and three other places (around lines
2126, 2419, 2453) — all must be silenced. The method (flag/runner call mode from
`dfl`) — implementer's decision; `governance/runner.py` is outside authority-root. The rest of output cleanup — §9.

## 9. Non-goals and related

- **Clean `dfl` output** — a separate design per owner decision: test banner —
  one line; service info and state — via a separate command. Only §8 here.
- Changes to `discovery` — no. Request for a public session view command — inbox
  issue in `discovery` (cross-repo channel, ADR-ECO-006), doesn't block.
- Adaptive question selection (`discovery` asks them in bank order) — not changing.
- Showing breakdown after each answer — no (owner decision 2).

**Anti-goals:** agent attributes to the person what they didn't say; format error
reaches the person; person sees YAML or traceback; `dfl answer --file` breaks.

## 10. Left for the implementer

- Names of the view and correction commands (`dfl interview`, `dfl correct` — working names).
- Exact JSON schema of the agent's answer and prompt text (with tests for §3 rules).
- Question number "N of ~M" — from the bank if available, otherwise without "of".
- How the runner in the `dfl` path stays silent about `discovery answer`/`make` (§8).

## 11. Verification

- Tests with fake agent: answer → YAML with correct prefix, id,
  `traces`, fields; answer without required prefix item → clarification; clarification
  limit; "skip"; broken JSON → one retry → message; `discovery` failure → agent
  retry; correction → `--supersede` with full answer and preserved other items; without
  tty — previous path; `dfl answer --file` — as before.
- Link test with `discovery` at pin: view script reads a real session journal
  (local `discovery`, no network).
- Live verification on the server: interview topic from start to brief as a conversation;
  correction; `dfl interview` in the middle and at the end. Measure — brief ready without
  a single YAML file, by hand.
