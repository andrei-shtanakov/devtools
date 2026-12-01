# DarkFactory config — plan 1: config loader and strict mode without owner identities

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** all accounts, profiles, and the policy source hardcoded for the owner in devtools are read from
`$XDG_CONFIG_HOME/darkfactory/config.toml`; `strict` mode behaves exactly as today.

**Architecture:** a single Python loader `governance/df_config.py` (stdlib `tomllib`) with a CLI
`get <key>` for shell; shell scripts take defaults via `df_config.sh`; Python call sites — via
the loader. The loader and its wiring are authority-root and harness-chain (their PRs are merged by
the owner, D10). The harness-paths list is moved to an SSOT file so it can be read by
`merge-pr.sh` as well (checked when the bypass flag is used).

**Tech Stack:** Python ≥ 3.12 (`tomllib`), POSIX sh, pytest via `uv run`, ruff, pyrefly.

**Spec:** `docs/superpowers/specs/2026-11-07-darkfactory-config-design.md` (2313acc).

**Scope.** This is plan 1 of four (design §7). The following plans are written after this one is merged, using its interfaces: plan 2 — discovery (vendored loader, policy source); plan 3 — `test` mode (§5.3); plan 4 — `install.sh`, `dfl init-repo`, `dfl run`, README, flag removal (D9).

## Global Constraints

- File: `$XDG_CONFIG_HOME/darkfactory/config.toml`; directory — by rule
  `governance.act_settings.config_home(env)` (absolute `XDG_CONFIG_HOME`, otherwise `~/.config`).
- `schema = "darkfactory-config/v1"`; `mode` ∈ {`strict`, `test`}, no default.
- Missing file / missing key / wrong type / unknown `mode` / key required for the mode is absent —
  fail with the file name and key named. **No defaults and no fallback to
  `ai-prosto`, `andrei-shtanakov`, `andrei-shtanakov/approval-policy`** (anti-goal).
- Environment variables that override profiles today (`REVIEW_GH_CONFIG_DIR`,
  `REVIEW_LOGIN`, `MERGE_GH_CONFIG_DIR`, `AGENT_LOGIN`, `HUMAN_GH_CONFIG_DIR`) retain
  priority over config. The env ban for the approver list (`human-merge.sh:117`) remains.
- `strict`: `accounts.human_gh_config_dir`, `accounts.agent_gh_config_dir` must be
  `~/` + an element of `governance.sandbox.SECRET_DIRS` (currently `.config/review`, `.config/gh`,
  `.config/ai-prosto`, `.ssh`) — otherwise fail with the key name (R3).
- Every new/changed file executed by `merge-pr.sh`/`human-merge.sh` must be in
  `contracts/authority-root/v1/paths.env` AND in the harness-paths list; `tests/harness_trust.py`
  must be green.
- Branches `<type>/<slug>`, PRs in devtools, review — `review-pr.sh` per CLAUDE.md rules (1 full +
  1 targeted). Merge: PRs touching harness paths — **owner**; other authority-root —
  agent `merge-pr.sh --authority-override '<reason>'` (after Task 1).
- `uv run ruff format .`, `uv run ruff check .`, `uv run pyrefly check` clean; lines ≤ 88.

## Review Focus

1. **Host without config** — devtools CI, VPS, test runs:
   code that reads the config on import would break everything. Expected: the loader is called lazily (inside
   functions, not on import); tests set `XDG_CONFIG_HOME` via fixture; missing config only breaks
   commands that need it. Test — Task 2 (`test_import_without_config`).
2. **`~` and relative paths in config** — a human will write `~/.config/review`. Expected:
   `~` is expanded to the home directory of the process owner; relative path — fail.
   Test — Task 2.
3. **Env and config diverge** (`REVIEW_LOGIN=x` with `accounts.agent=y`): expected — env
   wins where it won today, and login profile verification (`review-pr.sh:89`) works on
   the resolved value. Test — Task 3.
4. **Duplicate key / unknown key in TOML** (typo `acounts`): expected — fail with the
   unknown key named, not silently ignored. Test — Task 2.
