"""Факты форджа для brief-PR, комментариев и версий политики (спека §11.4.6).

Каждый факт — `Fact`: неполнота (страница без `pageInfo`, курсор без
продвижения, голова PR сменилась между страницами, список упёрся в лимит)
даёт `UNAVAILABLE`, а не «то, что успели прочитать». Поля по состояниям PR:
`merged_*` обязательны у `MERGED` и пусты у `OPEN`/`CLOSED`.

Методы — миксин `BriefFactsMixin` к `RealOps` и к узкому проверяльщику
brief-PR `brief_merge_check` (его исполняет `human-merge.sh`): модуль
самодостаточен — только `subprocess` (`gh`), `facts` и `policy_rule`, без
`ops.py`. Поэтому он под authority-root и харнесс-гвардом (ревью #573).

Синтетическая политика `mode = "test"` (план 3a) — шов здесь, в одном месте
для RealOps и проверяльщика: на координаты `policy_rule.TEST_POLICY_SOURCE`
факты политики отвечают из конфига (`synthetic_*`), не вызывая `gh`.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from typing import Any

from governance import policy_rule
from governance.facts import Fact, Outcome, unavailable

PR_STATES = ("OPEN", "CLOSED", "MERGED")
#: Лимит `gh pr list`: ответ ровно такой длины не доказывает полноты.
PR_LIST_LIMIT = 100
#: Потолок файлов в REST compare: ответ такой длины не доказывает полноты.
COMPARE_FILES_CAP = 300

_BRIEF_PR_QUERY = (
    "query($o:String!,$n:String!,$p:Int!,$c:String){"
    "repository(owner:$o,name:$n){pullRequest(number:$p){"
    "state baseRefName headRefName headRefOid mergedAt "
    "mergedBy{login} mergeCommit{oid} "
    "files(first:100,after:$c){nodes{path changeType} "
    "pageInfo{hasNextPage endCursor}}}}}"
)
_PR_COMMENTS_QUERY = (
    "query($o:String!,$n:String!,$p:Int!,$c:String){"
    "repository(owner:$o,name:$n){pullRequest(number:$p){headRefOid "
    "comments(first:100,after:$c){nodes{id author{login} body createdAt "
    "lastEditedAt} pageInfo{hasNextPage endCursor}}}}}"
)
_DEFAULT_BRANCH_QUERY = (
    "query($o:String!,$n:String!){repository(owner:$o,name:$n){"
    "defaultBranchRef{name target{oid}}}}"
)
#: Последний коммит, тронувший `path`, в истории от `sha` включительно.
_TOUCHED_QUERY = (
    "query($o:String!,$n:String!,$s:GitObjectID!,$p:String!){"
    "repository(owner:$o,name:$n){object(oid:$s){"
    "... on Commit{history(first:1,path:$p){nodes{oid}}}}}}"
)


@dataclass(frozen=True)
class BriefPrFacts:
    """Факты PR, которые судят brief-PR (§11.4.2 п.3, §11.3 п.4)."""

    number: int
    state: str
    base_ref: str
    head_ref: str
    head_sha: str
    files: tuple[tuple[str, str], ...]
    merged_by: str | None
    merged_at: str | None
    merge_commit: str | None


@dataclass(frozen=True)
class PrComment:
    """Комментарий PR; `last_edited_at` — `None`, только если правок не было."""

    id: str
    author: str
    body: str
    created_at: str
    last_edited_at: str | None


@dataclass(frozen=True)
class DefaultBranch:
    """Ветка по умолчанию и её неизменяемая голова на момент чтения."""

    name: str
    sha: str


def _nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value)


def _gh(args: list[str]) -> str | None:
    done = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    return done.stdout if done.returncode == 0 else None


#: Политика подписи §I12 (спека approval-policy §4.1): версия — последний
#: коммит ветки, тронувший путь; содержимое — по `object(oid:)` +
#: `file(path:)`, где «коммита нет» и «пути нет» — два разных положительных
#: отсутствия (REST 404 их сливает с недоступностью).
_POLICY_VERSION_QUERY = (
    "query($o:String!,$n:String!,$q:String!,$p:String!){"
    "repository(owner:$o,name:$n){ref(qualifiedName:$q){target{"
    "... on Commit{history(first:1,path:$p){nodes{oid}}}}}}}"
)
_REPO_FILE_QUERY = (
    "query($o:String!,$n:String!,$s:GitObjectID!,$p:String!){"
    "repository(owner:$o,name:$n){object(oid:$s){"
    "... on Commit{file(path:$p){object{"
    "... on Blob{text isBinary isTruncated}}}}}}}"
)


def _test_policy(ref: str, path: str) -> policy_rule.TestPolicy | Fact | None:
    """Текущая синтетическая политика для `ref`/`path` координат test.

    None — ref/path не те или режим не test (политики нет); Fact —
    конфиг не читается (UNAVAILABLE: поправьте конфиг и повторите)."""
    _, test_ref, test_path = policy_rule.TEST_POLICY_SOURCE
    if (ref, path) != (test_ref, test_path):
        return None
    try:
        return policy_rule.test_policy()
    except RuntimeError as exc:
        return unavailable(f"synthetic test policy: {exc}")


def _is_test_repo(repo_slug: str) -> bool:
    return repo_slug == policy_rule.TEST_POLICY_SOURCE[0]


_NO_TEST_POLICY = "no synthetic test policy (mode is not test)"


def synthetic_version_fact(repo_slug: str, ref: str, path: str) -> Fact[str] | None:
    """Версия синтетической политики; None — координаты не test (иди в gh)."""
    if not _is_test_repo(repo_slug):
        return None
    policy = _test_policy(ref, path)
    if isinstance(policy, Fact):
        return policy
    if policy is None:
        return Fact(Outcome.ABSENT, None, _NO_TEST_POLICY)
    return Fact(Outcome.FOUND, policy.sha, f"synthetic test policy {policy.sha}")


def synthetic_version_at_fact(
    repo_slug: str, ref: str, path: str, sha: str
) -> Fact[bool] | None:
    """`sha` — версия синтетической политики, только если он текущий (истории
    нет); None — координаты не test."""
    if not _is_test_repo(repo_slug):
        return None
    policy = _test_policy(ref, path)
    if isinstance(policy, Fact):
        return policy
    current = policy is not None and policy.sha == sha
    return Fact(
        Outcome.FOUND,
        current,
        f"{sha} {'is' if current else 'is not'} the current synthetic test policy",
    )


def synthetic_file_fact(repo_slug: str, sha: str, path: str) -> Fact[str] | None:
    """Состав синтетической политики версии `sha`; иная версия — ABSENT;
    None — координаты не test."""
    if not _is_test_repo(repo_slug):
        return None
    policy = _test_policy(policy_rule.TEST_POLICY_SOURCE[1], path)
    if isinstance(policy, Fact):
        return policy
    if policy is None or policy.sha != sha:
        return Fact(Outcome.ABSENT, None, f"no synthetic test policy {sha}")
    return Fact(Outcome.FOUND, policy.content, f"synthetic test policy {sha}")


def _only_not_found(payload: dict, at: tuple[str, ...]) -> bool:
    """Все ошибки ответа — `NOT_FOUND` ровно по `at`, а значение там — null."""
    errors = payload.get("errors")
    if not isinstance(errors, list) or not errors:
        return False
    for err in errors:
        if not isinstance(err, dict) or err.get("type") != "NOT_FOUND":
            return False
        if err.get("path") != list(at):
            return False
    node: object = payload.get("data")
    for key in at:
        if not isinstance(node, dict) or key not in node:
            return False
        node = node[key]
    return node is None


class BriefFactsMixin:
    """Факты форджа brief-маршрута поверх `_graphql_repository` хоста."""

    def _graphql_repository(
        self,
        query: str,
        *,
        not_found_at: tuple[str, ...] | None = None,
        **variables: str,
    ) -> dict | None:
        """`data.repository` ответа GraphQL либо None на ЛЮБОЙ сбой.

        `-F` для всех переменных, как у `remote_branch_head_fact`: строки
        (в т.ч. `GitObjectID`) уходят как есть, конвертируются только
        `true/false/null/целые`.

        `not_found_at` — единственное исключение из «ненулевой код = сбой»:
        GitHub на отсутствующий путь отвечает `data` с `null` в этом месте И
        `errors: [{type: NOT_FOUND, path: <это место>}]`, а `gh` выходит с
        кодом 1 (замер 2026-10-10, живая приёмка E2). Такой ответ принимается,
        только если КАЖДАЯ ошибка — `NOT_FOUND` ровно по `not_found_at`, а
        значение там — `null`; любая иная форма — сбой.
        """
        argv = ["gh", "api", "graphql", "-f", f"query={query}"]
        for key, value in variables.items():
            argv += ["-F", f"{key}={value}"]
        done = subprocess.run(argv, capture_output=True, text=True, check=False)
        try:
            payload = json.loads(done.stdout)
            repository = payload["data"]["repository"]
        except (json.JSONDecodeError, KeyError, TypeError):
            return None
        if not isinstance(repository, dict):
            return None
        if done.returncode == 0 and "errors" not in payload:
            return repository
        if not_found_at is None or not _only_not_found(payload, not_found_at):
            return None
        return repository

    def policy_version_fact(self, repo_slug: str, branch: str, path: str) -> Fact[str]:
        """SHA последнего коммита `branch`, тронувшего `path` (спека S5).

        `ref: null` — ветки нет (ABSENT); пустая история — файла по пути
        никогда не было (ABSENT); коммит удаления файла история включает —
        отсутствие тогда ловит `repo_file_fact`. Любая иная форма — UNAVAILABLE.
        """
        synthetic = synthetic_version_fact(repo_slug, branch, path)
        if synthetic is not None:
            return synthetic
        owner, name = repo_slug.split("/", 1)
        repository = self._graphql_repository(
            _POLICY_VERSION_QUERY,
            o=owner,
            n=name,
            q=f"refs/heads/{branch}",
            p=path,
        )
        what = f"version of {repo_slug}:{path}@{branch}"
        if repository is None or "ref" not in repository:
            return unavailable(f"{what}: request failed")
        ref = repository["ref"]
        if ref is None:
            return Fact(Outcome.ABSENT, None, f"no branch {branch} in {repo_slug}")
        try:
            nodes = ref["target"]["history"]["nodes"]
        except (KeyError, TypeError):
            return unavailable(f"{what}: unexpected response shape")
        if not isinstance(nodes, list):
            return unavailable(f"{what}: unexpected history shape")
        if not nodes:
            return Fact(
                Outcome.ABSENT,
                None,
                f"{path} never existed in {repo_slug}@{branch}",
            )
        oid = nodes[0].get("oid") if isinstance(nodes[0], dict) else None
        if not isinstance(oid, str) or not oid:
            return unavailable(f"{what}: empty SHA")
        return Fact(Outcome.FOUND, oid, f"{path}: last commit {oid}")

    def repo_file_fact(self, repo_slug: str, sha: str, path: str) -> Fact[str]:
        """Текст `path` в коммите `sha`: FOUND / ABSENT / UNAVAILABLE."""
        synthetic = synthetic_file_fact(repo_slug, sha, path)
        if synthetic is not None:
            return synthetic
        owner, name = repo_slug.split("/", 1)
        repository = self._graphql_repository(
            _REPO_FILE_QUERY,
            not_found_at=("repository", "object", "file"),
            o=owner,
            n=name,
            s=sha,
            p=path,
        )
        what = f"{repo_slug}@{sha}:{path}"
        if repository is None or "object" not in repository:
            return unavailable(f"{what}: request failed")
        commit = repository["object"]
        if commit is None:
            return Fact(Outcome.ABSENT, None, f"no commit {sha} in {repo_slug}")
        # Отсутствующее поле `file` — неполный ответ (или объект не коммит),
        # а не «файла нет»: только явный `file: null` — установленное
        # отсутствие (ревью плана engineer-маршрута, A8).
        if not isinstance(commit, dict) or "file" not in commit:
            return unavailable(f"{what}: response without the file field")
        entry = commit["file"]
        if entry is None:
            return Fact(Outcome.ABSENT, None, f"no {path} in {repo_slug}@{sha}")
        blob = entry.get("object") if isinstance(entry, dict) else None
        # Полный текст доказан только явными `isBinary: false` и
        # `isTruncated: false` при строковом `text`: отсутствие поля, `null`
        # и иной тип — неполный ответ, не «текст целиком» (ревью плана, A10).
        if (
            not isinstance(blob, dict)
            or not isinstance(blob.get("text"), str)
            or blob.get("isBinary") is not False
            or blob.get("isTruncated") is not False
        ):
            return unavailable(f"{what}: content not read")
        text = blob["text"]
        return Fact(Outcome.FOUND, text, f"{path}@{sha} read")

    def _pr_pages(
        self, query: str, key: str, repo_slug: str, pr: int
    ) -> tuple[dict, list[Any]] | str:
        """Все страницы списка `key` PR; строка — причина неполноты."""
        owner, name = repo_slug.split("/", 1)
        nodes: list[Any] = []
        first: dict | None = None
        cursor: str | None = None
        while True:
            variables = {"o": owner, "n": name, "p": str(pr)}
            if cursor is not None:
                variables["c"] = cursor
            repository = self._graphql_repository(query, **variables)
            node = (repository or {}).get("pullRequest")
            block = node.get(key) if isinstance(node, dict) else None
            if not isinstance(block, dict) or not isinstance(block.get("nodes"), list):
                return "request failed or response without a list"
            info = block.get("pageInfo")
            if not isinstance(info, dict) or not isinstance(
                info.get("hasNextPage"), bool
            ):
                return "page without pageInfo — completeness not proven"
            if first is None:
                first = node
            elif node.get("headRefOid") != first.get("headRefOid"):
                return "PR head changed between pages"
            nodes.extend(block["nodes"])
            if not info["hasNextPage"]:
                return first, nodes
            nxt = info.get("endCursor")
            if not _nonempty(nxt) or nxt == cursor:
                return "cursor does not advance"
            cursor = nxt

    def brief_pr_fact(self, repo_slug: str, pr: int) -> Fact[BriefPrFacts]:
        """Факты PR по состояниям; форма, которой у состояния нет, — UNAVAILABLE."""
        what = f"PR {repo_slug}#{pr}"
        got = self._pr_pages(_BRIEF_PR_QUERY, "files", repo_slug, pr)
        if isinstance(got, str):
            return unavailable(f"{what}: {got}")
        node, files = got
        state = node.get("state")
        heads = (
            node.get("baseRefName"),
            node.get("headRefName"),
            node.get("headRefOid"),
        )
        merged_by, merge_commit = node.get("mergedBy"), node.get("mergeCommit")
        if not all(v is None or isinstance(v, dict) for v in (merged_by, merge_commit)):
            return unavailable(f"{what}: mergedBy/mergeCommit is not an object")
        merged = (
            (merged_by or {}).get("login"),
            node.get("mergedAt"),
            (merge_commit or {}).get("oid"),
        )
        if state not in PR_STATES or not all(_nonempty(v) for v in heads):
            return unavailable(f"{what}: unexpected shape (state={state!r})")
        if state == "MERGED" and not all(_nonempty(v) for v in merged):
            return unavailable(f"{what}: MERGED without a complete merge event")
        if state != "MERGED" and any(v is not None for v in merged):
            return unavailable(f"{what}: {state} with merge fields")
        pairs: list[tuple[str, str]] = []
        for entry in files:
            path = entry.get("path") if isinstance(entry, dict) else None
            change = entry.get("changeType") if isinstance(entry, dict) else None
            if not _nonempty(path) or not _nonempty(change):
                return unavailable(f"{what}: broken file node")
            pairs.append((str(path), str(change).lower()))
        facts = BriefPrFacts(
            number=pr,
            state=str(state),
            base_ref=str(heads[0]),
            head_ref=str(heads[1]),
            head_sha=str(heads[2]),
            files=tuple(pairs),
            merged_by=merged[0],
            merged_at=merged[1],
            merge_commit=merged[2],
        )
        return Fact(Outcome.FOUND, facts, f"{what} read")

    def pr_comments_fact(self, repo_slug: str, pr: int) -> Fact[list[PrComment]]:
        """Все комментарии PR; узел без поля `lastEditedAt` — UNAVAILABLE."""
        what = f"comments of {repo_slug}#{pr}"
        got = self._pr_pages(_PR_COMMENTS_QUERY, "comments", repo_slug, pr)
        if isinstance(got, str):
            return unavailable(f"{what}: {got}")
        comments: list[PrComment] = []
        for c in got[1]:
            # Отсутствующее поле — неполный ответ (UNAVAILABLE); явный `null`
            # — установленный факт: `lastEditedAt: null` — правок не было,
            # `author: null` — учётка удалена (автор неизвестен, такое
            # подтверждение недействительно, но факт о нём установлен).
            if not isinstance(c, dict) or not {"lastEditedAt", "author"} <= set(c):
                return unavailable(f"{what}: node without lastEditedAt/author")
            raw_author = c["author"]
            if raw_author is None:
                author = ""
            elif isinstance(raw_author, dict) and _nonempty(raw_author.get("login")):
                author = str(raw_author["login"])
            else:
                return unavailable(f"{what}: comment author not read")
            edited = c["lastEditedAt"]
            if not all(_nonempty(c.get(k)) for k in ("id", "body", "createdAt")) or (
                edited is not None and not _nonempty(edited)
            ):
                return unavailable(f"{what}: broken comment node")
            comments.append(
                PrComment(
                    id=c["id"],
                    author=author,
                    body=c["body"],
                    created_at=c["createdAt"],
                    last_edited_at=edited,
                )
            )
        return Fact(Outcome.FOUND, comments, f"{len(comments)} comments")

    def find_brief_pr_fact(self, repo_slug: str, head_ref: str) -> Fact[list[int]]:
        """Номера PR (любое состояние) с головой `head_ref`."""
        out = _gh(
            [
                "pr",
                "list",
                "--repo",
                repo_slug,
                "--head",
                head_ref,
                "--state",
                "all",
                "--json",
                "number",
                "--limit",
                str(PR_LIST_LIMIT),
            ]
        )
        what = f"PRs of branch {head_ref}"
        try:
            items = json.loads(out or "x")
        except json.JSONDecodeError:
            return unavailable(f"{what}: request failed")
        if not isinstance(items, list) or not all(
            isinstance(i, dict) and type(i.get("number")) is int for i in items
        ):
            return unavailable(f"{what}: unexpected response shape")
        numbers = sorted(int(i["number"]) for i in items)
        if len(numbers) >= PR_LIST_LIMIT:
            return unavailable(f"{what}: hit the limit {PR_LIST_LIMIT}")
        return Fact(Outcome.FOUND, numbers, f"{len(numbers)} PR")

    def default_branch_fact(self, repo_slug: str) -> Fact[DefaultBranch]:
        """Ветка по умолчанию и SHA её головы."""
        owner, name = repo_slug.split("/", 1)
        repository = self._graphql_repository(_DEFAULT_BRANCH_QUERY, o=owner, n=name)
        ref = (repository or {}).get("defaultBranchRef") or {}
        branch, sha = ref.get("name"), (ref.get("target") or {}).get("oid")
        if not _nonempty(branch) or not _nonempty(sha):
            return unavailable(f"default branch of {repo_slug} not read")
        return Fact(Outcome.FOUND, DefaultBranch(str(branch), str(sha)), "read")

    def policy_version_fact_at(
        self, repo_slug: str, ref: str, path: str, sha: str
    ) -> Fact[bool]:
        """`sha` — версия политики: в истории `ref` (или равен голове) и менял `path`.

        `compare <sha>...<ref>`: `sha` — base, голова `ref` — head; base-предок
        даёт `ahead`, равенство — `identical`; `behind`/`diverged` — не версия.
        «Менял `path`»: последний коммит, тронувший `path`, в истории от `sha`
        включительно — сам `sha`.
        """
        synthetic = synthetic_version_at_fact(repo_slug, ref, path, sha)
        if synthetic is not None:
            return synthetic
        out = _gh(
            ["api", f"repos/{repo_slug}/compare/{sha}...{ref}", "--jq", ".status"]
        )
        status = (out or "").strip()
        owner, name = repo_slug.split("/", 1)
        if status not in ("ahead", "identical", "behind", "diverged"):
            return self._sha_absent_or_unavailable(owner, name, sha, path, ref)
        if status in ("behind", "diverged"):
            return Fact(
                Outcome.FOUND, False, f"{sha} is not in the history of {ref} ({status})"
            )
        repository = self._graphql_repository(
            _TOUCHED_QUERY, o=owner, n=name, s=sha, p=path
        )
        commit = (repository or {}).get("object")
        try:
            nodes = commit["history"]["nodes"]
        except (KeyError, TypeError):
            return unavailable(f"history of {path} from {sha}: not read")
        if not isinstance(nodes, list) or (
            nodes
            and not (isinstance(nodes[0], dict) and _nonempty(nodes[0].get("oid")))
        ):
            return unavailable(f"history of {path} from {sha}: unexpected shape")
        touched = (
            bool(nodes) and isinstance(nodes[0], dict) and nodes[0].get("oid") == sha
        )
        return Fact(
            Outcome.FOUND,
            touched,
            f"{sha} {'changed' if touched else 'did not change'} {path}",
        )

    def _sha_absent_or_unavailable(
        self, owner: str, name: str, sha: str, path: str, ref: str
    ) -> Fact[bool]:
        """compare не дал статуса: несуществующий `sha` (REST 404) — установленный
        факт «не версия», а не недоступность форджа (иначе чужой комментарий с
        выдуманным sha навсегда держал бы «повторите»). Различает GraphQL:
        `object: null` при прочитанном `repository` — коммита нет."""
        repository = self._graphql_repository(
            _TOUCHED_QUERY, o=owner, n=name, s=sha, p=path
        )
        if isinstance(repository, dict) and "object" in repository:
            if repository["object"] is None:
                return Fact(Outcome.FOUND, False, f"{sha}: no such commit")
        return unavailable(f"compare {sha}...{ref}: not established")

    def compare_files_fact(
        self, repo_slug: str, base: str, head: str
    ) -> Fact[tuple[tuple[str, str], ...]]:
        """Файлы диапазона `base...head` (REST compare); у потолка — UNAVAILABLE."""
        out = _gh(
            [
                "api",
                f"repos/{repo_slug}/compare/{base}...{head}",
                "--jq",
                "[.files[] | [.filename, .status]]",
            ]
        )
        try:
            rows = json.loads(out or "x")
        except json.JSONDecodeError:
            return unavailable(f"compare {base}...{head}: not read")
        if not isinstance(rows, list) or not all(
            isinstance(row, list) and len(row) == 2 and all(_nonempty(v) for v in row)
            for row in rows
        ):
            return unavailable(f"compare {base}...{head}: unexpected shape")
        pairs = tuple((str(f), str(s)) for f, s in rows)
        if len(pairs) >= COMPARE_FILES_CAP:
            return unavailable(
                f"compare {base}...{head}: hit the cap {COMPARE_FILES_CAP}"
            )
        return Fact(Outcome.FOUND, pairs, f"{len(pairs)} files")
