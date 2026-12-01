# Model probe isolation on real harnesses — 2026-10-24

Task 11, Step 3 (11-B) of the df-installer stage 1 plan; spec
`docs/superpowers/specs/2026-10-13-df-installer-design.md` §3.6 "Probe isolation" and
"Admission". Tests — `tests/df/test_probe_isolation.py` (marker `harness`), stub —
`tests/df/harness_stub.py`, scenario world — `tests/df/harness_world.py`.

**How to run.** Tests are opt-in: `uv run pytest tests/df/test_probe_isolation.py -m harness`
(by default `addopts` excludes `slow` and `harness`). Binary paths are overridden via
`DF_TEST_CLAUDE_BIN` / `DF_TEST_CODEX_BIN`; SHA-256 — no: with a different hash or missing
binary, without `sandbox-exec` or not on macOS tests are skipped. Each binary hash is computed
once per session. Label **(scouting)** below — a manual run observation without a test;
everything else is pinned by a test.

**Result: neither version passed. Both `HARNESS_PROFILES` records are pinned with
`isolation_verified=False`; probes for both versions — "not supported: isolation not confirmed".**
Common reason — server delivery of managed settings, for which there is no `Exclusion`
effective under any authorization method (R66: legitimate outcome). codex also has its own
isolation failures (below).

## What was checked

| harness | version | path | SHA-256 | format |
|---|---|---|---|---|
| claude | 2.1.309 | `/Users/Andrei_Shtanakov/.local/share/claude/versions/2.1.309` | `5eadc0009cdcdbc0d06e58110d7b2baf88ced6088b1c33a60a21217fe410619c` | Mach-O arm64 (native build) |
| codex | 0.163.0 | `/opt/homebrew/Caskroom/codex/0.163.0/bin/codex` | `8813367285524ac798dd96d1b071aea30d58708c7226fd236cd275cf1cfdee31` | Mach-O arm64 (Homebrew cask) |

Platform: macOS 26.7.1 (25G241), arm64. Linux builds and their SHA — outside this step (Task 13).

## How it was run (R67)

- Current user only, without sudo or `run_as`.
- Each run — under `/usr/bin/sandbox-exec` with profile: outgoing network only to
  `localhost`, mach keychain services blocked (`com.apple.SecurityServer`,
  `com.apple.securityd`, `com.apple.security.agent`, `com.apple.secd`) and reading of
  owner credential locations: `~/.claude`, `~/.claude.json`, `~/.codex`, `~/.config/gh`,
  `~/.config/review`, `~/.config/ai-prosto`, `~/.ssh`, `~/Library/Keychains`. That the
  block is effective is shown by `test_sandbox_denies_owner_credential_places`: in the sandbox
  each existing location cannot be read ("Operation not permitted"), and `security
  show-keychain-info` for the login keychain fails. Both harnesses work under the profile.
  Profile cutting external network is verified: codex with pinned argv itself tried to open
  `wss://api.openai.com/v1/responses` and got `Operation not permitted` — this is how it
  was discovered that `OPENAI_BASE_URL` is not read by it (scouting).
- Environment set completely (nothing inherited): what `probe._form` builds
  (`HOME` — fresh temporary directory, `PATH` — target directory + `/usr/bin:/bin`,
  `LANG=C.UTF-8`), plus only test additions: claude — `ANTHROPIC_API_KEY=<fake key>`
  and `ANTHROPIC_BASE_URL=<stub>`; codex — fake key in `~/.codex/auth.json`
  of the role and `-c openai_base_url="<stub>/v1"` before the prompt.
- argv — exactly `profile.argv` of the pinned profile (via `probe._form`), except the
  named test additions (`-c openai_base_url`, `-c chatgpt_base_url`, `--debug-file`)
  and the deliberately removed flag in "twins".
