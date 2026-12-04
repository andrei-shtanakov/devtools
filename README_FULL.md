# devtools

Workspace tooling of the AI-orchestrator ecosystem. It lives as a sibling repository in
the root of `all_ai_orchestrators/`; every tool works on the **parent**
directory (the workspace) and is strictly READ-ONLY towards the other repos —
any change reaches them only through a PR.

History: moved out of `_cowork_output/devtools/` (2026-07-10) so that the tooling
is versioned and travels to other machines together with the projects
(`_cowork_output/` is the dev scratch of one machine; clones do not have it).

## Contents

| Tool | Purpose |
|---|---|
| `repos.sh` | polyrepo wrapper: status / fetch / pull / dirty / branches / bootstrap / exec. The repo list is auto-discovered by `*/.git` |
| `Makefile` | aliases: `make morning` (fetch+status+inbox), `make drift`, `make conformance` and others |
| `check-contract-drift.sh` | diff of vendored contracts between repos (obs.py, report_benchmark schema) |
| `check-agent-id-conformance.py` | ADR-ECO-003 invariants: SSOT agents-catalog ↔ arbiter ↔ Maestro |
| `check-graph-registry-drift.py` | prograph graph (derived) ↔ registry integration map (authored); an allowlist for file/runtime links |
| `check-plan-fields.py` | the `@blocked_by` graph between the `TODO.md` files of all repos + ownership/movement totals and the matrix (`make plan-check`). **A thin wrapper over the `plan-fields` package** — grammar/parsing/resolution come from the package; **requires `uv` + Python 3.12** (see below) |
| `inbox.py` | incoming cross-repo requests: open issues with the `inbox` label + the acceptance verdict derived from the target repo's `TODO.md` (ADR-ECO-006); items are parsed by the shared `plan-fields` package, hence `uv` + Python 3.12, as for `check-plan-fields.py`; `make inbox` |
| `todo_context.py` | a context pack for ONE `TODO.md` item: the line and its indented body, the epic's `goal`/`notes` from `epics.toml`, the `@blocked_by` neighbours, warnings about a path that one open item builds on and another deletes, the docs named by the item or referring to its `@id`, the repo rules and (with `--issues`) the source inbox issue. Every source reports `read`/`absent`/`not_queried`/`error`, the unread ones are named in `unknown_sources`; `execute_allowed` is computed from the content FOUND (a written requirement, with a threshold), not from the state of the source — the state answers "did we look", not "is there a requirement". Parsing and the graph are the `plan-fields` package, hence `uv` + Python 3.12; `make todo-context ARGS='--repo <r> --id <id>'` |
| `todo_worker.py` | a run of ONE `TODO.md` item on top of the `todo_context.py` pack: `--mode plan` reads and proposes, `--mode execute` edits the checkout and runs the tests — and only when the pack says `execute_allowed`, otherwise a refusal with exit code 4 and the reason printed. There are no publish phases by design (no commit/push/PR/merge), the result is structured JSON in `out/todo/<repo>/<id>/`, not in the target repo. The harness is the built-in `codex`, as in `issue_worker.py`; `make todo-work ARGS='--repo <r> --id <id>'` |
| `issue_console.py` | a TUI of all open issues: date, inbox/acceptance, initiator, type, grouping and launch of the selected issues in separate `tmux` sessions. Acceptance goes through the `plan-fields` package, hence `uv` + Python 3.12, as for `check-plan-fields.py`; `make issues` |
| `discover_models.py` | discovery of provider models (ADR-ECO-003a): a report + Plane-1 TOML for a PR |
| `discovery/` | offline manifests of observed models |
| `governance/` | the behaviour-spec pipeline: stage A — the steward pin + characterization, merge_gate (the ADR-ECO-011 axes × steward safety), the prospective stale adapter, bundle_state; stage B — `runner.py` (the S0–S8 step machine), `console_model.py` (a read-only view model), `console.py` (the behaviour console TUI, see below); `design_guard.py` — a pure parser of the Q DSL of requirements/design (resolutions of architecture questions) and coverage, without git or the file system; `acceptance_guard.py` — a pure parser of the AC DSL of the acceptance node (qa acceptance criteria) and coverage of the Must requirements FR/NFR of the behaviour/requirements input set, without git or the file system; `decomposition_guard.py` — a pure parser of the DT grammar of the decomposition node (the tech-lead split of the design into tasks) and the graph invariants (BEH surjection, single owner, verify contract, acyclicity, group sinks), without git or the file system; `spec_loop.py` — the operator button `make spec-loop SUBJECT='…' REPO=…`: one command drives a workstream through the whole pipeline and stops at every human boundary (merging the bundle PR, approving the tasks spec); merge authority is hard-wired to human, a repeat finds the run by (repo, subject), ambiguities fail closed; `task_bridge.py` — a draft tasks.md spec from the merged bundle, as a PR to the owner repo (`make behaviour-tasks ARGS='--run-id …'`; the approval is the human's), on the full DAG (with acceptance and decomposition) — 1 DT = 1 task through `render_tasks_dt`; legacy bundles are delivered through `--legacy-bundle=3` (charter→requirements→behaviour-spec, without design/acceptance/decomposition), `--legacy-bundle=4` (+ design, without acceptance/decomposition) or `--legacy-bundle=5` (+ decomposition, but without acceptance — a bundle from before the acceptance node was rolled out, decomposition pins only design) with the EXACT actual composition of the bundle; `--approve-node <node-id>` puts a node of the active DAG up for approval with a candidate PR and, after a human merges that PR, records the signature with a finalizing PR — this is the ONLY way a node becomes `approved` (§I12); wave mode (`make spec-loop … ARGS='--waves'`, `make behaviour-run ARGS='start --authoring waves …'`; spec `docs/superpowers/specs/2026-09-22-sequential-node-approval-design.md`): nodes are approved as they are authored — five candidate PRs by DAG level (W1 charter … W4 design+acceptance in one request, W5 decomposition), the wave's request carries the bytes of the wave branch (`source_sha`), edge-check (`governance/edge_check/`, a coordinator + a publication adapter) is mandatory on every wave and is published to the candidate as an evidence commit and an approving review, the agent merges finalize on resume, `make behaviour-run ARGS='reopen --run-id … --node <node>'` reopens a node and takes the `stale` lower levels through re-approval by base; the console shows the wave and the per-wave ops; the sequence per node: candidate PR → its merge by a human from the allowlist (this is the act of signing; CAVEAT: while the executor controls the source of the allowlist — the value is read from the environment of the launching process — independent authorization is NOT guaranteed, the check is defense in depth, `@id:approver-policy-trusted-source`) → `--approve-node` again, and if the finalize PR does not yet have a valid approving review — a refusal that names the step (`review-pr.sh <pr>`, a free scope attestation for a PR confirmed to be prose) and a repeat of `--approve-node` that continues THE SAME finalize PR, and the order of work on a new workstream is now: generate the DAG → approve the nodes topologically (`--approve-node`) → deliver; delivery only CHECKS approval and puts no signatures, so its refusal on a fresh bundle is normal; `--supersede` reissues the tasks spec as a new revision (`tasks-deliver-v<N>`) after an upstream correction instead of mutating the delivered v1, `--abandon-revision <n>` (together with the mandatory `--reason`) moves an unfinished reissue revision to the terminal `abandoned`, and `--replace-revision <n>` (only together with `--supersede` and the same `--reason`) withdraws the UNMERGED proposal of a finished revision: the new revision carries `replaces_revision`/`replaces_pr`/`replacement_reason`, the PR of the withdrawn one is closed mechanically inside the crash-safe order, its branch is deleted after the new PR is created — the record of the withdrawn revision is not mutated, and a merged PR is never withdrawn. Spec: docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md. Tests: `uv run --frozen --group governance pytest tests/test_governance_*.py` |
| `all-orchestrators.code-workspace` | VSCode workspace |

## Quick start

```bash
cd devtools
make morning     # fetch + summary of all repos + inbox scan (the morning ritual)
make dirty       # only repos with uncommitted changes
make drift       # vendored contracts out of sync
make conformance # agent-id catalog ↔ consumers
make graph-drift # prograph graph ↔ integration map
make inbox       # cross-repo requests: what arrived and what is not accepted yet
make issues      # fleet issue TUI (space — select, g — group, enter — launch)
```

### Issue console (first TUI slice)

`make issues` requires an authorized `gh`, `tmux` and `uv` (the acceptance column
is resolved through the `plan-fields` package, as for `check-plan-fields.py` — see below).
By default the selected issues are launched in the safe `plan` mode:
a separate Codex worker (`issue_worker.py`) only analyses the issue and writes
a structured result, by JSON Schema, to
`out/issues/<repo>/<number>/result.json` (in `devtools/`, not in the target repo).
The `x` key switches the mode to `execute`; in it the worker may change files and
run tests, but deliberately does not commit, push, open a PR or merge. These
publish phases will be added after the acceptance criteria and the review are fixed for
each type. The decision (`accept`/`reject`) is a deterministic policy
applied before Codex is called: an internal initiator → accept, an external one → reject; the model can
only raise `needs_human`, not overturn the policy.

Keys: `space` — select, `g` — the cycle `date → repo → author → date`, `j/k` or
the arrows — navigation, `enter` — a separate tmux session per issue (a repeat on one already
running — an attach hint), `b` — send the selected issues to the
behaviour pipeline (`governance/runner.py` S0–S8: the tmux session
`beh-issue-<repo>-<n>`, the subject from the title + `repo#N`, the ws-id
`WS-<repo>-<N>`, the target — the local clone; internal initiators only,
an external one — human triage first), `q` — quit. The acceptance column in the list:
`A`/`N`/`U`/`-` = accepted / not-accepted / unverifiable / n/a (n/a — an issue without
the `inbox` label). `*` after the initiator's login = internal (it affects the worker's policy
gate: internal → accept, external → reject).
For CI and diagnostics there is a non-terminal mode:

