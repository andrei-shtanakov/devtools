# selfcheck S1 — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** selfcheck stage S1 — a deterministic pipeline of static probes over
devtools that produces a report (JSON + Markdown) with findings for bug / quality /
dead / duplicate / deps / llm-replaceable / selfcheck and a delta against the
previous run.

**Architecture:** package `devtools/selfcheck/`. The core materializes the repo
corpus into a read-only copy, runs probes from the registry (external tools and
own analyzers) under a unified status and canary contract, aggregates findings
by stable key, applies environment policy and allowlist, computes a delta by
file fates, and writes the report to `out/selfcheck/<run_id>/`.

**Tech Stack:** Python ≥3.12 (stdlib + `pyyaml`), pytest; uv group
`selfcheck`: ruff 0.16.9, pyrefly 1.3.1, vulture 2.16, deptry 0.25.1, radon
6.0.1, shellcheck-py 0.11.0.1, actionlint-py 1.7.12.25, zizmor 1.30.1,
semgrep 1.178.0; jscpd 4.3.0 via `npx`.

**Spec:** `docs/superpowers/specs/2026-09-25-selfcheck-design.md`, **rev 5.6**.
The plan covers only stage S1 (§7); S2 `--fleet`, S3, S5 `--judge` are separate
TODO items; S4 is a separate spec.

## Plan type — what is normative

- **Normative:** tests (full code in tasks), the "Interfaces" section, task
  order, Global Constraints, traceability table. A test is the executable form
  of a spec requirement; when a sketch, prose, and test disagree, the test
  wins; when a test and the spec disagree, the spec wins (and the test is
  fixed in a separate commit with an explanation).
- **Non-normative:** implementation sketches. The implementer drives function
  bodies via TDD; a sketch shows the intent and pitfalls, not ready-to-use code.
- **Red phase already run** (2026-09-26, on the files of this plan, after
  review round 2 of the pair): Task 0 fixtures are green (8 passed), each of the
  15 normative modules fails at build time exactly with `ModuleNotFoundError: No
  module named 'selfcheck'`; `ruff check --select F,B,E9,PLE` on the tests is
  clean. The behavior of real tools that the tests rely on has been measured
  (the "Measurements" section in Task 6/7). The first step of each task repeats
  the red check for its module.

## Global Constraints

- Shipped code does not read or resolve paths under `_cowork_output/` (root CLAUDE.md).
- S1 probes do not execute target code: every `ProbeSpec` has
  `executes_target_code = False` (§1.2).
- **All paths are absolute before a probe runs:** `main` resolves `--workspace`,
  `--manifest`, `--out`, `--config`, `--sched-dir` relative to `cwd` immediately
  after argument parsing; `materialize` and `run_probe` reject relative paths
  with `ValueError` (finding M1 from pair review).
- Probes receive only the path to the read-only copy
  `out/selfcheck/<run_id>/src/<repo>/`; caches and output go in
  `out/selfcheck/<run_id>/work/<probe>/<repo>/` (§1.3).
- Git on the source uses only `git ls-files`, `git log`, `git rev-parse`,
  `git diff-index` with `GIT_OPTIONAL_LOCKS=0`; `git status` is not used.
- Target environment is data only: the target's `site-packages` does not enter
  the import path, the target interpreter is not launched; `DEP003` is disabled (§1.5).
- A violated **precondition** (relative path in `materialize`/`run_probe`)
  raises `ValueError` outward. **Any other** probe exception (`select`,
  version check, launch, parse, analyzer) becomes that probe's status
  (`failed` with reason), the run continues; the copy is removed in `finally`.
- Exit codes: 0 / 2 / 3 / 4 (§4.3). `run_id` =
  `YYYYMMDDTHHMMSSZ-<6 hex>`, directory without `exist_ok` (§1).
- Style: type hints, docstrings on public functions, `ruff format` before
  commit; `uv run --frozen --group selfcheck ruff check selfcheck tests/selfcheck`
  and `uv run --frozen --group selfcheck pyrefly check selfcheck` are green after
  each task.
- Tests that use external tools call `require_tool(name)`: without the tool
  — skip; with `SELFCHECK_REQUIRE_TOOLS=1` — fail.

## Review Focus

1. Repo without Python — Python probes `skipped: language` —
   `test_probe_base.py::test_no_inputs_and_language_skip`.
2. Names with spaces and non-ASCII — `test_corpus.py::test_corpus_membership`,
   `test_read_only_copy_and_release`.
3. Tracked file deleted in working copy — `test_corpus_membership`.
4. Tool hangs on launch **or on version check** —
   `test_probe_base.py::test_run_timeout_fails_only_that_probe`,
   `test_version_timeout_fails_without_raising`.
5. Makefile with `\`, `target: ; cmd`, `$(VAR)`, `$(MAKE) x` —
   `test_graph_build.py::test_makefile_roots_continuations_and_make_edges`.

## Traceability table: spec requirement → test

| Spec | Requirement | Test(s) |
|---|---|---|
| §0 p.1, §4.2 | probe summary table; instrument failure — `selfcheck/probe-*` finding; `repo-missing` | `test_probe_base::test_instrument_findings`, `test_select_error_is_a_status_not_an_exception`; `test_run::test_failed_probe_is_a_finding_and_run_continues`, `test_repo_missing_is_finding_and_exit_2` |
| §0 p.2, §3.2.1 | usage class and edges of **every** graph node in the report | `test_graph_classify::test_report_graph_payload` (completeness of node set); `test_run::test_end_to_end_report_delta_and_provenance` |
| §0 p.3, §2.1 | stable `id`, forms C1–C10 | `test_identity` (C1–C10); `test_graph_classify::test_zone_reported_not_dead_and_id_stable`; `test_python_tools::test_deptry_dep002_per_package_distinct` |
| §2.1 | `text_key = null` for anchor rules; deptry key token | `test_graph_classify::test_s1_orphan_likely_roots_never_dead`; `test_dups::test_exact_group_members_carry_qualname`; `test_llm::test_candidates`; `test_deptry_dep002_per_package_distinct` |
| §2.1, §4.3 | duplicate participant identity (repo, path, member) | `test_dups::test_exact_group_members_carry_qualname`, `test_cli_overlap_parsers_and_make_recipes`; `test_delta::test_participant_identity_includes_member` |
| §0 p.5, §1.2 | probes do not execute target code | `test_registry::test_registry_invariants`; `test_python_tools::test_deptry_env_as_data` |
| §1 | `run_id` is unique, directory is not reused | `test_run::test_run_dirs_unique_under_frozen_time`, `test_run_dir_collision_retries_then_gives_up` |
| §1.2 | manifest: dedup by `git_dir`, missing entries, languages | `test_config_manifest::test_manifest_dedup_missing_languages`, `test_manifest_entry_without_git_dir` |
| §1.3 | read-only copy, cleanup, write to copy — visible failure | `test_corpus::test_read_only_copy_and_release`, `test_materialize_never_reuses_dest`; `test_probe_base::test_write_to_corpus_is_visible_failure`; each `test_clean_repo_ok_on_read_only_copy` |
| §1.3 | absolute paths (M1) | `test_corpus::test_materialize_requires_absolute_paths`; `test_probe_base::test_relative_paths_are_rejected`; `test_run::test_relative_out_from_make_style_cwd` |
| §1.3, §6.2 | source unchanged (including git index) after **all** probes, `out/` inside checkout | `test_corpus::test_source_untouched_including_index`; `test_run::test_end_to_end_report_delta_and_provenance`, `test_full_registry_leaves_source_untouched` |
| §1.3 | `cwd` exception for deptry: exclusions actually apply, foreign canaries not bypassed | `test_python_tools::test_deptry_excludes_really_apply` |
| §1.3 | copy cleanup; cleanup failure — warning | `test_run::test_cleanup_failure_is_a_warning`; `test_run::test_failed_probe_is_a_finding_and_run_continues` |
| §1.4 | corpus, roles, `diagnostic-output` without edges | `test_corpus::test_corpus_membership`; `test_config_manifest::test_default_roles`, `test_configured_roles_win`; `test_graph_build::test_diagnostic_output_gives_nothing` |
| §1.5 | environment modes, mapping keys, `DEP003 off`; target environment hooks do not execute | `test_env::*`; `test_python_tools::test_deptry_env_as_data` |
| §3.1 | pyrefly: `--preset default` without own config, own preset when `pyrefly.toml` present | `test_python_tools::test_pyrefly_default_preset_without_own_config`, `test_pyrefly_configured_repo_keeps_its_preset` |
| §2.2, §2.3 | severity/confidence for linters, vulture, duplicates, llm | `test_python_tools::test_ruff_reports_repo_violation`, `test_vulture_confidence_scale`; `test_other_tools::test_jscpd_clone_reported_coverage`; `test_dups::test_exact_group_members_carry_qualname`, `test_cli_overlap_parsers_and_make_recipes`; `test_llm::test_candidates` |
| §2.3 | dead: matrix D1–D12, caps | `test_graph_classify::test_dead_matrix`, `test_d12_plist_makes_live`, `test_s1_orphan_likely_roots_never_dead` |
| §2.4 | allowlist: required fields, `file:` covers file, expiry | `test_config_manifest::test_bad_config_raises`, `test_file_anchor_covers_its_file`, `test_expired_entry_becomes_finding` |
| §3.1, §4.2, §6.2 | **every real probe**: clean repo on read-only copy → ok; parse error in one file → `partial`; canary rule disabled in registry → `canary-missed`; radon cc+mi | `test_python_tools::test_clean_repo_ok_on_read_only_copy`, `test_parse_error_in_one_file_is_partial`, `test_canary_rule_disabled_in_registry_is_missed`, `test_radon_cc_and_mi`; same in `test_other_tools` (jscpd — no parse matrix: it is not a parser); `test_dups::test_parse_error_is_partial`; `test_llm::test_python_parse_error_is_partial`; `test_graph_classify::test_syntax_error_in_source_is_partial` |
| §3.2.1 | launch target ≠ file argument; `-m`; imports; edge sources; units | `test_graph_build::*` |
| §3.2.2 | roots are not dead; broken-root (make/skill/CLI); root-stale | `test_graph_build::test_broken_roots`; `test_graph_classify::test_broken_and_stale_roots`, `test_s1_orphan_likely_roots_never_dead` |
| §3.2.3 | resolver forms (`with_name`, `.parent`, `os.path`, `$SCRIPT_DIR`, `BASH_SOURCE`, wrappers), zones (suffix, directory, `getattr`, glob, `"$cmd"`), entry-points — edge | `test_graph_resolver::*`; `test_graph_build::test_runbook_console_and_uv_project_and_entry_points` |
| §3.2.1 | local composite-action, `.timer` with `Unit=`, `console`-runbook, `uv run --project` | `test_graph_build::test_local_composite_action_and_timer_unit`, `test_runbook_console_and_uv_project_and_entry_points` |
| §3.2.4 | surface: fleet, plists, per-file history | `test_graph_classify::test_report_graph_payload`; `test_run::test_end_to_end_report_delta_and_provenance` |
| §3.3 | exact/structural, decorators and annotations matter, Jaccard | `test_dups::*` |
| §3.4 | sites A (list and variable), B (SDK), C (HTTP), D (config); endpoint without call — not a site; prompt invisible statically — inventory only; candidate threshold | `test_llm::test_candidates`, `test_inventory_mechanisms`, `test_features_and_exclusion` |
| §4.1 | canary = rule + anchor; input forms; coverage as set; jscpd narrows expected inputs | `test_probe_base::test_canary_right_rule_wrong_anchor_is_missed`, `test_reported_coverage_missing_input_is_partial`, `test_no_inputs_and_language_skip` (canary does not run when `skipped`); `test_python_tools::test_deptry_excludes_really_apply`; `test_other_tools::test_jscpd_clone_reported_coverage` |
| §4.2 | statuses and their conditions | `test_probe_base::*`; `test_python_tools::test_vulture_syntax_error_on_stderr_is_partial` |
| §4.3 | fates, Δ1–Δ4, `changed`, `unverified` in `related[]`, comparability key (env mode, repo config, logic version and `[roles]`/`[corpus]` of own analyzers), instrument finding fates | `test_delta::*`; `test_probe_base::test_internal_analyzer_contract`; `test_python_tools::test_ruff_repo_config_enters_config_hash` |
| §4.3 | exit codes 0/2/3/4 | `test_run::test_exit_codes`, `test_bad_config_and_unknown_repo_exit_4`, `test_report_write_failure_exit_4`, `test_repo_missing_is_finding_and_exit_2` |
| §7 S1 | acceptance on devtools | Task 14, steps 6–7 |

## Interfaces (normative)

Names, signatures, and fields below are used by tests; they cannot be renamed
without editing the tests.

- `selfcheck.model`: `Confidence` (`CANDIDATE`/`LIKELY`/`CONFIRMED`);
  `cap(value, limit) -> Confidence`; `Location(path: str, line: int)` (frozen,
  order); `Finding(rule, category, severity, confidence, owner_repo, anchor,
  locations, text_key=None, group=None, related=[], evidence=[],
  suggestion="", judge=None)` with properties `probe`, `occurrences`, `id` and
  `to_json()`; `make_text_key(text) -> str`; `finding_id(rule, owner_repo,
  anchor, text_key) -> str` (for `dup:*` without `owner_repo`);
  `aggregate(findings) -> list[Finding]` (merge by `id`, sort by `id`).
- `selfcheck.anchors.python_anchor(source, path, line) -> str` — `func:` for a
  line inside a function, otherwise `file:` (and on `SyntaxError`).
- `selfcheck.roles`: `Role` (`source`, `skill-root`, `test`, `documentation`,
  `diagnostic-output`, `canary`); `glob_match(pattern, path)`;
  `role_of(path, extra=None) -> Role` (configured roles take priority over defaults).
- `selfcheck.config`: `ConfigError(ValueError)`; `load_config(path) -> Config`
  (`allow`, `roles: dict[str, tuple[str, ...]]`, `corpus_exclude`, `sha1`;
  no file — empty config and `sha1 = sha1(b"")`);
  `apply_allowlist(findings, config, today) -> AllowResult(kept, suppressed,
  expired)`.
- `selfcheck.manifest.load_manifest(manifest, workspace) -> ManifestInfo(
  entries_read, repos: tuple[RepoEntry(name, path: absolute, languages)],
  missing: tuple[str, ...])`.
- `selfcheck.corpus`: `list_corpus(repo, exclude=()) -> list[str]`;
  `materialize(repo, files, dest, extra_files)` (ValueError on
  relative `dest`, FileExistsError on existing); `release(dest) ->
  str | None`; `last_commit_ts(repo, rel) -> int | None`; `repo_state(repo) ->
  {"head": str, "dirty": bool}`; `snapshot_hashes(root) -> dict[str, str]`.
- `selfcheck.env`: `EnvInfo(mode, stale=False, site_packages=None,
  python_version=None)`; `detect_env(repo)`; `package_module_map(site,
  pyproject) -> str`; `apply_env_policy(findings, env) -> (kept,
  counts_by_rule)`.
- `selfcheck.probes.base`: `Canary(relpath, content, expect_rule,
  expect_anchor)`; `RepoTarget(name, source, copy, languages, corpus, env,
  roles={}, corpus_exclude=(), sched_dir=None, fleet="absent", now=0.0)`; `ProbeCtx(target, work,
  inputs)`; `ParseResult(findings, processed_paths=None, skipped=[],
  diagnostics=[], notes: list[str]=[], extra={})`; `ProbeStatus`; `ProbeResult(probe,
  repo, status, reason="", tool_version=None, argv=[], exit_code=None,
  canary=None, coverage={}, diagnostics=[], findings=[], extra={}, rules=(),
  duration=0.0, config_hash="")` with `to_json()`; `ProbeSpec(name, languages,
  input_mode, select, canary, coverage="declared", executes_target_code=False,
  rules=(), logic_version=0, binary=None, version_args=("--version",),
  version_range=None (half-open interval `[low, high)`), version_timeout=60,
  normal_codes=frozenset({0}), cwd="work" | "copy", argv=None, parse=None,
  analyze=None, config_suppresses=<never>, expected_files=None,
  config_files=(), timeout=900)`;
  `canary_files(specs)`; `run_probe(spec, target, work_root, *,
  runner=subprocess.run, which=shutil.which) -> ProbeResult`;
  `instrument_findings(results) -> list[Finding]`.
  `coverage` keys: `mode`, `input_mode`, `passed` (list of inputs without
  canary), `unprocessed`, `skipped`, `expected_files` (list), `notes`
  (`list[str]`). `ProbeResult.canary` — `"hit"`, `"missed"` or `None`
  (probe `skipped`). For own analyzers `tool_version =
  "selfcheck <version>/logic <logic_version>"`, `config_hash` — sha1 of
  `roles` and `corpus_exclude` of the target. Instrument findings — anchor
  `probe:<repo>#<probe>`, rules `selfcheck/probe-failed|partial|unavailable`,
  `selfcheck/repo-missing`, `selfcheck/allow-expired`. Cap evidence —
  `{"kind": "cap", "detail": "P1".."P5"}`.
- `selfcheck.probes.common`: `rel_path(ctx, raw)`, `source_text(ctx, rel)`,
  `copy_paths(ctx)`, `line_finding(ctx, rule, rel, line, *, category,
  severity, confidence=LIKELY, message="", key_text=None)`, `config_hash(copy,
  names)`.
- `selfcheck.probes.python_tools`: `RUFF`, `PYREFLY`, `VULTURE`, `RADON`,
  `DEPTRY`, `PYTHON_PROBES`; rules `ruff/<code>`, `pyrefly/<name>`,
  `vulture/<words up to first quote joined by hyphens>`, `radon/cc-<rank>`,
  `radon/mi-<rank>` (anchor `file:`), `deptry/<code>`.
- `selfcheck.probes.other_tools`: `SHELLCHECK`, `ACTIONLINT`, `ZIZMOR`,
  `JSCPD`, `OTHER_PROBES`, `shell_files(target)`, `workflow_files(target)`.
  `JSCPD.select` is already narrowed per rule §4.1 (known format, ≥ 5 lines):
  empty narrowed set → `skipped: no-inputs`, not `zero-processed`.
  `RUFF.config_files ⊇ {"pyproject.toml", "ruff.toml", ".ruff.toml"}`.
