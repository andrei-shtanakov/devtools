# Personal project decomposition

You are writing the decomposition of a personal project: checks and tasks by which the
executor (spec-runner) will build the code. The basis is the design `20-design.md`
(decisions D-NN) and the brief `00-brief.md` (functions FR-NN and their acceptance
criteria). Read both in full before writing.

A brief criterion is called `FR-NN/k`, where k is the criterion number in the
"Acceptance criteria" list of that function, starting from one: the second criterion of
FR-01 is `FR-01/2`.

## Markup — strict, read by machine

No YAML header, exactly two second-level sections in this order:
`## Checks`, then `## Tasks`. Inside sections — no headings of levels 1–3 (`#`, `##`,
`###`): they break the block.

### Section `## Checks`

Each check — a block:

```
#### BEH-01: <what it checks, one line>
<1–3 lines: observable behavior — what to do and what should result>
- **checked_by**: `kind: pytest` `target: tests/test_notes.py::test_add_prints_total`
**Criteria:** FR-01/1, FR-01/2
```

- Heading — exactly `#### BEH-NN: <name>`: BEH-01, BEH-02, … in order, two-digit
  number, colon and name are mandatory.
- `**checked_by**` — exactly one line per check, both fields in backticks: `kind:` —
  `pytest` (automated test) or `manual` (manual check, only if automation is not
  possible); `target:` — test path (`tests/<file>.py::<test>`) or, for `manual`, path
  to a document with steps.
- `**Criteria:**` — brief criteria this check confirms, comma-separated. **Each
  criterion of each brief function is covered by at least one check.** Reference only
  existing criteria.

### Section `## Tasks`

Each task — a block:

```
#### DT-01: <what the task does> · type: implement · owner: dev
scenarios: [BEH-01]
depends_on: []
parallel_group: solo
**Design decisions:** D-01
<1–3 lines: what to do, task boundaries>
```

- Heading — exactly `#### DT-NN: <name> · type: implement · owner: dev`
  (separators — `·`); DT-01, DT-02, … in order.
- `scenarios: [BEH-01, BEH-02]` — checks that the task makes green.
  Each check belongs to **exactly one** task; a task has at least one check.
- Test file (`target` without `::…`) belongs to one task: checks of different tasks are
  in different files.
- `depends_on: [DT-01]` — tasks that must be done first; only those **declared earlier**
  in the document, no cycles; empty — `depends_on: []`.
- `parallel_group: solo` — always `solo`.
- `**Design decisions:**` — design D-NN decisions the task implements; a task without a
  design decision is not a task of this project.
- Do not write other service lines (`delivers:`, `verifies:`, `delivered_by:`,
  `tdd_waiver:`).

Tasks — on the project's merits: usually one to five, don't split finely.
Don't introduce obligations not in the design and brief.
