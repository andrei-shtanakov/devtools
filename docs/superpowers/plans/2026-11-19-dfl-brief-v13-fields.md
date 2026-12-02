# dfl: brief contract v1.3 fields — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Customer interview via `dfl` (terminal and without terminal) produces a brief passing GC-18…GC-21 of contract v1.3, without manual editing.

**Architecture:** Answer layout (`lite/structure.py`) for the customer frame emits `category` on NFR, `owns` on P/Q, and `translations` rows; pure v1.3 rules (findings parsing, dictionaries, category hypothesis, strings from `Preference`, confirmation/deadline answer parsing, owner records) — new module `lite/brief_v13.py`; terminal repair (`lite/gate_repair.py`) and the without-terminal path (`lite/interview_remote.py`, `lite/pending.py`, `lite/dfl.py`) call it in the same order.

**Tech Stack:** Python 3.12, PyYAML, pytest, ruff (88), uv.

**Spec:** `docs/superpowers/specs/2026-11-19-dfl-brief-v13-fields-design.md`

## Global Constraints

- New fields and questions — only for frame `customer` (`view.frame == "customer"`); for `engineer` prompt `build_prompt` is byte-identical to before, repair is unchanged.
- Dictionaries — from vendored `governance/discovery_contract/gate_check.py`, not by copying: `REQUIRED_CATEGORIES`, `TRANSLATION_CATEGORIES`, `NUMERIC_CATEGORIES`, `OWNER_DOMAINS`, `CONSTRAINT_PREFIXES` (if a name is absent — cannot export: vendored file is not edited; then a constant in `brief_v13` with an equality-to-set test against `gate_check`).
- Columns of a translation table row in discovery payload: `words, category, constraint, assumption, confirmer, due`; agent/skill writes only the first four; `confirmer`/`due` — only from human answer (decision A); cells contain no `|`, `\n`, `\r`.
- `category` values for NFR — lowercase Latin words `^[a-z]+$`; `owns` — subset of `process, data, quality, operations`. In the discovery record fields `category`/`owns` are lists.
- Deadline date: answer `YYYY-MM-DD` or `DD.MM.YYYY` → record `YYYY-MM-DD`; date before today or no date — re-ask (without terminal — refuse reply).
- Repair order: GC-08, GC-13, GC-05 (as is), then: NFR category → `perf` → `cost` → owners (`process, data, quality, operations`) → table (rows from `Preference` without asking, then question for missing required category) → one question about confirmer and deadline.
- New strings — in Russian, without `i18n.t` (enterprise is Russian-only); no new dependencies.
- Do not modify: authority-root paths (`contracts/authority-root/v1/paths.env`), `governance/discovery_contract/*` (vendored), `tests/conftest.py`.
- Existing tests are not modified except those explicitly named in a task.

## Review Focus

1. Human answers the owner question with "nobody"/"unknown"/"not decided yet" — open `Q` with `owns`, not `P` with body "nobody"; "I don't know" — as everywhere in `dfl`, a skip (`interview_chat.SKIP_WORDS`).
2. Deadline answer "by end of month", "01.12" (without year), past date — re-ask, not writing garbage to `due`.
3. Repeated `dfl run` after partial repair does not duplicate table rows and owner records (idempotency by `words`+`constraint` and by domain).
4. Customer words with `|` or newline in `Preference` — table row without them (discovery will reject the whole answer).
5. Skill without terminal sends `translations` with `ref` of a new entry — `ref` is replaced by id, as in `traces`.

---

### Task 1: Layout — `category`, `owns`, `translations` (customer)

**Files:**
- Modify: `lite/structure.py` (`build_prompt`, `parse_items`/`_parse_item`, `form_errors`, `to_payload`, `payload_from_items`, `_ENTRY_FIELDS`, `merge_entry`, `entry_as_item`)
- Test: `tests/test_lite_structure.py`

