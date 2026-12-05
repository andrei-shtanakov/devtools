"""The world of the stage-2a root acceptance (Task 14; spec 4.5 without merge).

Runs only as root in the disposable CI runners (the root gate of
`tests/df/conftest.py` skips it elsewhere). One world per module, in the
production layout `/` (R14-8: the release's own code, `launch_release`, has
no other root, so a `<R>` world cannot run a role's operation):

1. the approved uv copied to the README's `UV_DIR`, then one committed
   `bootstrap init` (in process, as stage 1's `installed_world`) of the
   fixture repo, which holds `FIXTURE_FROM_CHECKOUT` of this checkout
   (R14-3: defined here once, Task 15 imports it) and pins this checkout's
   real `site/` sources (`real_site_pins`, 2b Task 10): the install fetches
   the PyYAML sdist and the steward commit over the network, as the live
   stand's does, so `df-precheck` runs the real pure yaml and steward;
2. as the operator `runner` through its own `sudo`: `darkfactory cli set
   openssl`, `darkfactory roles setup --operator runner`;
3. root writes the fixture `products.toml` (product 1, App 1) and points
   `publisher.toml`'s `api_base` at the local fake GitHub
   (`tests/df/fake_github.py`, r2 N6: a root key, noted in the evidence);
4. `sudo darkfactory setup-agent app-key` / `machine-token` (R14-4): the
   real chain, checked by the publisher's `self-check` and `df-exec`'s
   `check-github` against the fake;
5. `models set` of every role, a fixture registry entry of a revoked
   release and fixture run records in `runs/` (r1 N11: marked
   `"fixture": true` in the evidence).

Nothing of it may exist before (`require_clean_host`). The teardown deletes
the roles, `/etc/sudoers.d/df` (and the I/O-log file of the tests), the
operator's `gh` fixture if this world made it, `df-build`, `/opt/df`,
`/etc/df`, `/var/lib/df`, `UV_DIR`, the homes and the command's link, then
checks that nothing is left. A failure of the world, of a launch or of an
observer is `pytest.fail("infrastructure: …")`, never a PASS or a skip.

Processes "of a role" are started by direct drop (`as_user`: `setgid`,
`setgroups`, `setuid` in the child, no `sudo` around them), so the `sudo`
each of them runs is the role's own and nothing else's: an outer `sudo`
session would hold a copy of the role's output in its I/O log. The
operator's processes go through `sudo -n -u runner` (its groups as the
host made them), except where root itself must not touch the caller's
state: the caller's working directory and descriptors (direct drop too).
"""

from __future__ import annotations

import grp
import gzip
import http.server
import json
import os
import pwd
import re
import shutil
import socket
import ssl
import stat
import subprocess
import sys
import tempfile
import threading
import uuid
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import pytest

from df import cli, fsutil, journal, models, perimeter_client, roles, run_start, sudoers
from df import platform as plat
from df.admin_tree import SitePins, locked_pins
from df.config import (
    ConfigError,
    ReleaseEntry,
    dump_releases,
    load_accounts,
    parse_releases,
)
from df.lockset import UV_PINNED_VERSION
from df.paths import Layout
from df.publisher import request
from df.publisher.request import BadResponse, Response
from df.stage2_config import (
    Product,
    RunRecord,
    dump_products,
    dump_publisher,
    parse_publisher,
)
from tests.df.conftest import stage1_out
from tests.df.fake_github import (
    FakeGitHub,
    Installation,
    Repo,
    Scenario,
    serve_fake_github,
)
from tests.df.root_world import (
    ADMIN_TREE_PATHS,
    REPO_ROOT,
    FixtureRepo,
    InstalledWorld,
    RootWorld,
    assert_committed,
    current_id,
    infra,
    remove_group,
    remove_service_user,
    run,
    write_evidence,
)

#: What the fixture repo carries from this checkout (R14-3, plan Task 15):
#: the admin tree's sources -- `df/`, the precheck closure and its contracts,
#: among them the approval-branch patterns `merge` routing reads (2b Task 5).
FIXTURE_FROM_CHECKOUT = ADMIN_TREE_PATHS


def real_site_pins() -> SitePins:
    """The `site/` pins of this checkout's `uv.lock` (2b Task 10): the
    fixture repo's lock carries them, so the install fetches the real
    sources."""
    return locked_pins((REPO_ROOT / "uv.lock").read_bytes())


OPERATOR = "runner"
PRODUCT_ID = 1
APP_ID = 1
INSTALLATION_ID = 11
FULL_NAME = "df-fixture/product"
MACHINE_USER = "df-fixture-machine"
#: A fixture string of the machine user's token form; not a credential.
MACHINE_TOKEN_TEXT = "ghp_dfFixtureTokenNotASecret0000"
APP_SLUG = "df-fixture-app"
REVOKED_ID = "fixture-revoked"
REVOKED_REASON = "fixture: Task 14"
ROOT_ID = perimeter_client.RootId("github.com", PRODUCT_ID, "main")
TRUST_VIEW = perimeter_client.TrustView("0" * 40, 0)
SUDO = "/usr/bin/sudo"
OPENSSL = Path("/usr/bin/openssl")
PUBLISHER = "df-publisher"
#: The environment of every process this module starts: `LC_ALL=C` for
#: sudo's diagnostics (r4 N4).
BASE_ENV: Mapping[str, str] = {
    "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
    "LANG": "C",
    "LC_ALL": "C",
}
#: Host labels of the committed diagnostics (as `fixtures/sudo-l/`).
HOST = "mac-mini" if plat.detect_platform() == "macos-arm64" else "ubuntu-ci"
OS_DIR = "macos" if plat.detect_platform() == "macos-arm64" else "linux"
#: The world is the production layout (R14-8): the release's own code
#: (`launch_release`) knows no other root.
PRODUCTION = Layout(Path("/"))
#: README "Approved CLIs": where the approved uv lives.
UV_DIR = Path("/usr/local/libexec/darkfactory/bin")
#: Accounts the world creates (absent before it, removed after it).
ACCOUNTS = (plat.BUILD_USER, *roles.ROLE_USERS)
#: The second `sudoers.d` file of the I/O-log rows; sorts after `df`.
IOLOG_FILE = sudoers.SUDOERS_FILE.with_name("zz-df-acc-iolog")
TIMEOUT = 300

SudoDiag = Literal["not-allowed", "preserve-env", "password-required"]
#: sudo's refusals by mechanism, at `LC_ALL=C` (r4 N4). Password first: a
#: refusal that asks for a password is never read as a denial by itself; it
#: counts as "no rule" only under R14-10a's conditions (`sudo_refused` of
#: the acceptance), else it is a wrong setup.
_DIAG: tuple[tuple[SudoDiag, re.Pattern[str]], ...] = (
    (
        "password-required",
        re.compile(r"a password is required|a terminal is required"),
    ),
    ("preserve-env", re.compile(r"not allowed to preserve the environment")),
    ("not-allowed", re.compile(r"is not allowed to execute|not allowed to run")),
)


