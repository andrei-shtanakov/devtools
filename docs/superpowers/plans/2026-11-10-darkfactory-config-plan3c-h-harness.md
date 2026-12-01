# DarkFactory config — plan 3c-H: harness debts and removal of flag D9

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** close harness debts accumulated in 3a–4, and in the last commit
remove the temporary flag `merge-pr.sh --authority-override` (D9).

**Architecture:** one PR in devtools. It contains five tasks: one "no file = strict" rule,
`act_barrier` exit codes, scope attestation text, test banner, act identity
registry, flag removal. The PR touches harness paths (`df_config`, `review-pr.sh`,
`merge-pr.sh`, `governance/act_`, `tests/test_act_`), therefore **owner merges** (D10).
The agent only opens the PR and runs the review. Task 5 (D9) is the last commit:
after merge the flag exists nowhere.

**Tech Stack:** Python 3.12 (uv, pytest, ruff, pyrefly), POSIX sh.

**Spec:** `docs/superpowers/specs/2026-11-07-darkfactory-config-design.md` (§5.8, §7 p. 6;
D9, D10). Debts verified against work memory, sections 3c-2/3c-3/plan 4.

## Global Constraints

- Owner's `strict` mode — regression is not allowed: existing strict tests are green without changing expectations.
- Every `subprocess.run` in `governance/` — with a literal first program from git/gh/tmux/spec-runner/security (`tests/test_author_sandbox_invariant.py`).
- Rule "no file (`os.path.lexists` is false, including dangling symlink) = strict"; file exists but is broken — `ConfigError` (not strict).
- Named test skips (exact text, do not change): `ACT_SKIP_TEST = "human act not required (test)"` (runner), `ACTOR_SKIP_TEST = "actor class not applicable (test)"` (approve_node), `TASKS_SKIP_TEST = "human task approval not required (test)"` (auto_tasks), `ACCEPT_NO_MERGE_TEST = "code PR merge is yours (test)"` (accept_pr), `NO_CHECKS_TEST = "no checks (test)"` (pr_checks).
- `df_config.py` runs as `python3 -I governance/df_config.py` (without package) — it does not import other `governance/` modules.
- `merge-pr.sh` guards 1–3 (candidate §I12, `human-merge-required`, …) and rename-aware guard 4 without the flag — behavior does not change.
- SSOT `contracts/harness-paths/v1/paths.env` stays (it is read by `accept_pr._HARNESS_PREFIXES` and `tests/harness_trust.py`).
- Full set: `PYTHONPATH=…/steward/src uv run pytest -q -p no:cache --deselect tests/test_governance_sandbox.py::test_create_call_dir_for_devtools_itself_as_target` (~60–70 min).

## Review Focus

1. Config file is a dangling symlink: `mode_or_strict()` must give `ConfigError`, not `strict` (lexists is true). Test — Task 1.
2. Strict-PR with authority-root change after flag removal: `merge-pr.sh` refuses with the same guard 4 and same exit code as before the flag; `--authority-override` is now an unknown argument (2), no gh calls at all. Test — Task 5.
3. `review-pr.sh` in strict after text change: scope attestation and full review output is byte-for-byte the same as before. Test — Task 2.
4. Banner does not lag behind code: a new named skip without a banner line is caught by a test, not a human. Test — Task 3.
5. `act_barrier` on broken config does not give 0/1 (fail-closed) and does not read activation. Test — Task 2.

---

### Task 1: `df_config.mode_or_strict()` — one "no file = strict" rule

**Files:**
- Modify: `governance/df_config.py` (new function; `main` branch `mode-or-strict` through it)
- Modify: `governance/author_launch.py:105-111` (`config_mode` delegates)
- Modify: `governance/spec_loop.py:278-285` (remove `_config_mode`, call `df_config.mode_or_strict()`)
- Modify: `governance/accept_pr.py:489-493` (remove `_config_mode`, same)
- Modify: `governance/act_barrier.py:446-456` (`_config_refusal` through `mode_or_strict`; see Task 2 for exit codes)
- Test: `tests/test_df_config.py`, `tests/test_governance_accept_pr.py:1095` (monkeypatch → `df_config.mode_or_strict`)

**Interfaces:**
- Produces: `df_config.mode_or_strict(env: Mapping[str, str] = os.environ) -> Literal["strict", "test"]` — `"strict"` if `os.path.lexists(config_path(env))` is false; otherwise `load(env).mode`; `ConfigError` is re-raised.

