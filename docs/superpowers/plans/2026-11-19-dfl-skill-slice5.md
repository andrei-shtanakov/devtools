# dfl: darkfactory skill, install, quick-reference (#766 slice 5) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A colleague without a terminal runs both DarkFactory paths (personal and enterprise) through a conversation in Claude Code Desktop via the `darkfactory` skill, which calls only `dfl` entry points; `install.sh` installs the skill; the quick-reference and live-run checklist are ready; review debt #822 (4 minor) is closed.

**Architecture:** Skill — prose (`SKILL.md` + `reference.md`) on top of the pending/reply protocol from slices 1–4; all rules and limits live in `dfl`, the skill carries only the conversation. A guard test keeps the skill in sync with the code: every question kind from `lite/pending.py` is mentioned, every `dfl` command/flag in the skill text exists in the parser. `lite/install.py` copies the skill directory to `~/.claude/skills/darkfactory` with a marker file; does not touch a foreign directory.

**Tech Stack:** Python 3.12, argparse, pytest, uv.

**Spec:** `docs/superpowers/specs/2026-11-17-dfl-skill-desktop-design.md` (§2, §5.3, §5.4, §5.6, §6 p.5, §7). Owner decisions in conversation 19.11: copy (not symlink), foreign directory — refuse, fix #822 in this slice, live runs — checklist for owner.

## Global Constraints

- Do not modify: `contracts/authority-root/v1/paths.env`, `governance/discovery_contract/*`, `tests/conftest.py`; nothing outside worktree.
- Skill directory: `skills/darkfactory/` with files `SKILL.md` and `reference.md`; frontmatter `name: darkfactory`.
- Install target: `~/.claude/skills/darkfactory`; marker file `.installed-by-darkfactory` inside; directory without marker — refuse installation with a clear reason, nothing overwritten.
- Skill does not mention commands and flags that `dfl` does not have (`dfl status --json` does NOT exist — state: `dfl status`, `dfl pending --json`, `dfl interview --json`).
- Skill prohibitions (spec §2 anti-goals, §5.4) — verbatim in `SKILL.md`: do not write bundle/node/journal files by hand; do not merge or close PRs; do not call `make behaviour-run` or `governance.*`/`lite.*` modules directly; `dfl` refusal — show reason to human, do not bypass.
- Whose words (§5.3): Claude's suggestion is marked as a suggestion; a suggestion accepted by the human is written as `accepted suggestion: <text>`.
- Bilingual: skill responds in the human's language; new user-facing `dfl` strings — via `i18n.t` with entry in `lite/i18n_en.py`.
- Tests: `uv run --frozen --group governance pytest -q -p no:cacheprovider tests/test_lite_*.py`; ruff: `uv run --frozen --group selfcheck ruff check .` and `ruff format --check .`. Full suite run by controller.
- Install tests never write to the real `~` — every `install.main` call in tests passes `skills_dir`.

## Review Focus

1. Repeated `install.sh` over its own previous copy of the skill — replaces entirely (a file removed from the source does not remain), does not refuse.
2. A foreign skill is in `~/.claude/skills/darkfactory` (no marker) — refuse BEFORE cloning components, text names the path and what to do.
3. Skill references a flag that the subcommand does not have (typo `--items` on `reply`) — guard fails with command name and flag.
4. A new question kind added to `lite/pending.py` but not in `reference.md` — guard fails.
5. `dfl brief` with problems (code 1) does not write a failure record and does not print "report to developers"; real `dfl brief` failure (no file, code 2) writes as before.

---

### Task 1: Debt #822 — four minor review #821 remarks

**Files:**
- Modify: `lite/personal/remote_interview.py` (`status`, `_post_need_brief`), `lite/dfl.py` (`main`, help `--accept-uncovered`, `dfl interview` output ~3141), `lite/i18n_en.py`, `README.md` (~471–487), `docs/darkfactory-for-colleagues.md` (`--accept-uncovered` paragraph, if any)
- Test: `tests/test_lite_personal_remote_interview.py`, `tests/test_lite_dfl_personal_remote.py`

**Interfaces:**
- Produces: `dfl interview --json` for personal run WITHOUT `uncovered` key; `lite.dfl.EXPECTED_EXITS: frozenset[tuple[str, int]] = frozenset({("brief", 1)})`.

