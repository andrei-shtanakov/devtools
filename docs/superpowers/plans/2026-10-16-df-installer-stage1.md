# `df` Installer (command `darkfactory`), Stage 1 — configuration, installation, models: implementation plan (devtools)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development
> (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** `sudo … df/bootstrap.py init` installs an immutable verified DarkFactory release from
the pinned profile of the umbrella manifest into `/opt/df`, together with an independent administrative
environment and the `darkfactory` command. `darkfactory doctor` confirms level 1 "environment";
`darkfactory models list/set` and `darkfactory doctor --probe-models` manage model selection
by role.

**Architecture:** new package `df/` in devtools, stdlib only. It is executed as root from only
two sources: bootstrap from a human checkout or the administrative environment
`/opt/df/admin/<id>` on the administrative Python. Neither has ever been writable by
`df-build`. Build — calls to approved system CLIs from `df-build`. Reception:
the source reads `tar` from `df-build`, root parses the stream with its own bounded reader
into a closed destination and verifies the final copy; root opens no source objects.
Builder trees are cleaned up by `df-build` itself. Installation is driven by a state-machine loop
(phase → action → mandatory "after" phase) under an exclusive writer lock. Readers take a
snapshot by generation counter without locking. The "`current` + `install.toml`" transaction
goes through `pending.toml`. Platform differences are collected in `df/platform.py`.

**Tech Stack:** Python ≥ 3.12, stdlib only (`tomllib`, `hashlib`, `fcntl`, `ctypes`,
`subprocess`, `urllib`); system `git`, `tar`, `uv`, `otool`/`readelf`, `sandbox-exec`
(macOS), `unshare`/`setpriv` (Linux); pytest, ruff, pyrefly.

**Spec:** `docs/superpowers/specs/2026-10-13-df-installer-design.md` **rev 8** (working
draft — `design-b.rev8.md`) and spec A **rev 17** (public command name only). Stage 1 =
§2.5 row 1, §3 (including §3.9–§3.10), §8 (level 1), §10 row 1. The plan argues with the
spec, not replaces it: the implementer reads both.

## Decisions (16.10)

Codex technical conclusion — `stage1-decisions-codex-2026-10-16.md`. Round r1 decisions —
`stage1-r1-triage-decisions.md`. Owner signature is placed on the "rev 8 + plan" pair after
review convergence.

1. **Build at the final path** — spec §3.2–§3.3. Rationale — measurement on 16.10 with uv
   0.11.23: the environment stores absolute paths, and `--relocatable` only affects scripts.
   After r1 (R1) reception security rests on the final copy by root:
   - builder halt — cleanup;
   - the copy is designed for a live writer;
   - digest staging and account lock removed.

   Implemented in Tasks 3, 5, 7, 9, 13.
2. **Profile in the umbrella manifest** (Tasks 2, 14). The `[df.profiles.<name>]` section references
   `[cores]/[apps]/[tools]` entries by key, so pins are not duplicated. A full `sha` (40 hex)
   is required only for **members of the selected profile**. Currently not met by any:
   - existing SHAs are abbreviated;
   - `spec-runner` has no SHA at all, only a tag;
   - `devtools` pin is older than the `df` package.

   Tests and CI acceptance run on fixture repos. Live `core` installation — a separate open
   item: after updating the manifest a real run is needed, verifying pin and lock-file
   compatibility among other things.
3. **Model role → OS context** (Task 10) — a single `ROLE_CONTEXT` table for probes and future
   launchers:
   - `interview`, `author` → `df-exec`;
   - `reviewer`, `executor-review`, `edge-check`, `judge` → `df-review`.

   No user — "not verified", without substituting root or the human user.
4. **Probe and authorization freshness** (Task 11, §3.6, §2.4). `outcome` — the call result,
   `auth_tracking` — observability of the **pinned** authorization source. A successful probe
   without an observable fingerprint is shown as "successful probe <time>; authorization
   freshness not established" and is insufficient for level 2. Significant harness parameters —
   only those passed by the adapter; in v1 there are none. A harness version without confirmed
   isolation does not run at all.
5. **The `darkfactory` command** (R2, Task 8a, §3.9) — without the `df` alias. Root executes
   only administrative code and Python to which `df-build` has never had write access.
6. **"Process + OS" failure model** (R3, Tasks 1, 3, 7, 9). Power-off is not tested, and
   evidence states this explicitly.
7. **Package verification** (R4, Task 7a, §3.5) — "installed package metadata is consistent
   with the expected lock composition". This is not proof of byte origin. Independent wheel
   hashes are not checked, and this narrows the guarantee for unprivileged runtime only.
8. **Round stage1-r2** (`stage1-r2-codex.md`, response — `stage1-r2-response.md`):
   - source reads `df-build`, root receives the stream (Tasks 3, 5, 7);
   - one normative automaton with a monotonic timestamp (Tasks 7, 9);
   - account by intent (Task 5); snapshot under lock (Tasks 4, 8a, 9);
   - package source identity (Tasks 7, 7a);
   - probe admission by SHA-256 of executable file and managed context (Task 11).
9. **Round stage1-r3** (`stage1-r3-codex.md`, response — `stage1-r3-response.md`). Reception
   and automaton classes — third round in a row, so mechanisms were replaced and verified locally
   (`r3-local-check/`, description — in the response):
   - own bounded stream reader instead of `tarfile` (Task 3);
   - `df-build` cleaner traverses one root itself; quarantine retry (Task 5);
   - automaton `drive` loop instead of `step_done` by rank; facts anchoring (Task 7, 9);
   - "intent match" separate from account "readiness" (Task 5);
   - generation counter and full snapshot with explicit mode (Tasks 4, 8a, 9);
   - canonical source kind by kinds (Tasks 7, 7a); managed exception — argv/env elements
     (Task 11).
10. **Round stage1-r4** (`stage1-r4-codex.md`, response — `stage1-r4-response.md`). The r3
    model verified the rewritten table, so the verification method was changed (`r4-local-check/`):
    - automaton table — data `df/install_table.py`; spec — their mapping, test checks against it;
      model and non-overlap read the same data (Task 7);
    - primitives hold their own preconditions; repeated check does not lower the timestamp; `settle`
      anchors `admin/` and `accept/` (Tasks 3, 7, 9);
    - stream is read to EOF; producer — the whole chain (`Producer`, Tasks 3, 5);
    - cleaner opens root with a separate command (Task 5);
    - typed read result before `doctor` (Tasks 4, 8a, 9, 12);
    - probe — the only harness call, without `--version` (Task 11).
11. **Round stage1-r5** (`stage1-r5-codex.md`, response — `stage1-r5-response.md`). Third form
    of the "facts anchoring" class, so the anchoring set is derived from data
    (`r5-local-check/`):
    - `FACT_SOURCES` in `df/install_table.py`, `settle` — their union; fault points inside
      `write_atomic` and `remove_durably` (Tasks 1, 7, 9);
    - `df-build` home directory — under a reserved temporary name, `rename` without
      replacement (Task 5);
    - snapshot parts — by values: `admin_ready` by registry record, `parse_models` by text
      (Tasks 8a, 10, 12);
    - observing root-level OS accesses, without an observer — "not confirmed" (Task 13);
      `df-build` determines emptiness of the builder tree (Task 7);
    - strict PAX record parsing; required CLI `git`, `uv`, `tar`; `LocalProducer` fixture
      (Tasks 1, 3, 14).
12. **Round stage1-r6** (`stage1-r6-codex.md`, response — `stage1-r6-response.md`). The model
    was anchoring where the plan did not, so anchoring became a precondition of every
    retry decision, and the model is checked against the plan (`r6-local-check/`):
    - `settle_on_acquire` immediately after `flock`, before snapshot, `recover_pending` and
      `create_build_user`; sources accounts — data `ACCOUNT_SOURCES` (Tasks 7, 8a, 9);
    - record user and group — attributes `ACCOUNT_ATTRS`, retry appends
      missing ones, conflict — refusal (Tasks 5, 13);
    - PAX: set of encountered keys and flag for preceding `x` — separate from
      values (Task 3).
13. **Round stage1-r7** (`stage1-r7-codex.md`, response — `stage1-r7-response.md`). Second form
    of "model tighter than plan" — synchronizations inside primitives, so primitive protocols
    became data (`r7-local-check/`):
    - `PROTOCOLS` in `df/install_table.py`: each primitive's contract references its own
      protocol, `test_primitive_protocols_match_table` checks `fsutil` events;
      `remove_own_tree` anchors the parent, `prepare_dir` — a new directory,
      `receive_tree` — `sync_tree` of the copy (Tasks 1, 3, 5, 7, 8a, 9);
    - `tar_bytes` — a literal generator without implicit parents; receiver examples reduced
      to normative rules (Task 3);
    - `init` when `pending.toml` exists — only when `install.toml` does not (Task 9).
14. **Round stage1-r8** (`stage1-r8-codex.md`, response — `stage1-r8-response.md`). Third form
    of "model tighter than plan" — in composition, so action and rollback routes became data
    (`r8-local-check/`):
    - `ROUTES` and `REQUIRES` in `df/install_table.py`; actions — route executors
      via shared `run_route`, conditions — `lstat` via parent descriptor;
      `test_routes_match_table` checks the actual call sequence (Tasks 3, 7, 9);
    - `prepare_dir` passes the directory to `fchown` via a descriptor acquired before the hand-off;
      after it — only `fsync` and `close` (Tasks 7, 13).
15. **Round stage1-r9** (`stage1-r9-codex.md`, response — `stage1-r9-response.md`). Fourth
    form — inside a route leaf: `transfer_check` was cleaning `build_home` itself, `install_admin`
    was installing Python, removing the tree and writing the timestamp itself. Mechanism (`r9-local-check/`):
    - each leaf has a protocol or kind (`CALLS`: check / process / launch from
      `df-build`) with a full effect set; a leaf does not call other leaves; wrappers
      of one protocol — `WRAPS`; success on a missing object — only `ABSENT_OK`
      (Tasks 5, 7, 8, 8a, 9);
    - `cleanup_build_home` and `install_admin_python` — leaves of `verify` and `admin`
      routes with their own protocols; `receive_tree` deletes nothing on failure; command symlink —
      condition of `launcher` route, not a branch inside the primitive (Tasks 3, 5, 8, 8a, 9);
    - `test_routes_match_table` checks expanded events (filesystem, launches from
      `df-build`), not replaced whole functions (Task 7).
16. **Round stage1-r10** (`stage1-r10-codex.md`, response — `stage1-r10-response.md`). The r9
    check compared name sets and lost order, targets and multiplicity: `receive_tree` and
    `accept_copy` together were synchronizing `releases/`, producer completion was silently
    calling `reap_user_processes`, the second `cleanup` deletion was lost in the Task 9 table.
    Mechanism (`r10-local-check/`):
    - each leaf, wrapper and helper function they call has an "Effects:" line in its
      contract; its transitive expansion equals `leaf_effects(leaf)` from data —
      order, multiplicity, targets; each synchronization has one owner (Tasks 3, 5,
      6, 7, 8, 8a, 9);
    - producer completion — a declared step of the `accept_copy` protocol; both its
      synchronizations — in `receive_tree` (Tasks 3, 5, 7);
    - Task 9 table — `render_route_calls()` mapping: full route expansion with
      conditions and objects (Task 9);
    - `A` and `intact` — via one predicate `admin_ready`, which includes the profile Python;
      `settle_paths` maps each `DIRS` name, including `admin_python` (Tasks 7, 8a);
    - fixtures replace only lower-level operations (launches, `fchown`), leaves are real;
      expectations after contract changes were verified (partial copy, `launcher` twin)
      (Tasks 3, 7, 9, 13).

17. **Round stage1-r11** (`stage1-r11-codex.md`, answer/response — `stage1-r11-response.md`). One
    sequence of effects did not describe outcomes `cleanup_tree`: the reference branch
    returned without synchronization, quarantine synchronized two directories, and verification
    excluded this by phrase; consumers of changed contracts (selection of synchronizations, shared
    test protocols, rule partial copy in spec) lagged behind. Mechanism
    (`r11-local-check/`):
    - at a primitive with different outcomes — protocol variants, each with its own line
      «Effects (`variant`):» and own test events; synchronization in prose cannot exclude
      (Tasks 5, 7);
    - operation steps — `OPS`, synchronization selects only `SYNC_OPS`/`sync_steps()` —
      in models, twins and tests plan (Tasks 7, 9);
    - version administrative Python is stored alongside `admin_digest` — in mark and in
      record registry — and is passed in `admin_ready` from of that also source (Tasks 1, 7, 8a,
      9, 12);
    - the final model oracle does not depend on fact switches;
    - deletion partial copy in any sentence plan and specs calls/names moment
      (next route) — verification by concept, not by phrase (spec, Task 3).

18. **Round stage1-r12** (`stage1-r12-codex.md`, response — `stage1-r12-response.md`). `seal`
    retry was skipping container creation without a separate variant; the cleanup `failed`
    variant promised "no changes" after the cleaner ran; variant equality was derived from
    step forms that lose the order of changes relative to anchorings; the Python twin depth
    was named but not executed. Mechanism (`r12-local-check/`):
    - variant is selected by condition `VARIANT_WHEN`; a conditional step is not skipped; the model
      executes every variant except `NOT_MODELED` with reason, and verifies this (Tasks 5,
      7, 9);
    - cleaner observation boundary — root changes and anchorings, and launches from `df-build`
      (`run_as(df-build)+` — `builder` step) (Tasks 5, 7);
    - model verifies the postcondition of every protocol call and tree loss from parent and
      quarantine; the form found this way — `settle` anchors quarantine first (Task 7);
    - Python twin depth is executed and checked against the spec text.

19. **Round stage1-r13** (`stage1-r13-codex.md`, response — `stage1-r13-response.md`). The
    quarantine condition did not name `ENOTEMPTY` from `rmdir` after a successful cleaner;
    the quarantine-loss oracle was looking at the field, not the tree; the plan lost the parent
    in synchronization twin keys. Mechanism (`r13-local-check/`):
    - outcome "cleanup failed" — one definition for `quarantine` and `failed`; contract
      repeats the condition from data verbatim, test takes the expected variant from the selector
      `cleanup_tree_variant` over all inputs `CLEANUP_TREE_CASES` (Task 5);
    - tree loss in the model — by its identity (Task 9 `test_crash_matrix`);
    - synchronization twin cases and the needed ones — data (`sync_twin_cases`,
      `SYNC_NEEDED`), shared by model and plan (Tasks 7, 9).

20. **Round stage1-r14** (`stage1-r14-codex.md`, response — `stage1-r14-response.md`). Both
    findings — in verification mechanisms: the model was reusing the number of a destroyed
    tree together with the "was anchored" flag; the selection test check was guarding the
    decorator, not the expectation computation. Mechanism (`r14-local-check/`):
    - tree number — one lifetime (`new_tree`: a number absent from every possible
      state; history of non-returnable numbers is discarded) (Task 9 `test_crash_matrix`);
    - `test_cleanup_tree_variant_events` computes `expected_variant =
      cleanup_tree_variant(*case)` and compares events in test code with it; the check
      parses that code (`ast`), not the comment (Task 5).

21. **Round stage1-r15** (`stage1-r15-codex.md`, response — `stage1-r15-response.md`). The
    selection test check was accepting separate code fragments as a verified binding: replacing
    the expectation after correct computation, and a constant in the outcome comparison both
    passed. Mechanism (`r15-local-check/`): the test is checked in full against the only
    permitted structure (`check_plan.SELECTION_TEST`: decorator, parameters, every instruction
    to end of body, both comparisons); test code in Task 5 is not changed.

22. **Round stage1-r16** (`stage1-r16-codex.md`, response — `stage1-r16-response.md`). The
    selection test was being extracted from text by line markers: a non-indented comment broke
    the body read, and a second definition with the same name went unchecked. Mechanism
    (`r16-local-check/`): the Python block where the test is named is parsed in full by the
    parser; the definition `test_cleanup_tree_variant_events` appears exactly once in the plan;
    mutations of the selection test must be rejected by this check itself. Test code in Task 5
    is not changed.

23. **Round stage1-r17** (`stage1-r17-codex.md`, response — `stage1-r17-response.md`). Equality
    of the definition to the reference did not anchor the active test: the name could be bound to
    another function below, and the definition could be wrapped in a closure with a replaced
    selector. Mechanism (`r17-local-check/`): the test is placed in a separate `python selection-test`
    block and checked as a complete module (one top-level definition, nothing else around it); every
    Python block in the plan must parse (`test_emit_rejects_float` stub in Task 1 rewritten to two
    lines); no other block names the test, binds the names it reads, or calls
    `globals`/`setattr`/`exec` etc. Test code was not changed.

24. **Round stage1-r18** (`stage1-r18-codex.md`, response — `stage1-r18-response.md`). The
    binding prohibition was a list of node kinds (missing `case {**name}` and `except … as name`)
    and did not detect assignment via attribute (`pytest.mark.parametrize = …`). Mechanism
    (`r18-local-check/`): bindings — from the compiler's symbol table (`symtable`); outside
    the `selection-test` block, the test's names are used only per contract: data
    (`CLEANUP_OUTCOME`, `CLEANUP_TREE_CASES`) — not at all, functions — only as calls `f(...)`,
    `pytest` — only as `pytest.a.b(...)`. Test code was not changed.

25. **Recommendation for implementation (21.10)** — `stage1-implementation-decision.md`. Codex
    recommends accepting the pair without r19 with honest status: r18 — not converged, two minor
    issues closed by the author locally without independent re-verification. **Owner confirmed 21.10 three
    decisions:** accept pair without r19; execution subagent-driven, Task 1 first with its
    own merge; root-acceptance in disposable environments, preferably CI. Paper cycle completed; verification limitations
    move to implementation review and acceptance. This is not completion of stage 1. Execution order,
    route PR Task 0 and order root-acceptance (Task 13) — below. Matrix CI: `macos-14`
    is removed by GitHub 2 November 2026 → `macos-15` with explicit architecture verification.

## Global Constraints

- Platforms: macOS arm64 and Ubuntu LTS x86_64; other — refusal `unsupported platform` (§1).
- Public command — `darkfactory`; `df` is not placed in `PATH` (§3.9). Internal names
  (`df/`, `/opt/df`, `df/<name>/v1`) are not changed.
- Layout (§2.2):
  - `/opt/df/{releases/<id>,current,staging,admin/<id>,admin-python,bin}`;
  - `/etc/df/`;
  - `/var/lib/df/{install,doctor}/`.

  All paths are defined by `df.paths.Layout`, tests substitute root.
- **Root executes nothing to which `df-build` had write access** (§3.9): neither the release code
  and interpreter, nor staging files. Release code is executed only from `df-build` without network.
- **Root opens no source object** (§3.3). The builder tree is read by `tar` from `df-build`;
  root receives the stream via `receive_tree` (Task 3) — own bounded reader, without `tarfile`.
  Builder trees are cleaned up by `cleanup_tree`: traversal — from `df-build`, root performs only
  `fstatat`/`unlinkat`/`renameat` relative to the anchored parent (Task 5). Root deletes only
  its own closed trees (`remove_own_tree`).
- Symlink targets are verified **component-by-component** relative to the logical release root: no
  `startswith`, no host-`realpath` (§3.3 p. 4).
- One normative automaton (§3.3): `drive` loop (Task 7) — anchor facts → `classify` →
  row action → phase must enter the row's `post`. Rules — data in
  `df/install_table.py`; spec table — their mapping (test checks). Action verifies its own
  precondition; phase rank comparisons are absent. A registered release is not deleted by retry.
  Journal — audit only: neither the automaton nor `doctor` reads it.
- Writers (`init`, `install`, `models set`) take `writer_lock` exclusively **before** reading
  shared state, immediately after acquisition execute `settle_on_acquire` (Task 7; rev 8 r6 —
  retry decisions outside `drive` use only anchored facts) and hold the lock until the end;
  they change shared state only between `generation_begin`/`generation_end` (Task 4). Readers,
  with or without root, do not open the lock: `read_consistent` by generation counter returns
  `Stable` or `Transitional`. A command works with only one full `Snapshot` and an explicit mode
  (Tasks 8a, 9), and transitional state reaches `doctor` (Task 12). `install.toml` is changed
  only by the `commit-config` action, and `pending.toml` is deleted last.
- Durable write — via `df.fsutil` (`sync_file`, `sync_dir`, `write_atomic`); a sync error is
  a refusal (§3.3, "Durable write order").
- Trusted paths (§3.10) are checked by `trusted_path_problems` (Task 5); inability to establish
  a fact (ACL, `sudo -l`) — refusal, not "no".
- Pins — **strict SHA** (40 hex) from the manifest; a tag, branch, shortened SHA, or entry without
  `sha` — refusal of installation naming the entry (§3.1).
- Release identifier `<manifest_sha[:12]>-<platform>-<n>`, `platform ∈ {macos-arm64,
  linux-x86_64}`. Entry number from `releases.toml` is not reused (§3.5, §3.8).
- Digest — canonical traversal §3.5; `release.json` is not included in the digest.
- Build: `uv python install` with `UV_PYTHON_INSTALL_DIR=<release>/python`;
  `uv sync --locked --no-editable --no-default-groups --group …` (groups explicitly, from profile)
  (§3.2). No `uv sync`, package installation, or self-update at runtime (§3.5).
- Each `/etc/df/*.toml` file and service file `/var/lib/df/install/*.toml` carries `schema =
  "df/<name>/v1"`; unknown schema or key — refusal (§3.7).
- Model selection — only `/etc/df/models.toml`; env and launcher flags do not override it (§3.6).
- Network unavailable during a model probe — "access not confirmed", never "model forbidden"
  (§3.6).
- Doctor check statuses: `ok` / `violated` / `not verified` / `data unavailable` (§8);
  an unavailable fact does not give `ok`.
- `df` does not create GitHub accounts and does not enter passwords; an external action stops
  `init` with an instruction (§3.3).
- `df/` and `tests/df/` — under authority-root (Task 1): executed as root, all PRs in the plan
  are merged by a human.
- `_cowork_output/` code does not read (workspace rule).
- Lines ≤ 88; type hints; docstrings for public functions. After each task:
  - `uv run --frozen --group selfcheck ruff check .`
  - `uv run --frozen --group selfcheck ruff format --check .`
  - `uv run --frozen --group selfcheck pyrefly check`

## Review Focus

1. **Interrupted build left `/opt/df/releases/<id>`.** An empty prepared directory —
   phase `prepared` (build proceeds inside it); non-empty without a valid "built" timestamp —
   `building` (cleanup and rebuild). A timestamp from a previous OS boot is invalid.
   `current` never points to a release not in `releases.toml` (tests in Tasks 7 and 9).
2. **Manifest in its current form** (12-character SHA, `spec-runner` only with a tag). The
   refusal names every unsuitable entry, not just the first (test in Task 2).
3. **Stale `uv.lock` on a pinned SHA** (pyproject changed, lock not). `uv sync --locked`
   fails; the `build` step fails with the repo name and stderr tail; retry fails the same way,
   not as a "pre-build" step (test in Task 6).
4. **Ambiguous file names in the artifact** — newline or NUL-like bytes, non-UTF-8,
   a path that coincides with another after normalization. The digest must not merge two
   different trees into one: such names — refusal, separators — `\0` (test in Task 3).
5. **`/var` → `/private/var` on macOS and non-canonical roots.** The logical release root
   must be canonical (no `.`, `..`, double `/`, no symlinks in the `Layout` root).
   A non-canonical root — refusal at startup, not a false "out-of-tree" error halfway through
   (tests in Tasks 1 and 3).

---

## Execution Order

- 17 tasks: Task 0 (documents) and 16 code tasks — Tasks 1–14 with 7a and 8a.
- Subagent-driven by dependencies: each task has a separate implementer and independent
  review; the coordinator is responsible for interfaces between tasks ("Interfaces" blocks) and
  integration. Dependent tasks — sequentially, only independent tasks — in parallel.
- **Task 1 first and with a human merge:** it places `df/` and `tests/df/` under
  authority-root. Other code tasks start after it merges; their PRs are merged by a human.

### Task 0: Update spec B rev 8 and A rev 17, plan item

**Files:**
- Modify: `docs/superpowers/specs/2026-10-13-df-installer-design.md` — byte-for-byte copy of
  the converged draft `design-b.rev8.md`.
- Modify: `docs/superpowers/specs/2026-10-12-approval-act-review-design.md` — byte-for-byte copy of
  `design-a.rev17.md` (command name only).
- Modify: `TODO.md` — item `@id:df-installer-stage1`

- [ ] **Step 1: Fix specs.** Verification: `diff` of drafts and canonical copies is empty.
- [ ] **Step 2: TODO.md item**

```markdown
- [ ] Installer df (command darkfactory), stage 1 (configuration, installation, models): plan `docs/superpowers/plans/2026-10-16-df-installer-stage1.md` @owner:github:andrei-shtanakov @id:df-installer-stage1 @epic:eco.dark-factory
```

- [ ] **Step 3: Commit** `docs(df): spec B rev 8 (acceptance, admin env, darkfactory), spec A rev 17; stage-1 plan item`
- [ ] **Step 4: PR.** One draft PR for the pair. Agent merge is allowed if the actual diff does
  not touch authority-root and required checks are green. A prose PR receives a scope attestation
  from ai-prosto without a model call (`devtools/CLAUDE.md`, "Prose is not given to the model reviewer");
  paid review is not promised.

### Task 1: Package skeleton, layout, schemas, durable writes

**Files:**
- Create: `df/__init__.py`, `df/paths.py`, `df/config.py`, `df/toml_emit.py`, `df/fsutil.py`
- Modify: `contracts/authority-root/v1/paths.env` (add `df/ tests/df/`)
- Test: `tests/df/__init__.py`, `tests/df/test_config.py`, `tests/df/test_toml_emit.py`,
  `tests/df/test_fsutil.py`

**Interfaces:**
- Produces:
  - `Layout(root: Path)` (frozen dataclass). Properties:
    - `opt`, `releases`, `staging`, `current`, `admin`, `admin_python`, `bin_dir`, `launcher`
      (`opt/bin/darkfactory`), `entry` (`opt/bin/darkfactory-entry.py`);
    - `etc`, `var`, `install_dir`, `journal`, `lock`, `generation` (`install_dir/generation`),
      `pending` (`install_dir/pending.toml`),
      `accounts` (`install_dir/accounts.toml`), `marks_dir` (`install_dir/accept`),
      `verify_dir`, `doctor_dir`, `probes_dir`, `probe_cwd`, `build_home`;
      `local_bin` (`usr/local/bin` under root; added in Task 7, R33.F23);
    - `release_dir(id) -> Path`, `admin_dir(id) -> Path`, `staging_dir(id) -> Path`
      (`staging/<id>`), `staging_tree(id) -> Path` (`staging/<id>/tree`), `quarantine`
      (`staging/.quarantine`); `mark_file(id) -> Path` (`marks_dir/<id>.toml`, Task 7).

    `default_layout()` = `Layout(Path("/"))`. Constructor refuses (`ConfigError`), if
    `root != Path(os.path.realpath(root))`.
  - `class ConfigError(Exception)`.
  - `InstallConfig(manifest_repo: str, manifest_sha: str, profile: str,
    approved_cli: Mapping[str, Path])`; `REQUIRED_CLI = frozenset({"git", "uv", "tar"})`
    (§3.7, rev 8 r5): constructor and parsing refuse `ConfigError` with names missing
    keys, therefore `approved_cli["tar"]` in Task 7 always determined; `load_install(path:
    Path) -> InstallConfig`; `parse_install(text: str) -> InstallConfig` — that also from text
    snapshot;
    `dump_install(cfg: InstallConfig) -> str`; `config_digest(cfg) -> str` (SHA-256
    `dump_install`).
  - `ReleaseEntry(id: str, digest: str, admin_digest: str, admin_python: str, status:
    Literal["allowed", "revoked"], reason: str | None)` — `admin_python` — exact version
    `X.Y.Z` administrative Python release (rev 8, r11); without key — `ConfigError`; `ReleasesConfig(releases: tuple[ReleaseEntry, ...])`;
    `load_releases(path) -> ReleasesConfig`; `dump_releases(cfg) -> str`.
  - `KNOWN_SCHEMAS: Mapping[str, str]` — name file `/etc/df` → schema, for six files §3.7
    plus `releases.toml`; `STAGE_OF: Mapping[str, int]` (`trust`, `products`, `publisher` →
    2/3).
  - `STATE_SCHEMAS: Mapping[str, str]` — service files `/var/lib/df/install`:
    `pending.toml` → `df/pending/v1`, `accounts.toml` → `df/accounts/v1`, `accept/<id>.toml`
    → `df/accept/v1`. Their parsing is equally strict: unknown schema or key — `ConfigError`.
  - `Pending(run_id: str, release_id: str, install_text: str, install_digest: str,
    previous_current: str | None)`; `load_pending(path) -> Pending | None`;
    `dump_pending(p) -> str`.
  - `Account(name: str, uid: int, gid: int, state: Literal["creating", "ready"],
    created_at: str)`; `load_accounts(path) ->
    dict[str, Account]`; `dump_accounts(...) -> str`.
  - `read_optional(path: Path) -> str | None` — common guarded reader for service files
    (regular file, no symlinks; absent — `None`); exposed in Task 7 for `load_mark`.
  - In `fsutil`:
    - `sync_file(fd: int) -> None`: macOS — `fcntl(fd, F_FULLFSYNC)`, Linux — `os.fsync`.
      Error is raised;
    - `sync_dir(fd_or_path: int | Path) -> SyncNote`: `os.fsync` on the directory descriptor. On
      macOS `F_FULLFSYNC` is then attempted; `EINVAL`/`ENOTSUP` yield
      `SyncNote.FULLFSYNC_UNSUPPORTED` (goes to evidence), any other error is raised.
      How it is built (Task 7, R33.F10, decision (a)): each such refusal also accumulates in a
      per-process set — `sync_notes() -> frozenset[int]` (`st_dev` of directories),
      `reset_sync_notes()`; primitives do not propagate `SyncNote` upward, `drive` writes the
      set to the journal (`sync-note`), Task 13 moves it to evidence;
    - `write_atomic(path: Path, text: str, mode: int = 0o644) -> None` — protocol
      `write_atomic` (Task 7, rev 8 r7): temporary file in the same directory (`O_EXCL`),
      `sync_file`, `rename`, `fault_point("renamed", path)`, `sync_dir`. Effects: `rename` →
      `sync_dir(parent)`;
    - `remove_durably(path: Path) -> None` — protocol `remove_durably`: `unlink`,
      `fault_point("unlinked", path)`, then `sync_dir` of the parent. Effects: `unlink` →
      `sync_dir(parent)`;
    - `fault_point(kind: Literal["renamed", "unlinked", "created", "chown", "chmod"], path:
      Path) ->
      None` — empty module function; the window "visible, not yet synced" (§3.3 "Synchronization").
      Called by all changes to shared state between the change itself and the parent sync —
      each "change" step in the `PROTOCOLS` table (Task 7). Failure tests (Task 9) and
      `test_primitive_protocols_match_table` replace it;
    - `sync_tree(root: Path) -> None` — `sync_file` on each file and `sync_dir` on each
      directory in the tree rooted at `root`, bottom-up; symlinks are not followed;
    - `boot_id() -> str`: Linux — `/proc/sys/kernel/random/boot_id`, macOS — `sysctl -n
      kern.bootsessionuuid`. Empty value — error;
    - `owner_uid(st: os.stat_result) -> int` — object owner for every "root or not" check
      (`receive`, `platform`, `journal`, `accept`): the only seam that tests replace
      (`fake_layout`); added in Task 7 (R33.F1).
  - `dumps(data: Mapping[str, object]) -> str` in `toml_emit` — str/int/bool/list[str]/nested
    tables/array of tables; other types — `TypeError`.

- [ ] **Step 1: Failing tests**

```python
def test_install_roundtrip(tmp_path):
    cfg = InstallConfig("andrei-shtanakov/ai-orchestrators-workspace", "a" * 40, "core",
                        {"git": Path("/usr/bin/git"), "uv": Path("/usr/local/libexec/"
                         "darkfactory/bin/uv"), "tar": Path("/usr/bin/tar")})
    p = tmp_path / "install.toml"
    write_atomic(p, dump_install(cfg))
    assert load_install(p) == cfg
    assert tomllib.loads(p.read_text())["schema"] == "df/install/v1"

@pytest.mark.parametrize("patch", [{"schema": "df/install/v2"}, {"extra": 1},
                                   {"manifest_sha": "abc"}, {"profile": ""}])
def test_install_strict(tmp_path, patch): ...  # → ConfigError, message names the key

@pytest.mark.parametrize("missing", ["git", "uv", "tar"])
def test_install_requires_git_uv_tar(missing): ...  # missing key → ConfigError with its name
def test_releases_status_closed_set(tmp_path): ...  # status="maybe" → ConfigError
def test_pending_and_accounts_strict(tmp_path): ...  # extra key, foreign schema → ConfigError

def test_layout_rejects_noncanonical(tmp_path):
    link = tmp_path / "l"; link.symlink_to(tmp_path)
    with pytest.raises(ConfigError): Layout(link)

def test_write_atomic_syncs_file_then_dir(monkeypatch, tmp_path): ...  # order calls: sync_file → rename → fault_point → sync_dir
def test_fault_point_sees_visible_unsynced_file(monkeypatch, tmp_path): ...
    # fault_point("renamed") raises exception: new file already visible, sync_dir not yet called
def test_sync_error_propagates(monkeypatch, tmp_path): ...             # os.fsync → OSError(EIO) → rises
def test_dir_fullfsync_unsupported_is_reported(monkeypatch, tmp_path): ...  # only the macOS branch
def test_boot_id_nonempty(): assert boot_id()
def test_emit_roundtrip(): assert tomllib.loads(dumps(D)) == D   # D with all types
def test_emit_rejects_float():
    with pytest.raises(TypeError): dumps({"x": 1.5})
```

- [ ] **Step 2: Run** `uv run --frozen pytest tests/df -q` → FAIL (`ModuleNotFoundError: df`)
- [ ] **Step 3: Implement** modules per Interfaces. `approved_cli` in TOML — table
  `[approved_cli]`, values — absolute paths.
- [ ] **Step 4: Run** → PASS; ruff, pyrefly.
- [ ] **Step 5: Commit** `feat(df): package skeleton, layout, schemas, durable writes`

### Task 2: Profile manifest and pins

**Files:**
- Create: `df/manifest.py`
- Test: `tests/df/test_manifest.py`, `tests/df/fixtures/manifest-profiles.toml`,
  `tests/df/fixtures/manifest-current.toml` (copy live manifest umbrella on 16.10 — for
  test refusal)

**Interfaces:**
- Produces:
  - `RepoPin(name: str, url: str, sha: str, groups: tuple[str, ...])` — `url` always
    `https://github.com/<owner>/<repo>.git`.
  - `Profile(name: str, python: str, repos: tuple[RepoPin, ...])` — `python` exact `X.Y.Z`.
  - `class ManifestError(Exception)` with field `problems: tuple[str, ...]`.
  - `manifest_url(repo: str, sha: str) -> str` =
    `https://raw.githubusercontent.com/<repo>/<sha>/workspace-manifest.toml`.
  - `fetch_manifest(repo: str, sha: str, *, opener: Callable[[str], bytes] = _https_get)
    -> bytes` — timeout 30 s, limit 1 MiB.
  - `parse_profile(data: bytes, profile: str) -> Profile`.

Section schema (proposal for umbrella, decision №2):

```toml
[df.profiles.core]
python  = "3.12.13"
members = ["devtools", "discovery", "discovery-toolkit", "disputatio", "steward", "spec-runner"]
[df.profiles.core.groups]          # uv groups by member; no entry — no groups
devtools = ["governance"]
[df.profiles.impresario]
extends = "core"
members = ["impresario"]
```

`members` — keys of `[cores]`, `[apps]` or `[tools]` entries. Refusal policy
(`ManifestError`):
- a key found in two sections;
- a member absent from the manifest;
- duplicate member — in its own list or between base and child;
- a key in `groups` that is not a profile member (taking the base into account);
- `extends` deeper than one level or cyclic.

Inheritance rules:
- the child receives `python` and `groups` from the base;
- the child's `python` may be absent or equal to the base's, otherwise — refusal;
- the child's `groups` are defined only for its own members.

`repo_url` — forms `git@github.com:o/r.git` or `https://github.com/o/r(.git)`; other host —
refusal.

- [ ] **Step 1: Failing tests**

```python
def test_core_profile_resolves():
    p = parse_profile(FIX.read_bytes(), "core")
    assert [r.name for r in p.repos] == ["devtools", "discovery", "discovery-toolkit",
                                         "disputatio", "steward", "spec-runner"]
    assert p.repos[0].url == "https://github.com/andrei-shtanakov/devtools.git"
    assert p.repos[0].groups == ("governance",) and p.python == "3.12.13"

def test_impresario_extends_core(): ...   # 7 repos, impresario last; python and groups from base
def test_non_member_entry_without_sha_ignored(): ...   # entry outside profile with tag — not a refusal

def test_current_manifest_names_every_bad_entry():
    with pytest.raises(ManifestError) as e:
        parse_profile(CURRENT.read_bytes(), "core")   # after adding the profile section
    msgs = "\n".join(e.value.problems)
    for name in ("devtools", "discovery", "discovery-toolkit", "disputatio",
                 "steward", "spec-runner"):
        assert name in msgs                           # Review Focus 2: all, not first

@pytest.mark.parametrize("case", ["tag-only", "short-sha", "branch-in-sha", "no-profile",
                                  "unknown-member", "dup-key", "extends-cycle",
                                  "extends-two-levels", "dup-member-base-child",
                                  "groups-for-non-member", "child-python-differs",
                                  "gitlab-host", "python-minor-only"])
def test_profile_refusals(case): ...      # → ManifestError

def test_fetch_uses_raw_sha_url_and_caps_size(): ...  # opener-stub: URL, >1 MiB → refusal
```

- [ ] **Step 2: Run** `uv run --frozen pytest tests/df/test_manifest.py -q` → FAIL
- [ ] **Step 3: Implement**; problems accumulate in a list, refusal — one exception.
- [ ] **Step 4: Run** → PASS
- [ ] **Step 5: Commit** `feat(df): manifest profile parsing with strict SHA pins`

### Task 3: Canonical digest, ACL and reception tree stream

**Files:**
- Create: `df/digest.py`, `df/acl.py`, `df/receive.py`
- Test: `tests/df/test_digest.py`, `tests/df/test_acl.py`, `tests/df/test_receive.py`

**Interfaces:**
- Consumes: `sync_file`, `sync_dir` (Task 1).
- Produces:
  - `class TreeError(Exception)`.
  - `tree_digest(root: Path, *, exclude: frozenset[str] = frozenset({"release.json"}))
    -> str` — `"sha256:<hex>"`. Applied only to trees root-owned and inaccessible to the
    builder (final copy, administrative code, trusted checkout). Read errors (as built in
    Task 7): `TreeError` — only `ENOENT`/`ENOTDIR` (tree changed during traversal); any
    other `OSError` is raised as-is — `read_facts` turns it into `StepFailed("facts")`,
    not a cleanup. Effects: none.
  - `open_regular(path: Path) -> int` — common opener for files from an untrusted tree
    (`O_NOFOLLOW|O_NONBLOCK`, `fstat` — regular file, otherwise `TreeError`); also used by
    the `df/inputs.py` readers (Task 7).
  - `check_name(name: bytes) -> str` — common name validator for digest and reception.
  - In `acl.py`:
    - `acl_present_fd(fd: int) -> bool`, `acl_present_path(path: Path) -> bool`. macOS:
      `acl_get_fd_np` / `acl_get_link_np` via `ctypes` (libSystem), `ACL_TYPE_EXTENDED`;
      `ENOENT` from the function means "no ACL". Linux: `os.listxattr(..., follow_symlinks=
      False)` contains `system.posix_acl_access` or `system.posix_acl_default`. Any
      other error — `OSError` propagated. The caller treats it as a refusal (§3.10).
  - `CopyLimits(max_bytes: int = 8 << 30, max_stream_bytes: int = 9 << 30, max_objects: int
    = 500_000, max_depth: int = 64, max_path: int = 4096, max_pax: int = 64 << 10,
    max_seconds: float = 1800.0, reap_seconds: float = 10.0)`.
  - `PAX_USED = frozenset({"path", "linkpath", "size"})`; `PAX_IGNORED = frozenset({"mtime",
    "atime", "ctime", "uid", "gid", "uname", "gname", "LIBARCHIVE.creationtime"})`.
  - `BoundedReader(fd: int, *, deadline: float, max_bytes: int)`; `read_exact(n: int) ->
    bytes` — non-blocking `fd`, waiting via `select.select` for no more than `deadline -
    time.monotonic()`; deadline, stream end, `max_bytes` exceeded — `TreeError`.
    `read_some() -> bytes` — one read up to 64 KiB with the same deadline and counter; `b""` — EOF.
    The only place that reads the stream.
  - `class Producer(Protocol)` — the entire producer launch chain (§3.3 p. 3, "Lifecycle"):
    `fd: int` — its stdout; `wait(timeout: float) -> int` — exit code of the direct child,
    timed out — `TreeError`; `end() -> None` — terminate the entire chain and verify that
    nothing is left of it, otherwise `TreeError`. Implementation for `df-build` —
    `SpawnedProducer` (Task 5); tests for this task use `LocalProducer` (same user,
    `start_new_session=True`, `end` — `killpg` + `wait`).
  - `receive_tree(producer: Producer, dst_parent: Path, name: str, *, limits: CopyLimits =
    CopyLimits(), _hook: Callable[[str, str], None] = _noop) -> None` — the receiving side §3.3
    p. 3. `producer.fd` is read only via `BoundedReader`. `dst_parent` — trusted root directory;
    `dst_parent/name` must not exist; on return it is root-owned `0700`.
    **The producer lifecycle belongs to the function:** after EOF — `producer.wait(<remaining
    deadline>)`, code ≠ 0 — `TreeError`; in `finally` — `producer.end()` on any outcome.
    On failure `TreeError` is raised; the partial copy (root `0700`) remains — the function
    deletes nothing, the remainder is removed by route `copy-partial` or `cleanup` (rev 8, r9:
    leaf without hidden effects). **The function receives no source paths** and does not import
    `tarfile`. Effects: `created` → `SpawnedProducer.end()` → `created` → `sync_tree(R)`
    → `sync_dir(parent)` — partial copy; `producer.end()` in `finally` around reading the
    stream (in installation `producer` is `SpawnedProducer`); directories `0755`, copy complete; p. 5.
    Both synchronizations of the `accept_copy` protocol belong to this function; the caller
    adds none of its own (rev 8, r10).
  - `remove_own_tree(parent: Path, name: str) -> None` — deletion of a **root-owned closed
    tree** (partial copy — on the next route `copy-partial` or `cleanup`;
    unregistered release; `admin/<id>`), protocol `remove_own_tree`
    (rev 8 r7): `shutil.rmtree(name, dir_fd=<parent descriptor>)`, `fault_point("unlinked",
    parent/name)`, `sync_dir(<parent descriptor>)` — **before return**: the following rollback
    durably deletes `pending.toml`, and without this an OS crash would return the tree without it
    (S1-R7-N1). Precondition — root is the tree root owner, otherwise `TreeError`; root mode
    does not matter (rollback after `chmod 0755` in the `verify` step, §3.3). That the id is
    not recorded in `releases.toml` is guaranteed by the caller (`cleanup` refuses on write).
    Builder trees are not deleted by this function (they are cleaned by `cleanup_tree`, Task 5).
    Effects: `unlink` → `sync_dir(parent)`.
  - `remove_empty_dir(parent: Path, name: str) -> None` — protocol `remove_empty_dir` (rev 8
    r8): `lstat(name, dir_fd=<parent>)` — directory root, otherwise `TreeError`; `os.rmdir(name,
    dir_fd=…)` (non-empty — `TreeError`), `fault_point("unlinked")`, `sync_dir(<parent>)`.
    Absent object — `TreeError`: the route sets the skip condition, not the primitive.
    Effects: `unlink` → `sync_dir(parent)`.
  - `resolve_link_in_tree(tree: Path, logical_root: PurePosixPath, link_rel: PurePosixPath)
    -> PurePosixPath` — relative path to the final symlink target inside the tree, or `TreeError`.
    Called only during the final copy. Algorithm:
    1. The logical target path is built from the symlink text: absolute text is taken as-is,
       relative — from the logical symlink directory.
    2. The path is parsed component by component left-to-right with a stack: `.` is skipped, `..`
       removes the top element. Attempting to go above `logical_root`, or a first absolute path
       component that does not match `logical_root`, — refusal.
    3. Each intermediate and final component is verified with `os.lstat` in `tree`. If a
       component is a symlink, its text is substituted by the same rule and parsing continues.
    4. Hop counter > 40 — refusal (cycle); absent component — refusal (dangling target).
    5. Host `realpath` and `startswith` are not used.
  - `check_links(tree: Path, logical_root: PurePosixPath) -> list[str]` — all symlinks in the
    tree via `resolve_link_in_tree`. Effects: none.

Digest algorithm (normatively, §3.5):
- traverse with `os.scandir` without following symlinks;
- elements are sorted by their UTF-8 relative path in bytes (`/`-separator);
- element record: `type \0 path \0 mode \0 payload \n`, where `type ∈ {f, d, l}`;
  `mode = "x"` if the file has any execute bit set, otherwise `"-"` (for `d` and `l` — `"-"`);
  `payload` — hex SHA-256 of content for `f`, symlink target bytes as-is for `l`, empty for `d`;
- digest = SHA-256 of the concatenation of all records.

`check_name` refuses (`TreeError`) on:
- name not valid UTF-8 or containing `\n`;
- two paths in the same directory that are equal after NFC normalization (on APFS they would collide).

`receive_tree` (normatively, §3.3 p. 3; format prototype verified against bsdtar 3.5.3 —
`r3-local-check/rtar.py`, not committed to the repo):
1. `os.mkdir(name, 0o700, dir_fd=<parent>)` — before the first stream byte; root opened as
   `root_fd`.
2. Headers read in 512-byte blocks via `read_exact`:
   - zero block — end; a second zero block is required. After both zero blocks **drain until EOF**
     via `read_some` (same deadline and `max_stream_bytes`): only NUL bytes are allowed, otherwise
     `TreeError("data after end of archive")`. Only after EOF — `producer.wait` and code 0;
   - checksum is verified; numeric field — only `[0-7]` with trailing spaces/NUL;
     otherwise `TreeError` (no `ValueError` propagated);
   - type `x`: `size ≤ max_pax` is verified **before** reading body; two consecutive `x` — refusal.
     `parse_pax(body: bytes) -> dict[str, bytes]` — record `<length> <key>=<value>\n`:
     length `[1-9][0-9]*` counts the entire record and exceeds its own prefix by ≥ 2; record fits
     entirely in the body and ends with `\n`; key non-empty, ASCII, no duplicates; position
     strictly increases (§3.3 p. 3, rev 8 r5). Duplicate check uses a separate `seen` set over all
     encountered keys, including ignored ones; "a previous `x` record existed" is a separate
     reader flag, not the non-emptiness of the `parse_pax` result (rev 8 r6). `size` — only
     `[0-9]{1,20}`. Anything else — `TreeError`. Keys from `PAX_USED` are applied to the next
     record, from `PAX_IGNORED` are skipped, others — `TreeError` with the key name. Type `g` —
     refusal;
   - regular file body is read in chunks ≤ 1 MiB within `max_bytes`; padding to 512 alignment —
     also via `read_exact`.
3. Name normalization — one function `member_path(raw: bytes, is_dir: bool) -> tuple[str,
   ...]` for names and symlink targets: strip one leading `./`, for directories strip one trailing
   `/`; length ≤ `max_path`. Empty result — **root record**: only type `5` allowed and only as
   the first record; permissions are not applied. For each record:
   - name: components pass `check_name`, no empty, `.`, or `..`; depth ≤ `max_depth`;
   - parent: path components traversed from `root_fd` by opening `O_RDONLY|O_DIRECTORY|
     O_NOFOLLOW` relative to the previous descriptor. Each component must be a directory
     already created by this reception (set of accepted directories kept in memory);
   - `DIRTYPE` — `os.mkdir(leaf, 0o700, dir_fd=parent_fd)`; `0o755` permissions are set after
     the last member so the directory is not traversable prematurely;
   - `REGTYPE` — `os.open(leaf, O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW, 0o600, dir_fd=…)`,
     body — exactly `size` bytes via `read_exact` in chunks ≤ 1 MiB, then padding to 512;
     then `fchmod` (`0o755` if any execute bit is set in the `mode` header field, otherwise
     `0o644`) and `sync_file`;
   - `SYMTYPE` — `os.symlink(<linkpath>, leaf, dir_fd=…)`, text as raw bytes;
   - `LNKTYPE` — target (via `member_path`) must be a previously accepted regular file from this
     stream. Content is copied from the source into a new inode (via open descriptors to both);
     record body, if `size > 0`, is read and discarded;
   - other types (`3`, `4`, `6`, `7`, GNU `L`/`K`/`S`) — refusal;
   - owners, `uname`/`gname`, xattrs and ACLs are not applied.
4. Limits `max_objects`, `max_bytes`, `max_stream_bytes` and deadline are enforced inside
   `read_exact` and counters, not after emitting a record.
5. After the stream and `producer.end()`, directories receive `0o755` (except the root); then
   `sync_tree(dst_parent/name)` (root included — its mode) — the `sync_tree` step of the
   `accept_copy` protocol (rev 8 r7); then `sync_dir(dst_parent)` — its final step. No other
   synchronizations are added to the copy — neither here nor at the caller (rev 8, r10).

Points `_hook(point, rel)` (only tests): `member`, `mid-copy`.

- [ ] **Step 1: Failing tests**

```python
def test_digest_stable_and_order_independent(tmp_path): ...  # two trees, different creation order
def test_digest_sensitive_to_exec_bit_content_link_target(tmp_path): ...
def test_digest_excludes_release_json(tmp_path): ...
def test_digest_refuses_newline_name_fifo_nfc_collision(tmp_path): ...   # Review Focus 4
def test_acl_absent_on_fresh_file(tmp_path): assert not acl_present_path(tmp_path / "f")
def test_acl_detected(tmp_path): ...   # macOS: chmod +a "everyone allow write"; Linux: setfacl, if available, otherwise skip with reason

LR = PurePosixPath("/opt/df/releases/abc-macos-arm64-1")   # logical root, not exists
def producer(tmp_path, data: bytes | None = None, *, argv=None) -> LocalProducer: ...
    # fixture: LocalProducer over a process run as the current user, streaming data or
    # current tar by argv
def tar_bytes(members: Sequence[Member], *, pax: Mapping[int, bytes] = {}) -> bytes: ...
    # tests/df/tarlit.py (rev 8 r7, S1-R7-N2): LITERAL ustar generator without tarfile —
    # exactly the listed records in the given order, no implicit root or parent records;
    # pax[i] — raw x-header body before record i (any, including incorrect);
    # checksums are correct, two zero blocks at the end. Member = (name, type|mode,
    # data|target). Positive examples list each parent directory themselves
def test_tar_bytes_is_literal(tmp_path): ...
    # system tar -tvf over tar_bytes([...]) == the listed names and types, no additions
def test_receive_requires_producer_protocol(tmp_path): ...
    # strict fake without end() or fd → TypeError before reading; a plain Popen is not accepted
def test_receive_normalizes_modes_and_keeps_root_closed(tmp_path):
    receive_tree(producer(tmp_path, tar_bytes([("a", 0o4777, b"x")])), rel, "r")
    assert stat.S_IMODE((rel / "r/a").stat().st_mode) == 0o755
    assert stat.S_IMODE((rel / "r").stat().st_mode) == 0o700
@pytest.mark.parametrize("member", ["../x", "/abs", "a/../../x", "./..", "a//b"])
def test_bad_names_refused(tmp_path, member): ...
@pytest.mark.parametrize("tree", ["empty", "full"])
def test_real_tar_stream_accepted(tmp_path, tree): ...
    # system tar with TAR_FLAGS[detect_platform()]: root record "./", directories "d/",
    # long (>100 byte) and non-ASCII name, hard and symbolic link; digest = source
@pytest.mark.parametrize("case", ["root-not-dir", "root-not-first", "root-twice"])
def test_root_record_rules(tmp_path, case): ...
@pytest.mark.parametrize("key", ["SCHILY.xattr.user.k", "GNU.sparse.size", "hdrcharset"])
def test_unknown_pax_key_refused(tmp_path, key): ...
def test_symlink_as_intermediate_dir_refused(tmp_path): ...
    # members: "d" SYMTYPE -> /tmp/outside; "d/f" REGTYPE → refusal; nothing created in /tmp/outside
def test_device_fifo_sparse_refused(tmp_path): ...
def test_hardlink_to_unaccepted_target_refused(tmp_path): ...
def test_hardlink_becomes_independent_file(tmp_path): ...
def test_parent_must_come_from_stream(tmp_path): ...   # "a/b" without member "a" → refusal
@pytest.mark.parametrize("limit", ["max_objects", "max_bytes", "max_stream_bytes",
                                   "max_depth", "max_path"])
def test_limits_refuse_and_reap_producer(tmp_path, limit): ...
    # TreeError; producer.end() triggered, producer not alive; partial copy root 0700 in
    # place — removed by route (S1-R10-N3)
def test_silent_producer_with_open_stdout_hits_deadline(tmp_path): ...
    # producer writes 10 bytes and sleeps; refusal after max_seconds+ε, process killed
def test_oversized_pax_refused_before_body_read(tmp_path): ...
    # x-header size=8 GiB with correct checksum, followed by 16 MiB data: refusal
    # in under 1 s, ≤ 1024 bytes read, reason — pax size limit, not checksum
@pytest.mark.parametrize("case", ["bad-checksum", "non-octal-size", "truncated-body",
                                  "missing-second-zero-block", "producer-exit-1"])
def test_malformed_stream_is_tree_error(tmp_path, case): ...
@pytest.mark.parametrize("body", [b"0 mtime=x\n", b"99 a=b\n", b"9 mtime=x", b"6 =xy\n",
                                  b"010 mtime=1\n", b"11 size=-1\n", b"12 path=a\n12 path=b\n",
                                  b"11 mtime=1\n11 mtime=2\n"])
def test_malformed_pax_record_refused_fast(tmp_path, body): ...
    # separate process with timeout=5: TreeError in under 1 s, producer.end() triggered,
    # partial copy in place
    # (S1-R5-N5: zero length caused infinite loop in parsing outside the deadline reader)
def test_two_pax_headers_with_ignored_keys_only_refused(tmp_path): ...
    # x{mtime} + x{mtime} + regular file → TreeError("two pax headers") (S1-R6-N3);
    # positive control: one x{mtime} + regular file → accepted
def test_receiver_never_imports_tarfile(): ...   # "tarfile" not in sys.modules after import df.receive in a clean process
def test_pax_ignored_owner_keys_not_applied(tmp_path): ...
    # x{uid=0, gid=0, uname=root, gname=wheel, mtime} + file → accepted; owner — current
    # user, mode normalized (PAX_IGNORED)
@pytest.mark.parametrize("key", ["SCHILY.xattr.user.x", "LIBARCHIVE.xattr.user.x",
                                 "SCHILY.acl.access"])
def test_pax_xattr_acl_keys_refused(tmp_path, key): ...   # TreeError with key name; nothing deleted
def test_refused_receive_removes_nothing(monkeypatch, tmp_path): ...
    # S1-R9-N1: refusal mid-stream → TreeError, partial copy root 0700 in place;
    # patch fsutil/shutil: not a single unlink/rmtree/rmdir from receive_tree
def test_existing_destination_refused(tmp_path): ...
def test_remove_own_tree_refuses_foreign_owner(tmp_path): ...  # not root owner → TreeError
def test_remove_own_tree_accepts_0755_root(tmp_path): ...      # rollback after chmod 0755 (S1-R4-N2)
def test_end_padding_drained_before_wait(tmp_path): ...
    # system tar output + 1 MiB NUL after end (larger than pipe buffer): accepted, no
    # deadline refusal; prototype r4-local-check/rtar.py
def test_data_after_end_refused(tmp_path): ...       # non-NUL byte after two zero blocks
def test_padding_counts_toward_stream_cap(tmp_path): ...   # alignment beyond max_stream_bytes → refusal
def test_forked_producer_ended(tmp_path): ...
    # wrapper spawns producer and does not wait for it: after receive_tree returns (refusal on
    # deadline) producer is not alive; duplicate with kill() on one descendant leaves it alive
@pytest.mark.parametrize("target", [
    "/etc/passwd",
    "../../outside",
    "/opt/df/releases/other/x",
    f"{LR}/../../../../etc/passwd",          # string prefix matches — still a refusal
    f"{LR}/a/../../x",
    f"{LR}x/y",                              # prefix without separator
])
def test_escaping_link_refused(tmp_path, target): ...
def test_escape_via_link_chain_refused(tmp_path): ...  # a -> b (inside), b -> /etc: refusal on both a and b
def test_escape_via_intermediate_dir_link_refused(tmp_path): ...  # d -> /tmp; symlink f -> d/x
def test_link_cycle_refused(tmp_path): ...             # a -> b, b -> a
def test_dangling_link_refused(tmp_path): ...
def test_internal_absolute_link_kept_verbatim(tmp_path):
    members = [("python", DIR), ("python/cpython-3.12.13-x", DIR),
               ("python/cpython-3.12.13-x/bin", DIR),
               ("python/cpython-3.12-x", SYM, f"{LR}/python/cpython-3.12.13-x")]
    receive_tree(producer(tmp_path, tar_bytes(members)), rel, "r")
    assert os.readlink(rel / "r/python/cpython-3.12-x") == f"{LR}/python/cpython-3.12.13-x"
    assert check_links(rel / "r", LR) == []
def test_member_without_received_parent_refused(tmp_path): ...
    # the same archive without record "python" → TreeError (parent not created by this reception)
def test_receive_then_digest_equals_source_digest(tmp_path): ...
def test_noncanonical_logical_root_refused(tmp_path): ...   # Review Focus 5: "/opt/df/./r", "/opt//df/r"
```

- [ ] **Step 2: Run** → FAIL
- [ ] **Step 3: Implement** per algorithms above.
- [ ] **Step 4: Run** → PASS
- [ ] **Step 5: Commit** `feat(df): canonical digest, ACL probe, tree receive from stream`

### Task 4: Journal installation, lock writers, counter generations

**Files:**
- Create: `df/journal.py`
- Test: `tests/df/test_journal.py`

**Interfaces:**
- Consumes: `write_atomic`, `Layout` (Task 1).
- Produces:
  - `writer_lock(layout: Layout) -> ContextManager[int]` — `fcntl.flock(LOCK_EX|LOCK_NB)` on
    `layout.lock` (root-owned, `0600`, created on first installation); returns the descriptor.
    Lock taken — `StepFailed("lock", "another administrative operation is in progress")`, no
    waiting. Taken only by writers (`init`, `install`, `models set`), **before** reading shared
    state and held until the command ends (§3.3 "Consistent reading"). No shared mode.
  - `generation_begin(layout) -> None` / `generation_end(layout) -> None` — under
    `writer_lock`: the number in `layout.generation` (root-owned, `0644`, missing file means 0)
    becomes odd / even, `write_atomic`. `begin` when already odd (interrupted writer) leaves it
    odd; `end` when already even — programming error.
  - `Stable(value: T, generation: int)`, `Transitional(generation: int)` (frozen, generic on
    `T`) — typed result of a §3.3 "Consistent reading" read.
  - `read_consistent(layout, read: Callable[[], T], *, attempts: int = 3) -> Stable[T] |
    Transitional` — for readers: `g1` → `read()` → `g2`. Odd `g1` — `Transitional(g1)` without
    calling `read`; `g1 != g2` — retry, after `attempts` — `StepFailed("snapshot", "state
    is changing")`. Lock is not opened. The consumer decides: `doctor` reports a transitional
    state (Task 12), other commands refuse (Task 9).
  - `Step(name: str, check: Callable[[], bool], do: Callable[[], None])` — `check()` = "fact
    already achieved".
  - `class StepFailed(Exception)` (fields `step`, `detail`); `class NeedsHuman(Exception)` (field
    `instruction`) — halts `init` before external actions (§3.3).
  - `run_steps(steps: Sequence[Step], journal: Path, *, run_id: str,
    fail_after: str | None = None) -> None` — caller already holds `writer_lock`. Only for
    preparatory steps 1–3 of Task 9; reception is driven by `drive` (Task 7).
  - `journal_event(journal: Path, *, run_id: str, step: str, event: str, detail: str = "")
    -> None` — the same append-write used by `drive`.
  - `read_journal(journal: Path) -> list[dict[str, object]]` — for displaying the audit log only.

Semantics:
- For each step: if `check()` → record `skip`; otherwise record `start` → `do()` → `check()`
  must become true, otherwise `StepFailed`. Then record `done`.
- Records — JSON lines (`ts`, `run_id`, `step`, `event`, `detail`), append-written with `sync_file`.
  Journal `0600` root-owned.
- The decision "whether to run a step" is made **only by `check()`**; the journal is an audit log.
- `fail_after` — tests only: raises `_Interrupted` after `do()` for the step with this name,
  before `done`. Not output in the CLI.

- [ ] **Step 1: Failing tests**

```python
def test_rerun_after_interrupt_resumes_by_fact(tmp_path): ...  # fail_after="b" → retry: a skip, b skip (fact exists), c done
def test_journal_record_alone_does_not_skip(tmp_path): ...     # done in journal, check()=False → step is run
def test_postcheck_false_fails(tmp_path): ...
def test_writer_lock_second_process_refused(tmp_path): ...     # second process holds flock
def test_generation_parity(tmp_path): ...                      # 0 → begin 1 → end 2; begin when 1 → 1
def test_reader_rejects_changed_generation(tmp_path): ...
    # read() inside changes generation (simulates writer): retry; three times → "state is changing"
def test_reader_aba_not_accepted(tmp_path): ...
    # writer A→B→A between reads: numbers differ, snapshot not accepted
def test_reader_odd_generation_is_transitional(tmp_path): ...   # Transitional(g), read() not called
def test_reader_never_opens_lock(tmp_path): ...   # audit hook: no open events for layout.lock
def test_needs_human_stops_without_done(tmp_path): ...
```

- [ ] **Step 2–4:** FAIL → implement → PASS
- [ ] **Step 5: Commit** `feat(df): install journal (audit only), writer lock, generation counter`

### Task 5: Platform, account `df-build`, trusted path, launch from roles

**Files:**
- Create: `df/platform.py`
- Test: `tests/df/test_platform.py` (unit: argv, parsing outputs), `tests/df/fixtures/sudo-l/`
  (outputs `sudo -l -U` both OS, removed when implementation), `tests/df/test_platform_root.py`
  (marker `root`, Task 13)

**Interfaces:**
- Consumes: `Account`, `load_accounts`, `dump_accounts`, `write_atomic`, `sync_dir` (Task 1);
  `acl_present_path` (Task 3).
- Produces:
  - `PlatformName = Literal["macos-arm64", "linux-x86_64"]`;
    `detect_platform() -> PlatformName` (otherwise `ConfigError`).
  - `create_build_user(layout: Layout) -> Account` — §3.2 and §3.3 "Account creation — by
    intent".
    - No entry in `accounts.toml`, but name `df-build` exists in the system → `StepFailed(
      "build-user", "user df-build exists but was not created by darkfactory: delete or
      rename it")`.
    - No entry and no name → pick free UID/GID and **first** write
      `Account(state="creating", uid, gid)` via `write_atomic`. Then OS commands — per
      `ACCOUNT_ATTRS` data (below), one command per element.
  - `ACCOUNT_ATTRS: Mapping[PlatformName, tuple[AttrOp, ...]]`, `AttrOp(kind:
    Literal["group", "user"], attr: str, value: Callable[[Account, Layout], str])` (rev 8
    r6, §3.3 "Recording user and groups — set attributes"). Order = command order:
    - macOS (UID/GID in 400–499): group — `RecordName` (`dscl . -create /Groups/df-build`),
      `PrimaryGroupID=<gid>`; user — `RecordName` (`dscl . -create
      /Users/df-build`), `Password='*'`, `UserShell=/usr/bin/false`, `IsHidden=1`,
      `PrimaryGroupID=<gid>`, `NFSHomeDirectory=<home>`, `UniqueID=<uid>`; each attribute —
      separate `dscl . -create /Users/df-build <attr> <value>`;
    - Linux: group — one command `groupadd --system --gid <gid> df-build`; user —
      one command `useradd --system --uid <uid> --gid df-build --home-dir <home>
      --no-create-home --shell /usr/sbin/nologin df-build`. Attributes (`uid`, `gid`,
      `home`, `shell`) are read via `getent`; `shadow` entry is not part of the intent.
  - `read_record(kind, name) -> dict[str, str] | None` — `dscl . -read` (macOS), `getent
    passwd|group` (Linux); no entry — `None`; read error — `StepFailed`, not "no".

      Before creating the account: the intent home path and `home.parent / HOME_TMP_NAME` must
      be absent, otherwise `StepFailed("build-user", "directory <path> exists and was not created
      by darkfactory")`.
    - Home directory (§3.3 "Home directory is created entirely under a temporary name", rev
      8 r5): `HOME_TMP_NAME = ".df-build-home.creating"`; `mkdir(tmp, 0o700)` relative to the
      parent descriptor (`O_EXCL` semantics of `mkdir`), `fchown(uid, gid)`, `fchmod(0o700)`,
      `sync_dir(tmp)`, `rename_noreplace(parent_fd, HOME_TMP_NAME, home.name)`,
      `sync_dir(parent)`.
    - Entry `creating` → group, then user (rev 8 r6): no entry — all `ACCOUNT_ATTRS` commands
      in order; entry exists and each **present** attribute matches the intent — run commands
      only for absent ones; present attribute with a different value — `StepFailed("build-user",
      "<kind> df-build: <attr> = <fact>, intent <value>")`, nothing changed. A partial entry is
      the intent's own work: when its entry name did not exist (verified above), only root
      creates the entry. Home directory: if `HOME_TMP_NAME` exists as an **empty** directory
      (not a symlink, owned by root or the recorded UID) — `rmdir` and recreate; non-empty —
      `StepFailed`. Home path exists — accepted only if not a symlink, owner — recorded UID,
      `0700`; otherwise `StepFailed` (foreign directory, including root-owned, is not reassigned).
  - `rename_noreplace(dir_fd: int, src: str, dst: str) -> None` — macOS
    `renamex_np(..., RENAME_EXCL)`, Linux `renameat2(..., RENAME_NOREPLACE)` via `ctypes`;
    `EEXIST` and syscall absence — `StepFailed`, not plain `rename`.

    Then `account_problems(account)`; empty → record `state="ready"` (`write_atomic`). Otherwise
    — `StepFailed` with the list, entry remains `creating`. The accepted home directory is
    anchored before `ready`: created — `sync_dir(parent)` after `rename_noreplace`, found on
    retry — `settle_on_acquire` on acquisition (Task 7, source `home_parent`). The function
    itself does not `sync` before `ready`: the reference model `r18-local-check/account.py`
    anchors only there too (rev 8 r6).
  - `ADMIN_GROUPS = frozenset({"root", "wheel", "admin", "sudo", "adm"})`.
  - `account_problems(account: Account) -> list[str]` — **intent conformance**: OS facts
    against the record, **independent of `state`** (§3.3 "Account creation"). §3.2 checks:
    - `pwd`: UID = recorded and ≠ 0; no other name has this UID;
    - primary group — `df-build` with the recorded GID;
    - `os.getgrouplist` does not intersect `ADMIN_GROUPS` or GID 0;
    - shell ∈ {`/usr/bin/false`, `/usr/sbin/nologin`, `/sbin/nologin`};
    - home directory: owner `df-build`, `0700`;
    - `sudo_rules("df-build") == "none"`.
  - `verify_build_user(layout: Layout) -> list[str]` — **readiness**: entry exists, `state =
    "ready"`, and `account_problems` is empty. Empty list = ready; the sole prerequisite for
    launching a process as `df-build`.
  - `sudo_rules(name: str) -> Literal["none", "some", "unknown"]` — `LC_ALL=C sudo -n -l -U
    <name>`. `"none"` — only when exit code 0 and the exact phrase "is not allowed to run sudo"
    (verified against fixtures from both OSes). Otherwise — `"unknown"`, which is a problem, not
    "no rights".
  - `whoami_as(user: str) -> tuple[int, int]` — positive control: `run_as(user,
    ["/usr/bin/id", "-u"], env={"PATH": "/usr/bin:/bin", "LANG": "C"}, cwd=Path("/"),
    network=False, timeout=10.0)` and the same with `-g`. Non-zero exit, `launched=False` or
    empty output — `StepFailed`.
  - `spawn_as(user: str, argv: Sequence[str], *, env: Mapping[str, str], cwd: Path,
    network: bool, reap_seconds: float = 10.0) -> SpawnedProducer` — same launch mechanism as
    `run_as`, but stdout is returned as a stream (for `receive_tree`). `Popen` with
    `start_new_session=True`, `stdin=DEVNULL`: without a controlling terminal `sudo` does not
    create a pseudo-terminal. Launch verification: the process did not exit with the mechanism
    code (`sudo`/`setpriv`/`sandbox-exec`) within the first 2 s.
  - `SpawnedProducer` implements `Producer` (Task 3): `fd` — stdout; `wait(timeout)` —
    `Popen.wait`; `end` — below.
  - `SpawnedProducer.end() -> None` — step `process(df-build)` of the `accept_copy` protocol
    (rev 8, r10): `os.killpg(pid, SIGKILL)` (no session — not an error), then
    `reap_user_processes(user)` for descendants that left the session, then `Popen.wait(
    reap_seconds)`; any process remaining with UID `user` — `TreeError`. Effects:
    `reap_user_processes()`.
  - `TAR_FLAGS: Mapping[PlatformName, tuple[str, ...]]` — §3.3 p. 3: macOS `("--format",
    "pax", "--no-mac-metadata", "--no-xattrs", "--no-acls", "--no-fflags",
    "--no-read-sparse")`, Linux
    `("--format=pax", "--no-xattrs", "--no-acls", "--no-selinux")`.
  - `CLEANER_ARGV(root: Path) -> list[list[str]]` = `[["/bin/chmod", "u+rwx", str(root)],
    ["/usr/bin/find", str(root), "-mindepth", "1", "-type", "d", "!", "-perm", "-u+rwx",
    "-exec", "/bin/chmod", "u+rwx", "{}", ";"], ["/usr/bin/find", str(root), "-mindepth",
    "1", "-delete"]]` — §3.3 "Cleanup" (rev 8, r4): root is opened by a separate command,
    nested directories — immediate form `;`. Cross-checked against BSD find
    (`r4-local-check/cleaner.sh`); GNU find verified in CI (Task 13).
  - `cleanup_tree(layout: Layout, parent: Path, name: str, *, quarantine_label: str | None,
    budget: float = 300.0) -> Literal["removed", "quarantined", "failed"]`:
    1. root opens `parent` (`O_RDONLY|O_DIRECTORY|O_NOFOLLOW`) and holds `pfd`;
    2. `os.stat(name, dir_fd=pfd, follow_symlinks=False)`: no — `"removed"` (variant
       `absent`); reference or not directory — `os.unlink(name, dir_fd=pfd)`,
       `fault_point("unlinked", …)`, `sync_dir(pfd)` — **before return**, `"removed"`
       (variant `link`, rev 8 r11);
    3. `run_as("df-build", argv, env={"PATH": "/usr/bin:/bin", "LANG": "C"},
       cwd=layout.build_home, network=False, timeout=<remaining budget>)` for all three
       commands `CLEANER_ARGV(parent / name)` in sequence;
    4. `os.rmdir(name, dir_fd=pfd)`, `fault_point("unlinked", …)`; success — `sync_dir(pfd)`,
       `"removed"` (variant `tree`);
    5. otherwise (timeout, code ≠ 0, `ENOTEMPTY`): when `quarantine_label` — `os.rename(name,
       f"{quarantine_label}.{n}", src_dir_fd=pfd, dst_dir_fd=<quarantine fd>)`,
       `fault_point("renamed", …)`, `sync_dir(<quarantine fd>)`, then `sync_dir(pfd)` —
       destination first: the name is durably in quarantine before it leaves `parent`;
       `"quarantined"` (variant `quarantine`); without it — `"failed"` (variant `failed`):
       the name/tree remains in `parent`, its root was not changed, but the cleaner may have
       already altered modes and partially deleted content — this is a `df-build` tree; root
       does not trust it; the caller (`retry_quarantine`) leaves the name until next time.
    Protocol `cleanup_tree` — with variants (rev 8, r11); variant selected by its condition
    (`VARIANT_WHEN`, rev 8 r12; literal, r13): variant `absent` — name does not exist; variant
    `link` — symlink or not a directory; variant `tree` — directory; all cleaner commands
    exit code 0 within the deadline and `rmdir` succeeds (environment); variant `quarantine` —
    directory; cleanup did not succeed (a cleaner command exceeded the deadline or returned code
    ≠ 0, or `rmdir` returned `ENOTEMPTY`; environment), `quarantine_label` present; variant
    `failed` — directory; cleanup did not succeed (same conditions), `quarantine_label=None`.
    Selection as a function — `cleanup_tree_variant(obj, cleaner, rmdir, label)` in
    `install_table.py`; after failed cleaner commands `rmdir` is not called. Observation
    boundary — changes and synchronization of root, and launches from `df-build`
    (`run_as(df-build)+`: everything the cleaner changes inside the tree). Model executes
    `tree` and `quarantine` (cleaner outcome — branching); `link`, `absent`, `failed` —
    `NOT_MODELED` with reason.
    Effects (`tree`): `run_as(df-build)+` → `unlink` → `sync_dir(parent)`.
    Effects (`link`): `unlink` → `sync_dir(parent)`.
    Effects (`quarantine`): `run_as(df-build)+` → `renamed` → `sync_dir(quarantine)` → `sync_dir(parent)`.
    Effects (`absent`): none.
    Effects (`failed`): `run_as(df-build)+`.

    No other root operations on the tree: the function does not open, list or delete anything
    inside `parent/name`.
  - `cleanup_build_home(layout: Layout, rel: str, *, budget: float = 300.0) ->
    Literal["removed", "absent"]` — protocol `cleanup_build_home` (rev 8, r9), leaf of route
    `verify`; `rel` — one name (`tmp`, `cache`) inside `layout.build_home` (the `df-build`
    directory). Everything — from `df-build` via `run_as`; root does nothing with these paths:
    1. `["/usr/bin/find", str(build_home), "-mindepth", "1", "-maxdepth", "1", "-name", rel,
       "-print"]`: code 0 and empty output — `"absent"` (success, `ABSENT_OK`); code 0 and
       exactly one line `build_home/rel` — proceed; otherwise (code ≠ 0, access error, other
       output, `launched=False`) — `StepFailed("verify", …)`: error is not the same as absence;
    2. three commands `CLEANER_ARGV(build_home / rel)`, the third without `-mindepth 1` — cleaner
       deletes the root itself; code ≠ 0 or deadline — `StepFailed`; otherwise `"removed"`.
       Protocol variants (rev 8, r11, r12): variant `tree` — `find` from `df-build` found the
       name (cleaner deletes the tree); variant `absent` — `find` from `df-build` did not find
       the name (p. 1). Observation boundary — same as the primitive cleanup tree: everything
       here is launches from `df-build`, no root events.
       Effects (`tree`): `run_as(df-build)+`. Effects (`absent`): `run_as(df-build)+`.

    No synchronizations: `build_home` contents are not a source of facts and are never trusted;
    a lost OS deletion failure will repeat on the next `verify`.
  - `retry_quarantine(layout: Layout) -> list[str]` — lists **own** directory
    `layout.quarantine` (root, `0711`) and for each name calls `cleanup_tree(layout,
    layout.quarantine, entry, quarantine_label=None)`; returns remaining names (for
    journal and `doctor`). Failure installation not stops.
  - `reap_user_processes(name: str, *, timeout: float = 5.0) -> list[int]` — cleanup §3.3 p. 1:
    `pkill -KILL -u <name>`, then `ps -A -o pid=,uid=,stat=` until empty (zombies not counted)
    or timeout. Returns remaining PIDs; never fails. Effects: `process(df-build)`.
  - `run_as(user: str, argv: Sequence[str], *, env: Mapping[str, str], cwd: Path,
    network: bool, timeout: float, stdout_limit: int = 1 << 20) -> RunResult`;
    `RunResult(returncode: int, stdout: bytes, stderr: bytes, launched: bool)`. If the launch
    mechanism itself (`sudo`, `setpriv`, `sandbox-exec`) did not start, `launched=False`:
    distinguishes infrastructure failure from refusal by the checked operation. Environment is
    built **only** from `env` (`env -i`). Network is blocked as follows:
    - macOS: `sudo -n -u <user> /usr/bin/sandbox-exec -p NO_NETWORK_PROFILE …`;
    - Linux: `unshare --net -- setpriv --reuid=<user> --regid=<user> --init-groups -- …`.
  - `NO_NETWORK_PROFILE = "(version 1)(allow default)(deny network*)"`.
  - `LibDeps(needed: tuple[str, ...], rpaths: tuple[str, ...])`;
    `linked_libraries(path: Path) -> LibDeps | None`. Not Mach-O and not ELF — `None`. macOS —
    `otool -L` and `otool -l` (`LC_RPATH`), Linux — `readelf -d` (`NEEDED`,
    `RPATH`/`RUNPATH`). **Not `ldd`**: glibc-`ldd` may execute the file.
  - `SYSTEM_LIB_DIRS: Mapping[PlatformName, tuple[str, ...]]`. macOS: `/usr/lib/`,
    `/System/Library/`. Linux: `/lib/`, `/lib64/`, `/usr/lib/`, `/usr/lib64/`.
  - `trusted_path_problems(path: Path) -> list[str]` — §3.10. For each component from `/`
    (via `lstat`):
    - owner is 0;
    - non-symlinks have no `S_IWGRP|S_IWOTH`;
    - `acl_present_path` is false; `OSError` — problem "ACL not resolvable".

    A symlink component is allowed by its own text; the chain of targets is verified too; more
    than 40 hops — problem.
  - `approved_cli_problems(cli: Mapping[str, Path], platform: PlatformName) -> list[str]`:
    - path is absolute;
    - `trusted_path_problems` is empty;
    - final target is a regular file;
    - dependencies from `linked_libraries` are in `SYSTEM_LIB_DIRS` or pass
      `trusted_path_problems`;
      tightened at implementation time (R26, §3.10): native dependencies are allowed only from
      system directories; search paths (rpath/runpath, `@rpath`, `@loader_path`, `$ORIGIN`) must
      not be present in a CLI — the installer does not simulate the loader;
    - for a script with `#!` the interpreter is absolute and itself passes the same checks;
      `#!/usr/bin/env` — problem.

    The refusal message for a path outside the policy names the supported method (§3.10):
    `sudo install -o root -m 0755 <src> /usr/local/libexec/darkfactory/bin/<name>`.

- [ ] **Step 1: Failing tests (unit)**

```python
def test_run_as_argv_macos_no_network(monkeypatch): ...  # argv starts with sudo -n -u df-build /usr/bin/sandbox-exec -p
def test_run_as_argv_linux_no_network(monkeypatch): ...  # unshare --net -- setpriv --reuid=df-build
def test_run_as_env_is_exactly_given(): ...              # env -i + only keys from env
def test_run_as_reports_launch_failure(monkeypatch): ...  # sudo is absent/missing → launched=False
def test_cleaner_argv_removes_000_tree(tmp_path): ...
    # CLEANER_ARGV run as current user (without sudo): root 000 and nested directories 000
    # with files → after three commands and rmdir the root tree is gone; a duplicate with argv r3
    # (without separate chmod of root, `-exec … +`) does not delete the tree
def test_spawn_as_new_session_no_stdin(monkeypatch): ...  # Popen: start_new_session=True, stdin=DEVNULL
def test_spawned_producer_end_kills_group_and_user(monkeypatch): ...
    # order: killpg → reap_user_processes(user) → wait; remaining PID → TreeError
def test_parse_otool_and_readelf_samples(): ...          # fixture outputs → LibDeps
@pytest.mark.parametrize("fixture,expected", [("macos-none", "none"), ("linux-none", "none"),
                                              ("linux-some", "some"), ("garbage", "unknown"),
                                              ("exit-1", "unknown")])
def test_sudo_rules_parsing(fixture, expected): ...
@pytest.mark.parametrize("case", ["uid0", "uid-shared", "admin-group", "wrong-primary-group",
                                  "login-shell", "home-0755", "home-foreign-owner",
                                  "sudo-unknown", "not-in-accounts", "state-creating"])
def test_verify_build_user_problems(monkeypatch, case): ...   # substituted pwd/grp/stat → problem named
def test_account_problems_ignores_state(monkeypatch): ...      # creating + correct facts → []; verify_build_user → ["state"]
def test_create_absent_to_ready_without_stubbing_checks(monkeypatch, tmp_path): ...
    # only OS commands and pwd/grp are patched; account_problems and verify_build_user are real:
    # none → creating → ready, verify_build_user == []
def test_create_refuses_preexisting_foreign_user(monkeypatch, tmp_path): ...
@pytest.mark.parametrize("platform", ["macos-arm64", "linux-x86_64"])
@pytest.mark.parametrize("stop_after", ["intent", "attr:*", "home-mkdir", "home-chown",
                                        "home-rename", "home-parent-sync"])
def test_create_resumes_own_partial_creation(monkeypatch, tmp_path, platform, stop_after): ...
    # attr:* — after EACH command in ACCOUNT_ATTRS[platform] (incl. after RecordName without
    # attributes, S1-R6-N2); retry performs only missing commands
    # interruption after each operation → retry completes the same account, entry ready;
    # home-mkdir — counterexample S1-R5-N3 (root directory under temp name); model —
    # r18-local-check/account.py
@pytest.mark.parametrize("where", ["home-foreign-owner", "home-root-owned", "home-link",
                                   "reserved-name-before-intent", "reserved-name-not-empty"])
def test_create_never_adopts_foreign_home(monkeypatch, tmp_path, where): ...  # → StepFailed, object not touched
def test_rename_noreplace_refuses_existing_empty_dir(tmp_path): ...   # a plain rename would have replaced it
def test_create_refuses_mismatch_with_intent(monkeypatch, tmp_path): ...   # user is/exists with other UID
@pytest.mark.parametrize("case", ["record-before-intent", "partial-with-conflicting-gid",
                                  "partial-with-login-shell", "other-name-same-uid"])
def test_create_never_adopts_conflicting_record(monkeypatch, tmp_path, case): ...
    # → StepFailed with attribute name; not a single dscl/useradd command was run
# test_home_found_by_retry_is_settled_before_ready — in Task 9 (needed fake_world; R21,
# R33.F22)
def test_account_attrs_match_spec_order(): ...   # ACCOUNT_ATTRS = order §3.3 and models
def test_tar_flags_exact_per_platform(): ...
def test_cleaner_argv_exact(): ...
```

```python selection-test
@pytest.mark.parametrize("case", [inputs for inputs, _ in CLEANUP_TREE_CASES])
def test_cleanup_tree_variant_events(monkeypatch, tmp_path, case):
    expected_variant = cleanup_tree_variant(*case)
    events, outcome = run_cleanup_tree_case(monkeypatch, tmp_path, case)
    assert events == list(leaf_variants("cleanup_tree")[expected_variant])
    assert outcome == CLEANUP_OUTCOME[expected_variant]
    # S1-R11-N1, S1-R12-N1, S1-R13-N1, S1-R14-N2: case = (obj, cleaner, rmdir, label) —
    # input choices; expected events are computed from the data in the test itself (lines above);
    # preparation builds them (obj: no name / symlink or file / directory; cleaner: patched
    # run_as returns 0, code 1 or deadline, where the first command genuinely changes the root
    # mode; rmdir: ENOTEMPTY — after three successful commands a file appears in the tree; label:
    # quarantine_label=id or None). run_cleanup_tree_case — fixture: real
    # cleanup_tree, only run_as and fsutil-observer are patched; CLEANUP_OUTCOME =
    # {"tree": "removed", "link": "removed", "absent": "removed", "quarantine":
    # "quarantined", "failed": "failed"}. Events — order, multiplicity, targets
    # (sync_dir(quarantine) — by quarantine fd, sync_dir(parent) — by pfd); when failed the name
    # in parent is in place, no root events, an altered mode is allowed. Failure duplicates:
    # link without sync_dir(parent); quarantine without sync_dir(quarantine); quarantine with parent
    # before quarantine; sync_dir(parent) before rename (S1-R12-N2); ENOTEMPTY after successful
    # cleaner counted as tree (S1-R13-N1)
```

```python
def test_cleanup_tree_root_ops_audited(monkeypatch, tmp_path): ...
    # sys.addaudithook: events open/os.listdir/os.scandir/os.remove/os.rmdir/os.rename
    # with paths inside parent/name are absent; only stat/rmdir/rename of name within pfd exist
def test_cleanup_tree_link_in_place_of_tree_unlinked(tmp_path): ...   # goal references not touched
def test_retry_quarantine_uses_cleaner_per_entry(monkeypatch, tmp_path): ...
def test_trusted_path_owner_write_acl(monkeypatch): ...   # substituted lstat/acl: directory df-build 0755 → problem; g+w → problem; ACL → problem; error ACL → problem
def test_trusted_path_follows_intermediate_link(monkeypatch): ...  # /a -> /b (b for df-build) → problem
def test_approved_cli_env_shebang_refused(tmp_path): ...
def test_reap_returns_leftovers_without_raising(monkeypatch): ...
def test_detect_platform_refuses_linux_arm(monkeypatch): ...
```

- [ ] **Step 2–4:** FAIL → implement → PASS
- [ ] **Step 5: Commit** `feat(df): platform layer — build user identity, trusted paths, isolated run`

### Task 6: Build from `df-build`

**Files:**
- Create: `df/build.py`
- Test: `tests/df/test_build.py` (unit with substitution `run_as`), end-to-end — Task 13

**Interfaces:**
- Consumes: `Profile`, `RepoPin` (Task 2); `run_as`, `RunResult`, `verify_build_user`,
  `whoami_as` (Task 5); `Layout` (Task 1).
- Produces:
  - `BuildPlan(release_id: str, release_dir: Path, profile: Profile, uv: Path, git: Path,
    tar: Path)`.
  - `build_env(plan: BuildPlan, layout: Layout) -> dict[str, str]`:
    - `HOME = layout.build_home`, `PATH` = directories `uv`/`git`/`tar` + `/usr/bin:/bin`,
      `LANG = C.UTF-8`;
    - `UV_CACHE_DIR = build_home/cache`, `UV_PYTHON_INSTALL_DIR = release_dir/python`,
      `UV_LINK_MODE = copy`, `UV_NO_CONFIG = 1`, `UV_PYTHON_PREFERENCE = only-managed`;
    - `GIT_CONFIG_NOSYSTEM = 1`, `GIT_CONFIG_GLOBAL = /dev/null`, `GIT_TERMINAL_PROMPT = 0`.
  - `build_commands(plan: BuildPlan, layout: Layout) -> list[tuple[str, list[str]]]` —
    `(step_name, argv)` in execution order (pure function; test verifies against it in full).
  - `run_build(plan: BuildPlan, layout: Layout, *, runner=run_as) -> None`. Precondition
    (§3.2): `verify_build_user` empty and `whoami_as("df-build")` equal record — otherwise
    `StepFailed` before first commands. Commands proceed per one from `df-build`, network allowed,
    timeout 1800 s per command. Non-zero exit code — `StepFailed`
    with timestamp and the last 4 KiB of stderr. Effects: `run_as(df-build)+` (`releases/<id>`,
    `build_home/tmp`, `build_home/cache`).
  - `python_path(plan: BuildPlan) -> Path` =
    `release_dir/python/cpython-<python>-<triple>/bin/python<X.Y>`. Triple platforms —
    `macos-aarch64-none` / `linux-x86_64-gnu`.

Order commands. Below `W = build_home/tmp/<release_id>`.

1. For each repo:
   - `git init -q W/git/<r>`;
   - `git -C … fetch -q --depth=1 <url> <sha>`;
   - `git -C … rev-parse FETCH_HEAD`: stdout must equal `sha`, otherwise `StepFailed`;
   - `git -C … archive -o W/<r>.tar <sha>`;
   - `tar -xf W/<r>.tar -C release_dir/src/<r>` — shipped copy;
   - `tar -xf W/<r>.tar -C W/src/<r>` — build copy, so that build-backend artifacts do not
     land in the shipped tree.
2. `uv python install <python>`.
3. For each repo: `uv sync --locked --no-editable --no-default-groups [--group g]...
   --project W/src/<r> --python <python_path>` with
   `UV_PROJECT_ENVIRONMENT = release_dir/venv/<r>` (variable — on this command).
4. `uv --version` → stdout is recorded as the declared version (`uv_version_declared`).

- [ ] **Step 1: Failing tests**

```python
def test_commands_exact_order_and_flags(): ...   # snapshot list for profile from 2 repos
def test_sync_has_locked_no_editable_explicit_groups():
    cmds = dict(build_commands(PLAN, LAYOUT))
    sync = cmds["sync:devtools"]
    assert {"--locked", "--no-editable", "--no-default-groups"} <= set(sync)
    assert sync[sync.index("--group") + 1] == "governance"
def test_fetch_head_mismatch_fails(): ...         # runner stub returns different SHA
def test_stale_lock_failure_names_repo(): ...     # Review Focus 3: code 2 for sync:steward → StepFailed("sync:steward", …stderr)
def test_build_env_has_no_inherited_vars(monkeypatch): ...  # GH_TOKEN in os.environ does not fall into
def test_build_refused_before_any_command_if_user_unverified(): ...  # runner not called
```

- [ ] **Step 2–4:** FAIL → implement → PASS
- [ ] **Step 5: Commit** `feat(df): build release as df-build at final path`

### Task 7: Normative automaton reception and trusted checkout

**Files:**
- Create: `df/accept.py`, `df/install_table.py`, `df/inputs.py`, `df/sources.py`,
  `df/routes.py`, `df/leaves.py` (R35); `tests/df/conftest.py` (`fake_layout`, R33.F19)
- Modify (as built): `df/fsutil.py` (`owner_uid`, `sync_notes`), `df/paths.py`
  (`local_bin`, `mark_file`), `df/config.py` (`read_optional`), `df/digest.py`
  (`open_regular`, read errors), `df/build.py` (argv `git` and `GIT_ISOLATION` — shared with
  `fetch_reference`), `df/receive.py`, `df/platform.py`, `df/journal.py` (owner seam)
- Test: `tests/df/test_accept.py`, `tests/df/test_install_table.py`, `tests/df/test_drive.py`,
  `tests/df/test_inputs.py`, `tests/df/test_sources.py`, `tests/df/test_routes.py`,
  `tests/df/test_leaves.py`, `tests/df/test_scenarios.py`, `tests/df/test_platform.py`
  (test selection, R20)

Placement (as built, R35, R33.F18): `df/accept.py` — marks, facts, `settle`,
`drive`; `df/routes.py` — conditions, interpreter, `route_action`, `TARGETS`,
`acceptance_calls`; `df/leaves.py` — leaf protocols `prepare_dir`, `verify_chmod`,
`seal`, `accept_copy` (`release_digest` — in `df/digest.py`, one call at marks and
verifications); `df/sources.py` — `SourceId`, `UnsupportedLock`
and source rules; `df/inputs.py` — `fetch_reference`, `verify_sources`, `InstalledDist`,
`installed_distributions`, `pth_problems`.

**Interfaces:**
- Consumes: `tree_digest`, `receive_tree`, `remove_own_tree`, `TreeError` (Task 3);
  `journal_event`, `StepFailed` (Task 4); `reap_user_processes`, `spawn_as`, `run_as`,
  `cleanup_tree`, `TAR_FLAGS` (Task 5); `RepoPin`, `Profile` (Task 2); `write_atomic`, `remove_durably`,
  `sync_dir`, `boot_id`, `Account`, `load_pending`, `load_releases`, `InstallConfig` (Task 1).
  As built also: `check_links`, `remove_empty_dir` (Task 3); `cleanup_build_home`,
  `trusted_path_problems` (Task 5); `run_build`, `BuildPlan`, `python_key` (Task 6);
  `load_accounts` (Task 1).
- Produces:
  - `Stage = Literal["built", "copied", "verified", "admin"]`;
    `STAGE_ORDER = ("built", "copied", "verified", "admin")`.
  - `AcceptMark(install_digest: str, stage: Stage, built_boot_id: str, tree_digest: str |
    None, admin_digest: str | None, admin_python: str | None, uv_version_declared: str)`
    — `admin_digest` and
    `admin_python` (exact version `X.Y.Z` from `Profile.python` run) are written together
    mark `admin` (rev 8, r11); TOML `layout.marks_dir/<id>.toml` (`df/accept/v1`),
    root-owned `0600`, `write_atomic` only. `uv_version_declared` (R29, R33.F11) — the `uv`
    version returned by `run_build`: written to mark `built`; later stages carry it and
    `built_boot_id` from the written marks unchanged (`write_mark` verifies against); Task 9
    takes it for `ReleaseRecord` from the `admin` mark. Formats: `install_digest` — 64 hex
    (as in `Pending`), `tree_digest` and `admin_digest` — `sha256:<hex>`.
  - `write_mark(layout, id, mark: AcceptMark) -> None` — wrapper of protocol `write_atomic`
    (`WRAPS`): refuses (`StepFailed("mark")`) if the new `stage` is lower than the written one
    (written — `load_mark(…, install_digest=<new>)`: a different configuration and a `built`
    mark from a prior boot do not interfere, R33.F32) or `marks_dir` is missing (R33.F31).
    Effects: `write_atomic()`.
  - `drop_mark(layout, id) -> None` — wrapper of protocol `remove_durably` (route `cleanup`
    only). Effects: `remove_durably()`.
  - `load_mark(layout, id, *, install_digest: str) -> AcceptMark | None`: a mark from a
    different configuration and a `built` mark from a previous boot (`built_boot_id != boot_id()`)
    — `None`; corrupted, not a regular file, or a symlink — also `None` (R33.F32, reader —
    `read_optional`; the file itself is removed by the `m=present` step of route `cleanup`).
  - `Facts` (frozen) — exactly the facts tables from §3.3, with names as table keys:
    - `P: bool`; `reg: bool`; `cur: bool`; `L: bool`;
    - `intact: bool` — only when `reg`: root is root-owned, `0755`, `tree_digest` = `digest` from
      the registry entry, and `admin_ready(layout, id, expected_admin_digest=<admin_digest entry>,
      expected_python=<admin_python entry>)` (authoritative registry entry);
    - `m: Literal["none", "built", "copied", "verified", "admin"]` — stage from `load_mark`,
      otherwise `"none"`; the mark itself — `mark: AcceptMark | None` (not a table key);
    - `r: Literal["absent", "b-empty", "b-full", "root-700", "root-755", "root-x"]` —
      owner and mode of root — `os.stat(..., follow_symlinks=False)`; emptiness of the
      `df-build` tree is determined **by the builder itself** (§3.3, rev 8 r5):
      `builder_tree_nonempty(layout, path) -> bool` = `run_as("df-build",
      ["/usr/bin/find", str(path), "-mindepth", "1", "-maxdepth", "1", "-print", "-quit"],
      env={"PATH": "/usr/bin:/bin", "LANG": "C"}, cwd=layout.build_home, network=False,
      timeout=10.0)`; non-empty output, code ≠ 0, `launched=False` or deadline → `True`
      (`b-full`). The builder does not open the root directory itself.
      Owner — via `fsutil.owner_uid`; not a directory, or owner is neither root nor
      `build_uid` — outside the domain: `StepFailed("facts")`, resolved by a human (R33.F20);
    - `full: bool` — `r` at root and `tree_digest` on disk = `mark.tree_digest` (only when
      `m ≥ copied`);
    - `A: bool` — `admin_ready(layout, id, expected_admin_digest=mark.admin_digest,
      expected_python=mark.admin_python)` (only when `m = admin`). Readiness
      administrative environment — one predicate for both `A` and `intact` (Task 8a): checks
      the required digest and exact Python version; the only difference is the authority of both
      values — mark before registration, registry entry after (rev 8, r10, r11);
    - `S: bool` — `staging/<id>/tree` exists.
  - `settle(layout, release_id) -> None` — step 1 of the §3.3 cycle (rev 8, r5): `sync_dir` for
    each path in `settle_paths(layout, release_id)`; absent paths are skipped. Does not touch
    tree contents. `settle_paths` maps names from `settle_dirs()` in `install_table.py` to paths
    in `Layout` as a dict `SETTLE_PATHS` with keys exactly equal to `DIRS`
    (rev 8, r10); first `quarantine` → `quarantine` (`SETTLE_FIRST`, rev 8 r12: a process
    interrupted between `rename` to quarantine and its `sync_dir` leaves both directories
    unanchored; having `settle` anchor the parent before quarantine ensures an OS crash does not
    lose the tree in both), then `install` → `install_dir`, `accept` → `marks_dir`,
    `etc_df` → `etc`, `opt_df` → `opt`, `releases` → `releases`, `release_root` → root of
    `releases/<id>` (only if it is root-owned), `staging` → `staging` and `staging_dir(id)`,
    `admin` → `admin`, `admin_python` → `admin_python`, `opt_bin` → `bin_dir`,
    `local_bin` → `layout.local_bin` (only when `local_bin_trusted(layout)` — same
    definition as the condition `local_bin=trusted`, R33.F23),
    `home_parent` → `build_home.parent`. No manual directory list in `accept.py`.
  - `acquire_paths(layout, pending_id: str | None) -> tuple[Path, ...]` — maps `acquire_dirs()`
    by the same rules, `layout.quarantine` first (as in `settle_paths`); when
    `pending_id is None`, id-dependent paths (root `releases/<id>`, `staging_dir(id)`) are
    excluded.
  - `settle_on_acquire(layout) -> None` — §3.3 "Anchoring on acquisition locks" (rev 8, r6).
    Caller holds `writer_lock`. Order: `sync_dir(install_dir)` → id from `pending.toml` (if
    present) → `sync_dir` for each path in `acquire_paths(layout, id)`; absent paths are
    skipped. Called by: entry in `writer` mode (own stdlib copy, Task 8a) and `main` in
    `bootstrap` mode (Task 9) — before snapshot, `recover_pending` and
    `create_build_user`. No one else; `drive` anchors its own paths via `settle`. A corrupt
    `pending.toml` or invalid id — only id-independent paths, no refusal (R33.F33);
    `install_dir` is anchored once.
  - `read_facts(layout, release_id, *, install_digest: str, build_uid: int,
    launcher_ready: Callable[[], bool], admin_ready: AdminReady) -> Facts`. Both Task 8a
    predicates are parameters (R33.F5): `AdminReady` — protocol with signature `(layout, id, *,
    expected_admin_digest, expected_python) -> bool`; Task 9 wires in `df.admin`; Task 7 tests
    use a stub. `cur` — `readlink(current) == "releases/<id>"`; `current` is not a symlink,
    corrupt `releases.toml`, or `OSError` during tree digest — `StepFailed("facts")`
    (no cleanup); `TreeError` on digest — "not equal". Registry entry — `registry_entry(layout,
    id)` (same reader as for the condition `not reg` and for verification `cleanup`). The
    administrative Python version is read from the same place as the digest: `mark.admin_python`
    for `A`, `admin_python` from the registry entry for `intact` (rev 8, r11) — neither
    profile nor manifest is read.
  - In `df/install_table.py` — **the §3.3 data tables, the sole source of rules** (rev 8,
    r4): `DOMAINS: Mapping[str, tuple[object, ...]]`; `Cube = Mapping[str, frozenset[object]]`
    (absent key — any value allowed); `Row(phase: str, cubes: tuple[Cube, ...], action:
    str, post: tuple[str, ...])` (`post` — in table order: rendered byte for byte, R33.F2);
    `ROWS: tuple[Row, ...]`; `UNKNOWN_ROW = Row("unknown", (), "cleanup", ("none",))` and
    `row_of(phase) -> Row` (R33.F9). Values are transferred at implementation time from
    `r18-local-check/table.py` (development artifact; runtime does not reference it). At
    `damaged` action is `"stop"`, at `committed` — `""`. Also there — **durability sources**
    (rev 8, r5): `DIRS: Mapping[str, str]` (name → text for specs),
    `FACT_SOURCES: Mapping[str, tuple[str, ...]]` (key — each key of `DOMAINS`),
    `settle_dirs() -> tuple[str, ...]` — union in `DIRS` order; **primitive protocols**
    (rev 8, r7): `PROTOCOLS: Mapping[str, tuple[tuple[str, str, str], ...]]` —
    steps `(op, arg, text)`, `op ∈ {"change", "sync_dir", "sync_tree", "process", "builder"}` —
    exactly the keys of `OPS` (`builder` — cleaner launch from `df-build`, rev 8 r12);
    `SYNC_OPS = ("sync_dir", "sync_tree")` — the sole selection of synchronizations
    (rev 8, r11: not "everything except `change`"); `arg` for `sync_dir` — name from `DIRS`,
    `NON_FACT_DIRS` (`quarantine`), or `"parent"`; for a primitive with multiple outcomes —
    variants `{variant: steps}` (`cleanup_tree`, `seal`, `cleanup_build_home`) with per-variant
    selection condition `VARIANT_WHEN: Mapping[str, Mapping[str, str]]`; the model executes
    each variant except `NOT_MODELED: Mapping[tuple[str, str], str]` (variant → reason) and
    verifies that all of them were executed (rev 8, r12); `SETTLE_FIRST = ("quarantine",)`;
    `render_protocols() -> str` — the §3.3 "Primitive Protocols" table between
    `<!-- install-protocols:begin -->` and `<!-- install-protocols:end -->`;
    **routes** (rev 8, r8): `ROUTES: Mapping[str, tuple[tuple[str | None, str, str], ...]]` —
    steps `(guard, call, target)`, `GUARD_NAMES: frozenset[str]`, `REQUIRES: Mapping[str, str]`,
    `render_routes() -> str` — §3.3 "Routes" between `<!-- install-routes:begin -->` and
    `<!-- install-routes:end -->`;
    **leaves** (rev 8, r9): `CALL_KINDS: Mapping[str, str]`, `CALLS: Mapping[str, tuple[str,
    str]]` (leaf without a protocol → kind, effects), `WRAPS: Mapping[str, str]` (wrapper → its
    protocol), `ABSENT_OK: Mapping[str, str]`, `GUARD_SOURCES: Mapping[str, tuple[str, ...]]`,
    `route_leaves() -> list[str]`, `check_data() -> None` (on import: each leaf has exactly one
    of protocol or kind; sources of each condition ⊆ `settle_dirs()`;
    as built (7-A): for each readiness fact `ADMIN_READY_FACTS = ("A", "intact")` all
    `ADMIN_READY_DIRS = ("admin", "admin_python")` are among sources; `CLEANUP_OUTCOME`
    — `cleanup_tree` outcome per variant; key `fact_sources` — for duplicates);
    **effects** (rev 8, r10, r11): `leaf_variants(name: str) -> dict[str | None,
    tuple[str, ...]]` — expected event sequences for a leaf per variant (`None` — the sole
    variant for a leaf without variants), `leaf_effects(name)` — same for a leaf without
    variants, `sync_steps() -> list[tuple[str, str | None, int, str]]` — `SYNC_OPS` steps
    (protocol, variant, index, argument) for all variants executed by the model;
    `SYNC_PARENTS: Mapping[str, tuple[str, ...]]` — parents, with which is called
    protocol (model verifies against with calls), `sync_twin_cases() -> list[tuple]` — cases
    `(protocol, variant, step[, parent])`, `SYNC_NEEDED: frozenset[tuple]` — cases with
    counterexample (rev 8, r13); `cleanup_tree_variant(obj, cleaner, rmdir, label) -> str`
    and `CLEANUP_TREE_CASES` — selection variant cleanup how/as function and all its inputs (twins `twins.py` and `test_crash_matrix_protocol_twins`); each
    sequence (steps protocol: change — its kind,
    `sync_dir(<name DIRS | parent>)`, `sync_tree(<object>)`, `process(df-build)`; kind
    `builder` — `run_as(df-build)+`, `process` — `process(df-build)`, `check` — empty),
    `unfold_route(name) -> list[tuple[tuple[str, ...], str, str]]` — full deployment
    route (nested routes substituted, at step — all its conditions),
    `render_route_calls() -> str` — table Task 9.
    Values — from `r18-local-check/table.py`; `ACCOUNT_SOURCES:
    Mapping[str, tuple[str, ...]]` (`account-intent` → `install`, `account-home` →
    `home_parent`, rev 8 r6) and `acquire_dirs() -> tuple[str, ...]` — union
    `FACT_SOURCES` and `ACCOUNT_SOURCES` in order `DIRS`; `render_settle() -> str` — table
    §3.3 p. 1 (column «When») between `<!-- install-settle:begin -->` and `<!--
    install-settle:end -->`.
  - `overlaps(rows) -> list[tuple[str, str]]` — pairs of rows with overlapping cubes (exact,
    by value sets); `render_table() -> str` — the §3.3 table in Markdown, byte for byte as
    in the spec between `<!-- install-table:begin -->` and `<!-- install-table:end -->`.
  - `classify(f: Mapping[str, object]) -> str` (as built: in `install_table`;
    `accept.classify(facts: Facts)` passes `Facts.table()` — exactly the keys of `DOMAINS`) —
    the single row's phase in which at least one cube contains
    point `f`; none — `"unknown"`; more than one — `AssertionError` (programming error,
    caught by test `test_rows_disjoint_by_cubes`). Row ordering and "best match" do not apply.
  - `drive(layout, release_id, *, actions: Mapping[str, Callable[[Facts], None]], read:
    Callable[[], Facts], journal: Path, run_id: str, max_iter: int = 40) -> None` — the §3.3
    cycle: `settle` → `read()` → `classify` → `committed` — return; `damaged` —
    `StepFailed("damaged", …)`; otherwise `journal_event(start)` → `actions[row.action](facts)` →
    `settle` → new phase ∈ `row.post`, otherwise `StepFailed(row.action, "<was> → <became>")` →
    `journal_event(done)`. `max_iter` exhausted — `StepFailed("drive", "no progress")`.
    `drive` is the sole executor of reception actions. As built: `unknown` —
    the `UNKNOWN_ROW` row (action `cleanup`, R33.F9); any failure (action, `settle`,
    fact reading, phase outside `post`, `damaged`, no progress) is written as
    `journal_event(failed)` and re-raised (R33.F29); `max_iter < 0` — `ValueError`;
    no more than `max_iter` actions, then a final classification; on exit (success or
    failure) — one `sync-note` line with `st_dev` from `fsutil.sync_notes()`, if the set is
    not empty (R33.F10).
  - **Actions — route executors** (rev 8, r8, §3.3 "Routes"). `run_route(layout,
    id, name: str, *, calls: Mapping[str, Callable[[str], None]], python_key: str | None =
    None, build_uid: int | None = None) -> None` (`df/routes.py`, R35) — the sole
    interpreter of `ROUTES[name]`: for each step `(guard, call, target)` — if `guard` is set and
    `route_guard(layout, id, guard)` is false, the step is skipped; otherwise
    `calls[implementation(call, target)](target)` (wrapper `WRAPS` — per targets from `TARGETS`,
    R33.F7), and nested routes — recursively. Route `cleanup` reads the registry before its
    first step (`ENTRY_CHECKS`): if the id is recorded — `StepFailed("cleanup")` (R33.F13).
    `route_guard(layout, id, guard: str, *, python_key: str | None = None, build_uid: int |
    None = None) -> bool` — `lstat` the name via the parent descriptor, root-owned
    (`releases/`, `staging/`, `staging/<id>`, `admin/`, `admin-python/`, `accept/`;
    `not reg` — registry entry under lock; `local_bin=trusted` — `local_bin_trusted(layout)`,
    R33.F23); the object is not opened. `r=builder` — directory owned by `build_uid`,
    other owner — `StepFailed("route")`; `py=absent` — `admin-python/<python_key>`
    (`python_key` — `build.python_key(profile.python, platform)`, R33.F6; without key —
    programming error); parent absent — name is absent too; parent is a symlink, not a
    directory, or not root-owned — `StepFailed("route")`. **Implementation calls — leaves**
    (rev 8, r9, §3.3 "Route Leaves"): none calls another implementation from `calls` or makes
    changes outside its own protocol steps; kind `check` — no `fsutil` events and no `run_as`;
    `builder` — only `run_as("df-build", …)` on objects from `CALLS`; absent object —
    success only for `ABSENT_OK`. **Effects of each implementation** (rev 8, r10) — the
    "Effects:" line of its contract; transitive effects via auxiliary functions (`receive_tree`,
    `SpawnedProducer.end`) equal `leaf_effects(leaf)` — order, multiplicity and objects; for a
    primitive with variants — one "Effects (`variant`):" line per variant, equal to
    `leaf_variants(leaf)[variant]` (rev 8, r11); synchronizations in prose contracts are always
    called, no exceptions; each synchronization has exactly one owner (verified by
    `r18-local-check/check_plan.py`). No action contains its own call chains: route `build-dir`,
    route `build`, route `seal`, route `copy`, route `copy-partial`, route `verify`,
    route `admin`, route `register`, route `activate`, route `launcher`,
    route `commit-config`, route `cleanup` (and nested route `cleanup_staging`) — these
    are table rows; rollback — route `rollback` (Task 9). Each action first verifies that
    fresh facts are classified as its own row, otherwise `StepFailed(<action>, "not
    in own phase")`: `route_action(layout, id, action, *, calls, python_key, build_uid) ->
    Callable[[Facts], None]` (R33.F14) — verification, then `run_route`; Task 9 maps each
    `Row.action` to it. Implementation calls (`calls`):
    - `prepare_dir(layout, id)` — protocol `prepare_dir` (rev 8, r8): `os.mkdir(id, 0o700,
      dir_fd=<releases>)`, `fd = os.open(id, O_RDONLY|O_DIRECTORY|O_NOFOLLOW,
      dir_fd=<releases>)` — directory still/also root and empty; `fault_point("created")`;
      `os.fchown(fd, uid, gid)` — transfer, `fault_point("chown")`; `sync_dir(fd)`,
      `os.close(fd)`; `sync_dir(<releases>)`. After `fchown` path `releases/<id>` not
      is opened (§3.8). As built: `uid`/`gid` — from the `df-build` entry in
      `accounts.toml` (`load_accounts`, state `ready`, otherwise `StepFailed("build-dir")`
      before any changes); mode `0700` is set via `os.fchmod(fd, 0o700)` before `fault_point`
      (independent of umask, not an event); no `releases/` — `StepFailed`, directory not created
      (R33.F31). Effects: `created` → `chown` → `sync_dir(release_root)` →
      `sync_dir(releases)`;
    - `run_build` (Task 6, `runner=plat.run_as`) and `write_mark` per step target (`TARGETS`):
      `built` — `boot_id()` and `uv` version from `run_build`; `copied` — copy digest;
      `max(stage, verified)` — the highest mark is left as-is (`admin` with existing
      `admin_digest`/`admin_python`); `admin` — `tree_digest(admin_dir(id),
      exclude=frozenset())` (R33.F25) and `Profile.python`. Values from the previous route
      step are passed via `RouteContext` and read once;
    - `verify_chmod(layout, id) -> None` — protocol `verify_chmod`: `fstatat` the name via the
      `releases/` descriptor — directory root, not a symlink; `open(O_RDONLY|O_DIRECTORY|
      O_NOFOLLOW, dir_fd)` and the same `st_dev`/`st_ino`; `os.fchmod(fd, 0o755)`,
      `fault_point("chmod")`, `sync_dir` root. As built: `os.chmod(…, dir_fd=…,
      follow_symlinks=False)` is not supported on Linux before Python 3.13, so the root is
      opened anyway for synchronization; a symlink is not followed, only the root directory
      is opened. Effects: `chmod` → `sync_dir(release_root)`;
    - `seal(layout, id)` — protocol `seal` with variants (rev 8, r12): variant `new` — no
      `staging/<id>`: `mkdir staging/<id>` root-owned `0711`, `fault_point("created")`; variant
      `reuse` — `staging/<id>` exists and is empty (retry after `mkdir` failure): `mkdir` is not
      called. Then in both: `os.rename(releases/<id>, staging/<id>/tree)`; `sync_dir`
      for `releases/`, `staging/`, `staging/<id>/`. `df-build` processes are terminated by the
      preceding step of route `seal`. Last `sync_dir(staging)` — both `staging/` and
      `staging/<id>/`. As built: both variants set the container to `0711` via `fchmod`, not
      an event: a failure between `mkdir` and `fchmod` under umask 077 leaves it at `0700`); `reuse`
      requires empty container root (otherwise `StepFailed("seal")`, container is not changed);
      container is opened after `fstatat` with `O_NOFOLLOW` and those also `st_dev`/`st_ino`,
      `releases/<id>` — only `fstatat` and `renameat`.
      Effects (`new`): `created` → `renamed` → `sync_dir(releases)` → `sync_dir(staging)`.
      Effects (`reuse`): `renamed` → `sync_dir(releases)` → `sync_dir(staging)`.
    - `accept_copy(layout, id, *, install: InstallConfig, platform: PlatformName,
      limits: CopyLimits = CopyLimits(), _hook=_noop) -> str` (R33.F21):
      - `producer = spawn_as("df-build", [str(install.approved_cli["tar"]),
        *TAR_FLAGS[platform], "-cf", "-", "-C", str(layout.staging_tree(id)), "."],
        env={"PATH": "/usr/bin:/bin", "LANG": "C"}, cwd=layout.build_home, network=False,
        reap_seconds=limits.reap_seconds)`;
      - `receive_tree(producer, layout.releases, id, limits=limits, _hook=_hook)` —
        producer, partial copy and both synchronizations of the `accept_copy` protocol are the
        concern of `receive_tree` (Task 3, p. 5); the caller adds no synchronizations of its
        own (rev 8, r10);
      - stream failure (`TreeError`) — `StepFailed("copy", "<error>; stderr: <last 4096
        bytes of tar stderr>")`; the partial copy remains for route `copy-partial`;
      - `release_digest` (`df/digest.py`) = `tree_digest(…, exclude={"release.json"})` —
        the same call used for `tree_digest` verification in route `verify` and in
        `read_facts` (marks `copied` and the registry entry).
        Returns the digest. Together — the `accept_copy` protocol.
        Effects: `receive_tree()` → `tree_digest()`;
    - `remove_own_tree`, `cleanup_tree` (with `quarantine_label=id`), `remove_empty_dir`,
      `drop_mark` — for steps of routes `cleanup` and `cleanup_staging`. `cleanup` when the id
      is already written in `releases.toml` — `StepFailed` before the first step (never deletes
      a registered entry). As built (R33.F13): route `cleanup` check, and the `remove_own_tree`
      wrapper for `releases/<id>` and `admin/<id>` — rollback outside `drive` also does not
      touch registered entries; `cleanup_tree` outcome `"failed"` — `StepFailed("cleanup")`.
      Remaining `df-build` processes are reaped by the `reap_user_processes` step of route
      `seal` — warning in journal, reception continues (R33.F28). `TreeError` from wrappers
      `remove_own_tree` and `remove_empty_dir` propagates without naming the step (outside
      `drive` the step name is provided by Task 9).
  - `acceptance_calls(layout, id, *, install, profile, platform, plan, limits, refs,
    journal, run_id, python_key) -> dict[str, Call]` (`df/routes.py`, R33.F7) — Task 7
    implementation calls (leaves and wrappers `write_mark`, `drop_mark`) over a shared
    `RouteContext` (`uv` version from `run_build`, copy digest from `accept_copy`).
    `TARGETS: Mapping[str, Target]` — each target text in `ROUTES` → object and wrapper
    (`implementation(call, target)`; unknown text — `KeyError`, verified on import).
    `LATER_LEAVES: Mapping[str, str]` — leaf → task owner: `distribution_problems` —
    7a (as built: moved to `acceptance_calls`, R36/F2); `static_problems`,
    `transfer_check` — 8 (as built: moved to `acceptance_calls`, R40/F6);
    `install_admin_python`, `install_admin`, `link_command` — 8a; `activate`,
    `write_release_json`, `register` and `write_atomic` without wrappers — 9.
    Keys of `acceptance_calls` and `LATER_LEAVES` together — exactly `route_leaves()` and
    `WRAPS`. `python_key` — same value as the caller passes to `run_route`/`route_action`.
  - `fetch_reference(pin: RepoPin, dest: Path, *, git: Path, layout: Layout) -> Path` —
    trusted checkout root; `dest` — a direct descendant of `layout.verify_dir`, which must already
    exist as a real directory (not created here, R33.F31); a previous `dest` (retry) is deleted
    (R33.F34):
    - `git init --template=` / `fetch --depth=1` / `rev-parse FETCH_HEAD` (= `pin.sha`) /
      `archive -o` — argv build (`git_fetch_argv`, `git_rev_parse_argv`,
      `git_archive_argv`, Task 6) with its `GIT_ISOLATION` (`GIT_CONFIG_NOSYSTEM=1`,
      `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_TERMINAL_PROMPT=0`, `GIT_ATTR_NOSYSTEM=1`) and
      fresh empty `HOME`, `XDG_CONFIG_HOME` (R33.F12);
    - unpacking — `tarfile` with `filter="data"` (this archive is created root-owned from its
      own checkout, not streamed from the builder).

    Code from the checkout is not executed. The checkout is the sole source for verifying
    producer outputs, lock files (Task 7a), and administrative code (Task 8a). Checkouts are
    received by Task 9 before `drive`; the leaf `verify_sources` only compares (R33.F34).
  - `verify_sources(release_dir: Path, profile: Profile, refs: Mapping[str, Path]) ->
    dict[str, str]` — `tree_digest(release_dir/src/<r>) == tree_digest(refs[r])`, both
    sides with `exclude=frozenset()` (R33.F25); discrepancy — `StepFailed("verify-sources")`
    with name repo; returns `{repo: "sha256:<hex>" from refs[r]/uv.lock}` (format
    `tree_digest`). Effects: no.
  - In `sources.py` — canonical source kinds §3.5, one per kind; also there
    `class UnsupportedLock(Exception)` (R33.F18):
    - `SourceId(kind: Literal["registry", "git", "directory"], url: str | None,
      subdirectory: str | None, commit: str | None, path: str | None, editable: bool |
      None)`;
    - `canonical_repo_url(url: str) -> str` — only `https`; host in lowercase; without
      request, fragment, trailing `/` and `.git`. Other — `TreeError`;
    - `source_from_lock(source: Mapping[str, str], *, root_dir: Path) -> SourceId`:
      - `git`: fragment — commit (40 hex, otherwise refusal); request is parsed
        `urllib.parse.parse_qsl(strict_parsing=True)`; `subdirectory` — percent-decoded;
        `rev`/`tag`/`branch` are discarded; other key or retry key — `UnsupportedLock`;
      - `editable == "."` or `directory == "."` → `SourceId("directory", path=str(root_dir),
        editable=False)`; other `editable`/`directory`/`path` — `UnsupportedLock`;
      - `registry` → `SourceId("registry", url=<index>)`;
    - `source_from_direct_url(data: Mapping[str, object] | None) -> SourceId`:
      - no file → `registry` with `url=None`;
      - `vcs_info.vcs == "git"` → `url` via `canonical_repo_url`, field `subdirectory` (absent —
        `None`), `commit_id`;
      - `dir_info` → `url` must be `file:` without host or with `localhost`; path —
        `urllib.parse.unquote`, without `.`/`..`/`//`; `editable = dir_info.get("editable",
        False)`;
      - other, `archive_info` or lack fields — `TreeError`.
  - `InstalledDist(name: str, version: str, source: SourceId)`;
    `installed_distributions(venv: Path) -> list[InstalledDist]` — `METADATA` (`Name`,
    `Version`) and `direct_url.json` of each `*.dist-info` in the installed copy, via
    `source_from_direct_url`. Read-only. As built (`df/inputs.py`): `Name`
    is normalized per PEP 503 (Task 7a compares normalized names on both sides);
    only real directories are traversed (`lstat`), the only permitted symlink is
    `lib64 -> lib` when `lib` exists; names are compared with `casefold`, the name matches
    only after normalization, or two match — `TreeError`; files are read with `open_regular`
    with a size limit; `*.egg-info`, `*.egg`, `*.egg-link` — `TreeError` (uv does not create
    these); no environment or `site-packages` — `TreeError`.
  - `pth_problems(venv: Path) -> list[str]` — a `.pth` file in `site-packages`, except
    `_virtualenv.pth` with content exactly `import _virtualenv`, is a problem. Traversal
    matches `installed_distributions`; an untrusted traversal — `TreeError`, not "no problems".

