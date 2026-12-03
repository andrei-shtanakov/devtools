# dfl in English: personal path (#769, slice 1)

Date: 2026-11-18. Issue: devtools#769. Status: design awaiting owner approval; incorporated review
from `_cowork_output/2026-11-18-dfl-english-personal-design-review.md` (P1×2, P2×2).

> **Note, 2026-12-03:** the default language is now `en` (the last step of the
> resolution order below). Records without a `language` field are still `ru`.
> Details: the note at the top of
> `docs/superpowers/specs/2026-12-03-dfl-english-enterprise-design.md`.

## Why

The owner needs a demo run of `dfl` in English — personal path,
from the track question to the merged PR. Demo deadline — 2026-11-26; after the code, days are
needed for a live run, files and videos, so the code must be ready by
2026-11-23 (live English run on the demo project — that day).

This is the first slice of #769: the language selection mechanism and the string catalog covering
**only the personal path**. Enterprise path, documentation and `--help` — next
slices with the same mechanism.

## Goals

- A personal path run with `language=en` shows only
  English text in the terminal: track question, interview, review pauses,
  `dfl pending` / `dfl reply` questions, edge-check resolution, manual checks, stops,
  progress, `dfl status`, rejections.
- Artifacts written by agents — in English: brief, design,
  decomposition, edge-check findings, `tasks.md` (human strings),
  PR description, manual check issues.
- Russian mode — byte-for-byte unchanged (default).

## Non-goals

- Enterprise path (`governance/*` outside the list below), `dfl answer`,
  `interview`, `correct`, `init-repo`, `report`.
- argparse `--help`, README and guide — in Russian until the next slice.
- Neighbor output (spec-runner, discovery): in a personal run it goes to log
  (`_QuietOps`), on screen — only at `DFL_VERBOSITY=3`. Not touched.
- Changing language mid-run.

## Anti-goals

- Russian run changed in even one line.
- English mode that breaks parsing: answer "next" not accepted,
  English decomposition doesn't pass structure check, `tasks.md` not
  read by spec-runner.
- Two versions of one message diverging without a test.

## Approaches (1 chosen)

1. **String catalog for the personal path** (chosen by owner on 18.11): messages
   are wrapped in translation, key — Russian template, English text — in
   the dictionary; agent prompts — English file variants; completeness test.
2. Full catalog across all of dfl — correct for all of #769, but won't fit
   before the demo.
3. Translating strings on output (in `say`) — breaks on substitutions, tech debt.

## Design

### Language selection

Language is determined **at CLI call start, before the first output** (test banner
is printed by `_require_test_mode` before any command, `lite/dfl.py:455`):

1. flag `--lang en|ru` (for `run`; other commands have no flag);
2. env variable `DFL_LANG`;
3. the language of the run this command will continue — found without side effects
   (`personal_state.active_for(repo, subject)` / `--run-id`): `PersonalRun.language`;
4. `ru`.