- [ ] **Step 1: Tests (failing)**
  - `test_status_has_no_uncovered` — `remote_interview.status(...)` does not contain key `"uncovered"`; remove old test that wrote `_bare()` to draft for `uncovered`.
  - `test_need_brief_text_uses_run_language` — run `lang="en"`, `with i18n.language("ru")`: submit brief with problem → question text in `pending.json` is English and matches the text from the same call under `i18n.language("en")` (ids are the same).
  - `test_brief_problems_not_recorded_as_failure` — `dfl brief` with problematic brief via `main`: code 1, `failure_log` not written (file `last.json` absent / unchanged), no `REPORT_HINT` line in stderr.
  - `test_brief_missing_file_still_recorded` — `dfl brief --file <no file>`: code ≠ 0 and ≠ 1-protocol, failure record present (as before).
  - `test_accept_uncovered_help_names_full_scope` — help of subcommand `brief` contains "all remarks" (see Step 3).
- [ ] **Step 2: Run — FAIL**
- [ ] **Step 3: Implementation**
  - `status`: remove `uncovered` and `_covered` if no longer needed; in `dfl.py` remove the loop printing "function without criterion: {fid}" and the entry in `i18n_en.py`; in README remove the promise "and functions without criterion".
  - `_post_need_brief`: build `text` inside `with i18n.language(lang):` (like `_confirm_text`).
  - `main`: `if code != 0 and (args.command, code) not in EXPECTED_EXITS:` before `record`/`_failure_hint`.
  - help: `"accept brief as-is: functions without criterion and all check remarks will go to 'Clarify'"`; same wording — README and quick-reference.
- [ ] **Step 4: Lite tests and ruff — PASS**
- [ ] **Step 5: Commit** `dfl: review #821 debt — uncovered, code 1 brief, question language, help (#822)`

### Task 2: Skill `skills/darkfactory/` and guard test

**Files:**
- Create: `skills/darkfactory/SKILL.md`, `skills/darkfactory/reference.md`
- Create: `tests/test_lite_dfl_skill.py`

**Interfaces:**
- Consumes: parser `lite.dfl._parser()`; kind constants in `lite/pending.py` (all string `UPPER = "kebab"` at module level, including `REVIEW`, `MANUAL`, `REMARKS_CONFIRM`, `EDGE`, `INTERVIEW_QUESTION`, `INTERVIEW_TOPUP`, `INTERVIEW_REPAIR`, `INTERVIEW_PERSONAL`, `BRIEF_CONFIRM`).
- Produces: `SKILL_DIR = Path("skills/darkfactory")` (used by Task 3).

Content source: spec §5.3, §5.4, §5.6; quick-reference `docs/darkfactory-for-colleagues.md` sections on `dfl pending`/`reply`/`answer`/`note`/`brief`; exact answer words — check functions in `lite/pending.py` (`check`, `_check_*`) and `dfl <cmd> --help`. Do not invent words that `pending.check` will not accept.

