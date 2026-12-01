# DarkFactory config — plan 3b: authoring without sandbox, user target list, harness from config

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** in `mode = "test"` the pipeline authors nodes using the user's regular `claude` process
(no `sandbox-exec`, admission, or keychain), takes targets from a user target list next to the
config (fleet manifest is optional) and uses the harness and model from `[harness]` in config
in all roles (authoring, disputatio, edge-check, `review-pr.sh` → kit).

**Precise outcome:** on a colleague's machine without a fleet manifest and without a sandbox a run in `test`
reaches bundle nodes written by `claude`, on repos from `targets.toml`. Target registration via
the launch command (`dfl run`), review as comment, and automatic waves are done in plans 3c/4.
`strict` has no behavioral change in any line.

**Architecture:** mode is read from config at the decision point (like `policy_rule`): no config
file — `strict` behavior as today; file exists but broken — fail with the file name.
Authoring: same boundary `author_launch.launch_author`, same call directory, one node file transfer
and transcript; in `test` only the sandbox, probe, admission, and keychain token are skipped. Targets:
new module `governance/user_targets.py` (read/register from
`<canonical config dir>/targets.toml`), `spec_loop` reads it only in `test`, last, after manifest
and acceptance list.

**Tech Stack:** Python 3.12 (uv), POSIX sh, pytest.

**Spec:** `docs/superpowers/specs/2026-11-07-darkfactory-config-design.md` — §5.3 §4 (no
sandbox), §5 (target list, clone path from record), §9 (Claude in all roles); §5.8 (bypass flag
and D10). Plan 3a: `docs/superpowers/plans/2026-11-08-darkfactory-config-plan3a-test-foundation.md`.

## Implementer decisions (verify with owner)

1. **`[harness]` is active only in `test`.** In `strict` the order is unchanged: env
   `<P>_HARNESS`/`<P>_MODEL` > `~/.config/ai-prosto/harness.env` > hardcoded codex. Otherwise
   config would silently override the owner's harness choice (sandbox §13 decision: "no automatic
   replacement"). In `test`: env > `[harness]`; `harness.env` is not read (owner machine file,
   colleague doesn't have it). Cost of error: if the owner wants `[harness]` in `strict` too — one
   line of condition.
2. **Single harness for all roles:** `[harness].author`/`.model` — for both `AUTHOR` and `REVIEW`
   (one Claude subscription, §5.3 §9). No separate reviewer keys.
3. **Edge-check** always uses `claude`; in `test` the model is `[harness].model` if
   `[harness].author == "claude"`, otherwise the previous `DEFAULT_MODEL`.
4. **Authoring in `test` supports only `claude`** (argv is claude-specific); any other
   `[harness].author` — fail at the boundary with the key name.
5. **Targets file** — `canonical_config_path().parent / "targets.toml"` (same anchor as
   test mode: substituting `XDG_CONFIG_HOME` does not redirect the target). The agent does not
   write it, except for explicit user registration (`python -m governance.user_targets add`).
6. **`accept_pr.py:415`** (`workspace_dir(args.repo)`) is not touched — its test mode (without merge)
   is reworked in 3c, where the clone path from `targets.toml` is handled too.

## Global Constraints

- `strict`: existing tests stay green without changing expectations; behavior when config file is
  absent — as today (marker `no_df_config`).
- Mode — only via `df_config.load().mode`; config file absent (`os.path.lexists` is false) —
  treat as `strict`; present but `ConfigError` — fail "DarkFactory config: <error>".
- No new process spawn sites outside the protected chain: a plain `claude` launch goes
  through the existing `author_launch._run_agent` (`tests/test_author_sandbox_invariant.py`
  stays green without changes to `spawn-sites.toml`).
- Banner text (`df_config.TEST_RELAXATIONS`) is changed only in PR B — after PR A's behavior is
  merged (banner does not promise what is not done yet).
- Path classification: `governance/author_launch*`, `tests/test_governance_sandbox*` — authority-root
  (not harness) → PR A merged by agent with `--authority-override '<reason>'`; `review-pr.sh`,
  `governance/df_config*` — harness → PR B merged by owner (D10).
- `tests/df_config_fixture.write_config` defaults to writing `mode="test"` — a test that cares
  about the previous harness choice (codex default) must pass `mode="strict"` explicitly.
- Lines ≤ 88, ruff + pyrefly (pyrefly in worktree — on rsync copy), docstring for public functions.

## Review Focus

1. `[harness].author = "codex"` in `test` → authoring fails before the call directory is created with text
   naming `harness.author` (Task 2).
