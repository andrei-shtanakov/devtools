"""Журнал эпох доверия `approval-policy-source/v2/epochs.yaml` (спека §6.3).

Порядок эпох — позиция в списке; номер обязан ей равняться. Все эпохи,
кроме последней, закрыты (заполнены `last_confirmed`, `valid_until`,
`closed_reason`), последняя открыта. Единственная допустимая мутация —
атомарный переход: закрыть последнюю открытую и добавить следующую.
"""

from __future__ import annotations

import argparse
import datetime
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

if __package__ in (None, ""):
    # Запуск файлом (`python -I`: cwd не в sys.path): корень пиненого devtools
    # добавляется В КОНЕЦ sys.path, после stdlib, чтобы не затенять её.
    sys.path.append(str(Path(__file__).resolve().parent.parent))

import yaml  # noqa: E402

from governance.act_source import SourceError, parse_source  # noqa: E402
from governance.act_time import parse_ts  # noqa: E402

SCHEMA = "approval-policy-epochs/v1"
_CLOSING = ("last_confirmed", "valid_until", "closed_reason")


class JournalError(ValueError):
    """Журнал не читается или переход недопустим → `unavailable`."""


@dataclass(frozen=True)
class Epoch:
    """Одна эпоха доверия."""

    epoch: int
    anchor: str
    last_confirmed: str | None = None
    valid_until: str | None = None
    closed_reason: str | None = None

    @property
    def closed(self) -> bool:
        """Эпоха закрыта человеком."""
        return self.last_confirmed is not None


def _closing_values(raw: dict[str, object], position: int) -> list[str | None]:
    values = [raw.get(key) for key in _CLOSING]
    for key, value in zip(_CLOSING, values, strict=True):
        if isinstance(value, (datetime.datetime, datetime.date)):
            raise JournalError(
                f"epoch #{position}: {key} — YAML parsed it as a time; "
                "closing timestamps must be quoted ISO strings"
            )
    if any(v is not None for v in values) and not all(
        isinstance(v, str) and v for v in values
    ):
        raise JournalError(f"epoch #{position}: partially closed")
    valid_until = values[_CLOSING.index("valid_until")]
    if isinstance(valid_until, str):
        try:
            parse_ts(valid_until)
        except ValueError as exc:
            raise JournalError(
                f"epoch #{position}: valid_until {valid_until!r} is "
                "not an ISO timestamp with a time zone"
            ) from exc
    return [v if isinstance(v, str) else None for v in values]


def _epoch(raw: object, position: int) -> Epoch:
    if not isinstance(raw, dict) or set(raw) - {"epoch", "anchor", *_CLOSING}:
        raise JournalError(f"epoch #{position}: unknown form {raw!r}")
    number = raw.get("epoch")
    if type(number) is not int or number != position:
        raise JournalError(f"epoch #{position}: number {number!r} ≠ position (int)")
    anchor = raw.get("anchor")
    if not isinstance(anchor, str) or len(anchor) != 40:
        raise JournalError(f"epoch #{position}: anchor must be a full SHA")
    last_confirmed, valid_until, closed_reason = _closing_values(raw, position)
    return Epoch(position, anchor, last_confirmed, valid_until, closed_reason)


