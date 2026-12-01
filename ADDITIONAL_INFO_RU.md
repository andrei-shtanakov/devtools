# devtools

Workspace tooling for the AI orchestrators ecosystem. Lives as a neighboring repository in
the root `all_ai_orchestrators/`; all tools operate on the **parent**
directory (workspace) and are strictly READ-ONLY with respect to other repos —
any changes go to them only through PRs.

History: extracted from `_cowork_output/devtools/` (2026-07-10), so that tooling
is versioned and can be moved to other machines along with the projects
(`_cowork_output/` — dev-scratch of a single machine, clones do not have it).

## Composition

| Tool | Purpose |
|---|---|
| `repos.sh` | polyrepo wrapper: status / fetch / pull / dirty / branches / bootstrap / exec. Repo list — autodiscovery via `*/.git` |
| `Makefile` | aliases: `make morning` (fetch+status+inbox), `make drift`, `make conformance` and others. |
| `check-contract-drift.sh` | diff of vendored contracts between repos (obs.py, report_benchmark schema) |
| `check-agent-id-conformance.py` | ADR-ECO-003 invariants: SSOT agents-catalog ↔ arbiter ↔ Maestro |
| `check-graph-registry-drift.py` | prograph graph (derived) ↔ integration map registry (authored); allowlist for file/runtime connections |
| `check-plan-fields.py` | `@blocked_by` graph between `TODO.md` of all repos + ownership/movement totals and matrix (`make plan-check`). **Thin wrapper over the `plan-fields` package** — grammar/parsing/resolution from the package; **requires `uv` + Python 3.12** (see below) |
| `inbox.py` | incoming cross-repo requests: open issues with label `inbox` + acceptance output from `TODO.md` of the target repo (ADR-ECO-006); item parsing — common `plan-fields` package, so `uv` + Python 3.12, like `check-plan-fields.py`; `make inbox` |
| `todo_context.py` | context-pack for ONE `TODO.md` item: the line and its indented body, `goal`/`notes` epic from `epics.toml`, neighbors via `@blocked_by`, warnings about a path that one open item builds on and another removes, docs named by the item or referencing its `@id`, repo rules and (via `--issues`) the original inbox issue. Each source reports `read`/`absent`/`not_queried`/`error`, unread ones are listed in `unknown_sources`; `execute_allowed` is computed from FOUND content (a written requirement, with a threshold), not from source state — state answers "did we look", not "is there a requirement". Parsing and graph — `plan-fields` package, so `uv` + Python 3.12; `make todo-context ARGS='--repo <r> --id <id>'` |
| `todo_worker.py` | run of ONE `TODO.md` item on top of `todo_context.py` pack: `--mode plan` reads and suggests, `--mode execute` edits the checkout and runs tests — and only when the pack's `execute_allowed`, otherwise refusal with code 4 and printing the reason. No publish phases by design (no commit/push/PR/merge), result — structured JSON in `out/todo/<repo>/<id>/`, not in the target repo. Harness — built-in `codex`, like in `issue_worker.py`; `make todo-work ARGS='--repo <r> --id <id>'` |
| `issue_console.py` | TUI of all open issues: date, inbox/acceptance, initiator, type, grouping and launching selected issues in separate `tmux` sessions. Acceptance — via `plan-fields` package, so `uv` + Python 3.12, like `check-plan-fields.py`; `make issues` |
| `discover_models.py` | provider model discovery (ADR-ECO-003a): report + Plane-1 TOML for PR |
| `discovery/` | offline manifests of observed models |
| `governance/` | behaviour-spec pipeline: stage A — steward pin + characterization, merge_gate (ADR-ECO-011 × safety steward axes), prospective stale-adapter, bundle_state; stage B — `runner.py` (step machine S0–S8), `console_model.py` (read-only view-model), `console.py` (behaviour console TUI, see below); `design_guard.py` — pure DSL Q requirements/design parser (architectural question resolutions) and coverage, without git/filesystem; `acceptance_guard.py` — pure AC-DSL acceptance-node parser (qa acceptance criteria) and coverage of Must requirements FR/NFR from the behaviour/requirements input set, without git/filesystem; `decomposition_guard.py` — pure DT-grammar decomposition-node parser (tech-lead breakdown of design into tasks) and graph invariants (BEH surjection, single-owner, verify-contract, acyclicity, group sinks), without git/filesystem; `spec_loop.py` — operator button `make spec-loop SUBJECT='…' REPO=…`: one command drives the workstream through the entire pipeline, stopping at each human boundary (merge bundle-PR, approve tasks-spec); merge-authority is hardcoded human, repeat finds the run by (repo, subject), ambiguities — fail-closed; `task_bridge.py` — draft tasks.md-spec from a merged bundle via PR to the owner repo (`make behaviour-tasks ARGS='--run-id …'`; approve — human), on a full DAG (with acceptance and decomposition) — 1 DT = 1 task via `render_tasks_dt`; legacy bundles delivered via `--legacy-bundle=3` (charter→requirements→behaviour-spec, without design/acceptance/decomposition), `--legacy-bundle=4` (+ design, without acceptance/decomposition) or `--legacy-bundle=5` (+ decomposition, but without acceptance — bundle before the acceptance node rollout, decomposition pins only design) with the EXACT actual bundle composition; `--approve-node <node-id>` puts a node of the active DAG up for approval via candidate-PR, and after the human merge of that PR records the signature with a finalizing PR — this is the ONLY path for a node to reach `approved` (§I12); wave mode (`make spec-loop … ARGS='--waves'`, `make behaviour-run ARGS='start --authoring waves …'`; spec `docs/superpowers/specs/2026-09-22-sequential-node-approval-design.md`): nodes are approved during authoring — five candidate-PRs by DAG level (W1 charter … W4 design+acceptance in one request, W5 decomposition), the wave request carries the bytes of the wave branch (`source_sha`), edge-check (`governance/edge_check/`, coordinator + publication adapter) is mandatory at each wave and published as a candidate evidence-commit and approving review, finalize is merged by the agent on resume, `make behaviour-run ARGS='reopen --run-id … --node <node>'` reopens a node and leads `stale` lower levels through re-approval by base; console shows the wave and per-wave ops; sequence per node: candidate-PR → its merge by a human from the allowlist (this is the signing act; CAVEAT: while the allowlist source is controlled by the executor — the value is read from the launching process environment — independent authorization is NOT guaranteed, the check is defense-in-depth, `@id:approver-policy-trusted-source`) → `--approve-node` again, and if the finalize-PR has no active approving review yet — refusal with the named step (`review-pr.sh <pr>`, free scope-attestation for a provably prose PR) and repeat `--approve-node`, continuing THE SAME finalize-PR, and the working order for a new workstream is now: generate DAG → approve nodes topologically (`--approve-node`) → deliver; delivery only CHECKS approval and places no signatures, so its refusal on a fresh bundle is normal; `--supersede` re-publishes the tasks-spec as a new revision (`tasks-deliver-v<N>`) after upstream correction instead of mutating the delivered v1, `--abandon-revision <n>` (together with mandatory `--reason`) moves an incomplete re-publication revision to terminal `abandoned`, and `--replace-revision <n>` (only together with `--supersede` and the same `--reason`) withdraws an UNMERGED proposal of a completed revision: the new revision carries `replaces_revision`/`replaces_pr`/`replacement_reason`, the PR of the withdrawn one is closed by the internal crash-safe mechanism, its branch is deleted after the new PR is created — the record of the withdrawn revision is not mutated, and a merged PR is never withdrawn. Spec: docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md. Tests: `uv run --frozen --group governance pytest tests/test_governance_*.py` |
| `all-orchestrators.code-workspace` | VSCode workspace |