- `selfcheck.graph.model`: `NodeKind` (`file`, `make`, `skill`, `workflow`,
  `cli`, `unit`), `Node(anchor, kind, path, name, root=False,
  executable=False)`, `EdgeKind` (`make`, `ci`, `import`, `exec`, `entry`,
  `skill`, `sched`, `runbook`, `fleet`, `test`, `doc`), `NON_EXEC`, `Edge(target,
  kind, where)`, `Zone(caller, members, reason)`, `Graph(nodes, edges, zones,
  mentions: {anchor: [path]}, broken: [(root_anchor, Location, token)],
  errors, plists: list[str], root_texts)` with `incoming(anchor)`. Node anchors: `file:<p>`, `make:<p>#<t>`, `skill:<p>`,
  `workflow:<p>#<job>`, `cli:<name>`, `unit:<p>`.
- `selfcheck.graph.commands`: `build_index(files, pyproject_text) -> Index`;
  `scan_command(cmd, base, index, *, shell_vars) -> Scan(targets, mentions,
  missing, unresolved)`.
- `selfcheck.graph.build`: `build_graph(files, root, role, *, repo_name,
  sched_dir) -> Graph`; `make_recipes(text) -> dict[str, list[tuple[int,
  str]]]`.
- `selfcheck.graph.classify`: `Surface(fleet, sched_dir, plists)`,
  `NodeFacts(klass, root, in_zone, history, age_days, mentioned)`,
  `dead_confidence(facts, surface) -> (Confidence | None, caps)`,
  `klass_of(graph, anchor)`, `classify(graph, *, repo, surface, ages, now)`.
- `selfcheck.graph.probe.USAGE_GRAPH`; `extra["graph"]` — **all** graph nodes of the
  repo: `{anchor: {"class": str, "root": bool, "edges": [{"kind", "from":
  "<path>:<line>"}]}}`; `extra["surface"]` = `{"fleet", "sched_dir",
  "plists", "history": {path: bool}}` (history — per file nodes).
- `selfcheck.dups`: `function_hashes(source, path) -> list[FuncHash(path,
  qualname, line, exact, structural, literals)]`, `dup_findings(hashes,
  repo)`, `overlaps(a, b) -> bool`, `AST_DUP`, `CLI_OVERLAP`; participants in
  `related` have a `member` field.
- `selfcheck.llm`: `python_features(source, line) -> (features, excluded)`,
  `LLM_SITES`; `extra["inventory"]` — rows `{path, line, mechanism (A–D),
  rule, candidate, features}`.
- `selfcheck.delta`: `RunSnapshot(run_id, scope, materialized, probe_keys,
  corpus, sources, findings)` with `to_json`/`from_json`; `probe_keys` keys —
  `"<probe>@<repo>"`; `comparability_key(result, *, env_mode, surface,
  run_dir) -> str | None`; `Fate`; `fate(cur, base, repo, path, probe)`;
  `compute_delta(base, cur) -> (statuses: {id: status}, gone: [{id, status,
  anchor}])` — former participants of a surviving duplicate whose fate is outside
  {checked, deleted} are appended to `cur.findings[id]["related"]` with
  `"unverified": True`.
- `selfcheck.registry.REGISTRY`; `selfcheck.report.new_run_dir(out_root, now,
  token=...) -> (run_id, path)`, `find_baseline(out_root, current)`,
  `write_report(run_dir, doc)`; `selfcheck.run.exit_code(results)`,
  `selfcheck.run.main(argv=None, registry=REGISTRY) -> int` — prints path of
  `report.md`; `run.write_report` and `run.release` — names in module `run`
  (tests patch them). CLI: `--workspace`, `--manifest`, `--repo`
  (repeatable; default `devtools`), `--sched-dir`, `--path`
  (repeatable corpus glob), `--probe` (repeatable), `--out` (default
  `out/selfcheck`), `--config` (default `selfcheck.toml`).
- Report document: `run` (`run_id`, `host`, `scope`, `repos[r].head/dirty`,
  `manifest`, `surface` with `plists`, `env`, `config_sha1`, `warnings`),
  `probes[]` (`ProbeResult.to_json()` + `key`, `rules`), `findings`,
  `suppressed`, `suppressed_no_env`, `graph[repo][anchor]`, `delta`
  (`statuses`, `gone`), `inventory.llm`, `snapshot`.

---

### Task 0: fixtures and red phase

**Files:** Create `tests/selfcheck/__init__.py` (empty),
`tests/selfcheck/helpers.py`, `tests/selfcheck/test_fixtures.py`.

`tests/selfcheck/helpers.py`:

```python
"""Fixture builders for selfcheck tests.

Deliberately free of ``selfcheck`` imports: ``test_fixtures.py`` checks these
builders before any implementation exists (red phase, plan Task 0).
"""

from __future__ import annotations

import os
import plistlib
import shutil
import subprocess
import sys
import textwrap
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

REQUIRE_TOOLS = os.environ.get("SELFCHECK_REQUIRE_TOOLS") == "1"
NOW_DT = datetime(2026, 9, 26, 12, 0, tzinfo=UTC)
NOW = NOW_DT.timestamp()


def require_tool(name: str) -> None:
    """Skip when ``name`` is absent; fail instead when tools are required."""
    if shutil.which(name) is not None:
        return
    if REQUIRE_TOOLS:
        pytest.fail(f"{name} missing while SELFCHECK_REQUIRE_TOOLS=1")
    pytest.skip(f"{name} not installed (uv run --group selfcheck)")


def ago(days: int) -> str:
    """ISO date ``days`` before the fixed test clock NOW."""
    return (NOW_DT - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")


def git(repo: Path, *args: str, date: str | None = None) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@x.invalid"}
    if date is not None:
        env |= {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
    proc = subprocess.run(["git", "-C", str(repo), *args], check=True, env=env,
                          capture_output=True, text=True)
    return proc.stdout


def write(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        if text.startswith("#!"):
            path.chmod(0o755)


def commit(repo: Path, files: dict[str, str], *, date: str) -> None:
    """Write and commit exactly ``files`` (never ``git add -A``)."""
    write(repo, files)
    git(repo, "add", "--", *files, date=date)
    git(repo, "commit", "-q", "-m", "fixture", date=date)


def make_repo(root: Path, files: dict[str, str], *, date: str = "") -> Path:
    """git repo at ``root`` with one commit of ``files`` (default: 90 days old)."""
    root.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    commit(root, files, date=date or ago(90))
    return root


def tracked(repo: Path) -> set[str]:
    """Tracked paths, NUL-separated (spaces and non-ASCII names intact)."""
    return {p for p in git(repo, "ls-files", "-z").split("\0") if p}


# ---- named fixtures ------------------------------------------------------------

def corpus_repo(tmp: Path) -> Path:
    """Task 3: every corpus membership case in one repo."""
    root = make_repo(tmp / "r", {
        "a.py": "print(1)\n",
        "with space.sh": "#!/bin/sh\necho hi\n",
        "unicode.py": "x = 1\n",
        "gone.py": "x = 2\n",
        ".gitignore": ".venv/\nout/\n",
        "vendor/lib.py": "y = 1\n",
    })
    (root / "gone.py").unlink()
    (root / "untracked.py").write_text("z = 1\n")
    (root / ".venv").mkdir()
    (root / ".venv" / "x.py").write_text("")
    (root / "link.py").symlink_to(root / "a.py")
    return root


def fake_venv(repo: Path, *, version: str = "3.12.1", evil_marker: Path | None = None
              ) -> Path:
    """A .venv with PyYAML metadata only; optional startup hooks writing a marker."""
    site = repo / ".venv" / "lib" / f"python{version.rsplit('.', 1)[0]}" / "site-packages"
    dist = site / "PyYAML-6.0.3.dist-info"
    dist.mkdir(parents=True)
    (dist / "METADATA").write_text("Metadata-Version: 2.1\nName: PyYAML\n\nbody\n")
    (dist / "top_level.txt").write_text("_yaml\nyaml\n")
    rec = site / "tomli-2.0.dist-info"
    rec.mkdir()
    (rec / "METADATA").write_text("Name: tomli\n")
    (rec / "RECORD").write_text("tomli/__init__.py,,\ntomli-2.0.dist-info/METADATA,,\n")
    if evil_marker is not None:
        (site / "sitecustomize.py").write_text(f"open({str(evil_marker)!r}, 'w')\n")
        (site / "evil.pth").write_text(f"import os; open({str(evil_marker)!r}, 'w')\n")
    (repo / ".venv" / "pyvenv.cfg").write_text(f"home = /x\nversion_info = {version}\n")
    return site


def fake_tool(folder: Path, *, version: str = "1.2.3", code: int = 1,
              emit_repo: bool = True, emit_canary: bool = True,
              canary_line: int = 1, stdout: str | None = None, sleep: float = 0.0,
              version_sleep: float = 0.0, write_copy: bool = False,
              unprocessed: str | None = None) -> Path:
    """A scriptable stand-in for an external linter (Task 5).

    Emits one JSON item per input; canary inputs get code ``CAN`` at
    ``canary_line``; ``processed`` lists every input except those ending with
    ``unprocessed`` (``"*"`` drops all) — independent of argument order.
    """
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / "fake-tool"
    script.write_text(textwrap.dedent(f"""\
        #!{sys.executable}
        import json, pathlib, sys, time
        args = sys.argv[1:]
        if args == ["--version"]:
            time.sleep({version_sleep})
            print("fake {version}")
            sys.exit(0)
        time.sleep({sleep})
        if {write_copy!r}:
            try:
                pathlib.Path(args[0]).parent.joinpath("new.py").write_text("")
            except PermissionError as exc:
                print(f"Permission denied: {{exc}}", file=sys.stderr)
                sys.exit(2)
        out = []
        for a in args:
            can = ".selfcheck-canary" in a
            if (can and {emit_canary!r}) or (not can and {emit_repo!r}):
                out.append({{"path": a, "line": {canary_line} if can else 1,
                            "code": "CAN" if can else "X"}})
        drop = {unprocessed!r}
        processed = [a for a in args if not (drop == "*" or (drop and a.endswith(drop)))]
        text = {stdout!r}
        print(text if text is not None else json.dumps(
            {{"items": out, "processed": processed}}))
        sys.exit({code})
        """))
    script.chmod(0o755)
    return script


def require_npx_package(spec: str) -> None:
    """Skip/fail unless ``npx`` can actually run ``spec`` (network, cache)."""
    require_tool("npx")
    try:
        ok = subprocess.run(["npx", "--yes", spec, "--version"], capture_output=True,
                            timeout=180).returncode == 0
    except subprocess.TimeoutExpired:
        ok = False
    if not ok:
        if REQUIRE_TOOLS:
            pytest.fail(f"npx cannot run {spec} while SELFCHECK_REQUIRE_TOOLS=1")
        pytest.skip(f"npx cannot run {spec}")


def plist_dir(tmp: Path, args: list[str], name: str = "dev.atp.x.plist") -> Path:
    folder = tmp / "agents"
    folder.mkdir(exist_ok=True)
    with (folder / name).open("wb") as handle:
        plistlib.dump({"ProgramArguments": args}, handle)
    return folder


USAGE_FILES = {
    "Makefile": 'help:\n\t@echo "make go"\ngo: ; @python3 ./live.py\n',
    "live.py": 'if __name__ == "__main__":\n    pass\n',
    "orphan.py": 'if __name__ == "__main__":\n    pass\n',
    "skills/s/SKILL.md": "no calls\n",
}


def workspace(tmp: Path, files: dict[str, str] | None = None, *,
              date: str = "") -> Path:
    """Task 14: a workspace with one-repo manifest and a devtools repo."""
    make_repo(tmp / "devtools", {
        ".gitignore": "out/\n",
        "pyproject.toml": '[project]\nname = "d"\nversion = "0"\n[tool.ruff]\n',
        **USAGE_FILES, **(files or {})}, date=date)
    (tmp / "m.toml").write_text('[tools.devtools]\ngit_dir = "devtools"\n')
    return tmp


def mi_rank_c_source() -> str:
    """A function radon 6.0.1 ranks MI 'C' (checked: mi 0.0)."""
    lines = ["def tangled(a, b, c, d):", "    total = 0"]
    for i in range(45):
        lines.append(f"    if a * {i} + b > c - {i} and d != {i} or a % {i + 1} == b // {i + 2}:")
        body = (f"        total += (a ** 2 + b * {i}) / (c + {i + 1}) - d * {i}"
                f" + (a - b) * (c + d) % {i + 3}")
        lines += [body] * 6
        lines.append(f"    elif b << 1 > {i} ^ c:")
        lines.append(f"        total -= (a | b) & (c ^ d) + {i}")
    lines.append("    return total")
    return "\n".join(lines) + "\n"
```

`tests/selfcheck/test_fixtures.py`:

```python
"""Task 0: fixture builders are correct before any implementation exists."""

from __future__ import annotations

import json
import os
import plistlib
import subprocess
from pathlib import Path

from tests.selfcheck.helpers import (
    NOW,
    ago,
    commit,
    corpus_repo,
    fake_tool,
    fake_venv,
    git,
    make_repo,
    plist_dir,
    tracked,
    workspace,
)


def test_commit_adds_only_listed_files(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "r", {"a.py": ""})
    (repo / "untracked.py").write_text("")
    commit(repo, {"b.py": ""}, date=ago(10))
    assert tracked(repo) == {"a.py", "b.py"}


def test_commit_dates_follow_fixed_clock(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "r", {"a.py": ""}, date=ago(200))
    ts = int(git(repo, "log", "-1", "--format=%ct").strip())
    assert 199 < (NOW - ts) / 86400 < 201


def test_corpus_repo_shape(tmp_path: Path) -> None:
    repo = corpus_repo(tmp_path)
    assert "gone.py" in tracked(repo) and not (repo / "gone.py").exists()
    assert "untracked.py" not in tracked(repo) and (repo / "untracked.py").exists()
    assert (repo / "link.py").is_symlink()
    assert "with space.sh" in tracked(repo) and "unicode.py" in tracked(repo)
    assert os.access(repo / "with space.sh", os.X_OK)
    others = git(repo, "ls-files", "-z", "--others", "--exclude-standard").split("\0")
    assert ".venv/x.py" not in others


def test_fake_venv_layout(tmp_path: Path) -> None:
    marker = tmp_path / "EXECUTED"
    site = fake_venv(tmp_path, evil_marker=marker)
    assert site.name == "site-packages" and site.parent.name == "python3.12"
    assert (site / "PyYAML-6.0.3.dist-info" / "top_level.txt").read_text().split() == [
        "_yaml", "yaml"]
    assert (site / "sitecustomize.py").exists() and (site / "evil.pth").exists()
    assert not marker.exists()


def run_tool(tool: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(tool), *args], capture_output=True, text=True,
                          timeout=20)


def test_fake_tool_contract(tmp_path: Path) -> None:
    tool = fake_tool(tmp_path / "bin", unprocessed=".py")
    assert run_tool(tool, "--version").stdout.strip() == "fake 1.2.3"
    proc = run_tool(tool, "/x/a.py", "/x/.selfcheck-canary/fake/c.py")
    data = json.loads(proc.stdout)
    assert proc.returncode == 1
    assert [i["code"] for i in data["items"]] == ["X", "CAN"]
    assert data["processed"] == []
    whole = json.loads(run_tool(fake_tool(tmp_path / "b2", unprocessed="b.py"),
                                "/x/.selfcheck-canary/c.py", "/x/b.py", "/x/a.py").stdout)
    assert whole["processed"] == ["/x/.selfcheck-canary/c.py", "/x/a.py"]


def test_fake_tool_write_to_read_only_dir(tmp_path: Path) -> None:
    folder = tmp_path / "ro"
    folder.mkdir()
    (folder / "a.py").write_text("")
    folder.chmod(0o555)
    try:
        proc = run_tool(fake_tool(tmp_path / "bin", write_copy=True),
                        str(folder / "a.py"))
    finally:
        folder.chmod(0o755)
    assert proc.returncode == 2 and "Permission denied" in proc.stderr


def test_plist_dir(tmp_path: Path) -> None:
    folder = plist_dir(tmp_path, ["/w/repo/job.py"])
    with (folder / "dev.atp.x.plist").open("rb") as handle:
        assert plistlib.load(handle)["ProgramArguments"] == ["/w/repo/job.py"]


def test_workspace_layout(tmp_path: Path) -> None:
    ws = workspace(tmp_path)
    repo = ws / "devtools"
    assert {"Makefile", "live.py", "orphan.py", "pyproject.toml",
            "skills/s/SKILL.md", ".gitignore"} <= tracked(repo)
    assert (ws / "m.toml").read_text().startswith("[tools.devtools]")
    ts = int(git(repo, "log", "-1", "--format=%ct").strip())
    assert (NOW - ts) / 86400 > 60
```

- [ ] **Step 1:** `uv run --frozen pytest tests/selfcheck/test_fixtures.py -q` → 8 passed.
- [ ] **Step 2:** commit `test(selfcheck): fixtures and their self-check`.

Each subsequent task starts the same way: place its test file, run it and
confirm that the failure is a `ModuleNotFoundError` / `ImportError` on a
not-yet-existing selfcheck module or name, not an error in the test itself.

---

### Task 1: finding model, anchors, tool group

**Files:** `pyproject.toml`, `uv.lock` (group `selfcheck`); `selfcheck/__init__.py`,
`selfcheck/model.py`, `selfcheck/anchors.py`; test `tests/selfcheck/test_identity.py`.

- [ ] **Step 1:** tool group:

```bash
uv add --group selfcheck ruff==0.16.9 pyrefly==1.3.1 vulture==2.16 \
  deptry==0.25.1 radon==6.0.1 shellcheck-py==0.11.0.1 \
  actionlint-py==1.7.12.25 zizmor==1.30.1 semgrep==1.178.0
```

- [ ] **Step 2:** test (red):

`tests/selfcheck/test_identity.py`:

```python
"""Task 1 — finding identity, spec §2.1 forms C1–C10."""

from __future__ import annotations

import random

from selfcheck.anchors import python_anchor
from selfcheck.model import Confidence, Finding, Location, aggregate, cap, finding_id, make_text_key

SRC = """def alpha():
    x = eval("1")
    y = eval("1")
    return x + y


def beta():
    return eval("2")
"""


def raw(rule: str, source: str, line: int, path: str = "m.py") -> Finding:
    text = source.splitlines()[line - 1]
    return Finding(rule=rule, category="bug", severity="medium",
                   confidence=Confidence.LIKELY, owner_repo="devtools",
                   anchor=python_anchor(source, path, line),
                   locations=[Location(path, line)], text_key=make_text_key(text))


def ids(findings: list[Finding]) -> set[str]:
    return {f.id for f in aggregate(findings)}


def test_c1_insert_above_keeps_id() -> None:
    assert raw("ruff/S307", SRC, 8).id == raw("ruff/S307", "\n\n" + SRC, 10).id


def test_c2_c3_identical_lines_aggregate() -> None:
    same = SRC.replace('    y = eval("1")', '    x = eval("1")')
    two = aggregate([raw("ruff/S307", same, 2), raw("ruff/S307", same, 3)])
    one = aggregate([raw("ruff/S307", SRC.replace('    y = eval("1")\n', ""), 2)])
    assert len(two) == 1 and two[0].occurrences == 2
    assert two[0].id == one[0].id and one[0].occurrences == 1


def test_c4_changed_text_changes_id() -> None:
    changed = SRC.replace('return eval("2")', 'return eval("3")')
    assert raw("ruff/S307", SRC, 8).id != raw("ruff/S307", changed, 8).id


def test_c5_c6_new_anchor_new_id() -> None:
    renamed = SRC.replace("def beta", "def gamma")
    assert raw("ruff/S307", SRC, 8).anchor == "func:m.py::beta"
    assert raw("ruff/S307", renamed, 8).id != raw("ruff/S307", SRC, 8).id


def test_c7_two_rules_two_findings() -> None:
    assert len(ids([raw("ruff/S307", SRC, 8), raw("pyrefly/x", SRC, 8)])) == 2


def test_c8_probe_order_irrelevant() -> None:
    items = [raw("ruff/S307", SRC, n) for n in (2, 3, 8)]
    shuffled = items[:]
    random.Random(1).shuffle(shuffled)
    assert ids(items) == ids(shuffled)


def test_c9_whitespace_inside_line_ignored() -> None:
    spaced = SRC.replace('return eval("2")', 'return   eval( "2")'.replace("( ", "("))
    assert raw("ruff/S307", SRC, 8).id == raw("ruff/S307", spaced, 8).id


def test_c10_dup_id_excludes_owner() -> None:
    assert (finding_id("ast-dup/exact", "devtools", "dup:exact:abc", None)
            == finding_id("ast-dup/exact", "maestro", "dup:exact:abc", None))


def test_module_level_and_broken_source_get_file_anchor() -> None:
    assert python_anchor("x = 1\n", "m.py", 1) == "file:m.py"
    assert python_anchor("def f(:\n", "m.py", 1) == "file:m.py"


def test_cap_takes_lower() -> None:
    assert cap(Confidence.CONFIRMED, Confidence.LIKELY) is Confidence.LIKELY
    assert cap(Confidence.CANDIDATE, Confidence.LIKELY) is Confidence.CANDIDATE
```

**Sketch.** `finding_id` — sha1 of `rule|owner_repo|anchor|text_key` (for
`dup:*` — `rule|anchor`), first 8 hex with prefix `sc-`. `make_text_key` —
sha1 of the string after `" ".join(text.split())`. `aggregate` merges by `id`
the sets `locations`, `evidence`, `related`. `python_anchor` — the most
deeply nested function (not class) whose `lineno..end_lineno` contains the line.

- [ ] **Step 3:** implement, green run, lint, types, commit
  `feat(selfcheck): finding model and stable id (§2.1)`.

---

### Task 2: roles, config and allowlist, manifest

**Files:** `selfcheck/roles.py`, `selfcheck/config.py`, `selfcheck/manifest.py`;
test `tests/selfcheck/test_config_manifest.py`.

`tests/selfcheck/test_config_manifest.py`:

```python
"""Task 2 — roles (§1.4), selfcheck.toml and allowlist (§2.4), manifest (§1.2)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from selfcheck.config import ConfigError, apply_allowlist, load_config
from selfcheck.manifest import load_manifest
from selfcheck.model import Confidence, Finding, Location
from selfcheck.roles import Role, glob_match, role_of


@pytest.mark.parametrize(("path", "role"), [
    (".selfcheck-canary/ruff/canary.py", Role.CANARY),
    ("selfcheck_canary/__init__.py", Role.CANARY),
    ("reports/2026-07-10-x.md", Role.DIAGNOSTIC_OUTPUT),
    ("skills/fleet-check/SKILL.md", Role.SKILL_ROOT),
    (".claude/skills/kb/SKILL.md", Role.SKILL_ROOT),
    ("authored/skills/kb-search/SKILL.md", Role.SKILL_ROOT),
    (".claude/commands/do.md", Role.SKILL_ROOT),
    ("tests/test_x.py", Role.TEST),
    ("governance/test_helper.py", Role.TEST),
    ("README.md", Role.DOCUMENTATION),
    ("docs/runbook.txt", Role.DOCUMENTATION),
    ("issue_worker.py", Role.SOURCE),
    ("skills/fleet-check/extra/SKILL.md", Role.DOCUMENTATION),
])
def test_default_roles(path: str, role: Role) -> None:
    assert role_of(path) is role


def test_glob_semantics() -> None:
    assert glob_match("skills/*/SKILL.md", "skills/a/SKILL.md")
    assert not glob_match("skills/*/SKILL.md", "skills/a/b/SKILL.md")
    assert glob_match("**/*.md", "a/b/c.md") and glob_match("**/*.md", "c.md")


def test_configured_roles_win() -> None:
    assert role_of("notes/x.md", {"diagnostic-output": ["notes/**"]}) is Role.DIAGNOSTIC_OUTPUT


def cfg_file(tmp: Path, text: str) -> Path:
    path = tmp / "selfcheck.toml"
    path.write_text(text)
    return path


def test_missing_config_is_empty(tmp_path: Path) -> None:
    cfg = load_config(tmp_path / "absent.toml")
    assert cfg.allow == () and cfg.corpus_exclude == () and cfg.roles == {}


@pytest.mark.parametrize("body", [
    '[[allow]]\nanchor = "file:x.py"\nuntil = 2027-01-01\n',
    '[[allow]]\nanchor = "file:x.py"\nreason = "r"\n',
    '[[allow]]\nreason = "r"\nuntil = 2027-01-01\n',
    '[[allow]]\nanchor = "file:x.py"\nreason = "r"\nuntil = "2027-01-01"\n',
    '[roles]\nbogus = ["x"]\n',
    "not toml ===",
])
def test_bad_config_raises(tmp_path: Path, body: str) -> None:
    with pytest.raises(ConfigError):
        load_config(cfg_file(tmp_path, body))


def finding(anchor: str) -> Finding:
    return Finding(rule="ruff/X", category="bug", severity="low",
                   confidence=Confidence.LIKELY, owner_repo="devtools",
                   anchor=anchor, locations=[Location("x.py", 1)])


def test_file_anchor_covers_its_file(tmp_path: Path) -> None:
    cfg = load_config(cfg_file(tmp_path, '[[allow]]\nanchor = "file:issue_console.py"\n'
                               'reason = "owner"\nuntil = 2027-01-01\n'))
    items = [finding("func:issue_console.py::main"), finding("file:issue_console.py"),
             finding("llm:issue_console.py::run"), finding("func:other.py::f"),
             finding("func:issue_console.pyx::f")]
    res = apply_allowlist(items, cfg, date(2026, 9, 26))
    assert [f.anchor for f in res.kept] == ["func:other.py::f", "func:issue_console.pyx::f"]
    assert len(res.suppressed) == 3 and res.expired == []


def test_expired_entry_becomes_finding(tmp_path: Path) -> None:
    cfg = load_config(cfg_file(tmp_path, '[[allow]]\nanchor = "file:a.py"\n'
                               'reason = "r"\nuntil = 2026-01-01\n'))
    res = apply_allowlist([finding("file:a.py")], cfg, date(2026, 9, 26))
    assert len(res.kept) == 1
    assert [f.rule for f in res.expired] == ["selfcheck/allow-expired"]


def test_manifest_dedup_missing_languages(tmp_path: Path) -> None:
    (tmp_path / "a" / ".git").mkdir(parents=True)
    (tmp_path / "a" / "pyproject.toml").write_text("")
    (tmp_path / "a" / "Cargo.toml").write_text("")
    manifest = tmp_path / "m.toml"
    manifest.write_text('[cores.a]\ngit_dir = "a"\n[cores.a-sdk]\ngit_dir = "a"\n'
                        'member = true\n[apps.b]\ngit_dir = "b"\n[tools.c]\ngit_dir = "a"\n')
    info = load_manifest(manifest, tmp_path)
    assert info.entries_read == 4
    assert [r.name for r in info.repos] == ["a"]
    assert info.repos[0].path.is_absolute()
    assert info.repos[0].languages == frozenset({"python", "rust"})
    assert info.missing == ("b",)


def test_manifest_entry_without_git_dir(tmp_path: Path) -> None:
    manifest = tmp_path / "m.toml"
    manifest.write_text("[apps.x]\nrepo_url = 'u'\n")
    with pytest.raises(ConfigError):
        load_manifest(manifest, tmp_path)
```

**Sketch.** `glob_match`: `**/` → `(?:.*/)?`, `**` → `.*`, `*` → `[^/]*`.
Role order: canary, diagnostic-output, skill-root, test, documentation,
source. `AllowEntry.matches`: `id` — equality; `anchor = file:P` covers
`file:P`, `func:P::…`, `llm:P::…` (exactly `P`, not a name prefix). `until` —
TOML date, otherwise `ConfigError`. Manifest: sections `cores`, `apps`, `tools`,
order preserved, repo path — `(workspace / git_dir).resolve()`.

- [ ] **Step:** red → implement → green → lint/types → commit
  `feat(selfcheck): roles, selfcheck.toml, manifest (§1.2, §1.4, §2.4)`.

---

### Task 3: corpus, read-only copy, git reads

**Files:** `selfcheck/corpus.py`; test `tests/selfcheck/test_corpus.py`.

`tests/selfcheck/test_corpus.py`:

```python
"""Task 3 — corpus, read-only copy, cleanup, git reads (§1.3–1.4)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from selfcheck.corpus import (
    last_commit_ts,
    list_corpus,
    materialize,
    release,
    repo_state,
    snapshot_hashes,
)
from tests.selfcheck.helpers import ago, commit, corpus_repo, make_repo


def test_corpus_membership(tmp_path: Path) -> None:
    repo = corpus_repo(tmp_path)
    assert list_corpus(repo, exclude=["vendor/**"]) == sorted(
        [".gitignore", "a.py", "untracked.py", "with space.sh", "unicode.py"])


def test_read_only_copy_and_release(tmp_path: Path) -> None:
    repo = corpus_repo(tmp_path)
    dest = tmp_path / "run" / "src" / "r"
    materialize(repo, list_corpus(repo), dest, {".selfcheck-canary/x/c.py": "import os\n"})
    assert (dest / "with space.sh").read_text().startswith("#!/bin/sh")
    assert os.access(dest / "with space.sh", os.X_OK)
    assert (dest / ".selfcheck-canary/x/c.py").read_text() == "import os\n"
    with pytest.raises(PermissionError):
        (dest / "a.py").write_text("tampered")
    with pytest.raises(PermissionError):
        (dest / "new.py").write_text("")
    assert release(dest) is None and not dest.exists()


def test_materialize_never_reuses_dest(tmp_path: Path) -> None:
    repo = corpus_repo(tmp_path)
    (tmp_path / "d").mkdir()
    with pytest.raises(FileExistsError):
        materialize(repo, list_corpus(repo), tmp_path / "d", {})


def test_materialize_requires_absolute_paths(tmp_path: Path) -> None:
    repo = corpus_repo(tmp_path)
    with pytest.raises(ValueError):
        materialize(repo, list_corpus(repo), Path("relative/dest"), {})


def test_source_untouched_including_index(tmp_path: Path) -> None:
    repo = corpus_repo(tmp_path)
    before = snapshot_hashes(repo)
    index_mtime = (repo / ".git" / "index").stat().st_mtime_ns
    materialize(repo, list_corpus(repo), tmp_path / "copy", {})
    last_commit_ts(repo, "a.py")
    repo_state(repo)
    release(tmp_path / "copy")
    assert snapshot_hashes(repo) == before
    assert (repo / ".git" / "index").stat().st_mtime_ns == index_mtime


def test_last_commit_ts(tmp_path: Path) -> None:
    repo = corpus_repo(tmp_path)
    commit(repo, {"b.py": "b = 1\n"}, date=ago(5))
    a, b = last_commit_ts(repo, "a.py"), last_commit_ts(repo, "b.py")
    assert a is not None and b is not None and a < b
    assert last_commit_ts(repo, "untracked.py") is None


def test_repo_state(tmp_path: Path) -> None:
    clean = make_repo(tmp_path / "c", {"a.py": ""})
    state = repo_state(clean)
    assert len(state["head"]) == 40 and state["dirty"] is False
    (clean / "new.py").write_text("")
    assert repo_state(clean)["dirty"] is True
```

**Sketch.** `list_corpus`: `git ls-files -z --cached --others --exclude-standard`,
minus `exclude`, symlinks, and files not present on disk. `materialize`: check
`is_absolute()`, `dest.mkdir()` without `exist_ok`, `shutil.copy2`, then remove
`w` from the entire tree. `release`: restore `u+w`, `rmtree`, error — as string.
`repo_state`: `git rev-parse HEAD`; dirty = `git diff-index --quiet HEAD --`
≠ 0 or `ls-files --others --exclude-standard` returns anything. All git calls — with
`GIT_OPTIONAL_LOCKS=0`.

- [ ] **Step:** red → implement → green → lint/types → commit
  `feat(selfcheck): corpus and read-only copy (§1.3–1.4)`.

---

### Task 4: environment as data

**Files:** `selfcheck/env.py`; test `tests/selfcheck/test_env.py`.

`tests/selfcheck/test_env.py`:

```python
"""Task 4 — target environment as data only (§1.5)."""

from __future__ import annotations

import os
from pathlib import Path

from selfcheck.env import EnvInfo, apply_env_policy, detect_env, package_module_map
from selfcheck.model import Confidence, Finding, Location
from tests.selfcheck.helpers import fake_venv


def test_modes_and_staleness(tmp_path: Path) -> None:
    assert detect_env(tmp_path).mode == "no-env"
    site = fake_venv(tmp_path, version="3.13.7")
    env = detect_env(tmp_path)
    assert (env.mode, env.site_packages, env.python_version, env.stale) == (
        "checkout-venv", site, "3.13", False)
    lock = tmp_path / "uv.lock"
    lock.write_text("")
    later = (tmp_path / ".venv" / "pyvenv.cfg").stat().st_mtime + 60
    os.utime(lock, (later, later))
    assert detect_env(tmp_path).stale is True


def test_mapping_keyed_by_declaration_spelling(tmp_path: Path) -> None:
    site = fake_venv(tmp_path)
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nname = "x"\ndependencies = ["pyyaml>=6.0.3"]\n'
                         '[dependency-groups]\ndev = ["Tomli", {include-group = "x"}]\n')
    assert package_module_map(site, pyproject) == "pyyaml=_yaml|yaml,Tomli=tomli"


def imp(rule: str) -> Finding:
    return Finding(rule=rule, category="deps", severity="medium",
                   confidence=Confidence.LIKELY, owner_repo="r",
                   anchor="file:a.py", locations=[Location("a.py", 1)])


def test_no_env_moves_import_class_out() -> None:
    kept, counts = apply_env_policy(
        [imp("deptry/DEP001"), imp("pyrefly/missing-import"), imp("ruff/F401")],
        EnvInfo("no-env"))
    assert [f.rule for f in kept] == ["ruff/F401"]
    assert counts == {"deptry/DEP001": 1, "pyrefly/missing-import": 1}


def test_stale_caps_import_class() -> None:
    kept, counts = apply_env_policy([imp("deptry/DEP001"), imp("ruff/F401")],
                                    EnvInfo("checkout-venv", stale=True))
    assert counts == {}
    assert [f.confidence for f in kept] == [Confidence.CANDIDATE, Confidence.LIKELY]
```

**Sketch.** `detect_env`: requires `.venv/pyvenv.cfg` and
`.venv/lib/python*/site-packages`; version — `version_info` up to minor;
`stale` — `uv.lock` newer than `pyvenv.cfg`. `package_module_map`: names from
`METADATA` (`Name:`), modules from `top_level.txt`, otherwise top-level entries
from `RECORD`; keys — in the spelling of `pyproject.toml` declarations
(`dependencies`, `optional-dependencies`, `dependency-groups`, `include-group`
dicts are skipped), matching by PEP 503.
`IMPORT_CLASS_RULES = {"deptry/DEP001", "pyrefly/missing-import"}`.

- [ ] **Step:** red → implement → green → lint/types → commit
  `feat(selfcheck): target environment — data only (§1.5)`.

---

### Task 5: probe contract

**Files:** `selfcheck/probes/__init__.py`, `selfcheck/probes/base.py`,
`selfcheck/probes/common.py`; test `tests/selfcheck/test_probe_base.py`.

`tests/selfcheck/test_probe_base.py`:

```python
"""Task 5 — probe contract: statuses, canary, coverage, instrument findings (§4)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from selfcheck.corpus import list_corpus, materialize, release
from selfcheck.env import EnvInfo
from selfcheck.model import Location
from selfcheck.probes.base import (
    Canary,
    ParseResult,
    ProbeCtx,
    ProbeResult,
    ProbeSpec,
    ProbeStatus,
    RepoTarget,
    canary_files,
    instrument_findings,
    run_probe,
)
from selfcheck.probes.common import copy_paths, line_finding, rel_path
from tests.selfcheck.helpers import fake_tool, make_repo

CANARY = Canary(".selfcheck-canary/fake/c.py", "x = 1\n", "fake/CAN",
                "file:.selfcheck-canary/fake/c.py")


def parse_fake(ctx: ProbeCtx, proc: subprocess.CompletedProcess[str]) -> ParseResult:
    data = json.loads(proc.stdout)
    return ParseResult(
        [line_finding(ctx, f"fake/{i['code']}", rel_path(ctx, i["path"]), i["line"],
                      category="bug", severity="low") for i in data["items"]],
        processed_paths=[rel_path(ctx, p) for p in data["processed"]])


def spec_for(tool: Path, **overrides: object) -> ProbeSpec:
    fields: dict[str, object] = dict(
        name="fake", languages=frozenset({"python"}), input_mode="files",
        select=lambda t: tuple(p for p in t.corpus if p.endswith(".py")),
        canary=CANARY, binary=str(tool), version_range=((1, 0), (2, 0)),
        normal_codes=frozenset({0, 1}), argv=copy_paths, parse=parse_fake,
        timeout=5, version_timeout=2)
    fields.update(overrides)
    return ProbeSpec(**fields)  # type: ignore[arg-type]


def which(binary: str) -> str | None:
    return binary if Path(binary).exists() else None


@pytest.fixture
def target(tmp_path: Path):
    repo = make_repo(tmp_path / "repo", {"a.py": "x = 1\n", "b.py": "y = 2\n"})
    corpus = tuple(list_corpus(repo))
    copy = tmp_path / "run" / "src" / "repo"
    materialize(repo, corpus, copy, canary_files([spec_for(Path("t"))]))
    yield RepoTarget("repo", repo, copy, frozenset({"python"}), corpus, EnvInfo("no-env"))
    release(copy)


def run(spec: ProbeSpec, target: RepoTarget, tmp: Path) -> ProbeResult:
    return run_probe(spec, target, tmp / "run" / "work", which=which)


def test_findings_with_nonzero_normal_code_is_ok(target, tmp_path) -> None:
    res = run(spec_for(fake_tool(tmp_path / "b")), target, tmp_path)
    assert (res.status, res.canary, res.exit_code) == (ProbeStatus.OK, "hit", 1)
    assert sorted(f.locations[0] for f in res.findings) == [Location("a.py", 1),
                                                           Location("b.py", 1)]
    assert res.tool_version == "1.2.3"
    assert res.coverage["passed"] == ["a.py", "b.py"]


def test_clean_nonempty_corpus_is_ok(target, tmp_path) -> None:
    res = run(spec_for(fake_tool(tmp_path / "b", emit_repo=False)), target, tmp_path)
    assert res.status is ProbeStatus.OK and res.findings == []


def test_canary_missed(target, tmp_path) -> None:
    res = run(spec_for(fake_tool(tmp_path / "b", emit_canary=False)), target, tmp_path)
    assert (res.status, res.reason) == (ProbeStatus.FAILED, "canary-missed")


def test_canary_right_rule_wrong_anchor_is_missed(target, tmp_path) -> None:
    other = Canary(CANARY.relpath, CANARY.content, "fake/CAN", "func:elsewhere::f")
    res = run(spec_for(fake_tool(tmp_path / "b"), canary=other), target, tmp_path)
    assert (res.status, res.reason) == (ProbeStatus.FAILED, "canary-missed")


def test_canary_suppressed_by_config(target, tmp_path) -> None:
    spec = spec_for(fake_tool(tmp_path / "b", emit_canary=False),
                    config_suppresses=lambda ctx: True)
    assert run(spec, target, tmp_path).reason == "canary-suppressed-by-config"


def test_exit_code_outside_normal_set(target, tmp_path) -> None:
    res = run(spec_for(fake_tool(tmp_path / "b", code=7)), target, tmp_path)
    assert res.status is ProbeStatus.FAILED and res.reason.startswith("exit-code")


def test_unparsable_output(target, tmp_path) -> None:
    res = run(spec_for(fake_tool(tmp_path / "b", stdout="not json", code=0)),
              target, tmp_path)
    assert res.status is ProbeStatus.FAILED and res.reason.startswith("unparsable")


def test_reported_coverage_missing_input_is_partial(target, tmp_path) -> None:
    spec = spec_for(fake_tool(tmp_path / "b", unprocessed="b.py"), coverage="reported")
    res = run(spec, target, tmp_path)
    assert res.status is ProbeStatus.PARTIAL
    assert res.coverage["unprocessed"] == ["b.py"]


def test_reported_zero_processed_fails(target, tmp_path) -> None:
    spec = spec_for(fake_tool(tmp_path / "b", unprocessed="*"), coverage="reported")
    res = run(spec, target, tmp_path)
    assert (res.status, res.reason) == (ProbeStatus.FAILED, "zero-processed")


def test_missing_binary_unavailable(target, tmp_path) -> None:
    assert run(spec_for(tmp_path / "nope"), target, tmp_path).status is ProbeStatus.UNAVAILABLE


def test_version_out_of_range_unavailable(target, tmp_path) -> None:
    res = run(spec_for(fake_tool(tmp_path / "b", version="3.0.0")), target, tmp_path)
    assert res.status is ProbeStatus.UNAVAILABLE and "3.0.0" in res.reason


def test_version_timeout_fails_without_raising(target, tmp_path) -> None:
    res = run(spec_for(fake_tool(tmp_path / "b", version_sleep=5)), target, tmp_path)
    assert (res.status, res.reason) == (ProbeStatus.FAILED, "timeout")


def test_run_timeout_fails_only_that_probe(target, tmp_path) -> None:
    slow = run(spec_for(fake_tool(tmp_path / "slow", sleep=10), timeout=1), target, tmp_path)
    fast = run(spec_for(fake_tool(tmp_path / "fast"), name="fake2"), target, tmp_path)
    assert (slow.status, slow.reason) == (ProbeStatus.FAILED, "timeout")
    assert fast.status is ProbeStatus.OK


def test_write_to_corpus_is_visible_failure(target, tmp_path) -> None:
    res = run(spec_for(fake_tool(tmp_path / "b", write_copy=True)), target, tmp_path)
    assert res.status is ProbeStatus.FAILED and res.reason.startswith("write-to-corpus")


def test_no_inputs_and_language_skip(target, tmp_path) -> None:
    tool = fake_tool(tmp_path / "b")
    none = run(spec_for(tool, select=lambda t: ()), target, tmp_path)
    shell_only = RepoTarget("repo", target.source, target.copy, frozenset(),
                            target.corpus, target.env)
    py = run(spec_for(tool, name="py"), shell_only, tmp_path)
    anyp = run(spec_for(tool, name="any", languages=frozenset({"any"})), shell_only, tmp_path)
    assert (none.status, none.reason, none.canary) == (ProbeStatus.SKIPPED, "no-inputs", None)
    assert (py.status, py.reason) == (ProbeStatus.SKIPPED, "language")
    assert anyp.status is ProbeStatus.OK


def test_select_error_is_a_status_not_an_exception(target, tmp_path) -> None:
    def broken(t: RepoTarget) -> tuple[str, ...]:
        raise OSError("disk")

    res = run(spec_for(fake_tool(tmp_path / "b"), select=broken), target, tmp_path)
    assert res.status is ProbeStatus.FAILED and res.reason.startswith("select-error")


def test_relative_paths_are_rejected(target, tmp_path) -> None:
    relative = RepoTarget("repo", target.source, Path("run/src/repo"), target.languages,
                          target.corpus, target.env)
    with pytest.raises(ValueError):
        run_probe(spec_for(fake_tool(tmp_path / "b")), relative, tmp_path / "w", which=which)
    with pytest.raises(ValueError):
        run_probe(spec_for(fake_tool(tmp_path / "b")), target, Path("w"), which=which)


def test_internal_analyzer_contract(target, tmp_path) -> None:
    def good(ctx: ProbeCtx) -> ParseResult:
        return ParseResult([line_finding(ctx, "fake/CAN", CANARY.relpath, 1,
                                         category="bug", severity="low")])

    def boom(ctx: ProbeCtx) -> ParseResult:
        raise RuntimeError("x")

    base = dict(languages=frozenset({"any"}), input_mode="files",
                select=lambda t: t.corpus, canary=CANARY, logic_version=1)
    ok = run_probe(ProbeSpec(name="int", analyze=good, **base), target, tmp_path / "w")
    bad = run_probe(ProbeSpec(name="int2", analyze=boom, **base), target, tmp_path / "w")
    assert ok.status is ProbeStatus.OK
    assert (bad.status, bad.reason) == (ProbeStatus.FAILED, "analyzer-error: RuntimeError('x')")
    assert ok.tool_version is not None and ok.tool_version.endswith("/logic 1")
    variants = [RepoTarget("repo", target.source, target.copy, target.languages, target.corpus,
                           target.env, roles=roles, corpus_exclude=exclude)
                for roles, exclude in [({}, ()), ({"test": ("qa/**",)}, ()), ({}, ("vendor/**",))]]
    same = ProbeSpec(name="h", analyze=good, **base)
    hashes = [run_probe(same, t, tmp_path / f"w{i}").config_hash
              for i, t in enumerate([*variants, variants[0]])]
    assert hashes[0] == hashes[3] and len(set(hashes[:3])) == 3


def test_instrument_findings() -> None:
    rows = [ProbeResult("a", "r", ProbeStatus.FAILED, "timeout"),
            ProbeResult("b", "r", ProbeStatus.PARTIAL, "per-file problems"),
            ProbeResult("c", "r", ProbeStatus.UNAVAILABLE, "c not found"),
            ProbeResult("d", "r", ProbeStatus.OK), ProbeResult("e", "r", ProbeStatus.SKIPPED)]
    found = {(f.rule, f.severity) for f in instrument_findings(rows)}
    assert found == {("selfcheck/probe-failed", "high"),
                     ("selfcheck/probe-partial", "medium"),
                     ("selfcheck/probe-unavailable", "medium")}
```

**Sketch.** Order in `run_probe`: check that `target.copy` and
`work_root` are absolute → language → inputs → probe directory → **one** `try`
around version check (its own `version_timeout`), launch, parse, and assessment.
Statuses per table §4.2. Canary `hit` only when among findings in paths of role
`canary` there is a finding with `rule == expect_rule` **and** `anchor ==
expect_anchor`; canary findings are subtracted. `reported`: `unprocessed =
passed − processed_paths`; empty → ok, all → `failed: zero-processed`,
partial → `partial`. `instrument_findings`: `failed` → `selfcheck/probe-failed`
(high), `partial` → `selfcheck/probe-partial` (medium), `unavailable` →
`selfcheck/probe-unavailable` (medium), anchor `probe:<repo>#<probe>`,
`text_key` — reason. Bodies of `rel_path`, `line_finding` — as in spec §2.1.

- [ ] **Step:** red → implement → green → lint/types → commit
  `feat(selfcheck): probe contract — statuses, canary, coverage (§4)`.

---

### Task 6: Python probes

**Files:** `selfcheck/probes/python_tools.py`; test `tests/selfcheck/test_python_tools.py`.

`tests/selfcheck/test_python_tools.py`:

```python
"""Task 6 — Python static probes on a read-only copy (§3.1, §1.5, §4)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from selfcheck.corpus import list_corpus, materialize, release
from selfcheck.env import detect_env
from selfcheck.model import Confidence
from selfcheck.probes.base import ProbeResult, ProbeSpec, ProbeStatus, RepoTarget, canary_files, run_probe
from selfcheck.probes.python_tools import DEPTRY, PYREFLY, PYTHON_PROBES, RADON, RUFF, VULTURE
from tests.selfcheck.helpers import fake_venv, make_repo, mi_rank_c_source, require_tool

# [tool.ruff] cuts off any user-level ruff config on the test machine (review r2 m9).
PYPROJECT = ('[project]\nname = "x"\nversion = "0"\ndependencies = ["pyyaml>=6"]\n'
             "[tool.ruff]\n")


@pytest.fixture
def build(tmp_path: Path):
    copies: list[Path] = []

    def _build(files: dict[str, str], *, venv_marker: Path | None = None,
               pyproject: str = PYPROJECT) -> RepoTarget:
        n = len(copies)  # one repo and one copy per call
        repo = make_repo(tmp_path / f"repo{n}", {"pyproject.toml": pyproject,
                                                 ".gitignore": ".venv/\n", **files})
        if venv_marker is not None:
            fake_venv(repo, evil_marker=venv_marker)
        corpus = tuple(list_corpus(repo))
        copy = tmp_path / "run" / "src" / f"repo{n}"
        materialize(repo, corpus, copy, canary_files(PYTHON_PROBES))
        copies.append(copy)
        return RepoTarget("repo", repo, copy, frozenset({"python"}), corpus, detect_env(repo))

    yield _build
    for copy in copies:
        release(copy)


def run(spec: ProbeSpec, target: RepoTarget, tmp: Path) -> ProbeResult:
    require_tool(spec.binary or "")
    return run_probe(spec, target, tmp / "run" / "work")


CLEAN = {"pkg/__init__.py": "", "pkg/m.py": (
    "import yaml\n\n\ndef load(text: str) -> object:\n    return yaml.safe_load(text)\n")}


@pytest.mark.parametrize("spec", PYTHON_PROBES, ids=lambda s: s.name)
def test_clean_repo_ok_on_read_only_copy(spec: ProbeSpec, build, tmp_path: Path) -> None:
    res = run(spec, build(CLEAN), tmp_path)
    assert res.status is ProbeStatus.OK, res.reason
    assert res.canary == "hit"


def test_ruff_reports_repo_violation(build, tmp_path: Path) -> None:
    res = run(RUFF, build({"a.py": "import os\n"}), tmp_path)
    assert [(f.rule, f.anchor, f.confidence) for f in res.findings] == [
        ("ruff/F401", "file:a.py", Confidence.LIKELY)]


def test_vulture_confidence_scale(build, tmp_path: Path) -> None:
    source = "import os\n\n\ndef f():\n    return 1\n    print('x')\n"
    conf = {f.rule: f.confidence for f in run(VULTURE, build({"u.py": source}), tmp_path).findings}
    assert conf["vulture/unused-import"] is Confidence.CANDIDATE          # 90 %
    assert conf["vulture/unreachable-code-after"] is Confidence.LIKELY    # 100 %


def test_ruff_cli_restores_ignored_canary_rule(build, tmp_path: Path) -> None:
    res = run(RUFF, build({"ruff.toml": '[lint]\nignore = ["F401"]\n', "a.py": "x = 1\n"}),
              tmp_path)
    assert res.status is ProbeStatus.OK


def test_ruff_per_file_ignore_suppresses_canary(build, tmp_path: Path) -> None:
    target = build({"ruff.toml": '[lint.per-file-ignores]\n".selfcheck-canary/**" = ["F401"]\n',
                    "a.py": "x = 1\n"})
    res = run(RUFF, target, tmp_path)
    assert (res.status, res.reason) == (ProbeStatus.FAILED, "canary-suppressed-by-config")


def test_vulture_syntax_error_on_stderr_is_partial(build, tmp_path: Path) -> None:
    res = run(VULTURE, build({"bad.py": "def f(:\n"}), tmp_path)
    assert res.status is ProbeStatus.PARTIAL
    assert "bad.py" in res.coverage["skipped"]


def test_pyrefly_default_preset_without_own_config(build, tmp_path: Path) -> None:
    # bad-assignment is silent under the `basic` preset and is not the canary rule
    res = run(PYREFLY, build({"a.py": 'x: int = "s"\n'}), tmp_path)
    assert "pyrefly/bad-assignment" in {f.rule for f in res.findings}
    assert "--preset" in res.argv


def test_pyrefly_configured_repo_keeps_its_preset(build, tmp_path: Path) -> None:
    res = run(PYREFLY, build({"a.py": "x = 1\n", "pyrefly.toml": "\n"}), tmp_path)
    assert res.status is ProbeStatus.OK and "--preset" not in res.argv


def test_radon_cc_and_mi(build, tmp_path: Path) -> None:
    body = "".join(f"    if x == {i}:\n        return {i}\n" for i in range(22))
    target = build({"c.py": f"def big(x: int) -> int:\n{body}    return -1\n",
                    "t.py": mi_rank_c_source()})
    rules = {(f.rule, f.anchor) for f in run(RADON, target, tmp_path).findings}
    assert ("radon/cc-D", "func:c.py::big") in rules
    assert ("radon/mi-C", "file:t.py") in rules


def test_deptry_env_as_data(build, tmp_path: Path) -> None:
    marker = tmp_path / "EXECUTED"
    target = build({"a.py": "import yaml\n"}, venv_marker=marker)
    deptry, pyrefly = run(DEPTRY, target, tmp_path), run(PYREFLY, target, tmp_path)
    assert not marker.exists(), "target startup hooks must not run"
    assert deptry.status is ProbeStatus.OK and pyrefly.status is ProbeStatus.OK
    assert not any(f.rule == "deptry/DEP003" for f in deptry.findings)
    assert not any("'yaml'" in e["detail"] for f in deptry.findings for e in f.evidence)
    assert any("DEP003 off" in note for note in deptry.coverage["notes"])


def test_deptry_dep002_per_package_distinct(build, tmp_path: Path) -> None:
    pyproject = ('[project]\nname = "x"\nversion = "0"\n'
                 'dependencies = ["pyyaml>=6", "requests>=2"]\n')
    res = run(DEPTRY, build({"a.py": "x = 1\n"}, pyproject=pyproject), tmp_path)
    dep002 = [f for f in res.findings if f.rule == "deptry/DEP002"]
    assert len(dep002) == 2 and len({f.id for f in dep002}) == 2


def test_deptry_excludes_really_apply(build, tmp_path: Path) -> None:
    pyproject = PYPROJECT + '[tool.deptry]\nextend_exclude = ["legacy"]\n'
    undeclared = "import undeclared_mod\n"
    target = build({"a.py": "import yaml\n", "legacy/x.py": undeclared,
                    "tests/test_x.py": undeclared}, pyproject=pyproject)
    res = run(DEPTRY, target, tmp_path)
    assert res.coverage["expected_files"] == ["a.py"]
    flagged = {loc.path for f in res.findings for loc in f.locations}
    assert not flagged & {"legacy/x.py", "tests/test_x.py"}
    # foreign canaries: findings there are subtracted anyway, so pin the traversal itself
    assert ".selfcheck-canary" in res.argv


def test_ruff_repo_config_enters_config_hash(build, tmp_path: Path) -> None:
    first = run(RUFF, build({"a.py": "x = 1\n", "ruff.toml": '[lint]\nignore = ["E501"]\n'}),
                tmp_path / "one")
    second = run(RUFF, build({"a.py": "x = 1\n", "ruff.toml": "[lint]\n"}), tmp_path / "two")
    assert first.config_hash and first.config_hash != second.config_hash


BROKEN = {"ruff": "bad.py", "pyrefly": "bad.py", "vulture": "bad.py", "radon": "bad.py",
          "deptry": "bad.py"}


@pytest.mark.parametrize("spec", PYTHON_PROBES, ids=lambda s: s.name)
def test_parse_error_in_one_file_is_partial(spec: ProbeSpec, build, tmp_path: Path) -> None:
    res = run(spec, build({**CLEAN, BROKEN[spec.name]: "def f(:\n"}), tmp_path)
    assert res.status is ProbeStatus.PARTIAL, (res.status, res.reason)
    assert BROKEN[spec.name] in res.coverage["skipped"]


@pytest.mark.parametrize("spec", PYTHON_PROBES, ids=lambda s: s.name)
def test_canary_rule_disabled_in_registry_is_missed(spec: ProbeSpec, build,
                                                    tmp_path: Path) -> None:
    broken = replace(spec, canary=replace(spec.canary, expect_rule="never/rule"))
    res = run(broken, build(CLEAN), tmp_path)
    assert (res.status, res.reason) == (ProbeStatus.FAILED, "canary-missed")
```

