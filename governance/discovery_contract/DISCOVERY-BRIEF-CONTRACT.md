# Discovery Brief — interviewer output artifact contract (v1.3)

> Freeze date: 2026-07-14 (v1) · Changes v1.1: 2026-07-14 · Changes v1.2: 2026-11-14 · Changes v1.3: 2026-11-15 · Status: **Frozen (v1.3)** · Canon: this file
> (repo `discovery-toolkit`; draft v0.1 stays in
> `_cowork_output/contracts/2026-07-13-discovery-brief-contract-v0.1.md` as history).
> Owner: discovery-agent (authority) · Consumer: governance layer (Gate BR/FRD/0b/0a)
> Compatible with: SpecMeta v1 (`spec-runner/src/spec_runner/spec.py`, `meta_from_dict`
> ignores unknown-keys) and C2 extension (`owner_role`/`approver`, REQ-401/402 —
> until its landing these two fields also travel as unknown-keys, semantics unchanged).

## Decisions that closed v0.1 → v1

| Open item v0.1 | Decision v1 |
|---|---|
| One brief vs two files | **One brief** per frame; Charter+Requirements sections inside. Split by owners — at gate opening, not at the discovery stage. (Decision Andrei, 2026-07-14.) |
| `spec_stage: discovery` | Fixed as the **governance-profile** stage. NOT added to spec-runner `SPEC_STAGES`. |
| Coverage keys of engineer frame | Defined (§4): `systems, interfaces, constraints, arch_preferences, risks, feasibility_review`. |
| `out_of_scope` in coverage | Added as a required key of the customer frame (in v0.1 the OUT section was required, but no key — desync closed). |
| Privacy of `interview.sessions` | Normative: **roles, not names** by default; name — only with explicit participant consent. |
| Semantics of `conflicts` counter | Clarified: number of `X-NN` with `status: open` (resolved remain in the body for history, counter — open only). |

## Changes v1.1 (after the first two real runs and Copilot review)

- **GC-15**: `validation` must mirror the actual linter result (catches a stale `pending`
  with a clean brief and a lying `pass` with errors).
- **GC-16**: `traces_to` path elements must resolve — relative to the brief or the root
  of its git repo (catches references that died when the brief was moved to the target
  repo).
- **Format §2**: bold ID is reserved for definitions; references to IDs (including
  upstream requirements in the feasibility section of the engineer brief) are written
  without bold: `FR-01`, not `**FR-01**`. Brief schema did not change — `schema_version`
  stays 1.

## Changes v1.2 (converting preferences to constraints; issue #28 ← discovery#71)

Observation — live DarkFactory run (12–14.11): the interview required the stakeholder to
speak the language of constraints (numbers in Acceptance/NFR/M), but nobody was doing the
translation from the language of preferences. Owner's position: numbers are research, not
a question for one person.

- **Field `**Preference**`** (optional for `FR`/`NFR`/`M`): stakeholder's words verbatim,
  no measurability requirement. `Acceptance`/`Target` — compiler's constraint hypothesis,
  the stakeholder confirms its meaning, not formulates it.
- **Number as research:** a value that does not yet exist (threshold, baseline, target) —
  an open `Q-NN` (`owner_role: analyst|engineer`, `blocking: false`); the requirement
  references it ("… no worse than the value from Q-NN"). GC-08 unchanged — a hypothesis
  with a reference is Acceptance.
- **GC-17:** a reference to `Q-NN` from `FR`/`NFR`/`M` must resolve into a `Q` record
  in the brief (error); a reference to a closed `Q` — warning "substitute the value".
- **Question bank:** `- ` item of a topic — a question to a person; instruction to the
  compiler — a `> ` line (SKILL.md, appendix). Brief schema did not change —
  `schema_version` stays 1.

## Changes v1.3 (enterprise customer frame; issue #30 ← devtools#764)