def classify_sudo(returncode: int, stderr: str) -> SudoDiag | None:
    """The mechanism of a refusal of `sudo` (exit 1); `None`: not one of
    the known diagnostics."""
    if returncode != 1:
        return None
    return next((kind for kind, rx in _DIAG if rx.search(stderr)), None)


class UnjudgedGrant(Exception):
    """A grant of a form `grants_cover` does not judge exactly."""


#: A RunAs `grants_cover` understands: one plain user name, or `ALL`.
_RUNAS = re.compile(r"ALL|[a-z_][a-z0-9_.-]*", re.ASCII)
#: Command forms it does not judge: wildcards, a directory, a digest, `!`.
_UNJUDGED_COMMAND = re.compile(r"[*?\[\]]|/$|^sha\d+:|^!", re.ASCII)


def grants_cover(
    grants: Iterable[sudoers.Grant], runas: str, wrapper: str, command: str
) -> bool:
    """Whether a grant lets the role run `command` as `runas`: RunAs `runas`
    or `ALL`, command `ALL`, the bare `wrapper` (any arguments) or exactly
    `command`. Fail closed (R14-14 M1): any grant of a form not judged
    exactly here -- a RunAs list, `%group`, `#uid`, a wildcard, a directory,
    a digest prefix, a negation -- is `UnjudgedGrant`, never «no rule»."""
    found = False
    for grant in grants:
        if not _RUNAS.fullmatch(grant.runas) or _UNJUDGED_COMMAND.search(grant.command):
            raise UnjudgedGrant(str(grant))
        if grant.runas in (runas, "ALL") and grant.command in (
            "ALL",
            wrapper,
            command,
        ):
            found = True
    return found


def fixture_form(text: str, root: Path, hostnames: Sequence[str]) -> str:
    """A captured diagnostic as committed: `<R>` paths as production ones,
    the runner's host name as `HOST`."""
    text = text.replace(f"{root}/", "/")
    for name in sorted({n for n in hostnames if n}, key=len, reverse=True):
        text = text.replace(name, HOST)
    return text


def host_names() -> list[str]:
    """The names sudo may print for this host (full and short)."""
    full = socket.gethostname()
    return [full, full.split(".")[0]]


# ---------- processes ----------


def as_user(
    name: str,
    argv: Sequence[str],
    *,
    stdin: bytes = b"",
    env: Mapping[str, str] | None = None,
    cwd: Path = Path("/"),
    exact_env: bool = False,
) -> subprocess.CompletedProcess[bytes]:
    """`argv` as `name` by direct drop (its own group only): the process is
    the account, and no `sudo` session wraps it. `env` is added to
    `BASE_ENV` and the account's `HOME`, or with `exact_env` is the whole
    environment."""
    pw = pwd.getpwnam(name)
    base = {} if exact_env else {**BASE_ENV, "HOME": pw.pw_dir}
    return _run(
        argv,
        stdin=stdin,
        env={**base, **(env or {})},
        cwd=cwd,
        user=pw.pw_uid,
        group=pw.pw_gid,
    )


def as_operator(
    argv: Sequence[str], *, stdin: bytes = b"", cwd: Path = Path("/")
) -> subprocess.CompletedProcess[bytes]:
    """`argv` as the operator through `sudo -n -u runner` (its groups), with
    `BASE_ENV` and its own `HOME`."""
    home = pwd.getpwnam(OPERATOR).pw_dir
    env = [f"{k}={v}" for k, v in {**BASE_ENV, "HOME": home}.items()]
    full = [SUDO, "-n", "-u", OPERATOR, "/usr/bin/env", "-i", *env, *argv]
    return _run(full, stdin=stdin, env=BASE_ENV, cwd=cwd)


