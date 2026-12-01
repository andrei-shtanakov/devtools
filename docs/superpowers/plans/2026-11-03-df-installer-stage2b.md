# `df` Installer (`darkfactory` command), stage 2b — publisher merge: implementation plan (devtools)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development
> (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** the publisher `merge` operation actually merges a **stop** kind PR. The pre-check is performed by a separate OS role `df-precheck` without the App key, using `governance/act_*` code from the administrative tree. The publisher enforces its own limits. It publishes an attestation, merges using the server `sha`, and recovers after failure via durable phases. Acceptance — three merge rows from §4.5 live on the stand (stop route) and `df-precheck` isolation rows in root CI.

**Architecture:** the publisher (`df-publisher`, App key) remains on stdlib (§4.1). For pre-check, it issues a narrowed read token for one product and calls `sudo -n -u df-precheck /opt/df/libexec/df-precheck` with the exact command. The request with the token goes to stdin, and the bound verdict comes back in stdout. `df-precheck` runs the administrative tree `/opt/df/admin/<id>`: `df/`, closure modules `governance/`, `contracts/` and `site/`. `site/` contains only pure Python (steward at a commit, pyyaml from sdist), all verified against `uv.lock` and covered by `admin_digest`. The delivery history reader uses a temporary git snapshot through its own adapter. Neither process runs code that `df-build` had write access to.

**Tech Stack:** Python ≥ 3.12. Only stdlib in `df/`. In `governance/act_*` — steward `68f46a9` and pyyaml 6.0.3 in pure Python. System `sudo` (classic 1.9), `git`, `openssl`. Tests: pytest, ruff, pyrefly.

**Spec:** `docs/superpowers/specs/2026-10-13-df-installer-design.md` **rev 10** (this PR:
§2.5, §3.9, §4.1, §4.5, §5.4, §5.5, §10) and spec A (rev 16 per `depends_on` of spec B; current file — rev 18, read the current one). Stage 2b — §2.5, row 2b;
§4.5, three merge rows and `df-precheck` rows; §5.4, `merge` execution for stop; §5.6 in the `merge` part; §10, row 2b. The plan supersedes the spec, not replaces it.

## Decisions (03.11)

1. **Pre-check — a separate OS role `df-precheck`** (variant B, owner decision 03.11).
   The App key holder does not load third-party packages. Four requirements (Codex, accepted by owner 03.11):
   1. `df-precheck` does not read the App key, memory or private files of the publisher (`/etc/df/secrets`, `/var/lib/df/publisher`, `/var/lib/df/perimeter`). It inherits no extra file descriptors and receives no write tokens.
   2. The checker is launched only by the fixed command `/opt/df/libexec/df-precheck` with no arguments.
   3. The verdict is bound to the request (`nonce`, `request_digest`, `repository_id`, `pr`, `head_sha`, `kind`). A timeout, non-zero exit code, output exceeding the limit, parse error, or mismatch of any field results in a refusal.
   4. The publisher itself verifies the product, sender, operation, `run_id`, `head_sha`, branch, kind, and the full PR file list with statuses. It merges exactly this PR with `sha = head_sha`.

   **Boundary** (spec §5.4): isolation protects the publisher's secrets, but not the correctness of the verdict if the pre-check is compromised.
2. **In 2b only the stop kind is executed. Candidate and finalize move to stage 3** (r1 N3,
   N5, N7, N13; **accepted by owner 03.11** — narrows row 2b in table §2.5).
   Basis verified in code:
   - candidate pre-check (`act_premerge._trust` → `act_trust.load_trust`) requires
     the binding `/etc/df/trust.toml` and a non-empty credentials self-report;
   - the delivery decision for finalize (`act_node._delivery_outcome`) requires the same
     `trust`;
   - the only production `EpochSource` in the publisher is `NO_BINDING` (`perimeter.py:236`).

   The binding, epoch source, credentials context of the derived token, the `bundle_dir`/DAG source for D16, the App merger identity, and the `review_id` from the final delivery decision are designed together in the stage 3 plan. There the common D16 surface function over the full PR file list is also defined. In 2b the publisher responds to candidate and finalize with `refused: kind_unavailable_until_stage3: <kind>`, to brief with `refused: brief_precheck_unavailable` (part C), and calls nobody. The role, protocol, administrative tree, merge phases and verification are built in 2b and run live on stop. Stage 3 reuses the OS isolation, fixed launch, transport, phases and verification, but **extends the protocol**: root context, credentials adaptation and journal, perimeter violations. This is a new version of schemas `df/precheck-request/v2` and `df/precheck-verdict/v2`, not an edit of v1 (r2, decision 2 assessment). Candidate and finalize acceptance is written into row 3 of spec §10 (r2 N9).
3. **Composition of the administrative tree** (r1, decision 3 assessment). `/opt/df/admin/<id>/`:
   - `df/`, as before;
   - `governance/` — modules of the **AST closure** of `governance/act_precheck.py`, including
     conditional and deferred imports. Constant `df/admin_tree.py:GOVERNANCE_MODULES`, test
     verifies it against the closure. To keep the closure narrow, the first-parent per-line
     parser is extracted from `governance/ops.py` into new `governance/act_git_rows.py` (Task 2),
     and `ops.py` imports it from there;
   - `contracts/` — exactly the files these modules read relative to `__file__`.
     The `CONTRACT_FILES` list is verified by the test;
   - `site/yaml/` — the `lib/yaml` directory from the **sdist** of PyYAML 6.0.3. There is no
     `none-any` wheel in `uv.lock` (measured r1, `uv.lock:481–484`, sha256
     `d76623373421df22fb4cf8817020cbb7ef15c725b9d5e45f17e189bfc384190f`). The archive is
     verified by sha256 before unpacking. During extraction there are no symlinks, absolute paths
     or `..`, and no build;
   - `site/steward/` — `src/steward` of commit
     `68f46a9b2e5cfe9ecd1f09524e986c3f687f4155`. Root does `git init` and
     `git fetch <url from uv.lock> <sha>` in `admin-home`, verifies `FETCH_HEAD` against
     the pin, and extracts the tree via `git archive`.

   Tree verification rejects `*.so`, `*.dylib`, `*.pyd`, `*.pth`, symlinks, and bytecode.
   `admin_digest` covers everything. The command entry (root, readers) and the publisher do not
   import `site/`: `site` is added only by the `precheck serve` subcommand, after the UID check.
   It is added **at the end** of `sys.path`, after `admin/<id>` and stdlib paths.
4. **The checker entry — the existing command entry.** The `df-precheck` wrapper runs
   `<administrative Python> -I -B -S /opt/df/bin/darkfactory-entry.py precheck serve`.
   The entry verifies `admin/<id>` against `admin_digest` before importing. The entry contract does not change.
5. **Role and sudoers rule** (r1 N10, N11). `df-precheck` is in
   `platform.SERVICE_USERS` and `roles.ROLE_USERS`: nologin, home directory `0700`, no administrative
   groups or secrets, no own rules (`_NO_RULES`). Rule and its Defaults:
   ```
   Defaults!/opt/df/libexec/df-precheck command_timeout=180, !log_input, !log_output, !log_stdin, !log_stdout, !log_stderr, !log_ttyin, !log_ttyout
   df-publisher ALL=(df-precheck) NOPASSWD: NOSETENV: /opt/df/libexec/df-precheck ""
   ```
   - **Lifecycle supervision** (r2 N6). The publisher never sends signals to the sudo process and
     its descendants: SIGKILL from the publisher UID does not reach the command of another UID.
     The client launches the command with new `platform.run_supervised(argv, data, *, limit,
     wait)`. It writes the request, reads stdout up to `limit` (64 KiB), reads and discards
     everything beyond the limit (the `oversize` flag) and waits for exit up to `wait`. Three safeguards:
     1. internal deadline `act_precheck.DEADLINE = 150.0` s: the checker itself interrupts
        git child processes (its own processes, its own UID), removes the snapshot in `finally`
        and responds `unset: deadline`;
     2. `command_timeout=180` in sudo (root) — configured (captured by `sudo -l`), but no
        line proves that it fires; it does **not** terminate a **stopped** command: when the
        command is stopped, sudo suspends itself (CI run
        41673160363, both OS), and git children in their own session too (owner
        variant (c) of 03.11, Task 10);
     3. `PRECHECK_WAIT = 200.0` in the client — only to stop waiting. Response
        `refused: precheck_failed: timeout`; this is the publisher's guarantee.

     Client classification: exit by signal or sudo exit code after `command_timeout`
     (time ≥ 175 s) — `timeout`; `oversize` — with any exit code; otherwise non-zero exit —
     `exit`. Remaining **processes** of the role older than `REAP_AFTER = PRECHECK_WAIT + 30` s
     are killed by the next `precheck serve` before loading the program (`df/precheck_reap.py`;
     not itself and not its ancestors; failure — message to stderr, not a refusal), after which
     remaining snapshots are removed by the program's own cleanup under `home/precheck.lock`;
     `doctor` shows such processes (`roles.precheck`). The root row verifies cleanup by the next
     call, not instant;
   - input and output logging is disabled. The token goes to stdin, and `log_input`
     and `log_stdin` would otherwise record it. `sudoers.LOG_KEYS` is extended with entry keys,
     and `doctor` checks the **effective** values for this command via `sudo -l -U
     df-publisher` (parsing as in 2a). An unverifiable setting — "broken".
6. **Stop kind — contract template** (owner decision 03.11):
   `APPROVAL_STOP_TEMPLATE=stop/{ws_id}-{node}-g{generation}`. The branch is parsed **with
   known `ws_id`**, which comes from the stop file path:
   `parse_stop_branch(ref, ws_id) -> tuple[str, int] | None`. The producer
   (`act_node._stop_pr`), checker, and publisher all use the same rule.
7. **Merge method — `squash`**, publisher constant.
8. **Operation `merge` phases** (r1 N1, N2, N16; r2 N1–N4). Unified contract with R23:
   - **State start — normal intent** (`ctx.record_intent`, existing file
     `intents/<key>.json`), recorded before the first phase: `{request_key, head_sha, kind,
     facts}`. `facts` holds verified PR facts: `head_repo_id`, `head_ref`, `base_ref`,
     `base_tip`, `changes_digest`. From this point `has_state` is true, and R23 converts
     any subsequent refusal without `verified_not_done` into `unknown: state_exists`.
     `has_state` additionally sees phase and ownership files. An unreadable or corrupted
     file also counts as state;
   - **phases** — files `<intent>.<name>`, each written once (`store.phase`,
     `fsync` of file and directory):
     - `attest` — before the attestation `POST`. The payload contains pre-check metadata;
     - `attested` — `{review_id}` after the response, confirmed by reading;
     - `armed` — `{read_at}` after the final read. Written under PR ownership
       (below), read is performed after writing the ownership, `PUT` goes only after `armed`;
     - `put_answer` — `{status}` for a **deterministic** HTTP response to `PUT`
       (200/405/409/422). On timeout, transport error, or 5xx the phase is not written.
       **`PUT` in the operation is sent at most once** (r4 N1): only for the single attempt
       does a deterministic negative response prove that this attempt will not merge;
   - **PR ownership** (r2 N1) — a durable file
     `/var/lib/df/publisher/owners/<repository_id>-<pr>.json` with `request_key`, created
     with `O_EXCL` + `fsync` before the final read. It survives the process and is released
     only along with the final result (`done` or verified `refused`) of that request.
     A request with a different key while another owns the PR gets `refused: pr_busy` before
     any of its own phases. No new state is created, so the refusal is truthful. **Late loss**
     (r5 N1): two requests passed the early check simultaneously, both reached `attested`, and
     the other got ownership. The loser gets `refused: pr_busy` with
     `verified_not_done=True`: no `armed`, no `PUT` sent. The result is saved, the other
     ownership is not touched. **Ownership completion is part of the crash protocol**
     (r3 N2): (a) replay of the final `merge` result in the `main` frame idempotently releases
     ownership if the ownership file names this request's key; (b) acquisition when the file
     exists reads its `request_key`, and if that request has a saved final result, releases the
     stale ownership and takes new one under a `owners/` directory lock. Ownership of a request
     without a final result (including `unknown`) is not released by anyone;
   - **guarantee prerequisite** (r3 N3; owner formulation 03.11): for served repositories the App performs merges **only through one publisher** with its durable journal; other scripts, CI, and independent publisher instances of the App are not used for merging (owner decision 03.11). Merging by the same App bypassing the publisher — **outside the guarantee**: such a merge with the same head in the ownership window may be credited to the request. A merge by another actor (not the App bot) always gives `unknown`. Spec §5.6 formulates this as a limitation, not a promise of recognition. **Operator procedure on `unknown`** is documented in spec §5.4 and README (Task 8): retry the same request, prohibit manual merge by the same App, continue with a new PR, ownership files are not deleted; `doctor` lists ownerships without a final result;
   - **final read** (r2 N4) before `armed`: PR open, `head.sha == head_sha`,
     `head.repo.id`, `head.ref` and `base.ref` equal `facts`. Base changed (`base.ref`) —
     `refused: base_changed` with `verified_not_done=True`. Base tip moved
     (`base_tip`) — recalculate `changes` (compare new tip with head) and repeat
     pre-check. Refusal — `refused` with `verified_not_done=True`, no `PUT`; new
     metadata is written as phase `rechecked.<n>` (`n` = 1, 2, … for sequential shifts;
     each with its own `base_tip`, `changes_digest`, request digest and metadata).
     The decisive check is the last `rechecked.<n>`, otherwise `attest`. The non-atomicity
     between `armed` and `PUT` remains, as does the agreed non-atomicity between pre-check
     and delivery (§5.4);
   - **result** — as in 2a (`store.result`), then ownership is released.

   **Recovery goes first** (N1): if intent exists, after identity and authorization checks
   (product, `run_id`, self-check, token) the publisher checks the phase prefix and does
   nothing new except the allowed continuation:

   | Prefix | Verification | Outcome |
   |---|---|---|
   | intent | PR open, facts equal → continue from pre-check; otherwise | verified `refused` (no external action) |
   | `attest` | full review scan: exactly one own attestation → record `attested`, continue; none | `unknown: attestation_not_confirmed` (no new `POST`; client — new `request_id`) |
   | `attest` | more than one | `unknown: duplicate_attestations` |
   | `attested` | PR open, facts equal → final read and `armed` | otherwise `refused: head_changed`/`base_changed` verified |
   | `rechecked.<n>` | as `attested`, decisive check — the last one | — |
   | `armed` without `put_answer` | PR merged by App bot with `head_sha` | `done` |
   | `armed` without `put_answer` | merged otherwise | `unknown: merge_not_confirmed` |
   | `armed` without `put_answer` | open (any head) or read failure | `unknown: merge_not_confirmed` (r4 N1). No repeated `PUT`: a negative observation does not prove that the lost `PUT` will not execute, since the head may return to `head_sha`. Ownership remains; continuation after PR is closed by the producer — with a new PR |
   | `put_answer` 409 | — | `refused: head_changed` verified |
   | `put_answer` 405/422, PR open | — | `refused: not_mergeable` verified |
   | `put_answer` 200, PR merged by App bot with `head_sha` | — | `done` |
   | `put_answer` 405/422, PR merged otherwise | — | `unknown: merge_not_confirmed` |

   A refusal with `verified_not_done=True` passes through `merge()` to `main._run_handler`
   (currently `merge.py:300–301` loses the flag). Refusal before intent — normal `refused`.
9. **Attestation** (§5.4): App review `APPROVE` on `commit_id = head_sha` with the marker
   `<!-- df-publisher:v1 attestation=stop request_key=<key> head_sha=<sha> -->`. The body is
   formed by the publisher; no untrusted text.
10. **Delivery history at the checker** (r1 N6; r2 N5, N7, N8). History reading is extracted
    from `act_status` into new module `governance/act_history.py`: `load_history`,
    `_event`, `_request_event`, `pr_for_merge`, `_pr_head`, protocol `HistoryScope`
    (`ws_id`, `repo_slug`, `target_dir`). Its dependencies — only `act_envelope`,
    `act_request`, `act_time`, `act_git_rows` (AST measurement r2). `act_status` re-exports
    the former names, `RunState` satisfies `HistoryScope`. Adapter
    `governance/act_history_snapshot.py:SnapshotHistory` implements exactly the `Ops` methods
    called by `act_history`. Others give `AttributeError` (deny-by-default):
    - git methods over a temporary bare repo in the role HOME: `first_parent_changes`,
      `show_file`, `show_file_bytes`, `rev_parse`, `fetch_branch`. Fetch goes without
      `--filter`. Authorization — git process environment variables `GIT_CONFIG_COUNT=1`,
      `GIT_CONFIG_KEY_0=http.extraHeader`,
      `GIT_CONFIG_VALUE_0=Authorization: Basic base64("x-access-token:<token>")`.
      This is the documented GitHub form for git over HTTPS with an installation token (r2 N7);
      Bearer remains only in REST. The token is not in argv or config files. Squash head
      loading — `refs/pull/<N>/head`;
    - forge methods via `TokenTransport` over REST:
      `prs_containing_commit(slug, sha)` → `GET /repos/{slug}/commits/{sha}/pulls`,
      normalized to `{"number", "state": "MERGED"|…, "mergeCommit"}`;
      `pr_facts(slug, pr)` → `GET /repos/{slug}/pulls/{pr}` → `{"headRefOid"}`.
    - `git_base` — new key in `publisher.toml` (default `https://github.com`), r2 N8.
11. **Change statuses — part of PR facts** (r1 N8). The publisher passes `changes`:
    list `[status, path, previous_filename|None]` from compare. Stop requires exactly one
    `added` record on the path `stop_path(...)`, rename is rejected. The same form is verified
    by the publisher itself on routing (requirement 4), and by the checker — again.
12. **`merge` evidence** (r1 N14, r3 N5): `kind`; `precheck` — **decisive** check
    (`version`, `admin_digest`, `revoke`: `ok|<error>`, `base_tip`, `request_digest`), and on
    retries — also `precheck_initial` (from `attest`); `attestation_review_id`; `merge_commit`;
    `trust_root` — `{"unavailable": "no_binding"}` in 2b, in the form of §5.5. Each check's
    metadata is recorded in its phase (`attest`, `rechecked.<n>`) and on recovery is taken
    from there, not recomputed.
13. **Live 2b acceptance — stop route** (owner decision 03.11; r1 N9, N15). Seeding —
    with a technical PR. The machine user opens a PR with a `review/v1` manifest for
    `ws = stand-<tag>`, node `n1`, and merges it via API (squash). The connection merge commit ↔
    PR ↔ head is real, `load_history` sees a `DeliveredRequest` of generation 1. Seeding is not
    a candidate acceptance and does not simulate a human act. This is recorded in evidence.
    `gate_proxy` receives modes "hold `PUT`" and "execute `PUT` above, drop response below".
14. **Stand is set up fresh** (TODO `df-stage2a-stand-secrets-revoke`). Same repo, App, and
    environment as in 2a. Machine user `betta-tester` gets a new classic PAT (R15-2). No ruleset
    (R15-1): attestation is proven by the review fact, server enforcement by ruleset in 2b does
    not prove it. Human steps — H5–H8.
15. **Part B tails for the App mode `merge-pr.sh`** (p. 9a/9c/9d) — Task 9:
    - 9c: key path without symlinks, neither the file itself nor the directories after `apps/`;
    - 9d: installation token is revoked via `trap` immediately after issuance, on any exit;
      the original exit code is preserved;
    - 9a: ruling in TODO.

## Global Constraints

- Package `df/` — stdlib only, including `df/publisher/precheck.py` (check
  `tests/df/test_launcher_entry.py:340`).
- `governance/act_precheck.py` and its closure: `governance/act_*`, `governance/facts`,
  `governance/ssot_env`, `governance/approval_branches`, `steward`, `yaml`, stdlib. Neither `df`,
  nor `governance/ops`, `runner`, nor `governance/act_status` should be in the closure (r2 N5).
  The closure is computed from the real entry point, including conditional and deferred imports,
  without exceptions in the analyzer.
- `_cowork_output/` is not read. Conversation in Russian, code in English.
- Tests do not touch `~/.claude`, `~/.codex`, `~/.config/gh`, or real credentials.
  Network — local fakes only.
- Tests in the foreground:
  `perl -e 'alarm 590; exec @ARGV' -- uv run --group governance pytest <path> -q -p no:cacheprovider`.
- All plan files except `governance/ops.py` are authority-root (`df/`, `tests/df/`,
  prefix `governance/act_`, `contracts/approval-branches/`, `merge-pr.sh`,
  `approval_branches.sh`, `.github/`). The stage PR is merged by the **owner**.
- Limits: request ≤ 64 KiB, verdict ≤ 64 KiB (parameter `limit` for `run_with_input`,
  `run_supervised`); `DEADLINE = 150.0`, `command_timeout=180`, `PRECHECK_WAIT = 200.0`,
  `PUT` is retried only per decision 8 table;
  `COMPARE_FILE_CAP = 300`.
- Publisher response — schema `df/publisher-response/v1` without new top-level keys.

## Review Focus

1. **Checker hung itself or along with a git child.** Expected: a running checker is terminated
   by safeguard 1 (`DEADLINE`); safeguard 2 (`command_timeout`) is configured, but does not
   terminate a stopped command and git children in its own session (decision 5, variant (c)).
   The publisher responds with a refusal within `PRECHECK_WAIT` (safeguard 3); remaining role
   processes are cleaned up by the next pre-check; the snapshot is removed immediately or by
   the next call. Test — Task 10, root, both OS.
2. **Head changed between verdict and merge.** Expected: `armed` is not written or `PUT` gets 409;
   outcome `refused: head_changed`; retry — same outcome without a second `PUT`.
   Test — Task 8, `test_head_change_after_precheck`.
3. **`PUT` response lost; PR merged or not.** Expected: merged by bot — `done`;
   open — `unknown`, ownership remains, no second `PUT`; merged by human — `unknown`.
   No final refusal by timer or negative observation. Test — Task 8.
4. **`POST` attestation response lost.** Expected: recovery finds exactly one own attestation and
   continues. Not found — `unknown`, no second `POST`. Test — Task 8,
   `test_lost_attestation_post_*`.
5. **Stop for a stale generation, modification of an already delivered stop file,
   path/branch/content mismatch.** Expected: refusal before attestation. Test — Task 4.

---

## Files

| File | Role | Task |
|---|---|---|
| `contracts/approval-branches/v1/patterns.env`, `approval_branches.{py,sh}`, `governance/act_node.py` | stop template | 1 |
| `governance/act_git_rows.py` (new), `governance/ops.py`, `governance/act_forge_http.py` (new) | first-parent parser, HTTPS transport with token | 2 |
| `governance/act_history_snapshot.py` (new), `governance/act_status.py` | history adapter, `HistoryScope` | 3 |
| `governance/act_precheck.py` (new) | checker program (stop) | 4 |
| `df/admin_tree.py` (new), `df/admin.py` | administrative tree | 5 |
| `df/platform.py`, `df/roles*.py`, `df/sudoers.py`, `df/libexec.py`, `df/cli.py`, `df/doctor.py` | role, rule, wrapper, `precheck serve` | 6 |
| `df/platform.py` (`limit`), `df/publisher/precheck.py` (new) | publisher client | 7 |
| `df/publisher/{merge,ops,store,main}.py` | stop route, phases, attestation, `PUT`, verification, evidence | 8 |
| `merge-pr.sh`, `governance/act_app_token.py` | 9c/9d | 9 |
| `tests/df/test_acceptance_root_roles.py`, `tests/df/roles_world.py`, `.github/workflows/df-stage1.yml` | root rows | 10 |
| `tests/df/gate_proxy.py`, `tests/df/live_stand.py`, `.github/workflows/df-stage2-live.yml` | live rows | 11 |
| evidence, `TODO.md` | accounting | 12 |

---

### Task 1: stop branch template in the contract

**Files:** `contracts/approval-branches/v1/patterns.env` (after line 42),
`governance/approval_branches.py`, `approval_branches.sh`, `governance/act_node.py:1062-1071`,
`df/publisher/merge.py:141-185`; tests `tests/test_approval_branches.py`, test `_stop_pr`,
`tests/df/test_publisher_merge.py`, `tests/test_harness_trust.py`.

**Interfaces:**
- Produces: `approval_branches.stop_branch(ws_id: str, node: str, generation: int) -> str`;
  `approval_branches.parse_stop_branch(ref: str, ws_id: str) -> tuple[str, int] | None`;
  `df/publisher/merge.py`: `_STOP_KEY = "APPROVAL_STOP_TEMPLATE"`, kind `stop` in
  `branch_kinds`; `route(head_ref, changes, patterns) -> Kind | Refused`, where
  `changes: Sequence[Change]`, `Change = tuple[str, str, str | None]`.

- [ ] **Step 1: Tests:** `test_stop_branch_renders_template`
  (`stop_branch("ws1","design",3) == "stop/ws1-design-g3"`);
  `test_parse_stop_branch_with_dashed_ws_and_node` (`ws_id="a-b"`, `node="c-d"`);
  `test_parse_stop_branch_rejects_other_ws`; `test_act_node_stop_pr_uses_contract`;
  `test_shell_reader_reads_stop_template`; `test_stop_routes_on_one_added_file`;
  `test_stop_modified_or_renamed_file_ambiguous`; `test_stop_branch_path_mismatch_ambiguous`;
  `test_stop_glob_equals_the_contract`.
- [ ] **Step 2:** FAIL. **Step 3:** implement. In `route` stop — exactly one record
  `("added", path, None)` under `STOP_PATH`, and `node`/`generation` from the path match the
  branch parse with `ws_id` from the path. Otherwise `ambiguous_kind`.
- [ ] **Step 4:** PASS. **Step 5:** commit `feat(approval-branches): stop branch template`.

### Task 2: `act_git_rows` and `TokenTransport`

**Files:** create `governance/act_git_rows.py`, `governance/act_forge_http.py`; modify
`governance/ops.py` (import from `act_git_rows`); tests `tests/test_act_git_rows.py`,
`tests/test_act_forge_http.py`.

**Interfaces:**
- Produces: `act_git_rows.FIRST_PARENT_LOG`, `act_git_rows.parse_first_parent(stdout) ->
  FirstParentRows`, `FirstParentRows`. `ops._FIRST_PARENT_LOG`/`_parse_first_parent`
  remain as aliases. `act_forge_http.TokenTransport(token, *, api_base,
  opener=None, timeout=60.0)` with method `send(request) -> Response` (protocol
  `steward.approvalfacts.v3.transport.Transport`) and `get_json(path) -> tuple[int, object]`
  for REST methods of the adapter. Opener — `build_opener(ProxyHandler({}), _NoRedirect)`, body
  up to `act_anon.MAX_BODY + 1`, `Authorization: Bearer`. Only GET and GraphQL-query,
  full page pagination via `Link`.
- [ ] **Step 1: Tests:** `test_ops_reexports_rows` (object identity);
  `test_parse_first_parent_unchanged` (previous fixtures); `test_get_sends_bearer`;
  `test_graphql_query_only`; `test_redirect_not_followed`; `test_body_over_limit`;
  `test_env_proxy_ignored`; `test_token_absent_from_errors`; `test_paging_complete`.
- [ ] **Steps 2–4:** FAIL → implement → PASS (+ all tests importing `ops`).
- [ ] **Step 5:** commit `refactor(act): git row parser module and token transport`.

### Task 3: `act_history` and history adapter

**Files:** create `governance/act_history.py`, `governance/act_history_snapshot.py`;
modify `governance/act_status.py` (move and re-export); tests
`tests/test_act_history.py`, `tests/test_act_history_snapshot.py`.

**Interfaces:**
- Consumes: Task 2.
- Produces:
  ```python
  # governance/act_history.py
  class HistoryScope(Protocol):
      ws_id: str
      repo_slug: str
      target_dir: str
  def load_history(ops, scope: HistoryScope, base_ref: str) -> History | Unavailable
  # governance/act_history_snapshot.py
  @dataclass(frozen=True)
  class Scope:
      ws_id: str
      repo_slug: str
      target_dir: str
  class SnapshotHistory:  # deny-by-default Ops for act_history
      def __init__(self, git_dir: Path, transport: TokenTransport, token: str,
                   *, git_base: str) -> None
  def open_snapshot(home: Path, full_name: str, refs: Sequence[str], token: str,
                    *, git_base: str, deadline: float) -> Path   # bare repo; caller removes
  def git_auth_env(token: str) -> dict[str, str]   # GIT_CONFIG_* with Basic x-access-token
  ```
- [ ] **Step 1: Tests** (real `git`, local git HTTP server on 127.0.0.1, replay
  forge responses): `test_act_history_closure_is_narrow` (AST closure = `act_history`,
  `act_envelope`, `act_request`, `act_time`, `act_git_rows`);
  `test_act_status_reexports_history` (object identity, previous `act_status` tests are green);
  `test_squash_delivery_head_fetched_from_pull_ref`;
  `test_production_load_history_sees_delivered_request`;
  `test_direct_commit_is_not_delivery`; `test_unlisted_method_raises`;
  `test_server_accepts_basic_rejects_bearer` (server accepts only
  `Basic x-access-token`, all fetches including `refs/pull/N/head`);
  `test_git_argv_and_config_have_no_token` (no token or its base64 in argv, `config
  --list`, errors); `test_fetch_respects_deadline`;
  `test_prs_containing_commit_normalized_from_rest`.
- [ ] **Steps 2–4:** FAIL → implement → PASS (+ `tests/test_act_status*.py`,
  `tests/test_act_node*.py`).
- [ ] **Step 5:** commit `feat(act): narrow history reader and snapshot adapter`.

### Task 4: checker program `governance/act_precheck.py`

**Files:** create `governance/act_precheck.py`; test `tests/test_act_precheck.py`.

**Interfaces:**
- Consumes: Tasks 1–3; `act_envelope.stop_path/parse_stop/node_history/DeliveredRequest`;
  `act_history.load_history`.
- Produces (contract read by Task 7):
  - request `df/precheck-request/v1` with strict keys: `schema, nonce, kind,
    repository_id, full_name, pr, head_sha, head_ref, base_ref, base_tip, changes, token,
    api_base, git_base`. `kind ∈ {"stop"}` (stage 3 will extend the list);
  - verdict `df/precheck-verdict/v1`: `schema, nonce, request_digest, repository_id, pr,
    head_sha, kind, outcome, reason, version, admin_digest`. `outcome ∈ {allow, refuse,
    unset}`, `request_digest = sha256(canonical_json(request without "token"))`,
    `version = PRECHECK_VERSION = "df-precheck/1"`;
  - `def serve(stdin: BinaryIO, stdout: TextIO, *, admin_digest: str, home: Path,
    deps: PrecheckDeps | None = None) -> int` — 0 on any verdict, 2 on a request
    that could not be parsed (no verdict);
  - `PrecheckDeps(transport_for, snapshot_for, now)` for tests.
  Stop: `changes == [["added", stop_path(ws,node,gen), None]]`; branch is parsed with `ws`
  from the path; `parse_stop(show_file(head_sha, path))` gives `StopRecord(node, gen, …)`, matching
  the path; `node_history(load_history(SnapshotHistory, Scope(ws,…), base_tip), node).current`
  — `DeliveredRequest` of generation `gen`. Otherwise `refuse` with reason. Read error —
  `unset`. Snapshot is opened in `home/precheck-snapshots/<nonce>` and removed in
  `finally`. On start, under `flock` on `home/precheck.lock`, snapshots left from interrupted
  calls are removed. Internal deadline `DEADLINE = 150.0` s: by this time the checker
  interrupts its git children, removes the snapshot and responds `unset: deadline`.
- [ ] **Step 1: Tests:** `test_stop_current_generation_allowed`;
  `test_stop_for_superseded_generation_refused`; `test_stop_already_stopped_refused`;
  `test_stop_path_content_mismatch_refused`; `test_stop_branch_mismatch_refused`;
  `test_stop_modifying_delivered_stop_refused`; `test_history_unavailable_is_unset`;
  `test_unknown_request_key_exit_2`; `test_kind_candidate_rejected_by_schema`;
  `test_verdict_binds_request`; `test_token_not_in_verdict_or_stderr`;
  `test_snapshot_removed_after_run_and_stale_cleared`; `test_deadline_kills_git_and_answers_unset`;
  `test_closure_excludes_act_status_ops_df`.
- [ ] **Steps 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** commit `feat(act): precheck program (stop) for the df publisher`.

### Task 5: administrative tree

**Files:** create `df/admin_tree.py`; modify `df/admin.py` (`install_admin`,
`admin_code_problems`, `expected_admin_digest`); tests `tests/df/test_admin_tree.py`,
`tests/df/test_admin.py`.

**Interfaces:**
- Produces: `GOVERNANCE_MODULES`, `CONTRACT_FILES`, `FORBIDDEN_SUFFIXES = (".so",
  ".dylib", ".pyd", ".pth", ".pyc")`;
  `@dataclass(frozen=True) class SitePins: yaml_url: str; yaml_sha256: str;
  steward_url: str; steward_commit: str`;
  `def locked_pins(uv_lock: bytes) -> SitePins` (`tomllib`, sdist pyyaml, git source of
  steward);
  `def install_site(dest: Path, pins: SitePins, *, layout: Layout,
  fetch: Callable[[str], bytes], git: Path) -> None`.
- [ ] **Step 1: Tests:** `test_governance_modules_equal_ast_closure` (including deferred
  imports; `ops`, `runner`, `df` outside the closure); `test_contract_files_cover_file_relative_reads`;
  `test_locked_pins_from_uv_lock` (values from `uv.lock` of this tree);
  `test_sdist_sha_mismatch_refused`; `test_sdist_link_or_dotdot_refused`;
  `test_steward_fetch_head_mismatch_refused`; `test_install_admin_exact_tree`;
  `test_native_extension_refused`; `test_pth_refused`; `test_digest_covers_site`;
  `test_entry_does_not_import_site` (command entry and `publisher serve` do not see `site` in
  `sys.path`); `test_precheck_imports_under_dash_S` (administrative Python `-I -B -S`,
  `sys.path` = stdlib + `admin/<id>` + `admin/<id>/site`, import
  `governance.act_precheck`).
- [ ] **Steps 2–4:** FAIL → implement → PASS. **Install `admin` protocol is preserved**
  (r3 N4): `created` (partial) → `created` (full) → `sync_tree(admin/<id>)` →
  `sync_dir(admin)`, the copy content is only extended: `df/`, `governance/*`,
  `contracts/*` from `devtools_ref`, `site/*` from verified sources (r4 N2).
  **No unpacked cache.** Only source artifacts are cached: sdist archive
  (`admin-home/site-src/pyyaml-<sha256>.tar.gz`, verified by sha256 on each use, deleted and
  re-downloaded on mismatch) and steward git repository
  (`admin-home/site-src/steward.git`, verified on each use that the pin commit exists and
  `git cat-file -e <sha>^{tree}`). `site/` files are written to `admin/<id>/site`
  **inside** the copy protocol step directly from the stream: `tarfile` over the verified
  archive (only `lib/yaml/**`, only regular files, no `..` or absolute paths) and
  `git archive <sha> src/steward` through pipe to `tarfile`. A partial copy is a normal
  partial `admin/<id>`, which the route already knows how to clean up. No new intermediate
  trees in the failure model. Test `test_interrupted_site_copy_recovers_to_clean_install`
  (interruption after several files from each source, retry gives tree equal to clean
  install). `fetch` — `urllib` from root with `admin_env`, without `uv`.
  Test `test_install_admin_protocol_events_unchanged` verifies events against the normative
  protocol (`tests/df/test_admin.py:438–447`).
- [ ] **Step 5:** commit `feat(df): admin tree with the precheck closure and pure site`.

### Task 6: `df-precheck` role, sudoers rule, wrapper, `precheck serve`

**Files:** `df/platform.py`, `df/roles.py`, `df/roles_setup.py`, `df/sudoers.py`
(`_rules`, `_NO_RULES`, `LOG_KEYS`, command Defaults), `df/libexec.py`, `df/cli.py`,
`df/doctor.py`; corresponding tests in `tests/df/`.

**Interfaces:**
- Produces: wrapper `/opt/df/libexec/df-precheck`; rule and Defaults text from decision 5;
  `sudoers.INPUT_LOG_KEYS = ("log_input", "log_stdin", "log_ttyin")`; subcommand
  `precheck serve`. Order: `getuid() == uid(df-precheck)`, otherwise exit code 2; then
  the process environment is replaced with `{"PATH": "/usr/bin:/bin", "LANG": "C", "HOME": <role home>}`;
  `site` is added to the end of `sys.path`; import and call of `serve(...)`.
- [ ] **Step 1: Tests:** `test_render_precheck_rule_and_defaults`;
  `test_visudo_accepts_rendered_text` (as in 2a); `test_precheck_has_no_rules`;
  `test_doctor_flags_effective_input_logging`; `test_roles_setup_creates_precheck_role`;
  `test_wrapper_text_precheck`; `test_precheck_serve_refuses_other_uid`;
  `test_precheck_serve_resets_environment`; `test_roles_setup_rerun_on_2a_install`.
- [ ] **Steps 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** commit `feat(df): df-precheck role, sudoers rule and wrapper`.

### Task 7: publisher client `df/publisher/precheck.py`

**Files:** create `df/publisher/precheck.py`; modify `df/platform.py`
(`run_supervised`), `df/stage2_config.py` (`git_base` in `publisher.toml`: default,
validation, parsing, writing), `df/publisher/main.py`/`ops.py` (passing `git_base` to
`OpContext`); tests `tests/df/test_publisher_precheck.py`, `tests/df/test_platform.py`,
`tests/df/test_stage2_config.py`.

**Interfaces:**
- Produces:
  ```python
  # df/platform.py
  def run_supervised(argv: Sequence[str], data: bytes, *, limit: int, wait: float,
                     env: Mapping[str, str]) -> SupervisedResult
  @dataclass(frozen=True)
  class SupervisedResult:
      status: int | None      # None: still running when `wait` passed
      signal: int | None
      stdout: bytes           # at most `limit`
      oversize: bool
      elapsed: float
  # df/publisher/precheck.py
  @dataclass(frozen=True)
  class PrFacts:
      head_repo_id: int
      head_ref: str
      base_ref: str
      base_tip: str
      changes: tuple[Change, ...]
  @dataclass(frozen=True)
  class PrecheckResult:
      refused: Refused | None
      version: str | None
      admin_digest: str | None
      request_digest: str | None   # of the bound verdict; None if none was bound
      revoke: str            # "ok" or the error text, never the token
  def admin_precheck(kind: Kind, oc: OpContext, pr: Mapping[str, object],
                     facts: PrFacts) -> PrecheckResult
  PRECHECK_WAIT = 200.0
  ```
  `run_supervised` sends no signals. It reads and discards beyond `limit` up to EOF,
  waits for exit up to `wait`. Steps of `admin_precheck`: read token (`READ_PERMISSIONS`,
  `repository_ids = [product]`) → request with `nonce = secrets.token_hex(16)` and
  `git_base = oc.git_base` → `run_supervised(("/usr/bin/sudo", "-n", "-u", "df-precheck",
  <opt>/libexec/df-precheck), data, limit=64 << 10, wait=PRECHECK_WAIT,
  env={"PATH": "/usr/bin:/bin", "LANG": "C"})` → classification per decision 5 → strict
  parsing and binding verification → `DELETE /installation/token` in `finally`. `refuse` →
  `Refused(reason)`, `unset` → `Refused("precheck_unset: …")`, protocol violation →
  `Refused("precheck_failed: <timeout|exit|oversize|parse|binding_mismatch>")`.
- [ ] **Step 1: Tests** (executable script in `tmp_path` instead of the command):
  `test_allow_bound_verdict_passes`; `test_verdict_for_other_head_refused`;
  `test_nonce_mismatch_refused`; `test_digest_mismatch_refused`; `test_extra_key_refused`;
  `test_oversize_drained_not_killed` (script writes 1 MiB and exits itself; result
  `oversize`, no signals); `test_wait_expiry_is_timeout_without_signal`;
  `test_signal_exit_is_timeout`; `test_nonzero_exit_refused`; `test_read_token_only`;
  `test_token_revoked_after_call_even_on_failure`;
  `test_token_absent_from_result_and_evidence`; `test_publisher_precheck_stdlib_only`;
  `test_request_digest_matches_sent_request` (stdin capture, independent digest
  computation without token);
  `test_git_base_default_and_custom_reach_request`; `test_git_base_invalid_refused`;
  `test_2a_publisher_toml_still_parses`.
- [ ] **Steps 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** commit `feat(publisher): supervised precheck client bound to the request`.

### Task 8: `merge` execution for stop

**Files:** `df/publisher/merge.py`, `df/publisher/ops.py`, `df/publisher/store.py`
(`phase`, `read_phases`, PR ownership, `has_state` sees phases and ownership),
`df/publisher/main.py` (passing `verified_not_done`), `df/doctor.py` (check
`publisher.owners`: ownerships without a final result), `README.md` (section "Publisher:
`unknown` merge outcome" — operator procedure from spec §5.4, owner decision 03.11); test
`tests/df/test_publisher_merge.py` (`test_no_mutating_calls` is revisited: mutating
calls — only for stop after a positive verdict).

**Interfaces:**
- Consumes: Task 1 (`route` by `changes`), Task 7.
- Produces: `MERGE_METHOD = "squash"`; `ATTESTATION_MARKER`;
  `store.phase(res, name: str, payload: Mapping) -> None`,
  `store.read_phases(res) -> dict[str, Mapping]`,
  `store.own_pr(layout, repository_id: int, pr: int, request_key: str) -> bool` (`False` —
  owned by another), `store.release_pr(...)`;
  `def recover_merge(run: MergeRun, intent, phases) -> Response` (table of decision 8;
  `MergeRun` holds `oc`, `auth`, read token, `req`, reservation and templates);
  `pr_changes(oc, token, tip, head_sha) -> tuple[Change, ...]` (instead of `pr_paths`).

Order (without phases):
1. Steps 2a: context, templates, self-check, read token.
2. Intent exists → `recover_merge`.
3. PR reads, branch, `head_repo`, `tip`, `changes` — as in 2a.
4. `route` → candidate/finalize → `refused: kind_unavailable_until_stage3: <kind>`;
   brief → `refused: brief_precheck_unavailable`.
5. stop: PR ownership held by another key → `refused: pr_busy`.
6. `admin_precheck`. Refusal → `refused`, no state.
7. intent (`facts`) → phase `attest` → `POST` attestation → confirmation → `attested`.
   Indeterminate `POST` → `recover_merge`.
8. PR ownership → final read (decision 8) → `armed` → `PUT` with
   `{"merge_method": "squash", "sha": head_sha}` using token
   `{"contents": "write", "pull_requests": "write"}`. Deterministic response → `put_answer` →
   `recover_merge`. Timeout, 5xx, transport → `recover_merge` without `put_answer`.
9. Final result → release ownership.

- [ ] **Step 1: Tests** — via real `main`, file store from empty state,
  `MergeGitHub` with `PUT` and reviews; failures — exception at point (`fault_point`) and new
  `main` call:
  `test_stop_attested_then_merged_with_server_sha`; `test_identical_retry_replays`;
  `test_crash_after_post_before_attested_recovers` (no manual intent in fixture);
  `test_exception_after_post_is_unknown_not_internal_refusal`;
  `test_revoked_run_with_state_is_unknown`; `test_corrupt_phase_counts_as_state`;
  `test_attested_without_armed_continues`;
  `test_crash_after_armed_before_put_then_other_request_busy` (B gets `pr_busy`;
  A replay sees open PR → `unknown`, no `PUT` sent);
  `test_held_put_head_moves_and_returns_then_lands` (r4 N1: held `PUT₁` → timeout →
  head H₂ → recovery `unknown` → head back to H → `PUT₁` executed → retry `done`;
  no final refusal or ownership release at any step);
  `test_single_put_ever` (fake journal: in any failure sequence `PUT` ≤ 1);
  `test_single_attempt_409_is_verified_refusal`; `test_clock_jump_does_not_change_outcome`;
  `test_crash_after_result_before_release_replay_releases` (r3 N2: A retry releases
  ownership, B passes); `test_stale_owner_with_final_result_taken_over`;
  `test_owner_with_unknown_never_released`; `test_doctor_lists_unresolved_owners`; `test_readme_documents_unknown_procedure`
  (README contains five steps of operator procedure); `test_late_owner_loss_after_attested_is_verified_busy`
  (barrier after early check, both reached `attested`; loser has no `armed` and
  `PUT`, its replay gives the same refusal, winner's ownership is intact, `PUT` is one); `test_other_tool_same_app_is_outside_guarantee`
  (documenting test of contract r3 N3: counted, evidence marks the prerequisite);
  `test_rechecked_twice_evidence_shows_decisive_and_initial` (r3 N5); `test_put_409_head_changed`; `test_put_405_open_not_mergeable`;
  `test_lost_put_reconciles_done`; `test_merged_by_human_is_unknown`;
  `test_retarget_between_precheck_and_final_read_refused` (r2 N4);
  `test_base_tip_moved_rechecks`; `test_lost_attestation_post_found_once_continues`;
  `test_lost_attestation_post_not_found_unknown_no_repost`;
  `test_duplicate_attestations_unknown`; `test_verified_refusal_kept_through_merge_wrapper`;
  `test_candidate_finalize_refused_stage3`; `test_brief_refused`;
  `test_precheck_refusal_writes_no_state`; `test_owner_released_after_final_result`;
  `test_evidence_complete_and_recovered_from_phase`.
- [ ] **Steps 2–4:** FAIL → implement → PASS all `tests/df/`.
- [ ] **Step 5:** commit `feat(publisher): stop merge with phases, ownership, reconcile`.

### Task 9: Part B tails of App mode `merge-pr.sh` (9c, 9d)

**Files:** `merge-pr.sh:310-325`, `merge-pr.sh:494-543`, `governance/act_app_token.py`
(`--revoke`, token from stdin); tests `tests/test_merge_pr.py`, `tests/test_act_app_token.py`.

- [ ] **Step 1: Tests:** `test_app_key_file_symlink_refused`,
  `test_app_key_dir_symlink_under_apps_refused`; `test_token_revoked_on_success`,
  `test_token_revoked_on_put_refusal`, `test_token_revoked_on_die_after_issue`,
  `test_exit_status_preserved_when_revoke_fails`; `test_revoke_reads_token_from_stdin_only`.
- [ ] **Steps 2–4:** FAIL → implement (`trap` immediately after issuance) → PASS.
- [ ] **Step 5:** commit `fix(merge-pr): app key without links, revoke installation token`.
  Close 9c/9d in TODO and record ruling 9a.

### Task 10: `df-precheck` root rows

**Files:** `tests/df/test_acceptance_root_roles.py`, `tests/df/roles_world.py`
(`FIXTURE_FROM_CHECKOUT` supplemented with the Task 5 tree), `.github/workflows/df-stage1.yml`
(job `stage2a`).

Rows (via real `sudo` and wrappers, both OS):

| Row | Mechanism | Positive control |
|---|---|---|
| `df-precheck` reads `/etc/df/secrets/app-*.pem`, `/var/lib/df/publisher/*`, `/var/lib/df/perimeter/*`, `~df-exec/.config/df/github-token` | OS refusal | root reads the same files |
| publisher memory: `df-publisher` process with sentinel in memory at a known address and length; `df-precheck` reads it via `/proc/<pid>/mem` (Linux) or `lldb -p <pid> --batch -o "memory read …"` (`task_for_pid`, macOS) | OS refusal | root with the same observer reads **bytes** of the sentinel and compares; if the root control does not work in the environment — row `not_verified`, not PASS (r5 N2) |
| `df-exec`, `df-review`, operator call `df-precheck`; `df-publisher` — with argument | sudoers refusal | `df-publisher` without arguments — passes |
| inherited: publisher opens sentinel-fd without `CLOEXEC` and holds sentinel variable; checker is blocked on stdin read (request not yet written) | root looks at `/proc/<pid>/fd` and `environ` (Linux), `lsof -p` and `ps eww` (macOS): no sentinel-fd or sentinel-variable, UID = `df-precheck` | same observer sees sentinel at publisher |
| git hang: `git_base` — a port that accepts the connection and stays silent | safeguard 1: `unset: deadline` within ≤ 155 s, no git children, no snapshot, lock free | — |
| checker itself hangs: it receives `SIGSTOP` from root observer after start (owner variant (c) of 03.11) | sudo suspends along with the command, `command_timeout` does not terminate it; safeguard 3: client returns `precheck_failed: timeout` within `PRECHECK_WAIT` (+1 s) from sudo start; stopped processes alive after the response; first call older than `REAP_AFTER` kills them, snapshot removed, its verdict is normal (`test_precheck_stopped_reaped_by_next_call`) | call while process is younger than `REAP_AFTER` does not touch it or the snapshot (previous "without Defaults" control removed: with stopped sudo it couldn't distinguish anything) |
| ~~output overflow~~ — **removed** by controller decision: checker itself trims `reason` to 2048 characters, real output cannot exceed 64 KiB; `oversize` verified offline in Task 7 (`test_oversized_output_refused`), no test-kind request in the protocol | — | — |
| input logging: global `Defaults log_input, log_output` in a temporary sudoers fragment of the test | sentinel token of the request is absent from the sudo I/O-journal; `doctor` is green | without command Defaults the sentinel is in the journal (enabled control) |
| positive stop: local fake GitHub (`fake_github.py`) + dumb-HTTP git repo with squash delivery | `allow` verdict through the full chain publisher → sudo → entry → `act_precheck` | stale generation → `refuse` |

- [ ] **Step 1:** row tests (names `test_precheck_*`). No test-kind request in the production protocol.
- [ ] **Step 2:** skip locally (not root), in CI — job `stage2a` on both OS.
- [ ] **Step 3:** commit `test(df): root rows for df-precheck`.

### Task 11: live merge rows on the stand

**Files:** `tests/df/gate_proxy.py` (modes), `tests/df/live_stand.py`,
`tests/df/test_live_stand.py`, `tests/df/test_gate_proxy.py`,
`.github/workflows/df-stage2-live.yml`.

**Interfaces:**
- Produces: `gate_proxy` with modes `hold(method, path_re)` (hold until `release()`) and
  `drop_response(method, path_re)` (forward upstream, wait for response, drop connection
  downstream). The journal distinguishes "request delivered upstream" and "response delivered downstream". The previous POST review mode is preserved.

Rows:
- **10 "seeding":** technical PR with `review/v1` manifest for `ws = stand-<tag>`, node `n1`;
  machine user merges it (squash). Evidence: PR number, head, merge commit.
  Control: `load_history` of the checker sees `DeliveredRequest` g1. Then a stop-PR on
  `stop_branch("stand-<tag>","n1",1)` with one file `stop_path(...)`.
- **11 "head change":** `hold("PUT", …/merge)`. While `PUT` is held, machine user pushes a
  second commit. `release()`. Expected: `refused: head_changed`, PR not merged.
  Retry of the same request — same outcome, only one `PUT` upstream.
- **12 "dropped response and identical retry"** (the "PUT still executing" case is verified
  offline in Task 8, `test_put_in_flight_open_is_unknown_then_done`): new seeding and stop-PR (`ws = stand-<tag>-b`),
  `drop_response("PUT", …/merge)`. Expected: `done` via verification (`merged_by` = bot,
  head). Retry — `done`, `replayed: True`, one `PUT` upstream.
- **9 "cleanup":** close open PRs, delete branches. Seeding commits and merges remain in
  the `master` history of the stand; this is recorded in evidence.

- [ ] **Step 1:** offline tests for `gate_proxy` (hold → push → release order; one
  executed `PUT` with dropped response) and `live_stand` helpers (row dependencies,
  journal parsing, no reading of `DF_STAND_*` outside a live run).
- [ ] **Step 2:** workflow: rows in `ROWS`, `needs`.
- [ ] **Step 3:** commit `test(df): live merge rows on the stop route`.

### Task 12: live run, evidence, accounting

- [ ] **Step 1:** owner performs H5–H7 and runs `df-stage2-live` on `master`.
- [ ] **Step 2:** `docs/evidence/2026-11-XX-df-stage2b-acceptance.md`: run, cells,
  rows 10–12, proxy journal, `merged_by`, SHA, seeding. Table "merge kinds": stop — live
  and root; candidate, finalize — **not implemented in 2b** (stage 3); brief — refusal (part C).
  No formulation of "all merge kinds verified".
- [ ] **Step 3:** TODO: close `df-installer-stage2b`. Add stage 3 item
  "candidate and finalize pre-check by publisher: binding, EpochSource, credentials context
  of the derived token, `bundle_dir`/DAG D16, merger identity, `review_id` from delivery
  decision" with r1 N3–N5, N7, N13 findings transferred. H8.
- [ ] **Step 4:** evidence PR (owner-merge).

## Human Steps

- **H5.** New classic PAT `betta-tester`, `repo`, 30 days → secret
  `DF_STAND_MACHINE_TOKEN` environment `df-stage2-live`.
- **H6.** New key App 5285716 → secret `DF_STAND_APP_KEY`. Installation 170589886
  covers `df-roles-probe-private` with `contents: write`, `pull_requests: write`.
- **H7.** Enable squash merge in `df-roles-probe-private`.
- **H8.** After each run, including failed ones: revoke PAT and key, delete secrets.

## Out of Scope for This Plan

- Candidate and finalize pre-check by publisher, common D16 surface function over the full
  PR file list — stage 3 (decision 2).
- Brief pre-check — part C (Task 17 approval-act).
- `setup-trust`, `history_gh_config_dir`, `--rebind`, production `EpochSource` — stage 3.