- [ ] **Step 1: Failing tests**

```python
def test_rows_disjoint_by_cubes():
    assert overlaps(ROWS) == []
def test_every_point_at_most_one_row_and_unknown_is_pre_registration():
    for f in product_of(DOMAINS):              # 7680 points
        hits = [r for r in ROWS if any(matches(c, f) for c in r.cubes)]
        assert len(hits) <= 1
        if not hits:
            assert f["P"] and not f["reg"] and not f["cur"]
def test_spec_table_is_rendering_of_data():
    spec = Path("docs/superpowers/specs/2026-10-13-df-installer-design.md").read_text()
    assert block(spec, "install-table") == render_table()
@pytest.mark.parametrize("mutate", ["drop-intact-from-registered", "drop-not-cur-from-pre"])
def test_table_twins_overlap(mutate): assert overlaps(mutated(ROWS, mutate)) != []
ROW_EXAMPLES = [...]   # one point per cube per row + points outside the table → unknown
@pytest.mark.parametrize("facts,phase", ROW_EXAMPLES)
def test_classify_rows(facts, phase): assert classify(facts) == phase
@pytest.mark.parametrize("phase", [r.phase for r in ROWS if r.action not in ("", "stop")])
def test_drive_calls_row_action_and_checks_post(fake_layout, phase): ...
    # facts row → exactly the row action is triggered; replaced action producing a phase outside
    # post → StepFailed with both phases
def test_action_refuses_outside_its_phase(fake_layout): ...
    # seal when building (non-empty builder tree, no marks) → StepFailed, staging not created
def test_building_cleans_then_rebuilds(fake_layout): ...       # building → cleanup → none → build-dir …
def test_partial_copy_removes_then_copies(fake_layout): ...    # not "copy already done"
def test_drive_settles_before_classify(monkeypatch, fake_layout): ...  # order: settle → read
def test_spec_route_table_is_rendering_of_data():
    spec = Path("docs/superpowers/specs/2026-10-13-df-installer-design.md").read_text()
    assert block(spec, "install-routes") == render_routes()
@pytest.mark.parametrize("name", list(ROUTES))
def test_routes_match_table(monkeypatch, fake_layout, name): ...
    # S1-R8-N1, S1-R9-N1: current implementation calls; fsutil events are recorded
    # (fault_point, sync_dir, sync_tree) and run_as/spawn_as launches. For EACH combination
    # of route condition values (objects prepared in fake_layout) events == expansion of
    # ROUTES[name] down to PROTOCOLS steps (WRAPS — as their protocol; for a primitive with
    # variants — leaf_variants of the variant that matches the preparation, S1-R11-N1);
    # kind check list — no events and no launches; builder — only run_as("df-build", …).
    # Comparison — sequences: order, multiplicity and objects (S1-R10-N1), without
    # collapsing retries. Replacing a function entirely is not allowed. Duplicates — failure:
    # rollback bypassing cleanup_staging; extra sync_dir(releases) in accept_copy;
    # cleanup without second remove_own_tree; remove_own_tree with wrong target; removed
    # condition step.
    # R33.F3: LATER_LEAVES leaves (7a/8/8a/9) — stubs from leaf_variants; duplicates
    # "install_admin with hidden write_mark" and "transfer_check with hidden cleanup
    # build_home" — in Tasks 8a and 8; Task 9 retests with all current calls
def test_accept_copy_events_exact(monkeypatch, fake_layout): ...
    # S1-R10-N1: current accept_copy → receive_tree → SpawnedProducer.end: events ==
    # leaf_effects("accept_copy") — created, process(df-build), created,
    # sync_tree(releases/<id>), sync_dir(releases) exactly once; on stream failure —
    # created, process(df-build), TreeError, partial copy left in place
def test_cleanup_removes_both_trees_in_route_order(monkeypatch, fake_layout): ...
    # S1-R10-N1: unregistered releases/<id> (root) and admin/<id> both exist →
    # events == unfold_route("cleanup") for those conditions: remove_own_tree(releases/<id>),
    # then remove_own_tree(admin/<id>); both trees deleted
def test_route_leaves_have_one_kind(): ...
    # check_data(): each leaf list — exactly one protocol or one CALLS kind; ABSENT_OK ⊆ PROTOCOLS;
    # op of each step ∈ OPS; for a protocol with variants the condition of each variant —
    # VARIANT_WHEN, keys of NOT_MODELED — existing variants (S1-R11-N1, S1-R12-N1);
    # ABSENT_OK variant absent without changes and root synchronizations;
    # GUARD_SOURCES for each condition ⊆ settle_dirs(); duplicate without admin_python in A — failure
def test_plan_route_calls_is_rendering_of_data(): ...
    # R33.F4: install-route-calls block of the plan (Task 9) == render_route_calls();
    # test_action_table_is_route_unfolding (install_calls, docstring) — in Task 9
@pytest.mark.parametrize("guard", sorted(GUARD_NAMES - {"not reg", "local_bin=trusted"}))
def test_route_guard_uses_lstat_via_parent_fd(monkeypatch, fake_layout, guard): ...
    # os substitution: not a single open/opendir call, only fstatat via parent descriptor;
    # R33.F15: not reg (only releases.toml) and local_bin=trusted (one call to policies) —
    # separate tests
@pytest.mark.parametrize("stop", ["created", "chown"])
def test_prepare_dir_transfers_by_fd(monkeypatch, fake_layout, stop): ...
    # S1-R8-N2: open before fchown, fchown/fsync/close via descriptor; after fchown not a single
    # open of path releases/<id>; halt at fault point stop → retry: root-empty directory —
    # unknown → remove_own_tree; passed — prepared
def test_spec_protocol_table_is_rendering_of_data():
    spec = Path("docs/superpowers/specs/2026-10-13-df-installer-design.md").read_text()
    assert block(spec, "install-protocols") == render_protocols()
@pytest.mark.parametrize("name,variant", [(n, v) for n in PROTOCOLS
                                          for v in leaf_variants(n)])
def test_primitive_protocols_match_table(monkeypatch, fake_layout, name, variant): ...
    # S1-R7-N1, S1-R11-N4: fsutil and lower operation substitution records events of the
    # current primitive in the given variant (fake_layout preparation determines the outcome):
    # fault_point → kind change, sync_dir(path) → sync_dir(name from DIRS | NON_FACT_DIRS |
    # parent — same rules as settle_paths), sync_tree → sync_tree(object), df-build process
    # completion (SpawnedProducer.end) → process(df-build), consecutive run_as from df-build
    # → run_as(df-build)+ (S1-R12-N1). Sequence ==
    # leaf_variants(name)[variant]; event kinds — exactly OPS; extra, missing or
    # reordered step — failure
def test_settle_on_acquire_syncs_acquire_paths(monkeypatch, fake_layout): ...
    # substitution sync_dir: install_dir first, then exactly acquire_paths(layout, pending id);
    # without pending.toml — without id-dependent paths; home_parent enters (S1-R6-N1)
def test_acquire_dirs_cover_table_and_account(): ...
    # set(acquire_dirs()) == set(settle_dirs()) | {d for ds in ACCOUNT_SOURCES.values() for d in ds}
def test_no_progress_bounded(fake_layout): ...                 # action changes nothing → StepFailed("drive"…) after max_iter
def test_mark_monotonic_and_drop(fake_layout): ...
def test_mark_of_other_config_ignored(fake_layout): ...
def test_built_mark_from_previous_boot_invalid(monkeypatch, fake_layout): ...  # → building
def test_root_mode_regressed_reverifies(fake_layout): ...   # stage=verified, root 0700 → copied
def test_reverify_keeps_admin_mark(fake_layout): ...
    # stage=admin, digest and admin correct, root 0700 → copied → verify → mark remains
    # admin with previous admin_digest → admin-ready (S1-R4-N2); write_mark not lowers
def test_rollback_removes_unregistered_0755_tree(fake_layout): ...
    # interruption after chmod 0755 in verify, then cleanup → remove_own_tree deletes tree
def test_registered_unhealthy_is_damaged(fake_layout): ...
    # reg, cur, L, but tree digest ≠ registry entry → damaged (not launched); same when
    # marks disagree with entry: entry is authoritative
def test_current_without_registration_is_damaged(fake_layout): ...
def test_every_fact_has_durability_sources():
    assert set(FACT_SOURCES) == set(DOMAINS)
    assert all(FACT_SOURCES[f] and set(FACT_SOURCES[f]) <= set(DIRS) for f in DOMAINS)
def test_spec_settle_table_is_rendering_of_data():
    assert block(spec, "install-settle") == render_settle()
def test_settle_paths_keys_are_dirs(fake_layout): ...
    # S1-R10-N2: set(SETTLE_PATHS) == set(DIRS); settle_paths and acquire_paths contain
    # layout.admin_python; duplicate without admin_python — failure
@pytest.mark.parametrize("python", ["present", "absent", "policy-fail", "other-version"])
@pytest.mark.parametrize("registered", [False, True])
def test_read_facts_admin_python_matches_model(fake_layout, python, registered): ...
    # S1-R11-N2: other-version — two administrative Pythons on disk (3.12.7 and 3.13.1),
    # mark / entry names 3.13.1, only 3.12.7 exists → A / intact false; both exist
    # → true per the version in marks / entry. R33.F8: activate and release.admin
    # verified in Tasks 9, 12; entry without admin_python — ConfigError on parse (Task 1)
    # S1-R10-N2: expected values — literal table in test (source — fact models
    # r18, test does not read it): Python exists → A (before registration) / intact (after)
    # true; absent or fails trusted_path_problems → false (verified → admin;
    # registered → damaged)
def test_settle_syncs_exactly_settle_paths(monkeypatch, fake_layout): ...
    # S1-R12: first — layout.quarantine (SETTLE_FIRST), then path facts
    # set paths sync_dir == settle_paths(layout, id) for existing; in their number etc,
    # bin_dir, admin, marks_dir (forms r4 and r5); absent staging_dir(id) skipped
def test_builder_emptiness_decided_by_build_user(monkeypatch, fake_layout): ...
    # run_as-stub: output "x" → b-full; "" → b-empty; code 1 / timeout → b-full;
    # root not calls os.listdir/scandir for releases/<id>
def test_admin_tree_lost_falls_back_to_verified(fake_layout): ...
def test_empty_prepared_dir_is_prepared_not_building(fake_layout): ...
def test_tar_failure_refuses_and_keeps_partial_for_route(fake_layout): ...
    # tar fails (unreadable root-only file; bsdtar breaks the stream, GNU tar via full
    # path — non-zero exit, 2) → StepFailed, tail of stderr contains "tar"; partial copy
    # root 0700 in place, receive complete (S1-R10-N3); retry: partial-copy → route
    # copy-partial deletes the remainder and continues to copied; when euid 0 — skip
    # (R33.F35, root variant — Task 13); via drive — tests/df/test_scenarios.py
def test_registered_release_never_removed(fake_layout): ...       # cleanup on writing → StepFailed
def test_partial_tree_not_accepted_by_journal(fake_layout): ...   # journal «copy: done», marks no → not copied
def test_stray_tmp_before_registration_rebuilds(fake_layout): ...
    # R33.F24 (FM2): .release.json.*.tmp in releases/<id> before record registry → full=0 →
    # unknown → cleanup → build anew; neither registered, nor damaged
def test_seal_syncs_three_dirs(monkeypatch, fake_layout): ...
@pytest.mark.parametrize("variant", ["new", "reuse"])
def test_seal_variant_events(monkeypatch, fake_layout, variant): ...
    # S1-R12-N1: reuse — prepared empty staging/<id> (interruption just after mkdir):
    # events == leaf_variants("seal")[variant], without the created event; new — with it
def test_call_sites_match_signatures(fake_layout): ...
    # spawn_as, cleanup_tree, receive_tree substituted create_autospec(current function):
    # incorrect call crashes; argv[0] = install.approved_cli["tar"], set env and cwd
def test_reference_fetch_checks_head_and_uses_data_filter(monkeypatch, tmp_path): ...
def test_sources_mismatch_names_repo(tmp_path): ...
def test_plan_fields_lock_and_direct_url_equal():
    lock = {"git": "https://github.com/andrei-shtanakov/dispatcher?subdirectory=packages%2F"
                   "plan-fields&rev=f7f2cbcbbffc8d83870848317228c0a3487780ec"
                   "#f7f2cbcbbffc8d83870848317228c0a3487780ec"}
    du = {"url": "https://github.com/andrei-shtanakov/dispatcher", "subdirectory":
          "packages/plan-fields", "vcs_info": {"vcs": "git", "commit_id":
          "f7f2cbcbbffc8d83870848317228c0a3487780ec"}}
    assert source_from_lock(lock, root_dir=R) == source_from_direct_url(du)
def test_git_without_subdirectory_equal(): ...    # steward in devtools/uv.lock
def test_root_directory_equal_with_editable_absent(): ...
    # lock {"editable": "."} and {"url": "file:///…/src/devtools", "dir_info": {}}
@pytest.mark.parametrize("change", ["url", "subdirectory", "commit", "path",
                                    "editable-true", "unknown-query-key", "short-commit",
                                    "file-url-with-host", "non-root-directory"])
def test_source_negative_twins(change): ...   # each change → inequality or refusal
def test_foreign_pth_refused_virtualenv_pth_allowed(tmp_path): ...
```

