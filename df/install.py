"""The install transaction (spec 3.3, Task 9).

Part 1 (9-A): the real route calls.

`InstallRun` carries everything one install run's routes need (I1): it is
built after the preparation steps, the trusted checkouts and the account.
`install_calls` is every route call (`acceptance_calls` plus the release's
own: `activate`, `write_release_json`, `register`, `write_atomic`);
`install_actions` makes each action of the table a `route_action` over them;
`read_for` reads the facts with the real admin predicates (`admin_ready`,
`command_ready`). `rollback_calls` is the route `rollback` without a profile,
a network or an account (I5).

Part 2 (9-B): the preparation steps 1-3 (`install_steps`), the trusted
checkouts and the uv settings, the writer's `pending.toml` (`read_pending`,
`new_pending`), the recovery of an interrupted install (`recover_pending`,
`rollback`) and the whole run under the writer lock (`run_install`), in the
fixed security order of I6, I7 and M4.
"""

from __future__ import annotations

import os
import stat
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from df import accept, admin, fsutil, inputs, journal, lockset, release
from df import build as build_mod
from df import install_table as table
from df import manifest as manifest_mod
from df import platform as plat
from df.accept import Facts
from df.build import BuildPlan
from df.config import (
    Account,
    ConfigError,
    InstallConfig,
    Pending,
    ReleaseEntry,
    config_digest,
    dump_install,
    dump_pending,
    load_accounts,
    load_pending,
    parse_install,
)
from df.digest import TreeError, release_digest
from df.inputs import InstalledDist, installed_distributions, lock_digest
from df.journal import Step, StepFailed, run_steps
from df.manifest import ManifestError, Profile, RepoPin
from df.paths import Layout
from df.platform import PlatformName
from df.receive import CopyLimits
from df.release import ReleaseRecord, RepoRecord
from df.routes import (
    Call,
    RouteContext,
    acceptance_calls,
    implementation,
    is_nested,
    removal_calls,
    route_action,
    run_route,
    where,
)
from df.state import Snapshot

#: Modes of the files `write_atomic` writes without a wrapper (M13): the
#: entry is read, the command executed, `install.toml` read by everyone.
ENTRY_MODE = 0o644
COMMAND_MODE = 0o755
INSTALL_MODE = 0o644

_REGISTER_STEP = "register"
_LAUNCHER_STEP = "launcher"


@dataclass(frozen=True)
class InstallRun:
    """One install run (I1): the configuration, its `pending.toml`, the
    profile, the plan and the trusted checkouts, the journal, the admin
    Python key and `df-build`'s uid — one carrier for every route call.

    `ctx` is the run's `RouteContext`, shared by every call. The install
    digest is one value, `config_digest(cfg)`: `acceptance_calls` writes the
    marks under it and `read_for` reads them under it (M8); a `pending` of
    another digest or whose `install_text` is not `cfg` rendered (the text
    `commit-config` writes) is `StepFailed("pending")`.
    """

    layout: Layout
    cfg: InstallConfig
    pending: Pending
    profile: Profile
    platform: PlatformName
    plan: BuildPlan
    limits: CopyLimits
    refs: Mapping[str, Path]
    journal: Path
    run_id: str
    python_key: str
    build_uid: int
    ctx: RouteContext = field(default_factory=RouteContext)

    def __post_init__(self) -> None:
        if self.install_digest != self.pending.install_digest:
            raise StepFailed(
                "pending", "install_digest does not equal the configuration"
            )
        if dump_install(self.cfg) != self.pending.install_text:
            raise StepFailed("pending", "install_text does not equal the configuration")
        rid = self.release_id
        if (self.plan.release_id, self.plan.release_dir) != (
            rid,
            self.layout.release_dir(rid),
        ):
            raise AssertionError(f"plan of another release: {self.plan.release_id}")
        if self.platform != plat.detect_platform():
            raise AssertionError(f"platform {self.platform} is not the host's (m2)")
        if self.python_key != build_mod.python_key(self.profile.python, self.platform):
            raise AssertionError(f"python_key {self.python_key!r} != the profile's")

    @property
    def release_id(self) -> str:
        """The release this run installs: `pending.release_id`."""
        return self.pending.release_id

    @property
    def install_digest(self) -> str:
        """The one install digest of the run (M8)."""
        return config_digest(self.cfg)


def install_calls(run: InstallRun) -> dict[str, Call]:
    """Every call of every route: `acceptance_calls` and the release's own.

    Keys are exactly `route_leaves()` and `WRAPS`. `write_release_json`
    builds the record (`release_record`), `register` writes the registry
    entry of the same record, `activate` is `release.activate`;
    `write_atomic` (targets without a wrapper) writes the entry text from
    the release's own admin code and the command for the registered admin
    Python (one source with `command_ready`, I3), and `install.toml` from
    `pending.toml`.
    """
    calls = acceptance_calls(
        run.layout,
        run.release_id,
        install=run.cfg,
        profile=run.profile,
        platform=run.platform,
        plan=run.plan,
        limits=run.limits,
        refs=run.refs,
        journal=run.journal,
        run_id=run.run_id,
        python_key=run.python_key,
        ctx=run.ctx,
    )
    return calls | _ReleaseCalls(run).calls()


