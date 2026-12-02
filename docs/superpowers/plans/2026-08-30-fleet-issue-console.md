# Fleet Issue Console (PR-1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bring the fleet issue console draft (TUI of all open fleet issues + isolated tmux workers without publish phases) up to the spec state and one PR.

**Architecture:** Three units: `issue_console.py` (curses-TUI: collection via gh, filter to local fleet, acceptance-enum via plan-fields, heuristic classification, grouping/selection/launch), `issue_worker.py` (handler for one issue in a tmux session: policy-gate decision before Codex, result in `devtools/out/issues/...`), `issue_classify.py` (optional AI re-classification of unknown types with a cache). The console never writes to target repos; effects — tmux sessions and artifacts in `devtools/out/`.

**Tech Stack:** Python ≥3.12, stdlib (curses, subprocess, json) + already-pinned package `plan-fields` (via `uv run --frozen`), gh CLI, tmux, `codex exec` (only for AI options).

**Spec:** `docs/superpowers/specs/2026-08-30-fleet-issue-console-design.md`

## Global Constraints

- Branch: `feat/fleet-issue-console` (already created, spec committed). Direct commits to master are prohibited.
- No new third-party dependencies; do NOT introduce ruff (checks: `python3 -m py_compile`, `uv run --frozen pytest`, line length 88).
- TODO.md parsing — ONLY via `plan_fields.scrape_items`; private regex is not allowed.
- The console does not write to target repos; allowed effects — tmux sessions and files under `devtools/out/` (in .gitignore, verified).
- `decision` is determined by policy (internal → accept, external → reject) and computed by code BEFORE Codex; LLM may return `needs_human`, but cannot flip accept↔reject.
- AI classification threshold: `confidence < 0.75` → `unknown`. Cache key: `owner/repo#number@updatedAt`.
- Run tests with: `uv run --frozen pytest tests/test_issue_console.py tests/test_issue_classify.py tests/test_issue_worker.py -q` (plus a full run at the end).
- End commits with the trailer: `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.

---

### Task 1: Commit draft as baseline + TODO.md entry

The draft (`issue_console.py`, `issue_worker.py`, `tests/test_issue_console.py`, Makefile/README edits) is currently uncommitted. We commit it AS-IS as the first commit so that subsequent changes form a readable diff.

**Files:**
- Commit as-is: `issue_console.py`, `issue_worker.py`, `tests/test_issue_console.py`, `Makefile`, `README.md`
- Modify: `TODO.md` (add an entry)

**Interfaces:**
- Produces: baseline commit; plan item `@id:fleet-issue-console`.

- [ ] **Step 1: Verify baseline tests pass**

Run: `cd ~/labs/all_ai_orchestrators/devtools && uv run --frozen pytest tests/test_issue_console.py -q`
Expected: 3 passed (if not — record the actual output, but do NOT fix in this commit; fix in subsequent tasks).

- [ ] **Step 2: Add entry to TODO.md**

In `TODO.md`, at the end of the current task section (alongside other open items), one checkbox line:

```markdown
- [ ] Fleet issue console (PR-1): TUI of fleet open issues (acceptance/kind/grouping) + launch of isolated tmux workers without publish @owner:github:andrei-shtanakov @id:fleet-issue-console — spec docs/superpowers/specs/2026-08-30-fleet-issue-console-design.md
```

- [ ] **Step 3: Commit**

```bash
git add issue_console.py issue_worker.py tests/test_issue_console.py Makefile README.md TODO.md
git commit -m "feat(issues): fleet issue console draft as baseline (@id:fleet-issue-console)

Uncommitted prototype from another session accepted by the owner as the base for PR-1.
Bringing to spec state — in subsequent commits.

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: Acceptance-enum via plan-fields

Replace `accepted: bool | None` with the string enum `accepted | not-accepted | unverifiable | n/a`; TODO.md parsing — via `plan_fields.scrape_items`.

**Files:**
- Modify: `issue_console.py` (import guard, `_acceptance()`, field `Issue.accepted: str`, `parse_issues`, column rendering)
- Test: `tests/test_issue_console.py`

**Interfaces:**
- Consumes: `plan_fields.scrape_items(text: str) -> list[ScrapedItem]` (element has `.raw_text`); import guard pattern — as in `inbox.py` (exit 2 when package is missing).
- Produces: `ACCEPTANCE = ("accepted", "not-accepted", "unverifiable", "n/a")`; `_acceptance(body: str, repo_path: Path | None) -> str` (for inbox-issue); `Issue.accepted: str`. Tasks 3–8 rely on the string enum.

- [ ] **Step 1: Write failing tests**

Replace in `tests/test_issue_console.py` the test `test_parse_groups_internal_and_inbox` and add cases:

```python
def _raw(repo: str = "alpha", body: str = "slug: slug-one",
         labels: tuple[str, ...] = ("inbox",), author: str = "owner") -> dict:
    return {
        "repository": {"name": repo, "nameWithOwner": f"owner/{repo}"},
        "number": 7, "title": "Research queue", "body": body,
        "author": {"login": author}, "createdAt": "2026-08-30T10:00:00Z",
        "updatedAt": "2026-08-30T11:00:00Z", "url": "https://example/7",
        "labels": [{"name": x} for x in labels],
    }


def _fleet(tmp_path: Path, todo: str | None = "- [ ] do thing slug-one\n") -> Path:
    repo = tmp_path / "alpha"
    (repo / ".git").mkdir(parents=True)
    if todo is not None:
        (repo / "TODO.md").write_text(todo)
    return tmp_path


def test_classify_covers_each_kind() -> None:
    assert issue_console.classify("Update README documentation", "", ()) == "document"
    assert issue_console.classify("Implement feature support", "", ()) == "code"


def test_acceptance_accepted(tmp_path: Path) -> None:
    root = _fleet(tmp_path)
    issue = issue_console.parse_issues([_raw()], root, {"owner"})[0]
    assert issue.accepted == "accepted"
    assert issue.internal and issue.inbox


def test_acceptance_not_accepted(tmp_path: Path) -> None:
    root = _fleet(tmp_path, todo="- [ ] unrelated item\n")
    issue = issue_console.parse_issues([_raw()], root, {"owner"})[0]
    assert issue.accepted == "not-accepted"


def test_acceptance_unverifiable_without_slug(tmp_path: Path) -> None:
    root = _fleet(tmp_path)
    issue = issue_console.parse_issues([_raw(body="plain text")], root, {"owner"})[0]
    assert issue.accepted == "unverifiable"


def test_acceptance_unverifiable_without_todo(tmp_path: Path) -> None:
    root = _fleet(tmp_path, todo=None)
    issue = issue_console.parse_issues([_raw()], root, {"owner"})[0]
    assert issue.accepted == "unverifiable"


def test_acceptance_na_for_non_inbox(tmp_path: Path) -> None:
    root = _fleet(tmp_path)
    issue = issue_console.parse_issues([_raw(labels=("research",))], root, {"owner"})[0]
    assert issue.accepted == "n/a"


def test_acceptance_ignores_slug_in_prose(tmp_path: Path) -> None:
    root = _fleet(tmp_path, todo="slug-one is mentioned in prose, but no entry found\n")
    issue = issue_console.parse_issues([_raw()], root, {"owner"})[0]
    assert issue.accepted == "not-accepted"
```

- [ ] **Step 2: Run — confirm they fail**

Run: `uv run --frozen pytest tests/test_issue_console.py -q`
Expected: FAIL (accepted is currently bool/None; updatedAt is not parsed).

- [ ] **Step 3: Implementation**

In `issue_console.py`:

1. After existing imports — plan-fields guard (inbox.py pattern):

```python
try:
    from plan_fields import scrape_items
except ImportError:  # pragma: no cover - guard against running outside uv environment
    scrape_items = None  # type: ignore[assignment]

ACCEPTANCE = ("accepted", "not-accepted", "unverifiable", "n/a")
```

2. Replace `_accepted` with:

```python
def _acceptance(body: str, repo_path: Path | None) -> str:
    """Acceptance inbox-issue: derived from slug: in body and TODO.md checkboxes."""
    if scrape_items is None:
        raise RuntimeError(
            "package plan-fields unavailable — run via `uv run --frozen` "
            "(make issues)"
        )
    slug = _field(body, "slug")
    if not slug or repo_path is None:
        return "unverifiable"
    todo = repo_path / "TODO.md"
    if not todo.is_file():
        return "unverifiable"
    items = scrape_items(todo.read_text(errors="ignore"))
    return "accepted" if any(slug in item.raw_text for item in items) else "not-accepted"
```

3. In `Issue` field `accepted: str` (instead of `bool | None`); add fields `owner: str` and `updated_at: str` (needed by tasks 3 and 5).

4. In `parse_issues` (inside the loop): `inbox = "inbox" in labels`; owner from `nameWithOwner`:

```python
        name_with_owner = str(repo_obj.get("nameWithOwner") or "")
        owner = name_with_owner.split("/")[0] if "/" in name_with_owner else "?"
```

and in the `Issue(...)` constructor:

```python
            owner=owner, updated_at=str(item.get("updatedAt") or ""),
            accepted=("n/a" if not inbox
                      else _acceptance(body, repos.get(repo.lower()))),
```

(use the local variable `inbox` also for the field `inbox=inbox`).

5. In `run_tui` replace the acceptance rendering line with:

```python
            acc = {"accepted": "A", "not-accepted": "N",
                   "unverifiable": "U", "n/a": "-"}[issue.accepted]
```

and use `acc` instead of old `accepted` in the f-string.

6. In `fetch_issues` add `updatedAt` to the `--json` fields list.

- [ ] **Step 4: Run tests**