```bash
uv run --frozen python issue_console.py --json
uv run --frozen python issue_console.py --input issues.json --json  # fully offline
```

The type is first determined without AI, from labels/title/body. An ambiguity stays
`unknown` and is not guessed; on launch a separate `issue_worker.py` returns
a structured result (`decision`, `kind`, `todo`, `next_step`,
`changed_files`), not free text.

The `--classify-ai` flag classifies the remaining `unknown` ones in a batch through codex
(`issue_classify.py`): the answers are cached in `out/issue-kind-cache.json` under the key
`owner/repo#number@updatedAt`, applied only at confidence ≥ 0.75, and the cache
evolves as issues are updated. Without the flag Codex is not needed — the console
and `--json`/`--input` are fully offline. `--internal <login>` (a repeatable flag)
**replaces** the default set of internal initiators `{andrei-shtanakov,
ai-prosto}` entirely; it does not add to it.

## `plan-check`: shared parser, Python 3.12

`check-plan-fields.py` no longer carries its own `TODO.md` parser — the only
implementation of the plan-fields contract lives in the **`plan-fields`** package (ADR-ECO-005 PF-7).
The script keeps only what is its own: workspace discovery, the severity policy and
the output format; parsing, reference resolution and graph diagnostics come from the package
(`parse_fleet`/`check_fleet` — the canonical graph by `@id`; `check_legacy_fleet` —
the transitional legacy `<repo>#<slug>` graph over items that do not have an `@id` yet, marked
`[legacy source: no @id]`).

**Compat gate (important):** the package requires **Python 3.12**, so it is pinned as
a dependency, and THIS script is run only through `uv`:

```bash
make plan-check                      # = uv run --frozen python check-plan-fields.py ...
uv run --frozen python check-plan-fields.py --root .. \
    --manifest ../ai-orchestrators-workspace/workspace-manifest.toml
```

The other devtools scripts stay **stdlib / Python 3.11** and do not touch the package's
env — only `plan-check` moved. `pyproject.toml` + `uv.lock` pin the package
to an **immutable dispatcher commit** (git+subdirectory, not a workspace path), so
the build is reproducible and `uv run --frozen --offline` works after the first
`uv sync`. A pin bump is a separate PR. If the script is run by an interpreter without
the package, it says so honestly and exits (code 2) instead of running to no effect.

Behaviour changes relative to the previous version (the same set of 17 warnings and
the same exit code on the current fleet): legacy findings are marked `[legacy source: no @id]`
and are always warnings (a stale legacy blocker no longer fails the build — without a stable
identity it is not an error; a canonical stale by `@id` does); the manifest is now
the authority on repo existence, so "no TODO / not cloned" is refined to
`REPO-UNKNOWN` (plan defect) / `UNRESOLVABLE` / `NO-TODO`; the coverage gained
an `@id` counter (backlog PF-2B), plus the line `canonical: N resolved @id edge(s)`.

**`DT-BLOCKER-CYCLE` (error, fleet mode only).** A cycle in the `@blocked_by` graph is
a deadlock: every participant waits for another, nobody can start, and such a configuration
has no valid reading. The rule lives in devtools, not in the shared package, because
a cycle is a property of the **assembled fleet graph**: half of a cycle is not visible from one's own repo,
and on 2026-08-22 a mutual wait atp-platform ↔ maestro passed both repos' own
checks and was caught by hand in an open PR, one merge away from main. The unit of a finding is
the whole strongly connected component, not a single back edge: inside it
everyone waits for everyone transitively, and naming one edge would understate how much
is stuck. The participants are sorted, so the same graph always renders
the same way.

