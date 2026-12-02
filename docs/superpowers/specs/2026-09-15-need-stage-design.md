# E2: Need stage invoked by run — `spec-loop --need`

Date: 2026-09-15. Status: accepted (owner, 2026-09-15, after revision 3).
Revision 7 (2026-10-08) — **engineer route** (§11): owner variant A — engineer
as a separate run, D2/D5 preserved, no new state machine; customer
`--brief-only` → terminal `brief_ready`; act of approving the customer-brief — merge
of a brief-PR (brief + approval request) by a human account, mirror — `discovery approve`
(discovery#57); origin evidence — only forge facts. Approved
by the owner 2026-10-08 as the basis for planning. Review history: five rounds
of local Codex review; fifth round — one finding; fixed in rev 6, no separate
repeat round. At implementation T21c (§11.7) tests the real adapter against forge responses.
Request to neighbor — discovery#63 (§11.9).
Revision 7 clarification (2026-10-08, owner decision on plan review, finding A3): run lock file —
`<RUNS_ROOT>-locks/<run_id>.lock`, not `run_dir/.lock`
(§11.4.5): lock is acquired before the run directory is created, and a crash between acquisition
and reservation leaves no directory without `run.json`, which `find_runs`
must treat as a corrupt ledger. The rule "unreadable ledger — refusal" does not change.
Revision 6 (2026-09-20) — §9 split into three criteria per owner decision:
the proven half is no longer held unacknowledged because of the unproven one.
Basis — `prograph-vault/authored/notes/2026-09-20-pipeline-and-polygon-decisions.md`,
decision 1.
Revision 5 — clarifications from review PR #244 incorporated, customer route implemented
(PR #246, branch feat/need-stage).
Revision 4 — per terminal review #244: role — declaration (role check only
at attach), repeat after `--new-run` with `--run-id`, `--need` against a run without
`interview` — refusal, render determinism confirmed (`generated_at = created_at`).
Revision 3 — `status` 20 from `stopped_interview` returns to `waiting_interview`;
crash-window without tmp and without `brief.md`; §7 clarification on `start`/`status`/`brief`.
Revision 2 — from owner spec review (four
gaps: stop without session, table totality, `--new-run --ws-id`, conditionality of
need-flags; minor: canonical synthetic envelope, hint on disappeared
session, smoke over the full bank, `upstream_blob` algorithm). Design agreed section
by section in session 2026-09-15; owner decisions recorded below.
Source: approved plan
`prograph-vault/authored/notes/2026-09-13-pipeline-interview-to-implementation-plan.md`,
§3 E2 and §4 (Need only with a real stakeholder; only the brief is published;
window before brief — accepted local exception). Executable items —
`TODO.md` `@id:spec-loop-need-stage` (customer) and
`@id:spec-loop-need-engineer-route` (engineer; wait on discovery#49 lifted
2026-09-18 — see §5.6 correction).

## 1. Goal and boundary

`make spec-loop` receives input `--need`: the Need stage (discovery interview)
is launched **by the run**, the run can pause waiting for a human and
resume with a repeat of the same command, and the received brief enters the pipeline
exactly via E1. This closes the trigger for which discovery
received a runtime: "invocability of the stage by a run".

The author ≠ execute boundary is preserved: discovery conducts the interview and authors
the brief; devtools calls its public CLI, stores session coordinates, retrieves
the brief and opens the pipeline. spec-loop **does not wrap** the response protocol
(owner decision, variant A): on pause it prints the exact command
`discovery answer …` and exits; the human gives the response in their own terminal.
Direct writes to `$DISCOVERY_HOME` and reads of private `header.json`
are excluded.

Two plan routes: internal (engineer frame) and external (customer). Frame
is a call parameter, not a logic branch: one state machine, differing in
`start` argv and input preflight.

## 2. Owner decisions (2026-09-15)

| # | Decision |
|---|---|
| D1 | Variant A: spec-loop drives `start → status → brief`, responses — human via `discovery answer`; B (response wrapper) not introduced, C (interactive) excluded |
| D2 | `--frame customer\|engineer` explicit, no default; customer without `--traces-to`, engineer requires `--traces-to <approved customer-brief>`; C (two interviews in one run) not introduced |
| D3 | `--stakeholder <role>` mandatory: operator declaration in `run.json`, substituted into the response command; without it refusal before state change with hint `--brief` |
| D4 | Approach 1: stage inside the runner, `waiting_interview` — full persistent state; before the brief is ready, branch, worktree and authoring are not created |
| D5 | The resulting brief remains `status: draft`, no separate approval-stop. Honestly: bundle-PR merge and §I12 approve governance nodes, not the discovery source; brief is not automatically made `approved`. If a customer-brief later becomes an upstream for engineer — a separate explicit approval act, a separate TODO loop. Loop created 2026-09-20: `TODO.md` `@id:discovery-brief-approval-act` (act and signing location — owner decision). **Revision 7:** act — merge of brief-PR in form §11.3 (brief + `approval-request.yaml`) by a human account; mirror — `discovery approve` via `make brief-approve` (§11.5) |
| D6 | Engineer route until discovery#49 fail-closed before run-id; customer route fully functional. **From 2026-09-18 the wait is over** (discovery#50 delivered upstream acceptance and caller-assigned session id): refusal remains correct, but its reason is "not implemented", not "waiting for neighbor"; `ENGINEER_BLOCKED` text is updated along with route implementation (`TODO.md` `@id:spec-loop-need-engineer-route`). **Revision 7:** route — per §11; `ENGINEER_BLOCKED` and port refusal on non-empty `upstream_path` are removed |

## 3. Interface

```
make spec-loop SUBJECT='…' REPO=… \
  ARGS='--need --frame customer|engineer --stakeholder <role> \
        [--traces-to <file>] [--session <id>] [--new-run]'
```

Preflight — entirely before run-id, before ledger, before any neighbor call. All
need-specific flags (`--frame`, `--stakeholder`, `--traces-to`,
`--session`, `--new-run`) **exist only together with `--need`**: without it
any of them — refusal; existing runs (`--brief`, legacy without source)
are unchanged.

- `--need` and `--brief` are mutually exclusive.
- With `--need`: `--frame` is mandatory, no default.
- With `--need`: `--stakeholder` is mandatory. Refusal without it names the owner rule
  ("Need stage is launched only with a real stakeholder") and
  the route via `--brief`. Value is only recorded — it is a declaration,
  not a machine check.
- **customer**: `--traces-to` is forbidden (extra input — refusal, not ignored).
- **customer, revision 7**: `--brief-only` (only with `--need --frame customer`) —
  after publishing the brief, terminal `brief_ready` instead of S1 (§11.2).
- **engineer, revision 7**: interface and preflight — §11.4.1–§11.4.2 (`--traces-to`
  from operator goes to neighbor as `--upstream <durable upstream.md>` without `--traces-to`;
  `--approval-pr <n>` is mandatory; launching alongside a customer run —
  `--new-run --ws-id`). The paragraph below is history before revision 7.
- **engineer** (before revision 7): exactly one `--traces-to <file>`. Preflight: gate pass;
  `interview.frame: customer`; **explicit check of `status: approved`** (the
  `inspect_brief` for a customer-brief has none — it is checked only when
  parsing an engineer-brief, `brief_input.py:158`); portability of reference (same
  check as in E1). Three things are explicitly separated: the operator's original file;
  durable copy `run_dir/brief-input/00-discovery/<basename>` with hash in
  `interview.upstream_blob`; portable `traces_to` that discovery
  will write in the resulting brief and that E1 will resolve relative to the brief itself in
  the same directory. **Until discovery#49 the route refuses before run-id** with
  text "engineer route awaiting discovery#49" (D6): discovery resolves
  `traces_to` only inside the session directory (`_resolve_ref` in vendored
  `gate_check`), there is no public way to accept an upstream.
- `--session <id>` — recovery only (§5.3). `--new-run --ws-id <fresh-id>` —
  §5.4; `--new-run` is mutually exclusive with `--run-id` and `--session`.
- Repeat command finds the run by (repo, subject), as now. Repeat with
  different `--frame`/`--stakeholder`/`--traces-to` with a ledger in
  `waiting_interview` or `stopped_interview` — refusal: interview coordinates
  are fixed at start; to change them — `--new-run`.
- `--need` with a found run where `interview is None` (created via
  `--brief`, legacy without source, or restored from GitHub by
  bundle-PR) — refusal with hint `--new-run --ws-id <fresh-id>`: such a
  run had no Need stage and cannot have one.

## 4. State

`RunState.interview: dict | None`:

| field | value |
|---|---|
| `session_id` | discovery session id; `None` before successful `start` |
| `frame` | `customer` \| `engineer` |
| `stakeholder_role` | D3 declaration; substituted into `--role` |
| `target` | `repo_slug` of target — what goes into `discovery start --target` and stands in H1 of the brief |
| `traces_to` | portable reference (relative name) or `null` |
| `upstream_blob` | git-blob SHA-1 of durable copy of upstream (`blob_sha1_bytes`, same algorithm as `source_blobs` E1) or `null` |
| `brief_rel` | `brief-input/00-discovery/brief.md` |
| `started_at`, `completed_at` | timestamps; `completed_at` = moment of `state.brief` |
| `brief_only` | revision 7: customer `--brief-only` (§11.2); interview coordinate |
| `brief_blob` | revision 7: git-blob of published `brief.md` of customer run in `brief_ready` |
| `approval` | revision 7, engineer: `{repo, pr, dir, merge_commit, approver, approved_at, self_hash, act_policy_sha}` — for reporting; on rechecks derived from forge (§11.4.2) |

There is **no** `source_pin` in the state: the public envelope does not carry it.

Statuses: `waiting_interview` and `stopped_interview` — both persistent.
Revision 7: `brief_ready` — terminal status for customer `--brief-only` (§11.2); for
engineer `session_id` = `s-<run_id>-e` is written **before** `start` (§11.4.5).
Operations: `interview-start`, `interview-brief` — write-ahead, like the rest.
Before `completed_at` `_step_branch` is not reached: no branch, no worktree, no
authoring.

## 5. Transitions

### 5.1. Table by discovery codes

Codes — public discovery contract (README "What a caller reads"):
`1 > 2 > 20 > 10 > 11 > 0`.

The table is total: each call has a defined outcome for each of the six
codes; synthetic 1 (§6) is handled like 1.

| Call | Code | Transition |
|---|---|---|
| `start` | 20 | `session_id` (from `next_action.session_id`) recorded, `interview-start` → `completed`, run → `waiting_interview`; print `next_action` and response command |
| `start` | 0, 10, 11 | impossible form for `start` (empty session cannot be `complete`); envelope without `next_action` does not carry `session_id` ⇒ like 1: `stopped_interview`, `interview-start` remains `started`, `session_id is None` |
| `start` | 1, 2 | `stopped_interview`; `interview-start` remains `started`, `session_id is None`; S1 is not invoked |
| `status` (repeat) | 20 | from `waiting_interview`: state unchanged (`run.json` byte for byte); from `stopped_interview` (10/11 or 1/2 earlier): status → `waiting_interview`; in both cases print `next_action` and response command, spec-loop — code 0. For any `status`/`brief` → 20 `next_action.session_id` must match the recorded one; incomplete `next_action` or foreign id — fail-closed stop |
| `status` | 0 | `interview-brief` → `started`; `discovery brief --out <run_dir>/brief-input/00-discovery/.brief.tmp`; **`brief` code — by `brief` rows below** |
| `brief` | 0 | `inspect_brief` of full source-layer on tmp, check brief coordinates — **only** H1, `interview.frame`, `traces_to` (criterion — as in E1 and §5.3: customer — without path elements, engineer — exactly one path element equal to recorded `interview.traces_to`; participant roles not checked: `--stakeholder` — declaration, D3; second legitimate interview participant is lawful), `os.replace` → `brief.md`, `state.brief`, `completed_at`, `running`; then S1 via E1 |
| `brief` | 20 | neighbor is awaiting a response again (a question appeared between `status` and `brief`): run → `waiting_interview`, tmp deleted, no publication; `interview-brief` reset; print response command |
| `status`/`brief` | 10, 11 | `stopped_interview`; `findings`/`readiness_findings` → `run_dir/interview-findings.txt`; tmp deleted; print template `discovery answer --session <id> --role <role> --question <QUESTION_ID> --supersede --file <answer.yaml>` — `question_id` is substituted by the human, not derived from findings; spec-loop — code 1 |
| `status`/`brief` | 1, 2 | `stopped_interview` with `operation.reason`; coordinates and `session_id` unchanged; tmp deleted; code 1 |
| `brief` 0, but tmp fails `inspect_brief` or coordinate check | — | `stopped_interview`; tmp does not become `brief.md`; S1 is not invoked |
| recorded session disappeared (`status` → 1 with reason about session) / tmp unreadable | — | `stopped_interview`, fail-closed: session is not recreated or searched; id replacement is forbidden (§5.3), so hint — "restore the same session `<id>` in `$DISCOVERY_HOME` and repeat" or `--new-run --ws-id <fresh-id>` |

`status` invariant: **replay-safe, not read-only**. `status` calls
`_issue_if_needed` and may append `question_asked` to the journal, but on an already
issued pending question a repeat does not create duplicate events (check
`question_id not in events`). Therefore `status` can be called any number of times,
and our transition happens only on a code change.

### 5.2. spec-loop dispatcher

| ledger status | action | exit code |
|---|---|---|
| `waiting_interview` | check coordinates → `runner.resume` → remained `waiting` | 0 (print response command) |
| `waiting_interview` | … → moved to `running` | continues as now |
| `stopped_interview`, `session_id` recorded | check coordinates → `runner.resume` (normal `status`) → remained `stopped` | 1 (findings, response template) |
| `stopped_interview`, `session_id` recorded | … → `waiting`/`running` | as above |
| `stopped_interview`, `session_id is None` (orphan after `start` ≠ 20) | discovery **not invoked**; print recovery command `… --session <id>` and `--new-run --ws-id <fresh-id>`; after successful attach — normal `status` on the same call | 1 |

Revision 7: `brief_ready` — without `resume`, print next step (`make
brief-propose`), code 0; run lock occupied (§11.4.5) — code 1. New reasons
for `stopped_interview` in the engineer route — §11.4.3–§11.4.5.

Today `_report_state` for `stopped_*` does not call `resume`; for
`stopped_interview` this changes explicitly — interview stop is resumable.

The row "1 (findings, response template)" — in practice the two cases differ by
the presence of a findings file (`run_dir/interview-findings.txt`, §5.1: written
only on 10/11). If the file exists, its path and the response template are printed.
If `stopped_interview` came from code 1/2 (findings file not written — §5.1),
there is no findings path to print: instead a recovery hint is printed
"restore the same session `<id>` and repeat, or `--new-run --ws-id <fresh-id>`" —
the same form as for the orphan above.

The distinction works only while the file describes the stop of the CURRENT attempt,
so deletion is bound not to the transition 20 (as the first revision of the table said),
but to entering the stage: `_step_interview` removes the file before any
discovery call (devtools#247). There is no list of invalidating transitions
here intentionally — it is incomplete by construction: the shortcut
`_interview_poll` → `_interview_publish` (after brief 10/11 op
`interview-brief` is already not `new`) does not go through response parsing at all.
The orphan is checked before findings: while there is no session, there is no one to answer them.

Printed commands are built via `shlex.quote` (role with spaces,
paths with spaces).

### 5.3. Recovery: `--session <id>`

Orphan state: `interview-start == started`, `session_id is None` (process died
between the `start` call and the write). Only in this state is
`--session <id>` allowed; with a recorded `session_id` — refusal, session replacement
is impossible. Attachment is fail-closed by **the actual brief form**
(private `header.json` is not read): `discovery brief --out <tmp>` — artifact
is legitimately written at codes 0, 10, 11 and 20, all four are acceptable for checking;
1 and 2 — attachment refusal. Then:

- exact equality of the H1 string with `# Discovery Brief — {target} ({frame}-frame)`
  (`render.py:371`);
- `interview.frame == frame`; `traces_to` — as in E1 (customer: without
  path elements among `traces_to` entries, i.e. without strings like `*.md`
  not starting with `[[`; refusal if even one path reference exists —
  equality with `[]` is not checked literally, the criterion is exactly the absence of
  path elements; engineer: exactly one path element equal to
  the recorded `interview.traces_to`);
- `interview.sessions` — criterion by **set** of `participant_role` among
  entries: the set must be a subset of `{<stakeholder>}` (empty
  list — also a subset, thus acceptable); other record keys
  (`date`, `medium`, …) are not checked; any role outside `{<stakeholder>}` —
  refusal. This role check applies **only at attach**
  (`--session`): here the role is the only sign that the session is ours, and
  the emergency entry may be stricter than the declaration. In the normal path (`brief` 0)
  roles are not checked (D3).

On match `session_id` is recorded and `interview-start` → `completed`;
then normal `status`.

Orphan state will disappear by construction after discovery#49 p.2 (caller-assigned
session id, written write-ahead); `--session` will remain an emergency entry.
Revision 7: engineer writes id before the call, `--session` is forbidden for it;
engineer recovery — §11.4.5. Customer stays on this section (migration to
write-ahead id — separate task, §11.10 Q3).

### 5.4. `--new-run`

An existing run with the same (repo, subject) always matches, so
"create a new workstream with a different `--ws-id`" (current E1 hint)
is unenforceable — replaced with `--new-run --ws-id <fresh-id>`. Explicit `--ws-id`
is mandatory: without it the same `<slug>-<date>` is computed again and the
existing collision guard on `ws_id` triggers (`spec_loop.py:738`). `--new-run`
is mutually exclusive with `--run-id` and `--session`. Allowed only if **all**
matched runs are before S1 (`waiting_interview`/`stopped_interview`; revision 7 —
and `brief_ready`, §11.2);
if even one has reached S1 — refusal with list and `--run-id` (duplicate
workstream: branch already exists). Old ledgers and sessions are unchanged; their
`session_id` values are printed for manual cleanup. After `--new-run` the old ledger
continues to match by (repo, subject), so spec-loop prints the repeat command
**with `--run-id <new>`**, and `--run-id` together with `--need` on a repeat is
explicitly allowed (coordinates are checked against the specified run).

With `--new-run` the normal ambiguity guard "multiple runs — choose explicitly via `--run-id`"
(for the case without `--new-run`, when there is more than one matched run)
**does not apply**: explicit `--new-run` is already a choice — printing and asking to choose
would contradict the flag itself. Instead of the ambiguity guard,
**all** matched runs are checked for "before S1" (as
above), and all are listed line by line (`run_id`, status, discovery session)
as remaining untouched.

### 5.5. Crash-recovery `interview-brief`

The resulting brief does not carry a session id, so the existence of `brief.md`
is insufficient. When `op == started` and `state.brief is None`:

- neither `.brief.tmp` nor `brief.md` exists (death immediately after write-ahead, before
  discovery call) — repeated render into new tmp, then by the full
  table §5.1 (including 20 → back to `waiting_interview`);
- only `.brief.tmp` exists (death before `replace`) — old tmp deleted,
  repeated render into new tmp, check, normal publication;
- `brief.md` exists — repeated `discovery_brief` of the recorded `session_id`
  into a second tmp, code 0 required (publication happened only at 0, any other
  code means the session has moved from the published state — stop),
  **bytes equal** to durable `brief.md` (render is deterministic with
  an unchanged session: `generated_at` — this is `created_at` of the session,
  `render.py:355`, not the render moment; smoke confirms this with two
  consecutive renders),
  repeated coordinate check and `inspect_brief` of the full source-layer, and only
  then op completes **without a repeated `replace`**; byte mismatch —
  stop: the durable file does not match the session, silently choosing a side is impossible.

This is free reconciliation, not a repeat interview.

### 5.6. Engineer: `upstream_blob`

> **Revision 7:** this section is replaced by §11.4.4 (copy of `upstream.md` from the verified buffer,
> blob after approve). The text below is history.

The durable copy of upstream is placed in `brief-input/00-discovery/` before `discovery
start`; its hash — `interview.upstream_blob`. Rechecked before each
use of the engineer session and before finalizing the descriptor; mismatch
stops the run **before** calling discovery. After delivery, the copy —
second file of the source layer, as in E1.

> **Correction 2026-09-18 (discovery#50).** The design assumed that discovery
> would accept the copy under the name `<basename>` of the source (§3, durable copy line).
> The neighbor named the name inside the session **fixed — `upstream.md`** and justified:
> if basename coincided with the name of the resulting brief, `traces_to` would resolve to
> the brief itself, GC-16 would remain green, and GC-05(engineer) would check the document against
> itself — a silent false pass is costlier than loss of name informativeness.
> Source provenance lives at the caller (`interview.upstream_blob`), so
> for devtools only the name passed in `--upstream` changes; `brief --out`
> to `upstream.md` in such a session is rejected by the neighbor. Second: the neighbor validates
> the source (`schema`, `interview.frame: customer`, `status: approved`, zero
> error-findings `gate_check`) **before** creating the session — preflight here is not
> cancelled, but it is no longer the only one.

## 6. Discovery port in `Ops`

> **Revision 7:** port extended per §11.4.6 (`session_id`, `lock_fd`,
> `discovery_approve`, brief-PR facts, comments and policy version facts).

```python
@dataclass(frozen=True)
class DiscoveryReply:
    code: int          # see transport contract
    envelope: dict     # parsed JSON stdout; on synthetic 1 —
                       # canonical synthetic envelope (below)
    stderr: str

def discovery_start(self, frame, target, traces_to, upstream_path: str | None) -> DiscoveryReply
def discovery_status(self, session_id) -> DiscoveryReply
def discovery_brief(self, session_id, out_path) -> DiscoveryReply
```

`upstream_path` — durable copy from `run_dir` (not the operator's file); before
discovery#49 implementation refuses on non-empty value with the same text as
preflight — the port will not need to be changed after unblocking. Unblocking
happened 2026-09-18 (discovery#50): port form confirmed, refusal on
non-empty value held until route implementation, copy name — `upstream.md`
(§5.6 correction).

Launch: `uv run --frozen --project <workspace>/discovery discovery …`,
`cwd` — run directory. `target` for `start` — `repo_slug`.

Transport contract (boundary consistency check, **not** a second
`protocol.exit_code` computer):

- valid contract ⇒ `code = process.returncode`;
- unparseable JSON, non-object, missing mandatory fields (`lifecycle`,
  `gate`, `readiness`, `next_action`, `findings`, `readiness_findings`,
  `operation`), unknown code, impossible-for-code envelope form
  (e.g. 20 without `next_action.question_id`/`session_id`) ⇒ synthetic
  `code 1` with **canonical synthetic envelope** of protocol form:
  `{"lifecycle": "unknown", "gate": "unknown", "readiness": "unknown",
  "next_action": {}, "findings": [], "readiness_findings": [],
  "operation": {"status": "unknown", "reason": "<boundary defect>"}}` —
  the consumer always reads one form.

## 7. Transfer to E1 and idempotency

- `brief.md` appears only via `os.replace` after `inspect_brief`
  of the full source-layer; `state.brief` — only after `replace`. Then
  `_step_materialize_brief` E1 unchanged: it reads `run_dir/brief-input`
  and verifies bytes against the descriptor.
- `discovery start` runs exactly once per run and with an existing
  ledger **never** repeats. Normal repeat calls `status`;
  orphan-recovery (`--session`) first calls `brief` to a temporary file
  for attach verification (§5.3) and only then `status`.
- charter/requirements preamble (E1) is unchanged: source layer is the same.

## 8. Test matrix

By actual layers:

**runner + FakeOps** (sequence of `DiscoveryReply`):
- `start` 20 → `waiting_interview`, `session_id` recorded, `interview-start`
  `completed`, `_step_branch` not called (`ops.ensure_branch` absent in
  calls);
- `start` 1/2 → `stopped_interview`, `interview-start` remains `started`,
  `session_id is None`, S1 not invoked;
- `status` 20 repeated: `run.json` byte for byte unchanged; `next_action.
  session_id` ≠ recorded — fail-closed stop; incomplete `next_action` — stop;
- `status` 10/11 → `stopped_interview`, findings in file; repeat from
  `stopped_interview` calls `status` again;
- `status` 0 → `brief` 0 → `inspect_brief` → `replace` → `state.brief` → S1
  via E1 (`materialize-brief` op executed, charter receives
  `brief_context`);
- `brief` 20 → `waiting_interview`, tmp deleted, no publication; `brief`
  10/11/1/2 — per table, tmp does not become `brief.md`;
- `start` 0/10/11 — like 1: `stopped_interview` without `session_id`;
- `stopped_interview` without `session_id`: repeat does not invoke discovery,
  prints recovery command; after `--session` — normal `status`;
- `brief` 0, but tmp fails `inspect_brief`/coordinate check →
  `stopped_interview`, without `replace` and S1;
- `stopped_interview` (after 10/11) → `status` 20 → `waiting_interview`,
  findings file deleted, spec-loop code 0;
- findings from previous attempt do not survive a stop for a different reason
  (devtools#247): 10 → 1/2; 10 → `status` 0 → coordinate refusal of brief; and
  shortcut `brief` 11 → repeat → `brief` 0 with bad coordinates, where
  response parsing is not called at all. Negative half — two rows above:
  file is still written at 10/11 and still disappears at 20, otherwise the invariant
  would be satisfied by "never write";
- crash: `interview-brief` `started` without tmp and without `brief.md` → repeated
  render and processing per full table; only `.brief.tmp` → repeated
  render and publication; `brief.md` without descriptor → repeated render,
  bytes equal → op completed without `replace`; bytes not equal → stop;
- recovery `--session`: allowed only at `started` without `session_id`;
  H1/frame/traces_to/sessions checked; foreign role — refusal; repeated
  `--session` with recorded id — refusal;
- engineer: revision 7 matrix — §11.7 (T1–T52 with sub-items); here
  only the historical row remains: upstream_blob mismatch stops the run
  before calling discovery.

**spec_loop**: CLI-preflight (all refusals before run-id: without `--stakeholder`, without
`--frame`, `--need`+`--brief`, customer with `--traces-to`, engineer before inbox);
need-flags without `--need` — refusal; `--need` against run with `interview is
None` — refusal with hint; repeat after `--new-run` passes via
printed `--run-id` without manual choice; `--new-run` requires `--ws-id`, mutually exclusive
with `--run-id`/`--session`, allowed only for runs before S1 and **does not
change** old ledgers and sessions; coordinates of a repeated call; printed commands shell-safe (role with
spaces via `shlex.quote`); exit codes 0/1 per §5.2.

**RealOps**: argv `start`/`status`/`brief` (including `--frozen --project`,
`upstream_path` — refusal before inbox); JSON boundary: each form of invalid
envelope → synthetic 1, valid contract → `returncode` not
overridden.

**Integration smoke**: real `discovery` with temporary
`DISCOVERY_HOME`: `start` → 20 with real `next_action`, then **loop over
the entire real question bank** of the frame (`answer` via CLI for each
`next_action`, synthetic answers with required-key coverage) until
`status` → 0, `brief` → file passes `inspect_brief`. Opt-in (marker like
spec-runner probes), so normal pytest does not depend on the neighbor.

Negative controls are mandatory for three guards: role check at
attach, code 0 requirement for `brief`, byte comparison at recovery.

## 9. Live acceptance

Before revision 6 §9 was **one** criterion linking two
independent assertions in one run. Because of this the proven half (Need stage) was not
credited while the second (run tail) was not proven, though S7 code is shared and
not Need-stage-specific. Revision 6 separates them; the end-to-end criterion is not
struck out but gets a trigger (§9.3).

### 9.1. Need stage works — COMPLETED 2026-09-15/17

One run `make spec-loop … ARGS='--need --frame customer --stakeholder
<role>'` on a real subject with a real stakeholder: pause, responses via
`discovery answer` outside spec-loop, repeat command continues the run.
Evidence in `docs/evidence/`:

- SHA of devtools and discovery; session id; code of each call; SHA-256 of brief and
  SHA-256 of session journal/transcript (transcript itself not published — §2.4
  of the plan);
- fact of branch/worktree absence in target during `waiting_interview`
  (`git branch --list spec/<ws-id>-behaviour` empty, `git worktree list`);
- declared stakeholder role; resulting source-layer descriptor.

Closed by live run on spec-runner#480,
`docs/evidence/2026-09-15-need-stage-live-run.md`: Need stage and path to S5
worked without manual interventions.

The `behaviour-document-runner-residuals` checkbox is closed by this run
only if `author_backend=disp` was actually used and its ledger/pin
(`disp_slug`, `disp_anchor_dir`) is reflected in evidence.

### 9.2. Run tail: S7 → S8 → tasks → approval

Proven by a **separate** run, and the entry need not be `--need`: steps
`_step_verdict`/`_step_merge`/`_step_s8` and tasks delivery are shared for both
entries, so a cheap `spec-loop --brief` on a tiny subject proves
exactly the same as an expensive `--need`. Required to show:

- the runner **itself** reached `waiting_human_merge` (not caught in
  `stopped_review`);
- bundle-PR merge was done by the authorized path — `make human-merge`
  (ADR-ECO-011 D6: human account from signing policy — from 2026-09-22
  the source is not a variable but a repository `approval-policy`, see spec
  `2026-09-22-approver-policy-trusted-source-design.md`; login check), not
  bare `gh pr merge`;
- `resume` confirmed the merge fact and moved the run to S8; S8 finished
  with `exit=0` (not `merged_unverified`);
- a draft tasks-PR was created, an approved tasks-spec received; bundle/tasks/approval-PR
  numbers — in evidence.

Negative control: a merge done bypassing the runner should be
reconciled by `resume` (`_reconcile_pr_merged_out_of_band`), not lost.
That is the reason for this criterion: in run 9.1 bundle-PR spec-runner#522
was merged manually from `stopped_review`, i.e. before S7, and the gap in
reconciliation had to be closed by a separate defect (devtools#253).

### 9.3. End-to-end run without manual artifacts — DEFERRED, with trigger

The §3 E2 plan formulation — "a run where no artifact is created by hand:
from `spec-loop --need` to integration-PR" — remains mandatory and is NOT
replaced by the sum of 9.1 + 9.2.

**Trigger:** the first external project in `DarkFactory-polygon`. There a real
stakeholder appears by construction, while a synthetic substitute is
forbidden by the plan itself (§4: "Need mode is launched only with a real stakeholder…
without real stakeholders the interview degenerates into self-questioning").

### 9.4. Engineer route — revision 7

Criterion — §11.8: chain customer `--brief-only` → brief-PR → `make human-merge` →
`make brief-approve` → engineer run to E1 with a real stakeholder. Approval origin guarantee —
**only for engineer `--need`**; non-recoverability after losing the response of a successful `start`
before discovery#63 — accepted limitation. Both caveats —
in evidence.

## 10. Out of scope

- Response wrapper (B), interactive (C), two interviews in one run.
- Brief approval as a separate stop (D5). Turning a customer-brief into an
  approved upstream for engineer — revision 7, §11 (separate wrappers, not a run stop).
- Outside revision 7 scope — §11.11.
- Transcript publication; portable journal storage (plan §4).

## 11. Engineer route (revision 7, 2026-10-08)

### 11.0. Facts (code measurement)

| # | Fact | Where |
|---|---|---|
| F1 | `start --upstream <file>` — engineer only; copy in session always `upstream.md`, placed **first** in `traces_to`; `--traces-to upstream.md` together with `--upstream` — refusal | `discovery/src/discovery/cli.py:157-176,185-196` |
| F2 | `admit` before session creation: `.md`, frontmatter, `schema: discovery-brief`, `interview.frame: customer`, `status: approved`, self-hash does not diverge, zero error-findings from linter. Brief **without** self-hash is accepted (migration debt); readiness is not checked | `discovery/src/discovery/upstream.py:36-87` |
| F3 | `--session-id`: occupied committed id (`header.json` exists) — refusal; directory without `header.json` is completed by the same `start` — **not exclusive** and without checking remnants (journal) in the directory | `discovery/src/discovery/session.py:101-135` |
| F4 | Caught exceptions `start`/`status`/`approve` (`CallRefused`, `UpstreamRejected`, `PolicyRefused`, `SessionUnreadable`, `JournalUnreadable`, `ForgeUnavailable`, `OSError`, …) give **code 1** (`protocol.unknown`); `argparse` error — before `try`, code 2 **without** envelope. Code 1 at `status` does not distinguish "no session", "reservation", "unreadable", "discovery did not launch". Code 2 with envelope at `approve` — only `pr_not_merged`, `approver_not_authorized`, `brief_not_in_pr`, `brief_bytes_diverged` | `cli.py:578-599`, `session.py:138-147`, `protocol.py:23-29` |
| F5 | `approve <file> --repo --pr [--path]`: PR merged; merger ∈ allowlist of the current-at-call-time version of the policy; PR changed `path`; self-hash of file in merge-commit == self-hash of local. Success — **writes** envelope (`status: approved`, `approved_by` = runtime, `approved_at` = merge time, `approver` = merger, `approved_content_hash`); `brief_bytes_diverged` — **also writes** (rollback to `draft`); other refusals — does not touch. Code: 2 — refusal; otherwise by file axes — 10 (`gate=fail`), 11 (`gate=pass`, `readiness=incomplete`), 0 | `cli.py:398-417,499-536`, `approval.py:118-145`, `protocol.py:133-170` |
| F6 | self-hash (`sha256:` without envelope, LF-normalization, `yaml.safe_dump(sort_keys=False, allow_unicode=True)`) is the same for draft and signed file; CRLF variant gives the same hash | `approval.py:62-90` |
| F7 | The signed file does not carry act coordinates and policy version; the version used by `approve` is not exposed externally by the neighbor | `approval.py:118-135`, `policy.py` |
| F8 | devtools: `discovery_start(frame, target, traces_to, upstream_path, cwd)` — without `session_id`; non-empty `upstream_path` → synthetic 1; `spec_loop` refuses engineer with text `ENGINEER_BLOCKED` | `governance/ops.py:32,2234-2252`, `spec_loop.py:304-308` |
| F9 | devtools forge facts: `pr_facts`/`read_pr` (`headRefOid` exists; head name, files, labels, body absent), `policy_version_fact` (last commit that touched the path), `repo_file_fact(repo, sha, path)` (GraphQL; binary/truncated — refusal). `read_blob_text` — **local** `git show` | `governance/ops.py:47-50,1649-1652,1914-1975,2613`, `approval_facts.py:111-125,419-446` |
| F10 | E1 (`inspect_brief`): engineer-brief — one path reference `*.md` ≠ `brief.md`; for upstream — gate, frame, `coverage`/blockers, path `traces_to`, `status: approved`; CRLF rejected. Does not check signature origin | `governance/brief_input.py:77-85,100-245` |
| F11 | Customer run `--need` after publishing brief **in the same call** goes to S1 | `governance/runner.py:1873-1924` |
| F12 | Run search — by (repo, subject); `--new-run` — only if all matched in `waiting_interview`/`stopped_interview`; repeat with different frame — refusal | `governance/spec_loop.py:940-959,1045-1063` |
| F13 | `human-merge.sh` merges with human account; does not check presence of `human-merge-required` itself; for candidate checks current policy version against pin `policy: <repo>@<sha>` from PR body, for others — judges current; does not bypass branch protection | `devtools/human-merge.sh:1-40,112-170` |
| F14 | Neither brief render nor envelope `status`/`brief` carries a fingerprint of the accepted upstream | `discovery/src/discovery/render.py:355-370`, `cli.py:205-215` |
| F15 | No interprocess run lock; `runner.resume` is called from outside spec-loop too; neighbor child process survives parent death | `governance/runner.py:839,3925`, `ops.py:2229-2231` |

### 11.1. Chain and trust model

#### 11.1.1. End-to-end chain (variant A)

```
[1] spec-loop --need --frame customer --brief-only --stakeholder <role> …
                                         → customer-brief (draft), run in brief_ready
[2] make brief-propose RUN=<customer-run>
                                         → brief-PR: brief + approval request (§11.3)
[3] review brief-PR (ai-prosto, review-pr.sh) — if target ruleset requires review
[4] make human-merge ARGS='<repo> <pr>'  → ACT: merge by human account from allowlist;
                                           for brief-PR verifies policy pin of request
[5] make brief-approve RUN=<customer-run> PR=<pr>
                                         → discovery approve; prints command [6]
[6] spec-loop --need --frame engineer --new-run --ws-id <fresh> --stakeholder <role> \
              --traces-to <signed brief> --approval-pr <pr> …
                                         → preflight from forge → engineer → E1
```

[2] and [5] — devtools wrappers without ledger, idempotent and recoverable by reading
the forge. [4] — the sole human act, also the signature (owner decision 2026-09-20).

#### 11.1.2. What engineer-preflight proves — and what it does not

**Proves (forge facts; agent records not available):** in the target repo, PR `<pr>`
was merged by account `merged_by` into the default branch; **changes in the PR** — exactly two
added files: brief and approval request (§11.3), their contents read from the merge-commit;
the request declares purpose "discovery-brief approval",
self-hash of the brief and policy pin `P`; self-hash of the brief in the merge-commit matches the declared
one and the operator's file; `merged_by ∈ accounts(P)`; the operator's file envelope
mirrors this event (`approver == merged_by`, `approved_at == merged_at`,
`approved_content_hash` == self-hash). Commit contents are immutable — unlike
PR body and labels, which can be changed after merge; act purpose and policy
pin are therefore read only from it, labels and body — hints.

**Does not prove:**
- that the envelope was written by `discovery approve` (F7). Envelope — mirror, act — merge:
  a manual envelope **exactly** mirroring the verified merge is accepted; a manual
  signature **without** `approved_content_hash` is rejected — there is nothing to verify against the act;
- that `approve` judged by version `P`: the neighbor does not expose the version. Something else
  is provable — the merger belongs to `P`, and (§11.4.3) the policy has not changed since then
  or its change was confirmed by a human comment in the same PR;
- that the human merged exactly via `make human-merge`: the pin check in [4] —
  a safeguard against a burned act, not part of the proof.

**Local trust boundary.** `run.json`, durable copies and the operator's file are written by any
process with write access to the run directory, including the authoring agent. No decision
about origin and policy relies on them: act pin, policy change confirmations
and act coordinates on each recheck are derived fresh from the forge
(§11.4.3); `interview.approval.pr` — only the address at which to read them, and replacing it with
another PR passes all the same predicates again. Protection of local data from
deliberate substitution — authoring agent sandbox boundary (`@id:author-agent-sandbox`),
not E2.

### 11.2. Customer run: `--brief-only` → `brief_ready` (Q1, owner decision)

- `--brief-only` is allowed **only** with `--need --frame customer`. Without `--need`, with
  `--frame engineer`, with `--brief`, with `--session` — refusal **before** run creation and before
  any neighbor call.
- Flag is an interview coordinate: `interview.brief_only = true` at start. Repeat with different
  value on an existing run — refusal (like frame change); to change — `--new-run`.
- Need stage — unchanged (§5). Brief publication (`os.replace` → `state.brief`
  → `completed_at`) completes with transition to **`brief_ready`** instead of `running`, in the same
  `run.json` write; `brief.md` passed `inspect_brief` and coordinate check, its blob — in
  `interview.brief_blob`.
- `brief_ready` — **terminal**: `advance`/`resume` from it do not execute steps (S1 and
  further are unreachable from this run), do not call the neighbor and do not create, modify or
  delete files in the run directory or in the target (`run.json` and `run_dir` tree — byte for
  byte). Repeat prints next step (`make brief-propose RUN=<run-id>`) and gives code 0.
  Flags that lead further (`--session`, `--run-id` with different coordinates) — refusal.
- Crash-window between `replace` and status write: repeat per §5.5, then
  `brief_ready`, not S1.
- `--new-run` is allowed and for matched runs in `brief_ready` (§5.4: they did not
  reach S1 and will not).
- Without the flag behavior is as before (customer → S1).

### 11.3. `brief-propose` — act carrier and approval request

`make brief-propose RUN=<run-id>` (under customer run lock, §11.4.5):

1. Run: `status == brief_ready`; `blob(brief.md) == interview.brief_blob`; brief
   passes `inspect_brief`; `status: draft`.
2. Policy pin: `P = policy_snapshot(pinned_sha=None)` — `FOUND`, otherwise refusal.
3. Proposal contents — **two files** in `<bundle_dir>/00-discovery/`:
   - `brief.md` — bytes of the run's `brief.md`;
   - `approval-request.yaml` — `schema: discovery-brief-approval-request/v1`,
     `purpose: discovery-brief-approval`, `brief: brief.md`, `brief_self_hash:
     <self-hash>`, `policy: {repo, ref, path, sha: P.sha}`, `run_id`, `ws_id`.
     Serialization is deterministic (fixed key order), request bytes are
     unambiguously derived from the run and `P`.
3a. **Strict request parsing — one normative** (`approval_request.parse`), used by
   all four consumers: `brief-propose` (checking found), `human-merge.sh`
   (through the same module), `brief-approve` and engineer-preflight. Rules: UTF-8 without CR;
   exactly one YAML document; duplicate keys forbidden **at all levels** (loader that
   refuses on duplicate key, not `safe_load` which silently takes the last); only
   string scalars and mapping `policy`; key set — exactly schema v1, extra or
   missing key — refusal; `policy.sha` — 40 hex. Any parse refusal — the request
   **is ambiguous or incorrect** and does not prove act purpose, including if the PR with it
   was already merged in the browser.
4. **First — forge search in all states** of branch `brief/<ws_id>` and its PR,
   then actions. For any found PR/branch the **contents** are compared by
   immutable SHA (`head_sha` of PR or branch head; for merged — merge-commit):
   file list from forge == exactly two files above with status `added`; bytes
   of `brief.md` == run bytes (blob); request is parsed per schema v1 and **all** its
   fields except `policy.sha` equal expected (`purpose`, `brief`, `brief_self_hash`,
   policy source coordinates, `run_id`, `ws_id`); `policy.sha` — a version
   existing in the source history (`policy_version_fact_at`, §11.4.6). The expected request **is not** rebuilt with
   current `P`: the found proposal's original pin is preserved, and divergence
   from the current version is reported separately as drift. "Formal" match without
   field match — refusal.
   - PR **merged** — contents matched: print number (result already exists);
   - PR **open** — matched: print number; request pin ≠ current version — print
     warning: [4] will refuse before merge (§11.3 p.6), need `--repropose` (outside E2, Q4);
   - PR **closed without merge** — refusal; new proposal — `--repropose`;
   - no PR, remote branch exists — its **tree** is checked by paths: two files with
     our bytes, rest of tree == tree of its merge-base with default branch;
     matched — only PR is created (window "push exists, no PR"); not matched — refusal.
     Base advancement after push does not make the branch foreign;
   - nothing exists — base at one of the paths already has a file: refusal; otherwise local
     branch `git switch -C brief/<ws_id> <fresh base>` (local remnant of previous
     attempt is discarded — forge is the source of truth), commit of two files, push,
     PR. Push/PR creation refusal due to race — repeat from p.4, without forced
     operations.
5. PR metadata: base — target's default branch; label `human-merge-required`; body
   names the merge as **the act of approving the discovery-brief** (D5), line `policy:
   <repo>@<P.sha>` — in the same format as for candidate. These are hints to the human and
   [4]; proof — only commit contents.
6. **`human-merge.sh` for brief-PR** (devtools change within E2 scope, owner decision
   2026-10-08). For PR with head `brief/*`:
   - `head_sha` of the PR is fixed; file list and request are read by forge **by this
     SHA**; merge is performed with head pin `sha=<head_sha>` (mechanism already exists, F13) —
     only for the verified SHA. Head changed between check and merge — forge
     refuses the merge; repeated launch checks new head from scratch;
   - refusal **before merge**, each — with separate text: no request; not exactly two
     `added` files in one `…/00-discovery`; request does not parse per schema v1 or
     is ambiguous (duplicate keys, extra YAML documents); `purpose`/`brief` wrong;
     policy source coordinates ≠ SSOT; `brief_self_hash` ≠ self-hash of brief
     at the same SHA; `policy.sha` ≠ current version; any fact `UNAVAILABLE`;
   - PR body (`policy:`) and labels do not replace the request and do not participate in the decision;
   - candidate and other PR route — unchanged (regression — T50);
   - `human-merge.sh` runs the check with human permissions, so it is a narrow
     module `governance/brief_merge_check.py` without dependency on `ops.py`/runner; it,
     the entire chain of its local imports (incl. `__init__`, vendored self-hash) and
     `pyproject.toml`/`uv.lock` — under authority-root and harness guard; launch —
     `uv run --frozen --exact --no-config --no-env-file python -I` in its own
     check environment. The chain is verified by the invariant; unrecognized launch form —
     invariant refusal (review #573, owner decision 2026-10-09);
   - check before merge does not exclude subsequent policy drift, so
     §11.5 and §11.4.3 checks remain mandatory. Browser merge bypasses this check —
     then divergence is caught by `brief-approve` and preflight.

Why two files and not one and not a bundle-PR: `discovery approve` only requires that the PR
**changes** the brief path; without the request any merge touching the path would become
a brief signature, and act purpose would rest on changeable labels. The request in the
contents makes purpose and pin part of what the human merged.

brief-PR review: `human-merge.sh` does not bypass branch protection; where ruleset requires review,
`review-pr.sh` (ai-prosto) is needed before [4] — `brief-propose` prints this in the hint.

### 11.4. Engineer route

#### 11.4.1. Interface

```
make spec-loop SUBJECT='…' REPO=… \
  ARGS='--need --frame engineer --stakeholder <role> \
        --traces-to <signed customer-brief> --approval-pr <n> \
        [--new-run --ws-id <fresh-id>]'
```

- `--traces-to` — path to the operator's file. It is **not** passed to the neighbor as `--traces-to`
  (F1): call — `start --frame engineer --target <repo_slug> --upstream <durable
  upstream.md> --session-id <id>`. Internal portable `interview.traces_to` =
  `upstream.md`.
- `--approval-pr <n>` — brief-PR in the target repo. Mandatory with engineer; without engineer —
  refusal.
- Run search (F12): command for step [6] printed by `brief-approve` contains
  `--new-run --ws-id <fresh-id>`; without it with a matched customer run — refusal with
  this hint. Engineer run repeat — `--run-id <new>` (§5.4).

#### 11.4.2. Preflight (before run-id, before ledger, before neighbor call)

The operator's file is read **once** into a buffer; checks — over the buffer; durable copy
is written from it too (§11.4.4). Cheaper ones first; first refusal stops.

1. Buffer: UTF-8, **without CR** (CRLF/CR — refusal, as in E1, F10: otherwise the run would pass
   preflight and interview, but fail at E1); frontmatter; `schema: discovery-brief`;
   `interview.frame: customer`; no path `traces_to`; gate pass, zero
   error-findings, `coverage.gate_passed: true`, no blockers (like `_gate` E1).
2. Envelope: `status: approved`; `approved_content_hash` **present** and == self-hash
   of buffer (vendored function, below); `approved_by`, `approved_at`, `approver` non-empty.
3. PR facts from forge (contract §11.4.6): PR merged; `merge_event` complete; `base_ref` ==
   target's default branch (`default_branch_fact`); file list — exactly `<dir>/brief.md` and `<dir>/approval-request.yaml` for one `<dir>` of form
   `…/00-discovery`, both `added`.
4. Request from merge-commit (`repo_file_fact`): strict parsing §11.3 p.3a;
   `purpose: discovery-brief-approval`; `brief: brief.md`; `policy.repo/ref/path` ==
   devtools policy source SSOT coordinates.
5. Brief from merge-commit (`repo_file_fact`, not local git — F9): self-hash ==
   `brief_self_hash` of request == self-hash of buffer.
6. `approver == merged_by`, `approved_at == merged_at`.
7. Act pin `P = policy.sha` of request: `policy_version_fact_at(repo, ref, path, P)` —
   `P` belongs to history of SSOT-ref and touched the policy file (otherwise refusal: readable
   SHA of a side branch — not a source version); composition of version `P` is read by
   `repo_file_fact(repo, P, path)` and parsed by rule `policy_accounts` (not `policy_snapshot(pinned_sha)`
   — that refuses with `superseded` before reading, §11.4.3); `merged_by ∈ accounts(P)`; then —
   §11.4.3.
8. Any forge fact `UNAVAILABLE` — refusal "retry"; text does not say "not approved".

Success records in `interview.approval` = `{repo, pr, dir, merge_commit, approver,
approved_at, self_hash, act_policy_sha: P}` — for reporting; on rechecks these
values are derived from the forge again (§11.1.2).

**One self-hash implementation.** P.2 and p.5 compute self-hash by the neighbor's algorithm (F6);
function is vendored as a pinned copy (`contracts/discovery-approval/v1/`: `self_hash` +
`canonical_answer_bytes`, SOURCE-revision of discovery, sha256 of copy) with copy-integrity
and upstream-drift check, as with other vendored contracts, and test on a fixture signed
by real `discovery approve` (T40).

#### 11.4.3. Policy: act pin, reconfirmation, drift

Both values on which continuation depends — **forge facts**; no local pin.

- **Act pin** `P` — `policy.sha` of the request from merge-commit (§11.4.2 p.7). Immutable.
- **Reconfirmation** — a comment in **the same brief-PR**, whose body is
  exactly the string `policy-reconfirm: <repo>@<sha>` (coordinates — policy source SSOT).
  Valid if: author ∈ `accounts(<sha>)` (human account from
  the policy they are confirming); comment **was not edited**
  (`lastEditedAt` empty — otherwise the text could have changed after it was seen);
  created after `merged_at`; `<sha>` — policy version per
  `policy_version_fact_at` (in SSOT-ref history, touched the policy file), not any
  readable SHA. The agent account (ai-prosto) does not belong to
  the policy, so such a comment is a human act of the same class as
  the merge.
- **Working version** `W` — `<sha>` of the latest (by `createdAt`) valid
  confirmation, otherwise `P`. Derived from the forge on each recheck.

**Reading versions**: composition of a historical version (`P` or `<sha>`) is read by
`repo_file_fact(repo, sha, path)` and parsed by the same rule as
`policy_snapshot`; `policy_snapshot(pinned_sha=…)` itself is not used for historical versions —
it refuses `superseded` before reading contents. Current version
`C` — existing `policy_snapshot(pinned_sha=None)`. General API semantics do not
change.

**Recheck** — in preflight, before each neighbor call in the Need stage
(`start`, `status`, `brief`), before publishing `brief.md` and in `brief-approve` (§11.5):

1. `P` and confirmations are recomputed from the forge via `interview.approval.pr`
   (§11.4.2 p.3–7); mismatch — stop with predicate reason.
2. `merged_by ∈ accounts(P)` — act is valid under the policy under which it was performed.
3. `C == W` and `merged_by ∈ accounts(C)` — continuation.
4. `C ≠ W` — **drift**: preflight refusal or `stopped_interview`
   `upstream_policy_drift` with `P`, `W`, `C` and ready confirmation string
   `policy-reconfirm: <repo>@<C>` for the human. Neighbor not called.
5. `UNAVAILABLE` — stop "policy could not be read", retry with the same command;
   other `FORBIDDEN` — stop with source text.

Merger confirmation does not substitute: if `merged_by ∉ accounts(C)`, confirmation does not
help — p.3 refuses (there is nothing to confirm, a new act is needed — `--repropose`, outside
E2). A comment that was edited or deleted ceases to be valid — the next
recheck will see `W` unchanged and, with `C ≠ W`, will stop the run.

The flag `--reconfirm-policy` **is removed**: confirmation is not a local decision but
a human comment; repeating the command after it passes on its own.

**Boundary (Q2, owner decision):** policy recheck — until `completed_at`. After
brief publication, approval evidence (`interview.approval`, recheck coordinates)
and source-layer immutability are preserved: blob `upstream.md` is verified against
`upstream_blob` in E1 and on each source-layer materialization of the bundle.

#### 11.4.4. Durable copy and `upstream_blob`

After preflight and run creation, the §11.4.2 buffer is written to
`run_dir/brief-input/00-discovery/upstream.md` atomically; `interview.upstream_blob` =
git-blob SHA-1 of the buffer (over the bytes that passed preflight, after approve). The
operator's file is no longer opened. `upstream_blob` and `approved_content_hash` are not
compared (different algorithms and objects).

Reverification `blob(upstream.md) == upstream_blob` — before each neighbor call,
before publication and in E1; mismatch — stop `upstream_blob_mismatch` before neighbor call;
the reference is not reset.

#### 11.4.5. Locking, session ID, ownership, recovery

**Run lock — one per entry**. It is acquired by **process
entry points**, not runner functions: `spec_loop.main` (after run selection, before reading
its `run.json`), CLI `runner` (`resume` and other mutating subcommands), `brief-propose`,
`brief-approve`. Context `run_lock(run_id)` — exclusive non-blocking `flock` on
`<RUNS_ROOT>-locks/<run_id>.lock` (revision 7 clarification; not inside the run directory);
occupied — exit with code 1, "run is being executed by another process", without reading state.
Lock file guarantees:

- the path is computed by ONE function (`run_lock.lock_path`), and all entry points use it;
- the file is **not deleted** on release: deletion between two acquisitions would give two
  different inodes, and two processes would hold "one" lock simultaneously;
- crash after acquisition but before run reservation does not create the run directory and
  certainly no corrupt ledger — repeated launch passes;
- two concurrent launches of the same `run_id` acquire the same file, the second gets
  the "occupied" refusal.

`find_runs` does not change: run directory without readable `run.json` is still a corrupt
ledger and refusal. Under the lock `run.json` is read **fresh** (state read before the lock
is not used). `runner.resume`/`advance` and steps do not acquire the lock but **require** it:
they accept token `RunLock` (without it — `TypeError`/assert in
tests), so the chain `resume → advance` runs under one lock without
self-refusal, and a call bypassing the entry point does not compile as a bypass.

The lock file descriptor is passed to the neighbor child process (`pass_fds`, without
`close_fds` for it): the lock is held as long as at least one process
holds the file description. The chain `uv run --frozen --project … discovery` spawns
processes `uv` → python; descriptor inheritance through it is verified by a **live**
test (T38: parent killed, `flock` from third process occupied until discovery exits),
not just an argv test. Non-inheritable by other child processes
(git, gh) descriptors are closed (`O_CLOEXEC` by default in Python) — only the
neighbor holds the lock.

**Id.** `s-<run_id>-e`, deterministic from the run; written to `interview.session_id`
**before** calling `start`, in the same `run.json` write as `interview-start → started`.
Before each use verified against the value computed from `run_id`; mismatch — stop
`session_id_mismatch`.

**Normal path.** `start --session-id <id>` → 20, `next_action.session_id == id` →
`interview-start → completed`. Ownership proved by construction: this call from these bytes
created the session (`admit` copied the durable copy, lock excludes our
parallel call). Different `next_action` — stop.

**Recovery** — `interview-start == started`, id recorded, no record of `start` response:

1. `status --session <id>` (repeating `start` is not done).
2. `status` → 20/0/10/11 — session with our id exists, but which upstream it was
   created with cannot be established via the public interface (F14). Stop
   `session_unverifiable`; neighbor not called again; id unchanged; hint —
   `--new-run --ws-id <fresh-id>`. When the neighbor exposes the fingerprint of accepted upstream
   (request §11.9, p.1), rule: fingerprint == self-hash of run's `upstream.md` —
   attachment, otherwise `session_not_owned`.
3. `status` → 1 — **unknown** (F4): session may not exist, it may be a reservation
   or unreadable, discovery may not be launching. Test `start` is not done
   (completion of reservation at neighbor does not check journal remnants, F3, and code 20 would not
   prove the interview is new). Stop `session_state_unknown` with
   `operation.reason` from the neighbor; hint — check discovery launch and
   `$DISCOVERY_HOME`, repeat the command (recovery again from p.1), or `--new-run
   --ws-id <fresh-id>`.
4. Code without envelope (`argparse`, F4) — synthetic 1 per §6, then as p.3.

**Cost of fail-closed** (explicit, in acceptance): loss of a successful `start` response (process
death in the window between neighbor response and writing `completed`) makes the run
non-recoverable until §11.9 — continuation only via `--new-run` with repeated interview. Window —
one `run.json` write after subprocess return.

`--session <id>` (§5.3) is forbidden for engineer: id is written before the call.

#### 11.4.6. `Ops` port and new facts

```python
def discovery_start(self, frame: str, target: str, traces_to: str | None,
                    upstream_path: str | None, session_id: str | None,
                    cwd: str, lock_fd: int | None) -> DiscoveryReply
def discovery_approve(self, brief_path: str, repo: str, pr: int,
                      path: str, cwd: str, lock_fd: int | None) -> DiscoveryReply
def brief_pr_fact(self, repo_slug: str, pr: int) -> Fact[BriefPrFacts]
def find_brief_pr_fact(self, repo_slug: str, head_ref: str) -> Fact[list[int]]
def default_branch_fact(self, repo_slug: str) -> Fact[str]
def pr_comments_fact(self, repo_slug: str, pr: int) -> Fact[list[PrComment]]
def policy_version_fact_at(self, repo_slug: str, ref: str, path: str,
                           sha: str) -> Fact[bool]
```

- `start`: `upstream_path` ⇒ `--upstream` and **no** `--traces-to` (port invariant
  before subprocess: both — synthetic 1); `session_id` ⇒ `--session-id`. Refusal on
  non-empty `upstream_path` and `ENGINEER_BLOCKED` are removed. `discovery_status`/`brief`
  also receive `lock_fd`. `approve` → 20 or code without envelope — synthetic 1.
- `BriefPrFacts` — fields **by state**:
  - always mandatory: `state` (`OPEN`/`CLOSED`/`MERGED`), `base_ref`, `head_ref`,
    `head_sha`, `files: [(filename, status)]` — full list with pagination;
  - `MERGED` — additionally mandatory: `merged_by`, `merged_at`, `merge_commit`;
  - `OPEN`/`CLOSED` — these three must be empty (otherwise `UNAVAILABLE`: a form
    that cannot exist for the state);
  - missing mandatory field, unknown `state`, incomplete file list —
    `UNAVAILABLE`.
  OPEN proposal contents are read by `head_sha`, merged by `merge_commit`; fact and content reading go by one SHA, head change between them is visible as SHA mismatch and leads to re-reading, not a mixed result. `labels`/`body` are **not** part of the contract: they are not proof; hints are printed by a separate optional read. Existing
  `pr_facts` is unchanged.
- `PrComment`: `id`, `author`, `body`, `created_at`, `last_edited_at` (may be
  empty); full list with pagination, incomplete — `UNAVAILABLE`.
- `policy_version_fact_at` — `FOUND(True)`, if (a) `sha` is an ancestor of head `ref`
  or equals it (`compare <sha>...<ref>`: `sha` — base, head of `ref` — head; ancestor gives `ahead`,
  equality — `identical`; `behind` and `diverged` — `FOUND(False)`) and (b) commit `sha`
  changed `path` (commit file list from forge). `FOUND(False)` — the opposite is established;
  any incompleteness — `UNAVAILABLE`. Coordinates `repo/ref/path` — only from
  policy source SSOT. Used for `P` of the request and `<sha>` of confirmation.
- `find_brief_pr_fact` — all PRs (any state) with head `brief/<ws_id>`; more
  than one — "ambiguous" refusal in `brief-propose`.
- Content reading — existing `repo_file_fact(repo, sha, path)`; local git
  is not used for evidence.

### 11.5. `brief-approve` — mirror of the act

`make brief-approve RUN=<customer-run> PR=<n>` (under customer run lock):

1. From the forge — predicates §11.4.2 p.3–7 (except buffer comparison); `<dir>` ==
   `<bundle_dir>/00-discovery` of the run; `brief_self_hash` of request == self-hash
   of run's `brief.md`; policy recheck §11.4.3 (`merged_by ∈ accounts(P)`,
   `C == W`, `merged_by ∈ accounts(C)`). Drift — refusal with ready confirmation string:
   the human leaves a comment in brief-PR `policy-reconfirm:
   <repo>@<C>`, after which a repeat `brief-approve` passes — the path is the same for drift
   before the first approve and after it. Refusal — without neighbor call.
2. Brief from merge-commit (`repo_file_fact`) → `run_dir/brief-approval/customer-brief.md`
   atomically. File exists: self-hash matches — not overwritten; otherwise refusal.
3. `discovery approve <file> --repo --pr --path <dir>/brief.md`.
4. **After the call** — current policy again == `W` from p.1 (`FOUND` of the same version).
   `UNAVAILABLE`/`FORBIDDEN`/different version — refusal "outcome not confirmed: signature may
   have been written under a changed/unknown policy".
5. **Success requires all together**: call **code 0**, p.4, and re-read file per §11.4.2
   p.1–2 and p.6. Otherwise refusal, command [6] is not printed:
   - 1 (incl. synthetic) — "outcome unknown"; signature from previous call does not make
     current one successful;
   - 2 `brief_bytes_diverged` — file rolled back to `draft`; other 2 — untouched;
   - 10 — signature **written**, linter rejects brief (`gate=fail`);
   - 11 — signature **written**, `readiness=incomplete`: engineer-preflight will not accept such
     upstream (§11.4.2 p.1), though neighbor's `admit` does not check readiness (F2).
6. Success prints command [6] verbatim.

Repeat after success: p.2 does not overwrite, `approve` over a signed file gives the same
bytes (`stamp` is deterministic), code 0 — same outcome.

### 11.6. Changes to base sections

Incorporated into base sections §2–§10 above (marked "Revision 7").

### 11.7. Test matrix

Layers: `spec_loop`, `runner`, `RealOps`, `brief_tools` (wrappers and `human-merge.sh`),
`contract`, opt-in smoke with real discovery. **Pair rule:** each refusal-predicate —
pair "one defect → refusal" / "same input without defect → success"; in the table, the twin is
given where not obvious. "No effects" — `run.json`, `run_dir` tree and target byte for
byte, neighbor not called.

| # | Layer | Case | Expected |
|---|---|---|---|
| T1 | ops | engineer: `upstream_path` + `session_id` | argv `start --frame engineer --target … --upstream <p> --session-id <id>`, without `--traces-to`; `lock_fd` in `pass_fds` |
| T2 | ops | both `upstream_path` and `traces_to` set | synthetic 1 before subprocess |
| T3 | ops | `approve` → 20 / unparseable envelope / code without envelope | synthetic 1 |
| T4 | ops | `brief_pr_fact`: file pagination; missing field / incomplete list | complete / `UNAVAILABLE` |
| T5 | spec_loop | `--brief-only` without `--need` / with engineer / with `--brief` / with `--session` | refusal before run creation; twin — `--need --frame customer --brief-only` |
| T6 | spec_loop | customer run repeat with different `--brief-only` value | refusal, no effects |
| T7 | runner | customer `--brief-only`: publication | `brief_ready`, `completed_at`, `brief_blob`; no branch/worktree; S1 not invoked |
| T8 | runner | repeat/resume from `brief_ready` | no effects, next step printed, code 0 |
| T9 | runner | crash between `replace` and status write | §5.5 → `brief_ready`, not S1 |
| T10 | runner | customer **without** `--brief-only` | previous behavior: S1 (regression) |
| T11 | spec_loop | `--new-run` with matched `brief_ready` | allowed; twin — matched after S1 → refusal |
| T12 | spec_loop | engineer without `--new-run` with matched customer run | refusal with hint |
| T13 | spec_loop | engineer without `--approval-pr`; `--approval-pr` with customer | refusal |
| T14 | spec_loop | draft brief | refusal; twin — signed |
| T15 | spec_loop | signature without `approved_content_hash` | refusal; twin — with hash |
| T16 | spec_loop | body edited after signature | refusal (self-hash) |
| T17 | spec_loop | manual envelope exactly mirroring the verified merge | **accepted** |
| T18 | spec_loop | `approver ≠ merged_by`; `approved_at ≠ merged_at` | refusal (two pairs) |
| T19 | spec_loop | PR not merged | refusal |
| T20 | spec_loop | PR: only brief without request; brief + request + extra file; bundle-PR; files in different directories; `modified` status; same two-file PR merged into a foreign branch (`base_ref` ≠ default branch) | refusal (each — a pair; twin of last — same PR into default branch) |
| T21 | spec_loop | request: broken schema / different `purpose` / different `brief` / `policy.repo\|ref\|path` ≠ SSOT | refusal (each — a pair) |
| T21a | spec_loop + brief_tools | **already browser-merged** request: duplicate top-level key; duplicate inside `policy`; second YAML document; extra key; `policy.sha` not 40 hex | preflight and `brief-approve` refusal (each — pair: same request without defect → acceptance) |
| T21b | contract | one parse module for propose, human-merge, approve, preflight | all four give identical verdict on shared fixture set |
| T21c | ops/spec_loop | `P` — readable SHA of side branch of policy repo with same path; `P` — SSOT-ref commit that did not touch the policy file | refusal (each — pair: valid historical version → acceptance); same for `<sha>` of confirmation. Through real adapter on recorded compare responses: ancestor (`ahead`) → true; equal (`identical`) → true; descendant (`behind`) and `diverged` → false; incomplete response → `UNAVAILABLE` |
| T22 | spec_loop | `brief_self_hash` of request ≠ self-hash of brief in commit; brief in commit ≠ buffer | refusal (two pairs) |
| T23 | spec_loop | labels/PR body changed after merge (label removed, `policy:` rewritten) | decision unchanged: proof is commit contents |
| T24 | spec_loop | local target `.git` replaced, forge is genuine | decision from forge |
| T25 | spec_loop | merger outside `accounts(P)` | refusal; twin — inside |
| T26 | spec_loop | `C ≠ P`, no confirmations | drift refusal with `P`, `C` and confirmation string; twin — `C == P` |
| T27 | spec_loop | comment `policy-reconfirm: <repo>@C` from account ∈ `accounts(C)`, not edited, after `merged_at`; merger ∈ `accounts(C)` | accepted, `W = C`; twins — each with one defect → refusal: author ∉ `accounts(C)` (incl. ai-prosto); comment edited; created before `merged_at`; `<sha>` does not exist in history; `<sha>` ≠ `C`; coordinates ≠ SSOT; body with extra text; merger ∉ `accounts(C)` |
| T28 | runner | confirmation → resume (`C` unchanged) → new policy commit → resume → second confirmation → resume | continuation; drift stop `W ≠ C`; continuation (`W` — latest by `createdAt`) |
| T29 | runner | drift `C ≠ P`, any "confirmed" field written into `run.json`, merger ∈ `accounts(C)` | **drift stop**: `W` derived only from forge comments, local record is ignored |
| T30 | runner | `interview.approval` substituted in `run.json` (different PR/commit); separately — confirmation comment deleted/edited after continuation | recheck from forge: predicates from scratch, mismatch — stop; no valid confirmation with `C ≠ P` — drift stop |
| T31 | spec_loop | any forge fact `UNAVAILABLE` | refusal "retry", without "not approved" |
| T32 | spec_loop | upstream: `frame: engineer` / path `traces_to` / gate fail / `gate_passed` not `true` / CRLF | refusal (each — a pair) |
| T33 | spec_loop | operator file replaced after reading into buffer | copy and `upstream_blob` — from buffer |
| T34 | runner | durable `upstream.md` replaced between sessions | stop `upstream_blob_mismatch` before neighbor call |
| T35 | runner | after `completed_at` policy changed | E1 and further proceed: no policy check (Q2); blob-check — present |
| T36 | runner | `interview.session_id` ≠ `s-<run_id>-e` | stop `session_id_mismatch` |
| T37 | runner | second process of same run: spec-loop; CLI `runner resume`; `brief-propose`/`brief-approve` with occupied lock | exit with lock code 1, `run.json` not read, no effects |
| T37a | runner | chain `resume → advance` under one lock | no self-refusal; `advance` call without `RunLock` token — error |
| T37b | runner | state read before acquiring lock changed by another process | read fresh under lock, fresh version used |
| T38 | smoke (live) | parent killed with live child discovery via real chain `uv run … discovery` | `flock` from third process occupied until discovery exits; git/gh descendants do not hold the descriptor |
| T39 | runner | recovery: `status` → 20 / 0 / 10 / 11 | stop `session_unverifiable` (each), `start` not called |
| T40 | contract | vendored `self_hash` on fixture signed by `approve`; CRLF variant | == `approved_content_hash`; CRLF — same |
| T41 | runner | recovery: `status` → 1; code without envelope | stop `session_state_unknown`, `start` not called |
| T42 | runner | final engineer-brief: `traces_to` ≠ `["upstream.md"]` | stop, brief not published |
| T43 | runner/E1 | source-layer `brief.md` + `upstream.md` | E1 passes; twin — substitution → refusal |
| T44 | brief_tools | `brief-approve`: code 0, policy before and after == `W`, file matched | print command [6] |
| T44a | brief_tools | drift between merge and **first** `brief-approve` | refusal without neighbor call with confirmation string; after comment — repeat passes |
| T44b | brief_tools | drift **after** successful `brief-approve`, before engineer | engineer-preflight refuses; after comment — passes |
| T45 | brief_tools | `approve` → 1 / each reason 2 / 10 / 11; code 0 but envelope does not mirror merge | refusal, without command [6]; at 10/11 — "signature written" |
| T46 | brief_tools | policy changed during `approve`; unavailable after | refusal "outcome not confirmed" |
| T47 | brief_tools | `brief-propose`: merged / open / open with drifted pin (original pin preserved, drift reported) / closed / branch without PR / branch without PR after base advancement / nothing / foreign file in base / two PRs of same branch | as §11.3 p.4; two PRs — "ambiguous" refusal |
| T48 | brief_tools | found PR/branch of same form but different brief bytes; request with different `run_id` / `ws_id` / `purpose` / policy coordinates / non-existent `policy.sha` with same brief | refusal (each field — a pair) |
| T48a | ops | `brief_pr_fact`: `OPEN` with non-empty `merge_commit`; `MERGED` without `merged_by`; unknown `state`; head changed between fact and content reading | `UNAVAILABLE` / re-reading by new SHA, without mixed result |
| T49 | brief_tools | `brief-propose` from run not in `brief_ready` / brief `approved` / `brief_blob` diverges | refusal |
| T50 | brief_tools | `human-merge.sh` on `brief/*`: all matched → merge with `sha=<head_sha>`; refusals before merge (each — pair): no request; not two files / not `added` / in different directories; request not per schema; request ambiguous (duplicate key, second YAML document); `purpose`/`brief` wrong; policy coordinates ≠ SSOT; `brief_self_hash` ≠ brief at same SHA; pin ≠ current; fact `UNAVAILABLE`; body/labels "correct", request wrong → refusal; head changed between check and merge → forge refuses, repeat checks new head | as stated |
| T50a | brief_tools | regression `human-merge.sh`: candidate §I12 (pin from body, version check), other PR with `human-merge-required`, `AUTHORIZED_APPROVER_ACCOUNTS` set → refusal | behavior unchanged |
| T51 | smoke (opt-in) | real discovery: signed brief → `start --upstream --session-id` → `brief` | `traces_to: [upstream.md]`, E1 passes |
| T52 | smoke (opt-in) | two simultaneous `start` with same id and different upstream, without our lock | documents neighbor behavior (F3) for request §11.9; not a gate |

### 11.8. Live acceptance (checkbox criterion)

Full chain §11.1.1 on a tiny subject with a real stakeholder: customer
`--brief-only` → `brief_ready` → brief-PR → review → `make human-merge` → `make
brief-approve` → engineer run to brief publication and E1 (S1). Negative controls
live: manual signature without self-hash — preflight refusal; `--approval-pr` on bundle-PR —
preflight refusal.

**Criterion clarification and acceptance state (owner decision 2026-10-10, partial
acceptance `docs/evidence/2026-10-10-engineer-route-live-run.md`):**

- The engineer run step is credited by publication of the engineer-brief, E1 and materialization of
  the source layer. S1 authoring is not required for this: in that acceptance **E1 was performed,
  S1 authoring not started** (`stopped_preflight`, target has no `profiles/team-exp.yaml`).
  This is not a claim that S1 was completed entirely.
- The second negative control is replaced: `--approval-pr` on a **merged PR of unacceptable
  composition** (changes only a foreign file, merged into default branch; upstream —
  the same correct signed brief). Expected — preflight refusal `pr_files` before
  run creation and discovery call. A real bundle-PR is **not** checked by this control.
- Steps "review brief-PR" and "`make human-merge`" in that acceptance **were not performed**: brief-PR
  was merged via web interface. This is not a criterion clarification but an incomplete part of the acceptance:
  the acceptance is partial, E2 checkbox is open until a live run of these steps on the nearest
  real brief-PR (`TODO.md` `@id:spec-loop-need-brief-human-merge-live`).

**Guarantee scope (Q5):** approval origin guarantee — **only for engineer entry
via `--need`**; engineer entry via E1 `--brief` does not give it (F10) — separate TODO
item. **Known recovery limitation:** until request §11.9 p.1, loss of a successful `start` response
makes the engineer run non-recoverable — continuation via
`--new-run` with repeated interview (§11.4.5); limitation accepted by owner 2026-10-08.
Both caveats — in evidence text.

Evidence — `docs/evidence/<date>-engineer-route-live-run.md`.

### 11.9. Request to neighbor (discovery, inbox per ADR-ECO-006)

We do not make changes to the neighbor ourselves. Request filed 2026-10-08 — **discovery#63**
(`slug: session-upstream-provenance`):

1. Public fingerprint of accepted upstream for a session (envelope `status`/`brief` or
   brief render): self-hash of session's `upstream.md`. Removes `session_unverifiable`.
2. Typed state at `status`: "no session" / "reservation" / "unreadable".
   Will allow safely repeating `start` after unknown.
3. Exclusive and validating completion of reservation: two simultaneous `start` with same
   id do not both write header; completion refuses on journal remnants.

Until the response E2 operates fail-closed (§11.4.5); normal path does not depend on the request.

### 11.10. Owner decisions (2026-10-08)

| Question | Decision |
|---|---|
| Q1 | `--brief-only` + terminal `brief_ready` for customer — **yes** (§11.2) |
| Q2 | Policy check — until `completed_at`; after — approval evidence and source-layer immutability (§11.4.3) |
| Q3 | Write-ahead id for customer — separate task |
| Q4 | `--repropose` — outside E2 |
| Q5 | E1 `--brief` hardening — separate TODO; guarantee — only for engineer `--need`, explicitly in acceptance (§11.8) |
| Extension | `human-merge.sh` for `brief/*` — within E2 scope: request by head SHA, merge only of verified SHA, refusals before merge, body/labels do not replace request, candidate unchanged (§11.3 p.6, T50/T50a) |
| Recovery | Non-recoverability after losing successful `start` response until §11.9 — accepted for E2, explicitly in acceptance (§11.8) |

### 11.11. Out of scope

- Variant B; E1 `--brief` hardening (Q5); `--repropose` (Q4); write-ahead id for
  customer (Q3).
- Protection of local artifacts from deliberate substitution — authoring agent sandbox.
- Neighbor debt `admit-hash-total` — ours is closed more strictly (§11.4.2 p.2), neighbor's remains.