Run: `uv run --frozen pytest tests/test_issue_console.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add issue_console.py tests/test_issue_console.py
git commit -m "feat(issues): acceptance-enum via plan-fields instead of bool

accepted | not-accepted | unverifiable | n/a; TODO.md parsing — only
plan_fields.scrape_items (inbox.py contract), plus owner/updatedAt in model.

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: Fleet filter + sorting/grouping with pure functions

Show only issues from repos that have a local clone under `--root`; default sorting — by date, newest first; `sort_issues()`/`group_key()` — pure functions.

**Files:**
- Modify: `issue_console.py` (`parse_issues` — filter; new `sort_issues`, `group_key`; `run_tui` uses them)
- Test: `tests/test_issue_console.py`

**Interfaces:**
- Consumes: `Issue` from Task 2 (fields `created_at`, `author`, `repo`).
- Produces: `sort_issues(issues: list[Issue], grouped: bool) -> list[Issue]`; `group_key(issue: Issue, grouped: bool) -> str`. Task 8 (TUI polish) uses them.

- [ ] **Step 1: Write failing tests**

```python
def _issue(repo: str = "alpha", number: int = 1, author: str = "owner",
           created: str = "2026-08-30T10:00:00Z") -> issue_console.Issue:
    return issue_console.Issue(
        repo=repo, number=number, title="t", body="", author=author,
        created_at=created, url="", labels=(), inbox=False, accepted="n/a",
        kind="unknown", internal=True, owner="owner",
        updated_at="2026-08-30T11:00:00Z",
    )


def test_fleet_filter_drops_repos_without_clone(tmp_path: Path) -> None:
    root = _fleet(tmp_path)  # only alpha has a local clone
    raw = [_raw(), {**_raw(repo="ghost"), "repository": {
        "name": "ghost", "nameWithOwner": "owner/ghost"}}]
    issues = issue_console.parse_issues(raw, root, {"owner"})
    assert [x.repo for x in issues] == ["alpha"]


def test_sort_issues_newest_first() -> None:
    older = _issue(number=1, created="2026-08-01T00:00:00Z")
    newer = _issue(number=2, created="2026-08-29T00:00:00Z")
    assert issue_console.sort_issues([older, newer], grouped=False) == [newer, older]


def test_sort_issues_grouped_by_author_then_newest() -> None:
    a_old = _issue(number=1, author="bob", created="2026-08-01T00:00:00Z")
    a_new = _issue(number=2, author="bob", created="2026-08-29T00:00:00Z")
    b_new = _issue(number=3, author="alice", created="2026-08-28T00:00:00Z")
    assert issue_console.sort_issues([a_old, b_new, a_new], grouped=True) == [
        b_new, a_new, a_old]


def test_group_key() -> None:
    issue = _issue(author="bob", repo="alpha")
    assert issue_console.group_key(issue, grouped=True) == "bob"
    assert issue_console.group_key(issue, grouped=False) == "alpha"
```

- [ ] **Step 2: Run — confirm they fail**

Run: `uv run --frozen pytest tests/test_issue_console.py -q`
Expected: FAIL (`sort_issues` not defined; ghost not filtered).

- [ ] **Step 3: Implementation**

1. In `parse_issues` filter: at the start of the loop, after computing `repo`:

```python
        if repo.lower() not in repos:
            continue  # spec: table shows only fleet with a local clone
```

2. New pure functions (before `run_tui`):

```python
def sort_issues(issues: list[Issue], grouped: bool) -> list[Issue]:
    """Default — newest first; grouped — by initiator, newest first within group."""
    by_date = sorted(issues, key=lambda x: x.created_at, reverse=True)
    if not grouped:
        return by_date
    return sorted(by_date, key=lambda x: x.author.lower())


def group_key(issue: Issue, grouped: bool) -> str:
    return issue.author if grouped else issue.repo
```

3. In `run_tui` replace inline `sorted(...)` with `ordered = sort_issues(issues, grouped)`.

- [ ] **Step 4: Run tests**

Run: `uv run --frozen pytest tests/test_issue_console.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add issue_console.py tests/test_issue_console.py
git commit -m "feat(issues): fleet filter + sort_issues/group_key

Table shows only repos with a clone under --root; sorting by date
(newest first), grouping by initiator — pure functions.

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 4: Semantics of --internal (replacing the default set)

**Files:**
- Modify: `issue_console.py` (`main`)
- Test: `tests/test_issue_console.py`

**Interfaces:**
- Produces: `DEFAULT_INTERNAL = frozenset({"andrei-shtanakov", "ai-prosto"})`; `resolve_internal(flags: list[str]) -> set[str]`.

- [ ] **Step 1: Write failing tests**

```python
def test_internal_default_set() -> None:
    assert issue_console.resolve_internal([]) == {"andrei-shtanakov", "ai-prosto"}


def test_internal_flag_replaces_default() -> None:
    assert issue_console.resolve_internal(["Alice", "bob"]) == {"alice", "bob"}
```

- [ ] **Step 2: Run — confirm they fail**

Run: `uv run --frozen pytest tests/test_issue_console.py -q`
Expected: FAIL (`resolve_internal` not defined).

- [ ] **Step 3: Implementation**

```python
DEFAULT_INTERNAL = frozenset({"andrei-shtanakov", "ai-prosto"})


def resolve_internal(flags: list[str]) -> set[str]:
    """--internal REPLACES the default set entirely (spec), does not append."""
    return {x.lower() for x in flags} if flags else set(DEFAULT_INTERNAL)
```