def _run(
    argv: Sequence[str],
    *,
    stdin: bytes,
    env: Mapping[str, str],
    cwd: Path,
    user: int | None = None,
    group: int | None = None,
) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(
            list(argv),
            input=stdin,
            capture_output=True,
            env=dict(env),
            cwd=cwd,
            user=user,
            group=group,
            extra_groups=None if group is None else [group],
            timeout=TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        infra(f"{' '.join(argv)[:200]}: {type(exc).__name__}: {exc}")
        raise


def shown(done: subprocess.CompletedProcess[bytes]) -> str:
    """Exit code, stdout and stderr of a run, for a message."""
    out = done.stdout.decode("utf-8", "replace").strip()[-800:]
    err = done.stderr.decode("utf-8", "replace").strip()[-800:]
    return f"code {done.returncode}; stdout {out!r}; stderr {err!r}"


def response_of(done: subprocess.CompletedProcess[bytes]) -> Response:
    """The publisher's one response line; anything else fails the test."""
    lines = done.stdout.decode("utf-8", "replace").splitlines()
    if len(lines) != 1:
        pytest.fail(f"no response of the publisher: {shown(done)}")
    try:
        return request.parse_response(lines[0])
    except BadResponse as exc:
        pytest.fail(f"response of the publisher not parsed: {exc}; {shown(done)}")
        raise


# ---------- sudo refusals (Task 14 rows, Task 15 row 7) ----------


#: R14-10: the mechanism of «a password is required» that counts as a
#: refusal (every condition of `sudo_refused` holds).
NO_RULE = "sudo: no rule (password prompt under -n)"


def sudo_refused(
    rw: RolesWorld,
    case: str,
    role: str,
    op: str,
    data: bytes,
    want: SudoDiag,
    *,
    flags: tuple[str, ...] = (),
    extra: tuple[str, ...] = (),
) -> str:
    """`role` runs `sudo [flags] -n -u df-publisher df-publish <op> [extra]`
    and sudo itself refuses it, by mechanism `want`; the publisher never
    runs (its journal has no new line). The capture goes to
    `sudo-diag/<os>/<case>.{txt,rc}` (R14-2). For `not-allowed`, R14-10:
    «a password is required» (`password-required`) counts as the refusal
    `NO_RULE` only with exit 1, empty stdout and sudo's own policy for the
    role granting no rule for the same command while granting its control
    (`no_rule`); any other «password required» is a wrong setup. The mechanism found
    is returned and kept in `sudo-diag/<os>/<case>.mechanism`."""
    before = len(rw.journal_lines())
    done = rw.publish(role, op, data, flags=flags, extra=extra)
    text = done.stderr.decode("utf-8", "replace")
    out = stage1_out()
    form = fixture_form(text, rw.layout.root, host_names())
    write_evidence(out, f"sudo-diag/{OS_DIR}/{case}.txt", form)
    write_evidence(out, f"sudo-diag/{OS_DIR}/{case}.rc", f"{done.returncode}\n")
    kind = classify_sudo(done.returncode, text)
    if kind is None:
        infra(f"unrecognized sudo diagnostic ({case}): {shown(done)}")
    assert done.stdout == b"", shown(done)
    assert len(rw.journal_lines()) == before, "the publisher was run"
    mechanism = str(kind)
    if kind == "password-required":
        if want != "not-allowed" or not no_rule(rw, role, [op, *extra]):
            pytest.fail(
                f"wrong setup: sudo requires a password ({case}): {shown(done)}"
            )
        mechanism = NO_RULE
    else:
        assert kind == want, shown(done)
    write_evidence(out, f"sudo-diag/{OS_DIR}/{case}.mechanism", mechanism + "\n")
    return mechanism


#: R14-10a: why the command form is evidence only on macOS.
MACOS_COMMAND_FORM = (
    "not judged: sudo 1.9.13 (macOS) answers with code 1 for a permitted "
    "command too (CI run 40876804216)"
)


def no_rule(rw: RolesWorld, role: str, words: list[str]) -> bool:
    """sudo's own policy for `role` (`sudo -n -l -U <role>`, parsed by
    `sudoers.read_listing`) grants no rule as `df-publisher` that covers
    `df-publish <words>`, while it grants the role's `perimeter-status` (the
    control). The command form `sudo -n -l -U <role> -u df-publisher <cmd>`
    of R14-10 is recorded as evidence only: on macOS it exits 1 even for a
    permitted command (CI run 40876804216, also as the role itself)."""
    publish = rw.wrapper("df-publish")
    try:
        listing = sudoers.read_listing(role)
    except sudoers.ListingError as exc:
        infra(f"sudo -l -U {role}: {exc}")
        raise
    grants = listing.grants | listing.carried

    def covered(command: str) -> bool:
        try:
            return grants_cover(grants, PUBLISHER, publish, command)
        except UnjudgedGrant as exc:
            infra(f"not judged: sudo -l -U {role}: {exc}")
            raise

    control, asked = f"{publish} perimeter-status", " ".join([publish, *words])
    seen: dict[str, object] = {
        "grants": sorted(str(g) for g in grants),
        "control": [control, covered(control)],
        "asked": [asked, covered(asked)],
    }
    codes: dict[str, int] = {}
    for name, args in (("control", ["perimeter-status"]), ("asked", words)):
        argv = [SUDO, "-n", "-l", "-U", role, "-u", PUBLISHER, publish, *args]
        result = plat.run_command(argv, env=BASE_ENV)
        codes[name] = result.returncode
        seen[f"command form {name}"] = [" ".join(argv), result.returncode]
    judged = plat.detect_platform() != "macos-arm64"
    seen["command form judged"] = judged or MACOS_COMMAND_FORM
    evidence(f"no-rule-{role}-{'-'.join(words)}.json", seen)
    if not covered(control):
        infra(f"sudo -l -U {role}: no rule {control}: {seen}")
    if judged and codes["control"] != 0:
        infra(f"sudo -l -U {role} … perimeter-status: code {codes['control']}")
    form_ok = not judged or codes["asked"] == 1
    return form_ok and not covered(asked)


# ---------- requests ----------


def new_request_id(tag: str) -> str:
    """A fresh request id (`request.REQUEST_ID`)."""
    return f"acc-{tag}-{uuid.uuid4().hex}"


def status_request(
    run_id: str, request_id: str, *, sha: str = TRUST_VIEW.snapshot_sha
) -> bytes:
    """A `perimeter-status` request of `run_id` for `ROOT_ID`."""
    trust = perimeter_client.TrustView(sha, TRUST_VIEW.last_epoch)
    return perimeter_client.payload(run_id, ROOT_ID, trust, request_id)


def pr_request(op: str, run_id: str, request_id: str) -> bytes:
    """A valid `merge` / `publish-review` request (schema of `request`)."""
    data: dict[str, object] = {
        "schema": request.REQUEST_SCHEMA,
        "request_id": request_id,
        "run_id": run_id,
        "repository_id": PRODUCT_ID,
        "pr": 1,
        "head_sha": "a" * 40,
    }
    if op == "publish-review":
        data |= {"decision": "comment", "body": "fixture"}
    return json.dumps(data, sort_keys=True).encode("utf-8")


# ---------- the I/O log of sudo ----------

IO_STREAMS = ("stdin", "stdout", "stderr", "ttyin", "ttyout")
_IO_META = frozenset({"log", "log.json", "timing"})


@dataclass(frozen=True)
class IoSession:
    """One session of sudo's I/O log: its record text and streams."""

    path: Path
    meta: str
    streams: Mapping[str, bytes]


def io_sessions(root: Path) -> list[IoSession]:
    """Every session under `iolog_dir` `root`; a file of unknown type is an
    infrastructure failure, a gzip stream is decompressed."""
    found: list[IoSession] = []
    if not root.exists():
        return found
    for dirpath, _dirs, files in os.walk(root):
        names = set(files)
        here = Path(dirpath)
        if not names & _IO_META:
            if names - {"seq"}:
                infra(f"I/O log: unrecognized files {sorted(names)} in {here}")
            continue
        unknown = names - _IO_META - set(IO_STREAMS)
        if unknown:
            infra(f"I/O log: unrecognized files {sorted(unknown)} in {here}")
        meta = "\n".join(
            _stream(here / n).decode("utf-8", "replace")
            for n in sorted(names & {"log", "log.json"})
        )
        streams = {n: _stream(here / n) for n in IO_STREAMS if n in names}
        found.append(IoSession(here, meta, streams))
    return found


def _stream(path: Path) -> bytes:
    data = path.read_bytes()
    if data[:2] == b"\x1f\x8b":
        try:
            return gzip.decompress(data)
        except (OSError, EOFError) as exc:
            infra(f"I/O log: {path}: gzip not decompressed: {exc}")
    return data


def found_in(
    sessions: Sequence[IoSession], marker: str, streams: Sequence[str]
) -> list[Path]:
    """Sessions whose `streams` hold `marker`."""
    needle = marker.encode("ascii")
    return [
        s.path
        for s in sessions
        if any(needle in s.streams.get(name, b"") for name in streams)
    ]


# ---------- root writes of the world ----------


def write_etc(layout: Layout, name: str, text: str, mode: int = 0o644) -> None:
    """`/etc/df/<name>` as a writer does: inside a generation bracket."""
    journal.generation_begin(layout)
    try:
        fsutil.write_atomic(layout.etc / name, text, mode)
    finally:
        journal.generation_end(layout)


def remove_etc(layout: Layout, name: str) -> None:
    """Remove `/etc/df/<name>` inside a generation bracket (absent is fine)."""
    journal.generation_begin(layout)
    try:
        fsutil.remove_durably(layout.etc / name)
    except FileNotFoundError:
        pass
    finally:
        journal.generation_end(layout)


def registry_text(layout: Layout) -> str:
    """The text of `releases.toml`."""
    return (layout.etc / "releases.toml").read_text()


def with_entry(text: str, entry: ReleaseEntry) -> str:
    """`releases.toml` text with `entry` in place of the same id (or added)."""
    rows = [e for e in parse_releases(text).releases if e.id != entry.id]
    return dump_releases(replace(parse_releases(text), releases=(*rows, entry)))


def products_text() -> str:
    """The fixture `products.toml`: product 1 of App 1, profile `write`."""
    product = Product(
        PRODUCT_ID,
        FULL_NAME,
        "write",
        APP_ID,
        INSTALLATION_ID,
        MACHINE_USER,
        "/var/empty",
    )
    return dump_products({PRODUCT_ID: product})


def scenario() -> Scenario:
    """The fake GitHub of the world: one installation on product 1."""
    rights = {"contents": "write", "pull_requests": "write", "metadata": "read"}
    return Scenario(
        app_id=APP_ID,
        app_slug=APP_SLUG,
        installations=[Installation(INSTALLATION_ID, "df-fixture", (1,), rights)],
        machine_token=MACHINE_TOKEN_TEXT,
        login=MACHINE_USER,
        repos=[Repo(1, FULL_NAME, {"push": True, "admin": False, "pull": True})],
    )


# ---------- the world ----------


@dataclass
class RolesWorld:
    """An installed world with the roles, the fake GitHub and fixtures."""

    installed: InstalledWorld
    fake: FakeGitHub
    work: Path
    allowed_run: str = ""
    revoked_run: str = ""
    created: list[Path] = field(default_factory=list)
    notes: dict[str, object] = field(default_factory=dict)
    runs: dict[str, dict[str, object]] = field(default_factory=dict)

    @property
    def layout(self) -> Layout:
        return self.installed.layout

    def uid(self, name: str) -> int:
        """The UID of a role from `accounts.toml`."""
        account = load_accounts(self.layout.accounts).get(name)
        if account is None:
            infra(f"no record of {name} in accounts.toml")
        assert account is not None
        return account.uid

    def wrapper(self, name: str) -> str:
        """`<libexec>/<name>`."""
        return str(self.layout.libexec / name)

    def darkfactory(self, argv: Sequence[str]) -> subprocess.CompletedProcess[bytes]:
        """`sudo darkfactory <argv>` as the operator; a command that reaches
        GitHub (`setup-agent`, `doctor`) only behind `require_fake_api`."""
        if argv[:1] in (["setup-agent"], ["doctor"]):
            self.require_fake_api()
        return as_operator([SUDO, "-n", str(self.layout.launcher), *argv])

    def require_fake_api(self) -> None:
        """No fixture credential ever goes to the real GitHub: before any
        call that reaches it, `publisher.toml`'s `api_base` (what the
        publisher and `check-github` read) must be the fake's loopback URL."""
        try:
            text = (self.layout.etc / "publisher.toml").read_text()
            base = parse_publisher(text).api_base
        except (OSError, ConfigError) as exc:
            infra(f"publisher.toml is not readable before the call to GitHub: {exc}")
            raise
        if base != self.fake.url or not base.startswith("http://127.0.0.1:"):
            infra(f"api_base {base!r}, not the fake GitHub {self.fake.url!r}")

    def human(
        self, argv: Sequence[str], *, cwd: Path = Path("/")
    ) -> subprocess.CompletedProcess[bytes]:
        """`darkfactory <argv>` as the operator, without `sudo` (the human's
        unprivileged entries: `launch`, `run`)."""
        return as_operator([str(self.layout.launcher), *argv], cwd=cwd)

    def publish(
        self,
        role: str,
        op: str,
        data: bytes,
        *,
        flags: Sequence[str] = (),
        extra: Sequence[str] = (),
        env: Mapping[str, str] | None = None,
    ) -> subprocess.CompletedProcess[bytes]:
        """`role` runs `sudo [flags] -n -u df-publisher df-publish <op>
        [extra]` with `data` on stdin."""
        argv = [SUDO, *flags, "-n", "-u", PUBLISHER, self.wrapper("df-publish"), op]
        return as_user(role, [*argv, *extra], stdin=data, env=env)

    def journal_lines(self) -> list[dict[str, object]]:
        """The publisher's journal (root reads it)."""
        path = self.layout.publisher_dir / "journal.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines() if line]

    def register_run(
        self,
        release: ReleaseEntry,
        *,
        root: bool = False,
        root_id: tuple[str, int, str] | None = None,
    ) -> str:
        """A fixture run record of `release` in `runs/` (root's, `0644`),
        through `run_start.register`; `root`: bound to the trust fixture's
        root (`TRUST_ROOT`), `root_id`: to that root (stage 3a)."""
        bound = root_id if root_id is not None else TRUST_ROOT if root else None
        text = (self.layout.etc / "models.toml").read_text()
        pins = run_start.pins_from_data(
            self.layout, PRODUCT_ID, models.parse_models(text)
        )
        rec = RunRecord(
            run_start.new_run_id(),
            release.id,
            release.digest,
            release.admin_digest,
            PRODUCT_ID,
            pins,
            bound,
            datetime.now(UTC).isoformat(),
            0,
        )
        run_start.register(self.layout, rec)
        self.runs[rec.run_id] = {
            "fixture": True,
            "release_id": release.id,
            "root_id": rec.root_id,
        }
        evidence("fixtures.json", {**self.notes, "fixture_runs": self.runs})
        return rec.run_id

    def current_entry(self) -> ReleaseEntry:
        """The registry entry of `current`."""
        rid = current_id(self.layout)
        entries = parse_releases(registry_text(self.layout)).releases
        found = next((e for e in entries if e.id == rid), None)
        if found is None:
            infra(f"no current record {rid} in releases.toml")
        assert found is not None
        return found

    def role_probe(self, role: str, steps: Sequence[tuple[str, str, str]]) -> list[int]:
        """`errno` of each `(op, path, arg)` done by `role` itself (0: done):
        `read`, `put`, `create`, `write`, `rename` (to `arg`), `delete`,
        `chmod`; the admin Python runs `PROBE` as the role."""
        python = str(admin_python(self.layout))
        done = as_user(role, [python, "-I", "-S", "-c", PROBE, json.dumps(steps)])
        if done.returncode != 0:
            infra(f"probe as {role}: {shown(done)}")
        try:
            found = json.loads(done.stdout)
        except ValueError:
            found = None
        if not isinstance(found, list) or len(found) != len(steps):
            infra(f"probe as {role}: {shown(done)}")
        assert isinstance(found, list)
        return [int(x) for x in found]


#: The trust fixture's root (`disk_full` writes `trust.toml` for it).
TRUST_ROOT = ("github.com", 5, "main")
TRUST_TEXT = (
    'schema = "df/trust/v1"\n'
    'host = "github.com"\n'
    "df_trust_repository_id = 5\n"
    'df_trust_full_name = "df-fixture/df-trust"\n'
    'df_trust_branch = "main"\n'
    "approval_policy_repository_id = 6\n"
    'transport = "public"\n'
)

#: The role's file operations, by the role itself (`RolesWorld.role_probe`).
PROBE = """
import json, os, sys
def step(op, path, arg):
    try:
        if op == "read":
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            os.read(fd, 1)
            os.close(fd)
        elif op == "put":
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            os.write(fd, b"own\\n")
            os.close(fd)
        elif op == "create":
            os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        elif op == "write":
            fd = os.open(path, os.O_WRONLY | os.O_APPEND)
            os.write(fd, b"x")
            os.close(fd)
        elif op == "rename":
            os.rename(path, arg)
        elif op == "delete":
            os.unlink(path)
        elif op == "chmod":
            os.chmod(path, 0o600)
        else:
            return -1
        return 0
    except OSError as exc:
        return exc.errno
print(json.dumps([step(*s) for s in json.loads(sys.argv[1])]))
"""


def admin_python(layout: Layout) -> Path:
    """The admin Python the wrappers run (from `df-publish`'s text)."""
    text = (layout.libexec / "df-publish").read_text()
    match = re.search(r"exec (\S+) -I", text)
    if match is None:
        infra(f"df-publish: no exec in the text: {text!r}")
    assert match is not None
    return Path(match.group(1).strip("'"))


def evidence(name: str, data: object) -> None:
    """`roles/<name>` under the CI evidence directory (none locally)."""
    text = data if isinstance(data, str) else json.dumps(data, indent=2, default=str)
    write_evidence(stage1_out(), f"roles/{name}", text)


def require_clean_host() -> None:
    """A leftover of an install, a role or a sudoers file is someone else's:
    refuse, touch nothing."""
    link = command_link(PRODUCTION)
    for path in (sudoers.SUDOERS_FILE, IOLOG_FILE, link, *owned_paths(PRODUCTION)):
        if os.path.lexists(path):
            infra(f"{path} already exists")
    marker = api_marker()
    adapted = marker_left(marker) or HOSTS_MARK.encode() in HOSTS_FILE.read_bytes()
    if adapted:
        infra(f"the host is left adapted to {API_HOST} ({marker}, {HOSTS_FILE})")
    leftover = [name for name in ACCOUNTS if _known(name)]
    if leftover or df_groups():
        infra(f"df-* accounts or groups from a previous run: {leftover} {df_groups()}")
    if not _known(OPERATOR):
        infra(f"no operator account {OPERATOR}")


def command_link(layout: Layout) -> Path:
    """`/usr/local/bin/darkfactory`, the command's link the install makes."""
    return layout.local_bin / layout.launcher.name


def df_groups() -> list[str]:
    """Groups named `df-*` (a role's or `df-build`'s group, user or not)."""
    return sorted(g.gr_name for g in grp.getgrall() if g.gr_name.startswith("df-"))


def _known(name: str) -> bool:
    try:
        pwd.getpwnam(name)
    except KeyError:
        return False
    return True


def check(done: subprocess.CompletedProcess[bytes], what: str) -> None:
    """A step of the world must succeed."""
    if done.returncode != 0:
        infra(f"{what}: {shown(done)}")


@contextmanager
def roles_world(
    top: Path,
    repo: FixtureRepo,
    control_url: str,
    keep: Path | None,
    *,
    name: str = "roles",
    install: Callable[[RootWorld], InstalledWorld] | None = None,
) -> Iterator[RolesWorld]:
    """The module's world (module doc) with its work directory `<top>/<name>`
    (one per module of a session), installed by `install` (default
    `install_production`; the upgrade row installs with older code); torn
    down whatever happens."""
    require_clean_host()
    layout = PRODUCTION
    with ExitStack() as stack:
        stack.callback(teardown_install, layout, keep)
        stack.callback(teardown_roles, layout)
        world = RootWorld(layout, repo, approved_uv(), top, control_url)
        # the real `site/` of `real_site_pins`, fetched by the install
        installed = (install or install_production)(world)
        work = top / name
        work.mkdir(mode=0o755)
        os.chmod(work, 0o755)
        key, public = make_app_key(work)
        fake = stack.enter_context(
            serve_fake_github(scenario(), public_key=public, openssl=OPENSSL)
        )
        rw = RolesWorld(installed, fake, work)
        stack.callback(remove_created, rw)
        set_up(rw, key)
        yield rw


def approved_uv() -> Path:
    """The pinned uv (the runner's) copied root `0755` to `UV_DIR`, the
    README's place of the approved uv (R88's copy, in `/`)."""
    found = shutil.which("uv")
    if found is None:
        infra("uv not found on PATH")
    assert found is not None
    copy = UV_DIR / "uv"
    run(["/usr/bin/install", "-d", "-o", "root", "-m", "0755", str(UV_DIR)])
    run(["/usr/bin/install", "-o", "root", "-m", "0755", found, str(copy)])
    version = run([str(copy), "--version"]).split()
    if version[1:2] != [UV_PINNED_VERSION]:
        infra(f"uv {version}: needs {UV_PINNED_VERSION}")
    return copy


def install_production(world: RootWorld) -> InstalledWorld:
    """`bootstrap init` of the fixture pin (R91's substitution of the
    profile, for this install only) into `/`; a refusal fails the module."""
    from df import install

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(install, "_profile", lambda _cfg: world.profile())
        code = world.bootstrap(world.init_argv())
    if code != cli.EXIT_OK:
        infra(f"install into /: code {code}")
    assert_committed(world.layout)
    rid = current_id(world.layout)
    if rid is None:
        infra("install into /: no current")
    assert rid is not None
    return InstalledWorld(world, rid)


def make_app_key(work: Path) -> tuple[Path, Path]:
    """A fresh RSA key of the fixture App (root `0600`) and its public half."""
    key, public = work / "app-1.pem", work / "app-1.pub"
    gen = [str(OPENSSL), "genpkey", "-algorithm", "RSA"]
    gen += ["-pkeyopt", "rsa_keygen_bits:2048", "-out", str(key)]
    for argv in (gen, [str(OPENSSL), "pkey", "-in", str(key), "-pubout"]):
        done = _run(argv, stdin=b"", env=BASE_ENV, cwd=work)
        check(done, " ".join(argv[:2]))
        if argv[1] == "pkey":
            public.write_bytes(done.stdout)
    os.chmod(key, 0o600)
    return key, public


def set_up(rw: RolesWorld, key: Path) -> None:
    """Steps 2-5 of the module doc."""
    lay = rw.layout
    check(rw.darkfactory(["cli", "set", "openssl", str(OPENSSL)]), "cli set openssl")
    check(rw.darkfactory(["roles", "setup", "--operator", OPERATOR]), "roles setup")
    cfg = parse_publisher((lay.etc / "publisher.toml").read_text())
    write_etc(lay, "publisher.toml", dump_publisher(replace(cfg, api_base=rw.fake.url)))
    write_etc(lay, "products.toml", products_text())
    rw.notes["world_layout"] = {
        "root": "/",
        "why": (
            "R14-8: the release's code (launch_release) takes the / layout by "
            "construction; a world in <R> cannot execute the role operations"
        ),
    }
    rw.notes["api_base"] = {
        "value": rw.fake.url,
        "note": "non-standard API: a local fake GitHub (root key of publisher.toml)",
    }
    token = rw.work / "machine-token"
    token.write_text(MACHINE_TOKEN_TEXT + "\n")
    os.chmod(token, 0o600)
    app_key = ["setup-agent", "app-key", "--app-id", str(APP_ID), "--file", str(key)]
    check(rw.darkfactory(app_key), "setup-agent app-key")
    machine = ["setup-agent", "machine-token", "--file", str(token)]
    check(rw.darkfactory(machine), "setup-agent machine-token")
    for i, role in enumerate(models.ROLES):
        choice = ["models", "set", role, "--harness", "claude"]
        check(rw.darkfactory([*choice, "--model", f"fixture-{i}"]), f"models {role}")
    current = rw.current_entry()
    revoked = ReleaseEntry(
        REVOKED_ID,
        "sha256:" + "0" * 64,
        current.admin_digest,
        current.admin_python,
        "revoked",
        REVOKED_REASON,
    )
    write_etc(lay, "releases.toml", with_entry(registry_text(lay), revoked))
    rw.notes["registry_fixture"] = {"id": REVOKED_ID, "reason": REVOKED_REASON}
    rw.allowed_run = rw.register_run(current)
    rw.revoked_run = rw.register_run(revoked)
    make_gh_fixture(rw)
    evidence("fixtures.json", {**rw.notes, "fixture_runs": rw.runs})


def make_gh_fixture(rw: RolesWorld) -> None:
    """`~runner/.config/gh/hosts.yml` (gh's own modes: `0600` in a `0700`
    directory), made by the operator only if absent; what is made is
    removed by the teardown."""
    home = Path(pwd.getpwnam(OPERATOR).pw_dir)
    config, gh = home / ".config", home / ".config" / "gh"
    hosts = gh / "hosts.yml"
    if hosts.exists():
        rw.notes["gh_fixture"] = f"{hosts}: already there, not touched"
        return
    rw.created += [p for p in (config, gh) if not p.exists()] + [hosts]
    script = (
        f"umask 077; mkdir -p {gh} && printf 'github.com:\\n  user: df\\n' > {hosts}"
    )
    check(as_operator(["/bin/sh", "-c", script]), "fixture ~/.config/gh")
    rw.notes["gh_fixture"] = f"{hosts}: created by the test"


def remove_created(rw: RolesWorld) -> None:
    """What `make_gh_fixture` made, newest first."""
    for path in reversed(rw.created):
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            path.unlink(missing_ok=True)


def teardown_roles(layout: Layout) -> None:
    """The sudoers files and the roles (their processes first); a role
    record left is an infrastructure failure."""
    for path in (IOLOG_FILE, sudoers.SUDOERS_FILE):
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass
    root_owned = [name for name in roles.ROLE_USERS if not reap_safely(name)]
    remove_group(roles.HISTORY_GROUP)  # stage 3a: made by `roles setup`
    left = [name for name in roles.ROLE_USERS if _known(name)]
    if root_owned:
        infra(
            f"accounts with UID 0 after the test (removed without reap): {root_owned}"
        )
    if left or any(os.path.lexists(p) for p in (IOLOG_FILE, sudoers.SUDOERS_FILE)):
        infra(
            f"after the test the roles {left} or sudoers files are left ({layout.root})"
        )


def reap_safely(name: str) -> bool:
    """Reap `name`'s processes, then remove its records; `False` when it
    has UID 0: `pkill -u` would then kill every root process (this run too),
    so it is removed unreaped (`userdel -f`) and the caller fails (the guard
    of `root_world.teardown_world`)."""
    try:
        uid = pwd.getpwnam(name).pw_uid
    except KeyError:
        uid = None
    if uid == 0:
        remove_service_user(name, force=True)
        return False
    if uid is not None:
        plat.reap_user_processes(name)
    remove_service_user(name)
    return True


def owned_paths(layout: Layout) -> list[Path]:
    """What the world makes in `/` (absent before it, removed after it)."""
    homes = [layout.role_home(name) for name in ACCOUNTS]
    return [layout.opt, layout.etc, layout.var, UV_DIR.parent, *homes]


def teardown_install(layout: Layout, keep: Path | None) -> None:
    """The install in `/`: the journal kept as evidence, `df-build`'s
    processes and records, the trees of `owned_paths`, the command's link;
    anything left is an infrastructure failure."""
    if keep is not None and layout.journal.exists():
        keep.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(layout.journal, keep)
    build_ok = reap_safely(plat.BUILD_USER)
    link = command_link(layout)
    if os.path.islink(link) and os.readlink(link) == str(layout.launcher):
        os.unlink(link)
    for path in owned_paths(layout):
        shutil.rmtree(path, ignore_errors=True)
    left = [str(p) for p in (link, *owned_paths(layout)) if os.path.lexists(p)]
    if not build_ok:
        infra(f"{plat.BUILD_USER} with UID 0 after the test (removed without reap)")
    if left or _known(plat.BUILD_USER) or df_groups():
        infra(f"left after the test: {left}, {plat.BUILD_USER} or {df_groups()}")


def install_sudoers_file(path: Path, text: str) -> None:
    """A root `0440` file in `sudoers.d`, after `visudo -c` of its temp."""
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o440)
    try:
        os.write(fd, text.encode("utf-8"))
    finally:
        os.close(fd)
    done = _run(
        [sudoers.VISUDO, "-c", "-f", str(tmp)], stdin=b"", env=BASE_ENV, cwd=Path("/")
    )
    if done.returncode != 0:
        os.unlink(tmp)
        infra(f"visudo rejected {text!r}: {shown(done)}")
    os.rename(tmp, path)


