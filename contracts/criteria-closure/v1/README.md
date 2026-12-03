# criteria-closure/v1 — the vendored copy

The owner of the schema is **spec-runner** (the producer of `verify --criteria`;
request spec-runner#603). devtools is the consumer: spec
`docs/superpowers/specs/2026-09-28-bundle-criteria-oracle-design.md` §4–§5.

The v1 request/response schemas, the response goldens and `min-spec-runner.env`
are vendored @ spec-runner **v4.5.0** (`1de715c`, release X: B2a — the schemas,
B2b — `verify --criteria`; the schemas and the goldens are byte for byte the
same as in B2a @ `3a1b9aa`).
`PIN` (`SOURCE: spec-runner @ <sha>`) and `manifest.json` (sha256 of both schemas
and of `min-spec-runner.env`) agree — `vendored()` returns `True`;
`MIN_SPEC_RUNNER_VERSION=4.5.0` is the producer's bytes, not our edit.
**The oracle is available** when the installed spec-runner is not lower than
4.5.0 (`oracle_available()`); below that `criteria-close` answers
`not-applicable: spec-runner-version`. Starting with slice 2a `closure_gate`
does not read the availability of the oracle at all:
`not_applicable_reason: spec-runner-version` is always red (the oracle has
already been released @ 4.5.0 — the closure has to be re-run on a machine with
spec-runner ≥ min installed, not waited for as a pass from the gate).
The value `pending` in `min-spec-runner.env` (before the release) is still read
by `read_min_version()` as "the command has not been released".

The response goldens are a separate vendored copy `fixtures/responses/` with
its own `PIN`/`manifest.json` (the upstream is
`tests/fixtures/criteria-closure/v1/responses/` of spec-runner).

The two guarantees of vendoring: **integrity** — `integrity_findings()`, locally
in CI without the neighbour; **drift** — `drift_findings()` against the upstream
at the ref from `PIN` (in CI the absence of the upstream is an error, locally it
is `not-checked`).

## `fixtures/ownership/` — the shared token-ownership fixtures

A separate vendored copy with **its own** `PIN` and `manifest.json` (the upstream
is `tests/fixtures/criteria-closure/v1/ownership/` of spec-runner, design #603
§6.3, devtools#491) — independent of the root `PIN` of the schemas above. The
bytes are the cases (CRLF, a lone CR, BOM, NUL,
form feed): `-text` in `.gitattributes`, excluded from ruff. The check is
`tests/test_governance_ownership_fixtures.py`: every `owned` matches
`expected.json`, integrity by the manifest, drift against a neighbouring
checkout of spec-runner (no checkout — `not-checked`).
