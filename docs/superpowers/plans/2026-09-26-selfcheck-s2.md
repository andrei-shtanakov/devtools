# selfcheck S2 — implementation plan (`--fleet`)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** S2 stage of selfcheck — `--fleet`. The run reads all manifest repos and
the command umbrella through two channels:
- precise (edges `fleet`);
- textual (ceiling P5 by node keys).

Additionally, this stage introduces:
- fleet canary on every run;
- strict `fleet = complete`, under which `confirmed` dead becomes
  reachable;
- role `vendored-in` from vendor declarations with fail-closed.

**Architecture:** new subpackage `selfcheck/fleet/`:
- `reader` — reading fleet repos and their state;
- `match` — precise and textual channels;
- `assemble` — fleet composition, completeness, canary, `fleet-partial` findings.

Other changes:
- module `selfcheck/vendor.py` — declarations;
- targeted S1 fixes: `commands.Scan.external`, `model.Graph.external`,
  parameter `texts` in `build_graph`, new fields `NodeFacts`, `fleet_only`,
  parameter `fleet_view` in `RepoTarget`, flag `--fleet`, report.

The fleet is read once per run; probes are not run against fleet repos.

**Tech Stack:** Python ≥3.12 (stdlib + `pyyaml`), pytest, git. No new
dependencies.

**Spec:** `docs/superpowers/specs/2026-09-25-selfcheck-design.md`, **rev 5.7**:
§9 plus references in §1.4, §2.3, §3.2.1, §3.2.4, §4.3, §7, §8. This plan covers only
the S2 stage. Item `selfcheck-zone-narrow` (narrowing the "caller's directory" zone)
is separate.

## Plan type — what is normative

The genre is the same as the S1 plan.
- **Normative:** tests (full code in tasks), the "Interfaces" section, task order,
  Global Constraints, traceability table. When sketch, prose, and test disagree, the test wins.
  When test and spec disagree, the spec wins: the test is fixed in a separate commit with an explanation.
- **Non-normative:** sketches. The implementer completes bodies via TDD.
- **Red phase already completed** (2026-09-26, on the files of this plan, after
  review round 1 of the pair):
  - Task 0 fixtures are green (3 passed);
  - `test_fleet_reader`, `test_fleet_match`, `test_fleet_assemble`,
    `test_fleet_run` fail at collection with `ModuleNotFoundError:
    selfcheck.fleet`;
  - `test_vendor` and `test_fleet_classify` — on `ModuleNotFoundError:
    selfcheck.vendor`; `fleet_only` in `classify` is also missing;
  - `ruff check` and `ruff format --check` over tests are clean.

  Verified after review round 2 of the pair.

  The first step of each task repeats the red-check for its module.

## Global Constraints

- Shipped code does not read or resolve `_cowork_output/` (root CLAUDE.md).
  The root umbrella is not part of the fleet (§9.2).
- Probes are not run against fleet repos. Fleet repos are not materialized. selfcheck
  writes nothing to fleet repos.
- Git over the fleet — read-only with `GIT_OPTIONAL_LOCKS=0`: `ls-files`,
  `rev-parse`, `symbolic-ref`, `rev-list`, `status --porcelain -z`. Network is
  not touched: no `fetch`.
- **Forbidden:** `diff-index` (false dirty on stat-only change),
  `git diff` and `update-index --refresh` — both write the index even with
  `GIT_OPTIONAL_LOCKS=0` (review pair measurement r1, M2).
- `dirty` is exactly `git status --porcelain -z` being non-empty (§9.6 point 5).
  S1's own `corpus.repo_state` suffers the same false dirty. Task 6
  marks it with a `TODO:` comment but does not fix it: it is an S1 report field, outside
  S2.
- Environment for each git call over the fleet and for the canary: all `GIT_*` are
  removed from `os.environ` except `GIT_OPTIONAL_LOCKS=0`. Inherited
  `GIT_DIR`, `GIT_WORK_TREE` and `GIT_INDEX_FILE` would otherwise redirect all reads.
- The canary commit adds `GIT_AUTHOR_NAME`, `GIT_AUTHOR_EMAIL`,
  `GIT_COMMITTER_NAME`, `GIT_COMMITTER_EMAIL` = selfcheck and
  `-c commit.gpgsign=false -c core.hooksPath=/dev/null`.
- Path `FETCH_HEAD` — `git rev-parse --git-path FETCH_HEAD`: this is correct for
  worktree and gitfile. "Inside repo" for a symlink — comparison of
  `os.path.realpath` of the target with `os.path.realpath` of the repo (on macOS `/var` is
  a link to `/private/var`).
- `USAGE_GRAPH.logic_version` = 2: logic changes even without `--fleet` (role
  `vendored-in`, P6, `partial`), and the comparability key must reflect this
  (§4.3).
- The fleet is read once per run and cached by repo name. Fleet R is
  U − {R} (§9.2), where U = unique `git_dir` from manifest ∪ {manifest repo}.
- Fleet channels are called through module attributes: `match.match_external`,
  `match.find_mentions`, `reader.stale_reasons`, not through `from … import`
  inside `assemble`. Canary tests patch them on the module.
- Everything else — same as in S1:
  - absolute paths;
  - probe exception is its status;
  - exit codes 0/2/3/4;
  - `ruff format`, `ruff check` and `pyrefly check` green after each task.
- Textual channel — one pass per file, no "nodes × files" iteration (≈150 nodes × 3 keys × 9000 files).
  Overlapping keys must all be found (`test_overlapping_keys_are_all_found`), so
  a single alternation expression with `finditer` is not suitable — algorithm in the
  Task 2 sketch.

## Review Focus

1. Names with spaces and non-ASCII in a neighbor's corpus —
   `test_fleet_reader::test_texts_binary_utf16_utf32_and_clean_state`
   (`with-space/u.md`).
2. Neighbor files in UTF-16 and latin-1 — same test.
3. Manifest outside a git repo (as in S1 fixtures) — no manifest repo and no
   "+1" — `test_fleet_assemble::test_composition_includes_manifest_repo`
   (`fleet_names(info, None, …)`).
4. Two repos in `scope` referencing each other —
   `test_fleet_run::test_other_scope_repos_are_fleet_for_each_other`,
   `test_surface_fleet_is_the_worst_over_scope`.
