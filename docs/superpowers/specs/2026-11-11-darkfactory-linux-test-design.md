# DarkFactory on Linux: test mode — design

Date: 2026-11-11. Status: draft awaiting owner approval.
Background: devtools#726 closed — `install.sh` let Linux through, but the pipeline
failed on the very first authoring step there. A measurement in a Linux container (10.11, master
40ae440) showed that the blocker is exactly one — `governance/safe_io.py`.

## Why

The lightweight DarkFactory installation (mode `test`, `install.sh` + `dfl`) currently
works only on macOS. Not all colleagues have macOS. Owner: "macOS-only —
work is half done"; Linux **is mandatory**.

Linux support means: a colleague on Linux without sudo installs DarkFactory via
`docs/darkfactory-for-colleagues.md` and follows the same path as on Mac —
`dfl init-repo` → `dfl run` → interview → brief → engineering run →
verified PR with code.

## Goals

1. **Portable `safe_io`** with the same guarantee as `O_NOFOLLOW_ANY` on
   Darwin: no symbolic link in any component of the path, including
   ancestors of the root, without a "checked → replaced" race condition.
2. **The `test` mode path is the same on macOS and Linux.** OS differences live only
   inside the file layer (`safe_io`); no new OS-specific branches are added to the `test` path.
3. **`strict` mode on Linux explicitly fails** before launching the agent, with a clear
   reason, and never switches to `test` on its own.
4. **Verified on Linux:** tests that are currently skipped on Linux
   run in Linux CI; plus an end-to-end test of the user path and one
   real run before announcing support.
5. **Installation and instructions:** `install.sh` accepts macOS and Linux;
   the instructions and README say "macOS or Linux"; `make` — in requirements and in
   the installer's program check.

## Non-goals

- Authoring sandbox on Linux (real `strict`). This is **the next work**;
  this design only names its interfaces (section "Place for strict on Linux").
- `df` (root installer) on Linux aarch64; not related to lightweight installation.
- `openat2` / `RESOLVE_NO_SYMLINKS`: shorter, but requires kernel 5.6+ and a call
  through `ctypes`; component-by-component traversal gives the same guarantee on macOS and Linux.
- Other OS (BSD, Windows/WSL as a separate target).

## Anti-goals (failure, even if "it works")

- Weakening the `safe_io` guarantee on Linux (plain `open`, "in test mode it's fine").
  This option was presented to the owner and not chosen.
- A workaround that opens the root with a plain `open`, but traverses the relative part
  safely: a symlink in an ancestor of the root (`/home → /var/home`)
  would remain a loophole that `O_NOFOLLOW_ANY` closes.
- Changing macOS behavior without necessity: the verified
  `O_NOFOLLOW_ANY` branch remains.
- Declaring Linux support in the instructions before a real run.

## Constraints

- `governance/safe_io.py`, `governance/sandbox.py`, `governance/author_launch.py`,
  `install.sh` — under authority-root / harness paths: PR is merged by **the owner**
  (D10), not by the agent. Review — `review-pr.sh` (2 paid runs per PR).
- Every `subprocess.run` in `governance/` — with a literal first program
  from git/gh/tmux/spec-runner/security (sandbox invariant).
- The current CI (`.github/workflows/ci.yml`, ubuntu-latest) already runs the full
  test suite on Linux — no new jobs needed; the `@darwin_only` skips
  should stop being skips where the reason is about `test`.

## How it works now (measurement, not assumption)

- The entire Darwin dependency in the `test` path — one function `safe_io._open`
  (`safe_io.py:100`): with `any_component=True` it adds `O_NOFOLLOW_ANY`,
  on Linux `_flag()` raises `SafeIOError("… macOS only …")`.
- Through `_open` go: `read_regular` (absolute path `root/rel`), `list_tree`
  (absolute start, then names from `dir_fd`), `_dir_chain` (absolute
  root, then names from `dir_fd`) → `ensure_dirs`, `create_dir`, `publish`.
  `publish` creates a temporary file with `any_component=False` + `O_NOFOLLOW` in
  the pinned directory — already portable.
- `sandbox.create_call_dir` builds the call directory only through `safe_io`;
  `author_launch.launch_author` calls it and `safe_io.ensure_dirs` before the
  test/strict branch (`author_launch.py:700`) — hence the failure on Linux.
- Linux measurement (podman, debian bookworm aarch64, without `tests/df`): 8918 passed,
  187 skipped, 5 failed (all 5 — container artifacts: root, no `ps`, no
  `make`). Darwin skips — 111: `test_governance_sandbox.py` 51
  (call directory), `test_governance_safe_io.py` 26 (`O_NOFOLLOW_ANY`),
  `test_governance_sandbox_live.py` 32 (`sandbox-exec` probe — strict only),
  `test_governance_runner.py` 2 (real admission and call directory).
