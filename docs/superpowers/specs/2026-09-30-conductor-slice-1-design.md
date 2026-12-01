# conductor — Slice 1 "accounting"

Date: 2026-09-30. Status: **draft, rev 17** (rev 16 approved by owner 2026-10-01) — design agreed with owner on
parts 1–5 in brainstorm 2026-09-30. Local Codex cycle: round 1 —
10 major / 2 minor (rev 2: reopening after closure, quarantine exit,
initialization with quarantine, ambiguous server responses, stable call tracking,
response identity, series table, start of silence, marker placement, tier criteria,
pinning, nudge tests). Round 2 — 8 major /
3 minor, edges of the same mechanisms (rev 3: confirmation is a function of the current
set, reopening from history without a marker, `init-state --recover`,
mutable queue marker, draft→ready as a move, rate limit block,
failure question livability, A7 split). Round 3 — 4 major (rev 4: rate limit block —
common host file by installation, opening period in closure proof,
actual identity of target after issue transfer, priority
of reopening rows). Round 4 — 3 major / 1 minor (rev 5: target "creation in
repo", doubling reset only by success of same mutation class, loss of block
without automatic resumption, attempt status `rate_limited`). Round 5 —
4 major, 3 of which are rate-limit again (third consecutive round of same class): per
the "class not instance" rule rev 6 replaces the mechanism — block is derived
from installation call log with `begin`/`end`, unknown = 65 min with
named risk (owner decision); plus detection of a merged PR from
an open issue and GraphQL limit. rev 7 — owner decisions 2026-10-01:
failure episode with one question (§5.4); unknown-deadline limit — 1/2/4/8 h
(§5.5). Round 6 — 2 major (rev 8: `!` in marker values, `after_send` point
relative to both logs, `includeClosedPrs`). Round 7 —
1 major / 1 minor (rev 9: mutation identity instead of step number; zero
remainder on success — `ok` with block). Round 8 — 1 major (rev 10: delay key `effect_key` without plan revision). Round 9 — spec converged (0 blocker/major). rev 11 — owner
review 2026-10-01 (`_cowork_output/2026-10-01-conductor-slice1-review.md`):
R1 opening period after **any** closure, R2 unknown-deadline series
by operation class (regression of round 4 finding, introduced in rev 7), R3
fresh target coverage check, R4 transport without following redirects
(correction of `gh api` choice — to be agreed), R5 schedule completeness and availability
separately, R6 general spec table. Round 10 (full recheck
of all findings 1–9 and R1–R6) — R1, R5 partially + 1 major (rev 12: basis (b)
for reopened issues of any origin, availability by unique
timer slots, mandatory coverage = umbrella profile, remaining `gh` in
text). Round 11 — R5 partially + 1 major / 1 minor (rev 13: completeness only
by timer runs, stable execution fact identity in keys,
`calls.jsonl` — mutations only). Round 12 — 1 major (rev 14: `wait-id` and
`fact_id` of structural `@trigger`). Round 13 — last by owner stop rule:
1 major (second case of class "marker value grammar",
after K6-1 — mechanism fixed: all identifiers in marker — hashes
of canonical serialization) + 1 minor (full marker key in `close_shipped`
table); fixed without a new round, **spec converged per
rule**. rev 16 — owner review of rev 15 (receipt
`_cowork_output/2026-10-01-conductor-slice1-rev15-followup.md`): no remarks;
R4 transport fix **accepted by owner 2026-10-01** and recorded.
rev 17 — owner review of plans A/B 2026-10-01 (`owner-review-plans-2026-10-01.md`,
decisions 1–6): fleet state catalog `/srv/conductor/opstate` and host lock outside
it (§4.2); lock taken by the write process itself (§4.6, §8); `MK-EDITED` — finding without
question (§4.4); run ceiling from CLI (§5.1 step 6); verify — independent read of
target (§5.2); effect search before scheduling (§5.3); address — only open thread,
"no open delivery address" (§1, §7.2–7.3); nudge history — in all producer threads (§7.3); acceptance mini-fleet does not read the real umbrella (§9.1);
re-read: basis for `close` response and confirmation before closure
are re-read (§7.5), PR need before nudge — also (§7.4). `fact_id`
issue — id of `closed` event (§7.1) preserved: proposal to replace it with
`closedAt` was not accepted by owner.
General design: `docs/superpowers/specs/2026-09-29-conductor-design.md` (hereafter
"general spec", §N without prefix — its sections; edits to it — §12 of this spec and
diff `general-spec-edits.diff` alongside). Plan item: `TODO.md` `@id:conductor`
(epic `eco.tooling`). Slice 0 accepted 2026-09-30 and running on
`vmi3423913` hourly at level 0.

## 0. Why and what counts as success

Slice 0 shows who is waiting for whom. Slice 1 makes it so **participants
learn about this without the owner**: the owner sees their questions in one place,
the consumer — that their prerequisite is fulfilled, the producer and PR author — that
they are being waited for, shipped work is closed with an explanation. All — comments and
issue states from a separate actor `conductor[bot]`; no branches, no PRs.

Slice success:

1. Sandbox acceptance passed for all scenarios §9 with receipt §9.4.
2. In the fleet shadow and all four tiers §10 passed per transition rule §10.2.
3. No record that fails re-verification §5 (the log and adapter call tracking show this).
4. Revocation (`enabled_actions` without the action; `autonomy = 0`; key deletion)
   stops records from the next step, shown both in the sandbox and
   by sequence tests.

## 1. Boundaries

**Slice actions:** `owner_queue`, `notify_satisfied`, `nudge`, `pr_nudge`,
`close_shipped` (all — level 1, §5.1). Boundary: **comments and issue
states**, no branches or PRs.

**Out of scope:**

- `todo_hygiene_pr` → slice 1b (branches and PRs, generation automaton §5.9).
- `request_triage` and mechanical part §6.2 → slice 2 (depend on request protocol
  ADR-ECO-012).
- Execution of owner responses, except `close` on `GR-SHIPPED-OPEN` (§6.2).
- `launch` permissions, delivery generations — slice 3.
- Reading CI logs (the App has no `actions` permissions).

**TODO-only consumer** (item without requests, §5.7 "address — todo_hygiene_pr")
has no delivery address in slice 1: `notify_satisfied` writes to log and
output the reason `delivery channel — slice 1b`; this is not considered delivered;
no new channel is invented (e.g., a comment on an arbitrary repo issue).
Delivery address — only an **open** thread (owner decision 2026-10-01):
threads at consumer or producer exist but are all closed → reason `no open
delivery address` — this is not delivery and not a 1b case; the request is not reopened,
no arbitrary thread is searched.

**Graph reads** remain as in slice 0 (host read credentials). App token and JWT are used only for slice writes and for pre-write service checks of the step (key, installation, coverage, fresh target read — §5.1) via HTTP adapter §4.5.

## 2. Enabling: `enabled_actions` and shadow

### 2.1 Roadmap field

```toml
autonomy        = 1
enabled_actions = ["owner_queue", "notify_satisfied"]
```

Write permission = **all** conditions: `autonomy` sufficient for position level
(§2.4) **and** action is in `enabled_actions` **and** other step checks (§5).

- Field absent or list empty → no records (of any slice action).
- Unknown name → `RM-INVALID` (configuration error): no records, run
  continues as with `RM-INVALID` (§2.2).
- `nudge` and `pr_nudge` are **different** names; enabled separately.
- Field re-read from `origin/<default>` of umbrella **before each step**
  (§5). An action removed from the list is not completed even partially: an already
  done first step of `close_shipped` remains, output shows
  "partial: step 2 revoked" (§7.6).

### 2.2 Shadow

Host mode `shadow = true` (host config §4.2, not roadmap). In shadow
the scheduler and step checks (§5) execute fully, **except sending
the mutation**; the mutation interface is not called, mutation tracking (§4.7) confirms this.