# ---------- stage 3a: `api.github.com` of the trust sources (Task 14) ----------

#: The host every trust read of df goes to (`df.publisher.github.API`,
#: `governance.act_anon.API`): fixed in the code, so the root world of the
#: stage-3a rows makes the runner answer it itself -- a host adaptation of
#: the disposable runner, like `/opt` and `/home` in the workflow.
API_HOST = "api.github.com"
HOSTS_FILE = Path("/etc/hosts")
HOSTS_MARK = "# df-acc: stage-3a root rows (removed by their teardown)"
#: Present while the runner answers `API_HOST` itself, and kept when the
#: restore could not be verified (a run killed with the adaptation active,
#: or a failed check): the next world fails as infrastructure. In root's
#: own home (root-only, never world-writable), the file made with
#: `O_EXCL | O_NOFOLLOW` (review N1).
API_MARKER_NAME = ".df-acc-api-impersonation"


def api_marker() -> Path:
    """`<root's home>/API_MARKER_NAME`."""
    return Path(pwd.getpwuid(0).pw_dir) / API_MARKER_NAME


def write_marker(path: Path, text: str) -> None:
    """Create `path` (`0600`, never following a link, never over an
    existing name: a leftover or a planted link is `FileExistsError`)."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    fd = os.open(path, flags, 0o600)
    try:
        os.write(fd, text.encode("utf-8"))
    finally:
        os.close(fd)


def marker_left(path: Path) -> bool:
    """Any name at `path`, a dangling link included (`lexists`)."""
    return os.path.lexists(path)


def remove_marker(path: Path) -> None:
    """Remove the marker this run made: a regular file of this user, not
    a link (else infrastructure, the name kept)."""
    st = os.lstat(path)
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.geteuid():
        infra(f"{path}: not our marker (mode {st.st_mode:o}, uid {st.st_uid})")
    os.unlink(path)


#: The path of the positive control of the impersonation.
API_CONTROL = "df-acc-control"

_CA_CNF = """[req]
distinguished_name = dn
prompt = no
[dn]
CN = df-acc test CA (stage 3a root rows)
[v3_ca]
basicConstraints = critical,CA:TRUE,pathlen:0
keyUsage = critical,keyCertSign,cRLSign
subjectKeyIdentifier = hash
nameConstraints = critical,permitted;DNS:api.github.com
"""
_LEAF_CNF = f"""[v3_leaf]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = DNS:{API_HOST}
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid
"""


@dataclass(frozen=True)
class ApiCerts:
    """A throwaway CA and the `api.github.com` leaf it signed."""

    ca: Path
    leaf: Path
    key: Path


def make_api_certs(work: Path, openssl: Path = OPENSSL) -> ApiCerts:
    """A fresh CA (two days) and its leaf for `API_HOST`, under `work`."""
    work.mkdir(parents=True, exist_ok=True)
    (work / "ca.cnf").write_text(_CA_CNF)
    (work / "leaf.cnf").write_text(_LEAF_CNF)
    ca_key, ca = work / "ca.key", work / "ca.pem"
    key, csr, leaf = work / "leaf.key", work / "leaf.csr", work / "leaf.pem"
    gen = ["genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048"]
    steps = [
        [*gen, "-out", str(ca_key)],
        ["req", "-x509", "-new", "-key", str(ca_key), "-sha256", "-days", "2"]
        + ["-config", str(work / "ca.cnf"), "-extensions", "v3_ca", "-out", str(ca)],
        [*gen, "-out", str(key)],
        ["req", "-new", "-key", str(key), "-subj", f"/CN={API_HOST}"]
        + ["-out", str(csr)],
        ["x509", "-req", "-in", str(csr), "-CA", str(ca), "-CAkey", str(ca_key)]
        + ["-set_serial", "2", "-days", "2", "-sha256"]
        + ["-extfile", str(work / "leaf.cnf"), "-extensions", "v3_leaf"]
        + ["-out", str(leaf)],
    ]
    old = os.umask(0o077)
    try:
        for argv in steps:
            done = _run([str(openssl), *argv], stdin=b"", env=BASE_ENV, cwd=work)
            check(done, argv[0])
    finally:
        os.umask(old)
    ca_key.unlink()  # only the leaf needed it
    csr.unlink()
    return ApiCerts(ca, leaf, key)


def _api_handler(rest: object) -> type[http.server.BaseHTTPRequestHandler]:
    """`GET` of the trust sources' REST answers (`trust_sources.GitRest`)."""

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - http.server's name
            path = self.path.lstrip("/")
            try:
                if path == API_CONTROL:
                    status, body = 200, {"control": API_CONTROL}
                else:
                    auth = self.headers.get("Authorization", "")
                    agent = self.headers.get("User-Agent", "")
                    status, body = rest.answer(path, auth, agent)  # type: ignore[attr-defined]
                data = json.dumps(body).encode("utf-8")
            except Exception as exc:  # noqa: BLE001 - an answer, never a drop
                status = 500
                data = json.dumps(
                    {"message": f"fixture: {type(exc).__name__}"}
                ).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            """Quiet."""

    return Handler


