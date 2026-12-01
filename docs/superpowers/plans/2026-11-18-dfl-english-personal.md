# dfl in English: personal path (#769 slice 1) — plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `dfl run --lang en` runs the personal path entirely in English — screen and
artifacts — without changing Russian mode.

**Architecture:** String catalog `lite/i18n.py` (key — Russian template,
translation — `lite/i18n_en.py`), call language is set before first output, run language
is stored in `PersonalRun.language`. Texts for agents and artifacts
receive language as an explicit parameter (`lang: str = "ru"`), prompts — English
file variants, edge-check — contract directory `contracts/edge-check/v1-en/`.

**Tech Stack:** Python 3.13, uv, pytest, ruff (88), pyrefly.

**Spec:** `docs/superpowers/specs/2026-11-18-dfl-english-personal-design.md`
(approved by owner 18.11; review incorporated from
`../_cowork_output/2026-11-18-dfl-english-personal-design-review.md`).

## Global Constraints

- Default — `ru`; Russian output for previous inputs is byte-identical to before.
- Existing tests are not changed (except when a test pins the exact set of accepted words — then extend, not weaken).
- Do not touch `governance/df_config.py` and any paths from
  `contracts/authority-root/v1/paths.env`.
- Machine grammar is not translated: ids (`G-`, `FR-`, `D-`, `DT-`, `BEH-`),
  `#### D-NN:`, `### TASK-NNN:`, `P2 | TODO   Est:`, `Source:`, `- [ ]`,
  `**checked_by**`, `scenarios:`, `depends_on:`, `type: implement`,
  `owner: dev`, markers `comment_marker`/`issue_marker`, `_WAIVED`.
- English answer words are accepted **in both modes**:
  `next`/`yes`/`ok`/`done` (like "continue"/"yes"/"ok"), `remove`/`drop`/
  `accept`/`keep` (remove/drop/accept/keep), `own:`/`disagree:`,
  `/stop`, `skip`/`don't know`, `fix:`, `passed`/`failed`/
  `passed with caveat` (manual check verdicts).
- Call language order: `--lang` → `DFL_LANG` → continuing run's language →
  `ru`. Stored run language takes precedence over flag/env. No field — `ru`.
  Invalid flag/env value — refusal code 2 in Russian; in run.json —
  `ru` + warning.
- Enterprise path, `--help`, README/guide (except short section about `--lang`) — not in this slice.
- Translation — not by global replacement on ready text: template is translated
  before `.format()`, artifact is rendered directly in the target language.

## Review Focus

1. Old run without `language` field, continuation without flag — output is
   previous Russian (Task 2).
2. English run, `dfl reply` with "next" / Russian run with `next` —
   both accepted (Task 3).
3. `--lang de` or `DFL_LANG=xx` — refusal code 2 before banner, nothing
   created (Task 2).
4. English decomposition with `**Criteria:**` / `## Checks` passes
   `decomposition_problems`, English `tasks.md` is read by
   `run_progress.read_tasks` and `run_resume.task_progress` (Task 5).
5. Template translation lost placeholder `{name}` — catalog test fails
   before runtime (Task 1).

---

### Task 1: Catalog core and run language

**Files:**
- Create: `lite/i18n.py`, `lite/i18n_en.py`, `tests/test_lite_i18n.py`,
  `tests/personal_en.py` (test utilities)
- Modify: `lite/personal/state.py` (`PersonalRun`, `new_personal_run`)

