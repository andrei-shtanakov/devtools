# catalog-conformance-fixtures v1

SSOT conformance fixture set for the agent catalog (ADR-ECO-003 / ADR-ECO-003b)
for three loaders: **Maestro** (`maestro/catalog.py`), **ATP**
(`atp.model_catalog`), **arbiter** (`arbiter-core/src/catalog/`). The set owner
is `devtools` (single owner path, PP-103 acceptance (b); accepted from
inbox-issue devtools#43, slug `catalog-conformance-single-owner`).

Purpose: ADR-ECO-003b, risk #1 — "three loader implementations diverge in
behaviour → mitigation: shared conformance test on catalog fixtures". The set
makes divergence **observable**: for each negative case the consumer must have a
test that is red when its loader accepts the case.

## Contents

```
expectations.toml            machine-readable expectations (see classes below)
vocabulary.toml              machine-readable ADR-ECO-003 enum dictionary
fixtures/valid/              loaded without errors or warnings
fixtures/invalid/            must be rejected (parse-error, V1..V5)
fixtures/warn/               must at minimum be flagged (V6, V7)
manifest.json                sha256 of each file + tree_sha256 (pin surface)
```

The rule dictionary V1..V7 — from the arbiter loader design
(`arbiter/docs/2026-07-05-catalog-loader-design.md` §4); V2+V3 together mirror
Check 5 of `devtools/check-agent-id-conformance.py`.

| Code | Rule | Class |
|---|---|---|
| V1 | `[[agents]].harness` not declared in `[harnesses.*]` | error |
| V2 | `[[agents]].model` not declared in `[models.*]` | error |
| V3 | `[[agents]]` references a model with `status="retired"` | error |
| V4 | duplicate `agent_id` (`<harness>@<model>`) among `[[agents]]` | error |
| V5 | `agents.routable=true` with `harnesses.<h>.routable=false` | error |
| V6 | `[[agents]]` references a model with `status="deprecated"` | flag |
| V7 | unknown `status`/`kind` value | flag |

## Expectation class semantics

- **valid** — the loader accepts the catalog; no errors or warnings.
- **parse-error** — the file must fail to parse as TOML.
- **error** — the loader must reject the catalog (validation error, exception,
  non-zero exit — the form is specific to each language).
- **flag** — the loader must at minimum FLAG the problem (warning);
  a hard rejection is also conformant (pydantic loaders fail V7 via schema —
  that is acceptable). Exactly one thing is non-conformant: silently accepting
  it as a healthy catalog.

Boundary decisions (canonised per devtools#47, 2026-08-18):

- **The `[harnesses]` plane is present but empty** with non-empty `[[agents]]`
  → **V1, fail-closed**: an empty plane declares zero harnesses, and each
  enrollment row references an undeclared one. The reading "bare header =
  schema scaffolding, checks not armed" was rejected: `harnesses` is optional
  in all three loaders (a skeletal empty header is not needed, unlike the
  mandatory `[models]`), and V1's wording "every `agents.harness` declared in
  `[harnesses.*]`" leaves the empty table with nothing declared. Fixture:
  `invalid/v1-empty-harnesses.toml`.
  An empty plane WITHOUT agents remains valid — only the combination "nothing to
  resolve + something to resolve" is rejected.
- **V7 is verified with two fixtures**: `warn/v7-unknown-enum.toml` varies
  both `status` and `kind` at once (a pydantic loader that fails on `status`
  schema is conformant without checking `kind`), so `warn/v7-unknown-kind.toml`
  varies ONLY `kind` — a loader that does not validate `kind` is observably red
  on it.

## Enum dictionary — vocabulary.toml (devtools#51)

`vocabulary.toml` is a machine-readable dictionary of `models.*.status` and
`harnesses.*.kind`, DERIVED from ADR-ECO-003 (the dictionary lives in the ADR
itself as inline comments in examples — prose). Consumers **vendor** it together
with the set and read it instead of hand-copied constants: before it, each
loader copied the prose by hand, and a lost value (e.g. `api-baseline`) was
unobservable — that is risk #1 of ADR-ECO-003b at the vocabulary level.
The reference validator `check-catalog-fixtures.py` holds no runtime copy — it
reads this same file; the only content pin of values in devtools lives in the
test (`test_vocabulary_is_the_adr_set`) as a detector for accidental vocabulary
edits, not as a second source.

Precision of the set is observable from two sides: `valid/vocabulary-roundtrip.toml`
uses EVERY dictionary value and must load without warnings (a dropped value → red
on a valid case), while `warn/v7-*` catch extra values. Adding a value to the
dictionary is an additive v1 change; deleting/renaming — v2.

Path-resolution scenarios (`[[pathres]]`) cover ONLY the `$ATP_CATALOG` layer
(ADR-ECO-003b D2): set+file exists → loaded; not set and catalog mandatory →
fail-loud not-configured (no silent default); set, file missing →
missing-file-error (silently treating it as "not set" is non-conformant).

## Outside set v1 (intentional)

- **XDG layers** of resolution — pending closure of maestro `@id:xdg-catalog-path`
  (`<eco>`-namespace ratified, path not yet common).
- **One vendor per model id** — valid fixtures respect this constraint, but there
  is no negative case: defect-detection is a separate Maestro item
  `@id:models-duplicate-vendor-detection`.
- **Alias resolution and override precedence** — territory of Maestro
  `@id:catalog-loader-shared-lib` (shared-lib remains a separate option and is
  not blocked by this set).

## Known divergences (observational snapshot, not contract)

This section by design caches SOMEONE ELSE's status — a class of assertions that
stale silently (lesson devtools#50). Therefore each assertion carries an observation
date and the consumer commit it was observed on: the age of the assertion is visible,
and its going stale is a documentation defect (welcome inbox-issue), not a contract
change. The contract is only `expectations.toml`.
Divergences here are NOT set defects: they are what consumer suites must show
(or what the consumer consciously fixes in the loader).

- **Maestro** (obs. 2026-08-18, `maestro@0285bcd` — merge PR #193, pin
  `2533ff7`): V1–V6 implemented; both devtools#47 forks accepted — an empty
  plane gives V1 (arming by "key declared", `model_fields_set`, not "map non-empty"),
  `kind` validated against an interim copy `HARNESS_KINDS` marked for deletion in
  favour of vocabulary.toml (devtools#51). The only remaining divergence:
  `$ATP_CATALOG` → missing file — silent `None` + info-log (intentional design
  2026-07-02), non-conformant to pathres `missing-file-error`.
- **ATP** (obs. 2026-08-18, `atp-platform@6509727` — merge PR #295 per
  atp-platform#294, pin `2533ff7`): V1–V5 — schema errors, V6 —
  `CatalogWarning` (validators `_v1_.._v6_`, wiring atp-platform#293); V7 —
  both halves: unknown `status` — hard schema-fail, unknown `kind` —
  `CatalogWarning` against `KNOWN_HARNESS_KINDS` — a hand-copied vocabulary
  at ATP: observation made at pin `2533ff7` where vocabulary.toml did not yet
  exist; replacing the copy with reading the vendored file is their side, after
  the next pin-bump. No known divergences.
- **arbiter** (obs. 2026-08-18, `arbiter@84114ef` — merge PR #77 per
  arbiter#76, pin `2533ff7`):
  conformant on all 12 cases and 3 pathres without loader changes; both new
  cases verified by mutation. Historical: wiring arbiter#74/PR #75 found
  one divergence outside the rule dictionary — mandatory `harnesses.*.shim` in
  the Rust schema was failing 7/10 cases with parse-error; became `Option<String>`.

## How to consume (vendoring, not live reference)

Per the polyrepo rule, cross-repo contracts are vendored as a **pinned copy inside**
the consumer repo (`prograph-vault/authored/rules/repo-boundaries.md`):

1. Copy the entire `v1/` directory into your repo (e.g.
   `tests/fixtures/catalog-conformance/v1/`).
2. Write a `PIN` file next to it: `source: devtools@<commit> contracts/
   catalog-conformance-fixtures/v1`, vendoring date (examples —
   `steward/contracts/*/PIN`, `dispatcher/contracts/*/PINNED.txt`).
3. Verify copy integrity against `manifest.json` (sha256 per file;
   `tree_sha256` — sha256 of sorted `<path> <sha256>` pairs, files
   `manifest.json` and `PIN` excluded from the surface).
4. In your suite: for each `[[case]]` — a test verifying YOUR loader's behaviour
   against `expect`; for each `[[pathres]]` — a test with a temporary environment.

Checking the set on the owner side: `python3 check-catalog-fixtures.py
--check` (reference validator V1–V7 + manifest integrity); regenerating
the manifest after editing fixtures: `--write-manifest`.

## Versioning

`v1/` changes only additively (new fixtures + new `[[case]]`), and each such PR
regenerates `manifest.json`; changing the SEMANTICS of an existing case is `v2/`.
Consumers update the pin via a deliberate PR.
