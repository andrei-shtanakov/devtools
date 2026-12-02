# DarkFactory for colleagues — plan 4: install, `dfl`, repo setup, README

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a colleague clones devtools, runs `install.sh`, does `dfl init-repo` in their repo (merges its PR), then `dfl run --subject '…'` → interview → brief merge → `dfl run` → the pipeline reaches a verified code PR on its own.

**Architecture:** new package `lite/` (outside `governance/`, outside authority-root and harness): `lite/install.py` (components, config, `dfl` wrapper), `lite/dfl.py` (`run`/`status`), `lite/init_repo.py` (repo preparation PR). `dfl` calls `governance.spec_loop.main` / `governance.brief_tools.main` in-process, without `make`. In `governance/` — only the named skip "no checks (test)" in check waiting.

**Tech Stack:** Python 3.12, uv, git, gh, POSIX sh (`install.sh`), pytest (no network: fake gh, local bare repos).

**Spec:** `docs/superpowers/specs/2026-11-07-darkfactory-config-design.md` (§5.3 p.3/7, §5.5–5.7, §6, §7 stages 4–5).

## Global Constraints

- `strict` does not change: all new `governance/` behavior is enabled only when `state.mode == "test"` and `rs.mode_refusal(state) is None`; `dfl` refuses (exit code 2) if config mode is not `test`.
- Do not touch authority-root (`contracts/authority-root/v1/paths.env`) and harness (`contracts/harness-paths/v1/paths.env`) paths. If a task hits such a path — stop and record in ledger, do not edit.
- Every `subprocess.run` in `governance/` — with a literal first program from `git, gh, tmux, spec-runner, security` (invariant `tests/test_author_sandbox_invariant.py`). `uv` is called only from `lite/` and `install.sh`.
- User messages in Russian; a refusal always names the reason and next step.
- Tests offline: no GitHub calls; gh is an injectable runner/fake, "remote" repos are local bare repos.
- Ruff (88), pyrefly without errors, type hints, docstrings for public functions.
- Full set: `PYTHONPATH=<…>/steward/src uv run pytest -q -p no:cache` (~60 min); in worktree known failures are `test_runner_z14_*`.
- Skip line name — exactly `no checks (test)` (owner decision 10.11).

## Owner and executor decisions (for this plan)

- **Owner 10.11:** repos without CI in test do not stall — named skip "no checks (test)".
- **Owner 10.11:** order — plan 4, then 3c-H.
- **Executor:** removing the `--authority-override` flag (D9) — last item of plan 3c-H, not this plan: `merge-pr.sh` is harness (owner merges, D10), and 3c-H comes after plan 4, so it remains the "last PR of the work". This plan does not use the flag.
- **Executor:** `acceptance_provenance` does not change. `criteria-close` is a separate manual command after code merge, the test path (D3) does not reach it; README states that `criteria-close` is not supported in test. Cost of error: a colleague who calls `criteria-close` will get a red policy finding, not a closure.
- **Executor:** components — `discovery` and `spec-runner` (the only `workspace_dir("…")` in `governance/` is `discovery`; `spec-runner` is a binary on PATH). `disputatio` is needed only by the `strict` sandbox; `steward` comes as a uv dependency of devtools, the review kit is already vendored in `devtools/scripts/review/` (PIN steward e0ab116). devtools itself is the colleague's clone, its installer does not move it. A test guards coverage.
- **Executor:** `workspace.root` = parent of the devtools directory (README: clone into `~/darkfactory/devtools`); no `--root` flag.
- **Executor:** check skip — only when rollup is empty for `_NO_CHECKS_GRACE_POLLS = 4` consecutive polls (2 min) AND the PR head has no `.github/workflows/*.yml|*.yaml`; unreadable workflows directory is not "no checks" (normal waiting).

## Review Focus