In `main()` replace `internal = {args.owner.lower(), *(...)}` with
`internal = resolve_internal(args.internal)`; flag help:
`parser.add_argument("--internal", action="append", default=[], help="internal login; flag can be repeated; replaces the default set entirely")`.

- [ ] **Step 4: Run tests**

Run: `uv run --frozen pytest tests/test_issue_console.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add issue_console.py tests/test_issue_console.py
git commit -m "feat(issues): --internal replaces default set {andrei-shtanakov, ai-prosto}

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 5: issue_classify.py — AI re-classification with cache

New module: re-classification of issues with `kind=unknown` via `codex exec` with a JSON schema; cache `out/issue-kind-cache.json` with atomic writes; fault tolerance.

**Files:**
- Create: `issue_classify.py`
- Test: `tests/test_issue_classify.py`

**Interfaces:**
- Consumes: `Issue` from issue_console (fields `owner`, `repo`, `number`, `updated_at`, `title`, `body`, `kind`); `KINDS`.
- Produces: `cache_key(issue) -> str` (= `owner/repo#number@updatedAt`); `refine(issues: list[Issue], cache_path: Path, run: Callable[[list[dict]], list[dict]] = run_codex) -> dict[str, str]` — mapping `issue.key -> kind` ONLY for confident answers; `CONFIDENCE_THRESHOLD = 0.75`; `run_codex(batch: list[dict]) -> list[dict]`. Task 6 calls `refine`.

- [ ] **Step 1: Write failing tests**

Create `tests/test_issue_classify.py`:

```python
import json
from pathlib import Path

import issue_classify
from test_issue_console import _issue


def _unknown(number: int = 1) -> object:
    issue = _issue(number=number)
    assert issue.kind == "unknown"
    return issue


def _answer(number: int = 1, kind: str = "fix", confidence: float = 0.9) -> dict:
    return {"repo": "alpha", "number": number, "kind": kind,
            "confidence": confidence}


def test_new_issue_calls_ai_and_caches(tmp_path: Path) -> None:
    cache = tmp_path / "cache.json"
    calls: list[list[dict]] = []

    def fake_run(batch: list[dict]) -> list[dict]:
        calls.append(batch)
        return [_answer()]

    kinds = issue_classify.refine([_unknown()], cache, run=fake_run)
    assert kinds == {"alpha#1": "fix"}
    assert len(calls) == 1
    saved = json.loads(cache.read_text())
    assert saved["owner/alpha#1@2026-08-30T11:00:00Z"] == "fix"


def test_unchanged_updated_at_is_cache_hit(tmp_path: Path) -> None:
    cache = tmp_path / "cache.json"
    cache.write_text(json.dumps({"owner/alpha#1@2026-08-30T11:00:00Z": "fix"}))

    def fail_run(batch: list[dict]) -> list[dict]:
        raise AssertionError("AI must not be called on a cache hit")

    assert issue_classify.refine([_unknown()], cache, run=fail_run) == {
        "alpha#1": "fix"}


def test_changed_updated_at_reclassifies(tmp_path: Path) -> None:
    cache = tmp_path / "cache.json"
    cache.write_text(json.dumps({"owner/alpha#1@2026-08-01T00:00:00Z": "code"}))
    kinds = issue_classify.refine([_unknown()], cache, run=lambda b: [_answer()])
    assert kinds == {"alpha#1": "fix"}


def test_low_confidence_stays_unknown(tmp_path: Path) -> None:
    kinds = issue_classify.refine(
        [_unknown()], tmp_path / "c.json",
        run=lambda b: [_answer(confidence=0.5)])
    assert kinds == {}


def test_broken_cache_and_dead_codex_keep_console_alive(tmp_path: Path) -> None:
    cache = tmp_path / "cache.json"
    cache.write_text("{broken json")

    def dead_run(batch: list[dict]) -> list[dict]:
        raise issue_classify.ClassifyError("codex unavailable")

    assert issue_classify.refine([_unknown()], cache, run=dead_run) == {}


def test_cache_write_is_atomic_no_partial_file(tmp_path: Path) -> None:
    cache = tmp_path / "sub" / "cache.json"
    issue_classify.refine([_unknown()], cache, run=lambda b: [_answer()])
    assert json.loads(cache.read_text())  # valid json, directory created
    assert not list(cache.parent.glob("*.tmp*"))
```

- [ ] **Step 2: Run — confirm they fail**

Run: `uv run --frozen pytest tests/test_issue_classify.py -q`
Expected: FAIL (module missing).

- [ ] **Step 3: Implementation — create `issue_classify.py`**

