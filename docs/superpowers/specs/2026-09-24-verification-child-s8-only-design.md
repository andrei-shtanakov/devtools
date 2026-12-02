# Verification Child Executes Only S8 — Design (devtools#384)

**Date:** 2026-09-24. **Subject:** restoring run verification in
`merged_unverified` status after removing the previous path (S13).
**Status:** pending owner approval. Code — after.

## 1. What Is Broken

`verify()` creates a child run and immediately calls `_step_s8`. On a
**non-terminal** failure (e.g., `checkout_and_pull` failed) the step
returns `False`, does not change status, and the child remains `running` with
an empty op log. The operator is then prompted with the standard `resume` —
this is literally printed in the failure message `verify already running: … (resume or
wait)`. And on this resume, the control loop behaves incorrectly **in both
conceivable interpretations**:

- the child inherits `authoring="legacy"` from the `new_run` default — the S13
  guard refuses, even though the child was not going to execute the old path;
- if the child were waves-mode, `resume` would reach `advance`, where the
  `merge` op is not recorded, and would start **the full pipeline with
  the interview** — a new bundle on top of an already-merged one.

That is, "making the child waves-mode" replaces a visible breakage with a less
visible one. The real cause is deeper: **the child's ledger does not record the
fact it rests on.**

## 2. Solution (D1): Child is a Run that Has Only S8 Left

`verify()` records the `merge` op as `completed` in the child **before** calling
`_step_s8`. After that, both `advance` and `resume` take the existing branch
"op `merge` completed — only remaining work is S8"
(`runner.py`), without a special case for children and without a new concept.

**Basis for `merge=completed` — verified parent data, not an assumption.**
Recorded only when all three conditions are met, otherwise `verify()` fails
before creating the child:

1. **Parent status.** `merged_unverified` is reached ONLY from
   `_step_s8` after the parent's `merge` op has completed. There is no other
   path to this status.
2. **Link to parent.** `remediated_by` points to it, and the child
   inherits exactly the coordinates that describe the merged
   result: `branch`, `pr`, `head`, `base_ref`.
3. **Identity of the verified result.** Verifies that the parent's
   `merge` op is indeed `completed`, and that the parent's `head` is not
   empty. The child's record references the parent op, not composing
   its own: it contains `source: <parent_run_id>`.

Order is mandatory: the fact is written and saved **before** `_step_s8`. Otherwise
a failure inside S8 would leave the child without a basis, and a subsequent resume
would again not know that the merge was proven.

## 2a. Boundary of Guard Exception (D1a)

**`merge=completed` is NOT an exception.** Measurement across real
`out/governance-runs` ledgers (16 records, 2026-09-24):

| mode | status | `merge` | `remediated_by` | count |
|---|---|---|---|---|
| legacy | `completed` | `completed` | `None` | 12 |
| waves | `completed` | `completed` | `None` | 2 |
| legacy | `merged_unverified` | `completed` | `None` | 1 |
| legacy | `completed` | **absent** | `WS-SMOKE-001-a1` | 1 |

Twelve historical legacy runs carry a completed `merge`. By the predicate
"legacy AND `merge` not completed" they would receive an exception and restart
S8 — running the authoritative gate of the OLD tree against TODAY'S master.
That is a different question than the one they answered, and the control loop
is not authorized to answer it silently.

The last row shows a second issue: the current verification child has
`merge` unrecorded at all. So the field not only fails to distinguish — it is
absent for the subject of this change.

**Two predicates, about different things:**

- **permission for re-entry** — proven link to parent;
- **basis for skipping the pipeline** — `merge=completed`.

### Who Is Admitted to S8 Re-run

All conditions simultaneously, checked on the LOADED ledger:

1. `remediated_by` is non-empty;
2. parent with this `run_id` exists and is readable;
3. parent status is `merged_unverified`;
4. child has `merge` op completed and carrying `source` equal to
   `remediated_by`.

Any condition unmet — **guard refuses, as before**. Historical runs
never satisfy condition 1: their `remediated_by` is `None`.

### Missing or Contradictory `source`

Fail-closed, with named cause and no side effects:

- `merge` is completed but `source` is absent — **refuse**. This is how
  a child created before this change (`-v1`) looks: basis not presented,
  cannot infer it.