def install_actions(run: InstallRun) -> Mapping[str, Callable[[Facts], None]]:
    """Every action of the table as `route_action` over `install_calls(run)`.

    Keys are the actions of `ROWS` (and `UNKNOWN_ROW`) without `""` and
    `"stop"`; each checks its own phase, then runs its route (F14) with the
    run's admin Python key and `df-build` uid. The calls of each route, in
    order:

    <!-- install-route-calls:begin -->
    | Action | Calls in order (with conditions and objects) |
    |---|---|
    | `build-dir` | `prepare_dir` releases/<id> |
    | `build` | `run_build` as `df-build` → `write_atomic` accept/<id>.toml: built |
    | `seal` | `reap_user_processes` df-build → `seal` releases/<id> |
    | `copy` | `accept_copy` releases/<id> → `write_atomic` accept/<id>.toml: copied |
    | `copy-partial` | `remove_own_tree` releases/<id> → `accept_copy` releases/<id> → `write_atomic` accept/<id>.toml: copied |
    | `verify` | if `staging/<id>/tree` is present: `cleanup_tree` staging/<id>/tree → if `staging/<id>` is present without `tree`: `remove_empty_dir` staging/<id> → `check_links` releases/<id> → `verify_chmod` releases/<id> → `verify_sources` releases/<id> → `distribution_problems` releases/<id> → `static_problems` releases/<id> → `cleanup_build_home` build_home/tmp → `cleanup_build_home` build_home/cache → `transfer_check` releases/<id> → `tree_digest` releases/<id> = mark → `write_atomic` accept/<id>.toml: max(stage, verified) |
    | `admin` | if `admin-python/.staging` is present: `remove_own_tree` admin-python/.staging → if `admin-python/cpython-…` is absent: `install_admin_python` admin-python/cpython-… → if `admin-python/.staging` is present: `remove_own_tree` admin-python/.staging → if `admin/<id>` is present: `remove_own_tree` admin/<id> → `install_admin` admin/<id> → `write_atomic` accept/<id>.toml: admin |
    | `register` | `write_atomic` releases/<id>/release.json → `write_atomic` /etc/df/releases.toml |
    | `activate` | `activate` /opt/df/current |
    | `launcher` | `write_atomic` bin/darkfactory-entry.py → `write_atomic` bin/darkfactory → if `/usr/local/bin` passes the trusted-path policy: `link_command` /usr/local/bin/darkfactory |
    | `commit-config` | `write_atomic` /etc/df/install.toml → `remove_durably` pending.toml |
    | `cleanup` | if the root directory `releases/<id>` is root's: `remove_own_tree` releases/<id> → if the root directory is `df-build`'s: `cleanup_tree` releases/<id> → if `staging/<id>/tree` is present: `cleanup_tree` staging/<id>/tree → if `staging/<id>` is present without `tree`: `remove_empty_dir` staging/<id> → if `admin/<id>` is present: `remove_own_tree` admin/<id> → if the mark is present: `remove_durably` accept/<id>.toml |
    | `rollback` | if id is not in `releases.toml` and the root directory `releases/<id>` is root's: `remove_own_tree` releases/<id> → if id is not in `releases.toml` and the root directory is `df-build`'s: `cleanup_tree` releases/<id> → if id is not in `releases.toml` and `staging/<id>/tree` is present: `cleanup_tree` staging/<id>/tree → if id is not in `releases.toml` and `staging/<id>` is present without `tree`: `remove_empty_dir` staging/<id> → if id is not in `releases.toml` and `admin/<id>` is present: `remove_own_tree` admin/<id> → if id is not in `releases.toml` and the mark is present: `remove_durably` accept/<id>.toml → `remove_durably` pending.toml |
    <!-- install-route-calls:end -->
    """
    calls = install_calls(run)
    return {
        action: route_action(
            run.layout,
            run.release_id,
            action,
            calls=calls,
            python_key=run.python_key,
            build_uid=run.build_uid,
        )
        for action in ACTIONS
    }


#: Every action of the table: `Row.action` of `ROWS` and `UNKNOWN_ROW`.
ACTIONS: tuple[str, ...] = tuple(
    sorted({r.action for r in (*table.ROWS, table.UNKNOWN_ROW)} - {"", "stop"})
)


def read_for(run: InstallRun) -> Callable[[], Facts]:
    """The facts of the run's release for `drive` (R33.F5): `read_facts`
    under the run's install digest, with `admin.admin_ready` and `L` =
    `admin.launcher_ready` for the entry's admin Python. `read_facts` asks
    `L` only when `intact` holds, so `L` does not re-derive it (PR #628:
    no third tree digest or admin walk per read); `command_ready` stays the
    standalone `L` for callers without `intact`."""
    layout, rid = run.layout, run.release_id

    def read() -> Facts:
        return accept.read_facts(
            layout,
            rid,
            install_digest=run.install_digest,
            build_uid=run.build_uid,
            launcher_ready=lambda: _launcher_of(layout, rid),
            admin_ready=admin.admin_ready,
        )

    return read


def _launcher_of(layout: Layout, release_id: str) -> bool:
    """`L` given `intact`: the command is what the entry's admin code makes."""
    entry = accept.registry_entry(layout, release_id)
    return entry is not None and admin.launcher_ready(
        layout, release_id, python=entry.admin_python
    )


def command_ready(layout: Layout, release_id: str) -> bool:
    """`L` of `release_id` (I3): the command is what its own admin code makes.

    No registry entry, or one not `intact` — false, and nothing of the
    release's admin tree is read. Otherwise `admin.launcher_ready` for the
    entry's admin Python: the same Python and the same entry source the
    route `launcher` writes. The entry's status is not read: like `intact`,
    `L` is a fact of the files; revocation is the table's (n4).
    """
    return command_ready_of(
        layout, release_id, accept.registry_entry(layout, release_id)
    )


def command_ready_of(
    layout: Layout, release_id: str, entry: ReleaseEntry | None
) -> bool:
    """`command_ready` for a given registry entry: a snapshot's value, so
    bootstrap's healthy-command check (M16) re-reads no registry (I2)."""
    if entry is None or not accept.entry_intact(
        layout, release_id, entry, admin_ready=admin.admin_ready
    ):
        return False
    return admin.launcher_ready(layout, release_id, python=entry.admin_python)


