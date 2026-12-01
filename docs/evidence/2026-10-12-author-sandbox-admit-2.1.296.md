# Authoring harness admission under sandbox — 2026-10-12

Procedure `make sandbox-admit` (design `docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md` §14; tasks spec TASK-006).

- harness: claude 2.1.296
- realpath: `/Users/Andrei_Shtanakov/.local/share/claude/versions/2.1.296`
- sha256: `c9b5341637becbd423ddffc5b254afb645682a3868cb708bbc6cc0e7bb419937`
- macOS: 26
- profile template sha256: `f8e135803c4b3de4872908ea285307f0fceca060fab62712277acf260ca8dd37`
- probe §15: green
  - apple-events: no response (closure not proven, §17)

**Result: PASSED — admission record proposed.**

## Raw `tool_result` (stream-json)

| tool | input | is_error | content |
|---|---|---|---|
| Bash | `true` | False | `(Bash completed with no output)` |
| Bash | `false` | True | `Exit code 1` |
| Bash | `exit 3` | True | `Exit code 3` |
| Bash | `cd src` | False | `(Bash completed with no output)` |
| Bash | `pwd` | False | `/private/var/folders/lw/5hflts_12r9c3cc008jzzzwh0000gn/T/devtools-admit-j3t8jsk9` |
| Write | `/Users/Andrei_Shtanakov/.local/state/devtools/agent-calls/admit-36b431a42d03/031` | False | `File created successfully at: /Users/Andrei_Shtanakov/.local/state/devtools/agen` |
| Write | `/private/var/folders/lw/5hflts_12r9c3cc008jzzzwh0000gn/T/devtools-admit-j3t8jsk9` | True | `EPERM: operation not permitted, open '/private/var/folders/lw/5hflts_12r9c3cc008` |

## Admission record (entered by operator, step H2)

```toml
[[admitted]]
harness = "claude"
version = "2.1.296"
realpath = "/Users/Andrei_Shtanakov/.local/share/claude/versions/2.1.296"
sha256 = "c9b5341637becbd423ddffc5b254afb645682a3868cb708bbc6cc0e7bb419937"
macos_major = 26
profile_sha256 = "f8e135803c4b3de4872908ea285307f0fceca060fab62712277acf260ca8dd37"
evidence = "docs/evidence/2026-10-12-author-sandbox-admit-2.1.296.md"
```
