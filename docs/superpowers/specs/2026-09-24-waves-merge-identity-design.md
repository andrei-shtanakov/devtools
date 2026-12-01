# Wave Run Remembers SHA of Its Merge — Design (prerequisite to #391)

**Date:** 2026-09-24. **Subject:** `head` field of a wave run.
**Status:** pending owner approval. Code — after.

## 1. Measurement

`state.head` in waves mode is **written by no one**. There were two writers —
`_step_pr` and `recover_run_from_github` — and both left with S13. Both
real wave ledgers have `head: None`.

The consequence was found during implementation of #384: condition 3 of the
agreed spec ("parent's `merge` op is completed AND `head` is non-empty") is
unfulfillable — a literal check would close `verify()` for EVERY wave run.
The identity requirement remains correct; what was incomplete was the
recommendation "just add the check".

## 2. What Proves Identity (D1)

The data is already saved — written by the wave request, from forge events:

| request field | what it is |
|---|---|
| `merge_commit` | SHA of the candidate PR merge commit — **act of human signature**, taken from forge event (`event.commit`) |
| `head_sha` | head of the request branch that was approved |
| `source_sha` | bytes of the wave branch from which the request was assembled |

`merge_commit` is already checked by `approve_node` as a **base ancestor**
(`ops.is_ancestor`), meaning it is not "some SHA" but a forge-confirmed
result that actually landed in base.

**But this is the CANDIDATE merge, and it does not carry the bundle's final bytes**
(correction from review note 2026-09-24; the first draft claimed otherwise and
was incorrect). After it comes **finalize** — the second PR of the request,
`_publish_envelope`: `approval_pending → approved` plus signature. It
changes the envelope bytes in base, and it is precisely its merge that places
the node in the form that is later verified.

**Identity of the verified result = SHA of the FINALIZE merge of the last wave's request.**
`merge_commit` of candidate remains proof of THE ACT OF APPROVAL — that is a
different role, and substituting one for the other is not allowed.

**This SHA does not exist in the ledger today.** `complete_request` only writes
status; the finalize PR is merged by the agent, and the merge commit is not saved.
So the prerequisite is not "read what is already saved", as the first draft claimed,
but **adding a record**: the finalize merge SHA, confirmed by forge, is recorded
in the request BEFORE its completion (`complete_request`).
Order is mandatory: after completion the request is terminal, and backfilling
a fact after the fact is not allowed.

## 3. Two Different SHAs, They Must Not Be Confused (D2)

- **`head` — SHA of the merge result.** Immutable: it's about the past, about
  what was confirmed by signature.
- **SHA of the tree on which S8 actually executes** — a different
  value. `_step_s8` does `checkout_and_pull(base)`, and the base may have
  moved ahead between merge and gate run; on a repeated resume it will have
  moved further.

These are **different quantities**, and calling them one identity is not allowed.

**Type clarified** (review note 2026-09-24): `tree_sha` — **commit SHA**
of the verified checkout, not a git-tree SHA. Inequality with `head` proves
base advancement only when comparing HOMOGENEOUS values; comparing
a commit-SHA with a tree-SHA is always unequal and proves nothing.

**Moment of recording:** AFTER successful `checkout_and_pull`, immediately
before the gate call. Earlier — the value would belong to a tree that doesn't
yet exist; later — the gate has already run on something else.

**Repeating a completed gate does NOT overwrite evidence.** `_step_s8`
is idempotent and short-circuits on `gate-authoritative` in `completed` status;
the recorded `tree_sha` stays the same, otherwise evidence would answer "what
it was last verified on", not "what it was verified on".

**The current HEAD after `checkout_and_pull` is NOT the source of `head`.**

## 4. When It Is Written (D3)

`head` is recorded in the same place where the wave records the `merge` op —
when the last wave transitions to S8, **before** calling `_step_s8`. Source — the
last wave's request, already in the ledger; no forge calls needed.

## 5. Historical Ledgers with `head=None` (D4)

**Not rewritten or "fixed" by substitution.** Today's base tip
is not a valid source: it is not what was confirmed.

- `verify()` on such a parent — **targeted refusal without effects**: child
  directory is not created, operations are not performed, cause is named
  (`head` not recorded; run completed before the prerequisite fix).
- Recovery is possible **as a separate explicit action** and only from
  verified merge data of the ORIGINAL finalize PR: its number is in
  the request (`finalize_pr`), and the merge SHA is obtained from the forge
  by that number and verified as a base ancestor — the same technique
  `approve_node` uses to verify candidate. The saved candidate `merge_commit`
  does NOT justify recovery: it refers to a different merge (review note
  2026-09-24). This is not done automatically or by this change.

## 6. Acceptance

1. **Real wave path** saves the proven SHA: the run is carried through waves
   to S8, `head` equals the SHA of the **finalize** merge of the last wave's
   request. A fixture with pre-filled `head` does NOT prove this — it
   verifies assignment, not provenance.
2. **Base advancement after merge does not change `head`**: between recording
   and re-entry, the base moves, `head` is the same.
3. `tree_sha` for `gate-authoritative` DIFFERS from `head` in this case —
   otherwise the test would not distinguish "recorded merge result" from
   "recorded current tip".
4. **Full `candidate → finalize → S8` path**, and the SHAs of these merges
   DIFFER: `head` equals the finalize SHA, not the candidate SHA. Otherwise
   the test would prove non-emptiness of `head`, but not its provenance.
5. Historical ledgers are untouched: bytes are the same.

The check for empty `head` in `verify()` **is not included here** — it
remains in #391 (review note 2026-09-24: in the first draft it was planned twice).
