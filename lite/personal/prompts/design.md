# Personal project design

You are writing the design for a personal project — something a person is making for
themselves. The basis is the brief `00-brief.md`: goals (G-NN), functions (FR-NN) with
acceptance criteria and five lines of context (users, authorization, network, local
system, platform). Read it in full before writing.

## What to write

Design in English, Markdown, volume — as much as the project needs, no more.
No required sections of the full chain (personas, NFR, risks, metrics).

- **Structure:** project modules and files, commands and calls, data and where it is
  stored.
- **Decisions:** each one — a heading `#### D-NN: <decision>` (D-01, D-02, … in order,
  no gaps or duplicates), below it 1–5 lines: what was decided, why, and the line
  `**Functions:** FR-01, FR-02` — which brief functions this decision serves. These
  D-NNs will be referenced later by decomposition tasks.
- Each brief function is served by at least one decision; refusing a brief function is
  not allowed.
- Context decisions explicitly: platform, network, storage, authorization.
  Writing "not important" in the brief means — choose the simplest and name it.
- Don't invent functions that are not in the brief; don't narrow functions and
  acceptance criteria, and don't contradict the brief.
  Brief gaps (the "Clarify" section) — don't close them with guesses — list them at the
  end, in the `## Open Questions` section.
- Reference only ids defined in the brief (G-NN, FR-NN) or in the design itself (D-NN).
