"""Ops — единственная точка внешних эффектов runner'а (спека §5/§8).

``Ops`` — протокол, закрывающий ВЕСЬ набор внешних вызовов (git/gh/codex/
gate-check), которыми пользуется behaviour runner. ``RealOps`` — тонкая
subprocess-обёртка над ним: каждый метод строит одну команду и не принимает
решений runner'а (мерж/нет, готов ли бандл и т.п.). Обычно ответ разбирается
в примитив; исключение — fact-методы, которым нужен типизированный исход у
самого subprocess-вызова, пока `ABSENT` ещё можно отличить от `UNAVAILABLE`.
``FakeOps`` для тестов runner'а живёт в тестах runner'а, не здесь.
"""

from __future__ import annotations

import contextlib
import functools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, cast
from urllib.parse import quote

from governance import author_launch, bundle_dag, df_config
from governance import interview as _interview
from governance.act_git_rows import (
    FIRST_PARENT_LOG,
    FirstParentRows,
    parse_first_parent,
)
from governance.author_launch import AuthorCall, LaunchOutcome
from governance.brief_facts import (
    BriefFactsMixin,
    BriefPrFacts,
    DefaultBranch,
    PrComment,
)
from governance.brief_input import descriptor_source_blobs, descriptor_source_paths
from governance.decomposition_guard import DELIVERABLE_KINDS, node_id_counts
from governance.edge_check.author_rules import rules_for
from governance.facts import Fact, Outcome, unavailable

DEVTOOLS_ROOT = Path(__file__).resolve().parent.parent

#: строки `git status --porcelain`, которые грязью не считаются: служебный
#: `spec/.gitignore` пишет сам spec-runner и сам же его исключает из своих
#: гардов (spec-runner#96); только неотслеживаемый — правка отслеживаемого
#: остаётся грязью (devtools#770)
HARNESS_UNTRACKED = frozenset({"?? spec/.gitignore"})

_PR_URL_RE = re.compile(r"/pull/(\d+)")
_ISSUE_URL_RE = re.compile(r"/issues/(\d+)")
#: Форма `repo_slug` продукта: `owner/repo` по правилам имён GitHub — ничего,
#: что git принял бы за путь, схему или опцию.
_REPO_SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/(?!\.\.?$)[A-Za-z0-9_.-]+")
#: Окружение git снимка базы — только эти переменные (ревью d5): ни одной
#: `GIT_*` извне.
_SNAPSHOT_ENV_KEEP = (
    "PATH",
    "LANG",
    "LC_ALL",
    "TMPDIR",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
)
#: Fetch снимка: без тегов, без `FETCH_HEAD`, без отображения `remote.*.fetch`.
_SNAPSHOT_FETCH = (
    "fetch",
    "--quiet",
    "--no-tags",
    "--no-write-fetch-head",
    "--refmap=",
)


@dataclass(frozen=True)
class SnapshotRepo:
    """Изолированный снимок базы продукта (ревью d5, d6): временный каталог —
    bare-репозиторий `repo.git` (`objects/info/alternates` → объекты продукта;
    в продукт ничего не пишется) и пустой `home` процессов git снимка; SHA
    ветки базы и канонический URL источника."""

    git_dir: str
    sha: str
    url: str


#: Методы базовых `Ops`, которые `SnapshotOps` пропускает: только форджа (сеть,
#: `gh`), ни один не читает локальный клон (ревью d5, deny-by-default). Любой
#: другой метод — отказ.
SNAPSHOT_FORGE_METHODS = frozenset(
    {
        "brief_pr_fact",
        "find_pr",
        "pr_facts",
        "prs_containing_commit",
        "repo_file_fact",
        "policy_version_fact",
    }
)


#: Синонимы: разбор строк first-parent живёт в узком `act_git_rows`.
_FIRST_PARENT_LOG = FIRST_PARENT_LOG
_parse_first_parent = parse_first_parent
_REMOTE_BRANCH_HEAD_QUERY = (
    "query($o:String!,$n:String!,$q:String!){"
    "repository(owner:$o,name:$n){"
    "ref(qualifiedName:$q){target{oid}}}}"
)

#: Метка репо по точному имени (регистр значим): `label: null` при коде 0 и
#: без `errors` — установленное отсутствие (замер 2026-10-10, devtools#580).
_LABEL_QUERY = (
    "query($o:String!,$n:String!,$l:String!){"
    "repository(owner:$o,name:$n){label(name:$l){name}}}"
)

#: Факты закрытия PR (спека 2026-09-28 §4.1 п.3): ОДИН запрос несёт и
#: `state`, и хвост timeline — атомарно. REST `issues/<n>/events` отвергнут:
#: страницы по 30 от старых к новым и нет атомарности с `state`.
_PR_CLOSURE_QUERY = (
    "query($o:String!,$n:String!,$p:Int!){"
    "repository(owner:$o,name:$n){pullRequest(number:$p){state closedAt "
    "timelineItems(itemTypes:[CLOSED_EVENT,REOPENED_EVENT,"
    "HEAD_REF_DELETED_EVENT],last:3){nodes{__typename "
    "... on ClosedEvent{actor{login} createdAt} "
    "... on ReopenedEvent{actor{login} createdAt} "
    "... on HeadRefDeletedEvent{actor{login} createdAt}}}}}}"
)

#: Потолок `spec-runner verify --criteria`, с (#481 M-14). Измерение гоняет
#: селекторы в двух прогонах (спека оракула §4.3); час — запас на крупный
#: набор и медленную машину, а не оценка. Цель — превратить зависание в
#: названный отказ шага, а не прервать честно долгий замер.
CRITERIA_VERIFY_TIMEOUT_S = 3600

#: Код выхода `review-pr.sh`, означающий отказ БАРЬЕРА, а не сбой прибора.
#: Канон — контракт кодов в шапке `review-pr.sh` (devtools#258).
REVIEW_BARRIER_EXIT = 6

#: Текст стопа для автоматического контура. Одна формулировка на раннер и
#: `accept_pr`: два похожих текста разъехались бы, а вывод у них один.
#:
#: Названы ОБЕ причины, и это не многословие. Код 6 приходит от двух
#: независимых проверок, причём stop rule стоит ДО обращения к журналу
#: (оба — внутри `enforce_review_barrier` в `review-pr.sh`; номера строк
#: здесь не приводятся намеренно: они уже разъехались однажды при выносе
#: барьера в функцию) — значит барьер срабатывает и при
#: неисчерпанном бюджете, а на другой машине журнал вообще пуст (он
#: локальный, `$XDG_STATE_HOME`). Контур причину не различает: `Ops.review`
#: возвращает только код. Утверждать одну из двух как факт значило бы
#: постить в PR ложную причину — ровно тот дефект, ради которого код и
#: разведён с двойкой (находка ревью на devtools#275).
#:
#: Совет «повторите обычный запуск» намеренно отсутствует: журнал ключуется
#: по `slug#pr`, поэтому новая голова круга не открывает и повтор без
#: override отказал бы снова. Контур override не передаёт — барьер
#: существует, чтобы перерасход был решением владельца с названной причиной
#: (решение владельца 2026-09-20, devtools#258).
REVIEW_BARRIER_STOP = (
    "Review barrier: the budget is exhausted or the stop rule fired (the "
    "last review is an approve). An owner decision is required. To continue "
    'deliberately, run manually with --budget-override "<reason>"; the exact '
    "reason is in the stderr of the manual run."
)


def review_gh_config_dir() -> Path:
    """Профиль gh агента (ревью-контур, мерж, закрытие PR): env
    `REVIEW_GH_CONFIG_DIR`, иначе `accounts.agent_gh_config_dir` конфига
    DarkFactory — тот же порядок, что у `review-pr.sh`. Конфиг читается при
    каждом вызове; битый — `df_config.ConfigError`."""
    return df_config.agent_gh_config_dir()


def review_login() -> str:
    """Учётка, от которой публикуется ревью флота: env `REVIEW_LOGIN`, иначе
    `accounts.agent` конфига DarkFactory (порядок `review-pr.sh`).

    Одно определение на весь слой: логин нужен и `latest_review_body`
    (чьё ревью искать), и вызывающему — чтобы отличить ревью
    ревью-контура от человеческого. Два хардкода разъехались бы молча.
    """
    return df_config.agent_login()


class Ops(Protocol):
    """Протокол внешних эффектов (спека §5/§8) — сигнатуры дословны."""

    def ensure_branch(self, target_dir: str, branch: str) -> None: ...

    def is_dirty(self, target_dir: str) -> bool: ...

    def dirty_paths(self, target_dir: str) -> list[str]: ...

    def current_branch(self, target_dir: str) -> str | None: ...

    def materialize_pr_head(self, target_dir: str, pr: int, sha: str) -> str: ...

    def changed_paths(
        self, target_dir: str, base_branch: str
    ) -> tuple[str, list[str]]: ...

    def head_sha(self, target_dir: str, branch: str) -> str: ...

    def push_branch(self, target_dir: str, branch: str) -> None: ...

    def checkout_and_pull(self, target_dir: str, branch: str) -> None: ...

    def fetch_branch(self, target_dir: str, branch: str) -> bool: ...

    def switch_to(self, target_dir: str, branch: str, start_point: str) -> None: ...

    def is_ancestor(self, target_dir: str, sha: str, ref: str) -> bool | None: ...

    def find_pr(
        self, repo_slug: str, branch: str, *, any_state: bool = False
    ) -> int | None: ...

    def prs_by_head_prefix(self, repo_slug: str, branch_prefix: str) -> list[dict]: ...

    def edit_pr(
        self, target_dir: str, repo_slug: str, pr: int, title: str, body: str
    ) -> None: ...

    def create_pr(
        self,
        target_dir: str,
        repo_slug: str,
        branch: str,
        title: str,
        body: str,
        label: str,
        *,
        draft: bool = False,
        base: str | None = None,
    ) -> int: ...

    def create_draft_pr(
        self,
        target_dir: str,
        repo_slug: str,
        branch: str,
        title: str,
        body: str,
        label: str,
    ) -> int: ...

    def criteria_verify(
        self, target_dir: str, request_path: str
    ) -> tuple[int, str]: ...

    def charter_codes_elsewhere(
        self, target_dir: str, repo_slug: str, base_ref: str, own_ws: str
    ) -> dict[str, str]: ...

    def review(
        self, repo_name: str, pr: int, *, target_dir: str | None = None
    ) -> int: ...

    def latest_review_body(self, repo_slug: str, pr: int) -> str | None: ...

    def file_exists_at(self, target_dir: str, head: str, path: str) -> bool: ...

    def pr_facts(self, repo_slug: str, pr: int) -> dict: ...

    def workflow_files(self, repo_slug: str, ref: str) -> list[str] | None: ...

    def pr_closure(self, repo_slug: str, pr: int) -> dict | None: ...

    def agent_login(self) -> str | None: ...

    def caller_login(self) -> str | None: ...

    def unresolved_threads(self, repo_slug: str, pr: int) -> bool | None: ...

    def pr_reviews(self, repo_slug: str, pr: int) -> list[dict] | None: ...

    def publish_review(
        self, repo_slug: str, pr: int, *, event: str, body: str, marker: str
    ) -> bool: ...

    def merge(
        self,
        repo_name: str,
        pr: int,
        sha: str,
        base: str | None = None,
        *,
        target_dir: str | None = None,
    ) -> int: ...

    def human_merge(
        self, repo_name: str, pr: int, sha: str, *, target_dir: str | None = None
    ) -> int: ...

    def close_pr(self, repo_slug: str, pr: int, comment: str) -> bool: ...

    def mark_ready(self, repo_slug: str, pr: int) -> bool: ...

    def spec_runner(self, target_dir: str, args: list[str]) -> int: ...

    def remote_branch_head_fact(self, repo_slug: str, branch: str) -> Fact[str]: ...

    def local_branch_head_fact(self, target_dir: str, branch: str) -> Fact[str]: ...

    def policy_version_fact(
        self, repo_slug: str, branch: str, path: str
    ) -> Fact[str]: ...

    def repo_file_fact(self, repo_slug: str, sha: str, path: str) -> Fact[str]: ...

    def pr_body_fact(self, repo_slug: str, pr: int) -> Fact[str]: ...

    # Факты brief-маршрута (спека need-stage §11.4.6, `governance/brief_facts.py`).
    def brief_pr_fact(self, repo_slug: str, pr: int) -> Fact[BriefPrFacts]: ...

    def find_brief_pr_fact(self, repo_slug: str, head_ref: str) -> Fact[list[int]]: ...

    def default_branch_fact(self, repo_slug: str) -> Fact[DefaultBranch]: ...

    def label_fact(self, repo_slug: str, name: str) -> Fact[bool]: ...

    def pr_comments_fact(self, repo_slug: str, pr: int) -> Fact[list[PrComment]]: ...

    def policy_version_fact_at(
        self, repo_slug: str, ref: str, path: str, sha: str
    ) -> Fact[bool]: ...

    def compare_files_fact(
        self, repo_slug: str, base: str, head: str
    ) -> Fact[tuple[tuple[str, str], ...]]: ...

    def delete_remote_branch(self, repo_slug: str, branch: str) -> bool: ...

    def delete_local_branch(self, target_dir: str, branch: str) -> bool: ...

    def comment(self, repo_slug: str, pr: int, body: str) -> None: ...

    def author(
        self,
        call: AuthorCall,
        kind: str,
        subject: str,
        brief_context: dict[str, object] | None = None,
    ) -> LaunchOutcome | int: ...

    def author_disp(
        self,
        target_dir: str,
        task: str,
        config_path: str,
        slug: str,
        resume: bool = False,
    ) -> LaunchOutcome | int: ...

    def discovery_start(
        self,
        frame: str,
        target: str,
        traces_to: str | None,
        upstream_path: str | None,
        cwd: str,
        *,
        session_id: str | None = None,
        lock_fd: int | None = None,
    ) -> _interview.DiscoveryReply: ...

    def discovery_status(
        self, session_id: str, cwd: str, *, lock_fd: int | None = None
    ) -> _interview.DiscoveryReply: ...

    def discovery_brief(
        self, session_id: str, out_path: str, cwd: str, *, lock_fd: int | None = None
    ) -> _interview.DiscoveryReply: ...

    def discovery_approve(
        self,
        brief_path: str,
        repo: str,
        pr: int,
        path: str,
        cwd: str,
        *,
        lock_fd: int | None = None,
    ) -> _interview.DiscoveryReply: ...

    def commit_paths(
        self,
        target_dir: str,
        paths: list[str],
        message: str,
        force_paths: tuple[str, ...] = (),
    ) -> None: ...

    def gate_check_s8(
        self,
        target_dir: str,
        bundle_dir: str,
        profile: str,
        *,
        act_mode: str,
        node_status: str | None = None,
    ) -> tuple[int, str]: ...

    def gate_snapshot_digest(
        self, target_dir: str, bundle_dir: str, *, candidate: bool
    ) -> tuple[int, str]: ...

    def collect_gate_verdicts(self, target_dir: str, dest: str) -> bool: ...

    def gate_check_candidate(
        self,
        target_dir: str,
        bundle_dir: str,
        profile: str,
        *,
        act_mode: str,
        node_status: str | None = None,
    ) -> tuple[int, str]: ...

    def edge_check_level(
        self, state: object, run_dir: Path, wave: int, profile_path: Path
    ) -> object: ...

    def create_issue(
        self,
        repo_slug: str,
        title: str,
        body: str,
        *,
        labels: tuple[str, ...] = ("inbox",),
    ) -> int: ...

    def find_issue(
        self,
        repo_slug: str,
        body_prefix: str,
        *,
        labels: tuple[str, ...] = ("inbox",),
        state: str = "open",
        author: str | None = None,
    ) -> int | None: ...

    def issue_state(self, repo_slug: str, number: int) -> str | None: ...

    def last_commit_touching(self, target_dir: str, rel_path: str) -> str | None: ...

    def prs_containing_commit(self, repo_slug: str, sha: str) -> list[dict]: ...

    def rev_parse(self, target_dir: str, ref: str) -> str | None: ...

    def blob_in_commit(
        self, target_dir: str, sha: str, rel_path: str
    ) -> str | None: ...

    def commit_parent(self, target_dir: str, sha: str) -> str | None: ...

    def show_file(self, target_dir: str, ref: str, path: str) -> str | None: ...

    def commit_files(self, target_dir: str, sha: str) -> list[str] | None: ...

    def show_file_bytes(self, target_dir: str, ref: str, path: str) -> bytes | None: ...

    def show_repo_file_bytes(
        self, repo_slug: str, ref: str, path: str
    ) -> bytes | None: ...

    def show_file_for_carry(
        self, target_dir: str, ref: str, path: str
    ) -> str | None: ...

    def first_parent_changes(
        self, target_dir: str, ref: str
    ) -> FirstParentRows | None: ...

    def snapshot_open(
        self, target_dir: str, repo_slug: str, branch: str
    ) -> Fact[SnapshotRepo]: ...

    def snapshot_reader(self, repo: SnapshotRepo) -> Ops: ...

    def snapshot_close(self, repo: SnapshotRepo) -> None: ...


