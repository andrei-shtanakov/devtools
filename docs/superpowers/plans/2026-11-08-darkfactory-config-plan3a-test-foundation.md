# DarkFactory config — plan 3a: test mode foundation and brief stop with single account

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** in `mode = "test"` a brief is approved by a single GitHub account: the approver is
`accounts.human` from config, no policy repo is needed; the mode is recorded in the run journal,
any active entry refuses on a mode change; discovery reads the same config via
a vendored pinned copy of the loader.

**Precise outcome (codex review 354de7d):** a signed brief on a **prepared** repo whose target
branch rules do not require an external review. An arbitrary colleague's repo and a fully automatic
pass — plans 3b/3c/4. "No network" — only policy reading; PR facts (merge, merger, files) are
still verified via GitHub.

**Architecture:** a single point — "synthetic test policy": in `test` `policy_rule.policy_source()`
returns service coordinates, and the facts layer (`brief_facts`) answers them with the version and
content from config (`AUTHORIZED_APPROVER_ACCOUNTS=<accounts.human>`), without going to the network
for the policy. Brief machinery (pin in proposal, `read_act`, `check_policy`, `human-merge.sh`)
works without branching; the only test branch — a clear failure on approver change. `strict` has
no behavioral change in any line.

**Tech Stack:** Python 3.12 (uv), POSIX sh, pytest; discovery — Python 3.12, uv.

**Spec:** `docs/superpowers/specs/2026-11-07-darkfactory-config-design.md` (§5.1 loader in
discovery, §5.3 §2 "approver from config", §5.3 paragraph 1 "mode in journal", §7 stage 3).
Plan 2: `docs/superpowers/plans/2026-11-08-darkfactory-config-plan2.md`.

## Plan 3 breakdown (implementer, 08.11)

Stage 3 of the design (§5.3) by survey — ~25 places in devtools, discovery and pipeline; one plan
would be a wall. Three plans, each with a verifiable outcome:

- **3a (this one):** mode foundation (loader is self-contained, mode in journal, banner),
  approver from config, discovery reads config; TODO plan 3 at fixture. Outcome: a run in
  `test` reaches a signed brief with one account.
- **3b:** authoring without sandbox, user target list (manifest optional in
  `test`), harness from `[harness]` in all roles (authoring, `review-pr.sh`, kit).
- **3c:** review as comment + verdict in journal, automatic waves (human act and actor class — named
  skips), automatic task approval and `spec-runner run`,
  `accept-pr` without merge.

`dfl`/install/README — plan 4.

## Plan decisions (implementer, 08.11)

- **Test policy — synthetic, not branching per call site.** Coordinates
  `("darkfactory-config", "test", "accounts.human")`; content
  `AUTHORIZED_APPROVER_ACCOUNTS=<accounts.human>\n`; version — first 40 hex chars of sha256 of content
  (a version identifier, not a security measure: config is human data). Synthetic source knows
  only the current version, no history.
- **Approver change in test (codex review 354de7d, §2):** contract — "approver changed —
  make a new brief proposal (`brief-propose`), new run if needed".
  Old pin after change is unknown; instead of generic `not_policy_version` — named failure
  `test_approver_changed`: "approver in config changed since brief proposal — make a new
  proposal (brief-propose), new run if needed". No re-confirmation by comment and no
  version history in test.
- **Single login — single rule in both repos (codex review 354de7d, §3):** loader validates
  `accounts.human` and `accounts.agent` as a single GitHub login
  (`^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$`) in both modes; `"alice,bob"`,
  spaces, empty string → `ConfigError` with key. discovery gets the same rule via a verbatim
  copy of the loader; shared local test devtools → discovery — Task 8.
- **In `test` the `[policy]` table is not used and not checked against SSOT** (no policy repo
  needed, §5.3 §2). The env ban for `AUTHORIZED_APPROVER_ACCOUNTS` stays in both modes.
- **Loader is self-contained (stdlib only)** so discovery can vendor it verbatim:
  `config_home` moves to `df_config.py` (`act_settings` re-exports it), the strict directory
  list becomes constant `STRICT_GH_DIRS` in `df_config.py`, equality with `secret_dirs.SECRET_DIRS`
  is pinned by a test; the importlib package-loading block is removed.
