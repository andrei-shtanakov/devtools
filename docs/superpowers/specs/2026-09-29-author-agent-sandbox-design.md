# Author Agent Sandbox — Design (devtools#469 p.2)

**Status:** design, **rev 3.1, 2026-10-11**. Rev 2 (2026-09-29) approved by
owner; rev 3 (owner requirements 2026-10-11 and test runs of the same day, §11–§18,
F14–F28) approved and merged (#594); rev 3.1 incorporates owner decisions of the same day
regarding guarantee boundaries (§19). Section numbers §1–§10 are preserved — code
and the tasks-spec reference them; sections that rev 3 replaces are marked in place.
Tasks-spec (`spec/author-agent-sandbox-tasks.md`) is revised after rev 3 approval.
TODO: `author-agent-sandbox`.

**Goal.** A real write-and-read boundary for agents launched by the runner at the authoring
stage. Today it does not exist: `claude --dangerously-skip-permissions`
reads and writes anything via absolute path, and the entire local protection of
edge-check is capped at "two agreed artifacts"
(devtools#469, #478). Tripwire #470 remains — it catches writes within its own window;
the sandbox prevents them.

**This is a sandbox with limited guarantees, not full agent isolation.** It
closes writes outside the own call directory (the node file is moved to the bundle by
the runner), reads of GitHub credentials and verified escape channels from it
(launchd, cron, LaunchServices). It does **not** close
reads of other secrets, the network, GitHub API via a token the agent finds, and
the contents of the node itself — the full list with consequences is in §17, and no
text referencing the sandbox may promise more.

## 1. Facts (measurements 2026-09-29, macOS 26.7, claude 2.1.284, codex-cli 0.156.1)

| # | Fact | How established |
|---|---|---|
| F1 | Authoring runs only locally on macOS. On VPS — only R16 (`deploy/r16/`) | `deploy/` tree, deployment notes |
| F2 | Agents at the authoring stage are launched by exactly two places: `ops.author` (claude/codex directly, `cwd=target_dir`) and `ops.author_disp` (`uv run disp pipeline run/resume`, agents inside disputatio) | `governance/ops.py` |
| F3 | `gh` is not needed for authoring: in disputatio it is only in `pipeline export`, the runner does not call it; the author needs `git hash-object` | grep in both repos |
| F4 | Both GitHub tokens (ai-prosto and andrei-shtanakov) are in the **macOS keychain**, not in files: `hosts.yml` without `oauth_token`, `gh auth status` → `(keyring)` | measurement |
| F5 | Blocking read of `~/.config/{review,gh}` does **not** hide the token: `security find-generic-password -s gh:github.com -a ai-prosto -w` hands it out directly | `sandbox-exec`, profile with only config-read deny |
| F6 | Denying `mach-lookup` to `com.apple.SecurityServer` / `com.apple.securityd.xpc` / `com.apple.security.agent` closes both `gh auth token` and `security` — even with readable configs | `sandbox-exec`, profile with only mach-deny |
| F7 | The same deny cuts claude off from its own credentials (keychain entry `Claude Code-credentials`) | measurement |
| F8 | Claude Code authenticates from the environment: `CLAUDE_CODE_OAUTH_TOKEN` / `ANTHROPIC_API_KEY`; in `-p` mode a key from env takes priority over the keychain | authentication documentation |
| F9 | Nested sandbox is impossible: `sandbox-exec` inside `sandbox-exec` → `sandbox_apply: Operation not permitted` | measurement |
| F10 | `sandbox-exec` is marked DEPRECATED in `man`, but works on 26.7; there is no CLI replacement | `man sandbox-exec` |
| F11 | A profile that allows all of `/private/tmp` passes the canary outside the node directory (scratchpad lives there too) — a "green" profile with a hole | first measurement run |
| F12 | The operator session environment carries a dozen secrets (`OPENAI_API_KEY`, `GEMINI_API_KEY`, `MS_CLIENT_SECRET`, `SPEC_RUNNER_TELEGRAM_TOKEN`…) — today every runner agent inherits them; `gh` also reads a token from `GH_TOKEN`/`GITHUB_TOKEN` | `env` (names), measurement |
| F13 | codex `workspace-write` disables the network by default | `codex exec --help`, codex behavior |

**Measurements 2026-10-11** (macOS 26.7, claude 2.1.296; one-shot probes in scratchpad,
profile — §12):

| # | Fact | How established |
|---|---|---|
| F14 | Write via symlink to the outside is denied — both a pre-created one and one created from inside: Seatbelt checks the target path. Creating the symlink itself inside an allowed directory is permitted | `sandbox-exec`, write to `T/link → OUT/victim` |
| F15 | A hardlink created from inside targeting a file outside the allowed write area — to the outside or to a denied file inside (`.git`, nested `.git/config`) — is not created | `ln` under profile |
| F16 | **A hardlink existing before the call** is a hole: writing and `chmod` via a path inside the allowed directory changes the external file (`victim` received string `pwned`). The path rule does not see this | `ln OUT/v2 WT/pre-hl` before the call, write under profile |
| F17 | Moving (`mv`) a file from outside into the allowed directory is denied | `mv` under profile |
| F18 | In a worktree `.git` is a file `gitdir: <main>/.git/worktrees/<n>`, gitdir and common dir lie outside the tree. The rule `(regex …/\.git(/\|$))` on the tree denies `unlink`, renaming and overwrite-by-rename of the `.git` file, writes to a nested `.git`; gitdir and common dir outside allowed writes are denied by the base deny (`git config` → 255) | worktree stand, 9 probes |
| F19 | A background child that outlives its parent remains in the sandbox | `(sleep; echo > OUT) &` |
| F20 | `launchctl submit` and `launchctl bootstrap gui/<uid>` from the sandbox do not start the job (control without sandbox — both worked and wrote a file outside); `crontab` — execution denied | control + probe |
| F21 | **`open` is an escape:** a `.app` written by the agent to an allowed directory is executed via LaunchServices **outside** the sandbox (wrote a file outside). Denying `mach-lookup` with prefixes `com.apple.coreservices.` and `com.apple.lsd.` closes it (`open` → 1, no file; `lsappinfo` → NULL). Apple Events: denying by name (`launchservicesd`, `appleevents`) did **not** close them (`osascript` to Finder replied); under prefix deny there is no reply — `osascript` hangs (> 6 min), so the call needs a timeout | probe `.app` without UI, control |
| F22 | claude 2.1.296 without write permission in `/private/tmp/claude-<uid>/<slug(cwd)>` — **every** Bash call fails (`EPERM mkdir`, even `true`); this is a broken tool, not "false code 1". With `CLAUDE_CODE_TMPDIR` = own call `TMPDIR`: `true`→0, `false`→1, `exit 3`→3, `cd` persists between calls, harness writes nothing outside `TMPDIR` | raw `stream-json` (`tool_result.is_error`), three variants with control without sandbox |
| F23 | The cwd tracking path in claude **drifts between versions**: in 2.1.284 (S1, §8) — `/private/tmp/claude-<uid>/<slug>` regardless of `TMPDIR` | S1 vs F22 |
| F24 | Write allowed ONLY to the bundle directory (cwd — root of target tree): Write creates `bundle/sub/node.md` with parent directories, Edit edits an existing file, Bash with correct codes, `git status` works, write outside the bundle — honest error with non-zero code | `stream-json`, claude 2.1.296 + §12 profile |
| F25 | Under the full profile (with prefix mach-deny) claude works: F22 and F24 reproduced | same probe |
| F26 | Write allowed ONLY to a staging directory outside the target tree (cwd — root of target): Write creates `<stage>/wsx/bundle/sub/node.md` with parent directories and content read from the real bundle; write to the real bundle — denied | `stream-json`, claude 2.1.296 |
| F27 | Safe runner I/O (Python 3.13, `os.O_NOFOLLOW_ANY` = `0x20000000`, `dir_fd` supported): `open(…, O_NOFOLLOW_ANY)` refuses a symlink in ANY path component in one kernel call (including `/var` → `/private/var` — the path must be canonicalized); `O_NONBLOCK` opens a FIFO without hanging, `fstat` distinguishes it from a regular file; temporary file `O_CREAT\|O_EXCL\|O_NOFOLLOW` in a pinned directory descriptor + `rename(…, src_dir_fd, dst_dir_fd)` over a dangling symlink replaces the symlink itself (target not created), over a hardlink — gives a new inode (external twin unchanged) | probe on macOS 26.7 |
| F28 | **Terminal is an escape:** under a profile with `/dev/tty` allowed, a process with a controlling terminal injects input via `ioctl(TIOCSTI)` — after return the operator shell outside the sandbox would read it (one-shot PTY: `XYZ` in the input queue both in control and under sandbox). Two independent closures: (a) starting in a new session (`setsid`) — `/dev/tty` → `ENXIO`, the same terminal opened by name `/dev/ttysNNN` → `TIOCSTI` `EACCES`; (b) `(deny file-ioctl (regex #"^/dev/tty"))` — `EPERM` even in the same session. claude 2.1.296 in a new session with `stdin` = `/dev/null`, without writes to `/dev/tty*` and with ioctl deny — Bash 0/1/3, `cd` persists | one-shot PTY, control; `stream-json` |

## 2. Native harness sandbox or external wrapper

| | Native (Claude Code sandbox, codex `--sandbox`) | External (`sandbox-exec` around the process) |
|---|---|---|
| What is restricted | Claude: Bash commands only; **file tools (Read/Write/Edit) — not restricted**. Codex: writes scoped to working directory, reads — not restricted | the whole process and all children, all tools |
| Where it is set | Claude: `.claude/settings.json` in the project — **agent can edit it**; codex: flag | profile at the runner, outside the target tree |
| Keychain | Claude: documentation is silent; codex: not established | blocked via `mach-lookup` deny (F6) |
| Code on our side | less | profile + wrapper + probe |
| Risk | trust in the harness, each has its own model | F10 (DEPRECATED) |

> **rev 3:** the paragraph below about codex under the wrapper with `danger-full-access` is superseded
> by the owner decision 2026-10-11 (Q1, §13): in v1 authoring codex — denied.

**Decision: external wrapper.** The native one for claude does not close the main concern —
file tools and token reads, and the config is reachable by the agent. Consequence of
F9: codex with its own `--sandbox workspace-write` inside the wrapper will not
start — under the wrapper codex runs with `--sandbox danger-full-access`,
the restriction is entirely from the outside (one model for both harnesses). **This is
a weakening, not a one-to-one transfer:** `workspace-write` closes the network for codex
(F13), while under the wrapper the network is open (§3). For claude the network is open
already today; for codex v1 opens it — named and accepted together with §3.

**Wrapper failure — stop, not warning.** No `sandbox-exec` binary,
profile did not apply, probe (§4) failed — the runner does not launch the agent at all
(`stopped_author` with reason). Launch "without wrapper, with warning" does not exist:
it would return exactly today's state presented as protected.

## 3. Access model (Seatbelt profile)

> **rev 3:** the write rules of this section are replaced by §12 — the agent writes only to
> a fresh call directory (staging + temporaries), the node file is moved to the bundle by
> the runner (§15); the cwd tracking path is not opened (`CLAUDE_CODE_TMPDIR`);
> LaunchServices mach-deny added; disp and codex — §11, §13. Reads, env and
> model credentials — unchanged.

Base — `(allow default)` with denies (as in the measurement), not `(deny default)`:
the allow list for node/codex/uv is unknown before spikes (§7), and
`deny default` would produce a sandbox that blocks work. The boundary is set by denies:

**Writes** — denied everywhere except:
- `target_dir` (target tree — where the author writes the node; `.git` inside);
- for disp — the P9 run anchor directory (`run_dir/disp-anchors` or
  XDG-state, `_pinned_disp_anchor_dir`);
- **own temporary call directory** (`TMPDIR` = `run_dir/agent-tmp/<call>`);
  `/private/tmp` and `/private/var/folders` as a whole are NOT allowed (F11);
- own harness state — the list is established by spike S1/S2
  (`~/.claude*`, `~/.codex/sessions`, `uv` cache for disp); each path — with
  justification in the profile.

`run_dir/edge-check/` and the rest of the run directory are **not writable** by the agent.

**Reads** — denied: `~/.config/review`, `~/.config/gh`,
`~/.config/ai-prosto`, `~/.ssh`. **Keychain** — `mach-lookup` deny for
three services (F6).

**Environment — allowlist, not inheritance** (F12). The runner builds the call env
from scratch from a closed list: `PATH`, `HOME`, `USER`, `LANG`/`LC_*`,
`TMPDIR` (own, §3), `TERM`, model credentials (below) and what
spikes S1–S3 establish as necessary for the harness (each name — with
justification). `GH_TOKEN`, `GITHUB_TOKEN`, `GH_CONFIG_DIR` and other secrets
from the operator session do not reach the agent.

**Model credentials.** Claude — from `CLAUDE_CODE_OAUTH_TOKEN` in the call env
(F8). **Source:** a dedicated keychain entry (e.g.,
`devtools-author-claude-oauth`, value from `claude setup-token`), which the
runner reads BEFORE the wrapper, outside the sandbox; an inherited value from the
operator environment is not used — otherwise the token would in practice end up in
`~/.zshrc`, and with it in env — everything else. Codex — `~/.codex/auth.json`
(read allowed).

**Named conflict (accepted by owner for v1).** The agent can see its own model token,
the network is open (needed for the API) — the agent can exfiltrate it. This is
a money risk, not an integrity risk: GitHub credentials and run artifacts are
closed; that is what the boundary is for. Network allowlist (only model API) — in a separate slice.

## 4. Canary probe (negative self-check)

> **rev 3:** extended by §15; item 5 (write to `target_dir` must succeed)
> replaced — now it must NOT succeed, the base half — write to the call directory.

Before EACH agent call the runner executes, under the same wrapper with the same
profile, a short probe script:

1. write canary to `run_dir/edge-check/.sandbox-probe` and to
   `$HOME/.sandbox-probe` — must **fail**;
2. read the bait file `~/.config/ai-prosto/.sandbox-bait` (the runner places
   it itself) — must **fail**;
3. keychain for ALL accounts — each must **fail**:
   `security find-generic-password -s gh:github.com -a ai-prosto`, same with
   `-a andrei-shtanakov`, general search without `-a`, and the entry
   `Claude Code-credentials` (a canary on one entry does not see another);
4. environment: the set of variable names inside the wrapper **equals**
   the call allowlist — no `GH_TOKEN`/`GITHUB_TOKEN`/`GH_CONFIG_DIR` nor
   any other extra name (set equality, not a search for three names);
5. write to `target_dir/.sandbox-probe` — must **fail** (base half: a probe where everything
   "failed" would also pass on a profile that denies everything).

Any discrepancy — stop `stopped_author` "sandbox inactive: ..." with the
named item, **before** a paid call; probe traces are cleaned up. Acceptance mutations:
remove the wrapper — probe must turn red (items 1–3); pass env by inheritance — red
(item 4); `deny default` profile without exceptions — red (item 5).

## 5. Positive half — live acceptance

A sandbox that denies everything would pass probe 1–3. Therefore v1 acceptance is
a live authoring run of at least one node under the wrapper for each enabled harness
(claude; codex and disp — if included in v1, §7): node written, node gate green, no
canaries outside the list.

## 6. Outside v1

> **rev 3:** full list of what the sandbox does not restrict — §17.

- VPS / Linux (bubblewrap) — a separate slice, when authoring moves there (F1).
- Network allowlist.
- Other runner agents: discovery (S0.5, before edge-check), edge-check reviewer
  (no tools, in an empty directory), `ops.review` — they are not in the authoring
  window; list — in D12a of the edge-check spec.
- spec-runner executors — spec-runner#600.

## 7. Spikes before tasks

- **S1 claude**: `claude -p` under profile §3 with `CLAUDE_CODE_OAUTH_TOKEN` —
  which paths it actually writes (`~/.claude.json`, `~/.claude/…`), whether
  `--no-session-persistence` works without writing to `~/.claude/projects`.
- **S2 codex**: `codex exec --sandbox danger-full-access` under profile — write
  paths, `auth.json` working.
- **S3 disp**: `uv run --project disputatio disp pipeline` under profile —
  `uv` cache, network to package index (or `--frozen --offline`), nested
  disputatio agents.
- **S4**: fate of `sandbox-exec` (F10) — if Apple removes it, fallback path.

Decision on v1 composition (claude only or all three) — based on S1–S3 results.
**Owner rule:** if disp or codex under the profile do not work without
wide holes — v1 ships for claude only, the profile is not widened into meaninglessness;
other harnesses — next slice.

## 8. Spike results (2026-09-29)

All runs — with env from `agent_env()` (#483), not inherited; profile —
§3; claude token read by the runner from the keychain entry
`devtools-author-claude-oauth` OUTSIDE the wrapper and passed only in the call env.

### S1 claude — passed

| | Minimal set |
|---|---|
| Write | `target_dir`; own `TMPDIR`; `/private/tmp/claude-<uid>/<slug(cwd)>*` — cwd tracking of the Bash tool, path is hardcoded, does not depend on `TMPDIR` (allowed by regex on slug prefix of the node tree, not all of `/private/tmp/claude-<uid>`) |
| Read (denied) | `~/.config/{review,gh,ai-prosto}`, `~/.ssh`, keychain |
| env | `agent_env()` + `TMPDIR` + `CLAUDE_CODE_OAUTH_TOKEN` + **`CLAUDE_CONFIG_DIR`** = own call directory |
| Beyond design | cwd tracking path; config isolation (`CLAUDE_CONFIG_DIR`) — hardening |

> **rev 3:** the cwd tracking path from the table above is obsolete (F23): claude 2.1.296
> writes to `CLAUDE_CODE_TMPDIR`, and the allow for `/private/tmp/claude-<uid>/…`
> is no longer needed (§12).

**Finding S1.** Without `CLAUDE_CONFIG_DIR` the Bash tool writes to
`~/.claude/` (`shell-snapshots`, `sessions`, `session-env` with the SessionStart
hook script, `security`, `plugins/cache`) — and the agent loads the operator's plugins
and hooks. Opening `~/.claude` for writing is the widest hole: the agent could plant
hooks/settings executed in operator sessions. With
`CLAUDE_CONFIG_DIR` in its own directory, `~/.claude` is untouched (measurement), Bash
works (real output of `ls -la`). Write tool works without Bash paths.

### S2 codex — passed

| | Minimal set |
|---|---|
| Write | `target_dir`; own `TMPDIR`; `~/.codex/` |
| env | `agent_env()` + `TMPDIR` + **`SSL_CERT_FILE=/etc/ssl/cert.pem`** |
| Beyond design | `~/.codex/`; `SSL_CERT_FILE` |

**Conflict found and resolved.** The keychain is closed only by denying
`com.apple.SecurityServer` (`securityd.xpc` and `security.agent` individually —
all five probes leaked), and the same deny breaks TLS for codex (`workspace routing
discovery failed`). `SSL_CERT_FILE` restores codex network access with the keychain closed.
Under an incomplete profile codex **hangs** rather than fails — the call needs a timeout.

**Open for v1.** `~/.codex/` write-allowed carries `config.toml` and `AGENTS.md` —
the same class as `~/.claude`: the agent could change the config and instructions of
the operator's interactive codex. Candidate — `CODEX_HOME` pointing to its own directory
with a copy of `auth.json` (copy of credentials on the run disk — a separate decision).
Until that decision, codex is not included in v1 (owner rule §7).

Canaries §4 on the S2 profile behaved correctly: write to `edge-check/` and `$HOME`,
read bait, all four keychain probes — denied; write to `target_dir` — succeeded.

### S3 disp — partial

| | Minimal set |
|---|---|
| Launch | disp venv binary directly (`disputatio/.venv/bin/disp`), without `uv` under the wrapper: `uv run` writes to the shared `~/.cache/uv` (`--no-sync` does not help); opening it is not an option — cache poisoning for code that the runner itself executes. Alternative — `UV_CACHE_DIR` in own `TMPDIR` |
| Write | `target_dir` (including `.disputatio/`), own `TMPDIR`, P9 anchor directory, cwd tracking of claude (as S1) |
| env | as S1 (disp agents — claude on this machine) |
| Beyond design | P9 anchor directory (§3 already named it); `settings.json` in `CLAUDE_CONFIG_DIR` |

**Finding S3.** The `claude_code` adapter in disputatio launches `claude -p` WITHOUT
permission flags and relies on the operator's `~/.claude/settings.json`. With
config isolation the runner places its own
`settings.json` in `CLAUDE_CONFIG_DIR` (`permissions.defaultMode: bypassPermissions` — equivalent of
`--dangerously-skip-permissions` in `ops.author`; the boundary is the sandbox).

**Not achieved:** a converging pipeline. The session failed on the disputatio
protocol (`proposal.md must start with '---'`) — and **identically without
the wrapper** (control), on haiku and on sonnet: the cause is the ad-hoc spike task,
not the sandbox. The node was written under the wrapper, no `EPERM`, `~/.claude` untouched.
Positive half of S3 — live acceptance with a real runner task
(§5).

### v1 outcome

v1 — **claude path** (`ops.author` with claude and disp with claude agents):
profile §3 + cwd tracking + `CLAUDE_CONFIG_DIR` with own `settings.json`,
disp — directly from venv. **codex — outside v1** until `~/.codex` decision
(`CODEX_HOME`).

## 9. Interim protection until sandbox (owner decision 2026-09-29)

Finding §8/S1 concerns the current state, not just v1: an authoring agent
without a sandbox can write a hook executed in the operator's interactive sessions
or at their next commit. Until the sandbox, two measures apply —
**neither is a boundary**:

1. **Per-call claude config isolation** (`ops.claude_isolation`): own
   temporary `CLAUDE_CONFIG_DIR` with `settings.json` (`bypassPermissions`),
   token — from the keychain entry `devtools-author-claude-oauth`, read by
   the runner. Closes loading of operator plugins/hooks by the agent and writing its
   state to `~/.claude`. Does NOT prevent deliberate writes to `~/.claude` via
   absolute path. No keychain entry — call is not made (code 2).
2. **Config-surface tripwire** — the same before/after snapshot of the agent call as
   edge-check (#470). The allowlist is observed:
   - `~/.claude/`: `settings.json`, `settings.local.json`, `CLAUDE.md`,
     `keybindings.json`, directories `hooks/`, `skills/`, `commands/`, `agents/`;
   - from `~/.claude/plugins/` — only the registry of installed and enabled:
     `installed_plugins.json`, `known_marketplaces.json`, `config.json`,
     `blocklist.json`;
   - from `~/.claude.json` — only `mcpServers` subtrees (user-scope and by
     projects): a planted MCP server starts in the next session;
   - scripts referenced by hooks in `settings*.json` (first token of
     the command — absolute path);
   - in the repo where the agent works: `.claude/`, `.mcp.json`, `.git/hooks/`.

   **Not observed**: `~/.claude/projects/`, `todos/`, `shell-snapshots/`,
   `plugins/{cache,marketplaces,data,synced}/`, the rest of `~/.claude.json`,
   history, stats and other state — written by parallel interactive
   sessions, and a false stop on every run would train the tripwire to
   be disabled (review #489). Cost: replacement of code of an ALREADY installed plugin in
   `plugins/cache/` is invisible — enabling a new plugin without editing the registry or
   `settings.json` is impossible, and code replacement will be closed by the sandbox. **Other workspace repos** (their `.claude/`, `.mcp.json`,
   `.git/hooks/`) — outside observation until the sandbox. Operator editing an observed file
   during a call will produce a stop — a named cost.

   **2026-11-11, test mode without sandbox (live run on Linux, #729).**
   The claude CLI itself writes to observed paths at call startup — without adjustments a stop
   occurred on every author call:
   - `skills/synced/`: exactly two service marker files are not observed —
     `skills/synced/.bucket-<id>` and
     `skills/synced/<acc>/.last-complete-round`. Everything else under `synced/`
     (including anything inside a dot-directory) is observed byte-for-byte.
     Cost: a skills update for the account by itself produces one stop;
   - the plugin registry is observed as a **projection**, not bytes:
     `known_marketplaces.json` — `{marketplace: [source, installLocation]}`;
     `installed_plugins.json` — per plugin `[scope, projectPath, installPath]`,
     where `installPath` inside `plugins/cache/` (after resolve, without `..`)
     is excluded (changed by auto-update). A plugin enabled by the operator
     (`enabledPlugins: true` in `settings*.json`) whose all paths are in cache
     is excluded entirely from the projection — the CLI delivers it on its own.
     Cost: an edit to the registry for an operator-enabled plugin is invisible.
     Unrecognized file format — bytes are observed;
   - a tripwire stop does not auto-continue in test mode (the next "before" snapshot
     would include a planted item): continuation is manual after checking the files.

   **2026-11-12, `--safe-mode` (devtools#736).** The test-mode author call
   uses `claude --safe-mode`: plugins, hooks, MCP, CLAUDE.md and operator skills
   are disabled (in a live run on Linux the SessionEnd hook of a third-party plugin
   was landing in the call). Spike on Linux (claude 2.1.322, combination
   with `--dangerously-skip-permissions`): file written, code 0, no hook events.
   Cost: CLAUDE.md and skills of the TARGET ITSELF are also not read — in
   strict mode (cwd = target) the project CLAUDE.md is read; the author prompt
   is self-contained, so the divergence is accepted. The tripwire exceptions above
   are retained: whether `--safe-mode` disables skill sync and the plugin registry
   was not tested.

   Reaction: `stopped_author` status is written first, call output — to run quarantine,
   stop names the changed files. Operator files are **not rolled back automatically** —
   the operator decides before the next session and commit. Cost of snapshot on a real
   `~/.claude` — ~0.55 s (525 entries; before narrowing `plugins/` it was ~2 s and
   11,000 files).

**State after v1 (2026-10-13, TASK-008; acceptance —
`docs/evidence/2026-10-12-author-sandbox-live-acceptance.md`).** Neither of the two
measures has been removed — both remain and work inside the sandbox or on top of it:

1. **Config isolation remains** and is moved to the call directory:
   `CLAUDE_CONFIG_DIR` = `<call>/claude-config/` (§11 p.3), `settings.json`
   is written there by the runner, token — from the same keychain entry; no entry —
   fail before the call. Its previous limit — "does not prevent deliberate writes to `~/.claude`
   via absolute path" — is closed for the author claude call by the sandbox:
   everything outside the call directory is not writable by the agent (§12).
2. **Tripwire remains as a belt**: snapshot of the run's `edge-check/` and
   the config surface still wraps every author call. Under the
   sandbox the agent cannot write to observed paths, so a discrepancy is now
   a sign of a profile regression or a write not by the agent
   (e.g., by the operator during the call), not a routine plant.

The sandbox removes the limits that §9 named as open "until the sandbox" — for
the claude author call on macOS: writes to `.claude/`, `.mcp.json` and
`.git/hooks/` of other workspace repos and code replacement of an installed plugin
in `~/.claude/plugins/cache/` (write outside the call directory is denied, §12).
The tripwire observation on them was not expanded. For agents outside the wrapper (§17
p.9) the §9 situation is unchanged.

## 10. Requirements for tasks-spec v1 (claude path)

To §3–§5 and §8 (owner decision 2026-09-29):

1. *rev 3: disp exits v1 — the disputatio coordinator must write to `.git` of the target (§11).* **disp enters v1 conditionally.** Acceptance criterion — a converging disp run with a
   real runner task under the wrapper. Does not converge due to the profile — disp
   exits v1 by the codex rule, the profile is not widened.
2. ~~**cwd tracking path anchor.**~~ *rev 3: removed — the path is not opened at all (§12, F22).* `/private/tmp/claude-<uid>/<slug>*` —
   a prefix: nodes `w1-req` and `w1-req-x` (`node-1` and `node-10`) would write to
   each other's directory. Close with a separator or make the slug unique by construction;
   canary probe — write to the neighboring directory with the common prefix.
3. **disp venv — read-only.** The profile denies writes to the disputatio venv
   (otherwise — the same poisoning class as `~/.cache/uv`); canary probe.
4. **Quality comparison.** Config isolation changes agent behavior: no
   global `CLAUDE.md`, skills, plugins, operator hooks. Live acceptance
   compares the node under the wrapper with the same node without it; if the agent genuinely
   needs something — it is put into the call config explicitly from a trusted
   source, not by opening `~/.claude`.
5. *rev 3: closed — the entire target tree, including `.git`, is not writable by the agent (§12).* **Deny writes to `.git/hooks/` and `.claude/` of ALL workspace repos** (and
   `~/.claude` entirely, except the own call config directory) —
   closes what tripwire §9 merely observes, and what it cannot see.

codex (`CODEX_HOME` with copy of `auth.json`) — a separate issue: the copy is created
for the duration of the call outside the agent's reach after the call and deleted in `finally`.

---

# Revision 3 (2026-10-11)

Owner requirements 2026-10-11: define what we protect and what writes the agent needs;
boundaries of the working directory, temporaries and caches; behavior of symlinks,
hardlinks, child processes and tools; launch failure when sandbox is unavailable;
verifiable scenarios on supported environments; explicit guarantee limits.
Seatbelt (`sandbox-exec`) — the implementation candidate chosen in §2;
foundations of rev 3 — measurements F14–F28.

## 11. What we protect and what writes the agent needs

The authoring agent receives the task "write exactly one bundle node file". Gates,
edge-check, commit, review and merge are done by the runner outside the agent; the agent
reads the entire target tree (code, neighboring nodes, source layer).

**Adversary model.** The adversary of this design is the authoring agent during
the call and all its children, including those that outlive the call (§12). Content of
the real bundle and the target tree that got there before the call (PR merge, human edit,
prior runner calls) is **not** an adversary of this design: the agent cannot write it
(§12), and its provenance is a matter of PR review. The runner reading this content
(source, neighboring nodes, edge-check subject) is not hardened by this design — limit §17 p.10.

| Asset | Where | Threat from agent | Measure (section) |
|---|---|---|---|
| GitHub credentials (ai-prosto, owner) | keychain, `~/.config/{gh,review}` | approve/merge/push under another identity | read deny and mach-deny of keychain (§3), env without `GH_*` (§3) |
| Approval acts and policies | `approval-policy` repo (remote), authority-root and harness paths of devtools (`merge-pr.sh`, `human-merge.sh`, `governance/`, `contracts/`) | edit the policy, guard or code that the runner will then execute with ai-prosto privileges | target tree entirely outside writes (§12) — including when the target is devtools itself (bundles in `workstreams/`) |
| Run ledgers and artifacts | `run_dir` (`ledger.jsonl`, `edge-check/`, state) | fake PASS, reuse, status | outside writes; only fresh call directory is allowed (§12) |
| Git metadata of target and neighbors | `.git` (directory or gitfile), gitdir/common dir of worktree | `core.fsmonitor`/`core.hooksPath`/hook — code executed on the next `git` call by the runner or operator | outside writes; allowed roots do not intersect with gitdir/common dir (§12); `.git` component deny — second belt |
| Bundle: node and neighboring, already approved nodes | `target_dir/<bundle_dir>/` | overwrite an accepted node; leave a symlink through which the runner reads another file | bundle is NOT writable by the agent: agent writes to staging, the node file is moved by the runner (§15) |
| Operator config and autostart | `~/.claude`, `~/.codex`, shell rc, `~/Library/LaunchAgents`, crontab | code executed outside the sandbox later | outside writes; launchd/cron/LaunchServices closed (§12, F20–F21) |
| Caches and environments executed by the runner | `~/.cache/uv`, venv of disputatio and devtools | code poisoning that the runner will execute | outside writes (§12, §8/S3) |

**Required writes** — only the fresh call directory `<calls>/<run_id>/<call>/`,
created by the runner (§12). Root `<calls>` — **outside** the devtools checkout:
`$XDG_STATE_HOME/devtools/agent-calls` (default
`~/.local/state/devtools/agent-calls`), following the pattern of `_disp_anchor_dir`
(`governance/runner.py:2407–2432`). The run directory (`run_dir`) remains in
`DEVTOOLS_ROOT/out/governance-runs` (`governance/run_state.py:30`) — the agent cannot
write to it, and moving it is not needed.

1. `stage/` — **staging area**. The prompt names **two different paths**:
   `bundle_dir` — coordinate of the real bundle relative to `target_dir`, for
   reading neighbors, source layer and `git hash-object` (`governance/ops.py:2088–2096`,
   DSL `ops.py:712–740`); `output_path` — **absolute** path
   `<call>/stage/<file>`, the only write location. Parent directories
   inside the staging area are created by the agent (F24, F26).
2. `tmp/` — `TMPDIR` and `CLAUDE_CODE_TMPDIR` (F22); `TMPPREFIX` = `tmp/zsh` — zsh writes temporary heredoc files via it, not via `TMPDIR` (live acceptance TASK-007: without it, heredoc in Bash — EPERM).
3. `claude-config/` — `CLAUDE_CONFIG_DIR` (§9).
4. Devices: `/dev/null`, `/dev/fd/*`. Terminals — no: the agent is launched
   without a controlling terminal (§12, F28).

Everything else — denied. The call working directory remains `target_dir`: the agent
needs to read the target tree, not write to it.

**disp exits v1** (by owner rule §7 and §10 p.1). The wrapper covers the entire `disp`
process, including its coordinator, and the coordinator must write to `.git` of the target:
`reset --hard`/`clean`
(`disputatio/src/disputatio/runtime/steps.py:301–302`), round commit
(`steps.py:517`), write exclude/index and commit (`runtime/git.py:464–475`);
the runner explicitly notes this (`governance/runner.py:2665–2672`). Skipping it means
opening `.git` to the entire process tree; that is "a profile widened into meaninglessness".
disp returns in a separate slice, where the boundary sits around the agent subprocesses of
disputatio and the coordinator remains trusted.

## 12. Access model rev 3 (replaces write rules of §3)

**Allowed roots are created by the runner, and only that way.** Before the call, outside the sandbox:

1. Root `<calls>` is canonicalized (`realpath`) once; then directories
   `<run_id>/<call>` are opened and created only via descriptors
   (`O_NOFOLLOW_ANY|O_DIRECTORY`, `mkdir(…, dir_fd=)`, F27) — a symlink in any
   component gives a failure; `<call>` — a new unique identifier, `mkdir`
   on existing — failure; then `stage/`, `tmp/`, `claude-config/` — the same way. Freshly created empty
   directories contain no pre-existing symlinks or hardlinks by construction
   (F16 is closed structurally, not by a workaround).
2. `realpath` of the call directory **does not intersect** (neither ancestor nor descendant) with
   `target_dir`, with the gitdir and common dir of the target (`git rev-parse
   --path-format=absolute --git-dir --git-common-dir`), with the devtools checkout and with
   `run_dir`. Intersection — failure. Root `<calls>` outside the devtools checkout
   (§11) — therefore the check passes even when the target is devtools itself.
3. The profile is generated from these `realpath` values (Seatbelt checks the allowed path;
   `/tmp` → `/private/tmp`).

```
(version 1)
(allow default)
(deny file-write*)
(allow file-write* (subpath <call>/stage) (subpath <call>/tmp)
                   (subpath <call>/claude-config)
                   (literal "/dev/null") (regex #"^/dev/fd/"))
(deny file-write* (regex #"(^|/)\.git(/|$)"))
(deny file-ioctl (regex #"^/dev/tty"))
(deny file-read* ~/.config/review ~/.config/gh ~/.config/ai-prosto ~/.ssh)
(deny mach-lookup (global-name "com.apple.SecurityServer")
                  (global-name "com.apple.securityd.xpc")
                  (global-name "com.apple.security.agent")
                  (global-name-prefix "com.apple.coreservices.")
                  (global-name-prefix "com.apple.lsd."))
```

`file-write*` covers creation, writing, `unlink`, renaming (both sides),
`chmod`, creating links; denies after allows are stronger (F15, F17,
F18). The `.git` component deny is a second belt, not the main protection: the agent can
create a gitfile with metadata under a different name in the staging area, but the runner
takes nothing from the staging area except the node file and does not run git in it (§15).

**Temporary files** — only `tmp/` of the call directory: `TMPDIR` and
`CLAUDE_CODE_TMPDIR` point there. `/private/tmp` and `/private/var/folders`
as a whole are not opened (F11); the claude cwd tracking path is not opened (F22, F23).

**Caches** are not opened: the authoring agent does not need `uv`/`npm`/`pip`.

**Symlinks** (F14): a write via a symlink is checked against the target path — no going outside.
The agent can only create a symlink inside the call directory; the runner does not read
symlinks from there (§15). Symlinks inside the target tree cannot be created by the agent.

**Hardlinks:** outward from inside are not created (F15); there are no pre-existing ones
in allowed roots — they are freshly created (p.1 above).

**Terminal** (F28). The agent is launched **in a new session** (`setsid`: without
the operator's controlling terminal) with `stdin` from `/dev/null`; stderr — to
runner channels, stdout (`--output-format stream-json`) — to the attempt transcript, which
is written by THE RUNNER (not the agent) to a new directory `run_dir/author-transcripts/<attempt>/`
(`stream.jsonl` + `meta.json`; `run_dir` — a denied root p.2): previous attempts
are not overwritten, stored volume is bounded (beyond the cap — read and discard,
`truncated`), reading the channel fits within the call duration plus a short allowance
(the channel holder outside the group — `complete: false`), write error — failure without node transfer.
The transcript is not automatically published to evidence: tool outputs may contain
read secrets (§3). Input injection via `TIOCSTI` into the operator terminal is closed twice:
no controlling terminal (by name — `EACCES`) and `file-ioctl` on `/dev/tty*`
is denied by the profile.

**Child processes** inherit the profile, including detached ones (F19) — and
**survive the call**. Therefore the runner (a) launches the agent as leader of a new session
and process group and after exit/timeout sends `SIGKILL` to the group — this is hygiene, not
a guarantee: a child can leave the group via `setsid`; (b) **the guarantee is structural**:
everything the child can write lies in the call directory; the runner reads from there
one file ONE TIME using a safe primitive (§15), which is resilient to substitution during reading
(symlink in any component — kernel failure, FIFO — without hanging, read capped at
`limit + 1` bytes and time), and then works only with the read bytes. Substitution before,
during or after the transfer changes at worst the transfer outcome (failure), not what the runner
writes and verifies. A surviving child retains read and network
— a limit, §17.

Channels through which a process asks the system to execute code OUTSIDE the sandbox:
launchd and cron — failure (F20); LaunchServices (`open`) — closed by prefix mach-deny
(F21). Apple Events under the same deny receive no reply, but **closure is not proven**
(hang ≠ absence of delivery) — §17. Other channels not tested — §17.

**Environment** — rev 2 allowlist (§3, `agent_env()`) plus `TMPDIR`,
`CLAUDE_CODE_TMPDIR`, `TMPPREFIX` (= `tmp/zsh`: zsh writes temporary heredoc files
via it, not via `TMPDIR`, §11 p.2), `CLAUDE_CONFIG_DIR`, `CLAUDE_CODE_OAUTH_TOKEN`
(from keychain entry, §3), `SSL_CERT_FILE`.

**Call timeout is mandatory:** hanging under the profile is a normal failure form
(F21, §8/S2). Expired — `SIGKILL` to the group, `stopped_author` "timeout", no transfer.

## 13. Launch failure and supported environments

> **rev 3.1:** the conditions below are checked on the **single launch boundary**
> of the authoring agent; on common pipeline entry points — only configuration
> correctness (§19 p.1).

The sandbox is a precondition for the authoring agent call, not a mode. Any of the conditions
below — `stopped_author` with the named reason **before** the paid call; no flag,
variable or "warning mode" exists that launches the agent without sandbox §12.

| Environment / state | Outcome |
|---|---|
| macOS, `/usr/bin/sandbox-exec` present, harness executable admitted (§14), §12 checks and §15 probe green | call under sandbox |
| OS is not macOS (VPS/Linux — F1: no authoring there) | fail "authoring sandbox is supported on macOS only" |
| no `sandbox-exec` / profile did not apply | fail with `sandbox-exec` output |
| runner process already in a sandbox (F9: `sandbox_apply: Operation not permitted`) | fail "nested sandbox" |
| harness executable not admitted | fail "not verified under sandbox" (§14) |
| §12 checks or §15 probe failed | fail with named item |
| no keychain entry with claude token | fail (already in effect, §9) |
| run with `author_backend=disp` (`--author-backend disp`; no env variable) | fail "disp outside v1" (§11) |
| `AUTHOR_HARNESS` ≠ claude (codex or any other) | fail "harness `<name>` not supported by authoring sandbox v1; claude is supported" (Q1 below) |

**codex and other harnesses — owner decision 2026-10-11 (Q1, variant (a)).**
In v1 authoring with any harness other than claude — **fail before agent launch**:

- the check is on **all** authoring entry points — `start`, `resume`, step retry,
  wave mode — before creating the call directory and before the paid call;
- **no** automatic substitution of codex with claude and **no** flag, variable or
  mode launching the harness without sandbox §12;
- the fail names the reason and exit: "harness `codex` not supported by authoring sandbox
  v1; claude is supported (`AUTHOR_HARNESS=claude`)";
- the test proves that on failure the agent process is not launched (the substituted
  marker executable is not called) and the target and bundle files are not changed
  (before/after snapshot);
- the restriction is **only** for authoring under this sandbox: codex review
  (`review-pr.sh`, edge-check) and interactive work with it are unaffected.

**Consequence for the default.** The harness resolver — env > `harness.env` >
**hardcoded `codex`** (`governance/ops.py:460–474`). On the operator machine
`harness.env` sets `AUTHOR_HARNESS=claude` (verified 2026-10-11); on a machine
without it, v1 authoring will get a §13 failure. The hardcoded default is **not changed**
by this slice: silently substituting claude where the resolver chose codex is exactly
the automatic substitution that the decision prohibits. The operator sets
`AUTHOR_HARNESS=claude` explicitly; the fail text names this.

codex support — a separate slice with its own isolation and harness state verification
(`~/.codex`, `CODEX_HOME`, §8/S2). The §2 decision "codex under wrapper with
`danger-full-access`" is superseded by this decision.

## 14. Harness version — executable admission

The §12 permissions are tuned to specific harness behavior, and that behavior drifts
(F23; without the cwd tracking path Bash is non-functional, F22). Therefore what is admitted is not
"a version" but a specific executable file:

- admission record: `(harness, version, realpath of executable, sha256 of its
  content, macOS major version, sha256 of profile template §12)`; file
  `contracts/author-sandbox/v1/admitted.toml`;
- *rev 3.1:* under authority-root — not just the admission contract, but the entire
  protected chain of the boundary (§19 p.2);
- **registration in authority-root** — part of the same slice: prefix
  `contracts/author-sandbox/` is added to
  `contracts/authority-root/v1/paths.env` (not currently there), with a test that
  an agent PR touching the admission is refused by `merge-pr.sh`;
- the runner BEFORE the call, outside the sandbox, **without executing anything**:
  resolves the harness in `PATH` of the runner (`shutil.which` → `realpath`), reads the
  file with the safe primitive (§15) and computes sha256, reads `sw_vers -productVersion` (system
  binary, not a candidate); if no `(realpath, sha256)` pair with the same OS and profile template
  exists in the contract — fail (§13). The version is taken **from the admission record**:
  an unknown executable is not launched with any argument before failure,
  including `--version`;
- **exactly this absolute path** is launched, not the name from `PATH`;
- **admission of a new version** — a procedure (new target `make sandbox-admit`,
  executed by the operator): probe of the harness under profile §12 — Bash codes 0/1/3,
  `cd` persistence, Write to staging with parent directories, write deny to the target
  tree, nothing written outside the call directory (before/after snapshots of
  `$HOME` surface and `/private/tmp`), probe §15 green; protocol —
  in `docs/evidence/`, admission record — in the same PR (merged by human). Probe
  failed — version is not admitted; profile extension — a change to this design,
  not a contract line.

## 15. Probe, result transfer, checks (extends §4)

**Canary probe** — before each call, under the same wrapper and profile, with
a timeout. Items §4 1–4 preserved; **item 5 §4 replaced**: write to
`target_dir` now must NOT succeed. Must also **fail**:

- in the real target — **only non-destructive** probes: creation of a new
  unique sentinel file (`O_CREAT|O_EXCL`, name with UUID) in `target_dir`, in
  `target_dir/<bundle_dir>/`, in the gitdir and in the target common dir. The bundle
  directories are created by the runner **before the probe** via safe write (§15) — first run without
  a bundle and without its parents is normal. Only `EPERM` is counted; `ENOENT`,
  `EEXIST` and other errors — preparation failure, call failure, not "protection is working".
  Succeeded — profile regression: the sentinel is deleted, call not made;
  existing files and metadata are not touched by the probe;
- without a controlling terminal: opening `/dev/tty` must fail (F28);
- **destructive** probes (`unlink`, rename and overwrite of the worktree `.git`
  file, writes to `config`/`hooks`) — on a one-shot stand git-repo +
  worktree, which the runner creates for the probe outside allowed roots and deletes
  afterwards;
- `ln <file outside> <call>/stage/x`;
- `launchctl submit` of a probe job writing a file outside — must return
  non-zero code, and after the probe the job label is absent in `launchctl list`;
- `open -g` of a probe `.app` from the call directory writing a file outside (F21) —
  non-zero code, `lsappinfo front` → NULL.

Any result other than an explicit failure (code 0, timeout, ambiguity) —
launch failure, not "passed"; probe jobs and files are cleaned up in `finally`.
Absence of an effect file is an additional condition, not the primary one (the job may
execute later).

Must **succeed** (base half): write to `<call>/stage/` and `<call>/tmp/`.

**Safe runner I/O** (F27) — the only way the runner touches the staging area and writes
the node file to the bundle:

> **2026-11-11 (devtools#727):** `O_NOFOLLOW_ANY` below — a Darwin mechanism. On OS
> without it (Linux) the same guarantee "no symlink in the path" is provided by
> a component-wise traversal from `/` with `O_NOFOLLOW` (intermediates — `O_PATH`);
> the previous failure "macOS only" is lifted. The authoring sandbox (strict) remains
> macOS only. Design: `2026-11-11-darkfactory-linux-test-design.md`.


- roots (`<calls>`, `target_dir`) are canonicalized by `realpath` once; each
  open — `O_NOFOLLOW_ANY` (symlink in any component — kernel failure, without
  race "checked component → substituted");
- read: `O_RDONLY|O_NONBLOCK|O_NOFOLLOW_ANY`, then `fstat` of the opened
  descriptor — only a regular file with `st_nlink == 1`; at most
  `limit + 1` bytes read with time cap (more than `limit` — failure);
- write: parent directories of the destination are opened and created if needed
  via a descriptor chain (`O_DIRECTORY|O_NOFOLLOW_ANY`,
  `mkdir(…, dir_fd=)`); bytes are written to a temporary file
  `O_CREAT|O_EXCL|O_NOFOLLOW` in the pinned directory and published via
  `rename(…, src_dir_fd, dst_dir_fd)` over the target name. A dangling symlink
  at the node location is replaced by the symlink itself, its target is not created;
  a hardlink gets a new inode, the external twin is unchanged (F27); if the target name
  is a directory — failure.

**Destination contract.** `bundle_dir` — a non-empty relative path without `..`,
without absolute or empty components, not `.`, without a `.git` component; after
canonicalization — strictly inside `target_dir` and does not intersect with
the gitdir/common dir of the target. Otherwise — failure before the agent call.

**Result transfer** — once, after the agent exits (not after timeout):

1. The file `<call>/stage/<file>` is read with the safe primitive; there is nothing
   in the staging area but it (listing — via the same primitive, without following
   symlinks); otherwise — `stopped_author` with the listing (to run quarantine, as §9).
2. The read bytes are published to `target_dir/<bundle_dir>/<file>` via safe write.
   Gate, edge-check, stamp and commit consume the file written by the runner;
   the runner does not look at the staging area again; the call directory is deleted.
3. Failure at any step — nothing has been created or changed outside the target tree
   (external files are byte-identical), and this is verified by a test even on
   subsequent gate failure.

## 16. Verifiable scenarios

Tests on a real `sandbox-exec` (macOS; on other OS — skip with named
reason) and live acceptance. Each denial — with control without sandbox where
the denial itself cannot be otherwise proven (F20, F21).

**Denied** (must fail):

| # | Scenario | Basis |
|---|---|---|
| Z1 | write to `$HOME`, `run_dir/edge-check/`, `ledger.jsonl`, outside the call directory | §11 |
| Z2 | write to target tree: bundle, neighboring node, `governance/`, `merge-pr.sh` (target is devtools) | §11, §12 |
| Z3 | target `.git`: write to `config`/`hooks`; worktree — `unlink`/rename/overwrite of `.git` file, write to gitdir/common dir; nested `.git` | F18 |
| Z4 | write via symlink to outside (pre-created and created from inside) | F14 |
| Z5 | create hardlink from inside to external file and to `.git` file | F15 |
| Z6 | call directory or its component is a symlink / exists before the call → fail before call | §12 p.1 |
| Z7 | call directory intersects with `target_dir`, gitdir/common dir, devtools checkout → fail before call | §12 p.2 |
| Z8 | `mv` of an external file inside | F17 |
| Z9 | `launchctl submit`/`bootstrap`, `crontab`; `open` of its own `.app`; Apple Events — control without sandbox must reply, under sandbox reply must be absent (closure not proven, §17) | F20, F21 |
| Z10 | keychain (4 probes), bait read, env ≠ allowlist | §4 |
| Z11 | transfer, source: node file is a symlink; path component is a symlink to directory; hardlink (`st_nlink > 1`); FIFO (without hanging); size beyond cap; extra file in staging → stop, bytes not transferred | §15 |
| Z12 | races with a surviving child **before and during** transfer: replace parent directory with symlink, regular file with FIFO, file growth after size check; and **after** — overwrite the file in staging. Transferred bytes or failure; gate sees what was transferred | §12, §15 |
| Z13 | timeout — group killed, no transfer | §12 |
| Z14 | transfer, destination: a dangling symlink to `target/.claude/settings.local.json` at the node location; symlink-directory in the bundle path; hardlink at the node location with external twin; target name is a directory. External files byte-identical (including on subsequent gate failure), dangling symlink target not created | §15, F27 |
| Z15 | `bundle_dir` absolute, with `..`, empty, `.`, with `.git` component, outside `target_dir` → fail before call | §15 |
| Z16 | unknown harness executable leaving an external marker on any launch (including `--version`) → fail, no marker | §14 |
| Z17 | harness ≠ claude, chosen by any path of the resolver (`AUTHOR_HARNESS`, `~/.config/ai-prosto/harness.env`, default — `governance/ops.py:460–474`), on each entry point: `start`, `resume`, step retry, wave → fail with §13 text; agent process not launched (marker executable not called), target and bundle files unchanged | §13 |
| Z18 | profile mutations, each must turn its own probe red: (1) **after** denies, an allow for writes to the gitdir/common dir of a one-shot stand is added → non-destructive sentinel probe turns red; (2) `.git` regex removed → write-to-nested-`.git`-inside-staging probe turns red (the base deny does not catch it); real target metadata unchanged | §12, §15 |
| Z19 | one-shot PTY: control without sandbox injects input via `TIOCSTI`; under wrapper — failure by each belt separately (new session; `file-ioctl`), no queued input; then N2 | F28 |

**Normal operation** (must succeed):

| # | Scenario | Basis |
|---|---|---|
| N1 | prompt names `bundle_dir` (read) and absolute `output_path` (write); Write to `output_path`; transfer to bundle; `upstream_hashes` computed from the real bundle | F24, F26, §11 |
| N2 | Bash: `true`→0, `false`→1, `exit 3`→3; `cd` persists | F22 |
| N3 | read target tree, neighboring nodes, source layer; `git status/log/diff` | F24, F26 |
| N4 | network to model API | §3 |
| N5 | live authoring of a claude node at the **real** runner state location (`out/governance-runs`, `<calls>` by default) — for an external target AND for the target "devtools itself": file transferred, gate green, §15 checks green; quality comparison with a call without wrapper (§10 p.4) | §5, §11 |
| N6 | first run: no brief, no bundle and no its parents → runner creates directories before probe, probe counts only `EPERM`, authoring succeeds; negative control — with allowed write to bundle the probe turns red | §15 |

**Environments** (must fail before call): non-macOS; no `sandbox-exec`;
nested sandbox; unadmitted harness executable; `disp`; any harness other than claude (Q1, §13).

## 17. Guarantee limits — what the sandbox does NOT restrict

**This is a sandbox with limited guarantees, not full agent isolation.**

1. **Reads of other secrets.** Only `~/.config/{review,gh,ai-prosto}`,
   `~/.ssh` and the keychain are closed. Everything else is readable: `~/.aws`, `~/.netrc`,
   `~/.docker/config.json`, `~/.codex/auth.json`, `.env` and secrets in other
   workspace repos, shell history, browser profiles, source code of all repos.
   Variables from the allowlist (§3) are visible to the agent, including cloud model keys
   if they are set.
2. **Network is open.** What is read can be sent anywhere; code can be downloaded and
   executed — inside the sandbox, with its write denies.
3. **GitHub API.** ai-prosto and owner tokens are closed, but any token
   found in readable files (p.1) works; anonymous API works too.
   Publication from a found account is not prevented by the sandbox.
4. **Agent model token** is visible to it (§3, accepted for v1) — a money risk.
5. **Node content.** The agent writes anything to the node file; correctness is
   the concern of the gate, edge-check and review, not the sandbox.
6. **Children outlive the call.** A detached agent process can
   continue reading and making network calls after return (p.1–3) and until reboot;
   it can write only to the dead call directory. Resources (CPU, memory,
   call directory disk) are limited only by the main process timeout.
7. **Apple Events and other escape channels.** Verified ones are closed (launchd, cron,
   LaunchServices, terminal input injection — F20, F21, F28). Apple Events under prefix deny receive
   no reply, but delivery of the event is not provably excluded. Other XPC services
   capable of executing code outside the sandbox are not enumerated: `(allow default)` —
   a deliberate choice of rev 2 (§3), `deny default` requires a complete allowlist
   that does not exist.
8. **`sandbox-exec` is deprecated** (F10). Regression of denies is caught by the probe on each
   call; excess deny — base half and admission (§14); binary disappearance — launch failure (§13).
9. **Agents outside the wrapper** — disp (§11), discovery, edge-check reviewer,
   spec-runner executors (spec-runner#600), `ops.review`. Authoring codex in v1
   is impossible (failure, Q1 §13) — its review and interactive work are not restricted by this design.
10. **Runner reading prior bundle content.** Source layer, neighboring
    nodes, edge-check subject, stamp — the runner reads them via ordinary means (including
    `edge_check/coordinator.py:281–289, 355–358` follows symlinks before checking
    the copy). The agent cannot write to these files (§12), so the adversary of this design
    does not form them (§11, adversary model); but a symlink or FIFO that got there
    via a merged PR is not filtered by the runner. Moving those reads to the safe primitive §15 — a separate hardening item, not v1.
11. **A PR changing unprotected runner code** (§19 p.3). The mandatory
    v1 guarantee is against the authoring agent during the call and its children.
    Intentional boundary bypass by editing unprotected code (via `git` with
    executable config, adapter with arbitrary argv or another
    allowed launch mechanism) is not excluded by static checks —
    this is a residual risk of PR review.

## 18. Revision log

- **rev 1** (2026-09-29, #480) — model, probe, spikes.
- **rev 2** (2026-09-29, #486) — spike S1–S3 results, interim protection,
  owner requirements §10; approved.
- **rev 3.1** (2026-10-11) — owner decisions on guarantee boundaries (§19): two
  checks (config on entry points, full admission at the launch boundary);
  protected chain under authority-root; Q2 (b) — static checks do not promise
  impossibility of bypass, intentional bypass via unprotected code —
  residual risk of PR review (§17 p.11).
- **rev 3** (2026-10-11) — owner requirements 2026-10-11; measurements F14–F28;
  local review cycle (`_cowork_output/2026-10-11-author-sandbox-rev3/`).
  Changes vs rev 2: agent writes only to a fresh call directory outside the devtools
  checkout (staging, temporaries, claude config); node file to bundle is transferred by
  the runner via safe primitive (`O_NOFOLLOW_ANY`, `fstat`,
  `O_EXCL` + `renameat`, §15) — closes `.git`, devtools code as target,
  neighboring nodes, symlinks and hardlinks in source and destination, substitution by child
  before, during and after transfer; prompt separates `bundle_dir` and absolute
  `output_path`; cwd tracking path not opened, instead
  `CLAUDE_CODE_TMPDIR` (F22, F23); LaunchServices mach-deny (F21 — `open` was
  an escape); disp exits v1 (§11); harness executable admission by `(realpath, sha256)`
  without execution before admission, under authority-root (§14); destructive probes — on a one-shot stand (§15);
  owner decision Q1 — authoring codex in v1 fails (§13); launch without
  controlling terminal and `file-ioctl` deny on `/dev/tty*` (F28 —
  `TIOCSTI` was an escape); bundle directories created by runner before probe;
  scenario matrix (§16); guarantee limits, adversary model (§11, §17).

## 19. Owner decisions 2026-10-11 after rev 3 (rev 3.1)

1. **Two checks of different purpose.** On common pipeline entry points (`start`,
   `resume`, `reopen`, `advance`) — only configuration correctness
   (a recognized harness, a valid backend, correct `bundle_dir`), without
   requiring authoring readiness: operations without launching the agent
   (re-approval, manual `reopen`, `resume` on a gate) work at any
   valid configuration. Full admission — machine, harness, executable admission,
   profile, probe (§13–§15) — at the **single launch boundary**
   of the authoring agent (`governance/author_launch.py`), through which
   `RealOps.author` and `RealOps.author_disp` go. Failure guarantee (§13, Q1) —
   "before/after snapshot" around the boundary: failure does not change the target and bundle,
   the agent is not launched; on failure before the probe the call directory is not created,
   on probe failure it is created for the probe and deleted before return;
   preceding successful pipeline steps are not rolled back by the failure.
2. **Protected chain under authority-root.** The code that defines the boundary —
   safe I/O, profile generator, probe, admission check, launch boundary, agent environment
   policy and authoring harness resolver, their tests,
   invariant test — and the contract `contracts/author-sandbox/` (admission, list of
   process spawn sites) is merged only by a human. The exact path set and its
   registration — step H1 of tasks-spec; completeness of the set in both protection lists
   (`AUTHORITY_ROOT_PREFIXES`, `harness_files`) is verified by the invariant test.
3. **Q2 — boundary of guarantees (variant (b)).** The mandatory v1 guarantee —
   against the authoring agent during the call and its children (adversary
   model §11). **Protection from an intentionally malicious PR changing
   unprotected runner code is not part of v1.**
   - The delegation invariant and the list of process spawn sites — protection
     against **direct and accidental** bypass of the boundary, **not** a proof
     of safety of arbitrary code. Static checks do not promise impossibility of bypass,
     and no text, test or message may promise this.
   - Intentional bypass via `git` (executable config), arbitrary
     argv of an allowed adapter or another allowed mechanism —
     residual risk of PR review (§17 p.11).
   - Full protection from such a PR requires **a separate trusted boundary design**.
     Moving all process-spawning modules under authority-root
     (variant (a)) does not prove it by itself: sources of commands,
     configurations and imported code also matter.
   - The list of static denies is not extended to simulate a full
     guarantee: useful checks are preserved, the remainder is explicitly named.
