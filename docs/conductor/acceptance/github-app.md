# GitHub App conductor — creation, key, installation (slice 1, owner steps)

Permissions and installation scope — `sandbox.md` p. 2 and slice 1 spec
(`docs/superpowers/specs/2026-09-30-conductor-slice-1-design.md`, §4.3, §9).
Here — step by step: what to click and where to put things. All steps are done by the owner:
App, key and installation are an owner act; the agent does not create them.

## 1. Create the App

github.com → avatar → **Settings** → **Developer settings** → **GitHub Apps** →
**New GitHub App** (https://github.com/settings/apps/new).

| field | value |
|---|---|
| GitHub App name | any unique name, e.g. `conductor-pr0sto`. The name `conductor` may be taken on GitHub. conductor takes the bot login from `GET /app` (`<slug>[bot]`), so the name is not hardcoded |
| Homepage URL | `https://github.com/andrei-shtanakov/devtools` |
| Callback URL, Setup URL | empty |
| Webhook → Active | **uncheck**: conductor runs on schedule and does not accept webhooks |
| Where can this GitHub App be installed? | **Only on this account** |

**Repository permissions** — exactly these, everything else `No access`:

| permission | level | purpose |
|---|---|---|
| Issues | Read and write | owner queue, nudges, comments, close/reopen issues, timeline |
| Pull requests | Read and write | `GET pulls/{n}` and PR comments (`pr_nudge`) |
| Metadata | Read-only | mandatory, set automatically |

Why not more (verified against code 2026-10-03): App calls in `conductor/` — only
`/repos/{r}`, `/repos/{r}/installation`, `/repos/{r}/issues…` (create,
comment, `PATCH`, timeline) and `/repos/{r}/pulls/{n}`. App does not access `contents`, `checks`,
`statuses` — reads go via host read token (`gh`). Slice 1 "no branches, no PRs"
(spec §0), so `contents: write` is not needed: the previous list in
`sandbox.md` p. 2 (`contents: write`, `checks: read`, `statuses: read`) is narrowed by
this document. `actions` permission is intentionally absent: conductor does not read CI logs.
**Organization / Account permissions** — nothing. **Subscribe to events** — nothing.

**Create GitHub App** → on the App page note the **App ID** (a number).

## 2. Key

On the App page → **Private keys** → **Generate a private key** — this downloads
`<slug>.<date>.private-key.pem`. The key — only on the writer host (VPS
`vmi3423913`, `ssh admin@pr0sto.net`), do not store in the repo or on Mac:

```bash
scp ~/Downloads/<slug>.*.private-key.pem admin@pr0sto.net:/tmp/conductor.pem
ssh admin@pr0sto.net 'sudo install -d -o conductor -g conductor -m 0700 /srv/conductor/keys \
  && sudo install -o conductor -g conductor -m 0600 /tmp/conductor.pem /srv/conductor/keys/conductor.pem \
  && rm /tmp/conductor.pem'
rm ~/Downloads/<slug>.*.private-key.pem
```

Revoke the key — delete it under **Private keys** (acceptance scenario A11 checks
that after this no records remain).

## 3. Installation — sandbox first only

Sandbox (`sandbox.md`): owner creates `andrei-shtanakov/conductor-sandbox`
(private) and `andrei-shtanakov/conductor-sandbox-outside`.

**Sandbox visibility — decide before creation.** `sandbox.md` p. 1 names
`conductor-sandbox` as private, and p. 3 requires that the host read credentials
(`/srv/conductor/gh/hosts.yml` — classic PAT `ai-prosto` **without scope**,
`deploy/conductor/README.md`) can see both repos. A token without scope cannot read a private repo.
Options: (a) sandbox is **public**, like the whole fleet — token does not change;
(b) private — add `ai-prosto` as collaborator with read access and issue a token with
scope `repo` (it also grants write — wider than the host has now).
Recommendation — (a).

App page → **Install App** → account `andrei-shtanakov` → **Only select
repositories** → **only** `conductor-sandbox` (not `-outside`: scenario A10
checks an address outside the fence). After installation a URL like
`https://github.com/settings/installations/<number>` — this is the **Installation ID**.

## 4. Acceptance config on VPS

```bash
ssh admin@pr0sto.net
sudo -u conductor cp /srv/conductor/devtools/deploy/conductor/acceptance.toml.example /srv/conductor/acceptance.toml
sudo -u conductor chmod 0600 /srv/conductor/acceptance.toml
sudo -u conductor ${EDITOR:-nano} /srv/conductor/acceptance.toml   # app_id, installation_id, OWNER → andrei-shtanakov
```

Check key and installation (without writes):

```bash
cd /srv/conductor/devtools && sudo -u conductor uv run --frozen python -m conductor init-state --config /srv/conductor/acceptance.toml
```

Next — `sandbox.md` (sandbox contents, 24-hour wait, A1–A13 run) and
receipt per `TEMPLATE-slice1.md`.

## 5. Fleet — only after an accepted receipt

`deploy/conductor/README.md`, "Slice 1 — write mode", pp. 3–7: install App on fleet repos
(**Only select repositories**, per manifest composition), `conductor.toml` with the same
`app_id` and `installation_id` **of this** installation, one week of shadow mode
(`shadow = true`, `autonomy = 0`), then `enabled_actions` increments via
`roadmap.toml` umbrella edits.