**Interfaces:**
- Produces:
  - `i18n.LANGS: tuple[str, ...] = ("ru", "en")`
  - `i18n.set_language(lang: str) -> None`, `i18n.current() -> str`
  - `i18n.language(lang: str) -> ContextManager[None]` — temporary, with
    restoration
  - `i18n.t(template: str) -> str` — translation for current language; in `en`
    template with Cyrillic without translation is returned as-is and
    recorded in misses
  - `i18n.misses() -> frozenset[str]`, `i18n.reset_misses() -> None`
  - `i18n.LanguageError(ValueError)`;
    `i18n.resolve(flag: str | None, env: Mapping[str, str],
    stored: str | None) -> str` — order from Global Constraints; bad
    flag/env — `LanguageError`; bad `stored` — `"ru"`
  - `i18n.stored_language(raw: object) -> tuple[str, bool]` — (language,
    whether value was invalid) for run.json
  - `i18n_en.EN: dict[str, str]`
  - `PersonalRun.language: str = "ru"`;
    `new_personal_run(..., language: str = "ru")`
  - test utilities `tests/personal_en.py`:
    `cyrillic(text: str, allowed: Iterable[str] = ()) -> list[str]`
    (lines with Cyrillic after removing `allowed`)

- [ ] **Step 1: Failing tests** in `tests/test_lite_i18n.py`:
  - `test_t_returns_template_in_ru`, `test_t_translates_in_en` (temporary
    record in `EN` via monkeypatch), `test_t_records_miss_in_en`;
  - `test_language_context_restores`;
  - `test_resolve_order` — `("en", {"DFL_LANG": "ru"}, None) == "en"`,
    `(None, {"DFL_LANG": "en"}, None) == "en"`,
    `(None, {}, "en") == "en"`, `(None, {}, None) == "ru"`;
    stored takes precedence: `("ru", {}, "en") == "en"`;
  - `test_resolve_rejects_bad_flag_and_env` — `LanguageError` for
    `"de"` in flag and `DFL_LANG=xx`;
  - `test_stored_language_bad_value` — `stored_language("de") ==
    ("ru", True)`, `stored_language(None) == ("ru", False)`;
  - `test_catalog_placeholders_match` — for each `EN` pair the set of
    `string.Formatter().parse` names matches;
  - `test_catalog_keys_in_code` — each `EN` key appears as a
    literal (after merging adjacent strings — via `ast`) in `lite/` or
    `governance/`;
  - `test_old_run_json_loads_as_ru` — run.json without `language` →
    `load(...).language == "ru"`.
- [ ] **Step 2:** `uv run pytest tests/test_lite_i18n.py -q` — FAIL.
- [ ] **Step 3:** implement; `EN` initially empty.
- [ ] **Step 4:** tests PASS; `uv run pytest tests/test_lite_personal*.py -q`
  green.
- [ ] **Step 5:** commit `dfl i18n: string catalog and run language (#769)`.

### Task 2: Call language, banner, `status`, `abandon`

**Files:**
- Modify: `lite/dfl.py` (parser `run`, `main`/`_dispatch`,
  `_require_test_mode`, `_personal`, `status`, `_abandon_personal`,
  `pending_cmd`, `reply_cmd`)
- Test: `tests/test_lite_english_personal.py` (create)

**Interfaces:**
- Consumes: Task 1.
- Produces: `dfl run --lang {ru,en}`; `_call_language(args, cwd) -> str`
  in `lite/dfl.py` — call language before `_require_test_mode` (continuing
  run — `personal_state.active_for(slug, subject)` without side effects);
  `_test_banner_en(cfg) -> str | None` — English banner from same `cfg`
  facts (Russian — previous `df_config.test_banner*`).

- [ ] **Step 1: Failing tests** (via real entry `dfl.main`, fixtures
  as in `tests/test_lite_dfl.py`):
  - `test_lang_flag_unknown_refused_before_banner` — `--lang de` → code 2,
    output has no banner line, run not created;
  - `test_env_lang_unknown_refused` — `DFL_LANG=xx` → code 2;
  - `test_new_run_records_language` — `run --lang en --track personal` →
    `PersonalRun.language == "en"`;
  - `test_continue_without_flag_uses_run_language` — second call without
    flag and env: banner and first lines — without Cyrillic
    (`personal_en.cyrillic`);
  - `test_stored_language_beats_flag_with_warning` — run `en`,
    `--lang ru` → one warning line, output English;
  - `test_old_run_stays_russian` — run without field, call without flag —
    output equals output before change (compare with `DFL_LANG` unset and
    with Russian expected fragment from existing tests);
  - `test_status_mixed_runs` — active `en` and completed `ru` personal
    runs: `en` block without Cyrillic, `ru` block in Russian, header in
    call language (`ru` without flag).
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** implement; translatable strings at these locations — via `t()` and
  `EN`.