Log of each proposed record carries two flags:

- `admissible_when_enabled` — the record would pass all checks if the action
  were enabled and level sufficient; on a negative value — blocking
  condition by name (`writer`, `key`, `coverage`, `fence`,
  `evidence_changed`, …);
- `allowed_by_roadmap` — current roadmap permits the record (level and
  `enabled_actions`). With `autonomy = 0` always `false`, and blocking
  condition — `autonomy`.

Shadow proposals are **not executed** and are never replayed as a queue:
after leaving shadow each run recomputes actions from scratch (I7).

## 3. Operational state — definition

**I7 (clarification, verbatim into general spec):** "Operational state does not
provide authority and does not prove an action was performed. It is
used only for protective blocks and delays, and for
forming questions about operational failures; such questions go through the usual
authorization protocol."

Operational state stores exactly four types of records: mutation attempts,
failure series, quarantine (§4.6, by profile) and rate-limit block (§5.5, shared
for host by installation). The log (§4.7) is diagnostics and **not** operational
state: nothing is read from it when making decisions.

## 4. Architecture

### 4.1 Modules

```
conductor/
  host_config.py   # §4.2 — host config reading
  gh_app.py        # §4.3 — JWT, installation token, key check
  markers.py       # §4.4 — encoder/decoder for control messages §5.10
  opstate.py       # §4.6 — attempts, failure series, quarantine
  journal.py       # §4.7 — log and mutation tracking
  gh_write.py      # §4.5 — HTTP App adapter (urllib, no redirects)
  writer.py        # §5 — sole step executor
  actions/
    owner_queue.py
    answers.py     # owner responses, derived question (§6.2)
    notify.py      # notify_satisfied
    nudge.py       # nudge, pr_nudge (age, silence, §7.3–7.4)
    close.py       # close_shipped
```

Schedulers `actions/*` — pure functions: (slice 0 core result + fresh
reads) → list of plan records `{action, subject, revision, evidence,
target, steps[], expected}` (§5.0). Only `writer.py` can write, through
`gh_write.py`. Existing core modules receive no records.

### 4.2 Host config

`/srv/conductor/conductor.toml` (outside git, owned by service user):

```toml
[app]
app_id          = 123456
installation_id = 7890123
private_key     = "/srv/conductor/keys/conductor.pem"

[run]
profile   = "fleet"               # fleet | acceptance
shadow    = true
state_dir = "/srv/conductor/opstate"  # not state/: runs/ and slice 0 lock are there
# lock    = "/srv/conductor/state/conductor.lock"  # default; one per host

[acceptance]                      # only with profile = "acceptance"
sandbox     = "<owner>/conductor-sandbox"
outside     = ["<owner>/conductor-sandbox-outside"]  # fence fixture, §9.3 A10
stop_points = []                  # names from §9.2
```

Config error (no file, unknown key, `stop_points` or `[acceptance]` in
`fleet` profile) → `CFG-INVALID`, no records, reads and output — as in
slice 0. Profile `acceptance` — separate file `/srv/conductor/acceptance.toml`
with its own `state_dir`; `state_dir` matching production — `CFG-INVALID`. Host lock
(`[run] lock`, default `/srv/conductor/state/conductor.lock`) — one for all
profiles (they share installation log §5.5) and outside any `state_dir`:
recovery and `init-state --recover` do not move it; lock inside `state_dir` — `CFG-INVALID`.

### 4.3 `gh_app.py`

- JWT RS256 (PyJWT[crypto]) from host key; `iat = now − 60 s`, `exp = now +
  9 min`.
- **Key check** before each step: fresh JWT and `GET /app` with that JWT.
  A valid installation token does not prove the key (key could be deleted after token was issued).
- Installation token: `POST /app/installations/{id}/access_tokens`, stored
  only in process memory; renewed if less than 10 min to expiry.
- Token and JWT live only in process memory and are passed only in
  `Authorization` header of the own HTTP adapter (§4.5); they do not reach environment of
  child processes, files, or `gh`. No token → no record; no fallback to saved `gh` account.
- Token renewal does not retry a mutation with an uncertain outcome (§5.3).
- Secrets (key, JWT, token, `Authorization` header) do not reach
  the log, snapshot, error text, mutation tracking and installation log; adapter error text goes through
  a filter that strips `ghs_…`/`ghp_…`/`github_pat_…`/`eyJ…`/PEM blocks before
  writing.

All calls with App token or JWT (token issuance, `GET /app`, installation check,
mutations) go through rate-limit check (§5.5) **before** sending. Installation check §8.2 — at run start; coverage of a specific repo —
with a fresh request before each write to it (§5.1, step 7).

### 4.4 `markers.py`

Unified format (§5.4 edit under §5.10): `<!-- conductor:v1 <kind> k=v … -->`,
keys in canonical order (alphabetical). **Field values** (rev 15 —
mechanism instead of alphabet extension): each identifier (`id`, `wait`,
`evidence`, `node`, `pr`, `p`, `period`, `projection`) is recorded as
`h1-<hex>` = first 16 hex of `sha256` of canonical serialization — JSON array
`[type, tuple fields…]` in UTF-8 without spaces, keys and strings as-is
(repo — canonical name, path normalized); `n` — decimal integer.
Value alphabet — `[a-z0-9-]+`; any other character — marker is
invalid. Encoder and search (§5.4 `effect_key`, marker search)
use the same function; prefix `h1` — serialization version. Original
readable text (condition, path, PR id) goes into the comment body, not the
marker.
Slice kinds and their fields (other fields or kind — marker is invalid):

| Kind | Fields |
|---|---|
| `q` | `id` |
| `sat` | `wait`, `evidence` |
| `nudge` | `wait`, `p`, `n` |
| `prnudge` | `pr`, `n` |
| `close` | `node`, `period`, `evidence` |
| `queue` | `projection` |

**Placement.** Control block — exactly one, **as the last non-empty line**
of the comment body (or queue body); a body where `conductor:v1` substring
appears more than once or not in the last line carries no marker
(`MK-MALFORMED` to log). Any source text inserted into a record
(headings, evidence, quotes) is escaped: `<!--` → `&lt;!--`,
`conductor:` → `conductor&#58;`. Thus a quote cannot become a marker even in
the App's own comment.

Valid only a marker of an **event** (all kinds except `queue`) whose
author is `conductor[bot]` (App bot from config) **and** `updated_at =
created_at`. The `queue` marker — a marker of a mutable **projection**: the queue body
is routinely overwritten, the edit ban does not apply to it and
`MK-EDITED` is not generated; it proves nothing, it only carries the hash of
the projection for comparison "body equals computed" (manual edit of body —
a discrepancy which the next step 1 of the queue overwrites). An edited marker is
invalid, finding `MK-EDITED` in snapshot and output (owner decision
2026-10-01: without question — the question has no actionable choice); not counted as delivery,
new record goes through full §5 authorization. If the edit leads to
a repeated protocol error, the usual escalation applies. A correct-kind marker from another author — not an event (`MK-FOREIGN` to log, no question).

### 4.5 `gh_write.py`: HTTP App adapter

**Transport** (rev 11, R4; owner decision 2026-10-01 — replaces `gh api`
for App/JWT calls): all calls with App token or JWT — step checks
(§5.1: key, coverage, fresh target read) and mutations — go through
the own HTTP adapter on the standard library (`urllib.request`) with
a redirect handler that **rejects** any 3xx (301,
302, 303, 307, 308) instead of following. `gh api` does not allow preventing
redirect following, so it is not used for these calls;
reads with host read credentials remain as in slice 0. 3xx on
target check → `TARGET-MOVED` (withdrawn); 3xx on mutation → `failed`
(redirect — not application) with reason `TARGET-MOVED`, the new address
is not requested; the next run re-plans and re-authorizes it.

