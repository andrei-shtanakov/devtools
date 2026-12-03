# edge-check v1 — the rule catalog

One file per combination of "node type + basis types". The order of `items` is
part of the identity: reordering makes earlier results inapplicable.

`severity` declares the classes of findings; assigning a finding to a class is
the model's judgment, computing the outcome is the tool's mechanics. `FAIL`
comes from a blocking finding, an `insufficient` item ("the input is not
enough"), a `fail` item with no findings or with no reason, an unknown status;
a `fail` item whose findings are all advisory (`advisory`) does not fail the
outcome — the findings stay as remarks under `PASS` (devtools#728).

`applicability` lists the bases whose absence is allowed, and the id of the
rule that allows it. An empty list means: all bases are required, and the
absence of any of them is `ERROR`, not `N/A`.

A combination with no rule file is a configuration error (`unknown_edge`), not
a silently skipped check.

## Catalog contents (slice 2 — the wave coordinator)

| Edge | Subject | Bases | Absence of bases |
|---|---|---|---|
| `charter-vs-customer-brief` | charter | customer-brief | `ERROR` (W1 has no other bases) |
| `charter-vs-engineer-brief` | charter | engineer-brief | `N/A` by `R0-no-engineer-brief` (the E2 customer route) |
| `requirements-vs-charter` | requirements | charter | `ERROR` |
| `behaviour-vs-requirements` | behaviour-spec | requirements | `ERROR` |
| `design-vs-requirements-behaviour` | design | requirements, behaviour-spec | `ERROR` |
| `acceptance-vs-requirements-behaviour` | acceptance | requirements, behaviour-spec | `ERROR` |
| `decomposition-vs-design-acceptance` | decomposition | design, acceptance | `ERROR` |
| `engineer-brief-vs-customer-brief` | engineer-brief | customer-brief | `N/A` by `A1` |
| `personal-design-vs-brief` | personal-design | brief | `ERROR` (the personal path of `dfl`) |
| `personal-decomposition-vs-design-brief` | personal-decomposition | design, brief | `ERROR` (the personal path of `dfl`) |

The charter edge is split into two (one basis each) rather than being one edge
with two bases: the loader does not support several bases together with
`applicability` (`multi_basis_applicability_unsupported`), and this is worked
around by the contents of the catalog, not by changing the loader. The
coordinator (`governance/edge_check/coordinator.py`) derives the edges from the
profile's `upstream`; for charter it is always both edges.
