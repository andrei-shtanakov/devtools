# Review Scope Router — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A PR all of whose paths are classified as prose does not reach the
model reviewer; a scope attestation is published instead of a verdict.

**Architecture:** The classifier lives in `review-pr.sh` and reads the path list from
contract file `contracts/review-scope/v1/prose-paths.env` (slice B will carry
the same file into the kit by vendoring). Prose is enumerated, code is everything else;
`CODE_OVERRIDE` is stronger than `PROSE`. A prose PR receives APPROVE from ai-prosto with
its own marker `ai-prosto-scope-review`, which no consumer of the
`codex-terminal-review` protocol reads as a verdict.

**Tech Stack:** POSIX `sh` (`set -eu`, without bash-isms and `pipefail`), `git`, `jq`,
`gh`; tests — `pytest` with `gh`/kit stubs and a real git repo.

**Spec:** `docs/superpowers/specs/2026-09-18-review-scope-router-design.md`

## Global Constraints

- POSIX `sh`: no `[[`, arrays, `pipefail`. File already under `set -eu`.
- Fail-closed everywhere: a fact that could not be obtained reads **against**
  skipping — PR is reviewed as today.
- Two jq expressions (dedup and stop rule) must remain **byte-for-byte
  identical**: one parse for all consumers.
- Budget and stop rule are not touched: scope attestation fires before `budget_charge`.
- Python tests — line length ≤ 88 chars, style of existing file.
- Commits end with trailer
  `Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>`.
- Branch → PR; direct commits to `master` are forbidden.

---

## All tasks — one PR from `master`

#259 merged 2026-09-18 09:42 UTC (`c9e047e`), `lr_*` parser in `master` —
the split into two PRs that was required with #259 open is no longer needed.
Task order is preserved: Task 1 goes first because Task 2 and Task 3
depend on its parser.

One branch: `feat/review-scope-router` from current `master`.

### Task 1: Protocol candidate selection separate from validation

**Files:**
- Modify: `review-pr.sh` (two jq expressions: dedup block ~`:671`, stop rule block ~`:783`)
- Test: `tests/test_review_pr.py`

**Interfaces:**
- Consumes: existing `$REVIEW_LOGIN`, `$work`, `gh_r`.
- Produces: behavior of `lr_state`/`c_state` — `"none"` (no candidates),
  `"miss"` (candidate exists but invalid), `APPROVED`/`CHANGES_REQUESTED`.

- [ ] **Step 1: Write failing tests**

In `tests/test_review_pr.py`, next to existing stop-rule tests:

```python
def _scope_review(head: str, login: str = "ai-prosto") -> dict:
    body = "## Automated scope attestation — prose-only\n\n"
    body += f"<!-- ai-prosto-scope-review version=1 kind=prose-only head={head} -->\n"
    return {"user": {"login": login}, "state": "APPROVED", "body": body}


@needs_jq
def test_unmarked_review_does_not_hide_terminal_verdict(fleet: Fleet) -> None:
    """Review without marker prefix — not a protocol candidate: earlier
    terminal verdict remains visible to stop rule."""
    reviews = fleet.write_reviews(
        _review("APPROVED", OLD_HEAD, FP),
        _scope_review(OLD_HEAD),
    )
    res = fleet.run("demo", "7", GH_STUB_REVIEWS_JSON=reviews)
    assert res.returncode == 2, res.stdout
    assert "blocker" in res.stderr.lower()


@needs_jq
def test_malformed_terminal_review_does_not_resurrect_older(fleet: Fleet) -> None:
    """New candidate with duplicated marker — miss; previous
    valid approve does NOT resurrect, run is allowed."""
    reviews = fleet.write_reviews(
        _review("APPROVED", OLD_HEAD, FP),
        _review("APPROVED", OLD_HEAD, FP, markers=2),
    )
    assert fleet.run("demo", "7", GH_STUB_REVIEWS_JSON=reviews).returncode == 0


@needs_jq
def test_dismissed_terminal_review_does_not_resurrect_older(fleet: Fleet) -> None:
    """DISMISSED — a protocol candidate that failed validation: miss,
    no backward search."""
    reviews = fleet.write_reviews(
        _review("APPROVED", OLD_HEAD, FP),
        _review("DISMISSED", OLD_HEAD, FP),
    )
    assert fleet.run("demo", "7", GH_STUB_REVIEWS_JSON=reviews).returncode == 0
```

