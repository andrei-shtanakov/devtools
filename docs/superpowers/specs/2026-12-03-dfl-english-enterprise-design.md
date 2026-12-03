# dfl in English: the rest of `lite/` (#769, slice 2)

Date: 2026-12-03. Issue: devtools#769. Status: scope approved by the owner on
2026-12-03 (all of `lite/`, `governance/` later; default language stays `ru`
until the slice is finished). Slice 1:
`docs/superpowers/specs/2026-11-18-dfl-english-personal-design.md`.

> **Note, 2026-12-03 (after the slice):** the default language was switched to
> `en` in a separate change, as planned in "Out of scope". Where this document
> says "`ru`" as the last step of the resolution order or "default language
> stays `ru`", read: a call with no `--lang`, no `DFL_LANG` and no run to
> continue is English, and a new run always records its language (`en`
> included). What did not change: a personal run with no `language` field and
> an enterprise run directory with no `dfl-language.json` are Russian — they
> were started while Russian was the only or the default language — and an
> invalid stored value still falls back to `ru` (`i18n.LEGACY_LANG`). The
> refusal on an invalid `--lang`/`DFL_LANG` is printed in the language of the
> other, valid source, otherwise in English. The text that comes from
> `governance/` in an English enterprise run (stop-reason frames, gate findings
> rows, GitHub texts) is still Russian.

## Why

The repository is public and is read by people who do not know Russian. Slice 1
gave an English **personal** path. Everything else `dfl` prints from `lite/` is
still Russian: the enterprise path, `--help`, `init-repo`, `install`, `report`,
the customer interview. Internal tools (`df/`, `merge-pr.sh`, `review-pr.sh`)
were switched to English directly; `lite/` keeps both languages through the
string catalog, by the owner's decision of 2026-12-02.

Measured on 2026-12-03 (string literals with Cyrillic outside docstrings):
`lite/` — 1019, of which 201 are catalog keys; `governance/` — 3343, 18.

## Goals

- With `language=en`, every message that code in `lite/` prints is English:
  the enterprise path, refusals, `--help`, `init-repo`, `install`, `report`.
- The enterprise run remembers its language, like the personal run does.
- A test fails on any Russian literal in `lite/` that is neither a catalog key
  nor on a named list of exceptions with a reason.
- English `docs/darkfactory-for-colleagues.md` next to the Russian one.
- Russian mode: the same output for the same input, existing tests unchanged.

## Non-goals

- `governance/` (runner, node approval, acts, `task_bridge`, guards). An
  English enterprise run still prints Russian where the text comes from
  `governance/`. That is slice 3: part of it is under authority-root, and it
  needs its own decision on which text is for people and which is a record
  that code reads.
- Language of enterprise **artifacts** written by governance agents
  (requirements, behaviour, design, acceptance, decomposition, `tasks.md`) —
  slice 3 together with their grammar checks.
- Output of neighbours (discovery, spec-runner).
- Switching the default language. A separate PR after this slice.
- Changing language in the middle of a run.

## Anti-goals

- A Russian run that changed in one line.
- An answer given in one environment and lost in another because the question
  id (a hash of the question text) changed with the language.
- A catalog where the two versions of a message can drift apart without a test.

## Design

### Language of an enterprise run

Today `dfl.py` pins the enterprise path to Russian (`_enterprise_language`,
11 call sites): the run has no stored language, the question id is
`sha256(text)`, and a `dfl reply` from an environment with another `DFL_LANG`
would miss the question (review of slice 1, I1).

- The language of a **new** enterprise run is resolved like the personal one
  (`--lang`, `DFL_LANG`, `ru`) and stored once, in a file that `lite/` owns
  inside the run directory (`dfl-language.json`, written with the run's first
  step). `governance/run_state` is not touched.
- Every later call takes the language from that file; flag and environment do
  not override it (one warning line on a mismatch, as in slice 1).
- A run directory without the file is a Russian run. Runs started before this
  slice therefore keep their text and their question ids.
- `_enterprise_language()` becomes "set the language of this run"; the pin to
  Russian disappears. The tests of `tests/test_lite_english_enterprise.py`
  that assert the pin are rewritten to assert the new rule: the stored
  language wins over the environment, the answer survives a call from another
  environment, an old run stays Russian.
- `dfl status`: each enterprise block in the language of its run, as personal
  blocks already are.

### `--help`

