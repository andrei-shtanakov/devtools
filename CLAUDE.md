# CLAUDE.md — devtools (home of the fleet agent)

## Role

`devtools/` is the home of the **fleet agent**: the single control point of the
polyrepo workspace (ATP ecosystem). The agent observes repository fleet state and
**acts only indirectly** — through PRs to other repos and `tasks.md` specs for
spec-runner.

Role boundaries (do not duplicate):

- **dispatcher** — read-only dashboard of runtime artifacts; *observes*.
- **Robin (robin-runtime)** — answers KB questions; *explains*.
- **steward** — gates specs; *validates*.
- **fleet agent (here)** — aggregates fleet state and plans actions; *manages*.

## Invariants (constitution)

1. **READ-ONLY to neighboring repos.** No direct writes/commits to other workspace
   repositories. Changes go only through PRs (branch → PR → review).
2. **Two sensors — by design, not duplication.** Current fleet state
   (branches, ahead/behind, dirty, PRs/issues/alerts) — `github-checker snapshot`
   (see `../github-checker/README.md`, headless mode). Delta over a period
   ("what changed since X") — `recent_changes.py` (stdlib-only: usable as a
   tool for Robin without pydantic dependency). Do not merge or "deduplicate".
   repos.sh — an interactive wrapper for humans, not a data source for reports.
3. **Memory — prograph-vault.** Fleet-check reports are intended for
   `../prograph-vault/derived/fleet/` and delivered via PR. Registration
   of the writer in the vault's constitution — via a separate ADR (until it is
   accepted, PRs should be flagged to the maintainer).
4. **Planning — via specs.** The agent drafts ecosystem development tasks as
   `tasks.md` specs for spec-runner in the owning repo, not executing them itself.
   Template — `templates/tasks-spec-template.md`, process — skill
   `skills/spec-bridge/` (managed-spec, status: draft; approve — human).
5. Reports always include `host` — whose local clones they describe
   (ahead/behind/dirty — state of a specific machine).

## Tools

