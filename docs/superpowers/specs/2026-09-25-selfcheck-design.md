# selfcheck: devtools and fleet self-diagnostics — bugs, dead code, duplicates, replaceable LLM calls

Date: 2026-09-25. Status: **rev 5.11** — lint-coverage (§12), minor item per owner decision 2026-09-28, without a pair
(rev 5.10 — S5 (§11), converged, spec+plan pair — 2 rounds of local review)
(rev 5.9 — S3, converged, merged #421–#436)
(rev 5.8 — `zone-narrow`, converged, merged #413–#414; rev 5.7 — S2, converged,
merged devtools#404–#406; rev 5.6 — S1, merged #403). Design agreed with owner
section by section in session 2026-09-25. rev 2 closed round 1 of local Codex review,
rev 3 — round 2 (mechanism replacement). Round 3 again produced repeated classes; per
owner decision 2026-09-26 rev 4 **narrows promises** rather than adding mechanisms:
probes that execute target code moved to a separate spec S4 (boundary
— by execution criterion, not by language, §1.2); corpus copy read-only — protection
against accidental writes, not isolation (§1.3); environment for static probes —
read-only use of existing target `.venv` or explicit `no-env` mode (§1.5);
repeated identical lines are aggregated (§2.1); delta distinguishes fates
of previous files and members (§4.3). Before rev 4 finding classes were enumerated
locally by forms and negative twins (dev-only note
`_cowork_output/devtools-selfcheck-forms-r4-2026-09-26.md`). rev 5 closes
round 4: target environment is read as data only, without `PYTHONPATH` and without
running the target interpreter (§1.5); adapter input form `files | roots`
(§4.1); pure line offset — not `changed` (§2.1). Round 5 (targeted):
converged — 0 blocker/major; two minor (R5-m1 mapping keys, R5-m2 cost of
disabling `DEP003`) incorporated in rev 5.1 without a new round. rev 5.2 —
clarifications surfaced while measuring tool formats for plan S1:
jscpd and cli-overlap duplicate anchors (§2.1), `anchor` matching in allowlist
(§2.4), pyrefly preset (§3.1), linter finding confidence (§2.3). rev 5.3
— "wrapper of the same module" form in the resolver (§3.2.3) and `llm-sites` candidate
threshold (§3.4), surfaced while writing plan S1. rev 5.4 — from
pair review round 1: **honest annotation** — rev 5.1 was declared converged, but
duplicate member identity and own-analyzer version/config in the comparability key
were not defined (§2.1, §4.3), distinction "launch target / file argument" in commands
(§3.2.1), key token for rules without a violation line (§2.1), MI criterion and CLI
overlap metric (§3.1, §3.3). These are clarifications, not architecture changes and
not revisions of owner decisions; the plan is re-checked in full after them (plan
trace table). rev 5.5 — from pair review round 2 (reviewer — Claude: Codex exhausted
its limit): `cwd` rule contradicted deptry exclusion semantics (§1.3), jscpd coverage
was undefined (§4.1), a statically invisible prompt made shell wrappers false
candidates (§3.4), entry-points with an explicit module — an edge, not a zone
(§3.2.3); probe rule names and evidence format for ceilings aligned with §2.1;
probe finding anchor and their fate in delta (§2.1, §4.3); `repo-missing` —
exit code 2 (§4.3). rev 5.6 — from round 3 (verification round, 0 major): §4.1 aligned
with `cwd` exclusion for deptry and with the measurement "CLI `--extend-exclude` replaces
config". rev 5.8 (2026-09-27, `selfcheck-zone-narrow`): caller-directory zone no longer
exempts from dead and became ceiling P7 (§2.3, §3.2.3);
manual entry points `[[operator]]` added (§3.2.5) — without them the rule would have produced
3 of 3 false dead candidates on real devtools tools. rev 5.9 (2026-09-27, S3,
§10): `--all` mode over all manifest repos; from fleet measurement — vendor-declaration format E
("entire directory"), LLM call site extended to build location (owner
decision), editable `.pth` paths for pyrefly, cross-repo ast-duplicates without vendor-groups,
`PLR2004`/`PLC0415` outside ruff supplemental set (owner decision), cargo-machete,
per-repo allowlist. rev 5.10 (2026-09-27, S5, §11): judge from measurement — capped
input with ordering, verdict cache, platform-based environment, build artifacts
outside corpus, judge error — probe finding (owner decisions). rev 5.7 — S2 addition (§9), agreed
with owner 2026-09-26 after fleet measurement; after S2 review round 1 (1 blocker, 8 major) safety
moved from exact neighbor parsing to text mention channel (§9.4),
fleet zones and `make -C` removed; round 2 (0 blocker, 2 major) — text channel
word boundary, canary through the same pipeline, strict `stale`,
narrowed declaration candidates. Scope trimmed (devtools file launches from neighbors — exactly
one; `scripts/review/*` in devtools — not source, but steward vendor-copy),
while `fleet = complete` (which lifts ceiling P1), `vendored-in` role from PIN
declarations (fail-closed) and acceptance with a positive point on live data are
strictly defined.
Cycle — vault rule `authored/rules/spec-authoring.md`; one PR will be opened — for
the spec+plan pair.

Rationale:
- owner request: a self-diagnostic tool with emphasis on **simplification suggestions**
  (unused and duplicated scripts/modules/targets), maximum use of linters, scripts
  and analyzers; plus checking "can the LLM call be replaced by a script, decision
  algorithm or small model";
- manual LLM-call inventory 2026-09-02 (dev-only, `_cowork_output/`) —
  **only** the reference for S3 manual acceptance; neither runtime nor tests read it;
- repo set — `workspace-manifest.toml` of the umbrella (`$(MANIFEST)` in `Makefile`).

## 0. Goal and scope

`selfcheck` — a deterministic probe pipeline over repos, producing a **report**
(JSON + Markdown) with findings of categories: bug, quality, dead, duplicate, deps,
llm-replaceable, selfcheck (about the tool itself). The main value — dead and
duplicate for devtools scripts, `Makefile` targets, skills and slash commands.

Success criteria:
1. each probe is visible in the run summary table (version, argv, exit code,
   status, canary, coverage, finding count); a probe whose analysis is unconfirmed
   is a finding, not silence (§4);
2. each executable devtools node receives a usage class with proof edges
   (§3.2); no dead findings for hard callers (§6.1);
3. findings have stable identity (§2.1) and `owner_repo` — format is ready
   for auto-creating issues without rework;
4. each rule fires on its own fixture case and does not fire on the
   negative twin (§6); dead expectations are derived from the §2.3 matrix;
5. probes S1–S3 do not execute target code and do not write to scanned checkouts
   normally (§1.3: read-only copy, extracted caches — protection against accidental
   writes, not isolation); LLM is not called without `--judge`, with `--judge` — without
   tools or file access (§5).

Out of scope (S1–S5): auto-fixes and auto-deletion; auto-creating issues; CI gate
(decided after several runs based on false-positive rate); editing neighbor repos;
runtime telemetry of actual launches (§3.2.2);
LLM calls in Elixir; **probes that execute target code** (clippy, credo,
`mix xref`, knip) — separate spec S4 with its own sandbox, dependency
materialization and project canary; installing target dependencies.

## 1. Architecture

Package `devtools/selfcheck/`, entry point `python -m selfcheck`.

```
load (manifest, config) ─► materialize (corpus copies) ─► collect (probes)
    ─► normalize ─► group ─► judge (opt) ─► delta ─► report
```

- **Probe** — one external tool or one own analyzer. Input —
  `RepoTarget` (`owner_repo`, languages, path to the corpus **copy** §1.3,
  path to the source checkout — only for reading git history) and the probe directory;
  output — `ProbeResult` (§4.1). Probes have no knowledge of each other.
- **Normalization** reduces output to atomic `Finding` items (§2).
- **Grouping** links findings on the same anchor for display without merging them
  (§2.1), and applies allowlist (§2.4).
- **Delta** compares against a base run (§4.3).
- **Report** — `out/selfcheck/<run_id>/report.{json,md}` in devtools.

`run_id` = UTC timestamp `YYYYMMDDTHHMMSSZ` + `-` + 6 random hex characters; run
directory is created atomically (`mkdir` without `exist_ok`), an existing directory
is never reused. A report the owner wants to keep in history is copied to
`reports/selfcheck/` manually; that path has role `diagnostic-output` (§1.4)
and does not affect subsequent runs.

### 1.1 Makefile targets

| Target | What it does |
|---|---|
| `make selfcheck` | run on devtools (`ARGS`: `--fleet`, `--repo X`, `--all` §10.2, `--judge`, `--sched-dir D`) |
| `make selfcheck-dogfood` | run on the own `selfcheck/` package + fixture tests |

The name `selfcheck` belongs to the tool; a self-run is only
`selfcheck-dogfood`.

### 1.2 Repo set and languages

Repos are derived from `$(MANIFEST)`: entries in `cores`, `apps`, `tools` sections
are deduplicated by `git_dir` (entries with `member = true` share a directory with
the parent). The number of repos is not fixed in the spec: the report prints how many
entries were read, how many unique `git_dir` values were scanned; a missing or
unreadable directory on disk — finding `selfcheck/repo-missing` and `fleet = partial`
(§3.2.4).

Languages — by marker files in `git_dir`:

| Marker | Language | Probes S1–S3 |
|---|---|---|
| `pyproject.toml` | Python | ruff, pyrefly, vulture, deptry, radon, ast-dup |
| `Cargo.toml` | Rust | cargo-machete |
| `mix.exs` | Elixir | — |
| `package.json` | TS/JS | — (llm-sites via semgrep — in the "any" row) |
| any | — | usage-graph, cli-overlap, llm-sites, shellcheck, actionlint, zizmor, jscpd |

A repo with multiple markers receives a union of probes.

**The S1–S3 / S4 boundary is by the "probe executes target code" criterion**, not by language.
Each probe in the registry declares `executes_target_code`; for S1–S3 only
`false` is allowed:

| Probe | Executes target code | Stage |
|---|---|---|
| ruff, vulture, radon, deptry, pyrefly | no (AST / static analysis / metadata reading) | S1–S3 |
| shellcheck, actionlint, zizmor `--offline` | no | S1–S3 |
| jscpd, semgrep (including TS for `llm-sites`) | no | S1–S3 |
| cargo-machete (parses `Cargo.toml` + searches sources, does not run `build.rs`) | no | S3 |
| usage-graph, ast-dup, cli-overlap, llm-sites | no | S1–S3 |
| clippy (`build.rs`, proc-macro), credo and `mix xref` (compilation), knip (loads JS/TS configs) | **yes** | S4, separate spec |

### 1.3 Read-only corpus copy: protection against accidental writes

**What is guaranteed and what is not.** Probes S1–S3 do not execute target code (§1.2),
so the only write source is the tool itself (cache, report). The mechanism
below protects against **accidental** tool writes into scanned code and makes
them visible; this is **not isolation**: a process with user permissions can
restore its own rights (`chmod`) or write by absolute path to the source checkout, and
selfcheck does not prevent this. Isolation is needed for probes that execute target
code — it is in the scope of spec S4.

- **Materialization.** For each repo the corpus (§1.4) is copied into
  `out/selfcheck/<run_id>/src/<repo>/` (regular files; symlinks are not
  copied), then the copy is made read-only (`chmod -R a-w`). All probes
  receive **only the path to the copy**. One immutable copy per repo — the same
  surface for all probes (working copy, including uncommitted content);
  probe order does not affect it.
- **Caches and output — outside the copy**, explicitly for each probe (registered in
  the registry): `cwd` = `out/selfcheck/<run_id>/work/<probe>/<repo>/`; ruff —
  `--no-cache`; jscpd — `--output <work>` and `--store-path <work>`; semgrep —
  `--metrics off`, output in `<work>`; zizmor — `--offline`. A tool that
  attempts to write to the copy gets `EACCES` and becomes `failed` with
  reason `write-to-corpus` — this is a visible failure, not corruption.
  **`cwd` exception:** a probe whose exclusion rules the tool applies
  relative to `cwd` (deptry: exclusion regexps are anchored to the start of the
  relative path) declares `cwd = copy` in the registry and passes the root as `.`;
  its only output is an explicit file in the probe directory (`--json-output <work>/…`).
  Writes to the copy are still caught by read-only. Foreign canaries in the copy are
  explicitly excluded from traversal by such a probe (`.selfcheck-canary`).
- **Cleanup** — `chmod -R u+w` before `rm -rf` of the `src/` directory; cleanup
  failure — warning in report, not an exit code.
- **Git history and corpus** are read by the selfcheck core from the source checkout
  only using `git ls-files` and `git log` commands with `GIT_OPTIONAL_LOCKS=0`
  (`git status` is not used — it updates the index). Probes do not access the source.
  Core exception — the judge slice (§11.5): ordinary reading of a source checkout file
  by `raw_path` (#420); symlinks are not read (same as §9.2).
- **Tool environment.** Python tools — `uv run --project
  <devtools> --frozen --group selfcheck <tool>` (group added to
  `devtools/pyproject.toml` alongside `dev`/`governance`); node tools —
  `npx --yes <pkg>@<exact version>`; system binaries (`shellcheck`,
  `actionlint`, `zizmor`, `semgrep`, `cargo-machete`) — from `PATH` with
  version check against registry range (§4.1). Tool environment —
  `devtools/.venv`; during dogfood (target = devtools) this is an ignored directory
  outside the corpus, and `uv run` can synchronize it — this is the tool environment,
  not scanned code.

### 1.4 Corpus and source roles

The repo corpus — `git -C <target> ls-files --cached --others --exclude-standard`
minus paths from `[corpus] exclude` in `selfcheck.toml` (globs; an excluded
path is invisible to every probe); git-ignored files (`.venv`,
`out/`, installed skill copies in `devtools/.claude/skills/*`) are not
included in the corpus. `_cowork_output/` is never in the corpus (not a manifest repo;
root `CLAUDE.md` rule).

Each corpus file is assigned a **role** by the path registry (defaults — in code,
additions — `[roles]` in `selfcheck.toml`). The role determines what the file can
contribute to the graph; mere inclusion in the corpus contributes nothing:

| Role | Default paths | Nodes | Edges | Mentions |
|---|---|---|---|---|
| `source` | everything not covered by other roles | yes | executable | yes |
| `skill-root` | `skills/*/SKILL.md`, `.claude/skills/*/SKILL.md`, `authored/skills/*/SKILL.md`, `.claude/commands/*.md` | root | `skill` | yes |
| `test` | `tests/**`, `test_*.py`, `*_test.py`; from rev 5.9 — `test/**`, `*_test.exs` (§10.5) | no | `test` | no |
| `documentation` | `*.md` outside roles above, `docs/**` | no | `runbook`, `doc` | no |
| `diagnostic-output` | `reports/**`, `out/**` | no | no | no |
| `canary` | `.selfcheck-canary/**` (§4.1) | own probe only | inside canary only | no |
| `vendored-in` | not by path: member of a vendor declaration (§9.7), overrides role above | same as base role, but no dead | same as base role | same as base role |

The same path registry is used when extracting nodes, roots and edges.
Difference between two mechanisms: `[corpus] exclude` removes a path from the corpus — it
is invisible to **every** probe (linters and graph alike); role `diagnostic-output`
leaves the file in the corpus (linters see it if it is in their inputs), but
prevents it from being evidence for the graph.
Installed skills are accounted for via their tracked source
(`prograph-vault/authored/skills/*/SKILL.md`) with `--fleet`.

### 1.5 Static probe environment

pyrefly and deptry without the target environment produce noise: unresolved third-party
imports for pyrefly, guessed module-to-distribution mapping for deptry.
Measurement 2026-09-26 on devtools: `deptry .` without environment — 21 findings, including
false `DEP001 'yaml'`. Installing dependencies ourselves is not possible without
executing code: `uv sync --frozen --no-install-project --no-install-workspace
--no-build` on devtools fails — `plan-fields` is wired via a git source
without a wheel and requires a build (S4 class).

**Rule: target environment as data only.** The target `site-packages` directory
never enters the import path of the tool process (`PYTHONPATH`,
`.pth`), and the target interpreter is not launched: otherwise `sitecustomize.py` or
executable lines in `.pth` from the target environment would run on tool startup,
and the probe would cease to be static.

| Mode | When | How probes run | Import-class findings |
|---|---|---|---|
| `checkout-venv` | source checkout has `.venv/pyvenv.cfg` | **deptry**: selfcheck reads `<site-packages>/*.dist-info` as files (`METADATA` → `Name`; `top_level.txt`, otherwise top-level entries from `RECORD`), maps distributions to target declared dependencies by normalized name (PEP 503) and passes `--package-module-name-map` with keys **in the target declaration spelling** (deptry looks up the key with exact match against requirement name: `pyyaml>=6.0.3` ↔ `Name: PyYAML` → key `pyyaml`); `--ignore DEP003` (§below). **pyrefly**: `--skip-interpreter-query --site-package-path <site-packages> --python-version <from pyvenv.cfg> --python-platform <host platform>` | as-is |
| `checkout-venv` + flag `env-stale` | same, but `uv.lock` is newer than `pyvenv.cfg` | same | not above `candidate` |
| `no-env` | `.venv/pyvenv.cfg` absent | without environment | pyrefly — unresolved imports, deptry — `DEP001` moved to `suppressed-no-env` section with per-rule counter; others — as-is |

Measurement of `checkout-venv` mechanism on devtools (2026-09-26): the mapping
passed via `--package-module-name-map` gives the same 11 findings as
`PYTHONPATH=<site-packages>`, without adding the target directory to the import path.

**`DEP003` is disabled in all modes**: deptry decides whether a package is "installed"
by the environment of **its own** process, i.e., the tool environment, not
the target (in the measurement the false `DEP003 'tomli'` came from the deptry environment).
The cost is stated explicitly: an import of an undeclared package that **is in the
tool environment** is classified by deptry as `DEP003`, not `DEP001`, so after
disabling `DEP003` such an import is invisible to any rule. An import of an
undeclared package that is not in the tool environment remains
visible as `DEP001`. The coverage loss is recorded in the probe summary table
(`deptry: DEP003 off — tool-env packages not covered`).

Selfcheck does not install target dependencies (§0, out of scope).

## 2. Finding

```json
{
  "id": "sc-3f9a1c2e",
  "rule": "usage-graph/dead.file",
  "probe": "usage-graph",
  "category": "dead",
  "severity": "medium",
  "confidence": "likely",
  "owner_repo": "fixture",
  "anchor": "file:scripts/unused_fixture.py",
  "text_key": null,
  "group": "file:scripts/unused_fixture.py",
  "occurrences": 1,
  "locations": [{"path": "scripts/unused_fixture.py", "line": 1}],
  "related": [],
  "evidence": [{"kind": "cap", "detail": "P1"}],
  "suggestion": "delete or move to docs/archive",
  "judge": null
}
```

### 2.1 Identity: atomic findings, repeat aggregates, groups without merging

- **Findings from different probes and rules are not merged.** `rule` is always prefixed
  with the probe (`ruff/B006`, `vulture/unused-function`, `usage-graph/dead.file`);
  a bug from a linter and a dead finding from vulture on the same function — two findings with their own
  `id`, severity and confidence.
- `anchor` without line numbers: `file:<path>`, `func:<path>::<qualname>`,
  `make:<path>#<target>`, `skill:<path>`, `workflow:<path>#<job>`,
  `probe:<repo>#<probe>` (probe findings §4.2),
  `dup:<exact|structural|text>:<hash>` (`text` — jscpd clones, hash of
  normalized fragment), `dup:cli:<hash>` (hash of sorted
  intersection of `argparse` flags), `dup:make:<hash>` (hash of normalized
  recipe), `llm:<path>::<qualname>`, `unit:<path>` (systemd unit),
  `cli:<name>` (script from `[project.scripts]`),
  `allow:<id|anchor|rule=<rule>[@<path>]>` (`selfcheck/allow-expired`, §2.4). Each anchor
  kind, except probe findings and `allow:`, has a **defining file**:
  `<path>`; for `dup` — member files; for `cli` — the repo root `pyproject.toml`.
  The list of kinds is closed: delta knows each one, the test checks it against the
  kinds the package actually produces (devtools#423).
- **Finding key** = (`rule`, `owner_repo`, `anchor`, `text_key`).
  `text_key` — sha1 of the violation line text after `strip` and collapsing
  any whitespace sequences to a single space; for anchor-level rules
  (`usage-graph/dead.*`, `usage-graph/root-stale`, `dup:*`,
  `llm-sites/*`) `text_key = null`. Rules where the violation line does not
  distinguish findings use a **key token** instead of the line text:
  `deptry/*` — `<code>:<module>` (DEP002 points to line 1 of
  `pyproject.toml` for all packages), `usage-graph/broken-root` —
  the missing command token. `usage-graph/unresolved-exec` — a string
  rule: key is the call line text. Comparison — by hash.
- **Aggregate:** all occurrences with the same key — **one** finding with
  `occurrences` and `locations[]`. Stability of individual indistinguishable
  instances is not promised: their identity is their shared key.
- `id = "sc-" + sha1(key)[:8]`; exception — duplicates: `id = "sc-" +
  sha1(rule | anchor)[:8]` without `owner_repo` (owner is a computed attribute
  and may change with member composition).
- **What "same finding" means:** same `id`. Delta status `changed` —
  with the same `id`, `occurrences`, **path set** in
  `locations` or duplicate member composition changed. Pure line number offset
  with the same paths and same occurrence count — not a change: `persisting`.

Behavior on forms (normative; each row is a test §6.3):

| # | Code change | Result |
|---|---|---|
| C1 | lines inserted above | same `id`, `persisting` |
| C2 | a second identical violation line added | same `id`, `occurrences 2`, `changed` |
| C3 | one of two identical removed | same `id`, `occurrences 1`, `changed` |
| C4 | violation line text changed | new `id` (`new`) + old `resolved` — identity follows the text |
| C5 | line moved to another function | new anchor → new `id` |
| C6 | function renamed | new anchor → new `id` |
| C7 | two rules on one line | two findings |
| C8 | probe order rearranged | same set of `id` values |
| C9 | internal whitespace reformatted | same `id` |
| C10 | duplicate member composition changed (≥ 2 remain) | same `id`, `changed` |

- **Group** (`group`) — file/function-level anchor for joint display;
  not part of `id`.
- **Duplicate member identity** — (`owner_repo`, `path`, `member`), where
  `member` — function qualname (`ast-dup`, `cli-overlap/argparse`), target name
  (`cli-overlap/make-recipe`) or fragment start line (`jscpd`, which has no other
  identity); line number is not part of identity, except for jscpd. "Member composition"
  in C10 and §4.3 — the set of these triples.
- **Duplicates:** all members — in `related[]` (`owner_repo`, `path`, `line`, `member`);
  `owner_repo` — owner of the lexicographically first member. A duplicate group
  exists as long as ≥ 2 members share the hash.
- Key `(id, owner_repo)` — future key for idempotent issue creation
  (for duplicates — by `id` with the current owner).

### 2.2 Severity

bug from linters — by tool level; dead/duplicate — medium;
llm-replaceable — low; `usage-graph/unresolved-exec` — low; `selfcheck/*` — §4.2.

### 2.3 dead: three separate decisions

**Step 1 — usage class** (§3.2.1): `live` / `test-only` / `doc-only`
/ `orphan`; root (§3.2.2) and unresolved-launch zone (§3.2.3) —
separate node attributes.

**Step 2 — admissibility.** A dead finding (`usage-graph/dead.file`,
`usage-graph/dead.module`) is **emitted** only if simultaneously:
class ∈ {`orphan`, `test-only`, `doc-only`}; the node is not a root (including manual
entry points `[[operator]]`, §3.2.5); the node is not in an unresolved-launch zone
**with a literal suffix**; the node is not `vendored-in` and is not named in a line
of an unparsed vendor declaration (§9.7). In all other cases there is **no** dead finding
(not "low confidence", but absence). Zone nodes are listed in the evidence of
`usage-graph/unresolved-exec` on the caller (low, "make the launch resolvable");
suffix-zone nodes — not as dead, directory-zone nodes — as dead
with ceiling P7 (below).

A zone **without** a literal suffix (caller's directory, rev 5.8) does not exempt from dead:
it says nothing about which file in the directory is launched.
Instead of exemption — ceiling P7 (§3.2.3).

**Step 3 — confidence** = min(base, all triggered ceilings), order
`candidate < likely < confirmed`.

Base: `orphan` → `confirmed`; `test-only`, `doc-only` → `candidate`.

Ceilings (each triggered one — a separate `cap` entry in evidence):

| Ceiling | Condition | Limit |
|---|---|---|
| P1 fleet | `surface.fleet ≠ complete` | `likely` |
| P2 sched | `--sched-dir` not passed | `likely` |
| P3 history | file has no git history | `likely` |
| P4 age | file's last commit is less than 60 days old | `likely` |
| P5 mention | file name mentioned in fleet corpus outside the defining file (roles `source`, `skill-root`); in a fleet repo — node key in any text file (§9.4) | `likely` |
| P6 decl | repo has a `selfcheck/vendor-pin-*` finding (§9.7) | `likely` |
| P7 dir-zone | node in unresolved-launch zone without literal suffix (caller's directory, §3.2.3) | `likely` |

`confirmed` means "in the listed sources (`surface`, §3.2.4) there are no
known static consumers", not "the code is provably unneeded".

**Combination matrix** (normative; §6.1 fixtures must cover every
row, including negative twins):

| # | Class | Root | Zone | fleet | sched-dir | history/age | mention | Result |
|---|---|---|---|---|---|---|---|---|
| D1 | orphan | no | no | complete | yes | yes, ≥ 60 d | no | dead `confirmed` |
| D2 | orphan | no | no | absent | yes | yes, ≥ 60 d | no | dead `likely` (P1) |
| D3 | orphan | no | no | complete | no | yes, ≥ 60 d | no | dead `likely` (P2) |
| D4 | orphan | no | no | complete | yes | yes, < 60 d | no | dead `likely` (P4) |
| D5 | orphan | no | no | complete | yes | no history | no | dead `likely` (P3) |
| D6 | orphan | no | no | complete | yes | yes, ≥ 60 d | yes | dead `likely` (P5) |
| D7 | test-only | no | no | complete | yes | yes, ≥ 60 d | no | dead `candidate` |
| D8 | doc-only | no | no | any | any | any | any | dead `candidate` |
| D9 | orphan | **yes** | no | any | any | any | any | **no dead** (§3.2.2 only) |
| D10 | orphan | no | **suffix** (`*/x.sh`) | any | any | any | any | **no dead**; node in `usage-graph/unresolved-exec` |
| D10b | orphan | no | **directory** (no suffix) | complete | yes | yes, ≥ 60 d | no | dead `likely` (P7); node also in `usage-graph/unresolved-exec` |
| D17 | orphan, path in `[[operator]]` | no | no | complete | yes | yes, ≥ 60 d | no | **no dead** (manual entry point — root) |
| D11 | live | no | no | any | any | any | any | **no dead** |
| D12 | orphan, called from `--sched-dir` plist | no | no | complete | yes | yes, ≥ 60 d | no | **no dead** (became `live`) |
| D13 | orphan, called from fleet repo (§9.3) | no | no | complete | yes | yes, ≥ 60 d | no | **no dead** (became `live`, class `fleet-only`) |
| D14 | orphan, node key in fleet repo text (§9.4) | no | no | complete | yes | yes, ≥ 60 d | yes (fleet) | dead `likely` (P5) |
| D15 | orphan, vendor declaration member (§9.7) | no | no | complete | yes | yes, ≥ 60 d | no | **no dead**; row in vendor-copies table |
| D16 | orphan, named in unparsed declaration line | no | no | complete | yes | yes, ≥ 60 d | no | **no dead**; `vendor-pin-unparsed`, P6 on other repo dead, `usage-graph partial` |

**dead.symbol** (vulture, symbols inside files): separate rule
`vulture/*`, not classified by step 3; vulture confidence 100 →
`likely`, lower → `candidate`; `confirmed` is not assigned. Symbols in a file
for which a dead finding was emitted remain as their own findings in the same group.

**duplicate**: exact clone ≥ 8 lines — `confirmed`; structural — `candidate`
(differing literals — in evidence); jscpd clone — `likely`; `cli-overlap`
— `candidate`.

**llm-replaceable**: without judge — `candidate`; judge can raise to
`likely`, no higher.

**bug / quality / deps from external linters**: `likely` — tool's assertion,
not verified by selfcheck; exceptions — vulture (dead.symbol,
above) and `env-stale` ceiling for import class (§1.5).

### 2.4 Allowlist

`devtools/selfcheck.toml`, `[[allow]]` with fields `id` or `anchor`, `reason`,
`until` — **all required** (an entry without them — config loading error,
exit code 4); optional `repo` restricts the entry to one repo (rev 5.9,
§10.8). `anchor` of form `file:<path>` covers all anchors for that file
(`file:<path>`, `func:<path>::…`, `llm:<path>::…` and shell anchor
`llm:<path>` without qualname — devtools#411); other `anchor` values —
exact match. Expired `until` — finding `selfcheck/allow-expired`. First
entry — `issue_console.py` (untouchable per owner decision: new TUI —
new file). A suppressed finding stays in JSON in the `suppressed` section.

**Class form (2026-09-30).** Instead of `id`/`anchor` an entry can name
a noise class: `rule` — glob by rule name (`ruff/ARG*`, `radon/*`), and
optional `path` — glob by paths (§1.4 semantics: `*` within a segment,
`**` through); with `path` an entry covers a finding only if it matches
**every** location (a clone touching tests and code is not in the test class).
One form per entry: `id`, `anchor` and `rule` are mutually exclusive,
`path` without `rule` — loading error (code 4). The expired class entry anchor —
`allow:rule=<rule>[@<path>]`. First classes — owner decision per 2026-09-30 run:
complexity (radon, `C901`, `PLR09*`) and test noise (`ARG*`,
pyrefly, jscpd, vulture in `tests/**`).

## 3. Probes

### 3.1 Linters (bug / quality / deps)

| Probe | Tool | What we take |
|---|---|---|
| `ruff` | ruff `--no-cache`, set `F,B,PL,SIM,ERA,C90,ARG,RET` on top of repo config without `PLR2004`, `PLC0415` (rev 5.9, §10.3), files as explicit list | bug/quality |
| `pyrefly` | pyrefly check, environment per §1.5; `--preset default` if the repo has no own pyrefly config (`pyrefly.toml` or `[tool.pyrefly]`) — otherwise preset `basic` applies, which silently disables most type checks (measurement 2026-09-26: `bad-return`, `bad-assignment` not reported) | bug |
| `vulture` | vulture `--min-confidence 60` | dead.symbol |
| `deptry` | deptry, environment per §1.5 | deps |
| `radon` | radon `cc` and `mi` | quality: `cc` — rank ≥ D (complexity ≥ 21); `mi` — rank C (maintainability index < 10) |
| `shellcheck` | shellcheck `-f json`, files by extension and shebang | bug |
| `actionlint`, `zizmor` | JSON output; zizmor `--offline` | bug/security in workflows |
| `jscpd` | jscpd `--reporters json --output <work> --store-path <work>` | duplicate (text) |
| `cargo-machete` | cargo-machete (S3, Rust repos, §10.3) | deps |

Probes that execute target code (clippy, credo, `mix xref`, knip) — spec S4.

### 3.2 Usage graph (dead)

#### 3.2.1 Nodes and edges

**Nodes** (from `source` role files only): executable files (`*.py` with
`__main__`, `*.sh`, any file with shebang, including extension-less ones like
`scripts/review/harness-claude`), Python modules, `Makefile` targets, workflow
jobs, CLI names from `[project.scripts]`; plus `skill-root` role files.

**Edges:**

| Type | Source | Exec. |
|---|---|---|
| `make` | launch target in `Makefile` recipe; `$(MAKE) x` / `make x` — edge to target `x` | yes |
| `ci` | `.github/workflows/*.yml`: `run:`, local `uses:` | yes |
| `import` | Python imports (AST), `python -m pkg.mod` | yes |
| `exec` | launch with a **resolved** target (§3.2.3) from Python, shell, recipes | yes |
| `entry` | `uv run [--project D] <cli>` / CLI name call → function from project D `[project.scripts]` | yes |
| `skill` | path/command in `skill-root` role file | yes |
| `sched` | systemd units in corpus (`**/*.service`, `**/*.timer`); launchd plists from `--sched-dir` | yes |
| `runbook` | command in `sh`/`bash`/`console` fenced block in `documentation` role file | yes |
| `fleet` | executable edge from **another** manifest repo — matching rules in §9.3 | yes |
| `test` | `test` role files | no |
| `doc` | path to a node in `documentation` role file outside fenced commands | no |

**Launch target and file argument.** In commands (recipes, `run:`, `ExecStart=`,
fenced commands, skill commands) an edge is produced only by the **launch target**: a token in
the command position or the script argument of an interpreter/wrapper (`python X`,
`sh X`, `bash X`, `uv run X`, `exec X`, `sudo X`, `python -m M`). Other
file tokens in a command (`cat a.py`, `shellcheck x.sh`, `--config y`) —
**mention** (evidence `mentioned-in`, ceiling P5), not an edge.
A `.timer` unit — root with an edge to its `.service` (`Unit=` or same-named).

**Classes:** `live` — has an executable edge; `test-only` — only `test`;
`doc-only` — only `doc` (and possibly `test`); `orphan` — no edges.
**Mention** — occurrence of a bare file name in `source` and
`skill-root` role files outside the defining file; this is not an edge and does not change the class,
only triggers ceiling P5.

#### 3.2.2 Roots

Roots — public entry points for which the absence of an incoming call is
normal: `Makefile` targets mentioned in `help`; `skill-root` role files;
workflow jobs; schedule units in corpus; `[project.scripts]` CLI names;
manual entry points `[[operator]]` (§3.2.5). `root-stale` is checked only for
non-file roots (targets, skills, workflows, units, CLI); file roots
(`[[operator]]`) do not receive it.
A root never receives dead (matrix D9). For a root only the following are
statically checked:
- `usage-graph/broken-root` (bug, high): root launches a non-existent
  file/target/CLI;
- `usage-graph/root-stale` (`candidate`): defining file has not changed
  > 180 days **and** root name is not mentioned in the fleet corpus outside
  the defining file.

Actual root usage cannot be proven statically; launch telemetry — out of scope.

#### 3.2.3 Computed launch resolution

The resolver understands a finite set of forms and converts them to `exec` edges:
- Python: `Path(__file__).with_name("x")`, `Path(__file__).parent / "x"`
  (any chain of `.parent` and `/` with literals),
  `os.path.join(os.path.dirname(__file__), "x")`; argv built as a list and
  passed to `subprocess.*` directly **or** via string concatenation for
  `tmux new-session`/`sh -c` (example — `issue_console.py`:
  `Path(__file__).with_name("issue_worker.py")` → `shlex.quote` concat →
  `tmux`);
- shell: `"$SCRIPT_DIR/x"`, `"$(dirname "$0")/x"`, `$(cd … && pwd)/x`, where
  the variable is assigned in the same file by a literal expression of these forms;
- wrappers: `uv run [--project D] X`, `python3 X`, `sh X`, `bash X`,
  `exec X`;
- a same-module wrapper function that passes its parameter as the first
  argument to a launch (`def _run(cmd): subprocess.run(cmd)`): that launch
  itself does not create a zone, the target is resolved by wrapper calls in the module
  (`_run(["./x.sh"])`); an unresolvable wrapper call argument — a regular zone.

A launch whose target did not resolve (variable from argument, reading from
config, selection by repo name — e.g., `review-pr.sh` →
`"$trusted_kit_dir/local.sh"`) creates an **unresolved-launch zone**:
all nodes whose name matches the residual literal suffix (`*/local.sh`),
and when absent — all nodes in the calling file's directory. Same — for
`getattr`/`importlib.import_module` with a non-constant argument and directory glob
followed by launch (zone — caller's directory). Registering
entry-points with an explicit module (`[project.entry-points.*] x = "pkg.mod:obj"`)
— not a zone, but an `entry` edge to the module.

Two zone types (rev 5.8):
- **Zone with a literal suffix** (`*/local.sh`, `step-*.sh`) names
  a specific pattern, and its nodes do not receive dead (step 2 §2.3, D10).
- **Caller's directory zone** (no literal: `str(cfg.audit)`,
  `subprocess.run(argv)` with `argv` from another function, `[binary, …]` with
  parameter) says nothing about the target. Its nodes receive ceiling **P7** —
  dead no higher than `likely` (D10b).

P7 combines with other ceilings by minimum and does not depend on
`surface.fleet`: `confirmed` in a directory with an unresolved launch is unachievable
even with `fleet = complete`.

**Known trade-off.** An unresolved launch can point outside the
caller's directory (`str(cfg.audit)` — anywhere). P7 is limited to the
caller's directory; this blind spot existed before (the zone was also limited to the directory),
rev 5.8 does not worsen it. The flip side of the rule: a suffix zone of one
extension (`*.sh`) exempts matching files throughout the repo — this is
S1 behavior, rev 5.8 does not change it.

#### 3.2.4 Surface

Each run records `run.surface`:
- `fleet`: `complete` (strict definition — §9.6: fleet canary fired,
  all fleet repos on disk, read without errors, on the default branch without lag),
  `partial` (has `fleet-partial` or fleet canary did not fire), `absent` (run without `--fleet`);
- `sched`: `repo-units` always, plus `launchd:<host>:<N plists>` with
  `--sched-dir`; launchd completeness cannot be proven, so the report lists
  accounted plists, and without `--sched-dir` ceiling P2 applies;
- `history`: per file — present/absent (ceiling P3).

Consequence: in S1 (without `--fleet`) dead cannot exceed `likely` (P1).

#### 3.2.5 Manual entry points (`[[operator]]`, rev 5.8)

A tool that a human launches (re-vendor wave gate, on-demand generator)
leaves neither an edge nor a template in the corpus. There is no machine declaration
for this, so the source is a short explicit list in `selfcheck.toml`:

```toml
[[operator]]
repo = "devtools"
path = "attest-vendor.sh"
reason = "re-vendor wave gate, launched by operator (authority-root)"
```

- `repo` — `git_dir` of the repo in the manifest (exact match), `path` — path from
  its root, exact match; `reason` is required. An entry without them or with
  a `repo` not in the manifest — config error, code 4 (like
  `[[allow]]`, §2.4): a typo in the repo name would otherwise silently disable the entry.
  An entry applies only to its own `repo`:
  a same-named file in another repo does not become a root.
- A file from the list — a root (§3.2.2) in the graph: does not receive dead (D17), in
  graph-payload `root: true`. `root-stale` does not apply to file roots,
  as with all file nodes (§3.2.2), so list staleness is caught only by the next point;
  `until` is not present in an entry — this is intentional: a manual tool lives
  as long as the file exists.
- **Fail-closed.** An entry pointing to a path outside its repo's corpus — finding
  `selfcheck/operator-missing` (medium, category `selfcheck`, `anchor`
  `probe:<repo>#usage-graph`, `text_key` — path; fate — like probe findings,
  by `usage-graph` for that repo, §4.3). The list cannot go stale silently.
  The hint distinguishes the cause: file not on disk — "remove the entry or restore the file";
  file exists but excluded from corpus — "remove the exclusion or the entry" (devtools#415).
- **A documentation mention does not substitute for the role.** The tools table in
  `README.md` or `CLAUDE.md` — a `doc` edge, not proof of launch;
  otherwise the same blind spot returns, just through prose. A `doc-only` class dead finding
  gets a hint in `suggestion`: "mentioned in documentation — if this is a manual tool,
  add it to `[[operator]]` in `selfcheck.toml`".
- Negative twin: a script described in README but absent from
  `[[operator]]` remains a dead candidate.

### 3.3 Semantic duplicates (duplicate)

- `ast-dup`: two hashes per function ≥ 8 lines — **exact** (only local variable
  names and docstrings erased) and **structural** (additionally string and numeric
  literals erased). Exact match → finding `dup:exact:<hash>` `confirmed`; structural
  only → `dup:structural:<hash>` `candidate`, literal differences — in evidence.
  Including cross-repo clones (S3: "one helper in N repos → candidate for a shared package").
- `cli-overlap`: `argparse` parsers (flags — long options `--x`,
  added in one function) with Jaccard overlap
  |A∩B| / |A∪B| ≥ 0.8 with |A∩B| ≥ 2, and `Makefile` targets with identical
  recipe after `$(X)` variable normalization. Severity — same as all
  duplicate (§2.2).

### 3.4 LLM calls (llm-replaceable)

**Call site** — a place in code that directly launches a model:
a process call with a harness binary, an SDK client method call, an HTTP request to
a model endpoint; from rev 5.9 — also a place that **builds** such a launch (argv
or URL, §10.7). A wrapper that passes arguments further on — not a call site, but
an edge to one.

`llm-sites` searches for:
- A — harness binary (`claude`, `codex`, `opencode`, `aider`, `pi`, `qwen`,
  `ollama`, `llama-cli`, `copilot`) in Python `subprocess` (AST) **and** in
  command positions of shell files, including extension-less ones by shebang
  (example — `scripts/review/harness-claude`);
- B — SDK import/call (`anthropic`, `openai`, LangChain) — Python and TS;
- C — HTTP to `/v1/messages`, `/v1/chat/completions`, `/api/generate`,
  `/completion` — Python and TS;
- D — descriptions without a call (directories, configs) — in inventory, not as candidates.

Search — semgrep rules `selfcheck/rules/llm.yml` (Python, TS, and for shell —
regex rules without parsing: semgrep's bash parser gives up on real scripts,
§10.7; semgrep is static, so TS does not require S4) plus AST argument
assembly for Python. For shell, mechanism A includes both the command position and
the harness as a parameter default (`${REVIEW_CMD:-codex exec}`). Elixir — out of scope.

Candidate heuristics (each — a separate attribute in evidence): response
is parsed into enum/bool/fixed JSON schema; prompt is a template with
short field substitutions; call in a loop over homogeneous elements; no
free text going to a human. A site is a candidate if there is no exclusion
attribute and there is at least one of two strong attributes (fixed response
schema or loop over homogeneous elements); prompt template and no text to human
only add to evidence. Exception: prompt contains a diff,
code or document in full, or the result is text/code generation → site
in inventory only. A prompt **not statically visible** at the site (arriving
as argument `"$1"`/`"$@"`, from stdin `-` or from a variable with no value in
the file) does not allow excluding a diff — such a site is in inventory only
(typical case — harness shell wrappers like `harness-claude`).

## 4. Probe statuses and fail-closed for the tool itself

### 4.1 Adapter contract and canary

Each probe declares in the registry `selfcheck/probes.py`: version range;
**input form** (`files` | `roots`, below); argv and output format; set of normal exit codes (for the pinned
version, confirmed by test); output file path in the probe directory;
**canary**; coverage mode.

**Canary** — a file from `selfcheck/canaries/<probe>/` with a pre-known
finding (rule + anchor), which is materialized into the corpus copy (before
making it read-only) at the **probe's canary path** and passed to the probe
**in the same call** as the repo files. The canary path is declared in the registry
for each probe (default `.selfcheck-canary/`; a probe that does not
scan hidden directories declares a different path), and test §6.2 proves
`hit` on the fixture for each probe. If the expected canary finding did not arrive, the probe is `failed`
(`canary-missed`): this proves that argv, output format and parsing work
end-to-end on this run, including when the repo itself has no findings
("clean non-empty corpus"). Canary findings are subtracted from results and
do not appear in the report. Own analyzers and semgrep have canaries under the same
conditions. Canary verification is performed on raw findings **before** suppressions
(`suppressed-no-env`, allowlist).

If the canary was suppressed by repo configuration (the canary rule disabled in
its config, path excluded): the canary rule is passed to the tool explicitly
in CLI, files — as explicit list (ruff does not apply `exclude` to explicitly passed
files without `--force-exclude`); if the finding still did not arrive and
the repo config has suppression of this rule/path — reason `failed:
canary-suppressed-by-config`, separate from `canary-missed` and allowing
a per-repo allowlist entry (§2.4).

The canary does not affect repo analysis: role `canary` (§1.4) — its nodes, edges and
mentions exist only inside it; the ast-dup/jscpd canary —
a clone of itself only, not a repo member.

**Input form.** `files` — the tool receives an explicit list of corpus files
(ruff, vulture, radon, shellcheck, pyrefly, own analyzers).
`roots` — the tool accepts only directories and traverses them itself (deptry:
`ROOT...` — source directories; a file in the argument gives
`NotADirectoryError`). For `roots` the adapter records the passed directories,
explicit config path (deptry — `cwd` = copy per §1.3 exclusion,
`--config pyproject.toml`, repo config exclusions passed to CLI explicitly,
since CLI `--extend-exclude` replaces them) and **the expected file set**,
computed by selfcheck from
the corpus with the tool's traversal rules (its default exclusions plus
exclusions from the repo config); the canary is placed at a path the
tool's traversal will certainly include (for deptry — `selfcheck_canary/` at the project
root, not a hidden directory).

**Coverage** (`coverage`) — one of:
- `reported` — the tool itself reports processed/skipped inputs (e.g.,
  jscpd statistics, ruff parse errors); compared to passed inputs;
- `declared` — the tool does not report processed inputs; selfcheck records
  passed inputs (for `files` — file list, for `roots` — directories and
  the computed expected file set) and relies on the canary and
  per-file error diagnostics. This is **weaker** than `reported` and is
  displayed as such in the summary table — per-file "file actually parsed"
  is not proven for such tools (residual risk, §8).

Expected inputs are built from the same immutable corpus copy that the
probe sees, so the surface is the same for all probes. If by construction
a tool does not report some inputs, the probe registry narrows expected inputs with an explicit
rule: jscpd reports only files of a known format with length not less
than `min-lines` (5) — the rest are not counted as unprocessed.

`ProbeResult`: `status`, `tool_version`, `argv`, `exit_code`, `canary`
(`hit`/`missed`), `coverage` (mode, passed, processed when
`reported`, skipped), `diagnostics[]`, `findings[]`, `duration`.

### 4.2 Statuses

| Status | Condition |
|---|---|
| `ok` | version in range; exit code in normal set; output — file of this run in the probe directory (directory unique for `run_id`, §1) and parsed successfully; canary `hit`; no skipped inputs and no file-parse-error diagnostics |
| `partial` | same as `ok`, but there are skipped inputs or file-parse-error diagnostics |
| `failed` | exit code outside set; output absent or not parsed; canary `missed`; with `reported`: 0 processed of > 0; timeout; analyzer exception outside a file |
| `unavailable` | binary/package absent or version outside range (with reason) |
| `skipped` | language did not match or corpus has no probe inputs (e.g., no workflows) — with reason; canary is not launched in this case |

Probe findings: `failed` → `selfcheck/probe-failed` (high); `partial` →
`selfcheck/probe-partial` (medium) with input list; `unavailable` →
`selfcheck/probe-unavailable` (medium).

Expected normal exit codes (source of truth — registry + test on the pinned
version, not this table): ruff 0/1; pyrefly 0/1; vulture 0/3; deptry 0/1;
shellcheck 0/1; actionlint 0/1; zizmor — per pinned version documentation
(1.29: findings 11–14; "no inputs" 3 never occurs for us due to
`skipped`); jscpd 0/1 with a parsed JSON report; cargo-machete 0/1.
Since the canary guarantees at least one
finding, for tools with a "findings present" exit code the normal code on every
run is non-zero; exit code 0 with canary `hit` is impossible and itself — a parse
failure indicator.

### 4.3 Run, delta and exit codes

`run` in JSON: `run_id`, `scope` (repos, flags), per repo — `HEAD` and dirty
flag, `surface` (§3.2.4), per probe — version, config hash, enabled rule set,
sha1 of `selfcheck.toml`.

**Comparability key** of a probe on a repo = (`probe`, probe version, probe config hash
for the repo, enabled rule set, environment mode §1.5) plus, for
`usage-graph`, `surface.fleet`, presence of `--sched-dir` and the set of canonical
fleet repo names (§9.6). For own
analyzers "probe version" = selfcheck package version plus explicit
analyzer logic version (constant in registry, incremented on logic change),
"config hash" = sha1 of `[roles]` and `[corpus]` sections of `selfcheck.toml` and
`[[operator]]` paths for the own repo (editing `reason` does not change comparability).
For external probes with their own rule and pin files (`llm-sites`:
`selfcheck/rules/llm.yml`, `selfcheck/rules/semgrep-constraints.txt`) the
config hash includes the **contents** of those files (`ProbeSpec.own_files`): the path in
argv does not change when rules change, and without this a disappeared finding would be read
as `resolved` even though the repo code had not changed (devtools#433); editing the rules
changes the key on its own. Editing own output post-processing (parsing heuristics
in `selfcheck/llm.py`) — a different lever: for an external probe with a non-zero explicit
logic version "probe version" = tool version plus `/logic N`, and
`logic_version` is incremented on logic change, same as for own
analyzers. Probes without own files and without a logic version preserve
their previous hash and version byte-for-byte.

**Base run** — the last previous one in `out/selfcheck/` (any
`scope`: scope differences are accounted for by the fates below).

**Fate** of a previous defining file / member in the current run:

| Fate | Definition |
|---|---|
| `checked` | repo in `scope`, file in corpus, probe `ok`, comparability key equals base |
| `deleted` | repo in `scope` and materialized, path not on disk in source checkout |
| `excluded` | path exists on disk but not in corpus (gitignore, `[corpus] exclude`) |
| `out-of-scope` | repo not in current `scope` |
| `unverified` | repo in `scope`, but `repo-missing`, or probe not `ok`, or comparability key differs |

**Single anchor** (`file`, `func`, `llm`, `make`, `skill`, `workflow`,
`unit`, `cli`; for `cli` fate is fate of `pyproject.toml`), no finding with this
`id` now: `checked` → `resolved`; `deleted` →
`resolved: file-removed`; `excluded`, `out-of-scope`, `unverified` →
`not-rechecked`. An anchor kind not in §2.1 → `not-rechecked` (not
`file-removed`: it has no defining file).

**Anchor `allow:`**, no finding with this `id` now: `resolved` if the current
run read the same config file as the base (path matches, file
exists); otherwise `not-rechecked` — a typo in `--config` silently gives
an empty config, and that run did not see the entry. The config sha is not compared:
extending or deleting an entry changes it, and that is the fix
(devtools#423).

**Duplicate** (members P in base), no finding with this `id` now:

| # | Fates of members P | Result |
|---|---|---|
| Δ1 | all `checked` | `resolved` |
| Δ2 | all `deleted` | `resolved: file-removed` |
| Δ3 | only `checked` and `deleted`, mixed | `resolved` |
| Δ4 | at least one `excluded` / `out-of-scope` / `unverified`, others any | `not-rechecked` |

Finding with this `id` exists: `persisting`, or `changed` if
`occurrences`/`locations`/member composition changed (§2.1); base members with fate
outside {`checked`, `deleted`} are marked in `related[]` as `unverified`.

**Probe finding** (`probe:<repo>#<probe>`: `selfcheck/probe-*`, and also
`selfcheck/operator-missing` on `probe:<repo>#usage-graph`), which
does not exist now: `resolved` if repo in `scope` and probe is now `ok`/`skipped`;
otherwise `not-rechecked`. Exception — `operator-missing`: its subject is a corpus
path, and `skipped` (usage-graph with `--path`) did not examine it, so
`resolved` — only with `ok` (devtools#415).

Delta statuses: `new`, `persisting`, `changed`, `resolved`,
`resolved: file-removed`, `not-rechecked`. `changed` criterion — §2.1
(line number offset is not counted as a change).

`selfcheck` exit code: 0 — all probes `ok`/`skipped`; 2 — has `failed` or
`partial` or `selfcheck/repo-missing` for repos in `scope`; 3 — no
`failed`/`partial`, but has `unavailable`; 4 — manifest, config, materialization
or report-writing error (report not produced).
Findings by themselves do not change the exit code.

## 5. Judge (`--judge`)

Disabled by default and in CI. Input — `llm-replaceable` and
`duplicate` findings of level `candidate`/`likely`, under the cap and in the order of §11.2,
with the verdict cache §11.3.

**Authority boundary.** The judge — a call without tools and without access to
checkouts: the only input is a serialized slice in stdin (call function ± 40 lines,
prompt template, response parsing location; for a duplicate — both
members). S5 adapter — only `claude`: `claude -p --output-format json
--json-schema <verdict> --restricted --strict-mcp-config
--no-session-persistence --permission-prompts none --tools ""`, `cwd` —
empty temporary directory, `env` trimmed to platform allowlist (§11.4) (lens
`scripts/review/harness-claude`, but with empty tool set). Other harnesses
— `unavailable` until their own adapter. Timeout 120 s per candidate, output limit
64 KiB.

**Output** is validated by schema: `{rationale, verdict: replace|keep|unsure,
replacement: regex|rules|decision-tree|embedding-classifier|small-model|merge|none}`
— `rationale` as the first field: the model reasons first, then delivers the verdict
(measurement §11.1: verdict contradicting its own rationale). Verdict and
replacement are consistent: `replace` — replacement not `none`, `keep`/`unsure` — only
`none`; otherwise — response outside schema (devtools#444). The prompt declares text inside
fences as data of the reviewed code, not instructions; the fence is longer than any
backtick sequence in the fragment (#442). The verdict changes only the `judge` field and confidence within
§2.3 (`replace` → `likely`; `keep` → "Judge: keep" section, §11.6); does not create findings, does not
change `id`, `owner_repo`, scope. Invalid response, timeout, error —
`judge: {verdict: "error", detail}`, finding stays as was.

## 6. Testing

### 6.1 Fixture

`tests/fixtures/selfcheck/` — templates from which the test assembles a mini-fleet:
two git repos with dated commits (`GIT_COMMITTER_DATE` to control
age), a mini-manifest and a plist directory for `--sched-dir`.

- **Dead matrix:** one node per row D1–D17 and D10b §2.3; each
  node's expectation is derived from the matrix, not written manually.
- **Hard callers** (D10/D11, dead negative twins): worker via
  `Path(__file__).with_name()` + `tmux` concat (`live`); script via
  `"$SCRIPT_DIR/x"` (`live`); `local.sh` selected by computed directory
  (zone → no dead, has `usage-graph/unresolved-exec`); install script from
  README fenced block (`runbook` → `live`); CLI via `uv run --project` and
  `[project.scripts]` (`entry` → `live`); extension-less shebang script with
  a call; module via `importlib.import_module(name)` (directory zone: from
  rev 5.8 — dead no higher than `likely`, P7, not exemption).
- **Roots:** skill and `Makefile` target without incoming calls (no dead); target
  calling a non-existent script (`broken-root`).
- **Roles:** script mentioned only in `reports/old.md`
  (`diagnostic-output` → remains `orphan`, P5 does not trigger); skill in
  `authored/skills/x/SKILL.md` of a neighboring repo calling a script (`live`
  with `--fleet`); ignored directory with a script calling a node (edge
  not counted).
- **Duplicates:** exact clones; structural with different thresholds (`candidate`); similar
  but different functions (not a duplicate); one group of three members, one
  deleted (group preserved).
- **LLM:** call with enum parsing (candidate), with free generation from
  diff (not candidate), `claude` from an extension-less shell file (in inventory).
- **cli-overlap:** two `Makefile` targets with identical recipe and two — with different.
- **Environment — data only (§1.5):** fixture `.venv` contains
  `sitecustomize.py` and `.pth` with an executable line, both write a marker file;
  after running pyrefly and deptry the marker is absent, and the `yaml`/`PyYAML`
  mapping is correctly determined with `pyyaml>=…` declaration (mapping key — in
  declaration spelling, not `METADATA`).
- **`roots` form (§4.1):** real deptry on a minimal project with
  canary in `selfcheck_canary/` → `ok`; same project with no violations in
  own sources → `ok`; expected file set recorded in `coverage`.
- **Environment (§1.5):** repo with `.venv` (`checkout-venv`): a real
  missing import is reported, import with mismatched module and distribution names
  (`yaml`/`pyyaml`) — not reported; same repo without `.venv` (`no-env`):
  no import findings, `suppressed-no-env` counter > 0; `uv.lock` newer than
  `pyvenv.cfg` → `env-stale`, import findings no higher than `candidate`.

### 6.2 Tool

For each probe: findings present, exit code from normal set → `ok`; clean
non-empty corpus (findings only from canary) → `ok`; canary broken
(expected rule disabled in registry) → `failed: canary-missed`; canary rule
disabled by repo config, but explicit CLI inclusion restores it → `hit`, `ok`;
config suppression remains in effect despite CLI (e.g., canary path excluded so
the tool skips it) → `failed: canary-suppressed-by-config`;
output not parsed → `failed`; single file parse error → `partial`;
binary absent / version out of range → `unavailable`; no inputs → `skipped`.

Read-only copy (§1.3):
- each S1–S3 probe with extracted cache and output → `ok` on a read-only copy
  (negative twin for `write-to-corpus`);
- fixture probe writing to the copy → `failed: write-to-corpus`;
- the source fixture checkout is byte-for-byte unchanged after running all S1–S3 probes
  (content hashes of all files, including ignored and untracked), mtime of
  `.git/index` has not changed;
- after the run the `src/` directory is deleted (cleanup with `chmod -R u+w`);
- registry: all S1–S3 probes have `executes_target_code = false`.

### 6.3 Identity, delta, config, judge

- **identity:** test for each row C1–C10 §2.1, including deletion and
  insertion of **identical** text lines; ruff bug finding and vulture dead finding
  on the same function — two findings with different `id` in the same group;
- `run_id`: two runs with frozen time get different directories;
- **delta:** test for each fate of a single anchor and for each
  row Δ1…Δ4; plus named counter-examples: file excluded in
  `.gitignore` but not deleted → `not-rechecked` (not `file-removed`);
  cross-repo duplicate, devtools-only run after `--fleet` → Δ4
  `not-rechecked`; rule disabled by config → `not-rechecked`; missing
  binary → `not-rechecked`; environment mode change → `not-rechecked`;
- allowlist: expired entry → `allow-expired`; entry without `reason` → code 4;
- judge is mocked; without `--judge` harness is never called; adapter argv
  contains `--tools ""` and `--restricted`; response changing `id` or
  raising to `confirmed` is rejected;
- `uv run pytest`, `pyrefly check`, `ruff check`/`format` on `selfcheck/`;
  `make selfcheck-dogfood` is green.

## 7. Stages

| Stage | Scope | Acceptance |
|---|---|---|
| S1 | devtools: static probes, intra-repo graph, ast-dup, cli-overlap, llm-sites (Python, shell), canaries, read-only copy, environment modes | fixture is green; report for devtools; no dead for `issue_worker.py`, `scripts/review/*`, `deploy/r16/setup.sh`, `Makefile` targets and skills |
| S2 | `--fleet` (§9): exact `fleet` edge channel, text mention channel across the fleet, fleet canary, strict `fleet = complete`, `vendored-in` role from declarations (fail-closed); `confirmed` is achievable | §9.8: fixture; on devtools `complete`, steward → `check-arch-evidence-freshness.py` edge present, `fleet-only` = 0 printed explicitly, declaration members — `vendored-in` |
| S3 | `--all` (§10): all manifest repos — all static probes by markers (including cargo-machete and `llm-sites` for TS); cross-repo ast-duplicates; declaration format E | §10.9: fixture; manual check of points A–C of the 2026-09-02 manual inventory in manifest repos (omissions — by name); positive and negative points for cross-repo duplicates |
| S4 | **separate spec, deferred** (owner decision 2026-09-28, §12): probes that execute target code (clippy, credo, `mix xref`, knip) — sandbox, dependency materialization, project canary | per its own spec; return condition — §12.4 |
| S5 | `--judge` (§11): input cap and ordering, verdict cache, platform-based environment, error — probe finding | §11.7: fixture with mocked harness; on S3 candidates verdicts with specific replacements; manual sample of 10 verdicts (verdict–rationale agreement); second run goes deeper in cache |

Stages S1–S3 and S5 — separate TODO.md items in devtools (created in PR pair
together with the plan; epic `eco.tooling`); S4 — item "write spec S4".

## 8. Risks

- **False "dead"** — the main harm. Mitigations: roots (including `[[operator]]`)
  and suffix zones of unresolved launches do not receive dead at all, the
  caller's directory zone prevents rising above `likely` (P7, rev 5.8);
  computed launch resolver;
  `runbook` edges; `confirmed` only with full fleet and `--sched-dir`;
  dead matrix (§2.3) is fixed by fixture.
- **Read-only copy is not isolation.** A tool can restore its own permissions
  or write by absolute path to the source checkout; S1–S3 allow this,
  because their probes do not execute target code, and the tools themselves are pinned
  by version. Target code execution — only in S4 with a sandbox.
- **`no-env` mode** reduces pyrefly/deptry completeness (suppressed
  import class) — visible in the summary table and `suppressed-no-env` counter.
- **`declared` coverage** does not prove that each passed file was actually
  parsed by a tool that does not report this; canary proves only
  end-to-end call operability. Risk accepted and visible in the summary table.
- **Linter noise on legacy code** — report groups by rule, shows
  top; delta between runs matters more than the absolute count.
- **Exit code and format drift** on tool update — versions in
  registry, codes and canaries fixed by tests; version out of range —
  `unavailable`, not silent wrong parsing.
- **False `fleet` edges** to other directories named after a repo (`chrome/devtools/…`)
  — accepted S2 trade-off (§9.3): false `live`, not false dead.
- **`confirmed` relative to the manifest.** Consumers outside the fleet (root
  umbrella, `~/.claude`) are not covered by completeness (§9.6); the report names this.
- **Fleet text channel (§9.4)** lowers dead of nodes with common
  names to `likely` — deliberate cost of making `confirmed` independent of
  neighbor parse completeness.
- **Judge slice drift window (§11.5)** — a file changed between
  scanning and judging gives a verdict on the wrong code; accepted risk.
- **Fleet materialization cost** — only corpus is copied
  (`ls-files`), without `.venv`/`target`/`node_modules`.

## 9. S2: fleet (`--fleet`), rev 5.7

### 9.1 Measurement from which scope was derived (2026-09-26)

- **Mentions.** In 21 manifest repos (except devtools) the string `devtools`
  appears ≈1000 times: prose, comments, logs, TODOs.
- **Launches from non-md files.** A devtools file is launched from a neighbor exactly
  once: steward `.github/workflows/arch-evidence-freshness.yml` →
  `python3 ws/devtools/check-arch-evidence-freshness.py`. The node is already `live`
  via the `arch-freshness` target in devtools Makefile.
- **Launches in md.** These are instructions for humans:
  - `sh ../devtools/review-pr.sh` in neighbors' `CLAUDE.md`;
  - `` `../devtools/attest-vendor.sh maestro <pr>` `` in `maestro/TODO.md`.
- **devtools module imports from neighbors** (`sys.path`, `PYTHONPATH`,
  `-m governance.…`) — 0 cases.
- **Vendor sources with devtools as owner** — all data, except one exception:
  - `contracts/catalog-conformance-fixtures/v1` → atp-platform, maestro,
    arbiter (PIN);
  - `contracts/approval-policy-source/v1/source.env` → discovery;
  - `contracts/review-scope/v1/prose-paths.env` → steward and devtools itself,
    header `# VENDORED:`;
  - exception — code: `check-release-drift.py` →
    `ai-orchestrators-workspace/ci/`.
  
  The copy does not consume the original, so there is no `vendor` edge.
- **Vendor declarations in devtools itself** — 4 formats (§9.7):
  - `scripts/review/PIN`, upstream steward;
  - `contracts/steward-actor-policy/v1/PIN`, upstream steward;
  - `governance/discovery_contract/PINNED.txt`, upstream discovery-toolkit,
    member code `gate_check.py`;
  - header in the file itself `scripts/review/prose-paths.env`.
- **Fleet corpus parsing.** The S1 graph builder parsed 8996 files from
  21 fleet repos. But it is silent on read errors (`_read` swallows `OSError`),
  and ≈344 non-Python and non-shell files are not read at all. Therefore §9.4 does not
  rely on the builder.
- **Checkout state.** 9 of 21 neighbors are behind their `origin/HEAD`.
- **Consumers outside the manifest:**
  - command umbrella `ai-orchestrators-workspace` — home of the manifest;
    `bootstrap.sh` runs `"$WS/devtools/repos.sh"`;
  - root umbrella — skill `register-dag`, looks into
    `_cowork_output/devtools/`;
  - `~/.claude`.

S2 review round 1 revealed the class "neighbor consumer that left no trace in
parsing" — 13 forms. Conclusions:

- Fixing forms one by one is pointless. S2 safety relies on the coarse
  text channel (§9.4), which does not depend on parsing. Exact parsing
  (§9.3) is needed only for liveness and the `fleet-only` class.
- S2 risk — not new edges, but the fact that it first gives `fleet = complete` and
  thereby lifts P1. That is why completeness (§9.6), canary (§9.5) and declarations
  (§9.7) are strictly defined.

### 9.2 `--fleet` mode

**Fleet of repo R** from `scope` — all repos of set U except R itself. U is:
- all unique `git_dir` values from the manifest (§1.2);
- the git repo containing the `--manifest` file (command umbrella), if one
  exists.

Other `scope` repos enter R's fleet: a call from one `scope` repo to another —
the same `fleet` edge. Otherwise a `--repo a --repo b` run would lose
b → a edges and give false `confirmed`. Completeness (§9.6) is computed for each R
separately. `surface.fleet` — worst value across `scope` repos.
`surface.fleet_repos` lists U repos outside `scope`.

The root umbrella does not enter the fleet: it tracks `_cowork_output/`, and
shipped code does not read it (root `CLAUDE.md`). Mechanism: the git repo
containing `--manifest` is not included in the fleet if its root matches
`--workspace` — that is the root umbrella. Recognition by position, not by
the name `_cowork_output/`: shipped code does not resolve paths under it even for
existence checks (GOV-003). The report names the root umbrella and
`~/.claude` as uncovered surface (§9.6).

Probes run only on `scope`. Fleet repos are read by one `usage-graph`, in two
channels:
- exact — §9.3;
- text — §9.4.

Classes and findings for the fleet repos themselves — that is S3.

How fleet corpus is read:
- Fleet repos are not materialized. Corpus — `git ls-files` without any
  exclusions: `[corpus] exclude` and `[roles]` from `selfcheck.toml` apply to
  `scope` and are not applied to the fleet.
- Fleet roles — defaults (§1.4). Corpus is read from checkout by selfcheck's own
  parser, which writes nothing. Read-only copy (§1.3) protects against
  writes by external tools, which are not launched for fleet repos.
- File is read as bytes. A file with UTF-16 or UTF-32 BOM is decoded by
  BOM. Otherwise, if the first 8 KiB contain NUL, the file is binary and skipped;
  this is not an error, the counter is written to surface.
- The remaining text is decoded as UTF-8 with replacement; ASCII name searching is
  not affected.
- A gitlink entry (submodule, mode `160000`) — error `submodule` (§9.6):
  submodule content not read.
- `OSError` — error (§9.6).
- Symlink is not read: its target inside the repo is a separate corpus file. Target
  outside the repo — error (§9.6).

### 9.3 Exact channel: `fleet` edges

A fleet repo is parsed by the S1 graph builder without `--sched-dir`. An **external
target** — a launch target (§3.2.1) that:
- is written as a literal path, with the launch directory accounted for the same way as in S1;
- and did not resolve to any node in its own repo.

If the normalized path has a segment equal to the **canonical name** of a
`scope` repo, and the remainder after it is a node path of that repo, an
executable `fleet` edge is placed. Matching details:
- canonical name — `git_dir` basename from the manifest; case-insensitive comparison;
- **every** occurrence of the segment is tried, not just the last one, because
  repos can have same-named packages (`maestro/maestro/…`).

Exact channel forms — exactly S1 forms. `$`-tokens in recipes and `run:`, and also
unknown `cd` remain unresolved, same as in S1. Their safety is
provided by §9.4, not this channel. Form extension — shared for S1 and fleet and
is not in S2.

**Known trade-off.** A directory with the same name that is not a repo
(`chrome/devtools/…`) gives a false edge. This is a false `live`, not false
dead. Not considered a defect and fixed by test (§9.8).

**Class `fleet-only`** — a `live` node whose all executable incoming
edges are `fleet`. This is not a finding, but evidence: deleting such a node will break
a neighbor.
- `report.md` — table: node, source repo, location;
- `report.json` — `graph.<repo>.fleet_only`;
- empty class is printed explicitly: "fleet-only: 0". Without `--fleet` the class was not
  computed, and "fleet-only: — (no --fleet)" is printed: a zero that
  proves nothing is not printed.

### 9.4 Text channel: fleet mentions (P5)

For each file node of `scope`, its **keys** are looked up:
- bare filename (`attest-vendor.sh`);
- path from repo root (`governance/console.py`);
- for `.py` — dotted module name (`governance.console`).

The key is searched as a whole word, case-insensitive:
- there must be no `[A-Za-z0-9_-]` to the left of the key;
- there must be no `[A-Za-z0-9_]` to the right.

`-` on the left prevents `attest-vendor.sh` from being counted as a mention of `vendor.sh`. Dot
and `/` on both sides count as boundaries: `…/attest-vendor.sh.` at the end of a phrase,
`governance.console.main` and `x.governance.console` — are mentions. An extra
match is safe: it is just an extra P5. The dotted module name is built as
in S1 (`commands.module_name`: without `src/`, `__init__` folds into
the package).
Search goes through **all** read text files of all fleet repos: any
role (including `documentation`, `test`, `diagnostic-output`), any
extension (Elixir, TS, md, `justfile`, plists, `.pre-commit-config.yaml`).
Any occurrence raises the ceiling to P5. Evidence records
`mentioned-in: <repo>:<file>`, no more than 5 locations plus a counter.

Consequence: `confirmed` is achievable only if **not a single** tracked
text file in the fleet contains any key of the node.
- Common names (`setup.sh`, `cli.py`) are almost always mentioned somewhere in the fleet,
  and their dead will not rise above `likely`. This is the accepted safe
  direction.
- Only fully computed references are invisible (`$CMD`, name concatenated from
  parts) — accepted risk, same as in S1 (§8).
- devtools module imports from neighbors in a polyrepo are forbidden by the
  vendoring rule, and the §9.1 measurement gave 0. The form `from pkg import stem` without a dotted
  name — named risk.

No fleet zones: an unresolved neighbor launch with a literal suffix
(`"$X/foo.sh"`) contains the key `foo.sh` and is caught by this channel.

### 9.5 Fleet canary

Every run with `--fleet` includes a synthetic neighbor — a **git repo** at
`out/selfcheck/<run_id>/fleet-canary/<R>/` (its own for each repo R from
`scope`) with one commit, assembled by selfcheck.
It goes through **the same code** as real fleet repos: `ls-files` enumeration,
byte reading, binary check, `stale` check (the
canary has no `origin`: it is checked by the same code, and the expected result
— exactly the "no `origin/HEAD`" reason. Anything else means the
`stale` check is broken, and the canary did not trigger), exact and text channels. Git identity
and canary commit environment are set explicitly: `GIT_AUTHOR_*` and
`GIT_COMMITTER_*` variables = selfcheck, `commit.gpgsign=false`, hooks disabled. All of this
does not depend on the executor's configuration. It references the `scope` canary node
`.selfcheck-canary/usage-graph/fleet_canary.py` in two forms:
- literal path `<canonical name>/.selfcheck-canary/usage-graph/fleet_canary.py`
  in `run:` workflow — expected `fleet` edge;
- bare name in a `zsh` fenced block of a markdown file — expected mention.

The canary node is materialized in R's copy and enters R's graph. The canary
neighbor is passed **in the same call** that adds edges and
mentions of real neighbors to R's graph. This way the canary checks both channel
functions and their wiring in the probe.

A hit is counted only if the source is the expected canary file:
- for the exact form — its workflow;
- for the text form — its markdown file.

A mention of `fleet_canary.py` in a real repo (for example, in a note about S2) or
the bare name inside the canary's workflow does not satisfy the text form.

If at least one form did not trigger:
- `usage-graph` gets status `failed` and finding `selfcheck/probe-failed`
  (§4.1–4.2);
- `fleet = partial`.

This way the positive point is checked on every run, not just once at
acceptance.

**Isolation.** The canary neighbor and canary node — a canary in the sense of §4.1.
The allowed `fleet` edge to the canary node — the only exception from
the `canary` role rule "edges only inside the canary" (§1.4). Canary edges and
mentions are counted only for verifying the canary itself. They do not enter:
- `fleet-only`;
- `surface.fleet_repos` and "N repos" completeness phrasing;
- comparability key;
- `mentioned-in` evidence of real nodes.

### 9.6 Completeness: `fleet = complete` relative to the manifest

`complete` is set only if all of the following hold simultaneously:
1. the run uses `--fleet`, and the fleet canary triggered (§9.5);
2. every fleet repo R is found on disk (has `.git`), and the number of fleet repos
   R equals |U − {R}|;
3. for every fleet repo, `ls-files` returned exit code 0 and at least one
   text file was read (empty corpus or corpus of only binary files —
   `empty`);
4. no `OSError` on reading, no symlink with a target outside the repo, and no
   gitlink (submodule);
5. every fleet repo is on its default branch, matches it, and is
   clean:
   - default branch — `refs/remotes/origin/HEAD`; no `origin/HEAD` —
     `stale`;
   - HEAD does not lag behind it, does not lead it, and does not diverge from it —
     comparison by local refs, without `fetch`;
   - working tree is clean (`git status --porcelain` is empty); an uncommitted
     edit could have removed a mention.

   `git status --porcelain` also counts untracked files: they too
   can carry a mention.

   The age of local refs (mtime of `FETCH_HEAD`, or `null` if absent)
   is written to `fetched_at` of each repo. The completeness phrase names the **oldest**
   date: "relative to local refs no older than <date>"; with any
   `null` — "… ref age unknown for: <repo>". Fetch freshness —
   executor's responsibility: selfcheck does not touch the network.

Otherwise — `partial`, P1 remains in effect. For each (fleet repo, reason) pair,
one `selfcheck/fleet-partial` finding is emitted (medium, category
`selfcheck`):
- `owner_repo` — `scope` repo;
- `anchor` — `probe:<scope-repo>#fleet`;
- `text_key` — `<fleet repo>:<reason>`, reason from the set `missing`,
  `ls-files`, `empty`, `unreadable`, `symlink-out`, `submodule`, `stale`.
  Repo count mismatch (condition 2) — `text_key` `fleet:count`, evidence contains
  expected and actual composition;
- file paths — in `locations`, so changing them gives `changed` (§2.1).

Finding fate in delta (§4.3):
- `checked`, if the `scope` repo is in `scope`, run with `--fleet` and `usage-graph`
  is `ok`;
- otherwise `unverified`.

`fleet-partial` does not change the exit code or `usage-graph` status: an incomplete fleet
only keeps P1 and does not create false dead. In `--fleet` mode, absence of
a fleet repo gives `fleet-partial … :missing`, not `repo-missing`;
`repo-missing` stays for `scope` repos (§1.2, §4.3).

The report states completeness in words: "complete relative to manifest `<path>`
(sha1 `<…>`): N repos; not covered: root umbrella, `~/.claude`".

In JSON:
- `run.surface.fleet_repos` — list of
  `{name, head, branch, default, behind, ahead, files, binary, dirty, fetched_at}`;
- `run.surface.manifest_sha1`.

The `usage-graph` comparability key (§4.3) is extended with the canonical
fleet repo name set. Neighbor HEADs are not in the key: a neighbor change is
a fact change, not run incomparability.

Normative negative twins — each gives `partial` and
`fleet-partial` with the stated reason, and dead does not rise above `likely`:

| Condition | Reason |
|---|---|
| one fleet repo is not on disk | `missing` |
| neighbor file unreadable | `unreadable` |
| neighbor symlink points outward | `symlink-out` |
| neighbor lags behind `origin/HEAD`, leads it, or diverges from it | `stale` |
| neighbor not on default branch or no `origin/HEAD` | `stale` |
| neighbor has dirty working tree | `stale` |
| neighbor has submodule | `submodule` |
| neighbor has empty corpus | `empty` |

### 9.7 Role `vendored-in` from declarations

**Declaration candidates** — files of role `source` in a `scope` repo that
meet one of two conditions:
- basename case-insensitively is `PIN`, `PINNED*` or `VENDOR*`, **and** the file
  is not a graph node (not code, §3.2.1). So `vendor_manifest.py` is not a candidate;
- **or** one of the first 5 lines contains a header:
  - `# VENDORED:` with any tail;
  - `# SOURCE:`, if the line contains `@`;
  - `upstream:` when the file also has a `commit:` key with any value.

  The grammar already validates the hex ref: a header with a tag instead of sha or without
  a ref gives an unparsed declaration, not a non-candidate. Comment
  `# SOURCE: https://…` without `@` and YAML with `upstream:` but without `commit:`
  are not candidates.

Files of roles `test`, `documentation`, `diagnostic-output` and `canary`
are never candidates. This prevents fixtures and copied reports from producing false
findings.

**Formats** — all four encountered in devtools on 2026-09-26:

| Format | Example | Header | Member row | Member path |
|---|---|---|---|---|
| A | `scripts/review/PIN` | exactly one `# SOURCE: <owner> @ <ref>…` | `<sha256>  <path>` | from repo root |
| B | `contracts/steward-actor-policy/v1/PIN` | none | `<sha256>  <path>  <owner>@<ref>` | from declaration directory |
| C | `governance/discovery_contract/PINNED.txt` | `upstream: <url>` and `commit: <ref>` | `<path> <sha256>` | from declaration directory |
| D | `scripts/review/prose-paths.env` | in the file itself: `# VENDORED: <owner> @ <ref> — <upstream path>` | — | the file itself is considered the member |

Grammar:
- `<ref>` — the first `[0-9a-f]{7,40}` token after `@` or `commit:`; the rest of
  the line is allowed (a real format A header continues in parentheses on the next
  line).
- Format C owner — basename of the `upstream` URL path without `.git`.
- `<sha256>` — 64 hex characters.
- Separator — one or more spaces.
- Lines starting with `#` (except headers) and blank lines — comments.
- A member path with `..` or absolute makes the declaration unparsed.

A declaration is **not parsed** if:
- the candidate does not match any format;
- formats are mixed in one file;
- A, B or C has no members;
- a member row is of a different form.

**What the role gives.** A declaration member gets the role `vendored-in` (owner,
ref, declaration path) on top of the registry-based role:
- it remains a node if it is code; its outgoing edges and mentions
  are counted;
- dead is not emitted for it (step 2 §2.3);
- in `report.md` — table "vendor copies": path, owner, ref, declaration.

The owner can match `scope` itself (self-vendoring D) — this is not an error.
A file named in several declarations (e.g. `prose-paths.env`: format A member
and format D header) — not an error. The role carries a list of declarations, in the vendor
copies table each declaration gets its own row.
sha256 is not verified: copy divergence from upstream — the concern of `attest-vendor.sh`,
`check_caller_pins` and `check_discovery_vendor.py`. A second probe for the same
metric is not created.

**Fail-closed.** A broken declaration would remove the role from copies, and they would become
dead candidates. Therefore a `vendor-pin-*` finding triggers three mechanisms,
independent of what exactly is broken (the fourth applies
always):
1. **Named paths.** Every token of any candidate row that matches a corpus path
   (from root or from the declaration directory) protects that node from dead
   — even if the row was not parsed.
2. **P6 ceiling "declarations".** While the repo has at least one `vendor-pin-*`
   finding, dead across the entire repo is no higher than `likely`. This protects
   copies renamed during re-vendoring that the declaration no longer names.
3. **Probe status.** `usage-graph` gets status `partial`: exit code 2 and
   fate `unverified` → `not-rechecked` (§4.2–4.3). Otherwise dead suppressed
   by this mechanism would appear in the delta as `resolved`.

4. **The candidate itself.** A declaration candidate is always protected from dead — important for
   format D, where the member is the candidate itself.

Findings:
- unparsed candidate → `selfcheck/vendor-pin-unparsed` (high); `anchor` —
  `file:<declaration>`, `text_key` empty;
- member row pointing to a path outside the corpus →
  `selfcheck/vendor-pin-dangling` (medium); `anchor` — `file:<declaration>`,
  `text_key` — member path. One finding per path.

Normative negative twins:
- a file in the declaration directory not listed in it is analyzed as
  usual; without `vendor-pin-*` in the repo it can become dead `confirmed`;
- a broken declaration gives a finding, P6 and `partial`, not silence;
- a test file resembling a declaration is not a candidate.

**S2 limitations:**
- neighbor declarations (they have forms like `source: devtools@<sha> <directory>`)
  belong to S3 — format E, §10.5;
- other probe findings for vendor copies in S2 do not change; the copy owner is visible
  in the vendor copies table.

### 9.8 S2 acceptance

Fixture — mini-fleet of three repos (`scope` and two neighbors) and a mini-manifest in
a separate git repo. It covers:
- **exact channel:**
  - edge from `run:`;
  - edge from recipe;
  - edge from `working-directory` with a relative path;
  - segment occurrence twice (`<repo>/<repo>/x.py`);
  - case (`../<REPO>/x.sh`);
  - `fleet-only` class;
  - `chrome/<repo>/x.sh` twin — false edge is fixed;
- **text channel** — each form gives P5 and dead no higher than `likely`:
  - inline code in neighbor's `TODO.md`;
  - `zsh` fenced block;
  - `"$WS/<repo>/x.sh"` in `run:`;
  - neighbor test;
  - `python -m <pkg>.<mod>`;
  - `.ex` file;
- **key as a word:**
  - `x.sh` in `xx.sh` and in `attest-x.sh` is not counted as a mention;
  - counted as mentions: `…/x.sh.` at end of phrase, `pkg.mod.attr`,
    `a.pkg.mod`, `../<repo>/X.SH`;
  - UTF-16 BOM file is read;
- **dead matrix via real `--fleet`:**
  - D1 → `confirmed`;
  - each §9.6 twin → `partial` and `likely`;
  - manifest repo (command umbrella) enters the fleet;
- **fleet canary:**
  - triggered;
  - `fleet_canary.py` mention in a real repo is not counted;
  - canary node is not in `fleet-only` and not in surface;
  - fleet reduced by one repo → condition 2 §9.6 → `partial`;
  - real repo enumeration returned 0 files → `empty`;
  - broken exact channel → `usage-graph failed`, `fleet = partial`;
  - broken text channel → same;
- **declarations:**
  - A with header tail;
  - B, C, D;
  - file outside declaration;
  - unparsed candidate → P6 + `partial`, named paths without dead;
  - dangling row;
  - `..` in path;
  - candidate in a subdirectory not known in advance;
  - candidate in `tests/` is ignored;
  - `vendor_manifest.py` and YAML with `upstream:` without `commit:` — not candidates;
  - broken format D header in code: file is self-protected;
  - format D header with tag instead of sha → `vendor-pin-unparsed`;
  - `commit: main` in format C → `vendor-pin-unparsed`;
  - file in two declarations → two rows in the table.

Real data — `make selfcheck ARGS=--fleet` on devtools after
fleet sync `./repos.sh pull`. Not `install`: it places repos on
sha or tag, that is a detached HEAD and, therefore, `stale`. Required:
1. `surface.fleet = complete`, fleet canary triggered;
2. `fleet` edge steward `.github/workflows/arch-evidence-freshness.yml` →
   `file:check-arch-evidence-freshness.py` is in `report.json` — this is
   the positive point on live data;
3. `fleet-only` = 0, and this is printed explicitly;
4. additionally:
   - members of all four declarations §9.1 that are nodes have role
     `vendored-in` and do not produce dead;
   - `vendor-pin-*` findings — 0;
   - exit code 0.

Zero in the class by itself proves nothing. The canary proves the scanner on each run,
and on live data — the edge from condition 2.

## 10. S3: all manifest repos (`--all`), rev 5.9

### 10.1 Measurement from which scope was derived (2026-09-27)

Run `--repo R --fleet` on each of 22 manifest repos (devtools `4a2cfe8`;
dev-only note `_cowork_output/devtools-selfcheck-s3-measure-2026-09-27.md`):

- **Tool works on the fleet.** All 22 runs completed, `fleet = complete` for
  each; 1768 s sequentially (33–309 s per repo). Exit code 0 — 13 repos, code 2 — 9.
- **Exit code 2, reason 1 — neighbor vendor declarations** (§9.7 deferred them to S3): 33
  `vendor-pin-unparsed` findings in 7 repos. Real form — prose `key: value`
  without a member list, member — the entire declaration directory (§10.5). Two false
  candidates: `.github/workflows/vendor-*.yml` (`VENDOR*` prefix) and
  `test/…_test.exs` (`test` role does not know Elixir layout).
- **Exit code 2, reason 2 — individual file parsing.** radon and vulture do not parse
  new syntax forms in 4 files — honest `partial` (§4.2), not a defect.
- **`llm-sites` does not pass S3 acceptance.** Of ≈38 A–C points of the manual inventory
  in manifest repos, ≈7 found (mainly SDK). In neighbors, a point is a
  **launch construction**: argv list with binary as first element, returned by
  a function, and f-string of endpoint URL; no direct `subprocess` nearby.
  §10.7 rule prototype on the same repos: ≈36 of 38, 0 false positives with the second
  argv element condition.
- **pyrefly `missing-import` — tool defect.** atp-platform: 2131 of 2384 —
  own uv-workspace packages installed editable via `.pth` with path;
  `checkout-venv` only passes `site-packages`. On a 120-file sample,
  passing `.pth` paths (§10.4) reduces `missing-import` from 132 to 7; across all
  680 files with a finding, the remainder — script local imports (`bots`, `tests`,
  `base`: run from their own directory) and third-party packages outside the environment
  (`hypothesis`, `bs4`), none of the own packages.
- **Cross-repo ast-duplicates.** 8916 functions ≥ 8 lines outside tests, 79 cross-repo
  exact groups. ≈70 of them — vendor copies and `spec-generator-skill` templates in
  six repos; real signal — `devtools/tools/check_discovery_vendor.py` ↔
  `discovery/tools/check_vendor.py`, `arbiter_client` arbiter ↔ maestro, etc.
- **Linter noise.** 20,103 quality findings; `ruff/PLR2004` 6250 and
  `ruff/PLC0415` 5564 — two thirds (lazy imports in the fleet — an idiom).
- `cargo-machete` is not installed on the system (Rust: arbiter, prograph).

Owner decisions 2026-09-27: LLM call point is extended to the launch construction site
(§10.7); `PLR2004` and `PLC0415` are removed from the ruff add-on set for
all repos (§10.3).

### 10.2 `--all` mode

`--all` — `scope` = all unique `git_dir` values from the manifest (§1.2) in manifest
order; incompatible with `--repo` (exit code 4). Combinable with `--fleet`: each
R's fleet — U − {R} (§9.2), i.e. also other `scope` repos. Repos are scanned
sequentially, each with its own read-only copy (§1.3), as in S1; after
the last repo comes the cross-repo duplicate stage (§10.6).

Exit code — across all `scope` repos (§4.3). With two repos or more,
`report.md` starts with a per-repo summary table: probes not `ok`/`skipped` (with
reason, up to 60 characters), finding count per category, dead by
confidence; then sections by category, as in S1, but finding tables,
LLM call inventory and vendor copies tables get a `repo` column — otherwise
identical anchors from different repos are indistinguishable. `report.json` schema is the same
(`schema: 1`); added fields `vendor_dups` (§10.6),
`inventory.llm[*].repo`, `run.env.<repo>.search_paths` (§10.4).

Repos without Python markers (`kapelle`, `prograph-vault`, `robin-toolkit`,
`spec-runner-vscode`) get `skipped: language` for Python probes — this is not
a finding (§4.2).

### 10.3 Linters

- **ruff.** `PLR2004` and `PLC0415` are excluded from the add-on set §3.1:
  the adapter passes `--extend-ignore PLR2004,PLC0415`, **if** the
  repo's configuration does not include them itself (explicitly in `select`/`extend-select` — code or prefix,
  except `ALL`, `PL`, `PLR`, `PLC`, which come from our set). The rule
  set is part of the comparability key (§4.3): in the first run after a change,
  previous findings for those rules are `not-rechecked`, not `resolved`. ONE root
  config is read — the one ruff picks up: `.ruff.toml`, else
  `ruff.toml`, else `pyproject.toml` with `[tool.ruff]`; `select` in a config
  that ruff ignores does not retain the rule (devtools#437). Cost:
  a nested sub-package config that includes `PLR2004` is still overridden by the flag.
- **cargo-machete** — probe for repos with `Cargo.toml` (§1.2). Input form
  `roots`: copy root; `executes_target_code = false` (reads `Cargo.toml` and
  searches source for names, does not run `build.rs`). Binary — from `PATH` with
  version check (§1.3); installed by the owner (`cargo install cargo-machete`),
  without it — `unavailable`. Output format, exit codes and canary path
  (crate `.selfcheck-canary/cargo-machete/` with an unused dependency, or
  a non-hidden directory if the tool does not traverse hidden dirs) are fixed by measuring
  the pinned version in the plan. Finding — `cargo-machete/unused-dependency`,
  category `deps`, `likely` (§2.3), `text_key` — `<crate>:<dependency>`
  (like deptry, §2.1: the violation row does not distinguish findings).

### 10.4 Environment: editable paths from `.pth`

In `checkout-venv` mode (§1.5) selfcheck reads `<site-packages>/*.pth` files
**as data**:
- a line starting with `import` (executable) is ignored and
  not passed anywhere;
- any other non-empty line — a path; relative is resolved from
  `site-packages`;
- a path inside the target's source checkout is translated to the same relative
  path **inside the copy** (§1.3) and passed to pyrefly `--search-path`; a path outside
  the checkout is not passed (probes receive only the copy) — cost is named:
  an editable install of a neighboring repo remains an unresolved import;
- a path that **does not exist in the copy** (directory without corpus files:
  gitignored, `[corpus] exclude`, `--path`) is not passed and is noted in probe notes:
  pyrefly rejects entirely on a non-existent `--search-path` (measurement:
  exit code 1, empty stdout); cost — unresolved import.

The target interpreter is not run, `.pth` files are not executed — rule §1.5
is respected: paths are passed to the tool as arguments, not via the
process's import path. The number of editable paths that exist in the copy (those pyrefly
receives when run) is written to `run.env.<repo>.search_paths`.
deptry is unchanged: it determines own modules from the project root.

### 10.5 Neighbor vendor declarations: format E

**Format E** — "entire directory" declaration:

| What | Grammar |
|---|---|
| rows | `key: value`; `# ` prefix is allowed on any row; key — `[a-z_]+`, case-insensitive |
| owner and ref | exactly one `source:` **or** `repo:` row: `source: <owner>@<ref> <path>`, or `source: <owner> <path>` + exactly one `commit: <ref>`, or `repo: <url>` + exactly one `commit: <ref>` (owner — basename of URL without `.git`) |
| `<ref>` | `[0-9a-f]{7,40}` (as §9.7) |
| other | any other keys (`vendored:`, `note:`, `purpose:`, `sha256…`), continuation rows and blank rows — free text |
| members | **corpus files in the declaration directory and its subdirectories that are not graph nodes** (not code, §3.2.1), except the declaration itself; code — member only if its path is named in a **member row** (below) |

Parse order: D, A, C, **E**, B (§9.7). `# SOURCE:` in upper case with
`@` — format A; `# source:` in lower case — E.

E is **not parsed** if: no `source:`/`repo:` row or more than one;
ref not found or not hex (`commit: main`); `source:` without `@` and without `commit:`;
declaration is in the **repo root** (otherwise one file would declare the entire repo a
vendor copy); a **member row** names a corpus path **outside** the declaration
directory — such a declaration lists copies outside its "own" directory,
and E would silently lose them; before S3 it was unparsed and protected
them (§9.7), E must not weaken this. A member row — a row with sha256
(64 hex): `<sha256>  <path>`, `<path> <sha256>`, `sha256 <path>: <sha256>`;
the path in it — a token without trailing `:` and `,`, relative to the declaration directory
or root; if the token exists in the directory, it names exactly that file, not a
same-named one in the root (review #426). Paths in prose (`note:`, `purpose:`,
continuation rows) are neither members nor violations: real declarations mention
foreign files in prose (`TODO.md`, consumer module; review r2 measurement — dispatcher,
github-checker). Other free text does not make E unparsed.

Code in an E directory without explicit mention — not a member: otherwise the repo's own
code placed next to the declaration would permanently escape dead, against
the negative twin §9.7 ("a file in the declaration directory not listed in it is analyzed as
usual"). Measurement 2026-09-27: in E directories of the fleet there is not a
single code file, so E removes nothing from dead today; its
purpose — remove false `vendor-pin-unparsed`, P6 and `partial`.
E without members (directory has no other corpus files or only code not
named in member rows) — finding `selfcheck/vendor-pin-dangling` with
`text_key` — directory path: declaration exists, no declared copies.

**Candidates are refined** (§9.7): files under `.github/` are never candidates —
workflows and configs with `vendor` in the name live there, not
declarations.

**Role `test`** is extended with Elixir layout: `test/**` and `**/*_test.exs`
(§1.4). This also changes the graph: `test/` files give `test` edges, not
executable ones.

The limitation is the same (§9.7): sha256 is not verified; copy divergence from
upstream — vendor owners' responsibility.

### 10.6 Cross-repo duplicates

`ast-dup` (§3.3) still computes hashes per repo, but groups are built
**across all `scope` repos**: members with the same hash from different repos — one
group, one `id` (it no longer includes `owner_repo`, §2.1). With one repo in
`scope`, grouping and identity (`id`, `owner_repo`, `locations`,
`related`) match S1; the vendor filter below applies at any `scope`. Group `owner_repo` — owner
of the lexicographically first member (§2.1); members outside `scope` in the base —
fate `out-of-scope`, Δ4 (§4.3).
Group `locations` — owner repo members (paths without repo prefix);
all members — in `related[]` with `owner_repo` (§2.1). Hashes are computed by the
repo's `ast-dup` probe (probe data), groups and findings are emitted by the run after
the last repo; `ast-dup` canary is verified inside the probe, as in S1.
The vendor filter below relies on `usage-graph` roles: a run without it
(`--probe ast-dup`) does not apply the filter, and the report notes this in warnings.

**Vendor group.** A group is not a finding if it has a member with the role
`vendored-in` (§9.7, §10.5), and there are **no more than one** member outside the role
and it is in the repo that the copy member declarations name as the owner: this is
upstream and its declared copies, i.e. the vendoring the polyrepo rule requires.
An undeclared copy in another repo when the upstream is outside `scope` —
a finding (its repo is not the owner). Such a group — a row in the
"vendor duplicates" table in `report.md` (hash, members) and a counter in
`report.json` (`vendor_dups`). A group with two or more members outside the role
remains a finding: a copy without a declaration — the same signal "one helper in N
repos". `spec-generator-skill` templates without declarations therefore remain
findings.

jscpd is not compared cross-repo (S3 — ast-duplicates only, §7).

### 10.7 `llm-sites`: point — the launch construction site

**Call point** (§3.4) — the place that **launches the model or builds its
launch**: harness argv, model endpoint URL, SDK call. A function that
merely passes a ready argv or URL further — still an edge, not a point.
Cost named: an argv built but not launched (e.g. for logging) is also
a point — for the inventory this is the safe direction.

Rules (`selfcheck/rules/llm.yml`), in addition to S1:

| Rule | Mechanism | Language | Pattern |
|---|---|---|---|
| `argv-literal` | A | Python, TS | list/tuple `[$FIRST, $SECOND, …]`: `$FIRST` — harness string (§3.4) **or** (Python) name/attribute like `…<harness>_?(command\|cmd\|bin\|binary\|cli\|path\|exe)`; `$SECOND` — flag string `-x`/`--x…` or `exec`/`run` |
| `harness-resolve` | A | Python | `os.environ.get(K, "<harness>")`, `os.getenv(K, "<harness>")`, `shutil.which("<harness>")` |
| `harness-resolve-sh` | A | shell (regex) | parameter default `${VAR:-<harness>…}` — full binary name (`claude-opus-5` — model, not binary); comment lines are not counted (S3 acceptance, #431) |
| `spawn-ts` | A | TS | `spawn`/`spawnSync`/`execFile`/`execa` with harness literal as first argument |
| `sdk-ts` | B | TS | `new Anthropic(…)`, `new OpenAI(…)`, `$C.messages.create(…)`, `$C.chat.completions.create(…)`, import `@anthropic-ai/sdk`, `openai`, `@openai/agents` |
| `endpoint` | C | Python, TS, shell | string literal with path `/v1/messages`, `/chat/completions`, `/api/chat`, `/api/generate`, `/completion`, **before which there are no whitespace characters in the literal** (URL, path, f-string with host substitution) |

The `$SECOND` condition is mandatory: without it the rule catches dictionaries
(`"codex_cli": "codex"`), name tuples (`("codex", "disp")`) and argparse `choices`
— dozens of false positives in the fleet (§10.1 measurement). The "no whitespace before
path" condition for `endpoint` preserves the S1 negative twin: text
`"see /v1/messages for …"` — not a point (§6.1). For Python an `endpoint` match
is counted only if the string is a code expression, not a docstring
or comment (AST check); for TS and shell — if the string does not start
with `//` or `#`. `py-launch` (S1) remains: direct `subprocess` with
AST-based argv assembly.

Multiple rules in one function — one point (anchor
`llm:<path>::<qualname>`, §2.1); inventory rows are deduplicated by
(`path`, `line`). Candidate heuristics (§3.4) are computed per function, as in S1:
traits of all point rows are merged (argv assembled before the loop, and launch in
the loop — one point with the `loop` trait), and an exclusion (diff/code in prompt) or
invisible prompt on **any** of its rows removes the candidate (rules can
diverge: `argv-literal` on the list row and `py-launch` on the launch row;
clarified by final implementation review). For `argv-literal` prompt invisibility — same as `py-launch`:
all list elements after the binary, except flag strings, are not string
literals and not f-strings.
**TS** — file-level anchor (`llm:<path>`, like shell) and inventory only:
candidate heuristics for TS are not computed in S3 (named cost). For Python
an f-string is checked as a whole: its constant pieces are not checked separately
(`f"see {base}/v1/messages"` — not a point). For TS and shell a literal
is counted only if it starts with a quote and there is no space before the path in it;
for shell — also a bare word starting with a URL scheme or variable
(`curl http://h/api/generate`, `"$HOST/v1/…"`); a trailing line comment
(`# …`, `// …`, `/* … */`) is stripped before checking. Files larger than 1,000,000 bytes are not passed to `llm-sites` (the
default semgrep limit; in the fleet these are compiled JS bundles, e.g. the
Obsidian plugin in prograph-vault) and are listed in probe notes — cost: a point in
such a file is not visible. Probe `logic_version` is incremented.

Out of scope: a binary coming as a function parameter without a harness name in the parameter
name and without a default value (`run(default_bin=…)` in atp-platform shims)
— residual risk, omissions are listed in acceptance.

### 10.8 Per-repo allowlist

`[[allow]]` gets an optional `repo` field (`git_dir` from the manifest, exact
match; unknown — exit code 4, like `[[operator]]`, §3.2.5). An entry with
`repo` applies only to findings for that `owner_repo`; without `repo` — to all
repos, as in S1. The `issue_console.py` entry gets `repo = "devtools"`: otherwise
under `--all` a same-named neighbor file would be suppressed.

### 10.9 S3 acceptance

Fixture:
- `--all`: two repos, exit code — worst of two; `--all --repo` → 4; summary table;
- ruff: `PLR2004`/`PLC0415` are not passed; passed when the repo config includes them
  explicitly;
- cargo-machete: unused dependency → finding; canary; without binary —
  `unavailable`;
- `.pth`: editable path in checkout → `--search-path` in copy, import
  resolved; `import …` row not executed (marker file not created) and not
  passed; path outside checkout not passed;
- format E: three owner forms (`source: o@ref p`, `source: o p` + `commit:`,
  `repo: url` + `commit:`), `#` prefix, free text and `sha256` rows,
  members in subdirectories; negative twins — `commit: main`, two
  `source:` rows, E in repo root → `vendor-pin-unparsed` + P6 + `partial`; E
  with a member row pointing to a path outside its own directory → `vendor-pin-unparsed`;
  the same path in `note:` — E is parsed; `.py` next to E without a member row — not
  a member (can become dead), named in a member row (`sha256 x.py: <sha>`) —
  member; directory with only unnamed code → `vendor-pin-dangling`; file in
  `.github/workflows/vendor-x.yml` — not a candidate; `test/x_test.exs` — role `test`;
- cross-repo duplicates: exact clone in two repos — one group with both members;
  upstream + two declared copies — vendor group, not a finding; two
  undeclared copies + upstream — finding; upstream outside `scope`, one
  declared copy + one undeclared — finding; with one repo in `scope`
  `id`, `owner_repo`, `locations`, `related` match the S1 reference;
- `llm-sites`: each row of table §10.7 triggers on its case
  (Python, TS, shell); negative twins — dict `{"codex_cli":
  "codex"}`, tuple `("codex", "disp")`, `choices=["codex", "disp"]`, endpoint URL
  in docstring and in comment, text `"see /v1/messages for x"`;
- allowlist: an entry with `repo` does not suppress a same-named file of another repo;
  unknown `repo` → 4.

Real data — `make selfcheck ARGS='--all --fleet'` **after merge**, on
devtools master with a clean tree and after `./repos.sh pull`: with `--all`
devtools enters the fleet of every other repo, and an implementation branch or
uncommitted edit would give `devtools:stale` in all 21 (§9.6 cond. 5).
Required:
1. all manifest repos in the summary table; `fleet = complete`;
2. `vendor-pin-unparsed` = 0; `vendor-pin-dangling` — only known
   real ones (discovery `src/discovery/contract/PINNED.txt`: members named
   as upstream paths, copies are in `frames/`) — listed by name;
3. `llm-sites`: of A–C points from the 2026-09-02 manual inventory, located in
   manifest repos and in Python/shell, all found except the named
   omissions §10.7 (atp-platform `method/spawners/opencode_shim.py`,
   `pi_shim.py`); points outside the manifest (`prose/` — upstream openprose,
   `agents-for-game`) and Elixir (kapelle) listed in the acceptance report as out of
   scope;
4. cross-repo group `devtools:tools/check_discovery_vendor.py::verify` ↔
   `discovery:tools/check_vendor.py::verify` present (positive point);
   `gate_check.py` (upstream discovery-toolkit, copies in devtools and discovery per
   format C declarations) — in the vendor duplicates table, not a finding (negative point);
5. pyrefly `missing-import` for atp-platform's own packages installed
   editable (`.pth` paths: `atp.core`, `atp.dashboard`, `game_envs`, `atp_sdk` …) — 0
   with `checkout-venv`; import of a package not in `.venv` (smoke 2026-09-27:
   `atp.adapters` — `packages/atp-adapters` not installed, venv `env-stale`) —
   an honest finding no higher than `candidate` (§1.5), listed in the acceptance report;
6. cargo-machete `ok` on arbiter and prograph;
7. no `ruff/PLR2004` and `ruff/PLC0415` findings in any repo whose config
   does not include them.

Exit code on live data may be 2: `partial` from parsing individual files in
radon/vulture — honest status (§4.2); acceptance report lists such repos and
files.

## 11. S5: judge (`--judge`), rev 5.10

### 11.1 Measurement (2026-09-27)

Base — live S3 acceptance report (dev-only note
`_cowork_output/devtools-selfcheck-s5-measure-2026-09-27.md`):

- **Candidates by §5 rule — 3482:** jscpd 3425 (cross-repo 2), structural
  ast-duplicates 45 (cross-repo 17), `cli-overlap` 6, `llm-replaceable` 6. One judge
  call ≈ 6 s and 0.007–0.036 $: entire input — ≈ 6 h and tens of dollars per run.
- **Adapter §5 works on claude CLI 2.1.283** — all flags present, response in
  `structured_output` field. But strict `PATH`/`HOME` environment on macOS gives
  `Not logged in`: authorization goes through keychain and requires `USER`; on Linux
  (executor on VPS, devtools#382) no keychain — token in environment
  variable.
- **Sample of intra-repo jscpd clones** (n = 25, random, seed 20260927):
  keep 10, replace 15. Three keep — compiled Obsidian plugin bundle in
  prograph-vault (`.obsidian/plugins/*/main.js`, build artifact). Without them
  **keep 7 of 22 ≈ 32% (±20 p.p.)** — a notable share: "jscpd clone ⇒ merge"
  is wrong, and excluding jscpd from judge input is not possible. One `replace` verdict
  with rationale "differ on purpose and should stay separate" — hence the schema field
  order (§5) and agreement check in acceptance (§11.7).

### 11.2 Input: cap and order

`--judge-max N` (default 100) — cap on **new** judge calls per
run; verdicts from cache (§11.3) do not consume the cap. Candidates are judged in
order (normative):

1. cross-repo (members in ≥ 2 repos) before intra-repo;
2. kind: `llm-replaceable` → `ast-dup` → `cli-overlap` → `jscpd`;
3. `likely` before `candidate`;
4. within `jscpd` — clone length descending (large ones cost more to maintain);
5. then stable key (`owner_repo`, path, line).

Kind before level (owner decision per pair review r1): all jscpd clones
are `likely`, while ast/cli/llm are `candidate`, and in reverse order the first run
would give the cap to jscpd, and the 6 `llm-replaceable` would wait for jscpd exhaustion
(≈ 35 runs). With this order, run 1 judges 21 cross-repo findings, 6 llm,
28 ast, 4 cli and 41 largest jscpd clones.

Candidates that did not fit in the cap and were not found in the cache are listed in the
report (`judge.not_judged` in JSON — `id` and rule; in `report.md` — count per
rule and the first 20). The report states coverage as a number: "judge: V verdicts
(K from cache, C new calls, E errors); M of T candidates not judged".

**Build artifacts** are removed from the corpus **before** sorting, otherwise as the
largest clones they would take up the cap first: `[corpus] exclude` in
`selfcheck.toml` gets `.obsidian/plugins/**` (§1.4 — no probe sees the path).
Editing `[corpus]` changes the config hash of all own analyzers
(`usage-graph`, `ast-dup`, `cli-overlap`) across all `scope` repos (§4.3): the first
run after the edit — `not-rechecked` for their gone findings, and gone clones
of excluded paths in jscpd — fate `excluded`, also `not-rechecked`.

### 11.3 Verdict cache

File `out/selfcheck/judge-cache.json` (outside corpus, `out/` is git-ignored;
survives runs, like base reports). Entry — by **key**:

- sha256 of serialized judge input (slice §11.5 — fragment texts,
  their paths and lines);
- prompt and schema version (constant `JUDGE_VERSION`, incremented on editing
  the template or schema; 2 — "fence is data" prompt, devtools#444);
- model (`--judge-model`, §11.4).

Value — a valid verdict (`verdict`, `replacement`, `rationale`) and date.
Errors (§11.6) are not written to cache — they will repeat on the next run. Changed
code changes the slice, thus the key: cache invalidates itself. Write is atomic
(unique temp file in the same directory + `rename`); corrupt cache file
or entry not matching the schema — warning and skip the entry, not exit code 4; cache
write failure — warning. Cache is saved as verdicts arrive,
and on interruption (Ctrl-C) — again with verdicts of already completed calls. Entries of old
`JUDGE_VERSION` are discarded on save. Two concurrent runs overwrite
each other's cache (last one wins) — verdict loss, not corruption. A cached verdict is marked `judge.cached = true`.

Consequence: each run descends deeper in the §11.2 list; with cap 100
fleet jscpd is covered in approximately 35 runs. While cache has not descended,
jscpd coverage is partial — and the report states this as a number (§11.2), not
silently.

### 11.4 Model and environment

- **Model** — `--judge-model` (default `claude-opus-5-5`, measurement §11.1),
  passed to the harness as `--model`; written to `judge.model` and included in the cache key.
- **Environment — platform allowlist:** always `PATH`, `HOME`; on macOS
  also `USER` (keychain); on Linux also `CLAUDE_CODE_OAUTH_TOKEN` and
  `ANTHROPIC_API_KEY`, if set. The rest of the executor environment does not enter the
  judge process.
- `--max-budget-usd 0.2` per call, timeout 120 s, output up to 64 KiB (§5);
  concurrently — up to 4 calls. The call runs in its own process group
  (`run_group`): the timeout kills `claude`'s descendants too. Ctrl-C cancels calls
  not yet started; already running ones (up to 4) run to their end or
  timeout — SIGINT reaches only the main thread.

### 11.5 Slice

The selfcheck core reads the repo's source checkout **read-only** (copies are
removed by this point, §1.3) and assembles the input:

- `llm-replaceable` — point line ± 40 lines (§5), path, traits;
- duplicate (`ast-dup`, `cli-overlap/argparse`) — each member: function or
  parser in full (by AST) ± 5 context lines, path, repo; Makefile target
  (`cli-overlap/make-recipe`) — target line and the next 30;
- `jscpd` — each fragment: clone lines (inclusive) ± 5 lines.

Lines counted by `\n`, as the tools do. File is read by `raw_path`
(#420). A slice larger than 48 KiB is truncated by bytes with the note "[truncated]" and
`judge.truncated = true`. A file not on disk — `judge: {verdict:
"error", detail: "source-missing"}`. Drift window: the slice is read after
scanning all repos, and editing a file in that time gives a slice of the wrong code
the finding was emitted for — accepted risk (§8); on the next run the
cache key will change.

### 11.6 Result and fail-closed

- Verdict changes only the `judge` field and confidence (§5): `replace` —
  confidence rises to `likely` (no higher); `keep` — finding stays in
  `findings` (its `id` and delta fate do not change), but in `report.md`
  it is shown in the "Judge: keep" section instead of the category table;
  `unsure` — unchanged.
- **Judge status — probe summary table row** `judge` (§4.2). Attempts —
  new calls, cached verdicts and slice failures; error — timeout, invalid
  response, `is_error`, no slice. `ok` — no errors; `partial` — there are errors and
  at least one valid verdict (new or from cache); `failed` — there are
  errors and no valid verdict; `unavailable` — no `claude` binary
  (cached verdicts are still applied). Row comparability key —
  `judge v<JUDGE_VERSION> / <model>` when `ok` and at least one attempt (new
  call or cached verdict; `ok` without attempts proves nothing,
  devtools#444); judge probe finding is `resolved` when a run with `--judge`
  gave such `ok`, regardless of whether devtools is in `scope`; a run without `--judge` does not recheck it
  (`not-rechecked`). Probe findings — same as
  probes (`selfcheck/probe-partial` etc., `owner_repo` devtools, `anchor` `probe:devtools#judge`); exit
  code — per §4.3. This way "judge was silently failing on VPS" is visible as exit code 2/3, not
  only as `judge: error` field in each finding.
- Without `--judge` the harness is never called, no `judge` row in the table.

### 11.7 S5 acceptance

Fixture (harness replaced by an executable in `PATH` that writes its argv and
environment to a file and responds with pre-built JSON):
- without `--judge` the replacement harness is not called;
- argv contains `--tools ""`, `--restricted`, `--json-schema`, `--model`;
  environment — exactly the platform allowlist;
- order §11.2 on a set of all candidate kinds; cap 2 → rest in
  `not_judged`;
- cache: second run — 0 calls for cached, cap goes to next;
  modified fragment — new call; changed `--judge-model` — new call;
  corrupt cache file — warning, not exit code 4;
- `replace` → `likely`, no higher; `keep` → "keep" section, `id` unchanged;
  response outside schema, timeout, `is_error` → `judge: error`, judge status
  `partial` (some errors) or `failed` (all), exit code 2; no binary →
  `unavailable`, exit code 3; judge probe finding after `failed` is closed by
  an `ok` run;
- `.obsidian/plugins/**` not in corpus.

Real data — `make selfcheck ARGS='--all --judge'` (without `--fleet`: judge
does not depend on fleet):
1. `judge` row — `ok`; verdicts for all 57 non-jscpd candidates plus
   largest jscpd clones up to cap (order §11.2);
2. among `replace` verdicts there are specific replacements (`merge`, `rules`, …), not
   just `none`;
3. manual sample of 10 verdicts (of which ≥ 3 `replace`, ≥ 3 `keep`) — in the
   acceptance report: verdict–rationale agreement and agreement with exit code;
4. second identical run: cached ones not called, below cap — new
   candidates (judge descended deeper).


## 12. lint-coverage: repo language without linter in CI, rev 5.11

### 12.1 Why

S4 measurement (2026-09-28, `_cowork_output/devtools-selfcheck-s4-measure-2026-09-28.md`)
gave 0 actionable findings on the fleet for probes that execute target code: clippy and credo
duplicate owner CIs, `mix xref` showed only runtime cycles, knip without
`knip.json` gave only false unused. The only real role of S4 — finding
repos where no one lints the code — is solvable statically. Owner decision:
defer S4, close the gap in owner CI (inbox-issue), and hand the return condition to S4
to a sensor, not memory.

### 12.2 Probe

`lint-coverage` — internal probe (`analyze`), `executes_target_code = false`,
no network, in all modes (`languages = any`). Input — repo root language markers
(the same as `MARKERS` in the manifest); repo without markers — `skipped: no-inputs`.

CI text = all `.github/workflows/*.y(a)ml` repo files without comment lines plus
**one level** of wrappers named in them: `make` targets (recipes from the root
`Makefile`/`makefile`/`GNUmakefile`; flags `-C`/`-f`/… are skipped), scripts
`npm|pnpm|yarn [run]` from `package.json`, `just` recipes, and
`.pre-commit-config.yaml`, if CI calls `pre-commit`. External reusable
workflow (`uses: org/repo/.github/workflows/…@ref`) is not expanded — it
is named in `coverage.notes`, the status is not degraded by this (governance callers
exist in all fleet repos).

Repo language linter (regexp against CI text):

| language | counted | not counted |
|---|---|---|
| python | `ruff check`, `ruff-action`, flake8, pylint, pre-commit hook `ruff`/`ruff-check` | `ruff format`, hook `ruff-format`, pyrefly/mypy (types — not a linter) |
| rust | clippy | — |
| elixir | credo | — |
| ts | eslint, `biome check\|lint\|ci`, knip, `tsc` | — |

`tsc` is counted intentionally: strict `tsc --noEmit` (`noUnused*`) — the linter for
spec-runner-vscode; without this the sensor would declare a gap in a repo where there is none.

### 12.3 Finding

`lint-coverage/missing` for a (repo, language) pair: anchor `file:<marker>`,
`text_key` = language, category `ci`, `likely`, `medium`; evidence — read
workflows. For rust/elixir/ts — additionally evidence `s4-return`.
Canary — `.selfcheck-canary/lint-coverage/pyproject.toml` without workflows:
the directory is parsed as a separate root and must produce exactly this finding.

A gap for which the owner received an issue is suppressed with an `[[allow]]` entry by finding `id`
(not by anchor: `file:pyproject.toml` would suppress deptry findings too) with
reason "issue to owner: <repo>#<n>". The entry is removed once the linter is in CI.

### 12.4 Return condition for S4

A line in the report.md header after the probe table:

- **met** — there is a non-suppressed finding with `s4-return` (repos and
  languages are listed): S4 is back on the agenda;
- **not established** — `lint-coverage` is not `ok`/`skipped` in at least one repo and
  there are no open `s4-return` findings;
- **not measured** — no open `s4-return` findings, but at least one manifest repo
  (including missing directories) is not **measured**: it has no probe row
  `ok` or `skipped` for a reason other than `narrowed-corpus` (single-repo
  `make selfcheck`, `--all` with an uncloned directory, `--all --path`).
  Measuredness — a probe row, not scope membership: "no gaps" is a statement
  about the entire fleet (review #462, two rounds of the same class);
- **not met** — otherwise, i.e. only when run across the entire manifest (`--all`).

Under `--path` the probe is `skipped: narrowed-corpus` (in `NARROW_UNSAFE`, like usage-graph
and deptry): workflows and wrappers outside the narrowed corpus would give a false "no linter".

Python does not affect the condition: selfcheck runs ruff on it statically itself.
Open question at the time of return: what sandbox is available on the VPS (Linux; on Mac
`sandbox-exec` and podman `--network none` work).

### 12.5 Measurement at introduction (2026-09-28, `--all`, before allowlist)

Rust: prograph (prograph#59). Elixir, TypeScript: no gaps. Python — 7 repos with
the 2026-09-01 wave CI template (`uv sync` + `pytest`): deployer#108, prograph#60,
github-checker#46, impresario#55, disputatio#155, discovery-toolkit#24 and
devtools itself (devtools#461: ruff from `uv.lock` gives 329 violations). Six neighbors closed the gap the same day (deployer#109, prograph#61,
github-checker#47, impresario#56, disputatio#156, discovery-toolkit#25) — their
`[[allow]]` are removed; prograph (rust, #59) and devtools (#461) remain suppressed.

