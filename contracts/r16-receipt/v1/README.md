# R16 receipt, v1

Each attempt by the `r16_runner.py` runner leaves a file
`<state-dir>/receipts/<cycle_id>.json`, where `cycle_id` is the Tuesday date that starts
the cycle (Tuesday 09:30 → next Tuesday 09:30, `Asia/Tbilisi`). Form — `schema.json`
(JSON Schema 2020-12, closed); examples — `examples/`. Design:
`docs/superpowers/specs/2026-09-25-r16-runner-graduation-design.md`.

Two forms:
- **completed attempt** (`execution: completed | failed`) — with `producer`,
  `revisions`, `coverage`, `statuses`, `problems`, `audit_tail`;
- **missed** (`execution: missed`, `attempt: 0`) — a cycle that nobody ran;
  there is no data about it.

## Reading rules

- Cycle closed = file `<cycle_id>.json` with `ok: true`.
- `missed` means "nobody ran this cycle", not "passed without findings".
- `ok: false` with `attempt < 3` — the cycle can still close; with
  `attempt = 3` — the runner gave up until the next cycle.
- `problems` > 0 with `ok: true` — normal outcome: findings are delivered to
  the `kb-freshness` issue in prograph-vault.
- `producer.host` — executor label, not a SHA; it shows that all receipts were
  written by one executor.
- `delivery.action: dry-run` does not appear in files: a dry run does not write a receipt.
- A timestamp without offset (`started_at`, `finished_at`, `noted_at` in
  files moved from Mac, including `missed`) means `Asia/Tbilisi`. The devtools runner
  writes only offset timestamps.

## Pre-contract receipts

The receipts directory is moved from Mac to VPS in full (spec §2.1). Some files written
on Mac by the old runner are **pre-contract history**:
- **completed attempt before migration** (`execution: completed | failed`) carries
  `schema_version: 1`, but without `producer.host` and with offset-free timestamps
  (such a timestamp means `Asia/Tbilisi`). It does not conform to schema v1;
- `legacy/` — an even older format; the runner does not read it.

The runner reads these files as before (issue number, attempt counter, missed boundary).
The sign of pre-contract history is a **completed attempt** (`execution: completed | failed`)
without `producer.host`; a consumer does not reject such a file as damaged. `missed`
receipts are not covered by this rule and are always validated against the schema:
`producer` is prohibited in their form by the schema, so the absence of `producer.host`
in them is normal, not a history marker; `missed` receipts written on Mac do conform to
the schema. The first receipt written on VPS, and all subsequent ones, conform to the schema.

## Evolution

The schema is closed, and consumers hold a pinned copy. Therefore **any** format change,
even a new optional field, is a new version:
1. `v2/` appears next to `v1/`; `v1/` is not changed;
2. the consumer vendors `v2/` and accepts both versions;
3. only after consumer confirmation does the runner write `schema_version: 2`.

`schema_version` in the receipt always equals the catalog number against which it is valid.