- [ ] **Step 2: Run — verify they fail**

Run: `uv run pytest tests/test_review_pr.py -k "unmarked or resurrect" -v`
Expected: `test_unmarked_review_does_not_hide_terminal_verdict` FAIL
(returncode 0 instead of 2 — scope review consumed the verdict). The two tests about
resurrection on current code pass accidentally: `last` picks the invalid
candidate and gives miss. That is no reason not to write them — they lock the
invariant that the new selection must preserve.

- [ ] **Step 3: Change selection in both jq expressions**

In **both** places replace the first line of the expression. Before:

```jq
([ .[][] | select(.user.login == "'"$REVIEW_LOGIN"'") ] | last) as $r
```

After:

```jq
([ .[][]
   | select(.user.login == "'"$REVIEW_LOGIN"'")
   | select(((.body // "") | index("<!-- codex-terminal-review ")) != null)
 ] | last) as $r
```

The rest of the expression (checking `$n == 1`, full format and `state`)
does not change by a single character.

`index()`, not `test()`: the target is a literal substring, and a regex here
would add an extra surface for interpretation on text coming from an untrusted diff.

- [ ] **Step 4: Add comment to the first occurrence**

Above the first jq (dedup block) add:

```sh
# Candidate selection and validation are INTENTIONALLY SEPARATED. A protocol
# candidate is a review whose body contains the marker prefix; the LAST such
# review is chosen, and only it is validated. The "last VALID review" rule
# would skip a new corrupted or duplicated marker and resurrect the verdict
# it superseded — stop rule would decide based on a verdict that a fresher
# protocol event had already overridden. A corrupted, duplicated or DISMISSED
# candidate stays miss, no backward search is conducted. Non-candidates
# (scope attestations, any $REVIEW_LOGIN reviews without prefix) do not
# affect the result.
```

- [ ] **Step 5: Run all file tests**

Run: `uv run pytest tests/test_review_pr.py -v`
Expected: PASS, including three new ones.

- [ ] **Step 6: Verify the expressions have not diverged**

Run:
```bash
grep -c 'index("<!-- codex-terminal-review ")' review-pr.sh
```
Expected: `2`.

- [ ] **Step 7: Commit**