**Sketch (facts measured 2026-09-26).**
- ruff: `check --no-cache --output-format json --extend-select F,B,PL,SIM,ERA,C90,ARG,RET <files>`;
  codes 0/1; syntax — `"code": "invalid-syntax"` → `skipped`; `--extend-select` from CLI
  restores a rule disabled by `ignore`, but not by `per-file-ignores`
  (this branch → `canary-suppressed-by-config`).
- pyrefly: `check --output-format json --summary=none --skip-interpreter-query
  --python-platform <host> [--preset default] [--site-package-path S
  --python-version V] --error bad-return <files>`; codes 0/1; without
  configuration pyrefly preset `basic` silently does not report `bad-assignment`
  (but `bad-return` is reported if explicitly enabled with `--error` — so the
  preset test looks at `bad-assignment`); syntax — `name: parse-error` →
  `skipped`.
- vulture: `--min-confidence 60 <files>`; codes 0/1/3; findings in stdout
  `path:line: msg (N% confidence)`; **syntax errors — on stderr**
  (`path:1: invalid syntax at …`) at code 3 → `skipped` + `partial`;
  line with `Error:` → `unparsable`.
- radon: `cc -j --min D <files>` and `mi -j --min C <files>` — two calls in
  one probe (or `argv` on cc, second call via `runner` in `parse`);
  coverage **`declared`** (radon does not output files without blocks above threshold
  and files without functions — measured in round 3); syntax — `{"<file>": {"error": …}}`
  at code 0 → `skipped`.
- deptry: `roots` form, **`cwd = copy`** (spec §1.3, `cwd` exception):
  `. --config pyproject.toml --json-output <work>/deptry.json --ignore
  DEP003 --extend-exclude <each of exclude/extend_exclude from config>
  --extend-exclude .selfcheck-canary [--package-module-name-map M]` —
  `--extend-exclude` in CLI **replaces** `extend_exclude` from `[tool.deptry]`
  (measured in round 3), so the adapter assembles the list itself;
  with an absolute root its regular exclusions (own and `tests`/`venv`) do not
  apply — measured in review round 2; codes 0/1; syntax — line
  `Warning: Skipping processing of <file> because …` → `skipped`;
  `key_text = "<code>:<module>"`;
  `expected_files` accounts for deptry's default exclusions and
  `exclude`/`extend_exclude` from `[tool.deptry]`; `notes` contains
  `DEP003 off — tool-env packages not covered`.

- [ ] **Step:** red → implement →
  `SELFCHECK_REQUIRE_TOOLS=1 uv run --frozen --group selfcheck pytest tests/selfcheck/test_python_tools.py -q`
  → lint/types → commit `feat(selfcheck): Python probes (§3.1, §1.5)`.

---

### Task 7: shell, workflows, text clones

**Files:** `selfcheck/probes/other_tools.py`; test `tests/selfcheck/test_other_tools.py`.

`tests/selfcheck/test_other_tools.py`:

```python
"""Task 7 — shell, workflow and text-clone probes (§3.1)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from selfcheck.corpus import list_corpus, materialize, release
from selfcheck.env import EnvInfo
from selfcheck.probes.base import ProbeResult, ProbeSpec, ProbeStatus, RepoTarget, canary_files, run_probe
from selfcheck.probes.other_tools import ACTIONLINT, JSCPD, OTHER_PROBES, SHELLCHECK, ZIZMOR, shell_files
from tests.selfcheck.helpers import make_repo, require_npx_package, require_tool

WORKFLOW = """on: push
permissions: {}
jobs:
  a:
    runs-on: ubuntu-latest
    steps:
      - run: echo ok
"""
BODY = "".join(f"    v{i} = a + {i}\n" for i in range(10))
DUP = f"def one(a):\n{BODY}    return a\n\n\ndef two(a):\n{BODY}    return a\n"
CLEAN = {"run.sh": '#!/bin/sh\necho "$1"\n', "tool": '#!/usr/bin/env bash\nset -eu\necho "ok"\n',
         ".github/workflows/ci.yml": WORKFLOW, "m.py": "def f(a):\n    return a\n"}


@pytest.fixture
def build(tmp_path: Path):
    copies: list[Path] = []

    def _build(files: dict[str, str]) -> RepoTarget:
        repo = make_repo(tmp_path / "repo", files)
        corpus = tuple(list_corpus(repo))
        copy = tmp_path / "run" / "src" / "repo"
        materialize(repo, corpus, copy, canary_files(OTHER_PROBES))
        copies.append(copy)
        return RepoTarget("repo", repo, copy, frozenset(), corpus, EnvInfo("no-env"))

    yield _build
    for copy in copies:
        release(copy)


def run(spec: ProbeSpec, target: RepoTarget, tmp: Path) -> ProbeResult:
    if spec is JSCPD or spec.name == "jscpd":
        require_npx_package("jscpd@4.3.0")
    else:
        require_tool(spec.binary or "")
    return run_probe(spec, target, tmp / "run" / "work")


@pytest.mark.parametrize("spec", OTHER_PROBES, ids=lambda s: s.name)
def test_clean_repo_ok_on_read_only_copy(spec: ProbeSpec, build, tmp_path: Path) -> None:
    res = run(spec, build(CLEAN), tmp_path)
    assert res.status is ProbeStatus.OK, res.reason
    assert res.canary == "hit" and res.findings == []


def test_shell_selection_by_suffix_and_shebang(build) -> None:
    target = build({**CLEAN, "script.py": "#!/usr/bin/env python3\n", "notes": "plain\n"})
    assert set(shell_files(target)) == {"run.sh", "tool"}


def test_shellcheck_finds_unquoted(build, tmp_path: Path) -> None:
    res = run(SHELLCHECK, build({"x.sh": "#!/bin/sh\necho $1\n"}), tmp_path)
    assert [f.rule for f in res.findings] == ["shellcheck/SC2086"]


def test_workflow_injection(build, tmp_path: Path) -> None:
    bad = WORKFLOW.replace("echo ok", "echo ${{ github.event.head_commit.message }}")
    target = build({".github/workflows/ci.yml": bad})
    assert {f.rule for f in run(ACTIONLINT, target, tmp_path).findings} == {"actionlint/expression"}
    assert "zizmor/template-injection" in {f.rule for f in run(ZIZMOR, target, tmp_path).findings}


def test_jscpd_clone_reported_coverage(build, tmp_path: Path) -> None:
    res = run(JSCPD, build({"d.py": DUP, "e.py": "x = 1\n"}), tmp_path)
    assert res.status is ProbeStatus.OK      # e.py (< 5 lines) is not "unprocessed"
    assert res.coverage["unprocessed"] == []
    assert [f.anchor.split(":")[1] for f in res.findings] == ["text"]
    clone = res.findings[0]
    assert (clone.occurrences, clone.severity, clone.confidence.value) == (2, "medium", "likely")


BROKEN = {"shellcheck": ("bad.sh", "#!/bin/sh\nif then fi (\n"),
          "actionlint": (".github/workflows/bad.yml", "on: [push\njobs: {\n"),
          "zizmor": (".github/workflows/bad.yml", "on: [push\njobs: {\n")}


@pytest.mark.parametrize("name", sorted(BROKEN))
def test_parse_error_in_one_file_is_partial(name: str, build, tmp_path: Path) -> None:
    spec = next(s for s in OTHER_PROBES if s.name == name)
    path, text = BROKEN[name]
    res = run(spec, build({**CLEAN, path: text}), tmp_path)
    assert res.status is ProbeStatus.PARTIAL, (res.status, res.reason)
    assert path in res.coverage["skipped"] + res.coverage.get("unprocessed", [])


@pytest.mark.parametrize("spec", OTHER_PROBES, ids=lambda s: s.name)
def test_canary_rule_disabled_in_registry_is_missed(spec: ProbeSpec, build,
                                                    tmp_path: Path) -> None:
    broken = replace(spec, canary=replace(spec.canary, expect_rule="never/rule"))
    res = run(broken, build(CLEAN), tmp_path)
    assert (res.status, res.reason) == (ProbeStatus.FAILED, "canary-missed")
```

**Sketch.** shellcheck `-f json1`, codes 0/1, version `-V`; file selection — by
`.sh`/`.bash` and by shebang for extension-less files; parse errors — codes
SC1000–SC1199 at level `error` (measured: `SC1073`, `SC1072`) → `skipped`, not
findings. actionlint `-format '{{json .}}' -no-color`, codes 0/1, version
`-version`; kind `syntax-check` → `skipped`. zizmor `--offline --format
json`, codes 0/11–14, line — `start_point.row + 1`; broken YAML is not
named by file (`WARN … failed to parse input`), but `completed <path>` is
printed to stderr for each processed file — coverage `reported` from those lines.
jscpd — `npx --yes
jscpd@4.3.0 --silent --absolute --reporters json --output <work>/jscpd
--store-path <work>/jscpd-store <files>`, coverage `reported` from
`statistics.formats.*.sources`, expected inputs — files of known jscpd
format with ≥ 5 lines (spec §4.1); clone → `dup:text:<sha1 of normalized fragment>`,
`likely`, `medium`, participant `member` = starting line of fragment.

- [ ] **Step:** red → implement → green (with `SELFCHECK_REQUIRE_TOOLS=1`) →
  lint/types → commit `feat(selfcheck): shellcheck/actionlint/zizmor/jscpd (§3.1)`.

---

### Task 8: graph — nodes, roots, edges from structural sources

**Files:** `selfcheck/graph/__init__.py`, `selfcheck/graph/model.py`,
`selfcheck/graph/commands.py`, `selfcheck/graph/build.py`,
`selfcheck/graph/resolver.py` (stub `add_exec_edges` for now);
test `tests/selfcheck/test_graph_build.py`.

`tests/selfcheck/test_graph_build.py`:

```python
"""Task 8 — graph nodes, roots, edges from structured sources (§3.2.1–3.2.2)."""

from __future__ import annotations

from pathlib import Path

from selfcheck.graph.build import build_graph
from selfcheck.graph.commands import build_index, scan_command
from selfcheck.graph.model import EdgeKind, Graph, NodeKind
from selfcheck.roles import role_of
from tests.selfcheck.helpers import plist_dir, write


def graph(tmp: Path, files: dict[str, str], sched_dir: Path | None = None) -> Graph:
    write(tmp / "repo", files)
    return build_graph(sorted(files), tmp / "repo", role_of, repo_name="repo",
                       sched_dir=sched_dir)


def kinds(g: Graph, anchor: str) -> set[EdgeKind]:
    return {e.kind for e in g.incoming(anchor)}


INDEX = build_index(["a.py", "deploy/r16/setup.sh", "gov/__init__.py", "gov/runner.py",
                     "x.sh", "gov/__main__.py"], None)


def test_scan_python_m_module() -> None:
    scan = scan_command("@uv run --frozen --group g python -m gov.runner --x", "",
                        INDEX, shell_vars=False)
    assert scan.targets == ["gov/__init__.py", "gov/runner.py"]
    assert scan_command("python3 -m gov", "", INDEX, shell_vars=False).targets == [
        "gov/__init__.py", "gov/__main__.py"]


def test_scan_wrappers_and_assignments() -> None:
    scan = scan_command("sudo GIT_BASE=u deploy/r16/setup.sh", "", INDEX, shell_vars=True)
    assert scan.targets == ["deploy/r16/setup.sh"]


def test_scan_argument_is_mention_not_target() -> None:
    scan = scan_command("cat a.py && shellcheck x.sh", "", INDEX, shell_vars=True)
    assert scan.targets == [] and scan.mentions == ["a.py", "x.sh"]


def test_scan_unresolved_and_missing() -> None:
    assert scan_command('sh "$kit/local.sh" "$@"', "", INDEX,
                        shell_vars=True).unresolved == ["$kit/local.sh"]
    scan = scan_command("./missing.py --flag && ./x.sh", "", INDEX, shell_vars=True)
    assert (scan.targets, scan.missing) == (["x.sh"], ["./missing.py"])
    assert scan_command("$(PYTHON) ./a.py", "", INDEX, shell_vars=False).targets == ["a.py"]


def test_makefile_roots_continuations_and_make_edges(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        "Makefile": ('help:\n\t@echo "make run — launch"\n'
                     "run: ; @python3 ./a.py $(ARGS)\n"
                     "multi:\n\t@./b.sh \\\n\t  && ./c.sh\n"
                     "all:\n\t$(MAKE) multi\n"),
        "a.py": "print(1)\n", "b.sh": "echo\n", "c.sh": "echo\n"})
    assert kinds(g, "file:a.py") == {EdgeKind.MAKE}
    assert kinds(g, "file:c.sh") == {EdgeKind.MAKE}
    assert g.nodes["make:Makefile#run"].root and not g.nodes["make:Makefile#multi"].root
    assert kinds(g, "make:Makefile#multi") == {EdgeKind.MAKE}


def test_broken_roots(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        "Makefile": 'help:\n\t@echo "make gone"\ngone:\n\t@./gone.py\nquiet:\n\t@./gone2.py\n',
        "skills/s/SKILL.md": "```bash\n./missing_tool.sh --x\n```\n",
        "pyproject.toml": '[project.scripts]\nghost = "pkg.nothere:main"\n'})
    assert {(a, tok) for a, _, tok in g.broken} == {
        ("make:Makefile#gone", "./gone.py"),
        ("skill:skills/s/SKILL.md", "./missing_tool.sh"),
        ("cli:ghost", "pkg.nothere")}


def test_imports_absolute_relative_and_packages(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        "pkg/__init__.py": "", "pkg/a.py": "from pkg import b\nfrom . import c\n",
        "pkg/b.py": "", "pkg/c.py": "", "main.py": "import pkg.a\n"})
    assert kinds(g, "file:pkg/b.py") == {EdgeKind.IMPORT}
    assert kinds(g, "file:pkg/c.py") == {EdgeKind.IMPORT}
    assert kinds(g, "file:pkg/a.py") == {EdgeKind.IMPORT}


def test_ci_skill_runbook_doc_test_edges(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        "main.py": "x = 1\n",
        ".github/workflows/ci.yml": ("on: push\njobs:\n  t:\n    runs-on: x\n    steps:\n"
                                     "      - run: python3 main.py ${{ github.sha }}\n"),
        "skills/s/SKILL.md": "Run `./tool.sh --now`.\n", "tool.sh": "#!/bin/sh\necho\n",
        "deploy/README.md": ("```bash\nsudo X=1 deploy/setup.sh\n```\n"
                             "see [doc](../only_doc.py)\n"),
        "deploy/setup.sh": "echo\n", "only_doc.py": "x = 1\n",
        "tests/test_x.py": "import helper_mod\nSCRIPT = 'tested.py'\n",
        "helper_mod.py": "", "tested.py": ""})
    assert kinds(g, "file:main.py") == {EdgeKind.CI}
    assert kinds(g, "file:tool.sh") == {EdgeKind.SKILL}
    assert kinds(g, "file:deploy/setup.sh") == {EdgeKind.RUNBOOK}
    assert kinds(g, "file:only_doc.py") == {EdgeKind.DOC}
    assert kinds(g, "file:helper_mod.py") == {EdgeKind.TEST}
    assert kinds(g, "file:tested.py") == {EdgeKind.TEST}
    assert g.nodes["skill:skills/s/SKILL.md"].root
    assert g.nodes["workflow:.github/workflows/ci.yml#t"].root


def test_cli_entry_units_and_launchd(tmp_path: Path) -> None:
    sched = plist_dir(tmp_path, ["/bin/sh", "-c", "cd /home/u/ws/repo && ./nightly.sh"])
    g = graph(tmp_path, {
        "pyproject.toml": '[project.scripts]\nmytool = "pkg.cli:main"\n',
        "pkg/__init__.py": "", "pkg/cli.py": "def main(): ...\n",
        "nightly.sh": "echo\n", "unit.sh": "echo\n",
        "deploy/x.service": "[Service]\nExecStart=/srv/repo/unit.sh --go\n",
        "deploy/x.timer": "[Timer]\nOnCalendar=daily\n"}, sched_dir=sched)
    assert g.nodes["cli:mytool"].root
    assert kinds(g, "file:pkg/cli.py") == {EdgeKind.ENTRY}
    assert kinds(g, "file:nightly.sh") == {EdgeKind.SCHED}
    assert kinds(g, "file:unit.sh") == {EdgeKind.SCHED}
    assert g.nodes["unit:deploy/x.timer"].root and g.nodes["unit:deploy/x.service"].root
    assert kinds(g, "unit:deploy/x.service") == {EdgeKind.SCHED}
    assert g.plists == ["dev.atp.x.plist"]


def test_diagnostic_output_gives_nothing(tmp_path: Path) -> None:
    g = graph(tmp_path, {"reports/old.md": "ran `./lonely.py`\n", "lonely.py": "x = 1\n"})
    assert g.incoming("file:lonely.py") == [] and g.mentions.get("file:lonely.py", []) == []


def test_mentions_and_node_flags(tmp_path: Path) -> None:
    g = graph(tmp_path, {"a.py": "# see helper.py\n", "helper.py": "x = 1\n",
                         "run": "#!/usr/bin/env bash\necho\n",
                         "Makefile": "lint:\n\tshellcheck run\n"})
    assert g.mentions["file:helper.py"] == ["a.py"]
    assert "Makefile" in g.mentions["file:run"] and g.incoming("file:run") == []
    assert g.nodes["file:run"].kind is NodeKind.FILE and g.nodes["file:run"].executable
    assert not g.nodes["file:helper.py"].executable


def test_local_composite_action_and_timer_unit(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        ".github/workflows/ci.yml": ("on: push\njobs:\n  t:\n    runs-on: x\n    steps:\n"
                                     "      - uses: ./scripts/act\n"),
        "scripts/act/action.yml": ("runs:\n  using: composite\n  steps:\n"
                                   "    - run: ./scripts/act/go.sh\n      shell: bash\n"),
        "scripts/act/go.sh": "echo\n",
        "deploy/x.timer": "[Timer]\nOnCalendar=daily\nUnit=y.service\n",
        "deploy/y.service": "[Service]\nExecStart=/bin/true\n"})
    assert kinds(g, "file:scripts/act/go.sh") == {EdgeKind.CI}
    assert kinds(g, "unit:deploy/y.service") == {EdgeKind.SCHED}


def test_runbook_console_and_uv_project_and_entry_points(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        "README.md": "```console\n$ uv run --project sub python sub/x.py --go\n```\n",
        "sub/x.py": "print(1)\n",
        "pyproject.toml": '[project.entry-points."maestro.spawners"]\nplug = "pkg.plug:P"\n',
        "pkg/__init__.py": "", "pkg/plug.py": "class P: ...\n"})
    assert kinds(g, "file:sub/x.py") == {EdgeKind.RUNBOOK}
    assert kinds(g, "file:pkg/plug.py") == {EdgeKind.ENTRY}
    assert g.zones == []
```