- [ ] **Step 1: Failing tests** in `tests/test_df_config.py`:
  - `test_mode_or_strict_no_file` → `"strict"` with empty `XDG_CONFIG_HOME`;
  - `test_mode_or_strict_reads_test` → `"test"` with config `mode="test"` (fixture `tests/df_config_fixture.write_config`);
  - `test_mode_or_strict_dangling_symlink_raises` → `config.toml` is a symlink to a nonexistent file, `pytest.raises(df_config.ConfigError)`;
  - `test_mode_or_strict_broken_raises` → `"this is not toml ["`, `pytest.raises(df_config.ConfigError)`;
  - `test_no_strict_rule_copies` — from `governance/*.py` and `lite/*.py` sources: the substring `lexists(df_config.config_path(` appears only in `act_status.py` and `policy_rule.py` (they have a different form — they return config/`None`; reason in test comment).
- [ ] **Step 2:** `uv run pytest tests/test_df_config.py -q -k "mode_or_strict or strict_rule"` → FAIL (no function; copies in spec_loop/accept_pr/author_launch/act_barrier).
- [ ] **Step 3:** Implement the function; `main` (`mode-or-strict`) and four places — through it. `author_launch.config_mode` stays (called by `ops.py:604` and sandbox tests), body — `return df_config.mode_or_strict()`.
- [ ] **Step 4:** `uv run pytest tests/test_df_config.py tests/test_governance_accept_pr.py tests/test_governance_spec_loop*.py tests/test_governance_sandbox.py tests/test_act_barrier.py -q` → PASS; `uvx ruff check` / `ruff format --check`; pyrefly on changed files.
- [ ] **Step 5: Commit** `refactor(config): one no-file=strict rule — df_config.mode_or_strict()`.

### Task 2: `act_barrier` exit codes and scope attestation text in `review-pr.sh`

**Files:**
- Modify: `governance/act_barrier.py` (`_config_refusal` → distinguishes broken config and test; `_main`)
- Modify: `review-pr.sh:493-507` (`publish`), `:1181` (call from `publish_scope_attestation`)
- Test: `tests/test_act_barrier.py:1082`, `tests/test_review_pr.py:1806`

**Interfaces:**
- Consumes: `df_config.mode_or_strict()` (Task 1).
- Produces: `act_barrier` CLI: config `test` → 2 (`TEST_MODE_REFUSAL`, as before); broken config → **3** (`EXIT_INCOMPLETE`), stderr starts with `DarkFactory config:`. `publish <action> [<what>]` in `review-pr.sh`.

Executor decision (for owner to verify): broken config is a read failure, and the `main` docstring promises 3 for "any read failure"; exit code 2 is reserved for "human-context action rejected". Cost of error: a caller that distinguishes 2 and 3 will see "incomplete" instead of "rejected" on a broken config; both codes do not pass the barrier.

- [ ] **Step 1: Failing tests:**
  - rename `test_act_barrier_broken_config_refuses` → `test_act_barrier_broken_config_is_incomplete`: `main([...]) == 3`, `"DarkFactory config:"` in stderr, `act_status.live_policy` not called (same technique as `test_act_barrier_refuses_in_test_mode`);
  - in `test_test_mode_scope_attestation_is_comment` add: `"published: --comment (scope attestation prose-only, test mode)" in res.stdout` and `"verdict approve" not in res.stdout`;
  - new `test_strict_scope_attestation_stdout_unchanged`: strict, same seed, `"published: --approve on demo#7" in res.stdout` (line unchanged).
- [ ] **Step 2:** `uv run pytest tests/test_act_barrier.py tests/test_review_pr.py -q -k "broken_config or scope_attestation"` → FAIL.
- [ ] **Step 3:** `act_barrier`: `try: mode = df_config.mode_or_strict() except df_config.ConfigError as exc: print(f"DarkFactory config: {exc}", file=sys.stderr); return EXIT_INCOMPLETE`; `mode == "test"` → `EXIT_REFUSED`. `main` docstring — no semantic change. `review-pr.sh`: `publish` takes optional `$2` — name of what is being published in the test-line (default `verdict $1`); `publish_scope_attestation` passes `"scope attestation $_psa_kind"`. The strict-branch `echo` is not touched.
- [ ] **Step 4:** same tests + all of `tests/test_review_pr.py tests/test_act_barrier.py` → PASS; `sh -n review-pr.sh`; ruff/pyrefly.
- [ ] **Step 5: Commit** `fix(harness): act_barrier broken config is incomplete (3); scope attestation is not a verdict in test output`.

