# dfl: personal path — free interview, lightweight brief, short chain — design

Date: 2026-11-15. Status: awaiting owner approval (branches resolved 15.11, §8).
Related: devtools#764 (flexible interview), #768 (pause for artifact review —
separate design, fits on this design's points), #762 (edge-check finding resolution),
live sdd-runner run 12–15.11 (ai-prosto/ssd-runner#19).

## 1. Why

A live run of the personal project sdd-runner went through the customer
discovery interview and the full chain of seven documents (~3,600 lines). Owner's words:

- "when asked about enterprise, while the project is personal — all subsequent questions
  felt 'off-target'" (all — not one);
- "for a personal project I don't see the point in specific items, it should be more like
  a skill that launches brainstorming"; "the interviewer should be free in questions";
- "goals and functions with acceptance criteria helped, the rest is ceremony".

Discovery is designed as a customer interview, not for clarifying details of a
personal project (owner). Therefore the personal path is its own, in `dfl`; discovery
remains the enterprise path.

## 2. Goals, non-goals, anti-goals

Goals:
- The first question of a new run — project type: **personal** or **enterprise**.
- Personal project: free brainstorming conversation instead of a question bank;
  contradictions in answers are clarified immediately with a new question.
- Lightweight brief: goals, functions with verifiable acceptance criteria, context.
- Short chain: brief → design → decomposition (tasks) → spec-runner implementation,
  edge-check only between adjacent nodes.

Non-goals (this design):
- Enterprise path in devtools is not changed: full chain of seven nodes and
  discovery. Owner's questionnaire (`docs/discovery-questionnaire-for-ai-product.md`)
  as the basis for the customer frame and brief check — issue in discovery-toolkit
  (neighbor repo, we don't change it).
- Clarifying contradictions in enterprise interview (`lite/interview_chat.py`) —
  a separate step after this design.
- Pause for artifact review (#768) — separate design; here only the points where
  it will be inserted (brief, design, decomposition).
- Production mode (`strict`): `dfl` works only in `test` (`lite/dfl.py:466`),
  the personal path too.

Anti-goals (failure, even if "it works"):
- Interview feels like an exam: questions by list, not by answers; a question about
  something already clear from what was said; manual file edits.
- Enterprise questions appear in the personal project (sponsor, approval, compliance,
  stakeholders, before-metrics).
- Simplification removed verifiability: a function without a criterion where a test can say
  "yes/no"; a task without a test that verifies it.
- Enterprise chain is broken or its behavior changed.

## 3. How it works now (code facts)

- `dfl run --subject` → `_step` → `spec_loop.main` with `--need --frame customer
  --brief-only` (`lite/dfl.py:706-718`) → `_step_interview`
  (`governance/runner.py:2403`) → `discovery start` (`governance/ops.py:2446`).
  In the terminal, the conversation is conducted by `lite/interview_chat.chat` (`:68`): bank questions
  from the frame, the `claude -p --safe-mode --tools ""` agent lays out the answer (≤2
  clarifications), the answer goes to `discovery answer`.
- Brief: `brief-input/00-discovery/brief.md` (`governance/interview.py:89`),
  verification `governance/discovery_contract/gate_check.py` (vendor), fix
  GC-08/13/05 (`lite/gate_repair.py`), brief PR proposal → merge by person →
  acceptance (`lite/dfl.py:1013-1035`).
- Node chain is hardcoded: `BUNDLE_DAG` (`governance/bundle_dag.py:27-34`,
  **authority-root**), copies — `runner.py:117-124` (`_AUTHOR_STEPS`),
  `:150-159` (`_GATE_EDGES`), `:3928-3932` and `task_bridge.py:2040`
  (required nodes), `spec_loop.py:106-115` (`_BUNDLE_FILENAMES`),
  `ops.py:647-662` (`_AUTHOR_FILENAMES`, `_AUTHOR_DSL`). The runner takes
  `dag_for(None)` (`runner.py:664`). `legacy_bundle` variants — only prefixes
  of the full chain.
- Run profile `RunState.profile` (default `profiles/team-exp.yaml`,
  **authority-root**) defines artifacts and their `upstream`; edge-check edges
  are built from it (`governance/edge_check/coordinator.py:76-98`); edge rules —
  `contracts/edge-check/v1/rules/<edge_id>.yaml`, edge without file — failure
  `unknown_edge`.
- `task_bridge.deliver` always reads `15-behaviour-spec.md`
  (`task_bridge.py:2030`): task verification goals are taken from `checked_by`
  of BEH scenarios referenced by DT (`:816`, `:878-922`); without BEH —
  exception (`:177`). Acceptance — only a reference section.

## 4. Decisions

### 4.1 Project type — first question

A new run (`dfl run --subject …`) starts with a multiple-choice question:
"1. Personal project — for yourself (possibly with a close circle) · 2. Enterprise —
customer, team, processes". The answer is written to the run state
(`RunState.track`: `personal` | `enterprise`) and doesn't change until the run ends
(to change — a new run). Existing runs without the field = `enterprise`
(backward compatibility). Flag `dfl run --subject … --track personal`
skips the question.

### 4.2 Free interviewer (personal path)

Interviewer behavior — an instruction to the agent (a prompt "skill" in devtools), not
a list of questions. Agent — the same call class as the current answer layouter
(`claude -p --safe-mode --tools ""`), no tools; question/answer go via
the `dfl` terminal (reusing `stdin_read`, `read_answer`, number answer without
empty line).

The instruction specifies:
- Conversation goal — close three brief blocks (4.3); each turn — one question
  chosen by what was said; answer options — when they help (the person can
  answer in their own words).
- Context is clarified as the conversation goes, not by questionnaire: who uses it (only me / other
  people too), is auth needed, is internet available, is local system access needed, platform. An answer to one
  may make another irrelevant (personal, only me → no auth needed, don't ask).
- Contradiction with what was already said — the next question is specifically about it, with
  options for resolution; silently combining is not allowed.
- Forbidden: enterprise questions (sponsor, approval, compliance, stakeholders,
  before-metrics, budget), Q-NN investigations, MoSCoW.
- End: the agent shows a brief summary and asks "correct?" (1. yes ·
  2. fix: …). "Yes" — brief is ready.

Conversation state (exchanges) is stored in the run directory, so `dfl run`
after Ctrl-C continues from the same place. Limit — 20 questions; at the limit
the agent must move to the summary with what it has, and gaps are marked "clarify".
Paid calls are counted and visible (like in #762).

### 4.3 Lightweight brief

File `<bundle>/00-brief.md`, sections:

```
## Goals
### G-01: <outcome, not a feature>
<1–3 lines: why, what "became good" looks like>

## Functions
### FR-01: <what it does>
**Goals:** G-01
**Acceptance criteria:**
- <verifiable statement: a test can say yes/no>
**Owner's words:** <verbatim, as said>

## Context
- Users: <only me | me and …>
- Auth: <none | …>
- Network: <yes | no | local only>
- Local system: <what it reads/writes | doesn't touch>
- Platform: <macOS | Linux | …>
- Other: <important facts from the conversation>

## Clarify
- <gaps, if the conversation hit the limit; empty — section is omitted>
```

Brief verification (own, in `lite/`, not discovery gate): ≥1 G; ≥1 FR; each FR
has ≥1 acceptance criterion and a reference to an existing G; ids are unique and in
order; all five context lines are filled (acceptable "not important"). Verification failure —
not a human stop: the interview agent asks for the missing (same
conversation). Traces, priorities, personas, NFR, metrics, risks — none.

Brief approval: summary confirmation in the conversation ("correct? — yes")
is recorded in the run journal as approval; no separate brief PR and person's merge
on the personal path (see §8: the whole personal path — no waves, one PR at the end).
The pause-review point will be added by #768.

### 4.4 Short chain and edge-check

Personal path nodes: `00-brief.md` → `20-design.md` → `30-decomposition.md` →
`tasks.md` (spec-runner). File numbers — same as in the full chain, so tools
reading by filename don't split.

- **Design** is written from the brief: modules, files, commands, calls, decisions by
  context (platform, network, storage). Scope — as much as the project needs, without
  required sections from the full chain.
- **Decomposition** is written from design and brief. Each DT task carries its own
  checks — instead of BEH references: a `**Verification:**` line with `kind`
  (`pytest` | `manual` | …) and `target` (test/node path), plus `**Criteria:**`
  — references to FR acceptance criteria from the brief (`FR-01/1`). Each criterion of each
  FR is covered by at least one task — graph invariant.
- **Edge-check** — two edges: `design-vs-brief`, `decomposition-vs-design-brief`
  (new rule files in `contracts/edge-check/v1/rules/`). Finding resolution —
  like in #762 (agent fixes itself, decisions — with an options question).

Code implementation:
- Chain variant selected by `RunState.track`: new variant `PERSONAL_DAG`
  alongside `BUNDLE_DAG` and profile `profiles/personal.yaml`. All hardcoded
  chain copies (§3) read the run variant, not the full chain constant —
  one source, the rest are derived from it.
- `task_bridge` gets a branch for the personal path: verification goals — from
  `**Verification:**` of the task, without reading `15-behaviour-spec.md`; criterion
  coverage invariant — in `decomposition_guard`.
- Node author prompts for `design`/`decomposition` for the personal path — their own
  (shorter, without BEH/AC), the author gets their own edge rules as now
  (`rules_for(kind)`).

### 4.5 Enterprise

No behavior change: `track: enterprise` → current path (discovery,
frame customer/engineer, seven nodes). Separately: issue in discovery-toolkit —
owner's questionnaire as the basis for the customer frame, translation table and "Discovery done"
criteria — as a brief check.

## 5. Constraints

- Authority-root (merge — owner only): `governance/bundle_dag.py`,
  `profiles/`. Changes to them — in a separate small PR (chain variant and
  profile); everything else (`lite/`, `runner.py`, `spec_loop.py`, `task_bridge.py`,
  `decomposition_guard.py`, `edge_check/*`, `contracts/edge-check/`) — normal
  PRs merged by agent.
- Don't touch neighbor repos (discovery, discovery-toolkit, spec-runner).
- Enterprise regression: full devtools test suite green without changes
  to existing full-chain tests (except mechanical — reading variant
  instead of constant).

## 6. Left for the builder

- Exact wording of interviewer instruction and summary (within 4.2).
- Conversation exchange storage format and how it resumes.
- Exactly how chain copies are derived from one source.
- `**Verification:**` markup (as long as `task_bridge` gets the same `kind`/`target`
  as now from `checked_by`).

## 7. Clarifications after builder read

- **Who writes the brief.** The interviewer at the end returns the brief as a structure (JSON:
  goals, functions with criteria, context, "clarify"); file `00-brief.md`
  is written by `dfl` from this structure and verified (like `interview_chat`
  currently lays out the answer). No author call through `launch_author` for the brief.
- **Limit and function without criterion.** Limit is soft: on the 20th question the agent
  shows the summary; a function that still has no criterion goes to
  "Clarify" and doesn't get into the brief (and further into design) — honest, not
  "implemented without verification". The person can answer in the summary ("2. fix")
  and return it.
- **File names and bundle location.** Bundle — same place as now
  (`workstreams/<ws>/spec/` in the product repo); files `00-brief.md`,
  `20-design.md`, `30-decomposition.md`. Readers keying by name
  (`_BUNDLE_FILENAMES`, `_AUTHOR_FILENAMES`) take the set of names from the run
  chain variant, not from the full chain constants.
- **`RunState.track`.** Field with `enterprise` default when reading old
  ledgers, without schema version change; places without `RunState` (`task_bridge`,
  `ops`) receive the chain variant as a parameter from the caller.
- **Absent nodes (charter, requirements, behaviour-spec, acceptance).**
  Steps bound to them (`acceptance_guard`, Must-FR/NFR coverage, closure oracle
  `criteria_close` / `spec-runner verify --criteria`) don't execute on the personal
  path. Verifiability is maintained by: the invariant "each brief criterion is covered by
  a task with a check" (decomposition) and green task tests in
  the integration-PR.

## 8. Owner decisions (15.11)

- **No waves, one PR at the end.** On the personal path there are no candidate-PRs, node
  approval requests (§I12), finalize steps and human acts per node. Brief
  is approved by "yes" to the summary in the conversation (record in the run journal). Design and
  decomposition are written sequentially, after each — edge-check for its edge and
  finding resolution per #762 (agent fixes itself; substantive decisions — with an
  options question); nodes are committed to the run branch. Then spec-runner implements
  tasks, and everything — brief, design, decomposition, `tasks.md`, code — goes in one
  integration-PR, merged by the person (like ssd-runner#19). Stops to review the artifact
  after brief/design/decomposition — setting from #768.
- **Implementation note (plan).** The personal path is implemented as a separate
  orchestrator `lite/personal/` (without `PERSONAL_DAG`/profile, authority-root
  untouched) and two PRs: spec-PR (brief, design, decomposition, `tasks.md`) in `test`
  is merged by the agent, pinning the merge to the pushed sha; the person merges only the
  integration-PR. Reason: spec-runner forks the integration branch from the base and
  reads `tasks.md` from it.
- **Final criteria closure not needed** (the `criteria_close` oracle doesn't execute
  on the personal path, see §7).

## 9. My decisions (not discussed with owner — to verify)

- Type selection — a question with two options + `--track` flag; old runs —
  enterprise.
- Interview limit — 20 questions, then summary with "Clarify" section.
- Brief approval — "yes" to the summary in the conversation, without a brief PR.
- Task carries its own check (`**Verification:**`) instead of BEH scenarios.
- Node file names preserve full chain numbers (`00`, `20`, `30`).
