# R16 Runner: Graduation from dev-scratch to devtools and Service on VPS

Date: 2026-09-25. Status: **draft** — design agreed with owner by sections
in session 2026-09-25, awaiting text review. Request — devtools#382 (inbox,
`slug: r16-runner-graduation`, from: prograph-vault R16, vault#151–#166).
Actionable item — `TODO.md` `@id:r16-runner-graduation`, epic `eco.tooling`.

Bases:
- request devtools#382: role distribution R16 runner / Robin / GitHub issue,
  acceptance 1–5;
- original runner: `_cowork_output/cadence/r16/run.py` (483 lines) and
  `test_run.py` (27 tests; `uvx pytest test_run.py` — 27 passed, 2026-09-25);
- auditor: `prograph-vault/scripts/kb_freshness.py` (`--target published`,
  `--workspace` defaults to vault parent; see §1.3);
- deployment reference on the same VPS: `robin-runtime/deploy/`
  (`/srv/robin`, its own user, `setup.sh`, systemd units,
  `EnvironmentFile`).

## 0. Goal and Boundaries

R16 is a weekly check of KB claims about code they reference
(claim-level freshness). Currently it runs on a laptop: launchd launches it
in catch-up mode from `_cowork_output/`. If the laptop is off, Tuesday is
skipped. Goal — graduate the runner to devtools as repo code and run it
on a VPS that is always on.

Success criteria:
1. runtime code of the runner lives in devtools and does not read or import
   `_cowork_output/`;
2. the receipt schema is a devtools contract that Robin can vendor as a pinned copy;
3. the runner executes on the VPS with its own writable clones;
   receipts are in a dedicated state directory; Robin only reads it;
4. at any moment exactly one executor is active; the right to create and
   update issues transfers Mac → VPS at the named point (§2.2);
5. cycle, retry, skip and delivery logic transfers without behavior change,
   except as listed in §1.2.

Out of scope:
- **publishing receipts from executors other than VPS** (request acceptance 5,
  machine branch of devtools). Owner decision 2026-09-25: defer.
  Only VPS writes receipts. A separate item is created with trigger
  "an executor other than VPS appeared";
- checking expected cycle and Telegram in Robin — a separate request in
  robin-runtime;
- the actual VPS deployment is done by the owner (access). Here — artifacts and
  its checklist.

## 1. Layout and Composition

### 1.1. In devtools

| path | what |
|---|---|
| `r16_runner.py` | runner. stdlib-only uv script, like `recent_changes.py` and `salvage_scan.py` |
| `tests/test_r16_runner.py` | ported 27 tests plus new (§4) |
| `contracts/r16-receipt/v1/schema.json` | JSON Schema of receipt (§3.1) |
| `contracts/r16-receipt/v1/README.md` | field meanings and reading rules (§3.2) |
| `contracts/r16-receipt/v1/examples/` | `completed-ok.json`, `failed.json`, `missed.json` |
| `deploy/r16/setup.sh` | user, group, directories and permissions, clones, units; timer does NOT enable |
| `deploy/r16/r16-kb-freshness.service`, `.timer` | systemd |
| `deploy/r16/env.example` | `EnvironmentFile` variables |
| `deploy/r16/README.md` | installation, Mac → VPS transfer (§2.2), rollback, acceptance checklist (§4.4) |

Near-verbatim transfer chosen (approach A). Rejected:
- embed runner in `governance` package — brings unnecessary dependencies for
  a single service;
- make R16 a Robin task — Robin would get write access to GitHub and the
  ai-prosto token.

### 1.2. Differences Between `r16_runner.py` and `run.py`

Everything else transfers without behavior change.

1. **Roots — from configuration, not from `__file__`.** Three required values:

   | CLI argument | environment variable | on VPS |
   |---|---|---|
   | `--workspace` | `R16_WORKSPACE` | `/srv/r16/workspace` |
   | `--state-dir` | `R16_STATE_DIR` | `/srv/r16/state` |
   | `--gh-config-dir` | `R16_GH_CONFIG_DIR` | `/srv/r16/gh` |

   And one required label value: `--host-label` / `R16_HOST_LABEL`.
   CLI wins over environment. All four are checked BEFORE any action
   (before lock, pull, audit): missing value, missing directory,
   missing `prograph-vault/scripts/kb_freshness.py` under workspace,
   missing readable `hosts.yml` file in the gh profile directory gives
   exit 2 without a receipt. This is a **configuration presence** check —
   local, no network. The runner does not check authorization
   (whether the ai-prosto token is active) at startup: its failure is
   network and GitHub; it manifests during delivery as
   `delivery: failed`. Before enabling the service the owner checks
   authorization separately (`gh auth status`, §2.2 step 1).
   Derived paths: receipts — `<state-dir>/receipts/`, lock —
   `<state-dir>/r16.lock`. The lock is outside `receipts/` so the
   reader group has no access to it.