### Task 3: test banner — all named skips and one account

**Files:**
- Modify: `governance/df_config.py:66-86` (`TEST_RELAXATIONS`)
- Modify: `docs/darkfactory-for-colleagues.md` (constraints section: CI outside GitHub Actions)
- Test: `tests/test_df_config.py:463` (`test_banner_lists_relaxations_in_test`), new invariant test; `tests/test_lite_docs.py`

**Interfaces:**
- Consumes: skip constants from Global Constraints (import in test only).
- Produces: `TEST_RELAXATIONS` = previous 5 lines + 6 new ones in exactly this order:
  1. `"human act not required (test): candidate-PR merged by runner after green checks"`
  2. `"actor class not applicable (test): finalize does not verify actor class; kill switch is active"`
  3. `"human task approval not required (test): tasks-PR, spec approve and approve-PR conducted by runner"`
  4. `"code PR merge is yours (test): acceptance checks the code PR, but does not merge it"`
  5. `"no checks (test): PR has no .github/workflows and no checks — CI not waited; CI checks outside GitHub Actions arriving after 2 minutes are not counted"`
  6. `"single GitHub account: accounts.human may equal accounts.agent"`

- [ ] **Step 1: Failing tests:**
  - update expectation of `test_banner_lists_relaxations_in_test` to 11 lines;
  - `test_banner_names_every_test_skip`: for each of the five constants (`runner.ACT_SKIP_TEST`, `approve_node.ACTOR_SKIP_TEST`, `auto_tasks.TASKS_SKIP_TEST`, `accept_pr.ACCEPT_NO_MERGE_TEST`, `pr_checks.NO_CHECKS_TEST`) — `any(line.startswith(const) for line in df_config.TEST_RELAXATIONS)`;
  - `test_banner_skip_constants_are_complete`: from `governance/*.py` sources — the set of names matching `^[A-Z_]+_TEST = "` (top level) equals exactly these five; a new skip without a banner line fails the test;
  - `tests/test_lite_docs.py`: the instructions contain `"GitHub Actions"` and `"2 minutes"` in the constraints section.
- [ ] **Step 2:** `uv run pytest tests/test_df_config.py tests/test_lite_docs.py -q -k "banner or docs"` → FAIL.
- [ ] **Step 3:** add the lines; in the instructions — a paragraph: a repo with CI outside GitHub Actions (external status/App), whose checks arrive after 2 minutes, is read as "no checks" in test, and spec/candidate-PRs are merged without them; remedy — a workflow in `.github/workflows` or strict.
- [ ] **Step 4:** `tests/test_df_config.py tests/test_lite_docs.py tests/test_governance_runner.py -k banner tests/test_lite_dfl.py` → PASS.
- [ ] **Step 5: Commit** `feat(config): test banner names every test-mode skip; doc the non-Actions CI limit`.

### Task 4: act identity registry — test branches 3c-1…plan 4

**Files:**
- Modify: `tests/test_act_identity_table.py` (`MODIFIED_EXISTING` `:132-205`, `JUDGMENT`, if needed `NOT_JUDGMENT`)
- Test: doubles — existing tests in `tests/test_governance_runner.py`, `tests/test_governance_approve_node*.py`; missing double — new test there

**Interfaces:**
- Consumes: row format `r(component, "<module>.<func>", "<check literal>", f"{FILE}::<test>", "<assertion literal>")` and keys `"<module>.<func>#<check>"`, same as `runner._resume_wave#review_delivery`.
- Produces: nothing (registry only).

Outdated descriptions (verified 10.11): `approve_node._missing_approving_review` ("checks as before" — in test delegates to `_missing_journal_attestation`), `runner._step_candidate` ("no refusal checks" — in test calls `_auto_merge_candidate`), `runner._finalize_wave` (in test re-attestation on head shift), `runner._resume_wave` (`OPEN` branch + test → retry auto-merge). New functions with refusals not described anywhere: `approve_node._missing_journal_attestation`, `runner._auto_merge_candidate`, `runner._attest_finalize`, `runner._attested_head_moved`; changed: `approve_node.finalize_merge_policy` (`mode="test"` → `ACTOR_SKIP_TEST`), `approve_node._await_required_checks` (`on_no_checks`).