1. A third-party check (GitHub App) appears in rollup during the wait window → normal path, no skip (test `test_late_check_within_grace_not_skipped`).
2. Repeat `install.sh` in the middle of a run → refusal before any git effect (test `test_active_run_refuses_before_any_clone`).
3. `dfl run` in a directory without a GitHub origin or not a git repo → named refusal, exit code 2 (test `test_run_non_github_origin_refused`).
4. `dfl init-repo` on a repo where branch rules require approving review (ruleset or protection), or rules cannot be read (403) → refusal without changes (tests Task 4).
5. Failure between `brief-approve` and engineer run start → repeat `dfl run` does not approve a second time, only starts engineer (test `test_brief_approved_engineer_missing_starts_engineer_only`).

---

### Task 1: named skip "no checks (test)"

**Files:**
- Modify: `governance/pr_checks.py`, `governance/ops.py` (Protocol `Ops` + `RealOps`), `governance/approve_node.py:2979` (`_await_required_checks`), `governance/runner.py:1256` (`_auto_merge_candidate`), `governance/auto_tasks.py:72` (`_checks_refusal`) and its call in `_merge_spec_pr`, `governance/accept_pr.py` (wait loop ~`:313`, `_finish_no_merge`)
- Test: `tests/test_governance_pr_checks.py` (or existing pr_checks test), `tests/test_governance_approve_node.py`, `tests/test_governance_runner.py`, `tests/test_governance_auto_tasks.py`, `tests/test_governance_accept_pr.py`, `tests/test_governance_ops.py`

**Interfaces:**
- Produces:
  - `pr_checks.NO_CHECKS_TEST = "no checks (test)"`
  - `pr_checks.no_checks(pr_facts: dict, workflows: list[str] | None) -> bool` — `True` ⇔ rollup is empty and `workflows == []`.
  - `Ops.workflow_files(self, repo_slug: str, ref: str) -> list[str] | None` — names of `*.yml`/`*.yaml` in `.github/workflows` at `ref`; HTTP 404 → `[]`; any other error or non-list → `None`. RealOps: `gh api repos/{slug}/contents/.github/workflows?ref={ref}` following the pattern of neighboring gh calls in `RealOps` (same gh profile).
  - `approve_node._NO_CHECKS_GRACE_POLLS = 4`
  - `approve_node._await_required_checks(state, ops, pr, head, *, kind="finalize-PR", on_no_checks: Callable[[str], None] | None = None) -> MergeRefusal | None` — skip is possible only when `on_no_checks is not None`, `state.mode == "test"`, `rs.mode_refusal(state) is None`; after `_NO_CHECKS_GRACE_POLLS` consecutive polls with empty rollup reads `ops.workflow_files(state.repo_slug, head)` once; `[]` → print and `on_no_checks(reason)`, return `None`, where `reason = f"{NO_CHECKS_TEST}: {kind} #{pr} has no checks and no .github/workflows at {head[:8]}"`. Moved head check — still first on each poll. Strict calls (without `on_no_checks`) do not change.
- Consumes: `NoMergeAccept` (accept_pr), `auto_tasks._merge_spec_pr(state, ops, key, pr, kind)`.

- [ ] **Step 1: predicate and Ops tests**

```python
def test_no_checks_predicate():
    assert pr_checks.no_checks({}, []) is True
    assert pr_checks.no_checks({"statusCheckRollup": []}, []) is True
    assert pr_checks.no_checks({}, None) is False
    assert pr_checks.no_checks({}, ["ci.yml"]) is False
    assert pr_checks.no_checks({"statusCheckRollup": [{"name": "x", "status": "QUEUED"}]}, []) is False
```
`test_workflow_files_404_is_empty`, `test_workflow_files_lists_yaml_only` (`["ci.yml", "a.yaml"]` from response with `README.md` and directory), `test_workflow_files_other_error_is_none` (403) — with `subprocess.run` replacement as in neighboring tests `tests/test_governance_ops.py`.

