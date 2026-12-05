"""`darkfactory roles setup` (stage 2a, Task 4): steps, order, idempotence."""

from __future__ import annotations

import dataclasses
import os
import pwd
import sqlite3
import stat
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from df import fsutil, journal, libexec, roles, roles_setup, sudoers
from df import platform as plat
from df.config import (
    Account,
    InstallConfig,
    ReleaseEntry,
    dump_accounts,
    load_accounts,
)
from df.journal import StepFailed
from df.paths import Layout
from df.publisher import perimeter
from df.roles import ROLE_USERS
from df.stage2_config import dump_publisher, expected_publisher
from df.state import Snapshot
from tests.df.conftest import FakeLayout

OPERATOR = "alice"
ROLE_UID = {
    "df-exec": 70001,
    "df-review": 70002,
    "df-publisher": 70003,
    "df-precheck": 70004,
}
SHA = "0" * 40


@dataclass
class Calls:
    ensure: int = 0
    installed: list[str] = field(default_factory=list)
    policy: list[str] = field(default_factory=list)
    io_log: int = 0
    policy_result: dict[str, list[str]] = field(default_factory=dict)
    run_as: list[tuple[str, list[str]]] = field(default_factory=list)
    #: The fake OS groups (name -> members) and each `ensure_group` call.
    groups: dict[str, set[str]] = field(default_factory=dict)
    ensured: list[tuple[str, tuple[str, ...]]] = field(default_factory=list)


@dataclass
class Setup:
    fake: FakeLayout
    calls: Calls
    sudoers_file: Path
    snap: Snapshot

    @property
    def lay(self):  # noqa: ANN201
        return self.fake.layout

    def run(self, operator: str = OPERATOR) -> None:
        roles_setup.run(self.lay, operator=operator, snap=self.snap)

    def steps(self) -> list[tuple[str, str]]:
        rows = journal.read_journal(self.lay.journal)
        return [(str(r["step"]), str(r["event"])) for r in rows]


def snapshot(*, openssl: bool = True) -> Snapshot:
    cli = {n: Path(f"/usr/bin/{n}") for n in ("git", "uv", "tar")}
    if openssl:
        cli["openssl"] = Path("/usr/bin/openssl")
    entry = ReleaseEntry("r1", "d", "a", "3.12.13", "allowed", None)
    return Snapshot("r1", entry, InstallConfig("o/r", SHA, "core", cli), None, False, 0)