**Interfaces:**
- Produces:
  - `parse_items(raw) -> tuple[list[dict], str | None]` — signature unchanged; an entry may carry `category: list[str]` (NFR), `owns: list[str]` (P, Q); agent sends them as a comma-separated string or list — normalized to list.
  - `parse_translations(raw: str) -> list[dict[str, Any]]` — `translations` rows from the same JSON (key absent — `[]`); `FormError` on form violation.
  - `translation_errors(rows, items, view) -> list[str]` — category dictionary, `constraint` (list) — ids of recorded `FR/NFR/CON/OUT` or `ref` of a new entry of this answer with that prefix, non-empty `words`, no `|`/`\n` in cells, no keys `confirmer`/`due`.
  - `to_payload(text, items, view, rows: list[dict] | None = None) -> str` — YAML with `translations` (ref → id, keys strictly `words, category, constraint, assumption`), if `rows`.
  - `payload_from_items(text, raw, view) -> str` — includes `translations` from `raw`.
  - `structure_answer` — agent rows go into `to_payload`; agent retry also on row errors.
  - `V13_FRAME = "customer"`.

- [ ] **Step 1: Tests (failing)** in `tests/test_lite_structure.py`:
  - `test_engineer_prompt_unchanged` — `build_prompt` for engineer view equals snapshot taken before the edit (snapshot — string in test, obtained by running on `origin/master`).
  - `test_customer_prompt_mentions_v13_fields` — customer prompt contains `"category"`, `"owns"`, `"translations"`, all `REQUIRED_CATEGORIES`, and no `"confirmer"`.
  - `test_nfr_category_normalized` — `"category": "perf, cost"` → `["perf", "cost"]`; `"Perf"` → `FormError` reason in `form_errors` (not `^[a-z]+$`).
  - `test_owns_only_p_and_q` — `owns` on FR is dropped; `owns: ["finance"]` on P → form error.
  - `test_translations_ref_replaced_by_id` — row with `constraint: ["new-1"]` and new `FR` with `ref: "new-1"` → in YAML `constraint: ["FR-0N"]` (next number).
  - `test_translation_pipe_in_words_is_form_error`, `test_translation_unknown_category_is_form_error`, `test_translation_confirmer_from_agent_is_form_error`, `test_translation_constraint_to_g_is_form_error`.
  - `test_payload_from_items_carries_translations` — JSON `{"text","items","translations"}` → YAML with `translations`.
  - `test_engineer_translations_refused` — for engineer, `translations` in agent answer → form error (discovery will reject).
- [ ] **Step 2:** `uv run --frozen --group governance pytest -q tests/test_lite_structure.py` — new tests fail.
- [ ] **Step 3: Implementation.** v1.3 rules block added to prompt as a separate string insertion only when `view.frame == V13_FRAME` (engineer — same string without insertion); in JSON example schema — `"category"`, `"owns"` and `"translations"` only in the customer variant. In `_ENTRY_FIELDS` — `("category", "category")`, `("owns", "owns")` (discovery record names — lowercase). Dictionaries — from `gate_check` (Global Constraints).
- [ ] **Step 4:** same pytest + `tests/test_lite_interview_chat.py tests/test_lite_dfl_answer_items.py tests/test_lite_gate_repair.py` — green; `uv run --frozen ruff check lite tests && uv run --frozen ruff format --check lite tests`.
- [ ] **Step 5: Commit** `dfl: customer layout emits category, owns and translation table rows (#813)`.

### Task 2: `lite/brief_v13.py` — v1.3 rules without I/O

**Files:**
- Create: `lite/brief_v13.py`
- Modify: `lite/gate_repair.py` (`appended` — merge `translations`)
- Test: `tests/test_lite_brief_v13.py`, `tests/test_lite_gate_repair.py` (new test `appended`)

