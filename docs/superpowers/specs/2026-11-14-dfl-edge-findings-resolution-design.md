# dfl: resolving semantic check findings — design

Date: 2026-11-14. Status: draft awaiting owner approval.
Related: devtools#757 (findings on screen, PR #758), #759 (blockers separate
from recommendations), #728 (edge-check convergence).

## 1. Why

A person in `dfl` is a customer, not a spec editor. Currently, when
semantic verification (edge-check) returns a node written by an agent, `dfl`
stops and says: "fix the file yourself". A live run of
`sdd-runner` on 13–14.11 stopped this way twice (W2 requirements, W3
behaviour-spec), each time due to one major finding against the agent's text.
Owner: "it feels like I'm taking a driving test at a primitive system".

Goal: findings against agent text are fixed by the agent; the person is only asked about
things requiring a substantive decision — with a question and options; disagreement
with a finding is also a valid answer.

## 2. How it works now (code facts)

- Wave: node authoring → commit → gate → `_step_edge` → candidate-PR
  (`governance/runner.py`). Edge-check `FAIL` → `stopped_review`, finding
  lines — `out/governance-runs/<run>/edge-findings.txt`, full edge records —
  `edge-check/w<N>/*.json` (`rule_id`, `class`, `statement`,
  `location`).
- `FAIL` is caused only by blocking classes (`blocker`, `major`) and an item without
  findings / `insufficient`; `minor` — recommendations (`edge_check.check.decide`,
  since #730).
- `resume` from `stopped_review` resets `commit/gate-candidate/edge`
  for the current wave; the author is not called again — waiting for a manual file fix
  in the target checkout.
- Node author (`ops.author` → `author_launch.launch_author`) receives in the
  prompt only the node format (`_AUTHOR_DSL`), but not the edge rules against which
  it's then checked (`contracts/edge-check/v1/rules/*.yaml`,
  `subject_role` = node kind). Hence the main class of findings: the author didn't know
  about R1 "each goal G is covered or explicitly rejected" and referenced brief ids
  that don't exist in the basis.

## 3. Goals

**G1. Prevention.** The node author gets in the prompt the rules of all edges where
their node is `subject_role`: the text of `items` items and the requirement to reference only
ids of basis nodes (`basis_roles`). Source — the same rule files, without paraphrasing. Applied both
to the first authoring and to rewriting (G2).

**G2. Resolution on stop.** `dfl run` on a run in `stopped_review` with findings
(not an instrument failure) doesn't print "fix the file", but conducts resolution:

1. **Sorting.** Agent call without tools (like interview answer layout
   in `lite/structure.py`): input — findings, node text, basis texts;
   output — JSON for each blocking finding:
   - `fix` — a fix without a substantive decision (missing trace,
     non-verifiable formulation, reference to a foreign id, extra field);
   - `decision` — a customer choice is needed: a question in plain words, 2–3
     options with the consequence of each, one marked as recommended.
   Recommendations (`minor`) don't go into sorting and aren't fixed (§6 item 2).
2. **Questions to the person** — only for `decision`, one at a time, in interview
   conversation style: option number, "own: …", "disagree: <why>",
   "skip" (= stop, run stays as now). Before questions, one line: "will fix myself: N findings; questions for you: M". No
   `decision` — no questions, go directly to step 3.
3. **Rewriting.** Author call through the same `launch_author` boundary
   (in `test` — plain claude process, call directory, transcript, one file
   transfer): prompt = node author prompt (G1) + current node text +
   findings + person's decisions verbatim. Only the stopped
   node's file is written; approved nodes above are not touched.
4. **Repeat check** — with the same `dfl run` call: normal `resume`
   (commit, gate, edge-check for the current wave).