- **discovery without a config file behaves as today** (like `policy_rule` in devtools:
  `lexists` absent → strict via SSOT); broken config or dangling symlink → `PolicyRefused`.
- **Run mode:** `RunState.mode` defaults to `"strict"` (old `run.json` — strict).
  Check — on **every active entry** before any action (codex review 354de7d, §1):
  `runner.resume`, `advance`, `reopen`, `verify` (creates child run, S8, issue — not
  read-only), `spec_loop._dispatch`, `brief_tools propose` and `approve` (load the run themselves,
  bypassing `resume`). Child run from `verify` inherits the parent's mode. No check — only
  `status`. Implementer greps `rs.load(`/`run_state.load(` over `governance/` to verify there are
  no other active entries and lists them in the report.
- **Banner:** `df_config.TEST_RELAXATIONS` — a tuple of what is actually disabled; in 3a — one
  line about policy; 3b/3c add their own. Banner does not promise what is not done yet.
- **TODO plan 3 at fixture:** logins in `gen_discovery_approval_fixture.py` — data of the signed
  fixture (bytes signed by real discovery), not pipeline accounts: the guard exception
  stays with this reason; the generator writes its own temporary strict config so it still works
  after discovery starts reading config.

## Global Constraints

- Owner's `strict` — no regressions: existing tests stay green; without config file the
  behavior of devtools and discovery is as today.
- `test` is enabled only by explicit `mode = "test"`; owner values — neither defaults nor
  fallbacks.
- Exit codes: 2 — configuration/arguments; config errors begin with "DarkFactory config: ".
- Tests — foreground only. The only permitted failure in a worktree —
  `test_create_call_dir_for_devtools_itself_as_target` (`.git` is a file); final run —
  in the main checkout.
- Lines ≤ 88, ruff + pyrefly clean (in both repos).
- Polyrepo: discovery changes — separate PR in discovery, from its checkout; devtools does not
  edit discovery and vice versa.

## Review Focus

1. Owner config (`strict`) and no config: `policy_source()` = SSOT, `run.json` without
   `mode` field reads as strict, discovery `allowlist` goes to forge as today.
2. Config switched `strict → test` (or reverse) between `start` and `resume` — named
   failure, exit 2, run does not advance.
3. `test` with a `[policy]` set that diverges from SSOT — not a failure (not used).
4. `test`: `accounts.human` changed after `brief-propose` — `brief-approve` fails with
   `test_approver_changed` and advice to propose again, does not sign.
5. discovery: dangling symlink `config.toml` — failure, not "no config".

---

### Task 1: self-contained loader, harness keys, banner (devtools, harness)

**Files:**
- Modify: `governance/df_config.py`, `governance/act_settings.py`
- Test: `tests/test_df_config.py`, `tests/test_act_settings.py`, `tests/test_harness_trust.py`

**Interfaces:**
- Produces: `df_config.config_home(env: Mapping[str, str]) -> Path` (moved; same rule);
  `act_settings.config_home` — same object (re-export).
- Produces: `df_config.STRICT_GH_DIRS: tuple[str, ...]`.
- Produces: `_GETTERS` with `harness.author`, `harness.model`.
- Produces: `df_config.TEST_RELAXATIONS: tuple[str, ...]` =
  `("approval policy repo not used: approver is accounts.human",)`;
  `df_config.test_banner(cfg: DfConfig) -> str | None` — `None` in strict, otherwise
  `"test mode: disabled — " + "; ".join(TEST_RELAXATIONS)`.

- [ ] **Step 1: tests.**
  - `test_df_config_imports_stdlib_only`: module AST — no `governance.*` imports.
  - `test_strict_gh_dirs_match_sandbox`: `df_config.STRICT_GH_DIRS == secret_dirs.SECRET_DIRS`.
  - `test_act_settings_config_home_is_df_config`: `act_settings.config_home is df_config.config_home`.
  - `test_get_harness_keys`: CLI `get harness.author` → `claude`, `get harness.model` → model
    from config.
  - `test_banner_none_in_strict`, `test_banner_lists_relaxations_in_test`.
  - `test_login_must_be_single_github_login` (parametrize: `"alice,bob"`, `"alice bob"`,
    `" alice"`, `""`, `"-alice"`, `"alice-"`, `"a--b"`, 40 characters; for `accounts.human` and
    `accounts.agent`, in both modes) → `ConfigError` with key; `"ai-prosto"`,
    `"andrei-shtanakov"`, `"a1-b2"`, 39 characters — pass.
  - CLI `python3 -I governance/df_config.py get mode` from a foreign cwd — works (without
    package loading via path).
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** implement; remove the `importlib` package-loading block; docstring — "stdlib imports
  only". Chain `tests/harness_trust.py`/authority-root: if df_config import lists are pinned there —
  update them.
