# Coupling of working projects in the AI orchestrators ecosystem

> Artifact home: `devtools/reports/`. Date: 2026-07-10.
> Method: COWORK_CONTEXT.md (registry + integration map), `.prograph/projects/*` passports,
> targeted code/README checks (noted in observations).
> Coverage: 15 working projects; test playgrounds and sandboxes not included.

## TL;DR

1. 8 of 15 projects are fully self-contained; all "only-in-bundle" items are
   observation and management layers (dispatcher, prograph, robin-runtime, steward).
2. Dependencies flow strictly top-down: no self-contained project knows about its
   consumers — connections are either read-only disk reads or vendored contracts with pins.
3. There are only two hard runtime connections "code-to-code": robin-runtime → prograph-vault
   (KB-mount) and steward → spec-runner (vendored SpecMeta, pin). All other pairs
   survive the absence of a partner by degrading, not crashing.
4. Maestro formally runs without the ecosystem (arbiter routing is optional,
   confirmed by README: advisory/authoritative vs static-routing without a section),
   but without external agent-CLIs it executes nothing.

## Table

Legend: 🟢 self-contained · 🟡 self-contained service, value in bundle ·
🔴 works only in bundle.

| Project | Mode | Cannot work without / meaningless without | Optional connections · consumers | External dependencies (non-ecosystem) |
|---|---|---|---|---|
| **atp-platform** | 🟢 | — | consumers: Maestro (validation/benchmark), participants via SDK | LLM API, Docker (some adapters) |
| **spec-runner** | 🟢 | — | consumers: Maestro, steward, spec-runner-vscode | Claude CLI (required) |
| **proctor** | 🟢 | — | consumer: dispatcher (read-only) | NATS, Docker, Ollama (opt.) |
| **deployer** | 🟢 | — | — | Docker, LLM API |
| **open-prose** | 🟢 | — (spec, no runtime) | — | — |
| **robin-toolkit** | 🟢 | — (methodology/skills) | downstream: robin-runtime | — |
| **git-checker** (github-checker) | 🟢 | — (any GitHub repos) | consumer: fleet-check skill in devtools | gh CLI (without it — git-only) |
| **prograph-vault** | 🟢* | — (technically Obsidian-vault) | readers: robin-runtime, people; writer: prograph | — |
| **arbiter** | 🟡 | itself as MCP server works; product (routing) exists for the client | client: Maestro (vendored contract 1.1.0); data: benchmark_runs ← ATP | — |
| **Maestro** | 🔴 | spawners of external coding agents (Claude Code / Codex / Aider CLI) | arbiter (optional: advisory/authoritative; without section — static routing), spec-runner (`plan --full`), ATP (validation/benchmark) | agent-CLI, git worktrees |
| **dispatcher** | 🔴 | at least one observable: atp / Maestro / arbiter / spec-runner / proctor | VSCode extension on top of its API | — |
| **prograph** | 🔴 | workspace with projects (its subject) | writer to prograph-vault/derived (plan) | — |
| **robin-runtime** | 🔴 | prograph-vault (KB-mount, hard) + LLM API | ecosystem repos read-only; Telegram adapter | Claude Agent SDK/API |
| **steward** | 🔴 | spec-runner (vendored SpecMeta, pin — hard) | Maestro (project.yaml, compile down), git/CODEOWNERS | gh |
| **spec-runner-vscode** | 🔴 | spec-runner (its CLI/JSON contracts) | — | VSCode, npm |

\* prograph-vault is self-contained technically, but in content — knowledge *about*
other projects, like the whole 🔴-layer.

## Observations

1. **The layering is healthy.** Executors and platforms at the bottom of the stack (atp,
   spec-runner, proctor, deployer) are autonomous; "only-in-bundle" are observation/management
   superstructures. The dependency direction is one way: top-down. This is the main mechanism
   that keeps the polyrepo from collapsing.
2. **Connection classes.** (a) read-only on-disk artifact reads — dispatcher,
   prograph, robin: the partner does not need to be running or even installed;
   (b) vendored contract with pin — Maestro↔arbiter, Maestro↔spec-runner,
   steward↔spec-runner: changes are caught by the drift checker, not by a runtime crash;
   (c) hard mount — robin-runtime → prograph-vault (the only connection without which
   the partner makes no sense on start).
3. **Invisibility of file connections to the graph.** Connections of class (a) are not
   detected by prograph (it sees deps/contracts/MCP) — the proctor case, 2026-07-10. Control:
   `devtools/check-graph-registry-drift.py` (graph ↔ integration map COWORK_CONTEXT).
4. **git-checker and repos.sh partially overlap** (local git status),
   but git-checker adds a GitHub API layer (PRs, issues, security alerts,
   rulesets) and headless JSON snapshot — it covers the "PRs/issues" part of fleet
   hygiene; consumer — fleet-check.

## Recommended actions

1. Keep this file as a source for Robin (grounded answers to questions like
   "can X work without Y"); update when the integration map changes.
2. Run the check "every connection in the integration map has an edge in the prograph graph"
   regularly (`check-graph-registry-drift.py`, candidate for a `make` target).
3. When a new connection between projects appears, record its class
   ((a)/(b)/(c) from observation 2) — the class determines how to catch its degradation.

## Links

- COWORK_CONTEXT.md — registry, integration map, contract points
- .prograph/projects/*.md — passports (public surface, contracts, MCP tools)
- maestro/README.md §Optional: Arbiter routing — routing optionality
- dispatcher/dispatcher/core/collectors/ — file read-only connections
- devtools/check-graph-registry-drift.py — control graph ↔ registry