## Quick Start

```bash
cd devtools
make morning     # fetch + summary across all repos + inbox scan (morning ritual)
make dirty       # only repos with uncommitted changes
make drift       # drift in vendored contracts
make conformance # agent-id catalog ↔ consumers
make graph-drift # prograph graph ↔ integration map
make inbox       # cross-repo requests: what arrived and what hasn't been accepted yet
make issues      # fleet issue TUI (space — select, g — group, enter — launch)
```

### Issue console (first TUI slice)

`make issues` requires authorized `gh`, `tmux` and `uv` (acceptance column
is resolved via `plan-fields` package, like `check-plan-fields.py` — see below).
By default, selected issues are launched in safe mode `plan`:
a separate Codex worker (`issue_worker.py`) only analyzes the issue and writes
a structured result per JSON Schema to
`out/issues/<repo>/<number>/result.json` (in `devtools/`, not in the target repo).
Key `x` switches mode to `execute`; in that mode the worker can change files and
run tests, but deliberately does not commit, push, PR or merge. These
publish-phases will be added after acceptance criteria and review are fixed
for each type. Decision (`accept`/`reject`) — a deterministic policy before
calling Codex: internal initiator → accept, external → reject; the model can
only raise `needs_human`, not flip the policy.

Keys: `space` — select, `g` — cycle `date → repo → author → date`, `j/k` or
arrows — navigation, `enter` — separate tmux session per issue (repeat on an already
running one — shows attach hint), `b` — send selected issues to the
behaviour pipeline (`governance/runner.py` S0–S8: tmux session
`beh-issue-<repo>-<n>`, subject from title + `repo#N`, ws-id
`WS-<repo>-<N>`, target — local clone; internal initiator only,
external — human triage first), `q` — quit. Acceptance column in the list:
`A`/`N`/`U`/`-` = accepted / not-accepted / unverifiable / n/a (n/a — issue without
`inbox` label). `*` after initiator login = internal (affects the worker's policy gate:
internal → accept, external → reject).
For CI and diagnostics there is a non-terminal mode:

```bash
uv run --frozen python issue_console.py --json
uv run --frozen python issue_console.py --input issues.json --json  # fully offline
```

Type is first determined without AI based on labels/title/body. Ambiguity stays
`unknown`, not guessed; when launched a separate `issue_worker.py` returns
a structured result (`decision`, `kind`, `todo`, `next_step`,
`changed_files`), not free text.

Flag `--classify-ai` additionally classifies remaining `unknown` entries in batch via codex
(`issue_classify.py`): responses are cached in `out/issue-kind-cache.json` by key
`owner/repo#number@updatedAt`, applied only when confidence ≥ 0.75, cache
evolves as issues are updated. Without the flag Codex is not needed — console
and `--json`/`--input` are fully offline. `--internal <login>` (repeatable flag)
**replaces** the default set of internal initiators `{andrei-shtanakov,
ai-prosto}` entirely, not appends to it.

## `plan-check`: common parser, Python 3.12

`check-plan-fields.py` no longer carries its own `TODO.md` parser — the single
implementation of the plan-fields contract lives in the **`plan-fields`** package (ADR-ECO-005 PF-7).
The script retains only its own concerns: workspace discovery, severity policy and
output format; it takes parsing, reference resolution and graph diagnostics from the package
(`parse_fleet`/`check_fleet` — canonical graph by `@id`; `check_legacy_fleet` —
transitional legacy `<repo>#<slug>` graph for not-yet-`@id`-tagged items, marked
`[legacy source: no @id]`).

**Compat-gate (important):** the package requires **Python 3.12**, so it is pinned as
a dependency, and THIS script is only run via `uv`:

```bash
make plan-check                      # = uv run --frozen python check-plan-fields.py ...
uv run --frozen python check-plan-fields.py --root .. \
    --manifest ../ai-orchestrators-workspace/workspace-manifest.toml
```

Other devtools scripts remain **stdlib / Python 3.11** and do not touch the package env —
only `plan-check` moved. `pyproject.toml` + `uv.lock` pin the package
to an **immutable dispatcher commit** (git+subdirectory, not a workspace path), so
the build is reproducible and `uv run --frozen --offline` works after the first
`uv sync`. Pin bump — a separate PR. If the script is run with an interpreter without
the package — it will honestly say so and exit (code 2), not silently run empty.

Behavior changes relative to the previous version (same set of 17 warnings and
exit code on the current fleet): legacy findings are marked `[legacy source: no @id]`
and always warning (stale legacy blocker no longer fails the build — without stable
identity this is not an error; canonical stale by `@id` — does fail); manifest is now
the authority for repo existence, so "no TODO / not cloned" is refined to
`REPO-UNKNOWN` (plan defect) / `UNRESOLVABLE` / `NO-TODO`; coverage adds
an `@id` counter (backlog PF-2B), plus a line `canonical: N resolved @id edge(s)`.

**`DT-BLOCKER-CYCLE` (error, fleet mode only).** A cycle in the `@blocked_by` graph —
a deadlock: every participant waits for another, no one can start, and there is no valid
reading of such a configuration. The rule lives in devtools, not in the common package, because
a cycle is a property of the **assembled fleet graph**: half a cycle from one's own repo is not visible,
and on 2026-08-22 mutual waiting atp-platform ↔ maestro passed both individual
checks and was caught by hand in an open PR, one merge before main. The finding unit is
the entire strongly connected component, not a single back edge: within it
every node waits for every other transitively, and naming one edge would understate the scope
of what is stuck. Participants are sorted, so the same graph always renders identically.

