# The `df` installer (the command `darkfactory`), stage 1 — configuration, installation, models: implementation plan (devtools)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development
> (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

> **Translator's note (not part of the original plan):** the code listings are kept as planned,
> including their Russian message literals; only the comments in them are translated. Message
> literals quoted in the prose follow the current English text of `df/`.

**Goal:** `sudo … df/bootstrap.py init` installs an immutable verified DarkFactory release from
a pinned profile of the umbrella manifest into `/opt/df`, together with an independent
administrative environment and the command `darkfactory`. `darkfactory doctor` confirms level 1
"environment"; `darkfactory models list/set` and `darkfactory doctor --probe-models` manage the
choice of models by role.

**Architecture:** a new package `df/` in devtools, stdlib only. As root it is executed only from
two sources: the bootstrap from the human's checkout or the administrative environment
`/opt/df/admin/<id>` on the administrative Python. Neither of them has ever been writable by
`df-build`. The build is calls of approved system CLIs as `df-build`. Intake:
the source is read by `tar` as `df-build`, root parses the stream with its own bounded reader
into a closed destination and verifies the final copy; root does not open objects of the source.
The builder's trees are cleaned by `df-build` itself. The installation is driven by the automaton
loop (phase → action → mandatory "after" phase) under the exclusive writer lock. Readers take a
snapshot by the generation counter without a lock. The transaction "`current` + `install.toml`"
goes through `pending.toml`. Platform differences are gathered in `df/platform.py`.

**Tech Stack:** Python ≥ 3.12, stdlib only (`tomllib`, `hashlib`, `fcntl`, `ctypes`,
`subprocess`, `urllib`); the system `git`, `tar`, `uv`, `otool`/`readelf`, `sandbox-exec`
(macOS), `unshare`/`setpriv` (Linux); pytest, ruff, pyrefly.

**Spec:** `docs/superpowers/specs/2026-10-13-df-installer-design.md` **rev 8** (the working
draft is `design-b.rev8.md`) and spec A **rev 17** (only the public name of the command). Stage 1 =
§2.5 row 1, §3 (including §3.9–§3.10), §8 (level 1), §10 row 1. The plan argues with the
spec, it does not replace it: the executor reads both.

## Decisions (16.10)

The technical opinion of Codex is `stage1-decisions-codex-2026-10-16.md`. The decisions of round r1 are
`stage1-r1-triage-decisions.md`. The owner's signature is put on the pair "rev 8 + plan" after
the review converges.

1. **Build at the final path** — spec §3.2–§3.3. The basis is the measurement of 16.10 on uv
   0.11.23: the environment stores absolute paths, and `--relocatable` concerns only scripts.
   After r1 (Р1) the safety of intake rests on root's final copy:
   - stopping the builder is reaping;
   - the copy is designed for a live writer;
   - the staging digest and the account lock are removed.

   It is implemented in Tasks 3, 5, 7, 9, 13.
2. **The profile in the umbrella manifest** (Tasks 2, 14). The section `[df.profiles.<name>]` refers to
   the `[cores]/[apps]/[tools]` records by key, so the pins are not duplicated. A full `sha` (40 hex)
   is mandatory only for the **members of the selected profile**. Right now none of them satisfies it:
   - the existing SHAs are abbreviated;
   - `spec-runner` has no SHA at all, only a tag;
   - the `devtools` pin is older than the package `df`.

   The tests and the CI acceptance run on fixture repos. The live installation of `core` is a separate
   open item: after the manifest is updated a real run is needed, one that also verifies
   the compatibility of the pins and the lock files.
3. **Model role → OS context** (Task 10) — one table `ROLE_CONTEXT` for the probes and the future
   launchers:
   - `interview`, `author` → `df-exec`;
   - `reviewer`, `executor-review`, `edge-check`, `judge` → `df-review`.

   No user — "not checked", without substituting root or the human's user.
4. **The probe and the freshness of authorization** (Task 11, §3.6, §2.4). `outcome` is the result of the call,
   `auth_tracking` is the observability of the **pinned** authorization source. A successful probe without
   an observable fingerprint is shown as "successful probe <time>; authorization freshness
   not established" and is not sufficient for level 2. The significant harness parameters are only those
   that the adapter passes; in v1 there are none. A harness of a version without confirmed isolation is
   not launched at all.
5. **The command `darkfactory`** (Р2, Task 8a, §3.9) — without the alias `df`. Root executes only
   administrative code and a Python that `df-build` has never had write access to.
6. **The crash model "process + OS"** (Р3, Tasks 1, 3, 7, 9). A power cut is not tested,
   and the evidence says so explicitly.
7. **The package check** (Р4, Task 7a, §3.5) — "the metadata of the installed packages is consistent with
   the expected set of the lock". This is not a proof of the provenance of the bytes. Independent wheel
   hashes are not checked, and this is a narrowing of the guarantee only for the unprivileged runtime.
8. **Round stage1-r2** (`stage1-r2-codex.md`, the answer is `stage1-r2-response.md`):
   - the source is read by `df-build`, root accepts the stream (Tasks 3, 5, 7);
   - one normative automaton with a monotonic mark (Tasks 7, 9);
   - the account by intent (Task 5); the snapshot under the lock (Tasks 4, 8a, 9);
   - the identity of the package source (Tasks 7, 7a);
   - admission of the probe by the SHA-256 of the executable file and the managed context (Task 11).
9. **Round stage1-r3** (`stage1-r3-codex.md`, the answer is `stage1-r3-response.md`). The classes of intake
   and of the automaton are in their third round in a row, therefore the mechanisms were replaced and verified locally
   (`r3-local-check/`, the description is in the answer):
   - its own bounded stream reader instead of `tarfile` (Task 3);
   - the `df-build` cleaner walks one root itself; the quarantine retry (Task 5);
   - the automaton loop `drive` instead of `step_done` by rank; settling of facts (Task 7, 9);
   - "conformance to the intent" separately from the "readiness" of the account (Task 5);
   - the generation counter and the full snapshot with an explicit mode (Tasks 4, 8a, 9);
   - the canonical form of the source by kinds (Tasks 7, 7a); the managed exclusion is argv/env
     elements (Task 11).
10. **Round stage1-r4** (`stage1-r4-codex.md`, the answer is `stage1-r4-response.md`). The r3 model
    verified a rewritten table, therefore the way of verification was changed (`r4-local-check/`):
    - the automaton table is the data of `df/install_table.py`; the spec is their rendering, a test checks it;
      the model and the disjointness read the same data (Task 7);
    - the primitives hold their own preconditions; a repeated verification does not lower the mark; `settle`
      settles `admin/` and `accept/` (Tasks 3, 7, 9);
    - the stream is read through to EOF; the producer is the whole chain (`Producer`, Tasks 3, 5);
    - the cleaner opens the root with a separate command (Task 5);
    - a typed read result all the way to `doctor` (Tasks 4, 8a, 9, 12);
    - the probe is the only call of the harness, without `--version` (Task 11).
11. **Round stage1-r5** (`stage1-r5-codex.md`, the answer is `stage1-r5-response.md`). The third form
    of the class "settling of facts", therefore the settling set is derived from the data
    (`r5-local-check/`):
    - `FACT_SOURCES` in `df/install_table.py`, `settle` is their union; the crash points inside
      `write_atomic` and `remove_durably` (Tasks 1, 7, 9);
    - the home directory of `df-build` is under a reserved temporary name, `rename` without
      replacement (Task 5);
    - the parts of the snapshot are values: `admin_ready` by the registry record, `parse_models` by the text
      (Tasks 8a, 10, 12);
    - observation of root accesses at the OS level, without an observer — "not confirmed" (Task 13);
      the emptiness of the builder's tree is determined by `df-build` (Task 7);
    - strict parsing of the PAX record; the mandatory CLIs `git`, `uv`, `tar`; the fixture
      `LocalProducer` (Tasks 1, 3, 14).
12. **Round stage1-r6** (`stage1-r6-codex.md`, the answer is `stage1-r6-response.md`). The model
    settled where the plan did not, therefore settling became a premise of every
    retry decision, and the model is checked against the plan (`r6-local-check/`):
    - `settle_on_acquire` right after `flock`, before the snapshot, `recover_pending` and
      `create_build_user`; the sources of the account are the data `ACCOUNT_SOURCES` (Tasks 7, 8a, 9);
    - the user and group record is the attributes `ACCOUNT_ATTRS`, a retry adds the
      missing ones, a conflict is a refusal (Tasks 5, 13);
    - PAX: the set of the keys met and the flag of a preceding `x` are separate from
      the values (Task 3).
13. **Round stage1-r7** (`stage1-r7-codex.md`, the answer is `stage1-r7-response.md`). The second form
    of "the model is stronger than the plan" — the syncs inside the primitives, therefore the protocols of the primitives
    became data (`r7-local-check/`):
    - `PROTOCOLS` in `df/install_table.py`: the contract of every primitive refers to its own
      protocol, `test_primitive_protocols_match_table` checks the `fsutil` events;
      `remove_own_tree` settles the parent, `prepare_dir` — the new directory,
      `receive_tree` — the `sync_tree` of the copy (Tasks 1, 3, 5, 7, 8a, 9);
    - `tar_bytes` is a literal generator without implicit parents; the receiver examples are reduced
      to the normative rules (Task 3);
    - `init` with a `pending.toml` — only without an `install.toml` (Task 9).
14. **Round stage1-r8** (`stage1-r8-codex.md`, the answer is `stage1-r8-response.md`). The third form
    of "the model is stronger than the plan" — in the composition, therefore the routes of the actions and of the rollback became data
    (`r8-local-check/`):
    - `ROUTES` and `REQUIRES` in `df/install_table.py`; the actions are executors of routes
      through the shared `run_route`, the conditions are an `lstat` through the parent's descriptor;
      `test_routes_match_table` checks the real sequence of calls (Tasks 3, 7, 9);
    - `prepare_dir` transfers the directory with `fchown` through a descriptor taken before the transfer; after
      it — only `fsync` and `close` (Tasks 7, 13).
15. **Round stage1-r9** (`stage1-r9-codex.md`, the answer is `stage1-r9-response.md`). The fourth
    form — inside a route leaf: `transfer_check` itself cleaned `build_home`, `install_admin`
    itself installed Python, removed the tree and wrote the mark. The mechanism (`r9-local-check/`):
    - every leaf has a protocol or a kind (`CALLS`: check / process / launch as
      `df-build`) with the full set of effects; a leaf does not call other leaves; the wrappers
      of one protocol are `WRAPS`; success on an absent object is only `ABSENT_OK`
      (Tasks 5, 7, 8, 8a, 9);
    - `cleanup_build_home` and `install_admin_python` are leaves of the routes `verify` and `admin`
      with their own protocols; `receive_tree` removes nothing on a refusal; the command link is
      a condition of the route `launcher`, not a branch inside a primitive (Tasks 3, 5, 8, 8a, 9);
    - `test_routes_match_table` checks the expanded events (the file system, the launches as
      `df-build`), not whole substituted functions (Task 7).
16. **Round stage1-r10** (`stage1-r10-codex.md`, the answer is `stage1-r10-response.md`). The r9 check
    compared sets of names and lost the order, the targets and the multiplicity: `receive_tree` and
    `accept_copy` both synced `releases/`, the termination of the producer covertly
    called `reap_user_processes`, the second removal of `cleanup` was lost in the Task 9 table.
    The mechanism (`r10-local-check/`):
    - every leaf, wrapper and helper function they call has a line
      "Effects:" in its contract; its transitive expansion equals `leaf_effects(leaf)` from
      the data — the order, the multiplicity, the targets; every sync has one owner (Tasks 3, 5,
      6, 7, 8, 8a, 9);
    - the termination of the producer is a declared step of the protocol `accept_copy`; both of its
      syncs belong to `receive_tree` (Tasks 3, 5, 7);
    - the Task 9 table is a rendering of `render_route_calls()`: the full expansion of the routes with
      the conditions and the objects (Task 9);
    - `A` and `intact` go through one predicate `admin_ready`, which includes the profile's Python;
      `settle_paths` maps every `DIRS` name, including `admin_python` (Tasks 7, 8a);
    - the fixtures substitute only the lower operations (launches, `fchown`), the leaves are real;
      the expectations after the change of contracts are checked (the partial copy, the `launcher` twin)
      (Tasks 3, 7, 9, 13).

17. **Round stage1-r11** (`stage1-r11-codex.md`, the answer is `stage1-r11-response.md`). One
    sequence of effects did not describe the outcomes of `cleanup_tree`: the link branch
    returned without a sync, the quarantine synced two directories, and the check
    excluded this with a phrase; the consumers of the changed contracts (the selection of syncs, the shared
    protocol test, the partial-copy rule in the spec) lagged behind. The mechanism
    (`r11-local-check/`):
    - a primitive with different outcomes has protocol variants, each with its own line
      "Effects (`variant`):" and its own event test; a sync cannot be excluded in prose
      (Tasks 5, 7);
    - the step operations are `OPS`, the syncs are selected only by `SYNC_OPS`/`sync_steps()` —
      in the model, the twins and the plan's tests (Tasks 7, 9);
    - the version of the administrative Python is stored next to `admin_digest` — in the mark and in
      the registry record — and is passed into `admin_ready` from the same source (Tasks 1, 7, 8a,
      9, 12);
    - the final oracle of the model does not depend on the fact switches;
    - the removal of a partial copy in any sentence of the plan and the spec names the moment
      (the next route) — a check by the concept, not by the phrase (spec, Task 3).

18. **Round stage1-r12** (`stage1-r12-codex.md`, the answer is `stage1-r12-response.md`). A retry of
    `seal` skipped the creation of the container without a separate variant; the `failed` variant of the cleanup
    promised "no changes" after the cleaner had worked; the equality of variants was derived from the shape
    of the steps, which loses the order of a change relative to the settlings; the depth of the Python twin
    was named but not executed. The mechanism (`r12-local-check/`):
    - a variant is selected by the condition `VARIANT_WHEN`; a step is not skipped by a condition; the model
      executes every variant except `NOT_MODELED` with a reason, and verifies this (Tasks 5,
      7, 9);
    - the observation boundary of the cleaner is root's changes and settlings and the launches as `df-build`
      (`run_as(df-build)+` is the step `builder`) (Tasks 5, 7);
    - the model verifies the postcondition of every protocol call and the loss of a tree from the parent and
      the quarantine; the form found this way — `settle` settles the quarantine first (Task 7);
    - the depth of the Python twin is executed and checked against the text of the spec.

19. **Round stage1-r13** (`stage1-r13-codex.md`, the answer is `stage1-r13-response.md`). The quarantine
    condition did not name `ENOTEMPTY` from `rmdir` after a successful cleaner; the oracle of the loss of
    the quarantine looked at a field, not at the tree; the plan lost the parent in the keys of the sync
    twins. The mechanism (`r13-local-check/`):
    - the outcome "the cleanup failed" is one definition for `quarantine` and `failed`; the contract
      repeats the condition from the data verbatim, the test takes the expected variant from the selection function
      `cleanup_tree_variant` over all inputs `CLEANUP_TREE_CASES` (Task 5);
    - the loss of a tree in the model is by its identity (Task 9 `test_crash_matrix`);
    - the cases of the sync twins and the needed ones among them are data (`sync_twin_cases`,
      `SYNC_NEEDED`), shared by the model and the plan (Tasks 7, 9).

20. **Round stage1-r14** (`stage1-r14-codex.md`, the answer is `stage1-r14-response.md`). Both
    findings are in the verification mechanisms: the model reused the number of a destroyed
    tree together with the flag "was settled"; the check of the selection test protected
    the decorator, not the computation of the expectation. The mechanism (`r14-local-check/`):
    - a tree number is one life (`new_tree`: a number that exists in none of the possible
      states; the history of unreturnable numbers is discarded) (Task 9 `test_crash_matrix`);
    - `test_cleanup_tree_variant_events` computes `expected_variant =
      cleanup_tree_variant(*case)` and compares the events with it in the test code; the check
      parses this code (`ast`), not a comment (Task 5).

21. **Round stage1-r15** (`stage1-r15-codex.md`, the answer is `stage1-r15-response.md`). The check of
    the selection test took separate fragments of code for a verified link: a substitution of the expectation
    after a correct computation and a constant in the comparison of the outcome passed. The mechanism
    (`r15-local-check/`): the test is checked as a whole against the only admissible structure
    (`check_plan.SELECTION_TEST`: the decorator, the parameters, every statement to the end of the body,
    both comparisons); the test code in Task 5 does not change.

22. **Round stage1-r16** (`stage1-r16-codex.md`, the answer is `stage1-r16-response.md`). The selection
    test was extracted from the text by features of the lines: a comment without indentation cut off the reading
    of the body, and a second definition with the same name remained unchecked. The mechanism
    (`r16-local-check/`): the Python block where the test is named is parsed by the parser as a whole;
    there is exactly one definition of `test_cleanup_tree_variant_events` in the plan; the mutations of the selection test
    must be rejected by this check itself. The test code in Task 5 does not change.

23. **Round stage1-r17** (`stage1-r17-codex.md`, the answer is `stage1-r17-response.md`). Equality of
    the definition to the reference did not pin the acting test: the name could be bound to another
    function below, and the definition could be wrapped in a closure with a substituted selection function.
    The mechanism (`r17-local-check/`): the test is moved into a separate block `python selection-test` and
    is checked as a module as a whole (one top-level definition, nothing around it); every
    Python block of the plan must parse (the stub `test_emit_rejects_float` in Task 1
    is rewritten into two lines); no other block names the test, binds the names
    it reads, or calls `globals`/`setattr`/`exec` and the like. The test code did not change.

24. **Round stage1-r18** (`stage1-r18-codex.md`, the answer is `stage1-r18-response.md`). The ban on
    binding was a list of node kinds (`case {**name}` and `except … as name` were missed) and
    did not see a write through an attribute (`pytest.mark.parametrize = …`). The mechanism
    (`r18-local-check/`): the bindings come from the compiler's symbol table (`symtable`); outside
    the block `selection-test` the names of the test are used only by the contract: the data
    (`CLEANUP_OUTCOME`, `CLEANUP_TREE_CASES`) — in no way, the functions — only by a call `f(...)`,
    `pytest` — only by a call `pytest.a.b(...)`. The test code did not change.

25. **Recommendation for the implementation (21.10)** — `stage1-implementation-decision.md`. Codex
    recommends accepting the pair without r19 with an honest status: r18 is not converged, two minors
    were closed by the author locally without an independent recheck. **The owner confirmed three
    decisions on 21.10:** accept the pair without r19; the execution is subagent-driven, Task 1 first with their
    personal merge; the root acceptance in disposable environments, preferably CI. The paper cycle is finished; the limits of the verification
    pass into the review of the implementation and the acceptance. This is not the completion of stage 1. The order of execution,
    the PR route of Task 0 and the order of the root acceptance (Task 13) are below. The CI matrix: `macos-14`
    is retired by GitHub on 2 November 2026 → `macos-15` with an explicit check of the architecture.

## Global Constraints

- Platforms: macOS arm64 and Ubuntu LTS x86_64; others — the refusal `unsupported platform` (§1).
- The public command is `darkfactory`; `df` is not put into `PATH` (§3.9). The internal names
  (`df/`, `/opt/df`, `df/<name>/v1`) do not change.
- The layout (§2.2):
  - `/opt/df/{releases/<id>,current,staging,admin/<id>,admin-python,bin}`;
  - `/etc/df/`;
  - `/var/lib/df/{install,doctor}/`.

  All paths are given by `df.paths.Layout`, the tests substitute the root.
- **Root executes nothing that `df-build` has had write access to** (§3.9): neither the code and
  the interpreter of the release, nor the staging files. The release code is executed only as `df-build` without
  the network.
- **Root does not open a single object of the source** (§3.3). The builder's tree is read by
  `tar` as `df-build`, root accepts the stream through `receive_tree` (Task 3) — its own
  bounded reader, without `tarfile`. The builder's trees are removed by `cleanup_tree`: the walk is done as
  `df-build`, root performs only `fstatat`/`unlinkat`/`renameat` relative to the pinned
  parent (Task 5). Root removes only its own closed trees (`remove_own_tree`).
- The target of a link is checked **component by component** relative to the logical root of the release: without
  `startswith`, without a host `realpath` (§3.3 item 4).
- One normative automaton (§3.3): the loop `drive` (Task 7) — settle the facts → `classify` →
  the action of the row → the phase must fall into the `post` of the row. The rules are the data of
  `df/install_table.py`; the spec's table is their rendering (a test checks it). An action verifies its own precondition;
  there is no comparison of phase ranks. A retry does not remove a registered release. The journal is only
  an audit: neither the automaton nor `doctor` reads it.
- The writers (`init`, `install`, `models set`) take the `writer_lock` exclusively **before** reading
  the shared state, right after the acquisition they perform `settle_on_acquire` (Task 7; rev 8 r6 —
  retry decisions outside `drive` use only settled facts) and hold the lock to
  the end; they change the shared state only between
  `generation_begin`/`generation_end` (Task 4). Readers, with root and without, do not open
  the lock: `read_consistent` by the generation counter gives `Stable` or `Transitional`.
  A command works only with one full `Snapshot` and an explicit mode (Tasks 8a, 9), and
  a transitional state reaches `doctor` (Task 12). `install.toml` is changed only by the action
  `commit-config`, and `pending.toml` is removed last.
- A durable write goes through `df.fsutil` (`sync_file`, `sync_dir`, `write_atomic`); a sync
  error is a refusal (§3.3, "Durable write order").
- Trusted paths (§3.10) are checked by `trusted_path_problems` (Task 5); the impossibility of
  establishing a fact (ACL, `sudo -l`) is a refusal, not a "no".
- The pins are **strictly a SHA** (40 hex) from the manifest; a tag, a branch, an abbreviated SHA, an record without `sha` —
  a refusal of the installation with the name of the record (§3.1).
- The release identifier is `<manifest_sha[:12]>-<platform>-<n>`, `platform ∈ {macos-arm64,
  linux-x86_64}`. The number of a record from `releases.toml` is not reused (§3.5, §3.8).
- The digest is the canonical walk of §3.5; `release.json` is not part of the digest.
- The build: `uv python install` with `UV_PYTHON_INSTALL_DIR=<release>/python`;
  `uv sync --locked --no-editable --no-default-groups --group …` (the groups explicitly, from the profile)
  (§3.2). No `uv sync`, package installation or self-update at runtime (§3.5).
- Every file `/etc/df/*.toml` and service file `/var/lib/df/install/*.toml` carries `schema =
  "df/<name>/v1"`; an unknown schema or key is a refusal (§3.7).
- The choice of models is only `/etc/df/models.toml`; the env and the flags of a launcher do not
  override it (§3.6).
- A network unavailable during a model probe is "access not confirmed", never "the model is forbidden"
  (§3.6).
- The statuses of the doctor checks: `ok` / `broken` / `not checked` / `data unavailable` (§8);
  an unavailable fact does not give `ok`.
- `df` does not create GitHub accounts and does not enter passwords; an external action stops `init`
  with an instruction (§3.3).
- `df/` and `tests/df/` are under authority-root (Task 1): they are executed as root, all PRs of the plan are merged by
  a human.
- The code does not read `_cowork_output/` (the workspace rule).
- Lines ≤ 88; type hints; docstrings of public functions. After every task:
  - `uv run --frozen --group selfcheck ruff check .`
  - `uv run --frozen --group selfcheck ruff format --check .`
  - `uv run --frozen --group selfcheck pyrefly check`

## Review Focus

1. **An interrupted build left `/opt/df/releases/<id>`.** An empty prepared directory is
   the phase `prepared` (the build goes on in it), a non-empty one without a valid mark "built" is
   `building` (cleanup and the build anew). A mark from a previous OS boot is invalid.
   `current` never points to a release outside `releases.toml` (tests in Tasks 7 and 9).
2. **The manifest in its present form** (12-character SHAs, `spec-runner` with a tag only). The refusal
   names every unsuitable record, not the first one (test in Task 2).
3. **A stale `uv.lock` at the pinned SHA** (pyproject changed, the lock not). `uv sync --locked`
   fails; the step `build` fails with the name of the repo and the tail of stderr; a retry fails the same way, not
   with a "finishing build" (test in Task 6).
4. **Ambiguous file names in the artifact** — a newline or NUL-like bytes, non-UTF-8,
   a path coinciding with another after normalization. The digest must not glue two different trees
   into one: such names are a refusal, the separators are `\0` (test in Task 3).
5. **`/var` → `/private/var` on macOS and non-canonical roots.** The logical root of the release
   must be canonical (without `.`, `..`, double `/`, without links in the `Layout` root).
   A non-canonical root is a refusal at the start, not a false "escape from the tree" halfway (tests in
   Tasks 1 and 3).

---

## Order of execution

- 17 tasks: Task 0 (documents) and 16 code tasks — Tasks 1–14 with 7a and 8a.
- Subagent-driven by dependencies: every task has a separate executor and an independent
  review; the coordinator is responsible for the interfaces between tasks (the "Interfaces" blocks) and
  the integration. Related tasks — sequentially, in parallel — only independent ones.
- **Task 1 first and with a human merge:** it puts `df/` and `tests/df/` under
  authority-root. The other code tasks start after its merge; their PRs are merged by a human.

### Task 0: Amendment of specs B rev 8 and A rev 17, the plan item

**Files:**
- Modify: `docs/superpowers/specs/2026-10-13-df-installer-design.md` — a byte-for-byte move of the converged
  draft `design-b.rev8.md`.
- Modify: `docs/superpowers/specs/2026-10-12-approval-act-review-design.md` — a byte-for-byte move of
  `design-a.rev17.md` (only the name of the command).
- Modify: `TODO.md` — the item `@id:df-installer-stage1`

- [ ] **Step 1: Edit the specs.** The check: the `diff` of the drafts and the canon is empty.
- [ ] **Step 2: The TODO.md item**

```markdown
- [ ] Установщик df (команда darkfactory), этап 1 (конфигурация, установка, модели): план `docs/superpowers/plans/2026-10-16-df-installer-stage1.md` @owner:github:andrei-shtanakov @id:df-installer-stage1 @epic:eco.dark-factory
```

- [ ] **Step 3: Commit** `docs(df): spec B rev 8 (acceptance, admin env, darkfactory), spec A rev 17; stage-1 plan item`
- [ ] **Step 4: PR.** One draft PR of the pair. An agent merge is admissible if the actual diff does not
  touch authority-root and the required checks are green. A prose PR receives
  a scope attestation from ai-prosto without a model call (`devtools/CLAUDE.md`, "Prose is not handed to the model
  reviewer"); a paid review is not promised.

### Task 1: Package skeleton, layout, schemas, durable writes

**Files:**
- Create: `df/__init__.py`, `df/paths.py`, `df/config.py`, `df/toml_emit.py`, `df/fsutil.py`
- Modify: `contracts/authority-root/v1/paths.env` (add `df/ tests/df/`)
- Test: `tests/df/__init__.py`, `tests/df/test_config.py`, `tests/df/test_toml_emit.py`,
  `tests/df/test_fsutil.py`

**Interfaces:**
- Produces:
  - `Layout(root: Path)` (frozen dataclass). The properties:
    - `opt`, `releases`, `staging`, `current`, `admin`, `admin_python`, `bin_dir`, `launcher`
      (`opt/bin/darkfactory`), `entry` (`opt/bin/darkfactory-entry.py`);
    - `etc`, `var`, `install_dir`, `journal`, `lock`, `generation` (`install_dir/generation`),
      `pending` (`install_dir/pending.toml`),
      `accounts` (`install_dir/accounts.toml`), `marks_dir` (`install_dir/accept`),
      `verify_dir`, `doctor_dir`, `probes_dir`, `probe_cwd`, `build_home`;
      `local_bin` (`usr/local/bin` under the root; added in Task 7, R33.F23);
    - `release_dir(id) -> Path`, `admin_dir(id) -> Path`, `staging_dir(id) -> Path`
      (`staging/<id>`), `staging_tree(id) -> Path` (`staging/<id>/tree`), `quarantine`
      (`staging/.quarantine`); `mark_file(id) -> Path` (`marks_dir/<id>.toml`, Task 7).

    `default_layout()` = `Layout(Path("/"))`. The constructor refuses (`ConfigError`) if
    `root != Path(os.path.realpath(root))`.
  - `class ConfigError(Exception)`.
  - `InstallConfig(manifest_repo: str, manifest_sha: str, profile: str,
    approved_cli: Mapping[str, Path])`; `REQUIRED_CLI = frozenset({"git", "uv", "tar"})`
    (§3.7, rev 8 r5): the constructor and the parsing refuse with `ConfigError` naming the missing
    keys, therefore `approved_cli["tar"]` in Task 7 is always defined; `load_install(path:
    Path) -> InstallConfig`; `parse_install(text: str) -> InstallConfig` — the same from the text of
    a snapshot;
    `dump_install(cfg: InstallConfig) -> str`; `config_digest(cfg) -> str` (SHA-256
    `dump_install`).
  - `ReleaseEntry(id: str, digest: str, admin_digest: str, admin_python: str, status:
    Literal["allowed", "revoked"], reason: str | None)` — `admin_python` is the exact version
    `X.Y.Z` of the administrative Python of the release (rev 8, r11); without the key — `ConfigError`; `ReleasesConfig(releases: tuple[ReleaseEntry, ...])`;
    `load_releases(path) -> ReleasesConfig`; `dump_releases(cfg) -> str`.
  - `KNOWN_SCHEMAS: Mapping[str, str]` — a file name in `/etc/df` → the schema, for the six files of §3.7
    plus `releases.toml`; `STAGE_OF: Mapping[str, int]` (`trust`, `products`, `publisher` →
    2/3).
  - `STATE_SCHEMAS: Mapping[str, str]` — the service files of `/var/lib/df/install`:
    `pending.toml` → `df/pending/v1`, `accounts.toml` → `df/accounts/v1`, `accept/<id>.toml`
    → `df/accept/v1`. Their parsing is equally strict: an unknown schema or key — `ConfigError`.
  - `Pending(run_id: str, release_id: str, install_text: str, install_digest: str,
    previous_current: str | None)`; `load_pending(path) -> Pending | None`;
    `dump_pending(p) -> str`.
  - `Account(name: str, uid: int, gid: int, state: Literal["creating", "ready"],
    created_at: str)`; `load_accounts(path) ->
    dict[str, Account]`; `dump_accounts(...) -> str`.
  - `read_optional(path: Path) -> str | None` — the shared protected reader of the service
    files (a regular file, without links; absent — `None`); made public in Task 7 for `load_mark`.
  - In `fsutil`:
    - `sync_file(fd: int) -> None`: macOS — `fcntl(fd, F_FULLFSYNC)`, Linux — `os.fsync`.
      An error is raised;
    - `sync_dir(fd_or_path: int | Path) -> SyncNote`: `os.fsync` of the directory descriptor. On
      macOS `F_FULLFSYNC` is then tried; `EINVAL`/`ENOTSUP` give
      `SyncNote.FULLFSYNC_UNSUPPORTED` (goes into the evidence), another error is raised.
      As built (Task 7, R33.F10, decision (a)): every such refusal is also accumulated in
      a per-process set — `sync_notes() -> frozenset[int]` (the `st_dev` of the directories),
      `reset_sync_notes()`; the primitives do not pass `SyncNote` upwards, the set is written into the journal by
      `drive` (`sync-note`), Task 13 moves it into the evidence;
    - `write_atomic(path: Path, text: str, mode: int = 0o644) -> None` — the protocol
      `write_atomic` (Task 7, rev 8 r7): a temporary file in the same directory (`O_EXCL`),
      `sync_file`, `rename`, `fault_point("renamed", path)`, `sync_dir`. Effects: `rename` →
      `sync_dir(parent)`;
    - `remove_durably(path: Path) -> None` — the protocol `remove_durably`: `unlink`,
      `fault_point("unlinked", path)`, then `sync_dir` of the parent. Effects: `unlink` →
      `sync_dir(parent)`;
    - `fault_point(kind: Literal["renamed", "unlinked", "created", "chown", "chmod"], path:
      Path) ->
      None` — an empty function of the module; the window "visible, not settled" (§3.3 "Synchronization").
      It is called by all changes of the shared state between the change itself and the sync of
      the parent — every "change" step of the table `PROTOCOLS` (Task 7). The crash tests (Task 9) and
      `test_primitive_protocols_match_table` substitute it;
    - `sync_tree(root: Path) -> None` — `sync_file` of every file and `sync_dir` of every
      directory of root's tree bottom-up; links are not dereferenced;
    - `boot_id() -> str`: Linux — `/proc/sys/kernel/random/boot_id`, macOS — `sysctl -n
      kern.bootsessionuuid`. An empty value is an error;
    - `owner_uid(st: os.stat_result) -> int` — the owner of an object for every check
      "root or not" (`receive`, `platform`, `journal`, `accept`): the only seam
      that the tests substitute (`fake_layout`); added in Task 7 (R33.F1).
  - `dumps(data: Mapping[str, object]) -> str` in `toml_emit` — str/int/bool/list[str]/nested
    tables/an array of tables; other types — `TypeError`.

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
def test_install_strict(tmp_path, patch): ...  # → ConfigError, the message names the key

@pytest.mark.parametrize("missing", ["git", "uv", "tar"])
def test_install_requires_git_uv_tar(missing): ...  # without the key → ConfigError with its name
def test_releases_status_closed_set(tmp_path): ...  # status="maybe" → ConfigError
def test_pending_and_accounts_strict(tmp_path): ...  # an extra key, a foreign schema → ConfigError

def test_layout_rejects_noncanonical(tmp_path):
    link = tmp_path / "l"; link.symlink_to(tmp_path)
    with pytest.raises(ConfigError): Layout(link)

def test_write_atomic_syncs_file_then_dir(monkeypatch, tmp_path): ...  # order of calls: sync_file → rename → fault_point → sync_dir
def test_fault_point_sees_visible_unsynced_file(monkeypatch, tmp_path): ...
    # fault_point("renamed") raises an exception: the new file is already visible, sync_dir is not called
def test_sync_error_propagates(monkeypatch, tmp_path): ...             # os.fsync → OSError(EIO) → is raised
def test_dir_fullfsync_unsupported_is_reported(monkeypatch, tmp_path): ...  # the macOS branch only
def test_boot_id_nonempty(): assert boot_id()
def test_emit_roundtrip(): assert tomllib.loads(dumps(D)) == D   # D with all types
def test_emit_rejects_float():
    with pytest.raises(TypeError): dumps({"x": 1.5})
```

- [ ] **Step 2: Run** `uv run --frozen pytest tests/df -q` → FAIL (`ModuleNotFoundError: df`)
- [ ] **Step 3: Implement** the modules by Interfaces. `approved_cli` in TOML is the table
  `[approved_cli]`, the values are absolute paths.
- [ ] **Step 4: Run** → PASS; ruff, pyrefly.
- [ ] **Step 5: Commit** `feat(df): package skeleton, layout, schemas, durable writes`

### Task 2: The manifest profile and the pins

**Files:**
- Create: `df/manifest.py`
- Test: `tests/df/test_manifest.py`, `tests/df/fixtures/manifest-profiles.toml`,
  `tests/df/fixtures/manifest-current.toml` (a copy of the live umbrella manifest as of 16.10 — for
  the refusal test)

**Interfaces:**
- Produces:
  - `RepoPin(name: str, url: str, sha: str, groups: tuple[str, ...])` — `url` is always
    `https://github.com/<owner>/<repo>.git`.
  - `Profile(name: str, python: str, repos: tuple[RepoPin, ...])` — `python` is an exact `X.Y.Z`.
  - `class ManifestError(Exception)` with the field `problems: tuple[str, ...]`.
  - `manifest_url(repo: str, sha: str) -> str` =
    `https://raw.githubusercontent.com/<repo>/<sha>/workspace-manifest.toml`.
  - `fetch_manifest(repo: str, sha: str, *, opener: Callable[[str], bytes] = _https_get)
    -> bytes` — a timeout of 30 s, a limit of 1 MiB.
  - `parse_profile(data: bytes, profile: str) -> Profile`.

The schema of the section (a proposal to the umbrella, decision No. 2):

```toml
[df.profiles.core]
python  = "3.12.13"
members = ["devtools", "discovery", "discovery-toolkit", "disputatio", "steward", "spec-runner"]
[df.profiles.core.groups]          # uv groups by member; no record — without groups
devtools = ["governance"]
[df.profiles.impresario]
extends = "core"
members = ["impresario"]
```

`members` are the keys of the `[cores]`, `[apps]` or `[tools]` records. The refusal policy
(`ManifestError`):
- a key found in two sections;
- a member is absent from the manifest;
- a duplicate of a member — in its own list or between the base and the heir;
- a key in `groups` that is not a member of the profile (taking the base into account);
- `extends` deeper than one level or cyclic.

The inheritance rules:
- the heir receives the `python` and the `groups` of the base;
- the heir's `python` may be absent or coincide with the base one, anything else is a refusal;
- the heir's `groups` are given only for its own members.

`repo_url` is of the form `git@github.com:o/r.git` or `https://github.com/o/r(.git)`; another host is
a refusal.

- [ ] **Step 1: Failing tests**

```python
def test_core_profile_resolves():
    p = parse_profile(FIX.read_bytes(), "core")
    assert [r.name for r in p.repos] == ["devtools", "discovery", "discovery-toolkit",
                                         "disputatio", "steward", "spec-runner"]
    assert p.repos[0].url == "https://github.com/andrei-shtanakov/devtools.git"
    assert p.repos[0].groups == ("governance",) and p.python == "3.12.13"

def test_impresario_extends_core(): ...   # 7 repos, impresario last; python and groups of the base
def test_non_member_entry_without_sha_ignored(): ...   # an record outside the profile with a tag — not a refusal

def test_current_manifest_names_every_bad_entry():
    with pytest.raises(ManifestError) as e:
        parse_profile(CURRENT.read_bytes(), "core")   # after the profile section is appended
    msgs = "\n".join(e.value.problems)
    for name in ("devtools", "discovery", "discovery-toolkit", "disputatio",
                 "steward", "spec-runner"):
        assert name in msgs                           # Review Focus 2: all of them, not the first

@pytest.mark.parametrize("case", ["tag-only", "short-sha", "branch-in-sha", "no-profile",
                                  "unknown-member", "dup-key", "extends-cycle",
                                  "extends-two-levels", "dup-member-base-child",
                                  "groups-for-non-member", "child-python-differs",
                                  "gitlab-host", "python-minor-only"])
def test_profile_refusals(case): ...      # → ManifestError

def test_fetch_uses_raw_sha_url_and_caps_size(): ...  # opener stub: the URL, >1 MiB → refusal
```

- [ ] **Step 2: Run** `uv run --frozen pytest tests/df/test_manifest.py -q` → FAIL
- [ ] **Step 3: Implement**; the problems are accumulated in a list, the refusal is one exception.
- [ ] **Step 4: Run** → PASS
- [ ] **Step 5: Commit** `feat(df): manifest profile parsing with strict SHA pins`

### Task 3: Canonical digest, ACL and intake of a tree by a stream


**Files:**
- Create: `df/digest.py`, `df/acl.py`, `df/receive.py`
- Test: `tests/df/test_digest.py`, `tests/df/test_acl.py`, `tests/df/test_receive.py`

**Interfaces:**
- Consumes: `sync_file`, `sync_dir` (Task 1).
- Produces:
  - `class TreeError(Exception)`.
  - `tree_digest(root: Path, *, exclude: frozenset[str] = frozenset({"release.json"}))
    -> str` — `"sha256:<hex>"`. It is applied only to root's trees that are inaccessible to the builder
    (the final copy, the administrative code, a trusted checkout). Read errors (as
    built in Task 7): `TreeError` — only `ENOENT`/`ENOTDIR` (the tree changed during
    the walk); another `OSError` is raised as is — `read_facts` turns it into
    `StepFailed("facts")`, not into a cleanup. Effects: none.
  - `open_regular(path: Path) -> int` — the shared opener of a file of an untrusted tree
    (`O_NOFOLLOW|O_NONBLOCK`, `fstat` — a regular file, otherwise `TreeError`); the same one is
    used by the readers of `df/inputs.py` (Task 7).
  - `check_name(name: bytes) -> str` — the shared validator of names for the digest and the intake.
  - In `acl.py`:
    - `acl_present_fd(fd: int) -> bool`, `acl_present_path(path: Path) -> bool`. macOS:
      `acl_get_fd_np` / `acl_get_link_np` through `ctypes` (libSystem), `ACL_TYPE_EXTENDED`;
      `ENOENT` from the function means "there is no ACL". Linux: `os.listxattr(..., follow_symlinks=
      False)` contains `system.posix_acl_access` or `system.posix_acl_default`. Any
      other error is an `OSError` outwards. The caller treats it as a refusal (§3.10).
  - `CopyLimits(max_bytes: int = 8 << 30, max_stream_bytes: int = 9 << 30, max_objects: int
    = 500_000, max_depth: int = 64, max_path: int = 4096, max_pax: int = 64 << 10,
    max_seconds: float = 1800.0, reap_seconds: float = 10.0)`.
  - `PAX_USED = frozenset({"path", "linkpath", "size"})`; `PAX_IGNORED = frozenset({"mtime",
    "atime", "ctime", "uid", "gid", "uname", "gname", "LIBARCHIVE.creationtime"})`.
  - `BoundedReader(fd: int, *, deadline: float, max_bytes: int)`; `read_exact(n: int) ->
    bytes` — a non-blocking `fd`, waiting through `select.select` no longer than `deadline -
    time.monotonic()`; the deadline, the end of the stream, exceeding `max_bytes` — `TreeError`.
    `read_some() -> bytes` — one read of up to 64 KiB with the same deadline and counter; `b""` is EOF.
    The only place where the stream is read.
  - `class Producer(Protocol)` — the whole launch chain of the producer (§3.3 item 3, "Life
    cycle"): `fd: int` is its stdout; `wait(timeout: float) -> int` is the code of the immediate
    child, the child did not finish within the timeout — `TreeError`; `end() -> None` — terminate the whole chain and make sure
    that nothing is left of it, otherwise `TreeError`. The implementation for `df-build` is
    `SpawnedProducer` (Task 5); the tests of this task use `LocalProducer` (the same
    user, `start_new_session=True`, `end` is `killpg` + `wait`).
  - `receive_tree(producer: Producer, dst_parent: Path, name: str, *, limits: CopyLimits =
    CopyLimits(), _hook: Callable[[str, str], None] = _noop) -> None` — the intake side of §3.3
    item 3. `producer.fd` is read only through `BoundedReader`. `dst_parent` is a trusted
    directory of root; `dst_parent/name` must not exist; on return it is root `0700`.
    **The life cycle of the producer belongs to the function:** after EOF — `producer.wait(<the rest of
    the deadline>)`, a code ≠ 0 — `TreeError`; in `finally` — `producer.end()` on any outcome. On
    a refusal `TreeError` is raised; the partial copy (root `0700`) remains — the function removes
    nothing, the remainder is removed by the route `copy-partial` or `cleanup` (rev 8, r9: a leaf without
    hidden effects). **The function receives not a single path of the source**, it does not import
    `tarfile`. Effects: `created` → `SpawnedProducer.end()` → `created` → `sync_tree(R)`
    → `sync_dir(parent)` — the partial copy; `producer.end()` in `finally` around the reading of
    the stream (in an installation `producer` is `SpawnedProducer`); the directories `0755`, the copy is full; item 5.
    Both syncs of the protocol `accept_copy` belong to this function, the caller adds none of
    its own (rev 8, r10).
  - `remove_own_tree(parent: Path, name: str) -> None` — the removal of a **closed tree of root**
    (a partial copy — on the next route `copy-partial` or `cleanup`;
    an unregistered release; `admin/<id>`), the protocol `remove_own_tree`
    (rev 8 r7): `shutil.rmtree(name, dir_fd=<the descriptor of parent>)`, `fault_point("unlinked",
    parent/name)`, `sync_dir(<the descriptor of parent>)` — **before returning**: the rollback next
    durably removes `pending.toml`, and without this an OS crash would bring the tree back without it
    (S1-R7-N1). The precondition is that the owner of the root is root, otherwise `TreeError`; the mode
    of the root does not matter (a rollback after the `chmod 0755` of the step `verify`, §3.3). That the id is not written in
    `releases.toml` is guaranteed by the caller (`cleanup` refuses when there is an record). This function does
    not remove the builder's trees (they are cleaned by `cleanup_tree`, Task 5). Effects: `unlink` →
    `sync_dir(parent)`.
  - `remove_empty_dir(parent: Path, name: str) -> None` — the protocol `remove_empty_dir` (rev 8
    r8): `lstat(name, dir_fd=<parent>)` — a directory of root, otherwise `TreeError`; `os.rmdir(name,
    dir_fd=…)` (non-empty — `TreeError`), `fault_point("unlinked")`, `sync_dir(<parent>)`.
    An absent object is a `TreeError`: a skip is set by the route condition, not by the primitive.
    Effects: `unlink` → `sync_dir(parent)`.
  - `resolve_link_in_tree(tree: Path, logical_root: PurePosixPath, link_rel: PurePosixPath)
    -> PurePosixPath` — the relative path of the final target inside the tree or `TreeError`.
    It is called only on the final copy. The algorithm:
    1. The logical path of the target is built from the text of the link: an absolute text is taken as is,
       a relative one — from the logical directory of the link.
    2. The path is parsed by components from left to right with a stack: `.` is skipped, `..`
       pops an element. An attempt to rise above `logical_root`, or first components of
       an absolute path that do not coincide with `logical_root`, is a refusal.
    3. Every intermediate and final component is checked by `os.lstat` in `tree`. If
       the component is a link, its text is substituted by the same rule and the parsing continues.
    4. A hop counter > 40 is a refusal (a cycle); an absent component is a refusal (a dangling target).
    5. A host `realpath` and `startswith` are not used.
  - `check_links(tree: Path, logical_root: PurePosixPath) -> list[str]` — all links of the tree
    through `resolve_link_in_tree`. Effects: none.

The digest algorithm (normative, §3.5):
- a walk with `os.scandir` without following links;
- the elements are sorted by the UTF-8 bytes of the relative path (`/` as the separator);
- the record of an element: `type \0 path \0 mode \0 payload \n`, where `type ∈ {f, d, l}`;
  `mode = "x"` if the file has any execute bit, otherwise `"-"` (for `d` and `l` — `"-"`);
  `payload` is the hex SHA-256 of the content for `f`, the target of the link (the bytes as is) for `l`, empty for
  `d`;
- the digest = the SHA-256 of the concatenation of the records.

`check_name` refuses (`TreeError`) on:
- a name not in UTF-8 or with `\n`;
- two paths of one directory that are equal after NFC normalization (on APFS they would coincide).

`receive_tree` (normative, §3.3 item 3; the prototype of the format was checked against bsdtar 3.5.3 —
`r3-local-check/rtar.py`, it is not moved into the repo):
1. `os.mkdir(name, 0o700, dir_fd=<parent>)` — before the first byte of the stream; the root is opened as
   `root_fd`.
2. Headers of 512 bytes each through `read_exact`:
   - a zero block is the end; the second zero block is mandatory. Then **reading through to EOF**
     through `read_some` (the same deadline and `max_stream_bytes`): only NUL is admissible, otherwise
     `TreeError("data after end of archive")`. Only after EOF — `producer.wait` and the code 0;
   - the checksum is checked; a numeric field is only `[0-7]` with spaces/NUL at the end;
     otherwise `TreeError` (no `ValueError` outwards);
   - the type `x`: `size ≤ max_pax` is checked **before** the body is read; two `x` in a row is a refusal.
     `parse_pax(body: bytes) -> dict[str, bytes]` — the record `<length> <key>=<value>\n`:
     the length `[1-9][0-9]*` counts the whole record and is greater than its own prefix by ≥ 2; the record is entirely in
     the body and ends with `\n`; the key is non-empty, ASCII, not repeated; the position strictly grows
     (§3.3 item 3, rev 8 r5). A repetition is checked by a separate set `seen` of all
     the keys met, including the skipped ones; "there was already an `x` before the record" is a separate flag
     of the reader, not the non-emptiness of the result of `parse_pax` (rev 8 r6). `size` is only `[0-9]{1,20}`. Anything else — `TreeError`. The keys
     from `PAX_USED` are applied to the next record, those from `PAX_IGNORED` are skipped, the others —
     `TreeError` with the name of the key. The type `g` is a refusal;
   - the body of a regular file is read in chunks ≤ 1 MiB within `max_bytes`; the padding to
     512 is also through `read_exact`.
3. Normalization of a name is one function `member_path(raw: bytes, is_dir: bool) -> tuple[str,
   ...]` for names and targets of hard links: strip one `./`, for a directory one trailing `/`;
   the length ≤ `max_path`. An empty result is **the root record**: admissible only with the type `5` and only
   first; the permissions are not applied. For every record:
   - the name: the components pass `check_name`, without empty ones, `.`, `..`; the depth ≤ `max_depth`;
   - the parent: the path of the components is walked from `root_fd` by opening `O_RDONLY|O_DIRECTORY|
     O_NOFOLLOW` relative to the previous descriptor. Every component must be
     a directory already created by this intake (the set of taken-in directories in memory);
   - `DIRTYPE` — `os.mkdir(leaf, 0o700, dir_fd=parent_fd)`; the permissions `0o755` are set after
     the last member, so that the directory does not become traversable ahead of time;
   - `REGTYPE` — `os.open(leaf, O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW, 0o600, dir_fd=…)`,
     the body — exactly `size` bytes through `read_exact` in chunks ≤ 1 MiB, then the padding to 512;
     then `fchmod` (`0o755` if the `mode` field of the header has an execute bit, otherwise
     `0o644`) and `sync_file`;
   - `SYMTYPE` — `os.symlink(<linkpath>, leaf, dir_fd=…)`, the text as data;
   - `LNKTYPE` — the target (through `member_path`) must be a regular file of this
     stream taken in earlier. The content is copied from the destination into a new inode (through the descriptors
     of the destination); the body of the record, if `size > 0`, is read within the limits and discarded;
   - another type (`3`, `4`, `6`, `7`, GNU `L`/`K`/`S`) is a refusal;
   - owners, `uname`/`gname`, xattr and ACL are not applied.
4. The limits `max_objects`, `max_bytes`, `max_stream_bytes` and the deadline act inside
   `read_exact` and the counters, not after a record is yielded.
5. After the stream and `producer.end()` the directories receive `0o755` (except the root); then
   `sync_tree(dst_parent/name)` (the root is included — its mode) — the step `sync_tree` of the protocol
   `accept_copy` (rev 8 r7); then `sync_dir(dst_parent)` — its last step. The copy receives no other
   syncs — neither here nor at the caller (rev 8, r10).

The points `_hook(point, rel)` (tests only): `member`, `mid-copy`.

- [ ] **Step 1: Failing tests**

```python
def test_digest_stable_and_order_independent(tmp_path): ...  # two trees, a different order of creation
def test_digest_sensitive_to_exec_bit_content_link_target(tmp_path): ...
def test_digest_excludes_release_json(tmp_path): ...
def test_digest_refuses_newline_name_fifo_nfc_collision(tmp_path): ...   # Review Focus 4
def test_acl_absent_on_fresh_file(tmp_path): assert not acl_present_path(tmp_path / "f")
def test_acl_detected(tmp_path): ...   # macOS: chmod +a "everyone allow write"; Linux: setfacl if present, otherwise skip with a reason

LR = PurePosixPath("/opt/df/releases/abc-macos-arm64-1")   # the logical root, does not exist
def producer(tmp_path, data: bytes | None = None, *, argv=None) -> LocalProducer: ...
    # fixture: a LocalProducer over a process of the current user that gives out data or
    # a real tar by argv
def tar_bytes(members: Sequence[Member], *, pax: Mapping[int, bytes] = {}) -> bytes: ...
    # tests/df/tarlit.py (rev 8 r7, S1-R7-N2): a LITERAL ustar generator without tarfile —
    # exactly the listed records in the given order, without an implicit record of the root and the parents;
    # pax[i] is the raw body of the x header before record i (any, including an invalid one);
    # the checksums are correct, two zero blocks at the end. Member = (name, type|mode,
    # data|target). The positive examples list every parent directory themselves
def test_tar_bytes_is_literal(tmp_path): ...
    # the system tar -tvf over tar_bytes([...]) == the listed names and types, without additions
def test_receive_requires_producer_protocol(tmp_path): ...
    # a strict fake without end() or fd → TypeError before reading; a plain Popen is not accepted
def test_receive_normalizes_modes_and_keeps_root_closed(tmp_path):
    receive_tree(producer(tmp_path, tar_bytes([("a", 0o4777, b"x")])), rel, "r")
    assert stat.S_IMODE((rel / "r/a").stat().st_mode) == 0o755
    assert stat.S_IMODE((rel / "r").stat().st_mode) == 0o700
@pytest.mark.parametrize("member", ["../x", "/abs", "a/../../x", "./..", "a//b"])
def test_bad_names_refused(tmp_path, member): ...
@pytest.mark.parametrize("tree", ["empty", "full"])
def test_real_tar_stream_accepted(tmp_path, tree): ...
    # a real tar with TAR_FLAGS[detect_platform()]: the root record "./", the directories "d/",
    # a long (>100 bytes) and a non-ASCII name, a hard and a symbolic link; the digest = the source's
@pytest.mark.parametrize("case", ["root-not-dir", "root-not-first", "root-twice"])
def test_root_record_rules(tmp_path, case): ...
@pytest.mark.parametrize("key", ["SCHILY.xattr.user.k", "GNU.sparse.size", "hdrcharset"])
def test_unknown_pax_key_refused(tmp_path, key): ...
def test_symlink_as_intermediate_dir_refused(tmp_path): ...
    # members: "d" SYMTYPE -> /tmp/outside; "d/f" REGTYPE → refusal; nothing is created in /tmp/outside
def test_device_fifo_sparse_refused(tmp_path): ...
def test_hardlink_to_unaccepted_target_refused(tmp_path): ...
def test_hardlink_becomes_independent_file(tmp_path): ...
def test_parent_must_come_from_stream(tmp_path): ...   # "a/b" without the member "a" → refusal
@pytest.mark.parametrize("limit", ["max_objects", "max_bytes", "max_stream_bytes",
                                   "max_depth", "max_path"])
def test_limits_refuse_and_reap_producer(tmp_path, limit): ...
    # TreeError; producer.end() is called, the producer is not alive; the partial copy root 0700 is in
    # place — the route removes it (S1-R10-N3)
def test_silent_producer_with_open_stdout_hits_deadline(tmp_path): ...
    # the producer writes 10 bytes and sleeps; a refusal within max_seconds+ε, the process is killed
def test_oversized_pax_refused_before_body_read(tmp_path): ...
    # an x header size=8 GiB with a correct checksum, followed by 16 MiB of data: a refusal
    # faster than 1 s, ≤ 1024 bytes read, the reason is the pax size limit, not the checksum
@pytest.mark.parametrize("case", ["bad-checksum", "non-octal-size", "truncated-body",
                                  "missing-second-zero-block", "producer-exit-1"])
def test_malformed_stream_is_tree_error(tmp_path, case): ...
@pytest.mark.parametrize("body", [b"0 mtime=x\n", b"99 a=b\n", b"9 mtime=x", b"6 =xy\n",
                                  b"010 mtime=1\n", b"11 size=-1\n", b"12 path=a\n12 path=b\n",
                                  b"11 mtime=1\n11 mtime=2\n"])
def test_malformed_pax_record_refused_fast(tmp_path, body): ...
    # a separate process with timeout=5: TreeError faster than 1 s, producer.end() is called,
    # the partial copy is in place
    # (S1-R5-N5: a zero length looped the parsing outside the reader's deadline)
def test_two_pax_headers_with_ignored_keys_only_refused(tmp_path): ...
    # x{mtime} + x{mtime} + a regular file → TreeError("two pax headers") (S1-R6-N3);
    # positive control: one x{mtime} + a regular file → accepted
def test_receiver_never_imports_tarfile(): ...   # "tarfile" not in sys.modules after importing df.receive in a clean process
def test_pax_ignored_owner_keys_not_applied(tmp_path): ...
    # x{uid=0, gid=0, uname=root, gname=wheel, mtime} + a file → accepted; the owner is the current
    # user, the mode is normalized (PAX_IGNORED)
@pytest.mark.parametrize("key", ["SCHILY.xattr.user.x", "LIBARCHIVE.xattr.user.x",
                                 "SCHILY.acl.access"])
def test_pax_xattr_acl_keys_refused(tmp_path, key): ...   # TreeError with the name of the key; nothing is removed
def test_refused_receive_removes_nothing(monkeypatch, tmp_path): ...
    # S1-R9-N1: a refusal in the middle of the stream → TreeError, the partial copy root 0700 is in place;
    # fsutil/shutil substituted: not a single unlink/rmtree/rmdir from receive_tree
def test_existing_destination_refused(tmp_path): ...
def test_remove_own_tree_refuses_foreign_owner(tmp_path): ...  # the owner is not root → TreeError
def test_remove_own_tree_accepts_0755_root(tmp_path): ...      # a rollback after chmod 0755 (S1-R4-N2)
def test_end_padding_drained_before_wait(tmp_path): ...
    # the real output of tar + 1 MiB of NUL after the end (more than the pipe buffer): accepted, without
    # a refusal by the deadline; prototype r4-local-check/rtar.py
def test_data_after_end_refused(tmp_path): ...       # a non-zero byte after two zero blocks
def test_padding_counts_toward_stream_cap(tmp_path): ...   # padding beyond max_stream_bytes → refusal
def test_forked_producer_ended(tmp_path): ...
    # a wrapper spawns the producer and does not wait for it: after receive_tree returns (a refusal by
    # the deadline) the producer is not alive; the twin with kill() of one child leaves it alive
@pytest.mark.parametrize("target", [
    "/etc/passwd",
    "../../outside",
    "/opt/df/releases/other/x",
    f"{LR}/../../../../etc/passwd",          # the string prefix matches — a refusal all the same
    f"{LR}/a/../../x",
    f"{LR}x/y",                              # a prefix without a separator
])
def test_escaping_link_refused(tmp_path, target): ...
def test_escape_via_link_chain_refused(tmp_path): ...  # a -> b (inside), b -> /etc: a refusal on a and b
def test_escape_via_intermediate_dir_link_refused(tmp_path): ...  # d -> /tmp; the link f -> d/x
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
    # the same archive without the record "python" → TreeError (the parent was not created by this intake)
def test_receive_then_digest_equals_source_digest(tmp_path): ...
def test_noncanonical_logical_root_refused(tmp_path): ...   # Review Focus 5: "/opt/df/./r", "/opt//df/r"
```

- [ ] **Step 2: Run** → FAIL
- [ ] **Step 3: Implement** by the algorithms above.
- [ ] **Step 4: Run** → PASS
- [ ] **Step 5: Commit** `feat(df): canonical digest, ACL probe, tree receive from stream`

### Task 4: Installation journal, writer lock, generation counter


**Files:**
- Create: `df/journal.py`
- Test: `tests/df/test_journal.py`

**Interfaces:**
- Consumes: `write_atomic`, `Layout` (Task 1).
- Produces:
  - `writer_lock(layout: Layout) -> ContextManager[int]` — `fcntl.flock(LOCK_EX|LOCK_NB)` on
    `layout.lock` (root, `0600`, created at the first installation); yields the descriptor. Busy —
    `StepFailed("lock", "another administrative operation is running")`, without waiting. It is taken only by
    the writers (`init`, `install`, `models set`), **before** reading the shared state and to the end of
    the command (§3.3 "Consistent reading"). There is no shared mode.
  - `generation_begin(layout) -> None` / `generation_end(layout) -> None` — under
    `writer_lock`: the number in `layout.generation` (root, `0644`, no file = 0) becomes
    odd / even, `write_atomic`. `begin` with an already odd number (an interrupted writer)
    leaves it odd, `end` with an even one is a program error.
  - `Stable(value: T, generation: int)`, `Transitional(generation: int)` (frozen, generic
    over `T`) — the typed read result of §3.3 "Consistent reading".
  - `read_consistent(layout, read: Callable[[], T], *, attempts: int = 3) -> Stable[T] |
    Transitional` — for readers: `g1` → `read()` → `g2`. An odd `g1` — `Transitional(g1)`
    without calling `read`; `g1 != g2` — a retry, after `attempts` — `StepFailed("snapshot",
    "state is changing")`. It does not open the lock. The consumer decides: `doctor` shows
    the transitional state (Task 12), the other commands refuse (Task 9).
  - `Step(name: str, check: Callable[[], bool], do: Callable[[], None])` — `check()` = "the fact
    is already achieved".
  - `class StepFailed(Exception)` (the fields `step`, `detail`); `class NeedsHuman(Exception)` (the field
    `instruction`) — a stop of `init` until an external action (§3.3).
  - `run_steps(steps: Sequence[Step], journal: Path, *, run_id: str,
    fail_after: str | None = None) -> None` — the caller already holds `writer_lock`. Only for
    the preparatory steps 1–3 of Task 9; the intake is driven by `drive` (Task 7).
  - `journal_event(journal: Path, *, run_id: str, step: str, event: str, detail: str = "")
    -> None` — the same append for `drive`.
  - `read_journal(journal: Path) -> list[dict[str, object]]` — only for showing the audit.

Semantics:
- For every step: if `check()` → a `skip` record; otherwise a `start` record → `do()` → `check()`
  must become true, otherwise `StepFailed`. Then a `done` record.
- The records are JSON lines (`ts`, `run_id`, `step`, `event`, `detail`), an append with `sync_file`.
  The journal is `0600` root.
- The decision "whether to do the step" is made **only by `check()`**; the journal is an audit.
- `fail_after` is for tests only: the exception `_Interrupted` after the `do()` of the step with this name,
  before `done`. It is not exposed in the CLI.

- [ ] **Step 1: Failing tests**

```python
def test_rerun_after_interrupt_resumes_by_fact(tmp_path): ...  # fail_after="b" → retry: a skip, b skip (the fact is there), c done
def test_journal_record_alone_does_not_skip(tmp_path): ...     # done in the journal, check()=False → the step is done
def test_postcheck_false_fails(tmp_path): ...
def test_writer_lock_second_process_refused(tmp_path): ...     # a second process holds the flock
def test_generation_parity(tmp_path): ...                      # 0 → begin 1 → end 2; begin at 1 → 1
def test_reader_rejects_changed_generation(tmp_path): ...
    # read() inside changes the generation (imitating a writer): a retry; three times → "state is changing"
def test_reader_aba_not_accepted(tmp_path): ...
    # a writer A→B→A between the reads: the numbers differ, the snapshot is not accepted
def test_reader_odd_generation_is_transitional(tmp_path): ...   # Transitional(g), read() is not called
def test_reader_never_opens_lock(tmp_path): ...   # audit hook: no open event for layout.lock
def test_needs_human_stops_without_done(tmp_path): ...
```

- [ ] **Step 2–4:** FAIL → implement → PASS
- [ ] **Step 5: Commit** `feat(df): install journal (audit only), writer lock, generation counter`

### Task 5: Platform, the account `df-build`, trusted paths, launch as a role


**Files:**
- Create: `df/platform.py`
- Test: `tests/df/test_platform.py` (unit: argv, parsing of outputs), `tests/df/fixtures/sudo-l/`
  (the outputs of `sudo -l -U` of both OSes, captured during the implementation), `tests/df/test_platform_root.py`
  (the marker `root`, Task 13)

**Interfaces:**
- Consumes: `Account`, `load_accounts`, `dump_accounts`, `write_atomic`, `sync_dir` (Task 1);
  `acl_present_path` (Task 3).
- Produces:
  - `PlatformName = Literal["macos-arm64", "linux-x86_64"]`;
    `detect_platform() -> PlatformName` (otherwise `ConfigError`).
  - `create_build_user(layout: Layout) -> Account` — §3.2 and §3.3 "Account creation — by
    intent".
    - No record in `accounts.toml`, but the name `df-build` exists in the system → `StepFailed(
      "build-user", "user df-build exists but was not created by darkfactory: remove or
      rename it")`.
    - No record and no name → choose free UID/GID and **first** write
      `Account(state="creating", uid, gid)` through `write_atomic`. Then the OS commands — by
      the data `ACCOUNT_ATTRS` (below), one command per element.
  - `ACCOUNT_ATTRS: Mapping[PlatformName, tuple[AttrOp, ...]]`, `AttrOp(kind:
    Literal["group", "user"], attr: str, value: Callable[[Account, Layout], str])` (rev 8
    r6, §3.3 "The user and group record is a set of attributes"). The order is the order of the commands:
    - macOS (UID/GID in 400–499): the group — `RecordName` (`dscl . -create /Groups/df-build`),
      `PrimaryGroupID=<gid>`; the user — `RecordName` (`dscl . -create
      /Users/df-build`), `Password='*'`, `UserShell=/usr/bin/false`, `IsHidden=1`,
      `PrimaryGroupID=<gid>`, `NFSHomeDirectory=<home>`, `UniqueID=<uid>`; every attribute is
      a separate `dscl . -create /Users/df-build <attr> <value>`;
    - Linux: the group — one line `groupadd --system --gid <gid> df-build`; the user —
      one line `useradd --system --uid <uid> --gid df-build --home-dir <home>
      --no-create-home --shell /usr/sbin/nologin df-build`. The attributes of the line (`uid`, `gid`,
      `home`, `shell`) are read by `getent`; the `shadow` line is not part of the intent.
  - `read_record(kind, name) -> dict[str, str] | None` — `dscl . -read` (macOS), `getent
    passwd|group` (Linux); no record — `None`; a read error — `StepFailed`, not a "no".

      Before the intent is written the home path and `home.parent / HOME_TMP_NAME` must
      be absent, otherwise `StepFailed("build-user", "directory <path> exists, not created by
      darkfactory")`.
    - The home directory (§3.3 "The home directory is created whole under a temporary name", rev
      8 r5): `HOME_TMP_NAME = ".df-build-home.creating"`; `mkdir(tmp, 0o700)` relative to
      the parent's descriptor (the `O_EXCL` semantics of `mkdir`), `fchown(uid, gid)`, `fchmod(0o700)`,
      `sync_dir(tmp)`, `rename_noreplace(parent_fd, HOME_TMP_NAME, home.name)`,
      `sync_dir(parent)`.
    - The record `creating` → the group, then the user (rev 8 r6): there is no record — all commands of
      `ACCOUNT_ATTRS` in order; there is a record and every **present** attribute equals
      the intent — execute the commands only for the absent ones; a present attribute with
      another value — `StepFailed("build-user", "<kind> df-build: <attr> = <fact>, intended
      <value>")`, nothing changes. A partial record is made one's own by the intent:
      when it was written the name did not exist (verified above), records are created only by root. The home directory: there is an **empty** directory at `HOME_TMP_NAME` (not a link,
      the owner is root or the recorded UID) — `rmdir` and create anew; non-empty — `StepFailed`.
      The home path exists — it is accepted only if it is not a link, the owner is the recorded UID,
      `0700`; otherwise `StepFailed` (a foreign directory, including one belonging to root, is not
      appropriated).
  - `rename_noreplace(dir_fd: int, src: str, dst: str) -> None` — macOS
    `renamex_np(..., RENAME_EXCL)`, Linux `renameat2(..., RENAME_NOREPLACE)` through `ctypes`;
    `EEXIST` and the absence of the call — `StepFailed`, not a plain `rename`.

    Then `account_problems(account)`; empty → the record `state="ready"` (`write_atomic`). Otherwise
    — `StepFailed` with the list, the record remains `creating`. The accepted home directory is settled before
    `ready`: a created one — `sync_dir(parent)` after `rename_noreplace`, one found
    by a retry — `settle_on_acquire` at the acquisition (Task 7, the source `home_parent`). The function does no
    `sync` of its own before `ready`: the model `r18-local-check/account.py` settles
    only in the same place (rev 8 r6).
  - `ADMIN_GROUPS = frozenset({"root", "wheel", "admin", "sudo", "adm"})`.
  - `account_problems(account: Account) -> list[str]` — **conformance to the intent**: the OS facts
    against the record, **regardless of `state`** (§3.3 "Account creation"). The checks of §3.2:
    - `pwd`: the UID = the recorded one and ≠ 0; no other name has this UID;
    - the primary group is `df-build` with the recorded GID;
    - `os.getgrouplist` does not intersect with `ADMIN_GROUPS` and GID 0;
    - the shell ∈ {`/usr/bin/false`, `/usr/sbin/nologin`, `/sbin/nologin`};
    - the home directory: the owner is `df-build`, `0700`;
    - `sudo_rules("df-build") == "none"`.
  - `verify_build_user(layout: Layout) -> list[str]` — **readiness**: the record exists, `state =
    "ready"`, and `account_problems` is empty. An empty list = fit; the only condition of the first
    process as `df-build`.
  - `sudo_rules(name: str) -> Literal["none", "some", "unknown"]` — `LC_ALL=C sudo -n -l -U
    <name>`. `"none"` — only with the code 0 and the exact phrase "is not allowed to run sudo"
    (checked against the fixtures of both OSes). Otherwise — `"unknown"`, and that is a problem, not "no rights".
  - `whoami_as(user: str) -> tuple[int, int]` — a positive control: `run_as(user,
    ["/usr/bin/id", "-u"], env={"PATH": "/usr/bin:/bin", "LANG": "C"}, cwd=Path("/"),
    network=False, timeout=10.0)` and the same with `-g`. A non-zero code, `launched=False` or an empty
    output — `StepFailed`.
  - `spawn_as(user: str, argv: Sequence[str], *, env: Mapping[str, str], cwd: Path,
    network: bool, reap_seconds: float = 10.0) -> SpawnedProducer` — the same launch
    mechanism as `run_as`, but stdout is given as a stream (for `receive_tree`). `Popen` with
    `start_new_session=True`, `stdin=DEVNULL`: without a controlling terminal `sudo` does not create
    a pseudo-terminal. The launch check: the process did not exit with the code of the mechanism
    (`sudo`/`setpriv`/`sandbox-exec`) in the first 2 s.
  - `SpawnedProducer` implements `Producer` (Task 3): `fd` is stdout; `wait(timeout)` is
    `Popen.wait`; `end` is below.
  - `SpawnedProducer.end() -> None` — the step `process(df-build)` of the protocol `accept_copy` (rev 8,
    r10): `os.killpg(pid, SIGKILL)` (no group — not an error), then
    `reap_user_processes(user)` for the descendants that left the group, then `Popen.wait(
    reap_seconds)`; a process with the UID of `user` is left — `TreeError`. Effects:
    `reap_user_processes()`.
  - `TAR_FLAGS: Mapping[PlatformName, tuple[str, ...]]` — §3.3 item 3: macOS `("--format",
    "pax", "--no-mac-metadata", "--no-xattrs", "--no-acls", "--no-fflags",
    "--no-read-sparse")`, Linux
    `("--format=pax", "--no-xattrs", "--no-acls", "--no-selinux")`.
  - `CLEANER_ARGV(root: Path) -> list[list[str]]` = `[["/bin/chmod", "u+rwx", str(root)],
    ["/usr/bin/find", str(root), "-mindepth", "1", "-type", "d", "!", "-perm", "-u+rwx",
    "-exec", "/bin/chmod", "u+rwx", "{}", ";"], ["/usr/bin/find", str(root), "-mindepth",
    "1", "-delete"]]` — §3.3 "Cleanup" (rev 8, r4): the root is opened by a separate command,
    the nested directories — by the immediate form `;`. Checked against BSD find
    (`r4-local-check/cleaner.sh`); GNU find is checked by the CI (Task 13).
  - `cleanup_tree(layout: Layout, parent: Path, name: str, *, quarantine_label: str | None,
    budget: float = 300.0) -> Literal["removed", "quarantined", "failed"]`:
    1. root opens `parent` (`O_RDONLY|O_DIRECTORY|O_NOFOLLOW`) and holds `pfd`;
    2. `os.stat(name, dir_fd=pfd, follow_symlinks=False)`: absent — `"removed"` (the variant
       `absent`); a link or not a directory — `os.unlink(name, dir_fd=pfd)`,
       `fault_point("unlinked", …)`, `sync_dir(pfd)` — **before returning**, `"removed"`
       (the variant `link`, rev 8 r11);
    3. `run_as("df-build", argv, env={"PATH": "/usr/bin:/bin", "LANG": "C"},
       cwd=layout.build_home, network=False, timeout=<the rest of the budget>)` for all three
       commands of `CLEANER_ARGV(parent / name)` in turn;
    4. `os.rmdir(name, dir_fd=pfd)`, `fault_point("unlinked", …)`; success — `sync_dir(pfd)`,
       `"removed"` (the variant `tree`);
    5. otherwise (a timeout, a code ≠ 0, `ENOTEMPTY`): with a `quarantine_label` — `os.rename(name,
       f"{quarantine_label}.{n}", src_dir_fd=pfd, dst_dir_fd=<fd quarantine>)`,
       `fault_point("renamed", …)`, `sync_dir(<fd quarantine>)`, then `sync_dir(pfd)` —
       the receiver first: the name is durable in the quarantine before it leaves `parent`;
       `"quarantined"` (the variant `quarantine`); without it — `"failed"` (the variant `failed`):
       the name of the tree in `parent` is in place, root did not change it, but the cleaner could already have changed
       modes and removed part of the content — this is a tree of `df-build`, root does not trust it;
       the caller (`retry_quarantine`) leaves the name until the next time.
    The protocol `cleanup_tree` has variants (rev 8, r11); a variant is selected by its condition
    (`VARIANT_WHEN`, rev 8 r12; verbatim, r13): the variant `absent` — no such name; the variant
    `link` — a link or not a directory; the variant `tree` — a directory; every cleaner command — code
    0 in time, and `rmdir` succeeds (environment); the variant `quarantine` — a directory; the cleanup failed
    (a cleaner command did not finish in time or returned a code ≠ 0, or `rmdir` returned
    `ENOTEMPTY`; environment), `quarantine_label` is given; the variant `failed` — a directory; the cleanup
    failed (a cleaner command did not finish in time or returned a code ≠ 0, or `rmdir` returned
    `ENOTEMPTY`; environment), `quarantine_label=None`. The selection as a function is
    `cleanup_tree_variant(obj, cleaner, rmdir, label)` in `install_table.py`; after a failed
    cleaner command `rmdir` is not called. The observation boundary is root's changes and syncs and the launches as `df-build`
    (`run_as(df-build)+`: everything the cleaner changes inside the tree). The model executes
    `tree` and `quarantine` (the outcome of the cleaner is a branching); `link`, `absent`, `failed` —
    `NOT_MODELED` with a reason.
    Effects (`tree`): `run_as(df-build)+` → `unlink` → `sync_dir(parent)`.
    Effects (`link`): `unlink` → `sync_dir(parent)`.
    Effects (`quarantine`): `run_as(df-build)+` → `renamed` → `sync_dir(quarantine)` → `sync_dir(parent)`.
    Effects (`absent`): none.
    Effects (`failed`): `run_as(df-build)+`.

    There are no other root operations on the tree: the function does not open, list or remove
    anything inside `parent/name`.
  - `cleanup_build_home(layout: Layout, rel: str, *, budget: float = 300.0) ->
    Literal["removed", "absent"]` — the protocol `cleanup_build_home` (rev 8, r9), a leaf of the route
    `verify`; `rel` is one name (`tmp`, `cache`) inside `layout.build_home` (a directory of
    `df-build`). Everything is done as `df-build` through `run_as`, root does nothing over these paths:
    1. `["/usr/bin/find", str(build_home), "-mindepth", "1", "-maxdepth", "1", "-name", rel,
       "-print"]`: the code 0 and an empty output — `"absent"` (success, `ABSENT_OK`); the code 0 and exactly
       the line `build_home/rel` — go on; otherwise (a code ≠ 0, an access error, another output,
       `launched=False`) — `StepFailed("verify", …)`: an error does not equal absence;
    2. the three commands of `CLEANER_ARGV(build_home / rel)`, the third without `-mindepth 1` — the cleaner
       removes the root itself as well; a code ≠ 0 or the deadline — `StepFailed`; otherwise `"removed"`.
       The variants of the protocol (rev 8, r11, r12): the variant `tree` — `find` as `df-build` found
       the name (the cleaner removes the tree); the variant `absent` — `find` as `df-build` did not find
       the name (item 1). The observation boundary is
       the same as that of the tree cleanup primitive: everything here is launches as `df-build`,
       there are no root events.
       Effects (`tree`): `run_as(df-build)+`. Effects (`absent`): `run_as(df-build)+`.

    There is no sync: the content of `build_home` is not a source of facts and is never trusted;
    a removal lost by an OS crash will be repeated by the next `verify`.
  - `retry_quarantine(layout: Layout) -> list[str]` — lists **its own** directory
    `layout.quarantine` (root, `0711`) and for every name calls `cleanup_tree(layout,
    layout.quarantine, entry, quarantine_label=None)`; returns the remaining names (for
    the journal and `doctor`). A failure does not stop the installation.
  - `reap_user_processes(name: str, *, timeout: float = 5.0) -> list[int]` — the reaping of §3.3 item 1:
    `pkill -KILL -u <name>`, then polling `ps -A -o pid=,uid=,stat=` until empty (zombies do not
    count) or the timeout. Returns the remaining PIDs; does not refuse. Effects:
    `process(df-build)`.
  - `run_as(user: str, argv: Sequence[str], *, env: Mapping[str, str], cwd: Path,
    network: bool, timeout: float, stdout_limit: int = 1 << 20) -> RunResult`;
    `RunResult(returncode: int, stdout: bytes, stderr: bytes, launched: bool)`. If the launch
    mechanism itself (`sudo`, `setpriv`, `sandbox-exec`) did not start, `launched=False`:
    it distinguishes a failure of the infrastructure from a refusal of the operation under check. The environment is built
    **only** from `env` (`env -i`). The network is forbidden as follows:
    - macOS: `sudo -n -u <user> /usr/bin/sandbox-exec -p NO_NETWORK_PROFILE …`;
    - Linux: `unshare --net -- setpriv --reuid=<user> --regid=<user> --init-groups -- …`.
  - `NO_NETWORK_PROFILE = "(version 1)(allow default)(deny network*)"`.
  - `LibDeps(needed: tuple[str, ...], rpaths: tuple[str, ...])`;
    `linked_libraries(path: Path) -> LibDeps | None`. Neither Mach-O nor ELF — `None`. macOS —
    `otool -L` and `otool -l` (`LC_RPATH`), Linux — `readelf -d` (`NEEDED`,
    `RPATH`/`RUNPATH`). **Not `ldd`**: the glibc `ldd` may execute the file.
  - `SYSTEM_LIB_DIRS: Mapping[PlatformName, tuple[str, ...]]`. macOS: `/usr/lib/`,
    `/System/Library/`. Linux: `/lib/`, `/lib64/`, `/usr/lib/`, `/usr/lib64/`.
  - `trusted_path_problems(path: Path) -> list[str]` — §3.10. For every component from `/`
    (by `lstat`):
    - the owner is 0;
    - a non-link has no `S_IWGRP|S_IWOTH`;
    - `acl_present_path` is false; an `OSError` is the problem "ACL not determined".

    A component that is a link is resolved by its own text, and the chain of the target is checked the same way; more than
    40 hops is a problem.
  - `approved_cli_problems(cli: Mapping[str, Path], platform: PlatformName) -> list[str]`:
    - the path is absolute;
    - `trusted_path_problems` is empty;
    - the final target is a regular file;
    - the dependencies of `linked_libraries` lie in `SYSTEM_LIB_DIRS` or pass
      `trusted_path_problems`;
      narrowed during the implementation (R26, §3.10): native dependencies are admitted only from the system
      directories; a CLI must have no search paths (rpath/runpath, `@rpath`, `@loader_path`, `$ORIGIN`)
      — the installer does not model the loader;
    - for a script with `#!` the interpreter is absolute and itself passes the same checks; `#!/usr/bin/env`
      is a problem.

    The refusal message for a path outside the policy names the supported way (§3.10):
    `sudo install -o root -m 0755 <src> /usr/local/libexec/darkfactory/bin/<name>`.

- [ ] **Step 1: Failing tests (unit)**

```python
def test_run_as_argv_macos_no_network(monkeypatch): ...  # argv starts with sudo -n -u df-build /usr/bin/sandbox-exec -p
def test_run_as_argv_linux_no_network(monkeypatch): ...  # unshare --net -- setpriv --reuid=df-build
def test_run_as_env_is_exactly_given(): ...              # env -i + only the keys from env
def test_run_as_reports_launch_failure(monkeypatch): ...  # sudo is absent → launched=False
def test_cleaner_argv_removes_000_tree(tmp_path): ...
    # CLEANER_ARGV as the current user (without sudo): a root 000 and nested directories 000
    # with files → after the three commands and the rmdir of the root the tree is gone; the twin with the r3 argv (without
    # a separate chmod of the root, `-exec … +`) does not remove the tree
def test_spawn_as_new_session_no_stdin(monkeypatch): ...  # Popen: start_new_session=True, stdin=DEVNULL
def test_spawned_producer_end_kills_group_and_user(monkeypatch): ...
    # the order: killpg → reap_user_processes(user) → wait; a remaining PID → TreeError
def test_parse_otool_and_readelf_samples(): ...          # fixture outputs → LibDeps
@pytest.mark.parametrize("fixture,expected", [("macos-none", "none"), ("linux-none", "none"),
                                              ("linux-some", "some"), ("garbage", "unknown"),
                                              ("exit-1", "unknown")])
def test_sudo_rules_parsing(fixture, expected): ...
@pytest.mark.parametrize("case", ["uid0", "uid-shared", "admin-group", "wrong-primary-group",
                                  "login-shell", "home-0755", "home-foreign-owner",
                                  "sudo-unknown", "not-in-accounts", "state-creating"])
def test_verify_build_user_problems(monkeypatch, case): ...   # substituted pwd/grp/stat → the problem is named
def test_account_problems_ignores_state(monkeypatch): ...      # creating + correct facts → []; verify_build_user → ["state"]
def test_create_absent_to_ready_without_stubbing_checks(monkeypatch, tmp_path): ...
    # only the OS commands and pwd/grp are substituted; account_problems and verify_build_user are real:
    # absent → creating → ready, verify_build_user == []
def test_create_refuses_preexisting_foreign_user(monkeypatch, tmp_path): ...
@pytest.mark.parametrize("platform", ["macos-arm64", "linux-x86_64"])
@pytest.mark.parametrize("stop_after", ["intent", "attr:*", "home-mkdir", "home-chown",
                                        "home-rename", "home-parent-sync"])
def test_create_resumes_own_partial_creation(monkeypatch, tmp_path, platform, stop_after): ...
    # attr:* — after EVERY command of ACCOUNT_ATTRS[platform] (including after RecordName without
    # attributes, S1-R6-N2); a retry executes only the missing commands
    # an interruption after every operation → a retry completes the same account, the record is ready;
    # home-mkdir is the counterexample S1-R5-N3 (a root directory at the temporary name); the model is
    # r18-local-check/account.py
@pytest.mark.parametrize("where", ["home-foreign-owner", "home-root-owned", "home-link",
                                   "reserved-name-before-intent", "reserved-name-not-empty"])
def test_create_never_adopts_foreign_home(monkeypatch, tmp_path, where): ...  # → StepFailed, the object is not touched
def test_rename_noreplace_refuses_existing_empty_dir(tmp_path): ...   # a plain rename would replace it
def test_create_refuses_mismatch_with_intent(monkeypatch, tmp_path): ...   # the user exists with another UID
@pytest.mark.parametrize("case", ["record-before-intent", "partial-with-conflicting-gid",
                                  "partial-with-login-shell", "other-name-same-uid"])
def test_create_never_adopts_conflicting_record(monkeypatch, tmp_path, case): ...
    # → StepFailed with the name of the attribute; not a single dscl/useradd command is executed
# test_home_found_by_retry_is_settled_before_ready — in Task 9 (fake_world is needed; R21,
# R33.F22)
def test_account_attrs_match_spec_order(): ...   # ACCOUNT_ATTRS = the order of §3.3 and of the model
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
    # the selection inputs; the expectation is computed from the data in the test itself (the lines above);
    # the setup builds them (obj: no name / a link or a file / a directory; cleaner: the substituted
    # run_as returns 0, the code 1 or the deadline, and the first command really changes the mode
    # of the root; rmdir: ENOTEMPTY — after three successful commands a file appears in the tree; label:
    # quarantine_label=id or None). run_cleanup_tree_case is a fixture: the real
    # cleanup_tree, only run_as and the fsutil observer are substituted; CLEANUP_OUTCOME =
    # {"tree": "removed", "link": "removed", "absent": "removed", "quarantine":
    # "quarantined", "failed": "failed"}. The events — the order, the multiplicity, the targets
    # (sync_dir(quarantine) — by the fd of the quarantine, sync_dir(parent) — by pfd); on failed the name
    # in parent is in place, there are no root events, a changed mode is admissible. The twins fail:
    # link without sync_dir(parent); quarantine without sync_dir(quarantine); quarantine with parent
    # before quarantine; sync_dir(parent) before rename (S1-R12-N2); ENOTEMPTY after a successful
    # cleaner as tree (S1-R13-N1)
```

```python
def test_cleanup_tree_root_ops_audited(monkeypatch, tmp_path): ...
    # sys.addaudithook: there are no open/os.listdir/os.scandir/os.remove/os.rmdir/os.rename events
    # with a path inside parent/name; there are only stat/rmdir/rename of the name in pfd
def test_cleanup_tree_link_in_place_of_tree_unlinked(tmp_path): ...   # the target of the link is not touched
def test_retry_quarantine_uses_cleaner_per_entry(monkeypatch, tmp_path): ...
def test_trusted_path_owner_write_acl(monkeypatch): ...   # substituted lstat/acl: a df-build directory 0755 → a problem; g+w → a problem; ACL → a problem; an ACL error → a problem
def test_trusted_path_follows_intermediate_link(monkeypatch): ...  # /a -> /b (b belongs to df-build) → a problem
def test_approved_cli_env_shebang_refused(tmp_path): ...
def test_reap_returns_leftovers_without_raising(monkeypatch): ...
def test_detect_platform_refuses_linux_arm(monkeypatch): ...
```

- [ ] **Step 2–4:** FAIL → implement → PASS
- [ ] **Step 5: Commit** `feat(df): platform layer — build user identity, trusted paths, isolated run`

### Task 6: The build as `df-build`


**Files:**
- Create: `df/build.py`
- Test: `tests/df/test_build.py` (unit with a substituted `run_as`), the end-to-end one — Task 13

**Interfaces:**
- Consumes: `Profile`, `RepoPin` (Task 2); `run_as`, `RunResult`, `verify_build_user`,
  `whoami_as` (Task 5); `Layout` (Task 1).
- Produces:
  - `BuildPlan(release_id: str, release_dir: Path, profile: Profile, uv: Path, git: Path,
    tar: Path)`.
  - `build_env(plan: BuildPlan, layout: Layout) -> dict[str, str]`:
    - `HOME = layout.build_home`, `PATH` = the directories of `uv`/`git`/`tar` + `/usr/bin:/bin`,
      `LANG = C.UTF-8`;
    - `UV_CACHE_DIR = build_home/cache`, `UV_PYTHON_INSTALL_DIR = release_dir/python`,
      `UV_LINK_MODE = copy`, `UV_NO_CONFIG = 1`, `UV_PYTHON_PREFERENCE = only-managed`;
    - `GIT_CONFIG_NOSYSTEM = 1`, `GIT_CONFIG_GLOBAL = /dev/null`, `GIT_TERMINAL_PROMPT = 0`.
  - `build_commands(plan: BuildPlan, layout: Layout) -> list[tuple[str, list[str]]]` —
    `(label, argv)` in the order of execution (a pure function; a test checks it as a whole).
  - `run_build(plan: BuildPlan, layout: Layout, *, runner=run_as) -> None`. The precondition
    (§3.2): `verify_build_user` is empty and `whoami_as("df-build")` equals the record — otherwise
    `StepFailed` before the first command. The commands go one at a time as `df-build`, the network is allowed,
    a timeout of 1800 s per command. A non-zero code — `StepFailed`
    with the label and the last 4 KiB of stderr. Effects: `run_as(df-build)+` (`releases/<id>`,
    `build_home/tmp`, `build_home/cache`).
  - `python_path(plan: BuildPlan) -> Path` =
    `release_dir/python/cpython-<python>-<triple>/bin/python<X.Y>`. The platform triple is
    `macos-aarch64-none` / `linux-x86_64-gnu`.

The order of the commands. Below `W = build_home/tmp/<release_id>`.

1. For every repo:
   - `git init -q W/git/<r>`;
   - `git -C … fetch -q --depth=1 <url> <sha>`;
   - `git -C … rev-parse FETCH_HEAD`: stdout must equal `sha`, otherwise `StepFailed`;
   - `git -C … archive -o W/<r>.tar <sha>`;
   - `tar -xf W/<r>.tar -C release_dir/src/<r>` — the shipped copy;
   - `tar -xf W/<r>.tar -C W/src/<r>` — the copy for the build, so that the artifacts of the build backend do not
     get into the shipped tree.
2. `uv python install <python>`.
3. For every repo: `uv sync --locked --no-editable --no-default-groups [--group g]...
   --project W/src/<r> --python <python_path>` with
   `UV_PROJECT_ENVIRONMENT = release_dir/venv/<r>` (the variable is for this command).
4. `uv --version` → stdout is recorded as the declared version (`uv_version_declared`).

- [ ] **Step 1: Failing tests**

```python
def test_commands_exact_order_and_flags(): ...   # a snapshot of the list for a profile of 2 repos
def test_sync_has_locked_no_editable_explicit_groups():
    cmds = dict(build_commands(PLAN, LAYOUT))
    sync = cmds["sync:devtools"]
    assert {"--locked", "--no-editable", "--no-default-groups"} <= set(sync)
    assert sync[sync.index("--group") + 1] == "governance"
def test_fetch_head_mismatch_fails(): ...         # the runner stub gives another SHA
def test_stale_lock_failure_names_repo(): ...     # Review Focus 3: the code 2 at sync:steward → StepFailed("sync:steward", …stderr)
def test_build_env_has_no_inherited_vars(monkeypatch): ...  # GH_TOKEN from os.environ does not get in
def test_build_refused_before_any_command_if_user_unverified(): ...  # the runner is not called
```

- [ ] **Step 2–4:** FAIL → implement → PASS
- [ ] **Step 5: Commit** `feat(df): build release as df-build at final path`

### Task 7: The normative intake automaton and the trusted checkout


**Files:**
- Create: `df/accept.py`, `df/install_table.py`, `df/inputs.py`, `df/sources.py`,
  `df/routes.py`, `df/leaves.py` (R35); `tests/df/conftest.py` (`fake_layout`, R33.F19)
- Modify (as built): `df/fsutil.py` (`owner_uid`, `sync_notes`), `df/paths.py`
  (`local_bin`, `mark_file`), `df/config.py` (`read_optional`), `df/digest.py`
  (`open_regular`, read errors), `df/build.py` (the `git` argv and `GIT_ISOLATION` — shared with
  `fetch_reference`), `df/receive.py`, `df/platform.py`, `df/journal.py` (the owner seam)
- Test: `tests/df/test_accept.py`, `tests/df/test_install_table.py`, `tests/df/test_drive.py`,
  `tests/df/test_inputs.py`, `tests/df/test_sources.py`, `tests/df/test_routes.py`,
  `tests/df/test_leaves.py`, `tests/df/test_scenarios.py`, `tests/df/test_platform.py`
  (the selection test, R20)

Placement (as built, R35, R33.F18): `df/accept.py` — marks, facts, `settle`,
`drive`; `df/routes.py` — conditions, the interpreter, `route_action`, `TARGETS`,
`acceptance_calls`; `df/leaves.py` — the protocol leaves `prepare_dir`, `verify_chmod`,
`seal`, `accept_copy` (`release_digest` is in `df/digest.py`, one call for the marks and
the checks); `df/sources.py` — `SourceId`, `UnsupportedLock`
and the source rules; `df/inputs.py` — `fetch_reference`, `verify_sources`, `InstalledDist`,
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
    `admin_python` (the exact version `X.Y.Z` from the `Profile.python` of the run) are written together
    by the mark `admin` (rev 8, r11); the TOML `layout.marks_dir/<id>.toml` (`df/accept/v1`),
    root `0600`, only `write_atomic`. `uv_version_declared` (R29, R33.F11) is the version of `uv`
    that `run_build` returned: the mark `built` writes it, the later stages carry it and
    `built_boot_id` over from the written mark unchanged (`write_mark` checks); Task 9
    takes it for `ReleaseRecord` from the mark `admin`. The formats: `install_digest` — 64 hex
    (as in `Pending`), `tree_digest` and `admin_digest` — `sha256:<hex>`.
  - `write_mark(layout, id, mark: AcceptMark) -> None` — a wrapper of the protocol `write_atomic`
    (`WRAPS`): it refuses (`StepFailed("mark")`) if the new `stage` is lower than the written one
    (the written one is `load_mark(…, install_digest=<of the new one>)`: a foreign configuration and a `built`
    of a previous boot do not interfere, R33.F32) or there is no `marks_dir` (R33.F31). Effects:
    `write_atomic()`.
  - `drop_mark(layout, id) -> None` — a wrapper of the protocol `remove_durably` (only the route
    `cleanup`). Effects: `remove_durably()`.
  - `load_mark(layout, id, *, install_digest: str) -> AcceptMark | None`: a mark of
    another configuration and a `built` mark from a previous boot (`built_boot_id != boot_id()`)
    — `None`; a broken one, not a regular file or a link — also `None` (R33.F32, the reader is
    `read_optional`; the file itself is removed by the step `m=present` of the route `cleanup`).
  - `Facts` (frozen) — exactly the facts of the table of §3.3, the names are the keys of the table:
    - `P: bool`; `reg: bool`; `cur: bool`; `L: bool`;
    - `intact: bool` — only with `reg`: the root belongs to root, `0755`, `tree_digest` = the `digest`
      of the record and `admin_ready(layout, id, expected_admin_digest=<the admin_digest of the record>,
      expected_python=<the admin_python of the record>)` (the registry record is authoritative);
    - `m: Literal["none", "built", "copied", "verified", "admin"]` — the stage of `load_mark`, otherwise
      `"none"`; the mark itself is `mark: AcceptMark | None` (not a key of the table);
    - `r: Literal["absent", "b-empty", "b-full", "root-700", "root-755", "root-x"]` —
      the owner and the mode of the root — `os.stat(..., follow_symlinks=False)`; whether a tree of
      `df-build` is empty is determined by **`df-build` itself** (§3.3, rev 8 r5): `builder_tree_nonempty(layout,
      path) -> bool` = `run_as("df-build", ["/usr/bin/find", str(path), "-mindepth", "1",
      "-maxdepth", "1", "-print", "-quit"], env={"PATH": "/usr/bin:/bin", "LANG": "C"},
      cwd=layout.build_home, network=False, timeout=10.0)`; a non-empty output, a code ≠ 0,
      `launched=False` or the deadline → `True` (`b-full`). Root does not open the builder's directory.
      The owner — through `fsutil.owner_uid`; not a directory, or an owner that is neither root nor
      `build_uid` — outside the domain: `StepFailed("facts")`, a human decides (R33.F20);
    - `full: bool` — `r` belongs to root and the `tree_digest` on disk = `mark.tree_digest` (only with
      `m ≥ copied`);
    - `A: bool` — `admin_ready(layout, id, expected_admin_digest=mark.admin_digest,
      expected_python=mark.admin_python)` (only with `m = admin`). The readiness of
      the administrative environment is one predicate for `A` and `intact` (Task 8a): the code with the needed
      digest and a Python of the exact version; only the authority of both values differs —
      the mark before the registration, the record after it (rev 8, r10, r11);
    - `S: bool` — `staging/<id>/tree` exists.
  - `settle(layout, release_id) -> None` — item 1 of the loop of §3.3 (rev 8, r5): `sync_dir` for
    every path of `settle_paths(layout, release_id)`; an absent one is skipped. It does not touch the content
    of the trees. `settle_paths` maps the names of `settle_dirs()` from
    `install_table.py` to `Layout` paths with the dictionary `SETTLE_PATHS` whose keys are exactly `DIRS`
    (rev 8, r10); first `quarantine` → `quarantine` (`SETTLE_FIRST`, rev 8 r12: a process
    interrupted between the `rename` into the quarantine and its `sync_dir` leaves both directories
    unsettled; had `settle` settled the parent before the quarantine, an OS crash would lose
    the tree in both), then `install` → `install_dir`, `accept` → `marks_dir`, `etc_df` → `etc`,
    `opt_df` → `opt`, `releases` → `releases`, `release_root` → the root `releases/<id>`
    (only if it belongs to root), `staging` → `staging` and `staging_dir(id)`, `admin` → `admin`,
    `admin_python` → `admin_python`, `opt_bin` → `bin_dir`, `local_bin` → `layout.local_bin`
    (only with `local_bin_trusted(layout)` — the same definition as that of the condition
    `local_bin=trusted`, R33.F23), `home_parent` → `build_home.parent`. There is no manual list
    of directories in `accept.py`.
  - `acquire_paths(layout, pending_id: str | None) -> tuple[Path, ...]` — the mapping of
    `acquire_dirs()` by the same rules, `layout.quarantine` first (as in `settle_paths`);
    with `pending_id is None` the id-dependent paths (the root
    `releases/<id>`, `staging_dir(id)`) are not included.
  - `settle_on_acquire(layout) -> None` — §3.3 "Settling at lock acquisition" (rev 8,
    r6). The caller holds `writer_lock`. The order: `sync_dir(install_dir)` → the id from
    `pending.toml` (present) → `sync_dir` of every path of `acquire_paths(layout, id)`;
    an absent one is skipped. It is called by: the entry file in the mode `writer` (its own stdlib copy, Task
    8a) and `main` in the mode `bootstrap` (Task 9) — before the snapshot, `recover_pending` and
    `create_build_user`. Nobody else; `drive` settles its own through `settle`. A broken
    `pending.toml` or id — only the id-independent paths, without a refusal (R33.F33); `install_dir`
    is settled once.
  - `read_facts(layout, release_id, *, install_digest: str, build_uid: int,
    launcher_ready: Callable[[], bool], admin_ready: AdminReady) -> Facts`. Both predicates
    of Task 8a are parameters (R33.F5): `AdminReady` is a protocol with its signature `(layout, id, *,
    expected_admin_digest, expected_python) -> bool`; Task 9 binds `df.admin`, the tests
    of Task 7 — a stub. `cur` — `readlink(current) == "releases/<id>"`; `current` is not
    a link, a broken `releases.toml` or an `OSError` at the digest of the tree — `StepFailed("facts")`
    (without a cleanup); a `TreeError` of the digest — "not equal". The registry record — `registry_entry(layout,
    id)` (the same reader for the condition `not reg` and for the check of `cleanup`). The version of
    the administrative Python
    is taken by `read_facts` from the same place as the digest: `mark.admin_python` for `A`, the `admin_python`
    of the registry record for `intact` (rev 8, r11) — neither the profile nor the manifest is read.
  - In `df/install_table.py` — **the data of the table of §3.3, the single source of the rules** (rev 8,
    r4): `DOMAINS: Mapping[str, tuple[object, ...]]`; `Cube = Mapping[str, frozenset[object]]`
    (an absent key — any value); `Row(phase: str, cubes: tuple[Cube, ...], action:
    str, post: tuple[str, ...])` (`post` — in the order of the table: the rendering is byte for byte, R33.F2);
    `ROWS: tuple[Row, ...]`; `UNKNOWN_ROW = Row("unknown", (), "cleanup", ("none",))` and
    `row_of(phase) -> Row` (R33.F9). The values are ported during the implementation
    from `r18-local-check/table.py` (a development artifact; the runtime does not refer to it). For
    `damaged` the action is `"stop"`, for `committed` — `""`. In the same place — **the durability
    sources** (rev 8, r5): `DIRS: Mapping[str, str]` (a name → the text for the spec),
    `FACT_SOURCES: Mapping[str, tuple[str, ...]]` (the key is every key of `DOMAINS`),
    `settle_dirs() -> tuple[str, ...]` — the union in the order of `DIRS`; **the protocols
    of the primitives** (rev 8, r7): `PROTOCOLS: Mapping[str, tuple[tuple[str, str, str], ...]]` —
    the steps `(op, arg, text)`, `op ∈ {"change", "sync_dir", "sync_tree", "process", "builder"}` —
    exactly the keys of `OPS` (`builder` is a launch of the cleaner as `df-build`, rev 8 r12); `SYNC_OPS = ("sync_dir", "sync_tree")` — the only selection of
    syncs (rev 8, r11: not "everything except `change`"); `arg` for `sync_dir` is a `DIRS` name,
    `NON_FACT_DIRS` (`quarantine`) or `"parent"`; a primitive with different outcomes has
    variants `{variant: steps}` (`cleanup_tree`, `seal`, `cleanup_build_home`) with the selection
    condition of each `VARIANT_WHEN: Mapping[str, Mapping[str, str]]`; the model executes every
    variant except `NOT_MODELED: Mapping[tuple[str, str], str]` (a variant → the reason), and
    verifies that it has executed them all (rev 8, r12); `SETTLE_FIRST = ("quarantine",)`;
    `render_protocols() -> str` — the table of §3.3
    "Primitive protocols" between `<!-- install-protocols:begin -->` and `<!--
    install-protocols:end -->`; **the routes** (rev 8, r8): `ROUTES: Mapping[str,
    tuple[tuple[str | None, str, str], ...]]` — the steps `(guard, call, target)`,
    `GUARD_NAMES: frozenset[str]`, `REQUIRES: Mapping[str, str]`, `render_routes() -> str`
    — §3.3 "Routes" between `<!-- install-routes:begin -->` and `<!-- install-routes:end -->`;
    **the leaves** (rev 8, r9): `CALL_KINDS: Mapping[str, str]`, `CALLS: Mapping[str, tuple[str,
    str]]` (a leaf without a protocol → the kind, the effects), `WRAPS: Mapping[str, str]` (a wrapper → its
    protocol), `ABSENT_OK: Mapping[str, str]`, `GUARD_SOURCES: Mapping[str, tuple[str,
    ...]]`, `route_leaves() -> list[str]`, `check_data() -> None` (at import: every
    leaf has exactly one of a protocol and a kind; the sources of every condition ⊆ `settle_dirs()`;
    as built (7-A): every readiness fact `ADMIN_READY_FACTS = ("A", "intact")` has
    all of `ADMIN_READY_DIRS = ("admin", "admin_python")` among its sources, `CLEANUP_OUTCOME`
    is the outcome of `cleanup_tree` by variant; the key `fact_sources` is for the twins);
    **the effects** (rev 8, r10, r11): `leaf_variants(name: str) -> dict[str | None,
    tuple[str, ...]]` — the expected event sequences of a leaf by variants (`None` is
    the only one for a leaf without variants), `leaf_effects(name)` — the same for a leaf without
    variants, `sync_steps() -> list[tuple[str, str | None, int, str]]` — the `SYNC_OPS` steps
    (protocol, variant, index, argument) of all variants that the model executes;
    `SYNC_PARENTS: Mapping[str, tuple[str, ...]]` — the parents with which the protocol is
    called (the model checks against the calls), `sync_twin_cases() -> list[tuple]` — the cases
    `(protocol, variant, step[, parent])`, `SYNC_NEEDED: frozenset[tuple]` — the cases with
    a counterexample (rev 8, r13); `cleanup_tree_variant(obj, cleaner, rmdir, label) -> str`
    and `CLEANUP_TREE_CASES` — the selection of the cleanup variant as a function and all its inputs (the twins `twins.py` and `test_crash_matrix_protocol_twins`); every
    sequence (the steps of a protocol: a change — its kind,
    `sync_dir(<a DIRS name | parent>)`, `sync_tree(<object>)`, `process(df-build)`; the kind
    `builder` — `run_as(df-build)+`, `process` — `process(df-build)`, `check` — empty),
    `unfold_route(name) -> list[tuple[tuple[str, ...], str, str]]` — the full expansion of
    a route (the nested routes are substituted, a step has all its conditions),
    `render_route_calls() -> str` — the table of Task 9.
    The values are from `r18-local-check/table.py`; `ACCOUNT_SOURCES:
    Mapping[str, tuple[str, ...]]` (`account-intent` → `install`, `account-home` →
    `home_parent`, rev 8 r6) and `acquire_dirs() -> tuple[str, ...]` — the union of
    `FACT_SOURCES` and `ACCOUNT_SOURCES` in the order of `DIRS`; `render_settle() -> str` — the table of
    §3.3 item 1 (the column "When") between `<!-- install-settle:begin -->` and `<!--
    install-settle:end -->`.
  - `overlaps(rows) -> list[tuple[str, str]]` — the pairs of rows with intersecting cubes (exactly,
    by sets of values); `render_table() -> str` — the table of §3.3 in Markdown, byte for byte as
    in the spec between `<!-- install-table:begin -->` and `<!-- install-table:end -->`.
  - `classify(f: Mapping[str, object]) -> str` (as built: in `install_table`;
    `accept.classify(facts: Facts)` passes `Facts.table()` — exactly the keys of `DOMAINS`) —
    the phase of the only row of which at least one cube contains
    the point `f`; none — `"unknown"`; more than one — `AssertionError` (a program error,
    caught by the test `test_rows_disjoint_by_cubes`). There is no order of rows and no "largest
    matching" one.
  - `drive(layout, release_id, *, actions: Mapping[str, Callable[[Facts], None]], read:
    Callable[[], Facts], journal: Path, run_id: str, max_iter: int = 40) -> None` — the loop of
    §3.3: `settle` → `read()` → `classify` → `committed` — return; `damaged` —
    `StepFailed("damaged", …)`; otherwise `journal_event(start)` → `actions[row.action](facts)` →
    `settle` → the new phase ∈ `row.post`, otherwise `StepFailed(row.action, "<was> → <became>")` →
    `journal_event(done)`. `max_iter` is exhausted — `StepFailed("drive", "no progress in <max_iter> iterations")`.
    `drive` is the only executor of the intake actions. As built: `unknown` is
    the row `UNKNOWN_ROW` (the action `cleanup`, R33.F9); any refusal (an action, `settle`,
    reading the facts, a phase outside `post`, `damaged`, no progress) is written by
    `journal_event(failed)` and raised further (R33.F29); `max_iter < 0` — `ValueError`;
    no more than `max_iter` actions, then the last classification; on exit (success or
    refusal) — one line `sync-note` with the `st_dev` from `fsutil.sync_notes()`, if the set is not
    empty (R33.F10).
  - **The actions are executors of routes** (rev 8, r8, §3.3 "Routes"). `run_route(layout,
    id, name: str, *, calls: Mapping[str, Callable[[str], None]], python_key: str | None =
    None, build_uid: int | None = None) -> None` (`df/routes.py`, R35) — the only
    interpreter of `ROUTES[name]`: for every step `(guard, call, target)` — if there is a `guard` and
    `route_guard(layout, id, guard)` is false, the step is skipped; otherwise
    `calls[implementation(call, target)](target)` (a `WRAPS` wrapper — by the target from `TARGETS`,
    R33.F7), and a nested route — recursively. The route `cleanup` reads the registry before the first step
    (`ENTRY_CHECKS`): the id is written — `StepFailed("cleanup")` (R33.F13).
    `route_guard(layout, id, guard: str, *, python_key: str | None = None, build_uid: int |
    None = None) -> bool` — an `lstat` of the name through the descriptor of a parent belonging to root
    (`releases/`, `staging/`,
    `staging/<id>`, `admin/`, `admin-python/`, `accept/`; `not reg` — the registry record under
    the lock; `local_bin=trusted` — `local_bin_trusted(layout)`, R33.F23); the object is not
    opened. `r=builder` — a directory with the owner `build_uid`, another owner —
    `StepFailed("route")`; `py=absent` — `admin-python/<python_key>` (`python_key` is
    `build.python_key(profile.python, platform)`, R33.F6; without the key — a program error);
    no parent — no name either; the parent is a link, not a directory or not root's —
    `StepFailed("route")`. **The implementations of the calls are leaves** (rev 8, r9, §3.3 "Route
    leaves"): none calls another implementation from `calls` or makes changes outside the steps of its own
    protocol; the kind `check` — not a single `fsutil` event and not a single `run_as`; `builder` —
    only `run_as("df-build", …)` over the objects from `CALLS`; an absent object is a success
    only for `ABSENT_OK`. **The effects of every implementation** (rev 8, r10) are the line "Effects:"
    of its contract; the transitive expansion through the helper functions (`receive_tree`,
    `SpawnedProducer.end`) equals `leaf_effects(leaf)` — the order, the multiplicity and the objects; a
    primitive with variants has a line "Effects (`variant`):" for every variant, equal to
    `leaf_variants(leaf)[variant]` (rev 8, r11); a sync in the prose of a contract is always
    a call, there are no exceptions for it; every sync has one owner (checked by
    `r18-local-check/check_plan.py`). No action contains a call chain of its own: the route `build-dir`,
    the route `build`, the route `seal`, the route `copy`, the route `copy-partial`, the route
    `verify`, the route `admin`, the route `register`, the route `activate`, the route `launcher`,
    the route `commit-config`, the route `cleanup` (and the nested route `cleanup_staging`) are
    rows of the table; the rollback is the route `rollback` (Task 9). Every action first of all
    verifies that the `classify` of fresh facts is its row, otherwise `StepFailed(<action>, "not
    in its phase")`: `route_action(layout, id, action, *, calls, python_key, build_uid) ->
    Callable[[Facts], None]` (R33.F14) — the check, then `run_route`; Task 9 maps every
    `Row.action` to it. The implementations of the calls (`calls`):
    - `prepare_dir(layout, id)` — the protocol `prepare_dir` (rev 8, r8): `os.mkdir(id, 0o700,
      dir_fd=<releases>)`, `fd = os.open(id, O_RDONLY|O_DIRECTORY|O_NOFOLLOW,
      dir_fd=<releases>)` — the directory is still root's and empty; `fault_point("created")`;
      `os.fchown(fd, uid, gid)` — the transfer, `fault_point("chown")`; `sync_dir(fd)`,
      `os.close(fd)`; `sync_dir(<releases>)`. After `fchown` the path `releases/<id>` is not
      opened (§3.8). As built: `uid`/`gid` come from the record of `df-build` in
      `accounts.toml` (`load_accounts`, the state `ready`, otherwise `StepFailed("build-dir")`
      before any change); the mode `0700` is set by `os.fchmod(fd, 0o700)` before the `fault_point` (it does not
      depend on umask, not an event); no `releases/` — `StepFailed`, the directory is not created
      (R33.F31). Effects: `created` → `chown` → `sync_dir(release_root)` →
      `sync_dir(releases)`;
    - `run_build` (Task 6, `runner=plat.run_as`) and `write_mark` by the target of the step (`TARGETS`):
      `built` — `boot_id()` and the version of `uv` from `run_build`; `copied` — the digest of the copy;
      `max(stage, verified)` leaves a higher mark as is (`admin` with the former
      `admin_digest`/`admin_python`); `admin` — `tree_digest(admin_dir(id),
      exclude=frozenset())` (R33.F25) and `Profile.python`. The values of the previous step
      of the route go through `RouteContext` and are taken once;
    - `verify_chmod(layout, id) -> None` — the protocol `verify_chmod`: an `fstatat` of the name through
      the descriptor of `releases/` — a directory of root, not a link; `open(O_RDONLY|O_DIRECTORY|
      O_NOFOLLOW, dir_fd)` and the same `st_dev`/`st_ino`; `os.fchmod(fd, 0o755)`,
      `fault_point("chmod")`, `sync_dir` of the root. As built: `os.chmod(…, dir_fd=…,
      follow_symlinks=False)` is not supported on Linux before Python 3.13, and the root is opened
      for the sync anyway; a link is not dereferenced, only a directory of root
      is opened. Effects: `chmod` → `sync_dir(release_root)`;
    - `seal(layout, id)` — the protocol `seal` with variants (rev 8, r12): the variant `new` — there is no
      `staging/<id>`: `mkdir staging/<id>` root `0711`, `fault_point("created")`; the variant
      `reuse` — there is an empty `staging/<id>` (a retry after a crash past `mkdir`): `mkdir` is not
      called. Then in both `os.rename(releases/<id>, staging/<id>/tree)`; `sync_dir`
      for `releases/`, `staging/`, `staging/<id>/`. The processes of `df-build` are terminated by the previous
      step of the route `seal`. The last `sync_dir(staging)` is both directories `staging/` and
      `staging/<id>/`. As built: both variants set `0711` on the container (`fchmod`, not
      an event: a crash between `mkdir` and `fchmod` under umask 077 will not leave `0700`); `reuse`
      requires an empty container of root (otherwise `StepFailed("seal")`, the container is not changed);
      the container is opened after an `fstatat` with `O_NOFOLLOW` and the same `st_dev`/`st_ino`,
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
        the producer,
        the partial copy and both syncs of the protocol `accept_copy` are the concern of `receive_tree`
        (Task 3, item 5); the caller makes no syncs of its own (rev 8, r10);
      - a refusal of the stream (`TreeError`) — `StepFailed("copy", "<error>; stderr: <the last 4096
        bytes of tar's stderr>")`; the partial copy remains until the route `copy-partial`;
      - `release_digest` (`df/digest.py`) = `tree_digest(…, exclude={"release.json"})` —
        the same call for the `tree_digest` check of the route `verify` and for `read_facts` (the mark
        `copied` and the registry record).
        It returns the digest. Together — the protocol
        `accept_copy`. Effects: `receive_tree()` → `tree_digest()`;
    - `remove_own_tree`, `cleanup_tree` (with `quarantine_label=id`), `remove_empty_dir`,
      `drop_mark` — for the steps of the routes `cleanup` and `cleanup_staging`. `cleanup` with an record of
      the id in `releases.toml` — `StepFailed` before the first step (it never removes
      what is registered). As built (R33.F13): both the entry of the route `cleanup`
      and the wrapper `remove_own_tree` for `releases/<id>` and `admin/<id>` check — a rollback outside `drive`
      does not touch what is written either; the outcome `"failed"` of `cleanup_tree` — `StepFailed("cleanup")`.
      Processes left by the step `reap_user_processes` of the route `seal` are a warning in
      the journal, the intake continues (R33.F28). A `TreeError` of the wrappers `remove_own_tree` and
      `remove_empty_dir` goes without the name of the step (outside `drive` the name is given by Task 9).
  - `acceptance_calls(layout, id, *, install, profile, platform, plan, limits, refs,
    journal, run_id, python_key) -> dict[str, Call]` (`df/routes.py`, R33.F7) —
    the implementations of the calls of Task 7 (the leaves and the wrappers `write_mark`, `drop_mark`) over a shared
    `RouteContext` (the version of `uv` from `run_build`, the digest of the copy from `accept_copy`).
    `TARGETS: Mapping[str, Target]` — every target text of `ROUTES` → the object and the wrapper
    (`implementation(call, target)`; an unknown text — `KeyError`, a check at import).
    `LATER_LEAVES: Mapping[str, str]` — a leaf → the owning task: `distribution_problems` —
    7a (as built: moved into `acceptance_calls`, R36/F2); `static_problems`,
    `transfer_check` — 8 (as built: moved into `acceptance_calls`, R40/F6);
    `install_admin_python`, `install_admin`,
    `link_command` — 8a; `activate`, `write_release_json`, `register` and `write_atomic`
    without a wrapper — 9. The keys of `acceptance_calls` and `LATER_LEAVES` together are exactly
    `route_leaves()` and `WRAPS`. `python_key` is the same one that the caller passes to
    `run_route`/`route_action`.
  - `fetch_reference(pin: RepoPin, dest: Path, *, git: Path, layout: Layout) -> Path` —
    root's trusted checkout; `dest` is a direct child of `layout.verify_dir`, which already exists
    as a real directory (it is not created, R33.F31); a former `dest` (a retry) is removed
    (R33.F34):
    - `git init --template=` / `fetch --depth=1` / `rev-parse FETCH_HEAD` (= `pin.sha`) /
      `archive -o` — the argv of the build (`git_fetch_argv`, `git_rev_parse_argv`,
      `git_archive_argv`, Task 6) with its `GIT_ISOLATION` (`GIT_CONFIG_NOSYSTEM=1`,
      `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_TERMINAL_PROMPT=0`, `GIT_ATTR_NOSYSTEM=1`) and
      fresh empty `HOME`, `XDG_CONFIG_HOME` (R33.F12);
    - the unpacking — `tarfile` with `filter="data"` (this is an archive created by root from its own
      checkout, not the builder's stream).

    The code from the checkout is not executed. The checkout is the only source for the check of the sources, for
    the lock files (Task 7a) and for the administrative code (Task 8a). The checkouts are obtained by Task 9
    before `drive`; the leaf `verify_sources` only compares (R33.F34).
  - `verify_sources(release_dir: Path, profile: Profile, refs: Mapping[str, Path]) ->
    dict[str, str]` — `tree_digest(release_dir/src/<r>) == tree_digest(refs[r])`, both
    sides with `exclude=frozenset()` (R33.F25); a divergence — `StepFailed("verify-sources")`
    with the name of the repo; it returns `{repo: "sha256:<hex>" of refs[r]/uv.lock}` (the format of
    `tree_digest`). Effects: none.
  - In `sources.py` — the canonical form of the source of §3.5, by kinds; in the same place
    `class UnsupportedLock(Exception)` (R33.F18):
    - `SourceId(kind: Literal["registry", "git", "directory"], url: str | None,
      subdirectory: str | None, commit: str | None, path: str | None, editable: bool |
      None)`;
    - `canonical_repo_url(url: str) -> str` — only `https`; the host in lower case; without
      a query, a fragment, a trailing `/` and `.git`. Anything else — `TreeError`;
    - `source_from_lock(source: Mapping[str, str], *, root_dir: Path) -> SourceId`:
      - `git`: the fragment is the commit (40 hex, otherwise a refusal); the query is parsed by
        `urllib.parse.parse_qsl(strict_parsing=True)`; `subdirectory` is percent-decoded;
        `rev`/`tag`/`branch` are discarded; another key or a repeated key — `UnsupportedLock`;
      - `editable == "."` or `directory == "."` → `SourceId("directory", path=str(root_dir),
        editable=False)`; another `editable`/`directory`/`path` — `UnsupportedLock`;
      - `registry` → `SourceId("registry", url=<the index>)`;
    - `source_from_direct_url(data: Mapping[str, object] | None) -> SourceId`:
      - no file → `registry` with `url=None`;
      - `vcs_info.vcs == "git"` → `url` through `canonical_repo_url`, the field `subdirectory` (absent —
        `None`), `commit_id`;
      - `dir_info` → `url` must be `file:` without a host or with `localhost`; the path —
        `urllib.parse.unquote`, without `.`/`..`/`//`; `editable = dir_info.get("editable",
        False)`;
      - anything else, `archive_info` or a missing field — `TreeError`.
  - `InstalledDist(name: str, version: str, source: SourceId)`;
    `installed_distributions(venv: Path) -> list[InstalledDist]` — the `METADATA` (`Name`,
    `Version`) and the `direct_url.json` of every `*.dist-info` of the final copy through
    `source_from_direct_url`. Only reading of data. As built (`df/inputs.py`): `Name`
    is normalized by PEP 503 (7a compares normalized names on both sides);
    only real directories are walked (`lstat`), the only admissible link is
    `lib64 -> lib` with a real `lib`; the names are compared through `casefold`, a name that matched
    only after it, or two that matched — `TreeError`; the files are read by `open_regular` with
    a size limit; `*.egg-info`, `*.egg`, `*.egg-link` — `TreeError` (uv does not
    create them); no environment or `site-packages` — `TreeError`.
  - `pth_problems(venv: Path) -> list[str]` — a `.pth` in `site-packages`, other than
    `_virtualenv.pth` with the content exactly `import _virtualenv`, is a problem. The walk is the same
    as that of `installed_distributions`; an untrusted walk — `TreeError`, not "no problems".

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
ROW_EXAMPLES = [...]   # a point for every cube of every row + points outside the table → unknown
@pytest.mark.parametrize("facts,phase", ROW_EXAMPLES)
def test_classify_rows(facts, phase): assert classify(facts) == phase
@pytest.mark.parametrize("phase", [r.phase for r in ROWS if r.action not in ("", "stop")])
def test_drive_calls_row_action_and_checks_post(fake_layout, phase): ...
    # the facts of the row → exactly the action of the row is called; a substituted action that gives a phase outside
    # post → StepFailed with both phases
def test_action_refuses_outside_its_phase(fake_layout): ...
    # seal at building (a non-empty builder's tree, no mark) → StepFailed, staging is not created
def test_building_cleans_then_rebuilds(fake_layout): ...       # building → cleanup → none → build-dir …
def test_partial_copy_removes_then_copies(fake_layout): ...    # not "copy is already done"
def test_drive_settles_before_classify(monkeypatch, fake_layout): ...  # the order: settle → read
def test_spec_route_table_is_rendering_of_data():
    spec = Path("docs/superpowers/specs/2026-10-13-df-installer-design.md").read_text()
    assert block(spec, "install-routes") == render_routes()
@pytest.mark.parametrize("name", list(ROUTES))
def test_routes_match_table(monkeypatch, fake_layout, name): ...
    # S1-R8-N1, S1-R9-N1: the real implementations of calls; the fsutil events are recorded
    # (fault_point, sync_dir, sync_tree) and the run_as/spawn_as launches. For EVERY combination
    # of the values of the route conditions (prepared objects in fake_layout) the events == the expansion of
    # ROUTES[name] down to the steps of PROTOCOLS (WRAPS — as their protocol; for a primitive with variants —
    # the leaf_variants of the variant that the setup sets, S1-R11-N1); a leaf of the kind check — not
    # a single event or launch; builder — only run_as("df-build", …). The comparison is of
    # sequences: the order, the multiplicity and the objects (S1-R10-N1), without collapsing
    # repetitions. Substituting a whole function is not admitted. The twins fail: a rollback bypassing
    # cleanup_staging; an extra sync_dir(releases) in accept_copy; cleanup without the second
    # remove_own_tree; remove_own_tree with a wrong target; a removed condition of a step.
    # R33.F3: the LATER_LEAVES leaves (7a/8/8a/9) are stubs from leaf_variants; the twins
    # "install_admin with a hidden write_mark" and "transfer_check with a hidden cleanup of
    # build_home" are in Tasks 8a and 8; Task 9 repeats the test with all real calls
def test_accept_copy_events_exact(monkeypatch, fake_layout): ...
    # S1-R10-N1: the real accept_copy → receive_tree → SpawnedProducer.end: the events ==
    # leaf_effects("accept_copy") — created, process(df-build), created,
    # sync_tree(releases/<id>), sync_dir(releases) exactly once; on a refusal of the stream —
    # created, process(df-build), TreeError, the partial copy is in place
def test_cleanup_removes_both_trees_in_route_order(monkeypatch, fake_layout): ...
    # S1-R10-N1: unregistered releases/<id> (root) and admin/<id> exist at the same time →
    # the events == unfold_route("cleanup") for these conditions: remove_own_tree(releases/<id>),
    # then remove_own_tree(admin/<id>); both trees are removed
def test_route_leaves_have_one_kind(): ...
    # check_data(): every leaf is exactly a protocol or a CALLS kind; ABSENT_OK ⊆ PROTOCOLS;
    # the op of every step ∈ OPS; for a protocol with variants the condition of every variant is
    # VARIANT_WHEN, the keys of NOT_MODELED are existing variants (S1-R11-N1, S1-R12-N1); for
    # ABSENT_OK the variant absent is without changes and syncs of root;
    # the GUARD_SOURCES of every condition ⊆ settle_dirs(); the twin without admin_python in A fails
def test_plan_route_calls_is_rendering_of_data(): ...
    # R33.F4: the block install-route-calls of the plan (Task 9) == render_route_calls();
    # test_action_table_is_route_unfolding (install_calls, docstring) is in Task 9
@pytest.mark.parametrize("guard", sorted(GUARD_NAMES - {"not reg", "local_bin=trusted"}))
def test_route_guard_uses_lstat_via_parent_fd(monkeypatch, fake_layout, guard): ...
    # os substituted: not a single open/opendir of the object, only fstatat through the parent's descriptor;
    # R33.F15: not reg (only releases.toml) and local_bin=trusted (one call of the policy) are
    # separate tests
@pytest.mark.parametrize("stop", ["created", "chown"])
def test_prepare_dir_transfers_by_fd(monkeypatch, fake_layout, stop): ...
    # S1-R8-N2: open before fchown, fchown/fsync/close by the descriptor; after fchown not a single
    # open of the path releases/<id>; a stop at the point stop → a retry: a root-empty directory —
    # unknown → remove_own_tree; a handed-over one — prepared
def test_spec_protocol_table_is_rendering_of_data():
    spec = Path("docs/superpowers/specs/2026-10-13-df-installer-design.md").read_text()
    assert block(spec, "install-protocols") == render_protocols()
@pytest.mark.parametrize("name,variant", [(n, v) for n in PROTOCOLS
                                          for v in leaf_variants(n)])
def test_primitive_protocols_match_table(monkeypatch, fake_layout, name, variant): ...
    # S1-R7-N1, S1-R11-N4: the substitution of fsutil and of the lower operations records the events of the real
    # primitive in the variant variant (the setup of fake_layout sets the outcome): fault_point →
    # the kind of the change, sync_dir(path) → sync_dir(a DIRS name | NON_FACT_DIRS | parent — the same
    # rules as settle_paths), sync_tree → sync_tree(object), the termination of the
    # df-build processes (SpawnedProducer.end) → process(df-build), run_as launches as df-build
    # in a row → run_as(df-build)+ (S1-R12-N1). The sequence ==
    # leaf_variants(name)[variant]; the kinds of events are exactly OPS; an extra, a missing or
    # a reordered step fails
def test_settle_on_acquire_syncs_acquire_paths(monkeypatch, fake_layout): ...
    # sync_dir substituted: install_dir first, then exactly acquire_paths(layout, pending id);
    # without pending.toml — without the id-dependent paths; home_parent is included (S1-R6-N1)
def test_acquire_dirs_cover_table_and_account(): ...
    # set(acquire_dirs()) == set(settle_dirs()) | {d for ds in ACCOUNT_SOURCES.values() for d in ds}
def test_no_progress_bounded(fake_layout): ...                 # the action changes nothing → StepFailed("drive"…) within max_iter
def test_mark_monotonic_and_drop(fake_layout): ...
def test_mark_of_other_config_ignored(fake_layout): ...
def test_built_mark_from_previous_boot_invalid(monkeypatch, fake_layout): ...  # → building
def test_root_mode_regressed_reverifies(fake_layout): ...   # stage=verified, the root 0700 → copied
def test_reverify_keeps_admin_mark(fake_layout): ...
    # stage=admin, the digest and admin are correct, the root 0700 → copied → verify → the mark remains
    # admin with the former admin_digest → admin-ready (S1-R4-N2); write_mark does not lower
def test_rollback_removes_unregistered_0755_tree(fake_layout): ...
    # an interruption after chmod 0755 in verify, then cleanup → remove_own_tree removes the tree
def test_registered_unhealthy_is_damaged(fake_layout): ...
    # reg, cur, L, but the digest of the tree ≠ the registry record's → damaged (not launched); the same on
    # a divergence of the mark from the record: the record is authoritative
def test_current_without_registration_is_damaged(fake_layout): ...
def test_every_fact_has_durability_sources():
    assert set(FACT_SOURCES) == set(DOMAINS)
    assert all(FACT_SOURCES[f] and set(FACT_SOURCES[f]) <= set(DIRS) for f in DOMAINS)
def test_spec_settle_table_is_rendering_of_data():
    assert block(spec, "install-settle") == render_settle()
def test_settle_paths_keys_are_dirs(fake_layout): ...
    # S1-R10-N2: set(SETTLE_PATHS) == set(DIRS); settle_paths and acquire_paths contain
    # layout.admin_python; the twin without admin_python fails
@pytest.mark.parametrize("python", ["present", "absent", "policy-fail", "other-version"])
@pytest.mark.parametrize("registered", [False, True])
def test_read_facts_admin_python_matches_model(fake_layout, python, registered): ...
    # S1-R11-N2: other-version — there are two administrative Pythons on disk (3.12.7 and 3.13.1),
    # the mark / the record names 3.13.1, and there is only 3.12.7 → A / intact are false; both
    # are there → true by the version of the mark / the record. R33.F8: activate and release.admin
    # are checked by Tasks 9, 12; an record without admin_python is a parsing ConfigError (Task 1)
    # S1-R10-N2: the expectations are a literal table in the test (the provenance is the facts of the model
    # r18, the test does not read it): Python is there → A (before the registration) / intact (after)
    # are true; absent or does not pass trusted_path_problems → false (verified → admin;
    # registered → damaged)
def test_settle_syncs_exactly_settle_paths(monkeypatch, fake_layout): ...
    # S1-R12: first — layout.quarantine (SETTLE_FIRST), then the paths of the facts
    # the set of sync_dir paths == settle_paths(layout, id) for the existing ones; among them etc,
    # bin_dir, admin, marks_dir (the forms r4 and r5); an absent staging_dir(id) is skipped
def test_builder_emptiness_decided_by_build_user(monkeypatch, fake_layout): ...
    # a run_as stub: the output "x" → b-full; "" → b-empty; the code 1 / a timeout → b-full;
    # root does not call os.listdir/scandir for releases/<id>
def test_admin_tree_lost_falls_back_to_verified(fake_layout): ...
def test_empty_prepared_dir_is_prepared_not_building(fake_layout): ...
def test_tar_failure_refuses_and_keeps_partial_for_route(fake_layout): ...
    # tar refuses (an unreadable root-only file; bsdtar breaks the stream, GNU tar by the full
    # path — a non-zero code, 2) → StepFailed, the tail of stderr contains "tar"; the partial copy root 0700 is in
    # place, the producer is terminated (S1-R10-N3); a retry: partial-copy → the route
    # copy-partial removes the remainder and continues to copied; with euid 0 — a skip
    # (R33.F35, the root variant is Task 13); through drive — tests/df/test_scenarios.py
def test_registered_release_never_removed(fake_layout): ...       # cleanup with an record → StepFailed
def test_partial_tree_not_accepted_by_journal(fake_layout): ...   # the journal says "copy: done", no mark → not copied
def test_stray_tmp_before_registration_rebuilds(fake_layout): ...
    # R33.F24 (FM2): .release.json.*.tmp in releases/<id> before the registry record → full=0 →
    # unknown → cleanup → the build anew; neither registered nor damaged
def test_seal_syncs_three_dirs(monkeypatch, fake_layout): ...
@pytest.mark.parametrize("variant", ["new", "reuse"])
def test_seal_variant_events(monkeypatch, fake_layout, variant): ...
    # S1-R12-N1: reuse — an empty staging/<id> is prepared (an interruption right past mkdir):
    # the events == leaf_variants("seal")[variant], without a fictitious created; new — with it
def test_call_sites_match_signatures(fake_layout): ...
    # spawn_as, cleanup_tree, receive_tree are substituted by create_autospec(the real function):
    # a wrong call fails; argv[0] = install.approved_cli["tar"], env and cwd are given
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
    # the lock {"editable": "."} and {"url": "file:///…/src/devtools", "dir_info": {}}
@pytest.mark.parametrize("change", ["url", "subdirectory", "commit", "path",
                                    "editable-true", "unknown-query-key", "short-commit",
                                    "file-url-with-host", "non-root-directory"])
def test_source_negative_twins(change): ...   # every change → an inequality or a refusal
def test_foreign_pth_refused_virtualenv_pth_allowed(tmp_path): ...
```

`fake_layout` (`tests/df/conftest.py`, created in Task 7, R33.F19) works as the current
user: the `ROOT_UID` of the modules is the current uid, and `df-build` has a separate fictitious
`build_uid = os.getuid() + 100000` (R33.F1); the owners of its objects are kept by a virtual
map that `fsutil.owner_uid` reads (without it `b-empty` and `root-700` are indistinguishable).
`pwd.getpwnam("df-build")` is the current user (R33.F27); `sync_tree` is one event
without `sync_dir` (R33.F16). The scenarios through `drive` are `tests/df/test_scenarios.py`:
the real `read_facts`, `route_action`, `run_route`, `acceptance_calls`; the stubs are
`LATER_LEAVES` and `admin_ready`; a crash is an exception in `fault_point`. Only the lower
operations are substituted (rev 8, r10, S1-R10-N1), the composition of the leaves is real:
`os.fchown`/`os.chown` (recorded), the launch mechanism of `run_as`/`spawn_as` (`sudo`,
`setpriv`, `sandbox-exec` are not called; the command is executed as the current user,
`tar` is the local one), `pkill`/`ps` inside `reap_user_processes` (the launch is recorded as
`process(df-build)`). `cleanup_tree`, `cleanup_build_home`, `receive_tree`,
`SpawnedProducer.end` are real. Substituting a whole function — only in
`test_call_sites_match_signatures` (a check of signatures, not of events).


- [ ] **Step 2–4:** FAIL → implement → PASS
- [ ] **Step 5: Commit** `feat(df): install automaton driver, streamed acceptance, canonical sources`

### Task 7a: The expected set from the lock

As built (22.10): the preflight check `task-7a-preflight.md`, decisions R36–R39
(R36 — the findings F1 in the wording of addendum A2/A4, F2–F8, F10, N1–N5, A, B; R37 — F9 to
Task 14, closed by the owner's decision of 22.10 — see Task 14; R38 — three parts 7a-golden / 7a-impl / 7a-paper; R39 — the Linux reference in a local
podman container), the owner's decisions of 22.10 on `UV_NO_CONFIG` and on the layout of the environment
(spec §3.2, §3.4, §3.5).


**Files:**
- Create: `df/markers.py`, `df/lockset.py`
- Modify: `df/routes.py` (the leaf `distribution_problems` in `acceptance_calls`, R36/F2)
- Test: `tests/df/test_markers.py`, `tests/df/test_lockset.py`, `tests/df/test_routes.py`
  (the leaf tests), `tests/df/fixtures/locks/<member>.uv.lock` (the six members of `core`),
  `tests/df/fixtures/locks/<case>.<platform>.expected.json` (8 cases × 2 platforms),
  `tests/df/fixtures/locks/exclude-newer/`, `tests/df/fixtures/locks/stale/`,
  `tests/df/fixtures/locks/SOURCES.md`

**Interfaces:**
- Consumes: `PlatformName` (Task 5); `InstalledDist`, `installed_distributions`,
  `normalize_name` (Task 7, `df/inputs.py`); `SourceId`, `source_from_lock`,
  `UnsupportedLock` (Task 7, `df/sources.py`); `build_src_dir` (Task 6, `df/build.py`;
  checked against the history — introduced by the Task 6 fix e12864e).
- Produces:
  - `marker_env(platform: PlatformName, python: str) -> Mapping[str, str]` — the eight
    variables of §3.5. macOS: `sys_platform=darwin`, `platform_system=Darwin`,
    `platform_machine=arm64`. Linux: `linux`, `Linux`, `x86_64`. Common: `os_name=posix`,
    `implementation_name=cpython`, `platform_python_implementation=CPython`,
    `python_version=X.Y`, `python_full_version=X.Y.Z`.
  - `evaluate(marker: str, env: Mapping[str, str]) -> bool` — the grammar of §3.5; a marker
    is parsed **as a whole** before evaluation (an unsupported tail after `or`/`and` is a refusal, F5):
    - the comparisons `variable op 'string'` or `'string' op variable`;
    - `and`, `or` (`and` binds tighter), parentheses;
    - the Python variables — all six operators, tuples of integers with zero padding
      (`python_version == '3.12.0'` is true with `3.12`); a literal not of the form `N(.N)*` is a refusal;
      the string variables — only `==`/`!=` (F6).

    Anything else (`extra`, `group`, `platform_release`, `in`, `not`, `~=`, `===`, two variables or
    two strings, extra tokens, too deep a nesting) — `UnsupportedLock` with the text of
    the marker.
  - `ExpectedDist(name: str, version: str, source: SourceId)`; `name` is normalized by
    `normalize_name` (N1) — the same function as that of `installed_distributions`.
  - `LOCK_TOP_KEYS`, `LOCK_MANIFEST_KEYS` and `lock_layout_problems(data) -> list[str]` —
    **one** set of lock keys for the check of the header and for `uv_config_problems`
    (addendum A4): the top level — `version`, `revision`, `requires-python`,
    `resolution-markers`, `supported-markers`, `required-markers`, `manifest`, `package`;
    `[manifest]` — `constraints`, `overrides`, `excludes`, `build-constraints`; every key of
    `[options]` and any other key is a problem with its name.
  - `expected_distributions(lock: bytes, *, groups: tuple[str, ...], env: Mapping[str,
    str], root_dir: Path) -> frozenset[ExpectedDist]` — the algorithm of §3.5:
    - a UTF-8/TOML/nesting error — `UnsupportedLock` (N5);
    - the header: `version` and `revision` are the integers 1 and 3 (`true`, `3.0` — a refusal); the keys —
      `lock_layout_problems` is empty;
    - the keys of `[[package]]` are from the allowlist (`name`, `version`, `source`,
      `dependencies`, `optional-dependencies`, `dev-dependencies`, `sdist`, `wheels`,
      `metadata`, `resolution-markers`), the keys of a dependency record are `name`, `version`,
      `source`, `marker`, `extra`; anything else is a refusal with the name of the key;
    - the root is exactly one package with a `virtual`/`editable`/`directory` source equal to `"."`;
    - **before the walk** (F5, review M1) the whole lock is checked, reachable or not: the source of every
      package (`source_from_lock`), every marker, every record resolves into exactly one target
      and the target has every `extra` that the record requests — the refusal does not depend on the platform;
    - a breadth-first walk: the dependencies of the root and `dev-dependencies[g]` for every `g ∈ groups`;
      the names of the groups are compared normalized, as `--group` of `uv` does (`my_group` =
      `my-group`); an absent group — `UnsupportedLock`; the records of the groups are evaluated as
      dependencies (the marker, `extra`); the `extra`s of the root are not selected — the build does not pass `--extra`; the visit
      key is (package, extra) (F7);
    - the target — by the normalized `name` and the raw `version`/`source` of the record, before the projection
      (N2); zero or more than one candidate — `UnsupportedLock`;
    - one name twice in the result — `UnsupportedLock` (uv installs one distribution per name,
      review M5);
    - the source — `source_from_lock(source, root_dir=root_dir)`.

    A virtual root is not part of the result; an `editable`/`directory` root is
    (`--no-editable`). **The contract of `root_dir`** (the measurement of `uv` 0.11.23, 22.10, the table in
    `SOURCES.md`): `uv` writes into `direct_url.json` the `--project` path as given —
    normalizing only lexically (a trailing `/` and `..` are collapsed), links are not resolved.
    Therefore `root_dir` is exactly the `--project` path of the build (`build_src_dir`), absolute and without
    `..` (otherwise `ValueError`), and it is not resolved.
  - `distribution_problems(installed: Sequence[InstalledDist], expected:
    frozenset[ExpectedDist]) -> list[str]` — a comparison of the triples in both directions, a line per
    difference, sorted (N4): `"<name> <version>: declared X, expected Y"`, `"extra: …"`,
    `"missing: …"`; a name installed twice is a problem. `git` and `directory` — by all fields of
    `SourceId`; the `registry` of the expected side is projected into `SourceId("registry")` (`index:
    not declared`). Effects: none. **The named limitation** (the owner's decision of 22.10,
    addendum B) is the constant `DECLARED_LIMIT`: "distribution metadata agree with the lock
    (declared); this does not prove the absence of extra code or the origin of the release files".
  - `UV_PINNED_VERSION = "0.11.23"`, `UV_PROJECT_KEYS_0_11_23` — the allowlist of
    `[tool.uv]` (spec §3.2; all 11 keys are confirmed by the measurement of `uv` 0.11.23 — the table in
    `SOURCES.md`; `conflicts`, `workspace`, `managed`, `dependency-groups`,
    `build-backend` are deliberately not in it, addendum A2). The name of the constant carries the version:
    a change of `uv` forces a recheck of the list by a measurement.
  - `uv_config_problems(pyproject: bytes, uv_toml: bytes | None, lock: bytes) -> list[str]`
    — over the trusted checkout: `uv.toml` exists (`not None`) — a problem regardless of
    the content; a `[tool.uv]` key outside `UV_PROJECT_KEYS_0_11_23` — `pyproject.toml [tool.uv]
    <key>`; the lock — `lock_layout_problems` (`uv.lock [options] <key>`, `uv.lock [manifest]
    <key>`). An unreadable input is a problem line, not an exception. Effects: none. The consumer is
    Task 9, before the build.
  - `df/routes.py`: the leaf `distribution_problems` — in `acceptance_calls` next to
    `verify_sources`, the key is removed from `LATER_LEAVES` (R36/F2). For every repo of the profile:
    `installed_distributions(releases/<id>/venv/<r>)` against
    `expected_distributions(refs[r]/uv.lock, groups=pin.groups, env=marker_env(platform,
    profile.python), root_dir=build_src_dir(layout, id, r))`. The problems of all repos (including
    no checkout, `TreeError`, `UnsupportedLock`) — one `StepFailed("verify", …)` with
    `DECLARED_LIMIT` at the beginning. Success — `RouteContext.installed = {repo: [InstalledDist]}` and
    the journal event `distributions-note` with `DECLARED_LIMIT` (the form `<topic>-note`, like
    `sync-note`). `installed` is not taken by `_take`: the caller reads it after the route;
    for this `acceptance_calls(..., ctx: RouteContext | None = None)` accepts the context of
    the caller (Task 9).

- [x] **Step 1: Failing tests** (as built)


```python
def test_evaluate_macos_312(marker, expected): ...          # + F6: zero padding, the reverse form, the precedence
def test_unsupported_marker(marker): ...                    # + F5: "… or extra == 'x'", extra tokens
def test_deep_marker_nesting_is_refused(): ...              # review M9
@pytest.mark.parametrize("platform", ["macos-arm64", "linux-x86_64"])
@pytest.mark.parametrize("case,member", GOLDEN_CASES)      # 6 members + spec-runner.dev
def test_real_locks_match_golden(case, member, platform): ...  # + devtools.governance-conductor
    # expected_distributions == the reference through source_from_direct_url of the raw direct_url.json;
    # root_dir — from a field of the JSON (the argv of the capture), not from direct_url.json (F3); the reference as
    # InstalledDist → distribution_problems == []
def test_goldens_exercise_root_git_and_platform(): ...      # not empty: the root, git, Linux − macOS
def test_lock_refusals(case): ...   # every case — with its own reason: revision-4, version-2,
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
def test_root_dir_is_taken_as_spelled_not_resolved(tmp_path): ...   # a parent that is a link
def test_missing_and_extra_installed_both_reported(): ...
def test_git_commit_mismatch_reported_as_declared(): ...
@pytest.mark.parametrize("change", ["url", "subdirectory", "commit", "editable-true",
                                    "registry-has-direct-url"])
def test_source_identity_mismatch_reported(change): ...
def test_same_name_version_different_source_distinguished(): ...
def test_exclude_newer_fixture_two_problems(): ...   # pyproject [tool.uv] + uv.lock [options]
def test_stale_fixture_is_not_a_config_problem(): ...  # a stale lock is the business of --locked
def test_setting_keys_refused(key, line): ...   # compile-bytecode, exclude-newer, no-binary, …
def test_uv_toml_present_is_a_problem_whatever_it_holds(): ...
def test_lock_only_options_are_a_problem_per_key(): ...   # a CLI flag at uv lock
def test_lock_keys_shared_with_expected_distributions(case): ...
def test_devtools_own_pyproject_and_lock_pass(): ...
# tests/df/test_routes.py
def test_distribution_problems_leaf_accepts_and_keeps_installed(fl): ...
def test_distribution_problems_leaf_passes_groups_env_and_root_as_spelled(fl, tmp_path): ...  # review M2
def test_distribution_problems_root_is_the_builds_project_path(fl): ...  # == --project from build_commands
def test_distribution_problems_leaf_lists_every_repo(fl): ...
```

- [x] **Step 2: The references** (R38: the part 7a-golden; the provenance is `fixtures/locks/SOURCES.md`).
  For every member at its SHA (origin HEAD of 22.10, 40 hex; it has nothing to do with the future pins of `core`
  — those are checked by Task 14, F4) the build command with its environment
  (`UV_NO_CONFIG=1`, `UV_LINK_MODE=copy`,
  `UV_PYTHON_PREFERENCE=only-managed`, its own `UV_CACHE_DIR`) was executed from a `git archive` copy at the canonical path: `uv sync --locked
  --no-editable --no-default-groups --group … --project <root_dir> --python 3.12.13`,
  and the set of installed distributions was recorded with the raw `direct_url.json` and
  the `root_dir` from argv (F3):
  - macOS — on the developer's machine, `uv` 0.11.23;
  - Linux — **in a local disposable podman container** (`ubuntu:24.04` by digest,
    `linux/amd64`, uid 1000, `x86_64`/`linux` verified) instead of a one-off CI run (R39,
    review M7): the same fact of `uv` with the provenance by the digest of the image; Task 13 repeats the clean
    golden test on Linux in CI.

  The fixtures `exclude-newer/` (a real lock of `uv` 0.11.23 with `[options] exclude-newer`) and
  `stale/` (a stale lock without settings) distinguish an unsupported setting from
  a stale lock. The capture script is not shipped. The reference is a fact of `uv`, not the output of our
  algorithm.
- [x] **Step 3–5:** FAIL → implement → PASS
- [x] **Step 6: Commit** `feat(df): expected distribution set from uv.lock (restricted
  markers)`; then `test(df): uv.lock goldens and exclude-newer fixture for Task 7a`,
  `test(df): real-lock goldens, exclude-newer fixture, root path contract`,
  `fix(df): Task 7a review minors`, `docs(df): Task 7a as built; owner decisions on uv
  settings and sitecustomize/_pth`, `fix(df): Task 7a final review minors`.

### Task 8: The boundary of the execution chain, the entrypoint inventory and the move check

As built (22.10): the preflight check `task-8-preflight.md`, decision R40 (all
the Ruling rows F1–F20, N1–N5 are accepted as mandatory; where the Ruling changes the text of the brief —
the Ruling applies). The measurements — uv 0.11.23, macOS arm64, a realistic `core` release (§2
of the preflight check); Linux was not measured — the measurements are handed to Task 13.

**Files:**
- Create: `df/boundary.py`
- Modify: `df/digest.py` (`resolve_in_tree`, F3); `df/platform.py` (the public names
  `MACHO_MAGIC`, `ELF_MAGIC`, `dependency_problems`, `is_system_path` — renames
  only, F9/F10); `df/inputs.py` (the public names `select_names`, `read_capped` —
  renames only); `df/routes.py` (the leaves `static_problems` and `transfer_check` in
  `acceptance_calls`, `RouteContext.python_declared`, F6); `df/install_table.py` (the text of
  `CALLS["transfer_check"]`, re-rendered in the spec, F8)
- Test: `tests/df/test_boundary.py`, `tests/df/test_digest.py` (`resolve_in_tree`),
  `tests/df/test_routes.py` (the leaf tests and the twin)

**Interfaces:**
- Consumes: `linked_libraries`, `LibDeps`, `SYSTEM_LIB_DIRS`, `run_as`, `RunResult`,
  `BUILD_USER` (Task 5; `NO_NETWORK_PROFILE` is applied inside `run_as(..., network=False)`,
  N4); `check_links`, `resolve_in_tree`, `open_regular`, `canonical_root`, `check_name`
  (Task 3, `df/digest.py`); `pth_problems`, `select_names`, `read_capped` (Task 7,
  `df/inputs.py`); `PYTHON_TRIPLES` (Task 6).
- Produces:
  - `resolve_in_tree(tree, logical_root, path) -> PurePosixPath` (`df/digest.py`) — any
    path (absolute under the logical root or relative to the tree) is resolved
    component by component by the same lexical walk as `resolve_link_in_tree`; an escape, a dangling
    component, a non-directory in the middle, more than 40 hops — `TreeError`.
  - `expected_entrypoints(ref_dir: Path) -> frozenset[str]` — §3.4. `pyproject.toml` with
    a cap, `tomllib`. A package: `tool.uv.package` equals `true`, or it is not set and there is
    a `[build-system]`; a non-bool `package` — `ValueError`. For a package — the keys of
    `[project.scripts]` (`"scripts"` in `project.dynamic` — `ValueError`; a name unfit for
    a file — `TreeError`); `[project.gui-scripts]` is not included. Otherwise — the empty set.
  - `BinClass`, `classify_bin(path)` — the first 4 bytes: any of the 8 Mach-O magics
    (`MACHO_MAGIC`) or `ELF_MAGIC` → `native`; `#!` → `script`; anything else → `other`. The reading
    is through `open_regular`: a link or not a regular file — `TreeError` (F10).
  - `EnvPaths`, `env_paths(release_dir, repo)` — rule (b) and the allowed directories
    of the environment (F3, F4, F19): `venv/<r>/pyvenv.cfg` is mandatory, it is parsed as CPython does:
    the lines — by `\n` (one trailing `\r` is stripped), `key.strip().lower()`,
    `value.strip()`. getpath splits by `\n`, `site.py` — by `\r`/`\n`/`\r\n` and takes
    the last value, therefore a `\r` outside `\r\n` (review round 1, F1: it substituted
    `include-system-site-packages`), another line break of `str.splitlines` (`\v`, `\f`,
    `\x1c`–`\x1e`, `\x85`, U+2028/2029) and a control character other than `\t`/`\r`/`\n` are
    a refusal; after this the lines of both readers and ours coincide; exactly one `home` and one
    `include-system-site-packages` (getpath takes the first `home`, `site.py` — the last),
    the value `.lower() == "false"`; `home` is canonical, under the release and resolves inside
    the tree into `python/<key>/bin`, `<key>` = `cpython-3.X.Y-<triple>` with exactly one
    `lib/python3.X`; `venv/<r>/lib/python3.X/site-packages` are real directories. A refusal is
    a `TreeError` with the prefix `venv/<r>: `.
  - `script_heads(release_dir, repo) -> tuple[bytes, bytes]` — the two exact forms of uv (F1):
    `#!P\n` and `#!/bin/sh\n'''exec' 'P' "$0" "$@"\n' '''\n`, `P` = `release_dir/venv/<r>/bin/python`.
  - `static_problems(release_dir, platform, expected) -> list[str]` — data only,
    used by the intake **and** by `doctor`. Effects: none (`otool`/`readelf` — as root through
    `run_command`, not `run_as`). It never raises for a tree (F11): every refusal is
    a line `"<rel>: <reason>"`. The environments are exactly the keys of `expected`; anything extra in `venv/` is
    a problem. The checks:
    - **(a)** every executable regular file in `venv/<r>/bin`: `native` (checked by (c)) or
      `script` with one of the two heads of `script_heads` byte for byte (F1, F2: the interpreter is
      exactly the `bin/python` of its own environment); anything else is a refusal. Links in `bin` — only `python`,
      `python3`, `python3.X`, each resolves inside the tree into `python/<key>/bin/python3.X`
      (a regular `native`); no `python` — a refusal; another link — a refusal (F2);
    - **(b)** `env_paths` for every environment; any name `pyvenv.cfg` (by `casefold`) in
      `venv/<r>/bin` is a refusal: `site.py` reads it first (F4); all environments name one
      and the same `python/<key>`, the key has the platform triple (F19);
    - **(c)** every regular Mach-O/ELF of the release (F9): `LC_DYLD_ENVIRONMENT` — a refusal;
      a loader outside `SYSTEM_LIB_DIRS` — a refusal; every search path after the substitution of
      `@loader_path` / `$ORIGIN` / `${ORIGIN}` by its own directory is inside the tree (a directory) or
      under `SYSTEM_LIB_DIRS`; an empty one, another substitution, a relative one, anything else — a refusal;
      `@executable_path` — only for files in `python/<key>/bin`; a dependency `@rpath/x`
      is looked up by its own search paths; `@loader_path/x`, `$ORIGIN/x`, an absolute one inside
      the release — an existing regular file inside the tree; an ELF soname — its own paths, then
      `dependency_problems` (`LOADER_DIRS`); anything else — `dependency_problems`;
    - **(d)** `check_links(release_dir, release_dir)` is empty;
    - **(e)** every name of `expected[r]` — `select_names(bin, exact=name)` strictly (a match
      that holds only when case is ignored is a refusal, F12), a regular file with an execute bit, the class `script`;
    - **(f)** the `pth_problems` of every environment is empty (a `TreeError` of the walk is a line);
    - **(g)** the owner's decision of 22.10: `sitecustomize` (the `casefold` name equals
      `sitecustomize` or starts with `sitecustomize.`; only the top level of the directory) in
      the `site-packages` of the environment, `python/<key>/lib/python3.X` and its `lib-dynload`; any
      `*._pth` (`casefold`) in `venv/<r>/bin`, `python/<key>/bin`, `python/<key>/lib`;
      an existing `python/<key>/lib/python3XY.zip` (F5).
    - **(g), the class of startup files** (review round 1, F2): `STARTUP_FILES` is one table
      `StartupFile(where, name, reader, rule)` of all the paths that getpath and `site.py` of
      CPython 3.12 read at startup: `pyvenv.cfg` ×3 (`venv/<r>` — mandatory, (b); `venv/<r>/bin`
      and `python/<key>` — forbidden), `*._pth` at three places, `python3XY.zip` (only
      an absent one), at `home` = `python/<key>/bin` — `pybuilddir.txt`, `Modules`
      (`Setup.local`) and `lib` (the prefix search) are forbidden (the probes of 22.10: both build markers
      substitute `lib-dynload`/the zip even under `-I`, a `sitecustomize` from the substituted directory
      was executed), the landmarks `lib/python3.X/os.py` and `lib-dynload` are mandatory; `.pth` and
      `sitecustomize` — by a reference to the rules (f)/(g). The check goes by the table.
      `base_bin_names(minor)` is the allowlist of `python/<key>/bin` (the measurement of uv 0.11.23:
      `2to3`, `2to3-3.X`, `idle3`, `idle3.X`, `pip`, `pip3`, `pip3.X`, `pydoc3`, `pydoc3.X`,
      `python`, `python3`, `python3-config`, `python3.X`, `python3.X-config`); another name is
      a refusal. Outside the table the files of the interpreter are not checked (§3.5): (h) does not prove
      the absence of startup code in them.
    - **(g), the structural rule** (review round 2, N1–N3; the third finding of the class — the mechanism
      changes, not the list): `chain_dirs(env)` is an allowlist with the type (`file`/`dir`/`link`/
      `entry`) of every directory of the `search_up` chain of getpath from `home` to the root of the release:
      `python/<key>/bin` (14 names, `entry`), `python/<key>` (`bin`, `BUILD`, `include`,
      `lib`, `share`), `python/` (the key directory, the link to the minor → the key directory, `.lock`,
      `.temp`, `.gitignore`), the root (`src`, `venv`, `python`, `release.json`). Another name
      (including a case twin) or type is a refusal. The rows of the table for the walk:
      `python/lib`, `<release>/lib`, `python/<key>/lib/lib` (the known libpython). The landmarks
      `required` are checked by type through `lstat` (`os.py` — a file, `lib-dynload` —
      a directory, N2). `usercustomize` is a reference row to (b)/(h) (N3). Above the root of the release —
      directories of root (the premise of §3.10).
    - **(b)/(a), the pinned starts of the walks** (review round 3, N4/N5; the probes: the prefix — from
      the real directory of the base executable file, the exec_prefix — from the lexical
      directory of the target of `venv/<r>/bin/python`; with a copy both walks go from `home`):
      `venv/<r>/bin/python` is a link with the text exactly `<release>/python/<alias>/bin/python3.X`;
      `python3`, `python3.X` are links with the text `python`; a copy under any of the three names and
      another name `python*` (`casefold`) in `venv/<r>/bin` are a refusal (review round 3, N6); `home` is exactly
      `<release>/python/<alias>/bin`; the alias link has the text `<release>/python/<key>`.
      The check is by the text, not by the resolution (the measurement: `uv` writes the form with the alias).

    The named limitation (Task 7a, `DECLARED_LIMIT`): `installed_distributions` does not see code without
    distribution metadata; (a)–(g) do not close it, `RECORD` is not checked in v1.
  - `TransferResult(problems: list[str], python_declared: dict[str, str])`.
  - `transfer_check(release_dir, layout, *, user, expected) -> TransferResult` — §3.3 item 5;
    the kind `builder` (`CALLS`, F8): it removes nothing. Effects: `run_as(df-build)+`. All
    launches are `run_as(user, network=False, timeout=60)` with the environment exactly `HOME =
    layout.build_home`, `PATH = /usr/bin:/bin`, `LANG = C.UTF-8` and `cwd = build_home`
    (F16). One outcome rule: `launched=False` — "infrastructure: …", `timed_out`,
    `stdout_truncated`, a code ≠ 0 — a problem with the tail of stderr. First `find build_home
    -mindepth 1 -maxdepth 1 ( -name tmp -o -name cache ) -print`: a non-empty output —
    "build_home leftovers" and not a single launch further; any failure of `find` is an infrastructure
    problem. Then for every repo of `expected`:
    - **(h)** `venv/<r>/bin/python` without `-I` (but with `-P`) and with `-I`, `-c` prints
      `[sys.path, site.ENABLE_USER_SITE, sys.version]`; the answer is exactly such a list, otherwise
      a problem. `-P` (CPython ≥ 3.11) does not put the cwd (`build_home`, writable by `df-build`) into
      `sys.path`: otherwise a module from there (`json.py`) would forge the answer of the probe; the launch without `-I`
      still measures the behaviour of `pyvenv.cfg`/`site` (the security review of Task 8).
      An empty element of `sys.path` is a problem. Every element is absolute and resolves inside the tree into
      **its own** directories (g) of this repo (the `site-packages` of its own environment, the stdlib,
      `lib-dynload`; F13); the only exception is an absent `python3XY.zip` in
      `python/<key>/lib` (F5). An element on which the resolution raises (NUL,
      ENAMETOOLONG) is a problem line (review round 1, F3). `ENABLE_USER_SITE` is exactly `False`. The `sys.version` of both
      launches coincides and is recorded into `python_declared[r]`;
    - **(i)** every script of `expected[r]` is launched with `--help`, regardless of the kind of
      `shebang`: the code 0 within 60 s; stdout is not read.
  - `df/routes.py` (F6): the leaves `static_problems` and `transfer_check` are in `acceptance_calls`,
    the keys are removed from `LATER_LEAVES`. The expected inventory is `expected_entrypoints(refs[r])` for
    every repo of the profile (no checkout or an unreadable `pyproject.toml` is a problem).
    `static_problems` — the problems as one `StepFailed("verify", …)`; `transfer_check` — as
    `BUILD_USER`, the problems as one `StepFailed("verify", …)`, success —
    `RouteContext.python_declared = {repo: sys.version}` (it is not taken by `_take`, like
    `installed`; Task 9 reads it).

- [x] **Step 1: Failing tests** (as built)


```python
# tests/df/test_boundary.py — a synthetic layout by the measurement of uv 0.11.23: python/<key>,
# the uv link to the minor version, the venv through it, scripts with the exact heads;
# linked_libraries and run_as are stubs
def test_measured_layout_passes(tmp_path, deps): ...
def test_classify_bin(tmp_path): ...                         # all 8 Mach-O magics, ELF, #!, anything else
@pytest.mark.parametrize("shebang", ["#!/usr/bin/env python3", "#!/usr/local/bin/python3"])
def test_foreign_shebang_refused(tmp_path, deps, shebang): ...
def test_uv_trampoline_accepted(tmp_path, deps): ...         # the exact bytes of the measurement (F1)
def test_other_script_forms_refused(tmp_path, deps, head): ...  # dirname/realpath PBS,
    # /usr/bin/python3 in the trampoline, bin/python3, the python of another environment,
    # <release>/src/x/run.sh (F2), an extra argument
def test_native_without_shebang_accepted(tmp_path, deps): ...
def test_other_executable_refused(tmp_path, deps): ...
@pytest.mark.parametrize("name", ["python", "python3", "python3.12"])
def test_foreign_interpreter_link_refused(tmp_path, deps, name): ...   # F2
def test_stray_link_in_bin_refused(tmp_path, deps): ...
def test_missing_python_link_refused(tmp_path, deps): ...
def test_pyvenv_home_outside_refused(tmp_path, deps): ...
def test_pyvenv_home_must_be_canonical_python_bin(tmp_path, deps, home): ...  # ., //, lib, ..
@pytest.mark.parametrize("defect", ["missing", "no-home", "no-include-system-site-packages"])
def test_pyvenv_cfg_is_mandatory(tmp_path, deps, defect): ...   # (b) the owner's decision of 22.10
def test_pyvenv_system_site_value(tmp_path, deps, line, ok): ...  # False/false — yes; true/yes — no
def test_pyvenv_cfg_line_break_differential_refused(tmp_path, deps, joint): ...
    # "home = <inside>\x0bhome = /elsewhere", \f, \x1c–\x1e, \x85, U+2028/2029, NUL
def test_pyvenv_cfg_crlf_accepted(tmp_path, deps): ...
def test_pyvenv_cfg_lone_cr_refused(tmp_path, deps): ...   # review round 1, F1
def test_pyvenv_duplicate_key_refused(tmp_path, deps, key): ...
def test_pyvenv_cfg_in_bin_refused(tmp_path, deps, name): ...   # F4, and by casefold
def test_environments_on_different_pythons_refused(tmp_path, deps): ...   # F19
def test_python_of_another_platform_refused(tmp_path, deps): ...
def test_native_dep_outside_refused(tmp_path, deps): ...     # /opt/homebrew/lib/x.dylib
def test_rpath_origin_inside_accepted(tmp_path, deps): ...   # ELF $ORIGIN, the soname in .libs
def test_macho_rpath_and_loader_path_accepted(tmp_path, deps): ...
def test_executable_path_in_python_bin_accepted(tmp_path, deps): ...
def test_executable_path_outside_python_bin_refused(tmp_path, deps, libdeps): ...  # F9
def test_native_rules_refuse(tmp_path, deps, libdeps, needle): ...  # LC_DYLD_ENVIRONMENT,
    # a loader outside the system, a search path outside the release, an empty one, $LIB, a relative one,
    # @rpath not found, an escape through @loader_path, a bare name on macOS
def test_rpath_inside_release_by_absolute_path_accepted(tmp_path, deps): ...
def test_inspection_failure_is_a_problem(monkeypatch, tmp_path): ...   # F11
def test_escaping_link_refused(tmp_path, deps): ...          # (d)
def test_missing_expected_entrypoint_refused(tmp_path, deps): ...
def test_entrypoint_in_wrong_case_refused(tmp_path, deps): ...   # F12
def test_entrypoint_must_be_an_executable_script(tmp_path, deps): ...
def test_stray_pth_refused(tmp_path, deps): ...              # (f)
def test_untrusted_pth_walk_is_a_problem(tmp_path, deps): ...   # TreeError → a line
def test_unexpected_environment_refused(tmp_path, deps): ...
def test_missing_environment_refused(tmp_path, deps): ...
@pytest.mark.parametrize("name", ["sitecustomize.py", "sitecustomize.pyc",
                                  "sitecustomize.cpython-312-darwin.so", "sitecustomize/",
                                  "SiteCustomize.py"])
def test_sitecustomize_refused(tmp_path, deps, name): ...    # (g); the case — by casefold
def test_sitecustomize_lookalikes_allowed(tmp_path, deps): ...
@pytest.mark.parametrize("where", ["venv-site-packages", "python-stdlib",
                                   "python-lib-dynload"])
def test_sitecustomize_refused_everywhere_on_sys_path(tmp_path, deps, where): ...
@pytest.mark.parametrize("where", ["venv-bin", "python-bin", "python-lib"])
def test_pth_underscore_file_refused(tmp_path, deps, where): ...  # <exe>._pth (N5)
def test_python_zip_present_refused(tmp_path, deps, name): ...   # F5
def test_every_refused_startup_file_is_refused(tmp_path, deps, entry, kind): ...
    # every row of STARTUP_FILES with the rule refused/absent, by a file and by a directory
def test_startup_table_names_the_probed_build_markers(): ...
def test_required_startup_landmark_missing_refused(tmp_path, deps, name): ...  # os.py, lib-dynload
def test_base_bin_allowlist(tmp_path, deps): ...   # all the measured names — yes; anything else — no
def test_chain_layout_as_measured_passes(tmp_path, deps): ...
def test_chain_listing_refuses_anything_else(tmp_path, deps, where, form): ...
    # the 4 directories of the chain × a file / a directory / a link / a case twin
def test_chain_listing_fixes_each_type(tmp_path, deps, path, form): ...
def test_prefix_walk_out_of_the_key_dir_refused(tmp_path, deps, where): ...  # as in the probe
def test_required_landmark_type(tmp_path, deps, landmark, form): ...   # N2
def test_usercustomize_is_a_reference_row(): ...                       # N3
def test_minor_alias_text_is_pinned(tmp_path, deps, text): ...   # round 3
def test_link_target_through_unlisted_dir_refused(tmp_path, deps, where): ...
    # N4 as in the probe: python/.temp/a/b, venv/r1/a/b, src/a/b → the key's bin
def test_interpreter_link_text_is_pinned(tmp_path, deps, text): ...  # relative, 2 hops, the key
def test_home_text_is_pinned(tmp_path, deps, home): ...   # through a link, the key form, extras
def test_base_interpreter_as_link_refused(tmp_path, deps): ...
def test_python_copy_instead_of_link_refused(tmp_path, deps, name): ...  # the three names of uv
def test_other_python_names_in_venv_bin_refused(tmp_path, deps, name, form): ...
    # python3.13, PYTHON3, pythonw, Python; native and text; a foreign native binary of a wheel — yes
def test_expected_entrypoints_package_rules(tmp_path, text, want): ...
    # package=false → ∅; without build-system → ∅; scripts → the names; gui-scripts are not included
def test_expected_entrypoints_refusals(tmp_path, text): ...  # dynamic, package="yes", "../x"
def test_expected_entrypoints_missing_file(tmp_path): ...
def test_transfer_check_passes_and_records_python_declared(runner, tmp_path): ...
    # argv: find, python -P, python -I, tool --help; env/cwd/network/timeout; sys.version
def test_direct_shebang_script_is_run(runner, tmp_path): ...   # --help code 1 → a problem
def test_trampoline_script_is_run(runner, tmp_path): ...
def test_help_outcomes_are_problems(runner, tmp_path, outcome, needle): ...  # the deadline, stdout, the launch
def test_launch_failure_is_problem_not_pass(runner, tmp_path): ...   # launched=False
def test_runtime_sys_path_outside_refused(runner, tmp_path): ...     # /Users/x/site
def test_runtime_sys_path_outside_checked_dirs_refused(runner, tmp_path, extra): ...
    # (h): the site-packages of the base Python, of a foreign environment (F13), bin, a walk through ..
def test_runtime_sys_path_unresolvable_refused(runner, tmp_path, item): ...
def test_present_zip_on_sys_path_refused(runner, tmp_path): ...      # F5
def test_empty_sys_path_element_refused(runner, tmp_path, isolated): ...  # '' = cwd
def test_hostile_sys_path_element_is_a_problem(runner, tmp_path, item): ...  # NUL, a long one
def test_enable_user_site_refused(runner, tmp_path): ...
def test_unparsable_probe_refused(runner, tmp_path, stdout): ...
def test_find_failure_is_infrastructure_and_nothing_runs(runner, tmp_path): ...
def test_leftovers_stop_before_any_run(runner, tmp_path): ...
def test_transfer_check_refuses_build_home_leftovers(fake_layout): ...
    # S1-R9-N1: the real find through a substituted run_as; build_home/cache remains, not a single
    # launch other than find; the twin "with a hidden cleanup of build_home" does not pass this test
# tests/df/test_digest.py
def test_resolve_in_tree_resolves_every_component(tmp_path, path): ...   # the uv link to the minor
def test_resolve_in_tree_root_and_dirs(tmp_path): ...
def test_resolve_in_tree_refusals(tmp_path, path): ...
def test_resolve_in_tree_cycle_refused(tmp_path): ...
def test_resolve_in_tree_refuses_noncanonical_root(tmp_path): ...
# tests/df/test_routes.py
def test_boundary_leaves_pass_the_trusted_inventory(monkeypatch, fl, leaf): ...
def test_boundary_leaves_list_every_problem(monkeypatch, fl, leaf): ...
def test_transfer_check_in_route_only_finds(monkeypatch, fl): ...
def test_twin_transfer_check_with_hidden_build_home_cleanup(monkeypatch, fl): ...
    # R33.F3: the events of the route verify are compared also by the argv of the launches inside transfer_check —
    # the token run_as(df-build)+ alone does not distinguish a hidden removal from find
```

- [x] **Step 2–4:** FAIL → implement → PASS. The mutation check of the rules F1–F5, F9 —
  every disabled rule fails a test (`task-8-impl-report.md`).
- [x] **Step 5: Commit** `feat(df): execution-chain boundary, entrypoint inventory, transfer
  check`; `docs(df): Task 8 as built; boundary rules in spec 3.4, Task 9/12/13/14 items`;
  `fix(df): pyvenv.cfg split as CPython does; (h) probe with -P` and a `docs(df): …` to it;
  `fix(df): Task 8 review round 1 — startup-file table, lone CR, hostile sys.path` and
  a `docs(df): …` to it; `fix(df): Task 8 review round 2 — allowlist getpath's search_up
  chain` and a `docs(df): …` to it; `fix(df): Task 8 review round 3 — pin the start points of
  getpath's walks` and a `docs(df): …` to it; `fix(df): Task 8 round 3 minor — python* names
  in venv bin`.

### Task 8a: The administrative environment, the command `darkfactory`, the bootstrap

As built (22.10): the preflight check `task-8a-preflight.md`, all the Ruling rows
F1–F16 are accepted as mandatory (R44; where the Ruling changes the text of the brief — the Ruling applies).
The controller's decisions on part 1: the 8a leaves (`install_admin_python`, `install_admin`,
`link_command`) are bound in `acceptance_calls` already in 8a, not in Task 9;
`install_admin_python` accepts `platform: PlatformName`; `acceptance_calls` verifies
`python_key == build.python_key(profile.python, platform)` (otherwise `AssertionError`, F1 —
one source of the key); the half of `test_usr_local_link_only_when_trusted` about the printed
path is in Task 9; the test of the hash with the real `uv` is skipped in CI until the CI pins `uv`
0.11.23 (Task 13/14). The measurements — uv 0.11.23, macOS arm64; Linux (the build variant, the hash,
the move) was not measured — the live acceptance of Task 13.

**Files:**
- Create: `df/admin.py`, `df/bootstrap.py`, `df/launcher_entry.py` (the entry file of the command; the module
  imports only the stdlib, `df.paths` — only under `TYPE_CHECKING`)
- Modify: `df/paths.py` (`Layout.admin_home`, F6); `df/routes.py` (the 8a leaves in
  `acceptance_calls`, `_admin_digest` → `admin.admin_digest`, F12; the check of the Python key);
  `df/install_table.py` (the text of `REQUIRES["install_admin_python"]`, re-rendered in the spec)
- Test: `tests/df/test_admin.py`, `tests/df/test_launcher_entry.py`; Modify:
  `tests/df/test_leaves.py` (`PRIMITIVES`: the real 8a leaves, F5), `tests/df/test_routes.py`,
  `tests/df/test_scenarios.py` (the real `admin_ready`, a fixture `uv`),
  `tests/df/test_journal.py` (the generation matrix — shared constants, FM5),
  `tests/df/test_accept.py` (the `st_uid` guard admits the entry file's seam `owner_uid`)

**Interfaces:**
- Consumes: `fetch_reference` (Task 7, `df/inputs.py`: the key `layout`, `dest` is a direct
  child of `layout.verify_dir`); `tree_digest`, `check_links`, `open_regular` (Task 3);
  `trusted_path_problems`, `approved_cli_problems`, `run_command` (Task 5); `write_atomic`,
  `Layout` (Task 1); `build.python_key`, `COMMAND_TIMEOUT` (Task 6); `UV_PINNED_VERSION`
  (Task 7a). The entry file of the command and the bootstrap call `df.cli.main` (Task 9) by name; the tests of this
  task put the stubs `df/cli.py` and `df/state.py` into a temporary administrative
  directory (F4).
- Produces:
  - `admin_python_path(layout: Layout, python: str, platform: PlatformName) -> Path` =
    `admin_python/<build.python_key(python, platform)>/bin/python<X.Y>` — the key is the same as
    that of the build of the release (F1).
  - `admin_digest(layout, release_id) -> str` = `tree_digest(admin_dir(id),
    exclude=frozenset())` — one definition for the mark `admin` and for `admin_ready` (F12).
  - `install_admin_python(layout, python: str, *, uv: Path, platform: PlatformName) -> Path`
    — the protocol `install_admin_python` (rev 8, r9), a leaf of the route `admin` (the condition — there is no
    `admin-python/cpython-…`; a remainder of `.staging` is removed by the neighbouring route step
    `remove_own_tree` — before the installation, if an interrupted one left it, and after it: `uv`
    leaves service files there, rev 8 r10). The preconditions (otherwise `StepFailed("admin")`,
    before `uv` is launched): Python ≥ 3.12 (F11, PEP 695 in `df/`); there is neither
    `admin_python/.staging` nor the target; `admin-home` (`Layout.admin_home`) is created root
    `0700` (`fchmod`), an existing one must be a directory of root exactly `0700` (F6: `uv`
    creates `.lock` with `0666`); `uv --version` ∈ `UV_ADMIN_CONFIRMED =
    {UV_PINNED_VERSION}` (F8), otherwise "uv <ver>: Python download verification not confirmed;
    Python transfer not confirmed". Root launches `[uv, "python", "install", "--no-bin",
    build.python_key(python, platform)]` (F1) under `umask 022` (saved and
    restored, F7), `timeout=COMMAND_TIMEOUT`, with the environment exactly
    `{UV_PYTHON_INSTALL_DIR: admin_python/.staging, UV_NO_CONFIG: 1, UV_PYTHON_DOWNLOADS:
    automatic, HOME: install_dir/admin-home, UV_CACHE_DIR: install_dir/admin-home/cache,
    PATH: /usr/bin:/bin}`, `fault_point("created")`; a check of the whole tree
    `.staging/cpython-…` (F7/F8: the owner is root; only files, directories and links; no group
    or other write on non-links; every link is relative and resolves inside the tree,
    `check_links` with the logical root being the final path); `sync_tree(.staging/cpython-…)`;
    `os.rename` into `admin_python/cpython-…`, `fault_point("renamed")`;
    `sync_dir(admin_python)`; `trusted_path_problems` on the result. `uv` is an approved
    CLI. Effects: `created` → `sync_tree(py)` → `renamed` → `sync_dir(admin_python)`.
    The premises of §3.9 (Step 1): `uv` checks the checksum of the download, and the moved
    Python answers `sys.prefix` = the new path without symbolic links into `.staging`;
    textual mentions of `.staging` in `_sysconfigdata` and in the `LC_ID_DYLIB` of `libpython` are
    not read at execution (the measurement and the reference to the sources are in the docstring).
  - `install_admin(layout, release_id: str, *, devtools_ref: Path) -> None` — the protocol
    `install_admin`, a leaf of the route `admin` (rev 8, r9: Python, the removal of the former tree and
    the mark are neighbouring steps of the route, not of this function). The precondition: there is no `admin_dir(id)`,
    otherwise `StepFailed`, the tree is not touched. `devtools_ref/df/` is a real directory;
    `__pycache__` and `*.pyc` are not copied (review, n-5);
    only directories and regular files are copied (`O_NOFOLLOW`), a link, a FIFO and another type —
    `StepFailed` (F13); the permissions are set by `fchmod`: directories and files with the `x` bit — `0755`, others —
    `0644` (not `umask`). The copy goes into `admin_dir(id)/df/` (root), `fault_point("created")`;
    `sync_tree(admin_dir(id))`, `sync_dir(admin)`.
    Effects: `created` → `created` → `sync_tree(admin)` → `sync_dir(admin)` (the copy is partial,
    then full).
    The mark `admin` with `admin_digest = tree_digest(admin_dir(id))` is written by the route step
    `write_mark`; its `admin_python` is the `Profile.python` of the run — the same version that
    the neighbouring route step installs (rev 8, r11). The source is only the trusted checkout of Task 7, not the tree
    of the release. A profile without `devtools` in `refs` — `StepFailed("admin", "profile without devtools: no
    administrative code")` in `acceptance_calls`.
  - `admin_ready(layout: Layout, release_id: str, *, expected_admin_digest: str,
    expected_python: str) -> bool` — **the only definition of the readiness of
    the administrative environment** (rev 8, r10): `admin_dir(id)` exists and `admin_digest(layout,
    id)` equals `expected_admin_digest` (rev 8, r5: a value, not a read of the registry; Task 7,
    R33.F25); the Python `admin_python_path(layout, expected_python, detect_platform())` is, by
    `lstat`, a regular file, and `trusted_path_problems` for it is empty; `admin_code_problems(layout,
    id)` is empty (review, I-1: `trusted_path_problems(admin_dir)` and for every object — the owner is
    root, no group or other write, setuid/setgid, ACL, links or bytecode, n-5);
    `admin_python_problems(layout, python, platform)` is empty (M-4: the whole tree
    `admin-python/<key>` by the installation rule — the measurement of uv 0.11.23: 9 relative alias
    links inside the tree out of 1804 objects); `chain_link_problems` — not a single link on
    the path to `admin/<id>` and to the Python tree (M-5: a v1 limitation, the entry file rejects them too). No directory or
    a `TreeError` — `False`; another `OSError` — `StepFailed("facts")` (F12). Both expected
    values are passed from one source (rev 8, r11): `mark.admin_digest`/`mark.admin_python`
    before the registration (Task 7), the registry record — `admin_digest`/`admin_python` — after it
    (`read_facts`, `activate` under the lock, the readers of Task 12 from `snap.entry`). The predicate and its callers
    do not read the profile and the manifest; the `python_declared` of the release is not a source.
    The predicate does not read the durability of the Python content: it is ensured by the sync of
    the tree before the `rename` (the protocol `install_admin_python`); in the model this is a separate flag,
    not a fact.
  - `launcher_text(layout, python: str, platform: PlatformName) -> str` —
    `#!/bin/sh\nexec <admin python> -I -B -S <entry> "$@"\n`, the `Layout` paths through
    `shlex.quote` (F2, F14; the former `LAUNCHER_TEXT`: the text depends on the layout and the Python
    of the release, it cannot be a constant). `entry_text(layout) -> str` (`df/launcher_entry.py`)
    — the entry module's own text in which the only line `_ROOT = "/"` is replaced by
    the root of the layout; not exactly one such line — `AssertionError`.
  - The route `launcher` (rev 8, r9: there is no separate composite function): `write_atomic` of the entry file
    (`entry_text(layout)`, `0644`), `write_atomic` of the command (`launcher_text(...)`, `0755`) —
    each has its own sync of `bin_dir`; then, if `/usr/local/bin` is trusted (the condition
    `local_bin=trusted`: `local_bin_trusted(layout)` —
    `trusted_path_problems(layout.local_bin)` is empty, Task 7 R33.F23), — the step
    `link_command`; otherwise the step is skipped, and the installation reports the full path of the command (Task 9).
  - `link_command(layout) -> None` — the protocol `link_command`: a temporary link,
    a `rename` over `/usr/local/bin/darkfactory` through the descriptor of `local_bin`,
    `fault_point("renamed", …)`, `sync_dir(/usr/local/bin)`. There are no branchings or policy checks
    inside: the decision about the link is the route condition. Effects: `renamed` → `sync_dir(local_bin)`.
    It never creates a link or a file with the name `df`.
  - `launcher_ready(layout, *, python: str) -> bool` (F2): the entry file and the command are regular files of
    root, `0644` and `0755`, with the text exactly `entry_text(layout)` and `launcher_text(layout,
    python, detect_platform())`, both pass `trusted_path_problems` (review, M-3); if
    `local_bin_trusted(layout)`, then also
    `local_bin/darkfactory` is a link with the text `str(layout.launcher)` (otherwise a crash between
    the write of the command and `link_command` would leave `L` true without the link). Absent or different —
    `False`; `ELOOP` — `False`; another `OSError` — `StepFailed("facts")`. `read_facts` receives both
    predicates as parameters (Task 7, R33.F5); Task 9 binds them
    (`launcher_ready=lambda: launcher_ready(layout, python=<the Python version of the record>)`).
  - `RAW_FIELDS = ("generation", "current_id", "releases_text", "install_text",
    "models_text", "pending_present")` — the parts that the entry file reads before importing `df`.
    A test of this task checks them against the stub `RawSnapshot` and against the list of fields of Task 9;
    the check against the real `df.state.RawSnapshot` is a test of Task 9 (F4).
    The entry file builds the typed objects after the check of the digest and the import of `df`.
  - The entry file `darkfactory-entry.py` (normative, §3.9). The parts of `df` needed before the import
    are copied into the module on the stdlib, and a test runs every copy and its original on the same
    inputs, hostile ones included: `tree_digest` without exclusions and `check_names`,
    the parsing of the generation and `read_consistent`, the opening of the lock (`writer_lock` without creating
    directories), `settle_on_acquire`/`acquire_paths`/`_pending_id`, the reading of files
    (`read_optional`, bytes) and the rules of `parse_releases`. The owner is read by one seam
    `owner_uid`. The file itself is launched only as `-I -B -S` (otherwise a refusal):
    0. the mode: the subcommand ∈ {`init`, `install`, `models set`} → `writer` (requires root;
       the opening of `layout.lock` with the checks of Task 4 — the directories on the path are trusted, `df` and
       `install` without following a link, the file is regular, its own, one hard link, exactly
       `0600`, without blocking on a FIFO; an absent directory is a refusal, the entry file does not create
       directories; `flock(LOCK_EX|LOCK_NB)`, busy — exit 2, the descriptor to the end of
       the process; **right after that** — its own stdlib copy of `settle_on_acquire` (rev 8 r6) with
       the `acquire_paths(paths, pending_id)` of the entry file: it equals `accept.acquire_paths` with
       a trusted `/usr/local/bin`, and otherwise is wider by exactly `local_bin` — the entry file syncs
       it always when it is a real directory, and does not copy the trusted-path policy
       (F3)); otherwise → `reader` (it does **not open** the lock, with root and without; it does not settle);
    1. the full snapshot: `writer` — one read under the lock (an odd generation and
       `pending.toml` are not a transitional state for it); `reader` — `g1`, the read, `g2` by
       the rules of `read_consistent` (Task 4): an odd `g1` or `pending_present` is
       **a transitional state**; a changed generation — a retry, after three attempts exit 2.
       The read: `os.readlink(current)` once → the id (`releases/<id>`, anything else — exit 2),
       the bytes of `releases.toml`, `install.toml`, `models.toml`, the presence of `pending.toml`. In
       a transitional state with an odd `g1` the entry file reads only `current` and
       `releases.toml` — to find the code (§3.3);
    2. by what was read: `current` exists (otherwise exit 2 with a pointer to the bootstrap), the record of the id
       exists and is `allowed`, otherwise exit 2. A refusal because of `pending` or a transitional state is not
       here but in the command (Task 9), so that `doctor` shows it;
    3. `admin_tree_problems(paths, id)` is empty (review, I-1: the directories of the chain `root … admin/<id>`
       are real, root's, without group or other write; the objects of `admin/<id>` are directories and regular
       files of root without group or other write, there are no links or bytecode; the ACL is not read — see
       §3.9) and `interpreter_problems(paths, sys.executable)` is empty (M-4: the interpreter is in
       `admin-python/`, the path is real directories of root without group or other write, the file is
       regular, root's, without group or other write), then
       `tree_digest(admin_dir(id))` = `admin_digest`, otherwise exit 2 with a pointer to
       the bootstrap. For a reader a refusal on a changed generation is "state is changing" (n-2);
    4. `df` is not loaded yet (otherwise exit 2); `sys.path.insert(0, str(admin_dir(id)))` —
       the stdlib paths are not touched;
    5. the import of `df.state` and `df.cli` (`df.cli` must be from `admin_dir(id)/df`; any
       import error, including `SystemExit`, — exit 2 with a pointer to the bootstrap, M-2,
       n-7);
       `read = Transitional(g)` or `Stable(RawSnapshot(generation=g, **parts), g)`;
       `sys.exit(main(argv, mode=mode, read=read, lock_fd=fd))`. Further on nobody re-reads
       the snapshot. `mode_of(argv)` and `WRITER_COMMANDS` are public: `main` must
       determine the subcommand the same way and refuse a writer in the mode `reader` (Task 9).
  - `df/bootstrap.py` (F10) — executable as a script; it parses under Python 3.9 (the system
    `python3` of macOS) in order to say what is needed: Python < 3.12 — exit 2 "Python >= 3.12
    required"; a launch not as `-I -B -S` — exit 2; only `init` and `install` are accepted, anything else
    — exit 2. Then `sys.path.insert(0, <the directory above df/ by realpath(__file__)>)` and
    `df.cli.main(argv, mode="bootstrap", read=None, lock_fd=None)`; `main` in this mode
    takes `writer_lock` itself and reads the snapshot. The rule "an active `current` and a working
    command — the refusal 'use `darkfactory`'" is in `main` (Task 9), after the snapshot;
    there is no `install --recover`.

- [x] **Step 1: Check of the `uv` premise** (as built, F8/F9). uv 0.11.23 checks
  the SHA-256 of the download (the sources `crates/uv-python/src/downloads.rs`, the reference and the measurement are in
  the docstring of `install_admin_python`). `test_uv_refuses_corrupt_download` — a local
  mirror `UV_PYTHON_INSTALL_MIRROR` on 127.0.0.1 with a corrupted archive, without a marker and without
  the external network; it is skipped if the `uv` on `PATH` is not 0.11.23 (in CI — until the version
  is pinned, Task 13/14). `test_admin_python_relocation_precondition` — a real download,
  opt-in `DF_NETWORK_TESTS=1`, until Task 13 introduces the marker `network`: after the `rename`
  `sys.prefix == sys.base_prefix == admin_python/cpython-…`, not a single link points into
  `.staging`. A version of `uv` outside `UV_ADMIN_CONFIRMED` is a refusal before the launch.
- [x] **Step 2: Failing tests** (as built; F4: `test_doctor_transitional_via_public_entry`
  is in Task 12, the check of `RAW_FIELDS` against the real `df.state`, "reaches committed without
  the link" and "`main` re-reads nothing" are in Task 9)

```python
# tests/df/test_admin.py
def test_admin_code_comes_from_reference_not_release(fl): ...   # a substituted df/ in the release does not get into admin
def test_install_admin_python_argv_and_env_exact(fl): ...       # --no-bin, the exact key, exactly 6 variables
def test_umask_is_set_not_inherited(fl): ...
def test_admin_tree_check_refuses(fl, spoil): ...               # g+w, o+w, abs, escaping, dangling, fifo
def test_unconfirmed_uv_refused(fl): ...
def test_python_below_floor_refused_before_uv(fl, python): ...
def test_admin_home_refused_unless_root_0700(fl, spoil): ...
def test_admin_tree_synced_before_mark(fl): ...    # the route admin: sync_tree → sync_dir(admin) → write_mark
def test_install_admin_is_leaf(fl): ...
    # S1-R9-N1: the events of install_admin == PROTOCOLS["install_admin"]: neither write_mark, nor
    # remove_own_tree, nor a launch of uv; admin_dir(id) already exists → StepFailed, the tree is not touched
@pytest.mark.parametrize("stop", ["created", "renamed"])
def test_install_admin_python_staging_then_rename(fl, stop): ...
    # the real leaf in the real route, a crash at stop, a retry of the route admin: created —
    # remove_own_tree(.staging), then the installation; renamed — the condition py=absent is false
def test_install_admin_copies_only_files_and_dirs(fl, kind): ...   # link, dir-link, fifo
def test_install_admin_modes_by_fchmod(fl, umask): ...
def test_admin_ready_uses_passed_digest_only(fl): ...
    # audit hook: admin_ready does not open releases.toml and the marks; another digest → False
def test_admin_ready_digest_excludes_nothing(fl): ...
def test_launcher_ready(fl, spoil): ...     # no-link, a foreign text, the permissions, the owner
def test_launcher_never_named_df(fl): ...
@pytest.mark.parametrize("trusted", [False, True])
def test_usr_local_link_only_when_trusted(fl, trusted): ...
    # the route condition is false → link_command is not called, L is true without the link;
    # link_command itself does not call trusted_path_problems (S1-R9-N1)
def test_uv_refuses_corrupt_download(tmp_path): ...             # a local mirror, without a marker
def test_admin_python_relocation_precondition(tmp_path): ...    # opt-in DF_NETWORK_TESTS
# tests/df/test_leaves.py — PRIMITIVES: the real install_admin_python, install_admin,
# link_command in test_primitive_protocols_match_table (7-D2 M4)
# tests/df/test_launcher_entry.py
def test_entry_imports_only_stdlib_at_runtime(): ...
def test_entry_paths_match_layout(tmp_path): ...
def test_entry_raw_fields_match_df_state(): ...   # the stub RawSnapshot and the list of fields of Task 9
def test_entry_digest_matches_df_digest(tmp_path, name): ...
    # links, a FIFO, NFC and case twins, a long name, a newline, an unreadable file
def test_entry_digest_golden_vector(tmp_path): ...       # the shared vector of test_digest.py
def test_entry_check_names_matches_df(names): ...         # NUL, /, \n, non-UTF-8, 300 bytes
def test_entry_generation_parsing_matches_journal(tmp_path, content): ...
    # the shared matrix of test_journal.py + NUL, 64/65 bytes, a link, a directory, a FIFO
def test_entry_read_consistent_matches_journal(tmp_path, name, start, attempts): ...
def test_entry_lock_open_matches_writer_lock(tmp_path, monkeypatch, case): ...
    # a link, a FIFO, a directory, 0644, two hard links, a foreign owner of the file and of the directory,
    # g+w/o+w of the directories, a link instead of df/ and install/
def test_entry_lock_creates_no_directory(tmp_path, missing): ...
def test_entry_pending_id_matches_accept(tmp_path, case): ...
def test_entry_acquire_paths_copy_matches(tmp_path, monkeypatch, pending_id, trusted, root_owned): ...
    # F3: equality with a trusted local_bin, otherwise greater by exactly local_bin
def test_entry_settle_syncs_like_settle_on_acquire(tmp_path, monkeypatch): ...
def test_entry_releases_parse_matches_config(case): ...
def test_entry_modes(tmp_path, monkeypatch, rec, as_root): ...
    # models set → writer (EX: even SH is busy); doctor as root → reader without open(lock); busy → code 2
def test_entry_writer_settles_before_snapshot(tmp_path, monkeypatch, rec, as_root): ...
    # writer: flock → sync by acquire_paths → the first read of current; reader: not a single sync (S1-R6-N1)
def test_entry_resolves_current_once(tmp_path, monkeypatch, rec, as_root): ...
def test_entry_refuses_revoked_and_pending(tmp_path, rec, as_root): ...
    # revoked, not registered, no current, a foreign target → code 2; pending → main
def test_entry_reader_generation(tmp_path, monkeypatch, rec): ...
    # the generation changes → three attempts, code 2; odd → Transitional(g) with the code found;
    # pending_present with an even one → Transitional
def test_entry_passes_full_snapshot(tmp_path, rec, as_root): ...
    # a pause after the read; an installation changes current and install.toml; main receives the former raw
def test_entry_reader_transitional_reaches_main(tmp_path): ...   # a subprocess, an odd generation
def test_admin_digest_mismatch_blocks_entry(tmp_path): ...       # an edit of admin/df/cli.py → code 2 before the import
def test_entry_refuses_without_isolation_flags(tmp_path): ...
def test_entry_writes_no_bytecode(tmp_path): ...                 # two launches: the digest of admin_dir does not change
def test_entry_ignores_foreign_df_and_pth(tmp_path, foreign_python): ...
    # a foreign df in site-packages and a .pth with an import: not executed (-I -S); without -S the .pth is executed
def test_bootstrap_allows_only_init_install(tmp_path, argv): ...
def test_bootstrap_requires_isolation_flags(tmp_path, flags): ...
def test_bootstrap_root_from_own_path_through_link(tmp_path): ...
def test_bootstrap_under_system_python_says_what_is_needed(tmp_path): ...
```

- [x] **Step 3–4:** FAIL → implement → PASS. The mutation check: every disabled
  rule (F1, F6–F8, F11–F13, F2; on the entry-file side — the mode, root, the lock, the settling,
  `acquire_paths`, `_pending_id`, the generation, `read_consistent`, the digest, the record `allowed`,
  `current`, the import, the flags; the bootstrap) fails a test (`task-8a-admin-report.md`,
  `task-8a-entry-report.md`).
- [x] **Step 5: Commit** `feat(df): administrative environment (Task 8a part 1)`;
  `feat(df): darkfactory entry and bootstrap (Task 8a part 2)`; `docs(df): Task 8a as
  built; entry and admin rules in spec 3.9, Task 9/12/13/14 items`.

### Task 9: The installation transaction, registration, activation, the commands `init` / `install`

As built (24.10): the preflight check `task-9-preflight.md`, the Ruling rows I1–I8,
I10, M1–M14, M16–M20, N1–N4 are accepted as mandatory (R46; where the Ruling changes the text of the brief —
the Ruling applies). Executed in four parts: 9-A (the release and the real calls of the routes),
9-B (the snapshot, the CLI, the recovery), 9-C (the OS crash model, `fake_world`, the named windows;
a defect in the durability of the mode of created directories was found and fixed — the mechanism
`fsutil.make_dir`/`create_file`/`exact_mode`, spec §3.3 "Created objects"), 9-D1 (I9 —
the owner's decision of 23.10, R51–R53: the guards G1–G4 and the corrected instruction, spec §3.8
"Damage under an unfinished installation"), 9-D2 (the crash matrix and the families of twins,
the budget R49 → R55), 9-D3 (this text). Variant (b) of I9 (returning `current` to the former release)
is not implemented. The measurements — macOS arm64; the Linux branches (the inheritance of `S_ISGID`, the account through
`main`, the matrix on a real Linux FS) — Task 13.

**Files:**
- Create: `df/release.py`, `df/state.py`, `df/cli.py`, `df/install.py`
- Modify: `df/accept.py` (`AcceptMark.python_declared`, `entry_intact`, the public
  `current_is`, the journal M4/M5 of `drive`), `df/routes.py` (`LATER_LEAVES = {}`,
  `removal_calls`, `_root_kind(build_uid=None)`, `RouteContext.python_declared`),
  `df/admin.py` (`entry_source`, `release_entry_text`, `launcher_ready(…, python)`,
  `LINK_TMP`), `df/launcher_entry.py` (`entry_text(layout, source=None)`, the lock file of
  the entry file — in the final mode), `df/inputs.py` (the public `lock_digest`), `df/journal.py`
  (the public `read_generation`; the lock chain through `fsutil.make_dir`, the files — through
  `create_file`), `df/fsutil.py` (`exact_mode`, `make_dir`, `create_file`, `repairable`),
  `df/bootstrap.py` (`# type: ignore` removed), `pyproject.toml` (the marker `slow`, `addopts =
  "-m 'not slow'"`)
- Test (new): `tests/df/test_release.py`, `tests/df/test_state.py`,
  `tests/df/test_install_steps.py`, `tests/df/test_install_i9.py`,
  `tests/df/test_crash_model.py`, `tests/df/test_crash_windows.py`,
  `tests/df/test_crash_create.py`, `tests/df/test_crash_matrix.py`; the helpers
  `tests/df/route_world.py` (from `test_routes.py`, 7-final M3), `tests/df/install_world.py`
  (`World` and the installation stubs), `tests/df/crash_model.py` (the OS crash model),
  `tests/df/crash_matrix.py` (the matrix engine)
- Modify (tests): `tests/df/conftest.py` (`fake_world`, `make_fake_layout`,
  `make_fake_world`; `umask 022` autouse, M18), `tests/df/test_routes.py`,
  `tests/df/test_leaves.py`, `tests/df/test_scenarios.py`, `tests/df/test_admin.py`,
  `tests/df/test_accept.py`, `tests/df/test_drive.py`, `tests/df/test_launcher_entry.py`
  (the real `df.state`), `tests/df/test_journal.py`, `tests/df/test_fsutil.py` (the guard
  "every FS change and every process launch in `df/` is accounted for")

**Interfaces:**
- Consumes: everything from Tasks 1–8; `install_admin_python`, `install_admin`, `admin_ready`,
  `link_command`, `launcher_text`, `entry_text`, `launcher_ready` (Task 8a; the former
  `LAUNCHER_TEXT` is the function `launcher_text(layout, python, platform)`, F2). The leaves
  `install_admin_python`, `install_admin`, `link_command` are already bound in
  `acceptance_calls` in Task 8a (the controller's decision); `refs` without `devtools` is already
  `StepFailed("admin", …)` in the same place (F13).
- Produces:
  - `next_release_id(layout: Layout, manifest_sha: str, platform: PlatformName) -> str` —
    the smallest `n ≥ 1` for which `<sha12>-<platform>-<n>` is neither in `releases.toml`
    (any status), nor among the directories `releases/`, `staging/`, `admin/` (the exact name), nor
    in `staging/.quarantine/` (the name equals the id or starts with `<id>.`), nor among the marks
    `accept/<id>.toml` (M1: otherwise the id 1 is taken when the id 10 exists). The prefix is
    `id_prefix(manifest_sha, platform) = f"{manifest_sha[:12]}-{platform}-"` (the same
    prefix is checked by "consistent" of I9).
  - `ReleaseRecord` (the fields of `release.json`, §3.5):
    - `schema = "df/release/v1"`, `id`, `digest`, `admin_digest`, `admin_python` (both from
      the mark `admin`, rev 8 r11);
    - `manifest_repo`, `manifest_sha`, `profile`, `platform`, `created_at`;
    - `repos: [{name, url, sha, lock_sha256, groups}]`;
    - `python_declared: {repo: str}`, `uv_version_declared` (from the mark `admin`; written
      by the step `build`, R29, R33.F11). `python_declared` is `ctx.python_declared`
      (`RouteContext`, Task 8): the `sys.version` of every environment, accepted by the leaf
      `transfer_check`;
    - decided (I4, R40/F7): `ctx.python_declared` and `ctx.installed` live only in
      the process, and after the mark `verified` a new process does not repeat `verify`. Therefore
      `AcceptMark.python_declared: str | None` is the canonical JSON `{repo: version}`
      (`dump_declared`/`parse_declared`), mandatory from `verified` on, for `admin` it is moved
      unchanged (`write_mark` checks the move, like `uv_version_declared`); without the answers of
      `transfer_check` in this process the mark `verified` is `StepFailed("mark")`. A mark
      without the field for `verified`/`admin` is invalid, that is, it is considered absent, and the release
      is rebuilt (fail-closed). It does not change the guarantees: the values are declared;
    - `distributions_declared: {repo: [{name, version, source}]}`. `source` is the fields of
      `SourceId`; for a registry `index: "not declared"`. It is read anew at `register`
      (`release_record(run)`): `installed_distributions(releases/<id>/venv/<repo>)` after
      the check that the `release_digest` of the copy equals `mark.tree_digest`, — the same lists that
      the leaf `distribution_problems` accepted, also after a retry by a new process. It is read by
      the caller, not by `write_release_json`. `lock_sha256` is `inputs.lock_digest` over
      the trusted checkout (M12).

  - `write_release_json(release_dir: Path, rec: ReleaseRecord) -> None` — a wrapper of
    the protocol `write_atomic` (`WRAPS`), `0644`. Effects: `write_atomic()`.
  - `register(layout: Layout, rec: ReleaseRecord) -> None` — `ReleaseEntry(status="allowed")`
    in `releases.toml`; a wrapper of the protocol `write_atomic` (`WRAPS`). Effects: `write_atomic()`.
  - `activate(layout: Layout, release_id: str) -> None`. The precondition: the record is `allowed`,
    `tree_digest` = the record's, `admin_ready(layout, id, expected_admin_digest=<record>.admin_digest,
    expected_python=<record>.admin_python)`
    is true — `accept.entry_intact` with `admin.admin_ready`; the record is read by `activate` itself
    through `registry_entry` under the lock (N4). The protocol `activate`: the link
    `current` — a temporary relative `releases/<id>` under one name `CURRENT_TMP =
    ".current.tmp"` (a remainder is removed first; the directory is opened with `O_NOFOLLOW`), a `rename`
    over `current`,
    `fault_point("renamed")`, `sync_dir(opt)`. Effects: `renamed` → `sync_dir(opt_df)`.
  - In `state.py`: `RawSnapshot(generation: int, current_id: str | None, releases_text: bytes
    | None, install_text: bytes | None, models_text: bytes | None, pending_present: bool)`
    (the fields = `RAW_FIELDS`, Task 8a; there is no registry at the first installation by the bootstrap, M2);
    `Stable`, `Transitional` — a re-export from Task 4; `ReadResult = Stable[RawSnapshot] |
    Transitional`; `read_raw(layout) -> RawSnapshot` — one read of all the parts
    (the generation — the public `journal.read_generation`; `current` — one `readlink`, the target is
    a relative `releases/<id>` with an admissible id; the files — through `config.read_optional`,
    non-UTF-8 — a refusal; any error — `StepFailed("snapshot")`); `Mode = Literal["writer",
    "reader", "bootstrap"]`; `Snapshot(release_id: str | None, entry: ReleaseEntry | None,
    install: InstallConfig | None, models_text: str | None, pending_present: bool,
    generation: int)` — **without** a field `pending` (I2); `parse_snapshot(raw: RawSnapshot,
    layout: Layout, *, mode: Mode) -> Snapshot` — a snapshot of a `reader` with `pending_present`
    is rejected. The text of `pending.toml` is read by the writer itself exactly once right after the snapshot:
    `install.read_pending(layout) -> Pending | None` (I2, M8: `load_pending`, an admissible
    id, `parse_install(install_text)`, whose digest and re-rendered text must
    coincide with the file, otherwise `StepFailed("pending")`); a divergence from `pending_present` —
    `StepFailed("snapshot")`. The commands work only with the snapshot; after `main` the parts of the snapshot
    are read only by the reads of the automaton under the lock and by the writer's own writes — the list
    (the allowlist of `test_main_rereads_nothing`, R46 I2 and its extensions D5 9-B and 9-D1):
    `accept.read_facts`, `accept.settle`, `accept.settle_on_acquire`, `routes.route_guard`,
    `routes._refuse_registered` (F13), `release.register`, `release.activate`,
    `release.next_release_id`, `install._registered_python`, `install.read_pending`
    (exactly once), `install._refuse_damaged_pending` (G2), `install._backstop` (G4), and
    `fsutil.write_atomic` and `remove_durably` — as writes (they check their own target);
    the bootstrap adds `state.read_raw`. A reader does not read a single part (§3.3).
  - `recover_pending(layout: Layout, snap: Snapshot, requested: InstallConfig, pending:
    Pending | None) -> Literal["none", "resume", "rollback"]` — §3.3 "Unfinished
    installation", first thing under `writer_lock`; `pending` is the result of `read_pending` (I2).
    `snap` is read **after** `settle_on_acquire` (the entry file or the bootstrap), therefore `reg`,
    `current` and the tree on which the decision is based are already settled (rev 8 r6); the function does no
    settling of its own. A new `pending.toml` (`PENDING_MODE = 0o644`) is written
    after `generation_begin`; `generation_end` is done by whoever removed `pending.toml` (`run_install`
    after `drive` or the rollback branch, M6):
    - no `pending` → `none`;
    - `current` = `pending.release_id` → `resume` with the same id, regardless of `requested`
      (another configuration — a `warn` in the journal, I8);
    - `current` = `previous_current` and `config_digest(requested) == install_digest` →
      `resume`; if the release of `pending.toml` is registered and not `intact` —
      `StepFailed("damaged", <the G2 text>)` right here, before steps 1–3 and the network (G2, I9);
    - `current` = `previous_current`, another configuration → `rollback(layout, pending)`
      is performed here, then `generation_end`, and only then `"rollback"` is returned
      (M11). The order of `rollback` (I7, I5): `policy_problems` for `opt`, `releases`,
      `staging`, `admin` (`ROLLBACK_PARENTS`; an absent one — by the nearest existing
      ancestor) are empty, otherwise `StepFailed("trusted-paths")` before any removal;
      `build_account` (the record of `df-build` in any state or `None`); `rollback_calls`;
      `generation_begin`; the journal `rollback start`; the route `rollback` through `run_route`
      (Task 7) with `python_key=None` and the `build_uid` of the record; the journal `done`; `generation_end`.
      Every call is wrapped: `TreeError`/`OSError` → `StepFailed("rollback", "<route>[<i>]
      <call> <path>: …")` by the `(route, index)` from `ROUTES` (M7); a refusal is journaled as
      `failed`. The rollback does not require the network, the profile or the account; the cleaner `cleanup_tree` as
      `df-build` — only with an empty `verify_build_user`, otherwise `StepFailed("rollback")` before
      the cleaner is launched (9-A I-1); the steps of the route before it (step 0 of `cleanup` —
      `remove_own_tree` of the root's root directory `releases/<id>`) could already have been performed, a retry
      repeats them idempotently (the docstring of `rollback_calls`);
    - another `current` → `StepFailed("pending", "current = …: neither <id> nor the previous <id> —
      a human decides")` (M10; without a reference to `doctor`).
  - `install_steps(layout: Layout, cfg: InstallConfig, prepared: Prepared) -> list[Step]` —
    only the preparatory steps 1–3 for `run_steps`; `Prepared(profile: Profile | None)`
    carries the profile from step 1 (I1); their `check()` is their own facts:

    | # | Step | `check()` | `do()` |
    |---|---|---|---|
    | 1 | `manifest` | `fetch_manifest` (an HTTPS read only) and `parse_profile` into `prepared`; `ManifestError`/`OSError` — `StepFailed("manifest", <the problems>)` from `check()` itself | — |
    | 2 | `trusted-paths` | first `approved_cli_problems`; then the settling of the found directories of the set and of their ancestors (`_settle_prep_dirs`); for every directory of `prep_dirs` — `policy_problems` (an absent one — by the nearest existing ancestor), not a directory — a problem, the exact mode for `EXACT_MODES`; any problem — `StepFailed("trusted-paths", <the paths and the reasons>)`; false — only an absence or a repairable directory of its own | create the missing ones (`fsutil.make_dir`, born in the final mode, settled itself and in the parent; missing ancestors — `0755`) and widen its own directory of root with a mode narrower than needed or with an inherited `S_ISGID` (`fsutil.repairable`) — for **any** directory of the set; a foreign owner, group or other write, an ACL, a divergence of the mode for an exact one — a refusal; a wider mode without group or other write for a non-exact one is not repaired and does not refuse; group or other write is never added |
    | 3 | `build-user` | `verify_build_user` is empty and only then `whoami_as` = the record's (M4: not a single `run_as` at `creating`) | `create_build_user` |

    The set of step 2 and the modes (`prep_dirs`, the order of creation; M3, 9-C): `opt`, `releases` —
    `0755`; `staging`, `quarantine` — `0711`; `admin`, `admin_python`, `bin_dir`, `etc`,
    `var` — `0755`; `marks_dir`, `verify_dir`, `admin_home` — `0700` (the primitives of Task 7 do not
    create them, R33.F31; `admin_home` is a directory of step 2 since 9-C, `install_admin_python` checks
    it and creates it through `fsutil.make_dir` (`0700`) if it is absent). `EXACT_MODES = (staging, quarantine, marks_dir, verify_dir,
    admin_home)`. `install_dir` is created by `writer_lock`. The decision M3 "`do()` does not repair
    what exists" is narrowed (9-C RC-C5): it does not repair **a foreign or a wider one**; what is created
    is settled by a sync of the directory itself and of the parent (not only of the parent).

    Then (the order I6, checked by a spy test): `fetch_references` (`inputs.fetch_reference`
    for every repo into `verify/<repo>`), `uv_config_refusal`, `retry_quarantine` (Task 5;
    a remainder — a `warn` in the journal), the assembly of `InstallRun` and **`drive`** (Task 7). Not a single
    launch of `git`/`uv`/`tar` before a successful step 2.

    `InstallRun` (I1) is one immutable carrier: `layout`, `cfg` (from
    `pending.install_text`), `pending`, `profile`, `platform` (= `detect_platform()`),
    `plan: BuildPlan`, `limits`, `refs`, `journal`, `run_id` (= `pending.run_id`: a resumed
    installation journals under the original `run_id`), `python_key` (= the `build.python_key` of the profile),
    `build_uid` (the record of `df-build`), `ctx: RouteContext`; `release_id` = `pending.release_id`,
    `install_digest` = `config_digest(cfg)`. The constructor rejects `config_digest(cfg) !=
    pending.install_digest` and `dump_install(cfg) != pending.install_text`
    (`StepFailed("pending")`). It is assembled after steps 1–3, the checkouts and `build_uid`.

    The table of the actions of the rows of §3.3 is `install_actions(run: InstallRun) -> Mapping[str,
    Callable[[Facts], None]]`. Every value is `route_action(layout, id,
    <Row.action>, calls=install_calls(run), python_key=run.python_key,
    build_uid=run.build_uid)` (Task 7, R33.F14: the check of its own
    phase, then `run_route`; rev 8 r8); `install_calls(run) -> dict[str, Call]` =
    `acceptance_calls(...)` (Task 7, the same `python_key`, its own `ctx: RouteContext`) and
    the calls of the release (`write_release_json`, `register`, `activate`, `write_atomic` of the entry file,
    of the command and of `install.toml`); `LATER_LEAVES = {}` (the leaves of 7a, 8 and 8a are already in
    `acceptance_calls`), R33.F7 — the implementations
    of the route calls:

    <!-- install-route-calls:begin -->
    | Action | Calls in order (with conditions and objects) |
    |---|---|
    | `build-dir` | `prepare_dir` releases/<id> |
    | `build` | `run_build` as `df-build` → `write_atomic` accept/<id>.toml: built |
    | `seal` | `reap_user_processes` df-build → `seal` releases/<id> |
    | `copy` | `accept_copy` releases/<id> → `write_atomic` accept/<id>.toml: copied |
    | `copy-partial` | `remove_own_tree` releases/<id> → `accept_copy` releases/<id> → `write_atomic` accept/<id>.toml: copied |
    | `verify` | if `staging/<id>/tree` is present: `cleanup_tree` staging/<id>/tree → if `staging/<id>` is present without `tree`: `remove_empty_dir` staging/<id> → `check_links` releases/<id> → `verify_chmod` releases/<id> → `verify_sources` releases/<id> → `distribution_problems` releases/<id> → `static_problems` releases/<id> → `cleanup_build_home` build_home/tmp → `cleanup_build_home` build_home/cache → `transfer_check` releases/<id> → `tree_digest` releases/<id> = mark → `write_atomic` accept/<id>.toml: max(stage, verified) |
    | `admin` | if `admin-python/.staging` is present: `remove_own_tree` admin-python/.staging → if `admin-python/cpython-…` is absent: `install_admin_python` admin-python/cpython-… → if `admin-python/.staging` is present: `remove_own_tree` admin-python/.staging → if `admin/<id>` is present: `remove_own_tree` admin/<id> → `install_admin` admin/<id> → `write_atomic` accept/<id>.toml: admin |
    | `register` | `write_atomic` releases/<id>/release.json → `write_atomic` /etc/df/releases.toml |
    | `activate` | `activate` /opt/df/current |
    | `launcher` | `write_atomic` bin/darkfactory-entry.py → `write_atomic` bin/darkfactory → if `/usr/local/bin` passes the trusted-path policy: `link_command` /usr/local/bin/darkfactory |
    | `commit-config` | `write_atomic` /etc/df/install.toml → `remove_durably` pending.toml |
    | `cleanup` | if the root directory `releases/<id>` is root's: `remove_own_tree` releases/<id> → if the root directory is `df-build`'s: `cleanup_tree` releases/<id> → if `staging/<id>/tree` is present: `cleanup_tree` staging/<id>/tree → if `staging/<id>` is present without `tree`: `remove_empty_dir` staging/<id> → if `admin/<id>` is present: `remove_own_tree` admin/<id> → if the mark is present: `remove_durably` accept/<id>.toml |
    | `rollback` | if id is not in `releases.toml` and the root directory `releases/<id>` is root's: `remove_own_tree` releases/<id> → if id is not in `releases.toml` and the root directory is `df-build`'s: `cleanup_tree` releases/<id> → if id is not in `releases.toml` and `staging/<id>/tree` is present: `cleanup_tree` staging/<id>/tree → if id is not in `releases.toml` and `staging/<id>` is present without `tree`: `remove_empty_dir` staging/<id> → if id is not in `releases.toml` and `admin/<id>` is present: `remove_own_tree` admin/<id> → if id is not in `releases.toml` and the mark is present: `remove_durably` accept/<id>.toml → `remove_durably` pending.toml |
    <!-- install-route-calls:end -->

    The table is a rendering of `render_route_calls()` (rev 8, r10): the full expansion of
    the `ROUTES` of the action with the conditions and the objects of every step, repetitions are not collapsed;
    the `WRAPS` wrappers implement `write_atomic` (`write_mark` — the mark,
    `write_release_json`, `register` — the registry) and `remove_durably` (`drop_mark`).
    It is checked by `r18-local-check/check_plan.py` and the test `test_action_table_is_route_unfolding`.

    The names of the actions and of the functions are checked by a test: the keys of `install_actions` = the set of `Row.action`
    without `""` and `"stop"` (`ACTIONS`). The read of the automaton is `read_for(run) -> Callable[[],
    Facts]`: `read_facts` with `df.admin.admin_ready` (Task 8a) and `L`, the binding is checked by a test
    (R33.F5, I3): `L` is asked only with `intact` (m3), therefore `read_for` does not
    derive `intact` anew — `launcher_ready` = `admin.launcher_ready(layout, id,
    python=<record>.admin_python)` by the registry record (review of PR #628: without a third digest
    of the tree and a walk of the admin Python on every read). `command_ready(layout, release_id) -> bool` (=
    `command_ready_of(layout, id, registry_entry(...))`): no registry record or not
    `intact` (`accept.entry_intact`) → `False`, otherwise `admin.launcher_ready(layout, id,
    python=<record>.admin_python)` — before the registration nothing is read from the unverified
    `admin/<id>`. With the same function the bootstrap checks a working command (by the record of the snapshot,
    without reading the registry), and the route `launcher` writes `release_entry_text(layout, id)` (`0644`)
    and `launcher_text(layout, <the Python of the registry record>, platform)` (`0755`); no record —
    `StepFailed("launcher")`. The text of the entry file is generated from `admin.entry_source(layout, id)` =
    `admin_dir(id)/df/launcher_entry.py` of the id being activated (`entry_text(layout, source)`:
    `O_NOFOLLOW|O_NONBLOCK`, a regular file only, ≤ 1 MiB, UTF-8, exactly one line
    `_ROOT` — otherwise `Refused("launcher")`, for `release_entry_text` — `StepFailed("launcher")`;
    the line `_ROOT = "/"` is a frozen cross-version contract, M13), and `launcher_ready`
    compares with the same source (review of Task 8a, M-1 — fixed, spec §3.9).
    `commit-config` writes `pending.install_text` into `/etc/df/install.toml` (`0644`), then
    `remove_durably(pending.toml)`. If the files of the command of the former release are byte for byte equal to the new ones
    (the same source of the entry file and the same Python), `L` is true already after `activate`, and the automaton
    goes `registered → launched`, skipping `launcher` (9-A C3; in v1 this is always so at
    a reinstallation — the same configuration).
    The command names the Python of one release, therefore a rollback or a resumption to a release with
    another `admin_python` leaves `L` false for this id: the route of the rollback/resumption
    must reach `launcher` for the active id when `L` is false (F16; the entry file does not check
    `sys.executable` against the record — otherwise a recovery through `darkfactory` would
    be closed). Without a trusted `/usr/local/bin` the installation prints the full path of the command. The trusted checkouts
    (`fetch_reference`, Task 7) — before `drive`, in `layout.verify_dir/<repo>` (R33.F34).

    The `uv` settings (spec §3.2, the owner's decision of 22.10, Task 7a): before `run_build` — for
    every repo of the profile `uv_config_problems(refs[r]/pyproject.toml,
    refs[r]/uv.toml or None, refs[r]/uv.lock)` over the trusted checkout. The problems of **all**
    repos — one `StepFailed("build", …)` with the prefix `<repo>:` at every line (the file and
    the key), not the first one (the pattern of Task 2); `run_build` does not start then. The files of the checkout
    are read as data; an unreadable one is a problem of the same list.

    The action `verify` on the final copy is the route `verify`: the route `cleanup_staging`
    (the conditions — whether there is a `staging/<id>/tree` and a `staging/<id>`; an already removed staging — both
    steps are skipped, rev 8 r8), `check_links`, the protocol `verify_chmod`, the checks
    `verify_sources`, `distribution_problems` against the `expected_distributions` from the lock
    of the trusted checkout, `static_problems`; then `cleanup_build_home` for `tmp` and for
    `cache` — separate steps (rev 8, r9: what is already removed — `"absent"`, success), then
    `transfer_check` (it removes nothing).

    Then `tree_digest` must coincide with `mark.tree_digest`, and the mark
    `max(mark.stage, "verified")` is written: with `admin` — with the former `admin_digest` and
    `admin_python` (the mark is not lowered, §3.3). Any problem — `StepFailed` with the list.
  - `run_install(layout, requested: InstallConfig, snap: Snapshot, pending: Pending |
    None, *, fail_after: str | None = None) -> str` — one installation under the lock,
    it returns the id. The order is fixed (I6, M5, M6): `recover_pending`; `generation_begin`
    (on an odd generation — without a write); except for `resume` — `next_release_id`, then
    `new_pending(requested, id, snap.release_id)` (a fresh `run_id`, `install_text =
    dump_install(cfg)`, `install_digest = config_digest(cfg)`) is written atomically; steps 1–3
    (`run_steps`, `fail_after` is the seam of the tests); the checkouts; `uv_config_refusal`;
    `retry_quarantine`; `InstallRun`; `drive`; `generation_end`. **G4** (I9, 9-D1): a refusal of
    `drive` with the step `damaged` **or** any refusal of an action after which the release of the run
    is classified `damaged` (`_now_damaged`: the check after an action stops
    the run with the name of the action, not `damaged`; an error of reading the facts leaves the original refusal)
    becomes `StepFailed("damaged", <the text> + " (stopped: <step>: <detail>)")`;
    `current` and the registry record are read anew as the writer's own changes
    (`accept.current_is(layout, id)`, public): `current` at the release of the run — the text G1(a),
    otherwise — the text G2.
  - I9 (the owner's decision of 23.10, R51–R53; the design `task-9-i9-design.md`), everything in
    `df/install.py`:
    - "a consistent state" — there is no `pending.toml`, and `current` is absent, `intact`,
      or registered and starts with `release.id_prefix(install.manifest_sha,
      platform)` (spec §3.8);
    - **G1** `unfinished_damage(layout, snap, pending) -> str | None` — in `cli._writer`
      right after the check of `read_pending` against the snapshot, before the `pending` filter, `_later`,
      `_requested`, the refusal of a working command, M9 and `run_install`, that is, also before `models
      set`: (a) `pending.toml` exists, `current` = its id, the release is not `intact` (A1–A5 of the design);
      (b) there is no `pending.toml`, `current` is not `intact` and not consistent (H1 of the first installation,
      a manual edit of `install.toml`, `cur` without `reg`). `pending.toml` exists, but `current` is not
      its id — G1 is silent (the ordinary path of §3.8: a retry with a damaged former one). The values
      of the snapshot plus `accept.entry_intact` (the tree and `admin/`), it is computed only when (a)
      or (b) are possible; the refusal changes nothing and is not journaled;
    - **G2** — in `recover_pending`, the branch "the former `current`, the same configuration" (above);
    - **G3** — the order only: M9 (`_close_odd_generation`) is called after G1, so
      the generation is closed only in a consistent state; the `detail` of its `warn` ends with
      `current = <id|none>`;
    - **G4** — in `run_install` (above);
    - `Damage(kind: Literal["switched", "unclosed", "pending"], release_id, run_id,
      current, registered, install, agrees)`, `damage_of(...)` and
      `damaged_refusal(layout, damage) -> str` — one source of the text for G1(a)
      (`switched`), G1(b) (`unclosed`) and G2 (`pending`); the exact texts are pinned by the test
      `test_damaged_refusal_text`. The text names the id, the state and only the remaining steps:
      copies (`pending.toml`, if present, and the journal) outside `/opt/df`, `/etc/df`, `/var/lib/df`;
      remove `pending.toml`; `unlink current` — only when the state would not
      become consistent after the removal (G1(a) not `agrees`; G1(b) always); then the command:
      `BOOTSTRAP init …` without `install.toml` (with the hint "the configuration of the previous attempt is
      install_text in the copy of pending.toml", if there was a `pending.toml`), `darkfactory install
      (if the command refuses — BOOTSTRAP install)` for G2 with `current` at the former one
      (the bootstrap refuses with a working command, M16), otherwise `BOOTSTRAP install`; then
      "do not switch current, do not edit the generation, do not touch releases/, admin/ and
      releases.toml". `BOOTSTRAP = "sudo <python ≥ 3.12> -I -B -S <devtools
      checkout>/df/bootstrap.py"`. No text advises `doctor` (unavailable in this
      state), returning `current` or editing the generation. The refusal M10 is also without `doctor`.
  - `main(argv: Sequence[str], *, mode: Mode, read: ReadResult | None, lock_fd: int | None,
    layout: Layout | None = None) -> int` in `cli.py` (`layout` is the layout of the root of the entry file:
    since Task 14, D2, the entry file passes it, and `writer`/`reader` without it is a program error, code 2;
    the bootstrap does not pass it — then `default_layout()`; the tests pass their own). The set of
    keyword arguments of the call from the entry file and `df.paths.Layout(Path(<root>))`, with which the entry file
    builds the layout from the administrative code, are a frozen cross-version contract, like
    the line `_ROOT` (M13; spec §3.9):
    - `mode`, `read`, `lock_fd` are passed by the entry file of the command (Task 8a). `writer` requires `lock_fd` and
      `Stable`, `reader` — `lock_fd is None`, `bootstrap` — neither; anything else is
      a program error, code 2;
    - the parsing (`_Parser`: `exit_on_error=False`, `error()` raises, N1; `allow_abbrev=False`
      on every parser). The mode derived from the parsed arguments (`parsed_mode`:
      `writer` for `WRITER_COMMANDS` by `(command, rest[0])`) must coincide with
      `launcher_entry.mode_of(argv)`, and `--` anywhere in `argv` is a refusal (9-B I-2;
      `UsageError`, code 2) — before the check of `euid` and any dispatch. A writer subcommand
      in the mode `reader` — code 2 (the entry file did not take the lock); the bootstrap accepts only
      `init`/`install`;
    - `euid == 0` (the seam `cli.ROOT_UID`) for every writer subcommand — before `writer_lock`
      (M14); the configuration of `init` (`--cli NAME=PATH`, every name once) is checked
      in the same place, before the lock;
    - `reader` with `Transitional`: `doctor` — the transitional diagnostics (Task 12), the others — code
      2, «идёт или прервана административная операция: дождитесь её конца; прерванную повторите от root (darkfactory install или darkfactory models set)» (in English: an administrative operation is running or was interrupted: wait for it to end; retry the interrupted one as root (darkfactory install or darkfactory models set));
    - `bootstrap` — only from `df/bootstrap.py`, `read is None`: `main` itself takes
      `writer_lock`, performs `settle_on_acquire` and reads `read_raw`. The absence of the lock
      does not determine the mode. Python ≥ 3.12, the flags `-I -B -S` and the subcommands `init`/`install`
      are checked by `bootstrap.py` itself;
    - the writer path (`_writer`): `parse_snapshot`; `read_pending` exactly once and the check against
      `pending_present`; **G1**; while `pending.toml` exists — only `init`/`install`/`doctor`
      (`PENDING_ALLOWED`, M19), otherwise "incomplete installation: finish with darkfactory
      install"; `models`/`doctor` — `_later` («ещё не реализовано (Task 10/12)» — not implemented yet (Task 10/12); an unknown
      name is a refusal, not a `KeyError`); `_requested`; in the bootstrap — the refusal of a working command
      (M16: no `pending.toml`, `current` exists, the record is `allowed`, `command_ready_of` by
      the record of the snapshot — code 2, "command is working (release <id>): use darkfactory"; Task
      8a F10, there is no `--recover` flag); M9 — an odd generation without `pending.toml` is closed by
      `generation_end` with a `warn` (`run_id="generation"`); `run_install`; the printout "release
      <id> installed; command: <path>" — the link `/usr/local/bin`, only if it points to
      our command, otherwise the full `/opt/df/bin/darkfactory`.

    The subcommands:
    - `init --manifest-repo R --manifest-sha S --profile P --cli NAME=PATH...` — requires
      `euid == 0`; with an existing `install.toml` — code 2, "install already exists: darkfactory
      install". The order: the snapshot from the entry file (or `settle_on_acquire` and `read_raw` in
      the bootstrap), `recover_pending`,
      a new `Pending` (if needed),
      the steps;
    - `install` — the same with the configuration from `pending.toml`, if it exists, otherwise from
      `install.toml`; neither — "no /etc/df/install.toml: start with bootstrap
      init";
    - `doctor` (Task 12);
    - `models` (Task 10).

    The exit codes (M7): 0 — success; 2 — `Refusal`, `UsageError`, `StepFailed`, `TreeError`,
    `ConfigError`, `ManifestError`, `UnsupportedLock`, `OSError`: `darkfactory: <step>:
    <detail>` for `StepFailed`; `darkfactory: <message>` for `Refusal` and
    `UsageError`; `darkfactory: <Type>: <message>` for `TreeError`, `ConfigError`,
    `ManifestError`, `UnsupportedLock`, `OSError` (9-B m3); 3 — `NeedsHuman` (the instruction goes to stderr); 1 — anything else, with a traceback (a program
    error, including `AssertionError`).

- [ ] **Step 1: Failing tests**

```python
def test_next_id_skips_registered_quarantined_and_leftovers(tmp_path): ...
def test_activate_refuses_unregistered_revoked_or_admin_missing(tmp_path): ...
def test_activate_is_atomic_relative_symlink_and_syncs(monkeypatch, tmp_path): ...
def test_clean_pass_walks_rows_in_table_order(fake_world): ...
    # without crashes: the journal of actions = build-dir, build, seal, copy, verify, admin, register,
    # activate, launcher, commit-config
@pytest.mark.parametrize("step", ["manifest", "trusted-paths", "build-user"])
def test_interrupt_prep_step_then_rerun_completes(fake_world, step): ...   # the real run_steps
def test_crash_matrix(fake_world): ...
    # a move of r18-local-check/model.py onto the real code (the classification — the same ROWS, settle —
    # the same FACT_SOURCES): the OS crash model from fake_world numbers the fsutil effects, and **every
    # call of fault_point** is a crash point (the window "visible, not settled"); an OS crash rolls back
    # everything unsettled. The starts are the first installation and an upgrade (the link already exists). For
    # every point of every action — a process crash and an OS crash, up to two in a row; a retry —
    # the real path entry file → settle_on_acquire → main → recover_pending → drive (not drive
    # alone, S1-R6-N1) reaches committed, current, install.toml and the command
    # are consistent; damaged is not reached. The outcome of the cleaner is a branching (S1-R12-N1):
    # fake_world goes through both tree and quarantine; all variants are executed except NOT_MODELED
    # (otherwise a failure); every primitive returns with its change settled; a tree
    # is not lost from the parent and the quarantine at the same time — by the identity of the tree, not by
    # a field (S1-R13-N2: a second tree at the same path does not hide the loss of the first).
    # As built (9-D2, R49 → R55): the engine tests/df/crash_matrix.py (Matrix). A crash
    # point is every fault_point and every sync of the real pass (F5); the POINTS
    # of fault_point of the clean pass are pinned: the first installation 49, the upgrade 26
    # (the upgrade — with a changed entry-file code, so that launcher is executed). Every point is
    # a State snapshot, the branches go from the snapshot, the prefix is not repeated. CI (386 runs,
    # MATRIX_RUNS): depth 1 — every fault_point × {process crash, OS crash} × both
    # starts; depth 2 — "a process crash, then an OS crash at the first sync after
    # the settle_on_acquire of the retry" (F3); another configuration — only where there is no current after
    # the crash (I8); the passes with a failed cleaner (the outcome quarantine) × 2. The expected id
    # of the retry is named explicitly (9-C C7: the id of the run; after commit — the next one; SECOND — for
    # another configuration). A point where the release is damaged under pending is a failure (i9 == []).
    # All modeled variants, all SYNC_PARENTS parents and all cases of
    # sync_twin_cases() are executed. Depth 1 at all sync points, the full enumeration
    # (FULL_CHUNKS cover exactly range(POINTS[start])) — slow only; depth 2 at
    # the sync points of the retry is not enumerated anywhere
@pytest.mark.parametrize("dropped", ["etc_df", "opt_df", "releases", "release_root",
                                     "staging", "admin", "opt_bin", "local_bin"])
def test_crash_matrix_settle_twins(fake_world, dropped): ...
    # settle without the directory dropped → test_crash_matrix finds a counterexample (its absence is
    # a failure of the test); install and accept are not mandatory for safety (§3.3 "Local
    # check"), but are part of settle. As built (R55): every twin that expects
    # a counterexample is, in CI, a pinned schedule in both directions (the rule in place —
    # no counterexample; removed — there is one), PINNED_RUNS. REDUNDANT on the real code (a finding of
    # 9-D2, the rule stays): release_root (the only fact is the mode of the root; it is masked by
    # verify_chmod and the parent sync of release.json at register —
    # test_crash_matrix_release_root_masking) and admin (masked by the own syncs of
    # install_admin and remove_own_tree — test_crash_matrix_settle_admin_masking); their
    # enumeration is slow, test_crash_matrix_redundant_twins
@pytest.mark.parametrize("start", ["first-install", "upgrade"])
@pytest.mark.parametrize("window", ["releases.toml", "bin/darkfactory", "usr-local-link"])
def test_visible_unsynced_then_retry_then_os_crash(fake_world, start, window): ...
    # S1-R5-N1: a process crash after rename, before the sync_dir of the parent; a retry; an OS crash before
    # the next settling → current → a registered intact release, the command exists,
    # pending.toml is removed only after it
@pytest.mark.parametrize("mode", ["writer", "bootstrap"])
@pytest.mark.parametrize("window", ["releases.toml", "tree-removal"])
def test_rollback_with_unsynced_fact_then_os_crash(fake_world, mode, window): ...
    # I8: writer — main(mode="writer") directly, an isolated check of recover_pending
    # (through the entry file another configuration with pending is unreachable: init refuses with
    # install.toml, install takes the configuration from pending.toml).
    # S1-R6-N1, the real path entry file/bootstrap → main → recover_pending (not drive):
    # releases.toml — a process crash after rename, before the sync of /etc/df; tree-removal — after
    # the removal of the tree, before the sync of releases/. A retry with another configuration → a rollback → an OS crash →
    # there is no unregistered tree without pending.toml
@pytest.mark.parametrize("trees", ["release", "admin", "release+admin"])
def test_rollback_durable_before_pending_removed(fake_world, trees): ...
    # S1-R7-N1, the path entry file/bootstrap → settle_on_acquire → recover_pending → cleanup →
    # remove_durably(pending): the trees are durable before the rollback starts (including a root 0755);
    # an OS crash right after the removal of pending.toml, before the next drive → not a single
    # root tree of the id without pending.toml. The twins: the protocol remove_own_tree without the sync_dir
    # of the parent (releases/, then admin/) → there must be a counterexample
    # (test_rollback_durable_twin_without_parent_sync[releases|admin])
@pytest.mark.parametrize("case", ["after-tmp", "after-cache", "both-absent", "root-0700"])
def test_verify_retry_after_build_home_cleanup(fake_world, case): ...
    # S1-R9-N1, the real path drive → verify → cleanup_build_home → transfer_check:
    # an interruption after the removal of tmp (after cache; both absent from the start; the root
    # releases/<id> returned to 0700) → a retry up to committed; cleanup_build_home gives
    # "absent"; the observer: not a single root access inside build_home
def test_cleanup_build_home_absent_differs_from_error(fake_world): ...
    # find: the code 0 and empty → "absent"; a code ≠ 0 (no access to build_home) → StepFailed;
    # launched=False → StepFailed; none of them is "absent"
def test_admin_python_rename_then_os_crash(fake_world): ...
    # S1-R10-N2: an interruption after the rename of Python before sync_dir(admin_python), then an OS crash →
    # a retry: settle → no Python → the route admin: remove_own_tree(.staging), the installation,
    # remove_own_tree(.staging) → committed; A is not true in any iteration without Python
def test_upgrade_keeps_shared_admin_python(fake_world): ...
    # S1-R10-N2: the Python of the profile is already installed by the former release → the route admin skips
    # install_admin_python; the former release and its admin/<id> are not touched; A is true
@pytest.mark.parametrize("prim", sorted(ABSENT_OK))
def test_crash_matrix_absent_ok_twins(fake_world, prim): ...
    # prim rejects an absent object → for cleanup_build_home test_crash_matrix gives
    # a refusal of the retry of verify (the form r9); for cleanup_tree — it passes (all calls are under
    # conditions), as in r18-local-check/twins.py; anything else is a failure. As built (R55):
    # cleanup_build_home — a pinned schedule in CI in both directions; the passing
    # cleanup_tree — slow. The retry form r9 in a world without repos coincides with the first verify
    # (there is no build_home/cache), it is itself held by test_verify_retry_after_build_home_cleanup
def test_verify_retry_after_staging_removed(fake_world): ...
    # S1-R8-N1: verify removed staging/<id>, chmod 0755 is done, the process crashed before the mark;
    # a retry by the real path entry file/bootstrap → copied → verify: the steps of cleanup_staging
    # are skipped by the conditions, the installation completes
def test_rollback_with_staging_container_then_os_crash(fake_world): ...
    # S1-R8-N1: a durable staging/<id> (with tree and without), a retry with another configuration →
    # the route rollback → an OS crash right after the removal of pending.toml → no remainder of the id
@pytest.mark.parametrize("step", [(r, i) for r, s in ROUTES.items()
                                  for i, (g, *_) in enumerate(s) if g])
def test_crash_matrix_route_guard_twins(fake_world, step): ...
    # the condition of the step step is considered true → test_crash_matrix gives a refusal of the primitive on
    # an absent object; the exceptions of the model are exactly GUARD_NOT_NEEDED from
    # r18-local-check/twins.py (S1-R10-N3): ("cleanup", 1) — after the step r=root there is no
    # object, cleanup_tree of an absent one is "removed"; ("launcher", 2) — in the matrix
    # /usr/local/bin is trusted, a forced truth changes nothing; the false branch
    # is checked by test_usr_local_link_only_when_trusted (Task 8a). On the real code
    # (9-D2 F1, R55) the literal of the test is only the second one: the cleanup_tree of the rollback first requires
    # a ready df-build account for an absent tree too, therefore the first condition is needed and
    # its twin expects a counterexample. CI — 11 pinned schedules in both directions
@pytest.mark.parametrize("case", sync_twin_cases())
def test_crash_matrix_protocol_twins(fake_world, case): ...
    # case = (protocol, variant, step[, parent]) — a source shared with twins.py (S1-R13-N3);
    # the sync step is substituted by an empty one (for a protocol from SYNC_PARENTS — only when called with this
    # parent) → test_crash_matrix gives a counterexample exactly with case ∈ SYNC_NEEDED; otherwise
    # it passes (covered by the settle after the action); for example, ("cleanup_tree", "tree", 2,
    # "releases") — a counterexample, ("cleanup_tree", "tree", 2, "staging") — no.
    # As built (R55): those expecting a counterexample — 12 pinned schedules in CI in both
    # directions; two of them are caught only by an OS crash at a sync point (F5) —
    # remove_own_tree of the parent admin_python and remove_empty_dir of staging; their schedules
    # are pinned by name (Schedule.anchor: the first sync of staging/.quarantine after
    # the 3rd or 4th write of accept/<id>.toml), the answer unreachable means "re-pin", not
    # a defect. The passing ones (covered by the settle after the action, 9-C C2) — slow
def test_crash_matrix_acquire_twin(fake_world): ...
    # settle_on_acquire is substituted by an empty one → test_crash_matrix finds a counterexample (its absence
    # is a failure of the test); the model is twins.py "no settle_on_acquire". As built: the form
    # no-op — a pinned schedule in CI in both directions (the same as that of settle releases);
    # the form without the id-dependent directories of pending.toml (9-C C1) is REDUNDANT on the real code:
    # before drive they are read only by the conditions of the rollback route, and the primitive of every step settles
    # its result before the removal of pending.toml (test_crash_matrix_acquire_twin_id_paths, slow)
@pytest.mark.parametrize("point", ["member", "mid-copy"])
def test_crash_inside_copy_then_rerun(fake_world, point): ...
@pytest.mark.parametrize("after", ["activate", "launcher", "commit-config:install.toml"])
def test_crash_after_activation_completes_same_id(fake_world, after): ...
    # a retry: the same id, the command is installed, install.toml = pending, pending is removed last
@pytest.mark.parametrize("mark", ["verified", "admin"])
@pytest.mark.parametrize("crash", ["process", "os"])
def test_os_crash_model_keeps_only_synced_effects(fake_world, mark, crash): ...
    # fsutil substituted: effects without a sync are rolled back → a retry does not skip transfer-check and admin
@pytest.mark.parametrize("action", ["activate", "commit-config"])
def test_crash_after_activate_before_journal_done(fake_world, action): ...
    # M19: in Task 9 — by the facts (committed, without a done record in the journal); the half
    # "doctor: level 1 by the facts" is Task 12 (test_level1_ignores_journal)
def test_resume_with_other_config_rolls_back(fake_world): ...
    # an interruption after build; a retry of init with another manifest_sha → the tree is cleaned, a new id
def test_registered_unactivated_survives_rollback(fake_world): ...
def test_rollback_after_unsynced_admin_removal_then_os_crash(fake_world): ...
    # the counterexample of the model r4: a process crash after the removal of admin/<id> without sync_dir(admin);
    # a retry with another configuration (a rollback); an OS crash → admin/<id> did not come back (settle)
def test_rollback_after_verify_chmod(fake_world): ...
    # an interruption after chmod 0755 in verify; a retry with another configuration → the tree is removed
def test_reader_interleaved_with_install_commit(fake_world): ...
    # a reader between the read of current and of install.toml; the installation fully moves to B →
    # the reader gets the snapshot A as a whole or a refusal, but not a mix; the installation does not wait for the reader
def test_process_crash_after_current_rename_then_os_crash(fake_world): ...
    # a process crash between the rename of current and sync_dir(opt); a retry; then an OS crash of the model
    # after commit-config → current and install.toml are consistent (the counterexample of r3-local-check)
def test_install_actions_cover_rows(): ...
def test_action_table_is_route_unfolding(): ...
    # from Task 7 (R33.F4): the keys of install_calls(...) == route_leaves() ∪ WRAPS; the block
    # install-route-calls in the docstring of install_actions == render_route_calls()
@pytest.mark.parametrize("name", sorted(ROUTES))
def test_routes_match_table_with_real_calls(fake_world, name): ...
def test_uv_config_refused_before_build_lists_all_repos(fake_world): ...
    # Task 7a/§3.2: two repos — [tool.uv] exclude-newer in one, uv.toml in the other →
    # StepFailed("build") with both files and keys; not a single launch of run_as(df-build)
def test_release_json_distributions_from_the_accepted_tree(fake_world): ...
    # I4 (renamed): distributions_declared == the lists that distribution_problems
    # accepted on the same tree, read in a fresh context of the run; registry —
    # index: "not declared"; lock_sha256 — from the trusted checkout (M12)
    # R33.F3: the test_routes_match_table of Task 7 with all real calls (install_calls),
    # without the LATER_LEAVES stubs; the same python_key as that of install_actions
def test_read_facts_binds_admin_predicates(fake_world): ...
    # R33.F5: drive reads the facts with df.admin.admin_ready and launcher_ready
def test_install_digest_is_one_value(fake_world): ...
    # from the final review of Task 7 (M1): the install_digest with which read_facts reads
    # the marks == the config_digest(install) under which acceptance_calls writes them; one
    # value is passed to both explicitly; the twin with different values — drive stops at
    # the first post check (fail-closed)
def test_home_found_by_retry_is_settled_before_ready(fake_world): ...
    # from Task 5 (R21, R33.F22). S1-R6-N1: rename_noreplace → a process crash → a retry
    # (settle_on_acquire) → ready → an OS crash → the home directory is in place; the twin without
    # settle_on_acquire — there is no directory
def test_rollback_failure_names_its_step(fake_world): ...
    # 7-D2: a TreeError of the wrappers remove_own_tree / remove_empty_dir outside drive (rollback)
    # comes without the name of the step — recover_pending names the step of the refusal
def test_generation_even_after_success_and_rollback(fake_world): ...
def test_init_lock_loser_changes_nothing(fake_world): ...   # a second init with a busy lock: the files of /etc/df and /var/lib/df are byte for byte the former ones
def test_init_refuses_existing_install(fake_world): ...
@pytest.mark.parametrize("entry", ["bootstrap", "darkfactory"])
@pytest.mark.parametrize("config", ["same", "other"])
def test_init_with_pending_first_install(fake_world, entry, config): ...
    # S1-R7-N3: the first installation is interrupted before commit-config (no install.toml, pending.toml
    # exists): init with the same configuration continues the same id; with another — a rollback and a new id.
    # I8: entry=bootstrap — so; entry=darkfactory (interrupted after activate) — same and other
    # continue the same id, the requested configuration is not applied, a warn in the journal
def test_init_with_pending_and_install_toml_refused(fake_world): ...
    # pending.toml and install.toml exist → init code 2, "install already exists: darkfactory install";
    # the files are byte for byte the former ones
def test_commands_refuse_while_pending(fake_world): ...     # models set → code 2
    # M19: by the common filter before the dispatch; models is a stub until Task 10
def test_init_requires_root(monkeypatch): ...               # euid≠0 → code 2, "sudo required"
# moved from Task 8a (F4, F10, F16)
def test_entry_raw_fields_match_df_state(): ...
    # launcher_entry.RAW_FIELDS == the fields of the real df.state.RawSnapshot
@pytest.mark.parametrize("run", ["bootstrap-init", "writer-upgrade", "writer-resume"])
def test_main_rereads_nothing(fake_world, run): ...
    # the snapshot from the entry file; a spy on os.open/os.readlink/os.stat/os.lstat: the parts of the snapshot in main
    # are read only from the allowlist I2 (Interfaces, state.py), pending.toml —
    # read_pending exactly once; a reader — not a single one
def test_install_committed_without_local_link(fake_world, capsys): ...
    # local_bin=trusted is false → link_command is not called, L is true without the link, the installation
    # reaches committed and prints the full path /opt/df/bin/darkfactory
def test_bootstrap_refuses_healthy_command(fake_world): ...
    # current, allowed, intact, L → code 2 "use darkfactory"; a broken command
    # (L is false) or pending → the bootstrap continues
def test_reader_mode_refuses_writer_subcommand(fake_world): ...
    # main(["install"], mode="reader", ...) → code 2
def test_rollback_to_other_admin_python_rewrites_launcher(fake_world): ...
    # F16: a rollback to a release with another admin_python → the route reaches launcher, L is true
def test_entry_text_from_activated_admin_code(fake_world): ...
    # review of Task 8a, M-1: the entry file is written from the admin/<id>/df/launcher_entry.py of the id being activated;
    # launcher_ready compares with the same one — the bootstrap checkout and the code of the former release are not a source

# As built — added by the parts 9-A…9-D2 (beyond the list above)
# test_release.py (9-A): next_id_names_are_exact (M1), next_id_broken_registry_refused,
# activate_crash_after_rename_leaves_only_current, activate_reuses_one_temporary_name,
# release_json_schema_fields_and_mode, release_json_replaces_the_builders_file (N3),
# release_json_needs_the_release_dir, release_json_refused_unless_the_copy_is_the_marks,
# register_appends_an_allowed_entry, register_refuses, register_wrappers_name_their_step,
# rollback_calls_are_the_route_unfolding,
# rollback_without_build_uid_refuses_a_foreign_tree (I5),
# rollback_never_runs_as_build_user_before_it_is_ready and its positive twin
# rollback_runs_the_cleaner_when_the_account_is_ready (9-A I-1),
# clean_pass_routes_match_table_with_real_calls (D3: together with the test_routes_match_table
# of Task 7 on all real calls), command_ready_reads_nothing_before_registration,
# command_ready_uses_the_entry_python, read_facts_asks_l_only_when_intact (m3),
# launcher_without_registry_entry_refused, install_run_guards_its_invariants,
# install_run_platform_is_the_hosts, python_declared_survives_a_new_process_after_verified
# (I4). Nearby: test_admin.py (launcher_ready against the source of the release, a bad source),
# test_launcher_entry.py (entry_text from the source), test_accept.py (the python_declared
# of the mark, entry_intact), test_drive.py (M4/M5 of the journal).
# test_state.py (9-B): the parts of the snapshot, a bad current, a link instead of a part, a snapshot
# of a reader with pending — a refusal.
def test_trust_order_before_any_execution(fake_world): ...
    # I6, a spy test: step 1 → step 2 → step 3 → fetch_reference → uv_config_refusal →
    # retry_quarantine → drive; not a single git/uv/tar before a successful step 2; the positive
    # control is test_commands_run_as_df_build_only_after_step2
def test_rollback_needs_trusted_parents(fake_world): ...
    # I7: an untrusted /opt → StepFailed("trusted-paths") before any removal
def test_rollback_judges_an_absent_parent_by_its_ancestor(fake_world): ...
    # 9-B I-1: there is no /opt/df, /opt is untrusted → a refusal, pending.toml is intact, there is no rollback line
@pytest.mark.parametrize("side", ["opt", "etc"])
def test_step2_judges_an_absent_dir_by_its_ancestor(fake_world, side): ...
def test_step2_refuses_a_linked_dir(fake_world): ...                # "not a directory"
def test_build_user_step_runs_nothing_as_df_build_before_ready(fake_world): ...   # M4
def test_odd_generation_without_pending_is_closed(fake_world): ...  # M9
def test_third_current_is_refused(fake_world): ...                  # M10, without doctor
def test_pending_text_and_digest_are_one_value(fake_world): ...     # M8
def test_pending_must_match_the_snapshot(fake_world): ...           # I2
def test_argv_forms_never_split_mode_and_dispatch(fake_world): ...
    # 9-B I-2: 11 forms × 3 modes — `--` before and after the subcommand, an option before the subcommand,
    # an abbreviation, a prefix of the subcommand, a repetition, an empty argv, models set: code 2 without
    # a traceback, run_install is not called, var is not created
def test_check_mode_refuses_any_disagreement(): ...
def test_exit_codes(fake_world): ...           # M7; "<Type>: message" for a refusal without a step
def test_bootstrap_proceeds_over_a_revoked_release(fake_world): ...
def test_damaged_first_install_names_pending_then_current(fake_world): ...
    # renamed (I9 §5.6): "remove pending" comes before "unlink current"
# test_crash_model.py (9-C): the rules R1–R9 of the OS crash model and its limits L1–L4.
# test_crash_windows.py (9-C), beyond the list above:
# rollback_durable_twin_without_parent_sync, created_home_is_durable_before_ready,
# fsutil_is_the_models, prep_dirs_keep_their_modes_across_os_crash,
# lock_dirs_keep_their_modes_across_os_crash,
# account_created_through_main[process|os] (9-C Minor 8: the real create_build_user and
# verify_build_user through main; only the path of the host's platform — Linux in Task 13).
# test_crash_create.py (9-C, the class "what is created is in its final form"):
@pytest.mark.parametrize("crash", ["process", "os"])
def test_lock_and_step2_every_crash_position(fake_world, crash): ...
    # every position of the lock phase and of step 2 (106 points of the model, 27 df calls, the number
    # is pinned): there is no visible name with a non-final mode; a retry reaches drive; after
    # one more OS crash the directories, the lock and pending.toml are in the final modes
@pytest.mark.parametrize("crash", ["none", "process", "os"])
def test_setgid_parents_never_leave_a_setgid_dir(fake_world, crash): ...
    # R9 of the model (Linux, the inheritance of S_ISGID): /opt and /var/lib — 2755; a retry reaches
    # drive, the directories are exactly in their modes, the operator's directories are not touched
def test_step2_widens_roots_narrower_dirs_only(fake_world): ...
def test_pending_written_then_entry_retry_then_os_crash(fake_world): ...
# test_fsutil.py (9-C, 9-D1): the twins of make_dir/create_file at every position;
# test_every_fs_mutation_is_accounted_for — every FS change in df/*.py (the os.open flags
# by content) is accounted for in FS_SITES with a reason; test_every_process_start_is_named —
# every process launch is accounted for in SUBPROCESS_CREATORS (the limit of the guard: what the processes
# themselves do, code outside df/*.py and calls from another module it does not see — the docstring).
# test_install_i9.py (9-D1; the design task-9-i9-design.md §5; every refusal: code 2,
# "darkfactory: damaged:", the id of the release, without doctor; the files of /etc/df, /var/lib/df and current
# are equal before and after; there are no fetch_references, run_as or steps 1–3):
@pytest.mark.parametrize("state", ["first-A2", "first-A4", "first-A5", "reinstall-A4",
                                   "reinstall-A5"])
def test_i9_switched_damaged_refused(fake_world, state): ...
    # G1(a) on four paths of one state: writer install, bootstrap install, bootstrap
    # init with the same and another configuration; unlink — exactly for the first installation before A5
def test_i9_switched_damaged_admin_entry_then_bootstrap(fake_world): ...
@pytest.mark.parametrize("pending", [True, False])
def test_i9_switched_unregistered(fake_world, pending): ...
def test_i9_bare_pending_deletion_first_install_refused(fake_world): ...
    # G1(b); the generation stayed odd, there is no generation warn line (G3)
def test_i9_bare_deletion_and_even_generation_first_install_refused(fake_world): ...
def test_i9_bare_deletion_first_install_other_config_refused(fake_world): ...
    # a manual edit of install.toml to another sha — "not consistent with it", unlink
def test_i9_switch_back_only_refused_early(fake_world): ...   # G2 before the steps and the network
def test_i9_registered_damaged_before_activate_refused_early(fake_world): ...
def test_i9_models_set_refused_first(fake_world): ...   # G1 before the pending filter and _later
def test_i9_backstop_uses_fresh_current(fake_world): ...
def test_i9_backstop_damage_during_resume(fake_world): ...
    # "(stopped: launcher: active → damaged)"
def test_i9_backstop_before_activate_names_g2(fake_world): ...
@pytest.mark.parametrize("unreadable", [False, True])
def test_i9_backstop_keeps_other_failures(fake_world, unreadable): ...
    # G4 is not wider than needed: a refusal of an action over an intact release stays its own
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
    # R53: code 0, a new id <sha12>-<plat>-3 ≠ R; activate and drive — only with the new id;
    # the record of R in the registry did not change (registered, inactive)
def test_i9_resume_intact_unaffected(fake_world): ...
def test_i9_rollback_other_config_unaffected(fake_world): ...
def test_damaged_refusal_text(): ...            # the exact texts G1(a)/G1(b)/G2, 9 cases
def test_damaged_refusal_never_advises_doctor(): ...
# test_crash_matrix.py (9-D2), beyond the six tests above (CI, except those marked slow):
def test_crash_matrix_settle_admin_masking(fake_world): ...
@pytest.mark.parametrize("pair", ["activate", "install_admin/3", "link_command",
                                  "accept_copy/4"])
def test_crash_matrix_drive_settle_masking(fake_world, pair): ...
    # the settle of a drive iteration: everything in place — no; only the sync of the pair removed — no
    # (it is covered by the settle of drive); both removed — a counterexample. verify_chmod/1 and
    # install_admin_python/3 it does not cover (they are masked by register and
    # install_admin_python/1)
def test_crash_matrix_release_root_masking(fake_world): ...
    # verify_chmod/1 and release.json removed — no; the settle of release_root as well — a counterexample
def test_crash_matrix_acquire_twin_id_paths(fake_world): ...          # slow, REDUNDANT
def test_crash_matrix_twin_hunts(fake_world, twin): ...               # slow
def test_crash_matrix_redundant_twins(fake_world, twin, phase): ...   # slow
def test_crash_matrix_full(fake_world, chunk): ...                    # slow, 1 704 runs
def test_crash_matrix_sync_points(fake_world, start): ...             # slow, F5
def test_crash_matrix_quarantine_branches(fake_world, start): ...     # slow
def test_crash_matrix_all_cleaners(fake_world, start): ...            # slow
    # CI branches the retry with a failed cleaner only for releases; slow — all of them
```

`fake_world` is a fixture of `tests/df/conftest.py`. It substitutes only the lower operations (rev 8,
r10, S1-R10-N1): the launch mechanism of `run_as`/`spawn_as` (like `fake_layout`), `pkill`/`ps`
inside `reap_user_processes`, `os.fchown`/`os.chown`, `uv` (a fixture executable file
for `install_admin_python`), and also what is external to the intake: `fetch_reference`,
`create_build_user`, `verify_build_user`, `whoami_as`. The leaves of the routes (`cleanup_tree`,
`cleanup_build_home`, `install_admin_python`, `receive_tree`) are real. The fixture
lays out a fixture release tree under `Layout(tmp_path)` on top of `fake_layout` (Task 7):
the fictitious `build_uid` and the seam `fsutil.owner_uid` (R33.F1). The OS crash model
is a wrapper over `fsutil`: it remembers unsynced changes and rolls them back on
a "crash".

As built (9-C, 9-D2): `fake_world` = `make_fake_world(make_fake_layout(…))` —
`World` (`tests/df/install_world.py`: the installation stubs, `writer` — the writer half of
the entry file, `entry` — the real path of the entry file `launcher_entry.acquire → take_snapshot → main`,
`bootstrap`, `crash_at`, `kill_at`, `killed`, `retry`; the functions `interrupt`,
`committed_problems` — a successful run is settled as a whole, nothing unsettled, —
`at_rest_problems`) plus `CrashModel` (`tests/df/crash_model.py`). The rules of the model (its docstring; spec §3.3
"Synchronization"): R1 a sync of a file settles the content, the mode and the owner, not the name
(a bare `fsync` of a file on macOS does not count); R2 a sync of a directory — its entries and its
mode/owner, not the descendants (`chmod`/`chown` is settled only by a sync of the object
itself); R3 `sync_tree`; R4 an OS crash leaves what is settled, a settled name without
a sync of the object comes back "as it was born"; R5 a name settled in two directories
comes back in both; R6 an OS crash is a new boot (`boot_id`); R7 a process crash leaves
the files as they are and cancels what the handlers of the dying code did; R8 only the root of the world
is modeled; R9 (optional) the Linux inheritance of `S_ISGID`. The limits L1–L4 are named
in the same place. A retry after a crash goes through the entry file when `current` exists. The API for the matrix: `points`,
`trap`/`untrap`, `drop_syncs`, `snapshot`/`restore`, `os_crash`, `unsynced`,
`is_durable`, `identity`, `durable_names`. In `test_crash_matrix.py` the world is per module (the base passes are shared, every
test resets the counters with `Matrix.reset`). The slow tests (`@pytest.mark.slow`) are not
selected by default (`addopts = "-m 'not slow'"` in `pyproject.toml`); the run is
`uv run --frozen pytest -q -m slow tests/df` (about 90 minutes, in chunks ≤ 590 s); a slow
test named only by node id without `-m slow` is deselected (code 5). Every test prints and
asserts its own number of runs (a literal). The literals of the model `r18-local-check`
(`GUARD_NOT_NEEDED`, `ABSENT_NOT_NEEDED`) are copied with their provenance stated and are not
imported (M20).

- [ ] **Step 2–4:** FAIL → implement → PASS
- [ ] **Step 5: Commit** `feat(df): install transaction, registration, activation, init/install`
  (as built: the commits of the parts 9-A…9-D3, one PR for the whole Task 9, R48).

### Task 10: Models — `models.toml`, `darkfactory models list|set`

**Files:**
- Create: `df/models.py`
- Modify: `df/cli.py` (the subcommand `models`)
- Test: `tests/df/test_models.py`

**Interfaces:**
- Consumes: `writer_lock`, `generation_begin`, `generation_end` (Task 4); `Snapshot`
  (Task 9) — `models list` takes `models.toml` from the passed snapshot and does not read the file itself;
  `write_atomic` (Task 1).
- From Task 9 (decided, 9-B I-2, 9-D1): `models set` is reached only through the parsed
  mode — `cli.parsed_mode` must coincide with `launcher_entry.mode_of(argv)`, `--` in
  `argv` is already rejected, therefore the `rest` of the subcommand `models` never starts with `--`.
  The dispatch replaces the stub `cli._later("models")` (`LATER["models"]`), but goes
  **after** the guard I9 G1 (`install.unfinished_damage` in `cli._writer`) and the filter of
  `pending.toml` (`PENDING_ALLOWED`): `models set` with a damaged release under
  an unfinished installation refuses with `damaged`, with a `pending.toml` — "finish with
  darkfactory install" (the tests `test_i9_models_set_refused_first`,
  `test_commands_refuse_while_pending` stay green with the real subcommand).
- Produces:
  - `ROLES: tuple[str, ...] = ("interview", "author", "reviewer", "executor-review",
    "edge-check", "judge")`.
  - `ROLE_CONTEXT: Mapping[str, str]` (decision No. 3) — the only table; the future
    launchers (stage 2) import it from here.
  - `HARNESSES = ("claude", "codex")`.
  - `SUPPORTED_PARAMS: Mapping[str, frozenset[str]] = {"claude": frozenset(), "codex":
    frozenset()}` — the parameters that the adapter (Task 11) can pass. A parameter outside the set
    is a `ConfigError` at `parse_models` and `models set` (rev 8 §3.6).
  - `ModelChoice(harness: str, model: str, effort: str | None, params: Mapping[str, str])`.
  - `ModelsConfig(default: Mapping[str, ModelChoice], products: Mapping[int,
    Mapping[str, ModelChoice]])` — the product key is `repository_id`.
  - `parse_models(text: str) -> ModelsConfig` — pure parsing (rev 8, r5): the readers
    pass `snap.models_text`; `load_models(path) -> ModelsConfig` =
    `parse_models(path.read_text())` — only on the writer path of `models set` under the lock;
    `dump_models(cfg) -> str`. The schema `df/models/v1`;
    the tables `[roles.<role>]` and `[products."<repository_id>".roles.<role>]`; an unknown role,
    harness or key — `ConfigError`.
  - `resolve(cfg: ModelsConfig, role: str, product: int | None) -> tuple[ModelChoice, str]`
    — `(choice, source)`, the source is `"common"` or `"product <id>"`; a role without a choice —
    `ConfigError`.
  - `config_hash(choice: ModelChoice) -> str` — the SHA-256 of the canonical JSON (the keys
    are sorted).
  - CLI:
    - `darkfactory models set <role> --harness H --model M [--effort E] [--param k=v]...
      [--product ID]` — `euid == 0`. The read, the change and the `write_atomic` go under
      `writer_lock` and between `generation_begin`/`generation_end` (Task 4), the other records
      do not change;
    - `darkfactory models list [--product ID] [--json]` — the columns: role, harness, model, effort,
      source, check state (from Task 11; before it — `not checked`).

    `--product` of an unknown product: if `products.toml` is absent — "product not
    registered (stage 3)", code 2.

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
def test_concurrent_sets_of_two_roles_both_persist(tmp_path): ...  # two processes; the loser of the lock retries or gets code 2, no record is lost
def test_env_does_not_override(monkeypatch, tmp_path):
    monkeypatch.setenv("DF_MODEL_AUTHOR", "x"); monkeypatch.setenv("ANTHROPIC_MODEL", "y")
    assert resolve(parse_models(P.read_text()), "author", None)[0].model == "claude-opus-5-5"
def test_list_columns_text_and_json(tmp_path, capsys): ...
def test_list_uses_snapshot_text_only(tmp_path, capsys): ...
    # models list receives the snapshot A; models.toml is replaced by B; audit hook: no open of
    # models.toml; the output is by A
def test_set_requires_root(monkeypatch): ...
```

- [ ] **Step 2–4:** FAIL → implement → PASS
- [ ] **Step 5: Commit** `feat(df): models.toml and models list/set`

### Task 11: Model probes

**Files:**
- Create: `df/probe.py`
- Modify: `df/models.py` (the check state in `list`)
- Test: `tests/df/test_probe.py`, `tests/df/test_probe_isolation.py` (the marker `harness`),
  `tests/df/fixtures/probe/{claude-ok.json,claude-error.json,claude-http500.json,
  codex-ok.jsonl,codex-neterr.jsonl,codex-http500.jsonl}` (real outputs),
  `tests/df/harness_world.py` (the sentinel trees of hooks, MCP, configs are built during
  the test: they contain absolute tmp paths, therefore there is no static `fixtures/probe/sentinel/`),
  `tests/df/harness_stub.py` (a local stub of the provider)
- Create (upon Step 3): `docs/evidence/2026-10-24-df-probe-isolation.md`

**Interfaces:**
- Consumes: `ModelChoice`, `ROLE_CONTEXT`, `config_hash`, `resolve` (Task 10); `run_as`
  (Task 5); `InstallConfig.approved_cli` (the harnesses `claude`, `codex` are approved CLIs,
  §3.10).
- Produces:
  - `ADAPTER_VERSION = "2"`; `PROBE_PROMPT = "Reply with the single word OK."`.
  - `Exclusion(argv: tuple[str, ...], env: Mapping[str, str])` — the elements of the pinned
    call that, by Step 3, exclude an unobservable source (§3.6). There are no other kinds of conditions:
    a condition depending on the way of authorization, the account or the settings of the organization
    is not representable, and such a profile is not supported.
  - `ManagedSource(kind: Literal["file", "mdm", "server"], locator: str, observable: bool,
    allowed_digests: frozenset[str], excluded_by: Exclusion | None)`.
  - `exclusion_holds(ex: Exclusion, argv: Sequence[str], env: Mapping[str, str]) -> bool` —
    `ex.argv` is contained in `argv` as a contiguous subsequence, and every pair of `ex.env`
    is in `env` with the same value.
  - `HarnessProfile(version: str, argv: Callable[[Path, ModelChoice], list[str]],
    auth_files: tuple[str, ...] | None, managed: tuple[ManagedSource, ...],
    isolation_verified: bool)`. `auth_files = None` means `backend_unknown`.
  - `HARNESS_PROFILES: Mapping[tuple[str, PlatformName, str], HarnessProfile]` — the key is
    `(harness, platform, the SHA-256 of the executable file)` (§3.6 "Admission"). The hashes and the lists
    `managed` are filled in by Step 3; before it the table is empty, and the probes are not supported. The candidates
    for Step 3, both versions with `isolation_verified=False`:
    - `("claude", "2.1.301")` — the candidate argv: `[h, "-p", "--model", m, "--output-format",
      "json", "--max-turns", "1", "--setting-sources", "<the value by Step 3>",
      "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--tools", "",
      *(["--effort", e] if e else []), PROMPT]`;
      `auth_files`: Linux — `(".claude/.credentials.json",)`, macOS — `None` (the keychain);
    - `("codex", "0.163.0")` — the candidate argv: `[h, "exec", "--ignore-user-config",
      "--ignore-rules", "-c", 'cli_auth_credentials_store="file"', "-c", "mcp_servers={}",
      "-m", m, "--json", "--skip-git-repo-check", "--ephemeral", "--sandbox", "read-only",
      *(["-c", f'model_reasoning_effort="{e}"'] if e else []), PROMPT]`;
      `auth_files = (".codex/auth.json",)` on both platforms — the store is pinned
      by the flag.
  - `admit(harness: str, path: Path, platform: PlatformName, *, argv: Sequence[str], env:
    Mapping[str, str]) -> HarnessProfile | str` — the admission of §3.6, **without executing
    anything**. `argv` and `env` are exactly those that will be passed to the launch of the probe (formed before
    the admission by `ModelChoice` and the role):
    1. `path` is an approved CLI; the final target is a regular file with the Mach-O/ELF magic (a script →
       "not supported: installed as a script");
    2. the SHA-256 of the target → the profile; no profile → "not supported: unknown executable
       <sha>";
    3. `isolation_verified` is false → "not supported: isolation not confirmed";
    4. `managed_context(profile)`: every observable source is absent or its hash ∈
       `allowed_digests`; a present unconfirmed or unreadable source is a refusal; for
       an unobservable source `excluded_by` is mandatory and `exclusion_holds(excluded_by,
       argv, env)` is true, otherwise a refusal.

    A string is the reason of the refusal; the harness is then not executed even once. **There is no separate launch of
    `--version`** (§3.6, rev 8, r4): the `harness_version` of the record is the `profile.version`
    of the profile pinned to the SHA-256.
  - `managed_context(profile) -> tuple[str | None, list[str]]` — `(the digest of the observable
    sources, the problems)`.
  - `PARAM_FLAGS: Mapping[str, Mapping[str, Callable[[str], list[str]]]]` — the same set of
    keys as `SUPPORTED_PARAMS` (Task 10; empty in v1). A parameter without an record — `ConfigError`
    before the launch.
  - `probe_cwd_problems(layout: Layout) -> list[str]` — `layout.probe_cwd` exists,
    belongs to root, is empty. Neither in it nor in its parents is there `.claude`, `CLAUDE.md`,
    `AGENTS.md`, `.codex`, `.git`.
  - `ProbeParse(ok: bool, actual_model: str | None, error: str | None)`;
    `parse_output(harness: str, stdout: bytes) -> ProbeParse`:
    - claude — one JSON object; `is_error` is false → `ok`; `actual_model` is the only key of
      `modelUsage`, otherwise `None`;
    - codex — JSONL; the event `turn.completed` → `ok`, `actual_model = None`;
    - an unparsable output — `ok=False`, `error="answer not parsed"`. The output of the role is not
      accepted as "checked".
  - `AuthObservation(tracking: Literal["tracked", "unavailable"], reason: Literal["no_file",
    "unreadable", "backend_unknown"] | None, files: tuple[dict[str, object], ...])`;
    `observe_auth(profile: HarnessProfile, home: Path) -> AuthObservation`. The states:
    - `backend_unknown` — `profile.auth_files is None`; the files are not read at all;
    - `tracked` — at least one pinned file is read; `files = [{path, mtime_ns,
      sha256}]`;
    - `no_file` — there is not a single pinned file;
    - `unreadable` — the file exists, but reading it failed.

    The content of the files is not stored.
  - `ProbeRecord` → JSON `schema = "df/probe/v1"`. The fields:
    - `role`, `product`, `time`;
    - `harness`, `harness_version`, `adapter_version`, `isolation = "verified"`;
    - `requested_model`, `actual_model` (`null` = "not reported"), `effort` (`"default"`,
      if not set), `params`, `config_hash`, `executable_sha256`, `managed_digest`;
    - `auth_tracking` (`"tracked"` or `"unavailable: <reason>"`), `auth_files`;
    - `outcome ∈ {confirmed, not_confirmed}` (only the result of the call), `reason`.
  - `run_probe(role: str, product: int | None, cfg: ModelsConfig, install: InstallConfig,
    layout: Layout, *, runner=run_as) -> ProbeRecord | str`. A string is "not checked:
    <reason>" or "not supported: <reason>"; there is no launch of the harness then.
    The order:
    1. the OS role exists (before stage 2 — no → "not checked: role df-exec not created (stage
       2)");
    2. the harness is approved;
    3. `probe_cwd_problems` is empty;
    4. forming `argv = profile.argv(path, choice)` and `env = {HOME: the home of the role, PATH:
       the directory of the harness + /usr/bin:/bin, LANG: C.UTF-8}` — before the admission the profile is taken only
       as data by the SHA;
    5. `admit(..., argv=argv, env=env)` — the admission without execution; a string → "not
       supported: <reason>";
    6. the launch: `runner(ROLE_CONTEXT[role], argv, env=env, cwd=layout.probe_cwd,
       network=True, timeout=120)` — the same `argv` and `env` that passed the admission. This is
       the only call of the harness; `harness_version = profile.version`.

    A timeout or a network error → `not_confirmed`, `reason` starts with "access not
    confirmed". The record is `layout.probes_dir/<role>.json` or
    `<role>@<repository_id>.json`, `0644` root.
  - `ProbeStatus(text: str, current: bool)`; `probe_status(rec: ProbeRecord | None, choice:
    ModelChoice, *, harness_version: str | None, auth: AuthObservation | None,
    executable_sha256: str | None,
    managed_digest: str | None) -> ProbeStatus`. The first matching rule:
    1. no record → `not checked`, `current=False`;
    2. `harness_version` or `auth` equal `None` → `data unavailable: sudo required`,
       `current=False`;
    3. `config_hash`, `adapter_version`, `harness_version` or
       `executable_sha256`, `managed_digest` changed → `stale: <field>`, `current=False`;
    4. the observability changed: the `tracking` or the `reason` of the record ≠ the current ones, in either direction →
       `stale: auth`, `current=False`;
    5. both sides are `tracked`, the files differ → `stale: auth`, `current=False`;
    6. `outcome = not_confirmed` → `not confirmed: <reason>`, `current=False`;
    7. `outcome = confirmed`, `tracking = unavailable` → `successful probe <time>; authorization
       freshness not established`, `current=False`;
    8. `outcome = confirmed`, `tracking = tracked` → `confirmed <time>`, `current=True`.

    In the JSON output of `models list` and `doctor` — the fields `status`, `current`, `auth_tracking`, not
    only the text.
  - CLI: `darkfactory doctor --probe-models [--product ID]` — `euid == 0`; probes for all
    roles (for a product — for the roles with its choice).

- [ ] **Step 1: Failing tests (unit)**

```python
def test_argv_claude_and_codex_exact(): ...
def test_unverified_version_never_launches(monkeypatch): ...
    # isolation_verified=False → the runner is not called even once, the result is "not supported: …"
def test_unknown_executable_never_launched(monkeypatch, tmp_path): ...
    # an unknown SHA-256 → the runner is not called even once
def test_single_launch_without_version_call(monkeypatch): ...
    # a spy runner: exactly one call, its argv/env are the objects that passed admit; not a single
    # call with --version; the harness_version of the record = profile.version
def test_script_install_unsupported(tmp_path): ...       # #!/usr/bin/env node → "installed as a script"
@pytest.mark.parametrize("case", ["present-unapproved", "unreadable", "unobservable-not-excluded"])
def test_managed_context_blocks_before_launch(monkeypatch, case): ...
@pytest.mark.parametrize("formed,launched", [("with-exclusion", True),
                                             ("without-exclusion", False),
                                             ("env-differs", False)])
def test_exclusion_checked_on_actual_invocation(monkeypatch, formed, launched): ...
    # one SHA and profile; the runner is called exactly once (the probe) only with launched
def test_launch_uses_admitted_argv_env(monkeypatch): ...   # the runner received the same objects
def test_exclusion_type_has_no_free_text(): ...   # the fields of Exclusion are only argv and env
def test_probe_cwd_with_project_file_in_parent_refused(tmp_path): ...
def test_parse_claude_reports_actual_model(): ...
def test_parse_codex_model_not_reported(): ...
def test_unparsable_output_not_confirmed(): ...
def test_network_error_is_not_confirmed_not_forbidden(): ...   # reason.startswith("access not confirmed")
def test_role_user_missing_is_not_checked(monkeypatch): ...      # "not checked: role df-exec not created (stage 2)"
def test_backend_unknown_ignores_readable_file(tmp_path): ...    # the macOS profile of claude: the file exists → still unavailable: backend_unknown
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
- [ ] **Step 3: Check of the isolation on real harnesses** (`tests/df/test_probe_isolation.py`,
  the marker `harness`; locally and in CI with harnesses of the needed versions installed). Without
  paid calls: the request goes to a local HTTP stub. For claude — `ANTHROPIC_BASE_URL`
  with a test key in the env of this test only; for codex — the provider through `-c` to
  the stub. The scenarios for every version:
  - in the `HOME` of the role lie sentinel hooks, a user config with another model, effort and
    provider, an MCP server — none of them fires (the sentinel files are not created);
  - the stub received a request with the model from `ModelChoice`;
  - a project config in a parent of `cwd` has no influence; with a neutral `probe_cwd` the check
    `probe_cwd_problems` is empty;
  - codex: a substitution of `auth.json` changes the fingerprint, and the keyring is not used (`file`
    is pinned).

  - the managed sources: for each one from the list `managed` verify that it is really
    read before the launch (a file, an MDM profile through `defaults read`/a plist on macOS). For
    server delivery — find the argv/env elements that exclude it **under any way of
    authorization**, and record them as an `Exclusion`; the evidence refers to the same `Exclusion`.
    None found — the profile is not supported.

  The final argv, the SHA-256 of the executable file of every platform and the list `managed`
  are recorded into `HARNESS_PROFILES`.
  `isolation_verified=True` is set by a separate commit **only** for the versions that passed, with
  a reference to the evidence. Did not pass — it stays `False`, and the probes of this version are "not supported".
- [ ] **Step 4: Commit** `feat(df): explicit model probes with verified harness isolation`

**Outcome of Task 11 (the owner's decision of 24.10, verbatim):** «Task 11 принимается как реализация механизма допуска, выполнения и учёта проб. Claude 2.1.309 и Codex 0.163.0 остаются неподдерживаемыми; харнессы не запускаются. Живая приёмка модельных ролей не пройдена. Изменение гарантии для серверной политики рассматривается отдельно, для каждого харнесса» (in English: Task 11 is accepted as an implementation of the mechanism of admission, execution and accounting of probes. Claude 2.1.309 and Codex 0.163.0 remain unsupported; the harnesses are not launched. The live acceptance of the model roles is not passed. A change of the guarantee for the server policy is considered separately, for every harness). The profiles of claude 2.1.309 and codex
0.163.0 (macOS arm64) are pinned with `isolation_verified=False`; the flip was not made. The tests on
real harnesses — the marker `harness`, only on request (`pytest -m harness`). Moved:
the Linux profiles and the live acceptance of the probes as the roles — Task 13 and stage 2; the README — a limitation (Task 14).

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
- From Task 9 (decided, R52, 9-C):
  - `doctor` replaces the stub `cli._later("doctor")`; in the reader mode with
    `Transitional` and with a `pending.toml` it shows the transitional state.
  - With damaged **administrative** code or a `current` without a registry record the entry file
    refuses before importing the code, therefore `doctor` is unavailable there (spec §3.8 "Damage
    under an unfinished installation"). The refusals I9 and M10 do not refer to `doctor` and will
    not: Task 12 does not change their texts (`test_damaged_refusal_never_advises_doctor`).
    With a damaged release tree (`admin/<id>` is intact) `doctor` starts and must
    report `release.digest: broken`, and with an open transaction — the transitional
    state, not level 1.
  - The half "`doctor`: level 1 by the facts" of the Task 9 test
    `test_crash_after_activate_before_journal_done` is here (`test_level1_ignores_journal`).
- Produces:
  - `Check(id: str, status: Literal["ok", "broken", "not checked", "data unavailable"],
    reason: str, time: str)` (the listing of Step 1 carries `"broken"` as the literal `"нарушено"`).
  - `doctor_main(read: ReadResult, layout: Layout, *, euid: int, as_json: bool) -> int` —
    `Transitional(g)` → "level 1: not reached — install.transitional: <the text of
    `cli._TRANSITIONAL`>" (R69: the text of Task 10 — «идёт или прервана административная
    операция: дождитесь её конца; прерванную повторите от root (darkfactory install или
    darkfactory models set)», in English: an administrative operation is running or was interrupted:
    wait for it to end; retry the interrupted one as root (darkfactory install or darkfactory
    models set)), in JSON `{"level1": "not reached",
    "state": "transitional", "generation": g}`; the parts of the snapshot are not used. `Stable` →
    `parse_snapshot(..., mode="reader")` → `level1_checks`. The exit code is the same as that of
    an unreached level 1 (R68: 0 — reached, 2 — not reached, 1 — a program error).
  - `level1_checks(snap: Snapshot, layout: Layout, *, euid: int) -> list[Check]` — §3.8,
    **facts only**, the journal is not read; the configuration and the registry — only from `snap`. The set of ids:
    - `install.pending` — there is no `pending.toml`; there is one → `broken: transitional state,
      finish with darkfactory install`;
    - `etc.schemas` — the texts of the snapshot (`install`, `models`, `releases`) are parsed; the other
      names of the directory `/etc/df` — by the listing of the directory, without opening the files of the snapshot: a file of a schema
      of a stage > 1 — `not checked (stage N)`; an unknown file — `broken`;
    - `release.active` — `current` → an `allowed` record;
    - `release.digest` — the recomputation (`release_digest`, Task 7: only
      `release.json` is excluded) = `release.json` = `releases.toml`; otherwise `broken: release
      damaged`;
    - `release.admin` — `admin_ready(layout, snap.release_id,
      expected_admin_digest=snap.entry.admin_digest,
      expected_python=snap.entry.admin_python)` — both versions from the record of the snapshot (rev 8, r11);
    - `release.inputs` — the `manifest_sha`/`profile` of the release = `install.toml`;
    - `release.perms` — the tree is root's, without group or other write, without setuid, without an ACL
      (`acl_present_path`; an error → `data unavailable`);
    - `release.boundary` — `static_problems(release_dir, platform, expected)` is empty, where
      `expected = {r: expected_entrypoints(release_dir/"src"/r)}` for every repo of the release,
      and only after `release.digest` is in order: `src/<r>` equals the trusted
      checkout (proven by `verify_sources` at the intake and pinned by the digest, R40/F14);
    - `trusted.paths` — `trusted_path_problems` for `/opt/df`, `/etc/df`, `/var/lib/df`,
      the administrative Python and the command;
    - `cli.approved`;
    - `build.user` — `verify_build_user` is empty.

    Separately, without influence on the level: `staging.quarantine` — a warning if
    `staging/.quarantine` is not empty. All checks read one `Snapshot` (Task 9) obtained
    by the entry file of the command in the reader mode (Task 8a): without the lock, by the generation counter.

    Without root (`euid != 0`) the checks that require reading closed files give `data
    unavailable: sudo required`.
  - `level1_reached(checks) -> bool` — all are `ok`, except `not checked (stage N)` for the files of
    later stages.
  - `render_brief(checks) -> str` — "level 1: reached" or "level 1: not reached —
    <id>: <reason>" (the first blocking one; in the listing of Step 1 —
    `"уровень 1: не достигнут — release.digest"`); `render_json(checks, probes) -> str`.
  - The models section is shown separately: role → `probe_status`. Without root — `data
    unavailable: sudo required`. The models are not part of level 1 (§2.4: the probes are level 2).
  - A warning: a coincidence of `(harness, model)` for `author` and `reviewer` — the line
    "warning: author and reviewer models are the same"; it does not affect the level (§3.6).

- [ ] **Step 1: Failing tests**

```python
def test_clean_install_level1_reached(fake_installed): ...
def test_tampered_file_breaks_digest(fake_installed):   # §3.8 "a substituted file"
    (rel / "src/devtools/README.md").write_text("x")
    c = {x.id: x for x in level1_checks(snap(L), L, euid=0)}
    assert c["release.digest"].status == "нарушено"
    assert render_brief(...).startswith("уровень 1: не достигнут — release.digest")
def test_doctor_transitional(fake_installed): ...      # Transitional(7) → JSON state=transitional
def test_level1_uses_passed_snapshot_only(fake_installed): ...
    # the snapshot A is passed; then install.toml, models.toml, releases.toml and current change to
    # B; the real chain main(read=Stable(A)) → doctor_main → level1_checks and
    # the models section is called, with all nested helpers (admin_ready, parse_models); audit hook:
    # no open of install.toml/releases.toml/models.toml/pending.toml and no readlink of current;
    # the result is by A (S1-R5-N2)
def test_level1_ignores_journal(fake_installed): ...
    # the journal is empty or without activate: done → level 1 is reached; a forged done without current → not reached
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
    # from Task 8a (F4): the real entry file `darkfactory-entry.py` (a subprocess, -I -B -S) with
    # an odd generation → the code "level 1 not reached", JSON {"level1": "not reached",
    # "state": "transitional", "generation": g}
```

- [ ] **Step 2–4:** FAIL → implement → PASS
- [ ] **Step 5: Commit** `feat(df): doctor level 1 from facts and model probe display`

### Task 13: Acceptance of stage 1 — root tests and CI on both platforms

**Files:**
- Create: `tests/df/observe.py` (the observer of OS-level root accesses, §3.8 rev 8 r5),
  `tests/df/root_world.py` (the root world: the layout, the approved CLI, the pin, `df-build`;
  R83/R88/R90/R91), the root tests in four files instead of one `test_acceptance_root.py`
  (R73): `tests/df/test_platform_root.py` (the platform primitives: `sudo -l`, the account, the ACL,
  the loader, an untrusted CLI, setgid) and `tests/df/test_acceptance_root_{install,copy,
  account}.py` (the rows of §3.8 by groups), `tests/df/ci_step0.py` (the facts of Step 0 of the runner),
  `tests/df/ci_junit.py` (the check of the junit of the root run), `tests/df/fixtures/proj/` (a minimal
  uv project: `[project.scripts] dfprobe = "dfprobe:main"`, one dependency with a platform
  marker, the build-backend `hatchling`, `uv.lock`), `.github/workflows/df-stage1.yml`
- Modify: `pyproject.toml` (the markers `root` and `network` next to `slow` and `harness`;
  `addopts` excludes `network` too; R77), `tests/df/conftest.py` (the root gate
  `pytest_collection_modifyitems`, the fixtures `root_world`/`controls`, `DF_REQUIRE_PINNED_UV`;
  R77/R78), `.github/workflows/ci.yml` (`uv` 0.11.23), `tests/df/test_admin.py`
  (`DF_NETWORK_TESTS` → the marker `network`), `tests/df/fixtures/sudo-l/*` (the texts captured in CI;
  R74)
- Create: `docs/evidence/2026-10-26-df-stage1-acceptance.md` (upon the run)

**Interfaces:**
- Consumes: `install_steps`, `run_steps`, `drive`, `install_actions`, `level1_checks`,
  `seal`, `accept_copy(_hook=…)`, `receive_tree(_hook=…)`, `cleanup_tree`,
  `retry_quarantine`, `classify`, `run_as`, `spawn_as`, `whoami_as`, `main`; the lines
  `sync-note` of the journal of `drive` (Task 7, R33.F10) and `distributions-note` of the step `verify`
  (Task 7a).

The root tests (`@pytest.mark.root`) are skipped unless `os.geteuid() == 0` and
`DF_ROOT_ACCEPTANCE == "1"` hold. The layout is `Layout(<R>)`, `<R>` = `<base>/df-acc-<pid>/r<n>`,
every level is root `0755`, `<base>` = `/private/var/tmp-df` (macOS) or `/var/tmp-df`
(Linux); the parents pass the policy of §3.10 (R83). Every host path in the tests below
(`/opt/df/...`, `/usr/local/bin/df`, `/opt` and `/var/lib` with `2755`) is a path under `<R>`;
the tests do not change the system directories of the runner (R84). The pin of the profile points to a local
bare repo of root with the fixture project and is substituted bypassing `parse_profile` by replacing
`install._profile` (R91): `file://` on Linux, `git daemon` on `127.0.0.1` (`git://`) on
macOS, where git refuses a `file://` of a foreign owner — the rule "github.com only" is checked
in Task 2, the fetch of a sha from GitHub — by the `network` test `test_fetch_reference_sha_from_github`
(R79). The user `df-build` is a real one, created by `create_build_user`.

**The positive controls — the shared fixture `controls`** (§3.8). Before any negative
test:
- `whoami_as("df-build")` = the record of `accounts.toml`;
- a write into `build_home` as `df-build` passes;
- the control address (a local HTTP server on the external interface of the runner) is reachable as
  `df-build` with `network=True`.

A failure of a control is `pytest.fail("infrastructure: …")`, not a skip and not a PASS. Every
negative test additionally requires `RunResult.launched`.

**The observer of root accesses** (`tests/df/observe.py`, §3.8 "The observation", rev 8 r5;
R92/R93/R98/R101):
- `observe_root_access(sources: Sequence[Path], *, control: Path, workdir: Path, scope:
  Path | None = None, record: Path | None = None) -> ContextManager[Observation]`;
  `Observation.status: Literal["observed", "unobserved"]`, `reason`, `violations:
  list[Access]`, `limits` (the forms that the observer of this OS does not see),
  `Observation.watch(path)` — a source that appeared in the course of the run (`releases/<id>` at
  `fchown`, a tree in the quarantine; R93); `Access(pid: int, euid: int, op: str, path: str, exe:
  str)`;
- the matching (R98): by the identity `(st_dev, st_ino)` of the objects of the source, enumerated by
  `lstat` before the entry and at `watch()`, and by the path in its spelling on disk (aliases of case and
  of Unicode normalization are a refusal); the chain of the parents of every source passes
  `trusted_path_problems`, it, the spelling and the identity are checked at the entry and at the exit
  (a change — `unobserved`);
- Linux — `auditctl` with the key of the run: `-a always,exit -F arch=b64 -S <SYSCALLS> -F
  dir=<directory> -F euid=0 -k <key>` for every source, the directory `control` and (optionally)
  `scope`; `SYSCALLS` — `creat, execve, execveat, getdents, getdents64, open,
  open_by_handle_at, openat, openat2`; a `never`/`exclude` rule on the host or a growth of `lost` —
  `unobserved`; the events — `ausearch -k … --format raw` after leaving the context; the rules
  are removed in `finally`;
- macOS — `eslogger open readdir exec --format json` (Endpoint Security), launched
  detached (it mutes the events of its own parent); a violation is an object under a source or
  with its identity and `audit_token.euid == 0`; a gap in `global_seq_num` — `unobserved`;
- the positive control (R92) — a unique label that the observer itself creates in
  a separate directory `control` (not in the builder's tree) at the entry and as the last action at
  the exit; no `auditctl`/`eslogger`, no rights (TCC Full Disk Access for `eslogger`), the label is not
  seen, events are lost, a failure of `ps` or a live root descendant at the exit →
  `status="unobserved"`;
- the allowed operations over the pinned parent (`fstatat`, `renameat`, `unlinkat` by
  the name of the tree) are not such events; a removed source is observed through the parent
  with the exclusion of only its exact path and the named operations (13-D);
- every form that the observer does not see is named in `Observation.limits` and is moved
  into the evidence (R101); the review does not look for a new form.

Step 0 records the names of the events of `eslogger --list-events` and the support of `-F dir` for the list
of system calls on the OS versions of CI. A twin of the observer with `status="unobserved"` —
`pytest.xfail("observer unavailable: the guarantee of §3.3 is not confirmed")`; a test of the intake,
of the cleanup or of a route with `status="unobserved"` — `pytest.fail`; the evidence writes "not
confirmed" for this guarantee; this is not a PASS. The Python audit hook remains an additional
local control (Task 5).

- [ ] **Step 1: Tests by §3.8, one per row**

The layout by files (R73): the account, the decoy account and the Linux path through `main` —
`test_acceptance_root_account.py`; the copy, the intake, the cleanup and the quarantine at the level of the leaves (R89) —
`test_acceptance_root_copy.py`; the clean installation, the route, the release and the command —
`test_acceptance_root_install.py`; the canary of the gate, the twins of the observer, a broken
`run_as`, `sudo -l`, an untrusted CLI, setgid, the ACL and the loader residuals —
`test_platform_root.py`.

```python
def test_clean_install_reaches_level1(root_world): ...
@pytest.mark.parametrize("action", ["build-dir", "build", "seal", "copy", "verify", "admin",
                                    "register", "activate", "launcher", "commit-config"])
def test_rerun_after_interrupt(root_world, action): ...   # an interruption inside the action, a retry of drive
def test_real_tar_from_build_user_accepted(root_world): ...
    # tar as df-build through spawn_as → receive_tree: the record of the root, long/non-ASCII names,
    # both links; the digest of the result = the digest of the source
def test_clean_pass_walks_automaton_in_order(root_world): ...
@pytest.mark.parametrize("point", ["member", "mid-copy"])
def test_crash_inside_accept_real_fs(root_world, point): ...
@pytest.mark.parametrize("after", ["activate", "launcher"])
def test_crash_after_activation_real_fs(root_world, after): ...   # a retry: the same id, the command exists, pending is removed
@pytest.mark.parametrize("stop_after", ["intent", "attr:*", "home-mkdir", "home-chown",
                                        "home-rename"])
def test_partial_account_creation_resumed(root_world, stop_after): ...
    # a retry up to ready; then whoami_as("df-build") = the recorded UID/GID (S1-R5-N3).
    # attr:* — a real stop after every command of the ACCOUNT_ATTRS of this OS (macOS:
    # after RecordName and every dscl attribute; S1-R6-N2) — a check of the boundary of the OS
    # primitives of §3.3: a partial record is visible, a retry writes only what is missing
@pytest.mark.parametrize("case", ["record-before-intent", "partial-with-conflicting-gid"])
def test_conflicting_record_not_adopted(root_world, case): ...
    # a pre-existing foreign record / a partial record with a foreign PrimaryGroupID → StepFailed,
    # the record is not touched
def test_foreign_home_dir_not_adopted(root_world): ...
    # a pre-existing directory of root at the home path → StepFailed, the directory is not touched
def test_tamper_after_install_doctor_broken(root_world): ...
@pytest.mark.parametrize("race", ["dir-to-link", "link-retarget", "file-to-fifo",
                                  "hardlink-root-only-file", "saved-fd-writer",
                                  "growing-file", "growing-tree"])
def test_live_writer_during_copy(root_world, race): ...
    # the writer is a real df-build process, the synchronization is through _hook.
    # The expectation: a TreeError or the result as an ordinary tree; the root-only sentinel did not get into the result
    # (the tar as df-build did not read it); observe_root_access(the sources) along the whole path —
    # the launch, the classification, seal, the intake, the cleanup: violations are empty, status="observed";
    # the limits are respected; the producer has finished; an open of the destination as df-build → EACCES
@pytest.mark.parametrize("twin", ["root-child-cat", "root-ctypes-open", "prepare-dir-reopen"])
def test_root_access_observer_twins(root_world, twin): ...
    # prepare-dir-reopen (S1-R8-N2): a prepare_dir that reopens releases/<id> by
    # path after fchown gives a violation; the real prepare_dir in the scope of the observation (the boundary
    # is fchown) — violations are empty, status="observed"
    # the twins S1-R5-N4 on both OSes: a root descendant /bin/cat reads a file of the source and
    # discards the data; a root process reads a file through ctypes libc.open — both give
    # a violation; the sentinel is then absent from the result (the Python audit hook lets both through)
def test_tar_failure_as_root(root_world): ...
    # R33.F35: the root variant of the tar refusal test of Task 7 — a file unreadable for df-build;
    # bsdtar breaks the stream off with the stderr "tar: (null)" (the refusal is right, the text is poor —
    # record it in the evidence), GNU tar — a non-zero code (2)
def test_cleanup_of_000_tree(root_world): ...
    # df-build creates a non-empty tree, sets 000 on the root and the nested directories and
    # stops: the primary cleanup in releases/, the retry of the quarantine and the cleanup in
    # build_home remove the tree; observe_root_access — as above (S1-R4-N4, S1-R5-N4);
    # GNU find on Ubuntu
def test_forked_producer_reaped_via_spawn_as(root_world): ...
    # the tar as df-build through the real spawn_as is substituted by a wrapper that spawns
    # the producer and does not wait for it: after receive_tree there are no processes with the UID of df-build,
    # the partial copy root 0700 remained (S1-R10-N3), writer_lock is free — on both OSes
    # (S1-R4-N3); the next darkfactory install removes it by the route copy-partial
def test_gnu_padding_with_small_pipe(root_world): ...
    # Ubuntu: F_SETPIPE_SZ = 4096, GNU tar -b 64 (a record of 32 KiB): the stream is taken in without a refusal
    # by the deadline; the padding is included in max_stream_bytes
def test_silent_producer_released(root_world): ...
    # the tar as df-build is substituted by "writes 1 KiB and sleeps": a refusal by the deadline, the df-build process is killed,
    # the partial copy root 0700 until the next launch; after the command exits writer_lock
    # is free; a retry with a working tar — copy-partial removes it and reaches committed
def test_cleanup_of_growing_tree_quarantined_within_budget(root_world): ...
    # a df-build writer creates files faster than find -delete: within budget+ε the remainder is in
    # .quarantine, the installation goes on; the audit of the root operations — as above
def test_quarantine_removed_by_next_install(root_world): ...
    # the writer is stopped → the next installation (retry_quarantine) removes the remainder
def test_build_user_after_seal_cannot_touch_destination(root_world): ...
    # a df-build process starts after seal: it reads and changes staging (as intended), but cannot
    # open releases/<id> for writing; the result is taken in as an ordinary tree or a refusal
@pytest.mark.parametrize("target", ["/etc", "../../..", "{LR}/../../../../etc/passwd", "chain"])
def test_dangerous_link_in_artifact_refused(root_world, target): ...
def test_internal_absolute_links_survive_rename_and_copy(root_world): ...
def test_missing_entrypoint_and_broken_help_refused(root_world): ...
def test_runs_after_build_dir_and_cache_removed(root_world): ...      # dfprobe --help as df-build without the network
def test_boundary_on_real_release(root_world): ...
    # R40/F9, §2 of the preflight check of Task 8: the real static_problems and transfer_check
    # over a release built by build.py, on both OSes; on Ubuntu record what is measured on macOS
    # but not on Linux: the linking of the PBS interpreter with libpython3.X.so.1.0 (RUNPATH
    # $ORIGIN/../lib) and whether lib/libpython3.X.so.1.0._pth is read then; the RPATH/RUNPATH
    # of the wheels of core (manylinux .libs, a soname without RPATH); the threshold of uv's switch to the sh trampoline;
    # the sys.path of both launches (h); the composition of python/<key>/bin of PBS on Linux — measured
    # by the controller on 22.10 (a one-off VM podman amd64, uid 1000, uv 0.11.23, `uv python
    # install 3.12.13`): the same 14 names as on macOS; in the same place python/ = {.gitignore, .lock,
    # .temp, the alias link, the directory of the key}, python/<key> = {BUILD, bin, include, lib,
    # share} — as on macOS, there is no python/<key>/lib/lib on Linux; CI confirms it again;
    # the forms of the text of the links of venv and home: the controller measured on Linux amd64 on 22.10 (podman,
    # uid 1000, uv 0.11.23) with the argv of the build (`uv python install --no-bin <key>`, `uv sync
    # --locked --no-editable --no-default-groups --project … --python
    # <rel>/python/<key>/bin/python3.12`) — the same forms with the alias and the same home as on
    # macOS: the pins are measured on both OSes, CI confirms; the $ORIGIN of a library
    # loaded through a file link in another directory (glibc takes the directory of the load path,
    # (c) — the real directory; review of Task 8, round 1, nit 5). A divergence from the rules
    # (c)/(h) is a finding, not an edit of the test
@pytest.mark.parametrize("case", ["uid0", "admin-group", "foreign-home", "not-in-accounts"])
def test_preexisting_build_user_refused_before_build(root_world, case): ...
    # a separate decoy account; not a single build process is launched
@pytest.mark.parametrize("case", ["builder-owned-parent", "intermediate-link", "acl-write"])
def test_untrusted_cli_refused_before_exec(root_world, case): ...
@pytest.mark.parametrize("target", ["release", "journal", "etc", "admin"])
@pytest.mark.parametrize("op", ["create", "write", "rename", "delete", "chmod"])
def test_build_user_cannot_modify(root_world, controls, target, op): ...
    # on control objects created by the test; the paired operation in build_home passes
def test_entrypoint_has_no_network(root_world, controls): ...
    # the control address: with network=True reachable, with network=False — a connection error
def test_broken_run_as_fails_suite(root_world, monkeypatch): ...
    # run_as always returns 1 → controls fails with "infrastructure", not a PASS
def test_darkfactory_command_works_and_is_immutable(root_world): ...
    # /opt/df/bin/darkfactory doctor and models list work; two launches do not change the digest of admin and of the release
def test_no_df_in_path(root_world): ...   # neither /opt/df/bin/df nor /usr/local/bin/df is created
def test_admin_python_on_real_host(root_world): ...
    # Task 8a, F1/F8: on both OSes the real install_admin_python as root — the exact key
    # build.python_key (on Linux — the build variant that uv chose: the key matched, A
    # is true, a retry of the route does not loop), the check of the whole tree passes; after
    # rename sys.prefix == admin_python/<key>, not a single link points into .staging;
    # a corrupted download through a local mirror is rejected. Linux was not measured before this
    # run — a divergence from the rules F1/F7/F8 is a finding, not an edit of the test
def test_step2_and_lock_under_setgid_parents_real_linux(root_world): ...
    # from Task 9 (9-C I5, RC2-C1): Ubuntu, a real FS — /opt and /var/lib with 2755; bootstrap
    # init reaches committed; the directories of step 2 and of the lock chain are exactly in their
    # modes (without S_ISGID), the operator's directories are not touched. In Task 9 it is checked only
    # by emulation (R9 of the model); a divergence is a finding
@pytest.mark.parametrize("crash", ["process", "os"])
def test_account_created_through_main_linux(root_world, crash): ...
    # from Task 9 (9-C Minor 8, 9-D1 concern 5): the real create_build_user/useradd and
    # verify_build_user through bootstrap init (main) on Ubuntu; an interruption after the rename
    # of the home directory, a retry through main — committed; in Task 9 only the path
    # of the host's platform (macOS) is executed
def test_linux_loader_residuals(root_world): ...
    # from Task 5 (R26, the owner's decision of 22.10): the Linux guarantee of approved_cli_problems is not
    # confirmed before this run — measure the residuals of the loader model: the subdirectories
    # glibc-hwcaps/tls of the system directories and the records of ld.so.cache outside ld.so.conf (the
    # ld.so.conf with include itself the code already walks);
    # the approved CLI on Ubuntu does not pull a library past SYSTEM_LIB_DIRS; a divergence is
    # a finding, not an edit of the test
```

- [ ] **Step 2: Where the root run goes.** Only in one-off dedicated environments macOS
  arm64 and Ubuntu x86_64, preferably CI (Step 3); on a human's working machine — no.
  The command of the run (R76: root does not rewrite the `.venv` and the `uv` cache of the runner; the last step
  of the cell): `sudo env "PATH=$PATH" HOME=<root's own directory> UV_CACHE_DIR=<its own cache>
  DF_ROOT_ACCEPTANCE=1 DF_REQUIRE_PINNED_UV=1 PYTHONDONTWRITEBYTECODE=1 uv run --frozen
  --no-sync pytest -p no:cacheprovider -q -m root tests/df`; after it
  `tests/df/ci_junit.py` checks the junit: the canary `test_root_gate_open` passed, the root gate
  skipped nothing, every collected root test is in the junit.
  The two outcomes are not mixed:
  - **the positive controls** (`controls`, above) go before any negative test; their
    failure is `pytest.fail("infrastructure: …")`, the run is failed as a whole, the guarantees are not
    derived;
  - **the OS observer is unavailable** (`Observation.status == "unobserved"`: no
    `auditctl`/`eslogger` or rights, a loss of events, an invisible label): a twin of the observer —
    `xfail`, a test of the intake, of the cleanup or of a route — `pytest.fail` (the run is failed); the guarantee
    "root does not access the objects of the source" in the evidence is "not confirmed"; it needs
    a separate one-off test machine, a PASS of the other tests does not replace it.
- [ ] **Step 3: Workflow `df-stage1.yml`.** The matrix `macos-15` (arm64; `macos-14` is being removed by
  GitHub on 2 November 2026) and `ubuntu-24.04` (x86_64). The first step of every cell is an explicit
  check of the architecture: `test "$(uname -m)" = arm64` / `test "$(uname -m)" = x86_64`;
  a mismatch is a failure, not a skip.
  - The actions are pinned by the same SHAs as in `ci.yml`; `permissions: contents: read`;
    `persist-credentials: false`.
  - The steps: `uv python install 3.12` → `uv sync --frozen` → the ordinary
    `uv run --frozen pytest -q -m 'not slow and not harness' tests/df` (with `network`) →
    the root run from Step 2 (the controls are inside it, before the negative tests).
  - macOS (R96): before the tests root selects the Command Line Tools (`xcode-select -s
    /Library/Developer/CommandLineTools`), the verdict is the `approved_cli_problems` of df itself;
    otherwise the `/usr/bin/git` of the image leads into `/Applications/Xcode_*.app` (uid 501, a group with
    write), and df rightly refuses it.
  - `uv` is pinned to `UV_PINNED_VERSION` (0.11.23) both here and in `ci.yml` (Task 8a): otherwise
    `test_uv_refuses_corrupt_download` is skipped in CI, and `install_admin_python`
    refuses by `UV_ADMIN_CONFIRMED`; `DF_REQUIRE_PINNED_UV=1` turns such a skip into
    a failure (R78). The markers `root` and `network` are registered in `pyproject.toml` (R77),
    `addopts` excludes `network` from the local runs and `ci.yml`; the opt-in `DF_NETWORK_TESTS`
    of the test `test_admin_python_relocation_precondition` (Task 8a, F9) is replaced by the marker
    `network`, and the test goes in both cells of the matrix.
  - Before the run — a **probe of the mechanisms** by the same path as `run_as`/`spawn_as` (under the `sudo`
    of the runner, without a password). A failure is a failure of the workflow with the name of the mechanism, not a skip:
    - **ubuntu-24.04**:
      - `sudo unshare --net -- setpriv --reuid=nobody --regid=nogroup --init-groups --
        /usr/bin/id -u` → the UID of `nobody`;
      - `sudo unshare --net -- /usr/bin/true`;
      - `readelf -d /bin/sh`;
      - `tar --version` (GNU);
    - **macos-15**:
      - `sudo -n -u nobody /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny
        network*)' /usr/bin/id -u` → the UID of `nobody`;
      - `otool -L /bin/sh`.

    The compatibility of the approved `tar` with the receiver is checked not by these probes, but by
    `test_real_tar_stream_accepted` (Task 3, the ordinary run) and
    `test_real_tar_from_build_user_accepted` (the root run) on both cells of the matrix.
  - The Linux branches of Task 7 (`verify_chmod` — `fchmod` by the descriptor, the walk of an environment with
    `lib64 -> lib`, the path of the descriptor through `/proc/self/fd` in `fake_layout`, the refusal of GNU tar
    by a non-zero code in the tar refusal test of Task 7) are already executed by the CI of the PR (`tests/df` on ubuntu);
    the ordinary run of Task 13 repeats them on both cells of the matrix.
  - The crash matrix of Task 9 on a **real Linux FS** (from Task 9, 9-D2 M-6): the ordinary
    run of the ubuntu cell executes `test_crash_matrix` and the pinned twins
    (`tests/df/test_crash_matrix.py`) — the numbers of runs are pinned by literals, and
    the schedules of the syncs — by name (`Schedule.anchor`); the answer `unreachable` on Linux
    means re-pin, not a defect. The slow set (`uv run --frozen pytest -q -m slow
    tests/df`, about 90 minutes) is not part of CI; whether it was run on Linux is a line of
    the evidence.
- [ ] **Step 4: Run** — push the branch; both cells of the matrix are green. Record the link to the run in
  the evidence. The evidence separates:
  - "fixture acceptance of the mechanism (`фикстурная приёмка механизма`): pass (macOS arm64,
    Ubuntu x86_64)";
  - "OS observer (`наблюдатель ОС`): observed / unobserved — not confirmed, a separate machine is
    needed" — per cell (a failure of the controls does not get here: it is a failure of the run);
  - "checked by crash injection (`проверено внедрением сбоев`): …" and "designed, not tested
    (`спроектировано, не испытано`): a power loss" (§3.3);
  - "FULLFSYNC: directories without `F_FULLFSYNC` — the `sync-note` lines of the journal of `drive`" per
    macOS cell (decision (a), Task 7, R33.F10); no lines — "all directories accepted
    F_FULLFSYNC" (`все каталоги приняли`);
  - next to it — the line `distributions-note` of the step `verify` per cell (Task 7a): the check of the composition
    is named as it is — "distribution metadata agree with the lock (declared); this does not
    prove the absence of extra code or the origin of the release files"
    (`метаданные распределений согласованы с lock (заявлено)`);
  - the version of `uv` of the run = the version in the name `UV_PROJECT_KEYS_<version>`; another one — "the list of uv
    settings (`список настроек`) is not re-checked for <version>", not a pass;
  - the residual risk (§3.2, R33.F28): `df-build` processes that survived a crash of the installer during
    `run_build` can write into a future `releases/<id>`;
  - "harness isolation (`изоляция харнессов`): <versions> verified / not verified" (Task 11 Step 3);
  - "`core` live: blocked / not run (waits for `df-manifest-profiles`)";
  - "the Python of the release without Tcl/Tk (`Python релиза без Tcl/Tk`; the owner's decision of
    25.10, spec §3.4): the list
    `TCLTK_REMOVED_<Python version>` is removed by the build before `seal`; `import tkinter` does not work"
    per cell.

  **Python without Tcl/Tk (13-B2, the owner's decision of 25.10).** On Linux the rule of native files
  refused the Tcl/Tk of python-build-standalone (the search path `/tools/deps/lib`). `run_build` after
  `uv python install` and before `uv sync` removes as `df-build` the measured list
  `TCLTK_REMOVED_3_12_13` (`rm -r` without `-f`: an absent record is a drift and a refusal of the step
  `strip-tcltk` with the hint "re-measure the list"); a Python of the profile without a list is a refusal of the step
  `manifest` before changes to the host (and again in `run_build` before the first command). Rule (c) does not
  change. The tests: the exactness of the list and one composition on both OSes, the order and the user of the step,
  the refusal on drift (`test_build.py`); the measurement of both `uv` keys (`network`); the root test
  `test_installed_python_has_no_tk_but_core_works` (no `tkinter`/`turtle`; `ssl`,
  `sqlite3`, `ctypes`, `venv`, `dfprobe --help` work); a clean installation on both cells.

  Even so, stage 1 by §10 is **not closed**.
- [ ] **Step 5: Commit** `test(df): stage-1 acceptance on macOS arm64 and Ubuntu`

### Task 14: The umbrella manifest, the documentation, the tail

**Files:**
- Modify: `CLAUDE.md` (the row of the tools table `df/`), `README.md` (the section "Installing
  DarkFactory: stage 1"), `TODO.md`

- [ ] **Step 1: An inbox issue into the umbrella** — `gh issue create -R
  andrei-shtanakov/ai-orchestrators-workspace --label inbox`, `slug: df-manifest-profiles`,
  `from: devtools`. The body:
  - the schema of the section from Task 2;
  - the requirement: the members of the profile have a full `sha` (40 hex), including the `sha` of `spec-runner`;
  - the pin of `devtools` — to the commit with the package `df`;
  - the lock files of the members within the supported constructs of §3.5 (otherwise the installation refuses with
    "unsupported lock"), and the `[tool.uv]` of the members — within `UV_PROJECT_KEYS_0_11_23`,
    without `uv.toml` (§3.2; otherwise a refusal before the build);
  - the `python` of the profile is `3.12.13`: the only version with a measured list of the removed
    Tcl/Tk components `TCLTK_REMOVED` (§3.4, the owner's decision of 25.10); another version is a refusal
    of the step `manifest` before any change to the host, until the list for it is measured;
  - **the owner's decision of 22.10** (R37 is closed, R40/F20): the groups of `core` for `devtools` —
    only `governance`. `conductor` (the group of the service in the `default-groups` of
    `devtools/pyproject.toml`) is a separate profile later, not in v1; the build goes with
    `--no-default-groups`, therefore its dependencies (`pyjwt[crypto]`, `jsonschema`) deliberately
    do not get into `core`. The body of the issue names a decision, not a question. The reference
    `devtools.governance-conductor` in `test_lockset.py` stays: it checks the walk of the lock, not
    the profile;
  - the former blocker of the live installation of `core` (R40/F17): `disp --help` (disputatio fc402fe)
    failed with `ModuleNotFoundError: anyio` (`anyio` was only in `[dependency-groups]`, the build
    goes with `--no-default-groups`). Fixed by disputatio#160 (master 920b63f: `anyio` in
    the dependencies of `[project]`; disputatio#159 is closed; the controller checked on 920b63f
    `uv sync --locked --no-editable --no-default-groups` and `disp --help` → code 0). The pin of
    disputatio in the profile `core` — 920b63f or later.

  In `TODO.md` — the item `@id:df-installer-stage1-live`: "a live installation of the profile `core` on
  macOS arm64 and Ubuntu x86_64; a check of the compatibility of the pins and the lock files (`uv sync
  --locked` of every member at its SHA); closes the acceptance of stage 1 by §10",
  `@blocked_by:todo://ai-orchestrators-workspace/df-manifest-profiles` (disputatio#159
  is resolved by disputatio#160, 920b63f; the pin of disputatio in `core` — 920b63f or later). In the same place — an item
  with a `@trigger` on a change of the pinned version of `uv`: re-check by measurement
  `UV_PROJECT_KEYS_<version>` (the addendum A1/A2 of the preflight check of Task 7a) and the table of
  the record of the root path in `tests/df/fixtures/locks/SOURCES.md`, rename the constant for
  the new version, recapture the references; on a change of `uv` or of the Python of the profile — measure
  `TCLTK_REMOVED_<Python version>` (spec §3.4) anew on both keys. The item of the live installation
  also carries a repetition of the inventory of the native artifacts of `core` (Task 14-B, `CORE_PINS`,
  the owner's decision of 26.10): the inputs of the measurement are the master of the members as of 26.10, not the pins of the manifest;
  the first manifest with the pins of `core` or any change of a pin is a new run before the live installation,
  rule (c) does not change.
- [ ] **Step 2: The documentation** — the row `df/` in the table of CLAUDE.md and the README section:
  - what stage 1 does;
  - the first installation: `sudo /usr/bin/python3 -I -B -S <devtools checkout>/df/bootstrap.py init
    --manifest-repo … --manifest-sha … --profile core --cli git=/usr/bin/git --cli
    tar=/usr/bin/tar --cli uv=/usr/local/libexec/darkfactory/bin/uv`. On
    macOS instead of `/usr/bin/python3` — any Python ≥ 3.12 of the human's choice. Root executes
    code from the human's checkout — the trust in this checkout is on the human's conscience;
  - then: `sudo darkfactory doctor`, `sudo darkfactory models set …`;
  - the limitations of v1 from Task 9 (spec §3.8, §3.3): the refusal `damaged` under an unfinished
    installation and the manual recovery (the steps from the text of the refusal; do not return `current`
    by hand); lifting the block on reinstallation by removing `pending.toml` (R53, §3.8:
    it does not confirm that the former installation was completed) and the second manual lifting (§3.8);
    a root owner in the quarantine and its manual lifting;
  - the Python of the release without Tcl/Tk (the owner's decision of 25.10, spec §3.4): `tkinter`, `turtle`,
    `idlelib` are unavailable to the tools of the release;
  - why not `df`: the name is taken by a standard command;
  - the operator's rules (the owner's decision of 26.10): do not launch the Python of the release as root —
    first of all a trust boundary (this is the code of the builder's artifact), the write of bytecode is
    an additional consequence, `-B` does not make such a launch admissible; the working directory
    of a launch as a role outside the builder's tree is ensured by the launcher, the README describes
    the rule; the macOS limitation — through the reason: the selected developer directory or its
    chain of paths does not pass the trust policy (the name `Xcode.app` is not declared the reason),
    the variant with the Command Line Tools — separately;
  - the approved CLIs: only root's paths (§3.10), the way of preparing `uv`;
  - the acceptance is the CI `df-stage1`; the live installation waits for the manifest.
  The test `test_documented_bootstrap_argv_parses` (in `tests/df/test_cli.py`) takes the argv from
  the README, parses it with the parser of `init` and builds an `InstallConfig` without executing the installation;
  the same argv without `--cli tar=…` → `ConfigError` before the first change (S1-R5-N6).
- [ ] **Step 3: The full run** `uv run --frozen pytest -q`, `uv run --frozen --group
  governance pytest -q` (with `GOVERNANCE_REQUIRED=1`), ruff (both commands), pyrefly — green.
- [ ] **Step 4: Commit** `docs(df): stage-1 usage (darkfactory); umbrella manifest request`

---

## Outside this plan

- The roles `df-exec`/`df-review`/`df-publisher`, sudoers, `df-launch`, the publisher, `df-run-start`,
  the checks on behalf of the roles and the probes with the real roles — **stage 2**. The platform
  premises of SQLite (§6.1, `fullfsync`) and minor r7 No. 2 (a new `request_id` after a change of the snapshot
  `perimeter-status`) go there too.
- minor r7 No. 1 (the full composition of a candidate PR — a diff against the base, a test with an extraneous file in an early
  commit) — the plan of stage 2, the publisher section (§5.4).
- The pin of the models of a run and the change event at `resume` (§3.6) are written by `df-run-start`, **stage 2**;
  stage 1 gives it `resolve` and `config_hash`.
- `darkfactory update` (§7.4), `releases.toml` `revoked` at runtime — stages 2 and 4. Here only
  the schema and the check of `allowed` at activation and in the entry file of the command.
- An independent check of the content of the packages against the wheel hashes (§3.5) — outside v1, a narrowing of the guarantee
  of the unprivileged runtime.
- The power-loss test (§3.3) — outside v1.
- `df-run-start` (stage 2) is executed from the administrative environment before the privileges are dropped (§5.8,
  rev 8 r2). The test of stage 2: a substituted launcher or interpreter of the release with a UID-dependent
  sentinel is not executed before the drop.
- The live installation of the real profile `core` — after the inbox `df-manifest-profiles` (Task 14).
- The working directory of a launch as a role is outside the builder's tree, and this is ensured by the launcher, not
  by the operator (the owner's decision of 26.10; spec §3.8 "The observer is not complete"): on macOS `sudo`
  opens its own working directory with `euid = 0`. A requirement on the `df-launch` of **stage 2**; the test
  of stage 2: a launch as a role with the caller's working directory inside the builder's tree goes from
  the directory of the role, and the observer does not see an open of the source with `euid = 0`.
