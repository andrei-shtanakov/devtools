# TODO — devtools (created 2026-07-30)

> Role in the ecosystem: **home of the fleet agent** — consolidates the state of the polyrepo-workspace and
> plans actions. Acts only **indirectly**: via PRs to other repos and
> `tasks.md`-specs for spec-runner. READ-ONLY to neighboring repos — invariant #1 in
> `CLAUDE.md`. Fleet governance checkers live here (`check-plan-fields.py`,
> `check-contract-drift.sh`, `check-agent-id-conformance.py`,
> `check-graph-registry-drift.py`, `inbox.py`) along with `make` targets on top of them.
> Project overview and invariants — `CLAUDE.md`, `README.md`.
>
> The file was created selectively, for two owner-accepted items (below). This is **not** a full
> repo backlog: the rest of the work was neither migrated here nor derived from code — each
> subsequent item requires a separate owner decision.

## Maintenance rules

- From invariant #1 follows a constraint on the **contents** of this file: an item here is
  work on **devtools' own** tooling. Work that the fleet agent intends to send to a neighboring repo is not
  an item of this plan: that is a PR or `inbox`-issue **there** (ADR-ECO-006).
- After a completed task — task-list marker `- [x]` (exactly that, not a bare `[x]`: both
  the parser and `--selftest` recognize an item only as a list element) plus the PR number /
  commit hash.
- A task has become irrelevant — strike through `~~...~~` with a note **why**, do not delete:
  delta-counters read a line's disappearance as "closed".
- Item fields — inline tags `@owner:` / `@blocked_by:` / `@trigger:"…"`, all
  optional: an empty field means "unknown" and that is more honest than an invented value.
- A blocker is written in **canonical** form `@blocked_by:todo://<repo>/<id>` — that is the
  only form that creates an edge in the dependency graph. The `<repo>#<slug>` form is
  transitional: it remains legacy in any spelling (including when `<repo>` is a
  canonical manifest key), carries only `legacy_blocker_ref`, does not receive
  `resolved_target` and does not become an edge. The checker itself lives here, so this
  file does not use the transitional form as an example.
- `@id:<node-id>` — canonical item identifier (ADR-ECO-005 PF-2B): lowercase
  grammar `[a-z0-9][a-z0-9._-]{0,63}`, from which the URI `todo://devtools/<id>` is built.
- **Tags and the item's substance — on the same line as `- [ ]`**: the parser processes an item strictly
  line by line and does not see continuations below. Indented lines under an item are context
  for the human.

---

## CI for own tooling