5. Textual channel time on a real fleet (≈9000 files) — Task 6 acceptance step:
   `--fleet` overhead per run on devtools (fleet read and textual channel) fits within
   120 s; time is written to the acceptance note.
   Full `make selfcheck` is longer by S1 probe time — the budget does not cover it
   (measurement #412: overhead ≈26 s, full run ≈156 s, of which S1 probes ≈120 s).

## Traceability table: spec requirement → test

| Spec | Requirement | Test(s) |
|---|---|---|
| §9.2 | composition: U − {R}, manifest repo, other `scope` repos; root umbrella excluded | `test_fleet_assemble::test_composition_includes_manifest_repo`, `test_root_umbrella_is_never_a_fleet_repo`; `test_fleet_run::test_other_scope_repos_are_fleet_for_each_other` |
| §9.2 | reading: bytes, NUL → binary, UTF-16/32 BOM, names with spaces, symlink not read (realpath), `GIT_*` cleaned | `test_fleet_reader::test_texts_binary_utf16_utf32_and_clean_state`, `test_unreadable_symlink_out_and_submodule`, `test_inherited_git_environment_is_ignored` |
| §9.2 | fleet does not depend on `[corpus] exclude` and `[roles]` `scope` | `test_fleet_run::test_fleet_ignores_scope_corpus_exclude_and_roles` |
| §9.3 | external target → `fleet`: `run:`, recipe, `working-directory`, each path segment occurrence, case, `chrome/` compromise; `$`-token and prose — not edges | `test_fleet_match::test_match_external`, `test_fleet_edges_from_neighbour_sources`, `test_apply_fleet_wires_edges_and_mentions` |
| §9.3 | `fleet-only`; "fleet-only: N" with `--fleet`, "—" without it | `test_fleet_classify::test_fleet_only_class_and_payload`; `test_fleet_run::test_fleet_end_to_end`, `test_without_fleet_nothing_else_changes` |
| §9.4 | keys; word boundary; case; overlapping keys; keys with non-ASCII and space | `test_fleet_match::test_node_keys`, `test_mention_boundaries`, `test_module_key_boundaries`, `test_overlapping_keys_are_all_found`, `test_keys_outside_the_token_class_are_found` |
| §9.4, §9.8 | any role and any extension: neighbor test, `.ex`, `zsh`, `"$WS/…"` in `run:`, `python -m` in `justfile`, `TODO.md` → P5 | `test_fleet_run::test_every_text_form_of_a_neighbour_caps_dead`, `test_fleet_end_to_end` |
| §9.4 | `mentioned-in` ≤ 5 places plus counter | `test_fleet_classify::test_mentions_capped_at_five_with_a_count` |
| §9.5 | canary: git repo, directory at R, its own git identity; passes probe wiring; each channel and `stale` are caught; source — only canary files; isolation | `test_fleet_match::test_canary_passes_through_apply_fleet`, `test_canary_counts_only_its_own_files`; `test_fleet_assemble::test_canary_per_scope_repo`, `test_canary_commit_ignores_the_callers_git_identity`, `test_canary_commit_survives_gpgsign_and_hooks`, `test_broken_stale_check_is_a_canary_miss`, `test_complete_fleet`; `test_fleet_run::test_broken_channel_fails_the_probe`, `test_fleet_end_to_end` (canary not in graph and not in `surface.history`) |
| §9.6 | reasons `missing`, `ls-files`, `empty`, `unreadable`, `symlink-out`, `submodule`, `stale`, `fleet:count` (with evidence); one finding per (repo, reason) | `test_fleet_reader::*`; `test_fleet_assemble::test_partial_causes_are_findings`, `test_one_finding_per_repo_and_cause`, `test_count_mismatch_is_partial_with_evidence` |
| §9.6 | `stale`: no `origin/HEAD`, behind, ahead, wrong branch, detached, dirty; stat-only change — not dirty; `fetched_at` | `test_fleet_reader::test_stale_forms`, `test_stat_only_change_is_not_dirty`, `test_stale_is_a_problem_and_fetched_at` |
| §9.6 | exit code unchanged, P1 stays, `surface.fleet` — worst over `scope`, `resolved` fate only with `usage-graph ok` and `--fleet` | `test_fleet_run::test_partial_fleet_keeps_p1_exit_code_and_fates`, `test_surface_fleet_is_the_worst_over_scope`, `test_fleet_fate_without_fleet_is_not_rechecked`, `test_fleet_fate_needs_an_ok_probe` |
| §9.6 | completeness phrase and refs age (both branches); `fleet_repos`, `manifest_sha1`; key includes composition | `test_fleet_run::test_fleet_end_to_end`, `test_refs_age_phrase`, `test_fleet_composition_enters_the_key`; `test_fleet_assemble::test_complete_fleet` |
| §9.7 | candidates; formats A–D; grammar; unparsed forms | `test_vendor::test_candidates`, `test_four_formats`, `test_unparsed` |
| §9.7 | role, double declaration (two table rows), dangling row, `tests/` not a candidate | `test_vendor::test_vendor_roles_members_and_double_declaration`; `test_fleet_run::test_fleet_end_to_end` |
| §9.7 | fail-closed: named paths from root and from directory, the candidate itself, P6, `partial` → exit code 2 (and without `--fleet`) | `test_vendor::test_unparsed_candidate_fails_closed`; `test_fleet_classify::test_classify_protected_and_decl_cap`; `test_fleet_run::test_broken_declaration_is_partial_exit_2_and_p6`, `test_broken_declaration_without_fleet_is_exit_2` |
| §2.3 | D1 via `--fleet`, D13–D16, P6 | `test_fleet_classify::test_s2_matrix`; `test_fleet_run::test_fleet_end_to_end` |
| §4.3 | `logic_version` 2 | `test_fleet_run::test_usage_graph_logic_version_bumped` |
| without `--fleet` | only changes: role `vendored-in`, P6 and `partial` from declarations, fields `vendored`/`fleet_only` in payload, "fleet-only: —", ≤5 `mentioned-in` places, `logic_version`; everything else — same as S1 | `test_fleet_run::test_without_fleet_nothing_else_changes`, `test_broken_declaration_without_fleet_is_exit_2`; full S1 suite green (fix of one S1 test — Task 4) |
| §9.8 | acceptance on devtools | Task 6, steps 5–6 |

## Interfaces (normative)

```python
# selfcheck/graph/commands.py — addition
@dataclass
class Scan:
    ...
    external: list[str] = field(default_factory=list)
    # a literal program path in command position that resolved to no file of
    # this repo, normalised against the known base ("../devtools/x.py").
    # Collected only when base_known; "$" tokens never land here.

# selfcheck/graph/model.py — addition
@dataclass
class Graph:
    ...
    external: list[tuple[str, EdgeKind, Location]] = field(default_factory=list)

# selfcheck/graph/build.py — change
def build_graph(files, root, role, *, repo_name, sched_dir,
                texts: Mapping[str, str] | None = None) -> Graph: ...
# texts given → no disk reads (the fleet reader is the only reader of a fleet repo)

# selfcheck/fleet/reader.py
STALE = ("no-origin-head", "not-default-branch", "detached", "behind", "ahead", "dirty")

@dataclass(frozen=True)
class RepoState:
    head: str | None
    branch: str | None          # None when detached
    default: str | None         # branch of refs/remotes/origin/HEAD
    behind: int | None
    ahead: int | None
    dirty: bool
    fetched_at: str | None      # ISO mtime of .git/FETCH_HEAD, None if absent
    stale: tuple[str, ...]      # subset of STALE, in STALE order

@dataclass
class FleetRepo:
    name: str
    path: Path
    texts: dict[str, str] = field(default_factory=dict)   # rel → decoded text
    binary: int = 0
    problems: list[tuple[str, str]] = field(default_factory=list)  # (cause, detail)
    state: RepoState | None = None

def stale_reasons(path: Path) -> RepoState: ...   # the single source of .stale
def read_repo(path: Path, name: str) -> FleetRepo: ...
# read_repo calls stale_reasons through the module global (tests patch it)

# selfcheck/fleet/match.py
def match_external(target: str, scope_name: str, scope_files: frozenset[str]) -> list[str]: ...
def fleet_edges(repo: FleetRepo, scope_name: str,
                scope_files: frozenset[str]) -> list[tuple[str, Location]]: ...
    # Location.path = "<repo>:<rel>"
def node_keys(path: str) -> tuple[str, ...]: ...
def find_mentions(keys: Mapping[str, Sequence[str]], texts: Mapping[str, str],
                  source: str) -> dict[str, list[str]]: ...
    # anchor → ["<source>:<rel>", …] (sorted, unique); overlapping keys all found
def apply_fleet(g: Graph, repos: Sequence[FleetRepo], scope_name: str) -> None: ...
    # THE wiring: for every repo, fleet_edges → g.add(path, FLEET, where) and
    # find_mentions over node_keys of every FILE node of g → g.mention(anchor, src).
    # Calls match_external / find_mentions through module globals (tests patch them).

# selfcheck/fleet/assemble.py
CANARY_NODE = ".selfcheck-canary/usage-graph/fleet_canary.py"
CANARY_REPO = "fleet-canary"        # repo name = source prefix of canary hits
CANARY_WORKFLOW = ".github/workflows/c.yml"
CANARY_NOTES = "notes.md"

@dataclass
class FleetView:
    repos: list[FleetRepo]
    expected: tuple[str, ...]
    canary_misses: list[str]        # load-time misses: only "stale"
    canary: FleetRepo | None        # the canary neighbour, never in .repos
    def status(self) -> str: ...    # "complete" | "partial"

def manifest_repo(manifest: Path) -> RepoEntry | None: ...
def fleet_names(info: ManifestInfo, mrepo: RepoEntry | None,
                scope: Sequence[str]) -> tuple[str, ...]: ...
def load_fleet(workspace: Path, names: Sequence[str], run_dir: Path, *,
               scope_name: str,
               cache: dict[str, FleetRepo] | None = None,
               paths: Mapping[str, Path] | None = None) -> FleetView: ...
def build_canary(root: Path, scope_name: str,
                 forms: Sequence[str] = ("precise", "text")) -> Path: ...
def canary_misses(g: Graph) -> list[str]: ...
    # after apply_fleet(g, [..., view.canary], R): "precise" unless CANARY_NODE has a
    # FLEET edge from f"{CANARY_REPO}:{CANARY_WORKFLOW}"; "text" unless its mentions
    # contain f"{CANARY_REPO}:{CANARY_NOTES}"; order precise, text
def fleet_findings(view: FleetView, scope_repo: str) -> list[Finding]: ...
    # one per (repo, cause), locations Location(f"{repo}:{detail}", 1);
    # fleet:count carries evidence {"kind":"expected"|"actual","detail":"a, b"} (sorted)
def surface_repos(view: FleetView) -> list[dict[str, Any]]: ...

# selfcheck/vendor.py
class DeclarationError(ValueError): ...

@dataclass(frozen=True)
class Declaration:
    path: str
    fmt: str                 # "A" | "B" | "C" | "D"
    owner: str
    ref: str
    members: tuple[str, ...]  # repo-relative, in file order

@dataclass
class VendorResult:
    members: dict[str, list[Declaration]]
    protected: set[str]       # named paths of broken declarations + every candidate
    findings: list[Finding]
    broken: bool              # any selfcheck/vendor-pin-* finding

def is_candidate(rel: str, text: str, *, is_node: bool) -> bool: ...
def parse_declaration(rel: str, text: str) -> Declaration: ...
def vendor_roles(repo: str, corpus: Sequence[str], texts: Mapping[str, str],
                 role: Callable[[str], Role], node_paths: frozenset[str]) -> VendorResult: ...

# selfcheck/graph/classify.py — changes
@dataclass(frozen=True)
class NodeFacts:
    ...  # S1 fields unchanged, then:
    vendored: bool = False
    decl_cap: bool = False
def fleet_only(g: Graph) -> list[str]: ...
def graph_payload(g: Graph, vendored: Mapping[str, list[Declaration]] | None = None
                  ) -> dict[str, dict[str, object]]: ...
def classify(g, *, repo, surface, ages, now,
             protected: frozenset[str] = frozenset(),   # paths
             decl_cap: bool = False,
             vendored: Mapping[str, list[Declaration]] | None = None) -> list[Finding]: ...
# graph_payload: every node also carries "fleet_only": bool and
# "vendored": [{"owner","ref","declaration"}] (empty list when none)
# classify evidence: at most 5 {"kind":"mentioned-in"} + {"kind":"mentioned-in-total","detail":"N"} when N > 5
# canary nodes (role canary) are excluded from graph_payload, fleet_only and findings

# selfcheck/probes/base.py — RepoTarget gains
    fleet_view: FleetView | None = None     # TYPE_CHECKING import only

# selfcheck/run.py
#   --fleet (store_true)
#   acc.keys[f"fleet@{repo}"] = "ok"  when --fleet and usage-graph ok (NOT partial)
#   (so delta._instrument_status resolves probe:<repo>#fleet unchanged)
#   key_surface for usage-graph: {"fleet", "sched_dir_given", "fleet_repos": sorted names}
#   run.surface: "fleet_repos" and "manifest_sha1" only with --fleet;
#   surface["fleet"] = worst over scope repos ("partial" < "complete"; "absent" w/o flag)

# selfcheck/graph/probe.py
#   USAGE_GRAPH.logic_version = 2
#   class FleetCanaryMissed(Exception) — message starts with "fleet-canary:";
#   raised → usage-graph failed (reason "analyzer-error: FleetCanaryMissed('fleet-canary: …')",
#   the prefix base._internal gives to an analyzer exception; tests check only "fleet-canary")
```

`report.md` formats (checked by tests):
- `fleet-only: N` with `--fleet`; `fleet-only: — (without --fleet)` without it;
- completeness phrase contains `complete relative to the manifest`,
  `not covered: root umbrella, \`~/.claude\`` and one of:
  - `relative to local refs no older than <date>`;
  - `refs age unknown for: <repo, …>` in `fleet_repos` order;
- "vendor copies" table: rows `| <path> | <owner> | <ref> | <declaration> |`,
  one row per (member, declaration) pair.

S2 findings (rule → severity, category, anchor, text_key):
- `selfcheck/fleet-partial` → medium, `selfcheck`, `probe:<scope>#fleet`,
  `<repo>:<cause>` or `fleet:count`;
- `selfcheck/vendor-pin-unparsed` → high, `selfcheck`, `file:<declaration>`,
  `None`;
- `selfcheck/vendor-pin-dangling` → medium, `selfcheck`, `file:<declaration>`,
  member path.

---

### Task 0: fleet fixtures and red phase

**Files:**
- Modify: `tests/selfcheck/helpers.py` — append the block below at the end;
- Create: `tests/selfcheck/test_fleet_fixtures.py`.

- [ ] **Step 1: add fixtures** to `tests/selfcheck/helpers.py`:

```python
# ---- S2 fleet fixtures (plan S2, Task 0) ----------------------------------------


def synced(repo: Path, branch: str = "main") -> Path:
    """Put ``repo`` on ``branch`` with ``origin/HEAD`` → it, no network (§9.6)."""
    git(repo, "branch", "-M", branch)
    git(repo, "update-ref", f"refs/remotes/origin/{branch}", "HEAD")
    git(
        repo,
        "symbolic-ref",
        "refs/remotes/origin/HEAD",
        f"refs/remotes/origin/{branch}",
    )
    return repo


def commit_bytes(repo: Path, files: dict[str, bytes], *, date: str = "") -> None:
    """Commit raw bytes (binary, UTF-16) — ``commit`` only writes text."""
    for rel, data in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    git(repo, "add", "--", *files, date=date or ago(90))
    git(repo, "commit", "-q", "-m", "bytes", date=date or ago(90))


SCOPE_S2 = {
    ".gitignore": "out/\n",
    "pyproject.toml": '[project]\nname = "d"\nversion = "0"\n[tool.ruff]\n',
    "Makefile": 'help:\n\t@echo "make go"\ngo: ; @python3 ./live.py\n',
    "live.py": 'if __name__ == "__main__":\n    pass\n',
    "orphan.py": 'if __name__ == "__main__":\n    pass\n',
    "check.py": 'if __name__ == "__main__":\n    pass\n',
    "attest.sh": "#!/bin/sh\necho attest\n",
    "scripts/review/PIN": (
        "# SOURCE: steward @ 5bfd829 (master, 2026-09-21; tail of the header\n"
        "# continues here)\n"
        + "a" * 64
        + "  scripts/review/local.sh\n"
        + "a" * 64
        + "  scripts/review/prose-paths.env\n"
    ),
    "scripts/review/local.sh": "#!/bin/sh\necho kit\n",
    "scripts/review/prose-paths.env": (
        "# VENDORED: devtools @ 8cd6456 — contracts/review-scope/v1/prose-paths.env\n"
        "docs/**\n"
    ),
}
NEIGHBOURS_S2 = {
    "nb": {
        ".github/workflows/c.yml": (
            "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n"
            "      - run: python3 ws/devtools/check.py\n"
        ),
    },
    "docs-nb": {"TODO.md": "- [ ] run `../devtools/attest.sh maestro 1`\n"},
}


def fleet_ws(
    tmp: Path,
    scope_files: dict[str, str] | None = None,
    neighbours: dict[str, dict[str, str]] | None = None,
) -> Path:
    """S2: workspace = synced scope ``devtools`` + synced neighbours + a synced
    umbrella repo holding the manifest ``umbrella/m.toml`` (§9.2)."""
    scope = {**SCOPE_S2, **(scope_files or {})}
    nbs = NEIGHBOURS_S2 if neighbours is None else neighbours
    synced(make_repo(tmp / "devtools", scope))
    for name, files in nbs.items():
        synced(make_repo(tmp / name, files))
    entries = "".join(f'[tools.{n}]\ngit_dir = "{n}"\n' for n in ["devtools", *nbs])
    synced(make_repo(tmp / "umbrella", {"m.toml": entries}))
    return tmp
```

- [ ] **Step 2: fixture test:**

```python
"""S2 Task 0 — the fleet fixtures themselves (red phase: green before any code)."""

from __future__ import annotations

from pathlib import Path

from tests.selfcheck.helpers import commit_bytes, fleet_ws, git, make_repo, synced


def test_synced_has_origin_head_without_network(tmp_path: Path) -> None:
    repo = synced(make_repo(tmp_path / "r", {"a.md": "x\n"}))
    assert git(repo, "symbolic-ref", "refs/remotes/origin/HEAD").strip() == (
        "refs/remotes/origin/main"
    )
    assert git(repo, "rev-parse", "HEAD") == git(repo, "rev-parse", "origin/main")
    assert git(repo, "status", "--porcelain") == ""
    assert git(repo, "remote") == ""  # no remote configured: nothing to fetch


def test_commit_bytes_keeps_bytes(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "r", {"a.md": "x\n"})
    commit_bytes(repo, {"b.bin": b"\x00\xff"})
    assert (repo / "b.bin").read_bytes() == b"\x00\xff"
    assert "b.bin" in git(repo, "ls-files")


def test_fleet_ws_layout(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path)
    for name in ("devtools", "nb", "docs-nb", "umbrella"):
        assert (ws / name / ".git").is_dir()
        assert git(ws / name, "status", "--porcelain") == ""
    manifest = (ws / "umbrella" / "m.toml").read_text()
    assert manifest.count("git_dir") == 3
    assert (ws / "devtools" / "scripts" / "review" / "PIN").is_file()
```

- [ ] **Step 3:** `uv run --frozen pytest tests/selfcheck/test_fleet_fixtures.py -q`.
  Expected: 3 passed.
- [ ] **Step 4:** place the test files for Tasks 1–6 from this plan and
  run `uv run --frozen pytest tests/selfcheck -q -k "fleet or vendor"`.
  Expected: collection errors only `ModuleNotFoundError` on `selfcheck.fleet`
  (4 files) and `selfcheck.vendor` (2 files). Files for Tasks 1–6
  must **not** be committed in Task 0: each task commits its own test.
- [ ] **Step 5:** commit `test(selfcheck): S2 fleet fixtures`.

### Task 1: reading a fleet repo

**Files:**
- Create: `selfcheck/fleet/__init__.py` (empty), `selfcheck/fleet/reader.py`;
- Test: `tests/selfcheck/test_fleet_reader.py`.

**Interfaces:** Produces `RepoState`, `FleetRepo`, `stale_reasons`,
`read_repo` (see "Interfaces").

- [ ] **Step 1: test:**

```python
"""S2 Task 1 — reading one fleet repo: texts, binaries, problems, state (§9.2, §9.6)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from selfcheck.fleet.reader import read_repo, stale_reasons

from tests.selfcheck.helpers import ago, commit, commit_bytes, git, make_repo, synced


def causes(repo) -> set[str]:
    return {cause for cause, _ in repo.problems}


def test_texts_binary_utf16_utf32_and_clean_state(tmp_path: Path) -> None:
    repo = synced(
        make_repo(tmp_path / "nb", {"a.md": "run x.sh\n", "with-space/u.md": "y\n"})
    )
    commit_bytes(
        repo,
        {
            "bin.dat": b"\x00\x01\x02",
            "u16.txt": "call x.sh\n".encode("utf-16"),
            "u32.txt": "call y.sh\n".encode("utf-32"),  # BOM starts like UTF-16LE
            "latin.txt": "caf\xe9 x.sh\n".encode("latin-1"),
        },
    )
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    got = read_repo(repo, "nb")
    assert got.name == "nb" and got.problems == []
    assert set(got.texts) == {
        "a.md", "with-space/u.md", "u16.txt", "u32.txt", "latin.txt",
    }  # fmt: skip
    assert "call x.sh" in got.texts["u16.txt"]
    assert "call y.sh" in got.texts["u32.txt"]
    assert "x.sh" in got.texts["latin.txt"]
    assert got.binary == 1
    st = got.state
    assert st is not None and st.stale == ()
    assert (st.branch, st.default, st.behind, st.ahead) == ("main", "main", 0, 0)
    assert st.dirty is False and len(st.head or "") == 40


def test_missing_and_broken_git(tmp_path: Path) -> None:
    assert causes(read_repo(tmp_path / "nope", "nope")) == {"missing"}
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / ".git").write_text("gitdir: /does/not/exist\n")
    assert causes(read_repo(broken, "broken")) == {"ls-files"}


def test_empty_when_nothing_textual(tmp_path: Path) -> None:
    repo = tmp_path / "e"
    repo.mkdir()
    git(tmp_path, "init", "-q", str(repo))
    commit_bytes(repo, {"only.bin": b"\x00"})
    synced(repo)
    assert "empty" in causes(read_repo(repo, "e"))


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads mode-000 files")
def test_unreadable_symlink_out_and_submodule(tmp_path: Path) -> None:
    repo = synced(make_repo(tmp_path / "nb", {"a.md": "x\n", "secret.md": "y\n"}))
    (repo / "inside.md").symlink_to(repo / "a.md")
    # the same target spelled through /var (macOS: /var → /private/var)
    spelled = str(repo / "a.md").replace("/private/var/", "/var/", 1)
    (repo / "inside2.md").symlink_to(spelled)
    (repo / "outside.md").symlink_to("/etc/hosts")
    git(repo, "add", "inside.md", "inside2.md", "outside.md")
    sha = git(repo, "rev-parse", "HEAD").strip()
    git(repo, "update-index", "--add", "--cacheinfo", f"160000,{sha},sub")
    (repo / "sub").mkdir()  # an uninitialised submodule: clean, not dirty
    git(repo, "commit", "-q", "-m", "links", date=ago(90))
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    (repo / "secret.md").chmod(0)  # git also sees a mode change → dirty
    try:
        got = read_repo(repo, "nb")
    finally:
        (repo / "secret.md").chmod(0o644)
    assert dict(got.problems) == {
        "unreadable": "secret.md",
        "symlink-out": "outside.md",
        "submodule": "sub",
        "stale": "dirty",
    }
    assert not {"inside.md", "inside2.md"} & set(got.texts)  # never read (§9.2)


def _stale(repo: Path) -> tuple[str, ...]:
    return stale_reasons(repo).stale


def test_stale_forms(tmp_path: Path) -> None:
    no_origin = make_repo(tmp_path / "a", {"a.md": "x\n"})
    assert _stale(no_origin) == ("no-origin-head",)

    ahead = synced(make_repo(tmp_path / "b", {"a.md": "x\n"}))
    commit(ahead, {"b.md": "y\n"}, date=ago(1))
    assert _stale(ahead) == ("ahead",)

    behind = synced(make_repo(tmp_path / "c", {"a.md": "x\n"}))
    commit(behind, {"b.md": "y\n"}, date=ago(1))
    git(behind, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(behind, "reset", "-q", "--hard", "HEAD~1")
    assert _stale(behind) == ("behind",)

    feature = synced(make_repo(tmp_path / "d", {"a.md": "x\n"}))
    git(feature, "switch", "-q", "-c", "feat")
    assert _stale(feature) == ("not-default-branch",)

    detached = synced(make_repo(tmp_path / "e", {"a.md": "x\n"}))
    git(detached, "checkout", "-q", "--detach")
    assert _stale(detached) == ("detached",)

    dirty = synced(make_repo(tmp_path / "f", {"a.md": "x\n"}))
    (dirty / "untracked.md").write_text("new\n")
    assert _stale(dirty) == ("dirty",)
    assert stale_reasons(dirty).dirty is True


def test_stat_only_change_is_not_dirty(tmp_path: Path) -> None:
    """`git status --porcelain` semantics, not `diff-index` (review r1 M2)."""
    repo = synced(make_repo(tmp_path / "t", {"a.md": "x\n"}))
    index = (repo / ".git" / "index").read_bytes()
    os.utime(repo / "a.md", (1_900_000_000, 1_900_000_000))
    assert _stale(repo) == ()
    assert (repo / ".git" / "index").read_bytes() == index  # nothing written


def test_stale_is_a_problem_and_fetched_at(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "a", {"a.md": "x\n"})
    got = read_repo(repo, "a")
    assert ("stale", "no-origin-head") in got.problems
    assert got.state is not None and got.state.fetched_at is None
    synced(repo)
    fetch_head = git(repo, "rev-parse", "--git-path", "FETCH_HEAD").strip()
    (repo / fetch_head).write_text("")
    state = read_repo(repo, "a").state
    assert state is not None and state.fetched_at is not None


def test_inherited_git_environment_is_ignored(tmp_path: Path, monkeypatch) -> None:
    other = synced(make_repo(tmp_path / "other", {"decoy.md": "decoy\n"}))
    nb = synced(make_repo(tmp_path / "nb", {"real.md": "real\n"}))
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(other))
    monkeypatch.setenv("GIT_INDEX_FILE", str(other / ".git" / "index"))
    assert set(read_repo(nb, "nb").texts) == {"real.md"}
```

- [ ] **Step 2:** `uv run --frozen pytest tests/selfcheck/test_fleet_reader.py -q`.
  Expected: collection fails with `ModuleNotFoundError: selfcheck.fleet`.
- [ ] **Step 3:** implement following the sketch.
- [ ] **Step 4:** same run. Expected: 8 passed (from root —
  `test_unreadable…` skipped).
- [ ] **Step 5:** commit `feat(selfcheck): fleet repo reader (S2 §9.2, §9.6)`.

**Sketch.**
- All git calls go through one function `_git(path, *args)`:
  - `env` = `os.environ` without `GIT_*` keys, plus `GIT_OPTIONAL_LOCKS=0`;
  - `check=False`;
  - `capture_output`.
- Path does not exist or no `.git` → `problems=[("missing", "")]`,
  `state=None`.
- Enumeration — `ls-files -z --stage` (write mode) plus
  `ls-files -z --others --exclude-standard`. Non-zero exit from either →
  `("ls-files", stderr[:200])`, do not read further.
- Mode `160000` → `("submodule", rel)`.
- Symlink (`os.path.islink`): `os.path.realpath(target)` not inside
  `os.path.realpath(path)` → `("symlink-out", rel)`; inside — skip.
- File is read as `read_bytes()`, `OSError` → `("unreadable", rel)`.
- Decoding. BOM checked in this order: UTF-32 first
  (`\xff\xfe\x00\x00`, `\x00\x00\xfe\xff`) — its prefix matches UTF-16LE;
  then UTF-16 (`\xff\xfe`, `\xfe\xff`); then UTF-8-BOM.
  File without BOM with NUL in the first 8192 bytes → `binary += 1`. Rest —
  `decode("utf-8", errors="replace")`.
- No textual files at all → `("empty", "")`.
- `stale_reasons(path) -> RepoState`:
  - `head = rev-parse HEAD`;
  - `branch = symbolic-ref -q --short HEAD` (empty → detached);
  - `default = symbolic-ref -q refs/remotes/origin/HEAD` → branch name;
  - `rev-list --left-right --count HEAD...origin/<default>` → ahead/behind;
  - `dirty = bool(status --porcelain -z)`;
  - `fetched_at` — mtime of `rev-parse --git-path FETCH_HEAD` file
    (relative path — from `path`).

  Reasons in `STALE` order:
  - `no-origin-head`, if no default;
  - otherwise `detached` or `not-default-branch`;
  - `behind` / `ahead` for non-zero counters;
  - `dirty`.
- `read_repo` calls `stale_reasons` through the module's global name and
  adds `("stale", r)` for each reason in `state.stale`.

### Task 2: precise and textual channels

**Files:**
- Modify:
  - `selfcheck/graph/commands.py` — `Scan.external`, population in
    `_command_position`;
  - `selfcheck/graph/model.py` — `Graph.external`;
  - `selfcheck/graph/build.py` — `_record` transfers `scan.external`,
    `build_graph(texts=…)`;
  - `selfcheck/graph/resolver.py` — `_apply` transfers `scan.external`;
- Create: `selfcheck/fleet/match.py`;
- Test: `tests/selfcheck/test_fleet_match.py`.

**Interfaces:**
- Consumes: `read_repo`, `FleetRepo` (Task 1).
- Produces: `match_external`, `fleet_edges`, `node_keys`, `find_mentions`,
  `apply_fleet`.

This task's test imports `CANARY_NODE`, `CANARY_REPO`, `build_canary` and
`canary_misses` from `selfcheck/fleet/assemble.py`. Task 2 creates this
module with these four names (sketch — in Task 5), and Task 5 extends it.

- [ ] **Step 1: test:**

```python
"""S2 Task 2 — precise channel (§9.3) and text channel keys (§9.4)."""

from __future__ import annotations

from pathlib import Path

import pytest
from selfcheck.fleet.assemble import (
    CANARY_NODE,
    CANARY_REPO,
    build_canary,
    canary_misses,
)
from selfcheck.fleet.match import (
    apply_fleet,
    find_mentions,
    fleet_edges,
    match_external,
    node_keys,
)
from selfcheck.fleet.reader import read_repo

from selfcheck.graph.build import build_graph
from selfcheck.graph.model import EdgeKind
from selfcheck.roles import role_of
from tests.selfcheck.helpers import make_repo, synced, write

FILES = frozenset({"x.py", "sub/y.sh", "maestro/x.py"})


@pytest.mark.parametrize(
    ("target", "scope", "expected"),
    [
        ("../devtools/x.py", "devtools", ["x.py"]),
        ("ws/devtools/x.py", "devtools", ["x.py"]),
        ("/abs/p/devtools/sub/y.sh", "devtools", ["sub/y.sh"]),
        ("../DevTools/x.py", "devtools", ["x.py"]),  # case-insensitive segment
        ("../maestro/maestro/x.py", "maestro", ["maestro/x.py", "x.py"]),  # each
        ("chrome/devtools/x.py", "devtools", ["x.py"]),  # accepted compromise
        ("x.py", "devtools", []),  # no segment
        ("../devtools/nope.py", "devtools", []),
        ("../devtoolsx/x.py", "devtools", []),  # whole segment only
    ],
)
def test_match_external(target: str, scope: str, expected: list[str]) -> None:
    assert match_external(target, scope, FILES) == expected


def test_fleet_edges_from_neighbour_sources(tmp_path: Path) -> None:
    nb = synced(
        make_repo(
            tmp_path / "nb",
            {
                ".github/workflows/c.yml": (
                    "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n"
                    "      - run: python3 ws/devtools/check.py\n"
                    "      - working-directory: ../devtools\n"
                    "        run: ./wd.sh\n"
                    '      - run: bash "$WS/devtools/var.sh"\n'
                ),
                "Makefile": "t:\n\tsh ../devtools/tool.sh\n",
                "notes.md": "see ../devtools/prose.sh\n",
            },
        )
    )
    scope = frozenset({"check.py", "wd.sh", "tool.sh", "var.sh", "prose.sh"})
    edges = fleet_edges(read_repo(nb, "nb"), "devtools", scope)
    assert {path for path, _ in edges} == {"check.py", "wd.sh", "tool.sh"}
    where = {path: w for path, w in edges}
    assert where["check.py"].path == "nb:.github/workflows/c.yml"
    assert where["tool.sh"].path == "nb:Makefile" and where["tool.sh"].line == 2


def test_node_keys() -> None:
    assert node_keys("governance/console.py") == (
        "console.py",
        "governance/console.py",
        "governance.console",
    )
    assert node_keys("attest-vendor.sh") == ("attest-vendor.sh",)
    assert node_keys("src/pkg/__init__.py") == (
        "__init__.py",
        "src/pkg/__init__.py",
        "pkg",
    )


@pytest.mark.parametrize(
    ("text", "hit"),
    [
        ("xx.sh", False),
        ("attest-x.sh", False),  # '-' on the left glues
        ("x.shell", False),
        ("run ../devtools/x.sh.", True),  # sentence dot on the right
        ("RUN X.SH", True),  # case-insensitive
        ("`x.sh`", True),
        ("x.sh-helper", True),  # '-' on the right is a boundary
    ],
)
def test_mention_boundaries(text: str, hit: bool) -> None:
    found = find_mentions({"file:x.sh": ("x.sh",)}, {"a.md": text}, "nb")
    assert (found == {"file:x.sh": ["nb:a.md"]}) is hit


def test_module_key_boundaries() -> None:
    keys = {"file:g/c.py": node_keys("g/c.py")}
    texts = {
        "t1.py": 'mock.patch("g.c.main")',
        "t2.py": "import a.g.c",
        "t3.py": "g.cx",
    }
    assert find_mentions(keys, texts, "nb") == {"file:g/c.py": ["nb:t1.py", "nb:t2.py"]}


def test_overlapping_keys_are_all_found() -> None:
    """One pass must not drop a key hidden inside a longer one (review r1 M1)."""
    keys = {
        "file:a/run.sh": node_keys("a/run.sh"),
        "file:b/run.sh": node_keys("b/run.sh"),
    }
    found = find_mentions(keys, {"ci.yml": "sh ../devtools/a/run.sh"}, "nb")
    assert found == {"file:a/run.sh": ["nb:ci.yml"], "file:b/run.sh": ["nb:ci.yml"]}
    keys = {
        "file:g/c.py": node_keys("g/c.py"),
        "file:g/c/main.py": node_keys("g/c/main.py"),
    }
    found = find_mentions(keys, {"j": "python -m g.c.main"}, "nb")
    assert found == {"file:g/c.py": ["nb:j"], "file:g/c/main.py": ["nb:j"]}


def test_apply_fleet_wires_edges_and_mentions(tmp_path: Path) -> None:
    scope = tmp_path / "devtools"
    write(scope, {"check.py": "x = 1\n", "attest.sh": "#!/bin/sh\n"})
    g = build_graph(
        ["check.py", "attest.sh"], scope, role_of, repo_name="devtools", sched_dir=None
    )
    nb = synced(
        make_repo(
            tmp_path / "nb",
            {
                "Makefile": "t:\n\tpython3 ../devtools/check.py\n",
                "TODO.md": "attest.sh\n",
            },
        )
    )
    apply_fleet(g, [read_repo(nb, "nb")], "devtools")
    (edge,) = g.incoming("file:check.py")
    assert (edge.kind, edge.where.path) == (EdgeKind.FLEET, "nb:Makefile")
    assert g.mentions["file:attest.sh"] == ["nb:TODO.md"]


def _canary_graph(tmp_path: Path):
    root = tmp_path / "scope"
    write(root, {CANARY_NODE: "x = 1\n"})
    return build_graph(
        [CANARY_NODE], root, role_of, repo_name="devtools", sched_dir=None
    )


def test_canary_passes_through_apply_fleet(tmp_path: Path) -> None:
    g = _canary_graph(tmp_path)
    canary = read_repo(build_canary(tmp_path / "c", "devtools"), CANARY_REPO)
    apply_fleet(g, [canary], "devtools")
    assert canary_misses(g) == []


def test_canary_counts_only_its_own_files(tmp_path: Path) -> None:
    """A real repo mentioning fleet_canary.py, and the bare name inside the
    canary workflow, do not satisfy the text form (§9.5)."""
    nb = synced(make_repo(tmp_path / "nb", {"n.md": "fleet_canary.py\n"}))
    only_precise = build_canary(tmp_path / "c", "devtools", forms=("precise",))
    g = _canary_graph(tmp_path)
    apply_fleet(
        g, [read_repo(nb, "nb"), read_repo(only_precise, CANARY_REPO)], "devtools"
    )
    assert canary_misses(g) == ["text"]
    g = _canary_graph(tmp_path / "2")
    only_text = build_canary(tmp_path / "t", "devtools", forms=("text",))
    apply_fleet(g, [read_repo(only_text, CANARY_REPO)], "devtools")
    assert canary_misses(g) == ["precise"]


def test_keys_outside_the_token_class_are_found() -> None:
    """Non-ASCII and spaces in a node name: a separate search, same boundaries."""
    keys = {
        "file:launch.sh": node_keys("launch.sh"),
        "file:a b.sh": node_keys("a b.sh"),
    }
    texts = {
        "a.md": "run ./launch.sh now",
        "b.md": 'run "a b.sh"',
        "c.md": "xlaunch.sh",
    }
    assert find_mentions(keys, texts, "nb") == {
        "file:a b.sh": ["nb:b.md"],
        "file:launch.sh": ["nb:a.md"],
    }
```

- [ ] **Step 2:** run. Expected: `ModuleNotFoundError` on
  `selfcheck.fleet.assemble` (imported first) or
  `selfcheck.fleet.match`.
- [ ] **Step 3:** implement. Then `uv run --frozen pytest tests/selfcheck -q`
  — the S1 suite must remain green: `external` is only added.
- [ ] **Step 4:** Expected: test_fleet_match — all passed; S1 without regressions.
- [ ] **Step 5:** commit `feat(selfcheck): fleet precise and text channels (S2 §9.3–9.4)`.

**Sketch.**
- **`_command_position`.** In the "not CLI, not resolved" branch: if
  `st.base_known` and the token contains no `$`, then `scan.external.append(clean` for
  an absolute path, otherwise `posixpath.normpath(posixpath.join(st.base, clean)))`.
  Do not touch existing `missing` and `unresolved` branches.
- **`match_external`.** Normalize the path, split into segments. For
  **every** `i` where `seg[i].lower() == scope_name.lower()`, the remainder
  `"/".join(seg[i+1:])` from `scope_files` → into result. Result is
  sorted and unique.
- **`fleet_edges`.**
  - `build_graph(list(repo.texts), repo.path, role_of, repo_name=repo.name,
    sched_dir=None, texts=repo.texts)`;
  - for each `(target, kind, where)` from `g.external` with `kind not in
    NON_EXEC` → `match_external` → `(path, Location(f"{repo.name}:{where.path}",
    where.line))`.
- **`node_keys`.** `(basename, path, module_name(path))` without `None` and without
  duplicates, order preserved.
- **`find_mentions`.** One pass per file:
  - dict `key.lower() → anchors`, `maxlen` — the longest key;
  - for each token `re.finditer(r"[A-Za-z0-9_./-]+", text)` iterate all
    substrings `token[a:b]`, where `a` — start of token or position after `.`/`/`,
    `b` — end of token or position before `.`, `/` or `-`, and `b - a <=
    maxlen`;
  - those found in the dict yield a mention.

  This is exactly the boundary from §9.4: not `[A-Za-z0-9_-]` on the left, not `[A-Za-z0-9_]` on the right.
  Keys with characters outside the token class (non-ASCII, space: `unicode.py`,
  `with space.sh`) are searched separately with `re.search` with the same boundaries and
  `re.IGNORECASE`. There are very few such keys, and losing them is not acceptable: a lost
  P5 yields a false `confirmed`.
  Overlapping keys are all found. Complexity — O(text length ×
  possible cut positions).
- **`apply_fleet`.** Keys are built once from the file nodes of `g`, then for
  each repo:
  - `fleet_edges(repo, scope_name, files)` → `g.add(path, EdgeKind.FLEET,
    where)`;
  - `find_mentions(keys, repo.texts, repo.name)` → `g.mention(anchor, src)`.

### Task 3: vendor declarations

**Files:**
- Create: `selfcheck/vendor.py`;
- Test: `tests/selfcheck/test_vendor.py`.

**Interfaces:** Produces `DeclarationError`, `Declaration`, `VendorResult`,
`is_candidate`, `parse_declaration`, `vendor_roles`.

- [ ] **Step 1: test:**

```python
"""S2 Task 3 — vendored-in role from declarations, fail-closed (§9.7)."""

from __future__ import annotations

import pytest
from selfcheck.vendor import (
    DeclarationError,
    is_candidate,
    parse_declaration,
    vendor_roles,
)

from selfcheck.roles import role_of

H = "a" * 64
FORMAT_A = (
    "# SOURCE: steward @ 5bfd829 (master, 2026-09-21; the header tail\n"
    "# continues on the next comment line)\n"
    "# re-vendor: copy files from steward\n"
    f"{H}  scripts/review/local.sh\n"
    f"{H}  .github/codex/review-schema.json\n"
)
FORMAT_B = (
    f"{H}  approval-policy.yaml  steward@6a70d15ba586b8c17b41d33705477a42cf8ebfa5\n"
)
FORMAT_C = (
    "upstream: git@github.com:andrei-shtanakov/discovery-toolkit.git\n"
    "commit: ee93092fdfe6195c28c7392d85b41c6b94b9fe0a\n\n"
    f"DISCOVERY-BRIEF-CONTRACT.md {H}\n"
    f"gate_check.py {H}\n"
)
FORMAT_D = (
    "# VENDORED: devtools @ 8cd6456 — contracts/review-scope/v1/prose-paths.env\n"
    "# SSOT there; pinned copy here.\n"
    "a/**\n"
)


@pytest.mark.parametrize(
    ("rel", "text", "fmt", "owner", "ref", "members"),
    [
        (
            "scripts/review/PIN",
            FORMAT_A,
            "A",
            "steward",
            "5bfd829",
            ("scripts/review/local.sh", ".github/codex/review-schema.json"),
        ),
        (
            "contracts/p/v1/PIN",
            FORMAT_B,
            "B",
            "steward",
            "6a70d15ba586b8c17b41d33705477a42cf8ebfa5",
            ("contracts/p/v1/approval-policy.yaml",),
        ),
        (
            "governance/dc/PINNED.txt",
            FORMAT_C,
            "C",
            "discovery-toolkit",
            "ee93092fdfe6195c28c7392d85b41c6b94b9fe0a",
            (
                "governance/dc/DISCOVERY-BRIEF-CONTRACT.md",
                "governance/dc/gate_check.py",
            ),
        ),
        (
            "scripts/review/prose-paths.env",
            FORMAT_D,
            "D",
            "devtools",
            "8cd6456",
            ("scripts/review/prose-paths.env",),
        ),
    ],
)
def test_four_formats(rel, text, fmt, owner, ref, members) -> None:
    decl = parse_declaration(rel, text)
    assert (decl.path, decl.fmt, decl.owner, decl.ref, decl.members) == (
        rel,
        fmt,
        owner,
        ref,
        members,
    )


@pytest.mark.parametrize(
    ("rel", "text", "is_node", "expected"),
    [
        ("scripts/review/PIN", FORMAT_A, False, True),
        ("x/PINNED.txt", FORMAT_C, False, True),
        ("x/vendor.lock", "whatever\n", False, True),
        ("tools/vendor_manifest.py", "import os\n", True, False),  # code by name
        ("a.yml", "upstream: x\nname: y\n", False, False),  # no commit:
        ("a.yml", "upstream: x\ncommit: main\n", False, True),  # grammar decides
        ("a.py", "# SOURCE: https://example.com/snippet\n", True, False),  # no @
        ("a.sh", "#!/bin/sh\n# SOURCE: steward @ v1.2\n", True, True),
        ("a.sh", "#!/bin/sh\n# VENDORED: owner@abc\n", True, True),
        ("a.sh", "l1\nl2\nl3\nl4\nl5\n# VENDORED: x @ abcdef1 — p\n", True, False),
    ],
)
def test_candidates(rel, text, is_node, expected) -> None:
    assert is_candidate(rel, text, is_node=is_node) is expected


@pytest.mark.parametrize(
    ("rel", "text"),
    [
        ("a.sh", "# VENDORED: x @ v1.2 — p\n"),  # tag instead of sha
        ("x/PINNED.txt", "upstream: u/r.git\ncommit: main\n\np " + H + "\n"),
        ("x/PIN", FORMAT_A + FORMAT_B),  # mixed formats
        ("x/PIN", "# SOURCE: steward @ 5bfd829\n"),  # no members
        ("x/PIN", f"{H}  ../escape.sh  steward@5bfd829\n"),  # '..'
        ("x/PIN", f"# SOURCE: s @ 5bfd829\n{H}  /abs/file.sh\n"),  # absolute
        ("x/PIN", "# SOURCE: s @ 5bfd829\nnot a member line\n"),
    ],
)
def test_unparsed(rel: str, text: str) -> None:
    with pytest.raises(DeclarationError):
        parse_declaration(rel, text)


def _texts() -> dict[str, str]:
    return {
        "scripts/review/PIN": FORMAT_A + f"{H}  scripts/review/prose-paths.env\n",
        "scripts/review/local.sh": "#!/bin/sh\n",
        "scripts/review/prose-paths.env": FORMAT_D,
        "scripts/review/extra.sh": "#!/bin/sh\n",
        "tests/fixtures/PIN": "garbage\n",  # role test: never a candidate
    }


def test_vendor_roles_members_and_double_declaration() -> None:
    texts = _texts()
    res = vendor_roles("devtools", sorted(texts), texts, role_of, frozenset())
    assert set(res.members) == {
        "scripts/review/local.sh",
        "scripts/review/prose-paths.env",
    }
    owners = sorted(d.owner for d in res.members["scripts/review/prose-paths.env"])
    assert owners == ["devtools", "steward"]  # listed twice, not an error
    assert "scripts/review/extra.sh" not in res.members  # ordinary analysis
    dangling = [f for f in res.findings if f.rule == "selfcheck/vendor-pin-dangling"]
    assert [(f.anchor, f.text_key, f.severity) for f in dangling] == [
        ("file:scripts/review/PIN", ".github/codex/review-schema.json", "medium")
    ]
    assert res.broken is True  # any vendor-pin-* finding
    assert not [f for f in res.findings if f.rule == "selfcheck/vendor-pin-unparsed"]


def test_unparsed_candidate_fails_closed() -> None:
    texts = {
        "kit/PIN": (
            f"# SOURCE: s @ 5bfd829\n{H}  kit/a.sh\nbroken line kit/b.sh\n"
            "also d.sh\n"  # named relative to the declaration's directory
        ),
        "kit/a.sh": "#!/bin/sh\n",
        "kit/b.sh": "#!/bin/sh\n",
        "kit/d.sh": "#!/bin/sh\n",
        "kit/c.sh": "#!/bin/sh\n",
        "lib.sh": "#!/bin/sh\n# VENDORED: owner@abc\n",
    }
    res = vendor_roles("r", sorted(texts), texts, role_of, frozenset({"lib.sh"}))
    unparsed = sorted(
        f.anchor for f in res.findings if f.rule == "selfcheck/vendor-pin-unparsed"
    )
    assert unparsed == ["file:kit/PIN", "file:lib.sh"]
    assert all(
        f.severity == "high" and f.text_key is None
        for f in res.findings
        if f.rule == "selfcheck/vendor-pin-unparsed"
    )
    # named paths of any line + every candidate itself are protected
    assert {"kit/a.sh", "kit/b.sh", "kit/d.sh", "kit/PIN", "lib.sh"} <= res.protected
    assert "kit/c.sh" not in res.protected  # P6 covers it instead
    assert res.members == {} and res.broken is True
```

- [ ] **Step 2:** run. Expected: `ModuleNotFoundError: selfcheck.vendor`.
- [ ] **Step 3:** implement.
- [ ] **Step 4:** Expected: all passed.
- [ ] **Step 5:** commit `feat(selfcheck): vendored-in declarations, fail-closed (S2 §9.7)`.

**Sketch.**
- **Candidate.** One of two:
  - basename (`lower`) ∈ {`pin`} or starts with `pinned` / `vendor`, **and
    not** `is_node`;
  - or the first 5 lines contain:
    - `# VENDORED:` (any tail);
    - `# SOURCE:` with `@` in the line;
    - `upstream:` with any `commit:` line in the file.
- **Parsing.** `HEX = [0-9a-f]{7,40}`; member line A — `^([0-9a-f]{64})\s+(\S+)$`;
  B — `^([0-9a-f]{64})\s+(\S+)\s+([\w.-]+)@([0-9a-f]{7,40})$`; C —
  `^(\S+)\s+([0-9a-f]{64})$`. Order:
  - D: header `^# VENDORED:\s*(\S+)\s+@\s+(HEX)\b` in first 5 lines → member —
    the file itself;
  - A: exactly one header `^# SOURCE:\s*(\S+)\s+@\s+(HEX)\b`, remaining
    lines — comments, blank or members A;
  - C: `upstream:` and `commit: HEX`, rest — members C;
  - B: all non-empty non-`#` lines — members B.

  Any deviation → `DeclarationError`. Path with `..` segment or
  absolute → `DeclarationError`. Paths A — from root; B and C — from declaration directory.
- **`vendor_roles`.**
  - Candidates — only where `role(rel) is Role.SOURCE`.
  - Each candidate goes into `protected`.
  - Unparsed candidate → finding `vendor-pin-unparsed`; each `\S+` token
    of each line that matches a corpus path from root or from the declaration's
    directory → into `protected`.
  - Parsed: for each member — present in corpus → `members[m].append(decl)`,
    absent → `vendor-pin-dangling` (`text_key` = path).
  - `broken = bool(findings)`.

### Task 4: classification — D13–D16, P6, fleet-only

**Files:**
- Modify: `selfcheck/graph/classify.py`;
- Test: `tests/selfcheck/test_fleet_classify.py`.

**Interfaces:**
- Consumes: `Declaration` (Task 3).
- Produces: `NodeFacts.vendored`, `NodeFacts.decl_cap`, `fleet_only`, new
  `classify` parameters, `graph_payload` fields.

- [ ] **Step 1: test:**

```python
"""S2 Task 4 — matrix D13–D16, cap P6, class fleet-only (§2.3, §9.3, §9.7)."""

from __future__ import annotations

from pathlib import Path

import pytest
from selfcheck.vendor import Declaration

from selfcheck.graph.build import build_graph
from selfcheck.graph.classify import (
    NodeFacts,
    Surface,
    classify,
    dead_confidence,
    fleet_only,
    graph_payload,
)
from selfcheck.graph.model import EdgeKind
from selfcheck.model import Confidence, Location
from selfcheck.roles import role_of
from tests.selfcheck.helpers import NOW, USAGE_FILES, make_repo

C, L = Confidence.CONFIRMED, Confidence.LIKELY
FULL = Surface("complete", "/sched", [])


@pytest.mark.parametrize(
    ("row", "facts", "expected", "caps"),
    [
        ("D13", NodeFacts("live", False, False, True, 90, False), None, []),
        ("D14", NodeFacts("orphan", False, False, True, 90, True), L, ["P5"]),
        (
            "D15",
            NodeFacts("orphan", False, False, True, 90, False, vendored=True),
            None,
            [],
        ),
        (
            "D16",
            NodeFacts("orphan", False, False, True, 90, False, vendored=True),
            None,
            [],
        ),
        (
            "P6",
            NodeFacts("orphan", False, False, True, 90, False, decl_cap=True),
            L,
            ["P6"],
        ),
        ("D1", NodeFacts("orphan", False, False, True, 90, False), C, []),
    ],
    ids=lambda v: v if isinstance(v, str) else "",
)
def test_s2_matrix(row, facts, expected, caps) -> None:
    assert dead_confidence(facts, FULL) == (expected, caps)


def _graph(tmp_path: Path):
    files = {**USAGE_FILES, "fleet_only.py": "x = 1\n", "both.py": "x = 1\n"}
    files["Makefile"] += "b: ; @python3 ./both.py\n"
    repo = make_repo(tmp_path / "devtools", files)
    g = build_graph(sorted(files), repo, role_of, repo_name="devtools", sched_dir=None)
    g.add("fleet_only.py", EdgeKind.FLEET, Location("nb:.github/workflows/c.yml", 1))
    g.add("both.py", EdgeKind.FLEET, Location("nb:Makefile", 2))
    return g


def test_fleet_only_class_and_payload(tmp_path: Path) -> None:
    g = _graph(tmp_path)
    assert fleet_only(g) == ["file:fleet_only.py"]
    payload = graph_payload(g)
    node = payload["file:fleet_only.py"]
    assert node["class"] == "live" and node["fleet_only"] is True
    assert node["edges"] == [{"kind": "fleet", "from": "nb:.github/workflows/c.yml:1"}]
    assert payload["file:both.py"]["fleet_only"] is False
    assert payload["file:both.py"]["vendored"] == []
    decl = Declaration("k/PIN", "A", "steward", "5bfd829", ("both.py",))
    with_decl = graph_payload(g, vendored={"both.py": [decl]})
    assert with_decl["file:both.py"]["vendored"] == [
        {"owner": "steward", "ref": "5bfd829", "declaration": "k/PIN"}
    ]


def test_classify_protected_and_decl_cap(tmp_path: Path) -> None:
    g = _graph(tmp_path)
    found = classify(
        g,
        repo="devtools",
        surface=FULL,
        ages=lambda p: NOW - 90 * 86400,
        now=NOW,
        protected=frozenset({"orphan.py"}),
        decl_cap=False,
    )
    assert not [f for f in found if f.anchor == "file:orphan.py"]
    capped = classify(
        _graph(tmp_path / "2"),
        repo="devtools",
        surface=FULL,
        ages=lambda p: NOW - 90 * 86400,
        now=NOW,
        decl_cap=True,
    )
    (dead,) = [f for f in capped if f.anchor == "file:orphan.py"]
    assert dead.confidence is L
    assert {"kind": "cap", "detail": "P6"} in dead.evidence


def test_mentions_capped_at_five_with_a_count(tmp_path: Path) -> None:
    g = _graph(tmp_path)
    for i in range(7):
        g.mention("file:orphan.py", f"nb:f{i}.md")
    (dead,) = [
        f
        for f in classify(
            g, repo="devtools", surface=FULL, ages=lambda p: NOW - 90 * 86400, now=NOW
        )
        if f.anchor == "file:orphan.py"
    ]
    places = [e["detail"] for e in dead.evidence if e["kind"] == "mentioned-in"]
    assert places == [f"nb:f{i}.md" for i in range(5)]
    assert {"kind": "mentioned-in-total", "detail": "7"} in dead.evidence
```

- [ ] **Step 2:** run. Expected: after Task 3 module `selfcheck.vendor`
  exists, and collection fails on `ImportError: fleet_only`.
- [ ] **Step 3:** implement and **fix one S1 test**:
  `tests/selfcheck/test_graph_classify.py::test_report_graph_payload`
  compares `graph["file:live.py"]` with exact equality. Add
  `"fleet_only": False, "vendored": []` to the expected dict — this is a new
  payload contract field, not a weakening. All `tests/selfcheck` green:
  the D1–D12 matrix does not change, new `NodeFacts` fields have defaults.
- [ ] **Step 4:** Expected: all passed.
- [ ] **Step 5:** commit `feat(selfcheck): D13–D16, P6, fleet-only (S2 §2.3, §9.3)`.

**Sketch.**
- **`dead_confidence`.** `vendored` → `(None, [])`, same as root. `decl_cap`
  → cap `P6`, appended after `P5`.
- **`classify`.** `vendored = path in protected or path in (vendored or {})`.
- **`fleet_only(g)`.** File nodes whose set of executable incoming
  edges is non-empty and all of them are `FLEET`.
- **`graph_payload(g, vendored=None)`.** Add `fleet_only` and `vendored`
  (list of dicts from `Declaration`). Nodes with role `canary` (path under
  `.selfcheck-canary/`) are excluded from payload, `fleet_only` and `classify`.
- **Mention evidence.** First 5 places in `g.mentions` order; if there are more
  than 5 places — add `{"kind": "mentioned-in-total", "detail": str(N)}`.

### Task 5: fleet composition, completeness, canary, findings

**Files:**
- Create: `selfcheck/fleet/assemble.py`;
- Test: `tests/selfcheck/test_fleet_assemble.py`.

**Interfaces:**
- Consumes: Task 1, Task 2; `ManifestInfo`, `RepoEntry`, `load_manifest`.
- Produces: everything from `assemble` in "Interfaces".

- [ ] **Step 1: test:**

```python
"""S2 Task 5 — fleet composition, completeness, fleet-partial, canary repo (§9.2, §9.5, §9.6)."""

from __future__ import annotations

import shutil
from pathlib import Path

from selfcheck.fleet import reader
from selfcheck.fleet.assemble import (
    CANARY_REPO,
    FleetView,
    build_canary,
    fleet_findings,
    fleet_names,
    load_fleet,
    manifest_repo,
    surface_repos,
)
from selfcheck.fleet.reader import FleetRepo, RepoState

from selfcheck.manifest import load_manifest
from tests.selfcheck.helpers import commit, fleet_ws, git, make_repo, synced


def _view(ws: Path, run_dir: Path, scope: str = "devtools") -> FleetView:
    info = load_manifest(ws / "umbrella" / "m.toml", ws)
    mrepo = manifest_repo(ws / "umbrella" / "m.toml")
    names = fleet_names(info, mrepo, [scope])
    paths = {mrepo.name: mrepo.path} if mrepo else {}
    return load_fleet(ws, names, run_dir, scope_name=scope, paths=paths)


def test_composition_includes_manifest_repo(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path)
    info = load_manifest(ws / "umbrella" / "m.toml", ws)
    repo = manifest_repo(ws / "umbrella" / "m.toml")
    assert repo is not None and repo.name == "umbrella"
    assert fleet_names(info, repo, ["devtools"]) == ("nb", "docs-nb", "umbrella")
    assert fleet_names(info, None, ["devtools", "nb"]) == ("docs-nb",)


def test_root_umbrella_is_never_a_fleet_repo(tmp_path: Path) -> None:
    root = synced(
        make_repo(tmp_path / "root", {"m.toml": "", "_cowork_output/x.md": "x\n"})
    )
    assert manifest_repo(root / "m.toml") is None  # it tracks _cowork_output/


def test_complete_fleet(tmp_path: Path) -> None:
    view = _view(fleet_ws(tmp_path), tmp_path / "run")
    assert view.canary_misses == [] and view.status() == "complete"
    assert view.canary is not None and view.canary.name == CANARY_REPO
    assert (tmp_path / "run" / "fleet-canary" / "devtools" / ".git").exists()
    assert fleet_findings(view, "devtools") == []
    rows = surface_repos(view)
    assert [r["name"] for r in rows] == ["nb", "docs-nb", "umbrella"]
    assert set(rows[0]) == {
        "name", "head", "branch", "default", "behind", "ahead",
        "files", "binary", "dirty", "fetched_at",
    }  # fmt: skip
    assert all(r["files"] > 0 for r in rows)
    assert CANARY_REPO not in [r.name for r in view.repos]  # isolation


def test_canary_per_scope_repo(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path)
    _view(ws, tmp_path / "run", "devtools")
    _view(ws, tmp_path / "run", "nb")  # a second R must not collide (m5)
    assert (tmp_path / "run" / "fleet-canary" / "nb" / ".git").exists()


def test_canary_commit_ignores_the_callers_git_identity(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("GIT_AUTHOR_NAME", "intruder")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "intruder")
    root = build_canary(tmp_path / "c", "devtools")
    monkeypatch.delenv("GIT_AUTHOR_NAME")
    monkeypatch.delenv("GIT_COMMITTER_NAME")
    assert git(root, "log", "--format=%an|%cn").strip() == "selfcheck|selfcheck"


def test_broken_stale_check_is_a_canary_miss(tmp_path: Path, monkeypatch) -> None:
    clean = RepoState("0" * 40, "main", "main", 0, 0, False, None, ())
    monkeypatch.setattr(reader, "stale_reasons", lambda path: clean)
    view = _view(fleet_ws(tmp_path), tmp_path / "run")
    assert view.canary_misses == ["stale"] and view.status() == "partial"


def test_partial_causes_are_findings(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path)
    shutil.rmtree(ws / "docs-nb")
    commit(ws / "nb", {"late.md": "x\n"}, date="2026-09-25T00:00:00")  # ahead
    view = _view(ws, tmp_path / "run")
    assert view.status() == "partial"
    found = fleet_findings(view, "devtools")
    assert sorted(f.text_key for f in found) == ["docs-nb:missing", "nb:stale"]
    for f in found:
        assert (f.rule, f.owner_repo, f.anchor, f.severity, f.category) == (
            "selfcheck/fleet-partial",
            "devtools",
            "probe:devtools#fleet",
            "medium",
            "selfcheck",
        )


def test_one_finding_per_repo_and_cause(tmp_path: Path) -> None:
    repo = FleetRepo(
        "nb", tmp_path, {"a.md": "x"}, 0, [("unreadable", "a"), ("unreadable", "b")]
    )
    view = FleetView([repo], ("nb",), [], None)
    (only,) = fleet_findings(view, "devtools")
    assert only.text_key == "nb:unreadable"
    assert [loc.path for loc in only.locations] == ["nb:a", "nb:b"]


def test_count_mismatch_is_partial_with_evidence(tmp_path: Path) -> None:
    view = _view(fleet_ws(tmp_path), tmp_path / "run")
    view.repos = [r for r in view.repos if r.name != "nb"]  # composition bug
    assert view.status() == "partial"
    (count,) = fleet_findings(view, "devtools")
    assert count.text_key == "fleet:count"
    details = {e["kind"]: e["detail"] for e in count.evidence}
    assert details == {
        "expected": "docs-nb, nb, umbrella",
        "actual": "docs-nb, umbrella",
    }


def test_canary_commit_survives_gpgsign_and_hooks(tmp_path: Path, monkeypatch) -> None:
    home = tmp_path / "home"
    hooks = home / "hooks"
    hooks.mkdir(parents=True)
    (hooks / "pre-commit").write_text("#!/bin/sh\nexit 1\n")
    (hooks / "pre-commit").chmod(0o755)
    (home / ".gitconfig").write_text(
        f"[commit]\n\tgpgsign = true\n[gpg]\n\tprogram = /bin/false\n"
        f"[core]\n\thooksPath = {hooks}\n"
    )
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    root = build_canary(tmp_path / "c", "devtools")
    monkeypatch.setenv("HOME", str(tmp_path))
    assert git(root, "log", "--format=%an").strip() == "selfcheck"
```

- [ ] **Step 2:** run. Expected: `ModuleNotFoundError: selfcheck.fleet.assemble`.
- [ ] **Step 3:** implement.
- [ ] **Step 4:** Expected: all passed.
- [ ] **Step 5:** commit `feat(selfcheck): fleet composition, completeness, canary (S2 §9.5–9.6)`.

**Sketch.**
- **`manifest_repo`.** `rev-parse --show-toplevel` from the manifest directory (with
  the same cleaned environment as `reader._git`). On error, **or**
  if the root contains `_cowork_output/` (root umbrella, §9.2), — `None`.
  Otherwise `RepoEntry(basename, path, detect_languages(path))`.
- **`fleet_names`.** Unique `git_dir` values in manifest order — these are
  `info.repos` and `info.missing` in reading order. If there is not enough order metadata,
  add a `order` tuple to `ManifestInfo`: this is an implementer's ruling, in the ledger.
  Then `mrepo.name`, if not already there; minus `scope`.
- **`load_fleet`.**
  - Repo path: `paths.get(name)`, otherwise `workspace / name`.
  - Reading via `reader.read_repo` with cache.
  - `root = build_canary(run_dir / CANARY_REPO / scope_name, scope_name)`,
    `canary = reader.read_repo(root, CANARY_REPO)`.
  - `canary_misses = ["stale"]`, if `canary.state.stale !=
    ("no-origin-head",)`, otherwise `[]`.
  - `expected = tuple(names)`.

  Ruling (plan): `expected` is taken from the same `fleet_names`. Condition 2 of §9.6
  catches a repo being lost between composition and reading, while errors in composition itself
  are covered by separate tests (`missing`, manifest repo, root umbrella).
  Cost of error: an incorrectly composed but fully read fleet
  will go unnoticed by condition 2.
- **`status()`.** `complete`, only if:
  - `canary_misses` is empty;
  - `sorted(r.name for r in repos) == sorted(expected)`;
  - no repo has any `problems`.

  Channel misses for the canary are determined by the probe, not `status()` (Task 6).
- **`build_canary(root, scope, forms)`.**
  - `git init -b main`.
  - If `"precise" in forms` — file `CANARY_WORKFLOW`: job with step
    `run: python3 <scope>/.selfcheck-canary/usage-graph/fleet_canary.py`.
  - If `"text" in forms` — file `CANARY_NOTES`: a ```` ```zsh ```` block and
    line `fleet_canary.py`.
  - Always file `README.md` ("canary").
  - Commit with environment from Global Constraints.
- **`canary_misses(g)`.** Per interface: looks only at incoming `FLEET` edges
  and `g.mentions` of node `file:` + `CANARY_NODE`, filtered by source.
- **`fleet_findings`.** One finding per `(repo, cause)`:
  - `locations` — `Location(f"{repo}:{detail}", 1)` per each detail if
    details exist, otherwise `Location("workspace-manifest.toml", 1)`;
  - for count mismatch — a separate `fleet:count` finding with evidence
    `expected` / `actual` (sorted names joined with `", "`).
- **`surface_repos`.** Fields from "Interfaces"; `files = len(texts)`; order —
  order of `repos`.

### Task 6: `--fleet` in the orchestrator, report and probe; acceptance

**Files:**
- Modify:
  - `selfcheck/run.py`;
  - `selfcheck/probes/base.py` (`RepoTarget.fleet_view`);
  - `selfcheck/graph/probe.py`;
  - `selfcheck/report.py`;
  - `selfcheck/manifest.py` (if `order` is needed);
  - `selfcheck/corpus.py` (`TODO:` comment only);
  - `CLAUDE.md` (`selfcheck/` line — `--fleet`);
  - `TODO.md` (`selfcheck-s2` → `[x]`, `selfcheck-s3` unblocked);
- Test: `tests/selfcheck/test_fleet_run.py`.

**Interfaces:** Consumes everything from Tasks 1–5.

- [ ] **Step 1: test:**

```python
"""S2 Task 6 — `--fleet` end to end: report, exit codes, key, delta (§9, §4.3)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from selfcheck.fleet import match

from selfcheck.graph.probe import USAGE_GRAPH
from selfcheck.run import main
from tests.selfcheck.helpers import (
    NEIGHBOURS_S2,
    commit,
    fleet_ws,
    git,
    make_repo,
    plist_dir,
    synced,
)


def args(ws: Path, sched: Path, *extra: str, config: str = "none.toml") -> list[str]:
    return [
        "--workspace", str(ws),
        "--manifest", str(ws / "umbrella" / "m.toml"),
        "--out", str(ws / "out"),
        "--config", str(ws / config),
        "--probe", "usage-graph",
        "--sched-dir", str(sched),
        *extra,
    ]  # fmt: skip


def reports(ws: Path) -> list[dict]:
    runs = sorted(
        (ws / "out").iterdir(), key=lambda p: (p / "report.json").stat().st_mtime_ns
    )
    return [json.loads((r / "report.json").read_text()) for r in runs]


def markdown(ws: Path, doc: dict) -> str:
    return (ws / "out" / doc["run"]["run_id"] / "report.md").read_text()


def dead(doc: dict) -> dict[str, dict]:
    return {f["anchor"]: f for f in doc["findings"] if f["category"] == "dead"}


def usage(doc: dict) -> dict:
    (probe,) = [p for p in doc["probes"] if p["probe"] == "usage-graph"]
    return probe


def sched(tmp: Path) -> Path:
    return plist_dir(tmp, ["/x/devtools/live.py"])


def test_fleet_end_to_end(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path)
    assert main(args(ws, sched(tmp_path), "--fleet")) == 0
    (doc,) = reports(ws)
    surface = doc["run"]["surface"]
    assert surface["fleet"] == "complete"
    assert [r["name"] for r in surface["fleet_repos"]] == ["nb", "docs-nb", "umbrella"]
    assert len(surface["manifest_sha1"]) == 40
    assert not [p for p in surface["history"] if "fleet_canary" in p]  # isolated
    graph = doc["graph"]["devtools"]
    check = graph["file:check.py"]
    assert check["class"] == "live" and check["fleet_only"] is True
    assert check["edges"][0]["kind"] == "fleet"
    assert check["edges"][0]["from"].startswith("nb:.github/workflows/c.yml")
    assert not [a for a in graph if "fleet_canary" in a]  # canary isolated
    found = dead(doc)
    assert found["file:orphan.py"]["confidence"] == "confirmed"  # D1 via --fleet
    attest = found["file:attest.sh"]
    assert attest["confidence"] == "likely"
    assert {"kind": "cap", "detail": "P5"} in attest["evidence"]
    assert {"kind": "mentioned-in", "detail": "docs-nb:TODO.md"} in attest["evidence"]
    assert "file:scripts/review/local.sh" not in found  # vendored-in (D15)
    assert graph["file:scripts/review/local.sh"]["vendored"] == [
        {"owner": "steward", "ref": "5bfd829", "declaration": "scripts/review/PIN"}
    ]
    assert not [f for f in doc["findings"] if f["rule"].startswith("selfcheck/")]
    md = markdown(ws, doc)
    assert "complete relative to the manifest" in md
    assert "not covered: root umbrella, `~/.claude`" in md
    assert "refs age unknown for: nb, docs-nb, umbrella" in md
    assert "fleet-only: 1" in md and "check.py" in md
    vendored_rows = [
        line
        for line in md.splitlines()
        if line.startswith("| scripts/review/prose-paths.env")
    ]
    assert len(vendored_rows) == 2  # member of A and header D: two rows


def test_refs_age_phrase(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path)
    for name in ("nb", "docs-nb", "umbrella"):
        path = git(ws / name, "rev-parse", "--git-path", "FETCH_HEAD").strip()
        (ws / name / path).write_text("")
    assert main(args(ws, sched(tmp_path), "--fleet")) == 0
    (doc,) = reports(ws)
    assert "relative to local refs no older than" in markdown(ws, doc)


def test_without_fleet_nothing_else_changes(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path)
    assert main(args(ws, sched(tmp_path))) == 0
    (doc,) = reports(ws)
    assert doc["run"]["surface"]["fleet"] == "absent"
    assert "fleet_repos" not in doc["run"]["surface"]
    assert dead(doc)["file:orphan.py"]["confidence"] == "likely"  # P1
    assert "fleet-only: — (without --fleet)" in markdown(ws, doc)  # no meaningless 0


def test_usage_graph_logic_version_bumped() -> None:
    """S2 changes usage-graph even without --fleet (vendored-in, P6, partial):
    the comparability key must change against S1 baselines (§4.3, review r1 M4)."""
    assert USAGE_GRAPH.logic_version == 2


def test_broken_declaration_without_fleet_is_exit_2(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path, scope_files={"scripts/review/PIN": "garbage\n"})
    assert main(args(ws, sched(tmp_path))) == 2
    (doc,) = reports(ws)
    assert usage(doc)["status"] == "partial"
    assert "selfcheck/vendor-pin-unparsed" in {f["rule"] for f in doc["findings"]}


def test_broken_declaration_is_partial_exit_2_and_p6(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path, scope_files={"scripts/review/PIN": "garbage\n"})
    assert main(args(ws, sched(tmp_path), "--fleet")) == 2
    (doc,) = reports(ws)
    assert usage(doc)["status"] == "partial"
    orphan = dead(doc)["file:orphan.py"]
    assert orphan["confidence"] == "likely"
    assert {"kind": "cap", "detail": "P6"} in orphan["evidence"]


@pytest.mark.parametrize("channel", ["match_external", "find_mentions"])
def test_broken_channel_fails_the_probe(tmp_path: Path, monkeypatch, channel) -> None:
    ws = fleet_ws(tmp_path)
    fake = (lambda *a, **k: []) if channel == "match_external" else (lambda *a, **k: {})
    monkeypatch.setattr(match, channel, fake)
    assert main(args(ws, sched(tmp_path), "--fleet")) == 2
    (doc,) = reports(ws)
    assert usage(doc)["status"] == "failed"
    assert "fleet-canary" in usage(doc)["reason"]
    assert "selfcheck/probe-failed" in {f["rule"] for f in doc["findings"]}
    assert doc["run"]["surface"]["fleet"] == "partial"
    assert not [f for f in dead(doc).values() if f["confidence"] == "confirmed"]


def test_every_text_form_of_a_neighbour_caps_dead(tmp_path: Path) -> None:
    """§9.4/§9.8: any role, any extension; each form alone yields P5 (review r1 M5)."""
    scope = {f"t{i}.sh": "#!/bin/sh\n" for i in range(1, 5)}
    scope["pkg/__init__.py"] = ""
    scope["pkg/mod.py"] = "x = 1\n"
    wide = {
        "tests/test_x.py": "# regression for t1.sh\n",
        "lib/a.ex": 'System.cmd("t2.sh", [])\n',
        "notes.md": "```zsh\n./t3.sh\n```\n",
        ".github/workflows/w.yml": (
            "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n"
            '      - run: bash "$WS/devtools/t4.sh"\n'
        ),
        "justfile": "go:\n    python -m pkg.mod\n",
    }
    ws = fleet_ws(
        tmp_path, scope_files=scope, neighbours={**NEIGHBOURS_S2, "wide": wide}
    )
    assert main(args(ws, sched(tmp_path), "--fleet")) == 0
    (doc,) = reports(ws)
    found = dead(doc)
    expected = {
        "file:t1.sh": "wide:tests/test_x.py",
        "file:t2.sh": "wide:lib/a.ex",
        "file:t3.sh": "wide:notes.md",
        "file:t4.sh": "wide:.github/workflows/w.yml",
        "file:pkg/mod.py": "wide:justfile",
    }
    for anchor, source in expected.items():
        assert found[anchor]["confidence"] == "likely", anchor
        assert {"kind": "mentioned-in", "detail": source} in found[anchor]["evidence"]


def test_fleet_ignores_scope_corpus_exclude_and_roles(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path)
    (ws / "cfg.toml").write_text(
        '[corpus]\nexclude = ["**/*.md"]\n[roles]\ndiagnostic-output = [".github/**"]\n'
    )
    assert main(args(ws, sched(tmp_path), "--fleet", config="cfg.toml")) == 0
    (doc,) = reports(ws)
    attest = dead(doc)["file:attest.sh"]
    assert {"kind": "mentioned-in", "detail": "docs-nb:TODO.md"} in attest["evidence"]
    # scope [roles] would silence nb's workflow if it leaked into the fleet
    assert doc["graph"]["devtools"]["file:check.py"]["fleet_only"] is True


def test_partial_fleet_keeps_p1_exit_code_and_fates(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path)
    (ws / "nb" / "dirty.md").write_text("x\n")
    assert main(args(ws, sched(tmp_path), "--fleet")) == 0  # no exit change
    (doc,) = reports(ws)
    assert doc["run"]["surface"]["fleet"] == "partial"
    assert dead(doc)["file:orphan.py"]["confidence"] == "likely"
    (partial,) = [f for f in doc["findings"] if f["rule"] == "selfcheck/fleet-partial"]
    assert partial["anchor"] == "probe:devtools#fleet"
    (ws / "nb" / "dirty.md").unlink()
    assert main(args(ws, sched(tmp_path), "--fleet")) == 0
    last = reports(ws)[-1]
    gone = {g["anchor"]: g["status"] for g in last["delta"]["gone"]}
    assert gone["probe:devtools#fleet"] == "resolved"


def _gone(ws: Path) -> dict[str, str]:
    return {g["anchor"]: g["status"] for g in reports(ws)[-1]["delta"]["gone"]}


def test_fleet_fate_without_fleet_is_not_rechecked(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path)
    (ws / "nb" / "dirty.md").write_text("x\n")
    assert main(args(ws, sched(tmp_path), "--fleet")) == 0
    (ws / "nb" / "dirty.md").unlink()
    assert main(args(ws, sched(tmp_path))) == 0  # the fleet was not read
    assert _gone(ws)["probe:devtools#fleet"] == "not-rechecked"


def test_fleet_fate_needs_an_ok_probe(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path)
    (ws / "nb" / "dirty.md").write_text("x\n")
    assert main(args(ws, sched(tmp_path), "--fleet")) == 0
    (ws / "nb" / "dirty.md").unlink()
    commit(
        ws / "devtools", {"scripts/review/PIN": "garbage\n"}, date="2026-09-25T00:00:00"
    )
    git(ws / "devtools", "update-ref", "refs/remotes/origin/main", "HEAD")
    assert main(args(ws, sched(tmp_path), "--fleet")) == 2  # usage-graph partial
    assert _gone(ws)["probe:devtools#fleet"] == "not-rechecked"


def test_fleet_composition_enters_the_key(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path)
    assert main(args(ws, sched(tmp_path), "--fleet")) == 0
    synced(make_repo(ws / "extra", {"e.md": "e\n"}))
    manifest = ws / "umbrella" / "m.toml"
    commit(
        ws / "umbrella",
        {"m.toml": manifest.read_text() + '[tools.extra]\ngit_dir = "extra"\n'},
        date="2026-09-25T00:00:00",
    )
    git(ws / "umbrella", "update-ref", "refs/remotes/origin/main", "HEAD")
    assert main(args(ws, sched(tmp_path), "--fleet")) == 0
    first, last = reports(ws)
    assert last["run"]["surface"]["fleet"] == "complete"
    assert usage(first)["key"] != usage(last)["key"]


def test_other_scope_repos_are_fleet_for_each_other(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path)
    code = main(
        args(ws, sched(tmp_path), "--fleet", "--repo", "devtools", "--repo", "nb")
    )
    assert code == 0
    (doc,) = reports(ws)
    assert doc["run"]["scope"] == ["devtools", "nb"]
    rows = [r["name"] for r in doc["run"]["surface"]["fleet_repos"]]
    assert rows == ["docs-nb", "umbrella"]  # display: repos outside scope
    check = doc["graph"]["devtools"]["file:check.py"]
    assert check["class"] == "live" and check["fleet_only"] is True  # nb → devtools
    assert "file:check.py" not in dead(doc)


def test_surface_fleet_is_the_worst_over_scope(tmp_path: Path) -> None:
    ws = fleet_ws(tmp_path)
    (ws / "devtools" / "wip.md").write_text("x\n")  # devtools dirty: stale for nb
    code = main(
        args(ws, sched(tmp_path), "--fleet", "--repo", "devtools", "--repo", "nb")
    )
    assert code == 0
    (doc,) = reports(ws)
    assert doc["run"]["surface"]["fleet"] == "partial"
    # devtools' own fleet (U − {devtools}) is complete: its dead may be confirmed
    assert dead(doc)["file:orphan.py"]["confidence"] == "confirmed"
    (partial,) = [f for f in doc["findings"] if f["rule"] == "selfcheck/fleet-partial"]
    assert (partial["owner_repo"], partial["text_key"]) == ("nb", "devtools:stale")
```

- [ ] **Step 2:** run. Expected: after Tasks 1–5 all modules exist, so tests
  fail on `SystemExit: 2` (unknown `--fleet`), and
  `test_without_fleet…` — on the line `fleet-only: — (without --fleet)`.
- [ ] **Step 3:** implement following the sketch. Then full suite:
  `SELFCHECK_REQUIRE_TOOLS=1 uv run --frozen --group selfcheck pytest tests/selfcheck -q`,
  `ruff`, `pyrefly`. Expected: everything green.
- [ ] **Step 4:** commit `feat(selfcheck): --fleet end to end (S2 §9)`.
- [ ] **Step 5: acceptance on real data (§9.8).**
  - `cd .. && ./devtools/repos.sh pull`, then verify that all 22 repos
    are clean and on the default branch.
  - `time make selfcheck ARGS="--fleet --sched-dir ~/Library/LaunchAgents"`.

  Expected:
  1. `surface.fleet = complete`, canary fired;
  2. `report.json` has a `fleet` edge from
     `steward:.github/workflows/arch-evidence-freshness.yml` to
     `file:check-arch-evidence-freshness.py`;
  3. `fleet-only: 0` printed;
  4. members of the four declarations §9.1 that are nodes have
     `vendored` ≠ [] and do not produce dead; `vendor-pin-*` = 0; exit code 0;
  5. `--fleet` overhead ≤ 120 s — not the full run (Review Focus 5).

  If any condition is not met, the finding is investigated before merge. Do not
  weaken the condition.
- [ ] **Step 6:** acceptance note `_cowork_output/devtools-selfcheck-s2-acceptance-<date>.md`
  (dev-only): time, number of repos and files, list of `confirmed` dead with manual
  verification of each. Commit changes to `CLAUDE.md` and `TODO.md`.

**Sketch.**
- **`run.py`.**
  - `--fleet` → `mrepo = manifest_repo(args.manifest)`,
    `manifest_sha1 = sha1(bytes)`.
  - One `cache: dict[str, FleetRepo]`.
  - For each R from `scope`: `view_R = load_fleet(workspace, fleet_names(info,
    mrepo, [R]), run_dir, scope_name=R, cache=cache, paths={mrepo.name:
    mrepo.path} if mrepo else {})`.
  - If `--fleet`, materialization of R also gets `CANARY_NODE` (as
    `extra_files`) and `RepoTarget(..., fleet=view_R.status(),
    fleet_view=view_R)`.
  - After probes: `fleet_R = "partial"`, if `usage-graph` R is not `ok` and not
    `partial` (canary miss → `failed`), otherwise `view_R.status()`.
    `surface.fleet` — worst over R.
  - `fleet_repos = surface_repos` over U − `scope` (U order).
  - Findings `fleet_findings(view_R, R)` are added before allowlist.
  - Key `usage-graph` R: `key_surface` plus `fleet_repos`, sorted
    `view_R.expected`.
  - `acc.keys[f"fleet@{R}"] = "ok"` — only with `--fleet` and `usage-graph`
    `ok`.
- **`graph/probe.py`** (`logic_version=2`).
  1. `vendor_roles` over `target.corpus` with texts from copy → `VendorResult`.
     Works without `--fleet` too.
  2. Graph R. With `fleet_view` in file list add `CANARY_NODE`.
  3. If `fleet_view` is present:
     - `view.canary_misses` non-empty → `raise FleetCanaryMissed("fleet-canary:
       stale")`;
     - `match.apply_fleet(g, [*view.repos, view.canary], target.name)` —
       **one** call;
     - `misses = canary_misses(g)` → non-empty → `raise FleetCanaryMissed(
       "fleet-canary: " + ",".join(misses))`;
     - then remove from `g` edges and mentions with source `fleet-canary:` from
       all nodes except the canary node (isolation §9.5).
  4. `classify(..., protected=frozenset(vendor.protected),
     decl_cap=vendor.broken, vendored=vendor.members)` plus
     `vendor.findings`. Canary nodes excluded (Task 4).
  5. `ParseResult.skipped` receives declaration paths with findings, so that
     the status is `partial` (§9.7 point 3).
  6. `extra["graph"] = graph_payload(g, vendor.members)`. The `history`
     loop (S1 surface) skips canary nodes.
- **`report.py`.** Section "## fleet" — formats from "Interfaces":
  - completeness phrase;
  - `fleet-only` line and table (node, source) per `scope` repo;
  - "vendor copies" table.
- **`corpus.repo_state`** (S1). Add comment `# TODO: diff-index
  reports stat-only changes as dirty; use status --porcelain (see S2 plan)`.
  Do not change behavior.

## Self-review (completed while writing)

- **Spec coverage.** §9.2–9.8 and references §2.3/§4.3 are traced in the
  traceability table. No gaps.
- **Stubs.** None. Sketches are non-normative by genre, and all names in them are in
  "Interfaces".
- **Types.** `FleetRepo`, `FleetView`, `Declaration` and signatures in tests
  match "Interfaces". This was verified by the red phase: failures — only on
  missing modules or names.
- **Review Focus.** 5 items, each has a test or acceptance step.