- [ ] **Step 2: wait tests (approve_node)** — fake with fact sequence, `_SLEEP` replaced:
  - `test_no_checks_skip_in_test_after_grace`: test run, rollup always empty, `workflow_files → []` → `None`; callback called exactly once, text contains `no checks (test)` and `#<pr>`; facts read `_NO_CHECKS_GRACE_POLLS`.
  - `test_no_checks_not_skipped_with_workflows` (`["ci.yml"]`) → `MergeRefusal` with `retry=True` after ceiling.
  - `test_no_checks_unreadable_workflows_fail_closed` (`None`) → `MergeRefusal(retry=True)`.
  - `test_no_checks_strict_never_skips`: strict run with callback → `MergeRefusal(retry=True)`, `workflow_files` not called.
  - `test_no_checks_without_callback_never_skips`: test run without callback → `MergeRefusal(retry=True)`.
  - `test_late_check_within_grace_not_skipped`: empty, empty, `PENDING`, `SUCCESS` → `None`, callback not called.
  - `test_head_moved_still_refused_before_skip`: head changed on second poll → "moved" refusal.

- [ ] **Step 3: caller tests**
  - runner: `test_candidate_no_checks_skip_recorded` — `state.ops[request]["checks_skip"] == NO_CHECKS_TEST`, `human_merge` called.
  - auto_tasks: `test_tasks_merge_no_checks_skip_recorded` — `state.ops["tasks-merge"]["checks_skip"] == NO_CHECKS_TEST` and kept after completion (Ruling 1 3c-3: `_complete` carries over fields).
  - accept_pr: `test_no_merge_accept_no_checks_records_skip` — `record_result` result contains `"checks": NO_CHECKS_TEST`, output line names the skip; `test_strict_accept_empty_rollup_still_stops` — without `test` empty rollup and `workflow_files → []` give stop at ceiling, `workflow_files` not called.
  - Fakes `FakeOps`/`_ChainOps`/fake accept_pr receive `workflow_files`, default `["ci.yml"]` — previous tests do not change behavior.

- [ ] **Step 4: run — FAIL** (`uv run pytest -q tests/test_governance_approve_node.py tests/test_governance_runner.py tests/test_governance_auto_tasks.py tests/test_governance_accept_pr.py tests/test_governance_ops.py -k "no_checks or workflow_files or late_check or head_moved_still"`)

- [ ] **Step 5: implement** per Interfaces. Callbacks: runner — `state.ops[request]["checks_skip"] = NO_CHECKS_TEST; save(state)`; auto_tasks — `_checks_refusal(state, ops, pr, head, kind, key)` writes the same to `state.ops[key]`. accept_pr (only when `test is not None`): in the wait loop count consecutive polls with empty rollup; after `_NO_CHECKS_GRACE_POLLS` (imported from approve_node) one call to `ops.workflow_files(repo_slug, head0)`; `[]` → checks are considered passed (mergeability is still waited), `_finish_no_merge` writes `"checks": NO_CHECKS_TEST` and prints it instead of "checks green".

- [ ] **Step 6: run affected files in full + `tests/test_author_sandbox_invariant.py` — PASS**; ruff, pyrefly.

- [ ] **Step 7: commit** `feat(governance): named skip "no checks (test)" for repos without CI`

---

### Task 2: components and `install.sh`

**Files:**
- Create: `lite/__init__.py`, `lite/components.toml`, `lite/install.py`, `install.sh`, `templates/darkfactory/config.test.example.toml`
- Test: `tests/test_lite_install.py`

**Interfaces:**
- `lite/components.toml`:
  ```toml
  schema = "darkfactory-components/v1"
  [repos.discovery]
  url = "https://github.com/andrei-shtanakov/discovery.git"
  sha = "c7961b9e13c290d30cadd2ceea946768a041de90"
  [repos.spec-runner]
  url = "https://github.com/andrei-shtanakov/spec-runner.git"
  sha = "d586fbb683158922bfd20091b6d4ed58f4583bfa"
  tool = true
  ```
