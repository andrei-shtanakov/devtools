# Design: behaviour-spec pipeline with mode-agnostic merge

> Date: 2026-08-30 · Revision: **v4** (reconciliation with ADR-ECO-011 + four rounds
> of external review, changes applied by the devtools fleet agent on behalf of the owner)
> Status: **Draft, under owner review** · Decision owner: Andrei
> Scope: `devtools` (runner + TUI) → `steward` (safety gate and gates) → `disputatio` (authoring)
> Extends: `_cowork_output/decisions/2026-08-02-adr-behaviour-architecture-lifecycle.md`,
> **ADR-ECO-011 "DarkFactory"** (prograph-vault, merged 2026-08-30), ADR-ECO-008/008a,
> `prograph-vault/authored/rules/tui.md`

## v2 changes (what and why was corrected)

1. **Reconciliation with ADR-ECO-011**: design v1 was written in parallel with the amendment and lived in
   the world where "D1 not introduced, I4 open". Now: agent merge is the active default, merge
   actor is `ai-prosto` (D3), `merged_by` is the discriminator. The second `merge_policy`
   in steward was removed — axes are separated (§6).
2. **`--no-fs` and `--emit-verdicts` are incompatible** (steward contract): S4 is split into
   prospective verification and authoritative fixation (§5, §3).
3. **candidate/authoritative states separated** — eliminated the cycle "merge requires a verdict on the
   default branch, where the file will only appear after the merge" (§3).
4. **Idempotency of resume** for steps with external effects (§4 runner).
5. Factual corrections: `issue_console.py` — curses, not textual; four modules;
   `run.json` — outside the target worktree; S2 covers `charter` too; canonical repo
   names; loosened precondition `threshold-exit-provenance` (§7).

## v3 changes

6. **Prospective facts are not faked under the steward contract**: `InjectedGitFacts`
   knows only `default_branch_files`, and feeding branch head files there is a lie about
   facts regardless of the state name. S4 is reduced to **content gates without injected
   git-facts**; the candidate contract (`ref_kind: candidate`) is the target form,
   requested from steward via inbox-issue (§3, §5, §10). Terminology corrected:
   at S4 there is only a **branch head** (the PR appears at S5).
7. **Defined S8 failure after an irreversible merge**: terminal state
   `merged_unverified` + remediation policy (§5, §8, §9).
8. Minor: loosened wording about the "observation loop"; `.steward/` in the target
   checkout is explicitly allowed as ignored operational state; auto-recognition of "file missing"
   — only by structured finding type; both vendored copies are shown in the architecture tree.

## v4 changes

9. **S4 got a workable mechanism**: the current `gate-check` has no content-only
   mode — CLI always builds GitFacts and unconditionally calls the common `run_checks()`
   (including `check_status_git` and stale cascade), and filtering findings after the fact —
   is not fail-closed. In PR-1 S4 calls the **explicitly listed public content-check
   API of the pinned steward package** (same pattern as pin plan-fields from
   dispatcher) and is not called gate-check; the steward candidate contract is a subsequent
   replacement (§3, §5, §7).
10. **`merged_unverified` is permanently terminal**: remediation creates a child
    verification-run with `remediated_by`, `approved` is achievable only by the descendant (§5).
11. The remediation-issue follows the ADR-ECO-006 inbox contract (`slug:` + `from:`);
    vendored copies are two (text agreed with the tree); enabling the autonomous branch
    requires a pin-bump of the vendored copy in devtools (not "automatically"); after a human merge S8
    resumes explicitly: state `waiting_human_merge` + manual `resume`
    (poll — a possible option later) (§5, §6, §12).

## TL;DR

1. The pipeline "idea for internal functionality → approved `behaviour-spec`" does not create
   a new orchestrator and does not touch the `decomposition → maestro/spec-runner` segment.
   It automates the **upper segment** of the governance-DAG, which today is done by hand.
2. The entry point is a new module in `devtools`: runner (step engine) + TUI on top of
   the read-model. `devtools/issue_console.py` **is not modified**; it serves as a pattern
   example (TUI + tmux + reading state from disk; its stack is curses — see §4 on the
   stack choice for the new console).
3. Merge rights are computed as the **conjunction of already established sources**
   (ADR-ECO-011: requested authority `ecosystem → repo → run`; steward:
   independent safety gate `agent_merge_allowed` + actor classification; review verdict).
   The runner has no own rights config — a second same-named `merge_policy` would create
   a second authority-root.