Sole mutation adapter — `gh_write.py` on top of this transport, with
explicit method, endpoint and repo; issue or PR is determined by API data
(`pull_request` in `GET /issues/N` response), not by number. The slice mutation set is closed: `POST /repos/{r}/issues/{n}/comments`,
`PATCH /repos/{r}/issues/{n}` (`body`; `state=closed,
state_reason=completed`), `POST /repos/{r}/issues` (queue creation),
pinning — GraphQL `pinIssue`. Any other call — program error
(test enumerates whitelist). Contractual test of the real adapter
against a local HTTP server: 301/302/307/308 on GET and on POST/PATCH —
no repeat request to `Location`.

Call outcomes:

- `ok` — 2xx and body parsed; for GraphQL — also no `errors`, result field not `null`;
- `failed` — **proven** rejection before application: HTTP 400, 401, 403, 404,
  410, 422; GraphQL `errors` with type `NOT_FOUND`, `FORBIDDEN`,
  `UNPROCESSABLE`;
- `rate_limited` — rate limit rejection: 403/429 with `x-ratelimit-remaining: 0`
  or `retry-after`, secondary limit; GraphQL — HTTP 200 with `errors` of type
  `RATE_LIMITED` (priority over `uncertain` branch): proven rejection **and** block on
  immediate retry — separate flags (§5.5);
- `uncertain` — everything else: 5xx, 408, other codes, server timeout, disconnect,
  client timeout, process interrupted, response unparsed, other GraphQL
  `errors`.

Rejection before sending (§5.1 checks) is not a call outcome. For steps
idempotent by content (body, closure, pinning), `uncertain`
goes the same §5.3 path — retry does not create a second object, but
the delay rule is not relaxed for them (single mechanism).

### 4.6 `opstate.py`

Files in `state_dir`: `attempts.jsonl`, `failures.json`, `quarantine.json`,
`INIT` (initialization marker).

**Durability:** file replacement — to a temp file in the same directory,
`fsync(file)`, `rename`, `fsync(dir)`; `attempts.jsonl` line is appended with
`fsync` of the file.

All state operations — under the same `flock` as the run: host lock
(§4.2) is taken **by the process itself** of each write command — `run --config`,
`init-state`, `init-state --recover`; busy — command does not execute (`run` —
run skipped, like `flock -n -E 0`). External wrapper is not needed and
not used: two manual processes, manual and timer, `run` and `--recover` do not
overlap by design.

**Attempt:** before sending the mutation, write `{attempt_id, action, subject,
mutation_id, effect_key, target, marker_key, started_at, status: "in_flight"}`. Failed to
write → mutation not sent, **global revocation** of run records,
finding `OPSTATE-WRITE` (level `error`) in snapshot and exit code 4:
local failure visible in output and dispatcher, not in owner queue
(cannot write there either). After checking the result (§5.0 step 3), append outcome
`ok | failed | rate_limited | uncertain` (for `rate_limited` — after
the `end` line of the installation call log §5.5). An attempt remaining `in_flight` after interruption
is considered **uncertain**, even if the process crashed before sending.

**Failure series** — §5.4.

**Quarantine.** State lost or damaged (file absent when `INIT` exists,
parse error, file inconsistency) → finding `OPSTATE-LOST` and **recovery** in a single transition, by steps:

1. damaged files moved to `corrupt/<ts>/` (not deleted);
2. durably write `quarantine.json` with `started_at` and new state
   generation number `generation = previous + 1` (previous unknown →
   `1` and `unknown_previous` flag);
3. create empty `attempts.jsonl` and `failures.json` with this generation.

Failure of any step → no records; next run restarts recovery
from step 1 (steps are repeatable). State is healthy when all files
parse and carry the same generation; then only the
quarantine period applies: 65 minutes from `started_at`, process restart does not shorten it.
Repeated damage after recovery — new transition with new
quarantine. 65 minutes — **protective delay**, not a
guarantee that all previously sent mutations have manifested; for comments
the named risk of a late duplicate remains (§5.4 of general spec). After quarantine
permission does not arise automatically: the run re-reads deleted
objects and markers, recomputes actions and passes all §5 checks.

**Initialization.** `conductor init-state --config <path>` — explicit first-run command: under `flock` creates `INIT`, empty generation-1 state
**and quarantine** with `started_at = now` (first run is indistinguishable from full
state directory loss — delay is maintained in both cases). Directory not empty
(any file, including `corrupt/`) → reject, nothing changes: repeated
initialization does not reset the delay. `INIT` is written
**last**; interrupted initialization leaves the directory without `INIT`.
Normal `run` with no `INIT` does not guess "new installation or
loss": no records, finding `OPSTATE-UNINITIALIZED`. Non-empty directory
without `INIT` (only `INIT` lost, interrupted initialization) —
`init-state --recover`: under `flock` moves all contents to
`corrupt/<ts>/`, then executes recovery steps 2–3 and writes `INIT`
last; failure of any step → repeat the command (steps are repeatable).
`INIT` present, other files absent → recovery with quarantine (above).

### 4.7 `journal.py`: log and mutation tracking

Run log (`runs/<ts>/journal.jsonl` alongside snapshot) — one line per
proposed record and step: action, subject, revision, evidence,
shadow flags (§2.2), outcome, reason, marker key.

**Mutation tracking** (`runs/<ts>/calls.jsonl`) — only the **mutation**
interface of `gh_write.py` (service calls App/JWT — key, installation, coverage, fresh
target read — not included here, their tracking is in the installation call log §5.5).
Per mutation, including pre-send rejection, two lines with
`fsync` each: `intent` (`{seq, attempt_id, method, endpoint, repo,
marker_key, body_sha256}`) — **before** sending and after recording attempt
(§4.6); `result` (`{seq, sent: bool, outcome, status_code}`) — after.
No request body, tokens, JWT or headers. `intent` without `result` —
"may have been sent". Run tracking is **complete** when the last line is
`run-end` and each `intent` has a `result`.

Negative result ("call was not sent") is proven only by
complete tracking consistent with `attempts.jsonl` of the same run: no
`intent` for the target or `result.sent=false`. Incomplete tracking
does not prove a negative result.

## 5. Write step

### 5.1 Checks before each step

Immediately before **each** mutation, in this order; first violated condition — reason for rejection in log:

1. **Profile fence:** target ∈ allowed repos of profile. `fleet` — manifest repos ∪ umbrella; `acceptance` — only `sandbox`. Target outside fence →
   `FENCE`, no mutation. Check is static and comes **before** installation coverage, so a fence rejection is not masked by a coverage rejection.
2. **State:** initialized, quarantine not active.
3. **Roadmap** re-read from `origin/<default>` of umbrella (`git fetch` +
   `show`), valid.
4. **Writer:** `hostname = writer_host`, `now ≥ writer_since + 65 min`.
5. **Key:** fresh JWT, `GET /app` = 200, `id` = config `app_id`.
6. **Permission:** position level ≥ 1 (§2.4), action ∈ `enabled_actions`;
   in shadow — computed but mutation not sent (§2.2). Level computed from
   step 3 roadmap: run ceiling `run_level = min(--level, autonomy)` (G §2.4;
   `--level` default 0, with `--replay` and non-origin roadmap — 0: offline
   inputs are not a source of live mutations; timer passes `--level 3`), position
   level — from fresh class, focus and `focus.autonomy` of its node. Run ceiling below level — global revocation; position level below — only this record is withdrawn.
7. **Coverage:** fresh authoritative request before **each** step —
   `GET /repos/{owner}/{repo}/installation` with fresh JWT (no redirects): 200 and `id` = config `installation_id`. 404 →
   `ID-REPO-UNCOVERED`, no mutation; any other error → no mutation
   (pre-send rejection). Startup installation list (§8.2) — only for
   planning, not for authorization.
