# Reissue of the tasks spec (supersede) — the contract

**Status:** draft (the spec of the contract; the code comes in a separate entry after approval)
**Subject:** `governance/task_bridge.py` — the sanctioned repeated delivery of
the tasks spec after a correction of the upstream bundle.
**Basis:** the owner's decision of 2026-09-09 — "a separate entry on supersede
is needed: this is a repeatable normal operation after a correction, not a
one-off workaround. But first a short spec of the contract, then the code".

## 1. Why

After a correction of the bundle (an edit of `30-decomposition.md` of the upstream
stage) the tasks spec delivered earlier goes stale: it is derived from bytes that no
longer exist. There is no normal way to reissue it — the bridge sees the completed op
`tasks-deliver`, finds the former PR and accepts the delivery as having taken place.
A manual cleanup of the ledger is inadmissible (the owner's decision): the ledger is a
journal of facts, not a working surface of the operator.

The live case: the workstream `verify-first-file-scope-group-targets-20260908`
(spec-runner#403) — seven verify tasks were re-marked by a correction, the tasks spec
is marked `stale`, and there is nothing to reissue it with.

"Bytes that no longer exist" means the **content** of the upstream, not the signature
under it: a reissue is needed if and only if the input from which the spec is derived
has changed. Who exactly signed the approval is a separate fact, and it does not answer
the question "does it have to be reissued". Hence the two identities of §I2.

## 2. Boundaries

- A reissue is **an operator command with an explicit flag**, not automation. The same
  holds for the replacement of an unmerged proposal (§I10): a separate flag, a separate
  reason, no automatic withdrawal.
- The approval of the bundle nodes **does not belong to the reissue at all**: it is a
  separate human command (§I12), and the reissue only checks its result.
- Merges of PRs **are not performed** by the reissue (neither of the bundle, nor of
  tasks) — the owner's decision: "no automatic merges".
- A change of the DAG composition (`--legacy-bundle`) does not concern supersede: the
  reissue goes by the same active DAG as the original delivery.

## 3. Invariants (the owner's list, deciphered verbatim)

Amendment of 2026-09-09 (following the implementation, PR #165): §I2 and §I5 are fixed
**together** — §I2 separates the two identities and sets the order of computation, §I5
compares the signature-free `content_anchor`; §I7 is refined to a **per-node**
provenance. The defect was in the definition, not in the code: one anchor answered
two questions at once and therefore made §I5 and §I7 unsatisfiable at the same time (§7).

Amendment of the same day (following the review of the implementation): §I7 is
**detached from the file of the terminal node**. The search for the correction PR goes
over the last commits of all the files of the active DAG, the workstream's own delivery
PRs are excluded explicitly, and the requirement "the PR must change the anchor" is
lifted. The per-node rule, left with a search over one node, degenerated back into a
bundle-wide one — and degenerated silently (§7).

Amendment of the same day (issue devtools#172, the owner's decision): §I7 is supplemented
with a **table of transitions by node status**. The per-node rule was written for
one state of the input — a node already in `approved` — and for
`draft`/`stale` it silently did not hold, although these are exactly the statuses a
correction leaves behind (§7).

Amendment of the same day (the owner's decision on the live case spec-runner#408):
**§I10 — the replacement of an unmerged proposal** is added, and §I3 removed the
`CLOSED-unmerged` trap. A revision that had delivered a defective PR had not a single
way out: to close the PR is the eternal fail-closed of §I3, to abandon is forbidden on
a terminal status, to leave it — §I3 returns the defective PR on every
launch. The way out is built by the same device that untied `abandoned`: by a forward
link, without mutating the completed record (§7).

Amendment of the same day (the defect was found by the owner on the live artifact
spec-runner#409): **§I11 — a reissue preserves the execution
state** is added. A deterministic render that knows nothing about the previous delivery
erased from the reissued spec everything it had accumulated after the delivery: the task
statuses and the checklist marks. A reissued workstream in which something had already
been executed turned out to be unfit for use as a whole (§7).

Amendment of 2026-09-10 (the terminal review of the delivered tasks spec
spec-runner#410, [major] accepted by the owner): **the former rule of §I7 is revoked
entirely**. **§I12 — the approval of a bundle node is a human act** is added, and
§I7 is rewritten into its opposite: a delivery signs nothing.
The defect: at a reissue the nodes `20-design.md` and `25-acceptance.md` were
moved `stale → approved`, their `upstream_hashes` were re-pinned to the new blobs,
and the signature stayed the former one (`approved_by: andrei-shtanakov`, `approved_at:
2026-09-08T04:25:58Z`). The artifact began to assert a human signature under
upstream bytes that did not exist at the moment of signing: the design,
"approved on 8 September", pins a blob created on the 10th. The `stale` flag —
the only signal "the upstream has moved, re-read" — was extinguished without a single
act of approve (§7).

Amendment of the same day (the second decision of the owner on the same subject): the
rule is made **uniform** — neither the reissue nor the first delivery has the right to
create an act of approval. `stamp_bundle_approved` loses the right to approve entirely,
its place is taken by a **check** that the active DAG is approved, common to any delivery
(§I7, §I12). The order of work on a new workstream changes deliberately:
generate the DAG → approve the nodes topologically → `deliver_for_run`; bundles already
approved need not be re-approved. The owner's argument — "a contextual
exception here is more dangerous than the size of the edit": otherwise one and the same
`approved` would mean a human act at a supersede and a synthetic stamp at the first
delivery.

Amendment of the same day (a finding of the §I12 review, the owner's decision): the
predicate of honest approval received a **fourth** condition — `approved_content_hash`,
the hash of the canonical own part of the node. The three-condition predicate remembered
foreign bytes (the pins) and did not remember its own, because of which a correction
that edited the body of an `approved` node without editing the frontmatter locked the
workstream: the node itself was considered approved (a no-op, no cascade), and its
downstream — a violation (fail-closed, nobody to move it to `stale`). By the same
condition the former boundary "old `approved` are accepted as is" is revoked: without a
self-hash the node's own bytes are unverifiable, and such a node carries a one-time
migration debt (§I12, §7).

Amendment of the same day (the review of the contract PR — a **blocker**, accepted by
the owner): the signature of a node **must not be built on the active gh login**. An
agent in this workspace acts by default with the main, human account (CLAUDE.md, the
rule about the merge from ai-prosto), so the active login does not distinguish a human
from an agent at all. `--approve-node` becomes the **preparation of a proposal**: the
node goes into the new status `approval_pending` in a candidate PR, the act of approval
is the **merge of this PR**, and its `mergedBy`/`mergedAt` are the source of the
signature; a resumable finalization by a second PR changes only the approval envelope.
The admissible merger logins are a separate explicit allowlist with an empty default;
`REVIEW_LOGIN` is removed from §I12 as a second, incompatible semantics (§I12, §7).

Amendment of the same day (an inventory of all the statements about the approval
mechanism + the owner's decision): item 7 of §I12 is rewritten — the ban is now about
**two live requests**, not about a new candidate over a node in `approval_pending`. The
former wording locked three states at once (a merge by a wrong account, changed bytes of
the node, a moved upstream), promising next to it a recovery that it itself forbade.
A terminal status of the request, `invalidated`, with a reason is introduced; only **a
positively established semantic fact** moves a request into `invalidated`, and any
collapsed outcome (`None`, `False`, `rc != 0`, the network) leaves the request alive —
with a ban on heuristics and a requirement of a typed result or of an acknowledged
unreachability of the branch until #177.

Amendment of the same day (a review blocker, the owner's decision): the signature proves
**an account and a forge event**, not the physical presence of a human.
`approved_by` is the account to which the forge attributed the merge of the candidate PR,
`approved_at` is the time of this event; the allowlist is renamed to
**`authorized_approver_accounts`** with an empty default; "the candidate PR is merged by
a human" remained a **normative rule of the process**, whose observance the mechanism
does not prove if the agent has access to an authorized account;
the statements about "the only observable agent/human discriminator" and "the guarantor
of the human act" are **removed** as incorrect (§7 — the quotation was not checked
in full). The two-phase scheme does not lose its meaning: it ties the approval payload
to a durable forge event, not to the self-description of a local process, and the
appearance of an account unavailable to the agent runtime will strengthen the trust
model without changing the format of the artifact.

Amendment of the same day (a blocker of the closing round): the **request number** `A`
is added to the branch names — without it a recovery after `invalidated` arrived at the
name of the buried request and was buried on the facts of that request's own merge, that
is, a loop without an exit. Together with it the adoption of a PR in the crash window is
revised: it is lawful only when the head matches the recorded `head_sha`, and `head_sha`
itself is entered into the content of the request (the ban of §I12 relied on it, and the
list did not name it). The third blocker about names in a row, and the cause is the same
for all — the identity was derived from the name, not from a recorded fact (§7).

In the same round three findings are closed: the **wave number** entered the names of
the candidate and finalize branches, and recognising a PR by the branch name is
forbidden — the identity is given only by what is recorded (`pr`, `head_sha`, the
expected artifact), as in §I1; **the sixth dead end** — a new request over an upstream
durably invalidates the live requests below before the publication of its candidate, and
the `stale` cascade now also captures `approval_pending`; **the withholding of an
approval PR from an agent merge** is described by two layers (the fail-closed of the
merging circuit by branch and label + an after-the-fact check of `mergedBy`), and the
merge policy in the owner repo is named a requirement on the neighbour repo, not an
obligation of this contract. §7 received the owner's rule about the reachability and the
completion of forbidden states.

Amendment of 2026-09-11 (found by the implementation of the cutover, the owner's
decision): **`version` is excluded from the canonicalization of §I2, `status` is kept.**
The former wording cut out neither and justified it by "both sides of the check are
computed over the STAMPED tree, where the transition has already been made". The
justification died together with the stamp: the values come from base as
`--approve-node` recorded them, and it raises `version` on every re-approval. The
consequence is reproduced: a re-approval without an edit of the bodies shifted the
`content_anchor`, and §I5 stopped giving a traceless no-op where a re-approval is
normal — a recovery after `invalidated`, another merger, another `mergedAt`.
(The migration debt does NOT belong here: paying it off adds
`approved_content_hash` to the node, which the canonicalization does not cut, — the
records of that epoch are correct for another reason, through `unavailable`.) `status`
stayed not "because it is harmless", but because it carries work: §I5 stands before the
gate, and a rollback of a node into debt must move the value, otherwise the no-op would
hide a gate that was not passed. The canonicalization is **versioned** (v1/v2): the
values of the two epochs are incomparable, and declaring them equal or different is
equally forbidden — the check gives `comparison: unavailable` once per record.

Amendment of 2026-09-10 (a contradiction inside the approved contract, found during the
implementation of §I12, the owner's decision): **the wave is redefined as one
unfinished pass of approval of the active DAG**, not as the lifetime of one
request. The former wording said "the wave lives while there is an unclosed
step on it" and was read as "while there is a live request" — and there is no live
request between the levels by construction (dependent levels in one candidate PR are
forbidden, the readiness of the upstream is checked by `base`). Under such a reading
`W` would grow by levels, `K` would never grow, `A` would not grow at all, and the
section "`A` distinguishes the attempts within a step" would become false together with
`A` itself. Now: `W` is created at the start of the pass, carries an **intent** (the
recorded composition of the active DAG and its fingerprint) and lives until one of
**two closed outcomes**; the gap between the levels does not close the wave; the status
of the wave is durable, not derived.

There are exactly two outcomes (the owner's decision, a refinement of the same
amendment): **`completed`** — the recorded DAG is honestly approved as a whole, **by
the same predicate as the delivery gate**; **`obsolete`** — it is positively established
that the current composition of the active DAG differs from the one recorded in the
intent, with **both** compositions and the reason preserved. A composition that cannot
be established leaves the wave **alive** with `UNAVAILABLE` — the same rule as for a
request: only a positively established fact leads to a terminal outcome. The terminality
of **all** the requests does not close the wave — the recovery stays inside the former
`W`/`K` and grows `A`. An explicit operation of folding a wave is not introduced: it
would be a manual edit of the journal
(§I4).

Amendment of the same day (a review blocker, the owner's decision): **`completed` is
written by a successful delivery gate — as a journal effect.** The former wording named
the predicate and did not name the writer, and in the prescribed order of work **the
last `--approve-node` does not exist**: after the merge of the finalizing PR of the last
level the operator goes into the delivery, and there is nobody to notice that the
predicate has converged. The wave was never closed, and the next pass inherited the `W`
of the previous one — that is, `W` stopped meaning "one pass", for the sake of which the
whole amendment was written. This does not give the right to approve back to the
delivery, and the boundary is named directly: the gate **reads** the current DAG and the
common four-condition predicate, the status of the wave **does not take part** in the
admission decision, and the `completed` record is the fixation of an already established
fact. It is performed **idempotently and before** the branch, the commit and the PR; if
it was not persisted, the delivery refuses **without external effects** (the same
principle as in §I10). The wording "the closing of the wave is not a condition of the
delivery" is refined: it is not a **proof** of approval and is not read by the gate, but
a successful gate must fix the fact.

Amendment of the same day (the owner's answer to a review finding): the reconciliation
after a converged gate writes **both** outcomes of the wave's fate, not only `completed`.
A positively diverged intent gives `obsolete` — otherwise an established fact
would be thrown away exactly when it is negative. The order is declared
**normative**, in four steps: the gate over the current DAG → did not converge, a
refusal **without records** → converged, the open wave **is reconciled** (`completed` /
`obsolete` / nothing) → only after the durable record do the delivery effects begin.
The terminology is fixed separately: **the match of the intent is not a part of the
approval gate**, it is a bookkeeping reconciliation of a gate already passed. Hence also
the rule of reading the RC: `obsolete` describes **the former pass**, the RC — the
outcome of **the current call**. The objection "a refusal creates no effects" is removed
not by a concession but by the order: the record lives in step 3, that is, only on the
path of success.

In the same round `obsolete` is returned to §I12: the comparison is
its own (`current DAG` ↔ `wave.intent.dag`) and shares with §I8 only the **computer**
of the composition — §I8 answers the question about the previous delivery and on a new
workstream does not answer at all. `--approve-node` after `obsolete` is entitled to
start a new `W` by the same call.

By the same amendment (the owner's decision): **the identity of the merger is checked
exactly once** — when the fact of the candidate merge is established. The decision is
recorded durably together with `merged_by`, `merged_at`, the identity of the merge and
the **fingerprint of the authorization policy**; at a resumption
`authorized_approver_accounts` is not applied again, and its change affects only the
merges not yet classified.
The fingerprint is a mark of **equality** for the audit, not a cryptographic
proof; the form (a canonical hash of the sorted list, of the kind
`v1:<sha1>`) is left to the implementation, the name of the variable is stored next to it.
Phase 3 checks **the integrity of the recorded decision**, and
does not re-authorize the past with a new configuration: otherwise a configuration edit
would retroactively destroy an act that has already taken place. The argument is the
mirror of the one by which the reason of the terminalization is written durably and not
derived: there an edit of the list would **revive** a buried request, here it would
**bury** one that passed
(§I4, §I12).

By the same analysis three particulars of §I12 are closed: the `stale` cascade is
**recursive** (a change of status changes the file, and the file enters the pin of the
next level — a one-level cascade would itself create an unlawful state one level below);
the approval is delivered by a PR (in the wording of that day — by an accumulating
branch with a draft PR; by the amendment after the blocking review the candidate PR
became an ordinary one, because the merge is the act, and a draft is not completed by a
merge), and the calls of one step read the head of its branch, whereas the readiness of
the upstream is checked by `base`; the provenance of the correction PR is removed from
the mechanism, but **is not cleaned out of the old ledger records** — they are a lawful
historical state.

### I1. A new branch from a fresh base

A reissue creates a **new** delivery branch from the just pulled
`base_ref` and does not reuse the branch of the former delivery. The reason (the live
rounds 3–5 of PR devtools#161): `ensure_branch` on an existing branch rolls the tree
back to its content, and the spec is rendered from an outdated bundle.

The name: `spec/<ws-id>-tasks-v<N>`, where `N` is the ordinal number of the reissue
(the first → `v2`). `N` is derived from the history of deliveries in the ledger (see
I4), not from the existing branches: a branch could have been deleted after the merge.

### I2. Two identities: the artifact anchor and `content_anchor`

A reissue asks two **different** questions, and one value cannot answer
both:

- "are the delivered bytes identical" — a question about the **artifact**: whether
  those bytes went into the PR, whether that commit lies in the branch, whether the
  reconciliation converges;
- "did the **upstream** change in substance" — a question about the input: whether
  there is anything to reissue at all.

Therefore there are two identities, each with its own name and its own question.

**The artifact anchor** (`prospective_anchor` in the intent, `anchor` in
the completed revision) is the blob hash of the terminal node of the active DAG **in
the synchronized base**, exact, byte for byte. No delivery changes the bundle
(§I7), so exactly these bytes go into the pin of the delivered spec and exactly
they lie in base after the merge of the PR as well; an anchor computed over any other
state would not match base, and the gate would become fail-open. The artifact anchor
serves the intent, the check of the actual anchor blob against the recorded one (below
in this same §I2) and the reconciliation of the revision (§I3) — and only them.

**It is no longer prospective, and there is no shadow copy under it.** The shadow
copy existed exactly because the stamp is an effect: what had to be compared was the
POST-stamp bytes, and writing them to disk before the delivery was not allowed. No
delivery has the right to approve now (§I12), so post-stamp bytes do not exist
at all — the terminal node in base is already final, and the value is simply **read**.
The name `prospective_anchor` in the ledger is historical: the value stayed the same —
the expected anchor blob against which the actual one is checked; renaming a
durable field would mean breaking the resumption of intents recorded earlier.

What remains of the requirement "computed BEFORE the effects" is not tracelessness
(there is nothing left here to protect it from: reading a file has never been an
effect), but **pinning down**: the value must land in the intent before the branch, the
commit, the push and the PR, because the reconciliation of §I3 and the check "the actual
anchor blob equals the recorded one" rely on it. Hence also the irremovable requirement
on step 1 of the order: base must be synchronized BEFORE the read — otherwise what gets
pinned down is the blob of a foreign state of the tree.

The artifact anchor does not answer the question "did the upstream change" for **two**
independent reasons, and both survive the revocation of the stamp.

The first: the signature (`approved_by`/`approved_at`) lies INSIDE the compared bytes.
Two nodes with a verbatim identical body and identical pins, but with different
signatures, give different artifact anchors — and the question "did the content change"
has no right to depend on who signed and when. Historically this was
observed on live data (PR #165): the signature of the reissue was taken from the
correction PR, equality never occurred, and every `--supersede` would have spawned
`v3`, `v4`, … without a single edit of the upstream.

The second: the artifact anchor is the blob of ONE node, and §I5 asks about the **whole**
active DAG. The terminal node pins only its transitive closure, and
an edit of a node outside the closure would not get into its blob at all. This reason
has nothing to do with the signature, so the values do not merge into one under any
change of the signing rules (see §I5, "Why there are still two values").

**`content_anchor`** is the canonical hash of the active DAG from which **the signature
is excluded**. Not only the representation of the node itself must be signature-free:
its `upstream_hashes` in the canonical representation are recomputed from the same
canonical, signature-free representations of the upstream nodes. Otherwise the signature
leaks in a cascade through the pins, and `content_anchor` again answers the question
about the signature, not about the upstream. **Only `content_anchor` is used in §I5.**

The canonicalization must satisfy two requirements, and they are mandatory:

1. the result does not depend on **any** signature value in any node of the DAG —
   neither directly nor through the pins;
2. the procedure is one and the same at the moment `content_anchor` is written to the
   ledger and at the moment of comparison with it — otherwise an equal input will give
   different hashes, and §I5 will again never fire.

From (2) it follows: a change of the canonicalization procedure makes the old records
incomparable — they go through the compatibility case of §6, and are not compared by
the new rule retroactively.

**The definition of the canonicalization.** It is a part of the contract, not an
implementation detail:

- **the representation of a node** is the text of its file with
  `approved_by`/`approved_at` removed from the frontmatter and `upstream_hashes`
  replaced by the **canonical** blobs of the upstream nodes, that is, the `blob_sha1` of
  their own signature-free representations, computed by this same rule recursively (the
  traversal of the DAG is topological, so by the time of a node its upstreams are
  already computed). The second item is not an ornament: the real pin is computed from
  the bytes of the upstream file TOGETHER with the signature, and without the
  recomputation a change of the signature of one node would change in a cascade the pins
  of all who pin it — the signature would leak into the "content" exactly where
  §I5 must not see it;
- **the hash of the DAG is a manifest over ALL the nodes**, not the blob of the terminal
  one: the `blob_sha1` of lines of the form "`<node-id> <canonical blob>`", a line per
  node in the order of the DAG. The terminal node pins only its transitive closure, and
  a node outside the closure would not enter the hash, whereas "the hash of the active
  DAG" must cover the active DAG as a whole. Today the closure is complete in all four
  variants of `_dag_for` — but this is a property of the **data**, not of the
  definition, and the contract cannot rely on it;
- **`version` IS CUT OUT, `status` IS NOT** (the owner's decision of 2026-09-11).
  The keys are of a different nature, and they must not be confused:

  - `version` is the generation counter of the approval PROCESS, not a change of
    the substantive upstream. A repeated approval of the same bodies and the same
    canonical upstreams must not by itself create a new
    tasks revision, and before this amendment it did: a re-approval raises
    `version` by one (§I12, phase 1), and §I5 diverged with the content
    unchanged.

    **The migration debt does not belong here** (a refinement after review #191;
    the first wording of this line was wrong). A re-approval of a debt node
    adds `approved_content_hash` to it, and the canonicalization does NOT cut that —
    the value changes, and §I5 honestly sees the change. The records of that epoch
    go to `unavailable` anyway (the canonicalization is versioned below), so
    their behaviour is correct for ANOTHER reason. The amendment is needed by the
    workstreams already living by v2: there a re-approval of the same bodies is an
    ordinary thing (a recovery after `invalidated`, another merger), and a revision out
    of nowhere would be a payment for nothing.

    The exclusion concerns **only `content_anchor`**. In the artifact anchor
    (§I2) `version` is kept exact — that blob is the bytes of the node as
    they are; in the snapshot of the candidate request and in the checks of §I12 it is
    exact as well and grows exactly at the transition of phase 1. This is the same fork
    of two identities as the whole of §I2, and it must not be collapsed: one value
    answers "did the content change", the other — "are these the same bytes";
  - `status` stays, and not because it "matches by itself", but because it
    **carries work**: it affects the admissibility of the delivery, and the transition
    `approved → draft|stale|approval_pending` MUST change `content_anchor`.
    §I5 stands BEFORE the gate (§I2, steps 4–5), and had we cut out `status`, the
    traceless no-op would hide a real debt instead of letting the gate refuse.
    After a completed re-approval the status is `approved` again, and with the content
    unchanged the anchor converges;
- **the representation is taken from the same state of the bundle as the artifact
  anchor — from the synchronized base, as it is.** No shadow copy, no
  prospective stamp, no stub signature: all three existed only
  in order to compute the value over bytes that are not on disk yet.
  A delivery is not entitled to approve (§I12), so the bytes of the bundle are final
  by the moment of the delivery, and both values are read from one and the same place.

  Requirement (2) is met here, and met **through base**: both sides of the
  check describe the same bytes of the bundle in base — the recorded one computed them
  before the merge of its PR, the comparing one reads them after.

**The canonicalization is versioned: v1 and v2.** The amendment of 2026-09-11 changed
the procedure (`version` moved to the cut-out keys), which means the values of the two
epochs are **incomparable** — and this is not the same as "the content differs". They
must not be compared as equal, and as substantively different neither: neither of the
two statements is established, and pretending that we compared something is forbidden
by the same rule by which a collapsed outcome does not open the door (§I12).

- records **without a version mark** of the canonicalization are **ALWAYS v1**. The
  absence of the mark is read as v1, not as "the mark was forgotten": fail-closed,
  because any other reading declares the incomparable comparable;
- new records carry **v2**;
- a check of v1 against v2 gives `comparison: unavailable` — the same outcome as for
  a record without `content_anchor` at all (§6). The reissue goes the ordinary way and
  records v2;
- `unavailable` here is **one-time per RECORD, not per run**: the next
  delivery lays down v2, and from then on the comparison is ordinary. A repeat of a
  failed delivery does not make it an eternal `unavailable` — the value is not compared
  anew while the former record remains v1, and it stops being v1 exactly when the
  delivery reached the record.

The mark must be **a part of the value itself**, not a neighbouring field: a field
can be forgotten, and then the absence of the mark would become indistinguishable from
the absence of the rule. A value of the form `v2:<hash>` is self-describing — everything
that does not carry the prefix is v1 by construction.

**A legacy workstream after the cutover: RC 0 is no longer promised** (the owner's
decision of 2026-09-11). The rule in full:

- a `content_anchor` without the v2 mark gives `comparison: unavailable`;
- it **must not be compared** with v2 **either as equal or as changed**;
- therefore §I5 does not fire, and the path goes **to the gate of §I12**. If the active
  DAG carries `draft`/`stale`/`approval_pending`, a missing `approved_content_hash`
  or another debt — **RC ≠ 0, without a branch, a revision or a PR**; the diagnostics
  list the debt nodes and the approval procedure;
- **adding `approved_content_hash` automatically is forbidden.** It would be
  a retrospective legalization of bytes without an approval event: a value
  asserting "these bytes are approved" would appear where no approval of these
  bytes took place. The only road to `approved` is `--approve-node` and
  the human merge of the candidate PR (§I12), and for legacy it is exactly the same;
- after the full approval of the DAG a repeated launch performs a **one-time
  delivery** with `comparison: unavailable` and records the v2 baseline. The following
  launches without edits of the upstream again get a **provable** traceless no-op;
- **the diagnostics must call the unestablished unestablished.** In no
  branch is the text of a refusal or of an explanation entitled to say "the upstream
  has changed" — nobody established that. The correct fact: **"the comparison with the
  old canonicalization cannot be established"**. This is the same rule by which
  `UNAVAILABLE` does not terminalize a request (§I12) and a collapsed outcome does not
  open the door: substituting the established for the unestablished is forbidden equally
  in all three places, and especially here, where a wrong wording sounds plausible —
  for the reissue after it will indeed take place.

**Why not "restore and compare".** A particular legacy PR is sometimes still
available, and from it one can in theory restore the prospectively
stamped tree of that delivery. The contract **is not entitled** to build a general
invariant on this: there is no single provable path for all of legacy — some of the
records were computed over trees that do not exist in the history of the repository in
any commit (the stamp was laid down before the merge and did not get into base in that
form), some of the branches are deleted, some of the bases have moved. A check on live
data confirmed this as a class, not as a particular case: the recorded value is not
reproduced by the old form of the canonicalization, nor by the new one, nor on the base
of the moment of the record, nor on any commit of the bundle history. An invariant that
can be met only where one was lucky with the preservation of the branch is not an
invariant.

**The order of computation.** Both values are computed before any delivery effect
(branch, commit, push, PR, a record in the ledger), but **after the mandatory
synchronization of a clean base**. A git checkout is admissible and necessary here — it
is not a delivery effect; tracelessness (§I5) refers to `run.json`, not to the working
tree.

1. `checkout_and_pull(base_ref)` — the synchronization of a clean base (the tree
   is switched, this is expected; the dirty guard must pass BEFORE it);
2. the reconciliation of the revisions (§I3) and the check of the composition of the
   active DAG (§I8): both go by the facts of the ledger and git, they do not need the
   signature;
3. the `content_anchor` of the active DAG — signature-free, see above;
4. **§I5**: `content_anchor` equals the one recorded at the last completed delivery
   → a successful traceless no-op, exit; the ledger is not written at all;
5. only if the upstream has changed — **the approval gate** (§I12): every node of
   the active DAG must be **honestly approved** by all four
   conditions of the predicate (the status `approved`, a non-empty signature, converging
   upstream pins and a converging `approved_content_hash` — all in this same base).
   Even a single `draft`, `stale` or `approval_pending`, an `approved` with
   diverged pins or an `approved` with a diverged or missing
   self-hash (the migration debt) — fail-closed, before the branch, the ledger and any
   delivery effect. The gate is common to
   **any** delivery, including the first (§I12), and it only **checks**: none of them
   has the right to approve (§I7). In a reissue it stands here, after
   §I5, — see §I5 about the order.

   **The gate converged → the open wave is reconciled right here** (§I12, with the three
   outcomes there: `completed` on a matched intent, `obsolete` on a positively
   diverged one, nothing — if there is no live wave or its fate is already recorded).
   This is **a bookkeeping reconciliation of a gate that has already converged, not a
   part of it**: the gate itself reads only the current DAG and the predicate, and the
   status of the wave **does not take part** in the decision of this step at all. The
   record is **idempotent** and is performed **before** the branch, the commit, the PR
   and the record of the revision (steps 6–7), on the same ground on
   which §I10 writes the intent before a single network effect. If it could not be
   persisted, the delivery **refuses without external effects**, and a repeat passes
   steps 1–5 anew. The gate did **not** converge — no reconciliation happens at all and
   nothing is written: it lives only on the path of success;
6. `prospective_anchor = blob_sha1(<terminal node of the active DAG in base>)` —
   a read, not a computation: a delivery does not change the bundle, so the anchor bytes
   it works with are exactly those that already lie in the synchronized base;
7. the delivery; the commit carries **only** the tasks spec (there are no bundle files
   in it); the render carries the execution state over from the delivered spec in base
   (§I11) — this does not affect either value of steps 3 and 6, they are computed over
   the bundle.

The order is exactly this not for the sake of taste. The wording before 2026-09-10
allowed here the provenance of the correction PR ("without it the prospective stamp is
not computable") and produced a chicken-and-egg: to compute the anchor, the signature
is needed; to understand whether a delivery is needed at all, the anchor is needed. In
addition the provenance was self-confirming: the search went by the last commit that
changed the anchor file, and after a delivery that is the stamp commit of **our own**
past tasks PR — the reissue took its own previous delivery for a correction.

Both halves of the defect were closed separately, and both turned out to be needed —
but both are now downstream of a stronger rule. **The order** remains in force:
the question of §I5 is answered by `content_anchor`, which does not need the signature,
and the traceless no-op occurs before any **delivery effect** (there are network calls
on this path — the synchronization of base and the reconciliation of §I3, see §I5).
**No network resolution of provenance is left at all** (§I7): the reissue takes the
signature from no PR, because it does not sign — the source of the signature became the
merge of the node's candidate PR by an authorized account (§I12). There is nothing to
self-confirm; the lesson is kept in §7 as a rule for future contracts, not as a live
check.

**Both** values are written to the ledger: `content_anchor` — so that the next launch
can answer the question of §I5; the artifact `anchor` — so that the reconciliation can
answer the question of §I3. One does not replace the other.

The order above is laid out for a reissue, but the **definitions** of both values are
common: the first delivery records them by the same rule and from the same
synchronized base, only instead of steps 2–4 it has its own reconciliation by
the branch `spec/<ws-id>-tasks` (`deliver_for_run`), and the gate of §I12 is for it the
first check able to refuse. A reconciliation that accepts a delivery which this
call did not make still reads both values from the head commit of its PR, and does not
recompute them over the current base: for an earlier delivery the upstream could have
moved ahead of what was delivered, and a recomputation would declare "the upstream did
not change" falsely.

The actual anchor blob is read later, already inside the delivery — between the commit
and the push — and must match the one recorded in the intent. The former reason for a
divergence ("the actual stamp diverged from the prospective one") is **impossible**
after the revocation of the stamp: a delivery does not touch the bundle, and both values
are read from one and the same tree. The reconciliation has not become a tautology
because of this — it catches **a shift of the input between the check and the commit**,
and this is not one and the same event:

- `base_ref` is pulled anew or the tree is switched between steps 1 and 7;
- the working tree is dirtied — by an edit of the operator or by a neighbouring process;
- a bundle node is re-approved by a parallel run, and its blob moved already after
  the gate of §I12 said "approved".

All three leave the delivery with a pin to bytes that are no longer in the tree, and
after the gate of §I12 only this check observes them. It observes — **within
the blob of the terminal node**: it alone is checked, and an edit of a node lying
outside the transitive closure of the terminal one does not get into this blob by
construction — the check is blind to it regardless of the moment at which it is
performed. Such an edit is caught by §I8 (the check of the DAG composition) and §I5
(`content_anchor` is a manifest over **all** the nodes of the DAG); this is exactly why
§I5 keeps a manifest, not the blob of a single node. Today in the bundles of the
workspace the closure is complete in all the variants of `_dag_for`, and there are no
practical consequences — but this is a property of the **data**, not of the definition,
and the contract does not rely on it (the same argument is written above about the
manifest). Therefore the gate and the blob check answer different questions and both
are needed: the first — "is the approval presented", the second — "did the same bytes
of the terminal node survive until the commit".

### I3. Reconciliation of a revision: explicit transitions, identity matters more than the branch name

A match of the branch name is not enough — the branch could have remained from another
entry. A revision is reconciled by the pair "op state × PR state", and in every
case the **identity** is checked (what exactly is checked — below).

| Revision state | PR by its branch | base | Action |
|---|---|---|---|
| `completed` | OPEN | — | return the existing PR; `v<N+1>` is NOT created |
| `completed` | OPEN, the revision is withdrawn by a replacement (§I10) | — | the PR is NOT returned: this PR is subject to closing by the replacement step, control goes to the withdrawing revision |
| `completed` | MERGED | — | the delivery took place; the reissue is decided only by I5 |
| `started` | OPEN | `base_sha` matched | check the identity → continue (finish the commit/push) |
| `started` | OPEN | `base_sha` moved | **fail-closed** (the §I4 conflict, see below) |
| `started` | MERGED | — | check the identity → complete the op with this PR |
| `started` | no PR | `base_sha` matched | recovery by the steps of §I3.1 (the commit/push could have partially taken place) |
| `started` | no PR | `base_sha` moved | the revision is marked `abandoned`, the next `N` is started |
| any | CLOSED-unmerged, there is no forward link to this PR | — | **fail-closed**: the branch is rejected by a human |
| any | CLOSED-unmerged, there is a later revision with `replaces_revision: N` and `replaces_pr` = this PR | — | an expected state (§I10): the PR is closed by a replacement intentionally; the reconciliation goes to the withdrawing revision |
| any | the identity did not converge | — | **fail-closed** |

**What the identity checks.** Here and below the matter is the question "are these the
same bytes", that is, the **artifact** anchor (§I2); `content_anchor` does not take part
in the reconciliation. "Paths + the anchor pin" is not enough: they do not determine the
content of the spec (the same artifact anchor gives different bytes under another
`generated_at`). The intent (§I4) fixes the determining fields, and exactly they are
checked:

- `expected_generated_at` — the generation stamp fixed at the start of the
  revision (the render must use it, not the current time: otherwise
  a repeated entry will give different bytes for the same input);
- `tasks_blob` — the expected blob hash of the file `spec/<ws-id>-tasks.md` as the
  deterministic render gives it by the fixed fields — **including the carry-over of
  the execution state** (§I11): its input, the delivered spec, is fixed by the
  same `base_sha` as all the rest of the render;
- `head_sha` — is recorded **durably right after the commit is created and before
  `push`**: otherwise a crash between the commit and the push leaves the revision
  without the only fact by which it can be recognised in the remote branch.

**§I3.1. The commit and the record of `head_sha` are not atomic** (the owner's remark):
a crash between them leaves the commit in the tree with `head_sha: null`. Therefore
the recovery of a `started` revision without a PR is laid out by states, and does not
"continue from the step of creating the PR":

| `head_sha` | The fact in git | Action |
|---|---|---|
| `null` | there is no suitable commit | create the commit, durably record the SHA, then push |
| `null` | there is a commit (local or remote) with the expected `base_sha` parent, tree and `tasks_blob` | **accept it**: durably record its SHA, then push |
| `null` | there is a commit, but `base_sha`/tree/`tasks_blob` are not the right ones | fail-closed: a foreign commit in the branch |
| recorded | there is no remote branch | push **exactly this SHA** (do not recreate the commit) |
| recorded | the remote head matched | continue from the creation of the PR |
| recorded | the remote head differs | fail-closed: the branch was moved from outside |

A "suitable commit" is recognised by three facts of the intent at once: the parent
equals `base_sha`, the tree contains the spec with `tasks_blob`, and the spec file
itself carries `expected_generated_at`. A match of one fact is not enough.

The check: the `head` of the PR equals the recorded `head_sha`, and the spec file
delivered in it equals the recorded `tasks_blob`. A divergence of either is
fail-closed: under the same branch name there may lie foreign work.

**The I3×I4 conflict is resolved explicitly** (the owner's remark): for `started` + an OPEN PR
+ a moved `base_sha` it is **not allowed** either to continue the old PR (it is
derived from another base) or to silently start the next revision (two open PRs would
remain, and the closing of the old one would later fall under the eternal
`CLOSED-unmerged` → fail-closed).
The rule: **fail-closed with the operator's resolution** — the reissue refuses and
names the open PR; the operator closes/abandons it explicitly
(`--abandon-revision <N>`, which moves the revision into the terminal
`abandoned` and fixes the reason), after which the next revision is started.
The terminal statuses of a revision: `completed` and `abandoned` — and **only they**.
There is no `superseded` status: moving an already terminal record into another state
would be a mutation of the journal (the owner's remark). Instead the **new** revision
carries the field `supersedes: <N>` — the link is directed forward, the old records are
untouchable, and the `abandoned` reason is kept forever.
`CLOSED-unmerged` at a revision in the `abandoned` status is an expected state, not a
refusal.

**A withdrawal is read forward, not rewritten backward.** `CLOSED-unmerged` at
a revision whose delivery is `completed` is the second expected state: this is what
a PR looks like when closed by the replacement of §I10. Without this exception the row "any |
CLOSED-unmerged → fail-closed" would catch an intentionally closed PR and poison
the workstream forever — the very dead end for the exit from which §I10 is introduced.
The exception is recognised **only** by the forward link: a PR of revision N closed
without a merge is expected if and only if there is a **later** revision in the ledger
with `replaces_revision: N` and `replaces_pr` equal to the number of this PR.
The link itself is sufficient — the status of the withdrawing revision does not matter:
a recorded intent of replacement explains the closing regardless of whether that
revision reached the end. Hence also the requirement on a withdrawing revision that
itself turned out `abandoned` (for example, because of a shift of base): the next
revision, started to take its place, **must carry over** `replaces_revision`,
`replaces_pr` and `replacement_reason` — the replacement is not performed, the
obligation remains, and a loss of the fields would bring the trap back. The only
exception is a **merged** `replaces_pr`: then there is nothing to withdraw, the
obligation is discharged, and revision N is again considered a delivery (see §I10, "The
withdrawn PR is merged while the replacement is not brought to the end").

The check must look at the forward links and **has no right** to mutate
record N: marking v3 as "withdrawn" would mean rewriting the journal of a completed
operation — exactly what §I4 forbids and what is already rejected for `abandoned`
(there is no `superseded` status for the same reason). Revision N stays verbatim
as it was recorded; the question "why is its PR closed" is answered by a later
record.

### I4. A completed op is not overwritten

The `op_complete("tasks-deliver", …)` of the former delivery **stays unchanged**.
A reissue adds a separate history record — a revision:

```
# v1, untouchable
ops["tasks-deliver"]    = {status: completed, pr: 392,
                           anchor: <blob>, content_anchor: <canon>}
# the reissue
ops["tasks-deliver-v2"] = {status: completed, pr: 4xx,
                           anchor: <blob'>, content_anchor: <canon'>}
```

A completed revision carries **both** identities of §I2: `anchor` — the artifact one,
for the reconciliation; `content_anchor` — signature-free, for the §I5 of the next
reissue.

The form of the revision key is `tasks-deliver-v<N>`, the same `N` as in the branch
name (I1). From here `N` for the next reissue is also derived: the maximal existing
plus one. A failed reissue leaves its revision in `started` and does not
touch the previous ones — a repeated entry resumes it (write-ahead, as everywhere in
the ledger).

**`op_start` fixes the intent in full.** Without this, after a crash or a shift of
base one cannot tell "the same supersede is being resumed" from "another one begins".
The following is recorded:

```
ops["tasks-deliver-v2"] = {
  status:                "started",           # → completed | abandoned | superseded
  revision:              2,
  branch:                "spec/<ws-id>-tasks-v2",
  base_sha:              "<sha of base_ref at the moment of the start>",
  prospective_anchor:    "<artifact blob, §I2>",
  content_anchor:        "<canonical signature-free hash of the DAG, §I2>",
  tasks_version:         <the version the spec will get, §I6>,
  dag:                   ["00-charter.md", …],   # the active DAG
  dag_source:            "previous_delivery" | "derived_from_spec" | "unavailable",  # §I8
  supersedes:            <M> | null,   # the last MERGED delivery; the link is
                                       # forward, the old records are not mutated
  replaces_revision:     <N> | null,   # §I10: the withdrawn unmerged
  replaces_pr:           <number> | null,   #      proposal and its PR
  replacement_reason:    "<reason of the withdrawal>" | null,   # §I10, mandatory at a replacement
  expected_generated_at: "<generation stamp, §I3>",
  tasks_blob:            "<expected blob of the spec, §I3>",
  head_sha:              null   # filled in durably right after the commit, BEFORE the push
}
```

**The replacement fields (§I10) are a part of the intent, not a tail of the
operation.** At an ordinary reissue all three are empty. At a replacement they are
recorded **together with all the rest of the intent and before a single network
effect**: `replaces_pr` is the fact by which §I3 distinguishes an intentionally closed
PR from one rejected by a human, and it must be recorded **before** this PR is closed,
otherwise a crash between the closing and the record will leave the workstream in a
state that the reconciliation must interpret as fail-closed. `supersedes` at a
replacement points not to the withdrawn revision but to the last **merged** delivery:
the bytes of the withdrawn proposal are not in base, and there is nothing to inherit
from it. `replacement_reason` is mandatory on the same ground as `--reason` at
`--abandon-revision`: the reason of the decision is stored forever, because the decision
outlives both the session and the operator's memory.

A resumption checks the intent against the fact. `base_sha` moved (the check goes in
step 2 of the order of §I2) or `prospective_anchor` was recomputed differently (step 6;
after the revocation of the stamp this check does not require provenance and is
available in the same place as all
the others) — this is already **another** reissue: if
the old revision has no open PR, it is marked `abandoned` and the next `N` is
started; if there is an open PR — fail-closed until the operator's
`--abandon-revision` (§I3). A silent continuation under the same key is
forbidden.

**A repeat is determined by the intent, not by the facts of the forge.** Everything
that determines the bytes of the delivery the revision carries itself:
`expected_generated_at`, `tasks_version`, `branch`, `dag`. The fields `approval_pr` and
`signed_nodes` are **no longer** in the intent — they carried the provenance of the
stamp, and the reissue has no stamp left (§I7). Along with that the class of divergences
for whose sake `signed_nodes` was recorded durably disappeared as well: a changed answer
of the forge (the PR was supplemented with a commit, the composition of the files
shifted) no longer affects the bytes of the delivery in any way — it does not touch the
bundle.

The revision does not carry the node statuses in a separate field and must not: they
are entirely determined by the content of base, and base is fixed in the intent as
`base_sha` and is checked at a resumption. Base moved — this is already another reissue
(see above), and the gate of §I12 is recomputed together with everything else.

**Intents recorded before 2026-09-10 are not resumed.** A revision in the status
`started` that carries `signed_nodes`/`approval_pr` computed its
`prospective_anchor` over the **stamped** tree; to continue it means
to deliver a stamp that the contract no longer allows, and not to continue means
to diverge from the recorded anchor. Neither of the two outcomes will do,
so such a revision is fail-closed with a procedure:
`--abandon-revision <N> --reason "stamp-epoch intent"`, then the ordinary `--supersede`.
The completed
(`completed`) records of that epoch are untouchable and are read as before: their
`anchor` and `content_anchor` answer the same questions (§I2, §6), and the fields
`approval_pr`/`signed_nodes` stay in them forever — this is a record of how
the delivery of that epoch worked, not a violation of the new rule (§I7). Cleaning them
out retroactively would be a mutation of the journal, which §I4 forbids exactly as it
forbids rewriting the status of a completed revision.

**The rule is wider than revisions.** The same ban covers the records of §I12: the
terminal status of a request with a reason, the closed outcome of a wave
(`completed`/`obsolete`) and **the decision on the authorization of the merger**
(`merged_by`, `merged_at`, the identity of the merge and the fingerprint of the
authorization policy by which the decision was taken). All three are
records of what has taken place, not a cache of the computable, and recomputing them by
today's configuration is the same mutation of the journal, only performed not by hand
but by logic. The argument in both directions is analysed in §I12: an edit of the list
`authorized_approver_accounts` is not entitled retroactively either to revive a buried
request or to bury one that passed.

### I5. An equal `content_anchor` → a successful traceless no-op

What is compared is **`content_anchor`** (§I2), not the artifact anchor. The reason
is direct: §I5 asks about the **upstream**, and `approved_by`/`approved_at` are
approval metadata, not the upstream; in addition the artifact anchor covers a single
node, and the question is about the whole active DAG (both reasons — §I2).

A historical reservation, so that it is not read as being in force: before the
revocation of the stamp the equality of artifact anchors was unreachable **in
principle** — the signature of the reissue knowingly differed from the signature of the
previous delivery, and §I5 would never have fired by it. Now that a delivery does not
sign (§I7), the equality is reachable, and §I5 by the artifact anchor would "fire" —
simply answering the wrong question and not over the whole DAG. The error would turn
from a loud one into a quiet one; the choice of the value does not change because of
this.

If the `content_anchor` of the active DAG **equals** the `content_anchor` of the last
completed delivery, the reissue is not performed: the upstream did not change,
there is nothing to reissue. This is **a success, not a refusal**: RC 0, the message
"the upstream did not change — a reissue is not required". Neither a branch nor a PR is
created; the ledger is not written at all — neither `started` nor a new revision. The
promise is exactly this and no wider: **there are no delivery effects** — a branch, a
commit, a PR and a record in the ledger. The absence of network calls cannot be
promised, and the former wording was wrong here: before §I5, by the very order of §I2,
go the synchronization of base (step 1) and the reconciliation of
§I3, which asks for the facts of the forge (step 2).

**What exactly "tracelessness" promises.** Not "the ledger is not touched at all", but
**the no-op does not add records of its own**: neither `started`, nor a new revision,
nor any field in its own name. The records made by the **reconciliation** of §I3 at
step 2 are a lawful trace of another step: it durably moves the found revision into
`abandoned` and does so **before** §I5 and regardless of whether it fires or not.
Attributing them to the no-op is wrong: on the path where the reissue goes further they
would have happened exactly the same way.

Hence the verifiable wording: the snapshot of `run.json` before and after the call
matches byte for byte **on a workstream where the reconciliation had nothing to do**;
where it had, the difference is limited to its own transitions. The former wording
promised the former unconditionally and was wrong exactly in the case when the
reconciliation found something — the same thing that devtools#171 describes in plain
text.

**§I5 stands BEFORE the gate of §I12, and this is a deliberate order** (confirmed
by the owner separately at the introduction of `approved_content_hash`). The argument:
the gate of §I12 protects the **delivery**, and where there will be no delivery, there
is nothing to protect; turning "I do nothing" into RC 1 means demanding a human approval
for the sake of an operation that will not change a byte anyway. Fail-open does not
arise here by construction — no branch, no PR, no record.

~~A workstream in whose active DAG there lies a `draft` or `stale` node or a node with
the migration debt (without a self-hash, §I12), but whose upstream has not changed since
the last delivery, ends with a traceless no-op, not with a refusal.~~ — **the list is
lifted** (the amendment of 2026-09-11, the second cleanup): the struck-out debts do NOT
reach the no-op, and this follows from the canonicalization itself, not from a separate
decision. Which ones do reach it — the block below, which is also the sole place where
the composition is defined.

**Which debts §I5 is able to hide at all — THE ONLY PLACE.** The composition
of the blind zones of §I5 is defined here and only here. All the other places of the
contract, of the docstrings and of the tests **refer** to this block and call the
classes by name ("class 1 — the cut-out", "class 2 — the substituted"); they are
forbidden to retell the composition in their own words.

The ban is not stylistic, and it is taken from the code: we obliged two computers of one
predicate to be reduced into `read_dag_state` exactly because they will diverge silently.
A retelling is the same second computer, only in text, and it drifts the same way.
The price has already been paid four times: one and the same decision was cleaned out in
four entries, and every time there remained places that retold the former wording —
including places edited by the same patch. The name of a class in addition **breaks
noticeably**: a non-existent "class 3" is seen at once, whereas "the only class"
looks meaningful under any number of classes.

The rule of the check is by a predicate, not by proofreading: a number or the word "only"
next to "debt" and "no-op" outside this block is a defect by construction.

The inference itself: §I5 is blind exactly to what the canonicalization **cuts out or
REWRITES** — there are no other zones, everything it takes from the file as is
moves the value, and a moved value does not let through to the no-op.

The first wording of this inference (2026-09-11) said "cuts out" and obtained one
class instead of two. The error is not in the enumeration but in the criterion itself:
the canonicalization does THREE different things with a field, not two — it keeps, cuts
out and **substitutes** (`upstream_hashes` are replaced by the canonical blobs of the
upstreams, computed recursively). A substituted field does not get into the value
exactly as a cut-out one does not, and the difference between them is only in the way
in which it turns out not to be there. The full analysis of the error is at the end of
this block.

Hence by name:

- `draft`, `stale`, `approval_pending` — the canonicalization takes `status` as is,
  the node moves `content_anchor`, §I5 is silent, the call reaches the gate (see
  the table of §4);
- a diverged `approved_content_hash` — the value is inside the canonical bytes,
  with the same outcome;
- the **migration** debt (`approved` without `approved_content_hash`) — does not reach
  the no-op for ANOTHER reason: for a workstream of that epoch the recorded
  `content_anchor` belongs to the canonicalization v1, the comparison with v2 cannot be
  established, §I5 does not fire at all (the block "A legacy workstream after the
  cutover" below). A manual removal of the field itself also changes the bytes of the
  node and therefore the value;
- **class 1 — the cut-out:** an `approved` node with an empty or erased signature.
  The canonicalization cuts `approved_by`/`approved_at`, the value does not move, §I5
  honestly answers "the upstream did not change" — and it is right, the content of the
  upstream is indeed the former one. The debt is real nevertheless: the contract does
  not let "approved" without an approver through (§I12);
- **class 2 — the substituted:** an `approved` node with diverged
  `upstream_hashes`. The recorded pin does not get into the canonical bytes at all —
  it is replaced by the canonical blob of the upstream — so to §I5 a divergence of the
  pin is invisible. The gate, on the other hand, checks the recorded pin against the
  **raw** blob of the upstream file and sees the debt. The two procedures look at
  different values intentionally (§I2: one answers "did the content change", the other
  "are these the same bytes"), and the price of this fork is exactly this invisible
  class.

Two classes, not one, and they are **coupled**: erasing the signature of a non-terminal
node changes its RAW blob, and therefore diverges the pin of everyone who pins it.
One and the same input therefore usually produces both debts at once — the signature at
the upstream and the pins at the downstreams.

Both classes are the reason why the no-op has the duty below: to name
the debt nodes. The duty is not decorative and does not address an empty set.

**The analysis of the error of the first wording** (review #194, left intentionally).
Not only the inference was false, but also the premise under it — the one that lived in
§I12: "the canonicalization does not cut the pins, and a debt node moves
`content_anchor` itself". "Does not cut" and "does not enter the value" are different
things: the pins are substituted, so they do not get into the value. The premise is
lifted there, and analysed here, because to lift the inference while leaving the premise
means leaving the reader everything needed to derive the lifted one anew — and to be
right by the text.

We deliberately replaced the lists with an inference, and the argument was correct: a
list goes out of date silently, an inference catches the next instance by itself. But
this trade has a reverse side, which the first wording duly presented: **a false
inference is worse than an outdated list**. An incomplete list is seen as incomplete and
invites a check; an inference looks proven and closes the question. Hence the rule,
which is worth more here than the amendment itself: **for an inference that replaced a
list, the check must be stricter than it was for the list** — a list errs by
one element, an inference at once by the whole class.

~~Separately this matters for the migration debt: **every** workstream approved before
2026-09-10 has it, and should the gate come before §I5, any
idle `--supersede` on any such workstream would answer RC 1 instead of
the honest "there is nothing to reissue".~~ — **the justification is lifted** (the
owner's decision of 2026-09-11), and lifted exactly as a justification: the order "§I5
before §I12" itself remains in force, it is the argument under it that became wrong.

What changed: the argument was correct **while the order of the checks was the sole
obstacle**. Then §I5 did fire on a legacy workstream — the recorded
`content_anchor` converged with the current one, and an idle launch honestly answered
"there is nothing to reissue". With the versioning of the canonicalization (v1/v2,
below) the value of a legacy record became **incomparable** with the current one, and
incomparability is not equality: on such a workstream §I5 does not fire **at all**, and
it reaches the gate not because of the order of the checks but because there is nothing
to compare with. The RC 0 promised here became unreachable not by a decision but by
construction; to keep the argument would mean promising an outcome that the path does
not give. The full rule and the route of legacy are in the block "A legacy workstream
after the cutover" below.

The no-op has a duty all the same: if
there are debt nodes in the DAG, the message must **name** them — the operator learns
about the debt at the same time as asking about the reissue, not at the next
launch. Printing does not violate tracelessness: it does not touch `run.json`.

**A wave of repeated approval is by itself NOT a reason for a reissue**
(the owner's decision of 2026-09-11; the former wording asserted the opposite).
The canonicalization cuts out `version`, so a re-approval of the same bodies under the
same canonical upstreams leaves `content_anchor` the former one — and §I5 honestly
answers "the upstream did not change". This is exactly the subject of §I5: it asks about
the CONTENT of the upstream, and the generation of the approval is a fact about the
process, not about the
content.

A reason for a reissue remains a change of the content: an edit of the body of a node,
the appearance or departure of a node from the composition, a shift of the canonical
upstreams. A transition of a node into `draft`/`stale`/`approval_pending` changes
`content_anchor` as well (`status` is not cut out), but it is not obliged to give a
no-op either: such a workstream reaches the gate and gets a refusal with a list of the debt
nodes — see below.

What is essential is what §I5 does NOT see and why: neither the signature (a fact about
who performed the act and when), nor `version` (a fact about the generation of the act).
Both values describe the approval process, not the upstream, and both are cut out by one
procedure.

**Why there are still two values.** The revocation of the stamp removed the reason that
separated them historically (the signature of the reissue knowingly differed from the
signature of the previous delivery, §I2) — but not the one that keeps them apart in
substance. `content_anchor` is a manifest over **all** the nodes of the active DAG; the
artifact anchor is the blob of **one**, the terminal one. An edit of a node outside the
transitive closure of the terminal one will not get into the artifact anchor at all, and
§I5 asks about the whole DAG. This reason has nothing to do with the signature and will
not disappear under any change of the signing rules. On the other hand, §I3 needs
exactly the **exact blob** — the delivered spec is pinned by it, and the manifest does
not answer this question. To merge them would mean bringing back exactly that
construction "one value for two questions" which §7 analyses as a deferred defect.

**Why the canonicalization still cuts out the signature.** The argument is not that
the signatures now "diverge by themselves" (with §I12 alive a repeated signature without
an edit of the content does not arise at all — a repeat over an honestly approved node
is a no-op). There are two arguments, and both remain in force.

The first is procedural and rigid: the `content_anchor` records already lying in
the ledgers are computed signature-free. Requirement (2) of §I2 orders comparing by the
same procedure by which they were written; should the canonicalization start seeing the
signature — all the former records would become incomparable and every existing
workstream would go into the compatibility case of §6, that is, into a reissue without a
check. The price of changing the rule here is incommensurable with a benefit that does
not exist.

The second is on the substance of the question: §I5 asks about the **content** of the
upstream. Letting provenance into the answer means again allowing the fact "who signed"
to decide whether a delivery is needed — the same class of defect that the contract
repairs, only from the other side. Today, under the uniform rule of §I12, the signature
changes together with the content almost always — but "almost always" is not an
invariant but a property of the current configuration; the migration debt (§I12) already
gives a live counterexample: for bundles approved by the former stamp the signature is
synthetic, and, as it turned out, it does not cover the own bytes at all. The contract
is not entitled to rely on a property of today's data instead of the definition (§I2,
the same argument about the completeness of the closure of the DAG).

The carry-over of the execution state (§I11) does not hinder this comparison and cannot
hinder it: it changes the bytes of the tasks spec, and `content_anchor` is computed over
the nodes of the bundle, which the tasks spec does not enter. The question of §I5 is
about the upstream, and the answer is taken only from the upstream.

### I6. A monotonic version of the tasks spec

`version:` in the frontmatter of the reissued spec is strictly greater than the version
of the previous delivered one (read from `spec/<ws-id>-tasks.md` in the fresh base). A
reset to `1` is inadmissible: the version is a counter of the generations of the
document, not a counter of the calls of the render.

There is one exception and it follows from the same rule: **there is no delivered spec
in base** — the state "there is no successful delivery" (NSD, §I10). Then a previous
generation of the document does not exist, and the version is `1`. The number of the
rejected proposal is repeated here deliberately: two proposals are distinguished by
the revision and `replaces_*`, not by the version; exactly one of them will get into
base (the spec of 2026-09-28 §3.1).

### I7. No delivery signs

**The rule.** Neither the first delivery, nor a reissue, nor a replacement writes
`approved_by`/`approved_at` into any node of the bundle, changes any
`status`, or recomputes any pin. The bundle files do not enter the delivery commit
at all: it carries exactly `spec/<ws-id>-tasks.md`. Everything a delivery does
with the bundle is **read** it: it computes `content_anchor` (§I5), passes the approval
gate (§I12) and takes the anchor blob for the pin of the spec (§I2).

The former wording of §I7 ("the stamp of a correction — by the correction PR, per
node") with its whole table "node status × `signed_nodes`" is **revoked entirely** by
the owner's decision of 2026-09-10, and by the same decision the right of the first
delivery to stamp the bundle on the fact of the merge of the bundle PR is revoked too
(devtools#110 is revised in this part). They are revoked not because they were written
down wrongly, but because they solved the wrong problem: both looked for **whose**
signature the mechanics should put — whereas the mechanics must not put a signature in
anyone's name. The source of the signature is now one and it is human (§I12), and §I7
turned from a rule about the signature into a ban: a delivery has no source of a
signature.

**The stamp is replaced by a check — this is its heir.** Where
`stamp_bundle_approved` CREATED the approved state, a delivery now
REQUIRES it. The check — the gate of §I12 — is a part of the contract of any delivery
and is performed before a single effect of it: every node of the active DAG must be
honestly approved by all four conditions of the predicate of §I12 (the status
`approved`, a non-empty signature, converging upstream pins, a converging
`approved_content_hash` — all in the same base). This is not "a remnant of the stamp"
and not a weakened version of it: the stamp brought the tree to the needed form and
therefore could not tell "already approved" from "approved by us just now", and the
check makes exactly this distinction its subject.

The replacement of one by the other changes both the price of an error and its
direction. The stamp, on meeting an unapproved node, brought the delivery to the end and
left a lie in the artifact; the check, on meeting the same node, stops the delivery
before the branch, the commit and the PR and names the procedure. Fail-open turned into
fail-closed without a single new concept — simply because the operation changed its
sign.

**What became of the provenance of the correction PR.** The only consumer of the number
of the correction PR was the signature of the stamp. There is no signature — there is no
consumer. Hence the decision: the provenance of the correction PR **leaves** the
contract, and does not move to the ledger as a journal fact. The argument is not
economy: the `approved_by`/`approved_at` of every node already answer the question "who
approved these bytes", and answer per node, honestly and in place — in the bundle
itself. A record `approval_pr` next to them would be **a second answer to the same
question**, and two answers to one question diverge; §7 analyses this class of defects
under the name "one value for two questions", and there is no reason to start its mirror
version voluntarily. In addition the resolution of provenance cost a fail-closed on
ambiguity (zero or more than one candidate) — a price justified only while an invariant
stood behind it.

**The same with the provenance of the bundle PR.** The fact of its merge
(`mergedBy`/`mergedAt`) stops being an approval event, and therefore stops being an
input of the delivery: the refusal "PR #N has no mergedBy/mergedAt — the bundle is not
merged" leaves the first delivery together with the stamp it served. One meaning of the
merge of the bundle PR remains, and it is not about the signature: without it the bytes
of the bundle are not in base, and the delivery has nothing to read. This meaning is
checked by itself — the composition of the bundle and the gate of §I12
read base.

Hence the following become dead, and this is a consequence of the rule, not a separate
decision:

- `stamp_bundle_approved` entirely — together with `restamp_nodes` and the whole
  per-node policy inside (`_require_preserved_signature`, `_PRESERVING_STATUS`,
  `_SIGNATURE_BEARING_STATUSES`, `_UNSIGNED_NODE_PROCEDURE`);
- `_shadow_stamped` and the stub signature `_CANON_SIGNATURE`: the shadow copy
  existed in order to compute the value over bytes that are not on disk
  yet; such bytes no longer exist (§I2). `_prospective_anchor` degenerates into
  a read of the anchor blob from base, and `_content_anchor` — into the
  canonicalization of base; `_delivered_content_anchor` for the same reason stops
  stamping the tree of the head commit and simply canonicalizes it;
- `approved_by`/`approved_at` in the signature of `deliver()` and their computation in
  `deliver_for_run` (`ops.pr_facts` of the bundle PR for the sake of
  `mergedBy`/`mergedAt`);
- `_resolve_correction_pr`, `_search_correction_pr` and all its mechanics
  of excluding the own deliveries (`_own_delivery_prs`,
  `_ledger_delivery_prs`), the type `Correction`;
- the flag `--approval-pr` and its guard in the argument parsing;
- the intent fields `approval_pr` and `signed_nodes` (§I4);
- the lines of the delivery PR body about "the stamp of the bundle statuses (N files):
  approved_by = mergedBy …" — they describe an effect that does not exist.

The list is long, and this is expected: all of it is about the creation of the approved
state, which is no longer entrusted to a delivery. One check takes its place.

**The removal is addressed to the mechanism, not to the journal.** The old ledger
records are not rewritten, and the fields are not cleaned out of the completed
revisions: a revision delivered before 2026-09-10 carries `approval_pr` and
`signed_nodes`, and this is **a lawful historical state**, not a violation of the new
contract. A reader of the contract, on meeting them in `run.json`, must read them as a
record of how the delivery of that epoch worked; the journal of facts is not mutated
(§I4), and a rule revoked today does not make yesterday's record false.

**The audit does not suffer from the removal — it stops being duplicated.** Who approved
the exact bytes and when is stored by the node itself (`approved_by`/`approved_at` plus
the pins, §I12); which bytes the delivery read is fixed by `base_sha` and both
identities of §I2; what exactly changed the repository stays in the history of Git and
of the PRs. The number of the correction PR no longer affects any decision of the
mechanics, so storing it next to the signature would mean keeping a second source of
truth about the same thing — and it would diverge from the first at the very first
divergence of the facts of the forge and the bytes of the bundle.

**What keeps its meaning.**

- **The invariant of the truth of the signature** — keeps it, and in a stronger form.
  The former wording forbade taking the signature from a PR that did not deliver
  the correction, and especially — from the own past delivery. The new wording
  forbids taking the signature **from any PR** and at **any** delivery: the signature
  is put by the human who performed the approve (§I12). The former bans are particular
  cases of the new one.
- **The argument "re-pinning is not an approve"** — keeps it, and it is exactly what
  holds §I12. A mechanical update of `upstream_hashes` is not an approval event; from
  here it also follows that the mechanics are not entitled to re-pin a node while
  keeping a foreign signature — that is, exactly what the revoked stamp did.
- **The meaning of the status `stale`** — keeps it and is strengthened. `stale` means
  "the upstream has changed, the content of the node is the former one". The former
  wording derived from here the right to keep the signature and extinguish the status;
  the owner **revoked** this consequence: the fact that the content of the node did not
  change does not make the former approval a statement about the new pins. `stale` is a
  debt of a human repeated approval, and it is extinguished only by an act of approve
  (§I12).
- **The correction PR as a fact for a human** — keeps it, but outside the
  contract. The operator still learns from it what exactly changed and
  why the workstream has to be reissued; the contract does not search for this number,
  does not check it and does not record it, because none of its rules stands on it any
  longer.
- **The lessons of §7** — are kept verbatim as lessons. The self-confirming check
  "the PR touched X" and a rule written for one state of the input are material
  for future contracts, not live checks of this one.

**The open question of §I7 is closed by disappearance.** The former wording did not
decide whether the `version` of a node grows at the transition `stale → approved`
outside `signed_nodes`. The cell no longer exists: the mechanics do not make such a
transition at all, and for the transition that a human makes the answer is given
directly — `version + 1` always (§I12).

### I8. "The same active DAG" is a checkable statement, not a declaration

§2 requires that a reissue go by the same active DAG as the original delivery.
The record `dag` in the new revision fixes a **choice**, but proves nothing —
therefore the DAG must be **derived from the previous delivery and checked**:

- if the previous revision carries `dag` — the new one must match it;
  a divergence is fail-closed ("the reissue changes the composition of the DAG — this
  is not a reissue but another delivery");
- if the previous revision does not carry `dag` (legacy v1), it is derived from
  **the delivered spec in base** and the composition of the bundle directory: the
  result must **exactly match one of** `_dag_for(None)`, `_dag_for(3)`, `_dag_for(4)`,
  `_dag_for(5)`. Exactly an exact match, not "a prefix of the current DAG":
  `--legacy-bundle=5` is a separate variant with its own terminal node
  (decomposition pins only design), not a slice of the full DAG. Exactly one variant
  matched → it is the active DAG of the previous delivery, and further the check is as
  usual; zero or more than one matched → the derivation failed;
- the derivation failed (there is no spec, the frontmatter cannot be parsed) → the
  compatibility case (§6) with an explicit record `dag_source: "unavailable"` in the
  revision: the journal fixes that the composition was not checked, not that it
  matched.

### I9. No automatic merges

A reissue opens a PR and stops. The merge is human (the tasks spec is
executable: its approve is the sanction for execution). The same holds for the approve
PRs of §I12, and there the argument is stronger and differs by PR. **The candidate PR**:
its merge **is** the act of approval, so only a human from
`authorized_approver_accounts` is entitled to merge it — a merge from an account outside
the list does not create a signature at all. The rule "a human merges" is normative
here: the mechanism checks the account, not the presence of a human behind it, and
checks it **once** — at the moment the fact of the merge is established, recording the
decision durably (§I12).
**The finalizing PR**: it only transcribes the signature that has already taken place
into the node. The difference from the candidate is not in **who** is allowed to merge,
but in **what the merge means**: for the candidate — the act of approval, for the
finalizing one — a record of what has already taken place. No statement of the contract
follows from the merge policy of the second: the acceptance of the request checks the
bytes of the envelope in base against the record, not the identity of the merger — and
the signature stays the same under any merger.

*Amendment of 2026-09-14 (ADR-ECO-011 D5, the owner's decision following the live
acceptance of E1 — 12 human merges per bundle).* The former wording took
the finalizing PR out from under the agent merge "the same as the candidate" and
required a merge by an account from `authorized_approver_accounts` — this statement is
**withdrawn**. The candidate PR is still always a human (the act). The finalizing PR **is
merged by the agent by default** (ai-prosto, `merge-pr.sh`, in the same call of
`--approve-node`, without a review verdict — the envelope of three fields is checked by
the acceptance itself); a human merge of the finalize is a **setting**, not a form of
the branch: `Мерж: человек` (that is, "merge: human") in the CLAUDE.md
of the target repo or the ecosystem `merge_policy`, in which case the mechanics
put the label `human-merge-required` and wait. The run's declaration
`merge_authority: human` does not extend to the envelope (it is about the merges of
the result of the run). A refusal of the harness in an agent merge is not an error: the
PR stays for a human (`make human-merge` — the same act by a command, ADR-ECO-011 D6),
the request is alive; only code 2 of the harness is transient (the network, the fact is
not established — UNKNOWN of the forge): it is repeated with a pause in the same call,
code 3 (the guard) is not, and the next call with an open finalize under the agent
policy tries the agent merge again (the form gate is idempotent, the head is
pinned), and does not wait for a human. `human-merge.sh` itself is an authority-root
path. The base at an agent merge of the envelope is **not pinned** intentionally:
`--expect-base` is checked against the `baseRefOid` of the PR at the forge — a snapshot
of the base at the moment it was opened, which does not move without update-branch — and
any neighbouring merge into base would make the envelope unmergeable under `MERGEABLE`
(devtools#223); the race "the body of the node is edited between the check and the
merge" is caught after the fact by the check of the bytes (the request is invalidated,
the node is re-approved by a new candidate) — the same class as for a human merge by the
button and for S7.

### I10. The replacement of an unmerged proposal

A revision that delivered a defective PR is a state from which the contract until now
gave not a single way out. The live case: the workstream
`verify-first-file-scope-group-targets-20260908`, revision v3, PR
spec-runner#408 — the delivery took place (`completed`), the PR is open, and two nodes
of the bundle received a false signature (the bug devtools#172: the stamp put the
signature unconditionally at a transition of the node status). Such a PR must not be
accepted. And there is nothing to replace it with either:

- **to close the PR by hand** — the reconciliation of §I3 checks the state of the PR
  **before** the `completed` shortcut, and `CLOSED-unmerged` gives fail-closed. Closed
  once — the reissue of the workstream refuses forever;
- **`--abandon-revision 3`** — is forbidden on a terminal status, and the ban is
  right: a completed delivery is a fact, and to erase it would mean lying in
  the journal;
- **to leave it as is** — the row of §I3 "`completed` | OPEN → return
  the existing PR" will return the same defective PR on every launch.

Hence an explicit transition: `--replace-revision <N> --reason <text>`. A replacement
is not a repair of the record and not a bypass of §I3, but **an operation in its own
right**: to withdraw the unmerged proposal of revision N and issue the next
revision in its
place.

**The closing of the PR is a part of the protocol, not a manual step next to it.** An
operator closing #408 with their own hands leaves the system in a state that it
cannot explain: there is a `completed` revision in the ledger, its branch has a closed
PR, and not a single record says why. It is exactly this state that §I3 catches
with fail-closed — justly, because "closed by a human" and "closed by us
intentionally" are indistinguishable by the facts of the forge. Only a record
made by us before the closing can distinguish them. Therefore the closing is performed
by the mechanics of the replacement, inside a crash-safe order, and the trace stays in
the ledger.

**Two independent links, not one.** The new revision carries three fields:

- `supersedes: <M>` — which last **successfully delivered** specification we
  reissue: the revision whose bytes are merged and lie in base. Relative to it
  §I5 (the comparison of the upstream), §I6 (the version of the spec) and §I8 (the
  composition of the DAG) are computed;
- `replaces_revision: <N>` and `replaces_pr: <number>` — which unmerged
  proposal we withdraw;
- `replacement_reason: "<text>"` — why.

In the live case this is `supersedes: 1`, `replaces_revision: 3`,
`replaces_pr: 408`, and the distinction is not cosmetic: v3 did not get into base, its
bytes are not there. To merge both links into one field would mean recording that v4
continues v3 — a false statement. This is exactly the defect that §7 already
analyses under the name "one value for two questions": `supersedes` answers the
question about the **content** (which generation of the spec we continue), `replaces_*`
— about the **proposal** (which one we withdraw), and the answers diverge every time
the withdrawn revision was not merged.

**The link is directed forward; v3 is immutable.** Revision 3 stays exactly as
it was: `completed`, `pr: 408`, its own anchors. It describes
an operation that took place and created a defective PR — this is a fact, not an erased
history. The knowledge "its PR is closed intentionally" lives in a **later** record and
is read from there. The device is the same by which §I3 already untied `abandoned`: the
new revision carries `supersedes`, the old records are not mutated; there is no status
`superseded`/`replaced` and none is introduced.

**`replacement_reason` is mandatory** on the same ground as `--reason` at
`--abandon-revision`: the withdrawal of a proposal is a decision, and the reason of a
decision is stored forever. In half a year two PRs for one spec will remain in the
journal, one of them closed; without a recorded reason there will be nothing to tell
"withdrawn because of a false signature" from "closed by mistake", and nowhere to
restore it from: a comment on a PR is editable, the ledger is not.

**§I5 is inapplicable at a replacement — this is a consequence of the question, not an
exception.** §I5 asks "did the upstream change"; a replacement answers another question
— "is the proposal defective". In the live case the upstream did not change at all: the
defect sat in the signature, and `content_anchor` cuts out the signature by construction
(§I2) — so the comparison of §I5 would give equality and a traceless no-op, and the
replacement would never begin. Therefore step 4 of the order of §I2 is skipped at a
replacement; the remaining steps are performed in full.

From the same it follows that the contract **does not require** the bytes of v<N+1> to
differ from the bytes of the withdrawn revision. The reason of a replacement may lie
outside the content of the delivery (a defect of the tool, a false signature, a wrong
provenance) and is not derived from the bytes automatically — it is named by the
operator in `replacement_reason`, and this is the only source.

**The order of the operation.** Five steps, each durably observable:

1. **Validation** of revision N and its PR **plus the approval gate of §I12** over
   the active DAG — without a single effect (the checks are below);
2. **the intent of v<N+1> durably** (`op_start`, §I4) with all the replacement fields;
3. **close the PR of revision N** — with a comment naming the reason and the number of
   the replacing revision;
4. **deliver v<N+1>** — by the ordinary path of §I2 (steps 1–3, 5–7; step 4 is skipped
   by §I5), with the branching/commit/`head_sha`/push/PR by §I1 and §I3.1. The gate of
   §I12 (step 5) is performed here **again** — the base has had time to resynchronize,
   see below;
5. **delete the branch of revision N** — on origin and locally.

The order is exactly this: the intent is recorded **before** the closing, because
only the record makes the closing explainable (see above); the branch is deleted
**after** the creation of the new PR, because until that moment it is the only
live carrier of the withdrawn bytes.

**The gate of §I12 stands in step 1, not inside step 4** — and this is not cosmetics.
In an ordinary reissue it lives as step 5 of the order of §I2, that is, inside the
delivery; in a replacement the delivery goes as the **fourth** step, already after the
record of the intent and after the closing of the withdrawn PR. Had we left the gate in
its ordinary place, an unapproved DAG would refuse when the revision number is spent,
the intent is recorded, and the live PR of the previous proposal is closed — that is,
the replacement would leave the workstream without a single open PR for the sake of a
refusal that was known before the first effect. Therefore in a replacement the gate is
raised into the validation — but step 4 **repeats** it, and the former wording, which
declared the repeat superfluous, was wrong. The argument "the condition is already
presented on the same base" is wrong exactly because step 4 goes by the ordinary
path of §I2, and that one **synchronizes base anew** (step 1). Between the validation
and the delivery a node could have moved into `stale` or `approval_pending` — for
example, it was re-approved by a parallel run — and the replacement would deliver the
spec over an unapproved DAG, saying nothing about it.

The two runs of the gate do not duplicate each other, because they answer at different
moments: the first — "is it worth starting at all" (before the record of the intent and
before the closing of the withdrawn PR), the second — "are the same bytes approved
**now**, when we deliver them". They can diverge only at a shift of base between the
steps, and this is exactly the case for the sake of which the second is needed. The
price of the repeat is zero: the gate is a local read of base, without a single network
call.

**What a repeat sees after a crash in each window.** In none of them does a repeat
start one more revision: the intent of v<N+1> is recorded write-ahead and carries
`replaces_pr`, and starting a new revision while there is an unfinished replacement
of the same PR is **forbidden** — otherwise there would be two replacement proposals
for one spec, and the second would open a second PR.

| Crash after step | What the repeat sees | Why the same revision is continued |
|---|---|---|
| 1 (validation) | there is no record of v<N+1> in the ledger; the PR of revision N is open | there were no effects — the replacement starts anew and passes the same validation |
| 2 (the intent is recorded, the PR is still open) | revision N: `completed` + an OPEN PR; v<N+1>: `started`, there is no PR by its branch | the row of §I3 "`completed` + OPEN → return the PR" **does not apply** to revision N: it is withdrawn by the forward link. Control goes to the continuation of v<N+1>, and step 3 is performed |
| 3 (the PR is closed, there is no new one yet) | there is **not a single open PR** in the workstream: revision N — `completed` + CLOSED-unmerged, v<N+1> — `started` without a PR | the closing is expected by the forward link (see the amendment of §I3), and `started` without a PR is the already described row of §I3 with the recovery by §I3.1. A repeated closing of an already closed PR is a no-op: step 3 is idempotent |
| inside 4 (commit/`head_sha`/push/PR) | v<N+1> in `started`, the state of the branch — by the table of §I3.1 | the replacement adds nothing here: the recovery of the delivery is already analysed by §I3.1 by `head_sha` and the facts of git |
| 4 (the PR of v<N+1> is created, branch N is alive) | v<N+1> — `completed`/`started`+OPEN with a converged identity | only the tail is performed: the deletion of branch N. The absence of the branch is also a performed step, the deletion is idempotent |
| 5 (everything is performed) | §I3 "`completed` + OPEN → return the existing PR" by v<N+1> | this is the right answer: the live PR of the replacement waits for the merge (§I9) |

The window after step 3 is the only one where there is not a single open
PR in the workstream, and the reconciliation must **recognise** this state, not take it
for "there was no delivery": revision N is terminal and withdrawn, revision N+1 is
started and has not yet reached the PR. Both records are in the ledger, and together
they describe this state unambiguously — provided that the forward link is read (§I3).

**The fail-closeds: what is checked before any effect.** All the checks are step 1,
before the record of the intent and before the closing of the PR. A refusal must name
the revision, the PR number and the concrete divergence: a refusal without a procedure
is useless.

| The check did not pass | Why the refusal | What the operator does |
|---|---|---|
| the PR of revision N is **merged** | see the separate rule below — the ban is unconditional | nothing: a defect of a merged delivery is cured by a reissue (`--supersede`), not by a replacement |
| the `head` of the PR ≠ the `head_sha` of the intent of revision N | the branch was moved from outside: we do not close a PR whose content is not what we recorded — under the same name there may lie foreign work | look at the PR, and if it is indeed subject to withdrawal — close it manually with an explanation, then repeat the replacement |
| there is a review on the PR for which a human is responsible, or unresolved review threads | a closing by the mechanics would keep silent before a human who spent time on the PR; their verdict would drop out of sight | close the PR manually with an explanation to the reviewer, then repeat the replacement |
| revision N is in the status `started` | a replacement is addressed to a **proposal**, and an unfinished revision has not made a proposal yet | `--abandon-revision N` — the path for the unfinished ones already exists (§I3) |
| revision N is in the status `abandoned` | there is nothing to withdraw: the record is already terminally unsuccessful | nothing |
| revision N is not the last in the history | an earlier revision has already passed its transition; a replacement of the middle of the history would produce two competing chains of forward links | address the replacement to the last revision |
| the active DAG is not approved as a whole (§I12) | a replacement delivers a new spec, and a delivery requires an approved DAG; §I5 is skipped here, so the gate of §I12 is the first check able to refuse, and it stands in step 1, before the record of the intent and the closing of the PR | take the debt nodes through the two-phase approval (`--approve-node` → the merge of the candidate PR → the finalization → the merge), repeat the replacement |
| `--reason` is not given | the reason is mandatory (see `replacement_reason` above) | name the reason |

The manual closing to which two rows of the table refer **does not break** the
replacement: a repeat of `--replace-revision N` accepts `CLOSED-unmerged` at the PR
of revision N as **step 3 already performed** and goes on. The `head` check
applies only to a live PR that the mechanics are going to close themselves;
a human who closed the PR with their own eyes and their own hands replaces this check
with themselves.

**Bot-only checks and comments do not hinder the closing.** A red CI, linter
reports, automatic comments are not a human verdict, and a replacement
does not refuse because of them.

**Replacing a MERGED one is forbidden unconditionally, without exceptions.** A merged PR
is not a proposal but an accomplished fact: its bytes lie in base, the spec is executed
by them, a downstream could have referred to it. This fact cannot be withdrawn either by
a flag, or by a reason, or by an operator's confirmation. A defective merged
delivery is repaired by the next generation — by a reissue (`--supersede`), which
withdraws nothing but adds.

**The withdrawn PR is merged while the replacement is not brought to the end → the
obligation IS DISCHARGED.** Between steps 2 and 3 the PR of revision N stays open and
available, and a human is free to merge it. Then there is nothing more to withdraw: a
withdrawal is addressed to a **proposal**, and there are no merged proposals — the bytes
are in base. The contract must answer this explicitly, because a naive fail-closed locks
the workstream forever: step 3 runs into the unconditional ban above and fails;
`--abandon-revision` does not remove the `replaces_*` fields (records are not mutated,
§I4), so the obligation is carried over to the next revision by the rule of §I3, and
that one fails the same way; every launch spends a revision number and fails; the traceless
no-op of §I5 is unavailable, it is switched off under an unclosed obligation. There
becomes nothing to reissue the workstream with.

Therefore:

- an obligation with a **merged** `replaces_pr` **is not carried over** to the next
  revision — the carry-over rule above acts only on a live withdrawal;
- revision N thereby stops being considered withdrawn: its bytes are merged,
  so the delivery took place, and the `supersedes` of the next reissue points
  **to it**;
- revision N+1, whose intent is already recorded, cannot be continued: its
  anchors and version are computed on a base **without** the bytes of revision N. Step 3
  refuses — but exactly once and **with a procedure**: fold the hanging
  revision (`--abandon-revision N+1`) and reissue by the ordinary `--supersede`.
  A refusal without a named way out equals a dead end here.

The state of the withdrawn PR is read from the forge, not from the ledger: the ledger
remembers the intent, and it was someone else who merged the PR. The price is limited to
the runs where there is a withdrawal in the ledger: there are no records with
`replaces_pr` — no query is made at all, and neither an ordinary reissue nor the
traceless no-op of §I5 pays for the discharge. All the less does the discharge violate
the tracelessness of §I5: it is a read, it does not touch `run.json`.

**The deletion of the branch is the last step and only the last.** Until the creation
of the PR of v<N+1> the branch of revision N stays the only live carrier of the
withdrawn bytes: should the replacement crash in the middle, it is from the branch that
what exactly was proposed is restored. After the creation of the new PR the audit trail
is held by the closed PR itself — it stores the commits, the diff and the decision —
and the live branch of an erroneous artifact is not needed. The PR of revision N itself
and its commits are never deleted.

**What a replacement does not revoke.** The delivery of v<N+1> goes the ordinary way: a
new branch from a fresh base (§I1), both identities (§I2), the reconciliation (§I3), the
approval gate of the active DAG (§I12), the check of the DAG composition (§I8),
no automatic merges (§I9), the carry-over of the execution state from
the delivered spec in base (§I11 — from base, not from the withdrawn proposal:
its bytes are not in base). The only difference is the skipping of §I5.
The version of the spec (§I6) is counted from base, not from the withdrawn proposal,
so v<N+1> may carry the same version number as the withdrawn PR carried: exactly one of
the two proposals will get into base, and monotonicity is not violated.

**An open question: what to consider a human review.** The contract intentionally does
not fix this by one predicate. The check is formulated as "there is no review on the PR
for which a **human** is responsible", and which accounts are considered agent ones is
set by the configuration of the run, not hard-wired into the rule. The reason for the
fork: in this ecosystem the PR review is published by the account `ai-prosto` — formally
it is a review, in fact an agent of the review circuit (ADR-ECO-011). Both readings have
a price. To consider it human — the replacement will not pass on any PR that went
through the normal review, and it is exactly such PRs that are replaced: the mechanics
will turn out dead. To consider it an agent one — the mechanics will close a PR on
which a verdict is already given, and the verdict will drop out of sight. Until the
owner has chosen, the contract requires a minimum that does not falsely close either
variant: the list of agent accounts is an **explicit** configuration; by default it is
empty, that is, any review blocks (fail-closed, the operator always has a manual way
out); the diagnostics of the refusal name the author of the review, so that the operator
sees whose review exactly stopped them. The same rule extends to unresolved review
threads: a thread opened by an account from the list of agent ones is not considered
blocking.

**The replacement of a rejected first delivery (N = 1, the spec of 2026-09-28).** The
historical v1 (`tasks-deliver`) carries neither `branch` nor `head_sha`, so the general
mechanics are inapplicable to it: the identity of its proposal cannot be checked, and
there is nothing to delete the branch with. Hence the rule:

- `--replace-revision 1` is admissible **if and only if the PR of the first delivery
  is closed without a merge** (`CLOSED` by the forge); `MERGED` — a refusal with the
  hint `--supersede`; `OPEN` — a refusal with the manual way out "Close the PR yourself,
  with an explanation, and repeat" (the mechanics never close an open PR of v1);
  an error of reading the facts of the PR — a refusal with diagnostics;
- the facts of the closing — by one GraphQL query (`timelineItems` Closed/Reopened/
  HeadRefDeleted, `last: 3`, together with `state`): the last of the closings and
  reopenings must be a closing, otherwise fail-closed; the intent
  receives `replaces_closed_by`/`replaces_closed_at`;
- **the gate "closed by a human"** (Q-1(a)): a refusal if it was closed by the agent's
  account (`gh api user` under `REVIEW_GH_CONFIG_DIR`; cannot be determined — a refusal)
  or if the closing is immediately preceded by a deletion of the branch by the same
  actor. The way out is `--owner-confirm` from under a non-agent account:
  `replacement_confirmed_by` is written. This is defense-in-depth, not a boundary;
- the reason is mandatory and non-empty; v1 must be the last in the history;
- the intent: `replaces_revision: 1`, `replaces_pr`, `replaces_branch: null`,
  `supersedes: null`; v1 has no branch — the deletion step exits early by itself;
- a repeat at a `started` replacement plays it out; at a live completed replacement —
  an explanation and its PR, a new revision is not started; the PR of the replacement is
  closed — `--replace-revision M`; an abandoned replacement — the obligation (together
  with the facts of the closing) is taken over by the next revision.

**There is no successful delivery (NSD).** A state of the ledger, not a property of the
move: there is at least one `completed` delivery record, **each** is withdrawn
(`replaces_revision`, undischarged) or is being replaced by this call, and
`tasks-deliver` is not `started` (a crashed first delivery is handled by an ordinary
delivery); in addition, the spec `spec/<ws-id>-tasks.md` is **not in base** — by a
strict read, where an error of reading is a refusal, and a found file is the refusal
"the ledger and base diverge". An empty ledger is the former refusal "there have been no
deliveries yet". A delivery in NSD: the gate of §I12 as always; the S8 evidence of the
run is mandatory (a revision from NSD will be the first to reach base; the mark
`nsd: true` in the intent conveys this to S8 and to the resumption path); §I5 and §I8 are not
performed (`comparison: unavailable`,
`dag_source: "none"`, the wording "the §I8 comparison was not performed (comparison:
unavailable): there is no previous successful delivery"); §I6 — `version: 1`; §I11 —
there is nothing to carry over; `supersedes: null`. Chains of replacements and refusals
(an abandoned replacing revision, a closed PR of a replacement) return to NSD by
themselves.

**A race with a reopening of the PR of v1.** It is checked at `--supersede` before the
reconciliation loop and in an ordinary delivery before its early return: a reopened PR
of v1 with a recorded replacement is fail-closed; a merged one with a live NSD revision
is a refusal with a procedure (`--abandon-revision M` or close PR M and
`--replace-revision M`), after which the withdrawal is discharged and the ordinary
reissue goes on. An ordinary delivery under an undischarged replacement never returns
the closed PR of v1: the PR of the replacing revision with a line about the replacement,
"finish it with `--supersede`" or the hint `--replace-revision M`.

### I11. A reissue preserves the execution state

`deliver()` renders the tasks spec deterministically from the bundle and knows nothing
about the previous delivery. Therefore a reissue erases everything the delivered
artifact accumulated **after** the delivery: a task loses its status
(`P2 | ✅ DONE   Est: 0.5d` → `P2 | TODO   Est: 0.5d`), the checklist items lose their
marks (`- [x]` → `- [ ]`). It was observed on a live artifact (spec-runner#409):
seven executed tasks TASK-001…007 returned to the initial state entirely.

The price is not cosmetic. `spec approve tasks` does not cure this — it validates
the spec and stamps the frontmatter, not touching the task bodies. After the merge of
such a PR the state DB of spec-runner remembers the successful tasks, and the file no
longer considers them completed: the run will either offer the already done TASK-001
anew, or stop at `state_spec_mismatch` ("success in state-DB but not done in
tasks.md"). Such an artifact will not continue correctly to the next task, that
is, a reissued workstream in which something is already executed is not fit for
use at all. And this is not an edge case: exactly those workstreams are reissued
that are already in work — like `draft`/`stale` in §I12, a normal trace of its own
operation, not a rare configuration.

**The rule: the state is carried over where the content did not change.** The source of
the carry-over is **the delivered tasks spec in base** (`spec/<ws-id>-tasks.md`), the
same artifact from which §I6 takes the previous version, and §I8 — the legacy
composition of the DAG.

- **the status of a task** is carried over if its state-free block in the new render
  matched **byte for byte** the state-free block of the task in the base spec;
- **the mark of a checklist item** is carried over if the text of the item matched byte
  for byte — regardless of whether the enclosing task kept its status. Thus a task in
  which one item is reworded does not lose the marks of the rest: what was done
  on the unchanged items is done;
- everything that did not match comes **clean**: `TODO`, `- [ ]`.

**What a "state marker" is.** The list is closed and derived from facts, not from
taste: in the course of execution spec-runner writes exactly two values into the tasks
spec — the status in the meta line of the task (a word from the dictionary
`TODO|IN_PROGRESS|REVIEW|DONE|BLOCKED` and an optional emoji `⬜🔄🔍✅⏸️`
before it) and the checkbox sign (`- [ ]` / `- [x]`). **The state-free representation**
is the task block in which both values are normalized to the form that the render
gives (`TODO`, `- [ ]`).
Normalized, not cut out: throwing the meta line away entirely would mean blinding the
comparison to a change of the priority and the estimate, which live in the same line.

**Matching is by bytes, not by number.** The candidate in the base spec is searched for
as a block with the same state-free content, and the heading `### TASK-NNN: <title>`
**enters** this content. Hence the uniqueness of the candidate: the number of a task is
its ordinal number in the render, so the numbers in the spec are distinct and at most
one block can match. For checklist items there is no such guarantee, so there
uniqueness is a **condition**: a text occurring more than once in the base
spec or more than once in the new render carries over nothing.
An ambiguity is resolved by a clean item, not by a guess. This same condition is
the general rule of the carry-over, not a reservation for items: if the distinctness of
the numbers ever stops holding, an ambiguous block comes clean as well.
The contract is not entitled to rely on a property of today's data as on a definition
(§I2, the same argument about the completeness of the closure of the DAG).

**Why the criterion is a byte-for-byte match.** A mark is a statement about
work done on a **concrete** text. As soon as the text changed,
the statement is no longer about it: a tick on a reworded item would tell
the executor that something is done which nobody did. The argument is not new — it is
exactly the one by which §I12 forbids the mechanics to carry a signature over to a
changed linkage: the approval referred to those bytes, and to attribute it to others
would mean lying about what a human approved. Here it is the same value and the same
obligation, only it is asserted not by the approver but by the executor. Therefore the
boundary is drawn in the same place too — by bytes, not by "similarity" or "meaning": a
comparison of meanings is unprovable, and a reissue does not issue an unprovable
statement (§I12, "a refusal writes nothing").

**What is not carried over and why.**

| Case | Result | Why |
|---|---|---|
| the task is reworded (at least something changed in the state-free block) | comes clean | the status asserted the fulfilment of the former text |
| an item is reworded | comes clean | the same statement at the level of an item |
| the task is new (there is no candidate in the base spec) | clean | there is nothing to carry over |
| the item is new | clean | the same |
| the task numbers shifted (a task was inserted or removed in the middle) | all the tasks below the shift come clean | the number enters the compared bytes; see "the accepted remainder" below |
| the task disappeared from the bundle | it is not in the new render at all | see below |
| there is no base spec (the first delivery, legacy) | nothing is carried over | there is nothing to compare with; the behaviour is as today |

**A task that disappeared from the bundle does not lose its state — it stops
existing.** A correction could have removed a decomposition task entirely; in the new
render there is no such task in any form, and there is nowhere to carry the state over.
Recording this as a loss is wrong: a loss is when the entity exists and its state was
zeroed. Here there is no entity. The trace of the disappeared task stays where the trace
of any former delivery stays — in the merged PR of the previous generation, and it is
untouchable (§I4).

**The accepted remainder: a shift of the numbers zeroes the state below.** The task
numbers are positional (`TASK-001`, `TASK-002`, … in the order of the render), and
`**Depends on:** [TASK-00N]` in the body of a task repeats the number of the neighbour.
So an insertion of a task into
the middle changes the bytes of all the tasks below — substantively the very same ones —
and they lose the state. This is a deliberate choice, not an oversight. A stable
matching key does exist in the body (`Source: <bundle_path>#<DT-id>`), but taking it
as the key would mean starting **a second identity of a task** next to the bytes — and
it would diverge from the bytes exactly where `Depends on:` was renumbered, that
is, in the very same case. Instead of one rule there would be two, giving different
answers to one question — exactly the defect that §7 analyses under the name
"one value for two questions", only mirrored. The price is limited and directed
to the safe side: a lost mark makes one recheck what was done,
a false one does not make one do anything.

**Determinism.** The bytes of the reissued spec determine `tasks_blob` (§I3) and
must be reproducible at the resumption of the revision. The carry-over does not violate
this property, because its input is fixed by the same fact as all the rest of the
render: the source of the carry-over is the delivered spec **in base**, and base is
pinned down in the intent as `base_sha` and is checked at a resumption (§I4). Base
moved — this is already another reissue, and the spec is rendered anew together with
everything else. The state does not require a separate field in the intent for the same
reason for which the statuses of the bundle nodes do not require it (§I4): it is
entirely determined by the content of base.

The order: the carry-over is a part of the render, that is, of step 7 of §I2 (the
delivery), and is performed before the computation of `tasks_blob` and before the
commit. The blob of the intent is the blob of the spec **with the carried-over state**,
otherwise the recovery of §I3.1 would not recognise its own commit.

**The interaction with §I5: the carry-over does not affect `content_anchor`.** The
carry-over changes the bytes of the tasks spec — and only them. `content_anchor` is
computed over the canonical representation of the nodes of the **bundle** (§I2), the
tasks spec does not enter it by a single byte, and `prospective_anchor` is the blob of
the terminal node of the bundle, also not of the tasks spec. Therefore the traceless
no-op of §I5 is not broken by the carry-over: a workstream in which the upstream did not
change still ends with a no-op, the spec is not rendered at all and the state is not
carried over anywhere, because there is no reissue either. And conversely: a reissue
whose upstream changed does not become a no-op because the carry-over returned the
former look to the spec — §I5 asks about the bundle and takes the answer from the
bundle.

**A replacement (§I10) carries the state over the same way — from base.** The source
here too is the delivered spec in base, not the spec of the withdrawn proposal: its
bytes are not in base (see `supersedes` versus `replaces_*` in §I10), and there is
nothing to inherit from it. This is the same fork "content versus proposal", applied to
the state.

**Beyond the boundaries of the invariant.** The carry-over brings the **file** into
agreement with reality for the unchanged tasks — and there the obligation of the
contract ends. A changed task comes clean intentionally, and how this relates to
spec-runner's own state DB (it keys the tasks by TASK-id) is decided on
the side of spec-runner — like the whole cascade onto its artifacts (§5).

### I12. The approval of a bundle node is a human act

The owner's decision of 2026-09-10 revokes the owner's own former rule for `stale`.
`stale` means **a debt of a human repeated approval**, not a permission for
the bridge to extinguish the status on its own. If `upstream_hashes` changed,
the former signature no longer confirms the current linkage: the spec-runner contract
defines `upstream_hashes` as the blobs of the bytes **that were approved** — and
it was others that were approved.

Hence four consequences, and they form an invariant. They are written about supersede —
by the second decision of the same day the owner extended them to **any** delivery
(the next block), and they must not be read as a restriction by scope:

- supersede does not move the `draft`/`stale` nodes of the bundle into `approved`;
- before a supersede the whole active DAG must be humanly approved **already with
  the current upstream pins**;
- the signatures of the nodes are taken from **the result of the act of approval**, and
  are not synthesized retroactively from the correction PR. The first wording named
  `spec approve` here — this statement is **withdrawn**: `spec approve tasks` normalizes
  and stamps the frontmatter of the tasks spec, and does not touch the bundle nodes and
  their `approved_content_hash` at all. The act of approval of a node is **the merge of
  the candidate PR**, and the signature is taken from there as well (the two-phase
  scheme below);
- the presence of `draft` or `stale` is fail-closed before the branch, the ledger and
  any delivery effects.

**The rule is uniform: it concerns the first delivery too.** By the same decision the
owner closed the fork left by the first wording of §I12: **neither `deliver_for_run`
nor supersede** has the right to create an act of approval. The contract:

- `--approve-node` is the **only** road to `approved`, and it goes through
  two phases: the call computes the pins and `approved_content_hash` and takes the node
  out into `approval_pending` by a candidate PR, and the identity and the time are given
  by the facts of the merge of this PR (`mergedBy`/`mergedAt`), which the mechanical
  finalization transcribes into the node;
- any delivery only **checks** that the active DAG is already approved, that the
  signatures correspond to the current bytes and pins, and carries the artifacts over
  **without re-stamping**;
- the order of work on a new workstream changes deliberately: generate
  the DAG → approve the nodes topologically → `deliver_for_run`;
- ~~already existing correctly approved bundles need not be migrated or
  re-approved~~ — **this boundary is revoked** by the amendment of the same day: without
  `approved_content_hash` the own bytes of an approved node are unverifiable, and
  such a node carries the migration debt (see "The boundary of the migration" below).

The owner's argument is about the price of an exception, not about the size of the edit:
"a contextual exception here is more dangerous than the size of the edit: otherwise one
and the same `approved` would mean a human act at a supersede and a synthetic stamp at
the first delivery. It is exactly this ambiguity that we are eliminating now". Leaving
the first delivery the right to stamp would mean keeping in the system a value
`approved_by` that is filled by two mechanisms of different strength, which cannot be
told apart by the artifact — the same class of defect that §7 analyses under the name
"a rule written for one state of the input silently does not hold for another".

**The boundary of responsibility.** The human **decides**: chooses the node, reads the
bytes and performs the approve — by the merge of the candidate PR. The mechanics
**compute**: they validate the node, check the approved state of the direct upstreams,
compute their real blob hashes, update the pins, `approved_content_hash` and the
version, take the proposal out by a PR and after the merge **transcribe into the node
the signature that has already taken place**. The mechanics do not take the decision on
the approval and do not create the signature — they **register** it; all they can add of
their own is a refusal.

**An honestly approved node — one predicate for all the checks.** There is one value,
one question (§7, "one value for two questions"): a node of the active DAG is **honestly
approved** when all **four** conditions hold at once:

1. `status: approved`;
2. `approved_by` and `approved_at` are non-empty (the bundle template sets up
   `approved_by: ""` before any approve — an empty string is "not signed", not
   a signature);
3. for **every** direct upstream `upstream_hashes[<upstream>]` equals
   the actual blob of the file of this upstream **in the same tree**;
4. `approved_content_hash` equals the hash of the canonical **own** part of the node,
   computed over its own current bytes.

For a root node (without an upstream) condition (3) holds vacuously — this is the only
relaxation, and it is not a relaxation but the absence of a subject.

Conditions (3) and (4) answer **different** halves of one question "what exactly
does this signature cover", and neither replaces the other: (3) remembers the
**foreign** bytes on which the node relied, (4) — **its own**, which the human read when
approving. The price of the absence of each was presented by live use: (3) — the defect
spec-runner#410, (4) — the finding of the §I12 review (the dead end is analysed below,
in "An edit of the node body").

**The definition of `approved_content_hash` is a part of the contract.** What is hashed
is **the canonical own part** of the node: the text of the file from whose frontmatter
the fields of the approval circuit are removed — `status`, `version`, `approved_by`,
`approved_at`, `upstream_hashes` and **`approved_content_hash` itself**. The rest of the
frontmatter and the body enter the hash in full.

A literal hash of the whole file will not do here for a mechanical reason: the field
lies in the same frontmatter and would hash **itself** — to record the value means
to change the bytes over which it is computed. The other exclusions are not technique
but subject: `status`, `version`, the signature and the pins are the approval circuit
itself, and question (4) is about **what was approved**, not about how the approval is
recorded. Hence a useful property on which the cascade stands: moving a node into
`stale` changes only `status`, so `approved_content_hash` stays correct — and
a `stale` node continues to carry both records of what its signature covered.

**This is NOT the canonicalization of §I2, and they must not be confused.** The
projections are different because the questions are different:

| | §I2, the signature-free representation | §I12, the own part of the node |
|---|---|---|
| the question | did **the content of the upstream** change (the whole DAG) | are these the **own bytes** that the human approved |
| cuts | `approved_by`, `approved_at`, `version` | the whole approval circuit: `status`, `version`, the signature, `upstream_hashes`, itself |
| `status` | **keeps** (see §I2): it affects the admission of the delivery | **cuts** |
| `version` | **cuts** (the amendment of 2026-09-11): the generation of the act is not content | **cuts** |
| `upstream_hashes` | replaces by the canonical blobs of the upstreams | cuts |
| scope | a manifest over all the nodes of the DAG | one node |
| consumer | §I5 (`content_anchor`) | condition (4) of the predicate |

They must not be merged into one procedure exactly by the argument of §7: for §I2
`status`/`version` must be **inside** the hash (otherwise it is blind to a rollback of a
node into `draft` and to a wave of re-approval), for §I12 they must be **outside**
(otherwise an approval of the own bytes cannot be told from a rewrite of the circuit).
One procedure for two questions will give a wrong answer to at least one.

§I2 does not cut out the field `approved_content_hash` and must not cut it out: it is
a function of the own content of the node, that is, it says exactly the same as the
bytes have already said, and cannot contradict them. There is nothing to start a third
rule of exclusions for on its account.

Condition (3) sets the meaning of `stale`: the pins of a `stale` node **must** continue
to point to the former, approved bytes — this is a record of "what exactly the
signature covered", not outdated rubbish. Therefore the requirement that the pins
converge is addressed to an `approved` node and only to it: `approved` with diverged
pins is a state that the contract declares **unlawful**, and `stale` with diverged pins
is the normal state of an honest debt. The difference is not in the bytes but in what
the status asserts: the first asserts an approval of non-existent bytes, the second —
that the approval is overdue and is awaited.

**The contract of the command.** The surface is a separate action of the same bridge:
`--approve-node <node-id>` (with `--run-id`, like everything else). The action is
the only one in a run: mutually exclusive with `--supersede`, `--deliver-approve`,
`--abandon-revision` and `--replace-revision` — by the same guard and for the same
reason that already separates them from one another (a silent victory of one flag
would decide for the operator).

The command **prepares a proposal of approval**, and does not perform it. The act of
approval is **the merge of the candidate PR** (the two-phase scheme below); all
the call does is bring the node into a presentable form and take it out to this merge.

1. **The input is only a node-id of the active DAG, not a path.** The identifier
   is checked against the composition of the active DAG (with `--legacy-bundle` taken
   into account), and a miss is a refusal with a list of the admissible ids. An
   arbitrary path would allow taking out for approval a file outside the DAG, a copy of
   a file, a file of a foreign bundle — that is, proposing for signature what the active
   graph does not contain; an approve is an act about **a position in the graph**, not
   about a file on disk.
2. **The topological readiness of the upstream — by `base`, and only by it.** All
   the **direct** upstreams of the node must be honestly approved (the predicate above)
   in the synchronized `base`, that is, in the **final** bytes: the candidate is
   merged, the envelope is set by the finalization. Not in the working tree, not in the
   head of an open candidate branch. This same requirement, formulated for one
   node, is the ban on combining dependent levels into one candidate PR (below).

   Direct, not transitive: every approve itself required the same of its own
   upstreams, so induction covers the whole closure of the ancestors. Induction here
   is not an assumption: condition (3) of the predicate catches a closure assembled
   **not** by this command — a node whose upstream was approved apart from it and moved
   ahead will not converge by the pins.
3. **Phase 1: `draft|stale → approval_pending`, `version + 1`.** The pins of the node
   are recomputed from the actual bytes of the upstreams in `base`,
   `approved_content_hash` — from its own; `version` grows here and
   only here, because a new generation of approval is proposed exactly
   by this call. `approved_by`/`approved_at` **are not written**: there is
   nowhere to take them from, the act is not performed yet. The recursive `stale`
   cascade is performed. All this goes into the candidate PR.
4. **A repeat over an honestly approved node is a no-op.** "Honestly approved" — by
   all four conditions, and `approved_content_hash` works here on a par with
   the pins: it matched — the bytes are the same that the human approved. No write to
   the file, no candidate PR, no increment of `version`; RC 0 and a message. This is a
   requirement, not a courtesy: should a repeat take the same bytes out to a new merge,
   the blob of the node would change, its downstream would move into `stale` (see the
   cascade below), and every superfluous call would spawn an approval debt out of
   nowhere — the same argument by which §I5 requires tracelessness of a reissue without
   edits of the upstream.
5. **`approved` + a diverged or missing `approved_content_hash` with
   correct pins is an explicit RE-APPROVAL, not a no-op and not a refusal.** The own
   bytes of the node changed since the moment of signing (or it is unknown what they
   were — a legacy node without the field), and the upstream is in place: there is
   nothing to wait for, the human reads the new bytes and approves them. The full phase
   1 is performed, from whatever status the node comes: `approval_pending`, a new
   `approved_content_hash`, `version + 1` — and **the recursive `stale` cascade** over
   the downstream, because the blob of the node changed. This is the exit from the dead
   end that otherwise locks the workstream (see "An edit of the node body" below).
6. **`approved` with wrong pins is fail-closed, not a silent
   re-pinning.** This is today's defect put on its feet: in
   spec-runner#410 the mechanics re-pinned the node, keeping the former signature, and
   thereby made a false statement true in appearance. A silent re-pinning here
   would mean exactly the same action, only invoked by a human on
   another occasion. The order of work is bottom-up by cause: **first approve
   the changed upstream**, whose cascade will declare the debt to this node, and only
   from the declared debt take it out for approval. The refusal names the node,
   the expected and the actual blob of every diverged pin and this procedure.

   There remains one case that is not repaired mechanically this way: the upstream is
   honestly approved by all four conditions, and the pin of the downstream to it still
   does not converge. There is nothing to approve there, the cascade has nowhere to
   come from — so the frontmatter was edited bypassing the contract. There is a way out,
   and §7 requires naming it: **a correction in the owner repo returns the node to
   `stale`** — the status is honest here, because the pin contradicts the actual
   upstream — after which the node is taken out for approval by an ordinary request. The
   mechanics do not do this themselves: they do not know whether the pin or the body was
   edited, and `stale` is a statement about the cause, and inventing it for a human is
   not allowed (the same argument by which §I12 rejected a return to `stale` as a
   cure for a wrong merger). The refusal must name both values and this
   transition.
7. **There are never two LIVE requests over a node — and this is the whole ban.** The
   first wording forbade a new candidate over any node in `approval_pending`, and
   thereby locked the workstream in three states at once ("The recovery of a request"
   below). The boundary runs not by the fact of the candidate merge but by the
   **liveness** of the request:

   - the candidate PR is open — alive, we wait for the human;
   - the candidate is merged and the checks of phase 3 converge — alive, there is a next
     step, and it is the finalization;
   - **the finalizing PR is open — always alive**, without reservations;
   - the request is terminal (`completed`, `abandoned`, `invalidated`) — not alive.

   While the request is alive, a repeated call does not start a new candidate: it
   reconciles the existing one and advances it exactly by the step that is not yet
   performed. Over a **terminal** request a new candidate is allowed and is
   a normal recovery, not a bypass of the ban.

   **The liveness of a request and the liveness of a wave are different questions to
   different entities, and one predicate must not be borrowed for both.** The
   difference is formulated directly, because it is exactly on the borrowing that the
   contract broke:

   - **the liveness of a REQUEST = "this request has a next step"** — the four lines
     above answer exactly this. An open candidate waits for the human, converged
     checks wait for the finalization, an open finalizing PR waits for the merge; no
     steps are left — the request is terminal;
   - **the liveness of a WAVE = "the pass over the active DAG is not finished"** — a
     question not about a request at all, but about whether the **whole** DAG has become
     honestly approved ("A wave is one unfinished PASS" below).

   The answers do not always coincide, and they diverge
   **in the normal course, at every level**: between the merged level `K` and the
   started `K+1` there is not a single live
   request — dependent levels in one candidate PR are forbidden — and the wave is alive,
   because the pass is not finished. This state is normal, not a transitional
   misunderstanding: every level of the DAG must pass through it.

   Hence also the ban on the borrowing. The former wording defined the wave through
   the liveness of a request ("lives while there is an unclosed step on it"), that is,
   answered the second question with the answer to the first — and the wave was closed
   in the middle of the pass. "There is no live request" must not be read as "the wave
   is closed" in any place of the contract; where one needs to know about the wave, one
   asks about the DAG.
8. **A refusal creates no effects; a journal fact is not an effect.** A refusal writes
   neither a byte of the bundle, nor the statuses of the downstream, nor a branch, nor a
   PR. The only thing it is entitled to record is **the terminal status of the request
   with a reason** (item 7 and "The recovery of a request" below): this is a journal
   fact in the sense of §I4, of the same nature as `abandoned` for a revision. Checks
   1–2, 6 and the reconciliations of the finalization are performed **before** the first record.

**The new status `approval_pending` is the third debt state.** For the predicate of
honest approval it is not `approved`, so a node in it is **not** honestly approved:
condition (1) does not hold, and there is no point in discussing the other three. For
the delivery gate (§I2, step 5) it is the same kind of debt as `draft` and `stale` — the
delivery refuses and names it. For the cascade, on the contrary, it **is moved** into
`stale` on a par with `approved`, and the branch of the cascade from it **continues**:
its debt is declared about another upstream, and the proposal over it is computed
against a blob that will not exist after the cascade. The first wording put it among
the stopping ones — "the debt is declared anyway" — and this was a mistake, analysed in
"The cascade is recursive" above: only `draft` and `stale` stop, whose file does not
change from the mark.

The meaning of the three debt statuses is different, and the diagnostics must tell them
apart: `draft` — "was not approved"; `stale` — "was approved, but the upstream moved";
`approval_pending` — "taken out for approval". The first two address the operator to
`--approve-node`, the third — either to a human with the right to merge (the request is
alive), or again to `--approve-node` (the request is terminal, a new candidate is
needed). The status of the node does not answer this question — **the status of the
request** in the ledger answers it, and therefore both must be in the diagnostics.

**The cascade: who sets `stale`.** An approve of node X changes the bytes of X, so the
pins of its downstream stop converging. Leaving them `approved` would mean creating with
one's own hands the unlawful state from item 6 above — and the next command would run
into a dead end: an `approved` node with wrong pins cannot be approved, and there is
nobody to move it into `stale`. Therefore every call that changed the file of a node
must declare the arisen debt itself.

**The cascade is recursive, not one-level** (the owner's decision). The algorithm:

- node X changed;
- each of its downstreams in the status `approved` **or `approval_pending`**
  is moved into `stale`;
- **the file of this downstream changed from the move — so the cascade continues from
  it**;
- at a node that is already `draft` or `stale` the branch of the cascade stops;
- only `status` changes; the signature, `version`, the pins and
  `approved_content_hash` are kept.

`approval_pending` got here by the amendment after the review and was earlier in the
list of the stopping ones — as "the debt is already declared". This was a mistake: its
debt is declared **not about that upstream**. The node waits for a decision on a
proposal computed against the former blob of X, and leaving it in this status would mean
leaving on the table a proposal that is already wrong. `stale` is honest here and
says exactly what happened: the upstream moved. The branch of the cascade from it
continues by the general rule — the file changed.

The mechanism because of which one level is not enough lies in the change of status
itself: it is **an edit of the file**, and the file of a node enters the pin of its own
downstreams. A one-level cascade would therefore create exactly that unlawful state for
the sake of whose ban it was introduced — simply one level below: having marked a node
`stale`, it would leave the one following it `approved` with a pin to bytes that no
longer exist. The recursion is finite even without a counter: a node already carrying a
debt has nothing to be marked with again — on it the branch breaks off.

The invariant that the cascade must ensure is formulated through the result, not
through the traversal: **after every commit no `approved` nodes with knowingly false
pins remain in the tree.** This is exactly the predicate of honest approval (condition
(3)) applied to the whole active DAG — that is, the cascade is responsible for the same
property that the gate of §I12 then checks at a delivery.

Exactly `status` changes — **neither the signature, nor `version`, nor the pins, nor
`approved_content_hash`**. The pins of a `stale` node must continue to point to
the approved bytes (condition (3) of the predicate), the self-hash — to the approved
own ones (condition (4)), the signature stays a record of the past approval, and
no new generation of approval happened. The projection of condition (4) cuts out
`status` exactly for this reason: a mark of debt is not entitled to make wrong the
record of what the signature covered. The operation **creates a debt, and does not
extinguish it**, and approves nothing — it does not cross the owner's boundary: the ban
is addressed to approve, and `stale` is its opposite.

Hence also the form of the human's work: they pass the DAG topologically, from top to
bottom, and at every step meet a node already marked with a debt — by their own previous
approve. They do not have to look for the debt: the cascade named it.

**The signature is taken from the merge of the candidate PR, not from the one who ran
the command.** The first wording of §I12 took `approved_by` from the active GitHub login
and defended itself by a profile guard that rejected the account of the review circuit.
The review showed that the ground is wrong, and the owner accepted the finding as
**blocking**: in this workspace **an agent acts by default with the main,
human account** (CLAUDE.md). So the active login **does not distinguish** a human from
an agent under the human's own account **at all**, and a signature built on it is
exactly as unprovable as a signature from a free argument: the string is valid,
there is nothing to check it with.

**What the signature proves — the honest remainder.** The owner's decision: the
signature proves **an account and a forge event**, not the physical presence of a human
at a concrete merge. A separate merger account is not made a ground of the contract now:
even a browser and 2FA give an organizational boundary of access, but
`mergedBy` still does not contain a proof of human presence. This is
recorded as a remainder, and not masked, because the previous wording tried
to derive from `mergedBy` more than there is in it — and broke on this.

- **`approved_by` is the account to which the forge attributed the merge** of the
  candidate PR;
- **`approved_at` is the time of this forge event.** Not the time of the call of the
  command (nothing is approved yet then), not the `mergedAt` of some correction PR
  (§I7). It was exactly this value that lied in spec-runner#410, and it is cured by now
  being taken from the event to which the approval is tied.

**What the signature does NOT prove.** "The candidate PR is merged by a human" remains
a **normative rule of the process** — but the observance of this rule **is not proven by
the mechanism** if the agent has access to an authorized account. The artifact
asserts exactly one thing: the merge is attributed to such-and-such an authorized
account at such-and-such a moment. Who sat at the keyboard at that moment does not
follow from the artifact and cannot follow.

The former wording asserted the opposite — that `merged_by` is "the only
observable agent/human discriminator" and that the after-the-fact check "guarantees
the human act". **Both statements are withdrawn as incorrect** (the analysis — §7: the
quotation was not checked in full).

**The two-phase scheme does not lose its meaning because of this.** It ties the
approval payload to **a durable forge event and an authorized account**, not to
the self-description of a local process. This is strictly stronger than the former
scheme: a login that the command reports about itself is checkable by nobody, and a
merge is a record in the forge that everyone sees and that cannot be rewritten
retroactively.

**The place where strength will be added later.** If a separate account appears,
unavailable to the agent runtime and protected by the rules of the forge, the trust
model will be strengthened **without changing the format of the artifact**: the same
`approved_by`/`approved_at`, the same allowlist, the same two-phase scheme — only what
stands behind the account will change. The remainder here is not a dead end but a point
of extension, and it is recorded exactly so.

**`REVIEW_LOGIN` is removed from §I12.** Recognising the circuit through a non-empty
default (`ai-prosto`) is a second, incompatible semantics of a "list of accounts" next
to the one that the repo already accepted in §I10: an explicit allowlist with an
**empty** default, locked by a test. Two semantics of what looks like one concept
diverge silently — the same class that §7 analyses under the name "one value for two
questions".

**`authorized_approver_accounts` is a separate list, empty by default.**
A signature is created only by a merge performed by an account from the **explicitly
configured** list of authorized approver accounts. The name of the list is
`authorized_approver_accounts`, and it intentionally speaks about **authorization**, not
about humanness: "a list of human merger logins" would promise exactly what the
mechanism does not check. The empty default means "nobody can sign" —
fail-closed, and the list is opened by the configuration of the run. For the current
circuit `andrei-shtanakov` is allowed; `ai-prosto` is **not** allowed, and a merge from
it does not create a signature but gives a refusal of the finalization.

Not to be confused with the allowlist of §I10: they have different subjects and the
opposite polarity, what is common is only fail-closed by default.

| | §I10, agent accounts | §I12, `authorized_approver_accounts` |
|---|---|---|
| the question | whose review **does not block** a replacement | whose merge **creates** a signature |
| what is listed | agent accounts | authorized approver accounts |
| the empty default | blocks any review | nobody can sign |
| consumer | the fail-closeds of §I10 | the finalization of §I12 |

**The two-phase scheme.** The chicken-and-egg ("the signature is needed before the
merge, and is taken from the merge") is untied by the phases writing **different parts
of the node**:

1. **Phase 1 — the candidate PR.** `--approve-node` brings the node into
   `approval_pending`, computes `approved_content_hash` and the upstream pins,
   raises `version` by one, performs the recursive `stale` cascade and
   takes this out by a PR. The signature is not written — it does not exist yet.
2. **Phase 2 — the merge of the candidate PR by an authorized account** (normatively —
   by a human, §I12). This is the act of approval; its
   `mergedBy`/`mergedAt` are the source of the signature. The PR is an ordinary one,
   **not** a draft: a draft is not completed by a merge, and the merge here is the
   subject.
3. **Phase 3 — the mechanical finalization.** It checks the PR number, the merge commit,
   the candidate hash, the current upstream blobs and **the integrity of the recorded
   decision on the authorization of the merger**, after which it creates a **second**
   PR, which changes **only the approval envelope**: `approval_pending → approved`,
   `approved_by = mergedBy`, `approved_at = mergedAt`. Nothing more — neither
   the body, nor the pins, nor `version`, nor `approved_content_hash`. Phase 3
   **does not re-authorize** the identity of the merger: the allowlist is applied once,
   when the fact of the merge is established (the fifth check below).

The merge of the finalizing PR is performed by an account from
`authorized_approver_accounts` — like the candidate, both approval prefixes are taken
out from under the common merge policy (§I9, §I12) — but **it is not the source of the
signature**: the signature is formed by the facts of the merge of the candidate PR and
is only transcribed into the node by the finalization. This is not a formality — it is
exactly why no statement of the contract depends on the merge policy of the second PR.

**Why the untying is honest, and not rearranged in time.** The only thing that
could break it is a dependence of `approved_content_hash` on what phase 3 writes.
There is none by construction: the projection of condition (4) cuts out `status`,
`approved_by`, `approved_at`, `version`, `upstream_hashes` and itself, that is, the
**whole** approval envelope. A hash computed in phase 1 before the signature stays
correct after it, and the predicate converges on the same value that the human saw
in the candidate PR.

Hence a rigid requirement on phase 3: **it does not touch `version`**. Not because
the self-hash would otherwise drift apart (it would not — `version` is cut out of the
projection), but for two other reasons. The first: the rule "only the envelope" — phase
3 must be verifiably narrow, otherwise it again becomes mechanics editing
the content. The second: one act of approval — one generation of the document; a second
increment would tell about a generation that did not exist, and would diverge from the
`version` that the human approved in the candidate PR.

**Dependent levels of the DAG in one candidate PR are forbidden.** This is a rule, not
a recommendation. The pin of a downstream is computed from **the bytes of the upstream
file as a whole**, and the final bytes of the upstream appear only after phase 3: before
it there lies in the tree an `approval_pending` without a signature. Had we computed the
pin of the downstream in the same candidate PR — it would refer to a state that will
never get into base: the very next commit (the finalization of the upstream) will change
the blob, and the downstream will turn out `approved` with a false pin, that is, exactly
in the unlawful state of item 6. Therefore: **while the final blob of the upstream is
not in base, its downstream is not taken out for approval**; mechanically this is
ensured by item 2, which reads only `base`.

**Independent nodes of one level may be combined** — their pins refer to nothing inside
this same candidate PR. This is the only thing that reduces the number of
rounds: the full DAG requires two PRs per level, and the price of the scheme is named
honestly — not a dozen clicks per workstream, but two PRs per each level of
approval. The payment for the signature having become provable is collected here.

**The finalization is resumable — let us lay it out by windows.** The request lives
durably in the ledger of the run (the same write-ahead discipline as for the revisions
of §I4): the wave number `W`, the level `K` and the attempt number `A`, the nodes of the
step, the `approved_content_hash` of each, the snapshot of the upstream pins, the
branch, **the `head_sha` of its own commit** and the number of the candidate PR, the
facts of its merge, the branch and the number of the finalizing PR. The facts of the
merge also include **the decision on the authorization of the merger**, recorded
together with them once (the fifth check below): `merged_by`, `merged_at`, the identity
of the merge (the merge commit and the head), **the fingerprint of the authorization
policy** and **the name of the variable** that it fingerprints. The fingerprint here is
not an ornament of the journal: without it the recorded decision cannot be told from a
decision taken by another list, and the audit will not be able to say what exactly was
allowed at that moment.

**The wave too lives durably, and as a separate record** — otherwise there is nothing
to choose `W` from, and nobody to survive the gap between the levels. The record of the
wave carries: the number `W`, the **intent** (the composition of the active DAG over
which the pass goes, and its fingerprint), the state (open → `completed` | `obsolete`)
and — for `obsolete` — **both** compositions with the reason. The requests refer to it
by the field `W`; no back link is needed, the composition of the requests of the wave is
read by this field. The details — "A wave is one unfinished PASS" below. `head_sha`
is written **right after the commit and before the push** — the
same discipline and for the same reason as in §I3.1: without it a crash between
the commit and the creation of the PR leaves the request without the only fact by which
its work can be recognised in the remote branch. The ban of §I12 on recognition by the
branch name relies on this very fact, and until now the list of the content of the
request did not name it — a hole found together with the blocker about names. A repeat
of `--approve-node` on a node in `approval_pending` does not start a new request, but
advances the existing one.

| Crash after | What the repeat sees | What it does |
|---|---|---|
| phase 1, the PR is not created yet | the request exists, `candidate_pr` is empty, `head_sha` is recorded durably | repeats the creation on the request's **own** branch. If a PR on it already exists, it is adopted **only when its head matches the recorded `head_sha`** — the identity is given by the record, the name only limits where to look. The head diverged — fail-closed: someone else's work under our name. The answer is indistinguishable — the outcome is not established, the request stays alive |
| phase 1, the PR is created | the request with a number, the PR is OPEN | nothing: we wait for the human (§I9). The message names the PR |
| **the candidate is merged, there is no finalizing PR** | the node in base is `approval_pending`, the PR is MERGED, `finalize_pr` is empty | checks (below) and creates the finalizing PR. The identity of the merger **is not authorized again**: the decision is recorded when the fact of the merge is established, and `authorized_approver_accounts` is not read on this path at all — the integrity of what is recorded is checked |
| the facts of the merge are read, the decision on the authorization is not recorded yet | the request exists, the PR is MERGED, there is no decision in the record | the fact is not established: the request is **alive**, a repeat reads the facts and classifies them anew — by the allowlist current at the moment of the repeat |
| the finalizing PR is created, not merged | `finalize_pr` is filled, the PR is OPEN | returns it; does not create a second one |
| the finalizing PR is merged | the node in base is `approved` with a signature — the predicate converges | the request is `completed`, the call is a no-op (item 4) |
| the candidate is closed without a merge | the PR is CLOSED-unmerged | **there was no approval**: the request is terminalized into `abandoned`, the `version` increment did not get into base and there is nothing to roll back. A new call is entitled to prepare a new request (item 7) |
| a check of phase 3 refused by a read fact | the request is `invalidated` with a reason, the node in base is `approval_pending` | a new candidate: a recomputation of the pins and the self-hash by the current base, a merge by the right account gives a correct signature |
| the fact is not established (`None`/`False`/`rc != 0`/the network) | the request is **alive**, the status is the former one | "fact not established, the request is kept": nothing is closed or deleted, a new request is not created, a repeat resumes the same operation |
| the finalizing PR is open | the request is always alive | returns it; a new candidate is not started |

The check of phase 3 is four facts, and any one that did not converge gives fail-closed
without a record of the envelope:

- **the PR number** — the one recorded in the request; a foreign PR does not give a
  signature (the same invariant of the truth of the signature as in §I7);
- **the merge commit** — the PR is indeed merged into `base_ref`, and its commit is in
  the history of base;
- **the candidate hash** — `approved_content_hash` **is recomputed over the actual
  bytes of the node in base** and must match **two** values: the one recorded in
  the request and the field lying in the node itself. Reading the field alone is not
  enough here, and this is exactly the defect that the review found: the field is what
  we ourselves recorded, and by construction it does not notice an edit of the **body**
  of the node after the merge. The first comparison answers "are the bytes that the
  request took out merged" (catches T2), the second — "will the node pass the predicate
  after the envelope" (catches an edit of the field itself);
- **the current upstream blobs** — the pins of the node converge both with the actual
  blobs of the upstreams in base and with the snapshot of the pins in the request. The
  pair of comparisons here is the same in meaning as for the candidate hash, and is
  introduced on the same occasion: one catches a shift of the upstream, the other — an
  edit of the pins themselves. The upstream moved between the phases (it was
  re-approved) — the request is out of date: the envelope is not set, the refusal names
  both values, the request is moved into `invalidated`, and the recovery goes by a new
  candidate (below).

The general rule of these checks, so that the defect does not start up again: **a
recorded field is checked against a recomputed one, not against itself.** The field
answers the question "what did we record", the recomputation — "what really lies
there", and a check makes sense only between different answers.

The fifth check is about the identity, and it is arranged differently from the four
previous ones: **the check is performed exactly once, and phase 3 reconciles its
result.** The four checks above recompute the values at every entry, because their
subject is the bytes in `base`, and they could have changed. The subject of the fifth is
**an act that has taken place**, and it cannot change.

The order is as follows:

- **At the moment the fact of the candidate merge is established** the forge facts are
  read (`mergedBy`, `mergedAt`, the merge commit, the head) and `mergedBy.login` is
  checked against `authorized_approver_accounts` **in the version pinned by the
  request** (since 2026-09-22 — the repository `approval-policy` by SHA, the spec
  `2026-09-22-approver-policy-trusted-source-design.md`; the current version
  must match the pinned one, otherwise the request is `invalidated` with the reason
  `policy_changed`);
- **the decision is recorded durably** — together with `merged_by`, `merged_at`,
  the identity of the merge and the head, and **the version or the fingerprint of the
  authorization policy** by which it was taken. Both outcomes are recorded: both "the
  account is authorized" and "outside the list" — the second with the reason that leads
  the request into `invalidated`;
- **at a resumption the allowlist is not applied again**. An entry after a crash
  reads the recorded decision and stops at that;
- **a subsequent change of the allowlist affects only the merges not yet
  classified** — that is, those for which there is no decision yet.

Phase 3 at this point checks **the integrity of the recorded decision**, and does not
re-authorize the past: the decision must refer to the merge that lies in
`base` (the PR number, the merge commit, the head converge with the facts), and carry
the fingerprint of the policy. It diverged — a permanent semantic refusal by the general
rule below: the record speaks about one merge, the forge shows another. It is absent
altogether — the fact of the merge was not established, the request is **alive**, and a
repeat establishes it anew — by the version of the policy pinned by the request (not by
the current one). The record of the decision goes **before**
the creation of the finalizing PR: the same write-ahead as everywhere in the ledger, and
for the same reason — the envelope is explained by the decision, not the other way
round.

**The argument for the sake of which the identity is not checked twice** (the owner's
decision): otherwise a configuration edit would retroactively destroy an act that has
already taken place. A request that honestly passed the authorization and waits for the
finalization would die because someone corrected the list — having done nothing with
the merge itself, which the edit of the list does not concern at all.

This is not a separate argument, but **the second consequence of one rule**, whose first
consequence is already written below ("Why the status is durable, not derived"). The
rule: **`authorized_approver_accounts` is the configuration of the run, and it must not
be read as a fact about the past in either direction.** The consequences differ only in
the direction of the damage:

| we read the configuration as a fact about… | what an edit of the list would overturn | what is therefore durable |
|---|---|---|
| …the deadness of a request | would **revive** a buried one (the merger "suddenly became" allowed) | the terminal status with a reason |
| …the authorization of a merge | would **bury** one that passed (the merger "suddenly stopped" being allowed) | the decision on the authorization with the fingerprint of the policy |

One error, two damages — therefore the cure is one as well: **record the decision at the
moment it is taken, together with what it is taken by.** The configuration answers the
question "whom do we allow to merge", not "who merged and whether they were allowed
then"; the second is answered only by the record. The fingerprint of the policy here is
not a makeweight, but what makes the record self-sufficient: without it the decision
does not answer **which exactly** list produced it, and the audit is forced to guess by
the dates.

**The fingerprint of the policy is a fingerprint of EQUALITY, not a cryptographic
proof** (the owner's decision). It answers exactly one question: is this the same
list as then, or another. It does **not** prove that the list was not
substituted, and is not called so in the contract — by the same rule by which
the signature here proves an account and a forge event, not the presence of a human:
a value must promise exactly what it is able to do.

The form is left to the implementation, and a canonical hash of the sorted allowlist
suits better than a manual revision: the list is edited rarely and not always with a
version bump, and the hash changes from the edit itself and therefore does not lie. The
form `v1:<sha1>` is admissible here — the prefix is responsible for the canonicalization
scheme, so that a change of the sorting rules does not look like a change of the list.
The weakness of sha1 against a brute-force search does not hinder this application:
there is nothing to search for, the comparison goes against one's own record.

**Both the hash and the name of the variable** are stored — the second for the audit:
without it the record says "the list was like this", not saying **which list** was
meant, and next to it lives the second allowlist (§I10) with the opposite semantics. At
a resumption neither the one nor the other **is recomputed by the current
configuration** — the authorization is not computed anew, and the hash serves only the
one who reads the journal later.

An agent merge still does not create a signature: `ai-prosto` is outside
`authorized_approver_accounts`, the decision is recorded as negative, the envelope is
not set. What changed is not the rule but **when it is applied** and what lives
on — not the list but the decision by it.

**The recovery of a request: `invalidated`.** A refusal of phase 3 after a merged
candidate leaves the node in `approval_pending`, and a PR already merged cannot be
re-merged. The first wording promised here "a new request", which it itself
forbade by item 7 — three dead ends by one defect (T1 a wrong merger, T2
a changed self-hash, T3 a moved upstream). The owner's rule:

- **a permanent semantic refusal** — a merger outside the allowlist (the decision on
  this is recorded once, the fifth check above), a diverged self-hash, a moved
  upstream, a finalizing PR closed by a human, an identity that did not match
  (the PR number or the merge commit), **a recorded decision on the authorization
  that refers to another merge**, and also **an invalidation by a request over the
  upstream** (below) — durably moves the request into the terminal **`invalidated`**
  with a recorded reason. After that a new candidate is allowed by item 7;
- **a temporary impossibility to establish the facts** — the network, an unavailable
  forge, an interrupted launch — **does not kill** the request: it stays alive and
  resumable, the call refuses and offers to repeat.

`invalidated` stands next to `abandoned`, but says something else, and the distinction
is a journal one: `abandoned` — a human closed the candidate, that is, **decided not
to approve**; `invalidated` — the request was made unexecutable by the facts, and there
is no decision of a human in it. Both are terminal, both open the road to a new request,
both are untouchable after the record (§I4).

**Why the status is durable, not derived.** Deriving deadness from the facts
("the login is not in the allowlist — so it is dead") is cheaper, but wrong: the
allowlist is the configuration of the run, and its edit would retroactively **revive**
an already buried request, and together with it the second one, started to take its
place. A terminal status recorded once with a reason does not depend on later edits of
the configuration and stays the same answer forever — the same ground on which §I4 does
not recompute completed revisions.

This is **the first consequence** of the rule "the configuration of the run is not a
fact about the past"; the second lives in the fifth check above (the table of both is
there too). One rule, two damages: here an edit of the list would **revive** a buried
request, there it would **bury** one that passed. Recording them as two independent
decisions would be a mistake in itself: having diverged, they would give a contract in
which the allowlist acts retroactively in one direction and does not act in the other —
and this is not a compromise, but simply a third way to read the configuration as a
fact.

**An indistinguishable outcome is considered a temporary impossibility to establish the
fact.** The `ops` layer in places deliberately does not distinguish "there is no fact"
from "could not find out": `show_file` returns `None` both when there is no revision and
when there is no file in it; `delete_remote_branch` returns `False` both in the absence
of rights and when the branch is already gone (issue #177). While this is so, the
contract must say in which direction to err, and says so rigidly:

- **only a positively established semantic fact can move a request into
  `invalidated`** — read, unambiguous and contradicting the request;
- **`None`, `False`, a general `rc != 0`, a network exception and any other collapsed
  outcome leave the request ALIVE.** This is not "until we sort it out" — this is the
  answer of the contract: a failure to obtain a fact is never permanent;
- at such a refusal **nothing is closed, nothing is deleted and a new request is not
  created**; a repeat resumes **the same** operation from the step where it
  stopped;
- the diagnostics must say "**fact not established, the request is kept**"
  and name which exactly check this concerns. They are not entitled to attribute a
  concrete cause ("the merger is the wrong one", "the upstream moved"): the cause is not
  established, and one named at random leads the operator away to repair what is not
  broken.

**Heuristics are forbidden in plain text.** Turning the existing indistinguishable
`None`/`False` into a permanent refusal is not allowed — neither "by the context", nor
"here it is obvious that the file is simply absent", nor for the sake of making the
terminalization branch reachable. This is the only place where the implementation is
able to nullify the whole rule unnoticed: from outside such a heuristic looks like a
working terminalization, and in fact it buries live requests at the very first network
failure. The ban lives in the contract, and not in the head of the implementer, exactly
for this reason.

**The requirement on observability.** For every fact on which
the terminalization depends, the implementation must choose one of two:

- introduce **a locally typed result** — `FOUND` / `ABSENT` /
  `UNAVAILABLE` / `FORBIDDEN` — and move into `invalidated` only by
  `ABSENT`/`FORBIDDEN`-like outcomes, that is, by an established fact;
- or honestly leave the terminalization branch **unreachable until #177**.

The second is a lawful outcome, not unfinished work: the rule is executable already
today, and #177 only widens the set of what is classifiable, weakening nothing. An
endless retry does not mask the missing observability here, because the choice is made
explicitly and recorded: either a type, or an acknowledged unreachability.

**§7 is not violated by an unreachable branch.** The rule of §7 requires that every
forbidden state have an executable way out. Here no forbidden state even
arises: the request stays **alive**, and a live request has a way out by
definition — the next step (item 7). What turns out unreachable is not the road out of
a dead end, but one of the roads **into** the terminal status, and its absence means
exactly that the operator will repeat the call when the facts become readable. To read
this as a new dead end is a mistake: a dead end is an impossibility to continue, not
an impossibility to bury.

The asymmetry of the price here is direct and decides the question. An error in the
direction of "temporary" costs an extra round: the operator repeats the call, the
request is brought to the end. An error in the direction of "permanent" kills a live
request and requires **merging the candidate anew**, that is, requires passing **the
whole path of approval** anew — the most expensive step of the scheme, which the
mechanics are not entitled to spend by their own error. Fail-closed here means "do not
bury", not "refuse".

**A new request over an upstream kills the live requests below — before the publication
of its candidate.** The sixth dead end of the same kind, found by the review: while the
rule spoke only about **the status of the file**, a window remained between the recheck
and the merge. A request over the downstream node X is computed against the former blob
of U; a new request is started over U; the request of X stays alive, and its candidate
or finalize can be merged already after U moved — an approval computed over bytes that
do not exist gets into base. The owner's decision closes
the window by killing not the status but the **request**:

- any new request over U **before the publication of its candidate** durably
  invalidates **all the live requests** over the nodes of the transitive downstream
  closure of U. The criterion is exactly this: the `stale` cascade changes the file of
  every node of the closure, so any live request inside it is computed against bytes
  that will not exist after
  U;
- their open candidate/finalize PRs **are closed**, the branches are taken out of
  circulation, and the reason of the invalidation **links** the killed request with the
  new request over U — the knowledge "why it was removed" lives in the record itself,
  not in the operator's memory (the same argument as for `replacement_reason` in §I10);
- **if the state of a PR cannot be established or the closing cannot be confirmed**,
  the operation over U stays **resumable** and **does not publish** a mergeable
  candidate. This is a direct application of the rule about an unestablished fact
  (above): a collapsed outcome kills neither the request of X nor the operation of U —
  it simply does not let U reach the publication, and a repeat plays on from the same
  step;
- **the candidate of U moves the `approved` and `approval_pending`
  downstreams it meets into `stale`**, keeping the former signatures, versions and pins
  (the cascade above);
- if the request over U **later perishes**, a new request over X is allowed:
  the former one is already terminally invalidated, and item 7 forbids only two
  **live** ones.

The order "first the invalidation, then the publication of the candidate" is not a
preference, but the only way to close the window: a mergeable proposal over U must not
exist earlier than the mergeable proposals below stop existing.
This is exactly why the invalidation goes **before the creation** of the PR, and not
through a draft with a subsequent ready: the contract has already rejected a draft
candidate (the merge is the act, and a draft is not completed by a merge), and starting
it a second time for the sake of the same promise would mean keeping two mechanisms for
one guarantee.

**The way out of an invalidation by a foreign request** is the same as out of any
terminal one: a new candidate over X, when the queue of the wave reaches its level. The
terminalization for it is already performed by the operation of U (the record, the
closed PRs, the neutralized branches), so item 7 lets it through without additional
steps.

**The accepted remainder: the pins and the self-hash of an `approval_pending` node
describe a proposal, not an approval.** Phase 1 rewrites them before any signature, and
the cascade that takes the node into `stale` keeps exactly these values. So for
such a `stale` node they tell about the last **proposal**, not about
what the former signature covered — and the second can no longer be restored from the
file. No check suffers from this: conditions (3) and (4) are read
only at an `approved` node, and the only road back into `approved`
recomputes both values anew. It is recorded so that the next round does not read
the former wording ("the pins of a `stale` node are a record of what the signature
covered") as violated: it is true for a node that came into `stale` from
`approved`, and need not be true for one that came from `approval_pending`.

**The terminalization precedes a new candidate — but not everything that enters it
blocks.** The former request must be moved into a terminal status **in
the ledger**, its open PRs closed, the branches taken out of circulation — and only
after this does phase 1 start a new candidate. The order is the same as for the
replacement of §I10: the record is durable before the network effect, because only the
record explains the closing. The closing and the deletion of the branch are idempotent,
and a repeat plays on after a crash between the steps.

Two steps out of three are **blocking**, the third is not, and the distinction here is
not stylistic:

- the record of the terminal status and **the closing of the open PRs** block. An open
  candidate of a buried request stays mergeable, and its merge would create a signature
  under a proposal that the contract has already taken off the table — that is, exactly
  the lie for the sake of whose ban §I12 is written;
- **taking the branch out of circulation does not block.** With a unique name per
  request (`A` above) the old branch does not hinder the new request in anything: the
  names are different, the adoption goes by the recorded `head_sha`, there is no
  collision. A remaining branch is litter not cleaned up, not a danger.

The distinction must be written down, because otherwise the contract loops on
its own example: the deletion of the branch goes through a primitive that §I12 itself
calls indistinguishable (`delete_remote_branch` returns `False` both in the absence of
rights and when the branch is already gone, issue #177). Make this step blocking — and
a workstream where the deletion is not confirmed will **never** be able to start a new
request, although there is nothing to hinder it. The rule about an unestablished fact
("do not bury, repeat") would not help here: it keeps a request alive, and this one
is no longer alive anyway.

If the PR of a terminalized request **was reopened from outside**, the reconciliation
**refuses**, and does not acknowledge two live requests: the terminal record says
one thing, the forge another, and resolving this divergence silently means choosing for
the human which of the two proposals to consider the real one. The refusal names both
records, both PRs and the transition: **close the reopened PR**, after which
the recovery goes the ordinary way. The transition is human intentionally —
the divergence was created by a human, and only they know what they meant; closing
what was reopened by the mechanics would mean cancelling their action silently.

**How the approval gets into base — the surface.** The gate reads `base` (in
a reissue this is step 5 of the order of §I2), so both the request and the envelope must
end up there, and devtools writes into the neighbour repos only by a PR:

- **candidate branch per request** — `spec/<ws-id>-approve-<W>-<K>-<A>`, where `W` is
  the number of the **wave** (one pass over the DAG), `K` is the ordinal number of the
  step (level) inside it, `A` is the ordinal number of the **request** inside this step;
  the PR is an ordinary one, not a draft, and is created at once with the label
  `human-merge-required`;
- **several calls of one step accumulate in this branch**: each reads
  its head, adds its node and its cascade trace, and does not create a second PR.
  Reading the head is mandatory — otherwise the second call of the step would wipe out
  the work of the first; whereas **the readiness of the upstream is still reconciled by
  `base`** (item 2), and in this lies the difference from the former wording, where both
  were checked by the head of the
  branch;
- **all the files changed by a call go by its commit** — the node taken out for approval
  and the whole recursive `stale` trace. A partial commit would leave in the branch an
  `approved` node with a false pin, that is, the very thing the cascade must not
  allow;
- **finalizing branch** — `spec/<ws-id>-approve-<W>-<K>-<A>-final`, one PR
  for the same request, only the envelope; the label `human-merge-required` on it — only
  under the human policy (the amendment of §I9 of 2026-09-14, ADR-ECO-011 D5);
- **the candidate is merged by a human** (§I9) from `authorized_approver_accounts`:
  their merge creates the signature. The finalizing one only records it and **is merged
  by the agent by default** from the same call of `--approve-node` — with a pin to its
  own envelope and a gate on the form of the diff (the amendment of §I9). "A human" here
  is a rule of the process; the mechanism sees an account (§I12);

**The wave number is derived from the ledger, not from the existing branches** — the
same device by which §I1 chooses the number of the delivery revision, and for the same
reason: a branch could have been deleted after the merge, or could have remained from an
entry that died. `W` is taken as the maximal recorded plus one; **the old waves do not
take part in the choice of the number** and are not subject to reuse.

**`W` is fixed per WAVE, not per call** — otherwise the accumulation of calls in one
branch (the step above) does not happen at all: every call would go to its own
name, and "the second call of the same step" would never get into the same PR. The
number is chosen **once, at the start of the pass**, and from then on all the calls of
this wave take `W` **from the record**, and do not recompute it.

**A wave is one unfinished PASS of approval of the active DAG, not the lifetime
of one request** (the owner's decision). The definition:

- `W` **is created at the start of the pass** and lives until one of the **two
  closed outcomes** has occurred (`completed` or `obsolete`, below);
- **between the completion of level `K` and the creation of `K+1` the wave stays
  alive**, even if there is no live request at that moment;
- `K` grows by the **topological levels** inside `W`;
- `A` grows at a repeated request of the same `W`/`K` after `invalidated`;
- the completion of the request of the **terminal level** does **not** close the wave
  by itself: the fate of the wave is written by **the reconciliation after a converged
  gate** of the delivery — and `completed` only when the predicate of honest approval
  has converged on the **whole** recorded DAG (below).

The distinction is not terminological: the former wording said "the wave lives while
there is an unclosed step on it", and was read as "while there is a live request". This
definition **refutes itself at the very first level**. Dependent levels in one
candidate PR are forbidden, and the readiness of the upstream is checked by `base`
(item 2), so level `K+1` cannot be started earlier than level `K` is merged and
finalized — and between them there exists **a gap without a single live request**.
Should the wave close there, `W` would grow by levels, `K` would **never** grow, and `A`
would not grow **at all**: a recovery after `invalidated` would go into a new wave and
get a new name without any `A`. Then the section below too — "`A` distinguishes the
attempts within a step, and without it the recovery looped" — would become wrong,
and `A` itself a dead letter: the contract would carry a component of the name that
distinguishes nothing, and the explanation of why it is needed would be false. The gap
between the levels is **the normal middle of the pass**, not its end.

**A wave carries an intent — the recorded composition of the active DAG.** The pass is
not opened on an empty spot: at the moment `W` is created the wave records **over which
exactly DAG** it goes — the composition of the nodes and its fingerprint — by the same
device by which the revision of §I4 fixes `dag` and `base_sha` in `op_start`. Without
this "a pass over the DAG" stays a figure of speech: one can say that the pass is
finished or made meaningless only about the **recorded** composition, not about the one
that happens to lie in base
now.

**The status of the wave is durable, not derived** — on the same ground on which
the status of a request is durable ("Why the status is durable, not derived" above). A
wave is a record in the ledger with its own number, its own intent and its own state;
the requests refer to it by the field `W`. Deriving the closing from the state of the
requests is not allowed exactly because there are no live requests in the gap between
the levels: any derivation would close the wave exactly where it must live. From here
the choice of the number in the paragraph above is executable too: "the maximal recorded
plus one" is read by the records of the waves, not by the branches and not by the
requests.

**A wave has exactly two closed outcomes** (the owner's decision) — not a general phrase
"terminalized", but a list out of which one cannot fall:

- **`completed`** — the **recorded** DAG is honestly approved as a whole. This is the
  same predicate as that of the delivery gate (below), applied to the composition from
  the intent; it is written by a successful gate — as a journal effect, not by its own
  judgement (below);
- **`obsolete`** — it is **positively established** that the current composition of the
  active DAG **differs** from the one recorded in the intent. **Both** compositions
  (their fingerprints) and the reason are preserved. There is nothing to finish a pass
  over a composition that no longer exists with: the remainder of the wave is not
  "abandoned" but made meaningless. It is written by the call that established the
  difference — `--approve-node` or the reconciliation after a converged
  gate (below); there are two writers, because each of them can compare the composition
  as well.

`obsolete` is not "something changed" and not a guess by indirect signs, but
an established difference of two recorded values, exactly like `invalidated` for a
request: the reason **lives in the record**, and is not derived at the next read. Both
compositions are preserved for the same reason for which a refusal on a diverged pin
must name both values — otherwise the record says "it became different", not saying
what it was and what it became, and the audit is forced to guess.

**`obsolete` belongs to §I12, not to §I8 — and this is not a trifle of belonging.**
The comparison here is its own: `current DAG` **↔** `wave.intent.dag`, that is, the
current composition against the composition recorded **by this wave**. §I8 answers
another question — "is it the same active DAG as that of **the previous delivery**" —
and on a new workstream does not answer at all, because there is no previous delivery.
Delegate `obsolete` there — and on a new workstream, where the waves are in fact started
first, the outcome would become unreachable for a reason that has nothing to do with
the wave.

What stays common is **the computer of the composition of the active DAG**: one
procedure that reads the composition, and both consumers call it. This is exactly the
boundary that is right in the predicate of approval as well: what must be shared is the
**computer**, not the judgement. §I8 compares its pair of values, §I12 — its own; what
they have in common is the answer to the question "what is in the composition now", and
a second way to get it is not introduced by the same rule by which a second definition
of approval is not introduced (below).

**A composition that cannot be established does not close the wave: it stays ALIVE with
`UNAVAILABLE`.** This is not a separate rule, but one more consequence of what is
already written below ("An indistinguishable outcome is considered a temporary
impossibility to establish the fact"): a positively established semantic fact
terminalizes, a collapsed outcome — never. The composition of the active DAG could not
be read (the spec is unavailable, the frontmatter cannot be parsed, the network) — the
wave is alive, `obsolete` is not written, nothing is closed, the diagnostics say "the
composition is not established, the wave is kept". The same typed result as for a
request: `UNAVAILABLE` is not `ABSENT`.

We do **not** introduce an explicit operation of folding a wave now. The operator does
not need it: `completed` is written by the reconciliation after a converged gate,
`obsolete` — by any call that established the difference of the compositions, and a live
wave with an unestablished composition does not hinder
anything
(the next call goes into the same one). Both outcomes occur **as a side effect of work
already being performed**, and there is nobody to ask for them separately. A command
whose only task is to close a record would give a manual edit of the journal in the
guise of an operation, and §I4 forbids it.

Every state has ways out, and they are different:

- **a wave between the levels** (there are no live requests, the DAG is not approved) —
  the way out is normal: the next `--approve-node` starts level `K+1` **in the same**
  `W`, having read it from the record. There is nothing to reconcile: the record of the
  wave survives the gap by
  construction;
- **a wave all of whose requests are terminal, while the DAG is not approved** — the way
  out is the same as out of any terminal request: a new request `A+1` at the same level
  (item 7 forbids only two **live** ones). The recovery stays inside the former
  `W`/`K` and grows `A` — it is for this that the wave must survive the death of all its
  requests;
- **a wave with `UNAVAILABLE`** — the way out is into the next call, which **will
  establish** the composition: it will either converge with the intent (the pass
  continues) or diverge (`obsolete`). There is nothing to wait for and nothing to repair
  by hand;
- **a wave `completed`, recorded by the gate** — the way out is into **a new pass**: the
  next wave gets `W+1`. It is needed when the DAG has got a debt again (a cascade
  from a correction, a moved upstream), and is opened by the very first
  `--approve-node`. There is no dead end here in either direction: the delivery has
  already passed, and if nothing changed after it, `--approve-node` over an honestly
  approved node is a real no-op, and a wave is not started at all;
- **a wave `obsolete`, closed by `--approve-node`** — the way out is by the same call:
  it is entitled to start a new `W` **at once**, not requiring a separate entry. The old
  wave is closed, the new intent is written by the new composition; the former pass is
  not resurrected and is not subject to playing out. By one call — because both actions
  follow from one and the same read composition: separating them would mean reading
  the composition twice and getting the right to diverge between the reads;
- **a wave `obsolete`, closed by the reconciliation after the gate** — the way out is
  into **the next `--approve-node`**, which will start a new `W` by the current
  composition. A delivery does not open a new wave and is not entitled to open one:
  starting a pass is the work of `--approve-node`, and the reconciliation has exactly
  one right, to close the former one (below). There is no dead end here: a closed wave
  holds nothing, and the debt because of which a pass will be needed is declared by the
  statuses of the nodes, not by the record of the wave;
- **a wave whose `completed` record the gate could not persist** — the delivery refused
  **without external effects**, so there is nothing to change: the way out is into a
  repeat. The branches and the PR are not created, the predicate will converge again,
  the record will be repeated idempotently. This is the
  only state in the list that lives outside `--approve-node`, and therefore
  it is named separately.

**The terminality of ALL the requests does not close the wave.** It is written as a
separate line, because this is exactly the same temptation as the "cheap" check of the
closing below: "no live requests are left" looks equivalent to "the pass ended" and
diverges from it silently. The death of a request is not a result of the pass, but its
failed step; the result of the pass is described only by the two outcomes above. A wave
all of whose requests are `invalidated` is a wave that **has** a request `A+1` **ahead
of it**, and by no means a completed one.

For the choice of the number `completed` and `obsolete` are indistinguishable: both are
"old", both are not subject to reuse. The distinction is a journal one — it answers the
question of how the pass ended, in the same way in which `abandoned` and `invalidated`
distinguish how a request ended: one pair is about a decision, the other about
circumstances.

**The ground of the closing is the predicate, not the last request** (who fixes it
is analysed below: the fate of the wave is written by the reconciliation after a
converged gate). The temptation to close the wave on
the completion of the request of the terminal level is understandable — this level is
the last in the topological order — but it is wrong, and wrong by a property of the DAG
itself: **the active DAG is not a chain**. It may have nodes that do not lie on any
path to the terminal one, that is, **outside its transitive closure**; the approval
of the terminal level does not concern them at all, and an edit of such a node does not
get even into the artifact anchor (§I2, the same argument). Having closed on the last
request, the wave would declare the pass to have taken place, leaving in the DAG a node
that the queue did not reach — and the next pass would open under the number `W+1` over
the unfinished work of the previous one, having lost the accumulation of calls exactly
where it is needed
most.

Therefore `completed` is checked **by the same predicate as the delivery gate** — not
"a similar one", but literally that one: every node of the DAG is honestly approved by
all four conditions (§I7, §I2 step 5). This does not start a new mechanism — the
predicate is already written and is already called; at the wave it gets **a second place
of application, not a second wording**. The predicate did not converge — the wave
**stays open**, and the call names the nodes that did not pass by the same diagnostics
as the gate.

The difference is in one thing: the gate applies the predicate to the **current** active
DAG, and the closing of the wave — to the composition from its **intent**. Usually this
is one and the same set of nodes, and then there is no difference at all. They diverged
— the comparison of the compositions gives `obsolete` **earlier** than the predicate
manages to converge or not converge: the wave is closed not because the nodes are not
approved, but because the nodes are already different. The order of these two checks is
therefore fixed — first the composition, then the predicate. The reverse order would
declare `completed` to a pass that in fact went over an outdated composition and could
"finish approving" it entirely, knowing nothing about the node that
appeared.

**There must be no second definition of approval in the contract** — neither here nor
anywhere else. The requirement is written as a separate sentence, because the temptation
is predictable: a "cheaper" check would suffice for the closing of the wave (all the
requests are completed, the last level is passed), and such a check would look
equivalent exactly until the first node outside the transitive closure. From then on the
two definitions diverge silently — and this is precisely the disease of which the
contract has already been cured twice: `authority-root`, where one concept got two
boundaries, and the branch names, where the identity got a second source besides the
recorded one. Both times the divergence was discovered not by reasoning but by a
breakage. If it becomes necessary to change what is considered honest approval, **one**
place has to be changed, and after the edit both consumers must read the new value
without a single edit on their
side.

**The wave is closed by a successful delivery gate — as a journal effect** (the owner's
decision). Who exactly writes `completed` must be named, because
the predicate itself writes nothing, and in the prescribed order of work **the last
`--approve-node` does not exist**: after the merge of the finalizing PR of the last
level the predicate converges, but the operator goes into `deliver_for_run` or
`--supersede`, and there will be no more call that would notice the convergence. When
`--approve-node` is called the next time, it is already a correction — the predicate
does not converge, the wave is not closed, and **the second pass inherits the `W` of the
first**. That is, `W` stops meaning "one pass" in exactly the way for the sake of whose
ban this whole section is written. `completed` was unreachable in the contract's own
order of work — a defect of the same kind as the six dead ends of §7: the state
is declared, there is no road into it.

**The normative order is four steps, and the boundary between the second and the third
must not be erased** (the owner's decision):

1. **the gate** checks the honest approval of **the current active DAG** — by all
   four conditions of the predicate, as before (§I7, §I2 step 5);
2. **did not converge — a refusal WITHOUT records.** Neither the fate of the wave nor
   anything else;
3. **converged — the open wave is reconciled**, and this reconciliation has exactly
   three outcomes:
   - the intent **matched** the current DAG → `completed`;
   - the intent **positively diverged** → `obsolete` (both compositions and the reason);
   - there is no live wave **or its fate is already recorded** → there is no additional
     record;
4. **only AFTER the durable record of the fate of the wave** do the delivery effects
   begin — the branch, the commit, the PR, the record of the revision.

**The match of the intent is not a part of the approval gate** — the terminology here is
load-bearing, and the two steps must not be confused. The gate (step 1) judges the
**DAG**: whether the nodes are approved. The reconciliation (step 3) judges **the record
of the former pass**: how it ended. These are different subjects, different values and
a different time — the second is performed **only when the first has converged**, and
therefore does not touch the admission at all. To call step 3 a part of the gate would
mean saying that a delivery checks approval in two ways — and there is no second
definition of approval in the contract
(below).

Hence also the rule of reading the RC, which removes the most probable confusion:
**`obsolete` describes the FORMER pass, and the RC — the outcome of the CURRENT call.**
A wave closed as obsolete says nothing about whether the delivery that closed it
succeeded; the delivery after such a record goes on in the ordinary order.

The delimitation of rights, without which the amendment reads as giving the right to
approve back to the delivery:

- **the gate READS** — the current active DAG and the common four-condition predicate.
  This is the only source of truth for the admission, and it is the same as it was
  (§I7);
- **the gate does NOT read the status of the wave and does not use it in the admission
  decision.** The wave allows nothing and forbids nothing; a delivery over a workstream
  without a single wave record passes exactly the same as over a workstream with them;
- **there is ONE right of writing** — to fix the fate of the open wave after
  the gate has converged. This fate has two outcomes (`completed` and `obsolete`), but
  the right does not grow from their number: one and the same act is described, simply
  in full, not by half. To record a half would be worse — then a positively established
  fact ("the composition diverged") would be thrown away exactly in the case when it is
  negative, and this is the very disease that `invalidated` and
  the decision on the authorization were treated for.

The former wording — "the closing of the wave is not a condition of the delivery" —
stays correct, but it has to be read to the end: the closing is not a **proof
of approval** and is not read by the gate, yet a successful gate **must fix
an already established fact**. The difference between "does not read" and "does not
write" is load-bearing here: the right to approve is the right **to read in one's own
way**, and a delivery does not have it for a single byte. To record the inference from
a foreign predicate is not an approval but **bookkeeping**; §I7 forbids the first and
does not speak about the second at all.

**"A refusal creates no effects" remains in force in full** — and lives in step 2.
The objection against the record of `obsolete` on the path of the delivery was exactly
about this, and it is resolved by the order, not by a concession: the record appears
**only after the gate has converged**, that is, on the path of **success**. At a refusal
nothing is written in any outcome, and item 8 of §I12 ("a refusal writes not a byte…
the only thing it is entitled to record is the terminal status of the request") is not
violated by this record: it is not on its path.

**The order of the record: idempotently and BEFORE the branch, the commit and the PR.**
The same principle by which §I10 writes the intent before a single network effect, and
for the same reason — a journal fact must survive the crash that will happen next.
Hence the outcome at a failure: **the record was not persisted — the delivery refuses
without external effects**, the branches and the PR do not appear, a repeat starts from
the beginning. Idempotence makes the repeat harmless, and it is made so by the third
outcome of step 3: the fate is already recorded — the second entry writes nothing,
because the record of the wave, like the terminal status of a request, is untouchable
after the record (§I4).

A crash **after** the record is safe and requires a separate word, because
it looks suspicious: there is a closed wave in the journal, and no delivery. This is not
a desynchronization — the fate of the former pass is recorded correctly (it did end,
`completed` or `obsolete`), and a repeat simply continues the delivery. The status of
the wave asserts nothing about the delivery (the item about "does not read" above), so
a desynchronization has nowhere to come from. This also removes the question "will
`obsolete` not be lost if the delivery then crashes": the fate of the pass and the
outcome of the delivery are independent records, and the first does not wait for the
second.

**`A` distinguishes the ATTEMPTS within a step, and without it the recovery
looped.** This is the third blocker about branch names in the run, and the cause is the
same for all three: the identity was derived from the name, not from a recorded fact.
The mechanics of the loop: a request over X dies in `invalidated` (say, the candidate
is merged by an account outside `authorized_approver_accounts`); the normal recovery
is a new request, and necessarily **in the same wave** (the pass is not finished — the
whole active DAG has not become honestly approved, so the wave is alive and a new one
cannot be opened) and **at the same level** (`K` is the number of the level). So
without `A` the branch name of the new request equals byte for byte the name of the
buried one, and the rule of the crash window would adopt its PR: the new request would
record to itself the number of the dead candidate, read the facts of the same merge and
be buried on the same facts. It would become impossible to approve the node **ever** —
a loop without an exit, that is, exactly what §7 in this same
document declares forbidden. In the `abandoned` variant the same name gave
an adoption of a CLOSED-unmerged PR: the request died without reaching the human.

`A` is taken from the ledger as the maximal recorded for the pair `(W, K)` plus one
— the same device by which §I1 chooses the number of the delivery revision, and with the
same condition: the numbers of **terminal** requests are not reused. The uniqueness of
the name per request here is not a convenience of naming, but what makes the recovery
executable.

**Recognising a PR by the branch name is forbidden.** After the creation of the PR its
identity is established **only** by the `pr`, `head_sha` and the expected artifact
recorded in the request; "any PR with such a branch" must not be taken for one's own on
any path. This is the same argument by which §I7 rejected a check by a name template: a
name recognises not our work but a coincidence of a string, and it can diverge in both
directions.

The uniqueness of the name stays needed all the same, but is responsible for
**something else**: it protects the **creation** (there can exist at most one PR of
ours on such a branch), not the **recognition** (that what is before us is exactly it
is said by the recorded facts). Mixing these two roles is the mistake that the ban
closes.

**The adoption of a PR of the crash window does not contradict the ban — under two
conditions at once.** The rule "a PR on this branch already exists — we accept it" was
introduced as a cure for the window "the commit exists, the PR does not yet", and in the
former wording it relied on the answer of the forge, that is, on the name. Now it is
lawful, because:

- the branch name is unique **per request** (`A` above), so a PR on it cannot
  belong to another one — neither to a past attempt of the same step, nor to another
  wave. The uniqueness rests on three non-reusable numbers at once: `W` is not
  repeated, because the old waves do not take part in the choice of the number, `K` is
  a topological level inside one wave, `A` is not reused for
  terminal requests. Take the durable record away from the wave — and `W` would start
  repeating, and with it the collision of names would return too;
- the adoption is performed **only** when the head of the found PR matches
  the `head_sha` recorded by this request before the push. The identity is established
  by the record; the branch name only says where to look.

The head diverged — fail-closed: someone else's work under our name (§I3, the same
row). The first condition alone would not be enough: the name protects from **our**
collisions, but not from a foreign push, and the second condition closes this too. It is
written in detail, because the former wording of this rule directly contradicted the ban
two paragraphs above — and the next round would have lifted it entirely, bringing back
a crash window without an exit.

**Withholding an approval PR from an agent merge — two layers, and both are
mandatory.** The `mergedBy` check catches a bypass **after the fact** — at the moment
the fact of the merge is established, a single time (the fifth check above): the
signature is not put, but the round is already spent in vain, and the request is buried
in `invalidated`.
So a layer is also needed that prevents the normal-course error — the agent merge by
DarkFactory (ADR-ECO-011), which in this fleet is **the default behaviour**, not an
accident.

- **The policy of the owner repo (outside devtools).** A candidate PR of the approval
  circuit is merged **only by a human from the explicit allowlist** (finalize — by the
  amendment of §I9: the agent by default, the human policy is a setting of the target
  repo). The contract cannot ensure this: the merge policy lives in the target repo
  (spec-runner), and devtools is read-only towards the neighbours. It is formulated as
  **a requirement on the target repo** and is delivered there by an issue request
  (ADR-ECO-006), and is not declared fulfilled here.
- **The label is put by the one who creates the PR.** `--approve-node` must put
  `human-merge-required` **in the very call of creation** of the candidate PR (and of
  the finalizing one — only under the human policy, the amendment of §I9), not by a
  separate step after: a candidate PR without the label would mean that
  the creation was not completed, and a repeat will finish repairing it. Without this
  duty the check of the guard is meaningless — it would be reconciled against a label that
  nobody puts.
- **The automatic merging circuit must refuse fail-closed** a PR of the
  candidate form; the finalizing form is not a refusal by name (the amendment of §I9) —
  its human policy is carried by the label, and the agent merge of the finalize goes
  only from `--approve-node` with a pin and the form gate (in `accept-pr`/S7 such a PR
  is an ordinary one, with a review). **Both the branch name (candidate) and the machine
  label** (`human-merge-required`) are checked: a renamed branch keeps the label, a lost
  label — the prefix, and either of the two signs is sufficient for a refusal. This is
  exactly why a failure in attaching the label does not open the door: the half of the
  guard standing on the branch name continues to work. Auto-merge is not enabled for
  such PRs.
- **A test of the merging circuit itself** locks the behaviour: it accepts an ordinary
  PR, and rejects an approval PR **without a call of the merge API**. A refusal that
  happened already inside the API is not a proof — it leaves open that under other
  rights the merge would have passed.

**The check by the branch name here does not contradict the ban above** — they have
the opposite polarity, and this is essential. The ban concerns **recognition**:
taking a PR for one's own because the branch name matched is not allowed — a name
recognises a string, not work. Here the name works as a **guard** that can only
**refuse**: a false firing costs an unmerged PR (a human will merge by hand), a miss
is caught by the after-the-fact check of `mergedBy`. A name as a ground to refuse is
safe exactly to the extent to which a name as a ground to accept is unsafe.

The two-layer scheme is formulated as a separation of duties, not as duplication:
**prevention** removes the normal-course error (the agent merges by default),
**the after-the-fact check** catches a bypass. Neither of the layers is a guarantor
of the humanness of the act and is not called so in the contract: the first is the
prevention of a normal-course violation and defense-in-depth, the second is a check that the
merge is attributed to an authorized account. To remove the first layer is to spend
rounds on every normal-course error; to remove the second is to take the configuration of the
merging circuit at its
word.

Not to be confused with `--deliver-approve` (before devtools#386 — `--conform-approve`):
that one checks and delivers the stamp of **the tasks spec** after the owner's
`spec approve` and goes by the branch `spec/<ws-id>-tasks-approve`; there is no
normalization of the frontmatter any more. The subject here is different — the nodes of
the bundle, and `spec approve` has nothing to do with the `approved_content_hash` of the
nodes at all.

The operator's order of work in full is one and the same at both deliveries, and differs
only in what it ends with. For each level of the DAG, from top to bottom:
`--approve-node` on the nodes of the level → the merge of the candidate PR by an account
from `authorized_approver_accounts` →
`--approve-node` (or a repeat on the node) brings the finalization to the end → the
merge of the finalizing PR → the next level. When the whole active DAG is approved:

- **a new workstream:** `deliver_for_run`;
- **a reissue after a correction:** `--supersede`.

**This cycle is the wave** — one pass of approval of the active DAG, and `W` holds
it as a whole. The arrow "→ the next level" crosses a gap in which there is not
a single live request: the previous level is already finalized, the next is not yet
started. The wave survives this gap (§I12, "A wave is one
unfinished PASS"), otherwise `K` would never grow.

**The wave is closed not inside the cycle but at the exit from it** — by the successful
gate of the delivery to which the cycle leads. The place where this is visible is the
line "When the whole active DAG is approved": the last `--approve-node` in the cycle
does not exist — after the merge of the finalizing PR of the last level the operator
goes into `deliver_for_run` or `--supersede`, and there is simply no call in the order
of work that would notice the convergence of the predicate. Therefore the fact is fixed
by the one who is working at that moment — the gate, and it fixes it **as a journal
effect**, not by its own judgement: it still reads only the current DAG and the
predicate.

The gate checks the result of this path, and does not assume it.

**What a delivery — any delivery — does after this.** It only **checks**: every node
of the active DAG is honestly approved. It does not approve, does not re-stamp, does not
re-pin, does not change statuses — §I7. The check is one and the same for the first
delivery, a reissue and a replacement; they differ in what they do AFTER it, not in
what they consider an approval. Hence the observable consequence by which the check is
seen from outside: the delivery commit carries **exactly** the tasks spec, the bundle
files do not enter its diff at all.

The diagnostics of a refusal must name **every** node that does not pass with its
status (and for diverged pins — both values) and the procedure, and the procedure
is different for the three debt statuses: `draft`/`stale` and a node with the
migration debt wait for `--approve-node` in the topological order, `approval_pending` —
for the merge of its candidate PR **by an account from `authorized_approver_accounts`**,
and the diagnostics must name the number of this PR. A refusal without a procedure is
useless — the same requirement as in §I10. For a replacement (§I10) the same gate stands
in step 1, before the record of the intent and the closing of the withdrawn PR.

For the first delivery the gate is the first check able to refuse, and its refusal
is regular: a freshly generated bundle lies in base entirely `draft`, because
there is nobody to stamp it any more. This is the new order of work ("generate
the DAG → approve the nodes topologically → `deliver_for_run`"), not a regression:
devtools#110 observed exactly the same state and closed it with the stamp, now it
is closed by a human.

For a reissue the reachability of the gate is set by the order of §I2: it stands after
§I5. ~~Therefore a workstream with unapproved nodes and an unchanged upstream
ends with a traceless no-op (§I5), not with a refusal.~~ — **the statement is
refined** (the amendment of 2026-09-11; the third wording, see below): "unapproved
nodes" sounded here like any debt, and "an unchanged upstream" is unreachable under most
debts — a debt node moves `content_anchor` itself, and the gate is therefore
reachable. Which debts make up the exception — **the blind zones of §I5, see §I5**;
their composition is not retold here.

~~The explanation of the second wording: "the canonicalization does not cut `status`,
the pins and the self-hash".~~ — **the premise was false too** and is lifted separately
from the inference (review #194, the second round). The analysis is in §I5, together
with the analysis of the inference: to lift the inference without
lifting the premise would mean leaving the reader everything needed to derive the lifted
one anew.

**A false signature already lying in base is repaired by a migration re-approval.**
The predicate checks the **consistency** of the records, not their truth: a node
to which the revoked stamp attributed a foreign signature and at the same time re-pinned
it to the new blobs looks impeccable by conditions (1)–(3). It is exactly in this state
that spec-runner#410 left `20-design.md` and `25-acceptance.md` in base.

It is caught by condition (4), and caught mechanically: the `approved_content_hash` of
such nodes is **absent** — the former stamp did not write it and could not write it,
because it never read the own bytes of the node. An absent self-hash is
the migration debt (below), and the debt is extinguished by an explicit re-approval
(item 5): phase 1 computes the self-hash over the bytes taken out for approval, and the
signature is given by the merge of the candidate PR. The separate
procedure "return the node to `stale` by hand", which the former wording proposed here,
is no longer required — it was a workaround in the place of the missing
condition.

**An edit of the node body without a change of status — the remainder is lifted by
condition (4).** The first wording of §I12 declared this case a deliberate remainder:
the contract records the own approved bytes nowhere, an edit is caught only through
a downstream whose pin stops converging, and an edit of the body of the terminal node
is not caught at all. The argument against a second record was this: it would start a
second identity of the node next to the signature, with all the consequences from §7.

**The review showed that the argument is wrong, and the owner closed the remainder.**
The matter is not a missed diagnostic but a **dead end**. A correction edits the bytes
of an `approved` node without touching the frontmatter; after the merge its own pins
still converge — the upstream did not change, after all — so by the three-condition
predicate it is honestly approved, and `--approve-node` over it gives a no-op. The
cascade is launched only by a successful approve, so nobody declares the debt of the
downstream. And the downstreams lie `approved` with pins to the old blob — the predicate
is violated, `--approve-node` on them is fail-closed, there is nobody to move them into
`stale`. The workstream is locked: the sole node whose approve would move the matter
off the spot is considered already approved.

The second half of the finding is deeper than the dead end: the signature of the changed
node now covers bytes that the human did not see — and the predicate does not catch
this **by construction**, because it remembers foreign bytes (the pins) and does not
remember its own.

Hence `approved_content_hash`. It is not a second identity of the node next to
the signature, but **the missing half of the very same one**: a signature is a statement
about bytes, and the record of which exactly is a part of the statement, not
a value competing with it. The pins and the self-hash each answer one half
of the question (§7 forbids the reverse — one value for two questions), and without
the second half the signature is unverifiable in principle. The terminal node, which
has no downstream, is now covered on a par with all: everyone has a record of its own.

**What is not an approval.** The list is closed and is important exactly in that every
item was once taken for an approval:

- **the merge of the bundle PR.** The decision devtools#110 equated an initiated merge
  to an approve, and the stamp of the first delivery stood on this. In this part it is
  revised (§I7): the merge brings the bytes of the bundle into base and nothing more;
- **the checkpoints of `plan --gated`.** The owner's decision: they **do not replace**
  a node-approve — they do not leave a durable signature tied to the exact blobs
  of every node. They can be considered an equivalent only after such
  evidence appears, and until then they are not considered an approval in any
  rule of the contract. The reservation is written here, and not "implied": this is
  exactly how second mechanisms that fill the same value appear;
- **the merge of the finalizing PR** (§I12, phase 3). It records into the node a
  signature that has already taken place, and does not create it: the signature is
  formed by the facts of the merge of the candidate PR. The first wording said this
  about the approve PR as a whole and was wrong in this — the error is lifted together
  with the mechanism "a signature from the active login";
- **`spec approve` (spec-runner)** — a separate mechanism for the tasks spec, having
  nothing to do with the approval of the bundle nodes.

The reverse, and it is important to exactly the same extent: **the merge of the
candidate PR IS an approval** — it is the act (§I12). The difference from the merge of
the bundle PR is not in the form but in the subject: the bundle PR brings bytes in, the
candidate PR takes **concrete bytes of a concrete node** out for a decision and means
nothing but this decision.

**The boundary of the migration: an absent self-hash is a debt.** The former wording
declared the opposite ("bundles already approved need not be re-approved"), and the
owner **revoked** this boundary: the finding of the review proved that without
`approved_content_hash` the own bytes of an approved node are **unverifiable in
principle** — not "poorly verifiable", but not at all. An approval that there is
nothing to present with has nothing to present to the gate.

The rule: a node without `approved_content_hash` is considered to carry **the migration
debt**. It is extinguished once and in the ordinary way — by a topological re-approval
of the whole active DAG before the next **real** delivery of this workstream.
No special mode, separate flag or mass migration over the fleet is
introduced: the debt is presented by the same gate and extinguished by the same calls of
`--approve-node` as any other.

This is the price of the finding, not an ornament of the contract: one has to pay for
every approval put by the mechanics before 2026-09-10, because none of them
recorded which bytes it approved. The price is limited and one-time — after the
re-approval the workstream lives by the general rule, and the next delivery is checked
in full.

**The debt does not wake workstreams that are not touched — but the migration one
does.** The traceless no-op of §I5 stands before the gate (§I5, §I2 step 4), so
`--supersede` on a workstream whose upstream did not change ends with RC 0 and without
any record at all. ~~Even if its whole DAG carries the migration debt.~~ —
**the reservation is lifted** (the owner's decision of 2026-09-11):
a workstream with the migration debt does not reach the no-op, its recorded
`content_anchor` is v1, the comparison with v2 cannot be established, §I5 does not fire,
and the gate gives RC ≠ 0. The full rule is the block "A legacy workstream after the
cutover".

The promise of RC 0 stays true exactly for what it was introduced for: for
a workstream **without** a debt, whose upstream did not change. The debt is presented
when a delivery is really ahead.

The duty of the no-op to name the debt nodes is kept and does not address an empty
set: addressed to it are **the blind zones of §I5** — their composition, the names of
the classes and the coupling are defined in §I5 and are not retold here. The message of
the no-op must **name** such nodes, so that the operator learns of the debt in advance,
not at the moment when the reissue is needed urgently.

### I12.w. The request of a wave — over the bytes of the wave branch (2026-09-22)

The spec `2026-09-22-sequential-node-approval-design.md` moves the human
gate inside the authoring: the nodes are approved **by waves** by the levels of the
DAG, and §I12 **does not change** in this — only the source of the bytes of the node
for the request changes.

- The request of a wave (`propose_from_source`) reads the nodes from **the commit of
  the wave branch** — the field `source_sha` of the request (write-ahead, together with
  the intent); without the field the request reads base, as before (a re-approval of
  the `stale` levels after `--reopen`). The self-hash is computed over these bytes, the
  pins of the DAG upstreams — over base (their envelopes lie there), the source layer of
  the charter — over `source_sha`, and it travels into the branch of the request
  together with the node (W1).
- The rule of the composition of base in the wave mode (`state.authoring == waves`) is
  **a prefix of the DAG by levels**; a "hole" in the levels is a refusal. It is the mode
  of the run that switches it, not the presence of `source_sha`.
- The `stale` cascade skips the nodes that are not in base yet; the predicate
  of the delivery (`read_dag_state`) still does not forgive an incomplete base.
- The generation of a node in the `source_sha` mode is `max(version in base, version in
  the source) + 1`: "one act — one generation".
- The body of the candidate carries `run-id:` — the recovery of the ledger of a wave
  run goes by the candidate PR of the last wave.
- The review of the candidate = the publication of the edge-check (an evidence commit on
  top of the head of the request with a rewrite of `head_sha`, an approving review with
  the marker `ai-prosto-edge-check`); the surface of the commit of the request is the
  files of the nodes, the cascade, `00-discovery/*` for W1, `evidence/edge-check/` —
  otherwise a refusal before the PR.

There are **six** human acts per bundle: five merges of a candidate (W1–W5;
design+acceptance — by one request of the level) + the approve of the tasks spec. The
table of the correspondence of the acts to the three gates of the owner is in the spec
of the waves (§2).

## 4. Observable behaviour (for acceptance)

| Input | Observable | RC |
|---|---|---|
| `--supersede`, `content_anchor` changed, the former delivery is merged | a new branch `-v<N>`, a new PR, the revision `tasks-deliver-v<N>` with both anchors, the version of the spec +1 | 0 |
| `--supersede`, `content_anchor` equals the one recorded at the last delivery | "the upstream did not change — a reissue is not required"; there is no branch, commit or PR; the no-op adds no records **of its own** to the ledger — neither `started` nor a new revision. `run.json` is byte for byte the former one, **if the reconciliation of §I3 had nothing to do**; its own transitions (for example, a revision → `abandoned`) are a lawful trace of step 2, it would have happened on the path with a delivery too (devtools#171). There **are** network calls on this path | **0** |
| `--supersede` twice in a row without edits of the upstream | the second launch is the same no-op, and it is already traceless byte for byte: the reconciliation did its work at the first launch; `v3`, `v4`, … are not started (the live defect of PR #165: the artifact anchor never matched because of the signature) | **0** |
| `--supersede`, the revision is `completed`, its PR is OPEN | the existing PR is returned; `v<N+1>` is not created | 0 |
| `--supersede`, the revision is `started`, the PR is OPEN, the identity converged | the delivery continues in the same branch | 0 |
| `--supersede`, the revision is `started`, the PR is MERGED, the identity converged | the op is completed with this PR | 0 |
| `--supersede`, the PR is CLOSED-unmerged | fail-closed: the branch is rejected by a human | ≠0 |
| `--supersede`, the identity did not converge (the `head`/artifact are foreign) | fail-closed with an indication of the divergence | ≠0 |
| `--supersede`, a `started` revision, base moved, it has NO PR | the old revision → `abandoned`, the next `N` is started | 0 |
| `--supersede`, a `started` revision, base moved, the PR is OPEN | fail-closed with the name of the PR; `--abandon-revision <N>` is required | ≠0 |
| `--abandon-revision <N>` | the revision → `abandoned` with a reason; the next launch starts a new `N` | 0 |
| `--supersede`, the `head`/`tasks_blob` of the PR did not match the intent | fail-closed: foreign work under the same branch name | ≠0 |
| `--supersede`, the composition of the DAG differs from the previous delivery | fail-closed: "this is not a reissue but another delivery" | ≠0 |
| `--supersede`, every node of the active DAG is honestly approved (§I12) | the delivery is performed; the commit carries **only** the tasks spec, there are no bundle files in the diff; the signatures and the statuses of the nodes are verbatim the former ones | 0 |
| `--supersede`, there is a `stale` or `approval_pending` node in the active DAG | fail-closed of §I12: the mechanics do not extinguish the debt. The diagnostics name the node, its status and the procedure (`--approve-node <id>` → the merge of the candidate PR by an account from `authorized_approver_accounts` → the finalization → the merge → a repeat). There is no branch, ledger record or commit | ≠0 |
| `--supersede`, there is a `draft` node in the active DAG | fail-closed of §I12 by the same check and with the same procedure | ≠0 |
| `--supersede`, the node is `approved`, but its `upstream_hashes` diverged from the actual blobs of the upstreams, **and the upstream changed** | fail-closed of §I12: the signature stands under bytes that are not in the tree. The refusal names both values of every diverged pin; no silent re-pinning happens (this is the defect spec-runner#410) | ≠0 |
| `--supersede`, an `approved` node with diverged `upstream_hashes`, **the upstream did not change** | a traceless no-op of §I5, RC 0 — this is **class 2 (the substituted)** of the blind zones of §I5, the composition and the justification are there. The message of the no-op must **name** the node. The input is coupled with the row about the empty signature: the coupling is described in §I5, and the two rows are usually observed together | **0** |
| `--supersede`, an `approved` node with an empty `approved_by`/`approved_at`, **and the upstream changed** | fail-closed of §I12: the contract does not let "approved" without an approver through | ≠0 |
| `--supersede`, an `approved` node with an empty `approved_by`/`approved_at`, **the upstream did not change** | a traceless no-op of §I5, RC 0 — and this is NOT a hole: §I5 answers solely about the content of the upstream, which is indeed unchanged. This is **class 1 (the cut-out)** of the blind zones of §I5, the composition and the justification are there. The message of the no-op must **name** such a node: had it kept silent, the operator would not learn of the debt from anywhere until the day when the reissue is needed urgently | **0** |
| `--supersede`, the nodes of the DAG carry the **migration** debt (`approved`, but without `approved_content_hash`), the upstream did not change | ~~a traceless no-op of §I5, RC 0~~ — **the row is lifted** (the owner's decision of 2026-09-11): it was unreachable and contradicted the row about the incomparability of the epochs below. The recorded `content_anchor` of such a workstream is v1, the comparison with the current v2 cannot be established, §I5 does not fire, and the call reaches the gate of §I12. The gate does not let a debt node without `approved_content_hash` through: **RC ≠ 0** without a branch, a revision or a PR; the diagnostics name the debt nodes and the approval procedure. Auto-adding `approved_content_hash` is forbidden — it would be a retrospective legalization of bytes without an approval event | **≠0** |
| `--supersede`, a node rolled back into `draft`/`stale`/`approval_pending` | a no-op does NOT happen: the canonicalization does not cut out `status`, so `content_anchor` diverged, §I5 does not fire — the call reaches the gate of §I12 and gets a refusal with a list of the debt nodes and the procedure. This is the work that `status` carries in the canon: had we hidden it, the traceless no-op would swallow a gate that was not passed | ≠0 |
| `--supersede`, the nodes are re-approved without an edit of the bodies (`version` grew, the content and the canonical upstreams are the same) | a traceless no-op of §I5: the canonicalization cuts out `version` (the amendment of 2026-09-11), the generation of the act is not content. The former wording promised a new revision here — the statement is withdrawn | **0** |
| `--supersede`, the recorded `content_anchor` is **v1** (the epoch before the amendment of the canonicalization), the current one is v2, **the active DAG is approved as a whole** | `comparison: unavailable`, as for a record without the value at all: the epochs are incomparable, and declaring them equal or substantively different is equally forbidden. §I5 does not fire, the gate of §I12 passes, the reissue goes the ordinary way and records the v2 baseline; the outcome is one-time **per record**, the next check is ordinary and provable | 0 |
| `--supersede`, the recorded `content_anchor` is **v1**, there is a debt in the active DAG (including the migration debt — `approved` without `approved_content_hash`) | fail-closed of §I12 **without** a preceding no-op: there is nothing to compare v1 with v2 by, so §I5 kept silent and the gate is the first check able to answer. There is no branch, revision or PR; the diagnostics name the debt nodes and the procedure. RC 0 for legacy is **no longer promised** here (the owner's decision of 2026-09-11) | ≠0 |
| `--supersede`, the upstream changed, the DAG is approved as a whole after the correction | the delivery is performed; the `approved_by` of every node is the `mergedBy` of its candidate PR, `approved_at` is the `mergedAt` of the same merge (§I12, phases 2–3); there are no facts of the correction PR or of the bundle PR in the signature | 0 |
| `--supersede`, a resumption of a revision recorded before 2026-09-10 (carries `signed_nodes`/`approval_pr`) | fail-closed with a procedure: `--abandon-revision <N> --reason …`, then the ordinary `--supersede`; it cannot be continued — its `prospective_anchor` is computed over the stamped tree (§I4) | ≠0 |
| `--approve-node <id>`, the node is `draft`, the direct upstreams are honestly approved **in base** | phase 1: the node → `approval_pending`, `version + 1`, the pins are recomputed from the actual blobs of the upstreams, `approved_content_hash` — from the own bytes of the node, `approved_by`/`approved_at` **are not written**; the downstreams are moved into `stale` **recursively** — the branch of the cascade goes down while it meets `approved`, and breaks off at the first node already in debt; the commit carries the node taken out and the whole trace of the cascade in full; a candidate PR (not a draft) is created | 0 |
| `--approve-node <id>`, the node is `stale`, the direct upstreams are honestly approved in base | the same: the debt is taken out for the decision of a human, the signature will be taken from the merge | 0 |
| `--approve-node <id>` repeated over an honestly approved node (all four conditions, the self-hash matched) | a real no-op: the file is not rewritten, `version` does not grow, a candidate PR is not created, the downstream is not touched | 0 |
| `--approve-node <id>`, the node is `approved`, the pins are correct, `approved_content_hash` **diverged** (a correction edited the body, did not touch the frontmatter) | phase 1 in full: `approval_pending`, a new self-hash, `version + 1`, the recursive cascade, a candidate PR. This is the exit from the dead end: without condition (4) the node would be considered approved, the cascade would not fire, and its downstreams would be fail-closed forever | 0 |
| `--approve-node <id>`, the node is `approved`, the pins are correct, `approved_content_hash` **is absent** (legacy before 2026-09-10) | the same phase 1: the migration debt is taken out by an ordinary request, there is no separate mode | 0 |
| `--approve-node <id>`, a downstream has an `approved` downstream of its own | both are marked: a change of status changes the file, and the file enters the pin of the next level — a one-level cascade would leave an `approved` node with a false pin | 0 |
| `--approve-node <id>`, the branch of the cascade runs into a node already lying `draft`/`stale` | the branch breaks off: the debt is declared and the file does not change; the recursion is finite without a counter | 0 |
| `--approve-node <id>`, there is a node in `approval_pending` in the closure | it is moved into `stale` (the signature, `version`, the pins and the self-hash are kept), and the cascade continues from it: its debt was declared about another upstream, and the proposal over it is computed against a blob that no longer exists | 0 |
| after any call of `--approve-node` | no `approved` nodes with false pins are left in the tree — the same property that the gate of §I12 then checks | 0 |
| `--approve-node <id>`, the first call of a step in a **new** wave | an **ordinary** (not a draft) candidate PR of the branch `spec/<ws-id>-approve-<W>-<K>-<A>` is created; the wave is opened **by a durable record with an intent** (the composition of the active DAG and its fingerprint), `W` = the maximal recorded + 1 (the old waves — `completed` and `obsolete` — do not take part), `K` is the level, `A` is the number of the request inside the step. The PR carries the label `human-merge-required`, put in the very call of creation | 0 |
| `--approve-node <id>`, the first call of a step in an **already open** wave | `W` is taken **from the record** of the wave, and is not recomputed: otherwise every call would go to its own name and there would be no accumulation in one branch at all | 0 |
| `--approve-node <id>`, level `K` is merged and finalized, there is no live request, the DAG is not approved as a whole | the wave is **alive**: level `K+1` is started in **the same** `W`, read from the record. The absence of a live request does not close the wave — otherwise `K` would never grow, and `A` would not grow at all | 0 |
| `--approve-node <id>`, **all** the requests of the wave are terminal, the DAG is not approved | the wave **is not closed** — neither into `completed` nor into `obsolete`: the death of a request is not a result of the pass, but its failed step. The recovery stays inside the former `W`/`K` and grows `A` | 0 |
| `--approve-node <id>` of the request of the terminal level is completed, but a node **outside the transitive closure** of the terminal node is not approved | **the chosen node is processed successfully**, so the call is successful; the wave **stays open** all the same — `completed` requires the honest approval of the **whole** DAG recorded in the intent. The diagnostics name the remaining debt nodes. It becomes red later, at the delivery, not here: the call is not obliged to refuse for work that it was not asked to do | **0** |
| `deliver_for_run` / `--supersede`, the gate converged, there is an open wave with a **matching** intent | the reconciliation after the gate writes **`completed`** to the wave — as a journal effect of an already converged predicate, not as a part of the gate itself. The record is idempotent and is performed **before** the branch, the commit, the PR and the record of the revision; the delivery continues in the ordinary order | 0 |
| the gate converged, but the record of the fate of the wave could not be persisted | the delivery **refuses without external effects**: there is no branch, commit or PR. A repeat passes the gate anew and repeats the record idempotently | ≠0 |
| a crash right **after** the record of the fate of the wave, the delivery is not completed | not a desynchronization: the fate of the former pass is recorded correctly, a repeat continues the delivery. The status of the wave asserts nothing about the delivery, so there is nothing to diverge either | 0 |
| the gate converged, there is an open wave, but its intent **positively diverged** from the current composition | the reconciliation after the gate writes **`obsolete`** to the wave (both compositions and the reason), not `completed`: the pass went over another composition. The delivery continues in the ordinary order — `obsolete` describes **the former pass**, and the RC — the outcome of **the current call**. This does not change the admission: the current DAG and the predicate decide | 0 |
| the gate converged, there is no live wave at all (a workstream without wave records) **or** its fate is already recorded (`completed`/`obsolete`) | the reconciliation **writes nothing additional**; the delivery goes as usual. The absence of a wave does not hinder the admission — the status of the wave does not take part in the admission decision. A second entry into a recorded fate does not write: it is untouchable after the record (§I4), and the idempotence of the step rests on this | 0 |
| the gate **did not converge** | a refusal **without any record** — neither the fate of the wave, nor a revision, nor a branch. The reconciliation of the wave is performed only on the path of success, so "a refusal creates no effects" (item 8) remains in force in full | ≠0 |
| `--approve-node <id>`, the current composition of the active DAG is **positively established** and differs from the one recorded in `wave.intent.dag` | the former wave is durably closed into **`obsolete`** (**both** compositions/fingerprints and the reason are preserved), and **by the same call** a new `W` is started by the new composition — the call brings its work to the end, so it is **a success, not a refusal**: `obsolete` describes the fate of the former pass, not the outcome of this call. The comparison is its own, §I12 (`current DAG` ↔ `wave.intent.dag`), and is not delegated to §I8: on a new workstream §I8 does not answer at all, and this comparison works | **0** |
| `--approve-node <id>`, the former wave is **already** `obsolete` in the ledger (closed by an earlier call) | a new `W` is started normally by the current composition; the closed wave does not take part in the choice of the number. The same outcome as in the row above — the two paths lead into one and the same next pass | 0 |
| the composition of the active DAG **could not be established** (there is no spec, the frontmatter cannot be parsed, the network) | the wave **stays alive** with `UNAVAILABLE`: `obsolete` is not written, nothing is closed. The diagnostics — "the composition is not established, the wave is kept", WITHOUT attributing a cause. The way out is the next call, which will establish the composition | ≠0 |
| the implementation treats an unestablished composition as a difference and writes `obsolete` | **a violation of the contract**: the same ban on heuristics as for `invalidated` — only a positively established fact leads to a terminal outcome | — |
| an explicit operation "fold the wave" | **is not introduced**: the fate of the wave is written by the reconciliation after a converged gate or by the `--approve-node` that established the difference of the compositions, a live wave with `UNAVAILABLE` does not hinder anything. A command closing a record on request would be a manual edit of the journal (§I4) | — |
| the status of the wave is used as a ground to admit or not to admit a delivery | **a violation of the contract**: the gate reads the current DAG and the predicate, the status of the wave does not take part in the admission decision. Reading the wave for the admission is exactly giving back to the delivery the right to approve, revoked by §I7 | — |
| `--approve-node <id>`, a recovery after `invalidated` in the same wave and at the same level | the request `A + 1` and a **new** branch `…-<W>-<K>-<A+1>` are started; the PR of the buried request is not adopted — the name is different. Without `A` a repeat would read the facts of the same merge and be buried on them forever | 0 |
| `--approve-node <id>`, a crash between the commit and the creation of the PR | a PR on the branch of the request is adopted **only** when its head matches the recorded `head_sha`; the head diverged — fail-closed "someone else's work is under our name"; there is no PR — it is created | 0 |
| the candidate PR is created without the label `human-merge-required` (a finalize without the label under the agent policy is normal, the amendment of §I9) | the creation is considered unfinished, a repeat finishes repairing it; the guard of the merging circuit already holds by the branch name meanwhile — the two signs are independent intentionally | 0 |
| `--replace-revision <N>`, the base moved between step 1 and step 4 (a node moved into `stale`/`approval_pending`) | fail-closed by the repeated gate of §I12 at step 4: the spec over an unapproved DAG is not delivered. The first run of the gate answered "is it worth starting", the second — "are the same bytes approved now" | ≠0 |
| `--approve-node <id>`, the second call of the same step on an **independent** node of the level | the commit is added to the same candidate PR; the call reads the head of the candidate branch, but checks the readiness of the upstream by `base`; a second PR is not created | 0 |
| `--approve-node <id>` on a node whose upstream is approved only in an open candidate branch (dependent levels in one PR) | fail-closed: item 2 reads `base`, and the final blob of the upstream is not there yet — the pin would be computed over a state that will not get into base | ≠0 |
| `--approve-node <id>`, the candidate PR is merged by an account from `authorized_approver_accounts`, there is no finalizing PR yet | the decision on the authorization is recorded durably at the moment the fact of the merge is established — `merged_by`, `merged_at`, the identity of the merge and **the fingerprint of the authorization policy**. Phase 3: the PR number, the merge commit, the candidate hash, the current upstream blobs and **the integrity of the recorded decision** are checked (the allowlist is not read again) → a finalizing PR of the branch `spec/<ws-id>-approve-<W>-<K>-<A>-final` is created, which changes **only** the envelope: `approval_pending → approved`, `approved_by = mergedBy`, `approved_at = mergedAt` | 0 |
| `authorized_approver_accounts` is changed between the merge of the candidate and the resumption | the outcome is **the former one**: the decision is already recorded, at a resumption the allowlist is not applied and the fingerprint is not recomputed. An edit of the list affects only the merges not yet classified — otherwise a configuration edit would retroactively destroy an act that has taken place | 0 |
| the fingerprint of the policy in the record does not match the fingerprint of the current list | **nothing happens**: the fingerprint is a mark of equality for the audit, not an input value of the decision. Using it as an occasion to re-authorize the merge is forbidden — this would be that very re-authorization of the past | 0 |
| a crash between the reading of the facts of the merge and the record of the decision on the authorization | the fact is not established: the request is **alive**, nothing is closed; a repeat reads the facts and classifies them anew — by the version of the policy pinned by the request | ≠0 |
| the version of the policy changed between the candidate and the establishment of the fact of the merge | an established fact about the pair of versions: the request → `invalidated` with the reason `policy_changed: the request pinned X, in force is Y`, the record of the request is preserved; a repeated establishment of the authorization is a new candidate under the new version (the approval-policy spec S6, D3 signed 2026-09-22) | ≠0 |
| the recorded decision on the authorization refers to **another** merge (the PR number, the merge commit or the head diverged from the fact in base) | fail-closed of phase 3: a permanent semantic fact — the record speaks about one merge, the forge shows another. The request → `invalidated` with a reason; no re-authorization by the new configuration happens | ≠0 |
| `--approve-node <id>`, the finalizing PR is already open | the same one is returned; a second one is not created | 0 |
| `--approve-node <id>` after the merge of the finalizing PR | the node in base is honestly approved by all four conditions → a no-op, the request is `completed` | 0 |
| the finalizing PR by composition | carries **only** the approval envelope: neither the body, nor the pins, nor `version`, nor `approved_content_hash`; the self-hash after it converges with what the human saw in the candidate PR (the projection cuts out the whole envelope) | 0 |
| `--approve-node <id>`, the candidate PR is merged by an account outside `authorized_approver_accounts` (including `ai-prosto`) | the negative decision is recorded durably together with the fingerprint of the policy; the envelope is not set. The request is durably moved into the terminal `invalidated` with a reason, the node stays `approval_pending`; the refusal **names the transition** — a repeated call starts a new candidate, and a merge by an authorized account gives a correct signature. A later addition of this account to the list **does not resurrect** the request | ≠0 |
| `authorized_approver_accounts` is not configured (the empty default) | nobody can sign: fail-closed on any merge. It is opened by an explicit configuration of the run. At phase 1 — a refusal BEFORE the creation of the candidate (devtools#278). At phase 2 (the establishment of the fact of the merge) emptiness is a LOSS of the value between processes, not a decision about the merger: a candidate under an empty policy is not created, so it was there; the fact is not established, the request is **alive**, the account was not checked, a repeat with the policy judges the same merge (`@id:approver-allowlist-process-boundary`, S7 2026-09-21: this is how a live request over candidate #315 was buried) | ≠0 |
| `--approve-node <id>`, the upstream is re-approved between phase 1 and the finalization | fail-closed of phase 3 with both values: the request → `invalidated`, the recovery by a new candidate, which will recompute the pins by the current base. If the upstream itself is still in flight (`approval_pending`), the new request will refuse by item 2 and name it — an order, not a dead end | ≠0 |
| `--approve-node <id>`, the candidate PR is closed without a merge | there was no approval: the request → `abandoned`; the increment of `version` did not get into base, there is nothing to roll back; the next call is entitled to prepare a new request | 0 |
| `--approve-node <id>`, the former request is terminal (`abandoned`/`invalidated`), its PR is closed, the branch is neutralized | a new candidate is started normally — item 7 forbids only **two live** requests | 0 |
| `--approve-node <id>` over the upstream U, there are live requests below | before the publication of the candidate of U they are invalidated durably: the PRs are closed, the branches are taken out of circulation, the reason links them with the request of U. Only after this is the candidate of U created | 0 |
| `--approve-node <id>` over U, the state of a foreign PR cannot be established or the closing is not confirmed | the operation of U is **resumable**, a mergeable candidate is not published; the request below is not killed, the request of U is alive; a repeat plays on from the same step | ≠0 |
| `--approve-node <id>` over X, whose request is invalidated by the request over U | a new candidate is started normally: the terminalization is already performed by the operation of U, item 7 forbids only two live ones | 0 |
| the request over U perished after it invalidated the request over X | the request of X stays terminally invalidated and does not resurrect by itself; a new candidate over X is allowed | 0 |
| a candidate PR (or any PR with the label) comes into the automatic merging circuit | a fail-closed refusal **without a call of the merge API**, by the candidate name of the branch OR by the label `human-merge-required`; a finalizing one without the label is merged by the agent only from `--approve-node` (the pin + the form gate), in `accept-pr`/S7 it is an ordinary PR (the amendment of §I9); auto-merge is not enabled; the `mergedBy` check at the establishment of the fact of the merge stays the second layer | ≠0 |
| an ordinary (not approval) PR comes into the same circuit | is accepted as before — the guard is narrow and does not affect the rest of the flow | 0 |
| `--approve-node <id>`, the former request is terminal in the ledger, but its PR **was reopened from outside** | fail-closed: the reconciliation names both records, both PRs and the transition — close the reopened PR; it does not admit two live requests and does not choose between them itself | ≠0 |
| `--approve-node <id>`, a new candidate on top of a non-terminalized request | fail-closed: two steps of the terminalization block — the record of the status with a reason and the closing of the open PRs (an open candidate of a buried request stays mergeable); the order durable-before-effect is the same as in §I10 | ≠0 |
| `--approve-node <id>`, the branch of the buried request could not be taken out of circulation (`delete_remote_branch` is indistinguishable, #177) | a new candidate is started: with a unique name per request the old branch does not hinder anything, and this step of the terminalization is **non-blocking**. Otherwise the workstream would never start a request | 0 |
| `--approve-node <id>`, the fact is not established: `None`/`False`/a general `rc != 0`/a network exception/an interrupted launch | the request **stays alive**: `invalidated` is not written, the PR is not closed, the branch is not deleted, a new request is not created; a repeat resumes the same operation. The diagnostics — "fact not established, the request is kept" with an indication of the check, WITHOUT attributing a cause | ≠0 |
| `--approve-node <id>`, a check of the terminalization relies on a primitive that does not distinguish the outcomes (issue #177) | the `invalidated` branch by this check is **unreachable**, and this is a lawful outcome: the request lives, it has a way out by definition (item 7). Heuristically considering `None`/`False` an established fact is forbidden | ≠0 |
| the implementation turns an indistinguishable `None`/`False` into `invalidated` | **a violation of the contract**: from outside it looks like a working terminalization, in fact it buries live requests at a network failure. Only a typed result (`FOUND`/`ABSENT`/`UNAVAILABLE`/`FORBIDDEN`) or an acknowledged unreachability of the branch is admissible | — |
| `--approve-node <id>`, T1: a recovery candidate over an unchanged node | a single line `version + 1` goes by the diff — otherwise the PR would be empty and unmergeable; the subject of the approval is presented by the body of the PR (the node, its self-hash, its pins), not by the diff | 0 |
| the body of the node is edited while the finalizing PR is open | the request is alive (an open finalizing PR is always a live one), the PR can get merged and give `approved` with a signature on top of the changed bytes; this is caught by condition (4) of the predicate at the nearest gate, the way out is an explicit re-approval (item 5) | ≠0 at the gate |
| `--approve-node <id>` on a node in `approval_pending` with an open candidate PR | a new request is not started: the call reports the PR number and waits for the human (§I9) | 0 |
| `--approve-node <id>` on a node in `approval_pending` whose bytes in base changed after the merge of the candidate | fail-closed of phase 3 by the check of the candidate hash — it **recomputes** the hash over the actual body of the node, so it notices an edit of the body; the request → `invalidated`; a new candidate will take out for approval the already new bytes | ≠0 |
| `--approve-node <id>`, the field `approved_content_hash` itself was edited in base, the body was not touched | fail-closed by the same check: the recomputed value diverged from the field, the node would not pass the predicate after the envelope either | ≠0 |
| `--approve-node <id>`, the node is `approved`, the pins diverged | fail-closed: the mechanics are not entitled to re-pin under a kept signature. The procedure — **first approve the changed upstream**, its cascade will declare the debt to this node | ≠0 |
| `--approve-node <id>`, the pins diverged, and the upstream is honestly approved by all four conditions | fail-closed with both values and with the transition: a correction in the owner repo returns the node to `stale`, then an ordinary request. The mechanics do not set `stale` here — they do not know whether the pin or the body was edited | ≠0 |
| `--approve-node <id>`, a direct upstream is in `draft`/`stale`/`approval_pending` or is `approved` with diverged pins | fail-closed: the topological readiness is not presented; the refusal names the upstream and the order of the traversal | ≠0 |
| `--approve-node <id>`, the id is outside the active DAG (or a path is passed instead of an id) | a refusal at the argument parsing with a list of the admissible node-ids; nothing is written | ≠0 |
| `--approve-node <id>` together with `--supersede`/`--deliver-approve`/`--abandon-revision`/`--replace-revision` | a refusal at the argument parsing: there is one action in a run | ≠0 |
| `--supersede`, the last delivery has no recorded `content_anchor` (legacy, including a record with `anchor` alone) | the one-time compatibility case: the revision carries `comparison: unavailable`, the reissue is performed | 0 |
| `--replace-revision <N> --reason <text>`, the revision is `completed`, its PR is OPEN, the `head` converged, the review is bot-only | the intent of `v<N+1>` with `replaces_revision`/`replaces_pr`/`replacement_reason` is recorded durably; the PR of revision N is closed by the mechanics; the PR of `v<N+1>` is created; the branch of revision N is deleted; the record of revision N is verbatim the former one | 0 |
| `--replace-revision <N>`, the `head` of the PR diverged from the `head_sha` of the intent of revision N | fail-closed with both SHAs: the PR is not closed, the intent is not written, the branch and the commit are not created | ≠0 |
| `--replace-revision <N>`, there is a review on the PR not attributed to the agent ones (or an unresolved review thread) | fail-closed with the name of the author of the review; there are no effects. The operator closes the PR manually and repeats the replacement | ≠0 |
| `--replace-revision <N>`, the PR of the revision is **merged** | fail-closed unconditionally: a merged delivery cannot be replaced under any conditions; it is cured by `--supersede` | ≠0 |
| `--replace-revision <N>`, a repeat after a crash in any window of the order of §I10 | **the same** revision `v<N+1>` from the ledger is continued: the closing and the deletion of the branch are idempotent, `v<N+2>` is not started | 0 |
| `--replace-revision <N>`, the PR of the revision is already `CLOSED-unmerged` (closed by the operator manually) | the closing step is considered performed, the replacement continues; the `head` check is not applied to a closed PR | 0 |
| `--replace-revision <N>`, the active DAG is not approved as a whole | fail-closed of §I12 at step 1 of the replacement: §I5 is skipped at a replacement (§I10), so the gate is the first check that can refuse; the PR is not closed, the intent is not written | ≠0 |
| `--replace-revision <N>` without `--reason` | a refusal at the argument parsing: the reason of the withdrawal is mandatory | ≠0 |
| `--replace-revision <N>`, the revision is in the status `started` | a refusal pointing to `--abandon-revision <N>`: there is no proposal yet | ≠0 |
| `--supersede` on a workstream where the PR of revision N is closed by a replacement | the fail-closed of §I3 does **not** occur: the closing is expected by the forward link `replaces_pr`; the work goes with the withdrawing revision | 0 |
| `--supersede`, the withdrawn PR of revision N is **merged** by a human, and the obligation is taken over by an abandoned revision | the obligation is discharged: the `replaces_*` fields are not carried over into the new revision, nobody tries to close anything, `supersedes` points to revision N | 0 |
| a repeat of the replacement (or `--supersede`) when the withdrawn PR is merged and the intent of `v<N+1>` is already recorded | fail-closed ONCE and with a procedure: fold `v<N+1>` through `--abandon-revision` and reissue by the ordinary `--supersede`; `v<N+1>` cannot be continued — its anchors are computed on a base without the bytes of revision N | ≠0 |
| `--supersede` after a partial execution: TASK-001…007 are executed, the correction added TASK-008 | TASK-001…007 keep the status (`✅ DONE`) and the checklist marks, TASK-008 comes clean (`TODO`, `- [ ]`) | 0 |
| `--supersede`, a task is reworded by the correction | comes clean: the state-free block did not match the base one, the status is not carried over | 0 |
| `--supersede`, one checklist item of an executed task changed | the task comes `TODO`, the changed item — `- [ ]`, the other items keep `- [x]` | 0 |
| `--supersede`, the task is new | clean: there is no candidate in the base spec | 0 |
| `--supersede`, the task disappeared from the bundle | it is not in the new render at all; the state goes away together with it, there is no refusal | 0 |
| `--supersede`, the correction inserted a task into the middle and shifted the numbers | the tasks below the shift come clean (the number enters the compared bytes) — the accepted remainder of §I11 | 0 |
| the first delivery (there is no base tasks spec in base) | nothing is carried over, the behaviour is as today | 0 |
| `--supersede`, the upstream did not change, the spec is partially executed | a traceless no-op of §I5: the spec is not rendered, there is nothing to carry over, `run.json` is byte for byte the former one | **0** |
| without a flag (the first delivery), the whole active DAG is honestly approved | the delivery is performed; the bundle is not touched, the commit carries only the tasks spec; the `mergedBy`/`mergedAt` of the bundle PR are not requested at all | 0 |
| without a flag (the first delivery), the bundle lies in base entirely `draft` (freshly generated) | fail-closed of the gate of §I12 with a list of the nodes and the procedure: `--approve-node` in the topological order → the approve PR → the merge → a repeat of the delivery. There is no branch, commit or PR | ≠0 |
| without a flag (the first delivery), the bundle PR is merged, but `mergedBy`/`mergedAt` are unavailable | this is indifferent to the delivery: the signature is no longer taken from the facts of a PR (§I7); the outcome is decided only by the gate of §I12 | 0 |
| without a flag, the bundle is approved by the former stamp and has not been touched since | fail-closed of the gate of §I12: its nodes have no `approved_content_hash` — the migration debt. It is extinguished once by a topological re-approval of the active DAG; the former boundary "need not be re-approved" is revoked by the finding of the §I12 review | ≠0 |
| any delivery, a node of the active DAG in `draft`/`stale`/`approval_pending`, `approved` with diverged pins or `approved` with a diverged/missing `approved_content_hash` | fail-closed by one and the same four-condition check on all three paths (the first delivery, `--supersede`, `--replace-revision`) — the rule is uniform | ≠0 |
| without a flag, the op is completed | today's behaviour: adopts the former PR (the gate is not reached — no delivery happens) | 0 |
| without a flag, the op is absent | an ordinary delivery after the gate of §I12 | 0 |

## 5. Out of scope

- Automatic detection of the need for a reissue (someone has to decide
  that the correction took place).
- A retrospective repair of the ledgers where the anchors were not recorded (see
  the compatibility case of §6 instead).
- The cascade onto the downstream artifacts of spec-runner (`status: stale` is set
  by the correction of the bundle, not by the bridge).
- **The merge policy of approval PRs in the owner repo** (§I12): the requirement
  is formulated, but the contract cannot ensure it — devtools is read-only towards the
  neighbours, and the rule is delivered there by an issue request (ADR-ECO-006). In
  scope here is only what the bridge itself does: the fail-closed of the merging circuit
  and the after-the-fact check of `mergedBy`.

## 6. The compatibility case: a delivery without a recorded `content_anchor`

The comparison of §I5 goes by `content_anchor` (§I2), so **both** categories of old
records fall under this case:

- deliveries performed before the introduction of the anchor at all — there is nothing
  in the ledger;
- deliveries that recorded only the artifact `anchor` — §I5 must not compare by
  it.

For both the comparison is impossible **by construction**, and a warning alone
is not enough: the unknown must stay unknown in the journal itself, and not
dissolve in the log.

The rule is the one-time compatibility case:

- the reissue is performed (otherwise such workstreams are unrepairable);
- the revision carries the explicit fields `comparison: "unavailable"` (there is
  nothing to compare with) and, if the composition of the DAG could not be derived,
  `dag_source: "unavailable"` (§I8) — the records fix WHAT exactly was not checked;
- the output to the operator says the same: the comparison was not performed, because
  the previous delivery did not record `content_anchor`;
- the case is one-time: the new revision records `content_anchor`, so
  the next reissue of the same workstream is already checked normally.

`comparison: "unavailable"` is not "the check passed", but "there was no check":
any subsequent audit tells one from the other by the ledger itself.

**The field `anchor` must not be reinterpreted retroactively.** The recorded `anchor`
is the artifact blob hash (§I2), and it stays that in all the old records. Neither
substituting it in the place of `content_anchor` in §I5, nor treating "the anchor did
not match" as "the upstream changed" is admissible: this is exactly the defect that
the contract repairs. The absence of `content_anchor` is `comparison: unavailable`,
not an occasion to build it up from what is recorded.

## 7. The lessons that the contract closes

Five rounds of the review of devtools#161 showed: a local fix of the order of
operations is not enough, because the reissue conflicted with the model "one branch /
one PR / the stamp inside the PR". The contract separates them explicitly: a reissue is
a new generation of the delivery with its own branch, its own PR and its own record in
the ledger, not a repeated pass over the existing one.

**One value for two questions will sooner or later collide two invariants — and
collide them in live use, not in the tests.** The first wording of §I2 defined ONE
anchor and silently entrusted it with two different questions: "are the delivered bytes
identical" and "did the upstream change". While the value is one, §I5 ("an equal anchor
→ a no-op") and §I7 ("the signature is from the correction PR") are satisfiable only one
at a time: the signature lies inside the compared bytes, so either equality never occurs
and the reissue spawns `v3`, `v4`, … without a single edit of the upstream, or the
artifact asserts that the corrected bytes were approved by a human who approved another
version. The contradiction was not between the invariants — the definition collided
them.

The tests did not catch this and could not catch it: in them the signatures matched, and
in live use they did not. Hence the general rule for future contracts: if one value
is asked about two different things, this is not economy but a deferred defect —
the identities have to be separated in the definition, before invariants
stand on them.

**A per-node rule left with the search tied to one node
degenerates back into a bundle-wide one — and degenerates SILENTLY.** §I7 had already
been made per-node, but the search step stayed tied to the file of the terminal node. On
a realistic input — a correction edits only `10-requirements.md` and does not touch
`30-decomposition.md`, because we ourselves declared the re-pinning of the downstream
mechanical and deferred it until the stamp of the reissue — the last commit on the
anchor file turns out to be the stamp commit of **our own** past tasks PR. It is
merged into `base_ref`, the candidate is the only one, and it passes the check "the PR
changed the anchor" — by its own stamp. The result: RC 0, neither a refusal nor a
warning, and the signatures of ALL the nodes are rewritten with the data of the human
who merged the previous delivery; the composition of our tasks PR covers the whole DAG,
so the per-node algorithm gives exactly the bundle-wide result. The explicit path
meanwhile rejected the real correction PR (that one did not change the anchor) — the
workstream turned out to be unrepairable by either of the two paths.

The rule for the future: a check "the PR touched X", where X is an artifact that our own
tool normally touches, is self-confirming and gives no protection. The own
deliveries have to be excluded **explicitly and by the facts recorded by ourselves**
(the PR number in the ledger of the run; where there is no number yet — the own branch
of the intent, resolved into a number), and not derived from who changed which files,
and the name of a foreign branch is not to be checked against a template: a template
recognises not our delivery but a coincidence of a string.

**A deterministic render that knows nothing about the previous delivery erases
everything the delivered artifact accumulated after it.** The contract analysed the
reissue as a question about the **input**: are those the bytes of the bundle, is that
the signature, is that the DAG. About the output it was implied that it is derived from
the input entirely — and this was true exactly until the first delivery. After it the
tasks spec stops being a function of the bundle: it is edited by the executor, marking
what is done, and these marks are the only record that the work is performed which the
next run sees. The reissue rendered a clean file on top of them and did not consider
this an effect at all: RC 0, the PR is open, neither a refusal nor a warning. It was
noticed not by a tool, but by a human who opened the reissued PR (spec-runner#409) and
saw seven tasks that had returned to `TODO`.

The rule for the future: if an operation reissues an artifact that has **its own**
writers, the question "what has accumulated in it besides our input" must be asked in
the contract explicitly. The answer "nothing" will do too — but it must be a recorded
answer, not a gap: a gap here is read as "overwrite silently", and
it comes cheapest exactly in the scenario for the sake of which the operation
exists.

**A rule written for one state of the input silently does not hold for the other states
of the same input.** §I7 was made per-node and verified on a node
that is already `approved`: there "a node outside `signed_nodes` keeps its signature"
held. The branch that moves a node from `draft`/`stale` into `approved` is the same
input in another state, and it put the signature **unconditionally**, without
looking at `signed_nodes`. There was no refusal, there was no warning: the node simply
came out of the stamp signed by a human who did not touch its file. At
the delivery spec-runner#408 (`signed_nodes` = behaviour-spec + decomposition) this is
how `20-design.md` and `25-acceptance.md` got signed — lying `stale`, with bytes
from the earlier #403 — in the name of the one who merged the correction PR #407.

**Mechanics that are allowed to extinguish a signal will sooner or later extinguish it
instead of waiting for it.** The rule "a node outside `signed_nodes` is moved into
`approved`, keeping the former signature" was written as carefulness: not to attribute
foreign bytes to a human. But it gave the mechanics the right to **close** `stale` — and
`stale` was the only signal "the upstream has moved, re-read". The result on
the live artifact (spec-runner#410): the nodes came out `approved`, the pins are
re-pinned to the new blobs, the signature is the former, human one, of 8 September under
bytes of the 10th. Neither a refusal nor a warning; there is nothing to check this with
afterwards — the state is internally consistent, it is simply untrue. The defect rested
on the contract asking "whose signature to put", although the question was "are the
mechanics entitled to put a signature at all".

**A forbidden state must have either a proven terminality or
an executable way out. The owner's rule, verbatim:**

> For every forbidden state the contract must define its
> reachability and completion: either prove that the state is terminal by the meaning
> of the subject, or name an executable transition of recovery. The recovery
> must preserve the history, not require a manual edit of the ledger and have
> an acceptance test from the refusal to a successful continuation.
>
> A diagnostic message for a recoverable state must name
> this transition. Simply writing a procedure without a way out reachable by a test is
> not enough.

The rule is derived not from general considerations: within one day this contract caught
**six** dead ends of one kind, and each next one was found only after
the previous one had already been repaired.

1. **`CLOSED-unmerged` poisoned the workstream forever** (§I3): the reconciliation
   declared a closed PR a refusal of a human, and closing it was sometimes
   the only way out — after which the reissue refused forever. The way out
   is built by the forward link of §I10.
2. **The obligation of a replacement was not discharged on a merged PR** (§I10): a human
   merged the withdrawn PR, and the ban "what is merged is not replaced" failed at every
   next launch, spending a revision number.
3. **A node with changed bytes could be neither approved nor marked** (§I12,
   condition (4)): the predicate considered it honestly approved, so an approve gave
   a no-op and the cascade was silent, and its downstreams were fail-closed without
   anyone who could declare the debt to them.
4. **`approved` with wrong pins** was forbidden earlier than there appeared
   a mechanical way to return the node into debt: the procedure "fix it by hand" was
   itself the sign of the absence of a way out.
5. **The candidate is merged by the wrong person** (§I12, item 7): the node stayed in
   `approval_pending`, what is merged cannot be re-merged, and a new request was
   forbidden by the same item that promised it as the recovery procedure.
6. **A live request below sat out a shift of the upstream** (§I12, the invalidation by a
   request over the upstream): the rule spoke about the status of the file and was
   silent about the proposal, so the candidate or finalize of node X could get merged
   already after U moved — an approval over bytes that do not exist. Here the dead end
   had not happened yet, it was found earlier: the window is closed by a new request
   over U killing the live requests below **before** the publication of its candidate.

All six are arranged the same way: the rule **forbade a state and gave no way out of
it**, and in four cases out of six the text next to the ban already
described a way out — a non-existent one. Hence a practical sign, cheap in
application: if a procedure is written next to a ban, ask by which **call**
it is performed and by which test it is checked. There is no answer — this is not a
procedure but a description of a dead end.

The second sign, from the fifth case: a dead end is born where the ban
is formulated through **the state of an object** ("a node in `approval_pending`"), while
one has to reason about **the liveness of a process** over it. The state is one, there
are two processes over it — a live one and a dead one — and a rule that does not
distinguish them forbids the way out together with the violation.

**The same sign fired once more, one level higher — and this is already about the
wave.** Having repaired item 7, the contract defined the liveness of a **request** and
at once borrowed this definition for the **wave**: "the wave lives while there is an
unclosed step on it". The step was measured by a request, there is no request between
the levels — and the wave was closed in the middle of the pass. From outside the defect
looked harmless (numbers like numbers), and inside it killed two components of the name
out of three: `K` never grew, `A` did not grow at all, and the text
explaining why `A` is needed stayed in the document **false**. It was found by the
implementation, not by the review, because a review reads the statements one at a time,
and the contradiction lived **between** two paragraphs, each of which sounded reasonable
separately.

The rule from this is cheap: **if an entity borrows a predicate from another
entity, check whether there is a moment when the second is absent, and the first must
exist.** Here such a moment was structural, not rare — it occurred
at every level of the DAG. A borrowed predicate is suspicious in general: it looks like
economy ("liveness is already defined"), and in fact glues together two lifetimes
that would have come apart at the very first glance, had we asked them separate
questions — "when does this begin" and "when does this end". The wave answered the
second with a foreign answer.

**The configuration is not a fact about the past.** In the same round the fifth check of
phase 3 was repaired, which applied `authorized_approver_accounts` at every entry. The
error has the same root as the previous one and as "Why the status is durable, not
derived": a value that **changes** was used as the answer to a question about what
**has taken place**. An edit of the list does not concern a merge that has already
happened, but it would overturn its outcome — in one direction reviving what was buried,
in the other burying what passed. The sign in someone else's text is just as cheap: if
a check reads the configuration and passes a judgement on a fact with a date in the
past, ask what will happen if the configuration is changed between two entries. The right
answer is "nothing"; any other means that the decision has to be recorded, and recorded
**together with the fingerprint of what it is taken by**.

And at once — the price of this fingerprint, so that it does not get overgrown with
promises it does not fulfil. It says "the same list or another", and only this. It does
not become a proof of non-substitution either from the length of the hash or from the
fact that we would like to have such a proof: the signatures in this contract have
already had to be cut down in exactly the same way — from "the guarantor of the human
act" to "an account and a forge event" — and
stepping on the same thing a second time is cheaper than sorting it out afterwards. The
rule is general: **when recording a value for the sake of trust, name what exactly it
distinguishes, and do not name what it does not prove.**

**A signature must not be built on an identity that distinguishes nobody in this
system.** §I12 took `approved_by` from the active gh login and considered that it had
protected it by a profile guard against the account of the review circuit. The ground
was false, and the falseness lay **in the repo's own constitution**: CLAUDE.md says in
plain text that an agent acts by default with the main, human
account. That is, the value declared a discriminator was not a discriminator for
a minute.

The rule for the future: before building a statement on an identity, find in
the system a place where it is already used as a discriminator, and read what is
written about it there. Here there was such a place, and it said the opposite. What has
to be checked is not "can the value be forged", but "does it distinguish at all what we
set out to distinguish": a forgery is an attack, and indistinguishability is a property,
and it is discovered more cheaply by reading than by a review.

**A quotation that confirms your thought is checked in full — including the half
that contradicts it.** The repair of the previous lesson was made by the same
mistake as the lesson itself, and this cost one more round. We took from CLAUDE.md
the wording "`merged_by` is the observable agent/human discriminator", built on
it a signature from the merge — and **did not read the sentence to the end**, where it
is said right away that a bare `gh pr merge` nullifies this discriminator, because
it goes out under the main account. A half of the quotation confirmed the inference,
the second revoked it, and we stopped exactly where it became convenient.

The same root gave three blockers in a row already about the branch names: the delivery
(§I1), the wave and, finally, the request number. Every time the identity was derived
**from the name**, and every time the name turned out to be coarser than what one tried
to distinguish by it. The rule that follows from this is cheaper than any analysis: **a
name is an address, not an identity**. It is fit to say where to look, and never — to
say that what was found is ours; the second question is answered only by what we
recorded ourselves (§I12: `pr`, `head_sha`, the expected artifact). The sign by
which this is caught in someone else's text: if a rule sounds like "find by the
branch/by the name/by the template and accept", it is almost certainly wrong.

The sign of the mistake is cheap and checkable: the quotation is given as **a scrap of
a phrase**, not as a paragraph. If a subordinate clause is taken from the document, not
a finished rule, one has to read to the end of the item — especially when the taken half
**confirms** what one wanted to prove. A confirming quotation is more dangerous than a
refuting one: a refutation makes one sort things out, a confirmation closes the
question.

The upshot for the contract is not a third mechanism, but **the honest remainder**: the
signature proves an account and a forge event, not the presence of a human (§I12). The
rule "a human merges" remained normative, the statements about "the guarantor of the
human act" and "the only discriminator" are removed. The format of the artifact did not
change in this, so the appearance of an account unavailable to the agent runtime will
strengthen the trust model without rewriting anything.

The second lesson of the same analysis, about lists: **what looks like one concept does
not have two semantics.** Next to it there already lived the allowlist of §I10 with an
empty default, locked by a test, and §I12 started recognising the circuit through
`REVIEW_LOGIN` with a non-empty one — and both are called "the list of agent accounts".
Such pairs diverge silently. The lists remained two, because their subjects are
different (whose review does not block —
whose merge signs), but they are now written as a table side by side, with an explicit
polarity and a common empty default.

**A signature that did not record what it covers is unverifiable — and sooner or later
locks the system, and does not merely mislead.** The predicate of honest
approval was built from three conditions and remembered **foreign** bytes (the pins to
the upstream), not remembering **its own**. The direct consequence was caught by the
mind: a correction that edits the body of an `approved` node leaves a signature covering
bytes that the human did not see. The consequence that the mind did not catch is a dead
end: such a node is considered approved (so an approve over it is a no-op, so the
cascade is silent), and its downstream — a violation (so fail-closed, and there is
nobody to move them into `stale`). The workstream is locked as a whole, and locked by
the very node whose approve alone could have moved the matter.

A separate part of the lesson is about how this gap was defended. It was recorded as
a deliberate remainder with the argument "a second record would start a second identity
of the node next to the signature". The argument confused **a second identity** with
**the missing half of the first**: a signature is a statement about bytes, and the
record of which exactly does not compete with the signature, but makes it verifiable.
The sign by which these are told apart is simple: two identities answer one question and
diverge, whereas the pins and the self-hash answer different halves of one question and
cannot diverge. The rule for the future: before recording a gap among the accepted
remainders, check whether there is a **way out** of it — a remainder out of which the
system does not get by a normal operation is not a remainder but a dead end.

The price of the error is written in the contract as a separate line: the migration
debt. Every approval put by the mechanics before 2026-09-10 did not preserve which bytes
it approved — and there is nothing to present them with now, so the whole active DAG of
such workstreams has to be re-approved topologically. The former boundary "bundles
already approved need not be re-approved" is revoked not out of strictness, but because
there is nothing to accept.

The second lesson of the same day, already about the repair: **a contextual exception
costs more than the size of the edit.** The first wording of the fix forbade the stamp
to the reissue and left it to the first delivery — by the letter of the decision and
because the edit was half the size that way. The price of such economy is not counted in
lines: one and the same value `approved_by` would be filled by two mechanisms of
different strength — a human act on one path and a synthetic stamp on the other — and by
the artifact they are indistinguishable. This is the very ambiguity for the sake of
whose elimination the repair was made; to keep it in half of the system means not to
repair, but to narrow the area of the defect down to the one where it has not been
caught yet. The rule: if an edit eliminates an ambiguity of a value, it must cover
**all** its writers, otherwise the value stays
ambiguous.

The rule for the future: if a status exists in order **to demand a human
decision**, only the decision itself has the right to extinguish it. The mechanics are
entitled to set such a status (to create a debt) and must stop at it, but
are not entitled to remove it under any proof — the proof "the content
did not change" answers a different question than "the approval refers to this
linkage". And as a mirror to the lesson about the two identities: there one value
answered two questions, here one act (the re-pinning) was passed off as another (the
approve).

A separate lesson inside the same: **`draft`/`stale` were not an edge case but
the main path.** A correction of the bundle brings the downstream exactly into these
statuses — that is, the reissue meets them every time, and not in a rare configuration.
The rule was written by the state that was at hand (base is already stamped by
the previous delivery, everything is `approved`), and the normal trace of its own
operation stayed out of the frame. Hence the general requirement on the wordings of
invariants: a rule addressed to a node/record/file must enumerate **all**
the states in which this entity can be, and name an action for each — and
the states that our own normal scenario produces are to be checked first.
