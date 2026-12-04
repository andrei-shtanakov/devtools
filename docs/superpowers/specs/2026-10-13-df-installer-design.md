---
title: The DarkFactory installer `df` — installation by a third party (spec B) — design
status: approved (rev 11 signed by the owner on 04.11 — "подписываю" ("I sign"); the trust-state contract converged in round r6, the spec+plan pair — in pair r4; decisions O1–O14 accepted 04.11)
rev: 11
date: 2026-11-04
owner: andrei-shtanakov
canonical_path: devtools/docs/superpowers/specs/2026-10-13-df-installer-design.md
working_dir: _cowork_output/2026-10-13-df-installer/ (dev-only; review rounds r1–r7)
depends_on: devtools/docs/superpowers/specs/2026-10-12-approval-act-review-design.md (rev 18)
---

# The DarkFactory installer `df` (the command `darkfactory`)

> **rev 1** — the assembly of the owner decisions of 12.10 and of the brainstorm of 13.10 (questions 1–7, sections 1–5 with
> amendments). The revision of spec A rev 16 (the trust root `df-trust`) goes as a pair with this spec;
> spec B refers to it and does not introduce its own interpretation of trust.
>
> **rev 2** (per `review-r1.md`, 12 findings; owner decisions 13.10): in v1 **only public**
> `approval-policy` and `df-trust`, the trust-reader App is **cancelled** (§2.3, §6.1); the trust repo —
> a mandatory PR without a mandatory second approve (§6.2); a public product in the write profile — by
> explicit choice (§6.3). The publisher: routing of PR kinds — candidate/brief, finalize, stop (§5.4),
> run registration (§5.8), reservation of `request_id` (§5.6), the operation `record-violation` and
> protected markers (§5.2, §2.2); distribution of the self-report over contexts (§6.1); the order for
> an existing product with D7 after the barrier (§6.4); a minimal preview in stage 3 (§2.5,
> §6.4); passing `read-token` without argv and the check of the sudo I/O log (§4.4).
>
> **rev 3** (per `review-r2.md`, 8 findings): a normative table of `merge` routes with mutually
> exclusive attributes and two deployments (the fleet before spec B / a `df` installation) (§5.4);
> a single marker store with a source key and a locking scope of the trust root, the epoch number
> is set by the publisher (§5.2, §6.1, §7.5); `TrustRoot` in every evidence (§5.5, §7.1);
> a preview by the change plan before the PR (§7.2); the wording of release revocation for level 2 (§2.4);
> the crash protocol of id reservation (§5.6); privilege drop in `df-run-start` (§5.8).
>
> **rev 4** (per `review-r3.md`: 4 findings — the third round in a row in the class "violation marker"; by
> the class rule **the mechanism is replaced**): a mutable marker file per repo → a **perimeter
> event journal** (append only, durable write, the namespace is the identity of the trust root,
> the epoch is assigned at registration, unfinished registrations block) (§6.1, §5.3, §2.2,
> §7.5); spec A §6.3 is brought to the same semantics.
>
> **rev 5** (per `review-r4.md`: 8 findings inside the event journal — the home-made durable write
> kept growing): the event contract is kept, **the store is a transactional SQLite** instead of JSONL
> (concurrency, integrity, recovery after a crash, idempotency — by the properties of
> transactions); the state machine of an event; the operation that completes `pending` (in rev 6 —
> `perimeter-status`);
> the trust root is fixed in the run and in the request; evidence `pending`; operational limits;
> the scope of propagation in spec A.
>
> **rev 6** (per `review-r5.md`: 8 findings about the details of the store): the mechanism is **narrowed** — the event database
> is opened only by the publisher, consumers ask for the state with the operation `perimeter-status`
> (it also completes `pending`); `synchronous=EXTRA`; a full `integrity_check` with a bounded
> supported volume; `resolve` is an audit mark without effect on blocking; a recovery of
> the database records a conservative event for every root; acceptance rows no. 34/36/37 of spec A
> are split by scope.
>
> **rev 7** (per `review-r6.md`: 3 major + 1 minor): `perimeter-status` is reconciled with the consumer's
> epoch snapshot (the expected SHA of `df-trust`, the response carries the snapshot) and is always recomputed; the full
> admissible surface of a candidate PR includes the edge-check evidence and the downstream closure
> (§5.4); the platform prerequisites of durability go into the stage plan (§6.1).
>
> **rev 7 — SIGNED by the owner on 13.10** (the pair with spec A rev 16 converged in `review-r7.md`: 44/44,
> 0 major). The risk of false messages from the agent is accepted with an exact rationale and a recovery order
> (§7.5). The signature concerns the architecture; for the implementation the gates remain: stage plans,
> independent review, live acceptance. Two minor findings of r7 (the full composition of a PR, a new `request_id` after
> a snapshot change) are put into the text and get separate checks in the stage plans.
>
> **rev 8** (16.10, while drawing up the stage 1 plan; the technical opinion of Codex
> `stage1-decisions-codex-2026-10-16.md`). A measurement of `uv` 0.11.23 showed that the environment stores
> absolute paths: `bin/python` is an absolute link, `pyvenv.cfg home` is an absolute path.
> `--relocatable` concerns only scripts, and after the directory is moved the environment does not start.
> Therefore:
> - the build runs **at the final absolute path** of the release, the staging zone is `/opt/df/staging`
>   (§2.2, §3.2, §3.3);
> - the intake, the check of the link chain relative to the logical final tree and
>   the recovery after a crash inside the intake are defined (§3.3);
> - the probe distinguishes the success of the call from the observability of the authorization; a record with an unestablished
>   freshness of the authorization is not enough for level 2 (§3.6, §2.4);
> - the significant parameters of the harness are only those passed by the trusted adapter, otherwise a schema
>   refusal (§3.6).
>
> **rev 8, after round stage1-r1** (16.10; `stage1-r1-codex.md`, owner decisions
> `stage1-r1-triage-decisions.md`: Р1 conditionally yes, Р2 `darkfactory`, Р3 yes, Р4 yes with an explicit
> narrowing). The mechanisms are replaced, not refined further:
> - the safety of the intake rests on root's final copy. Stopping the builder is reaping; the copy
>   is designed for a live writer: traversal by descriptors, the destination is closed from the moment of
>   creation, the staging digests are removed (§3.3);
> - the crash model "process + OS", the order of the durable write and the transaction "`current` +
>   `install.toml`" through `pending.toml` are defined; the full table of phases; level 1 — only by facts
>   (§3.3, §3.8);
> - the public command is `darkfactory`. Root executes nothing the builder had access to:
>   the administrative Python and the code have their own supply chain (§3.9);
> - trusted paths: owned by root along the whole chain, no write access for group and others, no ACL;
>   the actual access is checked by acceptance (§3.10). The identity of `df-build` is checked by
>   facts (§3.2);
> - the package reconciliation is named honestly — "the metadata agree with the expected composition of the lock". The algorithm
>   of the expected composition is given; wheel hashes are not reconciled, and this is a narrowing of the guarantee only for
>   the unprivileged runtime (§3.5);
> - the inventory of entrypoints (§3.4); the probe isolation is bound to the harness version, and without
>   confirmation the harness is not started (§3.6).
>
> **rev 8, after round stage1-r2** (`stage1-r2-codex.md`: 0 blocker, 7 major, 2 minor):
> - **the source is read by `df-build`, root receives a stream** and opens not a single object of the
>   source. The cleanup of the builder's trees runs as `df-build` with a budget and a quarantine (§3.3);
> - **one normative automaton**: a monotonic mark, mutually exclusive phases, `check()` by
>   the position in the table, a sync at every produced fact. The account is created by
>   intent. `pending.toml` is removed last, after the command and the configuration.
>   Consistent reading — a shared lock and a snapshot (§3.3);
> - `df-run-start` before the privilege drop is executed from the administrative environment (§5.8, §4.1);
> - the composition reconciliation preserves the identity of the source (§3.5);
> - the admission of the probe — by the hash of the executable file and the observed managed context, before
>   any launch (§3.6);
> - the public commands are renamed completely.
>
> **rev 8, after round stage1-r3** (`stage1-r3-codex.md`: 0 blocker, 8 major, 2 minor). The classes
> of the intake and of the automaton were found for the third round in a row, so the mechanisms are replaced and checked
> locally before the next round (`r3-local-check/`):
> - **the stream is read by our own bounded reader** instead of `tarfile`: a deadline on every
>   read, a limit of raw bytes, a pax header up to 64 KiB, the root entry `./`, a closed list
>   of pax keys; the producer is killed and waited for on any outcome. The format is checked against
>   the real bsdtar (§3.3 item 3);
> - **the `df-build` cleaner itself walks one root** within the budget; root performs
>   only three operations on the pinned parent; the quarantine `0711` is repeated (§3.3);
> - **the automaton loop** instead of `check()` by rank: phase → action → the mandatory phase
>   "after"; an action is admitted only in its own phase; observed facts are settled
>   by a sync before use. The last rule was found by the model, not by the review (§3.3);
> - the account: "conformance to the intent" is separate from "readiness";
> - readers — a generation counter without a lock; the entry passes the full snapshot and an explicit mode
>   (§3.3, §3.9);
> - the canonical form of the source by the kinds `git`/root/`registry` (§3.5);
> - the exception of an unobservable managed source — only elements of the pinned argv/env,
>   checked in the actual launch (§3.6).
>
> **rev 8, after round stage1-r4** (`stage1-r4-codex.md`: 0 blocker, 6 major, 1 minor). The model
> of r3 checked a rewritten table, not the normative one. The checking mechanism is replaced and run
> locally before the next round (`r4-local-check/`):
> - **the automaton table is data** (`df/install_table.py`): the spec shows their rendering,
>   the model and the disjointness check read the same data; the soundness of the registered
>   release (`intact`) is a condition of the rows `registered`/`active`/`launched`; the rows before
>   registration require "not `cur`" (§3.3);
> - **primitives hold their own preconditions**: `remove_own_tree` does not require `0700`, a repeated
>   check does not lower the mark; `settle` also settles `admin/` and `accept/` — this
>   was found by the model (§3.3);
> - **the stream is read to EOF**, the producer is ended as the whole session group (§3.3 item 3);
> - **the cleaner opens the root itself**: a separate `chmod` of the root and the immediate form
>   `-exec … \;` — checked against BSD find (§3.3 "Cleanup");
> - **the result of a read is typed**: a stable snapshot or a transitional state; it is
>   received by the command, and `doctor` prints the transitional state (§3.3, §3.9);
> - **there is no separate `--version` launch**: the version is taken from the profile by SHA-256 (§3.6).
>
> **rev 8, after round stage1-r5** (`stage1-r5-codex.md`: 0 blocker, 4 major, 2 minor). The third
> form of the class "settling of facts" — the mechanism is derived from data, not extended with a list
> (`r5-local-check/`):
> - **`settle` is the union of the durability sources of all facts of the table** (the data
>   `FACT_SOURCES` in `df/install_table.py`, the rendering in §3.3); `write_atomic` in the model
>   is split into "visible after `rename`" and "durable after the sync of the parent". The model
>   of r4 did not see these windows; the new one finds both cases of r5 (the registry, the command), the rollback form and
>   the update form where the link `/usr/local/bin/darkfactory` already exists (§3.3 item 1);
> - **the home directory of `df-build` is created whole under a reserved temporary
>   name** and renamed without replacement; a retry recognizes its own temporary name and does not
>   appropriate a foreign directory (§3.3 "Account creation");
> - **the parts of the snapshot are passed by value**: the check of the administrative code gets the registry
>   record, models — the parse of the snapshot text (§3.3 "Consistent reading");
> - **the boundary "root does not open the source" is observed at the OS level** for the whole chain
>   of processes by effective UID; without an observer the guarantee is not confirmed by acceptance
>   (§3.8). The emptiness of the builder's tree for classification is determined by `df-build` (§3.3, fact `R`);
> - **a PAX record** — a positive length within the bounds of the body, mandatory advance (§3.3
>   item 3); the mandatory CLIs of `install.toml` — `git`, `uv`, `tar` (§3.7).
>
> **rev 8, after round stage1-r6** (`stage1-r6-codex.md`: 0 blocker, 2 major, 1 minor). The model
> was stronger than the plan: it settled facts where the sequences of the plan did not
> require it (`r6-local-check/`):
> - **settling at lock acquisition** — `settle_on_acquire`: the writer, right after
>   `flock`, before the snapshot, `recover_pending` and account creation, settles the sources of all facts
>   of the table and of the account. The decisions "already done / keep / roll back" outside `drive` use
>   only settled facts (§3.3 "Synchronization", item 1). The model settles only where
>   the plan settles, and the check reconciles each of its settling places with the text of the plan;
> - **the user and group record is a set of attributes** that are written by separate
>   OS commands. A retry at `creating` writes the missing attributes of a record
>   that was absent when the intent was written; an attribute with a different value is a refusal (§3.3
>   "Account creation"). The atomicity boundary of the OS commands is named;
> - **the syntactic state of PAX** — separate from the applied values: a repeat of
>   an ignored key and a second `x` in a row are rejected (§3.3 item 3).
>
> **rev 8, after round stage1-r7** (`stage1-r7-codex.md`: 0 blocker, 1 major, 2 minor). The second
> form of the class "the model is stronger than the plan": the syncs inside the primitives of the model were not
> part of the plan's contracts (`remove_own_tree`), and the reconciliation of r6 did not see them (`r7-local-check/`):
> - **the durability protocols of the primitives are data** (`PROTOCOLS`): the model executes only
>   them, the spec shows their rendering, the plan's test reconciles the `fsutil` events with them. Every
>   sync of every protocol is checked by a twin (§3.3 "Primitive protocols");
> - **`init` with `pending.toml`** is admissible only without `install.toml` — the continuation or rollback
>   of an interrupted first installation (§3.3 "Unfinished installation").
>
> **rev 8, after round stage1-r8** (`stage1-r8-codex.md`: 0 blocker, 2 major). The third form of
> "the model is stronger than the plan" — in composition: the rollback removed staging differently from `verify`, and the model
> executed its own chain with settling and with skipping of what is absent (`r8-local-check/`):
> - **the routes of actions and of rollback are data** (`ROUTES`): steps in order with a condition before
>   each; the condition is a fact read by `lstat` through the descriptor of the root-owned parent, false —
>   the step is skipped, while the primitive itself rejects an absent object. The model executes only
>   routes, the spec is their rendering, the plan's test reconciles the real sequence
>   of calls with them. Twins remove every condition and every sync (§3.3 "Routes");
> - **`prepare_dir` hands the directory over by descriptor**: the descriptor is taken while the directory is root's and
>   empty; `fchown` through it is the moment of the transfer; after it root only does `fsync` and `close` of this
>   descriptor, the path is not opened (§3.3 "Primitive protocols", §3.8).
>
> **rev 8, after round stage1-r9** (`stage1-r9-codex.md`: 0 blocker, 1 major). The fourth form
> of the same class — inside a route leaf: `transfer_check` itself removed `build_home/tmp` and
> `cache` (a retry of `verify` after an interrupted cleanup refused on the absent directory), and
> `install_admin` itself installed Python, removed `admin/<id>` and wrote the mark. The mechanism
> (`r9-local-check/`):
> - **every leaf has a kind and a full set of effects** (`CALLS`): a protocol, a check (changes
>   nothing), a process (only the processes of `df-build`) or a run as `df-build` (changes
>   only the named objects of `df-build`). A leaf contains no other leaves; everything that changes
>   state is a protocol step or a route step (§3.3 "Route leaves");
> - **an absent object** is a success only for the primitives from `ABSENT_OK`
>   (`cleanup_tree`, `cleanup_build_home`); absence inside `build_home` is determined by
>   `df-build`, not by root;
> - **the administrative Python** is a separate leaf of the route `admin` with its own protocol
>   (`.staging`, `sync_tree`, `rename`); its directory is a source of the facts `A` and `intact`
>   (§3.9);
> - every route condition reads only settled directories (`GUARD_SOURCES`).
>
> **rev 8, after round stage1-r10** (`stage1-r10-codex.md`: 0 blocker, 2 major, 1 minor).
> The reconciliation of r9 compared sets of names and lost the order, the targets and the multiplicity of calls: the copy
> was synced both by the receiver and by `accept_copy`; the ending of the producer covertly invoked
> process reaping; the second removal of `cleanup` disappeared from the plan's action table. The mechanism
> (`r10-local-check/`):
> - **the effects of a leaf are a sequence** (§3.3 "Route leaves"): every leaf,
>   wrapper and helper function of the plan has a line "Effects:"; its expansion equals the steps
>   of the protocol or of the kind — order, multiplicity, objects; every sync has one
>   owner. The ending of the producer is a declared step of the protocol `accept_copy`;
> - the plan's action table is a rendering of the full expansion of the routes with conditions and
>   objects, repeats are not collapsed;
> - **the readiness of the administrative environment is one predicate** for `A` and `intact`: the code with
>   the required digest and the Python of the profile; only the authority of the digest differs (§3.3 "Facts",
>   §3.9). The durability of the Python content is not a fact: it is ensured by the protocol;
> - `.staging` after the Python installation is removed by the next step of the route `admin`.
>
> **rev 8, after round stage1-r11** (`stage1-r11-codex.md`: 0 blocker, 1 major, 3 minor).
> One sequence of effects did not describe the outcomes of the cleanup of the builder's tree: the removal
> of a link returned without settling, the quarantine settled two directories, and the reconciliation
> excluded this. The mechanism (`r11-local-check/`):
> - **protocol variants**: for a primitive with different outcomes (`cleanup_tree`: tree,
>   link, quarantine, no object, refusal) every variant has its own exact steps; the model
>   executed one, and the equality of the rest was derived from the form of the steps (r12 replaced this with
>   the execution of every variant); a sync cannot be excluded from the reconciliation;
> - the operations of protocol steps are one list, syncs are selected only by it;
> - **the version of the administrative Python is stored next to `admin_digest`** — in the mark
>   `admin` and in the `releases.toml` record — and is passed into the readiness predicate from the same
>   source (§3.3 "Facts", §3.7, §3.9);
> - the final check of the model does not depend on fact switches;
> - a partial copy after an intake refusal stays until the next route — in all
>   places of the spec and the plan (a check by concept, not by phrase).
>
> **rev 8, after round stage1-r12** (`stage1-r12-codex.md`: 0 blocker, 1 major, 2 minor).
> In `seal` a retry skipped the creation of the container without a separate variant; the variant `failed`
> of the cleanup promised "no changes", although the cleaner could already have changed the tree; the equality
> of variants was derived from the form of the steps, which loses the order of a change relative to
> the settlings. The mechanism (`r12-local-check/`):
> - **a condition selects the variant** (`VARIANT_WHEN`), and **the model executes every variant**
>   (the outcome of the cleaner is a branching), except those named with a reason (`NOT_MODELED`); the run
>   checks that it executed all the rest. A step is not skipped by a condition — `seal` has
>   the variants `new` and `reuse` (§3.3 "Primitive protocols");
> - **the observation boundary of the cleaner**: root's changes and settlings and the runs as
>   `df-build`; the run of the cleaner is a step of every variant that performs it;
> - the model checks the postcondition of every protocol call — its own change is settled before
>   the return — and the loss of the tree from the parent and from the quarantine at the same time;
> - **the quarantine is settled first in `settle`**: found by the model — a process interrupted
>   between the move into the quarantine and its settling left both directories unsettled, and
>   `settle` settled the parent before the quarantine (§3.3 item 1, "Cleanup");
> - the depth of the twin "Python in `A`/`intact`" is named and reconciled with the text.
>
> **rev 8, after round stage1-r13** (`stage1-r13-codex.md`: 0 blocker, 0 major, 3 minor).
> The mechanism (`r13-local-check/`):
> - the outcome "the cleanup failed" is defined once — a cleaner command did not finish in time
>   or returned a nonzero code, or `rmdir` returned `ENOTEMPTY` — and enters the conditions of
>   the quarantine and of `failed` (§3.3 "Primitive protocols"); the choice of the variant is a function of data;
> - the model decides about the loss of a tree by its identity, not by a field: a second tree at the
>   same path does not hide the loss of the first;
> - the cases of the sync twins (with the parent) and the needed ones among them are data shared by
>   the model and the plan.
>
> **rev 8, after round stage1-r14** (`stage1-r14-codex.md`: 0 blocker, 0 major, 2 minor —
> both in the checking mechanisms). The mechanism (`r14-local-check/`):
> - the tree number in the model is one life: a new tree gets a number that is present in
>   no possible past or present state, and the history of numbers that cannot
>   come back is dropped; a new unsettled tree does not inherit "was settled";
> - the test of the cleanup variant selection computes the expectation from the selection function in the test code itself,
>   and the check parses this code, not the explanation.
>
> **rev 8, after round stage1-r15** (`stage1-r15-codex.md`: 0 blocker, 0 major, 1 minor —
> in the checking mechanism). The mechanism (`r15-local-check/`): the test of the cleanup variant selection
> is reconciled as a whole with the only admissible syntactic structure (the decorator,
> the parameters, every statement to the end of the body), not by the presence of separate fragments;
> a substitution of the expectation after a correct computation and a constant in the comparison of the outcome are rejected.
>
> **rev 8, after round stage1-r16** (`stage1-r16-codex.md`: 0 blocker, 0 major, 1 minor —
> in the checking mechanism). The mechanism (`r16-local-check/`): the selection test is found by
> the Python parser, not by features of lines: the Python block of the plan where it is named is parsed
> as a whole, there must be exactly one definition of the test, and only then is it reconciled with
> the admissible structure.
>
> **rev 8, after round stage1-r17** (`stage1-r17-codex.md`: 0 blocker, 0 major, 1 minor —
> in the checking mechanism). The mechanism (`r17-local-check/`): the selection test is the whole content
> of its own labelled block of the plan (`python selection-test`), reconciled with the reference as a module
> as a whole; every Python block of the plan is parsed; no other block names the test,
> binds names that the test reads, or uses reflective reassignment.
>
> **rev 8, after round stage1-r18** (`stage1-r18-codex.md`: 0 blocker, 0 major, 2 minor —
> in the checking mechanism). The mechanism (`r18-local-check/`): name bindings are read from
> the compiler's symbol table, not from a list of node kinds; outside the test block its names
> are used only under the permitted contract (data — in no way, the function — only by a call,
> `pytest` — only by a call along a chain of attributes).
>
> **rev 9** (26.10, the stage 2a plan `2026-10-26-df-installer-stage2a.md`; owner decisions
> 26.10). Stage 2 is split into **2a** and **2b** (§2.5, §10): `merge` requires `act_premerge`
> of part B, and part B waits for M0 of steward. 2a — the roles, sudoers, the launchers, `df-run-start`,
> the whole publisher without merge execution (`merge` routes the kind and answers
> `refused: precheck_unavailable`); 2b — the live merge rows of §4.5, the candidate surface D16,
> the kind stop. The publisher and `df-run-start` are executed from the administrative environment (§4.1, §5.7):
> the App key is held by a process to which `df-build` supplied no code; the JWT signature — by
> the approved `openssl` (§3.7). The perimeter in 2a is without a `df-trust` binding: no
> `trust.toml` — `unavailable: no_binding` (§6.1). The stand of the live rows of 2a is a private repo
> of the owner, the App of the spike, the PAT of the machine user for the stand, the secrets in an environment with the owner's
> approval (the plan, "Decisions" item 2).
>
> **rev 9, rounds stage2a-r1…r5** (the local Codex loop 26.10; r1 — 12 major, r2 — 8, r3 — 4,
> r4 — 3, r5 — converged, 1 minor fixed without a repeat). Into the spec from the rounds: the schema of the publisher's
> response `df/publisher-response/v1` and `unavailable` as a perimeter state (§5.5);
> the preparation before the release code and the human entry points `darkfactory launch|run` (§4.2, §5.8);
> `SUDO_UID` in the table of §4.5; SQLite power loss is outside v1 — **owner decision 26.10**
> (§0, §6.1). The rest is in the stage 2a plan.
>
> **rev 10** (03.11, the stage 2b plan `2026-11-03-df-installer-stage2b.md`; owner decisions
> 03.11). The pre-check of `merge` is executed by a separate OS role **`df-precheck`** without the App key:
> the administrative tree (§3.9) is extended with the `governance/` modules of the pre-check and
> the directory `site/` with pure Python (steward, pyyaml; without native extensions), the holder
> of the key stays on stdlib (§4.1). The verdict is bound to the request; the publisher itself holds its own
> restrictions; the boundary — the isolation protects the publisher's secrets, but not the correctness of the verdict
> of a compromised pre-check (§5.4). The kind stop — the template `APPROVAL_STOP_TEMPLATE`
> of the contract `approval-branches`; the publisher's merge method — `squash`; a brief before part C —
> a refusal (§5.4). **In 2b only the kind stop is executed**: the pre-checks of candidate and finalize
> require the `df-trust` binding, the epoch source and the credentials context — they move to
> stage 3 together with them (round stage2b-r1; accepted by the owner 03.11, as were option B and the reconciliation prerequisite). The phases of the operation `merge` and
> the recovery by them (§5.6). The live acceptance of 2b — the route stop; candidate/finalize are not
> implemented in 2b (§10).
>
> **rev 11** (04.11, the preparation of stage 3: the reconciliation with what was built in 2a/2b, the Codex rounds on access to
> trust; **signed by the owner 04.11**). The reconciliation R1–R23 and the scheme of access to trust:
> - **stage 3 is split into 3a and 3b** (§2.5, §10): 3a — the trust plane (`setup-trust`,
>   the binding, the epoch source, the live perimeter) and the candidate/finalize pre-check; 3b —
>   product onboarding; the spike of the fork profile — before the 3b plan (§6.3);
> - **spec A rev 18** instead of rev 16 (§12): the history token (C-1) and the default branch of the policy
>   source (C-2) — what this changes for spec B is said in §12;
> - **access to trust is one scheme** (§6.1): the epoch log and the history are understood only by
>   `governance/act_trust` in `df-precheck` (the new operation of protocol v2 `op: trust`) or in
>   the human's process; the publisher and root — only stdlib JSON/TOML, and they reconcile the response themselves; there is no second
>   parser of `epochs.yaml`; the new administrative operation of the publisher `trust-status`
>   (§5.2); a durable accepted head of the root, every observed head is a transition from it,
>   a finding is registered before the acceptance (write-ahead) (§6.1;
>   review S3-B11 N1/N2); re-checks R2/R3: the trust state is held only by the publisher
>   (`trust_heads`, `trust_observations`, events), the verifier is stateless, one invariant I
>   ("an unfinished observation or a blocking event is not `clear` on any route"),
>   the registration of findings is independent of the CAS of the head advance, the history — by SHA, the settings — as of
>   the moment of the observation ("Boundary"), `source.env` → the cold path, the identity of the root at
>   `--rebind`; re-check R4: meta-invariant K (what is not exactly reproducible is a conservative
>   event; reproducible ⇔ all immutable inputs of the route are pinned, for `merge` — also the head of
>   `approval-policy`, pinned by the publisher before the call; R5: one identity of the full
>   context `ctx_id` at creation, deduplication, retry, reconciliation and registration, the admissible
>   findings by the source route, the chain of coordinates P from the identifier, the range
>   descriptor, the mandatory verdict envelope within the budget), the attribute `restored`, the final merge admission by one transaction of the publisher,
>   the rule of the registration epoch, the verdict budget, the general boundary rule about provenance;
> - **the history token** — the shared `gh` profile `/etc/df/history-gh` (`root:df-history`, `0750`),
>   the group `df-history` = the publisher, the verifier, the operator; each gets the token itself through
>   a local `gh auth token` (§4.1, §6.1); **the launch contract of `gh` and `git`** — approved
>   paths, an allowlist of the environment, a separate `HOME` of the call (§3.10; the measurement — draft
>   devtools#693);
> - the list of the pre-check tree is data inside `df/`, a completeness check before import, the update
>   path of a 2b installation (§3.9);
> - processes of the human without root can import `site/` (§3.9); the operator row — two
>   separate results (§4.5); `not_verified` with an exception named by the owner (§10);
>   level 3 is not reached in v1 by the stage acceptance (§2.5);
> - §2.1 and §2.2 know `df-precheck`; §5.4 — the source of the surface D16, the merger, the `admin_digest`
>   of the verdict, the residual window of the base tip; §8 — the side effects of the probes.
> Decisions O1–O14 — **accepted by the owner 04.11** ("Owner decisions" at the end of §10; O8/O9 — in
> the scope named there). Pasted review text is not the owner's approval. The revision is signed
> by the owner 04.11 after the convergence of the trust-state contract (r6) and of the spec+plan pair (pair r4).

## 0. Essence

A third party with their own accounts and their own `approval-policy` installs only the DarkFactory
repos and onboards their products so that the approval loop of spec A works honestly for them: a human
approves with an approve review, agents cannot change the policy and the trust root, review and merge
are performed as a GitHub App through a trusted publisher, and a model with tools holds neither
human credentials nor the App key.

**A single result contract.** The installer is responsible for the consistency of four things:
the installed environment, the roles and their isolation, the policy source and the trust root, the protection of every
onboarded product. The state is expressed by readiness levels **per product** (§2.4); "ready"
is never issued for parts of this whole.

**What the spec does not promise.**
- Prevention of an arbitrary call by an agent to the model provider or to the GitHub API bypassing
  the regular route: the guarantees are formulated for the regular launcher (§4, §5.7).
- Detection of a hidden administrative change of the protection by a human administrator (the prerequisite
  of the human perimeter of spec A §6.1).
- Good faith of the installed dependencies: the build isolation protects credentials, not
  the content of the code (§3.2). The content of the installed packages is not reconciled against wheel hashes in v1
  (§3.5); root does not execute the release code (§3.9).
- Resilience of the installation to power loss: the write order is designed but not tested
  (§3.3). The same for the SQLite perimeter journal (rev 9, owner decision 26.10): the pragmas
  are chosen by the SQLite documentation, the effectiveness of the pragmas and the recovery after a process
  crash are checked, power loss is not tested (§6.1).
- GitHub organizations, a container profile of the roles — are not supported until a separate acceptance (§11).

## 1. Basis and owner decisions

- **12.10:** the utility `df` lives in devtools (`init`, `install`, `doctor`, `models`, `setup-repo`,
  `setup-agent` and further by stages; the public command is `darkfactory`, rev 8, §3.9); the set of repos and the pins — only the umbrella manifest, installation
  profiles; the base set — devtools, discovery, discovery-toolkit, disputatio, steward,
  spec-runner; impresario — a profile; the platforms — macOS arm64 and Ubuntu LTS x86_64. The roles —
  **option B**: machine user = the PR author, GitHub App = the reviewer and merger, the human — a separate
  loop; options A and C are explicit modes. Independence of authority — a separate OS context
  (a requirement, proved by acceptance, not assumed). The App check — JWT/installation, not
  `gh api user`. `setup-repo plan → apply` by a human. Models are fixed at the start of a run;
  a change at `resume` is an event. Acceptance: CI versus live; without credentials — `not_verified`.
  **27.10 (owner):** v1 requires the classic sudo 1.9 (sudo.ws); sudo-rs (measured: the CI
  runner Ubuntu 26.04) is rejected with an instruction to switch the sudo alternative to sudo.ws.
- **Spike 12.10** (`df-roles-probe`): an App approve is counted by the ruleset, the App merges,
  `merged_by` Bot → `classify_actor = agent`; the refusal on the human path — CODEOWNERS by paths +
  `require_code_owner_review`; the App installation token lives for an hour.
- **13.10 (this brainstorm):** one spec with four stages (§2.5); the roles — three technical
  users plus the builder (§4); the publisher — a fixed sudoers command (§5); the fork profile for
  public personal products after the spike, private ones — write with detection (§6.3); the trust
  root — a separate repo `df-trust` (spec A rev 16); the layout `/opt/df` + `/etc/df` +
  `/var/lib/df` (§3); models — the choice is the human's, authorization per role (§3.6).

## 2. Architecture

### 2.1. Execution contexts

| Context | What it can do | What it does not have |
|---|---|---|
| **Human** (an ordinary OS user) | personal GitHub; `sudo` for the administrative steps of `df`; the approve review (the act); `apply` of plans; edits of `approval-policy` and `df-trust` | — |
| **`df-build`** | network, its own temporary directory; the build of the release | credentials of GitHub, keys, models; access to the role directories; `sudo` |
| **`df-exec`** | working checkouts of the products; the machine user token; access to the execution models; the `merge` request to the publisher; the launch of a review through `df-review-run` | the App key, the human's credentials, the `df-review` directory; write access to `/opt/df`, `/etc/df` |
| **`df-review`** | an isolated copy of the reviewed content; access to the review models; the requests `publish-review`, `read-token` | the App key, the machine user token, the human's credentials; write access to `/opt/df`, `/etc/df` |
| **`df-publisher`** | the App key of the product; publication of a review, merge, issue of narrowed tokens, recording of violation markers; the perimeter journal; the call of `df-precheck` by a fixed command (rev 10); the history token (the group `df-history`, rev 11) | models; the launch of product code; arbitrary commands and arbitrary requests to the GitHub API; the code of `governance/` and `site/` (§3.9) |
| **`df-precheck`** (rev 10) | the administrative tree with `governance/` and `site/`: the checks of the merge kinds and the check of the trust snapshot (§5.4, §6.1); a narrowed read token of the product for one call — from the publisher; the history token (the group `df-history`, rev 11) | the App key, the machine user token, the perimeter journal and the publisher's files; sudoers rules of its own; write tokens |

The business roles of spec A do not change: the PR author is the machine user, the reviewer and merger is the App of the product.
Technically the role "reviewer/merger" is split into the untrusted processing of content (`df-review`,
a model with tools) and the execution of permitted GitHub operations (`df-publisher`): a file with the mode
`0600` protects from **other users**, not from an untrusted process of the same user,
so the model and the App key cannot belong to one user.

### 2.2. Stores

| Path | Owner, mode | Content |
|---|---|---|
| `/opt/df/releases/<id>/` | root, read only | the immutable release: pinned checkouts of the tools, the managed Python, the environments, `libexec/` (§3) |
| `/opt/df/current` | root | the link to the active release; resolved **once per operation** (§3.5) |
| `/opt/df/staging/` | root, `0711` | the intake zone (§3.3): `staging/<id>/` root `0711`, inside it the builder's `tree`; `.quarantine/` (root, `0711`) — the remains of a failed cleanup, retried by every installation; the same FS as `releases/` |
| `/opt/df/admin/<id>/` | root, read only | the administrative code of `df` of the release `<id>` — from root's trusted checkout, not from the builder's tree (§3.9) |
| `/opt/df/admin-python/` | root, read only | the administrative Python (§3.9); `df-build` never has write access to it |
| `/opt/df/bin/darkfactory` | root, `0755` | the administrative command (§3.9); `/usr/local/bin/darkfactory` is a link to it |
| `/etc/df/` | root | the configuration of the installation: `install.toml`, `trust.toml`, `products.toml`, `publisher.toml`, `models.toml` (§3.7) |
| `/etc/df/secrets/` | `df-publisher`, `0400` per file, the directory `0700` | the App key of the product |
| `/var/lib/df/perimeter/events.sqlite` | `df-publisher`, `0700` directory | the perimeter event journal (spec A §6.3, §6.1 of this spec): a transactional SQLite; **opened only by the publisher** (`record-violation`, `perimeter-status`, the human `inspect`/`resolve` through `sudo -u df-publisher`); consumers do not read the database |
| `/var/lib/df/runs/` | root (writes), readable by the publisher | the run registry: `run_id` → release, sender, time (§5.8) |
| `/var/lib/df/install/` | root | the journal, the writers' lock, the generation counter `generation`, the unfinished installation `pending.toml`, the service accounts `accounts.toml`, the intake marks (§3.2, §3.3) |
| `/var/lib/df/publisher/` | `df-publisher`, `0700` | the publisher's request journal, intents, reconciliation results (§5.6) |
| `/var/lib/df/doctor/` | root | the results of the model probes and of the checks on behalf of the roles (§3.6, §8) |
| `/var/lib/df/evidence/` | root | the evidence of the perimeter (§6.2), of the end-to-end acceptance (§7.1), of the `apply` plans (§6.4) |
| `~df-exec/`, `~df-review/` | its own role, `0700` | working data, model authorization, the machine user token (only `df-exec`) |
| `~df-precheck/` | `df-precheck`, `0700` | temporary snapshots of the history, `precheck.lock`; there is **no** durable trust state (rev 11, §6.1) |
| `/etc/df/history-gh/` | root, the group `df-history`, `0750`; files `0640` | the `gh` profile of the history token (spec A rev 18); written only by root (`setup-trust`, §6.2); the path is named by `trust.toml` (`history_gh_config_dir`) (rev 11) |
| (the trust state) | in `events.sqlite` (the tables `trust_heads`, `trust_observations`, §6.1) | the accepted heads and the observations of the roots — the only durable trust state, the owner is the publisher (rev 11) |

### 2.3. The user's external repositories

| Repo | Content | Who writes |
|---|---|---|
| `approval-policy` (**public** in v1) | `policy/approvers.env`, `policy/actors.yaml`, `policy/modes.yaml` — one set under one `activation_commit` (spec A §6) | only a human's PR |
| `df-trust` (**public** in v1) | `source.env` (the address and the branch of the source, `bootstrap_activation`, `POLICY_ADMINS`), `epochs.yaml` (the epoch log) — spec A rev 16 §6.1, §6.3 | only a human's PR |
| the product `<owner>/<repo>` | the product code, briefs, bundles | the machine user (by the profile §6.3), the App of the product (review, merge), the human |
| the fork of the product at the machine user | the branches of candidates and briefs | the machine user (only the fork profile) |

Neither the machine user nor the App of the product has write access or bypass in `approval-policy` and `df-trust`.
The perimeters of the two trust repos are independent: a compromise of the policy source does not give the right
to rewrite the recovery log.

**Publicity of the trust sources (v1).** Both trust repos are public: consumers read them without
credentials, and the self-report of the machine user on a public repo can return the field `permissions`
(confirmed by the spike §6.3 for every supported token type). Private trust
sources are an **unsupported profile** until a separate project; the former support through the reader App
is cancelled (spec A rev 16 §6.2). Publicity discloses not only logins: `modes.yaml` can
disclose the names of private products, the log — the history of incidents. The installer **shows
the content to be published in advance** and does not itself open existing private sources.

### 2.4. Readiness levels

Readiness is defined **for a product**; only level 1 is common to the installation.

| Level | Condition (each requires the previous ones) |
|---|---|
| 1. **Environment** | the release is built, verified and active; the execution chain is immutable (§3.4); `/etc/df` is parsed by the schemas |
| 2. **Roles** (for product P) | the users exist; the actual GitHub identities and their authority correspond to the profile of P; the publisher responds and rejects foreign operations; a **regular** launch and `resume` of a run on
a revoked release are stopped, and a request with a registered revoked pin is rejected
(the substitution of a foreign permitted `run_id` by a process of the same UID is the limit of the guarantee of §5.8,
checked separately); the isolation boundary is confirmed by checks **on behalf of the roles** (§4.5); for the model roles of P there is a current probe (§3.6) — without it "model access not confirmed"; a successful probe with an unestablished freshness of the authorization is not considered current |
| 3. **Product onboarded** | the `df-trust` binding is read, the log is valid; the evidence of the full perimeter check (§6.2) exists, all mandatory current checks of spec A completed successfully, the permitted unverified prerequisites are listed; the aggregate effective protection of the product matches the plan; the record `ACT_MODE[P]` exists, the transition of an existing product passed the migration barrier; the protection profile is known; the agent rights correspond to the profile and were granted after the protection |
| 4. **Ready** | the end-to-end acceptance (§7.1) on P is passed with the current release, the versions of the publisher and of the pre-check and the significant configuration of P; all mandatory scenarios — `pass` |

**The protection profile is shown separately from readiness:**
`ready; profile: write; a direct merge by the executor is only detected` — admissible for
a private product. The word "ready" does not mean prevention of a bypass in all profiles.

**Development modes** (one OS account for the roles, tools from working checkouts, a trust
binding not by root) are named explicitly; there is no level "ready" in them.

**Levels 3 and 4 in v1** (rev 11). Level 2 is not reached in v1: the harnesses of the model roles are not
supported (§3.6 "State of v1", owner decision 24.10), so levels
3 and 4 are not reached either. The acceptance of stages 3a/3b is the table of rows of §10, not the reaching of a level (as the acceptance of 2a is
§4.5, not level 2); `doctor --product` shows the checks of level 3 separately, with the status
of each.

**Readiness is not indefinite.** The human check at installation is supplemented by the current
checks of spec A before every decision; `doctor` does not replace them. An unavailable mandatory fact
does not keep the green status: "data unavailable", not "ready".

### 2.5. Stages

| Stage | Content | Level | External dependencies |
|---|---|---|---|
| 1. Configuration and installation | `init`, the manifest profile, the pins, the build of the release, the environments, the models (`models list/set`, probes), the diagnostics of the installation | 1 | — |
| 2a. Roles and isolation | the users, the machine user, the App, credentials, the launchers, `df-run-start`, `df-publisher` without merge execution (`merge` — routing of the kind and `refused: precheck_unavailable`), the perimeter journal without a binding, boundary checks | 2 (except merge) | — |
| 2b. Publisher merge | the role `df-precheck` (rev 10), the execution of `merge` of the kind stop: the pre-check, the attestation, the phases and the reconciliation of the merge; the live merge rows of §4.5 on the route stop; candidate and finalize — a refusal until stage 3 | 2 | **part B** of devtools (Task 15) → the release of **M0** of steward (steward#211) |
| 3a. Trust and pre-check (rev 11) | `darkfactory setup-trust` (the bootstrap of the trust repos, the display of what is published, the perimeter check by a human, the binding, `--rebind`, the profile of the history token); the check of the trust snapshot in `df-precheck` and the publisher's epoch source, the live `perimeter-status`, `trust-status`; the App installations on the trust sources; the launch contract of `gh`/`git`; the pre-check of `merge` of the kinds candidate (`act_premerge`, the surface D16 by the full composition of the PR) and finalize (the delivery decision) — protocol v2; the list of the tree and the update path of 2b (§3.9) | the rows of §10 (level 3 is not reached in v1, §2.4) | **M0** of steward is released (v0.2.0, `68f46a9`, steward#211 closed 31.10); **part B** is complete (devtools#675, `1cab98e`); spec A rev 18 |
| 3b. Product onboarding (rev 11) | `setup-repo plan/apply`, the record of `products.toml`, the ruleset and CODEOWNERS, `ACT_MODE`, the **minimal preview of a policy change** (§7.2: the snapshot, the set of products, the classes, the completeness) with its acceptance, the protection profile, then the rights of the agents; the live check of the finalize/stop attestations under D7 | the rows of §10 | 3a; the **spike of the fork profile** (§6.3, before the 3b plan) |
| 4. Readiness and maintenance | the table of the pipelines `df-launch run`/`df-review-run` (rev 11: before stage 4 `run` refuses with "pipeline — stage 4"), the end-to-end acceptance, the development of the preview (maintenance), `update`, `close-epoch`, markers, the diagnostics of mismatches | 4 | the release of **M2** of discovery (discovery#66) and **part C** of devtools |

Stage N+1 depends on stage N. Every stage has its own implementation plan and its own acceptance.
**Stage 3 does not give a working pipeline under `df`** (rev 11): the candidate PRs of the stand are seeded
by a technical PR, `df-launch run` refuses until stage 4. The early
stages are implemented before the release of M0/M2 but are designed for the interfaces of the late ones: the schemas of `/etc/df`,
the publisher's protocol and the evidence format are given in this spec in full.

## 3. Stage 1 — configuration and installation

### 3.1. Profile and pins

- The source of the set is a **commit of the umbrella manifest** (`ai-orchestrators-workspace/workspace-manifest.toml`),
  chosen by the human in `darkfactory init` and written to `/etc/df/install.toml` (`manifest_repo`,
  `manifest_sha`, `profile`).
- The profiles: `core` — devtools, discovery, discovery-toolkit, disputatio, steward, spec-runner;
  `impresario` — `core` + impresario. A profile is a section of the manifest (an extension of the manifest schema is
  a separate PR into the umbrella).
- Checkouts are **strictly by SHA** from the manifest. A tag and a branch are not accepted as a pin; a manifest record without
  a SHA is a refusal of the installation.

### 3.2. Build as `df-build`

**The user `df-build`** is created by the first administrative step of `darkfactory init`: without
`sudo`, without
credentials, without access to `~df-exec`, `~df-review`, `/etc/df/secrets`. The build executes foreign code
(sdist, build hooks), so it runs only as this user; a build as `df-exec` would give the dependencies access
to the machine user token.

**The identity of `df-build` is checked by facts, not by name** (rev 8). The installer creates
the user itself and records it in `/var/lib/df/install/accounts.toml` (name, UID, GID).
Before every build — before the first process as `df-build` — the following is checked:
- the UID matches the recorded one, is not 0 and does not belong to another name;
- the primary group is `df-build`'s own group with the recorded GID;
- there is no membership in administrative groups (GID 0, `admin`, `wheel`, `sudo`, `adm`);
- `sudo -l -U df-build` gives not a single rule. An error of this check is a refusal, not "no
  rights";
- the home directory belongs to `df-build` and has `0700`, the shell forbids login.

A user named `df-build` that is not in `accounts.toml` is **not appropriated** by the installer:
a refusal with an instruction (remove or rename). Any mismatch is a refusal.

**The build location is the final absolute path of the release** `/opt/df/releases/<id>` (rev 8).
`uv` environments store absolute paths: the link `bin/python` and `home` in `pyvenv.cfg`. Therefore
a tree built in another directory does not execute after a move. The directory `<id>` is created by root
and for the time of the build is given into the ownership of `df-build`. The parents `releases/` and `staging/` belong to
root, and the builder writes only into its own directory. The identity of `df-build` at creation is recorded
by intent (§3.3). An unregistered tree (§3.5, `releases.toml`)
is not activated, and trusted commands load nothing from it. Temporary working files
(clones, archives, the copy of the sources for the build, the `uv` cache) live in the home directory of `df-build`, outside
the release.

The build steps (as `df-build`):
1. Cloning by SHA into a temporary directory; the check that `HEAD` = the SHA of the manifest; the shipped
   copy of the sources is extracted into the release, the build runs from a separate copy (the artifacts of the build backend
   do not get into the shipped tree).
2. The managed Python: `uv python install` with the installation directory **inside** the release (the variable
   of the `uv` installation location is set explicitly); then, before the environments, — the removal of Tcl/Tk by the measured
   list (§3.4, "Python without Tcl/Tk").
3. The environments: `uv sync --locked --no-editable` with explicitly listed dependency groups for
   every tool. `--locked` refuses on a mismatch between the lock file and the project
   (`--frozen` does not check this).

   *The `uv` settings of the project* (owner decision 22.10, stage 1 Task 7a). In v1 the build runs with
   `UV_NO_CONFIG=1`, but it does not silently lose a significant setting. For the pinned version of `uv`
   an **allowing** list of `[tool.uv]` keys is given that describe the project and survive
   `UV_NO_CONFIG=1`; for `uv` 0.11.23 these are `package`, `default-groups`, `sources`, `index`,
   `dev-dependencies`, `constraint-dependencies`, `override-dependencies`,
   `exclude-dependencies`, `build-constraint-dependencies`, `environments`,
   `required-environments` — all eleven are confirmed by a measurement of `uv` 0.11.23 (22.10:
   `UV_NO_CONFIG=1 uv lock --check` passes with the key and refuses without it; `index` —
   on a named non-default index; the table is in `tests/df/fixtures/locks/SOURCES.md`).
   If a key from the list stops surviving `UV_NO_CONFIG=1` at a change of `uv`, the build
   will be stopped loudly by `--locked`, not by a silent substitution. Before the build, by the trusted checkout of every repo (§3.5), the following end with a refusal naming
   the file and the key — for all repos of the profile at once, not up to the first one:
   - a `[tool.uv]` key outside the list (a setting: `exclude-newer`, `compile-bytecode`,
     `no-binary` and the like);
   - any `uv.toml` in the root of a repo — it contains only settings;
   - the key `[options]` of the lock file and a lock key outside the supported ones (§3.5).

   The list is allowing, not forbidding: installation settings (`compile-bytecode` and others) leave no trace
   in the lock and change the tree silently. `--locked` is kept: neither `--frozen` nor
   automatic regeneration of the lock. The list is bound to the pinned version of `uv` and at its
   change is re-checked by a measurement. `.python-version` is not significant: the build passes `--python`
   explicitly.
4. The composition of `release.json` (§3.5) — by the installer after the reconciliation; the builder's claims
   (for example, the `uv` version) are marked as claimed.

**Trust in the dependencies** is a separate prerequisite: the hash of the release proves the immutability
of the result, not the good faith of a build hook. The build isolation protects credentials for the time
of the build.

### 3.3. Artifact intake and the installation journal

**The administrative step takes in an untrusted artifact.** The safety of the intake rests on
the **final copy owned by root** (rev 8, r1). All checks (items 3–4, §3.4, §3.5) run on it,
and after the copy the builder cannot change a single byte in the result.

**Root opens not a single object of the source** (rev 8, r2). The builder's tree is read by
`df-build` itself, which passes a stream to root. Therefore the read boundary is exactly the rights of `df-build`: the stream
gets only what the builder could read itself, including through a hard link to its own file
outside the tree. Such content is equivalent to the builder copying this file into the tree and is covered
by the prerequisite of trust in the dependencies (§3.2). A root-only file through a hard link cannot be read by the builder,
and the stream breaks off with an error. Stopping the builder's processes is reaping, not
a proof. A live writer (launchd `KeepAlive`, a restart of a systemd service, a kept
descriptor) is only able to spoil the content of the stream, and this too is covered by §3.2.

1. **Reaping the builder's processes.** All processes with the UID of `df-build` get `SIGKILL`; the loop
   repeats until an empty poll or 5 s. The remaining processes are written to the journal
   as a warning, the intake continues.
2. **Move into staging.** Root creates `/opt/df/staging/<id>/` (root, `0711`) and atomically
   renames the release directory to `/opt/df/staging/<id>/tree` (the same FS). Then
   `releases/`, `staging/` and `staging/<id>/` are synced. This frees the final path for
   the copy. The path to the tree stays traversable for `df-build`: it is the one who will read it.
3. **Copy by stream.** As `df-build`, without network, the approved `tar` is started (the absolute path
   from `install.toml`) with `stdin` from `/dev/null`. It writes the tree to stdout. The per-OS flags
   exclude platform metadata, xattr and ACL:
   - macOS: `--format pax --no-mac-metadata --no-xattrs --no-acls --no-fflags
     --no-read-sparse`;
   - Linux (GNU): `--format=pax --no-xattrs --no-acls --no-selinux`.

   *Sparse files* (owner decision 21.10, stage 1 Task 5). bsdtar by default
   describes holes with the keys `GNU.sparse.*`, and the reader rejects them. With `--no-read-sparse`
   the holes go into the stream as zeros: the file is taken in whole, and the limits of §3.3 (the size, the number
   of entries, the deadline) apply to the expanded stream. GNU tar without `--sparse` does not
   describe holes. The keys `GNU.sparse.*` are still a refusal.

   Root parses the stream with its **own bounded reader** (rev 8, r3) and writes the result at
   the original absolute path `/opt/df/releases/<id>`. The module `tarfile` is not used: it
   performs the reading and the parsing of extended headers before the caller can apply
   limits.

   *The destination is closed from the moment of creation.* The parents `/opt/df` and `releases/` pass the trusted-path
   policy (§3.10), including the absence of ACL. The root directory `releases/<id>` is created by root with
   `0700` before the first byte of the stream. Every object is created as a new inode
   (`O_CREAT|O_EXCL|O_NOFOLLOW`, `0600`) relative to the descriptor of its directory. The destination directories are traversed by
   descriptors with `O_NOFOLLOW|O_DIRECTORY`, so a link from the stream cannot become
   an intermediate directory of the write. The modes are set by descriptor; the root directory stays `0700`
   until the step `verify`.

   *Reading — only through one bounded reader.* The descriptor of the producer's stdout
   is switched to non-blocking mode. Every read waits for data through `select` no longer than
   the remainder of the total deadline. Exhaustion of the deadline, the end of the stream in the middle of an entry and exceeding
   the **limit of raw bytes of the stream** are a refusal. No other place of the code reads from the stream. Therefore
   a hung producer with an open stdout and an endless stream are stopped by the deadline, and
   a huge header — by the limit before its body is read.

   *The format* is the subset of ustar/pax that both approved `tar`s emit (checked against bsdtar
   3.5.3 on macOS 16.10; GNU tar is checked by CI, Task 13):
   - a header is 512 bytes; the checksum is verified; a numeric field is only octal
     digits. Anything else is a refusal;
   - the type `x` (the pax extended header) — no more than 64 KiB and no more than one before
     an ordinary entry: the attribute "a header has already been seen" is a separate state, not the non-emptiness
     of the parsed values, so two `x` in a row with only skipped keys are a refusal. A record is `<length> <key>=<value>\n`: the length is decimal without
     a leading zero and counts the whole record, the record lies entirely in the body and ends with `\n`, the key
     is non-empty and is not repeated — **including a skipped one** (rev 8, r6: the set
     of the keys met is stored separately from the applied values); every record
     advances the parse position at least by its own
     prefix (rev 8, r5: a zero length looped the parse without a new read, that is, outside
     the deadline). `size` — only decimal digits. From the header `path`, `linkpath`, `size` are taken. The keys `mtime`, `atime`,
     `ctime`, `uid`, `gid`, `uname`, `gname`, `LIBARCHIVE.creationtime` are skipped. Any
     other key (`SCHILY.xattr.*`, `LIBARCHIVE.xattr.*`, `GNU.sparse.*`, `hdrcharset` and so on) is
     a refusal naming the key. The type `g` is a refusal;
   - the entry name: one leading `./` is stripped, for a directory — one trailing `/`. An empty
     name after that is the **root entry**: it is admissible only as a directory and only first,
     denotes the already created root of the destination, and its mode and owner are not applied.
     The other names are relative paths of components that passed the common name validator
     (§3.5), without empty ones, `.` and `..`. The targets of hard links pass through the same normalizer;
   - the types — a regular file, a directory, a symbolic and a hard link. A hard link points to
     an already taken-in regular file of the stream, and its content is copied from the destination into a new
     inode; the body of a hard link entry, if there is one, is read within the limits and discarded.
     Another type is a refusal;
   - the text of a symbolic link is moved as data;
   - the modes are normalized by one executability rule, the same as for the digest (§3.5).
     `setuid`/`setgid`/`sticky`, owners, ACL and xattr are not taken from the stream;
   - the parent of an object must be a directory created earlier from this same stream;
   - the stream ends with two zero blocks. **After them the stream is read to EOF**
     by the same reader (rev 8, r4): the deadline and the limit of raw bytes are in force, only
     zero bytes are admissible — the alignment of the `tar` record (bsdtar 3.5.3 appends 9728 bytes, GNU tar —
     up to the record size). A nonzero byte is a refusal. Only after EOF is the producer's
     code checked: without reading to the end the producer would wait for the reader, and the reader —
     for the producer.

   *Limits:* the content — 8 GiB, the raw stream — 9 GiB, 500 000 objects, depth 64, a path —
   4096 bytes, the total deadline — 30 min.

   **The life cycle of the producer** (rev 8, r4). The producer is the whole launch chain:
   `sudo`, `sandbox-exec` or `setpriv`, `tar` itself and its descendants. The chain is started in
   its own session (`setsid`), stdin is `/dev/null`, there is no controlling terminal, so
   `sudo` does not create a pseudo-terminal. On any outcome of the intake, including an exception inside
   the parse:
   - `SIGKILL` to the session group;
   - reaping of the `df-build` processes (item 1) — for the descendants that left the group;
   - waiting for the immediate child no longer than 10 s;
   - a process with the UID of `df-build` remains — a refusal of the intake.

   A partial copy stays until the next launch: it is removed (`remove_own_tree`) by the route
   `copy-partial` or `cleanup` (rev 8, r11). A nonzero code of the producer is also a refusal.
   The prototype showed the gap of the former rule: a `kill` of the one immediate child leaves
   alive the producer spawned by the wrapper.
4. **Link check** — on the final tree, closed to the builder, before any read through
   links and before the move check (`transfer_check`). A target is resolved relative to the **logical root**
   `/opt/df/releases/<id>`, component by component, without string prefixes:
   - an absolute target must lie under the logical root;
   - `..` and `.` are resolved lexically;
   - intermediate links are resolved by the same rule;
   - leaving the root at any step, a loop, more than 40 hops or a dangling target is a refusal.

   Then come the reconciliation with the inputs (§3.5), the execution boundary (§3.4) and the move check: after
   the removal of staging and of the build cache the whole inventory of entrypoints (§3.4) is run **as
   an unprivileged role** without network and without restoring the environment. The removal of
   `build_home/tmp` and `build_home/cache` are separate steps of the route `verify`
   (`cleanup_build_home`, rev 8, r9); the move check itself removes nothing and refuses when they
   are present. The code of the artifact is not
   executed as root at any step.

**Cleanup of the builder's trees** (rev 8, r3) — an interrupted build, staging after the copy, the quarantine.
A builder's tree is a directory owned by `df-build` inside a root directory. The protocol:
1. **The cleaner is `df-build`, one root, the whole traversal inside the budget.** Root runs as
   `df-build` without network three commands with a common budget of 300 s (rev 8, r4):
   - `chmod u+rwx <root>`;
   - `find <root> -mindepth 1 -type d ! -perm -u+rwx -exec chmod u+rwx {} \;`;
   - `find <root> -mindepth 1 -delete`.

   `find` does not follow links. The enumeration runs inside the cleaner and is bounded by its budget.
   `find` opens the root before it evaluates the expression over it. A nested directory —
   after the evaluation, but the batch form `-exec … +` postpones `chmod` to the end of the batch, that
   is, it does not manage before the descent. Therefore the root is opened by a separate command, and the nested
   directories — by the immediate form `\;`.
   Checked against BSD find on macOS: the former two commands do not remove the tree either with a root `000` or with
   nested directories `000`, the new ones do (`r4-local-check/cleaner.sh`). `chmod` as
   `df-build` changes only objects that `df-build` owns anyway, so a substitution of the path
   by a link widens nothing.
2. **Root acts only on the pinned parent.** The parent is opened by root by
   descriptor. Root performs only three operations relative to this descriptor, by the name
   of the tree: `fstatat(AT_SYMLINK_NOFOLLOW)`, `unlinkat(AT_REMOVEDIR)` (removes only an empty
   directory) and `renameat` into the quarantine. Root does not open or enumerate the content of the tree.
   If a link turned up in place of the tree, root removes the link itself with `unlinkat` and settles
   the parent before the return, as after `rmdir` (rev 8, r11).
3. **Quarantine.** The cleaner did not fit into the budget, ended with an error, or `rmdir` returned
   "not empty" → root with one `renameat` moves the tree to
   `/opt/df/staging/.quarantine/<id>.<n>` and settles first the quarantine, then the parent:
   the name is durable in the quarantine before it leaves the parent (rev 8, r11). If the process
   is interrupted between the move and the settling, the same order is held by the `settle` of the retry: the quarantine
   first (item 1, rev 8 r12). The quarantine directory is root's, `0711`: `df-build` cannot
   create anything in it, but can traverse the exact path to its own tree. The owner
   of the tree does not change at the move. The installation continues, `doctor` warns.
4. **Quarantine retry.** Every next installation enumerates **its own** directory
   `.quarantine` (the names in it were created only by root) and for every tree repeats items 1–2 by
   its path. A failure leaves the name in the quarantine until the next time; the cleaner
   could already have partially changed the content — this is a tree of `df-build`, root does not trust it (rev 8, r12).

   **Limitation of v1** (Task 9, 9-D2 F2, controller decision R55). The owner of the root of a builder's
   tree is durable only through the own sync of `prepare_dir` (`fchown` →
   `fsync`). A crash of the process between the transfer and this sync, a rollback, then a crash of the OS can
   bring the root back **root-owned**. In `releases/` such a tree is removed by the `remove_own_tree`
   of the rollback. In the quarantine it can stay forever: the cleaner as `df-build` does not remove it,
   and every installation writes its name to the journal as a warning (`quarantine`, `warn`). This is
   harmless — the quarantine is not a source of facts — but it does not disappear by itself. The removal — manually, as
   root, of this name only: `sudo rm -rf /opt/df/staging/.quarantine/<id>.<n>` (the name is from
   the warning; without a trailing `/` and without patterns).

A partial copy is removed by root itself (`remove_own_tree`) on the next route —
`copy-partial` or `cleanup`: this is its own closed tree, bounded by
the limits of item 3. The precondition — the owner of the root is root and the id is not recorded in `releases.toml`; the mode
of the root does not matter, so the rollback also removes a tree for which `verify` already set `0755`
(rev 8, r4). The builder's trees outside `/opt/df` (the temporary directory in its home directory)
are cleaned by the same cleaner; they are not moved into the quarantine, and a failure is a refusal of the installation.

**The crash model** (rev 8, r1): termination of the process and a crash of the OS. Resilience to power loss
is designed by the same write order, but in v1 it is **not tested**. The evidence separates three
levels: what is designed, what is checked by fault injection, what is not tested.

**Synchronization.** A file — `F_FULLFSYNC` on macOS and `fsync` on Linux. A directory — `fsync` of its
descriptor; on macOS `F_FULLFSYNC` is additionally tried, and its refusal for a directory
is recorded in the evidence as "not supported", not as a success. "Atomically" — a temporary file,
a sync, `rename`, a sync of the directory. An error of any sync is a refusal of the operation.
Between `rename` and the sync of the directory the new file is **visible but not durable** (rev 8, r5):
a process that crashed in this window leaves a fact that a crash of the OS can still undo. The same for
a removal, `mkdir` and a change of the mode of the root. Therefore a fact seen by a retry is used only
after its directory is settled (item 1 below).

**Created objects — at once in the final form** (Task 9, 9-C). The sync of the parent
settles the name, but not the mode and not the owner of the object itself: they are settled only by
the sync of the object itself. Therefore every directory and file that `df` creates itself
(the lock chain, the directories of step 2, `admin-home`, the lock and journal files, the lock
file of the command entry) **is born with the final mode** and is settled twice:
- the creation — under `umask 0` (`fsutil.exact_mode`), so the name does not exist in any state
  with another mode. A temporary name with a rename is not used: for a directory
  it would leave remains in the enumerated directories, for a lock file — a second name
  (`nlink = 2`, the entry refuses) or a substitution of a held lock;
- `fsutil.make_dir`: `mkdir(mode)` → `sync_dir` of the directory itself → `sync_dir` of the parent;
  if the parent passed on the bit `S_ISGID` (Linux), the mode is brought in line by `fchmod` before its own
  sync. `fsutil.create_file`: `O_CREAT|O_EXCL` → the sync of the file →
  the sync of the parent;
- a **found** object (a retry after a crash) is first settled in the same way: itself, then
  the parent. Root's own directory whose mode is **narrower** than needed (the bits are a subset of
  `mode | S_ISGID`, not equal to it, `fsutil.repairable`) is widened to the needed one; a wider
  mode and a foreign owner are not repaired — they are judged by the caller. The system directories
  above `/var/lib/df` are settled but not repaired;
- the lock chain (`writer_lock`) settles every directory once per acquisition, after
  the name of the child exists in it (`make_dir(…, settle=False)` — the syncs are done by
  the caller), the root included, `install/` — last, all before the lock is taken.

**Settling at lock acquisition** (rev 8, r6). The rule concerns **every** decision
of a retry, not only the iterations of the automaton: the rollback `recover_pending` and the account creation decide
"already done / keep / roll back" before the first iteration. Therefore the writer, right after
`flock` and before any read of the shared state, performs `settle_on_acquire`: it settles
the sources of all facts of the table and of the account (the table of item 1, the column "When"). The id-dependent
directories are taken from `pending.toml`, read after `/var/lib/df/install/` is settled.
The writer's snapshot is read only after this. Inside one process its own writes are settled by
the operation itself (`write_atomic`, `remove_durably`, the sync of the parent after `rename`), and
`drive` additionally settles the facts in every iteration. The forms found without this
rule (r6): the rollback sees an unsettled registration or an unsettled removal of the tree,
removes `pending.toml`, and a crash of the OS brings back the former fact; the account — a retry accepts
an unsettled home directory, writes `ready`, and a crash of the OS loses the name of the directory.

**Primitive protocols** (rev 8, r7). The settling at acquisition settles the facts seen
by a retry, but not the changes that the retry makes after it. Therefore **every primitive
that changes the shared state settles its own change before the return**, and the order of its steps is
data (`PROTOCOLS` in `df/install_table.py`), not the text of separate contracts. A primitive
with different outcomes has variants, each with its own selection condition (`VARIANT_WHEN`); a step is not
skipped by a condition, a retry with an already created object is a variant of its own (rev 8, r11, r12).
The model executes only these steps, and every variant at that, except those named with a reason
(`NOT_MODELED`: a link instead of the tree, absence at a call under a condition, `failed` without
a quarantine label), and checks that it executed all the rest; the plan's test substitutes `fsutil` and reconciles the sequence
of events of the real primitive (the change, `fault_point`, `sync_dir`, `sync_tree`) with the same
data. The rendering of the data:

<!-- install-protocols:begin -->
| Primitive | Steps in order (a fault point after every change) |
|---|---|
| `write_atomic` | temporary file, `sync_file`, `rename` → `sync_dir(parent)` |
| `remove_durably` | `unlink` → `sync_dir(parent)` |
| `remove_own_tree` | `rmtree` of root's tree → `sync_dir(parent)` |
| `cleanup_tree` | variant `tree` (a directory; every cleaner command — code 0 in time, and `rmdir` succeeds (environment)): the cleaner as `df-build` → `rmdir` of the root directory → `sync_dir(parent)`; variant `link` (a link or not a directory): a link or not a directory: `unlink` → `sync_dir(parent)`; variant `quarantine` (a directory; the cleanup failed (a cleaner command did not finish in time or returned a code ≠ 0, or `rmdir` returned `ENOTEMPTY`; environment), `quarantine_label` is given): the cleaner as `df-build` → the cleaner failed: `rename` into the quarantine → `sync_dir(staging/.quarantine/)` → `sync_dir(parent)`; variant `absent` (no such name): nothing; variant `failed` (a directory; the cleanup failed (a cleaner command did not finish in time or returned a code ≠ 0, or `rmdir` returned `ENOTEMPTY`; environment), `quarantine_label=None`): the cleaner as `df-build` |
| `prepare_dir` | `mkdir releases/<id>` root `0700`, `open` (`O_DIRECTORY|O_NOFOLLOW`) before the transfer → `fchown(fd, df-build)` — the transfer → `fsync(fd)`, `close(fd)` → `sync_dir(/opt/df/releases/)` |
| `seal` | variant `new` (`staging/<id>` is absent): `mkdir staging/<id>` root `0711` → `rename releases/<id> → staging/<id>/tree` → `sync_dir(/opt/df/releases/)` → `sync_dir(/opt/df/staging/)`, `sync_dir(staging/<id>)`; variant `reuse` (an empty `staging/<id>` is present (a retry after a crash past `mkdir`)): `rename releases/<id> → staging/<id>/tree` → `sync_dir(/opt/df/releases/)` → `sync_dir(/opt/df/staging/)`, `sync_dir(staging/<id>)` |
| `accept_copy` | `spawn_as` of the producer, `receive_tree`: partial copy → `producer.end()`: the producer's chain is ended → `receive_tree`: directories `0755`, the copy is full → `sync_tree(releases/<id>)` (with the root directory: its mode) → `sync_dir(releases)` |
| `verify_chmod` | `chmod 0755` of the root directory → `sync_dir(releases/<id>)` |
| `install_admin` | copy of `admin/<id>`: partial → copy of `admin/<id>`: full → `sync_tree(admin/<id>)` → `sync_dir(/opt/df/admin/)` |
| `activate` | temporary link, `rename` over `current` → `sync_dir(/opt/df/)` |
| `link_command` | temporary link, `rename` over `/usr/local/bin/darkfactory` → `sync_dir(/usr/local/bin/)` |
| `remove_empty_dir` | `rmdir` of root's empty directory → `sync_dir(parent)` |
| `install_admin_python` | `uv python install` into `admin-python/.staging` → `sync_tree(.staging/cpython-…)` → `rename` to `admin-python/cpython-…` → `sync_dir(/opt/df/admin-python/)` |
| `cleanup_build_home` | variant `tree` (`find` as `df-build` found the name): `find` and the cleaner as `df-build`: the tree is removed together with its root directory; variant `absent` (`find` as `df-build` did not find the name): `find` as `df-build`: no such name |
<!-- install-protocols:end -->

The form found without this rule (r7): the rollback removes the unregistered tree and
`admin/<id>` without a sync of the parent, then durably removes `pending.toml`; a crash of the OS
brings back the trees without `pending.toml`. The twin of the model removes, one at a time, every sync
of every variant of every protocol. The ones needed for safety are those followed by another
durable step without a settling between them: the parent in `write_atomic`, `remove_own_tree`
(`releases/` and `admin/`), `cleanup_tree` (in the variant `tree` — the parent `releases/`, in
the variant `quarantine` — the quarantine with both parents and the parent `releases/`; the list
of the cases with the parent and the needed ones among them are the data `SYNC_NEEDED`, shared by the model and the plan),
`sync_tree`
of the copy and of `admin/<id>`, the last sync of
`remove_empty_dir` (`staging/<id>`). The rest are additionally covered by `settle` after the action
and remain by the rule "a primitive settles its own change".

**The transfer of the directory to the builder — by descriptor** (rev 8, r8). `prepare_dir` creates
`releases/<id>` as root and opens it (`O_DIRECTORY|O_NOFOLLOW`) **before the transfer**: the directory
is empty and belongs to root, there is no source yet. The transfer is `fchown(fd, df-build)`. After it root
does only `fsync` and `close` with this descriptor and does not open the path `releases/<id>`
again. An `fsync` of an already open descriptor does not open or enumerate an object of the source
and does not violate §3.8. A crash between `mkdir` and `fchown` leaves an empty root directory — the row
`unknown`, the cleanup `remove_own_tree`.

**Routes** (rev 8, r8). The protocols give the steps of one primitive, but not which primitives,
under which conditions and in which order an action or the rollback calls. Without this the model
executed its own composition, stronger than the plan. For example, in the model the rollback removed `staging/<id>` with
settling and skipped an already removed one, while in the plan the rollback removed it without settling, and
a retry of `verify` opened the absent directory. Therefore **the composition is data too**
(`ROUTES` in `df/install_table.py`):
- a step is a condition, a call (a protocol, another route or a leaf of its own kind — see "Route
  leaves") and an object;
- the condition is checked before its step: `lstat` of the name through the descriptor of a parent
  owned by root — the object itself is not opened (§3.8). A false condition — the step
  is skipped: this is the **only** way of idempotency. The primitive itself rejects an absent
  object, except one named in the table of preconditions;
- the rollback is the route `rollback`; the removal of `staging/<id>` has one route `cleanup_staging`, it
  is called by both `verify` and `cleanup`.

The model executes only routes: only the route interpreter can call protocols,
the check requires this. The plan's test records the file system events and the runs as
`df-build` of the real action for every combination of conditions and reconciles them with the expansion
of the route down to protocol steps (substituting the function as a whole is no good). The rendering of the data:

<!-- install-routes:begin -->
| Route | Steps in order (the condition is checked before the step; false — the step is skipped) |
|---|---|
| `build-dir` | `prepare_dir` releases/<id> |
| `build` | `run_build` as `df-build` → `write_atomic` accept/<id>.toml: built |
| `seal` | `reap_user_processes` df-build → `seal` releases/<id> |
| `copy` | `accept_copy` releases/<id> → `write_atomic` accept/<id>.toml: copied |
| `copy-partial` | `remove_own_tree` releases/<id> → `accept_copy` releases/<id> → `write_atomic` accept/<id>.toml: copied |
| `verify` | `cleanup_staging` → `check_links` releases/<id> → `verify_chmod` releases/<id> → `verify_sources` releases/<id> → `distribution_problems` releases/<id> → `static_problems` releases/<id> → `cleanup_build_home` build_home/tmp → `cleanup_build_home` build_home/cache → `transfer_check` releases/<id> → `tree_digest` releases/<id> = mark → `write_atomic` accept/<id>.toml: max(stage, verified) |
| `admin` | if `admin-python/.staging` is present: `remove_own_tree` admin-python/.staging → if `admin-python/cpython-…` is absent: `install_admin_python` admin-python/cpython-… → if `admin-python/.staging` is present: `remove_own_tree` admin-python/.staging → if `admin/<id>` is present: `remove_own_tree` admin/<id> → `install_admin` admin/<id> → `write_atomic` accept/<id>.toml: admin |
| `register` | `write_atomic` releases/<id>/release.json → `write_atomic` /etc/df/releases.toml |
| `activate` | `activate` /opt/df/current |
| `launcher` | `write_atomic` bin/darkfactory-entry.py → `write_atomic` bin/darkfactory → if `/usr/local/bin` passes the trusted-path policy: `link_command` /usr/local/bin/darkfactory |
| `commit-config` | `write_atomic` /etc/df/install.toml → `remove_durably` pending.toml |
| `cleanup` | if the root directory `releases/<id>` is root's: `remove_own_tree` releases/<id> → if the root directory is `df-build`'s: `cleanup_tree` releases/<id> → `cleanup_staging` → if `admin/<id>` is present: `remove_own_tree` admin/<id> → if the mark is present: `remove_durably` accept/<id>.toml |
| `cleanup_staging` | if `staging/<id>/tree` is present: `cleanup_tree` staging/<id>/tree → if `staging/<id>` is present without `tree`: `remove_empty_dir` staging/<id> |
| `rollback` | if id is not in `releases.toml`: `cleanup` → `remove_durably` pending.toml |

| Primitive | Checks itself (otherwise refusal) | Object absent |
|---|---|---|
| `remove_own_tree` | the object is present, its root directory is owned by root; for `releases/<id>`, `admin/<id>` — id is not in `releases.toml` | refusal |
| `cleanup_tree` | the parent is present (root opens it); a link or not a directory — `unlink`; otherwise the cleaner | `removed` |
| `cleanup_build_home` | the cleaner was run and finished in time; an access error — a refusal, not absence | `absent` — decided by `df-build` (`find build_home -mindepth 1 -maxdepth 1 -name <name>`), root does not look |
| `install_admin_python` | `.staging` and `cpython-…` are absent; Python ≥ 3.12; `admin-home` — root's directory `0700`; the `uv` version is confirmed (download check and move, §3.9); the `cpython-…` tree — root's, not writable by group or others, links relative and inside | refusal |
| `remove_empty_dir` | the object is present, empty, owned by root | refusal |
| `remove_durably` | the file is present | refusal |
| `accept_copy` | `staging/<id>/tree` is not torn (`built` after a boot change — rebuild) | refusal |
| `write_atomic` | mark: the stage is not lower than the current one | refusal |
| `activate` | the record is `allowed`, the tree and `admin` are intact | refusal |

| Call without a protocol | Kind | What it changes |
|---|---|---|
| `run_build` | builder | `releases/<id>` (before `seal`), `build_home/tmp`, `build_home/cache` |
| `reap_user_processes` | process | only the processes of `df-build`; changes no files |
| `check_links` | check | changes nothing: not one change of files, not one run as `df-build` |
| `verify_sources` | check | changes nothing: not one change of files, not one run as `df-build` |
| `distribution_problems` | check | changes nothing: not one change of files, not one run as `df-build` |
| `static_problems` | check | changes nothing: not one change of files, not one run as `df-build` |
| `transfer_check` | builder | runs as `df-build` with `HOME = build_home`; requires the absence of `build_home/tmp` and `build_home/cache`; removes nothing |
| `tree_digest` | check | changes nothing: not one change of files, not one run as `df-build` |
<!-- install-routes:end -->

**Route leaves** (rev 8, r9). A route in which a leaf itself calls other leaves is again
a composition outside the data. For example, `transfer_check` removed `build_home/tmp` and
`build_home/cache` and at a retry after an interrupted cleanup refused on the absent
directory, and `install_admin` installed Python, removed `admin/<id>` and wrote the mark, which
the route wrote once more. Therefore:
- every route leaf has a kind (`CALLS`) or a protocol (`PROTOCOLS`), and only one of
  them. The kind gives the full set of effects: a **check** changes nothing and runs
  nothing as `df-build`; a **process** changes only the processes of `df-build`; a **run as
  `df-build`** changes only the named objects of `df-build`, and root does not open them;
- a leaf contains no other leaves. A function of the plan that calls a protocol exactly once with
  a computed argument (`write_mark`, `drop_mark`, `register`, `write_release_json`) is
  a wrapper of this protocol (`WRAPS`);
- an absent object is a success only for the primitives named in the column "Object absent"
  (`ABSENT_OK`); the rest refuse, and the skip is given by a condition. Inside `build_home`
  absence is determined by the cleaner as `df-build` (`find build_home -mindepth 1 -maxdepth 1
  -name <name>`), and it differs from an access error and from not being run;
- a condition reads only directories that are settled (`GUARD_SOURCES` ⊆ the sources of
  `settle`).

**Effects are a sequence** (rev 8, r10). A set of names loses the order, the targets and
the multiplicity: two owners of one sync or a skipped second removal do not
change it. Therefore the contract of every leaf, wrapper and helper function of the plan called by them
has a line "Effects:" — ordered events: a change (its kind),
`sync_dir(<directory>)`, `sync_tree(<object>)`, `process(df-build)` (the processes of `df-build`
are ended), `run_as(df-build)+` (the kind "run as `df-build`") or a call of another function with
such a line. The expansion of a leaf's line equals the steps of its protocol or its kind — the order,
the multiplicity and the objects; a function does not name outside its line another function with effects and
does not mention more syncs than there are in the line (every sync has one owner).
The ending of the producer is the step `process` of the protocol `accept_copy`, both of its syncs
belong to the receiver. The table of action calls in the plan is a rendering of the full expansion of the routes
(nested ones are substituted, a step has all the conditions and the object), repeats are not collapsed. The test
of the implementation compares the same sequences with the real events, substituting only
the lower operations (the runs, `fchown`), not the leaves.

The twins remove, one at a time, every condition (the condition is considered true): a refusal of the primitive
on an absent object is a counterexample. The exception is the condition "the root directory is `df-build`'s" in
`cleanup`: after the previous step the object is already gone, and `cleanup_tree` of an absent one is
`removed`. The condition stays so that the cleaner never gets a root's tree.

**The normative installation automaton** (rev 8, r3). The installation is driven by an **automaton loop**, not by a list
of steps with checks. Every iteration:
1. **settles the observed facts** (rev 8, r5). The set of directories is not enumerated by hand: it
   is **derived from data** — every fact of the table has its own durability sources (the directories
   whose entries the fact reads), and `settle` syncs their union before every
   classification, including the final `committed`. The same sources and the sources of the account
   are settled by `settle_on_acquire` at lock acquisition (rev 8, r6, see above). An absent directory is skipped: its
   absence is settled by the sync of the parent. The test requires sources for every fact
   of the table, the model — that every field that a fact reads lies in one of its
   sources. The rendering of the data:

<!-- install-settle:begin -->
| Fact | Directories synced before use | When |
|---|---|---|
| `P` | `/var/lib/df/install/` (`pending.toml`, `accounts.toml`) | at acquisition and in every iteration of `drive` |
| `reg` | `/etc/df/` (`releases.toml`, `install.toml`) | at acquisition and in every iteration of `drive` |
| `intact` | `/etc/df/` (`releases.toml`, `install.toml`); `/opt/df/releases/`; root directory `releases/<id>`, if it is root's (its mode); `/opt/df/admin/`; `/opt/df/admin-python/` (the admin Python) | at acquisition and in every iteration of `drive` |
| `cur` | `/opt/df/` (the link `current`) | at acquisition and in every iteration of `drive` |
| `L` | `/opt/df/bin/` (`darkfactory`, `darkfactory-entry.py`); `/usr/local/bin/`, if the link is created | at acquisition and in every iteration of `drive` |
| `m` | `/var/lib/df/install/accept/` (marks) | at acquisition and in every iteration of `drive` |
| `R` | `/opt/df/releases/`; root directory `releases/<id>`, if it is root's (its mode) | at acquisition and in every iteration of `drive` |
| `full` | `/opt/df/releases/`; root directory `releases/<id>`, if it is root's (its mode); `/var/lib/df/install/accept/` (marks) | at acquisition and in every iteration of `drive` |
| `A` | `/opt/df/admin/`; `/var/lib/df/install/accept/` (marks); `/opt/df/admin-python/` (the admin Python) | at acquisition and in every iteration of `drive` |
| `S` | `/opt/df/staging/` and `staging/<id>/`, if present | at acquisition and in every iteration of `drive` |
| account: the `accounts.toml` record | `/var/lib/df/install/` (`pending.toml`, `accounts.toml`) | at acquisition |
| account: home directory | parent of the home directory of `df-build` (`/Users/`, `/home/`) | at acquisition |
| not a fact: the destination of `cleanup_tree` | `/opt/df/staging/.quarantine/` — **first**, before the fact directories | at acquisition and in every iteration of `drive` |
<!-- install-settle:end -->

   A fact that the previous process made visible but did not settle cannot, after this,
   disappear at a crash of the OS. The forms found without this rule:
   - the process crashed between `rename current` and the sync of `/opt/df`, a retry skips
     the activation, a crash of the OS brings back the old link with the new configuration;
   - a removal of `admin/<id>` without a sync of `admin/`: the rollback completes, a crash of the OS brings back
     the directory (the model of r4);
   - the new `releases.toml` is visible, `/etc/df` is not synced: a retry activates, a crash of the OS
     brings back the old registry — `current` without a record, `damaged` (r5); the same at a rollback:
     the rollback leaves a "registered" tree, and a crash of the OS removes the registration;
   - the last file of the command is visible, `bin/` is not synced: a retry removes `pending.toml`,
     a crash of the OS loses the command (r5). At an update the link `/usr/local/bin/darkfactory` already
     exists, and `L` rests only on the files of `/opt/df/bin/` (the model of r5);
   - the process crashed between the move of the tree into the quarantine and the settling of the quarantine; a retry
     settled the parent, the quarantine — not; a crash of the OS loses the tree in both (the model of r12).
     Therefore `settle` settles the quarantine **first** — it is not a source of a fact but the destination
     of the move (`SETTLE_FIRST`).

   The content of the trees is not settled this way: it is trusted only through the mark, and `copy` and
   `admin` sync the tree before the mark is written;
2. **determines the phase** by the facts: the predicates of the table rows are pairwise disjoint, and exactly
   one row or none (`unknown`);
3. **performs the action of the row**;
4. **checks the result:** the new phase must be in the set "after" of this row. Anything else is
   a refusal `StepFailed` with both phases. The loop is bounded by 40 iterations.

The progress of the intake is marked by **one mark** `stage ∈ {built, copied, verified, admin}` in
`/var/lib/df/install/accept/<id>.toml`. It is bound to the `install_digest` from `pending.toml`, carries
the digest of the result and the digest of the administrative code. A mark of another configuration is considered
absent. Inside one attempt the mark only grows; the action `cleanup` removes it
entirely. The mark `built` is valid only in the OS boot in which it was written
(`boot_id`: Linux — `/proc/sys/kernel/random/boot_id`, macOS — `kern.bootsessionuuid`), because
root does not sync the builder's tree. The marks `copied` and further describe
root's synced trees and do not depend on the boot. Below `m` is the valid mark
(otherwise `none`).

The facts:
- `P` — `pending.toml` exists;
- `reg` — the record `<id>` in `releases.toml`; `cur` — `current` points to `<id>`;
- `intact` — only with `reg`: the root directory `R` is root's with the mode `0755`, the digest of the tree equals
  the `digest` of the record, the administrative environment is ready with the `admin_digest` and `admin_python` of the record. **For
  a registered release the registry record is authoritative** (rev 8, r4); the mark is not read;
- `L` — the files of the command equal those produced by the administrative code of `<id>`, and both pass
  the trusted-path policy (§3.10; Task 8a, M-3);
- `m` — the valid mark, otherwise `none`;
- `R` — `releases/<id>`: `absent`; `b-empty` / `b-full` — `df-build`'s, empty / not empty.
  Emptiness is determined by **`df-build`**, not by root (rev 8, r5): `find <root> -mindepth 1
  -maxdepth 1 -print -quit` as `df-build` without network, a deadline of 10 s. A non-empty output, a nonzero code
  or the deadline — `b-full` (the row `building`, cleanup and a rebuild). Root sees only
  the `fstatat` of the root directory — the owner and the mode;
  `root-700`, `root-755`, `root-x` — root's with the mode of the root directory `0700`, `0755`, another;
- `full` — `R` is root's, and the digest on disk equals `m.tree_digest` (computed at `m ≥ copied`);
- `A` — the administrative environment is ready with `m.admin_digest` and `m.admin_python` (only at
  `m = admin`). **The readiness of the administrative environment** is one predicate for `A` and `intact`
  (rev 8, r10): the digest of `admin/<id>` equals the passed value; `admin/<id>` passes
  the trusted-path policy, and every object in it is a directory or a regular file of root without
  write access for group and others, without setuid/setgid and ACL, without links and bytecode (Task 8a, I-1,
  n-5); and the administrative Python of the passed exact version exists and passes the trusted-path
  policy, and its whole tree — the same rule as at installation: owned by root, without
  write access for group and others, setuid/setgid and ACL, links only relative and inside the tree
  (Task 8a, M-4); on the path from `/` to `admin/<id>` and to the Python tree there is not a single link (M-5,
  §3.10) (§3.9, §3.10). Both
  values are taken from one source: the mark before registration, the registry record after
  (rev 8, r11). The profile and the manifest are not read for this. The predicate does not read the durability of the Python content:
  it is ensured by the protocol `install_admin_python` (`sync_tree` before `rename`);
- `S` — `staging/<id>/tree` exists. An empty container `staging/<id>` is not a fact: `seal`
  admits it, `verify` and `cleanup` remove it.

**The table is a rendering of data** (rev 8, r4). There is one source of the rules — the data of
`df/install_table.py` (Task 7): every row is a union of cubes, a cube is the admissible values
of the facts (a missing fact is any value). The table below is generated from these data, the test
reconciles it with the data, and the model and the disjointness check read the same data. "Pre-registration"
is `P`, not `reg`, not `cur`. All rows except `committed` require `P`.

<!-- install-table:begin -->
| Phase | Condition | Action | After |
|---|---|---|---|
| `committed` | no `P` | — | — |
| `launched` | `reg`, `intact`, `cur`, `L` | `commit-config` | `committed` |
| `active` | `reg`, `intact`, `cur`, not `L` | `launcher` | `launched` |
| `registered` | `reg`, `intact`, not `cur` | `activate` | `active`, `launched` |
| `damaged` | `reg`, not `intact`; or not `reg`, `cur` | stop: "release is damaged" (§3.8) | — |
| `admin-ready` | pre-registration: `m = admin`, `R = root-755`, `full`, `A`, not `S` | `register` | `registered` |
| `verified` | pre-registration: `m = verified`, `R = root-755`, `full`, not `S`; or `m = admin`, `R = root-755`, `full`, not `A`, not `S` | `admin` | `admin-ready` |
| `copied` | pre-registration: `m = copied`, `R ∈ {root-700, root-755, root-x}`, `full`; or `m ∈ {verified, admin}`, `R ∈ {root-700, root-x}`, `full` | `verify` | `verified`, `admin-ready` |
| `partial-copy` | pre-registration: `m = built`, `R ∈ {root-700, root-755, root-x}`, `S` | `copy-partial` | `copied` |
| `sealed` | pre-registration: `m = built`, `R = absent`, `S` | `copy` | `copied` |
| `built` | pre-registration: `m = built`, `R ∈ {b-empty, b-full}`, not `S` | `seal` | `sealed` |
| `prepared` | pre-registration: `m = none`, `R = b-empty`, not `S` | `build` | `built` |
| `none` | pre-registration: `m = none`, `R = absent`, not `S` | `build-dir` | `prepared` |
| `building` | pre-registration: `m = none`, `R = b-full`, not `S` | `cleanup` | `none` |
| `unknown` | no row | `cleanup` | `none` |
<!-- install-table:end -->

The actions:
- `commit-config` — `install.toml` from `pending.toml`, then the removal of `pending.toml` with
  a sync of the directory;
- `launcher` (§3.9) — every file atomically;
- `activate` — a temporary link, `rename`, a sync of `/opt/df`;
- `register` — `release.json`, then `releases.toml`, each atomically;
- `admin` (§3.9) — remove a remaining unregistered `admin/<id>`, write
  the administrative tree, `sync_tree`, a sync of `admin/` → the mark `admin`;
- `verify` — the cleanup of `staging/<id>`; item 4; `chmod 0755` of the root directory and its sync; the other
  checks; the digest equals the mark → the mark `max(m, verified)`. The mark is not lowered: at
  `m = admin` it stays `admin` with its `admin_digest`;
- `copy-partial` — remove `R` (`remove_own_tree`), then `copy`;
- `copy` — the stream (item 3); a sync of the tree and of `releases/` → the mark `copied`;
- `seal` — items 1–2;
- `build` → the mark `built` with `boot_id`;
- `build-dir` — root creates `R` `0700`, gives it to `df-build`, syncs `releases/`;
- `cleanup` — a refusal at `reg`; `R` by owner (the cleaner or `remove_own_tree`),
  `staging/<id>`, `admin/<id>` (`remove_own_tree`), the mark.

The rules of the table:
- **An action is admitted only in its own phase.** An action checks the condition of its row by
  fresh facts and refuses on a mismatch. For example, `seal` without a valid mark
  `built` is impossible, even if the builder's tree is not empty. There is no comparison "the phase is further than the step".
- **The modes are outside the digest.** The mode of the root directory is a fact of the row: `m ≥ verified` with the root directory not `0755` gives
  `copied`, and `verify` is repeated without lowering the mark.
- **Damage** — `reg` without `intact` or `cur` without `reg` (§3.8). An installation with such
  a release stops. If there is no `pending.toml` and `install.toml` agrees with `current`
  (§3.8), the recovery is a new installation with a new id. **Exception (a limitation of v1, owner
  decision 23.10):** if an unfinished installation already switched `current` to a release
  found damaged, the automatic continuation and a new installation are forbidden until
  a manual restoration of a consistent state (§3.8 "Damage under an unfinished
  installation"). The continuation refuses in the same way when `pending.toml` names
  a registered damaged release while `current` is on the former one.
- **No removal.** `unknown` is possible only before registration (checked by enumeration), and
  `cleanup` refuses at `reg`: a retry never removes a registered release.
  A partial tree is not taken in on the strength of the journal.
- **Primitives hold their own preconditions** (rev 8, r4): `remove_own_tree` — the owner of the root directory
  is root and the id is not recorded in `releases.toml`, the mode does not matter; the cleaner — only the trees of
  `df-build`; `write_mark` does not lower the stage. The actions are assembled from these primitives, and the model
  uses the same preconditions.
- **Local check** (rev 8, r4; `r4-local-check/` is a development artifact for the plan, not
  a proof of the implementation):
  - disjointness — exactly, by the intersection of the cubes of the data, and by the enumeration of all 7680 points;
    `unknown` contains only pre-registration points;
  - the model (r18, `r18-local-check/`) classifies with the same data and builds the actions from
    primitives with the preconditions of the plan. Every field lies in its own directory; a write becomes
    visible at once, and durable only by the sync of this directory, so
    `write_atomic`, the marks, the removal of `pending.toml` and a change of the mode have a window "visible, not
    settled". The model makes changes and syncs only by the steps of `PROTOCOLS` (rev 8,
    r7), and actions and the rollback — only by the routes of `ROUTES` (rev 8, r8); the check rejects
    any other calls. The leaves of the kind "run as `df-build`" have their own effects in the model:
    `build_home/tmp` and `cache` (not settled, a crash of the OS can bring them back) and
    the administrative Python (rev 8, r9). The facts of the model read only what the facts
    of the plan read: `A` and `intact` — the presence of Python, not the durability of its content; a crash of the OS
    over an unsettled Python tree tears it, and this is caught by the final check (rev 8,
    r10). The final check requires Python itself and does not depend on the fact switch
    of the twin (rev 8, r11). The model selects the protocol variants by their conditions and executes
    all of them except `NOT_MODELED`; the outcome of the cleaner branches the enumeration; every protocol call
    must return with its own change settled, and a tree must not disappear from
    the parent and the quarantine at the same time — by the identity of the tree (rev 8, r12, r13). The `settle` of the model — the quarantine first, then
    the same union of `FACT_SOURCES`, and the model settles **only where the plan does**: at lock acquisition and in an iteration of `drive` (rev 8, r6;
    the check reconciles every settling place of the model with the text of the plan). Every run
    of the process — the acquisition, `recover_pending`, then `drive`. The starts — the first
    installation and an update (the link of the command already exists; with the administrative Python of the needed version and without
    it). Enumerated are a crash of the process, a crash of the OS
    (unsettled writes are lost, the builder's tree is torn, `boot_id` changes), a change of
    the requested configuration (a rollback) and a manual `chmod 0700` of an unregistered tree —
    up to five events in a row. All paths reach `committed` with consistent `current`,
    command and configuration, or a clean rollback; `damaged` and refusals of primitives are not
    reached;
  - the negative twins are caught, and a missed twin is an error of the script: without the settling
    of facts; without the settling at acquisition (the order of the plan of r5: the rollback before the first iteration
    of `drive`); without every sync of every protocol (the expected outcome is given for each,
    see "Primitive protocols"); without every route condition (see "Routes"); without the success
    on an absent object for every primitive of `ABSENT_OK` (for `cleanup_build_home` —
    a refusal of the retry of `verify`, the form of r9); without every settling directory except two that the model does not need for safety
    (`/var/lib/df/install/` — a repeated removal of `pending.toml` is idempotent;
    `accept/` — a lost unsettled mark leads to `unknown` and a rebuild, not to
    damage; both stay in `settle` by the rule "the sources of every fact"); without
    `boot_id`; with the precondition `0700` at `remove_own_tree` (r3); with a lowering of the mark at
    a repeated check; without `intact` in the rows of a registered release; without "not `cur`" in
    the pre-registration rows. The model of r4 (a write is durable right after `rename`) misses the twins
    of `/etc/df` and `bin/` — this was exactly its unnamed assumption;
  - the account creation is a separate model (`account.py`, see "Account creation");
  - the limitations: the trees are abstract values; the leaves of the kind "check" are considered successful
    (they have no effects by their kind, this is checked by the plan's test); Python in `A` and `intact` is not needed by the model
    for safety — the route `admin` settles Python before the mark, a crash does not
    lose it (the twin without it gives no counterexample with the final check unchanged; the conclusion
    is bounded by the model and by the enumeration depth of the twin — 5 events, as in the main enumeration;
    the check reconciles this number with the twin); in the definitions it stands for the sake of
    states that the model does not produce (Python removed or replaced from outside), they are checked by
    the plan's test on prepared states (rev 8, r10); `/usr/local/bin` in the model is always
    trusted — the false branch of the condition of `launcher` is checked by the plan's test;
    `release.json` is a part of the tree; the generation counter is not modeled. The boundary of the OS
    primitives for the account is in "Account creation". The rows `damaged` and the second cube of `verified`
    (`m = admin`, not `A`) are unreachable in the model and are checked by tests on prepared
    facts. The model is evidence about the protocol, not about the implementation.
- **The tests** execute the real loop for every row and check the action called, including
  the ordinary pass without crashes. Crashes are injected inside the actions, not only at the boundaries. The OS
  crash model in the tests keeps only synced effects. How it is built (Task 9, 9-D2,
  controller decisions R49/R55):
  - **a fault point is every `fault_point` and every sync** of the real pass. Two
    needed sync twins (`remove_own_tree` of the parent `admin-python/` and
    `remove_empty_dir` of `staging/<id>`) are caught only by a crash of the OS at a sync point;
  - **depth 2** — "a crash of the process at a point, then a crash of the OS at the first sync of the retry
    after its `settle_on_acquire`", by branching from a snapshot of the state;
  - **in CI** — every `fault_point` × both kinds of crash × both starts, depth 2 in this form and
    pinned sync schedules; every twin that expects a counterexample — by its own
    pinned schedule in both directions (the rule in place — no counterexample, removed —
    there is one). Depth 1 at all sync points, the passing twins and the full enumeration —
    only in the slow run (`pytest -m slow`). Depth 2 at the sync points of the retry
    is not enumerated anywhere. The number of runs of every test is pinned;
  - **redundant on the real code** (finding 9-D2; the rule stays in the code by the principle
    "a primitive and `settle` settle what they see"): `settle` without the root directory `releases/<id>`
    (its only fact is the mode of the root directory; it is also settled by `verify_chmod` and by the parent
    sync of `release.json` at `register` — a counterexample comes only from removing all three),
    `settle` without `admin/` (covered by the own syncs of `install_admin` and
    `remove_own_tree`; together with the sync of `install_admin` — a counterexample at once) and
    `settle_on_acquire` without the id-dependent directories of `pending.toml` (before `drive` they are read
    only by the conditions of the rollback route, and the primitive of every step settles its result before the removal
    of `pending.toml`). `settle` in an iteration of `drive` alone is masked (a retry settles the
    same facts at acquisition), and together with the sync that it covers (`activate`,
    `install_admin`, `link_command`, `accept_copy`) it is needed; the witnesses are the twins in CI.
    The route condition
    `("cleanup", 1)` is needed on the real code, although the model considers it unneeded: the rollback
    first requires a ready account `df-build` also for an absent tree.

**The creation of the account `df-build` is also by intent** (rev 8, r3). Before the first OS command
a record `state = "creating"` with the chosen UID and GID is written atomically to `accounts.toml`. Readiness
is checked by two different checks:
- **conformance to the intent** — the actual properties of the OS (§3.2: UID, groups, home, shell,
  `sudo`) against the record, **regardless of its state**. An empty result at `creating`
  permits writing `ready` durably;
- **readiness** — the record `ready` and conformance to the intent. Only it admits the first
  process as `df-build`.

**The user and group record is a set of attributes** (rev 8, r6). On macOS the record is created
by separate `dscl` commands: first the record itself, then one command per attribute
(`Password`, `UserShell`, `IsHidden`, `PrimaryGroupID`, `NFSHomeDirectory`, `UniqueID`; for
the group — the record and `PrimaryGroupID`). An interruption between them leaves a **partial record**.
On Linux `groupadd` and `useradd` write every record as one line of one file; the `shadow`
line is not part of the intent (`df-build` has no password). The attributes and their values are given by
the intent (`ACCOUNT_ATTRS` of the plan), the order is data of the plan.

A retry at `creating`:
- there is no record → create with the recorded UID/GID;
- the record exists, every **present** attribute equals the intent → write the missing ones one
  at a time. The intent makes the partial record its own: the name did not exist when the intent was written, and
  only root can create records;
- a present attribute with a different value, another name with the same UID or GID — a refusal, as
  for a foreign account.

**The boundary of the OS primitives** (named, not proved): every command `dscl`, `dseditgroup`,
`groupadd`, `useradd` is atomic and durable on completion; an interruption falls between
commands. Acceptance checks the partial states by a stop between commands (Task 13
of the plan), not inside a command.

**The home directory is created whole under a temporary name** (rev 8, r5). Otherwise a crash between
`mkdir` and `chown` leaves a root directory in place of the home one, and a retry refuses, as for
a foreign one. The protocol:
- before the intent is written both the home path and the reserved name
  `<parent>/.df-build-home.creating` must be absent, otherwise a refusal (a foreign directory);
- root creates a temporary directory `0700` (`O_EXCL`), gives it to `df-build` (`fchown`),
  syncs it and renames it to the home path **without replacement** (macOS
  `renamex_np(RENAME_EXCL)`, Linux `renameat2(RENAME_NOREPLACE)`; unavailable — a refusal), then
  syncs the parent;
- a retry at `creating` removes an **empty** directory at the reserved name and creates it
  anew. The intent makes it its own: the name was absent when the intent was written, and the parent
  (`/Users`, `/home`) is writable only by root. A non-empty one is a refusal;
- an existing home path is accepted only if it matches the intent (the owner is
  `df-build`, `0700`, not a link). Otherwise a refusal — a foreign directory is not appropriated.

The accepted home directory — created now or found by a retry — is settled before
`ready` is written: in the first case by the sync of the parent after `rename`, in the second — by
`settle_on_acquire` (rev 8, r6).

The model `r18-local-check/account.py` (both OSes): all interruptions of the process and crashes of the OS up to four
in a row reach `ready` with a settled home directory, including after an interruption
between any two commands of the user record. Rejected are: a foreign home directory (including
one owned by root); a foreign object at the reserved name; a user record before
the intent; an attribute conflicting with the intent. The twins reproduce: the protocol of r4 (`mkdir`
of the home path, then `chown`) — the refusal from r5; without the settling at acquisition — `ready` without
a home directory after a crash of the OS (r6); a partial record treated as foreign — a refusal to our own account
(r6, macOS).

**Unfinished installation** (`/var/lib/df/install/pending.toml`, root, `0644` — like
`install.toml`, whose text it carries; Task 9). The file is created under the lock before the first
change and contains:
- `run_id`;
- the id of the new release;
- the full text of the future `install.toml` and its hash;
- the id of the release to which `current` pointed before the start.

The text and the hash are one value: the hash of the parsed text and the text rendered anew must
match the recorded ones, otherwise a refusal `pending` (Task 9). It is removed by the **last** action
of the installation — after `launcher` and the write of `install.toml`. A retry under the lock:
- `current` = the id from `pending.toml` → continue the loop with the same id, regardless of the requested
  configuration (a different requested one is written to the journal as a warning); if this release
  is damaged — a refusal (§3.8 "Damage under an unfinished installation");
- `current` is on the former release, the requested configuration matches → continue with the same id;
  if the release of `pending.toml` is registered and damaged — a refusal before the preparation steps and the network
  (ibid.);
- `current` is on the former release, the configuration is different → a **rollback**: an unregistered tree
  is cleaned up, a registered one stays inactive, `pending.toml` is removed, then
  a new installation begins. Before any removal the rollback requires that `/opt/df`, `releases/`, `staging/`
  and `admin/` pass the trusted-path policy (§3.10; an absent directory — by
  the nearest existing ancestor), otherwise a refusal `trusted-paths`. The rollback does not depend on the network or
  on the account: the cleaner as `df-build` is run only if the account is ready, otherwise a refusal before
  the cleaner is run; the steps of the route before it (the removal of root's root directory by `remove_own_tree`) could
  have been performed by this moment, and a retry repeats them idempotently (Task 9);
- `current` is neither on the id from `pending.toml` nor on the former one → a refusal `pending`, the human decides;
  the refusal names both ids.

**Consistent reading** (rev 8, r3).
- **Writers** (`init`, `install`, `models set`, `cli set`, `roles setup`) take `flock` on `/var/lib/df/install/lock`
  (root, `0600`) exclusively for the whole time of the command. Busy — a refusal "another
  administrative operation is running", without waiting.
- **The generation counter** `/var/lib/df/install/generation` (root, `0644`, an integer). A writer
  makes it odd before the first change of the shared state (`current`, `/etc/df/*.toml`, `pending.toml`,
  `releases.toml`), and even after the last one. Both writes are atomic. A crash
  leaves the number odd until the completion or the rollback of the installation.
- **Readers** — all other commands, with root and without — do not take the lock and do not
  delay the installation. The snapshot is read like this: the generation `g1` (odd — "an
  administrative operation is running or was interrupted"); then all parts of the snapshot — `current`, its record, `install.toml`,
  `models.toml`, the presence of `pending.toml`; then the generation `g2`. The snapshot is valid only at
  `g1 = g2`; otherwise a retry, after three attempts — "state is changing". The counter only grows,
  so a read "A, then B, then A again" is not taken for a consistent one.
- **The result of a read is typed** (rev 8, r4): a **stable snapshot** or a **transitional
  state** — an odd generation or `pending.toml` seen by the reader. The command entry
  passes the result as is, and the command decides: `doctor` prints the transitional state
  (level 1 is not reached; in `--json` — structurally) and does not rely on the parts of the snapshot,
  the other readers refuse with an instruction. The entry finds the code of the command in the same way in both
  cases: `current` → the record → the digest of the administrative code (§3.9). Registry records are not
  removed, and `current` changes atomically, so this chain does not require a consistent
  snapshot.
- A writer reads the same snapshot under its lock.
- **The snapshot is complete and immutable.** The command entry (§3.9) reads it whole and passes it
  on together with an explicit call mode: writer, reader, bootstrap. No part
  of the command re-reads parts of the snapshot. The rule concerns the snapshot of the shared state at the entry.
  A writer under the exclusive lock changes the state itself, and the automaton reads the facts
  anew after every action (`read_facts`): this is a read of its own changes, not
  a re-read of the snapshot. How it is built (Task 9): the text of `pending.toml` is not part of the snapshot
  (only its presence); the writer reads it itself exactly once right after the snapshot
  (`read_pending`), and a discrepancy with the presence in the snapshot is a refusal `snapshot`. Parts of the snapshot
  inside the command are read only by the reads of the automaton under the lock — `read_facts`, `settle`,
  `settle_on_acquire`, the route conditions and the refusal "registered" (`_refuse_registered`),
  `register`, `activate`, the choice of a new id (`next_release_id`), the Python of the command for
  `launcher` (`_registered_python`), the refusals of I9 (`_refuse_damaged_pending`, `_backstop` —
  §3.8) — and its own writes (`write_atomic`, `remove_durably` check their target).
  The list is reconciled by the test `test_main_rereads_nothing`; a reader reads not a single part.
- **Consumers get parts of the snapshot by value** (rev 8, r5): the check of the administrative
  code — the registry record (`admin_digest`), not the path to `releases.toml`; models — the parse of
  the snapshot's `models_text`, not the path to `models.toml`. File loaders remain only at
  the boundary where the snapshot is obtained and in the paths of the writer.

While `pending.toml` exists, all commands except `install`, `doctor` and `init` in the absence of
`install.toml` refuse with the instruction to finish `darkfactory install` ("incomplete installation: finish with darkfactory install"). `init` with
`pending.toml` is a retry of the interrupted first installation (rev 8, r7): the same configuration
continues it, a different one rolls it back (`recover_pending`). With an existing `install.toml` `init`
always refuses. `doctor` shows the transitional state, and level 1 is not
reached.

**The installation journal** `/var/lib/df/install/journal.jsonl` is audit only. It belongs to root, and
`df-build` cannot mark a step as done. Not a single decision — whether to do a step, whether
level 1 is reached — is taken by the journal.

A step that requires an external action (create an account, authorize with the model provider,
install the App) stops `init` with an instruction and continues at the next launch.
`df` does not create GitHub accounts and does not enter passwords.

### 3.4. Boundary of the execution chain

Execution dependencies on paths changeable by agents or by the builder are forbidden. System
libraries and **approved** system CLIs (the list is in `install.toml`: `git`, `gh` are not
used by roles with the human's credentials, and so on) are admitted outside the release. An approved CLI,
the target of its link and its native dependencies pass the trusted-path policy (§3.10).

Checked are: the interpreters and the `shebang` of all entrypoints; the loading of native libraries
(statically: `otool -L` / `readelf -d`, without running the checked file; `ldd` is not applied;
the loader variables `DYLD_*`/`LD_*` are cleared by the launcher); the disabling of
user-site and the absence of extraneous `.pth`; the `PATH` of the launcher. The check of `sys.path` is performed
by running the release interpreter **as an unprivileged role** (such a check itself executes release
code and must not run as root): without `-I` (but with `-P`) and with `-I`. `-P` does not put the working
directory (the builder's home, writable by `df-build`) into `sys.path` — otherwise a module from there would forge the answer
of the check; the run without `-I` still measures the behaviour of `pyvenv.cfg` and `site`. An empty
element of `sys.path` is a refusal (Task 8, security review).

*The layout of the environment* (owner decision 22.10, stage 1 Task 8). In the supported layout
of the environment the following are forbidden:
- an automatically imported `sitecustomize` (a module, bytecode, an extension or a package) in
  any directory of the `sys.path` of the release interpreter: the `site-packages` of the environments and the tree
  of the managed Python of the release (stdlib, `lib-dynload`);
- `._pth` files, which affect the initialization of Python, — where CPython reads them at start:
  next to the executable file of the environment (`venv/*/bin`), to the base executable file and to
  the libpython of the managed Python of the release;
- `python3XY.zip` in the `lib` of the managed Python: CPython puts it into `sys.path`, although uv does
  not create it. The check of `sys.path` accepts this element only as absent (Task 8,
  R40/F5);
- other files that getpath reads at start and with which it replaces the computation of
  `sys.path` (review of Task 8, round 1; probes on the managed CPython 3.12.13): at `home`
  (`python/<key>/bin`) — `pybuilddir.txt`, `Modules/Setup.local` (the signs of a build tree) and
  `lib/` (the search for the prefix starts from `home`); `pyvenv.cfg` next to the base Python
  (`python/<key>`). `python/<key>/bin` is an allowlist of the names that the managed
  CPython of `uv` installs; another name is a refusal. The getpath landmarks `lib/python3.X/os.py`
  (a regular file) and `lib-dynload` (a real directory) are mandatory: with another type the search goes further.
  The full list with the reader of every file is `STARTUP_FILES` in `df/boundary.py`;
- the **structural rule** (review of Task 8, rounds 2–3): getpath searches for the landmarks
  (`search_up`) by `dirname` upwards to `/` from two starts (probes): the prefix
  (`lib/python3XY.zip`, `lib/python3.X/os.py`) — from the real directory of the base
  executable file, the exec_prefix (`lib/python3.X/lib-dynload`) — from the **lexical**
  directory of the target of the link `venv/<r>/bin/python`; with a copy of the interpreter instead of a link both
  traversals go from `home`. The starts are pinned by the exact text as `uv` writes it:
  `venv/<r>/bin/python` is a link with the text `<release>/python/<alias>/bin/python3.X`,
  `python3` and `python3.X` are links with the text `python` (a copy under any of the three names is
  a refusal; another name `python*` by `casefold` in `venv/<r>/bin` is a refusal), `home` is exactly
  `<release>/python/<alias>/bin`, the alias link `python/cpython-3.X-<triple>` — with the text
  `<release>/python/<key>`; another text is a refusal, even if it resolves to the same place. Then
  every directory of both traversals inside the release is `python/<key>/bin`, `python/<key>`,
  `python/` and the root of the release; each contains only names of the allowlist with a pinned
  type (a measurement of uv 0.11.23 on macOS and Linux); another name or type is a refusal. The root of the release admits `src`, `venv`, `python`,
  `release.json`; a stage that adds a new name to the release extends the list. The probes: `lib/` with
  `python312.zip` and stdlib in `python/` or in the root of the release moved `sys.base_prefix` there and
  executed `sitecustomize` under `-I`. **Boundary:** above the root of the release the chain passes
  `/opt/df/releases`, `/opt/df`, `/opt`, `/` — root directories not writable by the builder
  (§3.10); their content is a prerequisite, not a subject of the check. On a build with a known
  libpython (Linux) the search also starts from `python/<key>/lib`: the name `lib` is forbidden there
  (a measurement of Task 13: the interpreter `cpython-3.12.13` of PBS on Linux is not linked with libpython, so
  for it the ban is stricter than necessary; it stays).

This is a list of the **known** start mechanisms. The files of the interpreter themselves (`site.py`,
stdlib) are not reconciled (§3.5, the provenance of the interpreter): start code in them will not be detected by the check
of `sys.path` — its answer is given by this very code.

The check of `pyvenv.cfg` (`home` inside the release, `include-system-site-packages = false`)
is mandatory and covers both places where CPython looks for it: `venv/<r>/pyvenv.cfg` (exactly one
`home` and one `include-system-site-packages`; getpath splits lines by `\n`, `site.py` — by
`\r`, `\n` and `\r\n`, so `\r` outside a pair `\r\n`, other line breaks and control
characters, except the tab, are a refusal: both programs see the same lines) and the directory of the executable file `venv/<r>/bin`,
which `site.py` reads first, — there must be no file there (R40/F4). Paths (`home`, the links
`bin/python*`, the elements of `sys.path`) are compared after resolution inside the release tree:
`uv` names the managed Python through its link to the minor version.

*Native files* (Task 8, R40/F9). For every Mach-O/ELF of the release
`LC_DYLD_ENVIRONMENT` and a loader outside the system directories are forbidden. Every search path after
the substitution of its own directory (`@loader_path`, `$ORIGIN`) lies inside the release or in the system
directories. `@executable_path` is admitted only for the base interpreter
(`python/<key>/bin`): dyld binds it to the main program, not to the file. A dependency
is resolved inside the release through its own search paths or into the system directories.

*Python without Tcl/Tk* (owner decision 25.10, a finding of Task 13: on Linux the rule above refused
python-build-standalone `cpython-3.12.13-linux-x86_64-gnu` — `libtcl9.0.so` and
`libtcl9tk9.0.so` have the search path `/tools/deps/lib` outside the release, `_tkinter` depends on them). The release
ships the managed Python without Tcl/Tk; the rule of native files does not change. The conditions:
(1) what is removed is an explicit list with the version in its name (`TCLTK_REMOVED_3_12_13`, a measurement of 25.10 on `uv`
0.11.23 for both keys), the same in composition on both OSes, without removal by the pattern "*tk*":
`tkinter`, `_tkinter`, `turtle`, `turtledemo`, `idlelib` and its launchers `bin/idle3*`,
the libraries `libtcl9.0`/`libtcl9tk9.0`, the script directories `tcl9`, `tcl9.0`, `tk9.0` and the Tcl
packages `itcl4.3.5`, `thread3.0.4`; an entry of the list that is absent in the installed Python is a drift
of the list and a refusal of the build (`rm` without `-f`) with a demand to re-measure the list, a Python of the profile without
a measured list is a refusal when the profile is read, before any change of the host; (2) `df-build` removes it by a build step right after `uv python install`, before
the environments and before `seal`; root checks the artifact as usual; the global cache of `uv` and
the administrative Python (§3.9) are not touched; (3) the whole remaining tree is subject to the rule above —
Tcl/Tk is not excluded from the check; a file that depends on what was removed is refused by the same check, and a new
refusal on Linux after the removal is a new finding, not a reason to extend the list; (4) acceptance — a clean
installation on both OSes and a check of the base capabilities (`ssl`, `sqlite3`, `ctypes`, `venv`,
the entrypoint of the pin); `import tkinter`/`turtle` does not work in the Python of the release — a limitation of the delivery
of v1.

**The inventory of entrypoints** (rev 8, r1).
- The expected set is `[project.scripts]` of every member with a package. Root reads it as data from
  its trusted checkout by SHA (§3.5). Members with `package = false` (now `devtools`,
  `discovery-toolkit`) have no expected scripts.
- The absence of an expected entrypoint in the environment of a member is a refusal.
- Every executable file in the `bin/` of the environments belongs to exactly one class:
  - native (the Mach-O/ELF magic) — the linkage check;
  - a script with `#!` — the interpreter is exactly the `bin/python` of its environment, in one of the two
    forms that `uv` writes (R40/F1, F2): the direct `#!<release>/venv/<r>/bin/python` or, with
    a path longer than the threshold of `uv` (a constant of `uv`, not a kernel limit: a measurement of Task 13 on `uv` 0.11.23,
    both OSes — a path of `bin/python` up to 124 bytes is direct, from 125 — a trampoline), the sh trampoline
    `#!/bin/sh` + `'''exec' '<release>/venv/<r>/bin/python' "$0" "$@"`. The reconciliation is byte by byte;
    another path, `/usr/bin/env` and other forms are a refusal. The links `bin/python*` lead to the base
    interpreter of the release;
  - anything else is a refusal.
- The move check runs the **whole** expected inventory with `--help`, regardless of the kind
  of `shebang`.

### 3.5. Release: identifier and digest

- **The directory identifier** `<id>` is `<manifest_sha[:12]>-<platform>-<n>`; it is a name, not
  a proof.
- **The release digest** is a canonical algorithm: a traversal of the tree in the lexicographic order of paths;
  for every element — the relative path, the type (file/directory/link), the significant modes (executability),
  the SHA-256 of the content or the target of the link. `release.json` is not part of the digest (no self-reference).
- **`release.json`**: `manifest_sha`, the profile, the SHA of every repo, the platform and the architecture,
  the SHA-256 of every lock file, the digest. The builder's claims are stored with the note "declared":
  - `python_declared` — the answer of the release interpreter at the move check;
  - `uv_version_declared`;
  - `distributions_declared` — the name, the version and the **identity of the source** by the metadata
    of the environment.

  The claims survive a new process (Task 9, I4): root cannot obtain `python_declared` anew
  without executing release code, so it is stored in the intake mark starting from
  `verified` (canonical JSON, moved into `admin` unchanged, like
  `uv_version_declared`). `distributions_declared` at `register` is read anew from root's
  copy — only data and only after the digest of the copy equals the mark — and matches
  the lists that the composition check accepted. The strength of both does not change: declared.
  A `release.json` sent by the builder lies in the copy until `register` and is not part of the digest;
  `register` replaces it. The mode of `release.json` is `0644`; `lock_sha256` is from the trusted
  checkout, the same value that the source check reconciled.
- **What the installer reconciles and with what strength** (rev 8, r1):
  - *independently*: the sources of every repo equal the tree that root itself obtained by the SHA
    of the manifest (the trusted checkout); the lock files are taken from this same checkout;
  - *as consistency of claims*: "the metadata of the installed packages agree with
    the expected composition of the lock". The set of distributions of every environment **equals** the expected
    composition **by the triple "name, version, identity of the source"** (rev 8, r2). The identity
    of the source is brought to a **canonical form by a separate rule for every kind**
    (rev 8, r3). Both sides of the comparison pass one and the same rule:
    - **`git`.** The canonical triple is the URL of the repository, `subdirectory`, the commit.
      - *the lock* (`source = { git = "<url>?subdirectory=…&rev=…#<commit>" }`): the fragment is the commit
        (40 hex). From the query `subdirectory` (percent-decoded) and `rev`, `tag`,
        `branch` (dropped as uv selectors) are extracted. Another query key is a refusal. The URL of the repository
        is the scheme, the host and the path without the query and the fragment;
      - *the environment* (`direct_url.json`): `url`, a separate field `subdirectory` (absent — `None`),
        `vcs_info.vcs = "git"`, `vcs_info.commit_id`;
      - for both sides: the host in lower case, without a trailing `/` and `.git`, only
        `https`. The example from `devtools/uv.lock` (`plan-fields`) and its installed
        `direct_url.json` gives one and the same triple;
    - **the project root** (`source = { editable = "." }` or `{ directory = "." }`). The canonical
      pair is the absolute path and `editable`.
      - *the lock*: the path is the copy for the build (`~df-build/tmp/<id>/src/<repo>`), `editable = false`,
        because the build runs with `--no-editable`;
      - *the environment*: `url` is a `file:` URI without a host or with `localhost`; the path
        is percent-decoded and does not contain `.`, `..` and double `/`. `dir_info.editable` is absent — that means `false`
        (by the Direct URL specification);
      - another `directory`/`editable`, except the root (there are none in `core`, checked 16.10), is a refusal
        "unsupported lock";
    - **`registry`** — the URL of the index from the lock. The installed metadata do not declare the index, so
      for registry only the absence of `direct_url.json` is reconciled. The statement here is narrower, and
      `release.json` records it as `index: not declared`;
    - another kind of source or a lack of a mandatory field is a refusal.

    This does not prove the provenance of the installed bytes: the metadata, `direct_url.json` and
    the answer of the interpreter are written by the builder. **A named limitation** (owner decision 22.10):
    the composition check confirms that the metadata of the distributions agree with the lock
    (declared); it does **not** prove the absence of extra code or the provenance of every file
    of the release;
  - *not reconciled in v1*: the content of the packages against the wheel hashes from the lock and the provenance
    of the interpreter. This is a **narrowing of the guarantee** only for the unprivileged runtime. Root never executes the code
    and the interpreter of the release (§3.9).
- **The expected composition** is computed from the lock file deterministically. The root is the only package
  with the source `virtual`/`editable`/`directory` `"."`; the traversal goes like this:
  - from the dependencies of the root and the chosen groups of `[package.dev-dependencies]`; an absent group
    is a refusal;
  - a dependency record with a non-empty `marker` is included if the marker is true for the platform
    of the installation and the exact Python version of the profile;
  - `extra = [...]` adds the `[package.optional-dependencies]` of the target;
  - transitively, to a fixed point.

  If a name has several packages, the target is chosen by the `version`/`source` of the dependency record;
  an ambiguity is a refusal. A virtual root (`package = false`) is not part of the composition.

  Supported are a lock `version = 1` with `revision = 3` and markers over `sys_platform`,
  `platform_system`, `platform_machine`, `os_name`, `implementation_name`,
  `platform_python_implementation`, `python_version`, `python_full_version`. The operators are `==`,
  `!=`, `<`, `<=`, `>`, `>=`, as well as `and`, `or` and parentheses; ordering comparisons are admissible only
  for Python versions. Another construct is a **refusal "unsupported lock"**, not a skip. This
  includes:
  - `extra`/`group` in a dependency marker, `conflicts`, another revision of the lock;
  - the keys of `[options]` (resolution settings recorded at `uv lock`);
  - the keys of `[manifest]` outside `constraints`, `overrides`, `excludes`, `build-constraints`;
  - top-level keys outside the known ones.

  The set of admissible lock keys is **one** for this check and for the check of the settings before
  the build (§3.2): the two checks do not diverge in what to consider a setting.
- **`current` is resolved once per operation**: the launcher reads the link, gets the concrete
  path of the release and passes it to the child processes; a switch of the link in the middle of an operation does not
  mix versions. The evidence of an operation contains the id and the digest of the release of the pipeline, as well as the version of the publisher and
  of the pre-check that actually made the decision (§5.5).
- At runtime — only the launch of the prepared environment: without `uv sync`, package installation and
  self-update.

### 3.6. Models

**The choice** is `/etc/df/models.toml` (root). The common values and the human's overrides for
registered products for every model role: `interview`, `author`, `reviewer`,
`executor-review`, `edge-check`, `judge` and those used further. The fields: `harness`, `model`, `effort`
and the significant parameters of the harness. **A significant parameter is admissible only if the trusted adapter
of the harness is able to pass it** — both the probe and the launch get exactly this configuration. Otherwise
it is a schema refusal (rev 8): a parameter that is not passed would make the probe a check of another
configuration. A role is bound to an OS context by a single table common to the probes and the launchers:
`interview`, `author` → `df-exec`; `reviewer`, `executor-review`, `edge-check`, `judge` →
`df-review` (§2.1). While the user of the role does not exist, the probe of this role is "not checked": root and
the human's user are not substituted for it. This is an **explicit replacement** of the former priority CLI > env > product >
machine: a file from a product changeable by an agent no longer changes the choice; an override through env
or flags is impossible in the regular launcher.

- `darkfactory models set` — the human, through `sudo`.
- `darkfactory models list` — the columns: role, harness, model, effort, the source of the setting
  (common / product P), the state of the access check. The catalog of supported models, the list of models from the provider and
  a successful call by a concrete role are **different facts**; the absence of an API for listing models does not
  forbid an explicit model ID.

**Authorization** is each model role's own, in its home directory, by the provider's method
(an API key, a token, a login). A separate paid subscription for every OS user is **not required
by the installer**: shared billing, separate keys or repeated authorization are determined by the provider
and are checked for the chosen profile. `df-publisher` has no access to models.

**The probe** is only explicit: `darkfactory doctor --probe-models [--product P]`. A fixed
trusted adapter from the administrative environment (§3.9) runs the harness on behalf of the role with
a cleared environment and makes a minimal request without
product data (limits of time and of the size of the response). The output of the role is not accepted as a ready statement
"checked": the adapter itself parses the provider's response. The result is written by `doctor` to
`/var/lib/df/doctor/probes/<role>.json`: the time, the requested and the actual (if the provider
reported it; otherwise an explicit "not reported") model ID, the version of the adapter and of the harness, the hash of the significant configuration
of the role, the authorization fingerprint (the modification time and the hash of the authorization file of the role, without the content).
A change of any of these items makes the probe not current. A network error is "access not confirmed",
not "the model is forbidden". The ordinary `doctor` does not run probes, it shows the last result.

**The result of the call and the observability of the authorization are different fields** (rev 8). `outcome = confirmed`
means only one thing: the call at the indicated time succeeded. A separate field `auth_tracking`
takes the values:
- `tracked` — the fingerprint is taken;
- `unavailable: no_file` — there is not a single authorization file known to the adapter. This by itself
  does not prove that a keychain is used;
- `unavailable: unreadable` — the file exists but cannot be read;
- `unavailable: backend_unknown` — the adapter for this version of the harness and platform cannot
  establish which authorization source the harness actually uses. An example is the macOS
  keychain: a readable file next to it says nothing about the real login.

The fingerprint is taken only from the source that the adapter **pinned** for the version of the harness. For
codex this is the store `file`, given explicitly (`-c cli_auth_credentials_store="file"`). An extraneous
readable file does not give `tracked`.

A successful probe with `auth_tracking ≠ tracked` is kept as a historical fact and is shown
like this: "successful probe <time>; authorization freshness not established". **It is not considered
current** and is not enough for level 2 (§2.4). For a role to pass level 2, it must have
an authorization source observable by the adapter. A change of observability in either direction
(the file was there — disappeared, was not there — appeared) makes the probe stale: a stale probe does not
turn into a valid one because there is nothing left to compare the fingerprint with.

**Probe isolation** (rev 8, r1). The adapter runs the harness only in a **confirmed
isolated** mode:
- a neutral `cwd` — the empty root directory `/var/lib/df/doctor/probe-cwd`. Neither it nor
  its parents have project files of the harnesses (`.claude/`, `CLAUDE.md`, `AGENTS.md`,
  `.codex/`, `.git`);
- the user and project configuration of the harness is disabled; MCP servers, hooks and
  tools are not loaded;
- an absent `effort` means the default of the harness **of this version** with the user
  configuration disabled and is recorded as `default`;
- the managed configuration of the machine administrator is not disabled; its admission is described below.

**Admission — before any launch of the harness** (rev 8, r2). The harness is executed only by one
call — the launch of the probe with the argv and the environment that passed admission. **There is no separate
`--version` launch** (rev 8, r4): the version is taken from the profile pinned to the SHA-256
of the executable file. The conditions of admission:
- **the executable file is identified by the SHA-256** of the final target of the approved path. The adapter profile
  is pinned to the triple "harness, platform, SHA-256" and stores the version number, the exact argv,
  the pinned authorization source and the attribute "isolation confirmed". Only
  **single native executable files** are supported (the native build of claude, the standalone binary of codex).
  Script installations (for example, through npm) are not supported: their behaviour is determined by more than one
  file;
- **the managed context is observable and admissible.** The profile lists a closed list of
  the managed sources of this version on this platform: files, MDM profiles, server delivery.
  Every source is marked "observable before launch" or "not observable":
  - an observable source is absent or its hash is in the confirmed set of the profile;
  - a present unconfirmed source or a read error is a refusal before launch;
  - an unobservable source (for example, server delivery of policy) is admissible only if
    the behaviour check established that it is excluded by the **pinned call**: concrete
    elements of argv and environment variables that the adapter always passes (rev 8, r3).
    The condition is stored in the profile as these elements, not as a description. Admission checks their
    presence in the **actually formed** argv and environment of this launch before it, and
    the launch goes exactly with them. A condition that depends on anything else (the authorization method, the account,
    the settings of the organization) cannot be recorded: such a profile is not supported;
- the attribute "isolation confirmed" is set only after a behaviour check on this file:
  sentinel hooks, the user and project configuration and an MCP server do not fire, and
  the request arrives at a controlled local endpoint. The presence of flags in `--help`
  is not considered a confirmation.

A failed admission is "not supported: <reason>", the harness is not executed. The hash of the observed
managed context is part of the probe record, and its change makes the probe stale. `auth_tracking = unavailable`
concerns only the freshness of a call already performed safely and is not a permission for
a non-isolated launch.

**State of v1 (owner decision 24.10, verbatim):** «Task 11 принимается как реализация механизма допуска, выполнения и учёта проб. Claude 2.1.309 и Codex 0.163.0 остаются неподдерживаемыми; харнессы не запускаются. Живая приёмка модельных ролей не пройдена. Изменение гарантии для серверной политики рассматривается отдельно, для каждого харнесса» ("Task 11 is accepted as an implementation of the mechanism of admission, execution and accounting of probes. Claude 2.1.309 and Codex 0.163.0 remain unsupported; the harnesses are not launched. The live acceptance of the model roles is not passed. A change of the guarantee for server policy is considered separately, for every harness"). The behaviour check
(`docs/evidence/2026-10-24-df-probe-isolation.md`) did not confirm the isolation of any harness:
for claude 2.1.309 the server delivery of managed settings is not excluded by the pinned call; for
codex 0.163.0 the user instructions of the role (`~/.codex/AGENTS.md`) reach the request, the built-in
tools are offered to the model, and with a login through ChatGPT the configuration is taken from the server.
Their profiles are pinned with the attribute "isolation not confirmed", and the probe answers "not
supported: isolation not confirmed".

**The run pin** is the whole choice: the harness and its version, the requested model ID, the actual model ID
(or "not reported"), effort, the significant parameters. A change at `resume` is permitted by the human;
the event indicates the step from which the new configuration is in force.

**A coincidence of the models of the author and the reviewer** is a `doctor` warning about the quality of the check; it does not lower
the isolation status and readiness. The independence of the review (a separate launch, context and authority)
is mandatory with any model.

**The limit of the guarantee.** The protected config excludes an override in the regular launcher. An agent with
code execution and its own provider credentials can technically call the provider itself;
a hard ban would require restrictions on the side of the provider or of an intermediary — outside v1.

### 3.7. Schemas of `/etc/df`

Every file has `schema = "df/<name>/v1"`; an unknown schema or key is a refusal.

| File | Key fields |
|---|---|
| `install.toml` | `manifest_repo`, `manifest_sha`, `profile`, the approved system CLIs: `git`, `uv`, `tar` are mandatory (rev 8, r5), without any of them — a parse refusal before installation; the optional `openssl` — mandatory for `roles setup` (the JWT signature by the publisher, rev 9); on an existing installation the key `openssl` is set by `darkfactory cli set openssl PATH` (owner 27.10); the optional `gh` (rev 11, §3.10) — the path in `approved_cli` and the sha256 of the binary in the table `approved_cli_sha256`, the keys are set by `darkfactory cli set gh PATH` (owner decision 04.11), the sha256 is reconciled at every launch |
| `trust.toml` | the binding of the trust root (spec A rev 16 §6.1 item 1): `host`, `df_trust_repository_id`, `df_trust_full_name` (informational), `df_trust_branch`; `approval_policy_repository_id`; the transport — only `public` (v1); the optional `history_gh_config_dir` — the profile of the history token (spec A rev 18 C-1; rev 11: `/etc/df/history-gh`) |
| `releases.toml` | the permitted and the revoked releases (id, digest, the digest of the administrative code `admin_digest` and the exact version of the administrative Python `admin_python` §3.9, the reason of the revocation) — the source for the publisher and the launcher (§5.8) |
| `products.toml` | per product: `repository_id`, `full_name`, the protection profile (`fork` / `write`), `product_app_id`, `product_installation_id`, the machine user, the path of the checkout at `df-exec` |
| `publisher.toml` | the table of roles: UID → the permitted operations (§5.2) |
| `models.toml` | §3.6 |

### 3.8. The level "environment" and the acceptance of stage 1

Level 1 is derived **only from facts**, the journal does not take part in it:
- there is no `pending.toml`;
- `current` points to a record `allowed` in `releases.toml`;
- the digest of the tree on disk equals the record and `release.json`;
- the digest of the administrative code (§3.9) equals `admin_digest`;
- `manifest_sha` and the profile of the release equal `install.toml`;
- the boundary of §3.4 is observed;
- the trusted paths (§3.10) and the account `df-build` (§3.2) pass the checks;
- `/etc/df` is parsed by the schemas.

A release from `releases.toml` whose digest on disk diverged from the record is **damaged**:
- `doctor` reports "broken";
- the administrative command refuses before executing its code (§3.9);
- it cannot be activated, and it is not removed automatically;
- the recovery is a new installation with a new id. The number of a damaged or revoked release
  is not reused; the exception is below.

**Damage under an unfinished installation** (a limitation of v1, owner decision 23.10).
If an unfinished installation already switched `current` to a release found damaged,
the automatic continuation and a new installation are forbidden until a manual restoration of
a consistent state. **A consistent state:** there is no `pending.toml`, and `current` either
is absent, or points to an intact release, or to a registered release whose id
begins with `<manifest_sha[:12]>-<platform>-` from `install.toml` (§3.5). The parity of the generation is not
part of it: an odd generation without `pending.toml` is closed by the command itself, but only in
a consistent state (the warning in the journal names `current`).

The writers (`init`, `install`, `models set`, `cli set`, `roles setup`) and bootstrap check this before the first change and
refuse with the step `damaged`:
- `pending.toml` exists, `current` = its id, the release is damaged;
- there is no `pending.toml`, `current` is damaged and does not agree with `install.toml` (there is no `install.toml`,
  it does not agree with the id, or the release is not in `releases.toml`);
- `pending.toml` names a registered damaged release, and `current` is on the former one
  (the same configuration; a different one is the rollback of §3.3) — a refusal before the preparation steps and the network.

Damage can also appear during a run — it is found by the automaton with the step `damaged` or by
the check after an action (for example, corruption during `launcher` or the run's own
activation). Then the refusal is the same, and `current` and the registry record are read anew as the writer's own
changes: `current` on the release of the run — the first text, otherwise — the third; to the text
`(stopped: <step>: <detail>)` is appended — the step at which the run stopped (Task
9, 9-D1).

The refusal names the id, the state and only the remaining steps. The instruction does not rely on `doctor`:
before Task 12 it does not exist, with damaged administrative code or an unregistered
`current` the entry will not start it, and with an open transaction it shows only the transitional
state. The check is the refusal of bootstrap itself and a read of `current`, `pending.toml`,
`install.toml` and the journal; a repeated launch of bootstrap changes nothing while it refuses.

The manual restoration, as root:
1. save copies of `pending.toml` (if it exists) and of the journal outside `/opt/df`, `/etc/df`,
   `/var/lib/df`;
2. remove `pending.toml`;
3. only if the refusal names it (there is no `install.toml`, it does not agree with `current` or
   the release is not in `releases.toml`) —
   remove the link `current` (`unlink`, the link itself, without a trailing `/`);
4. run bootstrap `install`; if there is no `install.toml` — bootstrap `init` (the configuration
   of the former attempt is `install_text` in the saved copy of `pending.toml`); if `current`
   stays on the former release — `darkfactory install`, and bootstrap `install` — only if
   the command refuses (bootstrap does not bypass a sound command, §3.9).

The order "first `pending.toml`, then `current`" does not let one get into the state "`current` is neither
the new nor the former one". Every intermediate step again gives a refusal `damaged` with the remainder, so
the procedure is repeatable, including after a crash of the OS that brought back a removed file or link.
`current` is not put back to the former release by hand: there is no atomic command for this on macOS,
and there is nothing in v1 to check the integrity of the former release with. The generation, `releases/`, `admin/` and
`releases.toml` are not edited. The damaged release stays in the registry inactive, its number
is not reused.

In v1 a manual release of the lock of an unfinished reinstallation by removing pending.toml
after saving the diagnostic data is admitted. The resulting state does not confirm the completeness
of the former installation. The recovery is performed by a new installation with a new id; the damaged release
is not taken in again. Distinguishing this situation from damage after a completed installation is not
guaranteed.

The second manual release (named, a limitation of v1): the first installation, `current` removed before
`pending.toml`, then bootstrap `init` with a **different** configuration — this is the rollback of §3.3
("`current` is on the former release, the configuration is different"): a registered damaged release
stays in the registry inactive, an unregistered one is removed by the rollback; `pending.toml` is removed by
the rollback — the journal keeps the `run_id` and the id of the rollback, but not the text of `pending.toml`; then comes a new
installation with a new id. The state on disk is the same as with damage before activation, so they cannot be
told apart, and nothing in this order forces one to save the copies (step 1) — this is an out-of-turn manual
action that closes the state together with the evidence.

**The acceptance of stage 1** — on macOS arm64 (a real macOS) and Ubuntu LTS x86_64.

*Installation and recovery:*
- a clean installation;
- a retry of `init` after an interruption at every step and inside every phase of the intake. The retry completes
  the installation, a registered release is not removed, a partial tree is not taken in;
- the ordinary pass without crashes goes through every row of the automaton of §3.3 in order;
- a crash between the switch of `current` and `launcher` or `commit-config` → a retry completes
  the transaction with the same id, and the command is installed;
- the release to which an unfinished installation switched `current` is damaged → `install`,
  bootstrap `install` and `init` refuse before changes, the generation is not closed; after the steps
  of the manual restoration bootstrap installs a new id and does not activate or
  take in again the damaged release; every intermediate step gives a refusal with the remainder;
- a crash between the creation of the account and the mark `ready` → a retry completes it instead of refusing;
  including a crash between the creation of the temporary home directory and `chown`; then a process
  as `df-build` starts with the expected UID/GID. A pre-existing foreign directory at the home
  path is not appropriated. A stop after the creation of the user record and after every
  attribute command → a retry reaches `ready` (rev 8, r6); a pre-existing foreign record and
  a record with a conflicting attribute are not appropriated. An interruption after the `rename` of the home
  directory, a retry up to `ready`, then a crash of the OS → the home directory is in place.
  The ordinary path `absent → creating → ready` passes without substitution of the checks;
- a crash of the process after the `rename` of the new `releases.toml` (and separately — of the last file
  of the command) before the sync of the parent, a retry, then a crash of the OS → `current` points to
  a registered `intact` release, the command exists, `pending.toml` is removed only after it.
  The same at a rollback through the real path `main → recover_pending` (a retry with a different
  configuration): after a crash of the OS no unregistered tree remains without
  `pending.toml` (rev 8, r6), including at a crash of the OS right after the durable removal
  of `pending.toml` by the rollback (rev 8, r7);
- a crash of the process between `rename current` and the sync of `/opt/df`, then a crash of the OS after
  the write of the configuration → `current` and `install.toml` agree;
- a reader and a full transition of the installation, interleaved in a controlled way (including a pause between
  the read of `current` and of the configuration) → the reader sees a consistent snapshot or an explicit refusal;
  a reader without root does not open the lock and does not delay the installation;
- a crash after the actual activation before the journal write → level 1 is reached by facts.
  A forged journal record without `current` does not give the level;
- two simultaneous `init` with different inputs → the loser changes not a single file; two
  simultaneous `models set` of different roles → both records are saved.

*Intake:*
- a substitution of a file in the release after installation → `doctor` "broken";
- a live writer in staging during the copy:
  - a replacement of an intermediate directory by a link;
  - a change of the target of a link;
  - a FIFO instead of a file;
  - a hard link to a root-only file;
  - a kept descriptor of the source;
  - an endlessly growing file and tree.

  The expectation: root opens not a single object of the source (the stream comes from `df-build`; how this
  is observed is below); root-only content does not get into the result; the limits are observed; `df-build` has no descriptor for
  writing into the destination. The result either passes all checks as an ordinary builder's tree, or the intake
  refuses;
- the real producer (`tar` with the OS flags) → the real intake: an empty and a non-empty tree,
  the root entry, long and non-ASCII names, hard and symbolic links → taken in, the digest
  equals the digest of the source;
- a stream with a member `../x`, an absolute name, a link as an intermediate directory, a device,
  a hard link to a file not yet taken in, a root entry that is not a directory or not first,
  an unknown pax key → a refusal;
- the producer went silent with an open stdout; an extended header larger than the limit before the first
  file; a corrupted checksum → a refusal within the deadline, the producer is ended,
  the lock is free after the exit of the command; root's partial copy `0700` stays until
  the next launch (the receiver removes nothing, rev 8 r9–r10), and the next installation
  removes it by the route `copy-partial` (the same configuration) or `cleanup` (a rollback);
- the cleanup of a tree that grows faster than the removal → the quarantine within the budget, the installation
  continues; the writer is stopped → the next installation removes the remainder of the quarantine. Root on
  the whole path of the cleanup does not open or enumerate a single object inside the builder's tree
  (the observation is below);
- links: an exit through `..` in an absolute target, through a chain of links, a loop → a refusal; an internal
  absolute link after the move and the copy is taken in;
- an absent expected entrypoint, a script with a direct `shebang` and a broken `--help` → a refusal;
  a native interpreter without `shebang` is taken in;
- a launch after the removal of the build directory and the cache.

**The observation "root does not open the source"** (rev 8, r5). The Python audit hook sees only
the events of its own interpreter: it misses a read by a native child program as root or by a native
call in a root process, and the check "the sentinel did not get into the result" does not see a read with
discarding. Therefore the observation is **at the OS level, for the whole chain of processes, by
effective UID**: Linux — `auditd` (the rules `-F dir=<source> -F euid=0` on
`open`/`openat`/`openat2`/`getdents64`/`execve`), macOS — Endpoint Security through `eslogger`
(the events `open`, `readdir`, `exec` with a path under the source and `euid = 0` in
`audit_token`). The object of an event is matched with the source by identity (the `st_dev`,
`st_ino` of the objects enumerated by `lstat` before the observation and when a source is added in the course
of the run: `releases/<id>` appears at `fchown`) and by the path as spelled on disk; the chain
of the parents of the source, its spelling and identity are checked at the entry and at the exit (Task 13,
R93/R98). A source is every builder's tree on the path: `releases/<id>` before `seal`,
`staging/<id>/tree`, a tree in the quarantine (`.quarantine/<id>.<n>`; the directory `.quarantine` itself
is enumerated by root per §3.3 item 4 as the pinned parent), the temporary directory in `build_home`
(`build_home` itself is the parent of the source). The coverage — the launch, the classification,
the intake, the cleanup, the quarantine retry. Permitted to root only on the pinned parent:
`fstatat`, `renameat`, `unlinkat` by the name of the tree — these events are not a violation. For
`releases/<id>` before `seal` the source begins with the `fchown` of the transfer (rev 8, r8). The descriptor
opened before it is used by root only for `fchown`, `fsync` and `close`. A repeated opening
of the path after the transfer is a violation, and the twin `prepare-dir-reopen` must give it. A violation is any
opening, enumeration or execution of an object under the source with `euid = 0`.

The negative twins are mandatory on both OSes: a root child through a native program
(`/bin/cat`) reads a file of the source and discards the data; a root process reads a file by a native
call (`ctypes`, `libc.open`). Both must give a violation. The observer is unavailable (no
`auditd`, no Endpoint Security permission) — the test returns "not observed", and the guarantee
is **not confirmed** by acceptance; a PASS by the Python audit hook alone is not counted. The Python hook
remains an additional local control.

The observer is not complete, and this is said (Task 13, R101): the forms that it does not see on the given OS
(a read through a descriptor opened before the observation; `getdents` by a held descriptor on
Linux; an object that `df-build` took out of the observed directories; a change undone between
the checks of the entry and of the exit; a process that detached from the tree of descendants, and others)
are listed in `Observation.limits` and are moved into the evidence verbatim. The guarantee "root does not
open the source" is proved by acceptance only within `Observation.limits`: this is an explicit
limitation of the proof (owner decision 26.10), not an editorial refinement. A loss
of events, an audit rule `never`/`exclude` on the host, an invisible label, a failure of `ps` or
a root process that outlived the observation is "not observed". On macOS the `sudo` of a launch as a role
opens its working directory with `euid = 0`, so the working directory of a launch as a role is
never a builder's tree. This is the duty of the launcher, not of the operator (owner decision
26.10): at stage 1 the working directory is chosen by the installer itself (for the launches as `df-build` —
`build_home`, the parent of the source; a measurement of Task 13-D), at stage 2 — by `df-launch` (§4.2), with a test
of stage 2.

*Boundaries:*
- a pre-existing `df-build` (UID 0, an administrative group, a foreign home directory,
  absence in `accounts.toml`) → a refusal before the first process of the build;
- an approved CLI in a directory writable by `df-build`, a substitution through an intermediate link,
  an ACL with write access for `df-build` → a refusal before execution;
- as `df-build` it is impossible to create, write, rename or remove an object or to change the modes on
  the control objects in the release, the journal and `/etc/df`.

**Positive controls are mandatory.** Every negative test has a paired one:
- a process as the role really started and reported the expected UID/GID;
- the same operation in a permitted place passed;
- the control network address is reachable without the restriction and unreachable with it.

A failure of the infrastructure or of the launch is a failure of acceptance, not a PASS. A broken `run_as` that always
returns a nonzero code must bring acceptance down.

Without created working roles stage 1 confirms the static properties of the installation; the checks on
behalf of the roles are the gate of stage 2.

### 3.9. The administrative environment and the command `darkfactory`

**The name.** The public command is `darkfactory` (rev 8, r1). The name `df` coincides with a standard
OS command (free disk space), so it is not put into `PATH`, and there is no alias `df`.
`df` remains the internal name of the package, of the paths (`/opt/df`, `/etc/df`) and of the schema identifiers.

**Root executes nothing the builder had write access to.** The release interpreter
is built by the builder. A substituted `python` can report the expected version and pass
the unprivileged checks, and as UID 0 do something else. Interpreter flags do not protect
from this. Therefore the administrative code has its own, independent supply chain:
- **the administrative Python** — `/opt/df/admin-python/cpython-<Python of the profile>-<platform>/`.
  It is installed by root with the approved `uv` (`uv python install --no-bin <Python key of the profile>`,
  `UV_NO_CONFIG=1`, `umask 022`) into `/opt/df/admin-python/.staging`; root checks and settles
  the tree and moves it into place with `rename` — a leaf of the route `admin` with its own protocol (rev 8,
  r9). The key is the same as for the build of the release (`cpython-<X.Y.Z>-<platform>`): without `--no-bin`
  `uv` writes a link to the interpreter into `HOME`, without the exact key it can choose
  another build variant on Linux (Task 8a, F1). What `uv` left in `.staging` besides the interpreter
  is removed by the next step of the route (rev 8, r10). Before the move the whole tree
  `cpython-…` is checked, not only the chain to the interpreter: owned by root, no write access for
  group and others, every link is relative and does not leave the tree (Task 8a, F7).
  The prerequisite of the move: the installed Python does not refer to `.staging` — `sys.prefix`
  after `rename` equals the new path, and not a single symbolic link of the tree points into
  `.staging`. The textual mentions of `.staging` that `uv` leaves in `_sysconfigdata` and
  in the `LC_ID_DYLIB` of `libpython` are not read at execution (the interpreter is not linked with
  `libpython`) and are not counted by the check (Task 8a, F8). A prerequisite: `uv` verifies
  the checksum of the download. Both prerequisites are confirmed by a measurement for the version of `uv`
  (Task 8a Step 1: uv 0.11.23, macOS arm64; Linux — the live acceptance of Task 13); for a version
  of `uv` outside the confirmed ones the installation refuses. The directory passes
  the trusted-path policy (§3.10), and `df-build` never had write access to it;
- **the administrative code** — `/opt/df/admin/<id>/df/`. Root extracts the package `df/` from its
  trusted checkout of `devtools` by the SHA of the manifest — the same one by which the sources are reconciled
  (§3.5), not from the builder's tree. Its digest is recorded in `releases.toml` as
  `admin_digest`. Since rev 10, next to `df/` in the same tree lie: the `governance/` modules
  of the import closure of the pre-check (the list — since rev 11 the data `df/precheck_tree.toml`, below;
  the code constant `df/admin_tree.py:54–71` remains only as the list of the legacy pins of 2b;
  the list is reconciled by a test with the AST closure), the files of `contracts/` that they read, and `site/` — **only pure Python**:
  the package `yaml/` from the pyyaml artifact pinned with sha256 in `uv.lock`, and the package `steward/`
  from `src/steward` of the commit pinned in `uv.lock`. There is no build of wheels or of a build backend;
  `*.so`, `*.dylib`, `*.pyd`, `*.pth` in the tree are a refusal; `admin_digest` covers the whole tree.
  This code is executed only by `df-precheck` (§4.1); **root** (the command entry in writer mode
  and any command with `euid = 0`) and the publisher do not import it. The exception of rev 11: a reader
  **without root** (`euid ≠ 0`) for the subcommands of the human's context that need the parsing of the policy
  (`policy preview`, the checks of `setup-repo`, §6.4, §7.2) adds `site/` **to the end** of
  `sys.path` after the same checks of the tree and of `admin_digest` as `precheck serve`;
  the human's credentials do not get to the roles, the code of `df-build` is not executed.
  **The list of the pre-check tree** (rev 11) is data **inside the `df/`** of the pin
  (`df/precheck_tree.toml`: the modules of the closure and the contract files). Installer N copies from
  pin N+1 the whole `df/`, and outside `df/` — only its own list (`df/admin.py:405–500`), so
  a list outside `df/` would not get into the tree with an old installer. The installer reads the list
  of the pin as data (`tomllib`, without executing the code of the pin) and reconciles with it the AST closure
  of the pinned `act_precheck.py` (stdlib `ast`); no file (a legacy pin) — the list of 2b.
  **The completeness check before import:** `precheck serve` (the code of the `df/` of the tree), before adding `site/`
  and loading the program, reconciles the tree with its own `df/precheck_tree.toml`; the check uses
  only modules of `df/`, which any installer copies whole. A shortage is a refusal by name
  ("the precheck tree was built by an installer older than the list … — reinstall the release"), not an import error.
  The refusal is narrowed by protocol: v1 requests (stop) require only the modules of 2b and are served;
  v2 requests refuse at a shortage. The v2 program imports its closure after
  the check. **The update path of a 2b installation:** the 2b installer installs the pin 3a (the modules of 2b and
  `patterns.env` in the pin 3a must remain — an invariant, a test; otherwise 2b would refuse with
  `TreeError`), the tree is incomplete for v2 → stop works, candidate/finalize refuse by
  name, `doctor` (`publisher.precheck`) names the reason; a repeated installation by the code of 3a
  gives a new `<id>` (`release.next_release_id`, `df/release.py:58`) with the full tree.
  An intermediate stepping-stone release is needed only if the invariant has to be broken.
  **A release without the pre-check** (2b Task 5): if the pinned checkout of `devtools` has no
  `governance/act_precheck.py` (releases before 2b, for example the pin of the umbrella profile `core`),
  the administrative tree is only `df/`: without `governance/`, `contracts/` and `site/`, the pins of
  `uv.lock` are not read, the cache `site-src` is not touched; `admin_digest` and its expected
  value are built by the same rule, and `precheck serve` refuses on such a tree.
  The sign is only `governance/act_precheck.py`: closure modules that an old release
  carries for other reasons do not make it a pre-check release. If `act_precheck.py` exists,
  the full set of `GOVERNANCE_MODULES` and `CONTRACT_FILES` is mandatory; otherwise — a refusal
  (`TreeError`) with the list of the missing files, without a silent fallback to a tree of `df/` only;
- **the command** — `/opt/df/bin/darkfactory`. This is a fixed root script, `0755`, which
  runs `<administrative Python> -I -B -S /opt/df/bin/darkfactory-entry.py`. The entry
  file is a fixed stdlib text, it is written by the installer. It does the following:
  1. determines the mode: **writer** (`init`, `install`, `models set`, `cli set`, `roles setup`; only root — takes
     the exclusive lock for the whole time of the command and settles at once, §3.3) or
     **reader** (the rest, with root and without; does not open the lock) (§3.3). The entry
     does not create directories: they are absent — a refusal pointing to bootstrap;
  2. reads the **full snapshot** — `current` once → the id, its record, `install.toml`,
     `models.toml`, the presence of `pending.toml`. A reader — between two reads of the generation
     counter; the result is a stable snapshot or a transitional state (§3.3);
  3. checks that the record is `allowed`; that every directory of the chain `/ … /opt/df/admin/<id>` is
     a real directory (not a link) of root without write access for group and others, and every object
     of `admin/<id>` is a directory or a regular file of root without write access for group and others, without links
     and bytecode (`__pycache__`, `*.pyc`: under `-B` a `.pyc` is read all the same) (then between
     the check and the import the tree can be changed only by root); and that the digest of
     `/opt/df/admin/<id>` equals `admin_digest`. The entry does not read ACL: the mode and the ACL
     of a root object can be changed only by root or by a subject to which `writesecurity`/`chown` was given by an already
     existing ACL entry — and any such entry is itself an ACL, and an ACL makes `A`
     false, so such a tree does not become active (Task 8a, I-1, n-6). The entry checks its own
     interpreter like this: it lies in `/opt/df/admin-python/`, the directories of the path to
     it are real directories of root without write access for group and others, the file itself is a regular file
     of root without write access for group and others. The entry does not walk the stdlib files at every command:
     only root can change a root object after installation, and the whole tree is checked by `A`
     at installation and in `doctor` (Task 8a, M-4). Otherwise — a refusal with an instruction before the import
     of the code; an import error of the checked code (including `SystemExit`) is the same refusal
     (M-2, n-7). The refusals because of `pending.toml` and of the transitional
     state are made by the command, not by the entry, so `doctor` shows them;
  4. adds `/opt/df/admin/<id>` to the beginning of `sys.path`, keeping the stdlib paths
     of the administrative Python, and calls `df.cli` with the mode, the result of the read and the layout
     of its root (Task 14, D2: one root per process). The absence
     of the lock does not determine the mode: bootstrap is a separate explicit mode.

  `-B` excludes the writing of bytecode, `-S` — the processing of `site` and `.pth`, `-I` — `PYTHONPATH` and
  the directory of the script.

  The source of the entry text (Task 8a, M-1; fixed in Task 9): the route `launcher` writes the entry
  from `admin/<id>/df/launcher_entry.py` of the `<id>` being activated, not from the executing `df`
  (the bootstrap checkout or the code of the former release), and `L` compares with the same source.
  The source is opened without following links, only a regular file, no more than 1 MiB, UTF-8,
  exactly one line of the layout root; otherwise `L` is false, and the write is a refusal `launcher`. `L`
  is computed only for a registered `intact` release, and the command names the Python of its
  registry record.

  The root line, the set of keyword arguments of the call of `df.cli.main` from the entry (`mode`, `read`,
  `lock_fd`, `layout`) and the construction of the layout `df.paths.Layout(Path(<root>))` (the module
  `df.paths`, the class `Layout`, one positional `Path`) are a frozen cross-version contract
  (M13; `layout` and `Layout` — Task 14, D2): the code of release N writes the entry of release N+1, and after a crash
  between `activate` and `launcher` the entry of N loads the administrative code of N+1 — another name or
  form of `Layout` gives a refusal of the entry, and `df.cli` in entry mode without `layout` refuses.
  There can be no entry without `layout`: not a single release before D2 was shipped;
- **the link** `/usr/local/bin/darkfactory` → `/opt/df/bin/darkfactory` is created only if
  `/usr/local/bin` passes the trusted-path policy. Otherwise the installer reports the full path.
  `/usr/local/bin` is in both the `/etc/paths` of macOS and the `secure_path` of the Ubuntu sudo.

The code and the interpreter of the release are executed only unprivileged (the move check, stage 2).

**Bootstrap** — before the first activation and for recovery, when the command refuses. The human
runs
`sudo <python ≥ 3.12> -I -B -S <devtools checkout>/df/bootstrap.py init|install …`. The root of the checkout
is determined by the path of the file itself, not by `cwd` or `PATH`. Trust in this checkout and
interpreter is the responsibility of the human: they hold `sudo` anyway. Bootstrap executes only
the installation logic. The administrative code being installed is taken from the pin of the manifest (above), not
from the bootstrap checkout. Bootstrap refuses if the command is sound: there is no `pending.toml`, there is
`current`, its record is `allowed`, `intact` and `L` is true — use `darkfactory` ("command is working (release <id>): use darkfactory").

**Command parsing** (Task 9). The mode that the entry determined (`mode_of` by `argv`) and the mode
that the command derives from the parsed arguments must match; `--` in `argv` and
abbreviations of options are not accepted — otherwise a refusal before any action (code 2). A writer subcommand
requires `euid = 0` before the lock. The exit codes: 0 — success; 2 — a refusal, an error
of configuration or of usage: `darkfactory: <step>: <detail>` for a refusal of a step;
`darkfactory: <message>` for a refusal of the command and a usage error;
`darkfactory: <Type>: <message>` for an error without a step (an error of the tree, of the configuration,
of the manifest, an unsupported lock, an OS error); 3 — a human is needed (the instruction in stderr); 1 —
a program error (a traceback). After installation the command prints the id of the release and the path of the command: the link
`/usr/local/bin/darkfactory`, only if it points to our command, otherwise the full path.

### 3.10. Trusted paths and ACL

**Trusted paths:**
- `/opt/df`, except the content of the directory of the release being built and staging;
- `/etc/df`, `/var/lib/df`;
- the administrative Python and the command;
- every approved CLI, the target of its link and its native dependencies outside the system directories.
  Since rev 11 `gh` is added to the approved CLIs — a copy of the official release of the pinned
  version (the proposal — 2.102.1, the sha256 of the archives from `gh_2.102.1_checksums.txt` of the release),
  which root installs at an absolute path, like `uv` (§3.9, README "Approved CLIs").
  Stage 1 (a decision at implementation, Task 5): native dependencies are admitted only from the system directories; a CLI must have no search paths (rpath/runpath, `@rpath`, `@loader_path`, `$ORIGIN`) — the installer does not model the loader.

**The policy** — for every component of the path from `/` to the object:
- owned by root;
- no write access for group and others;
- **no ACL**: on macOS — not a single entry of an extended ACL (`acl_get_link_np`), on Linux — neither
  `system.posix_acl_access` nor `system.posix_acl_default`.

The impossibility of establishing the fact is a refusal, not "no ACL". A violation is a refusal with the path.

**An absent directory** is judged by the policy of its nearest existing ancestor — it is
not skipped; not a directory (by `lstat`, a link too) — the problem "not a directory". One rule
for the step `trusted-paths` of the installation and for the check of the parents before a rollback (Task 9).

**The step `trusted-paths`** (Task 9) creates exactly this set of root directories, in this order:
`/opt/df` `0755`, `releases/` `0755`, `staging/` `0711`, `staging/.quarantine/` `0711`,
`admin/` `0755`, `admin-python/` `0755`, `bin/` `0755`, `/etc/df` `0755`, `/var/lib/df`
`0755`, `/var/lib/df/install/accept/` `0700`, `/var/lib/df/verify/` `0700`,
`/var/lib/df/install/admin-home/` `0700` (the directory `install/` is created by the writer's lock).
Missing ancestors (for example, `/opt`) — `0755`. The creation and the found directories — by the rule
of §3.3 "Created objects". For `staging/`, `.quarantine/`, `accept/`, `verify/` and
`admin-home/` the mode is reconciled exactly. The step does not repair an existing directory, except in one
case: root's own directory with a mode **narrower** than needed (including one with an inherited
`S_ISGID`) is widened to the needed one — for any directory of the set, for example `0750` of `/opt/df`
becomes `0755`; write access for group and others is never added. A refusal `trusted-paths`
with the paths and the reasons — a foreign owner, write access for group and others, an ACL, any divergence
of the mode at the five exactly reconciled directories; a wider mode without write access for group and others at the other
directories of the set (for example, `01755`) is not repaired and does not refuse.

A limitation of v1 (Task 8a, M-5): on the path from `/` to `/opt/df/admin/<id>` and to the administrative
Python there must not be a single symbolic link, even one owned by root. The command entry
passes only real directories, and `A` refuses in the same way, so that the installation does not end with
a command that does not start. A host where `/opt` is a link (for example, Fedora Silverblue:
`/opt → var/opt`) is not supported in v1.

An installation of a CLI owned by the human (for example, Homebrew in `/opt/homebrew`) does not pass
the policy. `darkfactory` does not change the owners of foreign directories. The refusal reports the supported
way:
- a system CLI (`/usr/bin/git` on both OSes);
- a copy of a statically built binary into a root directory:
  `sudo install -o root -m 0755 <src> /usr/local/libexec/darkfactory/bin/<name>`.

Then the path is pinned in `install.toml`.

**The launch contract of `gh` and `git`** (rev 11; a part of the base launch contract, not a deferred
edit). Any process of `df` (the publisher, the verifier, the processes of the human and of root) runs `gh`
and `git` only at the approved absolute paths from `install.toml`. There is no binary or it did not
pass the check (the trusted-path policy, for `gh` — the pinned version) — a refusal with
the reason, **without a fallback to `PATH`**. The environment of `gh auth token` is an **allowlist**:
`PATH=/usr/bin:/bin`, `HOME`, `LANG=C`, `GH_CONFIG_DIR`, `GH_NO_UPDATE_NOTIFIER=1`; nothing
more — in particular `GH_TOKEN` and `GITHUB_TOKEN` do not reach `gh` (a measurement of draft devtools#693:
both override the profile on both OSes). The `HOME` of the call is a **separate directory**, not the home
directory of the user's login (a measurement ibid.: on macOS with an empty token of the profile `gh` takes
the token from the user's keychain with their real `HOME`, with a separate `HOME` — a refusal);
`gh` writes into `HOME` only `.local/state/gh/device-id`, the write is not mandatory. The environment
of `git` — as for the `git` of the build (§3.2) with the same rule of paths. At present the code does not follow the contract:
`act_trust.history_token` takes the environment of the process minus a denylist and `"gh"` from `PATH`
(`governance/act_trust.py:444,449`); `act_history_snapshot._git` — `"git"` from `PATH` —
items of the 3a plan.

The checks cover all untrusted roles as they appear: at stage 1 — `df-build`, at
stage 2 — `df-exec`, `df-review`.

**The actual access** is checked by acceptance, not by the runtime. On control objects that the test
itself creates in the trusted zone, creation, writing,
renaming, removal and a change of modes are performed as every untrusted role — all must refuse. The paired positive controls
show that the process started with the expected UID and the same operation in its home directory
passes. Real CLIs and configuration are not spoiled for such probes. An accessibility check
(`access(2)`, `test -w`) does not replace an actual write.

## 4. Stage 2 — roles and isolation

### 4.1. Users and sudoers

`df-exec`, `df-review`, `df-publisher`, `df-precheck` (rev 10) are created by an administrative step (`sysadminctl` on macOS,
`useradd` on Linux), without administrative rights. `/etc/sudoers.d/df` is generated by the installer,
checked by `visudo -c` and installed atomically:

| Who | As whom | What (the exact command, the exact arguments) |
|---|---|---|
| the human | `df-exec`, `df-review` | `/opt/df/libexec/df-launch <role> <operation>` |
| `df-exec` | `df-review` | `/opt/df/libexec/df-review-run` |
| `df-exec` | `df-publisher` | `/opt/df/libexec/df-publish merge` |
| `df-review` | `df-publisher` | `/opt/df/libexec/df-publish publish-review`, `/opt/df/libexec/df-publish read-token` |
| `df-publisher` | `df-precheck` | `/opt/df/libexec/df-precheck` without arguments (rev 10); the `Defaults!` of this command: `command_timeout=180`, the logging of input and output (`log_input`, `log_stdin`, `log_ttyin`, `log_output`, `log_stdout`, `log_stderr`, `log_ttyout`) is off — `doctor` checks the effective values |
| `df-exec`, `df-review` | `df-publisher` | `/opt/df/libexec/df-publish record-violation`, `/opt/df/libexec/df-publish perimeter-status` |
| the human | root | `/opt/df/bin/df-run-start` (run registration, §5.8; the administrative environment §3.9, not the release) — through the human's ordinary `sudo` |

The paths in sudoers point to the stable wrapper `/opt/df/libexec/` (root), which resolves
`current` once and executes the release binary at a concrete path. The parameters: `NOPASSWD`,
`NOSETENV`, `env_reset`, a restricted `RunAs`, no wildcard in the arguments, **`!log_output`** for
the publisher's commands (otherwise the sudo I/O log can record an issued token; `doctor` checks
the effective setting on both platforms). The request is passed only through stdin (§5.3).

**Whose code the wrapper executes** (rev 9). `df-publish` and `df-run-start` execute
the **administrative environment** (§3.9): the administrative Python and `/opt/df/admin/<id>`, reconciled
by the `admin_digest` of the record of `current`, — in the same way as the command `darkfactory`. The App key is held by
a process to which `df-build` supplied neither an interpreter nor code. Therefore the publisher
uses only stdlib, and the JWT signature is made by the approved `openssl` (§3.7).
`df-launch` and `df-review-run` execute release code as the role: this is the code of the model roles.

**The pre-check is a separate role** (rev 10). `df-precheck` executes the administrative
environment together with `governance/` and `site/` (§3.9) — code to which `df-build` supplied not
a byte, but with third-party packages. The role does not read the App key, the machine user token, the publisher's files
(`/etc/df/secrets`, `/var/lib/df/publisher`, `/var/lib/df/perimeter`);
it has no sudoers rules of its own; it inherits no descriptors except stdio; it gets no write
tokens. Through stdin the publisher passes it only a narrowed read token of one
product (`contents: read`, `pull_requests: read`) and revokes it after the call; the history
token (rev 11) the role gets **itself** from the profile `/etc/df/history-gh` (the group
`df-history`) through a local `gh auth token` — the history token is not sent between the publisher and
the verifier. The publisher cannot end a process of another UID: the deadline is held by three lines of defence
(§5.4), the publisher's guarantee is the third, its waiting; the `command_timeout` of sudo is configured, but
does not end a stopped command (§5.4, "The limit of the second line").

**The group `df-history`** (rev 11) = `df-publisher`, `df-precheck` and the operator (a human with
`sudo`); `df-exec`, `df-review`, `df-build` are not in it. The group is created and filled by the step
`roles setup`; `doctor` reconciles the membership exactly — an extra or a missing member is "broken".
The profile of the history token is read only by members of the group (`0750`/`0640`, owned by root); an outsider
gets an OS refusal (a measurement of draft devtools#693, both OSes).

### 4.2. The launcher `df-launch`

- The environment is an **allowlist** (the `HOME`, `PATH`, `LANG`, `TZ` of the role and the variables
  needed by the harness per the table of the release); everything else, including `SSH_AUTH_SOCK`, `GH_*`, `GITHUB_*`,
  `DYLD_*`, `LD_*`, `PYTHON*`, the configuration of tools, is not inherited.
- HOME, the configuration and the working directory are the role's; separate working directories of the executor and
  the reviewer.
- Inherited file descriptors are closed (except stdio).
- **Before the first execution of release code** (rev 9): the closing of the descriptors, the reconciliation of the UID of the role,
  the change of `cwd` and of the environment are performed by the administrative code (the entry `darkfactory-entry.py`,
  the subcommand `launch exec`) as the role, then `execve` of the release interpreter.
- **The working directory of the caller** (rev 9): on macOS `sudo` opens it with `euid = 0` before
  any code of the launcher. Therefore the regular entry of the human is the unprivileged command
  `darkfactory launch` / `darkfactory run`, which does `chdir("/")` and closes
  the descriptors before `execve` into `sudo`; a direct `sudo …/libexec/…` from an arbitrary directory is not
  supported.
- `current` is resolved once; the child processes get the concrete path of the release.
- The tools and the code of the launcher are from the release (root), not available to agents for change.

### 4.3. GitHub identities

The accounts and the App are created by the human; `df` checks.

- **The machine user** — the token is at `df-exec` (`~df-exec/.config/df/github-token`, `0600`). Minimal
  rights by the profile: fork — its own fork and the creation of PRs into upstream; write — a collaborator of the product.
  The token type (fine-grained / classic) and the sufficiency of the rights for a PR from a fork are an item of the spike §6.3.
  The check: `GET /user` gives the expected login; the rights on the product, `approval-policy`, `df-trust`
  correspond to the profile (on the trust sources — `push`/`maintain`/`admin` = `false`).
- **The App of the product** — created by the manifest flow; installed only on the product repos; the rights —
  review and merge. The check — JWT → `GET /app/installations` and the rights of the installation; an installation on
  `approval-policy` or `df-trust` is a violation.
- **The trust sources** — public (§2.3); there is no reader App. Who checks which credential —
  §6.1.

### 4.4. Reading of a PR by the reviewer: the operation `read-token`

`df-review` gets read access to the product without permanent credentials: the publisher issues
a short-lived installation token of the App of the product, **itself** setting the `repository_ids` of one
registered product and the rights `contents: read`, `pull_requests: read`; the request cannot
widen the set. The returned rights, repositories and `expires_at` are checked (the standard lifetime is
an hour). The authority of the token is per repository, not per PR or SHA.

The token is passed to the reviewer through the stdout of the protected call and does not get into the publisher's journal,
the evidence, the arguments of processes, saved git remotes and the sudo I/O log (`!log_output`, §4.1).
Git gets the authorization header through the environment (`git --config-env=http.extraHeader=<VARIABLE
NAME>`), not as a value in `-c`: this way the secret does not get into argv. The harness gets the token through
an environment variable only for the time of the reading. Acceptance checks the absence of the secret in argv
(`ps`), in the publisher's journal and the sudo I/O log on both platforms.
A retry is a new issue with a new lifetime; the secret is not kept for the sake of retries.

The choice of the App rather than a read-only PAT is architectural: human credentials are not passed to agents,
and the authority of the App is restricted by the installation.

### 4.5. The acceptance of stage 2

On both platforms, **through the real launcher and `sudo`**:

| Attempt | Expectation |
|---|---|
| `df-exec` reads the App key, the human's `~/.config/gh`, `~df-review` | an OS refusal |
| `df-review` reads the App key, the machine user token | an OS refusal |
| `df-review` substitutes `libexec`, the files of the release, `/etc/df` | an OS refusal |
| `df-review` calls `df-publish merge`; `df-exec` calls `publish-review` | a refusal of sudoers **and** of the publisher (a check of both lines of defence separately) |
| extra arguments, `sudo -E` / preserving the environment | a refusal |
| a substitution of `SUDO_UID` (`SUDO_UID=0 sudo …`) | sudo sets the `SUDO_UID` of the caller: a permitted operation passes on behalf of the real sender, an administrative one (`self-check`) — a refusal (rev 9) |
| a call of a revoked release of the publisher | a refusal with the reason |
| `read-token`: reading of a private product | success; a write, the publication of a review, a merge with this token — a GitHub refusal |
| a change of the head between the request and the action | the merge — a refusal (the server-side `sha`); the review — bound to the old SHA and does not approve the new head |
| an identical repeat of the request | the former result without a second action (except `perimeter-status` and `read-token` — recomputed, §5.6) |
| the same `request_id` with different content | a refusal |
| an indeterminate outcome (a timeout) | the reconciliation with GitHub → a confirmed result or `unknown` |
| `df-precheck` reads the App key, the publisher's files, the machine user token; is called not by the publisher or with arguments (rev 10) | an OS refusal; a sudoers refusal. The row is split into two results (rev 11): **(i)** our file gives exactly what was intended — the parse of `/etc/sudoers.d/df` and of the effective df rules by `sudo -l -U` of every subject (the operator has no rule for `df-precheck`) — PASS/FAIL; **(ii)** the effective rights of the ordinary roles give isolation — an attempt as `df-exec`, `df-review`, `df-publisher` with an argument, the roles have no rules outside df and no membership in `admin`/`sudo`/`wheel`. (i) does not replace (ii). The operator — the administrator of the host — is **outside the promise of isolation**: their (ii) is "not checked, an exception is accepted" and does not become a PASS |
| an outsider user reads the profile of the history token (rev 11) | an OS refusal; members of `df-history` read |
| the verdict of the pre-check is not bound to the request (another head, nonce, digest), a timeout, broken output (rev 10) | a refusal, there is no merge |

## 5. The contract of `df-publisher` (v1)

### 5.1. Purpose

The only **supported** path of the publication of a review and of a merge as the App of the product. This is not
a technical prevention: a machine user with the write right can technically merge itself; the write
profile only detects this (D3 of spec A), the fork profile excludes it by rights (§6.3).
`publish-review` publishes an **agent technical review**, not the human act of approval.

### 5.2. Operations and senders

| Operation | Sender | What it does |
|---|---|---|
| `publish-review` | `df-review` | publishes a review of the App of the product on the PR with `commit_id = head_sha` |
| `read-token` | `df-review` | issues a narrowed read token of the product (§4.4) |
| `merge` | `df-exec` | routing of the PR kind by facts and the check of the kind (§5.4), a merge with the server-side `sha` |
| `record-violation` | `df-exec`, `df-review` | registers a perimeter event (§6.1) |
| `perimeter-status` | `df-exec`, `df-review` | returns the blocking state of the root (`blocked` / `clear` / `unavailable` + events); before the response it completes `pending` if the epoch log is available; does not require a re-check of the violation; idempotent |
| `trust-status` (rev 11) | root (`SUDO_UID = 0`, only this one and `self-check` are administrative operations) | the same computation as `perimeter-status`, without `run_id` and **always** with `op: trust` (§6.1, fresh checks): the identity of the root, the verified SHA of the snapshot, the number of the last epoch, the state, the unverified prerequisites, the findings. Called by `doctor` of level 3 and by `setup-trust` after the binding is written (§6.2). The response is `df/publisher-response/v1` without new top-level keys; root reconciles its schema and that `result.root` equals the binding that root itself read from `trust.toml`; the values go only into the output and the evidence — root does not build paths and commands from the response |

The restriction is double: sudoers (exact commands) and the publisher itself. The publisher checks the actual UID
of the process (= `df-publisher`), then `SUDO_UID` by the table of `publisher.toml`. Trust in `SUDO_UID`
is admissible only with a controlled launch (§4.1): a fixed executable, a restricted
`RunAs`, `NOSETENV`, a cleared environment and the absence of other ways to execute arbitrary code as
`df-publisher`.

### 5.3. Request

Versioned JSON from stdin; up to 64 KiB; a read timeout; a strict schema **per operation**;
unknown fields are a refusal. The common fields of the operations on a PR: `schema`, `request_id`, `run_id` (§5.8),
`repository_id` (reconciled with `products.toml`), `pr`, `head_sha`. `publish-review` adds
`decision` (`approve | request_changes | comment`) and `body` (untrusted text of the model);
`merge` — nothing beyond the common ones (the PR kind is established by the publisher itself, the client does not declare it).
`record-violation`: `request_id`, `run_id`, `root_id` (the expected root — it is checked, it does not
choose: it must match the root fixed in the run record §5.8 and the current binding;
otherwise a refusal — a message of the old root after `--rebind` is not redirected to the new one), `source`
(`approval-policy` or `df-trust` — a role, not an address), `observed_at`, `detail` (untrusted
text). `perimeter-status`: `request_id`, `run_id`, `root_id` (the same checks),
`expected_snapshot_sha` — the SHA of the snapshot of `df-trust` on which the consumer built `Trust` (§6.1:
the agreement of snapshots). **There is no epoch number
in the request:** the number is assigned by the publisher at the registration of the event (§6.1); an unavailable epoch
log **does not cancel the registration** — the event is recorded as unfinished (`pending`) and blocks
until completion. The publisher registers an event only after its own
re-check of the violation, if it can perform it (the form of the history, the App installations); a violation
by a credential of the sender that the publisher does not hold (the self-report of the machine user) is recorded with
a note of the source of detection. A false marker from an agent leads only to a stop (fail-closed),
not to a permission; a marker is never lowered.
There are no paths, commands, URLs, policies, credentials, configs or implementations of the pre-check in the request.

### 5.4. Behaviour of the operations

**`publish-review`.**
1. The publisher itself reads the PR: open, `base.repo` = the product, head = `head_sha`.
2. The body: any sequences resembling service markers (`<!--` with keywords
   of the protocols) are escaped; the service marker with `head_sha` is formed by the publisher.
3. Publication with `commit_id = head_sha`. The GitHub response is checked: the review is bound to `head_sha`.
   If the head changed between the read and the publication, the review stays bound to the old SHA and
   does not approve the new head — this is a property, not an error.

**`merge` — routing of the PR kind (normative).** The kind is established by **the publisher by facts**, not by
a claim of the client. The attributes are mutually exclusive; **the presence of a manifest in the tree is not an attribute of the kind**
(finalize and stop inherit the delivered manifests). The branch templates are from
the `contracts/approval-branches` of the publisher's release (candidate — `APPROVAL_CANDIDATE_TEMPLATE`, finalize
— the same template with `APPROVAL_FINALIZE_SUFFIX`, stop — `APPROVAL_STOP_TEMPLATE` (rev 10:
`stop/{ws_id}-{node}-g{generation}`; the producer of the stop PR uses it too), brief —
`brief/*`).

| Kind | Head branch | Changed paths of the PR (the diff to the base) | Identification of the approval request | Check before the merge |
|---|---|---|---|---|
| candidate of a node | the candidate template (without the finalize suffix) | **the surface of the approval request D16** (the same one that the pipeline checks before the PR, `edge_check/publish.py:surface_violations`): the manifest `review/v1`; the files of the nodes of the approval request; the files of their downstream closure (the cascade `stale` of the same commit); `00-discovery/*` only for W1; `workstreams/<ws>/evidence/edge-check/*.json` of the same `ws` as in the manifest. Any other path is a refusal | the manifest **changed by this PR**; `ws` and the nodes are reconciled with the manifest | `act_premerge`: the human's act on the **final** head (after the evidence commits of edge-check), the mode and the pins from the manifest, the policy, the perimeter |
| brief PR | `brief/*` | the brief + the brief approval request v2 | the approval request changed by this PR | `act_premerge` for the brief (part C) |
| finalize | the candidate template + the finalize suffix | **only** the envelopes `review/v1` | the delivered approval request found by the candidate branch (merged, the delivery facts) | the expected set of envelopes is built from the **delivered** approval request; the form of the envelope commit (`envelope_commit_defect`): exactly these paths, the content = the expected one |
| stop | the stop template | exactly one stop file | the node and the generation from the path of the file and its content (reconciled) | the stop record of the effective generation of the node (spec A §9.1) |

No set of attributes matched or more than one matched — a **refusal** (`refused:
ambiguous_kind`). The publisher computes the candidate surface **with the same code of its release** as
the pipeline (the common function of the surface D16), not with a separate list: a divergence of the pipeline and
the publisher is excluded by construction. The existing `surface_violations` checks the paths of **one
commit** (it includes the manifest of its own approval request since part B, I-1; it admits evidence by
prefix, not only `*.json`, `governance/edge_check/publish.py:85–93`; rev 11: the admission
is narrowed to `workstreams/<ws>/evidence/edge-check/*.json` **both in the pipeline and in the publisher** —
this is a change of the behaviour of the pipeline, named here) — the stage plan separates out a common check
of the permitted paths and
a separate obtaining of the **full composition of the PR** (the diff to the base); a test: an extraneous file in an early commit
with a correct last evidence commit → a refusal; the positive test includes the manifest. The tests: a real candidate after edge-check, W1 and
a re-approval (`stale` downstream) — accepted; an extraneous file in the same PR — a refusal; an approve on
the head before the evidence commit — not counted (D1: the head of the approval request = the head at the merge).
**The source of the bundle directory and of the DAG variant** (rev 11) is the product's record in `products.toml`
(root): the directory template (by default `workstreams/<ws>/spec`) and the identifier of the variant from
the administrative `governance/bundle_dag`; legacy DAG variants are a refusal in v1. The manifest of the PR
does not serve as the source of its own admissible surface (finding stage2b-r1 N5). The common
check of the surface and the final delivery decision are moved out into `act_*` modules with a narrow
closure (at present `governance/edge_check/publish.py` and `governance/act_node.py` pull in `df.*`
and `governance.ops`; `act_premerge` — `act_app_token` → `jwt`, `act_premerge.py:280`) — they are
used by both the pipeline and the verifier. For candidate and brief the human act is mandatory (`act_premerge`). For
finalize and stop the human act is not required (spec A §9.1); the ruleset of the product requires
an approving review, so after the deterministic check of the kind the publisher publishes a review of the App with
a marker of the kind (`finalize-attestation` / `stop-attestation`) on the checked head and then merges.
This is a deterministic attestation of the form, not a model review and not a human act. Compatibility with
D7: `require_last_push_approval` separates the approver from the last pusher (the machine user), not
from the merger; the agent paths of envelopes and stops are outside the human paths of CODEOWNERS (§6.4 item 4) —
the live check of both routes under the ruleset and CODEOWNERS is kept by the acceptance of stage 3b (rev 11:
the stand of 2b was without a ruleset, R15-1; the counting of the attestation by the ruleset is not proved there).

**Two deployments.** (a) **A `df` installation** (this spec): all four kinds are merged only by the publisher;
the fork profile leaves the executor no other merge paths. (b) **The owner's fleet before spec B** (the plan
of part B, Task 15a): the App mode of `merge-pr.sh` — only candidate/brief `review/v1`, finalize and stop —
by the former path of ADR-ECO-011 D5. The rules of (a) and (b) are not mixed in one installation; the table above
is normative for (a).

Common to all kinds: the facts are read by the publisher itself (the App of the product for the product; the trust sources —
publicly, §6.1); the merge with the server-side parameter `sha = head_sha`; the pre-check is not atomic with
the delivery — the final validity of the act is established by the check of the delivery facts per spec A.

**Execution of the pre-check** (rev 10). The checks of the kind (the surface D16 by the full composition of the PR,
`act_premerge`, the expected envelopes of finalize, the generation of stop) are executed by `df-precheck` (§4.1)
with the code `governance/act_*` of the administrative tree — the same as the pipeline. The publisher:
1. itself establishes the product by `products.toml`, the sender, the operation, `run_id`,
   `head_sha`, the branch, the full composition of the PR (the diff to the base) and the kind; for candidate — the state of the root
   by its own journal (`blocked`/`unavailable` — a refusal before the call) **relative to the verified
   snapshot of `df-trust` with SHA X** (§6.1); for candidate and finalize (rev 11) — the identity
   of the merger: `merger_login` = `<slug App>[bot]`, `merger_type = Bot` by its own JWT
   (`app_slug`, `df/publisher/github.py:488`); the bundle directory and the DAG variant — from `products.toml`;
2. calls `/opt/df/libexec/df-precheck` by a fixed command: neither the sender nor the request
   chooses the program, the path or the check; the request (≤ 64 KiB) — into stdin, with a `nonce`, the narrowed
   read token and the state of the root;
3. accepts the verdict (≤ 64 KiB) only as bound to the request (`nonce`, `request_digest`,
   `repository_id`, `pr`, `head_sha`, `kind`; rev 11 — also the `admin_digest` of the verdict =
   the `admin_digest` of the record of `current` of the publisher, otherwise `precheck_failed: binding_mismatch`, and for
   v2 — the `snapshot_sha` of the verdict = X); a timeout, a nonzero code, a broken or unbound
   verdict — `refused: precheck_failed: <reason>`; the perimeter violations from the verdict
   it registers itself (§6.1) and refuses;
4. on a positive verdict and the **final admission** (rev 11, R4: its own observation
   is completed, the findings are registered, invariant I is applied anew to the current state in one
   transaction — §6.1 "Routes and observations") it merges **exactly this** PR with `sha = head_sha`;
   the verdict by itself is not an admission and does not open any other request to GitHub.

**Boundary.** The isolation protects the publisher's secrets (the App key, the journal, the store), but **does not
guarantee the correctness of the verdict** of a compromised pre-check: a substituted steward
or pyyaml of the administrative tree can answer "permitted". This is limited by the pins and
the hashes of the tree (§3.9), the server-side `sha` and the check of the delivery facts per spec A. The attestation
of a checked head survives a subsequent verified refusal (for example, `base_changed`,
`head_changed`, `pr_busy`, a refusal of the repeated pre-check) and attests only the form of the PR on this
head, not its merge. **The residual window of the base tip** (rev 11; evidence 2b §9): `PUT`
pins only the `sha` of the head; a shift of the base tip between the final read (`armed`) and `PUT`
cannot be eliminated — the merge can land on a tip that the pre-check did not see. A shift before the final
read is caught by the repeated pre-check; a change of the base branch — by the reconciliation after the merge (`unknown`).
For candidate the surface "the diff to the base" in this window is computed to the former tip — this is closed
by the check of the delivery facts per spec A (the delivery decision at finalize).

**The merge method** is `squash` (rev 10; a rebase merge is forbidden by spec A, the linear history
of the ruleset rejects a merge commit). **A brief** before part C of devtools — `refused:
brief_precheck_unavailable`. **Candidate and finalize** before stage 3 — `refused:
kind_unavailable_until_stage3: <kind>`: their pre-check requires the `df-trust` binding,
the epoch source and the delivery decision (rev 10). The protocol of the verifier for them is a new
version of the schemas (`v2`): the context of the root, the adaptation of credentials and of the journal, the perimeter violations.

**Protocol v2** (rev 11). The v1 schemas are strict on both sides — the exact set of keys
(`governance/act_precheck.py:233`) and `kind ∈ ("stop",)` (`act_precheck.py:62`,
`df/publisher/precheck.py:47`), — so v1 is not extended: v2 is the new identifiers
`df/precheck-request/v2` and `df/precheck-verdict/v2`, the program chooses the parse by the field
`schema`, the fixed command and the sudoers rule do not change, stop stays on v1. The operations
of v2: `op: merge` (`kind: candidate | finalize`) and `op: trust` (the check of the trust snapshot, §6.1).
A `merge` v2 request carries beyond v1: `expected_snapshot_sha` X (the head accepted by the publisher, §6.1), the head of `approval-policy` P pinned by the publisher (§6.1, K), the state of the root for X, the merger,
the bundle directory and the DAG variant. The verifier calls `load_trust` with a journal adapter on
the data of the request: `status(snapshot)` returns the passed **preliminary** state (without
its own observation, §6.1) **only** if the SHA of the snapshot = X, otherwise
`Unavailable(stale_snapshot)`; `record` puts the findings into the verdict (the publisher
registers them). The derived token of the product is a credential of the verifier, covered by the self-report
of the App installations by the publisher in the same operation (an explicit mode, not a fictitious credential; finding
stage2b-r1 N3); the history token the verifier gets itself (§4.1). The `review_id` of finalize is taken
from the final delivery decision (like `act_node._merged`), not by a search for the current approve
(N7). The verdict v2 carries `snapshot_sha`, the findings and optional diagnostics (the reaping
of leftovers, truncated reasons) — into the evidence, it does not affect the outcome. The deadlines of the lines of defence for v2
(`DEADLINE`, `command_timeout`, `PRECHECK_WAIT`, `REAP_AFTER`) were measured on stop; v2 works
longer — the deadlines are fixed by a measurement on the 3a stand, a change of `command_timeout` is an edit of §4.1.
The rule (owner decision 04.11): M is the maximum of the cold measurement on both OSes; the `DEADLINE` of v2 =
10 × ⌈2 × M / 10⌉ s; `command_timeout`, `PRECHECK_WAIT`, `REAP_AFTER` — `DEADLINE` + 30, + 50,
+ 80 s (the intervals of 2b).

**The state of `merge`** (rev 10, to §5.6). A single model:
1. **The intent** (ordinary, before the first phase) with the verified facts of the PR: the head, its
   repository, the head/base ref, the base tip, the digest of the composition. From it the rule
   "a refusal with an existing state → `unknown`" is in force.
2. **The phases**, each written once before the corresponding action: `attest` (before the `POST`
   of the attestation, with the metadata of the pre-check) → `attested` (the confirmed id of the review) →
   `rechecked.<n>` (only at a shift of the base tip: the repeated pre-check) → `armed`
   (the read of the PR after the ownership is written showed it open with `head_sha` and the verified
   facts; only after it `PUT`) → `put_answer` (only for a definite HTTP response).
3. **The ownership of the PR** is a durable file with the key of the request, created before the final read;
   a request with another key gets `refused: pr_busy` (also when it lost the ownership already
after its own attestation: it did not send `PUT`, the refusal is verified). It is released together with the final
   result of its request; a retry that returned the saved final result
   releases it idempotently; a stale ownership of a request with a final result
   is released at the next acquisition. An ownership without a final result is not
   released by anyone.

The recovery at a retry: the attestation is not found after `attest` → `unknown` without
a repeated `POST`; after `armed` the PR is merged by the App bot with `head_sha` → `done`, merged otherwise
→ `unknown`; the PR is open (any head) or the read failed → `unknown`, the ownership
remains. `PUT` in an operation is sent no more than once: a negative observation
after a lost `PUT` does not prove that it will not be executed (the head can return to
`head_sha`). A definite negative response of the single `PUT` is a verified refusal.
There is no final refusal by a timer; the continuation for a PR with an unestablished merge is
by a new PR after the former one is closed by the producer. A change of the base
branch before `PUT` is a refusal; a shift of the base tip is a repeated pre-check, the last one
is considered decisive. **The prerequisite of the guarantee:** for the served repositories the App performs the merge **only through one publisher** with its durable journal; other scripts, CI and independent instances of the publisher do not use the App for a merge (owner decision 03.11). A merge by the same App bypassing this
publisher is outside the guarantee and can be counted to the request; a merge by another actor is `unknown`. A change of the stop path is only an addition
(`added`) of exactly one file. The timeout of the pre-check is three lines of defence: the internal deadline
of the verifier, the `command_timeout` of sudo, the waiting of the client; the publisher does not send signals to processes of another
UID.

**The limit of the second line** (owner decision 03.11, option (c); 2b Task 10). `command_timeout=180`
in the sudoers rule is **configured** (this is proved by the capture of `sudo -l`), but not a single acceptance row
shows that it fires: a running verifier is bounded earlier by its own deadline (150 s).
It does **not** end a stopped command: when its command is stopped, sudo suspends
itself too, and its timer does not fire (observed on both OSes, CI run 41673160363); the git descendants
of the verifier, which run in their own session, are not ended by sudo either. The publisher's guarantee is
the third line: it returns `precheck_failed: timeout` after `PRECHECK_WAIT`, sending signals
to no one. The remaining processes of the role `df-precheck` (all processes with its real UID, older than
`REAP_AFTER` = `PRECHECK_WAIT` + 30 s; on macOS these can also be launchd agents of this account —
launchd will restart them) are reaped by the next pre-check: `precheck serve`, before loading the program,
sends them `SIGKILL` (except itself and its ancestors; pid 1 is never a candidate; an account with UID 0 is
not a role: the reaping refuses by name and kills nothing); a failure of reading the processes or of `kill` is a named
reason in stderr, not a refusal. A killed process lets go of the shared `precheck.lock`, and the snapshot
is removed by the program's own cleanup (an exclusive lock without waiting; the snapshot of a live
launch, which holds the lock as shared, is not touched; an unremovable snapshot is a message in
stderr, not a refusal). `doctor` shows such processes (`roles.precheck`: a note at `ok`,
"broken" if the processes cannot be read). A stopped `sudo` (root) and the zombie of the killed command under
it remain until a manual `kill` of this `sudo` or a restart of the host: the role does not reap them, and
they hold no resources (the lock, the snapshot). The chain itself publisher → sudo → the wrapper `df-precheck` →
the entry → `precheck serve` is checked by `doctor` with the row `publisher.precheck` (the final review of 2b):
root on behalf of `df-publisher` runs the publisher's command with a knowingly invalid request without
a token; it is sound only if the program itself refused (code 2, `df-precheck: invalid
request` in stderr). Anything else is "broken" with the reason: a sudo refusal (no rule — repeat
`roles setup`), a program error, a refusal of the entry or of `precheck serve` by name. At runtime
the publisher does not read the stderr of the verifier: the reason `precheck_failed: exit` is visible in `doctor`. The probe
`sudo darkfactory doctor --product` runs the real `precheck serve`, which first
sends `SIGKILL` to the processes of `df-precheck` older than `REAP_AFTER` (230 s); `roles.precheck`
lists them before the probe.

**The operator's procedure at an `unknown` merge** (owner decision 03.11). The ownership of the PR at
`unknown` is kept. The operator:
1. looks at the state of the request: `darkfactory doctor` lists the ownerships of PRs without
   a final result (the product, the PR, `request_id`, the last phase, the time), and
   the evidence of the response names the reason;
2. repeats **the same** request (the same `request_id` and content): the publisher reconciles the facts
   of GitHub; a merge by the App bot with the verified head gives `done`, and the ownership is released;
3. if `unknown` persists and the PR is open — does not merge it manually with the same App and does not repeat
   `PUT` with another tool: this would violate the prerequisite. The PR is closed by the producer or
   the operator; the continuation is by a **new PR** (the new number is not held by an ownership);
4. if the reason is `attestation_not_confirmed` — repeats the operation with a new `request_id`
   (a second attestation on the same head is harmless);
5. does not remove the ownership and phase files manually: an ownership without a final result is not
   released by anyone, and this is a property, not a failure.

### 5.5. Response and evidence

A typed outcome (`done`, `refused`, `unknown`; for `perimeter-status` also
`stale_snapshot`) + evidence. The response schema is `df/publisher-response/v1`: `outcome`,
`reason`, `result`, `evidence` (rev 9). `unavailable` is not an outcome but a perimeter state in
the `result.state` of a `done` response with a reason (`no_binding`, `busy`, `integrity`,
`epochs_unavailable`). The evidence: `request_id`, `run_id`,
the sender, the operation, the PR kind (for `merge`), the publisher's release (id, digest), the version of the pre-check
(for `merge`: the version of the verifier's protocol and `admin_digest`, rev 10), the id
of the review or the merge commit (for finalize and stop — also the id of the attestation); for `merge` and `record-violation` — **`TrustRoot`**: the identity
of the binding (host, `repository_id`, the branch) always, and the SHA of the snapshot and `activation_commit` — if
read; for a `pending` event their absence is represented explicitly with a reason (`unavailable:
<reason>`), without an invented or outdated value. The completion adds the snapshot actually
used, without rewriting the original observation; for events — `event_id`.
Without a binding (stage 2b) there is no identity: the `TrustRoot` of a merge is `{"unavailable": "no_binding"}`
(rev 10). With a binding (rev 11) — the identity always, for **all** kinds, including stop (the code
of 2b writes the constant `no_binding` unconditionally, `df/publisher/merge.py:78,424`, — an item of the 3a plan);
for candidate/finalize — also the SHA of the snapshot X. The evidence names the decisive pre-check (and the initial one, if there was a repeated one);
the metadata are taken from the phases, not recomputed at recovery.

### 5.6. Retries and recovery

- The idempotency key is `(sender, operation, sha256(canonical content of the request))`.
- **Reservation of `request_id`.** The uniqueness scope of an id is the whole installation. The order: a global
  short lock of the id registry → the atomic creation of the record `ids/<request_id>` (`O_EXCL`) with
  the sender, the operation and the digest → `fsync` → the release of the global lock → a lock by the idempotency
  key. An existing record with another digest is a refusal; with the same one — a transition to the reconciliation.
  Concurrent requests with one id and different content get a refusal for exactly one of them
  (a test for the concurrent case is mandatory).
- **The crash protocol of the reservation.** The id record is created in a temporary file, `fsync`, then
  an atomic `link`/`rename` into `ids/<request_id>` and `fsync` of the directory — there is never a partially written record
  under the final name. Unfinished temporary files are removed at start. At
  the reconciliation **the whole binding** `(sender, operation, digest)` is compared; a mismatch of any part is
  a refusal.
- **The intent is written durably before the external action** (`fsync` of the file and of the directory); after
  the action — the result.
- After a crash or a timeout the publisher **first reconciles the fact on GitHub**:
  - a review: the author = the App of the product, the PR, `commit_id`, the decision and the publisher's marker with the key of the request —
    a match of the text is not enough;
  - a merge: the PR is merged **with this head** and by this publisher (`merged_by` = the App of the product) after
    the intent was written; an already merged PR is not automatically declared the result of its request.
  Confirmed — `done`; not established — `unknown`; there is no blind retry.
- A historical response of the journal does not mean that the review is still valid (it could have been
  withdrawn); the consumer reads the facts, not the publisher's journal.
- **The operations of reading the state** (`perimeter-status`) and `read-token` are excluded from the rule "the former result
  at a repeat": they are computed (issued) anew at every call.
- `read-token` is journaled without the secret; a retry is a new issue.

### 5.7. What the publisher is not

It does not execute release code built by `df-build` (rev 9, §4.1). It does not execute arbitrary commands, does not accept arbitrary API requests and paths to executable
files, does not launch models and product code. The publisher runs approved CLIs only
by fixed commands at absolute paths from `install.toml`: `openssl` — the JWT signature (§3.7),
since rev 11 `gh` — only `gh auth token` for the history token under the launch contract (§3.10); neither
the sender nor the request chooses either the program or the arguments. The publisher's code, its dependencies and configuration
are not available to agents for change.

### 5.8. Runs and releases

- **Run registration.** The human starts a run with the command `darkfactory run start`,
  which does `chdir("/")` and calls `sudo /opt/df/bin/df-run-start` (rev 9, §4.2).
  Before the privilege drop **only the administrative environment** is executed (§3.9, rev 8 r2):
  the administrative Python and the code checked by `admin_digest`. Before the drop the release is read
  only as data, and its interpreter and code are started already as `df-exec`: the record in `/var/lib/df/runs/<run_id>.json` — the release (id, digest), the product, the models, the time;
  and the **trust root** (the `root_id` of the current binding); then the **privilege drop** to `df-exec` and
  the launch of the pipeline through the launcher with this release. After `--rebind` the runs of the former root do not
  get operations on PRs from the publisher and do not register events in the new root.
  Before the drop `df-run-start` does not load the harness, the configuration of the product and the product code and does not read
  anything from the home directories of the roles — only `/etc/df` and the release (checked by a test and by the acceptance
  of stage 2). `run_id` is issued by `df-run-start`; the requests to the publisher carry `run_id`.
- **The check of the release by the publisher.** The publisher finds the run in the registry; a run on a release revoked
  in `releases.toml` gets a refusal with the reason; an unknown `run_id` is a refusal. A client
  `release_id` is not accepted as a proof.
- **The limit (one UID).** The processes of one OS user are indistinguishable: an agent of a run on
  a revoked release that executes arbitrary code as `df-exec` can refer to the `run_id`
  of another permitted run. The protection against this is not the registration, but the fact that the publisher
  applies **its own current** pre-check to every request; the revocation of a release stops
  the regular path of the pipeline, not arbitrary code of the same UID. This is said explicitly and is checked
  by acceptance (a regular run on a revoked release is stopped; a reference to a foreign `run_id`
  gives the publisher nothing beyond its own checks).

## 6. Stage 3 — product onboarding

### 6.1. Reading of the trust sources and the self-report by contexts

**The reading of the content** of `approval-policy` and `df-trust` (public repos, v1) — by the transport
of the binding (spec A rev 18 §6.2): without credentials, or with the **history token**, if `trust.toml`
names its profile (`history_gh_config_dir`, rev 11 — `/etc/df/history-gh`). The transport is given by
`trust.toml`, not by the request; the key exists but the token is not obtained or the self-report is not clean — `Unavailable`
without a fallback to anonymous reading. An absence of data is `Unavailable`.

**Who understands the epoch log** (rev 11). The history of the sources and the epoch log are understood only by
`governance/act_trust` (with `act_epochs`, steward, pyyaml) of the administrative tree — in
`df-precheck` or in the human's process without root (§3.9). The publisher and root — only stdlib
JSON/TOML: they reconcile the structured result of the verifier themselves (the schema, the binding to
the request, the identity of the root, the SHA) and do not interpret YAML. There is no second independent parser
of `epochs.yaml` in `df/`.

**The self-report is a separate operation:** it is performed **with the credential being checked**, not anonymously.
The principle: **every process checks the credentials that it holds**, and only their result
is mandatory for its decision.

| Credential | Who holds it | Who checks and how | Where the result is mandatory |
|---|---|---|---|
| the machine user token | `df-exec` | `df-exec`: `GET /repos/{approval-policy}` and `GET /repos/{df-trust}` with this token → `permissions.push/maintain/admin` = `false` (spec A §6.2 b, `act_perimeter.permissions_refusal`) | every decision in `df-exec` (`load_trust`) |
| the App key of the product | `df-publisher` | the publisher: JWT → the App installations and their repos; an installation on `approval-policy` or `df-trust` is a violation | every operation of the publisher (`merge`, `publish-review`, `read-token`) |
| the `read-token` token | `df-review` (for an hour) | derived from the App of the product: covered by the check of the App installations by the publisher at the issue; a self-report with this token on the trust sources is not performed | — (does not give write access by the construction of the issue) |
| the model credentials | the model roles | do not concern GitHub; outside the perimeter of the sources | — |
| the human's credentials | the human | the human at installation (§6.2) and `darkfactory doctor` on behalf of the human | the evidence of the perimeter (§6.2) |
| the history token (rev 11) | the members of `df-history`: the publisher, `df-precheck`, the operator — each gets it **itself** through a local `gh auth token` (§3.10, the launch contract) | the holder with the same token value: `GET /repos/{approval-policy}`, `GET /repos/{df-trust}` → `push/maintain/admin = false` (in `df-precheck` — `act_trust._history_self_report`; in the publisher — stdlib JSON) | every read of the sources with this token |
| the derived token of the product at `df-precheck` (rev 11) | `df-precheck` (for one call, from the publisher) | covered by the check of the App installations by the publisher **in the same operation**; it is not checked by a self-report on the trust sources; `load_trust` gets an explicit mode "a derived credential, covered by the holder of the key" (not a fictitious credential) | the candidate/finalize pre-check |
| the human's temporary PAT for the perimeter check (rev 11, §6.2) | the human | — (read-only, only for the perimeter check by the human); **never** the history token | the evidence of the perimeter |

An absent field `permissions`, a 404, an error — `Unavailable`, without conversion into `false`.
The presence of sufficient `permissions` fields for every supported token type of the machine user
(fine-grained, classic) on a **public** repo without access is confirmed by the spike §6.3; without
confirmation the token type is not supported.

**The check of the trust snapshot — `op: trust`** (rev 11). An operation of protocol v2 (§5.4): the publisher
calls `df-precheck` by a fixed command with the identity of the binding, the `ctx_id` of the observation, the pair (A, H) — the accepted
head A (with its epoch number, the digest of `source.env` and the version of the check) and the observed head H —
for a re-evaluation of a `merge` observation also the pinned head of `approval-policy` P — and
the identifier of the observation (below). The verifier, **stateless**, reads the history by SHA
(`act_trust`: the first-parent chain, the versions of the log, `_checked_epochs`; at present
`read_trust_snapshot`, `governance/act_trust.py:368`, reads the current branch `:375–383` — reading
of the pair by SHA is an item of the 3a plan) and **explicitly** calls `_history_self_report` (`:571`), `_rulesets`
(`:601`), `_rebase` (`:616`), which at present are called only by `load_trust` (`:710–721`). It does not open the perimeter
journal, does not call `perimeter-status` and `load_trust` — **there is no callback,
no cycle**; it writes nothing. The verdict: the binding to the request, the identity of the root, `snapshot_sha` = H,
`accepted_sha` = A, `relation`, the **identity of the context** of the observation (below), a compact
descriptor of `source.env` at H (the digest, the full name and the branch of the policy source,
`bootstrap_activation`, the count and the digest of `POLICY_ADMINS` — not the list itself), the number of the last epoch of H
(if the log is verified), for the route `merge` — the descriptor of the policy ranges (below), the findings
of the history and of the settings, `admin_digest`. The publisher reconciles the schema, the binding, the root = its own binding,
the identity of the context = its own observation, `admin_digest` = its own; it registers the findings itself
(the life cycle is below).

**The trust state: one owner, one invariant** (rev 11; re-check R3 — the class "a known
finding drops out of the mandatory perimeter state" is eliminated by a simplification, not by a new
particular rule). The durable trust state is held **only by the publisher**, in the perimeter
journal `events.sqlite`: the events, the accepted heads (`trust_heads`) and the observations
(`trust_observations`). The verifier **holds no state**: neither a cache, nor a queue of findings, nor
confirmations — every call of it computes the verdict anew from the request and the reads of GitHub.

**The perimeter invariant (I).** While the root has at least one **unfinished observation** or at least
one **blocking event** (the blocking rule is below), the root is not `clear` **on any
route**: `perimeter-status` (both paths), `trust-status`, the pre-check `op: merge`, `--rebind`
(a return to a known root), the admission of a restored database. **Every route capable of
detecting a violation first durably creates an observation** — before the call of the verifier. Below invariant I
is only applied; every rule below refers to it.

**The meta-invariant of conservative completion (K)** (R4). An observation that cannot be completed
by an **exact reproduction of all kinds of findings of its route in the same check context in
which it was created** is completed terminally by a **conservative event**, blocking until
the next epoch, — and never by `clear`. An absent or incomplete trust state —
a changed check context (the binding, the version of the verifier); objects of the pinned inputs
unavailable forever; a restored database; a root first seen after a restoration —
is such a loss. A lost or unreconciled response by itself is not a loss if all
inputs of the route are pinned (below). The second ground of K is the **exhaustion of the supported volume**
with intact and reproducible inputs (`unsupported_size`): an exact completion is impossible not because of
a loss, but because the volume is outside the supported one; its way out is a new root, not the next epoch
("Verdict size"). K does not enumerate cases: any path where an exact reproduction is not
proved is a conservative event. The rules below only indicate where K is applied.
- **The check context of an observation = all immutable inputs that the route reads** (decision
  of the lead 04.11, cancels the former exception of the policy range): the parameters of the binding (`host`,
  `df_trust_repository_id`, `df_trust_full_name`, the branch, the expected
  `approval_policy_repository_id`, the history profile), `admin_digest`, the version of the rules and the **SHA of every
  head of the history that the route reads**: for `perimeter-status`/`trust-status` — the pair
  of `df-trust` (A, H); for `op: merge` — the pair of `df-trust` (A, X) **and** the head of `approval-policy` P,
  up to which the history of the policy source is read (the epoch anchors are derived from the log at
  the pinned X and are therefore also immutable). It is stored in the observation at creation.
- **The identity of the context** `ctx_id` (R5) = the digest (the source route of the observation, the parameters
  of the binding, `admin_digest`, the version of the rules, all pinned SHAs — A, H or X, and P for `merge`).
  **One and the same** `ctx_id` is used at the creation of the observation, deduplication, re-evaluation,
  the reconciliation of the verdict echo and the registration of findings. The route is part of `ctx_id`, so a narrower
  check (`trust-status` (A, A)) never coincides with a wider one (`merge` (A, X,
  P)) and does not complete it: every observation is completed only by its own verdict or by K.
- **The admissible findings — by the source route** (R5), including its re-evaluation:
  `perimeter-status`/`trust-status` — the history of `df-trust` and the settings; `merge` — the same and
  `policy_history_break`. An `op: trust` that re-evaluates a `merge` observation gets the source route in
  the request and **has the right** to return `policy_history_break`; it has no right to `PUT`.
  A finding outside the list of the source route — the verdict is not reconciled.
- **The property of K: a route is reproducible ⇔ every immutable input of it is pinned in
  the observation.** The history up to a pinned SHA is immutable, so the findings of the history (of `df-trust` and
  of the policy source) are reproduced by SHA regardless of the current heads of the branches; the findings
  of the settings — as of the moment of the observation ("Boundary"), a repeated observation is exactly their reproduction.
  All three routes (`perimeter-status`, `trust-status`, `op: merge`) are reproducible.
- **The pinning of P — by the publisher before the call** (a choice between two options: an echo of the verifier with a reconciliation
  is rejected — then the input would be chosen by the verifier, and the observation before the call would not know its own
  input). **The trusted chain** (R5): `approval_policy_repository_id` from `trust.toml` (written by
  root) → the publisher resolves the coordinates **by the identifier** — `GET
  /repositories/{id}` (stdlib JSON) gives the full name and the default branch → the head of this branch is P.
  The choice "by the identifier", not from `source.env` at X: the publisher does not parse the files of the source
  (YAML and env stay with the verifier), and the identifier is an anchor written by root; the default branch
  is legitimate because C-2 requires that the branch pinned in `source.env` be the default branch
  (spec A rev 18), — the verifier reconciles the branch of `source.env` at X with the passed branch, a divergence
  is a settings finding `policy_branch_mismatch` (C-2). The publisher pins (the full name, the branch, P)
  in the observation (`COMMIT`) and passes them in the request; the verifier reads the history of the policy **up to P by
  SHA**, not up to the current head (at present `act_facts.history`, `act_facts.py:166`, reads
  the open epoch up to the current head — an item of the 3a plan).
- **The expected set of ranges** (like `load_ranges`, `act_trust.py:791`): for every epoch of the log
  at X — a closed one `anchor…last_confirmed`, the open one `anchor…P`. The verdict carries the **range
  descriptor**: a list (epoch number, anchor, end) and its digest. The publisher reconciles without parsing
  YAML: the epoch numbers — consecutive 1…E, where E is the number of the last epoch of X from the accepted record or
  a reconciled verdict for X; the end of the last (open) range = P; at a re-evaluation
  the digest of the descriptor = the one recorded in the observation at the first reconciled verdict (the inputs are immutable).
  Otherwise the verdict is not bound.
- **The re-evaluation of an `op: merge` observation** — by the same `op: trust` on the pinned inputs
  (the pair of `df-trust` and the history of the policy up to P): it only **completes or blocks the observation**
  (the findings — by item 3, the outcome — terminal), but **never leads to `PUT`**: the decision about a merge
  is taken only by a new call of `merge` with its own observation, verdict and transaction
  of the final admission.
- **A conservative event** — the source `conservative_completion`, `request_key` = (`root_id`,
  `ctx_id`, `conservative`), idempotent; the epoch — by the rule of the registration epoch below. The outcome of the observation is
  `conservative` (terminal).
- **`unresolved`** — only a temporarily unavailable log or read with an **unchanged** check
  context; the context changed — K, not an eternal `unresolved`.
- **`unresolved` and K for a lost response.** An unreconciled outcome of any route (a timeout,
  a nonzero code, a broken or unbound verdict) — the observation is unfinished and is evaluated anew
  on the same inputs: `unresolved` while they temporarily cannot be read; K — only when they cannot be
  reproduced at all (the binding or the version changed, objects are absent, a restoration).
- **The price of K** (named explicitly): conservative stops of the root remain only in two cases:
  (a) a **real loss of state** — a change of the context with an unfinished observation, the absence
  of objects of the pinned inputs, a restoration of the database; the recovery is an ordinary transition to
  the next epoch by the human; (b) the **exhaustion of the supported volume** with intact,
  reproducible inputs (`unsupported_size`, "Verdict size") — the next epoch does not
  fix it, the way out is a new root (ibid.). A temporary failure of the pre-check does not become a stop of the root until
  the next epoch: while the observation is unfinished, the root by invariant I is not `clear`
  (`unavailable`), and a re-evaluation completes it with an ordinary outcome.

**The identity of the root and `--rebind`.** `root_id` is the stable triple (`host`,
`df_trust_repository_id`, the branch); the other parameters of the binding (`df_trust_full_name`, the expected
`approval_policy_repository_id`, the history profile) are parameters of the check. (a) An unknown root
(no rows in any table) — the first head is checked cold and accepted without a relation;
**but after a restoration of the database** (the attribute `restored` in `meta`, set by the human operation
of restoration — from a copy or with a new database — and never removed; this is **not** the temporary
`admission = restored_pending`, which `df/publisher/perimeter.py:945` moves to `ready`) the absence of a root does not
prove that it is new: every root first seen after a restoration, including
at a late `--rebind`, is admitted by K — a conservative event and a cold check;
(b) a return to a known root (R1 → R2 → R1) — its former accepted head, events and
observations are in force (invariant I); the head must be a descendant of the former A, otherwise a finding; (c) a repeated
binding of the same triple with other parameters — the check is invalidated (the cold path), the history
is kept. The enumeration of the known roots (the admission of a restored database, `doctor`) is
the union of the roots of `events`, `trust_heads`, `trust_observations` and of the current binding; at present
`df/publisher/perimeter.py:917–920` takes only `events` and the binding (an item of the 3a plan).

**The accepted head** is the row of `trust_heads` of the root: the SHA A, the number of the last epoch of the snapshot A, the digest
of `source.env` at A, the version of the check (`admin_digest` and the version of the rules), `row_version`. A change of the version
of the check invalidates the check of A (the next check is cold), but does not erase A.

**Findings of two kinds.**
- **History findings** — pure functions of the pinned inputs of `ctx_id` (the pair of SHAs of `df-trust`, for
  the route `merge` — also P with the range descriptor) and of the parameters of the check:
  H is not a descendant of A by first-parent (a return to a former SHA, another line of history, a force-push);
  an inadmissible transition of the log; the first version of the log against `bootstrap_activation`
  (`governance/act_trust.py:346–364`) with a changed `source.env`. A re-evaluation of the same pair
  gives the same finding **regardless of the current head of the branch**: the verifier reads the history **by SHA**
  (the commits, the trees and `source.env`/`epochs.yaml` at A and at H), not by the current branch. The present
  `read_trust_snapshot` reads the current branch (`act_trust.py:375–383`) — reading of the historical pair
  by SHA is an item of the 3a plan. The objects of H can no longer be read — the finding `history_unverifiable`
  (conservative, blocks by the rule of epochs).
- **Settings findings** — mutable state: rulesets, `allow_rebase_merge`, visibility,
  the self-report of the history token (`_rulesets` `act_trust.py:601`, `_rebase` `:616`,
  `_history_self_report` `:571`; `read_trust_snapshot` itself does not do them, `op: trust` calls them
  explicitly). They are observed **as of the moment** of the call of the verifier and are registered when the publisher
  accepts its response (the limit — "Boundary").

**The life cycle of an observation** (the owner of all records is the publisher):
1. **Creation** — before the call of the verifier, by its own transaction with `COMMIT`: the row (`root_id`,
   `ctx_id`, A, `row_version`, H or X, P, the route). **One unfinished observation per
   (`root_id`, `ctx_id`)** — a unique index over the unfinished ones; deduplication — only with
   an equal `ctx_id`, that is, a provably equivalent scope of the check. The observations of one root with
   different `ctx_id` are independent, invariant I requires the completion of all; they are processed in the order of creation.
2. **Evaluation** — `op: trust` on the pinned inputs of `ctx_id` (the pair by SHA, for `merge` — also P). The response is lost or not reconciled (a timeout, broken,
   unbound) — for a reproducible route with the same check context the observation
   stays unfinished and is evaluated anew at the next call of any route of the root (the same
   pair gives the same history findings); otherwise — K.
3. **Registration of findings** — by its own transaction, **independently of the head advance**: an event for
   every finding with `request_key` = (`root_id`, `ctx_id`, the kind of the finding, the role of the repo) — different P
   (and any different inputs) do not merge into one key (the semantics of `df/publisher/perimeter.py:1030`:
   a matched key is the former event without a new epoch) —
   idempotent (the same `event_id`, no new epoch); the epoch number — the **rule of the registration
   epoch** (R4): E is read under the write lock from the **verified current** snapshot —
   the row of `trust_heads`, if the head of the branch read in the same transaction equals its SHA and its
   check context is the current one (like `record_violation`, `df/publisher/perimeter.py:1021–1034`);
   the epochs of outdated A or H do not serve as a source; there is no such snapshot — `pending`.
   An observation with findings is completed with the outcome **"finding registered"** in the same transaction.
4. **The head advance** (the log of H is verified; for a pair with findings — only after their
   registration by item 3, and the accepted row carries the `event_id` of the finding) — a write transaction
   `BEGIN IMMEDIATE`: the row of `trust_heads` and the **head of the branch** are read anew (the guarantee
   of `df/publisher/perimeter.py:1092–1100` is kept). The row did not change (`row_version`, the SHA,
   the version of the check) and the head = H — `trust_heads` := H (`row_version + 1`), the outcome **"H accepted"**.
   The row changed — the outcome **"superseded"** (for a pair with findings the outcome stays "finding
   registered" — the registration is already committed): the head is not accepted; if H stays the head,
   the next call creates a new observation (A′, H) from the new A′. The head ≠ H — also "superseded".
   **The CAS guards only the advance of `trust_heads`**; the registration of findings (item 3) does not
   depend on it. The acceptance of H with a finding is needed for recovery: the blocking is lifted only by an epoch with
   a larger number (the blocking rule), and the human opens it with a PR on top of H — a descendant
   of the accepted H.
5. **The log of H is not verified** (temporarily unavailable), there are no findings, the check context did not change —
   the observation is **unfinished** (`unresolved`): H is not accepted, by invariant I the root is not `clear`
   (`unavailable`), the evaluation is repeated. The context changed — K.
The terminal outcomes: "H accepted", "finding registered", "superseded", "conservative" (K). The perimeter state
is computed in the same transaction that reads the head and the rows (both paths of `perimeter-status` and
`trust-status`), — by the accepted record and invariant I.

**Routes and observations.**
- `perimeter-status`, H = A, the check of A is valid, the digest of `source.env` at H = the recorded one,
  there are no unfinished observations — the verifier is not called, there is no observation (there is nothing to detect),
  the state — by the events. Otherwise — an observation (A, H) and `op: trust`.
- `trust-status` — **always** an observation (A, H; at H = A — the pair (A, A)) and `op: trust` with
  fresh settings findings.
- the pre-check `op: merge` (candidate/finalize) — before the call an observation (A, X, P) of the route `merge`
  (P is the head of `approval-policy` pinned by the publisher, K).
  **The verdict by itself is not an admission.** The verifier is passed a **preliminary context**:
  the state of the root by invariant I **without taking into account the own observation** of this call (otherwise `load_trust`,
  which needs `clear` to continue, `act_trust.py:655–664`, would refuse because of its own
  barrier). **The final admission** is one write transaction of the publisher (`BEGIN IMMEDIATE`):
  (1) complete its own observation with the outcome of the reconciled verdict; (2) register its
  findings (item 3); (3) apply invariant I anew to the current state — the head of the branch read in
  the transaction = X = the accepted record, there are no other unfinished observations and blocking events;
  (4) only after `COMMIT` — the phase `armed` (§5.4) and `PUT`. (3) is not fulfilled — a verified refusal
  `perimeter_blocked`, there is no merge. An unreconciled outcome — there is no merge; the observation is re-evaluated
  on the pinned inputs (above) and does not produce a `PUT`.
  A crash between the `COMMIT` of the admission and the write of `armed` — there was no `PUT`; a retry passes the pre-check
  anew (a new observation).

**There is no cache — incrementality comes from the accepted record.** The verifier stores no facts: the base
of an incremental check is the accepted head A from the request (the publisher reports A, the epoch number,
the digest of `source.env` and the version of the check of A). With the same version of the check and the same digest of
`source.env` the verifier reads by SHA the version of the log at A and the new links A → … → H and checks
the transitions forward, starting from A → c1; otherwise — the cold path (the whole chain, including the check
of bootstrap). The same base is used by the `load_trust` of the pre-check `op: merge` — a single common code of
`act_trust`.

**The cold path** — the version of the check changed, the digest of `source.env` is different, H is not a descendant of A, the first
head of the root: a full pass, ≈ 6 + 3,5·N requests for N commits of the branch (an estimate by the code of
`read_trust_snapshot`). An estimate of performance (not a normative limit): 2–11 s at N = 2,
11–90 s at N = 30. Availability is not promised by the incremental path: the supported length
of the history (a cold pass ≤ half of the `DEADLINE` of v2 — owner decision 04.11) and the deadlines of v2 (§5.4)
are established by the measurement row of §10 (3a) — a cold pass after an update
of the administrative tree. If it does not fit into the deadline of the pre-check — the 3a plan chooses an explicit
supported volume or a resumable check before the plan is signed.

**Verdict size** (R4, R5). A closed list of kinds of findings, no more than **one per (kind, role
of the repo)** (the role is `approval-policy` or `df-trust`):
- the history of `df-trust`: `not_descendant`, `journal_transition`, `journal_parse`,
  `bootstrap_mismatch`, `source_env_invalid`, `history_unverifiable`;
- the history of the policy source (the source route `merge`, including its re-evaluation by
  `op: trust`): `policy_history_break`;
- the settings (by role): `ruleset_missing`, `rebase_allowed`, `not_public`, `token_write`,
  `policy_branch_mismatch` (only `approval-policy`).
In total no more than 16 admissible combinations "kind × role" (12 codes in the list). The detail of a finding is no more than 512 bytes of UTF-8 (truncation by bytes at
a character boundary). **The mandatory envelope** (R5) is bounded by construction: the binding, the identities,
the SHAs, the numbers, the codes; the compact descriptor of `source.env` — the digest, the full name (≤ 140 bytes), the branch
(≤ 255 bytes), `bootstrap_activation` (40 hex), the count and the digest of `POLICY_ADMINS` — the list is not
passed (4000 names — 88 KiB — give the same few dozen bytes); the range descriptor —
no more than **64 epochs** (≤ 8 KiB). The whole serialized verdict is no more than **32 KiB**, half
the protocol limit of 64 KiB (§5.4); the diagnostics are truncated by bytes to the remainder, the mandatory codes
and fields are never truncated. **An unsupported size** (more than 64 epochs, a branch or a name longer than
the limit) is a typed response of a fixed size `unsupported_size: <field>`: the inputs
are immutable, so this outcome is reproducible and final — the observation is completed by K
(a conservative event), `doctor` names the field. **The way out for `unsupported_size: epochs`** is
a definite human transition, not the next epoch (the log cannot be shortened by an admissible
transition, `governance/act_epochs.py:117`): (1) a new repo `df-trust` with an initial log of
one epoch (the bootstrap order of §6.2); (2) `darkfactory setup-trust --rebind` with the full perimeter
check — the unknown root is accepted cold; (3) new runs — the runs of the former root
do not get operations on PRs (§5.8). The text of the refusal and the `doctor` row name this transition
verbatim. The events of the former root do not block the new one (the blocking is bounded by `root_id`).
There is no queue of findings.

**Fresh checks — who and when.**

| Route | Fresh | Executor |
|---|---|---|
| `perimeter-status`, the fast path (the conditions above) | the head; the self-report of the publisher's history token; the events, the observations | the publisher. The identity and the visibility of the repos, the rulesets, `allow_rebase_merge`, the self-reports of the other credentials — the `load_trust` of the consumer in the same decision (spec A §6.2 b) |
| `perimeter-status` otherwise; **always** `trust-status` | everything above + `op: trust`: `_named` of both repos, `source.env` and the log by SHA, the relation to A, the explicit `_history_self_report`, `_rulesets`, `_rebase` (at present `_rebase`, `act_trust.py:616–631`, checks only `approval-policy`; the check of `allow_rebase_merge` at `df-trust` is an implementation item of 3a) | the publisher + `df-precheck` |
| the pre-check `op: merge` | the full `load_trust` in `df-precheck` from the base A + the settings findings | `df-precheck`; the publisher — the observation and the registration |
A field that is not visible to this credential (spec A: hidden administrative fields) stays explicitly
unobservable — "an unverified prerequisite", not "ok".

**A loss of state** — only together with the event database (one database, one owner): the
"Restoration of the database" below and K apply: a restoration sets the attribute `restored`; a conservative event
is written for every root of the enumeration (including the roots of `trust_heads` and
`trust_observations` only); the unfinished observations of the copy are completed by K (the context of their creation
cannot be reproduced — the database is incomplete); a root first seen after a restoration — by K
(above, "The identity of the root").

**Boundary** (rev 11). The check of the snapshot and of the relation of the heads is performed by `df-precheck`;
a compromised verifier can report a wrong epoch number, a false `descendant` or
hide a finding — like a wrong merge verdict (§5.4 "Boundary"). This is limited by the pins and the hashes
of the tree (§3.9), the reconciliation of the binding and of the identity by the publisher and the check of the delivery facts per spec A.
**The settings findings — as of the moment of the observation.** A temporary removal of a ruleset, a permission of rebase,
a change of visibility or a grant of the write right to the history token, undone before the publisher
registered the response of the verifier, may not get into the journal. This is admissible because all
these settings are changed **only by the administrator** of the trust repo — the agents have neither the write right nor
bypass (§2.3, the self-report), — and a hidden administrative change of the protection by a human is
a trusted prerequisite that the spec does not promise to detect (§0; spec A §6.1, the table
of prerequisites). **The general boundary rule** (R4): a saved snapshot proves the verified
properties of the content and of the graph; **the provenance of a change and the continuity of the protection are proved
only where separate checks are provided.** Examples of what a snapshot of `df-trust` does not
prove (the list is not exhaustive): a properly formed direct push with the protection removed;
a correct multi-commit rebase, if the versions of the log are admissible; correct commits delivered
through bypass; a temporary departure of the branch and a return before the creation of a durable observation; a rollback of
`approval-policy` with `df-trust` unchanged (the accepted head is stored only for `df-trust`;
the limit is acknowledged by spec A §6.1). The reason — the reader of `df-trust` does not reconcile the links of the chain with PRs
(`_chain`, `act_trust.py:298–320`, reads only the parents), unlike the check of the form
of the history of the policy source (spec A §6.1 item 4); the check of the provenance of the links of `df-trust` is
**outside 3a**, a named prerequisite and an item of spec A. A change of
`source.env` or `bootstrap_activation` **outside** the pinned branch does not affect decisions — only
the pinned branch is read; a change **in** it is a commit of the history (above). A change of the default branch of
`approval-policy` (C-2) is a setting, as of the moment of the observation. **The operator in `df-history`** has
the full right to read and take out the history token — this is not access to the status but possession of a copy
of the credential; the exclusion of the operator from the group does not revoke the copies already read — a revocation of access
means a reissue of the token (§6.2). The token is only for reading public repos, so a copy taken out
gives a request quota, not write access. **The service life of a root is finite:** no more than 64 epochs
("Verdict size"); a `--rebind` of the same triple does not reset it (the log is the same); the continuation is
a new root (a new repo or branch) and `--rebind`.

**The operations and their reconciliation** (rev 11):

| Operation | OS user | Credentials | Code | Who reconciles and how |
|---|---|---|---|---|
| `op: trust` | `df-precheck` (stateless) | the history token itself; there is no product token | `act_trust` + `site/`, the reading of the pair by SHA | the publisher — the schema, the binding, the root, the pair = the observation, `admin_digest` |
| `perimeter-status`, `trust-status` | `df-publisher` | the history token itself — the head and the self-report | `df/publisher`, stdlib; the accepted heads and the observations in `events.sqlite`; outside the fast path and always for `trust-status` — an observation and `op: trust` (invariant I) | the consumer (`act_journal_wire`) — the SHA and the number against its own `Trust`; root — the schema and the root (§5.2) |
| the candidate/finalize pre-check (`op: merge` v2) | `df-precheck` | the derived token of the product (stdin); the history token itself | the `act_premerge` core / the delivery decision + `site/` | the publisher — the binding of 2b, `admin_digest`, `snapshot_sha` = X, the merger |
| the stop pre-check (v1) | `df-precheck` | the derived token of the product | `act_precheck` v1 without changes | the publisher — as in 2b |
| `setup-trust`: the perimeter check | the human without root | the human's temporary PAT (§6.2) | `df/`, stdlib REST JSON; the templates — fixed text | the human; what is invisible to the PAT is a permitted unverified prerequisite |
| `setup-trust`: the write of the binding and of the history profile | root | — | `df/`, stdlib; the values — from the human's arguments | a strict parse of what was written; it takes no paths from the responses of the readers |
| `doctor` of level 3 | root | — | `self-check` + `trust-status` | root — the schema and the root |
| `policy preview`, the checks of `setup-repo` | the human without root | the human's credentials — the products and the settings of GitHub; the trust sources — by the transport of the binding (the operator in `df-history`, a separate `HOME` of the call) | the tree with `site/` (§3.9) | the human; the perimeter state — `sudo darkfactory trust status`, bound to its own SHA of the snapshot; a divergence = "incomplete" (§7.2) |

**The table of requests** (mandatory in the stage 3a plan, checked on the stand): every mandatory
request of `load_trust`/`act_premerge` → the credential (or anonymously) → the behaviour at a refusal
(`Unavailable`). Hidden administrative fields (`bypass_actors`, the merge settings) are not
compensated by raising rights: they are checked by the human at installation (§6.2), the runtime applies
the rules of spec A §6.2 b.

**The perimeter event journal** (spec A rev 16 §6.3). The store is a **transactional SQLite**
`/var/lib/df/perimeter/events.sqlite`, which is **opened only by the publisher** (the directory `0700`,
owned by `df-publisher`). Consumers do not read the state of the database: before every decision the adapter
calls the publisher's operation `perimeter-status` and gets `blocked` / `clear` / `unavailable`.
This way there is neither a read without write rights nor a recovery of a hot journal by a reader: the recovery after
a crash is performed by SQLite in the publisher's process at the first opening.

- The journal mode `DELETE`, **`synchronous = EXTRA`** (for `DELETE` it also syncs the directory after
  the removal of the journal: a committed transaction survives power loss); the effective settings
  are checked at every opening; `done` — only after a successful `COMMIT`.
- Every change is one transaction; concurrent writers are serialized by the lock of the database with
  a bounded waiting (`busy_timeout`); exhaustion — `unavailable` of the operation.
- **Integrity:** at every opening — `PRAGMA integrity_check` (full: includes the indexes and
  the `UNIQUE` constraints) and the application invariants (known states, every `transitions` refers
  to an existing event, `registered` has an epoch number). A failure — `unavailable` and an appeal to
  the human. The supported volume — up to 10 000 events per installation (violations are rare); at this
  volume the check fits into the budget of the operation (checked by acceptance); when approaching the limit —
  a `doctor` warning, exceeding it — `unavailable` until the human's decision.
- **Platform prerequisites** (into the stage 2 plan): on macOS — `PRAGMA fullfsync = ON` (otherwise
  the `fsync` of Darwin does not guarantee the write to the medium); the recording of the effective parameters of the connection and
  of the file system; acceptance checks the recovery after a crash of the process. The preservation
  of a committed `COMMIT` at power loss is asserted by the SQLite documentation for
  the chosen pragmas and is not tested in v1 (rev 9, owner decision 26.10; formerly —
  an imitation in a VM with a reset).

**The model.**

| Table | Fields |
|---|---|
| `events` | `event_id`, `root_id`, `request_key` (**unique**: the sender + the operation + the digest of the request; for trust findings — (`root_id`, `ctx_id`, the kind of the finding, the role of the repo), for a conservative event — (`root_id`, `ctx_id`, `conservative`), rev 11), `request_id`, the violated repo (the role and `repository_id`), the source of detection, `observed_at`, `registered_at`, `state`, `epoch` (NULL while `pending`), the provenance of the observation (the SHAs of the snapshots or `unavailable: <reason>`), `detail` |
| `transitions` | `event_id`, the transition, the time, `epoch`, the provenance of the completion, who (the publisher / the human), the evidence |
| `trust_heads` (rev 11) | `root_id` (unique), the accepted SHA, the number of the last epoch, the digest of `source.env`, `admin_digest` and the version of the rules of the check, `row_version`, the time, the `event_id` of the finding or NULL; advanced only by a write transaction with a check of immutability (`row_version`) |
| `trust_observations` (rev 11) | `observation_id`, `root_id`, `ctx_id` (the identity of the full context: the source route, the parameters of the binding, `admin_digest`, the version of the rules, all pinned SHAs), A, the `row_version` of A, H or X, for `merge` — the full name, the branch and P of the policy source and the digest of the range descriptor (after the first reconciled verdict), the source route, the creation time, the outcome (`open`/`unresolved`/`accepted`/`finding_registered`/`superseded`/`conservative`), the `event_id` of the findings or of the conservative event; a unique index (`root_id`, `ctx_id`) among the unfinished ones (`open`, `unresolved`); an unfinished observation is a part of invariant I, a completion without an exact reproduction is K |

`root_id` is the stable identity of the root: `host`, `df_trust_repository_id` and the branch — as separate
columns (no encoding of a branch name with `/` is needed); epoch numbers are compared only inside
one `root_id`.

**The states of an event.**

| State | How it arises | Blocks the decisions of the root |
|---|---|---|
| `pending` | `record-violation` with an unavailable epoch log | **yes**, always |
| `registered(E)` | `record-violation` with an available log — `E` = the number of the last epoch of the root at the moment of the registration; or the completion of `pending` | while the number of the last epoch of the root is `≤ E` |
| — (a mark) | the human: `darkfactory trust marker resolve <event_id>` — an audit mark with evidence | **does not change** the blocking rule: the blocking is lifted only by an epoch with a larger number |

**The operations.**
- `record-violation` (§5.3): idempotent by `request_key` — a retry after a crash finds the row and
  returns the former `event_id` and state, **does not assign a new epoch**; the same `request_id` with
  different content is a refusal (§5.6).
- `perimeter-status`: the publisher itself reads the head of the pinned branch of `df-trust`. If its SHA ≠
  `expected_snapshot_sha` — the response `stale_snapshot` with the current SHA: the consumer reloads
  the trusted context and repeats (a bounded number of times, then `Unavailable`); **the client cannot
  choose an old snapshot** — the publisher accepts only the one matching the current head. At
  a match: if there are `pending` of the root — in one transaction it moves each to `registered(E)` with
  the number of the last epoch of **this snapshot**, then computes the state relative to the epochs of this same
  snapshot. The response carries the SHA of the snapshot and the number of the last epoch; the consumer reconciles them with `Trust.root` and
  `Trust.epochs` (a divergence — `Unavailable`). The number of the last epoch of the snapshot the publisher takes from
the accepted record or from the reconciled verdict of `op: trust` — by the life cycle of the observation and
invariant I (rev 11, above).
**It is not cached** (the state is computed anew; the accepted record is not a cache): every call, including a repeat with
  the same `request_id`, is computed anew; a repeat does not duplicate the `pending` transitions (they
  are idempotent in the transaction), but does not reproduce the former permission (an exception from §5.6, as for
  `read-token`). A request after `stale_snapshot` with a new `expected_snapshot_sha` is a **new**
  `request_id`; a repeat of an unchanged request keeps the id. `stale_snapshot` is a typed outcome
  of the response schema. The adapter of the consumer calls it **before every decision**; the consumer
  cannot write itself. A permanent unavailability of the epoch log is `unavailable` (a correct
  fail-closed); a restoration of availability gives progress without the participation of the original agent.
- The human: `inspect` (viewing), `resolve` (an audit mark); rows are not removed.
- **Without a binding** (no `trust.toml`, rev 9, stage 2a): `perimeter-status` — `unavailable:
  no_binding`, `record-violation` — `refused: no_binding`; events are not registered.

**The blocking rule.** A decision of the root is forbidden if there is an event of this `root_id` in the state
`pending` or `registered(E)` with `E ≥` the number of the last epoch of the root. The state is computed by the publisher
from `events` and `transitions`. An unreadable database or one that failed the check is `unavailable`.

**Restoration of the database** (damage, loss): only the human. A database restored from a copy or
a new one is **not considered complete**: when it is put into operation the publisher, for every known root
of the installation, records a conservative event `registered(E)` with the number of the last epoch at the moment
of the restoration (the source — "database restoration"). The blocking is lifted only by the next epoch,
which the human opens after a check of the perimeter; this way a forgotten event of an outdated copy does not
become a permission.

**The semantics of the moment** is conservative: the epoch is assigned at registration or completion, not
by the time of detection; `observed_at` is stored separately. A detection in E1 with a registration after
the opening of E2 blocks until E3.

**The scope of propagation.** Inside an installation a registered event is **mandatorily**
taken into account by all its consumers (a common database). Between installations (other machines) the limitation
of spec A §6.3 remains: until the human's record in the epoch log of `df-trust` they are not obliged
to stop.

**Operational limits.** Indexes by `root_id` and `state`; `doctor` shows the number of events,
the size of the database and the free space; when a write is impossible (the disk) — an explicit refusal of the operation,
committed transactions are not lost. Archiving is outside v1 (the limit is above).

**Tests:** a detection → the epoch log is unavailable → a revocation of rights → a restart without a change of epoch →
blocking (`pending`) → the log is available → `perimeter-status` → `registered(E)` → a new epoch →
unblocking; a transition of the epoch between the detection and the registration; a retry of `record-violation` after
a crash between the commit of the transaction and the response (the same `event_id`, without a new epoch); two concurrent
different events; two concurrent `perimeter-status` with `pending`; `--rebind` with the same
`approval-policy` and a change of the branch of the root (the events and messages of the old root are not in force in the new one);
an abnormal termination of the writer → the next `perimeter-status` (the recovery in the publisher's
process) → the committed event is in place; a mismatch of an index and a table, a violation of
`UNIQUE`, an unknown state → `unavailable`; a restoration from an outdated copy →
a conservative event for every root; `resolve` does not lift the blocking; a client epoch number
is ignored; a violation of `df-trust` only; exhaustion of space; 10 000 events — within the budget
of the operation; a call of `perimeter-status` through the real `sudo` by both roles.

### 6.2. The trust source and the full perimeter check (`darkfactory setup-trust`)

It is performed once per installation, in the human's context, with their credentials. **The credential of the perimeter
check** (rev 11) is a separate short-lived fine-grained PAT of the human, read only, "Only
select repositories" = the two trust repos; it is used only by the step of the perimeter check by the human
(not by the publisher, not by the model roles, not by the merge pre-check; never the history token);
it is revoked after acceptance. A fine-grained token always reads public repos regardless of the choice
— the choice limits only the administration rights. The rights by the APIs called (confirmed
on the stand by a call of every API, the response code — into the evidence; 403/404 — "not checked", not "ok"):
`GET /repos/{r}` and the merge settings, the rulesets with `bypass_actors`, branch protection, deploy keys,
`actions/permissions` — Administration: read; collaborators — Metadata: read; hooks — Webhooks:
read; environments — Environments: read; the GitHub plan — Plan: read (the account). The installations of third-party Apps
on a repo are not visible to the PAT — a permitted unverified prerequisite with a confirmation by the human in
the interface; one's own App is checked by the publisher with a JWT (§6.1).

**The bootstrap order** (for empty repos; for those already in use the protection cannot be temporarily removed):
1. **The initial base.** The human creates `approval-policy` and `df-trust`; in each there appears
   a base branch with an initial commit. The initial base is recorded separately from the first activation and
   is not declared a PR merge.
2. **The final protection of the trust repos:** the ruleset of the trusted branch — only PR, a ban on force-push
   and deletion, `bypass_actors` is empty or only from `POLICY_ADMINS`; `allow_rebase_merge = false`.
   The check of the **availability of rulesets on the GitHub plan**: for private personal repos GitHub Pro is needed;
   the unavailability of the mandatory protection is a stop of the installation, without an automatic change of visibility or
   of the GitHub plan.
3. **The ruleset of a trust repo** — a mandatory PR **without a mandatory second approve** by
   default (owner decision 13.10): a trusted human manages the policy, a PR keeps
   a verifiable way of change and the history. An additional mandatory approve is an explicitly chosen
   strengthening; the number of records in `POLICY_ADMINS` does not turn it on; the installer does not weaken an existing stricter
   rule. This concerns only the trust repos — the human approve of the briefs and
   nodes of a product is always mandatory.
4. **The installation changes by the human through a PR:** in `approval-policy` — `policy/approvers.env`,
   `policy/actors.yaml`, `policy/modes.yaml` (the first activation = `bootstrap_activation`); in
   `df-trust` — `source.env` (`POLICY_ADMINS`, the address and the branch of the source, `bootstrap_activation`) and
   `epochs.yaml` with one open epoch (the anchor = `bootstrap_activation`). `df` gives templates.
   Before the first PR the installer shows the content to be published (§2.3).
5. **The binding** `/etc/df/trust.toml` (§3.7) — the human, through `sudo`; the values (`repository_id`,
   the branches) — from the human's arguments, root strictly parses what was written. The branch of `approval-policy`
   pinned in `source.env` must be the default branch of the repo (spec A rev 18, C-2) —
   checked before the write. **The profile of the history token** (rev 11): the human creates a separate
   minimal read-only token (classic without scopes or fine-grained "public repositories,
   read-only"); root writes the profile to `/etc/df/history-gh` (`root:df-history`, `0750`/`0640`,
   the token in `hosts.yml`) and the key `history_gh_config_dir`; the token is not the PAT of the perimeter check. Then
   root checks the reading of the root with the operation `trust-status` (§5.2); `unavailable` — the installation is not
   finished. A change of the root is a separate human operation `darkfactory setup-trust --rebind` with
   a new full check; the runs of the former root do not get operations on PRs (§5.8; in 2a
   the root is reconciled only for the perimeter operations, `df/publisher/perimeter.py:_check_root`
   `:1159–1167` — an item of the 3a plan).

**The key of the history token in 3a** (rev 11, O14 — accepted by the owner 04.11). The readiness of 3a
requires the key: without it the request budget is unpredictable (the anonymous quota is 60/h per host; this does not
mean that every anonymous call necessarily refuses). The exact behaviour:
- `setup-trust` without a profile of the history token **does not complete**: the binding is not written, the reason
  is named ("no history token profile");
- a binding without the key (written by hand): `doctor` — the row `trust.history` "broken";
  the candidate/finalize pre-check — `refused: history_token_required` before the call of the verifier;
  `perimeter-status`/`trust-status` work anonymously (a few requests) and carry in the response
  the same reason as a warning;
- the key exists, the profile cannot be read or the self-report is not clean — `unavailable` without an anonymous fallback
  (spec A rev 18);
- **a 2b installation without a binding** (no `trust.toml`) does not change: `perimeter-status` —
  `unavailable: no_binding`, stop is merged as in 2b, candidate/finalize — a refusal by the reason
  `no_binding`; after the installation of a 3a release without `setup-trust` — the same.
6. **The full perimeter check** (spec A §6.2 a) of both trust repos on behalf of the human:
   collaborators and rights, teams, deploy keys, App installations with rights, rulesets with
   `bypass_actors`, the merge settings, the GitHub plan.

**The evidence of the perimeter** (`/var/lib/df/evidence/perimeter-<time>.json`): a snapshot of the facts, the time,
the pinned identity of `df-trust`, the SHA read, the epoch, `activation_commit`, the login
of the checker, the list of the permitted unverified prerequisites. This is a record of the check, not a source
of authority.

### 6.3. The protection profile of a product

| Product | Profile v1 |
|---|---|
| A public personal repo | **fork** — the recommended one after the acceptance of the spike; the machine user without write access to upstream. **write** — admissible by an explicit choice of the human, with the same guarantee as for a private one (a bypass is detected after the delivery) |
| A private personal repo | **write** with detection of a bypass; a strengthened profile is not supported yet (a private fork of a collaborator exists only with their write access and is removed together with the access) |
| An organization | not supported |

The installer does not change the visibility of a product and **does not switch to write automatically** if the fork
does not fit or the spike is not passed; the profile is chosen by the human, `doctor` always shows it next
to readiness. The mandatory protections of the product and the end-to-end acceptance — in both profiles.

**The guarantee of the fork profile** (narrowed): the credentials of the executor do not allow it to merge directly into
upstream. This is not a statement that exclusively the App can merge: the human owner keeps their
authority.

**The spike of the fork profile — before the stage 3b plan** (rev 11; on the stand `df-roles-probe`; as of 04.11 it was not
performed):
1. A direct merge is forbidden **by rights**: after all reviews and checks the machine user tries to merge the PR
   and gets a refusal; the App merges the same head (otherwise a block because of a missing approve could be
   taken for a check of authority).
2. Both paths: a brief PR and a candidate of a node, then finalize and a stop PR; resumption after an interruption.
3. All operations that require write access to upstream (in particular PR labels); the missing operations are not
   compensated by arbitrary API access through the publisher.
4. Distinguishing `base.repo`, `head.repo`, the head SHA, obtaining the content; the deletion of the source branch —
   by a separate action of the executor with its own credentials, the App gets no access to the fork.
5. The self-report of the machine user on the public trust sources: the field `permissions` for every
   supported token type (§6.1).
6. CI and CODEOWNERS, including the first PR from a fork: the launch of a workflow may require a separate
   permission of the human — this is an action separate from the approval of the brief. The CI templates
   of the installer and the requirements of the user's product are checked. Success on bare GitHub does not mean
   compatibility of `approve_node` and the adapters — it is checked separately.

### 6.4. Product onboarding (`darkfactory setup-repo <owner/repo>`)

Every step is `plan → apply`; `apply` — the human, their credentials.

**`plan` fixes the preconditions:** `repository_id`, the base SHAs, the significant settings (the rulesets,
CODEOWNERS, the collaborators, the App installations, the visibility, the GitHub plan). If they changed at `apply` — a new
plan, not a silent application. The plan and the result of `apply` are evidence.

**The order:**
1. **The profile** (§6.3) — the human's choice; a record in `products.toml` with `repository_id`.
2. **The bootstrap order for an empty product:** the initial base → the installation changes by the human
   (CODEOWNERS, CI templates) → the final protection. A mandatory review turned on before
   the installation PR of the only human would block the setup; for a repo in use
   the protection is not removed — the installation changes go the ordinary way.
3. **The protection** (for a **new** product — here; for an **existing** one — only after the migration
   barrier, item 5): the ruleset — a mandatory approve, `dismiss_stale_reviews_on_push`,
   `require_last_push_approval`, `require_code_owner_review` (D7 of spec A), the mandatory CI checks
   of the product; the check of availability on the GitHub plan (a private personal one — GitHub Pro; unavailable — a stop).
   Before the barrier, for an existing product only a preview of the future protection is admissible.
4. **CODEOWNERS** — only the logins of `human_approvers`; it owns `/.github/`, CODEOWNERS itself and
   the **exact** human paths of the briefs and of the nodes of the bundles per spec A. The approval envelopes and
   other agent artifacts of spec A (§9.1) stay outside the human paths — otherwise
   the second human approve on finalize comes back. The actual matching of paths is checked
   (which owner every protected and every agent path has), and the validity of the owners.
   The existing rules of the product are kept; conflicts are shown, not overwritten.
5. **`ACT_MODE[P]`** — a PR of the human into `approval-policy`:
   - **a new product** — `review`;
   - **an existing product** — strictly per spec A §10: the first record `merge` → draining (`act.toml`)
     → bringing to completion or invalidating all stages of the live legacy approval requests → the check of the barrier → the activation
     of `review` and **only then** the turning on of D7 (item 3). The presence of a record `ACT_MODE` does not mean
     the readiness of the new profile.
   **The preview** (§7.2, delivered by stage 3b) — twice: before the change is proposed and a repeated
   check of the snapshot before the activation (the merge of the policy PR): a new activation invalidates the live approval requests
   `review/v1` of all products of the source (Q9). **Exception** (rev 11): a first activation without
   a preview is admissible only on a new isolated stand — a source without former activations
   (the first = `bootstrap_activation`), not a single product of any installation is onboarded to it
   except the stand product of the run, there are no live approval requests `review/v1`; the human sees the exact diff
   of what is published (§2.3); the conditions and the diff — into the evidence.
6. **The models of the product** in `models.toml` — optionally.
7. **The agent rights — last**, only after the actual merge of the installation PRs,
   the completion of the mandatory checks and a **confirmation of the effective protection** (an intent in the journal
   does not prove this): the App of the product is installed on the product; the machine user is a collaborator
   (write) or makes a fork (the fork profile).
8. **A repeated perimeter check** of the trust sources: the new rights did not touch them.

### 6.5. Drift

`plan` always compares the desired with the actual; a repeated `apply` is idempotent. A later
divergence is shown by `doctor` as a violation of level 3 with the reason; `df` does not repair it —
the fix is again `plan → apply` by the human. The **aggregate** effective protection is checked (all
rulesets and branch rules), not only the ruleset created by `df`. A new collaborator is a violation
if their authority is not permitted by the profile. An unknown state does not become a violation, but it does not
keep readiness either.

## 7. Stage 4 — readiness and maintenance

### 7.1. End-to-end acceptance of a product (`darkfactory verify --product P`)

**An operation that changes the product:** before the start `darkfactory verify` shows the PRs to be created, the future
merges and the effect on the CI of the product; the human confirms.

**The trial artifacts go through the real approval path.** The directory
`.darkfactory/acceptance/<run>/` of the product is admissible only if the regular discovery and the node pipeline
support it **without special concessions**: equivalent CODEOWNERS,
rules of approval requests, of delivery and of envelopes apply to it. Otherwise acceptance goes by a separate test route
described in the stage 4 plan. "Outside the product logic" means the absence of an effect on the application, not
an exclusion from governance and the mandatory checks.

**The scenarios** — spec A §11.1 no. 1–4, **on both paths** (a brief and a node):
- no. 1 — the human approved the head, the App merged: the decision is counted, for a node — the **envelope is delivered**,
  the pipeline continued;
- no. 2 — a push after the approve → the old approve became stale;
- no. 3 — a withdrawal before the delivery → a refusal;
- no. 4 — an approve from a login outside `human_approvers` → a refusal.

A `not_verified` of a mandatory scenario **blocks "ready"**. In particular, no. 4 requires a second
human classified as `human` and not having the authority to approve; an agent outside
`human_approvers` checks a useful but different case and does not replace no. 4. The use of a separate
stand for no. 4 — only by an explicit amendment to the acceptance matrix of spec A (there is none now).

Plus safe perimeter checks on the product (the self-report of rights, the ruleset, `allow_rebase_merge`,
the form of the history, the validator of the log without mutation). Destructive scenarios — only on the stand
(spec A §11.1). `darkfactory verify` leads the human through the steps (several acts of approve) and resumes
after an interruption.

**The evidence of acceptance** (`/var/lib/df/evidence/verify-<P>-<time>.json`): the product and its id;
the protection profile; the release of the pipeline (id, digest); the versions of the publisher and of the pre-check; the pinned
identity of `df-trust`, the SHA read, the epoch; the policy source and the
`activation_commit` used; for every scenario and path — the PR, the review ID, the head, the delivery, the merge commit,
`merged_by`, the result and the **`TrustRoot` of the decision of this scenario** (the snapshot could change between
scenarios). The hash of the **significant configuration of P**, defined by a schema: the sections of `/etc/df`
that concern P and the common roles (without secrets), the choice of the models of the roles of P, the rulesets and CODEOWNERS of P.
A change of an unrelated product does not reset the readiness of P.

### 7.2. Preview of a policy change (`darkfactory policy preview`)

A requirement of spec A §12 (Q9). It is performed in the human's context with their credentials: a process without root
with the tree and `site/` (§3.9); the trust sources — by the transport of the binding (§6.1); the perimeter state
— `sudo darkfactory trust status`, bound to the SHA of the snapshot of the preview, a divergence — "incomplete"
(rev 11). **The minimal working version** (the snapshot, the set of products, the classes of approval requests, the completeness)
is delivered and accepted by **stage 3b** — it is needed before the edit of `modes.yaml` (§6.4 item 5); stage 4
develops the maintenance.

- **Two entry points.** (1) **Before the change is proposed** — `darkfactory policy preview --plan <directory>`:
  the planned bytes of the files `policy/*` (the digest of the set) against the current activation; this way the first
  viewing is performed before the creation of the PR and the edit of `modes.yaml`. (2) **Before the activation** — `darkfactory policy
  preview --pr <N> --expect <digest>`: reconciles the bytes of the policy files in the head of the PR with the viewed
  digest (a mismatch — a new viewing) and collects the consequences anew on the current snapshot.
- **The snapshot:** the checked bytes of the policy (the digest), the current activation of the source, for every
  product read — the SHAs of the heads read. The preview answers relative to this
  snapshot.
- **The set of products** — all records of `modes.yaml` of the current activation and of the proposed version, not
  only the registry of the installation; the absence of a product in the local registry does not prevent the attempt to read
  GitHub.
- **The approval requests** are read from the manifests `review/v1` at the corresponding SHAs (not from branch names and bodies
  of PRs).
- **The classes:** (a) already stale approval requests (`policy_changed` even without this activation); (b) approval requests
  that are invalidated **exactly** by the proposed activation; completed legitimate acts are not part of the list
  of the cancelled ones.
- **Completeness:** the list is "complete" only if the whole necessary set of facts is established. It is incomplete if
  some product is not read, the pagination is not finished, a manifest is not parsed. An incomplete list
  is never output as "no consequences".
- Before the application the preconditions are re-checked; the preview does not guarantee that after it
  nobody created a new approval request.

### 7.3. Re-evaluation of readiness

| Change | Action |
|---|---|
| the release of the pipeline, the version of the publisher or of the pre-check, the significant configuration of P, the profile of P, the ruleset or CODEOWNERS of P | level 4 is removed: "end-to-end acceptance is required, X changed" |
| a new activation of the policy | the former result of acceptance is not cancelled; **compatibility is checked anew** for the policy, the roles and the protection (for example, a change of `human_approvers` against CODEOWNERS, a change of the permitted merger against the App of the product); a substantial divergence removes readiness |
| an unavailable mandatory fact | "data unavailable", not "ready" |

### 7.4. Update (`darkfactory update`)

1. The new release is built alongside (§3.2–3.5).
2. Before the switch — the checks: the installation, the roles (on their behalf), the compatibility of the schemas of `/etc/df`,
   of the publisher's protocol, of the states of the live runs, the onboarding of the products, the possibility of a rollback.
3. The switch of `current` is atomic.
4. After the switch the products get the status "end-to-end acceptance is required" until it is completed;
   the old status "ready" does not pass to the new release. The acceptance mode is performed by the regular paths
   without bypassing the checks of authority.

A live run plays out on the pinned release while that one is permitted; the request does not choose an old
publisher or an old pre-check — the fixed sudoers command addresses the **effective**
publisher, which checks the compatibility of the request and the admissibility of the release of the run. A revoked release
stops the run with the reason; there is no automatic switch to the new version. The releases of live
runs are not removed automatically. A rollback of the code does not roll back the epoch log, the revocations of authority,
the violation markers and the facts of GitHub; an old release cannot be activated if it does not understand
the effective mandatory restrictions.

### 7.5. Trust recovery (`darkfactory trust close-epoch`)

A helper, not an automatic recovery. The human confirms `last_confirmed`, `valid_until`,
`closed_reason`, the restored perimeter and the new anchor. The helper checks the admissibility
of the atomic transition (spec A §6.3), shows the consequences for the historical acts by e1–e7 (§6.4),
including `Unavailable` and ambiguity, and prepares a PR into `df-trust`; the human merges. The helper does not
assign a safe boundary by the time of the launch of the command and does not erase a violation marker.

**An accepted risk: false messages of an agent** (owner decision 13.10). A `record-violation` about
a credential that the publisher does not hold (the self-report of the machine user) cannot be checked by the publisher.
An agent in `df-exec` can register a false event and thereby, **in a knowingly permitted way,
cause a denial of service of the whole group of products of the installation with a common trust root** — this is
stronger than a stop of its own run, and is accepted deliberately: narrowing the blocking scope to
the sender product would allow the other products to continue working after a **real**
violation of the common perimeter. The message does not give the agent the authority to approve, to change the policy or
to lift the blocking.

**The recovery procedure after a false (or unconfirmed) message** — the human:
1. **Stop the source** of new messages (the run, the role, the credential) — without this the agent
   will block the next epoch too.
2. Complete the registration of `pending` (`perimeter-status` with the epoch log available), check
   the perimeter (§6.2) and the consequences of closing the epoch (`darkfactory trust close-epoch` shows e1–e7).
3. Close the epoch by a human action (a PR into `df-trust`).
4. Make sure that all consumers of the installation see the new state (`doctor --product` for every
   product of the root).

A repeat of an already registered request keeps the former event and its epoch (idempotency by
`request_key`, §6.1).

**Perimeter events** (`darkfactory trust marker inspect|resolve`, the human, `sudo`). An event
`registered(E)` stops blocking with the appearance of an epoch with a number greater than `E` (spec A §6.3); a false
message of an agent is recovered the same way — by the closing of the epoch by the human (the number is set by
the publisher, "an event from the future" is impossible). `resolve` is an audit mark with evidence; it does not lift the blocking (it is lifted only by an epoch with
a larger number). A corrupted database is restored only by the human (§6.1, "Restoration
of the database": a conservative event for every root). An agent cannot remove or change events
(§2.2); the acceptance of stage 4 checks this.

## 8. `doctor`

- `darkfactory doctor` — level 1 and a summary by products **without merging into one green status**;
  `darkfactory doctor --product P` — levels 1–4 for P and the protection profile.
- For every check — the status `ok` / `broken` / `not checked` / `data unavailable`, the reason,
  the time. The short output — the level reached and the first blocking reason; the detailed and the machine one
  (`--json`) — all detected problems.
- The checks on behalf of the roles are performed through the launcher; a check as root does not prove isolation.
- `doctor` does not replace the checks before every publication and merge (spec A).
- **Probes with side effects** (rev 11): `publisher.precheck` and `trust-status` always
  run the real `precheck serve`, which reaps the leftovers of the role older than `REAP_AFTER`
  (§5.4); the publisher creates an observation, can register a finding and accept a new head
  of the root (§6.1, the life cycle of an observation). `doctor` makes no other changes.

## 9. Modes (A, B, C) and the development mode

- **Mode B** — the regular one (this spec).
- **Mode A** (the PR from the human's account, review and merge — an agent account, as in the present fleet) and **mode C**
  (a manual approve without an agent merge) — explicit installation modes; they do not give the level "ready" by profile B,
  `doctor` names the mode.
- **The development mode** — tools from working checkouts, one OS account, a trust binding not by
  root: admissible for the development of the tools; there is no level "ready".

## 10. The acceptance of spec B (by stages)

| Stage | Acceptance |
|---|---|
| 1 | §3.8, CI on both platforms (macOS — a real macOS) |
| 2a | §4.5 on both platforms through the real launcher, except the three merge rows (the change of the head, the idempotent repeat of the merge, the reconciliation after a timeout); the GitHub rows — on the stand (`workflow_dispatch`, an environment with the owner's approval) |
| 2b | the three merge rows of §4.5 live on the stand on the route stop (rev 10); the `df-precheck` rows of §4.5 and a positive stop through the whole chain — root CI on both platforms; candidate and finalize are **not implemented** in 2b (a refusal until stage 3, their acceptance is in row 3); a brief — a refusal until part C |
| 3a | **trust:** the bootstrap order on the empty trust repos of the stand; the display of what is published; a GitHub plan without rulesets → a stop; `allow_rebase_merge = true` → a stop; C-2; the table of requests of §6.1 on the stand; the live `perimeter-status`/`trust-status` with a binding; a rewritten history of `df-trust` → a finding and the cold path; a **return H1 → H2 → H1** with both SHAs accepted earlier — a finding, also after a restart of the publisher and of the verifier; a transition to another, already verified line of history — a finding; **interruptions** after the creation of the observation, after the sending of the verdict, before and after the `COMMIT` of the registration, before and after the `COMMIT` of the head advance — every retry is either `unavailable` or the same finding/event, a loss of a finding and `clear` are inadmissible, a repeated delivery does not assign a new epoch; fresh checks with an unchanged SHA (a change of visibility or of the settings is noticed by the corresponding operation); the **acceptance race**: two publishers on (A, H1) and (A, H2), the first is stopped immediately before the write transaction, the second accepts H2 — the observation of the first is "superseded", H1 is not written on top of H2, a subsequent return of the branch to H1 is a finding; **observations and invariant I**: a loss of the response of the verifier after the detection of a rewrite, then the branch is returned to A — a retry evaluates the same pair (A, H) by SHA and registers the same finding, `clear` is not issued before this; a return H → A before the registration; two identical observations (one row), two different ones with a common A (both are completed, the CAS of one supersedes the other without a loss of findings); `trust-status` at H = A with a temporarily removed ruleset — the finding is registered if the ruleset is still removed at the registration; a lost response of `op: merge` — the observation is unfinished, there is no merge, there is no `clear`; the log of H is unavailable — `unresolved`, H is not accepted, `unavailable`; the commits of H cannot be read — `history_unverifiable`; a restoration of the database with unfinished observations — a conservative completion by K, the root is enumerated; **K**: a lost response of `op: merge` after a finding in the history of `approval-policy`, then the policy is rolled back — a re-evaluation by the pinned P finds the same finding, there is no `clear`; a **temporary timeout of the pre-check** — a retry on the same inputs gives the same outcome, there is no stop of the root until the next epoch; a re-evaluation of a `merge` observation never gives a `PUT`; removed objects of the pinned P — a conservative event; a `--rebind` of the same triple or a change of the version of the verifier with an open observation — a conservative event, not an eternal `unresolved`; a copy without the root R1 is restored, then `--rebind R1` — a conservative admission of R1; the **merge admission**: a blocking event is registered by another call during the pre-check — a positive verdict, but a refusal `perimeter_blocked` in the admission transaction, there is no `PUT`; the **registration epoch**: a finding of an old observation at the current epoch E2 — `registered(E2)`, a block until E3; the **verdict size**: all admissible combinations "kind × role" with details of the maximum length in multi-byte UTF-8 and 64 epochs — the verdict ≤ 32 KiB, the codes are in place; `POLICY_ADMINS` of 4000 names — a compact descriptor, the verdict is within the budget; 65 epochs — `unsupported_size: epochs`, a conservative event, the text of the refusal and `doctor` name the way out; **65 epochs → a new root (a log of one epoch) → `--rebind` → a new run** — the new root is not blocked by the events of the former one, a run of the former root does not get operations on PRs; the **identity of the context**: parallel `merge` (A, X, P) and `trust-status` (A, A) — two observations, the completion of `trust-status` does not complete `merge`, a lost response of `merge` stays a barrier; two findings of one kind with different P — two events; a re-evaluation of `merge` through `op: trust` returns `policy_history_break` and registers it, there is no `PUT`; the **chain of P**: the branch of `source.env` at X ≠ the default branch — `policy_branch_mismatch`; a verdict with the right P but another set of ranges — not reconciled; **`source.env`**: the log is unchanged, `bootstrap_activation` is changed — the incremental and the cold paths give the same refusal; the **stateless verifier**: a removal of `~df-precheck/` between calls does not change the outcome; **`--rebind`**: R1 → R2 → R1, R1 was rewritten during the absence — a finding by the former A1; a repeated binding of the same triple with other parameters — a cold check, the history is kept; a restoration of the database with a root only in `trust_heads` — the root is counted; the **measurement row of the cold path**: a branch of `df-trust` of the stand with N = 50 first-parent commits (5 of them change the log), empty facts after an update of the administrative tree (a new `admin_digest`), both OSes, the network of the runner — the time of `op: trust` and the number of requests; the result sets the deadlines of v2 and the supported length of the history in the README; the row "passes" if the pass is completed and the deadlines of v2 are set by it; the key of the history token (O14): without the key — diagnostics by name (`setup-trust` does not complete, `doctor` `trust.history` "broken", candidate/finalize — a refusal `history_token_required`), stop and a 2b installation without a binding are not affected; an App on a trust repo → a violation; a member outside `df-history` does not read the profile; the launch contract of `gh`/`git` (the row of draft devtools#693 becomes permanent here); **the pre-check** of candidate and finalize (rev 10): a positive candidate with the act on the final head, a D16 refusal for an extraneous file in an early commit with a clean last one (the narrowing of evidence to `*.json` — a paired test of the pipeline and of the pre-check, O6), an approve before the evidence commit is not counted, finalize by the delivered approval request (`review_id` from the delivery decision) is accepted, a wrong set or content of the envelopes — a refusal, a substitution of the merger, another `admin_digest` and another SHA of the snapshot — a refusal; positive candidate and finalize through the whole chain — root CI both OSes; a live merge of both kinds on the stand; stop with a binding (`trust_root` — the identity); **update:** a direct 2b → 3a (stop works, v2 — a refusal by name before import), a recovery by a repeated installation |
| 3b | the spike of §6.3 (before the plan; including the self-report by token types); the bootstrap order of an empty product; the order of an existing product (D7 after the barrier); the minimal preview with incompleteness; `plan → apply` with changed preconditions → a new plan; drift; a GitHub plan without rulesets → a stop; the rights of the agents after the confirmed protection; the finalize and stop attestations are counted by the ruleset with D7 and CODEOWNERS |
| 4 | §7.1 on the stand and on a real product; the preview with incompleteness (an unavailable product, an unreadable manifest); `update` with a live run and a revoked release; `close-epoch` on the stand |

Without credentials for a live check — `not_verified`; `not_verified` blocks the acceptance of a stage,
except for **exceptions approved by the owner by name in the evidence of the stage** (rev 11): such a row
stays visible as "not checked, an exception is accepted" and does not become a PASS (an example — the operator
row of §4.5 (ii): the administrator of the host is outside the promise of isolation).

**Owner decisions (rev 11).** The owner's words of 04.11: «O8/O9 разрешаю на df-roles-probe-policy
и df-roles-probe-trust» ("I permit O8/O9 on df-roles-probe-policy and df-roles-probe-trust"); «O1–O7 и O10–O14 принимаю по рекомендациям» ("I accept O1–O7 and O10–O14 as recommended"); about the stand product — «давай df-roles-probe» ("let it be df-roles-probe") — in
the wordings below,
including the amendments of the external review S3-B11. The text of a review (including a pasted one) is not the owner's
approval; the approval is only these words of the owner. Revision 11 is signed by the owner on 04.11 («подписываю», "I sign")
after the convergence of the trust-state contract (r6) and of the spec+plan pair (pair r4).

| # | Decision | Where | Status |
|---|---|---|---|
| O1 | the split of stage 3 into 3a/3b, the spike — before the 3b plan | §2.5, §10 | accepted by the owner 04.11 |
| O2 | the executors of code with YAML: `df-precheck` (`op: trust`, the pre-check), the human's process without root with `site/`; root and the publisher — stdlib | §3.9, §6.1 | accepted by the owner 04.11 |
| O3 | the history token — the shared profile `/etc/df/history-gh`, the group `df-history` (the publisher, the verifier, the operator). The operator gets the **full right to read and take out the token**; an exclusion from the group does not revoke the copies — a revocation = a reissue of the token | §4.1, §6.1 "Boundary"; the measurement of draft devtools#693 | accepted by the owner 04.11 |
| O4 | the epochs for the publisher — `op: trust` in `df-precheck`, a durable accepted head in `events.sqlite`, every transition is checked, a finding is registered before the acceptance (write-ahead); without a second parser. The mechanism is simplified by the re-checks R2/R3: the only owner of the state is the publisher (the accepted heads, the observations, the events in `events.sqlite`), the verifier is stateless, invariant I, the registration of findings does not depend on the head advance, `source.env` → the cold path; R4 — meta-invariant K (reproducible ⇔ all immutable inputs of the route are pinned; for `merge` — also the head of `approval-policy`) and the final merge admission — the meaning of the decision did not change; conservative stops — only at a real loss of state or the exhaustion of the supported volume (§6.1 "The price of K") | §6.1 | accepted by the owner 04.11 |
| O5 | the source of the bundle directory and of the DAG variant — `products.toml` | §5.4 | accepted by the owner 04.11 |
| O6 | the admission of the edge-check evidence is narrowed to `*.json` in the pipeline too; a paired test of the pipeline and of the pre-check | §5.4, §10 | accepted by the owner 04.11 |
| O7 | the operator row — two results, the exception does not become a PASS | §4.5, §10 | accepted by the owner 04.11 |
| O8 | the 3a stand — new empty public `df-roles-probe-policy`, `df-roles-probe-trust` (the trust repos); the stand product — the existing public `df-roles-probe` (ruleset 24926051), the write profile until the spike; **the owner's account — only on `df-roles-probe`, `df-roles-probe-policy`, `df-roles-probe-trust`** (`df-roles-probe` was permitted 12.10, the two new ones — 04.11; there is no new product repo); do not touch the owner's effective `approval-policy`/`df-trust` | the 3a plan | accepted by the owner 04.11 |
| O9 | (a) a first activation without a preview only on an isolated stand (§6.4); (b) a temporary fine-grained PAT of the human, **read only**, on `df-roles-probe-policy` and `df-roles-probe-trust`, used only by the step of the perimeter check by the human, revoked after acceptance | §6.2, §6.4 | accepted by the owner 04.11 |
| O10 | the table of pipelines — stage 4 | §2.5 | accepted by the owner 04.11 |
| O11 | a rewritten history of `df-trust` (including a return to an earlier verified SHA) — a perimeter finding and the cold path | §6.1 | accepted by the owner 04.11 |
| O12 | the pinning of `gh` 2.102.1 as an approved CLI (the starting proposal); it is accepted by a reproducible result on both OSes — the row of the 3a task "launch contract" (draft devtools#693 is not independently re-checked) | §3.10 | accepted by the owner 04.11 |
| O13 | the membership of `df-history` includes the operator — this is the right to read and take out the token, not only to see the status | §4.1, §6.1 "Boundary" | accepted by the owner 04.11 |
| O14 | the key of the history token (`history_gh_config_dir`) is mandatory for the readiness of 3a — for the sake of a predictable request budget (the anonymous quota 60/h per host against ≈ 20–40 requests per decision); the absence of the key does not break a 2b installation and its stop merge; the scope — §6.2 "The key of the history token in 3a" | §6.1, §6.2 | accepted by the owner 04.11 |

## 11. Out of scope

GitHub organizations; private trust sources (the reader App is cancelled in rev 2); a container
profile of the roles; a strengthened profile of private products;
a model intermediary; Windows; automatic creation of accounts.

## 12. Relation to spec A

Spec B does not introduce its own interpretation of trust. It relies on spec A **rev 18** (rev 11;
formerly rev 16): the trust root `df-trust` with a protected binding and reading by snapshot; in v1 —
only public trust sources; the self-report of the perimeter by every process for the credentials
that it holds; violation markers in the protected store of the installation. Rev 17 is editorial
(the name of the command `darkfactory`). **What rev 18 changes for spec B:**
- **C-1, the history token:** the reading of the sources can go with a read-only token that is named by
  the binding (`history_gh_config_dir`); it is a held credential with a self-report; a configured
  but faulty one — `unavailable` without an anonymous fallback. In spec B: the profile `/etc/df/history-gh`,
  the group `df-history`, the launch contract of `gh` (§3.10, §4.1, §6.1, §6.2). Spec A requires that
  the token not be passed to child processes (the only child call is `gh auth token`): in spec B
  every holder gets it itself, it is not sent between the publisher and the verifier.
- **C-2:** the branch of `approval-policy` pinned in `source.env` must be the default branch
  of the repo, otherwise `unavailable`; `setup-trust` checks this before the write of the binding (§6.2).
- The parsing of the key of the binding already exists (`governance/act_trust.py:80,203–231`,
  `df.stage2_config.parse_trust`); the write of the key, the check in `doctor` and the human's step — stage 3a
  (TODO `df-trust-history-token`).
