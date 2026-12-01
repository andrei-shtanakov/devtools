# Stage 1 df-installer acceptance on macOS arm64 and Ubuntu x86_64 — 2026-10-26

Task 13 of plan `docs/superpowers/plans/2026-10-16-df-installer-stage1.md`; spec B rev 8
`docs/superpowers/specs/2026-10-13-df-installer-design.md` §3.8 "Stage 1 acceptance".
Root tests: `tests/df/test_platform_root.py`, `tests/df/test_acceptance_root_{install,copy,
account}.py`; world — `tests/df/root_world.py`; observer — `tests/df/observe.py`; workflow —
`.github/workflows/df-stage1.yml`.

**Source.** Everything in sections 1–6 is taken only from artifacts of one run — the last full
run of the branch ([40238123506](https://github.com/andrei-shtanakov/devtools/actions/runs/40238123506),
head `2d2b8c4` — the last commit changing code, tests and workflow; the commit of this document
does not change code). Previous green runs are not considered as evidence (owner decision
25.10). A fact not in artifacts is marked **(not from artifacts)** with the source. Root commands
were run only on disposable GitHub runners, never on a human machine.

**Result.**
- fixture acceptance of the mechanism: **pass** (macOS arm64, Ubuntu x86_64);
- OS observer: **observed** in both cells — each of 104 (macOS) and 106
  (Ubuntu) observations `observed`; guarantee "root does not open source" confirmed **within
  the limits named in section 3**;
- verified by fault injection: interruption inside each route action, inside acceptance
  (`member`, `mid-copy`), after activation, on each account creation command (section 2);
- designed, not tested: **power loss** (§3.3);
- no findings against spec B rev 8; owner decisions 26.10 — section 7, Task 14 changes
  in acceptance — section 8;
- stage 1 per §10 **not closed**: `core` live not run, harness isolation not confirmed,
  role-based checks — stage 2 gates.

## 1. Run

| | |
|---|---|
| run | [40238123506](https://github.com/andrei-shtanakov/devtools/actions/runs/40238123506) |
| head | `2d2b8c40d95f5566ed4fa4078bca31cdaea278df` (branch `feat/df-stage1-task13`, PR #632, event `pull_request`) |
| workflow | `df-stage1`, `DF_STAGE1_SCOPE: full`, `DF_STAGE1_K: ""` (full coverage, no `-k`); last step `scope guard` — success (different coverage or non-empty `-k` — red) |
| date | 2026-10-25, 22:00–22:21 UTC (26.10 Tbilisi time) |

| | macOS | Ubuntu |
|---|---|---|
| runner | `macos-15`, macOS 15.7.9 (24G830), arm64 | `ubuntu-24.04`, Ubuntu 24.04.5 LTS, kernel 6.17.0-1022-azure, x86_64 |
| architecture check | `uname -m` = `arm64` | `uname -m` = `x86_64` |
| `uv` | 0.11.23 (pinned; = `UV_PROJECT_KEYS_0_11_23`) | 0.11.23 (same) |
| test Python | 3.12.13 | 3.12.13 |
| release Python | `cpython-3.12.13-macos-aarch64-none` without Tcl/Tk | `cpython-3.12.13-linux-x86_64-gnu` without Tcl/Tk |
| `sudo` | 1.9.13p2 | 1.9.15p5 |
| approved `tar` | `/usr/bin/tar` → `/usr/bin/bsdtar` (bsdtar 3.5.3, libarchive 3.7.4) | `/usr/bin/tar` (GNU tar 1.35) |
| approved `git` | `/usr/bin/git` (2.39.5 (Apple Git-154); Command Line Tools, R96) | `/usr/bin/git` (2.55.0) |
| `uv` in world | root copy `<R>/cli/uv` (R88) | same |
| observer | `eslogger` (Endpoint Security), detached launch | `auditd` (installed in Step 0) |
| regular run `tests/df` (`-m 'not slow and not harness'`, with `network`) | 2851: 2731 passed, 120 skipped, 0 failed | 2844: 2704 passed, 140 skipped, 0 failed |
| root run (`-m root`) | 119: 113 passed, 6 skipped, 0 failed | 112: 111 passed, 1 skipped, 0 failed |
| root run duration | 15:17 (step 22:05:56–22:21:13; junit 915 s) | 11:15 (step 22:03:28–22:14:43; junit 674 s) |

Root run skips — platform-only `skipif`, not a single skip from the root gate:
macOS — 6 Linux-only tests (`test_account_created_through_main_linux` ×2,
`test_gnu_padding_with_small_pipe`, `test_step2_and_lock_under_setgid_parents_real_linux`,
`test_linux_loader_residuals`, `test_posix_acl_makes_auth_unreadable_linux`); Ubuntu — 1 macOS-only
(`test_home_acl_facts_macos`). Post-run `tests/df/ci_junit.py` check:
canary `test_root_gate_open` passed, all collected root tests (`root-collected.txt`: macOS
119, Ubuntu 112) are present in `junit-root.xml`. Regular run skips —
root tests (gate closed without root), platform-based and host-condition skips (macOS: case-insensitive FS; Ubuntu: system `python3` ≥ 3.12, FS is case-sensitive
and normalization-sensitive); no skip for "uv not pinned"
(`DF_REQUIRE_PINNED_UV=1`).

**Plan Step 4 rows per cell.**
- FULLFSYNC (macOS, decision (a), R33.F10): no `sync-note` lines in 85 root run logs —
  all directories accepted `F_FULLFSYNC`. "No `sync-note`" covers only
  directory syncs.
- `distributions-note` from `verify` step (Task 7a), both cells (macOS 22, Ubuntu
  25 lines, same text): "distribution metadata consistent with lock (claimed); does not
  prove absence of extra code or origin of release files".
- `uv` version of run 0.11.23 = version in `UV_PROJECT_KEYS_0_11_23` name: `uv` settings list
  rechecked for this version.
- Release Python without Tcl/Tk (owner decision 25.10, spec §3.4): `TCLTK_REMOVED_3_12_13`
  removed by build before `seal`; `import tkinter`, `_tkinter`, `turtle`, `turtledemo`, `idlelib`
  give `ModuleNotFoundError`, `ssl`, `sqlite3`, `ctypes`, `venv`, `dfprobe --help` work
  (`test_installed_python_has_no_tk_but_core_works`, pass in both cells). Composition of
  `python/<key>/bin` — 12 names (without `idle3*`), identical on both OSes
  (`boundary/<platform>.json`).
- Residual risk (§3.2, R33.F28): `df-build` processes that survived an installer failure during
  `run_build` can write to future `releases/<id>`. Root test does not run this window
  (section 4).
- Harness isolation (R85, preflight check line verbatim): "harness isolation:
  claude 2.1.309, codex 0.163.0 (macOS) — not verified; Linux — not measured; live acceptance of model roles not passed (owner decision 24.10)".
- `core` live: **not run** (waiting for `df-manifest-profiles`).
- Task 9 fault matrix on real Linux FS: `test_crash_matrix` and pinned twins
  passed in regular Ubuntu cell run (`junit-ordinary.xml`). Slow set (`-m slow`,
  about 90 minutes) is not in CI and was not run on Linux; full enumeration was run
  locally on macOS in Task 9 (9-D2) **(not from artifacts: Task 9 `progress.md`)**.

## 2. Coverage of §3.8 (R95)

View: **root** — real FS, root, `df-build` — real OS account, both cells, unless stated
otherwise; **emulation** — `fake_world` + fault model (`crash_model`) on cell FS, regular
run of both cells; **unit** — model or synthetic stream in regular run of both cells;
**not tested** — no test. Interrupt "inside action" in root tests — first
`fsutil.fault_point` inside it, stop `Killed` (exception in process, producer `finally`
executes), FS state is real.

*Installation and restore*

| §3.8 row | tests | view |
|---|---|---|
| clean install | `test_clean_install_reaches_level1` (level 1 from facts) | root |
| repeat `init` after interrupt at each step and inside each accept phase; partial tree not accepted | `test_rerun_after_interrupt[build-dir, build, seal, copy, verify, admin, register, activate, launcher, commit-config]`, `test_crash_inside_accept_real_fs[member, mid-copy]`; prep steps — `test_install_steps::test_interrupt_prep_step_then_rerun_completes`; log does not accept partial — `test_scenarios::test_partial_tree_not_accepted_by_journal` | root; emulation; unit |
| regular pass walks automaton in order | `test_clean_pass_walks_automaton_in_order` | root |
| crash between `current` and `launcher`/`commit-config` → same id, command exists | `test_crash_after_activation_real_fs[activate, launcher]`; `test_crash_windows::test_crash_after_activation_completes_same_id` | root; emulation |
| damaged release under incomplete install → refusal before changes, manual restore | `test_install_i9::test_i9_switched_damaged_refused`, `test_i9_registered_damaged_before_activate_refused_early`; manual restore — `test_install_i9::test_i9_procedure_{reinstall, first_install, after_switch_back, reentrant, step_undone_by_os_crash}`; `test_install_steps::test_damaged_first_install_names_pending_then_current`, `test_damaged_under_resume_is_refused_with_a_way_out` | emulation (no root test) |
| crash between account creation and `ready`, between temp home dir and `chown`, after user record and each attribute command → repeat to `ready`, UID/GID as expected | `test_partial_account_creation_resumed[intent, attr:1…attr:9 (macOS: 9 dscl commands) / attr:1…attr:2 (Linux: groupadd, useradd), home-mkdir, home-chown, home-rename]` | root |
| foreign dir on home path, foreign record, record with conflicting attribute not adopted | `test_foreign_home_dir_not_adopted`, `test_conflicting_record_not_adopted[record-before-intent, user-before-intent, partial-with-conflicting-gid]` | root |
| interrupt after home dir `rename`, repeat to `ready`, then OS crash → dir in place (spec l.1757–1758) | Ubuntu: `test_account_created_through_main_linux[process, os]` — real process via `main`; `os` half — `sync`, `drop_caches=3`, new `boot_id` **without power loss**; unsynced loss — `test_crash_windows::test_account_created_through_main[os]`, `test_created_home_is_durable_before_ready` | root (process and cache flush only); **OS crash — emulation only** |
| regular path `none → creating → ready` without check substitution | every clean install (`create_build_user`, `verify_build_user` are real) | root |
| process crash after `releases.toml` `rename` / last command file, repeat, OS crash; rollback via `main → recover_pending` | `test_crash_windows::test_visible_unsynced_then_retry_then_os_crash`, `test_rollback_with_unsynced_fact_then_os_crash`, `test_rollback_durable_before_pending_removed`; `test_crash_matrix::test_crash_matrix` with twins | emulation |
| process crash between `rename current` and `/opt/df` sync, then OS crash | `test_crash_windows::test_process_crash_after_current_rename_then_os_crash` | emulation |
| reader and install transition, controllably interleaved | `test_crash_windows::test_reader_interleaved_with_install_commit`; reader without root does not open lock — `test_journal::test_reader_never_opens_lock` | emulation; unit |
| crash after activation before journal write → level 1 by facts; fake journal record gives no level | `test_crash_windows::test_crash_after_activate_before_journal_done`; `test_doctor::test_level1_ignores_journal` | emulation; unit |
| two simultaneous `init`; two simultaneous `models set` | `test_install_steps::test_init_lock_loser_changes_nothing`; `test_models::test_concurrent_sets_of_two_roles_both_persist` | unit |
| — | power loss (§3.3) | **not tested** |

*Acceptance*

| §3.8 row | tests | view |
|---|---|---|
| file tamper in release → `doctor` "violated" | `test_tamper_after_install_doctor_broken` | root |
| live writer in staging: replace dir with link, change link target, FIFO, hard link to root-only file, saved descriptor, growing file and tree | `test_live_writer_during_copy[dir-to-link, link-retarget, file-to-fifo, hardlink-root-only-file, saved-fd-writer, growing-file, growing-tree]`, outcomes — below; `test_build_user_after_seal_cannot_touch_destination` | root, observation |
| real producer → real acceptance: empty and non-empty tree, root record, long and non-ASCII names, links; digest = source digest | `test_real_tar_from_build_user_accepted[full, empty]`; `test_receive::test_real_tar_stream_accepted` | root, observation; unit |
| stream with `../x`, absolute name, link as dir, device, link to unaccepted file, root record non-dir or not first, unknown pax key → refusal | `test_receive::test_bad_names_refused`, `test_symlink_as_intermediate_dir_refused`, `test_device_fifo_sparse_refused`, `test_hardlink_to_unaccepted_target_refused`, `test_root_record_rules`, `test_unknown_pax_key_refused` | unit (synthetic stream; no root test) |
| producer went silent → refusal by deadline, producer terminated, lock free, partial root copy `0700` until next run, `copy-partial` removes it | `test_silent_producer_released`, `test_forked_producer_reaped_via_spawn_as` (both — via `bootstrap init`, deviation from R89 accepted); `cleanup` route — `test_routes::test_cleanup_removes_both_trees_in_route_order` | root; unit |
| extended header exceeds limit; corrupted checksum → refusal | `test_receive::test_oversized_pax_refused_before_body_read`, `test_malformed_stream_is_tree_error[bad-checksum]` | unit |
| cleanup of growing tree → quarantine within budget, install continues; next install removes remainder; root does not open tree | `test_cleanup_of_growing_tree_quarantined_within_budget[writer, deadline]` (leaf `cleanup_tree(budget=5)`, R89), `test_quarantine_removed_by_next_install`, `test_cleanup_of_000_tree` | root, observation |
| links: escape via `..`, absolute target, chain → refusal | `test_dangerous_link_in_artifact_refused[/etc, ../../.., {LR}/../../../../etc/passwd, chain]` | root |
| links: cycle → refusal | `test_digest::test_link_cycle_refused` | **unit only** (no root test) |
| internal absolute link after rename and copy accepted | `test_internal_absolute_links_survive_rename_and_copy` | root |
| missing entrypoint; direct `shebang` with broken `--help` → refusal | `test_missing_entrypoint_and_broken_help_refused[missing, broken-help]` | root |
| native interpreter without `shebang` accepted | `test_boundary::test_native_without_shebang_accepted`; implicitly — every root install passes `verify` with `venv/devtools/bin/python*` links to native interpreter | unit; root only implicitly |
| run after removing build dir and cache | `test_runs_after_build_dir_and_cache_removed` (`dfprobe --help` and `dfprobe` from `df-build` without network) | root |

*Observation, boundaries, controls*

| §3.8 row | tests | view |
|---|---|---|
| root does not open, list, or execute source object along the entire path | observations in accept, cleanup and route tests (section 3) | root, observation |
| twins: root child `/bin/cat`; root process `ctypes libc.open`; `prepare-dir-reopen` | `test_root_access_observer_twins[root-child-cat, root-ctypes-open, prepare-dir-reopen, exec-source, hardlink-out, moved-out, rename-refused, symlink-out, held-fd-read, held-fd-readdir]` | root |
| pre-existing `df-build` (UID 0, admin group, foreign home, not in `accounts.toml`) → refusal before build | `test_preexisting_build_user_refused_before_build[uid0, admin-group, foreign-home, not-in-accounts]` | root |
| approved CLI in `df-build` dir, via link, with ACL → refusal before execution | `test_untrusted_cli_refused_before_exec[builder-owned-parent, intermediate-link, acl-write]` | root |
| `df-build` does not create, write, rename, delete, or change permissions in release, journal, `/etc/df` (and in administrative code) | `test_build_user_cannot_modify[release, journal, etc, admin × create, write, rename, delete, chmod]` (20), paired operation in `build_home` passes | root |
| positive controls; broken `run_as` fails acceptance; network available unrestricted and unavailable with restriction | fixture `controls`; `test_broken_run_as_fails_suite[always-1, whoami-fails, whoami-mismatch, write-fails, write-as-root, network-code, network-not-launched]`; `test_entrypoint_has_no_network` | root |

Non-§3.8 rows, but items from task decisions (R40, R26, Task 8a/9): `test_boundary_on_real_release`,
`test_admin_python_on_real_host`, `test_step2_and_lock_under_setgid_parents_real_linux`
(Ubuntu), `test_linux_loader_residuals` (Ubuntu), `test_gnu_padding_with_small_pipe` (Ubuntu),
`test_tar_failure_as_root`, `test_sudo_rules_real`, `test_posix_acl_makes_auth_unreadable_linux`,
`test_home_acl_facts_macos`, `test_darkfactory_command_works_and_is_immutable`,
`test_no_df_in_path`, `test_installed_python_has_no_tk_but_core_works`; in regular run —
`test_inputs::test_fetch_reference_sha_from_github` (`network`, R79: SHA fetch from GitHub
`--depth=1` via approved git), `test_admin::test_uv_refuses_corrupt_download`,
`test_admin::test_admin_python_relocation_precondition`.

**Live writer outcomes** (`junit-root.xml`, `outcome` property; both outcomes allowed by §3.8,
in none did root-only content end up in the result):

| case | macOS | Ubuntu |
|---|---|---|
| `dir-to-link` | accepted; change entered stream 16/16; changed 16/16 | refused `copy: producer exited with code 1; stderr: /usr/bin/tar: ./s5: file changed as we read it`; changed 16/16 |
| `link-retarget` | accepted; change entered stream 16/16; changed 16/16 | refused `copy: producer exited with code 1; stderr: /usr/bin/tar: ./s5: file changed as we read it`; changed 16/16 |
| `file-to-fifo` | refused `copy: unsupported member type b'6'; stderr:`; changed 16/16 | refused `copy: unsupported member type b'6'; stderr: /usr/bin/tar: ./s5: file changed as we read it`; changed 16/16 |
| `hardlink-root-only-file` | refused `copy: unexpected end of stream; stderr: tar: (null)`; changed 16/16 | accepted; changed 0/16 |
| `saved-fd-writer` | accepted | refused `copy: producer exited with code 1; stderr: /usr/bin/tar: ./pad-grow: file changed as we read it` |
| `growing-file` | accepted | refused `copy: producer exited with code 1; stderr: /usr/bin/tar: ./pad-grow: file changed as we read it` |
| `growing-tree` | accepted | refused `copy: producer exited with code 1; stderr: /usr/bin/tar: ./grow: file changed as we read it` |

Ubuntu `hardlink-root-only-file`: none of the 16 hard links was created
(`protected_hardlinks`: `ln … Operation not permitted`), so the assertion "tar aborts
on root-only file" is measured **macOS only**. GNU tar refusal `file changed as we read it`
depends on whether the writer reached before the file was read: outcome of a single case may change between
runs, the test accepts both.

`test_build_user_after_seal_cannot_touch_destination`: not a single attempt by `df-build` to create or append to a file in `releases/<id>` after `seal` opened it (property `tries`: macOS `{'EACCES': 18, 'ENOENT': 38, 'OPENED': 0, 'other': 0}`, Ubuntu `{'EACCES': 28, 'ENOENT': 82, 'OPENED': 0, 'other': 0}`); outcome accepted in both cells.

## 3. Observer

**Status per cell.** macOS: 104 observations, all `observed`; Ubuntu: 106, all
`observed` (`observe/*.json`). Of these, repeat route after interrupt (13-E) — 36 per cell
(`build-dir` 13 phases, `build` 8, `seal` 8, `copy` 5, `verify` 2), twins — 11 files per cell
(`prepare-dir-reopen` gives two: `-clean` and `-reopen`), rest — acceptance, cleanup, `seal`,
leaf build (13-D). Not a single `unobserved`: accept, cleanup or route test with
`unobserved` fails, not passes.

**Mechanism (R98).**
- macOS — `eslogger open readdir exec --format json`, launched detached (its own parent is muted
  by it); each line carries `global_seq_num`, gap — `unobserved`
  (`stats.seq_missing` = 0 in all observations).
- Linux — `auditd`, rule `-a always,exit -F arch=b64 -S <syscalls> -F dir=<dir> -F euid=0`
  for each source and label dir; `never`/`exclude` rule on host or growing `lost` —
  `unobserved`.
- Matching — by identity `(st_dev, st_ino)` of source objects, listed by `lstat`
  before entry and at `watch()`, and by path as written to disk (case and normalization aliases —
  refusal). Source parent chain, write and identity are verified on entry and on
  exit. Positive control — unique label in a separate `control` dir that
  the observer creates on entry and as the last action on exit, and must see.
- Twins in both cells produced a violation where required (`root-child-cat`,
  `root-ctypes-open`, `exec-source`, `hardlink-out`, `moved-out`, `prepare-dir-reopen`; on
  macOS also `held-fd-readdir`), and clean `prepare_dir` — no violations (`observe/*.json`).

**Limits, verbatim from `Observation.limits` artifacts** (one set in all cell observations):

- macOS (`eslogger`):
  - `before-watch`: "accesses before entering observation and before watch() are not observed"
  - `created-moved-out`: "only source objects listed on entry and the directory added via watch() are matched by identity (inode); others — created in source after entry or after watch(), and those already in the watch() dir before watch() was called — are matched only by path: moved by df-build to a dir outside sources, they are not tracked further"
  - `entry-exit-only`: "source parent chain, write and identity are verified on entry and exit; a change reverted between the two checks is not visible"
  - `detached-process`: "surviving process check goes through the descendant tree of this process; a process that detached from it (double fork/setsid transitioning to init/launchd) and its accesses after the final label are not visible"
  - `held-fd-read`: "read/mmap through a descriptor opened before observation — not an event"
  - `symlink-out`: "open via source link to object outside sources is reported as the target object — not a violation"
  - `other-ops`: "only open, readdir, exec are observed; stat/rename/unlink, clonefile/copyfile (content copy without open) — no"
  - `es-default-mutes`: "processes from the ES default mute set (if eslogger does not remove it) are not visible — not measured"
- Linux (`auditd`):
  - `before-watch`: "accesses before entering observation and before watch() are not observed"
  - `created-moved-out`: "only source objects listed on entry and the directory added via watch() are matched by identity (inode); others — created in source after entry or after watch(), and those already in the watch() dir before watch() was called — are matched only by path: moved by df-build to a dir outside sources, they are not tracked further"
  - `entry-exit-only`: "source parent chain, write and identity are verified on entry and exit; a change reverted between the two checks is not visible"
  - `detached-process`: "surviving process check goes through the descendant tree of this process; a process that detached from it (double fork/setsid transitioning to init/launchd) and its accesses after the final label are not visible"
  - `held-fd-read`: "read/mmap through a descriptor opened before observation — not an event"
  - `symlink-out`: "open via source link to object outside sources is reported as the target object — not a violation"
  - `identity-scope`: "audit rules track only the observed directories (sources, control, scope): root accesses to objects under them are visible, and only to them; a source object that df-build hard-linked or moved outside their boundary (e.g., to /var/tmp), root reads there undetected; without scope, identity matching is absent"
  - `other-ops`: "only creat,execve,execveat,getdents,getdents64,open,open_by_handle_at,openat,openat2 are observed; stat/rename/unlink, sendfile/copy_file_range on a foreign descriptor — no"
  - `held-fd-getdents`: "getdents on a held descriptor is not observed"
  - `b32-io-uring`: "32-bit syscalls (arch=b32) and open via io_uring are not observed"

**Limits specific to this run.**
- **Linux: repeat route without `scope`** (13-E). 36 Ubuntu route observations ran without
  the `scope` dir, so for them the `identity-scope` limit applies in full: only accesses under
  the observed dirs are visible (holders of `releases/`, `staging/`,
  `staging/<id>`, quarantine), an object moved by `df-build` outside them is not tracked,
  identity matching outside them is absent. Reason: with `scope=<R>` the full copy and release digest from root generated so many events that `ausearch` lost labels (`unobserved`), and a reused inode from the deleted tree gave a false violation. macOS is not affected:
  `eslogger` matches identities anywhere. Not a single §3.8 row is left without
  evidence: leaf observations 13-D ran with `scope`.
- **Holder instead of deleted tree** (13-D). Cleanup removes the source, and the observer
  cannot hold a deleted source, so cleanup, `seal` and route repeat are
  observed through a holder dir (`staging/<id>`, `releases/`, `.quarantine`,
  `build_home`). Exception — only the access whose path is **exactly** the holder path, and only
  the named operation (and one relative form, below): `open`/`openat` of holder (pinned parent §3.3 p. 2, `seal`),
  `.quarantine` listing by quarantine repeat (§3.3 p. 4); on route holders root
  (`releases/`, `staging/`, `staging/<id>`, quarantine) allow `open` and listing,
  `build_home` — `open` only. Route also allows bare relative name `<id>` — the `staging/<id>` box when
  `releases/<id>` is not a source (`test_acceptance_root_install.py`, `RouteObserver`): `openat`
  on the `staging/` holder descriptor, for which `auditd` writes only the name in PATH (macOS
  `eslogger` gives full path); in this run there are 4 such records, all on
  Ubuntu, path `c684cfda9cfd-linux-x86_64-1`, in `verify` observations after interrupt
  of `build-dir`, `build`, `copy`, `seal` (`observe/test_rerun_after_interrupt_*-verify.json`).
  Any other access under the holder — a violation. Non-empty
  `violations` in `observe/*.json` (e.g., 45 files on macOS and 36 on Ubuntu
  outside twins) — only such accesses to the holders themselves; tests verify this by filtering.
- **macOS: `sudo` opens `build_home` with `euid = 0`.** `sudo` of role launch
  (`run_as`/`spawn_as`) opens its working dir `build_home` on each launch
  (`exe` `/usr/bin/sudo` in violation candidates). This is not a §3.8 violation: source —
  temp dir **inside** `build_home`, `build_home` itself — its parent; on Linux
  (`unshare`/`setpriv`) no such open occurs. Consequence — rule: working dir of role launch is never the builder tree (spec §3.8 "Observation", section 7 p. 5).
- **Deferred observer minor items** (not closed, accepted): 13-B re-review 2, m1 —
  `scope` not re-verified on exit (only root can change `scope` chain); m2 —
  `_Audit.watch` creates the label even on failed `auditctl`, verdict is still `unobserved`.
  13-D re-review, m1 — continuous writers (`saved-fd-writer`, `growing-file`,
  `growing-tree`) in the accepted branch have no assertion "change entered stream", only that
  write occurred during copy; m2 — the forked producer test relies on exactly one `end` call.

## 4. Limits (R80) and timing

- **Proxy.** `env -i` build drops proxy variables; runners have no proxy — not tested.
- **Submodules and LFS.** Submodules come out empty, LFS remains as pointers; the fixture
  project has neither — not tested.
- **`export-subst` and `filter="data"`** diverge between build and `fetch_reference`; the fixture
  project has none — not tested.
- **`[tool.uv]`** is dropped by `UV_NO_CONFIG`; installing such a project fails (unit
  `test_install_steps::test_uv_config_refused_before_build_lists_all_repos`); the fixture
  has no `[tool.uv]`.
- **Tcl/Tk (F-L1).** Finding 13-B: rule (c) refused Tcl/Tk python-build-standalone on
  Linux (search path `/tools/deps/lib`); owner decision 25.10 — release Python without Tcl/Tk,
  rule unchanged. v1 delivery limitation: `tkinter`/`turtle`/`idlelib` absent from release Python. R99: launchers `bin/idle3*` and Tcl packages `itcl4.3.5`, `thread3.0.4` are part of the named components. R100: profile Python without measured list (any other than 3.12.13) — `manifest` step refusal, README line.
- **Xcode (R96).** A Mac whose active developer directory is `Xcode.app` in
  `/Applications` (on the image — uid 501, `/Applications` with group write) gets
  `approved_cli_problems` refusal: `/usr/bin/git` leads there via `xcrun`. Runner is configured to Command
  Line Tools (`step0/xcode-select.txt`: `before: /Applications/Xcode_16.4.app/Contents/Developer`, `after: /Library/Developer/CommandLineTools`), CLT verdict — `[]` (`step0/root.json`). `make` CLT on runner — real binary (not xcode-select shim), and `/usr/bin/make` is accepted: `test_o3_real_make_verdict_follows_clt` (regular macOS run, pass) asserts host verdict in both directions — refusal "xcode-select wrapper" where CLT `make` is linked with libxcselect, and `[]` where not.
- **13-C.**
  - OS crash after home dir `rename` (l.1757–1758) tested only by emulation;
    root half `os` — process, `sync`, cache flush and new `boot_id`, without power loss;
  - loader remnants (R75) measured by `LD_DEBUG=libs` only at `--version` startup:
    libraries that CLI loads later (e.g., `git-remote-https` — libcurl/TLS) are not
    measured;
  - R26 remnants are empty on the standard `ubuntu-24.04` image: no
    `glibc-hwcaps`/`tls` subdirs, no `ld.so.cache` entries outside `ld.so.conf`, all loaded — in
    `SYSTEM_LIB_DIRS` (`loader/linux-residuals.json`: git — `libc`, `libpcre2-8`, `libz`; tar —
    `libacl`, `libc`, `libpcre2-8`, `libselinux`; uv — `libc`, `libdl`, `libgcc_s`, `libm`,
    `libpthread`, `librt`; plus `ld-linux-x86-64`). A host with hwcaps packages or other cache not
    measured; accepted owner limitation remains.
- **13-D.**
  - "quarantine" in §3.8 — tree in quarantine (`.quarantine/<id>.<n>`), not the
    `.quarantine` dir (listed by §3.3 p. 4); spec updated;
  - Ubuntu `hardlink-root-only-file` — 0/16 links (`protected_hardlinks`), "tar aborts"
    measured macOS only;
  - growing tree cleanup time: `writer` variant — 1.96 s (macOS), 0.76 s (Ubuntu); `deadline` variant (20 000 `000` dirs, budget 5 s) — 5.13 s and 5.03 s, i.e., deadline refusal with kill and cleanup process collection; silent and forked producer refusal — after 45.16/47.29 s (macOS) and 45.07/45.10 s (Ubuntu) with 45 s deadline (tolerance — deadline plus producer collection); GNU padding with 4096-byte pipe (Ubuntu) — 16941056-byte stream accepted in 5.20 s.
- **13-E.**
  - interrupt "inside `build`" — mark after real build: window in which `df-build`
    still writes `releases/<id>` (repeat as `b-partial`, residual risk R33.F28), not run
    by root test;
  - real `darkfactory doctor` process proves only immutability of administrative
    code, administrative Python and `bin`; level 1 and release immutability — in process
    (`doctor.level1_checks` over `<R>` snapshot), because `df.cli` in the command process reads
    `/` (section 7 p. 2; that was before Task 14 — seam removed D2, see section 8);
  - real `doctor` check is strong by equality "check for check" with model
    (`id`, status, reason), not by `SEAM_CHECKS` set (9 ids: `etc.schemas`,
    `release.active`, `release.digest`, `release.admin`, `release.inputs`, `release.perms`,
    `release.boundary`, `trusted.paths`, `build.user`), which is only its upper bound.
    Measured (`install/test_darkfactory_command_works_and_is_immutable.json`, `doctor_not_ok`
    field, both runs, both cells same): not `ok` — 8 of 9: `etc.schemas`,
    `release.admin`, `trusted.paths`, `build.user` — "violated"; `release.digest`,
    `release.inputs`, `release.perms` — "data unavailable"; `release.boundary` — "not
    checked". `release.active` absent from not-`ok` list;
  - `build-dir` observed with exactly 13 phases (`OBSERVED_PHASES`) — intentional stretch:
    reordering reads classification in `install.py` will fail the test;
  - Linux §3.4 (`boundary/linux-x86_64.json`): PBS interpreter not linked with libpython
    (`libpython_linked: false`; NEEDED — system `libpthread`, `libdl`, `libutil`,
    `librt`, `libm`, `libc`; RUNPATH `$ORIGIN/../lib`); whether `lib/libpython3.12.so.1.0._pth` is read not checked —
    probe exits early since interpreter is not linked with libpython (inference, not measurement); `uv` threshold: path `bin/python` up to 124 bytes — direct `#!`, from
    125 — sh trampoline, same on both OSes — this is a `uv` constant, not kernel limit;
    `$ORIGIN` via links `venv/devtools/bin/python*` stays inside (all dependencies —
    system sonames, no exits); `sys.path` of `-I` and `-P` runs match on each OS;
    composition of `python/`, `python/<key>`, `python/<key>/bin` and link texts — as
    pinned, no `python/<key>/lib/lib`; on macOS — same (interpreter with `@executable_path/../lib`),
    except `$ORIGIN` via link: `origin_via_link` on macOS is empty — probe searches only
    `$ORIGIN`/`@loader_path`, nothing measured through links there.
- **Timing.** Root run: 15:17 (step 22:05:56–22:21:13; junit 915 s) (macOS), 11:15 (step 22:03:28–22:14:43; junit 674 s) (Ubuntu), job limit — 180 min.
  Clean install from `manifest` to `commit-config done` (transition to `committed`) (`journals/test_clean_install_reaches_level1.jsonl`):
  13.5 s (macOS), 14.2 s (Ubuntu), 10 `drive` iterations (one action per iteration from
  `build-dir` to `commit-config`). Time for `full`/`intact` journal digest not written separately;
  interval between `done` of one action and `start` of next (classification with tree digest) — at most 0.47 s (macOS) and 0.70 s (Ubuntu), largest — after
  `register`/`activate`/`launcher`, when classification reads the whole accepted release.

## 5. tar failure as root (R81)

`test_tar_failure_as_root`, file unreadable by `df-build` (`junit-root.xml`, properties
`tar_refusal`, `tar_stderr`):

- macOS (bsdtar 3.5.3): refusal `unexpected end of stream; stderr: tar: (null)`; producer stderr — `tar: (null)`.
- Ubuntu (GNU tar 1.35): refusal `producer exited with code 2`; producer stderr (two lines):

  ```
  /usr/bin/tar: ./src/secret: Cannot open: Permission denied
  /usr/bin/tar: Exiting with failure status due to previous errors
  ```

Refusal is correct in both; bsdtar text is sparse (`tar: (null)` does not name the file), GNU tar names the file and exits with code 2.

## 6. Harness row (R85)

Verbatim from Task 13 preflight check: "harness isolation: claude 2.1.309, codex 0.163.0
(macOS) — not verified; Linux — not measured; live acceptance of model roles not passed
(owner decision 24.10)".

## 7. Owner decisions 26.10

Decisions brought to the owner based on run 40238123506 results, resolved 26.10. The source of each
outcome — the named commit on branch `feat/df-stage1-task14` (PR #633) and `df-stage1` run on it,
not the run from sections 1–6.

1. **Rule (c) and regular native wheels.** Measurement of run 40238123506
   (`boundary/<platform>.json`, `native_wheel`): `pillow==11.0.0` in release Python environment —
   Linux **10 problems** (each `pillow.libs` library whose dependency is another nested
   library: "dependency … not found in system dirs"), macOS **1 problem**
   (`PIL/.dylibs/libjpeg.62.4.0.dylib: search path '/usr/local/lib': outside release and system
   dirs`). Decision: "first inventory, then decision … do not automatically exclude
   needed dependencies or allow any soname found anywhere inside the release".
   Outcome: `core` inventory (Task 14-B, `224c984`, refinement `35cacdf`; run
   [40277653777](https://github.com/andrei-shtanakov/devtools/actions/runs/40277653777), both
   cells green; table — section 8) — all 6 members on both OSes have rule (c) giving 0
   problems. Rule (c) **unchanged**; no (c) decision needed for current `core` inputs.
   Measurement inputs — member master on 26.10 (`CORE_PINS`), not manifest pins: pin change
   requires re-inventory (TODO.md item `df-installer-stage1-live`).
2. **Split root.** Command input was substituting `_ROOT`, while `df.cli` in its process took
   `default_layout()`. Decision: one root. Outcome: D2 (`a8cb485`) — input passes
   `df.cli.main` its root layout, entry modes without it are a program error, `SEAM_CHECKS`
   removed, real `doctor` report equals level 1 process check by check; run
   [40270314652](https://github.com/andrei-shtanakov/devtools/actions/runs/40270314652)
   (head `b214231`) is green in both cells. Set of key call arguments — frozen
   inter-version contract alongside the `_ROOT` line, as well as `df.paths.Layout(Path(<root>))`
   (spec §3.9).
3. **Decoy refusal with `ready` record.** Install was refusing with `build-user:
   postcondition not met` without reason. Decision: refusal names the reason. Outcome: D3
   (`57fb69a`) — "postcondition not met: <reasons>" (problems from `verify_build_user`, or if
   absent — mismatch between `whoami df-build` and the record); root decoy test verifies log line text and stderr (section 8).
4. **Release Python as root.** Decision (owner text): "Prohibit running release Python as root —
   explain primarily as a trust boundary: this is the builder artifact's code. Bytecode writing is
   an additional consequence; -B does not make such a run permissible".
   Outcome: README, "Run rules".
5. **Role launch working dir outside builder tree.** Decision: "Working dir outside
   builder tree must be ensured by the launcher, and README describes this rule".
   Outcome: README "Run rules"; spec §3.8 — launcher's responsibility, not operator's;
   plan "Outside this plan" — requirement for `df-launch` stage 2 with stage 2 test.
6. **Xcode limit (R96).** Decision: "Xcode limit is better formulated through the
   actual reason: the selected developer directory or its path chain does not pass the
   trust policy. Do not name Xcode.app itself as the refusal reason. Describe the supported
   variant with Command Line Tools separately". Outcome: README "Approved CLIs", trusted
   path policy unchanged.
7. **Root command code in CI.** Decision: "PR code under sudo on disposable GitHub-hosted
   runners — consider acceptable for this acceptance". Outcome: workflow `df-stage1.yml` unchanged.
8. **Signed spec B rev 8 edits in this branch (e80295f).** Two different classes:
   - (a) measurements and formulations **not changing any check**: §3.4 — measurement note
     (PBS 3.12.13 interpreter on Linux not linked with libpython, `lib` name ban
     remains), trampoline threshold named as `uv` threshold (124/125 bytes), not kernel limit;
   - (b) §3.8 "Observation" clarifications per implemented check, **not changing any check**: identity and disk-write matching (R93/R98), "quarantine" = tree in `.quarantine/<id>.<n>`, `build_home` — source parent;
   - rule "role launch working dir — not builder tree": no stage 1 checks changed, but 26.10 became launcher's responsibility and **adds stage 2 requirement** —
     `df-launch` and stage 2 test (p. 5, plan "Outside this plan");
   - **R101 — not an editorial clarification, but an explicit limit on what acceptance proves**
     (accepted by owner 26.10: "Accept R101 as an explicit proof limit, not an editorial clarification. Wording 'no edit changes the guarantee' is not precise enough here"). Paragraph "Observer not complete": guarantee "root does not open source" is proven only within `Observation.limits` (section 3), not unconditionally —
     per owner condition 25.10 ("I1–I3 closed or guarantee limited"). In spec §3.8 this is stated in one sentence (26.10).

Review 14-A note (M1) added to spec §3.9: `df.cli.main` call from entry carries `layout`,
and this set of key arguments together with layout construction
`df.paths.Layout(Path(<root>))` from administrative code — a frozen inter-version
contract, like the `_ROOT` line (M13); no entry before D2 — no release was delivered before D2.

## 8. Task 14 changes in acceptance

Sections 1–6 — evidence of run 40238123506 (head `2d2b8c4`) and are not rewritten. Task 14
changes the acceptance as follows (last full run of Task 14 code head —
[40300319702](https://github.com/andrei-shtanakov/devtools/actions/runs/40300319702), head
`a8e7e63` (review fixes from PR #633), both cells success; before it — 40292180211 on `185ccc7`
and 40286483223 on `c13df73`, also green):

- **D2 removed the seam** (`a8cb485`, run 40270314652). Section 4, 13-E describes the previous
  state: the real `doctor` process read `/`, and its report was compared with the model over
  `Layout("/")` within `SEAM_CHECKS`. Now `_doctor_reached` requires that the report from real
  `doctor --json` over `<R>` equals level 1 in process check for check
  (`id`, status, reason), `level1 == "reached"` and code exactly `EXIT_REACHED`; tamper test — real
  process report, code `EXIT_NOT_REACHED`, `level1 == "not reached"`; immutability test added
  full release tree digest under two real `doctor`/`models list` runs.
  No previous assertion is weakened.
- **D3 named the reason** (`57fb69a`). `test_preexisting_build_user_refused_before_build` for
  three decoys with `ready` record verifies log line `StepFailed: build-user: postcondition
  not met: <verify_build_user>` and same refusal in stderr; `not-in-accounts` — previous
  FOREIGN refusal.
- **Native artifact inventory of `core`** (14-B, `224c984` + `35cacdf`; run
  [40277653777](https://github.com/andrei-shtanakov/devtools/actions/runs/40277653777), head
  `35cacdf`, both cells success; first run 40274198061 on `224c984` gave same verdicts).
  Inputs — member master on 26.10 (`CORE_PINS` in `tests/df/test_acceptance_root_install.py`),
  **not manifest pins** (it doesn't exist yet). For each member from `df-build` with network: fetch
  via build route, lock verdicts (`uv_config_problems`, `expected_distributions`), `uv sync`
  in installer form with release Python 3.12.13 without Tcl/Tk, `distribution_problems`, rule
  (c) over `site-packages`. Rule (c) was verified over `site-packages` of the member in a separate venv
  on release Python, **not inside the installed release layout** (review 14-B note m3).
  This is artifact data (`boundary/<platform>.json`, key `core_inventory`), not a test verdict;
  the test fails only on infrastructure failure or empty measurement (`vacuity_problems`).

  | member | SHA | groups | lock | expected distrib. | macOS arm64: sync / (c) / native | Ubuntu x86_64: sync / (c) / native | native distributions |
  |---|---|---|---|---|---|---|---|
  | devtools | `d2f569eb` | `governance` | no problems | 20 | ok / 0 / 2 | ok / 0 / 2 | pyyaml, rpds_py |
  | discovery | `3ebed2d9` | — | no problems | 2 | ok / 0 / 1 | ok / 0 / 1 | pyyaml |
  | discovery-toolkit | `e5faa677` | — | no problems | 1 | ok / 0 / 1 | ok / 0 / 1 | pyyaml |
  | disputatio | `920b63f4` | — | no problems | 11 | ok / 0 / 2 | ok / 0 / 2 | pydantic_core, pyyaml |
  | steward | `007d0049` | — | no problems | 15 | ok / 0 / 2 | ok / 0 / 2 | pyyaml, rpds_py |
  | spec-runner | `d586fbb6` | — | no problems | 41 | ok / 0 / 5 | ok / 0 / 5 | cffi, cryptography, pydantic_core, pyyaml, rpds_py |

  `site_exists` — true for all 6 on both OSes; total native files 13 per cell;
  `distribution_problems` empty; each native file attributed to a distribution via
  `RECORD`. Native wheels — published (tags `macosx_11_0_arm64`, `manylinux_*`; not a single
  locally built `linux_x86_64` or `macosx_15_*`): pyyaml 6.0.3, rpds_py
  2026.6.3 and 0.30.0, pydantic_core 2.46.4 and 2.41.5, cffi 2.0.0, cryptography 50.0.0 (abi3) —
  one extension module each, no nested libraries (`*.libs`, `.dylibs`) or search paths;
  dependencies — system (macOS — `/usr/lib/*` in dyld cache; Linux — sonames in
  `/lib/x86_64-linux-gnu`).

  **Control:** in the same run `pillow` sample (`native_wheel`) still gives rule (c) problems —
  macOS 1, Linux 10 — meaning the check over venv is alive, and zero for `core` —
  a measurement, not a blind spot of the method.

## 9. Live `core` install

Run [40312801764](https://github.com/andrei-shtanakov/devtools/actions/runs/40312801764)
(PR #635, head `1b34478`), both cells success. Root run: 16:28 (macOS, step
11:15:07–11:31:35, junit 986 s), 12:09 (Ubuntu, step 11:11:03–11:23:12, junit 728 s); job limit — 180 min. Facts below — from run artifacts (`live/<platform>.json`,
`live/<platform>-doctor.json`, `journals/live-core.jsonl`, `boundary/<platform>.json`).

**Inputs.** Umbrella manifest `andrei-shtanakov/ai-orchestrators-workspace@080f15e6b8fa3497a369f959e5466c1391bf2700`
(ai-orchestrators-workspace#52), profile `core`, Python `3.12.13`. Single constant
`CORE_MANIFEST` (`tests/df/root_world.py`); profile resolved by `core_profile()` via own
`df.manifest.fetch_manifest` and `parse_profile` — no handwritten `CORE_PINS` anymore; network failure
or manifest refusal — test failure, not empty measurement.

**Install** (`tests/df/test_acceptance_root_live.py::test_live_core_install`). Root world
`<R>` (fresh `df-build`, copy of pinned uv via approved path, `/usr/bin/git`,
`/usr/bin/tar`), but **without profile substitution**: `manifest` step reads the real manifest, build
fetches members from GitHub on their pins. argv — README "First install" command
(`documented_argv` from `tests/df/test_cli.py`), only manifest SHA and uv path replaced (world copy);
executed as bootstrap executes it, in process over `<R>` layout (R87).
Why `<R>` and not `/`: `bootstrap.py` does not accept root and builds `Layout("/")` itself, while
a real process in `/` layout would require bypassing the world (own account, own remnant parsing,
shared `df-build` with other root tests); `<R>` world has already passed §3.8 acceptance and
differs from `/` only in root (D2: one root per process). Real process — the command:
`doctor --json` — this is the installed `<R>/opt/df/bin/darkfactory`. `/` layout via
README command as process is run by a separate CI step — see §9.1.

| | macOS arm64 | Ubuntu x86_64 |
|---|---|---|
| `init`, code / time | 0 / 71.8 s | 0 / 47.6 s |
| release | `080f15e6b8fa-macos-arm64-1` | `080f15e6b8fa-linux-x86_64-1` |
| journal | 26 lines, `manifest skip` → … → `commit-config done`, no `failed` | same |
| `release.json`: manifest, profile, member SHAs | `080f15e…`, `core`, = manifest pins | same |
| `darkfactory doctor --json` | code 0, stderr empty, `level1: reached` | same |
| level 1 checks | 11 of 11 `ok` (`install.pending`, `etc.schemas`, `release.active`, `release.digest`, `release.admin`, `release.inputs`, `release.perms`, `release.boundary`, `trusted.paths`, `cli.approved`, `build.user`) | same |

**Entrypoint smoke** — `<release>/venv/<member>/bin/<point> --help` from `df-build` from its home without
network (release Python not run as root); points set — `expected_entrypoints` of the member.

| member | entrypoints | macOS arm64 | Ubuntu x86_64 |
|---|---|---|---|
| devtools | none (`[project.scripts]` absent, `tool.uv.package = false`) | no console commands — smoke not applicable | no console commands — smoke not applicable |
| discovery | `discovery` | 0 | 0 |
| discovery-toolkit | none (`[project.scripts]` absent, `tool.uv.package = false`) | no console commands — smoke not applicable | no console commands — smoke not applicable |
| disputatio | `disp` | 0 | 0 |
| spec-runner | `spec-runner`, `spec-runner-init`, `spec-task` | 0, 0, 0 | 0, 0, 0 |
| steward | `gate-check`, `review-eval`, `steward`, `steward-compile` | 0, 0, 0, 0 | 0, 0, 0, 0 |

Declared entrypoints verified against each member's `pyproject.toml` on its pin (`[project.scripts]`,
no `gui-scripts` for anyone, no `dynamic`): devtools `335188f6` and discovery-toolkit
`e5faa677` — section absent, `tool.uv.package = false`, no `[build-system]`; discovery
`3ebed2d9` — `discovery = discovery.cli:main`; disputatio `920b63f4` — `disp =
disputatio.cli:main`; steward `007d0049` — `gate-check`, `steward`, `steward-compile`,
`review-eval` (`steward.*.cli:app`); spec-runner `c71decf7` — `spec-runner`, `spec-task`,
`spec-runner-init`. Smoke set matched the declared set for all six members on both OSes: empty
entry in `live/<platform>.json` (`"smoke": {"devtools": {}, "discovery-toolkit": {}}`) means
"nothing to run", not "passed".

**`core` inventory on manifest pins** (`boundary/<platform>.json`, `core_inventory`,
`inputs` = "pins of profile core, manifest …@080f15e…"; method — as in section 8).

| member | SHA | groups | lock | expected distrib. | macOS arm64: sync / (c) / native | Ubuntu x86_64: sync / (c) / native | native distributions |
|---|---|---|---|---|---|---|---|
| devtools | `335188f6` | `governance` | no problems | 20 | ok / 0 / 2 | ok / 0 / 2 | pyyaml, rpds_py |
| discovery | `3ebed2d9` | — | no problems | 2 | ok / 0 / 1 | ok / 0 / 1 | pyyaml |
| discovery-toolkit | `e5faa677` | — | no problems | 1 | ok / 0 / 1 | ok / 0 / 1 | pyyaml |
| disputatio | `920b63f4` | — | no problems | 11 | ok / 0 / 2 | ok / 0 / 2 | pydantic_core, pyyaml |
| steward | `007d0049` | — | no problems | 15 | ok / 0 / 2 | ok / 0 / 2 | pyyaml, rpds_py |
| spec-runner | `c71decf7` (v5.0.0) | — | no problems | 41 | ok / 0 / 5 | ok / 0 / 5 | cffi, cryptography, pydantic_core, pyyaml, rpds_py |

`site_exists` — true for all 6 on both OSes, `distribution_problems` empty, 13 native files
per cell. Against section 8, devtools pins changed (`d2f569eb` → `335188f6`) and spec-runner
(`d586fbb6` → `c71decf7`); verdicts same. Method control in same run: `pillow` sample gives
rule (c) problems — macOS 1, Linux 10.

### 9.1. `/` layout: README command as process

Run [40330172102](https://github.com/andrei-shtanakov/devtools/actions/runs/40330172102)
(PR #635, head `7b1ca8f`, Python recipe `cd / && sudo -H … uv --no-config python install
3.12.13 --no-bin …`), both cells success; in it the in-process form is also re-run and green
(`init` 59.9 s macOS, 47.5 s Ubuntu; doctor 11/11 `ok`; smoke as above) and inventory
(table verdicts above unchanged). Previous green runs of same form — 40326008224
(head `38fe574`, recipe with `--no-bin`, without `-H`/`--no-config`) and 40322926536 (head
`3854073`, without `--no-bin`), same install results. Facts — `live/<platform>-production.json`,
`live/<platform>-production-journal.jsonl` (install journal in `/`, copy via `sudo -n cat`),
`live/<platform>-production-doctor.json`, `…-doctor-after-smoke.json`, `live/opt-host.txt`.

Two live install forms, honestly:

- **in process over `<R>`** (above) — stronger world check: fresh `df-build` for test,
  observable root-world invariants, teardown with check; but `bootstrap.py` as process and
  `/` layout are not run;
- **process in `/`** (`tests/df/live_install.py`, step `live install of core (production
  layout)`) — exactly what a human does per README, on a disposable runner; after it
  `df-build` and `/opt/df` remain (no stage 1 deletion), so the step runs **after**
  the root run, and remnants before it are a script finding. No remnants in both cells
  (`leftovers` empty): after root run teardown there is no `/opt/df`, `/etc/df`,
  `/var/lib/df`, `/usr/local/libexec/darkfactory`, `/usr/local/libexec/darkfactory-bootstrap`,
  command link and `df-build` home, and no `df-build` user and group records — only this was checked.

Cell step order: root run → `configure /opt as a supported host (owner 26.10)` →
`live install of core (production layout)` → scope guard. The `/opt` step — host adaptation, not
df change (owner decision 26.10, after run 40316417187, where `init` in `/` on Ubuntu
refused `trusted-paths: /opt: group or world writable; /opt: has ACL`).

| | macOS arm64 | Ubuntu x86_64 |
|---|---|---|
| remnants before install | none | none |
| `/opt` before → after | `drwxr-xr-x root wheel`, no ACL → unchanged (step changes nothing on macOS) | `drwxrwxrwx+ root root`, ACL `default:user:runner:rwx` etc → `drwxr-xr-x`, no ACL (`chmod go-w`, `setfacl -b`) |
| developer directory | `/Library/Developer/CommandLineTools` | — |
| uv: archive, sha256 (= README and published) | `uv-aarch64-apple-darwin.tar.gz`, `71ef9de8…`, `shasum -c` OK | `uv-x86_64-unknown-linux-gnu.tar.gz`, `e12c4cda…`, `sha256sum -c` OK |
| uv copy | `/usr/local/libexec/darkfactory/bin/uv`, uid 0, `0755`, path trusted, `uv 0.11.23` | same |
| Python bootstrap | from `/`: `sudo -H /usr/local/libexec/darkfactory/bin/uv --no-config python install 3.12.13 --no-bin --install-dir /usr/local/libexec/darkfactory-bootstrap/python` → `…/cpython-3.12.13-macos-aarch64-none/bin/python3.12` (3.12.13), path trusted; no root entries in runner's `~/.config/uv`, `~/.cache/uv`, `~/.local/bin`, `~/.local/share/uv` | `/usr/bin/python3` → `python3.12` (3.12.3), path trusted |
| `sudo <python> -I -B -S <checkout>/df/bootstrap.py init …` (README argv, 3 spots filled) | code 0: "installed release 080f15e6b8fa-macos-arm64-1; command: /opt/df/bin/darkfactory" | code 0: "… 080f15e6b8fa-linux-x86_64-1; command: /opt/df/bin/darkfactory" |
| install journal (`/var/lib/df/install`) | 26 lines, `manifest skip` → … → `commit-config done` ("launched → committed"), no `failed` | same |
| `release.json` | manifest `080f15e…`, `core`, member SHAs = pins | same |
| `sudo /opt/df/bin/darkfactory doctor --json` | code 0, stderr empty, `level1: reached`, 11/11 `ok` | same |
| smoke `--help` from runner user (uid 501 / 1001, not root), working dir outside release | 8/8 code 0 | 8/8 code 0 |
| doctor after smoke | 11/11 `ok` | 11/11 `ok` |
| `/usr/local`, `/usr/local/bin` (`local_bin`) | `0755` uid 0; `0775` uid 501 — problems: "owner uid 501, not root", "group or world writable" | `0755` uid 0; `0777` uid 0 — problem: "group or world writable" |
| step time | 79 s | 60 s |

Smoke per member — same set as in table above: devtools and discovery-toolkit — "no console commands — smoke not applicable"; discovery `discovery`; disputatio `disp`; spec-runner
`spec-runner`, `spec-runner-init`, `spec-task`; steward `gate-check`, `review-eval`,
`steward`, `steward-compile` — all code 0 on both OSes.

Observations:

- `sudo uv python install` on macOS: `sudo` preserves runner's `HOME`
  (`/Users/runner`). Without `--no-bin` (run 40322926536) uv tried to place `python3.12` link
  in its `~/.local/bin` (failed: a link from an earlier workflow step was already there).
  Recipe now also covers the rest (decisions 26.10; both flags accepted by uv 0.11.23):
  `--no-config` — neither the human's user config nor the project config above the
  current dir (`cd /`) is read; `sudo -H` — cache and other root's `HOME` dirs.
  Script verifies the result: none of uv runner user dirs has any entry owned by root (`root_in_user_dirs` empty); no uv warning. Reading a planted config was not tested (it's not on the runner) — this is a flag guarantee, not a measurement.
- Form with `/usr/local/bin/darkfactory` link **not run**: on both runners
  `/usr/local/bin` does not pass the trusted path policy (`local_bin` table row), no link,
  the installer printed the full path, and the command was called as
  `sudo /opt/df/bin/darkfactory` — as README describes.
