# conductor on a VPS — slice 0 (advisor, level 0)

Slice 0 **writes nothing** into the fleet: a run reads the clones and GitHub and
writes a snapshot into `/srv/conductor/state/runs/<run_id>/`. No GitHub App is
needed.

1. `sudo GIT_BASE=https://github.com/andrei-shtanakov deploy/conductor/setup.sh` —
   clones over https without a key (like `deploy/r16/`) and with **full** history:
   in a shallow clone the age of waits and the history of deletions are wrong, and
   conductor treats it as a read error. For repos added to the manifest later, run
   `setup.sh` again.
   `gh` must be **2.48 or newer** (`gh api --paginate --slurp` is required): the
   Ubuntu package is older, install from the official repository
   https://cli.github.com/packages; `setup.sh` checks the version and stops on an
   old one.
2. `gh` authorization is **read-only**: a classic PAT **without a single scope**
   from `ai-prosto` (https://github.com/settings/tokens/new) — the whole fleet is
   public, such a token reads only public data and writes nothing; a separate
   account does not spend the owner's API limit. A fine-grained token does not
   fit: it gives no access to the repos of another account (the lesson of
   `deploy/r16/`). `gh auth login --with-token` rejects a token without scopes,
   so it is written into `hosts.yml` through hidden input:

   ```bash
   ssh -t admin@<vps> "sudo -u conductor bash -c 'umask 077; read -rsp \"token: \" T; echo; printf \"github.com:\n    oauth_token: %s\n    user: ai-prosto\n    git_protocol: https\n\" \"\$T\" > /srv/conductor/gh/hosts.yml; echo written'"
   ```

   Check: `sudo -u conductor env GH_CONFIG_DIR=/srv/conductor/gh gh api
   rate_limit -q .resources.core` — `limit` is 5000 (60 means the token was not
   picked up).
3. Trial run: `sudo systemctl start conductor.service`,
   `journalctl -u conductor -n 50`, the snapshot is in `state/runs/`.
4. Enable the timer: `sudo systemctl enable --now conductor.timer`.
5. The VPS `hostname` is the value of `writer_host` in the umbrella's
   `roadmap.toml` (in slice 0 it is used only for the report; writing starts with
   slice 1).

Updating the code: `sudo -u conductor git -C /srv/conductor/devtools pull --ff-only`.

## Slice 1 — writing (the owner's steps)

1. Create the GitHub App and its key (permissions —
   `docs/conductor/acceptance/sandbox.md`, item 2), put the key into
   `/srv/conductor/keys/conductor.pem` (`conductor:conductor`, `0600`).
2. Pass the acceptance in the sandbox (`docs/conductor/acceptance/sandbox.md`),
   fill in the receipt from the template
   `docs/conductor/acceptance/TEMPLATE-slice1.md`.
3. Install the App on the fleet repos; copy
   `deploy/conductor/conductor.toml.example` to `/srv/conductor/conductor.toml`
   (`0600`), enter `app_id` and `installation_id`.
4. `sudo -u conductor uv run --frozen python -m conductor init-state --config /srv/conductor/conductor.toml`
   (run it from `/srv/conductor/devtools`; the quarantine of writes is 65
   minutes). `init-state`, `run --config` and `--recover` take the host lock
   `/srv/conductor/state/conductor.lock` themselves (`[run] lock` in the config):
   when it is busy the command is not executed (`run` skips the run with exit
   code 0, `init-state` exits with code 4).
5. Shadow: install the drop-in `deploy/conductor/writer.conf` (the command is in
   its header). It runs `run --level 3 --config …` without an external `flock`
   (the process takes the lock itself). Without `--level` the ceiling of a run is
   0 (О §2.4): a manual run that writes also needs `--level`. A week of hourly
   runs with `shadow = true`, `autonomy = 0`.
6. Stages: leave the shadow (`shadow = false`), then by edits to the umbrella's
   `roadmap.toml`: `autonomy = 1`, `enabled_actions` = `["owner_queue"]` →
   `+ notify_satisfied` → `+ nudge, pr_nudge` → `+ close_shipped`. Before each
   one, the indicators:
   `uv run --frozen python -m conductor stage-report --out /srv/conductor/state/runs --since <ISO> --until <ISO>`.
7. Rollback: remove the action or set `autonomy = 0` (a roadmap edit), or delete
   the drop-in, or delete the App key. Writes already made are not undone.
