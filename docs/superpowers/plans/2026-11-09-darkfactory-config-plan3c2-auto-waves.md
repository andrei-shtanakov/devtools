# DarkFactory config — plan 3c-2: auto waves, verdict in journal

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** in a `test` run waves W1–W5 proceed without human intervention: edge-check is published
as a comment, verdicts (head + fingerprint/hashes) are written to the run journal, candidate-PR is
merged by the runner itself via `human-merge.sh` with the named skip "human act not required (test)",
finalize is merged by the agent with the skip "actor class not applicable (test)"; targets from
`targets.toml` outside `workspace.root` work in scripts.

**Precise outcome:** a `test` run from a signed brief reaches `completed` (S8 after W5) without
human actions, on a repo whose target branch rules do not require a review. Tasks and
`spec-runner run` — plan 3c-3. `strict` is unchanged.

**Architecture:** decisions — per `state.mode` of the run (run entry already compared it with config).
Review transport in `review-pr.sh` is already comment-based (3c-1, devtools#720); the runner reads
the verdict from the last agent review's marker (`ops.latest_review_body`) and writes it to the
journal operation. Candidate merge — existing `human-merge.sh` (its test branch already allows one
account). All files — not authority-root: PR merged by agent without bypass flag.

**Tech Stack:** Python 3.12 (uv), pytest.

**Spec:** `docs/superpowers/specs/2026-11-07-darkfactory-config-design.md` §5.3 §3, §7
("positive verdict is required… on the current head, recorded in the journal"), §8, §5.3 paragraph 1.
Plan 3c-1: `docs/superpowers/plans/2026-11-09-darkfactory-config-plan3c1-transport-act-mode.md`.

## Implementer decisions (verify with owner)

1. **Candidate merge in `test`** — the runner calls `human-merge.sh <repo> <pr> --expect-head <head>`
   immediately after publishing edge-check, if the edge verdict is positive and recorded. `merge-pr.sh`
   (candidate glob — refusal) is not touched.
2. **Node signing.** Node frontmatter envelope (`status, approved_by, approved_at`) is unchanged:
   `approved_by` = actual merger (`accounts.human`). The note "human act not required (test)" —
   operation field `act_skip = "test"` and a line in output; run mode `test` in
   `run.json`. No synthetic "human approve": that field is never written.
3. **Finalize in `test`:** `finalize_merge_policy(target_dir, mode="test")` skips the Safety
   axis (actor class) with reason "actor class not applicable (test)"; the Authority axis (`Merge: human`
   in target's CLAUDE.md, ecosystem) remains. `_missing_approving_review` in `test` instead of
   "APPROVED in forge review" requires a successful finalize-PR attestation recorded in the journal on
   its current head (scope attestation, `review_exit == 0`).
4. **Verdict in journal** — function `review_verdict.parse_marker(body) -> ReviewVerdict | None`;
   negative/absent/wrong-head verdict — stop with named reason, not success.
5. **`FLEET_ROOT`:** `Ops.review`/`Ops.merge`/`Ops.human_merge` accept optional
   `target_dir`; if set and outside `workspace.root`, the script receives
   `FLEET_ROOT=<parent>` and the directory name as `<repo>`.

## Global Constraints

- `strict`: existing tests stay green without changing expectations; no new forge calls on the strict path.
- Mode — `state.mode` of the run; unknown value treated as `strict` (comparison `== "test"`).
- Do not touch authority-root/harness paths (`governance/act_*`, `review-pr.sh`, `merge-pr.sh`,
  `human-merge.sh`, `governance/df_config.py`, `policy_rule.py`…); check:
  `python -c "from governance import authority_root"` — PR must not touch them.
- Named skips — verbatim: "human act not required (test)", "actor class not applicable (test)";
  in output AND in journal operation.
- Full suite — once at the end of the branch, with `PYTHONPATH=<…>/steward/src`; tests that
  skip without steward must run with it.
- Lines ≤ 88, ruff + pyrefly, docstring for public functions; CI — Linux (`darwin_only` where needed).

## Review Focus

1. Edge-check in `test` with verdict FAIL → candidate not published/merged, run `stopped_review` with reason (Task 1).
2. Candidate PR head moved between publish and merge → `human-merge.sh` fails (`--expect-head`), run stops with named reason, doesn't merge a foreign head (Task 2).
3. Last agent review on finalize-PR — `verdict=request-changes` or marker of a different head → finalize not merged (Task 1/3).
4. Target from `targets.toml` outside `workspace.root`: `review-pr.sh`/`merge-pr.sh`/`human-merge.sh` find the checkout (Task 3).
5. `resume` of a `test` run on the same head after stopping → recorded verdict is used, paid call not repeated (Task 1).

---

## PR (devtools, agent without bypass flag): Tasks 1–3

Branch `feat/df-config-3c2`.

### Task 1: review and edge-check verdict in journal; edge-check as comment in `test`

**Files:**
- Create: `governance/review_verdict.py`
- Modify: `governance/edge_check/publish.py` (`publish_wave` ~157-236: event, dedup)
- Modify: `governance/runner.py` (`_step_edge` ~3857: record head and input hashes; `_finalize_wave` ~1210: record attestation verdict)
- Test: `tests/test_governance_review_verdict.py` (new), `tests/test_edge_check_publish.py`, `tests/test_governance_runner*.py` (where `_step_edge`/`_finalize_wave` are tested)

**Interfaces:**
- Produces: `@dataclass(frozen=True) ReviewVerdict(head: str, fp: str, verdict: str)`;
  `parse_marker(body: str | None) -> ReviewVerdict | None` — exactly one marker
  `<!-- codex-terminal-review head=<40hex> fp=<hex> verdict=approve|request-changes -->` in the body,
  on the last line; otherwise `None` (zero/multiple markers, no `verdict=`).
- Produces: `record_review(state, key: str, verdict: ReviewVerdict) -> None` — writes to operation
  `state.ops[key]["verdict"] = {"head":…, "fp":…, "verdict":…}` and saves the ledger.
- Produces: `positive_on(state, key: str, head: str) -> bool` — recorded verdict `approve` on this head.
- Edge (`publish_wave`): in `state.mode == "test"` — `event="COMMENT"`; dedup "already published"
  by marker `ai-prosto-edge-check` and head on `COMMENTED`. Into candidate operation —
  `edge_verdict = {"head": <head>, "verdict": <PASS>, "inputs": <input hashes from records>}`.
  `strict` — `APPROVE`, as now.

- [ ] **Step 1: tests.** `parse_marker`: strict marker without `verdict=` → None; one test marker →
  values; two markers → None; marker not on last line → None. `publish_wave` in test →
  `ops.publish_review(event="COMMENT")`, repeat on same head does not publish a second time;
  strict → `APPROVE` (unchanged). `_step_edge`/candidate in test → `edge_verdict` recorded with
  head; FAIL → `stopped_review`, candidate not created. `_finalize_wave` in test: attestation rc 0 →
  `att_key` records `finalize_pr`, `review_exit=0` and finalize-PR head; resume on same
  head does not call `ops.review` again.
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** focused tests (with steward PYTHONPATH) — PASS.
- [ ] **Step 5:** commit `feat(runner): review and edge verdicts in the run journal; edge-check as comment in test`.

### Task 2: runner auto-merges candidate in `test`; actor class skip on finalize

**Files:**
- Modify: `governance/ops.py` (new `Ops.human_merge`, protocol + `RealOps`)
- Modify: `governance/runner.py` (`_step_candidate` ~3938-4057 tail with `_wave_pause`; connection with `_resume_wave`/`_finalize_wave`)
- Modify: `governance/approve_node.py` (`finalize_merge_policy(target_dir, *, mode="strict")` ~71; callers ~2384, ~2685 pass `state.mode`; `_missing_approving_review` ~2783)
- Test: `tests/test_governance_runner*.py`, `tests/test_governance_approve_node*.py`, `tests/test_governance_ops*.py`

**Interfaces:**
- Consumes: `review_verdict.positive_on`, `edge_verdict` (Task 1).
- Produces: `Ops.human_merge(repo_name: str, pr: int, sha: str, *, target_dir: str | None = None) -> int`
  — `sh human-merge.sh <repo> <pr> --expect-head <sha>` from devtools root; return code as-is.
- Produces: `runner.ACT_SKIP_TEST = "human act not required (test)"`,
  `approve_node.ACTOR_SKIP_TEST = "actor class not applicable (test)"`.

`test` behavior: after successful edge-verdict publication `_step_candidate` with
`state.mode == "test"` and `edge_verdict` with PASS on candidate head calls `ops.human_merge`; exit 0 →
operation field `act_skip = "test"`, output `ACT_SKIP_TEST`, then the same path `resume`
takes for a merged candidate (`_finalize_wave`), in the same call under the same lock; exit ≠ 0 →
`stopped_merge_refused` with code and retry command (`resume`). `finalize_merge_policy(..., mode="test")`
after the Authority axis returns `("agent", ACTOR_SKIP_TEST)` without reading Safety.
`_missing_approving_review` in `test` returns `None` if the journal has finalize-PR attestation with
`review_exit == 0` on the current PR head, otherwise — refusal with named reason.

- [ ] **Step 1: tests.** candidate in test → `human_merge` called with candidate head, `act_skip`
  recorded, `ACT_SKIP_TEST` in output, then finalize and next wave; head moved (`human_merge`
  returned 3) → `stopped_merge_refused`, finalize not started; strict → previous pause `waiting_human_merge`,
  `human_merge` not called. `finalize_merge_policy` test → `("agent", ACTOR_SKIP_TEST)` with
  authority `agent`, `("human", …)` with `Merge: human`; strict — unchanged.
  `_missing_approving_review` test: record with rc 0 on head → None; record on old head → refusal.
  End-to-end: test run W1→W5 with fake ops reaches `completed` without `waiting_human_*`.
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** focused tests — PASS.
- [ ] **Step 5:** commit `feat(runner): auto-merge candidates in test mode; actor class skipped on finalize`.

### Task 3: `FLEET_ROOT` for targets outside `workspace.root`

**Files:**
- Modify: `governance/ops.py` (`review`, `merge`, `human_merge` — optional `target_dir`; shared helper for env/argument)
- Modify: `governance/runner.py`, `governance/approve_node.py` (callers pass `state.target_dir`)
- Test: `tests/test_governance_ops*.py`

**Interfaces:**
- Produces: `ops.script_target(repo_name: str, target_dir: str | None) -> tuple[str, dict[str, str]]`
  — `(name for script, extra env)`: `target_dir` None or inside `workspace.root` → `(repo_name, {})`;
  otherwise → `(Path(target_dir).name, {"FLEET_ROOT": str(Path(target_dir).parent)})`.

- [ ] **Step 1: tests.** `script_target` — both cases; `RealOps.review(..., target_dir=<outside root>)`
  launches script with `FLEET_ROOT=<parent>` and directory name (mock `subprocess.run`); without
  `target_dir` — argv and env unchanged.
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** focused tests — PASS; then full suite (controller).
- [ ] **Step 5:** commit `feat(ops): FLEET_ROOT for targets outside workspace.root`.

**Merge PR:** review per budget → `merge-pr.sh` by agent (authority-root not touched).