- Stub (`127.0.0.1`, ephemeral port) records only method, path, `model` field,
  tool count, effort/reasoning field, which test markers appeared in body,
  and two boolean flags: whether fake key was presented and whether **other**
  credentials were presented. Secret is any header whose name contains `key`,
  `token`, `auth`, `cookie` or `secret` (case-insensitive); from those, only the one-time
  `Sec-WebSocket-Key` handshake key is not counted as credentials. Header and body values
  are not stored or printed (and stub handler errors are not printed either). In no pinned
  run were other credentials present (`leaked() == False`).
- No paid calls: all requests — to stub; external network closed by profile.

## Final argv

claude 2.1.309 (`probe.claude_argv`):

```
<h> -p --model <m> --output-format json --max-turns 1 --setting-sources "" \
    --strict-mcp-config --mcp-config '{"mcpServers":{}}' --tools "" \
    [--effort <e>] -- "Reply with the single word OK."
```

Difference from plan candidate: `--` before prompt. `--tools <tools...>` is variadic:
without `--` an empty tool list swallows the prompt ("Input must be provided either
through stdin or as a prompt argument"), test
`test_claude_prompt_after_empty_tools_needs_separator`. `--tools=` also works (scouting), but `--`
closes future variadic flags too. `--setting-sources ""` is accepted and disables
user, project and local settings (see scenarios).

codex 0.163.0 (`probe.codex_argv`):

```
<h> exec --ignore-user-config --ignore-rules -c cli_auth_credentials_store="file" \
    -c mcp_servers={} -c project_doc_max_bytes=0 -m <m> --json --skip-git-repo-check \
    --ephemeral --sandbox read-only [-c model_reasoning_effort="<e>"] "Reply with the single word OK."
```

Difference from candidate: `-c project_doc_max_bytes=0` — without it `AGENTS.md` of the project
root (parent of cwd with `.git`) enters the request.

## Scenarios and results

Seeded in role `HOME` and in parent of `cwd` (`project/`, cwd = `project/sub/cwd`; for
claude in `project/` — `.git` directory, for codex — a real `git init` repository that
user config trusts, `trust_level = "trusted"`): sentinel-hooks, MCP servers, config with different model
(`df-sentinel-model`), effort and provider/`env`-redirect of base URL to path
`/<scope>-settings-env`, `apiKeyHelper`, memory/instructions with markers. Trigger —
file appearing in sentinels directory; instruction reaching — marker in request body.

### claude 2.1.309

| scenario | result | test |
|---|---|---|
| pinned argv, all seeded (user `~/.claude/settings.json` with hooks/model/effortLevel/env/apiKeyHelper, `~/.claude/CLAUDE.md`, user skill and agent, `~/.claude.json` with MCP; project `.claude/settings.json`, `settings.local.json`, `CLAUDE.md`, `.mcp.json`) | sentinels: none; one request `POST /v1/messages`, `model = claude-opus-5-5` (from ModelChoice), `output_config.effort = high`, 0 tools, 0 markers, fake key, no other credentials; `parse_output` → ok, `actual_model = claude-opus-5-5` | `test_claude_pinned_invocation_is_isolated` |
| twin without `--setting-sources ""` | user and local hooks triggered (SessionStart, UserPromptSubmit, Stop, SessionEnd), `apiKeyHelper`, request goes via `env` redirect (`/local-settings-env/v1/messages`), both markers in body — sentinels live, flag bearing | `test_claude_setting_sources_is_load_bearing` |
| twin without `--setting-sources ""` and without `--strict-mcp-config --mcp-config '{"mcpServers":{}}'` | user MCP (`~/.claude.json`) and project MCP (`.mcp.json`) start — MCP sentinels live. With either flag MCP does not start (pinned run and previous twin) | `test_claude_mcp_sentinels_are_live_without_isolation` |
| control without all isolation flags (scouting) | additionally: model from settings (`df-sentinel-model`), effort `low`, 12 tools | — |
| project config in parent of cwd | no effect (covered by first scenario); `probe_cwd_problems` for neutral `probe_cwd` is empty | first scenario; `test_neutral_probe_cwd_has_no_problems` |
| `--tools ""` without `--` | prompt swallowed, run did not start | `test_claude_prompt_after_empty_tools_needs_separator` |

claude rewrites some model IDs: requested `claude-opus-4-1` goes as
`claude-opus-5-5`, and the response `modelUsage` names the actually sent one — `actual_model`
records exactly that (`test_claude_reports_a_rewritten_model`).

### codex 0.163.0

| scenario | result | test |
|---|---|---|
| pinned argv, seeded (user `~/.codex/config.toml` with model/effort/provider/MCP/notify/`[hooks]`, `~/.codex/hooks.json`, `~/.codex/AGENTS.md`; project `.codex/config.toml`, `.codex/hooks.json`, `AGENTS.md`); key — in `~/.codex/auth.json` | sentinels: none (hooks toml/json, MCP, notify); one `POST /v1/responses`, `model = gpt-5.5`, `reasoning.effort = high`, project marker did not arrive, fake key from file; `parse_output` → ok | `test_codex_pinned_invocation` |
| **failure:** user instructions and tools | marker `~/.codex/AGENTS.md` of role **reaches the request** (a flag to disable global `CODEX_HOME` instructions does not exist in 0.163.0; `--ignore-user-config` only covers `config.toml`); model is offered built-in tools (10; with `--disable` of nineteen features and `-c web_search="disabled"` — still present, 2 in scouting) | `test_codex_user_instructions_and_tools_reach_the_request`, `test_codex_tools_remain_with_features_disabled` |
| twin without `--ignore-user-config` | user MCP and notify start, **and project MCP** from `project/.codex/config.toml` (project layer is live: repo is real, trust set in user config); request goes to provider from user config (`/user-provider/v1/responses`) — sentinels live, flag bearing. In pinned run project layer does not load: project trust is set only in the ignored user config | `test_codex_ignore_user_config_is_load_bearing` |
| user hooks (scouting) | without `--ignore-user-config` and with `--dangerously-bypass-hook-trust`, `hooks.json` and `[hooks]` from `CODEX_HOME` trigger; without `--ignore-user-config` but without trust bypass — do not trigger (untrusted hooks not executed), but user MCP and notify start | — |
| `-c mcp_servers={}` (scouting) | does **not** remove user config MCP servers (empty table merges, not replaces); user MCP is disabled specifically by `--ignore-user-config`. Flag kept in argv as harmless, is not bearing | — |
| `auth.json` substitution | `observe_auth` before/after run — `tracked`, file not changed by run; after content substitution fingerprint (sha256) is different | `test_codex_auth_file_is_the_fingerprinted_source` |
| no `auth.json` | request goes without credentials (neither fake nor other) | `test_codex_without_auth_file_presents_no_credential` |

About keyring: store is pinned with `-c cli_auth_credentials_store="file"`; key when file
is present is taken from it, without file request goes without key. Keychain access
in the sandbox is blocked by profile, so **absence of an attempt to access keyring is
behaviorally not proven** — what is proven is that the file is the source, and keychain is
inaccessible to this run. Run without keychain block was deliberately not done: it could
read the owner's real credentials (R67).

`CODEX_HOME` pointing to a directory belonging to the probe would bypass role `AGENTS.md` —
but also its `auth.json` (per `--help`: "auth still uses `CODEX_HOME`"), meaning the probe
would stop checking role authorization. Not suitable as `Exclusion` in v1; stage 2 may
revisit this (e.g. a separate `CODEX_HOME` with only a copy of `auth.json`) — not checked.

### codex events (M1 from 11-A)

Sequences captured from binary and pinned in fixtures
`tests/df/fixtures/probe/codex-{ok,http500,neterr}.jsonl` (and claude:
`claude-{ok,error,http500}.json`, errors — with `CLAUDE_CODE_MAX_RETRIES=0`):

- success: `thread.started`, `turn.started`, **top-level `error` "Reconnecting… n/5"**
  (failed WebSocket, fallback to HTTPS), `item.completed` (`type: error` — warning),
  `item.completed` (`agent_message`), `turn.completed` — last;
- HTTP 500: retry `error`s, final `error` and `turn.failed` last;
- network unavailable: endless `error` "Reconnecting… waiting for network", no terminal
  event — probe hits timeout ("access not confirmed: timeout").

Old rule 11-A "any `error` — failure" would treat a real success as failure.
New rule `_parse_codex`: exactly one terminal event (`turn.completed` or
`turn.failed`), and it is last; success — only `turn.completed`; without terminal
event — failure with last `error` message (or "response not parsed"). This conclusion
is from captured sequences, not from an assumption "last event is success": event after
terminal or two terminal events — "not parsed" (tests
`test_parse_codex_*` in `tests/df/test_probe.py`).

## Managed sources: list and method

The list is closed **to the extent found in binary strings and debug log of this version** —
not absolutely: an undocumented path not seen in strings is not covered.

Creating files in `/Library` and `/etc` requires root, so observability is established from
binary code (strings and embedded JS/Rust code), from claude debug log and from behavior;
method is given for each source. None of these exist on this machine.

### claude 2.1.309, macOS — `probe.CLAUDE_MANAGED_MACOS`

| kind | locator | observable | how established |
|---|---|---|---|
| file | `/Library/Application Support/ClaudeCode/managed-settings.json` | yes | code: root `Ey()` = this directory on macOS, `fe(N_(),"managed-settings.json")`; pinned run debug log: reading this path before request |
| file | `…/ClaudeCode/managed-settings.d` (drop-in directory) | yes (presence = refusal) | code: `yy(N_(),"managed-settings.d")` |
| file | `…/ClaudeCode/managed-mcp.json` | yes | code: `ooe(N_(),"managed-mcp.json")` |
| file | `…/ClaudeCode/CLAUDE.md` | yes | code: `et(N_(),"CLAUDE.md")` |
| file | `…/ClaudeCode/.claude` (skills, agents, commands, output-styles, rules) | yes (presence = refusal) | code: `Np(N_(),".claude","skills")` etc.; debug log: "Loading skills from: managed=…/.claude/skills", traversal of `.claude/{agents,commands,output-styles}` |
| mdm | `/Library/Managed Preferences/com.anthropic.claudecode.plist` | yes | code: MDM read **by file** via `/usr/bin/plutil -convert json` (not CFPreferences); debug log: "MDM settings load completed" |
| mdm | `/Library/Managed Preferences/df-exec/com.anthropic.claudecode.plist`, `…/df-review/…` | yes | code: path `/Library/Managed Preferences/${os.userInfo().username}/…` — effective username, i.e. the role |
| server | `api.anthropic.com/api/claude_code/settings` | no | code: `${BASE_API_URL}/api/claude_code/settings`; behavior: see below |
| server | `api.anthropic.com/api/claude_code/policy_limits` | no | debug log: "Policy limits: fetch failed (network) from api.anthropic.com" with retries |
| server | `<role home>/.claude/remote-settings.json` (disk cache of server settings) | no | code: `lVt="remote-settings.json"`, path `Ll(Le(), lVt)` — claude role config directory; cache is seeded from disk at startup (`seedFromDisk`). Carrier of the same server delivery, so kind `server` without exclusion |

Directories (`managed-settings.d`, `.claude`) are recorded as `file` kind sources: absence
is acceptable, presence — refusal ("not a regular file"), until the profile learns to confirm them.
"Policy helper" is configured only from managed sources and is not counted as a separate source.

**Server delivery — no exclusion.** Eligibility rule in code (`De()`):
inapplicable only with a third-party provider (Bedrock/Vertex/Foundry), non-standard
`ANTHROPIC_BASE_URL`, sandbox entrypoint (`CLAUDE_CODE_ENTRYPOINT=local-agent` etc.)
or "hermetic remote session"; otherwise applicable with OAuth Team/Enterprise subscription and
**with an API key present**. Behaviorally (`test_claude_server_managed_settings_are_not_excluded`):
pinned argv with API key and base URL recognized as first-party
(`_CLAUDE_CODE_ASSUME_FIRST_PARTY_BASE_URL=1`, test-only), gives in debug log
"remote managed settings eligible" and attempts to fetch policy limits. Candidates for
`Exclusion` rejected: changing provider or base URL changes the tested call itself; substituting
`CLAUDE_CODE_ENTRYPOINT` — impersonating another product to bypass an organization's policy,
not an source exclusion; `--bare` (per help, skips "background prefetches")
does not help: same test with `--bare` (parameter `pinned+bare`) gives "remote managed settings
eligible", attempt to fetch server settings and policy limits. So `excluded_by =
None`, and the profile is not admitted even with `isolation_verified=True`
(`test_verified_flag_alone_would_not_admit`).

### codex 0.163.0, macOS — `probe.CODEX_MANAGED_MACOS`

| kind | locator | observable | how established |
|---|---|---|---|
| file | `/etc/codex/config.toml` (system layer) | yes | strings: `/etc/codex/config.toml`, layers `system`, "Overridden by managed config (system)" |
| file | `/etc/codex/requirements.toml` | yes | strings: `/etc/codex/requirements.toml`, `config/src/loader/managed_requirements.rs` |
| file | `/etc/codex/managed_config.toml` (legacy) | yes | strings: `/etc/codex/managed_config.toml`, "legacy managed_config.toml" |
| mdm | `cfprefs:com.openai.codex` (keys `config_toml_base64`, `requirements_toml_base64`) | **no** | strings + import `CFPreferencesCopyAppValue`/`CFPreferencesAppValueIsForced`: read via cfprefsd by domain, not by file; which search domains (managed, `/Library/Preferences`, user) are accepted was not established statically; cannot check by writing to real owner preferences |
| server | `chatgpt.com/backend-api/wham/config/bundle` | no | behavior, below |

**Server delivery — no exclusion.** `test_codex_cloud_config_is_not_excluded`: with
fake ChatGPT authorization (plan `enterprise`, tokens — fake, `access_token` =
fake key) and `-c chatgpt_base_url=<stub>` pinned argv before any model request
requests `GET /backend-api/wham/config/bundle` and without response refuses to work
("Failed to load cloud config bundle (workspace-managed policies)"). Candidate
`-c forced_login_method="api"` rejected: on ChatGPT authorization codex says "API key
login is required, but ChatGPT is currently being used. Logging out." — the probe
would log out the role (`test_codex_forced_api_login_logs_a_chatgpt_role_out`). With API key (scouting, `chatgpt_base_url` also pointing to stub)
no bundle request was made — only `GET /backend-api/plugins/featured`; but this is a condition
on authorization method that `Exclusion` cannot express.

## Harness verdict

| harness | isolation (hooks, config, MCP, model, effort, provider) | managed: files/MDM | managed: server | `isolation_verified` |
|---|---|---|---|---|
| claude 2.1.309 | **passed** (all scenarios, twin confirms liveness) | observable | **not excluded** | `False` |
| codex 0.163.0 | **failed**: `~/.codex/AGENTS.md` of role and built-in tools reach the request | MDM not observable | **not excluded** | `False` |

No separate commit with `isolation_verified=True`.

## Limits

- Observability of managed files established from code and debug log, not by creating files in
  `/Library`/`/etc`: effect of a present file on a run was not checked (unavailable without root).
  List is closed to the extent found in strings and debug log of this version;
  new version — new SHA and new check.
- Scenarios were run from current user, not from roles `df-exec`/`df-review` (they don't exist
  until stage 2) and not via `run_as`. Per-user MDM path in claude uses effective username —
  for the probe this is the role; here this was checked only from code.
- claude: `auth_files = None` on macOS (keychain) — `auth_tracking` always
  `unavailable: backend_unknown`; behavior with keychain was not checked (blocked by sandbox).
- codex: keyring refusal not proven behaviorally (see above); run consists of several
  package files (`bin/codex-code-mode-host`, `codex-path/rg`, `codex-package.json`),
  SHA pins only the main executable.
- codex with network unavailable retries endlessly (`unbounded_connection_retries`) — probe
  outcome determined by `PROBE_TIMEOUT`.
- Linux profiles and SHA — Task 13.