`fake_layout` (`tests/df/conftest.py`, created in Task 7, R33.F19) runs as the current
user: `ROOT_UID` modules — current uid, and for `df-build` a separate fake
`build_uid = os.getuid() + 100000` (R33.F1); object ownership is stored in a virtual
map read by `fsutil.owner_uid` (without it `b-empty` and `root-700` are indistinguishable).
`pwd.getpwnam("df-build")` — returns the current user (R33.F27); `sync_tree` — one event
without `sync_dir` (R33.F16). Scenarios through `drive` — `tests/df/test_scenarios.py`:
real `read_facts`, `route_action`, `run_route`, `acceptance_calls`; stubs —
`LATER_LEAVES` and `admin_ready`; failure — exception in `fault_point`. Only lower-level
operations are replaced (rev 8, r10, S1-R10-N1), composed leaves run as-is:
`os.fchown`/`os.chown` (recorded), `run_as`/`spawn_as` launch mechanism (`sudo`,
`setpriv`, `sandbox-exec` not called; command runs as current user, `tar` — local),
`pkill`/`ps` inside `reap_user_processes` (launch recorded as `process(df-build)`).
`cleanup_tree`, `cleanup_build_home`, `receive_tree`, `SpawnedProducer.end` — real.
Replacing a function entirely — only in `test_call_sites_match_signatures`
(signature verification, not events).

