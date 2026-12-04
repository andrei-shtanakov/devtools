# ============================================================
#  Makefile — friendly aliases over repos.sh / drift-checker.
#  Lives in devtools/; the targets work on the parent workspace.
#  Usage:   make            (= make help)
#           make status / fetch / pull / dirty / branches
#           make bootstrap  (uv sync + cargo build)
#           make drift      (check of the vendored contracts)
#           make morning    (fetch + status + inbox — the morning routine)
# ============================================================
SHELL := /usr/bin/env bash

# The workspace root and the manifest of the team workspace (the SSOT of the
# set lives in the umbrella, not in devtools). Overridden for an ephemeral
# workspace:
#   make plan-check WORKSPACE=/path/to/ws [MANIFEST=/path/to/manifest.toml]
WORKSPACE ?= ..
MANIFEST ?= $(WORKSPACE)/ai-orchestrators-workspace/workspace-manifest.toml

.DEFAULT_GOAL := help
.PHONY: help status fetch pull dirty branches bootstrap drift conformance catalog-fixtures graph-drift plan-check plan-check-selftest todo-context todo-work plan-check-fixture inbox issues morning evening snapshot fleet-report today salvage config-policy install arch-freshness arch-freshness-read behaviour-run spec-loop behaviour-console behaviour-tasks brief-propose brief-approve accept-pr preflight edge-check selfcheck selfcheck-dogfood criteria-close conductor sandbox-admit act-barrier

