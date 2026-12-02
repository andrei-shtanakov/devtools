# Annex to spec-runner request: measurement mechanism `criteria-closure/v1`

Date: 2026-09-28. Status: **proposal to neighbor**, not devtools norm (rev 8).
Basis — spec `2026-09-28-bundle-criteria-oracle-design.md` §4 (guarantees
G0, G1, G3, G6; statuses; observable fields; rev 8). The mechanism owner is spec-runner: it
may implement guarantees differently, as long as the response carries the §4.3 fields and satisfies §4.1.
devtools verifies only the contract.

Since rev 7 the contract is **traceability** (`traced`), without a synthetic product:
no patches, no mutants, no base. History of rejecting causal confirmation —
spec §4.4 and §10.

## M0. Environment

Fresh clone of the owner repo at `product_sha`; `uv sync --frozen` from the clone (shared
uv cache — intentional). `PYTEST_ADDOPTS` and other `PYTEST_*` from the caller are cleared;
pytest configuration of the repo is part of the product. The imported product is from the product
roots of the clone (otherwise `error: foreign-import`). Product roots are source files
that correspond to wheel files at `product_sha` (via `RECORD` by sha256);
a wheel file without a match — `error: product-roots-unknown`.

## M1. Collection and selectors

`pytest --collect-only` on the full suite — authoritative set; selector →
definition (file + qualname) → tokens per §1.4 of the spec; set of BEH selectors —
all collected items with its token.

## M2. Product execution in-process (G0)

coverage.py with dynamic contexts (`--cov-context=test`); only lines of context `|run`
**inside function and method bodies** of product roots count
(by AST: not module level, not class bodies — those execute on
import, including lazy import inside a test). Subprocess launches in
the `call` phase are recorded with a hook on `subprocess.Popen`/`os.posix_spawn`/`os.exec*`;
a selector without product lines in-process but with a subprocess —
`subprocess-only`. Measurement (i5/#171): 21 selectors, 0 subprocesses; coverage
with contexts across the full devtools suite — 12.9 min (+4%).

## M3. Green without observed flakiness (G3)

Each BEH selector runs twice in a row on `product_sha`; both times `passed` in the
`call` phase. Discrepancy — `nondeterministic`; not `passed` — `not-passed`.

## M4. Measurement key (G6)

`content_sha256` — hash of the contents of product roots and test files; one
valid response per `(bundle_pin, content_sha256)` (repeats are forbidden by devtools,
spec-runner only returns the hash in the response).
