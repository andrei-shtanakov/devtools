# Proposal: graph-vs-registry drift check (fleet agent)

**Date:** 2026-07-10
**Status:** implemented — `check-graph-registry-drift.py`, target `make graph-drift`,
allowlist `graph-registry-allowlist.toml` (commit `354b448`). The sketch below is fully
implemented and with an addition: beyond a two-way diff, the checker also reports a third
class of findings — a stale registry claim of "not yet connected" for a project that
already has edges.
**Family:** same as `check-contract-drift.sh` / `check-agent-id-conformance.py` —
comparing a derived artifact with an authored source, one level up.

## Root-cause case

The prograph graph (derived) shows proctor as completely isolated — 0 edges.
The integration map in COWORK_CONTEXT (authored) says: dispatcher ↔ proctor are connected
since 2026-07-05 (`dispatcher/core/collectors/proctor.py` reads `config/proctor.yaml`,
`data/state.db`, proctor logs). The connection is implemented through on-disk file reading — no
imports, no MCP calls, no shared contract file, so all three prograph detectors do not see it.
Dispatcher is designed that way ("reads on-disk artifacts, projects do not need to even
be running") — meaning ALL its edges to its subjects are invisible, not just proctor.
The discrepancy was found visually on the diagram; it should be caught mechanically.

## Invariant

> Every connection from the integration map (COWORK_CONTEXT → `prograph-vault/authored/registry/`)
> has a corresponding edge in the prograph graph (of any type), and vice versa: graph edges
> between projects absent from the map are reported as undocumented.

## Checker sketch (`check-graph-registry-drift.py`)

1. Source A (authored): parse the integration map from registry
   (`prograph-vault/authored/registry/registry.md` / COWORK_CONTEXT) → set of pairs
   `{a, b}`.
2. Source B (derived): graph edges — `prograph mcp` tool `find_edges` or
   `GET /api/graph`, or directly `.prograph/graph.db` → set of pairs.
3. Two-way diff:
   - in map, but not in graph → `undetected integration` (candidate for declared-edge
     declaration in the project manifest — see prograph/TODO.md "Declared edges");
   - in graph, but not in map → `undocumented integration` (update the map).
4. Output: exit 1 on non-empty diff + report; known exceptions — in an allowlist file
   nearby (as with contract-drift).

## Dependencies and order

- Can be built now: both sides are readable today (registry + graph.db snapshot 4).
- False positives on file integrations will disappear when prograph learns
  declared edges (`[tool.prograph] reads = [...]`, distant plan M12) — until then such
  pairs live in the allowlist with a comment.
- Namespace note: the map and graph operate on repo names; runtime service-id
  (`proctor-a`, ADR 2026-07-07) is not part of the comparison.
