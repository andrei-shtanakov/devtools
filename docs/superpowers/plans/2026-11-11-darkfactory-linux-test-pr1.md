# DarkFactory on Linux — PR1: portable safe_io. Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** DarkFactory `test` mode passes authoring on Linux: `safe_io` provides the same "no symlink in path" guarantee without `O_NOFOLLOW_ANY`, and this is proven by tests that run in Linux CI.

**Architecture:** The only Darwin-dependent point is `safe_io._open`. When `os.O_NOFOLLOW_ANY` is available, it works as now; otherwise — a component-wise traversal (`openat` with `O_NOFOLLOW` from `/` or from an anchored `dir_fd`). The choice is made by `safe_io.NOFOLLOW_ANY is None`, which allows tests to force the traversal on macOS too. The rest of the code (`sandbox`, `author_launch`) is unchanged: callers already canonicalize roots.

**Tech Stack:** Python 3.12+, `os.open(dir_fd=…)`, pytest, uv.

**Spec:** `docs/superpowers/specs/2026-11-11-darkfactory-linux-test-design.md` (PR1 = sections "Decisions" 1–3; section 4 and the run — PR2, out of scope for this plan).

## Global Constraints

- `governance/safe_io.py`, `tests/test_governance_safe_io*`, `tests/test_governance_sandbox*`, `governance/sandbox.py`, `governance/author_launch.py` — authority-root: **PR is merged by owner (D10), agent does not merge.**
- macOS branch (`O_NOFOLLOW_ANY`) — no behavior change.
- No new OS checks (`sys.platform`, `uname`) in the `test` mode path; differences — only inside `safe_io`, implementation choice — by `NOFOLLOW_ANY is None`.
- `safe_io` contract is preserved: regular file only, `st_nlink == 1`, `O_NONBLOCK` on read, read limit and timeout, publish with `O_EXCL`-temporary file + `rename`, mode 0644 bypassing umask, single failure type `SafeIOError`, descriptors closed on any outcome.
- Application-level refusal texts are identical between implementations: symlink in path → substring `symlink in path`; system `strerror` inside the text may differ.
- Components `""`, `.`, `..` in any part of the path (including the root) — refusal in the component-wise implementation.
- Linux kernel: `openat(…, O_DIRECTORY|O_NOFOLLOW)` on a symlink gives `ENOTDIR`, without `O_DIRECTORY` — `ELOOP` (measured 6.16, 11.11). Refusal on both; `fstatat(…, follow_symlinks=False)` after refusal only selects the text.
- Do not touch: `install.sh`, `docs/darkfactory-for-colleagues.md`, `README.md` (this is PR2); strict sandbox (`sandbox-exec`, profile, admission).
- Every `subprocess.run` in `governance/` — with a literal first program from git/gh/tmux/spec-runner/security (no new ones in this plan).
- Tests with steward: `PYTHONPATH=/Users/Andrei_Shtanakov/labs/all_ai_orchestrators/steward/src uv run pytest …`.

## Review Focus

