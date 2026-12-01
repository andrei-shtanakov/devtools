---
name: fleet-check
description: >
  Periodic check of the ATP-ecosystem repository fleet: uncommitted files,
  ahead/behind relative to upstream, open PRs, issues, security alerts per repo.
  Generates a markdown report for prograph-vault derived/fleet/ and delivers it via PR.
  Trigger: "check the fleet / repository state / fleet check", at the start of a work
  session, or on a schedule (e.g. every morning).
allowed-tools: Bash, Read, Grep, Glob, Write
---

# fleet-check — fleet repository state check

Runs from `devtools/`; workspace is the parent directory. Follow the constitution in
`devtools/CLAUDE.md`: sibling repos are read-only, delivery by PR.

> Skill installation in a project: copy/symlink this directory to
> `.claude/skills/fleet-check` (same pattern as `install-skills.sh` in prograph-vault).

## Step 1 — snapshot

```bash
cd devtools/
uv run --project ../github-checker github-checker snapshot --workspace .. > /tmp/fleet-snapshot.json
```

- If `gh` is not authorised — the snapshot degrades to git-only by itself and writes
  the reason to `gh_error`; that is normal, the report will be partial.
- If `uv` is unavailable — fallback: from the `../github-checker` directory run
  `python3 -m github_checker.main snapshot --workspace ..` with any python ≥3.11
  that has pydantic installed.

## Step 2 — report

```bash
python3 fleet_report.py --input /tmp/fleet-snapshot.json           # to stdout
python3 fleet_report.py --input /tmp/fleet-snapshot.json --out /tmp # to file
```

Show the user the "Requires attention" section as text in the chat.

## Step 3 — deliver to KB (PR, not direct commit)

Target location: `../prograph-vault/derived/fleet/fleet-<host>-<date>.md`.

```bash
cd ../prograph-vault
git checkout -b fleet-report/$(date +%Y-%m-%d)
mkdir -p derived/fleet
python3 ../devtools/fleet_report.py --input /tmp/fleet-snapshot.json --out derived/fleet/
git add derived/fleet && git commit -m "fleet: report $(date +%Y-%m-%d)"
gh pr create --fill 2>/dev/null || echo "gh not available — branch ready, create PR manually"
git checkout -
```

Important: the `derived/fleet/` writer is not yet registered in the vault constitution —
until the ADR is accepted, note this in the PR description and do not merge without the
maintainer.

## Step 4 — actions from findings

- Uncommitted / out-of-sync — notify the user, do not fix it yourself.
- System problems (contract drift — `make drift`, conformance —
  `make conformance`) — suggest creating a `tasks.md` spec for spec-runner in the owner
  repo; spec creation is also done via PR.
