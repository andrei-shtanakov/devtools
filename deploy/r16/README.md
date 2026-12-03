# R16 runner on the VPS

Spec: `docs/superpowers/specs/2026-09-25-r16-runner-graduation-design.md`.
The layout and the permissions — §1.3; the handover — §2.2; the rollback — §2.3.

## 1. Installation

The first deployment was on 2026-09-26 on `pr0sto.net` (the same host as
Robin's, login `admin@`, passwordless sudo). The sections below describe how it
actually went.

**The `gh` package.** The Ubuntu 24.04 image does not have it, and `setup.sh`
stops without it. The stock package is enough (2.45):

```bash
sudo apt-get install -y gh
```

**Read access to GitHub is over https, without a key.** All the repos that
`setup.sh` clones (devtools, `ai-orchestrators-workspace` and everything from
`workspace-manifest.toml`) are public, so `GIT_BASE` is
`https://github.com/andrei-shtanakov`. The user `r16` needs no key, and one more
key with access to GitHub does not appear on the server. If some repo becomes
private, `setup.sh` will break off at its `git clone` — then an ssh key for
`r16` (`/srv/r16/.ssh/`, 0700/0600) and an ssh `GIT_BASE` are needed.

**`setup.sh` is run from a temporary clone** (the script itself puts the
permanent copy into `/srv/r16/devtools`):

```bash
rm -rf /tmp/r16-setup
git clone -q --depth 1 https://github.com/andrei-shtanakov/devtools /tmp/r16-setup
sudo GIT_BASE=https://github.com/andrei-shtanakov bash /tmp/r16-setup/deploy/r16/setup.sh
rm -rf /tmp/r16-setup
sudo sed -i "s/^R16_HOST_LABEL=.*/R16_HOST_LABEL=pr0sto.net/" /srv/r16/r16.env
```

The check — the permissions table of §1.3, 23 clones, `robin` in `r16-readers`,
the timer is `disabled`:

```bash
sudo stat -c "%U:%G %a %n" /srv/r16 /srv/r16/devtools /srv/r16/workspace \
  /srv/r16/state /srv/r16/state/r16.lock /srv/r16/state/receipts /srv/r16/gh /srv/r16/r16.env
sudo ls /srv/r16/workspace | wc -l
id robin
systemctl is-enabled r16-kb-freshness.timer
```

`setup.sh` does **not enable** the timer: the executor changes only by the
handover (§3).

**The ai-prosto gh token.** On the Mac the token is stored in the Keychain, not
in `~/.config/review/hosts.yml`, so the profile cannot be copied. For the
server — **a separate classic PAT from ai-prosto with the scope `public_repo`
only**: the runner needs an issue and a label in one public repo
(prograph-vault), while the Mac token (`repo, workflow, …`) writes into all
repos. A fine-grained token does not fit: it gives no access to someone else's
personal repo where ai-prosto is a collaborator. It is created under the
ai-prosto account: https://github.com/settings/tokens/new → the scope
`public_repo` only.

`gh auth login --with-token` **rejects** such a token (it requires `repo` and
`read:org`), so it is written into `hosts.yml` directly — through hidden input,
so that it gets neither into the history nor into the command line. From your
own terminal:

```bash
ssh -t admin@pr0sto.net "sudo -u r16 bash -c 'umask 077; read -rsp \"token: \" T; echo; printf \"github.com:\n    oauth_token: %s\n    user: ai-prosto\n    git_protocol: https\n\" \"\$T\" > /srv/r16/gh/hosts.yml; echo written'"
```

## 2. Check before the handover (§2.2 step 1)

```bash
sudo -u r16 -H bash -c 'set -a; . /srv/r16/r16.env; set +a; cd /srv/r16/devtools;
  /usr/local/bin/uv run --script r16_runner.py --dry-run'
sudo -u r16 env GH_CONFIG_DIR=/srv/r16/gh gh auth status
sudo -u r16 env GH_CONFIG_DIR=/srv/r16/gh gh issue list -R andrei-shtanakov/prograph-vault --label kb-freshness --state all --limit 3
```

Expected: the dry run prints a receipt with `"execution": "completed"`,
`producer.host` from `r16.env`, `delivery.action: dry-run` and writes nothing
into `/srv/r16/state/receipts/`. `gh auth status` names ai-prosto
with the scope `public_repo`; the line `Missing required token scopes: 'repo',
'read:org'` is expected and does not get in the way. The dry run does not call
gh — reading is checked by `gh issue list`; **writing** is first checked by the
first real delivery (the receipt will show `delivery: failed` if the
permissions are not enough).

## 3. Handover Mac → VPS (§2.2 steps 2–5)

At any moment no more than one executor is active.

On the Mac (step 2):

```bash
launchctl bootout gui/$UID/dev.atp.r16-kb-freshness
# the plist goes into reserve, do not delete it before the acceptance: the rollback puts it back
mkdir -p ~/Library/LaunchAgents.disabled
mv ~/Library/LaunchAgents/dev.atp.r16-kb-freshness.plist ~/Library/LaunchAgents.disabled/
# macOS has no flock(1) — the check uses the same fcntl as the runner
python3 -c 'import fcntl,sys; fcntl.flock(open(sys.argv[1]), fcntl.LOCK_EX | fcntl.LOCK_NB)' \
  ~/labs/all_ai_orchestrators/_cowork_output/cadence/r16/receipts/.lock && echo "no run in progress"
```

In the same step, disable the R16 block in
`_cowork_output/ops/r2-liveness-check.sh` (§2.4).

The snapshot (step 3) — without the Mac permissions, then the permissions
explicitly:

```bash
rsync -rt --no-perms --no-owner --no-group --exclude .lock \
  ~/labs/all_ai_orchestrators/_cowork_output/cadence/r16/receipts/ \
  admin@pr0sto.net:/tmp/r16-receipts/
# on the VPS:
sudo rsync -rt /tmp/r16-receipts/ /srv/r16/state/receipts/
sudo chown -R r16:r16-readers /srv/r16/state/receipts
sudo find /srv/r16/state/receipts -type d -exec chmod 2750 {} +
sudo find /srv/r16/state/receipts -type f -exec chmod 0640 {} +
```

Verification: on the Mac `cd <receipts> && find . -type f -name '*.json' | sort | xargs shasum -a 256`,
on the VPS — `sudo sha256sum` of the same files **by absolute paths**
(`/srv/r16/state/receipts/…`): `admin` is not in `r16-readers` and `cd` into the
receipts directory is forbidden to it — this is intended. The sums match. Then
delete `/tmp/r16-receipts` and:

```bash
sudo -u robin cat /srv/r16/state/receipts/<latest>.json >/dev/null && echo ok
sudo -u robin cat /srv/r16/state/receipts/legacy/<file>.json >/dev/null && echo ok
```

The transferred executed attempts (`completed`/`failed`) are history before the
contract: they have no `producer.host`, and they do not conform to the v1
schema; the transferred `missed` ones conform to the schema. The runner reads
them as before
(`contracts/r16-receipt/v1/README.md`, "Receipts before the contract").

Enabling (step 4) — the right to the issue passes to the VPS exactly here:

```bash
sudo systemctl enable --now r16-kb-freshness.timer
# a one-off manual start — a check of the unit (user, env, path to uv); by the
# transferred receipt of the current cycle the runner answers `done` and writes nothing
sudo systemctl start r16-kb-freshness.service
systemctl show r16-kb-freshness.service -p Result -p ExecMainStatus
sudo journalctl -u r16-kb-freshness.service -n 5 --no-pager -o cat
```

Expected: `Result=success`, `ExecMainStatus=0`, in the journal
`cycle <current>: done`, the number of receipt files has not changed.

## 4. Rollback (§2.3)

```bash
sudo systemctl disable --now r16-kb-freshness.timer
# wait until the run finishes: after ok:false the unit is in the `failed` state,
# not `inactive`, so wait for it to leave activating/active
while systemctl is-active -q r16-kb-freshness.service \
   || [ "$(systemctl is-active r16-kb-freshness.service)" = activating ]; do sleep 5; done
sudo -u r16 flock -n /srv/r16/state/r16.lock true && echo "the lock is free"
```

Only after both conditions: the receipts go back to the Mac the same way
(without permissions, with the sha256 verification), then return the plist from
`~/Library/LaunchAgents.disabled/` to
`~/Library/LaunchAgents/` and
`launchctl bootstrap gui/$UID ~/Library/LaunchAgents/dev.atp.r16-kb-freshness.plist`;
restore the R16 block of the guard from the git history of `_cowork_output/ops/r2-liveness-check.sh`.

## 5. Acceptance (§4.4)

1. The dry run and `gh auth status` — section 2.
2. The permissions by the table of §1.3 — `stat -c '%U:%G %a %n'` of every row.
   As `robin`, `cat` of a top-level receipt and of one from `legacy/` succeeds;
   six denials:

   ```bash
   for c in "ls /srv/r16" "ls /srv/r16/gh" "cat /srv/r16/r16.env" \
            "cat /srv/r16/state/r16.lock" "ls /srv/r16/workspace" "ls /srv/r16/state"; do
     sudo -u robin sh -c "$c" >/dev/null 2>&1 && echo "ACCESS: $c" || echo "denied: $c"
   done
   ```

   Expected: six lines `denied: …`. Robin will see the group `r16-readers` only
   after a restart of its services (`usermod` does not change the groups of
   running processes).
3. The handover — section 3, with the sha256 verification.
4. The first receipt written on the VPS: `"host": "<R16_HOST_LABEL>"` in
   `producer`, the group `r16-readers`, mode 640; if it has an issue, its
   author is ai-prosto (the first check of writing with the `public_repo`
   token). After that, delete the reserve plist on the Mac.

## 6. Updating the code

```bash
sudo -u r16 git -C /srv/r16/devtools pull --ff-only
```

The runner does not update itself.

## 7. The named gap (§2.4)

Until the check of the expected cycle exists in Robin (a request in
robin-runtime), nobody checks the liveness of R16 automatically. A missed cycle
will become visible as a `missed` receipt at the next run.
