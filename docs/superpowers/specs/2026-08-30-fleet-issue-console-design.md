# Fleet issue console — PR-1 design (TUI viewer + worker launch)

Date: 2026-08-30. Status: approved by owner (brainstorming session), ready for planning.

## Context and place in the decomposition

The larger goal is a fleet inbox orchestrator: view all issues across workspace repositories,
group them, mark them, and launch processing of each in its own terminal through the pipeline
"acceptance → type → (document/research/code/fix) → review → merge". Decomposition accepted by owner:

1. **fleet issue console (this document, PR-1)** — TUI viewer + launch of
   isolated workers without publish phases.
2. issue-runner — single-issue pipeline with publish (TODO/PR/review/merge);
   prerequisite — ecosystem config and DarkFactory policy.
3. fanout/spaces — partially enters PR-1 (tmux launch).
4. Automation by type (research → discovery/…, code → spec-runner/maestro)
   — separate designs later; in PR-1 types give only route/attribute.

DarkFactory policy (owner decision 2026-08-30): by default the agent does the merge,
human merge is a configurable option (subproject or ecosystem level via shared config). Not
implemented in PR-1 (worker does not publish); the amendment to the constitution
(ADR in prograph-vault + mirror in CLAUDE.md) is a separate task. Until the amendment
is accepted the old rule "human does the merge" applies.

Codebase: uncommitted draft `issue_console.py` / `issue_worker.py`
(+ `make issues`, README section, `tests/test_issue_console.py`) accepted
by owner as the base; stack — **curses/stdlib**, not Textual (the web layer will
arrive later via dispatcher GUI, so TUI stays terminal; devtools pyproject exists
only for the plan-fields pin, no new dependencies are added).

## Components

### issue_console.py — TUI (curses, stdlib)

- Collection: `gh search issues` by owner (all open), then **filter to fleet**:
  only issues of repositories discovered by `discover_repos(--root)` are shown
  (dynamic from local clones, not workspace-manifest — the viewer needs repos
  outside the manifest too). A local clone both determines table composition
  and enables worker launch. `inbox` is a column-attribute (label present or not).
  `updatedAt` is included in the gh query (needed for AI cache).
- Columns: date (createdAt; sorted by it by default, newest on top),
  repo#number, inbox?, acceptance, initiator (+internal/external), kind, title.
- `accepted` — enum, not bool:
  - `accepted` — inbox issue, slug found in a checkbox line in the target repo's TODO.md;
  - `not-accepted` — inbox issue, slug present, not found in TODO.md;
  - `unverifiable` — inbox issue, but no `slug:` in body, no local clone,
    or no TODO.md;
  - `n/a` — non-inbox issue (acceptance not applicable).

  TODO.md parsing — via **shared package `plan-fields`** (`scrape_items`), as in
  `inbox.py`: it is the sole implementation of the acceptance contract; reverting
  to a private regex is not allowed. Consequence for the "stdlib" claim: TUI code is
  stdlib, but the acceptance subsystem depends on the already-pinned plan-fields,
  so the console is launched via `uv run --frozen` (make target `issues`
  changes from `python3` to `uv run --frozen python`).
- Type classification (`document | research | code | fix | unknown`):
  deterministic word heuristic (ambiguity → `unknown`);
  AI reclassification — only with flag `--classify-ai` (see issue_classify).
- Internal initiators: default `{andrei-shtanakov, ai-prosto}`; flag
  `--internal` (list of logins) **replaces** the default set entirely, not supplements it.
  Ecosystem config — subproject 2.
- TUI: group by repo/initiator (`g`), navigation (`j/k`/arrows), select
  (`space`), worker mode (`x`: plan↔execute), launch selected (`enter`),
  quit (`q`). Non-TUI mode `--json` for CI/diagnostics.
- Side effects: console **never writes to target repositories**;
  allowed local effects — tmux sessions and cache/result artifacts inside
  `devtools/out/`.
