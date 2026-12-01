# `approval-facts/v3` — approve act facts, policy source history, collection vectors

> **Canon lives here** (steward repo). `../v2/` **is frozen**: a published contract version
> does not change by a single byte. Consumers (devtools, discovery) vendor a pinned copy
> of this directory and verify its integrity via `MANIFEST.json`.

Normative semantics — steward spec
`docs/superpowers/specs/2026-10-30-approval-facts-v3-design.md` (§3–§6) on top of the
cross-cutting devtools spec "Human approval act via approve" (§5, §6.1, §8.2). This file
is a form reference; on discrepancy the spec takes precedence.

## Contents

| File | What |
|---|---|
| `SCHEMA.json` | JSON Schema draft 2020-12, `additionalProperties: false` on each object; `$defs`: `review_record`, `delivery_record`, `policy_history_record`, `header`/`result` (release gate file) |
| `vectors/*.json` | act vectors (`read_act_facts`) — the form that devtools Task 11 test reads |
| `vectors/{open_review,history,activation}/*.json` | vectors for `read_open_review`, `read_policy_history`, `read_activation` (outside the non-recursive `glob("*.json")` of devtools) |
| `MANIFEST.json` | `{"vectors": {"<path from vectors/>": "<sha256>"}}` — every file under `vectors/` |

Library — `steward.approvalfacts.v3` (network only via injected `Transport`); records are
built by `steward.approvalfacts.v3.records`.

## Facts (spec §3.1)

| Type | Fields |
|---|---|
| `Review` | `review_id` (decimal string `databaseId`), `login` (GraphQL form, bot without `[bot]`), `type_hint` (`User`\|`Bot`), `state` (`PENDING`\|`COMMENTED`\|`APPROVED`\|`CHANGES_REQUESTED`\|`DISMISSED`), `commit_id`, `submitted_at` (`null` only for `PENDING`) |
| `Dismissal` | `review_id`, `actor`, `created_at`, `previous_state` (`APPROVED`\|`CHANGES_REQUESTED`\|`COMMENTED`) |
| `ReviewFacts` | `repository`, `pr`, `head_sha`, `base_ref`, `pr_state`, `reviews`, `dismissals` |
| `Delivery` | `merged`, `merge_commit`, `merged_at`, `merged_by_login`, `merged_by_type_hint`, `head_at_merge`, `in_base`, `paths[]` |
| `PathBlob` | `path`, `blob_at_merge` (`null` — path confirmed absent in merge commit), `blob_at_head` |
| `Activation` | `pr`, `merge_commit`, `merged_at` (from PR, not from commit), `files_sha256` (hex without prefix; absent file — no key) |
| `Unavailable` / `HistoryViolation` | `reason` = `<code>` or `<code>: <detail>` (for `HistoryViolation` — only `<code>: <detail>`, spec §3.1), `code` — from closed dictionary |

`SCHEMA.json` records — serialization of the same facts: `review_record` adds
`observed_at`, `effective[]` (effective reviews by login), `t` and `before` — the moment
and keys of equal timestamps at which `effective[]` was computed (decision M0-I:
`effective[]` is state at `t`, **not** at `observed_at`) — and `complete: true`;
`delivery_record` — `merged_by{identity: "github:<login>", type_hint, actor_class}`
(`actor_class` is set by the classifying caller, otherwise `null`);
`policy_history_record` — `activations[]` | `violation` (`complete: true`) |
`unavailable` (`complete: false`).

## Timestamp canon

One form — `YYYY-MM-DDTHH:MM:SSZ` (`^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$`). Forge
timestamps are normalized to it on read (`+00:00` → `Z`); sub-second fractions and
timestamps without a timezone — `Unavailable: bad_timestamp`.

## Reconstruction at T (spec §3.5)

`effective_reviews(facts, t, *, before)`: event comparison with T — `<` before, `>` after,
`==` before **if and only if** the event key ∈ `before` (`("review", id)`,
`("dismissal", review_id)`); iteration over orderings of equal timestamps — at the
consumer (§8.2 devtools).

0. Unconditionally and before comparison with T: a dismissal without `previous_state`,
   a submitted review without `submitted_at`, `DISMISSED` without a dismissal event —
   `Unavailable`; `PENDING` is excluded.
1. A review after T is discarded; a dismissal before T → `DISMISSED`, after T →
   `previous_state`, no dismissal → `state`.
2. Per login — the last review by `(submitted_at, int(review_id))` with a reconstructed
   state ∈ {`APPROVED`, `CHANGES_REQUESTED`, `DISMISSED`}; `COMMENTED`/`PENDING` do not
   change it; a dismissed last review gives `DISMISSED`, an earlier `APPROVED` is not
   restored.