class SnapshotOps:
    """`Ops` поверх снимка, deny-by-default: пять методов git — из временного
    репозитория снимка с изолированным окружением (`target_dir` вызова не
    используется), методы форджи из `SNAPSHOT_FORGE_METHODS` — базовых `Ops`;
    любой другой метод — `AttributeError`: новое чтение git внутри проверки
    допуска падает громко, а не читает клон."""

    def __init__(self, base: RealOps, repo: SnapshotRepo) -> None:
        self._base, self.repo = base, repo

    def __getattr__(self, name: str) -> object:
        if name in SNAPSHOT_FORGE_METHODS:
            return getattr(self._base, name)
        raise AttributeError(
            f"SnapshotOps: method {name!r} is not allowed inside the admission "
            "check (deny-by-default: git only from the snapshot, anything else "
            "is the forge from the allowlist)"
        )

    def _git(self, *args: str, text: bool = True) -> subprocess.CompletedProcess:
        return self._base._snapshot_git(self.repo.git_dir, *args, text=text)

    def first_parent_changes(self, target_dir: str, ref: str) -> FirstParentRows | None:
        """First-parent `ref` из снимка (как `RealOps.first_parent_changes`)."""
        done = self._git(*_FIRST_PARENT_LOG, ref)
        return _parse_first_parent(done.stdout) if done.returncode == 0 else None

    def show_file(self, target_dir: str, ref: str, path: str) -> str | None:
        """`git show <ref>:<path>` из снимка."""
        done = self._git("show", f"{ref}:{path}")
        return done.stdout if done.returncode == 0 else None

    def show_file_bytes(self, target_dir: str, ref: str, path: str) -> bytes | None:
        """`git show <ref>:<path>` из снимка, точные байты."""
        done = self._git("show", f"{ref}:{path}", text=False)
        return done.stdout if done.returncode == 0 else None

    def rev_parse(self, target_dir: str, ref: str) -> str | None:
        """SHA ссылки в снимке; `None` — нет."""
        done = self._git("rev-parse", "--verify", "--quiet", ref)
        return done.stdout.strip() or None

    def fetch_branch(self, target_dir: str, branch: str) -> bool:
        """Догрузка ref'а (голова squash-PR `refs/pull/N/head`) — в снимок, тем
        же изолированным fetch из канонического источника."""
        ref = branch if branch.startswith("refs/") else f"refs/heads/{branch}"
        done = self._git(
            *_SNAPSHOT_FETCH,
            self.repo.url,
            f"+{ref}:refs/snap/extra/{uuid.uuid4().hex}",
        )
        return done.returncode == 0


def _closure_event(node: object) -> tuple[str, str, str] | None:
    """(тип, актор, время) события timeline; None — форма не та."""
    if not isinstance(node, dict):
        return None
    actor = node.get("actor")
    login = actor.get("login") if isinstance(actor, dict) else None
    kind, at = node.get("__typename"), node.get("createdAt")
    if not (isinstance(kind, str) and isinstance(login, str) and isinstance(at, str)):
        return None
    if not (kind and login and at):
        return None
    return kind, login, at


def _closure_from_timeline(state: object, nodes: object) -> dict | None:
    """Факты закрытия из хвоста timeline; None — факт не установлен.

    Последнее из Closed/Reopened обязано быть `ClosedEvent`, иначе PR
    переоткрыт (или закрытия в хвосте нет) — None. Событие без актора
    (удалённая учётка) тоже None: «кто закрыл» — предмет гейта, и
    неизвестное значение читается fail-closed.

    `head_deleted_first` — признак закрытия удалением ветки (спека §8):
    соседнее с закрытием `HeadRefDeletedEvent` того же актора раньше или
    в ту же секунду. GitHub пишет оба события одним действием, и их
    порядок внутри секунды не гарантирован — поэтому смотрится и сосед
    после, но только при равном времени.
    """
    if not isinstance(nodes, list) or not isinstance(state, str):
        return None
    events = [_closure_event(node) for node in nodes]
    if any(event is None for event in events):
        return None
    typed = [event for event in events if event is not None]
    marks = [
        i
        for i, (kind, _, _) in enumerate(typed)
        if kind in ("ClosedEvent", "ReopenedEvent")
    ]
    if not marks or typed[marks[-1]][0] != "ClosedEvent":
        return None
    i = marks[-1]
    _, closed_by, closed_at = typed[i]
    head_deleted_first = any(
        typed[j][0] == "HeadRefDeletedEvent"
        and typed[j][1] == closed_by
        and (typed[j][2] <= closed_at if j < i else typed[j][2] == closed_at)
        for j in (i - 1, i + 1)
        if 0 <= j < len(typed)
    )
    return {
        "state": state,
        "closed_by": closed_by,
        "closed_at": closed_at,
        "head_deleted_first": head_deleted_first,
    }