**Sketch — pitfalls found in pair review.**
- Command parsing is separate from target resolution: tokenization (`shlex`,
  delimiters `&& || ; |`), skip assignments `X=…` and wrappers
  (`sudo`, `exec`, `env`, `nohup`, `sh`, `bash`, `python`, `python3`,
  `uv run [--project D|--group G|--frozen…]`), then **one** launch target.
  `@`/`-` are stripped only from the first recipe token, **not** from `-m`.
- File tokens outside command position → `Scan.mentions`, not `targets`.
- Imports: absolute `from pkg import b` — modules `pkg`, `pkg.b`, without
  prefix of current package; relative `from . import c` — from file's package.
- `unit:` nodes for `.service`/`.timer` (roots); timer → service edge via
  `Unit=` or same-named `.service`. `$(MAKE) x` / `make x` → edge to
  `make:<p>#x`. broken-root: make root, fenced skill command, CLI with
  non-existing module.
- Mentions: bare file name in `source`/`skill-root` role files outside the
  defining file, **plus** file arguments of commands.

- [ ] **Step:** red → implement → green → lint/types → commit
  `feat(selfcheck): graph — nodes, roots, edges (§3.2.1–3.2.2)`.

---

### Task 9: computed launches and zones

**Files:** `selfcheck/graph/resolver.py`; test `tests/selfcheck/test_graph_resolver.py`.

`tests/selfcheck/test_graph_resolver.py`:

```python
"""Task 9 — computed launches and unresolved zones (§3.2.3)."""

from __future__ import annotations

from pathlib import Path

from selfcheck.graph.build import build_graph
from selfcheck.graph.model import EdgeKind, Graph
from selfcheck.roles import role_of
from tests.selfcheck.helpers import write


def graph(tmp: Path, files: dict[str, str]) -> Graph:
    write(tmp, files)
    return build_graph(sorted(files), tmp, role_of, repo_name="r", sched_dir=None)


def exec_targets(g: Graph) -> set[str]:
    return {e.target for e in g.edges if e.kind is EdgeKind.EXEC}


def zone_members(g: Graph) -> set[str]:
    return {m for z in g.zones for m in z.members}


def test_with_name_and_tmux_join(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        "console.py": ("import shlex, subprocess, sys\nfrom pathlib import Path\n\n"
                       "def spawn(repo):\n"
                       "    worker = Path(__file__).with_name('worker.py')\n"
                       "    cmd = [sys.executable, str(worker), '--repo', repo]\n"
                       "    shell_cmd = ' '.join(shlex.quote(p) for p in cmd) + '; exec sh'\n"
                       "    subprocess.run(['tmux', 'new-session', '-d', shell_cmd])\n"),
        "worker.py": "print(1)\n"})
    assert exec_targets(g) == {"file:worker.py"} and g.zones == []


def test_parent_chain_and_os_path(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        "tools/a.py": ("import os, subprocess\nfrom pathlib import Path\n"
                       "ROOT = Path(__file__).parent.parent\n"
                       "subprocess.run([str(ROOT / 'b.sh')])\n"
                       "subprocess.call(os.path.join(os.path.dirname(__file__), 'c.sh'))\n"),
        "b.sh": "echo\n", "tools/c.sh": "echo\n"})
    assert exec_targets(g) == {"file:b.sh", "file:tools/c.sh"}


def test_shell_script_dir_forms(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        "bin/run.sh": ('#!/bin/sh\nSCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"\n'
                       'HERE=$(dirname "$0")\n"$SCRIPT_DIR/x.sh" --go\nsh "$HERE/y.sh"\n'),
        "bin/x.sh": "echo\n", "bin/y.sh": "echo\n"})
    assert exec_targets(g) == {"file:bin/x.sh", "file:bin/y.sh"}


def test_unresolved_shell_launch_suffix_zone(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        "review.sh": ('#!/bin/sh\nkit=$(resolve "$1")\nREVIEW=1 \\\n'
                      '    sh "$kit/local.sh" "$@"\n'),
        "scripts/review/local.sh": "echo\n", "other.sh": "echo\n"})
    assert zone_members(g) == {"file:scripts/review/local.sh"}


def test_dynamic_import_zones_caller_dir(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        "pkg/loader.py": ("import importlib\n\ndef load(name):\n"
                          "    return importlib.import_module(name)\n"),
        "pkg/plugin_a.py": "x = 1\n", "elsewhere.py": "y = 1\n"})
    assert zone_members(g) == {"file:pkg/loader.py", "file:pkg/plugin_a.py"}


def test_non_constant_getattr_zones_caller_dir(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        "cmd/dispatch.py": "def run(obj, name):\n    return getattr(obj, name)()\n",
        "cmd/sub.py": "x = 1\n", "top.py": "y = 1\n",
        "cmd/const.py": "def f(o):\n    return getattr(o, 'attr', None)\n"})
    assert zone_members(g) == {"file:cmd/dispatch.py", "file:cmd/sub.py", "file:cmd/const.py"}
    assert len(g.zones) == 1


def test_extensionless_shebang_calls(tmp_path: Path) -> None:
    g = graph(tmp_path, {"harness": '#!/bin/sh\nexec ./helper.sh "$@"\n',
                         "helper.sh": "echo\n"})
    assert exec_targets(g) == {"file:helper.sh"}


def test_same_module_wrapper_resolved_at_call_sites(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        "runner.py": ("import subprocess\n\n\ndef _run(cmd, check=True):\n"
                      "    return subprocess.run(cmd, check=check)\n\n\n"
                      "_run(['./tool.sh', '--x'])\n"),
        "tool.sh": "echo\n", "other.sh": "echo\n"})
    assert exec_targets(g) == {"file:tool.sh"} and g.zones == []


def test_constant_import_module_is_an_edge(tmp_path: Path) -> None:
    g = graph(tmp_path, {"a.py": "import importlib\nimportlib.import_module('b')\n", "b.py": ""})
    assert "file:b.py" in exec_targets(g) and g.zones == []


def test_glob_then_launch_zones_caller_dir(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        "runner/all.py": ("import subprocess\nfrom pathlib import Path\n\n"
                          "for script in Path(__file__).parent.glob('*.sh'):\n"
                          "    subprocess.run([str(script)])\n"),
        "runner/a.sh": "echo\n", "other.sh": "echo\n"})
    assert zone_members(g) == {"file:runner/all.py", "file:runner/a.sh"}


def test_shell_launch_without_suffix_zones_caller_dir(tmp_path: Path) -> None:
    g = graph(tmp_path, {"bin/go.sh": '#!/bin/sh\ncmd="$1"\n"$cmd" --x\n',
                         "bin/tool.sh": "echo\n", "top.sh": "echo\n"})
    assert zone_members(g) == {"file:bin/go.sh", "file:bin/tool.sh"}


def test_bash_source_dir_form(tmp_path: Path) -> None:
    g = graph(tmp_path, {
        "lib/run.sh": ('#!/usr/bin/env bash\n'
                       'DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\n"$DIR/z.sh"\n'),
        "lib/z.sh": "echo\n"})
    assert exec_targets(g) == {"file:lib/z.sh"} and g.zones == []
```