- [ ] **Step 4:** PASS; `uv run pytest tests/test_lite_dfl*.py -q` green.
- [ ] **Step 5:** commit `dfl: --lang and call language before first output (#769)`.

### Task 3: Answer words in both languages

**Files:**
- Modify: `lite/pending.py` (`VERDICT_WORDS`, `REVIEW_DONE_WORDS`,
  `EDGE_*_PREFIX`, `CONFIRM_KEEP_WORDS`, `check`), `lite/review_pause.py`
  (yes/no and agreement words by kind), `lite/personal/interviewer.py`
  (`YES_WORDS`, `SKIP_WORD`, `_FIX_PREFIX`), `lite/interview_chat.py`
  (`STOP_WORD`, `SKIP_WORDS`, `is_skip`), `lite/edge_resolve.py`
  (`_parse`, prefixes), `governance/manual_checks.py` (verdict parsing),
  `lite/manual_ask.py` (`is_wait` — both languages of wait prefixes)
- Test: `tests/test_lite_i18n_words.py`

**Interfaces:** acceptance — word sets from Global Constraints;
`append_correction` writes the run-language prefix (`fix:` / `fix:`),
parsing accepts both.

- [ ] **Step 1: Failing tests** — parameterized over words from Global
  Constraints, one test per parsing point:
  `test_review_done_words_both`, `test_confirm_words_both`,
  `test_edge_prefixes_both` (with `yo=ye` and case, as now),
  `test_manual_verdicts_both`, `test_interview_yes_skip_fix_both`,
  `test_stop_word_both`, `test_is_wait_both_languages`;
  plus `test_ru_run_accepts_next` — Russian run, `dfl reply --text next`
  passes the pause.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** expand sets/prefixes; answer hints
  (`accepts`, `*_REFUSAL`, `ANSWER_HELP`) — via `t()`, run-language words.
- [ ] **Step 4:** PASS; existing tests of these modules are green.
- [ ] **Step 5:** commit `dfl: English answer words in both modes (#769)`.

### Task 4: Agent prompts and edge-check `v1-en`

**Files:**
- Create: `lite/personal/prompts/en/{interviewer,design,decomposition}.md`;
  `contracts/edge-check/v1-en/{instruction.md,response-schema.json,README.md}`,
  `contracts/edge-check/v1-en/rules/{personal-design-vs-brief.yaml,
  personal-decomposition-vs-design-brief.yaml}`; `tests/test_lite_english_prompts.py`;
  English fixtures in `tests/personal_en.py`
- Modify: `lite/personal/nodes.py` (`build_prompt`, `revise_prompt`,
  `author_node`, `revise_node`, `_rules_block`), `lite/personal/interviewer.py`
  (`build_prompt`, `_SPEAKERS`, `_AGENT_SPEAKERS`, `CAP_NOTE`),
  `lite/personal/brief.py` (`render_brief` headers, `CONTEXT_LABELS`,
  `OTHER_LABEL`, `brief_problems`), `lite/personal/check.py` (`check_node`,
  `_CRITERIA`, `_CHECKS`), `governance/edge_check/prompt.py`
  (`build_prompt`), `governance/edge_check/check.py` (`run_check`),
  `lite/edge_triage.py` (`build_prompt`), `lite/edge_resolve.py`
  (rules directory), `lite/personal/flow.py` (passing `run.language`)

**Interfaces:**
- `contracts_dir(lang: str) -> Path` in `lite/personal/check.py`
  (`v1` / `v1-en`); used by `check.py`, `nodes.py`, `edge_resolve.py`.