```bash
git add review-pr.sh tests/test_review_pr.py
git commit -m "$(cat <<'EOF'
fix(review-pr): protocol candidate selected before marker validation

The parser took the last ai-prosto review REGARDLESS and only then required
the marker: any review without a marker gave miss and blinded stop rule in both
directions — hiding both a red verdict and a green one (extra paid round).

Now the last CANDIDATE review (body contains marker prefix) is selected, and
only it is validated. "Last valid" would be worse: a new corrupted or duplicated
marker would be skipped, resurrecting the superseded verdict. Corrupted,
duplicated and DISMISSED — miss, no backward search.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: Path contract and scope classifier

**Files:**
- Create: `contracts/review-scope/v1/prose-paths.env`
- Modify: `review-pr.sh` (hoist base fetch; parsing and classification functions; probe `--print-scope`)
- Modify: `tests/test_review_pr.py` (fixture file rename + classifier tests)

**Interfaces:**
- Produces: function `classify_scope()` prints `prose` or `code`;
  variable `scope` with the same value; debug probe
  `review-pr.sh <repo> <pr> --print-scope` prints this value and exits `0`.

- [ ] **Step 1: Create contract file**

Create `contracts/review-scope/v1/prose-paths.env`:

> Updated based on final review (findings 2, 3, 6, 2026-09-18): format
> aligned to `governance/ssot_env.py` canon (one key — one line, duplicate
> — parse refusal), CODE_OVERRIDE became a required key, added
> `requirements*.txt`/`constraints*.txt`. Canonical file —
> `contracts/review-scope/v1/prose-paths.env`.

```sh
# Review scope v1 — which paths are NOT sent to the model reviewer.
#
# Fence is set BY PROSE: code is everything not listed here. The inverse
# formulation ("review only .py/.sh/.ex") would exclude from review
# .github/workflows/*.yml, approval-policy.yaml, patterns.env — a class where
# there was already a live defect with merge-broker[bot] in approval-policy.yaml.
#
# Format: KEY=VALUE lines, values — space-separated globs, matched by
# shell `case` (where `*` also covers `/`, so docs/* is the entire docs tree).
# Format canon — governance/ssot_env.py (same scheme as
# authority-root/v1/paths.env and approval-branches/v1/patterns.env): one
# key — one line; duplicate key — parse refusal, the person decides which
# value is correct, not the parser. Leading/trailing spaces are trimmed. File
# IS PARSED, not executed.
#
# Readers: devtools/review-pr.sh. Slice B vendors this same file into
# scripts/review/ of target repos — the rule is not rewritten a second time.
PROSE=*.md *.txt TODO.md docs/* workstreams/*/spec/*

# Stronger than PROSE: these paths remain code on any extension. Markdown
# inside them is data, not prose: in steward#170 both blocking
# gold-defects lay in exactly such Markdown. Required: a truncated
# vendor-copy without this key fails parsing rather than silently extending
# prose to the most dangerous path class. requirements*.txt/constraints*.txt —
# otherwise `*.txt` in PROSE would take dependency pin bumps past the reviewer.
CODE_OVERRIDE=.github/* */.github/* contracts/* */contracts/* eval/* */eval/* fixtures/* */fixtures/* schemas/* */schemas/* requirements*.txt */requirements*.txt constraints*.txt */constraints*.txt
```

- [ ] **Step 2: Write failing classifier tests**

In `tests/test_review_pr.py`:

```python
def _seed_files(fleet: Fleet, *paths: str) -> None:
    """Rewrite the PR head so the diff touches exactly these paths."""
    work = fleet.tmp / "reseed"
    if work.exists():
        shutil.rmtree(work)
    subprocess.run(
        ["git", "clone", "-q", str(fleet.origin), str(work)],
        check=True, capture_output=True,
    )
    _git("config", "user.email", "t@example.com", cwd=work)
    _git("config", "user.name", "t", cwd=work)
    for p in paths:
        target = work / p
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("changed\n")
    _git("add", "-A", cwd=work)
    _git("commit", "-m", "pr change", cwd=work)
    fleet.head_sha = _git("rev-parse", "HEAD", cwd=work)
    _git("push", "-qf", "origin", "HEAD:refs/pull/7/head", cwd=work)


def test_scope_prose_only_when_every_path_is_prose(fleet: Fleet) -> None:
    _seed_files(fleet, "docs/guide.md", "TODO.md", "notes.txt")
    res = fleet.run("demo", "7", "--print-scope")
    assert res.returncode == 0, res.stderr
    assert res.stdout.strip() == "prose"


def test_scope_code_when_any_path_is_code(fleet: Fleet) -> None:
    _seed_files(fleet, "docs/guide.md", "src/tool.py")
    res = fleet.run("demo", "7", "--print-scope")
    assert res.stdout.strip() == "code"


@pytest.mark.parametrize(
    "path",
    [
        ".github/workflows/ci.md",
        "contracts/review-scope/v1/notes.md",
        "eval/corpus/case.md",
        "fixtures/sample.md",
        "schemas/readme.md",
    ],
)
def test_markdown_in_code_dirs_is_code(fleet: Fleet, path: str) -> None:
    _seed_files(fleet, path)
    assert fleet.run("demo", "7", "--print-scope").stdout.strip() == "code"


def test_rename_from_code_to_prose_stays_code(fleet: Fleet) -> None:
    """Rename is checked on BOTH paths: --no-renames shows
    both the old deletion and the new addition."""
    work = fleet.tmp / "rename"
    subprocess.run(
        ["git", "clone", "-q", str(fleet.origin), str(work)],
        check=True, capture_output=True,
    )
    _git("config", "user.email", "t@example.com", cwd=work)
    _git("config", "user.name", "t", cwd=work)
    (work / "tool.py").write_text("x\n")
    _git("add", "-A", cwd=work)
    _git("commit", "-m", "add code", cwd=work)
    _git("push", "-q", "origin", "master", cwd=work)
    _git("mv", "tool.py", "docs/tool.md", cwd=work)
    _git("commit", "-m", "rename to prose", cwd=work)
    fleet.head_sha = _git("rev-parse", "HEAD", cwd=work)
    _git("push", "-qf", "origin", "HEAD:refs/pull/7/head", cwd=work)
    assert fleet.run("demo", "7", "--print-scope").stdout.strip() == "code"