- [ ] **Step 4:** PASS; plus `tests/test_df_config*.py`, `tests/test_act_*.py`,
  `tests/test_author_sandbox_invariant.py`, `tests/test_harness_trust.py`,
  `tests/test_merge_pr.py`, `tests/test_human_merge*.py`.
- [ ] **Step 5:** commit `refactor(config): df_config is stdlib-only; harness keys; test banner`.

### Task 2: mode in run journal (devtools)

**Files:**
- Modify: `governance/run_state.py` (`RunState`, `new_run`, validator), `governance/runner.py`
  (`start`, `resume`, `advance`, `reopen`, `verify` + child run), `governance/spec_loop.py`
  (banner on start, `_dispatch`), `governance/brief_tools.py` (`propose`, `approve`)
- Test: `tests/test_governance_run_state.py`, `tests/test_governance_runner.py`

**Interfaces:**
- Consumes: `df_config.load()`, `df_config.test_banner`.
- Produces: `RunState.mode: str = "strict"` (last field); `run_state.validate_mode(mode: str) -> None`
  (`ValueError` on non-`strict|test`); `new_run(..., mode: str)`.
- Produces: `runner.mode_refusal(state: RunState) -> str | None` —
  `"DarkFactory config: config mode {cfg} ≠ run mode {run} ({run_id}) — start a new run"`.

- [ ] **Step 1: tests.**
  - `test_run_json_without_mode_loads_strict` (old `run.json` without field).
  - `test_start_records_config_mode` (`test` config → `run.json["mode"] == "test"`).
  - `test_resume_refuses_mode_mismatch` (parametrize strict→test and test→strict;
    also `advance`, `reopen`, `verify`, `brief_tools propose`, `brief_tools approve`): exit 2,
    refusal text, `run.json` unchanged, no side effects (fake ops not called).
  - `test_verify_child_inherits_parent_mode`.
  - `test_resume_same_mode_proceeds`.
  - `test_banner_printed_on_start_and_resume_in_test` (stderr contains `test mode:`), in strict
    — not printed.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** implement; check — immediately after `load(run_id)`, before any action.
- [ ] **Step 4:** PASS; plus `tests/test_governance_spec_loop.py`.
- [ ] **Step 5:** commit `feat(runner): record config mode in run.json; refuse resume on mismatch`.

### Task 3: synthetic test policy (devtools, harness)

**Files:**
- Modify: `governance/policy_rule.py`, `governance/brief_facts.py` (actual
  `policy_version_fact`, `policy_version_fact_at`, `repo_file_fact`)
- Test: `tests/test_policy_rule_source.py` (new, if no suitable one exists), `tests/test_governance_ops_brief_facts.py`, `tests/test_brief_tools.py`

**Interfaces:**
- Produces: `policy_rule.TEST_POLICY_SOURCE = ("darkfactory-config", "test", "accounts.human")`.
- Produces: `policy_rule.TestPolicy(sha: str, content: str)` (frozen dataclass);
  `policy_rule.test_policy() -> TestPolicy | None` — `None` if no config file or
  `mode == "strict"`; broken config → `RuntimeError` (like `policy_source`).
- Changes: `policy_source()` in `test` → `TEST_POLICY_SOURCE` (SSOT and `[policy]` not read).
- Changes: in `brief_facts` for `TEST_POLICY_SOURCE` coordinates: version → `FOUND(sha)`;
  `…_at(sha)` → `FOUND(sha == current)`; `repo_file_fact(repo, sha, path)` → `FOUND(content)`
  when sha matches, otherwise `ABSENT`. No `gh` calls. For other coordinates — as today.