4. The runner is **mode-agnostic**: it declares `merge_authority` before start (can only
   **restrict** to `human`, not loosen) and at the final either merges from `ai-prosto`
   (ADR-ECO-011 D3), or leaves the PR with a comment "ready to merge, waiting for human".
   Today the actual branch is the second, because the steward safety gate
   (`agent_merge_allowed: false`) has not been raised yet; on the day it is raised the first branch
   starts working **without changes to the runner**.
5. Acceptance is two-circuit: machine prospective gate (explicitly listed content
   checks of the pinned steward package, §3) and substantive `review-pr.sh` under
   the `ai-prosto` identity; merge — only on explicit exit 0 from the reviewer.
   Authoritative fact fixation — after merge (§3, §5 S8).

---

## 1. Task and boundaries

### What we are doing

One pipeline run takes the subject from "this functionality is needed" to
`behaviour-spec` in the target repository, located on the default branch with green
`GC-BEH-*`. Downstream begins the existing link `steward → decomposition →
maestro/spec-runner`, which this design does not touch.

The internal variant (ecosystem development) is done first. The external product reuses
the same pipeline as a segment, adding impresario on top (`Idea → RankedBacklog → QG-4 →
ProductProposal → approved`) and a discovery interview in the customer frame. No forks for
the external variant are built into this design — YAGNI.

### What we are NOT doing

- **Not creating a second launch console.** Launchpad dispatcher and `maestro orchestrate`
  remain the only work executors; our runner brings the document to merge and
  stops.
- **Not raising the steward safety gate.** `agent_merge_allowed` is switched by a separate
  steward decision (its tails — observer at dispatcher, broker key exposure —
  are not in scope). `merged_by == ai-prosto` gives **discriminability** of agent
  merges without a new runtime (this is how ECO-011 closed measurement I4), but discriminability is not a
  detection loop: a full observation circuit remains a steward-gate tail
  (`agent-merge-observability` at dispatcher).
- **Not renaming `design` to `architecture`** — open ADR question, awaiting a second signal.
- **Not modifying `devtools/issue_console.py`.**

### Why the upper segment, not the whole path