**Interfaces:**
- Consumes: Task 1 (`to_payload(..., rows)`, record fields `category`/`owns`).
- Produces (all pure):
  - `@dataclass(frozen=True) class Gaps: no_category: list[str]; numeric: list[str]; owners: list[str]; table_empty: bool; table_categories: list[str]; unconfirmed: bool` and `gaps(findings: list[str]) -> Gaps` — parse GC-18…GC-21 findings strings (formats — `gate_check.check_translation_table/check_numeric_targets/check_owners`; `numeric` in order `perf, cost`; `owners` in order `OWNER_DOMAINS`; `unconfirmed` — findings "no confirmer" or "no deadline" present).
  - `DOMAIN_LABELS = {"process": "process", "data": "data", "quality": "quality", "operations": "operations"}`; `NUMERIC_QUESTIONS = {"perf": "Are there performance and load expectations?", "cost": "Are there cost and budget expectations?"}`.
  - `category_hypothesis(body: str) -> list[str]` — keyword stems dictionary (`perf`: speed, fast, second, latency, expect, volume, load; `cost`: cost, budget, price, expense, money; `security`: access, password, encrypt, leak; `compliance`: regulation, law, audit, comply; `safety`: harm, danger; `availability`: availability, downtime, failure) → categories in this order; none — `[]`.
  - `parse_categories(text: str, hypothesis: list[str]) -> list[str] | None` — agreement (`gate_repair._agrees`) → `hypothesis`; otherwise words (Russian stems as above or Latin codes) → categories; nothing recognized — `None`.
  - `UNKNOWN_WORDS = frozenset({"unknown", "nobody", "no", "not assigned", "not assigned (f)", "not yet", "not decided yet", "not decided"})` — unknowing (comparison after `strip().casefold()` and removing trailing punctuation); "don't know" does NOT go here: it is a skip (`interview_chat.SKIP_WORDS`).
  - `is_unknown(text: str) -> bool`.
  - `owner_entries(domain: str, text: str, view) -> list[dict]` — `is_unknown(text)` → `[{"id": next Q, "body": f"Who is the owner: {label}?", "owns": [domain], "owner_role": "analyst", "blocking": False}]`; otherwise `[{"id": next P, "body": f"{text} — owner ({label})", "owns": [domain]}]`. If session already has P/open Q with this `owns` — `[]`.
  - `derived_rows(view) -> list[tuple[str, dict]]` — `(holder, row)` for records with `Preference`: FR→`do`, OUT→`don't do`, NFR with perf/cost→`cost`, NFR/CON with compliance→`prove`, others skipped; `words` — `Preference` without `|`/`\n` (replace with space), `constraint=[eid]`, `assumption` — `Acceptance` or `Target`; rows already in holder's answer (same `words`+`constraint`) are skipped.
  - `parse_confirmation(text: str, today: date) -> tuple[str, str] | str` — `(confirmer, "YYYY-MM-DD")` or refusal reason ("date required: YYYY-MM-DD or DD.MM.YYYY", "date has already passed"); confirmer — text without date and separators, empty — reason "who is confirming?".
  - `confirmed_rows(rows: list[dict], confirmer: str, due: str) -> list[dict]` — rows with `assumption` without `confirmer`/`due` get them appended.
  - `gate_repair.appended(held, payload)` — merges `translations`: holder rows, then new ones; a row with the same (`words`, `tuple(constraint)`) is replaced by the new one.
- [ ] **Step 1: Tests (failing)** `tests/test_lite_brief_v13.py`: `test_gaps_parses_live_findings` (input — 11 findings lines from a live run from `devtools#813`: GC-18 "no section", GC-20 "Category: cost/perf", "NFR-01…04 no **Category**", GC-21 four domains → `table_empty`, `numeric == ["perf","cost"]`, `no_category == ["NFR-01",…,"NFR-04"]`, `owners` — four in order); `test_category_hypothesis_examples` ("Export 500 words in 2 seconds" → `["perf"]`, "No more than 300 ₽ per month" → `["cost"]`, "Beautiful interface" → `[]`); `test_parse_categories_agree_and_words`; `test_owner_unknown_is_open_q` (params: "unknown", "nobody", "Not decided yet."); `test_dont_know_is_not_unknown` ("don't know" → `is_unknown` false); `test_owner_named_is_p`; `test_owner_already_present_no_entries`; `test_derived_rows_maps_prefixes_and_skips_existing`; `test_derived_rows_strip_pipe_and_newline`; `test_parse_confirmation` (`"product owner, 2026-12-01"` → `("product owner", "2026-12-01")`; `"Ivan, 01.12.2026"` → `("Ivan", "2026-12-01")`; `"by end of month"` → reason; past date → reason); `test_confirmed_rows_only_assumptions`; `test_vocab_matches_gate_check`. In `tests/test_lite_gate_repair.py` — `test_appended_merges_translations_by_words_and_constraint`.
- [ ] **Step 2:** pytest these files — fail.
- [ ] **Step 3:** implementation per Interfaces.
- [ ] **Step 4:** pytest green, ruff clean.
- [ ] **Step 5: Commit** `dfl: v1.3 contract rules — findings parsing, hypotheses, table rows (#813)`.

### Task 3: Terminal repair for GC-18…GC-21

