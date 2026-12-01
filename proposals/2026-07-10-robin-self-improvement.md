# Robin: recent_changes + self-monitoring and self-improvement loop

> Proposal (draft). Artifact home: `devtools/proposals/`.
> Basis: incident 2026-07-09 "today's changes" + discussion 2026-07-10.
> Status: under review by Andrei. Implementation in robin-runtime — only via PR.

## TL;DR

1. Robin's failure on "today's changes" is not a search weakness, but the absence of
   a tool for temporal queries + hallucinated negative ("no changes" instead of "I don't know").
   Semantic search (zvec etc.) does not fix this class.
2. A `recent_changes` tool is proposed (git log + status across all workspace repos) —
   first as a script in devtools, then as a PR to robin-runtime as a second tool
   alongside `kb.py`.
3. Self-improvement = **self-proposal**: Robin never changes its own code/prompt;
   it logs failures, clusters them, and issues PR proposals
   (KB gaps → vault, tooling gaps → spec-runner specs). The human reviews.
4. Loop of 4 stages: (1) in-the-moment phrasing compensation → (2) failure recording
   → (3) weekly self-review → (4) failures become eval tests
   in atp-platform, which gate every subsequent improvement.

---

## 1. Incident case (ready block for `prograph-vault/QUESTIONS.md`)

```markdown
### 2026-07-09 — "what are today's changes in the project?"
- **Robin's answer:** "no changes" (incorrect: there were changes).
- **Root cause 1 (tooling gap):** the temporal query was served by the only
  available tool — KB search. The answer to "what changed today" is not in
  documents — it is computed from git metadata (log/status/mtime).
- **Root cause 2 (spec bug, negative evidence):** zero search results
  interpreted as "no changes". Violation of the rule "escalate 'not in
  the KB' instead of hallucinating". The "negative-evidence" hardening from
  ROBIN-SPEC Appendix anticipated this failure mode — not implemented.
- **Fix:** recent_changes tool (see devtools/proposals/
  2026-07-10-robin-self-improvement.md) + negative-evidence rule in prompt.
- **Eval case:** "today's changes" → expected answer class: temporal,
  source git, or honest escalation.
```

## 2. Diagnosis

| Symptom | Root cause | What will NOT help |
|---|---|---|
| "'today' not in vocabulary" | single tool (KB search) for all question classes; temporal questions require git metadata, not search | embeddings/zvec: vector for "today" will find notes *about* dates, but not the fact of changes |
| confident "no changes" | absence of negative-evidence rule: empty results ≠ proof of absence | increasing search recall — will make it worse (more false-positive grounding) |

---

## 3. `recent_changes` tool

**Contract.** Input: `since` (ISO-date | `midnight` | `"3 days ago"`), opt. `repo`.
Output: JSON per repo: commits in period **plus uncommitted files**
(yesterday's changes may be exactly uncommitted — git log won't see them!).
Strictly read-only.

**Sketch (Python, ~40 lines, no dependencies):**

```python
#!/usr/bin/env python3
"""recent_changes — what changed in workspace since X. READ-ONLY."""
import json, subprocess, sys
from pathlib import Path

def git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args],
                       capture_output=True, text=True, timeout=30)
    return r.stdout.strip()

def discover_repos(root: Path):
    return sorted(p.parent for p in root.glob("*/.git"))

def recent_changes(root: Path, since: str = "midnight") -> list[dict]:
    out = []
    for repo in discover_repos(root):
        commits = git(repo, "log", f"--since={since}",
                      "--pretty=%h|%ad|%an|%s", "--date=iso").splitlines()
        dirty = git(repo, "status", "--porcelain").splitlines()
        if commits or dirty:
            out.append({
                "repo": repo.name,
                "commits": [dict(zip(("sha", "date", "author", "subject"),
                                     c.split("|", 3))) for c in commits],
                "uncommitted": len(dirty),
                "uncommitted_files": [d[3:] for d in dirty[:20]],
            })
    return out

if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent   # devtools/.. = workspace
    since = sys.argv[1] if len(sys.argv) > 1 else "midnight"
    print(json.dumps(recent_changes(root, since), ensure_ascii=False, indent=2))
```

**Deployment path (two-step, following workspace rules):**

| Step | Where | Why |
|---|---|---|
| 1. `devtools/recent_changes.py` + target `make today` | devtools (our repo, free commit) | trial run without touching robin-runtime; immediately useful for humans in the terminal |
| 2. PR to robin-runtime: tool alongside `src/robin/kb.py` | robin-runtime (neighbor repo → PR only) | Robin gets a second tool; tool descriptions allow the LLM to choose "knowledge search" vs "changes over period" on its own — no "vocabulary" needed |

---

## 4. Self-monitoring loop (4 stages)

### Stage 1 — in-the-moment phrasing compensation
The user should not have to phrase questions "correctly" — Robin compensates:

- **Query rewriting:** before searching, the LLM generates 2–3 rephrased versions of the
  question (synonyms, en/ru, ecosystem terms) and searches all of them. A clumsy
  phrasing from the user stops being fatal.
- **Follow-up clarifying question:** empty/contradictory results → one short
  clarifying question in chat ("about changes in git or a decision in KB?"),
  not silence and not "no".
