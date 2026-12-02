# Bundle Documents as a Product Verification Oracle

Date: 2026-09-28. Status: **draft, rev 10** — design agreed with the owner section by
section in the 2026-09-28 session. Local review rounds 1–6 and measurements 1–6; the
stop condition §10 triggered three times (rounds 4, 5, 6). Oracle promise (rev 7):
**every test-criterion is traced to a green (no flakiness observed) test executing
the product in-process** (`traced`); causal confirmation dropped (§4). rev 8 —
owner proofreading fixes: `verify-human` removed, G0 counts only function bodies,
§0 names what is closed and what is not. rev 9 — rollout in two slices (§7):
the stop consumer for slice 1 is the `[x]` gate in the owner repo CI.
Decisions — §9.
Plan item: `TODO.md` `@id:bundle-docs-as-oracle`
(epic `eco.dark-factory`).

## 0. Why

Approved and byte-pinned nodes `15-behaviour-spec` and `25-acceptance` are an
oracle fixed BEFORE the code (§I12, `sequential-node-approval` waves).
Precedent of an honest oracle — disputatio D1/D6: `INV-NN` invariants fixed
before the diff, so the verdict on the diff is honest.

Top-down addressable IDs already exist and are partially checked: brief `G-NN/FR-NN` →
requirements `FR/NFR-NN` (+ `Priority`) → `BEH-NN` (`traces`, `checked_by`;
steward GC-BEH-TRACE/COVERAGE/CHECK-PLANNED) → `AC-NN` (`verification`,
`traces`, `scenarios`; `acceptance_guard`) → `DT-NN` (`scenarios`,
`delivers[].sources`; `decomposition_guard`). Below decomposition the chain breaks:

1. the bridge (`task_bridge.py`) folds BEH into `**Traces to:** [FR-..]`, BEH
   remains checklist prose;
2. execution evidence is keyed by TASK-ID/selector — the criterion is not named;
3. `checked_by: planned → materialized` is advanced by nobody;
4. IDs are not qualified: a foreign `BEH-09` satisfies `scenarios.py`;
5. parsers diverge: steward — kinds `atp|contract|integration|e2e|manual`
   without `[a-z]`, real bundles write `kind: unit`; `acceptance_guard`
   understands only `Must`/`Should`, a real bundle declares `Could`
   (`executable-negative-control…/10-requirements.md` FR-12).

The live wave run on 22.09 (`docs/evidence/2026-09-22-waves-live-run.md`) showed
the cost: a criterion checked by reading the source does not go red.

**What from the 22.09 cost is closed, and what is not (rev 8).** Closed:

- a test-reader that does not execute the product (neither in the `call` phase nor
  via lazy import inside the test) — `unconfirmed`, for Must — stop (§4.1 G0);
- a bare ID anywhere in the file replaced by a qualified token `CODE:BEH-NN`,
  counted only inside a test definition (§1.3–1.4);
- flakiness observed in two runs — not `traced` (G3);
- orphans — BEH outside all ACs — are forbidden (§1.7);
- Must without a traced test blocks acceptance (§3.3).

**Not closed** (boundary, §4.1): a mixed reader (executes the product but checks
text/`__doc__`/`co_names`) and a test that calls the product with `assert True`
get `traced`. The test's ability to fail and its connection to the BEH meaning —
the scope of the semantic edge-check in the next phase. The 22.09 problem is
solved **partially** by this spec.

**Goal.** After task execution a separate acceptance act answers the question
"which criteria are traced to which tests" on the product SHA; Must without a
green test executing the product — no acceptance.

**Life cycle (P1).** The document runner (`governance/runner.py`, `_STEPS`:
interview → authoring → gate → edge-check → candidate → finalize) approves
**documents**; at its finalize there is no product code yet. The bridge to tasks
is a separate command after `completed`, the tasks spec is born as `draft` and is
executed by spec-runner after human approval. Closure is a **third, separate**
command after execution (§3). The document runner life cycle does not change.

**Out of scope.** Semantic verification of the implementation against the criterion
text (edge-check "tests and code ← task") — a separate phase; this spec gives it
addressability. Machine grammar `metric` — next phase (measurement bench). Non-Python
tests — a separate decision; today that is kapelle (Elixir): 2 bundles, 50 BEH —
all will get `not-applicable: language`. The test's ability to fail and its
connection to the BEH meaning are not checked (§4.1) — that is exactly the scope
of the semantic edge-check.

## 1. Grammar and Token

### 1.1 Workstream Code and Charter Schema

`00-charter.md` gets frontmatter `schema: 2`, `code: <CODE>` and
`plan_item: todo://<repo>/<id>`, `CODE` = `^[A-Z]{2,6}$`; in schema 2 both
fields are required. `plan_item` is a `TODO.md` item of the owner repo
(`@id:<id>`), for which the bundle exists; `charter_guard` checks that the item
exists. The relation "plan item ↔ workstream" is charter data, not a tag on the
TODO item: forgetting to put the tag is impossible, a charter without `plan_item`
does not pass the gate. The bridge and templates generate schema-2 charters. The
code is immutable: the gate rejects a `code:` edit in any PR, including
`--reopen` charter.

### 1.2 Code Registry — the Charter Files Themselves (rev 10)

There is no separate registry file (owner decision 2026-09-29 after implementation
review: `workstreams/codes.toml` did not reach the default branch — a candidate-PR
only carries nodes, and a run with the code failed on the second wave). The former
registry's goal — a closed workstream's code is not reused — is maintained by data
that lands in base together with the approval anyway:

- **Tombstone.** A schema-2 charter cannot be deleted or moved: renaming or
  relocating the workstream directory is the same as deletion, the gate refuses
  likewise. The directory of a closed workstream may remain with only its charter.
- **Uniqueness** of the code — among all schema-2 charters on the head.
- **Prevention of simultaneous W1.** Before stamping the charter the runner checks
  the code against charters on the live tip of the default branch and in open
  candidate-PR W1 of other workstreams; occupied — stop before stamp. Fact
  unavailable — stop (fail-closed), not a skip.
- **Remaining-window resolution rule.** If two charters with the same code reach
  default, the violator is the one merged later in the first-parent history of the
  default branch (the unmerged one is always the violator). The violator's
  workstream is blocked by the gate, and **only in this case** a code change via
  `--reopen` charter is allowed: the gate passes it only when presented with a
  collision against an earlier charter in base. This is the only exception to code
  immutability (§1.1).

Gate (devtools `charter_guard`, on PR and on push to default): grammar §1.1,
uniqueness and merge order by `git rev-list --first-parent` (CI does a full-history
checkout), prohibition of deletion/relocation against base, code change only by the
violator. Broken charter frontmatter — a finding, not "schema 1".

### 1.3 Qualified ID and Token

Outside the bundle the ID is written as `<CODE>:<ID>` (`ENC:BEH-03`, `ENC:AC-07`);
inside bundle documents — short form. Match —
`(?<![A-Za-z0-9_])ENC:BEH-03(?![A-Za-z0-9_])`: `XENC:BEH-03`, `ENC:BEH-030`,
`ENC:BEH-03a` do not match.

### 1.4 Token Ownership (Python)

The token belongs to the **most nested** test definition whose scope contains it.
The scope is determined by source lines (comments are not visible in AST),
`ast` gives the boundaries:

- function/method scope: from the first decorator (`decorator_list[0].lineno`,
  otherwise `lineno`) to `end_lineno`, **minus** ranges of nested `def`/`class`;
