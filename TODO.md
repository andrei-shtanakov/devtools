# TODO — devtools (opened 2026-07-30)

> Role in the ecosystem: **home of the fleet agent** — it brings together the state of the
> polyrepo workspace and plans actions. It acts only **indirectly**: through PRs to other
> repos and `tasks.md` specs for spec-runner. READ-ONLY towards neighbour repos — invariant
> No. 1 in `CLAUDE.md`. The fleet's governance checkers live here (`check-plan-fields.py`,
> `check-contract-drift.sh`, `check-agent-id-conformance.py`,
> `check-graph-registry-drift.py`, `inbox.py`) and the `make` targets on top of them.
> Project overview and invariants — `CLAUDE.md`, `README.md`.
>
> The file was opened narrowly, for two items accepted by the owner (below). It is **not**
> the full backlog of the repo: the rest of the work was not moved here and was not derived
> from the code — every next item requires a separate owner's decision.

## Maintenance rules

- Invariant No. 1 implies a restriction on the **contents** of this file: an item here is
  work on devtools' **own** tooling. Work that the fleet agent is going to send to a
  neighbour repo is not an item of this plan: it is a PR or an `inbox` issue **there**
  (ADR-ECO-006).
- After a completed task — the task-list marker `- [x]` (exactly so, not a bare `[x]`: both
  the parser and `--selftest` recognise an item only as a list element) plus the PR number /
  commit hash.
- A task is no longer relevant — strike it through `~~...~~` with a note on **why**, do not
  delete it: the delta counters read a disappeared line as "closed".
- Item fields are inline tags `@owner:` / `@blocked_by:` / `@trigger:"…"`, all
  optional: an empty field means "unknown", and that is more honest than an invented value.
- We write a blocker in the **canonical** form `@blocked_by:todo://<repo>/<id>` — it is
  the only one that produces an edge in the dependency graph. The form `<repo>#<slug>` is
  transitional: it stays legacy however it is spelled (including when `<repo>` is the
  canonical manifest key), carries only `legacy_blocker_ref`, does not get
  `resolved_target` and does not become an edge. The checker itself lives here, so this
  file does not show the transitional form as an example.
- `@id:<node-id>` — the canonical identifier of an item (ADR-ECO-005 PF-2B): the lowercase
  grammar `[a-z0-9][a-z0-9._-]{0,63}`, from which the URI `todo://devtools/<id>` is built.
- **The tags and the substance of an item go on the same line as `- [ ]`**: the parser
  reads an item strictly line by line and does not see continuations below. Indented lines
  under an item are context for a human.

---

## CI of own tooling