@pytest.fixture()
def setup(
    fake_layout: FakeLayout, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Setup:
    fake = fake_layout
    fake.make_dirs()
    lay = fake.layout
    lay.libexec.parent.mkdir(parents=True, exist_ok=True)
    for name in ("df-exec", "df-review"):
        lay.role_home(name).mkdir(mode=0o700, parents=True)
    calls = Calls()
    sudoers_file = tmp_path / "sudoers-df"

    def ensure_roles(layout):  # noqa: ANN001, ANN202
        calls.ensure += 1
        accounts = {
            n: Account(n, ROLE_UID[n], ROLE_UID[n], "ready", "2026-10-27T00:00:00Z")
            for n in ROLE_USERS
        }
        fsutil.write_atomic(layout.accounts, dump_accounts(accounts))
        return accounts

    def install(text: str) -> None:
        calls.installed.append(text)
        fsutil.write_atomic(sudoers_file, text, 0o440)

    def policy(name: str, *, layout, operator):  # noqa: ANN001, ANN202
        calls.policy.append(name)
        return calls.policy_result.get(name, [])

    def io_log(_layout):  # noqa: ANN001, ANN202
        calls.io_log += 1
        return []

    monkeypatch.setattr(roles, "ensure_roles", ensure_roles)

    def verify(layout, name):  # noqa: ANN001, ANN202
        known = load_accounts(layout.accounts)
        return [] if name in known else [f"no record of {name}"]

    monkeypatch.setattr(plat, "verify_service_user", verify)

    def ensure_group(_layout: Layout, name: str, members: tuple[str, ...]) -> None:
        calls.ensured.append((name, tuple(members)))
        calls.groups[name] = set(members)

    def group_problems(
        _layout: Layout, name: str, members: tuple[str, ...]
    ) -> list[str]:
        have = calls.groups.get(name)
        if have is None:
            return [f"group {name} is absent"]
        return [] if have == set(members) else [f"group {name}: {sorted(have)}"]

    monkeypatch.setattr(plat, "ensure_group", ensure_group)
    monkeypatch.setattr(plat, "group_problems", group_problems)
    monkeypatch.setattr(plat, "approved_cli_problems", lambda _cli, _plat: [])
    monkeypatch.setattr(plat, "trusted_path_problems", lambda _path: [])
    real_getpwnam = pwd.getpwnam

    def getpwnam(name: str):  # noqa: ANN202
        return real_getpwnam(
            pwd.getpwuid(os.getuid()).pw_name if name == OPERATOR else name
        )

    monkeypatch.setattr(pwd, "getpwnam", getpwnam)
    monkeypatch.setattr(sudoers, "SUDOERS_FILE", sudoers_file)
    monkeypatch.setattr(sudoers, "install", install)
    monkeypatch.setattr(sudoers, "policy_problems", policy)
    monkeypatch.setattr(sudoers, "io_log_problems", io_log)

    def run_as(user: str, argv: list[str], **kw: object) -> plat.RunResult:
        """`perimeter-init` as the role: `create_db` in this process with the
        role's euid (the directory's virtual owner)."""
        calls.run_as.append((user, list(argv)))
        assert kw["network"] is False and kw["cwd"] == Path("/")
        real = os.geteuid
        os.geteuid = lambda: ROLE_UID[user]  # type: ignore[assignment]
        try:
            outcome = perimeter.create_db(fake.layout)
        except perimeter.Unavailable as exc:
            return plat.RunResult(2, b"", exc.reason.encode(), True)
        finally:
            os.geteuid = real  # type: ignore[assignment]
        return plat.RunResult(0, f"perimeter-init: {outcome}\n".encode(), b"", True)

    monkeypatch.setattr(plat, "run_as", run_as)
    return Setup(fake, calls, sudoers_file, snapshot())


def test_steps_order(setup: Setup) -> None:
    setup.run()
    seen = list(dict.fromkeys(step for step, _event in setup.steps()))
    assert seen == [
        "roles",
        "dirs",
        "publisher-config",
        "perimeter-init",
        "libexec",
        "sudoers",
        "verify",
    ]
    assert tuple(seen) == roles_setup.STEP_NAMES
    assert ("verify", "done") in setup.steps()
    assert ("sudoers", "done") in setup.steps()


def test_dirs_owners_and_modes(setup: Setup) -> None:
    setup.run()
    lay = setup.lay
    want = {
        lay.libexec: (0, 0o755),
        lay.runs_dir: (0, 0o755),
        lay.publisher_dir: (ROLE_UID["df-publisher"], 0o700),
        lay.perimeter_dir: (ROLE_UID["df-publisher"], 0o700),
        lay.secrets_dir: (ROLE_UID["df-publisher"], 0o700),
        lay.role_home("df-exec") / "work": (ROLE_UID["df-exec"], 0o700),
        lay.role_home("df-review") / "work": (ROLE_UID["df-review"], 0o700),
    }
    for path, (uid, mode) in want.items():
        st = os.lstat(path)
        assert stat.S_ISDIR(st.st_mode), path
        assert stat.S_IMODE(st.st_mode) == mode, path
        owner = fsutil.owner_uid(st)
        assert owner == (os.getuid() if uid == 0 else uid), path


def test_publisher_config_is_the_expected_table(setup: Setup) -> None:
    setup.run()
    accounts = load_accounts(setup.lay.accounts)
    path = setup.lay.etc / "publisher.toml"
    assert path.read_text(encoding="utf-8") == dump_publisher(
        expected_publisher(accounts)
    )


def test_libexec_and_sudoers_are_installed(setup: Setup) -> None:
    setup.run()
    python = libexec.admin_python_of(setup.lay, setup.snap)
    assert libexec.wrapper_problems(setup.lay, python) == []
    assert setup.calls.installed == [sudoers.render(setup.lay, OPERATOR)]


def test_verify_asks_the_roles_builder_and_operator(setup: Setup) -> None:
    setup.run()
    assert sorted(setup.calls.policy) == sorted(
        [*ROLE_USERS, plat.BUILD_USER, OPERATOR]
    )
    assert setup.calls.io_log == 1


def test_roles_setup_creates_precheck_role(setup: Setup) -> None:
    """Stage 2b: `df-precheck` is a role like the others -- created by
    `ensure_roles`, verified, its wrapper written, its sudo policy asked
    (none of its own) -- and the publisher may run its wrapper."""
    setup.run()
    account = load_accounts(setup.lay.accounts)["df-precheck"]
    assert (account.uid, account.state) == (ROLE_UID["df-precheck"], "ready")
    assert "df-precheck" in setup.calls.policy
    python = libexec.admin_python_of(setup.lay, setup.snap)
    wrapper = setup.lay.libexec / "df-precheck"
    assert wrapper.read_text() == libexec.wrapper_text(
        setup.lay, "libexec/df-precheck", python
    )
    precheck = setup.lay.libexec / "df-precheck"
    rule = f'df-publisher ALL=(df-precheck) NOPASSWD: NOSETENV: {precheck} ""'
    assert rule in setup.calls.installed[0].splitlines()


def test_roles_setup_rerun_on_2a_install(setup: Setup) -> None:
    """A host set up by 2a (three roles, four wrappers, the 2a sudoers
    text): the 2b `roles setup` adds the role, the wrapper and the rule;
    the directories, `publisher.toml` and the perimeter stay untouched."""
    setup.run()
    lay = setup.lay
    accounts = load_accounts(lay.accounts)
    del accounts["df-precheck"]
    fsutil.write_atomic(lay.accounts, dump_accounts(accounts))
    (lay.libexec / "df-precheck").unlink()
    two_a = "".join(
        line
        for line in sudoers.render(lay, OPERATOR).splitlines(keepends=True)
        if "df-precheck" not in line
    )
    setup.sudoers_file.chmod(0o640)
    setup.sudoers_file.write_text(two_a)
    setup.sudoers_file.chmod(0o440)
    publisher = (lay.etc / "publisher.toml").read_bytes()
    before = len(setup.steps())
    setup.run()
    new = [row for row in setup.steps()[before:] if row[1] != "start"]
    assert new == [
        ("roles", "done"),
        ("dirs", "skip"),
        ("publisher-config", "skip"),
        ("perimeter-init", "done"),
        ("libexec", "done"),
        ("sudoers", "done"),
        ("verify", "done"),
    ]
    assert "df-precheck" in load_accounts(lay.accounts)
    assert setup.calls.installed[-1] == sudoers.render(lay, OPERATOR)
    assert setup.sudoers_file.read_text() == sudoers.render(lay, OPERATOR)
    python = libexec.admin_python_of(lay, setup.snap)
    assert libexec.wrapper_problems(lay, python) == []
    assert (lay.etc / "publisher.toml").read_bytes() == publisher
    assert len(setup.calls.run_as) == 2  # the check of the existing database


def test_idempotent(setup: Setup) -> None:
    setup.run()
    setup.fake.events.clear()
    before = len(setup.steps())
    setup.run()
    assert setup.calls.ensure == 1
    assert len(setup.calls.installed) == 1
    new = setup.steps()[before:]
    # verify has nothing to settle but always probes, once; perimeter-init
    # asks the publisher to check (or migrate) the database, once per run
    want = [(name, "skip") for name in roles_setup.STEP_NAMES[:-1]]
    want[3:4] = [("perimeter-init", "start"), ("perimeter-init", "done")]
    assert new == [*want, ("verify", "start"), ("verify", "done")]
    assert len(setup.calls.policy) == 12
    assert not [e for e in setup.fake.events if e[0] in ("created", "chmod")]
    assert len(setup.calls.run_as) == 2


# --- perimeter-init ----------------------------------------------------------


def test_perimeter_init_runs_create_db_as_the_publisher(setup: Setup) -> None:
    setup.run()
    python = libexec.admin_python_of(setup.lay, setup.snap)
    assert setup.calls.run_as == [
        (
            "df-publisher",
            [str(python), "-I", "-B", "-S", str(setup.lay.entry), "publisher",
             "perimeter-init"],
        )
    ]  # fmt: skip
    base = setup.lay.perimeter_dir
    assert sorted(os.listdir(base)) == sorted(
        [perimeter.DB_NAME, perimeter.LOCK, perimeter.MARKER]
    )
    perimeter.open_db(setup.lay).close()
    st = os.lstat(setup.lay.perimeter_created)
    assert stat.S_IMODE(st.st_mode) == roles_setup.CREATED_MODE == 0o644
    assert fsutil.owner_uid(st) == plat.ROOT_UID


def test_perimeter_lost_as_a_whole_directory_is_lost(setup: Setup) -> None:
    """`perimeter/` removed as a whole: `dirs` makes it again, but root's
    `perimeter.created` makes `perimeter-init` refuse; no database."""
    setup.run()
    base = setup.lay.perimeter_dir
    for name in os.listdir(base):
        (base / name).unlink()
    base.rmdir()
    setup.calls.run_as.clear()
    with pytest.raises(StepFailed, match="perimeter database lost") as info:
        setup.run()
    assert info.value.step == "perimeter-init"
    assert setup.calls.run_as == []
    assert os.listdir(base) == []
    with pytest.raises(perimeter.Unavailable, match="lost"):
        perimeter.open_db(setup.lay)


def test_perimeter_created_needs_root_var(setup: Setup) -> None:
    setup.run()
    setup.lay.perimeter_created.unlink()
    os.chmod(setup.lay.var, 0o775)
    try:
        with pytest.raises(StepFailed, match="not a root directory"):
            setup.run()
    finally:
        os.chmod(setup.lay.var, 0o755)
    assert not setup.lay.perimeter_created.exists()


def test_perimeter_init_never_recreates_a_lost_database(setup: Setup) -> None:
    setup.run()
    (setup.lay.perimeter_dir / perimeter.DB_NAME).unlink()
    setup.calls.run_as.clear()
    with pytest.raises(StepFailed, match="perimeter database lost") as info:
        setup.run()
    assert info.value.step == "perimeter-init"
    assert "a human is needed" in str(info.value)
    assert setup.calls.run_as == []
    assert not (setup.lay.perimeter_dir / perimeter.DB_NAME).exists()
    assert ("libexec", "start") not in setup.steps()[-3:]


def _schema_1(lay: Layout, admission: str = "ready") -> None:
    """Replace the database with one as stage 2b left it (schema 1)."""
    path = lay.perimeter_dir / perimeter.DB_NAME
    path.unlink()
    conn = sqlite3.connect(path, isolation_level=None)
    try:
        for sql in perimeter.SCHEMA_V1:
            conn.execute(sql)
        conn.executemany(
            "INSERT INTO meta (key, value) VALUES (?, ?)",
            [("schema", "1"), ("admission", admission)],
        )
    finally:
        conn.close()


def _schema(lay: Layout) -> str:
    conn = sqlite3.connect(lay.perimeter_dir / perimeter.DB_NAME)
    try:
        row = conn.execute("SELECT value FROM meta WHERE key = 'schema'").fetchone()
    finally:
        conn.close()
    return str(row[0])


def test_roles_setup_rerun_with_markers_migrates_v1(setup: Setup) -> None:
    """A 2b host (schema 1, both markers): the rerun's `perimeter-init`
    migrates the database; the next rerun finds it current."""
    setup.run()
    _schema_1(setup.lay)
    with pytest.raises(perimeter.Unavailable, match="schema_migration_required"):
        perimeter.open_db(setup.lay)
    before = len(setup.steps())
    setup.run()
    assert ("perimeter-init", "done") in setup.steps()[before:]
    assert _schema(setup.lay) == "2"
    perimeter.open_db(setup.lay).close()


@pytest.mark.parametrize("case", ["fresh", "v1", "v2", "rerun"])
def test_roles_setup_completes_all_steps_fresh_v1_v2_and_rerun(
    setup: Setup, case: str
) -> None:
    """Every case reaches `libexec`, `sudoers` and `verify`: a fresh host, a
    2b database (v1), a 3a database (v2) and a second rerun."""
    setup.run()
    if case == "v1":
        _schema_1(setup.lay)
    runs = {"fresh": 0, "v1": 1, "v2": 1, "rerun": 2}[case]
    for _ in range(runs):
        setup.run()
    before = 0 if case == "fresh" else -len(roles_setup.STEP_NAMES) - 2
    last = dict(setup.steps()[before:])
    for name in ("perimeter-init", "libexec", "sudoers", "verify"):
        assert last[name] in ("done", "skip"), (name, last)
    assert last["perimeter-init"] == "done"
    assert last["verify"] == "done"
    assert _schema(setup.lay) == "2"
    perimeter.open_db(setup.lay).close()
    assert len(setup.calls.run_as) == runs + 1  # once per run


def test_roles_setup_lost_db_with_markers_refused(setup: Setup) -> None:
    """No database while a marker exists: refused before the publisher is
    asked; no step after `perimeter-init` runs."""
    setup.run()
    (setup.lay.perimeter_dir / perimeter.DB_NAME).unlink()
    setup.calls.run_as.clear()
    before = len(setup.steps())
    with pytest.raises(StepFailed) as info:
        setup.run()
    assert info.value.step == "perimeter-init"
    assert perimeter.LOST_TEXT in str(info.value)
    assert setup.calls.run_as == []
    assert [s for s, _e in setup.steps()[before:]][-1] == "perimeter-init"


def test_roles_setup_unknown_schema_refusal_passed_through(setup: Setup) -> None:
    """A schema the code does not know: the publisher refuses, the database
    is not touched, and `roles setup` names the reason."""
    setup.run()
    path = setup.lay.perimeter_dir / perimeter.DB_NAME
    conn = sqlite3.connect(path, isolation_level=None)
    conn.execute("UPDATE meta SET value = '3' WHERE key = 'schema'")
    conn.close()
    data = path.read_bytes()
    before = len(setup.steps())
    with pytest.raises(StepFailed) as info:
        setup.run()
    assert info.value.step == "perimeter-init"
    assert "integrity" in str(info.value)
    assert path.read_bytes() == data
    assert ("libexec", "start") not in setup.steps()[before:]


def test_perimeter_init_needs_a_known_answer(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exit 0 without `created | migrated | current` is not a success."""

    def odd(_user: str, _argv: list[str], **_kw: object) -> plat.RunResult:
        return plat.RunResult(0, b"perimeter-init: present\n", b"", True)

    monkeypatch.setattr(plat, "run_as", odd)
    with pytest.raises(StepFailed) as info:
        setup.run()
    assert info.value.step == "perimeter-init"


def test_perimeter_init_answer_ok_but_file_missing_names_it(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The publisher answers `current`, yet the marker is missing: the
    postcondition still checks the files, and the refusal names the file
    (the step's `why`)."""
    setup.run()
    marker = setup.lay.perimeter_dir / perimeter.MARKER
    marker.unlink()

    def answers(_user: str, _argv: list[str], **_kw: object) -> plat.RunResult:
        return plat.RunResult(0, b"perimeter-init: current\n", b"", True)

    monkeypatch.setattr(plat, "run_as", answers)
    with pytest.raises(StepFailed) as info:
        setup.run()
    assert info.value.step == "perimeter-init"
    assert "postcondition not met" in str(info.value)
    assert f"{marker}: no file" in str(info.value)


def test_migration_precondition_is_not_a_retry(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The publisher refuses `migration_precondition`: `roles setup` passes
    the text naming the exit and does not add «rerun roles setup» --
    a repeat never helps."""
    text = perimeter.MIGRATION_PRECONDITION_TEXT

    def refuses(_user: str, _argv: list[str], **_kw: object) -> plat.RunResult:
        return plat.RunResult(2, b"", f"darkfactory: {text}\n".encode(), True)

    monkeypatch.setattr(plat, "run_as", refuses)
    with pytest.raises(StepFailed) as info:
        setup.run()
    assert info.value.step == "perimeter-init"
    assert text in str(info.value)
    assert "rerun darkfactory roles setup" not in str(info.value)


def test_perimeter_init_finishes_a_missing_marker(setup: Setup) -> None:
    setup.run()
    (setup.lay.perimeter_dir / perimeter.MARKER).unlink()
    setup.calls.run_as.clear()
    setup.run()
    assert len(setup.calls.run_as) == 1
    assert (setup.lay.perimeter_dir / perimeter.MARKER).exists()


def test_perimeter_init_failure_names_the_retry(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(_user: str, _argv: list[str], **_kw: object) -> plat.RunResult:
        return plat.RunResult(2, b"", b"darkfactory: denied", True)

    monkeypatch.setattr(plat, "run_as", broken)
    with pytest.raises(StepFailed, match="darkfactory: denied") as info:
        setup.run()
    assert info.value.step == "perimeter-init"
    assert str(info.value).endswith("fix and rerun darkfactory roles setup")


def test_sudoers_failure_leaves_no_file_and_skips_verify(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(_text: str) -> None:
        raise StepFailed("sudoers", "visudo refused")

    monkeypatch.setattr(sudoers, "install", refuse)
    with pytest.raises(StepFailed, match="visudo refused"):
        setup.run()
    assert not setup.sudoers_file.exists()
    assert setup.calls.policy == [] and setup.calls.io_log == 0
    assert ("verify", "start") not in setup.steps()
    assert ("sudoers", "failed") in setup.steps()


def test_verify_failure_is_a_refusal_naming_the_problem(setup: Setup) -> None:
    setup.calls.policy_result["df-exec"] = ["sudo -l -U df-exec: extra rule"]
    with pytest.raises(StepFailed, match="extra rule") as info:
        setup.run()
    assert info.value.step == "verify"
    assert str(info.value).endswith("fix and rerun darkfactory roles setup")
    assert len(setup.calls.policy) == 6  # one probe, not three


def test_stale_wrapper_is_rewritten(setup: Setup) -> None:
    setup.run()
    stale = setup.lay.opt / "libexec" / "df-launch"
    stale.write_text("#!/bin/sh\nexit 0\n")
    setup.run()
    python = libexec.admin_python_of(setup.lay, setup.snap)
    assert libexec.wrapper_problems(setup.lay, python) == []


def test_requires_openssl(setup: Setup) -> None:
    setup.snap = snapshot(openssl=False)
    with pytest.raises(StepFailed, match="openssl") as info:
        setup.run()
    assert info.value.step == "openssl"
    assert setup.calls.ensure == 0 and not setup.lay.journal.exists()


def test_untrusted_openssl_is_refused(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(plat, "approved_cli_problems", lambda _c, _p: ["bad openssl"])
    with pytest.raises(StepFailed, match="bad openssl"):
        setup.run()
    assert setup.calls.ensure == 0


@pytest.mark.parametrize(
    "operator", [*ROLE_USERS, "root", "df-build", "", "Bad Name", "ALL"]
)
def test_operator_refusals_change_nothing(setup: Setup, operator: str) -> None:
    with pytest.raises(StepFailed) as info:
        setup.run(operator)
    assert info.value.step == "operator"
    assert setup.calls.ensure == 0 and not setup.lay.journal.exists()


def test_no_active_release_is_refused(setup: Setup) -> None:
    setup.snap = Snapshot(None, None, setup.snap.install, None, False, 0)
    with pytest.raises(StepFailed, match="no active release") as info:
        setup.run()
    assert info.value.step == "release"
    assert setup.calls.ensure == 0


def test_roles_are_created_only_through_ensure_roles(setup: Setup) -> None:
    """Task 1 carry (M4): roles are created one after another under the
    lock, only via `ensure_roles` (`_free_id` reads the records, which a
    parallel creation would not see yet)."""
    setup.run()
    assert setup.calls.ensure == 1


# --- fail-closed and crash-recovery branches of `dirs` (review I2) -------------


def refused_dirs(setup: Setup) -> str:
    with pytest.raises(StepFailed) as info:
        setup.run()
    assert info.value.step == "dirs"
    return str(info.value)


def test_wrong_mode_dir_refused_with_the_way_out(setup: Setup) -> None:
    setup.lay.publisher_dir.mkdir(mode=0o755)
    os.chmod(setup.lay.publisher_dir, 0o755)
    text = refused_dirs(setup)
    assert "0755" in text and "expected 0700" in text
    assert f"chmod 0700 {setup.lay.publisher_dir}" in text
    assert not [e for e in setup.fake.events if e[0] == "fchown"]


def test_foreign_owner_dir_refused(setup: Setup) -> None:
    setup.lay.secrets_dir.mkdir(mode=0o700)
    setup.fake.set_owner(setup.lay.secrets_dir, 4242)
    assert "owner uid 4242" in refused_dirs(setup)


@pytest.mark.parametrize("kind", ["file", "symlink"])
def test_non_directory_refused(setup: Setup, kind: str) -> None:
    path = setup.lay.runs_dir
    if kind == "file":
        path.write_text("x")
    else:
        path.symlink_to(setup.lay.var)
    assert "not a directory" in refused_dirs(setup)


def test_crash_between_mkdir_and_fchown_is_finished(setup: Setup) -> None:
    work = setup.lay.role_home("df-exec") / "work"
    work.mkdir(mode=0o700)  # born, not yet handed over
    setup.run()
    assert fsutil.owner_uid(os.lstat(work)) == ROLE_UID["df-exec"]


def test_non_empty_unowned_role_dir_refused(setup: Setup) -> None:
    work = setup.lay.role_home("df-exec") / "work"
    work.mkdir(mode=0o700)
    (work / "stray").write_text("x")
    assert "owner uid" in refused_dirs(setup)
    assert fsutil.owner_uid(os.lstat(work)) == os.getuid()


def test_inherited_setgid_is_repaired(setup: Setup) -> None:
    setup.lay.libexec.mkdir(mode=0o755)
    os.chmod(setup.lay.libexec, 0o2755)
    setup.run()
    assert stat.S_IMODE(os.lstat(setup.lay.libexec).st_mode) == 0o755


def test_role_dir_repair_needs_it_empty(setup: Setup) -> None:
    """m3: a root-owned narrower role dir with content is not handed over."""
    pub = setup.lay.publisher_dir
    pub.mkdir(mode=0o700)
    (pub / "root-file").write_text("x")
    os.chmod(pub, 0o500)
    assert "mode 0500" in refused_dirs(setup)
    assert fsutil.owner_uid(os.lstat(pub)) == os.getuid()


def test_role_dir_repair_when_empty(setup: Setup) -> None:
    pub = setup.lay.publisher_dir
    pub.mkdir(mode=0o700)
    os.chmod(pub, 0o500)
    setup.run()
    st = os.lstat(pub)
    assert stat.S_IMODE(st.st_mode) == 0o700
    assert fsutil.owner_uid(st) == ROLE_UID["df-publisher"]


def test_sudoers_file_with_wrong_mode_is_reinstalled(setup: Setup) -> None:
    setup.run()
    os.chmod(setup.sudoers_file, 0o640)
    setup.run()
    assert len(setup.calls.installed) == 2
    assert stat.S_IMODE(os.lstat(setup.sudoers_file).st_mode) == 0o440


def test_operator_account_must_exist(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing(name: str):  # noqa: ANN202
        raise KeyError(name)

    monkeypatch.setattr(pwd, "getpwnam", missing)
    with pytest.raises(StepFailed, match="no account") as info:
        setup.run()
    assert info.value.step == "operator"
    assert setup.calls.ensure == 0 and not setup.lay.journal.exists()


# --- PR #641: the /etc/df write is bracketed ----------------------------------


def test_publisher_write_is_inside_a_generation_bracket(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = fsutil.write_atomic
    seen: list[int] = []

    def write_atomic(path: Path, text: str, mode: int = 0o644) -> None:
        if path.name == "publisher.toml":
            seen.append(journal.read_generation(setup.lay))
        real(path, text, mode)

    monkeypatch.setattr(fsutil, "write_atomic", write_atomic)
    before = journal.read_generation(setup.lay)
    setup.run()
    assert seen == [before + 1]
    assert journal.read_generation(setup.lay) == before + 2


def test_refused_publisher_write_closes_the_bracket(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = fsutil.write_atomic

    def write_atomic(path: Path, text: str, mode: int = 0o644) -> None:
        if path.name == "publisher.toml":
            raise OSError("disk full")
        real(path, text, mode)

    monkeypatch.setattr(fsutil, "write_atomic", write_atomic)
    with pytest.raises(StepFailed, match="disk full"):
        setup.run()
    assert journal.read_generation(setup.lay) % 2 == 0


# --- PR #643: a stale odd generation is closed even with nothing to change ----


def test_rerun_with_nothing_to_change_closes_a_stale_odd_generation(
    setup: Setup,
) -> None:
    """A writer killed inside its bracket left the generation odd; a re-run
    of `roles setup` that changes nothing still closes it (M9, a `warn`)."""
    setup.run()
    journal.generation_begin(setup.lay)
    gen = journal.read_generation(setup.lay)
    setup.snap = dataclasses.replace(setup.snap, generation=gen)
    setup.run()
    assert journal.read_generation(setup.lay) == gen + 1
    assert len(setup.calls.installed) == 1  # nothing else was written
    assert ("generation", "warn") in setup.steps()


def test_odd_generation_close_waits_for_the_preconditions(setup: Setup) -> None:
    """A refused `roles setup` changes nothing, the odd generation included."""
    journal.generation_begin(setup.lay)
    gen = journal.read_generation(setup.lay)
    setup.snap = dataclasses.replace(snapshot(openssl=False), generation=gen)
    with pytest.raises(StepFailed):
        setup.run()
    assert journal.read_generation(setup.lay) == gen


# --- stage 3a: the group `df-history` (spec 4.1 rev 11) ---------------------------

HISTORY = {"df-publisher", "df-precheck", OPERATOR}


def test_roles_setup_rerun_on_2b_creates_history_group(setup: Setup) -> None:
    """A 2b host (roles, wrappers and sudoers in place, no `df-history`): a
    repeat of `roles setup` creates the group with exactly its members in
    step `roles` and changes nothing else; a further repeat is a no-op."""
    setup.run()
    assert setup.calls.groups == {roles.HISTORY_GROUP: HISTORY}
    del setup.calls.groups[roles.HISTORY_GROUP]  # as a 2b release left it
    installed = list(setup.calls.installed)
    before = len(setup.steps())
    setup.run()
    second = setup.steps()[before:]
    assert ("roles", "done") in second
    assert setup.calls.groups == {roles.HISTORY_GROUP: HISTORY}
    assert setup.calls.ensured[-1] == (
        roles.HISTORY_GROUP,
        ("df-publisher", "df-precheck", OPERATOR),
    )
    assert setup.calls.installed == installed  # sudoers untouched
    ensured = len(setup.calls.ensured)
    setup.run()
    assert len(setup.calls.ensured) == ensured
    assert ("roles", "skip") in setup.steps()


@dataclass
class FakeGroups:
    """`grp`/`pwd` of a host with groups as given; commands are recorded and
    applied to the fake records (`dscl -read`/`getent` read them back)."""

    groups: dict[str, tuple[int, list[str]]]
    primary: dict[str, int] = field(default_factory=dict)
    commands: list[list[str]] = field(default_factory=list)


@pytest.fixture()
def fake_groups(monkeypatch: pytest.MonkeyPatch) -> FakeGroups:
    import grp as grp_module

    fake = FakeGroups({"staff": (20, [])})

    def getgrnam(name: str) -> object:
        if name not in fake.groups:
            raise KeyError(name)
        gid, members = fake.groups[name]
        return grp_module.struct_group((name, "*", gid, list(members)))

    def getgrall() -> list[object]:
        return [getgrnam(n) for n in fake.groups]

    def getpwall() -> list[object]:
        return [
            pwd.struct_passwd((n, "*", 9000 + i, gid, "", "/", "/bin/false"))
            for i, (n, gid) in enumerate(fake.primary.items())
        ]

    def run_command(argv: list[str], **_kw: object) -> plat.RunResult:
        fake.commands.append(list(argv))
        if argv[:4] == ["/usr/bin/dscl", "-plist", ".", "-read"]:
            name = argv[4].removeprefix("/Groups/")
            if name not in fake.groups:
                return plat.RunResult(56, b"eDSRecordNotFound", b"", True)
            return plat.RunResult(0, b"", b"", True)
        if argv[:2] == ["/usr/bin/getent", "group"]:
            found = argv[2] in fake.groups
            return plat.RunResult(0 if found else 2, b"", b"", True)
        if argv[:3] == ["/usr/bin/dscl", ".", "-create"] and len(argv) > 5:
            name = argv[3].removeprefix("/Groups/")
            gid, members = fake.groups.get(name, (0, []))
            if argv[4] == "PrimaryGroupID":
                fake.groups[name] = (int(argv[5]), members)
            if argv[4] == "GroupMembership":
                fake.groups[name] = (gid, list(argv[5:]))
        if argv[0] == "/usr/sbin/groupadd":
            fake.groups[argv[-1]] = (int(argv[3]), [])
        if argv[0] == "/usr/bin/gpasswd":
            gid, _members = fake.groups[argv[-1]]
            fake.groups[argv[-1]] = (gid, argv[2].split(","))
        return plat.RunResult(0, b"", b"", True)

    monkeypatch.setattr(plat.grp, "getgrnam", getgrnam)
    monkeypatch.setattr(plat.grp, "getgrall", getgrall)
    monkeypatch.setattr(plat.pwd, "getpwall", getpwall)
    monkeypatch.setattr(plat, "run_command", run_command)
    monkeypatch.setattr(plat, "_free_id", lambda _p, _n, _l: 400)
    return fake


MEMBERS = ("df-publisher", "df-precheck", OPERATOR)
CREATE_LINUX = [
    ["/usr/sbin/groupadd", "--system", "--gid", "400", roles.HISTORY_GROUP],
    ["/usr/bin/gpasswd", "-M", "df-publisher,df-precheck,alice", roles.HISTORY_GROUP],
]


def _mutations(fake: FakeGroups) -> list[list[str]]:
    return [c for c in fake.commands if "-read" not in c and "getent" not in c[0]]


@pytest.mark.parametrize("platform", ["macos-arm64", "linux-x86_64"])
def test_roles_setup_history_group_exact(
    fake_layout: FakeLayout,
    fake_groups: FakeGroups,
    monkeypatch: pytest.MonkeyPatch,
    platform: str,
) -> None:
    """The intent (`groups.toml`, `creating`) is written before the first
    OS command; then the group, its exact members and `ready`. A repeat runs
    only the member list (no creation) and adopts only our own group."""
    from df.config import load_groups

    monkeypatch.setattr(plat, "detect_platform", lambda: platform)
    lay = fake_layout.layout
    lay.install_dir.mkdir(parents=True)
    seen: list[str | None] = []
    real = plat.run_command

    def spy(argv: list[str], **kw: object) -> plat.RunResult:
        if "-read" not in argv and "getent" not in argv[0]:
            record = load_groups(lay.groups).get(roles.HISTORY_GROUP)
            seen.append(None if record is None else record.state)
        return real(argv, **kw)

    monkeypatch.setattr(plat, "run_command", spy)
    name = roles.HISTORY_GROUP
    assert plat.group_problems(lay, name, MEMBERS) == [
        f"group {name}: no entry in groups.toml"
    ]
    plat.ensure_group(lay, name, MEMBERS)
    assert seen and set(seen) == {"creating"}  # the intent came first
    record = load_groups(lay.groups)[name]
    assert (record.gid, record.state) == (400, "ready")
    assert plat.group_problems(lay, name, MEMBERS) == []
    if platform == "linux-x86_64":
        assert _mutations(fake_groups) == CREATE_LINUX
    fake_groups.commands.clear()
    fake_groups.groups[name] = (400, ["mallory"])
    assert plat.group_problems(lay, name, MEMBERS) == [
        f"group {name}: extra members ['mallory']",
        f"group {name}: missing members ['alice', 'df-precheck', 'df-publisher']",
    ]
    plat.ensure_group(lay, name, MEMBERS)  # our own group: the members only
    assert len(_mutations(fake_groups)) == 1
    assert plat.group_problems(lay, name, MEMBERS) == []


def test_history_group_not_ours_refused(
    fake_layout: FakeLayout, fake_groups: FakeGroups, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A `df-history` df has no intent for is refused before any command and
    nothing is recorded; a recorded gid another group has is refused too."""
    from df.config import load_groups

    monkeypatch.setattr(plat, "detect_platform", lambda: "linux-x86_64")
    lay = fake_layout.layout
    lay.install_dir.mkdir(parents=True)
    name = roles.HISTORY_GROUP
    fake_groups.groups[name] = (401, list(MEMBERS))
    with pytest.raises(StepFailed, match="was not created by darkfactory: remove it"):
        plat.ensure_group(lay, name, MEMBERS)
    assert _mutations(fake_groups) == [] and load_groups(lay.groups) == {}
    assert plat.group_problems(lay, name, MEMBERS) == [
        f"group {name}: no entry in groups.toml"
    ]
    del fake_groups.groups[name]
    plat.ensure_group(lay, name, MEMBERS)
    fake_groups.groups[name] = (401, list(MEMBERS))  # replaced behind our back
    with pytest.raises(StepFailed, match="gid 401, intended 400"):
        plat.ensure_group(lay, name, MEMBERS)
    fake_groups.groups[name] = (400, list(MEMBERS))
    fake_groups.groups["other"] = (400, [])
    assert any("is not its own" in p for p in plat.group_problems(lay, name, MEMBERS))
    fake_groups.primary["eve"] = 400
    assert "extra members ['eve']" in "; ".join(plat.group_problems(lay, name, MEMBERS))


def test_history_group_resumes_own_intent(
    fake_layout: FakeLayout, fake_groups: FakeGroups, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A crash after the intent (and maybe after `groupadd`): the repeat
    completes our own partial group with the recorded gid."""
    from df.config import GroupRecord, dump_groups, load_groups

    monkeypatch.setattr(plat, "detect_platform", lambda: "linux-x86_64")
    lay = fake_layout.layout
    lay.install_dir.mkdir(parents=True)
    name = roles.HISTORY_GROUP
    intent = GroupRecord(name, 400, "creating", "2026-11-06T00:00:00+00:00")
    lay.groups.write_text(dump_groups({name: intent}))
    fake_groups.groups[name] = (400, [])  # groupadd ran, gpasswd did not
    plat.ensure_group(lay, name, MEMBERS)
    assert _mutations(fake_groups) == CREATE_LINUX[1:]
    assert load_groups(lay.groups)[name].state == "ready"


def test_history_group_argv_per_platform() -> None:
    """macOS: `dscl -create` of the record, its GID and the whole
    `GroupMembership`; Linux: `groupadd --system --gid`, `gpasswd -M`."""
    name = roles.HISTORY_GROUP
    path = f"/Groups/{name}"
    assert plat.group_argv("macos-arm64", name, MEMBERS, gid=401) == [
        ["/usr/bin/dscl", ".", "-create", path],
        ["/usr/bin/dscl", ".", "-create", path, "PrimaryGroupID", "401"],
        ["/usr/bin/dscl", ".", "-create", path, "GroupMembership", *MEMBERS],
    ]
    assert plat.group_argv("linux-x86_64", name, MEMBERS, gid=None) == [
        ["/usr/bin/gpasswd", "-M", ",".join(MEMBERS), name],
    ]
    assert roles.history_members(OPERATOR) == MEMBERS
    assert "df-exec" not in MEMBERS and "df-review" not in MEMBERS


def test_groups_record_round_trip(tmp_path: Path) -> None:
    from df.config import ConfigError, GroupRecord, dump_groups, load_groups

    rec = GroupRecord("df-history", 400, "ready", "t")
    path = tmp_path / "groups.toml"
    path.write_text(dump_groups({"df-history": rec}))
    assert load_groups(path) == {"df-history": rec}
    assert load_groups(tmp_path / "absent.toml") == {}
    path.write_text(dump_groups({"df-history": rec}).replace("400", "true"))
    with pytest.raises(ConfigError):
        load_groups(path)


def test_roles_setup_prints_next_login_note() -> None:
    note = roles_setup.next_login_note(OPERATOR)
    assert OPERATOR in note and "a new login" in note and roles.HISTORY_GROUP in note
