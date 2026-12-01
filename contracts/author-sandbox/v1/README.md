# contracts/author-sandbox/v1

Author agent sandbox contract: design
`docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md` (rev 3.1, §14, §19),
plan — `spec/author-agent-sandbox-tasks.md`.

| File | What it defines | Who reads it |
|---|---|---|
| `admitted.toml` | Admitted harness executables (`realpath`, sha256, macOS, profile template) | Launch boundary `governance/author_launch` (TASK-003/005); operator adds entries at step H2 |
| `spawn-sites.toml` | Exceptions to the rule of permitted process launch forms in `governance/` | Invariant test `tests/test_author_sandbox_invariant.py` (TASK-005) |

Directory is authority-root (`contracts/authority-root/v1/paths.env`) and is in
`harness_files` for spec-runner (entry `contracts`): changes are merged by a human only.

**Guarantee boundary (§19 p.3).** The sandbox provides limited guarantees, not full
agent isolation (§17). The list of launch sites and the delegation invariant protect
against direct and accidental bypass of the boundary, but do not prove safety of
arbitrary runner code: intentional bypass through unprotected code is a residual PR
review risk.