Context: `dfl` got a personal path with its own lightweight brief; discovery remains the
**enterprise** path — interview with a customer who has a sponsor, a process, and
compliance. The customer frame is based on the owner's questionnaire for an AI product.

- **Customer bank** — nine questionnaire blocks (goal and context; do; not do; cost;
  prove; data and integrations; quality and acceptance; operations; handover). Coverage
  keys and sections **did not change**: each block is marked with an existing key (table
  Coverage in `frames/customer.md`).
- **Section `## Translation table`** (customer, required): discovery result — one row per
  stakeholder statement: words → category → constraint ID → assumption, confirmer, date
  (§2). No "architectural decision" column: frame prohibition preserved, architectural
  conclusion — `Q-NN` with `owner_role: architect`.
- **"Discovery complete" criteria** became brief checks where they are mechanical:
  GC-18 (table format, assumptions with confirmer and date), GC-19 (four required
  categories), GC-20 (`**Category**` for each NFR; perf- and cost-goals present — number
  with unit or `Q-NN`), GC-21 (process, data, quality, operations owners — `owns:` on
  `P` or open `Q`). Semantic items (compliance confirmation, written customer consent,
  reference set) — frame checklist, not linter.
- Rules GC-18…GC-21 — customer only; engineer frame did not change. Frontmatter schema
  did not change — `schema_version` stays 1; customer briefs v1.2 without translation
  table and `owns:` will not pass linter v1.3.

## TL;DR

1. **No new parser.** Frontmatter = SpecMeta v1 core as-is; discovery-specific
   (`schema:`, `interview:`, `coverage:` etc.) — unknown-keys that `meta_from_dict`
   ignores. Zero changes in spec-runner, zero second state engine.
2. **One brief → multiple gated artifacts.** Customer frame: Charter (Gate BR) +
   Requirements draft (FRD). Engineer frame: System Assessment (0b) + input to Tech
   Selection (0a). Split by owners — at governance entry.
3. **Body — FRD-style spec-runner + ID-traceability**
   (`G/P/J/FR/NFR/CON/M/OUT/S/IF/AP/RK/Q/X`).
4. **Coverage-gate — machine-readable block**, checked by linter `gate_check.py`
   (rules GC-01…GC-21, §5), not by a human at a glance.
5. **Conflicts and open questions — first-class**: `X-NN` and `Q-NN` are mandatory; the
   agent surfaces them, does not average out.

---

## 1. Frontmatter

```yaml
---
# --- SpecMeta v1 core (as-is) + C2 extension (owner_role/approver) ---
spec_stage: discovery            # governance-profile stage; not included in spec-runner exec-profiles
status: draft                    # draft | in_review | approved — MIRROR of git (git is primary)
version: 1
generated_by: discovery-agent@claude-fable-5    # agent-id of author (<harness>@<model>)
generated_at: 2026-07-14
source_prompt_version: sha256:<hash of frames/<frame>.md>   # question bank version of the frame
validation: pass                 # mirror of gate_check result (GC-15): pass only at 0 errors
approved_by: null                # actor/agent-id that recorded the approval
approved_at: null
owner_role: product              # CODEOWNERS role (customer → product, engineer → architect)
approver: null                   # git-handle of the HUMAN who confirmed the PR-merge (C2 REQ-402)
# --- discovery extension (unknown-keys; read by discovery/gate-check) ---
schema: discovery-brief
schema_version: 1
feeds: [charter, requirements]   # customer → [charter, requirements]; engineer → [system-assessment, tech-selection]
interview:
  frame: customer                # customer | engineer
  sessions:                      # provenance: ROLES, not names (by default)
    - participant_role: product-owner
      date: 2026-07-14
      medium: sync               # sync | async | self (solo mode)
coverage:                        # required set by frame, see §4
  goals: covered                 # covered | partial | missing
  # ... other frame keys
  gate_passed: false             # see formula §4; linter verifies against computed
open_questions: 2                # number of unclosed Q-NN (not resolved)
blocking_open_questions: 1       # of them blocking: true; gate cannot pass while > 0
conflicts: 1                     # number of X-NN with status: open
traces_to: []                    # upstream: KB prograph-vault, approved customer-brief (for engineer)
---
```

