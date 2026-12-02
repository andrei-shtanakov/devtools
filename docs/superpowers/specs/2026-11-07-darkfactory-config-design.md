# DarkFactory for colleagues: config instead of hardcoded accounts, test mode, easy installation

Date: 2026-11-07. Status: design draft (brainstorm with owner 07.11).
Decision owner — andrei-shtanakov; everything marked "implementer's decision" was chosen not by
the owner and may be revised.

## 1. Why

The owner's colleagues are asking for instructions to verify agent operation **on their own repo, on their own
Mac, with their own Claude subscription**. Today this is impossible either by instruction or by installer
`darkfactory` (`df/`): the pipeline "interview → brief → bundle → tasks → code → PR" is hardcoded under
the owner's accounts and repos in ~20 places (reconnaissance 07.11, §4), some places are authority-root, and
the installer `df/` has not yet grown to launching the pipeline (stage 4, README "Role Launch").

Owner's words: "this is where we should have started — decouple from my accounts... this is simply
NECESSARY to do".

**Success for a colleague:** one command in their own repo → interview → brief approval → then the
pipeline reaches PR with code on its own.

## 2. Goals, non-goals, anti-goals

**Goals**
1. All accounts, repos, `gh` profiles, paths and pins hardcoded for the owner are read from
   a single user config.
2. Mode `test`: lightweight pipeline for testing — one GitHub account, human stop only
   on brief.
3. Easy installation by a regular user, without `sudo`, on macOS.
4. Instructions for colleagues (README).
5. The owner's own pipeline continues to work in `strict` mode with the same
   guarantees as today, only values come from their config.

**Non-goals**
- Installer `df/` (stages 3a/3b/4) — not touched; this is a separate line, live stand 3a
  deferred until its completion.
- Linux, Windows, organizational repos.
- Live stands, new tokens per run, thorough acceptance: verification — a colleague
  runs their repo and gets a PR.

**Anti-goals (failure, even if "it works")**
- Mode `test` silently activates or substitutes the owner's accounts for the owner or colleague.
- No config — and code silently takes the owner's values (`ai-prosto`, `andrei-shtanakov/…`).
- The owner's `strict` mode loses its guarantee: for example, an environment variable can again
  override the approver list.
- A colleague needs a second GitHub account, App or key at stage 1.

## 3. Owner decisions (07.11)

| # | Decision |
|---|---|
| D1 | Parameterize everything hardcoded for the owner — mandatory |
| D2 | Stage 1 of tests: **one GitHub account for everything** (PR author, review, merge, approval) |
| D3 | Stage 1: human stop **only on brief approval**; waves W1–W5 and task approval — automatically, pipeline reaches PR with code on its own |
| D4 | Stage 2 of tests: human + machine user + GitHub App through **the same config** (without reinstallation) |
| D5 | Easy installation by user, **without sudo** (not `df/` installer) |
| D6 | Relaxation of protection in `test` mode is consciously accepted and honestly described in the instructions |
| D7 | For this work a human on authority-root is not needed: **agent merges this work's PRs itself**, authority-root guard bypass in `merge-pr.sh` is allowed |
| D8 | Target colleague: full pipeline, their own repo, their own Mac, claude |
| D9 | Authority-root bypass flag in `merge-pr.sh` — only for this work, then removed |
| D10 | PRs touching harness paths are merged by the owner (the flag does not bypass them) |

## 4. What is currently hardcoded (reconnaissance 07.11)

Source — two read-only passes over devtools, discovery, spec-runner, steward. Line numbers —
on `505fb7d` devtools; re-verify before editing.

**Accounts and profiles**
- `review-pr.sh:92-93`, `attest-vendor.sh:92-93` — `~/.config/review`, `ai-prosto`
  (overridable by env).
- `merge-pr.sh:166-168` — `MERGE_GH_CONFIG_DIR`, `AGENT_LOGIN=ai-prosto` (env).
- `human-merge.sh:87-88` — `HUMAN_GH_CONFIG_DIR`; rejection on `~/.config/review`.
- `governance/ops.py:47,131` — profile and login constants; **`ops.py:1853, 1885, 1998`
  use the constant bypassing env** (post review, PR closure, branch deletion).
