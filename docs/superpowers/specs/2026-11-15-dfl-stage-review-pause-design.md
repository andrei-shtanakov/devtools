# dfl: pause to review an artifact after a stage — design

Date: 2026-11-15. Status: awaiting owner approval (discussed 15.11; builder clarifications — §7).
Related: devtools#768 (owner request), #764 / PR #774 (personal path: stages
brief, design, decomposition), #762 (edge-check finding resolution: agent
rewrites node, questions — with options).

## 1. Why

Currently a person sees a stage document either never (personal path: brief → design →
decomposition go without stops until the PR), or already in the stage PR (enterprise: wave
opens a candidate-PR, person approves it). Owner: "a setting is needed where
after each stage the produced artifact is available for review"; "open
the file in an editor and write comments in my own words, for this a file
link with a hint should appear in the terminal"; comments — "in the terminal, like in an
interview"; for enterprise — also, "preferably with a link to the document so you don't
have to go read the PR right away".

## 2. Goals, non-goals, anti-goals

Goals:
- Optional pause after a stage on both paths: the document has already passed
  edge-check, the person opens it via a link, writes comments in the terminal
  in their own words or says "continue".
- Based on comments the agent rewrites the document itself, edge-check runs again,
  the pause repeats — as many rounds as needed, until "continue".
- Setting: which stages have a pause — default in DarkFactory config and
  flag for one run.