**Mirror rule:** `status`/`approved_by`/`approver` — machine reflection of git state
(git is the source of truth). Linter verifies counters and `gate_passed` against the body
(GC-10/GC-11).

---

## 2. Body — sections, ID conventions and lintable format

| Prefix | Section | Req. (customer) | Req. (engineer) | Traceability |
|---|---|:---:|:---:|---|
| `G-NN` | Goals | ✅ | — | — |
| `P-NN` | Personas / stakeholders | ✅ | ○ | — |
| `J-NN` | Jobs-to-be-done | ✅ | — | → G |
| `FR-NN` | Functional requirements (MoSCoW) | ✅ | — | → ≥1 G/J |
| `NFR-NN` | Non-functionals (category + measurable goal: number or `Q-NN` research) | ✅ | ○ | → G/CON |
| `CON-NN` | Constraints | ✅ | ✅ | — |
| `M-NN` | Success metrics (measurable: baseline → target, value — number or `Q-NN` research) | ✅ | — | → ≥1 G |
| `OUT-NN` | Out of scope / non-goals | ✅ | ○ | — |
| `S-NN` | System Assessment (current systems/data) | — | ✅ | — |
| `IF-NN` | Interfaces/contracts of existing systems | — | ✅ | → S |
| `AP-NN` | Architectural preferences/constraints | — | ✅ | → S/CON |
| `RK-NN` | Risks (tacit knowledge) | ○ | ✅ | — |
| `Q-NN` | Open questions | ✅ | ✅ | — |
| `X-NN` | Stakeholder conflicts | ✅ | ✅ | — |

✅ required · ○ optional · — not for this frame.

**Record format (normative — the linter depends on it):**

- Record = either a bullet `- **G-01** text`, or a heading `#### FR-01: Title`.
  Record metadata — lines of its block (until the next record/heading).
- Bold ID — **only for definitions**. References to IDs (including upstream brief
  requirements in the feasibility section of the engineer frame) are written without bold:
  `FR-01`, not `**FR-01**`.
- Traceability: `` `traces: [G-01, J-02]` `` — on the record heading line or inside the
  block.
- `FR`: line `**Priority**: 🔴 Must | 🟠 Should | 🟡 Could | ⚪ Won't` and line
  `**Acceptance**: …`. `NFR`: line `**Acceptance**: …` or `**Target**: …`
  (Priority for NFR is optional); recommended `**Category**: perf|safety|security|…`.
