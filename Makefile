# ============================================================
#  Makefile — дружелюбные алиасы поверх repos.sh / drift-checker.
#  Живёт в devtools/; цели работают над workspace-родителем.
#  Запуск:  make            (= make help)
#           make status / fetch / pull / dirty / branches
#           make bootstrap  (uv sync + cargo build)
#           make drift      (проверка вендоренных контрактов)
#           make morning    (fetch + status + inbox — утренний ритуал)
# ============================================================
SHELL := /usr/bin/env bash

# Корень workspace и манифест командного воркспейса (SSOT набора — дом в
# зонтике, не в devtools). Переопределяются для ephemeral-workspace:
#   make plan-check WORKSPACE=/path/to/ws [MANIFEST=/path/to/manifest.toml]
WORKSPACE ?= ..
MANIFEST ?= $(WORKSPACE)/ai-orchestrators-workspace/workspace-manifest.toml

.DEFAULT_GOAL := help
.PHONY: help status fetch pull dirty branches bootstrap drift conformance catalog-fixtures graph-drift plan-check plan-check-selftest todo-context todo-work plan-check-fixture inbox issues morning evening snapshot fleet-report today salvage config-policy install arch-freshness arch-freshness-read behaviour-run spec-loop behaviour-console behaviour-tasks brief-propose brief-approve accept-pr preflight edge-check selfcheck selfcheck-dogfood criteria-close conductor sandbox-admit act-barrier

help:
	@echo "Цели:"
	@echo "  make status      — ветка / ahead-behind / грязь по каждому репо"
	@echo "  make fetch       — git fetch --all --prune везде"
	@echo "  make pull        — git pull --ff-only по текущей ветке (грязные пропускает)"
	@echo "  make dirty       — показать только репо с незакоммиченным"
	@echo "  make branches    — сводка веток"
	@echo "  make bootstrap   — uv sync (python) + cargo build (arbiter)"
	@echo "  make drift       — diff вендоренных obs.py и report_benchmark schema"
	@echo "  make conformance — agent-id caталог ↔ ATP/arbiter/Maestro (ADR-ECO-003)"
	@echo "  make catalog-fixtures — SSOT conformance-фикстуры каталога: expectations + manifest (devtools#43)"
	@echo "  make graph-drift — граф prograph ↔ карта интеграций registry"
	@echo "  make plan-check  — cross-repo TODO/@blocked_by граф (uv + Python 3.12; WORKSPACE=/path для другого workspace)"
	@echo "  make plan-check-selftest — самопроверка политики чекера, без workspace"
	@echo "  make plan-check-fixture  — вердикт чекера на синтетическом workspace (clean=0, stale=1)"
	@echo "  make inbox       — входящие кросс-репные запросы (issues с лейблом inbox; uv + Python 3.12)"
	@echo "  make todo-context ARGS='--repo <r> --id <id>' — context-pack по одному пункту TODO (тело, эпик, граф, доки; --json, --issues)"
	@echo "  make todo-work ARGS='--repo <r> --id <id> [--mode execute]' — прогон одного пункта; execute только при execute_allowed"
	@echo "  make issues      — TUI всех открытых issues: группировка, выбор, отдельные tmux workers (uv + Python 3.12)"
	@echo "  make morning     — fetch + status + inbox (утренний ритуал; uv + Python 3.12)"
	@echo "  make evening     — вечерний чек: незакоммиченное / фича-ветки / незапушенное"
	@echo "  make snapshot    — полный JSON состояния флота (github-checker snapshot)"
	@echo "  make fleet-report— markdown-отчёт о флоте в stdout (fleet_report.py)"
	@echo "  make today       — что изменилось с полуночи: коммиты + незакоммиченное"
	@echo "  make salvage     — salvage-скан: orphan worktrees / ветки без PR / unpushed default / stale locks (пусто = чисто)"
	@echo "  make config-policy — сверка конфигов spec-runner флота с политикой contracts/fleet-config-policy (пусто = соблюдено и защита доказана; 1 — отклонения; 3 — соблюдено, защита не подтверждена)"
	@echo "  make install     — доклонировать недостающие репо набора по манифесту зонтика"
	@echo "  make release-drift — набор из манифеста зонтика ↔ факт на диске"
	@echo "  make arch-freshness       — локальная диагностика drift/freshness арх-evidence (вахта — CI steward)"
	@echo "  make arch-freshness-read  — читатель локального статуса: просрочка ⇒ unknown (exit 2)"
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
	@echo "  make behaviour-tasks ARGS='--run-id … --approve-node <node-id>' — approval of a bundle node: candidate-PR → merge BY A HUMAN (this is the act; make human-merge ARGS='<repo> <pr>' is the same act as a command WHERE the PR has an approving review: the command does not bypass branch protection and has no --admin — devtools#277) → the same command again adds the signature by a finalize-PR and by default merges it by the agent (ADR-ECO-011 D5; a human merge of finalize is the setting 'Мерж: человек' in the target's CLAUDE.md). The only road of a node to approved (§I12); the order is topological, the delivery only checks the approval"
	@echo "  make behaviour-tasks ARGS='--run-id … --legacy-bundle=3' — the exact set charter+requirements+behaviour-spec, without design/acceptance/decomposition (WS-SMOKE-001, non-conformant against team-exp); =4 — + design, without acceptance/decomposition; =5 — + decomposition, without acceptance (a bundle from before the rollout of the acceptance node, decomposition pins only design); without the flag — the full DAG (+ acceptance, decomposition pins design and acceptance); the directory contents must match EXACTLY"
	@echo "  make act-barrier ARGS='--product owner/repo [--attest-drained <installation>]… [--confirm-resolved <pr>]… [--invalidate <pr>] [--json]' — the migration barrier of the review/v1 act (§10): live requests without a marker by the forge and the ledgers; exits 0 — empty and complete, 1 — there are live ones, 2 — the invalidation is rejected, 3 — incomplete (human context)"
	@echo "  make accept-pr ARGS='--repo <r> --pr <n>' — acceptance of a spec-runner integration-PR: review → checks → DarkFactory merge"
	@echo "  make preflight ARGS='--repo <r>' — преflight перед прогоном spec-runner: конфиг-эталон / insteadOf / state-DB / live-smoke"
	@echo "  make selfcheck ARGS='[--repo r | --all] [--sched-dir ~/Library/LaunchAgents] [--judge [--judge-max N] [--judge-model M]]' — самодиагностика: баги, мёртвое, дубли, LLM-вызовы (отчёт в out/selfcheck/)"
	@echo "  make selfcheck-dogfood — тесты selfcheck с обязательными инструментами + прогон на собственном пакете"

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

# Локальная ДИАГНОСТИКА. Авторитетная вахта — scheduled-workflow
# arch-evidence-freshness в steward (переход launchd→CI завершён 2026-08-08;
# независимый читатель свежести runs — robin-runtime#42).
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
