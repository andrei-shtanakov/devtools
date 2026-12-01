# df-trust workflow template

`.github/workflows/epochs.yml` validates PRs to the epoch log `epochs.yaml`
(`governance/act_epochs.py --check-transition`): only an atomic transition is allowed
(close the last epoch + add the next one) or a correct bootstrap;
`epochs[0].anchor` must always equal `BOOTSTRAP_ACTIVATION` from `source.env`.
Files are read from committed HEAD (`git show`), not from the working tree; a symlink
or non-regular file is a rejection.

Before use, replace `DEVTOOLS_REPO`, `DEVTOOLS_REF`, and the branch (`DF_TRUST_BRANCH_PLACEHOLDER`) in
`on.push.branches` (default branch of df-trust, `df_trust_branch`; set by
`df setup-trust`) (full SHA of the devtools release with Task 10a).
The CLI is run from a devtools checkout at that SHA in the trusted form
(`uv run --frozen --exact --no-config --no-env-file`,
`python -I`, uv version pinned with `UV_VERSION`); the PR tree (`df-trust/`)
is passed only as `--repo`.

Exit codes: 0 allowed, 1 disallowed transition/bootstrap/unreadable input,
2 `BASE_SHA` is not a commit or argument error. If `github.event.before` is null
(branch creation), the fetch fails — the check rejects (fail-closed).

## Mandatory protection (otherwise the check is advisory only)

On `pull_request`, GitHub takes the workflow file from the PR itself: a PR can rewrite
`epochs.yml`, `DEVTOOLS_REF`, or replace the step with `true`. Therefore in df-trust:

1. The job with context `check-transition` (job name; `epochs / check-transition` is
   only the UI label) — **required status check** in the default branch ruleset with
   "Require branches to be up to date before merging"
   (otherwise the check may run against a stale base);
2. By default (single person): only humans write to df-trust (agents have no write
   access, the ruleset enforces PRs only); the merging human **must** personally review
   any PR touching `/.github/`, `/source.env`, `/epochs.yaml`,
   especially PRs from forks: in a public repo anyone can open a PR (including a machine
   user), and the PR's workflow runs on `pull_request`, so a green CI is not sufficient
   (CI does not guard `source.env` itself, except for the first epoch's anchor).
   Strengthening — by explicit decision (spec B §6.2): with >=2 people, `CODEOWNERS` on
   those paths and "Require review from Code Owners"; the number of `POLICY_ADMINS` does
   not automatically enable it. As a mandatory rule for a single person it would block
   bootstrap and every log edit;
3. The trigger includes `edited`, so changing a PR's base re-runs the check.

The entire template is authority-root in devtools (`templates/df-trust/`).
