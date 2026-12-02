# Part A of the approval-act-review plan — execution summary and notes for Part B

> Companion to plan `2026-10-12-approval-act-review.md` (spec rev 15). Records where Part A
> implementation diverged from the plan code and what Part B must ensure. Read before detailing
> tasks 11–17 (Part B gates).

## Execution

Subagent-driven (owner decision 13.10): a fresh implementer and
independent reviewer for each of tasks 1–10, 5a; fix rounds in tasks 4, 5a, 8, 9; a final Part A
integration review and one fix wave against it, then a targeted re-review of that wave.

## Deviations from plan code (controller decisions)

| Task | What was changed from plan code | Basis |
|---|---|---|
| 1 | `tests/test_governance_authority_root.py` — expected prefix set extended with `governance/act_` | test pins the exact SSOT set |
| 1 | README v2: key `POLICY_ADMINS` = `policy_admins` from the spec; closing journal labels — ISO strings in quotes | `source.env` convention; YAML turns an unquoted label into `datetime` |
| 4 | `classify`: a login with `[bot]` suffix or `Bot` hint is never compared against the humans list | plan code stripped `[bot]` unconditionally: bot `alice[bot]` was classified as human `alice` (D1/D3) |
| 5a | non-string or empty `approval_act` marker → `ProjectionError` | reject before hashing (§7) |
| 6 | `Refused.reason` — `compare=False` | ambiguity by verdict (§8.2, §10 p. 5) |
| 7 | act is authorized by `review.login`, not by dictionary key; key-login mismatch → `Unavailable` | integration review: a bot's review under a human's key was being counted |
| 7 | unestablished delivery fact (`merge_commit`, `merged_at`, `merged_by`, `merged_by_type_hint`, `head_at_merge`, `in_base`, path outside `blobs`/`self_hashes`) → `Unavailable`, not `Rejected`/`Accepted` | rule "Unavailable does not become Rejected" (§5.5) |
| 3 | `Clock` rejects non-normalized labels (fractional seconds, no timezone) | otherwise the equal-second rule was silently skipped |
| 8 | envelope parsing and stops — strict key and type check, YAML errors → `EnvelopeError` | plan code unpacked the dict without checking (`generation: 2.0` passed) |
| 9 | `permissions_refusal` → `Violation \| Unavailable \| None` instead of `str \| None` | violation (marker) and unestablished fact (no marker) are different outcomes §6.2 b / §6.3 |
| 2 | `valid_until` checked as ISO label with timezone; empty `prev` in `check_transition` → `JournalError` | integration review |
| 10 | `tests/test_act_*` and `tests/act_cases` — in authority-root and `_HARNESS_PREFIXES` | review #613: core tests were not protected |
| 5a | `governance/node_approval` and `stale_adapter` NOT added to authority-root | extending authority-root changes who merges unrelated PRs; only needed with `act_premerge` (item 8 below) |

## What Part B must ensure

1. `act_facts.effective` keys reviews by `review.login` and converts steward `Unavailable` to
   `act_time.Unavailable` (core additionally checks key-login coincidence).
2. Every label — via `parse_ts`; `group` and `Clock` see identically normalized
   `datetime` values (core now fails on non-normalized ones).
3. `_requires` contains all ordering rules within a group: review → its withdrawal, activations by
   first-parent, event order for a single object; mode activations in one second — also by
   first-parent.
4. `mode_history` is built from `ACT_MODE` of the **delivery product**, including `""` on record
   deletion (№38, Q8/Q9).
5. The facts adapter passes path deletion in a merge-commit as an explicit value. DONE in
   Part A: `DeliveryView.blobs: Mapping[str, tuple[str | None, str]]`; missing key —
   "not read" (`Unavailable`), `(None, sha)` — established deletion →
   `Rejected(I_BYTES)`. Also `in_base: bool | None` and `merged_by_type_hint` — delivery
   facts: `None` → `Unavailable`; adapter must pass `False`/type explicitly.
6. `load_trust`: `source.env` and journal history — from `origin/master`, not through `load_source`
   (that reads the working tree); three-value `permissions_refusal`; `PerimeterError` →
   `Unavailable`; marker — only for `Violation` / `HistoryViolation`; all policy files —
   from one commit.
7. Manifest cross-check with actual delivery: `product`, `ws_id` and manifest path — of the repo
   and path that the PR delivered (neither Part A nor Task 12 code compares these).
8. `node_approval` and `stale_adapter` go into authority-root and `_HARNESS_PREFIXES` when
   `act_premerge` becomes a harness entry point (Task 15).
9. **Owner decision before recording stops (Task 13):** one delivered stop with a non-current
   generation number, or non-decreasing generation, permanently blocks the node — history cannot
   be rewritten. For authorization this is safe, but it is a liveness and denial-of-service risk.
   Options: treat a stop for a foreign generation as no-op (it can only revoke), or keep the
   block and describe the exit.
10. End-to-end test №27a over the **entire** solution (admission + reader verdict, `resolve`
    wraps `_decide`), Review Focus 3 — with M0 vectors.
11. discovery and devtools resolve `$XDG_CONFIG_HOME` for `act.toml` identically.
12. A corrupted perimeter marker blocks even after a new epoch (the number is unknown);
    exit — human check and manual deletion (described in `act_perimeter`).