- Produces (`lite/install.py`):
  - `class InstallError(Exception)`; `@dataclass(frozen=True) class Component: name: str; url: str; sha: str; tool: bool`
  - `COMPONENTS: Path` (= `lite/components.toml`); `load_components(path: Path = COMPONENTS) -> list[Component]` — schema, 40-hex `sha`, otherwise `InstallError`.
  - `TERMINAL = ("completed", "merged_unverified", "brief_ready")`; `active_runs(runs_root: Path) -> list[str]` — run_ids whose `run.json` is unreadable or `status ∉ TERMINAL`.
  - `Runner = Callable[..., subprocess.CompletedProcess]`; `sync_component(root: Path, comp: Component, run: Runner = subprocess.run) -> None` — directory absent → `git clone <url> <dir>` and `git -C <dir> checkout --detach <sha>`; present → refuse (`InstallError`) if not a git repo, `origin` ≠ `url`, `git status --porcelain` is not empty ("local changes"), HEAD is not detached ("non-standard branch"); otherwise `git fetch origin` and `checkout --detach <sha>`. Then `tool` → `uv tool install --force <dir>`, otherwise `uv sync` (`--frozen` if `uv.lock` exists).
  - `write_config(login: str, root: Path, path: Path) -> bool` — from template, if file absent (`True`); existing file is not touched (`False`).
  - `write_launcher(bin_dir: Path, devtools: Path) -> Path` — file `dfl`, mode 0o755.
  - `main(argv: list[str] | None = None) -> int` — flags `--login`, `--yes`; order: `active_runs(rs.RUNS_ROOT)` (non-empty → exit code 2, list, no git calls) → components → config at `df_config.canonical_config_path()` (existing non-`test` → warning "dfl only works in test mode") → wrapper in `~/.local/bin` (+ hint if not in `PATH`). Login without `--login`: hint from `gh api user -q .login`, with `--yes` it is used.
- `templates/darkfactory/config.test.example.toml`: `schema = "darkfactory-config/v1"`, `mode = "test"`, `[accounts]` `human = agent = "{login}"`, `human_gh_config_dir = agent_gh_config_dir = "~/.config/gh"`, `[workspace] root = "{root}"`, `[harness] author = "claude"`, `model = "claude-opus-5"`; without `[policy]`; header comment: what test is and what it disables.
- `dfl` wrapper (exact text):
  ```sh
  #!/bin/sh
  # DarkFactory (test mode) — created by install.sh; running install.sh again will overwrite.
  here=$PWD
  cd "<devtools>" || exit 2
  exec uv run --frozen --group governance python -m lite.dfl --cwd "$here" "$@"
  ```
- `install.sh` (POSIX sh, `set -eu`): `uname -s` = `Darwin`, otherwise refuse; `command -v git gh uv claude` — each missing one is named; `gh auth status` silently; `cd "$(dirname "$0")"`; `uv sync --frozen --group governance`; `exec uv run --frozen --group governance python -m lite.install "$@"`.

- [ ] **Step 1: tests** (`tests/test_lite_install.py`; "remote" repos — `git init --bare` in `tmp_path`, url `file://…`; `uv` replaced by recorder in `run`):
  - `test_components_file_pins_full_shas` — real file: names `{"discovery", "spec-runner"}`, all `sha` 40-hex, `spec-runner.tool is True`.
  - `test_components_cover_workspace_dirs` — every literal `workspace_dir("<x>")` in `governance/*.py` ∈ component names.
  - `test_fresh_clone_checks_out_pin`, `test_rerun_moves_to_new_pin` (HEAD == new sha, detached).
  - `test_dirty_clone_refused` ("local changes", checkout not called), `test_branch_clone_refused` ("non-standard branch"), `test_origin_mismatch_refused`.
  - `test_tool_component_installed_with_uv_tool`, `test_plain_component_uv_sync`.
  - `test_active_run_refuses_before_any_clone` — run.json with `status = "waiting_human_merge"` → exit code 2, recorder empty; `test_terminal_runs_not_active` (`completed`, `brief_ready`); `test_unreadable_run_counts_active`.
  - `test_existing_config_untouched` (bytes same, `False`); `test_written_config_loads_as_test` — through `use_test_real_home` from `tests/df_config_fixture.py`: `df_config.load()` → `mode == "test"`, `human == agent == login`, `workspace_root == root`.
  - `test_launcher_content_and_mode` — mode 0o755, lines `cd "<devtools>"` and `python -m lite.dfl --cwd "$here"`.
  - `test_install_sh_syntax` — `sh -n install.sh` exit code 0.