**Files:**
- Modify: `lite/gate_repair.py` (`repair` + new `_fill_categories`, `_fill_numeric`, `_fill_owners`, `_fill_table`, `_fill_confirmation`)
- Test: `tests/test_lite_gate_repair.py`

**Interfaces:**
- Consumes: Task 2 (`gaps`, `category_hypothesis`, `parse_categories`, `owner_entries`, `derived_rows`, `parse_confirmation`, `confirmed_rows`, `appended`), Task 1 (`structure_answer`, `to_payload`).
- Produces: `repair(...)` — signature unchanged; after GC-05 — steps in Global Constraints order, only if `load(session).frame == "customer"`. Each step re-reads `view = load(session)` before editing. Holders: NFR — last answered question of topic `nfr` (otherwise last answered); P/Q — topic `personas`; rows — holder of the first id in `constraint`. Answer for `perf`/`cost` and for the table category question is laid out by `structure_answer` with `Question(<holder>, "nfr"|<topic by category>, <question>)`, `may_ask=False`; answer `brief_v13.is_unknown` for `perf`/`cost` via reply — NFR `{"category": [kind], "Target": "value from Q-NN"}` + new `Q` `owner_role: analyst`. Not repaired — goes into the common `GATE_LEFT` count.
- [ ] **Step 1: Tests (failing)** — fakes `ask` (answer queue), `agent` (fixed JSON), `resend` (call recording), `load` (changing `SessionView`): `test_category_confirmed_by_yes` (hypothesis from `category_hypothesis` in question; "yes" → resend with `category`); `test_category_named_in_words`; `test_numeric_unknown_creates_nfr_and_q`; `test_numeric_answer_structured_into_nfr`; `test_owner_named_and_unknown` (two domains); `test_table_rows_derived_without_question` (no `ask` for rows from `Preference`); `test_table_missing_category_asks`; `test_confirmation_one_question_for_all_rows` (one `ask` reply → `confirmer`/`due` in all rows with assumption); `test_confirmation_bad_date_reasks_then_skip`; `test_engineer_frame_no_v13_steps`; `test_skip_counts_in_gate_left`.
- [ ] **Step 2:** pytest `tests/test_lite_gate_repair.py` — new tests fail.
- [ ] **Step 3:** implementation; question texts: category — `"{body}": category — {hypothesis}? ("yes" — so; otherwise: speed, cost, security, access, regulation…; "skip")` (without hypothesis — question without "yes"); owner — `Who is responsible for {label}? (name or role; "unknown" — will record as open question; "skip")`; `perf`/`cost` — `NUMERIC_QUESTIONS[kind]` + ` ("unknown" — will create research question; "skip")`; table — `What did the customer say about what the system should "{category}"? ("skip" — keep)`; confirmation — `Who will confirm our assumptions and by what date? (e.g.: "product owner, 2026-12-01"; "skip")`, preamble — list of assumptions by rows.
- [ ] **Step 4:** pytest `tests/test_lite_gate_repair.py tests/test_lite_interview_chat.py` green, ruff.
- [ ] **Step 5: Commit** `dfl: terminal repair for GC-18…GC-21 (#813)`.

### Task 4: Without terminal — `interview-repair` v1.3 questions

**Files:**
- Modify: `lite/interview_remote.py` (`_repairs`, `apply_reply`), `lite/pending.py` (`_check_interview`), `lite/dfl.py` (`_remote_pass`, `_send_items`, `_resend_parts`, `_apply_items`)
- Test: `tests/test_lite_interview_remote.py`, `tests/test_lite_dfl_interview_remote.py`, `tests/test_lite_dfl_answer_items.py`, `tests/test_lite_pending_interview.py`