8. **Subject:** fresh read of target and subject; revision and evidence
   match the plan record; owner response (if any) still valid.
   **Target — existing object** (comment, edit, closure,
   pinning): fresh read without following
   redirects returns an object whose repo (`repository_url`, by
   canonical name) and number equal the planned ones; redirect
   (transferred issue) or mismatch → **withdrawn** (`TARGET-MOVED`), mutation
   not sent; next run re-plans to the new address, and
   fence (step 1) and coverage (step 7) are checked for it. Mutation endpoint
   is built only from planned and verified repo and number.
   **Target — creation in repo** (only queue creation): `GET /repos/{r}`
   without following redirects returns the planned
   canonical name (repo renamed/transferred → `TARGET-MOVED`), and
   repeated queue search (§6.1, open and closed) is empty; number
   is taken from creation response, verified at the verify step and used by
   subsequent steps as a target — existing object.
8a. **Rate-limit block:** an active block from the installation call log
   (§5.5) in the past; otherwise — global revocation of run records (limit is at
   the installation, not the step).
9. **Retry delay:** for the same effect key `effect_key` (§5.4) no attempt
   `in_flight` or `uncertain` younger than 60 minutes (§5.3).
10. **Budget:** run attempt counter < `max_writes_per_run`.

Checks 3–5 violated, writer withdrawn, or `autonomy` dropped below level → **global
revocation**: run records stop. Check 6 violated only by `enabled_actions`
→ **action revocation**: its steps are not executed, others continue.
Check 8 violated → **withdrawn**: plan record is re-planned by next run.
Check 2 violated → run records stop.

### 5.2 Step outcome matrix

| Outcome | Meaning | This run | Next run |
|---|---|---|---|
| success | mutation `ok`, verification matched (verify — **independent** read of target after mutation: comment by id, issue, `isPinned`; mutation response does not prove effect; not read or mismatch — uncertain) | next action step | — |
| withdrawn | evidence/revision changed (step 8) | do not execute | recompute from scratch |
| action revocation | step 6 for this action | action steps not executed | per roadmap |
| global revocation | steps 3–5, writer, `autonomy` | records stopped | per roadmap |
| fence | step 1 | no mutation, `FENCE` | same — data/config error |
| delay | step 9 | step not executed | after delay |
| failure | `failed` | dependent steps not executed | retry; series §5.4 |
| uncertain | `uncertain` or `in_flight` | step not retried, dependents not executed | search by identity; retry no earlier than §5.3 |
| limit | `rate_limited` or step 8a | records stopped | after active block (§5.5) |
| budget | step 10 | records stopped, `RUN-BUDGET` | remainder |

Uncertainty and failure block **dependent** steps of the same action on the
same subject in this run; independent records continue.

`max_writes_per_run` counts mutation **attempts** — each send, including
uncertain and `failed`; pre-send rejection is not an attempt.

### 5.3 Uncertain outcome

- Next run **before planning** searches for the result of each incomplete
  attempt by identity stored in it (`op` and expected: marker in thread,
  queue body sha256, `closed`/`completed`, pinning, found queue).
  Found → step done, attempt gets outcome `ok` appended and its effect delay
  is lifted; found effect does not grant authorization (I7). Not found or read failed — attempt unchanged.
- Not found → retry allowed no earlier than `started_at + 60 min` of the stored
  attempt. Manual run does **not** bypass this delay: it is counted from
  the moment of the attempt in operational state, not from the timer.
- Residual risk: a comment arriving after an hour will produce a duplicate — this is acknowledged
  and not masked (§5.4 of general spec). Steps idempotent by content
  (queue body, issue state) do not produce duplicates.

### 5.4 Failure series and question to owner

**Mutation identity** `mutation_id = (action, subject, significant revision,
operation, canonical target, event key)`: operation — `comment`,
`create`, `body`, `pin`, `close`; target — `repo#N` or repo for `create`;
event key — marker key for comments (`q:<id>`,
`sat:<wait>:<evidence>`, …), operation name for others. Two new questions
or two addresses of one wait — different mutations. Significant revision — hash
of plan record evidence. `mutation_id` — attempt key (§4.6), call
tracking and failure series.

**Effect key** `effect_key = (operation, canonical target, event
key)` — **without** action, subject and revision: what will remain in
GitHub after sending. For queue `create` — `(create, <repo>,
owner-queue)` regardless of projection contents; for comment —
`(comment, repo#N, marker key)`. Retry delay (step 9 §5.1, §5.3)
searches uncertain attempts by `effect_key`: changing the plan revision
(new question in projection, new evidence) does not bypass the delay.
Revision remains for re-checking authorization (step 8 §5.1).

Series key = `mutation_id`. A mutation is sent at most once per
run, so the key has exactly one event per run; transition — by
table (first matching row):

| Key event in run | Series |
|---|---|
| sent, `ok` | 0 |
| sent, `failed` | +1 |
| sent, `uncertain` | unchanged |
| sent, `rate_limited` | unchanged |
| not sent: delay after uncertain attempt of this key (§5.3) | unchanged |
| not sent for any other reason (withdrawn, revocation, budget, fence, quarantine, no plan record) | 0 |

Withdrawal, revocation, budget, fence and uncertainty — not a failure; "consecutive"
means "without a run where the step was not sent for a reason other than
delay of its own uncertain attempt". Pre-send local rejection
(`OPSTATE-WRITE`) is not part of the series — it is global and visible as a finding (§4.6).

- series **≥ 2** → **failure episode** (owner decision 2026-10-01). Episode
  starts at the first series failure and ends at step success (or series reset
  per table above). Local episode record in `failures.json`:
  `mutation_id`, error class (`failed`-code or GraphQL type),
  consecutive `run_id`s, times, anonymized diagnostics
  (no request bodies, tokens or headers).
- Per episode — **one** question via regular `owner_queue` (kind
  `op-failure`, options `retry` / `keep`):
  `question-id = sha256("op-failure", series key, run_id of first episode failure,
  options)[:8]`. A new failure of the same episode does not change the id
  and does not trigger a new mention; an undelivered question (queue
  disabled, budget) is delivered by subsequent runs while the episode is
  open; delivery is deduplicated by marker `q:<id>`. A closed episode
  removes the question from the queue projection; new episode — new id.
- Response to `op-failure` in slice 1 is not executed (§6.2): "response accepted;
  execution unavailable". The question is an exception to the positive criterion
  §5.7 accepted by the owner: it reports a recurring failure that
  otherwise is not visible outside the host.
- Own queue broken (failure `owner_queue`, `GR-QUEUE-*`) or global block active (quarantine, limit, revocation) → question remains only in
  local output and snapshot; no alternative write channel.

Loss of `failures.json` → quarantine (§4.6) and restart from zero.

### 5.5 Rate-limit block

One mechanism: **installation call log**; active block derived from it
**is derived** and durably saved as `blocked_until`. The policy below —
conductor's choice (owner decision 2026-10-01), not a GitHub promise.

- File on host, shared for all profiles:
  `/srv/conductor/shared/app-calls-<app_id>-<installation_id>.jsonl`;
  lines appended with `fsync`; path is not configurable by profile.
- **Every** call with App token or JWT (token issuance, `GET /app`,
  installation and coverage check, fresh target read, mutations) — two
  lines: `begin` `{seq, at, class}` **before**
  sending; `end` `{seq, at, outcome, status_code, retry_after_s,
  ratelimit_reset, ratelimit_remaining, blocked_until}` after. Only
  numeric limit parameters — no request bodies or authorization headers. Failed to
  write `begin` → no call.
- **Limit indicators:** 403/429 with `x-ratelimit-remaining: 0` or
  `retry-after`, secondary limit message; GraphQL — `errors` of type
  `RATE_LIMITED`. Regular 403 without these indicators — `failed`, not limit.
  Successful response (`ok`) with `x-ratelimit-remaining: 0` remains `ok`, but
  sets block until `x-ratelimit-reset` for subsequent calls.
