# df-trust workflow template

`.github/workflows/epochs.yml` checks a PR into the epoch journal `epochs.yaml`
(`governance/act_epochs.py --check-transition`): only an atomic transition is
allowed (close the last epoch + append the next one) or a correct
bootstrap; `epochs[0].anchor` must always equal `BOOTSTRAP_ACTIVATION`
from `source.env`. The files are read from the committed HEAD (`git show`), not
from the working tree; a symlink or a non-regular file is a refusal.

Before use, replace `DEVTOOLS_REPO`, `DEVTOOLS_REF` and the branch (`DF_TRUST_BRANCH_PLACEHOLDER`) in
`on.push.branches` (the default branch of df-trust, `df_trust_branch`; set by
`df setup-trust`) (the full SHA
of the devtools release with Task 10a). The CLI is run from a devtools checkout
at that SHA in the trusted form (`uv run --frozen --exact --no-config --no-env-file`,
`python -I`, the uv version is pinned by `UV_VERSION`); the PR tree (`df-trust/`)
is passed only as `--repo`.

Exit codes: 0 allowed, 1 a disallowed transition/bootstrap/unreadable input,
2 `BASE_SHA` is not a commit or an argument error. If `github.event.before`
is all zeros (branch creation), the fetch fails — the check refuses (fail-closed).

## Mandatory protection (otherwise the check only advises)

On `pull_request` GitHub takes the workflow file from the PR itself: a PR can
rewrite `epochs.yml`, `DEVTOOLS_REF` or replace the step with `true`. Therefore
in df-trust:

1. the job with the context `check-transition` (the job name; `epochs / check-transition` is only a label in the UI) is a **required status check** in the ruleset
   of the default branch with "Require branches to be up to date before merging"
   (otherwise the check may run against a stale base);
2. by default (one human): only humans write to df-trust (agents have no
   write access, the ruleset is PR-only); the merging human **must** personally
   review any PR that touches `/.github/`, `/source.env`, `/epochs.yaml`,
   especially PRs from forks: in a public repo anyone can open a PR (including
   a machine user), the workflow of such a PR is executed on `pull_request`, so
   a green CI is not enough for it (the CI itself does not guard `source.env`,
   apart from the anchor of epoch 1). Strengthening is by an explicit decision
   (spec B §6.2): with >=2 humans, `CODEOWNERS` on these paths and "Require
   review from Code Owners"; the number of `POLICY_ADMINS` does not enable it
   automatically. As a mandatory rule for one human it would block the
   bootstrap and every edit of the journal;
3. the trigger includes `edited`, so that a change of a PR's base reruns the check.

The whole template is authority-root in devtools (`templates/df-trust/`).