- [ ] **Step 1: tests.**
  - `test_policy_source_strict_and_no_config_unchanged` (Review Focus 1).
  - `test_policy_source_test_mode_ignores_policy_table` (`[policy]` ≠ SSOT → no failure,
    Review Focus 3).
  - `test_test_policy_sha_is_content_digest`: `sha == sha256(content)[:40]`, 40 hex.
  - `test_brief_facts_test_coords_never_call_gh` (stub `gh` raises on call).
  - `test_brief_facts_test_coords_other_sha_absent`.
  - End-to-end on fake forge (pattern from `tests/test_brief_tools.py`): `test` config
    `human = agent = "alice"` → `propose` pins sha of synthetic policy → PR merged by
    `alice` → `approve` passes `read_act` + `check_policy`; merged by `bob` →
    `merger_not_in_act_policy`; `accounts.human` changed to `carol` after `propose` →
    `test_approver_changed` with decision text (Review Focus 4) — both in `brief_provenance.read_act`
    and in pin check `brief_tools approve`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** implement; `test_approver_changed` failure — only for `TEST_POLICY_SOURCE`
  coordinates when pin ≠ current version. `approval_facts.policy_snapshot` — do not touch, it reads
  through the same facts. `acceptance_provenance` (own `policy_file`/`policy_on_ref`) — outside 3a (plan 3c).
- [ ] **Step 4:** PASS; plus `tests/test_governance_approval_facts.py`, `tests/test_brief_*.py`,
  `tests/test_human_merge*.py`, `tests/test_harness_trust.py`.
- [ ] **Step 5:** commit `feat(policy): synthetic approval policy from config in test mode`.

### Task 4: `human-merge.sh` with single account in test (devtools, harness)

**Files:**
- Modify: `human-merge.sh`
- Test: `tests/test_human_merge*.py`

**Interfaces:**
- Consumes: `df_cfg mode`, `df_cfg accounts.human`; Task 3 (`brief_merge_check` goes through
  `brief_facts` — synthetic policy works without changes to the checker).

- [ ] **Step 1: tests.**
  - `test`: `human_gh_config_dir == agent_gh_config_dir` — not a failure; in `strict` — failure
    as today.
  - `test`: profile login == `accounts.human` → merge; ≠ → exit 3 "… is not accounts.human"; no
    policy repo reads (GraphQL) — stub `gh` log.
  - `test` and `strict`: set `AUTHORIZED_APPROVER_ACCOUNTS` → exit 3 as today.
  - `brief/*` in `test` — `brief_merge_check` is called and passes on synthetic policy.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** implement the branch on `df_cfg mode`; strict path byte-for-byte unchanged.
- [ ] **Step 4:** PASS; `tests/test_harness_trust.py`.
- [ ] **Step 5:** commit `feat(human-merge): one account in test mode (approver = accounts.human)`.

### Task 5: TODO plan 3 at discovery fixture (devtools)

**Files:**
- Modify: `tools/gen_discovery_approval_fixture.py`, `tests/test_no_owner_identities.py`

- [ ] **Step 1:** generator, before `cli.main`, sets `XDG_CONFIG_HOME` to a temporary directory
  with a strict config (`human = HUMAN`, agent — neutral `fixture-agent`, `[policy]` =
  `POLICY_REPO`/`main`/`policy/approvers.env`, `workspace.root` — tmp, `[harness]`); TOML —
  as a string inside the generator (it runs in the discovery venv, importing devtools tests is not possible).
- [ ] **Step 2:** in the guard the exception reason for the generator: "data of the signed fixture
  (bytes signed by real discovery at the pin), not pipeline accounts"; no "TODO plan 3" text.
- [ ] **Step 3:** `tests/test_no_owner_identities.py`, fixture tests T40 — PASS; fixture bytes
  do not change.
- [ ] **Step 4:** commit `chore(fixture): discovery approval generator runs with its own config`.

## PR 1 (devtools)

`feat/df-config-3a`: Tasks 1–5. Merged by owner (harness: `df_config.py`, `policy_rule.py`,
`brief_facts.py`, `human-merge.sh`, `act_settings.py`). The `--authority-override` flag is not needed.

---

### Task 6: vendored loader copy in discovery (discovery repo, after PR 1 is merged)

Work — in discovery checkout (`../discovery`), own branch `feat/df-config-vendor`.