- **Deadline known:** `Retry-After` present → `at + retry-after` (fully,
  no upper bound); primary limit exhausted → `x-ratelimit-reset`.
- **Deadline unknown** — limit without both headers, `begin` without `end`
  (interrupted call), lost or unparseable log (except for a truncated last line — it counts as `begin` without `end` with `at` =
  file modification time): block `1 h · 2^k`, `k` = 0, 1, 2, 3 — 1, 2, 4,
  maximum 8 hours. `k` tracked **per operation class** — `create` (`POST
  …/comments`, `POST …/issues`), `update` (`PATCH …/issues/{n}`,
  `pinIssue`), `service` (token issuance, `GET /app`, installation,
  coverage and target checks); event belongs to the class of its `begin`. Class `k`
  resets only by a successful call **of the same class**: mandatory
  successful `GET /app` before a step does not reset the `create` series. Lost
  log — one unknown-deadline event for all classes with `k = 0`.
  `blocked_until` — shared for the installation, regardless of class.
- Lost/unparseable log moved to `corrupt/`, new one starts with an
  unknown-deadline event record, finding
  `RATE-STATE-LOST`. The first `init-state` on the host creates an empty log.
- `blocked_until` = maximum over all active deadlines; stored durably and
  active between manual runs and profiles (step 8a §5.1).
  Until deadline — **no** installation calls, including attempting to publish
  a question about the limit itself (it remains in local output).
- After deadline the block does not grant permission on its own: the next step goes through all
  §5.1 checks again (key, installation, roadmap, subject). An uncertain
  mutation is **not** resent after limit recovery — its path
  is only §5.3 (identity search, delay).

Host read-credential reads are not affected by the block.

## 6. Owner queue and responses

### 6.1 `owner_queue`

Object: issue in umbrella (in profile `acceptance` — in `sandbox`), label
`owner-queue`, author `conductor[bot]`. Search — among **open and
closed** issues with this label and this author.

| Found | Questions exist | Action |
|---|---|---|
| nothing | no | nothing |
| nothing | yes | create issue (body — projection), then steps 2–3 |
| one open | any | steps 1–3 |
| one closed | any | do not reopen; `GR-QUEUE-CLOSED`, no queue records |
| more than one | any | `GR-QUEUE-AMBIGUOUS`, no queue records |

Steps:

1. **Body** — full overwrite with projection: all current questions (with rank,
   §5.7) one line per `Q-<id>`, options with stable names and default option,
   "what unblocks the response"; if no questions — "no questions". At end — `queue` marker with projection hash. Verification: body equals computed.
2. **Pin** (`pinIssue`), if not pinned. Pin failure does not
   block step 3; step 1 failure (body or creation)
   blocks step 3 of this run — questions not published over
   unconfirmed projection. Steps 1–3 — one plan record with these
   dependencies. All three pinning slots taken (GitHub limit) →
   finding `GR-QUEUE-UNPINNED`, output "partial: queue not pinned",
   no attempts until a slot frees. Queue completeness — body
   equals projection, `pinned = true`, each new question's marker exists.
3. **Comment per new question** — `@<owner> Q-<id>: …` with marker
   `q:<id>`. Question is new if no valid marker `q:<id>` in thread.

Body — projection and proves nothing; events (questions, responses)
are recovered from the thread.

### 6.2 Owner responses

Response — a comment in the queue thread from the fleet owner login:
`Q-<id>: <option name | number>` (§5.8, §5.10). The text at the time of reading is used; a response to `Q-<id>` not among current questions is ignored.

**Execution in slice 1** — only `close` on `GR-SHIPPED-OPEN` (§7.5).
Valid response with another option: output "response accepted; execution
unavailable in current slice" — only for the same `question-id`,
recomputed on changes; when the executor arrives, the response
is re-checked per that slice's rules. Execution deadline for
`drop-wait`/`treat-done`/… is not promised.

**Response identity** — `(comment-id, chosen value)`; value —
option name (number translated to name). Editing a comment changes
the value (text at read time is used), deleting removes the response.
**Canonical response set** for `Q-<id>` — list of valid
responses `comment-id:value`, sorted by `comment-id` (number).

**Response conflict.** Set has more than one distinct value → no
response is executed; a **derived confirmation question
`Q-<id'>`** appears:

- `id' = sha256("confirm", id, canonical set, protocol version,
  options in order)[:8]` — function of the **current** set: a new response
  (even repeating the chosen value) or value change changes
  `id'`, and confirmation of the previous `id'` becomes invalid;
- confirmation is tied to the **contents** of the set, not its history:
  if the set returned to the confirmed state (added response deleted, value
  edited back), confirmation is valid again — the owner was choosing
  exactly between these responses. GitHub does not show comment deletions
  in the timeline, and the slice makes no stronger promise;
- options — distinct chosen values in original question option order; `keep` ("do not execute") is added last, only if not already among them;
- confirmation **chooses** the response, but does not remove any §5 checks:
  execution proceeds as for a regular response;
- a new response to the original `Q-<id>` changes the set → `id'` changes, old
  confirmation is invalid (invalidation);
- conflict on the confirmation itself → no new questions, execution
  blocked, output "leave one response on `Q-<id'>`".

## 7. Actions

### 7.1 General

Each action — only on positions output by slice 0 core; none
computes completeness itself — only through §3.4 (requirement §11).
Own conductor records (author `conductor[bot]`) **never** count as movement.

**Execution fact identity** `fact_id` — what goes into marker keys
(`sat:…:<evidence>`, `close:…:<evidence>`), `mutation_id` and
`effect_key` instead of snapshot SHA. SHA of the repo head on which the fact was read
proves freshness of reading and does not go into keys:

- TODO item done → SHA of the first first-parent history commit
  of `origin/<default>` in which the item became `[x]` in the parsed version (like
  period `P` §7.3; unchecking and re-checking — new fact); history
  incomplete → fact unknown, no record;
- issue closed `completed` → id of the `closed` event from timeline (`ClosedEvent.id`;
  `closedAt` — display only: time does not promise uniqueness of
  consecutive closures, owner decision 2026-10-01);
- PR merged → merge commit SHA;
- `done` request (§3.4) → `fact_id` of the item accepted at current revision;
- structural `@trigger` (§3.4 of general spec; wait without prerequisite node):
  `wait-id` = `(consumer repo, consumer @id, canonical condition)`;
  change in condition text — new wait;
  - `date>=YYYY-MM-DD` → `fact_id = date:<YYYY-MM-DD>` (date occurs
    once);
  - `exists:<repo>:<path>` (repo — canonical name, path normalized) →
    SHA of the first first-parent history commit of `origin/<default>` of this repo
    in which the path exists and in the first parent — does not (last appearance);
    path deletion and re-appearance — new fact; incomplete history →
    fact unknown, no record.

`evidence-sha = sha256(fact_id)[:12]`. An unrelated commit to the repo does not change
the key; a genuinely new execution — changes it.

### 7.2 `notify_satisfied`

Identity — triple `(wait, evidence, address)`; marker key
`sat:<wait-id>:<evidence-sha>`; marker searched in thread **of this** address.
Condition: wait verdict `satisfied` (§3.4), consumer open and still
holds wait tag, open address exists (§5.7). Record — comment
"prerequisite fulfilled: by what" with link to evidence. Multiple open
addresses — one record per each; repeat run does not duplicate any. No
address (TODO-only) or all closed — §1. Before sending (step 8 §5.1) with fresh
read verify: address open and no marker, consumer holds tag on
`origin`, execution fact the same.

### 7.3 `nudge`: age and silence

**Wait identity** — edge `(consumer repo, consumer @id,
prerequisite reference)`. Editing the line's heading or owner does not change it.