2. `claude` not in `PATH` → fail before call directory creation, bundle untouched (Task 2).
3. `targets.toml` record whose `path` points to a clone with a different origin → previous failure
   "origin mismatch" with a hint about `targets.toml` (Task 4).
4. Repo in both manifest and `targets.toml` → manifest wins; in `strict` `targets.toml` is not
   read even if it exists and is broken (Task 4).
5. `AUTHOR_HARNESS=codex` in env with `test` config `claude` → codex without config model
   (model is bound to the layer) (Task 1).

---

## PR A (devtools, agent with `--authority-override`): Tasks 1–4

Branch `feat/df-config-3b`.

### Task 1: harness and model from `[harness]` in `test`

**Files:**
- Modify: `governance/author_launch.py` (`harness_for`)
- Modify: `governance/ops.py` (`RealOps.edge_check_level`, ~2408)
- Test: `tests/test_governance_sandbox.py` (or adjacent test for `harness_for`, if already covered), `tests/test_governance_edge_check_coordinator.py`

**Interfaces:**
- Produces: `author_launch.config_mode() -> str` — `"strict"` if no config file,
  otherwise `df_config.load().mode` (`ConfigError` propagates).
- Produces: `harness_for(prefix)` — in `test`: env `<P>_HARNESS` (model only from env
  `<P>_MODEL`), otherwise `(cfg.author_harness, cfg.author_model)`; `harness.env` not read.
  `strict` — unchanged. `ConfigError` propagates; `check_config` converts it to
  string `"DarkFactory config: …"`, `ops.disp_agent` — to `ValueError` with the same text.
- Produces: `ops.edge_check_model() -> str` — per decision 3.

- [ ] **Step 1: tests.** `test_harness_for_test_mode_reads_config` (test config
  `author="claude", model="m-x"` → `harness_for("AUTHOR") == harness_for("REVIEW") ==
  ("claude", "m-x")`, while existing `harness.env` with `AUTHOR_HARNESS=codex`
  is ignored); `test_harness_for_test_env_overrides_without_model` (env
  `AUTHOR_HARNESS=codex` → `("codex", "")`); `test_harness_for_strict_unchanged` (strict config
  + `harness.env` claude → claude from file; no file → `("codex", "")`);
  `@pytest.mark.no_df_config test_harness_for_no_config_is_strict`;
  `test_check_config_broken_config_named` (broken config → string starts with
  `"DarkFactory config: "`); `test_edge_check_model_from_config_in_test` (test + claude →
  `"m-x"`; test + codex → `coordinator.DEFAULT_MODEL`; strict → `DEFAULT_MODEL`).
- [ ] **Step 2:** run — FAIL.
- [ ] **Step 3:** implement; `RealOps.edge_check_level` passes `model=edge_check_model()` to `run_level`.
- [ ] **Step 4:** `uv run pytest tests/test_governance_sandbox.py tests/test_governance_edge_check_coordinator.py tests/test_governance_ops*.py -q` — PASS.
- [ ] **Step 5:** commit `feat(harness): [harness] from the DarkFactory config in test mode`.

### Task 2: authoring without sandbox in `test`

**Files:**
- Modify: `governance/author_launch.py` (`launch_author`, `_preflight`, `_launch_in`)
- Test: `tests/test_governance_sandbox.py` (same location as `launch_author` tests with mocked `_run_agent`/`_os_name`)

**Interfaces:**
- Consumes: `config_mode()`, `harness_for("AUTHOR")` (Task 1).
- Produces: `PLAIN_HARNESS_REFUSAL` — refusal text for non-claude in `test`:
  `"test mode: authoring supports only harness.author = \"claude\" (currently {harness!r})"`.