- [ ] **Step 2–4:** FAIL → implement → PASS
- [ ] **Step 5: Commit** `feat(df): install automaton driver, streamed acceptance, canonical sources`

### Task 7a: Expected composition from lock

As built (22.10): pre-flight verification `task-7a-preflight.md`, decision R36–R39
(R36 — findings F1 in revision supplements A2/A4, F2–F8, F10, N1–N5, A, B; R37 — F9 moved to
Task 14, closed owner decision 22.10 — see Task 14; R38 — three parts 7a-golden / 7a-impl / 7a-paper; R39 — Linux reference in local
container podman), owner decision 22.10 about `UV_NO_CONFIG` and about layout environment
(spec §3.2, §3.4, §3.5).

**Files:**
- Create: `df/markers.py`, `df/lockset.py`
- Modify: `df/routes.py` (leaf `distribution_problems` in `acceptance_calls`, R36/F2)
- Test: `tests/df/test_markers.py`, `tests/df/test_lockset.py`, `tests/df/test_routes.py`
  (leaf tests), `tests/df/fixtures/locks/<member>.uv.lock` (six members `core`),
  `tests/df/fixtures/locks/<case>.<platform>.expected.json` (8 casein × 2 platforms),
  `tests/df/fixtures/locks/exclude-newer/`, `tests/df/fixtures/locks/stale/`,
  `tests/df/fixtures/locks/SOURCES.md`

**Interfaces:**
- Consumes: `PlatformName` (Task 5); `InstalledDist`, `installed_distributions`,
  `normalize_name` (Task 7, `df/inputs.py`); `SourceId`, `source_from_lock`,
  `UnsupportedLock` (Task 7, `df/sources.py`); `build_src_dir` (Task 6, `df/build.py`;
  verified against per history — introduced fix Task 6 e12864e).
- Produces:
  - `marker_env(platform: PlatformName, python: str) -> Mapping[str, str]` — eight
    variables §3.5. macOS: `sys_platform=darwin`, `platform_system=Darwin`,
    `platform_machine=arm64`. Linux: `linux`, `Linux`, `x86_64`. Common: `os_name=posix`,
    `implementation_name=cpython`, `platform_python_implementation=CPython`,
    `python_version=X.Y`, `python_full_version=X.Y.Z`.
  - `evaluate(marker: str, env: Mapping[str, str]) -> bool` — grammar §3.5; the marker
    is parsed **entirely** before evaluation (unsupported trailing content after `or`/`and` —
    refusal, F5):
    - comparison `variable op 'string'` or `'string' op variable`;
    - `and`, `or` (`and` binds tighter), parentheses;
    - Python version variables — all six operators, tuples compared as integers with
      zero padding (`python_version == '3.12.0'` is true for `3.12`); literal not of the form
      `N(.N)*` — refusal; string variables — only `==`/`!=` (F6).

    Other (`extra`, `group`, `platform_release`, `in`, `not`, `~=`, `===`, two variables or
    two strings, extra tokens, too deep nesting) — `UnsupportedLock` with the marker text.
  - `ExpectedDist(name: str, version: str, source: SourceId)`; `name` normalized via
    `normalize_name` (N1) — the same function used in `installed_distributions`.
  - `LOCK_TOP_KEYS`, `LOCK_MANIFEST_KEYS` and `lock_layout_problems(data) -> list[str]` —
    **one** set of lock keys for header verification and for `uv_config_problems`
    (supplement A4): top level — `version`, `revision`, `requires-python`,
    `resolution-markers`, `supported-markers`, `required-markers`, `manifest`, `package`;
    `[manifest]` — `constraints`, `overrides`, `excludes`, `build-constraints`; each
    `[options]` key and any other key — a problem with that key's name.
  - `expected_distributions(lock: bytes, *, groups: tuple[str, ...], env: Mapping[str,
    str], root_dir: Path) -> frozenset[ExpectedDist]` — algorithm §3.5:
    - error UTF-8/TOML/nesting — `UnsupportedLock` (N5);
    - header: `version` and `revision` — integers 1 and 3 (`true`, `3.0` — refusal); keys —
      `lock_layout_problems` empty;
    - keys `[[package]]` — from resolving list (`name`, `version`, `source`,
      `dependencies`, `optional-dependencies`, `dev-dependencies`, `sdist`, `wheels`,
      `metadata`, `resolution-markers`), keys record dependency — `name`, `version`,
      `source`, `marker`, `extra`; other — refusal with name key;
    - root — exactly one package with source `virtual`/`editable`/`directory`, equal `"."`;
    - **before bypass** (F5, review M1) is verified all/entire lock, reachable or no: source each
      package (`source_from_lock`), each marker, each record is permitted exactly in one target
      and each requested by it `extra` at targets is/exists — refusal not depends from platforms;
    - bypass breadth-first: dependency root and `dev-dependencies[g]` for each `g ∈ groups`;
      names groups are compared normalized, how/as `--group` at `uv` (`my_group` =
      `my-group`); absent group — `UnsupportedLock`; record groups are computed how/as
      dependency (marker, `extra`); `extra` root not are selected — build not passes `--extra`; key
      visits — (package, extra) (F7);
    - target — per normalized `name` and raw `version`/`source` record, before projections
      (N2); zero or greater one candidate — `UnsupportedLock`;
    - one name in result twice — `UnsupportedLock` (uv puts/sets one distribution on name,
      review M5);
    - source — `source_from_lock(source, root_dir=root_dir)`.

    Virtual root in result not enters; root `editable`/`directory` enters
    (`--no-editable`). **Contract `root_dir`** (measurement `uv` 0.11.23, 22.10, table in
    `SOURCES.md`): `uv` writes in `direct_url.json` path `--project` how/as set —
    normalizing only lexically (`/` at the end and `..` are collapsed), references not are permitted.
    Therefore `root_dir` — exactly path `--project` build (`build_src_dir`), absolute and without
    `..` (otherwise `ValueError`), and not is permitted.
  - `distribution_problems(installed: Sequence[InstalledDist], expected:
    frozenset[ExpectedDist]) -> list[str]` — comparison triples in both sides, line/string on
    difference, sorted (N4): `«<name> <version>: declared X, is expected Y»`, `«extra: …»`,
    `«no: …»`; name, installed twice, — problem. `git` and `directory` — per all fields
    `SourceId`; `registry` expected sides is projected in `SourceId("registry")` (`index:
    not declared`). Effects: no. **Named limitation** (owner decision 22.10,
    complement B) — constant `DECLARED_LIMIT`: «metadata distributions consistent with lock
    (declared); not proves absences extra code and origin files release».
  - `UV_PINNED_VERSION = "0.11.23"`, `UV_PROJECT_KEYS_0_11_23` — resolving list
    `[tool.uv]` (spec §3.2; all 11 keys confirmed measurement `uv` 0.11.23 — table in
    `SOURCES.md`; `conflicts`, `workspace`, `managed`, `dependency-groups`,
    `build-backend` in it/him intentionally not enter, complement A2). Constant name carries version:
    rotation `uv` forces re-verify list measurement.
  - `uv_config_problems(pyproject: bytes, uv_toml: bytes | None, lock: bytes) -> list[str]`
    — per trusted checkout: `uv.toml` is/exists (`not None`) — problem independently from
    content; key `[tool.uv]` outside `UV_PROJECT_KEYS_0_11_23` — `pyproject.toml [tool.uv]
    <key>`; lock — `lock_layout_problems` (`uv.lock [options] <key>`, `uv.lock [manifest]
    <key>`). Unreadable input — line/string-problem, not exception. Effects: no. Consumer —
    Task 9, before build.
  - `df/routes.py`: leaf `distribution_problems` — in `acceptance_calls` alongside
    `verify_sources`, key removed with `LATER_LEAVES` (R36/F2). For each repo profile:
    `installed_distributions(releases/<id>/venv/<r>)` against
    `expected_distributions(refs[r]/uv.lock, groups=pin.groups, env=marker_env(platform,
    profile.python), root_dir=build_src_dir(layout, id, r))`. Problems all repo (in that
    number no checkout, `TreeError`, `UnsupportedLock`) — one `StepFailed("verify", …)` with
    `DECLARED_LIMIT` at the beginning. Success — `RouteContext.installed = {repo: [InstalledDist]}` and
    event journal `distributions-note` with `DECLARED_LIMIT` (kind `<topic>-note`, how/as
    `sync-note`). `installed` not picked up by `_take`: its reads caller after route;
    for this `acceptance_calls(..., ctx: RouteContext | None = None)` accepts context
    caller (Task 9).

- [x] **Step 1: Failing tests** (how/as built)

```python
def test_evaluate_macos_312(marker, expected): ...          # + F6: complement zeros, reverse form, priority
def test_unsupported_marker(marker): ...                    # + F5: «… or extra == 'x'», extra tokens
def test_deep_marker_nesting_is_refused(): ...              # review M9
@pytest.mark.parametrize("platform", ["macos-arm64", "linux-x86_64"])
@pytest.mark.parametrize("case,member", GOLDEN_CASES)      # 6 members + spec-runner.dev
def test_real_locks_match_golden(case, member, platform): ...  # + devtools.governance-conductor
    # expected_distributions == reference via/through source_from_direct_url raw direct_url.json;
    # root_dir — from fields JSON (argv capture), not from direct_url.json (F3); reference how/as
    # InstalledDist → distribution_problems == []
def test_goldens_exercise_root_git_and_platform(): ...      # not empty: root, git, Linux − macOS
def test_lock_refusals(case): ...   # each case — with its own cause: revision-4, version-2,
    # version-bool, revision-float, conflicts, options-present, manifest-dependency-metadata,
    # manifest-members, unknown-top-key, unknown-package-key, unknown-dependency-key,
    # dep-extra-marker, ambiguous-duplicate, zero-candidates, version-mismatch,
    # missing-group, missing-extra, two-roots, no-root, name-twice-in-result,
    # unreached-bad-marker/-source/-optional, unreached-ambiguous, unreached-missing-target,
    # unreached-missing-extra, deep-nesting, not-toml, not-utf8
def test_virtual_root_excluded_editable_root_included(): ...
def test_extra_pulls_optional_dependencies(): ...   # pyjwt[crypto] → cryptography
def test_extra_after_plain(): ...                   # F7a
def test_root_extra_not_selected(): ...             # F7b
def test_group_entry_marker_and_extra(): ...        # F7c
def test_root_dir_is_taken_as_spelled_not_resolved(tmp_path): ...   # parent-reference
def test_missing_and_extra_installed_both_reported(): ...
def test_git_commit_mismatch_reported_as_declared(): ...
@pytest.mark.parametrize("change", ["url", "subdirectory", "commit", "editable-true",
                                    "registry-has-direct-url"])
def test_source_identity_mismatch_reported(change): ...
def test_same_name_version_different_source_distinguished(): ...
def test_exclude_newer_fixture_two_problems(): ...   # pyproject [tool.uv] + uv.lock [options]
def test_stale_fixture_is_not_a_config_problem(): ...  # stale lock — matter --locked
def test_setting_keys_refused(key, line): ...   # compile-bytecode, exclude-newer, no-binary, …
def test_uv_toml_present_is_a_problem_whatever_it_holds(): ...
def test_lock_only_options_are_a_problem_per_key(): ...   # flag CLI when uv lock
def test_lock_keys_shared_with_expected_distributions(case): ...
def test_devtools_own_pyproject_and_lock_pass(): ...
# tests/df/test_routes.py
def test_distribution_problems_leaf_accepts_and_keeps_installed(fl): ...
def test_distribution_problems_leaf_passes_groups_env_and_root_as_spelled(fl, tmp_path): ...  # review M2
def test_distribution_problems_root_is_the_builds_project_path(fl): ...  # == --project from build_commands
def test_distribution_problems_leaf_lists_every_repo(fl): ...
```

- [x] **Step 2: References** (R38: part 7a-golden; provenance — `fixtures/locks/SOURCES.md`).
  For each member on its SHA (origin HEAD 22.10, 40 hex; to future pins `core` relations
  not has — their verifies against Task 14, F4) from copy `git archive` per canonical path done/completed
  command build with its environment (`UV_NO_CONFIG=1`, `UV_LINK_MODE=copy`,
  `UV_PYTHON_PREFERENCE=only-managed`, own `UV_CACHE_DIR`): `uv sync --locked
  --no-editable --no-default-groups --group … --project <root_dir> --python 3.12.13`,
  and written set installed distributions with raw `direct_url.json` and
  `root_dir` from argv (F3):
  - macOS — on machine developer, `uv` 0.11.23;
  - Linux — **in local disposable container podman** (`ubuntu:24.04` per digest,
    `linux/amd64`, uid 1000, verified `x86_64`/`linux`) instead of one-time CI-run (R39,
    review M7): that also fact `uv` with provenance per digest image; Task 13 repeats clean
    golden-test on Linux in CI.

  Fixtures `exclude-newer/` (genuine lock `uv` 0.11.23 with `[options] exclude-newer`) and
  `stale/` (stale lock without ustriples) distinguish unsupported ustriple from
  stale lock. Script capture is not shipped. Reference — fact `uv`, and not output our
  algorithm.
- [x] **Step 3–5:** FAIL → implement → PASS
- [x] **Step 6: Commit** `feat(df): expected distribution set from uv.lock (restricted
  markers)`; over `test(df): uv.lock goldens and exclude-newer fixture for Task 7a`,
  `test(df): real-lock goldens, exclude-newer fixture, root path contract`,
  `fix(df): Task 7a review minors`, `docs(df): Task 7a as built; owner decisions on uv
  settings and sitecustomize/_pth`, `fix(df): Task 7a final review minors`.

### Task 8: Boundary chains execution, inventory of entrypoints and verification transferand

How/as built (22.10): pre-flight verification `task-8-preflight.md`, decision R40 (all
lines/strings Ruling F1–F20, N1–N5 accepted how/as are required; where Ruling changes text brief —
performs Ruling). Measurements — uv 0.11.23, macOS arm64, realistic release `core` (§2
pre-flight verification); Linux was not measured — measurements delegated to Task 13.

**Files:**
- Create: `df/boundary.py`
- Modify: `df/digest.py` (`resolve_in_tree`, F3); `df/platform.py` (public names
  `MACHO_MAGIC`, `ELF_MAGIC`, `dependency_problems`, `is_system_path` — only
  renamings, F9/F10); `df/inputs.py` (public names `select_names`, `read_capped` —
  only renamings); `df/routes.py` (leaves `static_problems` and `transfer_check` in
  `acceptance_calls`, `RouteContext.python_declared`, F6); `df/install_table.py` (text
  `CALLS["transfer_check"]`, redrawn in spec, F8)
- Test: `tests/df/test_boundary.py`, `tests/df/test_digest.py` (`resolve_in_tree`),
  `tests/df/test_routes.py` (leaf tests and duplicate)

**Interfaces:**
- Consumes: `linked_libraries`, `LibDeps`, `SYSTEM_LIB_DIRS`, `run_as`, `RunResult`,
  `BUILD_USER` (Task 5; `NO_NETWORK_PROFILE` is applied inside `run_as(..., network=False)`,
  N4); `check_links`, `resolve_in_tree`, `open_regular`, `canonical_root`, `check_name`
  (Task 3, `df/digest.py`); `pth_problems`, `select_names`, `read_capped` (Task 7,
  `df/inputs.py`); `PYTHON_TRIPLES` (Task 6).
- Produces:
  - `resolve_in_tree(tree, logical_root, path) -> PurePosixPath` (`df/digest.py`) — any
    path (absolute under logical root or relative to tree) is permitted
    component-wise topics and lexically bypass, what/that `resolve_link_in_tree`; exit, dangling
    component, not-directory in middle, more than 40 transitions — `TreeError`.
  - `expected_entrypoints(ref_dir: Path) -> frozenset[str]` — §3.4. `pyproject.toml` with
    ceiling, `tomllib`. Package: `tool.uv.package` equal `true`, or not set and is/exists
    `[build-system]`; not-bool `package` — `ValueError`. For package — keys
    `[project.scripts]` (`"scripts"` in `project.dynamic` — `ValueError`; name, unfit for
    file, — `TreeError`); `[project.gui-scripts]` not enters. Otherwise — empty set.
  - `BinClass`, `classify_bin(path)` — first 4 bytes: any from 8 Mach-O magic
    (`MACHO_MAGIC`) or `ELF_MAGIC` → `native`; `#!` → `script`; other → `other`. Reading
    via/through `open_regular`: reference or not usual file — `TreeError` (F10).
  - `EnvPaths`, `env_paths(release_dir, repo)` — rule (b) and allowed directories
    environment (F3, F4, F19): `venv/<r>/pyvenv.cfg` is required, is parsed how/as at CPython:
    lines/strings — per `\n` (one trailing `\r` is removed), `key.strip().lower()`,
    `value.strip()`. getpath splits per `\n`, `site.py` — per `\r`/`\n`/`\r\n` and takes
    last value, therefore `\r` outside `\r\n` (review round 1, F1: substituted
    `include-system-site-packages`), other line breakand `str.splitlines` (`\v`, `\f`,
    `\x1c`–`\x1e`, `\x85`, U+2028/2029) and control character except/besides `\t`/`\r`/`\n` —
    refusal; after this lines/strings both readers and our match; exactly one `home` and one
    `include-system-site-packages` (getpath takes first `home`, `site.py` — last),
    value `.lower() == "false"`; `home` canonical, under release and is permitted inside
    tree in `python/<key>/bin`, `<key>` = `cpython-3.X.Y-<triple>` with exactly one
    `lib/python3.X`; `venv/<r>/lib/python3.X/site-packages` — genuine directories. Refusal —
    `TreeError` with prefix `venv/<r>: `.
  - `script_heads(release_dir, repo) -> tuple[bytes, bytes]` — two exact forms uv (F1):
    `#!P\n` and `#!/bin/sh\n'''exec' 'P' "$0" "$@"\n' '''\n`, `P` = `release_dir/venv/<r>/bin/python`.
  - `static_problems(release_dir, platform, expected) -> list[str]` — only data,
    is used reception **and** `doctor`. Effects: no (`otool`/`readelf` — from root via/through
    `run_command`, not `run_as`). Never does not raise for tree (F11): each refusal —
    line/string `"<rel>: <reason>"`. Environment — exactly keys `expected`; extra in `venv/` —
    problem. Verifications:
    - **(and)** each executable usual file in `venv/<r>/bin`: `native` (verifies (in)) or
      `script` with one from two heads `script_heads` byte-by-byte (F1, F2: interpreter —
      exactly `bin/python` own environment); other — refusal. Symlinks in `bin` — only `python`,
      `python3`, `python3.X`, each is permitted inside tree in `python/<key>/bin/python3.X`
      (usual `native`); no `python` — refusal; other reference — refusal (F2);
    - **(b)** `env_paths` for each environment; any name `pyvenv.cfg` (per `casefold`) in
      `venv/<r>/bin` — refusal: `site.py` reads its first (F4); all environment call/name one
      and that also `python/<key>`, key — with triple platforms (F19);
    - **(in)** each usual Mach-O/ELF release (F9): `LC_DYLD_ENVIRONMENT` — refusal;
      loader outside `SYSTEM_LIB_DIRS` — refusal; each path search after substitution
      `@loader_path` / `$ORIGIN` / `${ORIGIN}` own directory — inside tree (directory) or
      under `SYSTEM_LIB_DIRS`; empty, other substitution, relative, other — refusal;
      `@executable_path` — only at files in `python/<key>/bin`; dependency `@rpath/x`
      is searched per own paths search; `@loader_path/x`, `$ORIGIN/x`, absolute inside
      release — existing usual file inside tree; ELF-soname — own path, then
      `dependency_problems` (`LOADER_DIRS`); other — `dependency_problems`;
    - **(g)** `check_links(release_dir, release_dir)` empty;
    - **(d)** each name `expected[r]` — `select_names(bin, exact=name)` strictly (match
      only per case — refusal, F12), usual file with bit execution, class `script`;
    - **(e)** `pth_problems` each environment empty (`TreeError` bypass — line/string);
    - **(yo)** owner decision 22.10: `sitecustomize` (name `casefold` equal
      `sitecustomize` or starts with `sitecustomize.`; only top level directory) in
      `site-packages` environment, `python/<key>/lib/python3.X` and its `lib-dynload`; any
      `*._pth` (`casefold`) in `venv/<r>/bin`, `python/<key>/bin`, `python/<key>/lib`;
      existing `python/<key>/lib/python3XY.zip` (F5).
    - **(yo), class files start** (review round 1, F2): `STARTUP_FILES` — one table
      `StartupFile(where, name, reader, rule)` all paths, which read getpath and `site.py`
      CPython 3.12 on startup: `pyvenv.cfg` ×3 (`venv/<r>` — is required, (b); `venv/<r>/bin`
      and `python/<key>` — forbidden), `*._pth` at three places, `python3XY.zip` (only
      absent), at `home` = `python/<key>/bin` — `pybuilddir.txt`, `Modules`
      (`Setup.local`) and `lib` (search prefix) — forbidden (probes 22.10: both marker build
      substitute `lib-dynload`/zip even under `-I`, `sitecustomize` from substituted directory
      is executed), orientations `lib/python3.X/os.py` and `lib-dynload` — are required; `.pth` and
      `sitecustomize` — reference on rules (e)/(yo). Verification proceeds per table.
      `base_bin_names(minor)` — white list `python/<key>/bin` (measurement uv 0.11.23:
      `2to3`, `2to3-3.X`, `idle3`, `idle3.X`, `pip`, `pip3`, `pip3.X`, `pydoc3`, `pydoc3.X`,
      `python`, `python3`, `python3-config`, `python3.X`, `python3.X-config`); other name —
      refusal. Outside tables files interpreter not are verified (§3.5): (zh) not proves
      absences code start in them.
    - **(yo), structural rule** (review round 2, N1–N3; third finding class — is changed
      mechanism, not list): `chain_dirs(env)` — white list with type (`file`/`dir`/`link`/
      `entry`) each directory chains `search_up` getpath from `home` before root release:
      `python/<key>/bin` (14 names, `entry`), `python/<key>` (`bin`, `BUILD`, `include`,
      `lib`, `share`), `python/` (directory key, reference on minor → directory key, `.lock`,
      `.temp`, `.gitignore`), root (`src`, `venv`, `python`, `release.json`). Other name
      (in that number case-sensitive duplicate) or type — refusal. Lines tables for bypass:
      `python/lib`, `<release>/lib`, `python/<key>/lib/lib` (known libpython). Orientations
      `required` are verified per type via/through `lstat` (`os.py` — file, `lib-dynload` —
      directory, N2). `usercustomize` — line/string-reference on (b)/(zh) (N3). Above root release —
      directories root (prerequisite §3.10).
    - **(b)/(and), pinned starts bypasses** (review round 3, N4/N5; probes: prefix — from
      real directory base executable file, exec_prefix — from lexical
      directory targets `venv/<r>/bin/python`; when copy both bypass proceed from `home`):
      `venv/<r>/bin/python` — reference with text exactly `<release>/python/<alias>/bin/python3.X`;
      `python3`, `python3.X` — references with text `python`; copy under any from three names and
      other name `python*` (`casefold`) in `venv/<r>/bin` — refusal (review round 3, N6); `home` — exactly
      `<release>/python/<alias>/bin`; reference-alias — with text `<release>/python/<key>`.
      Verification per text, not per permission (measurement: `uv` writes form with alias).

    Named limitation (Task 7a, `DECLARED_LIMIT`): code without metadata distribution
    `installed_distributions` not sees; (and)–(yo) its not close, `RECORD` in v1 not is verified against.
  - `TransferResult(problems: list[str], python_declared: dict[str, str])`.
  - `transfer_check(release_dir, layout, *, user, expected) -> TransferResult` — §3.3 p. 5;
    kind `builder` (`CALLS`, F8): nothing not deletes. Effects: `run_as(df-build)+`. All
    launches — `run_as(user, network=False, timeout=60)` with environment exactly `HOME =
    layout.build_home`, `PATH = /usr/bin:/bin`, `LANG = C.UTF-8` and `cwd = build_home`
    (F16). One rule outcome: `launched=False` — «infrastructure: …», `timed_out`,
    `stdout_truncated`, code ≠ 0 — problem with tail stderr. At first `find build_home
    -mindepth 1 -maxdepth 1 ( -name tmp -o -name cache ) -print`: non-empty output —
    «remainders build_home» and nor one launch further; any failure `find` — problem
    infrastructure. Over per each repo `expected`:
    - **(zh)** `venv/<r>/bin/python` without `-I` (but with `-P`) and with `-I`, `-c` prints
      `[sys.path, site.ENABLE_USER_SITE, sys.version]`; answer/response — exactly such list, otherwise
      problem. `-P` (CPython ≥ 3.11) not puts/sets cwd (`build_home`, record `df-build`) in
      `sys.path`: otherwise module from there (`json.py`) faked would answer/response probes; launch without `-I`
      per-previous measures behavior `pyvenv.cfg`/`site` (review security Task 8).
      Empty element `sys.path` — problem. Each element absolute and is permitted inside tree in
      **own** directories (yo) this repo (`site-packages` own environment, stdlib,
      `lib-dynload`; F13); sole exception — absent `python3XY.zip` in
      `python/<key>/lib` (F5). Element, on which permission throws (NUL,
      ENAMETOOLONG), — line/string-problem (review round 1, F3). `ENABLE_USER_SITE` — exactly `False`. `sys.version` both
      launches matches and is written in `python_declared[r]`;
    - **(z)** each script `expected[r]` is launched with `--help`, independently from kinds
      `shebang`: code 0 over 60 with; stdout not is read.
  - `df/routes.py` (F6): leaves `static_problems` and `transfer_check` in `acceptance_calls`,
    keys removed with `LATER_LEAVES`. Expected inventory — `expected_entrypoints(refs[r])` per
    each repo profile (no checkout or unreadable `pyproject.toml` — problem).
    `static_problems` — problems one `StepFailed("verify", …)`; `transfer_check` — from
    `BUILD_USER`, problems one `StepFailed("verify", …)`, success —
    `RouteContext.python_declared = {repo: sys.version}` (not picked up by `_take`, how/as
    `installed`; its reads Task 9).