- `governance/acceptance_provenance.py:27` — `AGENT_LOGIN = "ai-prosto"`.
- `governance/policy_sources.py:33` — `load_safety(actor="ai-prosto")`, call without argument
  in `approve_node.py:86`.
- `governance/act_premerge.py:103`, `act_status.py:111` — review profile by default.
- `governance/sandbox.py:404-405` — keychain probes for `ai-prosto`, `andrei-shtanakov`;
  `:46, :409` — list of secret directories.
- `governance/accept_pr.py:481` — `--owner andrei-shtanakov` (flag).

**Policy source and actors**
- `contracts/approval-policy-source/v1/source.env` (devtools) and
  `discovery/src/discovery/approval_policy_source.env` — `andrei-shtanakov/approval-policy`;
  overriding the approver list via env is **intentionally forbidden**
  (`discovery/src/discovery/policy.py:102`, `human-merge.sh:117`).
- `contracts/steward-actor-policy/v1/approval-policy.yaml` + `PIN` (sha256 copy of steward) —
  human `andrei-shtanakov`, agents `ai-prosto`, …; source — `steward/profiles/`.

**Authoring sandbox**
- `contracts/author-sandbox/v1/admitted.toml` — claude binary by `realpath`
  (`/Users/Andrei_Shtanakov/.local/share/claude/versions/2.1.296`), sha256, `macos_major=26`.
  The owner's claude is already at 2.1.319 — authoring rejects even for them.
- `governance/author_launch.py:214,227` — keychain element `devtools-author-claude-oauth`;
  `:66,101` — hardcoded harness `codex` (only `claude` is supported).

**Layout and targets**
- `governance/ops.py:2128` (`../discovery`), `author_launch.py:453` (`../disputatio/.venv`),
  `spec_loop.py:84-86,1212` (manifest `../ai-orchestrators-workspace/…`, target
  `WORKSPACE_ROOT/<repo>`), `accept_pr.py:484`.
- `contracts/acceptance-targets/v1/targets.toml` — whitelist of targets outside the manifest.

**Target repo** (what must exist before a run): `profiles/team-exp.yaml` and neighbors
(`stopped_preflight`, `runner.py:2690`), review kit `scripts/review/local.sh` and
`.github/codex/*`, labels `human-merge-required`, `inbox`, `spec-runner.config.yaml`
(`integration_pr: true`, `spec_governance: strict`).

## 5. Design

### 5.1. Config