- [ ] **Step 2: FAIL** → **Step 3: implement** → **Step 4: PASS** (`uv run pytest -q tests/test_lite_install.py`), ruff, pyrefly.
- [ ] **Step 5: commit** `feat(lite): install.sh — pinned components, test config, dfl launcher`

---

### Task 3: `dfl run` and `dfl status`

**Files:**
- Create: `lite/dfl.py`
- Modify: `governance/brief_tools.py` — extract engineer command argv
- Test: `tests/test_lite_dfl.py`, `tests/test_governance_brief_tools.py` (existing printed-command test)

**Interfaces:**
- Consumes: `user_targets.register(target_dir: Path) -> UserTarget`, `run_state` (`RUNS_ROOT`, `all_run_ids`, `load`, `run_dir`), `spec_loop.main(argv) -> int`, `brief_tools.main(argv) -> int`, `RealOps().find_brief_pr_fact(slug, head_ref)` / `brief_pr_fact(slug, pr)`, `df_config.load()`, `df_config.test_banner(cfg)`, `auto_tasks` record `code-accept` (`state.ops["code-accept"]["result"]["url"]`).
- Produces:
  - `brief_tools.engineer_args(state: RunState, pr: int, stakeholder: str) -> list[str]` — argv for `spec_loop.main` (`--subject … --repo … --need --frame engineer --new-run --ws-id <ws>-eng --stakeholder … --traces-to <run_dir>/brief-approval/customer-brief.md --approval-pr <pr>`); `_engineer_command` is built from it (print unchanged).
  - `lite.dfl.main(argv: list[str] | None = None) -> int` — `--cwd <dir>` (required), subcommands `run [--subject S] [--stakeholder R]` (default `--stakeholder customer`), `status`; `init-repo` added in Task 4.
  - `lite.dfl.ENGINEER_SUFFIX = "-eng"`.
- `run` behavior (each call is idempotent, one step forward through the journal):
  1. `df_config.load()`; not `test` → "dfl only works in test mode (config.toml: mode = …)", exit code 2. Print banner.
  2. `user_targets.register(Path(cwd))`; `TargetsError` → error text, exit code 2.
  3. Customer runs for the repo (`interview.frame == "customer"`): more than one not in `completed` → refuse with list of run_ids, exit code 2.
  4. No customer run: without `--subject` → "first run: dfl run --subject '<topic>'", exit code 2; otherwise `spec_loop.main(["--subject", s, "--repo", repo, "--need", "--frame", "customer", "--stakeholder", role, "--brief-only"])`.
  5. Customer not `brief_ready` → `spec_loop.main(["--subject", subject, "--repo", repo, "--run-id", run_id])`.
  6. Customer `brief_ready`, no engineer run (`ws_id == cust.ws_id + ENGINEER_SUFFIX`): file `<run_dir>/brief-approval/customer-brief.md` exists → go straight to engineer step; otherwise `brief_tools.main(["propose", "--run", run_id])`, then brief-PR facts (`brief/<ws_id>`): not merged → "brief awaits your merge: <url> — after merge run dfl run again", exit code 0; merged → `brief_tools.main(["approve", "--run", run_id, "--pr", str(n)])`, then `spec_loop.main(brief_tools.engineer_args(cust, n, role))`.
  7. Engineer run exists: `code-accept` completed → "code PR verified: <url>; merge is yours", exit code 0, no effects; otherwise `spec_loop.main(["--subject", eng.subject, "--repo", repo, "--run-id", eng.run_id])`.
- `status`: journal only, no forge calls or effects — for each repo run: `run_id`, frame, `status`, and "next" line: `brief_ready` → "merge brief, then dfl run"; `code-accept` exists → URL; `stopped_*` → "investigate the reason above and run dfl run".
- Verified in code (spec §5.7): engineer route does not stop at brief — `brief_only` is allowed only for customer (`spec_loop.py:451`, `runner.py:2250`).

