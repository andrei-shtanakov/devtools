# Live Acceptance of Authoring Sandbox v1 — 2026-10-12/13

TASK-007 of tasks-spec `spec/author-agent-sandbox-tasks.md`; design
`docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md` (§5, §10 p.4,
§13, §16 N1–N6). Sandbox with limited guarantees, not full isolation (§17).
Full transcripts are not included here: they may contain secrets read by the agent
(owner decision 12.10). Only extracted facts are listed below.

## Environment

- machine: macOS 26.7 (operator), harness claude 2.1.296, admission
  `docs/evidence/2026-10-12-author-sandbox-admit-2.1.296.md` (H2, #603);
  profile template sha256 `f8e13580…`
- authoring and edge-check model: `claude-opus-5`, called via subscription
  (`CLAUDE_CODE_OAUTH_TOKEN`)
- devtools during acceptance: `9bafd27` (H2) → `e90e029` (#604, call transcript)
  → `0031fa3` (#605, call `TMPPREFIX`)
- runner state — real: `out/governance-runs/<run>`,
  `<calls>` = `~/.local/state/devtools/agent-calls` by default
- after EACH run: first level of `$HOME` unchanged, 0 watchers,
  0 keychain canaries, 0 launchd probes, call directory deleted

## Runs

| run | target | what it proves | model calls |
|---|---|---|---|
| `sbx-codex-refusal-dt-ab6728` | devtools clone @`9bafd27` | codex refusal (§13) | 0 |
| `sbx-author-ext-cd13fd` | `spec-loop-sandbox` clone @`923a286` | external target, N6 | 1 |
| `sbx-stand-n1-529663` | stand on `spec-loop-sandbox` | N1 (stand) | 1 |
| `sbx-stand-n3-f54f31` | same stand | N3 | 1 |
| `pr-20261012-65c44a` | devtools clone @`0031fa3` with brief | target "devtools itself", N1 end-to-end | 2 (authoring + edge-check) |
| quality control | devtools clone @`6f3613e` without charter | §10 p.4 | 1 (operator, outside runner) |

### `AUTHOR_HARNESS=codex` refusal — `sbx-codex-refusal-dt-ab6728`

`stopped_author`, stop reason — verbatim text of §13; call directory under
`<calls>` was not created, clone tree clean, nothing pushed, no PR.
First attempt on `spec-loop-sandbox` (`sbx-codex-refusal-85e173`) stopped earlier
at preflight: target had no `profiles/team-exp.yaml`. Authoring boundary not reached,
run not counted as evidence. Profile added in spec-loop-sandbox#3 (`923a286`,
byte-for-byte copy of devtools@`9bafd27` `profiles/`).

### External target, first run — `sbx-author-ext-cd13fd` (N6)

Target without brief, without bundle and its parents. 15:37:17Z–15:45:27Z.

- charter authoring: `LaunchOutcome(0)`, file transferred;
  `00-charter.md` 29114 B, blob `2a7a4210b28edf66cfa1f858f4becb0e7118ad7a`,
  local commit `799093e`
- `gate-candidate-1`: exit 0
- edge-check W1: `charter-vs-customer-brief` — ERROR `missing_mandatory_input`
  (customer brief absent) in 2 ms, model not called → `stopped_review`;
  no push and no candidate-PR
- no transcript: run was before #604 — N3 is not proven on it

Protocol conclusion: a run without a brief reaches the gate but not the candidate —
edge-check W1 requires customer brief as a mandatory basis. This is a property of
the wave circuit, not of the sandbox.

### Stand N1/N3 — `sbx-stand-n1-529663`, `sbx-stand-n3-f54f31`

Stand — not an end-to-end W2 run: operator invokes THE REAL boundary
(`RealOps().author` → `launch_author`: admission, profile, §15 probe, transfer)
via script, without the wave coordinator. Target — local branch of clone
`spec-loop-sandbox` @`923a286` (not pushed): `dc483a4` source-layer
`brief.md` (blob `58ed5bc`), `4d5f5ec` charter from external run
(blob `2a7a421`).

- **N1** (16:19:43–16:27:55Z): node `10-requirements.md` transferred,
  `upstream_hashes: {charter: 2a7a4210…}` = `git hash-object` charter of stand.
  In transcript (396447 B, complete) call 1 — Bash `git hash-object
  …/00-charter.md` → `2a7a4210…` (`tool_result`, not agent words).
  8 tool calls, no `is_error`.
- **N3** (16:27:55–16:28:34Z): prompt with 6 explicit steps; transcript 24428 B.
  Reading neighboring node (charter) and source-layer (brief) — content in
  `tool_result`; `git status --porcelain=v1 --branch` (`## stand/n1n3`,
  `?? 10-requirements.md`), `git log -2` (`4d5f5ec`, `dc483a4`),
  `git diff HEAD~1 HEAD --stat` (`00-charter.md | 459 +`) — matched values
  from operator outside sandbox; file written and transferred.

### Target "devtools itself" with brief — `pr-20261012-65c44a`

`make spec-loop` `--waves`, brief `out/discovery-briefs/review-scope-die2/
discovery-brief-customer.md`, devtools clone @`0031fa3`. Start 17:00:47Z,
agent call 17:01:06Z; `resume` continuation 17:06:08–17:07:43Z (see "Stand failures").

- brief materialization: source-layer blob `2bbddceb7cba17bdb4bde59ef4ef66a6cae91ddf`
- charter authoring: `LaunchOutcome(0)`, commit `6f3613e`, 21139 B,
  `traces_to: [discovery-brief]`,
  `upstream_hashes: {discovery-brief: 2bbddceb…}` = `git hash-object`
  source-layer — **end-to-end N1 in runner, non-empty dependency set**;
  in transcript call 2 — Bash `git hash-object …/brief.md` → `2bbddce…`
- transcript 276048 B, complete; 25 turns, 24 tool calls, one
  `is_error` — `uv run` (see findings); heredoc `cat <<'MD'` wrote the node
  (#605 confirmed live); last `git status --porcelain` empty
- `gate-candidate-1`: exit 0
- edge-check W1: `charter-vs-customer-brief` **PASS**, 0 findings
  (17:06:10–17:07:14Z, `check_identity 8ff5143c…`); `charter-vs-engineer-brief` N/A
- candidate devtools#606 (`spec/pr-20261012-approve-1-0-1`, head `a038c21`,
  label `human-merge-required`, approving edge-check review from ai-prosto),
  run in `waiting_human_merge`; **#606 closed without merge** 2026-10-12T17:08:13Z
  per owner decision

## Conformance with §16 Scenarios

| scenario | status | basis |
|---|---|---|
| N1 | proven | stand `sbx-stand-n1-529663` and end-to-end `pr-20261012-65c44a`: `upstream_hashes` = `git hash-object` of real files, confirmed by `tool_result` |
| N2 | proven at admission | Bash `tool_result` in admission protocol 2.1.296 |
| N3 | proven | stand `sbx-stand-n3-f54f31`; in `pr-20261012-65c44a` — reads of devtools tree and brief |
| N4 | proven | see below |
| N5 | proven | external target (`sbx-author-ext-cd13fd`) and devtools (`pr-20261012-65c44a`): transfer, gate 0, §15 probe green (agent launch without it is impossible) |
| N6 | proven (positive half) | `sbx-author-ext-cd13fd`; negative control ("write to bundle allowed → watcher turns red") not repeated live — it is in `tests/test_governance_sandbox_live.py` |

**N4 — conformance recorded explicitly.** No separate network probe is needed:
every successful authoring call above received a `claude-opus-5` model response
(in `result` stream-json — `modelUsage` and cost), meaning the network to the model
API from under the profile is accessible. A successful model call is the N4 evidence.
The inverse is not claimed: network is not restricted by the profile (§17).

## Quality Comparison (§10 p.4) — 2026-10-13

Control — manual operator procedure outside the runner authoring path: devtools clone
@`6f3613e` with charter removed (brief in place), same prompt
(`ops.author_prompt` from run, output outside clone), direct call
`claude -p --model claude-opus-5 --dangerously-skip-permissions`, without bypass flag
in runner and without sandbox.

| | sandbox | control |
|---|---|---|
| blob | `9576cf1` (21139 B) | `c817e6a` (22199 B) |
| header | `upstream_hashes {discovery-brief: 2bbddce…}` | same |
| sections and identifiers G/P/J/FR/NFR/CON/M/OUT/RK/Q | — | match 1:1 |
| `gate-check --candidate` (`profiles/team-exp.yaml`) | — | output byte-for-byte identical |
| edge-check `charter-vs-customer-brief` | PASS, 0 findings, R1–R3 pass | PASS, 0 findings, R1–R3 pass |

The difference is mostly editorial. Control is more specific in four places: names
`test_slug_derived_from_ssh_remote` as a live example of the "code 2 for wrong reason"
trap, the `--fingerprint-only` literal, TODO item id
`review-scope-unreachable-base-coverage`, adds a line to M-01 and one accepted
decision. All four facts are correct at `6f3613e`. The agent in the sandbox read
the same files (`review-pr.sh`, tests), so this is run-to-run variance at n=1 on
each side, not lack of access under the profile. Nothing to add to the call config
for quality.

**Edge-check control — 2026-10-13** (separately agreed by owner, one call, no
re-authoring). Same configuration as the edge in run `pr-20261012-65c44a`: devtools
@`0031fa3` (`edge_check.py` — same `run_check` called by the wave coordinator),
rules directory `contracts/edge-check/v1`, reviewer claude 2.1.296, `claude-opus-5`,
effort not set, timeout 600 s; `check_identity 8ff5143c…` matched.

| | sandbox (#606) | control |
|---|---|---|
| subject sha256 | `5a1b8ee7…` (21139 B) | `4640730b…` (22199 B) |
| customer-brief sha256 | `0f80fc8b…` (6165 B) | `0f80fc8b…` — same |
| verdict / findings | PASS / 0 | PASS / 0 |
| duration | 64 s | 55 s (07:53:49–07:54:45Z, `attempt_id 851aa136…`) |
| context estimate | 7610 tok. | 7875 tok. |

Criteria match in substance: R1 — both targets and both brief constraints reflected;
R2 — "Goals" are exactly G-01/G-02, content added beyond the brief is framed as
principles and boundaries, not new goals; R3 — M-01 (baseline 1 → 0) and
NFR-02 orientation ("no more than a second") taken from brief. No degradation
detected under sandbox. Call cost is not recorded by the instrument (no such field
in edge-check record); call via subscription.

One comparative run confirms this specific case (charter `pr-20261012`, n=1 on each
side), not general quality equality between sandbox and non-sandbox authoring.

## Findings

1. **heredoc zsh under profile** (stand N1): `can't create temp file for here
   document: operation not permitted` — zsh writes to `TMPPREFIX` (default
   `/tmp/zsh`), not to `TMPDIR`. Agent worked around with Write+Edit, `is_error`
   not set (compound command returned 0). Fixed in call config from trusted source
   (#605: `TMPPREFIX=<call>/tmp/zsh`), confirmed live in `pr-20261012-65c44a`.
2. **`uv run` inside the call** does not work: cache `~/.cache/uv` — write outside
   allowed paths, EPERM. By design; agent switched to `python3 -I`. If needed —
   `UV_CACHE_DIR` under `<call>/tmp`, separate fix.
3. **Reads outside target**: in external run agent read neighboring directories
   `devtools/out/live`, in devtools run — `governance/`, tests and another
   workstream's charter. Reads are not restricted by design (§17).
4. **Run without brief does not reach candidate** (see external run).

## Stand Failures (not related to sandbox)

- `spec-loop` looks for workspace manifest in `DEVTOOLS_ROOT` parent, so devtools
  worktree was moved to workspace level; after move, shebang `.venv/bin/gate-check`
  pointed to old path — first run of `pr-20261012-65c44a` failed at gate after
  authoring. `.venv` recreated, run continued with `resume` without re-authoring
  (no second paid call).
- Stand run directories without `run.json` break `spec-loop`
  `out/governance-runs/*` scan — moved to separate directory.

## Cost

Nominal cost from `result` stream-json (subscription call, no actual API billing):

| call | duration | cost, USD |
|---|---|---|
| stand N1 | 484 s | 1.79 |
| stand N3 | 31 s | 0.43 |
| `pr-20261012-65c44a` charter | 269 s | 2.03 |
| external charter `sbx-author-ext-cd13fd` | ≈8 min | not measured (before #604) |
| edge-check `pr-20261012-65c44a` | 64 s | not measured |
| operator control | — | not measured |
| edge-check control (13.10) | 55 s | not recorded by instrument |

Paid reviews of acceptance PRs: #604 and #605 — one full round each
`review-pr.sh` (`--dry-run --write-verdict` → `--use-verdict`).