| Tool | Purpose |
|---|---|
| `repos.sh` | interactive: status / fetch / pull / dirty / bootstrap / exec |
| `Makefile` | aliases, including `make snapshot`, `make fleet-report`, `make morning` |
| `fleet_report.py` | snapshot-JSON → markdown report for vault `derived/fleet/` |
| `recent_changes.py` | temporal sensor: commits + uncommitted changes since X (`make today`) |
| `salvage_scan.py` | fleet salvage scan (`make salvage`): orphan worktrees, branches without PR, unpushed default, stale locks; empty result is silent, deliberate exceptions marked `[waived]` (devtools#67) |
| `fleet_config_policy.py` | fleet policy sensor for spec-runner config (`make config-policy`): SSOT — `contracts/fleet-config-policy/v1/policy.toml` (first key — `harness_guard: strict`, owner decision 2026-10-04); config is found as spec-runner finds it (root, then legacy `spec/executor.config.yaml`, wrapper `executor:`), read from `origin/<default>` (remote refs only, no fallback to HEAD; unresolvable — `unreadable`); no key — spec-runner default; no config but `spec/*tasks*.md` exists — `unconfigured`; Maestro mode — value from `project.yaml` (`spec_runner.extra_executor_config.executor`); "protected" only when spec-runner version from `uv.lock` ≥ `protected_since` from contract (empty — no fixes released, no one is protected); empty output = all compliant and proven, exit 1 — deviations, 3 — values compliant, protection not confirmed. Read-only: the repo owner fixes it |
| `r16_runner.py` | weekly freshness check of KB statements (R16, devtools#382): `kb_freshness.py --target published` audit over workspace clones, receipt per contract `contracts/r16-receipt/v1/`, issue `kb-freshness` in prograph-vault from ai-prosto. Runs on VPS (`deploy/r16/`), not locally; roots — `--workspace/--state-dir/--gh-config-dir/--host-label` or `R16_*`, cycle zone `Asia/Tbilisi` fixed |
| `spec_run_preflight.py` | preflight before spec-runner run in a neighbor (`make preflight ARGS='--repo <r>'`): config-by-reference, insteadOf https, prefix-free state-DB, live-smoke environment as in CI (retrospective 2026-09-02, lessons 4–5 devtools#110) |
| `check-contract-drift.sh` | drift of vendored contracts |
| `check-agent-id-conformance.py` | ADR-ECO-003 invariants |
| `check-catalog-fixtures.py` | owner-QA of SSOT conformance-fixtures set for catalog (`contracts/catalog-conformance-fixtures/v1/`): reference V1–V7 + manifest |
| `check-plan-fields.py` | cross-repo `@blocked_by` graph — catches an item waiting on something already shipped (failure mode R-03) |
| `check-arch-evidence-freshness.py` | drift of vendored prograph schemas from steward + freshness of evidence WS-005; `--read` — overdue ⇒ unknown |
| `merge-pr.sh` | the only permitted path for agent merge (ADR-ECO-011) — as a rule and defense-in-depth, not a security boundary: deliberate bypass via direct merge-API is not prevented, the real boundary is only on the forge side (devtools#184); also used for `accept-pr` and S7 runner via `Ops.merge`; the script itself and its SSOT `contracts/approval-branches/` are harness paths (`_HARNESS_PREFIXES`): a PR that touches them is not reviewed or merged by the agent, otherwise the circuit would run its own guard from the reviewed tree. PR from a fork with `--delete-branch` — refuse before merge (fork branch lives in another repo); fourth categorical refusal — diff touching authority-root paths (list — SSOT `contracts/authority-root/v1/paths.env`, also read by `accept_pr` and runner): verifies `ai-prosto` profile, refuses on candidate-branches of approval request §I12 and on label `human-merge-required` (finalize-form from ADR-ECO-011 D5 is not a refusal: merged by `--approve-node` pinned to its own envelope), merges directly via `PUT /pulls/{n}/merge` with head pin `sha=` (not `gh pr merge` — design decision 2026-08-30 §8: that refuses itself on `BLOCKED`, without checking actor bypass); `--expect-head`/`--expect-base` — caller pins, base without `--expect-base` is NOT verified and this is stated explicitly; strategies — closed allowlist `--squash\|--merge\|--rebase` (+`--delete-branch`), no free passthrough. Approval branch forms are read from `contracts/approval-branches/v1/patterns.env` — the same file from which `governance/approval_branches.py` constructs them |
| `human-merge.sh` | trigger for HUMAN merge by command (ADR-ECO-011 D6): for `brief/*` branches (brief-PR, spec need-stage §11.3 p.6) first `governance/brief_merge_check.py` checks the approval request by head SHA (request from content, not body/labels; policy pin == current), merge — with pin on same head; the checker runs with human operator privileges, so it, its entire import chain and `pyproject.toml`/`uv.lock` — are under authority-root and harness guard, run as — `uv run --frozen --exact --no-config --no-env-file python -I` in its own environment (review #573; chain verified by `tests/harness_trust.py`, unrecognized run form — test refusal); merge from operator profile (`HUMAN_GH_CONFIG_DIR`, otherwise `[accounts]` from DarkFactory config `$XDG_CONFIG_HOME/darkfactory/config.toml`), agent profile — refusal; login verified against `approval-policy` (strict: coordinates — SSOT `contracts/approval-policy-source/v1/source.env`, `[policy]` config must match it, otherwise refusal; test: no policy repo, `[policy]` is not used or verified, approver = `accounts.human`) against pin from body of candidate-PR. **Does not bypass branch protection** — no `--admin` and there won't be (devtools#277, owner decision 2026-09-23): under a ruleset with required review, merge will only succeed if the PR has a review. In wave mode (the only mode since 2026-09-23) there is always one — the candidate carries an approving edge-check review, and in two live acceptances `--admin` was never needed; the old path where the candidate had no review has been removed from execution by the same decision. The command is not called "the only way to perform an act" — that would be a promise the circuit cannot keep |
| `review-pr.sh` | terminal review run of a PR via the target repo's review-kit + publishing the verdict as a PR review from the agent account (profile and login — env `REVIEW_GH_CONFIG_DIR`/`REVIEW_LOGIN`, otherwise `[accounts]` from DarkFactory config `$XDG_CONFIG_HOME/darkfactory/config.toml`); reviewer harness is configurable: `--harness claude\|codex` / env / `~/.config/ai-prosto/harness.env` (machine/subscription property, hardcoded default codex); in `mode = "test"` DarkFactory config harness and model — from `[harness]` (flag > env `REVIEW_HARNESS`/`REVIEW_MODEL` > config), `harness.env` is not read, verdict header carries the string "reviewer from [harness] config (test mode)" (unless external `REVIEW_CMD` intercepted the reviewer); in `test` one account — author and reviewer, GitHub does not allow approving your own PR, so verdict and scope-attestation are published with `--comment`, verdict marker gets field ` verdict=approve\|request-changes`, and readers (inheritance, stop rule, prose guard, `--targeted` base) accept such COMMENTED agent review only in `test` — in `strict` the marker is byte-for-byte the old one and COMMENTED is not a verdict; to the fresh kit (`local.sh --print-review-cmd`, steward @ a2d7e71) the harness goes via env `REVIEW_HARNESS`/`REVIEW_MODEL`, reviewer string taken from kit (`harness-claude --model …`); kit copy without harness layer can only do codex (`REVIEW_CMD` as before), claude on it — refusal "re-vendor the kit" (shim `scripts/harness/claude-review` removed with wave devtools#228, step 2 devtools#222); `--dry-run` — show, don't post; opt-in `--dry-run --write-verdict <file>` → `--use-verdict <file>` transfers the same verified result without a second reviewer call only on exact `head + fp`. Kit diff limits (defaults from `build-prompt.sh`: 400000 bytes / 30 files) raised explicitly: `--max-diff-bytes N`/`--max-diff-files N` (flag > env `REVIEW_MAX_DIFF_BYTES`/`REVIEW_MAX_DIFF_FILES`); one set goes to both kit calls (fingerprint and full run), the fact of raising is printed in the verdict header; S6 runner gets limits from env of `make behaviour-run` call (`RealOps.review` without parameters). Literal marker `codex-terminal-review` — name of the protocol, NOT the binary: do not rename |
| `attest-vendor.sh` | deterministic attestation of vendor-copy integrity of review-kit on a wave PR re-vendor (owner decision 2026-09-19) — publishes `--approve` from `ai-prosto` (same profile as `review-pr.sh`), formally closing the approving review requirement where there is no and should be no substantive review: the subject is a byte-for-byte copy of kit files from upstream. PR head materialization and publication profile — same mechanism as `review-pr.sh` (service ref `refs/attest/pr-<N>`, own, + temporary detached worktree, the target repo's working tree is not touched). No fact that determines the outcome comes from the reviewed PR tree: `# SOURCE: steward @ <sha>` from `scripts/review/PIN` of the head (abbreviated SHA — format actually used in the fleet — resolved to a single commit `git rev-parse --verify` against trusted `../steward`, Git itself will refuse on ambiguous prefix and non-existent commit) — only a sanity check of provenance (must exist and be an ancestor of `origin/master` steward), not a comparison anchor. Both PIN completeness (`checksum.sh`, EXTRACTED from the CURRENT upstream, not from the PR tree — otherwise a PR narrowing its own copy of the checker would pass green), and byte/mode comparison (via git objects `ls-tree`: mode + blob-oid, not via checkout) go against the CURRENT `origin/master` steward, not against the commit named in PIN — so rollback to an old but valid commit is closed on substance (old bytes won't match today's upstream), while a PR that didn't change the kit remains valid regardless of any external movement in steward master; side effect: while the re-vendor wave is in flight, an actual change to the kit in steward makes the open wave PRs invalid until re-run. The PR range (`base`..head) must entirely lie within the kit's composition — a foreign path refuses with code 3. A delivered `CHANGES_REQUESTED` from `ai-prosto` is not silenced by a synthetic approve; repeat on the same head is idempotent (dedup by own marker). The body states an honest count — N present out of M upstream members (M — from `required_kit_default` of the upstream `checksum.sh`), a legally absent transitional member (`?path`, two-step re-vendor of kit composition) is named explicitly, not dissolved in "all matched"; only the agent's own computed text goes into the body (output of foreign, even upstream, code — to stderr only), the guard before publication refuses an extra `<!--` sequence. Marker — own (`ai-prosto-vendor-attestation`), without substring `<!-- codex-terminal-review `. **Only a PR consisting EXACTLY of kit members and its PIN is attested**: a PR carrying something else (e.g., `.github/codex/review-prompt.md` — repo data, intentionally outside the inventory) gets refusal with code 3 and remains subject to normal review. Exit codes: 0 — clean (or `--dry-run`, or dedup), 2 — configuration/arguments/PR state/publication/unestablished fact, 3 — verification failed (upstream not ancestor of trusted branch, PR touches paths outside kit, divergence from current upstream, red `checksum.sh`), 4 — head moved between verification and publication |
| `governance/criteria_close.py` | closing a DarkFactory workstream by bundle oracle (`make criteria-close ARGS='--run <id> [--product-sha <sha>]'`, spec `docs/superpowers/specs/2026-09-28-bundle-criteria-oracle-design.md`): after task execution — `spec-runner verify --criteria` (contract `criteria-closure/v1` vendored @ spec-runner v4.5.0; oracle applicable with spec-runner ≥ 4.5.0 installed, below — `not-applicable: spec-runner-version`), devtools verifies the response against its own bytes, file `90-acceptance-closure.md` via agent PR from a temporary worktree from `origin/<base>`; bundle read by pin, product — only clean checkout exactly on `product_sha`; no stop bypass flag. Slice 2a (spec §7.2a): closing `traced` — proposal (`status: proposed`, policy snapshot, own commit on `…-proposal` branch); PR with human criteria (`human_criteria` per graph) — label `human-merge-required`, human merges from snapshot (exit 4 — waiting); acceptance is advanced by `_advance` per forge facts: predicate §3.5, stamp-PR `status: accepted`; exits 0/2/4/5/6; incomplete closure from slice 1 migrates to proposal without re-measurement. Gate `[x]` on `traced` checks stamp provenance (`acceptance_provenance`: act linked to closure; policy by SSOT pin; graph by pin) — requires git history and forge reads. `charter_guard` — charter of scheme 2 (`code`, `plan_item`): code registry — the charters themselves (cannot be deleted/moved, collision — later-merged violator). `closure_gate` — `[x]` of a plan item on `traced` requires a stamp proven by `acceptance_provenance` (not just a non-`blocked` closure file, as in slice 1); n/a dictionary is supported for `closed` as well; `plan_item` is immutable — enforced by `charter_guard` |
| `.claude/skills/fleet-check` | skill for periodic fleet check |
| `skills/spec-bridge` | skill: finding/cluster → tasks.md spec via PR to owning repo |
| `edge_check.py` | semantic check of a bundle node against its basis (`make edge-check ARGS='--edge <id> --bundle <dir> --subject <p> --basis <role>=<p>'`): input is declared and passed in the request, reviewer without tools in an empty directory, result carries computed hashes of all input and rule identity. Rules directory — `contracts/edge-check/v1/`. Slice 1 of plan `2026-09-21-edge-check-v1.md`; bundle coordinator and publication — slices 2 and 3 |
| `governance/author_launch.py` | author agent sandbox (devtools#469 p.2, design `docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md`, acceptance `docs/evidence/2026-10-12-author-sandbox-live-acceptance.md`): **the only boundary** for launching the author agent (`RealOps.author`, `RealOps.author_disp`). **Sandbox with limited guarantees, not full agent isolation** (§17). claude runs under `sandbox-exec`: writes only to a fresh call directory `$XDG_STATE_HOME/devtools/agent-calls/<run>/<call>/` (default `~/.local/state/devtools/agent-calls`), node file is transferred to bundle by the runner; `~/.config/{review,gh,ai-prosto}`, `~/.ssh` and keychain are not readable by the agent; call transcript (stream-json) is written by the runner to `out/governance-runs/<run>/author-transcripts/` — do not publish to evidence. **Machine requirements:** macOS, `/usr/bin/sandbox-exec`, runner not in sandbox, keychain item `devtools-author-claude-oauth`, claude executable admitted by `(realpath, sha256, macOS, profile template)` in `contracts/author-sandbox/v1/admitted.toml` (`make sandbox-admit` — operator; admission record merged by human; auto-update of claude = re-admission required), `AUTHOR_HARNESS=claude` explicitly (hardcoded default — codex). **Refusal — only at the authoring boundary**, before a paid call: not macOS (VPS — no authoring), no `sandbox-exec`, nested sandbox, harness not admitted, probe §15 failed, run with `author_backend=disp` (`--author-backend disp`), harness is not claude — "harness `<name>` not supported by authoring sandbox v1; claude is supported"; no flag to run without sandbox. **The only fixed exception — `mode = "test"`** (accepted only from canonical config `<pw_dir>/.config/darkfactory/config.toml`): the author runs as a normal user `claude` process — without `sandbox-exec`, admission and keychain token, with `--safe-mode` (plugins, hooks, operator CLAUDE.md and skills disabled, devtools#736), — but still via `launch_author` (call directory, transcript, single file transfer). Common pipeline inputs (`start`, `resume`, `reopen`, `advance`) only validate config correctness, operations without agent launch work; codex review and interactive work are not restricted. **Not restricted** (§17): reading other secrets, network, GitHub API via found tokens, the agent's model token, descendants that outlive the call, agents outside the wrapper (disp, discovery, edge-check reviewer, `ops.review`, spec-runner executors). **Guarantee boundary (Q2, §19 p.3):** protection is against the author agent during the call and its descendants; delegation invariant and list of process spawn locations (`contracts/author-sandbox/v1/spawn-sites.toml`) protect against direct and accidental bypass, **not** against a deliberately malicious PR changing unprotected runner code — residual risk of PR review. Protected chain (`governance/{safe_io,sandbox,author_launch}`, their tests, `contracts/author-sandbox/`) — under authority-root, human merge only. Live v1 acceptance passed 2026-10-12/13 (external target and devtools itself); quality comparison with unsandboxed call — one case (n=1), not a general equivalence |
| `selfcheck/` | self-diagnostics (`make selfcheck`): static probes (ruff, pyrefly, vulture, deptry, radon, shellcheck, actionlint, zizmor, jscpd, semgrep) + own (usage graph, ast-duplicates, cli-overlap, LLM-calls); report `out/selfcheck/<run_id>/report.{json,md}`, advisory only. `ARGS=--fleet` (S2) reads all repos from the manifest and the umbrella workspace as liveness evidence: `fleet` edges, mentions (P5), fleet canary, `confirmed` only when `fleet = complete` (run `./repos.sh pull` first); role `vendored-in` — from `PIN`/`PINNED*`/`# VENDORED:` declarations. `ARGS=--all` (S3) — all manifest repos in one run: format-E vendor declarations ("entire directory"), `llm-sites` by launch-call build location, cross-repo ast-duplicates without vendor groups, cargo-machete for Rust; live acceptance — on master with clean tree. `ARGS=--judge` (S5) — toolless judge over `llm-replaceable`/`duplicate` candidates: cap `--judge-max` (100) in normative order, verdict cache `out/selfcheck/judge-cache.json` (each run goes deeper), status — `judge` row in probes table; model `--judge-model`. Probe `lint-coverage` (§12) — repo language without linter in CI (statically, workflows + one level of `make`/`npm run`/`just`/pre-commit); gap with owner issue suppressed by `[[allow]]` on id; report.md header names the return-to-S4 condition (open rust/elixir/ts gap). Spec `docs/superpowers/specs/2026-09-25-selfcheck-design.md`; probes that execute target code — separate spec S4 (deferred 2026-09-28) |
| `conductor/` | fleet orchestrator agent (spec `docs/superpowers/specs/2026-09-29-conductor-design.md`). Slice 0 — advisor: `make conductor ARGS=status\|"why <node>"\|"plan --level N"\|run\|"record <dir>"`; reads TODO/roadmap/epics from `origin/<default>` and GitHub, builds graph `depends_on/accepted_as/implements/mentions`, ranks by `roadmap.toml` of umbrella, writes `conductor-snapshot/v1` snapshot to `out/conductor/`. Does not write to fleet; VPS timer — `deploy/conductor/` |
| `df/` | DarkFactory installer, stage 1 (spec `docs/superpowers/specs/2026-10-13-df-installer-design.md`, plan `docs/superpowers/plans/2026-10-16-df-installer-stage1.md`): command `darkfactory` (not `df` — name taken by the standard OS command) installs a profile release from the umbrella manifest — `df-build` builder account, build under its authority, root-copy acceptance to `/opt/df/releases/<id>`, verification, activation; administrative Python and command code are separate from the release; `models`. First install and restore — `sudo <python ≥ 3.12> -I -B -S <checkout>/df/bootstrap.py init …` (README "DarkFactory Installation: Stage 1"; argv README verifies `tests/df/test_cli.py`); approved CLIs — root paths only (§3.10); do not run release Python as root. Root-acceptance — only in CI `df-stage1` on disposable runners (evidence `docs/evidence/2026-10-26-df-stage1-acceptance.md`), root tests skipped locally. `df/`, `tests/df/` — authority-root, human merge only. Live `core` install per umbrella manifest (`be2c76f`) — in CI `df-stage1`: root-world `<R>` (`tests/df/test_acceptance_root_live.py`) and `/` layout from README command (`tests/df/live_install.py`), both verify that pre-check closure holds in the administrative tree; evidence §9 (`@id:df-installer-stage1-live`) — on the previous `080f15e`, repin to `be2c76f` verified in `df-stage1` runs 41807376276 and 41813353150 (PR #691, record — TODO `df-core-repin-precheck`). Stage 2a (plan `docs/superpowers/plans/2026-10-26-df-installer-stage2a.md`; README "DarkFactory Installation: Stage 2"): roles `df-exec`/`df-review`/`df-publisher` and sudoers (`roles setup`), GitHub credentials (`setup-agent`), human entry points `darkfactory launch`/`run` (direct `sudo …/libexec` is not supported), publisher without merge execution; root-acceptance §4.5 — job `stage2a` in `df-stage1`; GitHub strings — live stand `df-stage2-live.yml` (only `workflow_dispatch` by owner on `master`, environment `df-stage2-live`; scenario `tests/df/live_stand.py`, regular tests do not read `DF_STAND_*` and do not use the network), evidence `docs/evidence/2026-10-30-df-stage2a-acceptance.md` |

## Agent quick start

```bash
make snapshot        # full JSON of fleet state (git + GitHub, if gh is ready)
make fleet-report    # markdown report to stdout
make morning         # daily ritual: fetch + status
```

## Incoming requests (inbox)

At the start of work, check incoming: `gh issue list --label inbox --state open`.
An issue with label `inbox` is a request from a neighboring repo, **not yet** a plan item.
Accept = create an item in `TODO.md` with the specified `slug:`; accepted under a different
name — update `slug:` in the issue body.
Decline = `gh issue close --reason "not planned"`.
If work is needed in a neighboring repo — do not edit it: file an issue there
(`slug:` + `from:` + prose). Rule: ADR-ECO-006 — canon in `ecosystem-kb`
(directory `prograph-vault/` in the workspace root),
`authored/decisions/2026-07-28-adr-eco-006-cross-repo-issue-inbox.md`.

Outgoing wait — the second half of the same ritual: "waiting on a neighbor" exists
**only** as a `TODO.md` checkbox with `@blocked_by:todo://<repo>/<id>` (transitional —
`<repo>#<number>`); session memory, notes and handoff-docs — just mirrors. Finding
PF-BLOCKER-STALE for this repo = "wait delivered — act or update the tag".
Rule (SSOT): `../prograph-vault/authored/rules/cross-repo-waits.md`.

## Repo scope & boundaries

- **This repo:** `devtools` — git root `all_ai_orchestrators/devtools/`, remote `git@github.com:andrei-shtanakov/devtools.git`.
- **Neighbors (READ-ONLY reference):** all other workspace subprojects — do not edit their
  code. Fleet composition — `ai-orchestrators-workspace/workspace-manifest.toml`
  (SSOT); do not maintain handwritten neighbor lists in CLAUDE.md — they drift.
- **Canonical repo name = directory name after a plain `git clone`** (`maestro`, `libretto`).
- Need to change something at a neighbor → **stop**: record handoff in `../prograph-vault/authored/notes/`
  (cross-project) or `../_cowork_output/` (draft), do not touch their files.
- Cross-repo contracts — **vendor a pinned copy inside**, do not reference outward.
- Full rule (SSOT): `../prograph-vault/authored/rules/repo-boundaries.md`.

## Git workflow (repo has a remote)

- Branch `<type>/<slug>` → push → `gh pr create`. **Direct commits to `master`
  are forbidden**, as is local branch merge into `master` bypassing a PR.
- **PR review — terminal run from ai-prosto** (default since 2026-08-28).
  Standard flow — **one** paid call per round:
  `sh review-pr.sh <repo> <pr> --dry-run --write-verdict <file>`, then
  `sh review-pr.sh <repo> <pr> --use-verdict <file>` — publication transfers
  the already obtained verdict without calling the model. The old pair "`--dry-run`, then
  without `--dry-run`" is no longer standard: it pays twice per round and
  burns the entire budget (below) on the first review. `--use-verdict` transfers
  the result only on exact `head` + `fp`. Address findings as usual: valid — fix-commit,
  invalid — respond with rationale, do not apply blindly. CI gate
  codex-review REMOVED fleet-wide (owner decision 2026-08-31: paid API
  on top of Actions limit); label `codex-review` no longer used — review
  only via terminal run. **Do not request Copilot by default** —
  only on explicit owner request. SSOT: `../prograph-vault/authored/rules/git-workflow.md`.
  **What terminal review checks** (owner decision 2026-09-15, devtools#223,
  spec `docs/superpowers/specs/2026-09-15-merge-base-live-tip-design.md` §2):
  patch from merge-base — diff `merge-base(base, head)..head` and context from merge-base;
  only `linguist-generated` declarations are read from the base tip. It **does not
  guarantee** semantic correctness of the merge result with a base that advanced
  after branching: that class — CI and tests zone, merge-result review
  (D4) is not introduced until the first observed defect of that class.
- **Paid run budget: 1 full review + 1 targeted recheck**
  (owner decision 2026-09-18). A round — an actual model call; fingerprint
  and `--use-verdict` don't pay and are not budget-limited — hence the standard flow
  above costs one round, not two. A completed verdict is charged: tool failure
  (kit 2/3) does not consume budget. A new round is opened
  ONLY by a blocking finding (`blocker`/`major` + `confidence: high` +
  evidence) or a deterministic check failure. `minor`, `nit`,
  `confidence: medium/low` and prose edits **do not open** a new round: fix
  without a re-review or record as debt. This **is verified mechanically,
  not on trust**: there is no need to classify findings yourself — the threshold has already
  been counted by `apply-threshold.sh`, and its decision is delivered to the PR as the state
  of the last ai-prosto review. A round after a **published** approve
  from `review-pr.sh` does not open; source — the PR itself, not the local log:
  the log debits a round even when the verdict never reached the PR (dry-run without
  publication, "head moved"), and on another machine the log is empty. Consequence to know:
  a new head after approve does not by itself give a round — limit is per PR, and
  the decision "whether to review new code again" is made by the owner.
  Targeted recheck — `review-pr.sh … --targeted` (devtools#260): diff base is not
  `origin/<base>` but the last reviewed head from the strict marker of the last
  ai-prosto verdict, i.e. only fix-commits are reviewed.
  **The trust boundary does NOT narrow**: kit receives
  `--trusted-base origin/<base>`, because from its base it takes not only the
  diff, but also the `.gitattributes` `linguist-generated` declaration and curated
  context — the previous head sits on the PR branch, and generated declared there
  would hide fix-commits from the model (steward#181). Kit without `--trusted-base` —
  refusal, not narrowing: the wrapper detects support with a grep-probe, like `--fingerprint-only`.
  The fingerprint is computed over the same narrowed range, so a targeted verdict
  will not inherit as a full one, and the verdict body names the narrowing:
  it does NOT replace a full review of the current head.
  Fail-closed refusals before kit call: no marker · range empty by
  CONTENT (heads can differ with identical tree —
  `--allow-empty`, commit with its own revert) · previous head unavailable
  locally or not an ancestor of current — the last two have different messages.
  The review scope is classified by the same narrowed range; if there is no code in it,
  the run refuses and does NOT publish a scope-attestation: that would claim about the
  whole PR what is only true about its tail.
  Budget barrier and stop rule in targeted mode are executed in the prose branch too —
  it exits zero, and without that `--targeted` after approve would pass without
  `--budget-override`. But NOT earlier: upstream lie the fingerprint and
  `--use-verdict`, which don't call the model and are not budget-limited, and the barrier
  before them would break the standard two-phase flow — verdict is paid for, but publication
  hits code 6. For a regular run the placement is the same, after the fp-block: the prose
  branch fires there only when the entire PR is prose.
  Rule canon (SSOT): `../prograph-vault/authored/rules/git-workflow.md`,
  section "Stop rule"; execution — here (devtools#256). "A verdict clean of any comments"
  is not a merge condition — the acceptance condition is green
  required gates and no blocking findings. Budget exhausted →
  `review-pr.sh` refuses (fail-closed) with **code 6** — separate from 2
  (configuration/tool) and shared with stop rule: both barrier refusals are fixed
  by the same owner decision, and the circuit must call that stop by its proper name,
  not "tool didn't work" (devtools#258; under code 2 S6
  posted a false cause in the PR). But the circuit also may not state one of the two causes as fact:
  stop rule fires BEFORE accessing the log, so code 6 arrives even when the
  budget is unexhausted, and `Ops.review` returns only the code. Hence the PR comment lists
  both causes and refers to stderr of a manual run for the precise one. The automated circuit
  does **not bypass** the budget:
  `Ops.review` accepts no flags (`review_fresh` removed 2026-09-30, selfcheck TASK-001) — owner
  decision is made by a human, manually. Override — with a named reason
  (`--budget-override '<reason>'`), it goes into the log
  and into the header of the published verdict. The barrier is a rule and defense-in-depth,
  not a security boundary: a direct kit call it does not prevent, but makes
  overspend deliberate and visible. Why a barrier rather than prose: on
  spec-runner#526 the threshold was never violated — each of nine rounds
  was opened by a real blocking finding — while the same prose rule in that same session
  was bypassed twice by the agent with a plausible-sounding argument.
- **Prose is not given to the model reviewer** (owner decision 2026-09-18):
  a PR whose all paths are classified as prose
  (`contracts/review-scope/v1/prose-paths.env` — SSOT; code wins over prose for
  `.github/`, `contracts/`, `eval/`, `fixtures/`, `schemas/`), receives a
  **scope-attestation** from ai-prosto instead of a verdict: model is not called,
  budget is not debited. Attestation — a separate governance entity with
  its own marker `ai-prosto-scope-review`; step 3 it closes **only
  together with independently green required checks**. A prose PR with
  a delivered `CHANGES_REQUESTED` remains for the human: attestation is not
  published. Spec: `docs/superpowers/specs/2026-09-18-review-scope-router-design.md`.
  The same filter is applied by the kit itself (slice B): diff is non-empty, but after the filter
  there is nothing to review — kit returns code **5**, the wrapper publishes
  scope-attestation via shared `publish_scope_attestation()`, budget is not
  debited — model was not called. Attestation honestly names its origin:
  `kind=prose-only` — early wrapper classification (kit was not called, all
  paths are prose per its contract); `kind=kit-filtered` — the wrapper itself considered the PR
  code, but the kit (its word is final) after ITS own filter found nothing to
  review; bodies and markers of the two kinds don't match, dedup by head recognizes
  both kinds — a second run does not add a second attestation, even of a different kind
  than the first. The operator needs a full run despite the filter (early
  classification or kit's) — `--include-prose`: bypasses both the early prose branch
  and the kit filter (flag goes to both its calls, fingerprint and full run).
  Repo-config of the review scope in the kit (read from base, only extends
  the list — can add paths to paid review, cannot exclude)
  arrives together with the kit in a separate re-vendor wave (Task 2) — in this
  repo at the time of wrapper edit (devtools) it is not yet present; file name and exact
  contract — per the kit, not canonical here.
- **Merge — agent by default** (ADR-ECO-011 "DarkFactory", 2026-08-30): with
  approve from the review circuit, green required checks and green
  `oracle-gates` (gate `[x]` and `charter_guard`; required ruleset check
  since 2026-10-02, owner act) the agent merges itself and
  performs the cleanup tail. Agent merge is performed **only via
  `sh merge-pr.sh <repo> <pr>`**; any direct merge call (`gh pr merge`,
  `gh api -X PUT …/merge`) is forbidden for the agent — this is a rule and
  defense-in-depth, not a security boundary: deliberate bypass via direct API
  the wrapper does not prevent, rule violation is observable in
  `merged_by` audit; the real boundary — only branch protection on the forge side
  (devtools#184). There are exactly three live paths, and all
  three lead here: operator hands, `make accept-pr` and S7 runner — the last
  two via `Ops.merge`, which calls this same wrapper. It verifies the agent account
  login (env `MERGE_GH_CONFIG_DIR`/`REVIEW_GH_CONFIG_DIR` and
  `AGENT_LOGIN`/`REVIEW_LOGIN`, otherwise `[accounts]` from DarkFactory config
  `$XDG_CONFIG_HOME/darkfactory/config.toml`), refuses on PRs that
  must be merged by a human (candidate-branches §I12 — signing act; signing policy is read from the policy repo by SHA pinned in the request (strict: coordinates — SSOT `contracts/approval-policy-source/v1/source.env` under authority-root, `[policy]` config must match it, divergence — refusal; test: no policy repo, `[policy]` is not used or verified, approver = `accounts.human`; variable `AUTHORIZED_APPROVER_ACCOUNTS` is no longer read, if set — refusal); executor independence — to the extent of authority-root, forge boundary remains the real one; label `human-merge-required`; finalize-PR from ADR-ECO-011 D5 is merged by the agent by default — but a fresh finalize-PR has no approving review required by the repo rule, so `--approve-node` first refuses with the named step: publish scope-attestation `review-pr.sh <pr>` (prose-only — without model call) and repeat the call, after which the same agent merges; check is preliminary, forge decides finally; **wave mode — THE ONLY MODE** (S13, owner decision 2026-09-23: old bundle-PR path removed from execution after two live acceptances). `--waves` is accepted and changes nothing, `--legacy` is accepted by the parser and REFUSES with the named reason, `resume` of a previous-mode run refuses silently (exception — verification descendant: inherits parent mode, carries transferred merge fact with `source` reference and plays out ONLY S8; admission — full predicate devtools#384 §2a, and WS-lock holds the CYCLE, not each attempt — a failing sibling does not hold the lock), ledger recovery from bundle-PR refuses instead of reconstructing — but this doesn't touch history: `rs.load`, `status`, console and WS-lock read old ledgers as before. Spec `docs/superpowers/specs/2026-09-22-sequential-node-approval-design.md`: nodes are approved in waves by DAG level (W1 charter, W2 requirements, W3 behaviour-spec, W4 design+acceptance in one request, W5 decomposition), wave request carries the bytes of the wave branch (`source_sha`), edge-check is mandatory at each wave and published to candidate evidence-commit and approving review with marker `ai-prosto-edge-check`, finalize is merged by the agent on resume after scope-attestation, `--reopen <node>` reopens a node and leads `stale` lower levels through re-approval by base; human acts on bundle — 6),
  merges with pin of verified head (`sha=`) and, if the caller passed
  `--expect-base`, with verdict base pin. A merge from the main account would record
  an agent merge as human, zeroing out `merged_by` — the observable agent/human
  distinguisher (audit `gh pr list --json mergedBy`), and bypass the guards entirely.
  Request-changes or no-review-arrived = `unknown` ⇒
  merge is not performed, PR remains for the human. Human merge — opt-in: the line
  `Мерж: человек` in this section (NOT declared here) or `merge_policy`
  of the ecosystem config. Run declaration (`merge_authority: human`,
  ADR-ECO-008 D5) — the third, narrowest level: a run can tighten the policy
  to human merge, but cannot loosen the repo override.
  Always to human: authority-root paths (ADR-ECO-004 I2)
  and PRs without presented evidence.
- After merge (by anyone): `git switch master && git pull --ff-only`, then delete
  the merged branch in **both halves**: locally `git branch -d <branch>` (after squash-merge
  `-d` will refuse — verify that `git diff master <branch>` is empty, and delete with
  `git branch -D <branch>`) and on origin
  `git push origin --delete <branch>`, if GitHub didn't delete it automatically; then `git fetch --prune`.
- Never force-push to shared branches; don't touch other repos (see scope above).
- Full rule (SSOT): `../prograph-vault/authored/rules/git-workflow.md`.

## `../_cowork_output/` — dev-only

Coordination dev-scratch of the workspace; users and repo clones do NOT have it.
Shipped/runtime code never reads or resolves paths under it; cross-repo
contracts are vendored as a pinned copy inside, not referenced outward. Only the workspace's
own dev-tooling and documentation may reference it. Canonical facts live
in the repo owner (example: SSOT agents-catalog — `atp-platform/method/agents-catalog.toml`,
ADR-ECO-003). Full rule (SSOT): `../prograph-vault/authored/rules/cowork-output.md`.
