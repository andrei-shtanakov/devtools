# Re-publishing the tasks-spec (supersede) — contract

**Status:** draft (contract spec; code — separate pass after approval)
**Subject:** `governance/task_bridge.py` — authorized re-delivery of
tasks-spec after correction of the upstream bundle.
**Basis:** owner decision 2026-09-09 — "a separate pass for supersede
is needed: this is a repeatable standard operation after correction, not a one-time
workaround. But first a short contract spec, then code".

## 1. Why

After bundle correction (editing `30-decomposition.md` of the upstream stage)
the previously delivered tasks-spec goes stale: it was derived from bytes
that no longer exist. There is no standard path to re-publish it — the bridge sees a
completed `tasks-deliver` op, finds the previous PR and accepts the delivery as
done. Manual ledger cleanup is not allowed (owner decision): the ledger is a journal
of facts, not a working surface for the operator.

Live case: workstream `verify-first-file-scope-group-targets-20260908`
(spec-runner#403) — seven verify-tasks re-annotated by correction, tasks-spec
marked `stale`, nothing to re-publish with.

"Bytes that no longer exist" — refers to the **content** of the upstream, not the
signature on it: re-publishing is needed if and only if the input from which
the spec was derived has changed. Who exactly signed the approval is a separate fact,
and it doesn't answer the question "should we re-publish". Hence the two identities §I2.

## 2. Boundaries

- Re-publishing is an **operator command with an explicit flag**, not automatic.
  The same applies to replacing an unmerged proposal (§I10): a separate flag,
  a separate reason, no automatic revocation.
- Node approval of the bundle does **not belong to re-publishing at all**: it is a
  separate human command (§I12), and re-publishing only checks its result.
- PR merges are **not performed** by re-publishing (neither bundle nor tasks) —
  owner decision: "no automatic merges".
- Changing the DAG composition (`--legacy-bundle`) does not concern supersede:
  re-publishing goes through the same active DAG as the original delivery.

## 3. Invariants (owner's list, verbatim decoded)

Revision 2026-09-09 (after implementation results, PR #165): §I2 and §I5 corrected
**together** — §I2 separates two identities and sets the computation order, §I5
compares the signature-free `content_anchor`; §I7 clarified to **per-node**
provenance. The defect was in the definition, not in the code: one anchor answered
two questions at once and thus made §I5 and §I7 simultaneously unfulfillable (§7).

Revision of the same day (after implementation review results): §I7 **detached from the
terminal node's file**. The search for correction-PR goes through the most recent commits of
all files in the active DAG, the workstream's own delivery-PRs are explicitly excluded, and
the requirement "PR must change the anchor" was lifted. A per-node rule left with
single-node search degenerated back to bundle-wide — and silently (§7).

Revision of the same day (issue devtools#172, owner decision): §I7 supplemented
with a **status-transition table**. The per-node rule was written for a single
input state — a node already in `approved` — and for `draft`/`stale` it was
silently not followed, even though those are exactly the statuses correction leaves
behind (§7).

Revision of the same day (owner decision based on live case spec-runner#408):
**§I10 — replacement of an unmerged proposal** added, and §I3 removed the
`CLOSED-unmerged` trap. The revision that delivered the defective PR had no
way out at all: closing the PR — eternal fail-closed §I3, abandoning — forbidden
on terminal status, leaving — §I3 returns the defective PR on every run. The exit
was built with the same technique that resolved `abandoned`: a forward link,
without mutating the completed record (§7).

Revision of the same day (defect found by owner on live artifact
spec-runner#409): **§I11 — re-publishing preserves execution state** added.
A deterministic render, unaware of the previous delivery, was erasing from the
re-published spec everything it had accumulated after delivery: task statuses
and checklist marks. A re-published workstream that had already executed something
became entirely unusable (§7).

Revision 2026-09-10 (terminal review of delivered tasks-spec
spec-runner#410, [major] accepted by owner): **the previous §I7 rule fully revoked**.
**§I12 — node bundle approval is a human act** added, and §I7 rewritten to
its opposite: delivery signs nothing. Defect: on re-publishing, nodes `20-design.md`
and `25-acceptance.md` were transitioned `stale → approved`, their `upstream_hashes`
re-pinned to new blobs, and the signature remained the previous one (`approved_by: andrei-shtanakov`,
`approved_at: 2026-09-08T04:25:58Z`). The artifact was asserting a human signature
over upstream bytes that did not exist at the time of signing: design
"approved on September 8th" pins a blob created on the 10th. The `stale` flag —
the only signal "upstream moved, re-read" — was extinguished without a single
approve act (§7).

Revision of the same day (second owner decision on the same topic): the rule
made **uniform** — neither re-publishing nor the first delivery has the right
to create an approval act. `stamp_bundle_approved` loses the right to approve
wholesale, its place taken by a **check** of active DAG approval, common to any
delivery (§I7, §I12). The order of work on a new workstream changes intentionally:
generate DAG → approve nodes topologically → `deliver_for_run`; already
approved bundles don't need re-approval. Owner's argument — "contextual
exception is more dangerous here than the size of the change": otherwise the same
`approved` would mean a human act on supersede and a synthetic stamp on first delivery.

Revision of the same day (§I12 review finding, owner decision): the honest-approval
predicate got a **fourth** condition — `approved_content_hash`, the hash of the
canonical own part of the node. The three-condition predicate remembered foreign bytes
(pins) and not its own, so correction that edited the body of an `approved` node
without changing frontmatter locked the workstream: the node itself was considered
approved (no-op, no cascade), but its downstream was a violation (fail-closed,
no one to transition to `stale`). The same condition revoked the previous boundary
"old `approved` nodes accepted as-is": without self-hash the node's own bytes are
unverifiable, and such a node carries a one-time migration debt (§I12, §7).

Revision of the same day (review contract PR — **blocker**, accepted by owner):
the node signature **cannot be built on the active gh-login**. The agent in this
workspace by default operates under the main, human account (CLAUDE.md, the rule
about merging from ai-prosto), so the active login does not distinguish human from
agent at all. `--approve-node` becomes **proposal preparation**: the node enters
a new status `approval_pending` in a candidate-PR, the act of approval is considered
to be **the merge of this PR**, and its `mergedBy`/`mergedAt` are the signature source;
resumable finalization by a second PR changes only the approval-envelope.
Allowed merger logins are a separate explicit allowlist with an empty default;
`REVIEW_LOGIN` from §I12 removed as a second, incompatible semantics (§I12, §7).

Revision of the same day (inventory of all approval-mechanism claims + owner decision):
paragraph 7 of §I12 rewritten — the prohibition is now about **two live claims**,
not about a new candidate over a node in `approval_pending`. The previous edition
locked three states simultaneously (merge by wrong account, changed node bytes,
moved upstream), promising nearby a recovery it itself forbade. The terminal claim
status `invalidated` with reason introduced; into `invalidated` goes only a
**positively established semantic fact**, while any collapsed outcome (`None`,
`False`, `rc != 0`, network) leaves the claim live — with a ban on heuristics
and a requirement for a typed result or acknowledged branch unreachability until #177.

Revision of the same day (review blocker, owner decision): the signature proves
**the account and the forge-event**, not the physical presence of a human.
`approved_by` — the account that the forge attributed the candidate-PR merge to,
`approved_at` — the time of that event; the allowlist renamed to
**`authorized_approver_accounts`** with empty default; "candidate-PR is merged
by a human" remained a **normative process rule**, compliance with which the
mechanism does not prove if the agent has access to an authorized account;
assertions about "the only observable agent/human distinguisher" and "guarantor
of the human act" **removed** as incorrect (§7 — quote was not checked in full).
Two-phase nature doesn't lose meaning: it ties the approval payload to a durable
forge-event, not to a self-description of the local process, and the appearance of
an account inaccessible to the agent runtime will strengthen the trust model without
changing the artifact format.

Revision of the same day (closing-round blocker): **claim number** `A` added to
branch names — without it, recovery after `invalidated` arrived at the name of the
buried claim and was buried on its own merge facts, i.e., a loop without exit. Along
with it, PR adoption in the crash window was reconsidered: it is legal only when
head matches the recorded `head_sha`, and `head_sha` itself was added to the claim
content (the §I12 prohibition relied on it, but the list didn't name it). Third
consecutive blocker about names, all from the same root — identity was derived
from the name, not from the recorded fact (§7).

The same round closed three findings: **wave number** entered candidate- and
finalize-branch names, and PR identification by branch name is prohibited —
identity comes only from what was recorded (`pr`, `head_sha`, expected artifact),
as in §I1; **the sixth deadlock** — a new claim over an upstream durably invalidates
live claims below before publishing its own candidate, and the `stale` cascade now
also captures `approval_pending`; **holding approval-PRs from agent merge** described
in two layers (fail-closed of the merging circuit by branch and label + post-facto
check of `mergedBy`), with the merge policy in the repo-owner named as a requirement
for the neighboring repo, not an obligation of this contract. §7 received the owner's
rule about reachability and completion of prohibited states.

Revision 2026-09-11 (found by cover implementation, owner decision):
**`version` excluded from canonicalization §I2, `status` retained.** The previous
edition did not exclude either and justified this by saying "both sides of the comparison
are computed on the STAMPED tree, where the transition has already occurred". The
justification died along with the stamp: values come from base as `--approve-node`
recorded them, and it increments `version` on each re-approval. The consequence
was reproduced: re-approval without changing bodies shifted `content_anchor`, and
§I5 stopped giving a traceless no-op where re-approval is standard —
recovery after `invalidated`, different merger, different `mergedAt`.
(Migration debt does NOT apply here: clearing it writes `approved_content_hash`
to the node, which canonicalization does not cut — records from that era
are correct for a different reason, through `unavailable`.) `status`
was kept not "because it's harmless", but because it carries work: §I5 stands
before the gate, and rolling a node back to debt must move the value, otherwise
the no-op would hide an unpassed gate. After completed re-approval the status
is again `approved`, and with unchanged content the anchor converges;
canonicalization is **versioned** (v1/v2): values of two eras are incomparable,
and declaring them equal or unequal is equally forbidden — comparison gives
`comparison: unavailable` once per record.

Revision 2026-09-10 (contradiction within the approved contract, found during
§I12 implementation, owner decision): **wave redefined as one incomplete pass
of active DAG approval**, not as the lifetime of a single claim. The previous
edition said "a wave lives while there is an unclosed step in it" and was read as
"while there is a live claim" — but there is no live claim between levels by
construction (dependent levels in one candidate-PR are forbidden, upstream readiness
is checked via `base`). Under that reading `W` would grow across levels, `K` would
never grow, `A` would never grow at all, and the section "`A` distinguishes attempts
within a step" would be false along with `A` itself. Now: `W` is created at the
start of a pass, carries **intent** (the recorded active DAG composition and its
fingerprint) and lives until one of **two closed outcomes**; the interval between
levels does not close the wave; the wave status is durable, not derived.

Exactly two outcomes (owner decision, same revision clarification): **`completed`**
— the recorded DAG is fully honestly approved, **by the same predicate as the
delivery gate**; **`obsolete`** — it is positively established that the current
composition of the active DAG differs from the one recorded in intent, preserving
**both** compositions and the reason. An unestablishable composition leaves the
wave **live** with `UNAVAILABLE` — the same rule as the claim: only a positively
established fact leads to a terminal outcome. Terminality of **all** claims of a
wave does not close the wave — recovery stays within the previous `W`/`K` and
grows `A`. An explicit wave-folding operation is not introduced: it would be
manual ledger editing (§I4).

Revision of the same day (review blocker, owner decision): **`completed` writes
the successful delivery gate — as a ledger effect.** The previous edition named the
predicate and didn't name the writer, but in the prescribed order of work
**the last `--approve-node` does not exist**: after the final-level finalize-PR
merges, the operator moves to delivery, and no one notices the predicate converging.
The wave never closed, and the next pass inherited the previous `W` — meaning
`W` stopped meaning "one pass", which was the whole point of the revision. This
does not return the right to approve to delivery, and the boundary is named
directly: the gate **reads** the current DAG and the common four-condition predicate,
the wave status does **not participate** in the admission decision, and the
`completed` record is a fixation of an already-established fact. It is performed
**idempotently and before** the branch, commit and PR; not saved — delivery
refuses **without external effects** (the same principle as §I10). The formulation
"closing the wave is not a condition of delivery" clarified: it is not a **proof**
of approval and is not read by the gate, but a successful gate must record the fact.

Revision of the same day (owner response to review finding): reconciliation after
a converged gate writes **both** wave fate outcomes, not just `completed`.
A positively diverged intent gives `obsolete` — otherwise an established negative
fact would be discarded exactly when it's negative. The order declared
**normative** in four steps: gate on current DAG → not converged, refusal **without
records** → converged, **reconcile** open wave (`completed` /
`obsolete` / nothing) → only after durable-record do delivery-effects begin.
Terminology fixed separately: **intent match is not part of the approval-gate**,
this is a bookkeeping reconciliation of an already-passed gate. Hence the RC
reading rule: `obsolete` describes **the previous pass**, RC — the outcome of
**the current call**. The objection "refusal creates no effects" was resolved not
by concession but by order: the record lives in step 3, i.e., only on the success path.

The same round returned `obsolete` to §I12: the own comparison
(`current DAG` ↔ `wave.intent.dag`) and §I8 share only the **composition
calculator** — §I8 answers the question about the previous delivery and doesn't
answer at all on a new workstream. `--approve-node` after `obsolete` may start
a new `W` with the same call.

The same revision (owner decision): **the merger's identity is checked exactly once**
— when establishing the fact of the candidate merge. The decision is recorded durably
along with `merged_by`, `merged_at`, the merge identity and the **authorization policy
fingerprint**; on resumption `authorized_approver_accounts` is not re-applied, and
its change affects only not-yet-classified merges. The fingerprint is an
**equality marker** for audit, not cryptographic proof; the form (canonical hash
of a sorted list, format `v1:<sha1>`) is left to implementation, the variable
name is stored nearby. Phase 3 checks **the integrity of the recorded decision**,
not re-authorizes the past by new configuration: otherwise a configuration
change would retroactively destroy an already-occurred act. The argument — a mirror
of the one by which the termination reason is written durably, not derived: there
the list change would **revive** a buried claim, here it would **bury** a passed one (§I4, §I12).

The same analysis closed three §I12 details: the `stale` cascade is **recursive**
(a status change changes the file, and the file enters the next level's pin —
a single-level cascade would itself create an illegal state one level below);
approval is delivered by PR (in that day's edition — an accumulating branch with
a draft-PR; a blocking-review revision made the candidate-PR a regular one, because
merge is the act, and a draft cannot be merged), and calls to the same step read
the head of its branch, while upstream readiness is checked via `base`; the
correction-PR provenance is removed from the mechanism, but **not cleaned from
old ledger records** — they are a legitimate historical state.

### I1. New branch from fresh base

Re-publishing creates a **new** delivery branch from a freshly pulled `base_ref`
and does not reuse the previous delivery branch. Reason (live rounds 3–5 of PR
devtools#161): `ensure_branch` on an existing branch rolls the tree back to its
contents, and the spec is rendered from a stale bundle.

Name: `spec/<ws-id>-tasks-v<N>`, where `N` is the sequential re-publishing number
(first → `v2`). `N` is derived from the delivery history in the ledger (see I4),
not from existing branches: a branch may have been deleted after merge.

### I2. Two identities: artifact anchor and `content_anchor`

Re-publishing asks two **different** questions, and one value cannot answer both:

- "are the delivered bytes identical" — a question about the **artifact**: are these
  the same bytes that went into the PR, is the same commit in the branch, does
  reconciliation converge;
- "did the **upstream** content change" — a question about the input: is there
  anything to re-publish at all.

Therefore there are two identities, each with its own name and its own question.

**Artifact anchor** (`prospective_anchor` in the intention, `anchor` in the
completed revision) — blob hash of the terminal node of the active DAG **in
the synchronized base**, exact, byte-for-byte. No delivery of the bundle changes it
(§I7), so exactly these bytes go into the pin of the delivered spec and exactly
they lie in base after the PR merge; an anchor computed in any other state of the
tree would not match base, and the gate would become fail-open. The artifact anchor
serves the intention, the check of the actual anchor blob against the recorded one
(further in this §I2) and revision reconciliation (§I3) — and only them.

**It is no longer prospective, and there is no shadow copy under it.** The shadow
copy existed exactly because the stamp was an effect: one had to compare
POST-stamp bytes, but writing them to disk before delivery was impossible. No
delivery now has the right to approve (§I12), meaning post-stamp bytes don't exist
at all — the terminal node in base is already final, and the value is simply **read**.
The name `prospective_anchor` in the ledger is historical: the value remained the
same — the expected anchor blob against which the actual one is checked; renaming
a durable field would break resumption of previously recorded intentions.

What remains from the requirement "computed BEFORE effects" is not tracelessness
(there's nothing to protect here anymore: reading a file was never an effect), but
**pinning**: the value must be placed in the intention before the branch, commit,
push and PR, because reconciliation §I3 and the check "actual anchor blob equals
recorded" rely on it. Hence also the irremovable requirement for step 1 of the
order: base must be synchronized BEFORE reading — otherwise the blob of a foreign
tree state will be pinned.

The artifact anchor doesn't answer "did the upstream change" for **two** independent
reasons, and both survive the revocation of the stamp.

First: the signature (`approved_by`/`approved_at`) lies INSIDE the compared bytes.
Two nodes with literally identical bodies and identical pins but different signatures
give different artifact anchors — but the question "did the content change" has no
right to depend on who signed and when. This was historically observed on live data
(PR #165): the re-publishing signature was taken from the correction-PR, equality
was never achieved, and each `--supersede` would produce `v3`, `v4`, … without a
single upstream change.

Second: the artifact anchor is a blob of ONE node, while §I5 asks about the **entire**
active DAG. The terminal node pins only its transitive closure, and a change in a node
outside the closure wouldn't appear in its blob at all. This reason has no relation to
the signature, so the values don't merge into one under any change in signature rules
(see §I5, "Why there are still two values").

**`content_anchor`** — the canonical hash of the active DAG, from which the
**signature has been excluded**. Signature-free must be not just the representation
of the node itself: its `upstream_hashes` in the canonical representation are
recomputed from equally canonical, signature-free representations of upstream nodes.
Otherwise the signature leaks cascadingly through pins, and `content_anchor` again
answers the question about the signature rather than the upstream. **Only `content_anchor`
is used in §I5.**

Canonicalization must satisfy two requirements, and both are mandatory:

1. the result does not depend **on any** signature value in any node of the DAG —
   neither directly nor through pins;
2. the procedure is the same at the moment of recording `content_anchor` in the ledger
   and at the moment of comparing against it — otherwise the same input will give
   different hashes, and §I5 will again never fire.

From (2): changing the canonicalization procedure makes old records
incomparable — they go through the compatibility case §6, not compared by the
new rule retroactively.

**Canonicalization definition.** This is part of the contract, not an implementation detail:

- **node representation** — the text of its file, from whose frontmatter
  `approved_by`/`approved_at` are removed, and `upstream_hashes` replaced by
  **canonical** blobs of upstream nodes, i.e., `blob_sha1` of their own signature-free
  representations, computed by this same rule recursively (the DAG traversal is
  topological, so by the time a node is processed, its upstreams are already computed).
  The second point is not decoration: a real pin is computed from the bytes of the
  upstream file WITH the signature, and without recalculation, a signature change
  of one node would cascadingly change the pins of everyone who pins it — the signature
  would leak into "content" exactly where §I5 is obliged not to see it;
- **DAG hash — a manifest over ALL nodes**, not a blob of the terminal: `blob_sha1`
  of lines of the form "`<node-id> <canonical blob>`", one line per node in DAG order.
  The terminal node pins only its transitive closure, and a node outside the closure
  would not enter the hash, but "hash of the active DAG" must cover the entire active
  DAG. Today the closure is complete in all four `_dag_for` variants — but this is a
  property of **data**, not of the definition, and the contract cannot rely on it;
- **`version` IS CUT, `status` — IS NOT** (owner decision 2026-09-11).
  The keys are of different nature, and confusing them is not allowed:

  - `version` — a generation counter of the approval-PROCESS, not a change
    to the content upstream. Re-approval of the same bodies and the same
    canonical upstream must not by itself create a new tasks-revision, but it did
    before this change: re-approval increments `version` by one (§I12, phase 1),
    and §I5 would diverge with unchanged content.

    **Migration debt does NOT apply here** (clarification from review #191;
    the first edition of this line was wrong). Re-approval of a debt node
    writes `approved_content_hash` to it, and its canonicalization does NOT
    cut it — the value changes, and §I5 honestly sees the change. Records
    from that era anyway go to `unavailable` (canonicalization is versioned
    below), so their behavior is correct for a DIFFERENT reason. The change
    is needed for workstreams already living on v2: there re-approval of
    the same bodies is routine (recovery after `invalidated`, different merger),
    and a revision for no reason would be pointless.

    The exception applies **only to `content_anchor`**. In the artifact anchor
    (§I2) `version` is preserved exactly — that blob is exactly the bytes of
    the node as they are; in the candidate-claim snapshot and §I12 checks it
    is also exact and grows exactly on the phase 1 transition. This is the
    same fork of two identities as all of §I2, and collapsing it is not
    allowed: one value answers "did the content change", the other — "are
    these the same bytes";
  - `status` is kept, and not because "it matches itself", but because
    **it carries work**: it affects delivery admissibility, and the transition
    `approved → draft|stale|approval_pending` MUST change `content_anchor`.
    §I5 stands BEFORE the gate (§I2, steps 4–5), and if we cut `status` —
    a traceless no-op would hide a real debt instead of letting the gate refuse.
    After completed re-approval the status is again `approved`, and with unchanged
    content the anchor converges;
- **the representation is taken from the same state of the bundle as the artifact
  anchor — from the synchronized base, as it is.** No shadow copy, no prospective
  stamp, no signature placeholder: all three existed only to compute the value from
  bytes that don't yet exist on disk. No delivery has the right to approve (§I12),
  so the bundle bytes at the time of delivery are final, and both values are read
  from the same place.

  Requirement (2) is satisfied, and satisfied **through base**: both sides of the
  comparison describe the same bundle bytes in base — the recorded one computed them
  before its PR merge, the comparing one reads them after.

**Canonicalization is versioned: v1 and v2.** The 2026-09-11 revision changed the
procedure (`version` moved to excluded), meaning values of two eras are **incomparable**
— and this is not the same as "content differs". Comparing them as equal is not allowed,
as contentually different — also not: neither assertion is established, and pretending
we compared something is forbidden by the same rule by which a collapsed outcome
does not open the door (§I12).

- records **without a canonicalization version mark** — these are **v1 ALWAYS**.
  Absence of a mark reads as v1, not "the mark was forgotten": fail-closed, because
  any other reading declares incomparable as comparable;
- new records carry **v2**;
- comparing v1 against v2 gives `comparison: unavailable` — the same outcome as a
  record without `content_anchor` at all (§6). Re-publishing goes the usual path and
  records v2;
- `unavailable` here is **one-time per RECORD, not per run**: the next delivery places
  v2, and further comparison is normal. Repeating a failed delivery doesn't make it
  perpetually `unavailable` — the value is not re-compared while the previous record
  stays v1, and it stops being v1 exactly when the delivery reached the record.

The mark must be **part of the value itself**, not a neighboring field: a field can be
forgotten to record, and then absence of the mark would be indistinguishable from
absence of the rule. A value like `v2:<hash>` is self-describing — everything that
doesn't carry the prefix is v1 by construction.

**Legacy workstream after the cutover: RC 0 is no longer promised** (owner
decision 2026-09-11). The complete rule:

- `content_anchor` without a v2 mark gives `comparison: unavailable`;
- comparing it with v2 **is not allowed either as equal or as changed**;
- therefore §I5 does not fire, and the path goes **to the §I12 gate**. If the active DAG
  carries `draft`/`stale`/`approval_pending`, absent `approved_content_hash`
  or other debt — **RC ≠ 0, without branch, revision and PR**; diagnostics lists
  the debt nodes and the approval procedure;
- **automatically writing `approved_content_hash` is forbidden.** This would be
  retroactive legalization of bytes without an approval event: a value asserting
  "these bytes are approved" would appear where no approval of these bytes occurred.
  The only path to `approved` is `--approve-node` and human merge of candidate-PR
  (§I12), and for legacy the path is exactly the same;
- after full DAG approval, a re-run performs a **one-time delivery** with
  `comparison: unavailable` and records a v2 baseline. Subsequent runs without
  upstream changes get a again **provable** traceless no-op;
- **diagnostics must name the unestablished as unestablished.** In no branch may the
  refusal or explanation text say "the upstream changed" — no one established this.
  The correct fact: **"comparison with the old canonicalization is not establishable"**.
  This is the same rule by which `UNAVAILABLE` does not terminate a claim (§I12)
  and a collapsed outcome doesn't open the door: substituting unestablished for
  established is equally forbidden in all three places, and especially here, where
  the incorrect formulation sounds plausible — after all, re-publishing will indeed
  follow.

**Why not "restore and compare".** The separate legacy-PR is sometimes still
available, and in theory one could restore the prospectively stamped tree from that
delivery. The contract **cannot** build a general invariant on this: there is no
single provable path for all legacy — some records were computed on trees that do
not exist in the repository history in any commit (the stamp was placed before merge
and in that form never landed in base), some branches were deleted, some bases moved.
Verification on live data confirmed this as a class, not an individual case: the
recorded value is not reproducible by the old canonicalization form, by the new one,
on the base at the time of recording, or on any commit of the bundle history. An invariant
that holds only where the branch happened to be preserved is not an invariant.

**Computation order.** Both values are computed before any delivery-effect
(branch, commit, push, PR, ledger record), but **after the mandatory synchronization
of a clean base**. Git checkout is permissible and necessary here — it is not a
delivery-effect; tracelessness (§I5) refers to `run.json`, not to the working tree.

1. `checkout_and_pull(base_ref)` — synchronize clean base (the tree switches,
   that is expected; the dirty-guard must pass BEFORE it);
2. revision reconciliation (§I3) and active DAG composition check (§I8): both
   go by ledger and git facts, they don't need a signature;
3. `content_anchor` of the active DAG — signature-free, see above;
4. **§I5**: `content_anchor` equals the one recorded for the last completed delivery
   → successful traceless no-op, exit; the ledger is not written at all;
5. only if the upstream changed — **approval gate** (§I12): each node of the active
   DAG must be **honestly approved** per all four predicate conditions (status
   `approved`, non-empty signature, converging upstream-pins and converging
   `approved_content_hash` — all in this same base). Any one `draft`, `stale`
   or `approval_pending`, `approved` with diverged pins or `approved` with diverged
   or absent self-hash (migration debt) — fail-closed, before branch, ledger and any
   delivery-effect. The gate is common for **any** delivery, including the first one
   (§I12), and it only **checks**: none of them have the right to approve (§I7). For
   re-publishing it stands here, after §I5, — see §I5 on order.

   **Gate converged → here also reconcile the open wave** (§I12, three outcomes
   there: `completed` on matching intent, `obsolete` on positively diverged,
   nothing — if there is no live wave or its fate is already recorded). This is
   **bookkeeping reconciliation of an already-converged gate, not part of it**:
   the gate itself reads only the current DAG and the predicate, and the wave status
   does **not participate** in this step's decision at all. The record is **idempotent**
   and performed **before** the branch, commit, PR and revision record (steps 6–7),
   for the same reason §I10 writes the intention before the single network effect.
   Not saved — delivery **refuses without external effects**, and repeat goes through
   steps 1–5 again. Gate **not** converged — no reconciliation occurs and nothing
   is written: it lives only on the success path;
6. `prospective_anchor = blob_sha1(<terminal node of active DAG in base>)` —
   reading, not computation: delivery doesn't change the bundle, meaning the anchor
   bytes it works with are exactly those already lying in the synchronized base;
7. delivery; commit carries **only** the tasks-spec (no bundle files in it);
   render transfers execution state from the delivered spec in base (§I11) —
   this doesn't affect the values of steps 3 and 6, they are computed from the bundle.

This particular order is not a matter of taste. The edition before 2026-09-10 allowed
correction-PR provenance here ("without it the prospective stamp cannot be computed")
and produced a chicken-and-egg: to compute the anchor, a signature is needed; to
understand whether delivery is needed at all, an anchor is needed. Additionally,
provenance was self-confirming: the search went to the last commit that changed the
anchor file, and after delivery that is the stamp-commit of **our own** previous
tasks-PR — re-publishing was accepting its own previous delivery as the correction.

Both halves of the defect were closed separately, and both turned out to be needed —
but both are now downstream of a stronger rule. **The order** remains: §I5 is answered
by `content_anchor`, which needs no signature, and the traceless no-op occurs before
any **delivery-effect** (network calls on this path exist — base synchronization and
§I3 reconciliation, see §I5). **No network provenance resolution remains** (§I7):
re-publishing doesn't take a signature from any PR, because it doesn't sign — the
signature source became the merge of the candidate-PR node by an authorized account
(§I12). There's nothing to self-confirm; the lesson is preserved in §7 as a rule for
future contracts, not as a live check.

The ledger records **both** values: `content_anchor` — so the next run can answer §I5;
the artifact `anchor` — so reconciliation can answer §I3. One does not replace the other.

The order above is spelled out for re-publishing, but the **definitions** of both
values are common: the first delivery records them by the same rule and from the same
synchronized base, only instead of steps 2–4 it has its own reconciliation by the
branch `spec/<ws-id>-tasks` (`deliver_for_run`), and the §I12 gate for it is the
first check that can refuse. Reconciliation accepting a delivery this call did not
make still reads both values from the head-commit of its PR, not recomputing from
the current base: for an earlier delivery the upstream may have moved ahead of what
was delivered, and recomputation would falsely assert "the upstream didn't change".

The actual anchor blob is read later, inside delivery — between commit and push —
and must match the one recorded in the intention. The previous reason for divergence
("the actual stamp differed from the prospective") is **impossible** after the stamp
revocation: delivery doesn't touch the bundle, and both values are read from the same
tree. The check didn't become a tautology from this — it catches a **shift of input
between the check and the commit**, and that is not the same event:

- `base_ref` pulled anew or tree switched between steps 1 and 7;
- working tree dirty — by operator edit or a neighboring process;
- bundle node re-approved by a parallel run, and its blob moved after the
  §I12 gate said "approved".

All three leave the delivery with a pin on bytes no longer in the tree, and after
the §I12 gate only this check observes them. It observes — **within the bounds of
the terminal node blob**: only it is checked, and a change to a node outside the
transitive closure of the terminal doesn't enter this blob by construction — the
check is blind to it regardless of when it's performed. Such a change is caught by §I8
(DAG composition check) and §I5 (`content_anchor` — a manifest over **all** DAG nodes);
that is exactly why §I5 holds a manifest, not a blob of one node. Today in workspace
bundles the closure is complete in all `_dag_for` variants, with no practical
consequences — but this is a property of **data**, not of the definition, and the
contract doesn't rely on it (the same argument is recorded above for the manifest).
So the gate and the blob check answer different questions and both are needed: the
first — "is approval presented", the second — "did the terminal node's bytes survive
to the commit".

### I3. Revision reconciliation: explicit transitions, identity over branch name

Branch name match is insufficient — the branch may have been left by another run.
A revision is reconciled by the pair "op state × PR state", and in each case
**identity** is checked (what exactly is checked — below).

| Revision state | PR by its branch | base | Action |
|---|---|---|---|
| `completed` | OPEN | — | return the existing PR; `v<N+1>` is NOT created |
| `completed` | OPEN, revision revoked by replacement (§I10) | — | PR return NOT performed: this PR is to be closed by the replacement step, control goes to the revoking revision |
| `completed` | MERGED | — | delivery occurred; re-publishing decided only by I5 |
| `started` | OPEN | `base_sha` matched | check identity → continue (commit/push) |
| `started` | OPEN | `base_sha` shifted | **fail-closed** (§I3-conflict, see below) |
| `started` | MERGED | — | check identity → complete op with this PR |
| `started` | no PR | `base_sha` matched | recovery by §I3.1 steps (commit/push may have partially occurred) |
| `started` | no PR | `base_sha` shifted | revision marked `abandoned`, next `N` opened |
| any | CLOSED-unmerged, no forward-reference to this PR | — | **fail-closed**: branch rejected by human |
| any | CLOSED-unmerged, there is a later revision with `replaces_revision: N` and `replaces_pr` = this PR | — | expected state (§I10): PR closed by replacement intentionally; reconciliation goes to the revoking revision |
| any | identity didn't converge | — | **fail-closed** |

**What identity checks.** Here and below the question is "are these the same bytes",
i.e., the **artifact** anchor (§I2); `content_anchor` does not participate in
reconciliation. "Paths + anchor pin" is insufficient: they don't determine the spec
content (the same artifact anchor gives different bytes with a different `generated_at`).
The intention (§I4) fixes the determining fields, and exactly they are checked:

- `expected_generated_at` — the generation stamp fixed at revision start (the render
  must use it, not the current time: otherwise a repeated run gives different bytes
  for the same input);
- `tasks_blob` — the expected blob-hash of the file `spec/<ws-id>-tasks.md`, as given
  by the deterministic render by the fixed fields — **including transfer of execution
  state** (§I11): its input, the delivered spec, is fixed by the same `base_sha`
  as all the rest of the render;
- `head_sha` — recorded **durably immediately after commit creation and before
  `push`**: otherwise a crash between commit and push leaves the revision without
  the single fact by which it can be identified in the remote branch.

**§I3.1. Commit and `head_sha` recording are not atomic** (owner note):
a crash between them leaves a commit in the tree with `head_sha: null`. Therefore
recovery of a `started` revision without PR breaks down by state, not "continues
from the PR creation step":

| `head_sha` | Fact in git | Action |
|---|---|---|
| `null` | no matching commit | create commit, durably record SHA, then push |
| `null` | there is a commit (local or remote) with expected `base_sha`-parent, tree and `tasks_blob` | **accept it**: durably record its SHA, then push |
| `null` | there is a commit but `base_sha`/tree/`tasks_blob` don't match | fail-closed: foreign commit in branch |
| recorded | no remote branch | push **exactly this SHA** (don't recreate commit) |
| recorded | remote head matched | continue from PR creation |
| recorded | remote head differs | fail-closed: branch was moved externally |

A "matching commit" is identified by three intention facts simultaneously: parent
equals `base_sha`, tree contains the spec with `tasks_blob`, and the spec file itself
carries `expected_generated_at`. A single fact match is insufficient.

Check: the head of the PR equals the recorded `head_sha`, and the spec file delivered
in it equals the recorded `tasks_blob`. Divergence of either — fail-closed: foreign
work may lie under the same branch name.

**The I3×I4 conflict is explicitly resolved** (owner note): for `started` + OPEN PR
+ shifted `base_sha` one **cannot** either continue the old PR (it was derived from
a different base), or silently open the next revision (two open PRs will remain, and
closing the old one later will fall under the eternal `CLOSED-unmerged` → fail-closed).
Rule: **fail-closed with operator resolution** — re-publishing refuses and names the
open PR; the operator closes/abandons it explicitly (`--abandon-revision <N>`,
which moves the revision to terminal `abandoned` and records the reason), after which
the next revision is opened. Terminal revision statuses: `completed` and `abandoned`
— and **only them**. There is no `superseded` status: transitioning an already
terminal record to another state would be log mutation (owner note). Instead, the
**new** revision carries the field `supersedes: <N>` — the link goes forward, old
records are untouched, and the reason for `abandoned` is preserved forever.
`CLOSED-unmerged` on a revision in `abandoned` status — expected state, not a failure.

**Revocation is read forward, not rewritten backward.** `CLOSED-unmerged` on a
revision whose delivery is `completed` — the second expected state: that's what a
PR closed by §I10 replacement looks like. Without this exception the line "any |
CLOSED-unmerged → fail-closed" would catch an intentionally closed PR and poison
the workstream forever — the exact deadlock that §I10 was introduced to exit. The
exception is identified **only** by a forward-reference: a closed-unmerged PR of
revision N is expected if and only if the ledger has a **later** revision with
`replaces_revision: N` and `replaces_pr` equal to that PR number. The reference
alone is sufficient — the status of the revoking revision doesn't matter: the
recorded replacement intention explains the closure regardless of whether that
revision completed. Hence the requirement for the revoking revision that itself
became `abandoned` (e.g., due to a base shift): the next revision opened to replace
it **must carry** `replaces_revision`, `replaces_pr` and `replacement_reason` —
the replacement is not done, the obligation remains, and losing the fields would
restore the trap. The only exception — a **merged** `replaces_pr`: there's nothing
to revoke then, the obligation discharges, and revision N is again considered a
delivery (see §I10, "Revoked PR merged while replacement is not complete").

The check must look at forward-references and **has no right** to mutate record N:
marking v3 "revoked" would mean rewriting the log of a completed operation — exactly
what §I4 forbids and what was already rejected for `abandoned` (there is no
`superseded` status for the same reason). Revision N remains literally as it was
recorded; a later record answers the question "why is its PR closed".

### I4. Completed op is not overwritten

`op_complete("tasks-deliver", …)` of the previous delivery **remains unchanged**.
Re-publishing adds a separate history record — a revision:

```
# v1, immutable
ops["tasks-deliver"]    = {status: completed, pr: 392,
                           anchor: <blob>, content_anchor: <canon>}
# re-publishing
ops["tasks-deliver-v2"] = {status: completed, pr: 4xx,
                           anchor: <blob'>, content_anchor: <canon'>}
```

A completed revision carries **both** §I2 identities: `anchor` — artifact,
for reconciliation; `content_anchor` — signature-free, for §I5 of the next
re-publishing.

The revision key form is `tasks-deliver-v<N>`, the same `N` as in the branch name (I1).
Hence the derivation of `N` for the next re-publishing: maximum existing plus one.
A failed re-publishing leaves its revision in `started` and doesn't touch previous ones —
the repeated run resumes it (write-ahead, as everywhere in the ledger).

**`op_start` fixes the intention completely.** Without this, after a crash or base
shift one cannot distinguish "the same supersede is resuming" from "a different one
is starting". Recorded:

```
ops["tasks-deliver-v2"] = {
  status:                "started",           # → completed | abandoned | superseded
  revision:              2,
  branch:                "spec/<ws-id>-tasks-v2",
  base_sha:              "<sha of base_ref at start>",
  prospective_anchor:    "<artifact blob, §I2>",
  content_anchor:        "<canonical signature-free DAG hash, §I2>",
  tasks_version:         <version the spec will get, §I6>,
  dag:                   ["00-charter.md", …],   # active DAG
  dag_source:            "previous_delivery" | "derived_from_spec" | "unavailable",  # §I8
  supersedes:            <M> | null,   # last MERGED delivery; forward link,
                                       # old records not mutated
  replaces_revision:     <N> | null,   # §I10: the unmerged proposal being revoked
  replaces_pr:           <number> | null,   #      and its PR
  replacement_reason:    "<revocation reason>" | null,   # §I10, mandatory on replacement
  expected_generated_at: "<generation stamp, §I3>",
  tasks_blob:            "<expected spec blob, §I3>",
  head_sha:              null   # filled durably immediately after commit, BEFORE push
}
```

**Replacement fields (§I10) are part of the intention, not an operation tail.** On
normal re-publishing all three are empty. On replacement they are recorded **together
with all other intention fields and before any network effect**: `replaces_pr` is
the fact by which §I3 distinguishes an intentionally closed PR from one rejected by
a human, and it must be recorded **before** that PR is closed, otherwise a crash
between closing and recording leaves the workstream in a state reconciliation must
interpret as fail-closed. `supersedes` on replacement points not to the revoked
revision but to the last **merged** delivery: the bytes of the revoked proposal are
not in base, and there's nothing to inherit from it. `replacement_reason` is mandatory
for the same reason as `--reason` with `--abandon-revision`: the reason for the
decision is stored forever, because the decision outlives both the session and the
operator's memory.

Resumption checks the intention against the fact. `base_sha` shifted (check at step
2 of §I2 order) or `prospective_anchor` recomputed differently (step 6; after the
stamp revocation this check doesn't require provenance and is available in the same
place as all others) — this is already a **different** re-publishing: if the old revision
has no open PR, it is marked `abandoned` and the next `N` is opened; if there is an
open PR — fail-closed until operator `--abandon-revision` (§I3). Silent continuation
under the same key is forbidden.

**Repeat is deterministic by intention, not by forge facts.** Everything that
determines the delivery bytes, the revision carries itself: `expected_generated_at`,
`tasks_version`, `branch`, `dag`. Fields `approval_pr` and `signed_nodes` are
**no longer in the intention** — they carried stamp provenance, and re-publishing
no longer has a stamp (§I7). With that also disappeared the class of divergences
for which `signed_nodes` was recorded durably: a changed forge response (commit
added to PR, file composition drifted) no longer affects delivery bytes in any way —
it doesn't touch the bundle.

The revision does not carry node statuses as a separate field and must not: they are
entirely determined by the base content, and base is fixed in the intention as `base_sha`
and checked on resumption. Base shifted — this is a different re-publishing (see above),
and the §I12 gate is recomputed along with everything else.

**Intentions recorded before 2026-09-10 are not resumable.** A revision in
`started` status carrying `signed_nodes`/`approval_pr` computed its
`prospective_anchor` from the **stamped** tree; to continue it means delivering
a stamp that the contract no longer permits, and not to continue means diverging
from the recorded anchor. Neither outcome works, so such a revision is fail-closed
with a procedure: `--abandon-revision <N> --reason "intention of the stamp era"`,
then normal `--supersede`. Completed (`completed`) records of that era are untouched
and read as before: their `anchor` and `content_anchor` answer the same questions
(§I2, §6), and the fields `approval_pr`/`signed_nodes` remain in them forever —
this is a record of how delivery worked in that era, not a violation of the new
rule (§I7). Cleaning them retroactively would be log mutation, which §I4 forbids
just as it does rewriting the status of a completed revision.

**The rule is broader than revisions.** The same prohibition covers §I12 records:
the terminal claim status with reason, the closed wave outcome (`completed`/`obsolete`)
and **the merger authorization decision** (`merged_by`, `merged_at`, merge identity
and the authorization policy fingerprint by which the decision was made). All three
are records of what occurred, not cache of computable values, and recomputing them
by today's configuration is the same log mutation, only performed by logic rather than
by hand. The argument in both directions is worked through in §I12: changing the
`authorized_approver_accounts` list retroactively has no right to either revive a
buried claim or bury a passed one.

### I5. Equal `content_anchor` → successful traceless no-op

**`content_anchor`** (§I2) is compared, not the artifact anchor. The direct reason:
§I5 asks about **upstream**, and `approved_by`/`approved_at` are approval metadata,
not upstream; additionally the artifact anchor covers one node, while the question
is about the entire active DAG (both reasons — §I2).

Historical caveat, so it's not read as current: before the stamp revocation, equality
of artifact anchors was **in principle** unachievable — the re-publishing signature
was certainly different from the previous delivery's signature, and §I5 by it would
never fire. Now, when delivery doesn't sign (§I7), equality is achievable, and §I5
by the artifact anchor "would fire" — just answering the wrong question and not for
the entire DAG. The error would change from loud to quiet; the value choice doesn't
change from this.

If the `content_anchor` of the active DAG **equals** the `content_anchor` of the
last completed delivery, re-publishing is not performed: the upstream didn't change,
there's nothing to re-publish. This is **success, not failure**: RC 0, message
"upstream didn't change — re-publishing not needed". Neither branch nor PR is created;
the ledger is not written at all — neither `started` nor a new revision. The promise
is exactly that and no wider: **no delivery-effects** — branch, commit, PR and
ledger record. Absence of network calls cannot be promised, and the previous edition
was wrong here: before §I5, by the §I2 order itself, go base synchronization
(step 1) and §I3 reconciliation, which queries forge facts (step 2).

**What "tracelessness" actually promises.** Not "the ledger is untouched at all",
but **the no-op doesn't add its own records**: neither `started`, nor a new revision,
nor any field in its own name. Records made by **§I3 reconciliation** in step 2 —
are a legitimate trace of another step: it durably transitions a found revision to
`abandoned` and does so **before** §I5 and regardless of whether it fires or not.
Attributing them to the no-op is incorrect: on the path where re-publishing
continues, they would have occurred exactly the same way.

Hence the verifiable formulation: snapshot of `run.json` before and after the call
matches byte-for-byte **on a workstream where reconciliation had nothing to do**;
where it did, the difference is limited to its own transitions. The previous edition
promised the first unconditionally and was wrong exactly in the case where
reconciliation found something — the same thing that devtools#171 describes
openly.

**§I5 stands BEFORE the §I12 gate, and this is a deliberate order** (confirmed
by owner separately when introducing `approved_content_hash`). Argument: the §I12
gate protects **delivery**, and where there will be no delivery, there's nothing to
protect; turning "I do nothing" into RC 1 means demanding human approval for an
operation that won't change a single byte anyway. Fail-open doesn't arise here by
construction — no branch, no PR, no record.

~~A workstream in whose active DAG there is a `draft`- or `stale`-node or a node
with migration debt (without self-hash, §I12), but the upstream hasn't changed
since the last delivery, completes with a traceless no-op, not a failure.~~ —
**the list is removed** (revision 2026-09-11, second cleanup): the struck-through
debts do NOT reach no-op, and this follows from canonicalization itself, not from
a separate decision. Which ones do — the block below, also the only place where
the composition is defined.

**What debts §I5 can hide at all — THE ONLY PLACE.** The composition of §I5 blind
spots is defined here and only here. All other places in the contract, docstrings
and tests **reference** this block and name classes by name ("class 1 — the cut",
"class 2 — the replaced"); paraphrasing the composition in their own words is
forbidden to them.

The prohibition is not stylistic, and it was taken from the code: the reason we
were obliged to consolidate two predicate calculators into `read_dag_state` was
exactly that they would diverge silently. A paraphrase is the same second calculator,
only in text, and it drifts the same way. The price has already been paid four times:
the same decision was cleaned up four times, and each time there were places
paraphrasing the previous edition — including places edited by the same patch. A class
name also **breaks noticeably**: a non-existent "class 3" is immediately visible,
but "the only class" looks meaningful at any number of classes.

The verification rule — by predicate, not by reading: the word "only" or a number
next to "debt" and "no-op" outside this block is a defect by construction.

The conclusion itself: §I5 is blind exactly to what canonicalization **cuts or
REPLACES** — there are no other zones, everything it takes from the file as-is moves
the value, and a shifted value doesn't reach the no-op.

The first edition of this conclusion (2026-09-11) said "cuts" and got one class
instead of two. The error is not in the enumeration, but in the criterion itself:
canonicalization does THREE different things with a field, not two — leaves it,
cuts it, and **replaces** it (`upstream_hashes` are replaced by canonical blobs
of upstreams, computed recursively). A replaced field doesn't enter the value just
as the cut one doesn't, and the difference is only in the way it's absent. Full
analysis of the error — at the end of this block.

By name:

- `draft`, `stale`, `approval_pending` — `status` is taken by canonicalization as-is,
  the node moves `content_anchor`, §I5 is silent, the call reaches the gate (see
  §4 table);
- diverged `approved_content_hash` — a value inside the canonical bytes, with the
  same outcome;
- **migration** debt (`approved` without `approved_content_hash`) — doesn't reach
  no-op for a DIFFERENT reason: for a workstream from that era the recorded
  `content_anchor` belongs to v1 canonicalization, comparison with v2 is not
  establishable, §I5 doesn't fire at all (block "Legacy workstream after cutover"
  below). Manually removing the field also changes the node bytes and therefore
  the value;
- **class 1 — the cut:** an `approved` node with empty or erased signature.
  `approved_by`/`approved_at` are cut by canonicalization, the value doesn't move,
  §I5 honestly answers "upstream didn't change" — and it's right, the upstream
  content is indeed unchanged. The debt is real though: "approved" without an
  approver is not passed by the contract (§I12);
- **class 2 — the replaced:** an `approved` node with diverged `upstream_hashes`.
  The recorded pin doesn't enter the canonical bytes at all — it is replaced by the
  canonical blob of the upstream — so the pin divergence is invisible to §I5.
  The gate meanwhile checks the recorded pin against the **raw** blob of the upstream
  file and sees the debt. Two procedures look at different values intentionally (§I2:
  one answers "did the content change", the other "are these the same bytes"), and
  the price of this fork is exactly this invisible class.

Two classes, not one, and they are **coupled**: erasing the signature of a non-terminal
node changes its RAW blob, and so diverges the pin of everyone who pins it. The same
input therefore usually produces both debts at once — signature at the upstream and
pins at the downstreams.
**Full analysis of the canonicalization-replaces error.** The error was methodological:
the criterion "cuts or replaces" was described as "cuts", despite the fact that the
contract already contained a detailed description of what `upstream_hashes` does —
namely, replacement. The correct conclusion was reachable from the existing text by
reading it, but was not reached. Post-mortem: the wrong criterion was drawn from an
example ("signature is cut"), not from an exhaustive review of canonicalization.
The rule that follows: when writing "the only" or "exclusively", read the full
definition, not just the motivating example; in this case the complete list
of canonicalization operations was three items in the previous paragraph.

The coupling analysis (why it usually produces both classes at once) is a consequence
of the definition and doesn't create a new class: both `approved_by`/`approved_at`
and `upstream_hashes` fall under the existing two classes. Coupling is worth knowing
to understand why fixing one debt often discovers another — but it's not a third
class: the two classes are still a complete partition of what canonicalization
can hide.

### I6. `tasks_version` monotonically increases across revisions

The spec version is **not reset** between revisions. `tasks_version` for `v2` = max of
all previous spec-versions in this workstream + 1. Reason: the spec file remains in
the same `spec/<ws-id>-tasks.md` path, and monotone growth lets any consumer see
that the file was updated, even without reading the ledger.

The rule is strictly monotone, not "max + 1 of the first delivery": if `v1` → version 3,
`v2` → version 4, regardless of how many re-publications there were in between.

### I7. Delivery does not sign

**Delivery signs nothing — neither for re-publishing nor for the first delivery.**
The previous edition here specified per-node provenance from the correction-PR; it was
revoked by the 2026-09-10 revision (see §3 for the full history). The rule is now
the opposite:

| Node status before delivery | Action at delivery |
|---|---|
| `approved` (all 4 conditions) | unchanged — delivery doesn't touch approval fields |
| `draft` / `stale` / `approval_pending` | gate §I12 refused before delivery — this state is unreachable at delivery |
| `approved`, pins diverged | gate §I12 refused — also unreachable |
| `approved`, `approved_content_hash` absent or diverged | gate §I12 refused — also unreachable |

The commit carries **only** the tasks-spec. Bundle files do not enter the commit —
neither as a stamp, nor as a copy, nor in any other form. The commit changes exactly
one file: `spec/<ws-id>-tasks.md`.

**Provenance of the correction-PR is removed from the mechanism** (revision
2026-09-09), but **not cleaned from old ledger records**: the fields
`approval_pr`/`signed_nodes` in completed revisions remain forever — this is a record
of how delivery worked in the stamp era. Rewriting them would be log mutation (§I4).

### I8. Active DAG composition: source hierarchy

The delivery must know **which nodes** constitute the active DAG to compute
`content_anchor`, record it in the intention, and place the terminal node in the pin.

Source priority:

1. **Last completed delivery** (`dag` field of the most recent `tasks-deliver*` op
   with `status: completed`). The most reliable source: it was written at the moment
   of the previous delivery and corresponds to the same `base_ref` at that moment.
   `dag_source: "previous_delivery"`.

2. **Derivation from the spec file in base.** If there was no previous delivery, the
   DAG is derived from the structure of `spec/` in base according to the same rules
   as the first delivery. `dag_source: "derived_from_spec"`.

3. **Unavailable** — if neither source gives a result. `dag_source: "unavailable"`.
   Re-publishing proceeds with `comparison: unavailable` and without checks of DAG
   composition stability; the reconciled wave (§I12) gets `dag_source: "unavailable"`
   in its `obsolete` outcome if applicable.

The `dag` field is part of the intention (§I4) and is recorded before any network effect.

### I9. Operator sees an open PR, not a command to merge

If an open delivery PR exists (from any active revision), `--supersede` and
`--replace-revision` without `--abandon-revision` do not create a second PR.
Instead they:

- return the number of the existing PR;
- explain what state it is in and what the operator must do (merge, close, or
  abandon via `--abandon-revision <N>`).

This is not a prohibition but a prompt: the bridge is designed so that at any time
there is at most one open delivery PR per workstream. The operator makes the decision
about the existing PR; the bridge executes the next step after that.

**Exception for finalize-PR:** `--approve-node <id>` on a node with an open
candidate-PR also returns that PR and waits for the human (§I12, paragraph 9).
The finalize-PR is also returned as-is if already open.

### I10. Replacement of an unmerged proposal

**Situation:** revision `v<N>` was started and a delivery PR `v<N>` was opened, but
the PR is defective (wrong bytes, wrong base, wrong generated_at). The PR is not merged.
The operator wants to open a new, corrected PR.

**Problem:** §I3 would return the existing PR (state `completed` + OPEN). And if it's
closed (`--abandon-revision <N>` → `CLOSED-unmerged`) — §I3's `CLOSED-unmerged`
catch blocks forever.

**Decision (§I10):** `--replace-revision <N> --reason <text>` command:

1. Gate §I12 (same as for `--supersede`): active DAG must be fully approved.
2. Write intention with `replaces_revision: <N>`, `replaces_pr: <PR number>`,
   `replacement_reason: <text>` — **durably, before any network effect**.
3. Close the old PR (§I3 now accepts `CLOSED-unmerged` by forward-reference).
4. Delete the old revision's branch.
5. Create a new PR `v<N+1>` with corrected bytes.

**The write-ahead order** (step 2 before step 3) is not incidental: a crash between
them must leave the workstream in a recoverable state. If intention was written but
PR not yet closed — the next run sees the forward-reference and closes the PR (step 3
is idempotent). If intention was not written — the old PR stays OPEN, and §I3
returns it as before.

**"Revoked PR merged while replacement is not complete":** if the old PR (`replaces_pr`)
was merged by a human while `v<N+1>` is in progress, the obligation discharges: revision
N is a valid delivery, `replaces_*` fields in `v<N+1>` are cleared (they're not transferred
to the next revision if any), and delivery is `--supersede` over N. This is an
intentional design choice: the human decided to merge the "defective" PR, and the
bridge accepts this decision.

**Idempotency:** repeating `--replace-revision <N>` after any crash point continues
the same `v<N+1>` from the ledger — it doesn't create `v<N+2>`.

### I11. Re-publishing preserves execution state

A re-published tasks-spec carries over the **execution state** from the delivered spec
in base:

- task statuses (`✅ DONE`, `TODO`, etc.);
- checklist item marks (`[x]`, `[ ]`).

Transfer rule — by **stable content blocks**:

- each task from the new render (after correction) is compared with the task from the
  delivered spec by its **state-free content** (task body without status mark and
  checklist states);
- if they match byte-for-byte (after normalization) — the new task carries over the
  status and checklist states from the old one;
- if they don't match — the new task comes clean (`TODO`, all `[ ]`);
- tasks that appeared in the new render but were absent in the old one — come clean;
- tasks that disappeared — are absent in the new render entirely, state goes with them.

**What "state-free content" means** for a task:
the text after removing the status prefix (`✅ DONE`, `TODO`, etc.) and replacing
all `[x]` with `[ ]` in checklist items. I.e., the structural template without
completion state.

This is a **deterministic transformation**: the render of the corrected bundle +
the delivered spec in base → the new tasks-spec with preserved states. The result
is part of the intention (§I4): `tasks_blob` is computed with transfer taken into account,
`expected_generated_at` is fixed for reproducibility.

**What specifically is NOT transferred:** `generated_at`, `tasks_version`, the actual
content of tasks (body text, checklist items) — they come from the new render. Only
completion state is transferred, not history.

### I12. Bundle node approval is a human act

**Preamble (not a rule, historical context).** This invariant is the result of five
revision rounds of the same question. The core insight: an agent operating under the
main account cannot be distinguished by the active login from the human account holder.
Therefore any mechanism that builds a signature on the active login is not a proof of
human presence. §I12 builds the signature on a forge-event (merge) attributed to a
specific account. This is weaker than "the human was at the keyboard", but it's
provable from forge facts, while "active login" wasn't provable in this workspace
at all.

**Two-phase approval scheme.**

**Phase 1 (proposal):** `--approve-node <id>` prepares the proposal.

1. **Topological readiness check**: every direct upstream of node `<id>` must be
   honestly approved (all 4 conditions). Fail-closed with the upstream list and
   traversal order if not.
2. **Active wave check**: if there is an open wave `W` with a live claim at the same
   level `K`, the call refuses and returns the existing candidate-PR. The wave intent
   must be checked for compatibility; if the DAG composition changed since wave `W`
   started, `--approve-node` after `obsolete` starts a new `W`.
3. **Termination of live claims below**: before creating the candidate for upstream U,
   all live claims below U in the DAG are durably invalidated: their PRs are closed,
   branches decommissioned, the reason links them to claim U. Only after this is the
   candidate U created.
4. **Increment `version`** in the node file on the branch: +1 from the value in base.
   This is the single diff of the candidate-PR (plus the approval-envelope in finalize).
5. **Record the intention** (`candidate_pr`, `head_sha`, expected content hash
   `approved_content_hash` — hash of the canonical own part of the node after
   incrementing `version`, computed at this moment) **durably, before `push`**.
6. **Create candidate-PR** with title containing node-id, `human-merge-required` label.
7. Return PR number and instructions to merge by an authorized account from
   `authorized_approver_accounts`.

**What the candidate-PR diff carries:** one line `version: N+1`. The subject of
approval is presented by the PR body (node, its self-hash, its pins), not by the diff.

**Phase 2 (establishing the merge fact):** triggered by resumption (`--approve-node`
or delivery).

8. Query: is the candidate-PR merged?
   - Not yet → return PR number, wait.
   - Yes → establish the merge fact: `merged_by`, `merged_at` (from forge response),
     merge identity (`pr`, `head_sha`), `policy_fp` (fingerprint of the current
     `authorized_approver_accounts` list). Record all of this **durably before phase 3**.
   - `UNAVAILABLE`/network error → claim stays live, fact not established, no
     `invalidated`, retry on next run.

9. **Authorization check**: is `merged_by` in `authorized_approver_accounts`?
   - Yes → positive decision recorded durably.
   - No (including `ai-prosto`) → negative decision recorded durably; claim →
     terminal `invalidated` with reason; node stays in `approval_pending`; refusal
     **names the transition** — repeat call opens a new candidate, and merge by an
     authorized account gives the correct signature. Subsequent addition of this
     account to the list **does not revive** the claim.
   - Empty `authorized_approver_accounts` → fail-closed on any merge (see the
     separate case in §4 table).

**Phase 3 (finalization):** after positive authorization decision.

10. **Integrity check of the recorded decision**: does the recorded merge (`pr`,
    `head_sha`, `merged_by`) match the forge facts? If not — fail-closed `invalidated`
    with both values and transition. This is not re-authorization: it checks that the
    record was written about this merge, not about a different one.
11. **Self-hash check**: recompute `approved_content_hash` from the actual node body
    in base. Must match the recorded one. If it diverged (body was edited after
    candidate merge) — fail-closed `invalidated`; new candidate will present the
    updated bytes for approval.
12. **Upstream pin check**: `upstream_hashes` in the node must match the raw blobs
    of upstream files in base. If diverged — fail-closed: re-pinning under a saved
    signature is not allowed; the procedure is to first approve the changed upstream,
    whose cascade will declare the debt to this node.
13. **Write approval-envelope** (finalize-PR): only `approved_by`, `approved_at`,
    signature fields; no body, pins, `version`, `approved_content_hash`. After merge of
    this PR the self-hash of the canonical projection converges with what the human saw
    in the candidate-PR.
14. **Transition to `approved`**: after finalize-PR merge, record durably.

**Stale cascade (recursive).** When a node transitions to `approved`, its `approved_at`
changes, which changes the raw blob, which changes the pin of every downstream that
pins this node. All such downstream nodes must be marked `stale` recursively.
This cascade is initiated:
- by transition to `approved` (new approval-envelope landed in base);
- by transition to any state that changes the raw blob (edit of body, frontmatter
  changes other than approval fields).

The cascade is **recursive**: if A→B→C and A becomes `approved`, B gets `stale`,
and B becoming `stale` changes B's raw blob, so C also needs `stale`.

**Cascade also captures `approval_pending`**: a node in `approval_pending` whose
upstream moved must be invalidated — otherwise the candidate represents bytes
that are no longer current.

**Wave lifecycle.**

A **wave** `W` is one complete pass of active DAG approval. It starts at the first
`--approve-node` call that opens a new approval pass and ends at one of two terminal
outcomes:

- **`completed`**: the recorded DAG (wave intent) is fully honestly approved by the
  four-condition predicate — written as a ledger effect by the successful delivery gate.
- **`obsolete`**: it is positively established that the current active DAG composition
  differs from the one in wave intent — written at the same delivery gate, on the
  `obsolete` path.

Wave `W` carries **intent**: `dag` (list of node-ids in the recorded active DAG at
the time the wave started) and `dag_fp` (fingerprint of this list). The intent is
recorded durably at the first `--approve-node` of the wave.

**Wave does not close between levels.** The interval between approving level K and
starting level K+1 does not close the wave. `W` is monotonically increasing; `K`
is the level within the DAG (topological depth from the root); `A` is the claim
attempt number within the wave step (K, W).

**Claim lifecycle within a wave.**

Each `--approve-node <id>` call that creates a candidate-PR opens a **claim**. A claim
is identified by `(W, K, A)` — wave number, level number, attempt number. The attempt
number `A` distinguishes recovery calls within the same `(W, K)` step:

| Event | Claim transition |
|---|---|
| Candidate-PR merged by authorized account | → `completed` (after finalization) |
| Candidate-PR merged by unauthorized account | → `invalidated` (phase 2) |
| Candidate-PR closed without merge | → `abandoned` |
| `--approve-node` on a node with `invalidated` claim in the same wave/level | Opens claim `(W, K, A+1)` with a new branch |
| Upstream moved after candidate creation | → `invalidated` (phase 3, step 11 or 12 failure) |
| Body edited after candidate merge but before finalize | → `invalidated` (phase 3, step 11 failure) |

**Prohibition: at most one live claim per node.** "Live" = not in a terminal status
(`invalidated` / `abandoned` / `completed` after finalization). Two live claims for
the same node simultaneously — fail-closed.

**Invalidation of downstream claims.** A new claim over upstream U durably invalidates
all live claims below U before creating the U candidate:
- their PRs are closed;
- branches are decommissioned (branch deletion failure is non-blocking — unique name
  means the old branch doesn't interfere);
- the reason in each invalidated claim links it to claim U.

This is a **pre-condition** for opening the U candidate, not a post-effect. The order
matters: a crash between invalidation and candidate creation leaves the downstream
claims invalidated (recoverable by new `--approve-node`) but U claim not created
(next call restarts from invalidation). No window exists where both live claims coexist.

**`authorized_approver_accounts`** — an explicit allowlist of accounts authorized to
merge candidate-PRs. Empty by default (fail-closed on any merge). Configured as a
run parameter. The fingerprint of the list at the moment of establishing the merge
fact is recorded in the claim for audit purposes. Changing the list between runs
does not affect already-decided claims (§I4).

**The merge policy in the repo-owner is a normative requirement for the neighboring
repo**, not an obligation of this contract. This contract ensures: fail-closed of the
merging circuit by branch name + label, and post-facto check of `mergedBy`. The policy
itself (requiring human merge of candidate-PRs) is delivered to the target repo via
issue-request (ADR-ECO-006).

**Migration debt.** Nodes with `approved` status but without `approved_content_hash`
(approved before 2026-09-10) carry migration debt. The delivery gate is fail-closed
on them. Resolution: topological re-approval of all such nodes via `--approve-node`.
Previous boundary "already approved bundles don't need re-approval" is revoked: without
self-hash the node's own bytes are unverifiable, and the gate cannot accept them.

**Wave claim from §I12.w (added 2026-09-22).**

The wave claim covers the **source branch bytes** at the moment of wave start. The claim:

- records `source_sha` — the head SHA of the branch at the moment the wave started;
- on each `--approve-node` call within the wave, verifies that the current source branch
  head matches `source_sha`;
- if diverged — fail-closed with both SHA values; the wave is not automatically obsoleted,
  but `--approve-node` refuses until the branch catches up or a new wave is started.

The `source_sha` check is **in addition to** the per-node checks of §I12 phases 2 and 3,
not instead of them. Its purpose is to catch source-branch movement between claim
creation and finalization within the same wave.
## 4. Observable Behavior (for acceptance)

| Input | Observable | RC |
|---|---|---|
| `--supersede`, `content_anchor` changed, previous delivery merged | new branch `-v<N>`, new PR, revision `tasks-deliver-v<N>` with both anchors, spec version +1 | 0 |
| `--supersede`, `content_anchor` equals recorded value of last delivery | "upstream unchanged — re-publishing not required"; no branch, commit, or PR; no-op adds **no** records of its own to the ledger — neither `started` nor a new revision. `run.json` byte-identical to before **if §I3 reconciliation had nothing to do**; its own transitions (e.g., revision → `abandoned`) — a lawful trace of step 2, which would have happened on the delivery path too (devtools#171). Network calls on this path **do occur** | **0** |
| `--supersede` twice in a row without upstream changes | second run — the same no-op, already byte-traceless: reconciliation ran on the first; `v3`, `v4`, … are not created (live defect PR #165: artifact anchor never matched due to the signature) | **0** |
| `--supersede`, revision `completed`, its PR OPEN | existing PR returned; `v<N+1>` not created | 0 |
| `--supersede`, revision `started`, PR OPEN, identity matched | delivery continues in the same branch | 0 |
| `--supersede`, revision `started`, PR MERGED, identity matched | op completes with that PR | 0 |
| `--supersede`, PR CLOSED-unmerged | fail-closed: branch rejected by human | ≠0 |
| `--supersede`, identity did not match (`head`/artifact are foreign) | fail-closed with divergence details | ≠0 |
| `--supersede`, `started` revision, base moved, NO PR for it | old revision → `abandoned`, next `N` created | 0 |
| `--supersede`, `started` revision, base moved, PR OPEN | fail-closed with PR name; requires `--abandon-revision <N>` | ≠0 |
| `--abandon-revision <N>` | revision → `abandoned` with reason; next run creates new `N` | 0 |
| `--supersede`, `head`/`tasks_blob` of the PR did not match the intention | fail-closed: foreign work under the same branch name | ≠0 |
| `--supersede`, DAG composition differs from previous delivery | fail-closed: "this is not a re-publish, but a different delivery" | ≠0 |
| `--supersede`, every node of the active DAG is honestly approved (§I12) | delivery executed; commit carries **only** the tasks-spec, no bundle files in diff; node signatures and statuses verbatim unchanged | 0 |
| `--supersede`, active DAG has a `stale` or `approval_pending` node | fail-closed §I12: mechanism does not discharge debt. Diagnostics names the node, its status, and the procedure (`--approve-node <id>` → merge candidate-PR with account from `authorized_approver_accounts` → finalization → merge → retry). No branch, ledger, or commit | ≠0 |
| `--supersede`, active DAG has a `draft` node | fail-closed §I12 by the same check and with the same procedure | ≠0 |
| `--supersede`, node `approved` but its `upstream_hashes` diverged from actual upstream blobs, **upstream did change** | fail-closed §I12: signature stands over bytes no longer in the tree. Refusal names both values of each diverged pin; silent re-pinning does not occur (this is exactly defect spec-runner#410) | ≠0 |
| `--supersede`, node `approved` with diverged `upstream_hashes`, **upstream did not change** | traceless no-op §I5, RC 0 — this is **class 2 (replaced)** of §I5 blind spots; composition and rationale in §I5. No-op message **must name** the node. This input is coupled to the row about empty signature: coupling described in §I5, both rows usually observed together | **0** |
| `--supersede`, node `approved` with empty `approved_by`/`approved_at`, **upstream did change** | fail-closed §I12: "approved" without an approver — contract does not pass | ≠0 |
| `--supersede`, node `approved` with empty `approved_by`/`approved_at`, **upstream did not change** | traceless no-op §I5, RC 0 — and this is NOT a gap: §I5 answers only about upstream content, which truly is unchanged. This is **class 1 (cut)** of §I5 blind spots; composition and rationale in §I5. No-op message **must name** such a node: if silent, operator would not learn of the debt until re-publishing was urgently needed | **0** |
| `--supersede`, DAG nodes carry **migration** debt (`approved` but without `approved_content_hash`), upstream unchanged | ~~traceless no-op §I5, RC 0~~ — **row revoked** (owner decision 2026-09-11): it was unreachable and contradicted the row about era incomparability below. The recorded `content_anchor` of such a workstream is v1; comparison with current v2 is not established; §I5 does not trigger; call reaches gate §I12. A debt node without `approved_content_hash` does not pass the gate: **RC ≠ 0** without branch, revision, or PR; diagnostics names debt nodes and the approval procedure. Auto-writing `approved_content_hash` is prohibited — that would be retroactive legalization of bytes without an approval event | **≠0** |
| `--supersede`, node rolled back to `draft`/`stale`/`approval_pending` | no-op does NOT occur: `status` is not cut by canonicalization, so `content_anchor` diverged, §I5 does not trigger — call reaches gate §I12 and receives a refusal with the list of debt nodes and the procedure. This is what `status` carries in the canon: hiding it, a traceless no-op would have swallowed a failed gate | ≠0 |
| `--supersede`, nodes re-approved without editing bodies (`version` grew, content and canonical upstream same) | traceless no-op §I5: canonicalization cuts `version` (correction 2026-09-11), approval generation is not content. Previous edition promised a new revision here — that claim is revoked | **0** |
| `--supersede`, recorded `content_anchor` is **v1** (pre-canonicalization era), current is v2, **active DAG fully approved** | `comparison: unavailable`, same as a record with no value at all: eras are not comparable; declaring them equal or meaningfully different is equally prohibited. §I5 does not trigger; gate §I12 passes; re-publishing proceeds normally and records a v2 baseline; outcome is **one-time by record**, next comparison is ordinary and provable | 0 |
| `--supersede`, recorded `content_anchor` is **v1**, active DAG has debt (including migration — `approved` without `approved_content_hash`) | fail-closed §I12 **without** a preceding no-op: v1 cannot be compared to v2, so §I5 was silent and the gate is the first check that can answer. No branch, revision, or PR; diagnostics names debt nodes and procedure. RC 0 for legacy is **no longer promised** (owner decision 2026-09-11) | ≠0 |
| `--supersede`, upstream changed, DAG fully approved after correction | delivery executed; `approved_by` of each node — `mergedBy` of its candidate-PR, `approved_at` — `mergedAt` of that same merge (§I12, phases 2–3); no correction-PR or bundle-PR facts in the signature | 0 |
| `--supersede`, resuming a revision recorded before 2026-09-10 (carries `signed_nodes`/`approval_pr`) | fail-closed with procedure: `--abandon-revision <N> --reason …`, then ordinary `--supersede`; continuation not allowed — its `prospective_anchor` was computed over the stamped tree (§I4) | ≠0 |
| `--approve-node <id>`, node `draft`, direct upstream honestly approved **in base** | phase 1: node → `approval_pending`, `version + 1`, pins recomputed from actual upstream blobs, `approved_content_hash` — from node's own bytes, `approved_by`/`approved_at` **not written**; downstream transitioned to `stale` **recursively** — cascade branch goes down until it hits the first already-debt node; commit carries the proposed node and the entire cascade trail; candidate-PR created (not draft) | 0 |
| `--approve-node <id>`, node `stale`, direct upstream honestly approved in base | same: debt proposed to human for decision, signature taken from the merge | 0 |
| `--approve-node <id>` again on an honestly approved node (all four conditions, self-hash matched) | true no-op: file not rewritten, `version` does not grow, candidate-PR not created, downstream not touched | 0 |
| `--approve-node <id>`, node `approved`, pins correct, `approved_content_hash` **diverged** (correction edited body, did not touch frontmatter) | full phase 1: `approval_pending`, new self-hash, `version + 1`, recursive cascade, candidate-PR. This is the escape from the deadlock: without condition (4) the node would be considered approved, cascade silent, and its downstream fail-closed forever | 0 |
| `--approve-node <id>`, node `approved`, pins correct, `approved_content_hash` **absent** (legacy before 2026-09-10) | same phase 1: migration debt proposed via ordinary claim, no separate mode | 0 |
| `--approve-node <id>`, downstream has its own `approved` downstream | both marked: status change changes the file, and the file is part of the next level's pin — one-level cascade would leave an `approved` node with a false pin | 0 |
| `--approve-node <id>`, cascade branch hits a node already `draft`/`stale` | branch stops: debt declared, file unchanged; recursion is finite without a counter | 0 |
| `--approve-node <id>`, closure contains a node in `approval_pending` | it is transitioned to `stale` (signature, `version`, pins and self-hash preserved), cascade continues from it: its debt was declared about a different upstream, and the proposal over it was computed against a blob that will no longer exist | 0 |
| after any `--approve-node` call | no `approved` nodes with false pins remain in the tree — the same property the §I12 gate checks later | 0 |
| `--approve-node <id>`, first call of a step in a **new** wave | a **regular** (not draft) candidate-PR on branch `spec/<ws-id>-approve-<W>-<K>-<A>` created; wave opened with a **durable intent record** (active DAG composition and its fingerprint), `W` = max recorded + 1 (old waves — `completed` and `obsolete` — do not participate), `K` — level, `A` — claim number within step. PR carries label `human-merge-required` applied within the creation call itself | 0 |
| `--approve-node <id>`, first call of a step in an **already open** wave | `W` taken **from the wave record**, not recomputed: otherwise each call would go to its own name and accumulation in one branch would never happen | 0 |
| `--approve-node <id>`, level `K` merged and finalized, no live claim, DAG not fully approved | wave **alive**: level `K+1` created in the **same** `W` read from the record. Absence of a live claim does not close the wave — otherwise `K` would never grow and `A` would never grow at all | 0 |
| `--approve-node <id>`, **all** wave claims are terminal, DAG not approved | wave **does not close** — neither `completed` nor `obsolete`: claim death is not a pass result, but a failed step. Recovery stays within previous `W`/`K` and grows `A` | 0 |
| `--approve-node <id>` for a terminal-level claim, but a node **outside the transitive closure** of the terminal node is not approved | **the chosen node was handled successfully**, so the call succeeds; wave at the same time **stays open** — `completed` requires honest approval of the **whole** recorded intent DAG. Diagnostics names remaining debt nodes. Red happens later, at delivery, not here: the call must not refuse for work it was not asked to do | **0** |
| `deliver_for_run` / `--supersede`, gate passed, there is an open wave with **matching** intent | post-gate reconciliation writes the wave **`completed`** — as a ledger effect of the already-passed predicate, not part of the gate itself. Record is idempotent and runs **before** branch, commit, PR, and revision record; delivery continues normally | 0 |
| gate passed, but saving the wave fate record failed | delivery **refuses without external effects**: no branch, commit, or PR. Retry passes the gate again and repeats the write idempotently | ≠0 |
| crash immediately **after** saving the wave fate, delivery not completed | not a desync: the previous pass's fate is correctly recorded; retry continues delivery. Wave status asserts nothing about delivery, so there is nothing to diverge | 0 |
| gate passed, open wave exists, but its intent **positively diverged** from current composition | post-gate reconciliation writes the wave **`obsolete`** (both compositions and reason), not `completed`: the pass ran over a different composition. Delivery continues normally — `obsolete` describes the **previous pass**, RC — the outcome of the **current call**. The admission is not affected: current DAG and predicate decide | 0 |
| gate passed, no live wave (workstream with no wave records) **or** its fate already recorded (`completed`/`obsolete`) | reconciliation **writes nothing additional**; delivery proceeds normally. Absence of a wave does not impede admission — wave status does not participate in the admission decision. Second entry into a recorded fate does not write: it is immutable after recording (§I4), on which the step's idempotency is based | 0 |
| gate **did not pass** | refusal **without any records** — no wave fate, no revision, no branch. Wave reconciliation runs only on the success path, so "refusal creates no effects" (point 8) holds in full | ≠0 |
| `--approve-node <id>`, current active DAG composition **positively established** and differs from the recorded `wave.intent.dag` | previous wave durably closed as **`obsolete`** (both compositions/fingerprints and reason saved), and **in the same call** a new `W` is opened for the new composition — the call carries its work to completion, so **success, not refusal**: `obsolete` describes the previous pass's fate, not this call's outcome. Comparison is §I12's own (`current DAG` ↔ `wave.intent.dag`), not delegated to §I8: on a new workstream §I8 gives no answer, but this comparison works | **0** |
| `--approve-node <id>`, previous wave **already** `obsolete` in ledger (closed by an earlier call) | new `W` created normally for current composition; closed wave does not participate in numbering. Same outcome as the row above — both paths lead to the same next pass | 0 |
| active DAG composition **could not be established** (spec missing, frontmatter unparseable, network) | wave **stays alive** with `UNAVAILABLE`: `obsolete` not written, nothing closed. Diagnostics — "composition not established, wave preserved", WITHOUT attributing a reason. Exit — next call that establishes the composition | ≠0 |
| implementation treats unestablished composition as a divergence and writes `obsolete` | **contract violation**: same prohibition on heuristics as for `invalidated` — only a positively established fact leads to a terminal outcome | — |
| explicit "close wave" operation | **not introduced**: wave fate is written by post-gate reconciliation or by `--approve-node` that established a composition divergence; a live wave with `UNAVAILABLE` does not impede anything. A command whose sole purpose is to close a record would be a manual ledger edit (§I4) | — |
| wave status used as basis for admitting or denying delivery | **contract violation**: gate reads current DAG and predicate; wave status does not participate in the admission decision. Reading the wave for admission is exactly restoring delivery's right to approve, revoked by §I7 | — |
| `--approve-node <id>`, recovery after `invalidated` in the same wave and at the same level | claim `A + 1` and a **new** branch `…-<W>-<K>-<A+1>` created; deceased claim's PR not adopted — different name. Without `A`, retry would read facts of that same merge and die on them forever | 0 |
| `--approve-node <id>`, crash between commit and PR creation | PR on the claim branch adopted **only** if its head matches the recorded `head_sha`; head diverged — fail-closed "foreign work under our name"; no PR — created | 0 |
| candidate-PR created without `human-merge-required` label (finalize without label under agent policy — normal, §I9 correction) | creation considered incomplete, retry repairs it; merger circuit guard meanwhile holds by branch name — two criteria are independent by design | 0 |
| `--replace-revision <N>`, base shifted between step 1 and step 4 (node went to `stale`/`approval_pending`) | fail-closed by repeated §I12 gate at step 4: spec not delivered with an unapproved DAG. First gate pass answered "should we start"; second — "are the approved bytes current" | ≠0 |
| `--approve-node <id>`, second call of same step for an **independent** node of the level | commit added to the same candidate-PR; call reads candidate branch head, but upstream readiness checked against `base`; second PR not created | 0 |
| `--approve-node <id>` on node whose upstream is approved only in an open candidate branch (dependent levels in one PR) | fail-closed: point 2 reads `base`, and the upstream's final blob is not there yet — pin would be computed against a state that will never be in base | ≠0 |
| `--approve-node <id>`, candidate-PR merged by account from `authorized_approver_accounts`, finalize-PR not yet created | authorization decision recorded durably at the moment of establishing the merge fact — `merged_by`, `merged_at`, merge identity, and **authorization policy fingerprint**. Phase 3: PR number, merge-commit, candidate hash, actual upstream blobs, and **recorded decision integrity** all checked (allowlist not re-read) → finalize-PR `spec/<ws-id>-approve-<W>-<K>-<A>-final` created, changing **only** the envelope: `approval_pending → approved`, `approved_by = mergedBy`, `approved_at = mergedAt` | 0 |
| `authorized_approver_accounts` changed between candidate merge and resumption | outcome **the same**: decision already recorded; on resumption allowlist not applied and fingerprint not recomputed. List change affects only not-yet-classified merges — otherwise a configuration edit would retroactively destroy a completed act | 0 |
| policy fingerprint in the record does not match the fingerprint of the current list | **nothing happens**: fingerprint is a sameness marker for auditing, not an input to the decision. Using it as a reason to re-authorize the merge is prohibited — that would be exactly the re-authorization of the past | 0 |
| crash between reading merge facts and recording the authorization decision | fact not established: claim **alive**, nothing closed; retry reads facts and classifies them again — by the policy version pinned in the claim | ≠0 |
| policy version changed between candidate and establishing the merge fact | established fact about two versions: claim → `invalidated` with reason `policy_changed: pinned X, current Y`, claim record preserved; re-establishing authorization — new candidate under the new version (approval-policy spec S6, D3 signed 2026-09-22) | ≠0 |
| recorded authorization decision refers to a **different** merge (PR number, merge-commit, or head diverged from fact in base) | fail-closed phase 3: permanent semantic fact — record speaks about one merge, forge shows another. Claim → `invalidated` with reason; no re-authorization from new configuration | ≠0 |
| `--approve-node <id>`, finalize-PR already open | same PR returned; second not created | 0 |
| `--approve-node <id>` after finalize-PR merged | node in base honestly approved by all four conditions → no-op, claim `completed` | 0 |
| finalize-PR composition | carries **only** approval-envelope: no body, pins, `version`, or `approved_content_hash`; self-hash after it matches what the human saw in the candidate-PR (projection cuts the whole envelope) | 0 |
| `--approve-node <id>`, candidate-PR merged by account outside `authorized_approver_accounts` (including `ai-prosto`) | negative decision recorded durably together with policy fingerprint; envelope not written. Claim durably transitioned to terminal `invalidated` with reason; node stays `approval_pending`; refusal **names the transition** — repeated call opens a new candidate, and merge by an authorized account gives the correct signature. Subsequent addition of this account to the list does **not** revive the claim | ≠0 |
| `authorized_approver_accounts` not configured (empty default) | no one can sign: fail-closed on any merge. Opened by explicit run configuration. At phase 1 — refusal BEFORE candidate creation (devtools#278). At phase 2 (establishing merge fact) — emptiness is a VALUE LOSS between processes, not a decision about the merger: candidate under an empty policy is not created, so there was a policy; fact not established, claim **alive**, account not checked, retry with a policy judges that same merge (`@id:approver-allowlist-process-boundary`, S7 2026-09-21: this is how a live claim over candidate #315 was killed) | ≠0 |
| `--approve-node <id>`, upstream re-approved between phase 1 and finalization | fail-closed phase 3 with both values: claim → `invalidated`; recovery via new candidate that recomputes pins against current base. If upstream is still in flight (`approval_pending`), new claim refuses by point 2 and names it — ordering, not a deadlock | ≠0 |
| `--approve-node <id>`, candidate-PR closed without merge | no approval occurred: claim → `abandoned`; `version` increment did not reach base, nothing to roll back; next call may prepare a new claim | 0 |
| `--approve-node <id>`, previous claim terminal (`abandoned`/`invalidated`), its PR closed, branch decommissioned | new candidate created normally — point 7 prohibits only **two live** claims | 0 |
| `--approve-node <id>` over upstream U, there are live claims below | before publishing candidate U they are durably invalidated: PRs closed, branches decommissioned, reason links them to claim U. Only after this is candidate U created | 0 |
| `--approve-node <id>` over U, state of foreign PR cannot be established or closure not confirmed | U operation **resumable**, mergeable candidate not published; claim below not killed, claim U alive; retry continues from the same step | ≠0 |
| `--approve-node <id>` over X whose claim was invalidated by claim over U | new candidate created normally: invalidation already performed by operation U, point 7 prohibits only two live claims | 0 |
| claim over U died after invalidating claim over X | claim X stays terminally invalidated and does not revive by itself; new candidate over X is permitted | 0 |
| candidate-PR (or any PR with the label) arrives at the automatic merger circuit | fail-closed refusal **without calling merge API**, by candidate branch name OR by label `human-merge-required`; finalize without label is merged by agent only from `--approve-node` (pin + form gate); in `accept-pr`/S7 it is an ordinary PR (§I9 correction); auto-merge not enabled; `mergedBy` check at merge-fact establishment remains a second layer | ≠0 |
| ordinary (non-approval) PR arrives at the same circuit | accepted as before — guard is narrow and does not affect the remaining flow | 0 |
| `--approve-node <id>`, previous claim terminal in ledger but its PR was **re-opened externally** | fail-closed: reconciliation names both records, both PRs, and the transition — close the re-opened PR; does not allow two live claims and does not choose between them itself | ≠0 |
| `--approve-node <id>`, new candidate on top of a non-terminalized claim | fail-closed: two steps of terminalization block — recording status with reason and closing open PRs (an open candidate of a killed claim remains mergeable); durable-before-effect order same as §I10 | ≠0 |
| `--approve-node <id>`, killed claim's branch could not be decommissioned (`delete_remote_branch` indistinguishable, #177) | new candidate created: with a unique name per claim the old branch interferes in no way, and this terminalization step is **not blocking**. Otherwise workstream could never create a claim | 0 |
| `--approve-node <id>`, fact not established: `None`/`False`/generic `rc != 0`/network exception/interrupted run | claim **stays alive**: `invalidated` not written, PR not closed, branch not deleted, new claim not created; retry resumes the same operation. Diagnostics — "fact not established, claim preserved" with the specific check named, WITHOUT attributing a reason | ≠0 |
| `--approve-node <id>`, terminalization check relies on a primitive that does not distinguish outcomes (issue #177) | `invalidated` branch by this check **unreachable**, and that is a lawful outcome: claim is alive, it has an exit by definition (point 7). Using `None`/`False` as an established fact heuristically is prohibited | ≠0 |
| implementation converts indistinguishable `None`/`False` to `invalidated` | **contract violation**: externally looks like working terminalization; actually kills live claims on any network failure. Only a typed result (`FOUND`/`ABSENT`/`UNAVAILABLE`/`FORBIDDEN`) or acknowledged branch unreachability is permitted | — |
| `--approve-node <id>`, T1: recovery candidate on an unchanged node | diff carries one line `version + 1` — otherwise PR would be empty and un-mergeable; subject of approval is presented by PR body (node, its self-hash, its pins), not by diff | 0 |
| node body edited while finalize-PR is open | claim alive (open finalize-PR — always live); PR may merge and give `approved` with signature over changed bytes; condition (4) of the predicate catches this at the nearest gate; exit — explicit re-approval (point 5) | ≠0 at gate |
| `--approve-node <id>` on node in `approval_pending` with open candidate-PR | new claim not created: call reports PR number and waits for human (§I9) | 0 |
| `--approve-node <id>` on node in `approval_pending` whose bytes in base changed after candidate merge | fail-closed phase 3 by candidate hash check — it **recomputes** hash from actual node body, so body edits are caught; claim → `invalidated`; new candidate will propose the new bytes | ≠0 |
| `--approve-node <id>`, in base the `approved_content_hash` field itself was edited, body unchanged | fail-closed by the same check: recomputed value diverged from the field; node would not pass the predicate after the envelope either | ≠0 |
| `--approve-node <id>`, node `approved`, pins diverged | fail-closed: re-pinning under a saved signature is not allowed. Procedure — **first approve the changed upstream**, its cascade will declare debt to this node | ≠0 |
| `--approve-node <id>`, pins diverged, but upstream is honestly approved by all four conditions | fail-closed with both values and the transition: correction in the repo-owner returns the node to `stale`, then an ordinary claim. Mechanism does not set `stale` here — it does not know whether a pin or body was edited | ≠0 |
| `--approve-node <id>`, direct upstream in `draft`/`stale`/`approval_pending` or `approved` with diverged pins | fail-closed: topological readiness not presented; refusal names upstream and traversal order | ≠0 |
| `--approve-node <id>`, id outside active DAG (or path passed instead of id) | refusal at argument parsing with list of valid node-ids; nothing written | ≠0 |
| `--approve-node <id>` together with `--supersede`/`--deliver-approve`/`--abandon-revision`/`--replace-revision` | refusal at argument parsing: one action per run | ≠0 |
| `--supersede`, last delivery has no recorded `content_anchor` (legacy, including record with only `anchor`) | one-time compatibility case: revision carries `comparison: unavailable`, re-publishing executed | 0 |
| `--replace-revision <N> --reason <text>`, revision `completed`, its PR OPEN, `head` matched, review bot-only | intention `v<N+1>` with `replaces_revision`/`replaces_pr`/`replacement_reason` recorded durably; PR of revision N closed by mechanism; PR `v<N+1>` created; branch of revision N deleted; record of revision N verbatim unchanged | 0 |
| `--replace-revision <N>`, PR `head` diverged from revision N intention's `head_sha` | fail-closed with both SHAs: PR not closed, intention not written, branch and commit not created | ≠0 |
| `--replace-revision <N>`, PR has reviews not attributed to agents (or unclosed review thread) | fail-closed with reviewer name; no effects. Operator closes PR manually and repeats the replacement | ≠0 |
| `--replace-revision <N>`, revision PR **merged** | fail-closed unconditionally: a merged delivery cannot be replaced under any circumstances; fix via `--supersede` | ≠0 |
| `--replace-revision <N>`, retry after crash in any window of §I10 ordering | the **same** revision `v<N+1>` continues from the ledger: closure and branch deletion are idempotent, `v<N+2>` not created | 0 |
| `--replace-revision <N>`, revision PR already `CLOSED-unmerged` (closed by operator manually) | closure step considered done; replacement continues; `head` check not applied to a closed PR | 0 |
| `--replace-revision <N>`, active DAG not fully approved | fail-closed §I12 at step 1 of replacement: §I5 is skipped on replacement (§I10), so gate is the first check that can refuse; PR not closed, intention not written | ≠0 |
| `--replace-revision <N>` without `--reason` | refusal at argument parsing: reason for revocation is mandatory | ≠0 |
| `--replace-revision <N>`, revision in `started` status | refusal indicating `--abandon-revision <N>`: no proposal yet | ≠0 |
| `--supersede` on a workstream where revision N PR was closed by replacement | §I3 fail-closed does **not** trigger: closure is expected by forward-reference `replaces_pr`; work proceeds with the revoking revision | 0 |
| `--supersede`, revoked revision N PR **merged** by human, obligation taken over by abandoned revision | obligation discharged: `replaces_*` fields not carried to the new revision, no closure attempted, `supersedes` points to revision N | 0 |
| retry of replacement (or `--supersede`), when revoked PR is merged, but `v<N+1>` intention already written | fail-closed ONCE with procedure: cancel `v<N+1>` via `--abandon-revision` and re-publish with ordinary `--supersede`; continuing `v<N+1>` not allowed — its anchors were computed against a base without revision N bytes | ≠0 |
| `--supersede` after partial execution: TASK-001…007 done, correction added TASK-008 | TASK-001…007 preserve status (`✅ DONE`) and checklist marks; TASK-008 arrives clean (`TODO`, `- [ ]`) | 0 |
| `--supersede`, task reformulated by correction | arrives clean: state-free block did not match the base, status not transferred | 0 |
| `--supersede`, a done task has one checklist item changed | task arrives `TODO`, changed item — `- [ ]`, remaining items preserve `- [x]` | 0 |
| `--supersede`, task is new | clean: no candidate in the base spec | 0 |
| `--supersede`, task disappeared from bundle | absent in new render entirely; state goes with it, no refusal | 0 |
| `--supersede`, correction inserted a task in the middle and shifted numbers | tasks below the shift arrive clean (number is part of the compared bytes) — accepted remainder §I11 | 0 |
| first delivery (no base tasks-spec in base) | nothing transferred, behavior as today | 0 |
| `--supersede`, upstream unchanged, spec partially executed | traceless no-op §I5: spec not rendered, nothing to transfer, `run.json` byte-identical | **0** |
| without flag (first delivery), entire active DAG honestly approved | delivery executed; bundle not touched, commit carries only tasks-spec; `mergedBy`/`mergedAt` of bundle-PR not queried at all | 0 |
| without flag (first delivery), bundle wholly `draft` in base (freshly generated) | fail-closed gate §I12 with node list and procedure: `--approve-node` in topological order → approve-PR → merge → retry delivery. No branch, commit, or PR | ≠0 |
| without flag (first delivery), bundle-PR merged, but `mergedBy`/`mergedAt` unavailable | delivery does not care: signature no longer taken from PR facts (§I7); outcome decided only by gate §I12 | 0 |
| without flag, bundle approved by former stamp and untouched since | fail-closed gate §I12: `approved_content_hash` absent in its nodes — migration debt. Discharged once by topological re-approval of active DAG; previous boundary "re-approval not needed" revoked by §I12 review finding | ≠0 |
| any delivery, active DAG node in `draft`/`stale`/`approval_pending`, `approved` with diverged pins, or `approved` with diverged/absent `approved_content_hash` | fail-closed by the same four-condition check on all three paths (first delivery, `--supersede`, `--replace-revision`) — single rule | ≠0 |
| without flag, op completed | current behavior: adopts previous PR (gate not reached — delivery does not occur) | 0 |
| without flag, op absent | ordinary delivery after gate §I12 | 0 |

## 5. Out of Scope

- Automatic detection of the need for re-publishing (someone must decide that a correction has occurred).
- Retrospective repair of ledgers where anchors were not recorded (see the compatibility case §6 instead).
- Cascade to downstream spec-runner artifacts (`status: stale` is set by the bundle correction, not the bridge).
- **Merge policy for approval-PRs in the repo-owner** (§I12): the requirement is formulated, but the contract cannot enforce it — devtools is read-only to neighbors, and the rule is delivered there via issue-request (ADR-ECO-006). In scope here is only what the bridge itself does: fail-closed of the merger circuit and after-the-fact `mergedBy` check.

## 6. Compatibility Case: Delivery Without a Recorded `content_anchor`

The §I5 comparison is done by `content_anchor` (§I2), so this case covers **both** categories of old records:

- deliveries performed before the anchor was introduced at all — nothing in the ledger;
- deliveries that recorded only the artifact `anchor` — §I5 cannot compare by it.

For both, comparison is impossible **by construction**, and a warning is not enough: the unknown must remain unknown in the ledger itself, not dissolve into a log line.

Rule — a one-time compatibility case:

- re-publishing is performed (otherwise such workstreams are unrepayable);
- the revision carries explicit fields `comparison: "unavailable"` (nothing to compare with) and, if the DAG composition could not be derived, `dag_source: "unavailable"` (§I8) — records document **exactly what** was not checked;
- operator output says the same: comparison was not performed because the previous delivery did not record `content_anchor`;
- case is one-time: the new revision records `content_anchor`, so the next re-publishing of the same workstream compares normally.

`comparison: "unavailable"` means "comparison was not done", not "comparison passed": any subsequent audit distinguishes the two from the ledger itself.

**The `anchor` field cannot be reinterpreted retroactively.** The recorded `anchor` is an artifact blob-hash (§I2), and it remains that in all old records. Neither substituting it for `content_anchor` in §I5, nor interpreting "anchor did not match" as "upstream changed", is permissible: this is exactly the defect the contract is fixing. Absent `content_anchor` means `comparison: unavailable`, not a reason to construct it from what is recorded.

## 7. Lessons This Contract Closes

Five rounds of review in devtools#161 showed that a local ordering-of-operations fix is not enough, because re-publishing conflicted with the model "one branch / one PR / stamp inside the PR". The contract separates them explicitly: re-publishing is a new generation of delivery with its own branch, its own PR, and its own ledger record — not a second pass through an existing one.

**One value answering two questions will eventually collide two invariants — and collide them in production, not in tests.** The first edition of §I2 defined ONE anchor and silently assigned it two different questions: "are the delivered bytes identical" and "did upstream change". With one value, §I5 ("equal anchor → no-op") and §I7 ("signature — from correction-PR") are only satisfiable separately: the signature is inside the compared bytes, so either equality never occurs and re-publishing generates `v3`, `v4`, … without a single upstream edit, or the artifact claims that corrected bytes were approved by the human who approved a different version. The contradiction was not between invariants — the definition created their collision.

Tests did not catch this and could not: in them signatures matched, in production — they did not. Hence the general rule for future contracts: if one value is asked about two different things, that is not economy but a deferred defect — identities must be separated in the definition, before invariants are built on them.

**A per-node rule, left with its search bound to one node, degenerates back to bundle-wide — and degenerates SILENTLY.** §I7 had already been made per-node, but the search step remained bound to the terminal node's file. On a realistic input — correction edits only `10-requirements.md`, does not touch `30-decomposition.md` because we ourselves declared the downstream re-pinning mechanical and deferred it to the re-publishing stamp — the last commit by anchor file turns out to be the stamp-commit of **our own** previous tasks-PR. It was merged into `base_ref`, is the unique candidate, and passes the "PR touched anchor" check — with its own stamp. Result: RC 0, no refusal, no warning, and signatures of ALL nodes are rewritten with the data of the person who merged the previous delivery; since our tasks-PR covers the whole DAG, the per-node algorithm gives exactly a bundle-wide result. The explicit path meanwhile rejected the actual correction-PR (it did not touch the anchor) — the workstream was unrepairable by either path.

Rule for the future: a check "PR touched X", where X is an artifact our own tool routinely touches, is self-confirming and provides no protection. Own deliveries must be excluded **explicitly and by facts recorded by ourselves** (PR number in the run ledger; where the number does not yet exist — our own intention branch, resolved to a number), not inferred from who changed which files and not by matching a foreign branch against a template: a template identifies not our delivery, but a string coincidence.

**A deterministic render that knows nothing about the previous delivery erases everything the delivered artifact accumulated after it.** The contract analyzed re-publishing as a question about the **input**: are the bundle bytes the same, the signature, the DAG. The output was assumed to be derived entirely from the input — and that was true exactly until the first delivery. After it, the tasks-spec ceases to be a function of the bundle: the executor edits it, marking work done, and those marks are the only record of completed work visible to the next run. Re-publishing rendered a clean file over them and did not consider this an effect at all: RC 0, PR open, no refusal, no warning. It was noticed not by the tool but by the human who opened the re-published PR (spec-runner#409) and saw seven tasks returned to `TODO`.

Rule for the future: if an operation re-publishes an artifact that has **its own** writers, the question "what has accumulated in it beyond our input" must be asked explicitly in the contract. The answer "nothing" is also valid — but it must be a recorded answer, not a gap: a gap reads as "overwrite silently", and it costs least exactly in the scenario for which the operation was created.

**A rule written for one input state silently fails to apply to other states of the same input.** §I7 was made per-node and verified on a node already `approved`: "node outside `signed_nodes` preserves its own signature" held there. The branch transitioning a node from `draft`/`stale` to `approved` — that is the same input in a different state, and it placed the signature **unconditionally**, regardless of `signed_nodes`. No refusal, no warning: the node simply emerged from the stamp signed by the person who had not touched its file. In delivery spec-runner#408 (`signed_nodes` = behaviour-spec + decomposition), `20-design.md` and `25-acceptance.md` were signed this way — lying `stale` with bytes from an earlier #403 — by the person who merged correction-PR #407.

**A mechanism allowed to suppress a signal will eventually suppress it instead of waiting for it.** The rule "node outside `signed_nodes` is transitioned to `approved`, preserving its previous signature" was written as carefulness: not attributing foreign bytes to a person. But it gave the mechanism the right to **close** `stale` — and `stale` was the only signal "upstream moved, re-read". Result on a live artifact (spec-runner#410): nodes emerged `approved`, pins re-pinned to new blobs, signature — previous, human, from September 8th over September 10th bytes. No refusal, no warning; no way to verify this afterward — the state is internally consistent, it is simply untrue. The defect held because the contract asked "whose signature to place", when the question was "is the mechanism allowed to place a signature at all".

**A prohibited state must have either proven terminality or an executable exit. Owner's rule, verbatim:**

> For every prohibited state the contract must define its reachability and resolution: either prove the state is terminal by the subject's meaning, or name an executable recovery transition. Recovery must preserve history, not require manual ledger edits, and have an acceptance test from refusal to successful continuation.
>
> A diagnostic message for a recoverable state must name that transition. Simply writing the procedure without an achievable tested exit is insufficient.

The rule was derived not from general principles: in one day this contract caught **six** deadlocks of the same kind, and each next one was found only after the previous had already been fixed.

1. **`CLOSED-unmerged` poisoned the workstream forever** (§I3): reconciliation declared the closed PR a human rejection, and closing it was sometimes the only exit — after which re-publishing refused forever. Exit built via forward-reference in §I10.
2. **Replacement obligation was not discharged on a merged PR** (§I10): human merged the revoked PR, and the "merged cannot be replaced" prohibition fell on every subsequent run, consuming revision numbers.
3. **A node with changed bytes could neither be approved nor marked** (§I12, condition (4)): predicate considered it honestly approved, so approve gave no-op and cascade was silent, while its downstream were fail-closed without anyone who could declare debt to them.
4. **`approved` with wrong pins** was prohibited before a mechanical way existed to return the node to debt: the "fix by hand" procedure was itself a sign of no exit.
5. **Candidate merged by the wrong person** (§I12, point 7): node stayed in `approval_pending`, re-merging the already-merged is impossible, and a new claim was forbidden by the same point that promised it as a recovery procedure.
6. **Live claim below survived an upstream shift** (§I12, invalidation by claim over upstream): the rule spoke about file status and was silent about proposals, so candidate or finalize of node X could be merged after U had already shifted — an approval computed against bytes that no longer exist. No deadlock yet here, it was found early: window closed by the rule that a new claim over U kills live claims below **before** publishing its candidate.

All six are structured identically: a rule **prohibited a state and gave no exit from it**, and in four of the six cases the text near the prohibition already described an exit — a non-existent one. Hence a practical sign, cheap to apply: if a prohibition has a procedure written next to it, ask which **call** executes it and which test verifies it. No answer — this is not a procedure, but a description of a deadlock.

A second sign, from the fifth case: a deadlock is born where the prohibition is formulated through **object state** ("node in `approval_pending`"), but reasoning must be about **liveness of a process** over it. One state, two processes over it — live and dead — and a rule not distinguishing them prohibits the exit along with the violation.

**The same sign fired again, one level up — and this was about the wave.** Having fixed point 7, the contract defined liveness of a **claim** and immediately borrowed that definition for the **wave**: "a wave lives as long as there is an unclosed step over it". The step was measured by a claim; between levels there is no claim — and the wave closed in the middle of a pass. Externally the defect looked harmless (numbers as numbers), but internally it killed two of three name components: `K` never grew, `A` never grew at all, and the text explaining why `A` is needed remained in the document **false**. It was found by the implementation, not the review, because review reads assertions one by one, and the contradiction lived **between** two paragraphs, each of which sounded reasonable in isolation.

Cheap rule from this: **if an entity borrows a predicate from another entity, check whether there is a moment when the second is absent but the first must exist.** Here that moment was structural, not rare — it occurred at every DAG level. A borrowed predicate is generally suspicious: it appears to be economy ("liveness is already defined"), but actually merges two lifetimes that would have diverged at first glance had we asked them separate questions — "when does this start" and "when does this end". The wave answered the second with someone else's answer.

**Configuration is not a fact about the past.** The same round fixed the fifth check of phase 3, which applied `authorized_approver_accounts` on each pass. The error is the same root as the previous one and "Why status is durable, not derived": a value that **changes** was used as an answer to a question about **something that occurred**. Editing the list does not affect the merge that already happened, but would replay its outcome — in one direction reviving the buried, in the other burying the passed. The sign in someone else's text is equally cheap: if a check reads configuration and renders a judgment about a fact with a date in the past, ask what happens if the configuration is changed between two passes. Correct answer — "nothing"; any other means the decision must be recorded, and recorded **together with a fingerprint of what it was based on**.

And immediately — the cost of that fingerprint, so it does not accumulate promises it cannot keep. It says "same list or different", and only that. It does not prove non-substitution, and in this contract is not named as such — by the same rule by which signatures here prove an account and forge-event, not human presence: a value must promise exactly what it can deliver.

**A signature cannot be built on an identity that distinguishes no one in this system.** §I12 took `approved_by` from the active gh-login and thought it had protected it with a profile guard rejecting the review-circuit account. The basis was false, and the falseness lay **in the repo's own constitution**: CLAUDE.md explicitly says the agent operates by default under the main, human account. That is, the value declared as a distinguisher was not a distinguisher for even a minute.

Rule for the future: before building an assertion on identity, find in the system the place where it is already used as a distinguisher and read what is written there. Here such a place existed, and it said the opposite. What must be checked is not "can the value be forged" but "does it distinguish what we intend to distinguish at all": forgery is an attack, non-distinguishability is a property, and it is cheaper to discover by reading than by review.

**A quote confirming your thought is verified in full — including the half that contradicts it.** The fix for the previous lesson was made with the same error as the lesson itself, and that cost another round. We took from CLAUDE.md the formulation "`merged_by` — observable distinguisher agent/human", built a signature from the merge on it — and **did not finish the sentence**, which immediately after says that bare `gh pr merge` nullifies that distinguisher by going from the main account. Half the quote confirmed the conclusion, the second half revoked it, and we stopped exactly where it became convenient.

The same root gave three consecutive blockers about branch names: delivery (§I1), wave, and finally claim number. Each time identity was derived **from the name**, and each time the name turned out to be coarser than what it was trying to distinguish. The rule that follows is cheaper than any analysis: **name is an address, not an identity**. It is good for saying where to look, and never for saying that what was found is ours; the second question is answered only by what we recorded ourselves (§I12: `pr`, `head_sha`, expected artifact). The sign by which this is caught in someone else's text: if a rule sounds "find by branch/by name/by template and accept", it is almost certainly wrong.

The error's sign is cheap and verifiable: a quote is presented **as a clause fragment**, not as a complete rule. If a subordinate clause was taken from a document rather than a complete rule, read to the end of the paragraph — especially when the taken half **confirms** what one wanted to prove. A confirming quote is more dangerous than a refuting one: a refutation forces analysis, a confirmation closes the question.

The outcome for the contract — not a third mechanism, but an **honest remainder**: the signature proves account and forge-event, not human presence (§I12). The rule "a human merges" remained normative; the claims about "guarantor of human act" and "sole distinguisher" were removed. The artifact format did not change, so the emergence of an account inaccessible to the agent runtime will strengthen the trust model without rewriting anything.

A second lesson from that same analysis, about lists: **one concept cannot have two semantics by appearance.** An allowlist from §I10 with an empty default, locked by a test, already lived alongside it; §I12 introduced circuit identification via `REVIEW_LOGIN` with a non-empty one — and both were called "list of agent accounts". Such pairs diverge silently. The lists remained two, because their subjects differ (whose review does not block — whose merge signs), but they are now recorded side by side in a table, with explicit polarity and a common empty default.

**A signature that did not record what it covers is unverifiable — and eventually locks the system, not just misleads.** The honest-approval predicate was built from three conditions and remembered **foreign** bytes (pins to upstream), not remembering **own** bytes. The direct consequence was mentally catchable: a correction editing the body of an `approved` node leaves a signature covering bytes the human did not see. The consequence not caught mentally — the deadlock: such a node is considered approved (so approve over it is no-op, cascade is silent), while its downstream is a violation (so fail-closed, and no one can transition them to `stale`). The workstream locks entirely, locked by the node whose approve alone could move things forward.

A separate part of the lesson — about how that gap was defended. It was recorded as an acknowledged remainder with the argument "a second record would introduce a second identity of the node alongside the signature". The argument confused **a second identity** with **the missing half of the first**: a signature is an assertion about bytes, and a record of which bytes specifically is not competing with the signature but making it verifiable. The sign by which these are distinguished is simple: two identities answer the same question and diverge, while pins and self-hash answer different halves of one question and cannot diverge. Rule for the future: before recording a gap as an accepted remainder, check whether there is an **exit** from it — a remainder from which the system cannot exit through a standard operation is not a remainder, but a deadlock.

The error's cost is recorded in the contract as a separate line: migration debt. Every approval set by the mechanism before 2026-09-10 did not save which bytes it was approving — and they cannot be presented now, so the entire active DAG of such workstreams must be re-approved topologically. The previous boundary "already approved bundles need no re-approval" was revoked not from strictness, but because there is nothing to accept.

A second lesson from that same day, about the fix: **a contextual exception costs more than the edit scope.** The first edition of the fix prohibited stamping for re-publishing and kept it for the first delivery — by the letter of the decision and because the edit was half the size that way. The cost of such economy is not counted in lines: the same field `approved_by` would be filled by two mechanisms of different strength — a human act on one path and a synthetic stamp on another — and from the artifact they are indistinguishable. This is the ambiguity for whose elimination the fix was made; preserving it in half the system means not fixing but narrowing the defect domain to the area where it has not been caught yet. Rule: if a fix eliminates a value's ambiguity, it must cover **all** its writers, otherwise the value remains ambiguous.

Rule for the future: if a status exists to **require a human decision**, the right to discharge it belongs only to the decision itself. The mechanism may set such a status (declare debt) and must stop at it, but may not remove it under any proof — the proof "content did not change" answers a different question than "approval relates to this connection". And mirror to the two-identities lesson: there one value answered two questions, here one act (re-pinning) was passed off as another (approve).

A separate lesson within the same: **`draft`/`stale` were not edge cases, but the main path.** A bundle correction leads downstream to exactly these statuses — meaning re-publishing meets them every time, not in a rare configuration. The rule was written based on the state at hand (base already stamped by a previous delivery, everything `approved`), and the standard trace of the operation's own flow was left out of scope. Hence the general requirement for invariant formulations: a rule addressed to a node/record/file must enumerate **all** states in which that entity can be, and name the action for each — with states that our own standard scenario produces checked first.
