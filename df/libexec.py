"""The `libexec/` wrappers of stage 2a (spec 4.2; Task 4) and stage 2b
(`df-precheck`, plan decision 4).

Each wrapper is a root-owned `0755` `sh` script of one `exec` line: the
administrative Python of the `current` record runs the stage-1 entry
(`bin/darkfactory-entry.py`, its contract unchanged) with a fixed subcommand
and the wrapper's own arguments. `sudo` and the roles run the wrappers, never
the Python itself, so the path of the interpreter is written here and nowhere
else. A new release with another admin Python makes them stale:
`wrappers_stale` is what `darkfactory install` uses to say so (exit code 0),
`wrapper_problems` shows it in full (doctor's `roles.libexec`, Task 13) and
`darkfactory roles setup` rewrites them. A host set up before a wrapper was
added (2a, without `df-precheck`) is stale the same way.
"""

from __future__ import annotations

import os
import shlex
import stat
from pathlib import Path

from df import admin, fsutil
from df import platform as plat
from df.config import ReleaseEntry
from df.journal import StepFailed
from df.paths import Layout
from df.state import Snapshot

WRAPPER_MODE = 0o755
#: Paths relative to `Layout.opt`.
WRAPPERS: tuple[str, ...] = (
    "libexec/df-launch",
    "libexec/df-review-run",
    "libexec/df-publish",
    "libexec/df-precheck",
    "bin/df-run-start",
)
#: The entry subcommand (with its fixed words) of each wrapper.
_SUBCOMMANDS = {
    "libexec/df-launch": "launch exec",
    "libexec/df-review-run": "launch exec df-review review",
    "libexec/df-publish": "publisher serve",
    # no argument: sudoers allows `df-precheck ""` only
    "libexec/df-precheck": "precheck serve",
    # `start` or `resume` is the caller's first argument
    "bin/df-run-start": "run",
}
_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
_STEP = "libexec"
TEXT_MISMATCH = "text does not match the expected"


def wrapper_path(layout: Layout, name: str) -> Path:
    """Where wrapper `name` lives: through `Layout`, the one source of paths."""
    if name == "bin/df-run-start":
        return layout.run_start
    if name in WRAPPERS:
        return layout.libexec / name.removeprefix("libexec/")
    raise ValueError(f"not a wrapper: {name!r}")


def wrapper_text(layout: Layout, name: str, admin_python: Path) -> str:
    """The exact text of wrapper `name` (an entry of `WRAPPERS`)."""
    subcommand = _SUBCOMMANDS.get(name)
    if subcommand is None:
        raise ValueError(f"not a wrapper: {name!r}")
    python, entry = shlex.quote(str(admin_python)), shlex.quote(str(layout.entry))
    return f'#!/bin/sh\nexec {python} -I -B -S {entry} {subcommand} "$@"\n'


def admin_python_of(layout: Layout, snap: Snapshot) -> Path:
    """The admin Python of the `current` record; none is `StepFailed`."""
    entry: ReleaseEntry | None = snap.entry
    if snap.release_id is None or entry is None:
        raise StepFailed("release", "no active release: run darkfactory install first")
    return admin.admin_python_path(layout, entry.admin_python, plat.detect_platform())


def install_wrappers(layout: Layout, admin_python: Path) -> None:
    """Write every wrapper atomically, root-owned `0755`."""
    for name in WRAPPERS:
        text = wrapper_text(layout, name, admin_python)
        path = wrapper_path(layout, name)
        try:
            fsutil.write_atomic(path, text, WRAPPER_MODE)
        except OSError as exc:
            raise StepFailed(_STEP, f"{path}: {exc}") from exc


def wrapper_problems(layout: Layout, admin_python: Path) -> list[str]:
    """Every wrapper: a regular root file, `0755`, the expected text, and a
    path that passes the trusted-path policy; empty means all hold."""
    problems: list[str] = []
    for name in WRAPPERS:
        path = wrapper_path(layout, name)
        text = wrapper_text(layout, name, admin_python)
        found = root_file_problems(path, text, WRAPPER_MODE)
        problems += found
        if not found:
            problems += plat.trusted_path_problems(path)
    return problems


def wrappers_present(layout: Layout) -> bool:
    """Some wrapper path exists: `roles setup` has run on this host."""
    return any(os.path.lexists(wrapper_path(layout, n)) for n in WRAPPERS)


def wrappers_stale(layout: Layout, admin_python: Path) -> bool:
    """Some wrapper exists and holds another text: written for another admin
    Python (or by another version); or some exist and one is missing: set up
    before it was added. A stage-1-only host has none: not stale."""
    if not wrappers_present(layout):
        return False
    return any(
        not os.path.lexists(wrapper_path(layout, name))
        or any(TEXT_MISMATCH in p for p in _text_problems(layout, name, admin_python))
        for name in WRAPPERS
    )


def _text_problems(layout: Layout, name: str, admin_python: Path) -> list[str]:
    text = wrapper_text(layout, name, admin_python)
    return root_file_problems(wrapper_path(layout, name), text, WRAPPER_MODE)


def root_file_problems(path: Path, text: str, mode: int) -> list[str]:
    """`path` must be a regular file of root, exactly `mode`, holding `text`.

    Opened without following a link or blocking; what is read is bounded by
    the expected text, so a huge file costs nothing."""
    try:
        fd = os.open(path, _FLAGS)
    except FileNotFoundError:
        return [f"{path}: no file"]
    except OSError as exc:
        return [f"{path}: {exc.strerror or exc} (not a regular file)"]
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            return [f"{path}: not a regular file"]
        problems = []
        if fsutil.owner_uid(st) != plat.ROOT_UID:
            problems.append(f"{path}: owner uid {fsutil.owner_uid(st)}, not root")
        if stat.S_IMODE(st.st_mode) != mode:
            problems.append(
                f"{path}: mode {stat.S_IMODE(st.st_mode):04o}, expected {mode:04o}"
            )
        want = text.encode("utf-8")
        if os.read(fd, len(want) + 1) != want:
            problems.append(f"{path}: {TEXT_MISMATCH}")
        return problems
    except OSError as exc:
        return [f"{path}: {exc.strerror or exc}"]
    finally:
        os.close(fd)
