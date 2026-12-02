# dfl: edge-check findings resolution — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** when a semantic check stops `dfl run`, it resolves findings itself: the agent edits the node, the person only answers substantive questions (options, "my own", "disagree", in `test` — "accept despite"), the check is repeated; the node author receives the rules for their edge from the start.

**Architecture:** edge rules — new module `governance/edge_check/author_rules.py`, mixed in by `ops.author_prompt`. Resolution — `lite/` package (agent triage without tools, decision log, "not weakened" check, orchestrator), rewriting — new `RealOps.revise` method via the unchanged `author_launch.launch_author` boundary. Accept despite — record in the run directory, read by `runner._step_edge` and wave publication (verdict `OVERRIDE`, only in `test`).

**Tech Stack:** Python 3.12+, pytest, PyYAML, `uv run`; agent — `lite.structure.claude_agent`.

**Spec:** `docs/superpowers/specs/2026-11-14-dfl-edge-findings-resolution-design.md` (§3 goals, §5 prohibitions, §6 owner decisions, §9 build decisions).

## Global Constraints

- Do not change authority-root (`contracts/authority-root/v1/paths.env`): `governance/author_launch.py`, `governance/act_*`, `governance/facts*`, `profiles/` etc. If a task seems to need it — stop and ask.
- Do not change edge rules (`contracts/edge-check/v1/rules/*.yaml`) or `edge_check.check.decide`.
- `OVERRIDE` — only `state.mode == "test"`; in `strict` the path is absent (refusal, not silence).
- Recommendations (`minor`) are not triaged or rewritten.
- Limit: `MAX_ROUNDS = 2` "rewrite → check" cycles per wave per `dfl run` call.
- Finding key — `(node, edge, rule_id)`.
- Without tty (`dfl._is_tty()` is false) — no resolution, previous stop (#758/#760).
- Output — `lite.output.say` levels (0 — result and human actions; 1 — what was fixed; details — `dfl log`).
- Checks: `uv run --group selfcheck ruff format|check`, `uv run --group selfcheck pyrefly check <files>`, tests `uv run pytest tests/test_lite_*.py tests/test_df_config.py tests/test_engineer_route_smoke.py tests/test_edge_check_*.py tests/test_governance_ops.py -q`; touching runner — plus `tests/test_governance_runner.py tests/test_act_wave_runner.py`.
- Before starting: PRs #759 and #760 merged, branch from fresh `master`.

## Review Focus

1. Triage agent unavailable or responded with non-JSON → previous stop with findings and reason line, without traceback and without rewriting (Task 5, `test_triage_failure_falls_back_to_stop`).
2. Rewriting deleted an FR or downgraded Must, and the person did not choose this → file restored from copy, stop with named id (Task 4/5, `test_weakened_rewrite_restored`).
3. Ctrl-C or "skip" in the middle of questions → already given answers in the log, no rewriting, the next `dfl run` does not ask them again (Task 5, `test_interrupted_answers_kept`).
4. The same blocking finding after "disagree" → "accept despite" is offered, not a third cycle (Task 5, `test_repeat_after_disagree_offers_override`).
5. Finding points to a file outside the wave or without `path` → resolution does not start, previous stop (Task 5, `test_unresolvable_file_no_resolution`).

---

### Task 1: Edge rules in the author prompt

**Files:**
- Create: `governance/edge_check/author_rules.py`
- Modify: `governance/ops.py` (`author_prompt`, ~968)
- Test: `tests/test_edge_check_author_rules.py`, `tests/test_governance_ops.py`

**Interfaces:**
- Produces: `rules_for(kind: str, contracts_dir: Path = DEFAULT_CONTRACTS) -> str` — text block; empty if no edges with `subject_role == kind`.

- [ ] **Step 1: tests.** `test_rules_for_requirements_lists_items` — for `"requirements"` the text has `R1` and the substring "Every goal, constraint and charter metric" and a line about references only to base node ids with a `charter` list. `test_rules_for_unknown_kind_empty` — `rules_for("nope") == ""`. `test_rules_for_charter_has_both_edges` — for `charter`, texts from `charter-vs-customer-brief` and `charter-vs-engineer-brief` are both present. In `tests/test_governance_ops.py`: `test_author_prompt_carries_edge_rules` — `author_prompt("requirements", …)` contains `rules_for("requirements")`.
- [ ] **Step 2:** `uv run pytest tests/test_edge_check_author_rules.py tests/test_governance_ops.py -k "rules" -q` → FAIL (no module).
- [ ] **Step 3: implementation.** Read YAML via `governance.edge_check.rules.load_rules` for each file in the directory, filter by `subject_role`; block format — header "Your node will be checked against these rules (edge <id>):", items `- <id>: <text>`, then "Reference only ids defined in: <basis_roles>; never ids from discovery briefs unless the basis defines them." In `author_prompt` — append the block after `rules`.
- [ ] **Step 4:** same run → PASS; full set `tests/test_governance_ops.py tests/test_governance_runner.py -q` → PASS (prompt snapshots, if any, update deliberately).
- [ ] **Step 5: commit** `feat(author): edge node rules in author prompt`.

### Task 2: Wave findings and decision log

**Files:**
- Create: `lite/edge_journal.py`
- Test: `tests/test_lite_edge_journal.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Finding: node: str; edge: str; rule_id: str; cls: str; statement: str; path: str | None; lines: str` + property `key -> tuple[str, str, str]`.
  - `blocking_findings(run_dir: Path, wave: int) -> list[Finding]` — from `edge_check.coordinator.load_level_records`, only classes in `lite.stop_findings.BLOCKING`.
  - `@dataclass(frozen=True) class Decision: key: tuple[str, str, str]; question: str; answer: str; kind: str  # "option"|"own"|"disagree"|"override"; round: int; allows: dict[str, list[str]]  # {"removes": [...], "downgrades": [...]}`
  - `append(run_dir: Path, wave: int, d: Decision) -> None`; `load(run_dir: Path, wave: int) -> list[Decision]` — file `edge-decisions.jsonl`, field `wave` in line.
  - `overridden(run_dir: Path, wave: int) -> set[tuple[str, str, str]]` — keys with `kind == "override"`.

- [ ] **Step 1: tests.** `test_blocking_findings_from_records` (edge record with one major and one minor → one `Finding`, `key == ("requirements", "requirements-vs-charter", "R1")`); `test_journal_roundtrip_per_wave` (decisions of waves 2 and 3 do not mix); `test_overridden_keys`; `test_corrupt_line_skipped` (broken JSONL line does not crash `load`).
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3:** implementation (append — one JSON line, `ensure_ascii=False`).
- [ ] **Step 4:** → PASS.
- [ ] **Step 5: commit** `feat(dfl): decision log for edge-check findings`.

### Task 3: Agent finding triage

**Files:**
- Create: `lite/edge_triage.py`
- Test: `tests/test_lite_edge_triage.py`

**Interfaces:**
- Consumes: `Finding`, `Decision` (Task 2); `lite.structure.Agent`, `first_json_object`, `FormError`, `AgentUnavailable`.
- Produces:
  - `@dataclass(frozen=True) class Option: label: str; recommended: bool; removes: list[str]; downgrades: list[str]`
  - `@dataclass(frozen=True) class Item: finding: Finding; kind: str  # "fix"|"decision"; question: str; options: list[Option]`
  - `triage(findings: list[Finding], nodes: dict[str, str], bases: dict[str, str], prior: list[Decision], agent: Agent) -> list[Item]` — `nodes`/`bases`: filename → text. Raises `FormError`/`AgentUnavailable`.

- [ ] **Step 1: tests** (agent substituted, as in `tests/test_lite_gate_repair.py`): `test_fix_and_decision_parsed`; `test_decision_needs_two_to_three_options_one_recommended` (otherwise `FormError`); `test_unknown_finding_index_rejected` (`FormError`); `test_finding_with_prior_decision_not_asked` (decision with the same key in `prior` → that item becomes `fix` with the decision in context, without question); `test_option_effects_parsed` (`removes: ["FR-03"]`); `test_triage_cached_by_input_hash`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** prompt: numbered findings, node and basis texts, prior decisions; rule "deleting a requirement, downgrading Must, removing a scenario — only `decision` with effects in an option"; response — JSON `{"items": [{"finding": <№>, "kind": "fix"|"decision", "question": "...", "options": [{"label": "...", "recommended": true, "removes": [], "downgrades": []}]}]}`. Exactly one item per finding. Finding points to something in the approved node above (foreign id, goal outside basis) — `decision` with options inside the current node (spec §9 p.1). Cache: result written to `run_dir/edge-triage/<sha256 of findings+texts>.json` and read instead of agent call with the same hash (spec §9 p.7); test `test_triage_cached_by_input_hash` (second call does not invoke agent).
- [ ] **Step 4:** → PASS.
- [ ] **Step 5: commit** `feat(dfl): agent triage of edge-check findings`.

### Task 4: Node rewriting and "not weakened" check

**Files:**
- Create: `lite/node_guard.py`
- Modify: `governance/ops.py` (new `revise_prompt`, `Ops.revise` in protocol ~337, `RealOps.revise` next to `RealOps.author` ~2320)
- Test: `tests/test_lite_node_guard.py`, `tests/test_governance_ops.py`

**Interfaces:**
- Produces:
  - `node_items(text: str) -> dict[str, str | None]` — id from `#### <ID>` headers (`ID` — `[A-Z]+-\d+`), value — `Priority` from `**Priority**: <X>` line under it or `None`.
  - `weakened(before: str, after: str, removes: set[str], downgrades: set[str]) -> list[str]` — ids that disappeared or went from `Must` to non-`Must`, except those allowed.
  - `revise_prompt(kind: str, subject: str, bundle_dir: str, output_path: str, current: str, findings: str, decisions: str) -> str` — author prompt (`author_prompt` of the same `kind`, i.e. with Task 1 rules) + "Rewrite the file fixing only the listed findings; customer decisions — verbatim; disagreement — format as 'Customer decision: … Reason: …' at the finding location; do not touch other files; do not delete or weaken requirements except those allowed by decisions."
  - `RealOps.revise(call: AuthorCall, kind: str, subject: str, current: str, findings: str, decisions: str) -> LaunchOutcome` — `author_launch.launch_author(call, partial(revise_prompt, …))`.

- [ ] **Step 1: tests.** `test_node_items_ids_and_priority`; `test_weakened_detects_removed_and_downgraded`; `test_weakened_allows_chosen_effects`; `test_node_without_priority_checked_by_ids_only`; in ops — `test_revise_prompt_has_rules_findings_decisions` and `test_revise_delegates_to_launch_author` (replace `author_launch.launch_author`, verify `call` and that `make_prompt(out)` contains `out`).
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** implementation; do not touch `author_launch.py`.
- [ ] **Step 4:** → PASS; `tests/test_author_sandbox_invariant*` (if in the set) → PASS — the new call goes through the same boundary.
- [ ] **Step 5: commit** `feat(ops): node rewriting by findings through author boundary`.

### Task 5: Resolution orchestrator and integration into `dfl run`

**Files:**
- Create: `lite/edge_resolve.py`
- Modify: `lite/dfl.py` (`_run_chatting` ~499 or neighboring function `_run_resolving`; do not touch `_next_hint`)
- Test: `tests/test_lite_edge_resolve.py`, `tests/test_lite_dfl.py`

**Interfaces:**
- Consumes: Tasks 2–4; `lite.stop_findings.load` (stop file), `lite.interview_chat.read_answer`/`stdin_read`, `lite.output.say`.
- Produces:
  - `class Outcome(Enum): REVISED, OVERRIDDEN, STOPPED, NOT_APPLICABLE`
  - `resolve(state: rs.RunState, *, read: Read, agent: Agent, revise: Callable[..., LaunchOutcome], round_no: int) -> Outcome`
  - `MAX_ROUNDS = 2`; strings: `FIXING = "fixing myself: {n}; questions for you: {m}"`, `OVERRIDE_OFFER = "accept node despite finding (will be recorded in log and PR)"`.

`resolve` behavior (per spec §3, §6, §9):
1. `NOT_APPLICABLE` if status is not `stopped_review`, no blocking findings (only instrument refusal/`insufficient`), finding without `path` or `path` is not a wave node file (`ops._AUTHOR_FILENAMES`).
2. Triage (`triage`); `FormError`/`AgentUnavailable` → `say` reason, `STOPPED`.
3. `say(FIXING…)`; for each `decision` — question: options `1..k` (recommended one marked), "my own: …", "disagree: …", "skip"; in `test`, if key was already "disagree" in the log or `round_no == MAX_ROUNDS`, — also `OVERRIDE_OFFER`. Each answer immediately into the log (`Decision`). "Skip"/`None` → `STOPPED`, no rewriting.
4. All blocking keys `override` → `OVERRIDDEN` (no rewriting).
5. Otherwise for each wave file with findings: copy to `run_dir/edge-revise/<round>/<file>`, `revise(...)`; code ≠ 0 → restore copy, `STOPPED`; `node_guard.weakened` nonempty → restore copy, `say` with id, `STOPPED`. Success → `say(…, 1)` for each finding, `REVISED`.

In `dfl.py`: after `_step(...)` when `_is_tty()` and `harness.author == claude`: loop until `MAX_ROUNDS`: `resolve` → `REVISED`/`OVERRIDDEN` → run `_step` again (resume will recheck); `STOPPED`/`NOT_APPLICABLE` → exit with step code. After `MAX_ROUNDS` with repeating keys — summary "did not converge in 2 rounds: <keys>; repeating — symptom of devtools#728" and choice (`dfl run` / manual edit / `dfl abandon`).

- [ ] **Step 1: tests** `tests/test_lite_edge_resolve.py` (substituted `read`, `agent`, `revise`, run directory in `tmp_path`): `test_fix_only_no_questions_revised`; `test_decision_option_recorded_and_passed_to_revise`; `test_disagree_recorded`; `test_interrupted_answers_kept`; `test_triage_failure_falls_back_to_stop`; `test_weakened_rewrite_restored`; `test_chosen_removal_allowed`; `test_repeat_after_disagree_offers_override`; `test_override_offer_absent_in_strict`; `test_unresolvable_file_no_resolution`; `test_instrument_failure_not_applicable`. In `tests/test_lite_dfl.py`: `test_run_resolves_then_steps_again` (two `spec_loop.main` calls), `test_no_tty_keeps_old_stop`, `test_round_limit_summary`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** implementation.
- [ ] **Step 4:** → PASS; full lite set → PASS.
- [ ] **Step 5: commit** `feat(dfl): edge-check findings resolution by conversation`.

### Task 6: `OVERRIDE` verdict in runner and publication (test only)

**Files:**
- Modify: `governance/runner.py` (`_step_edge` ~4308, `_auto_merge_candidate` ~1265), `governance/edge_check/publish.py` (`level_verdict`/`edge_verdict`/`publish_wave` ~101–206, `checklist_body`)
- Test: `tests/test_governance_runner.py`, `tests/test_edge_check_publish.py`

**Interfaces:**
- Consumes: `lite.edge_journal.overridden` — do NOT import `lite` from `governance`: duplicate the `edge-decisions.jsonl` reading as a minimal function `governance/edge_check/override.py: overridden(run_dir: Path, wave: int) -> set[tuple[str, str, str]]` and use it from `lite.edge_journal` as well (import direction `lite → governance`).
- Produces: level verdict `"OVERRIDE"`.

- [ ] **Step 1: tests.** `test_edge_fail_all_blocking_overridden_completes_in_test` (op `edge-<w>` completed with `verdict="OVERRIDE"`, status not `stopped_review`); `test_override_ignored_in_strict` (previous `stopped_review`); `test_override_partial_still_fails` (not all blocking keys — FAIL); `test_publish_override_body_names_override` (candidate review body contains "accepted by person despite findings" and keys); `test_auto_merge_accepts_override_in_test`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** `_step_edge`: on `verdict == "FAIL"` and `state.mode == "test"` — if blocking finding record keys ⊆ `overridden(...)` → `op_complete(..., verdict="OVERRIDE")`. Publication: `OVERRIDE` is treated as `PASS` only when `mode == "test"`, body names the acceptance; `_auto_merge_candidate` accepts `{"PASS", "OVERRIDE"}` in test.
- [ ] **Step 4:** → PASS; `tests/test_governance_runner.py tests/test_act_wave_runner.py tests/test_edge_check_*.py -q` → PASS.
- [ ] **Step 5: commit** `feat(runner): accept node despite edge-check findings (test)`.

### Task 7: Documentation

**Files:**
- Modify: `docs/darkfactory-for-colleagues.md` (section "Stops at semantic check"), `CLAUDE.md` line `edge_check.py`/`lite` if needed.

- [ ] **Step 1:** rewrite section: resolution by conversation, what the agent fixes, question format, "disagree", "accept despite" (test, log, PR), 2-round limit, without terminal — previous stop; example screen at level 0.
- [ ] **Step 2:** `uv run pytest tests/test_lite_dfl.py -q` (tests verifying docs, if any) → PASS.
- [ ] **Step 3: commit** `docs(dfl): edge-check findings resolution`.
