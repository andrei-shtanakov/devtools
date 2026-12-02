# conductor — fleet orchestrator agent

Date: 2026-09-29. Status: **draft, rev 12** (rev 12 — 2026-09-30, edits under
slice 1 spec `2026-09-30-conductor-slice-1-design.md`: `enabled_actions` and
shadow, operational state in I7, wait age and silence for nudges, unified marker
format, derived question, slice 1 boundaries). Previously: rev 11 — design agreed with owner by
sections in session 2026-09-29 (brainstorm). Local review (Codex): round 1 —
2 blockers / 15 majors / 3 minors, round 2 — 1 blocker / 11 majors, round 3 —
7 majors / 2 minors, round 4 — 4 majors / 1 minor (all — delivery attempt
identity), round 5 — 3 majors / 3 minors (edges of the same automaton). rev 6:
generation transition table (§5.9), wait fulfillment by request —
only for the current revision (§3.4), `claimed` in `accept-pending`, separate
revision of mechanical check. Round 6 — 2 majors / 1 minor (edges of the same
automaton); rev 7 closes them without a 7th round — cycle stopped on the
"repeating class → mechanism, not rounds" rule: delivery automaton completeness
delegated to slice specs by requirement §11. rev 8 — expert review
2026-09-29 (direction supported, slice 0 can begin): unified action protocol
with full permission re-check before each write (§5.0),
trust in control messages (§5.10), new revision fulfillment
(§6.3), worker isolation as criterion (§8.3), handoff to DarkFactory and
deadlines (§11), utility metrics instead of "weeks without false actions"
(§10). rev 11 — manual triage of queue top and nine questions on a live
run 2026-09-30 (0 of 9 questions required owner decision, true next step
toward the milestone in queue was not visible): one canonicalization of edge ends
(§3.1), recognizing legacy request without label (§3.3), `from:` of a closed
request — history, not wait (§3.4), `last_line_change_at` instead of
"wait age" (§3.4), PR rank from the node it implements (§4.2),
three output blocks and hints without edges (§4.4), positive criterion for
owner question (§5.7), delegatability — position verdict, not a question
(§5.2). rev 10 — from slice 0 plan review: grammar of structural `@trigger`
(§3.4), owner questions only for ranked positions (§5.7), `wait_ci` in
PR table (§5.2), exit code 4 for all commands (§7.2). rev 9 — owner decisions on §13 (a–h) with amendments b, c, d, h:
fewer work returns to owner within the same publication boundaries. rev 5 introduces one mechanism instead of patches: **delivery generations**
(§5.9) — delivery attempt history = conductor PR in any state; `slug` excluded from
requirement revision. rev 4 narrows authority instead of new rules: conductor does not
invoke the merge circuit (`pr_handoff` removed — all its writes go only via App
token, whose revocation is complete), `launch` — only for TODO items; intake,
delivery, and hygiene automata listed by outcome of each step. rev 3 closes
loose ends by enumerating forms, not one-by-one: each action protocol (§5.4),
request state function with priorities (§6.2), write matrix by hosts and
commands (§5.5), writing host transfer with guaranteed revocation (§5.5),
requirement revision in acceptance link (§6.3), owner permissions as
limited grants (§5.8). Code home — `devtools` (fleet role, ADR "Fleet
agent" 2026-07-10). Plan item: `TODO.md` `@id:conductor` (epic `eco.tooling`).

## 0. Why

The owner spends a day figuring out why issue A in project B is not closed:
B opened an issue in A with a question and won't close its own until A responds; A
meanwhile is waiting for C. The 2026-09-29 measurement shows the problem is not
volume (22 open issues, 12 PRs across 16 repos; 915 `@id` items, 130
`@blocked_by` edges), but three gaps:

1. **Issue↔issue edges are invisible to anyone.** The dispatcher wait graph
   (`/api/waits`) is built only from `@blocked_by:todo://`; links between
   issues live in bodies (`from:`, `repo#N`, `slug:`) — roughly half of open
   issues carry them. A live ping-pong example: oracle acceptance in devtools waits
   for `spec-runner#603`, and `spec-runner#603` opened `devtools#491`
   back (sign-off form) — from both sides it shows "waiting for neighbor."
2. **Waits are passive.** 74 `@trigger:"…"` conditions across the fleet are
   written in prose and not evaluated by anyone; a wait fires only when someone
   "nudges."
3. **Priority has no carrier.** 0 priority tags in TODO. Epic `status` in
   `epics.toml` (`active | paused | standing | done`) says whether a stream is
   alive, but does not order live ones: more than a dozen active, without rank.
   `prograph-vault/authored/roadmaps/` holds two yamls about contracts.
   Priority lives in the owner's head and in session memory notes.

The "manages" role was established by ADR "Fleet agent" (2026-07-10, `proposed`), but
degraded into a toolset: sensors (`inbox.py`, `issue_console.py`,
`check-plan-fields.py`), single-item executors (`todo_worker.py`,
`issue_worker.py`), review/merge circuit (`review-pr.sh`, `merge-pr.sh`).
Only one report to `derived/fleet/` has ever been produced (2026-07-10). What is
missing is a cycle that ties them together and decides "what matters most right now."

**conductor** is this cycle: a deterministic core builds a unified fleet
dependency graph, actively checks waits, distributes work according to
the owner's roadmap, and acts through existing channels within the
permitted autonomy level. The model is used only at the edges.

## 1. Boundaries and invariants

- **I1. Only existing channels.** PR, issue, `todo://`. No new entities
  (queues, DBs, trackers); a run snapshot is an artifact, not a source of truth.
- **I2. Home — devtools**, not a new repo. Role constitution — `devtools/CLAUDE.md`
  (augmented by §1 of this spec).
- **I3. Prohibition boundaries apply to the executor, not the choice of location.**
  The polyrepo rule "work only in your own repo" applies to a session inside
  a repo. conductor does not reside in any repo. Its executors (worker, intake)
  are launched **inside the target repo** (isolated working copy, its
  `CLAUDE.md`), edit only its files, result delivered via PR to it
  (§5.6). Choosing "ask a neighbor" instead of launching at an executable candidate in
  the circuit — **a defect** (test §10).
- **I4. Cross-repo requests go through conductor** (§6). Repos do not address
  each other's inbox issues directly. Replaces part of ADR-ECO-006
  (new ADR-ECO-012, §9).
- **I5. Policy decision — in code.** Levels, action selection, "owner decision"
  signals are computed by code before the model is called (§5.2–5.3). The model can
  raise `needs_human`, cannot lower it. Ambiguity → owner.
- **I6. Source honesty and freshness.** Each source — `read | absent |
  not_queried | error`. Read sources are read **from the published
  default branch** (`origin/<default>` after `git fetch`, SHA written to snapshot),
  not from working copy. A graph with at least one unread source,
  failed `fetch`, truncated search, or unloaded reference — `partial`;
  on `partial` — only level 0.
- **I7. Action = desired state check.** Each action is
  "ensure X," recomputed each run from the remote GitHub and git state,
  not "do X once." Markers prevent duplicate writes and do not prevent
  completing unfinished work (§5.4).
  Operational state does not grant authority and does not prove action
  completion. It is used only for protective prohibitions and
  delays, and for forming questions about operational failures; such
  questions go through the normal permission protocol (rev 12; state composition —
  slice 1 spec, §3–4.6).
- **I8. One controlling writer.** Control writes to the fleet (§5.5) are made
  only by the host designated by the roadmap and holding a valid App key.
  Snapshot publication to vault — a separate operation with its own matrix (§5.5).
- **I9. `_cowork_output/` is not read** (fleet CLAUDE.md).

Role boundaries (do not duplicate): dispatcher *watches and gives guarded-actions
to the human*, Robin *explains*, steward *gates*, conductor *plans and
manages*. Only one planning cycle — conductor; actions from dispatcher UI through
conductor's queue invoke conductor, not a second managing cycle.

## 2. Roadmap

### 2.1 File

`ai-orchestrators-workspace/roadmap.toml` — alongside `epics.toml`, read from
`origin/<default>` of the umbrella, modified by PR (priority change history in git).
For a one-off run — `--roadmap <path>` (local file; such a run
is always level 0).

```toml
# roadmap.toml — work order. Owner: Andrei. [[focus]] order = priority.
schema_version = 1
updated      = "2026-09-29"
autonomy     = 0                          # ceiling, 0..3
enabled_actions = []                      # enabled actions (rev 12)
writer_host  = "vps-conductor"            # controlling writer (I8)
writer_since = "2026-09-29T12:00:00Z"     # designation moment (§5.5)

[[focus]]
epic = "eco.dark-factory"
goal = "todo://devtools/bundle-docs-as-oracle"   # optional: milestone

[[focus]]
epic     = "eco.governance-plane"
autonomy = 1                      # optional; default = file autonomy
pull_prerequisites = false        # optional; true — background prerequisites
                                  # of this focus launch without grant (§2.4)

[parked]
epics = ["eco.research-bench"]

[limits]                          # optional
max_writes_per_run   = 20         # 1..200
max_launches_per_run = 2          # 0..10
max_open_prs_per_repo = 2         # 0..10 — open conductor work per repo
worker_timeout_min   = 45         # 5..180 — single worker deadline
run_timeout_min      = 55         # 10..240 — run deadline
max_model_calls_per_run = 20      # 0..200
max_prerequisite_launches_per_run = 1  # 0..10 — pull_prerequisites budget
stale_after_days     = 3          # 1..60
renudge_after_days   = 7          # 1..60
```

`enabled_actions` (rev 12) — list of action names from §5.1 that are permitted
to write. Write permission = position level sufficient **and** action in
the list **and** §5.0 checks pass. Field absent or list empty → no writes.
`nudge` and `pr_nudge` — different names. Field re-read before each
step; a removed action is not carried to completion even partially (output "partial").

### 2.2 Validation

Errors (`RM-INVALID`): unknown `schema_version`; `epic` not in
`epics.toml`; epic appearing twice in `focus` ∪ `parked`; epic with status `done` in
`focus`; `goal` not in the form `todo://<repo>/<id>`; `autonomy` outside 0..3; limit not
an integer, out of range, or unknown name (#511); `writer_host` empty; `writer_since` not RFC 3339 UTC
(string strictly `YYYY-MM-DDTHH:MM:SS[.f]Z` or TOML-datetime with zone — normalized
to UTC; #511); unknown name or duplicate in `enabled_actions`.
On `RM-INVALID` the run continues at level 0 **without ranking**, snapshot
is written, exit code 4 (§7.2).

Warnings: `goal` not found in any TODO (`RM-GOAL-MISSING`);
epic `paused` in `focus` (`RM-FOCUS-PAUSED`).

### 2.3 Epic classes

A node's own class — by its epic: **focus** (in `[[focus]]`, rank =
position), **parked** (in `[parked]`), **background** (all others). Node without `@epic`
— background. Class does not change from priority propagation (§4.2): rank
is inherited, class is not.

### 2.4 Level per action

- Run ceiling `run_level`: `min(--level, roadmap.autonomy)`, if the host is
  the active controlling writer (§5.5); otherwise 0. Also 0 for `--roadmap`,
  `partial`, `RM-INVALID`, `ID-MISMATCH`. Manual invocation without `--level` — 0;
  timer passes `--level 3`, i.e., only the roadmap limits.
- Position level:
  - own class **focus**: `min(run_level, focus.autonomy)`;
  - **background** with inherited focus F rank (focus prerequisite):
    `min(run_level, F.autonomy)`, if F has `pull_prerequisites = true` —
    launch without grant within `max_prerequisite_launches_per_run`;
    otherwise `min(run_level, F.autonomy, 2)`, `launch` — by grant (§5.8).
    Strict variant — the default value of the first version; enabling
    `pull_prerequisites` — owner's roadmap edit;
  - **parked** with inherited rank: `min(run_level, F.autonomy, 2)`;
    `launch` — **only** by owner grant (parking is a deliberate
    decision not to work on it now; `pull_prerequisites` does not apply to it);
  - **background without rank**: `min(run_level, 1)` — does not launch work;
  - **parked without rank**: 0;
  - **`kind: report` request** (§6.1): `min(run_level, 2)` — failure notification
    goes to addressee intake without rank.

## 3. Unified graph

### 3.1 Nodes and sources

| Node | Identifier | Source |
|---|---|---|
| plan item | `todo://<repo>/<id>` | `TODO.md` from `origin/<default>` of each target repo (§8.2), `plan-fields` package (pin in `pyproject.toml`) |
| issue | `<repo>#<N>` | `gh` |
| PR | `<repo>!<N>` | `gh` |

The set of target repos — repos from the umbrella `workspace-manifest.toml` **plus the
umbrella itself** (not in the manifest). On the writing host, conductor manages
clones: `clone_fleet.py` for absent ones, then `git fetch` each (fetch error →
`error` → `partial`).

**GitHub loading in two steps.** (1) Discovery: search by fleet owner —
all open issues/PRs, paginated to end (closed window not used:
2026-09-29 measurement — 1310 closed in 30 days, over the 1000 search limit, and
graph would always be `partial`; closed nodes referenced by anyone come via step 2 regardless
of age — rev 10). Second search —
inbox requests closed `not_planned` (devtools#511): nothing references them,
but without them a declined request would be indistinguishable from "no prerequisite"
(§3.4; 2026-10-03 measurement — 3 such requests). Response with
`incomplete_results` or search hitting ceiling → `partial`.
(2) Back-reading: each node referenced by a **structural** edge
§3.2 — `@blocked_by:<repo>#<N>` in TODO and `closingIssuesReferences` of PRs —
is loaded individually **regardless of age and state**; bodies and
comments — fully, with pagination. Unloaded node → `partial`.
Mentions in bodies and comments (`mentions`) are not strictly back-read:
the edge is built from the source text, graph readiness is not affected, and
transitive back-reading pulled a chain of closed issues without end (live
implementation run 2026-09-30: "links did not converge in 3 steps," perpetual
`partial`). Mentions in open PR titles — weak links (below). Absence from search window does not mean
object is absent.

**Canonicalization (rev 11).** Each node identifier and each edge end —
canonical manifest key; GitHub name and former repo name (`prograph-vault`
→ `ecosystem-kb`) are translated by **one** table for all sources — TODO,
bodies, comments, `closingIssuesReferences`. The original reference text is
stored in the edge's `origin` for explanation. `<repo>#<N>`, where N is a
PR number, points to node `<repo>!<N>` (GitHub uses one number sequence). 2026-09-30 measurement: `@blocked_by:todo://prograph-vault/…` without canonicalization yielded
`missing` and an owner question for a live item in `ecosystem-kb` (plan-fields
does not resolve a repo reference on its **own** item under the former name —
dispatcher#279; conductor canonicalization remains until fix and pin bump).

**Reverse path for auto-closing** (rev 12, slice 1): for an open ranked issue,
`closedByPullRequestsReferences(includeClosedPrs:
true)` is back-read with pagination — so a merged PR closing the issue is found without
references to it in TODO; not fully read → `partial`.

**Strict and weak links.** One extractor provides edges and back-read targets.
Strict — `repo#N`, `@blocked_by`, `closingIssuesReferences`: unread → `partial`.
Weak — `repo#N` and bare `#N` of the same repo **only in titles** of open PRs
("docs(#603)"): bare number in body is anchors, Markdown reference links,
and other-repo numbers, enumerating their forms is pointless; URL in title
does not count as a link. Weak ones are back-read in one pass without chain continuation,
their failure and incompleteness (truncated PR files) are only noted in
the source `detail`. **Invariant:** weakly back-read data provides only
hints — no waits, no work merges, no `implements`, no findings or
questions; readiness, fulfillment, launch and merge are not confirmed by them
(their merge by `slug` is stored separately and read only by hints).
An object with both strict and weak links is read per strict
requirements: failure — `partial`. Weak links feed only hints §4.4,
and a bare number often means another repo's number (2026-09-30 measurement: strict
back-reading of bare numbers gave `partial` from non-existent `#52`).

### 3.2 Edges

Orientation is uniform: **from dependent to prerequisite** (`A → B` = "A waits for B").

| Type | Source | Participates in |
|---|---|---|
| `depends_on` | `@blocked_by:todo://…`; `@blocked_by:<repo>#<N>`; sender's waiting item → request (`from:`, §6; for legacy inbox — only while request is open or declined, §3.4) | readiness, cycles, rank propagation |
| `accepted_as` | request/inbox-issue → addressee's TODO item under active acceptance link (§6.3) | merge: request and item — one work node |
| `implements` | PR → issue (`closingIssuesReferences`); PR → item (`@id:<id>` in PR body; generation branch `conductor/work/<repo>/<id>/g<n>`, §5.9) | node work state (§3.5); not a wait |
| `mentions` | free `repo#N`, `todo://` in prose of titles, bodies and comments | only explanations and hints (§4.4); proposal to formalize — owner question (§5.1) |

Epic — a node attribute (`@epic` of item; for issue/PR — epic of the merged item,
otherwise none), not an edge. The dispatcher graph (`/api/waits`) is not used as a source.

### 3.3 Graph computations

1. **Readiness.** A node is ready if all its outgoing `depends_on` lead to
   nodes in state "done" (§3.4). `A → B → C` with open C: only
   C is ready.
2. **Cycles** — strongly connected components **only over `depends_on`**
   (`GR-CYCLE`, error). A ping-pong is detectable when both sides are structured;
   unstructured side is visible as `GR-WEAK-EDGE` — an honest
   detection boundary, named explicitly.
3. **Leaves.** For each milestone and each focus — descent along `depends_on` to
   ready nodes; `actor` and `need` — per table §5.2.
4. **Shipped but not closed** (`GR-SHIPPED-OPEN`) — only with an active
   link: merged item `[x]` on `origin/<default>`, but request is open; PR
   merged, issue it closes is open. Name match without link — check
   (`GR-SLUG-MATCH`, owner question) — for umbrella requests (slice 2).
   For legacy inbox (§6.4) slug is the acceptance link per ADR-ECO-006 D2:
   `GR-SLUG-MATCH` there — informational finding without question (rev 10: live
   measurement — 8 "confirm acceptance" questions for each legacy inbox).
   Legacy request recognized by `inbox` label **or**, without label, by
   fully recognized protocol: `slug:` per `@id` grammar, `from:`
   starts with a known target repo (`<repo>` or `<repo>#<id>`, prose allowed after),
   the addressee repo has an item with `@id = slug`; fields —
   **header** of body: first two non-empty lines, `slug:` and `from:` in any
   order, as with all ADR-ECO-006 requests. A protocol example inside text
   is never a header, so Markdown is not parsed (iteration over forms — code
   blocks, unclosed and nested fences, comments — closed by
   mechanism, not list). Any other field combination — not a request;
   issue with `slug:`/`from:` fields without recognized header remains a visible
   issue with finding `GR-PROTOCOL-UNRECOGNIZED` (info). Header — strict
   slice 0 grammar: match with today's requests confirms
   compatibility with the current set, not all forms. Recognized without label —
   `GR-INBOX-NO-LABEL` (info). 2026-09-30 measurement: `spec-runner#603` without
   label was not merged with the accepted item, and queue top summoned the owner
   to triage an issue whose work was already in progress.
5. **Dangling:** `kind: need` request without a waiting item (`GR-ORPHAN-REQUEST`);
   `depends_on` on a missing item without an open request for it
   (`GR-DANGLING-WAIT`). Strict reference to a repo outside fleet (`@blocked_by`,
   `Closes`) is not back-read: finding `GR-REF-OUT-OF-FLEET`, wait —
   unrecognized (condition, not "no prerequisite" question).

### 3.4 Prerequisite state and active check

State is computed each run for **all** open waits:

| Node | Done | Cancelled |
|---|---|---|
| item | `[x]` on `origin/<default>` | removed from TODO after it existed (from file history; stronger than open request on it), or not created, and request on it closed `not_planned` (devtools#511) |
| issue | closed `state_reason = completed` | closed `not_planned` |
| issue without reason | — (closed, `state_reason` empty: closed before reasons existed or API without reason) — **unknown** (`closed_unknown`), owner question: empty reason proves neither completion nor cancellation (devtools#511) | — |
| PR | merged | closed without merge |

"Cancelled" does not unblock the dependent: owner question ("prerequisite
cancelled: remove wait or find replacement").

**Wait belonging to a request** — `@blocked_by:todo://<to>/<slug>` of the
waiting item named in the request's `from:` (belonging determined by
request body, **not** by validity of `accepted_as`): done — only
if request state is `done` (link by **current** revision, §6.2). In any
other state — `changed`, repeat intake, `accept-pending`,
`accepting` — `pending` with `reason: request_not_done`, even if item is
`[x]`. This same fulfillment computation is used by `notify_satisfied` and
`todo_hygiene_pr` — they have no separate check, so an old `[x]` does not
remove the wait for a changed request by any write.

**Wait from legacy inbox `from:`** (rev 11) — wait of **the request itself**,
not the merged item: open — `pending`; closed as `completed` — wait cleared,
edge stays as history (request answered; this does not prove fulfillment of the
addressee's linked item, which may have its own subsequent work); closed `not_planned` — "cancelled"
(owner question, as for any cancelled prerequisite). 2026-09-30 measurement:
`from:` of closed `devtools#491` kept spec-runner waiting for a devtools
verification item, though spec-runner had already removed its tag; after merging
`#603` this would have created a false cycle. Active sender wait is its
own `@blocked_by`.

**`@trigger:"…"` conditions** — additional prerequisite of an item:
structural — code; forms (entire `@trigger` value): `date>=YYYY-MM-DD`
(date has arrived per UTC) and `exists:<repo>:<path>` (path exists on
`origin/<default>` of repo; path with segment `v<N>` when adjacent
`v<M>` exists, `M > N`, and `v<N>` is absent — `unknown / version_mismatch`);
any other text — prose. Prose — `unknown` until slice 2, in slice 2 — model edge: translation to structural
condition (proposal to owner) or evaluation from code and producer commits with
citation. Model `satisfied` — advice; writes per it — only level 2.

Wait verdict: `satisfied | pending | unknown` with `reason` and `evidence`
(SHA / URL / path). Waited for `…/v1`, `…/v2` exists without `v1` — `unknown`,
`reason: version_mismatch`.

**Wait line date** — `last_line_change_at`: date of last edit of the
`@blocked_by` line per `git blame`. This is an **approximation** of age:
title or owner edit updates it despite same dependency.
No data — age unknown and shown as such (not "0 days").
Wait from `from:` has no line — request creation date; age and
staleness of such wait is received by the item merged with the request (devtools#511).
In slice 0 — only for output and ordering. Snapshot history is not used for age:
this would change I7.

**Wait age for nudges** (rev 12, slice 1). Wait identity —
edge `(consumer repo, consumer @id, prerequisite reference)`; editing title or
owner of the line does not change it. Period `P` — first commit in
first-parent history of `origin/<default>` of the consumer repo where the parsed
TODO contains the edge but the first parent does not (last appearance; deletion
and re-addition — new period). Incomplete history or ambiguity → age unknown, no nudge. **Age** =
from date `P`; **silence** = from last movement. Movement resets
silence, not age.

**Staleness.** Age ≥ `stale_after_days` and silence ≥ `stale_after_days`,
where movement — commit with `@id` of prerequisite in message, PR with `implements`
on it, new comment in its thread, all **not** from `conductor[bot]`
(conductor's own writes are not movement; `updated_at` of issue —
also not) — event `stale`, action `nudge`. Repeat: no movement since last
nudge → `renudge_after_days` from it is enough; there was movement →
also need a full new silence period `stale_after_days`. Nudge does not
increase rank.

Previous snapshot is used only for "what changed" report; no
action depends on it (I7).

### 3.5 Node work state

For an open item — by `implements` edges and generation history of subject
`work/<repo>/<id>` (§5.9); first match from top:

| State | Signal | Consequence |
|---|---|---|
| `in_review` | open PR with `implements` on node (any author) | new launch prohibited; `need` — by PR (§5.2) |
| `in_flight` | last generation is `claimed`, or `abandoned` with recorded successor that doesn't exist yet | new launch prohibited; §5.6 recovery / §5.9 transition completion |
| `delivered` | last generation is `merged`, item is open | result check: owner question with options `close-item` (work done, forgot to close — bookkeeping edit `[x]` via `todo_hygiene_pr`, no worker), `more-work` (grant for specific next generation `g<n+1>`), `unknown` (show uncertainty, do nothing) |
| `rejected` | last generation is `rejected` | `decide`: "retry / leave" (retry — only by grant) |
| `idle` | no generations, no open PR | candidate per §4.1 |

## 4. Work order

### 4.1 Candidates

Ready (§3.3.1) open nodes outside cycles in work state `idle`; PRs —
candidates by their `need`.

### 4.2 Priority propagation

Node rank = minimum rank of focus among its own epic and epics of all
nodes that **transitively depend** on it (reverse traversal of `depends_on`).
Leaf of a parked epic, on which a focus 1 milestone depends, gets rank 1;
class remains "parked."

PR gets rank and "on path to milestone" flag from nodes it
**implements** (`implements`, §3.2). Mention in title or body does not give rank
(§4.4). PR `unblocks` — union of transitive consumers of all its targets
(a target on which another target depends also counts).
`closingIssuesReferences` is sufficient for link and rank, but
not for statements "PR fully implements item," "work is done" or
"can be merged" — those are separate checks (§3.4, PR table §5.2).

### 4.3 Sort key

1. rank (smaller — higher; no rank — at end);
2. on path to `goal` of its focus rank;
3. number of nodes transitively depending on it (more — higher);
4. age of oldest wait on it (older — higher);
5. node identifier.

Each position has `why`: where the rank comes from and through which chain,
how many it unblocks, milestone. Example:
`rank 1 via devtools/bundle-oracle-slice1 → spec-runner#603; unblocks 3`.

### 4.4 Output blocks (rev 11)

`status` shows the queue in three blocks; folding — a representation property:
snapshot stores all positions with `block` field, graph is not truncated.

1. **Milestone advancement** — positions on path to `goal` (candidates, decisions,
   PRs implementing path nodes) and **hints**: open PR in the same repo
   that mentions a path node (including title, `docs(#603)`) —
   "possible next step, link not confirmed." Hint is not an edge:
   gives no rank, not in queue, names how to formalize the link
   structurally (`Closes`, `@id:` in PR body, `@blocked_by` of item).
2. **Other focus actions** — positions with rank and confirmed
   signal: unblocks other nodes, staleness, PR with `need`, owner
   question per §5.7.
3. **Rest of backlog** — summary by focus and repo (candidates and
   condition waits); `status <repo>` expands repo fully.

A milestone position with hint is stated cautiously: "implementation — next type
of work; launch readiness not confirmed; possible preliminary
step — reviewing <PR>." PRs without rank, approved at head SHA with green CI,
— one compact line "off focus: PRs ready for merge review":
cheapness of action gives neither priority nor merge permission.

Inside block — key §4.3; wait line date orders only
within block: an old background item does not displace a step toward milestone. 2026-09-30 measurement: without blocks 14 of 15 top positions — items of one repo without
signal in alphabetical order.

## 5. Policy and actions

### 5.0 Unified action protocol

Each action — a plan record:
`{subject, revision, evidence, permission, preconditions, expected}` —
subject (node/request/generation), its revision, evidence the decision is based on,
permission (position level + grant if needed),
preconditions and expected remote state. Scheduler outputs such
records; **one executor** runs each through the same steps, and
recovery (§5.6, §5.9, §6.2) goes through the same path:

1. **authorize/revalidate** — immediately before **every** side
   effect: re-read roadmap from `origin` (writer §5.5, `autonomy`,
   focuses, `F.autonomy`, limits, `enabled_actions`) and recompute level;
   check host profile fence — **before** fence installation coverage (§8.2),
   host state (initialized, not in quarantine), key (fresh JWT and
   `GET /app`); re-read subject
   on GitHub/`origin` and verify revision and evidence; check that
   grant is still valid (§5.10). Any significant input changed →
   action is cancelled (rescheduled next run), others continue;
   writer revoked or `autonomy` dropped below action level →
   run stops making writes.
2. **write** — one write with marker (§5.4).
3. **verify** — re-read target and compare to `expected`; mismatch —
   outcome "uncertain" (§5.4).

**Shadow** (rev 12): host config mode `shadow = true` — steps 1 and
planning execute fully, mutation is not sent. Journal
distinguishes "allowed when enabled" (with blocking condition) and "permitted by
current roadmap"; at `autonomy = 0` the second is always false. Shadow proposals
are not executed and not played as a queue.

Residual race between last read and write where the API does not support
conditional mutation is acknowledged and not masked: conductor does not promise
an atomic fleet snapshot.

### 5.1 Actions

| Action | Level | Ensures |
|---|---|---|
| `close_shipped` | 1 | request/issue with confirmed completed work is closed `completed` with comment "what closed it" (artifact, actual version, SHA) |
| `notify_satisfied` | 1 | dependent knows prerequisite is fulfilled (addresses — §5.7) |
| `todo_hygiene_pr` | 1 | consumer plan is not lying: remove `@blocked_by` on **fulfilled** prerequisite; convert `@blocked_by:<repo>#<N>` to `todo://` when this issue's acceptance link to item is active; edit `@blocked_by` on slug rename (§6.3). Only these three transformations — all derived from structural facts |
| `nudge` / `pr_nudge` | 1 | producer / PR knows about staleness; nudge contains reason (what is waiting and since when) and next step; for red PR — names of failed checks at head SHA, links to them and note "log not read" (App has no `actions` rights; fix not suggested), without editing other's branch; red CI alone does not authorize nudge; repeat — per two branches §3.4 |
| `owner_queue` | 1 | owner queue is current |
| `request_triage` | 1 | mechanical request transitions (§6.2); slice 2 |
| `answer_fact` | 2 | factual question answered with citations path@SHA |
| `request_intake` | 2 | addressee evaluated the request (§6.3) |
| `launch` | 3 | ready candidate is executed and delivered as PR (§5.6) |
| `publish_snapshot` | outside levels | snapshot to vault (§7.4, matrix §5.5) |

Proposal to formalize `mentions` as dependency — **owner question** with
options (`formalize` / `no`); formalization by answer — `todo_hygiene_pr`
level 1 by grant (§5.8).

conductor **does not invoke** tools with other credentials
(`merge-pr.sh`, `review-pr.sh`, `attest-vendor.sh`, `human-merge.sh`): a PR ready
to merge — output position and, if stale, `pr_nudge`; merge remains with
the DarkFactory circuit with its own triggers.

Never, at any level and by any grant: merge; close another's PR without merge;
close issue as `not_planned` (owner does this manually (§5.1));
modify
authority-root paths; create repos.

### 5.2 `actor / need` table

Computed by code on first match:

| Leaf | `need` | `actor` |
|---|---|---|
| wait `unknown` only from prose `@trigger` (or unread `exists:` fact) | `wait_condition` | condition — not an owner question until slice 2 (rev 10: otherwise owner queue rewrites backlog — live measurement 30 of 38 questions) |
| wait `unknown` / prerequisite "cancelled" | `decide` | owner |
| node in `in_flight` | `recover` | conductor (§5.6) |
| node in `delivered` / `rejected` | `decide` | owner |
| request in cycle §6 | per state §6.2 | conductor / owner |
| legacy inbox-issue without acceptance link | `intake` | conductor |
| PR: CI red at head SHA | `fix_pr` | PR author |
| PR: no approving review at head SHA | `review` | review circuit |
| PR: approved, CI at head SHA still running or unknown | `wait_ci` | CI |
| PR: approved, CI green at head SHA | `merge` | DarkFactory merge circuit; owner, if repo has `Merge: human` or PR touches authority-root |
| issue with question (§5.7) | `answer` | question addressee (§5.7) |
| other issue without item merge | `triage` | owner (issue work only through TODO item: intake or owner) |
| open TODO item, `idle` | `implement` | item's repo; delegatability — position verdict (below) |

**`implement` delegatability** — position verdict `yes | no | unverified`
with reason (all conditions, otherwise `no`). Verdict `no` does not itself create
a question: `decide` to owner — only when the answer changes the next step
(§5.7), i.e., position can already receive `launch` (level 3 and class allows launch). Below — reason visible in output: no `@owner` —
"delegation candidate, authority not verified"; decision signal —
"possibly requires decision."

1. `owner_ref` of item (`plan-fields`): `repository:<repo>` or
   `github_user` = fleet owner. `github_user` of another person,
   `github_team`, `TBD`, absence — not delegatable. Absent
   `@owner` is not a permission: delegation of such item is possible only
   with an explicitly configured default executor for the repo (not introduced by this spec).
2. Work class (mechanical, pre-model):
   - **forbidden to this circuit** — `todo_context` context pack names authority-root
     path of the target repo: not delegatable at any grant;
   - **human decision** — accepting or changing policy, signing,
     approving, new ADR, new contract version: words `sign-off, approval, signing,
     approve, one-off, approval-policy, confirm, new contract version`
     in node or merged request title/body, or
     path under `prograph-vault/authored/decisions/` or `.github/`;
   - **executing accepted decision** — everything else, including mentions of `ADR`
     and `contract` without above signals ("fix implementation test of approved contract" —
     ordinary work);
   - node epic not `active` → human decision.
   Words — **signal**, not proof that decision is not yet made
   (2026-09-30 measurement: 4 of 5 triggers — decision already made or this
   is its execution); in first version the signal conservatively blocks `launch`,
   becomes a question only per §5.7, and
   each block is written to metrics (§10) with reason, to refine the list based on false
   positives; model pre-classification of signal — candidate for next slice, not this spec.
3. Repo in circuit: not `sdd-framework`, has `.git`.

Diff check after worker (§5.6) — **additional**, not replacing point 2.

### 5.3 Action selection

| `need` | position level | action |
|---|---|---|
| `decide`, `triage` | any | `owner_queue` |
| `recover` | ≥ 3 | recovery §5.6; < 3 — `owner_queue` |
| `review` | any | — (review circuit launches by its own trigger) |
| `merge` | any | — (output position; `pr_nudge` if stale; actor owner — `owner_queue`) |
| `fix_pr` | ≥ 1 | `pr_nudge` if stale; editing another's PR by agent — outside this spec |
| `answer` | ≥ 2 | model: `fact | decision` → `answer_fact` / `owner_queue` |
| `answer` | 1 | `nudge` if stale |
| `intake` | ≥ 2 | `request_intake`; < 2 — `owner_queue` |
| `implement` | 3, own class focus, delegatable | `launch` |
| `implement` | class background, focus F rank with `pull_prerequisites = true`, delegatable, level 3, budget `max_prerequisite_launches_per_run` not exhausted | `launch` |
| `implement` | class background/parked, delegatable, grant (§5.8), `min(run_level, F.autonomy)` = 3 | `launch` |
| `implement` | otherwise | `nudge` if stale, otherwise output only |

A position with an unconfirmed hint §4.4 receives neither `launch` nor
delegation question: a weak mention does not authorize launch, the link
must first be formalized structurally.

**Model edge** — exactly four places: (a) prose `@trigger`; (b)
`version_mismatch`; (c) classifying question `fact | decision` and answer draft;
(d) intake and worker. JSON schemas, as in `issue_worker.py`. Model unavailable →
`unknown`, no level ≥ 2 actions for the node. Decision signals
§5.2 point 2 also apply to questions: signal fired → `decision` without model call;
model can move `fact` to `decision`, not the reverse.

### 5.4 Action protocol

For each write — a remote object with stable identity, a marker,
result verification. Marker — hidden `<!-- conductor:v1 <kind> k=v … -->`
(unified format §5.10; identifier values — `h1-<hex>`, hash of
canonical serialization, alphabet `[a-z0-9-]+` (slice 1 spec, §4.4);
keys in canonical order; exactly one block —
last non-empty line; inserted source text is escaped so
the quote does not become a marker).

| Action | Remote object | Key / identity | Marker location | Done when |
|---|---|---|---|---|
| `close_shipped` | comment + issue state | `close:<node>:<period>:<evidence-sha>`, `period` — last `reopened` | comment | issue closed `completed` and current period marker exists; edges — after table |
| `notify_satisfied` | comment at address | `sat:<wait-id>:<evidence-sha>` | comment | marker at each address |
| `nudge` | comment | `nudge:<wait-id>:<P>:<n>`, `P` — period (§3.4), `n` — sequence number from valid markers | comment | marker exists |
| `pr_nudge` | comment in PR | `prnudge:<pr>:<n>` (new nudge head does not authorize) | comment | marker exists |
| `todo_hygiene_pr` | subject generation `hygiene/<repo>/<change-sha8>`, `change-sha` — hash of required transformations set (§5.9) | generation branch | PR body | all transformations in set exist on `origin/<default>`; PR open → wait; `rejected` → owner question; new transformation set → new subject (conductor closes old open PR as replaced — this is its own PR) |
| `owner_queue` | pinned issue body; comment on new question | body — full rewrite; comment — `q:<question-id>`; issue search — among open **and** closed | body; comment | body equals computed, issue is pinned (no slots → "partial," `GR-QUEUE-UNPINNED`); marker for each new question exists; closed by owner → do not reopen (`GR-QUEUE-CLOSED`), more than one → `GR-QUEUE-AMBIGUOUS`, no writes |
| `request_triage` | labels + comment | `triage:<request>:<check-rev>:<transition>` | comment | label = computed state, marker exists |
| `answer_fact` | answer comment | `ans:<question-key>` (§5.7) | comment | marker exists |
| `request_intake` | `intake-start` comment, `intake-verdict` comment (carries verdict, full `todo_line` and generation number `g`), for `accept` — conductor PR in addressee's TODO with subject generation `accept/<request>/<body-rev>` | `intake:<request>:<body-rev>:<n>`, `n` — sequence number of intake for this revision | comments; PR body | state §6.2 exited `intake`/`accept-pending` family |
| `request_rename` | `slug:` in request body | desired value — `slug` from last `accept` verdict | — (value check) | `slug:` body equals verdict's `slug` |
| `launch` | subject generation `work/<repo>/<id>` (§5.9) | generation branch | claim commit, PR body | generation PR exists |

`evidence-sha` in keys (rev 12) — hash of **fulfillment fact identity**
(first commit where item became `[x]`; `closed` event id; merge SHA), not
snapshot SHA: extraneous commit does not change key (slice 1 spec, §7.1).

**`close_shipped` edges** (rev 12): closed `completed` without marker — goal
achieved externally; closed `not_planned`/without reason — auto-closing
stopped, not considered fulfilled; marker exists, no verdict —
"partial." Basis is valid only in its **open period** (from
last `reopened` by any author after any closure): a PR merged before
reopening, and an answer to an old period's question do not close —
`GR-REOPENED` and question for the current period (slice 1 spec, §7.5).

- **Marker search** — in all comments of target and in PR body (with
  pagination); PR searched by `head=<branch>`.
- **Complete unfinished work.** Step marker exists, next step not done →
  next run executes it, if precondition still true.
- **Uncertain result** (timeout/write interruption): step not
  repeated in this run. Before sending mutation, its attempt is durably recorded in
  operational state (`in_flight`); not recorded — no mutation;
  remaining `in_flight` — uncertainty. Next run searches for marker
  or object by identity; found — done; not found — retries, but not before
  one hour from saved attempt time with same effect key
  (operation, target, event key — without plan revision) (manual run does not bypass delay). State loss — full quarantine on writes for 65 min (protective delay, not guarantee) with full recomputation after it. For objects with identity by content (generation/attempt branch, PR by `head` of that
  branch, issue state, queue body) retry does not create a second object;
  for comments residual risk —
  delayed write arriving after one hour — is accepted and named explicitly.
- **Step failure** two runs in a row → owner question. "In a row" — by
  mutation identity key (action, subject, significant revision, operation, target, event key), at most +1 per run; success resets; cancellation, revocation, budget, delay, and uncertainty — not failure;
  a run that did not send this step breaks the series, except delay of its own
  uncertain attempt; normative table — slice 1 spec, §5.4
  (rev 12). Repeated failure — one question per failure episode via
  `owner_queue` (slice 1 spec, §5.4).

### 5.5 Writers and limits

All conductor control writes are performed **only via App token** (conductor
uses no other credentials for fleet writes, §5.1) — therefore
revoking the App key revokes all its write capability.

**Controlling writer** (all §5.1 writes except `publish_snapshot`) — host
where simultaneously: (1) host name = roadmap `writer_host` from
`origin/<default>` of umbrella; (2) `now ≥ writer_since + 65 min`; (3) App
key is valid: fresh JWT and `GET /app` before each step (a valid installation
token does not prove key validity). Before **each** write step conditions
are re-verified together with all permission (§5.0, step 1); violated → run
stops writes.

**Writer transfer** (with guaranteed revocation):

1. Owner creates a new key for the new host (GitHub doesn't allow deleting
   the last App key, so new key — first), then **deletes the private
   key** of the old host. From the moment of deletion the old host cannot issue
   a new token — regardless of its availability.
2. Owner edits `writer_host` and `writer_since = <key deletion moment>`
   via PR in umbrella and places the new key on the new host.
3. New host starts writing no earlier than `writer_since + 65 min` — after
   expiry of any token issued by the old host (installation token lifetime — 1 h,
   plus 5 min buffer for clock drift).
   `writer_since` — moment of **confirmed** key deletion in App settings
   (not PEM file deletion on server).

Each host has its own App key (App allows multiple keys), so
revoking one does not affect others. `flock` on host prevents overlap of its
own runs (busy → exit `skipped`, code 0).

**Write matrix:**

| Command | Control writes to fleet | `publish_snapshot` |
|---|---|---|
| `status`, `why`, `plan` | never | never |
| `run` on controlling writer | by levels | yes, if `publish = true` in host config |
| `run` on any other host | never (level 0) | yes, if `publish = true` |

`publish_snapshot` does not depend on level, `partial`, `ID-MISMATCH` (snapshot
carries `graph_state` and findings) and is performed **using the host's own git
credentials** in vault — like `dispatcher publish-snapshot` today, not App token.

**Limits:** write = each **attempt** at a mutating GitHub/`git push`
call to fleet, including uncertain ones (`max_writes_per_run`); rate limit rejection durably prohibits installation writes until `Retry-After`/limit reset (completely, without upper bound), including on manual run; prohibition derived from installation call journal; unknown deadline (no headers, interrupted call, state loss) — 1, 2, 4, max 8 h (conductor policy, slice 1 spec, §5.5); launch = each worker run, including intake
(`max_launches_per_run`), and not more than one launch per repo per run.
Remainder — to next run, finding `RUN-BUDGET`. `publish_snapshot` not in
limits.

### 5.6 `launch` delivery stage

`launch` applies **only to TODO items** and uses only
`todo_worker.py`; work on issue comes here through the item (intake or
owner). Worker intentionally does not publish or commit ("publish phases
absent by construction") and stays that way. Conductor commits and publishes.

1. **Claim.** New generation `g<n>` of subject `work/<repo>/<id>` authorized
   by §5.9 rules. Fresh `git worktree` of target repo from `origin/<default>` in
   `out/conductor/attempts/<repo>/<id>/g<n>/`; empty commit
   `conductor: claim <id> g<n>` on branch `conductor/work/<repo>/<id>/g<n>`
   pushed **before** launching worker.
2. **Worker** `todo_worker.py --mode execute` in this working copy,
   environment without tokens (§8.3). Gates — `execute_allowed` from
   `todo_context` (requirement sufficiency; not publication permission).
   Worker result (its JSON) saved in attempt directory.
3. **Acceptable outcome.** Published only when: exit code 0,
   `outcome = done` (schema `todo_worker.py`), non-empty diff. `blocked`,
   `needs_human`, error, or empty diff → branch and working copy remain,
   owner question with worker result.
4. **Diff check** (code): only within working copy; no authority-root paths
   of target repo, `contracts/`, `.github/`. Failure → as point 3.
5. **Working commit (conductor) → push → PR** from App; working commit message
   `conductor: work <id>` (distinguishable from claim); PR body with `@id:<id>`
   and marker. Then ordinary review/merge circuit.

**Recovery** (`in_flight`, level 3). Checks: remote branch head (claim or
working commit), local attempt branch, worker result. First match from top:

| Attempt state | Action |
|---|---|
| Generation PR exists | nothing: open — `in_review`, closed — generation is terminal (§5.9) |
| remote head — working commit, no PR | point 5, PR only |
| local working commit exists, remote head — claim | push working commit, then PR |
| working copy with diff and worker result exist, no working commit | continue from point 3 |
| worker result exists with outcome other than acceptable | owner question (as point 3), if not already there |
| attempt directory not on host or worker result absent | owner question "attempt lost: restart?"; no automatic retry |

Restarting worker on a node — only by owner grant on this
question (§5.8), per transition table §5.9 (row "`claimed`, attempt lost").

### 5.7 Addresses, neighbor questions, owner questions

**Delivery address** of a dependent node: for issue — its thread; for item —
threads of all requests merged with it or originating from it; for TODO-only
item without requests — `todo_hygiene_pr` in its repo (PR is both notification and
plan edit).

**Neighbor question** (input `answer`) — comment or issue body with line
`ask: <repo>`: addressee is specified structurally, not guessed by author
(one account may speak for multiple repos); `<repo>` must be among target repos
(otherwise — owner question). Question without `ask:` — not input
`answer_fact`: conductor may **suggest** an addressee in owner queue,
but does not answer on behalf of a guessed repo. Answer references the original
comment (`question-key`). `ask:` line introduced by `CLAUDE.md` wave (§9).
Question identity `question-key = (issue, comment-id | body,
sha256(text))`. Answer — in same thread, with link to comment, with
context of **addressee repo** (working copy with `origin/<default>`).
Edited question — new key: old answer remains, new one is published. Multiple questions
in one comment — one key, one answer to all.

**Owner question** — only on positive criterion (rev 11): there is
a specific unfinished choice that cannot be resolved from active
documents, **and** the answer will change the next step. Number of questions is not
itself a quality measure. In slice 0, criteria met by: prerequisite
`missing`, "cancelled," `version_mismatch`, closed without reason
(`closed_unknown`: `treat-done` / `treat-cancelled` / `keep`), `GR-SHIPPED-OPEN`. Not questions:
decision signal and absent `@owner` at non-launch level (position annotations),
prose `@trigger` (`wait_condition`), foreign owner. Slices 1–3 add grants (§5.8),
`delivered`/`rejected` (§3.5), and delegatability at launch level.

Question asked only for position **with rank** (linked to
focus, §4.2); `decide` without rank is visible in output, but not in owner queue —
queue must not rewrite the entire backlog into questions (§10,
metrics). `question-id = sha256(kind, subject, evidence,
options in order)[:8]` (changing options or their order — new question,
old "2" does not get new meaning);
pinned umbrella queue issue (label `owner-queue`, author —
conductor) lists questions: link, question in one line, options with
**stable names** (`retry`, `delegate`, `close-item`, `more-work`,
`keep`, …) and default option, what answering unblocks. Owner mention in comment — GitHub notification mechanism; delivery depends on
their settings.

### 5.8 Owner response and grant

Owner responds **via comment in queue**: `Q-<id>: <option-name>`
(e.g., `Q-a81c2f: retry`); option number is also valid — option set and order
are part of `question-id`. Author and version check — §5.10. Answer
valid while `question-id` is the same (evidence changed →
new question, old answer not applied). Free text **is not a grant**:
conductor may understand it and respond with a suggestion
("Understood as grant to retry launch; to execute confirm
`Q-a81c2f: retry`"), question remains open until a structured answer.

Grant refers to the **specific** next generation (`g<n+1>`, §5.9).
Technical completion of an already-granted interrupted attempt (§5.6, row
"`abandoned` with recorded successor") does not require a new grant.

A response choosing an action — **grant**: permission for exactly this action
on this node at this version. Grant removes only the restriction named in
the question:

- `launch` prohibition for background/parked class (§2.4);
- absence of automatic restart of lost attempt (§5.6) and new
  generation after `rejected` / `delivered` (§5.9);
- semantic formalization of `mentions` (§5.1);
- delegatability by `owner_ref`/decision signals (§5.2) — option "delegate."

Grant **does not** raise `run_level` above roadmap and does not remove absolute
prohibitions §5.1. Action requiring level above current remains in queue
with note "granted, waiting for level."

### 5.9 Delivery generations

Each conductor PR delivers a **subject**: `work/<repo>/<id>` (`launch`),
`accept/<request>/<body-rev>` (request acceptance), `hygiene/<repo>/<change-sha8>`.
A subject delivery attempt — **generation** `g<n>` on branch
`conductor/<subject>/g<n>`.

- **Subject history** — all PRs by author `conductor[bot]` in target repo in
  any state (`state=all`, paginated) with head under
  `conductor/<subject>/`, plus remote branches under this prefix without PRs.
  GitHub retains closed PRs even after branch deletion, so history is not
  lost from branch cleanup.
- **Generation state:** `claimed` (branch exists, no PR), `open`, `merged`,
  `rejected` (closed without merge). Last two — terminal.
- **Terminal `abandoned`**: generation branch without PR, whose head is
  commit `conductor: abandon g<n>`. conductor **does not delete** generation branches:
  without PR, branch is the only generation record in history, and number must not
  reset.
- **Transitions.** Subject has at most one non-terminal generation;
  grant question-id includes last generation number (§5.8):

| Last generation | What is allowed | Condition |
|---|---|---|
| none | create `g1` | action allowed by level and policy |
| `claimed`, attempt alive (§5.6) | continue the **same** generation | — |
| `claimed`, attempt lost | push `conductor: abandon g<n> -> g<n+1> permit Q-<id>` → `abandoned` with recorded successor, then create `g<n+1>` | grant "restart" |
| `abandoned` with recorded successor, no successor (transition interrupted) | create recorded `g<n+1>` by grant from commit | same grant (evidence unchanged: successor recorded before change) |
| `open` | nothing (wait) | — |
| `rejected` / `abandoned` | create `g<n+1>` | grant "retry" |
| `merged`, subject `work/…`, item open (`delivered`) | create `g<n+1>` | grant "more work needed" |
| `merged`, otherwise | nothing: `work/…` with closed item — done; `accept/…` — acceptance link (§6.3); `hygiene/…` — set delivered | — |

### 5.10 Control messages and their trust

Protocol state lives in GitHub (comments, branches, PRs) — this is its
storage, so it has a contract, not just string markers.
One control event decoder; event is valid only when all conditions are met:

| Event | Format | Allowed author | Additionally |
|---|---|---|---|
| conductor marker (`intake-start`, `intake-verdict`, `triage`, `sat`, `close`, …) | `<!-- conductor:v1 <kind> <key=value …> -->` | only `conductor[bot]` | comment not edited after creation (`updated_at = created_at`); otherwise event invalid, owner question |
| owner response | `Q-<id>: <number>` in queue | only fleet owner login | text at time of reading is used; already executed response not read again |
| two responses to one `Q-<id>` with different options | — | — | neither is executed; derived question `Q-<id'>`, `id' = sha256("confirm", id, canonical set of valid responses (`comment-id:value` by ascending `comment-id`; response edit and deletion change the set; confirmation is tied to set content — set returning to confirmed state restores its effect), protocol version, options in order)[:8]`, options — distinct chosen values in order of original question options, `keep` last if not among them; confirmation chooses a response but does not remove checks; new response to `Q-<id>` changes `id'`, even one repeating the chosen value (old confirmation invalid); conflict on confirmation — no new questions, output "leave one answer" |
| response to `Q-<id>` not in current queue | — | — | ignored (question is stale) |
| generation commit (`claim`, `work`, `abandon`) | message `conductor: <kind> …` | committer — App | otherwise generation not recognized (`GR-FOREIGN-GENERATION`, owner question) |

Properly formatted marker from another author, copied marker, deleted
comment — not events. Authority comes only from author + format + schema
version, text alone — does not.

## 6. Cross-repo requests (request node)

### 6.1 Channel and authority

A repo (its session/agent) that needs something from a neighbor opens **an issue in
the umbrella** with label `request`:

```
kind: need | report
slug: <proposed @id at addressee>
from: <repo>#<@id of waiting item>      # required for kind: need
to: <repo>
<prose: what is needed and why>
```

`kind: report` — failure notification without a waiting item (ADR-ECO-006
capability retained); `GR-ORPHAN-REQUEST` and rank step do not apply to it.

**Trusted authors:** owner, `ai-prosto`, `conductor[bot]`,
collaborator with `write` on `from` repo (collaborator API). Other author →
`triage` to owner.

Sender's waiting item carries `@blocked_by:todo://<to>/<slug>`; while request
is open, this edge is not `GR-DANGLING-WAIT` (`check-plan-fields.py` edit, §9).

**Requirement revision** `body-rev = sha256(kind, from, to, prose)` —
content bytes are saved, only line endings (LF) and trailing whitespace
are normalized (code blocks and literals are not collapsed); markers store full digest,
short 8 characters — display only. `slug:` **not included** in
revision: it is a name, not content, and rename per protocol D4 does not change revision.
Changes only on content edit, not from labels/comments. **Mechanical check revision** `check-rev` — same
hash over all fields, including `slug`: fixing one name re-opens
mechanical check without changing acceptance.

### 6.2 State function

State computed each run **per first match from top**.
**Last verdict** — latest `intake-verdict` marker of any revision;
it replaces all previous. `intake-start` markers counted only for
current `body-rev`, mechanical rejection markers — only for current `check-rev`. Label — cached result.

| # | State | Condition |
|---|---|---|
| 1 | `intake` | `intake-start` for current revision exists after last verdict |
| 2 | `changed` | active acceptance link, its revision ≠ current (fulfilled old item **does not** close changed request) |
| 3 | `done` | active acceptance link **for current revision**, merged item `[x]` |
| 4 | `accepted` | active acceptance link for current revision, item open |
| 5 | `accepting` | last verdict — `accept` for current revision with generation `g`, generation `g` PR is open |
| 6 | `accept-rejected` | same, generation `g` — `rejected` |
| 7 | `accept-pending` | last verdict — `accept` for current revision with generation `g`, generation `g` absent or `claimed` |
| 8 | `needs-human` | last verdict — `needs_human` for current revision |
| 9 | `declined` / `countered` | last verdict for current revision — `decline` / `counter` respectively |
| 10 | `needs-revision` | mechanical rejection marker for current `check-rev` |
| 11 | `deferred` | `kind: need`, waiting item has no rank, or its epic is parked |
| 12 | `new` | otherwise (including last verdict on old revision without active link) |

Actions by state:

| State | Action |
|---|---|
| `new` | mechanical check (fields, `to` among target repos, waiting item for `need`, no open duplicate `(to, slug)`); failure → rejection marker (`needs-revision`); success → `request_intake` (level 2) or `owner_queue` (< 2). Item `todo://<to>/<slug>` already exists without link — `GR-SLUG-MATCH`, intake decides if that's the same work |
| `needs-revision` | wait for any field edit (new `check-rev` → `new`) |
| `countered` | wait for content edit (new `body-rev` → `new`) |
| `deferred` | wait for rank; epic parked — owner question |
| `intake` | `intake-start` older than 2 h without verdict → repeat intake (intake is read-only, repeat is safe) |
| `accept-pending` | `request_rename` if slug mismatch; then complete the **same** generation `g` from `todo_line` saved in verdict comment: branch exists — check it, commit/push if needed; then PR — **without** new intake or model call |
| `accepting` | wait for merge |
| `accept-rejected` | owner question: "accept differently (new intake) / leave"; answer "new intake" — grant: new intake, its `accept` verdict gets generation `g+1` (§5.9) |
| `accepted` | tracking §3.4 |
| `changed` | owner question: accepted work was for old revision — "re-evaluate (new intake) / leave"; new intake will replace verdict, link for new revision will supersede old |
| `needs-human` | owner question with intake `reason`; answer "accept / decline" executed as verdict |
| `declined` | owner question "close?"; closing `not_planned` done by owner manually (§5.1) |
| `done` | `close_shipped`; `todo_hygiene_pr` at sender removes fulfilled `@blocked_by` |

### 6.3 Intake and acceptance link

Intake — worker in `plan` mode (without writes) in fresh working copy of addressee;
context: its `CLAUDE.md`, `TODO.md`, `epics.toml`, `roadmap.toml`, request
body. Output per schema:

```json
{"verdict": "accept | decline | counter | needs_human",
 "slug": "…", "epic": "…", "reason": "…", "todo_line": "…"}
```

- `accept` → code checks `todo_line` with `plan-fields` parser: `@id` = `slug`
  of output, `@epic` in registry, `@source-ref:ai-orchestrators-workspace#<N>`
  (existing provenance tag), **checkbox open** `- [ ]`. Failed →
  `needs_human`. Accepting new revision of a request whose item is already `[x]`,
  **reopens** item with the same PR edit (same `@id`, line
  updated). If intake considers v2 already covered by what was done — verdict
  `needs_human` with coverage evidence, owner decides.
- **Fulfilled per revision** — item `[x]` on `origin/<default>` **and**
  commit that set `[x]` is a descendant of the merge commit of the PR accepting this
  revision. `[x]` set before acceptance does not prove fulfillment of current revision;
  `done` rows (§6.2) and wait fulfillment (§3.4) read exactly this condition. Passed → conductor PR in addressee's TODO; in PR body and verdict comment — accepted `body-rev`.
- **Acceptance link is active** when simultaneously: item with
  `@source-ref:ai-orchestrators-workspace#<N>` exists on `origin/<default>`
  of addressee, and **last** `accept` verdict in request thread — of that
  `body-rev` and generation whose PR was merged (subject
  `accept/<request>/<body-rev>`).
  Slug match without `@source-ref` is not an acceptance link. Body edit after
  acceptance → state `changed`.
- Accepted under different slug → `request_rename` checks `slug:` of body against
  `slug` from last `accept` verdict (rename protocol ADR-ECO-006
  D4; revision does not change from this, so interrupted rename is
  completed by next run with same check), and `todo_hygiene_pr` at
  sender updates `@blocked_by` to new name.
- `decline` → `declined`, `counter` → `countered`: verdict as comment;
  `needs_human` and decision
  signals → owner queue.

### 6.4 Legacy

Open inbox-issues in repos (ADR-ECO-006, 9 as of 2026-09-29) are handled by the same
cycle with a shift: acceptance link — per ADR-ECO-006 D2 rule (item with
request's `slug:`), but `close_shipped` **is not executed** per it without
`@source-ref` — instead of closing, owner question "looks shipped,
close?" New requests — only via umbrella after ADR-ECO-012 and `CLAUDE.md` wave.

## 7. Output and interfaces

### 7.1 Snapshot

Each run writes `out/conductor/<run_id>/snapshot.json` (contract
`conductor-snapshot/v1`, JSON schema `devtools/contracts/conductor-snapshot/v1/`):
`host`, `run_id`, `started_at`, `writer` (bool and reason), `roadmap`
(source, SHA, findings), `run_level`, `sources` (each source's state and SHA),
`graph_state`, `nodes` (with work state §3.5), `edges` (with type), `waits`
(verdict, `reason`, `evidence`), `queue` (positions with `why`, `actor`, `need`,
level and action), `cycles`, `findings`, `actions` (plan; step journal with
markers and outcomes), `owner_questions` (with `question-id`, options,
grants), `changes_since_previous` (for report only). `run_id` — moment of
input collection; for `run --replay` — moment of run itself with suffix
`-replay`, to avoid overwriting the run whose inputs are replayed (#511).
Snapshot is verified against schema before writing (code 1, §7.2).

### 7.2 Commands (`conductor.py`, aliases in `Makefile`)

- `status [<repo>]` — focuses, three queue blocks (§4.4), cycles,
  triggered/stale waits, owner questions; with `<repo>` —
  all positions for that repo;
- `why <node>` — `depends_on` chain from node to leaves with `actor`/`need`;
- `plan [--level N] [--roadmap P]` — actions that would be executed;
- `run [--level N] [--roadmap P]` — run;
- `init-state --config <path>` — explicit initialization of host operational
  state (rev 12): normal `run` without it does not write;
- `--selftest` — built-in checks without network (devtools convention).

Exit codes: 0 — run complete (`complete`, `partial`, `skipped`); 1 —
snapshot violated contract JSON schema: conductor defect, written as
`snapshot.invalid.json`, not `snapshot.json` (#511); 2 — CLI arguments not
parsed, including unknown repo at `status <repo>` (usage in stderr, snapshot
not written); 3 — no source collected (including absent/broken `--replay`,
broken manifest — one line in stderr); 4 — run complete in degraded mode due to configuration
(`RM-INVALID`, `ID-MISMATCH`) — for any command; `run` writes snapshot,
`status`/`why`/`plan` never write snapshots. `plan --level N` —
controlling writer simulation: ceiling `min(N, roadmap.autonomy)`, `0` for
`partial`/`RM-INVALID`; host identity not checked, because `plan` does not write
(rev 10).

Skill `skills/conductor/` — conversational mode on top of the same commands.

### 7.3 Background and schedule

- **Controlling writer (VPS):** systemd timer modeled on R16
  (`deploy/conductor/`, user `conductor`), once per hour,
  `run --level 3` (ceiling from roadmap).
- **Other hosts:** launchd/manual run; no control writes (§5.5).
- Manual `run` on writer — same path as timer (`flock`), does not bypass
  operational state delays. Host config sets `profile`
  (`fleet`/`acceptance`) and `shadow`; profile `acceptance` — separate config
  with separate state directory and sandbox fence (slice 1, §9).

### 7.4 Snapshot publication and dispatcher

`publish_snapshot` (matrix §5.5) writes `derived/conductor/<host>.json` to
the `derived-snapshots` branch of vault via ephemeral `git worktree` mechanics,
like `dispatcher publish-snapshot`. Registering `derived/conductor/` as
new writer path — a vault authority change (§9).

dispatcher vendors `conductor-snapshot/v1` and reads
`origin/derived-snapshots`; one integration provides:

- web panel "Orchestrator": queue with `why`, chains, cycles, waits,
  owner questions;
- view in existing dispatcher VSCode extension (`vscode-ext`), `why` from
  context menu;
- read-only MCP tools `conductor_queue`, `conductor_why`.

Action buttons — second integration slice; mutations — human click.

## 8. Accounts and tokens

### 8.1 Roles

| Role | Who |
|---|---|
| control writes: PRs, comments, closing issues, labels, queue | GitHub App `conductor` (`conductor[bot]`) |
| reviews | `ai-prosto` via `review-pr.sh` (unchanged; conductor does not invoke) |
| merges | `ai-prosto`, `merge-pr.sh`, DarkFactory circuit (unchanged; conductor does not invoke) |
| authority-root, "Merge: human" | owner, `human-merge.sh` (unchanged) |
| snapshot publication to vault | host git credentials |

Why App (owner decision 2026-09-29): separate actor — agent questions
arrive to owner as external mentions, not as their own actions
(GitHub does not notify about own actions by default; delivery in any case — per their
settings); agent actions distinguishable in history; narrow permissions; token lives
one hour, no eternal PAT on VPS; revocation — by key deletion; ToS "one free
machine account" is taken by ai-prosto. Limits not a concern: REST ≥ 5,000
requests/h, as with PAT; secondary limits shared; run volume — dozens
of reads, single-digit writes.

### 8.2 Permissions and installation check

App permissions: `contents`, `issues`, `pull_requests` — write; `checks`,
`statuses`, `metadata` — read. No admin. Installation — on **all target repos**:
manifest repos + umbrella `ai-orchestrators-workspace`.

Before first run write (JWT from this host's key):
`GET /app/installations/{installation_id}` (id — from host config) —
installation exists, `account.login` = fleet owner; token issued
for this installation; `GET /installation/repositories` **with this token** (with
pagination) — umbrella profile must be covered (in `acceptance` profile —
sandbox); other target repos checked individually. Repos that are only
read and lie outside the profile fence do not require coverage. Installation check — at run start;
specific repo coverage — fresh request
`GET /repos/{owner}/{repo}/installation` before each write to it, **after**
host profile fence (fence rejection is not masked by coverage
rejection). Error or mismatch → `ID-MISMATCH`,
level 0. Uncovered repo → writes to it prohibited (`ID-REPO-UNCOVERED`);
uncovered umbrella → `ID-MISMATCH` (without it no queue or requests).

### 8.3 Environment separation

- App token passed **only** to conductor's child processes for its
  writes: GitHub API calls via App token — own HTTP adapter, token
  only in `Authorization` header in process memory, redirects not followed
  (rev 12, slice 1 spec §4.5; owner decision 2026-10-01 — replaces
  `gh api`/`GH_TOKEN` for App calls); `git push` —
  HTTPS remote and credential helper with `x-access-token:<token>` (SSH remotes
  not used for writes). Token older than 50 min refreshed before step;
  refresh does not retry uncertain mutation. No token → no write,
  no fallback to saved `gh` account. Key, JWT, token and authorization headers
  do not appear in journal, snapshot, error texts or call accounting.
- conductor does not invoke tools with ai-prosto and owner credentials
  (§5.1); `checks`/`statuses` permissions needed only for computing PR `need`
  by head SHA (§5.2).
- **Worker and intake isolation — criterion, not variable clearing.**
  Removing `GH_TOKEN`/`GITHUB_TOKEN`/`GH_ENTERPRISE_TOKEN` is insufficient:
  `gh` reads saved authorization from `GH_CONFIG_DIR`, git — credential
  helpers, ssh — agent. Criterion: worker/intake process **cannot
  obtain** App key, installation token, host git and `gh` credentials,
  ssh-agent and snapshot publication credentials, even if instruction in
  repo says to publish result. Implementation (separate system
  user without access to these paths and sockets, or container with explicitly
  passed working copy) — slice 2 choice; verification — integration
  environment test: from under worker, `gh auth status`, `git push`, key read and
  ssh-agent — failure.

App creation, host keys and installation — **owner's responsibility**; until then conductor
runs at level 0.

## 9. Work outside devtools

| What | Where | How |
|---|---|---|
| `roadmap.toml`; labels `request`, `owner-queue`, `needs-revision`, `deferred`, `intake`, `accepting`, `accept-pending`, `accept-rejected`, `accepted`, `changed`, `needs-human`, `countered`, `declined`, `done`; pinned queue issue | umbrella `ai-orchestrators-workspace` | PR to umbrella |
| ADR-ECO-012 "conductor as cross-repo request node": replaces D1 (addressing — umbrella), extends D3 (`kind`, `to:`, required `from: <repo>#<id>` for `need`, state labels), clarifies D2 (acceptance link = `@source-ref` + accepted revision; slug rule — legacy only, no auto-closing), preserves D4 (rename), revises D6 (umbrella as routing table); compatibility for open inbox-issues (§6.4) | `prograph-vault/authored/decisions/` | PR to vault |
| registration of writer `derived/conductor/` on `derived-snapshots` branch | vault | same PR |
| ADR "Fleet agent": `proposed` → `accepted` with link to this spec | vault | same PR |
| `CLAUDE.md` fleet wave: "need edit at neighbor → request in umbrella"; neighbor question — with line `ask: <repo>` | all fleet repos | wave PR (like ADR-ECO-011) |
| `check-plan-fields.py`: wait on slug with open `request` in umbrella — not dangling | devtools | in this arc |
| panel, VSCode view, MCP, `conductor-snapshot/v1` vendoring | dispatcher | dispatcher inbox-issue (before ADR-ECO-012 — per ADR-ECO-006) |
| GitHub App: creation, permissions §8.2, installation on target repos, key on each writing host | owner account | manually by owner |

## 10. Testing

Core is deterministic → fleet fixtures: bare repos with `origin/<default>` and
differing working copy, `gh` JSON responses, `roadmap.toml`, `epics.toml`.
GitHub — through `Ops` interface with fake (pattern `governance/ops.py`);
model — fake harness with schema output; time — by injection
(managed clocks for age, silence, delays and quarantine). Negative
results proven by anonymized call accounting of write adapter
("call not sent" vs. "no write"), without tokens and headers
(rev 12).

Graph and ordering:

1. `A → B → C`, C open → only C is ready; C `[x]` → B is ready.
2. Ping-pong formalized on both sides → `GR-CYCLE`; one side
   as mention → no cycle, `GR-WEAK-EDGE`.
3. Leaf of parked epic on which focus 1 milestone depends → rank 1;
   at level 3 — owner question; after grant with `F.autonomy = 3` —
   `launch`; with `F.autonomy = 2` — "granted, waiting for level."
4. Delegatable executable focus candidate at level 3 → `launch`, not
   `nudge` (I3).
5. `owner_ref` = `TBD` / other person / team → verdict `no`, not
   `launch`; question — only at launch level; title with "sign-off" →
   note "possibly requires decision," not `yes`, no model call.
6. Open person's PR with `implements` on node → `in_review`, no `launch`.
7. `[x]` only in working copy → not done.
8. Reference to 40-day-old issue → back-read, `complete`; search with
   `incomplete_results` → `partial`, level 0.
9. Prerequisite closed `not_planned` → "cancelled," owner question.
10. Waited for `v1`, `v2` exists → `unknown / version_mismatch`.

Actions and idempotency:

11. Condition fulfilled, level 0 run, then level 1 → `notify_satisfied`
    in second.
12. `close_shipped`: comment exists, closing failed → next run
    closes, no second comment.
13. Nudge (rev 12): age and silence ≥ `stale` → `n=1`; same run
    again → no; no movement and ≥ `renudge` → `n=2`; movement after
    nudge → need another full silence period `stale`; edge deleted and re-added → new `P`, `n=1`; unread history → no nudge.
14. Repeat run without changes → zero writes.
15. `todo_hygiene_pr`: open generation PR → wait; closed without merge →
    question, generation not recreated; set changed → new generation,
    old PR closed as replaced; edits on `origin` → done.
16. Uncertain write result → retry only in next run.

Requests:

17. State function: for each of 12 rows §6.2 — fixture giving
    exactly that state, and negative twin giving adjacent state;
    re-accepting new revision with open item → `accepted`, not
    `changed`; `accept` verdict without PR → `accept-pending` → PR from
    saved `todo_line` without model call; acceptance PR closed without
    merge → `accept-rejected`; `needs_human` → `needs-human`.
18. Body edit after acceptance → `changed`, owner question.
19. Intake: `todo_line` fails parser → `needs_human`; `accept` → PR
    `accepting`; slug matched without `@source-ref` → `GR-SLUG-MATCH`; accepted under
    different slug → `slug:` edit + PR at sender, `changed` does not arise.
20. `intake-start` older than 2 h without verdict → repeat intake.
21. `kind: report` without waiting item → no `GR-ORPHAN-REQUEST`, not
    `deferred`, intake at level `min(run_level, 2)`.

Delivery:

22. Each row of recovery table §5.6 → its own action (including
    "local working commit, remote head — claim" → push, then PR);
    lost attempt → question, no auto-retry.
23. Worker returned `outcome = blocked` / `needs_human` with non-empty diff →
    no PR, question; `outcome = done` with empty diff → no PR, question.
24. Diff touches authority-root → no PR, question.

Writers, tokens, owner:

25. Host ≠ `writer_host` with `--level 3` → zero control writes;
    `publish_snapshot` with `publish = true` executes.
26. `now < writer_since + 60 min` → level 0.
27. `writer_host` changed mid-run → writes stop from
    next step.
28. At no level does conductor invoke `merge-pr.sh`, `review-pr.sh`,
    `attest-vendor.sh`, `human-merge.sh` (check via `Ops` journal); ready
    PR → output position.
29. Token does not cover umbrella → `ID-MISMATCH`.
30. Response `Q-<id>: 2` with same evidence → grant; with changed evidence →
    not applied; free text → not executed.
31. Grant for action at level above `run_level` → "granted, waiting for level."
32. `RM-INVALID` → unranked queue, snapshot written, code 4.
33. Neighbor question without `ask:` → not `answer_fact`; with `ask: <repo>` → answer from
    working copy of that repo.
34. Generations: launch PR closed without merge, branch deleted → node `rejected`
    (history by closed PR), not `idle`; retry only by grant → `g2`.
35. Launch PR merged, item open → `delivered`, question, no `launch`.
36. v1 accepted, item `[x]`, body edited to v2 → `changed`, not `done`;
    no closing and no wait removal.
37. `accept-rejected` → grant → new intake `accept` → generation `g2` →
    `accepting`.
38. Slug rename interrupted after verdict → next run
    completes `request_rename`; `body-rev` unchanged, no repeat intake.
39. v1 accepted, item `[x]`, body edited to v2 → sender wait
    `pending / request_changed`; no `notify_satisfied`, no hygiene removal.
40. `accept` verdict with `g1`, branch pushed, no PR created → `accept-pending`,
    `g1` completed, intake not called.
41. Transition table §5.9: each row — fixture; `delivered` + grant
    → `g2`; lost `claimed` + grant → `abandon` commit, then `g2`;
    generation number does not reset after merge circuit deletes branches.
42. Mechanical rejection for duplicate `(to, slug)`, only slug fixed →
    new `check-rev` → `new`, `body-rev` same.
43. Worker finished, owner lowered `autonomy` to 0, host same →
    no publication (§5.0).
44. Request changed between graph collection and `close_shipped` → action cancelled.
45. Control messages: foreign author with correct `Q-<id>`; copied
    conductor marker from another author; edited marker; two
    contradicting responses; changed option order → none gives authority.
46. v1 `[x]` → v2 accepted → acceptance PR reopens item; `[x]` before
    acceptance merge does not give `done`; `[x]` after — gives.
47. `body-rev` distinguishes requests differing by whitespace inside code
    block.

Regression parsing 2026-09-30 (slice 0):

48. Request without `inbox` label with recognized protocol (`from:` with prose
    after repo) → merge and `GR-INBOX-NO-LABEL`; `slug:` without `from:`,
    `from:` with unknown repo, `slug:` without item → not a request.
49. Sender waits on `from:` of closed `completed` request, addressee item
    waits for sender → no wait, no cycle; same request
    open → cycle; closed `not_planned` → "cancelled."
50. `@blocked_by:todo://<former-name>/<id>` → edge to canonical
    item, no `missing` and no question; `@blocked_by:<repo>#<N>` on PR →
    edge to `<repo>!<N>`.
51. PR `Closes #N` on path node → rank and "milestone" block; PR with `(#N)` in
    title → hint without rank; same `(#N)` on node outside path →
    no hint.
52. Decision signal and absent `@owner` at level 0 → annotations, no questions;
    at level 3 for focus candidate → question "delegate / keep."
53. Blocks: milestone step above old background item; items without signal —
    summary by repo; `status <repo>` expands; snapshot stores all
    positions.
54. No line date → age "unknown," not 0.
55. Milestone position with hint → "launch readiness not confirmed,"
    PR named as preliminary step, no separate hint line.
56. Approved PR without rank → "off focus" line, rank does not grow,
    block — summary.
57. Hint at level 3 position → no `launch?` and no question
    "delegate / keep."
58. `slug:`/`from:` not in header (code block, unclosed fence,
    HTML comment, indented code) or repeated → not a request, no
    false cycle; header `from:`/`slug:` in reverse order → request.
59. Bare `#N` in open PR title → weak back-read target;
    non-existent or truncated PR → source `read` with note, graph
    `complete`; `#N` in body (anchor, reference link) and URL — not links.
60. Adding second `@id` to PR does not reduce `unblocks`.
61. Weakly back-read declined request with `from:` → no wait and
    question; its merge by `slug` gives hint, not work merge.
62. Link both strict and weak, strict read failed → `partial`.
63. Protocol fields not in header → issue visible, `GR-PROTOCOL-UNRECOGNIZED`.

**Utility metrics** (in each run snapshot, §7.1):
waits cleared (and median time from `satisfied` to removal); available actions
executed / total available; fraction of `partial` runs; owner questions —
total and by reason (grant, `unknown`, delegatability at launch level);
position annotations by reason (decision signal, no `@owner`) — for refining word list;
launches and their outcomes.

**Live acceptance by slices:** (application to slice 1 — its spec §10.2)
level is enabled when for a week on
schedule: (1) no false actions (journal analysis by owner); (2) `partial`
fraction below threshold named in slice spec; (3) owner questions
fewer than cleared waits — system removes manual work, not
rewrites it into queue; (4) for slice 0 — **replay** on saved
inputs: queue top matches owner priorities and shows previously
invisible chains; final run — with `fetch` (without it `complete`
means completeness only relative to local remote-tracking refs);
"milestone" block names the true next step, questions — only per §5.7,
verified by manual triage of queue top.

## 11. Slices

- **Slice 0 — advisor.** §2, §3 (without model: prose `@trigger` → `unknown`),
  §4, §5.2–5.3 (as output), §7.1–7.2, timer at level 0, `roadmap.toml` in
  umbrella.
- **Slice 1 — bookkeeping** (spec `2026-09-30-conductor-slice-1-design.md`).
  App (§8), `owner_queue`, `notify_satisfied`, `nudge`, `pr_nudge`,
  `close_shipped` and protocol §5.4, writers §5.5, queue §5.7; from responses
  §5.8 only `close` on `GR-SHIPPED-OPEN` is executed. Boundary —
  comments and issue states. Enabling: shadow, then `enabled_actions` steps
  by owner roadmap edit; acceptance — in sandbox `conductor-sandbox` with profile `acceptance`.
- **Slice 1b** — `todo_hygiene_pr` (branches and PRs, §5.9); before it TODO-only
  consumer has no delivery channel.
- **Slice 2 — request node and answers.** ADR-ECO-012 + `CLAUDE.md` wave, model
  edge, intake §6.3, `answer_fact`, `request_triage` and mechanical part
  §6.2 (depend on ADR-ECO-012 request protocol).
- **Slice 3 — launch.** `launch`, delivery and recovery §5.6, deadlines
  `worker_timeout_min` / `run_timeout_min` with process tree stop
  (bookkeeping check after execution stop continues), model
  budget, `max_open_prs_per_repo`. **Slice entry** — proven by live
  run handoff: PR from App → independent review circuit launch →
  merge / owner decision → conductor sees terminal outcome. Review circuit launch
  mechanism for App PRs is not established today (`review-pr.sh`
  is launched by sessions and runner); until handoff is proven, `launch` is not
  enabled.
- **Slice D (parallel with 1+)** — `publish_snapshot`, dispatcher: first
  read-only snapshot with freshness, `partial` and active writer; buttons —
  after contract stabilization.

Each slice — its own slice-spec/plan pair per `spec-authoring.md`; this spec —
general design that they reference.

Cross-cutting requirement for slice 1–3 specs: **sequence** tests —
subject revision, roadmap/grant and remote state changes between
any two §5.0 protocol steps.

**Requirement for slice 1–3 specs** (outcome of six rounds of local review
of general design, finding trend 17 → 12 → 7 → 4 → 3 → 2, all late — edges
of delivery/request automaton): automata §5.9 and §6.2 specified in slice spec
as **complete transition table** "state × outcome of each step (success, failure,
uncertainty, limit exhaustion)" with negative twin for each row
in tests; no write depending on fulfillment computes it
itself — only via §3.4.

## 12. Code layout

```
devtools/
  conductor.py                 # CLI: status | why | plan | run
  conductor/
    roadmap.py                 # §2
    sources.py                 # §3.1
    graph.py                   # §3.2–3.3, §3.5
    waits.py                   # §3.4
    rank.py                    # §4
    policy.py                  # §2.4, §5.2–5.3
    actions/                   # §5.1, §5.4 — schedulers (slice 1)
    writer.py                  # §5.0, §5.5 — single executor
    gh_write.py                # single mutation adapter
    markers.py                 # §5.10
    opstate.py                 # operational state (I7)
    journal.py                 # journal and call accounting
    host_config.py             # host config: App, profile, shadow
    deliver.py                 # §5.6
    owner.py                   # §5.7–5.8
    requests.py                # §6
    llm.py                     # model edge
    gh_app.py                  # §8
    snapshot.py                # §7.1, §7.4
  contracts/conductor-snapshot/v1/schema.json
  deploy/conductor/            # §7.3
  skills/conductor/SKILL.md
  tests/conductor/…            # §10
```

## 13. Owner decisions (2026-09-29)

1. An orchestrator agent is needed; channels — only existing (PR, issue,
   `todo://`); no new repo; background and schedule, not only manual mode.
2. Priority — from explicit owner roadmap.
3. Two modes: on-demand advisor and autonomous with roadmap specification
   (start/schedule). Three levels designed in, enabled one by one.
4. Approach A: deterministic core, model at edges.
5. Roadmap in umbrella; priority propagation down the graph; weak edges
   do not carry priority; bookkeeping on `partial` prohibited.
6. Waits checked actively each run.
7. Writing account — GitHub App; review and merge — ai-prosto unchanged.
8. "No foreign repo" prohibition — for executor, not for location choice; issue instead of
   executable launch — a defect.
9. Cross-repo requests — only through conductor; routing table — umbrella; intake in
   target repo, "accepted" answer = item in TODO.
10. Interfaces: CLI + skill, dispatcher panel, view in dispatcher VSCode extension,
    MCP.

Decisions rev 2–8, **confirmed by owner 2026-09-29** (with amendments):

- (a) one controlling writer; transfer — by key deletion in App settings,
  editing `writer_host`/`writer_since` and 65 min pause from
  confirmed revocation; autonomy level also re-verified before each write (§5.0);
- (b) **amended:** parked epic — launch only by grant; background
  prerequisite of active focus — automatically with focus `pull_prerequisites`
  and within budget; background without focus link — not launched. First
  version — strict variant (`pull_prerequisites = false` by default);
- (c) **amended:** response `Q-<id>: <option-name>` (number valid);
  free text — suggestion, not grant; author and version check;
- (d) **amended:** `@owner` on owner or repo — first filter;
  foreign ownership — grant; classes "executing accepted decision" (allowed),
  "human decision" (to owner), authority-root (forbidden to circuit);
  words — signal, block reasons collected in metrics;
- (e) editing another's red PR — outside spec; nudge with reason,
  diagnostics and fix suggestion, repeat only without movement;
- (f) conductor does not merge; `launch` — only TODO; end-to-end intake
  check and handoff to review circuit;
- (g) `ask: <repo>` with repo check and link to original question; without
  `ask:` — only addressee suggestion;
- (h) **amended:** declined PR does not create attempt on its own; after merge
  with open item — check (`close-item` / `more-work` / `unknown`);
  grant — for specific next generation; completing interrupted
  granted attempt does not require grant;
- (i) accepting changed request reopens item; "already covered" —
  owner decision.
