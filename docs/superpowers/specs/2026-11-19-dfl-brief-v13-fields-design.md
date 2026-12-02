# dfl: brief v1.3 contract fields in layout and repair (devtools#813)

Status: approved by owner on 19.11 (schema — in conversation; decisions A and B — below).

## 1. Why

Since 16.11 (brief contract v1.3 re-vendor, #773/#780) the customer brief passes
verification only with fields that `dfl` doesn't fill:

- **GC-18/19** — section `## Translation table`: one row for each customer statement
  from which a constraint was derived (verbatim words, category, record ids,
  assumption, confirmer, deadline `YYYY-MM-DD`); has rows for all four
  required categories `do`, `don't do`, `cost`, `prove`.
- **GC-20** — each `NFR` has a `Category`; has ≥1 `NFR` of category `perf` and
  ≥1 `cost`, their goal — a number with a unit or reference to `Q-NN`.
- **GC-21** — domains `process`, `data`, `quality`, `operations` are covered by `owns:`
  at a `P` (owner named) or an open `Q` (not named).

discovery already accepts these fields (`entries[].category`, `entries[].owns`,
top-level `translations`), but `lite/structure.py` layout doesn't request them, and
`lite/gate_repair.py` and `lite/interview_remote.py` don't repair them.
Result: any enterprise customer interview via `dfl` — both in terminal and without
it — ends at `stopped_interview` stop (code 10). Found in a live run on 19.11
(eng-helper).

**Goal:** customer interview via `dfl` reaches a brief that passes
GC-18…GC-21 without manual brief editing — in terminal and without terminal (skill).

## 2. Non-goals

- Engineer frame — unchanged (engineer layout prompt is byte-for-byte the same).
- `discovery` repo is not touched (it already accepts the fields); short question set
  of the frame — discovery#86.
- GC rules are not changed, checks are not weakened.
- English path: enterprise stays Russian (#769).

## 3. Approaches (1 chosen)

1. **Layout fills fields as it goes + repair of missing at the end** —
   chosen by owner. Fields appear from the person's answers where they named them;
   what's not derivable — a question at the end, like GC-08.
2. Repair only at the end (don't touch layout) — fewer edits, but the table
   and categories would be assembled after the fact without the person's words at the moment of answering:
   the table requires verbatim customer words, which can't be recovered later.
3. Defaults without questions (category by heuristic, confirmer — interviewer role,
   deadline +14 days) — rejected by owner: decision A.

## 4. Owner decisions

- **A.** Confirmer and assumption deadline of the table — **one question at the end of
  the interview** for the whole table ("Who will confirm our assumptions and by what date?"),
  not defaults and not the agent's hypothesis.
- **B.** A full task: design → plan → execution by subagents.
- devtools#816 (interview length): skill can skip an entire topic block —
  that's slice 5; not done here.

## 5. Answer layout (terminal and without terminal — one source, R2 of slice 3)

Only for the **customer** frame (`view.frame`); for engineer the prompt and checks are unchanged.

- An `NFR` item gets `category` — a list from the dictionary
  `perf, cost, safety, security, compliance, availability, quality, …`
  (open: GC-20 only checks presence and `perf`/`cost`); written by agent
  by meaning of the item. For `perf`/`cost` the goal — a number with a unit or reference to `Q`
  (like number rules in v1.2).
- A `P` and `Q` item gets `owns` — a subset of
  `process, data, quality, operations`, only if the person named the owner
  (for `P`) or explicitly said there's no owner/doesn't know (for `Q`).
- The agent's answer gets optional `translations` — rows
  `{words, category, constraint, assumption}`:
  - `words` — verbatim quote from the answer (like `preference`);
  - `category` — from the table dictionary (`do`, `don't do`, `cost`,
    `prove`, `data`, `acceptance`, `operations`, `transfer`);
  - `constraint` — id of recorded `FR/NFR/CON/OUT` or `ref` of new items
    of this answer (the script will substitute ids, like in `traces`);
  - `assumption` — if the constraint doesn't follow directly from the words (our translation:
    threshold, rule), otherwise null.
  Confirmer and deadline the agent **does not write** (decision A).
- The script checks the form: dictionaries, references, no `|` and line breaks in
  cells (discovery will reject), empty `words` — form error (agent retry).
- `dfl answer --items` (skill) accepts the same `translations` in JSON; prompt
  in `dfl pending --json` — the same `build_prompt`.
- Updating an item (`id`) can change `category`/`owns`.

## 6. Repair at the end of the interview

After the current GC-08, GC-13, GC-05 — in this order (new records are needed
by the table before the assumption question):

1. **GC-20, no `Category` for `NFR-NN`** — agent suggests category by
   item meaning, person confirms (`yes`) or names their own in words; without
   terminal — `interview-repair` `category:<NFR-NN>`, answer — `dfl reply`
   (word(s) from dictionary or "yes" on hypothesis from `data`).
2. **GC-20, no `NFR` of category `perf`** (then `cost`) — question "Are there
   expectations for response speed and volume?" / "…for cost and budget?".
   Answer is laid out (agent / skill: `answer --items`) as `NFR` with this
   category; "unknown" (not "don't know": that's a skip, like everywhere in `dfl`) — `NFR` with goal-reference to a new research `Q`
   (`owner_role: analyst`) — gate closed honestly: value is sought by analyst.
3. **GC-21, domain without an owner** — "Who is responsible for <process/data/
   quality/operations>?" Name/role — `P` with `owns: <domain>`; "unknown", "nobody" —
   open `Q` with `owns: <domain>`, `owner_role: analyst`. Without terminal —
   `dfl reply` (text), no layout needed.
4. **GC-18/GC-19, table is empty or missing a required category** — first
   without a question: rows from already recorded items with `Preference` (words —
   `Preference`; category by item: `FR` → `do`, `OUT` → `don't do`,
   `NFR perf/cost` → `cost`, `NFR/CON compliance` → `prove`; assumption —
   item criterion/goal, that's our translation). If the required category is still
   missing — a question for it ("What did the customer say about what the system
   should NOT do?"), answer is laid out as an item and row.
5. **GC-18, assumptions have no confirmer/deadline** — **one** question for the whole
   table (decision A): "Who will confirm our assumptions and by what date?
   (e.g.: 'product owner, 2026-12-01')". Date — `YYYY-MM-DD` or
   `DD.MM.YYYY`; without date or with a past date — ask again; rest —
   confirmer. Written to all assumption rows without them.

Skipping any item — as now: not fixed, `GATE_LEFT`, next
`dfl run` will ask again (without terminal — pass marker, like in slice 3).

Each edit — sending the answer to the holder (`--supersede`), as now:
`NFR` — to the `nfr` topic holder, `P`/`Q` with `owns` — to the `personas` holder, table
rows — to the holder of the answer where the first row item was recorded. `appended`
merges `translations` too (rows of the holder's answer + new ones; a row with the same
`words` and `constraint` is replaced — that's how confirmer and deadline are appended).

## 7. Without terminal (`interview_remote`)

New `interview-repair` keys: `category:<NFR-NN>`, `nfr:perf`, `nfr:cost`,
`owner:<domain>`, `table:<category>`, `assumptions`. Answer form:

- `category:*`, `owner:*`, `assumptions` — `dfl reply` with text (like GC-05 verdict):
  `pending.check` accepts non-empty text; parsing — by script;
- `nfr:*`, `table:*` — `dfl answer --items` (skill layout per record `prompt`),
  "skip" — `dfl reply`.

`data` of records carries the category hypothesis (for `category:*`) and list of assumptions
(for `assumptions`) — skill shows them to the person.

## 8. Incidental

- `TODO.md`: waiting for discovery#86 — checkbox with
  `@blocked_by:todo://discovery/customer-frame-short-set` (cross-repo-waits rule).
- Review #818 tail: `spec_loop.recover_wave_run_from_github` computes the slug
  lazily — only without `--ws-id`.

## 9. Verification

- Unit: `category`/`owns`/`translations` form (dictionaries, references, `ref` →
  id, cells without `|`), engineer prompt byte-for-byte unchanged.
- Repair: each of the five steps of §6 in terminal (fake agent/ask) and without
  terminal (pending → reply/answer --items → run) on discovery fakes;
  `appended` with `translations`.
- End-to-end: customer interview on fakes to a brief where the vendored
  `gate_check` doesn't give GC-18…GC-21 (brief for verification is assembled in the test from
  sent payloads in the contract §2 section format — same as discovery renders).
- Live run (owner): eng-helper without terminal, brief passes verification.

## 10. Left for the builder

Exact question and prompt texts; category hypothesis — agent or dictionary by
item words; `data` format for new records; parsing the confirmer/deadline answer
(beyond what's set in §6.5); how the test assembles the brief for `gate_check`.