5. **Bypass flag on harness path** — direct call to `merge-pr.sh --authority-override` on a PR
   touching `merge-pr.sh` or `governance/df_config.py`: expected — fail (D10). Test — Task 1.

---

### Task 1: SSOT harness-paths + bypass flag in `merge-pr.sh` (PR-0, merged by owner)

**Files:**
- Create: `contracts/harness-paths/v1/paths.env` (`HARNESS_PREFIXES=` — current tuple from
  `governance/accept_pr.py:85-…` space-separated, comments carried over)
- Modify: `governance/accept_pr.py:85` — `_HARNESS_PREFIXES` read from file via
  `ssot_env.read_key` (attribute name preserved: read by `tests/harness_trust.py:526`)
- Modify: `merge-pr.sh` — flag `--authority-override <reason>`; guard 4 (`:587-650`)
- Modify: `contracts/authority-root/v1/paths.env` — add `contracts/harness-paths/`
- Test: `tests/test_merge_pr.py`, `tests/test_governance_accept_pr.py` (existing), `tests/test_harness_trust.py`

**Interfaces:**
- Produces: file `contracts/harness-paths/v1/paths.env`, key `HARNESS_PREFIXES`;
  `merge-pr.sh --authority-override '<reason>'` (exit 2 without non-empty reason).

- [ ] **Step 1: Failing tests** in `tests/test_merge_pr.py` (using the same fake-`gh` harness as
  adjacent guard-4 tests):
  - `test_authority_override_requires_reason` — `--authority-override ''` → exit 2.
  - `test_authority_override_lifts_guard4` — diff `contracts/acceptance-targets/x.toml`, flag with
    reason → merge executed; stderr and PR comment contain the reason.
  - `test_authority_override_refuses_harness_path` — diff `merge-pr.sh` and separately
    `governance/df_config.py` (after Task 2 it is in the list; here — any path from
    `HARNESS_PREFIXES`) → exit 3, text "harness path … merged by owner (D10)".
  - `test_guard4_unchanged_without_flag` — diff authority-root without flag → exit 3 as today.
  - In `tests/test_governance_accept_pr.py`: `test_harness_prefixes_from_ssot` — `accept_pr._HARNESS_PREFIXES`
    equals the parsed file contents.
- [ ] **Step 2:** `uv run pytest tests/test_merge_pr.py tests/test_governance_accept_pr.py -q` → new FAILs.
- [ ] **Step 3: Implement.** Flag parsed near `--expect-head` (`merge-pr.sh:239`) following the pattern of
  `--budget-override` in `review-pr.sh:126-133`. In guard 4: without flag — as today; with flag —
  each diff file is checked against `HARNESS_PREFIXES` (read via `ssot_key` from the new file) →
  match = `die 3`; otherwise authority-root matches are skipped, reason is printed and sent as
  `gh_a pr comment`. `Ops.merge` does not pass the flag (do not touch
  `governance/ops.py`).
- [ ] **Step 4:** tests from Step 1 + `uv run pytest tests/test_harness_trust.py -q` → PASS.
- [ ] **Step 5:** commit `feat(merge-pr): --authority-override (temporary, D9) + harness-paths SSOT`;
  PR; review; **merged by owner** (flag is introduced by this same PR).

### Task 2: loader `governance/df_config.py`

**Files:**
- Create: `governance/df_config.py`, `df_config.sh`
- Modify: `contracts/authority-root/v1/paths.env` (+`governance/df_config`, `df_config.sh`),
  `contracts/harness-paths/v1/paths.env` (same)
- Test: `tests/test_df_config.py`