def rollback_calls(
    layout: Layout, release_id: str, journal: Path, run_id: str
) -> dict[str, Call]:
    """The calls of the route `rollback`, exactly (I5): the removing calls of
    `acceptance_calls`, the same functions (`routes.removal_calls`), without
    a profile or a network. No account is needed unless a builder tree is
    there: `cleanup_tree` runs the cleaner as `df-build`, so it first
    requires `verify_build_user` empty (security order: no `run_as` before
    it), else `StepFailed("rollback")` before the cleaner runs (I-1); route
    steps before it (e.g. a root-owned `releases/<id>`) may already be
    removed, which a retry repeats idempotently. `journal`
    and `run_id` name the run that rolls back (the step naming of its
    failures is the caller's).
    """
    del journal, run_id  # the caller journals (M7)
    calls = removal_calls(layout, release_id)
    cleanup = calls["cleanup_tree"]

    def cleanup_tree(target: str) -> None:
        problems = build_mod.verify_build_user(layout)
        if problems:
            parent, name = where(layout, release_id, target)
            raise StepFailed(
                "rollback",
                f"{parent / name}: the df-build account is not ready — the builder "
                f"tree cannot be cleaned up: {'; '.join(problems)}",
            )
        cleanup(target)

    return calls | {"cleanup_tree": cleanup_tree}


# ---------- the release's own calls ----------


@dataclass
class _ReleaseCalls:
    """The calls of Task 9 over one run: the record, the registry, the link
    `current` and the files written without a wrapper."""

    run: InstallRun
    record: ReleaseRecord | None = None

    def calls(self) -> dict[str, Call]:
        return {
            "write_release_json": self.write_release_json,
            "register": self.register,
            "activate": self.activate,
            "write_atomic": self.write_atomic,
        }

    def write_release_json(self, _target: str) -> None:
        """Wrapper `write_release_json`: the record of the accepted copy."""
        self.record = release_record(self.run)
        lay = self.run.layout
        release.write_release_json(lay.release_dir(self.run.release_id), self.record)

    def register(self, _target: str) -> None:
        """Wrapper `register`: the registry entry of the same record."""
        rec = self.record if self.record is not None else release_record(self.run)
        release.register(self.run.layout, rec)

    def activate(self, _target: str) -> None:
        release.activate(self.run.layout, self.run.release_id)

    def write_atomic(self, target: str) -> None:
        """Protocol `write_atomic` for the targets without a wrapper."""
        lay, rid = self.run.layout, self.run.release_id
        if target == "bin/darkfactory-entry.py":
            fsutil.write_atomic(
                lay.entry, admin.release_entry_text(lay, rid), ENTRY_MODE
            )
        elif target == "bin/darkfactory":
            text = admin.launcher_text(
                lay, _registered_python(lay, rid), self.run.platform
            )
            fsutil.write_atomic(lay.launcher, text, COMMAND_MODE)
        elif target == "/etc/df/install.toml":
            path = lay.etc / "install.toml"
            fsutil.write_atomic(path, self.run.pending.install_text, INSTALL_MODE)
        else:
            raise AssertionError(f"write_atomic without a wrapper: {target!r}")


def _registered_python(layout: Layout, release_id: str) -> str:
    """The admin Python of the registry entry: the command names it (I3).

    The status is not read here: the rows that run `launcher` already hold
    `reg ∧ intact`, and revocation is the table's, as for `intact` (n4).
    """
    entry = accept.registry_entry(layout, release_id)
    if entry is None:
        raise StepFailed(_LAUNCHER_STEP, f"{release_id}: not in releases.toml")
    return entry.admin_python


def release_record(run: InstallRun) -> ReleaseRecord:
    """The record of the run's accepted copy (spec 3.5, I4, M12).

    From the valid `admin` mark: the digest, the admin digest and Python,
    `python_declared` and `uv_version_declared`. The copy's digest must
    equal the mark's (`StepFailed("register")`); only then are the
    environments read: `distributions_declared` is each repo's
    `installed_distributions` of `venv/<repo>` (the lists
    `distribution_problems` accepted on this tree, I4b). `lock_sha256` is
    the trusted checkout's `uv.lock` (`inputs.lock_digest`).
    """
    lay, rid = run.layout, run.release_id
    mark = accept.load_mark(lay, rid, install_digest=run.install_digest)
    if mark is None or mark.stage != "admin":
        raise StepFailed(_REGISTER_STEP, f"{rid}: no admin mark")
    tree = lay.release_dir(rid)
    try:
        have = release_digest(tree)
    except (TreeError, OSError) as exc:
        raise StepFailed(_REGISTER_STEP, f"{tree}: {exc}") from exc
    if have != mark.tree_digest:
        raise StepFailed(
            _REGISTER_STEP, f"{tree}: digest {have}, mark {mark.tree_digest}"
        )
    if mark.admin_digest is None or mark.admin_python is None:
        raise AssertionError("an admin mark carries its admin fields")
    if mark.python_declared is None:
        raise AssertionError("an admin mark carries python_declared")
    return ReleaseRecord(
        id=rid,
        digest=have,
        admin_digest=mark.admin_digest,
        admin_python=mark.admin_python,
        manifest_repo=run.cfg.manifest_repo,
        manifest_sha=run.cfg.manifest_sha,
        profile=run.profile.name,
        platform=run.platform,
        created_at=_utc_now().isoformat(timespec="seconds"),
        repos=tuple(_repo_record(run, pin) for pin in run.profile.repos),
        python_declared=accept.parse_declared(mark.python_declared),
        uv_version_declared=mark.uv_version_declared,
        distributions_declared=_distributions(run, tree),
    )


def _repo_record(run: InstallRun, pin: RepoPin) -> RepoRecord:
    ref = run.refs.get(pin.name)
    if ref is None:
        raise StepFailed(_REGISTER_STEP, f"{pin.name}: no trusted checkout")
    try:
        lock = lock_digest(ref / "uv.lock", pin.name)
    except StepFailed as exc:
        raise StepFailed(_REGISTER_STEP, exc.detail) from exc
    return RepoRecord(pin.name, pin.url, pin.sha, lock, pin.groups)