class _V6Server(http.server.ThreadingHTTPServer):
    address_family = socket.AF_INET6


@contextmanager
def serve_api(
    rest: object, certs: ApiCerts, *, port: int = 443, v6: bool = True
) -> Iterator[list[int]]:
    """HTTPS with the leaf of `certs` on `127.0.0.1:<port>` (and `[::1]`
    when the host has it); the ports bound."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certs.leaf, certs.key)
    handler = _api_handler(rest)
    servers: list[http.server.ThreadingHTTPServer] = [
        http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    ]
    if v6:
        try:
            servers.append(_V6Server(("::1", port), handler))
        except OSError:
            pass  # no IPv6 loopback: the name resolves to 127.0.0.1 only
    for server in servers:
        server.daemon_threads = True
        server.socket = context.wrap_socket(server.socket, server_side=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield [s.server_address[1] for s in servers]
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()


#: The trust store a Python reads (`ssl.get_default_verify_paths()`).
VERIFY_PATHS = (
    "import json, ssl; p = ssl.get_default_verify_paths(); "
    "print(json.dumps({'cafile': p.cafile, 'capath': p.capath}))"
)


def verify_paths(python: Path, user: str) -> dict[str, str | None]:
    """The CA file and directory `python` reads as `user` (`sudo -u`: the
    environment scrubbed, as the chain runs it)."""
    argv = [SUDO, "-n", "-u", user, str(python), "-I", "-c", VERIFY_PATHS]
    done = _run(argv, stdin=b"", env=BASE_ENV, cwd=Path("/"))
    try:
        found = json.loads(done.stdout)
    except ValueError:
        found = None
    if not isinstance(found, dict):
        infra(f"trust paths of {python} as {user}: {shown(done)}")
    return found  # type: ignore[return-value]


@contextmanager
def trusted_ca(
    ca: Path, paths: Mapping[str, str | None], restores: Restores
) -> Iterator[str]:
    """`ca` in the store the admin Python reports: appended to its CA file
    when that exists, else one `<hash>.<n>` file in its CA directory. The
    store is restored on every path and checked byte for byte; a mismatch
    goes to `problems` (review N2: never masks a failure in flight). What
    was changed is yielded."""
    cafile, capath = paths.get("cafile"), paths.get("capath")
    if cafile and os.path.isfile(cafile):
        bundle = Path(cafile)
        saved = bundle.read_bytes()
        restores.changed.add("store")
        try:
            bundle.write_bytes(saved + b"\n" + ca.read_bytes())
            yield str(bundle)
        finally:
            restores.settle("store", lambda: _put_back(bundle, saved))
        return
    if not capath or not os.path.isdir(capath):
        infra(f"no trust store: {dict(paths)}")
    directory = Path(str(capath))
    before = sorted(os.listdir(directory))
    out = _run([str(OPENSSL), "x509", "-hash", "-noout", "-in", str(ca)],
               stdin=b"", env=BASE_ENV, cwd=Path("/"))  # fmt: skip
    check(out, "openssl x509 -hash")
    name = out.stdout.decode().strip()
    n = next(i for i in range(100) if not os.path.lexists(directory / f"{name}.{i}"))
    added = directory / f"{name}.{n}"
    restores.changed.add("store")
    try:
        shutil.copyfile(ca, added)
        os.chmod(added, 0o644)
        yield str(added)
    finally:

        def put_back() -> bool:
            added.unlink(missing_ok=True)
            return sorted(os.listdir(directory)) == before

        restores.settle("store", put_back)


@contextmanager
def api_on_loopback(restores: Restores) -> Iterator[None]:
    """`API_HOST` resolved to the loopback (`/etc/hosts`); restored on
    every path and checked byte for byte (`restores`)."""
    saved = HOSTS_FILE.read_bytes()
    lines = f"\n{HOSTS_MARK}\n127.0.0.1 {API_HOST}\n::1 {API_HOST}\n"
    restores.changed.add("hosts")
    try:
        HOSTS_FILE.write_bytes(saved + lines.encode("ascii"))
        _flush_resolver()
        yield
    finally:

        def put_back() -> bool:
            ok = _put_back(HOSTS_FILE, saved)
            _flush_resolver()
            return ok

        restores.settle("hosts", put_back)


@dataclass
class Restores:
    """What the adaptation changed and which restores a byte-for-byte check
    confirmed (paid review #709: the marker goes only on `verified`, never
    on "no complaint"); a failed or raising restore is in `problems`."""

    changed: set[str] = field(default_factory=set)
    verified: set[str] = field(default_factory=set)
    problems: list[str] = field(default_factory=list)

    def settle(self, name: str, put_back: Callable[[], bool]) -> None:
        """Run a restore: verified when it returns `True`; a mismatch or any
        exception is a problem (never raised: a failure in flight stays)."""
        try:
            ok = put_back()
        except Exception as exc:  # noqa: BLE001 - recorded, the marker stays
            self.problems.append(f"{name}: restore: {type(exc).__name__}: {exc}")
            return
        if ok:
            self.verified.add(name)
        else:
            self.problems.append(f"{name}: not restored byte for byte")

    def done(self) -> bool:
        """Every change restored and confirmed, nothing failed."""
        return not self.problems and self.changed <= self.verified


def _put_back(path: Path, saved: bytes) -> bool:
    path.write_bytes(saved)
    return path.read_bytes() == saved


def _flush_resolver() -> None:
    if plat.detect_platform() == "macos-arm64":
        _run(["/usr/bin/dscacheutil", "-flushcache"], stdin=b"", env=BASE_ENV,
             cwd=Path("/"))  # fmt: skip
        _run(["/usr/bin/killall", "-HUP", "mDNSResponder"], stdin=b"",
             env=BASE_ENV, cwd=Path("/"))  # fmt: skip


#: The control: the admin Python, as a reader of the trust sources does,
#: reads `API_CONTROL` over HTTPS with the default context.
API_PROBE = """
import json, ssl, sys, urllib.request
url = "https://api.github.com/" + sys.argv[1]
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
try:
    with opener.open(url, timeout=30) as resp:
        print(json.dumps({"status": resp.status, "body": json.loads(resp.read())}))
