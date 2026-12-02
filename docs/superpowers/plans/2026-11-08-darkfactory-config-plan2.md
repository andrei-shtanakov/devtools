# DarkFactory config — plan 2: workspace layout and plan 1 tail items

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** adjacent repos (discovery, disputatio, acceptance targets) are located via `workspace.root`
from config rather than via `DEVTOOLS_ROOT.parent`; plan 1 tail items are closed (accept-pr `--owner`,
named config errors, "file missing" check, human login guard, sandbox admission requires protocol).

**Architecture:** a single new helper `df_config.workspace_root(env=None) -> Path` — the workspace
root source for all layout call sites; everything else — targeted fixes to existing call sites.
All in one PR, merged by owner (touches authority-root: `author_launch.py`,
`policy_rule.py`, `human-merge.sh`, `merge-pr.sh`, `sandbox.py`).

**Tech Stack:** Python 3.12 (uv), POSIX sh, pytest.

**Spec:** `docs/superpowers/specs/2026-11-07-darkfactory-config-design.md` (§4 "Layout and
Targets", §5.1, §7 stage 2). Plan 1: `docs/superpowers/plans/2026-11-07-darkfactory-config-plan1-strict.md`.

## Plan decisions (implementer, 08.11)

- **discovery is not changed in plan 2.** In `strict` discovery reads only the policy source —
  the vendored SSOT copy; per plan 1 decision the policy source is always SSOT, config does not
  redirect it. Moving the loader into discovery is needed for test mode — plan 3.
- **Out of scope for plan 2: `strict` for a colleague** (stage 2) — the way a colleague specifies
  their trusted policy is agreed separately with the owner; forks as a requirement are not implied
  (codex review 6a9778e).
- **`workspace_root`:** config is required — missing file → `ConfigError` (a user invocation does not
  silently choose a layout); CI and tests are covered by the automatic config fixture in
  `tests/conftest.py`. Broken config → `ConfigError`. No new environment variable (§5.1);
  existing `FLEET_ROOT` in shell scripts retains priority.
- **Single layout for Python and shell:** `review-pr.sh`, `merge-pr.sh`, `human-merge.sh`,
  `attest-vendor.sh` take `FLEET_ROOT` from env, otherwise `df_cfg workspace.root` (codex review
  6a9778e: otherwise Python and shell would look at different repo copies).
- **accept-pr `--owner`:** default — owner from origin of the target's local checkout; explicit
  `--owner` is verified as today.

## Global Constraints

- Owner's `strict` mode — no regressions: existing tests stay green.
- Owner values do not remain in code as either defaults or fallbacks.
- Exit codes: 2 — configuration/arguments; config error messages begin with
  "DarkFactory config: ".
- Tests — foreground only. The only permitted failure in a worktree is
  `test_create_call_dir_for_devtools_itself_as_target` on its known assertion (`.git` is a
  file); in the regular checkout it must pass — the final run of this test is done in the main
  devtools checkout on the plan branch.
- Lines ≤ 88, ruff + pyrefly clean.

## Review Focus

1. Owner config with `workspace.root = "~/labs/all_ai_orchestrators"` — owner's run layout is
   byte-for-byte the same (discovery, targets, disputatio, `FLEET_ROOT` in scripts) — equality
   test for paths.
1a. workspace separate from devtools (`workspace.root` ≠ `DEVTOOLS_ROOT.parent`) — both Python and
   shell scripts look at `workspace.root`, none accesses devtools' neighbours.
2. `workspace.root` points to a non-existent directory — running discovery/targets fails with the
   named path, not a traceback from `subprocess`.
3. accept-pr on a checkout without origin / with a non-GitHub origin and no `--owner` — exit 2
   with a reason.
4. Config is a dangling symlink: not "file missing" but a failure (verification not silently skipped).
5. Admission record referencing a missing protocol — fail "not verified under sandbox".

---

### Task 1: workspace root from config

**Files:**
- Modify: `governance/df_config.py` (new helper)
- Modify: `governance/spec_loop.py:84-86,1212` (`WORKSPACE_ROOT` → function)
- Modify: `governance/ops.py:2133` (discovery path)
- Modify: `governance/author_launch.py:453` (venv disputatio in probe targets)
- Modify: `governance/accept_pr.py:415` (`target_dir`)
- Modify: `review-pr.sh:102`, `merge-pr.sh:271`, `human-merge.sh:67`, `attest-vendor.sh:101`
  (`FLEET_ROOT`)
- Modify: `governance/df_config.py` `_GETTERS` — already contains `workspace.root`; verify
- Test: `tests/test_df_config.py`, `tests/test_governance_spec_loop.py`, `tests/test_accept_pr.py`,
  `tests/test_review_pr.py`, `tests/test_merge_pr.py`, `tests/test_human_merge*.py`,
  `tests/test_attest_vendor*.py`, `tests/test_harness_trust.py`

**Interfaces:**
- Produces: `df_config.workspace_root(env: Mapping[str, str] | None = None) -> Path` —
  `load(env).workspace_root`; missing file / broken → `ConfigError`.
- Produces (shell): in each of the four scripts
  `if [ -z "${FLEET_ROOT:-}" ]; then FLEET_ROOT=$(df_cfg workspace.root) || exit $?; fi`
  (same pattern as for accounts in plan 1).
- Produces: `spec_loop.workspace_root() -> Path` — thin wrapper over the helper; tests
  patch it instead of the `WORKSPACE_ROOT` attribute (attribute removed, `test_governance_spec_loop.py:654,1547`
  transition to `monkeypatch.setattr(spec_loop, "workspace_root", lambda: tmp_path)`).

- [ ] **Step 1: tests.**
  - `test_workspace_root_from_config`: config with `root = "<tmp>/ws"` → `Path("<tmp>/ws")`.
  - `test_workspace_root_without_config_raises` (`@pytest.mark.no_df_config`) → `ConfigError`
    with file path.
  - `test_workspace_root_broken_config_raises` → `ConfigError`.
  - `test_workspace_root_dangling_symlink_raises`: `config.toml` is a dangling symlink →
    `ConfigError` (not fallback).
  - `test_owner_layout_unchanged`: example `templates/darkfactory/config.strict.example.toml`
    with substituted `HOME` → `workspace_root() / "discovery"` == `HOME/labs/all_ai_orchestrators/discovery`.
  - spec_loop: default target is `workspace_root() / entry.repo`; ops: discovery argv
    contains `--project <root>/discovery`; accept_pr: `target_dir == <root>/<repo>`.
  - shell, one per script: `workspace.root` = a separate tmp directory (not a devtools parent),
    `FLEET_ROOT` not set → script references `<root>/<repo>` (from git/gh stub log
    or from the missing-checkout message with that path); `FLEET_ROOT` set → it wins over
    config; no config and `FLEET_ROOT` not set → exit 2 "DarkFactory config".
- [ ] **Step 2:** run — FAIL.
- [ ] **Step 3:** implement the helper and replace the four call sites. All calls are lazy (not on
  import). `ConfigError` propagates as in other Ops call sites. No directory
  `<root>/discovery` (ops) or `<root>/<repo>` (spec_loop, accept_pr) → named failure
  "DarkFactory config: workspace.root=<p>: directory <name> not found" before `subprocess`
  (Review Focus 2); test for each of the three call sites.
- [ ] **Step 4:** PASS; plus `tests/test_author_sandbox_invariant*.py`, `tests/test_harness_trust.py`.
- [ ] **Step 5:** commit `feat(config): workspace root from darkfactory config` (harness —
  scripts and `author_launch.py` — in a separate commit).

### Task 2: plan 1 tail items

**Files:**
- Modify: `governance/accept_pr.py:396-430` (`--owner`)
- Modify: `governance/ops.py:1738` (`Ops.agent_login`)
- Modify: `governance/approve_node.py` (`finalize_merge_policy` — `ConfigError` from `load_safety`)
- Modify: `governance/policy_rule.py:50`, `human-merge.sh:141` ("file missing" check)
- Modify: `merge-pr.sh:461` (App key directory — `act_settings.config_home` rule)
- Test: corresponding `tests/test_*.py`

- [ ] **Step 1: tests.**
  - `test_accept_pr_owner_defaults_to_checkout_origin`: origin `git@github.com:alice/kapelle.git`,
    no `--owner` → merge addressed to `alice/kapelle`.
  - `test_accept_pr_without_origin_and_owner_is_2`: no origin → exit 2, output mentions `--owner`.
  - `test_accept_pr_explicit_owner_mismatch_is_2` — as today.
  - `test_ops_agent_login_config_error_is_none_with_reason`: broken config → `None` and message
    "DarkFactory config: …" in stderr (contract `agent_login() -> str | None` — None already means
    "not configured").
  - `test_finalize_merge_policy_config_error_named`: broken config → failure with "DarkFactory
    config: ", no traceback.
  - `test_policy_source_dangling_symlink_fails_closed` (Python) and equivalent for
    `human-merge.sh`: dangling symlink → failure, verification not skipped.
  - `test_app_key_dir_relative_xdg_ignored`: `XDG_CONFIG_HOME=rel` → key directory
    `~/.config/darkfactory/apps/` (same as config).
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** implement. "File missing" = `not os.path.lexists(...)` / `[ ! -e f ] && [ ! -L f ]`.
  In `accept_pr` remove owner literal from `default=` and docstring.
- [ ] **Step 4:** PASS; `tests/test_merge_pr.py`, `tests/test_human_merge*.py`,
  `tests/test_harness_trust.py`.
- [ ] **Step 5:** two commits: harness (`policy_rule.py`, `human-merge.sh`, `merge-pr.sh`) and
  the rest.

### Task 3: human login guard

**Files:**
- Modify: `tests/test_no_owner_identities.py`

- [ ] **Step 1:** guard catches `andrei-shtanakov` and unquoted `ai-prosto` (word boundary,
  not part of `ai-prosto-<marker>` and not a path component `.config/ai-prosto`) in `.py`/`.sh` outside
  excluded directories, including code comments (docstrings too). Exceptions — explicit
  list "file → literal → reason":
  - `inbox.py` `DEFAULT_OWNER` — fleet tool for the owner's own instance, not a pipeline;
  - `issue_console.py` — file is immutable (repo rule);
  - `r16_runner.py` — owner VPS task;
  - `tools/check_discovery_vendor.py`, `tools/check_discovery_approval_vendor.py` — owner
    vendoring upstream;
  - `tools/gen_discovery_approval_fixture.py` — fixture data.
- [ ] **Step 2:** FAIL on remaining sites → remove literal (comment/docstring — rephrase as
  "agent/human account") or add to exceptions with reason.
- [ ] **Step 3:** PASS; commit `test: owner-literal guard covers human login and unquoted forms`.

### Task 4: sandbox admission requires protocol

**Files:**
- Modify: `governance/sandbox.py` (`admission_check`, ~:360)
- Test: `tests/test_governance_sandbox.py`

- [ ] **Step 1: tests.**
  - `test_admission_requires_evidence_file`: record with `evidence`, file missing → fail
    "not verified under sandbox" with named path.
  - `test_admission_evidence_failed_protocol_refused`: protocol generated by
    `render_admit_protocol` with a failed probe (`Result: FAILED`) contains CORRECT both
    hashes — fail (codex review 6a9778e: generator writes hashes on failure too).
  - `test_admission_evidence_record_mismatch_refused`: protocol "PASSED", but its
    `[[admitted]]` block differs from the record by one field (`realpath` / `version` / `sha256` /
    `profile_sha256`, parametrize) → fail.
  - `test_admission_evidence_outside_docs_evidence_refused`: `evidence = "../x.md"` or
    absolute path → fail.
  - Current record 2.1.319 and its protocol from the repo — pass.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** in `admission_check` after record match: `evidence` — relative path
  under `docs/evidence/`, regular file (not symlink); its text contains the string
  `**Result: PASSED — admission record proposed.**`, does not contain a `## Failures` section, and contains
  `admission_record(entry)` verbatim (all record fields). String constants — shared with
  `render_admit_protocol`, not copies. Reading — from devtools root, no network.
- [ ] **Step 4:** PASS; `tests/test_author_sandbox_invariant*.py`.
- [ ] **Step 5:** commit `feat(sandbox): admission requires its evidence protocol`.

## PR

Single PR `feat/df-config-2`, merged by owner (authority-root: `author_launch.py`, `sandbox.py`,
`policy_rule.py`, `human-merge.sh`, `merge-pr.sh`). The `--authority-override` flag is not needed.