- `FR`/`NFR`/`M` (v1.2): optional line `**Preference**: "…"` — stakeholder's words
  verbatim; Acceptance/Target — compiler's translation. A value that does not yet exist
  is written as a reference to an open `Q-NN` research item (without bold: "no worse
  than the value from Q-03"); such a `Q` — `owner_role: analyst|engineer`,
  `blocking: false`.
- `Q-NN`: `` `owner_role: <role>` `` and `` `blocking: true|false` ``; a closed question
  is marked `` `resolved: true` `` (and not counted in counters).
- `X-NN`: `` `status: open|resolved` ``; recommended `` `target: FR-02` `` — which
  requirement the conflict points to (mandatory for feasibility conflicts of the engineer
  frame).
- `NFR` (v1.3, customer — mandatory): `**Category**: perf|cost|safety|security|compliance|…`
  (multiple — comma-separated). Goal of category `perf`/`cost` — number with unit
  ("p95 under 2s", "500 requests/day", "$300/month") or reference to `Q-NN` research
  (GC-20). "Number with unit" is checked by the linter heuristically (a digit followed
  by a word or symbol `₽ $ € £ % °`): "3 suppliers" will pass, the unit meaning is left
  for review. Customer brief must have at least one `NFR` of category `perf` (latency,
  volume) and one of category `cost` (budget).
- Owners (v1.3, customer): `` `owns: process|data|quality|operations` `` (comma-
  separated) on a `P` record — the named owner; on an open `Q` — owner not yet named,
  question is open. Each of the four domains is closed by at least one record (GC-21).
- **Translation table** (v1.3, customer): section `## Translation table` — markdown table
  with six columns in this order:

  ```
  | Stakeholder's words | Category | Constraint | Assumption | Confirms | Date |
  |---|---|---|---|---|---|
  | "Should work instantly" | cost (стоить) | NFR-01 | "instantly" = p95 under 2s | product-owner | 2026-12-01 |
  | "It shouldn't touch anything" | not-do (не делать) | NFR-02 | — | — | — |
  ```

  Words — verbatim, non-empty. Category ∈ {`делать` (do), `не делать` (not do),
  `стоить` (cost), `доказывать` (prove), `данные` (data), `приёмка` (acceptance),
  `эксплуатация` (operations), `передача` (handover)}; the first four are mandatory
  (≥1 row each). Constraint — ≥1 ID of an existing `FR`/`NFR`/`CON`/`OUT` record
  (without bold). Assumption — `—` if the constraint follows directly from the words;
  otherwise it must have a confirmer (role) and a date `YYYY-MM-DD`.

  *Note: category values are Russian-language protocol strings checked literally by
  `gate_check.py`.*

---

## 3. Frame profiles (data, not code)

| | **customer** | **engineer** |
|---|---|---|
| Who | customer / user / product-owner | engineer / employee who knows current systems |
| Space | problem-space | solution-space |
| Question bank | `frames/customer.md` | `frames/engineer.md` |
| Produces | Charter (BR) + Requirements draft (FRD) | System Assessment (0b) + input to Tech Selection (0a) |
| `feeds` | `[charter, requirements]` | `[system-assessment, tech-selection]` |
| Approves (`owner_role`) | product | architect |
| Precondition | — | customer-brief with `status: approved` in `traces_to` |
| Anti-pattern (prohibition) | don't ask about architecture | don't reassemble goals — read the customer-brief |
| Discovery outcome (v1.3) | `## Translation table` + `owns:` owners (GC-18…GC-21) | — |

---

## 4. Coverage-gate

Required set of `coverage:` block keys by frame:

| customer (required) | customer (optional) | engineer (required) |
|---|---|---|
| `goals` (G), `personas` (P), `jobs` (J), `functions` (FR), `nfr` (NFR), `constraints` (CON), `success_metrics` (M), `out_of_scope` (OUT) | `risks` (RK) | `systems` (S), `interfaces` (IF), `constraints` (CON), `arch_preferences` (AP), `risks` (RK), `feasibility_review` (pass through upstream-brief FRs) |

Formula (computed by linter; frontmatter value must match):

```
gate_passed = ( all required frame keys = covered, and their sections non-empty )
            AND ( each FR traces to an existing G/J )
            AND ( blocking_open_questions == 0 )
```

- `covered` = section exists, non-empty, closes the topic checklist; `partial` = exists
  but checklist not closed; `missing` = absent.
- Optional keys (`risks` for customer) with value `partial`/`missing` do NOT fail the
  gate.
- `Q` with `blocking: false` do not fail the gate — this is a legitimate deferral to
  governance.
- `X` with `status: open` do not fail the gate by themselves, but a feasibility conflict
  of the engineer frame with `target:` on a customer-brief increments
  `blocking_open_questions` **of the customer-brief** (reconciliation loop) — and fails
  its gate.

Meaning: the agent physically cannot "submit" a leaky or suggestively assembled brief —
the linter cuts before human review.

---

## 5. Linter `gate_check.py` rules (normative registry)

| ID | Level | Rule |
|---|---|---|
| GC-01 | error | frontmatter parses; `schema: discovery-brief`; `schema_version: 1` |
| GC-02 | error | SpecMeta core: `spec_stage: discovery`, `status`, `generated_by`, `generated_at` non-empty |
| GC-03 | error | `interview.frame ∈ {customer, engineer}`; `sessions` non-empty; each session has `participant_role` |
| GC-04 | error | `coverage` contains all required frame keys; values ∈ {covered, partial, missing} |
| GC-05 | error | key `covered` ⇒ section non-empty (≥1 ID); empty section with `covered` — a lie in the data |
| GC-06 | error | each `FR-NN` has `traces` → ≥1 **existing** `G/J` |
| GC-07 | error | each `M-NN` → ≥1 existing `G` |
| GC-08 | error | each `FR` has `Priority` + `Acceptance`; each `NFR` — `Acceptance`/`Target` |
| GC-09 | error | each `Q-NN`: `owner_role` + `blocking`; each `X-NN`: `status ∈ {open, resolved}` |
| GC-10 | error | frontmatter counters = body facts (`open_questions`, `blocking_open_questions`, `conflicts`) |
| GC-11 | error | `gate_passed` in frontmatter = computed by formula §4 |
| GC-12 | error/warning | engineer: `traces_to` non-empty (error); found upstream-brief — `status: approved` (error); upstream not found ⇒ warning (non-resolving paths caught by GC-16) |
| GC-13 | error | engineer: each `IF` → existing `S`; each `AP` → `S`/`CON` |
| GC-14 | warning | customer: `S/IF/AP` records in a customer-brief — solution-space leaked into problem-space |
| GC-15 | error | `validation` mirrors the linter: `pass` allowed only at 0 errors; 0 errors with `pending`/empty — stale mirror |
| GC-16 | error | each path element of `traces_to` (`*.md`) resolves relative to the brief or its git repo root |
| GC-17 | error/warning | each reference to `Q-NN` in `FR`/`NFR`/`M` record resolves to a `Q` record in the brief (error); reference to `Q` with `resolved: true` — warning: substitute the found value |
| GC-18 | error | customer: section `## Translation table` exists and non-empty; each row has six columns, stakeholder words non-empty, category from vocabulary, constraint references existing `FR`/`NFR`/`CON`/`OUT`; assumption has a confirmer and date `YYYY-MM-DD` |
| GC-19 | error | customer: translation table has ≥1 row of each required category (`делать`, `не делать`, `стоить`, `доказывать`) |
| GC-20 | error | customer: each `NFR` has `**Category**`; ≥1 `NFR` of category `perf` and ≥1 of category `cost`; their goal — a number with a unit before or after it (record ID digits don't count) or a reference to `Q-NN` |
| GC-21 | error | customer: each domain `process`, `data`, `quality`, `operations` is closed by `owns:` on a `P` record or an open (not `resolved`) `Q` |

---

## 6. Golden fixtures

References live in `tests/fixtures/` of this repo (sample approach — C2
`spec_meta_contract_v1.md`): `customer_good.md`, `customer_approved.md`,
`engineer_good.md` — pass the linter; `bad_*.md` — each breaks exactly one GC-NN rule
and is named after it. CI runs `gate_check.py` against all.

Round-trip through SpecMeta (unknown-keys are not lost/do not break `meta_from_dict`) —
responsibility of the spec-runner side of the C2 contract; only the compatibility
requirement is recorded here (§1).

---

*Sources:* `_cowork_output/decisions/2026-07-13-adr-discovery-interview-agent.md`,
`_cowork_output/contracts/2026-07-13-discovery-brief-contract-v0.1.md` (draft),
`spec-runner/src/spec_runner/spec.py` (SpecMeta v1, `meta_from_dict`),
`_cowork_output/spec-runner-c2-specmeta-contract/spec/` (REQ-401/402),
`spec-runner/spec/FORMAT.md` (FRD-style), [[project-spec-governance-layer]].