- [ ] **Step 1: Guard tests (failing)** in `tests/test_lite_dfl_skill.py`:
  - `test_skill_frontmatter` — `SKILL.md` starts with `---`, contains `name: darkfactory` and non-empty `description:`.
  - `test_every_pending_kind_documented` — for every string kind constant from `lite/pending.py` (collect: values from `pending.INTERVIEW_KINDS` ∪ {`REVIEW`, `MANUAL`, `REMARKS_CONFIRM`, `EDGE`, `INTERVIEW_PERSONAL`, `BRIEF_CONFIRM`}) `` `<kind>` `` appears in `reference.md`.
  - `test_skill_commands_exist` — every occurrence of `` `dfl <sub>[ …]` `` in both files (regex on code in backticks and in ``` blocks): `<sub>` — a parser subcommand, every `--flag` on the same command line — an option of that subcommand (or global). Failure message: `dfl <sub>: flag <flag> not found`.
  - `test_skill_has_prohibitions` — `SKILL.md` contains substrings `do not merge`, `make behaviour-run`, `accepted suggestion:`.
- [ ] **Step 2: FAIL**
- [ ] **Step 3: Write skill.**
  - `SKILL.md` (≤ ~200 lines): frontmatter (`description` in Russian and English: when to invoke — "new topic for DarkFactory", "continue dfl run", "what is dfl waiting for", "DarkFactory"); readiness check (`dfl` in PATH, directory — target repo; otherwise — suggest `install.sh`); cycle: `dfl status` → new topic: explain two paths and ask type (`dfl run --subject '<topic>' --track personal|enterprise`) → `dfl run` → `dfl pending --json` → conversation → response with command from `reference.md` → `dfl run`; PR for merge — link to human, wait for "merged", then `dfl run`; implementation start — warn it takes time, `dfl run` in background, "how's it going" — `dfl status -v`; conversation behavior (hint/options marked as suggestion, "why this question", answers on topic from quick-reference, "what was answered" — `dfl interview --json` / journal); whose words (§5.3); personal interview: `dfl note` after each exchange, brief JSON by `prompt` from `pending --json`, `dfl brief`, on code 1 — edit and submit again, `--accept-uncovered` only with human consent; prohibitions (Global Constraints).
  - `reference.md`: table "kind → what it asks → how to reply (command and allowed words)" for all kinds; `dfl pending --json` fields that skill reads (`kind`, `id`, `text`, `data.prompt` etc. — by actual code); exit codes for `dfl reply`/`answer`/`brief`/`note`; link to quick-reference.
- [ ] **Step 4: PASS + ruff**
- [ ] **Step 5: Commit** `dfl: darkfactory skill for Claude Code Desktop and guard test (#766 slice 5)`

### Task 3: `install.sh` installs the skill

**Files:**
- Modify: `lite/install.py`
- Test: `tests/test_lite_install.py` (all existing `install.main` calls — add `skills_dir=tmp_path/…`)

**Interfaces:**
- Consumes: `skills/darkfactory/` from Task 2.
- Produces: `SKILL_SOURCE = HERE.parent / "skills" / "darkfactory"`, `SKILL_MARKER = ".installed-by-darkfactory"`; `check_skill_target(dest: Path) -> None` (InstallError, if `dest` exists and has no marker); `write_skill(skills_dir: Path, source: Path = SKILL_SOURCE) -> Path` (deletes previous `dest` entirely, copies `source`, writes marker, returns `dest`); `main(..., skills_dir: Path | None = None)`, default `Path.home() / ".claude" / "skills"`.

- [ ] **Step 1: Tests (FAIL)**
  - `test_write_skill_fresh` — copy matches source, marker present.
  - `test_write_skill_replaces_own_copy` — previous copy has extra file `old.md` + marker → after `write_skill` `old.md` is gone.
  - `test_foreign_skill_dir_refused_before_clone` — `skills_dir/darkfactory/SKILL.md` without marker → `main` code 1, stderr contains path and "not installed by install.sh", `Recorder` saw no `git clone`.
  - `test_main_full_flow` extend: prints `Skill: <path>`, skill directory created in `skills_dir`.
- [ ] **Step 2: FAIL**
- [ ] **Step 3: Implementation** — `check_skill_target` at start of `_install` (before `check_components`), `write_skill` after wrapper, print `Skill: {dest}`. Refusal text: `"{dest} already exists and was not installed by install.sh — rename or remove it and retry"` (via normal `InstallError`).
- [ ] **Step 4: PASS + ruff**
- [ ] **Step 5: Commit** `install: install darkfactory skill to ~/.claude/skills (#766 slice 5)`

### Task 4: Quick-reference, README, live-run checklist

**Files:**
- Modify: `docs/darkfactory-for-colleagues.md` (new section "Via Claude Code Desktop"), `README.md` (skill line in install/dfl section)
- Create: `docs/evidence/2026-11-19-dfl-skill-live-run.md`

- [ ] **Step 1:** Quick-reference section: what the skill does, how to install (`install.sh`, restart Desktop), how to start ("new topic for DarkFactory: …"), what the skill does not do (merge — human on GitHub via link; does not drive long implementation — `dfl status -v`), terminal path unchanged.
- [ ] **Step 2:** Checklist (status "awaiting owner run"): step 0 — Desktop sees skill from `~/.claude/skills` (how to check, what to record); run A — personal path in Desktop to merged spec-PR; run B — enterprise in Desktop to approved W5; run C — terminal regression `dfl run` (personal, short topic). For each — what to record: Claude Code version, devtools commit, run_id, where manual help was needed, cost, output. Separately: anti-goal check (skill did not write files by hand, did not merge).
- [ ] **Step 3:** `pytest tests/test_lite_dfl_skill.py` (command guard does not catch quick-reference — verify manually that all `dfl …` in new section exist) + ruff.
- [ ] **Step 4: Commit** `docs: Claude Code Desktop quick-reference and live-run checklist (#766 slice 5)`
