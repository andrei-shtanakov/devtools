# edge-check v1 — rule catalog

One file per "node type + basis types" combination. The order of `items` is part of
identity: a permutation makes prior results inapplicable.

`severity` declares finding classes; assigning a finding to a class is the model's
judgment, computing the outcome is the tool's mechanics. `FAIL` is produced by a blocking
finding, an `insufficient` item ("input is insufficient"), a `fail` item with no findings
or no reason, or an unknown status; a `fail` item whose every finding is `advisory`
does not fail the outcome — findings remain remarks at `PASS` (devtools#728).

`applicability` lists the bases whose absence is permitted, and the rule id permitting it.
An empty list means: every basis is mandatory, and the absence of any one is an `ERROR`,
not `N/A`.

A combination with no rules file is a configuration error (`unknown_edge`), not a silent
check skip.

## Catalog contents (slice 2 — wave coordinator)

| Edge | Subject | Bases | Missing bases |
|---|---|---|---|
| `charter-vs-customer-brief` | charter | customer-brief | `ERROR` (W1 has no other bases) |
| `charter-vs-engineer-brief` | charter | engineer-brief | `N/A` by `R0-no-engineer-brief` (customer route E2) |
| `requirements-vs-charter` | requirements | charter | `ERROR` |
| `behaviour-vs-requirements` | behaviour-spec | requirements | `ERROR` |
| `design-vs-requirements-behaviour` | design | requirements, behaviour-spec | `ERROR` |
| `acceptance-vs-requirements-behaviour` | acceptance | requirements, behaviour-spec | `ERROR` |
| `decomposition-vs-design-acceptance` | decomposition | design, acceptance | `ERROR` |
| `engineer-brief-vs-customer-brief` | engineer-brief | customer-brief | `N/A` by `A1` |
| `personal-design-vs-brief` | personal-design | brief | `ERROR` (personal `dfl` path) |
| `personal-decomposition-vs-design-brief` | personal-decomposition | design, brief | `ERROR` (personal `dfl` path) |

The charter edge is split into two (one basis each) rather than one with two: the loader
does not support multiple bases together with `applicability`
(`multi_basis_applicability_unsupported`), and this is handled through the catalog
composition, not by editing the loader. The coordinator (`governance/edge_check/coordinator.py`)
derives edges from the `upstream` profile; for charter — both edges always.
