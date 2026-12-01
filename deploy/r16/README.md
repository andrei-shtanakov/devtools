# R16 runner on VPS

Spec: `docs/superpowers/specs/2026-09-25-r16-runner-graduation-design.md`.
Layout and permissions — §1.3; migration — §2.2; rollback — §2.3.

## 1. Installation

First deployment — 2026-09-26 on `pr0sto.net` (same host as Robin,
login `admin@`, sudo without password). Sections below — how it went in practice.

**`gh` package.** Not in the Ubuntu 24.04 image, and `setup.sh` stops without it.
The standard package is sufficient (2.45):

```bash
sudo apt-get install -y gh
```

**GitHub read access — via https, no key.** All repos cloned by
`setup.sh` (devtools, `ai-orchestrators-workspace` and everything from
`workspace-manifest.toml`) are public, so `GIT_BASE` is
`https://github.com/andrei-shtanakov`. No key is needed for the `r16` user, and no
additional key with GitHub access appears on the server. If a repo becomes private,
`setup.sh` will fail on its `git clone` — then an ssh key for `r16` is needed
(`/srv/r16/.ssh/`, 0700/0600) and an ssh-based `GIT_BASE`.

**`setup.sh` — from a temporary clone** (the script places the permanent copy at
`/srv/r16/devtools` itself):

```bash
rm -rf /tmp/r16-setup
git clone -q --depth 1 https://github.com/andrei-shtanakov/devtools /tmp/r16-setup
sudo GIT_BASE=https://github.com/andrei-shtanakov bash /tmp/r16-setup/deploy/r16/setup.sh
rm -rf /tmp/r16-setup
sudo sed -i "s/^R16_HOST_LABEL=.*/R16_HOST_LABEL=pr0sto.net/" /srv/r16/r16.env
```

Verification — permissions table §1.3, 23 clones, `robin` in `r16-readers`, timer
`disabled`:

```bash
sudo stat -c "%U:%G %a %n" /srv/r16 /srv/r16/devtools /srv/r16/workspace \
  /srv/r16/state /srv/r16/state/r16.lock /srv/r16/state/receipts /srv/r16/gh /srv/r16/r16.env
sudo ls /srv/r16/workspace | wc -l
id robin
systemctl is-enabled r16-kb-freshness.timer
```

`setup.sh` does **not** enable the timer: switching the executor is done only via
migration (§3).

**ai-prosto gh token.** The token on Mac is stored in Keychain, not in
`~/.config/review/hosts.yml`, so copying the profile is not possible. For the server —
**a separate classic PAT from ai-prosto with only the `public_repo` scope**: the runner
needs issues and a label in one public repo (prograph-vault), and the Mac token
(`repo, workflow, …`) writes to all repos. A fine-grained token won't work: it does not
give access to another account's personal repo where ai-prosto is a collaborator.
Create under the ai-prosto account:
https://github.com/settings/tokens/new → scope only `public_repo`.

`gh auth login --with-token` **rejects** such a token (requires `repo` and
`read:org`), so it is written to `hosts.yml` directly — with hidden input so it
ends up in neither history nor the command line. From your own terminal:

```bash
ssh -t admin@pr0sto.net "sudo -u r16 bash -c 'umask 077; read -rsp \"token: \" T; echo; printf \"github.com:\n    oauth_token: %s\n    user: ai-prosto\n    git_protocol: https\n\" \"\$T\" > /srv/r16/gh/hosts.yml; echo written'"
```

## 2. Pre-migration check (§2.2 step 1)

```bash
sudo -u r16 -H bash -c 'set -a; . /srv/r16/r16.env; set +a; cd /srv/r16/devtools;
  /usr/local/bin/uv run --script r16_runner.py --dry-run'
sudo -u r16 env GH_CONFIG_DIR=/srv/r16/gh gh auth status
sudo -u r16 env GH_CONFIG_DIR=/srv/r16/gh gh issue list -R andrei-shtanakov/prograph-vault --label kb-freshness --state all --limit 3
```

Expected: the dry run prints a receipt with `"execution": "completed"`,
`producer.host` from `r16.env`, `delivery.action: dry-run` and writes nothing to
`/srv/r16/state/receipts/`. `gh auth status` names ai-prosto with scope `public_repo`;
the line `Missing required token scopes: 'repo', 'read:org'` is expected and does not
affect operation. The dry run does not call gh — the read check is `gh issue list`;
**write** is first checked by the first real delivery (the receipt will show
`delivery: failed` if permissions are insufficient).

## 3. Mac → VPS migration (§2.2 steps 2–5)

At any point at most one executor is active.

On Mac (step 2):

```bash
launchctl bootout gui/$UID/dev.atp.r16-kb-freshness
# plist — to backup, don't delete until acceptance: rollback returns it
mkdir -p ~/Library/LaunchAgents.disabled
mv ~/Library/LaunchAgents/dev.atp.r16-kb-freshness.plist ~/Library/LaunchAgents.disabled/
# macOS has no flock(1) — check with the same fcntl as the runner
python3 -c 'import fcntl,sys; fcntl.flock(open(sys.argv[1]), fcntl.LOCK_EX | fcntl.LOCK_NB)' \
  ~/labs/all_ai_orchestrators/_cowork_output/cadence/r16/receipts/.lock && echo "no run in progress"
```