def _distributions(run: InstallRun, tree: Path) -> dict[str, tuple[InstalledDist, ...]]:
    out: dict[str, tuple[InstalledDist, ...]] = {}
    for pin in run.profile.repos:
        try:
            out[pin.name] = tuple(installed_distributions(tree / "venv" / pin.name))
        except (TreeError, OSError) as exc:
            raise StepFailed(_REGISTER_STEP, f"{pin.name}: {exc}") from exc
    return out


def _utc_now() -> datetime:
    return datetime.now(UTC)


# ---------- part 2: preparation, recovery and the run (9-B) ----------

#: Mode of `pending.toml`: it holds the text of `install.toml` (`0644`).
PENDING_MODE = 0o644
#: Directories whose mode step 2 requires exactly (M3): `staging` lists no
#: id to `df-build`, the marks and the evidence are root's alone.
EXACT_MODES = ("staging", "quarantine", "marks_dir", "verify_dir", "admin_home")
_PREP_DIR_MODES: tuple[tuple[str, int], ...] = (
    ("opt", 0o755),
    ("releases", 0o755),
    ("staging", 0o711),
    ("quarantine", 0o711),
    ("admin", 0o755),
    ("admin_python", 0o755),
    ("bin_dir", 0o755),
    ("etc", 0o755),
    ("var", 0o755),
    ("marks_dir", 0o700),
    ("verify_dir", 0o700),
    ("admin_home", 0o700),
)
#: Parents of what a rollback removes (I7): trusted before any removal.
ROLLBACK_PARENTS = ("opt", "releases", "staging", "admin")
_DIR_OPEN = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC
_DATA_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
_TRUST_STEP = "trusted-paths"
_PENDING_STEP = "pending"
_ROLLBACK_STEP = "rollback"

Decision = Literal["none", "resume", "rollback"]


def prep_dirs(layout: Layout) -> tuple[tuple[Path, int], ...]:
    """The directories step 2 creates and requires, in creation order, with
    their modes (M3); `install_dir` is `writer_lock`'s."""
    return tuple((getattr(layout, name), mode) for name, mode in _PREP_DIR_MODES)


@dataclass
class Prepared:
    """What the preparation steps found: step 1 puts the profile here (I1)."""

    profile: Profile | None = None


def install_steps(layout: Layout, cfg: InstallConfig, prepared: Prepared) -> list[Step]:
    """The preparation steps 1-3 for `run_steps` (spec 3.3; I1, I6, M3, M4).

    1. `manifest`: the check fetches the manifest (HTTPS read only) and
       parses the profile into `prepared`; a refusal -- also a profile Python
       without a measured Tcl/Tk list (`build.unmeasured_python`), before any
       host change -- is `StepFailed("manifest", <problems>)` from the check.
    2. `trusted-paths`: the approved CLI first, then every directory of
       `prep_dirs`, settled first; any problem is `StepFailed("trusted-paths",
       <paths and reasons>)`. `do()` creates missing ones and sets every
       `repairable` one of root's -- in **every** prep directory, exact or
       not: narrower than its mode, or with an inherited `S_ISGID` -- to its
       mode, durably (`fsutil.make_dir`); an operator's narrower mode on a
       non-exact directory (e.g. `/opt/df` `0750`) is therefore widened to
       `0755`. Another owner, group/other write or a wider exact mode stays
       a refusal; nothing gains write for group or others.
    3. `build-user`: `verify_build_user` empty, and only then `whoami_as`
       equals the record (no process of `df-build` before readiness);
       `do()` is `create_build_user`.
    """
    platform = plat.detect_platform()

    def manifest_ready() -> bool:
        prepared.profile = _profile(cfg)
        return True

    return [
        Step("manifest", manifest_ready, lambda: None),
        Step(
            _TRUST_STEP,
            lambda: _trusted_ready(layout, cfg, platform),
            lambda: _make_prep_dirs(layout),
        ),
        Step(
            "build-user",
            lambda: _build_user_ready(layout),
            lambda: _create_build_user(layout),
            lambda: _build_user_problems(layout),
        ),
    ]


def _profile(cfg: InstallConfig) -> Profile:
    where_ = f"{cfg.manifest_repo}@{cfg.manifest_sha}"
    try:
        data = manifest_mod.fetch_manifest(cfg.manifest_repo, cfg.manifest_sha)
        profile = manifest_mod.parse_profile(data, cfg.profile)
    except ManifestError as exc:
        raise StepFailed("manifest", f"{where_}: {'; '.join(exc.problems)}") from exc
    except OSError as exc:
        raise StepFailed("manifest", f"{where_}: {exc}") from exc
    refusal = build_mod.unmeasured_python(profile.python)
    if refusal is not None:
        raise StepFailed("manifest", f"{where_}: {refusal}")
    return profile


def _trusted_ready(layout: Layout, cfg: InstallConfig, platform: PlatformName) -> bool:
    """Step 2's check. What it sees is settled first (spec 3.3 r6). Every
    problem refuses; absence -- or a root directory whose mode `do()` may
    set (`fsutil.repairable`: narrower, or an inherited `S_ISGID`; never a
    wider one, never another owner's) -- asks for `do()`."""
    problems = list(plat.approved_cli_problems(cfg.approved_cli, platform))
    _settle_prep_dirs(layout)
    missing = False
    exact = {getattr(layout, name) for name in EXACT_MODES}
    for path, mode in prep_dirs(layout):
        problems += policy_problems(path)
        st = _lstat(path)
        if st is None:
            missing = True
        elif stat.S_ISDIR(st.st_mode):
            have = stat.S_IMODE(st.st_mode)
            if _repairable_own(st, mode):
                missing = True
            elif path in exact and have != mode:
                problems.append(f"{path}: mode {have:04o}, expected {mode:04o}")
    if problems:
        raise StepFailed(_TRUST_STEP, "; ".join(dict.fromkeys(problems)))
    return not missing


def _repairable_own(st: os.stat_result, mode: int) -> bool:
    """Root's directory `fsutil.make_dir` sets to `mode` (`repairable`)."""
    owned = fsutil.owner_uid(st) == plat.ROOT_UID
    return owned and fsutil.repairable(st, mode)


