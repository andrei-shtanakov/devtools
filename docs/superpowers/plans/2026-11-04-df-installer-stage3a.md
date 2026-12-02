# `df` Installer (`darkfactory` command), stage 3a — trust and candidate/finalize pre-check: implementation plan (devtools)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development
> (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** the installation gains a trust root `df-trust` (`setup-trust`, binding, history token profile), the publisher maintains trust state under invariant I and meta-invariant K and merges candidate and finalize through the protocol v2 pre-check — with live acceptance on the stand.

**Architecture:** the epoch log and source history are understood only by `governance/act_trust` in the `df-precheck` role (stateless, reading by SHA); the publisher (stdlib) is the sole owner of trust state in `events.sqlite` (`trust_heads`, `trust_observations`, events) and verifies verdicts itself. v2 operations — `op: trust` and `op: merge`; v1 (stop) is unchanged. `gh` and `git` are launched via approved paths with a permissive environment.

**Tech Stack:** Python ≥ 3.12; `df/` — stdlib only; `governance/act_*` — steward `68f46a9` and pyyaml 6.0.3 in pure Python; SQLite (stdlib); system `sudo` (classic 1.9), `git`, `openssl`; `gh` 2.102.1 (approved CLI, O12). Tests: pytest, ruff, pyrefly.

**Spec:** `docs/superpowers/specs/2026-10-13-df-installer-design.md` **rev 11** (HEAD of this branch, commit `7706fec`); stage 3a — §2.5 row 3a, §10 row 3a; normative sections — §3.9, §3.10, §4.1, §4.5, §5.2, §5.4, §5.5, §6.1, §6.2, §8. Spec A — rev 18. Owner decisions O1–O14 accepted 04.11 (§10). The plan argues with the spec, not replaces it; the plan introduces no new decisions — anything unresolved by the spec is placed in "Owner decisions" (accepted 04.11); the perimeter database schema migration (Task 8) relies on owner decision 7.

## Global Constraints

- Package `df/` — stdlib only (`tests/df/test_launcher_entry.py:340` checks only top-level entry imports; publisher closure — `test_publisher_closure_stdlib`, Task 9); publisher and root do not parse YAML (§3.9, §6.1).
- Code with YAML is executed only by `df-precheck` (in 3a human-process `site/` is not needed — §3.9, the exception rev 11 applies to 3b).
- `act_precheck` closure: `governance/act_*`, `governance/facts`, `governance/ssot_env`, `governance/approval_branches`, `governance/bundle_dag`, `steward`, `yaml`, stdlib. Neither `df`, nor `governance/ops`, `runner`, `act_status`, `act_node`, `edge_check`, nor `jwt` (§5.4, R9).
- Pre-check tree listing — data `df/precheck_tree.toml`; 2b modules and `contracts/approval-branches/v1/patterns.env` are not removed or renamed (§3.9).
- Top-level imports of `governance/act_precheck.py` ⊆ `LEGACY_2B`; v2 program — separate module `governance/act_precheck_v2.py`, imported lazily, only after tree completeness check (§3.9: "v2 program imports its closure after verification").
- Shared constants — one copy per closure side and test mirror: `GH_PINNED_VERSION`, `GH_ENV_KEYS` — `governance/act_trust.py` and `df/platform.py` (`test_gh_constants_mirror`, Task 2); `v2_deadlines` — `governance/act_precheck.py` and `df/publisher/precheck.py` (`test_v2_deadlines_mirror`, Task 16); trust types — Task 4.
- Protocol v1 (`df/precheck-request/v1`, `df/precheck-verdict/v1`, `kind ∈ ("stop",)`) is unchanged; v2 — schemas `df/precheck-request/v2`, `df/precheck-verdict/v2` (§5.4).
- Request and verdict ≤ 64 KiB; verdict v2 ≤ **32 KiB** serialized; finding detail ≤ 512 bytes UTF-8; range descriptor ≤ **64** epochs; closed list of 12 codes, ≤ 1 per (kind, role) (§6.1 "Verdict size").
- `gh` and `git` — only via paths from `install.toml`, no fallback to `PATH`; environment for `gh auth token` — exactly `PATH=/usr/bin:/bin`, `HOME` (separate call directory), `LANG=C`, `GH_CONFIG_DIR`, `GH_NO_UPDATE_NOTIFIER=1` (§3.10).
- History token profile — `/etc/df/history-gh`, `root:df-history`, `0750`/`0640`; group `df-history` = `df-publisher`, `df-precheck`, operator (§4.1).
- Deadline values before measurement — 2b values (`DEADLINE = 150.0`, `command_timeout=180` — constant `PRECHECK_TIMEOUT`, `df/sudoers.py:40`, `PRECHECK_WAIT = 200.0`, `REAP_AFTER = 230`); changed only by Task 16 based on measurement (§5.4).
- Publisher response — `df/publisher-response/v1` without new top-level keys.
- `_cowork_output/` is not read. Conversation in Russian, code in English.
- Tests do not touch `~/.claude`, `~/.codex`, `~/.config/gh`, the keychain, or real credentials; network — local fakes only (except live rows); root rows — CI only.
- Tests in the foreground: `perl -e 'alarm 590; exec @ARGV' -- uv run --group governance pytest <path> -q -p no:cacheprovider`.
- Each task PR contains an authority-root path (`df/`, `tests/df/`, `governance/act_*`, `tests/test_act_*`, `.github/`) — merged by the owner. Not authority-root (list — `contracts/authority-root/v1/paths.env`): `governance/edge_check/publish.py`, `governance/approve_node.py`, `governance/bundle_dag.py`, `tests/test_edge_check_publish.py` (Task 3); spec and README (Task 16); `docs/evidence/…`, `TODO.md` (Task 17).

## Review Focus

1. **Responder answer lost mid-transition of `df-trust` head.** Expected: observation stays incomplete, root is not `clear`, retry on the same inputs gives the same outcome; no new epoch is assigned to the event. Test — Task 8, `test_lost_answer_reevaluated_same_inputs`.
2. **Two publishers simultaneously advance the head of the same root.** Expected: CAS accepts one head, the second observation is "displaced", findings of both are recorded. Test — Task 8, `test_concurrent_advance_one_wins_findings_kept` (first call stopped before the transaction).
3. **Merge pre-check hung or returned garbage.** Expected: no merge, root `unavailable` until reevaluation, **not** a conservative event until the next epoch. Test — Task 11, `test_precheck_timeout_no_root_stop`.
4. **2b host pins 3a with its own installer.** Expected: stop works, candidate/finalize — refusal by name before import, `doctor` names reinstallation. Test — Task 1, `test_old_installer_tree_v1_served_v2_refused_by_name`; root — Task 14.
5. **Operator launches `gh` with their real `HOME`.** Expected: path is not permitted — separate call `HOME`, empty profile gives a refusal, not a token from the keychain. Test — Task 2, `test_gh_env_allowlist_and_call_home` and root row devtools#693 (both OS; keychain case — macOS).

---

## Files

| File | Role | Task |
|---|---|---|
| `df/precheck_tree.toml` (new), `df/admin_tree.py`, `df/admin.py`, `df/cli.py` (`precheck serve`), `df/doctor.py`, `governance/act_precheck.py` (`serve`, dispatcher) | tree listing, completeness check, minimal v2 dispatcher | 1 |
| `df/cli.py`, `df/config.py` (`install.toml` schema), `df/platform.py`, `governance/act_trust.py` (`history_token_at`), `governance/act_history_snapshot.py`, `governance/act_precheck.py`, `tests/df/test_root_gh_shared_profile.py` (from devtools#693), `.github/workflows/df-stage1.yml`, spec §3.7 | launch contract | 2 |
| `governance/act_surface.py` (new), `governance/bundle_dag.py`, `governance/approve_node.py`, `governance/edge_check/publish.py`, `df/stage2_config.py` (`Product`) | D16 surface, product record | 3 |
| `governance/act_trust_types.py` (new), `df/publisher/trust_types.py` (new) | shared trust types | 4 |
| `governance/act_trust_pair.py` (new), `governance/act_trust.py` | reading pair by SHA, relation, incrementality | 5 |
| `governance/act_facts.py`, `governance/act_trust_findings.py` (new) | policy history up to P, descriptors, budget | 6 |
| `governance/act_precheck.py`, `governance/act_precheck_v2.py` (new), `governance/act_premerge.py`, `governance/act_app_installations.py` (new) | v2 program | 7 |
| `df/publisher/trust_state.py` (new), `df/publisher/perimeter.py`, `df/cli.py` (`perimeter-init`) | trust state, schema migration | 8 |
| `df/publisher/history.py` (new) | history token and publisher self-report | 9 |
| `df/publisher/perimeter.py`, `df/publisher/trust_routes.py` (new), `df/publisher/ops.py`, `df/publisher/main.py`, `df/publisher/request.py` | perimeter routes, `trust-status`, range verification | 10 |
| `df/publisher/merge.py`, `df/publisher/precheck.py`, `df/publisher/trust_state.py` (`admit_merge`) | candidate/finalize merge | 11 |
| `df/setup_trust.py` (new), `df/cli.py`, `df/launcher_entry.py`, `df/roles.py`, `df/roles_setup.py`, `df/platform.py` | `setup-trust`, `df-history` group | 12 |
| `df/doctor.py`, `df/sudoers.py` | `doctor` level 3, operator row | 13 |
| `tests/df/test_acceptance_root_trust.py` (new), `tests/df/roles_world.py`, `.github/workflows/df-stage1.yml` | root rows | 14 |
| `tests/df/live_trust_stand.py` (new), `.github/workflows/df-stage3-live.yml` (new) | live rows | 15, 17 |
| `governance/act_precheck.py`, `df/publisher/precheck.py`, `df/precheck_reap.py`, `df/sudoers.py`, spec §4.1 | v2 deadlines | 16 |
| evidence, `TODO.md` | accounting | 17 |

---

Rule for all tasks: a signature change is carried **together with all call sites** in the same task; `df/precheck_tree.toml` **equals** the AST closure of `act_precheck` (guard — `test_list_matches_ast_closure`, Task 1) and changes only in the task where an import becomes reachable from `act_precheck` (modules Tasks 3, 5, 6 — in Task 7); after each task stop v1 is served, and installation without `gh` and without binding works as in 2b (guard — `test_no_gh_no_binding_stop_served`, Task 2).

### Task 1: tree listing in `df/`, completeness check before import, minimal v2 dispatcher

First: its closure has no growth, the 2b installer builds a full tree for it (§3.9, "Update path").

**Files:** create `df/precheck_tree.toml`; modify `df/admin_tree.py:54-71,121-150`, `df/admin.py:395-500`, `df/cli.py:515-545`, `df/doctor.py` (`publisher.precheck` names the reason for an incomplete tree, §3.9), `governance/act_precheck.py:190-260` (`serve`, schema parsing); tests `tests/df/test_admin_tree.py` (`test_governance_modules_equal_ast_closure`, `:170`, migrated to frozen `LEGACY_2B`), `tests/df/test_cli.py`, `tests/df/test_doctor.py`, `tests/test_act_precheck.py`.

**Interfaces:**
- Produces:
  ```python
  # df/precheck_tree.toml: schema = "df/precheck-tree/v1"; modules = [...]; contract_files = [...]
  @dataclass(frozen=True)
  class TreeList:
      modules: tuple[str, ...]
      contract_files: tuple[str, ...]
  LEGACY_2B: TreeList            # current GOVERNANCE_MODULES/CONTRACT_FILES of 2b
  def load_tree_list(devtools_ref: Path) -> TreeList   # tomllib from pin; no file — LEGACY_2B
  def closure_problems(devtools_ref: Path, listing: TreeList) -> list[str]
      # AST closure of pinned act_precheck.py (stdlib ast, without execution) ⊆ listing.modules
  def tree_problems(tree: Path, listing: TreeList) -> list[str]   # missing files
  # governance/act_precheck.py
  def serve(stdin, stdout, *, admin_digest: str, home: Path, complete_v2: bool,
            deps: PrecheckDeps | None = None) -> int
  ```
  `install_admin` refuses (`TreeError`) if `closure_problems` is non-empty. Dispatcher by `schema`: v1 — as in 2b; `df/precheck-request/v2` — typed refusal `tree_incomplete` when `complete_v2=False`, otherwise `v2_unavailable` until Task 7. `precheck serve` and all calls to `serve` in tests pass `complete_v2`.
- [ ] **Step 1: Tests:** `test_tree_list_read_from_pin_as_data`; `test_legacy_pin_falls_back_to_2b_list`;
  `test_list_matches_ast_closure` (equality of listing and AST closure);
  `test_installer_refuses_pin_with_unlisted_import`
  (synthetic pin: `act_precheck.py` imports a module not in the listing);
  `test_2b_modules_retained`; `test_old_installer_tree_v1_served_v2_refused_by_name`
  (tree per `LEGACY_2B`: v1 served, v2 — `tree_incomplete`, no `ModuleNotFoundError` in
  stderr); `test_v2_unavailable_until_task7`; `test_incomplete_tree_doctor_names_reinstall`.
- [ ] **Steps 2–4:** FAIL → implement → PASS (+ `tests/df/test_admin*.py`, `test_cli.py`, `tests/test_act_precheck.py`). **Step 5:** commit `feat(df): precheck tree list as data inside df/`.

### Task 2: `gh` and `git` launch contract

**Files:** `df/cli.py:91-92,880-915` (owner decision 6: `cli set` extended to `gh` — absolute path and sha256, following `openssl` pattern; `CLI_SETTABLE` — `("openssl", "gh")`), `df/config.py:141-205` (`install.toml` schema: optional table `approved_cli_sha256` with key `gh`; file without it is valid; key without path in `approved_cli` — parse refusal; release before 3a does not parse such file — rollback to it after `cli set gh` is impossible, §7.4), spec §3.7 row `install.toml`, `df/platform.py` (`GH_PINNED_VERSION`, `GH_ENV_KEYS` — copy for `df/`), `df/config.py:44` (`REQUIRED_CLI` unchanged), `df/cli.py` (`precheck serve` passes paths), `governance/act_trust.py:411-466`, `governance/act_history_snapshot.py:108-125`, `governance/act_precheck.py:372-384` (`open_snapshot` call); tests `tests/df/test_cli_set.py`, `tests/test_act_trust.py`, `tests/test_act_history_snapshot.py`, `tests/test_act_precheck.py`; move `tests/df/test_root_gh_shared_profile.py` from draft devtools#693 and restore `df-stage1.yml` to `full`/empty `-k`.

**Interfaces:**
- Produces:
  ```python
  GH_PINNED_VERSION = "2.102.1"
  GH_ENV_KEYS = ("PATH", "HOME", "LANG", "GH_CONFIG_DIR", "GH_NO_UPDATE_NOTIFIER")
  def history_token_at(config_dir: Path, *, gh: Path, role_home: Path) -> str | Unavailable
      # creates the call directory in role_home itself and removes it after the call
  # history_transport(binding, *, open_url=None, token_source=None) — unchanged:
  # df passes token_source=partial(history_token_at, gh=..., role_home=...);
  # former history_token(config_dir) remains for fleet deployment (b) — outside df contract
  def open_snapshot(home, full_name, refs, token, *, git: Path, git_base: str,
                    deadline: float, clock=...) -> Path      # clock preserved (:146)
  class SnapshotHistory:
      def __init__(self, ..., *, git: Path) -> None          # `_run` (:227) — by path
  def serve(..., complete_v2: bool, gh: Path | None, git: Path, deps=None) -> int
  ```
  `gh`/`git` to the program is provided by `precheck serve` from `install.toml` of its snapshot (not the request); `gh is None` — history profile unavailable (v2 `op: trust`/`merge` with key — refusal). All calls to `open_snapshot`, `SnapshotHistory` and `serve` are updated in this task. sha256 of `gh` is verified on each launch against `install.toml`.
- [ ] **Step 1: Tests:** `test_cli_set_gh_records_path_and_sha256`;
  `test_cli_set_gh_requires_pinned_version`; `test_cli_set_gh_refuses_untrusted_path`;
  `test_gh_sha256_mismatch_refused_at_launch`; `test_gh_env_allowlist_and_call_home`
  (process `GH_TOKEN`, `GITHUB_TOKEN` do not reach it); `test_missing_gh_refused_no_path_fallback`;
  `test_git_absolute_path_only`; `test_snapshot_history_git_by_path`;
  `test_call_dir_created_and_removed_per_call`; `test_install_toml_sha256_schema`
  (without table — valid; sha256 without path — refusal); `test_gh_constants_mirror`;
  `test_no_gh_no_binding_stop_served` (installation without `gh` and without `trust.toml` — stop via `serve` as in 2b).
- [ ] **Steps 2–4:** FAIL → implement → PASS. Root row `test_gh_shared_profile` (devtools#693) is green in `df-stage1` full volume on both OS — task acceptance.
- [ ] **Step 5:** commit `feat(df): gh/git launch contract`; close devtools#693 with reference.

### Task 3: narrow D16 surface and product record

**Files:** create `governance/act_surface.py`; modify `governance/edge_check/publish.py:61-95`, `governance/bundle_dag.py` (`_downstream_closure` is moved here from `governance/approve_node.py:158` as `downstream_closure`; `approve_node` and `act_surface` import it, no copies), `df/stage2_config.py:200-260` (`Product`); tests `tests/test_act_surface.py`, `tests/test_edge_check_publish.py` (new), `tests/df/test_stage2_config.py`.

**Interfaces:**
- Produces:
  ```python
  # governance/act_surface.py (closure: act_request, bundle_dag)
  def surface_violations(paths: Sequence[str], *, ws_id: str, request_key: str,
                         nodes: Sequence[str], bundle_dir: str,
                         dag: tuple[tuple[str, tuple[str, ...]], ...],
                         act: str | None) -> list[str]
  EVIDENCE_RE: re.Pattern[str]   # workstreams/<ws>/evidence/edge-check/[^/]+\.json
  # df/stage2_config.Product
  bundle_dir: str = "workstreams/{ws}/spec"
  dag_variant: Literal["full"] = "full"          # legacy variants in v1 — parse refusal
  ```
  `edge_check/publish.surface_violations(state, ops, dag, op, key)` calls the shared function (O6). The module joins the `act_precheck` closure in Task 7 (the listing too).
- [ ] **Step 1: Tests:** `test_surface_full_pr_foreign_file_in_early_commit_refused`;
  `test_surface_manifest_included`; `test_surface_w1_discovery_allowed`;
  `test_surface_stale_downstream_allowed`; `test_evidence_only_json`;
  `test_pipeline_and_precheck_same_surface` (O6, paired); `test_surface_closure_is_narrow`;
  `test_product_legacy_dag_variant_refused`; `test_product_default_bundle_dir`;
  `test_products_toml_2b_rows_still_parse` (2b rows without new fields — defaults).
- [ ] **Steps 2–4:** FAIL → implement → PASS (+ `tests/test_edge_check*.py`).
- [ ] **Step 5:** commit `refactor(act): shared D16 surface; product bundle source`.

### Task 4: shared trust types

**Files:** create `governance/act_trust_types.py` (stdlib, no `yaml`/`steward`) and its publisher mirror `df/publisher/trust_types.py` (same names, stdlib); tests `tests/test_act_trust_types.py`.

**Interfaces:**
- Produces (both copies; test verifies list equality):
  ```python
  Role = Literal["approval-policy", "df-trust"]
  Route = Literal["perimeter-status", "trust-status", "merge"]
  KINDS: Mapping[str, frozenset[Role]]          # 12 codes §6.1
  ROUTE_KINDS: Mapping[Route, frozenset[str]]
  @dataclass(frozen=True)
  class Finding: kind: str; role: Role; detail: str          # detail ≤ 512 bytes
  @dataclass(frozen=True)
  class AcceptedBase: sha: str; last_epoch: int; source_digest: str; validation: str
  @dataclass(frozen=True)
  class PolicyPin: full_name: str; branch: str; p_sha: str
  @dataclass(frozen=True)
  class RangeDescriptor: ranges: tuple[tuple[int, str, str], ...]; digest: str   # ≤ 64
  @dataclass(frozen=True)
  class SourceDescriptor: digest: str; policy_full_name: str; policy_branch: str
                          bootstrap_activation: str; admins_count: int; admins_digest: str
  ```
- [ ] **Step 1: Tests:** `test_kinds_closed_list_12_codes_16_combinations`;
  `test_route_kinds`; `test_detail_byte_limit`; `test_mirror_equal_to_governance`.
- [ ] **Steps 2–4:** FAIL → implement → PASS. **Step 5:** commit `feat(act): shared trust types`.

### Task 5: `act_trust` by SHA — `df-trust` pair, relation, incrementality from A

**Files:** create `governance/act_trust_pair.py`; modify `governance/act_trust.py:298-410,601-633`; tests `tests/test_act_trust_pair.py`, `tests/test_act_trust.py`.

**Interfaces:**
- Produces:
  ```python
  # governance/act_trust_pair.py
  @dataclass(frozen=True)
  class TrustPair:
      approval_policy_sha: str; df_trust_sha: str
      approval_policy_source: SourceDescriptor; df_trust_source: SourceDescriptor
  def read_pair(ops, binding, sha: str) -> TrustPair | Unavailable
      # ops.show_file(sha, path), ops.rev_parse(sha, "^{tree}")
  # governance/act_trust.py
  Relation = Literal["supersede", "unrelated", "same"]
  def pair_relation(a: TrustPair, b: TrustPair) -> Relation
  def accept_base(ops, binding, sha: str, *, prev: AcceptedBase | None) -> AcceptedBase | Unavailable
      # incremental: compare pair_relation vs prev
  ```
- [ ] **Step 1: Tests:** `test_read_pair_reads_sources_from_sha`;
  `test_pair_relation_supersede_requires_one_changed_one_same`;
  `test_pair_relation_both_changed_is_unrelated`;
  `test_accept_base_cold_reads_pair`; `test_accept_base_warm_supersede_reads_pair`;
  `test_accept_base_warm_unrelated_unavailable`; `test_accept_base_same_returns_prev`;
  `test_pair_read_error_propagates_unavailable`.
- [ ] **Steps 2–4:** FAIL → implement → PASS (+ `tests/test_act_trust.py`).
- [ ] **Step 5:** commit `feat(act): trust pair reader and incremental accept_base`.

### Task 6: policy history up to P, descriptors, budget

**Files:** modify `governance/act_facts.py:155-250`; create `governance/act_trust_findings.py`; tests `tests/test_act_facts.py`, `tests/test_act_trust_findings.py`.

**Interfaces:**
- Produces:
  ```python
  # governance/act_facts.py
  def policy_history_up_to(ops, pin: PolicyPin) -> PolicyHistory | Unavailable
      # first-parent rows from pin.p_sha back to bootstrap_activation
  # governance/act_trust_findings.py
  Budget = int   # max finding count across all roles
  def range_descriptors(history: PolicyHistory, *, pair: TrustPair,
                        budget: Budget) -> list[RangeDescriptor]
  def source_findings(pair: TrustPair, *, history: PolicyHistory,
                      budget: Budget) -> list[Finding]
  BUDGET_DEFAULT: Budget = 65
  ```
- [ ] **Step 1: Tests:** `test_policy_history_stops_at_bootstrap`;
  `test_range_descriptor_spans`;
  `test_source_findings_mismatched_admins_kind`;
  `test_budget_caps_descriptors`; `test_descriptors_at_most_64`;
  `test_source_findings_closure_is_narrow`.
- [ ] **Steps 2–4:** FAIL → implement → PASS (+ `tests/test_act_trust.py`).
- [ ] **Step 5:** commit `feat(act): policy history, range descriptors, source findings`.

### Task 7: v2 program

**Files:** modify `governance/act_precheck.py` (dispatcher to v2, top-level imports ⊆ `LEGACY_2B`); create `governance/act_precheck_v2.py` (lazy import), `governance/act_premerge.py` (from Part B plan, Task 15), `governance/act_app_installations.py`; update `df/precheck_tree.toml`; tests `tests/test_act_precheck_v2.py`, `tests/test_act_app_installations.py`.

**Interfaces:**
- Produces:
  ```python
  # governance/act_precheck_v2.py
  def serve_v2(stdin, stdout, *, admin_digest: str, home: Path,
               deps: PrecheckDeps | None = None) -> int
  # governance/act_premerge.py  (from part B Task 15 of act-review plan)
  class TrustVerdict: ...   # trust_root, findings, range_descriptors
  def check_candidate(ops, oc, pr, facts) -> TrustVerdict
  def check_finalize(ops, oc, pr, facts) -> TrustVerdict
  # governance/act_app_installations.py
  def installations_outside_products(ops, *, products: Mapping[int, Product],
                                     app_id: int) -> list[int] | Unavailable
  ```
  v2 request schema: `schema = "df/precheck-request/v2"`, additional fields: `ctx_id`, `op ∈ ("trust", "merge")`, `run_id`, `bundle_dir`, `dag`, `act`. Dispatcher by `schema`: lazy import of `act_precheck_v2` after `tree_problems`. Top-level imports of `act_precheck.py` ⊆ `LEGACY_2B` (guard — `test_top_level_imports_no_v2_modules`, Task 1 migrated).
- [ ] **Step 1: Tests:** `test_v2_tree_incomplete_refuses_before_import`;
  `test_v2_candidate_allow_pass_through`; `test_v2_finalize_allow_pass_through`;
  `test_installations_outside_products_empty_ok`;
  `test_installations_outside_products_extra_refused`;
  `test_precheck_tree_toml_covers_v2_modules` (`df/precheck_tree.toml` updated).
- [ ] **Steps 2–4:** FAIL → implement → PASS (+ all `tests/test_act_precheck*.py`).
- [ ] **Step 5:** commit `feat(act): v2 precheck program for candidate/finalize`.

### Task 8: trust state, schema migration

**Files:** create `df/publisher/trust_state.py`; modify `df/publisher/perimeter.py` (schema migration v1→v2, `EpochSource` binding), `df/cli.py` (`perimeter-init` flags); tests `tests/df/test_publisher_trust_state.py`, `tests/df/test_publisher_perimeter.py`.

**Interfaces:**
- Produces:
  ```python
  # df/publisher/trust_state.py
  @dataclass
  class TrustState:
      root_id: tuple[str, int, str] | None
      epoch: int | None
      accepted_base: AcceptedBase | None
  class TrustStore:
      def advance_head(self, root_id, sha: str, *, prev_sha: str | None) -> bool   # CAS
      def accept_base(self, root_id, base: AcceptedBase) -> None
      def load_state(self, root_id) -> TrustState
      def record_observation(self, root_id, sha: str, findings: list[Finding],
                             epoch: int) -> None
  class BoundEpochSource:
      def __init__(self, store: TrustStore, root_id: tuple[str, int, str],
                   binding: TrustBinding) -> None
      def current_epoch(self) -> int | Unavailable
  # df/publisher/perimeter.py
  SCHEMA_V2 = 2
  def migrate_v1_to_v2(db_path: Path) -> None   # adds trust_heads, trust_observations
  ```
  Schema migration: empty `events` and absent `trust.toml` — silent migration (owner decision 7); otherwise `PerimeterError`. Migration is called once on first `perimeter-init` or on first open of a v1 database; tested against an interrupted migration (partial tables). `BoundEpochSource` replaces `NO_BINDING` when `trust.toml` is present; publisher loads it at startup.
- [ ] **Step 1: Tests:** `test_advance_head_cas_one_wins`;
  `test_advance_head_first_always_wins`;
  `test_record_observation_after_advance`;
  `test_load_state_empty_binding`;
  `test_load_state_with_accepted_base`;
  `test_migrate_v1_to_v2_empty_events`;
  `test_migrate_v1_to_v2_non_empty_refused`;
  `test_migrate_interrupted_re_runs_idempotently`;
  `test_concurrent_advance_one_wins_findings_kept`;
  `test_lost_answer_reevaluated_same_inputs`;
  `test_bound_epoch_source_uses_trust_heads`.
- [ ] **Steps 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** commit `feat(publisher): trust state store and perimeter schema migration`.

### Task 9: history token and publisher self-report

**Files:** create `df/publisher/history.py`; tests `tests/df/test_publisher_history.py`.

**Interfaces:**
- Produces:
  ```python
  # df/publisher/history.py
  def read_history_token(config_dir: Path, *, gh: Path, role_home: Path) -> str | Unavailable
  @dataclass(frozen=True)
  class HistorySelfReport:
      config_dir: Path; gh: Path; token_ok: bool; error: str | None
  def history_self_report(config_dir: Path, *, gh: Path,
                          role_home: Path) -> HistorySelfReport
  ```
  `read_history_token` calls `history_token_at` (Task 2). Token not in evidence, publisher log, or stderr. `test_publisher_closure_stdlib` — closure of `df/publisher/` is stdlib only (including `history.py`).
- [ ] **Step 1: Tests:** `test_history_token_read_from_profile`;
  `test_history_token_missing_config_unavailable`;
  `test_history_self_report_ok_and_error`;
  `test_history_token_absent_from_evidence_and_log`;
  `test_publisher_closure_stdlib`.
- [ ] **Steps 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** commit `feat(publisher): history token reader and self-report`.

### Task 10: perimeter routes, `trust-status`, range verification

**Files:** create `df/publisher/trust_routes.py`; modify `df/publisher/perimeter.py` (`trust-status` route), `df/publisher/ops.py` (pass `TrustStore`, `binding`), `df/publisher/main.py` (dispatch `trust-status`), `df/publisher/request.py` (`trust-status` schema); tests `tests/df/test_publisher_trust_routes.py`, `tests/df/test_publisher_perimeter.py`.

**Interfaces:**
- Produces:
  ```python
  # df/publisher/trust_routes.py
  def handle_trust_status(oc: OpContext, req: Mapping) -> Response
      # checks trust state: root binding, accepted base, observations
  def verify_range_descriptors(descriptors: Sequence[RangeDescriptor],
                                *, store: TrustStore,
                                root_id: tuple[str, int, str]) -> list[str]
  ```
  `trust-status` with binding: `state ∈ {bound, unbound, unavailable}`, findings list, `accepted_base` if any, `range_descriptors` verified. App installed on trust repo — finding. App installed on `df-trust` → finding. `trust-status` without binding — `unavailable: no_binding`.
- [ ] **Step 1: Tests:** `test_trust_status_unbound_no_binding`;
  `test_trust_status_bound_clear`;
  `test_trust_status_bound_with_findings`;
  `test_trust_status_app_on_trust_repo_is_finding`;
  `test_range_descriptors_verified_against_store`;
  `test_range_digest_mismatch_refused`;
  `test_at_most_64_ranges_per_descriptor`.
- [ ] **Steps 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** commit `feat(publisher): trust-status and range verification`.

### Task 11: candidate/finalize merge

**Files:** modify `df/publisher/merge.py` (candidate/finalize routes), `df/publisher/precheck.py` (v2 request), `df/publisher/trust_state.py` (`admit_merge`); tests `tests/df/test_publisher_merge.py` (extend).

**Interfaces:**
- Produces:
  ```python
  # df/publisher/trust_state.py
  def admit_merge(store: TrustStore, root_id: tuple[str, int, str],
                  verdict: TrustVerdict) -> bool
      # records trust observation; returns True if admitted
  # df/publisher/precheck.py
  def admin_precheck_v2(kind: Kind, oc: OpContext, pr: Mapping,
                        facts: PrFacts, *, run_id: str) -> PrecheckResult
  ```
  candidate/finalize: removed `refused: kind_unavailable_until_stage3`; precheck v2; `admit_merge` after positive verdict; merge proceeds only if admitted. Pre-check timeout — `unavailable` on root until reevaluation (Review Focus 3). evidence: `trust_root` from binding (§5.5 form).
- [ ] **Step 1: Tests (via real `main`):** `test_candidate_admitted_merges`;
  `test_finalize_admitted_merges`; `test_candidate_trust_unavailable_no_merge`;
  `test_precheck_timeout_no_root_stop`;
  `test_candidate_findings_block_merge`;
  `test_finalize_findings_block_merge`;
  `test_evidence_trust_root_from_binding`;
  `test_admit_merge_records_observation`.
- [ ] **Steps 2–4:** FAIL → implement → PASS (+ all `tests/df/test_publisher_*.py`).
- [ ] **Step 5:** commit `feat(publisher): candidate/finalize merge with trust precheck`.

### Task 12: `setup-trust`, `df-history` group

**Files:** create `df/setup_trust.py`; modify `df/cli.py`, `df/launcher_entry.py`, `df/roles.py` (`df-history` group: `df-publisher`, `df-precheck`, operator), `df/roles_setup.py`, `df/platform.py`; tests `tests/df/test_setup_trust.py`, `tests/df/test_roles.py`.

**Interfaces:**
- Produces:
  ```python
  # df/setup_trust.py
  def setup_trust(layout: Layout, *, binding: TrustBinding,
                  gh: Path, role_home: Path) -> None
      # writes /etc/df/trust.toml and /etc/df/history-gh profile
  def rebind(layout: Layout, *, new_binding: TrustBinding) -> None
  ```
  `darkfactory setup-trust --host H --df-trust-repo OWNER/NAME --policy-repo OWNER/NAME [--rebind]`. Writes `trust.toml` and history token profile `/etc/df/history-gh`. Without `--rebind` — refuses if `trust.toml` exists. With `--rebind` — overwrites. `df-history` group created by `roles setup`. Operator added to `df-history` group as the history profile reader.
- [ ] **Step 1: Tests:** `test_setup_trust_writes_toml_and_profile`;
  `test_setup_trust_refuses_rebind_without_flag`;
  `test_rebind_overwrites_existing`;
  `test_df_history_group_includes_roles_and_operator`;
  `test_history_profile_permissions` (root, `0750`/`0640`).
- [ ] **Steps 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** commit `feat(df): setup-trust command and df-history group`.

### Task 13: `doctor` level 3, operator sudoers row

**Files:** modify `df/doctor.py`, `df/sudoers.py`; tests `tests/df/test_doctor.py` (extend), `tests/df/test_sudoers.py`.

Checks:
- `trust.toml` present, parses, binding reachable (level 3 required).
- History profile exists and readable by `df-history` group.
- `df-history` group membership: `df-publisher`, `df-precheck`, operator.
- Sudoers row for operator — `df-launch df-history` added (new command for history token read).
- `doctor --product P` level 3: trust binding, history token ok, no installations outside products (via `trust-status`), no App on trust repos.

```
<op> ALL=(df-history) NOPASSWD: NOSETENV: /opt/df/libexec/df-history ""
```

- [ ] **Step 1: Tests:** `test_doctor_level3_trust_binding_missing`;
  `test_doctor_level3_binding_present_clears`;
  `test_doctor_history_profile_permissions`;
  `test_doctor_history_group_membership`;
  `test_sudoers_df_history_rule_rendered`;
  `test_product_doctor_level3_full`.
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** PASS.
- [ ] **Step 5:** commit `feat(df): doctor level 3 and df-history sudoers rule`.

### Task 14: root CI rows

**Files:** create `tests/df/test_acceptance_root_trust.py`; modify `tests/df/roles_world.py`, `.github/workflows/df-stage1.yml` (job `stage2a` extended or new job `stage3a`).

Rows (via real `sudo` and wrappers, both OS):

| Row | Mechanism | Positive control |
|---|---|---|
| `df-precheck` does not read `/etc/df/history-gh` | OS refusal | root reads the same file |
| `df-history` group: `df-publisher`, `df-precheck`, operator — in group; `df-exec`, `df-review`, `df-build` — not in group | `id` check | — |
| `darkfactory setup-trust` writes `trust.toml` and history profile | file contents, permissions, group | `rebind` overwrites |
| `doctor` level 3 passes after `setup-trust` | exit code 0, no "violated" | before `setup-trust` — level 3 incomplete |
| `trust-status` with binding: `bound`, no findings on clean stand | operation response | App on trust repo → finding |
| history token: `df-publisher` reads `/etc/df/history-gh` via `sudo df-history` | token non-empty | profile absent → `Unavailable` |
| schema migration: existing v1 database migrates to v2 | `sqlite3` table presence | non-empty events → `PerimeterError` |
| `setup-trust --rebind` with running publisher (holds DB) | publisher releases DB lock, migration succeeds | — |

- [ ] **Step 1:** row tests (names `test_trust_*`). Root only in CI.
- [ ] **Step 2:** commit `test(df): stage 3a root rows`.

### Task 15: live trust rows and cold-path measurement (first run)

**Files:** create `tests/df/live_trust_stand.py`, `.github/workflows/df-stage3-live.yml` (only `workflow_dispatch` on `master`, environment `df-stage3-live` with owner approval); tests `tests/df/test_live_trust_stand.py`.

Rows:
- **cold-path measurement** — separate measurement branch `df-roles-probe-trust` with N = 50 commits first-parent (5 change the log), direct commits without ruleset, branch deleted after measurement (owner decision 3), empty facts after administrative tree update (new `admin_digest`), both OS: time for `op: trust`, number of requests — to artifact;
- bootstrap order on empty `df-roles-probe-policy`, `df-roles-probe-trust`; show of what is published;
- requests table §6.1;
- `trust-status` with binding; App installed on trust repo — finding;
- rewritten `df-trust` history (rollback to previous SHA) — finding and cold path;
- stop with binding: `trust_root` — identity (regression from rows 10–12 of live acceptance 2b, `docs/evidence/2026-11-04-df-stage2b-acceptance.md`).
- [ ] **Step 1:** offline helper tests (`DF_STAND_*` not read outside live run).
- [ ] **Step 2:** workflow; **Step 3:** commit `test(df): stage 3a live trust rows`.
- [ ] **Step 4:** owner performs H1–H6 and runs the run; measurement artifact is saved.

### Task 16: v2 deadlines from measurement

**Files:** `governance/act_precheck.py` (`DEADLINE` for v2), `df/publisher/precheck.py` (`PRECHECK_WAIT`, copy of `v2_deadlines`), `df/precheck_reap.py` (`REAP_AFTER = PRECHECK_WAIT + 30.0`, `:40`, already output), `df/sudoers.py` (`PRECHECK_TIMEOUT`, `:40`), spec §4.1 (`command_timeout` value), §5.4 (values); README "Supported history length".

**Interfaces:** per owner decision 1: M — maximum cold `op: trust` time from Task 15 artifact on both OS (seconds); `DEADLINE_v2 = 10 × ceil(2 × M / 10)`; `command_timeout = DEADLINE_v2 + 30`, `PRECHECK_WAIT = DEADLINE_v2 + 50`, `REAP_AFTER = DEADLINE_v2 + 80` (2b intervals: 150/180/200/230); supported history length — N at which cold pass ≤ `DEADLINE_v2 / 2`. Values are recorded as constants together with M and a run reference.
```python
def v2_deadlines(m_seconds: float) -> tuple[int, int, int, int]
    # (DEADLINE, command_timeout, PRECHECK_WAIT, REAP_AFTER);
    # copies: governance/act_precheck.py and df/publisher/precheck.py
```
- [ ] **Step 1: Tests:** `test_v2_deadline_formula` (`M = 61.0` → `(130, 160, 180, 210)`;
  `M = 75.0` → `(150, 180, 200, 230)` — 2b intervals); `test_v2_constants_equal_formula_of_recorded_m`;
  `test_recorded_m_run_link_readme_n_agree` (recorded M, run link and README N are consistent with constants); `test_v2_deadlines_mirror`.
- [ ] **Steps 2–4:** FAIL → set → PASS (+ 2b deadline root rows). **Step 5:** commit `feat(df): v2 precheck deadlines from the cold-path measurement`.

### Task 17: live merge rows (second run), evidence, accounting

**Files:** `tests/df/live_trust_stand.py` (merge rows), `docs/evidence/2026-11-XX-df-stage3a-acceptance.md`, `TODO.md`.

Rows: seeding candidate with a technical PR → **owner approval on the final head** (H7, two-phase launch) → merge by publisher; approval before the evidence commit does not count; foreign file in an early commit — refusal; finalize on a delivered request — attestation and merge; temporary pre-check timeout — retry gives the same outcome without stopping the root.
- [ ] **Step 1:** rows and offline helper tests; commit `test(df): stage 3a live merge rows`.
- [ ] **Step 2:** owner runs the run; H8.
- [ ] **Step 3:** evidence: runs, cells by rows §10 3a, owner exceptions named; TODO: close `df-installer-stage3-precheck`, `df-trust-history-token`, `df-precheck-admin-digest-crosscheck`, `df-precheck-git-approved-path`.
- [ ] **Step 4:** evidence PR (owner-merge).

## Human Steps

- **H1** (owner decision 2): cleanup `df-roles-probe` — close PR #7, delete branches `agent/codeowners`, `agent/drop-owners-2`, `agent/probe-1`, `agent/self-own`, `brief/probe-6a`, `brief/probe-6b`, fix README ("Throwaway spike"), replace collaborator `ai-prosto` with `betta-tester`.
- **H2** (**open, not confirmed by owner; required before live run 1**). Owner verifies: App 170589886 installation — "Only select repositories", trust repos not covered; App installed on `df-roles-probe`.
- **H3.** Empty public `df-roles-probe-policy`, `df-roles-probe-trust` (O8); human PRs from `setup-trust` templates, rulesets, human merge; `modes.yaml` — `review` for `df-roles-probe`, first activation without preview per O9a (conditions — in evidence).
- **H4.** New classic PAT `betta-tester` and new App 5285716 key → secrets `df-stage3-live`.
- **H5.** Read-only history token — fine-grained "public repositories, read-only" without repo access (owner decision 4) → secret; root writes the profile during the run.
- **H6.** Temporary fine-grained owner PAT, read-only, for two trust repos (O9b) → secret.
- **H7.** Owner approval on the candidate-PR in each cell of the second run.
- **H8.** After each run (including failed ones): revoke PAT, key, tokens; delete secrets.
- **H9.** Re-pin `core` in the umbrella manifest to the stage 3a commit (TODO `df-core-repin-precheck`) — PR in `ai-orchestrators-workspace`, outside this repo; **after live run 2** (owner decision 5).

## Owner Decisions (04.11)

All seven plan questions accepted per recommendations; quotations — owner's words.

1. **v2 deadlines:** "DEADLINE_v2 = 10 × ceil(2 × M / 10), where M — maximum of cold measurement on both OS. History is supported when time ≤ half the deadline. For the other milestones I propose to keep the 2b intervals: D+30, D+50, D+80." — Task 16.
2. **Cleanup `df-roles-probe`** — yes (H1).
3. **Measurement branch** — yes: separate branch, deleted after measurement (Task 15).
4. **History token** — fine-grained, read-only (H5).
5. **Re-pin `core`** — after live run 2 (H9).
6. **`gh` in `install.toml`** — extend `cli set` to `gh`: absolute path and sha256, following `openssl` pattern (Task 2).
7. **2b base on transition:** "Variant (a): empty events, trust.toml absent; otherwise refusal without changes. Known recovery is always preserved." — Task 8, Task 14.

Open: **H2** (App installation check) — before live run 1.

## Out of Scope for This Plan

- 3b: `setup-repo`, `products.toml` via command, product ruleset and CODEOWNERS, `ACT_MODE`, `policy preview`, human processes with `site/` (§3.9), fork-profile spike, live verification of attestations under D7.
- Stage 4: pipeline table `df-launch run`, `verify`.
- Verification of `df-trust` link provenance (PR) — spec A, named prerequisite.

## Self-check

- **Spec coverage:** rows §10 3a → tasks: trust (12, 10, 15), profile and group (12, 14), launch contract (2), candidate/finalize pre-check (3, 6, 7, 11, 14, 17), rewritten history and rollback (5, 8, 15), race and interruptions (8), `source.env` (5), `--rebind` and recovery (8, 14), cold-path measurement (15 → 16), history key O14 (9–12), budget and 65 epochs (6, 14), 2b → 3a update including perimeter base (1, 8, 12, 14), stop with binding (11, 15). §3.9 — 1; §3.10 — 2; §4.1 — 12, 16; §4.5 — 13, 14; §5.2 — 10; §5.4 — 3, 7, 11, 16; §5.5 — 11; §6.1 — 4–11; §6.2 — 12; §8 — 13. Gap — exception §3.9 for human processes (3b).
- **Working state after each task:** `serve` signatures (Tasks 1, 2), `open_snapshot` (Task 2) and `history` (Task 6, optional `head`) change together with their callers; shared types — Task 4 before their consumers; `history_transport` unchanged (gh path — via `token_source`); tree listing updated by each task that extends the closure; guard `test_no_gh_no_binding_stop_served`.
- **Steps:** each test step names the tests; spec values — in Global Constraints and Interfaces; no function bodies.
- **Types:** `ctx_id`, `Route`, `Outcome`, `AcceptedBase`, `PolicyPin`, `Finding`, `RangeDescriptor`, `ROUTE_KINDS` — Task 4, consumers 5–11; v2 verdict binding (Task 7) verified in 10 and 11; `head_sha` = C, `expected_snapshot_sha` = X, `trust_head` = H.
- **Review Focus:** five rows, each with a test in its owning task (8, 8, 11, 1/14, 2).
- **Proportion:** plan is shorter than the spec sections it touches; code — signatures only.