ADR-ECO-005a separates two independent axes. Ownership is published as
`human-owned | repo-owned | self-owned | TBD | missing | invalid-owner |
unknown-repo-owner`; movement — as `actionable | waiting-by-trigger |
waiting-by-blocker | stale-condition | malformed-condition`. `plan-check`
prints both totals and the full ownership × movement matrix. Each open
row falls into exactly one cell, including rows without `@id`; a trigger or blocker
never becomes an owner. When conditions conflict, fail-closed priority:
`malformed-condition` → `stale-condition` → blocker → trigger → actionable.
`self-owned` — `@owner:repo:<own repo>` (devtools#381): the item has not been handed over
to any external principal, and each such item is also visible as a warning
`PF-OWNER-REPO-SELF` with a `todo://` address. Self vs external is decided by the package
(`repo_owner_verdicts`) — therefore only for items with `@id`: an item without
`@id` has no verdict, and it is classified by the manifest key, meaning one's own
repo is counted as `repo-owned` there. The undercount is accepted, not hidden: such an item
already carries `PF-ID-MISSING`, and a second identity normalization in devtools —
is exactly what the request asked to move away from.
Owner grammar is not copied into devtools: even for lines without `@id` the
public `plan_fields.parse_owner()` from the immutable pin is used.

## Behaviour runner (governance)

`governance/runner.py` — the step machine S0–S8 of the behaviour-spec pipeline (stage B,
stage A — governance-core above in the table). The full chain of authored nodes —
six: charter → requirements → behaviour-spec → design → acceptance →
decomposition; each node's S4-gate is handled by its own pure guard
(`design_guard.py`, `acceptance_guard.py`, `decomposition_guard.py` — all three
above in the table). The CLI wrapper builds `RealOps`
(the single point of external effects: git/gh/codex/gate-check) and prints
a human-readable dump of `RunState` after each command:

```bash
make behaviour-run ARGS="start --subject '...' --repo alpha --repo-slug owner/alpha \
    --ws-id WS-1 --target-dir /path/to/alpha"
make behaviour-run ARGS="resume --run-id WS-1-a1b2c3"
make behaviour-run ARGS="verify --parent WS-1-a1b2c3 --run-id WS-1-a1b2c3-fix"
make behaviour-run ARGS="status --run-id WS-1-a1b2c3"
# = uv run --frozen --group governance python -m governance.runner ...
```

`--bundle-dir` defaults to `workstreams/<ws-id>/spec`, `--run-id` defaults to
`<ws-id>-<3 random bytes hex>`. Runs live outside the target repo's worktree,
under `devtools/out/governance-runs/<run-id>/run.json`
(write-ahead log, spec §4) — not committed, not published.

`--author-backend codex|disp` (default `codex`) selects what authors
the behaviour-spec node: `codex` (default, `ops.author`) or `disp` (opt-in,
`ops.author_disp`, polishing document) — the single entry point to the
disp cycle. charter/requirements are authored by `codex` regardless of the value;
the switch affects only behaviour-spec (B2 Task 2).

`REPO` — `git_dir` from the fleet manifest (`ai-orchestrators-workspace/
workspace-manifest.toml`). Live acceptance targets outside the fleet (currently — `spec-loop-sandbox`)
are listed in `contracts/acceptance-targets/v1/targets.toml` (authority-root;
the target must be public and pass the stop-valve —
opt-in probe `DEVTOOLS_TARGETS_PROBE=1`) and are picked up only
if the repo is not in the manifest, and the manifest itself was read without errors;
the origin of the target checkout is verified the same way as for the fleet.

A ready discovery-brief can be used as the source-input for a new workstream:

```bash
make spec-loop SUBJECT="Published workflow app" REPO=alpha \
  ARGS="--brief /path/to/brief.md"
```

A `customer` brief is itself the source of FR/NFR. For an `engineer` brief its
`traces_to` must name exactly one portable relative path to an
`approved customer` brief; both files are included byte-for-byte in the bundle. Source files
are accepted only as UTF-8 with LF: CR/CRLF is stripped before authoring so that eol-
normalization in the target Git cannot change the immutable blob. The source layer
lives under `workstreams/<ws-id>/spec/00-discovery/` (in commit S3 it is added
with `git add -f` individually and verified by blob in HEAD — the target's ignore rules don't lose it),
pinned in charter and included
in `content_anchor`. Before author calls the input passes through the vendored discovery
gate; after requirements a separate guard verifies the exact carry-over of each
source FR/NFR and preservation of `Must`.

E1 accepts an already published brief and does not launch a discovery interview. The Need stage (E2)
is started with `--need`, when no ready brief exists yet — instead of a brief
input, mutually exclusive with `--brief`:

```bash
make spec-loop SUBJECT="Published workflow app" REPO=alpha \
  ARGS="--need --frame customer --stakeholder po"
```

`--frame customer|engineer` is required together with `--need`, `--stakeholder
<role>` — a declaration of the actual stakeholder (not a check, but without it the stage
does not start). `engineer` frame requires `--traces-to <customer-brief.md>` —
a brief signed by human merge of brief-PR (`make brief-propose` →
`make human-merge` → `make brief-approve`, the last one prints the ready
command), and `--approval-pr <brief-PR>`; provenance and signing policy are
verified against forge facts (spec need-stage §11). The command launches the discovery interview, the run is parked in
permanent status `waiting_interview` — bundle branch and the target repo's worktree are
not yet created — and prints the exact reply command of the form
`discovery answer --session <id> --role <role> --file answer.yaml`.
The stakeholder replies with THIS command outside spec-loop, then the operator repeats
the button with the same `--run-id`:

```bash
make spec-loop SUBJECT="Published workflow app" REPO=alpha \
  ARGS="--need --frame customer --stakeholder po --run-id <run-id>"
```

The stage stops with status `stopped_interview` in two ways: if
discovery rejected the answer — with a findings file next to the run and a hint
to repeat the answer with `--supersede`; if this is an operational failure of discovery —
a hint to restore the same session. Recovery is available via two
flags, each only in its own situation: `--session <id>` attaches
the session to an orphan (interview started, but `session_id` not yet recorded);
`--new-run --ws-id <fresh-id>` starts a new run and is permitted only
before stage S1 (while the Need stage has not advanced further). Without
`--brief`/`--need` CLI and historical ledgers work via the previous
classic path.

Today S7 (merge_gate) for any run goes to `waiting_human_merge`: according to
the data in the vendored copy of the steward policy (`contracts/steward-actor-policy/v1/`)
`agent_merge_allowed=false`, and `ai-prosto` is not in `agent_identities` —
this is a policy fact, not a runner bug. Enabling agent merge — is a steward decision
(policy edit + pin bump of the vendored copy in this repo), not
an edit to `runner.py`.

### Behaviour console (TUI)

`make behaviour-console` launches `governance/console.py` — a read-only TUI
on top of ready run journals from `devtools/out/governance-runs/`
(`governance.console_model`, Task 3): the module itself does not write `run.json` and does not
launch the pipeline.

Keys: `enter` — open a detail view of the selected run on a separate screen
(ops journal, findings, verdict reason, bundle slice; `q`/`escape` — back);
`r` — resume selected run; `v` — verify (only for a row in
`merged_unverified` status — on any other status the status line explains the refusal,
TUI does not crash); `q` — exit the console.

**Without TUI:** non-TTY (stdin/stdout not a terminal — CI, pipe) without `--json`
gives a regular plain table; `--json` prints the run list as JSON on
ANY terminal (TTY or not); `--run-id <id>` prints the detail of one
run (`detail_to_json(run_detail(<id>))`) and also does not launch TUI:

```bash
make behaviour-console ARGS="--json"          # all runs JSON
make behaviour-console ARGS="--run-id <id>"   # detail of one run
```

`textual` — a heavy optional dependency (uv group `governance`),
imported lazily only inside the interactive TUI branch — both branches
above work without `textual` installed.

**Tmux integration:** `r`/`v` are NOT side-effect-free — they launch `make
behaviour-run` in a separate background tmux session (`tmux new-session -d`):
`r` — session `beh-<run_id>`, `v` — `beh-verify-<parent_run_id>` (name from
the PARENT, not from the freshly generated child id — otherwise a repeated
press of `v` on the same row would launch a second session and create a second
remediation issue on an already-marked parent). A repeat call to an already
running target finds the existing session (exact `=` target, not
prefix match) and shows `tmux attach -t =<session>` hint instead of a new
launch. The session closes itself immediately after `make behaviour-run` (Enter —
close immediately, automatically — no later than 60s of idle): it does not hang forever,
so dedup by name protects only a CURRENTLY RUNNING run, not any ever-launched one — repeated `r`/`v` after
run completion launches a new session, not just an attach.

## Fleet agent

This repo is the home of the fleet agent (observes fleet repo state and acts
only through specs/PR); the role constitution — in `CLAUDE.md`. Boundaries: dispatcher
watches, Robin answers, steward gates specs, fleet-agent manages.
Formal assignment of the role and the writer of `prograph-vault/derived/fleet/` —
via a separate ADR (in progress).

Fleet check pipeline:

    make snapshot      # github-checker snapshot → JSON (git + PRs/issues/alerts)
    make fleet-report  # same + fleet_report.py → markdown report

Skill `skills/fleet-check/` (installation: copy to `.claude/skills/`)
runs the full cycle: snapshot → report → PR to `prograph-vault/derived/fleet/`.

## DarkFactory for colleagues

Easy test-mode setup on your own Mac or Linux and repo: `sh install.sh`, then
`dfl init-repo` and `dfl run`. Step-by-step guide, including what is turned off in test:
[docs/darkfactory-for-colleagues.md](docs/darkfactory-for-colleagues.md).
`install.sh` also installs the `darkfactory` skill (`~/.claude/skills/`): the same path
via conversation in Claude Code Desktop.

### Personal project

`dfl run --subject '…'` first asks: "What kind of project is this?" — personal
(for yourself, possibly with a close circle) or enterprise. Answer by number. Without
a terminal the question is not asked and enterprise is assumed; personal path explicitly:
`--track personal` (or `--track enterprise`).

On the personal path the agent leads a free conversation: asks about the goal, about who and
how it will be used, what is important and what is not; notices contradictions in answers and
asks again. No more than 20 questions. At the end it summarizes the brief and
asks "Is this correct?" — your "yes" is the approval. In the brief: goals, features,
context and an "Unclear" list (what remained ambiguous).

The agent then works on its own: writes the design and task breakdown, checks each
(edge-check) and fixes findings itself; asks you a question only if a substantive
decision is needed, and always with options. Brief, design and tasks go into a spec-PR,
which the agent merges itself (in test mode). Then spec-runner implements the tasks
and opens the final PR — you merge it, that is the only human action.
Progress can be tracked via `dfl log`, and spec-runner work — via
`spec-runner tui` in the project directory. Enterprise path is unchanged.

Multiple personal projects in one repo: `dfl run --subject '<topic>'` continues
the run of that topic, `dfl run` without a topic — the last one. Abandon a personal run —
`dfl abandon` (with `--subject` — run of that topic): the run directory goes to
`out/personal-runs-abandoned/<time>/` (reversible); remove open PRs, the run branch and
bundle files in the repo yourself.

### Pause to review a stage

By default `dfl` goes through stages on its own. To see the result of a stage before
the pipeline moves on, enable the pause. Personal path stages: brief, design,
decomposition; enterprise: charter, requirements, behaviour-spec, design,
acceptance, decomposition.

Enable: `dfl run --review design,decomposition` (names: `brief`, `charter`,
`requirements`, `behaviour-spec`, `design`, `acceptance`, `decomposition`),
`--review all` — all path stages, `--review none` — no pauses. A stage of a different path
(`brief` on enterprise, `charter` on personal) in the flag — refusal with the list of
permitted ones, in the config — silently has no effect (config is shared). The selection is fixed
at run start; on a continuation a different `--review` — refusal (abandon first with
`dfl abandon`). Same in the config: `[review] pause_after = ["design"]`; flag
overrides config. The `[review]` table is understood by the devtools loader (#775) and
the discovery copy (discovery#78); on older discovery it breaks config loading. No pause on the
re-approval wave after `--reopen`:
it approves the previous node text, and remarks would not get into it.

What is shown: "stage ready and passed check", `file://` link to the file, hint.
"next", "yes", "ok" or "1" (as the whole line) — proceed. Otherwise write remarks in
your own words up to an empty line; `/stop` — pause.

After remarks the agent rewrites the file, edge-check runs again, the pause is
shown again. If the edit removes an item, it asks with number and name:
"Delete D-02 — 'Report export to CSV'? 1. delete · 2. keep" (without name —
start of the item text); if it removes Must — "Remove Must from FR-01 — '…'?"; if it
otherwise changes an item with a check remark — "Accept edit to FR-02 — '…'?". On the enterprise path, remarks are processed before the stage PR and listed
in its description. Without a terminal, remarks and the answer to the deletion question are accepted by
`dfl reply` (see "`dfl pending` and `dfl reply`" below), including remarks to
the brief on the personal path (see "Personal path without a terminal"). Remarks are accepted only from the
claude author; with a different author the pause is not passed, `dfl` only shows links.

### Implementation progress

While spec-runner executes tasks, `dfl run` shows each event as
a new line, and as the last line — a live countdown of the current task:

```
▶ TASK-004 "find command" — started
✓ TASK-004 ready · 18:42
↻ TASK-005 "reliability threshold" — attempt 2
  TASK-005 · 5 of 16 · 03:17
```

The countdown runs from the start of the current attempt, while the runner process is alive; at the end —
`implementation: done N of M · time` (done before stopping also counts).
Source — the spec-runner state file (`.executor-*state.db`, read-only) and the run's `tasks.md`. Without a terminal (output to file) and on `-vvv`
there is no live line, event lines remain. If the state file did not appear within
30 s — one line `progress unavailable: no <path>`. Details as before in
`spec-runner tui --spec-prefix=<ws>-` from the project directory.

### Manual checks at the end of a run

Checks of `kind: manual` are not executed by the pipeline. So before the words "pipeline
done" `dfl` asks for each one (both paths, test and strict alike):

```
review code from PR #12: gh pr checkout 12 (back: git switch -)
Manual check BEH-39 (TASK-018): "reliability threshold NFR-01 ≥ 9/10"
steps: docs/reliability-baseline.md
1. done · 2. not done · 3. accept with caveat
```

The run code lives in the PR branch — the `dfl` working directory does not switch, and before
merge the old code is there (and the steps file is missing). So before the questions `dfl`
shows how to switch (a merged PR — "review on the updated base (git pull)"),
and if the PR code is not in the `HEAD` history of the working directory
(head of an open PR, merge commit of a merged one — any merge method) —
warns "⚠ PR code not in working directory …". Does not block; if the forge
did not answer — without a warning. In `dfl pending` the hint is a "link:" line
(#806).

"With caveat" asks for the caveat text; "not done" — an optional
comment and files an issue in the project repo (without labels; one per check).
Answers go as a single comment in the code PR, and the final line names
the failed ones: `…; manual checks — not done: 1 (BEH-39 → issue #24)`.
Merge is not blocked by this. The answer is final: if the goal is later achieved — close the
issue, `dfl status -v` will show "closed — done later". While answers have not been
given, the pipeline is not done (a new topic in the repo will not start); `/stop` —
answer later, `dfl run` will ask only the remaining ones; without a terminal `dfl`
stops with a hint. Runs started before this feature are not asked.

Without a terminal the question is visible in `dfl pending`, the answer — `dfl reply --id <id>
(--text … | --file …)`, then `dfl run`. Accepted: `review` — "next" (on
design and decomposition also remarks in words; personal path brief — only
"next"); `remarks-confirm` (delete/remove/accept edit) — `1`/"yes"/word of
the question (delete, remove, accept) or `2`/"keep"/"no"; `edge` — option number,
"own: …", "disagree: <why>"; `manual` — as above. The answer is verified immediately. Continuation does not repeat what was paid for: stage edit, edge-check handling and
a waiting round are saved. Manual edit of the stage file resets the edit; manual edit of a node while
waiting for an edge-check question resets the handling on the personal path, and in enterprise
it is caught by the re-check after rewriting.

Enterprise interview without a terminal (#766): `dfl run` puts the question in
`dfl pending` one at a time — `interview-question` (discovery question),
`interview-topup` (top-up of an uncovered topic after an incomplete ending) and
`interview-repair` (brief check findings: GC-08, GC-13, GC-05) and
prints a "waiting for answer" line with the question text (the terminal hint
`dfl answer --file` is not on this path). In
`dfl pending --json` the `data` field carries `prompt` for the answer breakdown, topic coverage
(`coverage`) and findings (`findings`). A substantive answer — via skill breakdown:
`dfl answer --items f.json --id <id>` (`{"text": …, "items": […]}`, checked by
`dfl`); "skip" and the GC-05 feasibility verdict ("yes" or what is wrong in
words) — `dfl reply`, then `dfl run`. `dfl interview --json` — question,
coverage, findings and readiness data.
In the customer frame `interview-repair` also fixes brief contract v1.3 findings
(GC-18…GC-21, #813): NFR category (`category:NFR-NN`), process, data, quality,
operations owner (`owner:<domain>`) and confirmation with assumption deadline
(`assumptions`) — `dfl reply` with text ("yes" on a category hypothesis;
"nobody"/"unknown" — open question for the analyst); speed and cost expectations
(`nfr:perf`, `nfr:cost`; also "unknown" via `dfl reply`) and the missing translation table category (`table:<category>`) —
`dfl answer --items`. Translation table rows from recorded preferences `dfl run`
fills in itself, without a question.

Personal path without a terminal (#766 slice 4): the interview is led by the skill, not by `dfl`, and
`dfl` makes no paid interview calls. Skill cycle:
`dfl run` → `dfl pending --json` (question `interview-personal`: topic, path to
`interview.jsonl`, `prompt` of the interviewer, counters) → `dfl note --id <id> --role
agent|human --text '…' [--option '…']` for each turn (agent questions no more than `MAX_QUESTIONS`, then — "collect the brief") → `dfl brief --id <id> --file
brief.json` (brief object without wrapper). Code 1 — brief has issues (printed line by line): skill fixes and submits again; code 2 — refusal. `--accept-uncovered`
accepts the brief as-is: features without a criterion and all check remarks go
into "Unclear"; the brief is also force-accepted after the question or check limit is hit in a row.
Accepted brief `dfl` itself turns into a "Is this correct?" summary (`brief-confirm`) — the skill
does not paraphrase it and does not show JSON to the person. `dfl reply --id <id> --text
yes` (or "1"; case and trailing period do not matter: "Yes.", "1.") confirms the brief
on the next `dfl run`, if the draft still matches the shown
summary (otherwise the brief is collected again); any other text — a correction: it
goes into the journal as "correct: …" and the interview starts again
(`interview-personal` → `dfl brief` → "Is this correct?"). A correction — only in words:
bare "2", "2.", "correct:" or "fix:" without text `dfl reply` rejects.
The wait line and `dfl pending` on `interview-personal` point to `dfl note` and
`dfl brief`, not to `dfl reply`. Pause on `brief` (`--review
brief`) also accepts remarks via `dfl reply`: a remark launches the same
cycle, after the confirmed brief the pause is shown again. In the terminal
`dfl run` takes the interview for itself and continues the same journal. `dfl interview
--json` for a personal run — `track`, topic, counters and brief draft.

### `--lang en`: personal path in English

`dfl run --lang en` on a new run — questions, screens, agent prompts and
artifacts (brief, design, decomposition, `tasks.md`, PR body) in English.
Language can also be set via variable `DFL_LANG=en`; `export DFL_LANG=en` also makes
`dfl status` headers English. Order for a new run: `--lang` →
`DFL_LANG` → `ru`. Language is saved in the run, and on continuation commands
(`dfl run`, `dfl reply`, `dfl pending`) always follow the run's language — flag and
env do not change it (divergence — a warning line). Invalid value —
refusal with code 2. Runs without a language field — Russian, Russian output is unchanged.
Enterprise runs `--lang`/`DFL_LANG` do not affect: they are always in Russian
(English only for refusals and hints before a run starts).

English answer words are accepted in both modes: `next`/`yes`/`ok`/`done`,
`remove`/`drop`/`accept`/`keep`, `own:`/`disagree:`, `/stop`, `skip`/`don't know`,
`fix:`, manual check verdicts `passed`/`failed`/`passed with caveat`.

Not yet translated: enterprise path, `--help`, documentation, spec-runner output itself,
some rare error branches.

## DarkFactory config (`config.toml`)

Accounts, gh profiles and policy source are taken from
`$XDG_CONFIG_HOME/darkfactory/config.toml` (default
`~/.config/darkfactory/config.toml`); there are no hardcoded values or fallbacks:
no file or key — refusal with the file and key name. Sample with owner values —
`templates/darkfactory/config.strict.example.toml` (code does not read it).

- Keys: `schema = "darkfactory-config/v1"`, `mode`, `[accounts]` (`human`, `agent`,
  `human_gh_config_dir`, `agent_gh_config_dir`), `[policy]` (`repo`, `ref`, `path`),
  `[workspace] root`, `[harness]` (`author`, `model`), optionally `[app]`.
- Modes: `strict` — `[policy]` required, gh profile directories only from the list in
  `governance/secret_dirs.py`, human and agent profiles differ; `test` —
  `[policy]` optional, no directory restrictions.
- Policy source always `contracts/approval-policy-source/v1/source.env`;
  `[policy]` in config, if set, must match it.
- Priority: environment variables (`REVIEW_LOGIN`, `REVIEW_GH_CONFIG_DIR`, ...)
  override config.
- `human-merge.sh` always merges from `accounts.human_gh_config_dir` (overridden by
  `HUMAN_GH_CONFIG_DIR`); the operator's `GH_CONFIG_DIR` set in the environment is not used.
- Host installation (owner action, before merging PR that reads the config):
  `mkdir -p ~/.config/darkfactory && cp templates/darkfactory/config.strict.example.toml ~/.config/darkfactory/config.toml`,
  check: `python3 -I governance/df_config.py get accounts.agent` prints `ai-prosto`.
  Scripts reading accounts from config (`review-pr.sh`, `df_cfg`), without the file stop at "no config"; config's policy source is not required. The host system `python3` must be ≥ 3.11 (otherwise refusal with the version name). Guard
  `tests/test_no_owner_identities.py` prevents literals from returning to code.

## DarkFactory Installation: Stage 1

Package `df/` (spec `docs/superpowers/specs/2026-10-13-df-installer-design.md` §3, plan
`docs/superpowers/plans/2026-10-16-df-installer-stage1.md`) installs the `darkfactory` command
and a profile release from the umbrella manifest. Stage 1: manifest verification, member lock-files
and approved CLIs; `df-build` builder account; building the release on its behalf in
`/opt/df/releases/<id>`; root-copy acceptance, verification and activation; administrative Python and
command code separate from the release (`/opt/df/admin-python/`, `/opt/df/admin/<id>/`); role model selection
(`models`). Working roles (`df-exec`, `df-review`, `df-publisher`), sudoers and
agent launch are not here — that is stage 2.

Measured (CI `df-stage1`) on macOS 15 arm64 and Ubuntu 24.04 x86_64; other hosts, including
other Linux releases, were not measured.
Stage 2 requires classic sudo 1.9 (sudo.ws): sudo-rs (measured: CI runner Ubuntu 26.04)
is rejected with an instruction to switch the sudo alternative to sudo.ws
(`sudo update-alternatives --config sudo`); measured on Ubuntu 24.04.

### Preparation

1. Path chains to `/opt/df`, `/etc/df` and `/usr/local/libexec/darkfactory` (each directory
   from `/`, including `/opt`, `/etc`, `/usr/local/libexec`): owner root, no group or world write,
   no ACL. Otherwise `darkfactory` refuses and names the path. On the standard
   GitHub Ubuntu 24.04 image `/opt` is group and world writable and carries an ACL — CI `df-stage1`
   before installation runs `sudo chmod go-w /opt` and `sudo setfacl -b /opt`.
2. `git`: on Ubuntu — `sudo apt-get install git` (in the minimal image `/usr/bin/git` is absent);
   on macOS — Command Line Tools selected by root (below, "macOS: developer directory").
3. `uv` 0.11.23 — a copy in a root-owned directory (below, "Approved CLIs").
4. Python ≥ 3.12 for bootstrap. On Ubuntu 24.04 — the system `/usr/bin/python3` (3.12). On
   macOS the system `/usr/bin/python3` is 3.9; the supported option — Python installed by
   root via approved uv from step 3 into a root-owned directory outside the release tree:

   ```sh
   cd / && sudo -H /usr/local/libexec/darkfactory/bin/uv --no-config python install 3.12.13 \
     --no-bin --install-dir /usr/local/libexec/darkfactory-bootstrap/python
   ```

   Interpreter for bootstrap:
   `/usr/local/libexec/darkfactory-bootstrap/python/cpython-3.12.13-macos-aarch64-none/bin/python3.12`.

   `sudo` on macOS preserves the human's `HOME`, but root's uv would read its settings. Each
   part of the recipe closes its own concern (same class as `UV_NO_CONFIG` in the installer, owner
   decision 22.10):
   - `--no-config` — neither the human's user config
     (`~/.config/uv/uv.toml`) nor project config (`uv.toml`, `[tool.uv]` in
     `pyproject.toml`) in directories above the current are read; either one could replace the
     Python download source (`python-install-mirror`, `python-downloads-json-url`), and root would
     install a foreign interpreter;
   - `cd /` — current directory outside any project;
   - `sudo -H` — root's `HOME`: files owned by root do not appear in the human's cache (`~/.cache/uv`);
   - `--no-bin` — uv does not place a `python3.12` symlink in `~/.local/bin`.
5. Checkout of this repo and the full commit SHA of the umbrella manifest.

### First installation

```sh
sudo <python-3.12+> -I -B -S <devtools-checkout>/df/bootstrap.py init \
  --manifest-repo andrei-shtanakov/ai-orchestrators-workspace \
  --manifest-sha <manifest-sha> \
  --profile core \
  --cli git=/usr/bin/git \
  --cli tar=/usr/bin/tar \
  --cli uv=/usr/local/libexec/darkfactory/bin/uv
```

- `<python-3.12+>` — interpreter from step 4 of preparation (on Ubuntu 24.04 — `/usr/bin/python3`);
  `<manifest-sha>` — full commit SHA of the umbrella manifest, 40 **lowercase** hex (uppercase —
  manifest refusal); `<devtools-checkout>` — checkout of this repo.
- Root executes code from the human's checkout: trust in this checkout and the interpreter — the
  human's responsibility (they already hold `sudo`). Bootstrap finds the checkout root by the path
  of the file itself, not by `cwd` or `PATH`.
- Flags `-I -B -S` are required, without them bootstrap refuses; Python < 3.12 — also refusal.
- Profile Python — only `3.12.13`: for another version there is no measured list of Tcl/Tk
  components to remove, and the `manifest` step refuses before any host changes.
- Profile `core` is described in the umbrella manifest (`[df.profiles.core]`, commit
  `be2c76f20d0ed56565701eb6109557b390162416`); its live installation by this command — in CI
  `df-stage1` (see "Acceptance").

Then — the command (symlink `/usr/local/bin/darkfactory`, if `/usr/local/bin` passes
the trusted paths policy; otherwise the installer prints the full path `/opt/df/bin/darkfactory`):

```sh
sudo darkfactory doctor
sudo darkfactory models set <role> --harness claude|codex --model <model>
darkfactory models list
sudo darkfactory install    # reinstall from /etc/df/install.toml
```

Bootstrap is only needed before the first activation and for recovery when the command refuses;
when the command works properly it refuses itself: "use `darkfactory`".

### Approved CLIs

`git`, `tar`, `uv` — only root-owned paths (spec §3.10): every component of the path from `/` — owner
root, no group or world write, no ACL; native dependencies — only from system
directories. CLIs owned by the human (Homebrew at `/opt/homebrew` etc.) do not pass the policy,
and `darkfactory` does not change ownership of foreign directories. Supported:

- system `/usr/bin/git` and `/usr/bin/tar` (on both OSes);
- `uv` — a copy of the `uv` 0.11.23 binary (pinned version; any other — refusal) in a root-owned directory.
  Homebrew, `pipx` and the install script without a version install the latest — take the
  official release archive [0.11.23](https://github.com/astral-sh/uv/releases/tag/0.11.23):
  `uv-aarch64-apple-darwin.tar.gz` (macOS arm64) or `uv-x86_64-unknown-linux-gnu.tar.gz`
  (Linux x86_64). Verify against the published checksum (`<archive>.sha256`; on
  26.10 — macOS `71ef9de85db820749b3b12b7585624ee279e9c5afcbc6f8236bc3d628c4305b0`, Linux
  `e12c4cda2fe8c305510a78380a88f2c32a27e90cdcd123cefd2873388f0ebb5f`), then version:

  ```sh
  shasum -a 256 -c uv-<target>.tar.gz.sha256     # Linux: sha256sum -c …
  tar -xzf uv-<target>.tar.gz
  ./uv-<target>/uv --version                       # uv 0.11.23
  sudo install -d -o root -m 0755 /usr/local/libexec/darkfactory/bin
  sudo install -o root -m 0755 ./uv-<target>/uv /usr/local/libexec/darkfactory/bin/uv
  ```

Paths are recorded in `/etc/df/install.toml`.

**`gh` (stage 3a, spec §3.7, §3.10 rev 11).** Optional approved CLI: the history token
(profile `/etc/df/history-gh`) the role reads only via it. A copy of the official `gh`
[2.102.1](https://github.com/cli/cli/releases/tag/v2.102.1) release binary (pinned version; any other —
refusal) in a root-owned directory, like `uv`: archive `gh_2.102.1_macOS_arm64.zip` or
`gh_2.102.1_linux_amd64.tar.gz`, verified against `gh_2.102.1_checksums.txt` from the release (macOS
`08bfef98b50c553df122bb34ee8dcf415cae7d3b108891488964a0df07aa2aeb`, Linux
`77b9e297e94c50336823d0f84de7ef1be60cba704601fa0d98f129f47a94987b`), then:

```sh
sudo install -o root -m 0755 ./gh_2.102.1_<target>/bin/gh /usr/local/libexec/darkfactory/bin/gh
sudo darkfactory cli set gh /usr/local/libexec/darkfactory/bin/gh
```

`cli set gh` verifies the path policy, then version (`gh --version`) and writes the path to
`approved_cli`, and the file sha256 to `approved_cli_sha256`; sha256 is verified on every run.
Replaced the binary — repeat `cli set gh`, otherwise the run will refuse. `gh` and `git` are run only
at these paths, without fallback to `PATH`; `gh` environment — only `PATH`, `HOME` (its own call directory),
`LANG`, `GH_CONFIG_DIR`, `GH_NO_UPDATE_NOTIFIER` (`GH_TOKEN`/`GITHUB_TOKEN` do not reach it). Release before 3a does not parse the `approved_cli_sha256` file: rollback to it after
`cli set gh` is impossible (spec §7.4).

**macOS: developer directory.** `/usr/bin/git` on macOS is an `xcode-select` wrapper: it
delegates execution to the tool from the selected developer directory, and `darkfactory` verifies
both that tool and the path chain to it by the same trust policy. A refusal means:
the selected developer directory or its path chain does not pass the trust policy
(for example, the directory is owned by the user or its parent allows group writes). The reason —
path policy, not the application name.

The supported option — separately installed Command Line Tools
(`/Library/Developer/CommandLineTools`, root-owned directory), selected by root:

```sh
xcode-select --install
sudo xcode-select -s /Library/Developer/CommandLineTools
```

(this is how CI `df-stage1` runners are configured). Selecting the developer directory is machine-wide:
after that `git`, `make`, `xcodebuild` for all users go through Command Line
Tools. To revert — `sudo xcode-select -s <path to Xcode>/Contents/Developer`, and then
`darkfactory` will refuse again.

### Run rules

- **Do not run release Python as root.** This is primarily a trust boundary: the interpreter and
  release code — an artifact of the builder (`df-build` wrote this tree), and root does not execute anything
  that the builder had write access to (spec §3.9); the command has its own administrative Python.
  Bytecode writing is an additional consequence: `-I` ignores
  `PYTHONDONTWRITEBYTECODE`, bytecode lands in the release `__pycache__`, and `doctor` will show
  digest "violated"; `-B` does not make such a run acceptable.
- **Working directory of a role run — outside the builder tree.** On macOS `sudo` opens its
  working directory with `euid = 0`, so a role run with a working directory in the builder tree
  would violate the "root does not open the source" rule. This is ensured by the launcher, not
  the operator: in stage 1 the working directory of role runs is selected by `darkfactory` itself (for
  `df-build` — its home directory, the parent of the source), in stage 2 — a requirement for
  `df-launch` (spec §3.8).

### Stage 1 limitations

- **Damage under incomplete installation** (spec §3.8): if an incomplete installation
  already switched `current` to a damaged release, `init`, `install` and bootstrap refuse with
  the `damaged` step before any host changes. Recovery — manually, following the steps from the refusal text
  (save copies of `pending.toml` and the journal outside `/opt/df`, `/etc/df`, `/var/lib/df`;
  delete `pending.toml`; the `current` symlink — only if the refusal names it; then
  bootstrap). Do not manually revert `current` to the previous release.
- **Unlocking reinstallation by deleting `pending.toml`** (R53, §3.8) is permitted after
  saving diagnostic data, but **does not confirm** the completeness of the previous installation:
  recovery — a new installation with a new id, the damaged release is not accepted again.
  A second manual unlock (`current` deleted before `pending.toml`, then `init` with a different
  configuration) closes the state with evidence — save copies before it.
- **Root owner in quarantine** (§3.3): after a rare combination of failures the
  `/opt/df/staging/.quarantine/<id>.<n>` tree may remain with root ownership; each installation
  writes its name as a `quarantine` warning to the journal. Harmless, but does not disappear on its own:
  `sudo rm -rf /opt/df/staging/.quarantine/<id>.<n>` — name from the warning, without trailing `/`
  and without patterns.
- **Release Python without Tcl/Tk** (owner decision 25.10, spec §3.4): `tkinter`, `turtle`,
  `idlelib` are not available to release tools.
- **Linux loader (R26, accepted by owner 22.10 as v1 limitation):** the trust model for
  native dependencies of approved CLIs does not cover `glibc-hwcaps`/`tls` subdirectories and
  `ld.so.cache` entries outside `ld.so.conf`. Linux: measured on Ubuntu 24.04 (standard image, not
  present there); a host with hwcaps packages or a custom loader cache — outside the measured scope.
- The path to `/opt/df` must not contain symbolic links (a host with `/opt` as a symlink is not
  supported, §3.10).

### Why not `df`

The name `df` is taken by the standard OS command (disk space), so the command is
`darkfactory`, there is no `df` in `PATH` and no alias. `df` remains the internal package name,
path names (`/opt/df`, `/etc/df`) and schemas.

### Acceptance

CI `df-stage1` (`.github/workflows/df-stage1.yml`): macOS arm64 and Ubuntu x86_64, root tests
only on disposable GitHub runners. Evidence —
`docs/evidence/2026-10-26-df-stage1-acceptance.md`. Live installation of profile `core` from the
umbrella manifest (`be2c76f`) — in two forms: in the root-world of tests (`<R>`, in-process,
`tests/df/test_acceptance_root_live.py`) and in the `/` layout by the command above as a process
(`tests/df/live_install.py`: preparation per the "Preparation" section, `sudo darkfactory doctor
--json` — level 1, `--help` of each entry point from an unprivileged user;
both forms read the administrative release tree: pre-check closure and `site/`);
results — evidence §9. Evidence §9 records the previous manifest `080f15e`; repin to
`be2c76f` (devtools `291cb30`) verified in `df-stage1` runs 41807376276 and 41813353150
(PR #691), record — TODO item `df-core-repin-precheck`.

## DarkFactory Installation: Stage 2

Four roles — `df-exec`, `df-review`, `df-publisher` and `df-precheck` (stage 2b: pre-check of
merge without App key, spec §4.1) — and their wrappers in `/opt/df/libexec` (`df-precheck` —
`/opt/df/libexec/df-precheck`, without arguments), sudoers are set up by
`darkfactory roles setup` on top of a working stage 1 installation. It needs an approved
`openssl` (JWT signing by the publisher, spec §3.7): it is absent in the stage 1 installation, and `roles setup`
refuses before any changes. Set the path first, then configure the roles:

```sh
sudo darkfactory cli set openssl /usr/bin/openssl
sudo darkfactory roles setup
```

The path must pass the approved CLI policy (spec §3.10, like `git` and `tar` above) on this
host: the check is done at `cli set`, in `doctor` and at each installation; not passed — refusal
with reason, `install.toml` is not changed. `cli set` only sets `openssl` and `gh` (above); repeat
with the same value writes nothing. The `roles setup` operator — `SUDO_USER`, otherwise `--operator <name>`.

If `doctor` says "installation not complete", only `sudo darkfactory
install` completes it (other writers with an incomplete installation refuse). If it says "an administrative operation is in progress
or was interrupted", and nothing is running: with an incomplete installation —
`sudo darkfactory install`, otherwise repeating the interrupted writer command as root
(`darkfactory install`, `models set` or `cli set`) closes it, even if it has nothing to change.
`roles setup` also closes it, but only after passing its own conditions (needs `openssl`).

### Preparation (stage 2a)

Role home directories — `/home/<role>` (Linux) and `/Users/<role>` (macOS); the same requirements
apply to their path chains as in step 1 "Preparation" of stage 1: owner root, no group or world write,
no ACL. On the standard GitHub Ubuntu 24.04 image `/home` carries an ACL — CI (`df-stage1`, job
`stage2a`, and `df-stage2-live`) before installation runs `sudo chmod go-w /opt /home` and
`sudo setfacl -b /opt /home`. Only classic `sudo` 1.9 is supported: with `sudo-rs`
`roles setup` refuses when installing sudoers and says how to switch the alternative.

### GitHub accounts: `setup-agent`

The machine user and product App are created by a human (spec §4.3); the product is entered in
`/etc/df/products.toml` by root manually (product write command — stage 3). Then root installs
the credentials that the human made:

```sh
sudo darkfactory setup-agent app-key --app-id <N> --file <App key .pem>
sudo darkfactory setup-agent machine-token --file <file with machine user token>
```

The source is read as data (a regular file, absolute path, expected form: PEM without
encryption; one line `github_pat_…` or `ghp_…`) and is not deleted. The key goes to
`/etc/df/secrets/app-<N>.pem` (`df-publisher`, `0400`), the token — to
`~df-exec/.config/df/github-token` (`0600`). After writing — checks: `self-check` of the publisher
(App installed only on product repos) and `check-github` of the `df-exec` role (`GET /user` returns
`machine_user` of the product); a failed one — code 3. Product summary:
`sudo darkfactory doctor --product <id> --json` (level 2).

### Launching roles: `darkfactory launch`, `darkfactory run`

- `darkfactory launch df-exec check|check-github`, `darkfactory launch df-review check` —
  without `sudo`: the command itself does `chdir("/")`, closes descriptors and executes
  `sudo -n -u <role> /opt/df/libexec/df-launch <role> <operation>`.
- `darkfactory run start --product <id>` and `darkfactory run resume <run_id>
  [--accept-model-change --from-step N]` — also without `sudo` before the command: it calls
  `sudo /opt/df/bin/df-run-start …`, which records the run (`/var/lib/df/runs/`) and
  passes it to `df-exec`. In v1 the run after recording stops at probes: "isolation not
  confirmed", "model access not confirmed".
- Direct `sudo /opt/df/libexec/…` **is not supported**: on macOS `sudo` opens the
  caller's working directory as root before any `df` code (spec §4.2).

### Stage 2a limitations

- In 2a the publisher `merge` only routed PRs. From stage 2b it merges stop-type PRs
  (pre-check `df-precheck`, App attestation, `PUT` with `sha = head_sha`, method `squash`);
  candidate and finalize — `refused: kind_unavailable_until_stage3: <kind>`, `brief/…` —
  `refused: brief_precheck_unavailable`, outside forms — `refused: ambiguous_kind`.
- Stop merge — only on a release whose devtools pin contains `governance/act_precheck.py`:
  the administrative tree and publisher code come from this pin. A release with an old pin (for
  profile `core` before repin — legacy `335188f`) does not execute stop merge: its publisher is from stage 2a
  and responds `refused: ambiguous_kind`; a tree with 2b code without the `precheck serve` program
  is rejected by name ("release without pre-check"), and `doctor --product` names the reason in
  the `publisher.precheck` line. This probe `sudo darkfactory doctor --product` launches
  a real `precheck serve`, which first sends `SIGKILL` to `df-precheck` processes
  older than `REAP_AFTER` (230 s); `roles.precheck` lists them before the probe.
- Perimeter log without trust root binding: `perimeter-status` responds
  `unavailable: no_binding` (binding `df-trust` — stage 3).
- One UID per role: a process of one run can name the `run_id` of another (guarantee limit,
  spec §5.8, not protection).
- Release revocation in `releases.toml` is written by `darkfactory update` (stage 4); in 2a only
  the acceptance fixture does it.
- Power failure for the perimeter SQLite has not been tested (outside v1).

### Publisher: `unknown` merge outcome

Guarantee precondition (owner decision 03.11): for managed repositories the App merges
**only through one publisher** with its durable journal; other scripts, CI and independent
publisher instances do not use the App for merging. The merge `PUT` in an operation goes at most
once; there is no final timeout failure. With `unknown` the PR ownership
(`/var/lib/df/publisher/owners/`) is preserved. Operator procedure (spec §5.4):

1. Check the request state: `sudo darkfactory doctor --product <id>` (line
   `publisher.owners`) lists PR ownerships without a final result — product, PR,
   `request_id`, last phase, time; the reason is named in the response evidence.
2. Repeat **the same** request (same `request_id` and content): the publisher verifies
   GitHub facts; a merge by the App bot with a verified head gives `done`, and ownership is released.
3. If `unknown` persists and the PR is open — do not merge it manually with the same App and do not repeat
   the `PUT` with another tool: this would violate the precondition. The PR is closed by the producer or
   operator; continue — with a **new PR** (a new number is not held by ownership).
4. If the reason is `attestation_not_confirmed` — repeat the operation with a new `request_id`
   (a second attestation on the same head is harmless).
5. Do not delete ownership and phase files manually: ownership without a final result is not
   released by anyone, and this is a property, not a failure.

Refusal `put_refused: <code>` (401/403/404 response to the single `PUT`) is final: no merge
occurred. If the reason is transient (rate limit, App permissions), the operation is repeated with a new
`request_id` — the same request will return the saved refusal.

A damaged ownership file (`doctor`: "PR ownership file damaged", line "violated")
only holds its own PR: requests to it get `refused: pr_busy`, it does not affect other PRs and operations. Do not delete or edit the file — save for investigation; close the PR and
continue with a **new PR**, as in step 3.

### Stage 2a acceptance

Root acceptance §4.5 without merge lines — CI `df-stage1`, job `stage2a` (both OSes). GitHub lines —
on a live stand: `.github/workflows/df-stage2-live.yml`, only `workflow_dispatch` on
`master` with owner approval (environment `df-stage2-live`: secrets `DF_STAND_APP_KEY`,
`DF_STAND_MACHINE_TOKEN`, variables `DF_STAND_REPO_ID`, `DF_STAND_APP_ID`,
`DF_STAND_INSTALLATION_ID`); scenario — `tests/df/live_stand.py`. Stand — a personal private
repo without a ruleset (Free tier): the control "merge with full App token — 405 state refusal" gives
a conflicting PR. Evidence — `docs/evidence/2026-10-30-df-stage2a-acceptance.md`.

## DarkFactory Installation: Stage 3a (trust)

The trust source is connected by `darkfactory setup-trust` (spec §6.2) in two phases. Perimeter check —
from a human **without** `sudo`, with a temporary fine-grained PAT with read-only access to two trust repos
(PAT is read from the terminal without echo or from stdin, stored nowhere); writing the binding —
root:

```sh
darkfactory setup-trust check --templates
darkfactory setup-trust check --policy-repo-id <id approval-policy> --trust-repo-id <id df-trust> --trust-branch main --out ~/setup-trust-report.json
sudo darkfactory setup-trust write --policy-repo-id <id approval-policy> --trust-repo-id <id df-trust> --trust-branch main --report ~/setup-trust-report.json --report-digest <digest from check> --history-token-file <history token file>
```

`check --templates` shows the content to be published (`source.env`, `epochs.yaml`,
`policy/*`) — exact bytes, `<...>` is filled in by the human; full `check` shows it too, then
reads the perimeter of both repos (response codes — in the report, 403/404 — "not checked") and prints
the report digest and the write command. Stop — tier without rulesets, `allow_rebase_merge = true`, branch
`source.env` is not the default branch of `approval-policy` (C-2), no required branch rules, private
repo. Stop and `perimeter_principal`: every collaborator with write/maintain/admin, team with
push and above, deploy key with write and bypass type `Integration`/`DeployKey` must be in
`POLICY_ADMINS` (spec A §6.2 (a)); unverified (closed response, truncated list, bypass without
login, non-standard role) `check` prints as "not verified" — confirmed by the human. `write` verifies the digest and arguments against the report (a report older than one hour is not accepted; the
history token file — yours, `chmod 600`), writes the history token profile
`/etc/df/history-gh` (`root:df-history`, `0750`/`0640`; group is created by repeating
`sudo darkfactory roles setup`; a group not created by darkfactory — refusal; Linux group membership
in already open sessions takes effect at the next login), then `/etc/df/trust.toml`, then queries `trust-status`;
evidence — `/var/lib/df/evidence/perimeter-<time>.json`. Without `--history-token-file` the binding
is not written (O14); `unavailable` after writing — "installation not complete", code 3. Changing the root —
both phases with `--rebind`. After acceptance the check PAT is revoked.