The `decomposition → maestro → spec-runner` segment has been live-tested (WS-005, the transitive
stale cascade fired twice in one PR). The untested segment is exactly the upper one:
conversion of a discovery-brief to `charter`/`requirements` has never been verified; the acceptance
golden-run explicitly notes ("U1 went brief→BEH bypassing requirements, brief→governance-artifact
conversion NOT verified"). What needs automation is the untested part —
therefore S2 covers **both** missing nodes, `charter` and `requirements` (§5).

---

## 2. What is reused

| Component | What it provides | Source |
|---|---|---|
| profile `team-exp` | node `behaviour-spec` between `requirements` and `{design, acceptance}` | `steward/profiles/team-exp.yaml` |
| `gate-check` | `GC-BEH-TRACE`, `GC-BEH-COVERAGE`, `GC-CHECK-PLANNED`, `GC-STALE`, `GC-META`, `gate_id` catalog | `steward/src/steward/gatecheck/` |
| `--trace-matrix` | derived, byte-stable `FR → BEH → CHECK` matrix — acceptance artifact | `steward` |
| `--emit-verdicts` | run facts in `.steward/gate_verdicts.jsonl` — **only in live git context, incompatible with `--no-fs`** | `steward` |
| ADR-ECO-011 | requested authority (eco → repo → run), merge actor `ai-prosto`, `merged_by` audit | `prograph-vault/authored/decisions/…-adr-eco-011-…` |
| `approval-policy.yaml` | safety gate `agent_merge_allowed`, actor classification | `steward/profiles/` (authority-root, not extended by this design) |
| `disp` | author↔reviewer document polishing cycle | `disputatio` (SPEC-001 `--mode document`) |
| `review-pr.sh` | terminal codex review with publication from `ai-prosto`; fp-dedup and verdict-handoff | `devtools/review-pr.sh` |
| broker + update-branch discipline | seven positively-provable merge preconditions | umbrella `ci/governance/vendor/merge-broker.yml`, callers |
| `issue_console.py` | **pattern example**: TUI + tmux + reading state from disk (stack — curses) | `devtools` (do not modify) |
| TUI rule | textual for interactive, rich for printing, TUI — thin layer | `prograph-vault/authored/rules/tui.md` |

New code in this design — four modules, two vendored pinned copies
(ecosystem config and a slice of steward actor policy) and one uv git-pin
(steward package for content-check API, §3). Everything else is called.

---

## 3. Where the bundle lives, on which branch, and two kinds of verdict

**Location.** The gate engine is softer than it seems: `gate-check` accepts a directory-bundle,
recursively scans `*.md` and determines the profile node by the `spec_stage:` field in
frontmatter, **not by filename**; files without frontmatter pass through. Names like
`00-charter.md` / `15-behaviour-spec.md` are a readable convention of WS-005. Two hard ones:

1. the bundle must reside **inside a git repo with `origin`** — provenance and facts are written to
   repo-root (`<repo-root>/.steward/`), a bundle outside a repo is a config error;
2. `compile` of the profile sends `decomposition → maestro/project.yaml` and
   `tasks → spec-runner/tasks.md` **per workstream**, i.e. to the repository where
   the work will be executed.

Hence: the bundle lives in the target repo, by default `workstreams/<WS-id>/spec/`. For
cross-repo functionality — **in the initiator repo**, with inbox-issues going to neighbors; exactly
how WS-005 proceeded (bundle in `steward`, work at `dispatcher` via `ws005-governance-collector`).

**Branch and two kinds of verdict.** `GitFacts.default_branch_files` means: an artifact
exists only when the file is present **on the default branch**. The naive reading
creates a cycle: "merge requires an authoritative verdict → authoritative requires a file on the
default branch → it only gets there after the merge". Resolved by separating states:

- **`candidate_valid`** — prospective check of **branch head** (the PR appears only
  at S5). Steward contract limitation: `InjectedGitFacts` knows only
  `default_branch_files`, and all checks read this field exactly as the default branch
  content — feeding branch head files there would be lying about facts, regardless of what
  you name the state externally. Worse, there's no content-only mode in the CLI now: it
  always builds GitFacts and unconditionally calls the common `run_checks()` (including
  `check_status_git` and the stale cascade), and filtering git-related findings after the fact —
  is not fail-closed. Therefore in PR-1 S4 **does not call gate-check at all**: the runner
  imports the **pinned steward package** (uv git-pin to an immutable commit — the same
  pattern as the `plan-fields` pin from dispatcher; the dependency lives in the same uv group
  `governance` as textual — ordinary devtools commands don't get
  typer/pyyaml/jsonschema) and calls **exactly three public symbols**:
  `steward.gatecheck.collect_bundle` (meta/schema findings),
  `steward.gatecheck.behaviour.check_behaviour_spec` (`GC-BEH-TRACE`,
  `GC-BEH-COVERAGE`, `GC-CHECK-PLANNED`),
  `steward.gatecheck.trace_matrix.build_trace_matrix` (the matrix).
  Prospective stale check (`upstream_hashes` against local worktree blob hashes)
  is not a public steward API — it is a **small devtools adapter** with
  test-fixed semantics, removable when transitioning to the candidate contract;
  the internal `check_stale_cascade` is not imported. The list is closed and visible in the
  runner code; nothing git-dependent is in it.
  The target replacement — extending the steward contract with the concept of `ref_kind: candidate` /
  `candidate_files` (or a separate prospective-mode gate-check); requested via
  inbox-issue (§10), S4 transitions to it on the day it closes without other changes.
- **`approved / on_default`** — authoritative state **after merge**: the file is on the
  default branch, facts collected in live git context (CI or post-merge step S8),
  and only here is the verdict-ledger written (`--emit-verdicts` incompatible with `--no-fs`
  per the steward contract — it requires live context).
- **`merged_unverified`** — terminally-failed: merge happened but S8 did not confirm
  green state (§5). Prospective facts are never presented as default branch facts.

Consequences remain: node approval = PR merge; pins are set **in the same PR**
(`upstream_hashes` carry the blob hash from `git hash-object`, content addressing does not depend on
the commit); `LiveGitFacts` does not know PR approvals and returns `None` — "facts unavailable",
not "empty"; a local run is marked preliminary.

---

## 4. Architecture

Four modules in `devtools`, each with a single responsibility, plus a vendored copy.

```
devtools/
  governance/
    bundle_state.py    # read-model: (repo, bundle_dir, ref) -> BundleState. Pure read.
    merge_gate.py      # (authority, safety, review, facts) -> MergeVerdict. Pure function.
    runner.py          # step engine: S0..S8, state on disk, idempotent resume.
    console.py         # TUI on top of bundle_state. Contains no logic.
  contracts/
    fleet-merge-authority/v1/     # vendored pinned copy of ecosystem config
                                  # (schema + PIN; see §6 — appears together with the config)
    steward-actor-policy/v1/      # vendored pinned copy of approval-policy slice
                                  # (identities + agent_merge_allowed) — second copy,
                                  # consumed by merge_gate (§6, axis 2)
```

**`bundle_state.py`** — the single place knowing the bundle layout. Assembles state
from three sources: `gate-check --format json` output, `--trace-matrix` output, and git.
The `ref` parameter distinguishes verdict types (§3): `candidate` slice is built from the PR head, authoritative from
the default branch. Returns per profile node:
`absent | draft | candidate_valid | on_default | approved | stale`, plus findings with their
`gate_id`; the terminally-failed `merged_unverified` — from the runner (§5).
No knowledge of who and how fixes this.

**`merge_gate.py`** — a pure function of four inputs to a verdict `agent | human |
refuse` with a mandatory reason: requested authority (ECO-011: eco-default → repo override → run declaration,
each level only restricts), steward safety gate
(`agent_merge_allowed` + actor class from the vendored actor policy copy), review
verdict, PR facts (§8). Does not go to the network, does not read disk: everything is passed as arguments.
This makes it a table test (§9).

**`runner.py`** — steps S0…S8 (§5). State — in `devtools/out/governance-runs/
<run-id>/run.json`, **outside the target repo worktree** (same principle as `--output-root`
in issue_worker: the target work tree is not polluted). Each step with an external effect
(branch, PR, review, comment, merge API) is tracked as `pending → started → completed`
with a **stable operation key**, and resume starts with **reconciliation against actual**
git/GitHub state: branch already exists → step completed; PR on this head already
open → take its number, don't open a second; review with fp-marker on this head already
published → S6 completed (provided by `review-pr.sh` itself through its dedup); merge API —
only with `sha` (match-head), so a retry after partial failure is safe.
"Record transition before the step" is necessary but not sufficient: without reconciliation resume
creates duplicates of external objects.

**`console.py`** — TUI per `tui.md` rule: **textual** (interactive), rich — printing.
This is a **new third-party dependency** in devtools, where pyproject so far existed
only for the plan-fields pin — added as a separate uv group (`[dependency-groups]
governance = ["textual>=…"]`), console runs via `uv run --frozen`. (The
`issue_console.py` itself is written on curses and stays as-is; the divergence of its stack from
`tui.md` is a separate question for the owner, not the subject of this design.) Shows the bundle DAG,
findings per nodes, run state and merge verdict with reason. Launches a step — but
**does not execute it in its own process**: raises a session in a separate tmux, as
`issue_console.py` does. Degrades to plain-output on non-TTY, respects `NO_COLOR`,
machine output — `--format json`, not ANSI parsing.

**Write boundaries.** `devtools` is read-only toward other repos: "any changes go to them
only through PRs". The runner doesn't break this — it doesn't write to someone else's tree directly, but
launches an agent in the target repo worktree and opens a PR. The runner writes
`run.json` and logs under `devtools/out/governance-runs/` with its own hands; the only allowed
exception — `.steward/` in the target repo checkout (verdict-ledger S8): this is ignored
operational state per the steward contract itself, it doesn't go into a PR and is not
a modification of someone else's tree in the polyrepo boundary sense.

---

## 5. Single run flow

| Step | What happens | Output artifact |
|---|---|---|
| **S0** | subject and target repo selection; `WS-id` determination | `run.json` with `subject`, `repo`, `ws_id`, declared `merge_authority` (restriction only) |
| **S1** | target repo worktree, branch `spec/<WS-id>-behaviour` | branch |
| **S2** | authoring of missing upper nodes: `charter`, then `requirements` (input: discovery-brief or owner text) | `00-charter.md`, `10-requirements.md` |
| **S3** | authoring `behaviour-spec` in a `disp --mode document` cycle to convergence | `15-behaviour-spec.md` |
| **S4** | **prospective** gate on branch head: explicitly listed content-check API of the pinned steward package (§3) + trace matrix | findings, matrix; state `candidate_valid` |
| **S5** | PR as draft under the main identity, label `codex-review` | PR |
| **S6** | draft removal → review `review-pr.sh <repo> <pr>` under `ai-prosto` | PR review from `ai-prosto` |
| **S7** | merge gate: `merge_gate(authority, safety, review, facts)` → merge from `ai-prosto` (`PUT /pulls/{n}/merge` with `sha`) or comment "ready to merge, waiting for human" + state `waiting_human_merge` | merge or open PR |
| **S8** | **authoritative** fixation after merge: `gate-check` in live git context on default branch + `--emit-verdicts` | `.steward/gate_verdicts.jsonl`, state `approved/on_default`; on failure — `merged_unverified` (see below) |

**S2, why charter.** The untested segment is "brief → charter/requirements" (§1);
a pipeline starting with a ready charter would leave untested exactly what it was built for.
Both nodes are authored if absent; present ones are not regenerated.

**S3, authoring.** The subject is a single document, so a
`disp --mode document` session (SPEC-001 spec circuit) is used, not the full `disp pipeline`. The full
pair pipeline becomes meaningful when `acceptance` also enters the subject (OQ-1, §11).

**S4/S8, why two runs.** `--emit-verdicts` requires live git context and is incompatible
with `--no-fs`; prospective merge gate and authoritative ledger are different events
with different facts (§3). S8 is launched by the runner after merge (or by CI of the target repo,
if it has a corresponding workflow — then the runner only waits for the artifact).

**S8 after human merge.** When S7 left the PR to a human, the run ends in
`waiting_human_merge`; S8 does not start by itself. Resume is explicit:
`runner resume <run-id>` after merge (reconciliation in §4 sees the merged-state PR and
goes to S8). A limited watcher/poll — a possible option later, not in PR-1.

**S8, failure after irreversible merge.** Merge cannot be rolled back, so an S8 failure —
is not "retry the run", but a separate policy (the "child run" model — for audit):

- the original run transitions to **`merged_unverified`** and stays there **forever**
  (terminal in the strict sense); it is never marked `completed/approved`;
  S8 findings are saved in its ledger (`devtools/out/governance-runs/<run-id>/`);
- the runner opens a **remediation-issue in the target repo** per ADR-ECO-006 inbox contract:
  label `inbox`, body starts with `slug:` (suggested slug like
  `beh-remediation-<ws-id>`) and `from: devtools#<run-id>`, then findings and a link to
  the run — otherwise `inbox.py` shows the request as malformed; content defects are fixed
  by a normal PR cycle;
- after the fix is merged (or confirmed infrastructure cause: gate didn't start,
  network) a **child verification-run** is created with the field `remediated_by: <run-id>`;
  `approved/on_default` is achievable only by the descendant — "retry until green" on the same
  run is impossible by construction;
- while a `merged_unverified` without a green descendant hangs by the WS-id, a new authoring run
  for this WS-id doesn't start (fail-closed: unverified is not read as verified).

**S5, label is required.** The CI gate `codex-review` is opt-in by label (steward#137);
the agent-path PR carries the label by construction, an autonomous merge needs CI verdict as evidence.
The runner always sets the label.

**S5→S6, economical cycle.** Push as draft: CI iterations on a draft are free, removing
draft — one paid run for acceptance. This is the owner's current default
(git-workflow step 3), the runner follows it.

---

## 6. Merge rights: two axes, zero new configs

Design v1 proposed a new `merge_policy` block in `steward/profiles/approval-policy.yaml`.
This is cancelled: **ADR-ECO-011 already established the SSOT of requested authority**, and a second
same-named config in steward would mix two different axes and create a second authority-root.
The axes are:

**Axis 1 — requested authority (ADR-ECO-011):** "does the owner want autonomous merge here?"

| Level | Carrier | Semantics |
|---|---|---|
| ecosystem | fleet config in `ai-orchestrators-workspace` (`merge_policy`, default `agent`; schema fixed by issue-runner architecture) | default for all |
| repo | line `Merge: human` in the "Git workflow" section of CLAUDE.md | restriction to human |
| run | `merge_authority` in `run.json`, declared at S0 | restriction to human; cannot loosen levels above |

Transitionally (ecosystem config does not yet exist): absence of a declaration = default
`agent` — this is the rule of ECO-011 itself.

**Axis 2 — safety permission (steward):** "does the circuit work where autonomy is
safe?" This is `agent_merge_allowed` in `approval-policy.yaml` (currently `false`) plus
actor classification: merge under an identity not in the policy lists = `unknown` =
fail-closed. The runner **consumes** these sources (via a vendored pinned copy with
copy-integrity and drift watch; unavailable upstream = `unknown`, not `pass`), but doesn't extend them.

**Final verdict** = conjunction: `authority == agent` ∧ `safety == allowed` ∧
`review == approve (exit 0)` ∧ preconditions §8. Any other outcome → `human` with reason
(or `refuse`, when no one can merge — e.g., a red gate).

While `agent_merge_allowed: false`, the autonomous branch of S7 is unreachable **by data**, not
by agreement — and this is verified by a test. Raising the flag is a separate steward decision
with its own git trail; picking it up — **pin-bump of the vendored steward copy in a separate PR in devtools**
(the runner reads the pin, not upstream, so nothing "automatically" enables — the runner code doesn't change,
but the trace of enabling in devtools git is mandatory, and this is an audit feature, not a shortcoming).

**Change classes** (`document | code | research`) in v1 were part of the grants rules.
Now they are a **runner safeguard**, not policy: the runner merges automatically only PRs
of class `document` (all diff paths under `<bundle_dir>/` or `docs/`); any other diff
composition — forced `human`, regardless of axes above. A diff touching authority-root
paths is always `human` (ADR-ECO-004 I2, duplicated in ECO-011). This is a runner
self-restriction rule, it needs no config; if classes ever become needed in policy —
their place is in the ecosystem config schema (issue-runner), with the repo class derived from
workspace-manifest, not a named list (see OQ-3: `libretto` is canonical, `prose` is
an outdated name; named lists have already blinded Robin).

**Identities — three roles (ADR-ECO-011 D3):**

| role | identity | mechanism |
|---|---|---|
| push author | `andrei-shtanakov` (or run identity) | push to branch |
| reviewer | `ai-prosto` | `review-pr.sh`, `GH_CONFIG_DIR=~/.config/review` |
| merge (agent path) | **`ai-prosto`** — decided by ECO-011 D3 | terminal `PUT /pulls/{n}/merge` with `sha` |

The author/reviewer separation is maintained by the platform (GitHub does not allow approving your own PR);
`merged_by == ai-prosto` is the observable discriminator of an agent merge (this is how ECO-011
closed measurement I4). For steward classification a line `github:ai-prosto` is needed in
`agent_identities` — otherwise such a merge is classified as `unknown` (fail-closed; before
the line is added the autonomous path is additionally unreachable for this reason too). The question
"broker vs terminal" remains open **only for broker-driven 008a runs**
(OQ-2 ECO-011), not for this runner. The argument for the terminal path there is also strong —
it removes `@id:broker-key-exposure-per-repo` — but that is someone else's decision.

---

## 7. Acceptance criteria

### Circuit 1 — machine, fail-closed. This is the gate (prospective, S4).

- Explicitly listed content-check API of the pinned steward package on branch head,
  **without git-facts at all** (§3): **zero findings at `error` level**.
- `GC-BEH-TRACE` — each `BEH-NN` traces to **definition-headers** of `FR/NFR`, not mentions.
- `GC-BEH-COVERAGE` — each Must-FR is covered by a scenario **or** a structural chain
  `FR → ARCH-constraint → verification obligation`, where the obligation must carry `detector`
  and `expected_verdict` (or `evidence_target` for the forever-`unknown` detector
  `manual-evidence`), plus `owner_role` and `release_gate`. **A constraint without an obligation
  is not counted as coverage.** Otherwise — explicit `coverage_waivers` with a reason.
- `GC-CHECK-PLANNED` — each blocking scenario has a valid `checked_by`:
  `status: planned` + `kind` + `owner` + `target`. Blocking = Must FR **or** Must NFR.
- `GC-STALE` — zero stale edges: `upstream_hashes` match head blob hashes.
- `--trace-matrix` is placed in the run ledger as an acceptance artifact.
- Verdict-ledger is **not** written here — that is S8 (authoritative, live context).

### Circuit 2 — substantive, codex

`review-pr.sh <repo> <pr>`: `0` approve · `1` request-changes · `2` configuration ·
`3` reviewer didn't work · `4` PR head moved · `6` barrier (paid run budget exhausted
or stop rule — last review was approve). On `2`/`3`/`6` nothing is published. Code 5 is
intentionally skipped: it is the KIT's code for "everything filtered as prose", and a second
meaning for it at an adjacent layer would be read as someone else's (devtools#258).

**Runner rule: merge only on explicit `0`; everything else — stop with different
comments.** `1` — there are findings; `2`/`3` — the tool didn't work, PR looks
unreviewed; `4` — head moved, retry the run; `6` — the run IS POSSIBLE,
but requires an owner decision: the stop is addressed to a human, stage ops are not
reset (the barrier has nothing to do with the branch content), and the circuit
doesn't pass override — `Ops.review`/`review_fresh` don't accept flags.

**On `todo://steward/review-kit-threshold-exit-provenance`** (in v1 — a hard
autonomy precondition): code `1`, reachable from inside `apply-threshold.sh` on tool failure, is a **false refusal**, the safe side: merge doesn't happen, at most — noise
and an extra human stop. The class of bug for which the kit was built was the opposite
("unavailability was read as passed"), and it is protected against by the rule "only explicit 0"
plus "on 2/3 nothing is published". The item remains a desired steward hygiene
(fewer false stops), but **autonomy no longer gates on it**.

**A known reviewer limitation — this is the main scenario here.** The reviewer reads
the checkout working tree and on a PR with new files may flip a false "file not found";
the behaviour-spec bundle is almost always new files, meaning without handling a live smoke
will systematically hit S6. The runner handles the class explicitly, but **only by
a structured indicator**: auto-rebuttal (evidence-comment
`git cat-file -e <head>:<path>` + one re-run `--fresh`) is activated when a finding
carries the machine type/code "file-missing" in the kit verdict. Matching by natural text
of a finding is forbidden — a wording change by the reviewer must not trigger the
recovery branch. While the kit doesn't carry such a type — the auto-branch is off, the class goes to
a human stop with attached evidence; creating the finding type is a request to steward
(§10). This class does not give false **approves**, so autonomy is not compromised.

### Argument for sufficiency requires a re-measurement

The ADR-ECO-008 justification was based on a measurement where the load-bearing element of review was Copilot;
since 2026-08-28 the load-bearing element is the terminal `ai-prosto` circuit, and ECO-011 formalized the change
constitutionally, but **no new measurement was performed**. The task is recorded separately:
`@id:agent-merge-policy-rationale-refresh`. Our pipeline provides a cheap stand for it —
each run is a pair "machine verdict + reviewer verdict" on a document with
deterministic verification.

---

## 8. Degradation: what is read as a failure

Each point — from already-paid experience, not from caution.

| Condition | Behavior |
|---|---|
| rollup of checks is empty | "no checks", **not** "passed" → failure |
| `mergeable == UNKNOWN` | unknown → failure; poll with pause, because a neighbor PR merge resets the computed mergeability |
| PR is behind base | `update-branch` → wait for green rollup on updated SHA → only then merge |
| `review-pr.sh` returned 2/3 | tool didn't work → failure, PR stays open with explicit reason |
| `review-pr.sh` returned 6 | barrier (budget or stop rule) → failure addressed to human; ops not reset, no automatic bypass |
| actor not in policy lists | `unknown` → fail-closed regardless of `agent_merge_allowed` |
| `LiveGitFacts.approvals == None` | "facts unavailable", not "no approvals" → local verdict marked preliminary |
| unresolved review threads exist | failure — independent, seventh precondition, approve doesn't replace it |
| `gate-check` didn't start | failure; **do not** treat absence of findings as their absence |
| resume without reconciliation | forbidden: first verify branch/PR/review/merge state against actual GitHub state, then continue (§4) |
| diff composition is not only `document` | forced `human` (runner safeguard, §6) |
| S8 failed after merge | original run — forever `merged_unverified` (findings to ledger, remediation-issue to target repo); after fix or confirmed infra cause a child verification-run is created with `remediated_by` (§5) |

`gh pr merge` is not used: it fails **itself**, reading `mergeStateStatus`, and on
`BLOCKED` throws "the base branch policy prohibits the merge" — gh text, not GitHub —
and the App bypass is never checked. Merge is done by direct `PUT /pulls/{n}/merge`
with `sha` (analog of `--match-head-commit`); `--admin` is not suitable, that's a different basis.

---

## 9. Testing

- **`merge_gate.py` — table tests.** Input: requested authority (three levels, restriction only)
  × safety (`agent_merge_allowed` × actor class) × review code × diff class × PR facts.
  Output: verdict and reason. Each row of §8 — a separate case, plus
  the case "today's state" (`agent_merge_allowed: false` ⇒ autonomous branch
  unreachable) — which is also a regression for §6. This is the main design test.
- **`bundle_state.py`** — on fixtures of `gate-check --format json` output and
  `--trace-matrix`, without running real gate-check; separately — distinguishing
  `candidate_valid` (by branch head) from `on_default/approved` (by default branch);
  regression "S4 provides no injected git-facts at all" (no
  `default_branch_files` with head content — this substitutes the meaning of facts).
- **`runner.py` — S8 failure**: an authoritative gate failure after merge gives
  `merged_unverified` forever (the original run's `approved` is unreachable);
  remediation-issue was created and matches the inbox contract (`slug:`/`from:`);
  the child verification-run carries `remediated_by` and only it can reach
  `approved`; a new authoring run for a WS-id with a hanging `merged_unverified`
  is rejected.
- **`runner.py` — human merge**: the S7 "wait for human" branch ends the run in
  `waiting_human_merge`; `resume` after merge recognizes merged-PR and executes S8.
- **`runner.py` — idempotency of resume**: for each step with an external effect — test
  "killed after effect, before fixation" → resume does NOT create a duplicate (branch/PR/review/merge
  are recognized by reconciliation via stable key).
- **TUI** — model is tested, not pixels: `read-model → view-state`, without terminal;
  separate test — non-TTY path (per `tui.md` this is a frequent regression).
- **Vendored copies** (steward actor policy; later — ecosystem config) — both
  guarantees: copy-integrity against upstream at pin and drift watch. Unavailable upstream
  gives `unknown`, never `pass`.
- **Live smoke** — one real run on an internal subject, up to and including PR;
  S7 branch today is "wait for human" (safety gate), and the smoke confirms this, including
  handling of the reviewer's false "file not found" (§7).

---

## 10. What goes to neighbors

Per polyrepo boundary rules each change at a neighbor is an inbox-issue in its repository, not
our change.

1. **`steward`** — one line: `github:ai-prosto` in `agent_identities`
   (`approval-policy.yaml`, authority-root: human merges). The `merge_policy` block is
   NO LONGER requested (v2, §6).
2. **`steward`** — candidate contract for the prospective gate: `ref_kind: candidate` /
   `candidate_files` in `InjectedGitFacts` (or a separate prospective-mode gate-check).
   Until closure S4 lives on content gates (§3) — works, but without
   default-branch-dependent checks on branch heads.
3. **`steward`** — `@id:review-kit-threshold-exit-provenance`: downgraded from precondition
   to hygiene (fewer false stops on autonomous path); timeline — at owner's discretion.
   Also — the machine finding type "file-missing" in the kit verdict (needed for
   auto-rebuttal §7; until it appears, the auto-branch is off).
4. **`ai-orchestrators-workspace`** — ecosystem config `merge_policy` (ECO-011 D2):
   our runner is the first consumer after issue-runner; schema is fixed by the issue-runner architecture,
   we vendor a copy.
5. **`disputatio`** — clarification: is `--mode document` suitable for a single document
   or is a pair circuit needed (OQ-1)?
6. **`dispatcher`** — `agent-merge-observability` is open; for our path `merged_by` audit
   is sufficient (ECO-011 OQ-1), but the pipeline should be named in the item as a consumer.

---

## 11. Open questions

- **OQ-1.** Pair for `disp pipeline`: is the subject still a single `behaviour-spec`
  (spec circuit) or does `acceptance` enter it, activating the pair circuit with defect classes
  `architectural`/`execution`? Resolved by the first live run, not by discussion.
- **OQ-2 (narrowed).** For broker-driven 008a runs: reproduce the seven broker preconditions
  in the terminal path from `ai-prosto` (which would remove
  `@id:broker-key-exposure-per-repo`) — an issue-runner / ECO-011 OQ-2 architecture question.
  For our runner the actor is decided: `ai-prosto` (D3).
- **OQ-3.** If repo classes ever become needed in policy — derive them from
  `workspace-manifest.toml`, not maintain a named list (names are canonical: `libretto`,
  not `prose`; named lists have already drifted and blinded Robin).
- **OQ-4.** Who owns S8 — runner (post-merge step) or CI of the target repo
  (workflow with `--emit-verdicts`). The first live run is done by the runner; when a CI carrier
  appears, the runner degrades to waiting for the artifact. The transition human-merge → S8
  is no longer a question: `waiting_human_merge` + explicit `resume` (§5);
  only the watcher/poll convenience question remains open.

---

## 12. Work order

0. **Characterization tests S4 against a specific immutable steward commit** —
   first: prove the public surface of three symbols (§3) and the full set of
   received `gate_id` before writing the runner state machine.
1. `merge_gate.py` with table tests (works on injected axes; vendored
   copies are connected as sources appear).
2. `bundle_state.py` on fixtures, including candidate/authoritative distinction.
3. `runner.py` S0…S5 — to PR as draft; idempotency and reconciliation immediately, with tests;
   S6/S7 stubbed to "wait for human" branch, S8 — as a separate sub-step.
4. inbox-issues in `steward`: line `github:ai-prosto` in `agent_identities`;
   candidate contract for prospective gate; finding type "file-missing" (§10, three
   separate issues — three separate steward owner decisions).
5. `console.py` — textual TUI on top of the finished read-model (uv group `governance`).
6. Live smoke on an internal subject; a false "file not found" is expected there and
   goes as a human stop with evidence (auto-branch waits for the finding type from steward).
7. The autonomous S7 branch is enabled by a pin-bump of the vendored steward copy (separate
   PR in devtools on the day `agent_merge_allowed` is raised; runner code doesn't change) —
   until that day unreachability is verified by a test, not assumed.
