---
title: "DarkFactory Installer — Specification B"
status: signed
rev: 11
date: 2026-11-04
owner: andrei-shtanakov
paths:
  - df/
  - tests/df/
---

# DarkFactory Installer — Specification B

> **Status:** signed · **Rev:** 11 · **Date:** 2026-11-04 · **Owner:** andrei-shtanakov

## Revision History

**Rev 1** (2026-10-13). Initial design: stage 1 (profile + build from df-build + installation + trusted paths + models + `/etc/df` schemas), stage 2 (roles + sudoers + GitHub identities + `read-token`), stage 4 (product acceptance + drift monitoring + update + trust recovery), and the `doctor` check. This revision does not cover stage 3 (connecting the product and the approval-policy/df-trust trust chain) or the df-publisher contract.

**Rev 2** (2026-10-14). Dropped App-reader for trust sources — this was over-engineering: the read-token operation already allows launching a process under `df-exec` using its tokens, eliminating the need for a special App. The machine user reads trust sources publicly or under its own token.

**Rev 3** (2026-10-15). Added the df-publisher contract (§5): purpose, operations, senders, request/response schemas, behavior per operation (merge, record-violation, perimeter-status, trust-status), retries and recovery, what the publisher is not, runs and releases. Clarified the distinction between execution chain roles (§3.4).

**Rev 4** (2026-10-17). Added §6 — stage 3: reading trust sources and self-reports by context (§6.1), setup-trust bootstrap order (§6.2), product protection profile (§6.3), product connection (§6.4), drift (§6.5). Added the full acceptance matrix (§10), owner decisions table, and out-of-scope section (§11).

**Rev 5** (2026-10-19). Revised trust source reading: trust snapshot verification protocol v1 — publisher as single state owner for trust heads and observations; invariant I (publisher has committed I ⇔ network observation is open); meta-invariant K (reproducible ⇔ all immutable route inputs pinned). Clarified the distinction between the verifier's stateless check and the publisher's acceptance of the head. Added the perimeter event journal (§6.1, model, event states, operations, blocking rule, database recovery, epoch semantics).

**Rev 6** (2026-10-22). Aligned with spec A rev 16 and rev 17 (darkfactory command rename). Revised trust snapshot verification to reflect spec A rev 16 §6.3 (epochs.yaml, epoch lifecycle, observation closure, cold path, findability of violations). Added revision history from rev 1–5. Clarified bootstrap order for empty trust repos.

**Rev 7** (2026-10-24). Synchronized with spec A rev 16 §6.3 (complete): trust snapshot verification v1, invariant I, meta-invariant K, observation lifecycle, cold/warm path, merge operation state machine, perimeter event journal model, epochs and blocking rule, trust recovery. Added df-roles-probe acceptance stand (§10, O8). Added owner decisions table (§10, O1–O9).

**Rev 8** (2026-10-26). Incorporated review findings R1–R5 (df-probe-isolation evidence, 2026-10-24):
- R1: `app_private_key` schema added to `/etc/df` (§3.7).
- R2: Verification is a pure check on the publisher's side: the verifier is stateless, the publisher is the single state owner (accepted heads in `events.sqlite`; observations and events also there). R2/R3 simplified the mechanism: single state owner, invariant I, violation registration independent of head advancement, `source.env` → cold path.
- R3: (incorporated in R2)
- R4: Meta-invariant K: reproducible ⇔ all immutable route inputs pinned; for `merge` — also the `approval-policy` head. Final merge admission in one transaction after all checks. Revised description of conservative stops (only on actual state loss or supported volume exhaustion).
- R5: Explicit platform prerequisites for the perimeter journal (macOS `fullfsync`).

Added `trust_observations` table with `ctx_id` (context identity: route-source, binding params, `admin_digest`, rules version, all pinned SHAs). Full merge operation state machine (attest/attested/rechecked/armed/put_answer phases). Two new blocking rules (K and pending→registered advancement). Revised `perimeter-status` semantics (publisher advances `pending` before computing state, `stale_snapshot` as a typed outcome). Revised `trust-status` to include epoch number. Added `trust_heads` table. Revised bootstrap order to reflect O14 requirement for a history token.

**Rev 9** (2026-10-27). Incorporated review findings R6–R8:
- R6: Finalized the trust state contract: `Trust` structure (root, source, epochs, context), epoch lifecycle and numbering, trust observation lifecycle, context identity `ctx_id`, cold/warm/recheck observation paths. Conservative stops expanded to cover: lost observation response, lost observation with diverged result on recheck, `--rebind` with open observations.
- R7: SQLite durability: `synchronous = EXTRA` for the `DELETE` journal mode (synchronizes the directory after journal removal: a confirmed transaction survives power loss). `fullfsync` as a platform prerequisite. Power-loss safety stated per SQLite documentation for selected pragmas (not tested in v1 — rev 9 owner decision 2026-10-26; previously — simulated in a VM with sync drop).
- R8: `source.env` branch must be the default branch of the repo (spec A rev 18, C-2).

**Rev 10** (2026-10-30). Stage 2b (df-precheck): precheck for candidate/finalize in the merge operation (spec A rev 18 `act_premerge`). Revised acceptance stage 2b and 3a rows in §10. Added `act_precheck` v1 unchanged. Trust snapshot verification v2 (rev 10 decision): lazy cold path (publisher builds from first-parent commits only when history is needed), time and request-count limit for cold path. `perimeter-status` on stale snapshot: typed outcome `stale_snapshot`. Warm path expanded for `trust-status`: epoch number comparison. Final merge admission now also checks epoch number and `admin_digest` match.

**Rev 11** (2026-11-04). Incorporated review findings from external review S3-B1–B11:
- B1: `request_key` for trust findings: (`root_id`, `ctx_id`, finding kind, repo role).
- B2: Conservative event for `--rebind` and version changes with an open observation — `conservative` is a row in `trust_observations` and an event state, not an endless `unresolved`.
- B3: `conservative` event for database recovery with partially-known roots (restoration from backup knowing only `trust_heads`).
- B4: `ctx_id` for `trust-status`: same as `merge` context identity — full context including all pinned SHAs and `admin_digest`.
- B5: Epoch semantics are conservative: epoch assigned at registration or completion, not at detection time. `observed_at` stored separately. Detection in E1 with registration after E2 opens → blocks until E3.
- B6: `trust_observations` unique index among non-terminal states only. Terminal state is part of invariant K.
- B7: Operations request table (mandatory in stage 3a plan, verified on the stand): every required `load_trust`/`act_premerge` → credential (or anonymous) → behavior on `Unavailable`.
- B8: Trust observation table rows enriched with: row version A, H or X; for `merge` — full name, branch and P of policy source and range descriptor digest (after first verified verdict); route-source, creation time; `event_id` of findings or conservative event.
- B9: History token key (O14): mandatory for stage 3a readiness; behavior without key (by name). `trust.history` check in `doctor`. `history_token_required` refusal for candidate/finalize precheck.
- B10: `source.env` bootstrap: `bootstrap_activation` fixed separately from the first activation — not declared as a PR merge.
- B11: Product stand (O8/O9): first activation without preview only on an isolated stand (§6.4). Temporary fine-grained PAT for stand acceptance, revoked after.

Also included in rev 11:
- Merge operation state machine phases renamed to attest/attested/rechecked/armed/put_answer.
- Request rate and cold path size limits (stage 3a acceptance row).
- 65-epoch limit: conservative event, `unsupported_size: epochs`.
- Context identity for parallel operations.
- P chain: `source.env` branch on X ≠ default branch → `policy_branch_mismatch`.
- Complete bootstrap order for trust repos (§6.2) with C-2 and O14.
- Decisions O10–O14 (stage 3a plan, O14 — history token).

Rev 11 signed by owner 2026-11-04 ("I sign") after convergence of the trust state contract (r6) and the spec+plan pair (pair r4).

---

## §0. Essence of the System

DarkFactory installs an AI-based governance pipeline on a GitHub repository: human authors write specs, the pipeline converts them into code, CI/CD delivers the result. The installer sets up the execution environment and the trust chain so that:

1. **The human is the authority.** Only a human can approve a brief or a node. The pipeline cannot approve on behalf of a human, bypass protection, or change policy on its own.
2. **The pipeline acts under isolation.** The executor, reviewer, and publisher run as separate OS users; each holds only the credentials it needs and nothing more.
3. **Violations are recorded before they can be forgotten.** The perimeter journal writes the fact before the epoch is advanced; the human controls epoch transitions.
4. **The installer does not change visibility or switch profiles automatically.** Product configuration is `plan → apply` by the human.

---

## §1. Foundations and Owner Decisions

**Goal:** a DarkFactory installation on a macOS host with a GitHub account that holds the product repository and two trust repositories (`approval-policy`, `df-trust`).

**What this spec covers (spec B):**
- Stage 1: configuration and installation of the release on the host.
- Stage 2: OS roles, sudoers, GitHub identities, `read-token`.
- Stage 3: connecting the trust chain (`approval-policy`, `df-trust`), the df-publisher contract.
- Stage 4: end-to-end product acceptance, drift, update, trust recovery.
- `doctor`: readiness levels 1–4.