## Closed reason dictionaries (spec §3.6)

`Unavailable`: `transport`, `http`, `graphql_errors`, `malformed`, `pagination`,
`bad_timestamp`, `unknown_state`, `missing_commit_id`, `missing_submitted_at`,
`dismissal_without_previous_state`, `dismissed_without_event`, `duplicate_dismissal`,
`orphan_dismissal`, `delivery_mismatch`, `bot_login_mismatch`, `unstable`, `object_missing`,
`path_absent_at_head`, `not_a_blob`, `chain_limit`, `branch_not_default`, `no_pr_for_commit`,
`tree_truncated`, `actor_unresolved`.

`HistoryViolation`: `commit_without_pr`, `rebase_intermediate`, `pr_base_mismatch`,
`anchor_not_reached`.

`Unavailable` — never an "empty list" and never a resolution: the consumer treats it as
an advancement refusal.

## Detection limits (spec §3.7)

- Multi-commit rebase-merge — `HistoryViolation` under both API hypotheses: an
  intermediate commit associated with a merged PR with a different `merge_commit_sha` —
  `rebase_intermediate` (confirmed live for default-branch commits); without association
  — `commit_without_pr`. In the decision the codes are not distinguished.
- **Single-commit rebase-merge** is indistinguishable from squash and is returned as
  `Activation` — **a limit, not a violation**: the result does not prove the absence of
  rebase-merge (vector `history/rebase_single_commit_accepted.json`).
- Indirect merge with a formally linked PR and force-push to an ancestor with a preserved
  anchor are not detected.
- HTTP 404 — never "confirmed absence": file absence is established only by a fully
  (`truncated = false`) successfully read commit tree.

## Vectors (spec §5)

A vector — input, recorded `ReplayTransport` exchanges and expectation:

```json
{
  "kind": "act",
  "title": "…",
  "repo": "andrei-shtanakov/devtools", "pr": 657, "paths": ["…"],
  "t": "2026-10-30T12:09:17Z", "before": [["review", "5711633458"]],
  "transport": {"exchanges": [{"request": {…}, "response": {…}}]},
  "expect": {"effective": {"alice": "APPROVED"}, "delivery": {"merged": true}},
  "derived_from": ["pr657_act_sequence"],
  "transforms": [{"op": "set_field", "path": [4, "response", "…"], "value": "…"}]
}
```

Inputs by kind: `act` — `repo`, `pr`, `paths`, `t` (`null` for unmerged, otherwise equal
to `merged_at` of delivery — act slice, spec §3.3 p. 7), `before`;
`open_review` — `repo`, `pr`, `t`, `before`; `history` — `repo`, `branch`, `anchor`,
`until`, `files`; `activation` — `repo`, `merge_commit`, `files`.

`expect` — exactly one of:

| Kind | Expectation |
|---|---|
| `act` | `{"unavailable": "<code>"}` (from `read_act_facts`); `{"waiting_delivery": true}`; `{"effective": {login: state}, "effective_commit"?: {login: sha}, "delivery"?: {subset of Delivery fields; paths — list of objects}}` |
| `open_review` | `{"unavailable": "<code>"}`; `{"effective": {…}, "effective_commit"?: {…}}` at `t` |
| `history` | `{"activations": [{pr, merge_commit, merged_at, files_sha256}, …]}`; `{"violation": "<code>"}`; `{"unavailable": "<code>"}` |
| `activation` | `{"activation": {…}}`; `{"unavailable": "<code>"}` |

**Running (normative for any consumer, decision M0-J).** Vectors **must** be run through
`steward.approvalfacts.v3.run_vector(vector) -> VectorOutcome` (passed if `outcome.ok`;
otherwise `outcome.problems` names discrepancies) or through an equivalent with **both**
strict checks:

1. **full request order** = order of recorded exchanges (`ReplayTransport` — FIFO on key
   `(method, path, op, variables, query)` and overall order it does not check itself);
2. **full consumption**: `unexpected == []` and `unused() == []`;

and with exact outcome comparison: `Unavailable` code equals `expect.unavailable` (not
only type), `waiting_delivery` — branch **before** `effective` (an unmerged PR has no
review facts, `t: null`), `delivery` and `effective_commit` are compared, for an act
vector `t` = `delivery.merged_at`. A negative vector carries only the exchanges consumed
before the failure: a library that missed a defect will read the record to the end and
get `Unavailable: transport`, so the check "result — some failure" passes vacuously
(review measurement Task 7: mutants "51 pages", "`errors` ignored at 200", "`ghost` set"
survive without strict checks and are killed by `run_vector`). The GraphQL query text in
exchanges is the canonical text from `queries.py`.