- [ ] **Step 1: tests** (`spec_loop.main`, `brief_tools.main`, forge facts, `register` — replaced by recorders; runs — `rs.new_run`/`save` in `tmp_path`, `RUNS_ROOT` replaced; test config — fixture):
  - `test_refuses_strict_config`, `test_run_non_github_origin_refused`, `test_first_run_requires_subject`.
  - `test_first_run_starts_customer_brief_only` — argv exactly as in step 4.
  - `test_customer_in_progress_resumes_by_run_id`.
  - `test_brief_ready_unmerged_proposes_and_waits` — propose called, approve not called, URL in output, exit code 0.
  - `test_brief_merged_approves_then_starts_engineer` — engineer argv == `brief_tools.engineer_args(...)`, no `--brief-only` in it.
  - `test_brief_approved_engineer_missing_starts_engineer_only` — approval file exists: neither propose nor approve.
  - `test_engineer_run_resumes`, `test_code_accepted_prints_url_no_effects`.
  - `test_two_active_customer_runs_refused`.
  - `test_status_lists_runs_no_effects`.
  - brief_tools: `test_engineer_command_built_from_args` — print unchanged.
- [ ] **Step 2: FAIL** → **Step 3: implement** → **Step 4: PASS** (`tests/test_lite_dfl.py`, `tests/test_governance_brief_tools.py`), ruff, pyrefly.
- [ ] **Step 5: commit** `feat(lite): dfl run/status — one command drives customer → brief → engineer`

---

### Task 4: `dfl init-repo`

**Files:**
- Create: `lite/init_repo.py`, `templates/darkfactory/target/spec-runner.config.yaml`
- Modify: `lite/dfl.py` (subcommand `init-repo`)
- Test: `tests/test_lite_init_repo.py`

**Interfaces:**
- Produces:
  - `TEMPLATE_FILES: tuple[tuple[str, str], ...]` — (path in devtools, path in repo): `profiles/team-exp.yaml`, `profiles/roles.yaml`, `profiles/gate-catalog.yaml`, `profiles/risk-model.yaml`, all `scripts/review/` files (8, incl. `PIN`, `prose-paths.env`), `.github/codex/review-schema.json`, `.github/codex/review-prompt.md` — to the same paths; `templates/darkfactory/target/spec-runner.config.yaml` → `spec-runner.config.yaml`.
  - `INIT_BRANCH = "darkfactory/init-repo"`, `LABEL = "human-merge-required"` (value of `brief_tools.LABEL` — import from there).
  - `Gh = Callable[[list[str]], subprocess.CompletedProcess]` (argv without `gh`).
  - `review_rules_refusal(slug: str, branch: str, gh: Gh) -> str | None`: `api --paginate repos/{slug}/rules/branches/{branch}` — rule `type == "pull_request"` with `required_approving_review_count > 0` → refuse; `api repos/{slug}/branches/{branch}/protection` — 404 with "Branch not protected" → no protection; 200 with `required_pull_request_reviews.required_approving_review_count > 0` → refuse; any other error from either → refuse "branch rules could not be read (…) — this is not 'no rules'". Refusal names the rule and states that `dfl` does not change foreign protection.
  - `conflicts(repo: Path) -> list[str]` — destination paths already existing in the working tree.
  - `init_repo(repo: Path, devtools: Path, gh: Gh, run: Runner = subprocess.run) -> int`.
- Behavior: working tree is clean and on default branch (otherwise refuse) → slug from `origin` (`user_targets.slug_from_url`) → open PR from `INIT_BRANCH` already exists → print URL, exit code 0 → branch rules → conflicts (all listed, exit code 2, nothing created) → branch, copy (bytes as in devtools, `harness-claude` 0o755), commit "DarkFactory: repo preparation (dfl init-repo)", `git push -u origin`, `gh pr create --base <default> --head INIT_BRANCH` with body: file list, "merge this PR yourself", link to colleague README → label `LABEL`: if absent in `gh label list` — `gh label create` (existing not touched) → return to default branch.
- `spec-runner.config.yaml` template: `claude_command: "claude"`, `claude_model: "sonnet"`, `skip_permissions: true`, `review_command: "claude"`, `review_model: "sonnet"`, `integration_pr: true`, `spec_governance: strict`, `execution_mode: standard`, `review_policy: required`; `commands:` block commented out with explanation "fill in your project's test/lint commands".