- class scope: its decorators, header, docstring and body **outside** the ranges of
  nested functions and classes. A token in the class scope is credited to all its
  test methods, **including methods of nested classes** (a method receives the
  scopes of all enclosing classes); a method's token does not bubble up to the
  class and is not shared with siblings;
- the definition index — module and classes; compound statements (`if`, `try`,
  `with`, loops, `match`) are looked through, their own lines at module level own
  nothing; a `def` nested inside a function is not a definition; a repeated name —
  the last one in source order survives together with its descendants (as in Python);
- lines are split only on `\r\n|\r|\n` (ast numbering), leading BOM is stripped;
- what from the index is a test is decided by pytest collection, not by name
  (parity with spec-runner — devtools#491, D.1–D.7);
- the module header and sibling definitions — not counted;
- parameterization: a function's token applies to all its collected selectors;
- one test may carry multiple tokens, a BEH may have multiple tests.

A token in a non-Python file or if the repo's test language is not Python — bundle
`not-applicable: language` (§3.6), not a silent zero.

### 1.5 Priority

One dictionary for all parsers: `Must | Should | Could | Won't` (steward already
recognizes all four; devtools `acceptance_guard` converges to it, §5). BEH and AC
priority is derived from their `traces` in `FR/NFR`: maximum over the traced items
(`Must > Should > Could > Won't`). An empty or unresolvable `traces` — `error`
(blocks). Outcome by priority — §3.3.

### 1.6 Criterion Executability

| criterion | kind | closure status |
|---|---|---|
| BEH | `checked_by` of an executable kind (`unit`, `integration`, `contract`, `e2e`, `atp`) | test-criterion: `traced`/`unconfirmed` (§4) |
| BEH | `kind: manual` | `human`: Given/When/Then as an observable sign (P2) |
| BEH | `status: waived` | `waived`: waiver reason verbatim from the bundle (P2) |
| AC | `verification: test` | derived by devtools from the statuses of its `scenarios` (§5.2); empty `scenarios` — `error` |
| AC | `verification: manual \| metric` | `human`: observable sign, threshold source |

The exit "scenario is not checked by a test" — `--reopen` 15-behaviour-spec changing
`kind` to `manual` and re-approval; the criterion goes into the human checklist,
not discarded. Instruction to the bundle author: a BEH whose behavior is a property
of the product **text** (docstring, wording in source), mark as `kind: manual`, not
a test; the rule goes into the node templates and steward (§6), not only this spec.

### 1.7 Acceptance Completeness: No Orphans

Every BEH except Won't is in the `scenarios` of at least one **non-Won't** AC.
An orphan is both a BEH outside all ACs and a BEH referenced only by Won't-ACs.
Checked by `acceptance_guard` on 15-behaviour-spec approval, on 25-acceptance
approval and on any `--reopen` changing the BEH or AC set (an orphan would otherwise
appear via reopening 15 without editing 25). Closure re-checks the same against the
pinned bundle and on violation gives `blocked` with reason "graph violation" —
fail-closed, not relying on the precondition; the reason is distinguishable from
`unconfirmed` of a measurement (§8.4 p.4, owner decision per live acceptance
2026-10-01). Measurement 2026-09-28: in all 9 real bundles, orphan count is 0
(236 BEH).

## 2. Execution

### 2.1 Bridge to Tasks (devtools, `task_bridge.py`)

- For a task with `scenarios` in DT — the line `**Scenarios:** ENC:BEH-03, ENC:BEH-04`.
  `**Traces to:**` — as is. DT grammar and verification wiring **do not change**:
  the executor does not write failure proof (§4).
- The line is emitted only with an **available oracle**: the contract is vendored (in
  `contracts/criteria-closure/v1/` there is a `PIN` and the manifest is consistent —
  no separate "released" flag, nothing can diverge) and the installed spec-runner
  (`spec-runner --version` — a machine property) is not below `min-spec-runner.env`
  (pre-release — `4.5.0rc1`, `-rc.1`, `.dev3` — is below its release, #481);
  otherwise closure gives
  `not-applicable: spec-runner-version` (§3.6).
- The checklist item for the executor (token inside the test definition, §1.4) is
  a **hint**: the rule is enforced by the task gate and closure.

### 2.2 spec-runner During Execution (request, §6)

`scenarios.py` — qualified token and ownership per §1.3–1.4. Task gate:
the declared BEH carries at least one group test on the task commit. Measurement
§4 on the task commit is allowed as an early signal to the executor; it does not
serve as proof for the oracle — the oracle measures fresh on closure.

## 3. Closure — Contract A: Attempt Automaton (P1)

**Slice 2 (§7.2).** In slice 1 closure is measurement and a closure file by an
agent PR without revisions, signatures or stamps (§7.1); the automaton below is the
target state.

### 3.1 Command, Attempts, Identity

`make criteria-close ARGS='--run <bundle run id> [--new-attempt |
--repropose] [--product-sha <sha>]'` (devtools, `governance/criteria_close.py`).
State — `out/criteria-close/<run-id>/`, list of **attempts**; an attempt has
immutable identity `(run_id, attempt, bundle_pin, product_sha)`:

- `bundle_pin` — pin of the last-wave approval of the bundle run (`completed`);
  closure of the nodes (charter, requirements, 15, 25, 30) is read from it via
  git objects, an inaccessible byte — step failure;
- `product_sha` — `--product-sha` or the default-branch head at attempt creation;
  an ancestor of the live default-branch tip (`git merge-base --is-ancestor`),
  otherwise creation fails; does not change after recording;
- measurement key (G6) per answer — `<bundle_pin>:v1:<content_sha256>`,
  where `content_sha256` is the hash of product root and test file (`.py`)
  contents on `product_sha`. `outside_py` — sha256 over sorted (path,
  blob) tracked `.py` on `product_sha` outside resolved product files
  plus measurement config — **only a pre-check input**, not part of the key
  (review #532): its shift (new/deleted out-of-product `.py`, new
  `pytest.ini`) may re-invoke spec-runner, but the **post-check** after the
  answer refuses to publish a second result for the same key: key is already
  in the attempt or equals `content_key` of a closure on default — failure
  with reason G6 (code 6), key record is not overwritten; key is measured
  but not yet merged — the first result is published. A new test file with a
  token shifts the key via `test_files` of the answer (review I-2). Boundary:
  non-`.py` test data (JSON fixtures etc.) are not included in `content_sha256`
  (contract v1 §6.1) — editing such a file does not shift the key and does not
  buy a re-measurement; flip side — a test whose outcome depends on such data is
  measured with a key that excludes them. Same boundary for non-collected `.py`
  outside the product (test helpers outside `test_files`): their edit does not
  shift the key, and if the outcome depended on it, the closure remains as before
  (`blocked`). **Conscious limitation v1** (owner decision 2026-10-01, TODO
  `criteria-close-key-outside-helpers`): G6 key is not expanded. Files outside
  the key changed, but the answer returned an already-measured key — the prior
  closure is kept, the new result is not published, code 6 with diagnostic
  "Files changed outside the measurement key: …; key remained the same. New result
  not published". The diagnostic does not assert that those files decided the
  outcome (causality not established), and does not suggest workarounds: the
  prohibition on `--new-attempt` on a measured key is preserved, a cosmetic
  product edit to get a re-measurement is not recommended. The list is computed
  between the `product_sha` of the key measurement (local attempt, otherwise
  closure frontmatter on default — the same diagnostic on a machine without local
  state) and the current one; only `.py` outside the product and measurement
  configs are listed — non-`.py` test data are not tracked (their edit without
  `.py` is caught by the pre-check with the prior G6 message), and the message
  says so to avoid the list being read as exhaustive. Completeness of measurement
  inputs — a separate question to be resolved with spec-runner. The key is built
  by devtools itself before measurement using the prior answer's input (C.4):
  locally — from this `run_id`'s attempt; across machines — from
  `measured_inputs: {test_files, excluded, outside_py}`, which closure publishes
  in its frontmatter (I-4) — another machine without local state on a new
  `product_sha` recomputes the key from them and refuses to buy a re-measurement
  of already-measured content. An error answer is measured under a separate key —
  over all tracked files of `product_sha` (`*.py` + measurement configs, #523),
  not only product roots. On a measured key `--new-attempt` is **forbidden**:
  a documentation-only commit does not give a flaky test a second chance to go green;
- `--new-attempt` — the only path to new content; the prior unfinished attempt →
  `superseded`; in `stamping` and after `accepted` — failure;
- `--repropose` — an explicit command for a terminal `rejected` by a reason outside
  measurement (§3.2); ordinary resume does not undo a closure PR merged by a human;
- resume continues the current attempt: the first **valid** measurement answer and
  the report are immutable; an invalid answer is not written to the attempt — only
  to the step failure log, a retry re-requests it;
- `--reopen` of the bundle produces a new bundle run and a new pin — closure against
  it is a new `run_id`.

**Workstream exclusivity, across machines.** Held by the forge: attempt creation
and `--repropose` atomically create a ref `refs/heads/criteria-close/<CODE>` in
the owner repo (existing ref — failure naming the attempt from its commit;
measurement is not retried). The ref is released on the attempt transitioning to a
terminal state. Locally — `fcntl.flock` as an optimization, not a guarantee.

### 3.2 States and Transitions

Phases: `verifying` → `proposal` → `stamping` → terminal outcome (`blocked`,
`not-applicable`, `accepted`, `rejected`, `superseded`). `proposal` stores
the published revision of the proposal **or** the reason for `wait: policy` (then
there is no open revision PR). "Terminal" — not continued by ordinary resume;
explicit commands (`--repropose`, `--new-attempt`) are outgoing transitions.

| from | event | to | action |
|---|---|---|---|
| — | `not-applicable` decided before the request (schema 1, spec-runner version) or by the answer (language) | `not-applicable` | report; ref is released/not taken |
| — | attempt creation | `verifying` | workstream ref (atomically), identity (write-ahead) |
| `verifying` | invalid answer / code 2 | `verifying` | step failure log, retry on resume |
| `verifying` | code 3 / answer-level `error` (collection, `foreign-import`, `product-roots-unknown`); graph violation (orphan §1.7) | `blocked` | product at this content is not measured |
| `verifying` | §3.3 outcome — stop | `blocked` | report + comment in task PR (number from bridge record) |
| `verifying` | no stop | `proposal` | policy handler; on snapshot — revision r1 (§3.4) before push |
| any phase | `FORBIDDEN env`/`source` snapshot | same | command failure (checked before all other policy rules, including after merge) |
| `verifying`/`proposal` | `UNAVAILABLE` snapshot | same | step failure, retry |
| `verifying`/`proposal` (PR not merged) | `FORBIDDEN absent`/`empty` snapshot | `proposal` + `wait: policy` | close the open revision PR |
| `proposal` + `wait: policy` | policy restored (resume) | `proposal` | new revision, no re-measurement |
| `proposal` | policy narrowed before merge (§3.5) | `proposal` | close revision PR; new revision with new snapshot |
| `proposal` | revision publication not completed (push/creation/label/attestation) | `proposal` | resume: forge check, adoption by identity, completion |
| `proposal` (published) | test-only: `merge-pr.sh --expect-head <revision head> --expect-base <live tip, write-ahead>` | by code | 0 → predicate §3.5; 2 → retry; 3 `BEHIND` → new revision on live tip; 3 other / 4 → `rejected`; 5 → re-read facts: PR head ≠ revision head → `rejected` (`head-moved`); otherwise (base drift) → retry with new recorded tip |
| `proposal` | PR merged (by anyone) | `stamping` / `rejected` / `superseded` | predicate §3.5 |
| `proposal` | PR closed without merge | `rejected` (`closed`) | — |
| `rejected` (reason `closed`, `head-moved`, code 3/4, predicate p.1/3) | `--repropose` | `proposal` | atomically reclaim ref (occupied — failure); check oracle freshness (§3.5 p.2; otherwise `superseded`); new revision, measurement reused |
| `stamping` | stamp check (below) → `valid` | `accepted` | release ref |
| `stamping` | → `invalid` | `stamping` | agent stamp-PR restoring the file exactly to the expected stamp (revision blob + `status: accepted`); stamp check again |
| `stamping` | → `unavailable` | `stamping` | retry on resume |
| `stamping` | stamp-PR closed without merge / not created | `stamping` | new stamp-PR |
| unfinished (except `stamping`) | `--new-attempt` | `superseded` | first forge check and adoption of the unfinished intention PR, then close it |
| terminal ≠ `accepted` | its revision PR merged anyway | same | void-PR, if the closure file on the default branch is exactly the blob of that revision (do not touch the file of a newer attempt) |

**Stamp check** — one function on all paths (agent merge, resume, adoption of a
foreign merge): on the default branch the closure file is exactly the recorded
blob of the revision that passed the §3.5 predicate, with the sole difference
`status: proposed → accepted` and a merge reference; the stamp-PR diff is only
that file. Who merged the stamp — does not matter: the acceptance act was already
verified on the revision PR. Outcomes: `valid` · `invalid` (different content) ·
`unavailable` (forge fact not received).

External actions are write-ahead: the intention is recorded before the call;
resume verifies the forge and adopts the result by identity (branch
`criteria-close/<CODE>-<run>-a<attempt>-r<rev>`, head, hashes), not by name.

### 3.3 Outcome by Status and Priority

Oracle promise (rev 7, narrowing §10): **every test-criterion is traced to a
green test (no flakiness observed in 2 runs) executing the product in-process**
(`traced`).
The test's ability to fail and its connection to the BEH meaning the oracle
**does not** assert — that is the semantic edge-check scope (§0, out of scope).

| test-BEH status | Must | Should / Could |
|---|---|---|
| `traced` | — | — |
| `unconfirmed` (no test, no in-process product execution, subprocess only, not green, flaky) | **stop** | report line |
| `error` (per-BEH `io`/`runner`, graph error) | stop | stop |

**Must-AC.** The derived (§5.2) status of a Must-priority AC being `unconfirmed` or
`error` is also a stop, even if its BEH is not Must (a Must-AC can reference a
Should-BEH — without this rule it would pass without stop; found in a plan round).

The exit from `blocked` — rework and `--new-attempt` on new content or
`--reopen` of the bundle. **No bypass flag and there must not be one**
(`--skip-criteria` and equivalents are forbidden by the spec).

### 3.4 Acceptance Proposal and Stamp

Before pushing the revision the immutable **proposal** is recorded: attempt
identity, revision number, default branch, bytes and sha256 of the measurement
answer, sha256 of the blob
`workstreams/<ws>/spec/90-acceptance-closure.md`, branch name, expected head,
full policy snapshot (§3.5). Closure file: frontmatter `status: proposed`,
header "T out of M test-criteria traced (Must a/b, Should c/d, Could e/f);
awaiting human K; oracle not applicable:
…", table of criteria with selectors, human checklist (`human` —
observable sign, `waived` — reason), bundle pin, product SHA, sha256 of answer.
The header explicitly states that `traced` does not assert the test's ability to fail.

The revision PR is created by the operator account; `ai-prosto` publishes a
scope-attestation on it (`review-pr.sh`, prose-only). A PR with `human`/`waived`
is **created** with the label `human-merge-required` in the same creation call.

**Stamp** (retained after round 5: readers — console, digests, vault mirrors,
other machines — only see git; the predicate depends on `mergedBy` and oracle
freshness, which are unavailable to them). After the §3.5 predicate the command opens
an agent stamp-PR (`status: proposed → accepted` + merge reference), with the same
attestation, and merges it via `merge-pr.sh`. Readers consider acceptance complete
**only** by `status: accepted`; `proposed` and `void` — not acceptance.

### 3.5 Predicate for Transitioning to `stamping` and Signature

One verification function on all paths (first pass, resume, adoption of an already-
merged PR):

1. **Subject identity:** exactly the current revision's head was merged;
   `baseRefName` equals the proposal's default branch; the closure file blob in the
   merged tree matches the recorded hash; the PR diff is only that file.
2. **Oracle freshness** (from the forge): node bytes at the default-branch tip
   equal `bundle_pin` bytes, and there are no open PRs of approval branches of
   this workstream — both SSOT forms `contracts/approval-branches/v1/patterns.env`
   (`spec/<ws>-approve-<wave>-<step>-<attempt>` and `-final`); `product_sha` is
   an ancestor of the default-branch tip.
3. **Act** (forge facts):
   - has `human`/`waived` — `mergedBy.login` is in the revision snapshot and
     is not `ai-prosto`;
   - test-criteria only — `mergedBy.login` ∈ {`ai-prosto`} ∪ snapshot.

Otherwise `rejected` (1, 3) or `superseded` (2). `human-merge.sh` checks the login
against the **current** policy — stricter than snapshot; divergence is only possible
on policy expansion and is safe.

Policy snapshot (P3'): on revision creation the **full** verified snapshot is saved —
`approval-policy` version, fingerprint, account list (a separate closure form;
`PolicySnapshot.as_record()` does not write or use the list). On resume before
merge — `policy_snapshot(pinned_sha=None)` and comparison with the snapshot.
**Narrowing** — `snapshot.accounts ⊄ current.accounts`.

| current policy (check order top-down) | seen | outcome |
|---|---|---|
| `FORBIDDEN env`/`source` | anytime | command failure |
| narrowing | before merge (PR open) | new revision with new snapshot |
| `FORBIDDEN absent`/`empty` | before merge | `wait: policy` |
| `UNAVAILABLE` | before merge | step failure without transition |
| any other | after merge | signature per revision snapshot |

Expansion or other change before merge — only a diagnostic warning on resume,
no transitions changed. Promise: "signature is valid per revision snapshot;
narrowing noticed before merge requires a new revision". Named boundary:
narrowing (and policy unavailability) in a window where no resume happened before
the merge is not caught.

### 3.6 Not Applicable

`not-applicable` with reason `schema-1` · `language` · `spec-runner-version`. In
the header of any report — counter "oracle not applicable: N (schema 1: …, language: …,
spec-runner: …)".

## 4. Contract B: Traceability Measurement (mechanism owner — spec-runner)

The spec fixes **what** the `criteria-closure/v1` answer must guarantee and what
devtools sees; **how** — the spec-runner mechanism; proposed implementation —
annex `2026-09-28-bundle-criteria-oracle-spec-runner-annex.md` (request §6).

**Decision (§10, round 6).** Causal confirmation (`confirmed`) is **dropped**
entirely. Five attempts showed that any synthetic "red" — an executor patch (round 4),
a change on disk (round 5), a change in memory (round 6:
the test reads `f.__code__.co_names`) — a test may detect by reading the product as
data, and a partial basis may be broken by the measurement tool itself (round 6:
rollback calls a deleted helper). The oracle promises only what is verifiable without
a synthetic product: **traceability**.

### 4.1 Guarantees of `traced`

- **G0 In-process product execution:** the BEH selectors in the `call` phase execute
  the product code in the pytest process. Only lines inside **function and method
  bodies** of the product roots are counted in the `call` context; module level and
  class bodies (executed on import — including lazy import or
  `importlib.reload` inside the test) do not count. Absent — `unconfirmed: no-product-execution`. A selector
  executing the product only in a child process (subprocess, `make`, CLI) —
  `unconfirmed: subprocess-only`, not a silent `traced` (measurement 6: for i5
  there were 0 such cases).
- **G1 Product SHA and environment:** measured on `product_sha` in its lock's
  environment; the imported product is from the product roots of the clone.
- **G3 Completeness and green without observed flakiness:** the set of BEH selectors
  is all collected elements on `product_sha` with its token (§1.4), without filters;
  each `passed` in the `call` phase in **two** consecutive runs. Otherwise
  `unconfirmed: not-passed` / `nondeterministic`. Report wording — "flakiness not
  observed in 2 runs", not "stable": a flaky test with failure probability 0.1 passes
  both runs in 81% of cases.
- **G6 No re-measurement:** one measurement per key
  `<bundle_pin>:v1:<content_sha256>` (§3.1), shared for closures on different
  machines via `measured_inputs` published in the closure; editing an
  out-of-product `.py` or a measurement config may re-invoke
  spec-runner (pre-check), but a second result for the same key is not
  published (post-check).

No synthetic product, so the protected set, frame classification and basis are not
needed and are removed from the contract.

**Boundary (out of scope).** `traced` does not assert that the test can fail, and
does not connect it to the BEH meaning: a test that calls the product and checks
`assert True` — is `traced`. This is visible in the report (§3.4) and is closed
by the semantic edge-check in the next phase.

### 4.2 Statuses

| outcome | status |
|---|---|
| G0, G3 met | `traced` |
| no selectors with the token | `unconfirmed: no-test` |
| G0 not met | `unconfirmed: no-product-execution` / `subprocess-only` |
| G3 not met | `unconfirmed: not-passed` / `nondeterministic` |
| read/runner failure per-BEH | `error: io` / `runner` |

**`verify`-tasks** follow the common rule and common table §3.3: no special
path (the `verify-human` exception existed only under causal confirmation,
where `verify`-tasks had no mutation target; dropped in rev 8).

### 4.3 Observable Answer Fields

Per BEH: `status` (`traced` · `unconfirmed` · `error`); `reason` — required for
`unconfirmed`/`error`, absent for `traced`; per selector — node ID,
definition (file + qualname), outcomes of two runs in the `call` phase, count of
function/method body lines of product roots executed in-process during `call`,
child-process launch flag. Answer level: `product_roots`, `environment` (sha256 lock,
Python, pytest plugins), `content_sha256`, `not_applicable?`, `error?` (without
`beh`), request echo.

### 4.4 Measurements and Rounds on Which the Decision Rests (2026-09-28, i5/#171)

| measurement / round | rule | outcome |
|---|---|---|
| 1 | mutation of covered functions | half of confirmations — by breaking shared code |
| 2–3 | diff nodes ∩ call (+ literals) | 6/16 — FAIL |
| 4 | BEH genus, full file rollback | 15/16 — accepted by owner |
| 5 | partial disk chunk rollback | 6/6 changes; mixed test-reader not `change` |
| round 5 | — | CLASS-4: test-reader from disk (`tests/test_todo_worker.py:278`); squash-base |
| 6 | in-memory basis, operator rollback | 6/6; `getsource` green; subprocesses 0 |
| round 6 | — | CLASS-4: `co_names` in memory; CLASS-2: partial basis calls deleted helper → narrowing §10 |

Traceability (G0, G3) verified in all measurements: coverage in `call` phase —
measurements 1–6; two runs on HEAD — measurement 6; cost — seconds per workstream
plus coverage with contexts (full devtools suite — 12.9 min, +4%).

## 5. Contract C: Criteria Graph and Verification at devtools

### 5.1 Request and Answer `criteria-closure/v1`

Schema owner — spec-runner. Request: `protocol: 1`, `owner_repo`, `workstream`,
`code`, `bundle_pin` (approval SHA + closure node paths), `product_sha`,
`test_criteria: [{id: CODE:BEH-NN, verify_task: bool}]`. Answer — §4.3. Codes: `0`
— answer given; `2` — request/environment error (retry); `3` — answer-level error
(`blocked`); other — step failure.

### 5.2 Graph and Derivation (devtools)

devtools builds a typed graph from the bundle bytes at the pin: BEH (kind per §1.6,
priority; unknown `kind` — `error`), AC (`verification`, non-empty
`scenarios` for `test`), edges AC → BEH; orphans §1.7 — stop "graph violation"
(`blocked`).
`waived` on a BEH takes priority over an executable `kind`. AC statuses — **only**
here:

| AC | its BEH statuses | AC status |
|---|---|---|
| `test` | all `traced` | `traced` |
| `test` | has `error` | `error` |
| `test` | has `unconfirmed` (without `error`) | `unconfirmed` |
| `test` | has `human`/`waived`, rest `traced` | `human` (into checklist with BEH reference) |
| `manual`/`metric` | — | `human` |

### 5.3 Answer Verification

JSON Schema; echo matches request — verified in both branches, including
`error` (`blocked`/retry): a foreign or stale answer must not burn G6
of this content by publishing `blocked` under its key (review I-1). The set
`beh[].id` **exactly** equals `test_criteria`. devtools recomputes itself from
its own bytes on `product_sha`:

- **completeness:** the set of definitions with the BEH token (§1.4, devtools parser)
  equals the set of selector definitions in the answer. Token owner candidates —
  tracked `.py` outside the product: `test_files` of the answer ∪ `.py` under
  `skipped`/`ignored`-paths `collection_excluded` ∪ names matching pytest
  default patterns (`test_*.py`, `*_test.py`) and `conftest.py`. **Boundary
  (named, review #532):** a token owner in a file outside these sets (e.g., a
  custom `python_files` outside testpaths) is not visible; but vendored fixtures
  and other non-collected files with tokens do not block closure forever;
- **`traced`:** each selector `call: passed` in both runs (devtools counts by
  run records); the number of executed product function body lines > 0
  (devtools verifies the lines of the answer are within function bodies, using its own AST);
  no "subprocess-only" flag;
- **environment:** sha256 lock from the answer equals the sha256 lock on
  `product_sha`; `content_sha256` equals devtools' recomputed value.

Producer totals and AC statuses from the producer are not accepted.

| negative answer | outcome |
|---|---|
| empty stdout / not JSON / not per schema / other code | step failure |
| foreign `product_sha`/`bundle_pin`/`code` | step failure |
| error answer (code 2/3) `request` echo did not match sent | step failure, nothing published |
| missing/extra/duplicate BEH; incomplete definition set | step failure |
| missing `product_roots`, `environment` or `content_sha256` | step failure |
| `traced` with non-`passed`, single run, zero executed lines or subprocess-only flag | step failure |
| `traced` with `reason`; `unconfirmed`/`error` without `reason` | step failure |
| `traced` selector without BEH token on `product_sha` | step failure |
| `not_applicable` or answer-level `error` together with `beh` | step failure |
| lock/`content_sha256` mismatch | step failure |

### 5.4 Vendoring

`contracts/criteria-closure/v1/` in devtools: schemas, `min-spec-runner.env`
(version only),
`PIN` (upstream SHA), `manifest.json` (sha256). Integrity — locally in CI without
the neighbor; drift — by ref from `PIN`: in CI an absent input is an error, locally
— `not-checked`. `check-contract-drift.sh` is not used as-is.

## 6. Requests to Neighbors and devtools Work

- **spec-runner** (ADR-ECO-006): §1.3–1.4 in `scenarios.py`; gate §2.2;
  `verify --criteria` with guarantees §4.1 and fields §4.3; schemas §5; minimum
  version. Annex — proposed mechanism.
- **steward**: BEH parser (`kind: unit`, suffix `[a-z]`); charter gate
  `schema: 2`/`code:`/registry (or vendoring `charter_guard`); orphan rule
  §1.7; instruction "product text property → `kind: manual`" in the
  15-behaviour-spec node template.
- **devtools**: `charter_guard`; `acceptance_guard` — priority dictionary and
  orphans §1.7; `criteria_close.py` (A, C); vendoring; node templates with
  instruction §1.6.

## 7. Rollout — Two Slices

### 7.1 Slice 1: Measurement, Closure File, `[x]` Gate

Task order in the plan: useful things without spec-runner first, then those depending on it.

1. devtools without external dependencies: schema-2 charter (`code:`, `plan_item:`),
   registry `workstreams/codes.toml`, `charter_guard` (PR and push); priority
   dictionary and orphans §1.7 in `acceptance_guard`; `**Scenarios:**` line in the
   bridge (under version pin, §2.1).
2. Requests: spec-runner — **spec-runner#603** (filed 2026-09-29 before the plan);
   steward — §6.
3. `criteria-close` **without automaton §3**: measurement (contract B/C), vendoring
   `criteria-closure/v1`, report and **closure file** in git — agent PR (operator
   account creates, `ai-prosto` publishes scope-attestation, merge via
   `merge-pr.sh`) with `workstreams/<ws>/spec/90-acceptance-closure.md`, frontmatter
   `closure: traced | blocked | not-applicable`, `not_applicable_reason`,
   `human_pending: K`, `spec_runner_version` and `host` (spec-runner version is a
   machine property: `not-applicable` due to old spec-runner on one machine is visible
   as such) and counters §3.4. No signatures, revisions or stamps in slice 1.
4. **`[x]` gate** — stop consumer, in the owner repo CI (slice 1 — devtools,
   a separate step next to `charter_guard`; fleet — later via a common
   governance-caller, when schema-2 bundles appear in neighbors). Rule: an item
   `@id:X` in `TODO.md` is marked `[x]`, and the repo has a schema-2 charter with
   `plan_item: todo://<repo>/X` → a closure file must lie next to it, and:

   | `closure` | gate outcome |
   |---|---|
   | no file | **red** |
   | `blocked` | **red** |
   | `traced` | slice 1: green, `human_pending > 0` — visible warning. From 2a — rule §7.2a p.6 (stamp provenance, pin — current bundle, graph per pin) |
   | `not-applicable: schema-1` / `language` | slice 1: green with visible warning and counter. From 2a — §7.2a p.6: `schema-1` on a schema-2 charter — red; `language` — green with warning only for the current bundle without human criteria; other reason — red |
   | `not-applicable: spec-runner-version` | slice 1: green with warning while the contract is not vendored, then red. From 2a (oracle released with v4.5.0) — **red always**: re-run the closure on a machine with spec-runner ≥ min |

   `<repo>` — the repo name from the slug (`--repo-slug` → `GITHUB_REPOSITORY` →
   origin on github.com), not the checkout directory name; slug not set — red
   (`charter_guard` and gate, #481 M-5). A `plan_item` of a foreign repo is not
   the concern of this repo's `[x]` gate (the charter itself gets `charter_guard`). A
   charter whose item cannot be resolved (broken frontmatter, `schema` outside 1|2)
   and broken closure frontmatter — red in the gate itself. On paths without a stamp
   (`traced` slice 1, `language`) the closure's `workstream`/`code` must match
   the charter (#481 M-2…M-4).

   `check-plan-fields.py` (workspace-level sensor, not in CI) may show the same rule
   across the fleet as a **warning** only; the spec does not designate it as blocking.

**Slice 1 acceptance** — not "devtools code merged" but a live run on spec-runner ≥ X
(items 1–4 §8.4) and a red gate on `[x]` with `blocked`. Until spec-runner#603 is
released, slice 1 is not closed.

### 7.2 Slice 2: Acceptance Automaton

Automaton §3.2–3.5 (proposal revisions, policy snapshot and human signature for
`human`/`waived`, stamp-PR and `status: accepted`) on top of the slice-1 closure
file.
Automating the **processing** of human signature and stamp issuance; the signature
act itself (merging the proposal PR by a human from the snapshot) remains with the human.

**Proportionality assessment (2026-10-02, before the plan).** Live closures polygon #2
(`blocked`) and #4 (`traced` 2/2): one attempt, one machine, one revision — no
races, no policy changes. Fleet measurement: 12 out of 17 bundles have `kind: manual`
— human signature is the main path, not the exception; meanwhile slice 1 merges
closure with `human_pending > 0` by the agent, and the `[x]` gate only warns —
manual criteria are confirmed by nobody. Owner decision: slice 2 is split.

#### 7.2a Slice 2a — Signature and Stamp (plan `2026-10-02-bundle-oracle-slice2a.md`)

Subset of §3.2–3.5 on `traced` closure. Acceptance is driven by **one function over
forge facts** (not local flags): each call reads the PR state and takes the next step;
local state — only write-ahead intentions and recorded outcomes.

1. **Proposal.** Before push — policy snapshot (`policy_snapshot`,
   `pinned_sha=None`) and recording the proposal to the attempt state (write-ahead):
   full snapshot with account list, text and its sha256, flag "has human criteria",
   default branch. The flag is computed **from the node graph at `bundle_pin`**
   when the proposal is created (not from the file field and not from the derived
   AC status — a record measured before 2a does not carry the field): non-Won't BEH
   with `waived` or non-executable `kind` (`manual`, `metric`, …) or non-Won't
   AC with `verification ≠ test`; the closure file carries their count
   `human_criteria` (alongside the prior `human_pending` — the count of ACs
   with `human` status). The file gets `status: proposed` and `policy_source`
   (`github:<repo>@<sha>:<path>`). The proposal commit is created by the agent on
   a **separate proposal branch** `criteria-close/<ws>-<hash>-proposal` (not on the
   slice-1 key branch): one commit on top of `origin/<base>`, editing only the
   closure file; its head is recorded **before** PR creation. Adoption of a branch
   already on origin — only of the same form (parent is an ancestor of
   `origin/<base>`, diff is exactly the closure file, content matches). `FORBIDDEN
   env`/`source` snapshot — command failure; `FORBIDDEN absent`/`empty` — step
   failure with reason `wait: policy` (PR not created; will become a state in 2b);
   `UNAVAILABLE` — step failure, retry.
2. **Proposal PR.** With human criteria — labels `criteria-close` and
   `human-merge-required` in the same creation call (agent will not merge such a PR).
   Scope-attestation `review-pr.sh` is recorded in the state; failed — step failure,
   resume retries it. With human criteria — exit **4** "awaiting human merge from
   snapshot". Test-only — agent merge via `merge-pr.sh` by recorded head; wiring
   failure — step failure (code table §3.2 — 2b).
3. **Predicate §3.5** — one function on all paths, by forge facts: (1)
   exactly the recorded head was merged, `baseRefName` = default from the proposal,
   sha256 of file in merge-commit = recorded (one edit of one file — a consequence
   of head being its own proposal-form commit); (2) closure node bytes at default
   tip = `bundle_pin` bytes, no open approval-branch PRs of the workstream, `product_sha`
   is an ancestor of the tip; (3) act: has human criteria — `mergedBy` ∈ snapshot
   and ≠ agent account; test-only — `mergedBy` ∈ {agent account} ∪ snapshot. PR
   merged by anyone — predicate; PR closed without merge — `rejected` (`closed`)
   on **both** paths. Violation of 1 or 3 — `rejected`, 2 — `superseded`; unestablished
   fact (including an unrecorded head) — step failure without transition. Established
   absence — a fact, not "not established": no closure file in merge-commit —
   `rejected` (`blob`), no node at tip — `superseded` (`bundle`); head is
   checked first, as soon as it is known. Named boundary: "Update branch" in the
   forge UI on the proposal PR changes the head — merging such a branch gives
   `rejected` (`head-moved`), exit — `--repropose` (2b); the proposal PR
   description warns about this. `FORBIDDEN env`/`source`
   is checked in any phase, and after merge (§3.2) — command failure.
4. **Stamp.** Predicate passed — agent stamp-PR: its own commit of the same form,
   file exactly the proposal text with `status: accepted` and merge reference
   (`accepted_merge`, `accepted_pr`); merge via `merge-pr.sh` by recorded head.
   Stamp check (§3.2): `valid` → `accepted`, exit 0; `invalid` (different content
   or file missing) — new stamp-PR; `unavailable` (fact not received) — retry.
5. **Resume** continues unfinished acceptance earlier than measurement and without
   requiring a checkout on `product_sha` (after merge the tip has moved forward).
   A key with a proposal is **never re-published** via slice-1 path:
   `accepted` — exit 6, `rejected`/`superseded` — exit **5** with reason, no
   actions (`--repropose` of the same key — 2b). New content is measured fresh, as
   in slice 1 (before `--new-attempt` of 2b there is no other path to new content,
   and the run should not be locked); while acceptance of the key is unfinished it
   goes first. Acceptance state — local (`out/criteria-close/<run>/`); named
   boundary 2a: an unfinished acceptance is completed by the same machine.
   **Slice-1 record migration.** A `traced` key published by slice 1 but not merged
   by the agent (review failed; PR possibly merged by a human), on the machine with
   its state, transitions to a 2a proposal without re-measurement: proposal on a
   separate branch, the prior slice-1 PR is remembered; if open — closed with a
   comment "replaced by proposal", if merged/closed — only noted.
   Without local state — remote G6 (exit 6), path — new content.
   An item already marked `[x]` by slice 1 (this was permitted before acceptance)
   must be unmarked before the proposal PR and returned after the accepted stamp —
   the same approach as editing nodes in p.6.
6. **`[x]` gate** (§7.1) checks the **act connected to this closure**, not the text.
   `traced` with `status: accepted` is green only if everything is established:
   - file is exactly `stamp_text(proposal at accepted_merge, accepted_merge,
     accepted_pr)` — the signed proposal differs from the stamp only in
     `status`, `accepted_merge`, `accepted_pr` (a fabricated stamp and a post-
     signature edit — red);
   - PR `accepted_pr` of this repository: merged, into the forge's default branch,
     its merge-commit = `accepted_merge`, and it edits exactly this closure file
     (reference to a foreign PR/proposal — red);
   - policy — from a trusted source (repo and path from SSOT
     `contracts/approval-policy-source/v1/`) at the `policy_source` pin
     of the proposal, and that SHA is in the history of `APPROVAL_POLICY_REF`
     (not an unaccepted branch and not a fork object); otherwise red;
   - **pin — current bundle:** node bytes at the proposal's `bundle_pin` equal
     the nodes of the checked revision. The pin is written by the file author (for
     test-only — the agent), so without this check an old test-only pin or a stale
     stamp would hide manual criteria of the current bundle. Intentional consequence
     (owner decision): editing nodes after acceptance makes `[x]` red until new
     acceptance — both for the stamp and the old format; a PR editing nodes in the
     same commit unmarks `[x]` of the item, `[x]` returns after new acceptance;
   - whether a human is needed — from the graph of those nodes;
   - signatory of the **proposal** (`mergedBy` of PR `accepted_pr`): human needed —
     account from the snapshot and not the agent account; test-only — agent or account
     from the snapshot (agent test-only path preserved). The gate does not check the
     stamp-PR: it is still merged by the agent.
   Any unestablished fact (forge, git history, policy, graph) — red.
   `status: proposed`, other `status` — red. References in the file
   (`accepted_merge`, `bundle_pin`) — 40-character SHA only. A slice-1 file
   without `status`: green with warning **only** if the pin is the current bundle
   (same rule), the graph is read and there are no human criteria; graph not read or
   they exist — red (`human_pending` is not a source: it undercounts). The gate
   needs git history (`fetch-depth: 0`) and forge access in CI (`GH_TOKEN`,
   `pull-requests: read`) — a `.github/` edit, separate PR, merged by a human.
   **Authority boundary** (owner decision 2026-10-02): the gate enforces the
   requirement for human signature, so it and the modules deciding its rule are in
   authority-root (`contracts/authority-root/v1/paths.env`):
   `closure_gate.py`, `acceptance_provenance.py`, `criteria_accept.py`
   (permissible stamp edits), `criteria_graph.py` and `acceptance_guard.py`
   (whether human is needed, priorities), `frontmatter.py` (parsing the gate
   depends on), `charter_guard.py` (which items the gate sees), `policy_rule.py`
   and `ssot_env.py` (policy source and composition), `governance/__init__.py`
   (executed on any package import); the **module name** is protected, not the
   file (a prefix without `.py` covers the package directory and a sibling
   extension), and `governance/__pycache__/`. Invariant (test in a fresh interpreter):
   repo modules in the gate process ⊆ authority-root and loaded from `.py`.
   Therefore the gate does not import `approval_facts`, `ops.py`, `facts.py`,
   `criteria_contract.py`: policy — via `policy_rule`, forge — via its own calls,
   agent account — a module constant. `criteria_close.py` is intentionally outside
   the list: its weakening is caught by the gate itself via forge facts. **The gate
   process and `charter_guard` are set by a protected workflow, not the repo:**
   isolated environment without repo uv configuration (`--no-config`; stdlib +
   `pyyaml` and `plan-fields` of pinned versions — not repo `pyproject.toml`/`uv.lock`/`uv.toml`),
   `python -I` (without env, user site and cwd in `sys.path`), `-X pycache_prefix`
   outside the repo (no bytecode cache read from repo), repo root — at the end of
   `sys.path`.
   **Item `[x]`** is defined by the gate via canonical ecosystem parsing
   (`plan_fields.parse_todo`, `declared_status: closed`), not its own regex:
   otherwise a line the ecosystem considers closed would pass the gate unnoticed.
   **Threat model 2a** (owner decision 2026-10-02): the gate protects against agent
   errors and standard process violations. It is not a security boundary against an
   agent intentionally modifying the CI execution environment. Authority-root and
   launch isolation are additional protective measures. Intentional environment
   substitution methods (found by review: a module at the root with a name absent
   from stdlib, and similar) are recorded for a structural fix (§7.2c) and do not
   block 2a. **Forge-side protection as of 2026-10-02 is not ensured**
   (verified against devtools settings; owner act 2026-10-02 made `oracle-gates` a
   required ruleset check `Default Branch Restriction` alongside `test` — the former
   ground "oracle-gates is not required" is eliminated, but protection against a
   malicious agent is still not ensured):
   the ruleset requires one approving review without restriction on who approves —
   closed by the agent account `ai-prosto`; bypass `always` for the admin role
   and three Integration apps, and the agent environment has access to the owner
   profile. Thus, protection against a malicious agent is not yet ensured.
   **Process barrier in the standard flow:** from 2026-10-02 (`oracle-gates` is
   a required ruleset check, owner act) a red gate stops merge on the forge side
   for all without bypass — `accept-pr`, S7 runner (full rollup of checks) and
   direct `merge-pr.sh` from `ai-prosto` alike; exception — bypass `always` for the
   admin role and three apps. CLAUDE.md devtools fixes the same as a process rule:
   agent merge — with green required checks **and green `oracle-gates`**. The gate
   process supply chain — `pyyaml`, `plan-fields` by pin and their unpinned
   transitive dependencies — named boundary. A PR editing any module from the list
   is merged by a human — including the slice 2a code PR.
   **Charter-to-item binding is immutable:** `plan_item` of a schema-2 charter,
   like `code`, does not change against base (`charter_guard`) — rebinding would
   remove the gate from the item the bundle exists for; a new item — a new workstream.
   **"Oracle not applicable" at `[x]`** — also a path without a signature, so the
   reason dictionary is closed: `spec-runner-version` — always red (oracle released
   with v4.5.0; gate no longer reads `criteria_contract`), `schema-1` on a schema-2
   charter — red (re-run closure), `language` — same "pin — current bundle" and
   graph check: human criteria — red (signature path for "not applicable" — 2b),
   graph not read — red; other reason — red.

Exit codes of `criteria-close`: 0 — accepted / published (`blocked`,
`not-applicable`); 2 — step failure; 4 — awaiting human merge; 5 — acceptance
terminally rejected/stale; 6 — key measured. External call failure
(forge, git) — also step failure, with reason. Run without result identity
(finalize): schema-1 charter on default — `not-applicable: schema-1`,
exit 0 without publishing (the gate does not consume schema 1), otherwise step
failure (#481).
Slice-1 publication is also complete when the key branch PR is already merged or
the same closure text is already in default — exit 0, fact recorded (#481).
One revision per measurement key in 2a,
branch — the slice-1 key branch (`criteria-close/<ws>-<hash>`); the name
`…-a<attempt>-r<rev>` is introduced together with revision re-issuance in 2b.

Live acceptance 2a: §8.4 p.7 (honest test-only run → stamp-PR →
`status: accepted`) and human path (bundle with `kind: manual`, human merge from
snapshot → `accepted`); p.5 (merge not from snapshot) — by tests: no third account
on polygon, and agent merge of a PR with `human-merge-required` fails before the
predicate.

#### 7.2b Slice 2b — On First Observed Case

Remainder of §3.1–3.5: policy narrowing on an open PR → new revision and
`wait: policy` as a state (§8.4 p.6); workstream exclusivity ref between
machines; `--repropose`, `--new-attempt` → `superseded`, void-PR; `merge-pr.sh`
code table for test-only (`BEHIND` → new revision on live tip); completing
acceptance from another machine. Until 2b the boundary is named: signature is valid
per revision snapshot; policy narrowing before merge is not caught.
Return condition — TODO `bundle-oracle-slice2b`.

#### 7.2c Structural Gate Boundary (TODO `bundle-oracle-trusted-gate`)

A separate architectural task: the trusted verification code and its environment
are moved out of the repo where the agent can merge (a separate repo, required
workflow pinned by SHA, the target repo is read as data only), and the forge
requires human approval unavailable to the agent account. Required when protection
against intentional bypass is needed — not on first incident.


## 8. Testing and Acceptance

### 8.1 devtools, Fixtures

- Token (§1.4): boundary; class; red neighbor without token + token only in green
  method; nested function; comment; module header; parameterization.
- Registry: deletion, re-assignment, duplicate key, code outside registry, `code:` change.
- Priority: `Could` (real FR-12), maximum of traces, empty trace.
- Orphans §1.7: BEH outside all ACs; Must-BEH only in Won't-AC; orphan via
  `--reopen` 15 without editing 25; closure on a bundle with an orphan → `blocked`,
  reason "graph violation".
- Automaton A: each row of table §3.2 and negative transitions §8.2.
- Signature and predicate: each row of policy table §3.5 (in the stated order);
  `ai-prosto` on `human`; human from snapshot merges test-only; head ≠ revision;
  blob changed; extra file; retargeted base; node bytes on default changed / approval
  branch PR open (both forms) → `superseded`.
- Graph C: each row of §5.2; each row of negative table §5.3; foreign evidence for
  Must-AC → graph derivation, stop.
- Vendoring: replaced byte; no neighbor in CI.

### 8.2 Negative Automaton Transitions (checking rows without a new round)

| scenario | expected |
|---|---|
| `--repropose`, ref occupied by another machine | failure, measurement not retried, attempt remains `rejected` |
| `--repropose`, node bytes on default changed | `superseded`, PR not created |
| `--repropose` from `rejected` by measurement reason (stop/`blocked`) | failure: no such reason on `rejected` — stop leads to `blocked` |
| `merge-pr.sh` 5 due to foreign commit in revision branch | `rejected: head-moved`, not retry |
| `merge-pr.sh` 5 due to base drift | retry with new recorded tip, head unchanged |
| `merge-pr.sh` 5 indefinitely (base drifts each time) | resume retry without transition; not `accepted` |
| stamp-PR merged by human, content exactly as expected | `valid` → `accepted` |
| stamp-PR merged with changed file | `invalid` → agent PR restores expected stamp; `accepted` only after `valid` |
| stamp-PR closed without merge | new stamp-PR |
| stamp merge fact unavailable | `unavailable`, retry, not `accepted` |
| `--new-attempt` in `stamping` | failure |
| policy `empty` with open revision PR | PR closed, `proposal` + `wait: policy`; if closed PR is later reopened and merged — predicate p.1 (no current published revision with this head) → `rejected` |
| void-PR, but file in default is already from a newer attempt | void not performed |
| `FORBIDDEN env` after merge | command failure before "signature per snapshot" |

### 8.3 Negative Measurement Doubles (references)

| double | expected |
|---|---|
| test reads docstring, product not executed in `call` | `unconfirmed: no-product-execution` |
| reader with lazy import (`import`/`importlib.reload` of product module inside test) | `unconfirmed: no-product-execution` — module level not counted |
| test body literally `assert True` (product not called) | `unconfirmed: no-product-execution` |
| product call retained, check replaced with `assert True` | `traced` — boundary §4.1, visible in report |
| product executed only in a subprocess | `unconfirmed: subprocess-only` |
| flaky selector | `unconfirmed: nondeterministic` |
| documentation-only commit after `blocked` | `--new-attempt` failure (same `content_sha256`) |
| fixed test helper outside `test_files` after `blocked` (same machine and machine without local state) | code 6: "Files changed outside measurement key: …", prior closure, no new PR |
| test reads `f.__code__.co_names` / intercepts product exception (round 6) | outside the promise: `traced` if product executed and test green — that is exactly why `confirmed` was dropped |

### 8.4 Live Acceptance

Schema-2 bundle on a tiny subject, task execution (squash merge), then
`criteria-close`. Slice 1 — items 1–4 and `[x]` gate; slice 2 — items 5–7:

1. Must without a token test → `blocked`, `no-test`;
2. Must-BEH with a docstring-reader test → `blocked`, `no-product-execution`;
3. BEH with an executing green test → `traced`;
4. BEH with empty trace / orphan → `blocked` with reason "graph violation" (orphan
   is a bundle connectivity violation that forbids closure; reason is distinguishable
   from `unconfirmed` of a measurement — owner decision per live acceptance
   2026-10-01);
5. `human`-criterion, PR merged not by human from snapshot → not `accepted`;
6. policy narrowed with open PR → new revision;
7. honest run → acceptance PR, merge, stamp-PR → `status: accepted`.

## 9. Owner Decisions

- Questions 1–7 (2026-09-28): core — mechanical closure; connection — token in test;
  qualification — workstream code; `manual`/`metric` — human; Must blocks,
  Should — report; computation — at spec-runner.
- Corrections to sections 1–3: registry only grows, code immutable, token boundary,
  ownership by AST range, failure on empty trace, `schema: 2`, "not applicable"
  counter, minimum version pin, checklist is a hint, human merge checked by account,
  bypass flag prohibition.
- **P1**: closure — a separate command after execution with an acceptance PR.
- **P2**: BEH `manual` → `human`, `waived` → `waived`.
- **P3'**: signature per revision snapshot; narrowing noticed before merge — new
  revision; boundary named.
- **P4** (executor patch) — cancelled (round 4).
- **Rounds 2–3**: environment — contract guarantee, mechanism — spec-runner annex;
  workstream exclusivity — forge ref.
- **Round 4**: coverage only in `call` phase; cost measured before spec; (exception
  `verify-human` — dropped in rev 8); orphans forbidden (B3); "product text
  property → `kind: manual`".
- **Round 5 (§10, choice (b)+)**: preservation — machine `traced`, not to human
  (otherwise almost every bundle would fall out of the autonomous pipeline);
  stamp-PR retained; subprocesses — `subprocess-only` boundary.
- **Round 6 (Codex; exit criterion recorded before the round)**: blocking CLASS-4
  (`co_names` in memory) and CLASS-2 (partial basis broken by measurement tool) →
  the recorded narrowing triggered without a new question: `confirmed` dropped, all
  test-BEH — `traced`; automaton simplified (`proposing`+`awaiting-merge` →
  `proposal`, `awaiting-policy` → `wait: policy`), `--repropose` with repeated ref
  acquisition, code 5 split, stamp check with outcomes.

## 10. Stop Condition

Triggered three times (rounds 4, 5, 6). After round 6 the promise is narrowed to
traceability, where there is no synthetic product — the class "confirmed without
detecting a behavioral defect" is eliminated together with `confirmed`. Causal
verification of criteria — a separate future phase (semantic edge-check "tests and
code ← criterion"), not this spec.

**Round 6 exit criterion** (recorded by owner before the round, reviewer — Codex):

- no blocking findings CLASS-1…4 → serious and minor fixes by the author, spec goes
  to owner for proofreading without round 7;
- blocking CLASS-4 or CLASS-2 in `confirmed` → the recorded narrowing above triggers
  without a new question: `confirmed` is dropped, all test-BEH — `traced`;
- blocking only in automaton → author fixes; automaton lines before proofreading are
  verified by the transition table with negative doubles, not a new round.

Round 6 outcome: second item triggered; automaton corrected per M3, M4, M6 and
verified by table §8.2. Next step — owner proofreading.

## 11. Decisions rev 9 (rollout)

- Two slices (choice (a)): slice 1 — measurement + closure file + `[x]` gate;
  slice 2 — automaton §3.
- Stop consumer — gate in owner repo CI, not `check-plan-fields.py`
  (workspace sensor without CI — warning only across fleet).
- Plan item and workstream connection — charter field `plan_item`, not a tag on the
  TODO item.
- `not-applicable: spec-runner-version` before contract vendoring lets `[x]` pass
  with a warning, after — blocks; "released" is derived from the presence of `PIN`
  and a consistent manifest, no separate flag; version and `host` are written to the
  closure file.
- Request spec-runner#603 filed before the plan; slice 1 acceptance — live run on
  spec-runner ≥ X.