```python
#!/usr/bin/env python3
"""AI re-classification of issue types (kind=unknown) via codex exec.

Optional issue_console circuit (--classify-ai): base — deterministic
heuristic; only ambiguous issues reach here. Answers are cached by
key owner/repo#number@updatedAt; unavailable codex or broken cache do not crash
the console — types simply remain unknown.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable

CONFIDENCE_THRESHOLD = 0.75
KINDS = ("document", "research", "code", "fix", "unknown")

SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "additionalProperties": False,
    "required": ["items"],
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["repo", "number", "kind", "confidence"],
                "properties": {
                    "repo": {"type": "string"},
                    "number": {"type": "integer"},
                    "kind": {"enum": list(KINDS)},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                },
            },
        },
    },
}


class ClassifyError(RuntimeError):
    """Codex unavailable or returned an invalid response."""


def cache_key(issue: Any) -> str:
    return f"{issue.owner}/{issue.repo}#{issue.number}@{issue.updated_at}"


def _load_cache(path: Path) -> dict[str, str]:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items() if v in KINDS}


def _save_cache(path: Path, cache: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as handle:
            json.dump(cache, handle, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except OSError:
        Path(tmp).unlink(missing_ok=True)


def run_codex(batch: list[dict]) -> list[dict]:
    """One batch call to codex exec; ClassifyError on any failure."""
    prompt = (
        "Classify each GitHub issue into exactly one kind: document "
        "(docs/README/ADR edits), research (investigation/comparison), "
        "code (new functionality), fix (defect repair). Use unknown when "
        "genuinely ambiguous. Return JSON per the supplied schema.\n"
        f"Issues: {json.dumps(batch, ensure_ascii=False)}"
    )
    with tempfile.TemporaryDirectory(prefix="issue-classify-") as tmp:
        schema = Path(tmp) / "schema.json"
        answer = Path(tmp) / "answer.json"
        schema.write_text(json.dumps(SCHEMA))
        done = subprocess.run(
            ["codex", "exec", "--ephemeral", "--output-schema", str(schema),
             "--output-last-message", str(answer), "--sandbox", "read-only",
             prompt],
            capture_output=True, text=True, timeout=300,
        )
        if done.returncode:
            raise ClassifyError(done.stderr.strip() or "codex exec failed")
        try:
            parsed = json.loads(answer.read_text())
            items = parsed["items"]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise ClassifyError(f"invalid codex response: {exc}") from exc
    if not isinstance(items, list):
        raise ClassifyError("items is not a list")
    return items


def refine(
    issues: list[Any],
    cache_path: Path,
    run: Callable[[list[dict]], list[dict]] = run_codex,
) -> dict[str, str]:
    """kind for issue.key from cache and (on misses) one batch AI call.

    Returns only confident answers (confidence >= threshold and kind != unknown);
    the rest silently stays unknown at the caller.
    """
    unknowns = [x for x in issues if x.kind == "unknown"]
    if not unknowns:
        return {}
    cache = _load_cache(cache_path)
    result: dict[str, str] = {}
    missing: list[Any] = []
    for issue in unknowns:
        hit = cache.get(cache_key(issue))
        if hit is not None and hit != "unknown":
            result[issue.key] = hit
        elif hit is None:
            missing.append(issue)
    if not missing:
        return result
    batch = [{"repo": x.repo, "number": x.number, "title": x.title,
              "body": x.body[:2000]} for x in missing]
    try:
        answers = run(batch)
    except ClassifyError:
        return result
    by_key = {f"{x.repo}#{x.number}": x for x in missing}
    for item in answers:
        try:
            issue = by_key[f'{item["repo"]}#{int(item["number"])}']
            kind, confidence = str(item["kind"]), float(item["confidence"])
        except (KeyError, TypeError, ValueError):
            continue
        if kind not in KINDS:
            continue
        confident = kind != "unknown" and confidence >= CONFIDENCE_THRESHOLD
        cache[cache_key(issue)] = kind if confident else "unknown"
        if confident:
            result[issue.key] = kind
    _save_cache(cache_path, cache)
    return result
```

- [ ] **Step 4: Run tests**

Run: `uv run --frozen pytest tests/test_issue_classify.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add issue_classify.py tests/test_issue_classify.py
git commit -m "feat(issues): AI re-classification of unknown types with cache (issue_classify)

Batch via codex exec + JSON schema; confidence threshold 0.75; cache
owner/repo#number@updatedAt with atomic write; codex failure/broken cache
does not crash the caller.

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 6: --classify-ai flag in the console

**Files:**
- Modify: `issue_console.py` (`main`; application of refined kinds)
- Test: `tests/test_issue_console.py`

**Interfaces:**
- Consumes: `issue_classify.refine(issues, cache_path, run=...)` from Task 5.
- Produces: `apply_kinds(issues: list[Issue], kinds: dict[str, str]) -> list[Issue]`; CLI flag `--classify-ai`; cache path `OUT_ROOT / "issue-kind-cache.json"`, where `OUT_ROOT = Path(__file__).resolve().parent / "out"`.

- [ ] **Step 1: Write failing tests**

```python
def test_apply_kinds_replaces_only_listed() -> None:
    a, b = _issue(number=1), _issue(number=2)
    updated = issue_console.apply_kinds([a, b], {"alpha#1": "fix"})
    assert [x.kind for x in updated] == ["fix", "unknown"]
    assert updated[1] is b