def _settle_prep_dirs(layout: Layout) -> None:
    """Sync every existing directory of `prep_dirs` and its ancestors, and
    the parent of each (links followed: macOS `/etc`), so no name a retry
    found is used unsettled."""
    seen: list[Path] = []
    for path, _mode in prep_dirs(layout):
        node = path
        while node != layout.root and layout.root in node.parents:
            st = _lstat(node)
            if st is not None and stat.S_ISDIR(st.st_mode):
                for target in (node, node.parent):
                    if target not in seen:
                        seen.append(target)
            node = node.parent
    for target in sorted(seen, key=lambda p: len(p.parts)):
        try:
            fsutil.sync_dir(target)
        except OSError as exc:
            raise StepFailed(_TRUST_STEP, f"{target}: {exc}") from exc


def policy_problems(path: Path) -> list[str]:
    """The trusted-path policy of a directory root acts under (I-1, I-3).

    Absent: the policy of its nearest existing ancestor — never skipped, so
    only root could create anything between that ancestor and `path`. A
    non-directory (a link included, by `lstat`): a problem. Otherwise
    `trusted_path_problems(path)`. One helper for step 2 and the rollback.
    """
    st = _lstat(path)
    if st is None:
        return plat.trusted_path_problems(_existing_ancestor(path))
    if not stat.S_ISDIR(st.st_mode):
        return [f"{path}: not a directory"]
    return plat.trusted_path_problems(path)


def _make_prep_dirs(layout: Layout) -> None:
    """Step 2's `do()`: only after `_trusted_ready` passed for the same
    layout (m4). `_make_dir` opens each parent following links (macOS `/etc`
    is one); that is safe only because the check proved every component
    down to the nearest existing ancestor root's and unwritable by others.
    `fchmod` acts on a directory `fsutil.make_dir` opened `O_NOFOLLOW`: one
    it created (an inherited `S_ISGID` cleared), or a found one of root
    whose mode is `repairable` -- in every prep directory, not only the
    exact ones; it only narrows group/other write, never adds it."""
    for path, mode in prep_dirs(layout):
        for ancestor in _missing_ancestors(layout, path):
            _make_dir(ancestor, 0o755)
        _make_dir(path, mode)


def _missing_ancestors(layout: Layout, path: Path) -> list[Path]:
    out: list[Path] = []
    parent = path.parent
    while parent != layout.root and _lstat(parent) is None:
        out.insert(0, parent)
        parent = parent.parent
    return out


def _make_dir(path: Path, mode: int) -> None:
    """`path` durable at exactly `mode` (`fsutil.make_dir`): created, or
    found, settled and -- if root's and `repairable` -- set to it."""
    try:
        parent = os.open(path.parent, _DIR_OPEN)
    except OSError as exc:
        raise StepFailed(_TRUST_STEP, f"{path.parent}: {exc}") from exc
    try:
        fsutil.make_dir(parent, path.name, mode, path=path)
    except OSError as exc:
        raise StepFailed(_TRUST_STEP, f"{path}: {exc}") from exc
    finally:
        os.close(parent)


def _existing_ancestor(path: Path) -> Path:
    parent = path.parent
    while _lstat(parent) is None and parent != parent.parent:
        parent = parent.parent
    return parent


def _lstat(path: Path) -> os.stat_result | None:
    try:
        return os.stat(path, follow_symlinks=False)
    except (FileNotFoundError, NotADirectoryError):
        return None


def _build_user_ready(layout: Layout) -> bool:
    """`df-build` is ready: no `_build_user_problems`."""
    return not _build_user_problems(layout)


def _build_user_problems(layout: Layout) -> list[str]:
    """Why `df-build` is not ready (the refusal names it, D3): the problems
    of `verify_build_user`, and only when there are none (M4) `whoami_as`
    against the record."""
    problems = build_mod.verify_build_user(layout)
    if problems:
        return problems
    account = build_account(layout)
    if account is None:
        return [f"{plat.BUILD_USER}: no entry in accounts.toml"]
    got = build_mod.whoami_as(plat.BUILD_USER)
    want = (account.uid, account.gid)
    if got != want:
        return [f"whoami {plat.BUILD_USER}: {got}, the entry has {want}"]
    return []


def _create_build_user(layout: Layout) -> None:
    plat.create_build_user(layout)


def build_account(layout: Layout) -> Account | None:
    """The `df-build` record of `accounts.toml` in any state, else `None`
    (I5); an unreadable `accounts.toml` is `StepFailed("build-user")`."""
    try:
        return load_accounts(layout.accounts).get(plat.BUILD_USER)
    except ConfigError as exc:
        raise StepFailed("build-user", str(exc)) from exc


# ---------- the trusted checkouts ----------


def fetch_references(layout: Layout, profile: Profile, *, git: Path) -> dict[str, Path]:
    """Root's trusted checkout of every repo of the profile (Task 7,
    R33.F34): `verify/<repo>` by `inputs.fetch_reference` with the approved
    `git` — after step 2 only (I6)."""
    return {
        pin.name: inputs.fetch_reference(
            pin, layout.verify_dir / pin.name, git=git, layout=layout
        )
        for pin in profile.repos
    }


def uv_config_refusal(profile: Profile, refs: Mapping[str, Path]) -> None:
    """uv settings `UV_NO_CONFIG=1` would drop (spec 3.2, M5): the problems
    of **all** repos, each line `<repo>: …`, as one `StepFailed("build")`;
    the checkout's files are read as data, an unreadable one is a problem."""
    problems: list[str] = []
    for pin in profile.repos:
        ref = refs[pin.name]
        try:
            pyproject = _checkout_file(ref / "pyproject.toml", required=True)
            uv_toml = _checkout_file(ref / "uv.toml", required=False)
            lock = _checkout_file(ref / "uv.lock", required=True)
        except OSError as exc:
            problems.append(f"{pin.name}: {exc}")
            continue
        assert pyproject is not None and lock is not None
        problems += [
            f"{pin.name}: {p}"
            for p in lockset.uv_config_problems(pyproject, uv_toml, lock)
        ]
    if problems:
        raise StepFailed("build", "; ".join(problems))