def _gh_user_login(env: dict[str, str] | None) -> str | None:
    """`gh api user --jq .login` в данном окружении; None — не узнать."""
    try:
        done = subprocess.run(
            ["gh", "api", "user", "--jq", ".login"],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
    except OSError:
        return None
    login = done.stdout.strip()
    return login if done.returncode == 0 and login else None


#: Харнесс операторского слоя → адаптер disputatio (`composition.py`).
_DISP_ADAPTERS = {"claude": "claude_code", "codex": "codex"}


def edge_check_model() -> str:
    """Модель ревьюера edge-check: в test — `[harness].model` при claude.

    Edge-check всегда claude; иначе (strict, нет файла, `[harness].author` не
    claude) — прежний `coordinator.DEFAULT_MODEL`."""
    from governance.edge_check.coordinator import DEFAULT_MODEL

    if author_launch.config_mode() != "test":
        return DEFAULT_MODEL
    cfg = df_config.load()
    if cfg.author_harness != "claude" or not cfg.author_model:
        return DEFAULT_MODEL
    return cfg.author_model


def disp_agent(role: str) -> tuple[str, str]:
    """(adapter, model) для `[agents.<role>]` конфига пайплайна disputatio.

    Живой прогон 2026-09-15 (spec-runner#480): сосед отверг конфиг с пустыми
    секциями — `adapter` и `model` обязательны (SPEC-002 §3.2). Источник — тот
    же харнесс-слой, что у авторинга и ревью: author ← AUTHOR_*, reviewer ←
    REVIEW_*. Дефолт модели есть только у claude (как у авторского вызова); у
    codex его нет — без модели отказ, а не выдуманное имя.
    """
    prefix = {"author": "AUTHOR", "reviewer": "REVIEW"}[role]
    try:
        harness, model = author_launch.harness_for(prefix)
    except df_config.ConfigError as exc:
        raise ValueError(f"DarkFactory config: {exc}") from exc
    if harness not in _DISP_ADAPTERS:
        raise ValueError(f"unknown {prefix}_HARNESS: {harness!r} (claude|codex)")
    if not model:
        if harness != "claude":
            raise ValueError(
                f"{prefix}_MODEL is required for {harness}: disputatio requires "
                f"agents.{role}.model, codex has no default"
            )
        model = author_launch.DEFAULT_CLAUDE_MODEL
    return _DISP_ADAPTERS[harness], model


# Канонические имена файлов бандла (зеркало runner._AUTHOR_STEPS) и DSL-правила
# гейта для промпта авторинга. Держим в ops: промпт — часть точной команды.
_AUTHOR_FILENAMES = {
    "charter": "00-charter.md",
    "requirements": "10-requirements.md",
    "behaviour-spec": "15-behaviour-spec.md",
    "design": "20-design.md",
    "acceptance": "25-acceptance.md",
    "decomposition": "30-decomposition.md",
}
#: Закрытый словарь видов результата ВЫВОДИТСЯ из гварда, а не
#: пересказывается здесь второй редакцией: пересказ дрейфует молча, и
#: промпт продолжал бы предлагать вид, который гвард уже отверг, —
#: автор получал бы отказ за то, что сделал ровно как написано.
_KINDS_ALT = "|".join(DELIVERABLE_KINDS)
_KINDS_LIST = ", ".join(f"`{_kind}`" for _kind in DELIVERABLE_KINDS)

_AUTHOR_DSL = {
    "charter": (
        "YAML frontmatter (required): spec_stage: charter, status: draft, "
        "owner_role: product. The `schema` key, if written, is the charter "
        "grammar version: `schema: 1` — never `schema: charter` and no "
        "`schema_version` (do not copy the discovery files' header). "
        "Every item that carries an id — goals G-NN, "
        "personas P-NN, jobs J-NN, functional FR-NN, non-functional "
        "NFR-NN, constraints CON-NN, success metrics M-NN, out-of-scope "
        "OUT-NN, risks RK-NN, open questions Q-NN — MUST be DEFINED "
        "exactly once as a heading `#### <ID>: <title>`, with its prose "
        "below the heading. That heading is the item's ADDRESS: the "
        "decomposition node references charter items as `charter#CON-01`, "
        "and constraints, success metrics and out-of-scope items have no "
        "other node in the bundle to be addressed from — their classes "
        "exist nowhere downstream. Mentions of an id elsewhere in the "
        "document stay prose and MUST NOT be headings: a second "
        "`#### <ID>` for the same id is a second definition, and every "
        "reference to that id is then rejected as ambiguous."
    ),
    "requirements": (
        "YAML frontmatter (required): spec_stage: requirements, status: "
        "draft, owner_role: product, traces_to: [charter], upstream_hashes: "
        '{charter: "<hash>"} where <hash> is the output of '
        "`git hash-object <bundle_dir>/00-charter.md`. Every functional "
        "requirement MUST be a heading `#### FR-NN: <title>` followed by a "
        "`**Priority**: Must` (or Should) line. Non-functional requirements "
        "use `#### NFR-NN: <title>` followed by the same `**Priority**: Must` "
        "(or Should) line. Use FR-/NFR- ids consistently "
        "everywhere, including any traceability matrices. Every open "
        "question MUST be a bullet `- **Q-NN · owner_role: <role> · "
        "blocking: true|false.** <text>`; architect-level questions use "
        "owner_role: architects and are the design stage's input set."
    ),
    "behaviour-spec": (
        "YAML frontmatter (required): spec_stage: behaviour-spec, status: "
        "draft, owner_role: product, traces_to: [requirements], "
        'upstream_hashes: {requirements: "<hash>"} where <hash> is the '
        "output of `git hash-object <bundle_dir>/10-requirements.md`. Every "
        "scenario MUST be a heading `#### BEH-NN: <title>` and contain a "
        "line `` `traces: [FR-NN, ...]` `` (ids must exist in requirements) "
        "and a line `- **checked_by**: `status: planned` `kind: "
        "<atp|contract|integration|e2e|manual>` `owner: qa` `target: <test "
        "path>``; a non-manual target is a runner test file (pytest: .py), "
        "a document to read (.md and the like) is kind: manual. Use BEH-/FR- ids consistently everywhere, including any "
        "traceability matrices."
    ),
    "design": (
        "YAML frontmatter (required): spec_stage: design, status: draft, "
        "owner_role: architects, traces_to: [requirements, behaviour-spec], "
        'upstream_hashes: {requirements: "<hash10>", behaviour-spec: '
        '"<hash15>"} where <hash10> and <hash15> are the outputs of '
        "`git hash-object <bundle_dir>/10-requirements.md` and "
        "`git hash-object <bundle_dir>/15-behaviour-spec.md` respectively. "
        "The document MUST contain these sections: Резолюции открытых "
        "вопросов, Механика, Рамки red-дизайна, Карта затрагиваемых "
        "модулей, Вне объёма. Резолюции открытых вопросов: every "
        "architect-level open question from 10-requirements.md (bullets "
        "`- **Q-NN · owner_role: architects · blocking: true|false.** "
        "<text>`) MUST appear exactly once as a heading `#### Q-NN · "
        "owner_role: architects · resolution: resolved|deferred` followed "
        "by a justification paragraph bounded by the product decisions "
        "already made in requirements; resolution: deferred MUST be "
        "followed by a line `reason: <named reason>`. If the input set is "
        "empty, the document MUST instead carry the exact line "
        "`Открытых архитектурных вопросов нет (входной набор пуст)`. "
        "Механика: точки врезки (модуль/функция), формы инвокаций, формы "
        "коммитов/эвиденции — what requirements deliberately left "
        "unspecified. Рамки red-дизайна: for measurement/artifact/boundary "
        "tasks, what the red test MUST verify live and what it MUST NOT "
        "assert (file existence etc). Карта затрагиваемых модулей: files/"
        "subsystems the implementation will touch — input for the future "
        "decomposition stage. Вне объёма: what design deliberately leaves "
        "to the implementer. Forbidden: do not reopen product decisions "
        "already made in requirements; do not write line-by-line code "
        "(that is the implementer's job under TDD); do not create new "
        "Q-* without owner_role."
    ),
    "acceptance": (
        "YAML frontmatter (required): spec_stage: acceptance, "
        "status: draft, owner_role: qa, traces_to: [requirements, "
        'behaviour-spec], upstream_hashes: {requirements: "<hash10>", '
        'behaviour-spec: "<hash15>"} where <hash10> and <hash15> are '
        "the outputs of `git hash-object <bundle_dir>/10-requirements.md` "
        "and `git hash-object <bundle_dir>/15-behaviour-spec.md`. "
        "The document MUST contain these sections: Критерии приёмки, "
        "Инварианты покрытия, Порог приёмки, Вне объёма. Критерии "
        "приёмки: every criterion is a heading exactly `#### AC-NN: "
        "<title> · verification: test|manual|metric` followed by "
        "metadata lines `traces: [FR-…|NFR-…]` (>=1, ids from "
        "10-requirements.md, both classes are legal) and `scenarios: "
        "[BEH-…]` (REQUIRED for verification: test — the criterion is "
        "proven by those green scenarios; optional otherwise), then a "
        "prose paragraph naming the observable sign of fulfilment. "
        "verification: manual — the prose MUST name what a human "
        "observes; verification: metric — the prose MUST name the "
        "SOURCE of the number (artifact or named constant), never "
        "hard-code the number in the criterion. Every Must-priority "
        "requirement (FR and NFR alike) MUST be covered by at least one "
        "AC; Should is at qa's discretion. Every BEH-NN scenario of "
        "15-behaviour-spec.md MUST be listed in `scenarios:` of at least "
        "one AC that is not Won't — the gate rejects an orphan scenario "
        "(GC-ORPHAN). Scenarios of Should- or Could-priority requirements "
        "go into a separate AC with `verification: test` whose `traces:` "
        "name only Should/Could FR/NFR ids from 10-requirements.md (an "
        "AC's priority is the highest of its traces, so tracing any Must "
        "requirement makes it a Must criterion that stops closure while "
        "its scenarios are not green; an AC tracing only Won't "
        "requirements covers no scenario); that AC is NOT listed in "
        "«Порог приёмки», and because the default threshold is all test "
        "ACs, «Порог приёмки» MUST then enumerate its ACs explicitly. A "
        "scenario of deferred scope takes the priority of the FR/NFR it "
        "traces: if that requirement is Won't, the scenario is Won't and "
        "needs no AC; if it is Should/Could, it goes into the separate AC "
        "above. Must requirements stay in the threshold even when their "
        "criterion depends on an open Q-NN. "
        "If the input set "
        "of Must requirements is empty, the document MUST instead carry "
        "the exact line `Must-требований во входном наборе нет`. "
        "Порог приёмки: which ACs must hold before the workstream is "
        "declared delivered (default: all with verification: test; "
        "manual/metric — by enumeration). Вне объёма: what is "
        "deliberately not an acceptance criterion. Forbidden: do not "
        "migrate the charter's AC numbering (this node is the single "
        "source of acceptance, authored fresh from requirements/"
        "behaviour); do not invent FR/NFR/BEH ids; do not restate "
        "requirements as criteria without an observable sign."
    ),
    "decomposition": (
        "YAML frontmatter (required): spec_stage: decomposition, "
        "dt_contract_version: 2, "
        "status: draft, owner_role: tech-lead, traces_to: [design, acceptance], "
        'upstream_hashes: {design: "<hash20>", acceptance: "<hash25>"} where '
        "<hash20> and <hash25> are the outputs of `git hash-object "
        "<bundle_dir>/20-design.md` and `git hash-object "
        "<bundle_dir>/25-acceptance.md`. "
        "The document MUST contain these sections: Задачи, Инварианты "
        "графа, Порядок и параллельность, Вне объёма. Задачи: every task "
        "is a heading exactly `#### DT-NN: <title> · type: "
        "implement|verify · owner: <role>` followed by metadata lines "
        "`scenarios: [BEH-…]` (>=1, BEH ids from 15-behaviour-spec.md), "
        "`depends_on: [DT-…]` (may be empty list; these edges are the "
        "single source of truth for EXECUTION ordering, and every DT "
        "MUST be declared in the document AFTER all DTs it depends_on — "
        "topological declaration order), `delivered_by: [DT-…]` "
        "(REQUIRED for type: verify, FORBIDDEN for type: implement), "
        "`parallel_group: <name|solo>`, "
        "`delivers:` (REQUIRED under dt_contract_version: 2 — see below), "
        "then a prose paragraph (subject, "
        "boundaries). `delivers:` is a block YAML list declaring what this "
        "task DELIVERS, and it is the ONLY channel by which a deliverable "
        "reaches the executor: DT prose is not substituted into the "
        "executor prompt at all, so a result stated only in prose does not "
        "exist for them. Each entry has `id: DEL-NN` (this exact form; it "
        "is the stable key the task and the checklist refer to), "
        f"`kind: <one of {_KINDS_ALT}>` (CLOSED "
        f"vocabulary: {_KINDS_LIST}; "
        "an open one would make the kind any word the author found "
        'fitting), `statement: "<observable result>"` and '
        "`sources: [<node>#<id>, …]`. The statement MUST describe an "
        "OBSERVABLE RESULT, not an action of yours and not the mere "
        "existence of a file: `id` and `kind` let others refer to the "
        "result but say nothing about what confirms it. It MUST be a "
        "SINGLE LINE (no YAML block scalars `|`/`>`): the obligation "
        "reaches the executor as ONE checklist line, and a multi-line "
        "statement would tear that line in two. Each `sources` "
        "entry MUST resolve INSIDE the bundle (`acceptance#AC-07`, "
        "`design#Q-03`, `behaviour-spec#BEH-01`): line numbers and heading "
        "text are NOT identifiers, because both change under editing and a "
        "reference must survive editing. An id is DEFINED only by a "
        "`#### <ID>` heading in the file of the node named before `#`: an "
        "id in a list bullet (`- A-01: …`) or mentioned in prose is NOT a "
        "definition, and an id defined in one node MUST NOT be prefixed "
        "with another node's name (`requirements#CON-01` for an id defined "
        "in the charter is unresolvable). You cannot edit other nodes: if "
        "the item you rely on has no defined id, cite the closest defined "
        "id of the node that holds it. `covered_by: BEH-NN` is "
        "OPTIONAL and declares that an EXISTING checklist item already "
        "closes this result, so no duplicate item is created; it MUST name "
        "a scenario of THIS DT (one listed in its own `scenarios`), and it "
        "is the ONLY way to declare that link — a matching path or similar "
        "wording is a guess, not a declaration. DEL ids MUST be unique "
        "across the whole bundle. `restates: DEL-NN` is OPTIONAL and declares "
        "that this deliverable REPEATS an obligation a PRECEDING task "
        "already carries — the case where the same requirement appears in "
        "two tasks of one workstream and one of them has already "
        "implemented it. Rules: the target MUST be declared by ANOTHER DT; "
        "that DT MUST be in the transitive closure of THIS task's "
        "depends_on (without the edge «already done» is not guaranteed — "
        "the tasks may run in parallel); and the reference MUST point at "
        "the ORIGINAL obligation, NOT a chain (a target that itself "
        "declares restates is rejected, because a chain names the "
        "middleman instead of the task where the work was done). "
        "`restates` means the SAME obligation repeated: an extension or a "
        "new constraint is its own deliverable with its own id. Whether "
        "two statements really are the same obligation is a question of "
        "MEANING — review judges it; never infer a repeat from similar "
        "wording or a matching path. The bridge renders a restated "
        "deliverable as a CHECK naming the earlier task, not as a claim "
        "that the work is done. `delivers: []` is legitimate and means, "
        "explicitly, «this task declares no deliverables» — write it when "
        "that is true rather than omitting the key. `tdd_waiver: <class> · sanction: <id>` is OPTIONAL "
        "and declares, machine-readably, that honest baseline RED is "
        "impossible for this task; the ONLY accepted class today is "
        "`characterisation` (characterisation coverage of behaviour "
        "already delivered), and the sanction MUST name a real owner "
        "decision in one of exactly two machine-checkable forms: "
        "`batch-approve-<YYYY-MM-DD>` (a dated owner decision; the "
        "date must be a REAL calendar date) or `<repo>#<номер>` "
        "(a PR or issue reference, e.g. `spec-runner#425`). Free "
        "text is rejected: a sanction that accepts any wording is "
        "decoration. Declare it AT MOST ONCE per DT, only on type: "
        "implement, and only on a DT that HAS depends_on — a task with no "
        "dependencies has nothing that could have delivered the behaviour, "
        "so honest RED is precisely what is possible there. NEVER express "
        "a waiver in prose alone: DT prose is not substituted into the "
        "executor prompt at all, so a waiver stated in prose does not "
        "exist for the executor, and it is never inferred from wording. "
        "`negative_control: <selector>` is REQUIRED on every DT that "
        "declares `tdd_waiver` and FORBIDDEN on every other DT: it names "
        "the ONE test node id (`file::test`, one token, no spaces) that "
        "the implementer's NEGATIVE-CONTROL PATCH must turn red — the "
        "test lives in a file THIS DT owns through the checked_by of its "
        "own scenarios (a selector in another DT's file is rejected). "
        "spec-runner refuses a waived task that carries no control, so a "
        "waiver without it would deliver a task that never runs. You do "
        "NOT write the patch path: the bridge derives it from the task "
        "number (`spec/negative-controls/<ws-id>/TASK-NNN.patch`), and "
        "the implementer commits the patch there together with the work. "
        "`verifies: [<selector>, …]` (also acceptable as a block "
        "YAML list under the same key, one `- <selector>` per line) is "
        "RECOMMENDED for type: verify when the observation group spans "
        "files edited by OTHER DTs (omitting it is legacy-compatible — a "
        "non-blocking form recommendation, not a delivery failure) and "
        "FORBIDDEN for type: implement. checked_by (carried by scenarios) "
        "remains the single source of EDITING ownership. Verifies entries "
        "reach spec-runner as declared: use either a "
        "runner node id or a bare project test file ONLY when the resolved "
        "adapter supports file targets. A kind: manual checked_by target "
        "names a human-observed document and MUST NOT be listed in verifies; "
        "directories, globs and non-test files are not selectors. "
        "verifies grants "
        "NO exemption from the single-owner invariant, in any form — "
        "single-owner is decided EXCLUSIVELY by checked_by (via scenarios) "
        "and never looks at verifies at all; list in verifies ONLY "
        "selectors for files this DT does not itself edit (owned by other "
        "DTs) — a file this "
        "DT covers via its own checked_by is a single-owner claim like any "
        "other, unaffected by whether it also appears in verifies "
        "(ownership always beats observation). Three invariants, ALL "
        "fatal — (1) and (2) on the content of verifies, (3) on the OWN "
        "scenarios of a type: verify DT: (1) FATAL graph invariant (same rule as "
        "delivered_by): "
        "IF a file in verifies is owned (via checked_by) by some DT in the "
        "bundle, that owning DT MUST be in the transitive closure of THIS "
        "task's OWN depends_on — direct or transitive; if the owning DT is "
        "not reachable through depends_on, add an edge to it (or to a DT "
        "that transitively reaches it) — an owner outside the closure is a "
        "graph error and stops delivery. (2) FATAL orphan invariant: "
        "a file in verifies that matches NO checked_by target anywhere in "
        "the bundle (a typo or an orphaned path) is a graph error at the "
        "gate and stops delivery too; give that file to the implementing "
        "task through the checked_by of its scenario, or remove it from "
        "verifies. (3) FATAL: a type: verify DT runs EXISTING tests and "
        "writes no files — every executable (non-manual) checked_by target "
        "of its OWN scenarios MUST already exist in the target repo; a test "
        "file that does not exist yet belongs to a type: implement DT (it "
        "writes the test), and the verify DT may list it in verifies; a "
        "verify DT keeps at least one scenario (e.g. kind: manual) or is "
        "removed (devtools#833). Every executable checked_by target is a test file "
        "of the runner (pytest: .py); a document (.md and the like) is "
        "kind: manual. Every BEH-* "
        "of the bundle "
        "MUST be covered by exactly one DT (no gaps, no duplicates). "
        "delivered_by "
        "MUST be a subset of the transitive closure of depends_on. checked_by "
        "target files of different DTs MUST NOT intersect (single owner "
        "per test file). The graph MUST be acyclic; do NOT add an "
        "artificial linear chain — only real dependencies. Only a task "
        "that depends on members of TWO OR MORE other parallel_groups "
        "(it merges them) MUST depend on ALL sink tasks of EACH such "
        "group; a point edge into a single foreign group is legitimate "
        "and requires no extra edges. Порядок и параллельность: which groups may "
        "run concurrently (operator documentation). Вне объёма: what is "
        "deliberately not decomposed. Forbidden: do not invent BEH ids; "
        "do not reopen design decisions; do not write implementation "
        "code. verify-first is DELIVERED (spec-runner#367 closed): tasks "
        "with type: verify are welcome where behaviour is already "
        "delivered by their delivered_by dependencies — the bridge "
        "renders them as verify_first tasks (live run of the declared "
        "group first; green means no red authoring is bought)."
    ),
}


def bundle_node_index(bundle_root: Path) -> dict[str, dict[str, int]]:
    """Узел бандла → его id с КРАТНОСТЬЮ определения (`node_id_counts`).

    Единственный вычислитель индекса целей `sources`: его зовут и гейт
    GC-DT-CONTRACT (`runner`), и промпт автора decomposition — иначе
    промпт назвал бы автору перечень, который гейт уже не разрешает
    (ревью #738). Индексируются только существующие файлы: отсутствующий
    узел остаётся вне индекса, ссылка на него получит честный отказ
    «узла нет в бандле».
    """
    declared = bundle_dag.node_filenames(bundle_dag.dag_for(None))
    return {
        node: node_id_counts((bundle_root / filename).read_text(encoding="utf-8"))
        for node, filename in declared
        if (bundle_root / filename).exists()
    }


def source_id_index(bundle_root: Path) -> dict[str, list[str]]:
    """Цели `sources` для промпта: `bundle_node_index`, id ровно одного
    определения (дважды определённый гейт отвергнет как неоднозначный).
    Узел decomposition не перечисляется: его файл и пишет автор — старая
    версия устарела; ссылки на собственные id промпт разрешает правилом."""
    return {
        node: sorted(item for item, n in counts.items() if n == 1)
        for node, counts in bundle_node_index(bundle_root).items()
        if node != "decomposition"
    }


def _source_ids_guidance(source_ids: dict[str, list[str]]) -> str:
    lines = "".join(
        "\n  "
        + (", ".join(f"{node}#{item}" for item in ids) or f"{node}: (no defined ids)")
        for node, ids in source_ids.items()
    )
    return (
        "\nThe ONLY valid `sources` targets in other nodes are these refs "
        "(ids defined exactly once by a `#### <ID>` heading), grouped by node; "
        "copy them verbatim. A ref into the file you write "
        "(`decomposition#<ID>` for an id you define there by a `#### <ID>` "
        f"heading) is also valid:{lines}"
    )


def author_prompt(
    kind: str,
    subject: str,
    bundle_dir: str,
    brief_context: dict[str, object] | None,
    output_path: str,
    *,
    source_ids: dict[str, list[str]] | None = None,
) -> str:
    """Промпт авторского вызова: два разных пути (дизайн §11 п.1).

    `bundle_dir` — координата настоящего бандла относительно `target_dir`,
    для чтения соседей, source-слоя и `git hash-object`; `output_path` —
    абсолютный `<call>/stage/<file>`, единственное место записи агента.
    Промпт несёт канонические имена файлов и DSL гейта (боевой прогон
    kapelle#47: без них агент писал в своём диалекте). DSL узлов не меняется.
    """
    rules = _AUTHOR_DSL.get(kind, "")
    target_file = _AUTHOR_FILENAMES.get(kind, "")
    source_guidance = ""
    if brief_context is not None and kind in ("charter", "requirements"):
        paths = descriptor_source_paths(brief_context)
        blobs = descriptor_source_blobs(brief_context)
        requirements_source = brief_context.get("requirements_source")
        repo_paths = [f"{bundle_dir}/{path}" for path in paths]
        source_guidance = (
            "\nDiscovery source layer is already materialized in this "
            f"repository: frame={brief_context.get('frame')!r}, "
            f"paths={repo_paths!r}, git_blob_pins={blobs!r}. Read these "
            "files from the repository; do not rely on conversational "
            "memory. Source IDs are immutable: preserve every FR-NN and "
            "NFR-NN exactly. "
            f"The requirements source is {bundle_dir}/{requirements_source}."
        )
        if kind == "charter":
            edges = "".join(f"\n  - {name}" for name in blobs)
            source_guidance += (
                " Declare every discovery source as a direct traces_to "
                "edge and pin it in upstream_hashes using the supplied "
                "git blob pins. In the frontmatter, traces_to lists the "
                "edge names, not file paths, exactly as follows:"
                f"\ntraces_to:{edges}\nand upstream_hashes maps each of "
                "these names to its pin."
            )
    if source_ids is not None and kind == "decomposition":
        source_guidance += _source_ids_guidance(source_ids)
    edge_rules = rules_for(kind)
    if edge_rules:
        rules = f"{rules}\n{edge_rules}"
    return (
        f"kind={kind} subject={subject!r} bundle_dir={bundle_dir}\n"
        f"The bundle lives at {bundle_dir}/ (relative to the working "
        "directory): read neighbour nodes and the source layer there and "
        "compute `git hash-object` there. You cannot write into the "
        "repository.\n"
        f"Write EXACTLY one file: {output_path} (this exact absolute path; "
        f"it becomes {bundle_dir}/{target_file}; create parent dirs as "
        "needed). Write nothing else anywhere.\n"
        f"{rules}\n"
        "Author the governance bundle content for this kind/subject."
        f"{source_guidance}"
    )


def revise_prompt(
    kind: str,
    subject: str,
    bundle_dir: str,
    output_path: str,
    current: str,
    findings: str,
    decisions: str,
) -> str:
    """Промпт переписывания узла по замечаниям edge-check и решениям заказчика."""
    base = author_prompt(kind, subject, bundle_dir, None, output_path)
    return (
        f"{base}\n\n"
        "REVISION MODE. Rewrite the file, fixing ONLY the findings listed "
        "below. Apply the customer's decisions verbatim. Where the customer "
        "disagrees with a finding, keep the text and record it next to the "
        "finding's place as a line in Russian: «Решение заказчика: … "
        "Причина: …». Do not touch other files. Do not delete or weaken "
        "requirements (including downgrading Must), except as the "
        "decisions explicitly allow.\n"
        f"\n--- CURRENT NODE ---\n{current}\n"
        f"\n--- FINDINGS ---\n{findings}\n"
        f"\n--- CUSTOMER DECISIONS ---\n{decisions}\n"
    )


def _call_prompt(
    call: AuthorCall,
    kind: str,
    subject: str,
    brief_context: dict[str, object] | None,
    output_path: str,
) -> str:
    """Промпт вызова `call`; decomposition получает индекс целей `sources`."""
    source_ids = None
    if kind == "decomposition":
        source_ids = source_id_index(Path(call.target_dir) / call.bundle_dir)
    return author_prompt(
        kind,
        subject,
        call.bundle_dir,
        brief_context,
        output_path,
        source_ids=source_ids,
    )


def _gate_check_exe() -> str:
    exe = DEVTOOLS_ROOT / ".venv" / "bin" / "gate-check"
    return str(exe) if exe.exists() else "gate-check"


def _act_args(act_mode: str, node_status: str | None) -> list[str]:
    """`--act-mode` обязателен на пине steward v0.2.0 (О14): результат
    admission вызывающего, steward его не выводит; провайдер — только при
    `review` (CLI steward сам отказывает кодом 2 на `legacy` + провайдер)."""
    args = ["--act-mode", act_mode]
    if node_status is not None:
        args += ["--node-status", node_status]
    return args


def script_target(repo_name: str, target_dir: str | None) -> tuple[str, dict[str, str]]:
    """`(имя для скрипта, доп. env)` для review/merge/human-merge.

    Скрипты ищут чекаут как `$FLEET_ROOT/<repo>`, `FLEET_ROOT` по умолчанию —
    `workspace.root`. «Внутри» — `Path(target_dir).resolve()` равен
    `workspace.root.resolve() / repo_name`: имя репо остаётся, env пуст.
    `target_dir` None — то же самое (strict-путь не меняется). Иначе (цель из
    `targets.toml` где угодно, либо конфиг не читается — скрипту всё равно
    нужен явный корень) — имя каталога цели и `FLEET_ROOT=<его родитель>`.
    """
    if target_dir is None:
        return repo_name, {}
    target = Path(target_dir)
    try:
        inside = target.resolve() == (df_config.workspace_root().resolve() / repo_name)
    except df_config.ConfigError:
        inside = False
    if inside:
        return repo_name, {}
    return target.name, {"FLEET_ROOT": str(target.parent)}


def _env_kwargs(extra: dict[str, str]) -> dict[str, dict[str, str]]:
    """`env=` для subprocess.run: текущее окружение + `extra`; пусто — ничего."""
    return {"env": {**os.environ, **extra}} if extra else {}


class RealOps(BriefFactsMixin):
    """RealOps: точные команды внешних эффектов (спека §5/§8)."""

    def ensure_branch(self, target_dir: str, branch: str) -> None:
        """Переключиться на branch, создав её, если ещё нет."""
        exists = subprocess.run(
            ["git", "rev-parse", "--verify", branch],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        flag = [] if exists.returncode == 0 else ["-c"]
        subprocess.run(["git", "switch", *flag, branch], cwd=target_dir, check=True)

    def is_dirty(self, target_dir: str) -> bool:
        """`git status --porcelain` непуст → есть незакоммиченные изменения.

        Fail-closed гард S1 (финальное ревью, круг 5): грязный target_dir ДО
        начала прогона означает, что дальнейший `commit_paths` закоммитит
        рядом с чужими незакоммиченными правками (не сотрёт их, но перемешает
        историю) — прогон обязан остановиться раньше, а не молча продолжить.
        """
        done = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=True,
        )
        lines = [ln for ln in done.stdout.splitlines() if ln.strip()]
        return any(ln not in HARNESS_UNTRACKED for ln in lines)

    def dirty_paths(self, target_dir: str) -> list[str]:
        """Пути незакоммиченных изменений (каждый неотслеживаемый файл отдельно).

        Тот же источник, что `is_dirty` (`git status --porcelain`, служебный
        `HARNESS_UNTRACKED` — не грязь), но с путями: личный путь `dfl` пишет
        узлы бандла в рабочее дерево до ветки прогона и отличает свою грязь от
        чужой. `-z` — пути без кавычек (кириллица), у переименования второй
        путь (исходный) пропускается.
        """
        done = subprocess.run(
            ["git", "status", "--porcelain", "-z", "--untracked-files=all"],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=True,
        )
        parts = done.stdout.split("\0")
        paths: list[str] = []
        i = 0
        while i < len(parts):
            entry = parts[i]
            i += 1
            if len(entry) < 4:
                continue
            code, path = entry[:2], entry[3:]
            if code[0] in "RC":
                i += 1  # исходный путь переименования/копии
            if f"{code} {path}" not in HARNESS_UNTRACKED:
                paths.append(path)
        return paths

    def current_branch(self, target_dir: str) -> str | None:
        """Имя текущей ветки в target_dir; None — detached HEAD."""
        done = subprocess.run(
            ["git", "branch", "--show-current"],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=True,
        )
        return done.stdout.strip() or None

    def materialize_pr_head(self, target_dir: str, pr: int, sha: str) -> str:
        """Fetch + detached switch на sha; вернуть фактический HEAD.

        Ретроспектива 2026-09-02 (урок 7, devtools#110): review-kit считает
        локальное дерево авторитетным — перед ревью чекаут цели обязан стоять
        на проверяемом head. Detach на пинованный sha (не на ветку PR): гонка
        с параллельным push либо не влияет, либо валит switch — fail-closed.
        --no-overwrite-ignore (приёмка PR #113, круг 5): git status
        --porcelain не видит ignored-файлы, а голый switch молча перезаписал
        бы локальный ignored-файл оператора версией из PR — конфликт обязан
        валить switch, не терять данные.
        """
        fetch = subprocess.run(
            ["git", "fetch", "origin", f"pull/{pr}/head"],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if fetch.returncode != 0:
            raise RuntimeError(
                f"materialize_pr_head: git fetch pull/{pr}/head "
                f"rc={fetch.returncode}: {fetch.stderr.strip()}"
            )
        switch = subprocess.run(
            ["git", "switch", "--no-overwrite-ignore", "--detach", sha],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if switch.returncode != 0:
            raise RuntimeError(
                f"materialize_pr_head: git switch --detach {sha[:7]} "
                f"rc={switch.returncode}: {switch.stderr.strip()}"
            )
        actual = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if actual.returncode != 0 or not actual.stdout.strip():
            raise RuntimeError(
                "materialize_pr_head: git rev-parse HEAD "
                f"rc={actual.returncode}: {actual.stderr.strip()}"
            )
        return actual.stdout.strip()

    def changed_paths(self, target_dir: str, base_branch: str) -> tuple[str, list[str]]:
        """База вердикта и пути, изменённые HEAD относительно неё.

        Гард путей accept-pr обязан быть привязан к МАТЕРИАЛИЗОВАННОМУ
        head0 (приёмка PR #113, круг 2): API-список файлов PR отражает
        голову ветки на момент запроса — force-push между запросами
        подменил бы проверяемый список (TOCTOU). Здесь дифф считается
        локально по уже переключённому дереву; базой служит FETCH_HEAD
        только что выполненного fetch (приёмка PR #113, круг 4): fetch без
        destination-refspec не обязан обновить refs/remotes/origin/<base>,
        и дифф против протухшего origin/<base> включил бы чужие коммиты
        базы — ложный authority-стоп. Сбой — RuntimeError.

        OID базы возвращается ЗДЕСЬ, а не добывается вызывающим отдельно
        (ревью #183, круг 3): пин мержа обязан назвать ту же базу, от
        которой посчитан гард путей, а `refs/remotes/origin/<base>` — уже
        другой ref, ровно тот протухающий, из-за которого круг 4 и перешёл
        на FETCH_HEAD. Один fetch — одна база — один ответ; читать
        FETCH_HEAD вторым вызовом снаружи значило бы снова развести
        источники, стоило бы кому-то вставить между ними ещё один fetch.
        """
        fetch = subprocess.run(
            ["git", "fetch", "origin", base_branch],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if fetch.returncode != 0:
            raise RuntimeError(
                f"changed_paths: git fetch origin {base_branch} "
                f"rc={fetch.returncode}: {fetch.stderr.strip()}"
            )
        base = subprocess.run(
            ["git", "rev-parse", "FETCH_HEAD"],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if base.returncode != 0 or not base.stdout.strip():
            raise RuntimeError(
                f"changed_paths: git rev-parse FETCH_HEAD "
                f"rc={base.returncode}: {base.stderr.strip()}"
            )
        diff = subprocess.run(
            ["git", "diff", "--name-only", "FETCH_HEAD...HEAD"],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if diff.returncode != 0:
            raise RuntimeError(
                f"changed_paths: git diff FETCH_HEAD...HEAD "
                f"rc={diff.returncode}: {diff.stderr.strip()}"
            )
        return (
            base.stdout.strip(),
            [line for line in diff.stdout.splitlines() if line.strip()],
        )

    def head_sha(self, target_dir: str, branch: str) -> str:
        """SHA головы branch в target_dir."""
        done = subprocess.run(
            ["git", "rev-parse", branch],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=True,
        )
        return done.stdout.strip()

    def push_branch(self, target_dir: str, branch: str) -> None:
        """`git push -u origin <branch>`; сбой — RuntimeError со stderr.

        Не `check=True`: наружу летел `CalledProcessError`, а `main`
        ловит только `RuntimeError` — оператор получал сырой трейсбек
        вместо сообщения. Ходовой случай — отвергнутый non-ff push
        (ветка на remote ушла вперёд локальной), и текст git'а из stderr
        для него и есть диагностика. Нормализация та же, что у
        `checkout_and_pull`.
        """
        done = subprocess.run(
            ["git", "push", "-u", "origin", branch],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            raise RuntimeError(
                f"push_branch: git push -u origin {branch} "
                f"rc={done.returncode}: {done.stderr.strip()}"
            )

    def checkout_and_pull(self, target_dir: str, branch: str) -> None:
        """`git switch <branch>` + `git pull --ff-only`; сбой — RuntimeError.

        S8 обязан гейтить authoritative-срез на default-ветке, не на
        feature-ветке прогона (финальное ревью, круг 5): без явного чекаута
        `gate_check_s8` унаследовал бы содержимое той ветки, на которой
        случайно стоит worktree.
        """
        switch = subprocess.run(
            ["git", "switch", branch],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if switch.returncode != 0:
            raise RuntimeError(
                f"checkout_and_pull: git switch {branch} "
                f"rc={switch.returncode}: {switch.stderr.strip()}"
            )
        pull = subprocess.run(
            ["git", "pull", "--ff-only"],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if pull.returncode != 0:
            raise RuntimeError(
                f"checkout_and_pull: git pull --ff-only rc={pull.returncode}: "
                f"{pull.stderr.strip()}"
            )

    def fetch_branch(self, target_dir: str, branch: str) -> bool:
        """`git fetch origin <branch>`; False — такой ветки на origin нет.

        Волна одобрения (§I12) идёт НАКАПЛИВАЮЩЕЙ веткой, и вызов, который
        к ней присоединяется, обязан читать её ГОЛОВУ: всё, что сделали
        предыдущие вызовы шага, лежит в ветке — мержа ещё не было. Поэтому
        ветка сперва подтягивается (объекты нужны локально), и только потом
        на неё переключаются `switch_to`.

        False, а не исключение: «ветки на origin нет» — штатный ответ
        (первый вызов шага), и `git fetch` несуществующего ref'а есть
        единственный способ спросить. Различать этот False от сетевого
        сбоя вызывающему НЕ нужно и нельзя: на обоих исходах он не
        публикует ничего, а `switch_to` дальше называет стартовую точку
        явно и падает, если её нет.
        """
        done = subprocess.run(
            ["git", "fetch", "origin", branch],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode == 0

    def switch_to(self, target_dir: str, branch: str, start_point: str) -> None:
        """`git switch -C <branch> <start_point>`; сбой — RuntimeError.

        Именно `-C` (force-create), а не `ensure_branch`: та переключается
        на СУЩЕСТВУЮЩУЮ локальную ветку как есть, и протухший локальный
        остаток прошлой волны (её PR вмержен, ветка на origin удалена) увёл
        бы дерево в состояние, которого в base давно нет — тот же дефект,
        ради которого §I1 требует новой ветки от свежего base.

        Стартовая точка называется ВЫЗЫВАЮЩИМ и всегда явно: голова
        origin-ветки, когда шаг уже идёт; синхронизированный base, когда он
        начинается; записанный `head_sha` заявки, когда возобновляется её
        собственный коммит. Идентичность даёт запись, `-C` лишь ставит
        ссылку туда, куда сказали.
        """
        done = subprocess.run(
            ["git", "switch", "-C", branch, start_point],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            raise RuntimeError(
                f"switch_to: git switch -C {branch} {start_point} "
                f"rc={done.returncode}: {done.stderr.strip()}"
            )

    def is_ancestor(self, target_dir: str, sha: str, ref: str) -> bool | None:
        """Коммит `sha` есть в истории `ref`; None — установить не удалось.

        `git merge-base --is-ancestor` — один из немногих примитивов, чей
        ответ РАЗЛИЧИМ по построению: rc 0 — да, rc 1 — нет, любой иной код
        (неизвестный объект, битый репозиторий) — не ответ вовсе. Поэтому
        здесь три значения, а не bool: свернув «нет» и «не знаю» в False,
        сверка фазы 3 (§I12) хоронила бы заявку по невыкачанному объекту.
        """
        done = subprocess.run(
            ["git", "merge-base", "--is-ancestor", sha, ref],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode == 0:
            return True
        if done.returncode == 1:
            return False
        return None

    def find_pr(
        self, repo_slug: str, branch: str, *, any_state: bool = False
    ) -> int | None:
        """Номер PR для branch; None ТОЛЬКО когда таких PR нет.

        Дефолт — только открытые. `any_state=True` (реконсиляция доставки
        tasks-спеки, major терм. ревью #156) видит и вмерженные/закрытые:
        отсутствие ОТКРЫТОГО PR не значит «доставки не было» — спека могла
        быть доставлена и вмержена раньше. Сбой самого запроса — rc != 0,
        битый или неожиданный по форме JSON — не то же самое, что «PR нет»
        (финальное ревью F-5, круг 2): поднимает `RuntimeError`, чтобы
        reconciliation не читала транзиентный сбой `gh` как отсутствие PR
        и не открывала второй PR на ту же ветку.
        """
        done = subprocess.run(
            [
                "gh",
                "pr",
                "list",
                "-R",
                repo_slug,
                "--head",
                branch,
                "--state",
                "all" if any_state else "open",
                "--json",
                "number",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            raise RuntimeError(
                f"find_pr: gh pr list rc={done.returncode}: {done.stderr.strip()}"
            )
        try:
            found = json.loads(done.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"find_pr: invalid JSON: {done.stdout!r}") from exc
        if not isinstance(found, list):
            raise RuntimeError(f"find_pr: unexpected JSON shape: {done.stdout!r}")
        return found[0]["number"] if found else None

    def prs_by_head_prefix(self, repo_slug: str, branch_prefix: str) -> list[dict]:
        """Все PR, чья head-ветка начинается с ``branch_prefix``.

        Восстановление spec-loop не имеет локального леджера, поэтому
        спрашивает ВСЮ историю PR репозитория, включая merged/closed.
        ``gh pr list --limit`` оставлял бы скрытую верхнюю границу и мог
        прочитать неоднозначный набор как единственный; GraphQL pagination
        + ``--slurp`` возвращает страницы явно и только нужные поля. Любой
        неожиданный ответ —
        unknown/fail-closed, не пустой список.

        `state` — как отдаёт GitHub (`OPEN|CLOSED|MERGED`); интерпретирует
        вызывающий.
        """
        try:
            owner, name = repo_slug.split("/", 1)
        except ValueError as exc:
            raise RuntimeError(
                f"prs_by_head_prefix: invalid repo slug {repo_slug!r}"
            ) from exc
        query = (
            "query($owner:String!,$name:String!,$endCursor:String){"
            "repository(owner:$owner,name:$name){pullRequests("
            "first:100,after:$endCursor,"
            "orderBy:{field:CREATED_AT,direction:DESC}){"
            "nodes{number title body headRefName state}"
            "pageInfo{hasNextPage endCursor}}}}"
        )
        done = subprocess.run(
            [
                "gh",
                "api",
                "graphql",
                "--paginate",
                "--slurp",
                "-f",
                f"query={query}",
                "-f",
                f"owner={owner}",
                "-f",
                f"name={name}",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            raise RuntimeError(
                "prs_by_head_prefix: gh api rc="
                f"{done.returncode}: {done.stderr.strip()}"
            )
        try:
            pages = json.loads(done.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"prs_by_head_prefix: invalid JSON: {done.stdout!r}"
            ) from exc
        if not isinstance(pages, list) or not all(
            isinstance(page, dict) for page in pages
        ):
            raise RuntimeError(
                f"prs_by_head_prefix: unexpected paginated JSON shape: {done.stdout!r}"
            )
        found: list[dict] = []
        for page in pages:
            try:
                items = page["data"]["repository"]["pullRequests"]["nodes"]
            except (KeyError, TypeError) as exc:
                raise RuntimeError(
                    f"prs_by_head_prefix: PR nodes are missing: {page!r}"
                ) from exc
            if not isinstance(items, list):
                raise RuntimeError(
                    f"prs_by_head_prefix: unexpected PR nodes: {items!r}"
                )
            for item in items:
                if not isinstance(item, dict):
                    raise RuntimeError(
                        f"prs_by_head_prefix: unexpected PR JSON item: {item!r}"
                    )
                head_ref = item.get("headRefName")
                if not isinstance(head_ref, str):
                    raise RuntimeError(
                        f"prs_by_head_prefix: PR without headRefName: {item!r}"
                    )
                if head_ref.startswith(branch_prefix):
                    found.append(
                        {
                            "number": item.get("number"),
                            "title": item.get("title"),
                            "body": item.get("body"),
                            "head": {"ref": head_ref},
                            "state": item.get("state"),
                        }
                    )
        return found

    def charter_codes_elsewhere(
        self, target_dir: str, repo_slug: str, base_ref: str, own_ws: str
    ) -> dict[str, str]:
        """code → воркстрим: charter'ы схемы 2 на живой верхушке `base_ref` и в
        открытых candidate W1 других воркстримов (профилактика коллизии,
        спека оракула §1.2). Недоступный факт — RuntimeError (fail-closed).
        """
        from governance import charter_guard

        def fetch(ref: str) -> str:
            local = f"refs/criteria-codes/{ref}"
            done = subprocess.run(
                [
                    "git",
                    "-C",
                    target_dir,
                    "fetch",
                    "--quiet",
                    "origin",
                    f"+refs/heads/{ref}:{local}",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if done.returncode != 0:
                raise RuntimeError(f"fetch {ref}: {done.stderr.strip()}")
            return local

        out: dict[str, str] = {}
        refs = [base_ref]
        listing = subprocess.run(
            [
                "gh",
                "pr",
                "list",
                "-R",
                repo_slug,
                "--state",
                "open",
                "--limit",
                "500",
                "--json",
                "headRefName",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if listing.returncode != 0:
            raise RuntimeError(f"gh pr list: {listing.stderr.strip()}")
        from governance import approval_branches

        # Форма candidate — из SSOT веток одобрения, не литералом.
        pattern = re.escape(approval_branches.candidate_template())
        for name, group in (
            ("ws_id", r"(?P<ws_id>.+)"),
            ("wave", r"(?P<wave>\d+)"),
            ("step", r"\d+"),
            ("attempt", r"\d+"),
        ):
            pattern = pattern.replace(re.escape("{" + name + "}"), group)
        cand = re.compile(f"^{pattern}$")
        for pr in json.loads(listing.stdout or "[]"):
            head = pr.get("headRefName", "")
            m = cand.match(head)
            if (
                m
                and not approval_branches.is_finalize(head)
                and m.group("wave") == "1"
                and m.group("ws_id") != own_ws
            ):
                refs.append(head)
        for ref in refs:
            local = fetch(ref)
            for path, ch in charter_guard.charters_at(Path(target_dir), local).items():
                ws = Path(path).parent.parent.name
                if ch.schema == 2 and ch.code and ws != own_ws:
                    out.setdefault(str(ch.code), ws)
        return out

    def criteria_verify(self, target_dir: str, request_path: str) -> tuple[int, str]:
        """`spec-runner verify --criteria` (контракт criteria-closure/v1, §5.1).

        Коды протокола 0/2/3 — stdout (ответ). Код вне протокола — не ответ:
        вместо stdout отдаётся диагностика со stderr (#481 M-14), иначе
        отказ шага называл бы только код. Зависание — таймаут
        `CRITERIA_VERIFY_TIMEOUT_S`, код 124 (как у `timeout(1)`)."""
        try:
            proc = subprocess.run(
                [
                    "spec-runner",
                    "verify",
                    "--criteria",
                    "--request",
                    request_path,
                    "--json",
                ],
                cwd=target_dir,
                capture_output=True,
                text=True,
                check=False,
                timeout=CRITERIA_VERIFY_TIMEOUT_S,
            )
        except subprocess.TimeoutExpired:
            return 124, (
                f"spec-runner verify --criteria did not finish in "
                f"{CRITERIA_VERIFY_TIMEOUT_S} s"
            )
        except OSError as exc:
            return 127, str(exc)
        if proc.returncode in (0, 2, 3):
            return proc.returncode, proc.stdout
        return proc.returncode, (
            f"stderr: {proc.stderr.strip()}\nstdout: {proc.stdout.strip()}"
        )

    def edit_pr(
        self, target_dir: str, repo_slug: str, pr: int, title: str, body: str
    ) -> None:
        """`PATCH repos/<slug>/pulls/<pr>` (title, body); сбой — RuntimeError.

        devtools#539: текст candidate-PR обязан следовать за составом
        заявки — мерж этого PR и есть акт одобрения узлов, которые он
        объявляет. REST, а не `gh pr edit`: тот в gh 2.70 падает на снятых
        Projects (classic).
        """
        done = subprocess.run(
            [
                "gh",
                "api",
                "-X",
                "PATCH",
                f"repos/{repo_slug}/pulls/{pr}",
                "-f",
                f"title={title}",
                "-f",
                f"body={body}",
            ],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            raise RuntimeError(
                f"edit_pr: gh api PATCH pulls/{pr} rc={done.returncode}: "
                f"{done.stderr.strip()}"
            )

    def create_pr(
        self,
        target_dir: str,
        repo_slug: str,
        branch: str,
        title: str,
        body: str,
        label: str,
        *,
        draft: bool = False,
        base: str | None = None,
    ) -> int:
        """gh pr create [--draft] [--label <label>] [--base <base>] -R <slug>; номер из URL.

        `base` — явная база (brief-PR, §11.3): без неё gh берёт ветку по
        умолчанию на момент вызова, а вызывающий уже прочитал её из форджа.

        Пустой ``label`` не передаётся вовсе (решение владельца 2026-08-31:
        лейбл `codex-review` больше не вешается — он триггерил платный
        CI-контур codex поверх Actions-лимита; терминальное ревью
        review-pr.sh остаётся дефолтом и от лейбла не зависит).

        `draft` — АРГУМЕНТ одного примитива, а не второй примитив: разница
        между двумя формами ровно во флаге, и второй метод завёл бы второй
        разбор URL рядом с первым. Approval-контур (§I12) создаёт PR
        **обычным**: мерж candidate-PR и ЕСТЬ акт одобрения, а draft мержем
        не завершается — оставь его draft'ом, и человек не сможет сделать
        то единственное, ради чего PR создан, тогда как реконсиляция будет
        честно докладывать «ждём человека».

        Метка ставится ЭТИМ ЖЕ вызовом. Отдельный шаг после создания
        означал бы PR без метки в окне между ними, а гвард агентского
        мержа сверяется в том числе с ней.
        """
        draft_args = ["--draft"] if draft else []
        label_args = ["--label", label] if label else []
        base_args = ["--base", base] if base else []
        done = subprocess.run(
            [
                "gh",
                "pr",
                "create",
                *draft_args,
                "-R",
                repo_slug,
                "--head",
                branch,
                "--title",
                title,
                "--body",
                body,
                *label_args,
                *base_args,
            ],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=True,
        )
        match = _PR_URL_RE.search(done.stdout)
        if not match:
            raise RuntimeError(f"create_pr: no PR URL in {done.stdout!r}")
        return int(match.group(1))

    def create_draft_pr(
        self,
        target_dir: str,
        repo_slug: str,
        branch: str,
        title: str,
        body: str,
        label: str,
    ) -> int:
        """`create_pr` с `draft=True` — форма, которой пользуется раннер.

        Имя остаётся, потому что оно называет ДРУГОЙ процесс, а не другую
        реализацию: draft-PR раннера ждёт ревью, approval-PR §I12 создаётся
        сразу обычным. Тело у обоих одно.
        """
        return self.create_pr(
            target_dir, repo_slug, branch, title, body, label, draft=True
        )

    def review(self, repo_name: str, pr: int, *, target_dir: str | None = None) -> int:
        """Прогон review-pr.sh из корня devtools; возврат = returncode как есть.

        `target_dir` вне `workspace.root` — см. `script_target` (FLEET_ROOT).
        """
        name, extra = script_target(repo_name, target_dir)
        done = subprocess.run(
            ["sh", str(DEVTOOLS_ROOT / "review-pr.sh"), name, str(pr)],
            cwd=DEVTOOLS_ROOT,
            check=False,
            **_env_kwargs(extra),
        )
        return done.returncode

    def latest_review_body(self, repo_slug: str, pr: int) -> str | None:
        """Тело НОВЕЙШЕГО ревью $REVIEW_LOGIN на PR; нет/сбой -> None.

        Личность ревьюера — `review_login()` (env `REVIEW_LOGIN`, иначе
        конфиг DarkFactory; запаркованный minor приёмки PR #102): хардкод
        расходился бы с конфигурируемым каноном молча — публикация ушла бы
        под новый логин, поиск тела остался бы на старом, и авто-опровержение
        беззвучно умерло бы. None читается вызывающим как «опровергать
        нечего» (fail-closed в сторону стопа на человеке).
        """
        login = review_login()
        done = subprocess.run(
            [
                "gh",
                "api",
                f"repos/{repo_slug}/pulls/{pr}/reviews",
                "--jq",
                f'[.[] | select(.user.login == "{login}")] | last | .body',
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            return None
        body = done.stdout.strip()
        return body if body and body != "null" else None

    def file_exists_at(self, target_dir: str, head: str, path: str) -> bool:
        """`git cat-file -e <head>:<path>` — файл существует в этой ревизии."""
        done = subprocess.run(
            ["git", "cat-file", "-e", f"{head}:{path}"],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode == 0

    def pr_facts(self, repo_slug: str, pr: int) -> dict:
        """Сырой gh-JSON PR — интерпретация полей не входит в ops.

        `mergeCommit` спрашивается в ЭТОМ запросе, а не отдельным: сверка
        фазы 3 (§I12) требует все обстоятельства мержа сразу — учётку,
        время и коммит, — а второй запрос ради одного поля был бы вторым
        источником того же факта и мог бы разойтись с первым по времени.
        """
        done = subprocess.run(
            [
                "gh",
                "pr",
                "view",
                str(pr),
                "-R",
                repo_slug,
                "--json",
                (
                    "mergeable,mergeStateStatus,statusCheckRollup,isDraft,"
                    "headRefOid,baseRefOid,baseRefName,state,mergedAt,"
                    "mergedBy,mergeCommit"
                ),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(done.stdout)

    def workflow_files(self, repo_slug: str, ref: str) -> list[str] | None:
        """Имена `*.yml`/`*.yaml` в `.github/workflows` на `ref`.

        HTTP 404 — `[]` (каталога нет); любая иная ошибка или не-список —
        `None` (не установлено: вызывающий обязан читать как fail-closed).
        """
        done = subprocess.run(
            [
                "gh",
                "api",
                f"repos/{repo_slug}/contents/.github/workflows?ref={ref}",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            return [] if "HTTP 404" in done.stderr else None
        try:
            entries = json.loads(done.stdout)
        except ValueError:
            return None
        if not isinstance(entries, list):
            return None
        return [
            str(e["name"])
            for e in entries
            if isinstance(e, dict)
            and e.get("type") == "file"
            and str(e.get("name", "")).endswith((".yml", ".yaml"))
        ]

    def pr_body_fact(self, repo_slug: str, pr: int) -> Fact[str]:
        """Тело PR (зеркало манифеста `review/v1`): FOUND / UNAVAILABLE."""
        done = subprocess.run(
            [
                "gh",
                "pr",
                "view",
                str(pr),
                "-R",
                repo_slug,
                "--json",
                "body",
                "--jq",
                ".body",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            return unavailable(f"body of PR #{pr}: {done.stderr.strip()[:200]}")
        return Fact(Outcome.FOUND, done.stdout.rstrip("\n"), "ok")

    def pr_closure(self, repo_slug: str, pr: int) -> dict | None:
        """Кто и когда закрыл PR — `{state, closed_by, closed_at,
        head_deleted_first}`; None — факт не установлен (fail-closed).

        Один GraphQL-запрос (`_PR_CLOSURE_QUERY`): `state` и хвост
        timeline приходят одним ответом. Разбор — `_closure_from_timeline`.
        """
        owner, name = repo_slug.split("/", 1)
        repository = self._graphql_repository(
            _PR_CLOSURE_QUERY,
            o=owner,
            n=name,
            p=str(pr),
        )
        if repository is None:
            return None
        pull = repository.get("pullRequest")
        if not isinstance(pull, dict):
            return None
        items = pull.get("timelineItems")
        nodes = items.get("nodes") if isinstance(items, dict) else None
        return _closure_from_timeline(pull.get("state"), nodes)

    def agent_login(self) -> str | None:
        """Учётка агента — `gh api user` под его профилем; None — не узнать.

        Профиль — `review_gh_config_dir()` (env, иначе конфиг DarkFactory),
        тот же источник, что у `merge-pr.sh`: учётка агента берётся из
        конфигурации, а не из кода. Профиля нет — None без вызова `gh`
        (иначе `gh` ответил бы логином основного профиля).
        """
        try:
            profile = review_gh_config_dir()
        except df_config.ConfigError as exc:
            print(f"DarkFactory config: {exc}", file=sys.stderr)
            return None
        if not profile.is_dir():
            return None
        return _gh_user_login({**os.environ, "GH_CONFIG_DIR": str(profile)})

    def caller_login(self) -> str | None:
        """Вызывающая учётка — `gh api user` под профилем вызова как есть."""
        return _gh_user_login(None)

    def unresolved_threads(self, repo_slug: str, pr: int) -> bool | None:
        """Есть ли непогашенный review thread; None = не смогли узнать.

        `first:100` без `pageInfo` был fail-open (финальное ревью, круг 7,
        codex-major): у PR со 101+ threads сотый и далее были невидимы, и
        PR мог прочитаться как «чисто» при непогашенном thread за первой
        страницей. `pageInfo.hasNextPage` запрашивается явно: при `True` за
        первой страницей может скрываться неразрешённый thread — результат
        `None` (unknown), не оптимистичное `False`; `facts_from` в runner'е
        уже трактует `None` как `unresolved_threads=True` (fail-closed).
        """
        owner, name = repo_slug.split("/", 1)
        query = (
            "query($o:String!,$n:String!,$p:Int!){repository(owner:$o,name:$n)"
            "{pullRequest(number:$p){reviewThreads(first:100)"
            "{pageInfo{hasNextPage}nodes{isResolved}}}}}"
        )
        done = subprocess.run(
            [
                "gh",
                "api",
                "graphql",
                "-f",
                f"query={query}",
                "-F",
                f"o={owner}",
                "-F",
                f"n={name}",
                "-F",
                f"p={pr}",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            return None
        try:
            data = json.loads(done.stdout)
            review_threads = data["data"]["repository"]["pullRequest"]
            review_threads = review_threads["reviewThreads"]
            has_next_page = review_threads["pageInfo"]["hasNextPage"]
            nodes = review_threads["nodes"]
        except (json.JSONDecodeError, KeyError, TypeError):
            return None
        if has_next_page:
            return None
        return any(not node["isResolved"] for node in nodes)

    def pr_reviews(self, repo_slug: str, pr: int) -> list[dict] | None:
        """Ревью PR как `[{"login": ..., "state": ...}, ...]`; None — сбой.

        Проекция полей, не интерпретация: кто из ревьюеров человек и что
        значит его `state`, решает вызывающий — ops о ревью-контуре
        ничего не знает.

        `--paginate` с ПОСТРОЧНЫМ jq (`.[] | {...}`, без обёртки в
        массив): постраничные массивы пришлось бы склеивать вручную, как
        в `prs_containing_commit`, а поток объектов склеивается сам.

        None вместо исключения — та же форма, что у
        `unresolved_threads`: оба сигнала «в PR уже вмешались» вызывающий
        обязан читать fail-closed, и различать «сбой» от «сбой» ему
        нечем.
        """
        done = subprocess.run(
            [
                "gh",
                "api",
                f"repos/{repo_slug}/pulls/{pr}/reviews",
                "--paginate",
                "--jq",
                ".[] | {login: .user.login, state: .state}",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            return None
        found: list[dict] = []
        for line in done.stdout.splitlines():
            if not line.strip():
                continue
            try:
                found.append(json.loads(line))
            except json.JSONDecodeError:
                return None
        return found

    def publish_review(
        self, repo_slug: str, pr: int, *, event: str, body: str, marker: str
    ) -> bool:
        """Опубликовать ревью PR от учётки ревью-контура (профиль
        `REVIEW_GH_CONFIG_DIR`, как `review-pr.sh`); True — опубликовано.

        Тело ОБЯЗАНО нести маркер `<!-- <marker> … -->`: немаркированное
        ревью неотличимо от человеческого, и повтор публикации не смог бы
        опознать своё (edge-check D16). Отсутствие маркера — ошибка
        вызывающего, не сети: ValueError, не False.
        """
        if f"<!-- {marker} " not in body:
            raise ValueError(f"review body without the marker {marker!r}")
        env = {**os.environ, "GH_CONFIG_DIR": str(review_gh_config_dir())}
        done = subprocess.run(
            [
                "gh",
                "api",
                f"repos/{repo_slug}/pulls/{pr}/reviews",
                "-f",
                f"event={event}",
                "-f",
                f"body={body}",
            ],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        if done.returncode != 0:
            print(f"publish_review: rc={done.returncode}: {done.stderr.strip()}")
        return done.returncode == 0

    def close_pr(self, repo_slug: str, pr: int, comment: str) -> bool:
        """`gh pr close --comment` под профилем агента; rc0->True.

        Профиль тот же, что у `merge`, и по той же причине (ADR-ECO-011
        D3): закрытие PR — действие агента, и оно обязано быть записано
        агентской учёткой. Уйдя от основного аккаунта, механика замены
        выглядела бы в истории решением человека.

        Комментарий обязателен аргументом, а не опционален: закрытие
        чужого предложения без объяснения — то же вмешательство, от
        которого замена защищается сама.
        """
        env = {**os.environ, "GH_CONFIG_DIR": str(review_gh_config_dir())}
        done = subprocess.run(
            ["gh", "pr", "close", str(pr), "-R", repo_slug, "--comment", comment],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode == 0

    def label_fact(self, repo_slug: str, name: str) -> Fact[bool]:
        """Метка `name` в репо: FOUND / ABSENT / UNAVAILABLE (devtools#580).

        Без метки `gh pr create --label` падает — это не транзиентный сбой,
        и вызывающему нужен ответ ДО push, а не «повторите» после него.
        """
        owner, repo = repo_slug.split("/", 1)
        repository = self._graphql_repository(_LABEL_QUERY, o=owner, n=repo, l=name)
        if repository is None or "label" not in repository:
            return unavailable(f"label {name} in {repo_slug}: not read")
        label = repository["label"]
        if label is None:
            return Fact(Outcome.ABSENT, None, f"{repo_slug} has no label {name}")
        if isinstance(label, dict) and label.get("name") == name:
            return Fact(Outcome.FOUND, True, f"label {name}")
        return unavailable(f"label {name} in {repo_slug}: unexpected shape {label!r}")

    def remote_branch_head_fact(self, repo_slug: str, branch: str) -> Fact[str]:
        """Head удалённой ветки: FOUND / ABSENT / UNAVAILABLE.

        REST 404 не отличает отсутствующий ref от скрытого/недоступного репо.
        Один GraphQL-ответ сохраняет границу: существующий `repository` с
        `ref: null` — установленное отсутствие, любой сбой, `repository:
        null` или неожиданная форма — неизвестность.
        """
        owner, name = repo_slug.split("/", 1)
        done = subprocess.run(
            [
                "gh",
                "api",
                "graphql",
                "-f",
                f"query={_REMOTE_BRANCH_HEAD_QUERY}",
                "-F",
                f"o={owner}",
                "-F",
                f"n={name}",
                "-F",
                f"q=refs/heads/{branch}",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            detail = done.stderr.strip() or f"gh api rc={done.returncode}"
            return unavailable(f"head origin/{branch}: the request failed ({detail})")
        try:
            repository = json.loads(done.stdout)["data"]["repository"]
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            return unavailable(f"head origin/{branch}: unexpected response ({exc})")
        if not isinstance(repository, dict):
            return unavailable(f"head origin/{branch}: the repository was not read")
        if "ref" not in repository:
            return unavailable(f"head origin/{branch}: the response has no ref field")
        ref = repository["ref"]
        if ref is None:
            return Fact(Outcome.ABSENT, None, f"there is no branch origin/{branch}")
        try:
            oid = ref["target"]["oid"]
        except (KeyError, TypeError):
            return unavailable(f"head origin/{branch}: unexpected shape of ref")
        if not isinstance(oid, str) or not oid:
            return unavailable(f"head origin/{branch}: empty SHA")
        return Fact(Outcome.FOUND, oid, f"branch origin/{branch} is at {oid}")

    def local_branch_head_fact(self, target_dir: str, branch: str) -> Fact[str]:
        """Head локальной ветки: FOUND / ABSENT / UNAVAILABLE."""
        done = subprocess.run(
            [
                "git",
                "-C",
                target_dir,
                "rev-parse",
                "--verify",
                "--quiet",
                f"refs/heads/{branch}",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        oid = done.stdout.strip()
        if done.returncode == 0 and oid:
            return Fact(Outcome.FOUND, oid, f"local branch {branch} is at {oid}")
        if done.returncode == 1 and not oid:
            return Fact(Outcome.ABSENT, None, f"there is no local branch {branch}")
        detail = done.stderr.strip() or f"git rev-parse rc={done.returncode}"
        return unavailable(f"head of local branch {branch}: the read failed ({detail})")

    def delete_remote_branch(self, repo_slug: str, branch: str) -> bool:
        """DELETE refs/heads/<branch> на origin; rc0->True.

        False — и «нет прав», и «ветки уже нет»: внутри примитива различать
        нечем. `_replacement_cleanup` устанавливает исход повторным
        `remote_branch_head_fact`: ветки нет ⇒ шаг состоялся, неизвестность
        или оставшаяся ссылка ⇒ нужна диагностика. Второй потребитель,
        `_bury_downstream_requests`, сознательно не перечитывает и не
        блокирует каскад: его уникальная ветка — только неубранный мусор.
        Коммиты и сам PR остаются: удаляется живая ветка, не история.
        """
        env = {**os.environ, "GH_CONFIG_DIR": str(review_gh_config_dir())}
        done = subprocess.run(
            ["gh", "api", "-X", "DELETE", f"repos/{repo_slug}/git/refs/heads/{branch}"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode == 0

    def delete_local_branch(self, target_dir: str, branch: str) -> bool:
        """`git branch -D` в клоне; rc0->True (нет ветки -> False).

        Именно `-D`: отзываемая ветка по построению не вмержена, и `-d`
        отказал бы на каждой. Парный шаг к `delete_remote_branch` —
        удаляется ссылка в обеих половинах, коммиты остаются достижимы
        через закрытый PR. False перепроверяется вызывающим через
        `local_branch_head_fact`, а не толкуется как отсутствие.
        """
        done = subprocess.run(
            ["git", "-C", target_dir, "branch", "-D", branch],
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode == 0

    def merge(
        self,
        repo_name: str,
        pr: int,
        sha: str,
        base: str | None = None,
        *,
        target_dir: str | None = None,
    ) -> int:
        """Мерж через `merge-pr.sh` — единственный путь агентского мержа.

        Единственный — как правило и defense-in-depth, не как security
        boundary (devtools#184): обвязка сама ходит в merge-API, и тот же
        вызов доступен любому токену; предотвращается штатная ошибка, не
        намеренный обход.

        Раньше здесь стоял прямой `gh api -X PUT …/merge` от профиля
        учётки агента. Он ходил мимо гвардов обвязки, и утверждение CLAUDE.md
        «агентский мерж только через merge-pr.sh» было ложным ровно на два
        живых пути — `accept-pr` и S7 раннера (оба вызывают этот метод).
        Дублировать гварды в питоне значило бы завести второе место одного
        правила; вместо этого метод стал вызовом обвязки.

        Аргумент — имя КАТАЛОГА репо во флоте, как у `review` (обвязка сама
        выводит slug из сырого origin этого чекаута). `--merge` сохраняет
        прежнюю стратегию (`merge_method=merge`), `--expect-head` — прежний
        пин головы (`sha=`), `--expect-base` — новый пин базы, если
        вызывающий знает, от чего вынесен вердикт.

        Профиль обвязка выставляет и сверяет сама, поэтому GH_CONFIG_DIR
        здесь больше не собирается: сверка логина живёт в одном месте.
        """
        name, extra = script_target(repo_name, target_dir)
        argv = [
            "sh",
            str(DEVTOOLS_ROOT / "merge-pr.sh"),
            name,
            str(pr),
            "--merge",
            "--expect-head",
            sha,
        ]
        if base:
            argv += ["--expect-base", base]
        done = subprocess.run(
            argv, cwd=DEVTOOLS_ROOT, check=False, **_env_kwargs(extra)
        )
        # КОД, а не bool: у обвязки коды разведены по смыслу (3 — гвард,
        # PR остаётся человеку; 4 — форджа отклонила), и вызывающий обязан
        # их различать. Схлопнув в bool, `accept-pr` объявлял «база уехала»
        # поверх отказа гварда и предлагал повтор, который упирался в тот же
        # гвард (ревью #183, круг 7).
        return done.returncode

    def human_merge(
        self, repo_name: str, pr: int, sha: str, *, target_dir: str | None = None
    ) -> int:
        """Мерж candidate-PR раннером в `mode = "test"` (план 3c-2).

        `sh human-merge.sh <repo> <pr> --expect-head <sha>` из корня devtools:
        мержит профиль человека конфига (`accounts.human`), пин головы —
        голова candidate, на которой записан edge-вердикт; уехавшая голова —
        отказ обвязки. Код возврата — как есть (0 — вмержен). `target_dir`
        вне `workspace.root` — см. `script_target` (FLEET_ROOT).
        """
        name, extra = script_target(repo_name, target_dir)
        argv = [
            "sh",
            str(DEVTOOLS_ROOT / "human-merge.sh"),
            name,
            str(pr),
            "--expect-head",
            sha,
        ]
        return subprocess.run(
            argv, cwd=DEVTOOLS_ROOT, check=False, **_env_kwargs(extra)
        ).returncode

    def mark_ready(self, repo_slug: str, pr: int) -> bool:
        """`gh pr ready` (draft → ready); `True` при коде 0."""
        done = subprocess.run(
            ["gh", "pr", "ready", str(pr), "-R", repo_slug],
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode == 0

    def spec_runner(self, target_dir: str, args: list[str]) -> int:
        """`spec-runner <args>` в `target_dir`; код возврата как есть."""
        return subprocess.run(
            ["spec-runner", *args], cwd=target_dir, check=False
        ).returncode

    def comment(self, repo_slug: str, pr: int, body: str) -> None:
        """gh pr comment."""
        subprocess.run(
            ["gh", "pr", "comment", str(pr), "-R", repo_slug, "--body", body],
            check=True,
        )

    def author(
        self,
        call: AuthorCall,
        kind: str,
        subject: str,
        brief_context: dict[str, object] | None = None,
    ) -> LaunchOutcome:
        """Авторинг узла — только делегирование границе `author_launch`.

        Граница проверяет машину, харнесс (только claude, §13), допуск,
        профиль и пробу, запускает агента под песочницей и переносит файл
        узла в бандл; промпт строит `author_prompt` с путём записи агента.
        Исключение — `mode = "test"` из канонического конфига: агент идёт
        обычным пользовательским процессом claude (без sandbox-exec, допуска
        и токена связки), но через ту же границу.
        """
        return author_launch.launch_author(
            call,
            functools.partial(_call_prompt, call, kind, subject, brief_context),
        )

    def revise(
        self,
        call: AuthorCall,
        kind: str,
        subject: str,
        current: str,
        findings: str,
        decisions: str,
    ) -> LaunchOutcome:
        """Переписывание узла по замечаниям — только через границу автора."""
        return author_launch.launch_author(
            call,
            functools.partial(
                revise_prompt,
                kind,
                subject,
                call.bundle_dir,
                current=current,
                findings=findings,
                decisions=decisions,
            ),
        )

    def author_disp(
        self,
        target_dir: str,
        task: str,
        config_path: str,
        slug: str,
        resume: bool = False,
    ) -> LaunchOutcome:
        """disp-бэкенд behaviour-spec узла — вне v1 песочницы (дизайн §11).

        Координатор disp обязан писать в `.git` цели, поэтому под профилем
        §12 его не запустить; граница отказывает всегда, агент не стартует.
        Возврат — отдельным срезом, где граница стоит вокруг агентских
        подпроцессов disputatio.
        """
        return author_launch.refuse_disp()

    def _discovery(
        self, args: list[str], cwd: str, lock_fd: int | None = None
    ) -> _interview.DiscoveryReply:
        """Один вызов discovery CLI соседа + проверка границы (спека §6).

        `--frozen --project`: тот же способ, что у disputatio (`author_disp`).
        stdout захватывается целиком — envelope один на вызов; stderr
        сохраняется для диагностики, но в контракт не входит. `lock_fd` —
        дескриптор блокировки прогона (§11.4.5): передаётся соседу
        (`pass_fds`), и блокировка держится, пока жив его процесс.
        """
        argv = [
            "uv",
            "run",
            "--frozen",
            "--project",
            str(df_config.workspace_dir("discovery")),
            "discovery",
            *args,
        ]
        done = subprocess.run(
            argv,
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
            pass_fds=(lock_fd,) if lock_fd is not None else (),
        )
        return _interview.parse_reply(done.returncode, done.stdout, done.stderr)

    def discovery_start(
        self,
        frame: str,
        target: str,
        traces_to: str | None,
        upstream_path: str | None,
        cwd: str,
        *,
        session_id: str | None = None,
        lock_fd: int | None = None,
    ) -> _interview.DiscoveryReply:
        """`discovery start` (§11.4.6). С `upstream_path` (durable-копия из
        run_dir) — `--upstream` и НИКАКОГО `--traces-to`: сосед сам ставит
        `upstream.md` первым в `traces_to` и отказывает на дубле. Заданы оба —
        синтетический 1 до subprocess (инвариант порта)."""
        if upstream_path is not None and traces_to is not None:
            return _interview.DiscoveryReply(
                1,
                _interview.synthetic_envelope(
                    "upstream_path and traces_to together — the upstream goes "
                    "only through --upstream"
                ),
                "",
            )
        args = ["start", "--frame", frame, "--target", target]
        if upstream_path is not None:
            args += ["--upstream", upstream_path]
        elif traces_to:
            args += ["--traces-to", traces_to]
        if session_id is not None:
            args += ["--session-id", session_id]
        return self._discovery(args, cwd, lock_fd)

    def discovery_status(
        self, session_id: str, cwd: str, *, lock_fd: int | None = None
    ) -> _interview.DiscoveryReply:
        return self._discovery(["status", "--session", session_id], cwd, lock_fd)

    def discovery_brief(
        self, session_id: str, out_path: str, cwd: str, *, lock_fd: int | None = None
    ) -> _interview.DiscoveryReply:
        return self._discovery(
            ["brief", "--session", session_id, "--out", out_path], cwd, lock_fd
        )

    def discovery_approve(
        self,
        brief_path: str,
        repo: str,
        pr: int,
        path: str,
        cwd: str,
        *,
        lock_fd: int | None = None,
    ) -> _interview.DiscoveryReply:
        """`discovery approve` (§11.5): зеркало человеческого мержа в конверт.

        Код 20 у `approve` — невозможная форма (интервью не идёт) ⇒
        синтетический 1; код без envelope ловит `parse_reply`."""
        reply = self._discovery(
            ["approve", brief_path, "--repo", repo, "--pr", str(pr), "--path", path],
            cwd,
            lock_fd,
        )
        if reply.code == 20:
            return _interview.DiscoveryReply(
                1,
                _interview.synthetic_envelope(
                    "approve returned 20 — an impossible form"
                ),
                reply.stderr,
            )
        return reply

    @staticmethod
    def _ignored_files(target_dir: str, paths: list[str]) -> list[str]:
        """Явные пути-ФАЙЛЫ, которые ignore-правила цели исключают.

        `--no-index` (devtools#543): без него `check-ignore` считает
        отслеживаемый файл неигнорируемым, а `git add` такого файла под
        игнорируемым каталогом всё равно отказывает rc 1.
        """
        files = [p for p in paths if (Path(target_dir) / p).is_file()]
        if not files:
            return []
        done = subprocess.run(
            ["git", "check-ignore", "--no-index", "--stdin", "-z"],
            cwd=target_dir,
            input="\0".join(files) + "\0",
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode not in (0, 1):  # 1 — «ничего не игнорируется»
            raise RuntimeError(f"git check-ignore: {done.stderr.strip()}")
        return [p for p in done.stdout.split("\0") if p]

    def commit_paths(
        self,
        target_dir: str,
        paths: list[str],
        message: str,
        force_paths: tuple[str, ...] = (),
    ) -> None:
        """`git add -- <paths>` (явный список, не `-A`) + коммит.

        Круг 5 (codex-ревью PR #88): `git add -A` сгребал в коммит прогона
        чужие незакоммиченные изменения где угодно в `target_dir` — заменено
        на явный список путей (runner передаёт ровно `[bundle_dir]`). Пустой
        индекс после `add` (нечего коммитить) — не ошибка.

        `force_paths` — файлы, которые обязаны попасть в коммит даже под
        ignore-правилом репо-цели (`git add -f -- <file>`, поштучно, не
        каталогом): source-слой E1 `00-discovery/`. Живой прогон 2026-09-14
        (spec-runner#490): `.gitignore` цели держит `workstreams/*/spec/*` с
        carve-out только `!*.md`, подкаталог под него не попадает, и
        `git add -- <bundle_dir>` молча пропустил оба source-файла — бандл
        уехал PR-ом без источника, на который пинуется charter.
        """
        # devtools#479 (D1/D2): явно названный ФАЙЛ под ignore-правилом цели
        # вызывающий назвал намеренно (профиль стадии доставки, source-слой,
        # evidence) — он уходит в `add -f`, а не роняет обычный `add` rc 1.
        # Каталоги не форсятся: `add -f <dir>` притянул бы всё игнорируемое
        # внутри, и такой отказ остаётся громким.
        ignored = self._ignored_files(target_dir, paths)
        plain = [p for p in paths if p not in ignored]
        force_paths = tuple(dict.fromkeys([*force_paths, *ignored]))
        if plain:
            subprocess.run(["git", "add", "--", *plain], cwd=target_dir, check=True)
        if force_paths:
            # `--literal-pathspecs`: имя source-файла приходит из traces_to
            # engineer-брифа и может нести `[`, `*`, `?` — без literal git
            # прочёл бы их как glob и не нашёл бы файл (ревью #220).
            subprocess.run(
                ["git", "--literal-pathspecs", "add", "-f", "--", *force_paths],
                cwd=target_dir,
                check=True,
            )
        clean = subprocess.run(
            ["git", "diff", "--cached", "--quiet"],
            cwd=target_dir,
            check=False,
        )
        if clean.returncode == 0:
            return
        subprocess.run(["git", "commit", "-m", message], cwd=target_dir, check=True)

    def gate_check_s8(
        self,
        target_dir: str,
        bundle_dir: str,
        profile: str,
        *,
        act_mode: str,
        node_status: str | None = None,
    ) -> tuple[int, str]:
        """gate-check <bundle_dir> --profile <profile> --emit-verdicts.

        Фактическая сигнатура CLI (``gate-check --help``, пинованный
        steward, прогнано вручную при реализации): ``Usage: gate-check
        [OPTIONS] [spec_dir]`` — bundle-путь ПОЗИЦИОННЫЙ (``[spec_dir]``,
        default ``spec``), флага ``--bundle`` не существует. Опции:
        ``--profile <str>`` (default ``lite``), ``--emit-verdicts`` (пишет
        ``<repo-root>/.steward/gate_verdicts.jsonl``, contract
        gate-verdicts/v1, требует live git provenance).

        Возвращает ``(returncode, combined_output)`` (финальное ревью M-2):
        §5 требует, чтобы findings S8 сохранялись в леджере прогона и в теле
        remediation-issue, а не только код возврата.

        ``--act-mode`` обязателен с steward v0.2.0 (approval-facts v3, О14).
        """
        done = subprocess.run(
            [
                _gate_check_exe(),
                bundle_dir,
                "--profile",
                profile,
                "--emit-verdicts",
                *_act_args(act_mode, node_status),
            ],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        output = done.stdout + done.stderr
        return done.returncode, output

    def gate_snapshot_digest(
        self, target_dir: str, bundle_dir: str, *, candidate: bool
    ) -> tuple[int, str]:
        """`gate-check --print-snapshot-digest [--candidate] <dir>` (§7.2.3):
        дайджест снимка, к которому привязывается ответ провайдера."""
        flags = ["--candidate"] if candidate else []
        done = subprocess.run(
            [_gate_check_exe(), "--print-snapshot-digest", *flags, bundle_dir],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode, done.stdout.strip() or done.stderr

    def collect_gate_verdicts(self, target_dir: str, dest: str) -> bool:
        """Переносит <target>/.steward/gate_verdicts.jsonl в dest.

        Ретроспектива 2026-09-02 (@id:runner-s8-verdicts-cleanup):
        ``gate-check --emit-verdicts`` пишет verdicts в корень ЦЕЛЕВОГО
        репо — оставленный там файл делает чекаут грязным и спотыкает
        dirty-гард task_bridge на следующем шаге конвейера. Evidence
        переезжает в журнал прогона (dest); пустой ``.steward/``
        прибирается. Возвращает True, если файл был.
        """
        src = Path(target_dir) / ".steward" / "gate_verdicts.jsonl"
        if not src.exists():
            return False
        dest_path = Path(dest)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest_path))
        with contextlib.suppress(OSError):
            src.parent.rmdir()
        return True

    def gate_check_candidate(
        self,
        target_dir: str,
        bundle_dir: str,
        profile: str,
        *,
        act_mode: str,
        node_status: str | None = None,
    ) -> tuple[int, str]:
        """gate-check --candidate <bundle_dir> --profile <profile>.

        Публичный prospective-режим steward#140 (перепроверен на пине 68f46a9,
        docs/gate-check-candidate.md): проверяет содержимое каталога БЕЗ
        git-фактов; ref-зависимые гейты объявляются `not_evaluated` на
        stderr. Коды прежние: 0 чисто, 1 error-находки, 2 ошибка
        конфигурации. cwd=target_dir — профиль резолвится от репо, как в S8.
        ``--act-mode`` обязателен с steward v0.2.0 (О14).
        """
        done = subprocess.run(
            [
                _gate_check_exe(),
                "--candidate",
                bundle_dir,
                "--profile",
                profile,
                *_act_args(act_mode, node_status),
            ],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode, done.stdout + done.stderr

    def edge_check_level(
        self, state: object, run_dir: Path, wave: int, profile_path: Path
    ) -> object:
        """Edge-check всех рёбер волны (спека sequential-node-approval S6).

        Платный вызов ревьюера на каждое ребро — потому на `Ops`, как
        `author` и `gate_check_candidate`: стенды подменяют исход, не
        монкипатчат координатор. Возвращает `coordinator.LevelResult`
        (импорт локальный: координатор сам зависит от `Ops`).
        """
        from governance.edge_check.coordinator import run_level

        return run_level(
            state,  # type: ignore[arg-type]
            self,  # type: ignore[arg-type]
            run_dir,
            wave,
            profile_path,
            model=edge_check_model(),
        )

    def create_issue(
        self,
        repo_slug: str,
        title: str,
        body: str,
        *,
        labels: tuple[str, ...] = ("inbox",),
    ) -> int:
        """gh issue create -R <slug> [--label …]; номер из URL stdout.

        Метки по умолчанию — `inbox` (запрос соседа, ADR-ECO-006); issue
        ручной проверки в чужом репо идёт без меток (`labels=()`, #771).
        """
        flags = [f for label in labels for f in ("--label", label)]
        done = subprocess.run(
            [
                "gh",
                "issue",
                "create",
                "-R",
                repo_slug,
                *flags,
                "--title",
                title,
                "--body",
                body,
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        match = _ISSUE_URL_RE.search(done.stdout)
        if not match:
            raise RuntimeError(f"create_issue: no issue URL in {done.stdout!r}")
        return int(match.group(1))

    def find_issue(
        self,
        repo_slug: str,
        body_prefix: str,
        *,
        labels: tuple[str, ...] = ("inbox",),
        state: str = "open",
        author: str | None = None,
    ) -> int | None:
        """Номер issue (по умолчанию открытого inbox-issue), чьё body
        начинается с body_prefix; `labels`/`state`/`author` — фильтр списка
        (#771: issue ручной проверки — без меток, любого состояния, только
        свой, `author="@me"`: маркер в чужом issue не принимается за свой).

        `None` ТОЛЬКО когда такого issue нет; сбой самого запроса — rc != 0,
        битый или неожиданный по форме JSON — поднимает `RuntimeError` (как
        `find_pr`, F-5). Реконсиляция remediation-issue на S8 (круг 3,
        codex-ревью PR #88): гибель между `create_issue` и фиксацией op'а не
        должна читаться как «issue нет» и плодить дубликат.
        """
        done = subprocess.run(
            [
                "gh",
                "issue",
                "list",
                "-R",
                repo_slug,
                *[f for label in labels for f in ("--label", label)],
                "--state",
                state,
                *(["--author", author] if author else []),
                "--limit",
                "500",
                "--json",
                "number,body",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            raise RuntimeError(
                f"find_issue: gh issue list rc={done.returncode}: {done.stderr.strip()}"
            )
        try:
            found = json.loads(done.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"find_issue: invalid JSON: {done.stdout!r}") from exc
        if not isinstance(found, list):
            raise RuntimeError(f"find_issue: unexpected JSON shape: {done.stdout!r}")
        for item in found:
            body = item.get("body") or ""
            if body.startswith(body_prefix):
                return item["number"]
        return None

    def issue_state(self, repo_slug: str, number: int) -> str | None:
        """`OPEN`/`CLOSED` issue; любой сбой — `None` (украшение статуса)."""
        done = subprocess.run(
            ["gh", "issue", "view", str(number), "-R", repo_slug, "--json", "state"],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            return None
        try:
            found = json.loads(done.stdout)
        except json.JSONDecodeError:
            return None
        value = found.get("state") if isinstance(found, dict) else None
        return value if isinstance(value, str) else None

    def last_commit_touching(self, target_dir: str, rel_path: str) -> str | None:
        """SHA последнего коммита, изменившего rel_path; None — не менялся.

        HEAD проверяется ПЕРВЫМ: в репозитории без коммитов `git log`
        выходит с rc != 0, и трактовать это как сбой значило бы отказывать
        там, где ответ честно «истории нет» (замечание ревью PR #164).
        """
        if self.rev_parse(target_dir, "HEAD") is None:
            return None
        done = subprocess.run(
            ["git", "-C", target_dir, "log", "-1", "--format=%H", "--", rel_path],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            raise RuntimeError(
                f"last_commit_touching: git log rc={done.returncode}: "
                f"{done.stderr.strip()}"
            )
        sha = done.stdout.strip()
        return sha or None

    def prs_containing_commit(self, repo_slug: str, sha: str) -> list[dict]:
        """PR-ы, содержащие коммит (gh API). Сбой запроса — RuntimeError.

        Эндпоинт отдаёт REST-форму: `state: open|closed`, `merged_at`,
        `merge_commit_sha`, и `merged_by` в нём приходит **null** даже у
        вмерженного PR (проверено на живом ответе, замечание ревью #164).
        Поэтому здесь только нормализация состава: snake_case → ожидаемые
        ключи, `state` → OPEN|CLOSED|MERGED по факту `merged_at`. Подпись
        (`mergedBy`) берётся отдельным запросом `pr_facts` — см. Task 3.

        Запрос идёт `--paginate`: эндпоинт REST-пагинируемый (30 на
        страницу по умолчанию), а `_resolve_correction_pr` (§I7) на
        списке кандидатов держит гвард «ровно один» — усечение по первой
        странице выродило бы его в молчаливый выбор первого. `--slurp`
        для этого непригоден (`gh` 2.98: «the --slurp option is not
        supported with --jq»), поэтому jq-выражение остаётся прежним, а
        `--paginate` печатает ПО МАССИВУ НА СТРАНИЦУ подряд — отсюда
        разбор stdout как последовательности JSON-документов, а не
        одного (проверено живым `gh` на трёхстраничной выдаче).
        """
        done = subprocess.run(
            [
                "gh",
                "api",
                f"repos/{repo_slug}/commits/{sha}/pulls",
                "--paginate",
                "--jq",
                (
                    "[.[] | {number, "
                    'state: (if .merged_at then "MERGED" '
                    "else (.state | ascii_upcase) end), "
                    "baseRefName: .base.ref, mergedAt: .merged_at, "
                    "mergeCommit: .merge_commit_sha}]"
                ),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            raise RuntimeError(
                f"prs_containing_commit: gh api rc={done.returncode}: "
                f"{done.stderr.strip()}"
            )
        found: list[dict] = []
        decoder = json.JSONDecoder()
        text, pos = done.stdout, 0
        while True:
            while pos < len(text) and text[pos].isspace():
                pos += 1
            if pos >= len(text):
                return found
            try:
                page, pos = decoder.raw_decode(text, pos)
            except json.JSONDecodeError as exc:
                raise RuntimeError(
                    f"prs_containing_commit: invalid JSON: {done.stdout!r}"
                ) from exc
            if not isinstance(page, list):
                raise RuntimeError(
                    f"prs_containing_commit: unexpected JSON shape: {done.stdout!r}"
                )
            found.extend(page)

    def rev_parse(self, target_dir: str, ref: str) -> str | None:
        """SHA ссылки; None — ссылки нет (нормальный случай, не сбой)."""
        done = subprocess.run(
            ["git", "-C", target_dir, "rev-parse", "--verify", "--quiet", ref],
            capture_output=True,
            text=True,
            check=False,
        )
        return done.stdout.strip() or None

    def blob_in_commit(self, target_dir: str, sha: str, rel_path: str) -> str | None:
        """blob-хеш файла в коммите; None — файла в нём нет."""
        done = subprocess.run(
            ["git", "-C", target_dir, "rev-parse", f"{sha}:{rel_path}"],
            capture_output=True,
            text=True,
            check=False,
        )
        return done.stdout.strip() if done.returncode == 0 else None

    def commit_parent(self, target_dir: str, sha: str) -> str | None:
        """SHA первого родителя; None — корневой коммит либо нет коммита."""
        done = subprocess.run(
            ["git", "-C", target_dir, "rev-parse", "--verify", "--quiet", f"{sha}^1"],
            capture_output=True,
            text=True,
            check=False,
        )
        return done.stdout.strip() or None

    def show_file(self, target_dir: str, ref: str, path: str) -> str | None:
        """`git show <ref>:<path>` — содержимое файла в ревизии, или None.

        None — и когда ревизии нет, и когда файла в ней нет: у вызывающего
        оба случая означают одно (вывод не удался, §I8), различать нечего.
        """
        done = subprocess.run(
            ["git", "show", f"{ref}:{path}"],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        return done.stdout if done.returncode == 0 else None

    def commit_files(self, target_dir: str, sha: str) -> list[str] | None:
        """Пути, которые коммит `sha` меняет относительно родителя; None —
        ревизии нет (fail-closed у вызывающего)."""
        done = subprocess.run(
            ["git", "show", "--name-only", "--format=", sha],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            return None
        return [ln for ln in done.stdout.splitlines() if ln]

    def show_file_bytes(self, target_dir: str, ref: str, path: str) -> bytes | None:
        """`git show <ref>:<path>` as exact bytes, or None."""
        done = subprocess.run(
            ["git", "show", f"{ref}:{path}"],
            cwd=target_dir,
            capture_output=True,
            check=False,
        )
        return done.stdout if done.returncode == 0 else None

    def first_parent_changes(self, target_dir: str, ref: str) -> FirstParentRows | None:
        """First-parent `ref` (старые первыми): коммит, родители, изменения
        против ПЕРВОГО родителя (`--diff-merges=first-parent`, без
        переименований).

        Без pathspec намеренно: упрощение истории по пути скрыло бы
        merge-коммит, TREESAME второму родителю, — ровно доставку candidate.
        `None` — git не ответил (факт не установлен)."""
        done = subprocess.run(
            ["git", "-C", target_dir, *_FIRST_PARENT_LOG, ref],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            return None
        return _parse_first_parent(done.stdout)

    def _snapshot_url(self, repo_slug: str) -> str:
        """Источник снимка базы продукта — канонический URL из `repo_slug`
        (ревью d4).

        `origin` клона не читается: он может указывать на fork или копию.
        Другой источник — только переопределение метода в тестовом наследнике
        (локальный стенд); ни конфигурация, ни окружение его не задают."""
        return f"https://github.com/{repo_slug}.git"

    def _credential_helper(self) -> str:
        """Единственный credential helper fetch снимка — `gh` профиля runner'а."""
        return "!gh auth git-credential"

    def _snapshot_env(self, home: Path) -> dict[str, str]:
        """Изолированное окружение git снимка (d5, d6): переменные — из
        allowlist, конфигурации system/global нет, интерактивных запросов нет;
        `HOME` и `XDG_CONFIG_HOME` — пустой каталог снимка (ни `~/.netrc`, ни
        `~/.gitconfig`, ни чужой `gh` настоящего HOME); `gh` — профиль
        runner'а (`review_gh_config_dir()`, как прочие вызовы `gh` агента),
        абсолютный путь разрешён ДО подмены HOME."""
        env = {k: os.environ[k] for k in _SNAPSHOT_ENV_KEEP if k in os.environ}
        profile = review_gh_config_dir()
        env.update(
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_TERMINAL_PROMPT="0",
            GIT_ASKPASS="",
            SSH_ASKPASS="",
            HOME=str(home),
            XDG_CONFIG_HOME=str(home / ".config"),
            GH_CONFIG_DIR=str(profile.expanduser().resolve()),
            GH_PROMPT_DISABLED="1",
        )
        return env

    def _snapshot_git(
        self,
        git_dir: str,
        *args: str,
        text: bool = True,
        stdin: str | None = None,
    ) -> subprocess.CompletedProcess:
        """git над снимком: `--git-dir` временного репозитория, изолированное
        окружение с пустым `HOME` снимка (соседний каталог `home`), credential
        helper сброшен и задан явно. Токен в argv не попадает (его отдаёт
        helper через stdin/stdout git)."""
        return subprocess.run(
            [
                "git",
                f"--git-dir={git_dir}",
                "-c",
                "credential.helper=",
                "-c",
                f"credential.helper={self._credential_helper()}",
                *args,
            ],
            capture_output=True,
            text=text,
            input=stdin,
            check=False,
            env=self._snapshot_env(Path(git_dir).parent / "home"),
        )

    def snapshot_open(
        self, target_dir: str, repo_slug: str, branch: str
    ) -> Fact[SnapshotRepo]:
        """Свежий изолированный снимок ветки `branch` продукта `repo_slug`
        (ревью d3–d5).

        Временный bare-репозиторий (свой `config` без `url.*`; объекты
        продукта — через `objects/info/alternates`, в продукт ничего не
        пишется); fetch из `_snapshot_url(repo_slug)` в изолированном
        окружении; SHA полученного объекта. Конфигурация репозитория продукта,
        глобальная и системная, `GIT_*` окружения на источник и fetch не
        влияют. Неудача — `Unavailable`, временный каталог удалён; URL и
        токен в диагностику не попадают."""
        if not _REPO_SLUG.fullmatch(repo_slug):
            return unavailable(f"repo_slug {repo_slug!r} is not owner/repo")
        root = tempfile.mkdtemp(prefix="act-snapshot-")
        git_dir, home = str(Path(root) / "repo.git"), Path(root) / "home"
        try:
            home.mkdir()
            common = subprocess.run(
                [
                    "git",
                    "-C",
                    target_dir,
                    "rev-parse",
                    "--path-format=absolute",
                    "--git-common-dir",
                ],
                capture_output=True,
                text=True,
                check=False,
                env=self._snapshot_env(home),
            )
            if common.returncode != 0 or not common.stdout.strip():
                return unavailable("the product repository is unreadable")
            init = self._snapshot_git(
                git_dir, "init", "--quiet", "--bare", "--template="
            )
            if init.returncode != 0:
                return unavailable(
                    f"the snapshot is not created: code {init.returncode}"
                )
            alternates = Path(git_dir) / "objects" / "info" / "alternates"
            alternates.parent.mkdir(parents=True, exist_ok=True)
            alternates.write_text(
                f"{common.stdout.strip()}/objects\n", encoding="utf-8"
            )
            url = self._snapshot_url(repo_slug)
            done = self._snapshot_git(
                git_dir, *_SNAPSHOT_FETCH, url, f"+refs/heads/{branch}:refs/snap/base"
            )
            if done.returncode != 0:
                return unavailable(
                    f"fetch {repo_slug} {branch}: code {done.returncode}"
                )
            sha = self._snapshot_git(
                git_dir, "rev-parse", "--verify", "--quiet", "refs/snap/base^{commit}"
            ).stdout.strip()
            if not sha:
                return unavailable(f"snapshot {repo_slug} {branch} does not resolve")
            repo, root = SnapshotRepo(git_dir, sha, url), ""
            return Fact(Outcome.FOUND, repo, "ok")
        finally:
            if root:
                shutil.rmtree(root, ignore_errors=True)

    def snapshot_reader(self, repo: SnapshotRepo) -> Ops:
        """`Ops`, читающие git только из снимка (история, байты, входы, головы
        PR); прочее — форджа из allowlist либо `AttributeError`."""
        return cast(Ops, SnapshotOps(self, repo))

    def snapshot_close(self, repo: SnapshotRepo) -> None:
        """Удалить временный каталог снимка (репозиторий и пустой `home`)."""
        shutil.rmtree(Path(repo.git_dir).parent, ignore_errors=True)

    def show_repo_file_bytes(self, repo_slug: str, ref: str, path: str) -> bytes | None:
        """Read exact repository bytes through the durable forge API."""
        done = subprocess.run(
            [
                "gh",
                "api",
                (
                    f"repos/{repo_slug}/contents/{quote(path, safe='/')}"
                    f"?ref={quote(ref, safe='')}"
                ),
                "-H",
                "Accept: application/vnd.github.raw+json",
            ],
            capture_output=True,
            check=False,
        )
        return done.stdout if done.returncode == 0 else None

    def show_file_for_carry(self, target_dir: str, ref: str, path: str) -> str | None:
        """Строгое чтение §I11: текст / доказанно нет / исключение."""
        resolved = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if resolved.returncode != 0 or not resolved.stdout.strip():
            detail = resolved.stderr.strip() or "revision not found"
            raise RuntimeError(f"show_file_for_carry: {ref}: {detail}")

        listed = subprocess.run(
            ["git", "ls-tree", "-z", "--name-only", ref, "--", path],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if listed.returncode != 0:
            detail = listed.stderr.strip() or "git ls-tree failed"
            raise RuntimeError(f"show_file_for_carry: {ref}:{path}: {detail}")
        if not listed.stdout:
            return None

        done = subprocess.run(
            ["git", "show", f"{ref}:{path}"],
            cwd=target_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            detail = done.stderr.strip() or "git show failed"
            raise RuntimeError(f"show_file_for_carry: {ref}:{path}: {detail}")
        return done.stdout
