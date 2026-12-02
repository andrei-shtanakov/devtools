# dfl: discovery v1.2 — repin, preference translation, show instead of probe — plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox (`- [ ]`) syntax.

**Goal:** `dfl` works with discovery master `91543b1` and brief contract v1.2 (discovery-toolkit `cb89725`): interview does not ask instruction-questions; stakeholder's answer is recorded as "preference verbatim → agent hypothesis → open `Q-NN` for numbers"; GC-08 fix after interview proposes translation for confirmation instead of "How to verify?"; the session's own probe replaced with public `discovery show`.

**Spec (approved by owner in conversation 14.11):** discovery#71 (statement + closing comment — recording form), discovery-toolkit#29 (contract v1.2), owner response "yes, start follow-up".

Recording form (from discovery#71, canon — contract v1.2):
- `FR`/`NFR`/`M` carry optional field `Preference: "…"` — stakeholder's words verbatim (rendered as `**Preference**`).
- `Acceptance`/`Target` — author's hypothesis-constraint; the meaning is confirmed with the human.
- Missing number — open `Q-NN` (`owner_role: analyst|engineer`, `blocking: false`); requirement references without bold: "… no worse than value from Q-NN". GC-08 unchanged; GC-17 — reference to `Q-NN` from FR/NFR/M must resolve to a `Q` in the brief (error), to a closed `Q` — warning.
- Bank: author instructions — `> ` lines, not released; engineer — 13 questions instead of 15.

## Global Constraints

- Do not modify neighboring repos (discovery, discovery-toolkit); vendor — byte-exact copies by pin.
- Do not touch authority-root (`contracts/authority-root/v1/paths.env`).
- Do not ask stakeholder for numbers: agent creates `Q-NN`.
- Tests: `uv run pytest tests/test_lite_*.py tests/test_df_config.py tests/test_engineer_route_smoke.py -q`; affected governance — `uv run --group governance pytest …`; `tools/check_discovery_vendor.py` — ok; ruff/pyrefly clean.
- Branch `feat/dfl-discovery-v1.2` from master; after merging devtools#762 — merge master in.

## Review Focus

1. Stakeholder answer without numbers ("make it seamless") → record with verbatim `Preference` and hypothesis, without asking "what value?".
2. Hypothesis references `Q-NN` not in the brief → GC-17 error; agent must create `Q` in the same response (test).
3. Human answers "no, it meant …" to the proposed GC-08 translation → their words become `Preference`, agent proposes new hypothesis (not verbatim `Acceptance`).
4. Session started on old pin (probe) is read by `discovery show` without crashing.
5. Agent unavailable during GC-08 fix → old "how to verify" question does not return; item remains, "not fixed: N".

---

### Task 1: Repin discovery and re-vendor contract v1.2

**Files:** `lite/components.toml` (discovery `sha` → `91543b1…`, full SHA from `git -C ../discovery rev-parse 91543b1`), `governance/discovery_contract/{DISCOVERY-BRIEF-CONTRACT.md,gate_check.py,PINNED.txt}` (bytes from discovery-toolkit `cb89725`, digests), tests broken by new rules/bank (GC-17, 13 engineer questions, absent `feasibility_review.02/.03`).

- [ ] Update vendor byte-exactly; `uv run python tools/check_discovery_vendor.py` → consistency/provenance ok.
- [ ] Update pin; run full suites; fix tests tied to old bank/rules (without weakening checks).
- [ ] Commit `chore(vendor): discovery 91543b1, brief contract v1.2 (GC-17, Preference)`.

### Task 2: `discovery show` instead of probe

**Files:** `lite/interview_state.py` (`load_session` and `Runner`), delete `lite/interview_probe.py`, tests `tests/test_lite_interview_state.py` (or wherever probe is tested).

- [ ] Determine output format of `discovery show --session <id>` (run in `../discovery`, `uv run discovery show --help`, code `src/discovery/cli*`), match with `SessionView` fields.
- [ ] RED test for parsing `show` output (output fixture), then `load_session` via `discovery show` (same invocation of pinned discovery as `discovery status`).
- [ ] Delete probe and its mentions; full suites green.
- [ ] Commit `refactor(dfl): session state via discovery show instead of probe`.

### Task 3: Preference translation in interview

**Files:** `lite/structure.py` (answer parsing prompt and form check), tests `tests/test_lite_structure.py`.

- [ ] Tests: (a) answer without numbers → FR/NFR/M with verbatim `Preference` and `Acceptance`/`Target` hypothesis; (b) number needed → `Q-NN` record (`owner_role: analyst`, `blocking: false`) in same response and reference "no worse than value from Q-NN"; (c) reference to non-existent `Q` → form rejected (like GC-17), agent re-prompted; (d) clarifying number question is not asked of human (`_item_gaps` does not request Acceptance number).
- [ ] Prompt: analyst-translator role; v1.2 form rules from contract.
- [ ] Commit `feat(dfl): interview — preference verbatim, agent hypothesis, numbers in Q-NN`.

### Task 4: GC-08 — translation for confirmation

**Files:** `lite/gate_repair.py` (`_fill_criteria`), tests `tests/test_lite_gate_repair.py`, `docs/darkfactory-for-colleagues.md` ("Verification criteria", interview section).

- [ ] Tests: agent proposes `Acceptance` (+ `Q-NN` if needed) for item and holding answer; human: "yes" → recorded (+ `Q` in same holding answer); "no, …" → human words as `Preference`, new hypothesis (one retry), then recorded; "skip" → not fixed; agent unavailable → not fixed, without "how to verify" question.
- [ ] Implementation via `ask`/`agent`/`resend` as in `_fill_traces`.
- [ ] Update docs.
- [ ] Commit `feat(dfl): GC-08 — agent hypothesis for confirmation instead of "how to verify"`.

### Task 5: Two small items from live run 14.11

**Files:** `lite/stop_findings.py` (gate stop hint), `governance/ops.py` (acceptance node DSL), tests `tests/test_lite_stop_findings.py`, `tests/test_governance_ops.py`.

- [ ] Stop hint for `stopped_gate`: not "repeat — new paid verification call" (gate is free), but "then dfl run (after the gate a paid semantic check will run again)". Test on GATE text and existing test for EDGE.
- [ ] Acceptance DSL: Should-scope / deferred scenarios (`OUT-…`) and those tied to open questions — in separate AC with `verification: manual`, not in "Acceptance threshold"; threshold criteria carry only Must-requirement scenarios (live run: GC-ORPHAN requires scenario in AC, while edge-check R3 rejects Should-scenario in threshold). Test: acceptance prompt contains the rule.
- [ ] Commit `fix(dfl): gate hint without "paid repeat"; Should-scenarios outside threshold`.
