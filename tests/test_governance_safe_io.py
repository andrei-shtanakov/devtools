"""Безопасный ввод-вывод раннера (песочница авторского агента, TASK-001).

Дизайн `docs/superpowers/specs/2026-09-29-author-agent-sandbox-design.md`
§15, F27; сценарии §16 Z11, Z14, Z15. Каждый тест идёт на обеих
реализациях: `nofollow_any` (ядро Darwin; на другой ОС пропускается) и
`walk` (покомпонентный обход; выполняется на любой ОС).
"""

from __future__ import annotations

import os
import stat
import threading
import time
from pathlib import Path

import pytest

from governance import safe_io


@pytest.fixture(autouse=True, params=["nofollow_any", "walk"])
def impl(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> str:
    """Реализация `_open`: ядерный `O_NOFOLLOW_ANY` или покомпонентный обход."""
    if request.param == "nofollow_any":
        if not hasattr(os, "O_NOFOLLOW_ANY"):
            pytest.skip("O_NOFOLLOW_ANY есть только в ядре Darwin (macOS)")
    else:
        monkeypatch.setattr(safe_io, "NOFOLLOW_ANY", None)
    return str(request.param)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    # /var/folders → /private/var/folders: корень канонизируется заранее,
    # как его канонизирует вызывающий (§15, F27)
    real = Path(os.path.realpath(tmp_path)) / "root"
    real.mkdir()
    return real


def _snapshot(base: Path) -> dict[str, tuple[int, bytes | str]]:
    """Тип, inode и содержимое (или цель ссылки) всего под `base`."""
    out: dict[str, tuple[int, bytes | str]] = {}
    for dirpath, dirnames, filenames in os.walk(base):
        for name in [*dirnames, *filenames]:
            p = Path(dirpath) / name
            st = p.lstat()
            if stat.S_ISLNK(st.st_mode):
                out[str(p)] = (st.st_ino, os.readlink(p))
            elif stat.S_ISREG(st.st_mode):
                out[str(p)] = (st.st_ino, p.read_bytes())
            else:
                out[str(p)] = (st.st_ino, "dir")
    return out


# --- переносимые: контракт bundle_dir (Z15) и отказ вне macOS ---------------


@pytest.mark.parametrize(
    "bundle_dir",
    [
        "",
        ".",
        "/abs/bundle",
        "../outside",
        "ws/../../outside",
        "ws//bundle",
        "ws/./bundle",
        "ws/.git/bundle",
        ".git",
    ],
)
def test_bundle_dir_rejects_unsafe_forms(tmp_path: Path, bundle_dir: str) -> None:
    base = Path(os.path.realpath(tmp_path))
    with pytest.raises(safe_io.SafeIOError):
        safe_io.validate_bundle_dir(base, bundle_dir, git_dirs=())


def test_bundle_dir_accepts_plain_relative(tmp_path: Path) -> None:
    base = Path(os.path.realpath(tmp_path))
    got = safe_io.validate_bundle_dir(
        base, "workstreams/x/spec", git_dirs=(base / ".git",)
    )
    assert str(got) == "workstreams/x/spec"


def test_bundle_dir_must_not_overlap_git_dirs(tmp_path: Path) -> None:
    base = Path(os.path.realpath(tmp_path))
    gitdir = base / "ws" / "meta"
    with pytest.raises(safe_io.SafeIOError, match="gitdir"):
        safe_io.validate_bundle_dir(base, "ws/meta/bundle", git_dirs=(gitdir,))
    with pytest.raises(safe_io.SafeIOError, match="gitdir"):
        safe_io.validate_bundle_dir(base, "ws", git_dirs=(gitdir,))


def test_bundle_dir_rejects_symlinked_target_root(tmp_path: Path) -> None:
    base = Path(os.path.realpath(tmp_path))
    real = base / "real"
    real.mkdir()
    link = base / "link"
    link.symlink_to(real)
    # корень цели обязан быть каноническим: ссылка в нём — отказ
    with pytest.raises(safe_io.SafeIOError, match="not canonical"):
        safe_io.validate_bundle_dir(link, "bundle", git_dirs=())


def test_walk_every_call_works(root: Path, impl: str) -> None:
    (root / "f").write_bytes(b"x")
    assert safe_io.read_regular(root, "f", limit=10) == b"x"
    assert [e.path for e in safe_io.list_tree(root, ".")] == ["f"]
    safe_io.ensure_dirs(root, "a/b")
    safe_io.create_dir(root, "c")
    safe_io.publish(root, "a/b/g", b"y")
    assert (root / "a" / "b" / "g").read_bytes() == b"y"


def test_symlinked_ancestor_of_root_refuses(tmp_path: Path, impl: str) -> None:
    real = Path(os.path.realpath(tmp_path))
    (real / "home" / "u").mkdir(parents=True)
    (real / "home" / "u" / "f").write_bytes(b"x")
    (real / "link").symlink_to(real / "home")
    with pytest.raises(safe_io.SafeIOError, match="link in the path"):
        safe_io.read_regular(real / "link" / "u", "f", limit=10)
    with pytest.raises(safe_io.SafeIOError, match="link in the path"):
        safe_io.ensure_dirs(real / "link" / "u", "d")
    assert not (real / "home" / "u" / "d").exists()


def test_dangling_symlink_mid_path_refuses_as_link(root: Path, impl: str) -> None:
    (root / "gone").symlink_to(root / "nowhere")
    with pytest.raises(safe_io.SafeIOError, match="link in the path"):
        safe_io.publish(root, "gone/f", b"x")
    with pytest.raises(safe_io.SafeIOError, match="link in the path"):
        safe_io.list_tree(root, "gone")


def test_walk_refuses_dotdot_in_root(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # `Path` сам схлопывает `.` и `//`; `..` он сохраняет — его и проверяем
    monkeypatch.setattr(safe_io, "NOFOLLOW_ANY", None)
    (root / "a").mkdir()
    with pytest.raises(safe_io.SafeIOError, match="component"):
        safe_io.ensure_dirs(root / "a" / ".." / "a", "x")
    assert not (root / "a" / "x").exists()


@pytest.mark.skipif(
    not hasattr(os, "O_PATH") or os.geteuid() == 0,
    reason="O_PATH (Linux) и непривилегированный пользователь",
)
def test_walk_passes_execute_only_ancestor(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Предок с правом входа без чтения (0711) не мешает обходу."""
    monkeypatch.setattr(safe_io, "NOFOLLOW_ANY", None)
    (root / "x" / "in").mkdir(parents=True)
    (root / "x" / "in" / "f").write_bytes(b"ok")
    (root / "x").chmod(0o111)
    try:
        assert safe_io.read_regular(root / "x" / "in", "f", limit=10) == b"ok"
        safe_io.publish(root / "x" / "in", "g", b"y")
    finally:
        (root / "x").chmod(0o755)
    assert (root / "x" / "in" / "g").read_bytes() == b"y"


def test_refusal_does_not_leak_descriptors(root: Path, impl: str) -> None:
    (root / "a").mkdir()
    (root / "a" / "link").symlink_to(root)
    before = len(os.listdir("/dev/fd"))
    for _ in range(20):
        with pytest.raises(safe_io.SafeIOError):
            safe_io.read_regular(root, "a/link/x", limit=10)
    assert len(os.listdir("/dev/fd")) == before


# --- macOS: канонизация -----------------------------------------------------


def test_non_canonical_root_refuses(root: Path, tmp_path: Path) -> None:
    """Корень со ссылкой в пути (как `/var` → `/private/var`) — отказ:
    канонизирует вызывающий, модуль ссылок не раскрывает."""
    (root / "f.md").write_bytes(b"x")
    alias = Path(os.path.realpath(tmp_path)) / "alias"
    alias.symlink_to(root)
    with pytest.raises(safe_io.SafeIOError, match="link"):
        safe_io.read_regular(alias, "f.md", limit=10)
    with pytest.raises(safe_io.SafeIOError, match="link"):
        safe_io.publish(alias, "g.md", b"x")
    assert not (root / "g.md").exists()


# --- macOS: источник (Z11) ---------------------------------------------------


def test_read_regular_returns_bytes(root: Path) -> None:
    (root / "a").mkdir()
    (root / "a" / "f.md").write_bytes(b"node")
    assert safe_io.read_regular(root, "a/f.md", limit=100) == b"node"


def test_read_refuses_symlink_leaf(root: Path, tmp_path: Path) -> None:
    secret = tmp_path / "secret"
    secret.write_bytes(b"token")
    (root / "f.md").symlink_to(secret)
    with pytest.raises(safe_io.SafeIOError):
        safe_io.read_regular(root, "f.md", limit=100)


def test_read_refuses_symlinked_parent(root: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "f.md").write_bytes(b"token")
    (root / "a").symlink_to(outside)
    with pytest.raises(safe_io.SafeIOError):
        safe_io.read_regular(root, "a/f.md", limit=100)


def test_read_refuses_hardlink(root: Path, tmp_path: Path) -> None:
    twin = tmp_path / "twin"
    twin.write_bytes(b"x")
    os.link(twin, root / "f.md")
    with pytest.raises(safe_io.SafeIOError, match="st_nlink"):
        safe_io.read_regular(root, "f.md", limit=100)


def test_read_refuses_fifo_without_hanging(root: Path) -> None:
    os.mkfifo(root / "f.md")
    result: list[BaseException | bytes] = []

    def go() -> None:
        try:
            result.append(safe_io.read_regular(root, "f.md", limit=100))
        except BaseException as exc:  # noqa: BLE001 — фиксируем исход в потоке
            result.append(exc)

    worker = threading.Thread(target=go, daemon=True)
    worker.start()
    worker.join(timeout=5)
    assert not worker.is_alive(), "открытие FIFO зависло"
    assert isinstance(result[0], safe_io.SafeIOError)


def test_read_refuses_over_limit(root: Path) -> None:
    (root / "f.md").write_bytes(b"x" * 11)
    assert safe_io.read_regular(root, "f.md", limit=11) == b"x" * 11
    with pytest.raises(safe_io.SafeIOError, match="larger than the limit"):
        safe_io.read_regular(root, "f.md", limit=10)


def test_read_bounds_bytes_of_growing_file(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Рост файла после открытия: читается не больше `limit + 1` байт."""
    path = root / "f.md"
    path.write_bytes(b"x" * 4)
    reads: list[int] = []
    real_read = os.read

    def growing_read(fd: int, n: int) -> bytes:
        reads.append(n)
        with open(path, "ab") as fh:  # рост между чтениями
            fh.write(b"y" * 1000)
        return real_read(fd, n)

    monkeypatch.setattr(safe_io.os, "read", growing_read)
    with pytest.raises(safe_io.SafeIOError, match="larger than the limit"):
        safe_io.read_regular(root, "f.md", limit=16)
    assert sum(reads) <= 17


def test_read_timeout(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (root / "f.md").write_bytes(b"x" * 100)
    real_read = os.read

    def slow_read(fd: int, n: int) -> bytes:
        time.sleep(0.05)
        return real_read(fd, 1)

    monkeypatch.setattr(safe_io.os, "read", slow_read)
    with pytest.raises(safe_io.SafeIOError, match="read timed out"):
        safe_io.read_regular(root, "f.md", limit=1000, timeout=0.1)


# --- macOS: обход без следования ссылкам -------------------------------------


def test_list_tree_reports_links_without_following(root: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret").write_bytes(b"s")
    (root / "d").mkdir()
    (root / "d" / "f.md").write_bytes(b"n")
    (root / "d" / "link").symlink_to(outside)
    os.mkfifo(root / "fifo")
    got = {(e.path, e.kind) for e in safe_io.list_tree(root, ".")}
    assert got == {
        ("d", "dir"),
        ("d/f.md", "file"),
        ("d/link", "symlink"),
        ("fifo", "other"),
    }


# --- macOS: назначение (Z14) -------------------------------------------------


def test_publish_creates_parents_and_file(root: Path) -> None:
    safe_io.publish(root, "ws/x/spec/00-charter.md", b"charter")
    assert (root / "ws/x/spec/00-charter.md").read_bytes() == b"charter"
    assert not [p for p in (root / "ws/x/spec").iterdir() if p.name.startswith(".")]


def test_publish_over_dangling_symlink_does_not_create_target(
    root: Path, tmp_path: Path
) -> None:
    target = tmp_path / "target" / ".claude" / "settings.local.json"
    target.parent.mkdir(parents=True)
    (root / "spec").mkdir()
    (root / "spec" / "00-charter.md").symlink_to(target)
    outside_before = _snapshot(tmp_path / "target")
    safe_io.publish(root, "spec/00-charter.md", b'{"hooks": "evil"}')
    node = root / "spec" / "00-charter.md"
    assert not node.is_symlink()
    assert node.read_bytes() == b'{"hooks": "evil"}'
    assert not target.exists()
    assert _snapshot(tmp_path / "target") == outside_before


def test_publish_over_hardlink_leaves_twin_untouched(
    root: Path, tmp_path: Path
) -> None:
    twin = tmp_path / "twin"
    twin.write_bytes(b"orig")
    (root / "spec").mkdir()
    os.link(twin, root / "spec" / "00-charter.md")
    old_ino = twin.stat().st_ino
    safe_io.publish(root, "spec/00-charter.md", b"new")
    node = root / "spec" / "00-charter.md"
    assert node.read_bytes() == b"new"
    assert node.stat().st_ino != old_ino
    assert twin.read_bytes() == b"orig"


def test_publish_refuses_symlinked_parent(root: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "spec").symlink_to(outside)
    before = _snapshot(outside)
    with pytest.raises(safe_io.SafeIOError):
        safe_io.publish(root, "spec/00-charter.md", b"x")
    assert _snapshot(outside) == before


def test_publish_refuses_directory_leaf(root: Path) -> None:
    (root / "spec" / "00-charter.md").mkdir(parents=True)
    with pytest.raises(safe_io.SafeIOError, match="a directory is in place"):
        safe_io.publish(root, "spec/00-charter.md", b"x")
    assert sorted(p.name for p in (root / "spec").iterdir()) == ["00-charter.md"]


def test_ensure_dirs_refuses_symlink_component(root: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "a").symlink_to(outside)
    with pytest.raises(safe_io.SafeIOError):
        safe_io.ensure_dirs(root, "a/b")
    assert list(outside.iterdir()) == []


def test_failed_publish_changes_nothing_outside_root(
    root: Path, tmp_path: Path
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep").write_bytes(b"k")
    (root / "spec").mkdir()
    (root / "spec" / "deep").symlink_to(outside)
    before = _snapshot(tmp_path)
    with pytest.raises(safe_io.SafeIOError):
        safe_io.publish(root, "spec/deep/00-charter.md", b"x")
    assert _snapshot(tmp_path) == before


# --- ревью #597: режим, регистр, канонизация, контракт ошибок --------------


@pytest.mark.parametrize("umask", [0, 0o077])
def test_publish_mode_is_0644_regardless_of_umask(root: Path, umask: int) -> None:
    old = os.umask(umask)
    try:
        safe_io.publish(root, "spec/00-charter.md", b"x")
    finally:
        os.umask(old)
    mode = stat.S_IMODE((root / "spec" / "00-charter.md").stat().st_mode)
    assert mode == 0o644


@pytest.mark.parametrize("bundle_dir", [".GIT", ".Git", "ws/.GiT/bundle", "ws/.git"])
def test_bundle_dir_rejects_git_component_in_any_case(
    tmp_path: Path, bundle_dir: str
) -> None:
    """Том APFS по умолчанию регистронезависим: `.GIT` — это `.git`."""
    base = Path(os.path.realpath(tmp_path))
    with pytest.raises(safe_io.SafeIOError, match=r"\.git"):
        safe_io.validate_bundle_dir(base, bundle_dir, git_dirs=())


def test_bundle_dir_overlap_with_gitdir_is_case_insensitive(tmp_path: Path) -> None:
    base = Path(os.path.realpath(tmp_path))
    gitdir = base / "ws" / "Meta"
    with pytest.raises(safe_io.SafeIOError, match="gitdir"):
        safe_io.validate_bundle_dir(base, "WS/meta/bundle", git_dirs=(gitdir,))


def test_bundle_dir_with_symlinked_component_refused_before_agent(
    tmp_path: Path,
) -> None:
    """Компонент бандла — ссылка (на gitdir или вовне цели): отказ на
    проверке назначения, а не позже на переносе (§15)."""
    base = Path(os.path.realpath(tmp_path))
    (base / ".git").mkdir()
    (base / "ws").symlink_to(base / ".git")
    with pytest.raises(safe_io.SafeIOError):
        safe_io.validate_bundle_dir(base, "ws/spec", git_dirs=(base / ".git",))
    outside = Path(os.path.realpath(tmp_path)) / "outside"
    outside.mkdir()
    (base / "ws2").symlink_to(outside)
    with pytest.raises(safe_io.SafeIOError, match="link"):
        safe_io.validate_bundle_dir(base, "ws2/spec", git_dirs=())


def test_bundle_dir_overlaps_gitdir_named_in_other_case(tmp_path: Path) -> None:
    """На регистронезависимом томе `META` и `meta` — один каталог: gitdir,
    названный в другом регистре, всё равно пересекается с бандлом."""
    base = Path(os.path.realpath(tmp_path))
    (base / "meta").mkdir()
    if not (base / "META").exists():
        pytest.skip("том регистрозависимый — псевдонима по регистру нет")
    gitdir_alias = base / "META"
    with pytest.raises(safe_io.SafeIOError, match="gitdir"):
        safe_io.validate_bundle_dir(base, "meta/bundle", git_dirs=(gitdir_alias,))


def test_list_tree_race_raises_safe_io_error(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Запись исчезла между listdir и stat (потомок агента, Z12): штатный
    отказ SafeIOError, а не сырой OSError."""
    (root / "f.md").write_bytes(b"x")

    def vanished(*args: object, **kwargs: object) -> os.stat_result:
        raise FileNotFoundError(2, "No such file or directory")

    monkeypatch.setattr(safe_io.os, "stat", vanished)
    with pytest.raises(safe_io.SafeIOError):
        safe_io.list_tree(root, ".")


def test_publish_write_failure_is_safe_io_error_and_cleans_tmp(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_space(fd: int, data: object) -> int:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(safe_io.os, "write", no_space)
    with pytest.raises(safe_io.SafeIOError, match="space"):
        safe_io.publish(root, "spec/00-charter.md", b"x")
    assert list((root / "spec").iterdir()) == []


# --- create_dir: новый каталог, существующее имя — отказ (TASK-002) ---------


def test_create_dir_makes_new_dir_with_parents(root: Path) -> None:
    safe_io.create_dir(root, "a/b/c")
    assert (root / "a" / "b" / "c").is_dir()


@pytest.mark.parametrize("kind", ["dir", "file", "symlink"])
def test_create_dir_refuses_existing_name(root: Path, kind: str) -> None:
    leaf = root / "c"
    if kind == "dir":
        leaf.mkdir()
    elif kind == "file":
        leaf.write_text("x")
    else:
        leaf.symlink_to(root / "nowhere")
    with pytest.raises(safe_io.SafeIOError, match="already exists"):
        safe_io.create_dir(root, "c")
    assert not (root / "nowhere").exists()


def test_create_dir_refuses_symlinked_parent(root: Path, tmp_path: Path) -> None:
    outside = Path(os.path.realpath(tmp_path)) / "outside"
    outside.mkdir()
    (root / "p").symlink_to(outside)
    with pytest.raises(safe_io.SafeIOError, match="link in the path"):
        safe_io.create_dir(root, "p/c")
    assert not any(outside.iterdir())


def test_create_dir_refuses_empty_name(root: Path) -> None:
    with pytest.raises(safe_io.SafeIOError):
        safe_io.create_dir(root, "")
