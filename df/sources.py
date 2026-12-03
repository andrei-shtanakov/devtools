"""Canonical identity of a package source (spec 3.5).

The lock side (`source_from_lock`) and the environment side
(`source_from_direct_url`) reduce a source to the same `SourceId`, so that the
expected and the installed distributions can be compared by equality.
"""

from __future__ import annotations

import re
import urllib.parse
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from df.digest import TreeError

_COMMIT = re.compile(r"[0-9a-f]{40}")
#: Selectors of uv that are dropped: the commit in the fragment is the truth.
_SELECTORS = frozenset({"rev", "tag", "branch"})
_QUERY_KEYS = _SELECTORS | {"subdirectory"}
_FILE_HOSTS = frozenset({"", "localhost"})


class UnsupportedLock(Exception):
    """A lock source outside the supported kinds (spec 3.5)."""


@dataclass(frozen=True)
class SourceId:
    """The canonical source identity; fields not used by `kind` are `None`."""

    kind: Literal["registry", "git", "directory"]
    url: str | None = None
    subdirectory: str | None = None
    commit: str | None = None
    path: str | None = None
    editable: bool | None = None


def canonical_repo_url(url: str) -> str:
    """Return `https://host/path` without query, fragment, `/` and `.git`.

    Only `https` is accepted and the host is lower-cased; anything else is a
    `TreeError`. Only a `.git` suffix of the last segment is removed, never a
    whole `/.git` segment.
    """
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise TreeError(f"repository is not an https URL: {url!r}")
    if parts.username is not None or parts.password is not None:
        raise TreeError(f"credentials in the repository URL: {url!r}")
    head, _, last = parts.path.rstrip("/").rpartition("/")
    if last != ".git":
        last = last.removesuffix(".git")
    path = f"{head}/{last}" if last else head
    host = parts.netloc.lower()
    return f"https://{host}{path}"


def source_from_lock(source: Mapping[str, str], *, root_dir: Path) -> SourceId:
    """Reduce a `uv.lock` `source` table to its canonical identity.

    `root_dir` is the build copy of the repo: the lock's project root is
    installed from there with `--no-editable`.
    """
    if len(source) == 1:
        if "git" in source:
            return _git_from_lock(source["git"])
        if source.get("editable") == "." or source.get("directory") == ".":
            return SourceId("directory", path=str(root_dir), editable=False)
        if "registry" in source:
            return SourceId("registry", url=source["registry"])
    raise UnsupportedLock(f"unsupported source in lock: {dict(source)!r}")


def source_from_direct_url(data: Mapping[str, object] | None) -> SourceId:
    """Reduce an installed `direct_url.json` (`None`: no file) to identity."""
    if data is None:
        return SourceId("registry")
    if "archive_info" in data:
        raise TreeError("direct_url.json: archive_info not supported")
    vcs, info = data.get("vcs_info"), data.get("dir_info")
    if isinstance(vcs, dict) and info is None:
        return _git_from_direct_url(data, vcs)
    if isinstance(info, dict) and vcs is None:
        return _directory_from_direct_url(data, info)
    raise TreeError("direct_url.json: neither vcs_info nor dir_info, or both at once")


def _git_from_lock(value: str) -> SourceId:
    """Parse `<url>?subdirectory=…&rev=…#<commit>`."""
    base, _, commit = value.partition("#")
    if not _COMMIT.fullmatch(commit):
        raise UnsupportedLock(f"commit in lock is not 40 hex: {value!r}")
    url, _, query = base.partition("?")
    try:
        pairs = urllib.parse.parse_qsl(
            query, keep_blank_values=True, strict_parsing=bool(query)
        )
    except ValueError as exc:
        raise UnsupportedLock(f"git source query: {value!r}") from exc
    if any(not v for _, v in pairs):
        raise UnsupportedLock(f"empty value in the query: {value!r}")
    keys = [k for k, _ in pairs]
    if len(set(keys)) != len(keys) or not set(keys) <= _QUERY_KEYS:
        raise UnsupportedLock(f"git source query keys: {keys!r}")
    subdirectory = dict(pairs).get("subdirectory")
    try:
        repo = canonical_repo_url(url)
    except TreeError as exc:
        raise UnsupportedLock(f"git source URL in lock: {exc}") from exc
    return SourceId("git", url=repo, subdirectory=subdirectory, commit=commit)


def _git_from_direct_url(
    data: Mapping[str, object], vcs: dict[str, object]
) -> SourceId:
    url, commit = data.get("url"), vcs.get("commit_id")
    subdirectory = data.get("subdirectory")
    if vcs.get("vcs") != "git" or not isinstance(url, str):
        raise TreeError("direct_url.json: not git or no url")
    if not isinstance(commit, str) or not _COMMIT.fullmatch(commit):
        raise TreeError(f"direct_url.json: commit_id {commit!r}")
    if subdirectory is not None and not isinstance(subdirectory, str):
        raise TreeError("direct_url.json: subdirectory is not a string")
    return SourceId(
        "git",
        url=canonical_repo_url(url),
        subdirectory=subdirectory,
        commit=commit,
    )


def _directory_from_direct_url(
    data: Mapping[str, object], info: dict[str, object]
) -> SourceId:
    url, editable = data.get("url"), info.get("editable", False)
    if not isinstance(url, str) or not isinstance(editable, bool):
        raise TreeError(
            "direct_url.json: dir_info without url, or editable is not bool"
        )
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "file" or parts.netloc not in _FILE_HOSTS:
        raise TreeError(f"direct_url.json: not a host-less file URL: {url!r}")
    path = urllib.parse.unquote(parts.path)
    names = path.split("/")
    if not path.startswith("/") or any(n in ("", ".", "..") for n in names[1:]):
        raise TreeError(f"direct_url.json: path is not normalized: {path!r}")
    return SourceId("directory", path=path, editable=editable)