**Files:**
- Create: `src/discovery/darkfactory/__init__.py`, `src/discovery/darkfactory/df_config.py`
  (bytes of `governance/df_config.py` from devtools at PR 1 merge commit),
  `src/discovery/darkfactory/PINNED.txt` (format like `src/discovery/contract/PINNED.txt`:
  `upstream:`, `commit:`, line `df_config.py <sha256>`)
- Create: `tools/check_df_config_vendor.py` — modes `consistency|provenance|drift` using functions
  from `tools/check_vendor.py` (import, not a copy of the network layer); upstream
  `andrei-shtanakov/devtools`, path `governance/df_config.py`
- Modify: `.github/workflows/vendor-integrity.yml` (consistency + provenance),
  `.github/workflows/vendor-drift.yml` (drift), `pyproject.toml` (ruff `extend-exclude` for the copy)
- Create: `tests/conftest.py` — autouse fixture: `XDG_CONFIG_HOME` → tmp with strict config;
  marker `no_df_config` — empty directory
- Test: `tests/test_df_config_vendor.py` (following the pattern of `tests/test_vendored_copy.py`)

- [ ] **Step 1:** tests: sha of copy = pin; changing a byte in the copy → `consistency` exit 1; copy
  imports as `discovery.darkfactory.df_config` and loads strict config from fixture.
- [ ] **Step 2:** FAIL → copy bytes, pin, tool, CI → PASS (`uv run pytest`,
  ruff, pyrefly).
- [ ] **Step 3:** commit `feat: vendor DarkFactory config loader (pinned devtools copy)`.

### Task 7: approver from config in discovery

**Files:**
- Modify: `src/discovery/policy.py` (`allowlist`)
- Test: `tests/test_policy.py`, `tests/test_approve_cli.py`

**Interfaces:**
- Consumes: `discovery.darkfactory.df_config.load`, `.config_path`, `.ConfigError`.
- Changes: `allowlist(forge)`: (1) env refusal — as today; (2) no config file
  (`not os.path.lexists`) → as today; (3) `ConfigError` → `PolicyRefused("DarkFactory
  config: …")`; (4) `mode == "test"` → `frozenset({cfg.accounts.human})` without calling forge
  or `source()`; (5) strict → as today.

- [ ] **Step 1: tests.** `test_allowlist_test_mode_is_config_human` (forge raises on call);
  `test_allowlist_no_config_reads_forge`; `test_allowlist_dangling_symlink_refused`
  (Review Focus 5); `test_allowlist_broken_config_refused`; `test_allowlist_env_still_refused_in_test`;
  `approve` CLI in test: merger `alice` = `accounts.human` → signed, `bob` →
  `APPROVER_NOT_AUTHORIZED`.
- [ ] **Step 2:** FAIL → implement → PASS (full `uv run pytest`, ruff, pyrefly).
- [ ] **Step 3:** commit `feat(policy): approver from DarkFactory config in test mode`.

## PR 2 (discovery)

`feat/df-config-vendor`: Tasks 6–7. Per `discovery/CLAUDE.md` — merged by agent after review
(`authority-guard: false`); review — terminal, budget 1 full + 1 targeted.

---

### Task 8: shared local test devtools → discovery (devtools, after PR 2 is merged)

**Files:**
- Create: `tests/test_discovery_test_mode_local.py`

- [ ] **Step 1:** test is skipped (`skip` with reason) if `workspace_dir("discovery")` is absent
  or has no `src/discovery/darkfactory/df_config.py` (CI without neighbours). Otherwise:
  - bytes of vendored copy == `governance/df_config.py` (same pin);
  - `test` config `human = agent = "alice"`: devtools `policy_rule.test_policy()` gives set
    `{alice}`; in discovery venv (`uv run --frozen --project <discovery> python -I -c …`,
    `cli.build_forge` replaced with fake forge, as in `tools/gen_discovery_approval_fixture.py`)
    `discovery approve` with merger `alice` signs, with `bob` — `APPROVER_NOT_AUTHORIZED`;
  - config `human = "alice,bob"`: both devtools `df_config.load()` and discovery `allowlist` —
    fail "DarkFactory config: … accounts.human".
- [ ] **Step 2:** run locally (in main checkout with discovery neighbour) — PASS; report
  contains the run output.
- [ ] **Step 3:** commit `test: local devtools→discovery test-mode parity`.

## PR 3 (devtools)

`test/df-config-3a-parity`: Task 8 (`tests/` only). Merged by agent after review.
