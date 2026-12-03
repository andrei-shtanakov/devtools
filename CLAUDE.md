# CLAUDE.md — devtools (home of the fleet agent)

## Role

`devtools/` is the home of the **fleet agent**: the single control point of the polyrepo workspace
(the ATP ecosystem). The agent observes the state of the fleet of repositories and **acts
only indirectly** — through PRs into other repos and `tasks.md` specs for spec-runner.

Role boundaries (do not duplicate):

- **dispatcher** — a read-only dashboard of runtime artifacts; it *watches*.
- **Robin (robin-runtime)** — answers questions about the KB; it *explains*.
- **steward** — gates specs; it *checks*.
- **fleet agent (here)** — consolidates the state of the fleet and plans actions; it *manages*.

## Invariants (constitution)

1. **READ-ONLY towards neighbouring repos.** No direct writes/commits into other
   repositories of the workspace. Changes leave only through a PR (branch → PR → review).
2. **There are two sensors — deliberately, this is not duplication.** The current state of the fleet
   (branches, ahead/behind, dirty, PRs/issues/alerts) is `github-checker snapshot`
   (see `../github-checker/README.md`, headless mode). The delta over a period
   ("what has changed since X") is `recent_changes.py` (stdlib-only: usable as a
   tool for Robin without a pydantic dependency). Do not merge them and do not "deduplicate" them.
   repos.sh is an interactive wrapper for a human, not a data source for reports.
3. **Memory is prograph-vault.** fleet-check reports are intended for
   `../prograph-vault/derived/fleet/` and are delivered by a PR. Registration of the
   writer in the vault constitution is a separate ADR (until it is accepted, flag the PRs
   for the maintainer).
4. **Planning is done with specs.** The agent writes up ecosystem development tasks as
   `tasks.md` specs for spec-runner in the repo that owns the changes; it does not execute them itself.
   The template is `templates/tasks-spec-template.md`, the process is the skill
   `skills/spec-bridge/` (a managed spec, status: draft; approve is done by a human).
5. A report always contains `host` — whose local clones it describes
   (ahead/behind/dirty is the state of a specific machine).

## Tools