2. **Cycle zone is fixed in code.** Constant `CYCLE_TZ = "Asia/Tbilisi"`,
   via `zoneinfo`. This is not an environment setting. Cycle — from Tuesday 09:30
   in this zone to the next Tuesday 09:30, regardless of the machine's system zone.
   If `ZoneInfo` cannot find the zone, exit 2 before any actions
   with a note on what to install (`tzdata`). All timestamps the runner
   writes are ISO 8601 with offset.
3. **Before audit — the vault clone is brought to the published branch and verified.**
   The audit reads notes from its own vault clone
   (`kb_freshness.py` itself only fetches repo dependencies); the clone must
   match origin. A successful `pull --ff-only` does not guarantee this:
   local commits ahead of upstream and uncommitted changes survive it. Therefore:
   1. the default branch is taken from origin (`git ls-remote --symref origin
      HEAD`, same as the auditor itself, not from possibly stale
      local `origin/HEAD`);
   2. `git pull --ff-only origin <branch>`;
   3. check: current branch is `<branch>`; `HEAD` equals
      `refs/remotes/origin/<branch>` after fetch; `git status --porcelain
      --untracked-files=all` is empty. Untracked files also count:
      the audit scans `authored/` on disk, and an extra note would enter
      the check.

   Any failure of steps 1–3 (network, history divergence, wrong branch,
   HEAD ahead, dirty tree) gives the attempt `execution: failed`, cause in
   `audit_tail`, delivery `skipped`. Audit is not run: reading notes from
   an unpublished tree is exactly what `--target published` protects against.
   The runner does not clean a dirty tree itself: it is someone's change,
   and the owner decides.

   `--dry-run` performs both pull and check: it only changes the clone,
   not receipts or issues. Without this, a dry run would check a different
   tree than the production run.
4. **`producer.host`.** The receipt names the executor (`--host-label`).
   This is the only way to retroactively see that two executors were writing receipts.
5. **Pointer in issue.** Last line of the issue body:
   `Run receipts: <host-label>:<state-dir>/receipts/<cycle_id>.json`.
   This is an operator pointer, not a public link; the path is absolute.
6. **Lock is a requirement, not a detail.** `flock` is acquired on
   `<state-dir>/r16.lock` and held for the entire run: pull, audit, GitHub
   delivery, receipt write. A second concurrent run exits immediately
   (exit 0, "another run holds the lock") and writes nothing. `decide()`
   protects against sequential retries, locking — against concurrent ones.
   The Mac and VPS overlap (they have different lock files) is handled not
   by locking but by the transfer sequence (§2.2).

### 1.3. On the VPS

The host is the same as Robin's (owner decision 2026-09-25), user is separate —
`r16`. Layout:

```
/srv/r16/           r16:r16-readers 0710  ← group gets only execute
├── devtools/       r16:r16         0700  ← runner code; updated manually
│                                           (pull --ff-only), does not self-update
├── workspace/      r16:r16         0700  ← writable clones: prograph-vault +
│                                           all repos from workspace-manifest.toml
│                                           by canonical names; audit looks for
│                                           repo dependencies as vault siblings
├── state/          r16:r16-readers 0710  ← group gets only execute
│   ├── r16.lock    r16:r16         0600
│   └── receipts/   r16:r16-readers 2750  ← setgid; files 0640, subdirs 2750
├── gh/             r16:r16         0700  ← GH_CONFIG_DIR for ai-prosto profile;
│                                           files 0600
└── r16.env         r16:r16         0600  ← EnvironmentFile
```

Permissions:
- `robin` is in group `r16-readers`. Through `/srv/r16` and `state/` the
  group has only execute (`x`), no listing. Can only read `receipts/`.
  No group access to `devtools/`, `workspace/`, `gh/`, `r16.env`, `r16.lock`;