- [x] Set up CI for this repo: the selftest/characterization suite and `make plan-check` in a mode that suits this repo @owner:github:andrei-shtanakov @id:ci-selftest-and-plan-check — closed by this branch's PR; acceptance = green CI on the PR itself
      Resolution of "a suitable mode" (2026-08-06, review of the launchd→CI move):
      DIFFERENT modes prove different things, more than one is needed. (1) PR-CI (.github/
      workflows/ci.yml): pytest (characterization + wrapper + sensor + fixture)
      + `plan-check-selftest` — proves that the TOOL and the plan-fields pin
      work, not the state of the fleet. Fixture mode — a pytest test on
      a synthetic workspace in a temporary directory (a `.git` directory — the
      checkout marker for discovery — cannot be committed), proves BOTH sides of the
      detector: clean=0 and stale=1 with PF-BLOCKER-STALE. (2) Local `make plan-check` —
      diagnostics of a specific workspace; `WORKSPACE ?=` is parameterised.
      (3) Scheduled fleet check (a clone of the set by the manifest into an ephemeral
      workspace) — a SEPARATE operation and a separate future item by the owner's
      decision, not included here. Actions are pinned by full SHAs.
      Rationale: the fleet's governance tool must check its own pin and its own
      production path automatically. Otherwise it gates neighbours more strictly than
      itself.
      Fact as of 2026-07-30: `.github/workflows/` does not exist at all (`.github/` holds
      only `CODEOWNERS`), yet there is something to check — `tests/test_characterization.py`,
      `tests/test_wrapper_smoke.py` and `check-plan-fields.py --selftest`.
      This is not hypothetical: bumping the `plan-fields` pin to 0.7.0 broke the
      characterization suite (5 failed, 2 passed) — the API of the `fleet` family began to
      accept `ManifestIndex` where the tests passed a bare `set[str]`. Only a manual run
      caught the divergence (fixed in PR #21, `8964aaf` + `55d044f`).
      "A mode that suits this repo" is not a caveat but the substance of the work.
      `make plan-check` is hardcoded to `--root ..` (`Makefile:49`) and reads the **whole**
      workspace: every neighbour repo checked out alongside, plus the umbrella manifest
      `ai-orchestrators-workspace/workspace-manifest.toml`. In a bare CI checkout of
      `devtools` alone none of that exists, so a workflow that simply calls
      `make plan-check` cannot work. Designing a fixture workspace (or an
      equivalent) is the work of the item itself, not a precondition for it.

## Freshness sensor of arch evidence

- [x] Freshness/drift sensor: upstream drift of steward's vendored prograph schemas + freshness of the WS-005 conformance evidence @owner:github:andrei-shtanakov @id:arch-evidence-freshness-watch — PR #26; acceptance in the context below
      Fulfils the scheduled obligation `todo://steward/arch-evidence-freshness-watch`
      ("outside this repo's CI" — here). The semantics come from the steward item: both
      vendored schemas + the WS-005 manifest/report pair; freshness by
      `snapshot.indexed_at`, not `generated_at`.
      The comparison is by recomputation — prograph does not publish a surface manifest,
      so the composition of the surface is ours: before recomputation, a separate check
      "upstream added a file under an unaccounted name" (the lesson of
      two-contract-guarantees / dispatcher#110).
      READ-ONLY (invariant No. 1): on red — an inbox issue in steward (ADR-ECO-006)
      with a stable deduplication key `arch-evidence-freshness-watch:<status-class>`,
      so that the daily run does not breed new issues; no automatic
      re-vendor.
      The result of a run is a durable status file: `host`, `started_at`,
      `completed_at`, `next_expected_at`, the resolved pins/manifest, the run
      status `clean|drift|stale|unavailable` (`stale` — evidence is
      missing/expired, `unavailable` — the comparison did not take place),
      the sensor version. Two layers of statuses, do not mix them: the sensor never
      writes `unknown` — it is a status DERIVED by the reader. Fail-closed lives with
      the consumer, not in the fact of the launch: the consumer (steward gate / digest)
      reads as unknown both `stale`/`unavailable` and a status file that is expired or
      missing by `next_expected_at` — a switched-off laptop
      cannot report by itself that launchd did not fire. This way the steward
      semantics "missing/expired ⇒ unknown, not clean" holds at
      both levels: the evidence and the sensor itself.
      The scheduler is launchd on the host machine, EXPLICITLY interim; the hybrid with
      GitHub Actions is deferred until this repo gets CI (see `@id:ci-selftest-and-plan-check`).
      Acceptance: two regular scheduled runs + four synthetic cases
      (drift / stale / unavailable / added-under-excluded-name) give distinguishable
      statuses; separately, a check of the reading side — an expired status is read
      by the consumer as unknown, not as the last green.
      Acceptance passed 2026-08-06: two regular launchd runs (08-05 and 08-06,
      at 09:40 local time) in launchd.log, both clean; the reader clean/exit 0;
      synthetics — 35 tests of PR #26. Telling: prograph master moved off the pin
      (8deb730 → efb4a5d), the status stayed clean — the sensor compares the files
      of the contract surface, not commits (two-contract-guarantees, "files,
      not manifests"). The steward obligation is closed by a counter PR there.

## Enforcing the review stop rule

- [ ] The calling loop enforces the review stop rule mechanically, not in prose: a targeted recheck only after a blocking finding, non-gate findings do not open a round, the targeted mode `--base <last reviewed head>` @owner:github:andrei-shtanakov @id:review-loop-limit-enforcement @epic:eco.tooling
      Accepted from devtools#256 (`from: steward#170`). The canon is prograph-vault
      `authored/rules/git-workflow.md`, stop rule (vault#135, closed):
      steward is the source of the contract, devtools is the place of enforcement.
      **Done by PR #257:** the limit of 1 full + 1 targeted as a barrier in
      `review-pr.sh` (fail-closed, exit 2), counting by actual model
      calls (`--dry-run` pays, the fingerprint and `--use-verdict` do not),
      charging for a verdict that took place, bypass only by
      `--budget-override '<reason>'` with a record in the journal and in the header of
      the published verdict; the regular flow is moved to one paid call
      (`--write-verdict` → `--use-verdict`).
      **Done by PR #259:** (1) "a new round only after a blocking
      finding" mechanically — the verdict code of the previous round is written to the
      journal, and after an approve no round is opened (the threshold is computed by
      `apply-threshold.sh`, the agent does not classify findings); (2) targeted
      (3) `CLAUDE.md` refers to the vault canon as the SSOT.
      **Targeted recheck (`--targeted`): the design was fixed at the source and
      finished 2026-09-21** (devtools#260, PR #281). The first edition was
      wrong, and the owner withdrew its approval explicitly: «отревьюированная с
      отказом голова не становится доверенной базой» ("a head reviewed with a refusal does not become a trusted base"). It was cut out of #259 after three review rounds, each of which gave
      a blocker; all four defects are closed in substance, not by a patch:
      (1) the base is given ONLY by the strict parse of the marker, which was already
      in master and marked "the consumer is #260" — no second, weaker parse was
      introduced; (2) an empty range refuses BEFORE the kit is called, otherwise the kit
      would exit with zero and the wrapper code would publish an approve on top of a delivered
      request-changes; (3) the no-op of the fingerprint fix is cured structurally — the
      base became ONE variable `review_base`, computed before the fp block, instead of
      the literal `--base origin/<base>` in two places that had to match by
      agreement; (4) the verdict body names the narrowing.
      Beyond the request — two ancestor guards (the object is not present locally / not
      an ancestor of the head) with DIFFERENT messages: otherwise the operator cannot
      tell rewritten history from "nothing to compare".
      Tests on the fp stand, as required. Telling: three of them were
      green before the implementation — an unknown flag also gives code 2 and also does
      not call the kit — so every refusal is tied to its own text.
      Mutations: the fp call back to the full base (that very historical
      no-op), the empty-range guard removed, the disclosure removed — each
      fails exactly its own test.
      **Round 1 of the terminal review found two blockers, both fair and both
      closed — they will survive the rework.**
      The first: I checked the emptiness of the range by sha equality — that is a proxy,
      not a property. `git commit --allow-empty` (a common way to restart checks) and
      a "commit + revert" pair give different heads with an identical tree,
      and the approve would go on top of a delivered request-changes — exactly the
      outcome the guard was supposed to close. Now the check is by
      content (`git diff --quiet`).
      The second is deeper: the review scope was classified by the FULL
      range, while the kit received the narrow one. A fix that touched only prose gave
      `scope=code` at the wrapper code, «всё отфильтровано» ("everything filtered",
      code 5) at the kit, and
      that degenerates in the fp branch into `die 3` «ревьюер не отработал» ("the
      reviewer did not run") — a false cause. Narrowing the base broke exactly that
      consistency of the wrapper code and the kit for the sake of which devtools#270 passes
      `REVIEW_SCOPE_RULES` to the kit: the rule stayed common, but the range diverged.
      The classification call moved below the computation of the base and counts by
      `review_base`.
      **Round 2 stopped the work.** The blocker: narrowing the base moves the kit's
      trust boundary inside the PR — from `merge-base(--base, head)` the kit takes not
      only the diff range but also the `.gitattributes` declaration
      `linguist-generated` (declared paths are cut out of the diff, the model does not
      see them) and the curated context `.github/codex/review-context.txt`
      (fed to the model as authoritative rules). The previously reviewed
      head lies ON THE PR BRANCH, so both inputs move inside the code under
      review: declare `*.py linguist-generated` by a commit before the reviewed
      head — the narrow diff is entirely "generated", the kit exits with zero, an
      approve on top of a delivered request-changes. The kit states the principle itself
      (`local.sh:1125`): «из merge-base читается только то, что УЖЕ ПРОШЛО
      РЕВЬЮ» ("only what HAS ALREADY PASSED REVIEW is read from the merge-base"); my
      argument "the previous head was reviewed" does not work — that
      round ended in a REFUSAL.
      The second blocker: the `scope=prose` branch exits with zero before the barrier,
      that is, `--targeted` after an approve would pass without `--budget-override` —
      contrary to the statement that I added to `CLAUDE.md` in the same PR. The fifth
      case in the session of "the statement is wider than what is enforced".
      **Owner's decision 2026-09-20:** do not ship, fix the design at the
      source — request steward#181 (split `--base` into the diff range and
      `--trusted-base`). The option "repeat the kit's rules in the wrapper code" is rejected:
      a second definition of the same rules. In the fixed design the budget barrier
      must be enforced BEFORE any successful exit, including `scope=prose`, and
      the prose attestation must name the checked range and make no
      statements about the whole PR.
      The budget of #281 is exhausted; no new PR is opened to reset it —
      the next round is opened by the owner with a reason in `--budget-override`.
      **Fix (2026-09-21).** ONLY the diff range is narrowed: the kit
      gets `--trusted-base origin/<base>`, delivered by steward#181 and
      arrived with re-vendor #283. A kit without this flag is a refusal, not a
      narrowing (feature-detect by the grep technique, as with `--fingerprint-only`):
      narrowing on a kit that lags behind is exactly the blocker of round 2.
      The budget barrier is moved into a function with ONE point of definition and in
      targeted mode is called IN the prose branch — it exits with zero. But not
      before it: round 3 showed that a barrier before the whole block breaks
      the regular two-phase flow, because above it lie the fingerprint and
      `--use-verdict`, which are not limited by the budget by contract. The placement
      is pinned from BOTH sides: move it back up — the two-phase flow test goes red,
      remove it from the branch — the test "no round after an approve" goes red. For an ordinary run the place is as before — after the fp block: the fingerprint
      and inheritance are free, and the prose branch fires only when
      the whole PR is prose (owner's decision 2026-09-21, both sides
      are fixed by tests).
      Prose in a narrowed range gives a REFUSAL, not a scope attestation:
      the attestation states "this PR does not require a paid review", and under
      narrowing this statement about the tail would be passed off as a statement about
      the whole PR. A refusal has one meaning, an attestation has two.
      The marker format was not touched (owner's decision 2026-09-20): an extra field
      would make the targeted verdict a "miss" for the strict parse, and the stop rule
      would stop seeing it. Distinguishability is given by the flag itself, `review_base`
      with the corresponding fingerprint and the verdict text.
      A consequence of the rule, noted in `CLAUDE.md`: a new head after an approve
      does not by itself give a round — the limit is per PR.
      Edits of `review-pr.sh` are a harness path: the agent does not review them from
      the tree under review and does not merge them, the merge is by a human.
      The adjacent debt #258 is closed 2026-09-20 (this branch's PR): the barrier exit
      code **6** is common for budget exhaustion and the stop rule, because
      both refusals are cured by one owner's decision and must be read by the loop
      in the same way. Previously both went with code 2: S6 posted "the instrument did
      not run" to the PR (a false cause), and `accept_pr` advised "work through the
      findings and repeat" — advice that cannot help, since the journal
      is keyed by `slug#pr` and a new head does not open a round. Five
      is skipped deliberately: it is the kit's code «всё отфильтровано как проза»
      ("everything filtered as prose"),
      and a second meaning for the same digit would reproduce exactly the confusion for
      the sake of which the code is being separated.
      **Owner's decision 2026-09-20: the automatic loop does not bypass the budget
      at all.** `Ops.review` gets no flags (`review_fresh` removed 2026-09-30) —
      the barrier exists so that overspending is a human's decision with a named
      reason; a loop that passes the override itself would decide for the owner.
      The stop is addressed to a human and is worded so — by one constant
      `REVIEW_BARRIER_STOP` for the runner and `accept_pr`, otherwise the two texts
      would drift apart. The text names BOTH causes of the barrier: code 6 comes from two
      independent checks, and the stop rule stands BEFORE the journal is consulted,
      that is, it fires even when the budget is not exhausted (and on another machine
      the journal is empty altogether — it is local). The first edition stated
      "The budget is exhausted" as a fact and reproduced exactly the defect that
      the item fixes, one floor up; caught by the terminal review of the PR.
      The barrier branch stands BEFORE `in (2, 3)` and before the reset branch: an
      unrecognised code would tear down `gate-candidate`/`push`/`ready`, that is, would
      force replaying the content gate because of a barrier that has nothing to do
      with the content. This is a separate statement and is fixed by a separate test.
      The routing is edited in TWO places — the primary run and the fresh one after
      auto-refutation: editing one would leave the other lying.

## Scheduled fleet plan-check

- [ ] Scheduled fleet plan-check: a DAILY run of the real cross-repo checker over a fresh clone of the fleet @owner:github:andrei-shtanakov @trigger:"после появления общего scheduled-run status/freshness-контракта в переходе launchd→CI" @id:scheduled-fleet-plan-check @epic:eco.tooling
      Owner's decision 2026-08-06. The role ≠ Robin (invariant No. 2 is observed,
      the difference is named): Robin daily EXPLAINS potential stagnation
      in prose; plan-check checks the full PF contract BY MACHINE and gives
      a reproducible verdict/exit code — observability → enforcement
      evidence. DAILY, not weekly: a weekly window is too large for
      PF-BLOCKER-STALE (an erroneous dependency would hold up work for six
      days); clones of public repos and the run are cheap.
      Mechanics: the workflow reads workspace-manifest.toml, clones
      the declared set into an ephemeral workspace, runs
      `make plan-check WORKSPACE=$tmp` (the parameterisation already exists).
      Limiters of v1: a red Actions run + job summary + artifact, WITHOUT
      automatic cross-repo issues; workflow_dispatch for a manual
      run; concurrency cancel-in-progress; an independent reader checks
      the freshness of the last run and derives unknown when the schedule is silent;
      Robin reads this machine verdict and does not recompute the PF semantics.
      The trigger is DELIBERATELY not tied to the removal of the launchd plist: these
      are different obligations; what must be common is the way of publishing and of
      controlling silence (the status/freshness contract from the launchd→CI move), not
      an artificial dependency on deleting the plist.
      The trigger FIRED 2026-08-08 (the envelope contract + the workflow pattern —
      the launchd→CI move is complete). Implementation: `clone_fleet.py` (a clone
      of the set by the manifest; shared git_dir are deduplicated; an unavailable
      remote = a loud exit 3 — a silently reduced surface would read
      as clean) + `.github/workflows/fleet-plan-check.yml` (cron 06:20
      UTC, envelope `fleet-plan-check-run/v1`, the verdict only by the checker's
      exit). A live ephemeral smoke on the real manifest: 15 clones,
      0 failed, plan-check 0 err/0 warn. Acceptance before closing the item:
      dispatch-smoke + synthetic=stale (a red run + PF-BLOCKER-STALE in the
      log + envelope/artifact) + two regular cron runs; then
      a reader request to robin (an extension of the robin-runtime#42 pattern).

## State of issue blockers (the return arm of ADR-ECO-006)

- [x] Resolve the state of issue blockers `@blocked_by:<repo>#<number>` through GitHub: a closed/merged target of an open item → PF-BLOCKER-STALE @owner:github:andrei-shtanakov @id:blocker-issue-state-resolution — PR #41; acceptance in the context below
      Accepted from inbox issue devtools#40 (the slug matches; the initiator is
      prograph-vault, the cross-repo-waits rule, PR #72 there). Before this the
      issue form was matched only textually by the slug graph — its STATE was not
      resolved, and the recipient closing the inbox issue did not wake the initiator:
      the return arm of ADR-ECO-006 existed only for todo:// edges.
      The implementation is in the `check-plan-fields.py` wrapper itself, not in the
      package (plan-fields lives in dispatcher, a neighbour is read-only): the numeric
      fragment of the ref = issue; owner/name — from the manifest's `repo_url` (SSOT, no
      guesses); the state — `gh issue view --json state`. Issue refs are removed
      from the legacy slug graph (exclude) and from the canonical
      PF-LEGACY-AMBIGUOUS noise: the form belongs to the issue resolver. A live
      smoke showed that gh resolves PR numbers too (state MERGED) — MERGED
      also ends the wait, stale = everything that is not OPEN.
      Fail-honest (two-contract-guarantees): an unavailable resolve — no gh /
      auth / network / repo_url — gives an explicit warning
      [DT-ISSUE-STATE-UNAVAILABLE], not clean. An open issue →
      waiting-by-blocker; a closed one → an ERROR of class PF-BLOCKER-STALE +
      movement stale-condition, on a par with a todo:// edge.
      Acceptance (synthetics from the issue): closed→ERROR, open→waiting-by-blocker,
      unavailable→an explicit UNAVAILABLE — tests/test_issue_blockers.py +
      an extended `--selftest`; the resolver is injected, the network is not used in
      tests. Close devtools#40 after the merge — that is the signal
      to the initiator.

## Plan fields grammar

- [x] Normalise `@owner`: typed operational semantics and separate fleet reporting @owner:github:andrei-shtanakov @id:owner-grammar-semantics — ADR-ECO-005a + plan-fields v2/v0.8.1 + this PR
      The canon distinguishes `github:*`/`github-team:*` (`human-owned`),
      `repo:<manifest-key>` (`repo-owned`), `TBD`, absence, invalid owner and
      unknown repo owner. The governance `owner_role` of DEC-007 remains a separate
      plane. Devtools removed the local `STRICT_OWNER`, uses the public
      `plan_fields.parse_owner()` and publishes ownership/movement totals plus
      the full matrix. Trigger/blocker does not change the owner bucket; the sum of
      the matrix equals the number of open items. No mass assignment of a personal
      handle was done: the honest `missing + actionable` is kept for the next triage;
      known legacy values are migrated by separate small PRs after Robin's delivery.

- [x] Catch reliance on an entity being deleted: an item must not be built on what another item of the graph deletes @owner:github:andrei-shtanakov @id:plan-check-deleted-dependency @epic:eco.plan-fields — `todo-context` warning + fleet measurement
      An item must not rely on an entity or path that another item of the same
      graph deletes; the check matches the item's LINE AND ITS BODY (what
      `todo_context` returns as `source_line` + `body`), without introducing a
      new tag. The "body" alone would not be enough — proven by a measurement on
      live input, see below.
      The live input on which the finding was born (review of PR #131, round 2):
      `@id:worker-harness-layer` prescribes building the adapter by generalising
      `scripts/harness/claude-review`, while `@id:review-harness-shim-removal`
      commits to deleting that shim. Both are open, both are in devtools, and the
      `@blocked_by` graph does not connect them — the contradiction is visible only
      to a human who has read both bodies.
      Two refinements from the review of PR #132 on this same item, both by
      measurement, not by reasoning. First: the deleting item does NOT name the
      path, it says "the claude-review shim" by bare name, so the anchor is a path
      from one item, and in the second one the path OR its basename is searched for.
      Second: the sides live in DIFFERENT places of the item —
          worker-harness-layer          in body=True   in line=False
          review-harness-shim-removal   in body=False  in line=True
      that is, one has to search both in the line and in the body; the "bodies
      only" criterion would have missed its own motivating case. Basename and line
      together are noisier, so the "relies on" × "deletes" pair remains mandatory,
      and the threshold is decided by measurement.
      Why without a new tag: the entity (`claude-review`) is already named in the
      body of both items, and demanding a third tag from the author would mean
      asking them to declare by hand what is already written — exactly the mistake
      that was rejected in `todo-context` (extending the grammar for
      `@spec:` was not needed: the indented body gave the coverage, 157 of 169
      "rich" items).
      Why this is not `check-plan-fields` in its present form: the `plan-fields`
      package reads an item STRICTLY line by line and does not see continuations
      by design (ADR-ECO-010 D3) — that is, it does not have the bodies that need
      to be matched. They are read by `todo_context.read_body`, and that is a
      devtools-side syntactic parse of the same file that returns nothing into the
      graph or the tags. So the check lives on the devtools side on top of
      `todo_context`, not in the package, and the fields contract does not change.
      Problem statement (what to define before implementation): (1) what counts as
      an "entity" — start with paths of the form `<dir>/<file>` occurring in the
      body, as the most verifiable form of anchor, but also search the second item
      for the basename — otherwise the live case slips past; (2) what counts as
      "deletes" — a verb in the body is unreliable, an intersection is more
      reliable: item A names path P, item B
      names P or its basename and its line/body speaks of deletion; (3) noise threshold:
      two items mentioning one path are the norm (this is what any
      joint work looks like), only the "relies on" ×
      "deletes" pair should be a finding; at the same time the "relies on" side is
      NOT yet defined, and the first candidate to fire will be this very item — it
      names both the path and the deletion while describing them. A meta-item
      speaking ABOUT the rule is a mandatory negative test of the implementation;
      (4) severity: this is a warning to the plan's author, not a CI gate —
      the contradiction may be deliberate (generalise first, delete later), and
      then a way to mark it is needed, like `[waived]` in `salvage_scan`.
      The first step is a measurement across the fleet: how many such pairs exist
      today. If there are only a few, the check can remain a `todo-context` report
      rather than a separate checker — that is cheaper and more honest than
      opening a sensor for one case.
      DONE by the first real execute run of `todo_worker` (2026-09-05).
      The measurement answered its own first step: across the fleet there is
      EXACTLY ONE pair — `worker-harness-layer` is built on
      `scripts/harness/claude-review`, which `review-harness-shim-removal` commits
      to deleting. Therefore this is a `todo-context` report (the `plan_risks`
      field in the pack), not a new sensor: opening a checker for one case is more
      expensive and less honest, as the item itself assumed.
      Shape of the finding: the "relies on" side and the "deletes" side require a
      VERB of intent, not the mere proximity of a path — otherwise any item that
      mentioned the file would become a side of the pair; the deletion and the
      entity must stand on ONE line (a local statement, not two paragraphs); a
      negation before the verb («не удалять», "do not delete") removes the
      finding; a meta-item describing the rule itself is excluded — otherwise it
      would be the first to fire; the relaxation is `[waived]` in the line or body
      of either side.
      Verified by me independently of the agent's report: 688 tests, the
      measurement reproduced, the pack costs 0.6 s. Edits after the run: 5 lines
      over 88 characters were folded, and two pieces of the README that the agent
      had shortened were restored (about docs referring to `@id`, and about how
      `execute_allowed` differs from the state of a source).
      Round 1 of the review found what both the agent and I had missed. BLOCKER:
      the number of "pairs in the fleet" was counted only over the cloned repos —
      a count over what was READ, presented as a count over the fleet, that is,
      the module's own failure mode; the report now carries `unread_repos`. Plus:
      the negation guard fired without a word boundary («вполне», «в плане» end
      in «не» ("not") and silenced the finding); `[waived]` was searched for in
      the whole text, so an item was silenced by a QUOTE of the marker in prose —
      now only a marker on the item's line counts; and (Copilot) `read_item`
      re-read `TODO.md` for every node — a per-repo cache removed the quadratic
      cost, the pack became twice as fast (0.62 → 0.33 s).
      My own test for the waiver exposed one more defect of the agent: the anchor
      was taken ONLY from the body, although the item's refined criterion (PR #132,
      round 2) requires the line AND the body. Fixed; the measurement did not
      change after the extension — there is still one pair.
      Round 2 exposed the main thing: our only pair was being found by the words
      «не строится» ("is not built") some fifty lines away from the path — THE
      RIGHT ANSWER FOR THE WRONG REASON, because the "relies on" side was checked
      over the whole text without locality and without the negation guard, whereas
      the "deletes" side had them. Now both sides are judged by one function,
      `_states_intent`. And the meta-guard guessed by keywords, having been fitted
      to a synthetic test: on the repo's real meta-item it returned False. The
      guessing is removed, the meta-case is silenced by the same explicit
      `[waived]` as a deliberate contradiction — the author declares, the
      heuristic does not guess.
      Along the way two defects were found that were not in the findings: the verb
      forms were narrow («обобщение» ("generalisation") did not match, nor did
      `удалён`/`удалим`/`удаляем`), and a path at the END of a sentence did not
      match at all — the full stop fell under the tail prohibition; the tail is
      now as in `_ID_TAIL`. After all the edits the measurement is the same —
      one pair, but found on the line «Адаптер — …, обобщение `claude-review`
      на обе песочницы» ("The adapter — …, a generalisation of claude-review to
      both sandboxes"), that is, by a real statement.
      Round 3 (approve): the marker accepted only the bare `[waived]`, while the
      house form carries a reason — `[waived: …]`, as in `salvage_scan`; that is,
      the documented emergency exit would not have worked with the repo's own
      convention. Plus: the negation guard judged only the FIRST occurrence of the
      verb in the line («не удаляем сейчас, но удалим после», "we do not delete
      now, but will delete later", was lost), and `render` crashed with a
      traceback on a pack with `plan_risks: null` instead of answering.
      Round 4 caught my own round 3 fix turning against itself: having made
      `render` tolerant of `plan_risks: null`, I started printing «пар во флоте: 0»
      ("pairs in the fleet: 0") — the UNMEASURED as measured and clean, that is,
      the very failure mode the module is written against. Now it says
      «не измерено» ("not measured"). Plus:
      `fleet_pair_count` counted triples (support, deleter, path), inflating the
      measurement for the sake of which the item was opened — pairs of items are
      counted; and the cache covered only the parse, while `read_body` re-read the
      file for every node — the pack costs 0.62 → 0.24 s.

- [x] A tag on a continuation line is invisible to the instrument: raise PF-ID-MISSING, keep the detector narrow @owner:github:andrei-shtanakov @id:tag-placement-mid-line-blind-spot @epic:eco.plan-fields — PR of this branch
      Acceptance of the prograph-vault inbox request (devtools#107, 2026-09-01).
      Found by them: `make plan-check` reported 0 error / 0 warning, and yet
      four actionable items had no readable `@id` — the tag stood AFTER prose
      on a continuation line. Such an item cannot be referenced by `todo://`,
      cannot be made a blocker, and its disappearance is read by the delta counters
      as "closed". Two instruments see different halves and neither surfaces:
      `check_tag_placement` looks for a tag that OPENS a line (devtools#57,
      the impresario incident), while `PF-ID-MISSING` from the package is deliberately
      hidden by `_canonical_line` as a coverage note.
      The request left the fork to us: widen the detector (the cause) or raise
      PF-ID-MISSING (the consequence). DECIDED BY MEASUREMENT 2026-09-04, not by taste:
          tag OPENS a continuation line (caught today):            10
          tag AFTER prose on a continuation (blind spot):         75
            of them with @id:                                      48
          PF-ID-MISSING across the fleet:                         0
      The zero here does not contradict the premise of the request: those four items
      are already fixed at home (`dispatcher#228`, `steward#146`), and the request
      itself says so — "a request about the instrument, not about the debt". There
      is no symptom today, which is why raising the consequence adds no noise
      (review of PR #137).
      That is, "a tag in any position" would give 48 false positives at once — and
      this is exactly the class the detector's docstring warns about ("prose
      legitimately MENTIONS tags all the time"): item bodies refer to
      other items' `@id` constantly, including my own. And the consequence is caught
      cleanly: PF-ID-MISSING is 0 today, so raising it into the report will not add
      a single line of noise.
      To do: (1) remove `PF-ID-MISSING` from the `_canonical_line` silencer and
      carry it into the policy output; (2) enrich the finding with a locator of the
      CAUSE — when an item without `@id` has a tag found on its continuation line,
      name the line number: the detector stays narrow, and the message answers "why";
      (3) tests: an item without `@id` with a tag on a continuation → a finding with
      the locator; an item WITH `@id` whose body mentions other items' `@id` →
      silence (anti-regression for those very 48).
      DONE: `PF-ID-MISSING` is emitted as a warning (not an error — the severity is
      chosen conservatively: the finding is new, and the fleet check is not a PR
      gate), the cause locator is added as a separate function `stray_tag_line`,
      which is NOT a detector — it only enriches a finding that has already fired,
      so the 48 live mentions stay silent. Verified: the fleet is 0 error / 0
      warning as before, a synthetic item without `@id` gives "has no @id (line 3);
      stray tag on continuation line 4".
      The locator is pinned by a mutation — removing its call fails a test. The
      review of PR #138 removed two rough edges: the message was in Russian, whereas
      all findings of this file are in English (Copilot), and the locator matched a
      tag without a boundary — a quote in backticks was declared a strayed tag,
      although item bodies quote other items' `@id` constantly.
- [x] Validation of `[tools.*]` pins in check-release-drift @owner:github:andrei-shtanakov @id:release-drift-tools-pins @epic:eco.plan-fields — both halves: PR #139 (home copy) + ws#31 (umbrella gate)
      Acceptance of the prograph-vault inbox request (devtools#105, 2026-09-01) —
      they asked for EXACTLY an item with an `@id`, not a deadline and not an
      implementation.
      The fact is verified: `check-release-drift.py:190-191` walks only `cores` and
      `apps`, while the umbrella manifest has 5 `[tools.*]` sections (devtools,
      ecosystem-kb, robin-toolkit, spec-runner-vscode, kapelle). Nobody checks
      their pins, and this goes unnoticed because the detector never reaches the
      section.
      Why they need it: `todo://prograph-vault/adr-eco-004-deferred` waits for batch-2;
      §6 is expressed by an edge, but there was nothing to express §5 with — the gate
      lives in the umbrella, and
      `todo://ai-orchestrators-workspace/…` does not resolve (the umbrella is not a
      manifest entry, the answer is PF-BLOCKER-REPO-UNKNOWN). So §5 rests on a
      `@trigger`, which wakes nobody. With this `@id` they will put a real
      edge `@blocked_by:todo://devtools/release-drift-tools-pins`.
      That is, the value of the item is not only the validation of pins but also
      that it turns an inscription into a channel.
      As a separate consequence the request notes: the copy of the tool in the
      umbrella (`ai-orchestrators-workspace/ci/check-release-drift.py:188-189`) has
      already diverged by md5 from the home one. To synchronise them or to declare
      one a derivative is our decision, it does not belong to this request, but it
      cannot be passed by: fixing pins in one copy of two means fixing by half.
      DONE in the home copy. The measurement decided here as well: merely enabling
      the section would have given 4 new warnings, and NOT ONE about a pin — all are
      `no_pyproject_version` for components that are not Python packages
      (kapelle — Elixir, spec-runner-vscode — TypeScript, robin-toolkit — "no
      pyproject", ecosystem-kb — an Obsidian vault; all of this is recorded in the
      manifest itself). A component with `publish=none` has no release version to
      diverge from, so for it this is `info`, not `warn`; for a published one it is
      still `warn` (anti-regression by a test). The downgrade criterion is narrow
      ON PURPOSE — the `tools` section AND the physical absence of the file: the
      first version hung it on `publish != "pypi"`, and that marks ALL 15 apps, that
      is, real Python packages silently lost the warning. Latent: today all apps
      have their pyproject in place, so the run showed nothing — it was caught by
      the review of PR #139, as a blocker. Result of the run: `error=1
      warn=3` — exactly as before the edit — plus `info=4`. The pins of the five
      tools are now checked: the schema, `install=git-sha` without `sha` → error,
      tag/lock consistency.
      WAS LEFT UNDONE (resolved by ws#31, 2026-09-05): the copy in the umbrella
      (`ai-orchestrators-workspace/ci/check-release-drift.py`) runs in the
      required gate `drift`, and the umbrella is a separate repo
      (`git@github.com:andrei-shtanakov/ai-orchestrators-workspace.git`), we may
      not edit its files. Until the copy is updated, the gate still does not see
      the section. The divergence of the copies that the request warned about was
      checked and turned out to be documented and the only one — the default
      manifest path for the umbrella layout («это единственная дивергенция от devtools
      master», "this is the only divergence from devtools master"), the logic has
      not drifted apart. A cross-repo request to the umbrella was NOT opened:
      owner's decision.
      CLOSED 2026-09-05: the second half is delivered (ws#31, owner's merge).
      The cross-repo edit was initiated by the owner — without it, it would have
      stayed hanging in the TODO and been forgotten. The `drift` gate now catches a
      bad tool pin, and this is proven, not claimed: on a manifest with the `sha`
      of robin-toolkit removed the old copy gave code 0, the new one gives 2; on
      the real one —
      0 (`error=0 warn=0`).
      Along the way the outdated statement "release-drift does not read this
      section", which lay in THREE layers, was removed: `ci/README.md`, the header
      of the manifest section and the per-line comments of the entries. Each review
      round exposed the next layer; a grep confirmed that no occurrences remain.
      The umbrella was merged by the owner: `ai-prosto` has read-only rights there,
      and a merge from the main account would have recorded the agent's work as
      human, zeroing out `merged_by` — the observable discriminator of the audit.

## Check 2 gate on the agents-catalog dev mirror

- [x] Decide the fate of Check 2 over `_cowork_output/contracts/agents-catalog.toml` — a mirror without an owner repo @owner:github:andrei-shtanakov @id:check2-cowork-mirror-gate — PR #37, option (b)
      Owner's decision 2026-08-07: **option (b)** — Check 2 is narrowed to
      `arbiter/config/agents-catalog.toml`. Rationale for the choice: the mirror lies
      outside the atp-platform repository, so its release step cannot own a file in
      someone else's workspace reliably and atomically — option (a) would have
      created a fictitious owner and brought back the same "red with no addressee".
      Resulting contract: only the vendored copy belonging to arbiter is gated;
      `_cowork_output/contracts/` remains a communication snapshot WITHOUT a
      freshness guarantee; its drift no longer fails conformance. A lagging copy can
      be updated separately — that is no longer a condition of a green checker.
      Opened by the owner's decision of 2026-08-07 (maintenance rule: every item is
      a separate decision). The item is about OUR OWN tool — `check-agent-id-conformance.py`,
      not about editing a neighbour repo.
      Fact as of 2026-08-07: the checker is red on `[2] workspace-mirror (contracts/)
      drifted from SSOT`, and this is a CORRECT firing. The mirror lagged: the SSOT
      `atp-platform/method/agents-catalog.toml` was updated 2026-07-16
      (atp-platform#253), the copy in `_cowork_output/` — 2026-07-14. The divergence
      is substantive, not cosmetic: `opencode` in the SSOT is already `routable = true`
      (PROMOTED 2026-07-03, gate 003a D4, rank 0.915), in the mirror it is still `false`
      with the comment "flip only after the crossover" — that is, the mirror shows
      a lifted restriction as being in force.
      Re-vendoring removes the redness once, but not the problem. By ADR-ECO-003b
      (line 111) `_cowork_output/contracts/` is "a dev mirror, NOT the source";
      it lives in the root repo, where there is no PR flow, and is assigned to
      nobody. So it will lag again at the next edit of the catalog, and Check 2 will
      go red cyclically — the signal will be devalued, and a devalued gate is worse
      than an absent one.
      The fork: (a) assign the re-vendoring of the mirror to the catalog's release
      step on the atp-platform side — the artifact gets an owner, the gate is
      meaningful;
      (b) remove the dev mirror from Check 2, check only `arbiter/config/`, which
      does have an owner — the mirror remains a communication artifact without a
      gate. Option (b) narrows Check 2 to one copy: this is a deliberate loss of
      coverage, not a simplification.
      Acceptance: Check 2 either gates an artifact with a named owner and an update
      procedure, or stops gating it — but does not remain in the state
      "red with no addressee".
      Acceptance passed: `check-agent-id-conformance.py` gives exit 0, all five
      checks are green, `[2] vendored copies match SSOT byte-for-byte (arbiter)`.
      The narrowing masked nothing: the arbiter copy matches the SSOT
      byte for byte — the only red was the drift of the mirror.

## SSOT conformance fixtures of the catalog (PP-103 acceptance (b))

- [x] SSOT set of catalog conformance fixtures for three loaders (Maestro / ATP / arbiter) under a single owner path @owner:github:andrei-shtanakov @id:catalog-conformance-single-owner — PR #44 (the set, merge 2a5c154) + PR #45 (waiting) + PR #46 (closure); acceptance in the context below
      Accepted from inbox issue devtools#43 (initiator — impresario, PP-103
      acceptance (b), the slug matches). Formalises an owner already recorded:
      arbiter marked its item `@owner:repo:devtools`
      (`@id:catalog-conformance-fixtures`); the Maestro shared-PyPI-lib
      (`@id:catalog-loader-shared-lib`) remains a separate option and is not
      blocked by this path.
      Implementation: `contracts/catalog-conformance-fixtures/v1/` — fixtures
      (valid / invalid V1–V5 / warn V6–V7 / parse-error), machine-readable
      `expectations.toml` (+ pathres scenarios of the `$ATP_CATALOG` layer per
      ADR-ECO-003b D2), `manifest.json` (sha256 + tree_sha256 — the pin surface
      for copy-integrity of consumers), a README with the semantics of the classes
      and the recorded divergences of the loaders as of 2026-08-17.
      Owner-side QA: `check-catalog-fixtures.py --check` — a stdlib
      reference validator of V1–V7 executes every expectation locally;
      tests/test_catalog_fixtures.py also proves the non-vacuity of the checker.
      Outside v1 on purpose: XDG layers (until maestro xdg-catalog-path),
      the negative case one-vendor-per-model (Maestro
      models-duplicate-vendor-detection), alias/precedence (shared-lib).
      Readiness conditions (from the issue): (1) the set is published with a
      version/pin —
      PR #44, merge 2a5c154 (2026-08-17); (2) three suites are green on one
      set — the wiring issues maestro#188 / atp-platform#292 / arbiter#74
      (slug catalog-conformance-wiring) were closed COMPLETED 2026-08-18:
      maestro PR #189, atp-platform PR #293, arbiter PR #75 — all merged with
      green CI, the vendored copies with a PIN on 2a5c154 + manifest.json
      reconciled on master of all three; (3) fail-closed is observable — owner-side
      tests/test_catalog_fixtures.py; arbiter additionally verified the cases
      by mutations (disabling V1–V7 one at a time turns exactly its own case red).
      Acceptance bonus: the set immediately found a real divergence — the mandatory
      `harnesses.*.shim` in the arbiter schema (not part of V1–V7; became Option,
      arbiter#74). The reverse arm showed itself too: closing the three
      wiring issues gave exactly 3×PF-BLOCKER-STALE here — "the wait is
      delivered", the tags were removed by this PR. devtools#43 is closed as a
      signal to the initiator (ADR-ECO-006).

- [x] Additive extension of v1: cases for an empty harnesses plane and V7-only-kind @owner:github:andrei-shtanakov @id:catalog-conformance-v1-gaps — PR #48 (cases, merge 2533ff7) + PR #49 (waiting) + the PR of this item (closure); devtools#47 closed
      Accepted from inbox-issue devtools#47 (initiator — maestro, from its
      wiring analysis maestro#189; the slug matches). Two forks where v1 did
      not make a decision and loaders could diverge silently.
      Canon decisions (rationale — the README of the set, section «Пограничные
      решения» ("Borderline decisions")): (1) an empty `[harnesses]` plane with
      non-empty `[[agents]]` → V1 fail-closed (matches the actual behaviour of
      ATP and arbiter; the wording of V1 leaves an empty table nothing
      declared; `harnesses` is optional — no scaffolding header is needed); an
      empty plane without agents is valid. (2) V7 gets a kind-only fixture:
      the old one varies status+kind at once and pydantic loaders pass it by
      schema on status, without having checked kind.
      Fixtures: invalid/v1-empty-harnesses.toml, warn/v7-unknown-kind.toml;
      the manifest is regenerated (14 files); the canon is pinned by the
      regression test test_empty_harnesses_plane_is_fail_closed. Maestro
      declared both fixtures red on its side in advance — this is the working
      mode of the set.
      Acceptance (from the issue): cases in v1 + manifest — DONE: PR #48,
      merge 2533ff7 (2026-08-18); consumers update the pin with a deliberate
      PR and show the new negative cases red on acceptance —
      the waiting = the @blocked_by tags above: pin-bump issues maestro#192 /
      atp-platform#294 / arbiter#76 (the slug of all of them is
      catalog-conformance-pin-bump-v1-gaps, pin 2533ff7) were opened
      2026-08-18. A closed issue at a neighbour will give PF-BLOCKER-STALE —
      check its suite and remove the tag; after all three, close the item and
      devtools#47.
      arbiter#76 ACCEPTED 2026-08-18 (PF-BLOCKER-STALE fired, the tag removed):
      PR #77 merged 84114ef, CI green, PIN on master = 2533ff7, both new
      cases checked by mutation, the loader was not edited.
      maestro#192 and atp-platform#294 ACCEPTED 2026-08-18 (the second
      PF-BLOCKER-STALE ×2, the tags removed): maestro PR #193 merged 0285bcd —
      chose to FIX both forks, not to stay red (empty plane →
      V1 by "the key is declared"; kind — against the interim HARNESS_KINDS
      until vocabulary.toml); atp-platform PR #295 merged 6509727 — V7-kind
      became CatalogWarning. PIN of both is 2533ff7; maestro CI is fully
      green, at atp on the merged commit a couple of integration jobs were
      still running at the moment of the check (the rest is green). All three
      suites on the pinned set are without known divergences, except maestro
      missing-file (deliberate, recorded in the README). devtools#47 closed as
      a signal to the initiator.

- [x] README of the set: the divergences section — stamps "date + observation commit", update the outdated status of ATP and Maestro @owner:github:andrei-shtanakov @id:catalog-conformance-readme-atp-divergences-stale — PR #52 (merge 2f39946); devtools#50 closed

- [x] Machine-readable vocabulary of the ADR-ECO-003 enums in the set (vocabulary.toml) @owner:github:andrei-shtanakov @id:catalog-enum-vocabulary-machine-readable — PR #54 (merge 070acdc); devtools#51 and devtools#47 closed

## Blind zones of plan-check (umbrella measurement 2026-08-18)

- [x] Legacy-slug blocker on an @id'd item: a closed target was silent — make it a finding @owner:github:andrei-shtanakov @id:legacy-blocker-stale-silent — PR #59 (merge 7245b4b); devtools#56 closed, maestro notified (maestro#196)
      Accepted from inbox devtools#56 (umbrella session; the slug matches). The
      cause was found in the division of labour of two pipelines: the package
      legacy graph deliberately skips @id sources ("their refs are the
      canonical one's business"), and the canonical one does not build an
      edge from the legacy form — the quadrant
      "@id source × legacy ref × closed target" was checked by nobody,
      contrary to the docstring of the wrapper. The fix is on the wrapper
      side (precedent devtools#41): check_id_source_legacy_stale, stale-only
      (the other outcomes are already given by the canonical
      PF-LEGACY-AMBIGUOUS nudge), severity warning — as with all legacy
      findings (owner's decision: NOT error, a form without a stable identity
      pushes migration to @id, it does not fail the build). The slug matcher
      is reused from the package (_slug_hits_item), so that the semantics "the
      slug names an item" does not drift apart.
      Acceptance (from the issue): two-sided synthetics (target closed →
      finding, open → none) — tests/test_plan_check_detectors.py + selftest;
      the docstring is now honest, cross-repo-waits need not be touched.
      The real run immediately gave two real hits: maestro:131,132
      wait for `arbiter#R-07`, which arbiter completed long ago — exactly that
      class of silently stale waits that the issue is about.

- [x] Detector of a tag not on the checkbox line + a torn @trigger @owner:github:andrei-shtanakov @id:plan-tag-on-continuation-line — PR #59 (merge 7245b4b); devtools#57 closed, findings to neighbours: disputatio#21, kapelle#29
      Accepted from inbox devtools#57 (impresario incident: two delivered
      waits of PP-103 were invisible to the whole machinery, the resolver
      devtools#41 received not a single input with an honest "0 errors"). Fix:
      check_tag_placement — warning DT-TAG-ON-CONTINUATION on a continuation
      line STARTING with one of the four tags (mentions in prose are not
      flagged — otherwise noise on half of the fleet); a torn tag
      `@trigger:"…"` without a closing quote on the checkbox line — its own
      finding DT-TRIGGER-UNTERMINATED. The real run immediately found 5
      real invisible @id (disputatio ×3, kapelle ×2) and two
      false-positive prose wraps in our own TODO.md (re-read with
      backticks in this same PR — including the wrap in the text of this item).
      Acceptance (from the issue): synthetics tag-on-continuation/tag-on-checkbox,
      all four tags, a torn trigger — covered by tests + selftest.

- [x] False PF-LEGACY-AMBIGUOUS on a closed item with an issue-form blocker @owner:github:andrei-shtanakov @id:blocker-issue-form-on-closed-item — PR #59 (merge 7245b4b); devtools#58 closed
      Accepted from inbox devtools#58. The diagnosis from the issue is
      confirmed: the exclusions for the slug matcher were built from
      collect_issue_refs (open items only — for resolution this is correct),
      a closed item dropped out and its numeric ref was read as a legacy slug.
      Fix: issue_ref_exclusions scans ALL items (the fleet convention keeps
      @blocked_by on [x] as the history of origin — the instrument does not
      dare push to clean the ledger); state resolution is still only for
      open ones. A real slug ref (non-numeric) on a closed item still gives
      PF-LEGACY-AMBIGUOUS. Acceptance (from the issue): three sides covered by
      tests/test_plan_check_detectors.py + selftest; the fleet after the fix —
      0 errors (warnings — only real findings of the new detector #57).
      Accepted from inbox-issue devtools#51 (initiator — maestro, from their
      pin-bump work; the slug matches — maestro already waits by the tag
      `@blocked_by:devtools#catalog-enum-vocabulary-machine-readable`).
      Problem: the status/kind vocabulary existed only as prose (an inline
      comment in ADR-ECO-003 + the README of the set), three loaders copy it
      by hand — risk №1 of ADR-ECO-003b one floor up, at the vocabulary level;
      a dropped value is unobservable (v7 cases catch only extra ones).
      Implementation: vocabulary.toml in v1 (derived from the ADR, the source
      in a comment; in the pin surface of the manifest — 16 files); the
      reference validator reads the file instead of constants (there is no
      second copy in devtools any more); valid/vocabulary-roundtrip.toml uses
      every value of the vocabulary — a dropped value paints the valid case
      red, extra ones are caught by v7-*; together the set is observable as
      exact. Additivity: adding a value — v1, removing/renaming — v2 (in the
      README).
      Acceptance (from the issue): the vocabulary in v1 + in the manifest + a
      consumer can replace a hand-written constant by reading the vendored
      file — close with the merge of the PR; close devtools#51 at the same
      time (this is a signal to maestro to delete their interim
      HARNESS_KINDS/MODEL_STATUSES — they have their own item with this same
      slug). Do not open separate pin-bump issues: the open maestro#192
      and atp-platform#294 will pick up the fresh pin naturally.
      Accepted from inbox-issue devtools#50 (initiator — atp-platform, from
      their pin-bump work; the slug matches). The section cached someone
      else's status without the age of the statements and went stale silently
      within a day: ATP implemented V1–V6 in wiring #293 (checked against
      atp-platform@6678f3e), Maestro — V1–V6 in wiring #189 (checked against
      maestro@b244e89); both records of 2026-08-17 became false. The
      initiator's proposal is accepted: every statement carries the date of
      observation + the consumer's commit; the section is explicitly declared
      an observational snapshot (the contract is only expectations.toml),
      going stale = a documentation defect, an inbox-issue is welcome.
      The README is part of the pin surface: the manifest is regenerated.
      Blocks nothing (the ATP suite is green on 2533ff7) — close with the
      merge of the PR; close devtools#50 at the same time.

## Catch-up wave of the review-kit prompt re-vendor

- [x] Catch-up wave of the kit prompt re-vendor — the test-weakening lens (steward#129): prompt → 22 repos, caller-yml → 6 @owner:github:andrei-shtanakov @id:review-kit-prompt-lens-wave — PR #70 (acceptance + own copy) + 21 PRs of neighbours, all merged 2026-08-28; devtools#69 closed
      Accepted from inbox-issue devtools#69 (initiator — steward, the slug
      matches; the counter-wait — steward#130). The wave of 2026-08-27 spread
      the kit @ e4c43cc BEFORE the merge of steward#129; the regular drift
      watch does not catch the divergence — it reconciles only the 6 PIN
      files, the prompt and caller-yml are outside the list by construction.
      Source of the wave: steward @ ee6d85a (master, 2026-08-28).
      Content: the test-weakening lens in §4 of the prompt (a removed
      assertion / a skip on a live test / narrowing of parametrisation / a
      check switched off in the config without an equivalent replacement = at
      least major; scope — the guarded behaviour stays in the tree; line:0 for
      a pure deletion; loss of coverage of live behaviour in the definition of
      major) + in caller-yml the argument of steward#124 "the timeout-minutes
      ceiling ≠ a guarantee in an Actions outage" (a comment only). The PIN
      and the schema are NOT touched: the scripts/schema did not change
      between e4c43cc and ee6d85a (the decision "do not extend the composition
      of the PIN" is steward's, not the wave's).
      PRs of the wave (22): deployer#46, atp-platform-testing#2,
      discovery-toolkit#9, discovery#26, disputatio#46, github-checker#28,
      impresario#41, libretto#33, proctor#57, prograph-vault#107,
      prograph#39, research-bench#28, robin-runtime#57, robin-toolkit#8,
      spec-runner-vscode#31; with caller-yml: arbiter#95, atp-platform#310,
      dispatcher#212, kapelle#40, maestro#230, spec-runner#323; devtools —
      the PR of this branch.
      Acceptance (from the issue): after the merges the vendored copies of the
      prompt byte-match steward HEAD (sha256 27792de2…); close the item and
      devtools#69 after the wave lands on the default branches.
      Acceptance PASSED 2026-08-28: all 22 PRs merged; reconciliation against
      origin/<default> of all 22 repos — prompt 22/22 and caller-yml 6/6
      byte-match steward HEAD (steward origin/master = ee6d85a,
      has not moved). The wave branches are deleted on origin, the local
      clones updated ff-only (prograph-vault master — a known waived
      divergence, not touched; arbiter left on its working branch, fetch only).
      Known red checks NOT of the wave: review/report at the 6 caller repos —
      an empty OpenAI balance; impresario governance/gate — pre-existing.

## Fleet salvage scan

- [x] Fleet salvage scan: orphan worktrees / branches without a PR / unpushed default / stale locks @owner:github:andrei-shtanakov @id:fleet-salvage-scan — PR #68; close devtools#67 after the merge
      Accepted from inbox-issue devtools#67 (initiator — ecosystem-kb,
      harvesting wave №2; the slug matches). A deterministic read-only
      `salvage_scan.py` (`make salvage`) over the set of the umbrella
      manifest: four classes of debris that were caught by hand on 25–28.08.
      A table "repo · class · object · age" + host (invariant 5); a normal
      empty result is silent (stdout empty, exit 0).
      Deliberate exceptions — WAIVERS (repo, class, object prefix):
      the scan MARKS `[waived: …]`, does not fix and does not hide; waived
      only → exit 0. Both faces of the vault exception are recorded: unpushed
      master (snapshot commits, waits for dispatcher#199) and the delivery
      branch `derived-snapshots` without a PR by design (resolution of
      ecosystem-kb#98).
      Fail-honest: gh unavailable → branches are shown with the mark
      "PR state unknown", they do not disappear; a checkout not found — a note
      in stderr (the fate of the set — check-release-drift).
      Acceptance: synthetics of all four classes + waiver semantics + silence
      on a clean fleet — tests/test_salvage_scan.py (23 tests); the live run
      immediately gave real findings: orphan worktree research-bench (32d),
      6 candidate branches in 4 repos, both waived faces of the vault marked.

## Dedup of the terminal review (steward#126, wrapper code)

- [x] review-pr.sh: inheriting the verdict by the input fingerprint (fp mode of the kit) @owner:github:andrei-shtanakov @id:review-pr-fp-inherit — PR #73 (merge 6d3604f); devtools#72 closed
      Baptism of fire at acceptance: the tool reviewed ITS OWN PR with three
      runs and found two real holes in itself (a fetch of the base without a
      destination refspec — a dependency on the refspec configuration of the
      remote; same-head inheritance without a final reconciliation of the
      head — exit 0 for an unreviewed head in a race with a push). Both are
      closed with regression tests before the merge; the final verdict
      --approve is published from ai-prosto with the fp marker — the first
      inherited verdict of the fleet.
      Follow-up by a separate owner's decision: pin-bump of the vendored kit
      of devtools to the fp version of steward (fee3159+), so that dedup works
      on our PRs too; the measurement of the savings is steward's.
      Accepted from inbox devtools#72 (initiator — steward, the kit half is
      merged by steward PR #132, fee3159; the slug matches; the design
      contract of 7 points was approved by the owner 2026-08-28 in the body of
      the issue). Implementation — entirely by the contract: (1) feature-detect
      by the literal --fingerprint-only in local.sh of the target repo (the
      --generated-list pattern), no flag → a full run without dedup, a
      re-vendor of the fleet is not a prerequisite; (2) the base is refreshed
      by an explicit fetch BEFORE the fingerprint, both calls of the kit
      without --fetch; (3) the stdout contract of the fp mode: 64-hex →
      dedup, empty/0 → a full run, 2/3 → refusal without publication; (4) the
      marker is additively extended with fp=<64hex>;
      (5) inheritance only from the NEWEST review of $REVIEW_LOGIN, fully
      parsed (one strict marker, APPROVED→0/CHANGES_REQUESTED→1);
      DISMISSED/unknown/broken marker — a miss ENTIRELY, we do not look into
      older reviews (a dismissal is a human withdrawal of the verdict, dedup
      has no right to resurrect it from history); (6) fp+head matched →
      exit with the inherited code without publication; fp matched, head is
      new → publication of the same action with an inheritance body, codex is
      not called; both green and red ones are inherited; (7) --fresh bypasses
      only the lookup, fp is computed and published always.
      Acceptance (from the issue): a repeated run on a byte-identical input
      does not call codex and prints "verdict inherited" — synthetics
      tests/test_review_pr.py (15 new tests, the jq filter is run through
      a real jq in the gh stub). The phase of measuring the savings is
      steward's.

- [x] review-pr.sh: the dedup cache is dead on a live gh (--slurp+--jq is rejected) @owner:github:andrei-shtanakov @id:review-pr-fp-slurp-compat — PR #76 (merge 87b7e76); devtools#75 closed after a live inheritance incident (steward#135: a full run → approve with the fp marker; a repeated dry-run on the same head → "verdict inherited" in 10.3 sec without codex)
      Accepted from inbox devtools#75 (initiator — steward, the first live
      check by their side, steward PR #134; the slug matches). An integration
      defect of #72: gh 2.83.1 rejects the combination --slurp + --jq,
      the lookup of an inherited verdict failed ALWAYS — fail-open into a full
      run (the direction is right), but the cache is dead and that is silent.
      The synthetics did not catch it: the gh stub ignored flags. Reproduced
      on a live gh verbatim.
      Fix: --slurp is removed, the filter runs an external jq (jq -s gives the
      same shape of pages); gh and jq are called separately — a refusal of
      each is visible with its own cause (gh/jq in the text of the note), not
      masked by the pipe as "no reviews"; no jq → an explicit note and a full
      run. The gh stub now itself rejects --slurp, like a live gh — a
      regression back paints the suite red. The proposal "tell a dead cache
      from a one-off miss by a counter of N runs" is declined: it requires
      state between runs, the tool is deliberately stateless; instead the
      causes of refusal became explicit and distinguishable.
      Acceptance (from the issue): "a repeated dry-run on an unchanged head
      answers "verdict inherited" without codex" — the synthetics exist; live,
      the pipeline is checked on real data: steward#134 → APPROVED+head+fp
      extracted, devtools#73 (an old marker without fp) → a legitimate miss.
      A full live inheritance incident — on the first open PR of a repo with
      the fp kit (there are no open PRs in the fleet now).

## Wave of the fp kit of the terminal review

- [x] Re-vendor the fp version of review-kit across the fleet, so that the dedup of `review-pr.sh` is not switched off by feature-detect @owner:github:andrei-shtanakov @id:review-kit-fp-wave — devtools PR #83 + 22 PRs of the wave, all merged 2026-08-28; close devtools#79 after the merge of the ledger PR
      Accepted from inbox devtools#79 (initiator — steward, the slug matches).
      The source of the minimal wave — steward master not below fee3159: only
      `scripts/review/local.sh` with `--fingerprint-only`; the verdict schema,
      apply-threshold and the other parts of the kit do not change. The
      caller-yml change from steward#137 is not part of this wave: the opt-in
      of the auto-trigger is a separate policy decision, not a condition of
      the fp dedup being operable.
      From devtools' own repo the change goes out as an ordinary PR; the
      neighbour repos stay READ-ONLY and get separate PRs of the wave.
      Acceptance: all vendored copies of `local.sh` byte-match the chosen
      steward source; in every repo the fp command prints exactly one line of
      64-hex, and the first terminal review publishes a marker with `fp=`.
      Acceptance PASSED: 23 consumers + steward on origin/default have a
      byte-identical `local.sh` sha256 32d1e084…; the PIN of every consumer is
      updated only for this surface. PRs of the wave: workspace#29,
      arbiter#99, atp-platform#313, atp-platform-testing#3, deployer#48,
      discovery#28, discovery-toolkit#11, dispatcher#219, disputatio#48,
      github-checker#30, impresario#45, kapelle#43, libretto#35,
      maestro#232, proctor#60, prograph#41, prograph-vault#114,
      research-bench#30, robin-runtime#59, robin-toolkit#10,
      spec-runner#325, spec-runner-vscode#33. The wave branches are deleted
      locally and on origin; the clean default checkouts are updated. The
      dirty checkout atp-platform-testing-en is deliberately not touched, its
      origin/master already contains the merge.

## Handoff of the dry-run verdict to the real run

- [x] review-pr.sh: opt-in carry-over of a checked dry-run verdict without a second call of codex @owner:github:andrei-shtanakov @id:review-pr-inherit-dry-run — PR #82 (merge bf89814); devtools#80 closed automatically
      Accepted from inbox devtools#80 (initiator — steward, the slug matches).
      An explicit file channel is chosen: `--dry-run --write-verdict <file>`
      atomically writes a versioned machine-readable result, and
      `--use-verdict <file>` treats it as a candidate only on an exact match
      of the PR head and the full fp. A damaged file, an unknown version or
      any mismatch give an explicit miss and an ordinary full run; without
      the new flags the tool stays stateless and backward compatible. The
      file is not published, does not become a global cache and is not reused
      implicitly.
      Acceptance: an unchanged head+fp publish the same review without a
      second call of codex; a change of the head or of any byte of the
      fingerprint input is guaranteed to cause a full run; both branches are
      covered by tests.
      Acceptance PASSED: envelope v1 is atomically written mode 0600 and bound
      to repo/pr/head/fp, action/code and the hash of the body; damage or a
      mismatch forcibly switch off GitHub inheritance as well and lead to a
      full run. 187 tests are green; the terminal review found two real
      major holes in early exits, both closed by regressions before approve.

## Fleet issue console (PR-1)

- [x] Fleet issue console (PR-1): a TUI of the open issues of the fleet (acceptance/kind/grouping) + launch of isolated tmux workers without publish @owner:github:andrei-shtanakov @id:fleet-issue-console — spec docs/superpowers/specs/2026-08-30-fleet-issue-console-design.md; PR #85

## Behaviour-spec pipeline

- [x] Governance core (stage A): steward pin + characterization, merge_gate, stale adapter, bundle_state @owner:github:andrei-shtanakov @id:behaviour-governance-core — spec docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md (v4, GO); PR #87
- [x] Runner + console (stage B): S0–S8, waiting_human_merge/merged_unverified, textual TUI @owner:github:andrei-shtanakov @id:behaviour-runner — B1 PR #88, B2 PR #89
- [x] inbox-issue in disputatio: a mode of polishing a single document (OQ-1; the spec called it --mode document) @owner:github:andrei-shtanakov @id:disp-document-mode-issue — opened disputatio#52 (slug: single-document-polish-mode), 2026-08-31
- [x] Pin-bump of the vendored steward actor-policy (contracts/steward-actor-policy/v1) after github:ai-prosto appears in agent_identities — enables the agent merge of S7 of the runner @owner:github:andrei-shtanakov @id:behaviour-s7-actor-policy-pin-bump — the PR of this branch; steward#139 delivered by PR steward#142 (merge 2c71ed7)
      Opened 2026-08-31 together with inbox-issue steward#139 (slug:
      agent-identities-ai-prosto). Steward delivered the same day AND enabled
      agent_merge_allowed: true; a re-pin to steward@6a70d15ba58 gives
      Safety(agent_merge_allowed=True, actor_class='agent') — S7 merges
      a document PR itself; the authority root and fail-closed evidence — still
      a human (ADR-ECO-011).
- [x] Migrate S4 of the runner from the internal content-check API to the public prospective mode of gate-check @owner:github:andrei-shtanakov @id:behaviour-s4-candidate-mode-migration — PR #101 (merge 549638a): CLI --candidate + steward pin 2c71ed7; local guards GC-UNPINNED/GC-STALE/GC-DSL-EMPTY on top (5 rounds of acceptance)
      Opened 2026-08-31 together with inbox-issue steward#140 (slug:
      gate-check-candidate-mode). THE WAIT WAS DELIVERED the same day (steward
      PR #142, merge 2c71ed7): the candidate mode appeared (blob_hash_of —
      SHA-1 format; arch-policy.yaml is mandatory in the candidate mode) — the
      tag @blocked_by is removed, the item is actionable. The workaround —
      three pinned symbols of steward (collect_bundle / check_behaviour_spec /
      build_trace_matrix, spec §3); the migration will remove the dependency
      on the internal structure of the package. Requires a bump of the PACKAGE
      pin of steward (pyproject rev 4a1c7c44) — by a separate deliberate PR
      with a run of the characterization suite.
- [x] Enable auto-refutation of the false "no files" class in the runner's S6 by the machine type of the kit's finding @owner:github:andrei-shtanakov @id:behaviour-s6-file-missing-auto-refute — PR of this branch: re-vendor of the kit @ 2c71ed7 (schema v2, kind), one auto-attempt per cycle, a mixed verdict goes to a human
      Opened 2026-08-31 together with inbox issue steward#141 (slug:
      review-kit-file-missing-finding-type). THE WAIT WAS DELIVERED the same
      day (steward PR #142: file-missing kind in the verdict, line:0) — the
      @blocked_by tag is removed, the item is actionable; enabling requires a
      re-vendor of the review fp-kit up to the version with the finding type.
      Until it is enabled the runner stops on a human with the evidence hint
      `git cat-file -e <head>:<path>` (spec §7) — this is the normal mode.
- [x] Switch the authoring of the behaviour node from `disp run --mode develop` to the `document` pipeline kind (polishing of a single document) — PR #203 @owner:github:andrei-shtanakov @id:behaviour-authoring-document-mode
      Opened 2026-08-31 together with inbox issue disputatio#52 (slug:
      single-document-polish-mode). THE WAIT WAS DELIVERED 2026-09-01
      (disputatio PR #64, the issue closed COMPLETED; the notification — inbox
      devtools#103) — the @blocked_by tag is removed, the item is actionable.
      Form (a) was delivered: the pipeline kind is derived from the SHAPE of the
      `[pipeline]` section (`document_path` instead of `spec_path`, mutually
      exclusive), no separate subcommand and no `--mode document` appeared — the
      commands are the same `disp pipeline run` / `resume` / `status` / `export`
      (SPEC-002 v0.2, an end-to-end example — `docs/document-pipeline.md` in the
      neighbour repo). The switch is NOT a one-liner: `author_disp`
      (`governance/ops.py`) calls the command without a config and with the task
      in an argument, while `pipeline` works from the state on disk. To decide
      before the work: (1) where `disputatio.toml` comes from in the target repo
      and how the `document_path` of the behaviour-spec node is computed; (2) who
      writes `[pipeline.checklists.doc]` — the neighbour repo deliberately has no
      vendored set, "what a converged behaviour spec is" is known to the owner of
      the DSL, that is, to us (`findings_item` is mandatory);
      (3) `anchor_path` must lie OUTSIDE the working tree, otherwise the start is
      refused — set it explicitly in the governance run. The gate for our DSL
      (`#### BEH-NN`, `traces:`, `checked_by`) the neighbour repo keeps out of
      scope (SPEC-002 §11, will arrive in its own PR): after the switch authoring
      goes by the baseline checklist without a check of our markup.
- [ ] Experiment: one LLM loop of the pipeline as a `.libretto` program — the ritual of handling a review stop (analysis of the finding → edit of the bundle → re-pinning → resume) @owner:github:andrei-shtanakov @id:libretto-review-stop-loop @epic:eco.libretto-runtime
      Opened 2026-09-02 by the owner's decision («да, заведи пункт» — "yes, open
      the item"). NOT a replacement of the scripts: the deterministic core (gates,
      pins, waiting for checks, the DarkFactory merge) stays code — we try
      libretto only on the layer that is now executed by the hands of a session
      without replay and audit.
      Motivation: run ledger, independent critic sessions, context isolation
      (matches the evidence culture of the ecosystem). The price by libretto's own
      measurements (`evaluation/results/final-verdict.md`): 2–6× tokens,
      ~46K of context floor per session boundary. Result criterion:
      the loop is lived through on a live review stop, a measurement of tokens
      against a manual run of the same loop, a "worth it / not worth it" verdict
      with numbers in docs/. Launch after the current runs WS-dispatcher-229
      and WS-disputatio-57 are closed (lessons of the lane — devtools#110).

## Reviewer harness (codex limits, 2026-09-03)

- [x] A claude adapter for the terminal reviewer ai-prosto + the operator config of the harness @owner:github:andrei-shtanakov @id:review-harness-claude — PR of this branch
      Urgent loop (codex limits): scripts/harness/claude-review speaks the
      kit's codex dialect outside and the claude dialect inside; the choice —
      flag > env > ~/.config/ai-prosto/harness.env > built-in codex; fp
      is machine-independent (a bare name through PATH). The steward kit is not
      touched by a single byte (24 vendors). Real smoke: a full structured claude
      verdict on devtools#106. Returning to codex in a week is an edit of two
      lines of the config, requires no code.
- [x] A knob for the harness of bundle authoring (governance/ops.author): AUTHOR_HARNESS/AUTHOR_MODEL from the operator's env/config @owner:github:andrei-shtanakov @id:author-harness-claude — PR of this branch
      The same urgent loop: the authoring of S1–S3 was nailed to codex exec and
      would have died with the limits together with the reviewer. The same
      operator file (~/.config/ai-prosto/harness.env, keys AUTHOR_*), the same
      layered binding of the model to the harness (lesson of the review of
      PR #121). The claude branch is parity with the fleet preset of spec-runner
      (skip-permissions: authoring writes the bundle and computes git
      hash-object). issue_classify/issue_worker are not on the critical path —
      they wait for the common agent-runner from the architectural
      part.
- [x] `review-pr.sh` → the kit's harness layer: `--harness/--model` and `~/.config/ai-prosto/harness.env` set `REVIEW_HARNESS`/`REVIEW_MODEL` of the kit's environment instead of assembling `REVIEW_CMD`, the `PATH` mixing-in of `scripts/harness` for a fresh kit is removed, `reviewer_label` comes from `local.sh --print-review-cmd`; feature-detect by the literal `--print-review-cmd` in the trusted `local.sh` of the repo — an old copy of the kit across the fleet goes by the former branch (`REVIEW_CMD` + the adapter) until the re-vendor wave; the sign of "done" — a real run on a repo with a fresh kit carries `harness-claude --model …` in the review body @owner:github:andrei-shtanakov @id:review-pr-harness-env
      Accepted from devtools#222 (inbox, from steward#review-kit-harness-layer,
      steward kit @ a2d7e71, spec `docs/superpowers/specs/2026-09-14-review-kit-harness-layer-design.md`).
      Step 1 of two: unblocks `todo://steward/review-kit-harness-fleet-wave`
      (24 repos); removal of the adapter is step 2 below. The fingerprint of
      claude verdicts changes (`claude-review --model X` → `harness-claude --model X`) —
      published claude verdicts are re-run once, this is expected.
      Harness path (`_HARNESS_PREFIXES`): review from the trusted tree, merge — human.
      DONE 2026-09-14: devtools#227 (merged by the owner, bc82fd9) — three rounds
      of review from the trusted tree; a real probe after the merge: steward →
      `harness-claude --model claude-opus-5`, dispatcher (an old kit at that
      moment) → `claude-review …`. Step 2 — `review-harness-shim-removal`.
- [x] Wave of re-vendoring review-kit with the harness layer across the fleet: 23 copies of the kit → steward @ a2d7e71, two PRs per consumer (PR-1 — 6 files of the kit + `.github/codex/review-prompt.md`, 6 PIN lines, the old base checker is green; PR-2 — `scripts/review/harness-claude` 100755 + the 7th PIN line), the spec-runner exception (the pair @ 761285f) is lifted; acceptance — all 23 copies have `# SOURCE: steward @ a2d7e71`, 7 PIN lines, `REVIEW_HARNESS=claude sh scripts/review/local.sh --print-review-cmd` → `harness-claude --model claude-opus-5` @owner:github:andrei-shtanakov @id:review-kit-harness-wave
      Accepted from devtools#228 (inbox, from steward#review-kit-harness-fleet-wave;
      precedent — `@id:review-kit-fp-wave`). Owner's decision 2026-09-14: the kit and
      the prompt travel by one pin (schema v2 `kind`, apply-threshold and the
      section «Тип находки» ("Finding type") are atomic); 21 prompts are
      byte-equal to steward@ee6d85a, workspace is older (without the lens),
      devtools is already @ a2d7e71. The check of PR-1 is mechanical:
      `checksum.sh --pin` by the new checker and by the base checker (as CI) + a
      sha256 table in the body. PR-1 touches `.github/` (authority-root) — merge
      by a human; PR-2 — after PR-1 lands. Next: step 2 of devtools#222
      (`review-harness-shim-removal`),
      steward closes `review-kit-harness-fleet-wave` and `review-kit-harness-member-promotion`.
      DONE 2026-09-14: 23 PR-1 + 23 PR-2, all merged by the owner. PR-1:
      workspace#34, arbiter#105, atp-platform#324, atp-platform-testing#4,
      deployer#62, discovery#47, discovery-toolkit#16, dispatcher#259,
      disputatio#99, github-checker#37, impresario#50, kapelle#93, libretto#39,
      maestro#237, proctor#64, prograph#49, prograph-vault#131, research-bench#34,
      robin-runtime#64, robin-toolkit#14, spec-runner#514, spec-runner-vscode#40,
      devtools#229. PR-2: workspace#35, arbiter#106, atp-platform#325,
      atp-platform-testing#5, deployer#63, discovery#48, discovery-toolkit#17,
      dispatcher#260, disputatio#100, github-checker#38, impresario#51,
      kapelle#94, libretto#40, maestro#238, proctor#65, prograph#50,
      prograph-vault#132, research-bench#35, robin-runtime#65, robin-toolkit#15,
      spec-runner#516, spec-runner-vscode#41, devtools#230. Acceptance by
      `origin/<default>` 23/23: `# SOURCE: steward @ a2d7e71`, 7 PIN lines,
      `harness-claude` 100755, `local.sh` bdce1ef8; the probe `review-pr.sh
      dispatcher/kapelle … --harness claude` → `harness-claude --model
      claude-opus-5`. The tool of the wave — the scratch `kit_wave.py` (fresh
      clones under `out/live/wave/`, a check by the new and the base checker).
      Workspace checkouts with a diverged master (arbiter, github-checker,
      maestro, proctor, prograph, robin-toolkit) were not touched — left to the
      owner.
- [x] Remove the claude-review adapter after canonization of the harness layer in the steward kit @owner:github:andrei-shtanakov @id:review-harness-shim-removal — PR of this branch
      Step 2 of devtools#222: after the wave of re-vendoring the kit across the
      fleet no repo goes by the old branch, and `scripts/harness/claude-review`
      with its tests is removed together with the legacy branch of `review-pr.sh`
      (`@id:review-pr-harness-env`).
      DONE 2026-09-14 (after the wave 23/23): the adapter and its tests are
      removed, claude on a kit without the harness layer is a refusal with code 2
      "re-vendor the kit" (codex on it — as before); `scripts/harness/` is removed
      from `_HARNESS_PREFIXES` (the adapter lives in the kit under
      `scripts/review/`).
      When steward delivers REVIEW_HARNESS in local.sh itself (and the re-vendor
      reaches devtools), the adapter is removed, review-pr.sh moves from
      REVIEW_CMD to REVIEW_HARNESS. The migration is one-way, without a fork.
      Until then the pre-push hook and a manual run of local.sh in neighbour
      repos stay uncovered — they are on codex (deliberately: not under the
      limit).

## Retrospective 2026-09-02 — the scripted lane (в)

Analysis of the errors/findings of three full cycles of the pipeline (kapelle#47,
disputatio#57, dispatcher#229): lessons 1–8 — devtools#110; the KB journal —
entries of 2026-09-02. All items below are code of lane (в) in this repo; upstream —
spec-runner#334/#335/#336/#337; for neighbour repos — dispatcher#251 (lint hook).

- [x] accept-pr: materialization of the PR head in the target's checkout before the review + a clean-tree guard @owner:github:andrei-shtanakov @id:accept-pr-materialize-head — PR of this branch
      Lessons 7 and "dirty tree" (devtools#110): review-kit treats the
      target's local tree as authoritative — a checkout on master gives a false
      "there is no implementation" (dispatcher#236 round 2), a dirty tree — a
      false substance of the findings (#235 round 1). Before the review accept-pr
      must: refuse on a dirty tree, fetch + switch to the PR head
      (review branch), return to master after acceptance. Now — by hand.
- [x] Bridge bundle→tasks: frontmatter for the active profile, a stamp of the bundle's statuses, re-pinning with a YAML parser @owner:github:andrei-shtanakov @id:spec-bridge-approve-conformance — PR of this branch; the upstream arm (repo-local stage profiles) — spec-runner#338
      Lessons 1–2 (devtools#110) + the stale-pin incident (journal 07:10):
      (1) `spec approve` writes traces_to from the built-in lite profile — the
      bridge must produce the shape of the active profile (traces_to:
      [behaviour-spec] + upstream_hashes to the approved blob, SpecMeta v2);
      (2) after the merge of the bundle charter/requirements/behaviour-spec
      stay draft, open blocking questions require a decision-record
      — reconciling the statuses as an explicit step; (3) sed over the inline-YAML
      form of the pin `{requirements: "…"}` silently missed and let
      a stale pin into the commit — do the re-pinning with a YAML parser, not
      with a text replacement.
- [x] Preflight of a spec-runner run in the target repo @owner:github:andrei-shtanakov @id:spec-run-preflight — PR of this branch
      Lessons 4–5 (devtools#110) + the closed classes of the day (journal 22:00):
      before launching the runner check/prepare: (1) the config — by
      the repo's reference, if there is one (example.yaml / workstream-setup);
      a bare `config --preset` without the TDD mode fails tdd-evidence;
      (2) the live-smoke environment as in CI — the same install steps (dispatcher:
      pinned checker/steward/impresario), otherwise attempts burn on someone
      else's redness (3 attempts, $2.82); (3) insteadOf https against
      ssh hangs of pushes (git-receive-pack held the pipe for 2 hours);
      (4) the absence of an unprefixed `spec/.executor-state.db` —
      an empty default database breaks tdd-evidence (upstream:
      spec-runner#337).
- [x] task_bridge: grouping of geometrically connected BEH into one task @owner:github:andrei-shtanakov @id:task-bridge-beh-grouping — PR of this branch; simulation on the live WS-disputatio-57: 4 tasks instead of 15, all 7 red-unverifiable inside the merged TASK-001
      Lesson 8 (devtools#110): the slicing "one BEH — one task" gave
      7 red-unverifiable tasks out of 15 in WS-disputatio-57 — the behaviour is
      already geometrically covered by a neighbouring implementation, red is
      impossible, the TDD gate stops the run until the waiver ritual. Group BEH by
      a common file/state machine. The upstream arm (an operator's
      waive with one command) — spec-runner#335.
- [x] Runner S8: do not leave .steward/gate_verdicts.jsonl in the target's checkout @owner:github:andrei-shtanakov @id:runner-s8-verdicts-cleanup — PR of this branch
      A rough edge of the runs of 2026-09-02 (journal 07:10): S8 writes
      gate_verdicts.jsonl into the target repo → the dirty guard of task_bridge
      refuses the next step of the pipeline. Clean up after verification
      or write outside the target's working tree.
- [x] review-context.txt: semantics of the per-task increment for the repos of the pipeline @owner:github:andrei-shtanakov @id:review-context-increment-wave — PR of this branch (devtools#116) + the wave disputatio#84 / dispatcher#252 / kapelle#61; the template was agreed by the owner 2026-09-03 (edits: later-TASK is not a finding; a red test only with attribution), the merge of all four — by a human (.github/ authority-root)
      Lesson 6 (devtools#110): the terminal review measures the per-task
      increment against the FULL spec — legitimate findings "this is the scope
      of the next task" block the merge (disputatio#72), and a blind fix
      breaks the TDD red of the next task. The kit has a standard mechanism:
      `.github/codex/review-context.txt` (all runs of the day printed
      «контекст не настроен», "context is not configured"). Make a template in
      devtools + a PR wave into the repos where the pipeline lives; an addition
      to accept-pr — to be able to accept a reasoned answer to a finding of
      this class.

## Context pack for a plan item (todo-context)

- [x] todo-context: bring together everything the fleet already knows about ONE item of `TODO.md`, and honestly name what was not read @owner:github:andrei-shtanakov @id:todo-context-pack @epic:eco.plan-fields — PR of this branch
      A plan item is one line: `@id`, `@epic`, sometimes `@defect`/`@blocked_by`,
      and nothing else (the rule of this file: "tags and the substance — on one
      line", the parser does not see continuations by design). To give such a
      line to an agent as an assignment is to ask it to invent the requirement.
      Yet the body is not absent: it is spread over sources that already exist
      and that nobody brings together — the `goal` of the epic in `epics.toml`,
      the design doc named by the section, the neighbours by `@blocked_by`, the
      `CLAUDE.md` of the repo and (for an item accepted through
      inbox, ADR-ECO-006 D9) the body of the original issue. The main source is
      the indented continuation lines: the rules above call them "context for a
      human", and across the fleet whole paragraphs of rationale are already
      written in them. A measurement
      on 264 open items: 169 rich (execute is allowed), 95 thin, 0 bare —
      and 157 of the 169 give the requirement by the body, and only 12 — by docs
      alone, so an extension of the fields grammar for `@spec:` is not needed.
      Reading the continuations does not change the semantics of the plan: it is
      a devtools-side syntactic parse of the same file, nothing is returned into
      the graph or into the tags. Each
      source reports `read`/`absent`/`not_queried`/`error`, and the grade
      is computed by states, not by non-empty text: "did not look" and "it is
      empty there" look equally empty, and an executor that does not tell them
      apart confidently works with a context it did not have.
      Round 1 of the review (the terminal run + Copilot independently) removed
      three fail-opens: (1) the grep by `@id` matched a bare substring, and a
      mention in code/a test/a branch name gave `execute_allowed` — now only a
      hit in markdown under `docs/spec/plans/workstreams` counts as a
      requirement, and the grade reads what was found, not the state of the
      source ("whether we looked" is not "whether there is a requirement");
      across the fleet this removed executability from 7 items
      whose proof was `db.rs`, a schema and a README of fixtures;
      (2) `match_origin_issue` did not check the issue's repo against the item's
      repo, while the fleet writes OUTGOING requests into the line of its own
      item — someone else's request came back as one's own requirement with the
      direction reversed;
      (3) `_RULES_CAP` is declared in bytes but was cut by characters — on
      Cyrillic this is 1.4x of the declared and a false `truncated`.
      Round 2 (request-changes, one major with confidence high): the narrowing by
      directory did not close the hole, because `git grep --fixed-strings` matches
      a substring — the id gets inside a longer id, a component name, a branch
      and a file. Now a mention counts as a requirement only if it is
      MARKED UP as a reference: `@id:`, `todo://<repo>/<id>` or a code span with
      exactly this id. The first variant of the rule took only the tag and the
      URI — and threw out the real requirement
      `## P1 — сократить промпт (`review-kit-prompt-diet`)`
      from the steward roadmap; caught by a measurement, not by reasoning. On
      today's fleet the narrowing does not change a single verdict (169/95/0
      before and after) — it closes the mechanism, not the number. Plus two
      minors: `read_graph` reported `read`, although non-cloned repos make the
      reverse side of the graph silently incomplete (now `unread_repos` and a
      caveat in the report), and the branch
      `read_docs(None, …)` returned `named` as strings instead of dicts —
      the declared degradation would have crashed the grade and the render.
      Round 3 (approve, five findings): only the body had a threshold of a
      written requirement — an empty named doc (the path is committed ahead of
      the writing, a usual practice) allowed `execute`; now `_DOC_SUBSTANTIAL`
      is symmetric to `_BODY_SUBSTANTIAL`. The module header and the README kept
      asserting the rule that round 1 replaced ("the grade is computed by the
      states of the sources") — brought in line with the implementation.
      `AmbiguousIdentityError` was caught only on
      `manifest_index`, although `checkout_map` decides identity too. The
      spelling of the repo was not normalized: `todo://Maestro/x` refused with
      "no item", although the item exists — now through `index.resolve_ref`, as
      in the contract. And `rules`
      were inlined with the mark "(truncated)" into a report where the text
      itself is absent.
      Round 4 (approve, four findings — all of the same family): the original
      issue had no threshold (`inbox` deliberately does not require a body, so
      `slug:` + `from:` is a valid request but not a requirement); `_GREP_CAP`
      cut the output BEFORE classification, and a reference after the 40th hit
      was invisible to the verdict while the source reported an ordinary `read`;
      an unknown `@epic` was reported as
      `error` and got into `unknown_sources` under the caveat "the source was
      not read", although the registry is read and the epic is not in it; the
      issue's slug was matched by substring
      (`benchmark-2` ⊂ `benchmark-20`) — in `inbox.py` this is a label in the
      report, here it would be the body of the requirement for the executor.
      On my own, before a finding, I closed the same scheme for the epic:
      `epic: read` is presence, and an epic with an empty `goal` does not tell
      thin from bare. The threshold is now one for all three sources of the
      requirement (`_BODY_/_DOC_/_ISSUE_SUBSTANTIAL`).
      Round 5 (approve, four findings): the threshold was not applied to the
      mentioning doc (a stub with a single `@id:` line is not a requirement);
      with several matching issues the body of the requirement became the first
      one in the output order of `gh` — a coin toss printed as a fact;
      `git grep` was decoded strictly and one non-UTF-8 file in a neighbour repo
      crashed the pack instead of `docs: error`. The main one is the fourth: the
      tightening of the slug in round 4 was **a private rule on top of the
      derived fact of ADR-ECO-006 D9**, about which `inbox.is_accepted` writes
      directly that this is exactly the divergence the ADR removes: `make inbox`
      said «принят» ("accepted") where `todo-context` said "there is no issue".
      The pair is again looked up by the common rule and answers the same; the
      strictness remained only with the verdict
      (`exact`), and a non-strict match is printed as context with a caveat.
      The tightening of the rule itself is in the package, see the item below.
      Round 6 (approve, for the first time without a major, two findings): a doc
      named in the SECTION HEADING handed out a written requirement to every
      item of the section — now `named_in` distinguishes "named in the item's
      line" (counts) and "named in the section" (context); across the fleet one
      position rested on a sectional doc. And the caveat about the print cap
      asserted «ссылки на пункт показаны все» ("references to the item are all
      shown") even when there are more references than the cap — now it counts
      and names the dropped ones.
      Round 7 (request-changes, two majors with confidence high — the first red
      after round 2): (1) the threshold for a mention measured the size of the
      WHOLE file, while for a mention the direction is the reverse — the doc
      points at the item, and any live doc passes the threshold; the real input
      is `behaviour-console.md:156-159`, where inside the plan of ANOTHER item a
      future line of TODO.md with `@id:` is quoted. Now the prose of the section
      around the reference is counted, and a reference inside a checklist item
      (including its continuation lines) does not count as a requirement:
      it is a step of someone else's plan. Checked on both live cases — the
      counterexample False, the steward roadmap True. (2) The transitional form
      `<repo>#<slug>` never becomes an edge and with an unambiguous match gives
      not even a diagnostic — "no edges" was asserted as a fact where a wait
      exists.
      Now `legacy_waits` + a caveat in detail; the slug itself is NOT resolved
      here — the slug↔item pair is the package's rule (`check_legacy_fleet`), a
      private one would be a repetition of the mistake of round 5.
- [ ] Acceptance slug as a token — in the `plan-fields` package, not privately in devtools @owner:github:andrei-shtanakov @id:inbox-slug-token-match @epic:eco.plan-fields
      The wait has been delivered: `todo://dispatcher/slug-token-match` is closed
      (dispatcher PR #270) — the tag is withdrawn, the item is actionable
      (PF-BLOCKER-STALE); what remains here is to adopt the package's token matching
      instead of the private one.
      `inbox.is_accepted` matches the slug as a substring and documents the weakness:
      `benchmark-2` matches an item about `benchmark-20`. Tightening it is
      "the package's call" (ADR-ECO-005 D9); a private rule in the script is the
      divergence the ADR removes; caught by the review of PR #125, round 5, when
      such a rule appeared in `todo_context.py` and was withdrawn. The upstream arm
      was opened on 2026-09-04: dispatcher#254, slug `slug-token-match` (owner
      `packages/plan-fields`). The request was ACCEPTED on 2026-09-04 under the same
      slug — `todo://dispatcher/slug-token-match` — so the wait was moved to the
      canonical form: it is the only one that produces an edge in the graph, and with
      it PF-BLOCKER-STALE catches the delivery. Before acceptance there was the
      issue form with a NUMBER (`dispatcher#254`): of the two transitional forms,
      state is resolved only by the numeric one — `check_issue_blockers` calls `gh`
      only for `#<digits>` (`_ISSUE_REF_RE`), and the slug form is visible to none of
      the four resolvers (review of PR #134) — although
      `check_id_source_legacy_stale` does see the slug form on an item with an @id,
      it cannot resolve it against an ISSUE, and the practical outcome is the same:
      the delivery is not caught.
      The order "issue number before acceptance → `todo://` after" is recorded HERE
      and nowhere else: the `repo-inbox` skill teaches the wrong slug form (line 58),
      but it is not tracked in this repo — `.claude/skills/.gitignore` excludes it as
      an installable one, and the source lives in
      `prograph-vault/authored/skills/repo-inbox/`. Editing the source is up to the
      vault owner (a neighbour repo, not ours to edit); I reverted the local copy to
      the source so that a private divergence does not live until the first
      `install-skills.sh`. The upstream request has NOT been opened. The "done" sign
      is named observably in the issue:
      `is_accepted("benchmark-2", …)` is false for an item with only `benchmark-20`,
      the consumers' locally kept token rules are removed, and `make inbox` and
      `todo-context --issues` give the same answer about the acceptance of one pair.
      Here, after that — remove the locally defined `slug_re` and read the package rule.
      Opened as a result of the first real execute run of `todo_worker` on
      this very item: the agent refused to write a private rule, citing
      ADR-ECO-005 D9 from the item body, and tried to open the issue itself — it
      could not, `api.github.com` was unreachable from its sandbox.

- [ ] `todo_context` shows a diagnostic that the canonical checker suppresses for the issue form @owner:github:andrei-shtanakov @id:todo-context-issue-ref-diagnostic @epic:eco.plan-fields
      `check-plan-fields.py` filters out refs of the form `<repo>#<digits>` before
      calling the package — the code says outright that the package's legacy graph
      matches only slugs and "must not see these refs", because such waits
      live on GitHub and are resolved through `gh`. `todo_context.read_graph`
      calls `check_fleet` directly and does not apply this filter, so it prints
      `PF-LEGACY-AMBIGUOUS: dispatcher#254 matches no item in repo dispatcher`
      where `make plan-check` honestly gives 0 warnings. Observable on
      `@id:inbox-slug-token-match` right after PR #134: two tools of one
      repo say different things about one wait — the same class of divergence the
      review already charged for in PR #125 (the private slug rule).
      To do: apply the same filter before the diagnostics, and pin with a test
      the pair "issue ref → no PF-LEGACY-AMBIGUOUS, slug ref → present".

## Plan item executor (todo-worker)

- [x] todo-worker: a run of ONE item on top of the context pack, execute only when `execute_allowed` @owner:github:andrei-shtanakov @id:todo-worker @epic:eco.plan-fields — this branch's PR
      A sibling of `issue_worker.py` on the plans plane: the policy is computed by
      code before the model is called, the model can raise `needs_human` but cannot
      flip the gate; there are no publish phases (commit/push/PR/merge) by design;
      the result is structured JSON in `out/`, not in the target repo. The difference
      is in the source of authority: there the operator types `--internal` and sees
      what they typed, here the gate is derived from a context the operator did not
      assemble. Hence three decisions, each against symmetry with issue_worker:
      (1) `--mode execute` with `execute_allowed: false` is a REFUSAL (code 4), not
      a quiet downgrade like `issue_worker.effective_execute`: a quiet fallback
      would hide the very gate the tool was made for; `completeness.reason` and
      `unknown_sources` are printed so that the operator sees what was
      missing and what was not asked;
      (2) an id sanitizer: `todo_context.parse_uri` accepts `(.+)`, so an id
      with a slash or `..` would take `result_path` outside `out/`;
      (3) an incomplete `--pack` is an answer, not a traceback: the operator names
      the file, so a truncated or hand-edited pack is a regular input.
      A spec for spec-runner does NOT occupy the mode axis: it is an output of
      `plan`, and `skills/spec-bridge` already exists for it (invariant 4).
      Round 1 of the review removed a blocker that would have cost dearly:
      `subprocess.run` inherits the CWD, that is, execute for a NEIGHBOUR's item
      would have edited the devtools tree under `workspace-write` — the gate allowed
      changing one repo, while another would have moved. `issue_worker` is saved from
      this only by the fact that `issue_console` starts it through
      `tmux -c <repo_path>`; I did not carry this half over. The pack now carries
      `checkout`, the harness runs with `cwd=` in it, and an unknown or non-git path
      is a refusal, not work in its own tree. Plus: the raw repo name is no longer
      sanitized (`--repo Maestro` is normalized by the contract, and a refusal would
      read as "no such item"), a non-object in the harness's answer is an answer,
      not a traceback, and `require_id` checks the TYPE (a numeric `item.id` in an
      edited pack gave a TypeError past all the guards — a Copilot finding).
      Deliberately not done: there is no guard on a dirty target tree. It is needed
      — the worker's edits get mixed with the operator's edits, and `changed_files`
      becomes unverifiable — but that is a separate decision, not a fix of the
      finding; see `@id:todo-worker-dirty-tree-guard`.
- [x] Dirty-tree guard before the worker's execute run @owner:github:andrei-shtanakov @id:todo-worker-dirty-tree-guard — this branch's PR
      `todo_worker --mode execute` edits the target's checkout, and if the tree is
      already dirty, `changed_files` in the result cannot be told apart from what
      the operator had not committed before the run. This is exactly the class
      already closed in `accept-pr` (the lesson "a dirty tree is a false texture of
      findings", retrospective 2026-09-02). A refusal before the harness call is
      needed, with the same code 2 and a clear reason.
      Done together with the three minors of round 2: the guard refuses before the
      harness call and prints WHAT exactly is dirty; it is checked in `--dry-run`
      too — a preview that turns green where the real run will refuse lies. `plan`
      does not check the tree: it is read-only, its edits cannot be confused with
      someone else's.
- [x] Decorative worker guards: a test that could not turn red; a gate without a test; silent truncation @owner:github:andrei-shtanakov @id:todo-worker-decorative-guards — this branch's PR
      Round 1 of the review of PR #127 (approve, three minors with confidence high)
      plus Copilot. Common to all of them is a protection that looks like a
      protection but does not protect:
      (1) `test_prompt_says_plainly...` asserted a literal that was no longer in the
      module — it could not turn red under any edit; rewritten into a
      discriminator (rules present → fence present, absent → absent) and verified
      by mutation;
      (2) `require_clean_tree` was tested as a function, but not as a GATE —
      removing its call from `main` left the suite green; now there is a test on
      `main`, also verified by mutation; (3) the list of dirty files was cut to 10
      silently — exactly what I deliberately closed with a caveat in
      `todo_context`;
      (4) Copilot: `rules` was checked as a list, but not its elements, and
      `rules: ["..."]` reached `render_rules` with an AttributeError past all the
      handlers — the second time in a row Copilot catches an unchecked TYPE in
      an input that the operator supplies themselves.
      Round 1 of the review of PR #128 caught the same disease in the cure itself:
      the test on naming the truncation checked only the wording, not the truncation
      itself — removing `[:_DIRTY_SHOWN]` left the suite green with a
      self-contradictory message (all 14 listed, «ещё 4» ("4 more") at the bottom).
      And the rationale for the `rules[]` guard was false: I repeated Copilot's
      wording about an AttributeError past the handlers, while in fact `tc.render`
      fails earlier with a TypeError that `main` already catches — the guard improves
      the ANSWER (names the field), it does not prevent a traceback. Both are closed
      in PR #129, the truncation is verified by mutation.
      A third echo of the same untruth — in the docstring of the guard's test — was
      removed by PR #130: I wrote the wording in two places and fixed one first. A
      grep confirmed there are no more copies.
- [ ] Worker harness layer: one resolver with both sandboxes and structured output @owner:github:andrei-shtanakov @id:worker-harness-layer @trigger:"лимит подписки на стороне воркера или классификатора" @epic:eco.tooling
      PRIORITY LOW (owner's decision 2026-09-04). Harness switching is
      already closed where it was needed in practice: review and authoring
      moved to claude exactly when they hit the openai subscription limit.
      The worker and the classifier have not been in that situation yet, so
      there is nothing to switch for them so far, and the hard-wired codex is a
      working state, not a debt. The trigger for coming back is the limit on their
      side already; the statement below is complete, including step 0 ("check
      whether claude supports an edit mode with a schema; if it does not — close
      with a rationale"). The item is described in detail on purpose, and without
      this line the next session will take the detail for urgency.
      Clarification 2026-09-14 (after the devtools#228 wave and step 2 of
      devtools#222): the `scripts/harness/claude-review` adapter is REMOVED; below
      it is mentioned as a historical prototype. The base for the `claude-exec`
      adapter is now `scripts/review/harness-claude` of the steward kit (≥ a2d7e71;
      the same contract: fail-closed envelope parsing, atomic write of the verdict,
      a hard `--sandbox read-only`). `review-pr.sh` no longer mixes anything into
      PATH (the kit calls the adapter by absolute path); the name `claude-exec`
      stays for the same reason — not to shadow the `claude` binary.
      `codex` is hard-wired into `todo_worker.py`, as in `issue_worker.py` —
      deliberately, not by inertia: the ready-made harness resolvers do not cover
      what the worker needs. `governance/ops.py::_author_argv` builds claude
      write-only and WITHOUT `--output-schema` (the result would stop being
      structured — silently, and there would be nothing to check the enforce
      invariant against); `scripts/harness/claude-review` requires
      `--sandbox read-only` hard (refusal with code 2 on everything else). The worker
      needs both axes at once — read-only and workspace-write, both with a schema. A
      `WORKER_HARNESS` knob on top of this would either build claude without a
      schema or pull in a third implementation of structured output envelope
      parsing. This is already the third call site after `review-pr.sh` and
      `ops.author`, so the layer is shared, not in a new file.
      Clarified from the `needs_human` of the worker's first real plan run
      (`out/todo/devtools/worker-harness-layer/`, 2026-09-04): the item named
      "what" and "why", but not the layer's owner and not the API — the agent got
      to the matrix codex/claude × read-only/workspace-write × structured output and
      honestly stopped at the fork "extend `claude-review` or generalize the
      resolver in `ops.py`". The fork is resolved by facts, not taste: the halves
      already exist, but each knows one axis. `scripts/harness/claude-review` (110
      lines) CARRIES fail-closed envelope parsing — `is_error`, `subtype !=
      success`, an empty `structured_output` → code 3, plus atomic write of the
      verdict — and hard-requires read-only. `ops.py::_author_argv` can do
      write mode (`--dangerously-skip-permissions`), but WITHOUT `--json-schema`,
      that is, its result is not structured at all.
      Decision: the layer is TWO halves with different owners.
      (1) The adapter — `scripts/harness/claude-exec`, a generalization of
      `claude-review` to both sandboxes: `--sandbox read-only` → the current
      `--restricted --tools Read
      Glob Grep`; `--sandbox workspace-write` → the write flags from `_author_argv`,
      but with a schema and the same envelope parsing. The adapter's name must NOT
      match the name of the real CLI: `review-pr.sh:171` itself puts
      `scripts/harness` at the START of the subshell's PATH, and the shim inside
      calls bare `claude` (line 76) — a file `scripts/harness/claude` would shadow
      the real binary for the whole run and would call itself recursively. Hence
      `claude-exec`, not `claude` (review of PR #131). Why a shim and not a python
      module: the codex dialect is already the common language of all four call
      sites, and a shim serves shell (`review-pr.sh`) and python (both workers)
      equally; a python-only layer would leave `review-pr.sh` with a second
      implementation. Envelope parsing must stay in ONE place — right now it exists
      once, and that is the only reason why a `WORKER_HARNESS` knob on top of the
      current code would build claude without a schema.
      (2) The resolver — move `_harness_env_values` out of `governance/ops.py` into
      a repo-level module imported by `ops.py` and both workers.
      Parameterize by PREFIX rather than hard-wiring keys: `AUTHOR_` for
      `ops.author`, `WORKER_` for the workers, `REVIEW_` for `review-pr.sh` — a
      shared module with fixed `WORKER_*` would break the existing knob of `ops.py`.
      The order is as in `review-pr.sh`: flag > session env > `harness.env` >
      hard-wired codex. An invariant that `_author_argv` already holds and that must
      move together with the code: THE MODEL IS BOUND TO ITS HARNESS — if the harness
      is taken from the session env, the model is taken only from env; otherwise an
      operator who switched the harness with one variable would get with it the
      model of ANOTHER harness from the file. `review-pr.sh` keeps its own shell
      parsing of the same file — these are deliberately two parsers of one format,
      and their agreement is pinned by a test
      (format: `KEY=VALUE`, an optional `export ` prefix, no quotes and no
      substitutions, the file is PARSED, not executed — `export` is accepted by both
      parsers today, and the test must pin exactly that, not a narrower
      wording).
      Migration: `issue_worker.py` and `todo_worker.py` replace the hard-wired
      `["codex", "exec", …]` with the resolver's argv; the enforce invariants
      (`enforce_policy`, `enforce_mode`) are not touched and are re-checked on
      both harnesses — it is they that catch a model that reported work
      the sandbox did not allow.
      Test matrix: {codex, claude} × {read-only, workspace-write} ×
      structured output; unknown harness → configuration error; empty and
      broken envelope → code 3; priority of env over the file; binding of the model
      to its harness (an env harness + a file model of another one do not mix);
      agreement of the two harness.env parsers, including lines with `export`.
      Check FIRST (a spike, before implementation): whether `claude` in
      write mode accepts `--json-schema` together with
      `--dangerously-skip-permissions` and returns a non-empty `structured_output`.
      If not — the whole half (1) is not built, and the hard-wired codex in the
      workers remains the right answer, and the item is closed with that rationale,
      not quietly.

## The decomposition node in the governance profile

- [x] The projection of the characterisation node is compatible with spec-runner ≥ 3.0.0 (inbox devtools#336, slug: negative-control-in-characterisation-projection; from: spec-runner#428): a DT with `tdd_waiver` must carry `negative_control: <selector>`, the bridge prints `**Negative-control:** spec/negative-controls/<ws-id>/TASK-NNN.patch :: <selector>` and names the path and the selector in the checklist item @owner:github:andrei-shtanakov @id:negative-control-in-characterisation-projection @epic:eco.dark-factory — this branch's PR
      The incompatibility was established from the code of both sides: spec-runner
      PR #565 (master `ec368b3`, release v3.0.0 2026-09-22) refuses a waived task
      without `**Negative-control:**` in `validate` and before the first paid call
      (`TERMINAL_REFUSAL`, exit 1); the bridge printed only `Mode` and `TDD-waiver`,
      because the node's contract carried neither the selector nor the path. There
      are no live bundles with a waiver in flight as of 2026-09-22 (grep over the
      fleet's `30-decomposition.md` and the delivered tasks specs) — the DT dialect
      version is not raised, the field enters v2 as a mandatory pair to
      `tdd_waiver`.
      Variant 1 of the request was chosen (the node's contract carries the
      declaration, the bridge projects), with one divergence from its letter: the
      patch path is NOT declared in the DT — the DT does not know the task number,
      and the bridge is the one that names it; the path is derived as the canonical
      `spec/negative-controls/<ws-id>/TASK-NNN.patch`.
      A workstream subdirectory — because a TASK-ID is unique only within
      one tasks spec, and spec-runner has five of them: a flat path of two
      workstreams would overwrite each other. The selector is only the declared
      one, the guard reconciles its file with the executable `checked_by` targets
      of the DT's scenarios (a test in someone else's file says nothing about the
      work of this task); nothing is guessed — OUT-04 of the neighbour's bundle is
      observed.
      The path and the selector reach the executor as a checklist ITEM, not only as
      a meta line: spec-runner's executor prompt is built from the checklist
      (`prompt._render_task_prompt`), it does not read the `**Negative-control:**`
      line. Spec §3a: four projection lines, pairing in the gate's guarantees,
      the paragraph "there is no gate at all" is withdrawn. The author's DSL
      (`_AUTHOR_DSL["decomposition"]`) names the field, its form and the ban on
      writing the path.
      A regexp trap: `\s*` under `re.M` steps over the line break and takes
      the first word of the next line as the selector — an empty `negative_control:`
      would have read as valid; the field is parsed with `[ \t]*`. The joint with
      the neighbour was verified by a live probe
      (`DEVTOOLS_LIVE_SPEC_RUNNER_PROBE=1`, spec-runner @ v3.0.0):
      the path and the selector are read separately, `negative_control_error` is
      empty.

- [ ] Length of the covered-deliverable annotation in the checklist: owner's decision @owner:github:andrei-shtanakov @id:covered-deliverable-annotation-length @epic:eco.dark-factory
      A remainder of the live acceptance of devtools#282 (2026-09-21). Together with
      §3b.6 the form of the annotation changed NOT only for repeats: slice 2 carried
      one id (`(DEL-02)`) in the scenario item, now the full text of ALL
      covered deliverables travels there
      (`append(d.id)` → `append(_deliverable_text(d))`).
      The change was not announced, and the test did not catch it — it checked only
      the occurrence of the id.
      On the live bundle these are checklist lines of up to 370 characters: one
      scenario item carries the statements of two covered deliverables in full.
      Both sides have grounds, so this is a decision, not a defect:
      the previous form did not bring the covered deliverable's obligation to the
      executor AT ALL (against invariant §3b), the new one does, but the item is
      hard to read. Options: bring back the id for those not covered by a repeat;
      leave as is; shorten the text in the annotation.
      Evidence: `docs/evidence/2026-09-21-dt-deliverables-live-acceptance.md`.

- [x] New modules of the DT "Subject" reach the checklist as an obligation instead of getting lost between the subject of delivery and the observable behaviour @owner:github:andrei-shtanakov @id:task-bridge-subject-deliverables-unpinned @epic:eco.dark-factory
      Accepted per devtools#282 (`from: spec-runner#480`). The first task of
      the generated spec ran into the review gate and cost **$7.00 and 39
      minutes** for one attempt: the agent executed the checklist verbatim, the
      reviewer judged by the DT subject and refused — and both were right. What
      diverges is the task's obligation and the subject of its DT.
      The invariant from the request: every new module declared in the
      "Subject" must either be a necessary condition of at least one of its own
      BEH scenarios, or explicitly reach the checklist as a mandatory delivery.
      **Reconnaissance 2026-09-21: mechanically this is not doable today.**
      `decomposition_guard` parses the structural fields (`scenarios`,
      `depends_on`, `delivered_by`, `verifies`, `parallel_group`), while the
      "Subject" is free prose after them; module paths are in it, but pulling
      them out with a regex means building exactly the name-based heuristic
      that over-counted twice at the neighbour (13 of 14, then 11 of
      14; both proxies are called false in the request itself).
      So a STRUCTURAL element is needed — a field like `delivers:` next to
      `scenarios`, declared by the node's author. Then the first half of the
      invariant ("necessary for a scenario") is not needed at all: the
      obligation is authored, not derived, and the request's negative control
      (DT-04, where the module is necessary anyway) stops being a false
      positive — what is declared is simply carried over.
      **Correction 2026-09-21: the owner is established, and it is us.** The
      previous wording of this item claimed that there is no prompt in devtools
      and that the node is written by disp — both claims are wrong. The
      instruction to the author is `governance/ops.py:479`,
      `_AUTHOR_DSL["decomposition"]`; the content contract is the spec
      `2026-09-05-decomposition-node-conveyor-design.md` §3; disp is engaged
      only for `behaviour-spec` (`governance/runner.py:1568`). The first claim
      was a conclusion from a failed search, the second — from the fact that
      disp takes part in the pipeline at all. A cross-repo request is NOT
      needed: its necessity is not established, and it goes to the neighbour
      only on a concrete change of its contract or consumer.
      The DSL itself specifies the "Subject" as prose verbatim (`then a prose
      paragraph (subject, boundaries)`) — being prose is declared by the
      contract, not something that came about historically.
      The contract draft and the owner's review are in
      `_cowork_output/proposals/decomposition-deliverables-contract/`.
      **The contract was approved by the owner on 2026-09-21 and fixed in the
      canonical spec** — `2026-09-05-decomposition-node-conveyor-design.md` §3b.
      The trigger condition is met, the tag is removed: the item is actionable.
      Decisions on the three open questions: (1) a deliverable is a separate
      `statement` describing the observable result, not the author's action and
      not the presence of a file; `kind` classifies, `id` links, `statement`
      obliges — a kind and an identifier are not enough, they let you refer to
      it but do not say what confirms the presence; (2) an addressed reference
      is `acceptance#AC-07`/`design#<id>`, resolved inside the bundle; line
      numbers and heading text do not count as identifiers, an item without
      a stable ID must be given one; `traces_to` remains the link between
      documents, `sources` refines it for a deliverable; (3) what is versioned is
      the DT DIALECT (`dt_contract_version: 2`), and the absence of the field
      does NOT prove legacy — the mode is determined by the declared version,
      otherwise "an old bundle" would become a universal excuse.
      The link to the checklist is declared, not guessed by the bridge from a
      path or similar text: a path match is the same proxy the contract
      rejects, only applied from the other side.
      The implementation must carry two regressions: DT-04 passes (no duplicate
      is created, and its absence is proven by an explicit link to the existing
      item), and **a mandatory failing example** — the loss of a declared
      deliverable during the carry-over. Without the second, the carry-over check
      would remain a statement about itself.
      **The delivery order is fixed** (owner's decision 2026-09-21):
      guard and barrier → carry-over and reference resolution → new authoring.
      "Any combination is safe" was wrong: without the barrier the bridge would
      have accepted a bundle with a declared `delivers` and silently lost it
      when rendering by the old contract. Each barrier is removed TOGETHER with
      what makes it unnecessary, not earlier: the bridge barrier — by slice 2
      together with the carry-over; the transitional default
      `RunState.allow_legacy_dt: True` — by slice 3 together with the
      authoring that emits `dt_contract_version: 2`.
      **Slice 3 delivered:** the authoring prompt carries the version and the
      `delivers` grammar (the closed vocabulary of kinds is DERIVED from the
      guard, not retold in a second place), the default is flipped to `False`.
      Lesson of slice 3: a dataclass default judges OLD `run.json` files — on
      the `start()` path it is not visible at all, the coordinator always
      passes the value explicitly, and the mutant that rolled it back survived.
      One rule for both inputs: absence (of a version in the document, of a key
      in the state) does not turn on the compatibility mode — otherwise it
      would be enough to present an older file.
      **Live acceptance passed 2026-09-21** — run
      `s6-op-resume-devtools-276-20260921-2c43e7` on our own repo, the subject
      being the real devtools#276. Three observations, each by the judges'
      verdict, not by the model's self-report: live authoring emitted the
      version and 22 deliverables (14 with `covered_by`); the gate accepted the
      output with 0 errors and 0 warnings (`gate-findings.txt` was not created
      at all); the delivery projected all 22 into the live `tasks.md` — 3
      meta lines, 8 own items, 14 covered ones in 9 scenario items. Path:
      bundle PR #296 → §I12 six nodes (#297–#308) → tasks PR #309.
      Evidence: `docs/evidence/2026-09-21-dt-deliverables-live-acceptance.md`.
      Two acceptance findings — devtools#277 confirmed live (the forge
      rejected the agent merge of finalize on all six nodes) and an
      impractically long annotation of a covered deliverable (owner's decision).
      **§3b.6 delivered** (last): the carrier is `restates: DEL-NN`,
      a declared link, not a conclusion from similar wordings. The guard judges
      the structure (the target exists, belongs to another DT, that one lies in
      the transitive closure of `depends_on`, chains are forbidden), semantic
      equivalence is judged by review. A restatement goes into the checklist as
      a CHECK and names the original task; the bridge has no right to claim
      "already done" — a graph edge speaks about order, not about the result.
      Lesson of §3b.6: the mutant "self-reference allowed" SURVIVED on the
      first wording of the test. A self-reference incidentally violates two
      more invariants, and the assertion was confirmed by the existence of
      SOMEONE ELSE'S finding in which the same word happened to occur. The test
      is tied to the cause — the second time for the same class.
      **Slice 1 delivered** (devtools#289): `dt_contract_findings` —
      the DT dialect version and the shape of `delivers`, the parameter
      `allow_legacy_dt` (the signature default is off: the absence of a version
      does NOT turn the mode on, the operator does), plus a fail-closed bridge
      barrier on the declared version. Called from the S4 gate
      (`GC-DT-CONTRACT`) — the operator's decision travels as the state field
      `RunState.allow_legacy_dt` and the flag `start --[no-]allow-legacy-dt`,
      so that `resume` judges the same document by the same rule. The previous
      wording of this item claimed that "the coordinator passes the decision to
      the guard and the bridge in the same way" — that was wrong:
      `task_bridge.deliver()` has no compatibility parameter at all, the bridge
      refuses on the fact of the declared version and knows nothing about the
      mode. The acceptance of the slice confirms ONLY the version and the shape.
      **Slice 2 delivered:** resolution of `sources` against the node index
      (`node_index` is a parameter WITHOUT a default: `None` meaning "then we
      do not check" would turn the caller's forgetfulness into a quiet
      switching-off of the check), the `covered_by` link, the bridge's
      projection — the meta line `**Delivers:**` and the checklist items from
      ONE set, post-conditions after the render and after the carry-over of
      §I11. The bridge barrier is removed together with the carry-over, not
      earlier.
      The guard stayed without file input/output: the gate reads the files and
      builds the index.
      The mandatory failing example of §3b.5 turned out not to be hypothetical:
      `covered_by` is checked against the `scenarios` of THE SAME DT, while the
      bridge's group is built from the scenarios FOUND in the behaviour-spec —
      a scenario declared in the DT and absent from the behaviour spec passed
      the guard and lost the deliverable silently.
      Lesson of slice 2: do not falsify the post-check after the carry-over
      through `deliver()` — the live carry-over does not delete lines, and its
      refusal would not be observed on any input. The wiring is checked by a
      plant at the seam (a substituted carry-over drops an item), not by the
      colour of the run.
      Lesson of slice 1: the mutant "compatibility masks an unknown version"
      SURVIVED on the first wording of the tests — the run went red from an
      unrelated finding "delivers is missing", and the assertion was confirmed
      by the existence of someone else's error. The test is tied to the cause.
      A separate point of the request (DELIVERED by the `restates` field): the
      projection must take into account what is already done —
      `retention_days` is declared both in the subject of DT-01 and in the
      subject of DT-12, and today's run has already implemented it. Otherwise
      the obligation will arrive again as new work.

- [x] verify-DTs in the decomposition bridge are enabled after the delivery of verify-first @id:decomposition-verify-first-unblock @owner:github:andrei-shtanakov @blocked_by:spec-runner#367
- [x] Accept the verify-first file target contract (inbox devtools#201, slug: verify-first-file-target-contract-accepted; spec-runner TASK-015): a bare `checked_by target: tests/x.py` without `::` is a legitimate element of `**Verifies:**` (composition by the adapter's reporter, the accounted-for rule + "at least one executed", asymmetry with node id), therefore in `task_bridge` remove "full selectors INTENTIONALLY" from the verify-DT render contract, do not render `kind: manual` targets (documents) into the group, the probe to the neighbour — on the shape of the vocabulary (a subset: only a test file under an adapter with `supports_file_targets`; directories/glob/non-test files — a `validate` refusal) @id:accept-file-target-contract @owner:github:andrei-shtanakov — PR of this branch
  Source: `docs/architecture.md` of spec-runner (after #457), devtools#201.
  The implementation of this item must also close the original incompatible
  contract devtools#159: a separate task for the file→node-id conversion is no
  longer required.
  Evidence: `task_bridge` passes a file target as declared, excludes
  `kind: manual`; S4 and deliver read the adapter's vendored capability
  boundary and require `path:line` from ExUnit before creating the branch. The
  live probe reconciles pytest/ExUnit and the refusal codes with the real
  spec-runner vocabulary.

## Triage of open governance debt — 2026-09-13

> Owner's decision: internal issues are accepted not as a line-by-line mirror
> of GitHub but as self-contained workstream items. Each child issue stays
> open until merged evidence for exactly its own requirement. Launch order:
> first review fidelity and the active fail-honest supersede, then file-target
> #201; document-runner — before the next behaviour authoring; the residual
> bridge/waiver minors — after #201, so as not to edit one surface
> in parallel. The legacy-v1 debt has an explicit trigger and is not executed
> before it. All the listed child issues are internal, without the `inbox`
> label; the derived acceptance of ADR-ECO-006 does not apply to them. The only
> inbox here is #201, and its slug is on the line of its own checkbox above.

- [x] Fidelity of the terminal review: the reviewer's tree matches the head of the diff, and the locally materialized head is checked by SHA before the paid call @owner:github:andrei-shtanakov @id:review-evidence-fidelity-wave — PR of this branch
  Sources and mandatory acceptance: devtools#136 (freshness of the materialized
  HEAD) and #166 (review-pr sees the head tree, not base). One workstream for
  the common cause "trusting the checkout instead of the SHA", but a separate
  regression test for each entry point; fixing one does not close the other.
  Evidence: `accept-pr` compares the returned `git rev-parse HEAD` with
  `headRefOid` before `changed_paths` and the paid review-kit; the direct
  `review-pr.sh` reads the exact head from a temporary detached worktree,
  executing kit/prompt/schema from the trusted source checkout, and removes the
  worktree on any exit. Regression — `tests/test_governance_accept_pr.py`,
  `tests/test_governance_ops.py`, `tests/test_review_pr.py`.

- [x] Leftovers of the document-pipeline authoring of the behaviour node: align the doc checklist with the DSL gate, define the self-target anchor and make a repeated launch idempotent @owner:github:andrei-shtanakov @id:behaviour-document-runner-residuals — live run 2026-09-15 (spec-runner#480, `docs/evidence/2026-09-15-need-stage-live-run.md`): disp converged in 2 rounds, the pins are in run.json; two config/tree defects — PR #248, #249
  Source: devtools#204 after merged PR #203. Before implementing, check the
  contract of the existing pipeline-dir against the disputatio code and choose
  exactly one retry/resume path; do not substitute a stub test for the live
  paid run in the evidence inventory.
  Code — PR #242 (checklist B0 from `_AUTHOR_DSL`, self-target anchor in XDG,
  pin of the slug and the anchor in run.json, resume only for a pipeline
  started by this run, manual exit from the pin) + a follow-up canonicalizing
  the anchor; #204 closed with evidence. The checkbox — after a live run of
  behaviour authoring through disp (the next one is stage E2), not by stub
  tests.

- [x] Fail-honest tasks reissue: the state carry-over, the bundle composition and the deletion of the replaced branch give distinguishable confirmed outcomes without silence and without a traceback @owner:github:andrei-shtanakov @id:tasks-supersede-fail-honest-wave — devtools#177: PR #207; #168/#181: PR #208; #175: this PR
  Sources: devtools#177 (first distinguish ops facts from an unavailable base),
  #168 + #181 (a single composition guard for a missing directory and all
  entry points), then #175 (do not hide an unconfirmed branch deletion;
  use the distinguishable result of #177). DONE — only with a separate
  regression/evidence for each of the four classes.

- [ ] Legacy-v1 follow-ups of the reissue: fail-closed for completed without a PR, an honest reconcile→abandoned trace before a no-op and a mandatory §I8 reconciliation when there is a stray `.md` @owner:github:andrei-shtanakov @trigger:"перед следующим переизданием legacy-v1 воркстрима" @id:tasks-supersede-legacy-debt @epic:eco.dark-factory
  Sources: devtools#170, #171 and #173. These are rare emergency entries, not
  the current v2 path with `content_anchor`; until the trigger the item stays
  waiting but does not get lost in the scatter of GitHub. devtools#169 is
  deliberately not included here: there is no behaviour defect, the optional
  API refactoring is closed not planned.
  2026-09-27: #170 closed by a separate PR (fail-closed, as with an ordinary
  delivery). #171 and #173 are the subjects of the live acceptances of waves
  (the bundles `workstreams/i5-traceless-noop-after-abandon-20260923/` and
  `workstreams/stray-md-disables-i8-for-legacy-v1-20260922/` are approved) and
  are executed by the pipeline per their own specs, not by a manual edit
  (owner's decision 2026-09-27; the manual attempt is the closed PR #438).

- [x] Execute the approved tasks spec stray-md-disables-i8-for-legacy-v1-20260922 (devtools#173) with spec-runner on devtools itself: a tracked `spec-runner.config.yaml` (integration_pr, spec_governance strict, harness_guard strict, tests with `--group governance`), then `run --strict`, an integration PR through the review loop and `make accept-pr` (owner's decision 2026-09-27) @owner:github:andrei-shtanakov @id:stray-md-tasks-run @epic:eco.dark-factory
  Done 2026-09-27: config PR #441, run `completed=3 failed=0`, integration PR #443 → `ae075cc`; devtools#173 closed.
- [x] The wave's edge-check does not pay again for edges with an unchanged D9 key and a last PASS: a repeat after an ERROR/FAIL of one edge (`stopped_review` → `resume` → `run_level`) re-checks only the edges without a valid PASS for the key (edge-check spec D10/D11 §6.2); the negative twins — a new key, ERROR, a last FAIL, an edit of the bundle (devtools#445; the predecessor devtools#276 is closed — S6 was removed in S13, `f42c00b`) @owner:github:andrei-shtanakov @id:edge-reuse-by-result-key @epic:eco.dark-factory
  Done in place (without a bundle, owner's decision 2026-09-28): `run_check` got a `lookup` hook before the model call, the coordinator reuses the key's valid attempt with a PASS; the `run_level` probe — 1 model call instead of 2.
- [x] ~~`**Touches:**` in the tasks of a tasks spec (inbox devtools#474, slug: tasks-touches-field; from: spec-runner#601)~~ @owner:github:andrei-shtanakov @id:tasks-touches-field @epic:eco.dark-factory — NOT BEING DONE: #474 closed not planned 2026-10-04 per spec-runner's answers
  Accepted 2026-09-29; the bridge does NOT emit the line while there is no authoritative complete source. Measurement: the DT `delivers` is not file-level (kind module/capability/document, `sources` are bundle nodes), what is file-level in a DT is only partial (`verifies`, `checked_by` — tests), the production code to be edited is not declared anywhere. An incomplete Touches is worse than an absent one (preflight is fail-open on absence, a block on what is declared). Waiting for spec-runner's answer in #474: (1) is the absence of the line = skipped? (2) is Touches checked against the task's actual diff? On "yes" to (2) — an optional `touches:` field in the DT dialect, the bridge carries it over verbatim; on "no" — we do not emit it.
  spec-runner's answer 2026-10-04 (code master b22d967): (1) yes, fail-open — but this is only preflight pre-diagnostics; (2) **no** — `Touches` is not checked against the actual diff anywhere; (3) harness paths are in fact caught by tripwire #64 regardless of `Touches`, but only with `harness_guard: strict` and only around the GREEN call (RED/verify-first and edits of `post_done_hook` are not covered — spec-runner files these holes as issues on its own side). By the rule above — we do not emit the line: there is no complete source, what is declared is confirmed by nothing, protection of the TASK-022 class is given by `strict`, not by `Touches`.

- [x] Reuse of an edge-check PASS — binding to the coordinator's record (devtools#469 point 1) @owner:github:andrei-shtanakov @id:edge-reuse-hash-binding @epic:eco.dark-factory — withdrawn as already done (owner's decision 2026-09-29)
  Measurement before code: `_reusable` already requires TWO consistent artifacts — the edge file and a `ledger.jsonl` line with the same D9 key and attempt, `PASS` (D10); a blind plant of a file is not reused either in its own run or in someone else's. A hash of the file in the same ledger would add nothing — whoever forges the line will write in the hash too. Tests of the table: `test_blind_edge_file_without_ledger_line_is_rechecked` (a file without a line), `test_reuse_falls_back_to_a_check_when_the_edge_file_moved_on` (a different attempt), `test_reuse_only_under_the_same_key_and_a_last_pass` (FAIL; a consistent PASS pair is reused). **Local ceiling:** beyond two artifacts local protection does not grow — everything the runner writes, the agent can write too. Binding to the evidence published on GitHub is rejected: observability is already there (evidence commit + ai-prosto review), the price is a network read and a new failure mode on resume. The next step is the sandbox (below).
- [x] Author agent sandbox — the write boundary of the authoring call (devtools#469 point 2; the next item after point 1 was withdrawn): Seatbelt/`sandbox-exec` on macOS with writes only into the node's working directory, a container/separate uid on the VPS; shape it as a tasks spec, not as an increment @owner:github:andrei-shtanakov @id:author-agent-sandbox @epic:eco.dark-factory
  spec-runner's executors are the neighbour's zone: spec-runner#600.
  **v1 closed 2026-10-13** (the claude path on macOS; tasks spec `spec/author-agent-sandbox-tasks.md`, design `docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md` rev 3.1, #594): the protected chain H1 (#596), code TASK-001–006 (#597–#602), admission of claude 2.1.296 (H2 #603), live acceptance TASK-007 (#604, #605, protocol #607, #608), documentation TASK-008. **A sandbox with limited guarantees, not full isolation** (§17): reads, network, the GitHub API via found tokens are not restricted; the protection is against the author agent during the call and its descendants, not against a deliberate PR into unprotected runner code (Q2, §19 point 3). The VPS is not a container: there is no authoring there, a refusal before the call (§13). Outside v1, as separate slices (not opened): disp, codex and other harnesses (currently a refusal at the boundary).

- [ ] Authoring sandbox — the disp slice: a boundary around the agent subprocesses of disputatio, the coordinator stays trusted @owner:github:andrei-shtanakov @id:author-sandbox-disp @trigger:"понадобился авторинг через disp (`--author-backend disp`)" @epic:eco.dark-factory
  Currently `author_backend=disp` is a refusal "disp is outside v1" at the launch boundary (`docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md` §11, §13): the whole disp process would end up under the wrapper, and its coordinator writes into the target's `.git`. A separate design, its own live acceptance.
- [ ] Authoring sandbox — the codex slice: a check of isolation and of the harness state (`~/.codex`, `CODEX_HOME`), its own admission @owner:github:andrei-shtanakov @id:author-sandbox-codex @trigger:"авторинг понадобился не на claude (лимит подписки claude или решение владельца)" @epic:eco.dark-factory
  Currently authoring with any harness other than claude is a refusal at the launch boundary (Q1, `docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md` §13; measurements §8/S2). Review by codex and interactive work are not affected. There is no automatic replacement of codex with claude and none is being introduced.
- [ ] Authoring sandbox — the runner reads the bundle through a safe primitive: the source layer, neighbouring nodes, the edge-check subject, the stamp @owner:github:andrei-shtanakov @id:author-sandbox-bundle-safe-reads @trigger:"первый случай ссылки или FIFO в бандле, либо решение расширить гарантии песочницы за v1" @epic:eco.dark-factory
  Limit §17 point 10 (`docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md`): the runner reads these files the ordinary way (including `governance/edge_check/coordinator.py` following links before checking the copy); they are not writable by the agent, but a link or a FIFO that arrived by a merged PR is not filtered out. A hardening, not v1.
- [ ] Authoring sandbox — Apple Events: prove that event delivery from under the profile is closed, or close it by an explicit prohibition @owner:github:andrei-shtanakov @id:author-sandbox-apple-events @trigger:"появился способ доказательной проверки доставки, либо решение расширить гарантии песочницы за v1" @epic:eco.dark-factory
  Limit §17 point 7 (`docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md`): under the prefix mach prohibition Apple Events get no reply (the admission probe of 2.1.296 — "no answer"), but a hang ≠ the absence of delivery; the other XPC services are not enumerated (`allow default`).

- [x] A tasks spec draft does not carry a new `upstream_hashes` pin (inbox devtools#467, slug: tasks-draft-pin-vs-dec-008; from: spec-runner#426) @owner:github:andrei-shtanakov @id:tasks-draft-pin-vs-dec-008 @epic:eco.dark-factory — PR of this branch
  Owner's decision 2026-09-28 — option 1 (we do not touch DEC-008): the first delivery and NSD — without a pin, a reissue carries over the pin of the delivered revision, the pin is set only by `spec approve --profile`. Pre-check on the #171 spec: a draft without a pin — `spec-runner validate` 0/0, approve with a profile pins the current blob itself, steward does not look at drafts with its stale check.

- [x] Replacement of a rejected first delivery of a tasks spec: the ledger state "no successful delivery" (NSD) and the move `--supersede --replace-revision 1 --reason …` when the v1 PR was closed without a merge; spec `docs/superpowers/specs/2026-09-28-v1-closed-pr-redelivery-design.md` (rev 3.1, 3 rounds of local review), plan `docs/superpowers/plans/2026-09-28-v1-closed-pr-redelivery.md`; Q-1 (the "closed by a human" gate) — owner's decision; the first live acceptance — devtools#171 (PR #373) @owner:github:andrei-shtanakov @id:v1-closed-pr-redelivery @epic:eco.dark-factory
  Implementation of Tasks 1–5 — PR #455 (c3e361f). Live acceptance (Task 6) passed 2026-09-28: the move on the #171 run → tasks PR #456 (revision 2, `nsd: true`, `tasks_version: 1`, the Q-1 gate let it through without `--owner-confirm` — #373 was closed by the owner) → approve stamp #459 → spec-runner run 3/3 → integration PR #463 (e1db2cd); #171 closed. Along the way: #457/#460 (run config), spec-runner#593 (`executable_of` and flag values).

- [x] Bring the wordings and the protective checks of the governance contract in line with the actual guarantees without extending the runtime mechanics @owner:github:andrei-shtanakov @id:governance-contract-truth-batch — PR #239 (#182/#185/#195/#237, agent-merge 61e1e2f) + PR #240 (#184, harness, merged by a human 592393b); all five issues closed with evidence
  Sources: devtools#182 (the blob-anchor boundary), #184 (`merge-pr.sh` is policy
  and defense-in-depth, not a security boundary), #185 (the movement of the base was
  not checked; #237 — the same `else` branch: ABSENT of the tip after D1) and #195 (two known holes of the blind zones guard). This is one small
  batch, but #195 must keep the negative self-check: an edit of the prose alone
  is not enough for it.

- [x] Residual debt of decomposition/task_bridge: bring the legacy graph, the verifies parser and the waiver contract to one executable form after the file-target cutover @owner:github:andrei-shtanakov @id:task-bridge-residual-debt-wave — runtime PR #214 + the contract/test-only PR of this branch
  Sources: devtools#123 (the remaining linearity of the legacy graph; the already
  closed Traces/owner_role are not to be redone), #162 (three local verifies
  leftovers), #198 (three leftovers of the waiver projection) and #200 (false
  comments + a non-hermetic probe). Acceptance must tell apart runtime fixes,
  contract clarifications and test-only changes; access to the neighbour
  spec-runner in an ordinary pytest does not become an implicit mandatory
  dependency.
  Runtime sub-wave #123+#162 — PR #214: legacy Feature sections
  diverge into independent branches and are joined by a featureless task;
  the verifies parser does not treat an orphan path or Markdown prose as an
  executable group and reports both allowed indentation forms. Contract/test-only
  sub-wave #198+#200 — the PR of this branch: the actual waiver carriers are
  described without the withdrawn statements, the author prompt is pinned to the
  class and sanction vocabularies, both neighbour probes require an explicit
  opt-in and have a hard timeout.

- [x] Verdict base pin: `merge-pr.sh --expect-base` is to be checked against the live tip of `origin/<base>` (`git/ref/heads`), not against `baseRefOid` — the forge's snapshot of the PR base, which does not move without update-branch (a false "base moved" refusal on the live acceptance of E1, spec-runner#512, three rounds in a row); the `accept_pr` diagnostics on code 5 also move to the live tip; after that a repeated acceptance with an unmoved merge-base inherits the verdict by `head + fp` for free (already in review-pr.sh) — an automatic retry (D2) is opened only on a live observation of the race; auto-update-branch is not introduced @owner:github:andrei-shtanakov @id:merge-base-live-tip-fp-reconcile — spec #234/#235 (accepted), D1 — PR #236 (merged by a human, 9b58582), #223 closed
      Source: devtools#223. Design — `docs/superpowers/specs/2026-09-15-merge-base-live-tip-design.md`
      (accepted 2026-09-15): D1 — now, as a separate PR; D2 — not to be done until
      a race is observed; D3 — without update-branch; D4 — not to be introduced, the
      review scope is fixed in CLAUDE.md by the same PR. D1 edits `merge-pr.sh` (the harness path and
      the authority root): review from the trusted tree, merge by a human; D2 —
      the ordinary path. Acceptance: a planted `baseRefOid ≠ live tip` (the merge goes through) and
      `baseRefOid == base0` with a moved tip (code 5 diagnostics),
      a live scenario of two parallel PRs without update-branch and without a second
      review.

## Development plan for the "interview → implementation" pipeline — accepted 2026-09-13

> Source: prograph-vault `authored/notes/2026-09-13-pipeline-interview-to-implementation-plan.md`
> (PR vault#126, merged by the owner 2026-09-13). Here — only the items whose
> change owner is devtools: E0.6 (durable governance-state) and E1 (the pipeline
> entry from a discovery-brief). The inventory of spec-runner state went out as
> inbox issue spec-runner#478 (slug `executor-state-inventory`) — that is not
> an item of this plan (ADR-ECO-006). Order per §4 of the plan: E1 after items
> 1–3 of the governance debt triage (fail-honest supersede is already closed by PR #209),
> because both pieces of work edit task_bridge and S2.
> Invariant §2.2: a result needed to continue, check or
> reproduce a run does not exist only on the operator's machine.

- [x] E0.6a Recovery of the spec-loop ledger from GitHub facts: a repeated `make spec-loop` for (repo, subject) without `out/governance-runs/` finds the bundle PR by the branch prefix `spec/<slug(subject)>-*-behaviour` (the ws-id carries the start date, without the ledger it is known only from the branch name; several matches — fail-closed, `--ws-id` is mandatory), node statuses — from the bundle frontmatter, the tasks PR — by branch (durable reconciliation already exists); acceptance — run R3 continued after `out/governance-runs/` was deleted (the only place of the ledger; `.steward/` in the target repo is transient and carries no durable state) @owner:github:andrei-shtanakov @id:durable-governance-state-ledger
      The scope is limited to the R3 state (plan §3 E0.6). What cannot be recovered
      from GitHub facts is to be named explicitly in the report, not kept silent:
      fail-closed with a hint about which fact is missing.
      Delivered by devtools#211. Live acceptance 2026-09-13: in an isolated
      temporary clone and with an empty `RUNS_ROOT` the real R3
      `real-llm-provider-adapters-20260907-d0844e` from kapelle#76 was recovered, the
      repeated S8 finished with `exit=0`, the existing tasks PR kapelle#77 was found
      by the reconciliation; external mutations were forbidden by the smoke harness
      and were not attempted.
- [x] E0.6b The S8 verdict travels inside the tasks PR of the same cycle: `deliver` puts `out/governance-runs/<run-id>/s8-gate-verdicts.jsonl` (gate-verdicts/v1; the gate's original write location `.steward/gate_verdicts.jsonl` in the root of the target repo is cleaned up after S8) into `workstreams/<ws-id>/evidence/` in the same commit as the tasks spec; no separate evidence PR is created, the tasks PR has no S8 of its own (terminal) @owner:github:andrei-shtanakov @id:s8-verdict-in-tasks-pr
      Order in the code: `resume` → `completed` (S8 inside) → `deliver`
      (`governance/spec_loop.py`). It edits `task_bridge` — hence after
      #201, like the other bridge edits (triage 2026-09-13). The alternative
      without writing to the repo — a check run on the sha of the bundle merge — was not chosen.
      Delivered by the PR of this branch: the regular `deliver_for_run` reads
      verdicts from the ledger fail-closed before the write-ahead delivery, and `deliver` moves
      the exact bytes into one `commit_paths` together with tasks; a direct legacy call
      without a run context keeps the previous contract.
- [ ] E2 The Need stage is invoked by the run, customer route: `spec-loop --need --frame customer --stakeholder <role>` — `start` through the `Ops.discovery_*` port, a persistent `waiting_interview` without a branch/worktree/authoring, the pause prints the exact `discovery answer` command (the answers are a human's, outside spec-loop), `status` 0 → `brief` into tmp → `inspect_brief` → `os.replace` → `state.brief` → S1 per E1; `stopped_interview` is resumable; recovery `--session` only for an orphan; `--new-run` only for runs before S1; a transport contract with synthetic code 1; live acceptance with a real stakeholder @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:spec-loop-need-stage
      Design — `docs/superpowers/specs/2026-09-15-need-stage-design.md`
      (agreed section by section 2026-09-15, owner's decisions D1–D6). Tests by
      layers runner/spec_loop/RealOps + an opt-in smoke with the real discovery;
      negative controls for the three guards. Evidence of the live run — §9 of the spec.
      Code — PR #246 (branch feat/need-stage; Tasks 1–11 of the plan, opt-in smoke
      `DEVTOOLS_DISCOVERY_SMOKE=1`); the checkbox — after the live acceptance of §9 of
      the spec with a real stakeholder.
      Live acceptance 2026-09-15/17 on spec-runner#480 — evidence
      `docs/evidence/2026-09-15-need-stage-live-run.md`: the Need stage and the path
      up to S5 worked without manual interventions; disp authoring converged;
      S3–S6 (eight rounds of terminal review of the bundle, three of the four
      findings of round 8 were left unaddressed until the manual merge) and the S7/S8
      reconciliation after the agent merge #253 brought the run to `completed`
      (S8 authoritative gate exit=0). Four devtools defects are merged (#248,
      #249, #250, #253 — resume did not reconcile PR spec-runner#522,
      merged by a human manually from `stopped_review` bypassing S7, 4 review
      rounds). By the letter of §9 the acceptance is NOT complete: `waiting_human_merge`
      was not passed by the runner, the tasks/approval PRs were not opened, there is no
      approved tasks spec — the checkbox stays open until the owner's decision.
      The leftovers of round 8 were reworked 2026-09-18 (evidence, section «Остатки
      круга 8» ("Leftovers of round 8")): two findings of the three are closed in
      spec-runner — the `restore` rule (#524 `312d7f0` + #526 `ef8b32e`) and the type
      of the guard's refusal (#524); the third (`doctor`) is not closed, moved out to
      spec-runner#525.
      The review of the rework found, beyond round 8, two defects that were already
      sitting in master: a false statement in Must FR-05 and an uncomputable criterion
      of step 5 — both fixed in #526, the key became a closed list of subcommands
      plus an acknowledged checkpoint with a mechanical completeness guard. The accepted
      **Owner's decision of 2026-09-20 is taken: §9 is split (revision 6 of the
      spec).** The half "the Need stage works" is recognised as done by this same
      run (§9.1); the checkbox is closed by the §9.2 follow-up —
      `@id:s7-control-run` below. The end-to-end criterion "not a single artifact was
      created by hand" is not struck out: §9.3, the trigger is the first external
      project of the polygon. Basis — the vault note `2026-09-20-pipeline-and-polygon-decisions`.
      The
      owner-accepted gap (a silent loss of an edit on death within the checkpoint
      delivery window) — spec-runner#527. The cost of the rework: 14 paid
      rounds of terminal review (5 on #524, 9 on #526).
      The diagnostic leftovers of the review of #246 were closed 2026-09-20 (devtools#247,
      the PR of this branch) — they did not change the behaviour of the state machine, but
      both edits remove a false message. The findings file is now removed on
      entry into the STAGE, not in the code 20 branch: its existence is itself
      the sign "the current stop is a findings stop", and a past file was printed as
      the reason of someone else's stop. Enumerating the invalidating transitions (as
      the request proposed) would mean keeping an inventory; the entry into parsing
      the answer — my first attempt — is incomplete too, it is bypassed by the shortcut
      `_interview_poll` → `_interview_publish` after brief 10/11 (a finding of
      the review on PR #274). The entry into the stage is the only point through which
      all routes pass. The stop hint of the Need stage is reduced to one function,
      `_report_interview_stop`, called by both the dispatcher and the start path:
      before, start went into `_report_state` and advised `behaviour-run
      resume`, although there is nothing to recover — `discovery start` returned
      1/2 and the session does not exist. Along the way the list of resumable
      statuses was removed from `_report_state`: it went stale silently when E2 added
      `waiting_interview`/`stopped_interview`. Reducing two texts to one
      function made the order of the branches a statement (before, it was held by
      the code structure), so the orphan is checked first and this is fixed by
      a test: while there is no session, "answer the findings" is advice into the void.
      The need-stage spec is brought into line: the removal of the file is no longer
      tied to transition 20 either in the §5.1 table or in §5.3.
- [ ] E2 Engineer route of the Need stage: `--frame engineer --traces-to <approved customer-brief>` — a preflight with an explicit `status: approved` check, a durable copy of the upstream in `brief-input/00-discovery/` with `upstream_blob`, `discovery_start(..., upstream_path)` on the copy; the route refuses before the run-id until it is implemented @owner:github:andrei-shtanakov @epic:eco.dark-factory @blocked_by:todo://devtools/spec-loop-need-brief-human-merge-live @id:spec-loop-need-engineer-route
      **Revision 7 of the spec (2026-10-08):** the route follows §11 of the need-stage
      spec (variant A: engineer as a separate run, `--approval-pr`, evidence
      from the forge only, write-ahead id, run lock); the plan —
      `docs/superpowers/plans/2026-10-08-need-stage-engineer-route-plan-{a,b}.md`.
      The checkbox — after the live acceptance of §11.8 (the provenance guarantee — only
      engineer `--need`; unrecoverability after the loss of the `start` answer until
      discovery#63 is an accepted limitation).
      **Partial live acceptance of §11.8 — 2026-10-10**, evidence
      `docs/evidence/2026-10-10-engineer-route-live-run.md` (sandbox
      `andrei-shtanakov/spec-loop-sandbox`, subject "CLI with `--version`", the
      owner's answers in the role). Passed: customer `--brief-only` → brief PR →
      `brief-approve` → engineer `--need` up to E1, both negative controls.
      Clarifications of the criterion by the owner's decision: E1 is done, S1 authoring
      was not started (no `profiles/team-exp.yaml` in the target); the second negative
      control is a merged PR of inadmissible composition (`pr_files`), not a real bundle PR.
      **The checkbox is open (owner's decision 2026-10-10)** until the remaining live
      step — the item `@id:spec-loop-need-brief-human-merge-live` below: the brief PR
      of this acceptance was merged through the web interface, the review of the brief PR
      and the check of the request in `human-merge.sh` were not executed live. No new
      interview is started for the sake of this — we wait for the nearest real
      brief PR. Open defects of the acceptance: #576, #577, #580.
      **Unblocked 2026-09-18.** It waited for point 1 of discovery#49 (accepting the
      upstream on `start --frame engineer`); the neighbour delivered it with PR
      discovery#50 (`49dbc2a`, master) together with point 2 — the producer's item
      `todo://discovery/orchestrated-start-upstream-and-session-id` is closed.
      Point 3 (session metadata in the envelope) the neighbour did not take into scope —
      an improvement, not a blocker.
      Three divergences of what the neighbour delivered from the accepted design
      (`docs/superpowers/specs/2026-09-15-need-stage-design.md`, §5.6 and D6),
      which the implementation must take into account:
      1. The name of the durable copy inside the session is a **fixed `upstream.md`**,
         not the `<basename>` of the source: if the basename coincided with the name
         of the final brief, `traces_to` would resolve to the brief itself — GC-16
         is green, while GC-05(engineer) would check the document against itself (a
         silent false pass). The provenance of the source stays with the caller
         (`interview.upstream_blob`), the name in the session is no longer
         informative; the neighbour rejects `brief --out .../upstream.md` of such a session.
      2. The neighbour validates the source **before** creating the session (`schema:
         discovery-brief`, `interview.frame: customer`, `status: approved`,
         zero error-findings of `gate_check`). The devtools preflight is not cancelled —
         a refusal before the run-id is cheaper — but it is no longer the only one, and
         the refusal text must not claim otherwise.
      3. `--session-id` removes the orphan class "the session is created, the record
         did not make it" by construction: the caller writes the id write-ahead. The
         emergency entry `--session` is after that needed only for sessions created
         without a caller-assigned id.
      The `ENGINEER_BLOCKED` refusal text ("the engineer route waits for discovery#49",
      `governance/ops.py:28`, `governance/spec_loop.py:246`) names a closed
      request: the refusal is correct, the reason in it is not. It is fixed together
      with the implementation of the route, in the same PR.

- [ ] The rest of the E2 live acceptance (§11.8): on the nearest real brief PR — review of the brief PR → `make human-merge ARGS='<repo> <PR>'` with the check of the request (`brief_merge_check`) and a merge with a pin of the checked head SHA → append the result to the evidence; after that — close E2 of the engineer route with a separate change @owner:github:andrei-shtanakov @epic:eco.dark-factory @trigger:"ближайший настоящий brief-PR" @id:spec-loop-need-brief-human-merge-live
      The partial acceptance of 2026-10-10 (`docs/evidence/2026-10-10-engineer-route-live-run.md`)
      did not pass this path: brief PR #1 of the sandbox was merged through the web interface.
      The signature is confirmed by forge facts in `brief-approve`, but the live path of
      `human-merge.sh` for `brief/*` (§11.3 point 6, §11.10, T50/T50a) is in the scope of
      E2 and is not checked. We do not start a new interview only for the sake of the
      check (owner's decision 2026-10-10).

- [x] The approval loop of the discovery brief: name the act by which the brief gets `status: approved`, and the place of its signature @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:discovery-brief-approval-act — the act is agreed; what remains is the live check `@id:spec-loop-need-brief-human-merge-live`
      **2026-10-08:** "the neighbour has no approve subcommand" is outdated — discovery#57
      delivered `discovery approve`. What remains on our side — a brief PR with
      a request (`make brief-propose`), `make brief-approve`, the check of the request in
      `human-merge.sh` (§11.3, §11.5 of the spec); it is closed together with engineer-route.
      Today the customer → engineer chain inside one run rests on
      a manual edit of the frontmatter: `--need` emits a brief with `status: draft`
      (D5 of the need-stage design — it does not turn into `approved` automatically),
      while the neighbour's `start --upstream` accepts **only** `approved` and checks
      this before creating the session. On the live acceptance of E1 (phase B,
      `docs/evidence/2026-09-14-discovery-brief-spec-loop-run.md`) the owner's
      approval came as a message in the session, and `status`/`approved_by`/
      `approved_at` were written in by the agent — that is, the signature was made by
      the same hand that it is supposed to restrict.
      D5 promised "a separate explicit act of approval, a separate TODO loop" —
      the loop is not opened: neither here nor in `discovery/TODO.md`, and the neighbour
      has no `approve` subcommand (`discovery/src/discovery/cli.py` — four
      subcommands: start/status/answer/brief).
      **Owner's decision 2026-09-20: the act is the merge of the brief PR by a human's
      account, the frontmatter fields mirror `merged_by`/`merged_at`; the brief
      contract does not change — it has already declared this (`approver` = the
      git-handle of the human who confirmed the PR-merge, C2 REQ-402 + the mirror rule).
      The code belongs to the producer**, not to us: one writer of the frontmatter,
      the mirror rule is declared in the discovery contract, and in the polygon
      model there may be no run at all at the moment of approval. Per
      ADR-ECO-006 the request **discovery#55** (`slug:
      brief-approval-act`) is opened — we do not edit the neighbour with our own
      hands; what stays here is the merge trigger (`human-merge.sh`), the preflight
      refusal and the vendored read-side gate. Basis — the vault note
      `2026-09-20-pipeline-and-polygon-decisions`, decisions 2 and 8.
      It does not block the code — it makes the engineer route unreachable without a
      manual edit of the file.
      **2026-10-11, reconciliation with the owner's decision:** the choice of the act is
      closed. The act is a human merge of a special brief PR with an approval request
      (`make brief-propose`, the check of the request in `human-merge.sh` for
      `brief/*`); `discovery approve` (discovery#57) reflects this act in
      the brief envelope. The code is merged (#571/#572/#573, need-stage spec §11).
      What stays open is not the choice of the act but the live check of the path
      `review → make human-merge` — the item
      `@id:spec-loop-need-brief-human-merge-live` above.

- [ ] Write-ahead session id for the customer route too (now — engineer only, §11.4.5; customer stays on `--session`, §5.3) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:need-customer-write-ahead-id
- [ ] `--repropose` of a brief PR: a new proposal when the previous one is closed without a merge or its policy pin is outdated (§11.10 Q4, outside E2) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:brief-repropose
- [ ] Known hole: E1 `--brief` with a ready engineer brief checks only `status: approved` on the upstream, not the provenance of the signature (the §11 guarantee — only engineer `--need`, §11.10 Q5) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:e1-brief-engineer-provenance
- [ ] Attaching an existing engineer session by the fingerprint of the accepted upstream instead of the `session_unverifiable` stop (§11.4.5) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:need-engineer-session-attach @blocked_by:discovery#63
      Live measurement 2026-10-08 (smoke T52): two simultaneous `start` with one id
      gave `[20, 20]` in two runs out of three — the race of completing the reservation
      at the neighbour is real (discovery#63 point 3); our run lock closes it
      only for our own processes.
- [x] Control run of the S7 follow-up: a cheap `spec-loop --brief` on a tiny subject proves §9.2 of the need-stage spec — the runner reached `waiting_human_merge` BY ITSELF, the merge of the bundle PR was done through `make human-merge` (a human's account from `AUTHORIZED_APPROVER_ACCOUNTS`, login check), `resume` confirmed the fact and moved on to S8, S8 `exit=0` (not `merged_unverified`), a draft tasks PR was opened, an approved tasks spec was obtained; negative control — a merge bypassing the runner is reconciled by `_reconcile_pr_merged_out_of_band`, not lost @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:s7-control-run — run `review-pr-unreachable-base-coverage-20260921-3f8af3`, the PR of this branch
      **The regular path is proven live.** The subject is a real open follow-up,
      `@id:review-scope-unreachable-base-coverage`, the entry is `--brief`, the target is
      the clone `out/live/devtools-s7`. The runner reached
      `waiting_human_merge` BY ITSELF; bundle PR #314 was merged by a human
      (`merged_by=andrei-shtanakov`, the head is pinned); `resume` confirmed
      (`merge: completed`); S8 `gate-authoritative exit=0`, not
      `merged_unverified`; draft tasks PR #328; the tasks spec is `approved` v2,
      `approved_by: andrei-shtanakov`, `validation: pass`. The §I12 path —
      six nodes, #316–#327.
      **The negative control is NOT reproduced live** — an agreed
      deviation (owner's decision 2026-09-21): instead of a live bypass, three
      regressions on the fixed SHA `81d0bae`
      (`test_resume_from_stopped_{review,author,gate}_pr_merged_out_of_band_runs_s8`,
      3 passed). Therefore the wording "§9.2 is proven entirely live"
      is WRONG and must not be used: the live bypass stays
      unchecked.
      Round 1 stopped at S4 with five `GC-DT-CONTRACT` findings — the charter
      was not addressable in `delivers.sources`; fixed by PR #313, it does not need a
      separate open item. The other findings of the run are opened
      below. Evidence: `docs/evidence/2026-09-21-s7-control-run.md`.
- [x] The §I12 procedure names the scope-attestation step: a finalize PR does not go to a human because of a missing approving review @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:finalize-approving-review-step — PR #331
      Observed defect (run S7, 2026-09-21; earlier — the spec-runner chain of
      2026-09-20): the repository rule requires one
      approving review, the author of the finalize PR is the account that started
      the mechanics, and it cannot approve itself. A fresh PR has no approval
      at all: six refusals with code 4 out of six nodes, both runs.
      The mechanics named a human as the remedy ("a human merges"), and
      devtools#277 generalised this to "an agent merge is unreachable by
      construction". The generalisation is wrong: the remedy is a free scope attestation
      (`review-pr.sh`, prose-only is published without calling the model), after
      which the same agent merges by itself — in S7 all six nodes went this way.
      The defect was EXACTLY that the step was not in the procedure.
      ADR-ECO-011 D5 needs no edit: it tells the truth.
      The check for the presence of an approval is PRELIMINARY: it predicts
      one rule, while the merge is allowed by the forge as a whole, so "the approval
      is there" does not promise a merge, and code 4 stays possible under other
      rules (rulesets).
      Closing criterion: `--approve-node` with no effective
      approval does not attempt the merge, keeps the PR and names three things —
      the PR number, the attestation command and the retry command; the retry continues
      THE SAME finalize PR and merges. The regression reproduces both outcomes,
      plus fail-closed on a review list that was not obtained and not counting an
      `APPROVED` overridden by a later `CHANGES_REQUESTED`.
      An auto-trigger of the attestation on `spec/*-final` branches (so that the
      extra command disappears too) is a SEPARATE item, deliberately not taken here.
      **Closed by PR #331** (reconciled 2026-09-22 against the regressions, the checkbox
      was not set by the same PR): `--approve-node` without an effective approval does not
      attempt the merge and names the PR, the attestation command and the retry
      (`test_finalize_without_approving_review_names_the_attestation_step`),
      the retry merges the same finalize PR (`…_merges_after_the_attestation_appears`),
      a review list that was not obtained — fail-closed (`test_unknown_review_list_is_fail_closed`),
      an `APPROVED` under a later `CHANGES_REQUESTED` is not effective
      (`test_changes_requested_over_earlier_approval_is_not_effective`). The second
      half of devtools#277 — `human-merge.sh` under rulesets — was not covered by this
      item and stays in the issue.
- [ ] `atp-platform-testing` catches up with review-kit to the current upstream — by a two-phase re-vendor of the full set, BEFORE development resumes in it @owner:github:andrei-shtanakov @epic:eco.tooling @id:atp-platform-testing-kit-catchup
      Excluded from wave devtools#292 by the owner's decision of 2026-09-21: the
      repo is dormant (zero open issues, last commit on 14.09), and updating it
      is out of proportion to the urgent coverage fix for the other 21.
      State as of 2026-09-21: it sits on `steward @ a2d7e71` (14.09, wave
      devtools#228), two releases behind — it also missed `0a98f23` (19.09).
      The copy is TRUE to its pin (`checksum` matches): this is lag behind
      upstream, not drift of the copy.
      The scope is not "two files plus two PIN lines", as for the others:
      FOUR of the six "unchanged" members differ
      (`build-prompt.sh`, `collect-context.sh`, `checksum.sh`,
      `harness-claude`), and `prose-paths.env` is missing altogether. Hence
      two phases by the transitional-member rule: PR-1 — the inventory of
      `checksum.sh` with the line `?scripts/review/prose-paths.env`, PR-2 —
      the file and its `PIN` line; otherwise the base checker goes red in the
      window between the steps. A single-step re-vendor does NOT fit here.
      Consequence while the item is open: the rule about agent instructions
      (`.claude/*`, `.agents/*`, `CLAUDE.md`, `AGENTS.md` in `CODE_OVERRIDE`)
      does NOT apply to it — such branches still go under prose and get no
      verdict.
      Closing criterion: all eight members of the kit are byte-for-byte equal
      to the current steward upstream, the upstream `checksum.sh` gives 0, and
      the probe `local.sh --fingerprint-only` on a branch with only `CLAUDE.md`
      stops giving code 5 (control: a branch with only `docs/*.md` still
      gives it).
- [x] `AUTHORIZED_APPROVER_ACCOUNTS` survives the process boundary: the approval of a §I12 node is not lost because the merge and the signature check were started from different windows @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:approver-allowlist-process-boundary — the PR of this branch
      Observed defect (run S7, 2026-09-21): candidate #315 was merged
      correctly by an account from the allowlist, but the finalizing command
      (`--approve-node <node>`) was started by another process, where the
      variable was not in the environment. `approver_allowlist()` returned an
      empty set, the loop did not recognise the completed merge as a
      signature and marked the request `approve-1-0-1` as `invalidated`. One
      human act was lost; the same class was already observed on 2026-09-14
      (candidate #492).
      The subject is the HANDOFF of the value, not the choice of policy (that
      is the job of `@id:approver-policy-trusted-source`): today it lives only
      in the env of one interactive shell, and any step executed outside it
      silently sees "nobody can sign".
      Closing criterion: the scenario "the candidate merge is done by process
      A, finalization is started by process B without the variable in env"
      does NOT lead to `invalidated` — either the value is read from a source
      available to both (like `harness.env` for the harnesses), or
      finalization refuses BEFORE creating the envelope with the reason
      "policy unavailable", distinct from "merger not authorized". The
      regression reproduces both outcomes.
      **Done by the PR of this branch — by the second outcome of the
      criterion (refusal, not a shared source):** `authorized_signature` with
      an empty allowlist answers `UNAVAILABLE`, not `FORBIDDEN`;
      `_reconcile_candidate` raises `_unresolved` — the request is alive, the
      fact is not recorded, a retry with the policy completes THE SAME
      candidate. The ground for treating emptiness as a loss rather than a
      decision: since devtools#278 a candidate is not created at all under an
      empty policy. A shared readable source was deliberately NOT opened —
      where it lives is decided by `@id:approver-policy-trusted-source` (a
      source outside the tree being checked), and a second, temporary one
      would diverge from it.
      Regression: `test_finalize_without_policy_refuses_and_keeps_the_request`.
- [x] The §I12 signature policy comes from a source that the checking party cannot change @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:approver-policy-trusted-source — the PR of this branch (code by plan #341)
      Observed defect (run S7, 2026-09-21): `--approve-node` after the
      merge checks the actual merger against
      `AUTHORIZED_APPROVER_ACCOUNTS` from ITS OWN environment. If an agent
      starts the finalization, the policy against which the human signature
      is checked is supplied by the one whose work that signature
      sanctions. The mechanism is declared defense-in-depth, but the wording
      "merge by a human from the allowlist" promises more than it gives.
      This is a SEPARATE cause from `@id:approver-allowlist-process-boundary`:
      that one is about losing the value between processes, this one — about
      trust in the value itself. The solutions differ too: there a shared
      readable source is enough, here a source is needed that is not
      writable by the side that checks (a file outside the working tree
      under the authority root, a forge setting, a separate medium).
      **Owner's decision 2026-09-21: a trusted source was chosen, not
      writable by the side whose work is being sanctioned.** Argument:
      the allowlist defines the approver's authority, so having the executor
      itself pass it does not provide independence of the check. The fork
      "or honestly record that there is no guarantee" is thereby closed as a
      target state — it remains only as a description of the TEMPORARY one.
      Implementation boundaries:
      1. the canonical allowlist is set by the owner OUTSIDE the tree being
         checked, in a configuration with independent access control;
      2. launch arguments and the executor's environment do not override it;
      3. candidate and finalize take ONE pinned version of the policy;
         unavailable or changed — a refusal with an explicit reason, without
         silent substitution.
      Done as of 2026-09-21: the temporary state is named honestly in the
      docstring of `approver_allowlist()` — the check is defense-in-depth and
      does not provide independent authorization. This is NOT closing the item.
      Closing criterion: the policy is read from a source that meets the
      three boundaries above; an attempt to override it by the environment or
      a launch argument is refused; the regression reproduces a policy
      version mismatch between candidate and finalize as a refusal, not as
      a silent recomputation.
      **Owner's decision 2026-09-22 (place and contract):** a separate
      policy repository without write access for the executor; candidate
      pins the version by commit SHA, finalize re-reads from the source;
      unavailability/emptiness/version change — a refusal that keeps the request;
      moving to a new version — re-establishing authorization; the CLI and
      the environment do not override the list. The repository name and access — in
      the design: `docs/superpowers/specs/2026-09-22-approver-policy-trusted-source-design.md`
      + the plan `docs/superpowers/plans/2026-09-22-approver-policy-trusted-source.md`
      — spec and pair converged 2026-09-22 (local Codex cycle), **PR #341**
      merged (D3 signed). **Done by the PR of this branch (Tasks 2–8 of the plan):** SSOT
      of the coordinates under the authority root + a shared `ssot_env.sh`; two GraphQL facts
      of `Ops`; `policy_snapshot` with five refusals, `approver_allowlist` removed,
      an AST guard against the return of reading from the environment; the request pins `policy`;
      phase 1 — one decision about joining before the policy is read, phase 2 —
      re-reading by the pin, a version change → `invalidated` with the reason
      `policy_changed`; `human-merge.sh` checks the login and the pin against the repository
      before the merge. **Task 1 done 2026-09-22 with the owner's permission («да,
      создавай» ("yes, create it")):** `andrei-shtanakov/approval-policy` — public, no
      collaborators, ruleset `main` (deletion, non_fast_forward, required_linear_history,
      pull_request without required reviews, bypass empty); the first policy version —
      commit `12d198fb4db9ed6fbb1c5b00af308eeb31e4ec22`, fingerprint `v1:31bf1658…`
      (the same as in the past ledgers). Verified by a live read:
      `policy_snapshot(RealOps())` → FOUND; under the ai-prosto profile — the same SHA.
      Code merged in #344 by the owner's merge. Test-bench trap: SHAs in stubs must be hex
      (`p`*40 does not pass pin parsing in the script). Vault rule — vault#147.
- [x] A green gate does not leave the findings of the previous round: `gate-findings.txt` reflects the LAST gate run @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:gate-findings-stale-on-green — the PR of this branch
      Observed defect (run S7, 2026-09-21): round 1 wrote five
      findings at 14:03; round 2 passed clean (`run.json` 14:53,
      `gate-candidate: exit=0`), but the file stayed as it was. Whoever reads
      `gate-findings.txt` sees red where the gate is green. The class is the
      same as "unreadable looks like clean" (merge-gate S1):
      an artifact outlives the state it described.
      Closing criterion: after a green gate run the file is either removed
      or contains an explicit mark of a clean run with its time;
      regression — a red run, then a green one, then reading the file gives
      not a single finding of the previous round.
      **Done by the PR of this branch:** the file is removed ON ENTRY to `_step_gate`
      (`unlink(missing_ok=True)`), not in the green branch — there are several
      green exits, and an exception in the middle of the gate must not leave
      a description of someone else's state either; every branch writes the
      file anew in full. `s8-findings.txt` does not suffer from this class: it
      is derived from the `gate-authoritative` journal and is rebuilt. Regression:
      `test_green_gate_removes_findings_of_the_previous_round`.
- [ ] The desired behaviour of tasks-PR review is defined: machine evidence does not silently take the PR into a paid round @owner:github:andrei-shtanakov @epic:eco.tooling @id:tasks-pr-evidence-review-scope
      Observation (run S7, 2026-09-21): tasks-PR #328 carries
      `spec/<ws>-tasks.md` (prose) and
      `workstreams/<ws>/evidence/s8-gate-verdicts.jsonl`, which does not
      match any `PROSE` pattern
      (`*.md *.txt TODO.md docs/* workstreams/*/spec/*`). The PR
      is classified as code, that is, its review is a paid round,
      and on every run of the pipeline at that.
      **The classification itself is not yet a defect**: `.jsonl` is not
      prose, and the rule works as written. The defect is that the
      desired behaviour is not defined, and the cost arises as a side
      effect, not as a decision. The item is closed by a DECISION, not by
      extending `PROSE` by default.
      What has to be decided: (a) whether a tasks-PR, both artifacts of which
      are generated by the bridge from an already approved bundle, should get
      a scope attestation instead of a verdict; (b) if yes — what closes
      the hole, because an exception without a check is a weakening of the gate:
      a deterministic check of the form/schema of `s8-gate-verdicts.jsonl`
      (modelled on `attest-vendor.sh`, where the exception rests on
      its own gate), not a silent pass; (c) if no — the cost
      is acknowledged as deliberate and written into the rule, so that it does
      not look like an accident.
      Closing criterion: the decision is recorded in the review-scope SSOT or
      in the pipeline spec; the behaviour on a tasks-PR is reproduced by a test —
      either an attestation + a green deterministic check of the evidence,
      or a verdict with the reason for being paid named explicitly.
- [x] The approval stamp does not reformat the authored frontmatter @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:approval-stamp-frontmatter-roundtrip — the PR of this branch
      Observed defect (run S7, 2026-09-21, candidate #316 and onward):
      `--approve-node` runs the frontmatter through
      `split_frontmatter`/`join_frontmatter`, and in the diff of the request, besides
      `status`/`version`/`approved_content_hash`, edits appear
      that the author did not make: `traces_to: [discovery-brief]` becomes
      a block list, the quotes fall off the 40-character hashes.
      It breaks nothing, but has two costs: a human reading the candidate PR
      before signing sees noise instead of three meaningful lines; and
      the statement "the authored text of the bundle is preserved" is false
      for the pipeline as a whole, although no single step changed it on purpose.
      Closing criterion: the diff of the candidate PR contains ONLY the lines
      that the stamp changes in meaning; regression — a node with
      `traces_to: [x]` in flow style and a quoted pin passes
      approval, and both lines stay byte-for-byte as they were.
      **Done by the PR of this branch:** `frontmatter.update_frontmatter(text,
      updates)` — replaces the line range of ONLY the changed top-level
      key (up to the next key or a comment in the first
      column), does not touch one whose value matches, appends a missing one;
      the result is re-read by the parser and must give `meta | updates`;
      if it did not (a top-level flow mapping, a duplicate key — major of the review of
      PR #338) — the file is rendered by the canon from the dictionary, as before: the result
      is correct by construction, the authored form is not preserved (the class "0 replacements
      looks like success", retrospective 2026-09-02, closed by re-reading,
      not by trusting the replacement). All three stamps of `approve_node` (candidate,
      stale cascade, finalize) are moved to it; `self_hash` does not depend on
      the bytes — it is computed over the canonical projection. A changed key
      is rendered by the `safe_dump` canon: the authored form of THAT key is not
      preserved, the value has changed. `conform_approved` of the tasks spec
      (the bridge's) is another surface, it was not touched. Regression:
      `test_approval_stamp_leaves_authored_frontmatter_bytes_alone`.
- [ ] Copilot does not come to a PR without an explicit request: the rule "OFF by default" is enforced, not just written down @owner:github:andrei-shtanakov @epic:eco.tooling @id:copilot-autotrigger-off
      Observed defect (run S7, 2026-09-21): on finalize-PR #317
      `copilot-pull-request-reviewer[bot]` came with
      `Approval recommended`, although the repo rule (CLAUDE.md, owner's
      decision 2026-08-31, SSOT `review-economy-defaults`) keeps Copilot
      off by default. There is no trigger in `.github/workflows/` —
      so the source is in the repo or organisation settings, that is, where
      nobody checks the rule.
      The outcome of the run is not affected (the review is `COMMENTED`, non-blocking), but
      a rule whose enforcement is not observed stops being
      a rule.
      Closing criterion: it is named where the request comes from (a repo or
      org setting), and it is removed or declared a deliberate exception in CLAUDE.md;
      check — a new PR in devtools does not get a Copilot review without an explicit
      request.
      The `--brief` entry, not `--need`, — deliberately: `_step_verdict`/
      `_step_merge`/`_step_s8` and the delivery of tasks are shared by both entries,
      so an expensive run with an interview would prove exactly the same. The occasion —
      the unwalked stretch has ALREADY surfaced: at the E2 acceptance bundle-PR
      spec-runner#522 was merged by hand from `stopped_review`, that is, before
      S7 was executed, and the hole in the reconciliation was closed by defect #253.
      Evidence — `docs/evidence/`, with the numbers of the bundle-/tasks-/approval-PRs and
      confirmation that the merge went through `human-merge.sh`.
      Closes the checkbox `@id:spec-loop-need-stage` per §9.2.

- [x] Spec: sequential approval of the bundle's nodes — the human gate moves INSIDE authoring, a lower node is written against an already approved and pinned upper one; three gates (after `10-requirements`, after `15-behaviour-spec`, after the pair `20-design`+`25-acceptance`), `30-decomposition` is closed together with the bundle; `_step_authoring` stops writing six nodes in one go, S5/S6/S7 are repeated at each gate, pauses follow the `waiting_human_merge` idiom @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:sequential-node-approval — code PR #346 (Tasks 1–11 of the plan); live acceptance — as a separate item below
      Owner's decision 2026-09-20 instead of cutting the subject of the run into N
      bundles (that was withdrawn). The problem is not size but coupling: all six
      documents are written before the first approval, and an edit to one pulls
      edits in four neighbouring ones. A frozen upper node makes the cascade
      impossible by construction — a finding in a lower one becomes an explicit
      reopening (`stale`), not a quiet wave.
      Authoring is already sequential BY DATA (`bundle_dag.py` pins
      upstream topologically, behaviour-spec reads `10-requirements.md`
      under the `requirements_findings` guard) — only the human gate is
      not sequential. The number of human acts does not grow: there are already six
      per bundle after `@id:finalize-pr-agent-merge-default`.
      It adds no paid review — `workstreams/*/spec/*` is prose by the
      review-scope router. We write no code without a spec.
      **Owner's decisions 2026-09-22:** three gates (after requirements,
      after behaviour-spec, after the pair design+acceptance); reopening
      an upper node keeps the lower artifacts, makes their approvals `stale` and
      blocks advancement, nothing is deleted or rewritten;
      re-approval of the lower ones — after a check against the new version of the upper one;
      edge-check — a mandatory check of the gate, the result is evidence,
      an error/impossibility blocks, success does not replace the human. Design:
      `docs/superpowers/specs/2026-09-22-sequential-node-approval-design.md`
      + the plan `docs/superpowers/plans/2026-09-22-sequential-node-approval.md`
      — spec and pair converged 2026-09-22 (local Codex cycle), **PR #343**
      (merged after the owner's proofreading); code — **PR #346** after the policy plan
      (#344). Code traps: the composition rule switches on `state.authoring`, not
      `source_sha`; `_upstream_ready` looks only at the levels below (stale above is
      a trace of the cascade, the `reapprove` mode of a wave is decided by base on entry);
      `publish_wave` checks the head of an existing PR BEFORE push (otherwise non-ff
      instead of code 4); `reset_ops_for(state)` instead of a static table; in
      waves there is no bundle-PR — `_stop_with_comment` without a PR writes
      `stop-reason.txt` into the run directory. The S5 compromise (the profile projection
      as a copy) — a request to the neighbour, steward#187 (`gate-check --upto`).

- [x] Live acceptance of the wave mode (spec sequential-node-approval §6.3): `make spec-loop … ARGS='--brief … --waves'` on a tiny subject; evidence `docs/evidence/<date>-waves-live-run.md` — 6 human acts, edge-check evidence and its review on every candidate, zero paid model reviews on candidate/finalize, zero edits of nodes after approval without `--reopen`; after two live runs — the `waves` default and removal of the previous path (S13) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:waves-live-acceptance
      S13 CLOSED 2026-09-24: the default is switched (#375), the previous path is removed from execution in three deliveries — #385 moving the coverage to waves (96 tests converted, 1 kept for history, 32 marked for demolition), #387 refusal guards (resume, --legacy, verification descendant) and removal of 14 unreachable tests, and this delivery — five steps of the tuple, `_step_merge`, `_LEGACY_STEPS`, 16 forks of `_waves`, the entry through recovery by bundle-PR is closed with a refusal. Reading of history is untouched: 16 real ledgers were read from a copy (the originals verified by hashes), fixtures of each class were taken from real records and pinned for CI (`tests/governance_fixtures/historical_ledgers/`). Remainder — restoring verification devtools#384, outside the scope of S13.
      The wait was delivered 2026-09-22: `todo://devtools/sequential-node-approval`
      is closed by code #346 (master `ed9e7b0`) — the tag is removed, the item is actionable
      (PF-BLOCKER-STALE). Remainder — the human acts of the run, not a neighbour's blocker.
      Requires human merges of the candidates (five per bundle) — an act of the owner.
      **Run 1 of 2 done 2026-09-22**, subject — devtools#173 (a real
      open defect, not a filler); run-id
      `stray-md-disables-i8-for-legacy-v1-20260922-51772c`, status `completed`,
      evidence — `docs/evidence/2026-09-22-waves-live-run.md`. All four
      criteria of §6.3 are met: 6 human acts (candidates #348/#350/#352/
      #354/#356, all `merged_by=andrei-shtanakov`; envelopes #349/#351/#353/
      #355/#357, all `ai-prosto`), edge-check evidence and an approving review on
      each of the five candidates, **zero** paid model reviews on
      candidate/finalize (prose-only scope attestation everywhere), zero edits of nodes
      after approval. All five edges — `PASS`; 24 edge-check rounds, 26 findings,
      zero false ones.
      **Run 2 of 2 done 2026-09-23**, subject — devtools#171; run-id
      `i5-traceless-noop-after-abandon-20260923-3e0ea3`, status `completed`,
      evidence — `docs/evidence/2026-09-23-waves-live-run-2.md`. The four
      criteria of §6.3 are met here too (6 acts: candidates #363/#365/#367/
      #369/#371 — all `merged_by=andrei-shtanakov`; envelopes #364/#366/#368/
      #370/#372 — all `ai-prosto`; five edges `PASS`; zero paid reviews on
      candidate/finalize; zero edits of nodes after approval).
      **The difference between the two runs is the very point of the second.** Both met
      §6.3, but run 1 did it ONLY with a workaround: the `405` refusal on the merge of
      finalize came 5 times out of 5, and on every wave the operator started
      an external script that waited for green and repeated `resume`. Run 2 went on
      a tree with fix #362 and completed every wave BY ITSELF: `405` — 0 out of 5,
      manual `resume` because of non-green checks — 0, the script was not started,
      five envelopes were merged by the agent in a row. For the flip of the default
      it is the second that suffices: what is certified is a loop without a nanny, not a loop
      that reaches the end with the operator's participation.
      Edge-check rounds: 24 (run 1) versus 18 (run 2).
      **The S13 condition is met. The remainder of the item is the owner's DECISION** on
      switching the default to `waves`; S13 separates the removal of the previous path
      from the flip ("old path removed in a separate item") and it is not
      mixed in here.
      Observations about the mechanics raised by the run (details in the evidence):
      devtools#277 reproduced 5/5 — the wrapper code does not wait for green checks before
      the merge of finalize; the pause text after such a refusal names the already merged
      candidate instead of the finalize-PR; `edge-findings.txt` outlives the state
      it described (the class is closed for `gate-findings.txt`, for edge — not);
      delivery of the tasks spec goes only from `spec-loop`, a run brought to
      `completed` by the runner is left without a tasks-PR.
      Account precondition (S7): the author of candidate/finalize ≠ `ai-prosto`,
      otherwise the forge will not accept an approving edge-check review on its own PR.

- [x] The §I12 wrapper code waits for the required checks before the finalize merge; `human-merge.sh` without `--admin` under branch protection @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:i12-finalize-merge-vs-branch-protection
      Accepted 2026-09-23 from inbox devtools#277 (`from: spec-runner#480`) under
      the same slug. Triage against the live wave run
      `stray-md-disables-i8-for-legacy-v1-20260922-51772c` — the original request
      is confirmed **partially**, and the difference is material:
      **Half 1 is refuted in its current form.** The request claimed that
      the agent merge of finalize is unreachable by construction (6 refusals out
      of 6 at spec-runner): the PR author is the only account whose approve
      carries weight, and one cannot approve one's own PR. In the wave loop the
      vicious circle is gone: `--approve-node` publishes a prose-only scope
      attestation from `ai-prosto`, the approving review appears without a model
      call, and **all five** finalize PRs (#349/#351/#353/#355/#357) were merged
      by the agent (`merged_by=ai-prosto`). The attestation step was delivered
      AFTER #277 was filed.
      **Half 1 is narrowed to the real remainder.** The wrapper code calls the merge
      right after creating the finalize PR, when `test` is still `in progress`,
      and gets `405 Required status check "test" is in progress`. The refusal is
      correct and fail-closed (code 4, nothing is credited in advance), but it
      happens **exactly once per wave** — 5 out of 5 in the run, all with one
      cause. Each costs an extra `resume`. Closing criterion: the wrapper code waits
      for the required checks (or retries with backoff) before attempting the
      merge, and a live run passes without refusals of this class; regression —
      finalize on a non-green head yields neither a merge nor a 405 in the
      operator's journal.
      **CLOSED 2026-09-23 in full.** Half 1 — by code (#362,
      `_await_required_checks`); live check: acceptance run 2 gave
      `405` — 0 out of 5 against 5 out of 5 in run 1, manual `resume` — 0,
      no external script was run, five envelopes merged by the agent in a row
      (evidence `docs/evidence/2026-09-23-waves-live-run-2.md`).
      Half 2 — **by the owner's decision, not by code** (#376): `--admin`
      was not added. An argument that did not exist when the request was filed:
      under the wave mode there is no hole — the candidate carries an approving
      edge-check review, and over two live acceptances the flag was not needed
      even once; waves became the default (#375), so the hole remained in the
      outgoing path, and granting the wrapper code the right to bypass the protection
      for its sake is a bad trade. Instead of the flag, the boundary is named in
      the three places where the promise was made: the header and usage of the
      script, the Makefile help, the row of the CLAUDE.md table (the script had
      none at all). Issue devtools#277 is closed with this reason.
      Below is the state at the time of triage, kept as the history of the
      decision.

      **Half 2 stands and was not checked in the run.** `human-merge.sh`
      still knows only `--merge|--squash`, there is no `--admin` flag
      (reconciled against the file on `master`). In this run it was not called:
      the candidate was merged by the owner through the UI, and the branch
      protection was satisfied because **the wave candidate carries an approving
      edge-check review** from `ai-prosto`. So the hole remains where the
      candidate has no approving review — the legacy §I12 loop of spec-runner,
      as was stated. The decision ("give `--admin` with a fail-closed
      reconciliation of the login" or "stop calling `make human-merge` a way to
      perform the act where it does not work") is the owner's, and it also
      closes the divergence between canon and practice.
      Effect on the second live run (`@id:waves-live-acceptance`): half 1 is
      deterministic and will repeat 5 times; without the fix the second run
      would measure a loop that needs an operator nanny on every wave — while
      what is meant to be certified by the default flip is a loop without one.
      **Half 1 is closed by this branch's PR** (owner's decision 2026-09-23 —
      fix BEFORE run 2): `_await_required_checks` in `approve_node` before
      `ops.merge` polls `pr_facts` (40 × 30 s), merges only on green ones,
      names the red check by name and refuses at the ceiling; every poll
      reconciles `headRefOid` with the envelope's pin — the wait introduces a
      window of minutes, and without the pin a foreign push would fit into it.
      The greenness predicate is the shared `governance/pr_checks.py` with
      `accept_pr`, not a second evaluator. Branch protection is untouched: a
      wait BEFORE the merge, not a bypass. **The remainder of the item is
      half 2**: `--admin` in `human-merge.sh` is not included in this change by
      the owner's decision.

- [x] The diagnostics of the wave loop lie in two places: the pause after a refused finalize merge names the already merged candidate, `edge-findings.txt` outlives the state it described @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:waves-diagnostics-name-wrong-state
      Both were observed live in the run
      `stray-md-disables-i8-for-legacy-v1-20260922-51772c`, both are about
      diagnostics, not about behaviour, and are therefore fixed before behaviour.
      1. After a refused finalize merge the button prints
      `wave=N/5: waiting for a human merge of candidate PR #<candidate>`, although
      the candidate has already been merged by a human, and it is the finalize PR
      that is waiting for its checks. The text sends the human to do what is done.
      2. `edge-findings.txt` showed the findings of the previous round after a
      gate stop and after a refused launch — it reads as fresh. The class is the
      same as the one already closed for `gate-findings.txt`
      (`@id:gate-findings-stale-on-green`): the artifact outlives the state it
      described.
      **Closed by this branch's PR.** The diagnosis turned out more precise: the
      edge step REMOVES its file on entry — that was enough as long as the next
      round reaches it. It does not when the pass stops earlier (at the gate):
      the previous round's file lies next to someone else's stop and reads as
      its description. Therefore the findings files are removed in the same
      place where `resume` resets the ops (`_drop_findings_of`): a reset step
      and its findings leave together, whatever the next stop is. The PR number
      in the pause: the condition looked at the TRUTHINESS of `review_exit`, and
      a zero code — the attestation passed, the merge refused — read as "there
      is no finalize yet"; now an opened finalize PR by itself means that the
      candidate is merged, and the pause names finalize.

- [x] Spec: the bundle documents as the oracle of product verification — `15-behaviour-spec` and `25-acceptance` become a set of addressable criteria referenced by the execution and by the run's evidence; a continuation of the existing tracing `brief G-NN/FR-NN → requirements` downwards — the pair spec rev 9 + slice 1 plan is merged by devtools#477 (2026-09-29); spec `docs/superpowers/specs/2026-09-28-bundle-criteria-oracle-design.md` (rev 10 — the code registry = schema 2 charters), the promise — `traced` @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:bundle-docs-as-oracle
      The wait was delivered 2026-09-22: `todo://devtools/sequential-node-approval`
      is closed by code #346 — the tag is removed, the item is actionable
      (PF-BLOCKER-STALE).
      The order is mandatory: the oracle must be fixed BEFORE the thing under
      check appears, otherwise it adjusts itself. A node approved and pinned by
      its content hash is exactly such a fixation — it is given by
      `@id:sequential-node-approval`. The precedent of an honest oracle is
      disputatio D6: the semantic equivalence verdict was honest because
      the D1 invariants were fixed before the diff was received.
      Affects spec-runner — the cross-repo part will go as a request under
      ADR-ECO-006, not as an item of this plan.
- [x] Bundle oracle, slice 1 — code: schema 2 charter (`--code/--plan-item`), `charter_guard`, the graph and orphans, tokens, `**Scenarios:**` in the bridge, `criteria_check`, `make criteria-close`, `closure_gate`; acceptance — a live run on spec-runner ≥ X (spec §8.4 points 1–4 + a red `[x]` gate on `blocked`), not the merge of the code. Acceptance of variant B is confirmed on polygon#1/#2, pin `eefab39`: §8.4, points 1–3 and the red gate; point 4 — `blocked` with the reason «сирота» (orphan), the expectation of the specification is consistent with the result of the run. Task execution was not checked; the `completed` journal was created manually within the boundary of variant B agreed in advance @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:bundle-oracle-slice1
- [x] Bundle oracle, slice 1 — devtools CI steps (`charter_guard` with full history, `closure_gate`, integrity and drift of `criteria-closure/v1`): a separate PR after the code, merged by a human (`.github/`) — merged #484 (2026-09-29), the first run of the oracle-gates job on master is green @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:bundle-oracle-slice1-ci
- [x] criteria-closure/v1: token ownership parity with spec-runner — a precondition of their slice B2, without waiting for release X. 1) vendor `tests/fixtures/criteria-closure/v1/ownership/` of spec-runner @ `57447fdd1278480e08bb5dc4a7551177c258ca83` (spec-runner#617) into `contracts/criteria-closure/v1/fixtures/ownership/` under `PIN` + `manifest.json`, `-text` in `.gitattributes`; 2) fix in `governance/criteria_tokens.py` discrepancies 1–7 from devtools#491 (form feed, redefinition, compound statements, the chain of enclosing classes, BOM; "testness" is not decided by the parser — `owned` for all indexable `def` with the key `(qualname, line)`); 3) all 21 `owned` match `expected.json` (a test over the vendored copy); 4) confirm or dispute in devtools#491 two refinements of spec-runner: the grammar `CODE:(BEH|AC)-<digits>[a-z]?` (case 20) and `if`/`try` lines inside a class — the class scope per §1.4 (case 21); refine §1.4 of the spec. Closure — an answer in devtools#491 "parity confirmed" with a SHA; spec-runner `@id:criteria-closure-b2` waits for it — point 2 is merged #498, points 1, 3 — this PR (21/21 `owned` matched, before #498 there were 10 red), point 4 — cases 20 and 21 pass as is, confirmation in #491 with the merge SHA @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:criteria-closure-v1-parity
- [ ] criteria-closure/v1: hardening of `criteria_contract` for nested vendored copies — 1) a PIN with an empty/unrecognised SOURCE revision — refusal (now `split("@")` gives `sha=""`, and `git show :<path>` reads the upstream's index, not the pin); 2) a file of the copy not named in `manifest.json` — an integrity finding (now a line removed from the manifest takes the file out from under both guarantees), with recursion into subdirectories and over git-tracked files, not over the FS (`.DS_Store`); 3) an unavailable PIN revision — one message, not one per file; 4) a test of definitions in `except`/`finally`/`match case` (a blind zone of the shared fixtures: mutations of the traversal of these branches survived on 21 cases). Ready code and tests 1–4 — branch `feat/criteria-closure-v1-parity` (closed #497, carry over on top of #500, do not merge as is); minor findings of its recheck — point 2. @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:criteria-closure-v1-contract-hardening
- [x] criteria-closure/v1: reconciliation of the response against the v1 schemas — the `request` echo, `product_roots {declared, files}` with an independent recomputation, the per-run form and the recomputation of statuses per §3.7, completeness by `node_id` from `test_items`, `content_sha256` per §6.1 (+ `lock`, the pytest config `config.inipath`), the retry key only by the response (C.4), the boundary of non-`.py` data in spec §3.1 (C.3), a closed `error.kind` and exit 2 as a repeatable refusal. Ownership — the parser of item `criteria-closure-v1-parity`; its input from `test_files` is only `.py` (the pytest config lies there too). The negative cases of the reconciliation are ours: pytest collected a definition from another `if/else` branch → a `line` mismatch; the `node_id` of a parametrised test is lost → a completeness refusal. Start — release X of spec-runner; design rev 3 `ffa60f5` §4, §6.1–6.2; the answer devtools#491 + the rev 4 additions (spec-runner plans #620; our conditions — spec-runner#623): read the product environment ourselves from the config at `product_sha` with the same reader as `product_roots.declared`, reconcile it with the response and take our own reading, not the response, into the recomputation of `content_sha256`; our own table `kind → (retryable, exit)` for all kinds (21), an exit code contradicting the kind — refusal; `teardown: skipped` in the recomputation of §3.7; `collection_excluded` (rev 4 `1d69fc3`, confirmed in spec-runner#623) — do not give `traced` to a BEH whose token owner is in an excluded (`skipped`/`ignored`) file or path, or whose test is removed from selection (`deselected`), and also if the owner is in a file that is neither in `test_items` nor in `collection_excluded` (the boundary "outside `testpaths`" is closed on our side); always send `owner_repo` = `owner/name`; norms §3.1, §4.3, G1, §5.1 (`bundle_pin` = 40-hex SHA) — the consumer against the v1 schemas @ 3a1b9aa (B2a); the oracle is `pending` until the release with `verify --criteria` @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:criteria-closure-v1-signoff
- [x] criteria-closure/v1: set `MIN_SPEC_RUNNER_VERSION` and re-vendor the producer's `min-spec-runner.env` with release B2b — spec-runner v4.5.0 (`1de715c`, 01.10): `MIN_SPEC_RUNNER_VERSION=4.5.0` is vendored with the producer's bytes, the `PIN` of both copies → v4.5.0 (schemas/references unchanged), the oracle is available with spec-runner ≥ 4.5.0; the recomputation parity with the v4.5.0 code is reconciled (function bodies, `_under`/tracked_py, the triple of phases) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:criteria-closure-v1-min-version
- [x] criteria-close: the G6 key does not cover uncollectable `.py` outside the product (test helpers outside `test_files`) — owner's decision 2026-10-01: an explicit refusal with an explanation of the boundary, we do not extend the G6 key (a deliberate limitation of v1, spec §3.1). Files outside the key changed, and the response returned the measured key — the previous closure, the new result is not published, code 6 with the diagnostics "Files outside the measurement key changed: …; the key stayed the same. The new result is not published" (without asserting causality and without bypasses; the ban on `--new-attempt` on the same key is kept); tests — a fixed helper on the same machine and on a machine without local state @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:criteria-close-key-outside-helpers
- [ ] criteria-closure: completeness of the measurement inputs — what else, besides `content_sha256` §6.1, decides the outcome (test helpers outside `test_files`, non-`.py` test data) and whether it enters the G6 key; to be decided in agreement with spec-runner (the producer's contract), not by a unilateral extension of the key in devtools @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:criteria-measurement-input-completeness
- [x] criteria_close: the G6 key of an error response (`_tree_key`) — over all tracked files at `product_sha`, bytes from the git object, not only `*.py` from the working tree: after editing a single YAML/`pyproject.toml`/`uv.lock` (`product-roots-*`, `lock-not-current`, `environment-selection-invalid`) a repeated measurement now runs into "the key is measured" — devtools#515; regression — editing a single non-`.py` file changes the key — done #523 (`f1cb6bd`): `*.py` + measurement configs (`uv.lock`, `pyproject.toml`, pytest configs, the criteria config) over the `product_sha` tree; "all files" rejected for the sake of G6 (a README does not buy a re-measurement) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:criteria-close-error-key-all-files
- [x] Bundle oracle, slice 2a — handling of the human signature and issuing the stamp (spec §7.2a; the act of signing is the human's): a proposal with a snapshot of the policy, a PR with `human`/`waived` under `human-merge-required`, the §3.5 predicate over the forge's facts, a stamp PR `status: accepted`, the `[x]` gate by `status`; plan `docs/superpowers/plans/2026-10-02-bundle-oracle-slice2a.md`. The precondition is met: a live positive run `traced` 2/2 — polygon#3/#4/#5 (2026-10-02). Live acceptance of 2a passed 2026-10-03 on DarkFactory-polygon/polygon (code #545/#546, bundle pin 26cb908 = polygon#6): test-only `oracle-stamp` — proposal #7 → stamp #9 → `accepted`; the human `oracle-human` — proposal #8 under `human-merge-required`, merged by the owner from the policy snapshot → stamp #10 → `accepted`; the `[x]` gate with the provenance check on the live forge is green (polygon#11, 61c134b), control — editing the stamp after the signature → red; a repeat of `criteria-close` → G6, without publication. The automatic agent merge on polygon was not checked (no review-kit): the merges of proposals and stamps — by the owner; point 5 of §8.4 (a merge not from the snapshot) — by tests; point 6 — in 2b. Follow-up: on a transient `gh` failure the gate is correctly red but does not print the cause (`_gh` swallows stderr) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:bundle-oracle-slice2
- [ ] Bundle oracle, slice 2b — the remainder of the §3.1–3.5 automaton (spec §7.2b): narrowing of the policy with an open PR → a new revision and `wait: policy` as a state, the workstream exclusivity ref, `--repropose`/`--new-attempt`/void-PR, the table of `merge-pr.sh` codes (`BEHIND`), finishing off the acceptance from another machine. Return condition — the first observed case of any of them in a live acceptance @owner:github:andrei-shtanakov @epic:eco.dark-factory @trigger:"первый наблюдённый в живой приёмке случай любого пункта 2b" @id:bundle-oracle-slice2b
- [ ] The oracle's `[x]` gate — a structural security boundary (spec §7.2b): trusted checking code and environment outside the repo the agent merges into (a separate repo / a required workflow with a pin by SHA, the target repo — data only); the forge requires human approval without a bypass for the agent's account (now: the approval is closed by `ai-prosto`, the admin bypass is `always` for three apps as well, the agent's environment has access to the owner's profile; the owner's act of 2026-10-02 made `oracle-gates` a required check of the ruleset — this does not close the listed paths). The ways of deliberately substituting the CI environment found by the 2a review are the input of this task @owner:github:andrei-shtanakov @epic:eco.dark-factory @trigger:"требование защищаться от намеренного обхода гейта (не первый инцидент)" @id:bundle-oracle-trusted-gate
- [x] Runner and delivery on real git: `git add` of ignored paths (D1 — the stage profile in the `task_bridge` delivery, will fire on the nearest delivery into spec-runner; D2 — the source layer in `approve_node`) — fix the class, plus an end-to-end test of waves on real git (devtools#479) — D1/D2 closed #487 (the class in RealOps.commit_paths); the end-to-end test of waves merged #495 (2026-09-29) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:realgit-add-ignored-paths

- [x] Semantic review of bundle nodes (`edge-check`): the check "a node against its declared grounds under the declared rules" before the human gate, with a closed input (the content is in the request, zero tools), a result with computed hashes of all inputs read and the identity of the rules, a bundle coordinator (a key by content, invalidation as a consequence of the key, readiness of the chain separately from currency) and a publishing adapter (reconciliation of the inputs with the blobs of the chosen SHA, one review with its own marker, codes from the runner's vocabulary) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:bundle-edge-check — slice 1 PR #291, slices 2–3 (the coordinator + the publishing adapter) PR #346
      Design — `docs/superpowers/specs/2026-09-21-edge-check-design.md`
      (agreed section by section with the owner 2026-09-21, awaits proofreading).
      The reason is not economy but a hole: after the review scope router
      `workstreams/*/spec/*` is prose
      (`contracts/review-scope/v1/prose-paths.env:18`), a prose-only PR
      gets a scope attestation without a look from the model
      (`review-pr.sh:959`), and S6 (`governance/runner.py:2235`) sees code 0 on
      a bundle PR. The mechanical steward gate checks the structure of the links
      (`GC-TRACE`, `GC-STALE`, `GC-BEH-COVERAGE`, `GC-CHECK-PLANNED`), nobody
      checks semantic conformance. Eight rounds on bundle #522 are a historical
      example of coupling that happened BEFORE the router, not a baseline for
      comparison.
      Joins with `@id:sequential-node-approval`: the check is performed
      before each of the three gates and gives the human a checklist and
      findings; `PASS` does not mean `approved` and does not replace the human
      decision.
      The check of the implementation ("tests and code ← the task with its
      criteria") is a dependent phase: it waits for addressable criteria
      (`@id:bundle-docs-as-oracle`), the checks of documents do not wait for it.
      Integration with disputatio as a checking step of its cycle is out of the
      scope of v1: at the neighbour repo the adapters are wrappers of agent CLIs
      with role rights, while `verifier` gives a static guarantee of the absence
      of agent CLIs, and edge-check falls into neither lane; a request under
      ADR-ECO-006 after the acceptance of v1.
      Slice 1 is delivered by this branch's PR: one check, invoked by the
      operator (`make edge-check`), the rules catalog `contracts/edge-check/v1/`,
      isolation confirmed by an opt-in smoke (`DEVTOOLS_EDGE_SMOKE=1`). Slices 2
      and 3 — PR #346 as part of the wave mode: `governance/edge_check/
      coordinator.py` (the set of edges from the profile's `upstream`, key D9,
      the attempts ledger D10, the grounds from base; six new rules catalogs, the
      charter is split into two edges because of the loader's ban on "several
      grounds + applicability") and `governance/edge_check/publish.py` (surface
      D16, an evidence commit on top of the head of the request, an approving
      review with the marker `ai-prosto-edge-check` under the review profile; a
      human's CHANGES_REQUESTED is not cleared; codes 0/1/3/4). Batch mode and
      integration with disputatio are out of scope (§6.4 partially: the per-node
      mode is delivered).

- [x] E1 Pipeline input from a discovery brief: `spec-loop --brief <path>` — the brief must pass the vendored gate_check (pass, otherwise fail-closed), the brief's hash goes into the charter's `upstream_hashes`, the brief sits as the zeroth node in `workstreams/<ws-id>/spec/` and travels with the bundle PR; the charter/requirements prompts get the brief as a source (G-NN/FR-NN are carried over with tracing), a guard "every Must-FR of the brief occurs in requirements"; acceptance — a live run engineer frame → brief → spec-loop → approved tasks spec → execution by spec-runner @owner:github:andrei-shtanakov @id:spec-loop-brief-input
      The author ≠ execute boundary of discovery is preserved: the PR is opened by
      the pipeline, not by discovery. gate_check is vendored AS CODE, as a pinned
      copy on the model of discovery (`discovery/src/discovery/contract/`:
      copy-integrity against the upstream tree at the pin + a scheduled drift-check,
      an unreachable upstream ⇒ unknown), because discovery-toolkit is marked
      `package = false` and cannot be attached by a uv pin in `[tool.uv.sources]` —
      steward's pin mechanism does not apply here. The design goes as a separate
      spec into `docs/superpowers/specs/` before the code; an SDD run like the one
      for the acceptance node.
      Delivered: code — devtools#219 (merge `e2aea14`), the defect of the
      source-layer commit — devtools#220; live acceptance 2026-09-14 on
      spec-runner#485 —
      `docs/evidence/2026-09-14-discovery-brief-spec-loop-run.md`: engineer brief
      (approved customer upstream) → bundle #490 → §I12 #493–#504 → tasks #505 →
      approve #506 → `run --all --strict` 4/4 success (integration PRs #508, #509,
      #512, #513), spec-runner master `7d3def0`. Along the way: spec-runner#507,
      #510→#511, devtools#221 (finalize PR), devtools#223 (pin of the accept-pr
      base).
- [x] The §I12 finalize PR is merged by the agent by default; a human merge is a setting, not a branch form: the finalize PR only records a fact that has already happened (the signature is formed by the merge of the candidate PR by an account from the allowlist) and creates no signatures, so point 2 of the categorical refusals of `merge-pr.sh` and the `human-merge-required` label on finalize are removed; a mandatory human merge of finalize remains opt-in through configuration (repo level `Мерж: человек` / `merge_policy` of the ecosystem config; the run declaration `merge_authority: human` does NOT extend to the envelope — ADR-ECO-011 D5: it is about merges of the run's result, while `make spec-loop` declares `human` rigidly, and otherwise the 12 merges per bundle would come back); the candidate PR is still always a human — it is the act itself. A human merge (candidate always, finalize by setting) is not only a button in the browser: a trigger by command is needed (a `make` target/CLI, a button in the console — the form does not matter) that performs the merge from the account of a human from the allowlist, so that the §I12 signature stays correct; acceptance — an approval cycle of six nodes with 6 human acts instead of 12 and a negative control: with the setting on, the agent refuses on finalize, as today @owner:github:andrei-shtanakov @id:finalize-pr-agent-merge-default
      Owner's decision 2026-09-14 (live acceptance of E1 on spec-runner#490:
      6 nodes × 2 PRs = 12 manual merges per bundle — the bottleneck of DarkFactory,
      ADR-ECO-011). The edit of the §I12 contract (the item "the second merge
      records the signature, and a human must record it too") and of ADR-ECO-011 —
      by a PR into the vault before the code; here — `merge-pr.sh` (remove
      refusal 2, keep 1, 3, 4), `governance/approve_node.py` (the finalize label by
      setting), `governance/ops.py`/`spec_loop.py` (the agent merge of finalize
      through the same `merge-pr.sh` and continuation of the run without a human
      pause), the trigger of the human merge — a separate target with the human's
      profile (not `~/.config/review`, that one is ai-prosto).
      DONE: contract — vault#133 (ADR-ECO-011 D5/D6), §I12 and code — the PR of
      this branch: `finalize_merge_policy` (authority ecosystem/repo + safety
      steward, without review and without the run level), the label on finalize
      only for human, the agent merge of finalize through `ops.merge` in the same
      `--approve-node` call with a pin on its own envelope and a pre-merge check of
      the diff shape (exactly the node files, exactly three fields; refusal → to a
      human, the request is alive, transient 2/3 is retried, a repeated call merges
      again), `merge-pr.sh` without the refusal by the finalize form,
      `human-merge.sh` — authority-root, `human-merge.sh` / `make human-merge` — the
      human's act from their account with an allowlist check and a pin of the head.
- [ ] Slice B: move the review scope rule into review-kit — `prose-paths.env` is vendored into `scripts/review/`, the filter lives in `local.sh` and covers three channels @owner:github:andrei-shtanakov @id:review-scope-kit-wave @epic:eco.codex-review-rollout
      The channels are `local.sh`, the pre-push hook, `review-pr.sh`. There it also
      becomes possible to filter the code subset inside a mixed diff (the kit builds
      the diff without a pathspec, `local.sh:528`). The price is a re-vendor wave
      across the fleet.
- [x] The relation between harness inputs and authority-root is checked by sets, the single exception is named @owner:github:andrei-shtanakov @id:harness-inputs-missing-from-authority-root @epic:eco.tooling — devtools#273, the PR of this branch
      The gap was found while closing #271 and lived exactly because both lists
      are pinned by literals in DIFFERENT tests: a divergence between them did not
      turn the run red, and within one day the boundary was caught twice by review,
      not by a test. Now the invariant is equality of the set difference
      (`test_every_harness_input_is_authority_root_but_the_kit`).
      `review-pr.sh` is added to authority-root: it is executed from the tree, and,
      unlike the kit, it has no deterministic gate of its own.
      There is no price — 7 of 7 such PRs the human merged by hand anyway under a
      manual label; what changed is that this no longer rests on the agent's
      memory.
      **The exception — owner's decision 2026-09-20:** `scripts/review/`
      remains a harness input but is NOT authority-root. The vendored copy of the
      kit has its own deterministic gate (`attest-vendor.sh` checks the bytes
      against the upstream and refuses on any path outside the inventory), and a
      human merge of the re-vendor wave (≈23 PRs across the fleet) would devalue a
      tool built for the sake of their cheapness. The hole, at the same time, is
      not theoretical: #264 and #266 — a re-vendor of the kit — were merged by the
      agent, and they were covered precisely by attestation.
      Both sides of the decision are checked by the behaviour of the real
      `merge-pr.sh`, not by membership in a list; mutations: removing
      `review-pr.sh` from the SSOT and planting a new harness input without
      authority — it is the second one that proves that the cross-check catches the next
      case.
      Along the way `test_shell_reads_authority_ssot_and_hardcodes_nothing` was
      refined: it does not count comments. `merge-pr.sh` legitimately mentions
      `review-pr.sh` three times in prose; putting the path into `own` would mean
      taking it out of the check entirely, while the subject of the check is a
      second DEFINITION of the list, not a mention.
- [x] The review scope rule is protected at BOTH stages: harness path (acceptance) plus authority-root (merge) @owner:github:andrei-shtanakov @id:review-scope-contract-is-harness-path @epic:eco.tooling — devtools#271, the PR of this branch
      The wrapper code reads the rule from the tree for early classification and, since
      devtools#270, hands the same rule to the kit through `REVIEW_SCOPE_RULES`. A
      PR that extended `PROSE` to its own paths would make its own diff prose: the
      early branch publishes a scope attestation and does not call the model — an
      edit that switched review off would itself not go through review. The same
      class as `contracts/approval-branches/` — read, but not executed.
      The rule is in fact stated by `merge-pr.sh` («добавляя чтение чего-либо из
      `$script_dir`, проверьте, что путь накрыт `_HARNESS_PREFIXES`» — "when adding
      a read of anything from the script directory, check that the path is covered
      by the harness prefixes"); in devtools#270 the read was added, and the check
      was not.
      Negative control by planting, not by a run: a removed prefix fails EXACTLY
      the new case (the three former ones are green), and the failure shows the
      actual mode — without the guard `accept_pr` merges such a PR.
      `governance/accept_pr.py` is not in the list and this is not a gap: the
      governance python modules are imported BEFORE the head is materialised, that
      is, they come from the operator's tree, not from the PR.
      **A harness path alone turned out not to be enough** (a review finding on the
      PR of this branch, major/medium — a fair one). The canon is written in the
      authority-root SSOT itself: «`_HARNESS_PREFIXES` этого не закрывает: он велит
      ИСПОЛНЯТЬ доверенную версию при приёмке, а не отдавать человеку PR, который
      её меняет» ("the harness prefixes do not close this: they tell to EXECUTE the
      trusted version at acceptance, not to hand a human the PR that changes it")
      (review #183, round 9). `_HARNESS_PREFIXES` lives only in `accept_pr`, while
      `merge-pr.sh` (guard 4) and the runner's S7 decide by
      `contracts/authority-root/v1/paths.env`. Without the second half, a PR
      rewriting `PROSE` would go through by an agent merge — and would take the
      review gate off ALL subsequent PRs. Therefore the prefix is added to the
      authority-root SSOT as well; behavioural negative control: with the prefix
      removed `merge-pr.sh` returns 0 and merges such a PR.
      The price: from now on any edit of the review scope rule goes to a human —
      and this PR too, because it touches authority-root (ADR-ECO-004 I2).
      The residual gap is taken out separately (devtools#273): `review-pr.sh` and
      `scripts/review/` are harness paths but NOT authority-root, that is, the same
      hole at the merge stage remains for them. In the same place — the
      cross-check of the two lists by sets instead of literals: it is exactly its
      absence that let this gap through.
- [x] charter is addressable in `delivers.sources`; the gate's node index is built from the declared composition of the bundle @owner:github:andrei-shtanakov @id:charter-addressable-sources @epic:eco.dark-factory — the PR of this branch
      A finding of the S7 real run `review-pr-unreachable-base-coverage-20260921`
      (2026-09-21): the gate enumerated nodes by its own tuple, charter did not get
      into it, and five references `charter#CON-01`/`#M-01`/`#OUT-02` were rejected
      as "no such node in the bundle". The classes CON/M/OUT/RK live ONLY in
      charter — in the bundle there is no other address for provenance from a
      constraint or a metric.
      Fixed as a class, not as an instance: the composition of the index is derived
      from `bundle_dag.node_filenames(dag_for(...))`, no second list of nodes
      remains. At the same time the multiplicity of a definition reaches the
      reference check (`node_id_counts` instead of `node_ids`): an id defined twice
      is rejected as ambiguous, not resolved silently. The contract refinement —
      §3b.2 of the decomposition-node spec; the charter grammar
      (`#### <ID>: <title>`) — in the authoring DSL.
- [ ] Cover with a test `die 2` on a really unreachable base @owner:github:andrei-shtanakov @id:review-scope-unreachable-base-coverage @epic:eco.codex-review-rollout
      The fetch hoist widened the class of affected runs — earlier only repos with
      the fp-kit got the refusal, now also repos with the old kit, which formerly
      left the fetch of the base to the kit itself.
- [x] Agent instructions do not escape review as prose: `CODE_OVERRIDE` in the review scope SSOT covers `.claude/*`, `.agents/*` and `CLAUDE.md`/`AGENTS.md` at any depth @owner:github:andrei-shtanakov @id:review-scope-code-override-agent-instructions @epic:eco.tooling — SSOT: PR #270; kit copy: re-vendor PR #283
      Accepted by devtools#265 (`from: atp-platform#review-kit-catchup-scope`).
      Found by the review loop on atp-platform#329 (major, confidence medium);
      the class is frontal for the fleet, so we fix it in the SSOT, not by a repo
      config.
      A coverage regression of slice B: before it the diff went to the reviewer
      whole, after it — a branch with only `SKILL.md` or the root `CLAUDE.md` gives
      scope=prose and no verdict is issued at all. `CLAUDE.md`, at the same time,
      is not covered by authority-root either, although it is exactly where
      `merge_policy`, «Мерж: человек» and the budget of paid runs live.
      **Done by the PR of this branch:** `contracts/review-scope/v1/prose-paths.env` —
      eight globs in `CODE_OVERRIDE` plus the argument in the header; the tests
      `test_agent_instruction_files_are_code` (8 paths) and the base half of
      `test_agent_instruction_lookalikes_stay_prose` (`docs/claude-notes.md`,
      `docs/CLAUDE-migration.md` and the like remain prose — without it the
      assertion is satisfied by the glob `*`).
      The SSOT edit was NOT enough for this, and the argument "early
      classification fires before the kit, so the paid channel is covered" turned
      out to be wrong: it fires earlier, but does not cancel the kit's OWN filter,
      which read its vendored copy (`local.sh:227`). The divergence gave an outcome
      worse than no coverage — the kit's `exit 5` is not handled in the fp branch
      `case "$fp_code"` and degenerated into `die 3` (the run fails, `accept_pr`
      stops the acceptance), while in a full run the same 5 went into the
      kit-filtered attestation, that is, an approve without the model looking.
      The radius is the whole fleet: the wrapper code reads one copy of the SSOT for all
      targets, the kit in each target reads its own.
      Therefore `run_kit` passes the kit `REVIEW_SCOPE_RULES` = the same file by
      which the wrapper code classified (23 of the 24 kits of the fleet understand the
      variable; the twenty-fourth has no scope filter at all and will not return
      code 5). At the same time the path is made absolute at the place of reading:
      the kit works from the head worktree, and a relative operator
      `REVIEW_SCOPE_CONTRACT` after `cd` would point inside the PR head under
      check.
      Consequence: `review-pr.sh` is a harness path, therefore **merge by a
      human**, and the review — from the trusted tree.
      **Closed 2026-09-21 by the re-vendor PR #283** (steward delivered both
      halves in one PR #182, `5bfd829`). The kit copy
      `scripts/review/prose-paths.env` carries the same eight globs; the keys
      `PROSE` and `CODE_OVERRIDE` match our SSOT byte for byte, the provenance of
      the copy is `VENDORED: devtools @ 8cd6456`, our own commit from #270. Before
      this the rule acted only at the wrapper code's early classification, while
      pre-push and the direct `local.sh` filtered by the old list.
      The neighbour's request (devtools#265) remains open: its DoD includes
      delivery into atp-platform, and that is a re-vendor wave across the fleet —
      `review-kit-next-wave` on steward's side, not our item.
- [ ] Skills do not escape review as prose: `skills/*` and `*/skills/*` in `CODE_OVERRIDE` of the review scope SSOT @owner:github:andrei-shtanakov @id:review-scope-code-override-skills @epic:eco.tooling — SSOT: PR #825; kit copy: awaits a re-vendor
- [ ] The `discovery show` fixtures were captured on the former pin `91543b1`: capture the real output on the current discovery pin (`a8550b5`, contract v1.3), rename the former one to `old_pin_91543b1.json`, fix the attribution in `tests/test_lite_interview_state.py` @owner:github:andrei-shtanakov @id:discovery-show-fixture-repin @epic:eco.dark-factory — minor of the review of PR #831; the compatibility of `_parse` with `a8550b5` was checked by hand on 23.11
- [ ] `tools/check_discovery_pin.py` checks only the version string of the brief contract (`vX.Y` from the heading), not the bytes: an edit of the discovery contract without a version bump will pass the gate. Check the sha256 of the body against the vendored copy (or refuse on a byte divergence at the same version) @owner:github:andrei-shtanakov @id:discovery-pin-contract-bytes @epic:eco.dark-factory — minor of the recheck of the review of PR #831
      Accepted by devtools#824, a finding of review #823. The `skills/` directory
      holds agent instructions (spec-bridge, darkfactory). `install.sh` puts
      darkfactory on colleagues' machines with `allowed-tools`. **Done by PR #825:**
      the globs in the SSOT, the tests `test_agent_instruction_files_are_code`
      (+3 paths) and `docs/skills-overview.md` in the base half. The `review-pr.sh`
      channel is covered at once: the wrapper code hands the kit the SSOT through
      `REVIEW_SCOPE_RULES`.
      **The remainder is the same class as the item above had before #283:** the
      kit copy `scripts/review/prose-paths.env` (pin `scripts/review/PIN`, edited
      only by a re-vendor) does not carry the new globs. Pre-push and the direct
      `local.sh` on a range consisting only of a skill give `exit 5` («всё отфильтровано как
      проза» — "everything filtered as prose"). Closed by a re-vendor of the kit from
      steward after steward takes the SSOT. The ask — an inbox issue in steward after the merge
      of #825. In the fleet, libretto and prose also have a top-level `skills/`.

## Inbox 2026-09-23/24 (inbox, accepted 2026-09-25)

> Four ADR-ECO-006 requests were accepted by the owner in one decision. Order:
> #381 first (small volume, does not wait for neighbours); #386 + #388 as one
> delivery — both edit the render of `governance/task_bridge.py` and rely on
> spec-runner 4.1.0 (released, tag `v4.1.0`; the local CLI is 4.1.0), there is no
> blocker; #382 is the largest, it starts with a spec, not with code.

- [x] Fleet plan-check shows `PF-OWNER-REPO-SELF` and distinguishes self-owner in the ownership summary (inbox devtools#381, slug: plan-fields-self-owner-reporting; from: prograph-vault#164) @owner:github:andrei-shtanakov @id:plan-fields-self-owner-reporting @epic:eco.plan-fields — the PR of this branch
      Three levels, one bump is not enough: (1) the plan-fields pin in
      `pyproject.toml` (dispatcher `65f03ea`) → a version with `f3d3581`; before
      the bump compare the old and the candidate pin on one TODO/manifest
      snapshot — diagnostics, warnings/errors, the ownership matrix, the exit code
      in default and `--strict` (between the pins epics, `@dag`, the `@id` check
      arrived); (2) the render of `check-plan-fields.py` stops discarding
      `PF-OWNER-REPO-SELF`, do not touch the other `PF-OWNER-*`;
      (3) `_ownership_bucket` takes self-owner from the package's public
      classification (`views`).
      **Done:** pin → dispatcher `f7f2cbc` (plan-fields 0.8.1 → 0.11.0, the tip of
      the package, contains `f3d3581`). Comparison on one fleet snapshot of
      2026-09-25 (23 repos, 834 nodes): the checker's output on the old and the new
      pin matched byte for byte (0/0, rc=0 in default and `--strict`); the
      package's raw diagnostics differ exactly by `PF-OWNER-REPO-SELF`=30
      (deployer 27, github-checker 2, dispatcher 1), the other codes are equal.
      After the edit these 30 are warnings; the daily `fleet-plan-check` calls the
      checker without `--strict`, the exit does not change. A new bucket
      `self-owned`; for an item without `@id` there is no package verdict, there
      the former check of the manifest key applies (in the fleet there are 0 such
      repo-owner items). Three tests on synthetic data, four mutations (filter
      back, filter removed, verdict not passed, self→repo-owned) — each one turns a
      test red.

- [ ] The `fleet-plan-check` job summary keeps the ownership summary visible with dozens of warnings @owner:github:andrei-shtanakov @id:fleet-plan-check-summary-keeps-notes @epic:eco.tooling
      A finding of the review of PR #395 (minor, medium): the summary takes
      `tail -40` of the log, while the checker prints notes BEFORE warnings — 30
      `PF-OWNER-REPO-SELF` push the `ownership:` line beyond the tail (the full log
      remains in the artifact). The edit is in
      `.github/workflows/fleet-plan-check.yml`, that is authority-root: a separate
      PR, merge by a human.

- [x] The bridge declares a repo-local stage profile `workstream` and approves tasks through `spec approve tasks --profile workstream`, removing `--conform-approve` (inbox devtools#386, slug: workstream-stage-profile; from: spec-runner#338) @owner:github:andrei-shtanakov @id:workstream-stage-profile @epic:eco.dark-factory — the PR of this branch
      Delivered at the neighbour by PR spec-runner#589 (`125ab40`), included in
      4.1.0. The profile `spec/profiles/workstream.yaml`: `decomposition` is an
      external stage (`external: true`,
      `path: workstreams/{ws}/spec/30-decomposition.md`), `tasks` is upstream of
      it; for legacy modes 3/4 — the same shape with `15-behaviour-spec.md` /
      `20-design.md`. The sign of "done": with the profile, `spec
      approve tasks` gives the same frontmatter as
      `--conform-approve` gives today, and `conform_approved` is removed.
      **Done:** `deliver` puts `spec/profiles/<name>.yaml` in the same commit as
      the spec (`workstream` / `-legacy3` / `-legacy4`; the node path is the
      placeholder `{ws}`, so a non-standard `bundle_dir` is a refusal; a reference
      copy already in place does not go into the commit, a foreign edit is a
      refusal before the branch). Normalisation is removed, the delivery of the
      stamp stayed: `--deliver-approve` CHECKS the stamp (`status: approved`,
      `traces_to` starts with the anchor, the pin = the blob of the node's current
      bytes) and does not rewrite it; `--conform-approve` refuses with the
      replacement named. Owner's decision 2026-09-25: there is no literal "the same
      frontmatter" — spec-runner appends to the anchor the ids found in the node
      (+51 on the real spec spec-runner#485), this is accepted. The live contract
      on spec-runner 4.1.0: approve with the profile → the check passes; node
      edited + approve without the profile → refusal; the same node + approve with
      the profile → passes.

- [ ] A non-standard `--bundle-dir` refuses at the entry of the run, not at the delivery of the tasks spec @owner:github:andrei-shtanakov @id:bundle-dir-layout-refused-at-start @epic:eco.dark-factory
      A finding of the review of PR #396 (minor, high): the stage profile expresses
      the node path only as `workstreams/{ws}/spec`, so `deliver` refuses another
      layout — but only after S0–S8. Now the refusal is honest and names the way
      out (a restart with the default layout); in 16 ledgers there are 0
      non-standard layouts. The edit — a check in the runner's `start` / spec-loop
      (and in the recovery `_bundle_dir_from_pr_files`).

- [x] R16 runner: an inconsistent auditor output and an exception inside the run must not give a "clean week" or a false `missed` @owner:github:andrei-shtanakov @id:r16-runner-output-integrity @epic:eco.tooling — the PR of this branch
      Findings of the review of PR #399 (major medium + 2 minor), the behaviour was
      carried over from `run.py` verbatim (spec §0 point 5), so it was not fixed in
      the move:
      (1) `problems()` builds claims only from the parsed verdict lines and does
      not reconcile them with the summary counters — a summary `changed: 2` without
      verdict lines will close the issue as "all unchanged"; (2) an exception after
      `decide()=run` leaves no receipt — the attempt is not counted (MAX_ATTEMPTS
      is bypassed), and the next cycle will mark this one `missed`; (3) `statuses`
      is an open pass-through of the summary into a closed schema: a new auditor
      status will make the receipts invalid under v1. The edit — an inconsistency =
      `failed`, a `try/except` around the loop body with a `failed` receipt, a
      filter of statuses by the known set.
      **Done:** `audit_inconsistency` — an unknown summary key, an unknown verdict
      status or a divergence of the counter of any status from the number of
      verdict lines ⇒ the attempt is `failed`, the delivery `skipped`, the issue is
      not touched (a measurement of the live auditor 2026-09-26: a line per claim,
      the counters match 9/1/2). The attempt body is in `try/except
      Exception` ⇒ a receipt `failed` + `delivery: failed` ("delivery state
      unknown"), the attempt is
      counted, there is no false `missed`. `statuses` — only `KNOWN_STATUSES`
      (pinned to `STATUSES` kb_freshness.py:75). Three old test stubs were a
      contradictory output (a summary without verdict) — the stubs were fixed, not
      the code. 7 mutations, all caught.

- [x] ~~The bridge prints `**Scenarios:**` in verify tasks (inbox devtools#388, slug: verify-task-scenarios-line; from: spec-runner#402)~~ @owner:github:andrei-shtanakov @id:verify-task-scenarios-line @epic:eco.dark-factory — NOT BEING DONE: #388 closed as not planned 2026-09-25 by measurement
      Delivered at the neighbour by PR spec-runner#590 (`4d10e5b`), included in
      4.1.0. Next to `**Mode:** verify_first` the render of a verify task in
      `governance/task_bridge.py` prints the DT scenarios (`t.scenarios`), the id
      format `[A-Z]+-\d+[a-z]?` comma-separated on one line. To be delivered
      together with devtools#386 — the same render surface.
      **Why it is not being done** (owner's decision 2026-09-25): in both delivered
      verify tasks of the fleet (spec-runner TASK-003: BEH-23; kapelle TASK-007:
      BEH-14, BEH-30) the scenario ids are absent from the files of the group —
      verify checks tests written BEFORE the spec. The line would give both a final
      refusal on a legitimate input. We will reopen it if verify DTs start
      referring to marked tests or the check gets a mode for an unmarked group.

- [x] The R16 runner graduates from dev-scratch into devtools and runs on the VPS as a separate service (inbox devtools#382, slug: r16-runner-graduation; from: prograph-vault R16, vault#151–#166) @owner:github:andrei-shtanakov @id:r16-runner-graduation @epic:eco.tooling
      Today it is `_cowork_output/cadence/r16/run.py` under launchd on the laptop —
      missed Tuesdays. Acceptance (from the request): the code is in devtools and
      does not read `_cowork_output/`, the logic as is (cycles, `decide`, `missed`,
      `flock`, issue dedup by a direct `gh issue view`); the receipt schema
      (`schema_version: 1`) is a devtools contract, Robin vendors a copy;
      a VPS service with its own writable clones (`--target
      published` does a fetch). Start with a spec: the receipt contract and
      the deployment on the VPS are decisions, not a code move. The Telegram part is
      a separate request to robin-runtime, not here.
      **Spec:** `docs/superpowers/specs/2026-09-25-r16-runner-graduation-design.md`
      (design agreed with the owner 2026-09-25: the same VPS, its own
      user `r16`; the `Asia/Tbilisi` zone in code; point 5 of the request is
      deferred; the Mac watchdog is switched off with a named gap). The item
      is closed after the acceptance of the deployment (§4.4), not after the code merge.
      **Code merged:** the PR of this branch — `r16_runner.py`, the contract
      `contracts/r16-receipt/v1/`, `deploy/r16/`. The item waits for the §4.4 acceptance
      by the owner (deployment and the Mac → VPS handover). The completed Mac
      attempts (`completed`/`failed` without `producer.host`) are history before the
      contract; `missed` are always checked by the schema (the contract's README).
      After the merge — an inbox issue in robin-runtime (reading receipts, the cycle,
      Telegram).
  - [x] Acceptance §4.4 point 4: the first VPS receipt `2026-09-29.json` (Tue after 09:30 Tbilisi) — owner/group `r16`, mode 640, `producer.host` = VPS, status ok, delivery of the `kb-freshness` issue to prograph-vault by ai-prosto (the first write with the `public_repo` token), schema `contracts/r16-receipt/v1/`. Then: delete the backup plist in `~/Library/LaunchAgents.disabled/`, close #382, mark the item. @owner:github:andrei-shtanakov @id:r16-first-vps-receipt @epic:eco.tooling
    Passed 2026-09-29: `/srv/r16/state/receipts/2026-09-29.json` — `r16:r16-readers` 640 (per `deploy/r16/README.md`), `execution: completed`, `ok: true`, `producer.host: pr0sto.net`, delivery `created` → prograph-vault#169 by ai-prosto with the `kb-freshness` label (the first write with the `public_repo` token), schema `contracts/r16-receipt/v1/schema.json` — 0 errors. The backup plist `dev.atp.r16-kb-freshness` is deleted. Issue dedup was not checked on this cycle (it is the first issue) — it will show on the next one.

## selfcheck — self-diagnosis of devtools and the fleet (spec 2026-09-25, plan 2026-09-26)

- [x] selfcheck S1: self-diagnosis of devtools — static probes, usage graph, duplicates, LLM calls, delta; report-only (spec `docs/superpowers/specs/2026-09-25-selfcheck-design.md`, plan `docs/superpowers/plans/2026-09-26-selfcheck-s1.md`; pair — PR #402) @owner:github:andrei-shtanakov @id:selfcheck-s1 @epic:eco.tooling
- [x] selfcheck S2: `--fleet` — edges from all repos of the manifest, `confirmed` dead becomes reachable @owner:github:andrei-shtanakov @id:selfcheck-s2 @epic:eco.tooling
- [x] selfcheck: narrow the zone of an unresolved launch without a literal suffix — today it is "the caller's whole directory" (§3.2.3), on devtools the zone is too wide and hides dead; separate from S2 by the owner's decision 2026-09-26 @owner:github:andrei-shtanakov @id:selfcheck-zone-narrow @epic:eco.tooling
- [x] selfcheck: fleet integrity — non-UTF-8 paths do not crash the run, a collision of displayed names gives `unreadable`, `fleet:count` reconciles the composition with an independent recount of the raw manifest (devtools#409, devtools#412) @owner:github:andrei-shtanakov @id:selfcheck-fleet-integrity @epic:eco.tooling
- [x] selfcheck: probe runtime — a timeout kills the process group, the `uvx semgrep` environment is pinned with `-c`, semgrep PartialParsing → `partial` per §4.2 (owner's decision 2026-09-27; devtools#408) @owner:github:andrei-shtanakov @id:selfcheck-probe-runtime @epic:eco.tooling
- [x] selfcheck: delta fates — the `unverified` marks of participants in report.json do not hang on a shared reference, non-file anchors (`cli:`, `allow:`, unknown ones) do not give a false `resolved: file-removed` (devtools#407) @owner:github:andrei-shtanakov @id:selfcheck-delta-fates @epic:eco.tooling
- [x] selfcheck: review debt #422/#424 — anchor kinds in the spec §2.1/§4.3 and a test of their completeness, `allow:` is judged by the config that was read, completeness of semgrep pins by the live environment, the flake of the interruption test (devtools#423, devtools#425) @owner:github:andrei-shtanakov @id:selfcheck-debt-423-425 @epic:eco.tooling
- [x] selfcheck: parse coverage — `file:` in the allowlist covers the shell anchor `llm:<path>`, make calls (`-C`/`-f`, `${MAKE}`, all targets), `pi` in the semgrep shell rule, BOM/UTF-16 in vendor declarations (devtools#411) @owner:github:andrei-shtanakov @id:selfcheck-parse-coverage @epic:eco.tooling
- [x] selfcheck: report and CLI — surface counters in the report.md header, a warning for every dead `--path`, its own message for a fleet canary failure, the canary is removed after the run (devtools#410) @owner:github:andrei-shtanakov @id:selfcheck-report-cli @epic:eco.tooling
- [x] selfcheck: non-UTF-8 names outside the corpus channel — git history and `fate()` read the source checkout by the raw name, the plist names of `--sched-dir` in the displayed form (devtools#420) @owner:github:andrei-shtanakov @id:selfcheck-non-utf8-raw-reads @epic:eco.tooling
- [x] selfcheck: zone-narrow debt — the C1 forms test checks "never confirmed" with the base half, the `operator-missing` fate in the delta (skipped is not a re-check), the hint tells a deleted path from an excluded one (devtools#415) @owner:github:andrei-shtanakov @id:selfcheck-zone-narrow-debt @epic:eco.tooling
- [x] selfcheck: the anchor kinds completeness test sees the subkind `f"kind:sub:{…}"`, the concatenation `"kind:" + …` and single quotes; the scanner is verified by planting (devtools#428) @owner:github:andrei-shtanakov @id:selfcheck-anchor-kinds-test @epic:eco.tooling
- [x] selfcheck S3: all repos of the manifest — static probes by markers (cargo-machete, `llm-sites` for TS), cross-repo ast duplicates (pair #421, implementation #426, #431; live acceptance §10.9 2026-09-27 — all 7 points, `_cowork_output/devtools-selfcheck-s3-acceptance-2026-09-27.md`) @owner:github:andrei-shtanakov @id:selfcheck-s3 @epic:eco.tooling
- [ ] selfcheck S4: probes that execute the target's code (clippy, credo, `mix xref`, knip) — **deferred** by the owner's decision 2026-09-28: the fleet measurement gave 0 actionable findings (clippy@arbiter and credo@kapelle duplicate the owners' CI, `mix xref` — only Phoenix/Ecto runtime cycles, knip without `knip.json` at spec-runner-vscode — 12/12 false unused files), the price is network and time (`mix deps.get` of kapelle 670 s) plus a sandbox; note `_cowork_output/devtools-selfcheck-s4-measure-2026-09-28.md`. The clippy@prograph gap went to the owner (prograph#59). The return condition is checked by a sensor, not by memory: the `lint-coverage` probe (spec §12.4) found a rust/elixir/ts repo without a CI linter, not closed by an issue to the owner. knip — only if the owner of spec-runner-vscode wants to use it (with `knip.json`). Open at the moment of return: which sandbox there is on the VPS (Linux; on the Mac `sandbox-exec` and podman `--network none` work) @owner:github:andrei-shtanakov @id:selfcheck-s4-spec @epic:eco.tooling @trigger:"строка шапки report.md прогона `make selfcheck ARGS=--all`: «S4: условие возврата выполнено» (спека §12.4)"
- [x] selfcheck: static check of linter coverage — walk the fleet's workflows and match the repo languages (S3 markers) against linter launches (clippy / credo / ruff / eslint|knip); without executing the target's code, without network, seconds; a finding = a repo with a language without a linter in CI. Replaces S4 in its only real role and serves as the condition of returning to it (owner's decision 2026-09-28) (the `lint-coverage` probe, spec §12; the measurement at introduction — 8 gaps, all with issues to the owners; six Python gaps of neighbours were closed the same day (deployer#109, prograph#61, github-checker#47, impresario#56, disputatio#156, discovery-toolkit#25), prograph#59 (rust) and devtools#461 remain silenced) @owner:github:andrei-shtanakov @id:selfcheck-lint-coverage @epic:eco.tooling
- [x] selfcheck S5: `--judge` — a judge without tools over the llm-replaceable and duplicate candidates (pair #440, implementation #442; live acceptance §11.7 2026-09-28 — all 4 points, `_cowork_output/devtools-selfcheck-s5-acceptance-2026-09-28.md`; debt #444) @owner:github:andrei-shtanakov @id:selfcheck-s5 @epic:eco.tooling

## conductor — the fleet's orchestrator agent (spec 2026-09-29)

Design: `docs/superpowers/specs/2026-09-29-conductor-design.md` (agreed with
the owner section by section 2026-09-29). Slices 0–3 and D — §11 of the spec; each
slice has its own slice-spec/plan pair.

- [ ] conductor: a single graph of the fleet's waits, active checking of waits, the order of work by `roadmap.toml`, actions by autonomy levels 0–3, the node of cross-repo requests @owner:github:andrei-shtanakov @id:conductor @epic:eco.tooling
- [x] conductor slice 0 — advisor: graph, waits, order, `status/why/plan/run`, snapshot, level 0 timer; acceptance — a replay on saved inputs, the top of the queue matches the owner's priorities — accepted by the owner 2026-09-30: code #509 (+ #513), roadmap umbrella#47, acceptance on the Mac and on the VPS vmi3423913 (graph complete), the top of the queue matched the priorities (it led to spec-runner#620, merged); minor debt — #511, umbrella#48 @owner:github:andrei-shtanakov @id:conductor-slice-0 @epic:eco.tooling
- [ ] conductor slice 1 — acceptance of writing (spec `docs/superpowers/specs/2026-09-30-conductor-slice-1-design.md` §9; code merged #536/#538/#542): the owner creates the GitHub App and the key (`docs/conductor/acceptance/github-app.md`), the sandbox repos `conductor-sandbox`/`-outside` and installs the App only on the sandbox; the sandbox is populated per `docs/conductor/acceptance/sandbox.md`, a day of soaking, the A1–A13 run on the VPS, a receipt per `TEMPLATE-slice1.md`; then — installation on the fleet, a week of shadow and the `enabled_actions` stages (`deploy/conductor/README.md`, "Slice 1 — writing"). 2026-10-04: the A1–A13 run passed (A5 — partially); the follow-up run of the A5 twins (fixtures #13–#15) was done 2026-10-08 — PASS, receipt `docs/conductor/acceptance/2026-10-04-slice1.md` (defects D1–D3 → #563/#564/#566) — the receipt is accepted: devtools#569 merged by the owner 2026-10-09 (5ea4263). 2026-10-11: the App is installed on the fleet, `init-state` on the VPS is done, the shadow on the fleet is running (profile `fleet`, `shadow = true`, umbrella autonomy 0); the first shadow run revealed a defect in reading the owner's queue — devtools#591, deployed to the VPS together with #565 (devtools#590); the sandbox roadmap is returned to `autonomy = 0`, `enabled_actions = []`. The item is open until the decision on stages: a week of shadow (~until 2026-10-18) → `stage-report` → the owner's decision on the first `enabled_actions` stage @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:conductor-slice-1

## Inbox 2026-10-01/02 (inbox, accepted 2026-10-03)

- [x] `--deliver-approve`: a stage profile under the target's ignore rule and a stamp branch on an old base (inbox devtools#543, slug: deliver-approve-profile-add-ignored; from: spec-runner#647) @owner:github:andrei-shtanakov @id:deliver-approve-profile-add-ignored @epic:eco.dark-factory — the PR of this branch
      Class #487 closed only the NEW file: `check-ignore` without `--no-index`
      does not consider a tracked profile ignored, while `git add` under an
      ignored directory refuses with rc 1 — now `--no-index`. Without
      an open PR and without its own work on the branch (the head is an ancestor of
      the base) the stamp branch is set from the run's base anew (`switch_to`,
      `git switch -C`), the stamp travels uncommitted with the tree; a branch with
      its own commit (the crash window "the commit exists, the PR does not", terminal
      review #549) is taken as is.
- [x] approve-node: the candidate PR text follows the composition of the live request (inbox devtools#539, slug: approve-node-pr-text-follows-claim; from: spec-runner#640) @owner:github:andrei-shtanakov @id:approve-node-pr-text-follows-claim @epic:eco.dark-factory — the PR of this branch
      The extension of the request stays (W4 — design+acceptance in one request).
      The request records `candidate_nodes` — the nodes declared by the PR text;
      they diverged from `nodes` → `gh pr edit` of the title and body BEFORE push, so
      that the PR does not declare less than the finalization will sign.
- [x] `--supersede`: a loud report about a started task whose status was not carried over (inbox devtools#541, slug: supersede-carries-done-status; from: spec-runner#644) @owner:github:andrei-shtanakov @id:supersede-carries-done-status @epic:eco.dark-factory — the PR of this branch
      Owner's decision 2026-10-03: the carry-over stays byte-wise per §I11 (carrying
      `DONE` over by TASK-id is rejected — a changed body is not proven done).
      Tasks of the previous revision with a status above `TODO` whose block is not
      recognised are named one by one: `carry.lost_status` in the ledger, lines in
      stdout and a ⚠️ paragraph at the start of the revision's PR body — before a
      human approves it.
- [x] Spec review mode (`local.sh --spec`) at the kit's consumers (inbox devtools#501, slug: review-kit-spec-mode-rollout; from: steward) @owner:github:andrei-shtanakov @id:review-kit-spec-mode-rollout @epic:eco.tooling
      Owner's decision 2026-10-03 (option A): the kit `local.sh` + PIN @ steward
      bac7975 — devtools#558 and spec-runner#657 under `attest-vendor.sh`, merge
      by the agent; after the merge reconcile that `review-kit-drift` went out. The
      prompt `review-prompt-spec.md` goes only to spec-runner and devtools —
      by separate PRs after steward#200 is fixed (review of devtools#557,
      blocker: §5 makes a clean removal of an acceptance criterion unreportable),
      with a repeated review for this scenario. Passing `--spec` through
      `review-pr.sh` (point 2 of the request) — not before steward#199 (`--spec`
      silently overwrites the trusted `REVIEW_PROMPT`). The kit wave to the other 18
      consumers (owner's decision 2026-10-04, after the procedure was confirmed on
      two) is MERGED: 18 PRs under `attest-vendor.sh`, merge by the agent;
      reconciliation by `origin/<default>` — 21/21 consumers on `steward @ bac7975`,
      `local.sh` blob 2127990; a manual `review-kit-drift` — success at all
      that have it (spec-runner, atp-platform, maestro, arbiter, kapelle).
      Open only: the prompt (steward#200) and the pass-through (steward#199).
      Blockers lifted 2026-10-10: steward#199 and steward#200 were closed 2026-10-06
      by the batch steward#203 (merge `e0ab116`). The same batch changes the kit's
      bytes beyond the `bac7975` pin — `scripts/review/local.sh`,
      `scripts/review/build-prompt.sh` and `.github/codex/review-prompt-spec.md`,
      so the remainder is not just laying out the prompt, but: (1) a re-vendor of the
      kit to `e0ab116` (first spec-runner and devtools, then the other 19 — by
      the 2026-10-04 procedure); (2) the prompt `review-prompt-spec.md` at spec-runner
      and devtools with a repeated review for the scenario of a clean removal of an
      acceptance criterion; (3) optionally — passing `--spec` through `review-pr.sh`.
      The start of the wave is the owner's decision.
      Owner's decision 2026-10-10: the first wave — spec-runner and devtools;
      passing `--spec` through is out of scope; do not close the item until the end
      of the rollout.
      First wave: the kit — devtools#585, spec-runner#667 (`attest-vendor.sh`,
      8 out of 8); the prompt — the PR of this branch and a PR in spec-runner, ordinary
      review. The scenario of withdrawing a criterion is verified by a live run of
      `local.sh --spec`: a weakening of an agreed spec — `major`/high, the twin with
      the behaviour removed — no findings
      (docs/evidence/2026-10-10-review-kit-spec-mode-wave1.md).
      Next — the other 19 consumers after the first wave is checked.
      2026-10-11: the prompt is updated to steward `5d5551e` (steward#205, blob
      `3026f89`) at devtools and spec-runner — the PR of this branch and a PR in
      spec-runner, human merge; the minor scenario is verified (evidence, section
      «Ревизия промпта» ("Prompt revision")). The kit wave to the other 19 (owner's
      decision 2026-10-11) — separately, without the prompt.
      The kit wave to the 19 is MERGED 2026-10-11 (arbiter#120 … maestro#253, 19 PRs
      under `attest-vendor.sh`, merge by the agent): reconciliation by
      `origin/<default>` — 21/21 consumers on `steward @ e0ab116`, `checksum.sh --pin`
      is clean; `review-kit-drift` — success at all that have it (arbiter, dispatcher,
      atp-platform, kapelle, maestro). The prompt `5d5551e` is merged by a human
      (devtools#587, spec-runner#669). The final prompt revision — steward
      `3da15b9` (steward#207/#208, blob `33f1eab`), the kit did not change in it:
      the PR of this branch and a PR in spec-runner, human merge; the external fact
      per §2 is verified on the stand (evidence, section «Ревизия промпта steward
      `3da15b9`»). The merge of both PRs completes the rollout; passing `--spec`
      through `review-pr.sh` is out of scope (owner's decision 2026-10-10). The known
      upstream remainder (the prompt header does not name the §1 rule) is with
      steward, it does not hold the rollout.
      Merged 2026-10-11 (devtools#588, spec-runner#670). The upstream follow-up is
      closed by steward#209 → steward#210 (merge `007d004`, blob `9c5d62c`: the
      `confidence` of a question about an external fact is `medium`, the header names
      §1); the prompt of both consumers is brought to this revision — the PR of this
      branch and a PR in spec-runner, human merge; the stand — evidence, section
      «Ревизия промпта steward `007d004`». There are no known remainders upstream.

## Fleet policy for the spec-runner config (owner's decision 2026-10-04)

> The spec-runner config lives in every repo; some of the keys are fleet policy
> written down as copies, and the copies drifted apart silently (`harness_guard: strict`
> only at spec-runner and devtools). The SSOT of the policy is a contract in devtools,
> the sensor names the deviations; the repo owner fixes them.

- [x] The contract `contracts/fleet-config-policy/v1/policy.toml` and the sensor `fleet_config_policy.py` (`make config-policy`), the first key — `harness_guard: strict` @owner:github:andrei-shtanakov @id:fleet-config-policy-sensor @epic:eco.tooling — the PR of this branch
- [x] Sensor: the Maestro mode (`project.yaml` → `extra_executor_config.executor`) and protection by the pinned spec-runner version (`uv.lock` ≥ `protected_since`; empty — the fixes are not released, nobody is protected), exit 3 — "the values are observed, the protection is not confirmed" (owner's decision 2026-10-04) @owner:github:andrei-shtanakov @id:fleet-config-policy-maestro-version @epic:eco.tooling — the PR of this branch
- [ ] Set `protected_since` in the contract when a spec-runner release with the guard fixes comes out (RED/verify-first and post-GREEN — currently in CHANGELOG [Unreleased]) @owner:github:andrei-shtanakov @id:fleet-config-policy-protected-since @epic:eco.tooling
- [ ] Pin spec-runner ≥ 2.14.0 at arbiter, atp-platform, research-bench: `uv.lock` holds 2.9.0, the `harness_guard` key is silently ignored; the decision on the version is the repo owners' (owner's decision 2026-10-04) @owner:github:andrei-shtanakov @id:fleet-config-policy-pin-bump @epic:eco.tooling @blocked_by:arbiter#119 @blocked_by:atp-platform#345 @blocked_by:research-bench#43
- [ ] maestro: find the source of the spec-runner config of its own repo and a supported way to set the policy — an open gap, not an exception (maestro#251 is closed: dual-mode forbids tracking the config, Maestro overwrites it without the key) @owner:github:andrei-shtanakov @id:fleet-config-policy-maestro-self @epic:eco.tooling @blocked_by:maestro#252
      Found 2026-10-04: the source is Maestro's project configs, and they do not
      have to live in the target repo. For maestro as a Mode-2 target —
      `v010-prep.yaml`, `examples/dogfood-maestro.yaml` (without `spec_runner` →
      the default `warn`). More broadly: `proctor-a-*.yaml` in the maestro repo target
      proctor — proctor runs through Maestro go in `warn`, despite the
      merged proctor#74 (Maestro overwrites the config without the key), and the sensor
      does not see this (it reads `project.yaml` only in the target repo).
      The supported way is in Maestro itself (a `harness_guard` field with
      the default `strict`, or preserving the key from the target's config): request
      maestro#252. After the decision — teach the sensor the resulting value of runs
      through Maestro.
- [x] research-bench, steward: `project.yaml` has `spec_runner` (Maestro will generate a config with the default `warn`) — found by the sensor with the Maestro mode; included in the wave by the owner's decision 2026-10-04 @owner:github:andrei-shtanakov @id:fleet-config-policy-maestro-extra @epic:eco.tooling — research-bench#42; steward#201 (the key is in the source `spec/maestro-base.yaml`, `project.yaml` is generated by `steward-compile`)
- [x] Bring the fleet to the policy: `make config-policy` at introduction (2026-10-04) — 8 `harness_guard` deviations: violation (the config exists, the key does not → `warn`) — arbiter, atp-platform (legacy `spec/executor.config.yaml`), dispatcher, proctor; unconfigured (tasks specs exist, no config) — discovery, disputatio, kapelle, maestro (at maestro spec-runner does not read the root `executor.config.yaml`). The form of delivery is the owner's decision (requests to the repo owners or a wave of PRs) @owner:github:andrei-shtanakov @id:fleet-config-policy-rollout @epic:eco.tooling
      Decision 2026-10-04 — a wave of PRs. Merged: arbiter#118, atp-platform#344
      (the value is there, but spec-runner 2.9.0 < 2.14.0 is pinned — the key
      is ignored; updating the dependency is up to the owners, they are not
      considered protected), dispatcher#300, proctor#74. Maestro repos — through
      `project.yaml`: kapelle#101, discovery#62; disputatio already complied
      (a false positive of the sensor). maestro#251 is closed — see the item
      fleet-config-policy-maestro-self.
      Result 2026-10-04 (the sensor after the wave): the value `strict` is observed at
      12 out of 13 repos in scope; the exception is maestro (an open gap,
      maestro#252). Nobody is considered protected: the guard fixes are not
      released (`protected_since` is empty).

## Approval act through a human's approve (spec rev 15 + plan, devtools#611)

> Spec `docs/superpowers/specs/2026-10-12-approval-act-review-design.md`, plan
> `docs/superpowers/plans/2026-10-12-approval-act-review.md` (agreed by the owner 13.10).
> Execution — subagent-driven only; an integration review of the approval path after A, B, C
> and before Task 19.

- [x] Part A — the pure core `governance/act_*` (Tasks 1–10, 5a), PR → merge by a human (authority-root) — devtools#613 (06bed62); the result and the obligations of part B — `docs/superpowers/plans/2026-10-12-approval-act-review-part-a-notes.md` @owner:github:andrei-shtanakov @id:approval-act-core @epic:eco.dark-factory
- [ ] Part H — the human's steps: H1 (`approval-policy`: `modes.yaml`, `actors.yaml`, `AUTHORIZED_MERGER_ACCOUNTS`, rebase-merge switched off, ruleset; the stand `df-roles-probe-policy`, `df-roles-probe-devtools`), H2 (bootstrap `contracts/approval-policy-source/v2/`) @owner:github:andrei-shtanakov @id:approval-act-human-setup @epic:eco.dark-factory @blocked_by:todo://devtools/approval-act-core
- [x] Part B — node integration (Tasks 11–16, 12a, 13a, 15a); gates: the M0 release → detailing the tasks by the actual API → review of the updated plan → implementation @owner:github:andrei-shtanakov @id:approval-act-node @epic:eco.dark-factory @blocked_by:todo://steward/approval-facts-v3 @blocked_by:todo://devtools/approval-act-human-setup
- [ ] Part C — the `review/v1` brief path (Task 17) @owner:github:andrei-shtanakov @id:approval-act-brief @epic:eco.dark-factory @blocked_by:todo://discovery/approve-review-v1 @blocked_by:todo://devtools/approval-act-node
- [ ] Part D — live acceptance M3 (Task 18): the stand, then a real product; destructive scenarios — only on the stand under the conditions of Task 18 @owner:github:andrei-shtanakov @id:approval-act-acceptance-m3 @epic:eco.dark-factory @blocked_by:todo://devtools/approval-act-brief
      Integration review of part B (02.11, deferred): the forge clock is ahead by more than
      8 s — code 2 "the clocks disagree", in `_open` — `waiting_human_approval` until the second
      arrives (a runbook step, point 7 of the table); a live run of the App JWT and
      confirmation of the installation permissions (point 9e); a symlink inside `apps/` —
      the operator's key directory (point 9c, or in 2b); before the acceptance —
      `@id:act-merge-app-env-scope` (point 9b, m-1).
- [ ] Part E — `review_v1` by default (Task 19), only after M3 is passed @owner:github:andrei-shtanakov @id:approval-act-default-m4 @epic:eco.dark-factory @blocked_by:todo://devtools/approval-act-acceptance-m3

## The df installer (the darkfactory command), spec B

> Spec `docs/superpowers/specs/2026-10-13-df-installer-design.md` (rev 8), four stages with
> their own plans. Stage 1 — plan `docs/superpowers/plans/2026-10-16-df-installer-stage1.md`
> (accepted by the owner 21.10, without r19). Execution —
> subagent-driven; Task 1 (authority-root for `df/`, `tests/df/`) first and with a human
> merge.

- [x] df installer (the darkfactory command), stage 1 (configuration, installation, models): plan `docs/superpowers/plans/2026-10-16-df-installer-stage1.md` @owner:github:andrei-shtanakov @id:df-installer-stage1 @epic:eco.dark-factory
      Closed 26.10: acceptance §10 (§3.8, CI on both platforms) — evidence
      `docs/evidence/2026-10-26-df-stage1-acceptance.md`, PR #635 (merge 497ce3f); the live
      installation of `core` is the item `df-installer-stage1-live` below. Harness isolation
      and checks on behalf of the roles are the gate of stage 2 (evidence, summary and §6).
- [x] Live installation of the `core` profile on macOS arm64 and Ubuntu x86_64 from the umbrella manifest (`080f15e`, ai-orchestrators-workspace#52) in the `df-stage1` CI, in two forms — in the `/` layout by the README command as a process and in the root world `<R>` in-process; in both, `doctor --json` is level 1, all checks `ok`, `--help` of every declared entry point not as root; before it — a repeat of the inventory of the native artifacts of `core` by rule (c) on the manifest pins; closes the acceptance of stage 1 per §10 @owner:github:andrei-shtanakov @id:df-installer-stage1-live @epic:eco.dark-factory — PR #635 (merge 497ce3f); both forms are green on both OSes: `doctor` level 1, 11/11 `ok`, 8/8 entry points; rule (c) — 0 problems; evidence §9, §9.1, runs 40330172102 and 40336167843 (head 9267463); the `/usr/local/bin/darkfactory` link was not checked — stated in §9.1
      The manifest is delivered: ai-orchestrators-workspace#52 is merged (`080f15e`), #51 is
      closed, impresario is separate (ai-orchestrators-workspace#53). The inventory no longer
      keeps hand-written pins: `core_profile()` (`tests/df/root_world.py`) reads the profile
      from `CORE_MANIFEST` with its own `fetch_manifest`/`parse_profile`; a network failure
      is a test failure, not an empty measurement; the verdict is `core_inventory` in
      `boundary/<platform>.json`.
      The `/` form (mandatory, decision of 26.10) — `tests/df/live_install.py` after the root
      run and the `/opt` host step (`chmod go-w`, `setfacl -b`, Linux only): preparation per
      the README (uv 0.11.23 by the published sha256; on macOS the Python bootstrap by the
      README recipe `sudo -H … uv --no-config python install 3.12.13 --no-bin`),
      `sudo …/bootstrap.py init`, `sudo darkfactory doctor --json`, a smoke as the runner's
      user; evidence `live/<platform>-production*.json`, `…-production-journal.jsonl`,
      `live/opt-host.txt`.
      The `<R>` form — `tests/df/test_acceptance_root_live.py`, a smoke as `df-build`;
      evidence `live/<platform>.json`, `…-doctor.json`, `journals/live-core.jsonl`. A green
      run is necessary but not sufficient — the item is closed by the controller on the
      evidence (§9, §9.1 `docs/evidence/2026-10-26-df-stage1-acceptance.md`).
- [x] Stage 2a of spec B — roles and isolation: `roles setup`, sudoers, `df-launch`, `df-run-start`, `df-publisher` without executing the merge, the perimeter journal without a binding; acceptance §4.5 without the three merge rows (root CI + live stand) @owner:github:andrei-shtanakov @id:df-installer-stage2a @epic:eco.dark-factory
      The plan is `docs/superpowers/plans/2026-10-26-df-installer-stage2a.md` (15 tasks),
      spec B rev 9; owner's decisions of 26.10: the 2a/2b split, the stand, SQLite power
      loss is outside v1. Root acceptance §4.5 — the `stage2a` job of the `df-stage1` CI
      (Task 14, #654). The live acceptance (Task 15, #656 `9da14cf`) passed on 2026-10-30:
      run `df-stage2-live` 41044119428 on `master`, both cells (macOS arm64, Ubuntu x86_64)
      green, stand rows 1–9 `pass`; the stand `df-roles-probe-private` has no ruleset
      (R15-1), PAT of `betta-tester` (R15-2); after the run the stand is clean (0 open PRs,
      only `master`).
      Evidence — `docs/evidence/2026-10-30-df-stage2a-acceptance.md`. The three merge rows of
      §4.5 are item 2b below.
- [x] Revoke the PAT of the machine account `betta-tester` and delete the secrets of the environment `df-stage2-live` (`DF_STAND_APP_KEY`, `DF_STAND_MACHINE_TOKEN`) after stage 2a is closed — an owner's action; for the live rows of 2b the stand is set up anew @owner:github:andrei-shtanakov @id:df-stage2a-stand-secrets-revoke @epic:eco.dark-factory
      PAT classic, `repo`, lifetime 30 days (R15-2); the stand's App key is also an
      environment secret. Run 41044119428 revoked its installation tokens itself
      (`tokens_revoked`).
      Closed 01.11: the owner revoked the PAT and deleted the secrets; the environment `df-stage2-live` has 0 secrets (reconciled by the agent).
- [x] Stage 2b of spec B — the publisher's merge: `act_premerge` as the precheck of `merge`, the candidate surface D16 and the full PR composition, the stop kind, the three merge rows of §4.5 live @owner:github:andrei-shtanakov @id:df-installer-stage2b @epic:eco.dark-factory @blocked_by:todo://devtools/approval-act-node @blocked_by:todo://devtools/df-installer-stage2a
      Closed 04.11. The plan is `docs/superpowers/plans/2026-11-03-df-installer-stage2b.md`
      (12 tasks), spec B rev 10; decision 2 (owner, 03.11): in 2b only the stop kind is
      executed, candidate and finalize are stage 3 (the item below), the brief is a refusal
      until part C. The live acceptance passed: run `df-stage2-live` 41784019134 on `master`
      `4ab390d`, both cells (macOS arm64, Ubuntu x86_64) green, stand rows 1–12 `pass`; row
      11 — a head change while the `PUT` is held → `refused: head_changed`, row 12 — a
      truncated `PUT` response → `done` by reconciliation (`merged_by` is the App bot), one
      `PUT` above. The root rows of `df-precheck` — Task 10 (#686, CI 41711022785); the
      operator is `not_verified` on hosted runners. Run 41773122578 failed on a stand defect
      (no `governance` group), fixed in #689.
      Evidence — `docs/evidence/2026-11-04-df-stage2b-acceptance.md`.
      From the integration review of part B of approval-act (02.11, deferred, App mode): the
      kill switch and the PR facts are read by the profile without reconciling the login
      (point 9a; forge facts do not depend on the account, an access failure is a refusal); a
      symlink inside `apps/` (point 9c); the installation token is not revoked — lifetime
      1 h, narrowed to the repo and `contents/pull_requests:write` (point 9d).
      Ruling 9a (Task 9 of the 2b plan): the kill switch and the PR facts are read by the
      profile without reconciling the login — forge facts do not depend on the account, an
      access failure is a refusal; we do not change the code.
      9c is closed (Task 9, this PR): the key path after `apps/` has no links — neither the
      file itself nor the directories past `apps/`; checked by the wrapper code (`-L`) and by
      the key reader itself (`O_NOFOLLOW` by `dir_fd`), there is no substitution window. 9d
      is closed (Task 9, this PR): the installation token is revoked by an EXIT trap right
      after it is issued (`act_app_token.py
      --revoke`, the token from stdin) on any exit, a revocation failure is a note, the
      exit code is the original one.
- [ ] Stage 3 of spec B — the precheck of candidate and finalize by the publisher: the binding, EpochSource, the credentials context of the derived token, `bundle_dir`/DAG D16, the merger identity, `review_id` from the delivery decision @owner:github:andrei-shtanakov @id:df-installer-stage3-precheck @epic:eco.dark-factory
      Decision 2 of the 2b plan (owner, 03.11): until stage 3 the publisher answers `refused:
      kind_unavailable_until_stage3: <kind>`. The protocol is a new version of the schemas
      `df/precheck-request/v2`, `df/precheck-verdict/v2` (the root context, adaptation of
      credentials and of the journal, perimeter violations); the shared function of the D16
      surface over the full PR composition goes there too. Carry-over of the r1 findings of
      the 2b plan review (`_cowork_output/2026-10-13-df-installer/stage2b-r1-codex.md`): N3 —
      `creds=()` blocks candidate (`act_trust.load_trust` refuses on an empty self-report; a
      check mode for the derived read-only token is needed, without a fictitious
      credential); N4 — the identity of the App merger (`merger_login`/`merger_type` are set
      by the publisher and are part of the digest); N5 — a trusted source of `bundle_dir`
      and of the DAG variant for D16 (not from the PR manifest); N7 — the `review_id` of
      finalize from the final delivery decision, like `act_node._merged`, and not by a
      search for the current approve; N13 — a production `EpochSource` (now only
      `NO_BINDING`) and `RequestJournal` `status`/`record`. The acceptance of candidate and
      finalize is row 3 of §10 of the spec.
- [x] Revoke the PAT of `betta-tester` and the key of the stand's App 5285716, delete the secrets of the environment `df-stage2-live` (`DF_STAND_APP_KEY`, `DF_STAND_MACHINE_TOKEN`) after the live acceptance of 2b — H8, an owner's action @owner:github:andrei-shtanakov @id:df-stage2b-stand-secrets-revoke @epic:eco.dark-factory
      Run 41784019134 revoked its installation and read tokens itself (`tokens_revoked`).
      The revocation also covers the key that at H6 first landed as an environment variable
      (plain text), before it was moved to Secrets on 04.11 04:23Z (evidence 2b §11).
      Closed 04.11: the owner revoked the PAT and the App keys (including the one that had
      been in the variable) and deleted the secrets; the environment `df-stage2-live` has 0
      secrets (reconciled through the API).
- [ ] The history token on the installer side (R8, C-1): `darkfactory setup-trust` writes `history_gh_config_dir` to `trust.toml`, `darkfactory doctor` checks the profile and the self-report, the human step is a read-only PAT (R4) and the `history` profile @owner:github:andrei-shtanakov @id:df-trust-history-token @epic:eco.dark-factory @blocked_by:todo://devtools/df-installer-stage3-precheck
      Parsing of the key (`df.stage2_config.parse_trust`, `act_trust.parse_binding`) is Task
      11c of part B of approval-act. The human step:
      `GH_CONFIG_DIR=<directory> gh auth login --hostname github.com --with-token`.
      Do NOT write the key on a host with a `df` version before Task 11c: the previous
      `parse_trust` rejects an unknown key
      (`darkfactory doctor`, the publisher and `run_start` will fail on parsing the
      binding). Without the key the act works anonymously (R5).
- [ ] A network ban in tests wider than `act_anon`: the real openers of `df/publisher/github.py`, `df/launch_release.py`, `df/manifest.py` are outside the autouse watchdog of `tests/conftest.py`; the comparison of history profiles — `os.path.samefile` on a case-insensitive FS @owner:github:andrei-shtanakov @id:act-test-network-guard-wider @epic:eco.dark-factory @trigger:"тест df/ или act_ без шва сети, либо ложное совпадение профилей на macOS"
      Review of Task 11c (repeated, 01.11): the watchdog catches only
      `act_anon._default_open`; `resolve()` does not normalise case on APFS.
- [ ] The act identity registry: twins for refusal checks that have no row in `tests/test_act_identity_table.py` @owner:github:andrei-shtanakov @id:act-identity-registry-uncovered-checks @epic:eco.dark-factory @trigger:"правка любой из перечисленных проверок или следующий мутационный проход части B"
      Review of Task 16 (M8): the place of judgment is in the registry, but individual
      refusals inside it have no twin and no row — the mutation pass does not see them.
      The list: `act_anon.contents_bytes` (the form of slug/path/ref before the request);
      `act_status._request_event` (the manifest in the history is not parsed —
      `except RequestError`); `act_node.stop_pr_defect` (the fact of the compare files is
      not read → `_unresolved`); `act_node._stop_pr` (the search for the stop-PR and the
      branch on the remote are not read → `_unresolved`); the other `_unresolved` paths for
      unreadable facts in `act_node` (`reopen`: the merge commit of the stop-PR, the history
      after the stop-PR; `_unusable_stop_pr`: the merge commit, reachability;
      `_merge_stop_pr`: the head and the tip of the base); `RealOps.find_pr` — the "newest
      first" order without a twin (point 5 of the table of the integration review of part
      B, 02.11: a wrong choice gives a refusal or "no", not an approval). For each — a
      negative twin with a reason, a `JUDGMENT` row, then
      `tests/act_mutation.py --only <row>`. `LegacyProbe._merged_candidate` (a failure of
      the candidate search → `unavailable:`) is closed by the `ops_failure` row (I-3, 02.11).
- [ ] Act status reads over the product's locally held base → a fresh snapshot: the S4/S8 provider, `read_dag_state`, the no-op `_propose` and `_require_upstream_ready` read the clone's `state.base_ref`, not `fresh_base`; `_pr_head` fetches the missing objects into the product clone; `_binding_refusal` (`fetch_branch(op["branch"])`) has no fallback to `refs/pull/{pr}/head` @owner:github:andrei-shtanakov @id:act-status-local-base-reads @epic:eco.dark-factory @trigger:"живой случай: остановка, увиденная с опозданием, либо `_unresolved` на смёрженном candidate, чья ветка удалена"
      Integration review of part B (02.11; M-1, M-7, m-9; acceptable debt): every event is
      reconciled with the forge (`pr_for_merge`, the steward delivery, `merge_commit`), so
      the local base can only lag behind a stop, but cannot create an approval; S8 does
      `checkout_and_pull` before the gate, the early exits are closed by `noop_refusal` on a
      fresh snapshot. Objects in the clone are content-addressed, the head is reconciled by
      the forge SHA. m-9: after the auto-delete of the branch, if the head is only on the
      remote (a human pushed more and merged it themselves), `direct_blobs`/`_head_hashes`
      give `_unresolved` on every call — the same fallback as in `_pr_head` is needed.
- [ ] `MERGE_APP_*` only for the candidate delivery: `RealOps.merge` drops the App-mode variables unless the caller has explicitly enabled it (only `act_node._open`) @owner:github:andrei-shtanakov @id:act-merge-app-env-scope @epic:eco.dark-factory @trigger:"до живой приёмки M3 (approval-act-acceptance-m3) либо первый App-режим на хосте"
      Integration review of part B (02.11; m-1, point 9b): the variables set for the
      candidate delivery are inherited by all the other `ops.merge` of the same process
      (finalize, stop-PR, `accept-pr`, S7) — `merge-pr.sh` answers `die 2` "App mode is only
      for candidate", `_try_agent_merge` repeats the transient code three times.
      Fail-closed, the way out is a call without the variables.
- [ ] Finalize and stop-PR `review/v1` are prose for the review router: `workstreams/*/approvals/*` into `PROSE` (`contracts/review-scope/v1/prose-paths.env`, authority-root) or accept the spend and fix the text of `_missing_approving_review` @owner:github:andrei-shtanakov @id:act-review-scope-approvals-prose @epic:eco.dark-factory @trigger:"решение владельца; первый finalize/stop-PR review/v1 под платным ревью"
      Integration review of part B (02.11, m-4): `workstreams/*/approvals/*.yaml` is not
      prose now, `review-pr.sh` calls the model instead of the scope attestation, while the
      refusal text promises a prose-only attestation. An edit of `PROSE` is authority-root,
      a human merges it.
- [ ] The mirror of the candidate PR body does not bury the request terminally: a mismatch of the `act:`/`policy-activation:` lines is `_unresolved` with a re-render of the body, or describe it explicitly in the runbook @owner:github:andrei-shtanakov @id:act-pr-body-mirror-terminal @epic:eco.dark-factory @trigger:"первая правка тела candidate review/v1 человеком (цитата, редактура) после approve"
      Integration review of part B (02.11, m-5): `act_node` (`mirror_mismatch` →
      `_invalidate`) invalidates the request even after the approve; the spec requires a
      refusal, but not necessarily a terminal one.
- [ ] The `review/v1` history event is bound to the form of the candidate branch: the delivery PR must have `candidate_identity(head_ref) == (ws_id, request_id)` @owner:github:andrei-shtanakov @id:act-history-event-candidate-form @epic:eco.dark-factory @trigger:"правка `act_status._request_event` или смёрженный не-candidate PR с манифестом в истории продукта"
      Integration review of part B (02.11, m-6, defense-in-depth): any merged PR whose merge
      commit added the manifest is counted; a human's approve on an unrelated PR with the
      manifest, hashes and pins would approve the nodes. The act is there in that case
      (D1), but §9.1 point 0a speaks of a "candidate commit".
- [ ] A multi-node successor in the failure window: the refusal text of `_continue_successor` names the way out — finish the successor, then `--approve-node <skipped node>` will open a new request @owner:github:andrei-shtanakov @id:act-repropose-multinode-gap @epic:eco.dark-factory @trigger:"правка `act_node._continue_successor` либо живой тупик преемника"
      Integration review of part B (02.11; m-8, point 6 of the table; acceptable debt): the
      refusal is named ("resolve manually"), a working way out exists, but the text does
      not name it.
- [ ] A change of the pinned `uv`, of the profile's Python or of the pin of a `core` member: re-measure what is pinned to the previous value @owner:github:andrei-shtanakov @id:df-installer-pin-drift @epic:eco.dark-factory @trigger:"смена UV_PINNED_VERSION, Python профиля или пина члена core в манифесте"
      `uv`: the measurement `UV_PROJECT_KEYS_<version>` (addendum A1/A2 of the preflight
      check of Task 7a) and the table of how the root path is recorded in
      `tests/df/fixtures/locks/SOURCES.md`, rename the constant for the new version,
      re-capture the references. `uv` or the profile's Python — measure
      `TCLTK_REMOVED_<Python version>` (spec §3.4) anew on both keys. The pin of a `core`
      member is a new manifest commit: raise `CORE_MANIFEST` in `tests/df/root_world.py`
      (`core_profile()` will resolve the new pins itself) and run `df-stage1` — the
      inventory of native artifacts (Task 14-B) and the live installation before installing
      on hosts: the decision on rule (c) was taken only for the measured inputs.
- [x] A fixture-order defect in `tests/df`: `test_publisher_merge`, `test_harness_trust` and `test_publisher_main` in one pytest invocation give `fixture 'world' not found` @owner:github:andrei-shtanakov @id:df-tests-world-fixture-order @epic:eco.dark-factory @trigger:"следующая правка фикстур `tests/df` либо повтор ошибки в CI"
      It existed before stage 2b (ledger 2b, rows 31 and 69); separately the modules are
      green. The final review of 2b (04.11) did not reproduce the defect when running
      `test_publisher_merge` and `test_publisher_main` together — a run of all three is
      needed and an analysis of which `world` fixture gets lost (the name coincides in
      several worlds of `tests/df`).
      Closed 04.11: the name `world` has nothing to do with it. In pytest 9 the conftest
      fixtures are bound to the `Package` node that collected it first; the arguments
      `tests/df/a.py tests/b.py tests/df/c.py` enter `tests/df` a second time, as a new
      node, and `c.py` loses all the fixtures of `tests/df/conftest.py` (reproduced by any
      file of `tests/` between two files of `tests/df`). The fix — `pytest_sessionstart` in
      `tests/conftest.py` sorts the arguments by path; the regression test is
      `tests/test_arg_order.py`.
- [x] The stop merge on a pinned release: move the devtools pin of the `core` member in the umbrella manifest off the legacy `335188f` to a commit with `governance/act_precheck.py`, then raise `CORE_MANIFEST` in `tests/df/root_world.py` and run `df-stage1` @owner:github:andrei-shtanakov @id:df-core-repin-precheck @epic:eco.dark-factory — PR #691; the umbrella pin: ai-orchestrators-workspace#54 is merged by the merge commit `fe80aa9` (parents `080f15e`, `be2c76f`; the tree of `fe80aa9` matches `be2c76f`), `CORE_MANIFEST` = `be2c76f` (on `main`), devtools `291cb30`; `df-stage1` 41807376276 is green on both OSes (live installation — level 1, 11/11 `ok`; rule (c) — 0 problems); the stop merge on a pinned release is not proven live — goes into the acceptance of stage 3a
      The final review of 2b (04.11, minor 6; ledger row 70): the live rows of `core`
      install devtools `335188f` — a release without the precheck; the publisher of such a
      release does not execute the stop merge (`precheck serve` refuses by name, `doctor` —
      `publisher.precheck` "broken"). Re-pinning the manifest is a PR in the umbrella repo
      (not this file); here — raising `CORE_MANIFEST` and running `df-stage1` in the order
      of `df-installer-pin-drift`.
- [ ] The publisher reconciles the `admin_digest` of the precheck verdict with its own expected one (`snapshot.entry.admin_digest`): a mismatch is `precheck_failed: binding_mismatch` @owner:github:andrei-shtanakov @id:df-precheck-admin-digest-crosscheck @epic:eco.dark-factory @trigger:"этап 3 спеки B либо протокол предпроверки v2"
      The final review of 2b (04.11, minor 4): `df/publisher/precheck.py` checks the
      `admin_digest` of the verdict only by form. If another release is activated between
      the start of the publisher and the launch of `df-precheck`, the verdict will give a
      different tree; now this is visible only in the evidence
      (`publisher_release.digest` versus `precheck.admin_digest`).
      Requirement 3 of stage 2b does not require this; the reconciliation is cheap and
      fail-closed.
- [ ] The precheck's `git` — by the approved absolute path, not from `PATH`: `governance/act_history_snapshot.py` runs `"git"` with `PATH=/usr/bin:/bin` @owner:github:andrei-shtanakov @id:df-precheck-git-approved-path @epic:eco.dark-factory @trigger:"расширение политики утверждённых CLI сверх `/usr/bin/git` либо правка `act_history_snapshot._git`"
      The final review of 2b (04.11, minor 8): now it coincides with the approved
      `install.toml` (only `/usr/bin/git` is supported, README "Approved CLIs"), but the
      link is implicit and has no test. In `df/` there is no constant of the approved `git`
      path (`approved_cli["git"]` is a value of `install.toml`), so the path has to be
      passed to the checker from the configuration (the request or the environment of
      `precheck serve`) and pinned by a test.

## dfl — the interview as a conversation (devtools#748)

- [x] `lite/interview_probe.py` → a public command for viewing a discovery session instead of importing the internal API (`effective_entries`, `entry_holders`, `readiness`, the private `_answered_coverage_keys`, `FRAMES`) — done in #763 (`discovery show`, discovery PR #72; the probe is removed) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:dfl-interview-probe-public-api
- [ ] a short question set of the customer frame for a feature (devtools#816) @blocked_by:todo://discovery/customer-frame-short-set @owner:github:andrei-shtanakov @id:customer-frame-short-set-wait

## Re-vendor of the discovery contract v1.3 (inbox devtools#773)

- [x] Re-vendor of discovery-toolkit @ `c09b124` (brief contract v1.3, `gate_check.py` GC-18…GC-21) into `governance/discovery_contract/` + the customer's fixture briefs for v1.3 (Translation table, `**Category**` on NFRs, `owns:`) @owner:github:andrei-shtanakov @id:revendor-discovery-contract-v1.3
  Unblocked by discovery#74 (discovery @ `d76c3b1`, 15.11). The signed fixtures
  `tests/fixtures/discovery_approval/` are re-signed with the vendored `self_hash` (the
  algorithm of discovery @ `94c88cc` did not change). The repair of GC-18…GC-21 in the
  dialogue now exists (`lite/gate_repair_v13.py`, with a terminal and without one;
  devtools#813): the interviewer of the customer frame v1.3 collects the translation
  table, the categories and the owners, and what is missing is gathered by questions after
  the interview; unrepaired findings are visible to the human in the stop reason
  (`stop_findings`).
- [x] Repair of GC-18…GC-21 in the dialogue after the interview (`lite/gate_repair.py`), if the live enterprise run stops on them — done in #813 (`lite/gate_repair_v13.py`: with a terminal and without one, `dfl reply`) @owner:github:andrei-shtanakov @id:gate-repair-customer-v1.3
- [x] Re-vendor of `contracts/discovery-approval/v1/gate_check.py` to discovery @ `9b6d8f8` (the plan had `0b0108d`; the bytes are the same) (sha256 `6f0df20eb53b0b77…`, matches `governance/discovery_contract/gate_check.py`). Authority-root, a human merges it. Not urgent: only `split_frontmatter` is taken from the copy, and it did not change @owner:github:andrei-shtanakov @id:revendor-discovery-approval-gate-check

## dfl run: continuing a run (devtools#767)

- [x] A repeat of `dfl run` with an open partial integration PR — the project banner («сделано N из M задач», "N of M tasks done") and a stop instead of a new run branch; a closed PR = start over (both tracks, `governance/run_resume.py`) @owner:github:andrei-shtanakov @id:dfl-run-resume-stop
- [ ] Pass the run branch to spec-runner (continuation mode) when spec-runner#678 is released; until then dfl stops (design `docs/superpowers/specs/2026-11-16-dfl-run-resume-design.md` §3.4) @owner:github:andrei-shtanakov @id:dfl-run-resume-pass-branch @blocked_by:todo://spec-runner/integration-pr-resume-branch

## dfl run: manual checks at the end of a run (devtools#771)

- [x] Before «конвейер закончен» ("the pipeline is finished"), a question on every `kind: manual` check (выполнено / не выполнено / с оговоркой — done / not done / with a caveat), one comment in the PR with the code, an issue in the project repo for «не выполнено», a summary in the final line and in `dfl status -v` (both tracks, new runs only; `governance/manual_checks.py`, `lite/manual_ask.py`) @owner:github:andrei-shtanakov @id:dfl-manual-checks
- [ ] The project's requirements ledger after a run: deferred items, operational bugs, issues (devtools#792) @owner:github:andrei-shtanakov @id:dfl-requirements-ledger

## dfl run: visible implementation progress (devtools#765)

- [x] Task event lines (начата / готова / попытка N / не прошла — started / done / attempt N / failed) and a live per-second timer of the current task «N из M» ("N of M") in the `dfl` window; the summary «сделано N из M · время» ("done N of M · time"); without the cost (both tracks; `governance/run_progress.py`) @owner:github:andrei-shtanakov @id:dfl-run-progress