**Wait period `P`** — SHA of the first first-parent history commit
of `origin/<default>` of the consumer repo in which the edge is in the **parsed**
version of TODO.md and in its first parent — is not (edge sets compared,
not lines). Removing the edge and re-adding — new period (last appearance taken). Incomplete history (shallow clone, unread history)
or ambiguity → age unknown, **no nudge**, output line
"age unknown".

**Age** = `now − date of commit P` (committer date). **Silence** = `now −
max(date P, last movement)`; no movement — silence equals age. "No movement" proven only by complete read of all movement sources
(commit history, PRs, prerequisite thread); any unread
source → silence unknown, no nudge. Movement — commit with prerequisite `@id` in message,
PR with `implements` on it, comment in its thread — all **not** from
`conductor[bot]`. Issue `updated_at` is not movement (also changed by
our comments). Movement resets silence, not age.

Marker key `nudge:<wait-id>:<P>:<n>`; `n` — next number after
the highest `n` of valid markers of this `wait-id` and `P`.

- **First nudge** (`n = 1`): age ≥ `stale_after_days` **and** silence ≥
  `stale_after_days`.
- **Repeat** (`n > 1`), two branches:
  - no movement since last nudge → sufficient `now − last nudge
    ≥ renudge_after_days`;
  - movement occurred → `now − last nudge ≥ renudge_after_days` **and**
    silence (from last movement) ≥ `stale_after_days`.

Nudge — only on positions **with rank** (§4.2), wait verdict `pending`,
open producer address exists; nudge goes to the first open address (by
canonical order). `n` numbering and repeat interval — by wait and
period: `nudge` markers searched in **all** producer threads, including closed
(owner decision 2026-10-01): address change or closure of the first address does not allow
immediate repeat. Otherwise — output line with reason: `no rank` /
`no address` / `no open delivery address` / `marker exists` / `wait not
pending` / `age unknown`.
Nudge text: what is waiting, since when (date `P`), next step.

### 7.4 `pr_nudge`

Key `prnudge:<pr>:<n>`; thresholds and two repeat branches — as for `nudge`, where
age — from **last** `ready_for_review` event (for PR that was never a draft — from `created_at`); PR is currently draft → no nudge; silence — from
max(age start, last movement); movement — commits, reviews,
comments **not** from App. `ready_for_review` event — movement
(resets silence) and start of new age, but not new `n` numbering:
repeat after it goes via "movement occurred" branch and requires full
silence period `stale_after_days`. New PR head — movement, but on its own
does not allow a nudge. Red CI does not allow a nudge: same staleness threshold
needed. For a red PR the text carries names of failed checks at head SHA,
links to them and the note "log not read"; no fix is proposed.
Before sending (step 8 §5.1) need bases are re-read: checks
and approval of current head, draft, head; recomputed need and (for
red) set of failed checks must match the plan text, otherwise nudge
withdrawn; not read — do not write. `updated_at` change — additional
conservative guard, not a replacement for this read.

### 7.5 `close_shipped`

Basis (unified core verdict `GR-SHIPPED-OPEN`, §3.4) — one of:

- (a) issue has an `implements` edge from a PR merged into the **default branch**
  of the repo, via `closingIssuesReferences` (strict reference) — no owner question needed or asked. **Detection:** for each open issue with
  rank slice 1 reads `closedByPullRequestsReferences(includeClosedPrs: true)` (GraphQL,
  paginated) and verifies merge, base = default branch and
  `closingIssuesReferences` of the PR itself; this way a merged PR is found even if there are no
  references to it in TODO or other loaded objects. Not fully read — graph
  `partial`;
- (b) valid owner response `close` on question `GR-SHIPPED-OPEN`
  of the current period (§6.2) — for **any** origin: legacy inbox by
  `accepted_as`, and also an issue reopened after a merged PR (basis (a)
  of the previous period; current period question is set by the `GR-REOPENED`
  row of the table below).

Slug legacy itself is not a basis.

Steps:

1. Comment "execution confirmed: by what" (artifact, SHA, link) with
   marker `close:<node>:<period>:<evidence-sha>`.
2. Close `state=closed, state_reason=completed`.

**Opening period** — from last `reopened` event (any author,
after any closure: App, person, GitHub on merge, other automation)
or from issue creation. Basis is valid only in **its** period:

- (a) — PR merged **after** the start of the current period (merged before reopening
  is not a basis: owner reopened the issue despite it);
- (b) — valid `close` response on current period question:
  `GR-SHIPPED-OPEN` evidence includes the id of the last `reopened`, so
  each period produces a new `question-id` and `evidence-sha`.

Marker key includes period: `close:<node>:<period>:<evidence-sha>`
(`period` — id of last `reopened` or `0`); previous period markers are not
considered.

Rows checked top to bottom, first matching applies.

| State before run | Current period basis | Action |
|---|---|---|
| open, reopened (`reopened` present), basis only in previous periods | none | no records; finding `GR-REOPENED`; current period question (`close` / `keep`) |
| open, marker with **full** current key `(node, period, evidence-sha)` exists | exists | step 2 (marker re-read immediately before it) |
| open, no marker with full current key (marker of different evidence or period does not count) | exists | steps 1–2 |
| open, current period marker exists | none | nothing; output "partial: basis withdrawn" |
| closed `completed`, current period marker exists | — | done |
| closed `completed`, no current period marker | — | target achieved externally; no records |
| closed `not_planned` or reason empty | — | auto-closure stopped; not counted as done |

Before **each** step (step 8 §5.1) the basis is re-read: (a) — PR
merged with same merge SHA and still closes the issue; (b) — response valid
per fresh queue comments **and** basis of the question itself recomputed from
fresh data (item on `origin` — by same canonical TODO parse as
in core: exists and done; then claim linkage — same
`accepted_as` rules; run graph snapshot does not prove item existence;
merged PR, reopening) with same question identity: response authorizes
closure but does not replace evidence. Before step 2 there must be a
valid confirmation marker with full current key in the thread (App event,
unedited) — deleted or edited confirmation withdraws the step;
new run will recompute the plan, a new comment within the previous
authorization is not written.

`closed`/`reopened` events are read from issue timeline
(`GET /repos/{r}/issues/{n}/timeline`, `issues: read` permission).

Never: reopen, close `not_planned`, close PRs.

### 7.6 Partial execution

An action interrupted between steps (revocation, withdrawal, failure, uncertainty)
is not rolled back. Output shows "partial: <which step> — <reason>".
Next run completes it if the basis holds and the action is authorized
(I7: markers do not prevent completing unfinished work).

## 8. Schedule and launch

- Timer (`conductor.service`) — production host config: slice 0 — under external
  `flock -n -E 0`; with write phase (drop-in) — `run --level 3 --config …`, host
  lock taken by the process itself (§4.6).
- Manual `conductor run` on host — same path; host lock prevents
  overlap with timer.
- Profile `acceptance` — separate config `/srv/conductor/acceptance.toml`
  with separate `state_dir` (`/srv/conductor/acceptance/`), launched only
  manually (`--config`).
- `conductor init-state --config <path>` — once per config (§4.6).

## 9. Sandbox acceptance

### 9.1 Setup

- Repo `<owner>/conductor-sandbox` — mini-fleet, simultaneously umbrella and
  sole target repo: `roadmap.toml`, manifest, `epics.toml`, `TODO.md`,
  issues, pre-created PR with an intentionally red check.
- Repo `<owner>/conductor-sandbox-outside` — fence fixture: in the sandbox
  manifest (its nodes enter the graph and provide addresses), App is **not**
  installed on it, it is not in the profile fence. **Mandatory coverage** at start
  (§8.2 of general spec) — only write-profile repos: in `acceptance` —
  `sandbox`, in `fleet` — umbrella; repos outside fence do not need coverage and do not give `ID-MISMATCH`.