ADR-ECO-005a separates two independent axes. Ownership is published as
`human-owned | repo-owned | self-owned | TBD | missing | invalid-owner |
unknown-repo-owner`; movement — as `actionable | waiting-by-trigger |
waiting-by-blocker | stale-condition | malformed-condition`. `plan-check`
prints both totals and the full ownership × movement matrix. Every open
line falls into exactly one cell, including lines without an `@id`; a trigger or a blocker
never turns into an owner. When conditions conflict, the fail-closed priority is:
`malformed-condition` → `stale-condition` → blocker → trigger → actionable.
`self-owned` is `@owner:repo:<own repo>` (devtools#381): the item is not handed
to any external principal, and every such item is also visible as the warning
`PF-OWNER-REPO-SELF` with a `todo://` address. Self vs external is decided by the package
(`repo_owner_verdicts`) — therefore only for items with an `@id`: an item without
an `@id` has no verdict and is classified by the manifest key, that is, its own
repo counts as `repo-owned` there. The undercount is accepted, not hidden: such an item
already carries `PF-ID-MISSING`, and a second identity normalization in devtools is
exactly what the request asked to get away from.
The owner grammar is not copied into devtools: even for lines without an `@id` the
public `plan_fields.parse_owner()` from the immutable pin is used.

## Behaviour runner (governance)

`governance/runner.py` is the S0–S8 step machine of the behaviour-spec pipeline (stage B;
stage A is the governance core, above in the table). The full chain of authored nodes has
six: charter → requirements → behaviour-spec → design → acceptance →
decomposition; the S4 gate of each node is the job of its own pure guard
(`design_guard.py`, `acceptance_guard.py`, `decomposition_guard.py` — all three
above in the table). The CLI wrapper builds `RealOps`
(the single point of external effects: git/gh/codex/gate-check) and prints
a human-readable dump of `RunState` after every command:

```bash
make behaviour-run ARGS="start --subject '...' --repo alpha --repo-slug owner/alpha \
    --ws-id WS-1 --target-dir /path/to/alpha"
make behaviour-run ARGS="resume --run-id WS-1-a1b2c3"
make behaviour-run ARGS="verify --parent WS-1-a1b2c3 --run-id WS-1-a1b2c3-fix"
make behaviour-run ARGS="status --run-id WS-1-a1b2c3"
# = uv run --frozen --group governance python -m governance.runner ...
```

`--bundle-dir` defaults to `workstreams/<ws-id>/spec`, `--run-id` defaults
to `<ws-id>-<3 random bytes as hex>`. Runs live outside the worktree
of the target repo, under `devtools/out/governance-runs/<run-id>/run.json`
(a write-ahead journal, spec §4) — they are not committed and not published.

`--author-backend codex|disp` (default `codex`) chooses what authors
the behaviour-spec node: `codex` (the default, `ops.author`) or `disp` (opt-in,
`ops.author_disp`, a polished document) — the single entry point to
the disp loop. charter/requirements are authored by `codex` whatever the value;
the switch affects only behaviour-spec (B2 Task 2).

`REPO` is the `git_dir` from the fleet manifest (`ai-orchestrators-workspace/
workspace-manifest.toml`). Live-acceptance targets outside the fleet (currently `spec-loop-sandbox`)
are listed in `contracts/acceptance-targets/v1/targets.toml` (authority-root;
a target must be public and pass the stop valve — the opt-in probe
`DEVTOOLS_TARGETS_PROBE=1`) and are taken only
if the repo is not in the manifest and the manifest itself was read without errors; the origin
of the target checkout is verified the same way as for the fleet.

A ready discovery brief can be made the source input of a new workstream:

```bash
make spec-loop SUBJECT="Published workflow app" REPO=alpha \
  ARGS="--brief /path/to/brief.md"
```

A `customer` brief is itself the source of FR/NFR. For an `engineer` brief its
`traces_to` must name exactly one portable relative path to
an `approved customer` brief; both files go into the bundle byte for byte. Source files
are accepted only as UTF-8 with LF: CR/CRLF are rejected before authoring, so that the eol
normalization of the target Git cannot change the immutable blob. The source layer
lies under `workstreams/<ws-id>/spec/00-discovery/` (it is added to the S3 commit with
`git add -f` file by file and verified against the blobs in HEAD — the target's ignore rules
do not lose it), is pinned by the charter and is part
of `content_anchor`. Before the author calls the input passes the vendored discovery
gate; after requirements a separate guard checks the exact carry-over of every
source FR/NFR and that `Must` is preserved.

E1 accepts an already issued brief and does not start a discovery interview. The
Need stage (E2) is started by `--need`, when there is no ready brief yet — instead of the brief
input, mutually exclusive with `--brief`:

```bash
make spec-loop SUBJECT="Published workflow app" REPO=alpha \
  ARGS="--need --frame customer --stakeholder po"
```

`--frame customer|engineer` is mandatory together with `--need`, `--stakeholder
<role>` is a declaration of the real stakeholder (not a check, but without it the stage
does not start). The `engineer` frame requires `--traces-to <customer-brief.md>` —
a brief signed by a human merge of the brief PR (`make brief-propose` →
`make human-merge` → `make brief-approve`, the last one prints the ready
command), and `--approval-pr <brief-PR>`; the provenance and the signing policy
are checked against forge facts (need-stage spec §11). The command starts a discovery interview, the run is parked in
the persistent status `waiting_interview` — the bundle branch and the worktree of the target
repo are not created yet — and prints the exact answer command of the form
`discovery answer --session <id> --role <role> --file answer.yaml`.
The stakeholder answers with THIS command outside spec-loop, then the operator repeats
the button with the same `--run-id`:

```bash
make spec-loop SUBJECT="Published workflow app" REPO=alpha \
  ARGS="--need --frame customer --stakeholder po --run-id <run-id>"
```

The stage stops with the status `stopped_interview` in two ways: if
discovery rejected the answer — with a findings file next to the run and a hint
to answer again with `--supersede`; if it is an operational failure of discovery —
with a hint to restore the same session. Recovery is available through two
flags, each only in its own situation: `--session <id>` attaches
a session to an orphan (the interview was started, but `session_id` is not recorded yet);
`--new-run --ws-id <fresh-id>` starts a new run and is allowed only
before stage S1 (while the Need stage has not advanced further). Without
`--brief`/`--need` the CLI and the historical ledgers work along the previous
classic path.

Today S7 (merge_gate) of any run goes to `waiting_human_merge`: according
to the vendored copy of the steward policy (`contracts/steward-actor-policy/v1/`)
`agent_merge_allowed=false`, and `ai-prosto` is not in `agent_identities` —
this is a fact of the policy, not a runner bug. Enabling the agent merge is a decision
of steward (a policy edit + a bump of the pin of the vendored copy in this repo), not
an edit of `runner.py`.

### Behaviour console (TUI)

`make behaviour-console` starts `governance/console.py` — a read-only TUI
over the existing run journals in `devtools/out/governance-runs/`
(`governance.console_model`, Task 3): the module itself does not write `run.json` and does not
start the pipeline.

Keys: `enter` — open the detail of the selected run on a separate screen
(ops journal, findings, verdict reason, a slice of the bundle; `q`/`escape` — back);
`r` — resume the selected run; `v` — verify (only for a row in the status
`merged_unverified` — on any other the status line explains the refusal,
the TUI does not crash); `q` — quit the console.

**Without the TUI:** a non-TTY (stdin/stdout is not a terminal — CI, a pipe) without `--json`
gives an ordinary plain table; `--json` prints the list of runs as JSON on
ANY terminal (TTY or not); `--run-id <id>` prints the detail of one
run (`detail_to_json(run_detail(<id>))`) and also does not start the TUI:

```bash
make behaviour-console ARGS="--json"          # all runs as JSON
make behaviour-console ARGS="--run-id <id>"   # the detail of one run
```

`textual` is a heavy optional dependency (the uv group `governance`),
imported lazily only inside the interactive TUI branch — both branches
above work without `textual` installed too.

**Tmux integration:** `r`/`v` are NOT effect-free — they start `make
behaviour-run` in a separate background tmux session (`tmux new-session -d`):
`r` — the session `beh-<run_id>`, `v` — `beh-verify-<parent_run_id>` (the name comes from
the PARENT, not from the freshly generated id of the child — otherwise pressing
`v` again on the same row would start a second session and create a second
remediation issue for an already marked parent). A repeated call on an already
running target finds the existing session (an exact `=` target, not
a prefix match) and suggests `tmux attach -t =<session>` instead of a new
launch. The session closes itself right after `make behaviour-run` (Enter —
close immediately, automatically — no later than after 60 s of idling): it
does not hang forever, so the dedup by name protects only a run that is REALLY in progress,
not any run ever started — a repeated `r`/`v` after
the run has finished starts a new session instead of only offering attach.

## Fleet agent

This repo is the home of the fleet agent (it observes the state of the repo fleet and acts
only through specs/PRs); the constitution of the role is in `CLAUDE.md`. The boundaries: dispatcher
watches, Robin answers, steward gates specs, the fleet agent manages.
The formal establishment of the role and of the writer of `prograph-vault/derived/fleet/` is
a separate ADR (in progress).

The fleet check pipeline:

    make snapshot      # github-checker snapshot → JSON (git + PRs/issues/alerts)
    make fleet-report  # the same + fleet_report.py → a markdown report

The `skills/fleet-check/` skill (installation: copy it to `.claude/skills/`)
runs the full cycle: snapshot → report → a PR to `prograph-vault/derived/fleet/`.

## DarkFactory for colleagues

A light installation of test mode on your own Mac or Linux machine and repo: `sh install.sh`, then
`dfl init-repo` and `dfl run`. The step-by-step guide, including what is switched off
in test mode: [docs/darkfactory-for-colleagues.en.md](docs/darkfactory-for-colleagues.en.md)
(in Russian: [docs/darkfactory-for-colleagues.md](docs/darkfactory-for-colleagues.md)).
`install.sh` also installs the `darkfactory` skill (`~/.claude/skills/`): the same path
as a conversation in Claude Code Desktop.

`dfl` prints English by default; Russian is chosen by `--lang ru` / `DFL_LANG=ru` (see
"`--lang`: the output language" below). The messages quoted in this chapter are the Russian
ones, given verbatim with an English gloss in parentheses.

### Personal project

`dfl run --subject '…'` first of all asks «Что это за проект?» ("What kind of project is this?") — personal
(for yourself, possibly with a close circle) or enterprise. The answer is a number. Without
a terminal the question is not asked and enterprise is taken; the personal track explicitly:
`--track personal` (or `--track enterprise`).

On the personal track the agent holds a free conversation: it asks about the goal, about who will
use the result and how, what matters and what does not; it notices contradictions in the answers and
asks again. There are at most 20 questions. At the end it retells the brief as a summary and
asks «Верно?» ("Correct?") — your «да» ("yes") is the approval. The brief holds: goals, features,
context and the list «Уточнить» ("To clarify": what remained unclear).

From there the agent works on its own: it writes the design and the split into tasks, checks each
of them (edge-check) and fixes the remarks itself; it asks you a question only when a decision
on substance is needed, and always with options. The brief, the design and the tasks go into a spec PR,
which the agent merges itself (in test mode). Then spec-runner implements the tasks
and opens the final PR — you merge it, and this is the only human action.
You can follow the progress through `dfl log`, and the work of spec-runner through
`spec-runner tui` in the project directory. The enterprise track has not changed.

Several personal projects in one repo: `dfl run --subject '<subject>'` continues
the run of that subject, `dfl run` without a subject — the latest one. To drop a personal run —
`dfl abandon` (with `--subject` — the run of that subject): the run directory moves to
`out/personal-runs-abandoned/<time>/` (reversible); remove the open PRs, the run branch and
the bundle files in the repo yourself.

### Pause to review a stage

By default `dfl` goes through the stages on its own. To look at the result of a stage before
the pipeline moves on, switch on a pause. The stages of the personal track: brief, design,
decomposition; enterprise: charter, requirements, behaviour specification, design,
acceptance, decomposition.

To switch it on: `dfl run --review design,decomposition` (the names: `brief`, `charter`,
`requirements`, `behaviour-spec`, `design`, `acceptance`, `decomposition`),
`--review all` — all stages of the track, `--review none` — no pauses. A stage of the other track
(`brief` on enterprise, `charter` on personal) in the flag is a refusal with the list
of allowed ones, in the config it silently has no effect (the config is shared). The choice is fixed
when the run starts; a different `--review` on a continuation is a refusal (first
`dfl abandon`). The same in the config: `[review] pause_after = ["design"]`; the flag
is stronger than the config. The `[review]` table is understood by the devtools loader (#775) and
the copy in discovery (discovery#78); on an older discovery it breaks the loading
of the config. There is no pause on the re-approval wave after `--reopen`:
it approves the previous text of the node, and a remark would not get into it.

What you see: «этап готов и прошёл проверку» ("the stage is ready and passed the check"), a `file://` link to the file, a hint.
«дальше», «да», «ок» ("next", "yes", "ok") or «1» (as the whole line) — go on. Otherwise write your remarks
in your own words up to an empty line; `/стоп` (`/stop`) — put the run on pause.

After the remarks the agent rewrites the file, edge-check runs again, the pause
is shown again. If the edit removes an item, it asks with the number and the title:
«Удалить D-02 — «Экспорт отчётов в CSV»? 1. удалить · 2. оставить» ("Remove D-02 — "Export of reports to CSV"? 1. remove · 2. keep"; without a title —
the beginning of the item text); if it drops Must — «Снять Must с FR-01 — «…»?» ("Drop Must from FR-01 — "…"?"); if
it changes an item with a check remark in another way — «Принять правку FR-02 — «…»?» ("Accept the edit of FR-02 — "…"?"). On the enterprise track the remarks are processed before the stage PR and are listed
in its description. Without a terminal the remarks and the answer to the removal question are taken by
`dfl reply` (see "`dfl pending` and `dfl reply`" below), including remarks on
the brief of the personal track (see "The personal track without a terminal"). Remarks are accepted only with the author
claude; with another author the pause is not skipped, `dfl` only suggests the links.

### Implementation progress

While spec-runner executes the tasks, `dfl run` shows every event
as a new line, and as the last line — a live count for the current task:

```
▶ TASK-004 «Команда find» — начата
✓ TASK-004 готова · 18:42
↻ TASK-005 «Порог надёжности» — попытка 2
  TASK-005 · 5 из 16 · 03:17
```

(«начата» — started, «готова» — done, «попытка 2» — attempt 2, «5 из 16» — 5 of 16.)
The count runs from the start of the current attempt while the runner process is alive; at the end —
`реализация: сделано N из M · время` ("implementation: done N of M · time"; what was done before a stop is included too).
The source is the spec-runner state file (`.executor-*state.db`, read
only) and the `tasks.md` of the run. Without a terminal (output to a file) and with `-vvv`
there is no live line, the event lines remain. The state file did not appear within
30 s — one line `прогресс недоступен: нет <path>` ("progress unavailable: no <path>"). The details are still
in `spec-runner tui --spec-prefix=<ws>-` from the project directory.

### Manual checks at the end of a run

The pipeline does not execute `kind: manual` checks. So before the words «конвейер
закончен» ("the pipeline is finished") `dfl` asks about each one (both tracks, test and strict alike):

```
проверяйте код из PR #12: gh pr checkout 12 (назад: git switch -)
Ручная проверка BEH-39 (TASK-018): «порог надёжности NFR-01 ≥ 9/10»
шаги: docs/reliability-baseline.md
1. выполнено · 2. не выполнено · 3. принять с оговоркой
```

(In English: "check the code from PR #12: gh pr checkout 12 (back: git switch -)"; "Manual check
BEH-39 (TASK-018): "reliability threshold NFR-01 ≥ 9/10""; "steps: …"; the options
"1. passed · 2. failed · 3. accept with a caveat".)
The code of the run lives in the PR branch — `dfl` does not switch the working directory, and until
the merge the old code is there (and the steps file is missing). So before the questions `dfl`
suggests how to switch (a merged PR — «проверяйте на обновлённой
базе (git pull)», "check on the updated base (git pull)"), and if the PR code is not in the history of the working directory's `HEAD`
(the head of an open PR, the merge commit of a merged one — any merge method) —
it warns «⚠ в рабочем каталоге нет кода PR …» ("⚠ the working directory does not have the code of PR …"). It does not block; if the forge did not
answer — no warning. In `dfl pending` the hint is the line «ссылка:» ("link:")
(#806).

«принять с оговоркой» ("accept with a caveat") asks for the text of the caveat; «не выполнено» ("failed") — for an optional
comment, and it opens an issue in the project repo (without labels; one per check).
The answers go as one comment into the PR with the code, and the final line names
what did not pass: `…; ручные проверки — не выполнено: 1 (BEH-39 → issue #24)` ("…; manual checks — failed: 1 (…)").
This does not block the merge. An answer is final: if the goal is reached later — close
the issue, `dfl status -v` will show «закрыт — выполнено позже» ("closed — done later"). Until the answers are
given, the pipeline is not finished (a new subject in the repo will not start); `/стоп` (`/stop`) —
answer later, `dfl run` will ask only about the remaining ones; without a terminal `dfl`
stops with a hint. Runs started before this feature are not
asked.

Without a terminal the question is visible in `dfl pending`, the answer is `dfl reply --id <id>
(--text … | --file …)`, then `dfl run`. Accepted: `review` — «дальше» ("next"; on
design and decomposition also remarks in words; the brief of the personal track — only
«дальше»); `remarks-confirm` (remove/drop/accept the edit) — `1`/«да»/the word
of the question («удалить», «снять», «принять»: remove, drop, accept) or `2`/«оставить»/«нет» ("keep"/"no"); `edge` — the number
of an option, «своё: …» ("own: …"), «не согласен: <почему>» ("disagree: <why>"); `manual` — as above. The answer
is checked at once. A continuation does not repeat what was paid for: the stage edit, the edge-check
analysis and the waiting round are kept. A manual edit of the stage file resets
the edit; a manual edit of a node while an edge-check question is waiting resets the analysis on
the personal track, and on enterprise it is caught by the recheck after the rewrite.

The enterprise interview without a terminal (#766): `dfl run` puts a question into
`dfl pending` one at a time — `interview-question` (a discovery question),
`interview-topup` (topping up an uncovered topic after an incomplete end) and
`interview-repair` (findings of the brief check: GC-08, GC-13, GC-05) — and
prints the line «ждёт ответа» ("awaiting an answer") with the text of the question (there is no terminal hint
`dfl answer --file` on this path). In
`dfl pending --json` the `data` field carries the `prompt` for laying out the answer, the topic
coverage (`coverage`) and the findings (`findings`). An answer on substance is given as the skill's layout:
`dfl answer --items f.json --id <id>` (`{"text": …, "items": […]}`, checked by
`dfl`); «пропустить» ("skip") and the GC-05 feasibility verdict («да», "yes", or what is wrong,
in words) — `dfl reply`, then `dfl run`. `dfl interview --json` gives the question,
the coverage, the findings and the readiness as data.
In the customer frame `interview-repair` also repairs the findings of the brief contract v1.3
(GC-18…GC-21, #813): the NFR category (`category:NFR-NN`), the owner of the process,
the data, the quality, the operation (`owner:<domain>`) and the confirmer with a deadline
for assumptions (`assumptions`) — `dfl reply` with text («да» to the category hypothesis;
«никто»/«неизвестно», "nobody"/"unknown" — an open question to the analyst); the expectations on speed and
cost (`nfr:perf`, `nfr:cost`; also «неизвестно» through `dfl reply`) and
a missing category of the translation table (`table:<category>`) —
`dfl answer --items`. The table rows from the recorded preferences are added by `dfl run`
itself, without a question.

The personal track without a terminal (#766 slice 4): the interview is led by the skill, not by `dfl`, and
`dfl` makes no paid interview calls. The skill's cycle:
`dfl run` → `dfl pending --json` (the question `interview-personal`: the subject, the path to
`interview.jsonl`, the interviewer's `prompt`, the counters) → `dfl note --id <id> --role
agent|human --text '…' [--option '…']` for every turn (at most `MAX_QUESTIONS`
agent questions, after that — «соберите бриф», "assemble the brief") → `dfl brief --id <id> --file
brief.json` (the brief object without a wrapper). Code 1 — the brief has problems (printed
line by line): the skill fixes it and submits again; code 2 — a refusal. `--accept-uncovered`
accepts the brief as is: features without a criterion and all check remarks go
to «Уточнить»; the brief is accepted in the same forced way after the limit of questions or
of checks in a row.
`dfl` itself turns the accepted brief into the «Верно?» summary (`brief-confirm`) — the skill
does not retell it and does not show the JSON to the person. `dfl reply --id <id> --text
да` (or «1»; case and a trailing period do not matter: «Да.», «1.») confirms the brief
at the next `dfl run`, if the draft still matches the summary that was
shown (otherwise the brief is assembled again); any other text is a correction: it
goes into the journal as «поправить: …» ("fix: …") and the interview starts again
(`interview-personal` → `dfl brief` → «Верно?»). A correction is only in words:
a bare «2», «2.», «поправить:» or «fix:» without text is rejected by `dfl reply`.
The waiting line and `dfl pending` on `interview-personal` point to `dfl note` and
`dfl brief`, not to `dfl reply`. The pause on `brief` (`--review
brief`) also accepts remarks through `dfl reply`: a remark starts the same
round, and after the brief is confirmed the pause is shown again. In a terminal
`dfl run` takes the interview over and continues the same journal. `dfl interview
--json` for a personal run — `track`, the subject, the counters and the draft of the brief.

### `--lang`: the output language

English is the default since 2026-12-03: without `--lang` and `DFL_LANG` a new run of the
personal track is English — the questions, the screens, the agent prompts and the artifacts
(brief, design, decomposition, `tasks.md`, the PR body). Russian is chosen by
`dfl run --lang ru` or by the variable `DFL_LANG=ru`; `export DFL_LANG=ru` makes
the headers of `dfl status` Russian too, and the Russian output is the same as before. The
order for a new run: `--lang` → `DFL_LANG` → `en`. The language is saved in the run (always,
`en` included), and on a continuation the commands
(`dfl run`, `dfl reply`, `dfl pending`) always follow the language of the run — the flag and
the env do not change it (a mismatch is a warning line). An invalid value is
a refusal with code 2, printed in the language of the other, valid source (`DFL_LANG=ru` with
`--lang xx` — Russian), otherwise in English. Runs without a saved language were started while
Russian was the default and stay Russian.
An enterprise run saves its language the same way (`dfl-language.json` in the run
directory; a run without this file is Russian) and follows it on every later call:
the customer and engineer interview, its repair questions, `dfl pending`, `dfl interview`,
`dfl correct`, the stage review pause and the resolution of edge-check findings are in English.
Outside a run the language comes from `DFL_LANG` (without it — English): `dfl init-repo` (its
messages and the PR it opens), `dfl log`, `dfl report`, `dfl status` in a repo without runs and
the installer (`DFL_LANG=ru sh install.sh` for Russian). `dfl --help` follows `--lang`/`DFL_LANG`.

The English answer words are accepted in both modes: `next`/`yes`/`ok`/`done`,
`remove`/`drop`/`accept`/`keep`, `own:`/`disagree:`, `/stop`, `skip`/`don't know`,
`fix:`, the manual check verdicts `passed`/`failed`/`passed with caveat`.

Still Russian in an English run:

- from `governance/` (its messages are English in every run, a Russian one included — the
  runner and its steps, node approval, the stop reason after "run <id> stopped:", gate findings,
  PR titles, bodies and comments) only this: the refusals of the config loader `df_config`
  (the text after "DarkFactory config: ", for example «файла нет — конфиг обязателен»); the
  journal notes of test mode (`проверок нет (test)`, `акт человека не требуется (test)`,
  `класс актора не применяется (test)`, `утверждение задач человеком не требуется (test)`);
  and the text of the enterprise artifacts — bundle nodes, `tasks.md`, the closure file with
  its criteria rows
  (the same rows appear in `gate-findings.txt` after `error GC-ORPHAN:`), the admission
  protocol of the authoring sandbox;
- the category words of the translation table in the brief and in question keys
  (`делать`, `не делать`, `стоить`, `доказывать`, `данные`, `приёмка`, `эксплуатация`,
  `передача`): the discovery gate requires the Russian word, on the screen it is shown with an
  English label in brackets after it (`do`, `not do`, `cost`, `prove`, `data`, `acceptance`,
  `operations`, `handover`);
- markers that the code reads back: the last line of a call log `# код выхода: N`,
  `подтверждено в разговоре` in `approvals.jsonl`, `<<ответ человека>>` in the skill prompts;
- the checks of `install.sh` itself before the installer starts;
- the output of spec-runner itself and the text of discovery and of the agents.

The step-by-step guide in English quotes the English output:
[docs/darkfactory-for-colleagues.en.md](docs/darkfactory-for-colleagues.en.md).

## DarkFactory config (`config.toml`)

The accounts, the gh profiles and the policy source are taken from
`$XDG_CONFIG_HOME/darkfactory/config.toml` (by default
`~/.config/darkfactory/config.toml`); there are no values hard-coded in the code and no fallback:
no file or no key — a refusal naming the file and the key. A sample with the owner's
values is `templates/darkfactory/config.strict.example.toml` (the code does not read it).

- Keys: `schema = "darkfactory-config/v1"`, `mode`, `[accounts]` (`human`, `agent`,
  `human_gh_config_dir`, `agent_gh_config_dir`), `[policy]` (`repo`, `ref`, `path`),
  `[workspace] root`, `[harness]` (`author`, `model`), optionally `[app]`.
- Modes: `strict` — `[policy]` is mandatory, the gh profile directories only from the list in
  `governance/secret_dirs.py`, the human and agent profiles differ; `test` —
  `[policy]` is optional, there are no restrictions on the directories.
- The policy source is always `contracts/approval-policy-source/v1/source.env`;
  the config's `[policy]`, if set, must match it.
- Priority: environment variables (`REVIEW_LOGIN`, `REVIEW_GH_CONFIG_DIR`, ...)
  override the config.
- `human-merge.sh` always merges as `accounts.human_gh_config_dir` (overridden by
  `HUMAN_GH_CONFIG_DIR`); the operator's exported `GH_CONFIG_DIR` is not taken into account.
- Installation on a host (the owner's action, before merging a PR that reads the config):
  `mkdir -p ~/.config/darkfactory && cp templates/darkfactory/config.strict.example.toml ~/.config/darkfactory/config.toml`,
  the check: `python3 -I governance/df_config.py get accounts.agent` prints `ai-prosto`.
  Scripts that read the accounts from the config (`review-pr.sh`, `df_cfg`) stop without the file at `DarkFactory config: <path>: no file — the config is required`; the policy source does not require the config. The host's system `python3` must be ≥ 3.11 (otherwise a refusal naming the version). The guard
  `tests/test_no_owner_identities.py` does not let the literals come back into the code.

## DarkFactory installation: stage 1

The `df/` package (spec `docs/superpowers/specs/2026-10-13-df-installer-design.md` §3, plan
`docs/superpowers/plans/2026-10-16-df-installer-stage1.md`) installs on a host the command
`darkfactory` and the release of a profile from the umbrella manifest. Stage 1: the check of the manifest, of the members'
lock files and of the approved CLIs; the builder account `df-build`; the build of the release under that account in
`/opt/df/releases/<id>`; acceptance by a root copy, verification and activation; the administrative Python and
the code of the command kept apart from the release (`/opt/df/admin-python/`, `/opt/df/admin/<id>/`); the choice
of the role models (`models`). There are no working roles (`df-exec`, `df-review`, `df-publisher`), no sudoers and
no agent launch here — that is stage 2.

Measured (CI `df-stage1`) on macOS 15 arm64 and Ubuntu 24.04 x86_64; other hosts, including
other Linux releases, were not measured.
Stage 2 requires the classic sudo 1.9 (sudo.ws): sudo-rs (measured: the CI runner Ubuntu 26.04)
is rejected with an instruction to switch the sudo alternative to sudo.ws
(`sudo update-alternatives --config sudo`); measured on Ubuntu 24.04.

### Preparation

1. The path chains to `/opt/df`, `/etc/df` and `/usr/local/libexec/darkfactory` (every directory
   from `/`, including `/opt`, `/etc`, `/usr/local/libexec`): owned by root, no write access for
   group and others, no ACL. Otherwise `darkfactory` refuses and names the path. On the stock
   GitHub Ubuntu 24.04 image `/opt` is writable by group and others and carries an ACL — the CI `df-stage1`
   runs `sudo chmod go-w /opt` and `sudo setfacl -b /opt` before the installation.
2. `git`: on Ubuntu — `sudo apt-get install git` (the minimal image has no `/usr/bin/git`);
   on macOS — the Command Line Tools selected by root (below, "macOS: the developer directory").
3. `uv` 0.11.23 — a copy in a root directory (below, "Approved CLIs").
4. Python ≥ 3.12 for bootstrap. On Ubuntu 24.04 — the system `/usr/bin/python3` (3.12). On
   macOS the system `/usr/bin/python3` is 3.9; the supported option is a Python installed
   by root with the approved uv from item 3 into a root directory outside the release tree:

   ```sh
   cd / && sudo -H /usr/local/libexec/darkfactory/bin/uv --no-config python install 3.12.13 \
     --no-bin --install-dir /usr/local/libexec/darkfactory-bootstrap/python
   ```

   The interpreter for bootstrap:
   `/usr/local/libexec/darkfactory-bootstrap/python/cpython-3.12.13-macos-aarch64-none/bin/python3.12`.

   `sudo` on macOS keeps the human's `HOME`, and root's uv would read their settings. Each
   part of the recipe closes its own gap (the same class as the installer's `UV_NO_CONFIG`, owner
   decision 22.10):
   - `--no-config` — neither the human's user configuration
     (`~/.config/uv/uv.toml`) nor a project configuration (`uv.toml`, `[tool.uv]` in
     `pyproject.toml`) in the directories above the current one is read; either of them could replace the source
     of the Python download (`python-install-mirror`, `python-downloads-json-url`), and root would install
     someone else's interpreter;
   - `cd /` — the current directory is outside any project;
   - `sudo -H` — root's `HOME`: no root files appear in the human's cache (`~/.cache/uv`);
   - `--no-bin` — uv does not put a `python3.12` link into `~/.local/bin`.
5. A checkout of this repo and the full SHA of the umbrella manifest commit.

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

- `<python-3.12+>` — the interpreter from item 4 of the preparation (on Ubuntu 24.04 — `/usr/bin/python3`);
  `<manifest-sha>` — the full SHA of the umbrella manifest commit, 40 **lowercase** hex digits (uppercase is
  a manifest refusal); `<devtools-checkout>` — the checkout of this repo.
- Root executes code from the human's checkout: trust in that checkout and in the interpreter is
  the human's responsibility (they hold `sudo` anyway). Bootstrap finds the root of the checkout from the path
  of the file itself, not from `cwd` or `PATH`.
- The flags `-I -B -S` are mandatory, without them bootstrap refuses; Python < 3.12 is a refusal too.
- The Python of the profile is only `3.12.13`: for another version there is no measured list of the
  Tcl/Tk components to remove, and the `manifest` step refuses before any change to the host.
- The `core` profile is described in the umbrella manifest (`[df.profiles.core]`, commit
  `be2c76f20d0ed56565701eb6109557b390162416`); its live installation by this command is in the CI
  `df-stage1` (section "Acceptance").

From then on — the command (the link `/usr/local/bin/darkfactory`, if `/usr/local/bin` passes
the trusted-path policy; otherwise the installer prints the full path `/opt/df/bin/darkfactory`):

```sh
sudo darkfactory doctor
sudo darkfactory models set <role> --harness claude|codex --model <model>
darkfactory models list
sudo darkfactory install    # reinstallation from /etc/df/install.toml
```

Bootstrap is needed only before the first activation and for recovery, when the command refuses;
when the command is healthy it refuses itself: "use darkfactory".

### Approved CLIs

`git`, `tar`, `uv` — root paths only (spec §3.10): every path component from `/` is owned by
root, has no write access for group and others, no ACL; native dependencies — only from the system
directories. A CLI owned by a human (Homebrew in `/opt/homebrew` and the like) does not pass
the policy, and `darkfactory` does not change the owners of other people's directories. Supported:

- the system `/usr/bin/git` and `/usr/bin/tar` (on both OSes);
- `uv` — a copy of the `uv` 0.11.23 binary (the pinned version; another one is a refusal) in a root directory.
  Homebrew, `pipx` and the version-less install script install the latest version — take the archive
  of the official release [0.11.23](https://github.com/astral-sh/uv/releases/tag/0.11.23):
  `uv-aarch64-apple-darwin.tar.gz` (macOS arm64) or `uv-x86_64-unknown-linux-gnu.tar.gz`
  (Linux x86_64). Verify it against the checksum published next to it (`<archive>.sha256`; as of
  26.10 — macOS `71ef9de85db820749b3b12b7585624ee279e9c5afcbc6f8236bc3d628c4305b0`, Linux
  `e12c4cda2fe8c305510a78380a88f2c32a27e90cdcd123cefd2873388f0ebb5f`), then the version:

  ```sh
  shasum -a 256 -c uv-<target>.tar.gz.sha256     # Linux: sha256sum -c …
  tar -xzf uv-<target>.tar.gz
  ./uv-<target>/uv --version                       # uv 0.11.23
  sudo install -d -o root -m 0755 /usr/local/libexec/darkfactory/bin
  sudo install -o root -m 0755 ./uv-<target>/uv /usr/local/libexec/darkfactory/bin/uv
  ```

The paths are pinned in `/etc/df/install.toml`.

**`gh` (stage 3a, spec §3.7, §3.10 rev 11).** An optional approved CLI: the role reads the history
token (the profile `/etc/df/history-gh`) only with it. A copy of the binary of the official release
`gh` [2.102.1](https://github.com/cli/cli/releases/tag/v2.102.1) (the pinned version; another one is
a refusal) in a root directory, like `uv`: the archive `gh_2.102.1_macOS_arm64.zip` or
`gh_2.102.1_linux_amd64.tar.gz`, verified against the release's `gh_2.102.1_checksums.txt` (macOS
`08bfef98b50c553df122bb34ee8dcf415cae7d3b108891488964a0df07aa2aeb`, Linux
`77b9e297e94c50336823d0f84de7ef1be60cba704601fa0d98f129f47a94987b`), then:

```sh
sudo install -o root -m 0755 ./gh_2.102.1_<target>/bin/gh /usr/local/libexec/darkfactory/bin/gh
sudo darkfactory cli set gh /usr/local/libexec/darkfactory/bin/gh
```

`cli set gh` checks the path policy, then the version (`gh --version`) and records the path in
`approved_cli` and the sha256 of the file in `approved_cli_sha256`; the sha256 is verified at every launch.
If you replaced the binary, repeat `cli set gh`, otherwise the launch refuses. `gh` and `git` are run only
by these paths, without falling back to `PATH`; the environment of `gh` is only `PATH`, `HOME` (its own call
directory), `LANG`, `GH_CONFIG_DIR`, `GH_NO_UPDATE_NOTIFIER` (`GH_TOKEN`/`GITHUB_TOKEN` do not
reach it). A release from before 3a does not parse a file with `approved_cli_sha256`: a rollback to it after
`cli set gh` is impossible (spec §7.4).

**macOS: the developer directory.** `/usr/bin/git` on macOS is an `xcode-select` wrapper: it
hands the launch over to the tool from the selected developer directory, and `darkfactory` checks
both that tool and the path chain to it by the same trust policy. A refusal means:
the selected developer directory or its path chain does not pass the trust policy
(for example, the directory belongs to a user or a parent is writable by the group). The reason is
the path policy, not the name of the application.

The supported option is the separately installed Command Line Tools
(`/Library/Developer/CommandLineTools`, a root directory), selected by root:

```sh
xcode-select --install
sudo xcode-select -s /Library/Developer/CommandLineTools
```

(this is how the runners of the CI `df-stage1` are set up). The choice of the developer directory is shared by the whole
machine: after it `git`, `make`, `xcodebuild` of all users go through the Command Line
Tools. To go back — `sudo xcode-select -s <path to Xcode>/Contents/Developer`, and then
`darkfactory` refuses again.

### Launch rules

- **Do not run the release Python as root.** First of all this is a trust boundary: the interpreter and
  the code of the release are an artifact of the builder (`df-build` wrote this tree), and root executes nothing
  that the builder had write access to (spec §3.9); the command has its own administrative Python.
  Writing bytecode is an additional consequence: `-I` ignores
  `PYTHONDONTWRITEBYTECODE`, the bytecode lands in the release's `__pycache__`, and `doctor` shows
  the digest as "broken"; `-B` does not make such a launch acceptable.
- **The working directory of a launch as a role is outside the builder's tree.** On macOS `sudo` opens its
  working directory with `euid = 0`, so a launch as a role with the working directory in the builder's tree
  would break the rule "root does not open the source". This is ensured by the launcher, not by
  the operator: at stage 1 the working directory of launches as roles is chosen by `darkfactory` itself (for
  `df-build` — its home directory, the parent of the source), at stage 2 it is a requirement on
  `df-launch` (spec §3.8).

### Limitations of v1

- **Damage under an unfinished installation** (spec §3.8): if an unfinished installation
  has already switched `current` to a damaged release, `init`, `install` and bootstrap refuse with
  the step `damaged` before any change. Recovery is manual, by the steps from the refusal text
  (save copies of `pending.toml` and of the journal outside `/opt/df`, `/etc/df`, `/var/lib/df`;
  delete `pending.toml`; the `current` link — only if the refusal names it; then
  bootstrap). Do not point `current` back to the previous release by hand.
- **Lifting the reinstallation lock by deleting `pending.toml`** (R53, §3.8) is allowed after
  the diagnostic data is saved, but it **does not confirm** that the previous installation was completed:
  recovery is a new installation with a new id, the damaged release is not accepted again.
  A second manual lift (`current` deleted before `pending.toml`, then `init` with a different
  configuration) closes a state that holds evidence — save copies before it.
- **Root owner in quarantine** (§3.3): after a rare combination of failures the tree
  `/opt/df/staging/.quarantine/<id>.<n>` may be left owned by root; every installation
  writes its name to the journal as the warning `quarantine`. Harmless, but it does not go away by itself:
  `sudo rm -rf /opt/df/staging/.quarantine/<id>.<n>` — the name from the warning, without a trailing `/`
  and without wildcards.
- **The release Python without Tcl/Tk** (owner decision 25.10, spec §3.4): `tkinter`, `turtle`,
  `idlelib` are not available to the tools of the release.
- **The Linux loader (R26, accepted by the owner on 22.10 as a v1 limitation):** the trust model for
  the native dependencies of the approved CLIs does not cover the `glibc-hwcaps`/`tls` subdirectories and
  `ld.so.cache` entries outside `ld.so.conf`. Linux: measured on Ubuntu 24.04 (the stock image, which
  has none of them); a host with hwcaps packages or its own loader cache is outside what was measured.
- There must be no symbolic links on the path to `/opt/df` (a host where `/opt` is a link is not
  supported, §3.10).

### Why not `df`

The name `df` is taken by a standard OS command (free disk space), so the command is
`darkfactory`; there is no `df` in `PATH` and no alias. `df` remains the internal name of the package,
of the paths (`/opt/df`, `/etc/df`) and of the schemas.

### Acceptance

CI `df-stage1` (`.github/workflows/df-stage1.yml`): macOS arm64 and Ubuntu x86_64, root tests
only in disposable GitHub runners. Evidence —
`docs/evidence/2026-10-26-df-stage1-acceptance.md`. The live installation of the `core` profile from
the umbrella manifest (`be2c76f`) comes in two forms: in the root world of the tests (`<R>`, in-process,
`tests/df/test_acceptance_root_live.py`) and in the `/` layout by the command above as a process
(`tests/df/live_install.py`: the preparation by the section "Preparation", `sudo darkfactory doctor
--json` — level 1, `--help` of every entry point as an unprivileged user;
both forms read the administrative tree of the release: the precheck closure and `site/`);
the results are in evidence §9. Evidence §9 records the previous manifest `080f15e`; the re-pin to
`be2c76f` (devtools `291cb30`) was verified by the `df-stage1` runs 41807376276 and 41813353150
(PR #691), the record is the TODO item `df-core-repin-precheck`.

## DarkFactory installation: stage 2

The four roles — `df-exec`, `df-review`, `df-publisher` and `df-precheck` (stage 2b: the merge
precheck without the App key, spec §4.1) — and their wrappers in `/opt/df/libexec` (for `df-precheck` —
`/opt/df/libexec/df-precheck`, without arguments) and the sudoers are installed by
`darkfactory roles setup` on top of a healthy stage 1 installation. It needs an approved
`openssl` (the publisher signs a JWT, spec §3.7): a stage 1 installation does not have it, and `roles setup`
refuses before any change. First set the path, then set up the roles:

```sh
sudo darkfactory cli set openssl /usr/bin/openssl
sudo darkfactory roles setup
```

The path must pass the approved-CLI policy (spec §3.10, like `git` and `tar` above) on this
host: the check is made at `cli set`, in `doctor` and at every installation; if it does not pass — a refusal
with the reason, `install.toml` does not change. `cli set` sets only `openssl` and `gh` (above); a repeat
with the same value writes nothing. The operator of `roles setup` is `SUDO_USER`, otherwise `--operator <name>`.

If `doctor` says "installation not complete", only `sudo darkfactory
install` completes it (the other writers refuse while an installation is not complete). If it says "an
administrative operation is running or was interrupted", and nothing is running: with an installation not complete —
`sudo darkfactory install`, otherwise a repeat of the interrupted writer command as root
(`darkfactory install`, `models set` or `cli set`) closes it, even if it has nothing to change.
`roles setup` closes it too, but only after passing its own conditions (it needs `openssl`).

### Preparation (stage 2a)

The home directories of the roles are `/home/<role>` (Linux) and `/Users/<role>` (macOS); the chain of their
paths has the same requirements as in item 1 of "Preparation" of stage 1: owned by root, no write access for group and
others, no ACL. On the stock GitHub Ubuntu 24.04 image `/home` carries an ACL — the CI (`df-stage1`, job
`stage2a`, and `df-stage2-live`) runs `sudo chmod go-w /opt /home` and
`sudo setfacl -b /opt /home` before the installation. Only the classic `sudo` 1.9 is supported: with `sudo-rs`
`roles setup` refuses when installing the sudoers and names how to switch the alternative.

### GitHub accounts: `setup-agent`

The machine user and the App of a product are created by a human (spec §4.3); root enters the product into
`/etc/df/products.toml` by hand (the command that records a product is stage 3). Then root installs
the credentials the human made:

```sh
sudo darkfactory setup-agent app-key --app-id <N> --file <App key .pem>
sudo darkfactory setup-agent machine-token --file <file with the machine user token>
```

The source is read as data (a regular file, an absolute path, the expected form: PEM without
encryption; a single line `github_pat_…` or `ghp_…`) and is not deleted. The key goes to
`/etc/df/secrets/app-<N>.pem` (`df-publisher`, `0400`), the token — to
`~df-exec/.config/df/github-token` (`0600`). After the write come the checks: the publisher's `self-check`
(the App is installed only on the product repos) and `check-github` of the role `df-exec` (`GET /user` gives
the product's `machine_user`); a failed one is exit code 3. The result per product:
`sudo darkfactory doctor --product <id> --json` (level 2).

### Launching the roles: `darkfactory launch`, `darkfactory run`

- `darkfactory launch df-exec check|check-github`, `darkfactory launch df-review check` —
  without `sudo`: the command itself does `chdir("/")`, closes the descriptors and executes
  `sudo -n -u <role> /opt/df/libexec/df-launch <role> <operation>`.
- `darkfactory run start --product <id>` and `darkfactory run resume <run_id>
  [--accept-model-change --from-step N]` — also without `sudo` before the command: it calls
  `sudo /opt/df/bin/df-run-start …`, which records the run (`/var/lib/df/runs/`) and
  hands it to `df-exec`. In v1 the run stops at the probes after it is recorded: "isolation not
  confirmed", "model access not confirmed".
- A direct `sudo /opt/df/libexec/…` is **not supported**: on macOS `sudo` opens the caller's working
  directory as root before any `df` code (spec §4.2).

### Limitations of stage 2a

- In 2a the publisher's `merge` only routed the PR. Since stage 2b it merges PRs of the kind stop
  (the `df-precheck` precheck, the App attestation, `PUT` with `sha = head_sha`, the `squash` method);
  candidate and finalize — `refused: kind_unavailable_until_stage3: <kind>`, `brief/…` —
  `refused: brief_precheck_unavailable`, outside the forms — `refused: ambiguous_kind`.
- A stop merge is only on a release whose devtools pin contains `governance/act_precheck.py`:
  the administrative tree and the publisher's code are taken from that pin. A release with an old pin (for
  the `core` profile before the re-pin — the legacy `335188f`) does not execute a stop merge: its publisher is the stage 2a one
  and answers `refused: ambiguous_kind`; a tree with the 2b code without the `precheck serve` program
  is rejected by name ("release without precheck"), and `doctor --product` names the reason in
  the line `publisher.precheck`. This probe of `sudo darkfactory doctor --product` starts
  the real `precheck serve`, which first sends `SIGKILL` to `df-precheck` processes
  older than `REAP_AFTER` (230 s); `roles.precheck` lists them before the probe.
- The perimeter journal has no binding to the trust root: `perimeter-status` answers
  `unavailable: no_binding` (the `df-trust` binding is stage 3).
- One UID per role: a process of one run can name the `run_id` of another (a limit of the guarantee,
  spec §5.8, not a protection).
- The revocation of a release in `releases.toml` is written by `darkfactory update` (stage 4); in 2a only
  the acceptance fixture does it.
- A power cut for the perimeter SQLite has not been tested (outside v1).

### Publisher: the `unknown` outcome of a merge

The premise of the guarantee (owner decision 03.11): for the repositories it serves, the App merges
**only through one publisher** with its durable journal; other scripts, CI and independent
publisher instances do not use the App for merging. The merge `PUT` leaves at most
once per operation; there is no final refusal on a timer. On `unknown` the ownership of the PR
(`/var/lib/df/publisher/owners/`) is kept. The operator's procedure (spec §5.4):

1. Look at the state of the request: `sudo darkfactory doctor --product <id>` (the line
   `publisher.owners`) lists the PR ownerships without a final result — the product, the PR,
   the `request_id`, the last phase, the time; the reason is named by the evidence of the answer.
2. Repeat **the same** request (the same `request_id` and content): the publisher checks the facts
   on GitHub; a merge by the App bot with the verified head gives `done`, and the ownership is released.
3. If `unknown` persists and the PR is open — do not merge it by hand with the same App and do not repeat
   the `PUT` with another tool: that would break the premise. The PR is closed by the producer or
   the operator; the work continues with **a new PR** (the new number is not held by an ownership).
4. If the reason is `attestation_not_confirmed` — repeat the operation with a new `request_id`
   (a second attestation on the same head is harmless).
5. The ownership and phase files — never delete by hand: an ownership without a final result is
   released by nobody, and this is a property, not a failure.

The refusal `put_refused: <code>` (a 401/403/404 answer to the single `PUT`) is final: there was
no merge. If the reason is transient (a rate limit, the App's permissions), the operation is repeated with a new
`request_id` — the same request would return the stored refusal.

A damaged ownership file (`doctor`: "PR ownership file damaged", the line "broken")
holds only its own PR: requests to it get `refused: pr_busy`, it does not affect other PRs and
operations. Do not delete or edit the file — keep it for analysis; close the PR and
continue with **a new PR**, as in item 3.

### Acceptance of stage 2a

The root acceptance §4.5 without the merge rows — CI `df-stage1`, job `stage2a` (both OSes). The GitHub rows —
on the live stand: `.github/workflows/df-stage2-live.yml`, only `workflow_dispatch` on
`master` with the owner's approval (environment `df-stage2-live`: the secrets `DF_STAND_APP_KEY`,
`DF_STAND_MACHINE_TOKEN`, the variables `DF_STAND_REPO_ID`, `DF_STAND_APP_ID`,
`DF_STAND_INSTALLATION_ID`); the scenario is `tests/df/live_stand.py`. The stand is a personal private
repo without a ruleset (the Free plan): the control "a merge with the full App token — a state refusal 405" is provided by
a conflicting PR. Evidence — `docs/evidence/2026-10-30-df-stage2a-acceptance.md`.

## DarkFactory installation: stage 3a (trust)

The trust source is connected by `darkfactory setup-trust` (spec §6.2) in two phases. The perimeter
check is run by the human **without** `sudo`, with a temporary fine-grained PAT that only reads the two trust
repos (the PAT is read from the terminal without echo or from stdin and is stored nowhere); the binding is written by
root:

```sh
darkfactory setup-trust check --templates
darkfactory setup-trust check --policy-repo-id <id approval-policy> --trust-repo-id <id df-trust> --trust-branch main --out ~/setup-trust-report.json
sudo darkfactory setup-trust write --policy-repo-id <id approval-policy> --trust-repo-id <id df-trust> --trust-branch main --report ~/setup-trust-report.json --report-digest <digest from check> --history-token-file <history token file>
```

`check --templates` shows the content to be published (`source.env`, `epochs.yaml`,
`policy/*`) — the exact bytes, `<...>` is filled in by the human; the full `check` shows it too, then
reads the perimeter of both repos (the response codes are in the report, 403/404 is "not checked") and prints
the digest of the report and the write command. A stop: a plan without rulesets, `allow_rebase_merge = true`, the branch of
`source.env` is not the default branch of `approval-policy` (С-2), no mandatory branch rules, a private
repo. `perimeter_principal` is a stop as well: every collaborator with write/maintain/admin, a team with
push or higher, a deploy key with write access and a bypass of the type `Integration`/`DeployKey` must be in
`POLICY_ADMINS` (spec A §6.2 (a)); what could not be verified (a closed answer, a truncated list, a bypass without
a login, a non-standard role) `check` prints as "not checked" — the human confirms it. `write` verifies the digest and the arguments against the report (a report older than an hour is not accepted; the history
token file is yours, `chmod 600`), writes the history token profile
`/etc/df/history-gh` (`root:df-history`, `0750`/`0640`; the group is created by a repeat of
`sudo darkfactory roles setup`; a group not created by darkfactory is a refusal; the operator's
membership in already open Linux sessions takes effect from a new login), then `/etc/df/trust.toml`, then asks `trust-status`;
the evidence is `/var/lib/df/evidence/perimeter-<time>.json`. Without `--history-token-file` the binding
is not written (O14); `unavailable` after the write is "installation not finished", exit code 3. Changing the root —
both phases with `--rebind`. After acceptance the check PAT is revoked.
