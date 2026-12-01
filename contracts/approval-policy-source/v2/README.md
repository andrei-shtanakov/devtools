# approval-policy-source v2

Coordinates of the trusted policy source for the `review/v1` act
(spec `docs/superpowers/specs/2026-10-12-approval-act-review-design.md` §6).

- `source.env` — repo, branch, `BOOTSTRAP_ACTIVATION`, `POLICY_ADMINS`; written by a
  human (step H2). Key `POLICY_ADMINS` (upper-case, as in v1 and `ssot_env`) is
  `policy_admins` from the spec.
- `epochs.yaml` — trust epoch log (§6.3); the only mutation is atomic closure of the
  last epoch + addition of the next; validator —
  `governance/act_epochs.py`. Closing timestamps (`valid_until` and others) —
  quoted ISO strings, not native YAML dates.

Directory under authority-root: a PR changing it is merged by a human. `v1/` remains
for the legacy path.