- [x] **Step 1: Failing tests** (how/as built)

```python
# tests/df/test_boundary.py — synthetic layout via measurement uv 0.11.23: python/<key>,
# reference uv on minor version, venv via/through it/her, scripts with precise heads;
# linked_libraries and run_as — stubs
def test_measured_layout_passes(tmp_path, deps): ...
def test_classify_bin(tmp_path): ...                         # all 8 magic numbers Mach-O, ELF, #!, other
@pytest.mark.parametrize("shebang", ["#!/usr/bin/env python3", "#!/usr/local/bin/python3"])
def test_foreign_shebang_refused(tmp_path, deps, shebang): ...
def test_uv_trampoline_accepted(tmp_path, deps): ...         # exact bytes measurement (F1)
def test_other_script_forms_refused(tmp_path, deps, head): ...  # dirname/realpath PBS,
    # /usr/bin/python3 in trampoline, bin/python3, python another environments,
    # <release>/src/x/run.sh (F2), extra argument
def test_native_without_shebang_accepted(tmp_path, deps): ...
def test_other_executable_refused(tmp_path, deps): ...
@pytest.mark.parametrize("name", ["python", "python3", "python3.12"])
def test_foreign_interpreter_link_refused(tmp_path, deps, name): ...   # F2
def test_stray_link_in_bin_refused(tmp_path, deps): ...
def test_missing_python_link_refused(tmp_path, deps): ...
def test_pyvenv_home_outside_refused(tmp_path, deps): ...
def test_pyvenv_home_must_be_canonical_python_bin(tmp_path, deps, home): ...  # ., //, lib, ..
@pytest.mark.parametrize("defect", ["missing", "no-home", "no-include-system-site-packages"])
def test_pyvenv_cfg_is_mandatory(tmp_path, deps, defect): ...   # (b) owner decision 22.10
def test_pyvenv_system_site_value(tmp_path, deps, line, ok): ...  # False/false — yes; true/yes — no
def test_pyvenv_cfg_line_break_differential_refused(tmp_path, deps, joint): ...
    # «home = <inside>\x0bhome = /elsewhere», \f, \x1c–\x1e, \x85, U+2028/2029, NUL
def test_pyvenv_cfg_crlf_accepted(tmp_path, deps): ...
def test_pyvenv_cfg_lone_cr_refused(tmp_path, deps): ...   # review round 1, F1
def test_pyvenv_duplicate_key_refused(tmp_path, deps, key): ...
def test_pyvenv_cfg_in_bin_refused(tmp_path, deps, name): ...   # F4, and via casefold
def test_environments_on_different_pythons_refused(tmp_path, deps): ...   # F19
def test_python_of_another_platform_refused(tmp_path, deps): ...
def test_native_dep_outside_refused(tmp_path, deps): ...     # /opt/homebrew/lib/x.dylib
def test_rpath_origin_inside_accepted(tmp_path, deps): ...   # ELF $ORIGIN, soname in .libs
def test_macho_rpath_and_loader_path_accepted(tmp_path, deps): ...
def test_executable_path_in_python_bin_accepted(tmp_path, deps): ...
def test_executable_path_outside_python_bin_refused(tmp_path, deps, libdeps): ...  # F9
def test_native_rules_refuse(tmp_path, deps, libdeps, needle): ...  # LC_DYLD_ENVIRONMENT,
    # loader outside systems, path search outside release, empty, $LIB, relative,
    # @rpath not found, exit via/through @loader_path, bare name on macOS
def test_rpath_inside_release_by_absolute_path_accepted(tmp_path, deps): ...
def test_inspection_failure_is_a_problem(monkeypatch, tmp_path): ...   # F11
def test_escaping_link_refused(tmp_path, deps): ...          # (d)
def test_missing_expected_entrypoint_refused(tmp_path, deps): ...
def test_entrypoint_in_wrong_case_refused(tmp_path, deps): ...   # F12
def test_entrypoint_must_be_an_executable_script(tmp_path, deps): ...
def test_stray_pth_refused(tmp_path, deps): ...              # (f)
def test_untrusted_pth_walk_is_a_problem(tmp_path, deps): ...   # TreeError → line/string
def test_unexpected_environment_refused(tmp_path, deps): ...
def test_missing_environment_refused(tmp_path, deps): ...
@pytest.mark.parametrize("name", ["sitecustomize.py", "sitecustomize.pyc",
                                  "sitecustomize.cpython-312-darwin.so", "sitecustomize/",
                                  "SiteCustomize.py"])
def test_sitecustomize_refused(tmp_path, deps, name): ...    # (g); register — via casefold
def test_sitecustomize_lookalikes_allowed(tmp_path, deps): ...
@pytest.mark.parametrize("where", ["venv-site-packages", "python-stdlib",
                                   "python-lib-dynload"])
def test_sitecustomize_refused_everywhere_on_sys_path(tmp_path, deps, where): ...
@pytest.mark.parametrize("where", ["venv-bin", "python-bin", "python-lib"])
def test_pth_underscore_file_refused(tmp_path, deps, where): ...  # <exe>._pth (N5)
def test_python_zip_present_refused(tmp_path, deps, name): ...   # F5
def test_every_refused_startup_file_is_refused(tmp_path, deps, entry, kind): ...
    # each line/string STARTUP_FILES with rule refused/absent, file and directory
def test_startup_table_names_the_probed_build_markers(): ...
def test_required_startup_landmark_missing_refused(tmp_path, deps, name): ...  # os.py, lib-dynload
def test_base_bin_allowlist(tmp_path, deps): ...   # all measured names — yes; other — no
def test_chain_layout_as_measured_passes(tmp_path, deps): ...
def test_chain_listing_refuses_anything_else(tmp_path, deps, where, form): ...
    # 4 directory chains × file / directory / reference / case-sensitive duplicate
def test_chain_listing_fixes_each_type(tmp_path, deps, path, form): ...
def test_prefix_walk_out_of_the_key_dir_refused(tmp_path, deps, where): ...  # how/as in probes
def test_required_landmark_type(tmp_path, deps, landmark, form): ...   # N2
def test_usercustomize_is_a_reference_row(): ...                       # N3
def test_minor_alias_text_is_pinned(tmp_path, deps, text): ...   # round 3
def test_link_target_through_unlisted_dir_refused(tmp_path, deps, where): ...
    # N4 how/as in probes: python/.temp/a/b, venv/r1/a/b, src/a/b → key bin
def test_interpreter_link_text_is_pinned(tmp_path, deps, text): ...  # attributes., 2 hop, key
def test_home_text_is_pinned(tmp_path, deps, home): ...   # via/through reference, form key, extra
def test_base_interpreter_as_link_refused(tmp_path, deps): ...
def test_python_copy_instead_of_link_refused(tmp_path, deps, name): ...  # three name uv
def test_other_python_names_in_venv_bin_refused(tmp_path, deps, name, form): ...
    # python3.13, PYTHON3, pythonw, Python; native and text; foreign/external native binary wheels — yes
def test_expected_entrypoints_package_rules(tmp_path, text, want): ...
    # package=false → ∅; without build-system → ∅; scripts → names; gui-scripts not enter
def test_expected_entrypoints_refusals(tmp_path, text): ...  # dynamic, package="yes", "../x"
def test_expected_entrypoints_missing_file(tmp_path): ...
def test_transfer_check_passes_and_records_python_declared(runner, tmp_path): ...
    # argv: find, python -P, python -I, tool --help; env/cwd/network/timeout; sys.version
def test_direct_shebang_script_is_run(runner, tmp_path): ...   # --help code 1 → problem
def test_trampoline_script_is_run(runner, tmp_path): ...
def test_help_outcomes_are_problems(runner, tmp_path, outcome, needle): ...  # deadline, stdout, launch
def test_launch_failure_is_problem_not_pass(runner, tmp_path): ...   # launched=False
def test_runtime_sys_path_outside_refused(runner, tmp_path): ...     # /Users/x/site
def test_runtime_sys_path_outside_checked_dirs_refused(runner, tmp_path, extra): ...
    # (h): site-packages base Python, foreign/external environments (F13), bin, bypass via/through ..
def test_runtime_sys_path_unresolvable_refused(runner, tmp_path, item): ...
def test_present_zip_on_sys_path_refused(runner, tmp_path): ...      # F5
def test_empty_sys_path_element_refused(runner, tmp_path, isolated): ...  # '' = cwd
def test_hostile_sys_path_element_is_a_problem(runner, tmp_path, item): ...  # NUL, long
def test_enable_user_site_refused(runner, tmp_path): ...
def test_unparsable_probe_refused(runner, tmp_path, stdout): ...
def test_find_failure_is_infrastructure_and_nothing_runs(runner, tmp_path): ...
def test_leftovers_stop_before_any_run(runner, tmp_path): ...
def test_transfer_check_refuses_build_home_leftovers(fake_layout): ...
    # S1-R9-N1: current find via/through substituted run_as; build_home/cache remains, not a single
    # launch except/besides find; duplicate «with hidden cleanup build_home» this test not passes
# tests/df/test_digest.py
def test_resolve_in_tree_resolves_every_component(tmp_path, path): ...   # reference uv on minor
def test_resolve_in_tree_root_and_dirs(tmp_path): ...
def test_resolve_in_tree_refusals(tmp_path, path): ...
def test_resolve_in_tree_cycle_refused(tmp_path): ...
def test_resolve_in_tree_refuses_noncanonical_root(tmp_path): ...
# tests/df/test_routes.py
def test_boundary_leaves_pass_the_trusted_inventory(monkeypatch, fl, leaf): ...
def test_boundary_leaves_list_every_problem(monkeypatch, fl, leaf): ...
def test_transfer_check_in_route_only_finds(monkeypatch, fl): ...
def test_twin_transfer_check_with_hidden_build_home_cleanup(monkeypatch, fl): ...
    # R33.F3: events route verify are compared and via argv launches inside transfer_check —
    # token run_as(df-build)+ one not distinguishes hidden deletion from find
```

- [x] **Step 2–4:** FAIL → implement → PASS. Mutation verification rules F1–F5, F9 —
  each disabled rule breaks test (`task-8-impl-report.md`).
- [x] **Step 5: Commit** `feat(df): execution-chain boundary, entrypoint inventory, transfer
  check`; `docs(df): Task 8 as built; boundary rules in spec 3.4, Task 9/12/13/14 items`;
  `fix(df): pyvenv.cfg split as CPython does; (zh) probe with -P` and `docs(df): …` to it;
  `fix(df): Task 8 review round 1 — startup-file table, lone CR, hostile sys.path` and
  `docs(df): …` to it; `fix(df): Task 8 review round 2 — allowlist getpath's search_up
  chain` and `docs(df): …` to it; `fix(df): Task 8 review round 3 — pin the start points of
  getpath's walks` and `docs(df): …` to it; `fix(df): Task 8 round 3 minor — python* names
  in venv bin`.

### Task 8a: Administrative environment, command `darkfactory`, bootstrap

How/as built (22.10): pre-flight verification `task-8a-preflight.md`, all lines/strings Ruling
F1–F16 accepted how/as are required (R44; where Ruling changes text brief — performs Ruling).
Decisions controller per part 1: leaves 8a (`install_admin_python`, `install_admin`,
`link_command`) linked in `acceptance_calls` already in 8a, and not in Task 9;
`install_admin_python` accepts `platform: PlatformName`; `acceptance_calls` verifies
`python_key == build.python_key(profile.python, platform)` (otherwise `AssertionError`, F1 —
one source key); half `test_usr_local_link_only_when_trusted` about printed
path — in Task 9; test hashand genuine `uv` in CI is skipped, while CI not will pin `uv`
0.11.23 (Task 13/14). Measurements — uv 0.11.23, macOS arm64; Linux (variant build, hash,
transfer) was not measured — live acceptance Task 13.

**Files:**
- Create: `df/admin.py`, `df/bootstrap.py`, `df/launcher_entry.py` (input commands; module
  imports only stdlib, `df.paths` — only under `TYPE_CHECKING`)
- Modify: `df/paths.py` (`Layout.admin_home`, F6); `df/routes.py` (leaves 8a in
  `acceptance_calls`, `_admin_digest` → `admin.admin_digest`, F12; verification key Python);
  `df/install_table.py` (text `REQUIRES["install_admin_python"]`, redrawn in spec)
- Test: `tests/df/test_admin.py`, `tests/df/test_launcher_entry.py`; Modify:
  `tests/df/test_leaves.py` (`PRIMITIVES`: genuine leaves 8a, F5), `tests/df/test_routes.py`,
  `tests/df/test_scenarios.py` (genuine `admin_ready`, fixture `uv`),
  `tests/df/test_journal.py` (matrix generations — common constant, FM5),
  `tests/df/test_accept.py` (guard `st_uid` admits seam input `owner_uid`)

**Interfaces:**
- Consumes: `fetch_reference` (Task 7, `df/inputs.py`: key `layout`, `dest` — direct
  descendant `layout.verify_dir`); `tree_digest`, `check_links`, `open_regular` (Task 3);
  `trusted_path_problems`, `approved_cli_problems`, `run_command` (Task 5); `write_atomic`,
  `Layout` (Task 1); `build.python_key`, `COMMAND_TIMEOUT` (Task 6); `UV_PINNED_VERSION`
  (Task 7a). Input commands and bootstrap called by `df.cli.main` (Task 9) per name; tests this
  tasks insert/substitute stubs `df/cli.py` and `df/state.py` in temporary administrative
  directory (F4).
- Produces:
  - `admin_python_path(layout: Layout, python: str, platform: PlatformName) -> Path` =
    `admin_python/<build.python_key(python, platform)>/bin/python<X.Y>` — key that also, what/that
    at build release (F1).
  - `admin_digest(layout, release_id) -> str` = `tree_digest(admin_dir(id),
    exclude=frozenset())` — one definition for marks `admin` and for `admin_ready` (F12).
  - `install_admin_python(layout, python: str, *, uv: Path, platform: PlatformName) -> Path`
    — protocol `install_admin_python` (rev 8, r9), leaf route `admin` (condition — no
    `admin-python/cpython-…`; remainder `.staging` deletes neighboring step route
    `remove_own_tree` — before installation, if its left interrupted, and after it/her: `uv`
    leaves there auxiliary files, rev 8 r10). Preconditions (otherwise `StepFailed("admin")`,
    before launch `uv`): Python ≥ 3.12 (F11, PEP 695 in `df/`); there is neither
    `admin_python/.staging`, nor targets; `admin-home` (`Layout.admin_home`) — is created root
    `0700` (`fchmod`), existing must/is obligated be directory root exactly `0700` (F6: `uv`
    creates `.lock` with `0666`); `uv --version` ∈ `UV_ADMIN_CONFIRMED =
    {UV_PINNED_VERSION}` (F8), otherwise «uv <ver>: verification loading Python not confirmed;
    transfer Python not confirmed». Root launches `[uv, "python", "install", "--no-bin",
    build.python_key(python, platform)]` (F1) under `umask 022` (is saved and
    is restored, F7), `timeout=COMMAND_TIMEOUT`, with environment exactly
    `{UV_PYTHON_INSTALL_DIR: admin_python/.staging, UV_NO_CONFIG: 1, UV_PYTHON_DOWNLOADS:
    automatic, HOME: install_dir/admin-home, UV_CACHE_DIR: install_dir/admin-home/cache,
    PATH: /usr/bin:/bin}`, `fault_point("created")`; verification in total tree
    `.staging/cpython-…` (F7/F8: owner root; only files, directories and references; no record
    groups and all at not-references; each reference relative and is permitted inside tree,
    `check_links` with logical root — final via/by); `sync_tree(.staging/cpython-…)`;
    `os.rename` in `admin_python/cpython-…`, `fault_point("renamed")`;
    `sync_dir(admin_python)`; `trusted_path_problems` per result. `uv` — approved
    CLI. Effects: `created` → `sync_tree(py)` → `renamed` → `sync_dir(admin_python)`.
    Prerequisites §3.9 (Step 1): `uv` verifies against checksum loading, and transferred
    Python answers/responds `sys.prefix` = new path without symbolic references in `.staging`;
    textual mention `.staging` in `_sysconfigdata` and `LC_ID_DYLIB` `libpython` when
    execution not are read (measurement and reference on outcome producers — in docstring).
  - `install_admin(layout, release_id: str, *, devtools_ref: Path) -> None` — protocol
    `install_admin`, leaf route `admin` (rev 8, r9: Python, deletion previous tree and
    mark — neighboring steps route, not this function). Precondition: `admin_dir(id)` no,
    otherwise `StepFailed`, tree not touched. `devtools_ref/df/` — genuine directory;
    `__pycache__` and `*.pyc` not are copied (review, n-5);
    are copied only directories and usual files (`O_NOFOLLOW`), reference, FIFO and other type —
    `StepFailed` (F13); rights/permissions puts/sets `fchmod`: directories and files with bit `x` — `0755`, other —
    `0644` (not `umask`). Copy — in `admin_dir(id)/df/` (root), `fault_point("created")`;
    `sync_tree(admin_dir(id))`, `sync_dir(admin)`.
    Effects: `created` → `created` → `sync_tree(admin)` → `sync_dir(admin)` (copy partial,
    over complete).
    Mark `admin` with `admin_digest = tree_digest(admin_dir(id))` writes step route
    `write_mark`; its `admin_python` — `Profile.python` run — that also version, what/that puts/sets
    neighboring step route (rev 8, r11). Source — only trusted checkout Task 7, not tree
    release. Profile without `devtools` in `refs` — `StepFailed("admin", "profile without devtools: no
    administrative code")` in `acceptance_calls`.
  - `admin_ready(layout: Layout, release_id: str, *, expected_admin_digest: str,
    expected_python: str) -> bool` — **sole definition readiness
    administrative environment** (rev 8, r10): `admin_dir(id)` is/exists and `admin_digest(layout,
    id)` equal `expected_admin_digest` (rev 8, r5: value, and not reading registry; Task 7,
    R33.F25); Python `admin_python_path(layout, expected_python, detect_platform())` — per
    `lstat` usual file, and `trusted_path_problems` for it/him empty; `admin_code_problems(layout,
    id)` empty (review, I-1: `trusted_path_problems(admin_dir)` and per each object — owner
    root, no record groups and all, setuid/setgid, ACL, references and byte-code, n-5);
    `admin_python_problems(layout, python, platform)` empty (M-4: everything tree
    `admin-python/<key>` per rule installation — measurement uv 0.11.23: 9 relative references-
    aliases inside tree from 1804 objects); `chain_link_problems` — nor one references on
    path to `admin/<id>` and to tree Python (M-5: limitation v1, input their also rejects). Directory no or
    `TreeError` — `False`; other `OSError` — `StepFailed("facts")` (F12). Both expected
    values are passed from one source (rev 8, r11): `mark.admin_digest`/`mark.admin_python`
    before registration (Task 7), record registry — `admin_digest`/`admin_python` — after
    (`read_facts`, `activate` under lock, readers Task 12 from `snap.entry`). Profile and
    manifest predicate and calling not read; `python_declared` release — not source.
    Durability content Python predicate not reads: its ensures synchronization
    tree before `rename` (protocol `install_admin_python`); in models this separate flag, and
    not fact.
  - `launcher_text(layout, python: str, platform: PlatformName) -> str` —
    `#!/bin/sh\nexec <admin python> -I -B -S <entry> "$@"\n`, path `Layout` via/through
    `shlex.quote` (F2, F14; former `LAUNCHER_TEXT`: text depends from layouts and Python
    release, constant be not can). `entry_text(layout) -> str` (`df/launcher_entry.py`)
    — own text module input, in which sole line/string `_ROOT = "/"` replaced
    root layouts; not exactly one such line/string — `AssertionError`.
  - Route `launcher` (rev 8, r9: separate composite function no): `write_atomic` input
    (`entry_text(layout)`, `0644`), `write_atomic` commands (`launcher_text(...)`, `0755`) —
    own synchronization `bin_dir` at each; then, if `/usr/local/bin` beforecorrect (condition
    `local_bin=trusted`: `local_bin_trusted(layout)` —
    `trusted_path_problems(layout.local_bin)` empty, Task 7 R33.F23), — step
    `link_command`; otherwise step skipped, and installation reports full path commands (Task 9).
  - `link_command(layout) -> None` — protocol `link_command`: temporary reference,
    `rename` over `/usr/local/bin/darkfactory` via/through descriptor `local_bin`,
    `fault_point("renamed", …)`, `sync_dir(/usr/local/bin)`. Branching and verification policies
    inside no: decision about reference — condition route. Effects: `renamed` → `sync_dir(local_bin)`.
    Reference and file with name `df` not creates never.
  - `launcher_ready(layout, *, python: str) -> bool` (F2): input and command — usual files
    root, `0644` and `0755`, with text exactly `entry_text(layout)` and `launcher_text(layout,
    python, detect_platform())`, both pass `trusted_path_problems` (review, M-3); if
    `local_bin_trusted(layout)`, that and
    `local_bin/darkfactory` — reference with text `str(layout.launcher)` (otherwise failure between
    record commands and `link_command` would leave `L` true without references). No or other —
    `False`; `ELOOP` — `False`; other `OSError` — `StepFailed("facts")`. Both predicates
    `read_facts` receives parameters (Task 7, R33.F5); links their Task 9
    (`launcher_ready=lambda: launcher_ready(layout, python=<version Python record>)`).
  - `RAW_FIELDS = ("generation", "current_id", "releases_text", "install_text",
    "models_text", "pending_present")` — part, which input reads before import `df`.
    Test this tasks verifies against their with stub `RawSnapshot` and with list fields Task 9;
    verification with genuine `df.state.RawSnapshot` — test Task 9 (F4).
    Typed objects input builds after verification digest and import `df`.
  - Entry file `darkfactory-entry.py` (normatively, §3.9). Parts `df`, needed before import,
    copied in module on stdlib, and test runs each copy and its original on some
    inputs, adversarial inclusive: `tree_digest` without exceptions and `check_names`,
    parsing generations and `read_consistent`, opening locks (`writer_lock` without creation
    directories), `settle_on_acquire`/`acquire_paths`/`_pending_id`, reading files
    (`read_optional`, bytes) and rules `parse_releases`. Owner is read one seam
    `owner_uid`. Self file is launched only how/as `-I -B -S` (otherwise refusal):
    0. mode: subcommand ∈ {`init`, `install`, `models set`} → `writer` (requires root;
       opening `layout.lock` with verifications Task 4 — directories per path correct, `df` and
       `install` without transition per reference, file usual, own, one strict reference, exactly
       `0600`, without locks on FIFO; absent directory — refusal, input directories not
       creates; `flock(LOCK_EX|LOCK_NB)`, is busy — exit 2, descriptor until the end
       process; **immediately then** — own stdlib-copy `settle_on_acquire` (rev 8 r6) with
       `acquire_paths(paths, pending_id)` input: it equal `accept.acquire_paths` when
       correct `/usr/local/bin`, and otherwise wider exactly on `local_bin` — input synchronizes
       its always, when this genuine directory, and not copies policy trusted paths
       (F3)); otherwise → `reader` (lock **not opens**, with root and without; not anchors);
    1. full snapshot: `writer` — one reading under lock (odd generation and
       `pending.toml` — not transitional state for it/him); `reader` — `g1`, reading, `g2` per
       rules `read_consistent` (Task 4): odd `g1` or `pending_present` —
       **transitional state**; changed generation — retry, after three attempts exit 2.
       Reading: `os.readlink(current)` one time → id (`releases/<id>`, other — exit 2),
       bytes `releases.toml`, `install.toml`, `models.toml`, presence `pending.toml`. in
       transitional state when odd `g1` input reads only `current` and
       `releases.toml` — so that find code (§3.3);
    2. per read: `current` is/exists (otherwise exit 2 with with on bootstrap), record id
       is/exists and `allowed`, otherwise exit 2. Refusal from-over `pending` or transitional states — not
       here, and in command (Task 9), so that `doctor` its showed;
    3. `admin_tree_problems(paths, id)` empty (review, I-1: directories chains `root … admin/<id>`
       — genuine, root, without record groups and all; objects `admin/<id>` — directories and usual
       files root without record groups and all, references and byte-code no; ACL not is read — see
       §3.9) and `interpreter_problems(paths, sys.executable)` empty (M-4: interpreter in
       `admin-python/`, path — genuine directories root without record groups and all, file —
       usual, root, without record groups and all), then
       `tree_digest(admin_dir(id))` = `admin_digest`, otherwise exit 2 with with on
       bootstrap. At reader refusal when changed generation — «state is changed» (n-2);
    4. `df` not yet loaded (otherwise exit 2); `sys.path.insert(0, str(admin_dir(id)))` —
       path stdlib not touches;
    5. import `df.state` and `df.cli` (`df.cli` must/is obligated be from `admin_dir(id)/df`; any
       error import, in that number `SystemExit`, — exit 2 with with on bootstrap, M-2,
       n-7);
       `read = Transitional(g)` or `Stable(RawSnapshot(generation=g, **parts), g)`;
       `sys.exit(main(argv, mode=mode, read=read, lock_fd=fd))`. Further no one snapshot not
       re-reads. `mode_of(argv)` and `WRITER_COMMANDS` — public: `main` must/is obligated
       define subcommand also and refuse writer in mode `reader` (Task 9).
  - `df/bootstrap.py` (F10) — executable how/as script; is parsed Python 3.9 (system
    `python3` macOS), so that say, what/that needed: Python < 3.12 — exit 2 «needed Python ≥
    3.12»; launch not how/as `-I -B -S` — exit 2; are accepted only `init` and `install`, other
    — exit 2. Over `sys.path.insert(0, <directory over df/ per realpath(__file__)>)` and
    `df.cli.main(argv, mode="bootstrap", read=None, lock_fd=None)`; `main` in this mode
    itself takes `writer_lock` and reads snapshot. Rule «active `current` and valid
    command — refusal „use `darkfactory`“» — in `main` (Task 9), after snapshot;
    `install --recover` no.

- [x] **Step 1: Verification prerequisites `uv`** (how/as built, F8/F9). uv 0.11.23 verifies against
  SHA-256 loading (outcome producers `crates/uv-python/src/downloads.rs`, reference and measurement — in
  docstring `install_admin_python`). `test_uv_refuses_corrupt_download` — local
  mirror `UV_PYTHON_INSTALL_MIRROR` on 127.0.0.1 with corrupted archive, without marker and without
  external network; is skipped, if `uv` on `PATH` not 0.11.23 (in CI — before anchoring
  version, Task 13/14). `test_admin_python_relocation_precondition` — current loading,
  opt-in `DF_NETWORK_TESTS=1`, while Task 13 not overdrives marker `network`: after `rename`
  `sys.prefix == sys.base_prefix == admin_python/cpython-…`, nor one reference not indicates in
  `.staging`. Version `uv` outside `UV_ADMIN_CONFIRMED` — refusal before launch.
- [x] **Step 2: Failing tests** (how/as built; F4: `test_doctor_transitional_via_public_entry`
  — in Task 12, verification `RAW_FIELDS` with genuine `df.state`, «reaches before committed without
  references» and «`main` nothing not re-reads» — in Task 9)

```python
# tests/df/test_admin.py
def test_admin_code_comes_from_reference_not_release(fl): ...   # substitution df/ in release does not fall into in admin
def test_install_admin_python_argv_and_env_exact(fl): ...       # --no-bin, exact key, exactly 6 variables
def test_umask_is_set_not_inherited(fl): ...
def test_admin_tree_check_refuses(fl, spoil): ...               # g+w, o+w, abs, escaping, dangling, fifo
def test_unconfirmed_uv_refused(fl): ...
def test_python_below_floor_refused_before_uv(fl, python): ...
def test_admin_home_refused_unless_root_0700(fl, spoil): ...
def test_admin_tree_synced_before_mark(fl): ...    # route admin: sync_tree → sync_dir(admin) → write_mark
def test_install_admin_is_leaf(fl): ...
    # S1-R9-N1: events install_admin == PROTOCOLS["install_admin"]: neither write_mark, neither
    # remove_own_tree, neither launch uv; admin_dir(id) already is/exists → StepFailed, tree not touched
@pytest.mark.parametrize("stop", ["created", "renamed"])
def test_install_admin_python_staging_then_rename(fl, stop): ...
    # current list in current route, failure in stop, retry route admin: created —
    # remove_own_tree(.staging), then installation; renamed — condition py=absent falsely
def test_install_admin_copies_only_files_and_dirs(fl, kind): ...   # link, dir-link, fifo
def test_install_admin_modes_by_fchmod(fl, umask): ...
def test_admin_ready_uses_passed_digest_only(fl): ...
    # audit hook: admin_ready not opens releases.toml and marks; other digest → False
def test_admin_ready_digest_excludes_nothing(fl): ...
def test_launcher_ready(fl, spoil): ...     # no-link, foreign/external text, rights/permissions, owner
def test_launcher_never_named_df(fl): ...
@pytest.mark.parametrize("trusted", [False, True])
def test_usr_local_link_only_when_trusted(fl, trusted): ...
    # condition route falsely → link_command not triggered/caused, L is true without references;
    # link_command itself/self trusted_path_problems not calls (S1-R9-N1)
def test_uv_refuses_corrupt_download(tmp_path): ...             # local mirror, without marker
def test_admin_python_relocation_precondition(tmp_path): ...    # opt-in DF_NETWORK_TESTS
# tests/df/test_leaves.py — PRIMITIVES: current install_admin_python, install_admin,
# link_command in test_primitive_protocols_match_table (7-D2 M4)
# tests/df/test_launcher_entry.py
def test_entry_imports_only_stdlib_at_runtime(): ...
def test_entry_paths_match_layout(tmp_path): ...
def test_entry_raw_fields_match_df_state(): ...   # stub RawSnapshot and list fields Task 9
def test_entry_digest_matches_df_digest(tmp_path, name): ...
    # references, FIFO, twins NFC and cases, long name, conversion lines/strings, unreadable file
def test_entry_digest_golden_vector(tmp_path): ...       # common vector test_digest.py
def test_entry_check_names_matches_df(names): ...         # NUL, /, \n, not UTF-8, 300 byte
def test_entry_generation_parsing_matches_journal(tmp_path, content): ...
    # common matrix test_journal.py + NUL, 64/65 byte, reference, directory, FIFO
def test_entry_read_consistent_matches_journal(tmp_path, name, start, attempts): ...
def test_entry_lock_open_matches_writer_lock(tmp_path, monkeypatch, case): ...
    # reference, FIFO, directory, 0644, two strict references, foreign/external owner file and directory,
    # g+w/o+w directories, reference instead of df/ and install/
def test_entry_lock_creates_no_directory(tmp_path, missing): ...
def test_entry_pending_id_matches_accept(tmp_path, case): ...
def test_entry_acquire_paths_copy_matches(tmp_path, monkeypatch, pending_id, trusted, root_owned): ...
    # F3: equality when trusted local_bin, otherwise exactly on local_bin more
def test_entry_settle_syncs_like_settle_on_acquire(tmp_path, monkeypatch): ...
def test_entry_releases_parse_matches_config(case): ...
def test_entry_modes(tmp_path, monkeypatch, rec, as_root): ...
    # models set → writer (EX: even SH busy); doctor from root → reader without open(lock); is busy → code 2
def test_entry_writer_settles_before_snapshot(tmp_path, monkeypatch, rec, as_root): ...
    # writer: flock → sync via acquire_paths → first reading current; reader: not a single sync (S1-R6-N1)
def test_entry_resolves_current_once(tmp_path, monkeypatch, rec, as_root): ...
def test_entry_refuses_revoked_and_pending(tmp_path, rec, as_root): ...
    # revoked, not registered, no current, foreign/external goal → code 2; pending → main
def test_entry_reader_generation(tmp_path, monkeypatch, rec): ...
    # generation is changed → three attempts, code 2; odd → Transitional(g) with found code;
    # pending_present when even → Transitional
def test_entry_passes_full_snapshot(tmp_path, rec, as_root): ...
    # pause after reading; installation changes current and install.toml; main receives previous raw
def test_entry_reader_transitional_reaches_main(tmp_path): ...   # subprocess, odd generation
def test_admin_digest_mismatch_blocks_entry(tmp_path): ...       # fix admin/df/cli.py → code 2 before import
def test_entry_refuses_without_isolation_flags(tmp_path): ...
def test_entry_writes_no_bytecode(tmp_path): ...                 # two launch: digest admin_dir not is changed
def test_entry_ignores_foreign_df_and_pth(tmp_path, foreign_python): ...
    # foreign/external df in site-packages and .pth with import: not are executed (-I -S); without -S .pth is executed
def test_bootstrap_allows_only_init_install(tmp_path, argv): ...
def test_bootstrap_requires_isolation_flags(tmp_path, flags): ...
def test_bootstrap_root_from_own_path_through_link(tmp_path): ...
def test_bootstrap_under_system_python_says_what_is_needed(tmp_path): ...
```

- [x] **Step 3–4:** FAIL → implement → PASS. Mutation verification: each disabled
  rule (F1, F6–F8, F11–F13, F2; on side input — mode, root, lock, anchoring,
  `acquire_paths`, `_pending_id`, generation, `read_consistent`, digest, record `allowed`,
  `current`, import, flags; bootstrap) breaks test (`task-8a-admin-report.md`,
  `task-8a-entry-report.md`).
- [x] **Step 5: Commit** `feat(df): administrative environment (Task 8a part 1)`;
  `feat(df): darkfactory entry and bootstrap (Task 8a part 2)`; `docs(df): Task 8a as
  built; entry and admin rules in spec 3.9, Task 9/12/13/14 items`.

### Task 9: Transaction installation, registration, activation, commands `init` / `install`

How/as built (24.10): pre-flight verification `task-9-preflight.md`, lines/strings Ruling I1–I8,
I10, M1–M14, M16–M20, N1–N4 accepted how/as are required (R46; where Ruling changes text brief —
performs Ruling). Executed four parts: 9-A (release and genuine calls routes),
9-B (snapshot, CLI, recovery), 9-C (model failure OS, `fake_world`, named windows;
found and fixed defect durability mode created directories — mechanism
`fsutil.make_dir`/`create_file`/`exact_mode`, spec §3.3 «Created objects»), 9-D1 (I9 —
decision owner 23.10, R51–R53: guards G1–G4 and fixed instruction, spec §3.8
«Corruption under incomplete installation»), 9-D2 (matrix failures and families duplicates,
budget R49 → R55), 9-D3 (this text). Variant (b) I9 (return `current` on previous release)
not is implemented. Measurements — macOS arm64; Linux-branches (inheritance `S_ISGID`, account via/through
`main`, matrix on genuine FS Linux) — Task 13.

