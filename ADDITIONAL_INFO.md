# devtools — full reference (English)

Workspace tooling for the AI-orchestrators ecosystem. Lives as a sibling repository in
`all_ai_orchestrators/`; all tools operate over the **parent** directory (the workspace)
and are strictly READ-ONLY toward other repos — any changes go to them only through PRs.

History: extracted from `_cowork_output/devtools/` (2026-07-10) so that tooling is
versioned and travels to other machines together with the projects
(`_cowork_output/` is a dev-scratch of one machine; clones do not have it).

## Contents

| Tool | Purpose |
|---|---|
| `repos.sh` | polyrepo wrapper: status / fetch / pull / dirty / branches / bootstrap / exec. Repo list — auto-discovery from `*/.git` |
| `Makefile` | aliases: `make morning` (fetch+status+inbox), `make drift`, `make conformance`, etc. |
| `check-contract-drift.sh` | diff of vendored contracts between repos (obs.py, report_benchmark schema) |
| `check-agent-id-conformance.py` | ADR-ECO-003 invariants: SSOT agents-catalog ↔ arbiter ↔ Maestro |
| `check-graph-registry-drift.py` | prograph graph (derived) ↔ integration-map registry (authored); allowlist for file/runtime links |
| `check-plan-fields.py` | `@blocked_by` graph across `TODO.md` of all repos + ownership/movement totals and matrix (`make plan-check`). **Thin wrapper over the `plan-fields` package** — grammar/parsing/resolution from the package; **requires `uv` + Python 3.12** (see below) |
| `inbox.py` | incoming cross-repo requests: open issues with label `inbox` + acceptance output from `TODO.md` of the target repo (ADR-ECO-006); item parsing — shared package `plan-fields`, so `uv` + Python 3.12 as in `check-plan-fields.py`; `make inbox` |
| `todo_context.py` | context-pack for ONE `TODO.md` item: the line and its indented body, `goal`/`notes` epic from `epics.toml`, neighbors via `@blocked_by`, warnings about a path that one open item builds on and another removes, docs named by the item or referencing its `@id`, repo rules, and (with `--issues`) the original inbox issue. Each source reports `read`/`absent`/`not_queried`/`error`; unread sources are listed in `unknown_sources`; `execute_allowed` is computed from FOUND content (a written requirement, with a threshold), not from source state — state answers "did we look", not "is there a requirement". Parsing and graph — `plan-fields` package, so `uv` + Python 3.12; `make todo-context ARGS='--repo <r> --id <id>'` |
| `todo_worker.py` | runs ONE `TODO.md` item on top of `todo_context.py`: `--mode plan` reads and suggests, `--mode execute` edits the checkout and runs tests — only when `execute_allowed` from the pack, otherwise refuses with code 4 and prints the reason. No publish phases by design (no commit/push/PR/merge); result — structured JSON in `out/todo/<repo>/<id>/`, not in the target repo. Harness — built-in `codex`, as in `issue_worker.py`; `make todo-work ARGS='--repo <r> --id <id>'` |
| `issue_console.py` | TUI of all open issues: date, inbox/acceptance, initiator, type, grouping and launch of selected issues in separate `tmux` sessions. Acceptance — via `plan-fields` package, so `uv` + Python 3.12 as in `check-plan-fields.py`; `make issues` |
| `discover_models.py` | model discovery for providers (ADR-ECO-003a): report + Plane-1 TOML for PR |
| `discovery/` | offline manifests of observed models |
| `governance/` | behaviour-spec pipeline: stage A — steward pin + characterization, merge_gate (ADR-ECO-011 × safety steward axes), prospective stale-adapter, bundle_state; stage B — `runner.py` (step machine S0–S8), `console_model.py` (read-only view-model), `console.py` (behaviour console TUI, see below); `design_guard.py` — pure DSL Q requirements/design parser (architectural question resolutions) and coverage, no git/filesystem; `acceptance_guard.py` — pure AC-DSL acceptance-node parser (QA acceptance criteria) and Must-requirement coverage of FR/NFR input set, no git/filesystem; `decomposition_guard.py` — pure DT-grammar decomposition-node parser (tech-lead breakdown of design into tasks) and graph invariants (BEH surjection, single-owner, verify contract, acyclicity, group sinks), no git/filesystem; `spec_loop.py` — operator button `make spec-loop SUBJECT='…' REPO=…`: one command drives a workstream through the whole pipeline, stopping at every human boundary (bundle-PR merge, tasks-spec approval); merge-authority is strictly human, resume finds a run by (repo, subject), ambiguities are fail-closed; `task_bridge.py` — draft tasks.md spec from a merged bundle as a PR to the owner repo (`make behaviour-tasks ARGS='--run-id …'`; approve — human); on a full DAG (with acceptance and decomposition) — 1 DT = 1 task via `render_tasks_dt`; legacy bundles delivered via `--legacy-bundle=3/4/5` with the EXACT actual bundle composition; `--approve-node <node-id>` puts a node of the active DAG up for approval as a candidate PR, then after the human merge of that PR records the signature as a finalizing PR — this is the ONLY road for a node into `approved` (§I12); wave mode (spec 2026-09-22): nodes are approved as authoring proceeds — five candidate PRs by DAG level (W1 charter … W4 design+acceptance as one claim, W5 decomposition); spec: docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md; tests: `uv run --frozen --group governance pytest tests/test_governance_*.py` |
| `all-orchestrators.code-workspace` | VSCode workspace |