argparse builds help text before arguments are parsed. The language for the
parser is taken from a pre-scan of `argv` for `--lang` and from `DFL_LANG`,
otherwise `ru`. `--lang` stays an option of `run`; other commands follow
`DFL_LANG` or the run they continue. Help strings go through the catalog.

### Catalog

- The mechanism of slice 1 is unchanged: `t(template)`, key is the Russian
  template, placeholders checked by test, translation at the point of use.
- An f-string with Russian text becomes `t("…{name}…").format(name=…)` — the
  catalog cannot hold fragments.
- The dictionary is split by module group so that groups can be done in
  parallel: `lite/i18n_en.py` keeps slice 1 and merges
  `lite/i18n_en_<group>.py`. A key defined twice with different text is a
  test failure.

### What is not a message

Each Russian literal in `lite/` falls into one class; only the first goes to
the catalog.

| Class | Examples | In this slice |
|---|---|---|
| Message printed by `dfl` | refusals, progress, hints, `init-repo` PR body, `report` headings | catalog |
| Answer words | `согласен`, `все`, `не`, `записывай` in `gate_repair.py` | English words accepted **in both modes**, hints show the run's language |
| Prompt to an agent | structurer and correction prompts in `structure.py`, `interview_view.py` | English variant chosen by an explicit `lang` argument from the run, not by the global |
| Heuristic over the customer's text | word stems in `brief_v13.py` (`скорост`, `нагрузк`, `никто`) | English stems added next to the Russian ones, both always active |
| Text of a neighbour that code matches | `^GC-08 error … нет **Acceptance**` (discovery gate) | exception: it is the neighbour's output |
| Text that code reads back from its own files | labels, markers, placeholders such as `<<ответ человека>>` | both forms accepted on reading, the run's language on writing; if the file outlives the run — exception |

Before translating a string, the implementer checks whether anything compares
with it, parses it or stores it — and moves both ends.

### Completeness test

`tests/test_lite_i18n.py` gets a strict check over `lite/**/*.py`: every
string literal with Cyrillic outside docstrings is

- a key of the catalog, or
- an entry of `tests/lite_i18n_exceptions.py` — `(file, literal) → class and
  reason`, classes from the table above, or
- in a module on the list `PENDING_MODULES`.

`PENDING_MODULES` exists only while the slice is in progress: the first PR
puts every unfinished module there, each next PR removes its modules, the last
PR deletes the list. An exception that no longer matches a literal fails the
test, so the list cannot rot.

The scenario tests of slice 1 stay. For the enterprise path a new file runs
the existing fake-agent scenarios with `language=en` and asserts that stdout
and stderr have no Cyrillic except text that comes from `governance/`, from
the fake agent or from the user — the `governance/` part is matched by a
named list, so slice 3 can shrink it.

### Documentation

`docs/darkfactory-for-colleagues.md` quotes `dfl` output and a test compares
the quotes. The English version is a second file,
`docs/darkfactory-for-colleagues.en.md`; the test checks each file against the
output in its language. The README links to the English one.

## Order of work

1. **Core.** Stored language of the enterprise run, removal of the pin, help
   language, split dictionary, strict test with `PENDING_MODULES`.
2. **Command path.** The rest of `lite/dfl.py` and `--help`.
3. **Repository and installation.** `init_repo.py`, `install.py`, `report.py`,
   `stop_findings.py`, `failure_log.py`, small modules.
4. **Customer interview.** `structure.py`, `interview_*.py`, `brief_v13.py`,
   `gate_repair*.py`, `lite/personal/brief.py` — messages, prompts, answer
   words, stems.
5. **Guide.** English `darkfactory-for-colleagues`, deletion of
   `PENDING_MODULES`.

Groups 2–4 do not share files except the catalog merge line and
`PENDING_MODULES`.

## Left for the implementer

- The exact list of literals per module and their classes.
- Wording of the English text: short, neutral, the vocabulary of slice 1 and
  of `README_FULL.md`.
- Whether a module's prompt is better as a file under `lite/prompts/en/` or as
  a second constant.

## Risks

- Group 4 is not mechanical: an English prompt changes what the agent writes
  into the brief, and the brief is checked by the discovery gate. English
  fixtures must pass the same gate checks as the Russian ones.
- A mixed screen in an English enterprise run until slice 3. Stated in the
  guide.
- Question ids of an English enterprise run differ from the Russian ones by
  construction; safe only because the language is fixed per run.