File: `$XDG_CONFIG_HOME/darkfactory/config.toml` (directory rule — `act_settings.config_home`:
absolute `XDG_CONFIG_HOME`, otherwise `~/.config`). The existing `act.toml` lives nearby — not
merged (implementer's decision: different purposes, less migration).

Sketch (exact key names — up to the builder):

```toml
mode = "strict"            # strict | test — required, no default

[accounts]
human = "andrei-shtanakov" # approves (brief; in strict — waves too)
agent = "ai-prosto"        # agent review/merge; in test may equal human
human_gh_config_dir = "~/.config/gh"
agent_gh_config_dir = "~/.config/review"

[policy]                   # strict only
repo = "andrei-shtanakov/approval-policy"
ref = "main"
path = "policy/approvers.env"

[workspace]
root = "~/labs/all_ai_orchestrators"   # where devtools, discovery, ... live

[harness]
author = "claude"
model = "claude-opus-5"

[app]                      # stage 2 (D4), optional
id = 0
key_file = "~/.config/darkfactory/apps/<id>.pem"
```

Rules:
- **No file or no required key — rejection with the file and key name.** Owner's values
  do not remain in code as defaults or fallbacks (anti-goal).
- Config — human data outside any repo; the agent does not write it. In `strict` this preserves
  the meaning of the current authority-root: redirecting the policy source is only possible by
  someone who edits the file in the human's home directory.
- Environment variables that today override profiles (`REVIEW_GH_CONFIG_DIR` etc.)
  retain priority over config **only where they exist today**; the env ban for the
  approver list in `strict` is preserved.
- One loader in devtools (`governance/df_config.py` or similar) and the same format in
  discovery (a vendored pinned copy of the loader with drift check, not a diverging
  "local" copy; polyrepo rule: vendor, don't reference). Shell scripts read values
  through a small Python loader utility (single source of truth for the format).
- Format is versioned (`schema = "darkfactory-config/v1"`). Rejection with file and key name
  also for: unknown `mode`, wrong type, absent key required for the selected mode
  (review f9cd546, decision 6).
- **Loader protection (review f9cd546, R2):** the loader is called from `merge-pr.sh` and
  `human-merge.sh`, so it is part of their executable chain: the wrapper, module and its
  local imports are added **both to authority-root and to `_HARNESS_PREFIXES`**, the chain is
  verified by `tests/harness_trust.py`. Per D10 PRs with these files are merged by the owner —
  including within this work.
- **Profile paths in `strict` (review f9cd546, R3; implementer's decision):** the authoring
  sandbox closes a fixed list of directories (`governance/sandbox.py:46`), not the
  actual account paths. Therefore in `strict` `human_gh_config_dir`/`agent_gh_config_dir`
  must be within the already closed list (`~/.config/gh`, `~/.config/review`, …),
  otherwise rejection with the key name. Extending the sandbox for arbitrary paths — out of
  scope. In `test` there is no restriction (no sandbox).

### 5.2. `strict` mode

Today's pipeline behavior unchanged, values from config:
- policy source — `[policy]`; `source.env` in devtools and discovery either goes away or
  becomes documentation only of the format (builder decides; the main thing — not two sources);
- accounts and profiles — `[accounts]`;
- steward copy of actors (`steward-actor-policy`) — actor taken from config; the copy itself and
  `PIN` remain for the steward release gate;
- authoring sandbox — as today, including `admitted.toml` in the repo and `make sandbox-admit`
  with admission record merge (§5.4); profile paths restricted to sandbox list (§5.1).

### 5.3. `test` mode

Activated **only** by explicit `mode = "test"`. Each run prints the line "test mode:
disabled ..." with the list, including the absence of sandbox (implementer's decision — so
the mode cannot go unnoticed). **Mode is recorded in the run log** (`run.json`) at start;
`resume` on mode mismatch between config and log — rejection with suggestion to start new run
(review f9cd546): artifacts automatically accepted in `test` do not retroactively become
human `strict` approvals, and vice versa.

Differences from `strict`:
1. **One account** (D2): `accounts.agent` may equal `accounts.human`, one `gh` profile.
   Rejections "agent profile cannot merge as human" (`human-merge.sh:87`) and
   "human cannot be agent" do not apply.
2. **Approver — from config** (`accounts.human`), policy repo not needed.
3. **Human stop only on brief** (D3): candidate-PRs of waves W1–W5 and task approval
   (`spec-runner spec approve tasks` + `--deliver-approve`) are performed automatically from
   the account in config; running `spec-runner run` — also automatically, pipeline reaches PR
   with code. **Merging the code PR — up to the colleague** (implementer's decision).
   **Acceptance without merge (review f9cd546, R1):** current `accept-pr` merges itself
   (`accept_pr.py:372`, `ops.merge`). In `test` acceptance mode **without merge** is used:
   review on the current head → wait for checks → final state "open PR, verified head, URL",
   recorded in the log. A subsequent `dfl run` on this state does not perform a merge.
   `accept-pr` in `strict` is not changed.
4. **Without authoring sandbox**: `sandbox-exec`, `admitted.toml`, keychain probes are not
   required; claude runs as a regular user process.
5. **Without target whitelist**: target — the colleague's current repo (`origin` of the current
   directory). Mechanism (implementer's decision, question #6): `spec_loop` core is not rewritten
   for "any directory"; `dfl run` registers the current repo in a user target list
   (alongside the config), which `spec_loop` reads in `test` after the manifest and
   `acceptance-targets`. The clone path is taken from the record, not from `WORKSPACE_ROOT/<repo>`.
6. Edge-check and terminal review — remain (this is quality, not protection), harness `claude`.
7. **Review as comments, not approve** (implementer's decision, reviewer question #1):
   GitHub does not let an account approve its own PR, and in `test` author and reviewer are one
   account. Therefore edge-check, `review-pr.sh`, `attest-vendor.sh` in `test` publish verdicts
   as comments, and `state == "APPROVED"` checks (`act_decision.py`, `act_premerge_core.py`,
   runner) in `test` do not apply.
   **Positive result is required (review f9cd546, R5):** only the approval *transport* is
   disabled, not the *quality verdict*. Automatic acceptance of an artifact
   (a concept distinct from the verdict) is allowed only on a positive review/edge-check verdict
   **on the current head**, recorded in the log (head + fingerprint). `request_changes`,
   tool error, timeout or missing result — stop with named cause, not success.
   After a fix — new verdict on a new head; on `resume` on the same head the recorded
   verdict is used, without a repeated paid call. `act_decision._act` (human act)
   in `test` is replaced by a named skip "human act not required (test)", without
   a fake human approve proof.
   The target repo must not require review in **target branch** rules (ruleset and protection):
   `dfl init-repo` checks this; incomplete rules reading (403/404/truncation) — not "no rules",
   but rejection with explanation; does not change another's protection.
8. **Actor classification does not apply** (implementer's decision, question #2): one account
   cannot simultaneously be "human" and "agent" in steward's closed allowlist
   (`steward/src/steward/gatecheck/approval.py`). In `test` gates deciding by actor class
   (who merged: human/agent, `agent_merge_allowed`) do not apply — **explicitly named skip**
   in output and log, without fake independent human approve proof; steward content gates remain.
   Steward receives the mode concept only if necessary — the builder first looks for a path
   without a PR in steward.

9. **Claude in all roles** (review f9cd546): authoring, edge-check, terminal review
   (`review-pr.sh` by default takes codex, `:222`), review kit in target repo
   (`REVIEW_HARNESS=claude`) and spec-runner (`claude_command`) — all take harness from
   `[harness]` config; installation and `init-repo` write corresponding settings. One
   Claude subscription, codex not needed.

Unchanged in `test`: interview, brief, node authoring, steward content gates, spec-runner.

### 5.4. Authoring sandbox in `strict`

**Unchanged** (implementer's decision after reviewer question #3: goal 5 — same
`strict` guarantees). `admitted.toml` and `make sandbox-admit` with admission record merge remain
as is; sandbox is only absent in `test`. Incidentally: the owner's claude has been updated to 2.1.319 —
a regular `make sandbox-admit` is needed (not part of this work, but without it the owner's run to
verify stage 2 will stall).

### 5.5. Easy installation

`install.sh` in devtools (run: no `curl ... | sh` needed — clone devtools and run the
script). Without sudo. Steps:
1. Check: macOS, `git`, `gh` (logged in), `uv`, `claude` (logged in).
2. Clone to `~/darkfactory/` (or `--root`) a **closed list** of repos at
   **pinned commits** from a component file in devtools (e.g.
   `lite/components.toml`: repo → SHA). Minimum per reconnaissance: devtools, discovery,
   spec-runner, disputatio, steward (review kit); exact list the builder derives from
   the layout in §4 and fixes in the file — "and others" is not allowed. All repos are public.
3. `uv sync` in each; `spec-runner` — on `PATH` (via `uv tool install` or wrapper).
4. Ask for GitHub login (hint — `gh api user`), write `config.toml` with
   `mode = "test"`, `human = agent = <login>`, `workspace.root`.
5. Install one launch command (name — up to builder, e.g. `dfl`) in `~/.local/bin`.

Repeated run moves clones to the pinned commits of the current component set and does not
overwrite the config. It **rejects** if a clone has local changes or a non-standard branch,
and if there is an active run (log not in a final state) — components are not updated mid-run.

### 5.6. Target repo preparation

Command (`dfl init-repo`) opens a PR in the colleague's repo with what the pipeline needs (§4,
"Target repo"): `profiles/team-exp.yaml` and neighbors from a template, steward review kit
(pinned copy from the component set), `spec-runner.config.yaml` with Claude; creates labels.
Existing files at the same paths are not overwritten: rejection with conflict list.
**This PR is merged by the colleague** (implementer's decision, review f9cd546): regular `accept-pr`
rejects on `scripts/review/` changes (`accept_pr.py:85`), and relaxing the common guard
for templates is not worth it. This is a one-time repo setup, not a pipeline stop.

### 5.7. Launch

`dfl run` in the directory of their repo — wrapper over `make spec-loop ... --need --frame customer`
→ terminal interview → `brief-propose` → **waiting for the colleague to merge the brief** (single
stop) → `brief-approve` → engineer run → waves → tasks → `spec-runner run` → PR with code.

Customer → engineer transition (review f9cd546): today the engineer run requires a signed
customer brief and an approval-PR number (`spec_loop.py:395`). Brief merge by the colleague is the
single human approval; `dfl run` after it performs `brief-approve` itself and launches the engineer
run with these values. If the engineer frame asks questions, the colleague answers them in the same
terminal session as a continuation of the interview; their result is accepted automatically, there is
no second approval. The builder verifies in code that the engineer route does not introduce a hidden
second approval.
`dfl status` — where the run is and what it is waiting for. Resume after a break — `dfl run` again
(idempotent by run log).

### 5.8. Authority-root guard bypass for this work (D7)

`merge-pr.sh` receives a named bypass flag for guard 4 (authority-root), e.g.
`--authority-override '<reason>'`; the reason is written to the log and PR comment, like
`--budget-override`. Restrictions (implementer's decision): only guard 4; candidate §I12,
`human-merge-required` and harness-path guards are not bypassed; the flag is accepted only by the
operator manually, `Ops.merge` and runner do not pass it. **With the flag `merge-pr.sh` itself checks
`_HARNESS_PREFIXES`** (review f9cd546, R2): today this check lives only in `accept-pr`
(`accept_pr.py:286`), and guard 4 only looks at authority-root (`merge-pr.sh:642`); without it
a direct call with the flag would bypass D10.

The first PR introducing the flag itself touches authority-root (`merge-pr.sh`) and is not
passed by the guard — **it is merged by the owner with one click**; all subsequent work PRs are
merged by the agent with the flag.

**Owner's decisions on the flag (07.11, after builder verification):**
- flag **only for this work**: the last work PR removes it (D9);
- the harness-path guard (`_HARNESS_PREFIXES`, including `merge-pr.sh` itself, the
  `human-merge.sh` chain) is **not bypassed** by the flag — such PRs **are merged by the owner**
  (D10). The plan groups harness edits so there are as few such PRs as possible.

**Config loader — under authority-root and in harness chain** (§5.1; implementer recommendation
+ review f9cd546 R2): its PR is merged by the owner — both within this work and after.
The bypass flag, therefore, is only needed for authority-root paths outside the harness (contracts,
`acceptance_provenance.py`, `policy_sources.py`, etc.).

## 6. Limitations

- Polyrepo: edits in discovery, steward (actor copy), spec-runner — PRs in their repos (boundary
  rule); devtools does not edit neighbors. Merge — agent (D7).
- Authority-root path edits in devtools and `df/` are not touched, except those listed in §4.
- Owner's `strict` mode — regression is unacceptable: existing tests are green; owner's config
  is written before the code switches (otherwise their pipeline will stall on "no config").
- Paid review budget — as in devtools CLAUDE.md (1 full + 1 targeted per PR).

## 7. Stages (implementer's proposal)

1. PR-0 (merged by owner): bypass flag in `merge-pr.sh` (§5.8).
2. Config loader + owner config + `strict` reads values from config (devtools),
   then discovery. Verification: owner run on `spec-loop-sandbox` is unchanged.
3. `test` mode (5.3): acceptance without merge, quality verdict in log, Claude in all roles.
4. `install.sh`, `dfl init-repo`, `dfl run` (5.5–5.7).
5. README "DarkFactory for colleagues" (explicit: sandbox in `strict`, not in `test`);
   trial run on a clean macOS user (same GitHub account) through to open PR with
   code — without new accounts. Before strict regression check the owner updates
   claude admission (`make sandbox-admit`).
6. Last PR: remove bypass flag (D9).

PR split accounts for D10: everything in the harness chain (loader, `merge-pr.sh`/`human-merge.sh`
edits) is collected in as few PRs as possible, merged by the owner.

## 8. Left for the builder

Exact key and command names; where the loader lives in discovery; fate of `source.env`;
mechanics of automatic candidate-PR merge in `test` (via `human-merge.sh` with profile from
config or directly from runner); exact template composition for `init-repo`; how the wrapper
finds `workspace.root`; exact component list.
