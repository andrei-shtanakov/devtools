# approval-policy-source v2

The coordinates of the trusted policy source for the `review/v1` act
(spec `docs/superpowers/specs/2026-10-12-approval-act-review-design.md` §6).

- `source.env` — the repo, the branch, `BOOTSTRAP_ACTIVATION`, `POLICY_ADMINS`;
  written by a human (step H2). The key `POLICY_ADMINS` (upper case, as in v1
  and `ssot_env`) is the `policy_admins` of the spec.
- `epochs.yaml` — the journal of trust epochs (§6.3); the only mutation is an
  atomic closing of the last epoch + appending the next one; the validator is
  `governance/act_epochs.py`. The closing timestamps (`valid_until` and the
  others) are quoted ISO strings, not native YAML dates.

The directory is under authority-root: a PR that changes it is merged by a
human. `v1/` stays for the legacy path.