- New keyword parameters `lang: str = "ru"`: `nodes.build_prompt`,
  `nodes.revise_prompt`, `nodes.author_node`, `nodes.revise_node`,
  `interviewer.interview`, `interviewer.build_prompt`, `brief.render_brief`,
  `brief.brief_problems`, `check.check_node`, `edge_check.prompt.build_prompt`,
  `edge_check.check.run_check`, `edge_triage.build_prompt`.
- `_CRITERIA` / `_CHECKS` accept `**Criteria:**`|`**Criteria:**` and
  `## Checks`|`## Checks` in both modes.
- English decomposition prompt requests `**Criteria:**` and `## Checks`;
  design prompt — `## Open questions` instead of `## Open questions`.
- Fixtures: `EN_BRIEF_TURN` (interviewer JSON response), `EN_DESIGN`,
  `EN_DECOMPOSITION` — English text with the same grammar as Russian
  fixtures `tests/test_lite_personal_review.py::NODE_TEXT`.

- [ ] **Step 1: Failing tests:**
  - `test_en_prompts_have_no_cyrillic` — for `lang="en"` interviewer,
    design, decomposition, revision, edge-check and triage prompts
    (assembled from English fixtures) — `cyrillic(...) == []`;
  - `test_ru_prompts_unchanged` — for `lang="ru"` result matches call
    without parameter;
  - `test_v1_en_schema_identical` — bytes of `response-schema.json` equal `v1`;
  - `test_v1_en_rules_structure_equal` — both rules have everything except
    text fields (`statement`/`description`/rule text — per actual YAML
    schema) equal to `v1`;
  - `test_en_decomposition_passes_problems` — `decomposition_problems`
    on `EN_DECOMPOSITION` is empty;
  - `test_en_brief_render_no_cyrillic` — `render_brief(..., lang="en")`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** implement; English texts — translation of Russian ones by
  meaning, without new requirements to the agent.
- [ ] **Step 4:** PASS; `uv run pytest tests/test_lite_personal*.py
  tests/test_edge_check*.py tests/test_lite_edge*.py -q` green.
- [ ] **Step 5:** commit `dfl: English prompts and edge-check v1-en (#769)`.

### Task 5: Artifacts — `tasks.md`, PR, manual checks

**Files:**
- Modify: `governance/task_bridge.py` (`_render_header`,
  `render_tasks_dt` and its human-string helpers), `lite/personal/tasks.py`
  (`_DRAFT_SENTENCE`/`_PERSONAL_SENTENCE` by language), `governance/review_remarks.py`
  (`STAGE_LABELS`, `pr_section`), `governance/manual_checks.py`
  (`question`, `OPTIONS`, `issue_title`, `issue_body`, `pr_comment`,
  `summary`), `lite/personal/flow.py` (PR body/title, passing language)
- Test: `tests/test_lite_english_artifacts.py`

**Interfaces:** keyword `lang: str = "ru"` on `render_tasks_dt`,
`_render_header`, `render_personal_tasks`, `pr_section`, `question`,
`issue_title`, `issue_body`, `pr_comment`, `summary`.

- [ ] **Step 1: Failing tests:**
  - `test_tasks_md_en_no_cyrillic` — `render_personal_tasks` from
    `EN_DECOMPOSITION`/`EN_DESIGN` with `language="en"`: `cyrillic == []`;
  - `test_tasks_md_en_parsed` — same text: `run_progress.read_tasks`
    sees all tasks, `run_resume.task_progress` returns `(0, N)`;
  - `test_tasks_md_ru_byte_identical` — Russian output equals call without
    `lang`;
  - `test_pr_section_en`, `test_manual_issue_and_comment_en` — no
    Cyrillic, markers in place and unchanged;
  - `test_personal_pr_body_en` — PR body and title of code/spec
    English run (via `FakeOps` from
    `tests/test_lite_personal_flow.py`) without Cyrillic.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** implement; enterprise calls do not pass `lang`.
- [ ] **Step 4:** PASS; `uv run pytest tests/test_task_bridge*.py
  tests/test_*manual*.py tests/test_lite_personal*.py -q` green.
