---
spec_stage: tasks
status: draft
owner_role: stream-owner
version: 1
generated_by: fleet-agent
generated_at: "<YYYY-MM-DDTHH:MM:SS±HH:MM>"
source_prompt_version: ""
validation: ""
approved_by: ""
---

<!--
  tasks.md spec template for spec-runner — the fleet agent's bridge to execution.
  Format: spec-runner/spec/FORMAT.md (authority). Skill: skills/spec-bridge/.

  Fill rules:
  - File is placed via PR in the OWNER REPO of the changes as spec/<prefix->tasks.md
    (--spec-prefix isolates from the repo's main tasks.md).
  - Frontmatter above makes the spec managed: status: draft is NOT executed with
    spec_governance strict until a human moves it to approved — this is the gate
    "agent proposes, human approves".
  - Provenance is mandatory: each task is traceable to its source — a self-review
    cluster (robin var/selfreview/YYYY-MM-DD.md), a fleet report finding
    (prograph-vault derived/fleet/...), or a gaps.jsonl entry.
  - Checklist items start at column 0 (indent = item is silently ignored by the parser!).
  - Task IDs are unique within the file; dependencies have no cycles.
  - `generated_at` — with offset (`±HH:MM`/`Z`), not naive: compared against the
    tz-aware `approved_at` of spec-runner (devtools#157) — a naive timestamp gives
    an undefined comparison.
-->

## Milestone 1: <brief goal name>

<!-- 1-3 sentences: what problem the spec closes and where it came from.
     Example: "Self-review cluster 2026-07-17: zero_retrieval × temporal, 4 failures —
     the recent_changes sensor doesn't see <source>". -->

### TASK-001: <imperative task name>
P1 | TODO   Est: 1d

<What to do and why — 1-3 sentences. Mandatory provenance line:>
Source: <prograph-vault/derived/fleet/fleet-...md | robin var/selfreview/....md cluster N | gaps.jsonl entry>

**Checklist:**
- [ ] <specific verifiable step>
- [ ] <tests: which test proves it is done>
- [ ] <doc/CLAUDE.md updated if behaviour is externally visible>

**Traces to:** [REQ-001]

### TASK-002: <next task>
P2 | TODO   Est: 0.5d

<description>
Source: <provenance>

**Checklist:**
- [ ] <step>

**Depends on:** [TASK-001]

<!-- verify-first (delivered WS-spec-runner-367): a verification task carries
     `**Mode:** verify_first` and `**Verifies:** <selector>[, <selector>…]`
     (exact keys — regexes MODE/VERIFIES in spec-runner task.py;
     value with underscore). -->