1. Symlink in a **root ancestor** (`/home → /var/home`): component-wise traversal must refuse (not open the root with plain `open`) — test in Task 1.
2. **Dangling symlink mid-path** when opening a directory (Linux gives `ENOTDIR`): refusal with text `symlink in path`, not "not a directory" — test in Task 1.
3. **FIFO in place of a file** in the component-wise implementation: opening does not hang (the caller's flags, including `O_NONBLOCK`, reach the final `openat`) — existing test, parametrized in Task 1.
4. **Descriptor leak** on failure mid-traversal: open fd count before and after is equal — test in Task 1.
5. **HOME/XDG behind a symlink** (Silverblue colleague): authoring in `test` mode still proceeds because callers canonicalize roots (`calls_root`, `run_dir`, `target`) — test in Task 3.

---

### Task 1: component-wise `safe_io._open` and tests for both implementations

**Files:**
- Modify: `governance/safe_io.py` (module docstring; remove `_flag`; `_open`; new `_open_walk`)
- Modify: `tests/test_governance_safe_io.py`

**Interfaces:**
- Consumes: —
- Produces: `safe_io.NOFOLLOW_ANY: int | None` (as now; `None` → traversal); `safe_io._open(path, flags, dir_fd=None, *, any_component=True, mode=0o777) -> int` — signature unchanged; new `safe_io._open_walk(path: str, flags: int, dir_fd: int | None, mode: int) -> int`. Public functions — signatures unchanged.

- [ ] **Step 1: Parametrize tests by implementation**

In `tests/test_governance_safe_io.py`: autouse fixture `impl`, parametrized `["nofollow_any", "walk"]`. `nofollow_any` — `pytest.skip` if `not hasattr(os, "O_NOFOLLOW_ANY")`; `walk` — `monkeypatch.setattr(safe_io, "NOFOLLOW_ANY", None)`. Remove `@darwin_only` from all tests in the file (25 places); delete the `darwin_only` marker. Module docstring for the test: "both implementations; `walk` runs on any OS". Replace test `test_without_nofollow_any_every_call_refuses` with:

```python
def test_walk_every_call_works(root: Path, impl: str) -> None:
    (root / "f").write_bytes(b"x")
    assert safe_io.read_regular(root, "f", limit=10) == b"x"
    assert [e.path for e in safe_io.list_tree(root, ".")] == ["f"]
    safe_io.ensure_dirs(root, "a/b")
    safe_io.create_dir(root, "c")
    safe_io.publish(root, "a/b/g", b"y")
    assert (root / "a" / "b" / "g").read_bytes() == b"y"
```

- [ ] **Step 2: Add traversal tests (Review Focus 1, 2, 4)**

```python
def test_symlinked_ancestor_of_root_refuses(tmp_path: Path, impl: str) -> None:
    real = Path(os.path.realpath(tmp_path))
    (real / "home" / "u").mkdir(parents=True)
    (real / "home" / "u" / "f").write_bytes(b"x")
    (real / "link").symlink_to(real / "home")
    with pytest.raises(safe_io.SafeIOError, match="symlink in path"):
        safe_io.read_regular(real / "link" / "u", "f", limit=10)
    with pytest.raises(safe_io.SafeIOError, match="symlink in path"):
        safe_io.ensure_dirs(real / "link" / "u", "d")
    assert not (real / "home" / "u" / "d").exists()


def test_dangling_symlink_mid_path_refuses_as_link(root: Path, impl: str) -> None:
    (root / "gone").symlink_to(root / "nowhere")
    with pytest.raises(safe_io.SafeIOError, match="symlink in path"):
        safe_io.publish(root, "gone/f", b"x")
    with pytest.raises(safe_io.SafeIOError, match="symlink in path"):
        safe_io.list_tree(root, "gone")


def test_walk_refuses_dotdot_in_root(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # `Path` collapses `.` and `//` itself; `..` it preserves — that is what we test
    monkeypatch.setattr(safe_io, "NOFOLLOW_ANY", None)
    (root / "a").mkdir()
    with pytest.raises(safe_io.SafeIOError, match="component"):
        safe_io.ensure_dirs(root / "a" / ".." / "a", "x")
    assert not (root / "a" / "x").exists()


def test_refusal_does_not_leak_descriptors(root: Path, impl: str) -> None:
    (root / "a").mkdir()
    (root / "a" / "link").symlink_to(root)
    before = len(os.listdir("/dev/fd"))
    for _ in range(20):
        with pytest.raises(safe_io.SafeIOError):
            safe_io.read_regular(root, "a/link/x", limit=10)
    assert len(os.listdir("/dev/fd")) == before
```

- [ ] **Step 3: Run — RED on `walk`**

Run: `uv run pytest -q -p no:cache tests/test_governance_safe_io.py`
Expected: all `[walk]` fail with `SafeIOError … macOS only`; `[nofollow_any]` on macOS pass (except `test_walk_refuses_dotdot_in_root` — walk-only).

- [ ] **Step 4: Implement `_open_walk` in `governance/safe_io.py`**

`_open`: when `any_component and NOFOLLOW_ANY is not None` — as now (`flags | NOFOLLOW_ANY`); when `any_component and NOFOLLOW_ANY is None` — `return _open_walk(path, flags, dir_fd, mode)`; when `any_component=False` — as now. Remove `_flag`. `OSError` handling (`ELOOP` → "symlink in path", otherwise `strerror`) — shared for both branches; text format — as now: `f"{path!r}: symlink in path"`, `f"{path!r}: {exc.strerror}"`.

`_open_walk`, algorithm:

```text
comps = path.split("/")
if path starts with "/": start = os.open("/", O_RDONLY|O_DIRECTORY); own = True; comps = comps[1:]
else: start = dir_fd (required; do not close); own = False
if comps is empty or any of comps ∈ {"", ".", ".."}: raise SafeIOError(f"{path!r}: path with empty, `.` or `..` component")
fd = start
for each intermediate c: nxt = openat(fd, c, O_RDONLY|O_DIRECTORY|O_NOFOLLOW); close fd if owned; fd = nxt
last: res = openat(fd, last, flags | O_NOFOLLOW, mode)
on OSError with errno ENOTDIR or ELOOP at any step: if fstatat(fd, name, follow_symlinks=False) is a symlink → errno.ELOOP (→ "symlink in path"); otherwise re-raise as-is
finally: close all owned descriptors except the one being returned
```

Module docstring: extend the `O_NOFOLLOW_ANY` paragraph with "on OSes without the flag — component-wise traversal from `/` or anchored `dir_fd` with `O_NOFOLLOW` at each step; the guarantee is the same".

- [ ] **Step 5: GREEN + lint**

Run: `uv run pytest -q -p no:cache tests/test_governance_safe_io.py && uv run ruff check governance/safe_io.py tests/test_governance_safe_io.py && uv run ruff format --check governance/safe_io.py tests/test_governance_safe_io.py`
Expected: all pass (on macOS both implementations), ruff clean. If `ruff` is not in the worktree `.venv` — `/Users/Andrei_Shtanakov/labs/all_ai_orchestrators/devtools/.venv/bin/ruff`.

- [ ] **Step 6: Commit**

```bash
git add governance/safe_io.py tests/test_governance_safe_io.py
git commit -m "feat(safe_io): component-wise no-symlink walk where O_NOFOLLOW_ANY is absent"
```

---

### Task 2: call directory and runner — tests run outside Darwin

**Files:**
- Modify: `tests/test_governance_sandbox.py` (`darwin_only` marker, 40 uses; `test_test_mode_runs_off_darwin`)
- Modify: `tests/test_governance_runner.py:10646-10700` (`_darwin_only`, 2 tests)
- Modify: `tests/test_governance_sandbox_live.py` — only if any test is skipped because of `O_NOFOLLOW_ANY`, not `sandbox-exec`

**Interfaces:**
- Consumes: Task 1 — `safe_io` works on any OS.
- Produces: —

- [ ] **Step 1: Remove `darwin_only` where the reason is only the call directory**

In `tests/test_governance_sandbox.py`: remove the marker with reason "call directory created via O_NOFOLLOW_ANY" from all tests that only need the call directory / `safe_io`. Tests that genuinely need `sandbox-exec` (launching under a profile, admission probe) — replace with a marker with a `sandbox-exec` reason. Decision per test — by what it calls. Fix the module docstring (line 6). In `test_test_mode_runs_off_darwin` remove the marker and the comment caveat. Same for 2 `_darwin_only` tests in `test_governance_runner.py` and any `test_governance_sandbox_live.py` tests with an `O_NOFOLLOW_ANY` reason.

- [ ] **Step 2: Run on macOS**

Run: `PYTHONPATH=…/steward/src uv run pytest -q -p no:cache tests/test_governance_sandbox.py tests/test_governance_runner.py tests/test_governance_sandbox_live.py`
Expected: pass; skip count in these files on macOS did not increase.

- [ ] **Step 3: Run on Linux (container)**

Run (from worktree root; `S` — directory in scratchpad):
```bash
git archive --format=tar HEAD | tar -x -C "$S/src"
podman run --rm -v "$S/src:/src:ro" docker.io/library/debian:bookworm sh -c '
  apt-get -qq update >/dev/null && apt-get -qq install -y git curl ca-certificates make procps >/dev/null
  curl -LsSf https://astral.sh/uv/0.11.23/install.sh | sh >/dev/null 2>&1; export PATH=$HOME/.local/bin:$PATH
  useradd -m u && cp -a /src /home/u/w && chown -R u /home/u/w
  su u -c "cd ~/w && git init -q && git add -A && git -c user.email=t@t -c user.name=t commit -qm s && export PATH=$PATH && uv python install 3.12 >/dev/null 2>&1 && uv sync -q --frozen --group governance && uv run --frozen --group governance pytest -q -rs -p no:cache tests/test_governance_safe_io.py tests/test_governance_sandbox.py tests/test_governance_runner.py tests/test_governance_sandbox_live.py"'
```
Expected: 0 failed; `-rs` output contains no reasons about `O_NOFOLLOW_ANY` / "call directory"; only `sandbox-exec` reasons remain. Record passed/skipped counters in the report.

- [ ] **Step 4: Commit**

```bash
git add tests/test_governance_sandbox.py tests/test_governance_runner.py tests/test_governance_sandbox_live.py
git commit -m "test(sandbox): call-dir tests run off Darwin; darwin_only kept only for sandbox-exec"
```

---

### Task 3: end-to-end test mode test and strict refusal outside Darwin

**Files:**
- Modify: `tests/test_governance_sandbox.py` (next to `test_test_mode_runs_off_darwin`, fixtures `plain`, `_agent_writes_plain`, `_launch`)

**Interfaces:**
- Consumes: Task 1, Task 2; existing fixtures `plain`, `_agent_writes_plain(plain, monkeypatch)`, `_launch(plain)`.
- Produces: —

- [ ] **Step 1: Tests**

```python
def test_test_mode_walk_publishes_node(plain, monkeypatch):
    """Traversal instead of O_NOFOLLOW_ANY: call directory created, node transferred."""
    monkeypatch.setattr(safe_io, "NOFOLLOW_ANY", None)
    monkeypatch.setattr(author_launch, "_os_name", lambda: "linux")
    seen = _agent_writes_plain(plain, monkeypatch)
    out = _launch(plain)
    assert out.ok, out
    assert "call" in seen
    # node published to target bundle — path from `plain` fixture


def test_test_mode_through_symlinked_home(plain, tmp_path, monkeypatch):
    """HOME/XDG behind a symlink (Silverblue): callers canonicalize roots."""
    monkeypatch.setattr(safe_io, "NOFOLLOW_ANY", None)
    real_state = Path(os.path.realpath(tmp_path)) / "real-state"
    real_state.mkdir()
    (tmp_path / "state-link").symlink_to(real_state)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state-link"))
    _agent_writes_plain(plain, monkeypatch)
    assert _launch(plain).ok
    assert any(real_state.rglob("*"))


def test_strict_off_darwin_refuses_before_call_dir(strict_fixture, monkeypatch):
    """strict outside macOS: refusal before call directory and agent launch; does not fall back to test."""
    monkeypatch.setattr(author_launch, "_os_name", lambda: "linux")
    ran = []
    monkeypatch.setattr(author_launch, "_run_agent", lambda *a, **k: ran.append(a))
    out = _launch(strict_fixture)
    assert not out.ok
    assert "macOS only" in out.reason
    assert ran == []
    assert not sandbox.calls_root().exists()
```

`strict_fixture` — existing strict-config fixture in this file (find by `mode = "strict"` / absence of config); if no suitable one — create on the model of `plain`, without `[harness]` test. The last node check line in the first test — fill in from the `plain` fixture (what file the agent writes and where it is published). The refusal reason field name — from the actual type of `_launch` result.

- [ ] **Step 2: RED/GREEN**

Run: `PYTHONPATH=…/steward/src uv run pytest -q -p no:cache tests/test_governance_sandbox.py -k "walk_publishes or symlinked_home or strict_off_darwin"`
Expected: on branch with Task 1 — pass immediately (these are fixture tests, not new code). Verify that they **catch** a breakage: temporarily revert `_open_walk` to opening the root with plain `os.open(root)` — `test_test_mode_through_symlinked_home` should stay green (canonicalization in callers), and Task 1 `test_symlinked_ancestor_of_root_refuses` — go red; temporarily remove canonicalization in `sandbox.calls_root` — `test_test_mode_through_symlinked_home` goes red. Revert both changes. Record in the report.

- [ ] **Step 3: Full suite on macOS and Linux**

Run (macOS): `PYTHONPATH=…/steward/src uv run pytest -q -p no:cache --deselect tests/test_governance_sandbox.py::test_create_call_dir_for_devtools_itself_as_target`
Expected: 0 failed. If `test_runner_z14_*` fail with `FileNotFoundError: gate-check` — this is a worktree environment (`ln -s /Users/Andrei_Shtanakov/labs/all_ai_orchestrators/devtools/.venv/bin/gate-check .venv/bin/`), not a regression.

Run (Linux): container from Task 2 Step 3, all of `tests/` except `tests/df` (`--ignore=tests/df`), under an unprivileged user.
Expected: 0 failed; skips with reason about `O_NOFOLLOW_ANY`/call directory — 0.

- [ ] **Step 4: Commit**

```bash
git add tests/test_governance_sandbox.py
git commit -m "test(author): test-mode authoring via walk, symlinked HOME, strict refusal off Darwin"
```

---

## After the tasks

- Final branch review (opus), one round of fixes.
- PR in devtools: "DarkFactory on Linux — PR1: portable safe_io"; in description — that `install.sh` and instructions are untouched (PR2), Linux measurements (passed/skipped before and after), **merged by owner**.
- `sh review-pr.sh devtools <pr> --dry-run --write-verdict <file>` → `--use-verdict <file>`.
- Link to owner; agent **does not merge**.