def test_unreadable_file_list_falls_back_to_code(fleet: Fleet) -> None:
    """Fail-closed: merge-base cannot be computed — PR is treated as code."""
    res = fleet.run("demo", "7", "--print-scope", GH_STUB_BASEREF="no-such-base")
    assert res.stdout.strip() == "code"
    assert "review scope not determined" in res.stderr
```

`shutil` is already imported in the file header (line 22) — no need to add.

- [ ] **Step 3: Run — verify they fail**

Run: `uv run pytest tests/test_review_pr.py -k scope -v`
Expected: FAIL — `--print-scope` unknown flag, exit code 2.

- [ ] **Step 4: Rename fixture file to a code path**

`a.txt` per contract — is prose, and all existing full-run tests on it
would become attestations. Replace with `a.py` in four places in
`tests/test_review_pr.py`:

```bash
sed -i '' 's/a\.txt/a.py/g' tests/test_review_pr.py
grep -c 'a\.py' tests/test_review_pr.py   # expected: 4
```

Run the full file — existing test behavior does not change:

Run: `uv run pytest tests/test_review_pr.py -v`
Expected: previous tests PASS, scope tests still FAIL.

- [ ] **Step 5: Hoist base fetch out of `fp_supported` block**

Currently the base is refreshed only when `fp_supported -eq 1`. The classifier
must see the same base state as the fingerprint and review, so fetch
is moved up and made unconditional. In `review-pr.sh` cut the block
`if ! fetch_err=$(git -C "$repo_dir" fetch -q origin ...)` out of
`if [ "$fp_supported" -eq 1 ]; then` and place it before classification,
replacing the comment "before fingerprint" with "before classification and
fingerprint":

```sh
# Range consistency: scope classification, fingerprint and actual
# review must all see ONE base state — refresh it with an explicit fetch here,
# all further kit calls go without --fetch. Destination in refspec makes
# the refresh unconditional even on a single-branch clone (devtools#73).
if ! fetch_err=$(git -C "$repo_dir" fetch -q origin \
    "+refs/heads/$base_ref:refs/remotes/origin/$base_ref" 2>&1); then
    echo "$fetch_err" >&2
    die 2 "failed to refresh base origin/$base_ref before review"
fi
```

- [ ] **Step 6: Implement contract parsing and classification**

Immediately after the hoisted fetch:

```sh
# --- Review scope (contracts/review-scope/v1) --------------------------------
# Rule lives in a contract file, not a literal: slice B vendors THE SAME
# file into the kit, and no second writing of the rule arises. A literal
# path list in this repo has already diverged silently once — see governance/runner.py.
prose_paths_file="${REVIEW_SCOPE_CONTRACT:-$script_dir/contracts/review-scope/v1/prose-paths.env}"
prose_globs=""
code_globs=""
[ -f "$prose_paths_file" ] \
    || die 2 "review scope contract not found: $prose_paths_file"
# Parsing per `governance/ssot_env.py` canon: key must appear exactly
# once, duplicate — refusal. `tail -1`/concatenation would decide for the
# person which of two values is correct.
[ -n "$prose_globs" ] \
    || die 2 "review scope contract does not name PROSE: $prose_paths_file"

# 0 — path is prose, 1 — code. CODE_OVERRIDE is stronger than PROSE: Markdown inside
# .github/, contracts/, eval/, fixtures/, schemas/ is data, not prose.
path_is_prose() {
    # `set -f` is required: unquoted $code_globs undergoes not only
    # word-splitting but also pathname expansion from cwd — `docs/*` would expand to
    # real files instead of a literal pattern for `case`. Unset before
    # EVERY return.
    set -f
    for _g in $code_globs; do
        # shellcheck disable=SC2254 — glob intentionally unquoted
        case "$1" in $_g) return 1 ;; esac
    done
    for _g in $prose_globs; do
        # shellcheck disable=SC2254 — glob intentionally unquoted
        case "$1" in $_g) return 0 ;; esac
    done
    return 1
}