**Interfaces:**
- Produces:
  - `class ConfigError(Exception)`
  - `@dataclass(frozen=True) class Accounts: human: str; agent: str; human_gh_config_dir: Path; agent_gh_config_dir: Path`
  - `@dataclass(frozen=True) class PolicySource: repo: str; ref: str; path: str`
  - `@dataclass(frozen=True) class DfConfig: mode: Literal["strict","test"]; accounts: Accounts; policy: PolicySource | None; workspace_root: Path; author_harness: str; author_model: str; app_id: int | None; app_key_file: Path | None`
  - `config_path(env: Mapping[str, str]) -> Path`
  - `load(env: Mapping[str, str] = os.environ) -> DfConfig` — reads on every call, no cache on import
  - `get_value(cfg: DfConfig, key: str) -> str` — CLI keys: `mode`, `accounts.human`,
    `accounts.agent`, `accounts.human_gh_config_dir`, `accounts.agent_gh_config_dir`,
    `policy.repo`, `policy.ref`, `policy.path`, `workspace.root`
  - CLI: `python3 -I governance/df_config.py get <key>` → value on stdout, exit 0; error →
    stderr with file and key, exit 2
  - `df_config.sh`: function `df_cfg <key>` (call strictly as `v=$(df_cfg k) || exit $?`, like `ssot_key`)

- [ ] **Step 1: Failing tests** `tests/test_df_config.py` (fixture writes TOML to a temporary
  `XDG_CONFIG_HOME`):
  - `test_strict_full_config_loads` — example from §5.1 of the design → `cfg.mode == "strict"`,
    `cfg.accounts.agent == "ai-prosto"`, `cfg.policy.repo == "andrei-shtanakov/approval-policy"`.
  - `test_missing_file_names_path` — missing file → `ConfigError`, text contains full path.
  - `test_unknown_mode`, `test_missing_schema`, `test_wrong_type_app_id` → `ConfigError` with key.
  - `test_unknown_key_refused` — `[acounts]` → `ConfigError` "unknown key acounts".
  - `test_strict_requires_policy` — `strict` without `[policy]` → `ConfigError` "policy".
  - `test_test_mode_policy_optional` — `test` without `[policy]` → `cfg.policy is None`.
  - `test_strict_gh_dir_outside_sandbox_refused` — `agent_gh_config_dir = "~/creds/r"` with
    `strict` → `ConfigError` with key; same path with `test` — loads.
  - `test_tilde_expanded_relative_refused` — `~/.config/review` → absolute path;
    `"rel/dir"` → `ConfigError`.
  - `test_no_owner_fallback` — `grep` over `governance/df_config.py`: no literals
    `ai-prosto`, `andrei-shtanakov`.
  - `test_import_without_config` — `import governance.df_config` with empty `XDG_CONFIG_HOME` does not
    raise.
  - `test_cli_get_and_error` — subprocess `python3 -I governance/df_config.py get accounts.agent`
    → `ai-prosto`, exit 0; unknown key → exit 2.
  - Shell: `test_df_cfg_sh` — `sh -c '. ./df_config.sh; v=$(df_cfg accounts.agent) || exit $?; echo $v'`.
- [ ] **Step 2:** `uv run pytest tests/test_df_config.py -q` → FAIL (module missing).
- [ ] **Step 3: Implement** per Interfaces. `config_path` uses
  `governance.act_settings.config_home`. Imports — stdlib only plus `governance.act_settings`,
  `governance.sandbox.SECRET_DIRS` (both already under authority-root; verify that `harness_trust`
  accepts the chain). Module does not import `governance.ops`.
- [ ] **Step 4:** `uv run pytest tests/test_df_config.py tests/test_harness_trust.py -q` → PASS;
  ruff, pyrefly.
- [ ] **Step 5:** commit `feat(config): darkfactory config loader (strict/test, no owner defaults)`.
  PR is combined with Task 3 (both are harness, single owner merge).

### Task 3: shell scripts take defaults from config

**Files:**
- Modify: `review-pr.sh:92-93`, `attest-vendor.sh:92-93`, `merge-pr.sh:166-168`,
  `human-merge.sh:87-88, 117-121`
- Modify: `tests/harness_trust.py` — recognise invocation `python3 -I "$script_dir/governance/df_config.py"`
  via `df_cfg` (add `df_cfg` to `SAFE_COMMANDS` only if the body of `df_config.sh`
  passes the same parse; otherwise — a recognised invocation form)
- Test: `tests/test_merge_pr.py`, `tests/test_human_merge.py`, review-pr.sh test (existing
  suite `tests/test_review_pr.py`)