**Files:**
- Create: `df/release.py`, `df/state.py`, `df/cli.py`, `df/install.py`
- Modify: `df/accept.py` (`AcceptMark.python_declared`, `entry_intact`, public
  `current_is`, journal M4/M5 `drive`), `df/routes.py` (`LATER_LEAVES = {}`,
  `removal_calls`, `_root_kind(build_uid=None)`, `RouteContext.python_declared`),
  `df/admin.py` (`entry_source`, `release_entry_text`, `launcher_ready(…, python)`,
  `LINK_TMP`), `df/launcher_entry.py` (`entry_text(layout, source=None)`, file locks
  input — in final mode), `df/inputs.py` (public `lock_digest`), `df/journal.py`
  (public `read_generation`; chain locks via/through `fsutil.make_dir`, files — via/through
  `create_file`), `df/fsutil.py` (`exact_mode`, `make_dir`, `create_file`, `repairable`),
  `df/bootstrap.py` (removed `# type: ignore`), `pyproject.toml` (marker `slow`, `addopts =
  "-m 'not slow'"`)
- Test (new): `tests/df/test_release.py`, `tests/df/test_state.py`,
  `tests/df/test_install_steps.py`, `tests/df/test_install_i9.py`,
  `tests/df/test_crash_model.py`, `tests/df/test_crash_windows.py`,
  `tests/df/test_crash_create.py`, `tests/df/test_crash_matrix.py`; helpers
  `tests/df/route_world.py` (from `test_routes.py`, 7-final M3), `tests/df/install_world.py`
  (`World` and stubs installation), `tests/df/crash_model.py` (model failure OS),
  `tests/df/crash_matrix.py` (engine matrix)
- Modify (tests): `tests/df/conftest.py` (`fake_world`, `make_fake_layout`,
  `make_fake_world`; `umask 022` autouse, M18), `tests/df/test_routes.py`,
  `tests/df/test_leaves.py`, `tests/df/test_scenarios.py`, `tests/df/test_admin.py`,
  `tests/df/test_accept.py`, `tests/df/test_drive.py`, `tests/df/test_launcher_entry.py`
  (genuine `df.state`), `tests/df/test_journal.py`, `tests/df/test_fsutil.py` (guard
  «each change FS and each launch process in `df/` accounted for»)

**Interfaces:**
- Consumes: everything from Tasks 1–8; `install_admin_python`, `install_admin`, `admin_ready`,
  `link_command`, `launcher_text`, `entry_text`, `launcher_ready` (Task 8a; former
  `LAUNCHER_TEXT` — function `launcher_text(layout, python, platform)`, F2). Leaves
  `install_admin_python`, `install_admin`, `link_command` already linked in
  `acceptance_calls` in Task 8a (decision controller); `refs` without `devtools` — already
  `StepFailed("admin", …)` there also (F13).
- Produces:
  - `next_release_id(layout: Layout, manifest_sha: str, platform: PlatformName) -> str` —
    smallest `n ≥ 1`, for which `<sha12>-<platform>-<n>` there is neither in `releases.toml`
    (any status), nor among directories `releases/`, `staging/`, `admin/` (exact name), nor
    in `staging/.quarantine/` (name equal id or starts with `<id>.`), nor among marks
    `accept/<id>.toml` (M1: otherwise id 1 busy when present id 10). Prefix —
    `id_prefix(manifest_sha, platform) = f"{manifest_sha[:12]}-{platform}-"` (that also
    prefix verifies against «consistent» I9).
  - `ReleaseRecord` (fields `release.json`, §3.5):
    - `schema = "df/release/v1"`, `id`, `digest`, `admin_digest`, `admin_python` (both — from
      marks `admin`, rev 8 r11);
    - `manifest_repo`, `manifest_sha`, `profile`, `platform`, `created_at`;
    - `repos: [{name, url, sha, lock_sha256, groups}]`;
    - `python_declared: {repo: str}`, `uv_version_declared` (from marks `admin`; written
      step `build`, R29, R33.F11). `python_declared` — `ctx.python_declared`
      (`RouteContext`, Task 8): `sys.version` each environment, accepted leaf
      `transfer_check`;
    - resolved (I4, R40/F7): `ctx.python_declared` and `ctx.installed` remain active only in
      process, and after marks `verified` new process `verify` not repeats. Therefore
      `AcceptMark.python_declared: str | None` — canonical JSON `{repo: version}`
      (`dump_declared`/`parse_declared`), is required with `verified`, at `admin` is transferred
      without changes (`write_mark` verifies against transfer, how/as `uv_version_declared`); without answers/responses
      `transfer_check` in this process mark `verified` — `StepFailed("mark")`. Mark
      without fields for `verified`/`admin` is invalid, that is/exists is considered absent, and release
      is rebuilt (fail-closed). Guarantees not changes: values declared;
    - `distributions_declared: {repo: [{name, version, source}]}`. `source` — fields
      `SourceId`; for registry `index: "not declared"`. Is read anew on `register`
      (`release_record(run)`): `installed_distributions(releases/<id>/venv/<repo>)` after
      verification, what/that `release_digest` copy equal `mark.tree_digest`, — those also lists, what/that
      accepted leaf `distribution_problems`, and after retry new process. Reads
      caller, not `write_release_json`. `lock_sha256` — `inputs.lock_digest` per
      trusted checkout (M12).

  - `write_release_json(release_dir: Path, rec: ReleaseRecord) -> None` — wrapper
    protocol `write_atomic` (`WRAPS`), `0644`. Effects: `write_atomic()`.
  - `register(layout: Layout, rec: ReleaseRecord) -> None` — `ReleaseEntry(status="allowed")`
    in `releases.toml`; wrapper protocol `write_atomic` (`WRAPS`). Effects: `write_atomic()`.
  - `activate(layout: Layout, release_id: str) -> None`. Precondition: record `allowed`,
    `tree_digest` = record, `admin_ready(layout, id, expected_admin_digest=<record>.admin_digest,
    expected_python=<record>.admin_python)`
    is true — `accept.entry_intact` with `admin.admin_ready`; record reads itself/self `activate`
    via/through `registry_entry` under lock (N4). Protocol `activate`: reference
    `current` — temporary relative `releases/<id>` under one name `CURRENT_TMP =
    ".current.tmp"` (remainder is deleted first; directory open `O_NOFOLLOW`), `rename`
    over `current`,
    `fault_point("renamed")`, `sync_dir(opt)`. Effects: `renamed` → `sync_dir(opt_df)`.
  - in `state.py`: `RawSnapshot(generation: int, current_id: str | None, releases_text: bytes
    | None, install_text: bytes | None, models_text: bytes | None, pending_present: bool)`
    (fields = `RAW_FIELDS`, Task 8a; registry no when first installation bootstrap, M2);
    `Stable`, `Transitional` — re-export from Task 4; `ReadResult = Stable[RawSnapshot] |
    Transitional`; `read_raw(layout) -> RawSnapshot` — one reading all parts
    (generation — public `journal.read_generation`; `current` — one `readlink`, target —
    relative `releases/<id>` with permitted id; files — via/through `config.read_optional`,
    not-UTF-8 — refusal; any error — `StepFailed("snapshot")`); `Mode = Literal["writer",
    "reader", "bootstrap"]`; `Snapshot(release_id: str | None, entry: ReleaseEntry | None,
    install: InstallConfig | None, models_text: str | None, pending_present: bool,
    generation: int)` — **without** fields `pending` (I2); `parse_snapshot(raw: RawSnapshot,
    layout: Layout, *, mode: Mode) -> Snapshot` — snapshot `reader` with `pending_present`
    is rejected. Text `pending.toml` writer reads itself/self exactly one time immediately after snapshot:
    `install.read_pending(layout) -> Pending | None` (I2, M8: `load_pending`, permitted
    id, `parse_install(install_text)`, whose digest and anew rendered text must/are obligated
    match with file, otherwise `StepFailed("pending")`); discrepancy with `pending_present` —
    `StepFailed("snapshot")`. Commands work only with snapshot; part snapshot after `main`
    read only reading automaton under lock and own record writer — list
    (white list `test_main_rereads_nothing`, R46 I2 and its extensions D5 9-B and 9-D1):
    `accept.read_facts`, `accept.settle`, `accept.settle_on_acquire`, `routes.route_guard`,
    `routes._refuse_registered` (F13), `release.register`, `release.activate`,
    `release.next_release_id`, `install._registered_python`, `install.read_pending`
    (exactly one time), `install._refuse_damaged_pending` (G2), `install._backstop` (G4), and
    `fsutil.write_atomic` and `remove_durably` — how/as record (they verify own target);
    bootstrap adds `state.read_raw`. Reader not reads nor one part (§3.3).
  - `recover_pending(layout: Layout, snap: Snapshot, requested: InstallConfig, pending:
    Pending | None) -> Literal["none", "resume", "rollback"]` — §3.3 «Incomplete
    installation», under `writer_lock` first business; `pending` — result `read_pending` (I2).
    `snap` read **after** `settle_on_acquire` (input or bootstrap), therefore `reg`,
    `current` and tree, on which decision based on, already anchored (rev 8 r6); own
    anchoring function not does. New `pending.toml` (`PENDING_MODE = 0o644`) is written
    after `generation_begin`; `generation_end` — that, who deleted `pending.toml` (`run_install`
    after `drive` or branch rollback, M6):
    - `pending` no → `none`;
    - `current` = `pending.release_id` → `resume` with topics and id, independently from `requested`
      (other configuration — `warn` in journal, I8);
    - `current` = `previous_current` and `config_digest(requested) == install_digest` →
      `resume`; if release `pending.toml` registered and not `intact` —
      `StepFailed("damaged", <text G2>)` here also, before steps 1–3 and network (G2, I9);
    - `current` = `previous_current`, other configuration → `rollback(layout, pending)`
      is performed here, over `generation_end`, and only then/later is returned `"rollback"`
      (M11). Order `rollback` (I7, I5): `policy_problems` for `opt`, `releases`,
      `staging`, `admin` (`ROLLBACK_PARENTS`; absent — per nearest existing
      ancestor) empty, otherwise `StepFailed("trusted-paths")` before any deletion;
      `build_account` (record `df-build` in any state or `None`); `rollback_calls`;
      `generation_begin`; journal `rollback start`; route `rollback` via/through `run_route`
      (Task 7) with `python_key=None` and `build_uid` record; journal `done`; `generation_end`.
      Each call wrapped: `TreeError`/`OSError` → `StepFailed("rollback", "<route>[<i>]
      <call> <path>: …")` per `(route, index)` from `ROUTES` (M7); refusal is journaled
      `failed`. Rollback not requires network, profile and accounts; cleaner `cleanup_tree` from
      `df-build` — only when empty `verify_build_user`, otherwise `StepFailed("rollback")` before
      launch cleaner (9-A I-1); steps route before it/him (step 0 `cleanup` —
      `remove_own_tree` root root `releases/<id>`) could already complete, retry
      idempotently repeats their (docstring `rollback_calls`);
    - other `current` → `StepFailed("pending", "current = …: nor <id>, nor previous <id> —
      decided by human")` (M10; without references on `doctor`).
  - `install_steps(layout: Layout, cfg: InstallConfig, prepared: Prepared) -> list[Step]` —
    only preparatory steps 1–3 for `run_steps`; `Prepared(profile: Profile | None)`
    carries profile from step 1 (I1); their `check()` — own facts:

    | # | Step | `check()` | `do()` |
    |---|---|---|---|
    | 1 | `manifest` | `fetch_manifest` (only HTTPS-reading) and `parse_profile` in `prepared`; `ManifestError`/`OSError` — `StepFailed("manifest", <problems>)` from the very `check()` | — |
    | 2 | `trusted-paths` | at first `approved_cli_problems`; over anchoring found directories set and their ancestors (`_settle_prep_dirs`); for each directory `prep_dirs` — `policy_problems` (absent — per nearest existing ancestor), not directory — problem, exact mode at `EXACT_MODES`; any problem — `StepFailed("trusted-paths", <path and reasons>)`; falsehood — only absence or recoverable own directory | create missing (`fsutil.make_dir`, created in final mode, anchored itself/self and in parent; missing ancestors — `0755`) and extend own directory root with mode already needed or with inherited `S_ISGID` (`fsutil.repairable`) — for **any** directory set; foreign/external owner, record groups and all, ACL, discrepancy mode at exact — refusal; mode wider without record groups and all at notexact not is fixed and not refuses; record groups and all not is added never |
    | 3 | `build-user` | `verify_build_user` empty and only over `whoami_as` = record (M4: nor one `run_as` when `creating`) | `create_build_user` |

    Set step 2 and modes (`prep_dirs`, order creation; M3, 9-C): `opt`, `releases` —
    `0755`; `staging`, `quarantine` — `0711`; `admin`, `admin_python`, `bin_dir`, `etc`,
    `var` — `0755`; `marks_dir`, `verify_dir`, `admin_home` — `0700` (primitives Task 7 their not
    create, R33.F31; `admin_home` — directory step 2 with 9-C, `install_admin_python` verifies
    its and creates via/through `fsutil.make_dir` (`0700`), if its no). `EXACT_MODES = (staging, quarantine, marks_dir, verify_dir,
    admin_home)`. `install_dir` creates `writer_lock`. Decision M3 «`do()` not fixes
    existing» narrowed (9-C RC-C5): not fixes **foreign/external or wider**; created
    anchors synchronization the very directory and parent (not only parent).

    Over (order I6, verifies test-observer): `fetch_references` (`inputs.fetch_reference`
    for each repo in `verify/<repo>`), `uv_config_refusal`, `retry_quarantine` (Task 5;
    remainder — `warn` in journal), build `InstallRun` and **`drive`** (Task 7). Nor one
    launch `git`/`uv`/`tar` before successful step 2.

    `InstallRun` (I1) — one immutable carrier: `layout`, `cfg` (from
    `pending.install_text`), `pending`, `profile`, `platform` (= `detect_platform()`),
    `plan: BuildPlan`, `limits`, `refs`, `journal`, `run_id` (= `pending.run_id`: resumed
    installation logs under outcome `run_id`), `python_key` (= `build.python_key` profile),
    `build_uid` (record `df-build`), `ctx: RouteContext`; `release_id` = `pending.release_id`,
    `install_digest` = `config_digest(cfg)`. Constructor rejects `config_digest(cfg) !=
    pending.install_digest` and `dump_install(cfg) != pending.install_text`
    (`StepFailed("pending")`). Is assembled after steps 1–3, checkouts and `build_uid`.

    Table actions lines/strings §3.3 — `install_actions(run: InstallRun) -> Mapping[str,
    Callable[[Facts], None]]`. Each value — `route_action(layout, id,
    <Row.action>, calls=install_calls(run), python_key=run.python_key,
    build_uid=run.build_uid)` (Task 7, R33.F14: verification own
    phases, over `run_route`; rev 8 r8); `install_calls(run) -> dict[str, Call]` =
    `acceptance_calls(...)` (Task 7, that also `python_key`, own `ctx: RouteContext`) and
    calls release (`write_release_json`, `register`, `activate`, `write_atomic` input,
    commands and `install.toml`); `LATER_LEAVES = {}` (leaves 7a, 8 and 8a already in
    `acceptance_calls`), R33.F7 — implementation
    calls routes:

    <!-- install-route-calls:begin -->
    | Action | Calls in order (with conditions and objects) |
    |---|---|
    | `build-dir` | `prepare_dir` releases/<id> |
    | `build` | `run_build` from `df-build` → `write_atomic` accept/<id>.toml: built |
    | `seal` | `reap_user_processes` df-build → `seal` releases/<id> |
    | `copy` | `accept_copy` releases/<id> → `write_atomic` accept/<id>.toml: copied |
    | `copy-partial` | `remove_own_tree` releases/<id> → `accept_copy` releases/<id> → `write_atomic` accept/<id>.toml: copied |
    | `verify` | if is/exists `staging/<id>/tree`: `cleanup_tree` staging/<id>/tree → if is/exists `staging/<id>` without `tree`: `remove_empty_dir` staging/<id> → `check_links` releases/<id> → `verify_chmod` releases/<id> → `verify_sources` releases/<id> → `distribution_problems` releases/<id> → `static_problems` releases/<id> → `cleanup_build_home` build_home/tmp → `cleanup_build_home` build_home/cache → `transfer_check` releases/<id> → `tree_digest` releases/<id> = mark → `write_atomic` accept/<id>.toml: max(stage, verified) |
    | `admin` | if is/exists `admin-python/.staging`: `remove_own_tree` admin-python/.staging → if no `admin-python/cpython-…`: `install_admin_python` admin-python/cpython-… → if is/exists `admin-python/.staging`: `remove_own_tree` admin-python/.staging → if is/exists `admin/<id>`: `remove_own_tree` admin/<id> → `install_admin` admin/<id> → `write_atomic` accept/<id>.toml: admin |
    | `register` | `write_atomic` releases/<id>/release.json → `write_atomic` /etc/df/releases.toml |
    | `activate` | `activate` /opt/df/current |
    | `launcher` | `write_atomic` bin/darkfactory-entry.py → `write_atomic` bin/darkfactory → if `/usr/local/bin` passes policy trusted paths: `link_command` /usr/local/bin/darkfactory |
    | `commit-config` | `write_atomic` /etc/df/install.toml → `remove_durably` pending.toml |
    | `cleanup` | if root `releases/<id>` at root: `remove_own_tree` releases/<id> → if root at `df-build`: `cleanup_tree` releases/<id> → if is/exists `staging/<id>/tree`: `cleanup_tree` staging/<id>/tree → if is/exists `staging/<id>` without `tree`: `remove_empty_dir` staging/<id> → if is/exists `admin/<id>`: `remove_own_tree` admin/<id> → if is/exists mark: `remove_durably` accept/<id>.toml |
    | `rollback` | if id not in `releases.toml` and root `releases/<id>` at root: `remove_own_tree` releases/<id> → if id not in `releases.toml` and root at `df-build`: `cleanup_tree` releases/<id> → if id not in `releases.toml` and is/exists `staging/<id>/tree`: `cleanup_tree` staging/<id>/tree → if id not in `releases.toml` and is/exists `staging/<id>` without `tree`: `remove_empty_dir` staging/<id> → if id not in `releases.toml` and is/exists `admin/<id>`: `remove_own_tree` admin/<id> → if id not in `releases.toml` and is/exists mark: `remove_durably` accept/<id>.toml → `remove_durably` pending.toml |
    <!-- install-route-calls:end -->

    Table — display/mapping `render_route_calls()` (rev 8, r10): full deployment
    `ROUTES` actions with conditions and objects each step, retries not are collapsed/merged;
    wrappers `WRAPS` implement `write_atomic` (`write_mark` — mark,
    `write_release_json`, `register` — registry) and `remove_durably` (`drop_mark`).
    Verify `r18-local-check/check_plan.py` and test `test_action_table_is_route_unfolding`.

    Names actions and functions verifies against test: keys `install_actions` = set `Row.action`
    without `""` and `"stop"` (`ACTIONS`). Reading automaton — `read_for(run) -> Callable[[],
    Facts]`: `read_facts` with `df.admin.admin_ready` (Task 8a) and `L`, binding verifies against test
    (R33.F5, I3): `L` is queried only when `intact` (m3), therefore `read_for` not
    outputs `intact` anew — `launcher_ready` = `admin.launcher_ready(layout, id,
    python=<record>.admin_python)` per record registry (review PR #628: without third digest
    tree and bypass admin-Python on each reading). `command_ready(layout, release_id) -> bool` (=
    `command_ready_of(layout, id, registry_entry(...))`): no record registry or not
    `intact` (`accept.entry_intact`) → `False`, otherwise `admin.launcher_ready(layout, id,
    python=<record>.admin_python)` — before registration nothing not is read from unverified
    `admin/<id>`. That also function bootstrap verifies functional command (per record snapshot,
    without reading registry), and route `launcher` writes `release_entry_text(layout, id)` (`0644`)
    and `launcher_text(layout, <Python record registry>, platform)` (`0755`); no record —
    `StepFailed("launcher")`. Text input is generated from `admin.entry_source(layout, id)` =
    `admin_dir(id)/df/launcher_entry.py` being activated id (`entry_text(layout, source)`:
    `O_NOFOLLOW|O_NONBLOCK`, only usual file, ≤ 1 MiB, UTF-8, exactly one line/string
    `_ROOT` — otherwise `Refused("launcher")`, at `release_entry_text` — `StepFailed("launcher")`;
    line/string `_ROOT = "/"` — frozen inter-version contract, M13), and `launcher_ready`
    compares with topics and source (review Task 8a, M-1 — fixed, spec §3.9).
    `commit-config` writes `pending.install_text` in `/etc/df/install.toml` (`0644`), then
    `remove_durably(pending.toml)`. If files commands previous release byte-by-byte equal new
    (that also source input and that also Python), `L` is true already after `activate`, and automaton
    proceeds `registered → launched`, skipping `launcher` (9-A C3; in v1 so/thus always when
    reinstallation — that also configuration).
    Command calls/names Python one release, therefore rollback or resumption to release with
    other `admin_python` leave `L` false for this id: route rollback/resumption
    must/is obligated reach before `launcher` for active id, when `L` is false (F16; input
    `sys.executable` with record not verifies against — otherwise recovery via/through `darkfactory` was
    would closed). Without trusted `/usr/local/bin` installation prints full path commands. Trusted checkouts
    (`fetch_reference`, Task 7) — before `drive`, in `layout.verify_dir/<repo>` (R33.F34).

    Verifying `uv` (spec §3.2, owner decision 22.10, Task 7a): before `run_build` — for
    each repo profile `uv_config_problems(refs[r]/pyproject.toml,
    refs[r]/uv.toml or None, refs[r]/uv.lock)` per trusted checkout. Problems **all**
    repo — one `StepFailed("build", …)` with prefix `<repo>:` at each lines/strings (file and
    key), and not first (sample Task 2); `run_build` in this case not starts. Files checkout
    are read how/as data; unreadable — problem of that also list.

    Action `verify` per final copy — route `verify`: route `cleanup_staging`
    (conditions — whether there is `staging/<id>/tree` and `staging/<id>`; already remote staging — both
    step skipped, rev 8 r8), `check_links`, protocol `verify_chmod`, verification
    `verify_sources`, `distribution_problems` against `expected_distributions` from lock
    trusted checkout, `static_problems`; over `cleanup_build_home` for `tmp` and for
    `cache` — separate steps (rev 8, r9: already remote — `"absent"`, success), then
    `transfer_check` (nothing not deletes).

    Over `tree_digest` must/is obligated match with `mark.tree_digest`, and is written mark
    `max(mark.stage, "verified")`: when `admin` — with former `admin_digest` and
    `admin_python` (mark not is lowered, §3.3). Any problem — `StepFailed` with list.
  - `run_install(layout, requested: InstallConfig, snap: Snapshot, pending: Pending |
    None, *, fail_after: str | None = None) -> str` — one installation under lock,
    returns id. Order fixed (I6, M5, M6): `recover_pending`; `generation_begin`
    (on odd generation — without record); except/besides `resume` — `next_release_id`, then
    `new_pending(requested, id, snap.release_id)` (fresh `run_id`, `install_text =
    dump_install(cfg)`, `install_digest = config_digest(cfg)`) is written atomically; steps 1–3
    (`run_steps`, `fail_after` — seam tests); checkouts; `uv_config_refusal`;
    `retry_quarantine`; `InstallRun`; `drive`; `generation_end`. **G4** (I9, 9-D1): refusal
    `drive` step `damaged` **or** any refusal actions, after which release run
    is classified `damaged` (`_now_damaged`: verification after actions stops
    run name actions, not `damaged`; error reading facts leaves outcome refusal),
    becomes `StepFailed("damaged", <text> + " (stopped: <step>: <detail>)")`;
    `current` and record registry are read anew how/as own changes writer
    (`accept.current_is(layout, id)`, public): `current` on release run — text G1(a),
    otherwise — text G2.
  - I9 (decision owner 23.10, R51–R53; design `task-9-i9-design.md`), everything in
    `df/install.py`:
    - «consistent state» — no `pending.toml`, and `current` is absent/missing, `intact`
      or registered and starts with `release.id_prefix(install.manifest_sha,
      platform)` (spec §3.8);
    - **G1** `unfinished_damage(layout, snap, pending) -> str | None` — in `cli._writer`
      immediately after verification `read_pending` with snapshot, before filter `pending`, `_later`,
      `_requested`, refusal functional commands, M9 and `run_install`, that is/exists and before `models
      set`: (a) `pending.toml` is/exists, `current` = its id, release not `intact` (A1–A5 design);
      (b) `pending.toml` no, `current` not `intact` and not consistent (H1 first installation,
      manual fix `install.toml`, `cur` without `reg`). `pending.toml` is/exists, and `current` not
      its id — G1 is silent (usual path §3.8: retry when corrupted previous). Values
      snapshot plus `accept.entry_intact` (tree and `admin/`), is computed only when (a)
      or (b) are possible; refusal nothing not changes and not is journaled;
    - **G2** — in `recover_pending`, branch «previous `current`, that also configuration» (above);
    - **G3** — only order: M9 (`_close_odd_generation`) is called after G1, means
      generation is closed only in consistent state; `detail` its `warn` ends
      `current = <id|no>`;
    - **G4** — in `run_install` (above);
    - `Damage(kind: Literal["switched", "unclosed", "pending"], release_id, run_id,
      current, registered, install, agrees)`, `damage_of(...)` and
      `damaged_refusal(layout, damage) -> str` — one source text for G1(a)
      (`switched`), G1(b) (`unclosed`) and G2 (`pending`); exact texts anchored test
      `test_damaged_refusal_text`. Text calls/names id, state and only remaining steps:
      copy (`pending.toml`, if is/exists, and journal) outside `/opt/df`, `/etc/df`, `/var/lib/df`;
      delete `pending.toml`; `unlink current` — only when after deletion state not
      will become consistent (G1(a) not `agrees`; G1(b) always); over command:
      `BOOTSTRAP init …` without `install.toml` (with hint «configuration previous attempt —
      install_text in copy pending.toml», if `pending.toml` was), `darkfactory install
      (if command refuses — BOOTSTRAP install)` for G2 when `current` on previous
      (bootstrap refuses when functional command, M16), otherwise `BOOTSTRAP install`; then
      «current not switch, generation not modify, releases/, admin/ and releases.toml not
      touch». `BOOTSTRAP = "sudo <python ≥ 3.12> -I -B -S <checkout
      devtools>/df/bootstrap.py"`. Nor one text not advises `doctor` (in this state
      unavailable), return `current` or fix generations. Refusal M10 also without `doctor`.
  - `main(argv: Sequence[str], *, mode: Mode, read: ReadResult | None, lock_fd: int | None,
    layout: Layout | None = None) -> int` in `cli.py` (`layout` — layout root input:
    with Task 14, D2, input passes its, and `writer`/`reader` without it/her — error programs, code 2;
    bootstrap its not passes — then `default_layout()`; tests pass own). Set
    key arguments call from input and `df.paths.Layout(Path(<root>))`, which input
    builds layout from administrative code, — frozen inter-version contract, how/as
    line/string `_ROOT` (M13; spec §3.9):
    - `mode`, `read`, `lock_fd` passes input commands (Task 8a). `writer` requires `lock_fd` and
      `Stable`, `reader` — `lock_fd is None`, `bootstrap` — nor of that, nor another; other —
      error programs, code 2;
    - parsing (`_Parser`: `exit_on_error=False`, `error()` throws, N1; `allow_abbrev=False`
      at each parser). Mode, derived from parsed arguments (`parsed_mode`:
      `writer` for `WRITER_COMMANDS` per `(command, rest[0])`), must/is obligated match with
      `launcher_entry.mode_of(argv)`, and `--` where-or in `argv` — refusal (9-B I-2;
      `UsageError`, code 2) — before verification `euid` and any dispatching. Subcommand-writer
      in mode `reader` — code 2 (input not took lock); bootstrap accepts only
      `init`/`install`;
    - `euid == 0` (seam `cli.ROOT_UID`) for each subcommands-writer — before `writer_lock`
      (M14); configuration `init` (`--cli NAME=PATH`, each name one time) is verified
      there also, before locks;
    - `reader` with `Transitional`: `doctor` — transitional diagnostics (Task 12), remaining — code
      2, «proceeds or interrupted administrative operation: wait for its end; interrupted will repeats from root (darkfactory install or darkfactory models set)»;
    - `bootstrap` — only from `df/bootstrap.py`, `read is None`: `main` itself takes
      `writer_lock`, performs `settle_on_acquire` and reads `read_raw`. Absence locks
      mode not defines. Python ≥ 3.12, flags `-I -B -S` and subcommands `init`/`install`
      verifies itself/self `bootstrap.py`;
    - path writer (`_writer`): `parse_snapshot`; `read_pending` exactly one time and verification with
      `pending_present`; **G1**; while is/exists `pending.toml` — only `init`/`install`/`doctor`
      (`PENDING_ALLOWED`, M19), otherwise «is/exists incomplete installation: complete darkfactory
      install»; `models`/`doctor` — `_later` («not yet is implemented (Task 10/12)», unknown
      name — refusal, and not `KeyError`); `_requested`; in bootstrap — refusal functional commands
      (M16: no `pending.toml`, is/exists `current`, record `allowed`, `command_ready_of` per
      record snapshot — code 2, «command is working (release <id>): use darkfactory»; Task
      8a F10, flag `--recover` no); M9 — odd generation without `pending.toml` is closed
      `generation_end` with `warn` (`run_id="generation"`); `run_install`; print «installed
      release <id>; command: <path>» — reference `/usr/local/bin`, only if it indicates on
      our command, otherwise full `/opt/df/bin/darkfactory`.

    Subcommands:
    - `init --manifest-repo R --manifest-sha S --profile P --cli NAME=PATH...` — requires
      `euid == 0`; when existing `install.toml` — code 2, «installation already is/exists: darkfactory
      install». Order: snapshot from input (or `settle_on_acquire` and `read_raw` in
      bootstrap), `recover_pending`,
      new `Pending` (if needed),
      steps;
    - `install` — that also with configuration from `pending.toml`, if it is/exists, otherwise from
      `install.toml`; nor of that, nor another — «no /etc/df/install.toml: start with bootstrap
      init»;
    - `doctor` (Task 12);
    - `models` (Task 10).

    Codes exit (M7): 0 — success; 2 — `Refusal`, `UsageError`, `StepFailed`, `TreeError`,
    `ConfigError`, `ManifestError`, `UnsupportedLock`, `OSError`: `darkfactory: <step>:
    <detail>` for `StepFailed`; `darkfactory: <message>` for `Refusal` and
    `UsageError`; `darkfactory: <Type>: <message>` for `TreeError`, `ConfigError`,
    `ManifestError`, `UnsupportedLock`, `OSError` (9-B m3); 3 — `NeedsHuman` (instruction in stderr); 1 — other, with tracing (error
    programs, in that number `AssertionError`).

- [ ] **Step 1: Failing tests**