# Prints prose or code. Fail-closed: file list not obtained, not
# parsed, or empty — PR is treated as CODE and reviewed as before.
# --no-renames intentional: a rename arrives as a deletion+addition pair,
# and both paths go through classification; otherwise the source path would remain unseen.
classify_scope() {
    if ! _mb=$(git -C "$repo_dir" merge-base "origin/$base_ref" "$review_ref" \
        2> "$work/scope.err"); then
        cat "$work/scope.err" >&2
        echo "NOTE: review scope not determined (merge-base) —" \
            "PR reviewed as code." >&2
        echo code
        return 0
    fi
    if ! _files=$(git -C "$repo_dir" diff --no-renames --name-only \
        "$_mb..$head_sha" 2> "$work/scope.err"); then
        cat "$work/scope.err" >&2
        echo "NOTE: review scope not determined (diff) —" \
            "PR reviewed as code." >&2
        echo code
        return 0
    fi
    _any=0
    _verdict=prose
    for _f in $_files; do
        _any=1
        path_is_prose "$_f" || { _verdict=code; break; }
    done
    [ "$_any" -eq 1 ] || {
        echo "NOTE: review scope not determined (empty range) —" \
            "PR reviewed as code." >&2
        _verdict=code
    }
    echo "$_verdict"
}

scope=$(classify_scope)
```

Note on `for _f in $_files`: paths with spaces would split in that loop, and
a split fragment almost certainly would not match any prose glob, meaning
the result shifts toward **code** — the safe side. No paths with spaces exist in
the fleet; closing this with `while IFS= read -r` is not possible without
a subshell that would consume `_verdict`.

- [ ] **Step 7: Add `--print-scope` probe**

In argument parsing, next to `--print-review-cmd` (same genre —
debug probe for tests):

```sh
        --print-scope) print_scope=1; shift ;;
```

Initialize `print_scope=0` next to `print_review_cmd=0`; immediately after
`scope=$(classify_scope)`:

```sh
if [ "$print_scope" -eq 1 ]; then
    echo "$scope"
    exit 0
fi
```

- [ ] **Step 8: Run tests**

Run: `uv run pytest tests/test_review_pr.py -v`
Expected: PASS entirely.

- [ ] **Step 9: Commit**

```bash
git add contracts/review-scope/v1/prose-paths.env review-pr.sh tests/test_review_pr.py
git commit -m "$(cat <<'EOF'
feat(review-scope): review scope classifier and path contract

Prose listed in contracts/review-scope/v1/prose-paths.env, code — everything
else; CODE_OVERRIDE is stronger than PROSE (Markdown inside .github/, contracts/,
eval/, fixtures/, schemas/ — data, not prose). Rule as data so slice B
vendors the same file into the kit rather than writing the rule a second time.

Base fetch hoisted out of fp-block: classification, fingerprint and review must
see one base state. Renames classified on both paths
(--no-renames). Unreadable file list, empty range — PR is code.

Fixture file a.txt renamed to a.py: .txt per contract is prose, and all
existing full-run tests on it would become attestations.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

### Task 3: Scope attestation instead of model call

**Files:**
- Modify: `review-pr.sh` (branch `scope = prose` after classification)
- Modify: `tests/test_review_pr.py`
- Modify: `CLAUDE.md` (Git workflow section), `TODO.md`

**Interfaces:**
- Consumes: `scope` from Task 2; `publish`, `check_head_current`, `$work/body.md`.
- Produces: published review with marker
  `<!-- ai-prosto-scope-review version=1 kind=prose-only head=<sha> -->`.

- [ ] **Step 1: Write failing tests**