- `source` does not equal `remediated_by` — **refuse**: record references
  the wrong parent, link not proven.
- parent unreadable or its status not `merged_unverified` — **refuse**:
  nothing to verify or subject has changed.

### Why Historical Legacy Runs with `merge=completed` Don't Get the New Path

Their verification HAS ALREADY completed: `completed` means S8 passed,
`merged_unverified` means it did not and the status is terminal by design.
In neither case does re-running S8 answer the question originally asked: the tree
has moved on since. Their path to re-verification is exactly one, the same as
before — `verify()`, which creates a child.

## 3. Repeated Resume After Non-terminal Failure (D2)

A child with recorded `merge` on `resume` executes **only S8**:
no interview, no authoring, no PR creation, no re-merge. This property is
verified not by "output status" but by **call log**:
after a repeated resume, `ops.calls` must not contain `author`,
`create_draft_pr`, or `merge`.

`_step_s8` is idempotent: `sync-default` runs unconditionally on each
pass, `gate-authoritative` — until `completed`.

## 4. Meaning of `authoring` Field in Child (D3, revision of 2026-09-23 decision)

The previous decision — "refuse the child, don't touch `authoring`" — was made
when the alternative was **silently rewriting the field to pass through
the guard**. This remains forbidden. But `authoring="waves"` cannot be justified
by passing through the guard: **"only S8" and "wave authorship" are
different things**, and a field declared waves would lie to ledger consumers
(the console uses it to build the wave step list, `_wave_pr` looks for the
wave's candidate PR — the child has neither).

**Solution: child INHERITS `authoring` from parent.** It belongs to
the parent's cycle, and this is true about it. The field's domain is not
extended, consumers do not change, historical ledgers are not reinterpreted.

Considered and rejected: a third option — new value
`authoring="verification"`. It would most honestly describe the path, but
expands the domain of `validate_authoring`, requires changing every reader
(console, WS-lock, historical fixtures) and introduces a third entity for
one case, while `remediated_by` already unambiguously distinguishes the child.

**The S13 guard changes the predicate, not the force.** It refuses not "runs with
`authoring != waves`", but any ledger of the old path, EXCEPT the
verification child admitted by **the full predicate §2a** (all
four conditions simultaneously: `remediated_by` non-empty, parent readable, its
status `merged_unverified`, `merge` completed with `source ==
remediated_by`). No other formulation of the exception exists; in particular,
"op `merge` completed" by itself is NOT an exception —
§2a shows on data why.

**Child terminality is preserved, and required behavior is stated
explicitly** — the previous wording of this paragraph claimed that `completed`
"doesn't reach the guard", which is incorrect for the current code (in `resume()`
only `merged_unverified` is rejected before the guard).

| child status | what must happen on `resume` |
|---|---|
| `merged_unverified` | **refuse** — terminal forever, remediated by `verify()`; rejected before guard, as today |
| `completed` | **return without effects**: neither `gate_check_s8` nor any other op is called, `run.json` is byte-identical |
| others (`running` and stop-statuses) | §2a admission: admitted — only S8; not admitted — refuse |

`completed` was chosen as return, not refuse, intentionally: it is a successful
terminal, and `resume` on it is a question "what's there?", not an execution
attempt. A refuse would be noise. But **nothing should execute**, and this is
verified by the call log, not the output status: a completed run's status
matches before and after regardless of behavior.

Guard strength on historical runs does not decrease, and this claim is
verified by test, not derived from status: of the sixteen real
ledgers, not **one** passes the §2a exception — fifteen have
`remediated_by` empty, the sixteenth (`-v1`) has `merge` unrecorded.
The previous wording of this paragraph cited "earlier refusal on
terminal status" — incorrect: in the current `resume()` only `merged_unverified`
is rejected before the guard, while `completed` reaches it.

## 5. Historical Parent and WS-lock (D4)

- **Parent is not reinterpreted.** Its status, fields and log are not
  touched either when creating the child or on its success. `merged_unverified`
  is terminal forever.
- **Verification result** — the outcome of `gate-authoritative` in the CHILD:
  `exit 0` → child `completed`; non-0 → child itself becomes
  `merged_unverified` and opens a remediation issue in the same cycle.
- **WS-lock is released when the CYCLE ROOT gets a
  `completed` child.** The current implementation does not fulfill this rule —
  measurement and fix in **§5a (D4a)**; the wording "this is the current rule,
  it doesn't change" from the first draft was rejected as contradicting
  the measurement. Until then `ws_id` is held.
- **Failed verification RETAINS the lock**, and this is not a side effect but
  the lock's purpose: it stands while the base holds a merged but unconfirmed
  result. A failed child itself becomes `merged_unverified` —
  the parent still has no green child, `ws_id` is held, a new authoring run
  does not start. Repeating verification — `verify()` again;
  a failed child does not block re-verification (current rule).

## 5a. WS-lock Holder is the CYCLE, Not Each Attempt (D4a)

**Measurement (2026-09-24), found when writing the two-sided lock test.**
A failed verification child itself becomes `merged_unverified`, and
`_blocking_merged_unverified` starts counting IT as blocking. And the
lock is released only by "green child with `remediated_by == holder`"
— that is, a child of a CHILD, which doesn't exist: the next `verify()`
starts from the root, and its `remediated_by` points to the root, not to
the failed sibling.

Sequence reproduced by a run:

| step | `ws_id` holder |
|---|---|
| parent became `merged_unverified` | parent |
| failed attempt | failed child |
| **successful attempt** | **failed child** — lock not released |

The defect was not introduced by this change — it exists today. But `verify()`
already allows re-attempts after failure ("failed child doesn't block" — its
docstring), meaning two functions diverge in their understanding
of one word, and the spec must choose.

**Decision (owner, 2026-09-24): the lock belongs to the CYCLE of verifying
the original merge.** A failed verification does not create a new merge and
a separate obligation to confirm it.

- **Holder — cycle root**: a run in `merged_unverified` status with
  EMPTY `remediated_by`. Verification children belong to the same cycle
  and are not holders.
- **While the root has no `completed` child, the lock is held** — including
  between attempts and after failed ones.
- **A successful child releases the cycle**, no matter how many failed siblings
  it has. Parent and attempt history are not changed: neither statuses nor logs.
- **Cycle membership must be PROVEN.** Simply excluding
  all records with non-empty `remediated_by` is not allowed: then a child with
  an unreadable or contradictory parent would release the lock with one fact
  of a filled field. The predicate is fail-closed and **complete**, not "parent
  readable and points to root": these are different checks, and the first draft's
  shortcut merged them. A record belongs to the cycle when ALL is true:

  1. `remediated_by` non-empty and parent with this `run_id` **is readable**;
  2. parent status is `merged_unverified`;
  3. parent's `remediated_by` is empty, meaning it is the cycle root;
  4. record's `merge` op is completed;
  5. its `source` equals `remediated_by`.

  Link not proven — record counts as
  INDEPENDENT holder, and lock is held.

## 6. Acceptance

1. **Full regression scenario**, not piecemeal: `checkout_and_pull`
   fails → child saved with `merge=completed` and `running` status
   → ledger LOADED from disk (not reusing in-memory object) →
   `resume` → S8 passes → child `completed`.
2. **Repeated resume call log** does not contain `author`,
   `create_draft_pr`, `merge`.
3. `merge=completed` recorded **before** the first `gate_check_s8` call —
   verified by order in `ops.calls`.
4. Parent after child success is byte-identical.
5. `verify()` refuses if parent's `merge` op is not `completed` —
   before creating the child directory.
6. Console shows child without placeholder lines.
7. **WS-lock, full regression** (D4a): parent → failed child →
   successful sibling → new run with same `ws_id` PERMITTED. Before success —
   blocked at every step, including the interval after a failed attempt.
   Both sides in one scenario: "lock released" without "lock held" is true
   even for a broken lock.
8. Child with unreadable or contradictory `remediated_by` does NOT
   release the lock.

## 7. What This Document Does Not Resolve

- Fate of run `WS-SMOKE-001-a1`: its remediation was already performed by
  green child `-v1`, WS-lock holds no one. The task has no live subject,
  the change is made on a stand.
- Introduction of a third `authoring` value — rejected here, but may
  return as a separate decision if a second case appears.