**Provenance.** Vectors are not written by hand: the generator
`scripts/gen_approval_facts_v3_vectors.py` derives each from live read-only snapshots
`tests/fixtures/approvalfacts_v3/live/` (`derived_from`) via a closed list of transforms
(`transforms`, implementation — `scripts/approval_facts_v3_derive.py`):

| `op` | Action |
|---|---|
| `set_field(path, value)` | replace an existing field; under `data` — only requested fields |
| `drop_field(path)` | erase an existing key |
| `append_node(path, node)` | append a node; keys — exactly the query text fields |
| `retime(path, ts)` | replace a timestamp |
| `repeat_exchange(name)` | append copies of the operation's exchanges (second pass) |
| `page_split(path, n)` | split a `nodes` page into two with a cursor |
| `select(keep)` | controller decision M0-H: select and order live exchanges (indices `keep`, no repeats) — consumed prefix of a failure; a composite vector from exchanges of different snapshots in library order; does not change content |

A name repeated in `derived_from` glues the snapshot's exchanges again: vectors
`open_review` `clean` and `review_on_non_head_commit` — **one** live pass, repeated as
the second (for act, the second pass is a real second snapshot request).

Positive act vectors `live_pr657.json` (merge-commit) and `live_pr636.json` (squash) and
`not_merged.json` (#606) — **unchanged** live sequences (`transforms: []`).
A negative vector carries **exactly one** violation. **Exception —
`open_review/race_between_pages`:** pass 1 is interrupted between pages and therefore
incomplete by itself (a review dismissed that was `APPROVED` on page 1) — more than one
violation by the nature of the "between pages" scenario; the library compares passes
before checking facts (`unstable`). Its twin with a single violation —
`dismiss_and_cr_between_passes.json`.

**Identical pairs are kept intentionally** — these are twins of different negative
vectors, do not deduplicate: `dismissal_normal_twin` = `dismissal_with_previous_state_twin`
(differ only in `title`; twins of `dismissal_actor_no_typename` and
`dismissal_without_previous_state`), `bot_login_two_forms` / `clean_approve_app_merge`
(one transport, `expect` of the first — subset; group §5.6 "two forms of bot login" and
clean act). `ReviewDismissedEvent` node has not been captured live (no dismissals in
accessible repos): its shape — from GitHub schema and query text E4, the vector is
marked `"unverified_shape": "ReviewDismissedEvent"`, shape verification — live smoke.
Personas `alice`/`bob` — `set_field` of the logins of two live review authors from #657.

Regeneration (a repeated run gives the same bytes; write is atomic, manifest is updated;
`--out` — only the `vectors` directory without extraneous files, otherwise the generator
refuses):

```bash
uv run python scripts/gen_approval_facts_v3_vectors.py --out contracts/approval-facts/v3/vectors
```

## Release gate file (spec §6)

`.steward/approval_facts.jsonl` with `schema_version: "3"`: `header` (v2 fields) and
one `result` per scope element; v2 merge fields moved to `result.delivery`
(`delivery_record`). Reader — `steward.approvalfacts.v3.release_reader.load_release_facts`;
eleven v2-reader invariants (`../v2/README.md`) apply, invariant 7 — per fields matrix
§6.

**Known invariant 9 gap inherited from v2.** Aliases are compared only by records with
delivery (`merged`/`actor_unavailable`, key — `delivery.merge_commit`); a record with
`delivery: null` (`not_found`, `no_matching_pr`, `not_merged`) is not included in the
comparison. File `pr:42 → merged, merge_commit=X` together with `merge_sha:X → not_found`
is valid, though it asserts two incompatible things about SHA `X`; the gate resolves it
via index (`by_merge_sha()` → `merged`), not via negative alias. This is the reading
gate's decision, not the file form; the open tail —
`approval-facts-index-precedence-over-negative-alias` in steward's `TODO.md`.

## Vendoring by consumer

Copy `vectors/` entirely. Manifest — `contracts/approval-facts/v3/MANIFEST.json`
(**next to** `vectors/`, not inside it: `git archive … contracts/approval-facts/v3/vectors`
would not capture it; keys — paths from `vectors/`). Copy integrity — sha256 of each
file per this manifest in both directions (no extra, no missing) **or** per an own digest
list taken from a pinned SHA of steward. This is a copy-integrity guarantee; upstream
drift is a separate pin-bump question. Vectors and manifest are declared
`linguist-generated` (`.gitattributes`): they are changed only by regeneration.
