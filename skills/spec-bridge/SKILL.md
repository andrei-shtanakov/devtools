---
name: spec-bridge
description: >
  Format an ecosystem improvement task as a tasks.md spec for spec-runner:
  from a Robin weekly self-review cluster, a fleet report finding, or an explicit user
  request — into a managed spec (draft) via PR to the owner repo of the changes.
  Trigger: "format a spec", "turn the cluster/finding into tasks", "file tasks for this
  failure", "spec bridge".
allowed-tools: Bash, Read, Grep, Glob, Write
---

# spec-bridge — from finding to executable spec

The bridge "observation → action" for the fleet agent. Constitution in `devtools/CLAUDE.md`:
sibling repos are read-only, delivery by PR; agent proposes — human approves.

## Step 1 — source and owner

Identify the input (one of):
- a cluster from `robin-runtime/var/selfreview/<date>.md` (each cluster already has
  "Proposed artifact");
- a finding from `prograph-vault/derived/fleet/fleet-*.md` ("Requires attention");
- a direct user request.

Identify the **owner repo** of the changes (ecosystem placement rule: the spec lives in
the repo whose code it changes). Not sure — ask the user, do not guess.

## Step 2 — fill the template

Base: `devtools/templates/tasks-spec-template.md`. Format authority:
`spec-runner/spec/FORMAT.md`. Requirements beyond the template:

- `generated_at` — now, ISO-8601; `status: draft` DO NOT change (approve is
  the human's prerogative; with spec_governance strict a draft is not executed).
- Provenance line `Source:` in each task — path to the cluster/report/record.
- Checklist: the last item of each task — a check (test/run), not an action.
- For Robin changes add to the checklist: "robin_regression suite green"
  (atp-platform examples/test_suites/robin_regression.yaml — step 4 gate).

## Step 3 — delivery by PR

```bash
cd ../<owner-repo>
git checkout -b spec/<short-name>
mkdir -p spec
# prefixed name to avoid collision with the repo's main tasks.md:
cp <filled-template> spec/<name>-tasks.md
git add spec/ && git commit -m "spec: <name> (draft, fleet-agent)"
gh pr create --fill 2>/dev/null || echo "gh not available — branch ready, PR manually"
```

In the PR description: source (link to cluster/report), and that the spec is a draft,
execution after approve (`spec-runner run --strict --spec-prefix=<name>-`).

## Step 4 — after approve (done by the human)

The human sets frontmatter to `status: approved` (or via
`spec-runner spec approve`), then `spec-runner run --strict
--spec-prefix=<name>-` in the owner repo. The fleet agent does not launch execution.