- Everything else Darwin-specific — strict only: `sandbox-exec`/SBPL profile,
  `security find-generic-password`, `sandbox-admit` probe; plus harmless
  `PRAGMA fullfsync` only on darwin in `act_journal_wire`.

## Decisions

### 1. File layer: two implementations of one guarantee

`safe_io._open` with `any_component=True`:

- **Darwin** (has `os.O_NOFOLLOW_ANY`) — as now, unchanged.
- **Otherwise** — component-by-component traversal:
  - absolute path — traversal **from `/`**: `open("/", O_RDONLY|O_DIRECTORY)`,
    then each component `openat(dir_fd, name, O_RDONLY|O_DIRECTORY|O_NOFOLLOW)`,
    the last one — with the caller's requested flags `| O_NOFOLLOW`;
  - path from `dir_fd` — same traversal from `dir_fd`;
  - component is a symlink → fail. **Linux kernel measurement (6.16, 11.11):**
    `openat(…, O_DIRECTORY|O_NOFOLLOW)` on a symlink (including dangling) gives
    `ENOTDIR`, not `ELOOP`; without `O_DIRECTORY` — `ELOOP`. Therefore fail —
    on either error code (security doesn't depend on the code: no open occurred).
    To produce the same text as on Darwin ("symlink in path"), after
    `ENOTDIR` failure a `fstatat(dir_fd, name, follow_symlinks=False)`
    is done **only to pick the text** (symlink → "symlink in path", otherwise "not
    a directory"). This `fstatat` race only affects the wording, not the
    decision: the failure already happened. *(Implementer's decision.)*
  - components `""`, `.`, `..` in any part of the path, including root — fail
    (on Darwin a non-canonical root also fails);
  - intermediate descriptors are closed on any outcome (success, failure,
    exception).
- No race: each step resolves one name relative to an already-held
  descriptor without following symlinks, so replacing a component after
  opening the previous one redirects nothing.
- Implementation selection — by flag presence, not by `sys.platform`.

The entire rest of the `safe_io` contract is preserved byte-for-byte in meaning: only
a regular file, `st_nlink == 1`, `O_NONBLOCK` (FIFO doesn't hang the open), read
limit and timeout, publishing via `O_EXCL`-temporary file and `rename` (new
inode, dangling symlink is replaced, not followed), file mode 0644 bypassing
umask, `SafeIOError` — the only failure type. The **application-level**
failure texts of the module are promised to be identical across OS; the system `strerror` within
them may differ.

**Case folding** (`_fold`, `paths_overlap`, `validate_bundle_dir`, `.git`
check): checks designed for case-insensitive APFS remain as-is. On
case-sensitive Linux FS they occasionally reject extra — this is the safe side
and not an OS branch. *(Implementer's decision.)*

**Consequence for the colleague:** if the path to the home directory or to the target repo
contains a symlink (Fedora Silverblue/ostree: `/home → /var/home`), the caller
must pass the canonical root (`realpath`) — same as now with `/var →
/private/var` on macOS. Otherwise — an honest failure, not a hole. Paths that are
currently canonicalized (`calls_root`, target and bundle roots) — verify on Linux with the same
test. **In scope of work — an audit of all `safe_io` call sites** (importers
today — only `author_launch` and `sandbox`): each root passed to
`safe_io` must be canonicalized with `realpath` once at the caller;
where it's missing (e.g., `run_dir`) — add it. On macOS such paths are accidentally
canonical; on Linux with a symlink in `$HOME` they would fail on a valid path.
*(Implementer's decision; files under authority-root — merged by owner.)*

### 2. Tests for both branches on any machine

The component-by-component traversal is tested **on macOS too** (forced, by substituting
the flag in tests), so the owner on their machine verifies both branches. Tests
for `safe_io` and the call directory marked `darwin_only` only due to
`O_NOFOLLOW_ANY` become shared (parameterized by implementation where
needed); `darwin_only` remains only on what is genuinely about
`sandbox-exec`/strict. Expected from measurement: on Linux ~77 tests start
running (51 + 26) and 2 runner tests, if they are about the call directory, not about
strict admission. Paths like `/private/var/folders` in tests — replace with
computed (`realpath(tmp_path)`).

### 3. User path on Linux — end-to-end test

In Linux CI — test of the `test` path: config `mode = "test"` → `launch_author` with
a **fake** `claude` in `PATH` (a script that writes the node) → call directory
created through `safe_io` → result transferred to bundle through `publish`.
Separate test: `strict` on an OS without a sandbox fails **before** creating
the call directory and launching the agent, the failure text names the OS, no transition to `test`
(currently this is done by `author_launch._sandbox_binary`; pin with a test).

### 4. Installer and instructions (last commits)

- `install.sh`: `uname -s` ∈ {Darwin, Linux}, otherwise fail with OS name.
  `make` — in the list of required programs.
- Test of `install.sh` with substituted `uname`: `PATH` — **only** the stubs directory
  (on usrmerge-Linux `/bin` = `/usr/bin` with real `git`/`gh`).
- Instructions and README: "macOS or Linux"; "on Linux — only `test` mode,
  `strict` requires a sandbox, which isn't available on Linux yet"; `make` in "Requirements".
- The Linux line in instructions appears only together with confirmation from
  a real run (item 5).

### Delivery order *(implementer's decision)*

- **PR1** — file layer, caller audit, tests, end-to-end `test` test,
  `strict` failure test. Doesn't touch `install.sh` and instructions: Linux is still
  rejected by the installer, no announcement. Merged by owner.
- **PR2** — `install.sh` (Linux + `make`), `install.sh` test, instructions and
  README. Opens after PR1 merge; **the real run (item 5) goes from
  the PR2 branch** (`git clone -b <PR2 branch>`), PR2 merge — only after
  a successful run. This way the Linux support announcement and permission in the installer
  land in one PR and only after proof.
- The plan ends at PR1 as the completed part; PR2 and the run — a separate
  stage, blocked on the owner's machine.

### 5. Real run before announcing support

One run on a real Linux machine via SSH (the owner provides the machine later):
regular user without sudo, **separate GitHub account** (not
`andrei-shtanakov`) with their own test repo; `gh auth login` and
`claude` inputs on the machine are done by the owner, the agent doesn't enter or
transfer credentials. Agent: `git clone` → `install.sh` → `dfl init-repo` (merge — by
test mode rules) → `dfl run` with interview → PR with code. Before start —
owner confirmation (token cost, PR in test repo). Run result —
in the PR with the instructions change.

**Run passes if** on a clean machine without sudo:
`install.sh` completed successfully; `dfl init-repo` opened a preparation PR and after
its merge `dfl run` passed the interview, opened and (after owner-account merge)
accepted the brief, the engineering run reached an **open PR with code** in the test
repo and the test mode review step worked (comments on PR). Merging the code PR is not
required — that's up to the person and in test. **Stop and fix** if any step
fails with a file layer/OS error or requires sudo; errors unrelated to
Linux (network, token limits) — retry the step, record in the run result.

## Place for strict on Linux (interfaces only, no code)

The next work will add an authoring sandbox on Linux. Currently nothing is
abstracted; the interfaces it will touch:

1. **Profile and launch wrapper** — `sandbox._wrap` and SBPL generation. Choosing
   the Linux mechanism (bubblewrap, Landlock, their combination, other) — **follows from
   the required guarantees** (write only to call directory, read target, network,
   processes), not a preset option: bubblewrap guarantees depend on
   its configuration, Landlock capabilities — on the kernel ABI.
2. **Admission probe** — `sandbox-admit` (`sandbox.py:1288`, currently "macOS with sandbox-exec only") and
   observable directories (`/private/tmp`).
3. **Admission record format** — `contracts/author-sandbox/v1/admitted.toml`:
   fields `macos_major`, `profile_sha256`. Linux will require specifying the backend,
   policy and verified environment capabilities (kernel version / Landlock ABI, etc.)
   — probably a new schema version.
4. **OS check** — `author_launch._sandbox_binary` (today fails "macOS only").
5. **Agent secret** — today a token from macOS keychain (`security`).
   Storage and transfer of the secret on Linux to be defined separately: a 0600 file is **not**
   a solution — an agent with the same UID can read it.

The portable `safe_io` from this work is also needed by the future strict.

## What remains for the implementer

- Code structure inside `safe_io` (separate traversal function, names), if
  the guarantee and failure texts are met.
- How exactly to parameterize tests by implementation and substitute the flag.
- Which of the 32 `test_governance_sandbox_live.py` tests and 2 runner tests are about `test`,
  and which are about strict (by the meaning of each).
- Split into PRs (expected: file layer + tests; then installer and
  instructions after the real run).

## Acceptance

- Linux CI (ubuntu-latest) is green; `safe_io` and call directory tests
  **run** there, not skip (the number of `darwin_only` skips drops from
  111 to ~32+, the remainder — only strict).
- Full suite is green on macOS, both traversal implementations verified.
- Tests: symlink in ancestor of root, in middle, in last component;
  dangling symlink; `..`; hardlink; FIFO; read limit; publishing over
  symlink and hardlink — for the component-by-component implementation.
- End-to-end `test` test with fake `claude` on Linux; `strict` failure test.
- One real run on a Linux machine before the PR announcing support.