```python
def test_next_id_skips_registered_quarantined_and_leftovers(tmp_path): ...
def test_activate_refuses_unregistered_revoked_or_admin_missing(tmp_path): ...
def test_activate_is_atomic_relative_symlink_and_syncs(monkeypatch, tmp_path): ...
def test_clean_pass_walks_rows_in_table_order(fake_world): ...
    # without failures: journal actions = build-dir, build, seal, copy, verify, admin, register,
    # activate, launcher, commit-config
@pytest.mark.parametrize("step", ["manifest", "trusted-paths", "build-user"])
def test_interrupt_prep_step_then_rerun_completes(fake_world, step): ...   # current run_steps
def test_crash_matrix(fake_world): ...
    # transfer r18-local-check/model.py on current code (classification — those same ROWS, settle —
    # those same FACT_SOURCES): model failure OS from fake_world enumerates effects fsutil, and **each
    # call fault_point** — point failure (window «apparently, not anchored»); failure OS rolls back
    # everything unanchored/uncommitted. Starts/beginnings — first installation and update (reference already is/exists). For
    # each points each actions — failure process and failure OS, before two in a row; retry —
    # current path input → settle_on_acquire → main → recover_pending → drive (not drive
    # separately, S1-R6-N1) reaches until committed, current, install.toml and command
    # agreed; damaged not is reached. Outcome cleaner — branching (S1-R12-N1):
    # fake_world passes and tree, and quarantine; executed all variants, except/besides NOT_MODELED
    # (otherwise failure); each primitive is returned with own change pinned; tree
    # not is lost from parent and quarantine simultaneously — via identity tree, while not via
    # field (S1-R13-N2: second tree via to that same path not hides loss first).
    # How/as is built (9-D2, R49 → R55): engine tests/df/crash_matrix.py (Matrix). Point
    # failure — each fault_point and each synchronization current run (F5); POINTS
    # fault_point clean run anchored: first installation 49, update 26
    # (update — with changed code input, so that launcher was executed). Each point —
    # snapshot State, branches proceed with snapshot, prefix not is retried. CI (386 runs,
    # MATRIX_RUNS): depth 1 — each fault_point × {failure process, failure OS} × both
    # start; depth 2 — «failure process, then failure OS on first synchronization after
    # settle_on_acquire retry» (F3); other configuration — only where current after
    # failure no (I8); runs with unsuccessful cleaner (outcome quarantine) × 2. Expected id
    # retry named explicitly (9-C C7: id run; after commit — next; SECOND — for
    # other configuration). Point, where under pending damaged release, — failure (i9 == []).
    # Executed all simulated variants, all parents SYNC_PARENTS and all cases
    # sync_twin_cases(). Depth 1 in all points synchronization, full iteration
    # (FULL_CHUNKS cover exactly range(POINTS[start])) — only slow; depth 2 in
    # points synchronization retry not is iterated nowhere
@pytest.mark.parametrize("dropped", ["etc_df", "opt_df", "releases", "release_root",
                                     "staging", "admin", "opt_bin", "local_bin"])
def test_crash_matrix_settle_twins(fake_world, dropped): ...
    # settle without directory dropped → test_crash_matrix finds counterexample (absence —
    # failure test); install and accept not required for security (§3.3 «Local
    # verification»), but enter in settle. How/as is built (R55): each duplicate, waiting
    # counterexample, in CI — pinned schedule in both sides (rule in place —
    # counterexample no; removed — is/exists), PINNED_RUNS. REDUNDANT on current code (finding
    # 9-D2, rule remains): release_root (sole fact — mode root; mask
    # verify_chmod and parent synchronization release.json when register —
    # test_crash_matrix_release_root_masking) and admin (mask own synchronization
    # install_admin and remove_own_tree — test_crash_matrix_settle_admin_masking); their
    # iteration — slow, test_crash_matrix_redundant_twins
@pytest.mark.parametrize("start", ["first-install", "upgrade"])
@pytest.mark.parametrize("window", ["releases.toml", "bin/darkfactory", "usr-local-link"])
def test_visible_unsynced_then_retry_then_os_crash(fake_world, start, window): ...
    # S1-R5-N1: failure process after rename, before sync_dir parent; retry; failure OS before
    # next anchoring → current → registered intact-release, command is/exists,
    # pending.toml deleted only after it/her
@pytest.mark.parametrize("mode", ["writer", "bootstrap"])
@pytest.mark.parametrize("window", ["releases.toml", "tree-removal"])
def test_rollback_with_unsynced_fact_then_os_crash(fake_world, mode, window): ...
    # I8: writer — main(mode="writer") directly, isolated verification recover_pending
    # (via/through input other configuration when pending unreachable: init refuses when
    # install.toml, install takes configuration from pending.toml).
    # S1-R6-N1, current path input/bootstrap → main → recover_pending (not drive):
    # releases.toml — failure process after rename, before sync /etc/df; tree-removal — after
    # deletion tree, before sync releases/. Retry with other configuration → rollback → failure OS →
    # no unregistered tree without pending.toml
@pytest.mark.parametrize("trees", ["release", "admin", "release+admin"])
def test_rollback_durable_before_pending_removed(fake_world, trees): ...
    # S1-R7-N1, path input/bootstrap → settle_on_acquire → recover_pending → cleanup →
    # remove_durably(pending): trees durable before start rollback (in incl. root 0755);
    # failure OS immediately after deletion pending.toml, before next drive → not a single
    # root-tree id without pending.toml. Duplicates: protocol remove_own_tree without sync_dir
    # parent (releases/, then admin/) → counterexample must/is obligated be
    # (test_rollback_durable_twin_without_parent_sync[releases|admin])
@pytest.mark.parametrize("case", ["after-tmp", "after-cache", "both-absent", "root-0700"])
def test_verify_retry_after_build_home_cleanup(fake_world, case): ...
    # S1-R9-N1, current path drive → verify → cleanup_build_home → transfer_check:
    # interruption after deletion tmp (after cache; both are absent/missing with start; root
    # releases/<id> returned to 0700) → retry until committed; cleanup_build_home gives
    # "absent"; observer: not a single root-access inside build_home
def test_cleanup_build_home_absent_differs_from_error(fake_world): ...
    # find: code 0 and empty → "absent"; code ≠ 0 (no access to build_home) → StepFailed;
    # launched=False → StepFailed; not a single from them not "absent"
def test_admin_python_rename_then_os_crash(fake_world): ...
    # S1-R10-N2: interruption after rename Python before sync_dir(admin_python), then failure OS →
    # retry: settle → Python no → route admin: remove_own_tree(.staging), installation,
    # remove_own_tree(.staging) → committed; A not is true neither in one iteration without Python
def test_upgrade_keeps_shared_admin_python(fake_world): ...
    # S1-R10-N2: Python profile already installed previous release → route admin skips
    # install_admin_python; previous release and its admin/<id> not touched; A is true
@pytest.mark.parametrize("prim", sorted(ABSENT_OK))
def test_crash_matrix_absent_ok_twins(fake_world, prim): ...
    # prim rejects absent object → for cleanup_build_home test_crash_matrix gives
    # refusal retry verify (form r9); for cleanup_tree — passes (all calls under
    # conditions), how/as in r18-local-check/twins.py; other — failure. How/as is built (R55):
    # cleanup_build_home — pinned schedule in CI in both sides; running
    # cleanup_tree — slow. Form retry r9 in world without repo matches with first verify
    # (build_home/cache no), its itself holds test_verify_retry_after_build_home_cleanup
def test_verify_retry_after_staging_removed(fake_world): ...
    # S1-R8-N1: verify deleted staging/<id>, chmod 0755 done/completed, process crashed before marks;
    # retry current via/by input/bootstrap → copied → verify: steps cleanup_staging
    # skipped conditions, installation is completed
def test_rollback_with_staging_container_then_os_crash(fake_world): ...
    # S1-R8-N1: durable staging/<id> (with tree and without), retry with other configuration →
    # route rollback → failure OS immediately after deletion pending.toml → remainder id no
@pytest.mark.parametrize("step", [(r, i) for r, s in ROUTES.items()
                                  for i, (g, *_) in enumerate(s) if g])
def test_crash_matrix_route_guard_twins(fake_world, step): ...
    # condition step step is considered true → test_crash_matrix gives refusal primitive on
    # absent object; exceptions models — exactly GUARD_NOT_NEEDED from
    # r18-local-check/twins.py (S1-R10-N3): ("cleanup", 1) — after step r=root object
    # no, cleanup_tree absent — "removed"; ("launcher", 2) — in matrix
    # /usr/local/bin trusted, forced truth nothing not changes; false branch
    # verifies test_usr_local_link_only_when_trusted (Task 8a). In the current code
    # (9-D2 F1, R55) literal test — only second: cleanup_tree rollback at first requires
    # ready account df-build and for absent tree, therefore first condition needed and
    # its duplicate waits counterexample. CI — 11 pinned schedules in both sides
@pytest.mark.parametrize("case", sync_twin_cases())
def test_crash_matrix_protocol_twins(fake_world, case): ...
    # case = (protocol, variant, step[, parent]) — common source with twins.py (S1-R13-N3);
    # sync-step substituted empty (for protocol from SYNC_PARENTS — only on call with this
    # parent) → test_crash_matrix gives counterexample exactly when case ∈ SYNC_NEEDED; otherwise
    # passes (covers settle after actions); for example, ("cleanup_tree", "tree", 2,
    # "releases") — counterexample, ("cleanup_tree", "tree", 2, "staging") — no.
    # How/as is built (R55): waiting counterexample — 12 pinned schedules in CI in both
    # sides; two from them are caught only failure OS in point synchronization (F5) —
    # remove_own_tree parent admin_python and remove_empty_dir staging; their schedules
    # anchored via name (Schedule.anchor: first synchronization staging/.quarantine after
    # 3rd or 4th record accept/<id>.toml), answer/response unreachable means «re-pin», while
    # not defect. Running (covered settle after actions, 9-C C2) — slow
def test_crash_matrix_acquire_twin(fake_world): ...
    # settle_on_acquire substituted empty → test_crash_matrix finds counterexample (absence
    # — failure test); model — twins.py «no settle_on_acquire». How/as is built: form
    # no-op — pinned schedule in CI in both sides (that same, what/that at settle releases);
    # form without id-dependent directories pending.toml (9-C C1) — REDUNDANT on current code:
    # before drive their read only conditions route rollback, while primitive each step anchors/commits
    # own result before deletion pending.toml (test_crash_matrix_acquire_twin_id_paths, slow)
@pytest.mark.parametrize("point", ["member", "mid-copy"])
def test_crash_inside_copy_then_rerun(fake_world, point): ...
@pytest.mark.parametrize("after", ["activate", "launcher", "commit-config:install.toml"])
def test_crash_after_activation_completes_same_id(fake_world, after): ...
    # retry: that same id, command installed, install.toml = pending, pending deleted last
@pytest.mark.parametrize("mark", ["verified", "admin"])
@pytest.mark.parametrize("crash", ["process", "os"])
def test_os_crash_model_keeps_only_synced_effects(fake_world, mark, crash): ...
    # substitution fsutil: effects without sync are rolled back → retry not skips transfer-check and admin
@pytest.mark.parametrize("action", ["activate", "commit-config"])
def test_crash_after_activate_before_journal_done(fake_world, action): ...
    # M19: in Task 9 — via facts (committed, without record done in journal); half
    # «doctor: level 1 via facts» — Task 12 (test_level1_ignores_journal)
def test_resume_with_other_config_rolls_back(fake_world): ...
    # interruption after build; retry init with other manifest_sha → tree cleaned, new id
def test_registered_unactivated_survives_rollback(fake_world): ...
def test_rollback_after_unsynced_admin_removal_then_os_crash(fake_world): ...
    # counterexample models r4: failure process after deletion admin/<id> without sync_dir(admin);
    # retry with other configuration (rollback); failure OS → admin/<id> not returned (settle)
def test_rollback_after_verify_chmod(fake_world): ...
    # interruption after chmod 0755 in verify; retry with other configuration → tree deleted
def test_reader_interleaved_with_install_commit(fake_world): ...
    # reader between reading current and install.toml; installation fully/completely transitions on B →
    # reader receives snapshot A entirely or refusal, but not mixture; installation not waits reader
def test_process_crash_after_current_rename_then_os_crash(fake_world): ...
    # failure process between rename current and sync_dir(opt); retry; then failure OS models
    # after commit-config → current and install.toml agreed (counterexample r3-local-check)
def test_install_actions_cover_rows(): ...
def test_action_table_is_route_unfolding(): ...
    # from Task 7 (R33.F4): keys install_calls(...) == route_leaves() ∪ WRAPS; block
    # install-route-calls in docstring install_actions == render_route_calls()
@pytest.mark.parametrize("name", sorted(ROUTES))
def test_routes_match_table_with_real_calls(fake_world, name): ...
def test_uv_config_refused_before_build_lists_all_repos(fake_world): ...
    # Task 7a/§3.2: two repo — [tool.uv] exclude-newer at one, uv.toml at another →
    # StepFailed("build") with both files and keys; not a single launch run_as(df-build)
def test_release_json_distributions_from_the_accepted_tree(fake_world): ...
    # I4 (renamed): distributions_declared == lists, which distribution_problems
    # accepted on that same tree, read in fresh context run; registry —
    # index: "not declared"; lock_sha256 — from trusted checkout (M12)
    # R33.F3: test_routes_match_table Task 7 with all current calls (install_calls),
    # without stubs LATER_LEAVES; that same python_key, what/that at install_actions
def test_read_facts_binds_admin_predicates(fake_world): ...
    # R33.F5: drive reads facts with df.admin.admin_ready and launcher_ready
def test_install_digest_is_one_value(fake_world): ...
    # from final review Task 7 (M1): install_digest, with which read_facts reads
    # marks, == config_digest(install), under which their writes acceptance_calls; one
    # value is passed both explicitly; duplicate with different values — drive costs on
    # first post-verification (fail-closed)
def test_home_found_by_retry_is_settled_before_ready(fake_world): ...
    # from Task 5 (R21, R33.F22). S1-R6-N1: rename_noreplace → failure process → retry
    # (settle_on_acquire) → ready → failure OS → home directory in place; duplicate without
    # settle_on_acquire — directory no
def test_rollback_failure_names_its_step(fake_world): ...
    # 7-D2: TreeError wrappers remove_own_tree / remove_empty_dir outside drive (rollback)
    # comes without name step — recover_pending calls/names step refusal
def test_generation_even_after_success_and_rollback(fake_world): ...
def test_init_lock_loser_changes_nothing(fake_world): ...   # second init when busy lock: files /etc/df and /var/lib/df byte-by-byte previous
def test_init_refuses_existing_install(fake_world): ...
@pytest.mark.parametrize("entry", ["bootstrap", "darkfactory"])
@pytest.mark.parametrize("config", ["same", "other"])
def test_init_with_pending_first_install(fake_world, entry, config): ...
    # S1-R7-N3: first installation interrupted before commit-config (install.toml no, pending.toml
    # is/exists): init with that same configuration continues that same id; with other — rollback and new id.
    # I8: entry=bootstrap — so/thus; entry=darkfactory (interrupted after activate) — same and other
    # continue that same id, requested configuration not is applied, warn in journal
def test_init_with_pending_and_install_toml_refused(fake_world): ...
    # pending.toml and install.toml is/exists → init code 2, «installation already is/exists: darkfactory install»;
    # files byte-by-byte previous
def test_commands_refuse_while_pending(fake_world): ...     # models set → code 2
    # M19: common filter before dispatching; models — stub before Task 10
def test_init_requires_root(monkeypatch): ...               # euid≠0 → code 2, «needed sudo»
# transferred from Task 8a (F4, F10, F16)
def test_entry_raw_fields_match_df_state(): ...
    # launcher_entry.RAW_FIELDS == fields current df.state.RawSnapshot
@pytest.mark.parametrize("run", ["bootstrap-init", "writer-upgrade", "writer-resume"])
def test_main_rereads_nothing(fake_world, run): ...
    # snapshot from input; observer os.open/os.readlink/os.stat/os.lstat: part snapshot in main
    # are read only from white list I2 (Interfaces, state.py), pending.toml —
    # read_pending exactly one time; reader — not a single
def test_install_committed_without_local_link(fake_world, capsys): ...
    # local_bin=trusted falsely → link_command not triggered/caused, L is true without references, installation
    # reaches until committed and prints full path /opt/df/bin/darkfactory
def test_bootstrap_refuses_healthy_command(fake_world): ...
    # current, allowed, intact, L → code 2 «use darkfactory»; broken command
    # (L is false) or pending → bootstrap continues
def test_reader_mode_refuses_writer_subcommand(fake_world): ...
    # main(["install"], mode="reader", ...) → code 2
def test_rollback_to_other_admin_python_rewrites_launcher(fake_world): ...
    # F16: rollback to release with other admin_python → route reaches before launcher, L is true
def test_entry_text_from_activated_admin_code(fake_world): ...
    # review Task 8a, M-1: input is written from admin/<id>/df/launcher_entry.py being activated id;
    # launcher_ready compares with it/him same — bootstrap-checkout and code previous release not source

# How/as is built — added parts 9-A…9-D2 (beyond list above)
# test_release.py (9-A): next_id_names_are_exact (M1), next_id_broken_registry_refused,
# activate_crash_after_rename_leaves_only_current, activate_reuses_one_temporary_name,
# release_json_schema_fields_and_mode, release_json_replaces_the_builders_file (N3),
# release_json_needs_the_release_dir, release_json_refused_unless_the_copy_is_the_marks,
# register_appends_an_allowed_entry, register_refuses, register_wrappers_name_their_step,
# rollback_calls_are_the_route_unfolding,
# rollback_without_build_uid_refuses_a_foreign_tree (I5),
# rollback_never_runs_as_build_user_before_it_is_ready and its positive duplicate
# rollback_runs_the_cleaner_when_the_account_is_ready (9-A I-1),
# clean_pass_routes_match_table_with_real_calls (D3: together with test_routes_match_table
# Task 7 on all current calls), command_ready_reads_nothing_before_registration,
# command_ready_uses_the_entry_python, read_facts_asks_l_only_when_intact (m3),
# launcher_without_registry_entry_refused, install_run_guards_its_invariants,
# install_run_platform_is_the_hosts, python_declared_survives_a_new_process_after_verified
# (I4). Alongside: test_admin.py (launcher_ready against source release, bad source),
# test_launcher_entry.py (entry_text from source), test_accept.py (python_declared
# marks, entry_intact), test_drive.py (M4/M5 journal).
# test_state.py (9-B): part snapshot, bad current, reference instead of part, snapshot
# reader with pending — refusal.
def test_trust_order_before_any_execution(fake_world): ...
    # I6, test-observer: step 1 → step 2 → step 3 → fetch_reference → uv_config_refusal →
    # retry_quarantine → drive; not a single git/uv/tar before successful step 2; positive
    # control — test_commands_run_as_df_build_only_after_step2
def test_rollback_needs_trusted_parents(fake_world): ...
    # I7: untrusted /opt → StepFailed("trusted-paths") before any deletion
def test_rollback_judges_an_absent_parent_by_its_ancestor(fake_world): ...
    # 9-B I-1: /opt/df no, /opt untrusted → refusal, pending.toml intact, lines/strings rollback no
@pytest.mark.parametrize("side", ["opt", "etc"])
def test_step2_judges_an_absent_dir_by_its_ancestor(fake_world, side): ...
def test_step2_refuses_a_linked_dir(fake_world): ...                # «not directory»
def test_build_user_step_runs_nothing_as_df_build_before_ready(fake_world): ...   # M4
def test_odd_generation_without_pending_is_closed(fake_world): ...  # M9
def test_third_current_is_refused(fake_world): ...                  # M10, without doctor
def test_pending_text_and_digest_are_one_value(fake_world): ...     # M8
def test_pending_must_match_the_snapshot(fake_world): ...           # I2
def test_argv_forms_never_split_mode_and_dispatch(fake_world): ...
    # 9-B I-2: 11 forms × 3 mode — `--` before and after subcommands, option before subcommands,
    # abbreviation, prefix subcommands, retry, empty argv, models set: code 2 without
    # tracings, run_install not triggered/caused, var not created
def test_check_mode_refuses_any_disagreement(): ...
def test_exit_codes(fake_world): ...           # M7; «<Type>: message» for refusal without step
def test_bootstrap_proceeds_over_a_revoked_release(fake_world): ...
def test_damaged_first_install_names_pending_then_current(fake_world): ...
    # renamed (I9 §5.6): «delete pending» before/earlier «unlink current»
# test_crash_model.py (9-C): rules R1–R9 models failure OS and its limits L1–L4.
# test_crash_windows.py (9-C), beyond list above:
# rollback_durable_twin_without_parent_sync, created_home_is_durable_before_ready,
# fsutil_is_the_models, prep_dirs_keep_their_modes_across_os_crash,
# lock_dirs_keep_their_modes_across_os_crash,
# account_created_through_main[process|os] (9-C Minor 8: current create_build_user and
# verify_build_user via/through main; only path platforms host — Linux in Task 13).
# test_crash_create.py (9-C, class «created — in final kind/form»):
@pytest.mark.parametrize("crash", ["process", "os"])
def test_lock_and_step2_every_crash_position(fake_world, crash): ...
    # each position phases locks and step 2 (106 points models, 27 calls df, number
    # anchored): no visible name with non-final mode; retry reaches before drive; after
    # still/also one failure OS directories, lock and pending.toml — in final modes
@pytest.mark.parametrize("crash", ["none", "process", "os"])
def test_setgid_parents_never_leave_a_setgid_dir(fake_world, crash): ...
    # R9 models (Linux, inheritance S_ISGID): /opt and /var/lib — 2755; retry reaches before
    # drive, directories exactly in own modes, directories operator not touched
def test_step2_widens_roots_narrower_dirs_only(fake_world): ...
def test_pending_written_then_entry_retry_then_os_crash(fake_world): ...
# test_fsutil.py (9-C, 9-D1): duplicates make_dir/create_file in each positions;
# test_every_fs_mutation_is_accounted_for — each change FS in df/*.py (flags os.open
# via contents) accounted for in FS_SITES with cause; test_every_process_start_is_named —
# each launch process accounted for in SUBPROCESS_CREATORS (limit guard: what/that do/make themselves
# processes, code outside df/*.py and calls from another module it does not see — docstring).
# test_install_i9.py (9-D1; design task-9-i9-design.md §5; each refusal: code 2,
# «darkfactory: damaged:», id release, without doctor; files /etc/df, /var/lib/df and current
# before and after equal; no fetch_references, run_as and steps 1–3):
@pytest.mark.parametrize("state", ["first-A2", "first-A4", "first-A5", "reinstall-A4",
                                   "reinstall-A5"])
def test_i9_switched_damaged_refused(fake_world, state): ...
    # G1(a) on four paths one states: writer install, bootstrap install, bootstrap
    # init that same and other configuration; unlink — exactly at first installation before A5
def test_i9_switched_damaged_admin_entry_then_bootstrap(fake_world): ...
@pytest.mark.parametrize("pending", [True, False])
def test_i9_switched_unregistered(fake_world, pending): ...
def test_i9_bare_pending_deletion_first_install_refused(fake_world): ...
    # G1(b); generation remained odd, lines/strings generation warn no (G3)
def test_i9_bare_deletion_and_even_generation_first_install_refused(fake_world): ...
def test_i9_bare_deletion_first_install_other_config_refused(fake_world): ...
    # manual fix install.toml on other sha — «not agreed with it/him», unlink
def test_i9_switch_back_only_refused_early(fake_world): ...   # G2 before steps and network
def test_i9_registered_damaged_before_activate_refused_early(fake_world): ...
def test_i9_models_set_refused_first(fake_world): ...   # G1 before/earlier filter pending and _later
def test_i9_backstop_uses_fresh_current(fake_world): ...
def test_i9_backstop_damage_during_resume(fake_world): ...
    # «(is stopped: launcher: active → damaged)»
def test_i9_backstop_before_activate_names_g2(fake_world): ...
@pytest.mark.parametrize("unreadable", [False, True])
def test_i9_backstop_keeps_other_failures(fake_world, unreadable): ...
    # G4 not wider needed: refusal actions over integer release remains own
def test_i9_procedure_reinstall(fake_world): ...
@pytest.mark.parametrize("state", ["first-A2", "first-A5"])
def test_i9_procedure_first_install(fake_world, state): ...
def test_i9_procedure_after_switch_back(fake_world): ...
def test_i9_procedure_reentrant(fake_world): ...
def test_i9_procedure_step_undone_by_os_crash(fake_world): ...
@pytest.mark.parametrize("kind", ["tree", "admin"])
def test_i9_normal_path_damaged_after_commit(fake_world, kind): ...
def test_i9_normal_path_retry_between_generation_and_pending(fake_world): ...
def test_i9_normal_path_retry_before_activate(fake_world): ...
def test_i9_committed_odd_generation_damaged(fake_world): ...
def test_i9_bare_deletion_reinstall_proceeds(fake_world): ...
    # R53: code 0, new id <sha12>-<plat>-3 ≠ R; activate and drive — only with new id;
    # record R in registry not changed (registered, inactive)
def test_i9_resume_intact_unaffected(fake_world): ...
def test_i9_rollback_other_config_unaffected(fake_world): ...
def test_damaged_refusal_text(): ...            # exact texts G1(a)/G1(b)/G2, 9 cases
def test_damaged_refusal_never_advises_doctor(): ...
# test_crash_matrix.py (9-D2), beyond six tests above (CI, except/besides marked slow):
def test_crash_matrix_settle_admin_masking(fake_world): ...
@pytest.mark.parametrize("pair", ["activate", "install_admin/3", "link_command",
                                  "accept_copy/4"])
def test_crash_matrix_drive_settle_masking(fake_world, pair): ...
    # settle iteration drive: everything in place — no; removed only synchronization pairs — no
    # (its covers settle drive); removed both — counterexample. verify_chmod/1 and
    # install_admin_python/3 it does not covers (their mask register and
    # install_admin_python/1)
def test_crash_matrix_release_root_masking(fake_world): ...
    # verify_chmod/1 and release.json removed — no; still/also and settle release_root — counterexample
def test_crash_matrix_acquire_twin_id_paths(fake_world): ...          # slow, REDUNDANT
def test_crash_matrix_twin_hunts(fake_world, twin): ...               # slow
def test_crash_matrix_redundant_twins(fake_world, twin, phase): ...   # slow
def test_crash_matrix_full(fake_world, chunk): ...                    # slow, 1 704 run
def test_crash_matrix_sync_points(fake_world, start): ...             # slow, F5
def test_crash_matrix_quarantine_branches(fake_world, start): ...     # slow
def test_crash_matrix_all_cleaners(fake_world, start): ...            # slow
    # CI branches retry with unsuccessful cleaner only for releases; slow — all
```

`fake_world` — fixture `tests/df/conftest.py`. Replaces only lower operation (rev 8,
r10, S1-R10-N1): mechanism launch `run_as`/`spawn_as` (how/as `fake_layout`), `pkill`/`ps`
inside `reap_user_processes`, `os.fchown`/`os.chown`, `uv` (fixture executable file
for `install_admin_python`), and also external for reception `fetch_reference`,
`create_build_user`, `verify_build_user`, `whoami_as`. Leaves routes (`cleanup_tree`,
`cleanup_build_home`, `install_admin_python`, `receive_tree`) — genuine. Fixture
lays out fixture tree release under `Layout(tmp_path)` over `fake_layout` (Task 7):
dummy `build_uid` and seam `fsutil.owner_uid` (R33.F1). Model failure OS
— wrapper over `fsutil`: it remembers unsynchronized changes and rolls back their when
«failure».

How/as built (9-C, 9-D2): `fake_world` = `make_fake_world(make_fake_layout(…))` —
`World` (`tests/df/install_world.py`: stubs installation, `writer` — half writer
input, `entry` — genuine path input `launcher_entry.acquire → take_snapshot → main`,
`bootstrap`, `crash_at`, `kill_at`, `killed`, `retry`; function `interrupt`,
`committed_problems` — successful run anchored entirely, nothing unpinned, —
`at_rest_problems`) plus `CrashModel` (`tests/df/crash_model.py`). Rules models (its docstring; spec §3.3
«Synchronization»): R1 synchronization file anchors content, mode and owner, not name
(bare `fsync` file on macOS not is considered); R2 synchronization directory — its record and its
mode/owner, not descendants (`chmod`/`chown` anchors only synchronization the very
object); R3 `sync_tree`; R4 failure OS leaves pinned, pinned name without
synchronization object is returned «how/as was born»; R5 name, pinned in two directories,
is returned in both; R6 failure OS — new loading (`boot_id`); R7 failure process leaves
files how/as is/exists and cancels that, what/that did/made handlers dying code; R8 simulates
only root world; R9 (per choice) Linux-inheritance `S_ISGID`. Limits L1–L4 named
there also. Retry after failure proceeds input, when `current` is/exists. API for matrix: `points`,
`trap`/`untrap`, `drop_syncs`, `snapshot`/`restore`, `os_crash`, `unsynced`,
`is_durable`, `identity`, `durable_names`. in `test_crash_matrix.py` world — on module (base runs common, each
test resets counters `Matrix.reset`). Slow tests (`@pytest.mark.slow`) per
default not are selected (`addopts = "-m 'not slow'"` in `pyproject.toml`); run —
`uv run --frozen pytest -q -m slow tests/df` (about 90 minutes, chunks ≤ 590 with); slow
test, named only node id without `-m slow`, is selected (code 5). Each test prints and
approves own number runs (literal). Model literals `r18-local-check`
(`GUARD_NOT_NEEDED`, `ABSENT_NOT_NEEDED`) copied with with origin and not
are imported (M20).

- [ ] **Step 2–4:** FAIL → implement → PASS
- [ ] **Step 5: Commit** `feat(df): install transaction, registration, activation, init/install`
  (how/as built: commits parts 9-A…9-D3, one PR on all Task 9, R48).

### Task 10: Models — `models.toml`, `darkfactory models list|set`

**Files:**
- Create: `df/models.py`
- Modify: `df/cli.py` (subcommand `models`)
- Test: `tests/df/test_models.py`

**Interfaces:**
- Consumes: `writer_lock`, `generation_begin`, `generation_end` (Task 4); `Snapshot`
  (Task 9) — `models list` takes `models.toml` from passed snapshot and file itself/self not reads;
  `write_atomic` (Task 1).
- From Task 9 (resolved, 9-B I-2, 9-D1): `models set` is reached only via/through parsed
  mode — `cli.parsed_mode` must/is obligated match with `launcher_entry.mode_of(argv)`, `--` in
  `argv` already rejected, therefore `rest` subcommands `models` never not starts with `--`.
  Dispatching replaces stub `cli._later("models")` (`LATER["models"]`), but proceeds
  **after** guard I9 G1 (`install.unfinished_damage` in `cli._writer`) and filter
  `pending.toml` (`PENDING_ALLOWED`): `models set` when corrupted release under
  incomplete installation refuses `damaged`, when `pending.toml` — «complete
  darkfactory install» (tests `test_i9_models_set_refused_first`,
  `test_commands_refuse_while_pending` remain green with genuine subcommand).
- Produces:
  - `ROLES: tuple[str, ...] = ("interview", "author", "reviewer", "executor-review",
    "edge-check", "judge")`.
  - `ROLE_CONTEXT: Mapping[str, str]` (decision №3) — sole table; future
    launchers (stage 2) import its from here.
  - `HARNESSES = ("claude", "codex")`.
  - `SUPPORTED_PARAMS: Mapping[str, frozenset[str]] = {"claude": frozenset(), "codex":
    frozenset()}` — parameters, which adapter (Task 11) can pass. Parameter outside set
    — `ConfigError` when `parse_models` and `models set` (rev 8 §3.6).
  - `ModelChoice(harness: str, model: str, effort: str | None, params: Mapping[str, str])`.
  - `ModelsConfig(default: Mapping[str, ModelChoice], products: Mapping[int,
    Mapping[str, ModelChoice]])` — key product — `repository_id`.
  - `parse_models(text: str) -> ModelsConfig` — clean parsing (rev 8, r5): readers
    pass `snap.models_text`; `load_models(path) -> ModelsConfig` =
    `parse_models(path.read_text())` — only in path writer `models set` under lock;
    `dump_models(cfg) -> str`. Schema `df/models/v1`;
    tables `[roles.<role>]` and `[products."<repository_id>".roles.<role>]`; unknown role,
    harness or key — `ConfigError`.
  - `resolve(cfg: ModelsConfig, role: str, product: int | None) -> tuple[ModelChoice, str]`
    — `(selection, source)`, source — `"shared"` or `"product <id>"`; roles without selection —
    `ConfigError`.
  - `config_hash(choice: ModelChoice) -> str` — SHA-256 canonical JSON (keys
    sorted).
  - CLI:
    - `darkfactory models set <role> --harness H --model M [--effort E] [--param k=v]...
      [--product ID]` — `euid == 0`. Reading, change and `write_atomic` proceed under
      `writer_lock` and between `generation_begin`/`generation_end` (Task 4), remaining record
      not are changed;
    - `darkfactory models list [--product ID] [--json]` — columns: role, harness, model, effort,
      source, state verification (from Task 11; before it/her — `not verified`).

    `--product` unknown product: if `products.toml` is absent/missing — «product not
    registered (stage 3)», code 2.

- [ ] **Step 1: Failing tests**

```python
def test_role_context_covers_all_roles():
    assert set(ROLE_CONTEXT) == set(ROLES)
    assert set(ROLE_CONTEXT.values()) == {"df-exec", "df-review"}
    assert {r for r, u in ROLE_CONTEXT.items() if u == "df-exec"} == {"interview", "author"}
def test_unsupported_param_refused(tmp_path): ...   # params={"temperature": "0"} → ConfigError, in load and in set
def test_product_override_wins_and_names_source(): ...
def test_unknown_role_harness_key_refused(tmp_path): ...
def test_set_preserves_other_entries_and_is_atomic(tmp_path): ...
def test_concurrent_sets_of_two_roles_both_persist(tmp_path): ...  # two process; losing lock retries or receives code 2, not a single record not lost
def test_env_does_not_override(monkeypatch, tmp_path):
    monkeypatch.setenv("DF_MODEL_AUTHOR", "x"); monkeypatch.setenv("ANTHROPIC_MODEL", "y")
    assert resolve(parse_models(P.read_text()), "author", None)[0].model == "claude-opus-5-5"
def test_list_columns_text_and_json(tmp_path, capsys): ...
def test_list_uses_snapshot_text_only(tmp_path, capsys): ...
    # models list receives snapshot A; models.toml replaced on B; audit hook: no open
    # models.toml; output — per A
def test_set_requires_root(monkeypatch): ...
```

- [ ] **Step 2–4:** FAIL → implement → PASS
- [ ] **Step 5: Commit** `feat(df): models.toml and models list/set`

### Task 11: Probes models

**Files:**
- Create: `df/probe.py`
- Modify: `df/models.py` (state verification in `list`)
- Test: `tests/df/test_probe.py`, `tests/df/test_probe_isolation.py` (marker `harness`),
  `tests/df/fixtures/probe/{claude-ok.json,claude-error.json,claude-http500.json,
  codex-ok.jsonl,codex-neterr.jsonl,codex-http500.jsonl}` (genuine outputs),
  `tests/df/harness_world.py` (sentinel-trees hooks, MCP, configs are built at the time
  test: in them absolute tmp-path, therefore static `fixtures/probe/sentinel/` no),
  `tests/df/harness_stub.py` (local stub provider)
- Create (as a fact Step 3): `docs/evidence/2026-10-24-df-probe-isolation.md`

**Interfaces:**
- Consumes: `ModelChoice`, `ROLE_CONTEXT`, `config_hash`, `resolve` (Task 10); `run_as`
  (Task 5); `InstallConfig.approved_cli` (harnesses `claude`, `codex` — approved CLI,
  §3.10).
- Produces:
  - `ADAPTER_VERSION = "2"`; `PROBE_PROMPT = "Reply with the single word OK."`.
  - `Exclusion(argv: tuple[str, ...], env: Mapping[str, str])` — elements pinned
    call, which per Step 3 exclude unobservable source (§3.6). Other kinds conditions
    no: condition, depending on from method authorization, account or ustriples organization,
    not representable, and such profile not is supported.
  - `ManagedSource(kind: Literal["file", "mdm", "server"], locator: str, observable: bool,
    allowed_digests: frozenset[str], excluded_by: Exclusion | None)`.
  - `exclusion_holds(ex: Exclusion, argv: Sequence[str], env: Mapping[str, str]) -> bool` —
    `ex.argv` enters in `argv` how/as continuous undersequence, and each pairsand `ex.env`
    is/exists in `env` with topics and value.
  - `HarnessProfile(version: str, argv: Callable[[Path, ModelChoice], list[str]],
    auth_files: tuple[str, ...] | None, managed: tuple[ManagedSource, ...],
    isolation_verified: bool)`. `auth_files = None` means `backend_unknown`.
  - `HARNESS_PROFILES: Mapping[tuple[str, PlatformName, str], HarnessProfile]` — key
    `(harness, platform, SHA-256 executable file)` (§3.6 «Admission»). Hashes and lists
    `managed` fills Step 3; before it/him table empty, and probes not are supported. Candidates
    for Step 3, both version with `isolation_verified=False`:
    - `("claude", "2.1.301")` — candidate argv: `[h, "-p", "--model", m, "--output-format",
      "json", "--max-turns", "1", "--setting-sources", "<value per Step 3>",
      "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--tools", "",
      *(["--effort", e] if e else []), PROMPT]`;
      `auth_files`: Linux — `(".claude/.credentials.json",)`, macOS — `None` (keychain
      keys);
    - `("codex", "0.163.0")` — candidate argv: `[h, "exec", "--ignore-user-config",
      "--ignore-rules", "-c", 'cli_auth_credentials_store="file"', "-c", "mcp_servers={}",
      "-m", m, "--json", "--skip-git-repo-check", "--ephemeral", "--sandbox", "read-only",
      *(["-c", f'model_reasoning_effort="{e}"'] if e else []), PROMPT]`;
      `auth_files = (".codex/auth.json",)` on both platforms — repository anchored
      flag.
  - `admit(harness: str, path: Path, platform: PlatformName, *, argv: Sequence[str], env:
    Mapping[str, str]) -> HarnessProfile | str` — admission §3.6, **without execution
    of that-or**. `argv` and `env` — exactly those, what/that will be passed launch probes (formed before
    admission per `ModelChoice` and roles):
    1. `path` — approved CLI; final target — usual file with magic Mach-O/ELF (script →
       «not is supported: installation-script»);
    2. SHA-256 targets → profile; no profile → «not is supported: unknown executable
       file <sha>»;
    3. `isolation_verified` is false → «not is supported: isolation not confirmed»;
    4. `managed_context(profile)`: each observable source is absent/missing or its hash ∈
       `allowed_digests`; present unconfirmed or unreadable source — refusal; at
       unobservable source `excluded_by` is required and `exclusion_holds(excluded_by,
       argv, env)` truly, otherwise refusal.

    Line/String — reason refusal; harness in this case not is executed nor time. **Separate launch
    `--version` no** (§3.6, rev 8, r4): `harness_version` record — `profile.version`
    profile, pinned over SHA-256.
  - `managed_context(profile) -> tuple[str | None, list[str]]` — `(digest observable
    sources, problems)`.
  - `PARAM_FLAGS: Mapping[str, Mapping[str, Callable[[str], list[str]]]]` — that also set
    keys, what/that `SUPPORTED_PARAMS` (Task 10; in v1 empty). Parameter without record — `ConfigError`
    before launch.
  - `probe_cwd_problems(layout: Layout) -> list[str]` — `layout.probe_cwd` exists,
    belongs to root, empty. Nor in it, nor in parents no `.claude`, `CLAUDE.md`,
    `AGENTS.md`, `.codex`, `.git`.
  - `ProbeParse(ok: bool, actual_model: str | None, error: str | None)`;
    `parse_output(harness: str, stdout: bytes) -> ProbeParse`:
    - claude — one JSON-object; `is_error` is false → `ok`; `actual_model` — sole key
      `modelUsage`, otherwise `None`;
    - codex — JSONL; event `turn.completed` → `ok`, `actual_model = None`;
    - unparseable output — `ok=False`, `error="answer/response not parsed"`. Output roles over «verified»
      not is accepted.
  - `AuthObservation(tracking: Literal["tracked", "unavailable"], reason: Literal["no_file",
    "unreadable", "backend_unknown"] | None, files: tuple[dict[str, object], ...])`;
    `observe_auth(profile: HarnessProfile, home: Path) -> AuthObservation`. States:
    - `backend_unknown` — `profile.auth_files is None`; files not are read at all;
    - `tracked` — although would one pinned file read; `files = [{path, mtime_ns,
      sha256}]`;
    - `no_file` — nor one pinned file no;
    - `unreadable` — file is/exists, but reading not succeeded.

    Content files not is saved.
  - `ProbeRecord` → JSON `schema = "df/probe/v1"`. Fields:
    - `role`, `product`, `time`;
    - `harness`, `harness_version`, `adapter_version`, `isolation = "verified"`;
    - `requested_model`, `actual_model` (`null` = «not reported»), `effort` (`"default"`,
      if not set), `params`, `config_hash`, `executable_sha256`, `managed_digest`;
    - `auth_tracking` (`"tracked"` or `"unavailable: <reason>"`), `auth_files`;
    - `outcome ∈ {confirmed, not_confirmed}` (only result call), `reason`.
  - `run_probe(role: str, product: int | None, cfg: ModelsConfig, install: InstallConfig,
    layout: Layout, *, runner=run_as) -> ProbeRecord | str`. Line/String — «not verified:
    <reason>» or «not is supported: <reason>»; launch harness in this case no.
    Order:
    1. role OS exists (before stage 2 — no → «not verified: role df-exec not created (stage
       2)»);
    2. harness approved;
    3. `probe_cwd_problems` empty;
    4. formation `argv = profile.argv(path, choice)` and `env = {HOME: home roles, PATH:
       directory harness + /usr/bin:/bin, LANG: C.UTF-8}` — profile before admission is taken only
       how/as data per SHA;
    5. `admit(..., argv=argv, env=env)` — admission without execution; line/string → «not
       is supported: <reason>»;
    6. launch: `runner(ROLE_CONTEXT[role], argv, env=env, cwd=layout.probe_cwd,
       network=True, timeout=120)` — those also `argv` and `env`, what/that passed admission. This
       sole call harness; `harness_version = profile.version`.

    Timeout or network error → `not_confirmed`, `reason` starts with «access not
    confirmed». Record — `layout.probes_dir/<role>.json` or
    `<role>@<repository_id>.json`, `0644` root.
  - `ProbeStatus(text: str, current: bool)`; `probe_status(rec: ProbeRecord | None, choice:
    ModelChoice, *, harness_version: str | None, auth: AuthObservation | None,
    executable_sha256: str | None,
    managed_digest: str | None) -> ProbeStatus`. First suitable rule:
    1. no record → `not verified`, `current=False`;
    2. `harness_version` or `auth` equal `None` → `data unavailable: needed sudo`,
       `current=False`;
    3. changed `config_hash`, `adapter_version`, `harness_version` or
       `executable_sha256`, `managed_digest` → `is outdated: <field>`, `current=False`;
    4. changed observability: `tracking` or `reason` record ≠ current, in any side →
       `is outdated: auth`, `current=False`;
    5. both sides `tracked`, files differ → `is outdated: auth`, `current=False`;
    6. `outcome = not_confirmed` → `not confirmed: <reason>`, `current=False`;
    7. `outcome = confirmed`, `tracking = unavailable` → `successful probe <time>; relevance
       authorization not installed`, `current=False`;
    8. `outcome = confirmed`, `tracking = tracked` → `confirmed <time>`, `current=True`.

    in JSON-output `models list` and `doctor` — fields `status`, `current`, `auth_tracking`, and not
    only text.
  - CLI: `darkfactory doctor --probe-models [--product ID]` — `euid == 0`; probes per all
    roles (for product — per roles with its selection).

- [ ] **Step 1: Failing tests (unit)**

```python
def test_argv_claude_and_codex_exact(): ...
def test_unverified_version_never_launches(monkeypatch): ...
    # isolation_verified=False → runner not triggered/caused neither time, result «not is supported: …»
def test_unknown_executable_never_launched(monkeypatch, tmp_path): ...
    # unknown SHA-256 → runner not triggered/caused neither time
def test_single_launch_without_version_call(monkeypatch): ...
    # spy-runner: exactly one call, its argv/env — objects, elapsed admit; not a single
    # call with --version; harness_version record = profile.version
def test_script_install_unsupported(tmp_path): ...       # #!/usr/bin/env node → «installation-script»
@pytest.mark.parametrize("case", ["present-unapproved", "unreadable", "unobservable-not-excluded"])
def test_managed_context_blocks_before_launch(monkeypatch, case): ...
@pytest.mark.parametrize("formed,launched", [("with-exclusion", True),
                                             ("without-exclusion", False),
                                             ("env-differs", False)])
def test_exclusion_checked_on_actual_invocation(monkeypatch, formed, launched): ...
    # one SHA and profile; runner triggered/caused exactly one time (probe) only when launched
def test_launch_uses_admitted_argv_env(monkeypatch): ...   # runner received those same objects
def test_exclusion_type_has_no_free_text(): ...   # fields Exclusion — only argv and env
def test_probe_cwd_with_project_file_in_parent_refused(tmp_path): ...
def test_parse_claude_reports_actual_model(): ...
def test_parse_codex_model_not_reported(): ...
def test_unparsable_output_not_confirmed(): ...
def test_network_error_is_not_confirmed_not_forbidden(): ...   # reason.startswith("access not confirmed")
def test_role_user_missing_is_not_checked(monkeypatch): ...      # «not verified: role df-exec not created (stage 2)»
def test_backend_unknown_ignores_readable_file(tmp_path): ...    # macOS-profile claude: file is/exists → everything equal unavailable: backend_unknown
@pytest.mark.parametrize("field", ["config_hash", "adapter_version", "harness_version",
                                   "executable_sha256", "managed_digest", "auth"])
def test_status_stale_on_change(field): ...
def test_confirmed_without_auth_file_is_not_current(): ...
@pytest.mark.parametrize("before,after", [("tracked", "unavailable: no_file"),
                                          ("unavailable: no_file", "tracked"),
                                          ("unavailable: no_file", "unavailable: unreadable")])
def test_tracking_transition_makes_stale(before, after): ...
def test_confirmed_tracked_is_current(): ...
def test_param_without_adapter_flag_refused(): ...
def test_auth_observation_has_no_content(tmp_path): ...
```

- [ ] **Step 2: Run** → FAIL; **implement** → PASS.
- [ ] **Step 3: Verification isolation on genuine harnesses** (`tests/df/test_probe_isolation.py`,
  marker `harness`; locally and in CI with installed harnesses themselves needed versions). Without
  paid calls: request leaves on local HTTP-stub. For claude — `ANTHROPIC_BASE_URL`
  with test key in env only this test; for codex — provider via/through `-c` on
  stub. Scenarios for each version:
  - in `HOME` roles are located sentinel-hooks, user config with other model, effort and
    provider, MCP-server — nor one not triggers (sentinel-files not created);
  - stub received request with model from `ModelChoice`;
  - project config in parent `cwd` not impacts; when neutral `probe_cwd` verification
    `probe_cwd_problems` empty;
  - codex: substitution `auth.json` changes fingerprint, and keyring not is used (anchored
    `file`).

  - managed-sources: for each from list `managed` verify, what/that it actually
    is read before launch (file, profile MDM via/through `defaults read`/plist on macOS). For
    valid delivery — find elements argv/env, which its exclude **when any method
    authorization**, and write their how/as `Exclusion`; evidence references on that also `Exclusion`.
    Not found — profile not is supported.

  Final argv, SHA-256 executable file each platforms and list `managed`
  are written in `HARNESS_PROFILES`.
  `isolation_verified=True` is set separate commit **only** for passed versions, with
  reference on evidence. Not passed — remains `False`, and probes this version «not are supported».
- [ ] **Step 4: Commit** `feat(df): explicit model probes with verified harness isolation`