## Quick start

```bash
cd devtools
make morning     # fetch + summary across all repos + inbox scan (daily ritual)
make dirty       # only repos with uncommitted changes
make drift       # vendored-contract drift
make conformance # agent-id catalog ↔ consumers
make graph-drift # prograph graph ↔ integration-map
make inbox       # cross-repo requests: received and not yet accepted
make issues      # fleet issue TUI (space — select, g — group, enter — launch)
```

### Issue console (first TUI slice)

`make issues` requires authorized `gh`, `tmux` and `uv` (acceptance column is
resolved via the `plan-fields` package, as in `check-plan-fields.py` — see below).
By default selected issues are launched in safe `plan` mode:
a separate Codex worker (`issue_worker.py`) only analyzes the issue and writes a
structured result per JSON Schema to `out/issues/<repo>/<number>/result.json`
(in `devtools/`, not in the target repo).
The `x` key switches to `execute` mode; in that mode the worker can change files
and run tests, but deliberately does not commit, push, PR, or merge. These
publish phases will be added after fixing acceptance criteria and review for each
type. Decision (`accept`/`reject`) — a deterministic policy before calling Codex:
internal initiator → accept, external → reject; the model can only raise
`needs_human`, not flip the policy.

Keys: `space` — select, `g` — cycle `date → repo → author → date`, `j/k` or
arrows — navigate, `enter` — a separate tmux session for the issue (repeat on an
already-running one — suggests attach), `b` — send selected issues to the
behaviour pipeline (`governance/runner.py` S0–S8: tmux session
`beh-issue-<repo>-<n>`, subject from title + `repo#N`, ws-id `WS-<repo>-<N>`,
target — local clone; internal initiator only, external — human triage first),
`q` — quit. Acceptance column: `A`/`N`/`U`/`-` = accepted / not-accepted /
unverifiable / n/a (n/a — issue without label `inbox`). `*` after the initiator
login = internal (affects the worker policy gate: internal → accept, external → reject).

For CI and diagnostics there is a non-terminal mode:

```bash
uv run --frozen python issue_console.py --json
uv run --frozen python issue_console.py --input issues.json --json  # fully offline
```

Type is first determined without AI by labels/title/body. Ambiguity stays
`unknown`, not guessed; when launched a separate `issue_worker.py` returns a
structured result (`decision`, `kind`, `todo`, `next_step`, `changed_files`),
not free text.

The `--classify-ai` flag classifies remaining `unknown` items in a batch via codex
(`issue_classify.py`): answers are cached in `out/issue-kind-cache.json` by
key `owner/repo#number@updatedAt`, applied only at confidence ≥ 0.75, the cache
evolves as issues are updated. Without the flag Codex is not needed — the console
and `--json`/`--input` are fully offline. `--internal <login>` (repeatable flag)
**replaces** the default set of internal initiators `{andrei-shtanakov, ai-prosto}`
entirely, not augments it.

## `plan-check`: shared parser, Python 3.12

`check-plan-fields.py` no longer carries its own `TODO.md` parser — the single
implementation of the plan-fields contract lives in the **`plan-fields`** package
(ADR-ECO-005 PF-7). The script keeps only its own: workspace discovery, severity
policy and output format; parsing, link resolution and graph diagnostics come from
the package (`parse_fleet`/`check_fleet` — canonical graph by `@id`;
`check_legacy_fleet` — transitional legacy `<repo>#<slug>` graph for not-yet-`@id`
items, tagged `[legacy source: no @id]`).

**Compat-gate (important):** the package requires **Python 3.12**, so it is pinned
as a dependency, and THIS script runs only via `uv`:

```bash
make plan-check                      # = uv run --frozen python check-plan-fields.py ...
uv run --frozen python check-plan-fields.py --root .. \
    --manifest ../ai-orchestrators-workspace/workspace-manifest.toml
```