- Produces: `plain_env(call: sandbox.CallDir) -> dict[str, str]` — `agent_env()` +
  `TMPDIR`/`CLAUDE_CODE_TMPDIR`/`TMPPREFIX` for the call directory; without `CLAUDE_CONFIG_DIR` and
  `CLAUDE_CODE_OAUTH_TOKEN` (claude entry — user's own).

`test` behavior: `_preflight` does not check OS, `sandbox-exec`, nesting, admission, or keychain;
binary — `os.path.realpath(shutil.which("claude"))`, missing — fail `"claude not found in PATH"`;
checks for `run_dir`, git directories of target, and `bundle_dir` — same as in `strict`; `_Ready.token = ""`.
`_launch_in` in `test` does not render profile, does not probe, does not write `settings.json`;
argv — `author_argv(binary, model, prompt)` without `sandbox-exec -f`; env — `plain_env`. Call
directory, `_save_transcript`, timeout, `_transfer`, and cleanup of empty directories — the same.

- [ ] **Step 1: tests.** `test_test_mode_launches_without_sandbox` (mocked
  `_run_agent` receives argv, `argv[0]` — claude path, no `sandbox-exec`; env without
  `CLAUDE_CONFIG_DIR`/`CLAUDE_CODE_OAUTH_TOKEN`; `author_claude_token`, `admission_check`,
  `run_probe` not called — mock raises AssertionError; node transferred to bundle);
  `test_test_mode_runs_off_darwin` (`_os_name` → `"linux"`, launch succeeded);
  `test_test_mode_non_claude_refused` (`[harness].author="codex"` → `REFUSED`,
  `reason == PLAIN_HARNESS_REFUSAL.format(...)`, call directory not created);
  `test_test_mode_claude_missing_refused` (`shutil.which` → None → fail, bundle not created);
  `test_strict_still_requires_sandbox` (strict + `_os_name` linux → previous macOS failure).
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** `uv run pytest tests/test_governance_sandbox.py tests/test_author_sandbox_invariant.py -q` — PASS.
- [ ] **Step 5:** commit `feat(author): plain claude author call in test mode (no sandbox)`.

### Task 3: user target list `governance/user_targets.py`

**Files:**
- Create: `governance/user_targets.py`
- Test: `tests/test_governance_user_targets.py`

**Interfaces:**
- Produces: `SCHEMA = "darkfactory-targets/v1"`; `targets_path() -> Path` =
  `df_config.canonical_config_path().parent / "targets.toml"`.
- Produces: `@dataclass(frozen=True) UserTarget(repo: str, path: Path, repo_url: str)`.
- Produces: `class TargetsError(RuntimeError)`; `load() -> dict[str, UserTarget]` (missing
  file — `{}`); `lookup(repo: str) -> UserTarget | None`;
  `register(target_dir: Path) -> UserTarget`; `main(argv: list[str]) -> int`
  (`add [<dir>]` — default cwd, prints `repo path repo_url`; `list`); exit 0/2.

File format:

```toml
schema = "darkfactory-targets/v1"

[targets.my-repo]
path = "/Users/me/src/my-repo"
repo_url = "git@github.com:me/my-repo.git"
```

`load` rules: `schema` required and equal to `SCHEMA`; table key — `run_state.validate_id_component(label="repo")`;
`path` absolute, directory exists; `repo_url` parsed by `spec_loop.repo_slug_from_url`
(import without cycle — extract parsing into `user_targets` and reuse in `spec_loop` if needed);
unknown key, non-TOML — `TargetsError` with file path and key.
`register`: `repo` = git top-level name (`git -C <dir> rev-parse --show-toplevel`, basename),
`path` — realpath of top-level, `repo_url` — `git remote get-url origin`; same record — idempotent;
same `repo` with different `path`/`repo_url` — `TargetsError` ("already registered … — edit the file manually");
write is atomic (temp file + `os.replace`), directory is created, existing records and order are preserved.

- [ ] **Step 1: tests** (canonical directory — via `use_test_real_home`):
  `test_load_missing_file_empty`, `test_load_roundtrip`, `test_load_rejects_relative_path`,
  `test_load_rejects_bad_schema`, `test_load_rejects_unknown_key`,
  `test_register_from_git_checkout` (tmp `git init` + `remote add origin`),
  `test_register_idempotent`, `test_register_conflict_refused`,
  `test_targets_path_ignores_xdg_redirect` (`XDG_CONFIG_HOME` → different directory; path — under
  canonical home), `test_cli_add_and_list`.
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** `uv run pytest tests/test_governance_user_targets.py -q` — PASS.
- [ ] **Step 5:** commit `feat(targets): user target list next to the DarkFactory config`.

### Task 4: `spec_loop` takes target from list in `test`

**Files:**
- Modify: `governance/spec_loop.py` (`RepoEntry`, `resolve_repo_entry`, manifest read ~1147, `target_dir` ~1219, `_acceptance_origin_hint`)
- Test: `tests/test_governance_spec_loop.py`

**Interfaces:**
- Consumes: `user_targets.lookup` (Task 3), `author_launch.config_mode` (Task 1) — or
  own thin wrapper over `df_config.load().mode` with the same rule "no file — strict".
- Produces: `RepoEntry.path: Path | None = None`, `source` — `"fleet" | "acceptance" | "user"`.
- Produces: `resolve_repo_entry(manifest_text, repo, targets_text, *, user: UserTarget | None = None)` —
  order: manifest → acceptance list → `user`.

Behavior: in `test` missing manifest — empty text (not a failure); other read errors —
previous failure. `user` is passed only in `test` (`user_targets.lookup(args.repo)`; `TargetsError` →
`SpecLoopError`). `target_dir` for a new run: `args.target_dir`, otherwise `entry.path` for
`source == "user"`, otherwise `workspace_root()/repo`. The "not in manifest…" message in `test`
names `targets.toml` with the registration command `python -m governance.user_targets add`.
The origin mismatch hint for `source == "user"` names the targets file.

- [ ] **Step 1: tests.** `test_test_mode_user_target_used_without_manifest` (no manifest,
  target from `targets.toml`, `target_dir == entry.path`, print "target … — from user target list");
  `test_manifest_wins_over_user_target`; `test_strict_ignores_user_targets` (strict + broken
  `targets.toml` → previous failure "not in manifest…", file not read);
  `test_strict_missing_manifest_still_refused`; `test_user_target_origin_mismatch_named`;
  `test_test_mode_unknown_repo_names_registration`.
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** `uv run pytest tests/test_governance_spec_loop.py -q` — PASS; then full `uv run pytest -q` (foreground).
- [ ] **Step 5:** commit `feat(spec-loop): target from the user list in test mode`.

**Merge PR A:** review per budget → `sh merge-pr.sh devtools <pr> --squash --delete-branch --expect-head <sha> --expect-base <base sha> --authority-override 'DarkFactory config plan 3b (D9)'`.

## PR B (devtools, merged by owner): Task 5

Branch `feat/df-config-3b-harness` from master after PR A is merged.

### Task 5: `review-pr.sh` — reviewer from `[harness]` in `test`; banner

**Files:**
- Modify: `review-pr.sh` (harness selection block, ~194–222)
- Modify: `governance/df_config.py` (`TEST_RELAXATIONS`)
- Modify: `CLAUDE.md` (lines for `review-pr.sh` and `governance/author_launch.py` in the tools table — one sentence each about test)
- Test: `tests/test_review_pr.py`, `tests/test_df_config*.py` (where banner is verified)

`review-pr.sh` behavior: only when `--harness` is absent and env `REVIEW_HARNESS` is empty —
`df_mode=$(df_cfg mode) || exit $?`; in `test`: `harness=$(df_cfg harness.author)`,
`model=${opt_model:-$(df_cfg harness.model)}`, `harness.env` not read. `strict` — previous
`cfg_harness` branch. Verdict header in `test` adds line `reviewer from [harness] config (test mode)`.

`TEST_RELAXATIONS` — add exactly two lines:
- `"authoring sandbox: claude runs as a plain user process (no sandbox-exec, admission, or keychain)"`
- `"target allowlist: target is from targets.toml next to the config, fleet manifest is optional"`

- [ ] **Step 1: tests.** `test_test_mode_reviewer_from_config` (test config `claude`/`test-model`,
  kit with harness layer → kit received `REVIEW_HARNESS=claude`, `REVIEW_MODEL=test-model`; file
  `AI_PROSTO_HARNESS_ENV` with codex ignored); `test_test_mode_flag_overrides_config`;
  `test_strict_reviewer_unchanged` (`write_config(..., mode="strict")` + harness.env claude → claude
  from file; no file → codex); existing tests that relied on codex default
  are updated to pass `mode="strict"` explicitly (expectations unchanged); banner test — three lines, in
  order: policy, sandbox, targets.
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** `uv run pytest tests/test_review_pr.py tests/test_df_config*.py tests/test_harness_trust*.py -q` — PASS; full suite.
- [ ] **Step 5:** commit `feat(review): reviewer harness from [harness] in test mode; banner lines`.

**Merge PR B:** review per budget → owner.

## PR C (discovery, agent): Task 6

### Task 6: re-pin vendored loader in discovery

**Files (in discovery):** `src/discovery/darkfactory/df_config.py`, `src/discovery/darkfactory/PINNED.txt`; if needed, discovery banner test (`tests/test_approve_cli.py::TestTestModeBanner`).

- [ ] **Step 1:** discovery worktree from master, copy of `governance/df_config.py` @ PR B merge commit, `PINNED.txt` (commit + sha256).
- [ ] **Step 2:** `uv run pytest -q`, `uv run python tools/check_df_config_vendor.py consistency|provenance|drift` — all `ok`; ruff, pyrefly.
- [ ] **Step 3:** commit `chore(darkfactory): re-pin df_config to devtools <sha> (3b banner)`; PR; review; `merge-pr.sh` (workflow files not touched → agent); then local `tests/test_discovery_test_mode_local.py` in devtools — PASS.