- `setup.sh` sets the entire table explicitly and creates `r16.lock` itself with
  mode 0600. The runner opens an already existing file and does not change mode;
- new receipts inherit group via directory setgid. `UMask=0027` in
  unit gives them mode 640. Write goes through `tmp` + `replace` in the same
  directory, so permissions and group of the replaced file are the same;
- `setup.sh` clones repos by canonical names from
  `workspace-manifest.toml` (lesson from 2026-07-16 renames: a directory by
  the old name was silently invisible to Robin). A repo not in workspace will
  be marked `unverified` ("no checkout") by the audit, becoming a finding in the issue.

Timer: `OnCalendar=hourly`, `Persistent=true`. `decide()` makes
repeated runs safe: success → `done`, three failures → `gave-up` until
the next cycle. This preserves hourly attempts as on Mac.

## 2. Transfer and Migration

### 2.1. What Is Transferred and Why This Is the State

The directory `_cowork_output/cadence/r16/receipts/` is transferred in full,
including `legacy/`. The runner sees only top-level `????-??-??.json` files,
the rest is history. All runner state depends on receipts:
- `decide()` reads the receipt for the current cycle. If Mac was on attempt 2
  of 3, VPS continues from attempt 3, not from scratch;
- `last_issue()` takes the issue number from the most recent receipt where it
  is listed. So VPS updates the existing issue, not creates a duplicate (`gh issue list`
  index lags in both directions — prograph-vault#157–#161);
- `latest_cycle()` sets the lower boundary for marking `missed`.

Hence the condition: the receipt snapshot is taken **after** Mac is stopped.
Otherwise Mac could record an attempt that VPS won't have.

### 2.2. Issue Rights Transfer

Both executors write from the same ai-prosto account, and GitHub does not
distinguish them. So transfer is a sequence where at any moment no more
than one executor is active:

1. **VPS ready, not started.** `setup.sh` has set user,
   group, clones, gh profile, `r16.env`, and units. Timer is installed but
   **not enabled**. Checks from `r16`:
   - `r16_runner.py --dry-run` — pull vault and full audit, no receipt and
     no issue. Proves clones, fetch, and timezone work;
   - `GH_CONFIG_DIR=/srv/r16/gh gh auth status` and
     `gh issue list -R andrei-shtanakov/prograph-vault --label kb-freshness`
     — ai-prosto profile is readable. Dry run does not invoke gh: there is no delivery in it.
2. **Mac stopped.**
   `launchctl bootout gui/$UID/dev.atp.r16-kb-freshness`, plist removed
   from `~/Library/LaunchAgents`. Run is not happening if the lock
   `_cowork_output/cadence/r16/receipts/.lock` is acquired without waiting
   (macOS has no `flock(1)` — check via Python `fcntl`, as in
   the runner; command — `deploy/r16/README.md`). In the same step in `_cowork_output/ops/r2-liveness-check.sh`
   the R16 block is disabled (§2.4). From this point no executor is active.
3. **Snapshot.** Receipt directory is copied to `/srv/r16/state/receipts/`
   **without transferring Mac permissions**: `rsync -rt --no-perms --no-owner
   --no-group` (transfers only content and timestamps). Then permissions
   are set explicitly, including `legacy/`:
   `chown -R r16:r16-readers receipts`, directories `2750`, files `0640`.
   File list and sha256 are verified on both sides, then
   `sudo -u robin cat` of one top-level file and one from `legacy/` succeeds.
4. **VPS enabled.** `systemctl enable --now r16-kb-freshness.timer`.
   The right to create and update issues transfers to VPS **exactly here**.
   The first run does what `decide()` decides based on the transferred
   receipt for the current cycle.
5. **Acceptance:** the first receipt written by VPS carries
   `producer.host = <VPS>`, group `r16-readers`, and mode 640 (§4.4).

A gap between steps 2 and 4 is safe: catch-up logic will start
the current cycle on the first timer firing.

### 2.3. Rollback

Steps in reverse order with the same condition — no more than one active:
1. `systemctl disable --now r16-kb-freshness.timer`. This prevents only
   **new** starts: an already-running run continues writing;
2. wait until `systemctl is-active r16-kb-freshness.service`
   shows the unit has exited `activating`/`active` (after `ok: false`
   a oneshot unit stays `failed`, not `inactive`), and verify the lock is free:
   `sudo -u r16 flock -n /srv/r16/state/r16.lock true` passes. While
   either condition is not met, state is not transferred;
3. copy receipts back to Mac (they are newer) the same way as
   in step 3 of transfer: without permissions, with sha256 verification;
4. only then restore the plist and `launchctl bootstrap`.

### 2.4. Mac Guard and Named Gap

`_cowork_output/ops/r2-liveness-check.sh` reads R16 receipts from the Mac path.
After step 4 it would raise false alarms every Tuesday. Owner decision
2026-09-25: the R16 block of the guard is disabled at step 2, **without replacement**.
The gap is named: until a check for the expected cycle in Robin appears
(a separate request in robin-runtime), R16 liveness is not automatically
monitored by anyone. A missed cycle will still be visible: the next
run will mark it `missed`, and the receipt saves that.

The guard change is in `_cowork_output/` (dev-only), done by the owner at step
2; this repo does not carry it.

## 3. Receipt Contract and Failures

### 3.1. `contracts/r16-receipt/v1/schema.json`

JSON Schema draft 2020-12, `additionalProperties: false` at all levels.
Two forms via `oneOf` by `execution`: executed attempt
(`completed`/`failed`) and `missed`.

| field | form | where |
|---|---|---|
| `schema_version` | `1` | both |
| `check_id` | `"r16-kb-freshness"` | both |
| `cycle_id` | `YYYY-MM-DD` (Tuesday) | both |
| `attempt` | `0` for missed; `1..3` for executed | both |
| `started_at`, `finished_at` | ISO 8601 | executed |
| `noted_at` | ISO 8601 | missed |
| `target` | `"published"` | executed |
| `producer.runner`, `producer.auditor` | commit SHA (possibly with `+dirty` suffix) or null | executed |
| `producer.host` | executor label from `--host-label` (not SHA): non-empty string | executed |
| `revisions` | `{repo: SHA or error text}`; for missed — `{}` | both |
| `coverage` | `{notes, with_evidence, unparsed_frontmatter}` — integers, each optional | executed |
| `statuses` | `{status: integer}` | executed |
| `problems` | `{claims, revisions, coverage}` — integers | executed |
| `execution` | `completed` \| `failed` \| `missed` | both |
| `delivery.action` | `created` \| `updated` \| `closed` \| `not-needed` \| `skipped` \| `failed` \| `not-run` \| `dry-run` | both |
| `delivery.issue` | integer or null | both |
| `delivery.issue_url`, `delivery.error` | string or null | both |
| `audit_tail` | string for `failed`, null for `completed` | executed |
| `ok` | true only with `execution: completed` and delivery not `failed`/`skipped`; for missed — false | both |

A timestamp without offset (ported Mac receipts) means `Asia/Tbilisi`.
The devtools runner writes only timestamps with offset.

Receipts with `delivery.action: dry-run` are not written by the runner
(dry run only prints the record); the value exists in the schema because
the printed record should also be valid.

### 3.2. Reading Rules (`README.md`, vendored by Robin)

- "Cycle closed" = file `<cycle_id>.json` with `ok: true`.
- `missed` means "no one ran the cycle", not "passed without findings".
- `ok: false` with `attempt < 3` — cycle may still close; with
  `attempt = 3` — runner gave up until the next cycle.
- `problems` > 0 with `ok: true` — normal outcome: findings delivered to
  issue.

Evolution. Schema is closed (`additionalProperties: false`), and Robin
holds a pinned copy. Therefore **any** form change, even a new optional
field, is a new version: the pinned v1 validator will reject an unknown field.
Order:
1. `v2/` appears in devtools next to `v1/`; `v1/` is not changed;
2. consumer (Robin) vendors `v2/` and accepts both versions;
3. only after consumer confirmation does the runner start writing
   `schema_version: 2`.

`schema_version` in a receipt always equals the directory number under which
it is valid.

### 3.3. Failures

All fail-closed; none silently succeeds.

| situation | outcome |
|---|---|
| required path or label not set, directory missing, auditor missing, no readable `hosts.yml` in gh profile, zone missing | exit 2 before lock; no receipt — this is configuration, not an attempt |
| lock is held | exit 0, "another run holds the lock", nothing written |
| vault not brought to published branch (pull failure, wrong branch, HEAD ahead of origin, dirty tree) | `execution: failed`, cause in `audit_tail`, delivery `skipped`, audit is not run, attempt is counted |
| gh token invalid | run `completed`, `delivery: failed` (like any gh failure during delivery) |
| audit did not reach summary | `execution: failed`, delivery `skipped` (as in `run.py`) |
| failure of individual repo in audit | run `completed`, error in `revisions`, finding in issue |
| gh failure during delivery | `completed` + `delivery: failed`, `ok: false`; retry in an hour, counter increments |
| three failures in cycle | `gave-up` until next cycle; visible via `attempt: 3, ok: false` |

Why a pull failure is an attempt, while a configuration error is not: network
recovers on its own, and a retry in an hour makes sense. A retry does not fix
configuration, and counted attempts would just burn the cycle.

## 4. Tests

### 4.1. Transfer Without Weakening

27 tests from `test_run.py` move to `tests/test_r16_runner.py`. First —
in a separate commit — they are adapted only by import and paths and
run on a verbatim copy of `run.py`. This shows the transfer did not weaken
the tests. Then the same set runs against `r16_runner.py`, and §1.2
changes appear along with their new tests.

### 4.2. New Tests

- timezone: cycle is calculated by `Asia/Tbilisi` with system zone `UTC`
  (Tuesday 09:30 boundary from both zone sides); exit 2 failure if
  `ZoneInfo` cannot find the zone;
- configuration: CLI wins over environment; absence of each of the four
  values gives exit 2 **before** lock (no `r16.lock` file appears);
- vault: each case — pull failure, wrong branch, local commit ahead of origin,
  modified tracked file, untracked file — gives `failed` + `skipped`, and
  audit is not invoked. Tested on real git repos in a temporary directory
  (bare origin + clone), not on a git stub;
- gh profile configuration: no `hosts.yml` → exit 2 before lock;
  runner does not check token validity, and the test records this:
  startup doesn't fail without network;
- `producer.host` is taken from the label;
- concurrent run: with lock held, second run exits 0 and creates or changes
  no files in `receipts/`;
- pointer in issue: `<host-label>:<state-dir>/receipts/<cycle_id>.json`;
- schema: every receipt written by runner tests passes `schema.json`;
  three examples from `examples/` pass; a garbage field and a wrong
  `execution` value are rejected.

Schema validator in tests is a test-group-only dependency; runner
remains stdlib-only.

### 4.3. Mutations

Each reddens its test: zone taken from system; pull after audit or
without result verification; HEAD = origin check removed; clean tree check
removed (tracked and untracked separately); lock released before delivery;
`attempt` not carried from existing receipt; `producer.host` not written.

### 4.4. Deployment Acceptance Checklist (`deploy/r16/README.md`, owner)

1. `sudo -u r16 … r16_runner.py --dry-run` on VPS — completed, no receipts and
   no issue; `gh auth status` from profile — ai-prosto (§2.2 step 1).
2. Permissions — from §1.3 table, verify with `stat` for each row. From `robin`:
   `cat` of a top-level receipt and a `legacy/` receipt succeeds;
   `ls /srv/r16`, `ls /srv/r16/gh`, `cat /srv/r16/r16.env`,
   `cat /srv/r16/state/r16.lock`, `ls /srv/r16/workspace` fail.
3. Steps 2–4 of transfer (§2.2), with sha256 verification at step 3.
4. First receipt written by VPS: `producer.host`, group
   `r16-readers`, mode 640, `ok` from result.

## 5. Delivery Order

1. Spec (this document) — PR.
2. Implementation plan — `docs/superpowers/plans/2026-09-25-r16-runner-graduation.md`.
3. Code, contract, tests, `deploy/r16/` — PR, merged by agent per ADR-ECO-011
   (delivery does not touch authority-root paths).
4. Deployment and transfer — owner per §4.4 checklist. Item
   `r16-runner-graduation` is closed after acceptance 4.4, not after code merge.
5. Request to robin-runtime (reading receipts, checking cycle, Telegram) —
   inbox issue there with a link to `contracts/r16-receipt/v1/`, after step 3 merge.
