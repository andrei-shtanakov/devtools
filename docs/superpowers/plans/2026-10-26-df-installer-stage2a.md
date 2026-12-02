# `df` installer (`darkfactory` command), stage 2a — roles and isolation: implementation plan (devtools)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development
> (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** `sudo darkfactory roles setup` creates OS roles `df-exec`, `df-review`,
`df-publisher`, the file `/etc/sudoers.d/df`, and immutable wrappers `/opt/df/libexec/`.
The operator registers a run with the `darkfactory run start` command (which calls
`sudo /opt/df/bin/df-run-start` from `/`, decision 12), agents communicate with
the publisher `df-publish` only via `sudo` with exact commands. The publisher executes five
protocol operations §5. Merge in 2a goes as far as kind routing and refuses
`precheck_unavailable`: live merge — stage 2b, after part B. Acceptance — table §4.5 without
three merge rows, on both OSes, through the real launcher and `sudo`.

**Architecture:** stage code — modules of the `df/` package, stdlib only. The publisher and
`df-run-start` execute from the **admin environment** (admin Python +
`/opt/df/admin/<id>`, verified by `admin_digest`): neither root nor the App key holder
execute code that `df-build` had write access to. Model role launchers
(`df-launch`, `df-review-run`) execute release code from the role. Publisher state — directory
`/var/lib/df/publisher/` (id reservation, intents, results) and a transactional SQLite
perimeter journal. GitHub — HTTPS via `urllib`, App JWT signing — approved `openssl`.

**Tech Stack:** Python ≥ 3.12, stdlib (`sqlite3`, `urllib`, `json`, `fcntl`, `secrets`);
system `sudo`, `visudo`, `openssl`, `dscl`/`sysadminctl` (macOS), `useradd`/`groupadd`
(Linux); pytest, ruff, pyrefly.

**Spec:** `docs/superpowers/specs/2026-10-13-df-installer-design.md` **rev 9** (this PR:
splitting stage 2 into 2a/2b and decisions below) and spec A **rev 16**. Stage 2a = §2.5 row 2a,
§4 (except merge rows §4.5), §5 (except merge execution §5.4), §5.8, §6.1 in the scope of
publisher storage and operations without trust root binding, §10 row 2a. The plan argues with
the spec, not replaces it: the implementer reads both.

## Decisions (26.10)

1. **Stage 2 is split into 2a and 2b** (owner decision 26.10). The `merge` operation before merging
   calls `act_premerge` (part B, Task 15 of plan `2026-10-12-approval-act-review.md`), and
   part B waits for the M0 steward release (steward#211). 2a — everything that does not depend on M0; in `merge`
   — request parsing, kind routing and refusals, pre-check — via the
   `Precheck` interface, which until part B responds `refused: precheck_unavailable`. 2b — three merge
   rows §4.5 (head change, idempotent merge retry, post-timeout verification) live, plus
   candidate surface D16 and full PR composition (minor r7 №1 from stage 1 plan). Spec rev 9
   adds 2a/2b to §2.5 and §10.
2. **Live rows stand** (owner decision 26.10):
   - product — a new **private** repo `andrei-shtanakov/df-roles-probe-private`
     (owner account), ruleset like the spike: 1 approve, last-push approval, no bypass;
   - App — spike App `df-probe-reviewer-ashtanakov` (id 5285716) with a **new** key,
     installed on the private repo too;
   - machine user — `ai-prosto` with a separate fine-grained PAT only for the stand
     (`contents: write`, `pull_requests: write` on one repo);
   - secrets — GitHub environment `df-stage2-live` in devtools with mandatory owner approval;
     live job — only `workflow_dispatch` from `master`; CI on PR has no secrets;
   - perimeter in 2a — **without binding** `df-trust`: no `trust.toml` → `perimeter-status`
     responds `unavailable: no_binding`, `record-violation` — `refused: no_binding`;
     SQLite storage and event automaton are verified against a fake epoch source. Live
     `df-trust` — stage 3.
3. **Publisher, `df-run-start` and `df-launch` entry — from the admin environment** (spec rev 9 §4.1, §5.7
   clarification, with owner sign-off). All `libexec/` wrappers and `df-run-start`
   launch the **existing command entry** `/opt/df/bin/darkfactory-entry.py` on
   admin Python with fixed subcommands (`publisher serve <op>`,
   `run start …`, `launch exec <role> <op>`): the entry already verifies `admin/<id>` by
   `admin_digest` before importing `df` (§3.9 p. 3), and the frozen entry contract (`df.cli.main`
   with `mode`, `read`, `lock_fd`, `layout`) is not changed. No new entries (r1 N3). Rationale:
   the App key is the most valuable installation secret, and the release interpreter was built by `df-build`, which
   had network and write access to the tree (§3.2); principle §3.9 extends to the App
   key holder. Consequence — publisher on stdlib only: JWT RS256 signing —
   `openssl dgst -sha256 -sign` with approved CLI `openssl` (optional key
   `install.toml`, required for `roles setup`; trusted path policy like `git`),
   data — via stdin (`platform.run_with_input`, r1 N14). Release code executes only
   after `launch exec`: admin code from the role closes descriptors, verifies UID,
   changes `cwd` and environment and only then does `execve` of the release interpreter (r1 N4).
4. **Stage 2a records — a separate writer command `darkfactory roles setup`**, not an
   install route: roles, `publisher.toml`, sudoers, `libexec/` wrappers, `df-run-start`, directories
   `/var/lib/df/{runs,publisher,perimeter}`. Wrappers do not depend on the release (they resolve
   `current` on each call), so the activation route does not touch them; `roles setup`
   is idempotent and verifies what was written against the expected text. The stage 1 install
   automaton is not changed.
   Caveat (r2): wrapper text contains the admin Python path of the `current` release.
   `darkfactory install` when that path changes prints "role wrappers are stale:
   run darkfactory roles setup" (exit code 0 — install succeeded), and `doctor`
   (`roles.libexec`) shows "violated" until `roles setup` is repeated; test
   `test_install_new_admin_python_marks_wrappers_stale`.
5. **`products.toml` is not written by a command in 2a.** Product registration — `setup-repo`
   (stage 3, §6.4 p. 1). Stage 2a acceptance writes `products.toml` as a fixture by root; the publisher and
   `doctor --product` read it. Without `products.toml` the publisher refuses
   `refused: product_unknown`.
6. **Credentials — `darkfactory setup-agent`** (§1, name from decisions 12.10):
   `setup-agent app-key --app-id N --file PATH` places the key in
   `/etc/df/secrets/app-<N>.pem` (`df-publisher`, `0400`, directory `0700`);
   `setup-agent machine-token --file PATH` — in `~df-exec/.config/df/github-token`
   (`df-exec`, `0600`); writing goes through directory descriptors from pinned
   `role_home`, without following symlinks (r1 N9). Checks: machine user — `GET /user` with its
   token from `df-exec` via `df-launch check-github`; App — **admin publisher operation
   `self-check`**: root calls `sudo -n -u df-publisher /opt/df/libexec/df-publish
   self-check`, sender — `SUDO_UID = 0`, which the publisher accepts **only** for
   `self-check` (a code constant, not a `publisher.toml` string); model roles cannot
   call it — no sudoers rule, and `SUDO_UID` is set by sudo itself (r1 N7).
7. **`merge` routing in 2a** — by branch patterns `contracts/approval-branches/v1` and
   the form of changed paths (finalize — only `review/v1` envelopes; stop — exactly one stop
   file). Candidate (surface D16) and brief markers require `governance/` code
   that is not in the admin environment; their verification is 2b together with `act_premerge`. In 2a
   the candidate/brief kind is established **only by branch**, after which any kind receives
   `refused: precheck_unavailable`. The stop branch pattern is not in the contract yet (part B
   adds it), so stop in 2a is always `ambiguous_kind`. Errors in 2a cannot
   lead to a merge: there is no merge call in 2a code.
8. **`df-launch` operations in 2a:** `check` (role self-report: UID, GID, groups, environment,
   `cwd`, open descriptors — for `doctor` and acceptance) and `check-github` (`GET /user`
   with machine user token, only `df-exec`). `run` (`run_id` — stdin) resolves the release **from
   the run record**, not from `current` (r1 N5), verifies role proof freshness and
   refuses "pipeline — stage 3": no pipeline table in the 2a release.
9. **Level 2 in v1 is unreachable until harnesses are verified** (consequence of owner decision
   24.10, §3.6 "v1 State"): no current proof for model roles. `doctor --product
   P` shows level 2 "not reached: model access not verified", if the other
   level 2 checks are green. Stage 2a acceptance — table §4.5, not reaching level 2.
10. **App installation check in 2a**: App installations ⊆ repos from `products.toml`; otherwise
    `refused: app_installation_outside_products`. Full traversal: all installation and
    repository pages; error on any page — `unknown`/"data unavailable", not success (r1).
    Check "installation on `approval-policy` or `df-trust` — violation" (§6.1) requires
    binding and in 2a — "not checked (stage 3)" in the operation evidence.
11. **Transfer from stage 1 plan** ("Out of scope"): roles and checks on their behalf (Tasks 1,
    5, 13, 14); `fullfsync` SQLite (Task 11); minor r7 №2 — new `request_id` after
    `stale_snapshot` (Task 11, client); run model pin and change event on `resume`
    (Task 6); `df-run-start` does not execute release code before privilege drop (Task 6, test with
    sentinel); role launch working directory — outside the builder tree, responsibility of
    `df-launch` (Task 5, test with observer). Minor r7 №1 (full candidate-PR composition) —
    2b (decision 7).
12. **Human entries — unprivileged `darkfactory` commands** (r1 N4). On macOS
    `sudo` opens the caller's working directory with `euid = 0` (stage 1 evidence §9), and
    after `sudo` starts this cannot be fixed. Therefore the standard human entries are
    `darkfactory launch <role> <op>` and `darkfactory run start|resume …`: the reader command from
    the human user does `chdir("/")`, closes descriptors > 2 and only then
    `execve("/usr/bin/sudo", …)` with fixed argv. Direct call `sudo …/df-launch` from
    an arbitrary directory — an unsupported path (README), like direct release code call
    from root in stage 1.
13. **`sudo -l` check: human and roles are distinguished** (r1 N1, N2). For `df-build` —
    still no rules. For `df-exec`/`df-review` — the effective rule set
    **equals** the generated one (extra command, `SETENV`, wider `RunAs` — violation).
    For `df-publisher` — no rules. For the operator — generated rules
    **are present**; other operator rights (admin) are not checked: the human already
    holds `sudo` (§2.1). `platform.account_problems` loses the sudo check; it is done by
    `sudoers.policy_problems(name)` per the table above.
14. **Publisher response schema** (r1 N15, spec rev 9 §5.5 edit): `outcome ∈ {done, refused,
    unknown, stale_snapshot}`; `perimeter-status` with outcome `done` carries
    `state ∈ {blocked, clear, unavailable}` and `reason` (for `unavailable`: `no_binding`,
    `busy`, `integrity`, `epochs_unavailable`, `lost`, `not_initialized`,
    `restore_pending`; snapshot fields — `null`). `unavailable` — perimeter state, not
    the operation outcome.
15. **SQLite power loss — out of v1, as with install** (r1 N16; **owner decision
    26.10**; changes spec requirement §6.1 "Platform prerequisites"). Stage 2a
    acceptance verifies effective pragmas and recovery after process crash; the safety of a
    confirmed `COMMIT` on power loss is asserted only by SQLite documentation
    for the chosen pragmas and is not tested. Spec rev 9 adds this to §0 "What the spec does not
    promise" and §6.1. Alternative — VM scenario with hard reset in Task 14 (cost:
    separate infrastructure, unavailable on GitHub hosted runners).

## Global Constraints

- Package `df/` — stdlib only; Python ≥ 3.12; `ruff`, `pyrefly`, line ≤ 88.
- Paths — only via `df.paths.Layout`; one root per process (D2). Absolute path outside
  `Layout` is allowed only for system objects: `/etc/sudoers.d/df`, system CLI.
- Root executes only the admin environment (§3.9). App key holder — same (decision 3).
- Roles: `df-exec`, `df-review`, `df-publisher`; without admin groups
  (`platform.ADMIN_GROUPS`), shell — from `platform.NOLOGIN_SHELLS`, UID/GID — range
  `platform.ID_RANGE`.
- Sudoers: `NOPASSWD`, `NOSETENV`, `env_reset`, limited `RunAs`, no wildcard in
  arguments, `!log_output` for publisher commands (§4.1). File is verified with `visudo -c -f`
  before install; install is atomic (`0440`, root).
- Publisher request — JSON on stdin, ≤ 64 KiB (`65536` bytes), strict schema per operation,
  unknown fields — refusal (§5.3). Response — JSON on stdout, outcome `done | refused | unknown`
  (+ `stale_snapshot` for `perimeter-status`) (§5.5, §6.1).
- Secret (`read-token`, App key, machine user token) must not appear in argv, publisher logs,
  evidence, saved git remotes, and sudo I/O log (§4.4).
- Refusal always with a reason; infrastructure failure in acceptance — fail, not skip (§3.8).
- User messages — in Russian; code, identifiers and file names — in English.
- Tests requiring root — only in CI runners (gate `tests/df/conftest.py`).
- PRs touching `df/` or `tests/df/` — label `human-merge-required`.

## Review Focus

1. **`SUDO_UID` on environment substitution.** `sudo -E` and an extra argument after the operation —
   sudo refusal. `SUDO_UID=0 sudo …` from `df-exec` — sudo sets `SUDO_UID` to the caller's own,
   so the allowed operation **passes**, and the publisher evidence names the sender
   `df-exec`, not root; `self-check` does not receive such a call. If the sudoers rule still
   triggered for another operation (corrupted file), the publisher rejects it itself. Test — Task 7
   (`test_sender_*`), acceptance — Task 14.
2. **Retry after failure between intent and response.** The publisher crashed after writing the
   `publish-review` intent, but before writing the result; a repeat of the same request verifies
   GitHub by the marker with the request key, rather than publishing a second time. Test — Task 9
   (`test_publish_review_reconciles_after_crash`).
3. **Concurrent identical `request_id` with different content** — exactly one receives a refusal
   (§5.6). Test — Task 7 (`test_reserve_concurrent_conflict`), with processes, not threads.
4. **Broken SQLite** (truncated file, inconsistent index, unknown state)
   → `unavailable`, the database is not silently recreated. Test — Task 11.
5. **`read-token` token leak.** The token is only in the response stdout; publisher log,
   evidence, `ps` during read, git config after read — without it. Test — Task 9
   (`test_read_token_not_journaled`), acceptance — Task 14/15.

---

## Order and dependencies

| Task | Contents | Depends on |
|---|---|---|
| 1 | OS roles and accounts | — |
| 2 | `publisher.toml`, `products.toml`, `trust.toml` schemas, run record | 1 |
| 3 | sudoers: generation, verification, install, effective settings | 1, 2 |
| 4 | `libexec/` wrappers, admin environment entries, `roles setup` | 1–3 |
| 5 | `launch exec` up to release `execve`; role operations; `darkfactory launch` entry | 4 |
| 6 | `df-run-start`: run registry, privilege drop, model pin | 2, 4, 5 |
| 7 | publisher skeleton: request, sender, run, id reservation, journal | 2, 4, 6 |
| 8 | GitHub App client: JWT via `openssl`, installation token, self-check | 7 |
| 9 | `publish-review`, `read-token`, reconciliation | 7, 8 |
| 10 | `merge` 2a: kind routing, `Precheck` interface | 7, 8 |
| 11 | SQLite perimeter journal; `record-violation`, `perimeter-status`; client | 7 |
| 12 | `setup-agent`: App key, machine user token (write via descriptors), checks | 4, 5, 7, 8 |
| 13 | `doctor --product P`: level 2 | 3–12 |
| 14 | root acceptance §4.5 (CI, both OSes, without GitHub) | 1–13 |
| 15 | live acceptance on the stand, evidence, documentation | 14, steps H |

Human steps (H, parallel to Tasks 1–14, before Task 15):
- **H1.** Create private `df-roles-probe-private`, ruleset like `df-roles-probe`
  (id 24926051), `ai-prosto` — write.
- **H2.** App 5285716: issue a new key, delete the old one; App installation — **only**
  `df-roles-probe-private` (otherwise `self-check` blocks the stand, decision 10). Checklist —
  `_cowork_output/2026-10-13-df-installer/stage2a-human-steps.md`.
- **H3.** Fine-grained PAT `ai-prosto` only on `df-roles-probe-private`
  (`contents: write`, `pull_requests: write`, `metadata: read`), expiry ≤ 30 days.
- **H4.** Environment `df-stage2-live` in devtools: required reviewer — owner; secrets
  `DF_STAND_APP_KEY`, `DF_STAND_MACHINE_TOKEN`; variables `DF_STAND_REPO_ID`,
  `DF_STAND_APP_ID`, `DF_STAND_INSTALLATION_ID`.

---

### Task 1: OS Roles and Accounts

**Files:**
- Create: `df/roles.py`
- Modify: `df/platform.py` (generalize account creation), `df/paths.py` (role home directories)
- Test: `tests/df/test_roles.py`, `tests/df/test_platform.py` (extend)

**Interfaces:**
- Consumes: `platform.create_build_user`, `ACCOUNT_ATTRS`, `account_problems`,
  `config.Account`, `load_accounts`/`dump_accounts`.
- Produces:
  - `roles.ROLE_USERS: tuple[str, ...] = ("df-exec", "df-review", "df-publisher")`;
  - `roles.MODEL_ROLE_USERS = frozenset({"df-exec", "df-review"})` (roles that
    models execute; `models.ROLE_CONTEXT` references only them);
  - `Layout.role_home(name: str) -> Path` — `<root>/Users/<name>` (macOS) or
    `<root>/home/<name>` (Linux); `Layout.build_home` = `role_home("df-build")`;
  - `platform.create_service_user(layout: Layout, name: str) -> Account` — what
    `create_build_user` currently does, for any name from `ROLE_USERS ∪ {"df-build"}`; fail
    step — `f"user:{name}"`; `create_build_user(layout)` remains a thin wrapper;
  - `platform.verify_service_user(layout: Layout, name: str) -> list[str]`;
  - `roles.ensure_roles(layout: Layout) -> dict[str, Account]` — creates missing
    roles by intent in `ROLE_USERS` order, returns all three `ready` records.

- [ ] **Step 1: Tests**

```python
def test_role_users_exact():
    assert roles.ROLE_USERS == ("df-exec", "df-review", "df-publisher")
    assert roles.MODEL_ROLE_USERS == {"df-exec", "df-review"}

def test_model_roles_map_into_model_role_users():
    assert set(models.ROLE_CONTEXT.values()) <= roles.MODEL_ROLE_USERS

def test_role_home_platform(tmp_path, monkeypatch):
    lay = Layout(tmp_path.resolve())
    monkeypatch.setattr(sys, "platform", "linux")
    assert lay.role_home("df-exec") == lay.root / "home" / "df-exec"

def test_create_service_user_refuses_foreign_record(fake_records):
    fake_records.user("df-exec", uid=600)          # exists, not ours
    with pytest.raises(StepFailed, match="user:df-exec.*not created by darkfactory"):
        platform.create_service_user(layout, "df-exec")

def test_ensure_roles_resumes_creating(fake_os):
    # `creating` record for df-review — retry fills in missing attributes
    ...
    assert {a.state for a in roles.ensure_roles(layout).values()} == {"ready"}

def test_ensure_roles_distinct_ids(fake_os):
    accs = roles.ensure_roles(layout)
    assert len({a.uid for a in accs.values()}) == 3
```

`fake_records`/`fake_os` — existing fixtures `tests/df/test_platform.py` for
`read_record`, `run_command`, `pwd`/`grp`; extend with a name parameter.

- [ ] **Step 2: Run — FAIL** (`uv run pytest tests/df/test_roles.py -q`).
- [ ] **Step 3: Implementation.** The constant `BUILD_USER` and literals `"build-user"` in
  `create_build_user` and helper functions are replaced with parameter `name`; step —
  `f"user:{name}"` (for `df-build` keep the old step `build-user` — stage 1 tests
  and `install_table` expect it). `ID_RANGE` is shared: `_free_id` finds the first free
  value, already-used values by created roles are excluded naturally.
  **Sudo check is moved out of `account_problems`** (decision 13): the function checks only
  identity, groups, shell and home directory; `verify_build_user` adds
  `sudoers.policy_problems("df-build")` (no rules — as now), roles — their own
  policy (Task 3). Test: `test_account_problems_ignores_sudo` and
  `test_verify_build_user_still_refuses_rules` (fixture `sudo-l/linux-some.out`).
- [ ] **Step 4: Stage 1 tests green** — `uv run pytest tests/df -q` (without root tests).
- [ ] **Step 5: Commit** `feat(df): service roles df-exec/df-review/df-publisher`

---

### Task 2: `publisher.toml`, `products.toml`, `trust.toml` schemas, run record

**Files:**
- Create: `df/stage2_config.py`
- Modify: `df/config.py` (`STAGE_OF`, `STATE_SCHEMAS`), `df/doctor.py` (`_later_stage_files`)
- Test: `tests/df/test_stage2_config.py`

**Interfaces:**
- Produces:
  - `PublisherConfig(senders: Mapping[int, frozenset[str]], api_base: str)` — UID →
    operations; `api_base` — default `"https://api.github.com"`; another value
    is allowed only as `http://127.0.0.1:<port>` (r2 N6: inter-process transport for
    offline acceptance), root file `0644` — model roles do not change it; each publisher
    response carries `evidence.api_base`, and `doctor` with a non-standard value gives
    `github.app` and `github.machine_user` "violated: non-standard API" — level 2 is
    unachievable with it;
    `parse_publisher(text) -> PublisherConfig`, `dump_publisher(cfg) -> str`;
    `expected_publisher(accounts: Mapping[str, Account]) -> PublisherConfig` —
    `df-exec`: `{"merge", "record-violation", "perimeter-status"}`;
    `df-review`: `{"publish-review", "read-token", "record-violation", "perimeter-status"}`
    (table §5.2);
  - `Product(repository_id: int, full_name: str, profile: Literal["fork", "write"],
    app_id: int, installation_id: int, machine_user: str, checkout: str)`;
    `parse_products(text) -> dict[int, Product]` (keys — `repository_id`, duplicate —
    refusal), `load_products(path) -> dict[int, Product]` (no file → `{}`);
  - `TrustBinding(host: str, df_trust_repository_id: int, df_trust_full_name: str,
    df_trust_branch: str, approval_policy_repository_id: int, transport: Literal["public"])`;
    `load_trust(path) -> TrustBinding | None`;
    `TrustBinding.root_id -> tuple[str, int, str]` = `(host, df_trust_repository_id,
    df_trust_branch)`;
  - `RunRecord(run_id: str, release_id: str, release_digest: str, admin_digest: str,
    product: int, models: Mapping[str, ModelPin], root_id: tuple[str, int, str] | None,
    started_at: str, started_by_uid: int)`; schema `df/run/v1` (JSON);
    `dump_run(rec) -> str`, `parse_run(text) -> RunRecord`;
  - `ModelPin(harness: str, harness_version: str, model: str, actual_model: str,
    effort: str, params: Mapping[str, str], config_hash: str)`.
- `STAGE_OF` after Task 2: `{"trust.toml": 3, "products.toml": 3}` — `publisher.toml`
  is parsed by the `etc.schemas` check (stage 2a); `products.toml` and `trust.toml` remain
  "not checked (stage 3)" at level 1, while `doctor --product` (Task 13) parses them.

- [ ] **Step 1: Tests**

```python
def test_publisher_expected_table():
    accs = {n: Account(n, uid, uid, "ready", "t") for n, uid in
            (("df-exec", 601), ("df-review", 602), ("df-publisher", 603))}
    cfg = expected_publisher(accs)
    assert cfg.senders[601] == {"merge", "record-violation", "perimeter-status"}
    assert cfg.senders[602] == {"publish-review", "read-token",
                                "record-violation", "perimeter-status"}
    assert 603 not in cfg.senders            # publisher is not its own sender

def test_publisher_roundtrip_and_unknown_key():
    text = dump_publisher(cfg)
    assert parse_publisher(text) == cfg
    with pytest.raises(ConfigError, match="unknown key"):
        parse_publisher(text + 'extra = 1\n')

def test_publisher_unknown_operation_refused():
    with pytest.raises(ConfigError, match="operation"):
        parse_publisher('schema = "df/publisher/v1"\n[[sender]]\nuid = 601\n'
                        'operations = ["shell"]\n')

def test_products_duplicate_repository_id():
    with pytest.raises(ConfigError, match="duplicate"):
        parse_products(two_rows_same_id)

def test_trust_transport_public_only():
    with pytest.raises(ConfigError, match="transport"):
        parse_trust(text_with_transport("app"))

def test_run_record_roundtrip():
    assert parse_run(dump_run(rec)) == rec

def test_run_record_rejects_unknown_field():
    with pytest.raises(ConfigError):
        parse_run(json.dumps({**json.loads(dump_run(rec)), "x": 1}))
```

- [ ] **Step 2: FAIL.**
- [ ] **Step 3: Implementation** — using the same approach as `config.py` (`_parse_toml`,
  `_check_keys`); `publisher.toml`: `schema`, array `[[sender]]` with `uid` and
  `operations` (sorted list of strings from `OPERATIONS = ("publish-review",
  "read-token", "merge", "record-violation", "perimeter-status")`); `products.toml`:
  array `[[product]]` with `Product` fields; `run` — JSON with `schema = "df/run/v1"`,
  canonical output `json.dumps(..., sort_keys=True, separators=(",", ":"))`.
- [ ] **Step 4: PASS + stage 1 `doctor` tests** (`etc.publisher.toml` no longer "stage 2").
- [ ] **Step 5: Commit** `feat(df): stage-2 config schemas and run record`

---

### Task 3: Sudoers

**Files:**
- Create: `df/sudoers.py`
- Test: `tests/df/test_sudoers.py`

**Interfaces:**
- Consumes: `Layout`, `roles.ROLE_USERS`, `Account`.
- Produces:
  - `SUDOERS_FILE = Path("/etc/sudoers.d/df")` (system path; in the acceptance `<R>` world — the
    same file: roles and sudo are system-wide);
  - `render(layout: Layout, operator: str) -> str` — exact text (below);
  - `validate(text: str) -> list[str]` — `visudo -c -f <tmp>`; problems — output lines;
  - `install(text: str) -> None` — write to a temp file in the same directory (`0440`,
    root), `validate`, `rename`; otherwise fail step `sudoers`;
  - `policy_problems(name: str, *, layout: Layout, operator: str) -> list[str]` — parse
    `sudo -n -l -U <name>` (decision 13): `df-build`, `df-publisher` — no rules;
    `df-exec`, `df-review` — the set (RunAs, tags, command with arguments) **equals**
    the generated one for that role; operator — generated operator rules
    **are present** in their set, the rest is not checked;
  - `io_log_problems(layout) -> list[str]` — **supported I/O log contract**
    (r2 N2): output streams of the `df-publish` command are not logged. Check by
    effective `Defaults` that `sudo -l -U <role>` prints for `df-exec` and
    `df-review` ("Matching Defaults entries" and "Runas and Command-specific
    defaults" sections): for the `df-publish` command the last value of each of `log_output`,
    `log_stdout`, `log_stderr`, `log_ttyout` must be "off"; any mention of
    `log_servers`, as well as `log_output`-family with undeterminable scope or
    unrecognized string — "violated: I/O log configuration is not verifiable"
    (not success). `log_input`/`log_stdin`/`log_ttyin` do not interfere (publisher stdin — request,
    no secrets in it). Behavioral check — in acceptance (Task 14), not in `doctor`.

Text (path names — from `layout`; `<op>` — operator, the OS username of the human):

```
# generated by darkfactory roles setup; do not edit
Defaults:df-exec, df-review env_reset, !setenv
Defaults!/opt/df/libexec/df-publish !log_output
<op> ALL=(df-exec) NOPASSWD: NOSETENV: /opt/df/libexec/df-launch df-exec check, \
    /opt/df/libexec/df-launch df-exec check-github
<op> ALL=(df-review) NOPASSWD: NOSETENV: /opt/df/libexec/df-launch df-review check
df-exec ALL=(df-review) NOPASSWD: NOSETENV: /opt/df/libexec/df-review-run ""
df-exec ALL=(df-publisher) NOPASSWD: NOSETENV: /opt/df/libexec/df-publish merge, \
    /opt/df/libexec/df-publish record-violation, \
    /opt/df/libexec/df-publish perimeter-status
df-review ALL=(df-publisher) NOPASSWD: NOSETENV: \
    /opt/df/libexec/df-publish publish-review, /opt/df/libexec/df-publish read-token, \
    /opt/df/libexec/df-publish record-violation, \
    /opt/df/libexec/df-publish perimeter-status
```

A command with listed arguments allows exactly those; a command without arguments — any,
so `df-review-run` is written with `""` (only without arguments, r1 N13). `df-launch df-exec
run` is not in sudoers: it is called by `df-run-start` after privilege drop, not via sudo.
`df-run-start` is not written in sudoers: the human calls it with ordinary `sudo` (§4.1 last
line) via `darkfactory run` (decision 12). `df-publish self-check` — root only,
no rule.

- [ ] **Step 1: Tests** — exact text (`test_render_exact` with snapshot
  `tests/df/fixtures/sudoers/expected.txt`, root `/`); `<R>`-root gives paths `<R>/opt/df/…`;
  no `*`, `ALL` on the right only in host position; `operator` from `ROLE_USERS ∪ {"root",
  "df-build"}` → `ValueError`; invalid name (space, `,`, `:`, `=`, `\`) → `ValueError`;
  `validate` on corrupted text (substituted `run_command`) → problems; `install` on
  problems does not call `rename`; `policy_problems` on `sudo -l -U` output snapshots of both
  platforms (`tests/df/fixtures/sudoers/sudo-l-*.txt`): role with extra tag `SETENV`, extra
  command, wider `RunAs` → problem with name; operator with `(ALL) NOPASSWD: ALL` plus
  generated rules — no problems; operator without `df-launch` rule — problem;
  `df-publisher` with any rule — problem.
- [ ] **Step 2: FAIL.** **Step 3: Implementation** (`run_command` with `_SYSTEM_ENV`; `visudo`
  path — `/usr/sbin/visudo`). **Step 4: PASS.**
- [ ] **Step 5: Commit** `feat(df): sudoers rules for stage-2 roles`

---

### Task 4: `libexec/` wrappers, entry subcommands, `darkfactory roles setup`

**Files:**
- Create: `df/libexec.py` (wrapper texts and verification), `df/roles_setup.py`
- Modify: `df/paths.py` (`libexec`, `run_start`, `runs_dir`, `publisher_dir`,
  `perimeter_dir`, `secrets_dir`), `df/cli.py` (subcommands `roles setup` — writer;
  `publisher serve <op>`, `run start|resume`, `launch exec <role> <op>`,
  `launch <role> <op>` — readers), `df/launcher_entry.py` (`WRITER_COMMANDS +=
  (("roles", "setup"), ("setup-agent",))`)
- Test: `tests/df/test_libexec.py`, `tests/df/test_roles_setup.py`, `tests/df/test_cli.py`

**Interfaces:**
- Produces:
  - `Layout.libexec = opt/"libexec"`, `Layout.run_start = bin_dir/"df-run-start"`,
    `Layout.runs_dir = var/"runs"`, `Layout.publisher_dir = var/"publisher"`,
    `Layout.perimeter_dir = var/"perimeter"`, `Layout.secrets_dir = etc/"secrets"`;
  - `libexec.WRAPPERS = ("libexec/df-launch", "libexec/df-review-run",
    "libexec/df-publish", "bin/df-run-start")` — paths relative to `opt`;
  - `libexec.wrapper_text(layout: Layout, name: str, admin_python: Path) -> str`;
  - `libexec.wrapper_problems(layout: Layout, admin_python: Path) -> list[str]` — each
    file: regular, root, `0755`, text equals expected, path passes
    `platform.trusted_path_problems`;
  - `roles_setup.run(layout: Layout, *, operator: str, snap: Snapshot) -> None` — steps
    under writer lock via `journal.run_steps`: `roles` (`ensure_roles`) →
    `dirs` → `publisher-config` (`expected_publisher` → `/etc/df/publisher.toml`) →
    `perimeter-init` (`create_db` from `df-publisher` via `run_as`, Task 11) →
    `libexec` → `sudoers` (`render`, `install`) → `verify` (`wrapper_problems`,
    `policy_problems` for five names).

**Wrappers** (decision 3). Each — `sh` script root `0755` of one line
`exec <admin Python of current record> -I -B -S /opt/df/bin/darkfactory-entry.py
<subcommand> "$@"`; entry — that same `darkfactory-entry.py` from stage 1, without changing
the contract. Admin Python path — from the `current` record at the time of `roles setup`;
installing a new release with a different Python makes wrappers stale, and `doctor`
(`roles.libexec`) shows this — `roles setup` rewrites them.

| Wrapper | Entry subcommand | Executed as |
|---|---|---|
| `libexec/df-launch` | `launch exec` | role (sudo changed UID) |
| `libexec/df-review-run` | `launch exec df-review review` | `df-review` |
| `libexec/df-publish` | `publisher serve` | `df-publisher` |
| `bin/df-run-start` | `run start` / `run resume` (by first argument) | root |

Entry subcommands — readers (`mode_of` → `reader`), do not take the writer lock.
`df.cli` parsing accepts exactly the wrapper form: `publisher serve` — one operation
argument from six (`OPERATIONS` + `self-check`); `launch exec` — `<role> <op>`; extra
argument — refusal 2 before reading stdin.

Directories of step `dirs` (creation by rule §3.3 "Created objects", exact mode):

| Path | Owner | Mode |
|---|---|---|
| `/opt/df/libexec` | root | `0755` |
| `/var/lib/df/runs` | root | `0755` (write — root; read — publisher and roles) |
| `/var/lib/df/publisher` | `df-publisher` | `0700` |
| `/var/lib/df/perimeter` | `df-publisher` | `0700` |
| `/etc/df/secrets` | `df-publisher` | `0700` |
| `~df-exec/work`, `~df-review/work` | own role | `0700` |

- [ ] **Step 1: Tests** — `test_wrapper_text_exact` (snapshots in
  `tests/df/fixtures/libexec/`); `test_wrapper_problems_*` (foreign owner, `0775`, different
  text, symlink instead of file, stale Python path); `test_roles_setup_steps_order`
  (on `sudoers` failure file not installed, `verify` did not run);
  `test_roles_setup_idempotent`; `test_roles_setup_requires_openssl`;
  `test_cli_roles_setup_is_writer` (`mode_of(["roles", "setup"]) == "writer"`, without root —
  refusal before lock); `test_cli_service_commands_are_readers`;
  `test_publisher_serve_extra_arg_refused_before_stdin`.
- [ ] **Step 2: FAIL.** **Step 3: Implementation.** `install.toml` — optional CLI
  `openssl` key (not in `config.REQUIRED_CLI`; `roles setup` requires it). `--operator`
  default — `SUDO_USER`; without it and without the flag — refusal "specify --operator"; name
  of operator from `ROLE_USERS ∪ {"root", "df-build"}` — refusal.
- [ ] **Step 4: PASS + `uv run pytest tests/df -q`.**
- [ ] **Step 5: Commit** `feat(df): roles setup and libexec wrappers`

---

### Task 5: `launch exec` (`df-launch`) and human entry `darkfactory launch`

**Files:**
- Create: `df/launch.py` (admin part: from role to release `execve`),
  `df/launch_release.py` (release code: role operations)
- Modify: `df/cli.py`
- Test: `tests/df/test_launch.py`, `tests/df/test_launch_release.py`

**Interfaces:**
- `launch.ENV_ALLOW = ("HOME", "PATH", "LANG", "TZ")` (+ harness variables from
  release table; in 2a — empty);
- `launch.role_env(layout, role) -> dict[str, str]` — `HOME` = `role_home(role)`,
  `PATH` = `"/usr/bin:/bin"`, `LANG` = `"C.UTF-8"`, `TZ` = `"UTC"`;
- `launch.role_cwd(layout, role) -> Path` — `role_home(role)/"work"`;
- **Snapshot carries the full registry** (r4 N1): `df/state.py` — field `Snapshot.releases:
  ReleasesConfig | None` (parsed `RawSnapshot.releases_text`, the same text from
  which `entry` is already taken); `parse_snapshot` saves it; entry contract
  `launcher_entry → cli.main` is not changed. Test `test_service_commands_reread_nothing`
  (mechanism of `test_main_rereads_nothing` from stage 1 for `launch exec`, `publisher serve`,
  `run start|resume`): after receiving the snapshot, reading `releases.toml`, `install.toml`,
  `current` is forbidden; `current = B`, run on `allowed` A → A; A revoked in snapshot →
  refusal; editing files after snapshot does not mix records;
- `launch.release_for(layout, op, snap, stdin) -> tuple[str, Path, str | None]` — for
  `check`, `check-github` — `snap.release_id` (one entry snapshot), `run_id = None`; for
  `run` and `review` — `run_id` from stdin (≤ 256 bytes, `[A-Za-z0-9._-]+`) → record
  `/var/lib/df/runs/<run_id>.json` (root, no symlinks) → its `release_id`; release record in
  `snap.releases` `allowed` and digest matches, otherwise refusal with reason
  (`release_revoked`, `release_unknown`) (r1 N5);
- `launch.exec_main(argv, *, layout, snap) -> int` — `argv = [role, op]`, order:
  1. `os.closerange(3, …)` — before reading stdin and any files;
  2. actual UID/EUID/GID == role record in `accounts.toml`, otherwise refusal 2;
  3. `os.chdir(role_cwd)`; environment — `role_env` (`os.environ` is cleared);
  4. `release_for`;
  5. `os.execve(<release>/venv/devtools/bin/python, [python, "-I", "-B",
     <release>/src/devtools/df/launch_release.py, role, op, release_id, run_id or "-"],
     role_env)` — stage 1 release paths (`venv/<repo>`, `src/<repo>`, r1 N3); `run_id`
     reaches release code (r2 N1). Under `-I` the script directory is not in `sys.path`:
     `launch_release.py` itself adds `<release>/src/devtools` (computed from
     `__file__`) as the first line;
- `launch.human_main(argv) -> int` — `darkfactory launch <role> <op>` (decision 12):
  `chdir("/")`, `closerange(3, …)`, then `os.execv("/usr/bin/sudo", ["sudo", "-n",
  "-u", role, "<libexec>/df-launch", role, op])`;
- `launch_release.main(argv) -> int` — `argv = [role, op, release_id, run_id | "-"]`;
  `release_id` is verified against the file's directory (`Path(__file__).parents[3].name`), otherwise
  refusal; 2a operations:
  - `check` → JSON `check_report()`;
  - `check-github` (only `df-exec`) → JSON `{login, products: {repository_id:
    {full_name, permissions}}}`: `GET /user` and `GET /repos/{full_name}` for each
    product in `products.toml` (read from role; `/etc/df` — `0644`) with this install's
    `machine_user`; token — as header from `~/.config/df/github-token` (r2 N3);
  - `run` (`df-exec`) → `RunRecord` and events `runs/<run_id>.events.jsonl` (effective
    pin — original plus accepted `model_change`, not current `models.toml`) →
    `probe.pin_ready(layout, role, pin)` for model roles of **own** context
    (`interview`, `author`) → refusal "pipeline — stage 3";
  - `review` (`df-review`, via `df-review-run` with stdin `run_id`) → same for roles
    of `df-review` context (`reviewer`, `executor-review`, `edge-check`, `judge`) → refusal
    "pipeline — stage 3". Each role's proof freshness is checked from its UID (r2 N1);
- `probe.pin_ready(layout, role, pin: ModelPin) -> ProbeStatus` (new in `df/probe.py`) —
  **admission without harness launch**: `executable_target` → SHA-256 → adapter profile
  (unknown or "isolation not confirmed" → "not supported"), managed context
  (`managed_context`), role authorization fingerprint; then `probe_status` of the last record
  against these facts and against the pin (`config_hash`, harness version, model ID). In v1 —
  always "not supported: isolation not confirmed";
- `launch_release.check_report() -> dict[str, object]` — `nonce` (128 random bits),
  `uid`, `euid`, `gid`,
  `groups`, `env` (names), `cwd`, `fds` (descriptors > 2, open at the first module operators — inherited
  from the caller, Task 14a F3), `denied` (results of
  attempts to open a fixed list of foreign paths: `errno` per each).

- [ ] **Step 1: Tests** — `test_role_env_ignores_caller` (`SSH_AUTH_SOCK`, `GH_TOKEN`,
  `GITHUB_TOKEN`, `DYLD_INSERT_LIBRARIES`, `LD_PRELOAD`, `PYTHONPATH` — none);
  `test_exec_main_order` (substituted `os.*`: `closerange` → UID check → `chdir` →
  stdin read → `execve`, exactly in this order); `test_exec_main_refuses_uid_mismatch`;
  `test_release_for_run_uses_record_not_current` (record A, `current` = B → A);
  `test_release_for_run_revoked` (record A revoked, `current` = B allowed → refusal);
  `test_execve_paths_match_stage1_layout` (paths from `build.py`: `venv/devtools`,
  `src/devtools`); `test_human_main_chdir_before_sudo`; `test_check_github_only_df_exec`;
  `test_launch_release_refuses_foreign_release_id`; `test_run_uses_record_pins_not_current_config`
  (after registration `models.toml` changed — record pin is checked);
  `test_run_two_records_same_release_distinct` (two records of one release with different pins —
  own record pin is checked); `test_run_resume_accepted_change_applies`;
  `test_review_checks_only_df_review_roles` (stale authorization only for
  `reviewer` → `review` refusal, `run` does not see it); `test_pin_ready_unsupported_harness`
  (harness without confirmed isolation → "not supported", harness is not executed).
- [ ] **Steps 2–4.** **Step 5: Commit** `feat(df): df-launch (admin pre-exec) and release role ops`

---

### Task 6: `df-run-start`

**Files:**
- Create: `df/run_start.py`
- Modify: `df/cli.py` (`run start|resume` behind entry; human form
  `darkfactory run start|resume` — per decision 12)
- Test: `tests/df/test_run_start.py`

**Interfaces:**
- Consumes: `RunRecord`, `ModelPin` (Task 2), `models.resolve`, `models.config_hash`,
  `probe.read_record` (only as data from `/var/lib/df/doctor/probes/`),
  `stage2_config.load_trust`.
- Produces:
  - `main(argv, *, layout, snap) -> int` — `run start --product ID` and
    `run resume RUN_ID [--accept-model-change]`; requires `euid == 0`;
  - `human_main(argv) -> int` — `darkfactory run …`: `chdir("/")`, `closerange`,
    `execv("/usr/bin/sudo", ["sudo", "<opt>/bin/df-run-start", *argv])` (sudo password
    is allowed, `-n` is not);
  - `new_run_id() -> str` — `f"run-{utc:%Y%m%dT%H%M%SZ}-{secrets.token_hex(8)}"`;
  - `register(layout, rec: RunRecord) -> None` — `/var/lib/df/runs/<run_id>.json`,
    root `0644`, `O_EXCL | O_NOFOLLOW`, `fsync` file and directory;
  - `pins_from_data(layout, product, cfg) -> dict[str, ModelPin]` — selection from
    `models.toml` and the last role probe record from `/var/lib/df/doctor/probes/`
    **as data**; no record — `harness_version = "not verified"`,
    `actual_model = "not reported"`;
  - `model_change(old: RunRecord, new: Mapping[str, ModelPin], step: int) -> dict | None`
    — event `{run_id, role, before, after, from_step}`; `from_step` — argument
    `--from-step N` of the `resume` command (required together with `--accept-model-change`);
    written to `/var/lib/df/runs/<run_id>.events.jsonl` (root, `O_APPEND`, `fsync`).

**Proof freshness (r1 N6).** `df-run-start` before drop reads only `/etc/df`,
`releases.toml`, its own registry and probe records in `/var/lib/df/doctor/probes/` — all root.
Proof freshness depends on facts in the role home directory (authorization fingerprint), and
it cannot be read before the drop; therefore it is checked by `launch_release` of the `run` operation **from
the role**, before any harness launch: `probe.probe_status` with current role facts; not
`confirmed` — refusal "model access not confirmed: <role>: <reason>". In v1 harnesses
are not supported (decision 9), so a run is registered and always stops at
this check; a probe record from acceptance fixture does not change this — `probe_status`
checks current facts, not the record.

Order (§5.8): data → run record → privilege drop (`setgroups([gid])`,
`setgid`, `setuid` with `accounts.toml` values; check `getuid() == geteuid() == uid`)
→ `os.execv(<libexec>/df-launch, ["df-launch", "df-exec", "run"])` with `run_id` on stdin
(pipe `os.pipe`, written before `exec`). `current` is not read after registration: release
`run` takes from the record (Task 5). `resume` — same record (same release); revoked
record release — refusal with reason even with `allowed` `current`.

- [ ] **Step 1: Tests** — `test_register_exclusive`; `test_no_role_home_read_before_drop`
  (substituted `open`/`os.stat`/`os.listdir`: no path under `role_home`, no
  product file before `setuid`); `test_release_code_not_executed_before_drop` — **stage 1 transfer**:
  in the fixture release `venv/devtools/bin/python` — sentinel writing a file when
  `euid == 0`; `run start` does not launch it before the drop (root test Task 14 repeats this
  with real `sudo`); `test_resume_model_change_needs_flag_and_step`;
  `test_resume_revoked_release_refused_even_if_current_allowed`;
  `test_revoked_release_refused_at_start`; `test_root_id_recorded`;
  `test_pins_from_data_never_reads_role_home`; `test_human_main_chdir_before_sudo`.
- [ ] **Steps 2–4.** **Step 5: Commit** `feat(df): df-run-start run registry and privilege drop`

---

### Task 7: Publisher skeleton

**Files:**
- Create: `df/publisher/__init__.py`, `df/publisher/request.py`, `df/publisher/store.py`,
  `df/publisher/main.py`
- Test: `tests/df/test_publisher_request.py`, `tests/df/test_publisher_store.py`,
  `tests/df/test_publisher_main.py`

**Interfaces:**
- `request.MAX_BYTES = 65536`, `request.READ_TIMEOUT = 5.0`;
- `request.parse(op: str, raw: bytes) -> Request` — schema `df/publisher-request/v1`; common
  fields for PR operations: `schema`, `request_id` (`[A-Za-z0-9][A-Za-z0-9._-]{7,127}`; leading dot would collide with `ids/.*.tmp` cleanup), `run_id`,
  `repository_id`, `pr`, `head_sha` (40 hex); `publish-review`: + `decision`
  (`approve | request_changes | comment`), `body` (≤ 60000 characters); `merge`: nothing
  beyond common; `read-token`: `request_id`, `run_id`, `repository_id`;
  `record-violation`: `request_id`, `run_id`, `root_id` (`{host, repository_id,
  branch}`), `source` (`approval-policy | df-trust`), `observed_at` (RFC 3339 UTC),
  `detail` (≤ 4000); `perimeter-status`: `request_id`, `run_id`, `root_id`,
  `expected_snapshot_sha`. Unknown field, wrong type, extra operation — `Refused`;
- `request.canonical(req) -> bytes` (JSON, `sort_keys`, no spaces) and
  `request.digest(req) -> str` (`sha256:`);
- `Outcome = Literal["done", "refused", "unknown", "stale_snapshot"]` (decision 14);
  `Response(schema="df/publisher-response/v1", outcome, reason: str | None,
  result: Mapping[str, object], evidence: Mapping[str, object])`; output — one JSON line;
  `evidence.response_nonce` — 128 random bits, generated by the publisher per response and
  present **only** in stdout (not in the request, not in the publisher journal) — a marker
  for the sudo I/O log behavioral check (r3 N3); `result` for `perimeter-status` — `{state: blocked|clear|unavailable, reason,
  snapshot_sha, last_epoch}`; `parse_response(bytes) -> Response` — for clients
  (round-trip test of all outcomes and states);
- `main.ADMIN_OPERATIONS = frozenset({"self-check"})` — sender root (`SUDO_UID == 0`),
  code constant, not `publisher.toml` string (decision 6);
- `main.sender(publisher_cfg, op, *, uid=os.getuid(), env=os.environ) -> int` —
  actual UID == `df-publisher` (`accounts.toml`); `SUDO_UID` — canonical
  decimal number (`0|[1-9][0-9]*`); `op ∈ ADMIN_OPERATIONS` ⇔ `SUDO_UID == 0`; otherwise
  `SUDO_UID` from table and `op` ∈ its operations; otherwise `Refused` (reasons:
  `not_publisher_uid`, `sender_unknown`, `operation_not_allowed`);
- `main.check_run(layout, snap: Snapshot, run_id) -> RunRecord` — record exists, release
  of record `allowed` in **snapshot registry** `snap.releases` (revoked → `refused:
  release_revoked: <reason>`), digest matches; `releases.toml` is not re-read
  (r4 N1); `root_id` of record is verified by perimeter operations (Task 11);
- `store.reserve(layout, sender_uid, op, req) -> Reservation` — §5.6 verbatim: global
  `flock` on `publisher/ids.lock` → temp file `ids/.<request_id>.<pid>.tmp` with
  `{sender, operation, digest}` → `fsync` → `os.link` to `ids/<request_id>` (`EEXIST` →
  verify binding) → `fsync` directory → delete own temp file → release
  global lock → `flock` by idempotency key
  `keys/<sha256(sender|op|digest)>.lock`. Binding mismatch — `refused:
  request_id_reused`. Cleanup of `ids/.*.tmp` from dead processes — **under the same global
  lock**, at the start of `reserve` (r1 N8): under the lock a temp file can only
  belong to a process that no longer holds it, i.e., a dead one;
- `store.intent(res, payload) -> None` / `store.result(res, response) -> None` — files
  `intents/<key>.json`, `results/<key>.json`, written with `write_atomic` with `fsync` directory;
  repeat with ready `result` → previous response (except `perimeter-status`, `read-token`,
  `self-check`); with `intent` without `result` → operation reconciliation branch. **`result` is written
  only for final outcomes** (`done`, `refused`); `unknown` is not saved, and
  repeat goes to reconciliation again — external action is never repeated (r2 N4).
  Storage rule (R23, see Task 8): result is stored for `done` and for a verified
  refusal (`Refused(verified_not_done=True)`, including before intent); handler must write
  intent before the external action. Only a **raised**
  `Refused(verified_not_done=True)` is considered verified; a returned `Response("refused")` — never.
  Handlers do not call `store.result` directly. Timeout of any publisher lock
  (key or `ids.lock`) — `unknown: in_flight` (R24), not `refused`;
- journal `publisher/journal.jsonl` — one line per request: time, sender, operation,
  `request_id`, `run_id`, digest, outcome; secrets are never written (response fields
  `read-token` are replaced with `"token": "<redacted>"`).

`main.main(argv, *, layout, snapshot) -> int`: `argv = [operation]` (extra argument →
refusal 2 without reading stdin); stdin is read with size and time limit
(`select` + `read`); order: sender → parse → run → reserve →
operation. Unexpected exception after writing intent → `unknown` (not `refused`).

- [ ] **Step 1: Tests** — parse: each field of each operation (parameterization table),
  65537 bytes → `refused: too_large`, slow stdin → `refused: read_timeout`;
  `test_sender_*`: uid is not publisher, `SUDO_UID` absent / `"0"` / `" 601"` / not from
  table, operation not allowed; `test_reserve_same_digest_resumes`,
  `test_reserve_conflict_refused`, `test_reserve_concurrent_conflict` (two `multiprocessing`
  processes with a start barrier, one id, different content → exactly one
  `refused`), `test_reserve_crash_leaves_no_partial` (failure point between `fsync` and `link` →
  next `reserve` cleans up temp file, `ids/<id>` absent),
  `test_cleanup_does_not_race_active_reserve` (barrier after process A's `fsync`, process B
  enters `reserve` → B waits for lock; A completes `link`; B with same id and different
  content → `request_id_reused`); `test_self_check_only_from_root_sender`
  (`SUDO_UID=601` + `self-check` → `operation_not_allowed`; `SUDO_UID=0` + `merge` →
  `operation_not_allowed`); `test_sudo_uid_noncanonical` (`" 601"`, `"0601"`, `"+601"`);
  `test_response_roundtrip`;
  `test_repeat_returns_previous_result`; `test_perimeter_status_and_read_token_not_replayed`;
  `test_extra_argv_refused_before_stdin`; `test_journal_has_no_token`.
Operation `self-check` (decision 6): request `{schema, request_id}`; **without** `run_id` —
order for it: sender → parse → reserve → operation (`check_run` is not
called, r2 N3); response `done` with `result = {installations: [{id, account,
repository_ids, permissions}], problems}` — `SelfCheckResult.to_json()`; result is not
replayed on repeat. For model operations unknown `run_id` —
`refused: run_unknown`; `doctor` uses this (check "publisher responds" without
registered runs).

- [ ] **Steps 2–4.** **Step 5: Commit** `feat(df): publisher request frame, sender, id reservation`

---

### Task 8: GitHub App client

> Rule R23 (one place in `main`): a request that has an intent or result (`lstat` by idempotency key) never receives `refused` — the outcome is replaced with `unknown` with reason `state_exists: <original>`; exception — a handler that raised `Refused(..., verified_not_done=True)`.
> `verified_not_done` is set by the handler only after reconciliation proving the external action was not performed.
> Handler contract Tasks 8–11: `ctx.record_intent(...)` strictly before the external action, and the handler test verifies that intent exists at the moment of the external call.

**Files:**
- Create: `df/publisher/github.py`
- Test: `tests/df/test_publisher_github.py`

**Interfaces:**
- `API = "https://api.github.com"`, `TIMEOUT = 20.0`, `USER_AGENT = "darkfactory-publisher"`;
- `Transport = Callable[[str, str, Mapping[str, str], bytes | None], tuple[int,
  Mapping[str, str], bytes]]` — (method, url, headers, body) → (status, headers, body);
  default `urllib`, without proxy from environment (`ProxyHandler({})`); tests substitute;
- `app_jwt(app_id: int, key: Path, *, openssl: Path, now: int) -> str` — header and
  payload (`iat = now - 60`, `exp = now + 540`, `iss = app_id`) in base64url;
  signature — `openssl dgst -sha256 -sign <key>` with data on stdin via new
  `platform.run_with_input(argv, data: bytes, *, timeout, env=_SYSTEM_ENV) -> RunResult`
  (like `run_command`, but `stdin` — pipe with `data`, r1 N14); key path in argv is allowed
  (secret — the content, not the path);
- `installation_token(jwt, installation_id, *, repository_ids: list[int] | None,
  permissions: Mapping[str, str] | None, transport) -> Token` — `POST
  /app/installations/{id}/access_tokens`; `Token(value, expires_at, permissions,
  repository_ids)`; response is verified: when `repository_ids`/`permissions` are specified
  the returned ones equal the requested (rights — equal to requested or requested plus exactly
  `metadata: read`, which GitHub issues implicitly; if `metadata` is requested — strict
  equality), otherwise `GitHubRefused("token_scope_mismatch")`; `repository_ids = []` —
  refusal before call; `expires_at` parsed (RFC 3339) and in
  `(now, now + 3600 + CLOCK_SLACK]`, `CLOCK_SLACK = 300` (host clock may lag behind
  GitHub), otherwise `token_expiry_invalid`; all network functions accept `api_base`
  (default `API`, value from `publisher.toml`); `self-check` connection to
  `OPERATION_TABLE` — Task 9;
- `installations(jwt, transport) -> list[Installation]` — `GET /app/installations`:
  response — **array**; all pages by `Link: rel="next"` (`per_page=100`, limit 50);
  `installation_repos(token, transport) -> list[int]` — `GET /installation/repositories`:
  response — **object** `{total_count, repositories}`; all pages; sum of lengths
  of `repositories` equals `total_count` of the last page. Error on any page,
  exceeding limit, unexpected form — `GitHubUnavailable`, not partial list
  (r2 N9);
- `SelfCheckResult(installations: tuple[Installation, ...], problems: tuple[str, ...],
  perimeter: PerimeterStats | None)`, `PerimeterStats(events: int, db_bytes: int,
  free_bytes: int)` (r4 N5: operational limits §6.1 — read by the publisher, the only one
  who opens the database; `None` with reason if database is unavailable),
  `Installation(id: int, account: str, repository_ids: tuple[int, ...],
  permissions: Mapping[str, str])`; `to_json()`/`from_json()` — serialization for the `self-check`
  response and parsing in `doctor` (r3 N5);
- `self_check(products, app_id, key, *, openssl, transport) -> SelfCheckResult` — all
  App installations with their repositories and permissions; problem
  `app_installation_outside_products: <id>`, if installation repos are not ⊆ `repository_id`
  of products with this `app_id` (decision 10);
- `call(method, path, token, body=None, *, transport) -> tuple[int, object]` — 5xx responses
  and network errors → `GitHubUnavailable`; 4xx → `GitHubRefused(status, message)`.

- [ ] **Step 1: Tests** — `test_jwt_claims` (decoded header and payload, signature
  verified with `openssl dgst -verify` using test key from `tests/df/fixtures/app/test-key.pem`,
  generated for the test); `test_token_scope_mismatch`; `test_no_env_proxy`
  (`HTTPS_PROXY` in environment is not used); `test_self_check_outside_products`;
  `test_5xx_is_unavailable`; `test_pagination_all_pages` and
  `test_pagination_error_is_unavailable` (second page 502 → not success);
  `test_total_count_mismatch` (only `installation_repos`);
  `test_self_check_result_roundtrip` (chain `self_check` → `Response` → `parse_response`
  → `SelfCheckResult.from_json` → check `github.app` Task 13: success, no product installation,
  insufficient permissions — without pre-written JSON); `test_installations_is_array`
  (object instead of array → `GitHubUnavailable`); `test_token_expiry_bounds`; `test_run_with_input_signs`
  (changing one payload byte breaks `openssl dgst -verify`).
- [ ] **Steps 2–4.** **Step 5: Commit** `feat(df): GitHub App client for the publisher`

---

### Task 9: `publish-review`, `read-token`, reconciliation

**Files:**
- Create: `df/publisher/ops.py`
- Test: `tests/df/test_publisher_ops.py`

**Interfaces:**
- `MARKER = "<!-- df-publisher:v1 request_key={key} head_sha={sha} -->"`;
- `escape_body(body: str) -> str` — **every** `<!--` in the model body is replaced with
  `&lt;!--` (r1 N17: the prefix list is not complete — for example, `<!-- ai-prosto-edge-check
  … -->` from `governance/edge_check/publish.py`); the publisher marker is added as the last
  paragraph after escaping;
- `publish_review(ctx, req) -> Response` — §5.4 pp. 1–3: `GET /repos/{full_name}/pulls/{pr}`
  with installation token (`pull_requests: write`): open, `base.repo.id == repository_id`,
  `head.sha == head_sha`, otherwise `refused: pr_state`; intent → `POST …/reviews` with
  `commit_id = head_sha`, `event` from `decision`; response: `commit_id == head_sha`,
  author — App bot, otherwise `unknown`;
- **ambiguous POST outcome** (timeout, connection dropped, 5xx after sending body) →
  immediately `reconcile_review`, without repeating POST (r2 N4); reconciliation unavailable → `unknown`;
- `reconcile_review(ctx, req, key) -> Response` — list of PR reviews (all pages), exactly one with marker
  `request_key=key` from App bot: `commit_id`, decision match → `done`; none →
  `unknown`; more than one → `unknown` with reason;
- `read_token(ctx, req) -> Response` — `installation_token(repository_ids=[repository_id],
  permissions={"contents": "read", "pull_requests": "read"})`; response: `token`,
  `expires_at`, `permissions`, `repository_ids`; result is **not** saved in `results/`.

Context `ctx` — `OpContext(layout, product: Product, app_key: Path, openssl: Path,
transport, now)`; `product` — from `products.toml` by `repository_id` (none → `refused:
product_unknown`); before each operation — `self_check` (decision 10).

- [ ] **Step 1: Tests** (fake transport with call recording):
  `test_publish_review_head_changed_refused`; `test_publish_review_base_repo_mismatch`;
  `test_publish_review_head_moves_between_get_and_post` (transport barrier after `GET`:
  head changed — `POST` goes with `commit_id` = request SHA, no re-read, response
  verified by `commit_id`);
  `test_publish_review_escapes_markers` (body with `<!-- df-publisher:v1 request_key=x -->`,
  `<!--APPROVAL`, `<!-- ai-prosto-edge-check head=… -->`, multiple consecutive markers → all
  escaped, exactly one real marker — publisher's);
  `test_publish_review_reconciles_after_crash` (intent exists, no result, review with marker on GitHub → `done` without second `POST`);
  `test_publish_review_timeout_reconciles` (transport creates review and responds with timeout →
  `done` with same `review_id`, no second `POST`); `test_timeout_reconcile_unavailable`
  (reconciliation also unavailable → `unknown`, `results/` empty, repeat reconciles again); `test_reconcile_no_marker_unknown`;
  `test_read_token_scope` (request with extra repo impossible by schema; GitHub response with
  `contents: write` → `refused: token_scope_mismatch`); `test_read_token_not_journaled`
  (journal, `intents/`, `results/` — without token value); `test_self_check_runs_first`.
- [ ] **Steps 2–4.** **Step 5: Commit** `feat(df): publish-review and read-token`

---

### Task 10: `merge` 2a — kind routing and `Precheck`

**Files:**
- Create: `df/publisher/merge.py`
- Test: `tests/df/test_publisher_merge.py`

**Interfaces:**
- `Kind = Literal["candidate", "brief", "finalize", "stop"]`;
- `branch_kinds(head_ref: str, patterns: Mapping[str, str]) -> set[Kind]` — patterns from
  `contracts/approval-branches/v1/patterns.env` of the release: `APPROVAL_CANDIDATE_TEMPLATE`
  (`spec/{ws_id}-approve-{wave}-{step}-{attempt}`) and it with
  `APPROVAL_FINALIZE_SUFFIX` (`-final`); glob output — rule from the contract header (`{…}` →
  `*`, collapse by one separator); `brief/*` → `brief`. No stop pattern in the
  contract yet — part B adds it, so `stop` kind is not recognized in 2a (2b);
- `ENVELOPE_PATH = ("workstreams", "*", "approvals", "*.yaml")` and
  `STOP_PATH = ("workstreams", "*", "approvals", "stops", "*-g*.yaml")` — per-segment
  patterns (`*` does not cross `/`), verified by test against `governance.act_envelope.envelope_path`
  and `stop_path`;
- `route(head_ref, paths, patterns) -> Kind | Refused`:
  - candidate — candidate branch without finalize suffix;
  - finalize — branch with suffix **and** every PR path — `ENVELOPE_PATH`;
  - brief — `brief/*`;
  - branch outside patterns, finalize with different path, path of form `STOP_PATH` for any branch —
    `refused: ambiguous_kind` (in 2a stop is always so);
- `class Precheck(Protocol): def __call__(self, kind: Kind, ctx, pr) -> Refused | None`;
  `UNAVAILABLE: Precheck` — always `Refused("precheck_unavailable")`;
- `merge(ctx, req, precheck=UNAVAILABLE) -> Response` — reads PR (open, base,
  `head_sha`), full list of PR files (`GET …/pulls/{pr}/files`, paginated, limit
  3000 files → `refused: too_many_files`), `route`, `precheck`. No `PUT …/merge`
  call in 2a: after `precheck is None` — `refused: merge_not_in_stage_2a` (not an exception),
  and `UNAVAILABLE` never returns `None`.

- [ ] **Step 1: Tests** — routing: candidate by pattern, finalize (suffix + only
  envelopes), brief; stop file → `ambiguous_kind`; finalize branch with extra path or with
  `approvals/stops/…` → `ambiguous_kind`; branch of old arity
  `spec/ws-approve-1-2` → candidate (glob form, as in contract);
  branch outside patterns → `ambiguous_kind`; `test_path_templates_match_act_envelope` (verify
  constants against `governance.act_envelope.envelope_path("ws", "n")` and `stop_path`);
  `test_merge_always_precheck_unavailable_in_2a`; `test_no_mutating_calls` (r1: transport
  records all calls; with `UNAVAILABLE` **and** with substituted `precheck` always
  returning `None` — calls to `/repos/…` are only `GET`; the only `POST` —
  installation token issuance `/app/installations/{id}/access_tokens`).
- [ ] **Steps 2–4.** **Step 5: Commit** `feat(df): merge kind routing (stage 2a, no merge)`

---

### Task 11: SQLite perimeter journal, `record-violation`, `perimeter-status`, client

> Client: missing or unparseable response line, as well as non-zero exit code without JSON — this is `unknown`.

> **Split (execution 28.10):** database restore — command `darkfactory perimeter
> restore` (`--from`/`--empty`/`--set-aside-old`), protocol steps 1–4 and (a)–(e) below and
> its six tests — moved to **Task 11r** (separate PR immediately following). Task 11 provides
> storage, operations, `perimeter-init`, the client and semantics of `restored_pending` /
> `restore.intent`, which `open_db` reads. Task 11r must be merged **before Task 14**:
> before the live installation there is no live install, so the `lost` state without exit does not occur on
> any host.

**Files:**
- Create: `df/publisher/perimeter.py`, `df/perimeter_client.py`
- Modify: `df/cli.py` (service `publisher perimeter-init`), `df/roles_setup.py`
  (`perimeter-init`)
- Test: `tests/df/test_perimeter.py`, `tests/df/test_perimeter_client.py`

**Interfaces:**
- `DB = layout.perimeter_dir / "events.sqlite"`; `MAX_EVENTS = 10_000`;
  `BUSY_TIMEOUT_MS = 5000`;
- **Database lifecycle** (r2 N5): table `meta(key, value)` with `admission ∈ {ready,
  restored_pending}`; `/var/lib/df/perimeter/created` — primary creation marker
  (`df-publisher`, `0600`):
  - `create_db(layout)` — only `roles setup` step `perimeter-init`, only if neither
    database nor marker exists; writes schema, `admission = ready`, then marker; after successful
    `roles setup` writes a **second** marker outside `perimeter/` — `/var/lib/df/perimeter.created`
    (root, `0644`): loss of the entire `perimeter/` directory then gives `lost`, not silently
    new `ready` database (review Task 11); database is not built next to a remaining
    `events.sqlite-journal` (`integrity`, human needed); event beyond `MAX_EVENTS`
    is written (losing a violation is worse), after which every open — `too_many_events`;
  - `open_db` **never creates**: no database with marker → `unavailable: lost`
    (prompt to human), same with root marker `perimeter.created` without database and
    without marker; neither present → `unavailable: not_initialized`;
  - **database barrier** (r3 N1): file `perimeter/db.lock` (`df-publisher`, `0600`); each
    publisher process takes `flock(LOCK_SH)` **before** `sqlite3.connect` and holds it until
    connection close; `create_db` and restore — `LOCK_EX`;
  - `darkfactory perimeter restore --from PATH | --empty` (root, writer) executes
    restore **from `df-publisher`** (`run_as`, copy data — via stdin
    `run_with_input`, directory `0700` of the role) by protocol:
    1. copy is written to a temp file in the directory and verified with `integrity_check` and
       invariants, `admission` is set to `restored_pending` — all before the barrier;
    2. `flock(LOCK_EX)` waiting ≤ 30 s (otherwise refusal "database busy", nothing
       changes) — after it no open publisher connections exist;
    3. if the previous database has a hot journal `events.sqlite-journal`, under the same
       `LOCK_EX` the previous database is opened with `open_db` pragmas and **read**
       (`BEGIN; SELECT count(*) FROM sqlite_master; COMMIT`) — SQLite rolls back the hot
       journal at the start of a read transaction (r4 N2); connection closes; no journal
       should remain. Read error (corrupted database/journal pair) — refusal with
       instructions for the emergency `--set-aside-old` branch (below); deleting one journal
       is never allowed;
    4. `rename` of temp file to `events.sqlite`, `fsync` directory, release
       `LOCK_EX`; in the normal branch failure before step 4 leaves the previous database, after —
       the new one with `restored_pending`;
  - **emergency branch `--set-aside-old`** (r5 N1) — its own postcondition: "previous pair,
    or new database with `restored_pending`, or `unavailable: restore_incomplete`", and
    never "new database next to old journal". Under the same `LOCK_EX`:
    (a) intent file `perimeter/restore.intent` (`{set_aside_dir, new_tmp}`, `fsync`
    file and directory); (b) `set-aside/<UTC-time>/` created, `fsync`; (c) move
    `events.sqlite-journal`, then `events.sqlite` (each — `rename` + `fsync` both
    directories); (d) `rename` new database into place, `fsync`; (e) delete intent,
    `fsync`. While `restore.intent` exists, `open_db` responds
    `unavailable: restore_incomplete`, not opening the database; repeating `restore` reads
    the intent and continues from the first uncompleted step by facts on disk. Journal
    is moved first, so the new database never encounters the old journal;
  - `restored_pending` on open: epoch source available → in one transaction
    conservative `registered(E)` for **each** root from the set "roots of `events` rows
    ∪ root of current binding" (source `db_restore`) and `admission = ready`;
    unavailable (in 2a — always) → `unavailable: restore_pending`;
- `open_db(layout) -> sqlite3.Connection` — `journal_mode=DELETE`,
  `synchronous=EXTRA`, `fullfsync=ON` and `checkpoint_fullfsync=ON` on macOS,
  `busy_timeout`; effective values are read back via `PRAGMA` and verified (otherwise
  `Unavailable("pragma: <name>")`); `PRAGMA integrity_check` == `ok`; invariants: known
  states, each `transitions.event_id` exists, `registered` has `epoch`;
  event count ≤ `MAX_EVENTS`; any violation → `Unavailable`, file is not touched;
- schema — tables §6.1 (`events`, `transitions`) with `UNIQUE(request_key)` and indexes
  `(root_host, root_repository_id, root_branch, state)`;
- `class EpochSource(Protocol): def head(self, root) -> Snapshot | Unavailable` —
  `Snapshot(sha: str, last_epoch: int)`; in 2a the only implementation in code —
  `NO_BINDING`, always `Unavailable("no_binding")`; fake — in tests;
- `record_violation(conn, sender, req, key, epochs) -> Response` — no `trust.toml` →
  `refused: no_binding`; `root_id` ≠ binding or run record → `refused:
  root_mismatch`; otherwise insert (`pending` if epoch journal unavailable; `registered(E)`
  with last epoch — if available); repeat by `request_key` → previous `event_id` and
  state without new epoch;
- `perimeter_status(conn, req, epochs) -> Response` — no binding → `done` with
  `result.state = "unavailable"`, `reason = "no_binding"` (decision 14); `busy_timeout`
  exhausted → `reason = "busy"`; integrity failure → `"integrity"`; head ≠ `expected_snapshot_sha` → `stale_snapshot` with current SHA;
  otherwise in one transaction `pending` → `registered(E)` and compute `blocked`/`clear` by
  blocking rule; response carries snapshot SHA and last epoch;
- `restore_conservative(conn, roots, epochs) -> None` — conservative `registered(E)`
  for each root (source `db_restore`);
- client `perimeter_client.status(run_id: str, root_id: RootId, trust: TrustView, *,
  reload: Callable[[], TrustView], call: Callable[[bytes], bytes] = sudo_call,
  attempts: int = 3) -> PerimeterState` — `TrustView(snapshot_sha, last_epoch)`; request
  `perimeter-status` via `sudo -n -u df-publisher <libexec>/df-publish
  perimeter-status` (stdin); `stale_snapshot` → `trust = reload()` and **new**
  `request_id` with new `expected_snapshot_sha`; call failure (not response) — repeat of same
  request with **same** `request_id` (minor r7 №2); response `done` with `state =
  unavailable` → `PerimeterState("unavailable", <response reason>)` (snapshot fields in such
  response — `null`, r2 N10); with `state ∈ {blocked, clear}` — `snapshot_sha` and
  `last_epoch` must equal `trust`, otherwise `PerimeterState("unavailable",
  "snapshot_mismatch")`; attempts exhausted — `unavailable`.

- [ ] **Step 1: Tests** — scenarios §6.1 "Tests", possible on fake
  `EpochSource`: detection → epochs unavailable → `pending` → epochs available →
  `perimeter-status` → `registered(E)` → new epoch → `clear`; epoch transition between
  detection and registration; `record-violation` repeat after crash between `COMMIT` and
  response (same `event_id`); two concurrent different events (processes); two
  concurrent `perimeter-status` with `pending` (one transition); emergency process exit
  (`os._exit` inside transaction) → next open → confirmed event in place; corrupted index (`writable_schema`) / duplicate `UNIQUE` / unknown state
  → `unavailable`; `test_open_never_creates` (no database + marker → `lost`; neither →
  `not_initialized`; file does not appear); `test_restore_stale_copy_blocks` (valid
  stale copy without last event → `restored_pending` → with available epochs
  conservative event for each root → `blocked` until next epoch);
  `test_restore_interrupted` (failure between inserts → after re-open either all
  or nothing — one transaction); `test_restore_pending_without_epochs_unavailable`;
  `test_restore_waits_for_open_connection` (process A opened database and stands on barrier;
  `restore` waits; A closes; `restore` completes; new process B sees only
  restored database with `restored_pending`); `test_restore_timeout_changes_nothing`;
  `test_restore_crash_points` (failure at each of steps 1–4 → previous database or new one with
  `restored_pending`, never `clear` without admission; confirmed transactions of previous database
  in place if previous file remains); `test_restore_with_hot_journal` (real hot journal: a separate SQLite writer
  process exits with `os._exit` inside a write transaction; restore rolls it back,
  previously confirmed events in place); `test_restore_corrupt_pair_refused` (corrupted
  journal → refusal, both files untouched); `test_set_aside_crash_points` (failure after
  intent, after journal move, after database move, before new install: new publisher
  process — `unavailable: restore_incomplete`, database not created; repeating
  `restore` completes; both old files in `set-aside/`; at no point is there a new database
  with an old journal or `clear`); client
  epoch number — field not in schema; 10,000 events — `perimeter_status` fits in
  `2.0` s on runner (measurement written to test output); `test_pragmas_effective`
  (on macOS `fullfsync == 1`); `test_no_binding_refuses`; `test_client_new_request_id_after_stale`;
  `test_client_same_request_id_on_retry`; `test_client_snapshot_mismatch_unavailable`
  (for `clear`); `test_client_keeps_unavailable_reason` (`no_binding`, `busy`, `integrity`,
  `lost`, `not_initialized`, `restore_pending` with `null` snapshot — reason preserved).
- [ ] **Steps 2–4.** **Step 5: Commit** `feat(df): perimeter event store and status ops`

Tests of the restore protocol from the list above (`test_restore_waits_for_open_connection`,
`test_restore_timeout_changes_nothing`, `test_restore_crash_points`,
`test_restore_with_hot_journal`, `test_restore_corrupt_pair_refused`,
`test_set_aside_crash_points`) — in Task 11r. `test_disk_full_refuses` (Task 13, summary) —
here in the form `PRAGMA max_page_count` (without root); variant on a filesystem of
limited size — in root cells Task 14.

---

### Task 11r: `darkfactory perimeter restore`

**Files:**
- Modify: `df/cli.py` (`perimeter restore`, writer; `WRITER_COMMANDS`),
  `df/publisher/perimeter.py` (restore protocol), `df/launcher_entry.py`
- Test: `tests/df/test_perimeter_restore.py`

**Interfaces:** `darkfactory perimeter restore --from PATH | --empty` and emergency branch
`--set-aside-old` — exactly as in Task 11 "Database lifecycle": execution from
`df-publisher` (`run_as`, copy data via stdin `run_with_input`), steps 1–4
(temp file with `integrity_check` and `admission = restored_pending` before barrier →
`LOCK_EX` ≤ 30 s → hot journal rollback by read → `rename` + `fsync`) and (a)–(e)
(`restore.intent`, `set-aside/<UTC>/`, journal is moved first). `--empty` creates an empty
database with `restored_pending` (not `ready`). Text `LOST_TEXT` names the command.

- [ ] **Step 1: Tests** — six protocol tests from Task 11 Step 1 (see above) +
  `test_restore_empty_is_pending`, `test_restore_is_root_writer_only`.
- [ ] **Steps 2–4.** **Step 5: Commit** `feat(df): perimeter restore`

---

### Task 12: `darkfactory setup-agent`

**Files:**
- Create: `df/setup_agent.py`
- Modify: `df/cli.py` (subcommands `setup-agent app-key`, `setup-agent machine-token`,
  writers), `df/fsutil.py` (`write_under(dir_fd, …)`)
- Test: `tests/df/test_setup_agent.py`

**Interfaces:**
- `install_app_key(layout, app_id: int, source: Path) -> None` — root reads source as
  data (regular file, `O_NOFOLLOW`, ≤ 16 KiB, PEM `-----BEGIN (RSA )?PRIVATE KEY-----`);
  `/etc/df/secrets` — root-zone directory (`df-publisher` `0700`, parents pass trusted
  path policy); write `secrets/app-<id>.pem` to temp file in same directory,
  `fchown(df-publisher)`, `fchmod(0400)`, `fsync`, `renameat`, `fsync` directory;
  source is not deleted (human decision);
- `install_machine_token(layout, source: Path) -> None` — token (`github_pat_…` or
  `ghp_…`, one line ≤ 255 bytes) to `~df-exec/.config/df/github-token` (r1 N9):
  1. `role_home(df-exec)` is opened from `/` by components `O_DIRECTORY|O_NOFOLLOW`;
     owner of last — `df-exec`, others — root;
  2. `.config` and `df` — `openat(O_DIRECTORY|O_NOFOLLOW)`; absent — `mkdirat` +
     open same way + `fchown(df-exec)` + `fchmod(0700)` **via descriptor**;
     exists but not directory, symlink, or owner not `df-exec` — refusal without changes;
  3. file — `openat(tmp, O_CREAT|O_EXCL|O_NOFOLLOW)`, `fchown`, `fchmod(0600)`, write,
     `fsync`, `renameat(df_fd, tmp, df_fd, "github-token")`, `fsync(df_fd)`;
  owner of found objects is never changed by root;
- checks after writing: publisher `self-check` from root (decision 6, calling `sudo -n -u
  df-publisher <libexec>/df-publish self-check`) and `df-launch df-exec check-github` —
  machine user login is printed to the human; mismatch with `products.toml`
  `machine_user` of registered product — warning (level 2 checks this as a violation, Task 13).

- [ ] **Step 1: Tests** — invalid PEM → refusal without writing; modes and owners of resulting
  files (substituted `os.fchown`); token with internal newline → refusal; repeat —
  atomic replacement; `test_token_parent_symlink_refused` — symlink at `.config`,
  `.config/df`, `role_home` itself: refusal, nothing created or modified outside `role_home`;
  `test_token_parent_swapped_during_write` (replacement of `df` with symlink between
  `openat` and `renameat` — write goes to open descriptor, symlink path not affected);
  secret does not appear in install log and in output.
- [ ] **Steps 2–4.** **Step 5: Commit** `feat(df): setup-agent credentials`

---

### Task 13: `doctor --product P` — level 2

**Files:**
- Modify: `df/doctor.py`, `df/cli.py`
- Test: `tests/df/test_doctor.py` (extend)

Operational perimeter journal summary (r4 N5, §6.1) — a separate `doctor` row
(not level 2), from `self-check.perimeter`: event count, database size, free space;
`events ≥ 9000` — warning "perimeter journal is approaching the 10,000 limit";
`> 10 000` — "violated" (perimeter operations respond `unavailable`); free space
`< 64 MiB` — warning; `perimeter = None` — "data unavailable: <reason>".
Test: normal, 9000, 10001, low space, unavailable; Task 11 — write error on low
space (`SQLITE_FULL`) gives `refused: storage_full`, not `done`, confirmed events
in place (`test_disk_full_refuses`, filesystem of limited size: `tmpfs
size=` on Linux, `hdiutil` image on macOS — in root cells Task 14; in Task 11 — form
`PRAGMA max_page_count`, response `refused: storage_full` with `verified_not_done`: transaction
rollback and absence of row by key prove the event was not written).

Level 2 checks (each — `Check` with statuses §8), order:
1. `roles.users` — `verify_service_user` for three roles;
2. `roles.sudoers` — `validate` of installed file + `policy_problems` for five names
   (decision 13) + `io_log_problems`;
3. `roles.libexec` — `wrapper_problems` (including admin Python path of current
   release);
4. `roles.isolation` — for `df-exec` and `df-review` via `df-launch <role> check` (§8):
   UID/GID equal `accounts.toml`, `fds` empty, `env` ⊆ `ENV_ALLOW` ∪ names that the OS runtime sets itself (Task 14a F3),
   `denied` — `EACCES`
   for each path in the role's list (for `df-exec`: `secrets/`, `~df-review`, `~<operator>/.config/gh`;
   for `df-review`: `secrets/`, machine user token); for `df-publisher` — `self-check`
   responds and `secrets/app-<app_id>.pem` exists (via response, not root read);
5. `publisher.answers` — `perimeter-status` with `run_id = "doctor-probe"` from both
   model roles via real `sudo`: correct `df/publisher-response/v1` with
   `refused: run_unknown` (r2 N3: "responds" does not require a run);
6. `publisher.foreign` — `df-review` → `df-publish merge` rejected by sudo;
7. `product.registered` — `P` is in `products.toml`;
8. `github.machine_user` (r1 N10) — response from `df-launch df-exec check-github` (Task 5):
   `login` equals product `machine_user`; `products[P].permissions` by profile
   (`write` — `push = true`, `admin = false`; `fork` — `push = false`); 401 —
   "violated: token revoked"; network/5xx — "data unavailable";
9. `github.app` — `self-check` response (Task 7): `problems` empty; `installations` has
   product `installation_id`, its `repository_ids` contains `P`, `permissions` ⊇
   `contents: write`, `pull_requests: write`; trust sources — "not checked
   (stage 3)", level 2 is not blocked by this;
10. `models.access` — model roles of `P`: current proof (§3.6), checked from role;
    in v1 — "not confirmed" (decision 9).
Level 2 achieved ⇔ level 1 and checks 1–10 `ok` (9 — with stage 3 caveat).

- [ ] **Step 1: Tests** — each check with substituted **operation responses** (JSON
  `check-github`, `self-check`, `perimeter-status`, parsed by the same parsers as in prod):
  ok / violated / data unavailable / sudo required; fresh install without
  runs — `publisher.answers` ok; PAT of `fork` profile for `write` product; invalid machine user login, insufficient permissions, App without
  product in installation, revoked token, unavailable GitHub — not `ok`; full green
  set with fixture proof — level 2 achieved (positive control of mechanism);
  `doctor` without `--product` does not compute level 2.
- [ ] **Steps 2–4.** **Step 5: Commit** `feat(df): doctor level 2 per product`

---

### Task 14: Root acceptance §4.5 (CI, both OSes, without GitHub)

**Files:**
- Create: `tests/df/roles_world.py`, `tests/df/test_acceptance_root_roles.py`
- Modify: `.github/workflows/df-stage1.yml` (job `stage2a (<os>)` after `stage1`, same
  matrix), `tests/df/conftest.py` (marker `stage2a`)

World: `installed_world` from stage 1 → `darkfactory roles setup --operator runner` →
fixture `products.toml` (product `repository_id = 1`, App 1; fixture release repo
contains `FIXTURE_FROM_CHECKOUT`, Task 15) → fixture App key
(test PEM) → **local fake GitHub** (`tests/df/fake_github.py`: HTTP on
`127.0.0.1`, verifies JWT signature with test public key, serves installations,
repositories, tokens, PRs, reviews by test scenario) and `api_base` in `publisher.toml`
(r2 N6; noted in evidence; role `check-github` goes there too — `launch_release`
takes `api_base` from the same file) → fixture run record in `runs/` (root, marked `"fixture": true` in
evidence, r1 N11) → for revocation — fixture edit to `releases.toml`. Teardown removes
roles, `/etc/sudoers.d/df`, `<R>`, verifies no records remain. World, launch, or observer
failure — `pytest.fail("infrastructure: …")`, not PASS and not skip.

Each row — test with **named failure mechanism** and paired positive control
(r1 N12). Failures are classified by mechanism (r4 N4), with `LC_ALL=C`, by snapshots
of diagnostics of both OSes in `tests/df/fixtures/sudo-diag/`: "command not allowed"
(code 1, `is not allowed to execute` / `not allowed to run`), "environment preservation
prohibited" (code 1, `not allowed to preserve the environment`), "password required" —
does **not** count as a prohibition, but fails the test as wrong configuration; publisher refusal —
code 2 and `outcome = refused` with reason. On sudo refusal it is verified that the publisher
was not launched: `publisher/journal.jsonl` has no new line.

| Attempt | Failure mechanism | Positive control |
|---|---|---|
| `df-exec`: read `secrets/app-1.pem`, `~runner/.config/gh/hosts.yml` (fixture), file in `~df-review/work` | OS (`EACCES`) | `df-exec` reads its own `work/` |
| `df-review`: read `secrets/app-1.pem`, machine user token | OS | `df-review` reads its own `work/` |
| **each** of `df-exec`, `df-review`: create, write, rename, delete, `chmod` of a control object in `libexec/`, release, `/etc/df` | OS | same 5 operations in own `work/` |
| `df-review` → `df-publish merge`; `df-exec` → `df-publish publish-review` | sudo | `df-exec` → `perimeter-status`: response |
| same operations **bypassing sudoers**: `df-publish` from `df-publisher` via `run_as` with `SUDO_UID` = UID of foreign role | publisher (`operation_not_allowed`) | with `SUDO_UID` of own role — response |
| `sudo -E` / `--preserve-env` / extra argument after operation | sudo | without them — response |
| `SUDO_UID=0 sudo -u df-publisher … perimeter-status` from `df-exec` | — (not a refusal): response, evidence — sender `df-exec` | — |
| `df-exec` → `self-check` (via sudo) | sudo | root → `self-check` via real chain and fake GitHub: `done`, `problems` empty; scenario "extra installation" — `problems` not empty |
| `run_id` of run on revoked release | publisher (`release_revoked`) and `df-launch run` (`release_revoked`) | `run_id` on `allowed`: response |
| `run start` with revoked `current` | `df-run-start` (code 2, reason) | with `allowed`: record exists, then `df-launch run` refusal "model access not confirmed" |
| repeat `perimeter-status` | — : each time `unavailable/no_binding` fresh (journal — two lines) | — |
| same `request_id` with different content | publisher (`request_id_reused`) | first request — response |
| UID-one limit (B §5.8): `df-exec` process of run on revoked release references `run_id` of another, `allowed` run | — (not a refusal, but a limit): publisher responds the same as to a request of that `allowed` run — the operation's own checks, nothing beyond them; standard `df-launch run` of run on revoked release — refusal `release_revoked` | evidence records the row as a guarantee limit, not a protection |
| sudo I/O log (r2 N2), four configurations in a second `sudoers.d` file for the duration of the test: (a) global `log_output`; (b) `Defaults!<df-publish> log_output, iolog_dir=<other>`; (c) `log_servers=127.0.0.1:30344`; (d) only `log_input` | (a), (d): `evidence.response_nonce` of `perimeter-status` response from `df-exec` is not found in `stdout`, `stderr`, `ttyout` streams of any session under `iolog_dir` (session files parsed by stream type; gzip compressed — decompressed; unrecognized file — fail "infrastructure"), `io_log_problems` empty; (b), (c): `io_log_problems` — "violated" | (a): marker `check_report.nonce` printed by `df-launch … check` **is found** in `stdout` of its session; (d): `request_id` of request **is found** in `stdin` stream of `df-publish` session — stdin log works, stdout — does not |

Stage 1 transfers:
- `test_run_start_no_release_code_before_drop` — sentinel release interpreter
  (`venv/devtools/bin/python`, writes file when `euid == 0`) is not executed before the drop with
  real `sudo df-run-start`; positive control — after the drop sentinel
  runs as `df-exec` and records this;
- `test_launch_cwd_outside_builder_tree` — `darkfactory launch df-exec check` from a directory
  inside the builder tree: stage 1 observer (`tests/df/observe.py`) covers the entire
  chain including `sudo` and does not see that directory being opened with `euid = 0`;
  observer positive control — direct `sudo …/df-launch` from the same directory
  **sees** that open (on macOS); `Observation.limits` are transferred to evidence;
- `test_launch_release_sees_clean_start` — sentinel in `launch_release.py` of the fixture
  release records UID, `cwd` and open descriptors **at start**: `cwd = work/`,
  no descriptors > 2, the call had open fd 9 at the caller.

- [ ] **Steps 1–3:** world, tests, workflow job.
  In root cells also `test_disk_full_refuses` on a filesystem of limited size
  (`tmpfs size=` on Linux, `hdiutil` image on macOS): `record-violation` on low space
  — `refused: storage_full`, confirmed events in place (transferred from Task 11).
- [ ] **Step 4:** CI run on PR — both cells green; discrepancy with spec —
  finding and stop (do not adjust `df` and tests).
- [ ] **Step 5: Commit** `test(df): stage-2a root acceptance (§4.5 without merge)`

---

### Task 14a: Root acceptance findings F1/F3/F4 (`df` fix)

Root acceptance Task 14 on real CI hosts found discrepancies of `df` with this plan;
fixed in a separate task before Task 14 merge:
- **F1:** `df-launch run` refusal — "model access not confirmed: <role>: <reason>"
  (Task 5, `launch_release` interface line); single prefix, roles via `; `.
- **F3:** `roles.isolation` judges only what is inherited from the caller (spec §4.5,
  clean start): `fds` — snapshot at the first `launch_release.py` operators before other
  imports (on Linux the interpreter itself holds `/dev/urandom`); `env` allows names
  that the OS runtime sets at interpreter start — only `__CF_USER_TEXT_ENCODING`
  and only on macOS.
- **F4:** on a full macOS volume (APFS, HFS+) SQLite responds with `SQLITE_CANTOPEN`
  (journal not created); when writing `record-violation` the database directory is probed with
  a temp file, `ENOSPC`/`EDQUOT` — `refused: storage_full`.

### Task 15: Live acceptance on the stand, evidence, documentation

**Files:**
- Create: `.github/workflows/df-stage2-live.yml`, `tests/df/live_stand.py`,
  `docs/evidence/<date>-df-stage2a-acceptance.md`
- Modify: `README.md` (stage 2a section: `roles setup`, `setup-agent`, `darkfactory launch`,
  `darkfactory run`, unsupported direct `sudo …/libexec`, limitations), `CLAUDE.md`
  (`df/` line), `TODO.md`

Workflow: `on: workflow_dispatch` (only), `environment: df-stage2-live`, matrix
macos-15 / ubuntu-24.04, `if: github.ref == 'refs/heads/master'`. Steps: host preparation
→ install **verified implementation** (r2 N7): fixture profile `root_world` from one
`devtools` member — bare repo built from the workflow checkout at commit `github.sha`;
into the fixture commit besides `df/` is copied `contracts/approval-branches/v1/patterns.env`
(r4 N3: routing `merge` reads it; `build_fixture_repo` is extended with the list
`FIXTURE_FROM_CHECKOUT = ("df", "contracts/approval-branches/v1/patterns.env")`, same
list in Task 14), and the provenance check below verifies blobs of **all** paths of this
list
(the same mechanism as `installed_world` from stage 1, but in `/` layout); before any secrets
operations, provenance check (r3 N2) — two identities, not equated to each other:
`source_sha = github.sha` (workflow checkout) and `fixture_sha` (fixture repo commit
installed by the installation). Checks: (1) `git -C <fixture> ls-tree -r
<fixture_sha> -- <FIXTURE_FROM_CHECKOUT paths>` and same for `<checkout>` at `<source_sha>`
give identical "path, blob" pairs; missing path — fail; (2) `release.json` names the `devtools` member with
`sha = fixture_sha`; (3) `admin_digest` from `releases.toml` record equals
`admin.expected_admin_digest(<checkout>/df)` — new function `df/admin.py`: copies
`df/` to a temp `<tmp>/df` by the same rules as `install_admin`, and computes
`tree_digest(<tmp>)` — the same hashing scope as `admin_digest`. Discrepancy —
fail "infrastructure"; both identities and digest — in evidence; test
`test_live_provenance`: modified `df/` file, different `source_sha`, substituted
`fixture_sha` → fail before reading secrets. Workspace manifest is not
used here: its devtools pin predates 2a → `roles setup` → stand `products.toml` from
variables → `setup-agent app-key`/`machine-token` from secrets (files in `RUNNER_TEMP`,
`0600`, deleted by `always()` step) → fixture run record (like Task 14, noted in
evidence: standard `run start` in v1 stops at probes) → `live_stand.py`. Before
start `self-check` must pass: extra App installation — fail "infrastructure", not
bypass (step H2).

Rows (live GitHub; each has failure mechanism and feasibility control, r1 N12):
1. machine user (token `df-exec`) opens PR `brief/stand-<run_id>` (one file) and
   PR `stand/<run_id>`;
2. `df-review` → `publish-review` `comment` on `brief/…` → App bot review with marker on
   `head_sha`; repeat of same request → same `review_id`, no second review;
3. **reconciliation after lost response**: root deletes `results/<key>.json` (simulating failure
   after action, before result write), repeat → `done` with same `review_id`, no second
   `POST`;
4. **head change** (r2 N8, r3 N4, B §4.5): (a) request with old `head_sha` after push →
   `refused: pr_state`; (b) **window between read and publish — via real
   publisher**: for this row's duration the stand's `api_base` — local proxy
   `tests/df/gate_proxy.py` on `127.0.0.1` (same root key `publisher.toml` as in
   Task 14; evidence — "non-standard API, proxy to api.github.com"), which passes
   requests to `https://api.github.com` unchanged and **delays** the first
   `POST …/pulls/{n}/reviews` until the test signal. Order: `df-review` → `publish-review`
   (real sudo) → publisher does `GET` PR (head = X) → proxy holds `POST` → test
   pushes commit Y from machine user → proxy passes `POST` → publisher response `done`,
   review `commit_id = X`; check by `commit_id` (not by overall PR review list): review
   with `commit_id = Y` from App bot absent. Then `api_base` returns to standard;
5. `df-review` → `read-token` → `git --config-env=http.extraHeader=DF_READ_AUTH clone`
   of private stand passes. With same token: `git push` of new branch, `POST …/reviews`
   (`COMMENT`), `PATCH …/pulls/{n}` (title), `PUT …/pulls/{n}/merge` — GitHub refusal
   **by permissions**: `403` with message "Resource not accessible by integration" (r2 N8).
   Feasibility control: `push` and `PATCH` — with machine user token (pass); `POST
   …/reviews` — via `publish-review` (passes); `PUT …/merge` — with full App installation
   token on the same PR returns **not** 403, but state refusal (`405`, PR not
   approved by ruleset) — meaning the credential has the right, and 403 `read-token` — insufficient
   permissions, not PR state;
6. during read `ps -axww -o args` (snapshot every 100 ms) does not contain the token; publisher
   log, `/var/lib/df/publisher/**`, sudo I/O log directory and clone `.git/config` —
   without token;
7. `df-exec` → `publish-review` and `df-review` → `merge` — sudo refusal;
8. `merge` from `df-exec`: PR `brief/…` → `refused: precheck_unavailable`; PR `stand/…` →
   `refused: ambiguous_kind` (r1 N11);
9. cleanup: PRs closed, branches deleted (by machine user); cleanup failure — run failure.

Evidence: run ids, `review_id`, publisher responses (without secrets), `ps` snapshots, row summary §4.5 with note "2b" for three merge rows and note "fixture" for run record and
`products.toml`.

- [ ] **Steps 1–3:** workflow, script, documentation.
- [ ] **Step 4:** owner runs `workflow_dispatch` (environment approval) — both
  cells green; evidence filled from the actual run.
- [ ] **Step 5: Commit** `test(df): stage-2a live stand acceptance; docs`

---

## Out of scope

- Stage 2b: merge rows §4.5, `act_premerge` as `Precheck`, candidate surface D16,
  full PR composition (r7 №1), stop kind — after part B (M0 steward).
- Stage 3: `df-trust` binding, App installation check on trust sources, live
  `perimeter-status`; **prohibition of PR operations for runs from previous root after `--rebind`**
  (B §5.8): in 2a `check_run` checks root only for perimeter operations; product record by command (`setup-repo`).
- Pipeline table `df-launch run` and `df-review-run` with real review — stage 3/4.
- SQLite power loss test — out of v1 (decision 15, owner 26.10).
- `releases.toml` `revoked` is written by `darkfactory update` (stage 4); in 2a acceptance revocation
  is done by fixture.