Non-goals:
- Manual document editing by the person as the main scenario (possible, but
  the pause doesn't require or assume it).
- Comments in the file itself (comment lines) — rejected by owner.
- Changing stage order, edge-check rules, enterprise human acts
  (wave/PR approval stays as-is).

Anti-goals (failure, even if "it works"):
- Pause turns the process into an exam: requires markup, IDs, answer format.
- A person's comment silently deletes document content.
- Pause is on "by default" and slows down those who didn't ask for it.
- Pause is skipped without a terminal silently (person thought they'd look, but
  the pipeline moved on).

## 3. How it works now (facts)

- Personal path (`lite/personal/flow.py`, PR #774): steps `interview` → `design`
  → `decomposition` → `spec-pr` → `code-run` → `code-pr`; node: author →
  `check_node` (edge-check) → finding resolution `edge_resolve.resolve_scope` up to
  `MAX_ROUNDS`; rewriting — `nodes.revise_node(call, kind, subject,
  current, findings, decisions)`; brief is confirmed in conversation ("Correct?").
- Enterprise (`governance/runner.py`, waves): node authoring at level → commit →
  gate → `_step_edge` → wave candidate-PR → person approval; stop
  `stopped_review` and finding resolution in `lite/dfl.py` (`_resolve_rounds`,
  `edge_resolve.resolve`), `resume` from `stopped_review` resets
  `commit/gate-candidate/edge` (`runner.py:842`), i.e., the rewritten node
  passes gate and edge-check again. Rewriting —
  `RealOps.revise(call, kind, subject, current, findings, decisions)`.
- Guard "rewriting didn't weaken the node" — `lite/node_guard.weakened(before,
  after, removes, downgrades)`.
- DarkFactory config — `governance/df_config.py` (**authority-root**, merged by person).

## 4. Decisions

### 4.1 Where the pause is inserted

Pause — after the stage document has passed edge-check (verdict PASS or
accepted with override per #762) and before the next step:

- Personal path: stages `brief`, `design`, `decomposition`. For `brief` pause — after
  writing `00-brief.md` (brief already confirmed "Correct?"; pause gives the chance to open the
  file itself); for `design`/`decomposition` — after PASS edge-check, before the next
  node / spec-PR.
- Enterprise: stages = bundle nodes `charter`, `requirements`, `behaviour-spec`,
  `design`, `acceptance`, `decomposition`. Pause — after PASS edge-check
  of the wave, **before** opening the candidate-PR: the already-fixed document goes into the PR.
  In a two-node wave (W4: design + acceptance) the pause shows both files
  one at a time.

### 4.2 What the person sees

```
stage "design" is ready and passed verification — review:
  file:///…/workstreams/<ws>/spec/20-design.md
comments in your own words (empty line — submit); "continue" — no comments; /stop — interrupt
>
```

The link — absolute `file://` path (terminals make it clickable), the line
is printed to screen and under `dfl` output interception (like hint `spec-runner
tui`, `auto_tasks.notice`). Input — same as in the interview (`read_answer`):
multi-line answer to empty line; "continue" (and "yes", "ok", "1") — one
line, without empty.

### 4.3 Comment round

1. Comments are written to the run journal (line: stage, text, time).
2. Agent rewrites the document: same call as finding resolution
   (`revise_node` / `RealOps.revise`), where person's comments are passed as
   decisions (`decisions`), no edge-check findings.
3. Weakening guard: if the rewritten document removes or downgrades items
   (ids), `dfl` doesn't accept silently — a question with options for each:
   "delete D-02 (<name>)? 1. yes · 2. no". "No" — document
   is restored, agent gets another attempt with note "don't delete D-02".
4. Edge-check the document again (and resolution of its findings per #762).
5. Pause with link again. Rounds — without limit, until person says
   "continue" (each round — paid calls; their count is printed).

Comments and their result appear in the stage PR description (enterprise: wave candidate-PR;
personal path: spec-PR) — section "Owner's comments".

### 4.4 Enabling

- Default — in DarkFactory config: `[review] pause_after = ["design", …]`
  (stage names from 4.1; empty or no key — no pauses). Requires a field in
  `governance/df_config.py` — **authority-root**, separate small PR merged by person.
- One-run flag: `dfl run --review <stages>` — comma-separated list,
  `all` (all path stages) or `none`; flag is stronger than config. Saved in
  run state at start and doesn't change until end (like `--track`).
- Unknown stage name — failure with a list of valid ones for this path.

### 4.5 Without a terminal and on interruption

- Without a terminal the pause is not skipped: the run stops with status
  "waiting for stage review <stage>" and hint "open <link>; comments —
  `dfl run` in the terminal".
- `/stop`, Ctrl-C, Ctrl-D at a pause — pause, not failure (code 0); next
  `dfl run` shows the same link and hint again; already submitted
  comments are not repeated.

## 5. Constraints

- `governance/df_config.py` — authority-root: field `review.pause_after` —
  separate PR, merged by person; everything else (`lite/`, `governance/runner.py`,
  `governance/run_state.py`, tests) — normal PRs.
- Enterprise behavior without enabled pause — byte-for-byte unchanged.
- Only `test` mode (like all of `dfl`).

## 6. Left for the builder

- Status name for a paused enterprise run stop and how `resume` from it
  repeats edge-check (following the `stopped_review` → reset
  `commit/gate-candidate/edge` pattern).
- Comment journal entry format and section in PR description.
- Exactly how comments are passed to the rewriting prompt (within
  `decisions`).

## 7. Clarifications after builder read (my decisions)

1. **Interactive input — in `dfl`, runner only stops.** The list of stages with
   pause is written to run state by `dfl` at start (`--review` / config).
   A run launched not through `dfl` (`make behaviour-run`) gets an empty
   list — no pauses, behavior unchanged. The runner at an enabled stage after PASS
   edge-check stops with a new status (name — up to builder); the comment
   loop is entirely in `dfl` (following `stopped_review` → `_resolve_rounds`).
2. **Enterprise: document — in the working tree of the wave branch** (link to it).
   The rewritten file gets into the branch through `resume`: reset
   `commit/gate-candidate/edge` — commit, gate and edge-check again;
   `source_sha` of the wave request is taken after the last round.
3. **State:** new run field with empty default, without schema version change
   (like other fields with defaults); old ledgers read as before.
4. **Order:** built after merging PR #774 (personal path); config field
   (authority-root) — separate small PR in parallel; `--review` flag
   works without it.
5. **Stage names in config:** a name unknown to both paths — failure at
   config load; a name foreign to the current path (`brief` on enterprise,
   `charter` on personal) silently has no effect (config is shared). In the flag — failure
   with list of valid ones for the path.
6. **Weakening guard:** nodes with ids (`#### D-NN`, `FR`, `NFR`, BEH, DT…) —
   `node_guard.weakened` after rewriting, deleted/downgraded ids —
   options question before accepting the file. Brief on the personal path is not rewritten
   by the author: a comment on it goes to the interviewer as a correction ("2. fix"),
   the brief is reassembled from JSON and confirmed again; deleted G/FR visible
   at confirmation. Text without ids (paragraphs, sections) is not guarded —
   edit per person's comment.
7. **Interruption mid-round:** comments are written to journal with status
   "not applied"; `dfl run` plays out the round on them (rewrite → check),
   doesn't ask again; applied ones are marked.
8. **Two-node wave (W4):** after editing any node the wave is checked
   entirely (both edges), pause shows both files again.
9. **"Continue":** only a whole line (case-insensitive) — "continue", "yes", "ok",
   "1"; "yes, but …" — a comment.
10. **No round limit:** within a round, edge-check finding resolution is limited
    to `MAX_ROUNDS` (#762); not converged — normal resolution stop.

## 8. My decisions (not discussed — to verify)

- Pause — after edge-check (document already reconciled with basis), not before.
- "Continue" also accepts "yes", "ok", "1".
- Deleting items per comment — only with options confirmation.
- Rounds without limit; number of paid calls is printed.
- Comments — to run journal and to stage PR description.
- Without terminal — stop, not skip.
- Pause after brief on personal path — yes, even though brief was confirmed in conversation
  (gives the chance to open the full file).