**Interfaces:**
- Consumes: Task 2 entirely; Task 3 — question texts (constants in `gate_repair`, reuse, do not copy).
- Produces:
  - `interview-repair` keys (after GC-05, Global Constraints order): `category:<NFR-NN>`, `nfr:perf`, `nfr:cost`, `owner:<domain>`, `table:<category>`, `assumptions`; `data` carries `hypothesis` (category), `rows` (assumptions for `assumptions`), `holder`, `prompt` (for `nfr:*`, `table:*` — `build_prompt` with question goal).
  - `pending._check_interview`: keys with prefix `category:`, `owner:` and key `assumptions` accept any non-empty text (like `verdict:`).
  - `apply_reply`: `category:*` — `parse_categories` (None → `ValueError` with dictionary hint); `owner:*` — `owner_entries`; `assumptions` — `parse_confirmation(text, date.today())` (reason → `ValueError`), then `confirmed_rows` by holders; `nfr:*`/`table:*` + not skip → `ValueError(NOT_CONTENT)`; `is_unknown` for `nfr:*` via reply — record NFR+Q as in terminal; `_check_interview` for `nfr:*` allows skip and `is_unknown`, other text — refuse "substantive answer — via dfl answer --items".
  - `_remote_pass`: before `next_question` — if `gaps(...).table_empty or table_categories` and marker `table:auto` absent — forward `derived_rows` to holders, mark `table:auto` `done`, re-read status (one loop iteration).
  - `_send_items`: `nfr:*`, `table:*` — like add-on: records and rows from `payload_from_items` are appended to holder `data.holder`.
  - `_resend_parts(state, parts: list[tuple[str, str, list[dict], list[dict]]], view)` — fourth element — `translations` rows (for previous callers `[]`).
- [ ] **Step 1: Tests (failing):** `tests/test_lite_interview_remote.py` — `test_v13_keys_order` (live run findings → first key `category:NFR-01`; with all categories marked `done` — `nfr:perf`, then `nfr:cost`, `owner:process`…, `table:…`, `assumptions`); `test_v13_skipped_for_engineer`. `tests/test_lite_pending_interview.py` — `test_owner_and_assumptions_accept_text`, `test_nfr_key_refuses_text_accepts_unknown`. `tests/test_lite_dfl_interview_remote.py` — `test_owner_reply_writes_p_with_owns`, `test_owner_unknown_reply_writes_open_q`, `test_assumptions_reply_bad_date_refused_question_kept`, `test_table_auto_rows_sent_once` (second `dfl run` does not resend), `test_category_reply_unknown_word_refused`. `tests/test_lite_dfl_answer_items.py` — `test_nfr_perf_items_appended_with_translations`.
- [ ] **Step 2:** pytest these files — fail.
- [ ] **Step 3:** implementation.
- [ ] **Step 4:** pytest `tests/test_lite_*.py` green, ruff.
- [ ] **Step 5: Commit** `dfl: without-terminal repair for GC-18…GC-21 (#813)`.

### Task 5: End-to-end test, documentation, incidentals

**Files:**
- Test: `tests/test_lite_dfl_interview_remote.py` (end-to-end), `tests/test_governance_spec_loop.py`
- Modify: `governance/spec_loop.py` (`recover_wave_run_from_github` — slug lazily), `README.md` (section "`dfl pending` and `dfl reply`"), `docs/darkfactory-for-colleagues.md` (section "Without terminal"), `TODO.md`

**Interfaces:**
- Consumes: Tasks 1–4.
- [ ] **Step 1: Tests (failing):** `test_customer_v13_repair_end_to_end_without_terminal` — modeled on `test_enterprise_interview_end_to_end_without_terminal`: fake session whose findings are recalculated from its records and rows (`category`/`owns`/`translations`, by `brief_v13.gaps` rules in reverse — fake emits findings strings in `gate_check` format), pass: `category:*` → `reply`, `nfr:perf` → `answer --items`, `nfr:cost` → `reply "unknown"`, `owner:*` ×4 → `reply`, auto-rows, `table:*` → `answer --items`, `assumptions` → `reply`; result — no GC-18…GC-21 findings, fake agent was not called. `test_recover_with_ws_id_skips_slug` — `recover_wave_run_from_github(subject="", requested_ws_id="x-20260907", …)` does not raise `SpecLoopError` from slug.
- [ ] **Step 2:** fail.
- [ ] **Step 3:** implementation; README and quick-reference — one line per new question (`category`/`owner`/`assumptions` — `dfl reply` with text; `nfr`/`table` — `dfl answer --items`); `TODO.md` — in dfl section line `- [ ] short set of customer-frame questions for a feature (devtools#816) @blocked_by:todo://discovery/customer-frame-short-set`.
- [ ] **Step 4:** full `uv run --frozen --group governance pytest -q -p no:cacheprovider` green; ruff.
- [ ] **Step 5: Commit** `dfl: end-to-end v1.3 repair test, documentation, waiting for discovery#86 (#813)`.