Other devtools scripts stay on **stdlib / Python 3.11** and do not touch the
package env — only `plan-check` moved. `pyproject.toml` + `uv.lock` pin the
package to an **immutable dispatcher commit** (git+subdirectory, not a workspace
path), so the build is reproducible and `uv run --frozen --offline` works after
the first `uv sync`. A pin bump is a separate PR. If the script is run with an
interpreter that lacks the package — it says so honestly and exits (code 2), not
silently does nothing.

Behavior changes from the previous version (same 17 warnings and exit code on
the current fleet): legacy findings are tagged `[legacy source: no @id]` and are
always warnings (a stale legacy blocker no longer fails the build — without stable
identity that's not an error; a canonical stale by `@id` — does fail); the manifest
is now the authority for repo existence, so "no TODO / not cloned" are clarified to
`REPO-UNKNOWN` (plan defect) / `UNRESOLVABLE` / `NO-TODO`; coverage adds an `@id`
counter (backlog PF-2B), plus a line `canonical: N resolved @id edge(s)`.

**`DT-BLOCKER-CYCLE` (error, fleet mode only).** A cycle in the `@blocked_by` graph
is a deadlock: every participant waits for another, nobody can start, and there is
no valid reading of such a configuration. The rule lives in devtools, not in the
common package, because a cycle is a property of the **assembled fleet graph**: half
of a cycle is not visible from its own repo, and 2026-08-22 a mutual atp-platform ↔
maestro wait passed both own checks and was caught by hand in an open PR, one merge
away from main. The finding unit is the entire strongly connected component, not a
single back-edge: inside it every participant waits for every other transitively,
and naming one edge would understate the amount stuck. Participants are sorted, so
the same graph always renders the same way.

ADR-ECO-005a separates two independent axes. Ownership is published as
`human-owned | repo-owned | self-owned | TBD | missing | invalid-owner |
unknown-repo-owner`; movement — as `actionable | waiting-by-trigger |
waiting-by-blocker | stale-condition | malformed-condition`. `plan-check` prints
both totals and the full ownership × movement matrix. Each open line falls into
exactly one cell, including lines without `@id`; a trigger or blocker never becomes
an owner. On conflicting conditions fail-closed priority:
`malformed-condition` → `stale-condition` → blocker → trigger → actionable.
`self-owned` — `@owner:repo:<own repo>` (devtools#381): the item has not been
transferred to any external principal, and each such item also shows up as a
`PF-OWNER-REPO-SELF` warning with the `todo://` address.

## Behaviour runner (governance)

`governance/runner.py` — step machine S0–S8 of the behaviour-spec pipeline (stage B;
stage A — the governance core in the table above). The full chain of authored nodes —
six: charter → requirements → behaviour-spec → design → acceptance → decomposition;
each node's S4 gate has its own pure guard (`design_guard.py`, `acceptance_guard.py`,
`decomposition_guard.py` — all three in the table above). The CLI wrapper builds
`RealOps` (the single point of external effects: git/gh/codex/gate-check) and prints a
human-readable dump of `RunState` after each command:

```bash
make behaviour-run ARGS="start --subject '...' --repo alpha --repo-slug owner/alpha \
    --ws-id WS-1 --target-dir /path/to/alpha"
make behaviour-run ARGS="resume --run-id WS-1-a1b2c3"
make behaviour-run ARGS="verify --parent WS-1-a1b2c3 --run-id WS-1-a1b2c3-fix"
make behaviour-run ARGS="status --run-id WS-1-a1b2c3"
# = uv run --frozen --group governance python -m governance.runner ...
```

`--bundle-dir` defaults to `workstreams/<ws-id>/spec`, `--run-id` defaults to
`<ws-id>-<3 random bytes hex>`. Runs live outside the target repo's worktree, under
`devtools/out/governance-runs/<run-id>/run.json` (write-ahead log, spec §4) — not
committed, not published.

`--author-backend codex|disp` (default `codex`) selects how the behaviour-spec node
is authored: `codex` (default, `ops.author`) or `disp` (opt-in, `ops.author_disp`,
polished document) — the only entry point to the disp cycle. charter/requirements are
always authored with `codex` regardless of the value; the switch affects only
behaviour-spec (B2 Task 2).

`REPO` — `git_dir` from the fleet manifest (`ai-orchestrators-workspace/
workspace-manifest.toml`). Live-acceptance targets outside the fleet (currently
`spec-loop-sandbox`) are listed in `contracts/acceptance-targets/v1/targets.toml`
(authority-root; the target must be public and pass the stop-valve —
opt-in probe `DEVTOOLS_TARGETS_PROBE=1`) and are used only if the repo is not
in the manifest and the manifest itself was read without errors; the origin of the
target checkout is verified the same way as for the fleet.

A ready discovery-brief can be used as a source input for a new workstream:

```bash
make spec-loop SUBJECT="Published workflow app" REPO=alpha \
  ARGS="--brief /path/to/brief.md"
```

A `customer` brief is itself the source of FR/NFR. For an `engineer` brief its
`traces_to` must name exactly one portable relative path to an `approved customer`
brief; both files land byte-for-byte in the bundle. Source files are accepted only
as UTF-8 with LF: CR/CRLF is stripped before authoring so that eol-normalization
in the target Git cannot change the immutable blob. The source layer lives under
`workstreams/<ws-id>/spec/00-discovery/` (in the S3 commit added with `git add -f`
one by one and verified by blob in HEAD — the target's ignore rules don't lose it),
pinned to charter, and enters the `content_anchor`.

E1 accepts an already-released brief and does not start the discovery interview.
The Need stage (E2) is started with `--need`, when no ready brief exists yet —
instead of a brief input, mutually exclusive with `--brief`:

```bash
make spec-loop SUBJECT="Published workflow app" REPO=alpha \
  ARGS="--need --frame customer --stakeholder po"
```

`--frame customer|engineer` is required with `--need`, `--stakeholder <role>` —
declaration of the real stakeholder (not verified, but without it the stage doesn't
start). The `engineer` frame requires `--traces-to <customer-brief.md>` —
a brief signed by a human merge of the brief-PR (`make brief-propose` →
`make human-merge` → `make brief-approve`, the last prints the ready command), and
`--approval-pr <brief-PR>`; provenance and signing policy are verified from forge
facts (spec need-stage §11). The command starts the discovery interview, the run
parks in permanent status `waiting_interview` — the bundle branch and target repo
worktree are not created yet — and prints the exact reply command of the form
`discovery answer --session <id> --role <role> --file answer.yaml`.
The stakeholder answers with THAT command outside spec-loop, then the operator
repeats the button with the same `--run-id`.

Today S7 (merge_gate) on any run goes to `waiting_human_merge`: per the vendored
copy of the steward policy (`contracts/steward-actor-policy/v1/`)
`agent_merge_allowed=false`, and `ai-prosto` is not in `agent_identities` —
this is a policy fact, not a runner bug. Enabling agent merge is a steward decision
(policy change + pin bump of the vendored copy in this repo), not a `runner.py` change.

### Behaviour console (TUI)

`make behaviour-console` launches `governance/console.py` — a read-only TUI over
finished run journals from `devtools/out/governance-runs/`
(`governance.console_model`, Task 3): the module itself does not write `run.json`
and does not start the pipeline.

Keys: `enter` — open the detail of the selected run on a separate screen
(ops log, findings, verdict reason, bundle slice; `q`/`escape` — back);
`r` — resume the selected run; `v` — verify (only for a row in status
`merged_unverified` — on any other status the status line explains the refusal,
TUI doesn't crash); `q` — quit the console.

**Without TUI:** non-TTY (stdin/stdout not a terminal — CI, pipe) without `--json`
gives a plain table; `--json` prints the run list as JSON on ANY terminal (TTY or
not); `--run-id <id>` prints the detail of one run (`detail_to_json(run_detail(<id>))`)
and also does not start TUI:

```bash
make behaviour-console ARGS="--json"          # all runs as JSON
make behaviour-console ARGS="--run-id <id>"   # detail of one run
```

## Fleet agent

This repo is the home of the **fleet agent** (observes fleet state and acts only
through specs/PRs); the role constitution — in `CLAUDE.md`. Boundaries: dispatcher
watches, Robin answers, steward gates specs, the fleet agent manages.

Fleet check pipeline:

```
make snapshot      # github-checker snapshot → JSON (git + PRs/issues/alerts)
make fleet-report  # the same + fleet_report.py → markdown report
```

The `skills/fleet-check/` skill (install: copy to `.claude/skills/`) runs the full
cycle: snapshot → report → PR to `prograph-vault/derived/fleet/`.

## DarkFactory for colleagues

Easy test-mode setup on your own Mac or Linux and repo: `sh install.sh`, then
`dfl init-repo` and `dfl run`. Step-by-step guide, including what is switched off
in test mode: [docs/darkfactory-for-colleagues.md](docs/darkfactory-for-colleagues.md).
`install.sh` also installs the `darkfactory` skill (`~/.claude/skills/`): the same
path through a conversation in Claude Code Desktop.

### Personal project

`dfl run --subject '…'` first asks: "What kind of project is this?" — personal
(for yourself, possibly with a close circle) or enterprise. Answer by number.
Without a terminal the question is not asked and enterprise is assumed; personal
path explicitly: `--track personal` (or `--track enterprise`).

On the personal path the agent leads a free conversation: asks about the goal, who
and how will use it, what matters and what doesn't; notices contradictions in
answers and asks again. No more than 20 questions. At the end it retells the brief
as a summary and asks "Is this right?" — your "yes" is the approval. The brief
contains: goals, functions, context and a "To clarify" list (what remained unclear).

Then the agent works on its own: writes the design and task breakdown, checks each
(edge-check) and fixes findings itself; asks you a question only when a substantive
decision is needed, always with options. The brief, design and tasks go into a
spec-PR, which the agent merges itself (in test mode). Then spec-runner implements
the tasks and opens the final PR — you merge it, that's the only human action.
You can follow progress via `dfl log`, and spec-runner work via `spec-runner tui`
in the project directory. The enterprise path is unchanged.

Multiple personal projects in one repo: `dfl run --subject '<topic>'` continues
the run on that topic, `dfl run` without a topic — the last one. Abandon a personal
run — `dfl abandon` (with `--subject` — the run on that topic): the run directory
moves to `out/personal-runs-abandoned/<time>/` (reversible); remove open PRs, the
run branch and bundle files in the repo yourself.

### Review pause on a stage

By default `dfl` goes through stages on its own. To see the result of a stage before
the pipeline continues, enable the pause. Personal path stages: brief, design,
decomposition; enterprise: charter, requirements, behaviour spec, design, acceptance,
decomposition.

Enable: `dfl run --review design,decomposition` (names: `brief`, `charter`,
`requirements`, `behaviour-spec`, `design`, `acceptance`, `decomposition`),
`--review all` — all path stages, `--review none` — no pauses. A stage of the other
path (`brief` on enterprise, `charter` on personal) in the flag — refusal with the
list of valid ones; in config — silently does nothing (the config is shared). The
choice is fixed at run start; a different `--review` on resume — refusal (abandon
first). Same in config: `[review] pause_after = ["design"]`; flag overrides config.

What you see: "stage ready and passed review", a `file://` link to the file, a hint.
"next", "yes", "ok" or "1" (as the whole line) — go ahead. Otherwise write remarks
in your own words up to an empty line; `/stop` — pause.

After remarks the agent rewrites the file, edge-check runs again, the pause shows
again. If a rewrite removes an item, asks with number and name: "Delete D-02 —
'CSV export of reports'? 1. delete · 2. keep" (without a name — start of the item
text); if it removes a Must — "Remove Must from FR-01 — '…'?"; if it otherwise
changes an item with a review finding — "Accept change to FR-02 — '…'?". On the
enterprise path remarks are processed before the stage PR and listed in its
description. Without a terminal remarks and the answer to the deletion question are
taken by `dfl reply` (see "`dfl pending` and `dfl reply`" below), including remarks
to the personal-path brief (see "Personal path without terminal"). Remarks are only
accepted from the `claude` author; with another author the pause is not passed,
`dfl` only shows links.

### Implementation progress

While spec-runner runs the tasks, `dfl run` shows each event as a new line and the
last line as a live timer for the current task:

```
▶ TASK-004 "find command" — started
✓ TASK-004 done · 18:42
↻ TASK-005 "reliability threshold" — attempt 2
  TASK-005 · 5 of 16 · 03:17
```

The timer runs from the start of the current attempt while the runner process is
alive; at the end — `implementation: done N of M · time` (done before a stop also
counts). Source — the spec-runner state file (`.executor-*state.db`, read-only) and
the run's `tasks.md`. Without a terminal (output to file) and on `-vvv` there is no
live line, event lines remain. If the state file hasn't appeared in 30 s — one line
`progress unavailable: no <path>`. Details are still available via
`spec-runner tui --spec-prefix=<ws>-` from the project directory.

### Manual checks at end of run

`kind: manual` checks are not run by the pipeline. So before "pipeline done"
`dfl` asks about each one (both paths, test and strict alike):

```
review code from PR #12: gh pr checkout 12 (back: git switch -)
Manual check BEH-39 (TASK-018): "reliability threshold NFR-01 ≥ 9/10"
steps: docs/reliability-baseline.md
1. done · 2. not done · 3. accept with caveat
```

The run code lives in the PR branch — the `dfl` working directory doesn't switch,
and before the merge there is old code (and no step file). So before the questions
`dfl` hints how to switch (a merged PR — "review on the updated base (git pull)"),
and if the PR code is not in the `HEAD` history of the working directory (head of
an open PR, merge commit of a merged one — any merge method) — warns
"⚠ PR code not in working directory …". Doesn't block; forge didn't respond —
no warning. In `dfl pending` the hint is a "link:" line (#806).

"With caveat" asks for the caveat text; "not done" — an optional comment and opens
an issue in the project repo (no labels; one per check). Answers go in one comment
on the code PR, and the final line names the unfinished: `…; manual checks — not
done: 1 (BEH-39 → issue #24)`. This doesn't block the merge. The answer is final:
if the goal is later achieved — close the issue, `dfl status -v` will show "closed
— done later". While answers are not given, the pipeline is not done (a new topic
in the repo won't start); `/stop` — answer later, `dfl run` asks only the remaining
ones; without a terminal `dfl` stops with a hint. Runs started before this feature
are not asked.

Without a terminal the question is visible in `dfl pending`, the answer —
`dfl reply --id <id> (--text … | --file …)`, then `dfl run`.

### `dfl pending` and `dfl reply`

Accepted: `review` — "next" (on design and decomposition also remarks in words;
personal-path brief — only "next"); `remarks-confirm` (delete/remove/accept change)
— `1`/"yes"/the question word (delete, remove, accept) or `2`/"keep"/"no";
`edge` — option number, "own: …", "disagree: <why>"; `manual` — as above. The answer
is validated immediately. Resume does not repeat what was paid for: stage rewrite,
edge-check processing and a pending round are saved. A manual edit of the stage file
resets the rewrite; a manual edit of a node while an edge-check question is waiting
resets the processing on the personal path, and in enterprise it's caught by the
re-verification after the rewrite.

### Enterprise interview without terminal (#766)

`dfl run` puts the question in `dfl pending` one at a time — `interview-question`
(discovery question), `interview-topup` (top-up of an uncovered topic after a
partial end) and `interview-repair` (brief check findings: GC-08, GC-13, GC-05)
and prints a "waiting for answer" line with the question text (the terminal prompt
`dfl answer --file` is not on this path). In `dfl pending --json` the `data` field
carries `prompt` for the answer breakdown, topic coverage (`coverage`) and findings
(`findings`). A substantive answer — by skill breakdown: `dfl answer --items f.json
--id <id>` (`{"text": …, "items": […]}`, validated by `dfl`); "skip" and the
GC-05 feasibility verdict ("yes" or what's wrong in words) — `dfl reply`, then
`dfl run`. `dfl interview --json` — question, coverage, findings and readiness data.

In the customer frame `interview-repair` also fixes contract-of-brief v1.3 findings
(GC-18…GC-21, #813): NFR category (`category:NFR-NN`), process, data, quality and
operations owner (`owner:<domain>`) and confirming person with assumptions deadline
(`assumptions`) — `dfl reply` with text ("yes" to a category hypothesis; "nobody"/
"unknown" — open question to the analyst); speed and cost expectations (`nfr:perf`,
`nfr:cost`; also "unknown" via `dfl reply`) and the missing translation-table
category (`table:<category>`) — `dfl answer --items`. Translation-table rows from
recorded preferences `dfl run` fills in itself, without a question.

### Personal path without terminal (#766 slice 4)

The interview is conducted by the skill, not `dfl`, and `dfl` makes no paid interview
calls. Skill cycle:
`dfl run` → `dfl pending --json` (question `interview-personal`: topic, path to
`interview.jsonl`, skill's `prompt`, counters) → `dfl note --id <id> --role
agent|human --text '…' [--option '…']` for each reply (agent questions no more
than `MAX_QUESTIONS`, then — "collect the brief") → `dfl brief --id <id> --file
brief.json` (the brief object without a wrapper). Code 1 — the brief has issues
(printed line by line): the skill fixes and resubmits; code 2 — refusal.
`--accept-uncovered` accepts the brief as-is: functions without a criterion and all
review findings go into "To clarify"; the brief is also accepted unconditionally after
the question or review limit is reached.

The accepted brief `dfl` itself turns into a summary "Is this right?"
(`brief-confirm`) — the skill doesn't retell it and doesn't show JSON to the person.
`dfl reply --id <id> --text yes` (or "1"; case and trailing dot don't matter: "Yes.",
"1.") confirms the brief on the next `dfl run`, if the draft still matches the shown
summary (otherwise the brief is collected from scratch); any other text — a
correction: it goes into the journal as "correct: …" and the interview starts again
(`interview-personal` → `dfl brief` → "Is this right?"). A correction must have
words: bare "2", "2.", "correct:" or "fix:" without text `dfl reply` rejects.
The wait line and `dfl pending` on `interview-personal` direct to `dfl note` and
`dfl brief`, not `dfl reply`. The `brief` pause (`--review brief`) also accepts
remarks via `dfl reply`: a remark starts the same cycle, after the confirmed brief
the pause shows again. In a terminal `dfl run` takes the interview for itself and
continues the same journal.

### `--lang en`: personal path in English

`dfl run --lang en` on a new run — questions, screens, agent prompts and artifacts
(brief, design, decomposition, `tasks.md`, PR body) in English.
Language can also be set by `DFL_LANG=en`; `export DFL_LANG=en` also makes `dfl
status` headers English. Priority for a new run: `--lang` → `DFL_LANG` → `ru`.
Language is saved in the run, and on resume commands (`dfl run`, `dfl reply`,
`dfl pending`) always follow the run's language — flag and env do not change it
(divergence — a warning line). An invalid value — refusal with code 2. Runs without
a language field are Russian, Russian output is unchanged.
Enterprise runs `--lang`/`DFL_LANG` don't affect: they are always in Russian
(English only for refusals and hints before the run starts).

English answer words are accepted in both modes: `next`/`yes`/`ok`/`done`,
`remove`/`drop`/`accept`/`keep`, `own:`/`disagree:`, `/stop`, `skip`/`don't know`,
`fix:`, manual check verdicts `passed`/`failed`/`passed with caveat`.

Not yet translated: enterprise path, `--help`, documentation, spec-runner's own
output, a few rare error branches.

## DarkFactory config (`config.toml`)

Accounts, gh profiles and policy source are taken from
`$XDG_CONFIG_HOME/darkfactory/config.toml` (default
`~/.config/darkfactory/config.toml`); no hard-coded values or fallbacks:
no file or key — refusal with the file name and key. Sample with owner values —
`templates/darkfactory/config.strict.example.toml` (the code doesn't read it).

- Keys: `schema = "darkfactory-config/v1"`, `mode`, `[accounts]` (`human`, `agent`,
  `human_gh_config_dir`, `agent_gh_config_dir`), `[policy]` (`repo`, `ref`, `path`),
  `[workspace] root`, `[harness]` (`author`, `model`), optionally `[app]`.
- Modes: `strict` — `[policy]` required, gh profile directories only from the list in
  `governance/secret_dirs.py`, human and agent profiles differ; `test` —
  `[policy]` optional, no directory restrictions.
- Policy source always from `contracts/approval-policy-source/v1/source.env`;
  `[policy]` in config, if set, must match it.
- Priority: environment variables (`REVIEW_LOGIN`, `REVIEW_GH_CONFIG_DIR`, ...)
  override config.
- `human-merge.sh` always merges from `accounts.human_gh_config_dir` (overridden by
  `HUMAN_GH_CONFIG_DIR`); the operator's set `GH_CONFIG_DIR` is not used.
- Host setup (owner action, before merging a PR that reads the config):
  `mkdir -p ~/.config/darkfactory && cp templates/darkfactory/config.strict.example.toml ~/.config/darkfactory/config.toml`,
  check: `python3 -I governance/df_config.py get accounts.agent` prints `ai-prosto`.
  Scripts reading accounts from config (`review-pr.sh`, `df_cfg`) without a file stop
  at "no config"; policy source does not require config. The host's system `python3`
  must be ≥ 3.11 (otherwise refusal with the version name). The guard
  `tests/test_no_owner_identities.py` prevents literal owner identities from returning
  to the code.

## DarkFactory installation: stage 1

The `df/` package (spec `docs/superpowers/specs/2026-10-13-df-installer-design.md` §3,
plan `docs/superpowers/plans/2026-10-16-df-installer-stage1.md`) installs the
`darkfactory` command on the host and a profile release from the umbrella manifest.
Stage 1: manifest verification, member lock files and approved CLIs; builder account
`df-build`; build the release as it in `/opt/df/releases/<id>`; root receipt,
verification and activation; administrative Python and command code separate from
the release (`/opt/df/admin-python/`, `/opt/df/admin/<id>/`); model selection
(`models`). Working roles (`df-exec`, `df-review`, `df-publisher`), sudoers and
agent launch are stage 2.

Measured (CI `df-stage1`) on macOS 15 arm64 and Ubuntu 24.04 x86_64; other hosts,
including other Linux releases, have not been measured.
Stage 2 requires classic sudo 1.9 (sudo.ws): sudo-rs (measured: CI runner Ubuntu
26.04) is rejected with an instruction to switch the sudo alternative to sudo.ws
(`sudo update-alternatives --config sudo`); measured on Ubuntu 24.04.

### Preparation

1. Path chains to `/opt/df`, `/etc/df` and `/usr/local/libexec/darkfactory` (each
   directory from `/`, including `/opt`, `/etc`, `/usr/local/libexec`): owned by root,
   no write for group and all, no ACL. Otherwise `darkfactory` refuses and names the
   path. On the standard GitHub Ubuntu 24.04 image `/opt` is writable by group and all
   and has ACL — CI `df-stage1` before install runs `sudo chmod go-w /opt` and
   `sudo setfacl -b /opt`.
2. `git`: on Ubuntu — `sudo apt-get install git` (the minimal image has no `/usr/bin/git`);
   on macOS — Command Line Tools selected by root (below, "macOS: developer directory").
3. `uv` 0.11.23 — a copy in a root-owned directory (below, "Approved CLIs").
4. Python ≥ 3.12 for bootstrap. On Ubuntu 24.04 — the system `/usr/bin/python3` (3.12).
   On macOS the system `/usr/bin/python3` is 3.9; the supported option — Python installed
   by root using the approved uv from step 3 into a root directory outside the release
   tree:

   ```sh
   cd / && sudo -H /usr/local/libexec/darkfactory/bin/uv --no-config python install 3.12.13 \
     --no-bin --install-dir /usr/local/libexec/darkfactory-bootstrap/python
   ```

   Interpreter for bootstrap:
   `/usr/local/libexec/darkfactory-bootstrap/python/cpython-3.12.13-macos-aarch64-none/bin/python3.12`.
5. Checkout of this repo and the full SHA of the umbrella manifest commit.

### First install

```sh
sudo <python-3.12+> -I -B -S <devtools-checkout>/df/bootstrap.py init \
  --manifest-repo andrei-shtanakov/ai-orchestrators-workspace \
  --manifest-sha <manifest-sha> \
  --profile core \
  --cli git=/usr/bin/git \
  --cli tar=/usr/bin/tar \
  --cli uv=/usr/local/libexec/darkfactory/bin/uv
```

Then the command (link `/usr/local/bin/darkfactory` if `/usr/local/bin` passes the
trusted-path policy; otherwise the installer prints the full path
`/opt/df/bin/darkfactory`):

```sh
sudo darkfactory doctor
sudo darkfactory models set <role> --harness claude|codex --model <model>
darkfactory models list
sudo darkfactory install    # re-install from /etc/df/install.toml
```

Bootstrap is only needed before the first activation and for recovery when the command
refuses; with a working command it refuses itself: "use `darkfactory`".

### Approved CLIs

`git`, `tar`, `uv` — root-only paths (spec §3.10): every path component from `/` —
owned by root, no write for group and all, no ACL; native dependencies — only from
system directories. `uv` — a copy of the binary `uv` 0.11.23 (pinned version;
other — refusal) in a root directory. Take the archive from the official release
[0.11.23](https://github.com/astral-sh/uv/releases/tag/0.11.23).

### Stage 1 limitations

- **Damage under incomplete install** (spec §3.8): if an incomplete install already
  switched `current` to a damaged release, `init`, `install` and bootstrap refuse with
  step `damaged` before any host changes.
- **Python release without Tcl/Tk** (owner decision 25.10, spec §3.4): `tkinter`,
  `turtle`, `idlelib` are unavailable to release tools.
- Symlinks on the path to `/opt/df` are not supported (host with `/opt` as a symlink
  is not supported, §3.10).

## DarkFactory installation: stage 2

Four roles — `df-exec`, `df-review`, `df-publisher` and `df-precheck` (stage 2b:
merge pre-check without an App key, spec §4.1) — and their wrappers in
`/opt/df/libexec`; sudoers is set up by `darkfactory roles setup` on top of a working
stage-1 install. It requires an approved `openssl` (JWT signing by the publisher,
spec §3.7): stage 1 install doesn't have it, and `roles setup` refuses before any
change. First set the path, then configure roles:

```sh
sudo darkfactory cli set openssl /usr/bin/openssl
sudo darkfactory roles setup
```

### GitHub accounts: `setup-agent`

The machine user and the product App are created by a human (spec §4.3); root sets
the credentials:

```sh
sudo darkfactory setup-agent app-key --app-id <N> --file <App .pem key>
sudo darkfactory setup-agent machine-token --file <file with machine user token>
```

### Launch roles: `darkfactory launch`, `darkfactory run`

- `darkfactory launch df-exec check|check-github`, `darkfactory launch df-review check` —
  no `sudo`: the command itself does `chdir("/")`, closes descriptors and runs
  `sudo -n -u <role> /opt/df/libexec/df-launch <role> <operation>`.
- `darkfactory run start --product <id>` and `darkfactory run resume <run_id>` —
  also no `sudo` before the command.
- Direct `sudo /opt/df/libexec/…` **is not supported**: on macOS `sudo` opens the
  caller's working directory as root before any `df` code (spec §4.2).

## DarkFactory installation: stage 3a (trust)

The trust source is connected by `darkfactory setup-trust` (spec §6.2) in two phases.
Perimeter check — by a human **without** `sudo`, with a temporary fine-grained PAT
read-only on two trust repos (PAT read from terminal without echo or from stdin, never
stored); writing the binding — root:

```sh
darkfactory setup-trust check --templates
darkfactory setup-trust check --policy-repo-id <approval-policy id> --trust-repo-id <df-trust id> --trust-branch main --out ~/setup-trust-report.json
sudo darkfactory setup-trust write --policy-repo-id <approval-policy id> --trust-repo-id <df-trust id> --trust-branch main --report ~/setup-trust-report.json --report-digest <digest from check> --history-token-file <token file>
```