except Exception as exc:
    print(json.dumps({"error": f"{type(exc).__name__}: {exc}",
                      "paths": str(ssl.get_default_verify_paths())}))
"""


#: The roles whose processes read the trust sources (the controls).
API_READERS = ("df-publisher", "df-precheck")


@contextmanager
def impersonate_api(rest: object, work: Path, python: Path) -> Iterator[ApiCerts]:
    """CI host adaptation of the 3a rows only (a fixture, never the job):
    the runner answers `https://api.github.com/` itself (`rest`), since
    df's trust reads are pinned to that host by design. A CA made here
    (its keys in a temp directory of this run, never printed, removed at
    the end) is put in the store the admin Python `python` reports
    (`verify_paths`), the name on the loopback, HTTPS on port 443. Nothing
    is passed through the environment (no `SSL_CERT_FILE`): the
    env-scrubbed chain must trust it. The positive control comes first:
    `python` as `df-publisher` and as `df-precheck` (`sudo -u`) reaches the
    fake, else infrastructure. The store and `/etc/hosts` are restored and
    checked byte for byte."""
    if os.geteuid() != 0:
        raise PermissionError("impersonate_api: root only (CI root world)")
    paths = {user: verify_paths(python, user) for user in API_READERS}
    if len({json.dumps(p, sort_keys=True) for p in paths.values()}) != 1:
        infra(f"the roles read different trust stores: {paths}")
    marker = api_marker()  # first: everything after it is covered below
    try:
        write_marker(marker, f"{HOSTS_MARK}\nkeys under {work}\n")
    except FileExistsError:
        infra(f"{marker} already exists: the host was adapted by a previous run")
    restores = Restores()
    keys: Path | None = None
    try:
        keys = Path(tempfile.mkdtemp(prefix="df-acc-api-", dir=work))
        certs = make_api_certs(keys)
        with ExitStack() as stack:
            stack.enter_context(serve_api(rest, certs))
            ca = trusted_ca(certs.ca, paths["df-publisher"], restores)
            store = stack.enter_context(ca)
            stack.enter_context(api_on_loopback(restores))
            seen = {user: _probe(python, user) for user in API_READERS}
            evidence(
                "api-impersonation.json",
                {"verify_paths": paths, "store_changed": store, "probe": seen},
            )
            for user, got in seen.items():
                if got.get("status") != 200 or got.get("body") != {
                    "control": API_CONTROL
                }:
                    infra(
                        f"api.github.com does not answer with the fake ({user}): {got}"
                    )
            yield certs
    finally:
        # every path (review N2): the restores were checked by the contexts
        # above; the keys go; the marker only when every change is
        # confirmed restored, so a leftover means "restore not verified"
        if keys is not None:
            shutil.rmtree(keys, ignore_errors=True)
            if os.path.lexists(keys):
                restores.problems.append(f"{keys}: keys not removed")
        evidence(
            "api-restore.json",
            {
                "changed": sorted(restores.changed),
                "verified": sorted(restores.verified),
                "problems": restores.problems,
            },
        )
        if restores.done():
            remove_marker(marker)
        elif sys.exc_info()[0] is None:
            infra("; ".join(restores.problems) or "restore not confirmed")


def _probe(python: Path, user: str) -> dict[str, object]:
    """`API_PROBE` by `python` as `user` (`sudo -u`, env scrubbed)."""
    argv = [SUDO, "-n", "-u", user, str(python), "-I", "-c", API_PROBE, API_CONTROL]
    done = _run(argv, stdin=b"", env=BASE_ENV, cwd=Path("/"))
    try:
        found = json.loads(done.stdout)
    except ValueError:
        found = {"raw": shown(done)}
    return found if isinstance(found, dict) else {"raw": found}