- [ ] **Step 1:** for each function from the list, read the body and list conditional paths to refusal (returning refusal text, stop-status, `return False` with stop record). For each — a `JUDGMENT` row (check literal occurring exactly once in the function source) with a double asserting the REFUSAL TEXT (not code/type). Functions without refusals — description row in `MODIFIED_EXISTING`, skip-not-refusal (`ACTOR_SKIP_TEST`, `on_no_checks`) — also description with reason why it is not a judgment.
- [ ] **Step 2:** `PYTHONPATH=…/steward/src uv run pytest tests/test_act_identity_table.py -q` — new rows without a double fail; write the missing doubles.
- [ ] **Step 3: mutation check** of each new row: temporarily bypass the check (condition → `False`) → its double fails on assertion (not exception); revert. Protocol (row → test → "failed on assert") — in report.
- [ ] **Step 4:** `PYTHONPATH=…/steward/src uv run pytest tests/test_act_identity_table.py tests/test_governance_runner.py tests/test_governance_approve_node*.py -q` → PASS; `git diff --stat` — changes only in `tests/`.
- [ ] **Step 5: Commit** `test(act): identity table covers test-mode branches (3c-1…plan 4)`.

### Task 5 (last PR commit): remove `--authority-override` (D9)

**Files:**
- Modify: `merge-pr.sh` (flag parsing `:282-319`, usage `:163-173`, harness-SSOT read `:360-382`, clean/trusted checkout `:394-445`, `:579-600`, guard 4 bypass, reason to journal/comment; comments `:42`, `:122`)
- Modify: `tests/test_merge_pr.py` (flag tests `:1152-1544`), comments `tests/test_governance_authority_root.py:31-32`, `tests/test_governance_accept_pr.py:895`
- Test: `tests/test_merge_pr.py`

**Interfaces:**
- Consumes: nothing from Tasks 1–4.
- Produces: `merge-pr.sh` without the flag; rename-aware guard 4 (554ec77), `df_config.sh` read, SSOT `contracts/harness-paths/` (for accept_pr) stay.

- [ ] **Step 1: Failing tests:**
  - `test_authority_override_flag_is_gone`: `merge-pr.sh demo 7 --squash --authority-override 'x' …` → rc 2, stderr — unknown argument error, `gh` not called;
  - `test_usage_has_no_authority_override`: usage without `authority-override`;
  - `test_no_authority_override_in_shipped_code`: substring `authority-override` absent in `merge-pr.sh`, `human-merge.sh`, `governance/**/*.py`, `lite/**/*.py`, `docs/darkfactory-for-colleagues.md`;
  - keep/rename without flag: `test_rename_out_of_authority_root_is_refused_without_flag`, `test_trusted_checkout_is_not_required_without_flag` (rename without `_without_flag` if flag no longer exists), delete `test_ops_merge_never_passes_authority_override` (covered by substring test).
- [ ] **Step 2:** `uv run pytest tests/test_merge_pr.py -q -k "gone or usage_has_no or shipped_code"` → FAIL.
- [ ] **Step 3:** remove the flag and all code reachable only with it; delete `test_authority_override_*` and `test_hard_floor_*` tests. Comments about `--authority-override` in authority_root/accept_pr tests — rewrite: SSOT harness paths are read by `accept_pr`.
- [ ] **Step 4:** `sh -n merge-pr.sh`; `uv run pytest tests/test_merge_pr.py tests/test_governance_authority_root.py tests/test_governance_accept_pr.py tests/test_harness_trust.py -q` → PASS; then full set (command from Global Constraints) → 0 failed.
- [ ] **Step 5: Commit** `feat(merge-pr)!: remove --authority-override (D9 — temporary flag of the darkfactory-config work)`.

---

## After tasks

1. Final branch review (strongest model), one round of fixes.
2. PR in devtools: description — "harness, owner merges (D10)"; executor decisions (exit code 3 on broken config; 6-line banner text; `author_launch.config_mode` kept as delegate).
3. Paid review: `sh review-pr.sh devtools <pr> --dry-run --write-verdict <file>`, then `--use-verdict <file>` (budget 1 full + 1 targeted).
4. Agent **does not merge**: after approve — link to owner. After owner merges — `git pull --ff-only`, delete worktree/branch, record in memory: darkfactory-config work is closed, D9 done.
