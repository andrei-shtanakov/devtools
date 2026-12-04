"""Типизированные исходы фактов, от которых зависит терминализация (§I12).

Слой `ops` местами сознательно не различает «факта нет» и «узнать не
удалось»: `show_file` отдаёт `None` и когда ревизии нет, и когда файла в ней
нет; `delete_remote_branch` отдаёт `False` и при отсутствии прав, и когда
ветки уже нет (issue #177). Контракт (§I12, "The requirement on observability")
обязывает реализацию либо ввести типизированный результат —
`FOUND`/`ABSENT`/`UNAVAILABLE`/`FORBIDDEN`, — либо честно оставить ветку
терминализации недостижимой. Общий тип живёт в `governance.facts`. Этот
модуль классифицирует по нему факты терминализации заявки; fact-методы ops
классифицируют у subprocess-вызова те ответы, где свёртка в примитив уже
необратимо смешала бы `ABSENT` и `UNAVAILABLE`.

ГЛАВНОЕ ПРАВИЛО, и оно же единственное место, где реализация способна
незаметно обнулить весь §I12: **в `invalidated` переводит только
положительно установленный факт**. `None`, `False`, `rc != 0`, исключение
сети и любой иной свёрнутый исход дают `UNAVAILABLE` и оставляют заявку
ЖИВОЙ. Эвристики («здесь очевидно, что файла просто нет») запрещены прямым
текстом контракта: снаружи такая эвристика выглядит как работающая
терминализация, а на деле хоронит живые заявки при первом же сбое сети.

Асимметрия цены прямая: ошибка в сторону «временно» стоит лишний круг
(оператор повторяет вызов), ошибка в сторону «постоянно» требует заново
пройти весь путь одобрения — самый дорогой шаг схемы. Fail-closed здесь
означает «не хоронить», а не «отказать».

Что НЕ типизируется и почему: `delete_remote_branch`. §I12 выводит вывод
ветки из обращения из блокирующих шагов («оставшаяся ветка — неубранный
мусор, а не опасность»), значит терминализация на нём не стоит вовсе, а
типизировать примитив ради единообразия — расширять поверхность без
предмета. В cleanup замены его `False` не считается фактом: task-bridge
отдельно перечитывает типизированный branch-head и уже по нему различает
отсутствие, неизвестность и оставшуюся ссылку. Каскад approve-node вывод
ветки сознательно оставляет best-effort без такой гарантии: уникальное имя
не позволяет старой ветке стать новым предложением.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from governance import ssot_env
from governance.act_time import OPS_FAILURES
from governance.facts import Fact, Outcome, unavailable
from governance.ops import Ops
from governance.policy_rule import (  # noqa: F401 — реэкспорт для потребителей
    APPROVER_ALLOWLIST_ENV,
    POLICY_SOURCE_FILE,
    policy_accounts,
    policy_source,
)

# --- Факт: есть ли PR на ветке заявки -----------------------------------


def search_pr(
    ops: Ops, repo_slug: str, branch: str, *, any_state: bool = False
) -> Fact[int]:
    """PR на ветке `branch`: `FOUND` номер / `ABSENT` / `UNAVAILABLE`.

    `ABSENT` здесь ЗАКОННЫЙ, и это не оценка «по контексту», а гарантия
    самого примитива: `ops.find_pr` отдаёт `None` ТОЛЬКО когда таких PR
    нет, а сбой запроса (rc != 0, битый JSON, неожиданная форма) поднимает
    `RuntimeError` — различие заведено там же и ровно за этим (финальное
    ревью #156). Классификация лишь переносит его в тип.

    Крэш-окно «коммит есть, PR ещё нет» (§I12) читает этот факт первым, но
    решение принимает НЕ по нему: имя ветки говорит, где смотреть, а
    идентичность устанавливает записанный заявкой `head_sha`.
    """
    try:
        found = ops.find_pr(repo_slug, branch, any_state=any_state)
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        return unavailable(f"PR on branch {branch}: the request failed ({exc})")
    if found is None:
        return Fact(Outcome.ABSENT, None, f"there is no PR on branch {branch}")
    return Fact(Outcome.FOUND, found, f"PR on branch {branch}: #{found}")


# --- Факт: состояние PR и обстоятельства его мержа -----------------------


class Disposition(Enum):
    """Состояние PR — прочитанное, а не выведенное."""

    OPEN = "open"
    MERGED = "merged"
    CLOSED_UNMERGED = "closed_unmerged"


@dataclass(frozen=True)
class MergeEvent:
    """Forge-событие мержа: учётка, время, коммит.

    Ровно то, что §I12 называет источником подписи, и ровно столько:
    `approved_by` — учётка, которой форджа атрибутировала мерж,
    `approved_at` — время этого события. Что подпись НЕ доказывает —
    физическое присутствие человека — записано в контракте остатком, а не
    замаскировано, и этот тип не пытается доказать больше.
    """

    login: str
    merged_at: str
    commit: str


def read_pr(ops: Ops, repo_slug: str, pr: int) -> Fact[dict]:
    """Сырые факты PR: `FOUND` словарь либо `UNAVAILABLE`.

    `ABSENT` здесь не бывает намеренно. `gh pr view` отдаёт ненулевой rc и
    на несуществующий PR, и на сетевой сбой, и на отозванный токен —
    различить нечем, а «PR не существует» как постоянный отказ похоронило
    бы заявку по сетевой ошибке.
    """
    try:
        facts = ops.pr_facts(repo_slug, pr)
    except OPS_FAILURES as exc:
        return unavailable(f"facts of PR #{pr}: the request failed ({exc})")
    if not isinstance(facts, dict) or not facts:
        return unavailable(f"facts of PR #{pr}: an empty or unexpected response")
    return Fact(Outcome.FOUND, facts, f"facts of PR #{pr} are read")


def disposition(facts: dict) -> Fact[Disposition]:
    """Состояние PR из его фактов: `FOUND` одно из трёх либо `UNAVAILABLE`.

    Величина `state` читается как есть; `MERGED` от `CLOSED` форджа
    различает сама, и выводить одно из другого (скажем, по непустому
    `mergedAt`) значило бы завести второе определение того же факта.
    Незнакомое значение — `UNAVAILABLE`, а не «наверное открыт»: молчаливый
    дефолт здесь и есть эвристика, которую §I12 запрещает.
    """
    state = facts.get("state")
    if state == "MERGED":
        return Fact(Outcome.FOUND, Disposition.MERGED, "the PR is merged")
    if state == "CLOSED":
        return Fact(
            Outcome.FOUND,
            Disposition.CLOSED_UNMERGED,
            "the PR is closed without a merge",
        )
    if state == "OPEN":
        return Fact(Outcome.FOUND, Disposition.OPEN, "the PR is open")
    return unavailable(f"the PR state is not read: state={state!r}")


def merge_event(facts: dict) -> Fact[MergeEvent]:
    """Акт мержа: `FOUND` событие / `ABSENT` / `UNAVAILABLE`.

    - `FOUND` — PR вмержен И все три величины события непусты. Это тот
      самый акт одобрения узла (§I12): подпись берётся отсюда;
    - `ABSENT` — PR ЗАКРЫТ без мержа. Факт установлен и однозначен:
      одобрения не было и уже не будет, заявка терминализуется в
      `abandoned` (человек решил не одобрять);
    - `UNAVAILABLE` — PR ОТКРЫТ (акта ещё не было — ждём человека, §I9),
      состояние не прочитано, либо вмержен, но какой-то величины события в
      ответе нет. Последний случай нарочно не `FOUND` с дырой: неполное
      событие не может ни подписать узел, ни быть сверенным фазой 3.

    Открытый PR даёт `UNAVAILABLE`, а не `ABSENT`, потому что вопрос здесь
    один — «состоялся ли акт», — и «ещё нет» ответом на него не является:
    прими его за установленное отсутствие, и живая заявка, ждущая
    человека, была бы похоронена своим же ожиданием. Кому нужно отличить
    «ждём» от «не удалось прочитать», спрашивает `disposition` — там это
    `FOUND(OPEN)`.
    """
    where = disposition(facts)
    if where.value is Disposition.CLOSED_UNMERGED:
        return Fact(
            Outcome.ABSENT, None, "the PR is closed without a merge — there was no act"
        )
    if where.value is not Disposition.MERGED:
        return unavailable(f"the merge act is not established: {where.detail}")
    merged_by = facts.get("mergedBy")
    login = merged_by.get("login") if isinstance(merged_by, dict) else None
    merged_at = facts.get("mergedAt")
    commit = facts.get("mergeCommit")
    oid = commit.get("oid") if isinstance(commit, dict) else None
    missing = [
        name
        for name, value in (
            ("mergedBy.login", login),
            ("mergedAt", merged_at),
            ("mergeCommit.oid", oid),
        )
        if not value
    ]
    if missing:
        return unavailable(
            f"the PR is merged, but the event facts are incomplete: no {', '.join(missing)}"
        )
    return Fact(
        Outcome.FOUND,
        MergeEvent(str(login), str(merged_at), str(oid)),
        f"merged by {login} at {merged_at}",
    )


# --- Факт: создаёт ли этот мерж подпись ----------------------------------

#: Версия схемы отпечатка политики. Отпечаток обязан меняться, когда
#: меняется СПОСОБ его вычисления, а не только состав списка, — иначе две
#: разные политики однажды дадут одинаковую строку и запись перестанет
#: отвечать на свой вопрос.
POLICY_SCHEME = "v1"

#: Машинные различители отказа снимка (§4.2): по ним фазы решают, сохранять
#: заявку или терминализировать. Ни один не про учётку мержера.
POLICY_REFUSAL_ENV = "env"
POLICY_REFUSAL_SOURCE = "source"
POLICY_REFUSAL_ABSENT = "absent"
POLICY_REFUSAL_SUPERSEDED = "superseded"
POLICY_REFUSAL_EMPTY = "empty"
#: Префикс причины `invalidated` при смене версии политики (решение
#: владельца 2026-09-22): отличим от прочих причин, запись заявки сохраняется.
INVALIDATION_POLICY_CHANGED = "policy_changed"


def policy_fingerprint(accounts: Iterable[str]) -> str:
    """Отпечаток политики по составу списка — `v1:` + sha1 отсортированного
    перечня через запятую. Совместим с ледгерами прошлых прогонов; отвечает
    «та же ли политика по содержанию», версию источника не кодирует."""
    payload = ",".join(sorted(accounts)).encode("utf-8")
    return f"{POLICY_SCHEME}:{hashlib.sha1(payload).hexdigest()}"


@dataclass(frozen=True)
class PolicySnapshot:
    """Прочитанная версия политики: откуда, какой SHA, какой состав.

    `sha` — последний коммит `ref`, тронувший `path` (S5): правка README
    рядом версию не меняет. `fingerprint` — по составу (совместим с
    прошлыми записями). `source` — то, что пишется в `Authorization`.
    """

    repo: str
    ref: str
    path: str
    sha: str
    accounts: frozenset[str]
    fingerprint: str

    @property
    def source(self) -> str:
        return f"github:{self.repo}@{self.sha}:{self.path}"

    def as_record(self) -> dict[str, str]:
        """Поле `policy` заявки: без состава — состав восстанавливается по SHA."""
        return {
            "repo": self.repo,
            "ref": self.ref,
            "path": self.path,
            "sha": self.sha,
            "fingerprint": self.fingerprint,
        }


@dataclass(frozen=True)
class PolicyRefusal:
    """Установленный отказ по ПОЛИТИКЕ (не по мержеру): `kind` из POLICY_REFUSAL_*."""

    kind: str
    detail: str
    pinned: str | None = None
    current: str | None = None


PolicyFact = Fact[PolicySnapshot | PolicyRefusal]


def _forbidden(kind: str, detail: str, **extra: str) -> PolicyFact:
    return Fact(Outcome.FORBIDDEN, PolicyRefusal(kind, detail, **extra), detail)


def env_override_refusal() -> str | None:
    """Отказ S7, если `APPROVER_ALLOWLIST_ENV` выставлена в окружении — без
    сети и без форджи. Единственное место в devtools, читающее эту
    переменную (страж — `test_no_module_reads_the_allowlist_from_the_environment`):
    `policy_snapshot` и `criteria_close._policy_config_refusal` зовут эту
    функцию, а не читают `os.environ` напрямую."""
    if os.environ.get(APPROVER_ALLOWLIST_ENV) is None:
        return None
    return (
        f"{APPROVER_ALLOWLIST_ENV} is set in the environment, but the variable "
        "is no longer the source of the signing policy — the source is the "
        "approval-policy repository; unset the variable and retry"
    )


def policy_snapshot(ops: Ops, *, pinned_sha: str | None) -> PolicyFact:
    """Снимок политики из репозитория `approval-policy` (спека §4.2).

    Порядок — таблица §4.2: выставленная переменная → отказ до форджи;
    координаты не читаются → отказ о конфигурации devtools; версия
    `UNAVAILABLE` → неустановленный факт; версия `ABSENT` → отказ об
    источнике; `pinned_sha` задан и версия ≠ ему → `superseded` с обеими
    версиями; содержимое — тем же порядком; значение без единого логина
    (`= , ,` проходит `read_key`) → `empty`. `FOUND` с пустым `accounts`
    невозможен по построению. Ни одно сообщение не упоминает учётку мержера.
    """
    env_refusal = env_override_refusal()
    if env_refusal is not None:
        return _forbidden(POLICY_REFUSAL_ENV, env_refusal)
    try:
        repo, ref, path = policy_source()
    except RuntimeError as exc:
        return _forbidden(
            POLICY_REFUSAL_SOURCE,
            f"the policy source configuration is unreadable: {exc}",
        )
    version = ops.policy_version_fact(repo, ref, path)
    if version.outcome is Outcome.UNAVAILABLE:
        return unavailable(
            f"policy version {repo}:{path}@{ref} is not established: {version.detail}"
        )
    if version.outcome is Outcome.ABSENT or not isinstance(version.value, str):
        return _forbidden(
            POLICY_REFUSAL_ABSENT, f"the policy source is empty: {version.detail}"
        )
    sha = version.value
    if pinned_sha is not None and sha != pinned_sha:
        return _forbidden(
            POLICY_REFUSAL_SUPERSEDED,
            f"the policy has changed: pinned {pinned_sha}, current {sha}",
            pinned=pinned_sha,
            current=sha,
        )
    content = ops.repo_file_fact(repo, sha, path)
    if content.outcome is Outcome.UNAVAILABLE:
        return unavailable(
            f"policy content {repo}@{sha}:{path} is not read: {content.detail}"
        )
    if content.outcome is Outcome.ABSENT or not isinstance(content.value, str):
        return _forbidden(POLICY_REFUSAL_ABSENT, f"version {sha} has no {path}")
    lines = ssot_env.definition_lines(content.value, APPROVER_ALLOWLIST_ENV)
    if len(lines) != 1 or not lines[0]:
        reason = (
            "the key is missing:"
            if not lines
            else "a duplicate key:"
            if len(lines) > 1
            else "an empty value of"
        )
        return _forbidden(
            POLICY_REFUSAL_EMPTY,
            f"{path}@{sha}: {reason} {APPROVER_ALLOWLIST_ENV} — nobody can sign",
        )
    accounts = frozenset(p.strip() for p in lines[0].split(",") if p.strip())
    if not accounts:
        return _forbidden(
            POLICY_REFUSAL_EMPTY,
            f"{path}@{sha}: {APPROVER_ALLOWLIST_ENV} has no login at all — "
            "nobody can sign",
        )
    snapshot = PolicySnapshot(
        repo, ref, path, sha, accounts, policy_fingerprint(accounts)
    )
    return Fact(
        Outcome.FOUND,
        snapshot,
        f"policy {snapshot.source}, fingerprint {snapshot.fingerprint}",
    )


@dataclass(frozen=True)
class Authorization:
    """Записанное решение об авторизации мержа: кого, по какой политике.

    `login` — учётка, о которой решение принято; `policy` — отпечаток
    политики на тот момент; `source` — версия источника
    (`github:<repo>@<sha>:<path>`). Втроём они делают решение проверяемым
    фактом: фаза 3 сверяет его ЦЕЛОСТНОСТЬ (то ли это решение и о том ли
    мерже), а не применяет allowlist заново.
    """

    login: str
    policy: str
    source: str

    def as_record(self) -> dict[str, str]:
        """Форма для леджера — плоская, потому что `run.json` это JSON."""
        return {
            "login": self.login,
            "policy": self.policy,
            "source": self.source,
        }


def authorized_signature(
    event: MergeEvent, snapshot: PolicySnapshot
) -> Fact[Authorization]:
    """Создаёт ли этот мерж подпись по закреплённому снимку: FOUND / FORBIDDEN.

    `FOUND` несёт РЕШЕНИЕ: учётка плюс отпечаток и версия политики, по
    которой она признана авторизованной. Записывается один раз и при
    возобновлении не пересматривается.

    `FORBIDDEN` — положительно установленный факт: учётка прочитана, её нет
    в закреплённой версии политики, подписи этот мерж не создаёт. Законная
    дорога в `invalidated` (§I12). Пустого снимка здесь не бывает —
    `policy_snapshot` отказывает на нём раньше.
    """
    if event.login in snapshot.accounts:
        return Fact(
            Outcome.FOUND,
            Authorization(event.login, snapshot.fingerprint, snapshot.source),
            f"{event.login} is authorized by policy {snapshot.source}",
        )
    return Fact(
        Outcome.FORBIDDEN,
        None,
        f"merge by {event.login}: the account is not in policy "
        f"{snapshot.source} — this merge creates no signature",
    )


# --- Факт: байты узла в base --------------------------------------------


def read_blob_text(ops: Ops, target_dir: str, ref: str, path: str) -> Fact[str]:
    """Текст файла в ревизии: `FOUND` либо `UNAVAILABLE` — и НИКОГДА `ABSENT`.

    `ops.show_file` отдаёт `None` и когда ревизии нет, и когда файла в ней
    нет (issue #177). Прочитать из этого «файла нет» — ровно та эвристика,
    которую §I12 запрещает прямым текстом: ветка терминализации стала бы
    достижимой на вид, а на деле хоронила бы заявки при каждом сбое
    выборки. Пока #177 не закрыт, отсутствие файла в `base` остаётся
    неклассифицируемым, и это законный исход, а не недоделка.

    Пустой файл — `FOUND` с пустой строкой, а не «нет»: `show_file`
    возвращает `""` и `None` РАЗНЫМИ величинами, и сворачивать их в одну
    значило бы завести ту же эвристику через ложность строки.

    Сверки фазы 3 при этом достижимы полностью: они сравнивают
    ПРОЧИТАННЫЕ байты (`FOUND`) с записанным в заявке, а расхождение —
    положительно установленный семантический факт.
    """
    try:
        text = ops.show_file(target_dir, ref, path)
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        return unavailable(f"{ref}:{path}: the read failed ({exc})")
    if text is None:
        return unavailable(
            f"{ref}:{path}: the output failed — the ops layer does not tell "
            '"no revision" from "no file" (issue #177)'
        )
    return Fact(Outcome.FOUND, text, f"{ref}:{path} is read")


def read_blob_bytes(ops: Ops, target_dir: str, ref: str, path: str) -> Fact[bytes]:
    """Exact bytes in a revision, with the same fail-closed outcome model."""
    try:
        data = ops.show_file_bytes(target_dir, ref, path)
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        return unavailable(f"{ref}:{path}: the byte read failed ({exc})")
    if data is None:
        return unavailable(
            f"{ref}:{path}: the byte output failed — the ops layer does not "
            'tell "no revision" from "no file" (issue #177)'
        )
    return Fact(Outcome.FOUND, data, f"{ref}:{path} is read as bytes")


# --- Факт: закрытие PR подтверждено --------------------------------------


def confirm_closed(ops: Ops, repo_slug: str, pr: int, comment: str) -> Fact[int]:
    """Закрытие PR: `FOUND` подтверждено либо `UNAVAILABLE`.

    `ops.close_pr` отдаёт `False` и при отсутствии прав, и когда PR уже
    закрыт — различать нечем (#177). Значит неподтверждённое закрытие
    остаётся неустановленным фактом, и §I12 говорит, что делать: операция
    над upstream остаётся возобновляемой и mergeable candidate НЕ
    публикует. Порядок «сначала инвалидация, потом публикация» — не
    предпочтение, а единственный способ закрыть окно, в котором mergeable
    предложение ниже переживает своё основание.
    """
    try:
        closed = ops.close_pr(repo_slug, pr, comment)
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        return unavailable(f"closing PR #{pr} failed ({exc})")
    if not closed:
        return unavailable(
            f"closing PR #{pr} is not confirmed — the ops layer does not tell "
            '"no permission" from "already closed" (issue #177)'
        )
    return Fact(Outcome.FOUND, pr, f"PR #{pr} is closed")