- [ ] **Step 5:** commit `dfl: English tasks.md, PR and manual checks (#769)`.

### Task 6: Personal path screen — scenarios 1, 2, 3 (pauses), 7

**Files:**
- Modify: `lite/personal/flow.py`, `lite/personal/interviewer.py`
  (messages), `lite/dfl.py` (personal part, `TRACK_*`, `REVIEW_*`,
  `REFUSALS`), `lite/output.py` (`refusal`), `lite/interview_chat.py`
  (`SEND_HINT`, `BROKEN_INPUT*`, `REFUSED_TEXT`, `TOP_UP_HINT`),
  `lite/pending.py`, `lite/review_pause.py`, `lite/owner_review.py`,
  `lite/i18n_en.py`
- Test: `tests/test_lite_english_personal.py`

- [ ] **Step 1: Failing scenario tests** (entry `dfl.main`, fake
  English-language agents from `tests/personal_en.py`; stdout+stderr output
  checked with `cyrillic(out, allowed=<user input and fake texts>) == []`,
  and `i18n.misses() == frozenset()`):
  - `test_s1_new_run_track_interview_brief`;
  - `test_s2_pause_continue_separate_call` — without flag and env;
  - `test_s3_reply_remarks_and_remove_confirm` — `pending`, `reply` with
    remarks, question «Remove …?», answer `remove`;
  - `test_s7_stop_and_refusal` — normal stop (no tty at brief) and
    refusal code 2 (`reply` without question).
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** wrap literals in `t()`, add translations to `EN`.
  Module constants stay as Russian templates, translation at point of use.
- [ ] **Step 4:** PASS; `uv run pytest tests/test_lite_*.py -q` green.
- [ ] **Step 5:** commit `dfl: English personal path screen (#769)`.

### Task 7: Screen — edge-check, code, manual checks (scenarios 3-edge, 4, 5)

**Files:**
- Modify: `lite/edge_resolve.py` (personal part: `resolve_scope`, `_ask*`,
  `_parse`, `_head_lines`, `_option_line`, constants 50–76),
  `lite/manual_ask.py`, `governance/run_resume.py`,
  `governance/run_progress.py` (`UNAVAILABLE`, progress strings),
  `governance/auto_tasks.py` (`notice` texts for personal path, `TUI_HINT`),
  `governance/decomposition_guard.py` (messages in `graph_findings`,
  visible on personal path), `lite/i18n_en.py`
- Test: `tests/test_lite_english_personal.py`

- [ ] **Step 1: Failing scenario tests** (same checks as in Task 6):
  - `test_s3_edge_question_via_reply` — `edge` question, answer
    `disagree: …`;
  - `test_s4_edge_resolution_terminal` — findings in English, answer by number
    and `own: …`;
  - `test_s5_manual_check` — question, answer `passed with caveat: …`, issue/comment
    body (via `FakeOps`) without Cyrillic;
  - `test_code_run_progress_en` — progress and resume banner.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** wrap, translate.
- [ ] **Step 4:** PASS; `uv run pytest tests/test_lite_*.py
  tests/test_run_*.py tests/test_auto_tasks*.py -q` green.
- [ ] **Step 5:** commit `dfl: English edge-check, code and manual checks screen (#769)`.

### Task 8: Full acceptance, documentation

**Files:**
- Modify: `tests/test_lite_english_personal.py`, `README.md` (section
  «`--lang en`» in the personal path part: flag, `DFL_LANG`, run language,
  answer words, what is not translated)

- [ ] **Step 1:** `test_s6_status_mixed` (if Task 2 covered it — reference, not duplicate)
  and `test_all_scenarios_no_misses` — run scenarios 1–7 in sequence with
  `reset_misses()` at start and `misses() == frozenset()` at end.
- [ ] **Step 2:** `uv run ruff format --check . && uv run ruff check .`;
  `uv run pytest -q -p no:cacheprovider` — full set green.
- [ ] **Step 3:** README; commit `docs: dfl --lang en (#769)`.