| Tool | Purpose |
|---|---|
| `repos.sh` | interactive: status / fetch / pull / dirty / bootstrap / exec |
| `Makefile` | aliases, including `make snapshot`, `make fleet-report`, `make morning` |
| `fleet_report.py` | snapshot JSON → a markdown report for the vault `derived/fleet/` |
| `recent_changes.py` | temporal sensor: commits + uncommitted work since moment X (`make today`) |
| `salvage_scan.py` | salvage scan of the fleet (`make salvage`): orphan worktrees, branches without a PR, unpushed default, stale locks; an empty result is silent, deliberate exceptions are marked `[waived]` (devtools#67) |
| `fleet_config_policy.py` | fleet policy sensor for the spec-runner config (`make config-policy`): the SSOT is `contracts/fleet-config-policy/v1/policy.toml` (the first key is `harness_guard: strict`, owner decision 2026-10-04); the config is looked up the way spec-runner does it (the root, then the legacy `spec/executor.config.yaml`, the `executor:` wrapper), `origin/<default>` is read (only via remote refs, with no fallback to HEAD; if it does not resolve — `unreadable`); no key — the spec-runner default; no config, but `spec/*tasks*.md` exists — `unconfigured`; Maestro mode — the value from `project.yaml` (`spec_runner.extra_executor_config.executor`); «защищено» ("protected") only when the spec-runner version from `uv.lock` is ≥ the contract's `protected_since` (empty — the fixes have not been released, nobody is protected); empty output = everything is complied with and proven, exit 1 — deviations, 3 — the values are complied with, the protection is not confirmed. It only reads: the repo owner does the fixing |
| `r16_runner.py` | weekly freshness check of KB claims (R16, devtools#382): the audit `kb_freshness.py --target published` over the workspace clones, a receipt per the contract `contracts/r16-receipt/v1/`, a `kb-freshness` issue in prograph-vault from ai-prosto. It is executed on the VPS (`deploy/r16/`), not locally; the roots are `--workspace/--state-dir/--gh-config-dir/--host-label` or `R16_*`, the cycle time zone `Asia/Tbilisi` is fixed |
| `spec_run_preflight.py` | preflight before a spec-runner run in a neighbour (`make preflight ARGS='--repo <r>'`): config against the reference, insteadOf https, unprefixed state DB, a live-smoke environment as in CI (retrospective 2026-09-02, lessons 4–5 devtools#110) |
| `check-contract-drift.sh` | drift of vendored contracts |
| `check-agent-id-conformance.py` | the ADR-ECO-003 invariants |
| `check-catalog-fixtures.py` | owner QA of the SSOT set of catalog conformance fixtures (`contracts/catalog-conformance-fixtures/v1/`): reference V1–V7 + manifest |
| `check-plan-fields.py` | the cross-repo `@blocked_by` graph — catches an item waiting for something already shipped (failure mode R-03) |
| `check-arch-evidence-freshness.py` | drift of steward's vendored prograph schemas + freshness of the WS-005 evidence; `--read` — overdue ⇒ unknown |
| `merge-pr.sh` | the only permitted path of an agent merge (ADR-ECO-011) — as a rule and defense-in-depth, not a security boundary: a deliberate bypass through the direct merge API is not prevented, the real boundary is only on the forge side (devtools#184); this includes `accept-pr` and S7 of the runner through `Ops.merge`; the script itself and its SSOT `contracts/approval-branches/` are harness paths (`_HARNESS_PREFIXES`): a PR that touches them is neither reviewed nor merged by the agent, otherwise the loop would execute the guard from the tree under check. A PR from a fork with `--delete-branch` is a refusal before the merge (the fork's branch lives in someone else's repo); the fourth categorical refusal is a diff touching authority-root paths (the list is the SSOT `contracts/authority-root/v1/paths.env`, the same one that `accept_pr` and the runner read): it checks the `ai-prosto` profile, refuses on candidate branches of a §I12 approval request and on the `human-merge-required` label (since ADR-ECO-011 D5 the finalize form is not a refusal: it is merged by `--approve-node` with a pin to its own envelope), merges with a direct `PUT /pulls/{n}/merge` with the head pin `sha=` (not `gh pr merge` — design decision 2026-08-30 §8: on `BLOCKED` that one refuses by itself without checking the actor's bypass); `--expect-head`/`--expect-base` are the caller's pins, without `--expect-base` the base is NOT checked and this is said out loud; the strategies are a closed allowlist `--squash\|--merge\|--rebase` (+`--delete-branch`), there is no free passthrough. The forms of approval branches are read from `contracts/approval-branches/v1/patterns.env` — the same file from which `governance/approval_branches.py` builds them |
| `human-merge.sh` | the trigger of a HUMAN merge on command (ADR-ECO-011 D6): for `brief/*` branches (brief PR, need-stage spec §11.3 item 6) `governance/brief_merge_check.py` first checks the approval request by head SHA (the request comes from the content, not from the body/labels; the policy pin == the current one), the merge is done with a pin of the same head; the checker is executed with the human's authority, therefore it, the whole chain of its imports and `pyproject.toml`/`uv.lock` are under authority-root and the harness guard, the launch is `uv run --frozen --exact --no-config --no-env-file python -I` in its own environment (review #573; the chain is verified by `tests/harness_trust.py`, an unrecognised launch form is a test failure); the merge is done from the operator's profile (`HUMAN_GH_CONFIG_DIR`, otherwise `[accounts]` of the DarkFactory config `$XDG_CONFIG_HOME/darkfactory/config.toml`), the agent's profile is a refusal; the login is checked against the `approval-policy` policy (strict: the coordinates are the SSOT `contracts/approval-policy-source/v1/source.env`, `[policy]` of the config must match it, otherwise a refusal; test: there is no policy repo, `[policy]` is not used and not checked, approver = `accounts.human`) by the pin from the body of the candidate PR. **It does not bypass branch protection** — there is no `--admin` and there will not be (devtools#277, owner decision 2026-09-23): under a ruleset with a required review the merge goes through only if there is a review on the PR. In wave mode (the only one since 2026-09-23) there always is one — the candidate carries the approving edge-check review, and over two live acceptances `--admin` was not needed even once; the former path, where the candidate had no review, was removed from execution by the same decision. The command is not called "the only way to perform the act" — that would be a promise the loop does not keep |
| `review-pr.sh` | a terminal run of a PR review through the review kit of the target repo + publication of the verdict as a PR review from the agent's account (the profile and the login are env `REVIEW_GH_CONFIG_DIR`/`REVIEW_LOGIN`, otherwise `[accounts]` of the DarkFactory config `$XDG_CONFIG_HOME/darkfactory/config.toml`); the reviewer's harness is configurable: `--harness claude\|codex` / env / `~/.config/ai-prosto/harness.env` (a property of the machine/subscription, the built-in default is codex); in `mode = "test"` of the DarkFactory config the harness and the model come from `[harness]` (flag > env `REVIEW_HARNESS`/`REVIEW_MODEL` > config), `harness.env` is not read, the verdict header carries the line "reviewer from [harness] config (test mode)" (unless an external `REVIEW_CMD` has taken over the reviewer); in `test` there is one account — author and reviewer, GitHub does not let you approve your own PR, therefore the verdict and the scope attestation are published with `--comment`, the verdict marker is extended with the field ` verdict=approve\|request-changes`, and the readers (inheritance, the stop rule, the prose guard, the `--targeted` base) accept such a COMMENTED review by the agent only in `test` — in `strict` the marker is byte for byte the former one and COMMENTED is not a verdict; to a fresh kit (`local.sh --print-review-cmd`, steward @ a2d7e71) the harness is passed through the environment `REVIEW_HARNESS`/`REVIEW_MODEL`, the reviewer line is taken from the kit (`harness-claude --model …`); a kit copy without the harness layer can only do codex (`REVIEW_CMD` as before), claude on it is a refusal "claude requires kit steward >= a2d7e71 — re-vendor (wave devtools#228)" (the adapter `scripts/harness/claude-review` was removed by wave devtools#228, step 2 of devtools#222); `--dry-run` — show, do not post; the opt-in `--dry-run --write-verdict <file>` → `--use-verdict <file>` carries over the same checked result without a second reviewer call only on an exact `head + fp`. The kit's diff ceilings (the `build-prompt.sh` defaults: 400000 bytes / 30 files) are raised explicitly: `--max-diff-bytes N`/`--max-diff-files N` (flag > env `REVIEW_MAX_DIFF_BYTES`/`REVIEW_MAX_DIFF_FILES`); one set goes into both kit calls (the fingerprint and the full run), the fact of raising is printed in the verdict header; S6 of the runner takes the ceilings from the env of the `make behaviour-run` call (`RealOps.review` has no parameters). The marker literal `codex-terminal-review` is the name of the protocol, NOT of a binary: do not rename it |
| `attest-vendor.sh` | a deterministic attestation of the integrity of the vendored copy of the review kit on a re-vendor wave PR (owner decision 2026-09-19) — it publishes `--approve` from `ai-prosto` (the same profile as `review-pr.sh`), formally closing the requirement of an approving review where there is no substantive review and none is needed: the subject is a byte-for-byte copy of the kit files from upstream. Materialisation of the PR head and the publication profile use the same technique as `review-pr.sh` (a service ref `refs/attest/pr-<N>`, its own, + a temporary detached worktree, the working tree of the target repo is not touched). Not a single fact that determines the outcome comes from the tree of the PR under check: `# SOURCE: steward @ <sha>` from `scripts/review/PIN` of the head (an abbreviated SHA — the format actually adopted in the fleet — is resolved into a single commit by `git rev-parse --verify` against the trusted `../steward`, Git itself will refuse on an ambiguous prefix and on a nonexistent commit) is only a sanity check of provenance (it must exist and be an ancestor of steward's `origin/master`), not the anchor of the comparison. Both the PIN completeness (`checksum.sh`, EXTRACTED from the CURRENT upstream, not from the PR tree — otherwise a PR that narrowed its own copy of the checker would pass green) and the byte-for-byte/mode comparison (by git objects `ls-tree`: mode + blob-oid, not by a checkout) go against steward's CURRENT `origin/master`, not against the commit named in PIN — this way a rollback to an old but valid commit is closed on substance (the old bytes will not match today's upstream), while a PR that did not change the kit stays valid under any unrelated movement of steward's master; a side effect: while a re-vendor wave is in transit, a real change of the kit in steward makes the open PRs of the wave invalid until a repeated run. The PR range (`base`..head) must lie entirely inside the kit membership — an extraneous path refuses with code 3. A delivered `CHANGES_REQUESTED` from `ai-prosto` is not cancelled by a synthetic approve; a repeat on the same head is idempotent (dedup by its own marker). The body names an honest number — N present out of M upstream members (M comes from `required_kit_default` of the upstream `checksum.sh`), a legally absent transitional member (`?path`, a two-step re-vendor of the kit membership) is named individually rather than dissolved into "all matched"; ONLY its own computed text goes into the body (the output of someone else's code, even upstream code, goes only to stderr), a guard before publication refuses on an extra `<!--` sequence. The marker is its own (`ai-prosto-vendor-attestation`), without the substring `<!-- codex-terminal-review `. **Only a PR consisting EXACTLY of kit members and its PIN is attested**: a PR carrying anything else (for example `.github/codex/review-prompt.md` — repo data, deliberately outside the inventory) gets a refusal with code 3 and remains the subject of an ordinary review. Exit codes: 0 — clean (or `--dry-run`, or dedup), 2 — configuration/arguments/PR state/publication/an unestablished fact, 3 — the comparison failed (upstream is not an ancestor of the trusted branch, the PR touches paths outside the kit, a divergence from the current upstream, a red `checksum.sh`), 4 — the head moved between the comparison and the publication |
| `governance/criteria_close.py` | closing a DarkFactory workstream by the bundle oracle (`make criteria-close ARGS='--run <id> [--product-sha <sha>]'`, spec `docs/superpowers/specs/2026-09-28-bundle-criteria-oracle-design.md`): after the tasks are executed — `spec-runner verify --criteria` (the contract `criteria-closure/v1` is vendored @ spec-runner v4.5.0; the oracle is applicable with spec-runner ≥ 4.5.0 installed, below that — `not-applicable: spec-runner-version`), verification of the answer by devtools against its own bytes, the file `90-acceptance-closure.md` by an agent PR from a temporary worktree off `origin/<base>`; the bundle is read by pin, the product — only a clean checkout exactly at `product_sha`; there is no flag to bypass the stop. Slice 2a (spec §7.2a): a `traced` closure is a proposal (`status: proposed`, a policy snapshot, its own commit on the branch `…-proposal`); a PR with human criteria (`human_criteria` by the graph) gets the label `human-merge-required`, it is merged by a human from the snapshot (exit 4 — waiting); acceptance is driven by `_advance` from forge facts: the predicate §3.5, a stamp PR `status: accepted`; exits 0/2/4/5/6; an unfinished closure of slice 1 migrates into a proposal without re-measuring. The `[x]` gate on `traced` checks the provenance of the stamp (`acceptance_provenance`: an act linked to the closure; the policy by pin from the SSOT; the graph by pin) — git history and reading the forge are needed. `charter_guard` — a charter of schema 2 (`code`, `plan_item`): the registry of codes is the charters themselves (they may not be deleted/moved, on a collision the offender is the one merged later). `closure_gate` — `[x]` of a plan item on `traced` requires a stamp proven by `acceptance_provenance` (not merely a closure file that is not `blocked`, as in slice 1); the n/a vocabulary is supported for `closed` as well; `plan_item` is immutable — `charter_guard` enforces it |
| `.claude/skills/fleet-check` | the skill of the periodic fleet check |
| `skills/spec-bridge` | skill: finding/cluster → a tasks.md spec by a PR into the owning repo |
| `edge_check.py` | a semantic check of a bundle node against its bases (`make edge-check ARGS='--edge <id> --bundle <dir> --subject <p> --basis <role>=<p>'`): the input is declared and passed in the request, the reviewer has no tools and runs in an empty directory, the result carries the computed hashes of the whole input and the identity of the rules. The rule catalog is `contracts/edge-check/v1/`. Slice 1 of the plan `2026-09-21-edge-check-v1.md`; the bundle coordinator and the publication are slices 2 and 3 |
| `governance/author_launch.py` | the sandbox of the author call (devtools#469 item 2, design `docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md`, acceptance `docs/evidence/2026-10-12-author-sandbox-live-acceptance.md`): **the only launch boundary** of the author agent (`RealOps.author`, `RealOps.author_disp`). **A sandbox with limited guarantees, not full isolation of the agent** (§17). claude is launched under `sandbox-exec`: writes go only into a fresh call directory `$XDG_STATE_HOME/devtools/agent-calls/<run>/<call>/` (by default `~/.local/state/devtools/agent-calls`), the node file is carried into the bundle by the runner; `~/.config/{review,gh,ai-prosto}`, `~/.ssh` and the keychain are not readable by the agent; the call transcript (stream-json) is written by the runner into `out/governance-runs/<run>/author-transcripts/` — do not publish it in evidence. **Machine requirements:** macOS, `/usr/bin/sandbox-exec`, the runner is not in a sandbox, the keychain item `devtools-author-claude-oauth`, the claude executable is admitted by `(realpath, sha256, macOS, profile template)` in `contracts/author-sandbox/v1/admitted.toml` (`make sandbox-admit` — the operator; the admission record is merged by a human; an auto-update of claude = a repeated admission), `AUTHOR_HARNESS=claude` explicitly (the built-in default is codex). **A refusal happens only at the authoring boundary**, before the paid call: not macOS (VPS — there is no authoring), no `sandbox-exec`, a nested sandbox, the harness is not admitted, the §15 probe failed, a run with `author_backend=disp` (`--author-backend disp`), the harness is not claude — «харнесс `<имя>` не поддерживается песочницей авторинга v1; поддерживается claude» ("harness `<name>` is not supported by the authoring sandbox v1; claude is supported"); there is no flag to launch without the sandbox. **The only fixed exception is `mode = "test"`** (accepted only from the canonical config `<pw_dir>/.config/darkfactory/config.toml`): the author runs as an ordinary user process `claude` — without `sandbox-exec`, the admission and the keychain token, with `--safe-mode` (the operator's plugins, hooks, CLAUDE.md and skills are disabled, devtools#736), — but still through `launch_author` (the call directory, the transcript, the carry-over of the single file). The common entry points of the pipeline (`start`, `resume`, `reopen`, `advance`) check only the correctness of the configuration, operations that do not launch the agent work; review by codex and interactive work are not restricted. **Not restricted** (§17): reading other secrets, the network, the GitHub API via tokens that were found, the agent's model token, descendants that outlive the call, agents outside the wrapper (disp, discovery, the edge-check reviewer, `ops.review`, the spec-runner executors). **Boundary of the guarantees (Q2, §19 item 3):** the protection is against the author agent during the call and its descendants; the delegation invariant and the list of process spawn sites (`contracts/author-sandbox/v1/spawn-sites.toml`) protect against a direct and an accidental bypass, **not** against a deliberately malicious PR that changes unprotected runner code — that is a residual risk of PR review. The protected chain (`governance/{safe_io,sandbox,author_launch}`, their tests, `contracts/author-sandbox/`) is under authority-root, only a human merges it. The live acceptance of v1 was passed on 2026-10-12/13 (an external target and devtools itself); the quality comparison with a call without the sandbox is a single case (n=1), not general equality |
| `selfcheck/` | self-diagnostics (`make selfcheck`): static probes (ruff, pyrefly, vulture, deptry, radon, shellcheck, actionlint, zizmor, jscpd, semgrep) + its own (usage graph, ast duplicates, cli-overlap, LLM calls); the report is `out/selfcheck/<run_id>/report.{json,md}`, it only advises. `ARGS=--fleet` (S2) reads all repos of the manifest and the team umbrella as evidence of liveness: `fleet` edges, mentions (P5), the fleet canary, `confirmed` only when `fleet = complete` (before that `./repos.sh pull`); the role `vendored-in` comes from the `PIN`/`PINNED*`/`# VENDORED:` declarations. `ARGS=--all` (S3) — all repos of the manifest in one run: vendor declarations of format E ("the whole directory"), `llm-sites` by the place where the launch is built, cross-repo ast duplicates without vendor groups, cargo-machete for Rust; the live acceptance is on master with a clean tree. `ARGS=--judge` (S5) — a judge without tools over the `llm-replaceable`/`duplicate` candidates: the ceiling `--judge-max` (100) in normative order, the verdict cache `out/selfcheck/judge-cache.json` (each run descends deeper), the status is the `judge` row in the probe table; the model is `--judge-model`. The `lint-coverage` probe (§12) — a repo language without a linter in CI (statically, the workflows + one level of `make`/`npm run`/`just`/pre-commit); a gap with an issue filed to the owner is silenced by `[[allow]]` by id; the header of report.md names the condition for returning to S4 (an open rust/elixir/ts gap). Spec `docs/superpowers/specs/2026-09-25-selfcheck-design.md`; probes that execute the target's code are a separate spec S4 (postponed 2026-09-28) |
| `conductor/` | the fleet orchestrator agent (spec `docs/superpowers/specs/2026-09-29-conductor-design.md`). Slice 0 is an advisor: `make conductor ARGS=status\|"why <node>"\|"plan --level N"\|run\|"record <dir>"`; it reads the TODO/roadmap/epics from `origin/<default>` and GitHub, builds the graph `depends_on/accepted_as/implements/mentions`, ranks by the umbrella's `roadmap.toml`, writes a `conductor-snapshot/v1` snapshot into `out/conductor/`. It does not write into the fleet; the VPS timer is `deploy/conductor/` |
| `df/` | the DarkFactory installer, stage 1 (spec `docs/superpowers/specs/2026-10-13-df-installer-design.md`, plan `docs/superpowers/plans/2026-10-16-df-installer-stage1.md`): the command `darkfactory` (not `df` — the name is taken by a standard OS command) installs the release of a profile from the umbrella manifest — the builder account `df-build`, the build under that account, acceptance by a root copy into `/opt/df/releases/<id>`, verification, activation; the administrative Python and the command's code are separate from the release; `models`. The first installation and recovery — `sudo <python ≥ 3.12> -I -B -S <checkout>/df/bootstrap.py init …` (README_FULL.md "DarkFactory installation: stage 1"; the README argv is verified by `tests/df/test_cli.py`); the approved CLIs are only root paths (§3.10); do not run the release's Python as root. The root acceptance is only the CI `df-stage1` in disposable runners (evidence `docs/evidence/2026-10-26-df-stage1-acceptance.md`), locally the root tests are skipped. `df/`, `tests/df/` are authority-root, a human merges them. The live installation of `core` from the umbrella manifest (`be2c76f`) is in the CI `df-stage1`: the root world `<R>` (`tests/df/test_acceptance_root_live.py`) and the `/` layout by the README command (`tests/df/live_install.py`), both check the precheck closure in the administrative tree; evidence §9 (`@id:df-installer-stage1-live`) is about the former `080f15e`, the re-pin to `be2c76f` was verified by `df-stage1` 41807376276 and 41813353150 (PR #691, the record is the TODO `df-core-repin-precheck`). Stage 2a (plan `docs/superpowers/plans/2026-10-26-df-installer-stage2a.md`; README_FULL.md "DarkFactory installation: stage 2"): the roles `df-exec`/`df-review`/`df-publisher` and sudoers (`roles setup`), GitHub credentials (`setup-agent`), the human's entry points `darkfactory launch`/`run` (a direct `sudo …/libexec` is not supported), a publisher without merge execution; the root acceptance §4.5 is the job `stage2a` in `df-stage1`; the GitHub rows are the live stand `df-stage2-live.yml` (only `workflow_dispatch` by the owner on `master`, environment `df-stage2-live`; the scenario is `tests/df/live_stand.py`, ordinary tests do not read `DF_STAND_*` and do not access the network), evidence `docs/evidence/2026-10-30-df-stage2a-acceptance.md` |

## Agent quick start

```bash
make snapshot        # full JSON of the fleet state (git + GitHub, if gh is ready)
make fleet-report    # markdown report to stdout
make morning         # the human ritual: fetch + status
```

## Incoming requests (inbox)

At the start of work check the inbox: `gh issue list --label inbox --state open`.
An issue with the `inbox` label is a request from a neighbouring repo, **not** yet a plan item.
To accept = create an item in `TODO.md` with the given `slug:`; if you accepted it under a different
name — fix the `slug:` in the issue body.
To decline = `gh issue close --reason "not planned"`.
If work is needed in a neighbouring repo — do not edit it: open an issue there
(`slug:` + `from:` + prose). The rule: ADR-ECO-006 — the canon is in `ecosystem-kb`
(the directory `prograph-vault/` in the workspace root),
`authored/decisions/2026-07-28-adr-eco-006-cross-repo-issue-inbox.md`.

An outgoing wait is the second half of the same ritual: "waiting for a neighbour" exists
**only** as a `TODO.md` checkbox with `@blocked_by:todo://<repo>/<id>` (transitionally —
`<repo>#<number>`); session memory, notes and handoff docs are merely a mirror. A
PF-BLOCKER-STALE finding for this repo = "the wait has been delivered — act or re-point the tag".
The rule (SSOT): `../prograph-vault/authored/rules/cross-repo-waits.md`.

## Repo scope & boundaries

- **This repo:** `devtools` — the git root `all_ai_orchestrators/devtools/`, remote `git@github.com:andrei-shtanakov/devtools.git`.
- **Neighbours (READ-ONLY reference):** all other subprojects of the workspace — do not edit
  their code. The fleet membership is `ai-orchestrators-workspace/workspace-manifest.toml`
  (SSOT); we do not keep handwritten lists of neighbours in CLAUDE.md — they drift.
- **The canonical repo name = the directory name after a plain `git clone`** (`maestro`, `libretto`).
- An edit is needed in a neighbour → **stop**: write a handoff into `../prograph-vault/authored/notes/`
  (cross-project) or `../_cowork_output/` (a draft), do not touch its files.
- Cross-repo contracts — **vendor them as a pinned copy inside**, do not reference outwards.
- The full rule (SSOT): `../prograph-vault/authored/rules/repo-boundaries.md`.

## Git workflow (the repo has a remote)

- Branch `<type>/<slug>` → push → `gh pr create`. **Direct commits to `master`
  are forbidden**, as is a local merge of a branch into `master` bypassing a PR.
- **PR review is a terminal run from ai-prosto** (the default since 2026-08-28).
  The standard flow is **one** paid call per round:
  `sh review-pr.sh <repo> <pr> --dry-run --write-verdict <file>`, then
  `sh review-pr.sh <repo> <pr> --use-verdict <file>` — the publication carries over
  the verdict already obtained and does not call the model. The former pair "`--dry-run`, then
  without `--dry-run`" is no longer standard: it pays twice for one round and
  eats the whole budget (below) on the very first review. `--use-verdict` carries over
  the result only on an exact `head` + `fp`. Handle findings as usual: a valid one — with a fix commit,
  an invalid one — reply with a justification, do not apply blindly. The CI gate
  codex-review is REMOVED across the fleet (owner decision 2026-08-31: a paid API
  on top of the Actions limit); do not attach the `codex-review` label any more — review is
  only by a terminal run. **Do not request Copilot by default** —
  only on the owner's explicit request. SSOT: `../prograph-vault/authored/rules/git-workflow.md`.
  **What the terminal review checks** (owner decision 2026-09-15, devtools#223,
  spec `docs/superpowers/specs/2026-09-15-merge-base-live-tip-design.md` §2):
  the patch from the merge-base — the diff `merge-base(base, head)..head` and the context from the merge-base;
  only the `linguist-generated` declarations are read from the tip of the base. It does **not
  guarantee** the semantic correctness of the result of merging with a base that has moved
  ahead after the branch-off: this class is the domain of CI and tests, a review of the merge result
  (D4) is not introduced until the first observed defect of this class.
- **Budget of paid runs: 1 full review + 1 targeted recheck**
  (owner decision 2026-09-18). A round is an actual model call; the fingerprint
  and `--use-verdict` do not pay and are not limited by the budget — which is why the standard flow
  above costs one round, not two. A verdict that took place is charged: a refusal of the
  instrument (kit 2/3) does not spend the budget. A new round is opened
  ONLY by a blocking finding (`blocker`/`major` + `confidence: high` +
  evidence) or by a failure of a deterministic check. `minor`, `nit`,
  `confidence: medium/low` and copy-editing do **not open** a new round: fix them
  without a repeated review or record them as debt. This is **checked mechanically,
  not by trust**: you do not need to classify the findings yourself — the threshold has already
  been computed by `apply-threshold.sh`, and its decision is delivered to the PR as the state of
  the last ai-prosto review. After a **published** approve `review-pr.sh`
  does not open a round; the source is the PR itself, not the local journal:
  the journal charges a round also where the verdict did not reach the PR (a dry-run without
  publication, "PR head moved"), and on another machine it is empty. A consequence that
  you need to know: a new head after an approve does not by itself give a round — the limit
  is per PR, and the decision "whether to review the new code once more" is made by the owner.
  The targeted recheck is `review-pr.sh … --targeted` (devtools#260): the diff base is not
  `origin/<base>` but the previous reviewed head from the strict marker
  of the last ai-prosto verdict, that is, only the fix commits are reviewed.
  **The trust boundary is NOT narrowed by this**: the kit is passed
  `--trusted-base origin/<base>`, because from its base it takes not only
  the diff but also the `.gitattributes` declaration `linguist-generated` and the curated
  context — the previous head lies on the PR branch, and a generated declared there
  would hide the fix commits from the model (steward#181). A kit without `--trusted-base` is
  a refusal, not a narrowing: the harness detects the support with a grep technique, as with
  `--fingerprint-only`.
  The fingerprint is computed over the same narrowed range, therefore a targeted
  verdict will not be inherited as a full one, and the verdict body names the narrowing:
  it does NOT replace a full review of the current head.
  Fail-closed refusals before the kit call: no marker · the range is empty by
  CONTENT (the heads may differ with an identical tree —
  `--allow-empty`, a commit with its own revert) · the previous head is unavailable
  locally or is not an ancestor of the current one — the last two have different messages.
  The review scope is classified over the same narrowed range; if there is
  no code in it, the run refuses and does NOT publish a scope attestation: that one would assert
  about the whole PR something that is true about its tail.
  The budget barrier and the stop rule in targeted mode are executed in the prose branch too —
  it exits with zero, and without this `--targeted` after an approve would pass without
  `--budget-override`. But NOT earlier: upstream lie the fingerprint and
  `--use-verdict`, which do not call the model and are not limited by the budget, and a barrier
  in front of them would break the standard two-phase flow — the verdict is paid for, but the publication
  runs into code 6. For an ordinary run the place is the former one, after the fp block: the prose
  branch fires there only when the whole PR is prose.
  The canon of the rule (SSOT): `../prograph-vault/authored/rules/git-workflow.md`,
  the section "Stop rule"; the enforcement is here (devtools#256). "A verdict clean of any
  remarks" is not a condition of the merge — the acceptance condition is green
  required gates and the absence of blocking findings. Budget exhausted →
  `review-pr.sh` refuses (fail-closed) **with code 6** — separate from 2
  (configuration/instrument) and shared with the stop rule: both barrier refusals are cured
  by one and the same owner decision, and the loop must call such a stop
  by its own name, not "the instrument did not work" (devtools#258; under code 2 S6
  posted a false reason in the PR). But the loop has no right to call one of the two reasons
  a fact either: the stop rule fires BEFORE the journal is consulted, that is,
  code 6 also comes with an unexhausted budget, and `Ops.review` returns
  only the code. Therefore the comment in the PR lists both reasons and refers
  to the stderr of a manual run for the exact one. The automatic loop does **not bypass** the budget:
  `Ops.review` accepts no flags (`review_fresh` was removed 2026-09-30, selfcheck TASK-001) — the owner decision
  is taken by a human, manually. Exceeding it is done with a named reason
  (`--budget-override '<reason>'`), it goes into the journal
  and into the header of the published verdict. The barrier is a rule and defense-in-depth,
  not a security boundary: it does not prevent a direct call of the kit, but it makes
  the overspend deliberate and visible. Why a barrier and not prose: on
  spec-runner#526 the threshold was not violated even once — each of the nine rounds
  was opened by a real blocking finding — while a prose rule in the same
  session was bypassed by the agent twice with a reasonable-sounding argument.
- **Prose is not handed to the model reviewer** (owner decision 2026-09-18):
  a PR all of whose paths are classified as prose
  (`contracts/review-scope/v1/prose-paths.env` — SSOT; code is stronger than prose for
  `.github/`, `contracts/`, `eval/`, `fixtures/`, `schemas/`) receives a
  **scope attestation** from ai-prosto instead of a verdict: the model is not called,
  the budget is not charged. The attestation is a separate governance entity with
  its own marker `ai-prosto-scope-review`; it closes step 3 **only
  together with independently green required checks**. A prose PR with a
  delivered `CHANGES_REQUESTED` is left to a human: the attestation is not
  published. Spec: `docs/superpowers/specs/2026-09-18-review-scope-router-design.md`.
  The same filter is applied by the kit itself (slice B): the diff is non-empty, but after the scope
  filter there is nothing to review — the kit returns code **5**, the harness publishes
  a scope attestation through the shared `publish_scope_attestation()`, the budget is not
  charged — the model was not called. The attestation honestly names the provenance:
  `kind=prose-only` — the early classification by the harness (the kit was not called, all
  paths are prose by its contract); `kind=kit-filtered` — the harness itself considered the PR
  to be code, but the kit (it has the last word) after ITS OWN filter found nothing
  to review; the bodies and the markers of the two kinds do not coincide, the dedup by head recognises
  both kinds — a second run does not place a second attestation, even of a different kind
  than the first. If the operator needs a full run despite the filter (of the early
  classification or of the kit) — `--include-prose`: it bypasses both the early prose branch
  and the kit filter (the flag goes into both of its calls, the fingerprint and the full run).
  The kit's repo config of the review scope (read from base, it only extends
  the list — it can add paths under paid review, it cannot exclude)
  arrives together with the kit in a separate re-vendor wave (Task 2) — in this
  repo at the time of the harness edit (devtools) it is not there yet; the file name and the exact
  contract belong to the kit, this is not the canon here.
- **Merge is by the agent by default** (ADR-ECO-011 "DarkFactory", 2026-08-30): on
  an approve from the review loop, green required checks and a green
  `oracle-gates` (the `[x]` gate and `charter_guard`; a required check of the ruleset
  since 2026-10-02, an act of the owner) the agent merges by itself and
  performs the cleanup tail. An agent merge is performed **only through
  `sh merge-pr.sh <repo> <pr>`**; any direct merge call (`gh pr merge`,
  `gh api -X PUT …/merge`) is forbidden for the agent — this is a rule and
  defense-in-depth, not a security boundary: the harness does not prevent a deliberate bypass
  through the direct API, a violation of the rule is observable in the
  `merged_by` audit; the real boundary is only branch protection on the forge side
  (devtools#184). There are exactly three live paths, and all
  three lead here: the operator's hands, `make accept-pr` and S7 of the runner — the last
  two through `Ops.merge`, which calls this same harness. It checks the login
  of the agent's profile (env `MERGE_GH_CONFIG_DIR`/`REVIEW_GH_CONFIG_DIR` and
  `AGENT_LOGIN`/`REVIEW_LOGIN`, otherwise `[accounts]` of the DarkFactory config
  `$XDG_CONFIG_HOME/darkfactory/config.toml`), refuses on PRs that a human is obliged
  to merge (§I12 candidate branches — the act of signing; the signing policy is read from the policy repository at the SHA pinned in the request (strict: the coordinates are the SSOT `contracts/approval-policy-source/v1/source.env` under authority-root, `[policy]` of the config must match it, a divergence is a refusal; test: there is no policy repo, `[policy]` is not used and not checked, approver = `accounts.human`; the variable `AUTHORIZED_APPROVER_ACCOUNTS` is no longer read, if it is set — a refusal); independence from the executor is to the extent of authority-root, the forge boundary remains the real one; the `human-merge-required` label; since ADR-ECO-011 D5 a finalize PR is merged by the agent by default — but a fresh finalize PR has no approving review, which the repository rule requires, therefore `--approve-node` first refuses with a named step: publish a scope attestation `review-pr.sh <pr>` (prose-only — without a model call) and repeat the call, after which the same agent merges; the check is preliminary, the forge decides finally; **wave mode is the ONLY one** (S13, owner decision 2026-09-23: the former bundle-PR path was removed from execution after two live acceptances). `--waves` is accepted and changes nothing, `--legacy` is accepted by the parser and REFUSES with a named reason, a `resume` of a run of the former mode refuses tracelessly (the exception is a verification descendant: it inherits the parent's mode, carries the carried-over merge fact with a `source` reference and plays out ONLY S8; the admission is the full predicate of devtools#384 §2a, and the WS-lock holds the CYCLE, not each attempt — a failed sibling does not retain the lock), recovery of the ledger from a bundle PR refuses instead of reconstructing — but this does not touch history: `rs.load`, `status`, the console and the WS-lock read the former ledgers as before. Spec `docs/superpowers/specs/2026-09-22-sequential-node-approval-design.md`: nodes are approved in waves by DAG levels (W1 charter, W2 requirements, W3 behaviour-spec, W4 design+acceptance in one request, W5 decomposition), the request of a wave carries the bytes of the wave branch (`source_sha`), edge-check is mandatory on every wave and is published into the candidate as an evidence commit and an approving review with the marker `ai-prosto-edge-check`, finalize is merged by the agent on resume after the scope attestation, `--reopen <node>` reopens a node and takes the `stale` lower levels through re-approval by base; human acts per bundle — 6),
  merges with a pin of the checked head (`sha=`) and, if the caller passed
  `--expect-base`, with a pin of the verdict's base. A merge from the main account would record
  the agent merge as a human one, nullifying `merged_by` — the observable discriminator
  agent/human (the audit `gh pr list --json mergedBy`), and would bypass the guards entirely.
  Request-changes or a review that has not arrived = `unknown` ⇒
  the merge is not performed, the PR is left to a human. A human merge is opt-in: the line
  `Мерж: человек` in this section (NOT declared here) or `merge_policy`
  of the ecosystem config. A run declaration (`merge_authority: human`,
  ADR-ECO-008 D5) is the third, narrowest level: a run can tighten the policy
  to a human merge, it cannot loosen the repo override.
  Always left to a human: authority-root paths (ADR-ECO-004 I2)
  and PRs without presented evidence.
- After a merge (by whomever): `git switch master && git pull --ff-only`, then delete
  the merged branch in **both halves**: locally `git branch -d <branch>` (after a squash merge
  `-d` will refuse — verify that `git diff master <branch>` is empty, and delete with
  `git branch -D <branch>`) and on origin
  `git push origin --delete <branch>`, if GitHub did not delete it itself; then `git fetch --prune`.
- Never force-push to shared branches; do not touch other repos (see the scope above).
- The full rule (SSOT): `../prograph-vault/authored/rules/git-workflow.md`.

## `../_cowork_output/` — dev-only

The coordination dev scratch of the workspace; users and clones of the project do NOT have it.
Shipped/runtime code never reads or resolves paths under it; cross-repo
contracts are vendored as a pinned copy inside, not by an outward reference. Only the dev tooling
of the workspace itself and documentation may refer to it. Canonical facts live
in the owning repo (example: the SSOT of agents-catalog — `atp-platform/method/agents-catalog.toml`,
ADR-ECO-003). The full rule (SSOT): `../prograph-vault/authored/rules/cowork-output.md`.