- Repos, App and installation created by owner; App installed only on sandbox.
- Acceptance `roadmap.toml` edits (only `autonomy` and `enabled_actions`)
  published by `deploy/conductor/acceptance.sh` with owner credentials — not
  conductor or App.
- Host read credentials have access to both repos.
- Umbrella for `acceptance` profile — the sandbox itself: manifest, roadmap, epics,
  queue and mini-fleet composition read only from it; real owner
  umbrella is not added to the acceptance graph and not read (external reads —
  `sandbox` and declared `outside`).

### 9.2 Stop points

Fixed named points from `stop_points`, only in profile
`acceptance`: `after_comment` (after successful comment, before next
step), `before_close` (before step 2 of `close_shipped`), `after_intent` (attempt and
`intent` written, call **not** sent — uncertainty without
visible result), `after_send` (HTTP adapter response received, `end` line of installation call log §5.5 durably written, then result discarded **before** attempt outcome §4.6 and `result` line of tracking §4.7 — "GitHub accepted, no response"
for step; attempt remains `in_flight`, no installation block). Break
**before** `end` (unknown-deadline block) — only by tests with fake. At the point the process writes log and exits with code 5.
No commands or arbitrary hooks. Revocation **within** a run is proven
by sequence tests (§11); live — via stop, roadmap edit and next run.

### 9.3 Scenarios

Each scenario is verified by receipt §9.4.

| # | Scenario | Criterion |
|---|---|---|
| A1a | `shadow=true`, `autonomy=0` | proposals with `admissible_when_enabled`, `allowed_by_roadmap=false`, blocking condition `autonomy`; in mutation tracking zero `sent=true` (service calls — only in installation log) |
| A1b | `shadow=true`, roadmap permits all actions | `allowed_by_roadmap=true`, `sent=true` — zero, remote state before = after |
| A2 | `owner_queue`: creation, pinning, questions; repeat run | one issue, `pinned = true`; each `q:<id>` exactly once; body = projection; second run — zero `sent=true` |
| A3a | issue X: `close` response → `close_shipped` | closed `completed`, our marker `close:` exists |
| A3b | issue Y: two conflicting responses | no execution; `Q-<id'>`  appeared |
| A3c | Y: response to `Q-<id'>` | chosen one executed (nothing on `keep`) |
| A3d | issue Z: confirmation given, then before execution (`enabled_actions` without `close_shipped` temporarily) a new response on the original question **repeating** the already chosen value | confirmation invalid, new `id'`, no execution |
| A3e | issue X after A3a reopened by owner | no records, `GR-REOPENED` |
| A4 | `notify_satisfied`, consumer with two addresses; repeat run | one `sat:` in each address; second run — zero `sent=true` |
| A5 | `nudge`: edge added ≥ 24 h ago and last producer movement ≥ 24 h ago, `stale_after_days=1` | one nudge `nudge:<wait>:<P>:1`; twins (movement < 24 h, no rank, no address) — no nudge |
| A6 | `pr_nudge`: PR with red check, stale ≥ 24 h | names of failed checks, links, "log not read"; twin: red PR without staleness — no nudge |
| A7a | points `after_comment`, `before_close`; next run immediately | completion without duplicates |
| A7b | `after_send` at `close_shipped` comment; next run immediately | in interrupted run `end` of installation log exists, tracking `result` does not; next finds marker, appends `ok`, no repeat comment (`sent=false`), step 2 executes immediately |
| A7c | `after_intent`; next run immediately, then after ≥ 60 min | immediate manual run: no marker, reason `delay`, `sent=false`; run after an hour sends once |
| A13 | only `INIT` lost | `run` does not write (`OPSTATE-UNINITIALIZED`); `init-state --recover` → `corrupt/`, quarantine, records only after 65 min |
| A12 | `init-state` on non-empty directory; `failures.json` corruption | rejection without changes; recovery: `corrupt/`, quarantine, new generation, records — only after 65 min |
| A8a | after `after_comment` on `close_shipped` action removed from `enabled_actions` | step 2 not done; output "partial: revoked" |
| A8b | `autonomy → 0` | zero `sent=true` for the run |
| A9 | correct-kind marker from owner account | not counted as confirmation; action executes as without marker |
| A10 | position with address in `conductor-sandbox-outside` | rejection `FENCE` (log reason `FENCE`, not `coverage`), `sent=false` |
| A11 | invalid key; then key deleted in App settings | `GET /app` ≠ 200 → global revocation, zero `sent=true`; log, snapshot and tracking have no secrets (search `ghs_`, `eyJ`, `BEGIN`) |

Timing: for A5 and A6 sandbox is prepared **a day** before the run —
full 24 hours from both edge addition (commit `P`) and last producer movement; for A6 — from PR opening and last movement on it.
Acceptance roadmap holds `stale_after_days = 1`, `renudge_after_days = 1`.
Repeat nudges (both branches §7.3) are not tested live — only by tests with
controlled clocks (§11). Zero threshold exists in no profile.

### 9.4 Receipt

`docs/conductor/acceptance/<date>-slice1.md` in devtools. For each
scenario:

- remote state **before** and **after** (JSON export of affected issues and
  PRs: state, reason, comments with author and markers);
- excerpt of mutation tracking (§4.7) — proves both positive and
  negative results ("call was not sent" vs "no record");
  negative result accepted only from complete tracking
  consistent with `attempts.jsonl`;
- run ids and links to GitHub events.

No tokens, JWT or headers. Accepted by owner.

## 10. Fleet tiers

### 10.1 Order

0. **Shadow**: `shadow=true`, `autonomy=0`; App installed on fleet. At least
   one week of hourly runs.
1. `autonomy=1`, `enabled_actions=["owner_queue"]`, shadow off.
2. `+ "notify_satisfied"`.
3. `+ "nudge", "pr_nudge"`.
4. `+ "close_shipped"`.

### 10.2 Transition rule

Three days — **minimum observation period**, not proof. Transition to
next tier requires:

- actual successful actions of the tier-enabled type (for shadow —
  proposals of each type);
- resolution of each partial and uncertain outcome;
- no unresolved defects.

If no matching actions occurred — tier **not verified**, no transition. Enabling the next tier is confirmed by the roadmap edit
itself by the owner (authority-root). Shadow exit — additionally zero `sent=true`
for a week and resolution of each incorrect proposal.

**Compliance with general live acceptance criteria (§10 of general spec).** For
slice 1 they apply as follows:

1. "no false actions" — at each tier, by owner log review
   (incorrect shadow proposal or record = defect, tier not passed);
2. two metrics separately, both for the tier period:
   - **graph completeness** = `partial / (complete + partial)` per
     **timer** runs for the period — no more than **5 %**; manual runs are not
     included in numerator or denominator;
   - **schedule availability** = number of hourly slots in the period with
     at least one **timer** run with `complete` or `partial`
     (at most one counted per slot), / number of hourly slots
     in the period — no less than **90 %**; `skipped` by `flock`, crashes and
     missing runs — unmeasured slots. Manual runs do not count toward
     availability.
   Zero denominator — "not verified". Any metric outside threshold —
   tier not passed, root cause analysis. (Example: 68 skipped, 3 partial,
   1 complete out of 72 — completeness 75 %, availability 6 % — not passed.)
3. "fewer questions than resolved waits" — does not apply to tiers 0–3
   (queue and wait notifications do not resolve waits); measured for
   one week after enabling tier 4 and is a condition for slice
   full acceptance (wait resolved = verdict moved to `satisfied` or node
   closed by `close_shipped`);
4. replay — only for slice 0.

**Rollback** — roadmap edit (remove action or `autonomy=0`) or key deletion. Code does not change; records made are not undone.

## 11. Testing

- **Sequence tests with fake GitHub** (CI): for each action
  full table "state × outcome of each step (success, failure,
  uncertainty, delay, budget, action revocation, global revocation, withdrawn,
  fence)" with a negative twin for each row (requirement §11 of general
  spec). Change of subject revision, roadmap, response and remote
  state between **any** two steps.
