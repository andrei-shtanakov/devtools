"""acceptance_provenance — происхождение штампа для гейта [x] (спека §7.2a п.6).

Зелёный только при установленном акте, связанном с ЭТИМ закрытием:
штамп = подписанное предложение (в accepted_merge) с разрешёнными правками;
PR accepted_pr этого репо влит в default, его мерж-коммит = accepted_merge,
правит ровно этот файл; политика — из доверенного источника по пину
предложения; нужен ли человек — по графу на bundle_pin; подписант
предложения — человек из снимка (или, только test, агент). Любой
неустановленный факт — находка (красный).
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
from pathlib import Path
from typing import Protocol

from governance import criteria_accept, criteria_graph, df_config, policy_rule
from governance.frontmatter import split_frontmatter


def agent_login() -> str:
    """Учётка агента — env `REVIEW_LOGIN`, иначе `accounts.agent` конфига
    DarkFactory (`df_config.agent_login`; гейт CI без конфига задаёт env).

    Не из `ops.py`: модуль и всё, что решает правило гейта, — под
    authority-root (решение владельца 2026-10-02); `ops.py` туда не входит, и
    источник в нём ослаблялся бы агентским PR. Конфиг читается при каждом
    вызове."""
    return df_config.agent_login()


CLOSURE_NAME = "90-acceptance-closure.md"
_NODES = ("10-requirements.md", "15-behaviour-spec.md", "25-acceptance.md")
_SOURCE = re.compile(r"^github:(?P<repo>[^@]+)@(?P<sha>[0-9a-f]{40}):(?P<path>.+)$")
_SHA = re.compile(r"^[0-9a-f]{40}$")  # ссылки из файла — только SHA, не опции git


class Forge(Protocol):
    """Факты форджи для гейта; None — не установлено."""

    def pr_facts(self, slug: str, pr: int) -> dict | None: ...

    def pr_files(self, slug: str, pr: int) -> list[str] | None: ...

    def default_branch(self, slug: str) -> str | None: ...

    def policy_file(self, repo: str, sha: str, path: str) -> str | None: ...

    def policy_on_ref(self, repo: str, sha: str, ref: str) -> bool | None: ...


def _gh(*args: str) -> str | None:
    try:
        done = subprocess.run(
            ["gh", *args], capture_output=True, text=True, check=False
        )
    except OSError:
        return None
    return done.stdout if done.returncode == 0 else None


def _gh_json(*args: str) -> object | None:
    out = _gh(*args)
    try:
        return json.loads(out) if out is not None else None
    except json.JSONDecodeError:
        return None


class RealForge:
    """Форджа через `gh` (в CI — `GH_TOKEN`); любой сбой — None. Собственные
    вызовы, не `ops.py`: зависимости правила гейта — под authority-root."""

    def pr_facts(self, slug: str, pr: int) -> dict | None:
        v = _gh_json(
            "pr",
            "view",
            str(pr),
            "-R",
            slug,
            "--json",
            "state,baseRefName,mergeCommit,mergedBy",
        )
        return v if isinstance(v, dict) else None

    def pr_files(self, slug: str, pr: int) -> list[str] | None:
        v = _gh_json("pr", "view", str(pr), "-R", slug, "--json", "files")
        files = v.get("files") if isinstance(v, dict) else None
        if not isinstance(files, list):
            return None
        paths = [f.get("path") for f in files if isinstance(f, dict)]
        return paths if all(isinstance(p, str) for p in paths) else None

    def default_branch(self, slug: str) -> str | None:
        v = _gh_json("repo", "view", slug, "--json", "defaultBranchRef")
        ref = v.get("defaultBranchRef") if isinstance(v, dict) else None
        name = ref.get("name") if isinstance(ref, dict) else None
        return name if isinstance(name, str) and name else None

    def policy_file(self, repo: str, sha: str, path: str) -> str | None:
        v = _gh_json("api", f"repos/{repo}/contents/{path}?ref={sha}")
        if not isinstance(v, dict) or v.get("encoding") != "base64":
            return None
        try:
            return base64.b64decode(str(v.get("content", ""))).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return None

    def policy_on_ref(self, repo: str, sha: str, ref: str) -> bool | None:
        """SHA политики — в истории `ref`. GitHub compare `BASE...HEAD` даёт
        статус HEAD относительно BASE: при BASE=sha, HEAD=ref «sha — предок
        ref» ⇔ `ahead`/`identical` (ревью круга 5 R5-M1: было перевёрнуто)."""
        v = _gh_json("api", f"repos/{repo}/compare/{sha}...{ref}?per_page=1")
        status = v.get("status") if isinstance(v, dict) else None
        if status in ("ahead", "identical"):
            return True
        if status in ("behind", "diverged"):
            return False
        return None


def _show(repo: Path, ref: str, path: str) -> str | None:
    try:
        # text=True — universal newlines, как у `read_text` в `pin_current`
        # (ревью круга 6 m6-2: иначе CRLF-узел давал ложный красный)
        done = subprocess.run(
            ["git", "-C", str(repo), "show", f"{ref}:{path}"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    except UnicodeDecodeError:  # R5 m-c: находка, не трейсбек
        return None
    return done.stdout if done.returncode == 0 else None


def pin_current(repo: Path, spec_dir: str, bundle_pin: object) -> bool | None:
    """Узлы на пине = узлам проверяемой ревизии (рабочее дерево гейта).

    Пин пишет автор файла (для test-only — агент): без этой сверки старый
    test-only пин или устаревший штамп прятали бы ручные критерии текущего
    бандла (ревью круга 4 R4-B1). None — не прочитано."""
    if not isinstance(bundle_pin, str) or not _SHA.match(bundle_pin):
        return None
    for n in _NODES:
        at_pin = _show(repo, bundle_pin, f"{spec_dir}/{n}")
        here = repo / spec_dir / n
        if at_pin is None or not here.is_file():
            return None
        try:
            current = here.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return None
        if at_pin != current:
            return False
    return True


def human_needed(repo: Path, spec_dir: str, bundle_pin: object) -> bool | None:
    """Нужен ли человек — по графу узлов на пине (§7.2a п.1); None — не прочитан."""
    if not isinstance(bundle_pin, str) or not _SHA.match(bundle_pin):
        return None
    texts = [_show(repo, bundle_pin, f"{spec_dir}/{n}") for n in _NODES]
    if any(t is None for t in texts):
        return None
    req, beh, acc = (t or "" for t in texts)
    return criteria_graph.human_criteria(criteria_graph.build_graph(req, beh, acc)) > 0


def _trusted_accounts(source: object, forge: Forge) -> frozenset[str] | None:
    """Состав политики по пину предложения — только из SSOT-источника."""
    m = _SOURCE.match(source) if isinstance(source, str) else None
    if m is None:
        return None
    try:
        repo, _ref, path = policy_rule.policy_source()
    except RuntimeError:
        return None
    if (m["repo"], m["path"]) != (repo, path):
        return None
    if forge.policy_on_ref(repo, m["sha"], _ref) is not True:
        return None
    content = forge.policy_file(repo, m["sha"], path)
    return policy_rule.policy_accounts(content) if content is not None else None


def stamp_findings(
    repo: Path,
    spec_dir: str,
    text: str,
    *,
    slug: str | None,
    forge: Forge | None,
    agent: str | None = None,
) -> list[str]:
    """Пусто — штамп доказан актом, связанным с этим закрытием.

    `agent` — учётка агента, по умолчанию `agent_login()` (конфиг); предикат
    `criteria_close` берёт её из профиля (`ops.agent_login()`). Разойтись они
    могут только в ложный красный, не в зелёный (ревью круга 4 R4-m7)."""
    rel = f"{spec_dir}/{CLOSURE_NAME}"
    try:
        meta, _ = split_frontmatter(text)
    except ValueError:
        return ["stamp frontmatter does not parse"]
    merge, pr = meta.get("accepted_merge"), meta.get("accepted_pr")
    if not isinstance(merge, str) or not _SHA.match(merge) or not isinstance(pr, int):
        return ["stamp without accepted_merge (SHA) / accepted_pr"]
    proposal = _show(repo, merge, rel)
    if proposal is None:
        return [f"proposal at {merge[:12]} not read (git history?)"]
    try:
        expected = criteria_accept.stamp_text(proposal, merge_oid=merge, pr=pr)
    except ValueError:
        return [f"not a proposal at {merge[:12]} (status ≠ proposed)"]
    if expected != text:
        return ["stamp ≠ the signed proposal (edited after signing?)"]
    if slug is None or forge is None:
        return ["forge/repository not established — provenance cannot be checked"]
    facts = forge.pr_facts(slug, pr)
    files = forge.pr_files(slug, pr)
    default = forge.default_branch(slug)
    if facts is None or files is None or default is None:
        return [f"facts of PR #{pr} not received"]
    commit = facts.get("mergeCommit")
    oid = commit.get("oid") if isinstance(commit, dict) else None
    out = [
        why
        for bad, why in (
            (facts.get("state") != "MERGED", f"PR #{pr} is not merged"),
            (
                facts.get("baseRefName") != default,
                f"PR #{pr} is merged not into {default}",
            ),
            (oid != merge, f"accepted_merge ≠ the merge commit of PR #{pr}"),
            (files != [rel], f"PR #{pr} changes more than {rel}: {files}"),
        )
        if bad
    ]
    if out:
        return out
    pmeta, _ = split_frontmatter(proposal)
    current = pin_current(repo, spec_dir, pmeta.get("bundle_pin"))
    if current is None:
        return ["bundle nodes at the proposal pin not read"]
    if not current:
        return [
            (
                "the stamp is not for the current bundle: nodes at the pin ≠ "
                "nodes of the revision"
            )
        ]
    accounts = _trusted_accounts(pmeta.get("policy_source"), forge)
    if accounts is None:
        return ["policy at the proposal pin not read from the trusted source"]
    need = human_needed(repo, spec_dir, pmeta.get("bundle_pin"))
    if need is None:
        return ["bundle graph at the pin not read"]
    if agent is None:
        # Лениво — только здесь, где учётка агента сравнивается: битый или
        # отсутствующий конфиг — названная находка, не трассировка гейта.
        try:
            agent = agent_login()
        except df_config.ConfigError as exc:
            return [f"DarkFactory config: {exc}"]
    by = facts.get("mergedBy")
    login = by.get("login") if isinstance(by, dict) else None
    if not isinstance(login, str) or not login:
        return [f"signer of PR #{pr} not established"]
    if need and (login == agent or login not in accounts):
        return [
            f"PR #{pr} was merged by {login} — not a human from the policy snapshot"
        ]
    if not need and login != agent and login not in accounts:
        return [
            f"PR #{pr} was merged by {login} — neither the agent nor a snapshot account"
        ]
    return []