```python
def test_prose_only_publishes_attestation_without_kit(fleet: Fleet) -> None:
    _seed_files(fleet, "docs/guide.md", "TODO.md")
    res = fleet.run("demo", "7")
    assert res.returncode == 0, res.stderr
    assert _kit_calls(fleet) == []
    body = fleet.body_out.read_text()
    assert "Automated scope attestation — prose-only" in body
    assert "review-scope/v1" in body
    assert "checked by required CI before merge" in body
    assert f"kind=prose-only head={fleet.head_sha}" in body
    assert "codex-terminal-review" not in body
    assert "--approve" in fleet.gh_calls()


def test_prose_only_does_not_charge_budget(fleet: Fleet) -> None:
    _seed_files(fleet, "docs/guide.md")
    fleet.run("demo", "7")
    ledger = fleet.tmp / "review-budget" / "andrei-shtanakov_demo-7.log"
    assert not ledger.exists()


def test_mixed_diff_runs_full_review(fleet: Fleet) -> None:
    _seed_files(fleet, "docs/guide.md", "src/tool.py")
    res = fleet.run("demo", "7")
    assert res.returncode == 0, res.stderr
    assert _kit_calls(fleet) != []
    assert "Automated scope attestation" not in fleet.body_out.read_text()


@needs_jq
def test_prose_only_after_changes_requested_stays_with_human(fleet: Fleet) -> None:
    """Red model verdict is not cleared by attestation: nothing published,
    model not called, PR stays with the human."""
    _seed_files(fleet, "docs/guide.md")
    reviews = fleet.write_reviews(_review("CHANGES_REQUESTED", OLD_HEAD, FP))
    res = fleet.run("demo", "7", GH_STUB_REVIEWS_JSON=reviews)
    assert res.returncode == 2, res.stdout
    assert _kit_calls(fleet) == []
    assert not fleet.body_out.exists()
    assert "stays with human" in res.stderr


def test_prose_only_is_idempotent_on_same_head(fleet: Fleet) -> None:
    _seed_files(fleet, "docs/guide.md")
    assert fleet.run("demo", "7").returncode == 0
    first = fleet.body_out.read_text()
    assert fleet.run("demo", "7").returncode == 0
    assert fleet.body_out.read_text() == first


def test_prose_only_aborts_when_head_moved(fleet: Fleet) -> None:
    _seed_files(fleet, "docs/guide.md")
    res = fleet.run("demo", "7", GH_STUB_HEADOID2="f" * 40)
    assert res.returncode == 4, res.stdout
    assert not fleet.body_out.exists()
```

- [ ] **Step 2: Run — verify they fail**

Run: `uv run pytest tests/test_review_pr.py -k "prose_only or mixed" -v`
Expected: FAIL — kit is called, no attestation.

- [ ] **Step 3: Implement prose branch**

Immediately after the `--print-scope` probe. Location matters: block must be **before**
fingerprint computation and before budget counter — no model call here,
nothing to charge.

```sh
if [ "$scope" = "prose" ]; then
    # Prose PR is not handed to the model reviewer (owner decision
    # 2026-09-18): paid reviewer — code only. Scope attestation published
    # — a separate governance entity, NOT a verdict: it has its own marker
    # that no consumer of the codex-terminal-review protocol knows,
    # so code appearing in the same PR will not require --budget-override.
    #
    # Red verdict is not cleared by attestation. Publishing approve on top of
    # a delivered CHANGES_REQUESTED would remove it with a synthetic
    # green; calling the reviewer would violate the "model does not see prose" rule.
    # Therefore refusal here: PR stays with the human.
    if [ "$lr_state" = "CHANGES_REQUESTED" ]; then
        die 2 "prose-only diff with delivered request-changes from" \
            "$REVIEW_LOGIN on ${slug}#${pr}: attestation not published" \
            "(it would clear the red verdict), reviewer not called" \
            "(prose is not subject to paid review) — PR stays with human." \
            "If code appears in the diff — run proceeds normally."
    fi
    {
        echo "## Automated scope attestation — prose-only"
        echo
        echo "- PR: ${slug}#${pr}, head \`$head_sha\`"
        echo "- classifier: \`review-scope/v1\`"
        echo "- all changed paths classified as prose-only"
        echo "- model reviewer not called; semantic correctness of" \
            "prose was not checked"
        echo "- required CI checks remain a mandatory independent" \
            "merge condition"
        echo
        echo "<!-- ai-prosto-scope-review version=1 kind=prose-only" \
            "head=$head_sha -->"
    } > "$work/body.md"
    if [ "$dry_run" -eq 1 ]; then
        echo "=== dry-run: scope attestation, nothing published ==="
        cat "$work/body.md"
        exit 0
    fi
    publish approve
    exit 0
fi
```

The phrasing "verified by formal gates" is prohibited here: at publication time
gate greenness has not yet been established — hence "checked by required CI before merge".

- [ ] **Step 4: Move last-verdict read higher**

The prose branch reads `lr_state`, so the "Last delivered review" block
must be **before** it. Move it entirely (along with comment and
`lr_known` warning) above the `if [ "$scope" = "prose" ]` block.
Order inside the block and its strictness do not change.

- [ ] **Step 5: Run all tests**

Run: `uv run pytest tests/test_review_pr.py -v`
Expected: PASS entirely.

- [ ] **Step 6: Run repo linters**

