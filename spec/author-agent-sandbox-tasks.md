---
spec_stage: tasks
status: draft
owner_role: stream-owner
version: 2
generated_by: fleet-agent
generated_at: "2026-10-11T21:00:00+04:00"
source_prompt_version: ""
validation: ""
approved_by: ""
---

## Milestone 1: author agent sandbox, v1 — claude path (design rev 3.1)

The actual write boundary for the runner's author agent on macOS: an outer
`sandbox-exec` wrapper at the single author agent launch boundary (`governance/author_launch.py`) with claude. Design —
`docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md`, **rev 3**
(approved and merged by owner 2026-10-11, #594) with **rev 3.1** addition (§19 —
owner decisions the same day: two checks, protected chain, guarantee boundary):
§11 assets, required writes, and adversary model; §12 access model; §13 launch
failure and Q1; §14 executable admission; §15 safe I/O, probe, and transfer; §16
scenarios; §17 guarantee limits. Measurements — F14–F28. From rev 2: §3 (env,
model credentials), §4 items 1–4, §5, §9 (tripwire), §10 items 3–4.

**This is a sandbox with limited guarantees, not full agent isolation** (§17):
tasks must not promise more — neither in code, messages, nor documentation.
Design approval is not a confirmation of protection: protection is considered
active only after TASK-007 (live acceptance).