**G3. Disagreement.** "Disagree: <reason>" for a finding causes rewriting to insert
an explicit record "Customer decision: … Reason: …" in the node
at the location the finding relates to. Edge rules accept this (R1 "explicitly
rejects with a named reason"), and the reviewer sees the decision in the node text. Additionally,
decisions are written to the run journal `edge-decisions.jsonl` (finding, question,
answer, round) — for audit and to avoid asking the same thing on the next round.

**G4. Limit.** No more than 2 rounds of "rewrite → check" per wave per single
`dfl run`. Not converged — stop with an honest summary: what remains, which findings
repeat (a #728 indicator), and the choice: `dfl run` (another round), manual fix,
`dfl abandon`. Each round — paid calls (sorting, rewriting,
check); their count is printed.

## 4. Non-goals

- Not changing edge rules, `decide()` and severity policy.
- In `strict` the person can't accept a node against a blocking finding; in
  `test` — only with explicit acceptance and a record (§6 item 1).
- Not touching discovery (interview questions — a separate issue in discovery).
- Bundle gate stop (`stopped_gate`) and edge-check instrument failure — as now
  (#758): there's nothing for the person to decide there.

## 5. Anti-goals

- Agent "fixes" by weakening content to pass the reviewer: removes a requirement,
  lowers Must, removes a scenario. Any such change — only as `decision` with a question
  to the person; the rewriting prompt prohibits this, and `dfl` checks before/after: a
  disappeared `FR/NFR/BEH/…` id or a `Priority` downgrade without a person's decision —
  rewriting is rejected, stop.
- Silent changes: the person sees what was fixed (one line per finding at
  level 1, summary at level 0, diff — `dfl log`).
- Infinite paid rounds (G4).

## 6. Owner decisions (14.11)

1. **Disagreement that the reviewer won't accept.** In `test` the person can
   accept a node against a blocking finding: offered when the finding with the
   same key (§9 item 3) returned after "disagree", and at the round limit.
   Acceptance is written to the run journal and visible in the report and in the
   candidate-PR body; wave verdict — `OVERRIDE`, not `PASS`. In `strict` — no.
2. **Recommendations (`minor`)** the agent doesn't fix; they remain visible on screen.
   (Clarifies §3 G2 item 1: "fixes along the way" is removed.)
3. **Limit** — 2 rounds of "rewrite → check" per wave per call.

## 7. Constraints

- Package `lite/` and `governance/ops.py` — outside authority-root;
  `governance/author_launch.py` — authority-root: use as-is, don't
  change (rewriting — new `make_prompt`, boundary unchanged).
- Don't touch neighbor repos.
- Output — per clean `dfl` output rules (levels 0–3,
  `docs/darkfactory-for-colleagues.md` "How much dfl prints to screen").
- Mode `test` (lite). Strict — outside scope.
- Each agent call — through existing points (`lite.structure` agent without
  tools; `launch_author` for file writing).

## 8. Left for the implementer

Sorting JSON schema, module names (`lite/edge_resolve.py` — suggestion),
output line wording, where in `dfl run` the resolution is embedded (before
`spec_loop.main` on `stopped_review`), test set (substituted agent,
person and runner, like in `tests/test_lite_gate_repair.py`).

## 9. Design author's decisions (implementability check, 14.11)

Questions from a fresh reader, resolved without the owner; the owner may challenge.

1. **Finding cause in an approved node above** (reference to an id that doesn't
   exist in the basis; a goal not in the basis). This is `decision` with
   options inside the stopped node: remove the reference, reject with
   reason, reference a basis id. Reopening the node above (`--reopen`)
   is not offered in v1: if no option works, "skip" — stop, as now.
2. **Before/after check.** Node id — headers `#### <ID>` (same parsing as
   `ops.bundle_node_index`), priority — line `**Priority**:` under it.
   Each `decision` option in the sorting response declares its effects
   (`removes: [ids]`, `downgrades: [ids]`); the option chosen by the person authorizes them.
   Everything else disappearing id or `Must` downgrade → rewriting rejection. Nodes without `Priority` verified only by id.
3. **"Same" finding between rounds** — key `(node, edge, rule_id)`.
   Decisions from previous rounds go into the next round's sorting: a finding
   with a recorded decision by key is not asked again, and repeat of a blocking finding
   with the same key two rounds in a row — a non-convergence indicator in the G4 summary.
4. **Multiple nodes in a wave (W4: design + acceptance)** — findings
   grouped by file from `location`; rewriting — per call per file;
   round and check — per wave. Finding without a resolvable file — no resolution,
   stop as now. Nodes written by the person are resolved the same way.
5. **Manual fixes.** The rewriting base — the current file in the checkout (with
   the person's fixes if any). Before rewriting, a copy of the file is
   saved to the run directory; rewriting rejected by the check restores the copy.
6. **Without a terminal** (`stdin` not tty) — no resolution, previous stop with
   findings (like interview conversation failure without tty).
7. **Interrupted resolution.** Person's answers are written to `edge-decisions.jsonl`
   immediately; sorting is cached by hash (findings file + node text). A round
   counts only on a completed rewriting.
8. **`FAIL` without findings / `insufficient`** — like instrument failure (§4): no
   resolution, message from #758.