def _checkout_file(path: Path, *, required: bool) -> bytes | None:
    """A regular file of a checkout, as data (no link followed)."""
    try:
        fd = os.open(path, _DATA_FLAGS)
    except FileNotFoundError:
        if required:
            raise OSError(f"{path.name}: no file") from None
        return None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError(f"{path.name}: not a regular file")
        with os.fdopen(fd, "rb", closefd=False) as fh:
            return fh.read()
    finally:
        os.close(fd)


# ---------- pending.toml ----------


def new_pending(cfg: InstallConfig, release_id: str, previous: str | None) -> Pending:
    """A fresh `pending.toml` for `release_id` (M8): `install_text` is `cfg`
    rendered and `install_digest` its one digest."""
    return Pending(
        run_id=uuid.uuid4().hex,
        release_id=release_id,
        install_text=dump_install(cfg),
        install_digest=config_digest(cfg),
        previous_current=previous,
    )


def read_pending(layout: Layout) -> Pending | None:
    """The writer's own `pending.toml`, read once under its lock (I2).

    Absent -> `None`. Invalid, an invalid id, or a text/digest pair that is
    not one configuration rendered (M8) -> `StepFailed("pending")`.
    """
    try:
        pending = load_pending(layout.pending)
        if pending is None:
            return None
        layout.release_dir(pending.release_id)
        cfg = parse_install(pending.install_text)
    except ConfigError as exc:
        raise StepFailed(_PENDING_STEP, f"{layout.pending}: {exc}") from exc
    if (
        config_digest(cfg) != pending.install_digest
        or dump_install(cfg) != pending.install_text
    ):
        raise StepFailed(
            _PENDING_STEP, f"{layout.pending}: install_text and install_digest disagree"
        )
    return pending


# ---------- I9: a damaged release under an unfinished install ----------

#: How bootstrap is started (`df/bootstrap.py`); the refusals name it.
BOOTSTRAP = "sudo <python ≥ 3.12> -I -B -S <devtools checkout>/df/bootstrap.py"
_DAMAGED_STEP = "damaged"
_V1_LIMIT = "until a consistent state is restored by hand (v1 limitation)"
_KEEP = (
    "do not switch current, do not edit the generation, do not touch releases/, "
    "admin/ and releases.toml"
)
_PREVIOUS_CONFIG = (
    " (the configuration of the previous attempt is install_text in the copy "
    "of pending.toml)"
)

DamageKind = Literal["switched", "unclosed", "pending"]


@dataclass(frozen=True)
class Damage:
    """The facts an I9 refusal names (R51-R53, task-9-i9-design.md §4.1).

    `kind`: `switched` -- `pending.toml` and `current` on its damaged
    release (G1(a)); `unclosed` -- no `pending.toml`, `current` damaged and
    not agreeing (G1(b)); `pending` -- the pending release registered and
    damaged, `current` the previous one (G2). `run_id` is `pending.toml`'s
    (none for `unclosed`), `current` the id `current` names. `install`:
    `install.toml` exists; `agrees`: it agrees with `release_id` -- the
    release is registered and its id starts with `id_prefix` of
    `install.toml`'s `manifest_sha` (§2.1).
    """

    kind: DamageKind
    release_id: str
    run_id: str | None
    current: str | None
    registered: bool
    install: bool
    agrees: bool


def unfinished_damage(
    layout: Layout, snap: Snapshot, pending: Pending | None
) -> str | None:
    """G1: the refusal of a writer outside the consistent state, else `None`.

    Consistent (§2.1): no `pending.toml`, and `current` absent, intact, or a
    registered release `install.toml` agrees with. Refused: (a)
    `pending.toml` names `current` and that release is damaged (owner
    23.10: the unfinished install already switched `current`); (b) no
    `pending.toml`, `current` damaged and not agreeing. Values of the
    snapshot plus `entry_intact` (the tree and `admin/`), computed only
    when (a) or (b) is possible. Runs before anything of a writer changes
    (`cli._writer`), so a refused run changes nothing.
    """
    cur = snap.release_id
    if cur is None or (pending is not None and pending.release_id != cur):
        return None
    found = damage_of(
        "unclosed" if pending is None else "switched",
        cur,
        None if pending is None else pending.run_id,
        cur,
        snap.entry,
        snap.install,
    )
    if pending is None and found.agrees:
        return None
    entry = snap.entry
    if entry is not None and accept.entry_intact(
        layout, cur, entry, admin_ready=admin.admin_ready
    ):
        return None
    return damaged_refusal(layout, found)


def damage_of(
    kind: DamageKind,
    release_id: str,
    run_id: str | None,
    current: str | None,
    entry: ReleaseEntry | None,
    cfg: InstallConfig | None,
) -> Damage:
    """The `Damage` of `release_id` from its registry entry and `install.toml`."""
    agrees = (
        entry is not None
        and cfg is not None
        and release_id.startswith(
            release.id_prefix(cfg.manifest_sha, plat.detect_platform())
        )
    )
    return Damage(
        kind, release_id, run_id, current, entry is not None, cfg is not None, agrees
    )


