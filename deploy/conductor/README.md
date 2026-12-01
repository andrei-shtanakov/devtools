# conductor on VPS — slice 0 (advisor, level 0)

Slice 0 **writes nothing** to the fleet: a run reads clones and GitHub and writes a
snapshot to `/srv/conductor/state/runs/<run_id>/`. No GitHub App required.

1. `sudo GIT_BASE=https://github.com/andrei-shtanakov deploy/conductor/setup.sh` —
   clones via https without a key (like `deploy/r16/`) and with **full** history: a
   shallow clone gives wrong wait ages and deletion history, conductor treats it as a
   read error. Repos added to the manifest later — re-run `setup.sh`.
   `gh` — **not below 2.48** (`gh api --paginate --slurp` is required): the Ubuntu
   package is older, install from the official repository https://cli.github.com/packages;
   `setup.sh` checks the version and stops on an old one.
2. `gh` authorised **read-only**: a classic PAT **with no scopes** from `ai-prosto`
   (https://github.com/settings/tokens/new) — the entire fleet is public, such a token
   reads only public content and writes nothing; a separate account does not use the
   owner's API limit. Fine-grained won't work: it does not give access to another
   account's repo (lesson from `deploy/r16/`). `gh auth login --with-token` rejects a
   no-scope token, so it is written to `hosts.yml` with hidden input:

   ```bash
   ssh -t admin@<vps> "sudo -u conductor bash -c 'umask 077; read -rsp \"token: \" T; echo; printf \"github.com:\n    oauth_token: %s\n    user: ai-prosto\n    git_protocol: https\n\" \"\$T\" > /srv/conductor/gh/hosts.yml; echo written'"
   ```

   Check: `sudo -u conductor env GH_CONFIG_DIR=/srv/conductor/gh gh api
   rate_limit -q .resources.core` — `limit` 5000 (60 — token not picked up).
3. Trial run: `sudo systemctl start conductor.service`,
   `journalctl -u conductor -n 50`, snapshot — in `state/runs/`.
4. Enable the timer: `sudo systemctl enable --now conductor.timer`.
5. VPS `hostname` — the value of `writer_host` in the umbrella `roadmap.toml` (in
   slice 0 it is used only for reporting; writing starts from slice 1).

Code update: `sudo -u conductor git -C /srv/conductor/devtools pull --ff-only`.

## Slice 1 — writing (owner steps)

1. Create a GitHub App and key (permissions — `docs/conductor/acceptance/sandbox.md`,
   p. 2), place the key at `/srv/conductor/keys/conductor.pem`
   (`conductor:conductor`, `0600`).
2. Complete the sandbox acceptance (`docs/conductor/acceptance/sandbox.md`), fill in
   the receipt using template `docs/conductor/acceptance/TEMPLATE-slice1.md`.
3. Install the App on fleet repos; copy `deploy/conductor/conductor.toml.example`
   to `/srv/conductor/conductor.toml` (`0600`), fill in `app_id` and `installation_id`.
4. `sudo -u conductor uv run --frozen python -m conductor init-state --config /srv/conductor/conductor.toml`
   (run from `/srv/conductor/devtools`; record quarantine — 65 minutes).
   `init-state`, `run --config` and `--recover` take the host lock
   `/srv/conductor/state/conductor.lock` (`[run] lock` in config) themselves:
   if occupied — the command does not execute (`run` — skip run with code 0,
   `init-state` — code 4).
5. Shadow: install drop-in `deploy/conductor/writer.conf` (command — in its header).
   It runs `run --level 3 --config …` without an external `flock` (the process takes
   the lock itself). Without `--level` the run ceiling is 0 (§2.4): a manual write
   run also needs `--level`. One week of hourly runs with `shadow = true`,
   `autonomy = 0`.
6. Stages: remove shadow (`shadow = false`), then by edits to the umbrella
   `roadmap.toml`: `autonomy = 1`, `enabled_actions` = `["owner_queue"]` →
   `+ notify_satisfied` → `+ nudge, pr_nudge` → `+ close_shipped`. Before each —
   metrics: `uv run --frozen python -m conductor stage-report --out /srv/conductor/state/runs --since <ISO> --until <ISO>`.
7. Rollback: remove an action or set `autonomy = 0` (edit roadmap), or delete the
   drop-in, or delete the App key. Writes already made cannot be undone.
