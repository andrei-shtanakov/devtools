# DarkFactory

DarkFactory is a pipeline that takes work from a stakeholder interview to a
reviewed pull request with code. A person confirms the brief, answers the
questions that need a decision, runs the manual checks and merges; agents do
the rest.

This repository, `devtools`, is the core of that pipeline: the spec loop, the
task bridge, review / accept / merge, and `dfl` (DarkFactory lite), the
one-command entry for a single developer.

This page is the map of the DarkFactory path: how you install it and drive a
run, who takes part, what each repository hands to whom, and where the
artifacts live. Status as of 26 November 2026.

- The same map as a standalone page with the full diagram:
  [DarkFactory Map.html](DarkFactory%20Map.html) (download and open in a
  browser; GitHub shows HTML files as source).
- The full reference for this repository — every tool, the strict
  installation (stages 1–3), the configuration: [README_FULL.md](README_FULL.md).
- The step-by-step guide for colleagues:
  [docs/darkfactory-for-colleagues.en.md](docs/darkfactory-for-colleagues.en.md)
  (in Russian: [docs/darkfactory-for-colleagues.md](docs/darkfactory-for-colleagues.md)).

## Contents

- [Connection diagram](#connection-diagram)
- [The DarkFactory path, step by step](#the-darkfactory-path-step-by-step)
- [Installation](#installation)
- [1. Repositories in the pipeline](#1-repositories-in-the-pipeline)
- [2. Links between repositories](#2-links-between-repositories)
- [3. Who creates artifacts and where they live](#3-who-creates-artifacts-and-where-they-live)
- [4. Whose outputs feed whose inputs](#4-whose-outputs-feed-whose-inputs)
- [Where the chain is broken](#where-the-chain-is-broken)

## Connection diagram

The path covers five repositories: `devtools`, `discovery`, `spec-runner`,
`steward` and `dispatcher` (one package).

```mermaid
flowchart LR
    operator["operator<br/>subject · answers · merges code"]
    skill["darkfactory skill<br/>Claude Code and Desktop"]
    dfl["dfl (DarkFactory lite)<br/>test mode · no sudo"]
    steward["steward<br/>gate-check · review kit"]
    dispatcher["dispatcher<br/>packages/plan-fields only"]
    discovery["discovery<br/>interview chat → brief"]
    devtools["devtools<br/>spec-loop · task_bridge<br/>review / accept / merge"]
    runner["spec-runner<br/>run → code"]
    product[("product repo<br/>your repo after dfl init-repo")]

    operator -- subject --> dfl
    operator -.-> skill
    skill -- "calls dfl" --> dfl
    dfl -- "dfl run" --> devtools
    steward -. "bundle gate" .-> devtools
    dispatcher -. "plan fields" .-> devtools
    discovery -- brief --> devtools
    devtools -- "tasks spec" --> runner
    devtools -- "PRs: init-repo, brief, bundle, tasks · review, merge" --> product
    runner -- "integration PR" --> product
```

The solid arrows are the main data path of a single run, starting from the
operator's subject. `dfl` (the `lite/` package of `devtools`) is the
one-command entry for a single developer on their own Mac or Linux box and
their own repo, in test mode. The `darkfactory` skill drives the same `dfl`
from a conversation in Claude Code or Claude Code Desktop and never writes the
run files itself. `steward` and `dispatcher` are not installed separately:
they come in as pinned Python dependencies of `devtools`.

## The DarkFactory path, step by step

One command, `dfl run --subject '…'`, carries a piece of work from a subject
to a reviewed pull request with code. Every call moves the run exactly one
step forward and prints what comes next; a stop is a status, not a crash, and
`dfl run` resumes it.

`dfl run` first asks what kind of project this is (or takes it from
`--track personal|enterprise`):

| | Personal track | Enterprise track |
|---|---|---|
| Interview | free conversation, ≤ 20 questions; the agent spots contradictions and asks again | discovery's structured frames (customer, then engineer); brief contract v1.3 with an enterprise customer questionnaire |
| Brief approval | the agent retells the brief, your "yes" is the approval | brief PR — you merge it; `discovery approve` mirrors the merge |
| Spec parts | brief → design → decomposition | charter → requirements → behaviour spec → design → acceptance → decomposition |
| Spec approval | spec PR merged by the agent (test mode) | part by part ("waves"); in test mode tasks and candidate PRs are approved and merged by the runner |
| Code | spec-runner, test-first, integration PR | same |
| Your merge | the code PR — the only human act | the brief PR and the code PR |

Along the way:

- **Interview as a chat.** Questions appear in the terminal; you answer in
  plain text, an empty line sends. `/стоп` (or Ctrl-C/Ctrl-D) pauses without
  losing anything. If a feature has no way to be checked, the agent proposes
  a check in your own words and asks "is that right?". `dfl interview` shows
  what has been collected; `dfl correct '…'` fixes it with one sentence.
- **Semantic review of every spec part (edge-check).** A reviewer model
  checks each part. Editorial findings are fixed by the agent; real decisions
  ("deadline or limit?") come to you one at a time with 2–3 options, one
  recommended. Dropping or downgrading a requirement you didn't choose rolls
  the rewrite back. Decisions are journalled (`edge-decisions.jsonl`) and
  never asked twice.
- **Optional review pause.** `dfl run --review design,decomposition` (or
  `[review] pause_after` in the config) stops after the named parts so you can
  read the file and send remarks before the run goes on.
- **Visible implementation.** While spec-runner codes, `dfl` prints one line
  per task event (▶ started, ✓ done, ↻ retry) and a live timer for the
  current task; a stopped runner with a partial integration PR is reported
  and stopped, not restarted on a new branch.
- **Manual checks before "done".** Checks of `kind: manual` are not executed
  by the pipeline, so `dfl` asks about each one (done / not done / accept with
  a caveat), posts the answers as one comment on the code PR and opens an
  issue for each "not done".
- **Your merge.** `dfl run` ends with "code PR reviewed: `<url>`; the merge
  is yours". The agent never merges your code in test mode.

Without a terminal (CI, scripts, the Claude Code / Desktop skill) the run
parks on the pending question: `dfl pending` shows it, `dfl reply --id …
--text …` answers it, `dfl run` continues. When something breaks, `dfl log`
shows the last call's full output and `dfl report` files a redacted issue in
`devtools` (only after you confirm `y`). `dfl abandon` moves a run aside,
reversibly.

## Installation

One install covers the DarkFactory path: DarkFactory lite (`dfl`), on your
own Mac or Linux box, without sudo.

**What you need.** macOS or Linux; `git`, `gh`, `uv`, `claude`, `make`, `jq`;
one GitHub account (it is author, reviewer and human at once in test mode).
`sudo` is needed only for the system packages below, not for DarkFactory
itself.

```sh
# macOS (Homebrew)
xcode-select --install          # git and make, if missing
brew install gh jq uv
curl -fsSL https://claude.ai/install.sh | bash

# Linux (Ubuntu/Debian; same packages on other distros)
sudo apt update && sudo apt install -y git make jq gh
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -fsSL https://claude.ai/install.sh | bash

# Both: sign in
gh auth login                   # GitHub.com, HTTPS, the account you will work under
claude                          # sign in on first start, then /exit
```

`uv` and `claude` land in `~/.local/bin`; if they aren't found, add it to
`PATH` and reopen the terminal. Over plain `ssh host 'cmd'` the profile isn't
read — use `ssh host 'bash -lc "dfl status"'`. If `which -a gh` lists several
copies, keep one fresh one.

**Install.**

```sh
git clone https://github.com/andrei-shtanakov/devtools ~/darkfactory/devtools \
  && sh ~/darkfactory/devtools/install.sh   # options: --login <github-login> --yes
```

`install.sh` checks the OS, the six tools and the `gh` login, runs
`uv sync --frozen` for `devtools` — this brings in `steward` (bundle
gate-check) and dispatcher's `packages/plan-fields` package (plan-field
parsing) as pinned Python dependencies — and starts the installer, which:

- clones the components pinned in `lite/components.toml` next to `devtools`
  in `~/darkfactory/`: `discovery` (a project dependency) and `spec-runner`
  (installed as a tool, giving `spec-runner run`);
- installs the Claude Code skill `~/.claude/skills/darkfactory` for Claude
  Code and Desktop (a re-install replaces it whole);
- writes `~/.config/darkfactory/config.toml` (`mode = "test"`, your GitHub
  login in every role; an existing config is never overwritten);
- writes the wrapper `~/.local/bin/dfl` and prints an `export PATH=…` line if
  that directory isn't on `PATH`.

**Prepare your repo** (default branch, clean tree, `origin` on GitHub):

```sh
cd ~/code/my-repo
dfl init-repo   # opens a PR with profiles, review kit, spec-runner config and .gitignore lines
```

Merge that PR yourself and `git pull`. `init-repo` refuses — with a reason
and a fix — if the default branch requires an approving review (GitHub won't
let one account approve its own PR), if target files already exist, or if a
previous attempt left a `darkfactory/init-repo` branch behind.

**Run.**

```sh
dfl run --subject 'add CSV export of reports'   # interview → brief → spec → code
dfl run                                          # after each merge or stop: next step
dfl status                                       # runs of this repo and what comes next
dfl -v run                                       # more output: -v hints, -vv state, -vvv everything
```

**What test mode switches off** (printed on every call as "test mode: 11
checks relaxed"; full list in `dfl status -v`): no separate approval policy
(the approver is `accounts.human`), no authoring sandbox (Claude runs as your
user), no target allow-list beyond `targets.toml`, review verdicts posted as
comments instead of approvals, no trust root, tasks / candidate PRs approved
and merged by the runner after green checks, repos without CI don't wait for
checks, and one account may be both human and agent. The code PR is still
yours to merge. `criteria-close` is not supported in test mode.

**Update.** `git pull` in `~/darkfactory/devtools` and re-run `install.sh`:
it moves the components to their new pins and rewrites `dfl`, never the
config. It refuses while a run is unfinished (finish it with `dfl run` or
`dfl abandon`), on local changes in a component clone, or on an unexpected
branch or `origin`.

## 1. Repositories in the pipeline

| Repo | Role | Stage | Status |
|---|---|---|---|
| discovery | Interview runtime → discovery-brief; `discovery approve`; `discovery show` (read-only session view); reads the DarkFactory config | R1 | driven by `dfl` |
| devtools | spec-loop, task_bridge, review-pr, accept-pr, merge-pr / human-merge, §I12, edge-check, criteria-oracle; `lite/` (`dfl`), the `darkfactory` skill | R3, R4, R5 | core |
| steward | Policies, gate-check (mandatory act mode), approval-facts v3, gate catalogue v3 | R3 | pinned dependency of devtools |
| spec-runner | Executes the tasks spec → integration PR; its state DB feeds `dfl`'s progress lines | R4 | v5.0, pinned by `dfl` |
| dispatcher | Only its `packages/plan-fields` package: plan-field parsing | — | pinned dependency of devtools |
| eng-helper, ssd-runner | Product repos the live runs were made on | target | live `dfl` runs (November) |

## 2. Links between repositories

| From → to | Link type | What is passed |
|---|---|---|
| operator → devtools `dfl` | CLI in the product repo's directory | subject, interview answers, decisions, review remarks, manual-check verdicts |
| devtools → discovery, spec-runner | pinned clones from `lite/components.toml` (`dfl`) | installed component versions |
| devtools → discovery | vendored DarkFactory config loader (`df_config`), re-pinned on each config change | mode, accounts, `[review]` table |
| discovery → devtools | brief contract + CLI (`start/status/answer/brief/show`) | brief; S-need calls discovery as a subprocess |
| devtools → discovery | inbox issue (ADR-ECO-006) | improvement requests |
| steward → devtools | pinned Python dependency + call to `gate-check --emit-verdicts`; its review kit is copied into the product repo by `dfl init-repo` | merge policy, gate verdicts, approval facts v3 |
| devtools → product repo | PRs | init-repo, brief, bundle, candidate, tasks |
| devtools → spec-runner | tasks-grammar contract, live probe | tasks spec |
| spec-runner → product repo | integration PR | code and tests |
| devtools → product repo | PR review from the reviewer account (comment in test mode), accept, merge by policy | verdict, `merged_by`, manual-check comment, "not done" issues |
| devtools `dfl report` → devtools | public issue after explicit `y` | redacted failure report |
| dispatcher → devtools | pinned Python dependency, the `packages/plan-fields` package only | plan-field parsing |
| product repo → tools | issues per ADR-ECO-006, one direction only | findings from product development |

## 3. Who creates artifacts and where they live

| Artifact | Creator | Location |
|---|---|---|
| DarkFactory config | `install.sh` | `~/.config/darkfactory/config.toml` |
| Installed components (lite) | `install.sh` | `~/darkfactory/{devtools,discovery,spec-runner}`, `~/.local/bin/dfl`, `~/.claude/skills/darkfactory` |
| Call logs, last failure | `dfl` | `$XDG_STATE_HOME/darkfactory/{logs,failures}/<repo-key>/` (last 20 logs) |
| Interview journal | discovery | `$DISCOVERY_HOME/sessions/<id>/journal.jsonl` (local, 90 days) |
| discovery-brief | `discovery brief --out` | product: `workstreams/<ws-id>/spec/00-discovery/` |
| brief PR and `approval-request.yaml` | devtools spec-loop | product, branch `brief/*` |
| Brief sign-off `approved` | `discovery approve` on human merge (enterprise); your "yes" (personal) | brief frontmatter |
| Bundle: 00-charter, 10-requirements, 20-design, 25-acceptance, 30-decomposition | devtools spec-loop (S2–S3) | product: `workstreams/<ws-id>/spec/NN-*.md` |
| 15-behaviour-spec | devtools spec-loop | same place |
| Node approval stamps | devtools `approve_node` + merge | GitHub facts (`mergedBy`), node frontmatter |
| Run ledger | devtools spec-loop | `devtools/out/governance-runs/<run-id>/run.json` (rebuildable from GitHub); personal track: `out/personal-runs/` |
| Edge-check decisions | you, via `dfl` | `<run-id>/edge-decisions.jsonl`; accepted findings named in the candidate PR |
| Abandoned runs | `dfl abandon` | `out/governance-runs-abandoned/<UTC time>/`, `out/personal-runs-abandoned/` (reversible) |
| S8 gate-verdicts | `steward --emit-verdicts` | product: `workstreams/<ws-id>/evidence/s8-gate-verdicts.jsonl` |
| Tasks spec | devtools task_bridge | product: `spec/<ws-id>-tasks.md` |
| Criteria oracle `CODE:BEH-NN` | devtools `criteria-*` | bundle, `workstreams/codes.toml`, tokens in tests |
| State DB, logs, claims | spec-runner | `spec/.executor-*state.db`, `.executor-*logs/` (local) |
| TDD waivers and measurements | human + spec-runner | `spec/.tdd-evidence/{waivers,measurements}/` |
| Code and tests | spec-runner | product tree, integration PR |
| Review verdict | devtools `review-pr.sh` | PR review on GitHub (comment in test mode), `verdict/v1` |
| Manual-check verdicts | you, via `dfl` | one comment on the code PR; an issue per "not done" |
| Merge | `merge-pr.sh` or a human via `human-merge.sh` | GitHub fact (`merged_by`) |
| Pipeline profiles, review-context | `dfl init-repo` / devtools wave + human | product: `profiles/*.yaml`, `scripts/review/`, `.github/codex/review-context.txt` |
| Live-run evidence | operator | `<repo>/docs/evidence/<date>-*.md` |

## 4. Whose outputs feed whose inputs

| Output | Producer → consumer | How it is used |
|---|---|---|
| Subject and answers | operator → `dfl` → discovery / spec-loop | the interview, edge-check decisions, review remarks, manual checks |
| DarkFactory config | install → devtools, discovery | mode (`test` / `strict`), accounts, harness, review pauses; no hard-coded identities |
| Interview journal | discovery → `discovery brief` | the brief is re-derived from the journal every time |
| discovery-brief | discovery → devtools spec-loop (S2) | G-NN and FR-NN carried over with traceability; the brief hash becomes the charter's upstream |
| Brief sign-off | `discovery approve` → devtools `brief_input` | without it the engineer run refuses; the customer route doesn't read the status |
| Merge policy | steward → devtools `merge_gate`, `spec_loop` | S7 always goes to `waiting_human_merge` (strict) |
| Bundle 00–30 | devtools → edge-check, steward gate-check, task_bridge, criteria | per-part semantic review; S4/S8 gates; decomposition into tasks; 15 and 25 are the product-verification oracle |
| Node approvals | human or runner (test) via devtools → next wave, §I12 finalize | pinned by content hash; a change to an upstream node makes downstream ones stale |
| S8 gate-verdicts | steward → devtools runner | fail-closed without the file; travels inside the tasks PR |
| Tasks spec | devtools → spec-runner | `run` after approval |
| spec-runner state DB | spec-runner → `dfl` | read-only progress lines and the live task timer |
| Integration PR | spec-runner → devtools review → accept → merge | review by the reviewer account; agent merge by policy (ADR-ECO-011) in strict, your merge in test |
| Review verdict | devtools review-pr → merge_gate, accept-pr | approve unlocks the merge |
| Merge facts | GitHub → devtools | durable source of truth for the ledger, S7 and §I12 |
| `CODE:BEH-NN` tokens | code in product → devtools `criteria-close` | causal confirmation of criteria (strict only) |
| Profiles, review-context | `dfl init-repo` + human → spec-loop, review-pr | run configuration in the product repo |
| Failure reports | `dfl report` → devtools issues | redacted, sent only after confirmation |
| Development findings | product repo → tools | issues per ADR-ECO-006 |

## Where the chain is broken

- **Feedback loop.** There is no post-run requirements ledger yet (deferred
  items, defects, issues); it is planned (devtools#792).
- **Test mode only.** Live runs go through `dfl` in test mode: one GitHub
  account acts as author, reviewer and human, and there is no authoring
  sandbox. A strict set-up with separate roles is not part of this path yet;
  its installation is described in [README_FULL.md](README_FULL.md).
- **Known limits of `dfl`.** edge-check is nondeterministic and its rules can
  pull one spot in two directions (devtools#728); resuming a stopped
  implementation on the same branch waits for spec-runner#678; the interface
  is English by default (`--lang ru` / `DFL_LANG=ru` switch to Russian; runs
  started before the default changed stay Russian). The pipeline text that
  comes from `governance/` — stop reasons, gate findings, GitHub texts — is
  English in every run; a few of its lines are still Russian (the config
  refusals of `df_config`, artifact text, journal markers of test mode — the
  list is in [README_FULL.md](README_FULL.md), devtools#769).

Sources: `install.sh`, `lite/components.toml`, `pyproject.toml`,
`governance/`, `lite/`, `docs/darkfactory-for-colleagues.md`,
[README_FULL.md](README_FULL.md).
