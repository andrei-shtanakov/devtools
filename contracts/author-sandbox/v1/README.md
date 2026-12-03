# contracts/author-sandbox/v1

The contract of the author agent's sandbox: the design is
`docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md` (rev 3.1, §14, §19),
the plan is `spec/author-agent-sandbox-tasks.md`.

| File | What it defines | Who reads it |
|---|---|---|
| `admitted.toml` | the admitted executables of the harness (`realpath`, sha256, macOS, the profile template) | the launch boundary `governance/author_launch` (TASK-003/005); the operator adds to it in step H2 |
| `spawn-sites.toml` | the exceptions to the rule of permitted process launch forms in `governance/` | the invariant test `tests/test_author_sandbox_invariant.py` (TASK-005) |

The directory is authority-root (`contracts/authority-root/v1/paths.env`) and is
part of spec-runner's `harness_files` (the `contracts` entry): edits are merged
only by a human.

**Boundary of the guarantees (§19 item 3).** The sandbox has limited guarantees;
it is not full isolation of the agent (§17). The list of spawn sites and the
delegation invariant protect against a direct and an accidental bypass of the
boundary, but they do not prove the safety of arbitrary runner code: a
deliberate bypass through unprotected code is a residual risk of PR review.