**Sketch.** Mini expression evaluator to string/list, unknown —
`<?>`: `Path(__file__)`, `.parent`, `.with_name()`, `/`, `+`, `str()`,
`os.path.join/dirname`, f-strings, `" ".join(<generator/list>)`,
`sys.executable` → `python`; names — latest simple assignments in
the function, then in the module. Launch calls: `subprocess.*`, `os.system`,
`os.exec*`. Same-module wrapper (parameter as first argument to launch)
is resolved via its own calls. Unresolvable command position → zone
(suffix after last `/`, otherwise caller's directory). Non-constant
`import_module`/`__import__`/`getattr(x, name)` → directory zone. Shell:
assignments with `dirname "$0"`/`BASH_SOURCE` → script directory, string
concatenation with `\`.

- [ ] **Step:** red → implement → green → lint/types → commit
  `feat(selfcheck): launch resolver and zones (§3.2.3)`.

---

### Task 10: dead classification, roots, usage-graph probe

**Files:** `selfcheck/graph/classify.py`, `selfcheck/graph/probe.py`;
test `tests/selfcheck/test_graph_classify.py`.

`tests/selfcheck/test_graph_classify.py`:

```python
"""Task 10 — dead classification D1–D12, roots, usage-graph probe (§2.3, §3.2)."""

from __future__ import annotations

from pathlib import Path

import pytest

from selfcheck.corpus import list_corpus, materialize, release
from selfcheck.env import EnvInfo
from selfcheck.graph.build import build_graph
from selfcheck.graph.classify import NodeFacts, Surface, dead_confidence, klass_of
from selfcheck.graph.probe import USAGE_GRAPH
from selfcheck.model import Confidence
from selfcheck.probes.base import ProbeResult, ProbeStatus, RepoTarget, canary_files, run_probe
from selfcheck.roles import role_of
from tests.selfcheck.helpers import NOW, USAGE_FILES, ago, make_repo, plist_dir, write

C, L, K = Confidence.CONFIRMED, Confidence.LIKELY, Confidence.CANDIDATE

# spec §2.3 matrix: id, class, root, zone, fleet, sched-dir, history, age, mention → result
MATRIX = [
    ("D1", "orphan", False, False, "complete", True, True, 90, False, C),
    ("D2", "orphan", False, False, "absent", True, True, 90, False, L),
    ("D3", "orphan", False, False, "complete", False, True, 90, False, L),
    ("D4", "orphan", False, False, "complete", True, True, 10, False, L),
    ("D5", "orphan", False, False, "complete", True, False, None, False, L),
    ("D6", "orphan", False, False, "complete", True, True, 90, True, L),
    ("D7", "test-only", False, False, "complete", True, True, 90, False, K),
    ("D8", "doc-only", False, False, "absent", False, False, None, True, K),
    ("D9", "orphan", True, False, "complete", True, True, 90, False, None),
    ("D10", "orphan", False, True, "complete", True, True, 90, False, None),
    ("D11", "live", False, False, "complete", True, True, 90, False, None),
]


@pytest.mark.parametrize("row", MATRIX, ids=lambda r: r[0])
def test_dead_matrix(row) -> None:
    _, klass, root, zone, fleet, sched, history, age, mention, expected = row
    surface = Surface(fleet, "/sched" if sched else None, [])
    facts = NodeFacts(klass, root, zone, history, age, mention)
    assert dead_confidence(facts, surface)[0] == expected


def test_d12_plist_makes_live(tmp_path: Path) -> None:
    sched = plist_dir(tmp_path, ["/w/repo/job.py"])
    write(tmp_path / "repo", {"job.py": 'if __name__ == "__main__":\n    pass\n'})
    g = build_graph(["job.py"], tmp_path / "repo", role_of, repo_name="repo", sched_dir=sched)
    assert klass_of(g, "file:job.py") == "live"


def run_usage(tmp: Path, files: dict[str, str], *, date: str = "") -> ProbeResult:
    repo = make_repo(tmp / "repo", files, date=date or ago(90))
    corpus = tuple(list_corpus(repo))
    copy = tmp / "run" / "src" / "repo"
    materialize(repo, corpus, copy, canary_files([USAGE_GRAPH]))
    target = RepoTarget("repo", repo, copy, frozenset({"python"}), corpus,
                        EnvInfo("no-env"), now=NOW)
    try:
        return run_probe(USAGE_GRAPH, target, tmp / "run" / "work")
    finally:
        release(copy)


def by_rule(res: ProbeResult, rule: str) -> dict[str, object]:
    return {f.anchor: f for f in res.findings if f.rule == rule}


def test_s1_orphan_likely_roots_never_dead(tmp_path: Path) -> None:
    res = run_usage(tmp_path, USAGE_FILES)
    assert res.status is ProbeStatus.OK and res.canary == "hit"
    dead = by_rule(res, "usage-graph/dead.file")
    assert set(dead) == {"file:orphan.py"}
    finding = dead["file:orphan.py"]
    assert finding.confidence is Confidence.LIKELY and finding.text_key is None
    assert {"P1", "P2"} <= {e["detail"] for e in finding.evidence if e["kind"] == "cap"}
    assert not any(f.anchor.startswith(("make:", "skill:", "cli:", "unit:", "workflow:"))
                   for f in res.findings if f.rule.startswith("usage-graph/dead"))


def test_zone_reported_not_dead_and_id_stable(tmp_path: Path) -> None:
    files = {"review.sh": '#!/bin/sh\nsh "$kit/local.sh"\n',
             "scripts/review/local.sh": "#!/bin/sh\necho\n"}
    first = run_usage(tmp_path / "a", files)
    shifted = run_usage(tmp_path / "b", {**files, "review.sh": '#!/bin/sh\n\n\nsh "$kit/local.sh"\n'})
    assert "file:scripts/review/local.sh" not in by_rule(first, "usage-graph/dead.file")
    ids = [{f.id for f in r.findings if f.rule == "usage-graph/unresolved-exec"}
           for r in (first, shifted)]
    assert ids[0] and ids[0] == ids[1]
    assert {f.severity for f in first.findings
            if f.rule == "usage-graph/unresolved-exec"} == {"low"}


def test_broken_and_stale_roots(tmp_path: Path) -> None:
    res = run_usage(tmp_path, {"Makefile": 'help:\n\t@echo "make gone"\ngone:\n\t@./gone.py\n'},
                    date=ago(400))
    assert "make:Makefile#gone" in by_rule(res, "usage-graph/broken-root")
    assert "make:Makefile#gone" in by_rule(res, "usage-graph/root-stale")
    fresh = run_usage(tmp_path / "f", {"Makefile": 'help:\n\t@echo "make x"\nx:\n\t@true\n'},
                      date=ago(30))
    assert by_rule(fresh, "usage-graph/root-stale") == {}


def test_syntax_error_in_source_is_partial(tmp_path: Path) -> None:
    assert run_usage(tmp_path, {"bad.py": "def f(:\n"}).status is ProbeStatus.PARTIAL


def test_report_graph_payload(tmp_path: Path) -> None:
    res = run_usage(tmp_path, USAGE_FILES)
    graph = res.extra["graph"]
    assert set(graph) == {"file:live.py", "file:orphan.py", "make:Makefile#help",
                          "make:Makefile#go", "skill:skills/s/SKILL.md"}
    assert graph["file:live.py"] == {"class": "live", "root": False,
                                     "edges": [{"kind": "make", "from": "Makefile:3"}]}
    assert graph["file:orphan.py"]["class"] == "orphan"
    assert graph["skill:skills/s/SKILL.md"]["root"] is True
    assert res.extra["surface"] == {"fleet": "absent", "sched_dir": None, "plists": [],
                                    "history": {"live.py": True, "orphan.py": True}}
```

**Sketch.** `dead_confidence`: live/root/zone → `None`; base
`orphan` → confirmed, otherwise candidate; caps P1 (fleet ≠ complete), P2
(no `sched_dir`), P3 (no history), P4 (< 60 days), P5 (mention) — each
down to `likely`. `classify` takes `now` from `RepoTarget.now` (tests — fixed
`NOW`). `unresolved-exec` — a string rule (key — text of the call line).
`root-stale` — root older than 180 days without a mention of its name outside
the defining file. The probe builds a separate canary graph (files
`.selfcheck-canary/usage-graph/` with role `source`) and stores
`graph` and `surface` in `extra`.

- [ ] **Step:** red → implement → green → lint/types → commit
  `feat(selfcheck): dead per matrix D1–D12, roots, usage-graph (§2.3, §3.2)`.

---

### Task 11: ast-dup and cli-overlap

**Files:** `selfcheck/dups.py`; test `tests/selfcheck/test_dups.py`.

`tests/selfcheck/test_dups.py`:

```python
"""Task 11 — ast-dup and cli-overlap (§3.3, §2.1 participant identity)."""

from __future__ import annotations

from pathlib import Path

import pytest

from selfcheck.corpus import list_corpus, materialize, release
from selfcheck.dups import AST_DUP, CLI_OVERLAP, dup_findings, function_hashes, overlaps
from selfcheck.env import EnvInfo
from selfcheck.model import Confidence
from selfcheck.probes.base import ProbeResult, ProbeSpec, ProbeStatus, RepoTarget, canary_files, run_probe
from tests.selfcheck.helpers import NOW, make_repo

BODY = "".join(f"    {n} = {n}_src + {i}\n" for i, n in enumerate("abcdefg"))


def func(name: str, threshold: int = 5, var: str = "x", deco: str = "",
         ann: str = "") -> str:
    sig = (f"def {name}({var}{ann}, a_src=0, b_src=0, c_src=0, d_src=0, e_src=0, "
           f"f_src=0, g_src=0):\n")
    return (f"{deco}{sig}    \"\"\"doc\"\"\"\n{BODY.replace('a_src', var)}"
            f"    return a if a > {threshold} else b\n")


def hashes(*sources: tuple[str, str]) -> list:
    return [h for src, path in sources for h in function_hashes(src, path)]


def test_exact_ignores_local_names_and_docstrings() -> None:
    one = function_hashes(func("one", var="x"), "a.py")[0]
    two = function_hashes(func("two", var="y").replace('"""doc"""', '"""other"""'), "b.py")[0]
    assert one.exact == two.exact


@pytest.mark.parametrize(("left", "right"), [
    (func("one"), func("two", deco="@cache\n")),
    (func("one"), func("two", ann=": int")),
])
def test_decorator_or_annotation_difference_is_not_exact(left: str, right: str) -> None:
    rules = [f.rule for f in dup_findings(hashes((left, "a.py"), (right, "b.py")), "repo")]
    assert "ast-dup/exact" not in rules


def test_structural_only_when_literals_differ() -> None:
    found = dup_findings(hashes((func("one", 5), "a.py"), (func("two", 9), "b.py")), "repo")
    assert [(f.rule, f.confidence) for f in found] == [("ast-dup/structural", Confidence.CANDIDATE)]
    assert any("9" in e["detail"] for e in found[0].evidence)


def test_exact_group_members_carry_qualname() -> None:
    found = dup_findings(hashes(*[(func(f"f{i}"), f"m{i}.py") for i in range(3)]), "repo")
    assert [(f.rule, f.occurrences, f.confidence) for f in found] == [
        ("ast-dup/exact", 3, Confidence.CONFIRMED)]
    assert {r["member"] for r in found[0].related} == {"f0", "f1", "f2"}
    assert found[0].text_key is None and found[0].severity == "medium"


def test_short_and_different_functions_ignored() -> None:
    short = "def s(x):\n    return x\n"
    other = func("o").replace("+", "-")
    assert dup_findings(hashes((short, "a.py"), (short, "b.py"), (func("f"), "c.py"),
                               (other, "d.py")), "repo") == []


@pytest.mark.parametrize(("a", "b", "hit"), [
    ({"--a", "--b", "--c", "--d"}, {"--a", "--b", "--c", "--d", "--e"}, True),   # 0.8
    ({"--a", "--b", "--c"}, {"--a", "--b", "--c", "--d"}, False),                # 0.75
    ({"--a"}, {"--a"}, False),                                                   # |∩| = 1
])
def test_jaccard_threshold(a: set[str], b: set[str], hit: bool) -> None:
    assert overlaps(frozenset(a), frozenset(b)) is hit


def run(spec: ProbeSpec, tmp: Path, files: dict[str, str]) -> ProbeResult:
    repo = make_repo(tmp / "repo", files)
    corpus = tuple(list_corpus(repo))
    copy = tmp / "run" / "src" / "repo"
    materialize(repo, corpus, copy, canary_files([spec]))
    target = RepoTarget("repo", repo, copy, frozenset({"python"}), corpus,
                        EnvInfo("no-env"), now=NOW)
    try:
        return run_probe(spec, target, tmp / "run" / "work")
    finally:
        release(copy)


def test_ast_dup_probe(tmp_path: Path) -> None:
    res = run(AST_DUP, tmp_path, {"a.py": func("one"), "b.py": func("two")})
    assert res.status is ProbeStatus.OK and res.canary == "hit"
    assert [f.rule for f in res.findings] == ["ast-dup/exact"]


PARSER = ("import argparse\n\n\ndef {n}():\n    p = argparse.ArgumentParser()\n"
          "    p.add_argument('--repo')\n    p.add_argument('--owner')\n"
          "    p.add_argument('--number')\n    p.add_argument('{extra}')\n    return p\n")


def test_cli_overlap_parsers_and_make_recipes(tmp_path: Path) -> None:
    res = run(CLI_OVERLAP, tmp_path, {
        "a.py": PARSER.format(n="a", extra="--mode"),
        "b.py": PARSER.format(n="b", extra="--mode"),
        "c.py": PARSER.format(n="c", extra="--other").replace("--owner", "--x"),
        "Makefile": ("one: ; @python3 ./a.py $(ARGS)\ntwo: ; @python3 ./a.py $(X)\n"
                     "three: ; @python3 ./b.py\n")})
    assert res.status is ProbeStatus.OK
    assert sorted(f.anchor.split(":")[1] for f in res.findings) == ["cli", "make"]
    make = next(f for f in res.findings if f.anchor.startswith("dup:make:"))
    assert make.occurrences == 2 and {r["member"] for r in make.related} == {"one", "two"}
    assert {f.severity for f in res.findings} == {"medium"}
    assert {f.confidence for f in res.findings} == {Confidence.CANDIDATE}


@pytest.mark.parametrize("spec", [AST_DUP, CLI_OVERLAP], ids=lambda s: s.name)
def test_parse_error_is_partial(spec: ProbeSpec, tmp_path: Path) -> None:
    res = run(spec, tmp_path, {"a.py": func("one"), "bad.py": "def f(:\n"})
    assert res.status is ProbeStatus.PARTIAL and "bad.py" in res.coverage["skipped"]
```

**Sketch.** exact: function copy, name `_`, only docstring and local
variable/argument names erased; **decorators, annotations, return type
preserved**. structural: additionally str/int/float literals. Functions
≥ 8 lines. Exact group ≥ 2 → `confirmed`; structural group not
entirely matching one exact → `candidate` with literals in evidence.
`overlaps(a, b)`: `len(a & b) >= 2 and len(a & b) / len(a | b) >= 0.8`.
Makefile recipes — via `make_recipes`, `$(X)` → `$V`.

- [ ] **Step:** red → implement → green → lint/types → commit
  `feat(selfcheck): ast-dup and cli-overlap (§3.3)`.

---

### Task 12: llm-sites

**Files:** `selfcheck/llm.py`, `selfcheck/rules/llm.yml`; test `tests/selfcheck/test_llm.py`.

`tests/selfcheck/test_llm.py`:

```python
"""Task 12 — llm-sites: call sites, AST argv, mechanism D, heuristics (§3.4)."""

from __future__ import annotations

from pathlib import Path

import pytest

from selfcheck.corpus import list_corpus, materialize, release
from selfcheck.env import EnvInfo
from selfcheck.llm import LLM_SITES, python_features
from selfcheck.probes.base import ProbeResult, ProbeStatus, RepoTarget, canary_files, run_probe
from tests.selfcheck.helpers import NOW, make_repo, require_tool

CLASSIFY = """import json
import subprocess


def classify(items):
    out = []
    for item in items:
        raw = subprocess.run(["claude", "-p", f"label {item}"],
                             capture_output=True, text=True).stdout
        out.append(json.loads(raw)["label"])
    return out
"""
REVIEW = """import subprocess


def review(diff):
    prompt = f"Review this diff: {diff}"
    return subprocess.run(["codex", "exec", prompt], capture_output=True).stdout
"""
VARIABLE_ARGV = """import subprocess


def spawn(prompt):
    cmd = ["codex", "exec", "--json", prompt]
    return subprocess.run(cmd, capture_output=True, text=True)
"""
ENDPOINT_TEXT = """DOCS = []
for name in ("a", "b"):
    DOCS.append("see /v1/messages for " + name)
"""
HARNESS = '#!/bin/sh\nclaude -p "$1" --output-format json --json-schema s.json\n'
SDK_LOOP = """import json

import anthropic


def tag(items):
    client = anthropic.Anthropic()
    out = []
    for item in items:
        msg = client.messages.create(model="m", max_tokens=5,
                                     messages=[{"role": "user", "content": f"tag {item}"}])
        out.append(json.loads(msg.content[0].text)["tag"])
    return out
"""
HTTP_CALL = """import requests


def ask(text):
    return requests.post("https://api.anthropic.com/v1/messages", json={"q": text}).text
"""
CONFIG = '[agents.reviewer]\nbinary = "codex"\nmodel = "claude-opus-5-5"\n'


def test_features_and_exclusion() -> None:
    feats, excluded = python_features(CLASSIFY, 8)
    assert {"fixed-schema", "loop"} <= set(feats) and not excluded
    assert python_features(REVIEW, 6)[1] is True


@pytest.fixture
def result(tmp_path: Path) -> ProbeResult:
    require_tool("semgrep")
    repo = make_repo(tmp_path / "repo", {"c.py": CLASSIFY, "r.py": REVIEW, "v.py": VARIABLE_ARGV,
                                         "e.py": ENDPOINT_TEXT, "harness": HARNESS,
                                         "agents.toml": CONFIG, "b.py": SDK_LOOP,
                                         "h.py": HTTP_CALL})
    corpus = tuple(list_corpus(repo))
    copy = tmp_path / "run" / "src" / "repo"
    materialize(repo, corpus, copy, canary_files([LLM_SITES]))
    target = RepoTarget("repo", repo, copy, frozenset({"python"}), corpus,
                        EnvInfo("no-env"), now=NOW)
    try:
        return run_probe(LLM_SITES, target, tmp_path / "run" / "work")
    finally:
        release(copy)


def test_candidates(result: ProbeResult) -> None:
    assert result.status is ProbeStatus.OK and result.canary == "hit"
    assert sorted(f.anchor for f in result.findings) == ["llm:b.py::tag", "llm:c.py::classify"]
    assert all(f.text_key is None for f in result.findings)
    assert {f.confidence.value for f in result.findings} == {"candidate"}


def test_inventory_mechanisms(result: ProbeResult) -> None:
    rows = {(i["path"], i["mechanism"], i["candidate"]) for i in result.extra["inventory"]}
    assert {("c.py", "A", True), ("r.py", "A", False), ("v.py", "A", False),
            ("harness", "A", False), ("b.py", "B", True), ("h.py", "C", False),
            ("agents.toml", "D", False)} <= rows
    assert not any(i["path"] == "e.py" for i in result.extra["inventory"])


def test_python_parse_error_is_partial(tmp_path: Path) -> None:
    require_tool("semgrep")
    repo = make_repo(tmp_path / "repo", {"c.py": CLASSIFY, "bad.py": "def f(:\n"})
    corpus = tuple(list_corpus(repo))
    copy = tmp_path / "run" / "src" / "repo"
    materialize(repo, corpus, copy, canary_files([LLM_SITES]))
    target = RepoTarget("repo", repo, copy, frozenset({"python"}), corpus,
                        EnvInfo("no-env"), now=NOW)
    try:
        res = run_probe(LLM_SITES, target, tmp_path / "run" / "work")
    finally:
        release(copy)
    assert res.status is ProbeStatus.PARTIAL and "bad.py" in res.coverage["skipped"]
```

**Sketch.** semgrep (`scan --config rules/llm.yml --json --metrics off
--disable-version-check --no-git-ignore --scan-unknown-extensions --quiet`)
finds candidate sites: any `subprocess.$F($X, ...)` in Python, harness call
lines in bash, `$C.messages.create(...)` /
`$C.chat.completions.create(...)`, HTTP calls `requests|httpx.$M($URL, …)` and
`urlopen($URL)`. For Python argv `$X` is resolved by the Task 9 evaluator
(this finds `cmd = [...]; subprocess.run(cmd)`); site A — only if
the first element is a harness. A line with an endpoint but no HTTP call — not a site.
Mechanism D: configs (`*.toml`, `*.yaml`, `*.yml`, `*.json`) with harness or
model name → inventory row, never a candidate. Candidate:
no exclusion and `fixed-schema` or `loop` present; a prompt invisible
statically (`"$1"`, `"$@"`, stdin) — inventory only (spec §3.4, rev 5.5);
`text_key = None`. semgrep does not treat broken Python as an error (measured), so
parse errors come from own `ast.parse` of each `.py` input →
`skipped`.

- [ ] **Step:** red → implement → green (with `SELFCHECK_REQUIRE_TOOLS=1`) →
  lint/types → commit `feat(selfcheck): llm-sites (§3.4)`.

---

### Task 13: delta

**Files:** `selfcheck/delta.py`; test `tests/selfcheck/test_delta.py`.

`tests/selfcheck/test_delta.py`:

```python
"""Task 13 — delta: fates, Δ1–Δ4, statuses, comparability key (§4.3, §2.1)."""

from __future__ import annotations

from pathlib import Path

import pytest

from selfcheck.delta import Fate, RunSnapshot, comparability_key, compute_delta, fate
from selfcheck.probes.base import ProbeResult, ProbeStatus
from selfcheck.probes.common import config_hash


def finding(fid: str, anchor: str, *, paths=("a.py",), related=None,
            probe: str = "ruff") -> dict:
    return {"id": fid, "probe": probe, "anchor": anchor, "owner_repo": "devtools",
            "occurrences": len(paths), "locations": [{"path": p, "line": 1} for p in paths],
            "related": related or []}


def snap(tmp: Path, *, scope=("devtools",), corpus=None, keys=None, findings=(),
         missing=()) -> RunSnapshot:
    corpus = corpus if corpus is not None else {"devtools": ["a.py"]}
    sources = {}
    for repo in scope:
        root = tmp / repo
        root.mkdir(exist_ok=True)
        for rel in corpus.get(repo, []):
            (root / rel).write_text("")
        sources[repo] = str(root)
    return RunSnapshot(
        run_id="r", scope=list(scope), materialized=[r for r in scope if r not in missing],
        probe_keys=keys if keys is not None else {
            f"{p}@{r}": "k" for r in scope for p in ("ruff", "ast-dup")},
        corpus={r: corpus.get(r, []) for r in scope}, sources=sources,
        findings={f["id"]: f for f in findings})


def test_new_persisting_changed(tmp_path: Path) -> None:
    base = snap(tmp_path, findings=[finding("a", "file:a.py"), finding("b", "file:a.py")])
    cur = snap(tmp_path, findings=[finding("a", "file:a.py"),
                                   finding("b", "file:a.py", paths=("a.py", "b.py")),
                                   finding("c", "file:a.py")])
    assert compute_delta(base, cur) == ({"a": "persisting", "b": "changed", "c": "new"}, [])


def test_line_shift_is_not_change(tmp_path: Path) -> None:
    moved = finding("a", "file:a.py")
    moved["locations"][0]["line"] = 40
    statuses, _ = compute_delta(snap(tmp_path, findings=[finding("a", "file:a.py")]),
                                snap(tmp_path, findings=[moved]))
    assert statuses == {"a": "persisting"}


def member(path: str, name: str, repo: str = "devtools") -> dict:
    return {"owner_repo": repo, "path": path, "line": 1, "member": name}


def test_participant_identity_includes_member(tmp_path: Path) -> None:
    old = finding("d", "dup:exact:x", probe="ast-dup", paths=("a.py", "a.py"),
                  related=[member("a.py", "f"), member("a.py", "g")])
    new = finding("d", "dup:exact:x", probe="ast-dup", paths=("a.py", "a.py"),
                  related=[member("a.py", "f"), member("a.py", "h")])
    statuses, _ = compute_delta(snap(tmp_path, findings=[old]), snap(tmp_path, findings=[new]))
    assert statuses == {"d": "changed"}


@pytest.mark.parametrize(("setup", "expected"), [
    ("checked", "resolved"), ("deleted", "resolved: file-removed"),
    ("excluded", "not-rechecked"), ("out-of-scope", "not-rechecked"),
    ("key-changed", "not-rechecked"), ("probe-failed", "not-rechecked"),
    ("repo-missing", "not-rechecked"),
])
def test_single_anchor_fates(tmp_path: Path, setup: str, expected: str) -> None:
    base = snap(tmp_path, findings=[finding("x", "func:a.py::f")])
    kwargs: dict = {}
    if setup in ("deleted", "excluded"):
        kwargs["corpus"] = {"devtools": []}
    if setup == "out-of-scope":
        kwargs |= {"scope": ("maestro",), "corpus": {"maestro": []}}
    if setup == "key-changed":
        kwargs["keys"] = {"ruff@devtools": "other"}
    if setup == "probe-failed":
        kwargs["keys"] = {"ruff@devtools": None}
    if setup == "repo-missing":
        kwargs["missing"] = ("devtools",)
    cur = snap(tmp_path, **kwargs)
    if setup == "deleted":
        (tmp_path / "devtools" / "a.py").unlink()
    _, gone = compute_delta(base, cur)
    assert gone == [{"id": "x", "status": expected, "anchor": "func:a.py::f"}]


DUP_MEMBERS = [member("a.py", "f"), member("m.py", "g", "maestro")]


@pytest.mark.parametrize(("fates", "expected"), [
    (("checked", "checked"), "resolved"),                  # Δ1
    (("deleted", "deleted"), "resolved: file-removed"),    # Δ2
    (("checked", "deleted"), "resolved"),                  # Δ3
    (("checked", "out-of-scope"), "not-rechecked"),        # Δ4
    (("checked", "excluded"), "not-rechecked"),            # Δ4
    (("unverified", "checked"), "not-rechecked"),          # Δ4
])
def test_dup_fates(tmp_path: Path, fates: tuple[str, str], expected: str) -> None:
    corpus = {"devtools": ["a.py"], "maestro": ["m.py"]}
    base = snap(tmp_path, scope=("devtools", "maestro"), corpus=corpus,
                findings=[finding("d", "dup:exact:abc", probe="ast-dup",
                                  paths=("a.py", "m.py"), related=DUP_MEMBERS)])
    scope, cur_corpus = ["devtools", "maestro"], {k: list(v) for k, v in corpus.items()}
    keys = {"ast-dup@devtools": "k", "ast-dup@maestro": "k"}
    for m, f in zip(DUP_MEMBERS, fates, strict=True):
        repo = m["owner_repo"]
        if f in ("deleted", "excluded"):
            cur_corpus[repo] = []
        if f == "out-of-scope":
            scope.remove(repo)
            keys.pop(f"ast-dup@{repo}")
        if f == "unverified":
            keys[f"ast-dup@{repo}"] = None
    cur = snap(tmp_path, scope=tuple(scope), corpus=cur_corpus, keys=keys)
    for m, f in zip(DUP_MEMBERS, fates, strict=True):
        if f == "deleted":
            (tmp_path / m["owner_repo"] / m["path"]).unlink()
    assert compute_delta(base, cur)[1][0]["status"] == expected


def test_persisting_dup_marks_unverified_participant(tmp_path: Path) -> None:
    three = DUP_MEMBERS + [member("b.py", "h")]
    corpus = {"devtools": ["a.py", "b.py"], "maestro": ["m.py"]}
    base = snap(tmp_path, scope=("devtools", "maestro"), corpus=corpus,
                findings=[finding("d", "dup:exact:abc", probe="ast-dup",
                                  paths=("a.py", "b.py", "m.py"), related=three)])
    now = finding("d", "dup:exact:abc", probe="ast-dup", paths=("a.py", "b.py"),
                  related=DUP_MEMBERS[:1] + [member("b.py", "h")])
    cur = snap(tmp_path, scope=("devtools",), corpus={"devtools": ["a.py", "b.py"]},
               findings=[now])
    statuses, _ = compute_delta(base, cur)
    assert statuses == {"d": "changed"}
    marked = [r for r in cur.findings["d"]["related"] if r.get("unverified")]
    assert [(r["owner_repo"], r["path"], r["member"]) for r in marked] == [
        ("maestro", "m.py", "g")]


def result(**kw) -> ProbeResult:
    return ProbeResult(probe=kw.get("probe", "usage-graph"), repo="devtools",
                       status=ProbeStatus.OK, tool_version=kw.get("version"),
                       config_hash=kw.get("config", ""))


def test_internal_analyzer_key_tracks_logic_and_roles() -> None:
    base = comparability_key(result(version="selfcheck 0.1.0/logic 1", config="roles-a"),
                             env_mode="no-env", surface={"fleet": "absent"}, run_dir="/r")
    assert base is not None
    assert base != comparability_key(result(version="selfcheck 0.1.0/logic 2", config="roles-a"),
                                     env_mode="no-env", surface={"fleet": "absent"}, run_dir="/r")
    assert base != comparability_key(result(version="selfcheck 0.1.0/logic 1", config="roles-b"),
                                     env_mode="no-env", surface={"fleet": "absent"}, run_dir="/r")


def test_key_tracks_env_mode_and_repo_config(tmp_path: Path) -> None:
    ruff = ProbeResult("ruff", "devtools", ProbeStatus.OK, tool_version="0.16.9",
                       argv=["ruff", "check", "--no-cache"])
    keys = {comparability_key(ruff, env_mode=m, surface=None, run_dir="/r")
            for m in ("no-env", "checkout-venv")}
    assert len(keys) == 2
    (tmp_path / "ruff.toml").write_text('[lint]\nignore = ["F401"]\n')
    first = config_hash(tmp_path, ("ruff.toml",))
    (tmp_path / "ruff.toml").write_text("[lint]\n")
    assert config_hash(tmp_path, ("ruff.toml",)) != first


@pytest.mark.parametrize(("scope", "keys", "expected"), [
    (("devtools",), {"ruff@devtools": "k"}, "resolved"),
    (("devtools",), {"ruff@devtools": None}, "not-rechecked"),
    (("maestro",), {}, "not-rechecked"),
])
def test_gone_instrument_finding(tmp_path: Path, scope, keys, expected) -> None:
    # Finding.probe of an instrument finding is "selfcheck" (rule prefix, §2.1):
    # the probe under judgement must come from the anchor, not from this field.
    item = {"id": "p", "probe": "selfcheck", "anchor": "probe:devtools#ruff",
            "owner_repo": "devtools", "occurrences": 1,
            "locations": [{"path": "-", "line": 1}], "related": [],
            "rule": "selfcheck/probe-failed"}
    base = snap(tmp_path, findings=[item])
    cur = snap(tmp_path, scope=scope, corpus={r: [] for r in scope}, keys=keys)
    assert compute_delta(base, cur)[1][0]["status"] == expected


def test_fate_values(tmp_path: Path) -> None:
    base = snap(tmp_path)
    assert fate(base, base, "devtools", "a.py", "ruff") is Fate.CHECKED
```

**Sketch.** Fate order: outside scope → `out-of-scope`; not materialized →
`unverified`; not in corpus and not on disk → `deleted`; not in corpus →
`excluded`; current probe key `None` or different from baseline → `unverified`;
otherwise `checked`. Duplicate participant — `(owner_repo, path, member)`. `changed` —
different `occurrences`, set of paths, or set of participants.
Comparability key: sha1 of (probe, `tool_version`, `config_hash`, argv options
without run directory paths, env mode, surface for usage-graph); for
own analyzers `tool_version = "selfcheck <version>/logic <N>"`,
`config_hash` — sha1 of `[roles]` and `[corpus]`. Gone instrument finding
(`probe:<repo>#<probe>`): `resolved` if repo is in scope and probe key is
currently not `None`; otherwise `not-rechecked`.

- [ ] **Step:** red → implement → green → lint/types → commit
  `feat(selfcheck): delta — fates and Δ1–Δ4 (§4.3)`.

---

### Task 14: registry, report, orchestrator, make, CI, acceptance

**Files:** `selfcheck/registry.py`, `selfcheck/report.py`, `selfcheck/run.py`,
`selfcheck/__main__.py`, `selfcheck.toml`; `Makefile`,
`.github/workflows/ci.yml`, `CLAUDE.md`; tests
`tests/selfcheck/test_registry.py`, `tests/selfcheck/test_run.py`.

`tests/selfcheck/test_registry.py`:

```python
"""Task 14 — registry invariants (§1.2, §4.1)."""

from __future__ import annotations

from selfcheck.registry import REGISTRY
from selfcheck.roles import Role, role_of

EXPECTED = {"ruff", "pyrefly", "vulture", "radon", "deptry", "shellcheck", "actionlint",
            "zizmor", "jscpd", "usage-graph", "ast-dup", "cli-overlap", "llm-sites"}


def test_registry_invariants() -> None:
    names = [s.name for s in REGISTRY]
    assert len(names) == len(set(names)) and set(names) == EXPECTED
    assert all(s.executes_target_code is False for s in REGISTRY)
    paths = [s.canary.relpath for s in REGISTRY]
    assert len(paths) == len(set(paths))
    assert all(role_of(p) is Role.CANARY for p in paths)
    assert all(s.logic_version >= 1 for s in REGISTRY if s.analyze is not None)
    assert all(s.rules for s in REGISTRY)
```

`tests/selfcheck/test_run.py`:

```python
"""Task 14 — orchestrator, report, exit codes (§1, §4.2–4.3, §0 criteria)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

import hashlib

from selfcheck import run as run_module
from selfcheck.corpus import snapshot_hashes
from selfcheck.registry import REGISTRY
from selfcheck.graph.probe import USAGE_GRAPH
from selfcheck.probes.base import Canary, ProbeResult, ProbeSpec, ProbeStatus
from selfcheck.probes.python_tools import RUFF
from selfcheck.report import new_run_dir
from selfcheck.run import exit_code, main
from tests.selfcheck.helpers import plist_dir, require_npx_package, require_tool, workspace


@pytest.mark.parametrize(("statuses", "code"), [
    ([ProbeStatus.OK, ProbeStatus.SKIPPED], 0),
    ([ProbeStatus.OK, ProbeStatus.PARTIAL], 2),
    ([ProbeStatus.FAILED, ProbeStatus.UNAVAILABLE], 2),
    ([ProbeStatus.OK, ProbeStatus.UNAVAILABLE], 3),
])
def test_exit_codes(statuses, code) -> None:
    assert exit_code([ProbeResult("p", "r", s) for s in statuses]) == code


def test_run_dirs_unique_under_frozen_time(tmp_path: Path) -> None:
    now = datetime(2026, 9, 26, 12, 0, tzinfo=UTC)
    first, _ = new_run_dir(tmp_path, now)
    second, _ = new_run_dir(tmp_path, now)
    assert first != second and first.startswith("20260926T120000Z-")


def test_run_dir_collision_retries_then_gives_up(tmp_path: Path) -> None:
    now = datetime(2026, 9, 26, tzinfo=UTC)
    new_run_dir(tmp_path, now, token=lambda: "aaaaaa")
    tokens = iter(["aaaaaa", "aaaaaa", "bbbbbb"])
    assert new_run_dir(tmp_path, now, token=lambda: next(tokens))[0].endswith("bbbbbb")
    with pytest.raises(OSError):
        new_run_dir(tmp_path, now, token=lambda: "aaaaaa")


def args(ws: Path, *extra: str) -> list[str]:
    return ["--workspace", str(ws), "--manifest", str(ws / "m.toml"),
            "--out", str(ws / "out"), "--config", str(ws / "none.toml"), *extra]


def reports(ws: Path) -> list[dict]:
    runs = sorted((ws / "out").iterdir(), key=lambda p: (p / "report.json").stat().st_mtime_ns)
    return [json.loads((r / "report.json").read_text()) for r in runs]


def test_end_to_end_report_delta_and_provenance(tmp_path: Path, capsys) -> None:
    ws = workspace(tmp_path)
    sched = plist_dir(tmp_path, ["/x/devtools/live.py"], name="dev.atp.live.plist")
    before = snapshot_hashes(ws / "devtools")
    extra = ("--probe", "usage-graph", "--probe", "ast-dup", "--sched-dir", str(sched))
    assert main(args(ws, *extra)) == 0
    printed = capsys.readouterr().out.strip()
    assert main(args(ws, *extra)) == 0
    assert snapshot_hashes(ws / "devtools") == before                 # §6.2
    first, doc = reports(ws)
    assert printed.endswith(f"{first['run']['run_id']}/report.md")    # m1
    dead = [f for f in doc["findings"] if f["rule"] == "usage-graph/dead.file"]
    assert [f["anchor"] for f in dead] == ["file:orphan.py"]
    assert doc["delta"]["statuses"][dead[0]["id"]] == "persisting"
    run = doc["run"]
    assert run["manifest"]["entries_read"] == 1 and run["host"]
    assert run["scope"] == ["devtools"]
    assert run["config_sha1"] == hashlib.sha1(b"").hexdigest()
    assert len(run["repos"]["devtools"]["head"]) == 40
    assert run["repos"]["devtools"]["dirty"] is False
    assert run["surface"]["plists"] == ["dev.atp.live.plist"]
    live = doc["graph"]["devtools"]["file:live.py"]
    assert live["class"] == "live"
    assert {e["kind"] for e in live["edges"]} == {"make", "sched"}
    assert all(p["rules"] for p in doc["probes"] if p["status"] == "ok")
    assert not (ws / "out" / run["run_id"] / "src" / "devtools").exists()
    md = (ws / "out" / run["run_id"] / "report.md").read_text()
    assert "| usage-graph | devtools | ok |" in md


BOOM = ProbeSpec(name="boom", languages=frozenset({"any"}), input_mode="files",
                 select=lambda t: t.corpus,
                 canary=Canary(".selfcheck-canary/boom/c.py", "x = 1\n", "boom/X", "file:x"),
                 analyze=lambda ctx: 1 / 0, logic_version=1, rules=("boom/X",))


def test_failed_probe_is_a_finding_and_run_continues(tmp_path: Path) -> None:
    ws = workspace(tmp_path)
    assert main(args(ws), registry=(BOOM, USAGE_GRAPH)) == 2
    (doc,) = reports(ws)
    assert {p["probe"]: p["status"] for p in doc["probes"]} == {"boom": "failed",
                                                              "usage-graph": "ok"}
    assert any(f["rule"] == "selfcheck/probe-failed" and f["severity"] == "high"
               for f in doc["findings"])
    assert not (ws / "out" / doc["run"]["run_id"] / "src" / "devtools").exists()


def test_relative_out_from_make_style_cwd(tmp_path: Path, monkeypatch) -> None:
    require_tool("ruff")
    ws = workspace(tmp_path, {"a.py": "import os\n"})
    monkeypatch.chdir(ws / "devtools")
    code = main(["--workspace", "..", "--manifest", "../m.toml", "--config", "none.toml"],
                registry=(RUFF,))
    (doc,) = [json.loads(p.read_text()) for p in (ws / "devtools" / "out" / "selfcheck").glob(
        "*/report.json")]
    assert code == 0 and doc["probes"][0]["status"] == "ok"
    assert any(f["rule"] == "ruff/F401" for f in doc["findings"])


def test_bad_config_and_unknown_repo_exit_4(tmp_path: Path) -> None:
    ws = workspace(tmp_path)
    (ws / "bad.toml").write_text("[[allow]]\nanchor = 'x'\n")
    bad = args(ws)
    bad[bad.index("--config") + 1] = str(ws / "bad.toml")
    assert main(bad) == 4
    assert main(args(ws, "--repo", "nope")) == 4


def test_full_registry_leaves_source_untouched(tmp_path: Path, monkeypatch) -> None:
    for spec in REGISTRY:
        if spec.name == "jscpd":
            require_npx_package("jscpd@4.3.0")
        elif spec.binary:
            require_tool(spec.binary)
    ws = workspace(tmp_path, {"a.py": "import os\n", "run.sh": "#!/bin/sh\necho $1\n"})
    repo = ws / "devtools"
    before = snapshot_hashes(repo)
    before.pop(".git/index", None)
    index_mtime = (repo / ".git" / "index").stat().st_mtime_ns
    monkeypatch.chdir(repo)
    code = main(["--workspace", "..", "--manifest", "../m.toml", "--config", "none.toml"])
    after = {k: v for k, v in snapshot_hashes(repo).items()
             if not k.startswith("out/") and k != ".git/index"}
    assert code in (0, 3)
    assert after == before
    assert (repo / ".git" / "index").stat().st_mtime_ns == index_mtime


def test_repo_missing_is_finding_and_exit_2(tmp_path: Path) -> None:
    ws = workspace(tmp_path)
    (ws / "m.toml").write_text('[tools.devtools]\ngit_dir = "devtools"\n'
                               '[apps.ghost]\ngit_dir = "ghost"\n')
    assert main(args(ws, "--repo", "devtools", "--repo", "ghost",
                     "--probe", "usage-graph")) == 2
    (doc,) = reports(ws)
    assert any(f["rule"] == "selfcheck/repo-missing" for f in doc["findings"])


def test_report_write_failure_exit_4(tmp_path: Path, monkeypatch) -> None:
    ws = workspace(tmp_path)

    def fail(run_dir, doc):
        raise OSError("disk full")

    monkeypatch.setattr(run_module, "write_report", fail)
    assert main(args(ws, "--probe", "usage-graph")) == 4


def test_cleanup_failure_is_a_warning(tmp_path: Path, monkeypatch) -> None:
    ws = workspace(tmp_path)
    monkeypatch.setattr(run_module, "release", lambda dest: f"cleanup failed: {dest}")
    assert main(args(ws, "--probe", "usage-graph")) == 0
    (doc,) = reports(ws)
    assert any(w.startswith("cleanup failed") for w in doc["run"]["warnings"])
```

**Sketch.** `main`: parse → resolve paths → config and manifest (error → 4) →
`new_run_dir` → per repo: corpus (`--path` filters), environment,
`repo_state`, materialize, probes (each isolated), `finally: release`
→ instrument findings → env policy → allowlist → snapshot → baseline run
(`find_baseline` by `report.json` write time) → delta → report (write error
→ 4) → print path of `report.md` → `exit_code`. `host` —
`socket.gethostname()`.

- [ ] **Step 1:** red → implement → green.
- [ ] **Step 2:** `selfcheck.toml`:

```toml
# selfcheck — allowlist and roles for devtools (spec §1.4, §2.4).
[[allow]]
anchor = "file:issue_console.py"
reason = "untouchable per owner decision: new TUI — new file"
until = 2027-03-31
```

- [ ] **Step 3:** `Makefile` — add `selfcheck selfcheck-dogfood` to `.PHONY`;
  in `help` after line `make edge-check`:

```make
	@echo "  make selfcheck ARGS='[--repo r] [--sched-dir ~/Library/LaunchAgents]' — self-diagnostics: bugs, dead, duplicates, LLM calls (report in out/selfcheck/)"
	@echo "  make selfcheck-dogfood — selfcheck tests with required tools + run on own package"
```

  targets:

```make
selfcheck: ; @uv run --frozen --group selfcheck python -m selfcheck --workspace $(WORKSPACE) --manifest $(MANIFEST) $(ARGS)
selfcheck-dogfood: ; @SELFCHECK_REQUIRE_TOOLS=1 uv run --frozen --group selfcheck pytest tests/selfcheck -q && uv run --frozen --group selfcheck python -m selfcheck --workspace $(WORKSPACE) --manifest $(MANIFEST) --repo devtools --path 'selfcheck/**' --path 'tests/selfcheck/**' --path Makefile --path pyproject.toml
```

- [ ] **Step 4:** CI (`.github/workflows/ci.yml`, after `make plan-check-selftest`):

```yaml
      - run: uv sync --frozen --group selfcheck
      - run: SELFCHECK_REQUIRE_TOOLS=1 uv run --frozen --group selfcheck pytest tests/selfcheck -q
```

  verify `actionlint` and `zizmor --offline` on `ci.yml` — no new findings.
- [ ] **Step 5:** `CLAUDE.md`, "Tools" table, row after `edge_check.py`:

```markdown
| `selfcheck/` | self-diagnostics (`make selfcheck`): static probes (ruff, pyrefly, vulture, deptry, radon, shellcheck, actionlint, zizmor, jscpd, semgrep) + own (usage graph, ast-dups, cli-overlap, LLM calls); report `out/selfcheck/<run_id>/report.{json,md}`, advisory only. Spec `docs/superpowers/specs/2026-09-25-selfcheck-design.md`; probes that execute target code — separate spec S4 |
```

- [ ] **Step 6:** full run:

```bash
uv run --frozen pytest -q
SELFCHECK_REQUIRE_TOOLS=1 uv run --frozen --group selfcheck pytest tests/selfcheck -q
uv run --frozen --group selfcheck ruff format --check selfcheck tests/selfcheck
uv run --frozen --group selfcheck ruff check selfcheck tests/selfcheck
uv run --frozen --group selfcheck pyrefly check selfcheck
```

- [ ] **Step 7:** S1 acceptance on devtools (§7):

```bash
REPORT_MD=$(uv run --frozen --group selfcheck python -m selfcheck --workspace .. \
  --manifest ../ai-orchestrators-workspace/workspace-manifest.toml \
  --sched-dir ~/Library/LaunchAgents); echo "exit=$?"
python3 - "${REPORT_MD%.md}.json" <<'EOF'
import json, sys
doc = json.load(open(sys.argv[1]))
dead = {f["anchor"] for f in doc["findings"] if f["rule"].startswith("usage-graph/dead")}
must_live = {"file:issue_worker.py", "file:deploy/r16/setup.sh"}
bad = sorted(a for a in dead if a in must_live or a.startswith("file:scripts/review/"))
print("probes:", {f'{p["probe"]}': p["status"] for p in doc["probes"]})
print("dead:", len(dead), "false-dead on required nodes:", bad)
assert not bad, bad
EOF
```

  Expected: script without `AssertionError`; `exit` 0 or 2/3 with reason from
  the probe table in the PR description (`failed` caused by selfcheck itself is
  fixed before PR). In S1 there are no `confirmed` dead (P1); all `likely` dead
  should be reviewed manually and recorded in the PR: how many are real, how many
  are false and why (input for S2).
- [ ] **Step 8:** `make selfcheck-dogfood`; commit
  `feat(selfcheck): orchestrator, report, make, CI; S1 acceptance`; in `TODO.md`
  mark `@id:selfcheck-s1` as done.
