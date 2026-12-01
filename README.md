# devtools — DarkFactory

Workspace tooling for the AI-orchestrators ecosystem. Lives as a sibling repository in
`all_ai_orchestrators/`; all tools operate over the **parent** directory (the workspace)
and are strictly READ-ONLY toward other repos — any changes go to them only through PRs.

---

## What is DarkFactory?

**DarkFactory** is a pipeline that takes work from a stakeholder interview to a reviewed
pull request with code. A person confirms the brief, answers the questions that need a
decision, runs the manual checks and merges; agents do the rest.

**Five repositories** make up the pipeline: `devtools`, `discovery`, `spec-runner`,
`steward` and `dispatcher` (one package).

The DarkFactory path: interview → brief → spec (design + decomposition) → code →
reviewed PR, with one command: `dfl run --subject '…'`.

See [DarkFactory Map.html](DarkFactory%20Map.html) for the full visual map — connection
diagram, step-by-step path, repository table, artifact locations.

---

## Quick start (DarkFactory lite, test mode)

**Prerequisites:** macOS or Linux; `git`, `gh`, `uv`, `claude`, `make`, `jq`; one GitHub account.

```sh
# macOS
xcode-select --install
brew install gh jq uv
curl -fsSL https://claude.ai/install.sh | bash

# Linux (Ubuntu/Debian)
sudo apt update && sudo apt install -y git make jq gh
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -fsSL https://claude.ai/install.sh | bash

# Both: sign in
gh auth login
claude   # sign in on first start, then /exit
```

**Install devtools and DarkFactory lite:**

```sh
git clone https://github.com/andrei-shtanakov/devtools ~/darkfactory/devtools \
  && sh ~/darkfactory/devtools/install.sh
```

`install.sh` checks the tools, runs `uv sync --frozen`, clones pinned components
(`discovery`, `spec-runner`), installs the `~/.claude/skills/darkfactory` Claude Code
skill, writes `~/.config/darkfactory/config.toml` (test mode), and creates the
`~/.local/bin/dfl` wrapper.

**Prepare your repo** (default branch, clean tree, `origin` on GitHub):

```sh
cd ~/code/my-repo
dfl init-repo    # opens a PR with profiles, review kit, spec-runner config
                 # merge it yourself, then git pull
```

**Run:**

```sh
dfl run --subject 'add CSV export of reports'   # interview → brief → spec → code
dfl run                                          # resume after each merge or stop
dfl status                                       # list runs and what comes next
dfl log                                          # last call's full output
dfl report                                       # file a redacted issue (confirms y first)
```

---

## Repositories in the pipeline

| Repo | Role | Status |
|---|---|---|
| `devtools` | spec-loop, task_bridge, review/accept/merge, edge-check; `lite/` (`dfl`), `darkfactory` skill | **core** |
| `discovery` | Interview runtime → discovery-brief; `discovery approve/show` | driven by `dfl` |
| `steward` | Policies, gate-check, review kit | pinned dependency of devtools |
| `spec-runner` | Executes tasks spec → integration-PR; feeds `dfl` progress lines | v5.0, pinned by `dfl` |
| `dispatcher` | `packages/plan-fields` only: plan-field parsing | pinned dependency of devtools |

---

## Fleet tooling (devtools as the fleet agent)

This repo is the home of the **fleet agent**: the single control point of the
polyrepo workspace. The agent observes fleet state and **acts only indirectly** —
through PRs to other repos and `tasks.md` specs for spec-runner.

```bash
make morning       # fetch + status + inbox scan (daily ritual)
make snapshot      # JSON of fleet state (git + GitHub)
make fleet-report  # fleet_report.py → markdown report
make drift         # vendored-contract drift
make conformance   # agent-id catalog ↔ consumers
make inbox         # cross-repo requests: received and not yet accepted
make issues        # fleet issue TUI
```

---

## Detailed documentation

| File | Contents |
|---|---|
| [ADDITIONAL_INFO.md](ADDITIONAL_INFO.md) | Full tool reference, CLI details, behaviour runner, DarkFactory config and installation (English) |
| [ADDITIONAL_INFO_RU.md](ADDITIONAL_INFO_RU.md) | Same in Russian — full documentation in Russian |
| [DarkFactory Map.html](DarkFactory%20Map.html) | Visual map: connection diagram, step-by-step path, all artifact locations |
| [docs/darkfactory-for-colleagues.md](docs/darkfactory-for-colleagues.md) | Colleague setup guide with what test mode switches off |