help:
	@echo "Targets:"
	@echo "  make status      — branch / ahead-behind / dirt for each repo"
	@echo "  make fetch       — git fetch --all --prune everywhere"
	@echo "  make pull        — git pull --ff-only on the current branch (skips dirty repos)"
	@echo "  make dirty       — show only the repos with uncommitted changes"
	@echo "  make branches    — summary of branches"
	@echo "  make bootstrap   — uv sync (python) + cargo build (arbiter)"
	@echo "  make drift       — diff of the vendored obs.py and the report_benchmark schema"
	@echo "  make conformance — agent-id catalog ↔ ATP/arbiter/Maestro (ADR-ECO-003)"
	@echo "  make catalog-fixtures — the SSOT conformance fixtures of the catalog: expectations + manifest (devtools#43)"
	@echo "  make graph-drift — the prograph graph ↔ the integration map of the registry"
	@echo "  make plan-check  — the cross-repo TODO/@blocked_by graph (uv + Python 3.12; WORKSPACE=/path for another workspace)"
	@echo "  make plan-check-selftest — self-test of the checker policy, without a workspace"
	@echo "  make plan-check-fixture  — the checker verdict on a synthetic workspace (clean=0, stale=1)"
	@echo "  make inbox       — incoming cross-repo requests (issues with the inbox label; uv + Python 3.12)"
	@echo "  make todo-context ARGS='--repo <r> --id <id>' — context pack for one TODO item (body, epic, graph, docs; --json, --issues)"
	@echo "  make todo-work ARGS='--repo <r> --id <id> [--mode execute]' — a run of one item; execute only when execute_allowed"
	@echo "  make issues      — TUI of all open issues: grouping, selection, separate tmux workers (uv + Python 3.12)"
	@echo "  make morning     — fetch + status + inbox (the morning routine; uv + Python 3.12)"
	@echo "  make evening     — the evening check: uncommitted / feature branches / unpushed"
	@echo "  make snapshot    — the full JSON of the fleet state (github-checker snapshot)"
	@echo "  make fleet-report— a markdown report on the fleet to stdout (fleet_report.py)"
	@echo "  make today       — what changed since midnight: commits + uncommitted"
	@echo "  make salvage     — salvage scan: orphan worktrees / branches without a PR / unpushed default / stale locks (empty = clean)"
	@echo "  make config-policy — check of the fleet's spec-runner configs against the policy contracts/fleet-config-policy (empty = met and the protection is proven; 1 — deviations; 3 — met, the protection is not confirmed)"
	@echo "  make install     — clone the missing repos of the set by the umbrella manifest"
	@echo "  make release-drift — the set from the umbrella manifest ↔ the fact on disk"
	@echo "  make arch-freshness       — local diagnostics of drift/freshness of the arch evidence (the watch is steward's CI)"
	@echo "  make arch-freshness-read  — reader of the local status: overdue ⇒ unknown (exit 2)"
	@echo "  make behaviour-run ARGS=… — governance runner CLI: start|resume|verify|status (uv + the governance group)"
	@echo "  make sandbox-admit [ARGS='--harness-path <p> --model <m>'] — admission of a harness under the authoring sandbox (operator, macOS): the probe + a real claude under the §12 profile, the protocol goes to docs/evidence/, the PROPOSED admitted.toml record to stdout (contracts/ is not written; the operator enters it, step H2)"
	@echo "  make criteria-close ARGS='--run <id> [--product-sha <sha>]' — closure of a workstream by the bundle oracle (slice 2a: proposal → merge (by a human when there are manual criteria) → the accepted stamp; exits 0/2/4/5/6; there is no bypass flag)"
	@echo "  make spec-loop SUBJECT='…' REPO=… — operator button: start → bundle merge (human) → approval of nodes (human, --approve-node) → the same command again → deliver of the tasks spec → approve (human); merge-authority is fixed to human, ambiguities are fail-closed (--run-id/--ws-id through ARGS)"
	@echo "  make brief-propose RUN=<customer-run> — brief-PR (the brief + the approval request) from a run in brief_ready; the merge is a human's (make human-merge), then make brief-approve (need-stage spec §11.3)"
	@echo "  make brief-approve RUN=<customer-run> PR=<brief-PR> — after the human merge of the brief-PR: discovery approve, the policy check before and after, prints the command of the engineer run (§11.5)"
	@echo "  make spec-loop … ARGS='--legacy' — a REFUSAL with a named reason (S13, 2026-09-23): the former bundle-PR path is removed from execution; --waves is accepted and changes nothing; historical ledgers are read as before (make behaviour-console)"
	@echo "  make spec-loop ARGS='--need --frame customer --stakeholder <role>' — the Need stage instead of a ready --brief: starts the discovery interview, the run parks in waiting_interview and prints the command for the stakeholder's answer; answer outside spec-loop and run the same command again with --run-id <id>"
	@echo "  make spec-loop ARGS='--need --frame engineer --stakeholder <role> --traces-to <signed customer-brief.md> --approval-pr <brief-PR> --new-run --ws-id <id>' — the engineer stage of Need: the upstream is the brief signed by the human merge of the brief-PR (make brief-approve prints the command); provenance and policy are checked by forge facts (need-stage spec §11)"
	@echo "  make behaviour-console ARGS=… — governance console TUI (uv + the governance group)"
	@echo "  make behaviour-tasks ARGS='--run-id …' — the draft tasks.md spec from the bundle, by PR (the approve is a human's)"
	@echo "  make behaviour-tasks ARGS='--run-id … --approve-node <node-id>' — approval of a bundle node: candidate PR → merge BY A HUMAN (this is the act; make human-merge ARGS='<repo> <pr>' is the same act as a command WHERE the PR has an approving review: the command does not bypass branch protection and has no --admin — devtools#277) → the same command again adds the signature by a finalize-PR and by default merges it by the agent (ADR-ECO-011 D5; a human merge of finalize is the setting 'Мерж: человек' in the target's CLAUDE.md). The only road of a node to approved (§I12); the order is topological, the delivery only checks the approval"
	@echo "  make behaviour-tasks ARGS='--run-id … --legacy-bundle=3' — the exact set charter+requirements+behaviour-spec, without design/acceptance/decomposition (WS-SMOKE-001, non-conformant against team-exp); =4 — + design, without acceptance/decomposition; =5 — + decomposition, without acceptance (a bundle from before the rollout of the acceptance node, decomposition pins only design); without the flag — the full DAG (+ acceptance, decomposition pins design and acceptance); the directory contents must match EXACTLY"
	@echo "  make act-barrier ARGS='--product owner/repo [--attest-drained <installation>]… [--confirm-resolved <pr>]… [--invalidate <pr>] [--json]' — the migration barrier of the review/v1 act (§10): live requests without a marker by the forge and the ledgers; exits 0 — empty and complete, 1 — there are live ones, 2 — the invalidation is rejected, 3 — incomplete (human context)"
	@echo "  make accept-pr ARGS='--repo <r> --pr <n>' — acceptance of a spec-runner integration-PR: review → checks → DarkFactory merge"
	@echo "  make preflight ARGS='--repo <r>' — preflight before a spec-runner run: reference config / insteadOf / state-DB / live-smoke"
	@echo "  make selfcheck ARGS='[--repo r | --all] [--sched-dir ~/Library/LaunchAgents] [--judge [--judge-max N] [--judge-model M]]' — self-diagnostics: bugs, dead code, duplicates, LLM calls (the report is in out/selfcheck/)"
	@echo "  make selfcheck-dogfood — the selfcheck tests with the mandatory tools + a run on its own package"