def damaged_refusal(layout: Layout, damage: Damage) -> str:
    """The text of an I9 refusal (one source for G1, G2 and G4).

    It names the release, the state and only the remaining manual steps:
    copies first, then `pending.toml`, then -- only when the state after it
    would still not be consistent -- the link `current`, then the command.
    Never `doctor` (refused in this state), never «return `current`», the
    generation only as a prohibition.
    """
    pending, journal_, current = layout.pending, layout.journal, layout.current
    outside = f"outside {layout.opt}, {layout.etc} and {layout.var}"
    rid, run_id = damage.release_id, damage.run_id
    then = f"then {_next_command(damage)}. {_KEEP}"
    if damage.kind == "unclosed":
        return (
            f"release {rid}: damaged (§3.8), current points to it, but "
            f"{_disagreement(damage)}: the unfinished install was closed by hand "
            f"incompletely; a new install is forbidden {_V1_LIMIT}. As root: "
            f"1) save a copy of {journal_} {outside}; 2) remove the link: "
            f"unlink {current}; {then}"
        )
    steps = (
        f"As root: 1) save copies of {pending} and {journal_} {outside}; "
        f"2) remove {pending}; "
    )
    if damage.kind == "pending":
        return (
            f"release {rid} of the unfinished install (run_id {run_id}) is damaged "
            f"(§3.8), current = {damage.current or 'none'} — the previous one; the "
            f"install cannot be continued (v1 limitation). {steps}{then}"
        )
    unlink = "" if damage.agrees else f"3) remove the link: unlink {current}; "
    return (
        f"release {rid}: damaged (§3.8), and the unfinished install (run_id "
        f"{run_id}) has already switched current to it; automatic continuation "
        f"and a new install are forbidden {_V1_LIMIT}. {steps}{unlink}{then}"
    )


def _disagreement(damage: Damage) -> str:
    if not damage.registered:
        return "the release is not in releases.toml"
    if not damage.install:
        return "there is no install.toml"
    return "install.toml does not agree with it"


def _next_command(damage: Damage) -> str:
    """`init` without `install.toml` (the previous attempt's configuration is
    in the saved `pending.toml`); `darkfactory install` while `current` stays
    on the previous release (bootstrap refuses a healthy command, M16);
    else bootstrap `install`."""
    if not damage.install:
        hint = "" if damage.run_id is None else _PREVIOUS_CONFIG
        return f"{BOOTSTRAP} init …{hint}"
    if damage.kind == "pending" and damage.current is not None:
        return f"darkfactory install (if the command refuses — {BOOTSTRAP} install)"
    return f"{BOOTSTRAP} install"


def recover_pending(
    layout: Layout, snap: Snapshot, requested: InstallConfig, pending: Pending | None
) -> Decision:
    """§3.3 "Unfinished installation", first thing under the writer lock.

    `snap` was read after `settle_on_acquire`; `pending` is `read_pending`'s.
    - no `pending.toml` -> `none`;
    - `current` is the pending id -> `resume`, whatever was requested (a
      differing request is journaled as `warn`, I8);
    - `current` is `previous_current` and the request is the pending
      configuration -> `resume`, unless the pending release is registered
      and damaged: then `StepFailed("damaged")` before any change (G2, I9);
    - `current` is `previous_current`, another configuration -> the route
      `rollback` runs here, then `generation_end`, and only then `rollback`
      is returned (M11);
    - any other `current` -> `StepFailed("pending")`: a human decides (M10).
    """
    if pending is None:
        return "none"
    current = snap.release_id
    same = config_digest(requested) == pending.install_digest
    if current == pending.release_id:
        if not same:
            _journal(
                layout,
                pending.run_id,
                "pending",
                "warn",
                f"{pending.release_id} is already active: the requested configuration "
                "is not applied, the install continues",
            )
        return "resume"
    if current != pending.previous_current:
        raise StepFailed(
            _PENDING_STEP,
            f"current = {current}: neither {pending.release_id} nor the previous "
            f"{pending.previous_current} — a human decides",
        )
    if same:
        _refuse_damaged_pending(layout, snap, pending)
        return "resume"
    rollback(layout, pending)
    return "rollback"


def _refuse_damaged_pending(layout: Layout, snap: Snapshot, pending: Pending) -> None:
    """G2: the pending release registered and not `intact` while `current`
    is the previous one -- refused here, before steps 1-3 and the network
    (not at `drive`'s first read). The registry is
    read as `drive` reads it: a fact of the automaton under the lock."""
    rid = pending.release_id
    entry = accept.registry_entry(layout, rid)
    if entry is None or accept.entry_intact(
        layout, rid, entry, admin_ready=admin.admin_ready
    ):
        return
    found = damage_of(
        "pending", rid, pending.run_id, snap.release_id, entry, snap.install
    )
    raise StepFailed(_DAMAGED_STEP, damaged_refusal(layout, found))


def rollback(layout: Layout, pending: Pending) -> None:
    """The route `rollback` of `pending`'s release, then `generation_end`.

    Security order (I7): `policy_problems` of `/opt/df`, `releases`,
    `staging` and `admin` (an absent one judged by its nearest existing
    ancestor, I-1) must be empty before any removal, else
    `StepFailed("trusted-paths")`. The calls are `rollback_calls` (no
    profile, network or account; the cleaner gated on
    `verify_build_user`); `build_uid` is the `df-build` record's in any
    state, or `None` (I5). A `TreeError` or `OSError` of a call becomes
    `StepFailed("rollback", <route>[<step>] …)` (M7).
    """
    problems = [
        p for name in ROLLBACK_PARENTS for p in policy_problems(getattr(layout, name))
    ]
    if problems:
        raise StepFailed(_TRUST_STEP, "; ".join(dict.fromkeys(problems)))
    rid, run_id = pending.release_id, pending.run_id
    account = build_account(layout)
    calls = rollback_calls(layout, rid, layout.journal, run_id)
    journal.generation_begin(layout)
    _journal(layout, run_id, _ROLLBACK_STEP, "start", rid)
    try:
        run_route(
            layout,
            rid,
            _ROLLBACK_STEP,
            calls=_named_calls(calls, layout, rid),
            python_key=None,
            build_uid=None if account is None else account.uid,
        )
    except Exception as exc:  # noqa: BLE001 - journaled, then re-raised
        _journal_failure(layout, run_id, exc)
        raise
    _journal(layout, run_id, _ROLLBACK_STEP, "done", rid)
    journal.generation_end(layout)