- [x] Set up CI for this repo: selftest/characterization suite and `make plan-check` in a mode appropriate for this repo @owner:github:andrei-shtanakov @id:ci-selftest-and-plan-check — closed by the PR of this branch; acceptance = green CI on the PR itself
      Resolution of "appropriate mode" (2026-08-06, review of launchd→CI transition):
      DIFFERENT modes prove different things, more than one is needed. (1) PR-CI (.github/
      workflows/ci.yml): pytest (characterization + wrapper + sensor + fixture)
      + `plan-check-selftest` — proves the working condition of the TOOL and
      the plan-fields pin, not the fleet state. Fixture mode — a pytest test on a
      synthetic workspace in a temporary directory (the `.git` directory — a checkout marker
      for discovery — cannot be committed), proves BOTH sides of the detector:
      clean=0 and stale=1 with PF-BLOCKER-STALE. (2) Local `make plan-check` —
      diagnostic of a specific workspace; `WORKSPACE ?=` is parameterized.
      (3) Scheduled fleet check (a clone of the manifest set in an ephemeral
      workspace) — a SEPARATE operation and a separate future item by owner decision,
      not included here. Actions are pinned with full SHAs.
      Rationale: a fleet governance tool must check its own pin and its own
      production path automatically. Otherwise it gates neighbors more strictly than itself.
      Fact as of 2026-07-30: `.github/workflows/` does not exist at all (only
      `CODEOWNERS` is in `.github/`), yet there is something to check — `tests/test_characterization.py`,
      `tests/test_wrapper_smoke.py` and `check-plan-fields.py --selftest`.
      This is not hypothetical: bumping the `plan-fields` pin to 0.7.0 broke the characterization suite
      (5 failed, 2 passed) — the `fleet` family API started accepting `ManifestIndex` where
      tests were passing a bare `set[str]`. The discrepancy was caught only by a manual run
      (fixed in PR #21, `8964aaf` + `55d044f`).
      "Mode appropriate for this repo" — not a caveat, but the substance of the work. `make plan-check`
      is hardcoded to `--root ..` (`Makefile:49`) and reads **the entire** workspace: every
      neighboring repo checked out alongside, plus the umbrella manifest
      `ai-orchestrators-workspace/workspace-manifest.toml`. In a bare CI checkout of only
      `devtools` none of that exists, so a workflow that simply calls
      `make plan-check` cannot work. Designing a fixture-workspace (or
      an equivalent) is the work of this item itself, not a precondition.

## Arch-evidence freshness sensor

- [x] Freshness/drift sensor: upstream-drift of vendored prograph schemas from steward + freshness of conformance-evidence WS-005 @owner:github:andrei-shtanakov @id:arch-evidence-freshness-watch — PR #26; acceptance in context below
      Fulfills the scheduled obligation `todo://steward/arch-evidence-freshness-watch`
      ("outside this repo's CI" — here). Semantics — from the steward item: both vendored
      schemas + the WS-005 manifest/report pair; freshness by `snapshot.indexed_at`, not
      `generated_at`.
      Comparison is by recomputation — prograph does not publish a surface manifest, so
      the surface composition is ours: before recomputation a separate check "upstream added a file
      under an unaccounted name" (lesson two-contract-guarantees / dispatcher#110).
      READ-ONLY (invariant #1): on red — an inbox-issue in steward (ADR-ECO-006)
      with a stable deduplication key `arch-evidence-freshness-watch:<status-class>`,
      so that a daily run does not create new issues; no automatic
      re-vendoring.
      Run result — a durable status file: `host`, `started_at`,
      `completed_at`, `next_expected_at`, resolved pins/manifest, run
      status `clean|drift|stale|unavailable` (`stale` — evidence
      absent/expired, `unavailable` — comparison did not occur),
      sensor version. Two status layers, do not mix: `unknown` is never
      written by the sensor — it is a DERIVED status of the reader. Fail-closed lives with the
      consumer, not in the run fact: the consumer (steward gate / digest)
      reads both `stale`/`unavailable` and an expired or
      missing status file according to `next_expected_at` as unknown — a powered-off laptop
      cannot itself report that launchd did not fire. This way the
      steward semantics "absent/expired ⇒ unknown, not clean" is fulfilled at
      both levels: evidence and the sensor itself.
      Scheduler — launchd on the host machine, EXPLICITLY interim; hybrid with GitHub Actions
      deferred until CI exists for this repo (see `@id:ci-selftest-and-plan-check`).
      Acceptance: two normal scheduled runs + four synthetic cases
      (drift / stale / unavailable / added-under-excluded-name) produce distinct
      statuses; separately checking the read side — an expired status is read
      by the consumer as unknown, not as the last green.
      Acceptance passed 2026-08-06: two normal launchd runs (08-05 and 08-06,
      at 09:40 local time) in launchd.log, both clean; reader clean/exit 0;
      synthetics — 35 tests PR #26. Notable: prograph master moved off the pin
      (8deb730 → efb4a5d), status remained clean — the sensor compares files
      of the contractual surface, not commits (two-contract-guarantees, "files,
      not manifests"). The steward obligation was closed with a reciprocal PR there.

## Enforcement of review stop rule

- [ ] The calling loop enforces the review stop rule mechanically, not by prose: targeted recheck only after a blocking finding, non-gate findings do not open a round, targeted mode `--base <last reviewed head>` @owner:github:andrei-shtanakov @id:review-loop-limit-enforcement @epic:eco.tooling
      Accepted per devtools#256 (`from: steward#170`). Canon — prograph-vault
      `authored/rules/git-workflow.md`, stop rule (vault#135, closed):
      steward — source of the contract, devtools — place of enforcement.
      **Done PR #257:** limit of 1 full + 1 targeted as a barrier in
      `review-pr.sh` (fail-closed, exit 2), count by actual model calls
      (`--dry-run` pays, fingerprint and `--use-verdict` do not),
      charged on a completed verdict, bypass only via
      `--budget-override '<reason>'` with entry in the log and in the header
      of the published verdict; the standard flow switched to one paid call
      (`--write-verdict` → `--use-verdict`).
      **Done PR #259:** (1) "new round only after a blocking finding"
      mechanically — the previous round's verdict code is written to the log, and
      after approve the round does not open (the threshold is counted by
      `apply-threshold.sh`, the agent does not classify findings); (2) targeted
      (3) `CLAUDE.md` refers to the vault canon as SSOT.
      **Targeted recheck (`--targeted`): design corrected at the source and
      completed 2026-09-21** (devtools#260, PR #281). The first draft was
      incorrect, and the owner explicitly revoked the approval: "a head reviewed
      with rejection does not become a trusted base". It was cut from #259 after three review rounds, each producing
      a blocker; all four defects closed on substance, not by patch:
      (1) the base is given ONLY by strict parsing of the marker already in master and
      marked "consumer — #260" — no second, weaker parsing is introduced;
      (2) an empty range fails BEFORE the kit call, otherwise the kit would
      return zero and the wrapper would publish approve on top of a delivered
      request-changes; (3) the no-op fingerprint fix is cured structurally — the base
      became ONE variable `review_base` computed before the fp-block, instead of
      a literal `--base origin/<base>` in two places that had to match by
      agreement; (4) the verdict body names the narrowing.
      Beyond the request — two ancestor guards (object not local / not an ancestor of
      head) with DIFFERENT messages: otherwise the operator cannot distinguish a rewritten
      history from "nothing to compare".
      Tests on the fp-stand, as required. Notable: three of them were
      green before the implementation — an unknown flag also gives code 2 and also does not
      call the kit — so each failure is tied to its own text.
      Mutations: the fp-call back to the full base (the very historical
      no-op), the removed empty-range guard, the removed disclosure — each
      fails exactly its own test.
      **Round 1 of terminal review found two blockers, both valid and both
      closed — they will survive the rework.**
      First: I was checking range emptiness by sha equality — that is a proxy, not
      a property. `git commit --allow-empty` (a common check restart) and
      a "commit + revert" pair give different heads with identical trees,
      and approve would go on top of a delivered request-changes — exactly the
      outcome the guard was supposed to close. Now checked by content
      (`git diff --quiet`).
      The second is deeper: the review scope was classified by the FULL
      range, but the kit received a narrow one. A fix that only touched prose gave
      the wrapper `scope=code`, but the kit "everything filtered" (code 5), which in
      the fp-branch degrades to `die 3` "reviewer did not complete" — a false
      reason. Narrowing the base broke exactly the consistency between the wrapper and
      the kit that `REVIEW_SCOPE_RULES` is passed to the kit in devtools#270 for:
      the rule remained common, but the ranges diverged.
      The classification call moved below the base computation and counts against
      `review_base`.
      **Round 2 stopped the work.** Blocker: narrowing the base moves the kit's trust
      boundary inside the PR — from `merge-base(--base, head)` the kit takes not
      only the diff range, but also the `.gitattributes`-declaration
      `linguist-generated` (declared paths are cut from the diff, the model does not
      see them) and the curated context `.github/codex/review-context.txt`
      (fed to the model as authoritative rules). The last reviewed
      head lies ON the PR branch, so both inputs move inside the reviewed
      code: declare `*.py linguist-generated` in a commit before the reviewed
      head — the narrow diff is entirely "generated", kit returns zero, approve on top of
      delivered request-changes. The kit formulates the principle on its side
      (`local.sh:1125`): "from merge-base only what HAS ALREADY BEEN REVIEWED is read";
      my argument "the previous head was reviewed" does not work — that
      round ended in REJECTION.
      Second blocker: the `scope=prose` branch exits zero before the barrier, so
      `--targeted` after approve would pass without `--budget-override` —
      contrary to the statement I added to `CLAUDE.md` in that same PR. The fifth
      case in the session of "claim wider than what is implemented".
      **Owner decision 2026-09-20:** do not ship, fix the design at the
      source — request steward#181 (split `--base` into diff range and
      `--trusted-base`). Option "repeat the kit's rules in the wrapper" rejected:
      a second definition of the same rules. In the corrected design the budget barrier
      must execute BEFORE any successful exit, including `scope=prose`, and the
      prose attestation must name the checked range and not make
      claims about the whole PR.
      Budget #281 exhausted; a new PR to reset it is not created —
      the next round is opened by the owner with a reason in `--budget-override`.
      **Fix (2026-09-21).** ONLY the diff range is narrowed: the kit gets
      `--trusted-base origin/<base>`, delivered by steward#181 and
      arriving via re-vendor #283. Kit without this flag — failure, not
      narrowing (feature-detected by grep-accept, as with `--fingerprint-only`):
      narrowing on a stale kit is exactly the round 2 blocker.
      The budget barrier is extracted to a function with ONE definition point and in
      targeted mode is called INSIDE the prose branch — which exits zero. But not
      before it: round 3 showed that a barrier before the whole block breaks
      the standard two-phase flow, because above it lie the fingerprint and
      `--use-verdict`, contractually unlimited by budget. Placement is
      pinned from BOTH sides: move it back up — the two-phase flow test goes red,
      remove it from the branch — the "no round after approve" test goes red. For a normal run the place is unchanged — after the fp-block: fingerprint
      and inheritance are free, and the prose branch fires only when
      the entire PR is prose (owner decision 2026-09-21, both sides
      pinned by tests).
      Prose in the narrowed range gives FAILURE, not scope-attestation:
      the attestation asserts "this PR requires no paid review", and under
      narrowing that assertion about the tail would be passed off as an assertion about the
      whole PR. A failure has one meaning, an attestation has two.
      The marker format was not touched (owner decision 2026-09-20): an extra field
      would make a targeted verdict a "miss" for the strict parser, and the stop rule
      would stop seeing it. Distinctness is provided by the flag itself, `review_base` with
      its corresponding fingerprint, and the verdict text.
      Consequence of the rule, noted in `CLAUDE.md`: a new head after approve
      does not by itself open a round — the limit is per PR.
      Changes to `review-pr.sh` — harness path: the agent does not review them from
      the checked tree and does not merge; merge is by human.
      Adjacent debt #258 closed 2026-09-20 (PR of this branch): barrier exit
      code **6** — common for budget exhaustion and stop rule, because
      both failures are resolved by one owner decision and the loop must
      read them identically. Previously both used code 2: S6 posted "tool did not complete"
      to the PR (false reason), and `accept_pr` advised "process the findings and repeat" —
      advice that cannot help, since the log is keyed by `slug#pr` and a new head does not open a round. Five is
      intentionally skipped: that is the kit code "everything filtered as prose", and
      a second meaning for the same digit would reproduce exactly the confusion the
      code split is meant to prevent.
      **Owner decision 2026-09-20: the automated loop does not bypass the budget at all.**
      `Ops.review` receives no flags (`review_fresh` removed 2026-09-30) —
      the barrier exists so that overspending is a human decision with a named
      reason; a loop passing the override itself would be deciding on behalf of the owner.
      The stop is addressed to the human and so formulated — one constant
      `REVIEW_BARRIER_STOP` for both the runner and `accept_pr`, otherwise two texts
      would diverge. The text names BOTH barrier reasons: code 6 comes from two
      independent checks, and stop rule precedes the log lookup,
      meaning it fires even with the budget not exhausted (and on another machine
      the log is empty — it is local). The first draft asserted
      "Budget exhausted" as a fact and reproduced exactly the defect the
      item is fixing, one level up; caught by the terminal review PR.
      The barrier branch precedes `in (2, 3)` and before the reset-branch: an unrecognized code
      would have swept `gate-candidate`/`push`/`ready`, meaning it would force
      replaying the content gate over a barrier unrelated to content.
      This is a separate assertion and is pinned by a separate test.
      Routing is fixed in TWO places — the primary run and fresh after
      auto-rejection: fixing only one would leave the other lying.

## Scheduled fleet plan-check

- [ ] Scheduled fleet plan-check: DAILY run of the real cross-repo checker over a fresh fleet clone @owner:github:andrei-shtanakov @trigger:"after a common scheduled-run status/freshness contract appears in the launchd→CI transition" @id:scheduled-fleet-plan-check @epic:eco.tooling
      Owner decision 2026-08-06. Role ≠ Robin (invariant #2 respected,
      distinction named): Robin EXPLAINS potential stagnation daily
      in prose; plan-check MECHANICALLY verifies the full PF contract and produces
      a reproducible verdict/exit code — observability → enforcement
      evidence. DAILY, not weekly: a weekly window is too large for
      PF-BLOCKER-STALE (a wrong dependency would block work for six
      days); cloning public repos and running is cheap.
      Mechanics: workflow reads workspace-manifest.toml, clones
      the declared set into an ephemeral workspace, runs
      `make plan-check WORKSPACE=$tmp` (parameterization already exists).
      v1 constraints: red Actions run + job summary + artifact, WITHOUT
      automatic cross-repo issues; workflow_dispatch for manual
      run; concurrency cancel-in-progress; independent reader checks
      freshness of the last run and outputs unknown on schedule silence;
      Robin reads this machine verdict, not recomputing PF semantics.
      Trigger intentionally NOT tied to launchd-plist removal: these are different
      obligations; what should be shared is the publication and silence-control method
      (status/freshness contract from the launchd→CI transition), not an
      artificial dependency on plist deletion.
      Trigger FIRED 2026-08-08 (envelope contract + workflow pattern —
      launchd→CI transition completed). Implementation: `clone_fleet.py` (clone
      set by manifest; shared git_dirs are deduplicated; inaccessible
      remote = loud exit 3 — a silently reduced surface would be read
      as clean) + `.github/workflows/fleet-plan-check.yml` (cron 06:20
      UTC, envelope `fleet-plan-check-run/v1`, verdict only by checker exit).
      Live ephemeral smoke on the real manifest: 15 clones,
      0 failed, plan-check 0 err/0 warn. Acceptance before closing:
      dispatch-smoke + synthetic=stale (red run + PF-BLOCKER-STALE in
      log + envelope/artifact) + two normal cron runs; then
      reader-request in robin (extension of pattern robin-runtime#42).

## Status of issue blockers (return leg of ADR-ECO-006)

- [x] Resolve the status of issue-blockers `@blocked_by:<repo>#<number>` via GitHub: a closed/merged target on an open item → PF-BLOCKER-STALE @owner:github:andrei-shtanakov @id:blocker-issue-state-resolution — PR #41; acceptance in context below
      Accepted from inbox-issue devtools#40 (slug matches; initiator —
      prograph-vault, rule cross-repo-waits, PR #72 there). Before this,
      the issue-form was matched only textually by the slug-graph — its STATUS was not
      resolved, and closing the inbox-issue by the recipient did not wake the initiator:
      the return leg of ADR-ECO-006 existed only for todo://-edges.
      Implementation — in the wrapper `check-plan-fields.py` itself, not in the package
      (plan-fields lives in dispatcher, neighbor is read-only): numeric fragment
      of the ref = issue; owner/name — from `repo_url` of the manifest (SSOT, no
      guessing); status — `gh issue view --json state`. Issue-refs removed
      from the legacy slug-graph (exclude) and from the canonical
      PF-LEGACY-AMBIGUOUS noise: the form belongs to the issue-resolver. A live
      smoke showed that gh also resolves PR numbers (state MERGED) — MERGED
      also terminates waiting, stale = everything that is not OPEN.
      Fail-honest (two-contract-guarantees): unavailable resolve — no gh /
      auth / network / repo_url — gives an explicit warning
      [DT-ISSUE-STATE-UNAVAILABLE], not clean. Open issue →
      waiting-by-blocker; closed → ERROR class PF-BLOCKER-STALE +
      movement stale-condition, on par with a todo://-edge.
      Acceptance (synthetics from issue): closed→ERROR, open→waiting-by-blocker,
      unavailable→explicit UNAVAILABLE — tests/test_issue_blockers.py +
      extended `--selftest`; resolver injected, network not used in tests.
      Close devtools#40 after merge — that is the signal to the initiator.

## Plan field grammar

- [x] Normalize `@owner`: typed operational semantics and separate fleet-reporting @owner:github:andrei-shtanakov @id:owner-grammar-semantics — ADR-ECO-005a + plan-fields v2/v0.8.1 + this PR
      Canon distinguishes `github:*`/`github-team:*` (`human-owned`),
      `repo:<manifest-key>` (`repo-owned`), `TBD`, absence, invalid owner and
      unknown repo owner. Governance `owner_role` DEC-007 remains a separate
      plane. Devtools removed the local `STRICT_OWNER`, uses the public
      `plan_fields.parse_owner()` and publishes ownership/movement totals plus
      the full matrix. Trigger/blocker does not change the owner bucket; the matrix sum equals
      the number of open items. Mass assignment of personal handles was not performed:
      an honest `missing + actionable` is preserved for the next triage; known
      legacy values are migrated by separate small PRs after Robin delivery.

- [x] Catch reliance on a deleted entity: an item must not build on what another item in the graph deletes @owner:github:andrei-shtanakov @id:plan-check-deleted-dependency @epic:eco.plan-fields — `todo-context` warning + fleet measurement
      An item must not rely on an entity or path that another item in the same
      graph deletes; the check matches the ITEM LINE AND ITS BODY (what
      `todo_context` returns as `source_line` + `body`), without introducing
      a new tag. Checking only "bodies" of one would not be enough — proven by
      measurement on live input, see below.
      Live input from which the finding was born (review PR #131, round 2):
      `@id:worker-harness-layer` prescribes building an adapter by generalizing
      `scripts/harness/claude-review`, and `@id:review-harness-shim-removal`
      commits to deleting that shim. Both open, both in devtools, and the
      `@blocked_by` graph does not connect them — the contradiction is visible only to a human
      who has read both bodies.
      Two clarifications from review PR #132 on this same item, both by measurement, not
      by reasoning. First: the deleting item does NOT name the path, it says
      "the claude-review shim" by bare name, so the anchor is the path from one
      item, and in the second item the path OR its basename is searched. Second: the sides live
      in DIFFERENT parts of the item —
          worker-harness-layer          in body=True   in line=False
          review-harness-shim-removal   in body=False  in line=True
      meaning the search must be in both the line and the body; a "bodies only" criterion would
      miss the motivating case itself. Basename and line together are noisier, so
      the "relies on" × "deletes" pair remains mandatory, and the threshold is set by measurement.
      Why without a new tag: the entity (`claude-review`) is already named in the body
      of both items, and requiring a third tag from the author would mean
      asking them to manually declare what is already written — exactly the error
      they moved away from in `todo-context` (grammar extension for
      `@spec:` was not needed: coverage came from indented body, 157 of 169
      "rich" items).
      Why not `check-plan-fields` as it is: the `plan-fields` package
      reads an item STRICTLY line by line and does not see continuations by design
      (ADR-ECO-010 D3) — meaning it has no bodies to compare.
      Those are read by `todo_context.read_body`, and this is a devtools-side syntactic
      parse of the same file, returning nothing to the graph or to tags. So
      the check lives on the devtools side on top of `todo_context`, not in the package,
      and the field contract is not changed.
      Task definition (what to determine before implementation): (1) what counts as
      "entity" — start with paths of the form `<dir>/<file>` found in the body,
      as the most verifiable anchor form, but search in the second item by both path and basename
      — otherwise the live case passes undetected; (2) what counts as "deletes" — a verb
      in the body is unreliable, more reliable is intersection: item A names path P, item B
      names P or its basename and its line/body speaks of deletion; (3) noise threshold:
      two items mentioning the same path is normal (that is what any
      collaborative work looks like), only a "relies on" × "deletes" pair should be a finding;
      meanwhile the "relies on" side is NOT yet defined, and the first candidate to fire will
      be this very item — it names both the path and the deletion, describing them. A meta-item
      describing the rule itself is a mandatory negative test for the implementation; (4) severity: this is a warning to the plan author, not a CI gate —
      the contradiction may be intentional (generalize first, then delete), and
      then a way to mark it is needed, like `[waived]` in `salvage_scan`.
      First step — fleet measurement: how many such pairs exist today. If
      there are only a few, the check can remain a `todo-context` report rather than
      a separate checker — that is cheaper and more honest than creating a sensor for one
      case.
      DONE by the first production execute run of `todo_worker` (2026-09-05).
      The measurement answered the item's own first step: across the fleet the pair is EXACTLY ONE —
      `worker-harness-layer` builds on `scripts/harness/claude-review`,
      which `review-harness-shim-removal` commits to deleting. So this is
      a `todo-context` report (the `plan_risks` field in the pack), not a new sensor:
      creating a checker for one case is more expensive and less honest, as the item
      had anticipated.
      Finding form: the "relies on" side and the "deletes" side require a VERB of
      intent, not mere path adjacency — otherwise any item mentioning the file
      would become a pair member; deletion and entity must be on ONE line
      (a local assertion, not two paragraphs); a negation before the
      verb ("do not delete") removes the finding; the meta-item describing the
      rule itself is excluded — otherwise it would be the first to fire; relaxation
      — `[waived]` in the line or body of either side.
      Independently verified by me separate from the agent report: 688 tests, measurement
      reproduced, pack cost 0.6 s. Changes after the run: 5 lines over 88
      characters folded, and two README sections the agent had shortened restored
      (about docs referencing `@id`, and about how `execute_allowed`
      differs from source state).
      Round 1 of review found what both the agent and I missed. BLOCKER: the count of "pairs in
      the fleet" was computed only over cloned repos — a count over WHAT WAS READ,
      presented as a count over the fleet, i.e. the module's own failure mode;
      now the report carries `unread_repos`. Plus: the negation guard fired without
      a word boundary (Russian words "вполне" ["quite"], "в плане" ["in terms of"] end in "не" ["not"] and muted the finding);
      `[waived]` was searched in the entire text, so an item was muted by a CITATION of
      the marker in prose — now only a marker on the item's line; and (Copilot) `read_item`
      was re-reading `TODO.md` on every node — a per-repo cache removed the quadratic
      behavior, pack sped up twofold (0.62 → 0.33 s).
      My own test for waiver exposed another agent defect: the anchor was taken
      ONLY from the body, though the refined criterion (PR #132, round 2) requires
      line AND body. Fixed; measurement after expansion unchanged — still
      exactly one pair.
      Round 2 exposed the main issue: our only pair was found by the word
      "не строится" ["does not build"] fifty lines away from the path — RIGHT ANSWER FOR THE WRONG
      REASON, because the "relies on" side was checked over the entire text without
      locality and without a negation guard, while the "deletes" side had both.
      Now both sides are judged by one function `_states_intent`. And the meta-guard
      was guessing from keywords, tuned to a synthetic test: on the
      actual meta-item of the repo it returned False. Guessing removed,
      the meta-case is muted by the same explicit `[waived]` as an intentional
      contradiction — the author declares, not the heuristic guesses.
      Along the way two defects not in the findings were found: verb forms
      were too narrow ("обобщение" ["generalization"] did not match, `удалён`/`удалим`/`удаляем` ["deleted"/"will delete"/"deleting"] also),
      and a path at the END of a sentence did not match at all — the period was hitting
      the tail prohibition; tail now like `_ID_TAIL`. After all fixes the measurement is the same —
      one pair, but found on the line "Adapter — …, generalizing `claude-review`
      for both sandboxes", i.e. by a genuine assertion.
      Round 3 (approve): the marker accepted only bare `[waived]`, but the home
      convention carries a reason — `[waived: …]`, as in `salvage_scan`; meaning the
      documented escape hatch would not have worked with the repo's own convention.
      Plus: the negation guard judged only the FIRST verb occurrence on a
      line ("не удаляем сейчас, но удалим после" ["we don't delete now, but will delete later"] was lost), and `render` crashed with
      a traceback on a pack with `plan_risks: null` instead of answering.
      Round 4 caught how my own round 3 fix turned against itself: by making
      `render` tolerant of `plan_risks: null`, I started printing "fleet pairs: 0"
      — UNMEASURED as measured and clean, i.e. the very failure mode the module
      was written against. Now "not measured". Plus:
      `fleet_pair_count` was counting triples (relying, deleting, path), overstating the measurement
      the item was created for — now counting item pairs; and the cache covered
      only parsing, while `read_body` was re-reading the file on every node — pack
      cost 0.62 → 0.24 s.

- [x] Tag on a continuation line invisible to the tool: raise PF-ID-MISSING, keep the detector narrow @owner:github:andrei-shtanakov @id:tag-placement-mid-line-blind-spot @epic:eco.plan-fields — PR of this branch
      Acceptance of inbox request prograph-vault (devtools#107, 2026-09-01).
      Found by them: `make plan-check` reported 0 error / 0 warning, yet
      four actionable items had no readable `@id` — the tag was placed AFTER prose
      on a continuation line. Such an item cannot be referenced by `todo://`, cannot be
      set as a blocker, and its disappearance is read by delta-counters as
      "closed". Two tools see different halves and neither surfaces outside:
      `check_tag_placement` looks for a tag OPENING the line (devtools#57,
      impresario incident), and `PF-ID-MISSING` from the package is intentionally hidden
      `check_tag_placement` searches for the tag OPENING the line (devtools#57,
      impresario incident), and `PF-ID-MISSING` from the package is intentionally hidden
      by `_canonical_line` as a coverage note.
      The request left us a fork: extend the detector (cause) or raise
      PF-ID-MISSING (effect). RESOLVED BY MEASUREMENT 2026-09-04, not by taste:
          tag OPENS the continuation line (caught today):  10
          tag AFTER prose on continuation (blind spot):    75
            of which with @id:                            48
          PF-ID-MISSING across the fleet:                  0
      Zero here does not contradict the premise of the request: those four items are already fixed
      on their own side (`dispatcher#228`, `steward#146`), and the request itself notes this —
      "a request about the tool, not about the debt". There is no symptom today, so
      raising the effect does not add noise either (review PR #137).
      That is, "tag in any position" would immediately give 48 false positives — and
      this is exactly the class the detector's docstring warns about ("prose
      legitimately MENTIONS tags all the time"): item bodies reference
      others' `@id` constantly, including my own. And the effect is caught
      cleanly: PF-ID-MISSING is 0 today, so raising it to the report will not
      add a single line of noise.
      To do: (1) remove `PF-ID-MISSING` from the `_canonical_line` suppressor and
      route it to the policy output; (2) enrich the finding with a CAUSE locator —
      when an item without `@id` has the tag found on its continuation line, name the
      line number: the detector stays narrow, but the message answers "why";
      (3) tests: item without `@id` with tag on continuation → finding with locator;
      item WITH `@id` whose body mentions others' `@id` → silence (anti-regression for
      those 48).
      DONE: `PF-ID-MISSING` is output as warning (not error — severity chosen
      conservatively: finding is new, and the fleet check is not a PR gate), cause locator
      added as a separate function `stray_tag_line`, which is NOT a detector — it
      only enriches an already-triggered finding, so 48 live mentions
      are silent. Verified: fleet was 0 error / 0 warning, synthetic item
      without `@id` gives "has no @id (line 3); stray tag on continuation line 4".
      Locator is pinned by mutation — removing its call fails the test. Review PR #138
      fixed two rough edges: the message was in Russian, whereas all findings
      in this file are in English (Copilot), and the locator matched the tag without a boundary —
      a backtick-quoted citation was declared a drifted tag, even though item bodies cite
      others' `@id` constantly.
- [x] Validation of `[tools.*]` pins in check-release-drift @owner:github:andrei-shtanakov @id:release-drift-tools-pins @epic:eco.plan-fields — both halves: PR #139 (home copy) + ws#31 (umbrella gate)
      Acceptance of inbox request prograph-vault (devtools#105, 2026-09-01) — they asked
      for EXACTLY an item with `@id`, not a deadline or implementation.
      Fact verified: `check-release-drift.py:190-191` only iterates over `cores` and
      `apps`, while the umbrella manifest has 5 `[tools.*]` sections (devtools,
      ecosystem-kb, robin-toolkit, spec-runner-vscode, kapelle). Their pins are not
      checked by anyone, and this is unnoticed because the detector does not
      reach that section.
      Why they need this: `todo://prograph-vault/adr-eco-004-deferred` awaits batch-2;
      §6 is expressed as an edge, but there was nothing to express §5 with — the gate lives in the umbrella, and
      `todo://ai-orchestrators-workspace/…` does not resolve (umbrella is not a manifest
      record, PF-BLOCKER-REPO-UNKNOWN response). So §5 is held by
      `@trigger`, which wakes no one. With this `@id` they will place a real
      edge `@blocked_by:todo://devtools/release-drift-tools-pins`.
      That is, the value of this item is not only pin validation, but also that it
      turns a label into a channel.
      As a separate consequence, the request notes: the tool copy in the umbrella
      (`ai-orchestrators-workspace/ci/check-release-drift.py:188-189`) has already
      diverged by md5 from the home copy. Synchronize or declare one
      derivative — our decision, unrelated to this request, but impossible to ignore:
      fixing pins in one of two copies means fixing them halfway.
      DONE in the home copy. Measurement resolved this too: bare inclusion of the section
      would give 4 new warnings, and NOT ONE is about a pin — all
      `no_pyproject_version` for components that are not Python packages
      (kapelle — Elixir, spec-runner-vscode — TypeScript, robin-toolkit — "no
      pyproject", ecosystem-kb — an Obsidian vault; all of this is recorded in the
      manifest itself). A component with `publish=none` has no release version to
      diverge from, so it gets `info`, not `warn`; for a publishable one —
      still `warn` (anti-regression by test). The downgrade criterion is intentionally narrow —
      `tools` section AND physical absence of the file: the first version
      attached it to `publish != "pypi"`, and that marks ALL 15 apps, meaning
      real Python packages were silently losing the warning. Latently: today all
      apps have pyproject in place, so the run showed nothing — caught by
      review PR #139, as a blocker. Run result: `error=1
      warn=3` — exactly as before the fix — plus `info=4`. Pins of five tools
      are now checked: schema, `install=git-sha` without `sha` → error,
      tag/lock consistency.
      LEFT UNDONE (dropped ws#31, 2026-09-05): the copy in the umbrella
      (`ai-orchestrators-workspace/ci/check-release-drift.py`) runs in the
      required gate `drift`, and the umbrella is a separate repo
      (`git@github.com:andrei-shtanakov/ai-orchestrators-workspace.git`), we
      cannot edit its files. Until the copy is updated, the gate still
      does not see the section. The copy divergence the request warned about
      was verified and turned out to be documented and singular — the default manifest
      path under the umbrella layout ("this is the only divergence from devtools
      master"), the logic did not drift. The cross-repo request to the umbrella was NOT filed:
      owner's decision.
      CLOSED 2026-09-05: second half delivered (ws#31, owner merge).
      The cross-repo fix was initiated by the owner — without it it would have stayed hanging
      in TODO and been forgotten. The `drift` gate now catches a bad tool
      pin, and this is proven, not asserted: on a manifest with `sha` removed
      from robin-toolkit the old copy returned code 0, the new one returns 2; on the real one —
      0 (`error=0 warn=0`).
      At the same time, the stale assertion "release-drift does not read this section"
      was removed, which had been sitting in THREE layers: `ci/README.md`, the section header of the manifest, and
      inline comments on the entries. Each review round uncovered the next
      layer; grep confirmed no occurrences remain.
      The umbrella was merged by the owner: `ai-prosto` has read-only access there, and
      a merge from the main account would have recorded agent work as human,
      zeroing out `merged_by` — the observable audit differentiator.

## Gate Check 2 on dev-mirror of agents-catalog

- [x] Decide the fate of Check 2 on `_cowork_output/contracts/agents-catalog.toml` — a mirror without a repo owner @owner:github:andrei-shtanakov @id:check2-cowork-mirror-gate — PR #37, option (b)
      Owner's decision 2026-08-07: **option (b)** — Check 2 narrowed to
      `arbiter/config/agents-catalog.toml`. Rationale: the mirror lives outside
      the atp-platform repository, so its release step cannot own a file in
      another workspace's area reliably and atomically — option (a) would create a fictitious
      owner and restore the same "red with no addressee".
      Final contract: only the vendored copy belonging to arbiter is gated;
      `_cowork_output/contracts/` remains a communication snapshot WITHOUT freshness guarantee;
      its drift no longer fails conformance. A stale copy can be
      updated separately — that is no longer a condition for a green check.
      Filed per owner's decision 2026-08-07 (tracking rule: each item is
      a separate decision). This item is about OUR tool — `check-agent-id-conformance.py`,
      not about editing a neighboring repo.
      Fact as of 2026-08-07: checker is red on `[2] workspace-mirror (contracts/)
      drifted from SSOT`, and this is a CORRECT trigger. The mirror has fallen behind: SSOT
      `atp-platform/method/agents-catalog.toml` updated 2026-07-16
      (atp-platform#253), copy in `_cowork_output/` — 2026-07-14. Divergence is
      substantive, not cosmetic: `opencode` in SSOT is already `routable = true`
      (PROMOTED 2026-07-03, gate 003a D4, rank 0.915), in the mirror still `false` with
      comment "flip only after crossover" — meaning the mirror shows
      a lifted restriction as still active.
      Re-vendoring removes the red once, but not the problem. Per ADR-ECO-003b
      (line 111) `_cowork_output/contracts/` is "a dev mirror, NOT the source";
      lives in the root repo, where there is no PR flow, and belongs to no one. This means
      it will fall behind again on the next catalog update, and Check 2 will turn red
      cyclically — the signal loses value, and a devalued gate is worse than no gate.
      Fork: (a) assign re-vendoring of the mirror to the catalog's release step on
      the atp-platform side — the artifact gets an owner, the gate is meaningful;
      (b) remove the dev-mirror from Check 2, check only `arbiter/config/`, which
      has an owner — the mirror remains a communication artifact without
      a gate. Option (b) narrows Check 2 to one copy: this is a conscious loss of
      coverage, not a simplification.
      Acceptance: Check 2 either gates an artifact with a named owner and update procedure,
      or stops gating it — but does not remain in the state
      of "red with no addressee".
      Acceptance passed: `check-agent-id-conformance.py` gives exit 0, all five
      checks are green, `[2] vendored copies match SSOT byte-for-byte (arbiter)`.
      The narrowing masked nothing: the arbiter copy matches SSOT
      byte-for-byte — the red was exclusively from the mirror drift.

## SSOT-fixtures for catalog conformance (PP-103 acceptance (b))

- [x] SSOT set of catalog conformance fixtures for three loaders (Maestro / ATP / arbiter) under a single owner path @owner:github:andrei-shtanakov @id:catalog-conformance-single-owner — PR #44 (set, merge 2a5c154) + PR #45 (waiting) + PR #46 (closure); acceptance in context below
      Accepted from inbox-issue devtools#43 (initiator — impresario, PP-103
      acceptance (b), slug matches). Formalizes the already-recorded owner:
      arbiter tagged its item `@owner:repo:devtools`
      (`@id:catalog-conformance-fixtures`); Maestro shared-PyPI-lib
      (`@id:catalog-loader-shared-lib`) remains a separate option and is
      not blocked by this path.
      Implementation: `contracts/catalog-conformance-fixtures/v1/` — fixtures
      (valid / invalid V1–V5 / warn V6–V7 / parse-error), machine-readable
      `expectations.toml` (+ pathres scenarios for `$ATP_CATALOG` layer per
      ADR-ECO-003b D2), `manifest.json` (sha256 + tree_sha256 — pin surface
      for copy-integrity consumers), README with class semantics and
      documented loader divergences as of 2026-08-17.
      Owner-side QA: `check-catalog-fixtures.py --check` — stdlib
      reference validator V1–V7 runs each expectation locally;
      tests/test_catalog_fixtures.py proves the checker's non-vacuousness.
      Intentionally outside v1: XDG layers (before maestro xdg-catalog-path),
      negative case one-vendor-per-model (Maestro
      models-duplicate-vendor-detection), alias/precedence (shared-lib).
      Readiness conditions (from issue): (1) set published with version/pin —
      PR #44, merge 2a5c154 (2026-08-17); (2) three suites green on the same
      set — wiring-issues maestro#188 / atp-platform#292 / arbiter#74
      (slug catalog-conformance-wiring) closed COMPLETED 2026-08-18:
      maestro PR #189, atp-platform PR #293, arbiter PR #75 — all merged with
      green CI, vendored copies with PIN at 2a5c154 + manifest.json
      verified on master of all three; (3) fail-closed is observable — owner-side
      tests/test_catalog_fixtures.py; arbiter additionally verified cases
      with mutations (toggling V1–V7 off one by one reds exactly that case).
      Acceptance bonus: the set immediately found a real divergence — mandatory
      `harnesses.*.shim` in arbiter's schema (not part of V1–V7; became Option,
      arbiter#74). The reverse arm also demonstrated itself: closing the three
      wiring-issues gave here exactly 3×PF-BLOCKER-STALE — "wait delivered",
      tags removed by this PR. devtools#43 closed as signal to the initiator (ADR-ECO-006).

- [x] Additive extension of v1: cases for empty harnesses plane and V7-only-kind @owner:github:andrei-shtanakov @id:catalog-conformance-v1-gaps — PR #48 (cases, merge 2533ff7) + PR #49 (waiting) + PR of this item (closure); devtools#47 closed
      Accepted from inbox-issue devtools#47 (initiator — maestro, from their
      wiring review maestro#189; slug matches). Two forks where v1 made no
      decision and loaders could diverge silently.
      Canon decisions (rationale — set README, section "Boundary
      Decisions"): (1) empty `[harnesses]` plane with non-empty `[[agents]]`
      → V1 fail-closed (matches the actual behavior of ATP and arbiter;
      the V1 formulation leaves nothing declared for an empty table;
      `harnesses` is optional — a scaffolding header is not needed); empty plane
      without agents is valid. (2) V7 gets a kind-only fixture: the old one
      varies status+kind simultaneously and pydantic loaders pass it via schema
      on status, without checking kind.
      Fixtures: invalid/v1-empty-harnesses.toml, warn/v7-unknown-kind.toml;
      manifest regenerated (14 files); canon pinned by regression test
      test_empty_harnesses_plane_is_fail_closed. Maestro declared both
      fixtures red on their side in advance — this is the set's intended mode.
      Acceptance (from issue): cases in v1 + manifest — DONE: PR #48,
      merge 2533ff7 (2026-08-18); consumers update pin with a deliberate
      PR and show new negative cases as red when accepting —
      waiting = @blocked_by tags above: pin-bump issues maestro#192 /
      atp-platform#294 / arbiter#76 (slug for all
      catalog-conformance-pin-bump-v1-gaps, pin 2533ff7) filed
      2026-08-18. Closed neighbor issue will give PF-BLOCKER-STALE — check
      their suite and remove the tag; after all three close this item and devtools#47.
      arbiter#76 ACCEPTED 2026-08-18 (PF-BLOCKER-STALE triggered, tag removed):
      PR #77 merged 84114ef, CI green, PIN on master = 2533ff7, both new
      cases verified by mutation, loader was not changed.
      maestro#192 and atp-platform#294 ACCEPTED 2026-08-18 (second
      PF-BLOCKER-STALE ×2, tags removed): maestro PR #193 merged 0285bcd —
      chose to FIX both forks, not remain red (empty plane →
      V1 by "key declared"; kind — against interim HARNESS_KINDS until
      vocabulary.toml); atp-platform PR #295 merged 6509727 — V7-kind became
      CatalogWarning. PIN in both is 2533ff7; maestro CI fully green,
      atp had a couple of integration jobs still running at the time of verification
      (rest green). All three suites on the pinned set
      with no known divergences, except maestro missing-file (intentional,
      documented in README). devtools#47 closed as signal to the initiator.

- [x] README of the set: divergences section — stamps "date + observed commit", update stale ATP and Maestro status @owner:github:andrei-shtanakov @id:catalog-conformance-readme-atp-divergences-stale — PR #52 (merge 2f39946); devtools#50 closed

- [x] Machine-readable dictionary of ADR-ECO-003 enums in the set (vocabulary.toml) @owner:github:andrei-shtanakov @id:catalog-enum-vocabulary-machine-readable — PR #54 (merge 070acdc); devtools#51 and devtools#47 closed

## Blind spots in plan-check (umbrella measurement 2026-08-18)

- [x] Legacy-slug blocker on an @id'd item: closed target was silent — make it a finding @owner:github:andrei-shtanakov @id:legacy-blocker-stale-silent — PR #59 (merge 7245b4b); devtools#56 closed, maestro notified (maestro#196)
      Accepted from inbox devtools#56 (umbrella session; slug matches). Cause
      found in the division of labor between two pipelines: the batch legacy graph
      intentionally skips @id sources ("their refs are the canonical pipeline's business"),
      while the canonical does not build an edge from a legacy-form edge — the quadrant
      "@id-source × legacy-ref × closed target" was checked by no one,
      contrary to the wrapper's docstring. Fix on the wrapper side (precedent
      devtools#41): check_id_source_legacy_stale, stale-only (other
      outcomes already given by canonical PF-LEGACY-AMBIGUOUS nudge), severity
      warning — same as all legacy findings (owner's decision: NOT error,
      a form without stable identity pushes migration to @id, doesn't fail
      the build). The slug matcher is reused from the package (_slug_hits_item),
      so the semantics "slug names item" does not drift.
      Acceptance (from issue): two-sided synthetic (target closed → finding,
      open → no finding) — tests/test_plan_check_detectors.py + selftest;
      docstring is now honest, cross-repo-waits does not need touching.
      Live run immediately gave two real triggers: maestro:131,132
      await `arbiter#R-07`, which arbiter completed long ago — exactly the class
      of silently stale waits the issue described.

- [x] Detector for tag not on checkbox line + broken @trigger @owner:github:andrei-shtanakov @id:plan-tag-on-continuation-line — PR #59 (merge 7245b4b); devtools#57 closed, findings to neighbors: disputatio#21, kapelle#29
      Accepted from inbox devtools#57 (impresario incident: two delivered
      PP-103 waits were invisible to all machinery, the devtools#41 resolver
      received zero inputs despite honest "0 errors"). Fix:
      check_tag_placement — warning DT-TAG-ON-CONTINUATION for a continuation
      line STARTING with one of the four tags (prose mentions are not flagged —
      otherwise noise across half the fleet); a broken tag
      `@trigger:"…"` without a closing quote on the checkbox line — its own
      finding DT-TRIGGER-UNTERMINATED. Live run immediately found 5
      real invisible @id (disputatio ×3, kapelle ×2) and two
      false-positive prose continuations in our own TODO.md (re-read with
      backticks in this same PR — including the continuation in this item's text).
      Acceptance (from issue): synthetic tag-on-continuation/tag-on-checkbox,
      all four tags, broken trigger — covered by tests + selftest.

- [x] False PF-LEGACY-AMBIGUOUS on a closed item with an issue-form blocker @owner:github:andrei-shtanakov @id:blocker-issue-form-on-closed-item — PR #59 (merge 7245b4b); devtools#58 closed
      Accepted from inbox devtools#58. Diagnosis from issue confirmed: exclusions
      for the slug matcher were built from collect_issue_refs (only open
      items — correct for resolution), closed items fell out and their
      numeric ref was read as a legacy-slug. Fix: issue_ref_exclusions
      scans ALL items (fleet convention stores @blocked_by on [x] as
      origin ledger — the tool must not push for cleaning the ledger);
      state resolution still only for open items. A real
      slug-ref (non-numeric) on a closed item still gives
      PF-LEGACY-AMBIGUOUS. Acceptance (from issue): three sides covered by
      tests/test_plan_check_detectors.py + selftest; fleet after fix —
      0 errors (warnings — only real findings of the new detector #57).
      Accepted from inbox-issue devtools#51 (initiator — maestro, from their pin-bump
      work; slug matches — maestro already waiting via tag
      `@blocked_by:devtools#catalog-enum-vocabulary-machine-readable`).
      Problem: the status/kind vocabulary existed only as prose (inline
      comment in ADR-ECO-003 + set README), three loaders copy manually —
      risk #1 of ADR-ECO-003b at the vocabulary level;
      a missing value is unobservable (v7-cases catch only extra ones).
      Implementation: vocabulary.toml in v1 (derived from ADR, source in
      comment; in pin surface manifest — 16 files); reference
      validator reads the file instead of constants (no second copy in devtools
      anymore); valid/vocabulary-roundtrip.toml uses every
      vocabulary value — a missing value reds a valid-case, extras caught by
      v7-*; together the set is observable as exact. Additivity:
      adding a value — v1, removing/renaming — v2 (in README).
      Acceptance (from issue): vocabulary in v1 + in manifest + consumer can
      replace a hand-written constant with a read of the vendored file — close with
      the PR merge; devtools#51 close at the same time (this is a signal for maestro to delete
      their interim HARNESS_KINDS/MODEL_STATUSES — they have their own item with the same
      slug). No separate pin-bump issues to file: open maestro#192
      and atp-platform#294 will naturally pick up the fresh pin.
      Accepted from inbox-issue devtools#50 (initiator — atp-platform, from their
      pin-bump work; slug matches). The section cached a third-party status without
      statement timestamps and went stale silently overnight: ATP implemented V1–V6 in
      wiring #293 (verified at atp-platform@6678f3e), Maestro — V1–V6 in
      wiring #189 (verified at maestro@b244e89); both entries dated 2026-08-17
      became false. Accepted the initiator's proposal: each assertion
      carries an observation date + consumer commit; the section is explicitly declared
      an observational snapshot (contract — expectations.toml only),
      going stale = documentation defect, welcome inbox-issue.
      README is part of the pin surface: manifest regenerated.
      Nothing is blocked (ATP suite is green at 2533ff7) — close with PR
      merge; devtools#50 close at the same time.

## Catch-up wave re-vendor of review-kit prompt

- [x] Catch-up wave re-vendor of kit prompt — test weakening lens (steward#129): prompt → 22 repos, caller-yml → 6 @owner:github:andrei-shtanakov @id:review-kit-prompt-lens-wave — PR #70 (acceptance + own copy) + 21 neighbor PRs, all merged 2026-08-28; devtools#69 closed
      Accepted from inbox-issue devtools#69 (initiator — steward, slug matches;
      counter-wait — steward#130). Wave 2026-08-27 distributed kit
      @ e4c43cc BEFORE merging steward#129; the standard drift watch doesn't catch the gap —
      checks only 6 PIN files, prompt and caller-yml are outside the list by
      design. Wave source: steward @ ee6d85a (master, 2026-08-28).
      Content: test weakening lens in §4 of the prompt (removed assertion /
      skip on a live test / narrowed parametrization / disabled check in
      config without an equivalent replacement = minimum major; scope — protected
      behavior remains in the tree; line:0 for clean deletion; loss of
      coverage of live behavior as the definition of major) + in caller-yml the
      steward#124 argument "timeout-minutes ceiling ≠ guarantee under Actions failure"
      (comment only). PIN and schema NOT touched: scripts/schema did not change between
      e4c43cc and ee6d85a (decision "not to expand PIN composition" —
      owned by steward, not the wave).
      Wave PRs (22): deployer#46, atp-platform-testing#2,
      discovery-toolkit#9, discovery#26, disputatio#46, github-checker#28,
      impresario#41, libretto#33, proctor#57, prograph-vault#107,
      prograph#39, research-bench#28, robin-runtime#57, robin-toolkit#8,
      spec-runner-vscode#31; with caller-yml: arbiter#95, atp-platform#310,
      dispatcher#212, kapelle#40, maestro#230, spec-runner#323; devtools —
      PR of this branch.
      Acceptance (from issue): after merges, vendored prompt copies byte-match
      steward HEAD (sha256 27792de2…); close item and devtools#69 after
      wave lands on default branches.
      Acceptance PASSED 2026-08-28: all 22 PRs merged; verification against
      origin/<default> of all 22 repos — prompt 22/22 and caller-yml 6/6
      byte-match steward HEAD (steward origin/master = ee6d85a,
      did not drift). Wave branches deleted on origin, local clones updated
      ff-only (prograph-vault master — known waived divergence,
      not touched; arbiter left on its working branch, fetch only).
      Known red checks NOT from the wave: review/report for 6 caller-repos —
      empty OpenAI balance; impresario governance/gate — pre-existing.

## Fleet salvage scan

- [x] Fleet salvage scan: orphan worktrees / branches without PR / unpushed default / stale locks @owner:github:andrei-shtanakov @id:fleet-salvage-scan — PR #68; devtools#67 close after merge
      Accepted from inbox-issue devtools#67 (initiator — ecosystem-kb,
      harvesting wave #2; slug matches). Deterministic read-only
      `salvage_scan.py` (`make salvage`) over the umbrella manifest set:
      four classes of debris caught manually 25–28.08. Table
      "repo · class · object · age" + host (invariant 5); normal
      empty result is silent (stdout empty, exit 0).
      Conscious exceptions — WAIVERS (repo, class, object prefix):
      scan MARKS `[waived: …]`, does not fix or hide; waived-only →
      exit 0. Both vault exception faces recorded: unpushed master
      (snapshot commits, awaiting dispatcher#199) and delivery branch
      `derived-snapshots` without PR by design (resolution ecosystem-kb#98).
      Fail-honest: gh unavailable → branches shown with note
      "PR state unknown", not dropped; checkout not found — note in
      stderr (fate of the set — check-release-drift).
      Acceptance: synthetic for all four classes + waiver semantics + silence
      on a clean fleet — tests/test_salvage_scan.py (23 tests); live run
      immediately gave real findings: orphan worktree research-bench (32d),
      6 branch candidates in 4 repos, both waived vault faces marked.

## Dedup of terminal review (steward#126, wrapper)

- [x] review-pr.sh: verdict inheritance by input fingerprint (fp-mode of kit) @owner:github:andrei-shtanakov @id:review-pr-fp-inherit — PR #73 (merge 6d3604f); devtools#72 closed
      Battle test at acceptance: the tool reviewed its OWN PR in three
      runs and found two real gaps in itself (fetching base without
      a destination-refspec — dependency on the remote's refspec configuration;
      same-head inheritance without final head verification — exit 0 for
      an unreviewed head in a race with a push). Both closed with regression
      tests before merge; final verdict --approve published from
      ai-prosto with fp-marker — the fleet's first inheritable verdict.
      Follow-up by separate owner decision: pin-bump of vendored kit in
      devtools to fp-version of steward (fee3159+), so dedup works on
      our PRs too; savings measurement — owned by steward.
      Accepted from inbox devtools#72 (initiator — steward, kit-half merged
      steward PR #132, fee3159; slug matches; 7-point design contract
      approved by owner 2026-08-28 in the issue body). Implementation — fully per
      contract: (1) feature-detect by literal --fingerprint-only in
      local.sh of the target repo (pattern --generated-list), no flag → full
      run without dedup, fleet re-vendor is not a prerequisite; (2) base is refreshed
      by explicit fetch BEFORE fingerprint, both kit calls without --fetch; (3) stdout
      contract of fp-mode: 64-hex → dedup, empty/0 → full run, 2/3 →
      failure without publishing; (4) marker additively extended with fp=<64hex>;
      (5) inheritance only from the LATEST review by $REVIEW_LOGIN, fully
      parsed (one strict marker, APPROVED→0/CHANGES_REQUESTED→1);
      DISMISSED/unknown/broken marker — miss ENTIRELY, no looking into older
      reviews (dismissal is a human revocation of a verdict,
      dedup has no right to resurrect it from history); (6) fp+head match →
      exit with inherited code without publishing; fp matches, head is new →
      publish the same action with an inheritance body, codex is not called;
      both green and red are inherited; (7) --fresh bypasses only the lookup,
      fp is always computed and published.
      Acceptance (from issue): a repeated run on a byte-identical input does not
      call codex and prints "verdict inherited" — synthetic
      tests/test_review_pr.py (15 new tests, jq filter runs through
      actual jq in the gh stub). Savings measurement phase — owned by steward.

- [x] review-pr.sh: dedup cache dead on live gh (--slurp+--jq rejected) @owner:github:andrei-shtanakov @id:review-pr-fp-slurp-compat — PR #76 (merge 87b7e76); devtools#75 closed after live inheritance incident (steward#135: full run → approve with fp-marker; repeated dry-run on the same head → "verdict inherited" in 10.3 sec without codex)
      Accepted from inbox devtools#75 (initiator — steward, their first live
      verification, steward PR #134; slug matches). Integration defect #72:
      gh 2.83.1 rejects the combination --slurp + --jq,
      inheritance verdict lookup was ALWAYS failing — fail-open to full run
      (direction correct), but cache is dead and this is silent. Synthetic test
      did not catch it: the gh stub ignored flags. Reproduced on live gh
      verbatim.
      Fix: --slurp removed, filter runs external jq (jq -s gives the same
      shape of pages); gh and jq are called separately — failure of each is visible
      with its own cause (gh/jq in the note text), not masked by the pipe
      as "no review"; no jq → explicit note and full run. The gh stub
      now rejects --slurp itself, like live gh — a regression back reds
      the suite. Proposal "distinguish dead cache from one-off miss
      with a run counter N" declined: requires state between runs,
      the tool is intentionally stateless; instead, failure causes became
      explicit and distinguishable.
      Acceptance (from issue): "repeated dry-run on unchanged head responds
      'verdict inherited' without codex" — synthetic exists; live pipeline
      verified on real data: steward#134 → APPROVED+head+fp
      extracted, devtools#73 (old marker without fp) → legitimate miss.
      Full live inheritance incident — on the first open PR of a repo with
      an fp-kit (no open PRs in the fleet right now).

## Wave of fp-kit for terminal review

- [x] Re-vendor fp-version of review-kit across the fleet, so that `review-pr.sh` dedup is not disabled by feature-detect @owner:github:andrei-shtanakov @id:review-kit-fp-wave — devtools PR #83 + 22 wave PRs, all merged 2026-08-28; devtools#79 close after ledger-PR merge
      Accepted from inbox devtools#79 (initiator — steward, slug matches).
      Source of the minimal wave — steward master not below fee3159: only
      `scripts/review/local.sh` with `--fingerprint-only`; verdict schema,
      apply-threshold and other kit parts do not change. The caller-yml change
      from steward#137 is not part of this wave: auto-trigger opt-in is a separate
      policy decision, not a condition for fp-dedup to work.
      From devtools' own repo, the change goes as a regular PR; neighboring
      repos remain READ-ONLY and receive separate wave PRs. Acceptance: all
      vendored copies of `local.sh` byte-match the chosen steward source;
      in each repo the fp-command prints exactly one line of 64-hex, and the first
      terminal review publishes a marker with `fp=`.
      Acceptance PASSED: 23 consumers + steward on origin/default have
      byte-identical `local.sh` sha256 32d1e084…; PIN of each consumer
      updated only for this surface. Wave PRs: workspace#29,
      arbiter#99, atp-platform#313, atp-platform-testing#3, deployer#48,
      discovery#28, discovery-toolkit#11, dispatcher#219, disputatio#48,
      github-checker#30, impresario#45, kapelle#43, libretto#35,
      maestro#232, proctor#60, prograph#41, prograph-vault#114,
      research-bench#30, robin-runtime#59, robin-toolkit#10,
      spec-runner#325, spec-runner-vscode#33. Wave branches deleted locally
      and on origin; clean default-checkouts updated. Dirty checkout
      atp-platform-testing-en intentionally not touched, its origin/master already
      contains the merge.

## Transfer of dry-run verdict to live run

- [x] review-pr.sh: opt-in transfer of verified dry-run verdict without a second codex call @owner:github:andrei-shtanakov @id:review-pr-inherit-dry-run — PR #82 (merge bf89814); devtools#80 closed automatically
      Accepted from inbox devtools#80 (initiator — steward, slug matches).
      An explicit file channel was chosen: `--dry-run --write-verdict <file>`
      atomically writes a versioned machine-readable result, and
      `--use-verdict <file>` treats it as a candidate only when
      the PR head and full fp match exactly. A damaged file,
      unknown version, or any mismatch produces an explicit miss and an ordinary
      full run; without new flags the tool remains stateless and
      backward-compatible. The file is not published, does not become a global
      cache, and is not reused implicitly.
      Acceptance: unchanged head+fp publish the same review without a second
      codex call; a head change or any byte of fingerprint input
      guarantees a full run; both branches are covered by tests.
      Acceptance PASSED: envelope v1 is atomically written mode 0600 and bound to
      repo/pr/head/fp, action/code, and body hash; damage or mismatch
      also force-disable GitHub inheritance and lead to a full
      run. 187 tests green; terminal review found two real
      major gaps in early exits, both closed with regressions before approve.

## Fleet issue console (PR-1)

- [x] Fleet issue console (PR-1): TUI of open fleet issues (acceptance/kind/grouping) + launch of isolated tmux-worker processes without publish @owner:github:andrei-shtanakov @id:fleet-issue-console — spec docs/superpowers/specs/2026-08-30-fleet-issue-console-design.md; PR #85

## Behaviour-spec pipeline

- [x] Governance core (stage A): steward pin + characterization, merge_gate, stale-adapter, bundle_state @owner:github:andrei-shtanakov @id:behaviour-governance-core — spec docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md (v4, GO); PR #87
- [x] Runner + console (stage B): S0–S8, waiting_human_merge/merged_unverified, textual-TUI @owner:github:andrei-shtanakov @id:behaviour-runner — B1 PR #88, B2 PR #89
- [x] inbox-issue in disputatio: single-document polish mode (OQ-1; spec called it --mode document) @owner:github:andrei-shtanakov @id:disp-document-mode-issue — created disputatio#52 (slug: single-document-polish-mode), 2026-08-31
- [x] Pin-bump of vendored steward actor-policy (contracts/steward-actor-policy/v1) after github:ai-prosto appears in agent_identities — includes agent-merge S7 runner @owner:github:andrei-shtanakov @id:behaviour-s7-actor-policy-pin-bump — PR of this branch; steward#139 delivered by PR steward#142 (merge 2c71ed7)
      Created 2026-08-31 together with inbox-issue steward#139 (slug:
      agent-identities-ai-prosto). Steward delivered the same day AND enabled
      agent_merge_allowed: true; re-pin to steward@6a70d15ba58 gives
      Safety(agent_merge_allowed=True, actor_class='agent') — S7 merges
      document-PR itself; authority-root and fail-closed evidence — still
      human (ADR-ECO-011).
- [x] Migrate S4 runner from internal content-check API to public prospective-mode gate-check @owner:github:andrei-shtanakov @id:behaviour-s4-candidate-mode-migration — PR #101 (merge 549638a): CLI --candidate + pin steward 2c71ed7; local guards GC-UNPINNED/GC-STALE/GC-DSL-EMPTY on top (5 acceptance rounds)
      Created 2026-08-31 together with inbox-issue steward#140 (slug:
      gate-check-candidate-mode). WAIT DELIVERED the same day (steward
      PR #142, merge 2c71ed7): candidate-mode appeared (blob_hash_of —
      SHA-1 format; arch-policy.yaml in candidate-mode is required) — the
      @blocked_by tag was removed, item is actionable. Workaround — three pinned
      steward symbols (collect_bundle / check_behaviour_spec /
      build_trace_matrix, spec §3); migration will remove the dependency on
      the internal package structure. Requires a PACKAGE-level steward pin bump
      (pyproject rev 4a1c7c44) — as a separate deliberate PR with a characterization suite run.
- [x] Enable auto-refutation of the false "no files" class in S6 runner by machine finding type from the kit @owner:github:andrei-shtanakov @id:behaviour-s6-file-missing-auto-refute — PR of this branch: kit re-vendor @ 2c71ed7 (schema v2, kind), one auto-attempt per cycle, mixed verdict — to human
      Created 2026-08-31 together with inbox-issue steward#141 (slug:
      review-kit-file-missing-finding-type). WAIT DELIVERED the same
      day (steward PR #142: file-missing kind in verdict, line:0) — the
      @blocked_by tag was removed, item is actionable; enabling requires re-vendor
      of fp-kit review to the version with the finding type. Until enabled, runner
      stops at human with an evidence hint
      `git cat-file -e <head>:<path>` (spec §7) — this is the standard mode.
- [x] Switch behaviour-node authoring from `disp run --mode develop` to pipeline view `document` (single-document polish) — PR #203 @owner:github:andrei-shtanakov @id:behaviour-authoring-document-mode
      Created 2026-08-31 together with inbox-issue disputatio#52 (slug:
      single-document-polish-mode). WAIT DELIVERED 2026-09-01
      (disputatio PR #64, issue closed COMPLETED; notification — inbox
      devtools#103) — @blocked_by tag removed, item is actionable.
      Form (a) delivered: pipeline view is derived from the SHAPE of the
      `[pipeline]` section (`document_path` instead of `spec_path`, mutually exclusive),
      no separate subcommand or `--mode document` appeared — commands
      remain `disp pipeline run` / `resume` / `status` / `export`
      (SPEC-002 v0.2, end-to-end example — `docs/document-pipeline.md` at
      neighbor). The switch is NOT a one-liner: `author_disp`
      (`governance/ops.py`) calls the command without config and with the task in
      the argument, while `pipeline` works from state on disk. Decisions needed
      before work: (1) where `disputatio.toml` comes from in the target repo
      and how `document_path` of the behaviour-spec node is computed; (2) who
      writes `[pipeline.checklists.doc]` — the neighbor has no vendored set
      intentionally, "what a converged behaviour-spec looks like" is known by
      the DSL owner, meaning us (a `findings_item` is required);
      (3) `anchor_path` must lie OUTSIDE the working tree, otherwise start fails —
      set explicitly in the governance run. The gate for our DSL
      (`#### BEH-NN`, `traces:`, `checked_by`) the neighbor holds outside scope
      (SPEC-002 §11, will arrive via its own PR): after the switch authoring
      proceeds on the baseline checklist without checking our markup.
- [ ] Experiment: one LLM-loop of the pipeline as a `.libretto` program — the ritual for processing a review-stop (finding breakdown → bundle edit → re-pin → resume) @owner:github:andrei-shtanakov @id:libretto-review-stop-loop @epic:eco.libretto-runtime
      Created 2026-09-02 by owner's decision ("yes, create an item"). NOT a replacement
      for scripts: the deterministic core (gates, pins, waiting for checks,
      DarkFactory-merge) stays as code — libretto is tried only on the layer
      that is currently executed by hand in a session without replay and audit.
      Motivation: run-ledger, independent critic-sessions, context isolation
      (aligns with the ecosystem's evidence culture). Cost per libretto's own measurements
      (`evaluation/results/final-verdict.md`): 2–6× tokens,
      ~46K context floor at the session boundary. Success criterion:
      the loop is run on a live review-stop, token count vs. manual
      run of the same loop, verdict "worth it / not worth it" with numbers in
      docs/. Launch after closing the current runs WS-dispatcher-229
      and WS-disputatio-57 (lane lessons — devtools#110).

## Reviewer harness (codex limits, 2026-09-03)

- [x] claude adapter for terminal reviewer ai-prosto + operator harness config @owner:github:andrei-shtanakov @id:review-harness-claude — PR of this branch
      Emergency circuit (codex limits): scripts/harness/claude-review speaks
      the kit's codex dialect outside and the claude dialect inside; selection —
      flag > env > ~/.config/ai-prosto/harness.env > built-in codex; fp
      is machine-independent (bare name via PATH). Kit steward untouched by
      a single byte (24 vendors). Live smoke: full structured-verdict claude
      on devtools#106. Rollback to codex in a week — editing two config lines,
      no code required.
- [x] Bundle authoring harness handle (governance/ops.author): AUTHOR_HARNESS/AUTHOR_MODEL from env/operator config @owner:github:andrei-shtanakov @id:author-harness-claude — PR of this branch
      Same emergency circuit: authoring S1–S3 was pinned to codex exec and
      would die with limits alongside the reviewer. Same operator file
      (~/.config/ai-prosto/harness.env, AUTHOR_* keys), same layer-based
      model binding to harness (lesson from review PR #121). claude-branch —
      parity with fleet preset spec-runner (skip-permissions: authoring
      writes bundle and computes git hash-object). issue_classify/issue_worker
      are not in the critical path — awaiting the common agent-runner from the architectural
      part.
- [x] `review-pr.sh` → kit harness-layer: `--harness/--model` and `~/.config/ai-prosto/harness.env` set `REVIEW_HARNESS`/`REVIEW_MODEL` in kit environment instead of building `REVIEW_CMD`, `PATH`-mixing `scripts/harness` for fresh kit is removed, `reviewer_label` — from `local.sh --print-review-cmd`; feature-detect by literal `--print-review-cmd` in trusted `local.sh` repo — an old kit copy in the fleet follows the previous branch (`REVIEW_CMD` + adapter) until the re-vendor wave; "done" indicator — a live run on a repo with fresh kit carries `harness-claude --model …` in the review body @owner:github:andrei-shtanakov @id:review-pr-harness-env
      Accepted from devtools#222 (inbox, from steward#review-kit-harness-layer,
      kit steward @ a2d7e71, spec `docs/superpowers/specs/2026-09-14-review-kit-harness-layer-design.md`).
      Step 1 of two: unblocks `todo://steward/review-kit-harness-fleet-wave`
      (24 repos); adapter removal — step 2 below. Fingerprint of claude-verdicts
      changes (`claude-review --model X` → `harness-claude --model X`) —
      published claude-verdicts are migrated once, this is expected.
      Harness path (`_HARNESS_PREFIXES`): review from trusted tree, merge — human.
      COMPLETED 2026-09-14: devtools#227 (merged by owner, bc82fd9) — three review
      rounds from trusted tree; live probe after merge: steward →
      `harness-claude --model claude-opus-5`, dispatcher (old kit at that
      point) → `claude-review …`. Step 2 — `review-harness-shim-removal`.
- [x] Re-vendor wave of review-kit with harness-layer across the fleet: 23 kit copies → steward @ a2d7e71, two PRs per consumer (PR-1 — 6 kit files + `.github/codex/review-prompt.md`, 6 PIN lines, old base-checker green; PR-2 — `scripts/review/harness-claude` 100755 + 7th PIN line), spec-runner exception (pair @ 761285f) is lifted; acceptance — all 23 copies have `# SOURCE: steward @ a2d7e71`, 7 PIN lines, `REVIEW_HARNESS=claude sh scripts/review/local.sh --print-review-cmd` → `harness-claude --model claude-opus-5` @owner:github:andrei-shtanakov @id:review-kit-harness-wave
      Accepted from devtools#228 (inbox, from steward#review-kit-harness-fleet-wave;
      precedent — `@id:review-kit-fp-wave`). Owner's decision 2026-09-14: kit and
      prompt travel on one pin (schema v2 `kind`, apply-threshold and "Finding type" section are atomic);
      21 prompts are byte-equal to steward@ee6d85a, workspace —
      older (without lens), devtools already @ a2d7e71. PR-1 check is mechanical:
      `checksum.sh --pin` with new checker and base-checker (as CI) + sha256 table
      in the body. PR-1 touches `.github/` (authority-root) — merge by human; PR-2 —
      after PR-1 lands. Next: step 2 devtools#222 (`review-harness-shim-removal`),
      steward closes `review-kit-harness-fleet-wave` and `review-kit-harness-member-promotion`.
      COMPLETED 2026-09-14: 23 PR-1 + 23 PR-2, all merged by owner. PR-1:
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
      spec-runner#516, spec-runner-vscode#41, devtools#230. Acceptance against
      `origin/<default>` 23/23: `# SOURCE: steward @ a2d7e71`, 7 PIN lines,
      `harness-claude` 100755, `local.sh` bdce1ef8; probe `review-pr.sh
      dispatcher/kapelle … --harness claude` → `harness-claude --model
      claude-opus-5`. Wave tool — scratch `kit_wave.py` (fresh clones
      under `out/live/wave/`, checked with new and base-checker). Workspace checkouts
      with diverged master (arbiter, github-checker, maestro, proctor,
      prograph, robin-toolkit) were not touched — for the owner.
- [x] Remove claude-review adapter after canonicalization of the harness-layer in the steward kit @owner:github:andrei-shtanakov @id:review-harness-shim-removal — PR of this branch
      Step 2 devtools#222: after the kit re-vendor wave across the fleet, no repo
      follows the old branch, and `scripts/harness/claude-review` with its tests
      is removed along with the legacy branch of `review-pr.sh` (`@id:review-pr-harness-env`).
      COMPLETED 2026-09-14 (after wave 23/23): adapter and its tests removed,
      claude on the kit without harness-layer — failure code 2 "re-vendor the kit"
      (codex on it — as before); `scripts/harness/` removed from
      `_HARNESS_PREFIXES` (adapter lives in the kit under `scripts/review/`).
      When steward delivers REVIEW_HARNESS in local.sh itself (and the re-vendor
      reaches devtools), the adapter is removed, review-pr.sh switches from
      REVIEW_CMD to REVIEW_HARNESS. Migration is one-way, without branching.
      Until then, pre-push hook and manual local.sh invocations in neighbors remain
      uncovered — they use codex (intentionally: not under the limit).

## Retrospective 2026-09-02 — scripting lane (c)

Breakdown of errors/findings from three full pipeline cycles (kapelle#47,
disputatio#57, dispatcher#229): lessons 1–8 — devtools#110; KB journal —
entries 2026-09-02. All items below — lane (c) code in this repo; upstream —
spec-runner#334/#335/#336/#337; for neighbors — dispatcher#251 (lint-hook).

- [x] accept-pr: materialize PR head in target checkout before review + clean-tree guard @owner:github:andrei-shtanakov @id:accept-pr-materialize-head — PR of this branch
      Lessons 7 and "dirty tree" (devtools#110): review-kit treats
      local target tree as authoritative — checkout on master gives a false
      "implementation missing" (dispatcher#236 round 2), dirty tree — false
      finding texture (#235 round 1). accept-pr before review must:
      fail on dirty tree, fetch + switch to PR head
      (review-branch), return to master after acceptance. Currently — by hand.
- [x] bundle→tasks bridge: frontmatter for the active profile, bundle status stamp, re-pin with YAML parser @owner:github:andrei-shtanakov @id:spec-bridge-approve-conformance — PR of this branch; upstream shoulder (repo-local stage profiles) — spec-runner#338
      Lessons 1–2 (devtools#110) + stale-pin incident (journal 07:10):
      (1) `spec approve` writes traces_to from a built-in lite-profile — the bridge
      must produce the form of the active profile (traces_to:
      [behaviour-spec] + upstream_hashes on approved-blob, SpecMeta v2);
      (2) after merging the bundle, charter/requirements/behaviour-spec
      remain draft, open blocking questions require a decision-record
      — status reconciliation as an explicit step; (3) sed on inline-YAML
      pin form `{requirements: "…"}` silently missed and pushed
      a stale pin into the commit — do re-pinning with YAML parser, not
      text replacement.
- [x] Preflight for spec-runner run in target repo @owner:github:andrei-shtanakov @id:spec-run-preflight — PR of this branch
      Lessons 4–5 (devtools#110) + closed error classes of the day (journal 22:00):
      before starting the runner, check/prepare: (1) config — by
      repo template if one exists (example.yaml / workstream-setup);
      bare `config --preset` without TDD mode breaks tdd-evidence;
      (2) live-smoke environment as in CI — same install steps (dispatcher:
      pinned checker/steward/impresario), otherwise attempts fail on others'
      redness (3 attempts, $2.82); (3) insteadOf https against
      ssh-hangs on pushes (git-receive-pack held pipe 2 hours);
      (4) absence of prefix-free `spec/.executor-state.db` —
      an empty default DB breaks tdd-evidence (upstream:
      spec-runner#337).
- [x] task_bridge: grouping geometrically related BEH into one task @owner:github:andrei-shtanakov @id:task-bridge-beh-grouping — PR of this branch; simulation on live WS-disputatio-57: 4 tasks instead of 15, all 7 red-unverifiable inside merged TASK-001
      Lesson 8 (devtools#110): "one BEH — one task" slicing produced
      7 red-unverifiable tasks out of 15 in WS-disputatio-57 — behaviour already
      geometrically covered by a neighboring implementation, red is impossible,
      TDD-gate stops the run until the waiver-ritual. Group BEH by
      shared file/state machine. Upstream shoulder (operator
      waive with one command) — spec-runner#335.
- [x] Runner S8: do not leave .steward/gate_verdicts.jsonl in the target checkout @owner:github:andrei-shtanakov @id:runner-s8-verdicts-cleanup — PR of this branch
      Roughness from 2026-09-02 runs (journal 07:10): S8 writes
      gate_verdicts.jsonl into the target-repo → dirty-guard of task_bridge
      fails the next pipeline step. Clean up after verification
      or write outside the target's working tree.
- [x] review-context.txt: semantics of per-task increment for pipeline repos @owner:github:andrei-shtanakov @id:review-context-increment-wave — PR of this branch (devtools#116) + wave disputatio#84 / dispatcher#252 / kapelle#61; template agreed by owner 2026-09-03 (edits: later-TASK — not a finding; red-test only attributed), merge of all four — by human (.github/ authority-root)
      Lesson 6 (devtools#110): terminal review measures per-task
      increment against the FULL spec — legitimate findings "this is next task's scope"
      block merge (disputatio#72), and a blind fix
      breaks TDD-red of the next task. Mechanism at the kit is standard:
      `.github/codex/review-context.txt` (all runs that day printed
      "context not configured"). Create a template in devtools + PR-wave in
      repos where the pipeline lives; addition in accept-pr — be able to accept
      a justified response to a finding of this class.

## Context-pack for a plan item (todo-context)

- [x] todo-context: consolidate everything the fleet already knows about ONE `TODO.md` item and honestly name what was not read @owner:github:andrei-shtanakov @id:todo-context-pack @epic:eco.plan-fields — PR of this branch
      A plan item is one line: `@id`, `@epic`, sometimes `@defect`/`@blocked_by`,
      and nothing more (rule of this file: "tags and substance — on one line",
      parser does not see continuations by design). Handing such a line to an agent as
      an assignment means asking it to invent a requirement. The body is not
      absent though: it is spread across sources that already exist and that
      no one consolidates — the epic's `goal` in `epics.toml`, the design doc named
      by the section, neighbors via `@blocked_by`, the repo's `CLAUDE.md`, and (for an item accepted through
      inbox, ADR-ECO-006 D9) the original issue body. The main source —
      continuation indent lines: the rules above call them "context for
      the human", and across the fleet entire paragraphs of rationale are already written there. Measurement
      on 264 open items: 169 rich (execute allowed), 95 thin, 0 bare —
      and 157 of the 169 provide a requirement from the body, and only 12 — from docs alone,
      so extending the field grammar for `@spec:` is not needed. Reading
      continuations does not change plan semantics: this is devtools-side syntactic
      parsing of the same file, nothing is returned to the graph or tags. Each
      source reports `read`/`absent`/`not_queried`/`error`, and grade
      is computed from states, not from non-empty text: "not looked at" and "empty there"
      look equally empty, and an executor who doesn't distinguish them
      confidently works with context they did not have.
      Round 1 review (terminal run + Copilot independently) removed three
      fail-opens: (1) grep on `@id` matched bare substring, and a mention in
      code/test/branch name gave `execute_allowed` — now only a hit in markdown under `docs/spec/plans/workstreams`
      counts as a requirement, and grade reads what was found, not the source state ("did we look" —
      not "is there a requirement"); across the fleet this removed executability from 7 items
      whose proof was in `db.rs`, schema, and fixture README;
      (2) `match_origin_issue` did not check the issue's repo against the item's repo, and the fleet
      writes OUTGOING requests in its own item line — a foreign request was coming back
      as its own requirement with an inverted direction;
      (3) `_RULES_CAP` was declared in bytes but cut by characters — on
      Cyrillic this is 1.4x the declared amount and a false `truncated`.
      Round 2 (request-changes, one major with confidence high): narrowing by
      directory did not close the gap because `git grep --fixed-strings` matches
      a substring — an id lands inside a longer id, component name, branch,
      and filename. Now a mention counts as a requirement only if it is
      MARKED as a reference: `@id:`, `todo://<repo>/<id>`, or a code-span with exactly
      this id. The first variant of the rule took only the tag and URI — and discarded
      the real requirement `## P1 — shorten prompt (`review-kit-prompt-diet`)`
      from the steward roadmap; caught by measurement, not reasoning. By today's
      fleet, the narrowing changes no verdicts (169/95/0 before and after) — it
      closes a mechanism, not a number. Plus two minors: `read_graph` reported
      `read` even though uncloned repos silently make the reverse side of the graph
      incomplete (now `unread_repos` and a caveat in the report), and the
      `read_docs(None, …)` branch returned `named` as strings instead of dicts —
      the declared degradation would have broken grade and render.
      Round 3 (approve, five findings): the written-requirement threshold existed only for
      the body — an empty named doc (path committed ahead of writing, common
      practice) allowed `execute`; now `_DOC_SUBSTANTIAL` is symmetric with
      `_BODY_SUBSTANTIAL`. The module header and README continued to assert the rule
      that round 1 replaced ("grade is computed from source states") —
      reconciled with the implementation. `AmbiguousIdentityError` was only caught on
      `manifest_index`, even though `checkout_map` resolves identity too. Repo name
      was not normalized: `todo://Maestro/x` failed "item not found", even though
      the item exists — now via `index.resolve_ref`, as in the contract. And `rules`
      were inlined with a "(truncated)" note into the report where the actual text is absent.
      Round 4 (approve, four findings — all of the same family): no threshold existed for
      the original issue (`inbox` intentionally does not require a body, so `slug:` +
      `from:` — a valid request, but not a requirement); `_GREP_CAP` cut output BEFORE
      classification, and a reference past the 40th hit was invisible to the verdict while
      the source reported an ordinary `read`; an unknown `@epic` was reported as
      `error` and landed in `unknown_sources` with a caveat "source not read",
      even though the registry was read and the epic is simply absent; the issue slug
      was matched as substring
      (`benchmark-2` ⊂ `benchmark-20`) — in `inbox.py` this is a label in the report, here
      it would be a requirement body for the executor. I closed the same schema
      for the epic on my own, before the finding: `epic: read` — presence, while an epic with an empty `goal` does not distinguish
      thin from bare. The threshold is now one for all three requirement sources
      (`_BODY_/_DOC_/_ISSUE_SUBSTANTIAL`).
      Round 5 (approve, four findings): the threshold was not applied to the mentioning
      doc (a stub with one line `@id:` — not a requirement); when multiple
      matching issues existed, the first in `gh` output order became the requirement body
      — a coin printed as fact; `git grep` decoded strictly and
      one non-UTF-8 file at a neighbor's crashed the pack instead of `docs: error`. The main —
      fourth: the slug strictness from round 4 was **a private rule on top of
      the derivable fact ADR-ECO-006 D9**, which `inbox.is_accepted` explicitly
      states is exactly the divergence the ADR removes: `make inbox` said
      "accepted" where `todo-context` said "issue not found". The pair is now matched by the common
      rule and answers the same way; strictness remained only in the verdict
      (`exact`), and a loose match is printed as context with a caveat.
      Tightening the rule itself — in the package, see the item below.
      Round 6 (approve, first time without major, two findings): a doc named in
      THE SECTION HEADING was distributing a written requirement to every item in the section —
      now `named_in` distinguishes "named in the item line" (counts) from
      "named in the section" (context); across the fleet one position was held on a section doc. And the print-cap caveat asserted "all references to the item are shown"
      even when there were more references than the cap — now it counts and names
      the discarded ones.
      Round 7 (request-changes, two majors with confidence high — first red
      since round 2): (1) the threshold for a mention measured the size of the ENTIRE file, and for
      a mention the direction is reversed — the doc points to the item, and any live
      doc passes the threshold; the actual input is `behaviour-console.md:156-159`, where
      inside the plan of ANOTHER item a future TODO.md line with
      `@id:` is cited. Now the prose of the section around the reference is counted, and a reference inside
      a checklist item (including its continuation lines) does not count as a requirement:
      it is a step in someone else's plan. Verified on both live cases — counterexample
      is False, steward roadmap is True. (2) The transitional form `<repo>#<slug>` never becomes an edge and
      upon unambiguous match gives not even a diagnostic — "no edges" was asserted as fact where an expectation exists.
      Now `legacy_waits` + caveat in detail; the slug itself is NOT resolved here —
      the slug↔item pair is a package rule (`check_legacy_fleet`), and a private one would repeat
      the mistake of round 5.
- [ ] Acceptance slug as a token — in the `plan-fields` package, not privately in devtools @owner:github:andrei-shtanakov @id:inbox-slug-token-match @epic:eco.plan-fields
      Wait delivered: `todo://dispatcher/slug-token-match` closed
      (dispatcher PR #270) — tag removed, item is actionable (PF-BLOCKER-STALE);
      remainder here — adopt the package's token matching instead of the private one.
      `inbox.is_accepted` matches slug as substring and documents the weakness:
      `benchmark-2` matches an item about `benchmark-20`. Tightening —
      "the package's call" (ADR-ECO-005 D9), private rule in the script is
      a divergence the ADR removes; caught by review PR #125, round 5, when
      such a rule was created in `todo_context.py` and was removed. Upstream shoulder
      created 2026-09-04: dispatcher#254, slug `slug-token-match` (owner
      `packages/plan-fields`). Request ACCEPTED 2026-09-04 under the same slug —
      `todo://dispatcher/slug-token-match`, — so the wait is converted to
      canonical form: it alone generates an edge in the graph, and with it
      delivery is caught by PF-BLOCKER-STALE. Before acceptance the issue-form with
      NUMBER was used (`dispatcher#254`): of the two transitional forms, state is resolved
      only by the numeric one — `check_issue_blockers` calls `gh` only for `#<digits>`
      (`_ISSUE_REF_RE`), and the slug-form is invisible to all four resolvers
      (review PR #134) — although `check_id_source_legacy_stale` does see the slug-form on
      an @id'd item, it cannot resolve it against ISSUE, and
      the practical outcome is the same: delivery is not caught.
      The order "issue-number before acceptance → `todo://` after" is recorded HERE and
      nowhere else: skill `repo-inbox` teaches the wrong slug-form (line 58), but
      it is not tracked in this repo — `.claude/skills/.gitignore` excludes
      it as an installable, and the source lives in
      `prograph-vault/authored/skills/repo-inbox/`. Fixing the source — for
      the vault owner (neighbor, not ours to edit); local copy I returned to
      the source so that the private divergence doesn't live until the first
      `install-skills.sh`. Upstream request NOT created. The "done" indicator is stated in the issue observably:
      `is_accepted("benchmark-2", …)` is false for an item that only has `benchmark-20`,
      local token rules at consumers are removed, and `make inbox` and
      `todo-context --issues` give the same answer about acceptance of one pair.
      After this here — remove the local `slug_re` and read the package rule.
      Created from the result of the first live execute-run of `todo_worker` on
      this same item: the agent refused to write a private rule, citing
      ADR-ECO-005 D9 from the item body, and tried to create an issue itself — could not,
      `api.github.com` was inaccessible from its sandbox.

- [ ] `todo_context` shows diagnostics that the canonical checker for issue-form suppresses @owner:github:andrei-shtanakov @id:todo-context-issue-ref-diagnostic @epic:eco.plan-fields
      `check-plan-fields.py` filters refs of the form `<repo>#<digits>` before
      calling the package — the code explicitly says that the legacy-graph of the package matches
      only slugs and "must not see these refs", because such waits
      live on GitHub and are resolved via `gh`. `todo_context.read_graph`
      calls `check_fleet` directly and does not apply this filter, so it prints
      `PF-LEGACY-AMBIGUOUS: dispatcher#254 matches no item in repo dispatcher`
      where `make plan-check` honestly gives 0 warnings. Observable on
      `@id:inbox-slug-token-match` right after PR #134: two tools of the same
      repo say different things about one expectation — the same class of divergence for
      which review already charged in PR #125 (private slug rule).
      To do: apply the same filter before diagnostics, and lock in with a test
      the pair "issue-ref → no PF-LEGACY-AMBIGUOUS, slug-ref → yes".

## Plan item executor (todo-worker)

- [x] todo-worker: run ONE item on top of a context-pack, execute only when `execute_allowed` @owner:github:andrei-shtanakov @id:todo-worker @epic:eco.plan-fields — PR of this branch
      Sibling of `issue_worker.py` on the plans plane: policy is computed as code before
      model invocation, the model may raise `needs_human` but cannot flip
      the gate; publish phases (commit/push/PR/merge) are absent by design; result —
      structured JSON in `out/`, not in the target repo. The difference is in the source of
      authority: there the operator types `--internal` and sees what they typed,
      here the gate is derived from context the operator did not assemble.
      Hence three decisions, each against symmetry with issue_worker:
      (1) `--mode execute` when `execute_allowed: false` — FAIL (code 4), not
      a silent downgrade like `issue_worker.effective_execute`: a silent rollback
      would hide the very gate the tool was made for; `completeness.reason`
      and `unknown_sources` are printed so the operator sees what was missing and
      what was not queried;
      (2) id sanitizer: `todo_context.parse_uri` accepts `(.+)`, so an id
      with a slash or `..` would take `result_path` outside `out/`;
      (3) incomplete `--pack` — a valid answer, not a traceback: the operator names the file,
      so a trimmed or manually edited pack is a standard input.
      The spec for spec-runner does NOT occupy the mode axis: this is a `plan` output, and
      there is already `skills/spec-bridge` for it (invariant 4).
      Round 1 review removed a blocker that would have been costly: `subprocess.run`
      inherits CWD, meaning execute for a NEIGHBOR item would edit
      devtools tree under `workspace-write` — the gate allowed changing one repo but
      a different one would be moved. `issue_worker` is saved from this only because
      `issue_console` starts it via `tmux -c <repo_path>`; I did not carry over that half.
      The pack now carries `checkout`, the harness runs with `cwd=` in it, and
      an unknown or non-git path — fail, not work in one's own tree. Plus:
      raw repo name is no longer sanitized (`--repo Maestro` normalizes
      the contract, and the failure would read as "no such item"), non-object in
      the harness response — a response, not a traceback, and `require_id` checks the TYPE
      (a numeric `item.id` in an edited pack gave TypeError past all guards —
      Copilot finding).
      Deliberately not done: no dirty-tree guard on the target. It is needed —
      worker edits mix with operator edits, and `changed_files`
      becomes unverifiable — but this is a separate decision, not a fix for a finding;
      see `@id:todo-worker-dirty-tree-guard`.
- [x] Dirty-tree guard before execute-run of the worker @owner:github:andrei-shtanakov @id:todo-worker-dirty-tree-guard — PR of this branch
      `todo_worker --mode execute` edits the target checkout, and if the tree is already
      dirty, `changed_files` in the result cannot be distinguished from what the operator
      did not commit before the run. This is exactly the class already closed in
      `accept-pr` (lesson "dirty tree — false finding texture",
      retrospective 2026-09-02). A fail before the harness call is needed, with the same
      code 2 and a clear reason.
      Done together with three minors from round 2: guard fails before the harness call
      and prints WHAT exactly is dirty; also checked in `--dry-run` — a preview
      that goes green where the live run would fail is lying. `plan` does not check
      the tree: it is read-only, its edits cannot be confused with someone else's.
- [x] Decorative worker guards: test that could not go red; gate without a test; silent truncation @owner:github:andrei-shtanakov @id:todo-worker-decorative-guards — PR of this branch
      Round 1 review PR #127 (approve, three minors with confidence high) plus Copilot.
      Common to all — protection that looks like protection but does not protect:
      (1) `test_prompt_says_plainly...` asserted a literal that was no longer in the module —
      it could never go red under any edit; rewritten as a discriminator (rules present → fence present, absent → absent) and verified by mutation;
      (2) `require_clean_tree` was tested as a function, but not as a GATE —
      removing its call from `main` left the suite green; now a test on
      `main`, also verified by mutation; (3) the list of dirty files was trimmed to 10
      silently — exactly what I explicitly closed with a caveat in `todo_context`;
      (4) Copilot: `rules` was checked as a list, but not its elements, and
      `rules: ["..."]` reached `render_rules` with AttributeError past all
      handlers — Copilot catches an unchecked TYPE in operator-supplied input for the second time in a row.
      Round 1 review PR #128 caught the same disease in the fix itself: the test for
      truncation naming checked only the wording, not the actual truncation — removing
      `[:_DIRTY_SHOWN]` left the suite green with a self-contradicting message
      (all 14 listed, "4 more" at the bottom). And the rationale for the `rules[]` guard was
      false: I repeated Copilot's wording about AttributeError past
      handlers, but in reality `tc.render` falls earlier with a TypeError that
      `main` already catches — the guard improves the RESPONSE (names the field), not
      prevents the traceback. Both closed in PR #129, truncation verified by mutation.
      Third echo of the same falsehood — in the guard test docstring — removed in PR #130:
      I wrote the wording in two places, but fixed only one first. Verified by grep
      that there are no more copies.
- [ ] Worker harness-layer: one resolver with both sandboxes and structured output @owner:github:andrei-shtanakov @id:worker-harness-layer @trigger:"subscription limit on the worker or classifier side" @epic:eco.tooling
      LOW PRIORITY (owner decision 2026-09-04). Harness switching
      has already been closed where it was needed in practice: review and authoring
      moved to claude exactly when they hit the openai subscription limit.
      Worker and classifier have not encountered such a situation yet, so
      there is nothing to switch for them yet, and the hardcoded codex is a working state, not
      debt. The trigger to return — the limit on their side; the formulation below
      is complete, including step 0 ("check whether claude supports the edit mode
      with schema; if not — close with justification"). The item
      is described in detail intentionally, and without this line the next session will take
      the detail for urgency.
      Clarification 2026-09-14 (after wave devtools#228 and step 2 devtools#222):
      the shim `scripts/harness/claude-review` has been REMOVED; below it is mentioned as
      a historical prototype. The base for adapter `claude-exec` is now
      `scripts/review/harness-claude` of the steward kit (≥ a2d7e71; same
      contract: fail-closed envelope parsing, atomic verdict write,
      strict `--sandbox read-only`). `review-pr.sh` no longer
      injects anything into PATH (the kit calls the adapter by absolute path); the name `claude-exec`
      remains for the same reason — not to shadow the binary `claude`.
      In `todo_worker.py` `codex` is hardcoded, as in `issue_worker.py` — deliberately, not
      by inertia: the ready harness resolvers do not cover what the
      worker needs. `governance/ops.py::_author_argv` assembles claude write-only and
      WITHOUT `--output-schema` (the result would no longer be structured —
      silently, and there would be nothing to check for the enforce-invariant);
      `scripts/harness/claude-review` requires `--sandbox read-only` strictly
      (fails with code 2 on anything else). The worker needs both axes at once — read-only and
      workspace-write, both with schema. A `WORKER_HARNESS` handle on top of this would either
      assemble claude without schema, or pull in a third implementation of envelope
      parsing for structured output. This is already the third call point after
      `review-pr.sh` and `ops.author`, so the layer is shared, not in a new file.
      Refined by `needs_human` of the first production plan-run of the worker
      (`out/todo/devtools/worker-harness-layer/`, 2026-09-04): the item named
      "what" and "why", but not the layer owner and not the API — the agent reached
      the matrix codex/claude × read-only/workspace-write × structured output and
      honestly stopped at the fork "extend `claude-review` or generalize
      the resolver in `ops.py`". The fork is resolved by facts, not by taste:
      the halves already exist, but each knows one axis. `scripts/harness/claude-review` (110
      lines) CARRIES fail-closed envelope parsing — `is_error`, `subtype !=
      success`, empty `structured_output` → code 3, plus atomic verdict write —
      and strictly requires read-only. `ops.py::_author_argv` knows
      write-mode (`--dangerously-skip-permissions`), but WITHOUT `--json-schema`,
      meaning its result is not structured at all.
      Decision: layer — TWO halves with different owners.
      (1) Adapter — `scripts/harness/claude-exec`, generalization of `claude-review` for
      both sandboxes: `--sandbox read-only` → current `--restricted --tools Read
      Glob Grep`; `--sandbox workspace-write` → write-flags from `_author_argv`,
      but with schema and the same envelope parsing. The adapter name MUST NOT match
      the name of the real CLI: `review-pr.sh:171` itself puts `scripts/harness` at the
      START of PATH in the subshell, and the shim inside calls bare `claude` (line 76) —
      a file `scripts/harness/claude` would shadow the real binary for the entire
      run and call itself recursively. Hence `claude-exec`, not
      `claude` (review PR #131). Why a shim, not a python module:
      the codex dialect is already the common language of all four call points, and the shim equally
      serves shell (`review-pr.sh`) and python (both workers); a python-only
      layer would leave `review-pr.sh` with a second implementation. Envelope parsing
      must remain in ONE place — currently it exists once, and that is
      the only reason why the `WORKER_HARNESS` handle on top of the current
      code would assemble claude without schema.
      (2) Resolver — extract `_harness_env_values` from `governance/ops.py` into
      a repo-level module, imported by `ops.py` and both workers.
      Parameterize by PREFIX, not by hardcoded keys: `AUTHOR_` for `ops.author`,
      `WORKER_` for workers, `REVIEW_` for `review-pr.sh` — a common module with
      fixed `WORKER_*` would break the existing handle `ops.py`. Order
      as in `review-pr.sh`: flag > session env > `harness.env` > hardcoded codex.
      Invariant that `_author_argv` already holds and which must migrate
      with the code: MODEL IS BOUND TO ITS HARNESS — if the harness is taken from
      session env, the model is taken only from env; otherwise the operator who switched
      the harness with one variable will get the model of ANOTHER harness from
      the file. `review-pr.sh` keeps its shell parsing of the same file — these are
      deliberately two parsers for the same format, and their agreement is fixed by a test
      (format: `KEY=VALUE`, optional prefix `export `, no quotes and
      substitutions, file is PARSED, not executed — `export` is accepted by both
      parsers today, and the test must fix exactly this, not a narrower
      formulation).
      Migration: `issue_worker.py` and `todo_worker.py` replace the hardcoded
      `["codex", "exec", …]` with the resolver argv; enforce-invariants
      (`enforce_policy`, `enforce_mode`) are not touched and are re-verified on
      both harnesses — they are exactly what catches a model that reported work
      which the sandbox did not allow.
      Test matrix: {codex, claude} × {read-only, workspace-write} ×
      structured output; unknown harness → configuration error; empty and
      broken envelope → code 3; env priority over file; model binding to its own
      harness (env-harness + file-model of another do not mix); agreement
      of two harness.env parsers, including lines with `export`.
      Check FIRST (spike, before implementation): does `claude` in
      write-mode accept `--json-schema` together with `--dangerously-skip-permissions` and
      return a non-empty `structured_output`. If not — the entire half (1)
      is not built, and the hardcoded codex in workers remains the correct answer, and
      the item is closed with this justification, not silently.

## decomposition node in the governance profile

- [x] Projection of the characterisation node is compatible with spec-runner ≥ 3.0.0 (inbox devtools#336, slug: negative-control-in-characterisation-projection; from: spec-runner#428): DT with `tdd_waiver` must carry `negative_control: <selector>`, the bridge prints `**Negative-control:** spec/negative-controls/<ws-id>/TASK-NNN.patch :: <selector>` and names the path and selector in the checklist item @owner:github:andrei-shtanakov @id:negative-control-in-characterisation-projection @epic:eco.dark-factory — PR of this branch
      Incompatibility established by code on both sides: spec-runner PR #565
      (master `ec368b3`, release v3.0.0 2026-09-22) refuses a waived task
      without `**Negative-control:**` in `validate` and before the first paid call
      (`TERMINAL_REFUSAL`, exit 1); the bridge printed only `Mode` and `TDD-waiver`,
      because the node contract carried neither selector nor path. No live bundles with
      waiver in flight on 2026-09-22 (grep over `30-decomposition.md`
      of the fleet and delivered tasks-specs) — the DT-dialect version is not bumped,
      the field enters v2 as a mandatory pair with `tdd_waiver`.
      Variant 1 of the request was chosen (node contract carries the declaration, bridge
      projects), with one deviation from its letter: the patch path in DT is NOT
      declared — DT does not know the task number, and the bridge is the one that names it;
      the path is derived canonically as `spec/negative-controls/<ws-id>/TASK-NNN.patch`.
      Workstream subdirectory — because TASK-ID is unique only within
      one tasks-spec, and there are five in spec-runner: a flat path of two workstreams
      would overwrite each other. Selector — only the declared one, the guard verifies
      its file against the executable `checked_by`-targets of the DT scenarios (a test in another
      file about the work of this task says nothing); nothing is guessed —
      neighbor bundle's OUT-04 is respected.
      Path and selector reach the executor as a checklist ITEM, not just a
      meta-line: spec-runner's executor prompt is built from the checklist
      (`prompt._render_task_prompt`), it does not read the `**Negative-control:**` line. Spec §3a: four projection lines, parity in gate guarantees,
      paragraph "no gate at all" removed. Author DSL (`_AUTHOR_DSL["decomposition"]`)
      names the field, its form and the prohibition on writing the path.
      Regex trap: `\s*` in `re.M` crosses newlines and takes the first word of the next as
      selector — an empty `negative_control:` would be read as valid; the field is parsed with `[ \t]*`. Neighbor integration verified with a live probe (`DEVTOOLS_LIVE_SPEC_RUNNER_PROBE=1`, spec-runner @ v3.0.0):
      path and selector are read separately, `negative_control_error` is empty.

- [ ] Length of covered-deliverable annotation in the checklist: owner decision @owner:github:andrei-shtanakov @id:covered-deliverable-annotation-length @epic:eco.dark-factory
      Residual of live acceptance devtools#282 (2026-09-21). Together with §3b.6 the annotation
      form changed NOT only for repeats: slice 2 carried one id in the scenario item (`(DEL-02)`),
      now the full text of ALL covered deliverables goes there (`append(d.id)` → `append(_deliverable_text(d))`).
      The change was not announced, and the test did not catch it — it only verified
      id membership.
      On a live bundle these are checklist lines over 370 characters: one scenario
      item carries the full statements of two covered deliverables.
      Both sides have grounds, so this is a decision, not a defect:
      the old form did not deliver the obligation of the covered deliverable to the
      executor AT ALL (against the invariant of §3b), the new one delivers it, but the item
      is hard to read. Options: return id for non-repeat-covered ones;
      leave as is; truncate text in annotation.
      Evidence: `docs/evidence/2026-09-21-dt-deliverables-live-acceptance.md`.

- [x] New "Subject" DT modules arrive in the checklist as an obligation, not lost between deliverable and observable behavior @owner:github:andrei-shtanakov @id:task-bridge-subject-deliverables-unpinned @epic:eco.dark-factory
      Accepted per devtools#282 (`from: spec-runner#480`). The first task
      of the generated spec hit the review gate and cost **$7.00 and 39
      minutes** per attempt: the agent executed the checklist literally, the reviewer
      judged by the DT subject and refused — and both were right. The task obligation
      and the subject of its DT diverge.
      Invariant from the request: every new module declared in the "Subject",
      must either be a necessary condition for at least one of its own
      BEH scenarios, or explicitly arrive in the checklist as a mandatory delivery.
      **Reconnaissance 2026-09-21: this is mechanically infeasible today.**
      `decomposition_guard` parses structural fields (`scenarios`,
      `depends_on`, `delivered_by`, `verifies`, `parallel_group`), while
      "Subject" is free prose after them; module paths are there, but
      extracting them with a regex means building exactly the heuristic by
      names that the neighbor twice over-counted (13 of 14, then 11 of
      14; both proxies named false in the request itself).
      So a STRUCTURAL element is needed — a field like `delivers:` next to
      `scenarios`, which the node author declares. Then the first half
      of the invariant ("necessary for a scenario") is not needed at all:
      the obligation is the author's, not derived, and the negative control of the request (DT-04,
      where the module is necessary anyway) stops being a false positive —
      the declared simply transfers.
      **Correction 2026-09-21: the owner has been established, and that is us.** The previous
      revision of this item claimed that there is no prompt in devtools and that the node
      is written by disp — both claims are incorrect. The author instruction —
      `governance/ops.py:479`, `_AUTHOR_DSL["decomposition"]`; the content contract —
      spec `2026-09-05-decomposition-node-conveyor-design.md`
      §3; disp is engaged only for `behaviour-spec`
      (`governance/runner.py:1568`). The first claim was derived from a failed
      search, the second from the fact that disp participates in
      the pipeline at all. A cross-repo request is NOT needed: its necessity is not
      established, and it goes to the neighbor only upon a specific change to its
      contract or consumer.
      The DSL itself defines "Subject" as prose literally (`then a prose paragraph
      (subject, boundaries)`) — the prose nature is declared by contract, not
      formed historically.
      Contract draft and owner review —
      `_cowork_output/proposals/decomposition-deliverables-contract/`.
      **Contract approved by owner 2026-09-21 and fixed in the canonical
      spec** — `2026-09-05-decomposition-node-conveyor-design.md` §3b.
      Trigger condition fulfilled, tag removed: item is actionable.
      Decisions on three open questions: (1) deliverable — a separate
      `statement`, describing the observable result, not the author's action and
      not the existence of a file; `kind` classifies, `id` links, `statement`
      obligates — kind and identifier alone allow referencing but do not
      say how presence is confirmed; (2) addressed reference —
      `acceptance#AC-07`/`design#<id>`, resolvable within the bundle; line
      numbers and heading text are not identifiers, an item without a
      stable ID needs one created; `traces_to` remains a document link,
      `sources` refines it for the deliverable; (3) the DT-DIALECT is versioned (`dt_contract_version: 2`),
      and the absence of the field does NOT prove legacy —
      the mode is determined by the declared version, otherwise "old bundle"
      would become a universal excuse.
      The link to the checklist is declared, not guessed by the bridge from path or
      similar text: path matching is the same proxy the contract rejects,
      only applied from the other side.
      Implementation must carry two regressions: DT-04 passes (a duplicate is not
      created, and its absence is proven by explicit link to an existing
      item), and the **mandatory failing example** — loss of a declared
      deliverable on transfer. Without the second, the transfer check would remain
      a self-assertion.
      **Delivery order is fixed** (owner decision 2026-09-21):
      guard and barrier → transfer and reference resolution → new authoring.
      "Any combination is safe" was incorrect: without the barrier the bridge would
      accept a bundle with declared `delivers` and silently lose it on render by
      the old contract. Each barrier is lifted TOGETHER with what makes it
      unnecessary, not before: the bridge barrier — in slice 2 together with transfer;
      the transitional default `RunState.allow_legacy_dt: True` — in slice 3 together
      with authoring that produces `dt_contract_version: 2`.
      **Slice 3 delivered:** the authoring prompt carries the version and `delivers`
      grammar (the closed vocabulary of kinds is DERIVED from the guard, not
      re-stated in a second place), the default is flipped to `False`.
      Lesson from slice 3: the dataclass default judges OLD `run.json` — on the
      `start()` path it is not visible at all, the coordinator always passes the value
      explicitly, and a mutant that reverted it survived. One rule for both
      inputs: absence (of version in document, of key in state) does NOT enable
      compatibility mode — otherwise it would be enough to present
      an older file.
      **Live acceptance passed 2026-09-21** — run
      `s6-op-resume-devtools-276-20260921-2c43e7` on the own repo, subject —
      real devtools#276. Three observations, each by judge verdict, not
      self-report of the model: live authoring produced version and 22 deliverables
      (14 with `covered_by`); gate accepted the output with 0 errors and 0
      warnings (`gate-findings.txt` was not created at all); delivery
      projected all 22 into the live `tasks.md` — 3 meta-lines, 8
      own items, 14 covered in 9 scenario items. Path:
      bundle-PR #296 → §I12 six nodes (#297–#308) → tasks-PR #309.
      Evidence: `docs/evidence/2026-09-21-dt-deliverables-live-acceptance.md`.
      Two acceptance findings — devtools#277 confirmed live (agent
      merge of finalize was rejected by the forge on all six nodes) and impractically
      long covered-deliverable annotation (owner decision).
      **§3b.6 delivered** (last): carrier — `restates: DEL-NN`,
      a declared link, not derived from similar wording. The guard judges
      structure (target exists, belongs to another DT, that one lies in the
      transitive closure of `depends_on`, chains are forbidden), semantic
      equivalence — review. In the checklist the repeat arrives as a CHECK and
      names the original task; the bridge may not assert "already done" —
      a graph edge speaks of order, not of result.
      Lesson §3b.6: the mutant "self-reference allowed" SURVIVED on the first revision
      of the test. Self-reference incidentally violates two other invariants, and the assertion
      was confirmed by the existence of ANOTHER finding where the same word was found
      by chance. The test is bound to the cause — the same class a second time.
      **Slice 1 delivered** (devtools#289): `dt_contract_findings` —
      DT-dialect version and `delivers` form, parameter `allow_legacy_dt`
      (signature default disabled: absence of version does NOT enable the mode,
      the operator enables it), plus fail-closed bridge barrier on declared
      version. Called from S4 gate (`GC-DT-CONTRACT`) — the operator's decision
      travels as state field `RunState.allow_legacy_dt` and flag
      `start --[no-]allow-legacy-dt`, so that `resume` judges the same
      document by the same rule. The previous revision of this item claimed
      that "the coordinator passes the decision to the guard and bridge equally" — this
      was incorrect: `task_bridge.deliver()` has no compatibility parameter
      at all, the bridge fails on the declared version as fact and knows
      nothing about the mode. Slice acceptance confirms ONLY version and form.
      **Slice 2 delivered:** `sources` resolution against the node index
      (`node_index` — a parameter WITHOUT default: `None` with the meaning "then don't
      check" would turn caller forgetfulness into silent disabling
      of the check), the `covered_by` link, bridge projection — meta-line
      `**Delivers:**` and checklist items from ONE set, post-conditions
      after render and after transfer §I11. The bridge barrier is lifted together with
      transfer, not before. The guard was left without file I/O:
      the gate reads files and builds the index.
      The mandatory failing example §3b.5 turned out not to be hypothetical:
      `covered_by` is verified against `scenarios` of THE SAME DT, while the bridge group
      is built from scenarios FOUND in the behaviour-spec — a scenario
      declared in DT and absent in the behaviour spec passed the guard
      and lost the deliverable silently.
      Lesson from slice 2: do not falsify the post-check after transfer
      through `deliver()` — a live transfer does not delete lines, and its failure would not
      be observed on any input. Wiring verified by injection at the
      seam (a substituted transfer drops the item), not by run color.
      Lesson from slice 1: the mutant "compatibility masks unknown version"
      SURVIVED on the first revision of tests — the run went red from an unrelated
      finding "delivers absent", and the assertion was confirmed
      by the existence of someone else's error. The test is bound to the cause.
      Separate request item (DELIVERED as `restates` field): projection must
      account for already completed work —
      `retention_days` is declared both in DT-01's subject and in DT-12's subject, and
      today's run already implemented it. Otherwise the obligation will arrive
      again as new work.

- [x] verify-DT in decomposition-bridge is enabled after verify-first delivery @id:decomposition-verify-first-unblock @owner:github:andrei-shtanakov @blocked_by:spec-runner#367
- [x] Accept the verify-first file-target contract (inbox devtools#201, slug: verify-first-file-target-contract-accepted; spec-runner TASK-015): bare `checked_by target: tests/x.py` without `::` — a legitimate `**Verifies:**` element (composition by adapter reporter, accountability rule + "at least one executed", asymmetry with node id), therefore in `task_bridge` remove "full selectors INTENTIONALLY" from the verify-DT render contract, `kind: manual` targets (documents) do not render into the group, probe to neighbor — on dict form (subset: only test file under adapter with `supports_file_targets`; directories/glob/non-test files — `validate` refusal) @id:accept-file-target-contract @owner:github:andrei-shtanakov — PR of this branch
  Source: `docs/architecture.md` spec-runner (after #457), devtools#201.
  Implementation of this item must also close the original incompatible contract
  devtools#159: no separate task for file→node-id transformation is needed anymore.
  Evidence: `task_bridge` passes file target as declared, excludes
  `kind: manual`; S4 and deliver read the vendored capability boundary of the
  adapter and require `path:line` for ExUnit before branch creation. Live-probe
  verifies pytest/ExUnit and refusal codes against the real spec-runner dictionary.

## Triage of open governance debt — 2026-09-13

> Owner decision: internal issues are accepted not as a line-by-line mirror
> of GitHub, but as closed workstream items. Each child issue remains
> open until merged evidence for exactly its requirement. Launch order:
> first fidelity review and active fail-honest supersede, then file-target
> #201; document-runner — before the next behaviour-authoring; residual
> bridge/waiver-minors — after #201, to avoid editing the same surface
> in parallel. Legacy-v1 debt has an explicit trigger and is not executed before it.
> All listed child issues are internal, without `inbox` label;
> the derivative acceptance ADR-ECO-006 does not apply to them. The only inbox
> here is #201, and its slug is on the line of its own checkbox above.

- [x] Fidelity of terminal review: the reviewer's tree matches the head diff, and the locally materialized head is verified by SHA before the paid call @owner:github:andrei-shtanakov @id:review-evidence-fidelity-wave — PR of this branch
  Sources and mandatory acceptance: devtools#136 (freshness materialized
  HEAD) and #166 (review-pr sees head-tree, not base). One workstream for the
  common cause "trusting checkout instead of SHA", but a separate regression test
  for each entry point; eliminating one does not close the other.
  Evidence: `accept-pr` compares the returned `git rev-parse HEAD` with
  `headRefOid` before `changed_paths` and paid review-kit; direct
  `review-pr.sh` reads exact head from a temporary detached worktree, executing
  kit/prompt/schema from the trusted source checkout, and removes the worktree on
  any exit. Regression — `tests/test_governance_accept_pr.py`,
  `tests/test_governance_ops.py`, `tests/test_review_pr.py`.

- [x] Residuals of document-pipeline authoring of behaviour node: align doc-checklist with DSL gate, define self-target anchor and make re-run idempotent @owner:github:andrei-shtanakov @id:behaviour-document-runner-residuals — live run 2026-09-15 (spec-runner#480, `docs/evidence/2026-09-15-need-stage-live-run.md`): disp converged in 2 rounds, pins in run.json; two config/tree defects — PR #248, #249
  Source: devtools#204 after merged PR #203. Before implementation verify the
  existing pipeline-dir contract by disputatio code and choose exactly one
  retry/resume path; do not substitute a stub-test for a live paid run in the evidence inventory.
  Code — PR #242 (checklist B0 from `_AUTHOR_DSL`, self-target anchor in XDG,
  slug and anchor pin in run.json, resume only for a pipeline started by this run,
  manual exit from pin) + canonicalization follow-up of anchor; #204
  closed with evidence. Checkbox — after a live behaviour-authoring run
  through disp (next — stage E2), not by stub-tests.

- [x] Fail-honest tasks re-publication: state transfer, bundle composition and removal of the replaced branch give distinguishable confirmed outcomes without silence and traceback @owner:github:andrei-shtanakov @id:tasks-supersede-fail-honest-wave — devtools#177: PR #207; #168/#181: PR #208; #175: this PR
  Sources: devtools#177 (first distinguish ops facts and inaccessible base),
  #168 + #181 (unified composition guard for missing directory and all
  entry points), then #175 (do not hide unconfirmed branch removal;
  use the distinguishable result of #177). DONE — only with separate
  regression/evidence for each of the four classes.

- [ ] Legacy-v1 re-publication tails: fail-closed for completed without PR, honest trace reconcile→abandoned before no-op and mandatory §I8-check on stray `.md` @owner:github:andrei-shtanakov @trigger:"before the next legacy-v1 workstream re-publication" @id:tasks-supersede-legacy-debt @epic:eco.dark-factory
  Sources: devtools#170, #171 and #173. These are rare emergency inputs, not
  the current v2 path with `content_anchor`; before the trigger the item remains waiting, but
  is not lost in the GitHub scatter. devtools#169 is intentionally not included here:
  there is no behavior defect, the optional API-refactor is closed as not planned.
  2026-09-27: #170 closed by a separate PR (fail-closed, like a normal
  delivery). #171 and #173 — subjects of live acceptance of waves (bundles
  `workstreams/i5-traceless-noop-after-abandon-20260923/` and
  `workstreams/stray-md-disables-i8-for-legacy-v1-20260922/` approved) and
  are executed by the pipeline on their own specs, not by manual fix (owner
  decision 2026-09-27; manual attempt — closed PR #438).

- [x] Execute the approved tasks-spec stray-md-disables-i8-for-legacy-v1-20260922 (devtools#173) with spec-runner on devtools itself: tracked `spec-runner.config.yaml` (integration_pr, spec_governance strict, harness_guard strict, tests with `--group governance`), then `run --strict`, integration-PR through the review circuit and `make accept-pr` (owner decision 2026-09-27) @owner:github:andrei-shtanakov @id:stray-md-tasks-run @epic:eco.dark-factory
  Executed 2026-09-27: config PR #441, run `completed=3 failed=0`, integration-PR #443 → `ae075cc`; devtools#173 closed.
- [x] edge-check of the wave does not overpay for edges with unchanged D9 key and last PASS: repeat after ERROR/FAIL of one edge (`stopped_review` → `resume` → `run_level`) re-checks only edges without an active PASS on the key (edge-check spec D10/D11 §6.2); negative twins — new key, ERROR, last FAIL, bundle edit (devtools#445; predecessor devtools#276 closed — S6 removed in S13, `f42c00b`) @owner:github:andrei-shtanakov @id:edge-reuse-by-result-key @epic:eco.dark-factory
  Done in-place (without bundle, owner decision 2026-09-28): `run_check` received a `lookup` hook before the model call, the coordinator reuses an active PASS attempt of the key; probe `run_level` — 1 model call instead of 2.
- [x] ~~`**Touches:**` in tasks-spec tasks (inbox devtools#474, slug: tasks-touches-field; from: spec-runner#601)~~ @owner:github:andrei-shtanakov @id:tasks-touches-field @epic:eco.dark-factory — NOT DOING: #474 closed as not planned 2026-10-04 per spec-runner responses
  Accepted 2026-09-29; the bridge does NOT output the line until there is an authoritative complete source. Measurement: DT `delivers` — not at file level (kind module/capability/document, `sources` — bundle nodes), file-level in DT only partially (`verifies`, `checked_by` — tests), editable production code is not declared anywhere. Incomplete Touches is worse than absent (preflight fail-open on absence, block on declared). Awaiting spec-runner response in #474: (1) absence of line = skipped? (2) is Touches verified against the actual task diff? If "yes" on (2) — optional field `touches:` in DT-dialect, bridge transfers literally; if "no" — do not output.
  spec-runner response 2026-10-04 (code master b22d967): (1) yes, fail-open — but this is only preflight pre-diagnostics; (2) **no** — `Touches` is not verified against the actual diff anywhere; (3) harness-paths are caught by tripwire #64 regardless of `Touches`, but only with `harness_guard: strict` and only around the GREEN call (RED/verify-first and `post_done_hook` edits are not covered — these gaps spec-runner records on its side). By the rule above — do not output the line: there is no complete source, the declared is confirmed by nothing, TASK-022 class protection is provided by `strict`, not by `Touches`.

- [x] Reuse of PASS edge-check — binding to coordinator record (devtools#469 p.1) @owner:github:andrei-shtanakov @id:edge-reuse-hash-binding @epic:eco.dark-factory — removed as already completed (owner decision 2026-09-29)
  Measurement before code: `_reusable` already requires TWO consistent artifacts — the edge file and the `ledger.jsonl` row with the same D9 key and attempt, `PASS` (D10); blind injection of a file is not reused in its own or another run. A file hash in the same ledger would add nothing — one falsifying the row would also write the hash. Test table: `test_blind_edge_file_without_ledger_line_is_rechecked` (file without row), `test_reuse_falls_back_to_a_check_when_the_edge_file_moved_on` (different attempt), `test_reuse_only_under_the_same_key_and_a_last_pass` (FAIL; consistent PASS pair — reused). **Local ceiling:** beyond two artifacts local protection does not grow — everything the runner writes can also be written by the agent. Binding to published evidence on GitHub was rejected: observability is already there (evidence-commit + ai-prosto review), the cost is a network read and a new failure mode on resume. Next step — sandbox (below).
- [x] Author agent sandbox — boundary of the author call's writes (devtools#469 p.2; next item after removal of p.1): Seatbelt/`sandbox-exec` on macOS with writes only to the node's working directory, container/separate uid on VPS; formalize as a tasks-spec, not an increment @owner:github:andrei-shtanakov @id:author-agent-sandbox @epic:eco.dark-factory
  spec-runner executors — the neighbor's zone: spec-runner#600.
  **v1 closed 2026-10-13** (claude path on macOS; tasks-spec `spec/author-agent-sandbox-tasks.md`, design `docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md` rev 3.1, #594): protected chain H1 (#596), code TASK-001–006 (#597–#602), admission of claude 2.1.296 (H2 #603), live acceptance TASK-007 (#604, #605, protocol #607, #608), documentation TASK-008. **Sandbox with limited guarantees, not full isolation** (§17): reads, network, GitHub API via found tokens are not restricted; protection — against the author agent during the call and its descendants, not against an intentional PR to unprotected runner code (Q2, §19 p.3). VPS — not a container: authoring is not available there, failure before call (§13). Outside v1, in separate slices (not filed): disp, codex and other harnesses (currently fails at the boundary).

- [ ] Authoring sandbox — disp slice: boundary around disputatio agent subprocesses, coordinator remains trusted @owner:github:andrei-shtanakov @id:author-sandbox-disp @trigger:"authoring via disp is needed (`--author-backend disp`)" @epic:eco.dark-factory
  Currently `author_backend=disp` — failure "disp outside v1" at the launch boundary (`docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md` §11, §13): under the wrapper the entire disp process would end up, and its coordinator writes to `.git` of the target. Separate design, own live acceptance.
- [ ] Authoring sandbox — codex slice: isolation check and harness state (`~/.codex`, `CODEX_HOME`), own admission @owner:github:andrei-shtanakov @id:author-sandbox-codex @trigger:"authoring is needed not on claude (claude subscription limit or owner decision)" @epic:eco.dark-factory
  Currently authoring with any harness other than claude — failure at the launch boundary (Q1, `docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md` §13; measurements §8/S2). Codex review and interactive work are not affected. No automatic substitution of codex for claude is introduced.
- [ ] Authoring sandbox — bundle reads by the runner through a safe primitive: source layer, neighboring nodes, subject edge-check, stamp @owner:github:andrei-shtanakov @id:author-sandbox-bundle-safe-reads @trigger:"first case of a symlink or FIFO in the bundle, or decision to extend sandbox guarantees beyond v1" @epic:eco.dark-factory
  Limit §17 p.10 (`docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md`): the runner reads these files through the normal path (including `governance/edge_check/coordinator.py` follows symlinks before checking the copy); they are not written to the agent, but a symlink or FIFO that arrives via a merged PR is not filtered. Hardening, not v1.
- [ ] Authoring sandbox — Apple Events: prove closure of event delivery from under the profile or close with an explicit prohibition @owner:github:andrei-shtanakov @id:author-sandbox-apple-events @trigger:"a way to provably verify delivery appears, or decision to extend sandbox guarantees beyond v1" @epic:eco.dark-factory
  Limit §17 p.7 (`docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md`): under the prefix mach-prohibition Apple Events receive no response (admission probe 2.1.296 — "no response"), but hanging ≠ absence of delivery; other XPC services are not enumerated (`allow default`).

- [x] Tasks-spec draft does not carry a new `upstream_hashes` pin (inbox devtools#467, slug: tasks-draft-pin-vs-dec-008; from: spec-runner#426) @owner:github:andrei-shtanakov @id:tasks-draft-pin-vs-dec-008 @epic:eco.dark-factory — PR of this branch
  Owner decision 2026-09-28 — variant 1 (DEC-008 is not touched): first delivery and NSD — without pin, re-publication transfers the pin of the delivered revision, pin is set only by `spec approve --profile`. Pre-check on spec #171: draft without pin — `spec-runner validate` 0/0, approve with profile pins the current blob itself, steward stale-check does not look at drafts.

- [x] Replacement of the rejected first tasks-spec delivery: ledger state "no successful delivery" (NSD) and the `--supersede --replace-revision 1 --reason …` flow on PR v1 closed without merge; spec `docs/superpowers/specs/2026-09-28-v1-closed-pr-redelivery-design.md` (rev 3.1, 3 rounds of local review), plan `docs/superpowers/plans/2026-09-28-v1-closed-pr-redelivery.md`; Q-1 (gate "closed by human") — owner decision; first live acceptance — devtools#171 (PR #373) @owner:github:andrei-shtanakov @id:v1-closed-pr-redelivery @epic:eco.dark-factory
  Implementation Tasks 1–5 — PR #455 (c3e361f). Live acceptance (Task 6) passed 2026-09-28: flow on run #171 → tasks-PR #456 (revision 2, `nsd: true`, `tasks_version: 1`, gate Q-1 passed without `--owner-confirm` — #373 was closed by the owner) → approve-stamp #459 → spec-runner run 3/3 → integration-PR #463 (e1db2cd); #171 closed. Additionally: #457/#460 (run config), spec-runner#593 (`executable_of` and flag values).

- [x] Governance contract wording and protective checks brought to actual guarantees without extending runtime mechanics @owner:github:andrei-shtanakov @id:governance-contract-truth-batch — PR #239 (#182/#185/#195/#237, agent-merge 61e1e2f) + PR #240 (#184, harness, merged by human 592393b); all five issues closed with evidence
  Sources: devtools#182 (blob-anchor boundary), #184 (`merge-pr.sh` — policy
  and defense-in-depth, not security boundary), #185 (base movement was not
  verified; #237 — same `else` branch: ABSENT of the tip after D1) and #195 (two known guard blind-zone gaps). This is one small
  batch, but #195 must retain negative self-check: a prose fix alone is not
  sufficient for it.

- [x] Residual decomposition/task_bridge debt: legacy graph, verifies-parser and waiver contract brought to one executable form after file-target cutover @owner:github:andrei-shtanakov @id:task-bridge-residual-debt-wave — runtime PR #214 + contract/test-only PR of this branch
  Sources: devtools#123 (remaining linearity of the legacy graph; already-closed
  Traces/owner_role not to be redone), #162 (three local verifies residuals),
  #198 (three waiver-projection residuals) and #200 (false comments +
  non-hermetic probe). Acceptance must distinguish runtime fixes, contract
  clarifications and test-only changes; access to the neighboring spec-runner in ordinary
  pytest does not become an implicit mandatory dependency.
  Runtime sub-wave #123+#162 — PR #214: legacy Feature-sections
  diverge as independent branches and join in a featureless task;
  verifies-parser does not count an orphan path or Markdown prose as an executable
  group and reports both permitted indent forms. Contract/test-only
  sub-wave #198+#200 — PR of this branch: actual waiver carriers are described
  without removed claims, author-prompt is pinned to the class dictionaries and
  sanctions, both neighboring probes require explicit opt-in and have a hard timeout.

- [x] Base verdict pin: `merge-pr.sh --expect-base` to verify against the live tip of `origin/<base>` (`git/ref/heads`), not against `baseRefOid` — the forge's snapshot of the PR base that does not move without update-branch (false failure "base moved" on live acceptance E1, spec-runner#512, three rounds in a row); `accept_pr` diagnostics on code 5 also switches to live tip; after that re-running acceptance with unchanged merge-base inherits the verdict on `head + fp` for free (already in review-pr.sh) — automatic repeat (D2) is only introduced upon observing a live race; auto-update-branch is not introduced @owner:github:andrei-shtanakov @id:merge-base-live-tip-fp-reconcile — spec #234/#235 (accepted), D1 — PR #236 (merged by human 9b58582), #223 closed
      Source: devtools#223. Design — `docs/superpowers/specs/2026-09-15-merge-base-live-tip-design.md`
      (accepted 2026-09-15): D1 — now a separate PR; D2 — do not implement until
      an observable race; D3 — without update-branch; D4 — do not introduce, review
      scope fixed in CLAUDE.md by this same PR. D1 edits `merge-pr.sh` (harness-path and
      authority-root): review from trusted tree, merged by human; D2 —
      normal path. Acceptance: injection of `baseRefOid ≠ live tip` (merge passes) and
      `baseRefOid == base0` with moved tip (code 5 diagnostics),
      live scenario of two parallel PRs without update-branch and without a second
      review.

## Pipeline development plan "interview → implementation" — accepted 2026-09-13

> Source: prograph-vault `authored/notes/2026-09-13-pipeline-interview-to-implementation-plan.md`
> (PR vault#126, merged by owner 2026-09-13). Here — only items where
> the change owner is devtools: E0.6 (durable governance-state) and E1 (pipeline
> entry from discovery-brief). The state inventory of spec-runner went to
> inbox-issue spec-runner#478 (slug `executor-state-inventory`) — this is not
> an item of this plan (ADR-ECO-006). Order per plan §4: E1 after items
> 1–3 of the governance-debt triage (fail-honest supersede already closed by PR #209),
> because both pieces of work edit task_bridge and S2.
> Invariant §2.2: a result needed for continuation, verification or
> reproduction of a run does not exist only on the operator's machine.

- [x] E0.6a Ledger recovery of spec-loop from GitHub facts: repeating `make spec-loop` by (repo, subject) without `out/governance-runs/` finds the bundle-PR by branch prefix `spec/<slug(subject)>-*-behaviour` (ws-id carries the start date, without the ledger it is known only from the branch name; multiple matches — fail-closed, `--ws-id` required), node statuses — from bundle frontmatter, tasks-PR — from the branch (durable reconciliation already exists); acceptance — R3 run continued after deleting `out/governance-runs/` (the only ledger location; `.steward/` in the target repo is transient and carries no durable state) @owner:github:andrei-shtanakov @id:durable-governance-state-ledger
      Scope limited to R3 state (plan §3 E0.6). What is not recoverable from
      GitHub facts — name explicitly in the report, not silently: fail-closed with
      a hint about which fact is absent.
      Delivered devtools#211. Live acceptance 2026-09-13: in an isolated
      temporary clone and with empty `RUNS_ROOT`, real R3
      `real-llm-provider-adapters-20260907-d0844e` from kapelle#76 was recovered, the repeated
      S8 completed with `exit=0`, the existing tasks-PR kapelle#77 found
      by reconciliation; external mutations by smoke-harness are prohibited and were not
      attempted.
- [x] E0.6b S8-verdict travels inside the same cycle's tasks-PR: `deliver` places `out/governance-runs/<run-id>/s8-gate-verdicts.jsonl` (gate-verdicts/v1; the original gate write location `.steward/gate_verdicts.jsonl` in the target repo root is cleaned up after S8) in `workstreams/<ws-id>/evidence/` in the same commit as the tasks-spec; a separate evidence-PR is not created, the tasks-PR has no own S8 (terminally) @owner:github:andrei-shtanakov @id:s8-verdict-in-tasks-pr
      Order in code: `resume` → `completed` (S8 inside) → `deliver`
      (`governance/spec_loop.py`). Edits `task_bridge` — therefore after
      #201, like all other bridge edits (triage 2026-09-13). Alternative
      without writing to repo — check run on the bundle merge sha — was not chosen.
      Delivered in PR of this branch: standard `deliver_for_run` fail-closed reads
      verdicts from ledger before write-ahead delivery, and `deliver` transfers
      exact bytes in one `commit_paths` together with tasks; a direct legacy call
      without run-context preserves the previous contract.
- [ ] E2 Need stage is invoked by the run, customer route: `spec-loop --need --frame customer --stakeholder <role>` — `start` through port `Ops.discovery_*`, persistent `waiting_interview` without branch/worktree/authoring, pause prints the exact `discovery answer` command (answers — human, outside spec-loop), `status` 0 → `brief` in tmp → `inspect_brief` → `os.replace` → `state.brief` → S1 per E1; `stopped_interview` resumable; recovery `--session` only for orphans; `--new-run` only for runs before S1; transport contract with synthetic code 1; live acceptance with a real stakeholder @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:spec-loop-need-stage
      Design — `docs/superpowers/specs/2026-09-15-need-stage-design.md`
      (agreed by sections 2026-09-15, owner decisions D1–D6). Tests by
      layers runner/spec_loop/RealOps + opt-in smoke with real discovery;
      negative controls on three guards. Live run evidence — spec §9.
      Code — PR #246 (branch feat/need-stage; Tasks 1–11 of the plan, opt-in smoke
      `DEVTOOLS_DISCOVERY_SMOKE=1`); checkbox — after live acceptance §9 of spec
      with a real stakeholder.
      Live acceptance 2026-09-15/17 on spec-runner#480 — evidence
      `docs/evidence/2026-09-15-need-stage-live-run.md`: Need stage and path
      up to S5 worked without manual interventions; disp-authoring converged;
      S3–S6 (eight rounds of terminal bundle review, three out of four
      findings from round 8 remained unprocessed until the manual merge) and S7/S8-
      reconciliation after agent-merge #253 brought the run to `completed`
      (S8 authoritative gate exit=0). Four devtools defects merged (#248,
      #249, #250, #253 — resume did not reconcile PR spec-runner#522,
      merged manually by a human from `stopped_review` bypassing S7, 4 review
      rounds). By the letter of §9 the acceptance is NOT complete: `waiting_human_merge`
      not passed by the runner, tasks-/approval-PR not created, approved
      tasks-spec does not exist — the checkbox remains open until the owner's decision.
      Leftovers from round 8 were addressed 2026-09-18 (evidence, section "Round 8
      leftovers"): two out of three findings closed in spec-runner — the
      `restore` rule (#524 `312d7f0` + #526 `ef8b32e`) and the guard failure type
      (#524); the third (`doctor`) not closed, moved to spec-runner#525.
      Review of the rework found two more defects beyond round 8 that had already been in
      master: a false assertion in Must FR-05 and an uncomputable criterion for step
      5 — both fixed in #526, the key was a closed list of subcommands
      plus an acknowledged checkpoint with a mechanical completeness guard. Accepted
      **Owner's decision 2026-09-20 accepted: §9 split (spec revision 6).**
      Half "Need stage works" deemed fulfilled by this same run (§9.1); the
      checkbox closes with the §9.2 tail —
      `@id:s7-control-run` below. The end-to-end criterion "no artifact created
      by hand" is not checked off: §9.3, trigger — the first external polygon
      project. Basis — vault note `2026-09-20-pipeline-and-polygon-decisions`.
      Accepted
      by the owner gap (silent loss of an edit on death in the checkpoint
      delivery window) — spec-runner#527. Cost of the rework: 14 paid
      terminal review rounds (5 on #524, 9 on #526).
      Diagnostic leftovers from review #246 closed 2026-09-20 (devtools#247,
      PR of this branch) — they did not change the state machine behavior, but both
      fixes remove a false message. The findings file is now removed ON ENTRY
      into the STAGE, not in code branch 20: its existence IS the sign
      "current stop is a findings-stop", and the previous file was printed as
      the reason for someone else's stop. Enumerating invalidating transitions (as
      the ticket proposed) would mean maintaining an inventory; the entry into answer processing —
      my first attempt — is also incomplete, it is bypassed by the shortcut
      `_interview_poll` → `_interview_publish` after brief 10/11 (review finding
      on PR #274). Stage entry is the only point through which all routes pass.
      The Need stage stop hint is consolidated into one function
      `_report_interview_stop`, called by both the dispatcher and the start path:
      previously start went to `_report_state` and advised `behaviour-run
      resume`, though there is nothing to resume — `discovery start` returned 1/2 and
      the session does not exist. From `_report_state` the list of
      resumable statuses was also removed: it went stale silently when E2 added
      `waiting_interview`/`stopped_interview`. Consolidating two texts into one
      function made the branch order an assertion (previously held by
      code structure), so the orphan is checked first and that is enforced by a
      test: while no session exists, "answer the findings" is advice into a void.
      The need-stage spec was updated to match: the file deletion is no longer
      tied to transition 20 either in the §5.1 table or in §5.3.
- [ ] E2 Engineer route of the Need stage: `--frame engineer --traces-to <approved customer-brief>` — preflight with explicit `status: approved` check, durable upstream copy in `brief-input/00-discovery/` with `upstream_blob`, `discovery_start(..., upstream_path)` on the copy; route refuses before run-id while not implemented @owner:github:andrei-shtanakov @epic:eco.dark-factory @blocked_by:todo://devtools/spec-loop-need-brief-human-merge-live @id:spec-loop-need-engineer-route
      **Spec revision 7 (2026-10-08):** route — per §11 of the need-stage spec
      (variant A: engineer as a separate run, `--approval-pr`, proofs
      only via the forge, write-ahead id, run locking); plan —
      `docs/superpowers/plans/2026-10-08-need-stage-engineer-route-plan-{a,b}.md`.
      Checkbox — after live acceptance §11.8 (provenance guarantee — only
      engineer `--need`; non-recoverability after losing `start` response before
      discovery#63 — accepted limitation).
      **Partial live acceptance §11.8 — 2026-10-10**, evidence
      `docs/evidence/2026-10-10-engineer-route-live-run.md` (sandbox
      `andrei-shtanakov/spec-loop-sandbox`, subject "CLI with `--version`", owner
      answers in role). Passed: customer `--brief-only` → brief-PR →
      `brief-approve` → engineer `--need` up to E1, both negative controls.
      Criterion clarifications per owner's decision: E1 fulfilled, authoring S1 not
      started (no `profiles/team-exp.yaml` in target); second negative control —
      a merged PR of invalid composition (`pr_files`), not a real bundle-PR.
      **Checkbox open (owner's decision 2026-10-10)** pending the remaining live
      step — item `@id:spec-loop-need-brief-human-merge-live` below: the brief-PR
      of this acceptance was merged via web UI, brief-PR review and ticket check in
      `human-merge.sh` have not been executed live. No new interview is
      started just for this — waiting for the nearest real brief-PR. Open defects
      from acceptance: #576, #577, #580.
      **Unblocked 2026-09-18.** Was waiting for discovery#49 item 1 (upstream
      acceptance on `start --frame engineer`); neighbor delivered it with PR discovery#50
      (`49dbc2a`, master) together with item 2 — the producer item
      `todo://discovery/orchestrated-start-upstream-and-session-id` closed.
      Item 3 (session metadata in envelope) was not taken into scope by the neighbor — an improvement,
      not a blocker.
      Three discrepancies between what the neighbor delivered and the accepted design
      (`docs/superpowers/specs/2026-09-15-need-stage-design.md`, §5.6 and D6),
      which the implementation must account for:
      1. The name of the durable copy inside the session — **fixed `upstream.md`**, not
         `<basename>` of the source: if basename matched the name of the final
         brief `traces_to` would resolve to the brief itself — GC-16 green, and
         GC-05(engineer) would compare the document against itself (silent false
         pass). Source provenance remains with the caller
         (`interview.upstream_blob`), the name inside the session is no longer informative;
         `brief --out .../upstream.md` for such a session is rejected by the neighbor.
      2. The neighbor validates the source **before** creating the session (`schema:
         discovery-brief`, `interview.frame: customer`, `status: approved`,
         zero error-findings `gate_check`). devtools preflight is not cancelled —
         failing before run-id is cheaper — but it is no longer the only one, and the
         refusal text must not assert otherwise.
      3. `--session-id` removes the orphan class "session created, record did not
         make it" by design: the caller writes the id write-ahead. The emergency
         `--session` entry after this is only needed for sessions created without a
         caller-assigned id.
      The `ENGINEER_BLOCKED` refusal text ("engineer route is waiting for discovery#49",
      `governance/ops.py:28`, `governance/spec_loop.py:246`) names a closed
      ticket: the refusal is correct, but the reason in it is not. Fixed together with the route
      implementation, in the same PR.

- [ ] Live acceptance E2 remainder (§11.8): on the nearest real brief-PR — brief-PR review → `make human-merge ARGS='<repo> <PR>'` with ticket check (`brief_merge_check`) and merge pinning the verified head SHA → append result to evidence; after that — close E2 of the engineer route with a separate change @owner:github:andrei-shtanakov @epic:eco.dark-factory @trigger:"nearest real brief-PR" @id:spec-loop-need-brief-human-merge-live
      Partial acceptance 2026-10-10 (`docs/evidence/2026-10-10-engineer-route-live-run.md`)
      did not pass this path: sandbox brief-PR #1 was merged via web UI.
      The signature was confirmed by forge facts in `brief-approve`, but the live path
      `human-merge.sh` for `brief/*` (§11.3 item 6, §11.10, T50/T50a) — is in E2 scope
      and has not been verified. No new interview is started just for the check
      (owner's decision 2026-10-10).

- [x] Approval contour of the discovery brief: name the act by which a brief receives `status: approved`, and where it is signed @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:discovery-brief-approval-act — act agreed; remainder — live check `@id:spec-loop-need-brief-human-merge-live`
      **2026-10-08:** "the neighbor has no approve subcommand" is outdated — discovery#57
      delivered `discovery approve`. Remaining on our side — brief-PR with
      a ticket (`make brief-propose`), `make brief-approve`, ticket check in
      `human-merge.sh` (§11.3, §11.5 of the spec); closes together with engineer-route.
      Today the customer → engineer chain within a single run relies on
      manual frontmatter editing: `--need` releases a brief with `status: draft`
      (D5 of the need-stage design — it does not automatically become `approved`),
      and the neighbor's `start --upstream` accepts **only** `approved` and checks
      this before creating a session. In live acceptance E1 (phase B,
      `docs/evidence/2026-09-14-discovery-brief-spec-loop-run.md`) the owner's approval
      came as a message in the session, and `status`/`approved_by`/
      `approved_at` was written by the agent — meaning the signature was made by the same hand
      it was supposed to constrain.
      D5 promised "a separate explicit approval act, a separate TODO contour" —
      the contour was not created: neither here, nor in `discovery/TODO.md`, and the neighbor
      has no `approve` subcommand (`discovery/src/discovery/cli.py` — four
      subcommands: start/status/answer/brief).
      **Owner's decision 2026-09-20: the act is merging the brief PR with the
      human account, frontmatter fields mirror `merged_by`/`merged_at`; the brief
      contract does not change — it already declared this (`approver` = git handle
      of the human who confirmed the PR-merge, C2 REQ-402 + mirror rule).
      Code belongs to the producer**, not us: one frontmatter writer,
      the mirror rule is declared in the discovery contract, and in the polygon
      run model there may be no run at the moment of approval at all. Per
      ADR-ECO-006 ticket **discovery#55** was filed (`slug:
      brief-approval-act`) — we do not edit the neighbor ourselves; here
      the merge trigger (`human-merge.sh`), the preflight refusal, and
      the vendored read-side gate remain. Basis — vault note
      `2026-09-20-pipeline-and-polygon-decisions`, decisions 2 and 8.
      Does not block code — makes the engineer route unreachable without manual
      file editing.
      **2026-10-11, verification against owner's decision:** act choice is closed. The act —
      a human merge of a special brief-PR with an approval ticket
      (`make brief-propose`, ticket check in `human-merge.sh` for
      `brief/*`); `discovery approve` (discovery#57) reflects this act in
      the brief envelope. Code merged (#571/#572/#573, need-stage spec §11).
      What remains open is not the act choice, but the live check of the path
      `review → make human-merge` — item
      `@id:spec-loop-need-brief-human-merge-live` above.

- [ ] Write-ahead session id for the customer route too (currently — only engineer, §11.4.5; customer stays on `--session`, §5.3) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:need-customer-write-ahead-id
- [ ] `--repropose` brief-PR: a new proposal when the previous one was closed without merging or its policy pin is stale (§11.10 Q4, outside E2) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:brief-repropose
- [ ] Known gap: E1 `--brief` with a ready engineer brief checks only `status: approved` on the upstream, not the signature provenance (§11 guarantee — only engineer `--need`, §11.10 Q5) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:e1-brief-engineer-provenance
- [ ] Attaching an existing engineer session by the accepted upstream fingerprint instead of stopping at `session_unverifiable` (§11.4.5) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:need-engineer-session-attach @blocked_by:discovery#63
      Live measurement 2026-10-08 (smoke T52): two simultaneous `start` calls with one id
      gave `[20, 20]` in two out of three runs — the reservation completion race at the
      neighbor is real (discovery#63 item 3); our run locking closes it
      only for our own processes.
- [x] S7 tail control run: a cheap `spec-loop --brief` on a tiny subject proves §9.2 of the need-stage spec — the runner ITSELF reached `waiting_human_merge`, the bundle-PR merge was done via `make human-merge` (human account from `AUTHORIZED_APPROVER_ACCOUNTS`, login check), `resume` confirmed the fact and transitioned to S8, S8 `exit=0` (not `merged_unverified`), a draft tasks-PR was created, an approved tasks-spec was obtained; negative control — merging bypassing the runner reconciles via `_reconcile_pr_merged_out_of_band`, not silently lost @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:s7-control-run — run `review-pr-unreachable-base-coverage-20260921-3f8af3`, PR of this branch
      **The standard path proven live.** Subject — a real open tail
      `@id:review-scope-unreachable-base-coverage`, input `--brief`, target —
      clone `out/live/devtools-s7`. The runner ITSELF reached
      `waiting_human_merge`; bundle-PR #314 merged by human
      (`merged_by=andrei-shtanakov`, head pinned); `resume` confirmed
      (`merge: completed`); S8 `gate-authoritative exit=0`, not
      `merged_unverified`; draft tasks-PR #328; tasks-spec `approved` v2,
      `approved_by: andrei-shtanakov`, `validation: pass`. Path §I12 —
      six nodes, #316–#327.
      **Negative control NOT reproduced live** — agreed deviation
      (owner's decision 2026-09-21): instead of a live bypass, three
      regressions on a pinned SHA `81d0bae`
      (`test_resume_from_stopped_{review,author,gate}_pr_merged_out_of_band_runs_s8`,
      3 passed). Therefore the wording "§9.2 proven entirely live"
      is INCORRECT and must not be used: the live bypass remains
      unverified.
      Round 1 stopped at S4 with five `GC-DT-CONTRACT` findings — the charter
      was not addressable in `delivers.sources`; fixed by PR #313, no separate
      open item required. Other run findings are created below. Evidence: `docs/evidence/2026-09-21-s7-control-run.md`.
- [x] Procedure §I12 names the scope attestation step: a finalize-PR is not sent to a human due to a missing approving review @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:finalize-approving-review-step — PR #331
      Observed defect (S7 run, 2026-09-21; earlier — spec-runner
      chain 2026-09-20): the repository rule requires one
      approving review, the finalize-PR author is the account that launched
      the mechanism, and it cannot approve its own PR. A fresh PR has no approval
      ever: six code-4 rejections from six nodes, both runs.
      The mechanism named humans as the fix ("human merges"), and
      devtools#277 generalized this to "agent merge is unreachable by
      design". The generalization is incorrect: the fix is a free scope attestation
      (`review-pr.sh`, prose-only published without calling the model), after
      which the same agent merges itself — in S7 all six nodes passed this way.
      The defect was PRECISELY that the step was missing from the procedure.
      ADR-ECO-011 D5 requires no changes: it states the truth.
      The approval presence check is PRELIMINARY: it predicts
      one rule, and the forge resolves the merge entirely, so "approval
      exists" does not promise a merge and code 4 remains possible under other
      rules (rulesets).
      Closing criterion: `--approve-node` when no active approval exists
      does not attempt a merge, saves the PR, and names three things —
      the PR number, the attestation command, and the retry command; the retry continues
      THAT SAME finalize-PR and merges. Regression reproduces both outcomes,
      plus fail-closed on an unreceived review list and non-accounting of
      `APPROVED` overridden by a later `CHANGES_REQUESTED`.
      Auto-trigger of attestation on `spec/*-final` branches (to eliminate the
      extra command too) — a SEPARATE item, intentionally not taken here.
      **Closed by PR #331** (verified 2026-09-22 by regressions, checkbox was not
      set by that same PR): `--approve-node` without active approval does not
      attempt a merge and names the PR, attestation command, and retry
      (`test_finalize_without_approving_review_names_the_attestation_step`),
      retry merges the same finalize-PR (`…_merges_after_the_attestation_appears`),
      unreceived review list — fail-closed (`test_unknown_review_list_is_fail_closed`),
      `APPROVED` under a later `CHANGES_REQUESTED` is not effective
      (`test_changes_requested_over_earlier_approval_is_not_effective`). The second
      half of devtools#277 — `human-merge.sh` under rulesets — was not covered by this item
      and remains in the issue.
- [ ] `atp-platform-testing` catches up the review-kit to the current upstream — by two-phase re-vendor of the full composition, BEFORE resuming development in it @owner:github:andrei-shtanakov @epic:eco.tooling @id:atp-platform-testing-kit-catchup
      Excluded from the devtools#292 wave by the owner's decision 2026-09-21: the repo
      is dormant (zero open issues, last commit 14.09), and the update
      is disproportionate to the urgent coverage fix for the other 21.
      State on 2026-09-21: pinned to `steward @ a2d7e71` (14.09, wave
      devtools#228), two releases behind — missed both `0a98f23` (19.09).
      The copy is CORRECT to its pin (`checksum` matches): this is falling behind
      upstream, not copy drift.
      Scope — not "two files plus two PIN lines" as for the others:
      FOUR out of six "unchanged" members diverge
      (`build-prompt.sh`, `collect-context.sh`, `checksum.sh`,
      `harness-claude`), and `prose-paths.env` is entirely absent. Therefore
      two-phase per the transitional member rule: PR-1 — the
      `checksum.sh` inventory with a `?scripts/review/prose-paths.env` line, PR-2 —
      the file and its `PIN` line; otherwise the base-checker goes red in the window between
      steps. Single-phase re-vendor is NOT suitable here.
      Consequence while the item is open: the rule about agent instructions
      (`.claude/*`, `.agents/*`, `CLAUDE.md`, `AGENTS.md` in `CODE_OVERRIDE`)
      does NOT apply to it — such branches still go under prose and
      receive no verdict.
      Closing criterion: all eight kit members are byte-for-byte equal to the current
      upstream of steward, `checksum.sh` from upstream gives 0, and the probe
      `local.sh --fingerprint-only` on a branch with only `CLAUDE.md`
      stops giving code 5 (control: a branch with only `docs/*.md` still
      gives it).
- [x] `AUTHORIZED_APPROVER_ACCOUNTS` survives process boundaries: §I12 node approval is not lost because the merge and the signature check were run from different windows @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:approver-allowlist-process-boundary — PR of this branch
      Observed defect (S7 run, 2026-09-21): candidate #315 merged
      by the account from the allowlist correctly, but the finalizing command
      (`--approve-node <node>`) was run by a different process where the variable was not
      in the environment. `approver_allowlist()` returned an empty set,
      the contour did not recognize the completed merge as a signature and marked the ticket
      `approve-1-0-1` as `invalidated`. One human act was lost;
      the same class was observed 2026-09-14 (candidate #492).
      The subject is VALUE TRANSFER, not policy choice (the latter is handled by
      `@id:approver-policy-trusted-source`): today it lives only in
      one interactive shell's env, and any step executed outside it
      silently sees "nobody can sign".
      Closing criterion: the scenario "candidate merge performed by process A,
      finalization run by process B without the variable in env" does NOT lead
      to `invalidated` — either the value is read from a source accessible to
      both (like `harness.env` for harnesses), or finalization refuses
      BEFORE creating an envelope with the reason "policy unavailable" distinct from
      "merger not authorized". Regression reproduces both outcomes.
      **Done in the PR of this branch — by the second outcome of the criterion (refusal, not shared
      source):** `authorized_signature` with an empty allowlist answers
      `UNAVAILABLE`, not `FORBIDDEN`; `_reconcile_candidate` raises
      `_unresolved` — the ticket is alive, the fact is not recorded, retry with the policy
      completes THAT SAME candidate. Basis for treating emptiness as a loss, not a
      decision: since devtools#278 a candidate under an empty policy is not created
      at all. A shared readable source was intentionally NOT created — where it lives
      is decided by `@id:approver-policy-trusted-source` (source outside
      the verifiable tree), and a second, temporary one would diverge from it.
      Regression: `test_finalize_without_policy_refuses_and_keeps_the_request`.
- [x] §I12 signing policy comes from a source that the verifying party cannot modify @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:approver-policy-trusted-source — PR of this branch (code per plan #341)
      Observed defect (S7 run, 2026-09-21): `--approve-node` after
      a merge verifies the actual merger against
      `AUTHORIZED_APPROVER_ACCOUNTS` from ITS OWN environment. If
      finalization were run by the agent — the policy against which the
      human signature is verified would be supplied by the party whose work that signature
      sanctions. The mechanism is declared defense-in-depth, but the wording
      "merge by human from allowlist" promises more than it delivers.
      This is a SEPARATE reason from `@id:approver-allowlist-process-boundary`:
      that one is about value loss between processes, this one — about trust in the value
      itself. The solutions also differ: there, a shared readable
      source is sufficient; here, a source is needed that is not writable by the party
      that is being checked (a file outside the working tree under authority-root,
      a forge setting, a separate carrier).
      **Owner's decision 2026-09-21 (trusted source chosen):
      a trusted source not writable by the party whose work is being sanctioned.** Argument:
      the allowlist defines the approver's authority, so having it supplied by
      the executor itself does not provide independent verification. The fork
      "either honestly record that there is no guarantee" is thereby closed as
      a target state — it remains only as a description of the TEMPORARY state.
      Implementation boundaries:
      1. the canonical allowlist is set by the owner OUTSIDE the verifiable tree,
         in a configuration with independent access control;
      2. executor launch arguments and environment do not override it;
      3. candidate and finalize use ONE pinned version of the policy;
         unavailable or changed — refusal with an explicit reason, without
         silent substitution.
      Done as of 2026-09-21: the temporary state is honestly named in the
      `approver_allowlist()` docstring — the check is defense-in-depth and
      does not provide independent authorization. This does NOT close the item.
      Closing criterion: policy is read from a source meeting the
      three boundaries above; an attempt to override it via environment or
      launch argument fails; regression reproduces a policy version mismatch
      between candidate and finalize as a refusal, not as a
      silent recalculation.
      **Owner's decision 2026-09-22 (location and contract):** a separate
      policy repository without write access for the executor; candidate
      pins the version by commit SHA, finalize re-reads from the source;
      unavailability/emptiness/version change — refusal preserving the ticket;
      transition to a new version — re-establishment of authorization; CLI and
      environment do not override the list. Repository name and access — in
      the design: `docs/superpowers/specs/2026-09-22-approver-policy-trusted-source-design.md`
      + plan `docs/superpowers/plans/2026-09-22-approver-policy-trusted-source.md`
      — spec and pair converged 2026-09-22 (local Codex cycle), **PR #341**
      merged (D3 signed). **Done in the PR of this branch (Tasks 2–8 of the plan):** SSOT
      coordinates under authority-root + shared `ssot_env.sh`; two GraphQL facts
      `Ops`; `policy_snapshot` with five refusals, `approver_allowlist` removed,
      AST guard against returning env-based reads; ticket pins `policy`;
      phase 1 — one join decision before reading policy, phase 2 —
      re-reading by pin, version change → `invalidated` with reason
      `policy_changed`; `human-merge.sh` verifies login and pin against the repository
      before merging. **Task 1 completed 2026-09-22 by owner's permission ("yes,
      create"):** `andrei-shtanakov/approval-policy` — public, no co-authors,
      ruleset `main` (deletion, non_fast_forward, required_linear_history,
      pull_request without required reviews, bypass empty); first version of policy —
      commit `12d198fb4db9ed6fbb1c5b00af308eeb31e4ec22`, fingerprint `v1:31bf1658…`
      (same as in previous ledgers). Verified by live read:
      `policy_snapshot(RealOps())` → FOUND; under ai-prosto profile — same SHA.
      Code merged #344 by owner merge. Stalemate trap: SHAs in stubs must be hex
      (`p`*40 does not pass pin parsing in the script). Vault rule — vault#147.
- [x] A green gate leaves no findings from the previous round: `gate-findings.txt` reflects the LAST gate run @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:gate-findings-stale-on-green — PR of this branch
      Observed defect (S7 run, 2026-09-21): round 1 recorded five
      findings at 14:03; round 2 passed cleanly (`run.json` 14:53,
      `gate-candidate: exit=0`), but the file remained unchanged. A reader of
      `gate-findings.txt` sees red where the gate is green. The class is the same
      as "unreadable looks clean" (merge-gate S1):
      the artifact outlives the state it described.
      Closing criterion: after a green gate run the file is either deleted
      or contains an explicit clean-run marker with its timestamp;
      regression — a red run, then a green run, then reading the file yields
      none of the previous round's findings.
      **Done in the PR of this branch:** the file is removed ON ENTRY into `_step_gate`
      (`unlink(missing_ok=True)`), not in the green branch — there are
      multiple green exits, and an exception mid-gate also must not leave
      a description of someone else's state; each branch rewrites the file from scratch.
      `s8-findings.txt` does not suffer from this class: it is derived from the
      `gate-authoritative` log and is rebuilt. Regression:
      `test_green_gate_removes_findings_of_the_previous_round`.
- [ ] The desired behavior for tasks-PR review is defined: machine evidence does not silently push the PR into a paid round @owner:github:andrei-shtanakov @epic:eco.tooling @id:tasks-pr-evidence-review-scope
      Observation (S7 run, 2026-09-21): tasks-PR #328 carries
      `spec/<ws>-tasks.md` (prose) and
      `workstreams/<ws>/evidence/s8-gate-verdicts.jsonl`, which does not
      match any `PROSE` template
      (`*.md *.txt TODO.md docs/* workstreams/*/spec/*`). The PR
      is classified as code, meaning its review is a paid round,
      and this happens on every pipeline run.
      **The classification itself is not yet a defect**: `.jsonl` is not
      prose, and the rule fires as written. The defect is that the
      desired behavior is undefined, and the cost arises as a side
      effect, not as a decision. The item closes with a DECISION, not
      with a default `PROSE` extension.
      What needs to be decided: (a) should a tasks-PR, both artifacts of which
      are generated by the bridge from an already-approved bundle, receive
      a scope attestation instead of a verdict; (b) if yes — what closes the
      gap, because an exclusion without a check is a weakening of the gate:
      a deterministic `s8-gate-verdicts.jsonl` form/schema check
      (modeled on `attest-vendor.sh`, where the exclusion relies on
      its own gate), not a silent skip; (c) if no — the cost is
      acknowledged as deliberate and recorded in the rule so it does not
      look accidental.
      Closing criterion: decision recorded in the SSOT of the review scope or in
      the pipeline spec; behavior on tasks-PR is reproduced by a test —
      either attestation + green deterministic evidence check,
      or a verdict with an explicitly named reason for the paid round.
- [x] The approval stamp does not reformat authored frontmatter @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:approval-stamp-frontmatter-roundtrip — PR of this branch
      Observed defect (S7 run, 2026-09-21, candidate #316 and beyond):
      `--approve-node` runs frontmatter through
      `split_frontmatter`/`join_frontmatter`, and in the ticket diff, in addition to
      `status`/`version`/`approved_content_hash`, edits appear
      that the author did not make: `traces_to: [discovery-brief]` becomes
      a block list, quotes are stripped from 40-character hashes.
      Nothing breaks, but it has two costs: a human reading the candidate-PR
      before signing sees noise instead of three substantive lines; and
      the assertion "the authored bundle text is preserved" is incorrect across the pipeline
      as a whole, even though no individual step changed it intentionally.
      Closing criterion: the candidate-PR diff contains ONLY lines
      that the stamp changes meaningfully; regression — a node with
      `traces_to: [x]` in flow style and a quoted pin passes
      approval and both lines remain byte-for-byte unchanged.
      **Done in the PR of this branch:** `frontmatter.update_frontmatter(text,
      updates)` — replaces the line range of ONLY the changed top-level key
      (up to the next key or comment in the first column), leaving untouched any that
      match by value, appending absent ones;
      the result is re-read by the parser and must yield `meta | updates`;
      if not (flow mapping at the top level, duplicate key — major review
      PR #338) — the file is rendered canonically from the dict, as before: the result
      is correct by construction, the authored form is not preserved (class "0 replacements
      looks like success", retrospective 2026-09-02, closed by re-reading,
      not by trusting the replacement). All three `approve_node` stamps (candidate,
      stale cascade, finalize) are switched to it; `self_hash` does not depend on
      bytes — it is computed from the canonical projection. The changed key
      is rendered canonically by `safe_dump`: the authored form of THAT KEY is not
      preserved, the value changed. `conform_approved` of the tasks-spec
      (bridge) — a different surface, not touched. Regression:
      `test_approval_stamp_leaves_authored_frontmatter_bytes_alone`.
- [ ] Copilot does not appear on a PR without an explicit request: the "OFF by default" rule is enforced, not merely written down @owner:github:andrei-shtanakov @epic:eco.tooling @id:copilot-autotrigger-off
      Observed defect (S7 run, 2026-09-21): on finalize-PR #317
      `copilot-pull-request-reviewer[bot]` appeared with
      `Approval recommended`, even though the repo rule (CLAUDE.md, owner's
      decision 2026-08-31, SSOT `review-economy-defaults`) keeps Copilot
      off by default. There is no trigger in `.github/workflows/` —
      so the source is in repo or org settings, i.e., somewhere that
      no one checks the rule.
      The run outcome was not affected (review is `COMMENTED`, not blocking), but
      a rule whose enforcement is not observed ceases to be a rule.
      Closing criterion: it is named where the request comes from (repo
      or org setting) and it is removed or declared a deliberate exception in CLAUDE.md;
      verification — a new PR in devtools does not receive a Copilot review without an explicit
      request.
      Input `--brief`, not `--need`, — deliberate: `_step_verdict`/
      `_step_merge`/`_step_s8` and tasks delivery are shared between both inputs,
      so an expensive run with an interview would prove exactly the same. The occasion —
      an unchecked section ALREADY surfaced: in acceptance E2 bundle-PR
      spec-runner#522 was merged manually from `stopped_review`, i.e., before
      S7 was executed, and the reconciliation gap was fixed with defect #253.
      Evidence — `docs/evidence/`, with bundle-/tasks-/approval-PR numbers and
      confirmation that the merge went through `human-merge.sh`.
      Closes the `@id:spec-loop-need-stage` checkbox per §9.2.

- [x] Spec: sequential node approval of the bundle — the human gate is moved INSIDE authoring, the lower node is written against an already-approved and pinned upper one; three gates (after `10-requirements`, after `15-behaviour-spec`, after the pair `20-design`+`25-acceptance`), `30-decomposition` closes together with the bundle; `_step_authoring` stops writing six nodes in one pass, S5/S6/S7 repeat on each gate, pauses follow the `waiting_human_merge` idiom @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:sequential-node-approval — code PR #346 (Tasks 1–11 of the plan); live acceptance — separate item below
      Owner's decision 2026-09-20 instead of slicing the run subject into N
      bundles (that was dropped). The problem is not size, but coupling: all six
      documents are written before the first approval, and changing one pulls
      changes in four neighbors. A frozen upper node makes the cascade
      impossible by design — a finding in the lower becomes an explicit
      reopening (`stale`), not a silent wave.
      Authoring is already sequential DATA-WISE (`bundle_dag.py` pins
      upstream topologically, behaviour-spec reads `10-requirements.md`
      under the `requirements_findings` guard) — only the
      human gate is non-sequential. The number of human acts does not grow: they already total six
      per bundle after `@id:finalize-pr-agent-merge-default`.
      Does not add paid review — `workstreams/*/spec/*` is prose by
      the review scope router. No code without a spec.
      **Owner's decisions 2026-09-22:** three gates (after requirements,
      after behaviour-spec, after the design+acceptance pair); reopening
      the upper preserves the lower artifacts, marks their approvals `stale` and
      blocks advancement, nothing is deleted or rewritten;
      re-approval of the lower — after verification against the new version of the upper;
      edge-check — a mandatory gate check, result — evidence,
      error/impossibility blocks, success does not replace the human. Design:
      `docs/superpowers/specs/2026-09-22-sequential-node-approval-design.md`
      + plan `docs/superpowers/plans/2026-09-22-sequential-node-approval.md`
      — spec and pair converged 2026-09-22 (local Codex cycle), **PR #343**
      (merged after owner review); code — **PR #346** after the policy plan
      (#344). Code traps: the composition rule switches `state.authoring`, not
      `source_sha`; `_upstream_ready` only looks at lower levels (stale above —
      a cascade trace, `reapprove` wave mode is resolved by base at input);
      `publish_wave` checks the existing PR head BEFORE push (otherwise non-ff
      instead of code 4); `reset_ops_for(state)` instead of a static table; in
      waves there is no bundle-PR — `_stop_with_comment` without a PR writes
      `stop-reason.txt` to the run directory. Compromise S5 (profile projection
      by copy) — a request to neighbor steward#187 (`gate-check --upto`).

- [x] Live acceptance of wave mode (spec sequential-node-approval §6.3): `make spec-loop … ARGS='--brief … --waves'` on a tiny subject; evidence `docs/evidence/<date>-waves-live-run.md` — 6 human acts, edge-check evidence and its review on each candidate, zero paid model reviews on candidate/finalize, zero node edits after approval without `--reopen`; after two live runs — default `waves` and removal of the previous path (S13) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:waves-live-acceptance
      S13 CLOSED 2026-09-24: default switched (#375), previous path removed from
      execution in three deliveries — #385 coverage migration to waves (96 tests
      migrated, 1 kept for history, 32 marked for deletion), #387 failure guards
      (resume, --legacy, verification-descendant) and removal of 14 unreachable
      tests, and this delivery — five tuple steps, `_step_merge`, `_LEGACY_STEPS`,
      16 `_waves` branches, entry via bundle-PR restoration closed by failure.
      History reading untouched: 16 real ledgers read by copy (originals verified
      by hashes), fixtures for each class taken from real records and pinned for
      CI (`tests/governance_fixtures/historical_ledgers/`). Remainder — verification
      restoration devtools#384, out of S13 scope.
      Wait delivered 2026-09-22: `todo://devtools/sequential-node-approval`
      closed by code #346 (master `ed9e7b0`) — tag removed, item actionable
      (PF-BLOCKER-STALE). Remainder — human run acts, not a neighbor blocker.
      Requires human merges of candidate (five per bundle) — owner act.
      **Run 1 of 2 completed 2026-09-22**, subject — devtools#173 (real
      open defect, not a filler); run-id
      `stray-md-disables-i8-for-legacy-v1-20260922-51772c`, status `completed`,
      evidence — `docs/evidence/2026-09-22-waves-live-run.md`. All four
      criteria §6.3 met: 6 human acts (candidate #348/#350/#352/
      #354/#356, all `merged_by=andrei-shtanakov`; envelopes #349/#351/#353/
      #355/#357, all `ai-prosto`), edge-check evidence and approving review on
      each of the five candidates, **zero** paid model reviews on
      candidate/finalize (everywhere prose-only scope attestation), zero node
      edits after approval. All five edges — `PASS`; 24 edge-check rounds, 26 findings,
      zero false positives.
      **Run 2 of 2 completed 2026-09-23**, subject — devtools#171; run-id
      `i5-traceless-noop-after-abandon-20260923-3e0ea3`, status `completed`,
      evidence — `docs/evidence/2026-09-23-waves-live-run-2.md`. Four
      criteria §6.3 met here as well (6 acts: candidate #363/#365/#367/
      #369/#371 — all `merged_by=andrei-shtanakov`; envelopes #364/#366/#368/
      #370/#372 — all `ai-prosto`; five edges `PASS`; zero paid reviews on
      candidate/finalize; zero node edits after approval).
      **The difference between the two runs is the purpose of the second.** Both fulfilled
      §6.3, but run 1 did it ONLY with a workaround: `405` failure on finalize merge
      came 5 times out of 5, and on each wave the operator launched an
      external script that waited for green and repeated `resume`. Run 2 ran on
      a tree with fix #362 and completed each wave BY ITSELF: `405` — 0 out of 5,
      manual `resume` due to non-green checks — 0, script not launched,
      five envelopes merged by agent in a row. For the default flip it is
      precisely the second that matters: certifying the pipeline without a babysitter,
      not the pipeline that reaches the end with operator assistance.
      Edge-check rounds: 24 (run 1) vs 18 (run 2).
      **S13 condition fulfilled. Remainder of item — owner DECISION** about
      switching the default to `waves`; removing the previous path S13 diverges
      from the flip ("previous path is removed in a separate item") and is not
      mixed here.
      Observations about mechanics raised by the run (details in evidence):
      devtools#277 reproduced 5/5 — the wrapper does not wait for green checks before
      merging finalize; the pause text after such a failure names the already-merged
      candidate instead of the finalize-PR; `edge-findings.txt` outlives the state
      it described (class closed for `gate-findings.txt`, not for edge — not yet);
      tasks-spec delivery only happens from `spec-loop`, a run brought to
      `completed` by the runner remains without a tasks-PR.
      Account precondition (S7): candidate/finalize author ≠ `ai-prosto`,
      otherwise the forge will not accept the approving edge-check review on its own PR.

- [x] Wrapper §I12 waits for mandatory checks before merging finalize; `human-merge.sh` without `--admin` under branch protection @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:i12-finalize-merge-vs-branch-protection
      Accepted 2026-09-23 from inbox devtools#277 (`from: spec-runner#480`) under
      the same slug. Triage by live wave run
      `stray-md-disables-i8-for-legacy-v1-20260922-51772c` — the original request
      confirmed **partially**, and the difference is significant:
      **Half 1 disproved in current form.** The request claimed that
      agent merge of finalize is unreachable by design (6 failures out of 6 at
      spec-runner): the PR author — the only account whose approve carries weight,
      and you cannot approve your own PR. In the wave pipeline the closed loop is
      gone: `--approve-node` publishes a prose-only scope attestation from
      `ai-prosto`, the approving review appears without a model call, and **all
      five** finalize-PRs (#349/#351/#353/#355/#357) were merged by agent
      (`merged_by=ai-prosto`). The attestation step was delivered AFTER #277 was filed.
      **Half 1 narrowed to the actual remainder.** The wrapper calls merge immediately
      after creating the finalize-PR, when `test` is still `in progress`, and receives
      `405 Required status check "test" is in progress`. The failure is correct and
      fail-closed (code 4, nothing counted in advance), but it happens
      **exactly once per wave** — 5 out of 5 in the run, all with the same cause.
      Each costs an extra `resume`. Closing criterion: the wrapper waits for
      mandatory checks (or retries with rollback) before attempting the merge, and
      a live run passes without failures of this class; regression — finalize
      on a non-green head produces neither a merge nor a 405 in the operator log.
      **CLOSED 2026-09-23 completely.** Half 1 — by code (#362,
      `_await_required_checks`); live check: run 2 of acceptance gave
      `405` — 0 out of 5 vs 5 out of 5 in run 1, manual `resume` — 0,
      external script not launched, five envelopes merged by agent in a row
      (evidence `docs/evidence/2026-09-23-waves-live-run-2.md`).
      Half 2 — **by owner decision, not code** (#376): `--admin`
      not added. Argument not present at time of filing: under wave
      mode there is no gap — candidate carries the edge-check approving review, and over
      two live acceptances the flag was never needed; waves became the default
      (#375), meaning the gap remained in the departing path, and giving the wrapper
      the right to bypass protection for it — a bad trade. Instead of the flag
      the boundary is named in three places where a promise was made: the script
      header and usage, the Makefile help, the CLAUDE.md table row (the script had
      none at all). Issue devtools#277 closed with this reason.
      Below — state at triage time, preserved as decision history.

      **Half 2 still in force and not tested in the run.** `human-merge.sh`
      still only knows `--merge|--squash`, no `--admin` flag
      (verified against the file on `master`). It was not called in this run: candidate
      was merged by the owner via UI, and branch protection was satisfied because
      **the wave candidate carries the edge-check approving review** from `ai-prosto`.
      Meaning the gap remains where the candidate has no approving review —
      the legacy pipeline §I12 spec-runner, as was claimed. The decision ("give
      `--admin` with fail-closed login check" or "stop calling
      `make human-merge` the way to perform the act where it does not work") —
      is for the owner, and it also closes the discrepancy between canon and practice.
      Impact on second live run (`@id:waves-live-acceptance`): half
      1 is deterministic and will repeat 5 times; without the fix the second run would
      measure a pipeline that needs an operator babysitter on each wave —
      and what should be certified by the default flip is a pipeline without one.
      **Half 1 closed by the PR of this branch** (owner decision 2026-09-23 —
      fix BEFORE run 2): `_await_required_checks` in `approve_node` before
      `ops.merge` polls `pr_facts` (40 × 30 s), merges only on green,
      names the failing check by name and fails at the ceiling;
      each poll checks `headRefOid` against the envelope pin — waiting introduces
      a window of minutes, and without the pin a foreign push could fit in it.
      Green predicate — shared `governance/pr_checks.py` with `accept_pr`, not
      a second calculator. Branch protection untouched: waiting BEFORE merge,
      not a bypass. **Remainder of item — half 2**: `--admin` in
      `human-merge.sh` is not included in this fix by owner decision.

- [x] Wave pipeline diagnostics lie in two places: pause after finalize merge failure names the already-merged candidate, `edge-findings.txt` outlives the state it described @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:waves-diagnostics-name-wrong-state
      Both observed live in run
      `stray-md-disables-i8-for-legacy-v1-20260922-51772c`, both — about
      diagnostics, not behavior, and therefore fixed before behavior.
      1. After finalize merge failure the button prints
      `wave=N/5: waiting for human merge of candidate-PR #<candidate>`, although
      the candidate was already merged by the human, and what is waiting for its checks is the finalize-PR. The text
      sends the human to do what is already done.
      2. `edge-findings.txt` showed findings from the previous round after a gate
      stop and after a failed launch — reads as fresh. Same class as already
      closed for `gate-findings.txt`
      (`@id:gate-findings-stale-on-green`): artifact outlives the state
      it described.
      **Closed by PR of this branch.** The diagnosis turned out to be more precise: the edge step REMOVES
      its file on entry — that was enough while the next round reaches it.
      It does not reach it when the entry stops earlier (at the gate): the file
      from the previous round lies next to a foreign stop and reads as its
      description. Therefore findings files are removed in the same place where `resume`
      resets ops (`_drop_findings_of`): a reset step and its findings
      leave together, whatever the next stop. PR number in pause:
      the condition looked at the TRUTHINESS of `review_exit`, and a zero code —
      attestation passed, merge failed — was read as "finalize not yet there";
      now the established finalize-PR itself means the candidate is
      merged, and the pause names finalize.

- [x] Spec: bundle documents as a product check oracle — `15-behaviour-spec` and `25-acceptance` become a set of addressable criteria referenced by execution and run evidence; continuing existing traceability `brief G-NN/FR-NN → requirements` downward — spec rev 9 + slice 1 plan merged devtools#477 (2026-09-29); spec `docs/superpowers/specs/2026-09-28-bundle-criteria-oracle-design.md` (rev 10 — code registry = schema 2 charters), promise — `traced` @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:bundle-docs-as-oracle
      Wait delivered 2026-09-22: `todo://devtools/sequential-node-approval`
      closed by code #346 — tag removed, item actionable (PF-BLOCKER-STALE).
      Order is mandatory: the oracle must be fixed BEFORE the subject under verification
      appears, otherwise it adjusts. An approved and content-hash-pinned
      node is exactly that fixation — it is provided by
      `@id:sequential-node-approval`. Precedent for an honest oracle —
      disputatio D6: the semantic equivalence verdict was honest because
      the D1 invariants were fixed before receiving the diff.
      Affects spec-runner — the cross-repo part will go as a request per
      ADR-ECO-006, not as an item in this plan.
- [x] Bundle oracle, slice 1 — code: schema 2 charter (`--code/--plan-item`), `charter_guard`, graph and orphans, tokens, `**Scenarios:**` in bridge, `criteria_check`, `make criteria-close`, `closure_gate`; acceptance — live run on spec-runner ≥ X (spec §8.4 p.1–4 + red gate `[x]` with `blocked`), not code merge. Variant B acceptance confirmed on polygon#1/#2, pin `eefab39`: §8.4, points 1–3 and red gate; point 4 — `blocked` with reason "orphan", specification expectation reconciled with run result. Task execution not checked; `completed` log created manually within the pre-agreed variant B boundary @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:bundle-oracle-slice1
- [x] Bundle oracle, slice 1 — devtools CI steps (`charter_guard` with full history, `closure_gate`, integrity and drift `criteria-closure/v1`): separate PR after code, human merge (`.github/`) — merged #484 (2026-09-29), first oracle-gates job run on master green @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:bundle-oracle-slice1-ci
- [x] criteria-closure/v1: token ownership parity with spec-runner — precondition for their slice B2, without waiting for release X. 1) vendor `tests/fixtures/criteria-closure/v1/ownership/` spec-runner @ `57447fdd1278480e08bb5dc4a7551177c258ca83` (spec-runner#617) into `contracts/criteria-closure/v1/fixtures/ownership/` under `PIN` + `manifest.json`, `-text` in `.gitattributes`; 2) fix in `governance/criteria_tokens.py` discrepancies 1–7 from devtools#491 (form feed, redefinition, compound operators, enclosing class chain, BOM; "testness" does not solve the parser — `owned` for all indexed `def` with key `(qualname, line)`); 3) all 21 `owned` match `expected.json` (test against the vendored copy); 4) confirm or dispute in devtools#491 two spec-runner clarifications: grammar `CODE:(BEH|AC)-<digits>[a-z]?` (case 20) and `if`/`try` lines inside a class — class scope per §1.4 (case 21); §1.4 of spec to be clarified. Closure — reply in devtools#491 "parity confirmed" with SHA; spec-runner `@id:criteria-closure-b2` is waiting for it — p.2 merged #498, pp.1, 3 — this PR (21/21 `owned` matched, before #498 there were 10 red), p.4 — cases 20 and 21 pass as-is, confirmation in #491 with merge SHA @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:criteria-closure-v1-parity
- [ ] criteria-closure/v1: `criteria_contract` hardening for nested vendored copies — 1) PIN with empty/unrecognized SOURCE-revision — failure (currently `split("@")` gives `sha=""`, and `git show :<path>` reads the upstream index, not the pin); 2) a copy file not named in `manifest.json` — an integrity finding (currently a line removed from the manifest takes the file out from under both guarantees), with recursion into subdirectories and over git-tracked files, not the filesystem (`.DS_Store`); 3) an inaccessible PIN revision — one message, not one per file; 4) test of definitions in `except`/`finally`/`match case` (blind spot of common fixtures: bypass mutations of these branches on 21 cases were surviving). Finished code and tests 1–4 — branch `feat/criteria-closure-v1-parity` (closed #497, port on top of #500, do not merge as-is); minor findings of its recheck — p. 2. @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:criteria-closure-v1-contract-hardening
- [x] criteria-closure/v1: response verification under schema v1 — echo of `request`, `product_roots {declared, files}` with independent recount, per-run form and status recount per §3.7, completeness by `node_id` from `test_items`, `content_sha256` per §6.1 (+ `lock`, pytest config `config.inipath`), retry key only from response (C.4), boundary of non-`.py` data in spec §3.1 (C.3), closed `error.kind` and exit 2 as a repeatable failure. Ownership — parser of item `criteria-closure-v1-parity`; from `test_files` to it only `.py` (pytest config is there too). Negative verification cases — ours: pytest collected a definition from a different `if/else` branch → `line` mismatch; lost `node_id` of a parameterized test → completeness failure. Start — spec-runner release X; design rev 3 `ffa60f5` §4, §6.1–6.2; response devtools#491 + additions rev 4 (spec-runner plans #620; our conditions — spec-runner#623): read the product environment ourselves from config at `product_sha` using the same reader as `product_roots.declared`, compare with response and use our own reading in `content_sha256` recount, not the response; our own table `kind → (retryable, exit)` for all kinds (21), exit code vs kind — failure; `teardown: skipped` in §3.7 recount; `collection_excluded` (rev 4 `1d69fc3`, confirmed in spec-runner#623) — do not give `traced` BEH whose token owner is in an excluded (`skipped`/`ignored`) file or path, or whose test is deselected, and also if the owner is in a file not in `test_items` or `collection_excluded` (the "outside `testpaths`" boundary is closed on our side); always send `owner_repo` = `owner/name`; norms §3.1, §4.3, G1, §5.1 (`bundle_pin` = 40-hex SHA) — consumer under schema v1 @ 3a1b9aa (B2a); oracle `pending` until release with `verify --criteria` @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:criteria-closure-v1-signoff
- [x] criteria-closure/v1: set `MIN_SPEC_RUNNER_VERSION` and re-vendor `min-spec-runner.env` from producer with release B2b — spec-runner v4.5.0 (`1de715c`, 01.10): `MIN_SPEC_RUNNER_VERSION=4.5.0` vendored in producer bytes, `PIN` for both copies → v4.5.0 (schemas/baselines unchanged), oracle available with spec-runner ≥ 4.5.0; recount parity with v4.5.0 code verified (function bodies, `_under`/tracked_py, three-phase trio) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:criteria-closure-v1-min-version
- [x] criteria-close: G6 key does not cover non-collectable `.py` outside the product (test helpers outside `test_files`) — owner decision 2026-10-01: explicit failure with explanation of the boundary, G6 key is not extensible (conscious v1 limitation, spec §3.1). Files outside the measurement key changed, and the response returned the measured key — the previous closure holds, the new result is not published, code 6 with diagnostic "Files changed outside the measurement key: …; key remained unchanged. New result not published" (without asserting causality and without workarounds; `--new-attempt` ban on the same key preserved); tests — fixed helper on the same machine and on a machine without local state @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:criteria-close-key-outside-helpers
- [ ] criteria-closure: completeness of measurement inputs — what else, besides `content_sha256` §6.1, determines the outcome (test helpers outside `test_files`, non-`.py` test data) and whether it enters key G6; resolve jointly with spec-runner (producer contract), not by unilateral key extension in devtools @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:criteria-measurement-input-completeness
- [x] criteria_close: G6 key of the error response (`_tree_key`) — over all tracked files at `product_sha`, bytes from git object, not only `*.py` from working tree: after editing one YAML/`pyproject.toml`/`uv.lock` (`product-roots-*`, `lock-not-current`, `environment-selection-invalid`) a repeated measurement currently hits "key already measured" — devtools#515; regression — editing one non-`.py` file changes the key — done #523 (`f1cb6bd`): `*.py` + measurement configs (`uv.lock`, `pyproject.toml`, pytest configs, criteria config) over the `product_sha` tree; "all files" rejected for G6 (README does not buy a re-measurement) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:criteria-close-error-key-all-files
- [x] Bundle oracle, slice 2a — human signature processing and stamp issuance (spec §7.2a; signing act — by human): proposal with policy snapshot, PR with `human`/`waived` under `human-merge-required`, predicate §3.5 by forge facts, stamp-PR `status: accepted`, gate `[x]` by `status`; plan `docs/superpowers/plans/2026-10-02-bundle-oracle-slice2a.md`. Precondition fulfilled: live positive `traced` run 2/2 — polygon#3/#4/#5 (2026-10-02). Live acceptance 2a passed 2026-10-03 on DarkFactory-polygon/polygon (code #545/#546, bundle pin 26cb908 = polygon#6): test-only `oracle-stamp` — proposal #7 → stamp #9 → `accepted`; human `oracle-human` — proposal #8 under `human-merge-required`, owner merge from policy snapshot → stamp #10 → `accepted`; gate `[x]` with provenance check on live forge green (polygon#11, 61c134b), control — stamp edit after signing → red; repeat `criteria-close` → G6, no publication. Automatic agent merge on polygon not tested (no review-kit): proposal and stamp merges — by owner; §8.4 p.5 (merge not from snapshot) — by tests; p.6 — in 2b. Tail: on a transient `gh` failure the gate is correctly red, but does not print the reason (`_gh` swallows stderr) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:bundle-oracle-slice2
- [ ] Bundle oracle, slice 2b — remainder of automaton §3.1–3.5 (spec §7.2b): policy narrowing with open PR → new revision and `wait: policy` state, workstream exclusivity ref, `--repropose`/`--new-attempt`/void-PR, `merge-pr.sh` code table (`BEHIND`), completion of acceptance from another machine. Return condition — first observed occurrence of any of them in live acceptance @owner:github:andrei-shtanakov @epic:eco.dark-factory @trigger:"first observed in live acceptance occurrence of any 2b item" @id:bundle-oracle-slice2b
- [ ] Oracle gate `[x]` — structural security boundary (spec §7.2b): trusted verifier code and environment outside the repo where agent merges (separate repo / required workflow with SHA pin, target repo — data only); forge requires human approval without bypass for agent account (currently: approval is closed by `ai-prosto`, admin bypass `always` and for three apps, agent environment has access to owner profile; owner act 2026-10-02 made `oracle-gates` a mandatory ruleset check — the listed paths do not close this). Intentional environment substitution methods found by 2a review — input to this task @owner:github:andrei-shtanakov @epic:eco.dark-factory @trigger:"requirement to defend against intentional gate bypass (not first incident)" @id:bundle-oracle-trusted-gate
- [x] Runner and delivery on real git: `git add` of ignored paths (D1 — stage profile in `task_bridge` delivery, will trigger on next spec-runner delivery; D2 — source layer in `approve_node`) — fix the class, plus an end-to-end wave test on real git (devtools#479) — D1/D2 closed #487 (class in RealOps.commit_paths); end-to-end wave test merged #495 (2026-09-29) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:realgit-add-ignored-paths

- [x] Semantic review of bundle nodes (`edge-check`): checking "node against its declared bases by declared rules" before the human gate, with closed input (content in request, zero tools), result with computed hashes of all read inputs and rule identity, bundle coordinator (key by content, invalidation as a consequence of the key, chain readiness separate from currency) and publishing adapter (input verification against blobs of selected SHA, one review with its own marker, codes from runner dictionary) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:bundle-edge-check — slice 1 PR #291, slices 2–3 (coordinator + publication adapter) PR #346
      Design — `docs/superpowers/specs/2026-09-21-edge-check-design.md`
      (agreed section by section with owner 2026-09-21, awaiting proofreading).
      Motivation is not savings but a gap: after the review scope router
      `workstreams/*/spec/*` — prose
      (`contracts/review-scope/v1/prose-paths.env:18`), prose-only PR
      gets scope attestation without a model glance (`review-pr.sh:959`), and
      S6 (`governance/runner.py:2235`) sees code 0 on a bundle-PR. The mechanical
      steward gate checks structure of connections (`GC-TRACE`, `GC-STALE`,
      `GC-BEH-COVERAGE`, `GC-CHECK-PLANNED`), semantic correspondence is
      checked by no one. Eight rounds on bundle #522 — a historical example
      of connectivity that happened BEFORE the router, not a comparison baseline.
      Aligns with `@id:sequential-node-approval`: the check runs
      before each of the three gates and gives the human a checklist and findings;
      `PASS` does not mean `approved` and does not replace a human decision.
      Implementation check ("tests and code ← task with its criteria") —
      a dependent phase: waits for addressable criteria
      (`@id:bundle-docs-as-oracle`), document checks do not wait for it.
      Integration with disputatio as a verification step of its cycle — out of scope
      v1: the neighbor's adapters are wrappers of agent CLIs with role permissions, and
      `verifier` provides a static guarantee of the absence of agent CLIs, and
      edge-check fits neither lane; request per ADR-ECO-006 after v1 acceptance.
      Slice 1 delivered by PR of this branch: one check, called by operator
      (`make edge-check`), rule catalog `contracts/edge-check/v1/`,
      isolation confirmed by opt-in smoke (`DEVTOOLS_EDGE_SMOKE=1`). Slices 2 and
      3 — PR #346 as part of wave mode: `governance/edge_check/
      coordinator.py` (edge composition from `upstream` profile, key D9, attempt ledger D10, bases from base; six new rule catalogs, charter split into two edges due to prohibition on "multiple bases + applicability" in the loader) and `governance/edge_check/publish.py` (surface D16,
      evidence commit on top of request head, approving review with marker
      `ai-prosto-edge-check` under review profile; human CHANGES_REQUESTED
      not dismissed; codes 0/1/3/4). Batch mode and integration with disputatio — out of
      scope (§6.4 partially: per-node mode delivered).

- [x] E1 Pipeline input from discovery-brief: `spec-loop --brief <path>` — brief must pass vendored gate_check (pass, otherwise fail-closed), brief hash enters `upstream_hashes` charter, brief lives as the zeroth node in `workstreams/<ws-id>/spec/` and travels as a bundle-PR; charter/requirements prompts receive the brief as source (G-NN/FR-NN carried over with traceability), guard "each Must-FR of the brief appears in requirements"; acceptance — live run engineer-frame → brief → spec-loop → approved tasks-spec → spec-runner execution @owner:github:andrei-shtanakov @id:spec-loop-brief-input
      The author ≠ execute discovery boundary is preserved: the PR opens the pipeline,
      not discovery. gate_check is vendored BY CODE as a pinned copy following the
      discovery pattern (`discovery/src/discovery/contract/`: copy-integrity against
      upstream tree at pin + scheduled drift-check, inaccessible upstream ⇒
      unknown), because the discovery-toolkit is marked `package = false` and
      cannot be connected via uv-pin in `[tool.uv.sources]` — the steward pin mechanism
      does not apply here. Design — a separate spec in
      `docs/superpowers/specs/` before code; SDD run as at the acceptance node.
      Delivered: code — devtools#219 (merge `e2aea14`), source layer commit defect — devtools#220; live acceptance 2026-09-14 on spec-runner#485 —
      `docs/evidence/2026-09-14-discovery-brief-spec-loop-run.md`: engineer-brief
      (approved customer upstream) → bundle #490 → §I12 #493–#504 → tasks #505 →
      approve #506 → `run --all --strict` 4/4 success (integration-PR #508, #509,
      #512, #513), spec-runner master `7d3def0`. Along the way: spec-runner#507, #510→#511,
      devtools#221 (finalize-PR), devtools#223 (accept-pr base pin).
- [x] Finalize-PR §I12 merged by agent by default; human merge — a setting, not a branch form: finalize-PR only records an already-occurred fact (the signature was formed by candidate-PR merge by an account from the allowlist) and does not create a signature, therefore item 2 of categorical failures of `merge-pr.sh` and the `human-merge-required` label on finalize are removed; mandatory human merge of finalize remains opt-in via configuration (repo-level `Мерж: человек` / `merge_policy` ecosystem config; run declaration `merge_authority: human` does NOT apply to the envelope — ADR-ECO-011 D5: it is about result-run merges, and `make spec-loop` declares `human` rigidly, and otherwise you would return to 12 merges per bundle); candidate-PR is always human — that is the act itself. Human merge (candidate always, finalize by setting) — not just a browser button: a command trigger is needed (`make`-target/CLI, console button — form does not matter), which performs the merge from the human's allowlist account, so the §I12 signature remains valid; acceptance — approval cycle of six nodes with 6 human acts instead of 12 and negative control: with the setting enabled the agent refuses on finalize, as today @owner:github:andrei-shtanakov @id:finalize-pr-agent-merge-default
      Owner decision 2026-09-14 (live acceptance E1 on spec-runner#490:
      6 nodes × 2 PR = 12 manual merges per bundle — DarkFactory bottleneck,
      ADR-ECO-011). Contract amendment §I12 (item "the second merge records
      the signature, and the signature must also be recorded by a human") and ADR-ECO-011 — by PR in
      vault before code; here — `merge-pr.sh` (remove failure 2, keep 1, 3, 4),
      `governance/approve_node.py` (finalize label by setting),
      `governance/ops.py`/`spec_loop.py` (agent merge of finalize via the same
      `merge-pr.sh` and continuation of run without human pause),
      human merge trigger — a separate target with the human's profile
      (not `~/.config/review`, that one is ai-prosto).
      COMPLETED: contract — vault#133 (ADR-ECO-011 D5/D6), §I12 and code — PR of this
      branch: `finalize_merge_policy` (ecosystem/repo authority + safety steward,
      without review and without run-level), label on finalize only for human,
      agent merge of finalize via `ops.merge` in the same `--approve-node` call
      with pin to its envelope and pre-merge diff form check (exactly node files,
      exactly three fields; failure → human, request is alive, transient 2/3
      is retried, repeat call merges again), `merge-pr.sh` without
      failure on finalize form, `human-merge.sh` — authority-root,
      `human-merge.sh` / `make human-merge` — human act from their account with
      allowlist check and head pin.
- [ ] Slice B: move the review scope rule into review-kit — `prose-paths.env` vendored in `scripts/review/`, filter lives in `local.sh` and covers three channels @owner:github:andrei-shtanakov @id:review-scope-kit-wave @epic:eco.codex-review-rollout
      Channels — `local.sh`, pre-push hook, `review-pr.sh`. There also becomes
      possible filtering of the code subset within a mixed diff
      (the kit builds diff without pathspec, `local.sh:528`). Cost — a re-vendor wave
      across the fleet.
- [x] Ratio of harness inputs to authority-root is verified by sets, the single exception is named @owner:github:andrei-shtanakov @id:harness-inputs-missing-from-authority-root @epic:eco.tooling — devtools#273, PR of this branch
      The gap was found while closing #271 and existed precisely because both lists
      are fixed as literals in DIFFERENT tests: a divergence between them did not
      turn the run red, and within one day the boundary was caught twice by review, not
      by a test. Now the invariant — set difference equality
      (`test_every_harness_input_is_authority_root_but_the_kit`).
      `review-pr.sh` added to authority-root: it is executed from the tree, and
      its own deterministic gate, unlike the kit, does not exist.
      No cost — 7 out of 7 such PRs the human already merged manually due to the manual
      label; what changed is that this stopped being held by agent memory.
      **Exception — owner decision 2026-09-20:** `scripts/review/`
      remains a harness input, but NOT authority-root. The vendor copy of the kit has
      its own deterministic gate (`attest-vendor.sh` verifies bytes against
      upstream and fails on any path outside inventory), and human-merging
      the re-vendor wave (≈23 PRs across the fleet) would devalue the tool
      built for their cheapness. The gap at that is not theoretical: #264 and
      #266 — kit re-vendor — were merged by agent, and they were covered precisely
      by attestation.
      Both sides of the decision are verified by the behavior of the actual `merge-pr.sh`, not
      by list membership; mutations: removing `review-pr.sh` from SSOT and
      planting a new harness input without authority — the second proves
      that the cross-check catches the next case.
      Along the way `test_shell_reads_authority_ssot_and_hardcodes_nothing` was clarified:
      it does not count comments. `merge-pr.sh` legitimately mentions
      `review-pr.sh` three times in prose; adding the path to `own` would remove
      it from the check entirely, and the subject of the check — the second DEFINITION
      of the list, not a mention.
- [x] Review scope rule is protected at BOTH stages: harness path (acceptance) plus authority-root (merge) @owner:github:andrei-shtanakov @id:review-scope-contract-is-harness-path @epic:eco.tooling — devtools#271, PR of this branch
      The wrapper reads the rule from the tree for early classification and, with
      devtools#270, also passes it to the kit via `REVIEW_SCOPE_RULES`. A PR
      extending `PROSE` to its own paths would make its own diff prose:
      the early branch publishes a scope attestation and does not call the model — the edit
      that disabled review would not itself have passed review. Same class as
      `contracts/approval-branches/` — read but not executed.
      `merge-pr.sh` both formulates the rule ("when adding a read of anything from
      `$script_dir`, verify that the path is covered by `_HARNESS_PREFIXES`"); on
      devtools#270 reading was added, but the check was not.
      Negative control by planting, not by run: a removed prefix fails
      EXACTLY the new case (three prior are green), and the failure shows
      the actual mode — without the guard `accept_pr` would merge such a PR.
      `governance/accept_pr.py` is not in the list and this is not a gap:
      governance python modules are imported BEFORE head materialization, meaning
      they come from the operator's tree, not from the PR.
      **A single harness path turned out to be not enough** (review finding on the PR of this branch,
      major/medium — fair). The canon is recorded in the SSOT authority-root itself:
      "`_HARNESS_PREFIXES` does not close this: it tells you to EXECUTE the trusted
      version at acceptance, not to hand the human a PR that changes it"
      (review #183, round 9). `_HARNESS_PREFIXES` lives only in `accept_pr`, and
      `merge-pr.sh` (guard 4) and S7 runner decide by
      `contracts/authority-root/v1/paths.env`. Without the second half a PR
      rewriting `PROSE` would pass through agent merge — and would remove
      the review gate from ALL subsequent PRs. Therefore the prefix is added to the SSOT
      authority-root as well; behavioral negative control: with the prefix removed
      `merge-pr.sh` returns 0 and merges such a PR.
      Cost: henceforth any edit to the review scope rule goes to the human — and
      this PR too, because it touches authority-root (ADR-ECO-004 I2).
      Residual gap extracted separately (devtools#273): `review-pr.sh` and
      `scripts/review/` — harness paths, but NOT authority-root, meaning the same
      gap at the merge stage remains for them. There too — cross-check of the two
      lists by sets instead of literals: precisely its absence let this
      gap through.
- [x] charter is addressable in `delivers.sources`; gate node index is built from the declared bundle composition @owner:github:andrei-shtanakov @id:charter-addressable-sources @epic:eco.dark-factory — PR of this branch
      Finding from live run S7 `review-pr-unreachable-base-coverage-20260921`
      (2026-09-21): the gate enumerated nodes by its own tuple, charter did not get into it,
      and five references `charter#CON-01`/`#M-01`/`#OUT-02` were rejected as
      "node not in bundle". The CON/M/OUT/RK classes live ONLY in charter — there is no
      other address for origin-from-constraint or metric in the bundle.
      Fixed by class, not instance: the index composition is derived from
      `bundle_dag.node_filenames(dag_for(...))`, no second node list
      remains. Along the way definition multiplicity reaches the reference check
      (`node_id_counts` instead of `node_ids`): a doubly-defined id is rejected
      as ambiguous, not silently resolved. Contract clarification — §3b.2
      of spec decomposition-node; charter grammar (`#### <ID>: <title>`) —
      in authoring DSL.
- [ ] Cover with a test `die 2` for a truly unreachable base @owner:github:andrei-shtanakov @id:review-scope-unreachable-base-coverage @epic:eco.codex-review-rollout
      The fetch hoist extended the class of affected runs — before, only repos with
      fp-kit received the failure, now also repos with an old kit that previously
      let the kit itself handle the base fetch.
- [x] Agent instructions do not leave review scope as prose: `CODE_OVERRIDE` in SSOT review scope covers `.claude/*`, `.agents/*` and `CLAUDE.md`/`AGENTS.md` at any depth @owner:github:andrei-shtanakov @id:review-scope-code-override-agent-instructions @epic:eco.tooling — SSOT: PR #270; kit copy: re-vendor PR #283
      Accepted per devtools#265 (`from: atp-platform#review-kit-catchup-scope`).
      Found by the review pipeline on atp-platform#329 (major, confidence medium);
      class is fleet-wide, so fix in SSOT, not repo-config.
      Coverage regression of slice B: before it, diff went to the reviewer in full; after —
      a branch with only `SKILL.md` or root `CLAUDE.md` gives scope=prose and
      no verdict is issued at all. `CLAUDE.md` at that is not covered by
      authority-root either, although it is exactly where `merge_policy`, "Мерж: человек"
      and paid run budget live.
      **Done by PR of this branch:** `contracts/review-scope/v1/prose-paths.env` —
      eight globs in `CODE_OVERRIDE` plus rationale in header; tests
      `test_agent_instruction_files_are_code` (8 paths) and baseline half
      `test_agent_instruction_lookalikes_stay_prose` (`docs/claude-notes.md`,
      `docs/CLAUDE-migration.md` etc. remain prose — without it the assertion
      is satisfied by glob `*`).
      SSOT fix alone was not enough, and the argument "early classification
      fires before the kit, so the paid channel is covered" turned out to be wrong:
      it fires earlier, but does not override the kit's OWN filter, which
      read its vendor copy (`local.sh:227`). The discrepancy gave an outcome worse
      than non-coverage — kit's `exit 5` is not parsed in the fp branch `case "$fp_code"` and
      degraded to `die 3` (run fails, `accept_pr` stops acceptance),
      and in the full run the same 5 went to kit-filtered attestation, meaning
      approve without a model glance. Blast radius — the entire fleet: the wrapper for all targets
      reads one copy of SSOT, the kit in each target — its own.
      Therefore `run_kit` passes `REVIEW_SCOPE_RULES` to the kit = the same file by
      which the wrapper classified (23 out of 24 fleet kits understand the variable;
      the twenty-fourth has no scope filter at all and will not return code 5).
      Along the way the path is absolutized at the read site: the kit works from
      the head-worktree, and the relative operator `REVIEW_SCOPE_CONTRACT`
      after `cd` would point inside the PR-head under review.
      Consequence: `review-pr.sh` — a harness path, therefore **human merge**,
      and review — from the trusted tree.
      **Closed 2026-09-21 by re-vendor PR #283** (steward delivered both
      halves in one PR #182, `5bfd829`). Kit copy
      `scripts/review/prose-paths.env` carries the same eight globs; keys
      `PROSE` and `CODE_OVERRIDE` match our SSOT byte-for-byte, copy provenance —
      `VENDORED: devtools @ 8cd6456`, our own commit from #270. Before this
      the rule was in effect only in the early classification wrapper, while pre-push
      and direct `local.sh` filtered by the old list.
      The neighbor request (devtools#265) remains open: its DoD includes
      delivery to atp-platform, and that is a re-vendor wave across the fleet —
      `review-kit-next-wave` on the steward side, not our item.
- [ ] Skills do not leave review scope as prose: `skills/*` and `*/skills/*` in `CODE_OVERRIDE` SSOT review scope @owner:github:andrei-shtanakov @id:review-scope-code-override-skills @epic:eco.tooling — SSOT: PR #825; kit copy: awaiting re-vendor
- [ ] `discovery show` fixtures taken from previous pin `91543b1`: take real output at current discovery pin (`a8550b5`, contract v1.3), rename the previous one to `old_pin_91543b1.json`, fix attribution in `tests/test_lite_interview_state.py` @owner:github:andrei-shtanakov @id:discovery-show-fixture-repin @epic:eco.dark-factory — minor review PR #831; `_parse` compatibility with `a8550b5` verified manually 23.11
- [ ] `tools/check_discovery_pin.py` checks only the brief contract version string (`vX.Y` from the header), not bytes: a contract change in discovery without a version bump will pass the gate. Check sha256 of the body against the vendored copy (or fail on byte mismatch with the same version) @owner:github:andrei-shtanakov @id:discovery-pin-contract-bytes @epic:eco.dark-factory — minor rekey review PR #831
      Accepted per devtools#824, review finding #823. The `skills/` catalog holds
      agent instructions (spec-bridge, darkfactory). `install.sh` installs
      darkfactory on colleague machines with `allowed-tools`. **Done by PR #825:**
      globs in SSOT, tests `test_agent_instruction_files_are_code` (+3 paths)
      and `docs/skills-overview.md` in the baseline half. The `review-pr.sh`
      channel is covered immediately: the wrapper passes SSOT to the kit via `REVIEW_SCOPE_RULES`.
      **Remainder — same class as the item above before #283:** kit copy
      `scripts/review/prose-paths.env` (pin `scripts/review/PIN`, edit
      only by re-vendor) does not carry the new globs. Pre-push and direct
      `local.sh` on a range from only a skill give `exit 5` ("everything
      filtered as prose"). Closed by kit re-vendor from steward
      after steward picks up the SSOT. Request — inbox-issue in steward
      after merging #825. In the fleet, top-level `skills/` also exists in libretto and
      prose.

## Incoming 2026-09-23/24 (inbox, accepted 2026-09-25)

> Four ADR-ECO-006 requests accepted by owner in one decision. Order:
> #381 first (small scope, does not wait for neighbors); #386 + #388 in one delivery —
> both edit `governance/task_bridge.py` render and rely on spec-runner
> 4.1.0 (released, tag `v4.1.0`; local CLI — 4.1.0), no blocker; #382 —
> largest, starts with spec, not code.

- [x] Fleet plan-check shows `PF-OWNER-REPO-SELF` and distinguishes self-owner in the ownership summary (inbox devtools#381, slug: plan-fields-self-owner-reporting; from: prograph-vault#164) @owner:github:andrei-shtanakov @id:plan-fields-self-owner-reporting @epic:eco.plan-fields — PR of this branch
      Three levels, one bump is not enough: (1) plan-fields pin in `pyproject.toml`
      (dispatcher `65f03ea`) → version with `f3d3581`; before bump compare
      old and candidate pin on one TODO/manifest snapshot — diagnostics,
      warnings/errors, ownership matrix, exit code in default and `--strict`
      (between pins came epics, `@dag`, `@id` check); (2) `check-plan-fields.py`
      render stops discarding `PF-OWNER-REPO-SELF`,
      other `PF-OWNER-*` untouched; (3) `_ownership_bucket` takes
      self-owner from the package's public classification (`views`).
      **Done:** pin → dispatcher `f7f2cbc` (plan-fields 0.8.1 → 0.11.0,
      package tip, contains `f3d3581`). Comparison on one fleet snapshot
      2026-09-25 (23 repos, 834 nodes): checker output on old and new pin
      matched byte-for-byte (0/0, rc=0 in default and `--strict`); raw
      package diagnostics differ exactly by `PF-OWNER-REPO-SELF`=30
      (deployer 27, github-checker 2, dispatcher 1), other codes equal.
      After the fix these 30 — warnings; daily `fleet-plan-check` calls
      checker without `--strict`, exit does not change. New bucket `self-owned`;
      an item without `@id` has no package verdict, there the previous key
      manifest check is used (on the fleet such repo-owner items — 0). Three tests on
      synthetics, four mutations (filter back, filter removed, verdict not
      passed, self→repo-owned) — each turns a test red.

- [ ] Job summary `fleet-plan-check` keeps ownership summary visible with dozens of warnings @owner:github:andrei-shtanakov @id:fleet-plan-check-summary-keeps-notes @epic:eco.tooling
      Review finding PR #395 (minor, medium): summary takes `tail -40` of log,
      and checker prints notes BEFORE warnings — 30 `PF-OWNER-REPO-SELF` push
      the `ownership:` line past the tail (full log remains in artifact). Fix —
      in `.github/workflows/fleet-plan-check.yml`, this is authority-root: separate
      PR, human merge.

- [x] Bridge declares repo-local stage profile `workstream` and approves tasks via `spec approve tasks --profile workstream`, removing `--conform-approve` (inbox devtools#386, slug: workstream-stage-profile; from: spec-runner#338) @owner:github:andrei-shtanakov @id:workstream-stage-profile @epic:eco.dark-factory — PR of this branch
      Delivered at neighbor PR spec-runner#589 (`125ab40`), included in 4.1.0.
      Profile `spec/profiles/workstream.yaml`: `decomposition` — external
      stage (`external: true`, `path: workstreams/{ws}/spec/30-decomposition.md`),
      `tasks` — upstream from it; for legacy modes 3/4 — same view with
      `15-behaviour-spec.md` / `20-design.md`. Done criterion: `spec
      approve tasks` with profile gives the same frontmatter as today's
      `--conform-approve`, and `conform_approved` is removed.
      **Done:** `deliver` places `spec/profiles/<name>.yaml` in the same
      commit as the spec (`workstream` / `-legacy3` / `-legacy4`; node path —
      placeholder `{ws}`, therefore non-standard `bundle_dir` —
      failure; baseline in place does not go into commit, foreign edit — failure before
      branch). Normalization removed, stamp delivery preserved:
      `--deliver-approve` CHECKS the stamp (`status: approved`, `traces_to`
      starts from anchor, pin = blob of current node bytes) and does not overwrite
      it; `--conform-approve` fails with named replacement. Owner decision 2026-09-25: literal "same frontmatter" is absent —
      spec-runner appends to the anchor ids found in the node (+51 on the real
      spec-runner#485 spec), this is accepted. Live contract on spec-runner
      4.1.0: approve with profile → check passes; node edited + approve
      without profile → failure; same node + approve with profile → passes.

- [ ] Non-standard `--bundle-dir` fails at run input, not at tasks-spec delivery @owner:github:andrei-shtanakov @id:bundle-dir-layout-refused-at-start @epic:eco.dark-factory
      Review finding PR #396 (minor, high): stage profile expresses the node path
      only as `workstreams/{ws}/spec`, so `deliver` refuses otherwise
      layout — but only after S0–S8. Currently the refusal is honest and names the
      exit (restart with the default layout); in 16 ledgers there are
      0 non-standard layouts. The fix — a check in the runner's `start` /
      spec-loop (and in recovery `_bundle_dir_from_pr_files`).

- [x] R16 runner: inconsistent auditor output and an exception inside a run must not produce a "clean week" or a false `missed` @owner:github:andrei-shtanakov @id:r16-runner-output-integrity @epic:eco.tooling — PR of this branch
      Review findings from PR #399 (major medium + 2 minor); behaviour carried over from
      `run.py` verbatim (spec §0 p.5), so it was not fixed during the port:
      (1) `problems()` builds claims only from parsed verdict lines and does not
      cross-check them against summary counters — a summary `changed: 2` without
      verdict lines will close the issue as "all unchanged"; (2) an exception after
      `decide()=run` leaves no receipt — the attempt is not counted (MAX_ATTEMPTS is
      bypassed), and the next cycle will mark this `missed`; (3) `statuses` — an open
      pass-through of summary into a closed schema: a new auditor status will make
      receipts invalid under v1. Fix — inconsistency = `failed`,
      `try/except` around the loop body with a `failed` receipt, filter statuses against
      the known set.
      **Done:** `audit_inconsistency` — unknown summary key,
      unknown verdict status, or mismatch between any status counter and the number
      of verdict lines ⇒ attempt `failed`, delivery `skipped`, issue not
      touched (live auditor measurement 2026-09-26: one line per assertion,
      counters match 9/1/2). Attempt body in `try/except
      Exception` ⇒ receipt `failed` + `delivery: failed` ("delivery state
      unknown"), attempt counted, no false `missed`. `statuses` —
      only `KNOWN_STATUSES` (pinned to `STATUSES` kb_freshness.py:75).
      Three old test stubs were contradictory output (summary without
      verdict) — stubs fixed, not the code. 7 mutations, all caught.

- [x] ~~Bridge prints `**Scenarios:**` in verify-tasks (inbox devtools#388, slug: verify-task-scenarios-line; from: spec-runner#402)~~ @owner:github:andrei-shtanakov @id:verify-task-scenarios-line @epic:eco.dark-factory — NOT DOING: #388 closed not planned 2026-09-25 based on measurement
      Delivered at the neighbour PR spec-runner#590 (`4d10e5b`), included in 4.1.0.
      Next to `**Mode:** verify_first` the verify-task render in
      `governance/task_bridge.py` prints DT scenarios (`t.scenarios`),
      format id `[A-Z]+-\d+[a-z]?` comma-separated on one line. Deliver
      together with devtools#386 — same render surface.
      **Why not doing** (owner decision 2026-09-25): in both
      delivered verify-tasks of the fleet (spec-runner TASK-003: BEH-23;
      kapelle TASK-007: BEH-14, BEH-30) scenario ids are absent from group files —
      verify checks tests written BEFORE the spec. The line would give both
      a terminal rejection on a valid input. Reopen if verify-DT
      starts referencing marked tests or the check gains a mode
      for an unmarked group.

- [x] R16 runner graduates from dev-scratch to devtools and runs on VPS as a separate service (inbox devtools#382, slug: r16-runner-graduation; from: prograph-vault R16, vault#151–#166) @owner:github:andrei-shtanakov @id:r16-runner-graduation @epic:eco.tooling
      Currently `_cowork_output/cadence/r16/run.py` under launchd on the laptop —
      missed Tuesdays. Acceptance (from the request): code in devtools without
      reading `_cowork_output/`, logic as-is (cycles, `decide`, `missed`,
      `flock`, issue dedup via direct `gh issue view`); receipt schema
      (`schema_version: 1`) — devtools contract, Robin vendors a copy;
      VPS service with its own writable clones (`--target
      published` performs fetch). Start with the spec: receipt contract and
      VPS deployment are decisions, not a code port. Telegram part —
      a separate request in robin-runtime, not here.
      **Spec:** `docs/superpowers/specs/2026-09-25-r16-runner-graduation-design.md`
      (design agreed with owner 2026-09-25: same VPS, its own
      user `r16`; zone `Asia/Tbilisi` in code; request item 5
      deferred; Mac guardian disabled with named gap). Item
      closes after deployment acceptance (§4.4), not after code merge.
      **Code merged:** PR of this branch — `r16_runner.py`, contract
      `contracts/r16-receipt/v1/`, `deploy/r16/`. Item awaits §4.4 acceptance
      by owner (deployment and Mac → VPS handover). Completed Mac attempts
      (`completed`/`failed` without `producer.host`) — history before the contract;
      `missed` are always validated against the schema (contract README).
      After merge — inbox-issue in robin-runtime (reading receipts, cycle,
      Telegram).
  - [x] Acceptance §4.4 p.4: first VPS receipt `2026-09-29.json` (Tue after 09:30 Tbilisi) — owner/group `r16`, mode 640, `producer.host` = VPS, status ok, delivery of issue `kb-freshness` to prograph-vault by ai-prosto (first write with `public_repo` token), schema `contracts/r16-receipt/v1/`. Then: delete the backup plist in `~/Library/LaunchAgents.disabled/`, close #382, check off the item. @owner:github:andrei-shtanakov @id:r16-first-vps-receipt @epic:eco.tooling
    Passed 2026-09-29: `/srv/r16/state/receipts/2026-09-29.json` — `r16:r16-readers` 640 (per `deploy/r16/README.md`), `execution: completed`, `ok: true`, `producer.host: pr0sto.net`, delivery `created` → prograph-vault#169 by ai-prosto with label `kb-freshness` (first write with `public_repo` token), schema `contracts/r16-receipt/v1/schema.json` — 0 errors. Backup plist `dev.atp.r16-kb-freshness` deleted. Issue dedup was not checked in this cycle (first issue) — will show on the next one.

## selfcheck — devtools and fleet self-diagnostics (spec 2026-09-25, plan 2026-09-26)

- [x] selfcheck S1: devtools self-diagnostics — static probes, usage graph, duplicates, LLM calls, delta; report-only (spec `docs/superpowers/specs/2026-09-25-selfcheck-design.md`, plan `docs/superpowers/plans/2026-09-26-selfcheck-s1.md`; pair — PR #402) @owner:github:andrei-shtanakov @id:selfcheck-s1 @epic:eco.tooling
- [x] selfcheck S2: `--fleet` — edges from all manifest repos, `confirmed` dead becomes reachable @owner:github:andrei-shtanakov @id:selfcheck-s2 @epic:eco.tooling
- [x] selfcheck: narrow the unresolved-call zone without a literal suffix — currently it's "the entire caller's directory" (§3.2.3), on devtools the zone is too wide and hides dead; separate from S2 per owner decision 2026-09-26 @owner:github:andrei-shtanakov @id:selfcheck-zone-narrow @epic:eco.tooling
- [x] selfcheck: fleet integrity — non-UTF-8 paths do not crash the run, display name collision gives `unreadable`, `fleet:count` cross-checks the composition against an independent raw manifest recount (devtools#409, devtools#412) @owner:github:andrei-shtanakov @id:selfcheck-fleet-integrity @epic:eco.tooling
- [x] selfcheck: probe runtime — timeout kills the process group, `uvx semgrep` environment pinned with `-c`, PartialParsing semgrep → `partial` per §4.2 (owner decision 2026-09-27; devtools#408) @owner:github:andrei-shtanakov @id:selfcheck-probe-runtime @epic:eco.tooling
- [x] selfcheck: delta fates — `unverified` participant markers in report.json are not held on a shared reference, non-file anchors (`cli:`, `allow:`, unknown) do not produce a false `resolved: file-removed` (devtools#407) @owner:github:andrei-shtanakov @id:selfcheck-delta-fates @epic:eco.tooling
- [x] selfcheck: review debt #422/#424 — anchor kinds in spec §2.1/§4.3 and a completeness test for them, `allow:` judged against the read config, semgrep pin completeness against a live environment, test-interruption flakiness (devtools#423, devtools#425) @owner:github:andrei-shtanakov @id:selfcheck-debt-423-425 @epic:eco.tooling
- [x] selfcheck: parse coverage — `file:` in allowlist covers shell anchor `llm:<path>`, make calls (`-C`/`-f`, `${MAKE}`, all targets), `pi` in the semgrep shell rule, BOM/UTF-16 in vendor declarations (devtools#411) @owner:github:andrei-shtanakov @id:selfcheck-parse-coverage @epic:eco.tooling
- [x] selfcheck: report and CLI — surface counters in report.md header, warning for each dead `--path`, own fleet canary failure message, canary removed after run (devtools#410) @owner:github:andrei-shtanakov @id:selfcheck-report-cli @epic:eco.tooling
- [x] selfcheck: non-UTF-8 names outside the corpus channel — git history and `fate()` read the original checkout by raw name, `--sched-dir` plist names in display form (devtools#420) @owner:github:andrei-shtanakov @id:selfcheck-non-utf8-raw-reads @epic:eco.tooling
- [x] selfcheck: zone-narrow debt — C1 form test checks "never confirmed" with a baseline half, fate `operator-missing` in the delta (skipped is not a recheck), hint distinguishes deleted from excluded path (devtools#415) @owner:github:andrei-shtanakov @id:selfcheck-zone-narrow-debt @epic:eco.tooling
- [x] selfcheck: anchor-kinds completeness test sees subkind `f"kind:sub:{…}"`, concatenation `"kind:" + …` and single quotes; scanner verified by planting (devtools#428) @owner:github:andrei-shtanakov @id:selfcheck-anchor-kinds-test @epic:eco.tooling
- [x] selfcheck S3: all manifest repos — static probes by markers (cargo-machete, `llm-sites` for TS), cross-repo ast-duplicates (pair #421, impl #426, #431; live acceptance §10.9 2026-09-27 — all 7 items, `_cowork_output/devtools-selfcheck-s3-acceptance-2026-09-27.md`) @owner:github:andrei-shtanakov @id:selfcheck-s3 @epic:eco.tooling
- [ ] selfcheck S4: probes that execute target code (clippy, credo, `mix xref`, knip) — **deferred** by owner decision 2026-09-28: fleet measurement yielded 0 actionable findings (clippy@arbiter and credo@kapelle duplicate owner CI, `mix xref` — only Phoenix/Ecto runtime cycles, knip without `knip.json` at spec-runner-vscode — 12/12 false unused files), cost — network and time (`mix deps.get` kapelle 670 s) plus sandbox; note `_cowork_output/devtools-selfcheck-s4-measure-2026-09-28.md`. The clippy@prograph gap went to the owner (prograph#59). The return condition is checked by a sensor, not memory: probe `lint-coverage` (spec §12.4) found rust/elixir/ts repos without a CI linter, without a closed issue to the owner. knip — only if the spec-runner-vscode owner wants to use it (with `knip.json`). Open at time of return: what sandbox is available on VPS (Linux; on Mac `sandbox-exec` and podman `--network none` work) @owner:github:andrei-shtanakov @id:selfcheck-s4-spec @epic:eco.tooling @trigger:"header line of a `make selfcheck ARGS=--all` run report.md: «S4: return condition met» (spec §12.4)"
- [x] selfcheck: static linter coverage check — walk fleet workflows and match repo languages (S3 markers) against linter runs (clippy / credo / ruff / eslint|knip); no target code execution, no network, seconds; finding = repo with a language and no linter in CI. Replaces S4 in its only real role and serves as the return condition for it (owner decision 2026-09-28) (probe `lint-coverage`, spec §12; measurement at introduction — 8 gaps, all with owner issues; six Python gaps in neighbours closed same day (deployer#109, prograph#61, github-checker#47, impresario#56, disputatio#156, discovery-toolkit#25), still open: prograph#59 (rust) and devtools#461) @owner:github:andrei-shtanakov @id:selfcheck-lint-coverage @epic:eco.tooling
- [x] selfcheck S5: `--judge` — toolless judge over llm-replaceable and duplicate candidates (pair #440, impl #442; live acceptance §11.7 2026-09-28 — all 4 items, `_cowork_output/devtools-selfcheck-s5-acceptance-2026-09-28.md`; debt #444) @owner:github:andrei-shtanakov @id:selfcheck-s5 @epic:eco.tooling

## conductor — fleet orchestrator agent (spec 2026-09-29)

Design: `docs/superpowers/specs/2026-09-29-conductor-design.md` (agreed with
owner by sections 2026-09-29). Slices 0–3 and D — spec §11; each slice is
its own slice-spec/plan pair.

- [ ] conductor: unified fleet expectation graph, active expectation checking, work order by `roadmap.toml`, actions by autonomy levels 0–3, cross-repo request node @owner:github:andrei-shtanakov @id:conductor @epic:eco.tooling
- [x] conductor slice 0 — advisor: graph, expectations, order, `status/why/plan/run`, snapshot, level-0 timer; acceptance — replay on saved inputs, top of queue matches owner priorities — accepted by owner 2026-09-30: code #509 (+ #513), roadmap umbrella#47, acceptance on Mac and VPS vmi3423913 (graph complete), top of queue matched priorities (led to spec-runner#620, merged); minor debt — #511, umbrella#48 @owner:github:andrei-shtanakov @id:conductor-slice-0 @epic:eco.tooling
- [ ] conductor slice 1 — write acceptance (spec `docs/superpowers/specs/2026-09-30-conductor-slice-1-design.md` §9; code merged #536/#538/#542): owner creates a GitHub App and key (`docs/conductor/acceptance/github-app.md`), sandbox repos `conductor-sandbox`/`-outside` and installs App on sandbox only; sandbox populated per `docs/conductor/acceptance/sandbox.md`, one-day soak, A1–A13 run on VPS, receipt per `TEMPLATE-slice1.md`; then — install on fleet, one week of shadow and `enabled_actions` steps (`deploy/conductor/README.md`, "Slice 1 — write"). 2026-10-04: A1–A13 run passed (A5 — partially); double-run A5 (fixtures #13–#15) done 2026-10-08 — PASS, receipt `docs/conductor/acceptance/2026-10-04-slice1.md` (defects D1–D3 → #563/#564/#566) — receipt accepted: devtools#569 merged by owner 2026-10-09 (5ea4263). 2026-10-11: App installed on fleet, `init-state` on VPS executed, fleet shadow running (profile `fleet`, `shadow = true`, umbrella autonomy 0); first shadow run revealed an owner queue read defect — devtools#591, together with #565 (devtools#590) deployed to VPS; sandbox roadmap returned to `autonomy = 0`, `enabled_actions = []`. Item open until step decision: one week of shadow (~until 2026-10-18) → `stage-report` → owner decision on first `enabled_actions` step @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:conductor-slice-1

## Incoming 2026-10-01/02 (inbox, accepted 2026-10-03)

- [x] `--deliver-approve`: stage profile under target ignore-rule and stamp branch on old base (inbox devtools#543, slug: deliver-approve-profile-add-ignored; from: spec-runner#647) @owner:github:andrei-shtanakov @id:deliver-approve-profile-add-ignored @epic:eco.dark-factory — PR of this branch
      Class #487 only fixed a NEW file: `check-ignore` without `--no-index`
      does not treat a tracked profile as ignored, and `git add` under
      an ignored directory fails with rc 1 — now `--no-index`. Without
      an open PR and without own work on the branch (head is an ancestor of base) the stamp
      branch is re-rooted from the run base (`switch_to`, `git switch -C`),
      the stamp travels uncommitted with the tree; a branch with its own commit
      (crash-window "commit exists, no PR", terminal review #549) is taken as-is.
- [x] approve-node: candidate-PR text follows the live claim composition (inbox devtools#539, slug: approve-node-pr-text-follows-claim; from: spec-runner#640) @owner:github:andrei-shtanakov @id:approve-node-pr-text-follows-claim @epic:eco.dark-factory — PR of this branch
      Claim expansion stays (W4 — design+acceptance in one claim).
      The claim records `candidate_nodes` — nodes declared by PR text;
      divergence from `nodes` → `gh pr edit` of title and body BEFORE push, so the PR
      does not declare less than finalization will sign.
- [x] `--supersede`: loud report of a started task whose status was not carried over (inbox devtools#541, slug: supersede-carries-done-status; from: spec-runner#644) @owner:github:andrei-shtanakov @id:supersede-carries-done-status @epic:eco.dark-factory — PR of this branch
      Owner decision 2026-10-03: transfer stays byte-exact per §I11 (transferring
      `DONE` by TASK-id rejected — changed body is not proven complete).
      Tasks of the previous revision with a status above `TODO` whose block is not recognized
      are named explicitly: `carry.lost_status` in the ledger, lines in stdout and
      a ⚠️-paragraph at the top of the revision PR body — before human approval.
- [x] Spec review mode (`local.sh --spec`) for kit consumers (inbox devtools#501, slug: review-kit-spec-mode-rollout; from: steward) @owner:github:andrei-shtanakov @id:review-kit-spec-mode-rollout @epic:eco.tooling
      Owner decision 2026-10-03 (variant A): kit `local.sh` + PIN @ steward
      bac7975 — devtools#558 and spec-runner#657 under `attest-vendor.sh`, agent merge;
      after merge verify that `review-kit-drift` clears. Prompt
      `review-prompt-spec.md` goes only to spec-runner and devtools —
      separate PRs after steward#200 is fixed (review devtools#557,
      blocker: §5 makes clean removal of an acceptance criterion unreportable),
      with a re-review for that scenario. `--spec` forwarding in `review-pr.sh`
      (request item 2) — not before steward#199 (`--spec` silently overwrites
      the trusted `REVIEW_PROMPT`). Kit wave to the remaining 18 consumers
      (owner decision 2026-10-04, after confirming the procedure on two)
      MERGED: 18 PRs under `attest-vendor.sh`, agent merge; check against
      `origin/<default>` — 21/21 consumers on `steward @ bac7975`,
      `local.sh` blob 2127990; manual `review-kit-drift` — success at all
      repos where it exists (spec-runner, atp-platform, maestro, arbiter, kapelle).
      Only open: prompt (steward#200) and forwarding (steward#199).
      Blockers cleared 2026-10-10: steward#199 and steward#200 closed 2026-10-06
      in batch steward#203 (merge `e0ab116`). That same batch changes kit bytes
      beyond pin `bac7975` — `scripts/review/local.sh`,
      `scripts/review/build-prompt.sh` and `.github/codex/review-prompt-spec.md`,
      so the remainder is not just one prompt layout but: (1) re-vendor kit to
      `e0ab116` (spec-runner and devtools first, then the remaining 19 —
      per 2026-10-04 procedure); (2) prompt `review-prompt-spec.md` at spec-runner
      and devtools with a re-review for the clean criterion removal scenario;
      (3) optionally — `--spec` forwarding in `review-pr.sh`. Wave start —
      owner decision.
      Owner decision 2026-10-10: first wave — spec-runner and devtools;
      `--spec` forwarding out of scope; item not to be closed until rollout complete.
      First wave: kit — devtools#585, spec-runner#667 (`attest-vendor.sh`,
      8 of 8); prompt — PR of this branch and PR in spec-runner, normal review.
      Criterion removal scenario verified by live `local.sh --spec` run:
      weakening an agreed spec — `major`/high, twin with removed behaviour — no findings (docs/evidence/2026-10-10-review-kit-spec-mode-wave1.md).
      Next — remaining 19 consumers after first-wave verification.
      2026-10-11: prompt updated to steward `5d5551e` (steward#205, blob
      `3026f89`) at devtools and spec-runner — PR of this branch and PR in spec-runner,
      human merge; minor scenario verified (evidence, section
      "Prompt revision"). Kit wave to remaining 19 (owner decision
      2026-10-11) — separately, without prompt.
      Kit wave to 19 MERGED 2026-10-11 (arbiter#120 … maestro#253, 19 PRs under
      `attest-vendor.sh`, agent merge): check against `origin/<default>` — 21/21
      consumers on `steward @ e0ab116`, `checksum.sh --pin` clean;
      `review-kit-drift` — success at all repos where it exists (arbiter, dispatcher,
      atp-platform, kapelle, maestro). Prompt `5d5551e` merged by human
      (devtools#587, spec-runner#669). Final prompt revision — steward
      `3da15b9` (steward#207/#208, blob `33f1eab`), kit unchanged in it:
      PR of this branch and PR in spec-runner, human merge; external fact per §2
      verified on the stand (evidence, section "Prompt revision steward
      `3da15b9`"). Merging both PRs completes the rollout; `--spec` forwarding in
      `review-pr.sh` — out of scope (owner decision 2026-10-10). Known
      upstream remainder (prompt header does not name §1 rule) — at steward,
      does not block rollout.
      Merged 2026-10-11 (devtools#588, spec-runner#670). Upstream tail closed
      steward#209 → steward#210 (merge `007d004`, blob `9c5d62c`: `confidence`
      of the external-fact question — `medium`, header names §1); prompt of both
      consumers brought to this revision — PR of this branch and PR in spec-runner,
      human merge; stand — evidence, section "Prompt revision steward
      `007d004`". No known upstream remainders.

## Fleet config policy for spec-runner config (owner decision 2026-10-04)

> spec-runner config lives in every repo; some keys are fleet policy
> written as copies, and the copies diverged silently (`harness_guard: strict`
> only at spec-runner and devtools). Policy SSOT — contract in devtools,
> sensor names deviations; owner of each repo fixes.

- [x] Contract `contracts/fleet-config-policy/v1/policy.toml` and sensor `fleet_config_policy.py` (`make config-policy`), first key — `harness_guard: strict` @owner:github:andrei-shtanakov @id:fleet-config-policy-sensor @epic:eco.tooling — PR of this branch
- [x] Sensor: Maestro mode (`project.yaml` → `extra_executor_config.executor`) and protection by pinned spec-runner version (`uv.lock` ≥ `protected_since`; empty — fixes not released, nobody is protected), exit 3 — "values comply, protection not confirmed" (owner decision 2026-10-04) @owner:github:andrei-shtanakov @id:fleet-config-policy-maestro-version @epic:eco.tooling — PR of this branch
- [ ] Set `protected_since` in the contract once a spec-runner release ships the guard fixes (RED/verify-first and post-GREEN — currently in CHANGELOG [Unreleased]) @owner:github:andrei-shtanakov @id:fleet-config-policy-protected-since @epic:eco.tooling
- [ ] Pin spec-runner ≥ 2.14.0 at arbiter, atp-platform, research-bench: `uv.lock` holds 2.9.0, key `harness_guard` is silently ignored; version decision — repo owners (owner decision 2026-10-04) @owner:github:andrei-shtanakov @id:fleet-config-policy-pin-bump @epic:eco.tooling @blocked_by:arbiter#119 @blocked_by:atp-platform#345 @blocked_by:research-bench#43
- [ ] maestro: find the source of spec-runner config for its own repo and the supported way to set policy — open gap, not an exception (maestro#251 closed: dual-mode forbids tracking the config, Maestro overwrites it without the key) @owner:github:andrei-shtanakov @id:fleet-config-policy-maestro-self @epic:eco.tooling @blocked_by:maestro#252
      Found 2026-10-04: source — Maestro project configs, and they do not have to
      live in the target repo. For maestro as a Mode-2 target —
      `v010-prep.yaml`, `examples/dogfood-maestro.yaml` (without `spec_runner` →
      default `warn`). More broadly: `proctor-a-*.yaml` in the maestro repo target
      proctor — proctor runs through Maestro go in `warn` despite the
      merged proctor#74 (Maestro overwrites the config without the key), and the sensor
      does not see this (reads `project.yaml` only in the target repo).
      Supported way — in Maestro itself (`harness_guard` field defaulting to `strict`
      or preserving the key from the target config): request
      maestro#252. After decision — teach the sensor the resulting value of runs
      through Maestro.
- [x] research-bench, steward: `project.yaml` has `spec_runner` (Maestro will generate a config defaulting to `warn`) — found by sensor in Maestro mode; included in the wave by owner decision 2026-10-04 @owner:github:andrei-shtanakov @id:fleet-config-policy-maestro-extra @epic:eco.tooling — research-bench#42; steward#201 (key in source `spec/maestro-base.yaml`, `project.yaml` — generated by `steward-compile`)
- [x] Bring fleet to policy: `make config-policy` at introduction (2026-10-04) — 8 `harness_guard` deviations: violation (config exists, key absent → `warn`) — arbiter, atp-platform (legacy `spec/executor.config.yaml`), dispatcher, proctor; unconfigured (tasks-specs exist, no config) — discovery, disputatio, kapelle, maestro (maestro's root `executor.config.yaml` is not read by spec-runner). Delivery form — owner decision (requests to repo owners or a PR wave) @owner:github:andrei-shtanakov @id:fleet-config-policy-rollout @epic:eco.tooling
      Decision 2026-10-04 — PR wave. Merged: arbiter#118, atp-platform#344
      (value present, but spec-runner 2.9.0 < 2.14.0 pinned — key
      ignored; dependency update — owners' call, not considered protected),
      dispatcher#300, proctor#74. Maestro-repos — via
      `project.yaml`: kapelle#101, discovery#62; disputatio was already compliant
      (false sensor positive). maestro#251 closed — see item
      fleet-config-policy-maestro-self.
      Result 2026-10-04 (sensor after wave): value `strict` compliant at
      12 of 13 repos in scope; exception — maestro (open gap,
      maestro#252). No one is considered protected: guard fixes not
      released (`protected_since` empty).

## Approval act via human approve (spec rev 15 + plan, devtools#611)

> Spec `docs/superpowers/specs/2026-10-12-approval-act-review-design.md`, plan
> `docs/superpowers/plans/2026-10-12-approval-act-review.md` (agreed by owner 13.10).
> Execution — subagent-driven only; integration review of the approval path after A, B, C and
> before Task 19.

- [x] Part A — clean core `governance/act_*` (Tasks 1–10, 5a), PR → human merge (authority-root) — devtools#613 (06bed62); part B outcome and obligations — `docs/superpowers/plans/2026-10-12-approval-act-review-part-a-notes.md` @owner:github:andrei-shtanakov @id:approval-act-core @epic:eco.dark-factory
- [ ] Part H — human steps: H1 (`approval-policy`: `modes.yaml`, `actors.yaml`, `AUTHORIZED_MERGER_ACCOUNTS`, rebase-merge disabled, ruleset; stand `df-roles-probe-policy`, `df-roles-probe-devtools`), H2 (bootstrap `contracts/approval-policy-source/v2/`) @owner:github:andrei-shtanakov @id:approval-act-human-setup @epic:eco.dark-factory @blocked_by:todo://devtools/approval-act-core
- [x] Part B — node integration (Tasks 11–16, 12a, 13a, 15a); gates: release M0 → task detailing against actual API → review of updated plan → implementation @owner:github:andrei-shtanakov @id:approval-act-node @epic:eco.dark-factory @blocked_by:todo://steward/approval-facts-v3 @blocked_by:todo://devtools/approval-act-human-setup
- [ ] Part C — brief path `review/v1` (Task 17) @owner:github:andrei-shtanakov @id:approval-act-brief @epic:eco.dark-factory @blocked_by:todo://discovery/approve-review-v1 @blocked_by:todo://devtools/approval-act-node
- [ ] Part D — live acceptance M3 (Task 18): stand, then real product; destructive scenarios — stand only per Task 18 conditions @owner:github:andrei-shtanakov @id:approval-act-acceptance-m3 @epic:eco.dark-factory @blocked_by:todo://devtools/approval-act-brief
      Integration review of part B (02.11, deferred): forge clock more than 8 s ahead —
      code 2 "clock drift", in `_open` — `waiting_human_approval` until the second arrives (runbook
      step, table item 7); live JWT App run and installation rights confirmation (item 9e);
      symlink inside `apps/` — operator key directory (item 9c, or in 2b); before acceptance —
      `@id:act-merge-app-env-scope` (item 9b, m-1).
- [ ] Part E — `review_v1` by default (Task 19), only after M3 passed @owner:github:andrei-shtanakov @id:approval-act-default-m4 @epic:eco.dark-factory @blocked_by:todo://devtools/approval-act-acceptance-m3

## df installer (darkfactory command), spec B

> Spec `docs/superpowers/specs/2026-10-13-df-installer-design.md` (rev 8), four stages with
> their own plans. Stage 1 — plan `docs/superpowers/plans/2026-10-16-df-installer-stage1.md`
> (accepted by owner 21.10, without r19). Execution —
> subagent-driven; Task 1 (authority-root for `df/`, `tests/df/`) first and with human merge.

- [x] df installer (darkfactory command), stage 1 (configuration, installation, models): plan `docs/superpowers/plans/2026-10-16-df-installer-stage1.md` @owner:github:andrei-shtanakov @id:df-installer-stage1 @epic:eco.dark-factory
      Closed 26.10: acceptance §10 (§3.8, CI on both platforms) — evidence
      `docs/evidence/2026-10-26-df-stage1-acceptance.md`, PR #635 (merge 497ce3f); live
      `core` install — item `df-installer-stage1-live` below. Harness isolation and role-based
      checks — stage 2 gates (evidence, outcome and §6).
- [x] Live install of `core` profile on macOS arm64 and Ubuntu x86_64 per umbrella manifest (`080f15e`, ai-orchestrators-workspace#52) in CI `df-stage1`, in two forms — in `/` layout per README as a process and in root-world `<R>` in a process; in both `doctor --json` — level 1, all checks `ok`, `--help` for each declared entry point not as root; before it — repeat native artifact inventory of `core` by rule (c) on manifest pins; closes stage 1 acceptance per §10 @owner:github:andrei-shtanakov @id:df-installer-stage1-live @epic:eco.dark-factory — PR #635 (merge 497ce3f); both forms green on both OSes: `doctor` level 1, 11/11 `ok`, 8/8 entry points; rule (c) — 0 issues; evidence §9, §9.1, runs 40330172102 and 40336167843 (head 9267463); `/usr/local/bin/darkfactory` symlink not checked — noted in §9.1
      Manifest delivered: ai-orchestrators-workspace#52 merged (`080f15e`), #51 closed,
      impresario — separately (ai-orchestrators-workspace#53). Inventory no longer holds
      handwritten pins: `core_profile()` (`tests/df/root_world.py`) reads the profile from
      `CORE_MANIFEST` using its own `fetch_manifest`/`parse_profile`; network failure — test
      failure, not an empty measurement; verdict — `core_inventory` in `boundary/<platform>.json`.
      Form `/` (mandatory, decision 26.10) — `tests/df/live_install.py` after the root run
      and host `/opt` step (`chmod go-w`, `setfacl -b`, Linux only): preparation per README
      (uv 0.11.23 by published sha256; on macOS Python bootstrap per README recipe
      `sudo -H … uv --no-config python install 3.12.13 --no-bin`), `sudo …/bootstrap.py init`,
      `sudo darkfactory doctor --json`, smoke as the runner user; evidence
      `live/<platform>-production*.json`, `…-production-journal.jsonl`, `live/opt-host.txt`.
      Form `<R>` — `tests/df/test_acceptance_root_live.py`, smoke as `df-build`; evidence
      `live/<platform>.json`, `…-doctor.json`, `journals/live-core.jsonl`. Green run
      is necessary but not sufficient — the item is closed by the controller per evidence (§9, §9.1
      `docs/evidence/2026-10-26-df-stage1-acceptance.md`).
- [x] Spec B stage 2a — roles and isolation: `roles setup`, sudoers, `df-launch`, `df-run-start`, `df-publisher` without merge execution, perimeter log without binding; acceptance §4.5 without three merge lines (root CI + live stand) @owner:github:andrei-shtanakov @id:df-installer-stage2a @epic:eco.dark-factory
      Plan — `docs/superpowers/plans/2026-10-26-df-installer-stage2a.md` (15 tasks),
      spec B rev 9; owner decisions 26.10: 2a/2b split, stand, SQLite power-loss
      outside v1. Root acceptance §4.5 — job `stage2a` CI `df-stage1` (Task 14, #654). Live
      acceptance (Task 15, #656 `9da14cf`) passed 2026-10-30: run `df-stage2-live`
      41044119428 on `master`, both cells (macOS arm64, Ubuntu x86_64) green, stand
      lines 1–9 `pass`; stand `df-roles-probe-private` without ruleset (R15-1), PAT
      `betta-tester` (R15-2); after run stand is clean (0 open PRs, only `master`).
      Evidence — `docs/evidence/2026-10-30-df-stage2a-acceptance.md`. Three merge lines §4.5
      — item 2b below.
- [x] Revoke `betta-tester` machine-account PAT and delete environment secrets `df-stage2-live` (`DF_STAND_APP_KEY`, `DF_STAND_MACHINE_TOKEN`) after stage 2a closes — owner action; for live 2b lines the stand is set up fresh @owner:github:andrei-shtanakov @id:df-stage2a-stand-secrets-revoke @epic:eco.dark-factory
      Classic PAT, `repo`, 30-day expiry (R15-2); stand App key — also an
      environment secret. Run 41044119428 revoked its own install tokens (`tokens_revoked`).
      Closed 01.11: owner revoked PAT and deleted secrets; environment `df-stage2-live` — 0 secrets (verified by agent).
- [x] Spec B stage 2b — publisher merge: `act_premerge` as a pre-check for `merge`, candidate D16 surface and full PR composition, stop kind, three merge lines §4.5 live @owner:github:andrei-shtanakov @id:df-installer-stage2b @epic:eco.dark-factory @blocked_by:todo://devtools/approval-act-node @blocked_by:todo://devtools/df-installer-stage2a
      Closed 04.11. Plan — `docs/superpowers/plans/2026-11-03-df-installer-stage2b.md`
      (12 tasks), spec B rev 10; decision 2 (owner 03.11): in 2b only the stop kind is executed,
      candidate and finalize — stage 3 (item below), brief — refusal before part C. Live
      acceptance passed: run `df-stage2-live` 41784019134 on `master` `4ab390d`, both cells
      (macOS arm64, Ubuntu x86_64) green, stand lines 1–12 `pass`; line 11 — head changed while
      `PUT` held → `refused: head_changed`, line 12 — truncated `PUT` response →
      `done` by cross-check (`merged_by` — App bot), `PUT` above is one. Root lines `df-precheck` —
      Task 10 (#686, CI 41711022785); operator — `not_verified` on hosted runners. Run
      41773122578 failed on a stand defect (no `governance` group), fixed #689.
      Evidence — `docs/evidence/2026-11-04-df-stage2b-acceptance.md`.
      From the part B approval-act integration review (02.11, deferred, App mode): stop-lever
      and PR facts are read with the profile without login verification (item 9a; forge facts do not
      depend on the account, access failure — refusal); symlink inside `apps/` (item 9c); install
      token not revoked — 1-hour expiry, scoped to repo and `contents/pull_requests:write` (item 9d).
      Ruling 9a (Task 9 of 2b plan): stop-lever and PR facts read with profile without login
      verification — forge facts do not depend on the account, access failure — refusal; no code change.
      9c closed (Task 9, this PR): key path after `apps/` without symlinks — neither the file itself
      nor directories past `apps/`; checked by the wrapper (`-L`) and the key reader itself
      (`O_NOFOLLOW` via `dir_fd`), no substitution window. 9d closed (Task 9, this PR): install
      token revoked by EXIT-handler immediately after issuance (`act_app_token.py
      --revoke`, token from stdin) on any exit, revocation failure — a note, exit code
      unchanged.
- [ ] Spec B stage 3 — publisher candidate and finalize pre-check: binding, EpochSource, credentials context of the derived token, `bundle_dir`/DAG D16, merger identity, `review_id` from delivery decision @owner:github:andrei-shtanakov @id:df-installer-stage3-precheck @epic:eco.dark-factory
      Decision 2 of 2b plan (owner 03.11): until stage 3 the publisher responds `refused:
      kind_unavailable_until_stage3: <kind>`. Protocol — new schema versions
      `df/precheck-request/v2`, `df/precheck-verdict/v2` (root context, credentials and log
      adaptation, perimeter violations); also the shared D16 surface function over
      full PR composition. Transfer of r1 review findings of 2b plan
      (`_cowork_output/2026-10-13-df-installer/stage2b-r1-codex.md`): N3 — `creds=()`
      blocks candidate (`act_trust.load_trust` fails on empty self-report; a check
      mode is needed for a derived read-only token, without a fake credential); N4 —
      App merger identity (`merger_login`/`merger_type` set by publisher, included in
      digest); N5 — trusted source of `bundle_dir` and DAG variant for D16 (not from
      PR manifest); N7 — finalize `review_id` from the final delivery decision, like
      `act_node._merged`, not by searching the current approve; N13 — production `EpochSource`
      (currently only `NO_BINDING`) and `RequestJournal` `status`/`record`. Candidate and
      finalize acceptance — line 3 §10 of spec.
- [x] Revoke `betta-tester` PAT and App 5285716 stand key, delete environment secrets `df-stage2-live` (`DF_STAND_APP_KEY`, `DF_STAND_MACHINE_TOKEN`) after 2b live acceptance — H8, owner action @owner:github:andrei-shtanakov @id:df-stage2b-stand-secrets-revoke @epic:eco.dark-factory
      Run 41784019134 revoked its own install and read tokens (`tokens_revoked`). The
      revocation also covers the key that at H6 first landed as an environment variable (plain text),
      before being moved to Secrets 04.11 04:23Z (evidence 2b §11).
      Closed 04.11: owner revoked PAT and App keys (including the one that was in a variable)
      and deleted secrets; environment `df-stage2-live` — 0 secrets (verified via API).
- [ ] History token on the installer side (R8, C-1): `darkfactory setup-trust` writes `history_gh_config_dir` to `trust.toml`, `darkfactory doctor` checks the profile and self-report, human step — read-only PAT (R4) and `history` profile @owner:github:andrei-shtanakov @id:df-trust-history-token @epic:eco.dark-factory @blocked_by:todo://devtools/df-installer-stage3-precheck
      Key parsing (`df.stage2_config.parse_trust`, `act_trust.parse_binding`) — Task 11c
      of part B approval-act. Human step: `GH_CONFIG_DIR=<dir> gh auth login --hostname
      github.com --with-token`. Key must NOT be written on a host with `df` version before Task 11c:
      the old `parse_trust` rejects an unknown key (`darkfactory doctor`, publisher and `run_start`
      will crash on binding parse). Without the key the act works anonymously (R5).
- [ ] Network ban in tests wider than `act_anon`: real openers `df/publisher/github.py`, `df/launch_release.py`, `df/manifest.py` outside the autouse guard `tests/conftest.py`; profile history comparison — `os.path.samefile` on a case-insensitive FS @owner:github:andrei-shtanakov @id:act-test-network-guard-wider @epic:eco.dark-factory @trigger:"any df/ or act_ test without a network seam, or false profile match on macOS"
      Review of Task 11c (re-review, 01.11): guard only catches `act_anon._default_open`;
      `resolve()` does not normalise case on APFS.
- [ ] Act identity registry: twins for rejection checks without a row in `tests/test_act_identity_table.py` @owner:github:andrei-shtanakov @id:act-identity-registry-uncovered-checks @epic:eco.dark-factory @trigger:"editing any of the listed checks or the next mutation pass of part B"
      Review of Task 16 (M8): the registry has a slot for the judgment, but individual rejections
      inside it have no twin and no row — a mutation pass does not see them. List: `act_anon.contents_bytes`
      (slug/path/ref form before request); `act_status._request_event` (manifest in history not
      parsed — `except RequestError`); `act_node.stop_pr_defect` (compare file facts not read
      → `_unresolved`); `act_node._stop_pr` (stop-PR search and remote branch not read
      → `_unresolved`); other `_unresolved` paths for unreadable facts in `act_node` (`reopen`:
      stop-PR merge commit, history after stop-PR; `_unusable_stop_pr`: merge commit,
      reachability; `_merge_stop_pr`: head and base tip); `RealOps.find_pr` — "newest first"
      order without a twin (item 5 of the part B integration review table, 02.11: wrong selection
      gives refusal or "none", not approval). For each — a negative twin with a reason, a `JUDGMENT`
      row, then `tests/act_mutation.py --only <row>`. `LegacyProbe._merged_candidate`
      (candidate search failure → `unavailable:`) closed by row `ops_failure` (I-3, 02.11).
- [ ] Act status reads from local product base → fresh snapshot: provider S4/S8, `read_dag_state`, no-op `_propose` and `_require_upstream_ready` read `state.base_ref` from clone, not `fresh_base`; `_pr_head` fetches objects into product clone; `_binding_refusal` (`fetch_branch(op["branch"])`) without fallback to `refs/pull/{pr}/head` @owner:github:andrei-shtanakov @id:act-status-local-base-reads @epic:eco.dark-factory @trigger:"live case: a stop seen late, or `_unresolved` on a merged candidate whose branch was deleted"
      Integration review of part B (02.11; M-1, M-7, m-9; acceptable debt): every event
      is cross-checked with the forge (`pr_for_merge`, steward delivery, `merge_commit`), so
      the local base can only lag relative to a stop, not create an
      approval; S8 before the gate does `checkout_and_pull`, early exits are closed
      by `noop_refusal` on a fresh snapshot. Objects in the clone are addressed by content, head
      is verified against forge SHA. m-9: after auto-delete of the branch, if head only exists on remote
      (human pushed and merged directly), `direct_blobs`/`_head_hashes` give `_unresolved` on
      every call — the same fallback as `_pr_head` is needed.
- [ ] `MERGE_APP_*` only for candidate delivery: `RealOps.merge` strips App-mode variables if the caller did not explicitly enable it (only `act_node._open`) @owner:github:andrei-shtanakov @id:act-merge-app-env-scope @epic:eco.dark-factory @trigger:"before live acceptance M3 (approval-act-acceptance-m3) or the first App-mode run on the host"
      Integration review of part B (02.11; m-1, item 9b): variables set for
      candidate delivery are inherited by all other `ops.merge` calls in the same process (finalize,
      stop-PR, `accept-pr`, S7) — `merge-pr.sh` responds `die 2` "App mode only for
      candidate", `_try_agent_merge` retries the transient code three times. Fail-closed, exit —
      call without the variables.
- [ ] Finalize and stop-PR `review/v1` — prose for the review router: `workstreams/*/approvals/*` in `PROSE` (`contracts/review-scope/v1/prose-paths.env`, authority-root) or accept the cost and fix the `_missing_approving_review` text @owner:github:andrei-shtanakov @id:act-review-scope-approvals-prose @epic:eco.dark-factory @trigger:"owner decision; first finalize/stop-PR review/v1 under paid review"
      Integration review of part B (02.11, m-4): `workstreams/*/approvals/*.yaml` is not
      currently prose, `review-pr.sh` calls the model instead of a scope attestation, and the
      refusal text promises a prose-only attestation. Fixing `PROSE` — authority-root, human merge.
- [ ] Candidate-PR body mirror does not terminally kill the claim: divergence of `act:`/`policy-activation:` lines — `_unresolved` with body re-render, or describe explicitly in the runbook @owner:github:andrei-shtanakov @id:act-pr-body-mirror-terminal @epic:eco.dark-factory @trigger:"first human edit of the candidate review/v1 body (quote, copyedit) after approve"
      Integration review of part B (02.11, m-5): `act_node` (`mirror_mismatch` →
      `_invalidate`) invalidates the claim even after approve; spec requires refusal, but not
      necessarily a terminal one.
- [ ] History event `review/v1` is bound to the candidate branch form: the delivery PR must have `candidate_identity(head_ref) == (ws_id, request_id)` @owner:github:andrei-shtanakov @id:act-history-event-candidate-form @epic:eco.dark-factory @trigger:"editing `act_status._request_event` or a merged non-candidate PR with a manifest in the product history"
      Integration review of part B (02.11, m-6, defense-in-depth): any merged
      PR whose merge-commit added a manifest is credited; a human approve on a foreign PR
      with a manifest, hashes and pins would have approved nodes. The act exists (D1), but §9.1 p. 0a
      speaks of "candidate-commit".
- [ ] Multi-node successor in the failure window: `_continue_successor` refusal text names the exit — complete the successor, then `--approve-node <missed node>` will open a new claim @owner:github:andrei-shtanakov @id:act-repropose-multinode-gap @epic:eco.dark-factory @trigger:"editing `act_node._continue_successor` or a live successor deadlock"
      Integration review of part B (02.11; m-8, table item 6; acceptable debt): refusal
      named ("resolve manually"), a working exit exists, but is not named in the text.
- [ ] Changing pinned `uv`, Python profile, or a `core` member pin: re-measure what is pinned to the previous value @owner:github:andrei-shtanakov @id:df-installer-pin-drift @epic:eco.dark-factory @trigger:"changing UV_PINNED_VERSION, the Python profile, or a core member pin in the manifest"
      `uv`: measure `UV_PROJECT_KEYS_<version>` (supplement A1/A2 of preflight Task 7a)
      and the root-path write table in `tests/df/fixtures/locks/SOURCES.md`, rename
      constant for the new version, re-capture baselines. `uv` or Python profile — re-measure
      `TCLTK_REMOVED_<Python version>` (spec §3.4) on both keys. `core` member pin
      — new manifest commit: bump `CORE_MANIFEST` in `tests/df/root_world.py`
      (`core_profile()` will resolve new pins itself) and run `df-stage1` — native artifact
      inventory (Task 14-B) and live install before installing on hosts: rule (c) decision
      was made only for the measured inputs.
- [x] Fixture ordering defect in `tests/df`: `test_publisher_merge`, `test_harness_trust` and `test_publisher_main` in a single pytest invocation give `fixture 'world' not found` @owner:github:andrei-shtanakov @id:df-tests-world-fixture-order @epic:eco.dark-factory @trigger:"next edit of `tests/df` fixtures or a repeat of the error in CI"
      Existed before stage 2b (ledger 2b, lines 31 and 69); individually the modules are green.
      Final 2b review (04.11) with a combined run of `test_publisher_merge` and
      `test_publisher_main` did not reproduce the defect — a run of all three and investigation of which
      `world` fixture is lost is needed (name matches in several worlds of `tests/df`).
      Closed 04.11: the name `world` is irrelevant. In pytest 9 conftest fixtures are bound to the
      `Package` node that collected it first; arguments `tests/df/a.py tests/b.py tests/df/c.py`
      enter `tests/df` as a second, new node, and `c.py` loses all fixtures from
      `tests/df/conftest.py` (reproduced by any file in `tests/` between two files in
      `tests/df`). Fix — `pytest_sessionstart` in `tests/conftest.py` sorts
      arguments by path; regression — `tests/test_arg_order.py`.
- [x] Stop merge on a pinned release: unpin devtools `core` member in umbrella manifest from legacy `335188f` to the commit with `governance/act_precheck.py`, then bump `CORE_MANIFEST` in `tests/df/root_world.py` and run `df-stage1` @owner:github:andrei-shtanakov @id:df-core-repin-precheck @epic:eco.dark-factory — PR #691; umbrella pin: ai-orchestrators-workspace#54 merged merge-commit `fe80aa9` (parents `080f15e`, `be2c76f`; tree `fe80aa9` matches `be2c76f`), `CORE_MANIFEST` = `be2c76f` (on `main`), devtools `291cb30`; `df-stage1` 41807376276 green on both OSes (live install — level 1, 11/11 `ok`; rule (c) — 0 issues); stop merge on pinned release not proven live — into stage 3a acceptance
      Final 2b review (04.11, minor 6; ledger line 70): live `core` lines install
      devtools `335188f` — a release without the pre-check; publisher of that release does not
      execute stop merge (`precheck serve` fails by name, `doctor` — `publisher.precheck`
      "violated"). Manifest re-pin — PR to the umbrella repo (not this file); here — bump
      `CORE_MANIFEST` and run `df-stage1` per `df-installer-pin-drift` order.
- [ ] Publisher cross-checks `admin_digest` of the pre-check verdict against its own expected value (`snapshot.entry.admin_digest`): divergence — `precheck_failed: binding_mismatch` @owner:github:andrei-shtanakov @id:df-precheck-admin-digest-crosscheck @epic:eco.dark-factory @trigger:"stage 3 of spec B or pre-check protocol v2"
      Final 2b review (04.11, minor 4): `df/publisher/precheck.py` only validates
      the `admin_digest` of the verdict by form. If another release is activated between
      publisher startup and `df-precheck` launch, the verdict will return a different tree; currently
      this is only visible in evidence (`publisher_release.digest` vs `precheck.admin_digest`).
      Stage 2b requirement 3 does not require this; the check is cheap and fail-closed.
- [ ] Pre-check `git` — by approved absolute path, not from `PATH`: `governance/act_history_snapshot.py` runs `"git"` with `PATH=/usr/bin:/bin` @owner:github:andrei-shtanakov @id:df-precheck-git-approved-path @epic:eco.dark-factory @trigger:"extending the approved CLI policy beyond `/usr/bin/git` or editing `act_history_snapshot._git`"
      Final 2b review (04.11, minor 8): currently matches the approved `install.toml`
      (only `/usr/bin/git` supported, README "Approved CLIs"), but the connection is implicit and
      without a test. In `df/` there is no approved-path constant for `git` (`approved_cli["git"]` —
      `install.toml` value), so the path must be passed to the checker from configuration
      (request or environment of `precheck serve`) and locked down by a test.

## dfl — conversational interview (devtools#748)

- [x] `lite/interview_probe.py` → public session-view command for discovery instead of importing internal API (`effective_entries`, `entry_holders`, `readiness`, private `_answered_coverage_keys`, `FRAMES`) — done in #763 (`discovery show`, discovery PR #72; probe removed) @owner:github:andrei-shtanakov @epic:eco.dark-factory @id:dfl-interview-probe-public-api
- [ ] short customer-frame question set for a feature (devtools#816) @blocked_by:todo://discovery/customer-frame-short-set @owner:github:andrei-shtanakov @id:customer-frame-short-set-wait

## Re-vendor of discovery contract v1.3 (inbox devtools#773)

- [x] Re-vendor discovery-toolkit @ `c09b124` (brief contract v1.3, `gate_check.py` GC-18…GC-21) into `governance/discovery_contract/` + customer brief fixtures under v1.3 (Translation table, `**Category**` at NFR, `owns:`) @owner:github:andrei-shtanakov @id:revendor-discovery-contract-v1.3
  Unblocked by discovery#74 (discovery @ `d76c3b1`, 15.11). Signed fixtures
  `tests/fixtures/discovery_approval/` re-signed with the vendored `self_hash` (algorithm
  discovery @ `94c88cc` unchanged). Fix of GC-18…GC-21 in the dialogue is now present
  (`lite/gate_repair_v13.py`, terminal and non-terminal; devtools#813): the customer-frame v1.3
  interviewer collects the translation table, categories and owners, and what is missing
  is obtained via post-interview questions; unfixed findings are visible to the human in the stop reason
  (`stop_findings`).
- [x] Fix GC-18…GC-21 in the dialogue after the interview (`lite/gate_repair.py`), if a live enterprise run stops on them — done in #813 (`lite/gate_repair_v13.py`: terminal and non-terminal, `dfl reply`) @owner:github:andrei-shtanakov @id:gate-repair-customer-v1.3
- [x] Re-vendor `contracts/discovery-approval/v1/gate_check.py` to discovery @ `9b6d8f8` (was in plan `0b0108d`; bytes the same) (sha256 `6f0df20eb53b0b77…`, matches `governance/discovery_contract/gate_check.py`). Authority-root, human merge. Not urgent: only `split_frontmatter` is taken from the copy, it has not changed @owner:github:andrei-shtanakov @id:revendor-discovery-approval-gate-check

## dfl run: run resumption (devtools#767)

- [x] Repeat `dfl run` with an open partial integration-PR — a project banner ("done N of M tasks") and stop instead of a new run branch; closed PR = start over (both paths, `governance/run_resume.py`) @owner:github:andrei-shtanakov @id:dfl-run-resume-stop
- [ ] Pass the run branch to spec-runner (resume mode) when spec-runner#678 ships; until then dfl stops (design `docs/superpowers/specs/2026-11-16-dfl-run-resume-design.md` §3.4) @owner:github:andrei-shtanakov @id:dfl-run-resume-pass-branch @blocked_by:todo://spec-runner/integration-pr-resume-branch

## dfl run: manual checks at end of run (devtools#771)

- [x] Before "pipeline finished" ask about each `kind: manual` check (done / not done / with caveat), one comment in the PR with the code, an issue in the project repo for "not done", summary in the final line and `dfl status -v` (both paths, new runs only; `governance/manual_checks.py`, `lite/manual_ask.py`) @owner:github:andrei-shtanakov @id:dfl-manual-checks
- [ ] Project requirements log after a run: deferred, operational bugs, issues (devtools#792) @owner:github:andrei-shtanakov @id:dfl-requirements-ledger

## dfl run: visible implementation progress (devtools#765)

- [x] Task event lines (started / done / attempt N / failed) and live per-second countdown of the current task "N of M" in the `dfl` window; outcome "done N of M · time"; no cost (both paths; `governance/run_progress.py`) @owner:github:andrei-shtanakov @id:dfl-run-progress