- **Negative-evidence rule (hard invariant):** empty search →
  "not found in KB, escalating" — NEVER an affirmative negative.
- Cost: prompt edits + ~20 lines; no new repos or dependencies.

### Stage 2 — failure recording
Every dialog — in an append-only log (`var/`, already in M0 design). Failure detected by:

| Signal | How we catch it |
|---|---|
| zero retrieval results | from log automatically |
| rephrasing by the same person within ~5 min | strongest marker of first-answer failure; window by chat_id |
| explicit feedback | Telegram: 👎 reaction on bot message / command `/gap <comment>` |
| "not in KB" escalation | already a KB-gap by definition (duty pattern #1) |

Record: `{ts, chat, question, rewrites, retrieval_hits, answer_class, fail_signal}`.
PII — not in a shared log in plaintext (ROBIN-SPEC §6.5).

### Stage 3 — weekly self-review (duty draft for `duties.md`)

```markdown
### N. Self-review — weekly failure analysis
- **Trigger:** `0 18 * * FRI` (<TZ>).
- **Inputs:** interaction log (var/) for the week; QUESTIONS.md.
- **Behavior:** cluster failures (question class × cause); for each
  cluster prepare an artifact: KB gap → PR candidate to prograph-vault
  (staged-learning, read-back verified §6.4); tooling gap → draft
  spec for spec-runner; phrasing ambiguity → candidates for synonyms/
  rewrite hints in prompt (also PR).
- **Output:** summary "N failures → M proposals" + links to PRs/specs.
- **Destination:** DM to maintainer; summary to team channel.
- **Invariant:** Robin does NOT merge and does NOT change itself — only proposes.
- **Owner:** Andrei.
```

### Stage 4 — failures become tests (atp-platform)
Each analyzed case → eval case: `{question, expected_answer_class,
expected_source | escalation}`. The set runs through atp-platform on every
Robin change (prompt, tools, retrieval) — a regression gate: an improvement
is accepted only if old cases didn't break. This is the same benchmark-gated
pattern the ecosystem uses to promote agents in routing (ADR-ECO-003a).

Loop closure: **failure → log → review → PR proposal → human merges →
case goes to eval → eval gates next changes.**

---

## Multilingual support: Georgian (added 2026-07-10)

Context: a Georgian speaker is on the team. This is a real requirement, not a hypothesis.

1. **Response language — already in spec.** Rule M1 "answer in asker's language"
   covers the case: question in ka → answer in ka. DM with a native speaker works
   automatically; forcing ka for a specific chat — one setting
   in chat registry (`config.py`). Forcing ka globally is not needed.
2. **Required fix — retrieval across the language barrier.** KB is in ru/en;
   a question in ka has no words in common with the documents — keyword search
   will always fail. Query rewriting (Stage 1) must **translate** the query
   into ru/en search terms, not just rephrase. Without this point, Georgian
   doesn't work at all.
3. **Citations — in original.** Answer in ka, sources/citations — as in KB (ru/en).
   Do not translate citations: translation breaks grounding verifiability.
4. **KB stays ru/en.** Robin is a translation layer over the canon. Do not create
   parallel ka-documents in vault — that guarantees drift between two versions.
5. **Cost.** Georgian script tokenizes inefficiently (noticeably more tokens per
   same text) — account for this in Robin's cost cap (§7): ka-chat costs more
   per message.
6. **Eval by native speaker (Stage 4).** Ask the colleague to write 5–10
   real questions in ka → into the atp-platform eval set. Quality regression for
   ka-answers is caught automatically, not manually by the native speaker.
7. **Argument for multilingual embeddings — now real.** Cross-language
   semantic search (ka-question ↔ ru/en-documents in one vector space) — the first
   case where embeddings/zvec give what rewriting cannot in principle. Decision —
   based on Stage 4 measurement: "rewriting+translation vs multilingual embeddings"
   on real ka-questions.

---

## 5. Metrics (later — panel in dispatcher)

answer-rate (share of questions with grounded answer), escalation-rate (honest "not found"),
reformulation-rate (share of dialogs with rephrasing — proxy for clumsy phrasing/weak
rewriting), gap-conversion (share of failures that reached a merged PR). Trend matters
more than absolutes: the loop is working if reformulation-rate and repeated failures of
the same class decrease week over week.

## 6. Recommended actions (order)

1. ✅ today: this file in `devtools/proposals/`; block from §1 — in
   `prograph-vault/QUESTIONS.md` (PR or manually).
2. `devtools/recent_changes.py` + `make today` — trial run on live workspace.
3. Stage 1 in robin-runtime (PR: prompt rules + query rewriting).
4. PR: `recent_changes` as Robin tool + tool selection by description.
5. Stage 2 (failure log + Telegram feedback) → Stage 3 (duty) →
   Stage 4 (eval set in atp-platform, starting case — from §1).
6. Multilingual: translation in query rewriting (together with item 3); ask the
   Georgian speaker for 5–10 eval questions; citations in original — prompt rule.

## Links

- robin-runtime/README.md — rule "every unanswered question → QUESTIONS.md"
- prograph-vault/robin/duties.md — duty format, KB-gap pattern (duty #1)
- devtools/repos.sh — repo auto-discovery, reused by recent_changes
- ROBIN-SPEC Appendix — negative-evidence/liveness hardening (anticipated, not implemented)