- tmux: session name `issue-<repo>-<number>`; if session already exists —
  do not launch a second one, show a message with the attach command
  `tmux attach -t <session>`. Missing tmux/gh — readable error.

### issue_worker.py — single-issue handler

- Launched by the console in a tmux session, cwd = target repo directory
  (execution workspace — target repository).
- Modes: `plan` (default) — read-only analysis; `execute` — may edit files
  and run tests, but **without** commit/push/PR/merge (publish — subproject 2).
- Safety gate: `execute` for an external initiator is forcibly downgraded to
  `plan` **at the worker level**, regardless of TUI arguments
  (enforced by test).
- **Policy gate `decision`:** internal/external policy is deterministic and
  computed **in code before invoking Codex**: internal initiator → `accept`,
  external → `reject`. LLM cannot override this decision; the model provides analysis
  (`kind`, `summary`, `todo`, `next_step`) and may raise `needs_human`
  on incomplete data — but cannot flip accept↔reject.
- Result — JSON per schema
  `{decision: accept|reject|needs_human, kind, summary, todo, next_step,
  changed_files}` — written to
  `devtools/out/issues/<repo>/<number>/result.json` (NOT to the target repo root:
  its working tree is not polluted). The path is passed to the worker by the console
  as an explicit absolute `--output-root` (from the target repo's cwd, `devtools/out`
  is otherwise not reliably locatable). `out/` — in `.gitignore`.

### issue_classify.py — AI reclassification (new, small)

- Input: issues with `kind=unknown`; backend — `codex exec` with JSON response schema.
- Response format per item: `{"repo": "...", "number": N, "kind": "...",
  "confidence": 0.0–1.0}` (repo required — batch across fleet).
- Threshold: `confidence < 0.75` → type remains `unknown`.
- Cache: `out/issue-kind-cache.json`, key `owner/repo#number@updatedAt`
  (repo normalized as `owner/name` — collision protection for multiple owners;
  updated updatedAt → reclassify).
  Atomic write (temp file + rename); corrupted cache does not break
  the console — ignored and overwritten.
- Unavailable codex → types remain `unknown`, console continues.
  Without `--classify-ai` Codex access is not needed (gh network always needed for
  loading issues); fully offline mode is `--input <json> --json`.

## Quality and PR-1 standards

- Python ≥3.12; no new third-party dependencies (TUI — stdlib/curses;
  acceptance — already-pinned plan-fields via `uv run --frozen`); types,
  docstrings on public APIs, line length 88.
- PR-1 checks: `py_compile`, `uv run --frozen pytest`, existing
  make targets. **ruff not introduced** — not an established standard of this repo;
  adding ruff to dev-deps + config — separate decision outside PR-1.
- Logic extracted from curses loop into pure functions (including `sort_issues()`,
  `group_key()`), TUI loop not run in CI.

## Tests (acceptance)

- Classifier heuristic: one case per type + `unknown` on ambiguity.
- Acceptance enum: all four values against fixture TODO.md / issue bodies.
- Sort/grouping: `sort_issues()`, `group_key()`.
- `--json` mode for CI.
- AI cache: new issue without cache → AI call; unchanged updatedAt → cache
  hit (AI not called); changed updatedAt → reclassify;
  broken cache/unavailable codex → `unknown`, console works.
- tmux: duplicate session not launched, `tmux attach -t <...>` shown.
- Fleet filter: issue from a repository with no local clone under `--root`
  does not appear in the table.
- Worker: result schema is valid; result path is
  `<output-root>/issues/<repo>/<number>/result.json`; external initiator +
  `execute` effectively gets read-only (`plan`); `decision` computed by
  policy before Codex (internal → accept, external → reject), LLM cannot
  flip it — only raise `needs_human`.

## Formatting

TODO.md item `@id:fleet-issue-console`, branch `feat/fleet-issue-console`,
one PR. Review — terminal run `review-pr.sh` from ai-prosto; merge —
human (until DarkFactory amendment is accepted).
