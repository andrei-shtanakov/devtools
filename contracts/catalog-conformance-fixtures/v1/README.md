# catalog-conformance-fixtures v1

The SSOT set of conformance fixtures of the agent catalog (ADR-ECO-003 / ADR-ECO-003b)
for three loaders: **Maestro** (`maestro/catalog.py`), **ATP**
(`atp.model_catalog`), **arbiter** (`arbiter-core/src/catalog/`). The owner of
the set is `devtools` (a single owner path, PP-103 acceptance (b); accepted from
the inbox issue devtools#43, slug `catalog-conformance-single-owner`).

Purpose: ADR-ECO-003b, risk No. 1 — "three implementations of the loader diverge in
behaviour → mitigation: a common conformance test on catalog fixtures". The set
makes the divergence **observable**: for every negative case the consumer
must have a test that is red if its loader accepts the case.

## Contents

```
expectations.toml            machine expectations (see the classes below)
vocabulary.toml              machine-readable vocabulary of the ADR-ECO-003 enums
fixtures/valid/              load without errors and warnings
fixtures/invalid/            must be rejected (parse-error, V1..V5)
fixtures/warn/               must at least be flagged (V6, V7)
manifest.json                sha256 of every file + tree_sha256 (the pin surface)
```

The vocabulary of the rules V1..V7 comes from the design of the arbiter loader
(`arbiter/docs/2026-07-05-catalog-loader-design.md` §4); V2+V3 together mirror
Check 5 of `devtools/check-agent-id-conformance.py`.

| Code | Rule | Class |
|---|---|---|
| V1 | `[[agents]].harness` is not declared in `[harnesses.*]` | error |
| V2 | `[[agents]].model` is not declared in `[models.*]` | error |
| V3 | `[[agents]]` refers to a model with `status="retired"` | error |
| V4 | a duplicate `agent_id` (`<harness>@<model>`) among `[[agents]]` | error |
| V5 | `agents.routable=true` with `harnesses.<h>.routable=false` | error |
| V6 | `[[agents]]` refers to a model with `status="deprecated"` | flag |
| V7 | an unknown value of `status`/`kind` | flag |

## Semantics of the expectation classes

- **valid** — the loader accepts the catalog; neither errors nor warnings.
- **parse-error** — the file must fail to parse as TOML.
- **error** — the loader must reject the catalog (a validation error, an exception,
  a non-zero exit — each language has its own form).
- **flag** — the loader must at least FLAG the problem (a warning);
  a hard rejection is conformant too (pydantic loaders fail V7 by the schema —
  this is allowed). Exactly one thing is non-conformant: silently accepting it as
  a healthy catalog.

Borderline decisions (canonised by devtools#47, 2026-08-18):

- **The `[harnesses]` plane is present but empty** with non-empty `[[agents]]`
  → **V1, fail-closed**: an empty plane declares zero harnesses, every
  enrollment row refers to an undeclared one. The reading "a bare header =
  schema scaffolding, the checks are not armed" is rejected: `harnesses`
  is optional in all three loaders (a scaffolding empty header is not needed,
  unlike the mandatory `[models]`), and the wording of V1 "every
  `agents.harness` is declared in `[harnesses.*]`" leaves an empty table
  nothing declared. The fixture is `invalid/v1-empty-harnesses.toml`.
  An empty plane WITHOUT agents stays valid — only the combination
  "nothing to resolve with + something to resolve" is rejected.
- **V7 is checked by two fixtures**: `warn/v7-unknown-enum.toml` varies
  `status` and `kind` at once (a pydantic loader that fails the file by the schema on
  `status` is conformant without having checked `kind`), therefore `warn/v7-unknown-kind.toml`
  varies ONLY `kind` — a loader that does not validate `kind` is
  observably red on it.

## The enum vocabulary — vocabulary.toml (devtools#51)

`vocabulary.toml` is the machine-readable vocabulary of `models.*.status` and
`harnesses.*.kind`, DERIVED from ADR-ECO-003 (in the ADR itself the vocabulary lives
as inline comments in the examples — as prose). Consumers **vendor** it
together with the set and read it instead of handwritten constants: before it every
loader copied the prose by hand, and the loss of a value (for example,
`api-baseline`) was unobservable — this is risk No. 1 of ADR-ECO-003b one floor up,
at the level of the vocabulary. The reference validator `check-catalog-fixtures.py`
keeps no runtime copy — it reads this same file; the only content pin
of the values in devtools lives in a test (`test_vocabulary_is_the_adr_set`) as
a detector of an accidental edit of the vocabulary, not as a second source.

The exactness of the set is observable from two sides: `valid/vocabulary-roundtrip.toml`
uses EVERY value of the vocabulary and must load without warnings
(a dropped value → red on the valid case), and `warn/v7-*` catch extra
values. Adding a value to the vocabulary is an additive change of v1;
a removal/rename is v2.

The path-resolution scenarios (`[[pathres]]`) cover ONLY the `$ATP_CATALOG` layer
(ADR-ECO-003b D2): set + the file exists → loaded; not set and the catalog is mandatory →
fail-loud not-configured (no hidden default); set, the file is absent →
missing-file-error (a silent "as if not set" is non-conformant).

## Outside the v1 set (deliberately)

- **The XDG layers** of the resolution — until maestro `@id:xdg-catalog-path` is closed
  (the `<eco>` namespace is ratified, the path is not common yet).
- **One vendor per model id** — the valid fixtures respect this restriction,
  but there is no negative case: defect detection is a separate Maestro item
  `@id:models-duplicate-vendor-detection`.
- **Alias resolution and the precedence of overrides** — the territory of Maestro
  `@id:catalog-loader-shared-lib` (the shared lib stays a separate option and
  is not blocked by this set).

## Known divergences (an observational snapshot, not a contract)

By its construction the section caches SOMEONE ELSE'S status — a class of statements that
goes stale silently (the lesson of devtools#50). Therefore every statement carries the date
of the observation and the consumer commit on which it was observed: the age
of the statement is visible, and its staleness is a documentation defect (an
inbox issue is welcome), not a change of the contract. The contract is only `expectations.toml`.
The divergences here are NOT defects of the set: they are what the consumer suites must
show (or the consumer deliberately fixes the loader).

- **Maestro** (obs. 2026-08-18, `maestro@0285bcd` — merge of PR #193, pin
  `2533ff7`): V1–V6 are implemented; both forks of devtools#47 are accepted — an empty
  plane gives V1 (arming by "the key is declared", `model_fields_set`, and
  not by "the map is non-empty"), `kind` is validated against an interim copy of
  `HARNESS_KINDS`, marked for removal in favour of vocabulary.toml
  (devtools#51). The only remaining divergence: `$ATP_CATALOG` →
  an absent file — a silent `None` + an info log (a deliberate design of
  2026-07-02), non-conformant to the pathres `missing-file-error`.
- **ATP** (obs. 2026-08-18, `atp-platform@6509727` — merge of PR #295 for
  atp-platform#294, pin `2533ff7`): V1–V5 are schema errors, V6 is
  a `CatalogWarning` (the validators `_v1_.._v6_`, wiring atp-platform#293); V7 —
  both halves: an unknown `status` is a hard schema fail, an unknown
  `kind` is a `CatalogWarning` against `KNOWN_HARNESS_KINDS` — a handwritten
  copy of the vocabulary at ATP: the observation was made on the pin `2533ff7`, where
  vocabulary.toml did not exist yet; replacing the copy with a read of the vendored
  file is their side, after the next pin bump. No known divergences.
- **arbiter** (obs. 2026-08-18, `arbiter@84114ef` — merge of PR #77 for
  arbiter#76, pin `2533ff7`):
  conformant on all 12 cases and 3 pathres without edits of the loader; both new
  cases are checked by mutation. Historical: the wiring arbiter#74/PR #75 found
  one divergence outside the rule vocabulary — the mandatory `harnesses.*.shim` in
  the Rust schema failed 7/10 cases with a parse error; it became `Option<String>`.

## How to consume (vendoring, not a live reference)

By the polyrepo rule cross-repo contracts are vendored **as a pinned copy inside**
the consumer repo (`prograph-vault/authored/rules/repo-boundaries.md`):

1. Copy the directory `v1/` as a whole into your repo (for example,
   `tests/fixtures/catalog-conformance/v1/`).
2. Write a `PIN` file next to it: `source: devtools@<commit> contracts/
   catalog-conformance-fixtures/v1`, the vendoring date (samples —
   `steward/contracts/*/PIN`, `dispatcher/contracts/*/PINNED.txt`).
3. Check the integrity of the copy against `manifest.json` (sha256 per file;
   `tree_sha256` is the sha256 of the sorted pairs `<path> <sha256>`, the files
   `manifest.json` and `PIN` are excluded from the surface).
4. In your suite: for every `[[case]]` — a test that checks the behaviour of YOUR
   loader against `expect`; for every `[[pathres]]` — a test with a temporary environment.

The check of the set on the owner's side: `python3 check-catalog-fixtures.py
--check` (the reference validator V1–V7 + the integrity of the manifest); regenerating
the manifest after an edit of the fixtures: `--write-manifest`.

## Versioning

`v1/` changes only additively (new fixtures + new `[[case]]`), every
such PR regenerates `manifest.json`; a change of the SEMANTICS of an existing
case is `v2/`. Consumers update the pin by a deliberate PR.
