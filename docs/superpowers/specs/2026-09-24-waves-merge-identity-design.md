# A wave run remembers the SHA of its merge — design (prerequisite to #391)

**Date:** 2026-09-24. **Subject:** the `head` field of a wave run.
**Status:** subject to the owner's agreement. Code comes after.

## 1. Measurement

In wave mode **nobody writes** `state.head`. There were two writers —
`_step_pr` and `recover_run_from_github` — and both went away with S13. Both
real wave ledgers have `head: None`.

The consequence was found while implementing #384: condition 3 of the agreed
spec ("op `merge` of the parent is completed AND `head` is non-empty") cannot
be satisfied — a literal check would close `verify()` for EVERY wave run. The
identity requirement nevertheless remains correct; what was incomplete was the
recommendation "add only the check".

## 2. What proves the identity (D1)

The data is already stored — the wave's request writes it, from forge facts:

| request field | what it is |
|---|---|
| `merge_commit` | the SHA of the merge commit of the candidate PR — **the act of the human's signature**, taken from a forge event (`event.commit`) |
| `head_sha` | the head of the request branch that was approved |
| `source_sha` | the bytes of the wave branch on which the request was built |

`merge_commit` is already checked by `approve_node` as an **ancestor of base**
(`ops.is_ancestor`), that is, it is not "some SHA" but a result confirmed by
the forge that really landed in the base.

**But this is the merge of the CANDIDATE, and it does not bring in the last
bytes of the bundle** (a correction after the remark of 2026-09-24; the first
revision claimed the opposite and was wrong). After it comes **finalize** — the
second PR of the request, `_publish_envelope`: `approval_pending → approved`
plus the signature. It changes the bytes of the envelope in base, and it is its
merge that puts the node there in the form that is verified afterwards.

**The identity of the verified result = the SHA of the FINALIZE merge of the
last wave's request.** The `merge_commit` of the candidate remains the proof of
the ACT OF APPROVAL — that is a different role, and one must not be substituted
for the other.

**This SHA is NOT in the ledger today.** `complete_request` writes only the
status; the finalize PR is merged by the agent, and the merge commit is not
stored. So the prerequisite is not "read what is already stored", as the first
revision claimed, but **add a record**: the SHA of the finalize merge,
confirmed by the forge, is recorded in the request BEFORE its completion
(`complete_request`). The order is mandatory: after completion the request is
terminal, and a fact must not be appended to it after the event.

## 3. Two different SHAs, and they must not be confused (D2)

- **`head` is the SHA of the merge result.** It is immutable: it is about the
  past, about what was confirmed by the signature.
- **The SHA of the tree on which S8 is actually executed** is a different
  value. `_step_s8` does `checkout_and_pull(base)`, and the base may have moved
  ahead between the merge and the gate run; on a repeated resume it will have
  moved even further.

These are **different quantities**, and they must not be called one identity.

**The type is refined** (remark of 2026-09-24): `tree_sha` is the **SHA of the
commit** of the checkout under check, not the SHA of a git tree. An inequality
with `head` proves that the base has advanced only when HOMOGENEOUS quantities
are compared; a comparison of a commit SHA with a tree SHA is always unequal
and proves nothing.

**The moment of recording:** AFTER a successful `checkout_and_pull`,
immediately before the gate is called. Earlier, the value would refer to a tree
that does not exist yet; later, the gate has already run on something else.

**A repeat of a completed gate does NOT overwrite the evidence.** `_step_s8` is
idempotent and short-circuits on `gate-authoritative` in status `completed`;
the recorded `tree_sha` stays the same, otherwise the evidence would answer
"what it was last checked on" rather than "what it was checked on".

**The current HEAD after `checkout_and_pull` is NOT the source of `head`.**

## 4. When it is written (D3)

`head` is recorded in the same place where the wave records op `merge` — at
the transition of the last wave into S8, **before** `_step_s8` is launched. The
source is the request of the last wave, which already lies in the ledger; no
calls to the forge are needed.

## 5. Historical ledgers with `head=None` (D4)

**They are not rewritten and are not "repaired" by substitution.** Today's tip
of the base is not a source: it is not what was confirmed.

- `verify()` on such a parent is a **targeted refusal without effects**: the
  descendant's directory is not created, no operations are performed, the
  reason is named (`head` is not recorded; the run was completed before the
  prerequisite change).
- Recovery is possible by a **separate explicit action** and only from
  verifiable data of the merge of the ORIGINAL finalize PR: its number lies in
  the request (`finalize_pr`), and the SHA of the merge is taken from the forge
  by this number and checked as an ancestor of base — by the same technique
  with which `approve_node` checks the candidate. The stored `merge_commit` of
  the candidate does NOT justify the recovery: it is about a different merge
  (remark of 2026-09-24). This is done neither automatically nor by this
  change.

## 6. Acceptance

1. **The real wave path** stores a proven SHA: the run is driven by waves up
   to S8, `head` equals the SHA of the **finalize** merge of the last wave's
   request. A fixture with a pre-filled `head` does NOT prove this — it
   checks the assignment, not the provenance.
2. **An advance of the base after the merge does not change `head`**: between
   the recording and the repeated entry the base moves ahead, `head` is the
   same.
3. The `tree_sha` of `gate-authoritative` in this case DIFFERS from `head` —
   otherwise the test would not tell "recorded the merge result" from
   "recorded the current tip".
4. **The whole path `candidate → finalize → S8`**, and the SHAs of these merges
   are DIFFERENT: `head` equals the finalize SHA, not the candidate SHA.
   Otherwise the test would prove that `head` is non-empty, but not its
   provenance.
5. The historical ledgers are untouched: the bytes are the same.

The check of an empty `head` in `verify()` **is not part of this** — it stays
in #391 (remark of 2026-09-24: in the first revision it was planned twice).
