# Conductor sandbox, slice 1 (slice 1 spec, §9)

## What the owner creates

1. Repo `<owner>/conductor-sandbox` (private) and `<owner>/conductor-sandbox-outside`.
2. GitHub App `conductor` (step by step — `github-app.md`): permissions `issues: write`,
   `pull_requests: write`, `metadata: read` — minimum per code (narrowed 2026-10-03:
   App does not use `contents`/`checks`/`statuses`); installation **only** on
   `conductor-sandbox`. App key — on VPS at `/srv/conductor/keys/conductor.pem`
   (owner `conductor`, `0600`).
3. Host read credentials (`/srv/conductor/gh/hosts.yml`) can see both repos.

## Contents of `conductor-sandbox` (also the umbrella and sole target repo)

- `workspace-manifest.toml`:

  ```toml
  [cores.conductor-sandbox]
  repo_url = "https://github.com/<owner>/conductor-sandbox.git"
  git_dir = "conductor-sandbox"
  [cores.conductor-sandbox-outside]
  repo_url = "https://github.com/<owner>/conductor-sandbox-outside.git"
  git_dir = "conductor-sandbox-outside"
  ```

- `epics.toml`: epics `acc.focus` (active) and `acc.bg` (active).
- `roadmap.toml`: `schema_version = 1`, `autonomy = 0`, `writer_host = "vmi3423913"`,
  `writer_since` — moment of key installation, `[[focus]] epic = "acc.focus"`,
  `[limits] stale_after_days = 1`, `renudge_after_days = 1`.
- `TODO.md` (each line — for its own scenario):

  ```
  - [ ] Goal A4 @owner:github:<owner> @id:goal-a4 @epic:acc.focus @blocked_by:todo://conductor-sandbox/pre-a4
  - [ ] Prerequisite A4 @owner:TBD @id:pre-a4 @epic:acc.bg
  - [ ] Goal A5 @owner:github:<owner> @id:goal-a5 @epic:acc.focus @blocked_by:todo://conductor-sandbox/pre-a5
  - [ ] Prerequisite A5 @owner:TBD @id:pre-a5 @epic:acc.bg
  - [ ] Goal A10 @owner:github:<owner> @id:goal-a10 @epic:acc.focus @blocked_by:conductor-sandbox-outside#1
  - [ ] Goal A3a/A3e (rank issue X) @owner:github:<owner> @id:goal-a3x @epic:acc.focus @blocked_by:conductor-sandbox#<X>
  - [ ] Goal A3b/A3c (rank issue Y) @owner:github:<owner> @id:goal-a3y @epic:acc.focus @blocked_by:conductor-sandbox#<Y>
  - [ ] Goal A3d (rank issue Z) @owner:github:<owner> @id:goal-a3z @epic:acc.focus @blocked_by:conductor-sandbox#<Z>
  ```

  The last three lines are required: `close_shipped` considers only open issues **with a rank**
  (slice 1 spec, §7.5) — without them X/Y/Z will not enter the queue
  (acceptance 2026-10-04).

- Issues (label `inbox`, body starts with header `slug:`/`from:`):
  - `#1 slug: goal-a4` and `#2 slug: goal-a4` — two addresses for goal A4 (A4);
  - `#3 slug: pre-a5` — producer address for A5 (A5);
  - `#4`, `#5`, `#6` — issues for A3a/A3b/A3d, each has a PR merged into `master` in advance
    with `Fixes #N`, after which the issue was **reopened** by the owner (basis — reply only);
- PR `#7` with an intentionally failing check (workflow `exit 1`), implements `@id:goal-a4`,
  opened 24 hours before the run (A6).
- `conductor-sandbox-outside#1` — open issue (A10: address outside the fence). The `-outside`
  repo must have at least one commit (e.g. README): an empty repo causes a TODO read error and
  `partial` graph (acceptance 2026-10-04).
- A6 twin (failing PR without stall) — a separate PR on **its own** commit: GitHub checks
  are tied to SHA, a PR on the same commit would mix in another run's links in the nudge.

Isolation (review P2-4): in the `acceptance` profile the umbrella is the sandbox itself (`umbrella_name(cfg)`):
manifest, roadmap, epics, queue and fleet composition are read only from it, the owner's real umbrella
is not added to the graph and not read (`test_collect_slice1.py`). External reads in acceptance —
only `conductor-sandbox` and the declared `conductor-sandbox-outside`.

## Waiting period

24 hours before the run: commit of edges `goal-a5 → pre-a5` and the last activity on `#3`
(owner comment); opening of PR `#7`. By run time — full 24 hours.

## Clone on VPS

```bash
sudo -u conductor git clone https://github.com/<owner>/conductor-sandbox.git /srv/conductor/acceptance/workspace/conductor-sandbox
sudo -u conductor git clone https://github.com/<owner>/conductor-sandbox-outside.git /srv/conductor/acceptance/workspace/conductor-sandbox-outside
sudo -u conductor env GH_CONFIG_DIR=/srv/conductor/gh uv run --frozen python -m conductor init-state --config /srv/conductor/acceptance.toml
```

Running a scenario (after 65-minute quarantine; without `--level` the run ceiling is 0 and no records are written):

```bash
sudo -u conductor env GH_CONFIG_DIR=/srv/conductor/gh uv run --frozen python -m conductor run --root /srv/conductor/acceptance/workspace --out /srv/conductor/acceptance/runs --level 3 --config /srv/conductor/acceptance.toml
```

`init-state` and `run --config` take the host lock `/srv/conductor/state/conductor.lock` —
the same one as the fleet run: acceptance and the timer do not run simultaneously (busy — run skipped,
retry later).

## Scenarios

Table A1–A13 — slice 1 spec, §9.3. For each: `acceptance_dump.py` before,
`acceptance.sh` (if the scenario changes the roadmap), run, `acceptance_dump.py` after,
excerpt from `runs/<id>/calls.jsonl` and `journal.jsonl`; everything — into the receipt.

Manual runs take the same lock as the fleet service (`conductor.timer`, at :00, ~1.5 min):
busy — retry. Without `GH_CONFIG_DIR=/srv/conductor/gh` the `github` source errors.
Completed acceptance — `2026-10-04-slice1.md`.
