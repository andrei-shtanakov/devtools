# `dfl` conversation interview — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A colleague completes the DarkFactory interview by typing text in the terminal; the agent lays out the answer into entries, the script validates and sends to `discovery`; there is state viewing and corrections by text.

**Architecture:** `lite/interview_probe.py` runs under the `discovery` interpreter and returns session state JSON; `lite/interview_state.py` calls it. `lite/structure.py` — a hybrid: agent (`claude -p`) → JSON → script (validation, id, YAML). `lite/interview_chat.py` — a question → answer → clarification → send loop. `lite/dfl.py` gets the loop in `run`/`answer`, and the commands `interview` and `correct`; the runner on the `dfl` path is silent about `discovery answer`.

**Tech Stack:** Python 3.12 stdlib, PyYAML (`pyyaml>=6.0.3` already in devtools dependencies), `discovery` at pin `c7961b9`, `claude` CLI, pytest.

**Spec:** `docs/superpowers/specs/2026-11-12-dfl-interview-chat-design.md`

## Global Constraints

- Only test mode (`dfl` already refuses in strict); agent call — in `lite/`, not in `governance/`, not via `author_launch`.
- Agent: `claude -p` with `--safe-mode`, model `df_config.load().author_model`; `author_harness != "claude"` → refuse "conversation interview requires harness.author = claude — use dfl answer --file".
- Agent clarifications — no more than 2 per question; agent retry on form error/`discovery` refusal — 1.
- id: the next prefix number after **all ever declared** in the journal; `Q`/`X` are not created by the agent.
- Required fields (gate_check): `FR` — `traces` on existing `G`/`J`, `Priority` ∈ {Must, Should, Could, Won't}, `Acceptance`; `NFR` — `Acceptance` or `Target`; `M` — `traces` on `G`.
- Answer is sent with `--question <id>`; `--supersede` — only for `dfl correct`.
- Without tty — previous behavior; `dfl answer --file` unchanged; `--question`/`--supersede` only with `--file`.
- User does not see YAML, JSON, or tracebacks.
- `discovery` is not modified; its code is read by its environment's interpreter (`uv run --frozen --project <discovery> python -I <script>`).

## Review Focus

1. Agent appended a fact not in the answer (e.g. an acceptance criterion) — the prompt prohibits this, and an empty field leads to a clarification, not invention — test in Task 2.
2. Answer on the "goals" question without a single `G` — clarification, not sending an uncovering answer — test in Task 2.
3. Break after sending and before the next question — continuation does not duplicate the answer (takes the next question from `discovery status`) — test in Task 4.
4. Correcting an entry whose holder is an answer with other entries: the other entries are preserved — test in Task 5.
5. Non-ASCII input, empty answer, "skip" on the first question — test in Task 4.

---

### Task 1: Session state from `discovery`

**Files:**
- Create: `lite/interview_probe.py`, `lite/interview_state.py`
- Test: `tests/test_lite_interview_state.py`

**Interfaces:**
- Produces:
  - `lite/interview_probe.py` — script: `python -I interview_probe.py <session_id>`; imports `discovery.cli.sessions_root`, `discovery.journal.Journal`, `discovery.render.effective_entries/entry_holders/readiness`, `discovery.contract.gate_check.FRAMES`; prints JSON `{"frame", "required": {key: prefix|null}, "optional": {...}, "entries": [{"id","body","fields"}], "declared": [id…all declarations], "holders": {id: question_id}, "answers": {question_id: payload-dict of last answer}, "answered_keys": [...], "readiness": verdict, "findings": [...]}`; frame — from session `header.json`.
  - `@dataclass(frozen=True) class SessionView` with the same fields (`required: dict[str, str | None]`, `entries: list[Entry]`, `Entry(id, body, fields)`), methods `prefixes() -> dict[str, str]` (prefix → coverage_key), `covered() -> set[str]`, `next_id(prefix) -> str`.
  - `load_session(session_id: str, run: Runner = subprocess.run) -> SessionView`; failure — `InterviewStateError` with reason.

- [ ] **Step 1: Write the failing tests**

```python
def test_load_session_parses_probe_json(fake_runner): ...   # fake stdout -> SessionView
def test_next_id_after_all_declared(): ...   # declared [FR-01, FR-03] (FR-03 replaced) -> "FR-04"
def test_covered_by_prefix_and_answered_keys(): ...
def test_probe_failure_raises_with_reason(fake_runner): ...
@pytest.mark.skipif(not LIVE_DISCOVERY, reason="no .venv discovery")
def test_probe_reads_real_session(tmp_path): ...   # discovery start + answer with real CLI (DISCOVERY_HOME=tmp) -> entries/holders
```

- [ ] **Step 2: Run** `uv run pytest tests/test_lite_interview_state.py -q` — FAIL.
- [ ] **Step 3: Implement** both modules (`LIVE_DISCOVERY` — `df_config.workspace_dir("discovery")/.venv` exists; discovery path — `df_config.workspace_dir("discovery")`, like `_discovery_answer`).
- [ ] **Step 4: Run** — PASS (live — on this machine).
- [ ] **Step 5: Commit** `feat(dfl): session state from discovery (probe)`.

### Task 2: Answer layout (`lite/structure.py`)

**Files:**
- Create: `lite/structure.py`
- Test: `tests/test_lite_structure.py`

**Interfaces:**
- Consumes: Task 1 `SessionView`.
- Produces:
  - `@dataclass(frozen=True) class Question: id: str; coverage_key: str; text: str`
  - `Agent = Callable[[str], str]` (prompt → raw stdout); `claude_agent(model: str) -> Agent` (argv `["claude", "-p", "--safe-mode", "--model", model, "--output-format", "text"]` + tool-disable flag accepted by installed `claude` — check `claude --help`; prompt in stdin; timeout 300 s).
  - `Ready(payload: str)`, `Ask(question: str)`, `Failed(message: str)`; `structure_answer(q: Question, text: str, view: SessionView, agent: Agent, *, may_ask: bool) -> Ready | Ask | Failed`.
  - `build_prompt(q, text, view) -> str`; `parse_items(raw: str) -> list[dict]` (+ `ask`); `validate(items, q, view) -> list[str]` (violations); `to_payload(text: str, items, view) -> str` (YAML: `text`, `entries` with assigned ids).
- Behavior: agent JSON `{"items": [{"prefix","body","traces","priority","acceptance","target"}], "ask": str|null}`. Broken JSON or form violation → one agent retry with the error text, then `Failed("failed to parse response — please rephrase")`. Missing entry of the required prefix (if prefix is not `None`) or empty required field → `Ask` (if `may_ask`), otherwise `Ready` with what is there. `ask` from agent → `Ask`. `traces` on nonexistent id → agent retry. Empty `items` for a topic without prefix → `Ready` with just `text`.

- [ ] **Step 1: Write the failing tests** (fake agent — list of responses)

```python
def test_goal_answer_becomes_g_entry_with_next_id(): ...
def test_items_of_other_prefixes_allowed(): ...           # goals answer also gives FR
def test_missing_required_prefix_asks(): ...              # no G on goals question -> Ask
def test_fr_without_acceptance_asks_not_invents(): ...    # empty acceptance -> Ask; invented one not in Ready
def test_no_ask_left_sends_what_is_there(): ...           # may_ask=False -> Ready
def test_broken_json_retried_once_then_failed(): ...
def test_traces_to_unknown_id_retries_agent(): ...
def test_q_and_x_prefixes_rejected(): ...
def test_feasibility_review_text_only(): ...
def test_payload_text_is_human_answer_verbatim(): ...
def test_prompt_forbids_inventing_and_lists_rules(): ...  # prompt contains field rules and prohibition
def test_claude_agent_argv_has_safe_mode_and_model(): ...
```

- [ ] **Step 2: Run** — FAIL. **Step 3: Implement.** **Step 4: Run** — PASS.
- [ ] **Step 5: Commit** `feat(dfl): interview answer layout — agent + script validation`.

### Task 3: Runner is silent on the `dfl` path about `discovery answer`

**Files:**
- Modify: `governance/runner.py` (`_print_answer_hint` and three other places printing `iv.answer_command`/`supersede_template`/`make …` during the interview stage)
- Test: `tests/test_governance_runner.py`

**Interfaces:**
- Produces: `runner.quiet_interview_hints()` — context manager (`contextvars`): inside it the runner **does not print** either the question or the answer commands (`discovery answer …`, `--supersede` template, `make …`) — `dfl` shows the question; outside — as before.

- [ ] **Step 1: Test** `test_quiet_interview_hints_suppresses_answer_command` (stop on question under `quiet_interview_hints()` — stdout contains no `discovery answer` and `make`; outside — it does, as before).
- [ ] **Step 2–4:** FAIL → implement → PASS (`uv run pytest tests/test_governance_runner.py -q -k "interview or answer_hint"`).
- [ ] **Step 5: Commit** `feat(runner): quiet interview hints for dfl path`.

### Task 4: Interview loop in `dfl run`/`dfl answer`

**Files:**
- Create: `lite/interview_chat.py`
- Modify: `lite/dfl.py` (`run`, `answer`, `_parser`: `--file` optional; `_hint_if_waiting`)
- Test: `tests/test_lite_interview_chat.py`, `tests/test_lite_dfl.py`

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces:
  - `chat(state: rs.RunState, *, read: Callable[[str], str | None], agent: Agent, status: Callable[[str], iv.DiscoveryReply], send: Callable[[str, Path, str], iv.DiscoveryReply], load: Callable[[str], SessionView]) -> ChatResult` (`finished` — questions exhausted; `stopped` — human exited).
  - Answer input `read_answer(prompt) -> str | None`: lines until empty; `None` on EOF or `/stop`; `skip`/`don't know` — skip marker.
  - Question: `discovery status` of session → `next_action` (`question_id`, `coverage_key`, `question_text`); code not 20 — interview done.
  - `dfl run`: run in `waiting_interview` and `sys.stdin.isatty()` → `chat(...)` under `quiet_interview_hints()`; `finished` → normal `run` step (like now after `dfl answer`); `stopped` → "interview stopped — continue: dfl run", code 0.
  - `dfl answer` without `--file`: same, but in terminal; without tty — refuse "no terminal: dfl answer --file answer.yaml".
  - Screen: `Question <n> (<topic>): <text>` and `> ` for input; clarification — `Clarification: <text>`.

- [ ] **Step 1: Write the failing tests**

```python
def test_chat_answers_until_interview_complete(): ...      # 2 questions -> 2 sends with --question
def test_chat_follow_up_appended_to_text(): ...            # Ask -> answer -> Ready; text contains both
def test_chat_max_two_follow_ups(): ...
def test_chat_skip_sends_what_is_there(): ...              # "skip" on first question
def test_chat_eof_stops_and_resume_takes_next_question(): ...  # send passed, EOF; repeated chat takes next question_id from status
def test_chat_discovery_refusal_retries_agent_once(): ...
def test_chat_failed_structure_reprompts_human(): ...
def test_chat_unicode_and_empty_answer(): ...             # empty answer -> repeat question
def test_dfl_run_without_tty_keeps_old_hint(env, capsys): ...
def test_dfl_answer_file_still_works(env): ...
def test_dfl_answer_without_file_needs_tty(env): ...
def test_dfl_answer_question_requires_file(env): ...
```

- [ ] **Step 2: Run** — FAIL. **Step 3: Implement.** **Step 4: Run** `uv run pytest tests/test_lite_*.py -q` — PASS.
- [ ] **Step 5: Commit** `feat(dfl): interview via terminal conversation`.

### Task 5: `dfl interview` and `dfl correct`

**Files:**
- Modify: `lite/dfl.py`, `lite/interview_chat.py` (or new `lite/interview_view.py`)
- Test: `tests/test_lite_interview_chat.py`, `tests/test_lite_dfl.py`

**Interfaces:**
- Consumes: Task 1 (`load_session`, `SessionView.holders/answers`), Task 2 (`Agent`, `parse_items`, `validate`).
- Produces:
  - `render_view(view: SessionView, current: Question | None) -> str` — current question; topics `[x]`/`[ ]` (required, then optional); entries by topic: `FR-01 <body> — Must; criterion: <Acceptance>; → G-01`; readiness findings in human terms.
  - `correct(state, text: str, *, agent, load, send) -> str` — agent receives current entries and the correction, returns changed entries with ids (`{"items":[{"id",...}], "ask"}`); script for each — holder `holders[id]`; holder's answer is fully reassembled (`answers[qid]`: `text` unchanged, `entries` — previous with changed ones replaced), send `--question <qid> --supersede`; return string `FR-01: «…» → «…»`; not understood — clarification (`Ask`) once.
  - CLI: `dfl interview`, `dfl correct '<text>'` (run during interview or with session; otherwise refuse "no interview in progress").

- [ ] **Step 1: Write the failing tests**

```python
def test_render_view_topics_entries_and_findings(): ...
def test_correct_rebuilds_holder_answer_keeping_other_entries(): ...  # Review Focus 4
def test_correct_uses_supersede_with_holder_question(): ...
def test_correct_unclear_asks_once(): ...
def test_dfl_interview_without_session_refuses(env): ...
```

- [ ] **Step 2–4:** FAIL → implement → PASS (`uv run pytest tests/test_lite_*.py -q`).
- [ ] **Step 5: Commit** `feat(dfl): dfl interview and dfl correct`.

### Task 6: Quick-reference, discovery inbox, live check

- [ ] Quick-reference `docs/darkfactory-for-colleagues.md`: section "Interview: how to answer" rewritten for conversation (YAML path — brief, "for those who want it themselves"); commands `dfl interview`, `dfl correct`; `tests/test_lite_docs.py` green.
- [ ] Inbox issue in `andrei-shtanakov/discovery` (label `inbox`, `slug: discovery-session-view`, `from: devtools`): public session view command (current entries, holders, coverage) — to replace the internal API in `lite/interview_probe.py`.
- [ ] Commit `docs(dfl): quick-reference — conversation interview`.
- [ ] Live check (after PR review): server `ssh -t user@homelab`, account `betta-tester`, PR branch; new topic in `df-linux-smoke` → conversation interview to brief PR without YAML; `dfl interview` midway; one `dfl correct`; result — in PR; abandoned pipeline — `dfl abandon`; server — back to master.