**What it does not cover:**
- The spec A pipeline itself (brief, node, finalize, stop — spec A's subject).
- The models service (see §3.6).
- Kubernetes / container profiles — out of scope (§11).

**Key owner decisions** (full table in §10):
- O1: stage 3 split into 3a/3b; spike before 3b plan.
- O2: code executors with YAML: `df-precheck` for `op: trust` and precheck; human process without root with `site/`; root and publisher — stdlib.
- O3: history token — shared profile `/etc/df/history-gh`, `df-history` group (publisher, verifier, operator).
- O4: epochs for publisher — `op: trust` in `df-precheck`, durable accepted head in `events.sqlite`, each transition checked, violation registered before head is accepted (write-ahead); no second parser.
- O5: bundle catalog and DAG variant source — `products.toml`.
- O6: edge-check evidence admission narrowed to `*.json` and in-pipeline; paired test of pipeline and precheck.
- O7: operator row — two results, exception does not become PASS.
- O8/O9: stage 3a stand — empty public `df-roles-probe-policy` and `df-roles-probe-trust`; product stand — existing `df-roles-probe`.
- O10–O14: see table in §10.

---

## §2. Architecture

### 2.1. Execution Contexts

| Context | OS User | Credentials | Purpose |
|---|---|---|---|
| root | root | — | installation, binding, `doctor` levels 1–2 |
| `df-publisher` | df-publisher | App JWT, `df-exec` token (via `act_journal_wire`) | publisher daemon |
| `df-precheck` | df-precheck | derived product token (stdin), history token (profile) | `op: trust`, precheck for candidate/finalize |
| `df-exec` | df-exec | machine user token or App token (via `read-token`) | spec A executor |
| `df-review` | df-review | machine user token or App token (via `read-token`) | spec A reviewer |
| human (without root) | user | human PAT, temp PAT for perimeter check | `setup-trust`, `setup-repo`, `policy preview`, `doctor` levels 3–4 |

### 2.2. Storage

| Path | Owner | Mode | Contents |
|---|---|---|---|
| `/etc/df/` | root | 0755 / files 0640 or 0600 | configuration schemas (§3.7) |
| `/opt/df/releases/<id>/` | df-build | 0755 | release tree (read-only after installation) |
| `/opt/df/current` | root | symlink | active release |
| `/var/lib/df/` | df-publisher | 0700 | state (see below) |
| `/var/lib/df/perimeter/events.sqlite` | df-publisher | 0600 | perimeter event journal (§6.1) |
| `/var/lib/df/evidence/` | df-publisher | 0700 | acceptance and perimeter check evidence |
| `/etc/df/history-gh/` | root | 0750 | history token profile (group `df-history`) |
| `~df-publisher/.config/df-app/` | df-publisher | 0700 | App private key |

The publisher is the **only writer** to `/var/lib/df/`; other processes call publisher operations and get responses.

### 2.3. External Repos

| Repo | Role | Who writes |
|---|---|---|
| `approval-policy` | trust source: approval policy | human (PR) |
| `df-trust` | trust source: epoch journal, binding | human (PR), root (`setup-trust`) |
| product repo | spec A pipeline target | spec A executor (PR + merge via App) |

**Before publishing** (§6.4 p.2, §6.2 p.5): the installer shows the human the content to be published — the exact diff of files that will be committed to the trust or product repos. The human confirms before the PR is created.

### 2.4. Readiness Levels

| Level | What is verified |
|---|---|
| 1 | Installation: release is present and intact, symlink is current, sudoers is correct, roles exist |
| 2 | Roles: each role can read its profile and run its executable |
| 3 | Binding: trust repos are accessible, perimeter check passes |
| 4 | Product: end-to-end acceptance for product P has passed (§7.1) |

### 2.5. Phases and Stages

| Stage | Contents | Plan |
|---|---|---|
| 1 | configuration, build, installation, trusted paths, models, `/etc/df`, `doctor` levels 1–2 | plan 1 |
| 2a | roles (`df-exec`, `df-review`, `df-publisher`), sudoers, GitHub identities (machine user + App), `read-token` | plan 2a |
| 2b | `df-precheck`, precheck for stop (`act_precheck` v1); precheck for candidate/finalize — stage 3 | plan 2b |
| 3a | trust: `op: trust` in `df-precheck`, publisher trust snapshot verification v2, perimeter journal, `setup-trust`, `doctor` level 3 for trust; candidate and finalize precheck | plan 3a (O1) |
| 3b | product: `setup-repo`, protection profiles, `policy preview` (minimum working version), CODEOWNERS, fork spike | plan 3b |
| 4 | end-to-end acceptance, `update`, `close-epoch`, full `doctor` level 4 | plan 4 (O10) |

Pipeline tables (run types, actors, delivery routes) — stage 4.

---

## §3. Stage 1 — Configuration and Installation

### 3.1. Profile and Pins

The installer is configured by a **profile** — a TOML file naming the release to install and the components it includes. The profile is pinned: each component has a digest that the installer verifies before use.

```toml
# Example profile structure (illustrative)
[release]
id = "core-20261013"
manifest_digest = "sha256:..."

[[components]]
name = "df"
digest = "sha256:..."
```

Pins are immutable: the installer does not update them automatically. Updating is a separate human operation (`darkfactory update`).

### 3.2. Build from df-build

The release is built by the `df-build` account:

1. `df-build` checks out the pinned source commit.
2. Runs the build in an isolated environment.
3. Produces a release tree at `/opt/df/releases/<id>/` with the manifest.
4. Root verifies the manifest digest before switching `current`.

The `df-build` account does not have write access to `/var/lib/df/` or `/etc/df/`.

### 3.3. Artifact Reception and Installation Journal

The installer maintains a **normative state machine** for the installation process. Each stage transition is recorded in the installation journal before it takes effect (write-ahead).

**State machine:**

| State | Description | Transitions |
|---|---|---|
| `absent` | No installation present | → `downloading` |
| `downloading` | Manifest and artifacts being fetched | → `verifying`, `failed` |
| `verifying` | Digest verification in progress | → `staging`, `failed` |
| `staging` | Writing to `/opt/df/releases/<id>/` | → `staged`, `failed` |
| `staged` | Release present, not yet active | → `activating`, `rolled_back` |
| `activating` | Switching `current` symlink | → `active`, `failed` |
| `active` | Release is current | → `deactivating` |
| `deactivating` | Switching away from this release | → `inactive` |
| `inactive` | Release present but not current | (terminal or → `activating`) |
| `failed` | Unrecoverable error | (terminal, human action required) |

**Protocols, routes, leaves, effects:**

The state machine is durable: each transition writes a journal record before executing the side effect. If the process crashes between the write and the effect, the next run reads the journal and completes or rolls back the pending transition.

**Account creation** (`df-build`, `df-publisher`, `df-exec`, `df-review`, `df-precheck`): OS accounts are created by root during stage 1 and 2a. Account creation is idempotent: if the account already exists with the correct UID, the step is skipped.

**`pending.toml`** (stage 1): a temporary file written before the first activation, recording the target release id and manifest digest. Deleted after successful activation.

**Consistent reads:** the installer reads the journal and the release tree in a fixed order to avoid seeing a partially-written state. The publisher is the only writer to `/var/lib/df/`; there are no concurrent writers to the installation journal.

### 3.4. Execution Chain Boundary

The execution chain is the sequence: `darkfactory` command → launcher (`df-launch`, §4.2) → sudoers → target role process. Each link in the chain:

- Runs as a distinct OS user.
- Passes only the necessary credentials (via stdin, never via environment variables that persist to children).
- Does not share a home directory or config directory with adjacent links.

**The boundary between root and roles:** root writes `/etc/df/`, creates accounts, and switches `current`. After installation, root does not run pipeline operations. Pipeline operations run as `df-publisher`, `df-exec`, `df-review`, or `df-precheck`, reached via the launcher.

### 3.5. Release Identifiers and Digest

A release is identified by:
- **Release id:** `<component>-<date>[-<seq>]`, e.g. `core-20261013` or `core-20261013-2`.
- **Manifest digest:** `sha256:<hex>` over the canonical manifest JSON.

The release id is stable: once assigned, it does not change. The manifest digest is verified on every activation. A release that fails digest verification is not activated; the previous release remains current.

### 3.6. Models

Models are configured in `models.toml` per product. The installer does not manage model availability; it records which models are configured and verifies that configured models are reachable at readiness check time.

### 3.7. `/etc/df` Schemas

| File | Owner | Mode | Purpose |
|---|---|---|---|
| `/etc/df/install.toml` | root | 0644 | active release id, manifest digest |
| `/etc/df/products.toml` | root | 0644 | product list with repository ids and profiles |
| `/etc/df/models.toml` | root | 0644 | model assignments per product |
| `/etc/df/trust.toml` | root | 0644 | trust binding: `df-trust` and `approval-policy` repository ids and branches |
| `/etc/df/app.toml` | root | 0640 | App id and installation id (not the private key) |
| `/etc/df/app_private_key` | root | 0640 (group `df-publisher`) | App private key |
| `/etc/df/history-gh/` | root | 0750 (group `df-history`) | history token profile (`hosts.yml` etc.) |

Root writes these files; the publisher and verifier read them. The private key is accessible only to `df-publisher`. The history token profile is accessible to the `df-history` group (publisher, verifier, operator — O3).

### 3.8. Environment Level and Stage 1 Acceptance

Stage 1 acceptance (§10) verifies:
- Build produces a release with correct manifest digest.
- Activation switches `current` atomically.
- State machine handles crash at each transition point (journal is replayed; no duplicate effects).
- `doctor` levels 1–2 pass on both platforms (macOS — real macOS, not a VM).
- CI runs on both platforms.

### 3.9. Administrative Environment and the `darkfactory` Command

The `darkfactory` command is the public name for the `df` package. It is the entry point for all human-facing operations:

```
darkfactory install          # stage 1 installation
darkfactory update           # release update (§7.4)
darkfactory setup-trust      # trust chain setup (§6.2)
darkfactory setup-repo <P>   # product connection (§6.4)
darkfactory policy preview   # policy change preview (§7.2)
darkfactory verify --product P  # end-to-end product acceptance (§7.1)
darkfactory trust close-epoch   # trust recovery (§7.5)
darkfactory trust marker inspect|resolve  # event audit (§7.5)
darkfactory trust status        # perimeter status for human
darkfactory doctor [--product P] [--json]  # readiness check (§8)
```

The command runs as the invoking user (human, without root) except for operations that require root or a specific role, which go through the launcher. Code executors with YAML: `df-precheck` for `op: trust` and precheck; human process without root with `site/` for `setup-trust`, `setup-repo`, `policy preview`; root for binding and journal writes (O2).

The `site/` directory (read from the active release) holds static templates and schema definitions used by the administrative commands. It does not contain state; state lives in `/etc/df/` and `/var/lib/df/`.

### 3.10. Trusted Paths and ACL

**Trusted paths policy:** only paths under `/opt/df/current/` are executed as pipeline code. The launcher verifies that the path of the binary being launched resolves to a path under `/opt/df/current/`. Symlinks are resolved before comparison.

**Approved CLI tools** (O12): `gh` 2.102.1 is the approved CLI for GitHub API calls from pipeline code. Accepted based on reproducible results on both OS platforms — the stage 3a "launch contract" acceptance row (draft devtools#693 not independently re-verified). Locking the exact version prevents silent API behavior changes.

**ACL summary:**

| Actor | Can read | Can write | Can execute |
|---|---|---|---|
| root | everything | `/etc/df/`, `/opt/df/releases/`, `current` symlink | `darkfactory` admin commands |
| df-publisher | `/etc/df/`, `/opt/df/current/`, `/var/lib/df/` | `/var/lib/df/` only | publisher operations |
| df-precheck | `/etc/df/history-gh/`, `/opt/df/current/` | — | `op: trust`, precheck |
| df-exec | `/etc/df/` (non-secret), `/opt/df/current/` | — (via publisher) | executor |
| df-review | `/etc/df/` (non-secret), `/opt/df/current/` | — (via publisher) | reviewer |
| human | `/etc/df/` (non-secret), `/var/lib/df/evidence/` | via `sudo darkfactory` | admin commands |

---

## §4. Stage 2 — Roles and Isolation

### 4.1. Users and Sudoers

**OS users created in stage 2a:**

| User | UID range | Groups | Home | Shell |
|---|---|---|---|---|
| `df-publisher` | system (500–) | `df-publisher`, `df-history` | `/var/lib/df-publisher` | `/usr/bin/false` |
| `df-exec` | system | `df-exec`, `df-history` | `/var/lib/df-exec` | `/usr/bin/false` |
| `df-review` | system | `df-review`, `df-history` | `/var/lib/df-review` | `/usr/bin/false` |
| `df-precheck` | system | `df-precheck`, `df-history` | `/var/lib/df-precheck` | `/usr/bin/false` |

`df-history` group members (O3, O13): `df-publisher`, `df-precheck`, operator. The operator gets full read access to the history token and can extract it; excluding the operator from the group does not revoke copies — revocation requires reissuing the token.

**Sudoers:** a single `/etc/sudoers.d/df` file, written by root during installation, grants each launcher call exactly one privilege: the human (or a designated operator) can run specific `darkfactory` subcommands that require a role, and nothing else. The sudoers file is verified by `doctor` level 1 on every check; any unauthorized modification is reported as a level-1 violation.

### 4.2. `df-launch` Launcher

`df-launch` is the sudoers target: it accepts a subcommand, validates the subcommand against an allowlist, resolves the target binary under `/opt/df/current/`, and `exec`s it as the appropriate role user. It does not shell out, does not interpret arguments, and does not pass environment variables except those in an explicit allowlist.

### 4.3. GitHub Identities

Two GitHub identities are set up per installation:

1. **Machine user** (`df-exec`-class operations): a GitHub account controlled by the installation owner, with repository-level `write` or `fork` access to the product repo. Credentials stored in `~df-exec/.config/gh/` (stage 2a).
2. **GitHub App** (`df-publisher`-class operations): a GitHub App installed on the trust repos and product repo. The App private key is at `/etc/df/app_private_key` (accessible only to `df-publisher`). The App JWT is generated by the publisher at operation time and is never persisted.

The App is the **only identity** that can merge PRs into the product repo in mode B. The machine user cannot directly merge into the upstream (fork profile guarantee, §6.3).

### 4.4. `read-token` Operation

`read-token` lets `df-exec` or `df-review` obtain a short-lived token for a specific operation without holding a permanent credential:

```
# Called by df-exec via sudoers → launcher → publisher
read-token --product <P> --operation <op> --ttl <seconds>
```

The publisher issues a token scoped to the operation and product. The token is returned via stdout to the calling process; it is never written to disk by the publisher. The calling process receives it via stdin from the launcher.

### 4.5. Stage 2 Acceptance

Stage 2 acceptance verifies:

**(i) Role isolation** (both platforms, via real launcher):
- `df-exec` can read its GitHub credentials and run its executable.
- `df-exec` cannot read `df-review`'s credentials and vice versa.
- Neither `df-exec` nor `df-review` can write to `/var/lib/df/`.
- `df-publisher` can write to `/var/lib/df/` and read `/etc/df/app_private_key`.
- `df-precheck` can read `/etc/df/history-gh/`.

**(ii) Operator row** (O7): two results — isolation holds / isolation violated; exception does not become PASS. The operator row is not a guarantee of isolation; it is a readiness check that the isolation configuration has not drifted.

**(iii) GitHub identities** (live stand, `workflow_dispatch`, environment with owner approval):
- Machine user has the expected permissions on the product repo.
- App can generate a JWT and authenticate against the GitHub API.
- `read-token` returns a valid scoped token.

**(iv) Three merge rows** (live stand for stop route; candidate and finalize — stage 3):
- Stop: `act_precheck` v1 → publisher → `perimeter-status` → merge via App.
- Head change between precheck and merge → precheck fails.
- Idempotent merge retry (same head, same request_id) → same outcome.

**(v) `df-precheck` rows** (both platforms, root CI):
- Positive stop through the full chain.
- `perimeter-status` returns `blocked` / `clear` / `unavailable` as expected.

---

## §5. df-publisher Contract v1

### 5.1. Purpose

The publisher is the **single authority** for decisions that require checking the trust chain before allowing a merge or recording a violation. It:

- Holds the perimeter event journal (`events.sqlite`).
- Holds the accepted trust heads (`trust_heads` table).
- Holds trust observations (`trust_observations` table).
- Is the only process that calls the verifier (`df-precheck op: trust`) and interprets the result.
- Is the only process that opens the perimeter event journal.

Consumers (executor, reviewer, pipeline adapters) **do not** read the journal directly. They call publisher operations and receive typed responses.

### 5.2. Operations and Senders

| Operation | Caller | Purpose |
|---|---|---|
| `op: merge` | `df-exec` via `act_journal_wire` | check trust chain before merging a PR |
| `op: trust` | publisher (via `df-precheck`) | verify trust snapshot |
| `perimeter-status` | any consumer via `act_journal_wire` | get perimeter status before a decision |
| `trust-status` | `doctor`, `setup-trust` | get current trust snapshot status |
| `record-violation` | any consumer via `act_journal_wire` | record a perimeter violation |
| `read-token` | `df-exec`, `df-review` via launcher | get a scoped short-lived token |

`act_journal_wire`: the protocol by which a consumer calls a publisher operation. The call goes through the launcher (sudoers); the publisher receives it on a Unix socket or via stdin/stdout. The consumer never calls the publisher directly by pid; the launcher resolves the socket path.

**Root** verifies the publisher response schema and the trust root (§5.4) on operations that return trust state.

### 5.3. Request

Each publisher request carries:
- `request_id`: a UUID generated by the caller, stable across retries of the same logical call.
- `operation`: one of the operation names above.
- `request_key`: for idempotent operations — a digest of the immutable inputs that identify this request.
- Operation-specific payload.

The publisher uses `request_id` for retry deduplication and `request_key` for idempotent registration.

### 5.4. Operation Behavior

#### `op: trust`

Verifies the current trust snapshot: reads the `df-trust` branch head, verifies the epoch journal and policy source binding, checks the `approval-policy` branch if the context requires it. The verifier (`df-precheck`) is stateless; it performs the check and returns a verdict. The publisher interprets the verdict and updates `trust_heads` and `trust_observations`.

**Merge kind routing** (normative table):

| Merge kind | Route | Verifier needed |
|---|---|---|
| `stop` | fast path: epoch number and `admin_digest` match in `trust_heads` | no (warm path) |
| `candidate` | full: policy history check + range descriptor verification | yes |
| `finalize` | full: policy history check + delivery evidence verification | yes |

**Merge operation state machine** (phases):

| Phase | Entry condition | Action | Next phase |
|---|---|---|---|
| `attest` | new merge request received | publisher opens observation, calls verifier | `attested` / `failed` |
| `attested` | verifier returned verdict | publisher records verdict in observation | `rechecked` / `finding_registered` |
| `rechecked` | verdict recorded, perimeter check passed | publisher checks epoch and `admin_digest` | `armed` / `perimeter_blocked` |
| `armed` | all checks passed | publisher prepares merge transaction | `put_answer` / `failed` |
| `put_answer` | merge transaction committed | publisher returns `ok` to consumer | terminal |

PR ownership: the App is the only identity that executes the merge (`PUT /pulls/{n}/merge`). The machine user does not merge.

#### `perimeter-status`

The publisher reads the current `df-trust` branch head. If its SHA differs from `expected_snapshot_sha` in the request → `stale_snapshot` response with the current SHA: the consumer reloads the trust context and retries (limited retries, then `Unavailable`). **The consumer cannot choose an old snapshot** — the publisher accepts only the head matching the current branch.

If the SHA matches: the publisher advances any `pending` events for this `root_id` to `registered(E)` in a single transaction (E = last epoch number of this snapshot), then computes perimeter state relative to this snapshot's epochs. The response carries the snapshot SHA and the last epoch number; the consumer verifies them against `Trust.root` and `Trust.epochs` (mismatch → `Unavailable`).

**Not cached** (state recomputed on every call, including retries with the same `request_id`).

#### `record-violation`

Idempotent by `request_key`: a retry after a crash finds the row and returns the previous `event_id` and state without assigning a new epoch. Same `request_id` with different content → rejected (§5.6).

#### `trust-status`

Returns the current trust state: snapshot SHA, last epoch number, observation states for all open observations of this root. Includes a warm-path check (epoch number comparison) for the stop merge kind.

### 5.5. Response and Evidence

Each publisher response carries:
- `request_id`: echoed from the request.
- `outcome`: typed outcome (e.g., `ok`, `perimeter_blocked`, `stale_snapshot`, `unavailable`, `finding_registered`).
- `snapshot_sha`: the snapshot SHA used for this decision.
- `epoch_number`: the last epoch number of this snapshot.
- For `op: merge` with outcome `ok`: `merge_sha` (the commit SHA after merge).

Evidence records (written to `/var/lib/df/evidence/`) capture the full decision context: inputs, snapshot, epoch, verdict, outcome. Evidence is append-only; the publisher does not delete evidence records.

### 5.6. Retries and Recovery

**Idempotency contract:**
- `record-violation`: idempotent by `request_key`. Same inputs → same `event_id`. Different inputs with same `request_id` → rejected.
- `perimeter-status`: not idempotent in general (state may have changed), but `pending` advancement is idempotent in the transaction. A retry with new `expected_snapshot_sha` is a **new** request_id.
- `op: merge` / `put_answer`: not retried by the consumer after `put_answer` is committed. If the publisher crashes after committing but before returning the response, the consumer retries with the same `request_id`; the publisher finds the committed record and returns the same response.

**Recovery on publisher restart:** the publisher reads `events.sqlite` on startup, runs `PRAGMA integrity_check`, verifies application invariants, and resumes any `armed` merge transactions. A transaction in `armed` state that cannot be completed (e.g., the merge was already performed by another process) → `conservative` event.

### 5.7. What the Publisher Is Not

- **Not a proxy for arbitrary GitHub API calls.** It performs a fixed set of operations; it does not accept free-form API requests from the executor.
- **Not a secret store.** It holds the App private key (via `/etc/df/app_private_key`) but does not expose it to callers.
- **Not a gate for human actions.** Human merge (e.g., via `human-merge.sh`) does not go through the publisher; the publisher records the fact after the fact via `trust-status`.
- **Not responsible for CI.** It does not poll CI status; that is the responsibility of the pipeline adapter in the executor.

### 5.8. Runs and Releases

A **run** is a single invocation of a pipeline operation (e.g., one spec-runner task). A run is associated with:
- The active release at the time it starts.
- The root of trust (snapshot SHA and epoch) at the time of each publisher call.

A run that starts on release R continues on R even if the release is updated during the run, as long as R remains permitted. A run on a revoked release stops with an explicit reason. There is no automatic migration of a live run to a new release.

---

## §6. Stage 3 — Product Connection

### 6.1. Reading Trust Sources and Self-Reports by Context

**Trust journal owner:** the publisher is the single owner of the trust state. No other process reads `events.sqlite` directly.

**Perimeter invariant I:** at any point in time, the publisher has committed invariant I ⟺ at least one network observation is open (i.e., a verifier call has been initiated but not yet returned a verdict). This invariant ensures that a lost verifier response is detected: if the publisher crashes after opening an observation but before recording the verdict, the observation remains open on restart. The next `perimeter-status` call finds the open observation and returns `unavailable` until the observation is resolved (conservatively, via K).

**Meta-invariant K:** a trust observation is reproducible ⟺ all immutable inputs of its route are pinned. For `op: trust` — all SHAs in `ctx_id`. For `op: merge` — also the `approval-policy` branch head at verdict time. An observation that cannot be reproduced (e.g., because a referenced commit was garbage-collected) → `conservative` event: the observation is closed conservatively, and the epoch is blocked until the human advances it.

**Cost of K:** conservative stops are intentionally rare and require human action. They occur only on actual state loss (revoked commit, lost observation, database recovery) or supported volume exhaustion (65-epoch limit). They do not occur on network errors, retries, or publisher restarts.

**Observation lifecycle:**

| State | Meaning |
|---|---|
| `open` | Verifier call in progress |
| `unresolved` | Verifier returned a response, but invariant K cannot be satisfied (e.g., history unreadable) |
| `accepted` | Verifier returned a clean verdict; head accepted |
| `finding_registered` | Verifier returned a violation; violation registered in `events` |
| `superseded` | A newer observation for the same root superseded this one (CAS) |
| `conservative` | Closed conservatively due to state loss or volume exhaustion |

**Trust snapshot verification protocol:**

The verifier (`df-precheck`) is stateless: it reads the trust repos at the pinned SHAs, verifies the history, and returns a verdict. The publisher interprets the verdict and updates its state.

**v1 (rev 5–9):** full cold path — read all first-parent commits of `df-trust` from the tip back to `bootstrap_activation`.

**v2 (rev 10):** lazy cold path — build the first-parent chain only when history is needed (i.e., the warm path fails). Time and request-count limits for the cold path.

**Warm path:** if the publisher has an accepted head H for root A, and the new head H' has H as an ancestor (first-parent), and all epoch numbers are consistent, the publisher can accept H' without a full cold path. The verifier still verifies H' against its direct parent.

**Cold path:** full first-parent chain from H' back to `bootstrap_activation`. Used when:
- No accepted head exists for root A (`--rebind` or first run).
- The warm path fails (epoch inconsistency or `admin_digest` mismatch).
- History was rewritten (non-first-parent commit detected).

**History rewrite detection:** a rewritten `df-trust` history (including returning to a previously-verified SHA via a different first-parent chain) is a perimeter violation — a finding is registered and the epoch is blocked.

**Operations and their verification** (rev 11):

| Operation | OS User | Credentials | Code | Who and how verifies |
|---|---|---|---|---|
| `op: trust` | `df-precheck` (stateless) | history token itself; no product token | `act_trust` + `site/`, reads pair by SHA | publisher — schema, binding, root, pair = observation, `admin_digest` |
| `perimeter-status`, `trust-status` | `df-publisher` | history token itself — head and self-report | `df/publisher`, stdlib; accepted heads and observations in `events.sqlite`; outside fast path and always for `trust-status` — observation and `op: trust` (invariant I) | consumer (`act_journal_wire`) — SHA and number against own `Trust`; root — schema and root (§5.2) |
| candidate/finalize precheck (`op: merge` v2) | `df-precheck` | derived product token (stdin); history token itself | `act_premerge` core / delivery decision + `site/` | publisher — binding 2b, `admin_digest`, `snapshot_sha` = X, merger |
| stop precheck (v1) | `df-precheck` | derived product token | `act_precheck` v1 unchanged | publisher — as in 2b |
| `setup-trust`: perimeter check | human without root | temporary human PAT (§6.2) | `df/`, stdlib REST JSON; templates — fixed text | human; invisible PAT — permitted unverified prerequisite |
| `setup-trust`: writing binding and history profile | root | — | `df/`, stdlib; values — from human arguments | strict parsing of what was written; does not take paths from reader responses |
| `doctor` level 3 | root | — | `self-check` + `trust-status` | root — schema and root |
| `policy preview`, `setup-repo` checks | human without root | human credentials — products and GitHub settings; trust sources — via binding transport (operator in `df-history`, separate `HOME` for the call) | tree with `site/` (§3.9) | human; perimeter state — `sudo darkfactory trust status`, bound to its snapshot SHA; mismatch = "incomplete" (§7.2) |

**Request table** (mandatory in stage 3a plan, verified on the stand): every required `load_trust`/`act_premerge` → credential (or anonymous) → behavior on `Unavailable`. Hidden administrative fields (`bypass_actors`, merge settings) are not compensated by privilege escalation: the human verifies them during installation (§6.2); at runtime the spec A §6.2 rules apply.

**Perimeter event journal** (spec A rev 16 §6.3). Storage — **transactional SQLite** `/var/lib/df/perimeter/events.sqlite`, opened **only by the publisher** (directory `0700`, owner `df-publisher`). Consumers do not read the database state directly: before each decision, the adapter calls the publisher operation `perimeter-status` and receives `blocked` / `clear` / `unavailable`. This means no read without write rights, and no hot journal recovery by a reader: recovery after a crash is performed by SQLite in the publisher process on first open.

- Journal mode `DELETE`, **`synchronous = EXTRA`** (for `DELETE` mode: synchronizes the directory after journal deletion; a confirmed transaction survives power loss); effective settings verified on each open; `done` — only after a successful `COMMIT`.
- Each change is one transaction; concurrent writers are serialized by database locking with limited wait (`busy_timeout`); exhaustion → `unavailable` for the operation.
- **Integrity:** on each open — `PRAGMA integrity_check` (full: includes indices and `UNIQUE` constraints) and application invariants (known states, each `transitions` references an existing event, `registered` has an epoch number). Failure → `unavailable` and human notification. Supported volume — up to 10,000 events per installation (violations are rare); at this volume, the check fits within the operation budget (verified by acceptance); as the limit approaches — `doctor` warning; exceeding it — `unavailable` until human action.
- **Platform prerequisites** (in stage 2 plan): on macOS — `PRAGMA fullfsync = ON` (otherwise `fsync` on Darwin does not guarantee write to storage media); verification of effective connection and filesystem parameters; acceptance verifies recovery after process crash. Safety of a confirmed `COMMIT` on power loss is stated per SQLite documentation for the selected pragmas and is not tested in v1 (rev 9, owner decision 2026-10-26; previously — simulated in a VM with sync drop).

**Model:**

| Table | Fields |
|---|---|
| `events` | `event_id`, `root_id`, `request_key` (**unique**: sender + operation + request digest; for trust findings — (`root_id`, `ctx_id`, finding kind, repo role); for conservative event — (`root_id`, `ctx_id`, `conservative`), rev 11), `request_id`, violated repo (role and `repository_id`), detection source, `observed_at`, `registered_at`, `state`, `epoch` (NULL while `pending`), observation provenance (snapshot SHAs or `unavailable: <reason>`), `detail` |
| `transitions` | `event_id`, transition, time, `epoch`, completion provenance, actor (publisher / human), evidence |
| `trust_heads` (rev 11) | `root_id` (unique), accepted SHA, last epoch number, `source.env` digest, `admin_digest` and rules version, `row_version`, time, finding `event_id` or NULL; advanced only by a write transaction with immutability check (`row_version`) |
| `trust_observations` (rev 11) | `observation_id`, `root_id`, `ctx_id` (full context identity: route-source, binding params, `admin_digest`, rules version, all pinned SHAs), A, `row_version` A, H or X, for `merge` — full name, branch and P of policy source and range descriptor digest (after first verified verdict), route-source, creation time, outcome (`open`/`unresolved`/`accepted`/`finding_registered`/`superseded`/`conservative`), finding or conservative `event_id`; unique index (`root_id`, `ctx_id`) among non-terminal states (`open`, `unresolved`); a non-terminal observation is part of I; completion without exact reproduction — K |

`root_id` — stable root identity: `host`, `df_trust_repository_id`, and branch — as separate columns (encoding branch names with `/` is not needed); epoch numbers are compared only within the same `root_id`.

**Event states:**

| State | How it arises | Blocks root decisions |
|---|---|---|
| `pending` | `record-violation` with epoch journal unavailable | **yes**, always |
| `registered(E)` | `record-violation` with epoch journal available — `E` = last epoch number of the root at registration time; or completion of `pending` | while the root's last epoch number `≤ E` |
| — (marker) | human: `darkfactory trust marker resolve <event_id>` — audit marker with evidence | **does not change** the blocking rule: blocking is lifted only by an epoch with a higher number |

**Operations:**
- `record-violation` (§5.3): idempotent by `request_key` — a retry after a crash finds the row and returns the previous `event_id` and state, **no new epoch is assigned**; same `request_id` with different content — rejected (§5.6).
- `perimeter-status`: the publisher itself reads the head of the pinned `df-trust` branch. If its SHA ≠ `expected_snapshot_sha` — response `stale_snapshot` with the current SHA: the consumer reloads the trust context and retries (limited retries, then `Unavailable`); **the consumer cannot choose an old snapshot** — the publisher accepts only the one matching the current head. On match: if there are `pending` events for this root — in one transaction advances each to `registered(E)` with the last epoch number **of this snapshot**, then computes state relative to this snapshot's epochs. The response carries the snapshot SHA and last epoch number; the consumer verifies them against `Trust.root` and `Trust.epochs` (mismatch → `Unavailable`). The last epoch number of the snapshot is taken by the publisher from the accepted record or from the verified verdict of `op: trust` — per the observation lifecycle and invariant I (rev 11, above).
  **Not cached** (state recomputed; accepted record is not a cache): every call, including a retry with the same `request_id`, is recomputed; a retry does not duplicate `pending` transitions (they are idempotent in the transaction), but does not reproduce a previous resolution (exception to §5.6, like `read-token`). A request after `stale_snapshot` with a new `expected_snapshot_sha` is a **new** `request_id`; a retry of an unchanged request keeps the same id. `stale_snapshot` is a typed outcome in the response schema. The consumer adapter calls it **before each decision**; the consumer cannot write itself. Persistent journal unavailability → `unavailable` (correct fail-closed); restoration of availability gives progress without the original agent.
- Human: `inspect` (view), `resolve` (audit marker); rows are not deleted.
- **Without binding** (`trust.toml` absent, rev 9, stage 2a): `perimeter-status` → `unavailable: no_binding`, `record-violation` → `refused: no_binding`; events are not registered.

**Blocking rule.** A root decision is forbidden if there is an event for this `root_id` in state `pending` or `registered(E)` with `E ≥` the root's last epoch number. The state is computed by the publisher from `events` and `transitions`. An unreadable or integrity-failed database → `unavailable`.

**Database recovery** (corruption, loss): human only. A database restored from a backup or newly created **is not considered complete**: when brought into service, the publisher for each known installation root records a conservative event `registered(E)` with the last epoch number at the time of recovery (source — "database recovery"). Blocking is lifted only by the next epoch, which the human opens after verifying the perimeter; this way a forgotten event from an outdated copy does not become a resolution.

**Moment semantics** — conservative: epoch is assigned at registration or completion, not at detection time; `observed_at` is stored separately. Detection in E1 with registration after E2 opens → blocks until E3.

**Scope of propagation.** Within an installation, a registered event is **obligatorily** considered by all its consumers (shared database). Between installations (other machines), the spec A §6.3 constraint holds: until the human writes to the `df-trust` epoch journal, they are not required to stop.

**Operational limits.** Indices on `root_id` and `state`; `doctor` shows event count, database size, and free space; on write failure (disk) — explicit operation failure, confirmed transactions are not lost. Archiving outside v1 (limit — above).

**Tests:** detection → epoch journal unavailable → revoked privileges → restart without epoch change → blocking (`pending`) → journal available → `perimeter-status` → `registered(E)` → new epoch → unblocking; epoch transition between detection and registration; `record-violation` retry after crash between transaction commit and response (same `event_id`, no new epoch); two concurrent different events; two concurrent `perimeter-status` with `pending`; `--rebind` with the same `approval-policy` and branch change (old root events and messages do not apply in new root); abnormal writer termination → next `perimeter-status` (recovery in publisher process) → confirmed event in place; index/table desync, `UNIQUE` violation, unknown state → `unavailable`; recovery from outdated copy → conservative event per root; `resolve` does not lift blocking; client epoch number ignored; violation in `df-trust` only; storage exhaustion; 10,000 events — within operation budget; `perimeter-status` via real `sudo` by both roles.

### 6.2. Trust Source and Full Perimeter Check (`darkfactory setup-trust`)

Performed once per installation, in the human context, with human credentials. **Perimeter check credentials** (rev 11) — a separate short-lived fine-grained human PAT, read-only, "Only select repositories" = two trust repos; used only by the human perimeter check step (not by the publisher, not by model roles, not by merge precheck; never the history token); revoked after acceptance. A fine-grained token always reads public repos regardless of selection — the selection only limits administrative rights. Rights for called APIs (confirmed on the stand by calling each API, response code in evidence; 403/404 — "not verified", not "ok"):
`GET /repos/{r}` and merge settings, rulesets with `bypass_actors`, branch protection, deploy keys, `actions/permissions` — Administration: read; collaborators — Metadata: read; hooks — Webhooks: read; environments — Environments: read; plan — Plan: read (account). Third-party App installations on the repo are not visible to the PAT — a permitted unverified prerequisite confirmed by the human in the UI; the publisher verifies its own App by JWT (§6.1).

**Bootstrap order** (for empty repos; for already-used repos, temporarily removing protection is not allowed):
1. **Initial base.** The human creates `approval-policy` and `df-trust`; each gets a base branch with an initial commit. The initial base is committed separately from the first activation and is not declared as a PR merge.
2. **Final protection of trust repos:** trusted branch ruleset — PR only, force-push and deletion forbidden, `bypass_actors` empty or only from `POLICY_ADMINS`; `allow_rebase_merge = false`. Check **ruleset availability by plan**: private personal repos require GitHub Pro; mandatory protection unavailable → installation stop, without automatic visibility or plan change.
3. **Trust repo ruleset** — mandatory PR **without a mandatory second approve** by default (owner decision 2026-10-13): a trusted human controls the policy; a PR preserves a verifiable way to change it and maintains history. An additional mandatory approve is an explicitly chosen strengthening; the number of `POLICY_ADMINS` entries does not enable it; an existing stricter rule is not weakened by the installer. This applies only to trust repos — human approve of briefs and product nodes is always mandatory.
4. **Installation changes by human via PR:** in `approval-policy` — `policy/approvers.env`, `policy/actors.yaml`, `policy/modes.yaml` (first activation = `bootstrap_activation`); in `df-trust` — `source.env` (`POLICY_ADMINS`, source address and branch, `bootstrap_activation`) and `epochs.yaml` with one open epoch (anchor = `bootstrap_activation`). `df` provides templates. Before the first PR, the installer shows the content to be published (§2.3).
5. **Binding** `/etc/df/trust.toml` (§3.7) — human, via `sudo`; values (`repository_id`, branches) — from human arguments, root strictly parses what was written. The `approval-policy` branch pinned in `source.env` must be the default branch of the repo (spec A rev 18, C-2) — verified before writing. **History token profile** (rev 11): the human creates a separate minimal read-only token (classic without scopes or fine-grained "public repositories, read-only"); root writes the profile to `/etc/df/history-gh` (`root:df-history`, `0750`/`0640`, token in `hosts.yml`) and the key `history_gh_config_dir`; the token is not the perimeter check PAT. Root then verifies reading the root by the `trust-status` operation (§5.2); `unavailable` → installation not complete. Changing the root is a separate human operation `darkfactory setup-trust --rebind` with a new full check; runs of the previous root do not receive PR operations (§5.8; in 2a the root is verified only for perimeter operations, `df/publisher/perimeter.py:_check_root` `:1159–1167` — stage 3a plan item).

**History token key in 3a** (rev 11, O14 — accepted by owner 2026-11-04). Stage 3a readiness requires the key: without it the request budget is unpredictable (anonymous quota 60/h per host; this does not mean every anonymous call necessarily fails). Exact behavior:
- `setup-trust` without history token profile **does not complete**: binding is not written, reason named ("no history token profile");
- binding without key (written manually): `doctor` — `trust.history` row "violated"; candidate/finalize precheck — `refused: history_token_required` before calling the verifier; `perimeter-status`/`trust-status` work anonymously (a few requests) and carry the same reason as a warning in the response;
- key present, profile unreadable or self-report not clean — `unavailable` without anonymous fallback (spec A rev 18);
- **stage 2b installation without binding** (`trust.toml` absent) is unchanged: `perimeter-status` → `unavailable: no_binding`, stop merges as in 2b, candidate/finalize → failure with reason `no_binding`; same after installing stage 3a release without `setup-trust`.
6. **Full perimeter check** (spec A §6.2 a) of both trust repos from the human context: collaborators and rights, teams, deploy keys, App installations with permissions, rulesets with `bypass_actors`, merge settings, plan.

**Perimeter evidence** (`/var/lib/df/evidence/perimeter-<time>.json`): snapshot of facts, time, pinned `df-trust` identity, read SHA, epoch, `activation_commit`, checker login, list of permitted unverified prerequisites. This is a check record, not a source of authority.

### 6.3. Product Protection Profile

| Product | Profile v1 |
|---|---|
| Public personal repo | **fork** — recommended after spike acceptance; machine user without write access to upstream. **write** — allowed by explicit human choice, with the same guarantee as private (bypass is detected after delivery) |
| Private personal repo | **write** with bypass detection; enhanced profile not yet supported (private fork of a collaborator exists only while they have write access and is deleted with that access) |
| Organization | not supported |

The installer does not change product visibility and **does not switch to write automatically** if fork is unsuitable or the spike has not passed; the human chooses the profile; `doctor` always shows it alongside readiness. Mandatory product protections and end-to-end acceptance — in both profiles.

**Fork profile guarantee** (narrowed): executor credentials do not allow it to merge into upstream directly. This is not a claim that only the App can merge: the human owner retains their own authority.

**Fork profile spike — before stage 3b plan** (rev 11; on `df-roles-probe` stand; not performed as of 2026-11-04):
1. Direct merge is forbidden by **permissions**: after all reviews and checks, the machine user tries to merge a PR and receives a refusal; the App merges the same head (otherwise the block due to missing approve could be mistaken for a permissions check).
2. Both paths: brief-PR and candidate node, then finalize and stop-PR; resumption after interruption.
3. All operations requiring write to upstream (specifically PR labels); missing operations are not compensated by arbitrary API access through the publisher.
4. Distinguishing `base.repo`, `head.repo`, head SHA, reading content; deleting the source branch — a separate executor action with its own credentials; the App does not get access to the fork.
5. Machine user self-report on public trust sources: `permissions` field for each supported token type (§6.1).
6. CI and CODEOWNERS, including the first PR from a fork: running a workflow may require a separate human permission — this is a separate action from approving a brief. The installer's CI templates and the user's product requirements are verified. Success on bare GitHub does not imply compatibility of `approve_node` and adapters — that is verified separately.

### 6.4. Product Connection (`darkfactory setup-repo <owner/repo>`)

Each step is `plan → apply`; `apply` — human, human credentials.

**`plan` pins prerequisites:** `repository_id`, base SHAs, significant settings (rulesets, CODEOWNERS, collaborators, App installations, visibility, plan). If they change between `plan` and `apply` → new plan, not silent application. Plan and `apply` result — evidence.

**Order:**
1. **Profile** (§6.3) — human choice; written to `products.toml` with `repository_id`.
2. **Bootstrap order for an empty product:** initial base → installation changes by human (CODEOWNERS, CI templates) → final protection. Mandatory review enabled before the single human's installation PR would block the setup; for a used repo, protection is not removed — installation changes go through the normal path.
3. **Protection** (for a **new** product — here; for an **existing** product — only after the migration barrier, p.5): ruleset — mandatory approve, `dismiss_stale_reviews_on_push`, `require_last_push_approval`, `require_code_owner_review` (spec A D7), mandatory CI checks for the product; availability check by plan (private personal — GitHub Pro; unavailable — stop). Before the barrier, only preview of future protection is allowed for an existing product.
4. **CODEOWNERS** — only `human_approvers` logins; owns `/.github/`, CODEOWNERS itself, and **exact** human paths of briefs and bundle node files per spec A. Approval envelopes and other agent artifacts of spec A (§9.1) remain outside human paths — otherwise a second human approve is requested on finalize. The actual path mapping is verified (which owner applies to each protected and each agent path), owner validity. Existing product rules are preserved; conflicts are shown, not overwritten.
5. **`ACT_MODE[P]`** — human PR to `approval-policy`:
   - **new product** — `review`;
   - **existing product** — strictly per spec A §10: first entry `merge` → draining (`act.toml`) → completion or invalidation of all stages of live legacy requests → barrier check → activation of `review` and **only then** enabling D7 (p.3). Having an `ACT_MODE` entry does not mean the new profile is ready.
   **Preview** (§7.2, delivered in stage 3b) — twice: before proposing a change, and a repeated snapshot check before activation (before merging the policy PR): a new activation invalidates live `review/v1` requests of all products of the source (Q9). **Exception** (rev 11): first activation without preview is allowed only on a new isolated stand — a source without prior activations (first = `bootstrap_activation`), no product of any installation connected to it except the stand's product of the run, no live `review/v1` requests; the human sees the exact diff to be published (§2.3); conditions and diff — in evidence.
6. **Product models** in `models.toml` — optional.
7. **Agent rights — last**, only after the actual merge of installation PRs, completion of mandatory checks, and **confirmation of active protection** (intent in the journal does not prove this): the product App is installed on the product; machine user — collaborator (write) or makes a fork (fork profile).
8. **Repeated perimeter check** of trust sources: new rights did not affect them.

### 6.5. Drift

`plan` always compares desired with actual; a repeated `apply` is idempotent. A later discrepancy is shown by `doctor` as a level-3 violation with a reason; `df` does not fix it — correction is again `plan → apply` by the human. The **combined** active protection is verified (all rulesets and branch rules), not just the ruleset created by `df`. A new collaborator is a violation if their rights are not permitted by the profile. An unknown state does not become a violation but also does not preserve readiness.

---

## §7. Stage 4 — Readiness and Maintenance

### 7.1. End-to-End Product Acceptance (`darkfactory verify --product P`)

**A product-modifying operation:** before starting, `darkfactory verify` shows the PRs to be created, future merges, and the impact on product CI; the human confirms.

**Trial artifacts go through the real approval path.** The `.darkfactory/acceptance/<run>/` directory on the product is valid only if standard discovery and the node pipeline support it **without special exemptions**: equivalent CODEOWNERS, request rules, delivery, and envelope rules apply to it. Otherwise acceptance goes through a separate test route described in the stage 4 plan. "Outside product logic" means no impact on the application, not exclusion from governance and mandatory checks.

**Scenarios** — spec A §11.1 №1–4, **on both paths** (brief and node):
- №1 — human approved head, App merged: decision counted, for node — **envelope delivered**, pipeline continued;
- №2 — push after approve → old approve stale;
- №3 — revocation before delivery → refusal;
- №4 — approve from a login outside `human_approvers` → refusal.

`not_verified` for a mandatory scenario **blocks "ready"**. In particular, №4 requires a second human classified as `human` with no authority to approve; an agent outside `human_approvers` tests a useful but different case and does not substitute for №4. Using a separate stand for №4 — only by explicit amendment to the spec A acceptance matrix (currently none).

Plus safe perimeter checks on the product (rights self-report, ruleset, `allow_rebase_merge`, history format, journal validator without mutation). Destructive scenarios — stand only (spec A §11.1). `darkfactory verify` guides the human through the steps (multiple approve acts) and resumes after interruption.

**Acceptance evidence** (`/var/lib/df/evidence/verify-<P>-<time>.json`): product and its id; protection profile; pipeline release (id, digest); publisher and precheck versions; pinned `df-trust` identity, read SHA, epoch; policy source and used `activation_commit`; for each scenario and path — PR, review ID, head, delivery, merge commit, `merged_by`, outcome, and **`TrustRoot` for this scenario's decision** (snapshot may have changed between scenarios). Hash of **significant P configuration** defined by the schema: `/etc/df` sections related to P and common roles (without secrets), model selection for P roles, P rulesets and CODEOWNERS. A change to an unrelated product does not reset P's readiness.

### 7.2. Policy Change Preview (`darkfactory policy preview`)

Requirement of spec A §12 (Q9). Runs in human context with human credentials: process without root with tree and `site/` (§3.9); trust sources — via binding transport (§6.1); perimeter state — `sudo darkfactory trust status`, bound to the preview snapshot SHA, mismatch — "incomplete" (rev 11). **Minimum working version** (snapshot, product set, request classes, completeness) is delivered and accepted in **stage 3b** — it is needed before editing `modes.yaml` (§6.4 p.5); stage 4 develops maintenance.

- **Two inputs.** (1) **Before proposing a change** — `darkfactory policy preview --plan <directory>`: planned bytes of `policy/*` files (digest of set) against the current activation; this way the first view is performed before creating a PR and editing `modes.yaml`. (2) **Before activation** — `darkfactory policy preview --pr <N> --expect <digest>`: verifies bytes of policy files in the PR head against the viewed digest (mismatch → new view) and reassembles consequences on the current snapshot.
- **Snapshot:** policy bytes being verified (digest), current source activation, for each read product — SHAs of read heads. The preview answers relative to this snapshot.
- **Product set** — all `modes.yaml` entries of the current activation and proposed version, not just the installation registry; a product absent from the local registry does not prevent a GitHub read attempt.
- **Requests** are read from `review/v1` manifests on the corresponding SHAs (not from branch names or PR bodies).
- **Classes:** (a) already-stale requests (`policy_changed` and without this activation); (b) requests that **specifically** the proposed activation would invalidate; completed legitimate acts are not in the revocation list.
- **Completeness:** the list is "complete" only if the entire necessary set of facts is established. Incomplete if any product was not read, pagination was not completed, a manifest was not parsed. An incomplete list is never output as "no consequences".
- Before applying, prerequisites are rechecked; the preview does not guarantee that no new request was created after it.

### 7.3. Readiness Re-evaluation

| Change | Action |
|---|---|
| pipeline release, publisher or precheck version, significant P configuration, P profile, P ruleset or CODEOWNERS | level 4 removed: "end-to-end acceptance required, X changed" |
| new policy activation | previous acceptance result is not revoked; **compatibility of policy, roles, and protection is re-verified** (e.g., `human_approvers` change vs. CODEOWNERS, permitted merger change vs. product App); significant discrepancy removes readiness |
| unavailable mandatory fact | "data unavailable", not "ready" |

### 7.4. Update (`darkfactory update`)

1. A new release is built alongside (§3.2–3.5).
2. Before switching — checks: installation, roles (from their context), `/etc/df` schema compatibility, publisher protocol, state of live runs, product connections, rollback possibility.
3. `current` switch is atomic.
4. After switching, products get status "end-to-end acceptance required" until it completes; old "ready" status does not transfer to the new release. Acceptance mode runs through standard paths without bypassing permission checks.

A live run plays out on the pinned release as long as it is permitted; a request does not select an old publisher or old precheck — the fixed sudoers command reaches the **active** publisher, which checks request compatibility and run release admissibility. A revoked release stops the run with a reason; there is no automatic migration to a new version. Releases of live runs are not automatically deleted. A code rollback does not roll back the epoch journal, privilege revocations, violation markers, and GitHub facts; an old release cannot be activated if it does not understand the current mandatory constraints.

### 7.5. Trust Recovery (`darkfactory trust close-epoch`)

A helper, not automatic recovery. The human confirms `last_confirmed`, `valid_until`, `closed_reason`, the restored perimeter, and the new anchor. The helper verifies the admissibility of the atomic transition (spec A §6.3), shows consequences for historical acts by e1–e7 (§6.4), including `Unavailable` and ambiguity, and prepares a PR to `df-trust`; the human merges. The helper does not set a safe boundary by the command launch time and does not erase the violation marker.

**Accepted risk: false agent reports** (owner decision 2026-10-13). `record-violation` about a credential that the publisher does not hold (machine user self-report) — the publisher cannot verify this. An agent in `df-exec` can register a false event and thereby **in a consciously accepted way cause a denial of service for the entire group of products of the installation with a shared trust root** — this is stronger than stopping its own run, and is accepted consciously: narrowing the blocking scope to the sending product would allow other products to continue working after a **real** violation of the shared perimeter. The report does not give the agent authority to approve, change policy, or lift the block.

**Recovery order after a false (or unconfirmed) report** — human:
1. **Stop the source** of new reports (run, role, credential) — without this, the agent will block the next epoch too.
2. Complete `pending` registration (`perimeter-status` with epoch journal available), verify the perimeter (§6.2) and consequences of epoch closure (`darkfactory trust close-epoch` shows e1–e7).
3. Close the epoch by human action (PR to `df-trust`).
4. Verify that all installation consumers see the new state (`doctor --product` for each product of the root).

A retry of an already-registered request preserves the previous event and its epoch (idempotency by `request_key`, §6.1).

**Perimeter events** (`darkfactory trust marker inspect|resolve`, human, `sudo`). A `registered(E)` event stops blocking when an epoch with a number greater than `E` appears (spec A §6.3); a false agent report is recovered the same way — by the human closing an epoch (the number is set by the publisher; "event from the future" is impossible). `resolve` — an audit marker with evidence; does not lift blocking (only an epoch with a higher number does that). A corrupted database is recovered only by the human (§6.1, "Database recovery": conservative event per root). The agent cannot delete or modify events (§2.2); stage 4 acceptance verifies this.

---

## §8. `doctor`

- `darkfactory doctor` — level 1 and product summary **without combining into a single green status**; `darkfactory doctor --product P` — levels 1–4 for P and protection profile.
- For each check — status `ok` / `violated` / `not verified` / `data unavailable`, reason, time. Brief output — achieved level and first blocking reason; verbose and machine-readable (`--json`) — all detected problems.
- Role checks are run via the launcher; a root check does not prove isolation.
- `doctor` does not replace checks before each publication and merge (spec A).
- **Checks with side effects** (rev 11): `publisher.precheck` and `trust-status` always launch a real `precheck serve`, which reaps role remnants older than `REAP_AFTER` (§5.4); the publisher creates an observation, may register a finding, and accept a new root head (§6.1, observation lifecycle). No other changes are made by `doctor`.

---

## §9. Modes (A, B, C) and Development Mode

- **B** — standard mode (this spec).
- **A** (PR from human account, review and merge — agent account, as in the current fleet) and **C** (manual approve without agent merge) — explicit installation modes; do not reach "ready" per profile B; `doctor` names the mode.
- **Development mode** — tools from working checkouts, one OS account, trust binding not from root: allowed for tool development; no "ready" level.

---

## §10. Spec B Acceptance (by Stage)

| Stage | Acceptance |
|---|---|
| 1 | §3.8, CI on both platforms (macOS — real macOS) |
| 2a | §4.5 on both platforms via real launcher, except three merge rows (head change, idempotent merge retry, check after timeout); GitHub rows — on stand (`workflow_dispatch`, environment with owner approval) |
| 2b | three merge rows §4.5 live on stand on the stop route (rev 10); `df-precheck` §4.5 rows and positive stop through the full chain — root CI on both platforms; candidate and finalize in 2b **not implemented** (refusal until stage 3, their acceptance — in row 3); brief — refusal until part C |
| 3a | **trust:** bootstrap order on empty stand trust repos; showing content to publish; plan without rulesets → stop; `allow_rebase_merge = true` → stop; C-2; request table §6.1 on stand; live `perimeter-status`/`trust-status` with binding; rewritten `df-trust` history → finding and cold path; **H1 → H2 → H1 return** when both SHAs were previously accepted — finding, and after restarting publisher and verifier; switching to another already-verified branch → finding; **interruptions** after creating observation, after sending verdict, before and after `COMMIT` registration, before and after `COMMIT` head advancement — each retry is either `unavailable` or the same finding/event; loss of finding and `clear` is not allowed; repeated delivery does not assign a new epoch; fresh checks with unchanged SHA (visibility or settings changes detected by the corresponding operation); **acceptance race**: two publishers on (A, H1) and (A, H2), first stopped just before the write transaction, second accepts H2 — first observation "superseded", H1 not written over H2, subsequent branch rollback to H1 → finding; **observations and I**: lost verifier response after detecting rewrite, then branch returned to A — retry evaluates the same pair (A, H) by SHA and registers the same finding, `clear` not issued before that; H → A return before registration; two identical observations (one row), two different with shared A (both complete, CAS of one supersedes other without losing findings); `trust-status` with H = A with temporarily removed ruleset — finding is registered if ruleset is still removed at registration; lost `op: merge` response — observation incomplete, no merge, no `clear`; H journal unavailable — `unresolved`, H not accepted, `unavailable`; H commits unreadable — `history_unverifiable`; database recovery with incomplete observations — conservative completion per K, root listed; **K**: lost `op: merge` response after finding in `approval-policy` history, then policy rolled back — repeated evaluation per pinned P finds same finding, no `clear`; **temporary precheck timeout** — retry on same inputs gives same outcome, no root stop until next epoch; repeated `merge` observation evaluation never gives `PUT`; deleted objects of pinned P → conservative event; `--rebind` of same triple or verifier version change with open observation → conservative event, not endless `unresolved`; database restored without root R1, then `--rebind R1` — conservative admission of R1; **merge admission**: blocking event registered by another call during precheck — positive verdict, but `perimeter_blocked` refusal in admission transaction, no `PUT`; **registration epoch**: finding of old observation at current epoch E2 — `registered(E2)`, block until E3; **verdict size**: all allowed "kind × role" combinations with maximum-length details in multi-byte UTF-8 and 64 epochs — verdict ≤ 32 KiB, codes in place; `POLICY_ADMINS` of 4000 names — compact descriptor, verdict within budget; 65 epochs — `unsupported_size: epochs`, conservative event, refusal text and `doctor` name the exit; **65 epochs → new root (journal with one epoch) → `--rebind` → new run** — new root not blocked by old root events, old root run does not receive PR operations; **context identity**: parallel `merge` (A, X, P) and `trust-status` (A, A) — two observations, `trust-status` completion does not complete `merge`, lost `merge` response remains a barrier; two findings of same kind with different P — two events; repeated `merge` evaluation via `op: trust` returns `policy_history_break` and registers it, no `PUT`; **P chain**: `source.env` branch on X ≠ default branch — `policy_branch_mismatch`; verdict with correct P but different range set — not verified; **`source.env`**: journal unchanged, `bootstrap_activation` changed — incremental and cold paths give same refusal; **stateless verifier**: deleting `~df-precheck/` between calls does not change outcome; **`--rebind`**: R1 → R2 → R1, R1 rewritten while absent — finding per old A1; repeated binding of same triple with different params — cold check, history preserved; database recovery with root only in `trust_heads` — root accounted for; **cold path measurement row**: `df-trust` stand branch with N = 50 first-parent commits (5 of which change the journal), empty facts after administrative tree update (new `admin_digest`), both OS, runner network — `op: trust` time and request count; result sets v2 deadlines and supported history length in README; row "passes" if the run completes and v2 deadlines are set by it; history token key (O14): without key — diagnostics by name (`setup-trust` does not complete, `doctor` `trust.history` "violated", candidate/finalize — `history_token_required` refusal), stop and 2b installation without binding unaffected; App on trust repo → violation; non-`df-history` member does not read profile; `gh`/`git` launch contract (draft devtools#693 row — becomes permanent here); **candidate and finalize precheck** (rev 10): positive candidate with act on final head, D16 refusal on extraneous file in early commit with clean final commit (evidence narrowing to `*.json` — paired pipeline and precheck test, O6), approve before evidence commit not counted, finalize on delivered request (`review_id` from delivery decision) accepted, incorrect envelope set or content — refusal, merger substitution, different `admin_digest` and different snapshot SHA — refusal; positive candidate and finalize through full chain — root CI both OS; live merge of both kinds on stand; stop with binding (`trust_root` — identity); **update:** direct 2b → 3a (stop works, v2 — refusal by name before import), recovery by reinstallation |
| 3b | spike §6.3 (before plan; including self-report by token type); bootstrap order for empty product; existing product order (D7 after barrier); minimum preview with incompleteness; `plan → apply` with changed prerequisites → new plan; drift; plan without rulesets → stop; agent rights after confirmed protection; finalize and stop attestations accepted by ruleset with D7 and CODEOWNERS |
| 4 | §7.1 on stand and on real product; preview with incompleteness (unavailable product, unreadable manifest); `update` with live run and revoked release; `close-epoch` on stand |

Without credentials for live verification — `not_verified`; `not_verified` blocks stage acceptance, except **exceptions approved by the owner by name in stage evidence** (rev 11): such a row remains visible as "not verified, exception accepted" and does not become PASS (example — operator row §4.5 (ii): host administrator outside the isolation promise).

**Owner decisions (rev 11).** Owner's words 2026-11-04: "O8/O9 I approve on df-roles-probe-policy and df-roles-probe-trust"; "O1–O7 and O10–O14 I accept per recommendations"; about the product stand — "let's use df-roles-probe" — in the formulations below, including amendments from external review S3-B11. The review text (including inserted text) is not an owner approval; approval — only these owner words. Revision 11 signed by owner 2026-11-04 ("I sign") after convergence of the trust state contract (r6) and the spec+plan pair (pair r4).

| # | Decision | Where | Status |
|---|---|---|---|
| O1 | stage 3 split into 3a/3b, spike — before 3b plan | §2.5, §10 | accepted by owner 2026-11-04 |
| O2 | code executors with YAML: `df-precheck` (`op: trust`, precheck), human process without root with `site/`; root and publisher — stdlib | §3.9, §6.1 | accepted by owner 2026-11-04 |
| O3 | history token — shared profile `/etc/df/history-gh`, `df-history` group (publisher, verifier, operator). The operator gets **full rights to read and extract the token**; excluding from the group does not revoke copies — revocation = reissuing the token | §4.1, §6.1 "Boundary"; measurement draft devtools#693 | accepted by owner 2026-11-04 |
| O4 | epochs for publisher — `op: trust` in `df-precheck`, durable accepted head in `events.sqlite`, each transition checked, violation registered before head accepted (write-ahead); no second parser. Mechanism simplified by rechecks R2/R3: single state owner — publisher (accepted heads, observations, events in `events.sqlite`), verifier stateless, invariant I, violation registration independent of head advancement, `source.env` → cold path; R4 — meta-invariant K (reproducible ⇔ all immutable route inputs pinned; for `merge` — also `approval-policy` head) and final merge admission — meaning of decision unchanged; conservative stops — only on actual state loss or supported volume exhaustion (§6.1 "Cost of K") | §6.1 | accepted by owner 2026-11-04 |
| O5 | bundle catalog and DAG variant source — `products.toml` | §5.4 | accepted by owner 2026-11-04 |
| O6 | edge-check evidence admission narrowed to `*.json` and in-pipeline; paired test of pipeline and precheck | §5.4, §10 | accepted by owner 2026-11-04 |
| O7 | operator row — two results, exception does not become PASS | §4.5, §10 | accepted by owner 2026-11-04 |
| O8 | stage 3a stand — new empty public `df-roles-probe-policy`, `df-roles-probe-trust` (trust repos); product stand — existing public `df-roles-probe` (ruleset 24926051), write profile before spike; **owner account — only on `df-roles-probe`, `df-roles-probe-policy`, `df-roles-probe-trust`** (`df-roles-probe` approved 2026-10-12, two new — 2026-11-04; no new product repo); current owner `approval-policy`/`df-trust` are not to be touched | stage 3a plan | accepted by owner 2026-11-04 |
| O9 | (a) first activation without preview only on isolated stand (§6.4); (b) temporary fine-grained human PAT **read-only** on `df-roles-probe-policy` and `df-roles-probe-trust`, used only by the human perimeter check step, revoked after acceptance | §6.2, §6.4 | accepted by owner 2026-11-04 |
| O10 | pipeline table — stage 4 | §2.5 | accepted by owner 2026-11-04 |
| O11 | rewritten `df-trust` history (including returning to a previously-verified SHA) — perimeter finding and cold path | §6.1 | accepted by owner 2026-11-04 |
| O12 | pinning `gh` 2.102.1 as the approved CLI (starting proposal); accepted based on reproducible result on both OS — stage 3a "launch contract" acceptance row (draft devtools#693 not independently re-verified) | §3.10 | accepted by owner 2026-11-04 |
| O13 | `df-history` membership includes operator — this is the right to read and extract the token, not just see status | §4.1, §6.1 "Boundary" | accepted by owner 2026-11-04 |
| O14 | history token key (`history_gh_config_dir`) is mandatory for stage 3a readiness — for predictable request budget (anonymous quota 60/h per host vs. ≈ 20–40 requests per decision); absence of key does not break stage 2b installation and its stop merge; scope — §6.2 "History token key in 3a" | §6.1, §6.2 | accepted by owner 2026-11-04 |

---

## §11. Out of Scope

GitHub organizations; private trust sources (App-reader canceled in rev 2); container role profile; enhanced private product profile; model proxy; Windows; automatic account creation.

---

## §12. Relationship with Spec A

Spec B does not introduce its own interpretation of trust. It relies on spec A **rev 18** (rev 11; previously rev 16): trust root `df-trust` with protected binding and snapshot-based reading; in v1 — public trust sources only; perimeter self-report by each process for the credentials it holds; violation markers in the installation's protected storage. Rev 17 — editorial (command name `darkfactory`). **What rev 18 changes for B:**
- **C-1, history token:** reading trust sources may use a read-only token named in the binding (`history_gh_config_dir`); it is a held credential with self-report; configured but broken → `unavailable` without anonymous fallback. In B: profile `/etc/df/history-gh`, group `df-history`; O14 requirement for stage 3a readiness; behavior in §6.1, §6.2.
- **C-2, `source.env` branch:** must be the default branch of the `approval-policy` repo. In B: verified before writing the binding (§6.2 p.5); bootstrap order updated.