Run: `uv run ruff check . && uv run ruff format --check . && shellcheck review-pr.sh`
Expected: clean (`shellcheck` — if installed; otherwise skip and say so explicitly).

- [ ] **Step 7: Update `CLAUDE.md`**

In the "Git workflow" section, immediately after the budget paragraph, add:

```markdown
- **Prose is not handed to the model reviewer** (owner decision 2026-09-18):
  a PR whose all paths are classified as prose
  (`contracts/review-scope/v1/prose-paths.env` — SSOT; code is stronger than prose for
  `.github/`, `contracts/`, `eval/`, `fixtures/`, `schemas/`), receives
  **scope attestation** from ai-prosto instead of a verdict: model is not called,
  budget is not charged. Attestation is a separate governance entity with
  its own marker `ai-prosto-scope-review`; step 3 it closes **only
  together with independently green required checks**. A prose PR with
  a delivered `CHANGES_REQUESTED` stays with the human: attestation is not
  published. Spec: `docs/superpowers/specs/2026-09-18-review-scope-router-design.md`.
```

- [ ] **Step 8: Create entry in `TODO.md` for slice B**

```markdown
- [ ] Slice B: move review scope rule into review-kit — `prose-paths.env`
      vendored into `scripts/review/`, filter lives in `local.sh` and covers three
      channels (local.sh, pre-push hook, review-pr.sh); there it also becomes
      possible to filter code subset inside a mixed diff
      (kit builds diff without pathspec, `local.sh:528`). Cost — re-vendor wave
      across fleet @owner:github:andrei-shtanakov @id:review-scope-kit-wave
```

- [ ] **Step 9: Commit and PR**

```bash
git add review-pr.sh tests/test_review_pr.py CLAUDE.md TODO.md
git commit -m "$(cat <<'EOF'
feat(review-scope): prose-only PR receives scope attestation instead of verdict

Measurement: ~22 PR/day across fleet, 36% prose. Paid reviewer — code only
(owner decision 2026-09-18); spec and plan format verified by script.

Attestation — a separate governance entity with marker ai-prosto-scope-review,
not a verdict: codex-terminal-review protocol consumers don't see it, so
code appearing in the same PR does not require --budget-override. Step 3 it closes
only together with independently green required checks.

Prose PR with delivered CHANGES_REQUESTED stays with human: approve
on top of red verdict would clear it, and calling reviewer is impossible — prose
is not subject to paid review.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
git push -u origin HEAD
gh pr create --fill
```

- [ ] **Step 10: Live acceptance**

On the first prose PR in the fleet after merge verify:
`gh pr view <n> --json reviews` contains attestation with marker
`ai-prosto-scope-review`, and `~/.local/state/ai-prosto/review-budget/` has not
received a file for this PR.

---

## Self-check of plan

**Spec coverage.** D1 — Task 2 Step 1; D2 — Task 2 Steps 6 (globs,
`--no-renames`, fail-closed); D3 — Task 3 Steps 3 (body, marker, outcome on
red verdict), budget not touched at insertion point; D4 — Task 1; D5 —
prohibition, requires no code, recorded in spec (no implementation **intentionally**).
Invariants 1–7 closed by tests in Task 2 and Task 3. All nine acceptance
scenarios §5 of spec mapped: 1 → `test_prose_only_publishes_attestation…`;
2 → `test_mixed_diff_runs_full_review`; 3 →
`test_unreadable_file_list_falls_back_to_code`; 4 →
`test_markdown_in_code_dirs_is_code`; 5 → attestation marker not read
by protocol (Task 1 Step 1 `_scope_review` + Task 3 assert
`"codex-terminal-review" not in body`); 6 →
`test_prose_only_after_changes_requested_stays_with_human`; 6a →
`test_unmarked_review_does_not_hide_terminal_verdict`; 6b → two tests on
resurrection; 7 → `test_prose_only_is_idempotent_on_same_head`; 8 →
`test_rename_from_code_to_prose_stays_code`; 9 →
`test_prose_only_aborts_when_head_moved`.

**Placeholders.** None: each step carries the final text of code, test or
commit.

**Name consistency.** `classify_scope` / `path_is_prose` / `scope` /
`--print-scope` / `prose_paths_file` — same across all tasks;
`_seed_files` declared in Task 2 and used in Task 3; `_review`,
`_kit_calls`, `OLD_HEAD`, `FP`, `needs_jq` — existing names in test file.
