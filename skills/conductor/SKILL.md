---
name: conductor
description: Fleet advisor — what matters most right now, why an issue/item is not closed, who is waiting for whom. Use for questions like "why is X not closed", "what's next", "who is waiting for what".
---

# conductor — advisor (slice 0)

Writes nothing to the fleet. Commands from devtools:

- `make conductor ARGS=status` — focus areas, queue with `why`, "decisions needed",
  cycles, waits, questions for the owner.
- `make conductor ARGS="why <node>"` — chain from the node to its leaves with
  `need/actor`; `<node>` is `todo://<repo>/<id>`, `<repo>#<N>` or `<repo>!<N>`.
- `make conductor ARGS="plan --level 3"` — what conductor would do at level 3
  (`launch?` — authority-root not checked yet).
- `make conductor ARGS="record out/conductor/replays/<date>"` — save inputs;
  `python -m conductor status --replay <dir>/inputs.json` — analysis without network.

When answering the user, quote the `why` line and say `partial` if the graph is
incomplete: "no blockers" is not asserted on an incomplete graph.