status:      ; @./repos.sh status
fetch:       ; @./repos.sh fetch
pull:        ; @./repos.sh pull
dirty:       ; @./repos.sh dirty
branches:    ; @./repos.sh branches
bootstrap:   ; @./repos.sh bootstrap
drift:       ; @./check-contract-drift.sh
conformance: ; @python3 ./check-agent-id-conformance.py
catalog-fixtures: ; @python3 ./check-catalog-fixtures.py --check
graph-drift: ; @python3 ./check-graph-registry-drift.py
plan-check:  ; @uv run --frozen python ./check-plan-fields.py --root $(WORKSPACE) --manifest $(MANIFEST)
plan-check-selftest: ; @uv run --frozen python ./check-plan-fields.py --selftest
criteria-close: ; @uv run --frozen python -m governance.criteria_close $(ARGS)
sandbox-admit: ; @uv run --frozen python -m governance.sandbox admit $(ARGS)
plan-check-fixture:  ; @uv run --frozen pytest tests/test_plan_check_fixture.py -q
inbox:       ; @uv run --frozen python ./inbox.py --root ..
issues:      ; @uv run --frozen python ./issue_console.py --root $(WORKSPACE)
todo-context:; @uv run --frozen python ./todo_context.py --root $(WORKSPACE) --manifest $(MANIFEST) $(ARGS)
todo-work:  ; @uv run --frozen python ./todo_worker.py --root $(WORKSPACE) --manifest $(MANIFEST) $(ARGS)
morning:     ; @./repos.sh fetch && echo && ./repos.sh status && echo && uv run --frozen python ./inbox.py --root ..
evening:     ; @./repos.sh evening
snapshot:    ; @uv run --project ../github-checker github-checker snapshot --workspace ..
fleet-report:; @uv run --project ../github-checker github-checker snapshot --workspace .. | python3 ./fleet_report.py
today:       ; @python3 ./recent_changes.py
salvage:     ; @python3 ./salvage_scan.py --workspace $(WORKSPACE) --manifest $(MANIFEST)
config-policy: ; @uv run --frozen python ./fleet_config_policy.py --workspace $(WORKSPACE) --manifest $(MANIFEST)

.PHONY: release-drift
release-drift: ; @python3 ./check-release-drift.py --workspace .. --manifest $(MANIFEST)

install: ; @./repos.sh install --manifest $(MANIFEST)

# Local DIAGNOSTICS. The authoritative watch is the scheduled workflow
# arch-evidence-freshness in steward (the launchd→CI move was finished on
# 2026-08-08; the independent reader of run freshness is robin-runtime#42).
arch-freshness:      ; @python3 ./check-arch-evidence-freshness.py --workspace ..
arch-freshness-read: ; @python3 ./check-arch-evidence-freshness.py --read

behaviour-run: ; @uv run --frozen --group governance python -m governance.runner $(ARGS)
spec-loop: ; @uv run --frozen --group governance python -m governance.spec_loop --subject "$(SUBJECT)" --repo "$(REPO)" $(ARGS)
behaviour-console: ; @uv run --frozen --group governance python -m governance.console $(ARGS)
behaviour-tasks: ; @uv run --frozen --group governance python -m governance.task_bridge $(ARGS)
act-barrier: ; @uv run --frozen --group governance python -m governance.act_barrier $(ARGS)
accept-pr: ; @uv run --frozen python -m governance.accept_pr $(ARGS)
human-merge: ; @sh ./human-merge.sh $(ARGS)
brief-propose: ; @uv run --frozen python -m governance.brief_tools propose --run "$(RUN)"
brief-approve: ; @uv run --frozen python -m governance.brief_tools approve --run "$(RUN)" --pr "$(PR)"
preflight: ; @uv run --frozen python ./spec_run_preflight.py $(ARGS)
edge-check:  ; @uv run --frozen python ./edge_check.py $(ARGS)
conductor: ; @uv run --frozen python -m conductor $(ARGS) --root $(WORKSPACE)
selfcheck: ; @uv run --frozen --group selfcheck python -m selfcheck --workspace $(WORKSPACE) --manifest $(MANIFEST) $(ARGS)
selfcheck-dogfood: ; @SELFCHECK_REQUIRE_TOOLS=1 uv run --frozen --group selfcheck pytest tests/selfcheck -q && uv run --frozen --group selfcheck python -m selfcheck --workspace $(WORKSPACE) --manifest $(MANIFEST) --repo devtools --out out/selfcheck-dogfood --path 'selfcheck/**' --path 'tests/selfcheck/**' --path Makefile --path pyproject.toml
