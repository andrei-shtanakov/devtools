# criteria-closure/v1 — vendored copy

Schema owner — **spec-runner** (producer of `verify --criteria`; claim
spec-runner#603). devtools — consumer: spec
`docs/superpowers/specs/2026-09-28-bundle-criteria-oracle-design.md` §4–§5.

Request/response schemas v1, response references and `min-spec-runner.env`
vendored @ spec-runner **v4.5.0** (`1de715c`, release X: B2a — schemas, B2b —
`verify --criteria`; schemas and references are byte-identical to B2a @ `3a1b9aa`).
`PIN` (`SOURCE: spec-runner @ <sha>`) and `manifest.json` (sha256 of both schemas and
`min-spec-runner.env`) agree — `vendored()` returns `True`;
`MIN_SPEC_RUNNER_VERSION=4.5.0` — producer's bytes, not our edit.
**Oracle is available** when the installed spec-runner is not below 4.5.0
(`oracle_available()`); below — `criteria-close` answers `not-applicable:
spec-runner-version`. Starting from slice 2a `closure_gate` does not read oracle
availability at all: `not_applicable_reason: spec-runner-version` is always red
(oracle already released @ 4.5.0 — closure must be re-run on a machine with
spec-runner ≥ min installed, not wait for the gate to accept it).
The value `pending` in `min-spec-runner.env` (before release) is still read by
`read_min_version()` as "command not released".

Reference responses — a separate vendored copy `fixtures/responses/` with their own
`PIN`/`manifest.json` (upstream — `tests/fixtures/criteria-closure/v1/responses/`
in spec-runner).

Two vendoring guarantees: **integrity** — `integrity_findings()` locally in CI without
the sibling; **drift** — `drift_findings()` against upstream by ref from `PIN`
(in CI the absence of upstream is an error, locally — `not-checked`).

## `fixtures/ownership/` — shared token ownership fixtures

A separate vendored copy with its **own** `PIN` and `manifest.json` (upstream —
`tests/fixtures/criteria-closure/v1/ownership/` in spec-runner, design #603 §6.3,
devtools#491) — independent from the root `PIN` of the schemas above. Bytes — these are
edge cases (CRLF, lone CR, BOM, NUL, form feed): `-text` in `.gitattributes`, excluded
from ruff. Check — `tests/test_governance_ownership_fixtures.py`: all `owned` match
`expected.json`, integrity by manifest, drift against the sibling spec-runner checkout
(no checkout — `not-checked`).
