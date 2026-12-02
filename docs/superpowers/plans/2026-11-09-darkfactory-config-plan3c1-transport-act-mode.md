# DarkFactory config — plan 3c-1: review verdict as comment, act mode without trust root, anchor debts

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** in `mode = "test"` a run on a colleague's machine passes the act mode gate without
`/etc/df/trust.toml`, and `review-pr.sh` publishes the verdict as a comment with the verdict in
the marker (GitHub doesn't allow approving your own PR) and reads such verdicts itself; plan 3a/3b
debts on harness paths are closed.

**Precise outcome:** foundation for 3c-2 (auto waves, verdict in journal) and 3c-3 (tasks,
`spec-runner run`, `accept-pr` without merge). By itself 3c-1 gives no wave automation.
`strict` has no behavioral change in any line.

**Architecture:** two mode decision points. (1) `act_status.mode_probe` in a `test` run
returns a synthetic "pre-migration" policy (`LivePolicy(PRE_MIGRATION, None…)` — exactly what
tests already substitute in `tests/conftest.py`), so gate S4, `approve_node`, `act_node`
take the §I12 "merge = act" route without a trust root. (2) `review-pr.sh` in `test` publishes
`--comment` instead of `--approve`/`--request-changes`, verdict — as a marker field; its own
readers (fingerprint inheritance, stop rule, red guard, attestation dedup) accept
`COMMENTED` with verdict in marker only in `test`.

**Tech Stack:** Python 3.12 (uv), POSIX sh, pytest.

**Spec:** `docs/superpowers/specs/2026-11-07-darkfactory-config-design.md` §5.3 §7
("only approval transport is disabled, not the verdict"), §5.3 paragraph 1 (mode in journal), §5.8 (D10).
Survey: implementer 09.11 (report in session; key locations named in tasks).

## Plan 3c breakdown (implementer, 09.11)

- **3c-1 (this one, merged by owner — authority-root + harness):** review transport in `review-pr.sh`,
  synthetic act mode, anchor and `human-merge.sh` debts, banner.
- **3c-2 (agent, not authority-root):** edge-check as comment + verdict (head + hashes) in
  journal; runner auto-merges candidate via `human-merge.sh` with note "human act not
  required (test)"; named skip "actor class not applicable (test)" in
  `approve_node.finalize_merge_policy`/`_missing_approving_review`; `FLEET_ROOT` for targets from
  `targets.toml` outside `workspace.root`.
- **3c-3 (mostly agent):** auto-approval of tasks (ready + merge draft tasks/approve-PR,
  `spec approve`), `spec-runner run`; `accept-pr` without merge (target from `targets.toml`, result in
  journal); `acceptance_provenance` debt (authority-root, not harness — agent with flag).

3c-2 and 3c-3 are written after 3c-1 is merged — based on the code it leaves.

## Implementer decisions (verify with owner)

1. **Act mode in `test` — synthetic "pre-migration" in `act_status.mode_probe`** (single
   point for gate, `approve_node`, `act_node`), not branches in every caller. Resolved from
   `state.mode` of the run (not config: the run entry already compared them). The review/v1
   route (approve = act) in `test` is unreachable and not needed.
2. **`act_barrier` in `test` — full refusal** ("test mode: act migration not applicable");
   `invalidate` in `strict` does not touch runs with `state.mode == "test"`.
3. **Verdict marker:** strict marker `<!-- codex-terminal-review head=… fp=… -->` byte-for-byte
   unchanged; in `test` — `… fp=… verdict=approve|request-changes -->`. Readers accept
   `COMMENTED` only from the agent account, only with a `verdict=` field, and only when `df_mode=test`;
   in `strict` `COMMENTED` is still "no verdict".
4. **Synthetic policy version — one function** `df_config.test_approver_version(human)`
   (stdlib, sha256 of string `AUTHORIZED_APPROVER_ACCOUNTS=<human>\n`, first 40 chars); used by
   `policy_rule.test_policy` and `human-merge.sh` (via CLI key `test.approver_version`).
   Re-pinning the copy in discovery — a separate PR after merge (like in 3b).

## Global Constraints

- `strict`: existing tests stay green without changing expectations; strict marker and verdict
  bodies byte-for-byte unchanged.
- Mode in Python steps — `state.mode` of the run; in shell — `df_cfg_mode` (`mode-or-strict`:
  no file — strict, broken — fail with exit 2).
- No new invocation forms in `human-merge.sh` (`tests/harness_trust.py` stays green without
  extending `SAFE_COMMANDS`): only `df_cfg`/`df_cfg_mode`.
- `governance/df_config.py` stays stdlib-only (vendored into discovery).
- All plan files — authority-root + harness → one PR, merged by owner (D10).
- Lines ≤ 88, ruff + pyrefly (in worktree — on rsync copy with `--python-interpreter-path`
  worktree venv), docstring for public functions; full suite ~50 min — once at the end of the branch.

## Review Focus

1. `strict` run on a machine without `/etc/df/trust.toml` → previous `Unavailable` (gate `GC-ACT-UNAVAILABLE`), no synthetic (Task 1).
2. In `strict` a foreign/own `COMMENTED` review with `verdict=approve` field in marker → not a verdict: inheritance does not trigger, stop rule does not see approve (Task 3).
3. In `test` verdict `request-changes` as comment → next run sees red (guard and inheritance work the same as from `CHANGES_REQUESTED`) (Task 3).
4. In `test` `accounts.human` changed between brief-PR check and merge → `human-merge.sh` fails with exit 3 (Task 2).
5. `act_barrier --invalidate` in `strict` with a `test` run present for the same `(repo_slug, ws_id)` → `test` run is not touched (Task 1).

---

## PR (devtools, merged by owner): Tasks 1–3

Branch `feat/df-config-3c1`.

### Task 1: synthetic act mode in `test`; `act_barrier`

**Files:**
- Modify: `governance/act_status.py` (`mode_probe`, ~890)
- Modify: `governance/act_barrier.py` (`invalidate` ~442, `_main` ~504)
- Test: `tests/test_act_status*.py` / `tests/test_act_barrier*.py` (where these functions are already tested; `grep -ln "mode_probe\|act_barrier" tests/`)

**Interfaces:**
- Produces: `act_status.TEST_LIVE_POLICY = LivePolicy(act_trust.PRE_MIGRATION, None, None, None, None)`;
  `mode_probe(state, deps=None)` returns it if `getattr(state, "mode", "strict") == "test"`,
  otherwise the previous `live_policy(...)`.
- Produces: `act_barrier.TEST_MODE_REFUSAL = "test mode: act migration not applicable"`.

`act_barrier` behavior: `_main`, if the config mode (no file — strict; broken — fail with exit 2)
equals `test`, prints `TEST_MODE_REFUSAL` to stderr and returns 2 before calling `live_policy`.
`invalidate` skips runs with `state.mode == "test"`.

Important for tests: autouse fixture `tests/conftest.py` replaces `mode_probe` entirely — Task 1
tests must call the REAL function (save a reference before substitution or undo the substitution
with `monkeypatch.undo`-equivalent in the test itself; `tests/conftest.py` — authority-root, edits
are allowed but must be minimal).

- [ ] **Step 1: tests.** `test_mode_probe_test_run_is_pre_migration` (state.mode="test", no
  binding → `TEST_LIVE_POLICY`, `real_deps` not called); `test_mode_probe_strict_run_without_binding_unavailable`
  (state.mode="strict", no binding → `Unavailable` with "no trust root binding");
  `test_act_barrier_refuses_in_test_mode` (anchor test config → exit 2, stderr contains
  `TEST_MODE_REFUSAL`, `live_policy` not called); `test_invalidate_skips_test_runs` (two
  runs for the same `(repo_slug, ws_id)`, strict and test, both with active claim → only strict is invalidated).
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** `uv run pytest -q <act_status/act_barrier files> tests/test_harness_trust*.py` — PASS.
- [ ] **Step 5:** commit `feat(act): synthetic pre-migration act mode for test runs; act_barrier refuses test`.

### Task 2: unified synthetic policy version; `human-merge.sh` re-checks brief pin; integration `check_merge`

**Files:**
- Modify: `governance/df_config.py` (new function, CLI key, `usage` knows `mode-or-strict`)
- Modify: `governance/policy_rule.py` (`test_policy` via `df_config.test_approver_version`)
- Modify: `human-merge.sh` (test branch ~234)
- Test: `tests/test_df_config.py`, `tests/test_human_merge.py`, `tests/test_brief_tools.py` (or new `tests/test_brief_merge_check_test_mode.py`)

**Interfaces:**
- Produces: `df_config.test_approver_version(human: str) -> str` — `sha256(f"AUTHORIZED_APPROVER_ACCOUNTS={human}\n")[:40]`;
  CLI `df_config.py get test.approver_version` (only when `mode = "test"`, otherwise fail with exit 2
  "key is test-mode only").
- `policy_rule.test_policy()` — `content` unchanged, `sha = df_config.test_approver_version(human)` (same value).

`human-merge.sh` test branch: for `brief/*` after login check —
`current=$(df_cfg test.approver_version) || exit $?`;
`[ "$current" = "$brief_pin" ] || die 3 "approver in config changed after brief-PR check (pin $brief_pin, current $current) — merge will not create a valid act"`.
Other head_ref branches in `test` — unchanged.

- [ ] **Step 1: tests.** `test_test_approver_version_value` (`"alice"` → exactly
  `hashlib.sha256(b"AUTHORIZED_APPROVER_ACCOUNTS=alice\n").hexdigest()[:40]`);
  `test_cli_test_approver_version_strict_refused`; `test_policy_rule_sha_unchanged` (value of
  `test_policy().sha` before and after refactoring matches on a fixed config);
  `test_human_merge_test_brief_pin_rechecked` (test config with `human = "bob"`, profile login
  `bob`, stub checker returns `brief_pin = test_approver_version("alice")` → exit 3, merge
  not called); `test_human_merge_test_brief_pin_matches_merges` (pin from `bob` → merge called);
  `test_check_merge_real_test_config_accepts` and `…_after_approver_change_refused` (REAL
  anchor test config, without mocking `policy_source`/`policy_version_fact`: claim with pin
  `test_approver_version("alice")` → `brief_merge_check.check_merge` accepts; after changing
  `human` to `bob` — refusal `policy_rule.TEST_APPROVER_CHANGED`).
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** `uv run pytest -q tests/test_df_config.py tests/test_human_merge.py tests/test_brief_tools.py tests/test_harness_trust*.py tests/test_governance_ops_brief_facts.py` — PASS.
- [ ] **Step 5:** commit `fix(human-merge): re-check the brief pin in test mode; one synthetic policy version`.

### Task 3: `review-pr.sh` — verdict as comment in `test`

**Files:**
- Modify: `review-pr.sh` (mode reading, `publish()` ~489, markers ~1338/1361/1440, `STRICT_MARKER_JQ` ~773, `lr_delivered_state` ~805, `enforce_review_barrier` ~958, fingerprint inheritance ~1300, attestation `publish_scope_attestation` ~1016/1115, header "reviewer from [harness]" ~1450, `usage` ~73)
- Modify: `governance/df_config.py` (`TEST_RELAXATIONS` +2 lines)
- Modify: `CLAUDE.md` (line for `review-pr.sh` — one sentence)
- Test: `tests/test_review_pr.py`, `tests/test_df_config.py`

Behavior:
- Mode is always read at the start (`df_mode=$(df_cfg_mode) || exit $?`), harness selection from 3b
  uses the same variable.
- `test`: `publish` calls `gh pr review --comment`; verdict marker gains
  ` verdict=approve` or ` verdict=request-changes` (depending on action); scope attestation —
  `--comment`, attestation marker unchanged. Script exit code — unchanged (0/1/…).
- Readers of the last agent verdict: in `test` a review with `state == "COMMENTED"` and marker with
  `verdict=` is treated as `APPROVED`/`CHANGES_REQUESTED` respectively (fingerprint inheritance,
  stop rule, red guard, `--targeted` base); without `verdict=` — as now ("none").
  In `strict` behavior is unchanged.
- Header "reviewer from [harness] config (test mode)" — only if external `REVIEW_CMD` did not
  intercept the reviewer (3b debt).
- `usage` names the `[harness]` layer in test mode (3b debt).
- `TEST_RELAXATIONS` (after two 3b lines, in this order):
  `"review approval: verdict published as a comment (GitHub doesn't allow approving your own PR), verdict is mandatory"`,
  `"df trust root (/etc/df/trust.toml) not used: act — by merge (pre-migration mode)"`.

- [ ] **Step 1: tests.** `test_test_mode_publishes_comment_with_verdict` (approve → call
  `gh pr review … --comment`, body contains `verdict=approve` in marker, no `--approve`);
  `test_test_mode_request_changes_comment`; `test_test_mode_inherits_commented_verdict` (last
  agent review `COMMENTED` with marker `head+fp+verdict=approve` → `--use`/repeat inherits without
  calling the kit); `test_test_mode_barrier_sees_commented_approve` (stop rule triggers);
  `test_strict_ignores_commented_verdict_marker` (strict, same `COMMENTED` review → "no verdict",
  kit is called); `test_strict_marker_unchanged` (strict: marker byte-for-byte `<!-- codex-terminal-review head=… fp=… -->`);
  `test_test_mode_scope_attestation_is_comment`; `test_header_no_config_line_with_external_review_cmd`;
  `test_usage_mentions_harness_layer`; banner — entire `TEST_RELAXATIONS` tuple, five lines in
  order: policy, sandbox, targets, review approval, trust root.
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** `uv run pytest -q tests/test_review_pr.py tests/test_df_config.py tests/test_harness_trust*.py -p no:cache` — PASS; then full suite once (foreground equivalent: controller).
- [ ] **Step 5:** commit `feat(review): verdict as a comment in test mode; banner lines`.

**Merge PR:** review per budget → owner. After merge — re-pin `df_config.py` in discovery (agent), then plans 3c-2 and 3c-3.
