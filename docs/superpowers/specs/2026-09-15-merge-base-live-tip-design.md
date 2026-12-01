# Verdict base pin: live tip and fingerprint instead of `baseRefOid`

**Date:** 2026-09-15 (revision 3 — per terminal review #234: reviewer input is anchored
to merge-base; after D1, a repeat already inherits the verdict by fp, D2 is merely
automation of the repeat; code 5 diagnostics and marker trust rules — in scope;
revision 4 — base_oid consumers, base0 = merge pin, D2 acceptance at Ops level). **Status:** accepted — owner decisions 2026-09-15 (§6); revision 5 —
three round 4 clarifications from review #234 incorporated; revision 6 — guard 4 compare also on live
tip (review #235), D1 implemented. **Scope:** `merge-pr.sh` (base guard), `governance/accept_pr.py`
(reconciliation after refusal), no changes to review-kit.

## 1. Defect

`merge-pr.sh --expect-base <sha>` compares the sha passed by the caller with
the `pulls/{n}.baseRefOid` GitHub field (`merge-pr.sh:460`). The caller
(`accept_pr.py:~205`) passes `base0` — the tip of `origin/<base>` at the time of
the **local path guard** (`changed_paths`: own `git fetch origin <base>`,
`rev-parse FETCH_HEAD`, `ops.py:581`). Review does its own fetch later
(`review-pr.sh:509–516`) and may see a newer tip; its input coincides with `base0`
by construction only in terms of merge-base and
generated declarations (§2). `base0` is the merge pin, not "the review base". And
`baseRefOid` — a snapshot of the base **at the time of PR creation or last update-branch**;
GitHub does not recompute it on merges into `master`.

Two different values are being compared. The guard passes only while `master` has
not moved since the PR was opened — coincidence, not verification. Live acceptance E1
(spec-runner#512): three consecutive refusals "base moved — verdict issued from
f770cac, now 95a77a5" with `origin/master == f770cac` everywhere. The
`update-branch` workaround changes the head and costs a paid review round; each
parallel merge into `master` penalizes a neighboring PR.

Error class per [[operator-error-classes]]: predicate true in wording
("base moved") and false in argument (wrong value).

## 2. What the reviewer actually sees

Merge invariant: **the merged result equals the reviewed one**. For squash into
`master`, result = `base_now` + patch `merge-base(base_now, head)..head`.

What the reviewer sees (from kit code, not from the flag name `--base`):

- range — `mb..head`, where `mb = git merge-base <base> <head>`
  (`local.sh:426`, `:440`); diff computed from merge-base;
- context — `collect-context.sh --base "$mb"` (`local.sh:494`): callers,
  callees, tests read **from merge-base**, not from base tip;
- exactly one thing is read from base tip: `linguist-generated` declarations
  (`check-attr --source="$base"`, `local.sh:578`), as `BASE_SHA` in CI.

Consequence that changes the problem statement: **reviewer input is anchored to
merge-base**. Movement of `origin/<base>` tip without movement of merge-base (i.e.,
without rebasing or update-branch of the head) changes neither the diff nor the
context — only the list of generated declarations, and only if the new base commits
edited `.gitattributes`. All of this enters the fingerprint `fp`
(`local.sh:645+`: `prompt.txt` = canonicalized diff + context +
instructions; schema, threshold, `review_cmd`; framed-stream v1).

Two honest conclusions about the current guard "base moved ⇒ regenerate verdict":

1. A repeat review after tip movement with stationary merge-base builds
   **the same `prompt.txt`**, and `review-pr.sh` already knows this: without
   `--fresh` (default, `review-pr.sh:89`; `Ops.review` does not pass it,
   `ops.py:926`) it refreshes the base, computes fp, and inherits the latest review
   of `REVIEW_LOGIN` with matching `head + fp` (`review-pr.sh:575–607`) —
   no paid call. The cost in #223 was not in the repeat but in the workaround: the
   guard refused **again on the same input** (baseRefOid does not move), and the
   only exit was `update-branch`. Inheriting to a new head `review-pr.sh` can do
   (`:641–653`: different head with the same fp — publishes the inherited verdict
   with new head without calling the reviewer); what makes a round paid is that
   `update-branch` moves **merge-base** ⇒ diff and context are read from a new
   point ⇒ `prompt.txt`/fp differs ⇒ inheritance misses.
2. The interaction of the patch with new base commits (semantic conflict when
   `mergeStateStatus: CLEAN`) the current circuit **sees neither before nor after**
   base movement: the reviewer does not read it by construction, and GitHub CI also
   does not re-run the merge ref when the base moves. Claiming this guarantee via
   a sha comparison guard means pretending to check.

Review input identity in the ecosystem is already defined as `head + fp`
(`--use-verdict` transfers the verdict exactly on their match). The design below
relies on it and does not extend the promises.

## 3. Design

### D1. Base guard compares with live tip, not `baseRefOid`

`merge-pr.sh` in the facts phase reads the base tip with a separate request
`GET repos/{slug}/git/ref/heads/{baseRefName}` (fail-closed on empty
response, like other facts) and compares `--expect-base` with it. `baseRefOid`
remains a fact only for what it means: the forge's snapshot of the PR base;
retargeting is caught by `baseRefName` as now (`accept_pr.py:~285`).

`base_oid` consumers in `merge-pr.sh` and the decision for each:

- `--expect-base` comparison (`:460`) — moved to live tip;
- log line "base pinned (…)" (`:528`) — prints live tip, i.e., what was
  compared; printing `baseRefOid` would mean reporting an unchecked value;
- authority-root guard compare `compare/$base_oid...$head_oid` (`:412`) —
  **also moved to live tip** (review #235, round 1). The previous rationale
  "diff from baseRefOid is a superset" is incorrect: three-dot compare
  — diff of TREES merge-base and head, not the sum of commits; a rollback in head
  of a foreign post-fork commit on an authority-root path is invisible from an old
  snapshot, visible from the live tip (after update-branch merge-base = tip).
  merge-base(live tip, head) is not older than merge-base(baseRefOid, head);
  for an un-rebased head they coincide — no false refusals are added by the move.
  The remainder without update-branch is the same as any path guard by merge-base,
  and it is covered by the local `accept-pr` guard on head0.
- header (`:47`, `:57`) and `usage` (`:109`) of `merge-pr.sh` — texts "compares
  with baseRefOid" are rewritten to live tip together with the code;
- `approve_node._try_agent_merge` (`approve_node.py:1861`) — comment
  "base not pinned … compare with baseRefOid falsely refuses (#223)" loses
  its basis after D1; honest reason remains: the approval envelope has no verdict
  whose base could be pinned. `None` is kept, text changes.

D1 scope also includes `accept_pr` diagnostics on code 5 (`accept_pr.py:312`):
currently it compares `base0` with `after["baseRefOid"]` and on live tip movement
would print "base did not move in the meantime. Stop." — the same forge snapshot
as in the defect. The comparison is moved to live tip (fact
`git/ref/heads/<base>` via `pr_facts`/`remote_branch_head_fact`); test —
injecting `baseRefOid == base0` with moved tip
(`tests/test_governance_accept_pr.py:152` models base movement through
`baseRefOid` — under D1 this is the wrong forge model and changes together with the code).

The TOCTOU window "check → PUT" remains and is stated explicitly, as now; it is
not widened — only the false refusal is removed. The refusal text retains its meaning
but names both values honestly: "current base tip is X, verdict issued from Y".

Symmetry with ADR-ECO-011: the wrapper still does not know from which base the
verdict was issued, and pins what was passed to it. Without `--expect-base` the base
is not checked, and this is stated explicitly — unchanged.

### D2 (optional). Automatic acceptance repeat on base movement

After D1 a manual repeat of `make accept-pr` with stationary merge-base is already
free (§2, conclusion 1): `Ops.review` inherits the verdict by `head + fp`,
`Ops.merge` receives fresh `base0`. D2 merely removes the manual repeat and the race
with neighbors who merge faster than the operator repeats the command:

1. On code 5 from D1 `accept_pr` repeats the **existing** pair
   `ops.review(repo, pr)` → `ops.merge(repo, pr, head, base_new)` in a loop,
   where `base_new` is taken **after** `ops.review` from the same ref
   `origin/<base>` that `review-pr.sh` refreshed with the destination refspec
   (`:510`), — otherwise the merge pin and the fingerprint base diverge, and the
   invariant §4 "fp(base_now, head) == fp_verdict" is not checked against the merge
   base by anyone. No new mechanisms.
2. Trust in the inherited verdict — exactly the rules of `review-pr.sh:559–607`:
   latest review of `REVIEW_LOGIN`, APPROVED/CHANGES_REQUESTED state,
   exactly one marker `<!-- codex-terminal-review head=… fp=… -->` in the body.
   `accept_pr` does not read or parse the marker itself — this is the GitHub
   inheritance channel inside `review-pr.sh`. (`--use-verdict` — different channel:
   local verdict file, `review-pr.sh:443–488`; not needed for D2.)
3. Inheritance did not work (input changed: merge-base moved, generated declarations
   of base changed) ⇒ `Ops.review` calls the reviewer itself — a paid round exactly
   when `prompt.txt` differs.
4. No more than three rounds per one acceptance; the fourth — refusal with the list of
   seen tips and retry procedure.

What D2 does NOT do: does not add verification of patch interaction with new base
commits — there is none today either (§2, conclusion 2); whoever wants it chooses D4.
No separate `--fingerprint-only` mode is needed for the driver: inheritance already
lives in `review-pr.sh`, a second computer of the same predicate would be a second
home for one rule.

### D3. `update-branch` — the wrapper does not do it

Auto-`update-branch` changes the head (new merge commit) ⇒ invalidates the head pin
and CI checks, and by definition costs a paid review. This is a manual operator tool
for conflicts (`mergeStateStatus: DIRTY`), the wrapper does not invoke it. The #223
proposal "update-branch and review only when diff changed" is covered by D2 without
head movement.

### D4 (alternative, separate decision). Review the merge result, not the patch

The only way to give the guarantee "merged result was reviewed" is to review the
**merge result**: a local test-merge `base_now` + `head`
(or `refs/pull/N/merge` from the forge) and range `base_now..merge`. Then base
movement that touches the patch context changes `prompt.txt`, and D2 distinguishes
"base moved past" from "base moved into the same code". Cost — kit change (`local.sh`
computes range from merge-base intentionally: declarations, thresholds, generated)
and review of every PR after every neighbor merge that touches its context. Not
in scope for #223; raised to the owner as a separate question.

## 4. Invariants after change

- Merge is performed only when `head == head_verdict` **and** (`base_now ==
  base_verdict` **or** `fp(base_now, head) == fp_verdict`). The second condition
  asserts exactly what is provable: reviewer input has not changed.
  Current condition "baseRefOid matched" asserts nothing about the merge base.
- Zero additional paid calls on D1/D2 paths; paid review — only when `prompt.txt`
  actually changed (this is a property of `review-pr.sh` inheritance, D1/D2 merely
  stop circumventing it via `update-branch`).
- The guarantee the circuit does **not** give — neither today nor after D1/D2 — is
  stated explicitly in the spec (§2, conclusion 2; D4), not implied by the guard.
- All refusals name both compared values and the retry procedure
  (rule #183, round 5).

## 5. Boundaries and acceptance

- `merge-pr.sh` — harness-path and authority-root: PR with D1 is reviewed
  terminally from a trusted tree and **merged by human**. D2 —
  `accept_pr.py`/`ops.py` — normal path.
- Tests. D1: injection — facts with `baseRefOid ≠ live tip` and `expect-base ==
  live tip` ⇒ merge passes; `expect-base ≠ live tip` ⇒ code 5 with both values
  in text. D2 (if introduced) — at `Ops` level: code 5 ⇒ repeat pair
  `review`/`merge` with new `base_new`; ceiling three rounds;
  fourth ⇒ refusal with list of tips. Inheritance by fp remains for existing
  `review-pr.sh` tests — `accept_pr` does not compute it.
  Negative control ([[guards-need-a-negative-self-check]]): with the ceiling cut out,
  the fourth-round test must go red.
- Live acceptance: reproduce the #223 scenario — open two PRs, merge the first,
  accept the second with one command `make accept-pr` without
  `update-branch` and without a second review; in the ledger — entry "fp matched".

## 6. Owner decisions (2026-09-15)

1. **D1 — do now, in a separate PR.** Three round 4 clarifications from review #234
   are required (incorporated in §3 D1/D2 of this revision). `merge-pr.sh` —
   harness-path: review from trusted tree, merge by human.
2. **D2 — do not do.** Return only on observed repeated race after D1. Preliminary
   ceiling — three rounds.
3. **D3 — as is:** no auto-`update-branch`.
4. **D4 — do not introduce now.** Recorded in CLAUDE.md devtools: terminal
   review checks the patch from merge-base and does not guarantee semantic
   correctness of the merge result with a newer base. If practice shows such a
   class of defects — D4 as a separate design and workstream.