- **Controlled clocks**: age, silence and both repeat branches §7.3–7.4;
  retry delay §5.3; quarantine §4.6 and its non-shortening on restart.
- **Operational state**: write failure before mutation → no mutation;
  `in_flight` after "crash" → uncertain; each file corruption →
  quarantine; no `INIT` → no records; all series rules §5.4.
- **Markers**: foreign author, edited, unknown version,
  non-canonical key order.
- **Secrets**: error filter; no secrets in log, tracking and snapshot.
- **Mutation whitelist** of adapter (§4.5).
- **Derived question**: determinism of `id'`, invalidation (including
  by response repeating chosen value; editing; deletion),
  conflict on confirmation.
- **Revision vs delay**: uncertain queue creation → new question
  appeared in projection → manual run before one hour → no repeat
  `create`.
- **Multiple mutations of one step**: two new questions and two addresses with
  mixed outcomes (`ok` / `failed` / `uncertain`) — their own series and
  delays each; both delivered.
- **Success with zero remainder** (`pinIssue`, `x-ratelimit-remaining: 0`) →
  `ok` and block until reset.
- **Marker and escaping**: quote with `conductor:v1` in source text does not
  become a marker of its own comment; two blocks — not a marker.
- **Call outcomes**: each code/GraphQL error type from §4.5 → its own outcome;
  5xx on comment → delay, not immediate retry.
- **Reopening**: `closed` by App → `reopened` → no records, including
  after deletion or edit of our `close` comment; `merged PR →
  closed not by App (person, merge) → reopened` — no closure records, with
  old marker or without; `close` response of current period authorizes only
  it; PR merged after `reopened` — basis (a) of current period.
- **Coverage**: target covered at start, after first step access revoked
  → second step without mutating calls; actual fresh
  `GET /repos/{r}/installation` request verified, not start list substitution.
- **Series by class through full executor**: `POST limited → pause →
  GET /app ok → POST limited` — 1, 2, 4, 8 h; successful `POST` resets.
- **Tier metrics**: 68 skipped / 3 partial / 1 complete out of 72 — not
  passed; 1 timer complete + 71 manual with 71 missed slots —
  availability 1/72, not passed; fully skipped schedule —
  "not verified".
- **Completeness with manual runs**: 68 timer `partial` + 4 `complete` and
  1292 manual `complete` — completeness 94 % incomplete, not passed.
- **Marker encoding**: full cycle for `date>=…`, `exists` with non-ASCII
  and special path characters, `repo!N` — `h1-…` → send → read → no repeat
  send; value outside `[a-z0-9-]+` — invalid.
- **Closure evidence change**: marker with fact A, then basis B
  in the same period — steps 1–2 with B, closure does not rely on marker A.
- **`@trigger`**: `exists` — first delivery, unrelated commit without
  duplicate, path deletion and re-appearance — new notification; `date>=` —
  one notification; condition edit — new wait.
- **`fact_id` stability**: unrelated commit after item done —
  `sat` key the same, no repeat notification; unchecking and re-checking
  `[x]` — new key.
- **Shadow and service calls**: shadow with real `GET /app` and coverage check — zero `sent=true` in mutation tracking.
- **Acceptance start**: manifest with `outside`, installation only on `sandbox` —
  no `ID-MISMATCH`, A2 writes, A10 gives `FENCE` via full installation
  check path.
- **`close` response for non-legacy issue** reopened after merged PR
  is executed (steps 1–2 of current period).
- **Limit**: `Retry-After` over 8 h honored fully;
  `x-ratelimit-reset` on exhaustion; without headers — 1, 2, 4, 8, 8 h and
  reset after success; crash between response and `end` → unknown deadline;
  regular 403 without indicators → `failed`; `pinIssue` with GraphQL
  `RATE_LIMITED` → `rate_limited`; limit question not published before deadline; after deadline uncertain mutation is not resent.
- **Merged PR detection** from open issue via loader (without
  pre-planted PR in graph) → basis (a).
- **First queue creation** via full executor §5: "creation in
  repo" check, number from response, steps 2–3 by it.
- **Limit (other)**: manual run does not bypass block; block from `fleet`
  visible to `acceptance` of same installation; log corruption → `corrupt/` and
  unknown-deadline block; token issuance and installation check under block not
  executed.
- **Two reopenings** with closure by response between them — second period
  requires new response.
- **Issue transferred** to repo outside fence but covered by installation →
  `TARGET-MOVED`, no mutation; next run — `FENCE`.
- **Break before `end`** of installation log after accepted comment: marker
  verified immediately (`ok`), but step 2 awaits unknown-deadline block —
  marker find does not remove installation block.
- **Full marker cycle** for each kind, including `prnudge` with
  `pr` = `h1-…` from `repo!N`: encoding → send → read → no repeat send.
- **Invisible accepted record** (`after_send`, comment not visible in
  read) — with fake: delay, then find and retry after an hour.
- **`pr_nudge` repeat after `ready_for_review`** with existing nudge —
  full `stale` required.
- **Mutation tracking**: crash between `intent` and `result` → "may have
  been sent".
- **Mutation check**: each §5.1 condition removed one at a time — at least
  one test goes red.

## 12. General spec edits

Applied in the same PR pair; full text — `general-spec-edits.diff`:
I7 (§3 clarification), §2.1–2.2 (`enabled_actions`), §3.4 (edge identity,
period `P`, age vs silence), §5.0 (shadow, `enabled_actions`, fence),
§5.1 (`pr_nudge` without log, nudge repeat with two branches), §5.4 (unified
marker format, `nudge`/`prnudge` keys, `close_shipped` and `owner_queue` edges,
uncertainty with stored moment, failure series), §5.5 (limit attempts,
`GET /app`), §5.10 (derived question), §7.2–7.3 (`init-state`,
manual run, profiles), §8.2 (fence → coverage order), §8.3 (no fallback
to `gh` account, secrets filter), §10 (call tracking, controlled clocks), §11
(slice 1, 1b, 2 boundaries; tiers and acceptance), §12 (code layout).

## 13. Owner decisions (2026-09-30)

1. Scope — five level-1 actions; boundary "comments and issue states".
2. `todo_hygiene_pr` → 1b; `request_triage` → 2; TODO-only — "channel — slice 1b".
3. Shadow + tiers + `enabled_actions` with strict semantics.
4. Sandbox with `acceptance` profile, fence and external roadmap edit script.
5. PyJWT + `gh api`, `GH_TOKEN` only in child process environment —
   **replaced for App/JWT calls** by decision 14.
6. Derived confirmation question on response conflict.
7. Failure series "consecutive" by key with +1 per run.
8. Nudges: period `P` by first-parent, two repeat branches, own records
   — not movement.
9. Acceptance: A1–A11 with corrections; nudge — preparation one day ahead, `stale=1`.
10. Tiers: three days — minimum; transition by real actions.
11. Operational state: write before mutation, `in_flight` = uncertain,
    quarantine 65 min as protective delay, explicit initialization; I7 — two
    phrases (§3).

12. (2026-10-01) Operational failure — episode with local record and one
    question via `owner_queue` (stable id, no repeat mentions);
    queue broken or global block — local output only.
13. (2026-10-01) Limit: known deadline honored fully; unknown —
    1, 2, 4, maximum 8 hours; `blocked_until` durable; before deadline no
    installation calls; regular 403 — not limit; after deadline — full
    check, uncertain mutation not resent.
14. (2026-10-01) Transport for App/JWT calls — own HTTP adapter on
    `urllib.request` without following redirects, token only in
    `Authorization` header in process memory (§4.5; replaces `gh api` and
    `GH_TOKEN` for these calls). Host credential reads — as in
    slice 0.

## 14. Open questions

None. Implementation verification — by plan tests (spec requires them, does not confirm).