**Interfaces:**
- Consumes: `df_cfg <key>` (Task 2).
- Rule: `X="${ENV_X:-$(df_cfg key)}"` — env first; on empty env and config error the script
  exits with code 2 and the loader's message.
  - `review-pr.sh`, `attest-vendor.sh`: `REVIEW_GH_CONFIG_DIR` ← `accounts.agent_gh_config_dir`,
    `REVIEW_LOGIN` ← `accounts.agent`.
  - `merge-pr.sh`: `AGENT_LOGIN` ← `accounts.agent`; `MERGE_GH_CONFIG_DIR` still defaults
    to the resolved `REVIEW_GH_CONFIG_DIR`.
  - `human-merge.sh`: `HUMAN_GH_CONFIG_DIR` ← `accounts.human_gh_config_dir`; policy source
    `p_repo/p_ref/p_path` ← `policy.repo/ref/path` instead of `contracts/approval-policy-source/v1/source.env`.

- [ ] **Step 1: Failing tests:**
  - `test_review_login_from_config` — no env, config `accounts.agent = "bot-x"` → login profile
    verification expects `bot-x`.
  - `test_env_overrides_config` — `REVIEW_LOGIN=bot-y` + config `bot-x` → expects `bot-y`.
  - `test_no_config_exit2` — no env and no config → exit 2, text names the config path.
  - `test_human_merge_policy_from_config` — config `policy.repo = "o/p"` → fake `gh`
    receives a request to `repos/o/p/…`.
- [ ] **Step 2:** corresponding `uv run pytest …` → FAIL.
- [ ] **Step 3: Implement** per rule above; `. "$script_dir/df_config.sh"` next to
  `. "$script_dir/ssot_env.sh"`. `contracts/approval-policy-source/v1/source.env` remains
  as documentation of the format only: add a comment at the top "not read since <date>, source —
  config.toml [policy]" (do not remove the values until plan 2: discovery reads them).
- [ ] **Step 4:** `uv run pytest tests/test_merge_pr.py tests/test_human_merge.py tests/test_harness_trust.py tests/test_review_pr.py -q` → PASS.
- [ ] **Step 5:** commit `feat(scripts): accounts and policy source from darkfactory config`.
  Single PR with Task 2; **merged by owner** (D10).

### Task 4: Python call sites read config

**Files:**
- Modify: `governance/ops.py:47, 131, 1853, 1885, 1998` — functions `review_gh_config_dir() -> Path`
  and `review_login() -> str` (env → config), three constant sites — via function;
  constants `REVIEW_GH_CONFIG_DIR`, `REVIEW_LOGIN_DEFAULT` removed (find all usages
  `grep -rn`)
- Modify: `governance/act_premerge.py:103`, `governance/act_status.py:111` — profile default
  via loader
- Modify: `governance/acceptance_provenance.py:27` — `agent_login() -> str` from config;
  parameter `agent: str = AGENT_LOGIN` (`:192`) → `agent: str | None = None` → `agent_login()`
- Modify: `governance/policy_sources.py:33` — `load_safety(actor: str | None = None)`;
  `None` → `df_config.load().accounts.agent`; `governance/approve_node.py:86` unchanged
- Modify: `governance/policy_rule.py:35` — `policy_source()` from `cfg.policy` (strict; `None` →
  `RuntimeError` "policy not configured")
- Modify: `governance/sandbox.py:404-405` — keychain probes for `cfg.accounts.agent` and
  `cfg.accounts.human` (a set, no duplicates)
- Test: `tests/test_governance_ops.py`, `tests/test_governance_acceptance_provenance.py`, `tests/test_governance_policy_sources.py`,
  `tests/test_governance_sandbox.py` (existing suites; no separate `policy_rule` test — new test in `tests/test_df_config_wiring.py`) +
  `tests/conftest.py` — autouse fixture writing a strict config with current values to a temporary
  `XDG_CONFIG_HOME` (tests keep `ai-prosto` expectations without hardcoded literals in code)

**Interfaces:**
- Consumes: `df_config.load()`, `DfConfig` (Task 2).
- Produces: `ops.review_gh_config_dir()`, `ops.review_login()`, `acceptance_provenance.agent_login()`.