def test_classify_ai_flag_wires_refine(tmp_path: Path, monkeypatch) -> None:
    root = _fleet(tmp_path)
    raw = [_raw(body="plain text", labels=("misc",))]
    called = {}

    def fake_refine(issues, cache_path, run=None):
        called["keys"] = [x.key for x in issues]
        called["cache"] = cache_path
        return {"alpha#7": "research"}

    monkeypatch.setattr(issue_console.issue_classify, "refine", fake_refine)
    import json as _json
    fixture = tmp_path / "issues.json"
    fixture.write_text(_json.dumps(raw))
    monkeypatch.setattr(
        "sys.argv",
        ["issue_console.py", "--root", str(root), "--input", str(fixture),
         "--json", "--classify-ai"])
    import io, contextlib
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert issue_console.main() == 0
    data = _json.loads(out.getvalue())
    assert data[0]["kind"] == "research"
    assert called["cache"] == issue_console.OUT_ROOT / "issue-kind-cache.json"
```

- [ ] **Step 2: Run — confirm they fail**

Run: `uv run --frozen pytest tests/test_issue_console.py -q`
Expected: FAIL (`apply_kinds`, `--classify-ai`, `OUT_ROOT` missing).

- [ ] **Step 3: Implementation**

In `issue_console.py`:

1. Import: `import issue_classify` (after stdlib imports); module constant `OUT_ROOT = Path(__file__).resolve().parent / "out"`.

2. Pure function:

```python
def apply_kinds(issues: list[Issue], kinds: dict[str, str]) -> list[Issue]:
    from dataclasses import replace
    return [replace(x, kind=kinds[x.key]) if x.key in kinds else x
            for x in issues]
```

3. In `main()`: `parser.add_argument("--classify-ai", action="store_true", help="re-classify unknown via codex (cache in out/)")`; after `parse_issues`:

```python
    if args.classify_ai:
        kinds = issue_classify.refine(
            issues, OUT_ROOT / "issue-kind-cache.json")
        issues = apply_kinds(issues, kinds)
```

- [ ] **Step 4: Run tests**

Run: `uv run --frozen pytest tests/test_issue_console.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add issue_console.py tests/test_issue_console.py
git commit -m "feat(issues): --classify-ai option — unknown refinement via issue_classify

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 7: Worker — policy-gate decision + --output-root

`decision` is computed by policy BEFORE Codex; result — in `<output-root>/issues/<repo>/<number>/result.json`; LLM cannot flip the policy.

**Files:**
- Modify: `issue_worker.py`
- Test: `tests/test_issue_worker.py` (new)

**Interfaces:**
- Consumes: called by console with arguments from Task 8.
- Produces: `policy_decision(internal: bool) -> str`; `enforce_policy(result: dict, decision: str) -> dict`; `result_path(output_root: Path, repo: str, number: int) -> Path`; required CLI flag `--output-root`.

- [ ] **Step 1: Write failing tests**

Create `tests/test_issue_worker.py`:

```python
import json
from pathlib import Path

import issue_worker


def test_policy_decision_is_deterministic() -> None:
    assert issue_worker.policy_decision(True) == "accept"
    assert issue_worker.policy_decision(False) == "reject"


def test_enforce_policy_blocks_llm_flip() -> None:
    flipped = {"decision": "accept", "kind": "fix", "summary": "s",
               "todo": "t", "next_step": "n", "changed_files": []}
    fixed = issue_worker.enforce_policy(dict(flipped), "reject")
    assert fixed["decision"] == "reject"


def test_enforce_policy_allows_needs_human() -> None:
    result = {"decision": "needs_human", "kind": "fix", "summary": "s",
              "todo": "t", "next_step": "n", "changed_files": []}
    assert issue_worker.enforce_policy(dict(result), "accept")["decision"] == (
        "needs_human")


def test_result_path_layout(tmp_path: Path) -> None:
    path = issue_worker.result_path(tmp_path, "alpha", 7)
    assert path == tmp_path / "issues" / "alpha" / "7" / "result.json"


def test_external_execute_degrades_to_read_only() -> None:
    assert issue_worker.effective_execute(mode="execute", internal=False) is False
    assert issue_worker.effective_execute(mode="execute", internal=True) is True
    assert issue_worker.effective_execute(mode="plan", internal=True) is False


def test_schema_keeps_decision_enum() -> None:
    assert issue_worker.SCHEMA["properties"]["decision"]["enum"] == [
        "accept", "reject", "needs_human"]
```

- [ ] **Step 2: Run — confirm they fail**

Run: `uv run --frozen pytest tests/test_issue_worker.py -q`
Expected: FAIL (functions missing).

- [ ] **Step 3: Implementation**

Rewrite `issue_worker.py` (preserving SCHEMA and main structure):