In the same step, in `_cowork_output/ops/r2-liveness-check.sh`, disable the R16 block
(§2.4).

Snapshot (step 3) — without Mac permissions, then set permissions explicitly:

```bash
rsync -rt --no-perms --no-owner --no-group --exclude .lock \
  ~/labs/all_ai_orchestrators/_cowork_output/cadence/r16/receipts/ \
  admin@pr0sto.net:/tmp/r16-receipts/
# on VPS:
sudo rsync -rt /tmp/r16-receipts/ /srv/r16/state/receipts/
sudo chown -R r16:r16-readers /srv/r16/state/receipts
sudo find /srv/r16/state/receipts -type d -exec chmod 2750 {} +
sudo find /srv/r16/state/receipts -type f -exec chmod 0640 {} +
```

Verification: on Mac `cd <receipts> && find . -type f -name '*.json' | sort | xargs shasum -a 256`,
on VPS — `sudo sha256sum` of the same files **by absolute paths**
(`/srv/r16/state/receipts/…`): `admin` is not in `r16-readers` and `cd` into the
receipts directory is denied — this is by design. Checksums must match. Then
delete `/tmp/r16-receipts` and:

```bash
sudo -u robin cat /srv/r16/state/receipts/<latest>.json >/dev/null && echo ok
sudo -u robin cat /srv/r16/state/receipts/legacy/<file>.json >/dev/null && echo ok
```

Migrated completed attempts (`completed`/`failed`) are pre-contract history: they have
no `producer.host` and do not conform to schema v1; migrated `missed` receipts do conform.
The runner reads them as before (`contracts/r16-receipt/v1/README.md`, "Pre-contract receipts").

Activation (step 4) — issue rights transfer to VPS exactly here:

```bash
sudo systemctl enable --now r16-kb-freshness.timer
# one-time manual run — unit check (user, env, path to uv); by the migrated
# receipt of the current cycle the runner replies `done` and writes nothing
sudo systemctl start r16-kb-freshness.service
systemctl show r16-kb-freshness.service -p Result -p ExecMainStatus
sudo journalctl -u r16-kb-freshness.service -n 5 --no-pager -o cat
```

Expected `Result=success`, `ExecMainStatus=0`, in the journal
`cycle <current>: done`, number of receipt files unchanged.

## 4. Rollback (§2.3)

```bash
sudo systemctl disable --now r16-kb-freshness.timer
# wait for the run to finish: after ok:false the unit is in state `failed`,
# not `inactive`, so wait for it to leave activating/active
while systemctl is-active -q r16-kb-freshness.service \
   || [ "$(systemctl is-active r16-kb-freshness.service)" = activating ]; do sleep 5; done
sudo -u r16 flock -n /srv/r16/state/r16.lock true && echo "lock is free"
```

Only after both conditions: transfer receipts back to Mac the same way (without
permissions, with sha256 verification), then return the plist from
`~/Library/LaunchAgents.disabled/` to `~/Library/LaunchAgents/` and
`launchctl bootstrap gui/$UID ~/Library/LaunchAgents/dev.atp.r16-kb-freshness.plist`;
restore the R16 watcher block from git history of `_cowork_output/ops/r2-liveness-check.sh`.

## 5. Acceptance (§4.4)

1. Dry run and `gh auth status` — section 2.
2. Permissions by table §1.3 — `stat -c '%U:%G %a %n'` on each row. From `robin`
   `cat` of a top-level receipt and from `legacy/` passes; six denials:

   ```bash
   for c in "ls /srv/r16" "ls /srv/r16/gh" "cat /srv/r16/r16.env" \
            "cat /srv/r16/state/r16.lock" "ls /srv/r16/workspace" "ls /srv/r16/state"; do
     sudo -u robin sh -c "$c" >/dev/null 2>&1 && echo "ACCESS: $c" || echo "denied: $c"
   done
   ```

   Six `denied: …` lines expected. Robin will see the `r16-readers` group only
   after restarting its services (`usermod` does not update groups of running processes).
3. Migration — section 3, with sha256 verification.
4. First receipt written on VPS: `"host": "<R16_HOST_LABEL>"` in
   `producer`, group `r16-readers`, mode 640; if it has an issue — its author is
   ai-prosto (first write check with `public_repo` token). After this — delete the
   backup plist on Mac.

## 6. Code update

```bash
sudo -u r16 git -C /srv/r16/devtools pull --ff-only
```

The runner does not update itself.

## 7. Named gap (§2.4)

Until the expected cycle check is added in Robin (claim in robin-runtime), nobody
automatically monitors R16 liveness. A missed cycle will be visible as a `missed`
receipt on the next run.