- [ ] **Step 1: tests** (working repo + bare-remote in `tmp_path`; `gh` — fake with response scenario):
  - `test_rules_ruleset_requires_review_refused`, `test_protection_requires_review_refused`, `test_protection_403_refused_not_none` (text contains "not \"no rules\""), `test_rules_unpaginated_error_refused`, `test_no_rules_no_protection_ok`, `test_protection_without_reviews_ok`.
  - `test_conflicts_listed_nothing_created` — `profiles/team-exp.yaml` and `spec-runner.config.yaml` exist: both named, no branch, no commits.
  - `test_happy_path_pushes_branch_and_opens_pr` — in bare-remote branch `INIT_BRANCH` with files, bytes == devtools sources, `harness-claude` is executable; `pr create` called with `--base`; afterwards — current branch is default.
  - `test_label_created_when_absent` / `test_label_kept_when_present`.
  - `test_existing_init_pr_is_reported` — no copy, no push.
  - `test_dirty_tree_refused`.
  - `test_copied_kit_matches_pin` — sha256 of copied files match the lines in `scripts/review/PIN`.
  - `test_spec_runner_template_selects_claude`.
  - `test_dfl_init_repo_subcommand` — `lite.dfl.main(["--cwd", d, "init-repo"])` calls `init_repo` with `Path(d)`.
- [ ] **Step 2: FAIL** → **Step 3: implement** → **Step 4: PASS**, ruff, pyrefly.
- [ ] **Step 5: commit** `feat(lite): dfl init-repo — template PR, branch-rules check, label`

---

### Task 5: README "DarkFactory for colleagues"

**Files:**
- Create: `docs/darkfactory-for-colleagues.md`
- Modify: `README.md` — section "DarkFactory for colleagues" (2–3 lines + link) before "DarkFactory config"
- Test: `tests/test_lite_docs.py`

Document contents (in Russian, for a person who has not seen the ecosystem):
1. What you get: one command → interview → brief merge → code PR; code merge is yours.
2. Required: macOS, `git`, `gh` (logged in), `uv`, `claude` (logged in), one GitHub account; no sudo.
3. Install: `git clone https://github.com/andrei-shtanakov/devtools ~/darkfactory/devtools && sh ~/darkfactory/devtools/install.sh`; what is installed (list from `lite/components.toml`), where config is, where `dfl` is.
4. Repo preparation: `dfl init-repo` in your repo → PR → merge it yourself; branch rule requirement (no approving review required) and why.
5. Running: `dfl run --subject '…'` → interview → `dfl run` (opens brief PR) → merge brief → `dfl run` → runs by itself; `dfl status`; repeat after a break — `dfl run`.
6. What is disabled in test mode — honestly (D6): list from `df_config.TEST_RELAXATIONS` verbatim, plus "no authoring sandbox (exists only in strict)", "task approval and candidate-PR — automatic", "review — as comments", "repos without CI: skip 'no checks (test)'".
7. Not supported in test: `criteria-close`.
8. Update: repeat `install.sh` (will refuse in the middle of a run); stops — a line with the reason, then `dfl run` after fixing.

- [ ] **Step 1: test** — document contains every line of `df_config.TEST_RELAXATIONS`, `no checks (test)`, `sandbox`, `criteria-close`, every name from `lite/components.toml`, every `dfl` subcommand (`run`, `status`, `init-repo`), `install.sh`; `README.md` links to `docs/darkfactory-for-colleagues.md`.
- [ ] **Step 2: FAIL** → **Step 3: write** → **Step 4: PASS**
- [ ] **Step 5: commit** `docs: DarkFactory for colleagues — install, init-repo, run, what test mode switches off`

---

## After tasks

- Full set (with steward), investigate failures.
- Verify: `git diff --name-only master...HEAD` does not intersect with authority-root and harness prefixes → agent merges without flag.
- Trial run on a clean macOS user (spec §7 stage 5) — owner step after merge, optional; this plan does not require it.