```python
#!/usr/bin/env python3
"""Run one issue analysis/implementation with a structured Codex result.

Policy gate: decision (accept/reject) is determined by the initiator and computed
by code before calling Codex; the model may raise needs_human but cannot flip
the policy. Publish phases (commit/push/PR/merge) are intentionally absent.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "additionalProperties": False,
    "required": ["decision", "kind", "summary", "todo", "next_step", "changed_files"],
    "properties": {
        "decision": {"enum": ["accept", "reject", "needs_human"]},
        "kind": {"enum": ["document", "research", "code", "fix", "unknown"]},
        "summary": {"type": "string"},
        "todo": {"type": "string"},
        "next_step": {"type": "string"},
        "changed_files": {"type": "array", "items": {"type": "string"}},
    },
}


def policy_decision(internal: bool) -> str:
    """Deterministic policy: internal → accept, external → reject."""
    return "accept" if internal else "reject"


def enforce_policy(result: dict, decision: str) -> dict:
    """LLM cannot flip the policy; needs_human is the only exception."""
    if result.get("decision") != "needs_human":
        result["decision"] = decision
    return result


def result_path(output_root: Path, repo: str, number: int) -> Path:
    return output_root / "issues" / repo / str(number) / "result.json"


def effective_execute(mode: str, internal: bool) -> bool:
    """External requests are never allowed to cross the read-only boundary."""
    return mode == "execute" and internal


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", required=True)
    p.add_argument("--number", required=True, type=int)
    p.add_argument("--author", required=True)
    p.add_argument("--kind", required=True)
    p.add_argument("--mode", choices=("plan", "execute"), default="plan")
    p.add_argument("--internal", choices=("yes", "no"), required=True)
    p.add_argument("--output-root", required=True, type=Path,
                   help="absolute devtools/out path (result not in target repo)")
    p.add_argument("--url", default="")
    args = p.parse_args()
    issue = subprocess.run(
        ["gh", "issue", "view", str(args.number),
         "--json", "title,body,author,labels,url"], capture_output=True, text=True,
    )
    if issue.returncode:
        print(issue.stderr.strip())
        return 2
    payload = json.loads(issue.stdout)
    internal = args.internal == "yes"
    execute = effective_execute(args.mode, internal)
    decision = policy_decision(internal)
    prompt = f"""You are the worker for GitHub issue {args.repo}#{args.number}.
The initiator is {args.author}; the deterministic preliminary kind is {args.kind}.
Issue data: {json.dumps(payload, ensure_ascii=False)}

Acceptance policy is decided by code, not by you: decision={decision}
(initiator is {'internal' if internal else 'external'}). Keep that decision in
your structured result; you may return needs_human instead only when the issue
data is too incomplete to analyze.
{'Implement the issue in the current repository. Update TODO.md when its existing contract calls for it. Run relevant tests. Do not commit, push, open a PR, or merge.' if execute else 'Read and analyze only. Do not edit files or execute mutating commands.'}
Return only the structured result required by the supplied JSON schema.
"""
    final = result_path(args.output_root, args.repo, args.number)
    final.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="issue-worker-") as tmp:
        schema = Path(tmp) / "schema.json"
        raw = Path(tmp) / "raw-result.json"
        schema.write_text(json.dumps(SCHEMA))
        cmd = ["codex", "exec", "--ephemeral", "--output-schema", str(schema),
               "--output-last-message", str(raw), "--sandbox",
               "workspace-write" if execute else "read-only", prompt]
        done = subprocess.run(cmd)
        if done.returncode:
            return done.returncode
        try:
            result = json.loads(raw.read_text())
        except (OSError, ValueError) as exc:
            print(f"issue-worker: invalid codex result: {exc}")
            return 3
    final.write_text(json.dumps(enforce_policy(result, decision),
                                ensure_ascii=False, indent=2))
    print(f"\nStructured result: {final}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run tests**

Run: `uv run --frozen pytest tests/test_issue_worker.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add issue_worker.py tests/test_issue_worker.py
git commit -m "feat(issues): policy-gate decision before Codex + result in out/issues/

internal→accept, external→reject computed by code; LLM can only return
needs_human. Result — <output-root>/issues/<repo>/<number>/result.json,
target repo working tree is not polluted.

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 8: Console — tmux dedup with attach hint + passing --output-root

**Files:**
- Modify: `issue_console.py` (`launch`)
- Test: `tests/test_issue_console.py`

**Interfaces:**
- Consumes: worker CLI from Task 7 (`--output-root` required); `OUT_ROOT` from Task 6.
- Produces: `launch(issue, root, mode) -> str` — human-readable status: `"started <session>"` or `"exists: tmux attach -t <session>"`.

- [ ] **Step 1: Write failing tests**

```python
def test_launch_skips_existing_tmux_session(tmp_path: Path, monkeypatch) -> None:
    root = _fleet(tmp_path)
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        if cmd[:2] == ["tmux", "has-session"]:
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        raise AssertionError(f"unexpected command: {cmd}")

    monkeypatch.setattr(issue_console.subprocess, "run", fake_run)
    status = issue_console.launch(_issue(repo="alpha", number=7), root, "plan")
    assert status == "exists: tmux attach -t issue-alpha-7"
    assert not any(c[:2] == ["tmux", "new-session"] for c in calls)


def test_launch_passes_output_root(tmp_path: Path, monkeypatch) -> None:
    root = _fleet(tmp_path)
    captured: dict[str, str] = {}

    def fake_run(cmd, **kwargs):
        if cmd[:2] == ["tmux", "has-session"]:
            return SimpleNamespace(returncode=1, stdout="", stderr="")
        captured["shell"] = cmd[-1]
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(issue_console.subprocess, "run", fake_run)
    status = issue_console.launch(_issue(repo="alpha", number=7), root, "plan")
    assert status == "started issue-alpha-7"
    assert "--output-root" in captured["shell"]
    assert str(issue_console.OUT_ROOT) in captured["shell"]
```