- [ ] **Step 1: Failing tests:**
  - `test_ops_review_dir_honours_env_everywhere` — `REVIEW_GH_CONFIG_DIR=/tmp/x` → three methods
    (`post_review…`, `close_pr…`, `delete_branch…` — exact names from `ops.py:1849-2000`) call
    `gh` with `GH_CONFIG_DIR=/tmp/x` (regression: currently a constant).
  - `test_agent_login_from_config` — config `accounts.agent="bot-x"` → predicate
    `acceptance_provenance` compares against `bot-x`.
  - `test_load_safety_actor_from_config` — `load_safety()` classifies `accounts.agent`.
  - `test_policy_source_from_config` — `policy_rule.policy_source() == ("o/p","main","policy/approvers.env")`.
  - `test_no_owner_literals` — `grep -rn "ai-prosto\|andrei-shtanakov" governance/{ops,acceptance_provenance,policy_sources,policy_rule,act_premerge,act_status}.py`
    empty (history-reference comments are allowed only without quoted literals; test searches for
    `"ai-prosto"` and `'ai-prosto'`).
- [ ] **Step 2:** FAIL.
- [ ] **Step 3: Implement.** Loader is called inside functions, not on module import.
- [ ] **Step 4:** **full** `uv run pytest -q` → PASS (strict regression).
- [ ] **Step 5:** commit `feat(governance): agent/human/policy from darkfactory config`. If the PR
  touches `policy_rule.py` or `act_*` (harness) — merged by owner; otherwise agent with
  `--authority-override 'darkfactory-config plan 1 (D7)'`. Split so that harness files
  (`policy_rule.py`, `act_premerge.py`, `act_status.py`) go in the PR for Tasks 2–3, and
  `ops.py`, `acceptance_provenance.py`, `policy_sources.py`, `sandbox.py` — in a separate agent PR.

### Task 5: config on owner hosts and "no hardcoded accounts" guard

**Files:**
- Create: `templates/darkfactory/config.strict.example.toml` (owner values as example;
  template not read by code)
- Create: `tests/test_no_owner_identities.py`
- Modify: `README.md` — section "DarkFactory Config (`config.toml`)": path, keys, modes,
  env priority, path restriction in strict
- VPS: on 07.11 `grep -rln "review-pr.sh\|REVIEW_GH\|governance.ops" deploy/` is empty — VPS
  services do not call this code; repeat grep before merging PR B, if found — deploy config to VPS too

**Interfaces:** Consumes: everything above.

- [ ] **Step 1:** `test_no_owner_identities` — over `git ls-files '*.py' '*.sh'` outside `tests/`,
  `docs/`, `df/`, `contracts/steward-actor-policy/`, `templates/`: no literals `"ai-prosto"`,
  `'ai-prosto'`, `andrei-shtanakov/approval-policy`. Exceptions list — explicit in the test with a
  reason for each (e.g. `attest-vendor.sh` marker `ai-prosto-vendor-attestation` —
  protocol name).
- [ ] **Step 2:** FAIL → remove remaining literals found by the test, or add to exceptions with
  reason.
- [ ] **Step 3:** owner places `~/.config/darkfactory/config.toml` (copy of the example) on Mac
  (and VPS, if the grep above found something) **before** merging PR Tasks 2–3 (otherwise their pipeline
  will stall with "no config"). Verification:
  `python3 -I governance/df_config.py get accounts.agent` → `ai-prosto` on each host.
- [ ] **Step 4:** full `uv run pytest -q`; `sh review-pr.sh devtools <any open PR> --dry-run`
  prints profile from config (no paid call: stop at the header — flag or interrupt
  before the kit, per `review-pr.sh --help`).
- [ ] **Step 5:** commit `test+docs: no owner identities in code; config README`; PR by agent
  (with flag if touching authority-root).

## PR and merge order

| PR | Tasks | Merge |
|---|---|---|
| A | Task 1 | owner |
| B | Task 2 + Task 3 + harness part of Task 4 | owner (before merge — config on hosts, Task 5 Step 3) |
| C | non-harness part of Task 4 | agent, `--authority-override` |
| D | Task 5 | agent (flag if needed) |