- On a **new** run the chosen language is saved to `PersonalRun.language`.
  On continuation the saved language overrides the flag and env (mismatch — one
  warning line in the run's language).
- Records without a `language` field — `ru`. Value not from `{ru, en}` in the flag or
  env — rejection (code 2) in Russian; in a saved run — treated as `ru`
  with a warning.
- Errors before the run is determined (config not test, target not found) — in the language
  of steps 1–2, otherwise `ru`.
- Test banner: `governance/df_config.py` (authority-root) is not touched.
  English banner is assembled by the dfl layer from the same config facts; Russian —
  the previous `df_config.test_banner*` call.
- Each CLI call starts with explicit `set_language(...)`; state doesn't survive the call.
- `language` key in DarkFactory config — not in this slice (authority-root).

### `dfl status`

One call shows enterprise runs, active and completed personal ones —
among them there may be Russian and English ones. Common header and banner — in
the language of steps 1–2 (otherwise `ru`); each personal run block — in its
saved language (language switching scoped to the block, then
restored); enterprise blocks — in Russian.

### String catalog

- Module `lite/i18n.py`: `t(template: str) -> str` — returns the translation
  of the template for the current language, otherwise the template itself. Current language — module
  variable with `set_language(lang)` and context manager `language(lang)`
  for `status` blocks; set at call start (section above).
- Dictionary `lite/i18n_en.py`: `EN: dict[str, str]` — Russian template →
  English. Templates with `{name}` are translated before `.format()`; placeholders
  in the translation — same set (test verifies this).
- Constants and literals printed by the personal path are wrapped
  (survey on 18.11): `lite/personal/*`, personal part of `lite/dfl.py`,
  `lite/output.py` (`refusal`), `lite/pending.py`, `lite/review_pause.py`,
  `lite/owner_review.py`, `lite/edge_resolve.py` (personal part),
  `lite/manual_ask.py`, `lite/interview_chat.py` (input),
  `governance/manual_checks.py` (questions, issue/comment bodies),
  `governance/run_resume.py`, `governance/run_progress.py`,
  `governance/auto_tasks.py` (`notice`, `TUI_HINT`),
  `governance/review_remarks.py` (stage labels, PR section),
  `governance/decomposition_guard.py` (`graph_findings` messages visible
  on the personal path). None of these files are under authority-root —
  verify before planning against `contracts/authority-root/v1/paths.env`.
- Constants currently computed at import (`X = "…"`) remain
  Russian templates; translation — at the point of use (`t(X)`), so the language
  is set after import.

### Answer words

- English words are accepted **in both modes** (simpler, and an
  English answer copy in Russian mode doesn't break it):
  - Russian-mode "next" / "yes" / "ok" / "1" → plus `next`, `yes`, `ok`, `done`;
  - Russian-mode: remove / drop / accept / keep → `remove`, `drop`, `accept`, `keep`;
  - Russian-mode "own:" / "disagree:" → plus `own:`, `disagree:`;
  - Russian-mode "/stop" → plus `/stop`; Russian-mode "skip" / "don't know" → `skip`, `don't know`;
  - Russian-mode "fix:" in interview → plus `fix:`;
  - manual check verdicts → `passed`, `failed`, `passed with caveat`.
- Answer hints (`accepts`, option texts) show words of the run's language.
- Question id (`sha256(text)`) depends on text — language is fixed for the run,
  so ids are stable.

### Prompts and artifacts

- English variants: `lite/personal/prompts/en/{interviewer,design,decomposition}.md`.
  Loaders (`interviewer.PROMPT_PATH`, `nodes.PROMPTS`) select the directory by run language.
  Headers added by code (`nodes.build_prompt`, `revise_prompt`, "## Edit mode",
  "Owner's decision"), — via the catalog.
- Machine grammar is not translated: ids (G/FR/D/DT/BEH), `#### D-NN:`,
  `**checked_by**`, `scenarios:`, `depends_on:`, `type: implement`,
  `owner: dev`. Two Russian labels that code reads back
  (`**Criteria:**` (English) / `**Criteria:**` (Russian-mode), `## Checks` (English) / `## Checks` (Russian-mode) in `personal/check.py`) get
  English pairs (`**Criteria:**`, `## Checks`); parser accepts both.
  English decomposition prompt asks for English ones.
- Brief: `render_brief` headers — via catalog; language of values is set
  by the English interviewer prompt.
- Edge-check: contract directory `contracts/edge-check/v1-en/` —
  `instruction.md`, `response-schema.json` (copy), rules for personal path only.
  Directory selection — in three places (`personal/check.py`,
  `nodes.py`, `edge_resolve.py`). New check identity is expected. Headers in
  `governance/edge_check/prompt.py` — by language. Triage prompt
  (`edge_triage.build_prompt`) — English variant.
- `tasks.md`: **all** human strings generated by
  `task_bridge.render_tasks_dt` (header, task description "Implement
  scenarios …", completion condition "verify group …", checklist verb forms,
  waiver and repeatable obligation texts) get an explicit language parameter
  (`lang: str = "ru"`) — Russian output and enterprise calls don't change.
  Not by global replacement over a finished document. Machine grammar
  (`### TASK-NNN:`, `P2 | TODO   Est:`, `Source:`, `- [ ]`, ids) doesn't
  change; finished English `tasks.md` is verified whole and by parser
  (`decomposition_guard`/spec-runner format, like current
  tests). Header line substitution in `lite/personal/tasks.py` switches to
  the same parameter.
- PR description and manual check issues — via catalog.

### Acceptance: mandatory demo set (fixed in advance)

English mode scenarios (new test file, English fake agents;
existing tests don't change):

1. new run `dfl run --lang en` — track question, interview, brief;
2. review pause and continuation **in a separate call without flag and
   `DFL_LANG`** (language from run);
3. `dfl pending` / `dfl reply` — comments, "Delete …?", edge resolution;
4. edge-check resolution with English findings;
5. manual check (question, issue/comment);
6. `dfl status` with mixed runs (Russian + English);
7. normal stop and rejection (code 2).

Verified:

- stdout/stderr — no Cyrillic except text entered by the user
  or returned by fake agent;
- deterministic artifacts — `00-brief.md` (headers), `tasks.md`,
  PR body, manual check issue/comment bodies, prompts passed to
  agents — no Cyrillic with English fixtures;
- catalog: every template that went through `t()` in these scenarios has
  a translation (test collects `t()` misses), every `EN` key appears in
  code, placeholders match;
- `v1-en`: `response-schema.json` byte-for-byte equal to `v1`, structural fields
  of two rules (id, roles, classes) equal to `v1` — only text differs;
- Russian mode: previous test suite green without modifications. "Byte-for-byte"
  means previous output for previous inputs; accepted answer set
  is intentionally extended with English words.

Live run on 23.11 separately confirms the language of real agent answers.

### Review responses from reader (18.11)

- **What code reads back.** Full list of parsed Russian on the personal path:
  - answer words (section above);
  - labels `**Criteria:**` (Russian-mode) / `**Criteria:**` (English), `## Checks` (Russian-mode) / `## Checks` (English) (`personal/check.py`);
  - wait prefixes `manual_ask.is_wait`: Russian-mode "waiting for answer: " / "waiting for answers",
    `PAUSED` — `is_wait` accepts both languages;
  - header line `_DRAFT_SENTENCE` in `lite/personal/tasks.py`.

  Manual check comment and issue markers (`comment_marker`,
  `issue_marker`) and `_WAIVED` — grammar, not translated.
  `review_remarks` doesn't parse text. Everything else translates freely.
- **edge-check `v1-en`.** `response-schema.json` without Cyrillic — byte copy.
  `instruction.md` and two personal path rules
  (`personal-design-vs-brief.yaml`,
  `personal-decomposition-vs-design-brief.yaml`) — translation; no enterprise
  rules in `v1-en`. In `lite` check identity is not compared against anything fixed;
  enterprise and `edge_check.py` stay on `v1`.
- **Language passing.** Agents (author, check, triage, interviewer) —
  child processes receiving the finished prompt text. Therefore language of
  prompts and contract directories is passed explicitly as an argument from
  `run.language`, not as a global. `t()` with module language — only for
  messages printed in the `dfl` process.
- **Tests.** See "Acceptance" above: set is fixed, reducing coverage
  doesn't make it green.
- **Fallback.** A smaller pre-named scenario — items 1–4 and 7
  of the set (without manual checks and mixed `status`); if the full
  set doesn't fit by 21.11, the owner is notified on 21.11, and the commitment is narrowed
  explicitly: manual checks and `status` are not shown in the demo.

## Left for the implementer

- Exact list of literals by module (survey gave counts, not the list).
- English text wording (simple, neutral; owner reads through the demo path during the live run).
- Exactly how to parameterize existing tests (language fixture).

## Risks

- Volume: ~600–800 lines on the personal path. If by 21.11 it doesn't fit —
  priority is the demo scenario screen (track → interview → pause → reply →
  edge → code → manual checks → PR), rest falls back to Russian.
- The model may write in Russian if the basis (brief) is Russian — for the demo
  the brief will be in English.
- Language of the **application being created** is not set by this design: if the demo
  application should be in English, that requirement is written in its brief.
- Task headers and spec-runner errors may appear on screen via
  `run_progress.event_line` (`governance/run_progress.py:134`) — this is task text
  (English with English decomposition) and spec-runner messages
  (not translated, only on failure).