- [ ] **Step 2: Run — confirm they fail**

Run: `uv run --frozen pytest tests/test_issue_console.py -q`
Expected: FAIL (has-session missing; --output-root not passed; launch returns bare name).

- [ ] **Step 3: Implementation**

Rewrite `launch`:

```python
def launch(issue: Issue, root: Path, mode: str) -> str:
    """One tmux session per issue; re-launch gives attach hint."""
    repo_path = discover_repos(root).get(issue.repo.lower())
    if repo_path is None:
        raise RuntimeError(f"local clone for {issue.repo} not found")
    session = re.sub(r"[^a-zA-Z0-9_-]", "-", f"issue-{issue.repo}-{issue.number}")[:80]
    exists = subprocess.run(["tmux", "has-session", "-t", session],
                            capture_output=True, text=True)
    if exists.returncode == 0:
        return f"exists: tmux attach -t {session}"
    worker = Path(__file__).with_name("issue_worker.py")
    cmd = [sys.executable, str(worker), "--repo", issue.repo,
           "--number", str(issue.number), "--author", issue.author,
           "--kind", issue.kind, "--mode", mode, "--url", issue.url,
           "--internal", "yes" if issue.internal else "no",
           "--output-root", str(OUT_ROOT)]
    shell_cmd = " ".join(shlex.quote(part) for part in cmd) + "; exec ${SHELL:-/bin/sh}"
    done = subprocess.run(
        ["tmux", "new-session", "-d", "-s", session, "-c", str(repo_path), shell_cmd],
        capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(done.stderr.strip() or "tmux failed")
    return f"started {session}"
```

- [ ] **Step 4: Run tests**

Run: `uv run --frozen pytest tests/test_issue_console.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add issue_console.py tests/test_issue_console.py
git commit -m "feat(issues): tmux session dedup with attach hint + --output-root to worker

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 9: Wiring (Makefile/README), final run

**Files:**
- Modify: `Makefile` (`issues` target → uv), `README.md` (console section — update)
- Check: py_compile + full pytest.

**Interfaces:**
- Consumes: all of the above.

- [ ] **Step 1: Makefile — uv instead of python3**

Replace the target line:

```makefile
issues:      ; @uv run --frozen python ./issue_console.py --root $(WORKSPACE)
```

(plan-fields is needed for acceptance — see spec; extend `make issues` help string with: `(uv + Python 3.12)`).

- [ ] **Step 2: README — update the "Issue console" section**

In the existing README section (added by the draft), update:
- launch requires `gh`, `tmux`, `uv` (plan-fields for acceptance);
- worker result: `out/issues/<repo>/<number>/result.json` (not `.issue-<n>-result.json` in the target repo);
- acceptance column: `A/N/U/-` = accepted / not-accepted / unverifiable / n/a;
- `--classify-ai`: unknown re-classification via codex, cache `out/issue-kind-cache.json`, threshold 0.75; without the flag Codex is not needed; fully offline — `--input <json> --json`;
- `--internal` replaces the default set `{andrei-shtanakov, ai-prosto}`;
- tool table row for `issue_console.py` updated to match the same description.

- [ ] **Step 3: Final checks**

```bash
python3 -m py_compile issue_console.py issue_worker.py issue_classify.py
uv run --frozen pytest -q
awk 'length > 88 {print FILENAME": "FNR; bad=1} END {exit bad}' \
  issue_console.py issue_worker.py issue_classify.py
```

Expected: compilation clean; ALL repo tests green; no lines over 88.

- [ ] **Step 4: Commit**

```bash
git add Makefile README.md
git commit -m "docs(issues): make issues via uv (plan-fields) + README update

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

- [ ] **Step 5: Push + PR**

```bash
git push -u origin feat/fleet-issue-console
gh pr create --title "feat: fleet issue console (PR-1) — TUI + isolated workers without publish" --body "$(cat <<'EOF'
Spec: docs/superpowers/specs/2026-08-30-fleet-issue-console-design.md (in this PR).

- TUI (curses/stdlib) of all open fleet issues: filter to local clones,
  acceptance-enum via plan-fields, heuristic type classification,
  sort by date, grouping by repo/initiator, selection and launch.
- issue_worker: policy-gate decision before Codex (internal→accept,
  external→reject; LLM can only needs_human), plan/execute modes without
  publish phases, result in devtools/out/issues/<repo>/<number>/result.json.
- issue_classify (--classify-ai): unknown re-classification in batch via codex,
  cache owner/repo#number@updatedAt, threshold 0.75, fault tolerant.
- tmux: one session per issue, repeated launch gives attach hint.

Closes item @id:fleet-issue-console (TODO.md).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
EOF
)"
```

Review — per process: `sh review-pr.sh devtools <pr> --dry-run`, then without `--dry-run` (publish from ai-prosto). Merge — human.
