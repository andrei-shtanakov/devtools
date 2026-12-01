# Live runs of the darkfactory skill — 2026-11-19

Owner checklist for #766 slice 5 (skill `skills/darkfactory/`, installation
`install.sh` to `~/.claude/skills/darkfactory`).

**Status: awaiting owner run.** The fields below are empty until the run is completed.

Common fields (fill in once):

- Claude Code Desktop version (About): ________
- CLI version (`claude --version`): ________
- devtools commit (`git -C ~/darkfactory/devtools rev-parse --short HEAD`): ________
- OS: ________

## Step 0. Desktop sees the skill

1. `sh ~/darkfactory/devtools/install.sh`; the output contains a line `Skill: <path>`,
   the directory has `.installed-by-darkfactory`, `SKILL.md`, `reference.md`.
2. Fully restart Claude Code Desktop.
3. In the target repo, ask Claude: "what skills do you have?" (or open the list
   `/`). Look for `darkfactory` with the description "Leads DarkFactory as a conversation…".
4. Record: visible / not visible (if not visible — directory, Desktop version, response text): ________
5. Bash permission requests (frontmatter `allowed-tools: Bash(dfl:*)`):
   total count during step 0 and runs A–B, which commands (`dfl …`, full
   path `~/.local/bin/dfl`, other): ________

## Run A. Personal path in Desktop up to integration-PR

Topic: ________ . Start phrase: "new topic for DarkFactory: …" in a repo where
`dfl run` has not been run yet (first `dfl status` — "not registered").

- run_id / run directory: ________
- First `dfl status` in a fresh repo: skill proceeded to new topic without
  `dfl report` (yes/no, what it said): ________
- Before `dfl run` after "Correct?" → "yes" skill warned about long startup
  (yes/no): ________
- `dfl run` / `dfl answer --items` went to background (yes/no; was there a timeout break): ________
- How the skill learned of completion and what it told the user: ________
- spec-PR merged by `dfl` itself (link): ________
- Reached an open integration-PR (link; merge — human): ________
- Bash permission requests in this run (count): ________
- Where manual assistance was needed (what, why): ________
- Cost (tokens / time / paid calls): ________
- Conclusion (what works, what doesn't): ________

## Run B. Enterprise in Desktop up to approved W5

Topic: ________ .

- run_id / run directory: ________
- Reached approved W5 (link/traces): ________
- `dfl answer --items` and `dfl run` ran in background (yes/no): ________
- Which PRs were merged by the user per the "merge …" instruction (links): ________
- Bash permission requests in this run (count): ________
- Where manual assistance was needed: ________
- Cost: ________
- Conclusion: ________

## Run C. Terminal regression

Personal path, short topic, `dfl run` in terminal, without skill.

- run_id: ________
- Reached: ________
- Differences from behavior before slice 5 (should be "none"): ________
- Cost: ________
- Conclusion: ________

## Anti-goal check (across all runs)

Mark [x] if satisfied; violation — describe.

- [ ] Skill did not manually write bundle files, nodes, run logs.
- [ ] Skill did not merge or close PRs, did not approve reviews.
- [ ] Skill did not call `make behaviour-run`, `spec-runner`, `discovery`, modules
  `governance.*` / `lite.*` directly.
- [ ] `dfl` failures were shown to the user, not bypassed via another path.
- [ ] Claude suggestions were stated as suggestions; accepted ones recorded as
  `accepted suggestion: …`.

Violations / remarks: ________