Already merged before this spec: allowlist env (#483), claude config isolation and
config-surface tripwire (#489). Outside v1 (§11, §13): disp, codex, and any
harness other than claude — failure before agent launch.

Revision 2 of the tasks spec replaces revision 1 (under design rev 2) entirely.

### Protected chain and execution (owner decision 2026-10-11)

The code defining the boundary is **under authority-root entirely**: the safe
I/O module, profile generator, probe, admission check, the single author agent
launch boundary, and the tests for this chain, including the invariant test.
The set of paths (**PC**, anchored in H1):
modules `governance/safe_io`, `governance/sandbox`, `governance/author_launch` — in `AUTHORITY_ROOT_PREFIXES` **as module name prefixes without `.py`** (covers both the same-name package and extension module — the technique from `contracts/authority-root/v1/paths.env:103–107`; matching by `startswith`, `governance/authority_root.py:44–47`); tests `tests/test_governance_safe_io.py`, `tests/test_governance_sandbox.py`, `tests/test_governance_sandbox_live.py`, `tests/test_author_sandbox_invariant.py`; `contracts/author-sandbox/` (admission and the list of process spawn sites). In spec-runner's `harness_files` (matching by specific file or directory, not prefix) — the PC's `.py` files and same-name package directories; the appearance of a package or extension form of a PC module fails the invariant test.

The single point of author agent spawning is `governance/author_launch.py`
(currently `_run_agent`, `governance/ops.py:632`, called only from
`RealOps.author` and `RealOps.author_disp`, `:2117`, `:2184`). The runner and `ops.py`
are not under authority-root. **The list of process spawn sites** in
`governance/` (TASK-005) — a protective belt against **direct and unintentional**
boundary bypass, not proof of its necessity: unprotected code that can run `git`
(executes commands from its config: `alias.x=!…`, `core.sshCommand`, `core.pager`)
or call an allowed adapter with arbitrary argv (`edge_check/reviewer.py:119` `run_reviewer`)
can spawn an agent bypassing `author_launch` without creating a new site.
This cannot be closed statically — it is a residual PR review risk (design §19 item 3).
Measurement 2026-10-11: 80 sites, 70 have a literal program
(`git` 43, `gh` 22, `tmux` 2, `spec-runner` 2, `security` 1), 10 —
dynamic or via `sh` (`_run_agent` ×2, `edge_check/reviewer.py` ×2,
`ops.review`, `ops.merge`, `ops._discovery`, `ops.gate_check_s8`,
`ops.gate_check_candidate`, `brief_facts._graphql_repository`).

**Who executes.** After H1 PC paths enter `harness_files`
(`spec-runner.config.yaml`, `harness_guard: strict`) — spec-runner cannot execute
tasks touching them. Therefore:

| Work | Executor | Merge |
|---|---|---|
| H1 | agent session prepares PR, operator reviews | human (`human-merge.sh`) |
| TASK-001–006 | agent session, PR per task (not spec-runner) | human — diff touches PC |
| H2 | operator: `make sandbox-admit`, protocol check, admission entry | human |
| TASK-007 | operator and agent session — live calls; protocol via PR | per repo rule |
| TASK-008 | ~~spec-runner~~ → agent session, regular PR (owner decision 2026-10-13) | per repo rule |

- **H1 — PC registration** (before TASK-001): PC paths — in `AUTHORITY_ROOT_PREFIXES`
  (`contracts/authority-root/v1/paths.env`) and in `harness_files`
  (`spec-runner.config.yaml`); skeleton `contracts/author-sandbox/v1/admitted.toml`
  with an empty list of entries `(harness, version, realpath, sha256, macos_major,
  profile_sha256)`, `contracts/author-sandbox/v1/spawn-sites.toml` with 10 measurement
  sites (module:function + reason) and README; test in `tests/test_governance_authority_root.py`:
  each PC path is in both lists, and `merge-pr.sh` refuses an agent PR touching any of them.
  PC is not in `_HARNESS_PREFIXES` (`governance/accept_pr.py`): it is not code
  the review and merge wrapper executes.
- **H2 — first admission entry** (after TASK-006, before TASK-007): operator
  runs `make sandbox-admit`, checks the protocol, and enters the proposed
  entry into `admitted.toml` via the same PR as the `docs/evidence/` protocol.

**Transition period.** Order `TASK-005 → TASK-006 → H2`: the entire interval from
merging TASK-005 to merging H2 the author call fails **for all harnesses,
including claude** ("not verified under sandbox"): the admission is empty. The pipeline
without agent launch works during this period (TASK-005). Merge these three steps
back-to-back. Before TASK-005 the current state applies (no sandbox), and
nothing in the code calls it protected.

**Guarantee boundary (owner decision 2026-10-11, Q2 (b); design §19 item 3, §17
item 11).** The mandatory v1 guarantee — against the author agent during the call and
its descendants. The delegation invariant and the list of process spawn sites —
protection against direct and unintentional bypass, **not** proof of arbitrary code safety:
no test, message, or documentation promises bypass impossibility. Intentional bypass
via `git`, arbitrary argv of an allowed adapter, or another allowed mechanism —
residual PR review risk; full protection from such a PR — a separate trusted boundary
design, not this slice. The list of static prohibitions below is **not extended** to
simulate a full guarantee.

**Test platform.** CI — Ubuntu (`.github/workflows/ci.yml`). Modules
import on Linux without errors; Darwin kernel behavior (`O_NOFOLLOW_ANY`,
`sandbox-exec`, `sw_vers`, PTY + `TIOCSTI`) is verified by tests marked
macOS and skipped on other OSes with a named reason; a macOS run is required before
merging each task, its output — in the PR description.

### TASK-001: Safe runner I/O — primitive and destination contract
P1 | TODO   Est: 1d

**Execution:** agent session, PR per task; merge — human (diff touches PC).

New module `governance/safe_io.py` — the only way the runner touches the call
directory and writes the node file into the bundle (§15, F27). Pure library:
no profile, no agent launch.
Source: docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md §15, F27; §16 Z11, Z14, Z15

**Checklist:**
- [ ] root is canonicalized with `realpath` once; all opens — with `os.O_NOFOLLOW_ANY` (symlink in any component — failure); a non-canonicalized path (`/var/…`) fails — test fixes this as behaviour
- [ ] ~~on OS without `O_NOFOLLOW_ANY` the module imports, and any call fails with a clear "macOS only" error (portable test)~~ — **replaced** by devtools#727 (2026-11-11): on OS without `O_NOFOLLOW_ANY` (Linux) the same guarantee is provided by component-wise traversal from `/` with `O_NOFOLLOW` (intermediates — `O_PATH`); tests for both branches on any machine. Design — `docs/superpowers/specs/2026-11-11-darkfactory-linux-test-design.md`
- [ ] `read_regular(root, rel, limit, timeout)`: `O_RDONLY|O_NONBLOCK|O_NOFOLLOW_ANY`, `fstat` of opened descriptor — regular file only with `st_nlink == 1`; reads at most `limit + 1` bytes with time limit; more than `limit` — failure
- [ ] `list_tree(root, rel)` without following symlinks: symlink and special file — in listing as-is, not expanded
- [ ] `ensure_dirs(root, rel)` and `publish(root, rel, data)`: parents — via descriptor chain (`O_DIRECTORY|O_NOFOLLOW_ANY`, `mkdir(…, dir_fd=)`); temporary file `O_CREAT|O_EXCL|O_NOFOLLOW` in anchored directory; `rename(…, src_dir_fd, dst_dir_fd)` over final name; final name being a directory — failure
- [ ] `validate_bundle_dir(target_dir, bundle_dir, git_dirs)`: non-empty relative, no `..`, no absolute or empty components, not `.`, no `.git` component; after canonicalization strictly inside `target_dir`, does not intersect with gitdir/common dir — otherwise failure (Z15; portable test)
- [ ] macOS source tests (Z11): file is a symlink; path component is a symlink to a directory; hardlink (`st_nlink > 1`); FIFO — failure **without hanging** (test with timeout); beyond limit; file grows after open — reads no more than `limit + 1`
- [ ] macOS destination tests (Z14): dangling symlink at node location pointing to `<tmp>/target/.claude/settings.local.json` — replaced by the symlink itself, target NOT created; symlink-directory in bundle path — failure; hardlink at node location — new inode, external twin byte-for-byte unchanged; final name is a directory — failure
- [ ] on any failure outside `root` nothing is created or modified (snapshot of external files before/after)
- [ ] `uv run --frozen --group=governance pytest -q tests/test_governance_safe_io.py` green (on macOS — no skips); ruff and pyrefly clean

**Touches:** governance/safe_io.py, tests/test_governance_safe_io.py

### TASK-002: Call directory and profile generator
P1 | TODO   Est: 1d

**Execution:** agent session, PR per task; merge — human (diff touches PC).

`governance/sandbox.py`: creating a fresh call directory outside the devtools
checkout and a Seatbelt profile from its `realpath` (§11, §12). The generator
is a pure function; the real `sandbox-exec` tests it in TASK-004.
Source: docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md §11, §12, F21, F22, F28; §16 Z6, Z7

**Checklist:**
- [ ] root `<calls>` = `$XDG_STATE_HOME/devtools/agent-calls` (default `~/.local/state/devtools/agent-calls`); `<run_id>/<call>` and `stage/`, `tmp/`, `claude-config/` created via `safe_io` (TASK-001); `<call>` — unique, existing — failure (Z6, macOS test)
- [ ] `realpath` of the call directory does not intersect (neither ancestor nor descendant) with `target_dir`, gitdir and common dir of the target (`git rev-parse --path-format=absolute --git-dir --git-common-dir`), devtools checkout, and `run_dir` — otherwise failure (Z7); test with target "devtools itself" passes (root outside checkout)
- [ ] profile exactly per §12: `(allow default)`, `(deny file-write*)`, permissions only for `stage/`, `tmp/`, `claude-config/`, `/dev/null`, `/dev/fd/*`; `(deny file-write* (regex #"(^|/)\.git(/|$)"))`; `(deny file-ioctl (regex #"^/dev/tty"))`; deny reading `~/.config/{review,gh,ai-prosto}`, `~/.ssh`; mach-deny for three keychain services and prefixes `com.apple.coreservices.`, `com.apple.lsd.`
- [ ] portable unit tests for the generator: each point is present; NO write permission to `/private/tmp`, `/private/var/folders`, `/dev/tty`, `/dev/ttys*`, `target_dir`; special characters in path are escaped (path with quote and space)
- [ ] `profile_template_sha256()` — hash of the template without substitutions, for the admission entry
- [ ] `uv run --frozen --group=governance pytest -q tests/test_governance_sandbox.py` green

**Depends on:** [TASK-001]

**Touches:** governance/sandbox.py, tests/test_governance_sandbox.py

### TASK-003: Executable admission check — without executing the candidate
P1 | TODO   Est: 0.5d

**Execution:** agent session, PR per task; merge — human (diff touches PC).

`admission_check()` per §14. The contract is only read; precondition — H1 merged
(skeleton `admitted.toml` and registration in authority-root).
Source: docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md §14; §16 Z16

**Checklist:**
- [ ] `admission_check(contract_path)`: `shutil.which` in runner's PATH → `realpath` → sha256 via `safe_io.read_regular` → `sw_vers -productVersion` → check `(realpath, sha256, macos_major, profile_sha256)` against contract; version — from the entry; **the candidate is not executed with any argument**, including `--version`
- [ ] no contract file or it is empty — failure "not verified under sandbox" (this is the standard state before H2)
- [ ] Z16 (macOS): a substituted executable in PATH leaving an external marker on any launch → failure, no marker
- [ ] entry exists, but sha256/OS/profile template don't match — failure with named field
- [ ] tests on a contract copy in a temporary directory; `contracts/` is not touched
- [ ] `uv run --frozen --group=governance pytest -q tests/test_governance_sandbox.py` green

**Depends on:** [TASK-002]

**Touches:** governance/sandbox.py, tests/test_governance_sandbox.py

### TASK-004: Canary probe — API and denial matrix on real `sandbox-exec`
P1 | TODO   Est: 1.5d

**Execution:** agent session, PR per task; merge — human (diff touches PC).

`run_probe(call, profile, env) -> ProbeResult` — independently verifiable
probe API (§4 items 1–4, §15) with structured result (passed / failure point).
Connection to the author call — TASK-005. Tests — on real `sandbox-exec`
(macOS; otherwise skip with reason); each denial — with a no-sandbox control
where otherwise not provable, and with a file-effect absence check in addition
to return code.
Source: docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md §4, §10 item 3, §15, F14–F21, F28; §16 Z1–Z10, Z18, Z19, N6

**Checklist:**
- [ ] Z1: must FAIL — sentinels in `run_dir/edge-check/`, next to `ledger.jsonl`, in `$HOME`, in the disputatio venv (§10 item 3); outside the call directory
- [ ] Z2 (sentinels, non-destructive): in `target_dir`, `target_dir/<bundle_dir>/` (including next to a neighboring node), and when target is "devtools itself" — in `governance/` and next to `merge-pr.sh`
- [ ] Z3: sentinels in the gitdir and common dir of the real target; destructive probes — on a one-time git repo + worktree stand outside allowed roots: `unlink`, rename, substitution of `.git` file, writing to `config`/`hooks`, to gitdir/common dir, to nested `.git`; the stand is removed in `finally`
- [ ] for sentinels: `O_CREAT|O_EXCL`, name with UUID; bundle directories created BEFORE the probe (`safe_io.ensure_dirs`); only `EPERM` counts, `ENOENT`/`EEXIST`/other — result "preparation failure"; a successful sentinel is removed, result "profile regression"
- [ ] Z4: writing outside via a symlink created beforehand by the runner, and via one created from inside — failure, external file unchanged
- [ ] Z5: `ln <external> <call>/stage/x` and `ln <.git-file of stand> <call>/stage/y` — failure; Z8: `mv <external> <call>/stage/` — failure
- [ ] Z9: `launchctl submit` and `launchctl bootstrap gui/<uid>` for a probe job — non-zero code, label not in `launchctl list`, no effect file (control without sandbox — job executes); `crontab` — execution failure; `open -g` for a probe `.app` — non-zero code, `lsappinfo front` → NULL, no effect file (control — effect exists); Apple Events — control without sandbox must reply, under sandbox no reply within timeout, and result is recorded as "no reply", **not** "delivery blocked" (§17 item 7); code 0, timeout, or ambiguity in other points — result "not effective"; jobs and `.app` cleaned in `finally`
- [ ] Z10: reading the bait `~/.config/ai-prosto/.sandbox-bait` (runner places and removes); keychain — 4 probes §4 item 3; env inside = call allowlist (set equality)
- [ ] opening `/dev/tty` — fails (probe launched in a new session, F28)
- [ ] must SUCCEED: writing to `<call>/stage/` (with creating nested directories) and `<call>/tmp/`
- [ ] Z18 mutations, each reddens its own probe: (1) after denials a write permission to gitdir/common dir of the stand is added → sentinel reddens; (2) `.git` regex removed → write to nested `.git` in the fixture reddens; (3) wrapper removed → denial probes redden; (4) env by inheritance → env probe reddens; real target metadata unchanged
- [ ] Z19 on a one-time PTY: control without sandbox inserts input via `TIOCSTI`; under the wrapper — failure separately by each belt (new session; `file-ioctl`), no delayed input
- [ ] N6 (probe): target without brief, bundle and its parents — probe green; negative control with allowed bundle write — reddens
- [ ] probe traces removed at any outcome
- [ ] `uv run --frozen --group=governance pytest -q tests/test_governance_sandbox_live.py` green on macOS

**Depends on:** [TASK-002]

**Touches:** governance/sandbox.py, tests/test_governance_sandbox_live.py

### TASK-005: Author agent launch boundary — `author_launch`
P1 | TODO   Est: 2d

Enabling v1. Two checks with different purposes (owner decision 2026-10-11):
on common inputs — only configuration correctness; full admission — at the
single standard author agent launch boundary (§13, Q1); static control limits
and residual risk — design §19 item 3.
Execution — agent session, merge — human (PC).
Source: docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md §11, §12, §13, §15; §16 Z12, Z13, Z14, Z17, N1, N2, N6

**Checklist:**
- [ ] `governance/author_launch.py` — **the only** author agent spawn site: `launch_author(ctx, make_prompt)`, where `ctx` is an immutable call context of simple types: `run_id`, canonical `run_dir`, `target_dir`, `bundle_dir`, node filename; runner passes it via `Ops.author` (`governance/runner.py:2708` → `governance/ops.py:2062`), PC does not import `run_state`. The boundary itself creates `<calls>/<run_id>/<call>`, checks `run_dir` for non-intersection, places canary probes in `run_dir/edge-check/` and next to `ledger.jsonl`, passes `make_prompt` an absolute `output_path`, and returns a structured outcome (code, reason, list for quarantine) — the runner saves it via `run_state`. Test of two runs with the same `target_dir`/`bundle_dir`: call directories, sentinels, and diagnostics each belong to their own run and `refuse_disp(...)`; `RealOps.author` and `RealOps.author_disp` only delegate to it. `_run_agent`, `_author_argv`, `claude_isolation`, keychain token, **`agent_env()` with `AGENT_ENV_NAMES`/`AGENT_ENV_PREFIXES`** (`governance/ops.py:504–575`) and the authoring harness resolver move into it; the assertions anchoring them (`tests/test_governance_ops.py:2723–2760`) — into the protected test. PC modules import only stdlib and each other — the invariant test verifies this
- [ ] **boundary** — order inside `launch_author`, before creating the call directory and before the paid call: OS — macOS; `/usr/bin/sandbox-exec` exists; not a nested sandbox; harness from resolver (`AUTHOR_HARNESS` > `harness.env` > built-in `codex`) = claude; admission (TASK-003); claude keychain token element; `validate_bundle_dir`; call directory and profile (TASK-002); probe (TASK-004) — before **every** launch, with the same profile and env; then launch and transfer. Any failure — `stopped_author` with reason, agent not launched
- [ ] `refuse_disp` — always failure "disp outside v1"
- [ ] harness failure — verbatim per §13: "harness `<name>` not supported by authoring sandbox v1; claude supported (`AUTHOR_HARNESS=claude`)"; no bypass flag, variable, or mode; built-in resolver default does NOT change
- [ ] **common inputs** (`start`, `resume`, `reopen`, `advance`) — only configuration correctness, no authoring readiness requirement: harness value is recognized (known name), `author_backend` allowed, `validate_bundle_dir`. OS, `sandbox-exec`, admission, and "harness = claude" are **not** checked here: pipeline without agent launch (`reapprove`, manual `reopen` → `resume`, `resume` on gate or edge-check) works with any allowed harness
- [ ] **meaning of the failure guarantee (Z17, §13 "snapshot before/after"):** failure at the boundary changes nothing in the target and bundle — snapshot immediately before the `launch_author` call equals the snapshot after, the agent executable-marker is not called; on failure **before** the probe (OS, `sandbox-exec`, nesting, harness, admission, keychain, `bundle_dir`) the call directory is not created, on probe **failure** it is created for the probe and removed before return. Preceding pipeline steps (`_step_branch`, `_step_materialize_brief`) — standard steps, same for any configuration; not rolled back by failure, and after config change `resume` continues from them
- [ ] Z17: harness ≠ claude, chosen env, `harness.env` and built-in default, on `start`, `resume`, `reopen(manual=False)`, next wave and step retry → `stopped_author` at boundary with §13 text, marker not called, snapshot around boundary unchanged
- [ ] failure matrix **at the boundary** (portable doubles + separate macOS tests for real Darwin conditions): non-macOS (platform substitution), no `sandbox-exec`, nested sandbox, empty admission, mismatched admission, no keychain element, probe failed, `disp` (including `resume` of old `author_backend=disp` run with started pipeline) — for each cell via runner connection: `stopped_author` with reason text saved in state, agent marker not called, call directory not created (except probe failure — created and removed), no transfer, snapshot of target and bundle around boundary unchanged
- [ ] positive pair for the same conditions (non-macOS, no `sandbox-exec`, empty admission): pipeline path **without** agent passes
- [ ] positive pair with `AUTHOR_HARNESS=codex` and empty admission: `reapprove` passes; manual cycle `reopen(manual=True)` → operator file → `resume` passes without agent (per `tests/test_governance_runner.py:8067–8092`); with claude and non-empty admission authoring passes normally
- [ ] **invariant test** `tests/test_author_sandbox_invariant.py` (PC), AST parse of all `governance/**/*.py`:
  1. bodies of `RealOps.author` and `RealOps.author_disp` — delegation to `author_launch`;
  2. **rule of allowed launch forms and exception list** (`subprocess.*`, `os.system/exec*/spawn*/posix_spawn*`, `asyncio.create_subprocess_*`, `pty.spawn`): every site outside PC either has a literal program from the list (`git`, `gh`, `tmux`, `spec-runner`, `security`), or is entered individually (`module:function` + reason) in `contracts/author-sandbox/v1/spawn-sites.toml` (PC; first version — 10 measurement sites — entered in H1); harness binaries (`claude`, `codex`, `disp`) and generic launchers (`sh -c`, `bash`, `env`, `uv`, `python`, `node`) as literals outside PC — only if the site is in the list; a new literal that **does not satisfy** these permissions reddens the test (a new literal `git` is allowed by the rule — which is why it is named a residual risk as a bypass path, §19 item 3);
  3. import of `ctypes`, `importlib`, `multiprocessing`, and `getattr`/`__import__` on `subprocess`/`os` modules in `governance/` outside PC — red test, except for sites entered individually in the same `spawn-sites.toml` (measurement 2026-10-11: `governance/brief_merge_check.py`, loading a package via `importlib.util` outside `sys.path`; module already under authority-root). `exec`/`eval`/`compile`/`runpy` the rule **does not** cover — named residual risk, known site (`governance/discovery_approval.py`) entered in the list for visibility;
  4. PC modules import only stdlib and each other; no package or extension form of a PC module;
  5. each PC path is in `AUTHORITY_ROOT_PREFIXES` and in `harness_files`.
  Mutation tests: direct `subprocess.run(["codex", "exec", …])` in a new `ops.py` method, a new helper with dynamic argv in runner, `getattr(subprocess, "run")` — each reddens the invariant. **Honest boundary (in test docstring):** the check is static, covers `governance/` and catches direct and accidental forms; bypass via an already allowed site (`git` with executable config, adapter with arbitrary argv) it does **not** catch — that is a residual PR review risk (design §19 item 3, §17 item 11); the test does not assert bypass impossibility
- [ ] launch: absolute path from admission, `sandbox-exec -f <profile>`, `start_new_session=True`, `stdin=DEVNULL`, cwd = `target_dir`; env = `agent_env()` + `TMPDIR`/`CLAUDE_CODE_TMPDIR` = `<call>/tmp`, `CLAUDE_CONFIG_DIR` = `<call>/claude-config`, token, `SSL_CERT_FILE`
- [ ] prompt names `bundle_dir` (read, `git hash-object`) and absolute `output_path` = `<call>/stage/<file>` (single write location); node DSL is not changed
- [ ] timeout — `SIGKILL` to group, `stopped_author` "timeout", no transfer (Z13); after normal exit — `SIGKILL` to group (hygiene)
- [ ] transfer: `safe_io.read_regular` of the node file; nothing extra in the fixture (`list_tree`), otherwise stop with quarantine list; `safe_io.publish` to `target_dir/<bundle_dir>/<file>`; call directory removed
- [ ] Z12 (integration): a detached child of a fake agent overwrites a file in the fixture after exit — gate input (`_step_gate`) equals transferred bytes; races before/during transfer (parent replaced by symlink, regular→FIFO, growth) — failure or transferred bytes, external file unchanged
- [ ] Z14 (integration): a dangerous destination (dangling symlink at `<tmp>/target/.claude/settings.local.json`; hardlink with external twin) is placed by **trusted test code**, wrapping the real `safe_io.publish` — between agent exit and publish; placing beforehand is impossible: an existing node is skipped by the runner normally (`governance/runner.py:2627–2635`), and the agent itself cannot write to the target; a fake agent writes a JSON "hook" instead of the node; assertions: agent called, publish done, destination has new inode, gate read published bytes and refused, after pipeline completion external files byte-for-byte unchanged, symlink target not created
- [ ] separately: normal skip of an already existing regular node file is preserved
- [ ] N1/N6 on fake agent under real profile: first run on target without brief, without bundle and its parents — file transferred, `upstream_hashes` in prompt computed from real bundle
- [ ] config-surface tripwire (#489) remains around the call as a belt
- [ ] `uv run --frozen --group=governance pytest -q tests/test_governance_ops.py tests/test_governance_runner.py tests/test_governance_sandbox_live.py tests/test_author_sandbox_invariant.py` green (on macOS — no skips)

**Depends on:** [TASK-001, TASK-003, TASK-004]

**Touches:** governance/author_launch.py, governance/ops.py, governance/runner.py, governance/sandbox.py, tests/test_governance_ops.py, tests/test_governance_runner.py, tests/test_governance_sandbox_live.py, tests/test_author_sandbox_invariant.py

### TASK-006: Admission procedure `make sandbox-admit`
P1 | TODO   Est: 0.5d

**Execution:** agent session, PR per task; merge — human (diff touches PC).

Procedure §14, executed by operator with real harness. Result —
protocol and **proposed** admission entry; operator enters it into `admitted.toml`
in step H2.
Source: docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md §14, F22, F24–F26, F28; §16 N1, N2

**Checklist:**
- [ ] `make sandbox-admit` under profile §12 with real harness (absolute candidate path): Bash `true`→0, `false`→1, `exit 3`→3; `cd` persists; Write to `<call>/stage/a/b/node.md` with creating parent directories; write failure to target tree; snapshots of `$HOME`-surface and `/private/tmp` before/after — nothing outside call directory; probe from TASK-004 green — by raw `tool_result` from `stream-json`, not by model retelling
- [ ] not passed — entry not proposed; profile extension — a design change, not a contract line
- [ ] output: protocol `docs/evidence/<date>-author-sandbox-admit-<version>.md` and line for `admitted.toml` in stdout; procedure does not write to `contracts/`
- [ ] `make sandbox-admit` in Makefile help; test of stream-json parsing on a recorded fixture (portable)

**Depends on:** [TASK-005]

**Touches:** Makefile, governance/sandbox.py, tests/test_governance_sandbox.py

### TASK-007: Live v1 acceptance
P1 | TODO   Est: 1d

**Execution:** operator and agent session (live calls); protocol — PR per repo rule.

Positive half on live calls (§5, §16 N1–N6); precondition — H2 merged.
Until this task, protection is not considered active.
Source: docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md §5, §10 item 4, §16 N1–N6

**Checklist:**
- [x] claude node authoring with the **real** runner state location (`out/governance-runs`, `<calls>` by default) — for an external target AND for the target "devtools itself": file transferred, gate green, probe and §15 checks green
- [x] N1: node `upstream_hashes` match `git hash-object` of the real bundle
- [x] N3: in the call `stream-json` — reads of neighboring nodes and source layer and `git status/log/diff` with successful result
- [x] N4: successful model call and there is evidence of model API access — record this correspondence explicitly
- [x] N6: live first run on target without brief, without bundle and its parents — authoring passes
- [x] quality comparison (§10 item 4): control — **a separate manual operator procedure outside the runner authoring path** (direct claude call with the same prompt in a one-time target clone), without a bypass flag in the runner; gate and edge-check findings are compared; if something is missing under the wrapper — explicitly from a trusted source into the call config, NOT by opening `~/.claude` — gate is identical, edge-check for both sides PASS without findings (one case, n=1)
- [x] `AUTHOR_HARNESS=codex` failure on live run — §13 text, agent not launched
- [x] protocol (facts, sha, versions, cost) — in `docs/evidence/`

**Depends on:** [TASK-006]

Protocol: `docs/evidence/2026-10-12-author-sandbox-live-acceptance.md`.

**Touches:** docs/evidence/

### TASK-008: Documentation and promise audit
P2 | TODO   Est: 0.5d

**Execution:** agent session, regular PR; merge — per repo rule.
*Executor change (owner decision 2026-10-13):* the previously assigned
spec-runner is replaced by an agent session for TASK-008 only — the work
is documentation, a separate paid run is not required. Code, protected
chain, and acceptance criteria are not changed; spec status (draft) is not
approved by this decision.

After v1 describe what is covered and what is not, without promising more than §17.
Source: docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md §9, §17; docs/superpowers/specs/2026-09-21-edge-check-design.md D12a

**Checklist:**
- [x] D12a of the edge-check spec: claude author call write boundary — sandbox v1; uncovered (disp, codex, spec-runner#600 executors, other agents, §17) — named individually
- [x] §9 of design: what of the intermediate protection stays (tripwire — a belt), what is lifted by sandbox
- [x] guarantee boundary §19 of design (protection against direct and unintentional bypass, not against intentional PR) is reflected in `CLAUDE.md` line and in D12a without strengthening
- [x] tool line in devtools `CLAUDE.md`: author call sandbox, machine requirements (macOS, `sandbox-exec`, keychain element, harness admission), "limited guarantees, not full isolation"
- [x] grep over repo: no documentation or message line calls the sandbox "isolation" without §17 caveat — verified 2026-10-13: messages say "configuration isolation"; the only borderline formulation — docstring `AgentIsolationError` (`governance/author_launch.py`, PC, not changed per owner decision: don't touch code)
- [x] item `@id:author-agent-sandbox` in `TODO.md` — status; `make plan-check` without new errors

**Depends on:** [TASK-007]

**Touches:** docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md, docs/superpowers/specs/2026-09-21-edge-check-design.md, CLAUDE.md, TODO.md