**Result Task 11 (decision owner 24.10, literally):** «Task 11 is accepted how/as implementation mechanism admission, execution and tracking probes. Claude 2.1.309 and Codex 0.163.0 remain unsupported; harnesses not are launched. Live acceptance model roles not passed. Change guarantee for valid policies is considered separately, for each harness». Profiles claude 2.1.309 and codex
0.163.0 (macOS arm64) anchored with `isolation_verified=False`; flip was not done. Tests on
genuine harnesses — marker `harness`, only per request (`pytest -m harness`). Transfers:
Linux-profiles and live acceptance probes from roles — Task 13 and stage 2; README — limitation (Task 14).

### Task 12: `darkfactory doctor` — level 1

**Files:**
- Create: `df/doctor.py`
- Modify: `df/cli.py`
- Test: `tests/df/test_doctor.py`

**Interfaces:**
- Consumes: `Snapshot`, `ReadResult`, `Transitional`, `parse_snapshot` (Task 9);
  `KNOWN_SCHEMAS`, `STAGE_OF` (Task 1); `tree_digest` (Task 3); `trusted_path_problems`, `approved_cli_problems`,
  `verify_build_user` (Task 5); `static_problems`, `expected_entrypoints` (Task 8);
  `admin_ready` (Task 8a); `parse_models`, `probe_status` (Tasks 10–11).
- From Task 9 (resolved, R52, 9-C):
  - `doctor` replaces stub `cli._later("doctor")`; in mode reader with
    `Transitional` and when `pending.toml` it shows transitional state.
  - When corrupted **administrative** code or `current` without record registry input
    refuses before import code, therefore `doctor` there unavailable (spec §3.8 «Corruption
    under incomplete installation»). Failures I9 and M10 on `doctor` do not reference and reference
    not will be: Task 12 not changes their texts (`test_damaged_refusal_never_advises_doctor`).
    When corrupted tree release (`admin/<id>` intact) `doctor` is launched and must/is obligated
    report `release.digest: violated`, and when open transaction — transitional
    state, not level 1.
  - Half «`doctor`: level 1 per facts» test Task 9
    `test_crash_after_activate_before_journal_done` — here (`test_level1_ignores_journal`).
- Produces:
  - `Check(id: str, status: Literal["ok", "violated", "not verified", "data unavailable"],
    reason: str, time: str)`.
  - `doctor_main(read: ReadResult, layout: Layout, *, euid: int, as_json: bool) -> int` —
    `Transitional(g)` → «level 1: not achieved — install.transitional: <text
    `cli._TRANSITIONAL`>» (R69: text Task 10 — «proceeds or interrupted administrative
    operation: wait for its end; interrupted will repeats from root (darkfactory install or
    darkfactory models set)»), in JSON `{"level1": "not reached",
    "state": "transitional", "generation": g}`; part snapshot not are used. `Stable` →
    `parse_snapshot(..., mode="reader")` → `level1_checks`. Code exit — that also, what/that at
    unachieved level 1 (R68: 0 — achieved, 2 — not achieved, 1 — error programs).
  - `level1_checks(snap: Snapshot, layout: Layout, *, euid: int) -> list[Check]` — §3.8,
    **only facts**, journal not is read; configuration and registry — only from `snap`. Set id:
    - `install.pending` — `pending.toml` no; is/exists → `violated: transitional state,
      complete darkfactory install`;
    - `etc.schemas` — texts snapshot (`install`, `models`, `releases`) parsed; other
      names directory `/etc/df` — per leaf walk of directory, without opening files snapshot: file schemas
      stage > 1 — `not verified (stage N)`; unknown file — `violated`;
    - `release.active` — `current` → record `allowed`;
    - `release.digest` — recalculation (`release_digest`, Task 7: excluded only
      `release.json`) = `release.json` = `releases.toml`; otherwise `violated: release
      corrupted`;
    - `release.admin` — `admin_ready(layout, snap.release_id,
      expected_admin_digest=snap.entry.admin_digest,
      expected_python=snap.entry.admin_python)` — both version from record snapshot (rev 8, r11);
    - `release.inputs` — `manifest_sha`/`profile` release = `install.toml`;
    - `release.perms` — tree root, without record for groups and all, without setuid, without ACL
      (`acl_present_path`; error → `data unavailable`);
    - `release.boundary` — `static_problems(release_dir, platform, expected)` empty, where
      `expected = {r: expected_entrypoints(release_dir/"src"/r)}` for each repo release,
      and only after how/as `release.digest` in order: `src/<r>` equal trusted
      checkout (proven `verify_sources` when reception and anchored digest, R40/F14);
    - `trusted.paths` — `trusted_path_problems` for `/opt/df`, `/etc/df`, `/var/lib/df`,
      administrative Python and commands;
    - `cli.approved`;
    - `build.user` — `verify_build_user` empty.

    Separately, without impacts on level: `staging.quarantine` — warning, if
    `staging/.quarantine` not empty. All verification read one `Snapshot` (Task 9), obtained
    input commands in mode reader (Task 8a): without locks, per counter generations.

    Without root (`euid != 0`) verification, requiring reading closed files, give `data
    unavailable: needed sudo`.
  - `level1_reached(checks) -> bool` — all `ok`, except/besides `not verified (stage N)` at files
    later stages.
  - `render_brief(checks) -> str` — «level 1: achieved» or «level 1: not achieved —
    <id>: <reason>» (first blocking); `render_json(checks, probes) -> str`.
  - Section models is output separately: role → `probe_status`. Without root — `data
    unavailable: needed sudo`. in level 1 models not enter (§2.4: probes — level 2).
  - Warning: match `(harness, model)` at `author` and `reviewer` — line/string
    «warning: models author and reviewer match»; on level not impacts (§3.6).

- [ ] **Step 1: Failing tests**

```python
def test_clean_install_level1_reached(fake_installed): ...
def test_tampered_file_breaks_digest(fake_installed):   # §3.8 «substitution file»
    (rel / "src/devtools/README.md").write_text("x")
    c = {x.id: x for x in level1_checks(snap(L), L, euid=0)}
    assert c["release.digest"].status == "violated"
    assert render_brief(...).startswith("level 1: not achieved — release.digest")
def test_doctor_transitional(fake_installed): ...      # Transitional(7) → JSON state=transitional
def test_level1_uses_passed_snapshot_only(fake_installed): ...
    # snapshot A passed; then install.toml, models.toml, releases.toml and current are changed on
    # B; is called current chain main(read=Stable(A)) → doctor_main → level1_checks and
    # section models, with all nested helpers (admin_ready, parse_models); audit hook:
    # no open install.toml/releases.toml/models.toml/pending.toml and readlink current;
    # result — per A (S1-R5-N2)
def test_level1_ignores_journal(fake_installed): ...
    # journal empty or without activate: done → level 1 achieved; fake done without current → not achieved
def test_pending_blocks_level1(fake_installed): ...
def test_quarantine_warns_without_blocking(fake_installed): ...
def test_admin_tamper_breaks_level1(fake_installed): ...
def test_acl_on_release_file_broken(fake_installed, monkeypatch): ...
def test_missing_file_is_unavailable_not_ok(fake_installed): ...
def test_later_stage_files_not_checked(fake_installed): ...
def test_unknown_etc_file_broken(fake_installed): ...
def test_same_model_author_reviewer_warns_only(fake_installed): ...
def test_json_lists_all_problems(fake_installed): ...
def test_doctor_transitional_via_public_entry(tmp_path): ...
    # from Task 8a (F4): current input `darkfactory-entry.py` (subprocess, -I -B -S) when
    # odd generation → code «level 1 not achieved», JSON {"level1": "not reached",
    # "state": "transitional", "generation": g}
```

- [ ] **Step 2–4:** FAIL → implement → PASS
- [ ] **Step 5: Commit** `feat(df): doctor level 1 from facts and model probe display`

### Task 13: Acceptance stage 1 — root-tests and CI on both platforms

**Files:**
- Create: `tests/df/observe.py` (observer root-accesses level OS, §3.8 rev 8 r5),
  `tests/df/root_world.py` (root world: layout, approved CLI, pin, `df-build`;
  R83/R88/R90/R91), root-tests in four files instead of one `test_acceptance_root.py`
  (R73): `tests/df/test_platform_root.py` (primitives platforms: `sudo -l`, account, ACL,
  loader, untrusted CLI, setgid) and `tests/df/test_acceptance_root_{install,copy,
  account}.py` (lines/strings §3.8 per groups), `tests/df/ci_step0.py` (facts Step 0 runner-and),
  `tests/df/ci_junit.py` (verification junit root-run), `tests/df/fixtures/proj/` (minimum
  uv-project: `[project.scripts] dfprobe = "dfprobe:main"`, one dependency with marker
  platforms, build-backend `hatchling`, `uv.lock`), `.github/workflows/df-stage1.yml`
- Modify: `pyproject.toml` (markers `root` and `network` alongside `slow` and `harness`;
  `addopts` excludes and `network`; R77), `tests/df/conftest.py` (root gate
  `pytest_collection_modifyitems`, fixtures `root_world`/`controls`, `DF_REQUIRE_PINNED_UV`;
  R77/R78), `.github/workflows/ci.yml` (`uv` 0.11.23), `tests/df/test_admin.py`
  (`DF_NETWORK_TESTS` → marker `network`), `tests/df/fixtures/sudo-l/*` (texts, removed in CI;
  R74)
- Create: `docs/evidence/2026-10-26-df-stage1-acceptance.md` (as a fact run)

**Interfaces:**
- Consumes: `install_steps`, `run_steps`, `drive`, `install_actions`, `level1_checks`,
  `seal`, `accept_copy(_hook=…)`, `receive_tree(_hook=…)`, `cleanup_tree`,
  `retry_quarantine`, `classify`, `run_as`, `spawn_as`, `whoami_as`, `main`; lines/strings
  `sync-note` journal `drive` (Task 7, R33.F10) and `distributions-note` step `verify`
  (Task 7a).

Root-tests (`@pytest.mark.root`) are skipped, if not done/completed `os.geteuid() == 0` and
`DF_ROOT_ACCEPTANCE == "1"`. Layout — `Layout(<R>)`, `<R>` = `<base>/df-acc-<pid>/r<n>`,
each level root `0755`, `<base>` = `/private/var/tmp-df` (macOS) or `/var/tmp-df`
(Linux); parents pass policy §3.10 (R83). Each path host in tests below
(`/opt/df/...`, `/usr/local/bin/df`, `/opt` and `/var/lib` with `2755`) — path under `<R>`;
system directories runner-and tests not change (R84). Pin profile indicates on local
bare-repo root with fixture project and is substituted in bypass `parse_profile` substitution
`install._profile` (R91): `file://` on Linux, `git daemon` on `127.0.0.1` (`git://`) on
macOS, where git refuses `file://` foreign/external owner — rule «only github.com» verified
in Task 2, selection sha with GitHub — test `network` `test_fetch_reference_sha_from_github`
(R79). User `df-build` — genuine, created `create_build_user`.

**Positive controls — shared fixture `controls`** (§3.8). Before any negative
test:
- `whoami_as("df-build")` = record `accounts.toml`;
- record in `build_home` from `df-build` passes;
- control address (local HTTP-server on external interface runner-and) available from
  `df-build` with `network=True`.

Failure control — `pytest.fail("infrastructure: …")`, not skip and not PASS. Each
negative test additionally requires `RunResult.launched`.

**Observer root-accesses** (`tests/df/observe.py`, §3.8 «Observation», rev 8 r5;
R92/R93/R98/R101):
- `observe_root_access(sources: Sequence[Path], *, control: Path, workdir: Path, scope:
  Path | None = None, record: Path | None = None) -> ContextManager[Observation]`;
  `Observation.status: Literal["observed", "unobserved"]`, `reason`, `violations:
  list[Access]`, `limits` (forms, which observer this OS not sees),
  `Observation.watch(path)` — source, appeared per course run (`releases/<id>` on
  `fchown`, tree in quarantine; R93); `Access(pid: int, euid: int, op: str, path: str, exe:
  str)`;
- included (R98): per identity `(st_dev, st_ino)` objects source, listed
  `lstat` before input and when `watch()`, and per path in writing on disk (aliases case and and
  normalization Unicode — refusal); chain parents each source passes
  `trusted_path_problems`, it, writing and identity are verified on input and on exit
  (change — `unobserved`);
- Linux — `auditctl` with key run: `-a always,exit -F arch=b64 -S <SYSCALLS> -F
  dir=<directory> -F euid=0 -k <key>` on each source, directory `control` and (notis required)
  `scope`; `SYSCALLS` — `creat, execve, execveat, getdents, getdents64, open,
  open_by_handle_at, openat, openat2`; rule `never`/`exclude` on host or grew `lost` —
  `unobserved`; events — `ausearch -k … --format raw` after exit from context; rules
  are removed in `finally`;
- macOS — `eslogger open readdir exec --format json` (Endpoint Security), running
  disconnectedly (events own parent it suppresses); violation — object under source or
  with its identity and `audit_token.euid == 0`; break `global_seq_num` — `unobserved`;
- positive control (R92) — unique timestamp, which itself/self observer creates in
  separate directory `control` (not in tree builder) on input and last action on
  exit; no `auditctl`/`eslogger`, no rights (TCC Full Disk Access for `eslogger`), timestamp not
  observed, events lost, failure `ps` or live root-descendant on exit →
  `status="unobserved"`;
- allowed operation over pinned parent (`fstatat`, `renameat`, `unlinkat` per
  name tree) these events not are; remote source is observed via/through parent
  with exception only its exact path and named operations (13-D);
- each form, which observer not sees, named in `Observation.limits` and is transferred
  in evidence (R101); new forms review not searches.

Step 0 records names events `eslogger --list-events` and support `-F dir` for list
system calls on versions OS CI. Duplicate observer with `status="unobserved"` —
`pytest.xfail("observer unavailable: guarantee §3.3 not confirmed")`; test reception,
cleanup or route with `status="unobserved"` — `pytest.fail`; evidence writes «not
confirmed» for this guarantee; this not PASS. Audit-hook Python remains additional
local control (Task 5).

- [ ] **Step 1: Tests per §3.8, per one on line/string**

Layout per files (R73): account, account-decoy and Linux-path via/through `main` —
`test_acceptance_root_account.py`; copy, reception, cleanup and quarantine on level leaves (R89) —
`test_acceptance_root_copy.py`; pure installation, route, release and command —
`test_acceptance_root_install.py`; gate canary, twins observer, broken
`run_as`, `sudo -l`, untrusted CLI, setgid, ACL and remainders loader —
`test_platform_root.py`.

```python
def test_clean_install_reaches_level1(root_world): ...
@pytest.mark.parametrize("action", ["build-dir", "build", "seal", "copy", "verify", "admin",
                                    "register", "activate", "launcher", "commit-config"])
def test_rerun_after_interrupt(root_world, action): ...   # interruption inside actions, retry drive
def test_real_tar_from_build_user_accepted(root_world): ...
    # tar from df-build via/through spawn_as → receive_tree: record root, long/not-ASCII names,
    # both references; digest result = digest source
def test_clean_pass_walks_automaton_in_order(root_world): ...
@pytest.mark.parametrize("point", ["member", "mid-copy"])
def test_crash_inside_accept_real_fs(root_world, point): ...
@pytest.mark.parametrize("after", ["activate", "launcher"])
def test_crash_after_activation_real_fs(root_world, after): ...   # retry: that same id, command is/exists, pending deleted
@pytest.mark.parametrize("stop_after", ["intent", "attr:*", "home-mkdir", "home-chown",
                                        "home-rename"])
def test_partial_account_creation_resumed(root_world, stop_after): ...
    # retry until ready; then whoami_as("df-build") = recorded UID/GID (S1-R5-N3).
    # attr:* — current stop/halt after each commands ACCOUNT_ATTRS this OS (macOS:
    # after RecordName and each dscl-attribute; S1-R6-N2) — verification boundaries primitives
    # OS §3.3: partial record visible, retry appends only missing
@pytest.mark.parametrize("case", ["record-before-intent", "partial-with-conflicting-gid"])
def test_conflicting_record_not_adopted(root_world, case): ...
    # pre-existing foreign/external record / partial record with foreign/external PrimaryGroupID → StepFailed,
    # record not touched
def test_foreign_home_dir_not_adopted(root_world): ...
    # pre-existing directory root on home path → StepFailed, directory not touched
def test_tamper_after_install_doctor_broken(root_world): ...
@pytest.mark.parametrize("race", ["dir-to-link", "link-retarget", "file-to-fifo",
                                  "hardlink-root-only-file", "saved-fd-writer",
                                  "growing-file", "growing-tree"])
def test_live_writer_during_copy(root_world, race): ...
    # writer — current process df-build, synchronization via/through _hook.
    # Waiting: TreeError either/or result how/as usual tree; root-only sentinel in result not fell into
    # (tar from df-build its did not read); observe_root_access(sources) on all path —
    # launch, classification, seal, reception, cleanup: violations empty, status="observed";
    # limits complied; vendor completed; open purposes from df-build → EACCES
@pytest.mark.parametrize("twin", ["root-child-cat", "root-ctypes-open", "prepare-dir-reopen"])
def test_root_access_observer_twins(root_world, twin): ...
    # prepare-dir-reopen (S1-R8-N2): prepare_dir, again/re- opening releases/<id> via
    # path after fchown, gives violation; current prepare_dir in coverage observation (boundary
    # — fchown) — violations empty, status="observed"
    # duplicates S1-R5-N4 on both OS: root-descendant /bin/cat reads file source and
    # discards data; root-process reads file via/through ctypes libc.open — both give
    # violation; sentinel in result in this case is absent/missing (audit-hook Python both skips)
def test_tar_failure_as_root(root_world): ...
    # R33.F35: root-variant test refusal tar Task 7 — file, unreadable for df-build;
    # bsdtar terminates stream with stderr «tar: (null)» (refusal correct, text lacking —
    # write in evidence), GNU tar — non-zero code (2)
def test_cleanup_of_000_tree(root_world): ...
    # df-build creates non-empty tree, puts/sets root and nested directories 000 and
    # stops: primary cleanup in releases/, retry quarantine and cleanup in
    # build_home delete tree; observe_root_access — how/as above (S1-R4-N4, S1-R5-N4);
    # GNU find on Ubuntu
def test_forked_producer_reaped_via_spawn_as(root_world): ...
    # tar from df-build via/through current spawn_as substituted wrapper, which generates
    # vendor and not waits its: after receive_tree no processes with UID df-build,
    # partial copy root 0700 remained (S1-R10-N3), writer_lock free — on both OS
    # (S1-R4-N3); next darkfactory install removes its route copy-partial
def test_gnu_padding_with_small_pipe(root_world): ...
    # Ubuntu: F_SETPIPE_SZ = 4096, GNU tar -b 64 (record 32 KiB): stream accepted without refusal
    # by deadline; alignment enters in max_stream_bytes
def test_silent_producer_released(root_world): ...
    # tar from df-build substituted on «writes 1 KiB and sleeps»: refusal for deadline, process df-build killed,
    # partial copy root 0700 until next launch; after exit commands writer_lock
    # free; retry with working tar — copy-partial deletes its and reaches until committed
def test_cleanup_of_growing_tree_quarantined_within_budget(root_world): ...
    # writer df-build creates files faster find -delete: for budget+ε remainder in
    # .quarantine, installation proceeds further; audit root-operations — how/as above
def test_quarantine_removed_by_next_install(root_world): ...
    # writer is stopped → next installation (retry_quarantine) deletes remainder
def test_build_user_after_seal_cannot_touch_destination(root_world): ...
    # process df-build starts after seal: reads and changes staging (so/thus and intended), but not
    # can open releases/<id> on record; result accepted how/as usual tree or refusal
@pytest.mark.parametrize("target", ["/etc", "../../..", "{LR}/../../../../etc/passwd", "chain"])
def test_dangerous_link_in_artifact_refused(root_world, target): ...
def test_internal_absolute_links_survive_rename_and_copy(root_world): ...
def test_missing_entrypoint_and_broken_help_refused(root_world): ...
def test_runs_after_build_dir_and_cache_removed(root_world): ...      # dfprobe --help from df-build without network
def test_boundary_on_real_release(root_world): ...
    # R40/F9, §2 preflight verification Task 8: current static_problems and transfer_check
    # via release, collected/built build.py, on both OS; on Ubuntu write that, what/that on macOS
    # measured, while on Linux no: linkage PBS-interpreter with libpython3.X.so.1.0 (RUNPATH
    # $ORIGIN/../lib) and is read whether then lib/libpython3.X.so.1.0._pth; RPATH/RUNPATH
    # wheels core (manylinux .libs, soname without RPATH); threshold transition uv on sh-trampoline;
    # sys.path both launches (h); composition python/<key>/bin at PBS on Linux — measured
    # controller 22.10 (disposable VM podman amd64, uid 1000, uv 0.11.23, `uv python
    # install 3.12.13`): those same 14 names, what/that on macOS; there same python/ = {.gitignore, .lock,
    # .temp, reference-alias, directory key}, python/<key> = {BUILD, bin, include, lib,
    # share} — how/as on macOS, python/<key>/lib/lib on Linux no; CI confirms again/re-;
    # forms text references venv and home: controller measured on Linux amd64 22.10 (podman,
    # uid 1000, uv 0.11.23) with argv builds (`uv python install --no-bin <key>`, `uv sync
    # --locked --no-editable --no-default-groups --project … --python
    # <rel>/python/<key>/bin/python3.12`) — those same forms with alias and that same home, what/that on
    # macOS: anchoring measured on both OS, CI confirms; $ORIGIN at libraries,
    # loaded via/through reference-file in other directory (glibc takes directory path loading,
    # (in) — actual directory; review Task 8, round 1, nit 5). Discrepancy with rules
    # (in)/(h) — finding, not fix test
@pytest.mark.parametrize("case", ["uid0", "admin-group", "foreign-home", "not-in-accounts"])
def test_preexisting_build_user_refused_before_build(root_world, case): ...
    # separate account-decoy; not a single process builds not is running
@pytest.mark.parametrize("case", ["builder-owned-parent", "intermediate-link", "acl-write"])
def test_untrusted_cli_refused_before_exec(root_world, case): ...
@pytest.mark.parametrize("target", ["release", "journal", "etc", "admin"])
@pytest.mark.parametrize("op", ["create", "write", "rename", "delete", "chmod"])
def test_build_user_cannot_modify(root_world, controls, target, op): ...
    # on control objects, created test; paired operation in build_home passes
def test_entrypoint_has_no_network(root_world, controls): ...
    # control address: with network=True: available, with network=False — connection error connection
def test_broken_run_as_fails_suite(root_world, monkeypatch): ...
    # run_as always returns 1 → controls crashes «infrastructure», while not PASS
def test_darkfactory_command_works_and_is_immutable(root_world): ...
    # /opt/df/bin/darkfactory doctor and models list work; two launch not change digest admin and release
def test_no_df_in_path(root_world): ...   # neither /opt/df/bin/df, neither /usr/local/bin/df not created
def test_admin_python_on_real_host(root_world): ...
    # Task 8a, F1/F8: on both OS current install_admin_python from root — exact key
    # build.python_key (on Linux — variant builds, which selected uv: key matched, A
    # is true, retry route not loops), verification in total tree passes; after
    # rename sys.prefix == admin_python/<key>, not a single reference not indicates in .staging;
    # corrupted loading via/through local mirror rejected. Linux before this run not
    # was measured — discrepancy with rules F1/F7/F8 — finding, not fix test
def test_step2_and_lock_under_setgid_parents_real_linux(root_world): ...
    # from Task 9 (9-C I5, RC2-C1): Ubuntu, current FS — /opt and /var/lib with 2755; bootstrap
    # init reaches until committed; directories step 2 and chains locks — exactly in own
    # modes (without S_ISGID), directories operator not touched. In Task 9 verified only
    # by emulation (R9 models); discrepancy — finding
@pytest.mark.parametrize("crash", ["process", "os"])
def test_account_created_through_main_linux(root_world, crash): ...
    # from Task 9 (9-C Minor 8, 9-D1 concern 5): current create_build_user/useradd and
    # verify_build_user via/through bootstrap init (main) on Ubuntu; interruption after rename
    # home directory, retry via/through main — committed; in Task 9 executed only path
    # platforms host (macOS)
def test_linux_loader_residuals(root_world): ...
    # from Task 5 (R26, owner decision 22.10): Linux-guarantee approved_cli_problems not
    # confirmed before this run — measure remainders models loader: subdirectories
    # glibc-hwcaps/tls system directories and record ld.so.cache outside ld.so.conf (itself/self
    # ld.so.conf with include code already bypasses);
    # approved CLI on Ubuntu not pulls library past SYSTEM_LIB_DIRS; discrepancy —
    # finding, not fix test
```

- [ ] **Step 2: Where proceeds root-run.** Only in one-time allocated environments macOS
  arm64 and Ubuntu x86_64, preferably CI (Step 3); on working machine person — no.
  Command run (R76: root not rewrites `.venv` and cache `uv` runner-and; last step
  cells): `sudo env "PATH=$PATH" HOME=<own directory root> UV_CACHE_DIR=<own cache>
  DF_ROOT_ACCEPTANCE=1 DF_REQUIRE_PINNED_UV=1 PYTHONDONTWRITEBYTECODE=1 uv run --frozen
  --no-sync pytest -p no:cacheprovider -q -m root tests/df`; after it/him
  `tests/df/ci_junit.py` verifies against junit: canary `test_root_gate_open` passed, root gate
  nothing not skipped, each collected root-test is/exists in junit.
  Two outcome not are mixed:
  - **positive controls** (`controls`, above) proceed before any negative test; their
    failure — `pytest.fail("infrastructure: …")`, run failed entirely, guarantee not
    are output;
  - **observer OS unavailable** (`Observation.status == "unobserved"`: no
    `auditctl`/`eslogger` or rights, loss events, invisible timestamp): duplicate observer —
    `xfail`, test reception, cleanup or route — `pytest.fail` (run failed); guarantee
    «root not is called to object source» in evidence — «not confirmed»; for it/her needed
    separate one-time test machine, PASS remaining tests its not replaces.
- [ ] **Step 3: Workflow `df-stage1.yml`.** Matrix `macos-15` (arm64; `macos-14` is removed
  GitHub 2 November 2026) and `ubuntu-24.04` (x86_64). First step each cells — explicit
  verification architectures: `test "$(uname -m)" = arm64` / `test "$(uname -m)" = x86_64`;
  mismatch — failure, not skip.
  - Actions overpinned those also SHA, what/that in `ci.yml`; `permissions: contents: read`;
    `persist-credentials: false`.
  - Steps: `uv python install 3.12` → `uv sync --frozen` → usual
    `uv run --frozen pytest -q -m 'not slow and not harness' tests/df` (with `network`) →
    root-run from Step 2 (controls — inside it/him, before negative tests).
  - macOS (R96): before tests root selects Command Line Tools (`xcode-select -s
    /Library/Developer/CommandLineTools`), verdict — `approved_cli_problems` the very df;
    `/usr/bin/git` image otherwise drives in `/Applications/Xcode_*.app` (uid 501, group with
    record), and df it/him valid/true refuses.
  - `uv` anchored on `UV_PINNED_VERSION` (0.11.23) and here, and in `ci.yml` (Task 8a): otherwise
    `test_uv_refuses_corrupt_download` in CI is skipped, and `install_admin_python`
    refuses per `UV_ADMIN_CONFIRMED`; `DF_REQUIRE_PINNED_UV=1` converts such skip in
    failure (R78). Markers `root` and `network` are registered in `pyproject.toml` (R77),
    `addopts` excludes `network` from local runs and `ci.yml`; opt-in `DF_NETWORK_TESTS`
    test `test_admin_python_relocation_precondition` (Task 8a, F9) is replaced marker
    `network`, and test proceeds in both cells matrix.
  - Before run — **probe mechanisms** topics and via/by, what/that `run_as`/`spawn_as` (under `sudo`
    runner-and, without password). Notsuccess — failure workflow with name mechanism, not skip:
    - **ubuntu-24.04**:
      - `sudo unshare --net -- setpriv --reuid=nobody --regid=nogroup --init-groups --
        /usr/bin/id -u` → UID `nobody`;
      - `sudo unshare --net -- /usr/bin/true`;
      - `readelf -d /bin/sh`;
      - `tar --version` (GNU);
    - **macos-15**:
      - `sudo -n -u nobody /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny
        network*)' /usr/bin/id -u` → UID `nobody`;
      - `otool -L /bin/sh`.

    Compatibility approved `tar` with receiver verify not these probes, and
    `test_real_tar_stream_accepted` (Task 3, usual run) and
    `test_real_tar_from_build_user_accepted` (root-run) on both cells matrix.
  - Linux-branches Task 7 (`verify_chmod` — `fchmod` per descriptor, bypass environment with
    `lib64 -> lib`, path descriptor via/through `/proc/self/fd` in `fake_layout`, refusal GNU tar
    notzero code in test refusal tar Task 7) executes already CI PR (`tests/df` on ubuntu);
    usual run Task 13 repeats their on both cells matrix.
  - Matrix failures Task 9 on **genuine FS Linux** (from Task 9, 9-D2 M-6): usual
    run cells ubuntu executes `test_crash_matrix` and pinned twins
    (`tests/df/test_crash_matrix.py`) — numbers runs anchored literals, and
    schedules synchronizations — per name (`Schedule.anchor`); answer/response `unreachable` on Linux
    — re-anchor, not defect. Slow set (`uv run --frozen pytest -q -m slow
    tests/df`, about 90 minutes) in CI not enters; was whether it run on Linux — line/string
    evidence.
- [ ] **Step 4: Run** — push branches; both cells matrix green. Reference on run write in
  evidence. Evidence divides/shares:
  - «fixture acceptance mechanism: pass (macOS arm64, Ubuntu x86_64)»;
  - «observer OS: observed / unobserved — not confirmed, needed separate machine» — per
    cell (failure controls here does not fall into: this failure run);
  - «verified implementation failures: …» and «designed, not tested: disconnection power»
    (§3.3);
  - «FULLFSYNC: directories without `F_FULLFSYNC` — lines/strings `sync-note` journal `drive`» per
    cell macOS (decision (and), Task 7, R33.F10); lines/strings no — «all directories accepted
    F_FULLFSYNC»;
  - nearby — line/string `distributions-note` step `verify` per cell (Task 7a): verification composition
    named how/as is/exists — «metadata distributions consistent with lock (declared); not
    proves absences extra code and origin files release»;
  - version `uv` run = version in name `UV_PROJECT_KEYS_<version>`; other — «list ustriples
    uv not re-verify for <version>», and not pass;
  - residual risk (§3.2, R33.F28): processes `df-build`, that survived failure installer in
    time `run_build`, can write in future `releases/<id>`;
  - «isolation harnesses: <version> verified / not verified» (Task 11 Step 3);
  - «`core` live: blocked / not run (waits `df-manifest-profiles`)»;
  - «Python release without Tcl/Tk (decision owner 25.10, spec §3.4): list
    `TCLTK_REMOVED_<version Python>` deleted build before `seal`; `import tkinter` not works»
    per cell.

  **Python without Tcl/Tk (13-B2, decision owner 25.10).** On Linux rule native files
  failed Tcl/Tk python-build-standalone (path search `/tools/deps/lib`). `run_build` after
  `uv python install` and before `uv sync` deletes from `df-build` measured list
  `TCLTK_REMOVED_3_12_13` (`rm -r` without `-f`: absent record — drift and refusal step
  `strip-tcltk` with hint «re-measure list»); Python profile without list — refusal step
  `manifest` before changes host (and again/re- in `run_build` before first commands). Rule (in) not
  is changed. Tests: accuracy list and unified composition on both OS, order and user step,
  refusal when drift (`test_build.py`); measurement both keys `uv` (`network`); root-test
  `test_installed_python_has_no_tk_but_core_works` (no `tkinter`/`turtle`, work `ssl`,
  `sqlite3`, `ctypes`, `venv`, `dfprobe --help`); pure installation on both cells.

  Stage 1 per §10 in this case **not closed**.
- [ ] **Step 5: Commit** `test(df): stage-1 acceptance on macOS arm64 and Ubuntu`

### Task 14: Manifest umbrella, documentation, tail

**Files:**
- Modify: `CLAUDE.md` (line/string tables tools `df/`), `README.md` (section «Installation
  DarkFactory: stage 1»), `TODO.md`

- [ ] **Step 1: Inbox-issue in umbrella** — `gh issue create -R
  andrei-shtanakov/ai-orchestrators-workspace --label inbox`, `slug: df-manifest-profiles`,
  `from: devtools`. Body:
  - schema sections from Task 2;
  - requirement: at members profile full `sha` (40 hex), including `sha` at `spec-runner`;
  - pin `devtools` — on commit with package `df`;
  - lock-files members within supported constructs §3.5 (otherwise installation will refuse
    «notsupported lock»), and `[tool.uv]` members — within `UV_PROJECT_KEYS_0_11_23`,
    without `uv.toml` (§3.2; otherwise refusal before build);
  - `python` profile — `3.12.13`: sole version with measured list deleted
    components Tcl/Tk `TCLTK_REMOVED` (§3.4, decision owner 25.10); other version — refusal
    step `manifest` before any changes host, while list for it/her not measured;
  - **owner decision 22.10** (R37 closed, R40/F20): groups `core` for `devtools` —
    only `governance`. `conductor` (service group in `default-groups`
    `devtools/pyproject.toml`) — separate profile later, not in v1; build proceeds with
    `--no-default-groups`, therefore its dependency (`pyjwt[crypto]`, `jsonschema`) in `core`
    intentionally not fall into. Body issue calls/names decision, and not inover. Reference
    `devtools.governance-conductor` in `test_lockset.py` remains: it verifies bypass lock, not
    profile;
  - former blocker live installation `core` (R40/F17): `disp --help` (disputatio fc402fe)
    crashed `ModuleNotFoundError: anyio` (`anyio` was only in `[dependency-groups]`, build
    proceeds with `--no-default-groups`). Fixed disputatio#160 (master 920b63f: `anyio` in
    dependencies `[project]`; disputatio#159 closed; controller verified on 920b63f
    `uv sync --locked --no-editable --no-default-groups` and `disp --help` → code 0). Pin
    disputatio in profile `core` — 920b63f or later.

  in `TODO.md` — item `@id:df-installer-stage1-live`: «live installation profile `core` on
  macOS arm64 and Ubuntu x86_64; verification compatibility pins and lock-files (`uv sync
  --locked` each member on its SHA); closes acceptance stage 1 per §10»,
  `@blocked_by:todo://ai-orchestrators-workspace/df-manifest-profiles` (disputatio#159
  resolved disputatio#160, 920b63f; pin disputatio in `core` — 920b63f or later). There also — item
  with `@trigger` on rotation pinned version `uv`: re-verify measurement
  `UV_PROJECT_KEYS_<version>` (complement A1/A2 pre-flight verification Task 7a) and table
  record path root in `tests/df/fixtures/locks/SOURCES.md`, rename constant under
  new version, re-acquire references; on change `uv` or Python profile — anew measure
  `TCLTK_REMOVED_<version Python>` (spec §3.4) on both keys. Item live installation
  carries and retry inventory native artifacts `core` (Task 14-B, `CORE_PINS`,
  decision owner 26.10): inputs measurement — master members on 26.10, and not pins manifest;
  first manifest with pinsand `core` or any rotation pin — new run before live installation,
  rule (in) not is changed.
- [ ] **Step 2: Documentation** — line/string `df/` in table CLAUDE.md and section README:
  - which makes stage 1;
  - first installation: `sudo /usr/bin/python3 -I -B -S <checkout devtools>/df/bootstrap.py init
    --manifest-repo … --manifest-sha … --profile core --cli git=/usr/bin/git --cli
    tar=/usr/bin/tar --cli uv=/usr/local/libexec/darkfactory/bin/uv`. On
    macOS instead of `/usr/bin/python3` — any Python ≥ 3.12 per choice person. Root executes
    code from checkout person — trust to this checkout on conscience of the person;
  - further: `sudo darkfactory doctor`, `sudo darkfactory models set …`;
  - limitations v1 from Task 9 (spec §3.8, §3.3): refusal `damaged` under incomplete
    installation and manual recovery (steps from text refusal; `current` inmanual not
    return); removal locks reinstallation deletion `pending.toml` (R53, §3.8:
    not confirms completeness previous installation) and second manual removal (§3.8);
    root-owner in quarantine and its manual removal;
  - Python release without Tcl/Tk (decision owner 25.10, spec §3.4): `tkinter`, `turtle`,
    `idlelib` unavailable tool release;
  - why not `df`: name is busy standard command;
  - rules operator (decision owner 26.10): Python release not launch from root —
    before/formerly in total boundary trust (this code artifact builder), record byte-code —
    additional consequence, `-B` such launch permitted not does; working directory
    launch from roles outside tree builder ensures launcher, README describes
    rule; limitation macOS — via/through reason: selected directory developer or its
    chain paths not passes policy trust (name `Xcode.app` reason not is declared),
    variant with Command Line Tools — separately;
  - approved CLI: only path root (§3.10), method preparation `uv`;
  - acceptance — CI `df-stage1`; live installation waits manifest.
  Test `test_documented_bootstrap_argv_parses` (in `tests/df/test_cli.py`) takes argv from
  README, parses its pair-parser `init` and builds `InstallConfig` without execution installation;
  that also argv without `--cli tar=…` → `ConfigError` before first changes (S1-R5-N6).
- [ ] **Step 3: Full run** `uv run --frozen pytest -q`, `uv run --frozen --group
  governance pytest -q` (with `GOVERNANCE_REQUIRED=1`), ruff (both commands), pyrefly — green.
- [ ] **Step 4: Commit** `docs(df): stage-1 usage (darkfactory); umbrella manifest request`

---

## Outside this plan

- Roles `df-exec`/`df-review`/`df-publisher`, sudoers, `df-launch`, publisher, `df-run-start`,
  verification by name of roles and probes with current roles — **stage 2**. There also platform-specific
  prerequisites SQLite (§6.1, `fullfsync`) and minor r7 №2 (new `request_id` after rotation snapshot
  `perimeter-status`).
- minor r7 №1 (full composition candidate-PR — diff to base, test with foreign file in early
  commit) — plan stage 2, section publisher (§5.4).
- Pin models run and event rotation when `resume` (§3.6) — writes `df-run-start`, **stage 2**;
  stage 1 gives for it/him `resolve` and `config_hash`.
- `darkfactory update` (§7.4), `releases.toml` `revoked` in runtime — stages 2 and 4. Here only
  schema and verification `allowed` on activation and in input commands.
- Independent verification content packages against hashes wheel (§3.5) — outside v1, narrowed guarantee
  unprivileged runtime.
- Test disabling power (§3.3) — outside v1.
- `df-run-start` (stage 2) is executed from administrative environment before reset privileges (§5.8,
  rev 8 r2). Test stage 2: substituted launcher or interpreter release with UID-dependent
  sentinel before reset not is executed.
- Live installation real profile `core` — after inbox `df-manifest-profiles` (Task 14).
- Working directory launch from roles — outside tree builder, and ensures this launcher, and
  not operator (decision owner 26.10; spec §3.8 «Observer not full»): on macOS `sudo`
  opens own working directory with `euid = 0`. Requirement to `df-launch` **stage 2**; test
  stage 2: launch from roles with working directory caller inside tree builder proceeds from
  directory roles, and observer not sees opening source with `euid = 0`.