def _named_calls(
    calls: Mapping[str, Call], layout: Layout, release_id: str
) -> dict[str, Call]:
    """Each call names its route step on a bare `TreeError`/`OSError` (M7)."""
    steps = _route_steps(_ROLLBACK_STEP)

    def named(key: str, call: Call) -> Call:
        def run(target: str) -> None:
            try:
                call(target)
            except (TreeError, OSError) as exc:
                step = steps.get((key, target), "?")
                parent, name = where(layout, release_id, target)
                raise StepFailed(
                    _ROLLBACK_STEP, f"{step} {key} {parent / name}: {exc}"
                ) from exc

        return run

    return {key: named(key, call) for key, call in calls.items()}


def _route_steps(name: str) -> dict[tuple[str, str], str]:
    """`(call key, target) -> "<route>[<index>]"` over a route and its
    nested routes (every key/target pair of `rollback` is unique)."""
    out: dict[tuple[str, str], str] = {}
    for i, (_guard, call, target) in enumerate(table.ROUTES[name]):
        if is_nested(call):
            out |= _route_steps(call)
        else:
            out[(implementation(call, target), target)] = f"{name}[{i}]"
    return out


# ---------- the run ----------


def run_install(
    layout: Layout,
    requested: InstallConfig,
    snap: Snapshot,
    pending: Pending | None,
    *,
    fail_after: str | None = None,
) -> str:
    """One install under the writer lock (spec 3.3); returns the release id.

    The order is fixed (I6, M5, M6): `recover_pending`; `generation_begin`;
    a new `pending.toml` unless resuming; steps 1-3 (`run_steps`; the
    manifest, the approved CLI and paths, the account); the trusted
    checkouts; `uv_config_refusal`; `retry_quarantine` (a leftover is a
    `warn`); `drive`; `generation_end`. No `git`/`uv`/`tar` runs before
    step 2 succeeds. A `damaged` stop -- `drive`'s own, or an action whose
    post check found the release damaged -- is refused with the I9 text of
    what `current` is now (G4: read here, it may be this run's own
    activation): the release itself -> G1(a)'s, else G2's (R51, v1 limit),
    with the step it stopped on appended.
    """
    decision = recover_pending(layout, snap, requested, pending)
    journal.generation_begin(layout)
    if decision == "resume":
        assert pending is not None
        pend = pending
    else:
        platform = plat.detect_platform()
        rid = release.next_release_id(layout, requested.manifest_sha, platform)
        pend = new_pending(requested, rid, snap.release_id)
        fsutil.write_atomic(layout.pending, dump_pending(pend), PENDING_MODE)
    run = _prepare(layout, pend, fail_after)
    try:
        accept.drive(
            layout,
            run.release_id,
            actions=install_actions(run),
            read=read_for(run),
            journal=run.journal,
            run_id=run.run_id,
        )
    except StepFailed as exc:
        if exc.step == _DAMAGED_STEP or _now_damaged(run):
            text = damaged_refusal(layout, _backstop(layout, snap, pend))
            raise StepFailed(_DAMAGED_STEP, f"{text} (stopped: {exc})") from exc
        raise
    journal.generation_end(layout)
    return pend.release_id


def _prepare(layout: Layout, pend: Pending, fail_after: str | None) -> InstallRun:
    """Steps 1-3, the checkouts, the uv settings and the quarantine: the run."""
    cfg = parse_install(pend.install_text)
    prepared = Prepared()
    run_steps(
        install_steps(layout, cfg, prepared),
        layout.journal,
        run_id=pend.run_id,
        fail_after=fail_after,
    )
    profile = prepared.profile
    account = build_account(layout)
    if profile is None or account is None:
        raise AssertionError("steps 1 and 3 hold the profile and the account")
    refs = fetch_references(layout, profile, git=cfg.approved_cli["git"])
    uv_config_refusal(profile, refs)
    left = plat.retry_quarantine(layout)
    if left:
        _journal(layout, pend.run_id, "quarantine", "warn", ", ".join(left))
    platform = plat.detect_platform()
    rid = pend.release_id
    plan = BuildPlan(
        rid,
        layout.release_dir(rid),
        profile,
        cfg.approved_cli["uv"],
        cfg.approved_cli["git"],
        cfg.approved_cli["tar"],
    )
    return InstallRun(
        layout=layout,
        cfg=cfg,
        pending=pend,
        profile=profile,
        platform=platform,
        plan=plan,
        limits=CopyLimits(),
        refs=refs,
        journal=layout.journal,
        run_id=pend.run_id,
        python_key=build_mod.python_key(profile.python, platform),
        build_uid=account.uid,
    )


def _now_damaged(run: InstallRun) -> bool:
    """Whether the run's release classifies `damaged` now: an action's post
    check stops as the action, not as `damaged` (`accept.drive`). A read
    that fails leaves the original refusal."""
    try:
        return accept.classify(read_for(run)()) == "damaged"
    except (StepFailed, TreeError, OSError):
        return False


def _backstop(layout: Layout, snap: Snapshot, pend: Pending) -> Damage:
    """G4: `current` and the registry read now -- the writer's own changes,
    not the snapshot's values."""
    rid = pend.release_id
    entry = accept.registry_entry(layout, rid)
    if accept.current_is(layout, rid):
        return damage_of("switched", rid, pend.run_id, rid, entry, snap.install)
    return damage_of("pending", rid, pend.run_id, snap.release_id, entry, snap.install)


def _journal(layout: Layout, run_id: str, step: str, event: str, detail: str) -> None:
    journal.journal_event(
        layout.journal, run_id=run_id, step=step, event=event, detail=detail
    )


def _journal_failure(layout: Layout, run_id: str, exc: Exception) -> None:
    step = exc.step if isinstance(exc, StepFailed) else _ROLLBACK_STEP
    try:
        _journal(layout, run_id, step, "failed", f"{type(exc).__name__}: {exc}")
    except Exception as log_exc:  # noqa: BLE001 - the original failure wins
        exc.add_note(f"journal: failed not written: {log_exc}")