def parse_journal(text: str) -> tuple[Epoch, ...]:
    """Разбор и проверка формы журнала."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise JournalError(f"journal not parsed as YAML: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise JournalError(f"journal schema is not {SCHEMA}")
    raw = data.get("epochs")
    if not isinstance(raw, list) or not raw:
        raise JournalError("journal without epochs")
    epochs = tuple(_epoch(item, i) for i, item in enumerate(raw, start=1))
    if any(not e.closed for e in epochs[:-1]) or epochs[-1].closed:
        raise JournalError("exactly the last epoch must be open")
    return epochs


def check_transition(prev: tuple[Epoch, ...], new: tuple[Epoch, ...]) -> None:
    """Сверка новой версии журнала с прежней (CI и каждый потребитель).

    Предусловие: обе версии — результат `parse_journal` (непусты, форма
    проверена); нарушение предусловия — `JournalError`, не падение.
    """
    if not prev or not new:
        raise JournalError("transition check: journal without epochs")
    if new == prev:
        return
    if len(new) != len(prev) + 1 or new[: len(prev) - 1] != prev[:-1]:
        raise JournalError("only closing the last epoch + a new epoch is allowed")
    closed, last = new[len(prev) - 1], prev[-1]
    reopened = replace(
        closed, last_confirmed=None, valid_until=None, closed_reason=None
    )
    if reopened != last or not closed.closed:
        raise JournalError("a closing must change only the closing fields")
    if new[-1].closed:
        raise JournalError("the added epoch must be open")


class _BaseUnavailable(Exception):
    """BASE_SHA не разрешается в коммит."""


def _git(repo: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", repo, *args], capture_output=True, text=True, check=False
    )


def _blob(repo: str, rev: str, file: str) -> str | None:
    """Обычный файл (режим 100644) в коммите `rev`; `None` — его там нет.

    Симлинк или иной объект — `JournalError`: потребитель читает blob.
    """
    listing = _git(repo, "ls-tree", rev, "--", file)
    if listing.returncode != 0:
        raise JournalError(f"git ls-tree {rev}: {listing.stderr.strip()}")
    if not listing.stdout.strip():
        return None
    if not listing.stdout.startswith("100644 blob "):
        raise JournalError(f"{file} in {rev}: not a regular file")
    shown = _git(repo, "show", f"{rev}:{file}")
    if shown.returncode != 0:
        raise JournalError(f"git show {rev}:{file}: {shown.stderr.strip()}")
    return shown.stdout


def _head_blob(repo: str, file: str) -> str:
    text = _blob(repo, "HEAD", file)
    if text is None:
        raise JournalError(f"{file}: not in HEAD")
    return text


def _check_anchor(new: tuple[Epoch, ...], source_text: str) -> None:
    """Эпоха 1 обязана держать якорь BOOTSTRAP_ACTIVATION из source.env."""
    try:
        source = parse_source(source_text)
    except SourceError as exc:
        raise JournalError(f"source.env: {exc}") from exc
    if new[0].anchor != source.bootstrap_activation:
        raise JournalError("epochs[0].anchor ≠ BOOTSTRAP_ACTIVATION of source.env")


def check_head_against_base(
    base: str, file: str, source_env: str, repo: str = "."
) -> None:
    """Допустимость журнала в HEAD репо `repo` относительно коммита `base`."""
    if _git(repo, "rev-parse", "--git-dir").returncode != 0:
        raise JournalError(f"{repo}: not a git checkout")
    if _git(repo, "cat-file", "-e", f"{base}^{{commit}}").returncode != 0:
        raise _BaseUnavailable(base)
    prev_text = _blob(repo, base, file)
    new = parse_journal(_head_blob(repo, file))
    _check_anchor(new, _head_blob(repo, source_env))
    if prev_text is None:
        if len(new) != 1 or new[0].closed:
            raise JournalError("bootstrap: exactly one open epoch 1 is required")
        return
    check_transition(parse_journal(prev_text), new)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI: 0 допустимо, 1 недопустимо, 2 нет BASE_SHA / плохие аргументы."""
    parser = argparse.ArgumentParser(prog="act_epochs")
    parser.add_argument("--check-transition", metavar="BASE_SHA", required=True)
    parser.add_argument("--file", required=True)
    parser.add_argument("--source-env", required=True)
    parser.add_argument(
        "--repo", default=".", help="git checkout of df-trust (default: cwd)"
    )
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    try:
        check_head_against_base(
            args.check_transition, args.file, args.source_env, args.repo
        )
    except _BaseUnavailable:
        print(f"BASE_SHA {args.check_transition!r} is not a commit", file=sys.stderr)
        return 2
    except JournalError as exc:
        print(f"not allowed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
