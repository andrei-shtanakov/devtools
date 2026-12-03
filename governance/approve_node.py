"""Двухфазное одобрение узла бандла (§I12): candidate, мерж, финализация.

Механика **готовит предложение об одобрении**, а не совершает его. Актом
одобрения является мерж candidate-PR учёткой из
`authorized_approver_accounts`, и оттуда же берётся подпись; всё, что делает
вызов, — приводит узел в предъявимый вид, выносит его на этот мерж и потом
переписывает в узел уже состоявшуюся подпись.

Граница ответственности (§I12): человек **решает**, механика **считает**.
Она валидирует узел, проверяет approved-состояние прямых upstream, обновляет
пины, `approved_content_hash` и версию, выносит предложение PR-ом и после
мержа регистрирует подпись. Решения об одобрении она не принимает и подписи
не создаёт — всё, что она умеет добавить от себя, это отказ.

**Механизм ВКЛЮЧЁН** (катовер PR #191, 2026-09-11). Прежняя редакция этого
абзаца описывала состояние до катовера — «CLI здесь нет, ни одна доставка
модуль не зовёт, поэтому его мерж ничего не включает» — и после катовера оба
утверждения стали ложными разом, то есть читатель, открывший модуль ровно
затем, чтобы узнать, включено ли, получал противоположный ответ. Как есть
сейчас:

- CLI-поверхность — `--approve-node <node-id>` у моста
  (`task_bridge.main`), и это ЕДИНСТВЕННАЯ дорога узла в `approved`;
- обе доставки зовут отсюда `read_dag_state` и
  `reconcile_wave_after_approved_dag` через гейт §I12 и без честно
  одобренного DAG не начинаются.

Три правила, которые в этом файле держат всё остальное:

1. **Неустановленный факт не открывает дверь.** Терминализовать заявку
   вправе только положительно установленный факт
   (`approval_facts.Fact.established`); `UNAVAILABLE` — отказ вызова с
   сохранением ЖИВОЙ заявки, и повтор возобновляет ту же операцию.
2. **Имя — адрес, а не идентичность.** PR заявки опознаётся по записанным
   `pr`/`head_sha`; имя ветки говорит только, где смотреть.
3. **Отказ не создаёт эффектов.** Проверки состава, готовности upstream и
   разошедшихся пинов выполняются ДО первой записи; терминальный статус
   заявки с причиной — журнальный факт, а не эффект (§I4).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from governance import approval_facts as af
from governance import approval_ledger as al
from governance import (
    brief_input,
    bundle_dag,
    bundle_inputs,
    df_config,
    pr_checks,
    review_remarks,
)
from governance import node_approval as na
from governance import run_state as rs
from governance.act_check import LegacyAccepted
from governance.act_decision import Rejected
from governance.act_envelope import DeliveredRequest, current_event
from governance.act_projection import ProjectionError, self_hash_v
from governance.act_request import ACT_REVIEW_V1
from governance.act_time import OPS_FAILURES, Ambiguous, Unavailable
from governance.approval_facts import Disposition, Outcome
from governance.bundle_dag import downstream_closure
from governance.frontmatter import split_frontmatter, update_frontmatter
from governance.ops import Ops
from governance.policy_sources import build_authority, load_safety
from governance.run_state import RunState

if TYPE_CHECKING:
    from governance import act_status
    from governance.act_node import Creation


#: Именованный пропуск оси Safety на finalize в `mode = "test"` (план 3c-2).
ACTOR_SKIP_TEST = "класс актора не применяется (test)"


def finalize_merge_policy(target_dir: str, *, mode: str = "strict") -> tuple[str, str]:
    """Кто мержит финализирующий PR: `agent` по умолчанию, `human` по
    настройке (ADR-ECO-011 D5).

    Оси те же, что у merge_gate, минус ревью: authority — экосистема и
    репо (`Мерж: человек` в CLAUDE.md цели); объявление прогона
    `merge_authority` сюда НЕ входит — оно про мержи результата прогона
    (S7), и `make spec-loop` объявляет `human` жёстко. Safety — срез
    steward-политики: агентский мерж разрешён и учётка агента (env
    `REVIEW_LOGIN`, иначе `accounts.agent` конфига) — агент; любой
    `unknown` читается как human (fail-closed). Ревью-вердикт не
    требуется: конверт — три поля, и приёмка заявки сверяет их байт в байт.

    `mode = "test"` (план 3c-2): одна учётка — и агент, и человек, класс
    актора смысла не несёт — пропускается ТОЛЬКО сравнение `actor_class`
    (`("agent", ACTOR_SKIP_TEST)`); Authority, читаемость конфига и
    стоп-кран `agent_merge_allowed` в силе. Иное значение — `strict`.
    """
    authority = build_authority(Path(target_dir), None)
    if authority.effective() != "agent":
        return "human", "authority policy (ecosystem/repo) — human"
    try:
        safety = load_safety()
    except df_config.ConfigError as exc:
        return "human", f"DarkFactory config: {exc}"
    if safety.agent_merge_allowed is not True:
        return "human", "safety steward: agent merge is not allowed/unknown"
    if mode == "test":
        return "agent", ACTOR_SKIP_TEST
    if safety.actor_class != "agent":
        actor = df_config.agent_login()  # тот же актор, что у load_safety()
        return "human", f"safety steward: {actor} — {safety.actor_class}"
    return "agent", "ADR-ECO-011 D5: the agent merges finalize"


#: Машинная метка обоих approval-PR. Вешается В САМОМ вызове создания PR
#: (`ops.create_pr`), а не отдельным шагом после: PR без метки означал бы,
#: что создание не завершилось. Гвард агентского мержа проверяет и её, и
#: форму имени ветки — признаки независимы намеренно.
HUMAN_MERGE_LABEL = "human-merge-required"

#: Имя в `invalidated_by` у заявок, похороненных за выпадение их узлов из
#: активного DAG. Имя, а не ключ заявки: эта похоронная операция
#: принадлежит ВЫЗОВУ, а не другой заявке, — снявшей её заявки не
#: существует. По этому маркеру обход находит свои похороненные записи
#: снова и доводит закрытие их PR, если оно не подтвердилось (major
#: третьего круга ревью #191). Значение не совпадает с формой ключа
#: заявки (`approve-request-W-K-A`) и спутать их нельзя.
_OUTSIDE_DAG = "outside-active-dag"


@dataclass(frozen=True)
class ApprovalOutcome:
    """Что вызов сделал: сообщение оператору, заявка, изменённые файлы."""

    message: str
    request: str | None = None
    changed: tuple[str, ...] = ()
    #: код `merge-pr.sh`, когда агентская доставка отказала (иначе `None`)
    merge_code: int | None = None


# --- Общие мелочи -------------------------------------------------------


def _base_ref(state: RunState) -> str:
    return state.base_ref or "master"


def _rel(state: RunState, fname: str) -> str:
    return f"{state.bundle_dir}/{fname}"


def _filename(dag: tuple[tuple[str, tuple[str, ...]], ...], node: str) -> str:
    for fname, _ in dag:
        if bundle_dag.node_id(fname) == node:
            return fname
    raise KeyError(node)


def _upstreams(
    dag: tuple[tuple[str, tuple[str, ...]], ...], node: str
) -> tuple[str, ...]:
    for fname, ups in dag:
        if bundle_dag.node_id(fname) == node:
            return ups
    raise KeyError(node)


def _levels(dag: tuple[tuple[str, tuple[str, ...]], ...]) -> dict[str, int]:
    """Уровень каждого узла: 0 у корня, иначе `1 + max` по прямым upstream.

    `K` в имени ветки — номер УРОВНЯ, и выводится он из графа, а не из
    леджера: два вызова по узлам одного уровня обязаны попасть в один шаг
    и одну ветку, а порядок вызовов на это влиять не вправе. Обход идёт по
    `dag`, который топологичен по построению.
    """
    return bundle_dag.levels(dag)


def _unresolved(detail: str) -> RuntimeError:
    """Отказ по НЕустановленному факту: заявка сохранена, повтор возобновит.

    Формулировка обязательная (§I12): диагностика говорит «факт не
    установлен, заявка сохранена» и называет сверку. Приписывать конкретную
    причину она не вправе — причина не установлена, а названная наугад
    уводит оператора чинить то, что не сломано.
    """
    return RuntimeError(
        f"fact not established, the request is kept: {detail}. "
        "Nothing is closed or deleted; repeat the call"
    )


def _base_text(ops: Ops, state: RunState, fname: str) -> str:
    """Байты файла бандла в синхронизированном `base`."""
    fact = af.read_blob_text(
        ops, state.target_dir, _base_ref(state), _rel(state, fname)
    )
    if fact.outcome is not Outcome.FOUND or fact.value is None:
        raise _unresolved(f"bytes of {fname} in base — {fact.detail}")
    return fact.value


def _source_text(ops: Ops, state: RunState, source_sha: str, fname: str) -> str:
    """Байты файла бандла в коммите ветки волны `source_sha` (S2)."""
    fact = af.read_blob_text(ops, state.target_dir, source_sha, _rel(state, fname))
    if fact.outcome is not Outcome.FOUND or fact.value is None:
        raise _unresolved(
            f"bytes of {fname} in wave branch commit {source_sha[:8]} — {fact.detail}"
        )
    return fact.value


def _node_text(ops: Ops, state: RunState, op: dict, fname: str) -> str:
    """Байты узла, которые заявка выносит: из `source_sha` либо из base.

    Переключатель источника — поле заявки, не режим прогона (спека
    sequential-node-approval S4): переодобрение `stale` уровней после
    переоткрытия идёт заявками без `source_sha` и читает base, как сегодня.
    """
    source_sha = op.get("source_sha")
    if source_sha is None:
        return _base_text(ops, state, fname)
    return _source_text(ops, state, source_sha, fname)


def _pr_facts(state: RunState, ops: Ops, pr: int) -> dict:
    """Факты PR либо отказ без эффектов (заявка остаётся живой)."""
    fact = af.read_pr(ops, state.repo_slug, pr)
    if fact.outcome is not Outcome.FOUND or not isinstance(fact.value, dict):
        raise _unresolved(f"facts of PR #{pr} — {fact.detail}")
    return fact.value


def _content_hash(text: str, act: str | None) -> str:
    """Self-hash узла, который заявка выносит, — в проекции ЕЁ акта.

    `review/v1` проверяет I-content проекцией `self_hash_v(·, review/v1)`;
    старая проекция (`na.self_hash`) расходится с ней, если frontmatter узла
    несёт штамп-ключи `review/v1`, и тогда доставка отказывала бы уже ПОСЛЕ
    акта человека (интеграционное ревью части B, m-2). Заявка без маркера —
    прежний хеш байт в байт."""
    if act is None:
        return na.self_hash(text)
    try:
        return self_hash_v(text, act)
    except ProjectionError as exc:
        raise RuntimeError(f"self-hash of the node in projection {act}: {exc}") from exc


def _commit_paths(
    ops: Ops, target_dir: str, paths: list[str], message: str, **force: Any
) -> None:
    """`ops.commit_paths` либо отказ без эффектов: `CalledProcessError` из
    `check=True` — «факт не установлен», а не трассировка (I-3, `OPS_FAILURES`)."""
    try:
        ops.commit_paths(target_dir, paths, message, **force)
    except OPS_FAILURES as exc:
        raise _unresolved(
            f"commit of {', '.join(paths)} did not happen ({exc})"
        ) from exc


def _disposition(facts: dict, pr: int) -> Disposition:
    """Состояние PR либо отказ: «наверное открыт» здесь запрещено."""
    where = af.disposition(facts)
    if where.outcome is not Outcome.FOUND or where.value is None:
        raise _unresolved(f"state of PR #{pr} — {where.detail}")
    return where.value


def _base_upstream_blobs(
    ops: Ops,
    state: RunState,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    node: str,
) -> dict[str, str]:
    """Фактические блобы всех direct inputs узла в `base`."""
    return _upstream_blobs_at(ops, state, dag, node, _base_ref(state), "base")


def _upstream_blobs_at(
    ops: Ops,
    state: RunState,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    node: str,
    ref: str,
    where: str,
) -> dict[str, str]:
    """Фактические блобы всех direct inputs узла в ревизии `ref`."""
    fact = bundle_inputs.direct_blobs(state, ops, dag, node, ref)
    if fact.outcome is Outcome.FORBIDDEN:
        raise RuntimeError(
            f"direct inputs of node {node} are forbidden: {fact.detail}. "
            "Restore the original discovery source bytes or create a new "
            "workstream/run with another ws-id; a retry without a fix will "
            "not help"
        )
    if fact.outcome is not Outcome.FOUND or fact.value is None:
        raise _unresolved(f"direct inputs of node {node} in {where} — {fact.detail}")
    return fact.value


def _source_upstream_blobs(
    ops: Ops,
    state: RunState,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    node: str,
    source_sha: str,
) -> dict[str, str]:
    """Direct inputs узла заявки волны: DAG-upstream — в base (там лежат их
    конверты, S4г), source-слой charter — в коммите ветки волны (S2: W1
    несёт `00-discovery/*` сам, в base его ещё нет). Байты по ref
    хешируются и сверяются с descriptor'ом внутри `direct_blobs`."""
    if _upstreams(dag, node):
        return _base_upstream_blobs(ops, state, dag, node)
    return _upstream_blobs_at(
        ops,
        state,
        dag,
        node,
        source_sha,
        f"wave branch commit {source_sha[:8]}",
    )


# --- Точка входа --------------------------------------------------------


def approve_node(
    state: RunState,
    ops: Ops,
    node_id: str,
    *,
    legacy_bundle: int | None = None,
    predecessor: str | None = None,
) -> ApprovalOutcome:
    """Один вызов одобрения узла: предложение либо продвижение заявки.

    `predecessor` — ключ заявки, которую новая переиздаёт (`--repropose`):
    вызов обязан ЗАВЕСТИ заявку, а не продвинуть чужую живую.

    Порядок ровно такой, каким его задаёт §I12:

    1. вход — **node-id активного DAG, не путь**. Произвольный путь
       позволил бы вынести на одобрение файл вне DAG, копию файла, файл
       чужого бандла — то есть предложить к подписи то, чего активный граф
       не содержит; approve есть акт о ПОЗИЦИИ В ГРАФЕ, а не о файле;
    2. живая заявка над узлом — не повод отказать и не повод завести
       вторую: вызов реконсилирует существующую и продвигает её ровно на
       тот шаг, который ещё не выполнен (§I12, пункт 7);
    3. живой заявки нет — решение принимается по состоянию узла в base.
    """
    dag = bundle_dag.dag_for(legacy_bundle)
    _sync_base_and_settle(state, ops, dag)
    _require_known(dag, [node_id])
    from governance import act_node

    # Аудит позднего отзыва завершённых заявок `review/v1` (§8, приёмка №10):
    # решения не меняет, события — в соседней записи леджера.
    act_node.audit_completed(state, ops)
    # Сверка состава — по ВСЕМ живым заявкам и ДО ветвления, а не внутри
    # ветки продвижения. Заявка, у которой выпали ВСЕ узлы, иначе
    # недостижима ни одним вызовом: по её узлам приходит отказ «нет в
    # активном DAG», по соседним вызов уходит в предложение и о ней не
    # вспоминает. Она оставалась бы живой навсегда — а её candidate-PR
    # открытым и мержаемым, и человеческий мерж вернул бы удалённый файл
    # в base (issue #190, вторая половина).
    live = al.live_request_over(state, node_id)
    if live is not None:
        nums, op = live
        if predecessor is not None and op.get("predecessor") != predecessor:
            raise RuntimeError(
                f"node {node_id} already has a live request "
                f"{al.request_key(*nums)} — advance it, the successor of "
                f"{predecessor} is not created"
            )
        return _advance(state, ops, dag, op, al.request_key(*nums))
    return _propose(state, ops, dag, node_id, predecessor=predecessor)


def _sync_base_and_settle(
    state: RunState, ops: Ops, dag: tuple[tuple[str, tuple[str, ...]], ...]
) -> None:
    """Общий вход обеих точек: чистое дерево, свежий base, состав, сверка
    живых заявок с активным DAG.

    Правило состава переключает `state.authoring` (спека
    sequential-node-approval S4), а не наличие `source_sha` у заявки:
    иначе переодобрение по base после переоткрытия требовало бы полного
    DAG. В волновом режиме base обязан быть префиксом DAG по уровням.
    """
    require_clean_synced_base(state, ops, dag)
    _settle_requests_outside_dag(state, ops, dag)


def require_clean_synced_base(
    state: RunState, ops: Ops, dag: tuple[tuple[str, tuple[str, ...]], ...]
) -> None:
    """Чистое дерево, свежий base, состав бандла — без записей в леджер и форджу.

    Общая голова входа `approve_node`/`propose_from_source`; `--repropose`
    зовёт её ДО погребения предшественника (правило 3: отказ без эффектов).
    """
    if ops.is_dirty(state.target_dir):
        raise RuntimeError(
            f"target_dir {state.target_dir!r} is dirty — the approval is not "
            "started. Procedure: sort out the uncommitted changes (they may be "
            "left from a crashed attempt — then it is safe to drop them: the "
            "request brings the branch to its snapshot again) and repeat the "
            "call"
        )
    ops.checkout_and_pull(state.target_dir, _base_ref(state))
    mode = "waves" if state.authoring == "waves" else "full"
    bundle_dag.check_bundle_composition(
        state.target_dir, state.bundle_dir, dag, mode=mode
    )


def _require_known(
    dag: tuple[tuple[str, tuple[str, ...]], ...], node_ids: list[str]
) -> None:
    known = [bundle_dag.node_id(fname) for fname, _ in dag]
    for node_id in node_ids:
        if node_id not in known:
            raise RuntimeError(
                f"node {node_id!r} is not in the active DAG. Allowed: "
                f"{', '.join(known)}. Procedure: name a node-id from this "
                "list or pass --legacy-bundle with the exact bundle composition"
            )


# --- Предложение: новая заявка либо присоединение к идущему шагу ---------


def _propose(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    node_id: str,
    *,
    predecessor: str | None = None,
) -> ApprovalOutcome:
    """Решение по состоянию узла в base и, если надо, фаза 1."""
    from governance import act_node, act_status

    fname = _filename(dag, node_id)
    text = _base_text(ops, state, fname)
    upstream_blobs = _base_upstream_blobs(ops, state, dag, node_id)
    deps = act_node.DEPS_FACTORY(state)
    live = act_status.mode_probe(state, deps)  # один раз: и статус, и режим создания
    if isinstance(live, Unavailable):  # d1 (D1-1): до любого no-op — режим неизвестен
        raise _unresolved(f"product act mode (node {node_id}): {live.reason}")
    statuses = (
        act_status.statuses_at_base(state, ops, dag, live, deps)
        if live.mode == "review"
        else None
    )
    if statuses is not None and statuses.is_review(node_id):
        verdict = statuses.of(node_id)
        if verdict == act_status.APPROVED:
            return ApprovalOutcome(f"{node_id}: honestly approved (review/v1) — no-op")
        if verdict.startswith("unavailable:") and not _supersedes_undecided(
            statuses, node_id, predecessor
        ):
            raise _unresolved(f"status of node {node_id}: {verdict}")
        debt = _review_debt(node_id, text, verdict)
    else:
        debt = na.node_debt(node_id, text, upstream_blobs)
        if debt is None and statuses is not None:
            # d1: продукт в `review` — frontmatter без долга лишь предпосылка
            # (§9.1 (а) п. 3); no-op только при актуальном статусе узла
            # (provenance старого акта)
            verdict = statuses.of(node_id)
            if verdict.startswith("unavailable:"):
                raise _unresolved(
                    f"status of node {node_id} without a review/v1 event: {verdict}"
                )
            if verdict != act_status.APPROVED:
                debt = _review_debt(node_id, text, verdict)
        if debt is None:
            # Пункт 4: повтор над честно одобренным узлом. Ни записи в файл, ни
            # candidate-PR, ни инкремента `version` — иначе сменился бы блоб
            # узла, его downstream уехал бы в `stale`, и каждый лишний вызов
            # плодил бы долг одобрения на ровном месте.
            return ApprovalOutcome(
                f"{node_id}: honestly approved — nothing to approve (no-op)"
            )
        if debt.kind in (na.DEBT_PINS, na.DEBT_UNKNOWN_STATUS):
            # Пункт 6: молчаливая перепиновка здесь означала бы ровно то
            # действие, которым spec-runner#410 сделал ложное утверждение
            # истинным на вид.
            raise RuntimeError(debt.render())

    # Политика подписи закрепляется ДО первой записи (спека approval-policy
    # §4.3): новая заявка — актуальная версия; присоединение к живой —
    # только под её пином. Решение «присоединяюсь ли» принимается ОДИН раз
    # (`_join_target`, read-only) и переиспользуется ниже: второе
    # определение разошлось бы с первым (класс `ApprovedDag`). Записи
    # (`_close_obsolete_wave`, `_wave_for`, `extend`/`start`) — после снимка.
    # Ветки no-op и долга по пинам выше намеренно: они ничего не создают, и
    # отказ по политике на них был бы ложным (devtools#332).
    _require_upstream_ready(state, ops, dag, node_id)
    _require_no_reopened_pr(state, ops, node_id)
    made = act_node.creation(state, ops, deps, live)  # отказ — до первой записи

    self_hash = _content_hash(text, made.act)
    step = _levels(dag)[node_id]
    nodes = bundle_dag.composition(dag)
    fingerprint = bundle_dag.composition_fingerprint(nodes)
    joined = _join_target(state, ops, fingerprint, step)
    _require_no_join_for_successor(state, joined, predecessor)
    if joined is not None and joined[1].get("source_sha") is not None:
        raise RuntimeError(
            f"the live request {al.request_key(*joined[0])} of the step carries "
            f"bytes of the wave branch ({joined[1]['source_sha'][:8]}), while "
            f"node {node_id} is proposed from base — they are not joined into "
            "one request; wait until it becomes terminal and retry"
        )
    _require_same_act(joined, made.act)
    policy_record = _creation_policy(state, ops, joined, node_id, made)
    generation = act_node.generation_of(made, node_id) if made.act else None

    _close_obsolete_wave(state, nodes, fingerprint)
    wave = _wave_for(state, nodes, fingerprint)
    if joined is not None:
        nums, _op = joined
        key = al.request_key(*nums)
        al.extend_request(
            state, key, node_id, self_hash, upstream_blobs, generation=generation
        )
    else:
        attempt = al.next_attempt(state, wave, step)
        key = al.start_request(
            state,
            state.ws_id,
            wave,
            step,
            attempt,
            [node_id],
            {node_id: self_hash},
            {node_id: upstream_blobs},
            policy=policy_record,
            act=made.act,
            generations={node_id: generation} if generation is not None else None,
            predecessor=predecessor,
        )
    return _publish_candidate(state, ops, dag, key, debt)


def _supersedes_undecided(
    statuses: act_status.Statuses, node_id: str, predecessor: str | None
) -> bool:
    """Неустановленный статус узла не мешает преемнику ровно одной заявки.

    Действующее событие узла — доставка самого предшественника, и решения
    по ней нет (`Ambiguous` / `Unavailable`, §6: штатный выход —
    `--repropose`). Преемник её только вытесняет (поколение `top + 1`) и
    ничего не одобряет. Любое другое неустановленное — отказ, как раньше.
    """
    if predecessor is None or isinstance(statuses.history, Unavailable):
        return False
    current = current_event(statuses.history, node_id)
    if not isinstance(current, DeliveredRequest):
        return False
    if current.request.request_id != predecessor:
        return False
    return isinstance(statuses.decide(current), (Unavailable, Ambiguous))


def _require_no_join_for_successor(
    state: RunState,
    joined: tuple[tuple[int, int, int], dict] | None,
    predecessor: str | None,
) -> None:
    """Преемник (`--repropose`) дописывается только в СВОЮ заявку.

    Своя — живая заявка шага с тем же `predecessor` (второй узел того же
    переиздания). Присоединение к чужой унесло бы переиздание в чужую ветку
    и PR, а связь `predecessor` потерялась бы: повтор `--repropose` не
    нашёл бы преемника и завёл бы следующий.
    """
    if (
        predecessor is not None
        and joined is not None
        and joined[1].get("predecessor") != predecessor
    ):
        raise RuntimeError(
            f"a live request of the step, {al.request_key(*joined[0])}, already "
            f"exists — advance it, the successor of {predecessor} is not created"
        )
    if predecessor is not None and joined is None:
        # один преемник на заявку — проверяется в момент записи, а не только
        # обходом `successor_of` в `--repropose`
        existing = al.successor_of(state, predecessor)
        if existing is not None:
            raise RuntimeError(
                f"request {predecessor} already has a successor {existing} — a "
                "second one is not created"
            )


def _require_same_act(
    joined: tuple[tuple[int, int, int], dict] | None, act: str | None
) -> None:
    """Присоединение — только к живой заявке той же версии акта (b5/b6)."""
    if joined is not None and joined[1].get("act") != act:
        raise RuntimeError(
            f"the live request {al.request_key(*joined[0])} of the step has act "
            f"{joined[1].get('act') or 'without a marker'}, the new one — "
            f"{act or 'without a marker'}: they are not joined into one request; "
            "wait until it becomes terminal"
        )


def _creation_policy(
    state: RunState,
    ops: Ops,
    joined: tuple[tuple[int, int, int], dict] | None,
    what: str,
    made: Creation,
) -> dict[str, object]:
    """Пин политики новой заявки ДО первой записи: без маркера — снимок
    approval-policy (§4.3); `review/v1` — текущая активация, присоединение —
    только к заявке с тем же пином."""
    if made.act is None or made.pin is None:
        return _pinned_policy(state, ops, joined, what).as_record()
    record = made.pin.as_record()
    if joined is not None and joined[1].get("policy") != record:
        raise RuntimeError(
            f"the live request {al.request_key(*joined[0])} pinned another policy "
            "activation — the node is not added; wait for its policy_changed / "
            "--repropose"
        )
    return record


@dataclass(frozen=True)
class ApprovedDag:
    """СВИДЕТЕЛЬСТВО успешного общего гейта: установленный состав и отпечаток.

    Тип существует не для удобства передачи, а как структурная защита от
    второго определения одобренности. Функция, получившая свидетельство,
    физически не может ни сходить в сеть, ни применить предикат заново, ни
    вывести одобренность по-своему: у неё на входе уже установленный факт,
    а не повод его пересчитать. За прогон мы трижды платили за вторые
    определения — два списка `authority-root`, три разбора одного SSOT,
    предикат одобренности рядом с самим собой; здесь это закрыто типом, а
    не договорённостью.

    Отсюда же и правило про `UNAVAILABLE`: неустановленный состав в
    реконсиляцию **не передаётся вовсе**, потому что свидетельства из него
    не получается — гейт при неустановленном DAG успешно завершиться не
    мог. Это выражено сигнатурой, а не проверкой внутри.
    """

    nodes: tuple[str, ...]
    fingerprint: str


@dataclass(frozen=True)
class DagState:
    """Результат применения общего предиката ко ВСЕМУ активному DAG.

    `evidence` непусто ТОГДА И ТОЛЬКО ТОГДА, когда предикат сошёлся на
    каждом узле и состав установлен; иначе непусты `debts` (узлы с долгом,
    для диагностики отказа), `unresolved` (факт не установлен) либо
    `forbidden` (детерминированное нарушение immutable source descriptor).

    Четыре величины вместе, а не четыре вызова: гейту доставки нужны решение,
    и перечень непрошедших узлов с процедурами, и различие «в долгу» от
    «не установлено», — а собери он их отдельными обходами, обходы
    разошлись бы.
    """

    evidence: ApprovedDag | None
    debts: tuple[na.NodeDebt, ...] = ()
    unresolved: str = ""
    forbidden: str = ""


def read_dag_state(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
) -> DagState:
    """Общий предикат по всему активному DAG в base — ОДНО определение.

    Единственное место, где «честно одобрен весь DAG» вычисляется.
    Потребители называются ПОИМЁННО, а не числом (ревью #194): число
    устаревает молча — прежняя редакция говорила «два места применения»,
    и третий потребитель появился, не сделав её красной. Поимённо:

    - `task_bridge._approved_dag_or_refuse` — гейт доставки (с катовера
      PR #191 зовёт, а не «будет звать»);
    - `task_bridge._debt_notice` — диагностика бесследного no-op'а §I5;
      доставкой она НЕ является и решения не принимает, читает после
      того, как §I5 уже ответил.

    Редакция при этом одна: понадобится изменить, что считается честной
    одобренностью, — менять надо здесь, и каждый потребитель прочитает
    новое значение без единой правки у себя.

    Предикат применяется к КАЖДОМУ узлу, а не к терминальному уровню:
    активный DAG не цепочка, у него могут быть узлы вне транзитивного
    замыкания терминального, и их одобрение последней заявки не касается
    вовсе.

    Неустановленный факт не превращается ни в долг, ни в одобренность:
    `unresolved` — третий исход, и он не даёт свидетельства. Положительно
    установленное расхождение source bytes — отдельный `forbidden`, потому
    что повтор запроса его не исправит.
    """
    from governance import act_status

    # Продукт в `review` судится статусом `review/v1` (§9.1), иначе — прежний
    # предикат; режим не установлен — факт не установлен (ревизия b1, B1-5).
    live = act_status.mode_probe(state)
    if isinstance(live, Unavailable):
        return DagState(None, unresolved=f"product act mode: {live.reason}")
    statuses = (
        act_status.statuses_at_base(state, ops, dag, live)
        if live.mode == "review"
        else None
    )
    texts: dict[str, str] = {}
    for fname, _ in dag:
        fact = af.read_blob_text(
            ops, state.target_dir, _base_ref(state), _rel(state, fname)
        )
        if fact.outcome is not Outcome.FOUND or fact.value is None:
            return DagState(None, unresolved=fact.detail)
        texts[bundle_dag.node_id(fname)] = fact.value
    debts: list[na.NodeDebt] = []
    known_texts = {_filename(dag, node): text for node, text in texts.items()}
    for fname, _ups in dag:
        node = bundle_dag.node_id(fname)
        inputs = bundle_inputs.direct_blobs(
            state,
            ops,
            dag,
            node,
            _base_ref(state),
            known_texts=known_texts,
        )
        if inputs.outcome is Outcome.FORBIDDEN:
            return DagState(None, forbidden=inputs.detail)
        if inputs.outcome is not Outcome.FOUND or inputs.value is None:
            return DagState(None, unresolved=inputs.detail)
        if statuses is not None:
            verdict = statuses.of(node)
            if verdict.startswith("unavailable:"):
                return DagState(None, unresolved=verdict)
            if verdict != act_status.APPROVED:
                debts.append(_review_debt(node, texts[node], verdict))
            continue
        debt = na.node_debt(
            node,
            texts[node],
            inputs.value,
            awaiting_merge_pr=_pr_awaiting_merge(state, node),
        )
        if debt is not None:
            debts.append(debt)
    if debts:
        return DagState(None, debts=tuple(debts))
    nodes = bundle_dag.composition(dag)
    return DagState(ApprovedDag(nodes, bundle_dag.composition_fingerprint(nodes)))


def _review_debt(node: str, text: str, verdict: str) -> na.NodeDebt:
    """Долг узла в продукте `review`: причина — ответ статуса, процедура —
    новая заявка `review/v1`."""
    status = split_frontmatter(text)[0].get("status")
    return na.NodeDebt(
        node,
        status,
        na.DEBT_REVIEW_V1,
        verdict.removeprefix("not_approved:"),
        f"--approve-node {node} (review/v1 request: a human approve on the head)",
    )


def _intent_of(record: dict, wave: int) -> tuple[list[str], str]:
    """Intent волны либо fail-closed БЕЗ терминализации.

    Повреждённая или неполная запись intent'а не даёт ни `completed`, ни
    `obsolete`: закрыть проход можно только сравнением двух ЗАПИСАННЫХ
    величин, а здесь одной из них нет. Терминализовать по отсутствию
    величины значило бы завести ту же эвристику, которую §I12 запрещает
    для заявки.

    Выход из состояния есть, и он человеческий: запись волны после записи
    неприкосновенна (§I4), поэтому починить её механикой нельзя —
    поправьте `run.json` прогона руками либо начните новый прогон
    (`--run-id`), у которого леджер свой. Отказ называет оба пути.
    """
    intent = record.get("intent")
    nodes = intent.get("dag") if isinstance(intent, dict) else None
    fingerprint = intent.get("fingerprint") if isinstance(intent, dict) else None
    if not isinstance(nodes, list) or not fingerprint:
        raise RuntimeError(
            f"the intent of wave {wave} is damaged or incomplete ({intent!r}): "
            "there is nothing to compare with, the wave is NOT closed and the "
            "records do not change. Procedure: fix the wave record in run.json "
            "of the run or start a new run (--run-id) — the wave record is not "
            "repaired mechanically, it is untouchable once written"
        )
    return nodes, str(fingerprint)


def reconcile_wave_after_approved_dag(
    state: RunState, approved: ApprovedDag
) -> str | None:
    """Судьба открытой волны по свидетельству гейта; → исход либо `None`.

    Шаг 3 нормативного порядка §I2, и **только** он: гейт уже сошёлся,
    сеть и предикат эта функция не повторяет — у неё их нет на входе.
    Часть 3 зовёт её после успешного гейта и **до любых delivery-эффектов**
    на всех трёх путях доставки.

    Это бухгалтерская реконсиляция уже пройденного гейта, а не его часть:
    гейт судит о DAG — одобрены ли узлы, — реконсиляция судит о ЗАПИСИ
    прежнего прохода — чем он кончился. Статус волны в решении о допуске
    не участвует вовсе.

    Три исхода, из которых нельзя выпасть:

    - состав свидетельства совпал с `wave.intent` → `completed`;
    - положительно разошёлся → `obsolete` с обоими составами и причиной;
    - открытой волны нет либо её судьба уже записана → `None`,
      идемпотентный no-op. На нём держится право вызывающего повторить
      доставку после падения.

    **Новую волну эта функция не создаёт никогда** — заводить проход
    работа `--approve-node`, а у реконсиляции право ровно одно: закрыть
    прежний.
    """
    current = al.open_wave(state)
    if current is None:
        return None
    nodes, fingerprint = _intent_of(al.wave_records(state)[current], current)
    if fingerprint == approved.fingerprint:
        al.complete_wave(state, current)
        return al.WAVE_COMPLETED
    al.obsolete_wave(
        state,
        current,
        approved.nodes,
        approved.fingerprint,
        f"the composition of the active DAG has changed: the wave went by "
        f"{nodes} ({fingerprint}), the gate converged on "
        f"{list(approved.nodes)} ({approved.fingerprint})",
    )
    return al.WAVE_OBSOLETE


def _pinned_policy(
    state: RunState,
    ops: Ops,
    joined: tuple[tuple[int, int, int], dict] | None,
    what: str,
) -> af.PolicySnapshot:
    """Снимок политики подписи ДО первой записи (спека approval-policy §4.3):
    новая заявка — актуальная версия; присоединение к живой — только под её
    пином, и прочитанное обязано совпасть с закреплённым по отпечатку."""
    joined_pin: str | None = None
    if joined is not None:
        joined_policy = joined[1].get("policy")
        if not joined_policy:
            raise RuntimeError(
                f"the live request {al.request_key(*joined[0])} did not pin a "
                "policy version (old format) — it cannot be joined; wait until "
                "it becomes terminal (phase 2 will declare it invalidated) and "
                "retry"
            )
        joined_pin = joined_policy["sha"]
    policy = af.policy_snapshot(ops, pinned_sha=joined_pin)
    if policy.outcome is Outcome.UNAVAILABLE:
        raise _unresolved(f"signing policy for {what}: {policy.detail}")
    if policy.outcome is Outcome.FORBIDDEN:
        assert isinstance(policy.value, af.PolicyRefusal)
        raise RuntimeError(_policy_refusal_text(policy.value, joined is not None))
    snapshot = policy.value
    assert isinstance(snapshot, af.PolicySnapshot)
    if (
        joined is not None
        and snapshot.fingerprint != joined[1]["policy"]["fingerprint"]
    ):
        raise RuntimeError(
            f"policy {snapshot.source}: what was read is not what request "
            f"{al.request_key(*joined[0])} pinned — the node is not added, "
            "nothing is written"
        )
    return snapshot


def propose_from_source(
    state: RunState,
    ops: Ops,
    node_ids: list[str],
    source_sha: str,
    *,
    legacy_bundle: int | None = None,
    push: bool = True,
    predecessor: str | None = None,
) -> ApprovalOutcome:
    """Заявка волны: узлы ОДНОГО уровня, байты — из коммита ветки волны.

    Спека sequential-node-approval S2/S4: источник байтов узла — коммит
    `source_sha` (записывается в заявку), не base и не рабочий каталог;
    self-hash считается по нему, пины DAG-upstream — по base (там лежат
    их конверты), source-слой charter — по `source_sha`. Гварды те же, что
    у `_propose`: upstream `approved` в base, PR терминальных заявок над
    узлом не переоткрыт; плюс два своих — узлы одного уровня (зависимые
    уровни в одном candidate запрещены §I12) и отсутствие живой заявки над
    узлом (её продвигает `approve_node`, вторая не заводится).

    `push=False` — адаптер раннера (S7): ветка приводится к снимку и
    `head_sha` записан, а push и PR отложены до evidence-коммита
    edge-check поверх головы заявки; `approve_node` по узлу доигрывает
    публикацию тем же кодом, что и после падения.
    """
    if not node_ids:
        raise RuntimeError("wave request: the list of nodes is empty")
    dag = bundle_dag.dag_for(legacy_bundle)
    _sync_base_and_settle(state, ops, dag)
    _require_known(dag, node_ids)
    if ops.rev_parse(state.target_dir, source_sha) is None:
        raise _unresolved(
            f"wave branch commit {source_sha[:8]} is unavailable in clone "
            f"{state.target_dir!r}"
        )
    levels = _levels(dag)
    steps = {levels[node] for node in node_ids}
    if len(steps) != 1:
        raise RuntimeError(
            f"nodes {', '.join(node_ids)} lie on different DAG levels "
            f"({sorted(steps)}): dependent levels in one candidate are "
            "forbidden (§I12) — each wave submits one level"
        )
    step = steps.pop()
    resumed = _same_live_request(state, node_ids, source_sha)
    if (
        resumed is not None
        and predecessor is not None
        and state.ops[resumed].get("predecessor") != predecessor
    ):
        raise RuntimeError(
            f"a live request {resumed} over the same nodes already exists — "
            f"advance it, the successor of {predecessor} is not created"
        )
    if resumed is not None:
        # Падение между `start_request` и записью ключа заявки вызывающим
        # (ревью #346): заявка над теми же узлами из того же коммита уже
        # есть — доигрывается её публикация, второй не заводится.
        return _publish_candidate(state, ops, dag, resumed, push=push)
    for node in node_ids:
        live = al.live_request_over(state, node)
        if live is not None:
            raise RuntimeError(
                f"node {node} already has a live request "
                f"{al.request_key(*live[0])} (source_sha "
                f"{str(live[1].get('source_sha'))[:8]}) — approve_node "
                "advances it, a second one is not started"
            )
        _require_upstream_ready(state, ops, dag, node)
        _require_no_reopened_pr(state, ops, node)
    from governance import act_node, act_status

    deps = act_node.DEPS_FACTORY(state)
    live = act_status.mode_probe(state, deps)
    made = act_node.creation(state, ops, deps, live)  # отказ — до первой записи
    generations = {n: act_node.generation_of(made, n) for n in node_ids}
    hashes = {
        node: _content_hash(
            _source_text(ops, state, source_sha, _filename(dag, node)), made.act
        )
        for node in node_ids
    }
    pins = {
        node: _source_upstream_blobs(ops, state, dag, node, source_sha)
        for node in node_ids
    }
    nodes = bundle_dag.composition(dag)
    fingerprint = bundle_dag.composition_fingerprint(nodes)
    joined = _join_target(state, ops, fingerprint, step)
    _require_no_join_for_successor(state, joined, predecessor)
    if joined is not None and joined[1].get("source_sha") != source_sha:
        raise RuntimeError(
            f"the live request {al.request_key(*joined[0])} of the step carries "
            f"bytes from {joined[1].get('source_sha')!r}, not from "
            f"{source_sha[:8]} — they are not joined into one request; wait "
            "until it becomes terminal"
        )
    _require_same_act(joined, made.act)
    policy_record = _creation_policy(
        state, ops, joined, f"nodes {', '.join(node_ids)}", made
    )

    _close_obsolete_wave(state, nodes, fingerprint)
    wave = _wave_for(state, nodes, fingerprint)
    remaining = list(node_ids)
    if joined is not None:
        key = al.request_key(*joined[0])
    else:
        first = remaining.pop(0)
        key = al.start_request(
            state,
            state.ws_id,
            wave,
            step,
            al.next_attempt(state, wave, step),
            [first],
            {first: hashes[first]},
            {first: pins[first]},
            policy=policy_record,
            source_sha=source_sha,
            act=made.act,
            generations={first: generations[first]} if made.act else None,
            predecessor=predecessor,
        )
    for node in remaining:
        al.extend_request(
            state,
            key,
            node,
            hashes[node],
            pins[node],
            generation=generations[node] if made.act else None,
        )
    return _publish_candidate(state, ops, dag, key, push=push)


def _same_live_request(
    state: RunState, node_ids: list[str], source_sha: str
) -> str | None:
    """Ключ живой заявки РОВНО над `node_ids` из `source_sha`, если есть."""
    for nums, op in al.live_requests(state):
        if op.get("source_sha") == source_sha and sorted(
            op.get("nodes") or ()
        ) == sorted(node_ids):
            return al.request_key(*nums)
    return None


def _close_obsolete_wave(
    state: RunState, nodes: tuple[str, ...], fingerprint: str
) -> None:
    """Открытая волна с разошедшимся составом — `obsolete` (§I12).

    Отдельный ИМЕНОВАННЫЙ переход, а не побочный эффект выбора номера:
    смешав их, мы получили бы функцию, которая по имени выбирает волну, а
    по делу хоронит проход. Зовётся с пути предложения — контракт прямо
    разрешает `--approve-node` закрыть устаревшую волну и тем же вызовом
    завести новую: оба действия следуют из одного прочитанного состава, а
    разделив их, мы дали бы составу право разойтись между чтениями.

    Отличие обязано быть ПОЛОЖИТЕЛЬНО установленным — состав здесь уже
    прочитан вызывающим (гвард состава отработал до первой записи), и
    неустановленного исхода на этом пути не существует.
    """
    current = al.open_wave(state)
    if current is None:
        return
    _, recorded = _intent_of(al.wave_records(state)[current], current)
    if recorded == fingerprint:
        return
    al.obsolete_wave(
        state,
        current,
        nodes,
        fingerprint,
        f"the composition of the active DAG has changed: the wave went by "
        f"fingerprint {recorded}, now {fingerprint}",
    )


def _wave_for(state: RunState, nodes: tuple[str, ...], fingerprint: str) -> int:
    """Волна для этого вызова: продолжить открытую либо начать проход.

    Ничего не закрывает — только выбирает. Открытость читается по ЗАПИСИ
    волны, а не по живым заявкам: между вмерженным уровнем `K` и
    заведённым `K+1` живой заявки нет ни одной, и волна обязана этот
    промежуток пережить — иначе `K` не рос бы никогда, а `A` не рос бы
    вовсе.
    """
    current = al.open_wave(state)
    if current is not None:
        return current
    fresh = al.next_wave(state)
    al.open_wave_record(state, fresh, nodes, fingerprint)
    return fresh


def _join_target(
    state: RunState, ops: Ops, fingerprint: str, step: int
) -> tuple[tuple[int, int, int], dict] | None:
    """Живая заявка шага в ОТКРЫТОЙ волне с тем же отпечатком состава, к
    которой узел присоединится; None — будет новая.

    Read-only зеркало решения `_close_obsolete_wave` + `_wave_for` +
    `live_request_for_step` + `_still_accumulating` — без записей, чтобы
    снимок политики читался ДО первой записи (спека approval-policy §4.3)
    под пином той заявки, к которой узел действительно присоединится.
    Intent волны читается тем же `_intent_of`, что и в `_close_obsolete_wave`:
    битая запись отказывает здесь так же, как отказала бы там.
    """
    wave = al.open_wave(state)
    if wave is None:
        return None
    _, recorded = _intent_of(al.wave_records(state)[wave], wave)
    if recorded != fingerprint:
        return None  # `_close_obsolete_wave` закроет её как obsolete
    joined = al.live_request_for_step(state, wave, step)
    if joined is None or not _still_accumulating(state, ops, joined[1]):
        return None
    return joined


def _policy_refusal_text(refusal: af.PolicyRefusal, joining: bool) -> str:
    if refusal.kind == af.POLICY_REFUSAL_SUPERSEDED and joining:
        return (
            f"{refusal.detail}; the live request is pinned to the old version — "
            "wait until phase 2 makes it terminal, then a new candidate"
        )
    return (
        f"{refusal.detail}. Nothing is created; repeat the call after fixing the source"
    )


def _policy_ref(op: dict) -> str:
    """Как назвать политику заявки в сообщениях оператору."""
    policy = op.get("policy") or {}
    if not policy:
        return "политики (заявка старого формата)"
    if op.get("act") == ACT_REVIEW_V1:
        return f"политики {policy['repo']}@{policy['activation_commit']} (review/v1)"
    return f"политики approval-policy@{policy['sha']}"


def _policy_label(op: dict) -> str:
    """То же, что `_policy_ref`, для сообщений оператору (не для тела PR)."""
    policy = op.get("policy") or {}
    if not policy:
        return "the policy (old-format request)"
    if op.get("act") == ACT_REVIEW_V1:
        return f"policy {policy['repo']}@{policy['activation_commit']} (review/v1)"
    return f"policy approval-policy@{policy['sha']}"


def _still_accumulating(state: RunState, ops: Ops, op: dict) -> bool:
    """Можно ли ДОПИСАТЬ узел в эту заявку — по факту форджи, не по леджеру.

    Леджер отвечает «шаг ещё не сделан», а вопрос здесь другой: открыт ли
    candidate-PR ПРЯМО СЕЙЧАС. Величины расходятся штатно — человек мержит
    PR, а фактов мержа в записи ещё нет, — и на этом расхождении
    присоединение стоило человеческого акта: коммит уходил в ветку уже
    вмерженного PR, второго PR не создавалось (номер записан), в base узел
    не попадал никогда, а следующий вызов хоронил ВСЮ заявку с причиной
    «тело узла правили после мержа» — правки, которой не было.

    Поэтому:

    - `candidate_pr` пуст — публикации ещё не было, ветка наша, дописывать
      можно;
    - PR ОТКРЫТ — можно: ровно это и есть накопление вызовов шага в одной
      ветке;
    - PR ВМЕРЖЕН либо ЗАКРЫТ — нельзя: ветка отдана человеку, и вызов
      обязан завести новую заявку того же шага со следующим `A`
      (докстринг `live_request_for_step` говорил это с самого начала, а
      код не делал);
    - состояние не установлено — отказ БЕЗ записей. Присоединиться вслепую
      значит рискнуть человеческим актом, а завести новую заявку вслепую —
      опубликовать второе mergeable предложение рядом с неизвестным
      первым. Обе цены выше цены повтора.
    """
    pr = op.get("candidate_pr")
    if pr is None:
        return True
    return _disposition(_pr_facts(state, ops, pr), pr) is Disposition.OPEN


def _pr_awaiting_merge(state: RunState, node: str) -> int | None:
    """PR живой заявки над узлом, который ЖДЁТ человеческого мержа.

    Нужен диагностике, и весь его смысл — назвать оператору то действие,
    которого система действительно ждёт. Статус узла на этот вопрос не
    отвечает: `approval_pending` одинаково выглядит и когда открыт
    candidate, и когда candidate уже вмержен, а ждут мержа конверта.
    Величину знает только леджер — через ШАГ заявки, а не через номер
    первого попавшегося её PR.

    У заявки два PR, и ждать может каждый из них:

    - шаг `AWAIT_CANDIDATE_MERGE` — ждём candidate: его мерж и есть акт
      одобрения;
    - шаг `AWAIT_FINALIZE_MERGE` — candidate уже вмержен, ждём конверта.
      Назови здесь candidate — оператор уйдёт на вмерженный PR и вернётся
      ни с чем, то есть получит ровно тот лишний круг, ради устранения
      которого эта функция и заведена (issue #189);
    - шаги `CREATE_CANDIDATE` и `FINALIZE` — не ждёт ни один PR: работа за
      механикой, и оператору называют повторный вызов.
    """
    found = al.live_request_over(state, node)
    if found is None:
        return None
    op = found[1]
    step = al.next_step(op)
    if step is al.Step.AWAIT_CANDIDATE_MERGE:
        return op.get("candidate_pr")
    if step is al.Step.AWAIT_FINALIZE_MERGE:
        return op.get("finalize_pr")
    return None


def _require_upstream_ready(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    node_id: str,
) -> None:
    """Все ПРЯМЫЕ upstream честно одобрены в base — и только в base (§I12).

    Не в рабочем дереве и не в head'е открытой candidate-ветки:
    окончательные байты upstream появляются только после фазы 3, до неё в
    ветке лежит `approval_pending` без подписи. Это же требование,
    сформулированное для одного узла, и есть механический запрет выносить
    зависимые уровни DAG одним candidate-PR: посчитай мы пин downstream в
    том же PR, он ссылался бы на состояние, которое в base никогда не
    попадёт.

    Прямые, а не транзитивные: каждый approve сам требовал того же от
    своих upstream, значит индукция покрывает всё замыкание предков — а
    замыкание, собранное помимо этой команды, ловит условие (3) предиката.
    """
    from governance import act_status

    live = act_status.mode_probe(state)
    if isinstance(live, Unavailable):
        raise _unresolved(f"product act mode (upstream {node_id}): {live.reason}")
    statuses = (
        act_status.statuses_at_base(state, ops, dag, live)
        if live.mode == "review"
        else None
    )
    for up in _upstreams(dag, node_id):
        text = _base_text(ops, state, _filename(dag, up))
        if statuses is not None:
            verdict = statuses.of(up)
            if verdict.startswith("unavailable:"):
                raise _unresolved(f"upstream {up} of node {node_id}: {verdict}")
            if verdict != act_status.APPROVED:
                raise RuntimeError(
                    f"upstream {up} is not approved (review/v1): "
                    f"{_review_debt(up, text, verdict).reason}"
                )
            continue
        debt = na.node_debt(
            up,
            text,
            _base_upstream_blobs(ops, state, dag, up),
            awaiting_merge_pr=_pr_awaiting_merge(state, up),
        )
        if debt is None:
            continue
        raise RuntimeError(
            f"upstream {up} of node {node_id} is not approved in base — "
            f"{debt.reason}. Procedure: approve it first "
            f"({debt.procedure}); dependent DAG levels are not submitted by "
            "one candidate PR"
        )


def _require_no_reopened_pr(state: RunState, ops: Ops, node_id: str) -> None:
    """PR терминализированной заявки над этим узлом не переоткрыт (§I12).

    Терминальная запись говорит одно, форджа другое, и разрешать это
    расхождение молча значит выбрать за человека, какое из двух
    предложений считать настоящим. Переход человеческий намеренно —
    расхождение создал человек, и только он знает, что имел в виду.

    Неустановленное состояние PR тоже останавливает, и это НЕ «не
    хоронить»: правило про неустановленный факт защищает живую заявку от
    смерти, а здесь речь о том, публиковать ли ВТОРОЕ mergeable
    предложение, пока про первое ничего не известно. Цена ошибки
    противоположная, значит и fail-closed противоположный.
    """
    for nums, op in al.requests(state):
        if al.is_live(op) or node_id not in (op.get("nodes") or ()):
            continue
        for pr in (op.get("candidate_pr"), op.get("finalize_pr")):
            if pr is None:
                continue
            if _disposition(_pr_facts(state, ops, pr), pr) is Disposition.OPEN:
                raise RuntimeError(
                    f"PR #{pr} of the terminal request "
                    f"{al.request_key(*nums)} (status {op.get('status')}, "
                    f"reason: {op.get('reason')!r}) is reopened. "
                    "Procedure: close the reopened PR, after that recovery "
                    "goes by an ordinary new candidate"
                )


# --- Инвалидация живых заявок ниже по течению ---------------------------


def _invalidate_downstream(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    node_id: str,
    by_key: str,
) -> None:
    """Живые заявки downstream-замыкания — терминально, ДО публикации (§I12).

    Окно, которое это закрывает: заявка над X посчитана против прежнего
    блоба U; над U заводится новая; заявка X остаётся живой, и её candidate
    может быть смержен уже после того, как U сдвинулся, — в base попадает
    одобрение, посчитанное по байтам, которых нет. Убивается поэтому не
    статус, а ЗАЯВКА.

    Порядок «сначала запись, потом закрытие» — из §I10: только запись
    объясняет закрытие. Отсюда же и вторая половина обхода: заявки, уже
    помеченные ЭТОЙ операцией (`invalidated_by == by_key`), проходятся
    снова — их запись есть, а закрытие могло не состояться, и пропусти мы
    их, повтор опубликовал бы candidate поверх открытого предложения ниже.

    Блокирует РОВНО закрытие открытых PR. Вывод ветки из обращения — нет:
    с уникальным именем на заявку старая ветка не мешает ничем, а её
    удаление идёт best-effort без повторного branch-head lookup: этот путь
    сознательно не даёт гарантии подтверждённой очистки — сделай шаг
    блокирующим, и воркстрим, где удаление не подтверждается, не заведёт
    новую заявку никогда.
    """
    closure = downstream_closure(dag, node_id)
    for nums, op in al.requests(state):
        key = al.request_key(*nums)
        if key == by_key:
            continue
        doomed_now = al.is_live(op) and bool(set(op.get("nodes") or ()) & closure)
        already_ours = op.get("invalidated_by") == by_key
        if not doomed_now and not already_ours:
            continue
        if doomed_now:
            al.invalidate_request(
                state,
                key,
                f"withdrawn by request {by_key} over upstream {node_id}: its "
                "proposal was computed against bytes that will be gone after "
                "the cascade",
                by=by_key,
            )
        _close_buried_proposals(state, ops, key)
        for branch in (op.get("branch"), op.get("finalize_branch")):
            if branch:
                # Не блокирует: оставшаяся ветка — неубранный мусор, а не
                # опасность (имена уникальны на заявку, усыновление идёт
                # по записанному head_sha).
                ops.delete_remote_branch(state.repo_slug, branch)


def _close_if_open(state: RunState, ops: Ops, pr: int, key: str, reason: str) -> None:
    """Закрыть PR снятой заявки, если он открыт; иначе — ничего.

    Состояние спрашивается ПЕРВЫМ, и это не оптимизация: `close_pr` по уже
    закрытому PR отдаёт `False`, неотличимый от «нет прав», и повтор
    операции упирался бы в него вечно.

    Вмерженный PR закрывать нечего и не надо: его предложение со стола уже
    ушло — в base, — и долг, который оно там создало, объявит каскад
    нашего же approve. Открытым остаётся только то, что ещё можно смержить,
    и ровно это блокирует публикацию.

    **Причина приходит аргументом, а не зашита в текст** (issue #193).
    Зашитая формулировка — «upstream выносится на одобрение заново, и это
    предложение посчитано против прежних байтов» — верна ровно для одного
    из двух погребений. У outside-DAG-погребения upstream заново никто не
    выносит и байты не «прежние»: узла в бандле нет вовсе. Человек,
    открывший закрытый PR, читал причину, которой не было, — и это хуже
    отсутствия причины, потому что выглядит как объяснение.

    Источник причины — САМА ЗАПИСЬ заявки, а не вторая формулировка рядом
    с первой: разойдись они, в журнале и в PR стояли бы разные объяснения
    одного события, и краснеть бы это не начало (тот же довод, по
    которому `_incomparable_reason` выведен из `_comparable_anchors`).
    """
    if _disposition(_pr_facts(state, ops, pr), pr) is not Disposition.OPEN:
        return
    closed = af.confirm_closed(
        ops,
        state.repo_slug,
        pr,
        f"Предложение снято (§I12). Причина из журнала заявки {key}: {reason}",
    )
    if not closed.established:
        raise _unresolved(
            f"closing PR #{pr} — {closed.detail}; the candidate is NOT published"
        )


# --- Фаза 1: предложение об одобрении -----------------------------------


def _switch_to_request_branch(
    state: RunState, ops: Ops, branch: str, head_sha: str | None
) -> None:
    """Встать на ветку заявки: на её коммит, если он записан, иначе на base.

    Идентичность даёт ЗАПИСЬ, а не имя: `head_sha` заявки пишется durable
    сразу после коммита и до push, поэтому именно он говорит, где наша
    работа. Ушедшая вперёд чужая голова под тем же именем не подхватывается
    — push такой ветки отвергнут как non-ff, и это правильный fail-closed.
    """
    if head_sha is None:
        ops.switch_to(state.target_dir, branch, _base_ref(state))
        return
    ops.fetch_branch(state.target_dir, branch)
    if ops.rev_parse(state.target_dir, head_sha) is None:
        raise RuntimeError(
            f"commit {head_sha[:8]} of the request is unavailable in the clone, "
            f"while branch {branch} is recorded for it. Procedure: fetch the "
            "request branch (git fetch origin <branch>) into this clone and "
            "repeat the call"
        )
    ops.switch_to(state.target_dir, branch, head_sha)


def _carried_text(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    op: dict,
    node: str,
) -> str:
    """Байты узла, которые заявка ВЫНОСИТ: фаза 1 поверх байтов в base.

    ОДНО определение того, что несёт заявка, и оно же — мера для всех
    сверок: приведения ветки к снимку и признака «опубликовано». Пока
    таких определений было два (снимок в леджере и фактическое содержимое
    ветки), они расходились, и расхождения закрывались по одному:
    вмерженный candidate, узел без push, узел без коммита, дельта вместо
    снимка. Пятый способ разойтись нашёлся бы тем же чередом.

    Считается от BASE, а не от текущей ветки, и это существенно: узел
    заявки не может быть тронут каскадом соседа по шагу — у независимых
    узлов одного уровня рёбер между собой нет, — поэтому base и есть та
    точка, от которой фаза 1 определена. Заодно результат перестаёт
    зависеть от того, сколько заходов уже было.

    Пишутся ровно четыре величины: `status`, пины из снимка,
    `approved_content_hash` из снимка и `version + 1`. Подпись НЕ
    пишется — акта ещё не было; прежняя, если узел шёл из `approved`,
    остаётся нетронутой.
    """
    fname = _filename(dag, node)
    text = _node_text(ops, state, op, fname)
    recorded = op["content_hashes"][node]
    actual = _content_hash(text, op.get("act"))
    if actual != recorded:
        raise RuntimeError(
            f"{node}: the node's own bytes in the source are not the ones the "
            f"request submitted (recorded {recorded}, read {actual}) — the "
            "proposal is not published"
        )
    meta, _body = split_frontmatter(text)
    version = int(meta.get("version") or 1)
    if op.get("source_sha") is not None and ops.file_exists_at(
        state.target_dir, _base_ref(state), _rel(state, fname)
    ):
        # S4е: переавторенный файл несёт `version: 1`, а в base может
        # лежать `approved` поколение 2 — «один акт — одно поколение»
        # (§I12) требует шагнуть от старшего из двух.
        base_meta, _ = split_frontmatter(_base_text(ops, state, fname))
        version = max(version, int(base_meta.get("version") or 1))
    # Только четыре величины, побайтово поверх авторского текста
    # (@id:approval-stamp-frontmatter-roundtrip): человек перед подписью
    # читает диф candidate-PR, и в нём обязаны быть лишь строки, которые
    # штамп меняет по смыслу.
    updates: dict[str, object] = {
        "status": na.STATUS_APPROVAL_PENDING,
        "version": version + 1,
        na.SELF_HASH_KEY: recorded,
    }
    pins = op["upstream_pins"][node]
    if pins:
        updates["upstream_hashes"] = dict(pins)
    return update_frontmatter(text, updates)


def _sync_branch_to_snapshot(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    key: str,
) -> tuple[str, ...]:
    """Привести ветку заявки к её снимку ЦЕЛИКОМ и идемпотентно.

    Не «дописать новый узел», а «сделать так, чтобы в ветке лежало ровно
    то, что в снимке» — независимо от того, сколько узлов там уже есть и
    на каком шаге упал прошлый заход. Отсюда перестают быть разными
    случаями «узел не дошёл до коммита», «не дошёл до push» и
    «присоединился к заявке без коммита»: любой заход доводит ветку до
    снимка.

    Идемпотентность держится на сравнении БАЙТОВ с теми, что заявка
    выносит, а не на признаке «мы уже писали»: признак был бы третьим
    состоянием рядом со снимком и веткой, и разойтись ему было бы где.

    Коммитом уходят все изменённые файлы разом — узлы и весь рекурсивный
    след `stale`: частичный коммит оставил бы в ветке `approved`-узел с
    ложным пином. `head_sha` пишется между коммитом и push, иначе падение
    здесь оставляет заявку без единственного факта, по которому её работу
    опознают в удалённой ветке.
    """
    op = state.ops[key]
    _switch_to_request_branch(state, ops, op["branch"], op.get("head_sha"))
    changed: list[str] = []
    for node in op["nodes"]:
        carried = _carried_text(state, ops, dag, op, node)
        rel = _rel(state, _filename(dag, node))
        path = Path(state.target_dir) / rel
        # Узла в ветке может не быть вовсе: заявка волны приносит его
        # первым коммитом (S2), base его ещё не содержит.
        if path.is_file() and path.read_text(encoding="utf-8") == carried:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(carried, encoding="utf-8")
        changed.append(rel)
        changed += _cascade_stale(state, dag, node)
    from governance import act_node

    # Манифест `review/v1` — в коммит candidate (§2, §7): режим и пины живут
    # внутри одобряемого коммита; заявка без маркера манифеста не несёт.
    manifest = act_node.manifest_file(state, dag, op, key)
    if manifest is not None:
        rel, text = manifest
        path = Path(state.target_dir) / rel
        if not (path.is_file() and path.read_text(encoding="utf-8") == text):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            changed.append(rel)
    forced = _sync_source_layer(state, ops, op)
    changed += forced
    if not changed:
        return ()
    # `force_paths` — только когда source-слой есть: форма вызова без него
    # остаётся прежней (стенды подменяют `commit_paths` тремя аргументами).
    force = {"force_paths": tuple(forced)} if forced else {}
    _commit_paths(
        ops,
        state.target_dir,
        changed,
        f"spec: {state.ws_id} — узел(ы) {', '.join(op['nodes'])} вынесены "
        f"на одобрение (approval_pending), каскад stale (fleet-agent)",
        **force,
    )
    head = ops.rev_parse(state.target_dir, "HEAD")
    if head is None:
        raise RuntimeError(
            "the phase 1 commit did not happen: HEAD does not resolve — "
            "the proposal is not published"
        )
    al.record_head_sha(state, key, head)
    return tuple(changed)


def _sync_source_layer(state: RunState, ops: Ops, op: dict) -> list[str]:
    """Source-слой charter (`00-discovery/*`) из `source_sha` в ветку заявки.

    S2/S4д: W1 несёт прямой вход charter сам — в base его ещё нет, а
    `_snapshot_is_published` и фаза 3 читают его по ref. Пути идут в
    `force_paths`: ignore-правило цели `workstreams/*/spec/*` + `!*.md`
    не пускает `00-discovery/` без `-f` (как в `_commit_bundle`).
    → rel-пути, которые изменились.
    """
    source_sha = op.get("source_sha")
    if source_sha is None or "charter" not in op["nodes"] or not state.brief:
        return []
    changed: list[str] = []
    for rel_source in brief_input.descriptor_source_paths(state.brief):
        rel = f"{state.bundle_dir}/{rel_source}"
        fact = af.read_blob_bytes(ops, state.target_dir, source_sha, rel)
        if fact.outcome is not Outcome.FOUND or fact.value is None:
            raise _unresolved(
                f"source layer {rel} in wave branch commit {source_sha[:8]} — "
                f"{fact.detail}"
            )
        path = Path(state.target_dir) / rel
        if path.is_file() and path.read_bytes() == fact.value:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(fact.value)
        changed.append(rel)
    return changed


def _carries_snapshot_shape(text: str, op: dict, node: str) -> bool:
    """Несёт ли этот текст узла то, что заявка вынесла на одобрение.

    Предикат намеренно БАЗОНЕЗАВИСИМ — в отличие от `_carried_text`,
    который считает байты фазы 1 поверх base. Спрашивают его в том числе
    ПОСЛЕ мержа candidate, когда base уже содержит результат этого мержа:
    сверка точных байтов там объявила бы неопубликованным ровно то, что
    только что вмержено, и хоронила бы заявку на ровном месте.

    Сверяются три величины снимка — статус, пины и `approved_content_hash`.
    Их достаточно: узел, не дошедший до коммита, лежит в опубликованной
    голове своими прежними байтами, а прежний статус — не
    `approval_pending` (иначе одобрять было бы нечего).

    Принятый остаток: `version` в предикат не входит, потому что он
    относителен к base, а base между заходами уезжает. Узел, который в
    base УЖЕ лежит ровно в форме этой заявки (след её же предыдущей,
    похороненной попытки), пройдёт сверку и без нашего коммита — и
    получит конверт без инкремента поколения. Ни одна другая проверка от
    этого не страдает: фаза 3 сверяет self-hash и пины, а не `version`.
    """
    meta, _ = split_frontmatter(text)
    pins = meta.get("upstream_hashes")
    pins = dict(pins) if isinstance(pins, dict) else {}
    return (
        meta.get("status") == na.STATUS_APPROVAL_PENDING
        and meta.get(na.SELF_HASH_KEY) == op["content_hashes"][node]
        and pins == dict(op["upstream_pins"][node])
    )


def _snapshot_is_published(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    op: dict,
    head: object,
) -> bool | None:
    """Всё ли из снимка лежит в опубликованной голове; `None` — не узнать.

    Спрашивается СОСТАВ, а не голова. `head_sha` отвечает на вопрос «наш
    ли это коммит», а не «всё ли вынесено» — две разные величины, и
    выводить вторую из первой значит объявить опубликованным узел, который
    в снимок попал, а до коммита не дошёл: голова-то совпадает.

    `None` — факт не установлен (голова не названа, объект недоступен):
    заявку это не хоронит, вызывающий отказывает и предлагает повторить.
    """
    if not isinstance(head, str) or not head:
        return None
    ops.fetch_branch(state.target_dir, op["branch"])
    if ops.rev_parse(state.target_dir, head) is None:
        return None
    for node in op["nodes"]:
        fact = af.read_blob_text(
            ops, state.target_dir, head, _rel(state, _filename(dag, node))
        )
        if fact.outcome is not Outcome.FOUND or fact.value is None:
            return None
        if not _carries_snapshot_shape(fact.value, op, node):
            return False
        direct = bundle_inputs.direct_blobs(state, ops, dag, node, head)
        if direct.outcome is Outcome.FORBIDDEN:
            return False
        if direct.outcome is not Outcome.FOUND or direct.value is None:
            return None
        meta, _body = split_frontmatter(fact.value)
        pins = meta.get("upstream_hashes")
        pins = dict(pins) if isinstance(pins, dict) else {}
        if pins != direct.value:
            return False
    return True


def _cascade_stale(
    state: RunState,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    changed_node: str,
) -> list[str]:
    """Рекурсивный каскад `stale` вниз от изменённого узла; → rel-пути.

    Алгоритм §I12: downstream в `approved` ИЛИ `approval_pending`
    переводится в `stale`; файл этого downstream от перевода изменился —
    значит каскад продолжается от него; на `draft`/`stale` ветка
    обрывается. Меняется РОВНО `status`: подпись, `version`, пины и
    `approved_content_hash` сохраняются.

    Одного уровня мало по механической причине: смена статуса есть правка
    файла, а файл узла входит в пин его собственных downstream. Рекурсия
    конечна без счётчика — узел, уже несущий долг, повторно помечать
    нечем, и на нём ветка обрывается.

    `approval_pending` каскадируется наравне с `approved` (правка по
    ревью): его долг объявлен НЕ ПРО ТОТ upstream, и оставить его значило
    бы оставить на столе предложение, которое уже неверно.
    """
    changed: list[str] = []
    frontier = [changed_node]
    while frontier:
        current = frontier.pop()
        for fname, ups in dag:
            child = bundle_dag.node_id(fname)
            if current not in ups:
                continue
            path = Path(state.target_dir) / _rel(state, fname)
            if not path.is_file():
                # S4б: в волновом прогоне узлов нижних уровней в base ещё
                # нет — помечать нечего, каскад обрывается. Единственное
                # место, где отсутствие файла пропускается: предикаты
                # доставки (`read_dag_state`) его по-прежнему не прощают.
                continue
            text = path.read_text(encoding="utf-8")
            meta, _body = split_frontmatter(text)
            if not na.cascade_marks_stale(meta.get("status")):
                continue
            path.write_text(
                update_frontmatter(text, {"status": na.STATUS_STALE}),
                encoding="utf-8",
            )
            changed.append(_rel(state, fname))
            frontier.append(child)
    return changed


def _publish_candidate(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    key: str,
    debt: na.NodeDebt | None = None,
    *,
    push: bool = True,
) -> ApprovalOutcome:
    """Опубликовать заявку: ветка приводится к снимку, пушится, PR есть.

    `push=False` (S7): остановиться после коммита и записи `head_sha` —
    адаптер раннера докладывает evidence-коммит edge-check поверх головы,
    перезаписывает `head_sha` и публикует тем же кодом с `push=True`.

    «Опубликовать» здесь значит одно: в ветке лежит ровно то, что в
    снимке, и это видно снаружи. Приведение идёт ЦЕЛИКОМ и идемпотентно,
    поэтому вызов одинаково годится и для первого захода, и для любого
    возобновления — падение на любом шаге доигрывается тем же кодом.

    Инвалидация живых заявок downstream стоит ЗДЕСЬ, а не в вызывающем, и
    это существенно: она обязана предшествовать КАЖДОЙ публикации, включая
    возобновление после падения между записью заявки и push'ем. Оставь её
    в одном лишь свежем пути — повтор опубликовал бы mergeable candidate
    поверх живого предложения ниже, то есть ровно то окно, ради которого
    правило написано.
    """
    op = state.ops[key]
    for node in op["nodes"]:
        _invalidate_downstream(state, ops, dag, node, key)
    changed = _sync_branch_to_snapshot(state, ops, dag, key)
    op = state.ops[key]
    if not push:
        head = op.get("head_sha") or ""
        return ApprovalOutcome(
            f"{', '.join(op['nodes'])}: branch {op['branch']} is brought to "
            f"the snapshot (commit {head[:8]}); push and candidate PR are left "
            "to the adapter",
            request=key,
            changed=changed,
        )
    pr = op.get("candidate_pr")
    if pr is not None and op.get("candidate_nodes") != op["nodes"]:
        # devtools#539: узел присоединён к заявке с уже открытым PR. Мерж
        # PR подписывает `op['nodes']`, значит текст обязан объявить их
        # все — и ДО push: иначе в окне между ними PR объявлял бы меньше,
        # чем лежит в его ветке. Заявка старого формата (без
        # `candidate_nodes`) переписывается один раз.
        ops.edit_pr(
            state.target_dir,
            state.repo_slug,
            pr,
            _candidate_title(state, op),
            _candidate_body(state, op, debt),
        )
        al.record_candidate_nodes(state, key, op["nodes"])
    ops.push_branch(state.target_dir, op["branch"])
    from governance import act_node

    if pr is None:
        pr = _adopt_or_create_pr(
            state,
            ops,
            op["branch"],
            op["head_sha"],
            _candidate_title(state, op),
            _candidate_body(state, op, debt),
            act_node.label_for(op),
        )
        al.record_candidate_pr(state, key, pr, nodes=op["nodes"])
    if op.get("act") == ACT_REVIEW_V1:
        return ApprovalOutcome(
            f"{', '.join(op['nodes'])}: submitted for approval, candidate PR "
            f"#{pr}. The approval is an approve by a human from human_approvers "
            "on the head of this PR; after the approve repeat the call — the "
            "agent will deliver the PR",
            request=key,
            changed=changed,
        )
    return ApprovalOutcome(
        f"{', '.join(op['nodes'])}: submitted for approval, candidate PR "
        f"#{pr}. The approval is performed by the MERGE of this PR by an "
        f"account from {_policy_label(op)}; after the merge repeat the call — "
        "it will record the signature by a finalize PR",
        request=key,
        changed=changed,
    )


def _candidate_title(state: RunState, op: dict) -> str:
    return f"spec: {state.ws_id} — одобрение узлов {', '.join(op['nodes'])} (§I12)"


def _candidate_body(state: RunState, op: dict, debt: na.NodeDebt | None) -> str:
    """Тело candidate-PR волны; применённые замечания владельца на паузе
    просмотра (#768) — разделом в конце, только к узлам этой волны
    (`op["nodes"]`); без замечаний тело прежнее."""
    body = _candidate_text(state, op, debt)
    section = review_remarks.pr_section(
        rs.run_dir(state.run_id), stages=op.get("nodes") or ()
    )
    return f"{body}\n\n{section.rstrip()}" if section else body


def _candidate_text(state: RunState, op: dict, debt: na.NodeDebt | None) -> str:
    if op.get("act") == ACT_REVIEW_V1:
        policy = op["policy"]
        return "\n".join(
            [
                (
                    f"Предложение об одобрении узлов бандла {state.ws_id} (§I12, "
                    "акт review/v1)."
                ),
                "",
                (
                    "**Акт одобрения — approve человека из `human_approvers` по "
                    "head этого PR.** Мерж выполнит агент после акта; мерж "
                    "человеком подписи не создаёт."
                ),
                "",
                f"Узлы: {', '.join(op['nodes'])}.",
                f"run-id: {state.run_id}",
                "act: review/v1",
                f"policy-activation: {policy['activation_commit']}",
                *(["", f"Повод: {debt.reason}."] if debt is not None else []),
            ]
        )
    lines = [
        f"Предложение об одобрении узлов бандла {state.ws_id} (§I12).",
        "",
        (
            "**Мерж этого PR И ЕСТЬ акт одобрения**: подпись узла берётся из "
            f"`mergedBy`/`mergedAt` этого мержа, поэтому мержит его человек из "
            f"{_policy_ref(op)}. Агентский мерж подписи не создаёт "
            "и приведёт к отказу финализации."
        ),
        "",
        f"Узлы: {', '.join(op['nodes'])}.",
        f"run-id: {state.run_id}",
        (
            "Изменено: `status → approval_pending`, `version + 1`, пины с "
            "фактических байтов upstream в base, `approved_content_hash` с "
            "собственных байтов узла, плюс рекурсивный каскад `stale` вниз по "
            "DAG. Подпись НЕ записана — акта ещё не было."
        ),
    ]
    policy = op.get("policy") or {}
    if policy:
        # Строку читает `human-merge.sh`: сверяет пин с актуальной версией
        # ДО мержа, чтобы смена политики не сжигала человеческий акт.
        lines.append(f"policy: {policy['repo']}@{policy['sha']}")
    if debt is not None:
        lines += ["", f"Повод: {debt.reason}."]
    return "\n".join(lines)


def _adopt_or_create_pr(
    state: RunState,
    ops: Ops,
    branch: str,
    head_sha: str,
    title: str,
    body: str,
    label: str = HUMAN_MERGE_LABEL,
) -> int:
    """PR на ветке: усыновить свой (по head) либо создать; иначе отказ.

    Усыновление — лечение окна «коммит есть, PR ещё нет», и законно оно
    при ДВУХ условиях сразу: имя ветки уникально на заявку (номер `A`),
    значит PR на ней не может принадлежать другой попытке; и head
    найденного PR совпадает с записанным заявкой `head_sha`. Идентичность
    устанавливает запись, имя лишь говорит, где смотреть.

    Разошёлся head — fail-closed: под нашим именем чужая работа. Одного
    первого условия было бы мало — имя защищает от НАШИХ коллизий, но не
    от чужого push.
    """
    found = af.search_pr(ops, state.repo_slug, branch, any_state=True)
    if found.outcome is Outcome.UNAVAILABLE:
        raise _unresolved(f"search for a PR on branch {branch} — {found.detail}")
    if found.outcome is Outcome.ABSENT:
        return ops.create_pr(
            state.target_dir,
            state.repo_slug,
            branch,
            title,
            body,
            label,
        )
    pr = int(found.value or 0)
    head = _pr_facts(state, ops, pr).get("headRefOid")
    if head != head_sha:
        raise RuntimeError(
            f"branch {branch} already has PR #{pr}, but its head {head} does "
            f"not match {head_sha} recorded by the request — someone else's "
            "work is under our name. Procedure: sort this PR out by hand "
            "(close or accept), the request is not touched"
        )
    return pr


# --- Предикат переоткрытия (sequential-node-approval §3.4) ---------------


def stale_below_top_level(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
) -> list[str]:
    """Узлы `stale` в base — по уровням снизу вверх (§3.4).

    Это узлы ниже верхнего авторенного уровня бандла, чьи одобрения
    устарели: после `--reopen` узла его downstream получает `stale`
    каскадом (D2), и продвижение (авторинг новых уровней, доставка)
    возобновляется только после их переодобрения по уровням (D3) — режим
    `reapprove` волны раннера. Отсутствующие узлы не считаются — их ещё не
    авторили. Пустой список — переодобрять нечего.
    """
    levels = bundle_dag.levels(dag)
    stale: list[str] = []
    for fname, _ in dag:
        node = bundle_dag.node_id(fname)
        text = ops.show_file(state.target_dir, _base_ref(state), _rel(state, fname))
        if text is None:
            continue
        if split_frontmatter(text)[0].get("status") == na.STATUS_STALE:
            stale.append(node)
    return sorted(stale, key=lambda n: (levels[n], n))


# --- Публичный шов для адаптера публикации (edge-check срез 3, S7) --------


def switch_to_request(state: RunState, ops: Ops, key: str) -> None:
    """Встать на ветку заявки на её записанный коммит (для evidence-коммита)."""
    op = state.ops[key]
    _switch_to_request_branch(state, ops, op["branch"], op.get("head_sha"))


def publish_request(
    state: RunState,
    ops: Ops,
    key: str,
    *,
    legacy_bundle: int | None = None,
) -> ApprovalOutcome:
    """Довести публикацию заявки: ветка к снимку, push, PR есть (усыновить
    по записанному `head_sha` либо создать). Идемпотентно."""
    return _publish_candidate(
        state, ops, bundle_dag.dag_for(legacy_bundle), key, push=True
    )


def pr_head(state: RunState, ops: Ops, pr: int) -> str | None:
    """Голова PR по фактам форджи; отказ — `_unresolved` (заявка живёт)."""
    head = _pr_facts(state, ops, pr).get("headRefOid")
    return head if isinstance(head, str) and head else None


# --- Продвижение живой заявки -------------------------------------------


def _advance(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    op: dict,
    key: str,
) -> ApprovalOutcome:
    """Живая заявка продвигается ровно на невыполненный шаг (§I12, пункт 7).

    Шаг выводится из durable-записи, а не из того, что видно снаружи:
    факты форджи говорят, что есть сейчас, а запись — что эта заявка уже
    сделала, и после падения второе восстанавливается только из леджера.
    """
    step = al.next_step(op)
    if step is not al.Step.CREATE_CANDIDATE:
        # Общий вход (спека §10 «до выбора читателя, для обоих путей»; §2
        # «режим — из манифеста»): маршрут решает по фактам PR и манифесту его
        # головы; `None` — старый код продолжает.
        from governance import act_node

        routed = act_node.route(state, ops, dag, op, key, step)
        if routed is not None:
            return routed
    if step is al.Step.CREATE_CANDIDATE:
        # Ни одного «если упали до коммита» здесь больше нет: публикация
        # приводит ветку к снимку целиком и сама решает, что дописать.
        return _publish_candidate(state, ops, dag, key)
    if step is al.Step.AWAIT_CANDIDATE_MERGE:
        return _reconcile_candidate(state, ops, dag, op, key)
    if step is al.Step.FINALIZE:
        return _finalize(state, ops, dag, state.ops[key], key)
    return _reconcile_finalize(state, ops, dag, state.ops[key], key)


def _settle_requests_outside_dag(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
) -> None:
    """Все заявки, чьи узлы выпали из активного DAG, — терминально.

    Обходятся ВСЕ заявки, а не заявка над запрошенным узлом: иначе
    заявка, у которой выпали все узлы до единого, не встречается ни одному
    вызову (по её узлам — отказ «нет в активном DAG», по соседним — уход в
    предложение), остаётся живой навсегда и держит открытым мержаемый
    candidate-PR. Мерж такого PR вернул бы удалённый файл в base — из
    пяти хвостов этот единственный оставлял на столе артефакт.

    **Обход идёт по `al.requests`, а не по `al.live_requests`** (major
    третьего круга ревью #191), и это исправление КЛАССА, а не случая.
    Инвариант, который здесь держится:

        у каждой терминализованной записи, чей сетевой эффект мог не
        состояться, обязан быть путь довести эффект на повторе — и путь
        этот не вправе зависеть от того, по какому узлу пришёл вызов.

    Порядок «durable-запись раньше сетевого эффекта» (§I10) сам по себе
    оставляет окно: между записью и закрытием PR вызов может упасть. После
    записи заявка терминальна, `is_live` False, и обход по живым её уже не
    видит; `_update` терминальную запись не мутирует, так что и руками
    довести нечем. Открытый candidate при этом остаётся мержаемым —
    ровно тот исход, который эта функция объявляет закрытым.

    Выход — маркер `invalidated_by`, по которому свои похороненные записи
    находятся снова (`already_ours`). Приём взят дословно у соседа,
    `_invalidate_downstream`: там он заведён по тому же поводу и тем же
    доводом. Разница только в том, ЧЬЁ имя стоит в маркере: у соседа —
    ключ заявки, снявшей чужую, здесь — `_OUTSIDE_DAG`, потому что эта
    похоронная операция принадлежит не заявке, а вызову.

    Цена названа честно: множество помеченных `_OUTSIDE_DAG` растёт
    монотонно, и каждый следующий вызов спрашивает состояние их PR заново
    (по одному `read_pr` на записанный номер). Растёт оно только там, где
    correction удалил узел из бандла, — событие редкое; а альтернатива
    («спросить один раз») и есть тот самый дефект, ради которого маркер
    заведён.

    Состав сверяется ПОСЛЕ гварда состава бандла, поэтому «узла нет в
    DAG» означает «файла нет в бандле», а не «оператор назвал другой
    `--legacy-bundle`»: несовпадение заявленного состава с фактическим
    каталогом отказывает раньше.
    """
    known = {bundle_dag.node_id(fname) for fname, _ in dag}
    for nums, op in al.requests(state):
        key = al.request_key(*nums)
        missing = [node for node in (op.get("nodes") or ()) if node not in known]
        doomed_now = al.is_live(op) and bool(missing)
        already_ours = op.get("invalidated_by") == _OUTSIDE_DAG
        if not doomed_now and not already_ours:
            continue
        if doomed_now:
            _terminalize_request_outside_dag(state, op, key, known, missing)
        _close_buried_proposals(state, ops, key)


def _terminalize_request_outside_dag(
    state: RunState,
    op: dict,
    key: str,
    known: set[str],
    missing: list[str],
) -> None:
    """Узел заявки выпал из активного DAG — заявка неисполнима (issue #190).

    Живая заявка несёт узлы прежнего состава; correction мог удалить файл
    узла из бандла, и тогда продолжать её нечем: приведение ветки к
    снимку, признак «опубликовано» и сверки фазы 3 обходят `nodes` и ищут
    для каждого файл в активном DAG. Раньше здесь вылетал голый `KeyError`
    из `_filename` — трассировка без диагноза и без выхода.

    Факт установлен положительно, а не выведен из аргумента: состав
    активного DAG сверен с ФАКТИЧЕСКИМ каталогом бандла в base
    (`check_bundle_composition` отрабатывает раньше), значит файла в
    бандле действительно нет. Это тот же класс, что «заявка посчитана
    против байтов, которых больше не станет», и ответ тот же —
    терминальный `invalidated` с причиной, из которого выход обычный:
    новый candidate по актуальному составу.

    Терминализация — журнальный факт, а НЕ отказ вызова: оператор мог
    спросить про соседний узел, и хоронить его вызов за чужую мёртвую
    заявку не за что. Отказ, если он нужен, приходит своим порядком —
    вызов по самому выпавшему узлу упирается в проверку состава DAG,
    которая называет допустимые id.

    Цена названа честно: если candidate этой заявки уже вмержен,
    человеческий акт над её выжившими узлами сгорает — они остаются
    `approval_pending` и пойдут новым candidate. Дешевле замершего
    воркстрима, но не бесплатно.

    Функция пишет ТОЛЬКО запись. Закрытие открытых PR делает
    `_close_buried_proposals` отдельным шагом у вызывающей стороны —
    порядок «durable-запись раньше сетевого эффекта» (§I10) сохранён, но
    шаги разведены намеренно: повтор обязан уметь довести закрытие БЕЗ
    повторной записи, которую терминальная запись всё равно не примет.
    """
    al.invalidate_request(
        state,
        key,
        f"nodes {', '.join(missing)} dropped out of the active DAG "
        f"({', '.join(sorted(known))}) — the request's proposal cannot be "
        "carried out",
        by=_OUTSIDE_DAG,
    )


def _close_buried_proposals(state: RunState, ops: Ops, key: str) -> None:
    """Закрыть открытые PR похороненной заявки — идемпотентно.

    Предложение похороненной заявки остаётся мержаемым, а его мерж создал
    бы подпись под тем, что снято со стола. `_close_if_open` спрашивает
    состояние первым, поэтому повтор по уже закрытому PR — чтение и
    ничего больше; неподтверждённое закрытие отказывает вызову и
    возвращается сюда на следующем заходе.

    Запись читается ИЗ ЛЕДЖЕРА по ключу, а не принимается словарём
    (issue #193): `al.invalidate_request` кладёт в `state.ops` НОВЫЙ
    словарь, и словарь, пойманный обходом до погребения, причины ещё не
    несёт. Читая свежую запись, функция берёт ту самую причину, которая
    погребение и объясняет.
    """
    op = state.ops.get(key) or {}
    reason = op.get("reason") or (
        "no reason is recorded in the request journal — the state is older "
        "than the §I12 rule on reasons or the record was edited by hand"
    )
    for pr in (op.get("candidate_pr"), op.get("finalize_pr")):
        if pr is not None:
            _close_if_open(state, ops, pr, key, reason)


def _reconcile_candidate(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    op: dict,
    key: str,
) -> ApprovalOutcome:
    """Судьба candidate-PR: ждём, хороним по решению человека, либо подпись.

    Три исхода и ровно три источника:

    - PR ОТКРЫТ — ждём человека (§I9), ничего не пишем;
    - PR ЗАКРЫТ без мержа — установленное отсутствие акта: человек РЕШИЛ
      не одобрять. Заявка `abandoned`, инкремент `version` в base не попал
      и откатывать нечего;
    - PR ВМЕРЖЕН — акт состоялся. Подпись создаёт только мерж учёткой из
      allowlist; мерж чужой учёткой — установленный факт, и он ведёт в
      `invalidated`, а не в отказ с сохранением заявки.
    """
    pr = op["candidate_pr"]
    facts = _pr_facts(state, ops, pr)
    # Спрашивается СОСТАВ, а не голова: совпавший `head_sha` означает
    # «коммит наш», а не «всё вынесенное опубликовано», и узел, дошедший
    # до снимка, но не до коммита, при сверке по голове остался бы вне PR
    # навсегда.
    published = _snapshot_is_published(state, ops, dag, op, facts.get("headRefOid"))
    if published is None:
        raise _unresolved(
            f"composition of the proposal in the head of PR #{pr} — the object "
            "is unavailable or the head is not named"
        )
    if _disposition(facts, pr) is Disposition.OPEN:
        if not published:
            # Работа заявки записана, но в голову PR не попала: между
            # коммитом и успешным push вызов отказал (штатно —
            # например, закрытие чужого PR не подтвердилось). «Ждём
            # мержа» здесь было бы тупиком: человек видит в PR не все
            # узлы снимка, а после мержа заявка хоронится целиком.
            # Доигрываем НЕВЫПОЛНЕННЫЙ шаг — ровно как на пути создания.
            _publish_candidate(state, ops, dag, key)
            return ApprovalOutcome(
                f"the proposal of request {key} is published in full to PR "
                f"#{pr}: not all snapshot nodes ({', '.join(op['nodes'])}) were "
                f"in its head. Next — a merge by an account from "
                f"{_policy_label(op)}",
                request=key,
            )
        return ApprovalOutcome(
            f"candidate PR #{pr} is open — waiting for a merge by an account "
            f"from {_policy_label(op)}. Request {key} is alive, nothing is "
            "changed",
            request=key,
        )
    event = af.merge_event(facts)
    if published and event.outcome is Outcome.ABSENT:
        al.abandon_request(
            state, key, f"candidate PR #{pr} is closed without a merge — not approved"
        )
        return ApprovalOutcome(
            f"candidate PR #{pr} is closed without a merge: there was no "
            f"approval, request {key} is abandoned. A new candidate is allowed "
            "and is the regular recovery",
            request=key,
        )
    verdict = _legacy_verdict(state, ops, op, key, facts, published)
    if isinstance(verdict, LegacyHalt):
        raise _unresolved(verdict.text) if verdict.wrap else RuntimeError(verdict.text)
    if isinstance(verdict, Rejected):
        al.invalidate_request(state, key, verdict.detail)
        detail = verdict.detail.removeprefix(f"{verdict.code}: ")
        raise RuntimeError(
            _LEGACY_RAISE[verdict.code].format(pr=pr, key=key, detail=detail)
        )
    merged, authorization = verdict.evidence
    al.record_merge(state, key, merged, authorization)
    return _finalize(state, ops, dag, state.ops[key], key, facts)


@dataclass(frozen=True)
class LegacyHalt:
    """Старый путь не установил факт: `text` — прежнее сообщение; `wrap` —
    через `_unresolved` (иначе прежний `RuntimeError` с тем же текстом)."""

    text: str
    wrap: bool = True


_LEGACY_UNPUBLISHED = "legacy_unpublished"
_LEGACY_UNPINNED = "legacy_unpinned"
_LEGACY_SIGNATURE = "legacy_signature"


def _legacy_outcome(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    op: dict,
    key: str,
    facts: dict,
) -> LegacyAccepted | Rejected | LegacyHalt:
    """Вердикт старого кода по смёрженному candidate без побочных эффектов.

    Тот же код судит старый путь (`_reconcile_candidate`) и provenance
    старого одобрения в продукте `review` (`act_status.LegacyProbe`, ревизия
    b3, B3-1): опубликованный снимок, закреплённый пин политики, его
    отпечаток, `authorized_signature` мержера по прежнему allowlist."""
    published = _snapshot_is_published(state, ops, dag, op, facts.get("headRefOid"))
    return _legacy_verdict(state, ops, op, key, facts, published)


def _legacy_verdict(
    state: RunState,
    ops: Ops,
    op: dict,
    key: str,
    facts: dict,
    published: bool | None,
) -> LegacyAccepted | Rejected | LegacyHalt:
    """`_legacy_outcome` по уже вычисленной опубликованности снимка:
    `_reconcile_candidate` считает её один раз (`fetch_branch` и чтения
    блобов — не повторяются, ревью PR #667)."""
    pr = op["candidate_pr"]
    if published is None:
        return LegacyHalt(
            f"composition of the proposal in the head of PR #{pr} — the object "
            "is unavailable or the head is not named"
        )
    if not published:
        return Rejected(
            _LEGACY_UNPUBLISHED,
            f"the head of PR #{pr} ({facts.get('headRefOid')}) does not hold "
            f"all snapshot nodes of the request ({', '.join(op['nodes'])}), "
            "and the PR is already closed or merged: what was shown to the "
            "human is not what the request submits",
        )
    event = af.merge_event(facts)
    if event.outcome is not Outcome.FOUND or event.value is None:
        return LegacyHalt(f"merge act of candidate PR #{pr} — {event.detail}")
    # Политика перечитывается по ПИНУ заявки (спека approval-policy §4.4).
    # Неустановленный факт (сеть) и отказы об инструменте/окружении
    # сохраняют заявку; смена версии — установленный факт о паре версий →
    # invalidated с причиной `policy_changed` (D3, подписано 2026-09-22).
    pinned = op.get("policy")
    if not pinned:
        return Rejected(
            _LEGACY_UNPINNED,
            "the request did not pin a policy version (old format, §4.6)",
        )
    policy = af.policy_snapshot(ops, pinned_sha=pinned["sha"])
    if policy.outcome is Outcome.UNAVAILABLE:
        return LegacyHalt(f"signing policy for the merge of PR #{pr}: {policy.detail}")
    if policy.outcome is Outcome.FORBIDDEN:
        refusal = policy.value
        assert isinstance(refusal, af.PolicyRefusal)
        if refusal.kind == af.POLICY_REFUSAL_SUPERSEDED:
            return Rejected(
                af.INVALIDATION_POLICY_CHANGED,
                f"{af.INVALIDATION_POLICY_CHANGED}: {refusal.detail}",
            )
        return LegacyHalt(
            f"{refusal.detail}. Request {key} is alive, the merge fact is not "
            "recorded; fix the source/environment and retry",
            wrap=False,
        )
    snapshot = policy.value
    assert isinstance(snapshot, af.PolicySnapshot)
    if snapshot.fingerprint != pinned["fingerprint"]:
        return LegacyHalt(
            f"policy {snapshot.source}: what was read is not what request "
            f"{key} pinned (fingerprint {snapshot.fingerprint} ≠ "
            f"{pinned['fingerprint']}) — a substitution or a failure of the "
            "read path; the request is alive, nothing is written",
            wrap=False,
        )
    signature = af.authorized_signature(event.value, snapshot)
    if signature.outcome is Outcome.FORBIDDEN:
        return Rejected(_LEGACY_SIGNATURE, signature.detail)
    return LegacyAccepted(event.value.login, evidence=(event.value, signature.value))


#: Тексты отказа старого пути — те же, что писал `_reconcile_candidate` до
#: выделения `_legacy_outcome`.
_LEGACY_RAISE = {
    _LEGACY_UNPUBLISHED: "PR #{pr} did not end on the proposal of request {key} — "
    "some of its nodes were not shown to the human. The request is invalidated; "
    "recovery: a new candidate over the same nodes",
    _LEGACY_UNPINNED: "request {key} did not pin a policy version — invalidated; "
    "recovery: a new candidate over the same nodes",
    af.INVALIDATION_POLICY_CHANGED: "{detail}. Request {key} is invalidated; to "
    "establish the authorization again — a new candidate over the same nodes",
    _LEGACY_SIGNATURE: "{detail}. Request {key} is invalidated; recovery: a new "
    "candidate over the same nodes, a merge by an account from the allowlist "
    "will give a valid signature",
}


def _record_finalize_identity(state: RunState, ops: Ops, key: str, pr: int) -> None:
    """SHA мержа finalize у форджи — в заявку, ДО её завершения (#392).

    Источник тот же, что у candidate (`af.merge_event`, fail-closed на
    отсутствующем `mergeCommit.oid`), но предмет другой: это идентичность
    РЕЗУЛЬТАТА, тогда как `merge_commit` candidate — доказательство акта.

    Отказ читать факт не хоронит заявку: `_unresolved` оставляет её живой
    и предлагает повтор. Молча завершить заявку без идентичности нельзя —
    тогда прогон снова не помнил бы, что именно подтверждает.
    """
    fact = af.merge_event(_pr_facts(state, ops, pr))
    if fact.outcome is not Outcome.FOUND or fact.value is None:
        raise _unresolved(f"merge SHA of finalize PR #{pr} — {fact.detail}")
    al.record_finalize_merge_commit(state, key, fact.value.commit)


def _ensure_finalize_identity(state: RunState, ops: Ops, key: str, op: dict) -> None:
    """Идентичность результата ПЕРЕД завершением заявки — на ЛЮБОМ пути.

    Ревью #393 (блокирующее): путь «конверт уже в base» завершал заявку
    без `finalize_merge_commit`. Достижим он буднично — гибель после
    создания finalize-PR, но ДО сохранения его номера: человек мержит PR
    руками, повтор видит готовый конверт и закрывает заявку. Прогон при
    этом навсегда теряет знание о том, что подтверждает.

    Восстановление, а не только отказ: номер PR ищется по ВЕТКЕ заявки,
    если в леджере его нет. Не нашли — `_unresolved`: заявка остаётся
    живой, оператор видит причину. Завершить без идентичности нельзя ни
    при каких обстоятельствах — это и есть предмет правки.
    """
    if op.get("finalize_merge_commit"):
        return
    pr = op.get("finalize_pr")
    if pr is None:
        # Имя ветки берётся из САМОЙ заявки (`finalize_branch`), а не
        # собирается заново: `ws_id`/`step`/`attempt` в op есть, но
        # `ws_id` там НЕ лежит — ревью #393, круг 2, поймало KeyError.
        # Второе вычисление имени было бы и лишним, и расходящимся.
        branch = op.get("finalize_branch")
        if not branch:
            raise _unresolved(
                f"request {key} carries neither finalize_pr nor finalize_branch "
                "— there is nothing to restore the identity of the result from"
            )
        try:
            # `any_state=True` обязателен: искомый finalize УЖЕ вмержен,
            # а поиск по умолчанию видит только открытые PR (ревью #393).
            pr = ops.find_pr(state.repo_slug, branch, any_state=True)
        except OPS_FAILURES as exc:
            raise _unresolved(
                f"search for the finalize PR of request {key} by branch {branch}: {exc}"
            ) from exc
        if pr is None:
            raise _unresolved(
                f"the finalize PR of request {key} is found neither in the "
                f"ledger nor by branch {branch} — the identity of the result is "
                "not established, and the request cannot be completed without it"
            )
        al.record_finalize_pr(state, key, pr)
    _record_finalize_identity(state, ops, key, pr)


def _reconcile_finalize(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    op: dict,
    key: str,
) -> ApprovalOutcome:
    """Судьба финализирующего PR: ждём, завершаем либо инвалидируем."""
    pr = op["finalize_pr"]
    where = _disposition(_pr_facts(state, ops, pr), pr)
    if where is Disposition.OPEN:
        # По агентской политике открытый finalize — не «ждём человека», а
        # повтор агентского мержа (ревью #233): прошлый заход мог упасть на
        # транзиентном UNKNOWN форджи или сети. Гейт формы и пин головы
        # делают повтор безопасным; лейбл человеку обвязка чтит сама.
        head = op.get("finalize_head_sha")
        if (
            head is not None
            and finalize_merge_policy(state.target_dir, mode=state.mode)[0] == "agent"
        ):
            reason = _try_agent_merge(
                state, ops, dag, op, list(op["nodes"]), pr, str(head)
            )
            if reason is None:
                return _reconcile_finalize(state, ops, dag, op, key)
            advice = " (`make human-merge`)" if reason.human_merge_helps else ""
            return ApprovalOutcome(
                f"finalize PR #{pr} is open: {reason.reason}"
                f"{advice}. Request {key} stays alive as long as it is open",
                request=key,
            )
        return ApprovalOutcome(
            f"finalize PR #{pr} is open — waiting for the merge. Request {key} "
            "stays alive as long as it is open",
            request=key,
        )
    if where is Disposition.MERGED:
        # Состояние PR — не конверт. Вмерженный финализирующий PR почти
        # всегда означает конверт в base, но «почти всегда» и есть тот
        # зазор, из-за которого контракт требует сверять БАЙТЫ, а не
        # ответ форджи: PR мог быть вмержен в другую базу, а мог нести не
        # тот конверт. Проверяются те же величины, что и в фазе 3, и
        # несошедшаяся хоронит заявку по установленному факту.
        ops.checkout_and_pull(state.target_dir, _base_ref(state))
        pending = _verify_nodes_in_base(state, ops, dag, op, key)
        _require(
            state,
            key,
            not pending,
            f"finalize PR #{pr} is merged, but nodes {', '.join(pending)} "
            "in base are still approval_pending — the envelope is not there",
        )
        _ensure_finalize_identity(state, ops, key, op)
        al.complete_request(state, key)
        return ApprovalOutcome(
            f"the signature envelope is in base (PR #{pr}): nodes "
            f"{', '.join(op['nodes'])} are honestly approved, request {key} "
            "is completed",
            request=key,
        )
    al.invalidate_request(
        state, key, f"finalize PR #{pr} was closed by a human without a merge"
    )
    raise RuntimeError(
        f"finalize PR #{pr} is closed without a merge — the envelope did not "
        f"get into base, request {key} is invalidated. Recovery: a new "
        "candidate over the same nodes"
    )


# --- Фаза 3: механическая финализация конверта --------------------------


def _finalize(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    op: dict,
    key: str,
    facts: dict | None = None,
) -> ApprovalOutcome:
    """Сверить пять фактов и записать конверт — ничего кроме конверта.

    Сверки идут ДО первой записи, и каждая сравнивает ПЕРЕСЧЁТ с
    записанным, а не поле с самим собой: поле отвечает на вопрос «что мы
    записали», пересчёт — «что там лежит на самом деле», и сверка имеет
    смысл только между разными ответами.

    Любой несошедшийся факт — fail-closed без записи конверта; заявка при
    этом терминализуется в `invalidated` ТОЛЬКО по положительно
    установленному факту, а неустановленный оставляет её живой.

    Пятая сверка — про личность — выполнена там, где факт
    устанавливается: в `_reconcile_candidate`, до записи фактов мержа.
    Здесь проверяется ЦЕЛОСТНОСТЬ записанного решения — то ли это решение
    и о том ли мерже, — но allowlist не применяется заново. Иначе правка
    конфигурации задним числом переавторизовывала бы прошлое: заявка,
    честно классифицированная вчера, умирала бы сегодня оттого, что
    список сузили, — и это ровно тот класс, ради которого §I12 сделал
    терминальный статус durable, а не выводимым.

    `facts` передаются, когда PR уже прочитан этим же вызовом (сквозной
    проход «мерж увидели — тут же финализируем»). На нём сверка
    идентичности вырождается в тождество, и это честно: её предмет —
    ВОЗОБНОВЛЕНИЕ, где запись сделана прошлым запуском, а факты читаются
    заново. Второе чтение того же PR ради видимости независимости было бы
    хуже: оно ничего не доказывает и стоит запроса.
    """
    pr = op["candidate_pr"]
    event = af.merge_event(facts if facts is not None else _pr_facts(state, ops, pr))
    if event.outcome is not Outcome.FOUND:
        raise _unresolved(f"merge act of candidate PR #{pr} — {event.detail}")
    merged = event.value
    assert merged is not None
    if (
        merged.commit != op["merge_commit"]
        or merged.login != op["merged_by"]
        or merged.merged_at != op["merged_at"]
    ):
        al.invalidate_request(
            state,
            key,
            f"the merge identity of PR #{pr} differs from the recorded one: "
            f"the request remembers {op['merged_by']}/{op['merged_at']}/"
            f"{op['merge_commit']}, the forge returns {merged.login}/"
            f"{merged.merged_at}/{merged.commit}",
        )
        raise RuntimeError(
            f"the merge facts of PR #{pr} do not match the recorded ones — "
            f"request {key} is invalidated; recovery: a new candidate"
        )
    auth = op.get("authorization")
    if (
        not isinstance(auth, dict)
        or auth.get("login") != op["merged_by"]
        or not auth.get("policy")
    ):
        al.invalidate_request(
            state,
            key,
            "the merge authorization decision is not recorded or belongs to "
            f"another merge: the request has {auth!r} with merged_by "
            f"{op['merged_by']!r}",
        )
        raise RuntimeError(
            f"request {key} does not carry a whole authorization decision for "
            "its merge — invalidated; recovery: a new candidate"
        )
    in_base = ops.is_ancestor(state.target_dir, op["merge_commit"], _base_ref(state))
    if in_base is None:
        raise _unresolved(
            f"whether merge commit {op['merge_commit'][:8]} is in the history "
            f"of {_base_ref(state)}"
        )
    if not in_base:
        al.invalidate_request(
            state,
            key,
            f"merge commit {op['merge_commit']} of PR #{pr} is absent from "
            f"the history of {_base_ref(state)}",
        )
        raise RuntimeError(
            f"the merge commit of PR #{pr} is not in the history of "
            f"{_base_ref(state)} — request {key} is invalidated; recovery: a "
            "new candidate"
        )
    pending = _verify_nodes_in_base(state, ops, dag, op, key)
    if not pending:
        _ensure_finalize_identity(state, ops, key, op)
        al.complete_request(state, key)
        return ApprovalOutcome(
            f"the envelope of nodes {', '.join(op['nodes'])} is already in "
            f"base — request {key} is completed",
            request=key,
        )
    return _publish_envelope(state, ops, dag, key, pending)


def _verify_nodes_in_base(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    op: dict,
    key: str,
) -> list[str]:
    """Сверки 3 и 4 по каждому узлу; → узлы, которым конверт ещё нужен.

    По `approved_content_hash` сравнений ДВА, и это не педантизм: поле —
    то, что мы сами записали, и правку ТЕЛА узла после мержа оно не
    замечает по построению. Первое сравнение отвечает «вмержены ли те
    байты, которые заявка выносила», второе — «пройдёт ли узел предикат
    после конверта». По пинам — та же пара и по тому же поводу: одно
    ловит сдвиг upstream, другое — правку самих пинов.
    """
    pending: list[str] = []
    for node in op["nodes"]:
        text = _base_text(ops, state, _filename(dag, node))
        meta, _ = split_frontmatter(text)
        recomputed = _content_hash(text, op.get("act"))
        _require(
            state,
            key,
            recomputed == op["content_hashes"][node],
            f"{node}: self-hash of the actual bytes in base {recomputed} != "
            f"the one submitted by the request {op['content_hashes'][node]} — "
            "the wrong bytes were merged",
        )
        _require(
            state,
            key,
            meta.get(na.SELF_HASH_KEY) == recomputed,
            f"{node}: field {na.SELF_HASH_KEY} = "
            f"{meta.get(na.SELF_HASH_KEY)} != the recomputed {recomputed} — the "
            "node body was edited after the merge",
        )
        actual = _base_upstream_blobs(ops, state, dag, node)
        pins = meta.get("upstream_hashes")
        pins = dict(pins) if isinstance(pins, dict) else {}
        _require(
            state,
            key,
            pins == actual,
            f"{node}: pins {pins} != the actual upstream blobs in base "
            f"{actual} — upstream moved between the phases",
        )
        _require(
            state,
            key,
            pins == dict(op["upstream_pins"][node]),
            f"{node}: pins {pins} != the request snapshot "
            f"{dict(op['upstream_pins'][node])} — the pins were edited after "
            "the merge",
        )
        status = meta.get("status")
        if status == na.STATUS_APPROVAL_PENDING:
            pending.append(node)
            continue
        _require(
            state,
            key,
            status == na.STATUS_APPROVED
            and meta.get("approved_by") == op["merged_by"]
            and meta.get("approved_at") == op["merged_at"],
            f"{node}: in base the status is {status!r} with signature "
            f"{meta.get('approved_by')!r}/{meta.get('approved_at')!r} — the "
            "request submitted it for approval, but the envelope in base is "
            "not its own",
        )
    return pending


def _require(state: RunState, key: str, ok: bool, detail: str) -> None:
    """Сверка фазы 3: несошлась — `invalidated` с причиной и отказ.

    Постоянный семантический отказ, а не «повторите»: факт прочитан,
    однозначен и противоречит заявке. Перемержить уже вмерженный candidate
    нельзя, поэтому выход отсюда — новый candidate над теми же узлами
    (пункт 7), и он разрешён ровно потому, что эта запись терминальна.
    """
    if ok:
        return
    al.invalidate_request(state, key, detail)
    raise RuntimeError(
        f"the phase 3 check did not converge: {detail}. Request {key} is "
        "invalidated; recovery: a new candidate — pins and self-hash are "
        "recomputed from the current base, a merge by the right account gives "
        "a valid signature"
    )


def _publish_envelope(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    key: str,
    nodes: list[str],
) -> ApprovalOutcome:
    """Второй PR заявки: `approval_pending → approved` плюс подпись.

    Меняется ТОЛЬКО конверт — ни тела, ни пинов, ни
    `approved_content_hash`, ни `version`. Последнее — жёсткое требование
    §I12: фаза 3 обязана быть проверяемо-узкой, иначе она снова становится
    механикой, правящей содержание; и один акт одобрения — одно поколение
    документа, а второй инкремент рассказал бы про поколение, которого не
    было.
    """
    op = state.ops[key]
    branch = op["finalize_branch"]
    head = op.get("finalize_head_sha")
    if head is None:
        ops.switch_to(state.target_dir, branch, _base_ref(state))
        changed: list[str] = []
        for node in nodes:
            path = Path(state.target_dir) / _rel(state, _filename(dag, node))
            path.write_text(
                update_frontmatter(
                    path.read_text(encoding="utf-8"),
                    {
                        "status": na.STATUS_APPROVED,
                        "approved_by": op["merged_by"],
                        "approved_at": op["merged_at"],
                    },
                ),
                encoding="utf-8",
            )
            changed.append(_rel(state, _filename(dag, node)))
        _commit_paths(
            ops,
            state.target_dir,
            changed,
            f"spec: {state.ws_id} — конверт подписи узлов "
            f"{', '.join(nodes)} (approved by {op['merged_by']}, §I12)",
        )
        head = ops.rev_parse(state.target_dir, "HEAD")
        if head is None:
            raise RuntimeError(
                "the envelope commit did not happen: HEAD does not resolve"
            )
        al.record_finalize_head_sha(state, key, head)
    else:
        _switch_to_request_branch(state, ops, branch, head)
        changed = [_rel(state, _filename(dag, node)) for node in nodes]
    ops.push_branch(state.target_dir, branch)
    # ADR-ECO-011 D5: финализирующий PR подписи не создаёт — по умолчанию
    # его мержит агент в этом же вызове; лейбл «человеку» — только по
    # human-политике (тогда обвязка отказывает по лейблу, как раньше).
    who, why = finalize_merge_policy(state.target_dir, mode=state.mode)
    finalize_head = str(state.ops[key]["finalize_head_sha"])
    pr = _adopt_or_create_pr(
        state,
        ops,
        branch,
        finalize_head,
        f"spec: {state.ws_id} — подпись узлов {', '.join(nodes)} (§I12, конверт)",
        _finalize_body(state, state.ops[key], nodes),
        HUMAN_MERGE_LABEL if who == "human" else "",
    )
    al.record_finalize_pr(state, key, pr)
    if who == "agent":
        # Гейт вместо ревью: мержится ТОЛЬКО коммит, который механика
        # авторила сама (пин `finalize_head_sha` из леджера), и лишь если
        # его дифф — ровно конверт. Ветка, лишь похожая на finalize, этим
        # путём не мержится вовсе: для accept-pr/S7 она обычный PR с ревью.
        # Отказ — не ошибка: PR остаётся человеку, заявка жива, следующий
        # вызов пробует агентский мерж снова.
        reason = _try_agent_merge(state, ops, dag, op, nodes, pr, finalize_head)
        if reason is None:
            return _reconcile_finalize(state, ops, dag, state.ops[key], key)
        tail = (
            " The PR is left to a human (`make human-merge`), the request is alive"
            if reason.human_merge_helps
            else " The request is alive"
        )
        return ApprovalOutcome(
            f"the signature of nodes {', '.join(nodes)} is submitted by "
            f"finalize PR #{pr} (approved_by = {op['merged_by']}, approved_at = "
            f"{op['merged_at']}); {reason.reason}.{tail}",
            request=key,
            changed=tuple(changed),
        )
    return ApprovalOutcome(
        f"the signature of nodes {', '.join(nodes)} is submitted by "
        f"finalize PR #{pr} (approved_by = {op['merged_by']}, approved_at = "
        f"{op['merged_at']}). It is merged by an account from "
        f"{_policy_label(op)} — a human ({why}; `make human-merge`); it is "
        "NOT the source of the signature — the signature is formed by the "
        "merge facts of the candidate PR",
        request=key,
        changed=tuple(changed),
    )


_ENVELOPE_KEYS = ("status", "approved_by", "approved_at")
#: Агентский мерж finalize: форджа считает mergeability асинхронно, и сразу
#: после создания PR обвязка видит UNKNOWN — «факт не установлен», код 2
#: (как сеть/неразобранные факты); только он транзиентен: попытка
#: повторяется с паузой в том же вызове, а открытый finalize пробуется
#: снова следующим вызовом. Код 3 — гвард (лейбл, форма, authority-root):
#: повтор не поможет; 4 — форджа отклонила. `_SLEEP` — точка подмены.
_MERGE_ATTEMPTS = 3
_MERGE_RETRY_DELAY = 2.0
_TRANSIENT_MERGE_CODES = frozenset({2})
_MERGE_CODE_HINTS = {
    2: "fact not established or network — a repeated call tries again",
    3: "harness guard — a human merges, a retry will not help",
    # Не «мержит человек»: одобряющее ревью проверено ДО вызова, и самый
    # частый повод сюда больше не доходит. Проверка предсказывает правило
    # форджи, но решает всегда она — причину называет её ответ.
    4: (
        "the forge rejected the merge — the decision is its own; the approval "
        "was checked before the call, so the reason is another repository rule "
        "(rulesets)"
    ),
    5: "the head or the base moved after the check — a retry pins the new tip",
    6: "the DarkFactory halt is on — merge after the halt is lifted",
}
_SLEEP = time.sleep
#: Ожидание обязательных проверок ПЕРЕД мержем finalize (devtools#277,
#: живой волновой прогон 2026-09-22): форджа отклоняла мерж кодом 405
#: «Required status check is in progress» ровно один раз на волну, и
#: каждый отказ стоил оператору лишнего resume. Потолок — произведение:
#: опрос раз в `_CHECKS_POLL_SECONDS`, не более `_CHECKS_POLL_LIMIT` раз.
_CHECKS_POLL_LIMIT = 40
_CHECKS_POLL_SECONDS = 30.0
#: Опросов подряд с пустым rollup до чтения `.github/workflows` (test).
_NO_CHECKS_GRACE_POLLS = 4


@dataclass(frozen=True)
class MergeRefusal:
    """Почему агентский мерж не состоялся — и помогает ли тут человек.

    Отказ форджи или гварда обвязки человек закрывает собой, и звать его
    правильно. Отсутствующую scope-аттестацию он собой не закрывает: её
    публикует ревью-контур, после чего мержит тот же агент. Совет «мержит
    человек», дописанный к такому отказу, противоречил бы инструкции,
    которую отказ уже несёт, — поэтому повод для совета решает сам отказ,
    а не место, где его печатают.
    """

    reason: str
    human_merge_helps: bool
    #: повтор того же вызова уместен (проверки ещё идут) — у доставки candidate
    #: `review/v1` это `waiting_delivery`, а не остановка
    retry: bool = False


def _missing_approving_review(
    state: RunState,
    ops: Ops,
    pr: int,
    *,
    kind: str = "finalize-PR",
    retry: str | None = None,
) -> str | None:
    """Есть ли у finalize-PR действующее одобряющее ревью? None — есть.

    `kind`/`retry` — вид PR и команда повтора в тексте отказа для иного
    вызывающего (stop-PR `--reopen`); по умолчанию тексты finalize прежние.

    Правило репозитория требует одного одобряющего ревью, а автор PR —
    учётка, запустившая механику, и себя она апрувить не может. У свежего
    finalize-PR одобрения нет ни разу: прогон S7 (2026-09-21) дал шесть
    отказов из шести. Лечит его scope-аттестация, которую ревью-контур
    публикует на подтверждённо прозаический PR без вызова модели, — но
    шага не было в процедуре, и отказ форджи называл лекарством человека.

    Проверка ПРЕДВАРИТЕЛЬНАЯ: она предсказывает одно правило, а мерж
    разрешает форджа целиком. Поэтому «одобрение есть» мержа не обещает —
    оно лишь снимает повод не пробовать.

    Действующим считается ПОСЛЕДНЕЕ ревью каждого логина: `APPROVED`,
    перекрытый позднейшим `CHANGES_REQUESTED`, одобрением не является.
    «Последнее» берётся из порядка, в котором ревью отдаёт
    `pulls/<n>/reviews` — хронологического; своей сортировки здесь нет,
    потому что поля времени `ops.pr_reviews` не проецирует.
    Логин не сверяется ни с кем: правило форджи засчитывает одобрение
    любого, у кого есть доступ, и требовать именно учётку контура значило
    бы отказывать там, где форджа пропускает.
    """
    if state.mode == "test":
        return _missing_journal_attestation(state, ops, pr, kind=kind, retry=retry)
    reviews = ops.pr_reviews(state.repo_slug, pr)
    if reviews is None:
        return (
            f"agent merge NOT performed — the review list of {kind} #{pr} "
            'is not obtained: "no approval" and "it is not visible" are '
            f"indistinguishable, fail-closed. Procedure: repeat {retry or 'the call'}"
        )
    effective: dict[str, str] = {}
    for review in reviews:
        stateful = str(review.get("state", ""))
        if stateful == "PENDING":
            continue
        effective[str(review.get("login"))] = stateful
    if "APPROVED" in effective.values():
        return None
    return (
        f"agent merge NOT performed — {kind} #{pr} has no effective "
        "approving review, which the repository rule requires. "
        f"Procedure: publish a scope attestation (`review-pr.sh {pr}`; for a "
        "PR confirmed as prose-only it is published without a model call), "
        f"then repeat {retry or 'the same `--approve-node` call'}"
    )


def _missing_journal_attestation(
    state: RunState, ops: Ops, pr: int, *, kind: str, retry: str | None
) -> str | None:
    """`test` (план 3c-2): одобрение — успешная scope-аттестация PR в журнале.

    Одна учётка не может одобрить свой PR, и аттестация в `test` —
    `COMMENTED`-обзор, а не `APPROVED`. Поэтому вместо ревью форджи
    читается последняя запись журнала с `finalize_pr == pr` и
    `review_exit`: None — `review_exit == 0` на текущей голове PR; иначе
    отказ с названной причиной (нет записи, ненулевой код, другая голова).
    """
    attested = [
        op
        for op in state.ops.values()
        if isinstance(op, dict) and op.get("finalize_pr") == pr and "review_exit" in op
    ]
    again = retry or "the same `--approve-node` call"
    if not attested:
        return (
            f"agent merge NOT performed — the journal has no scope attestation "
            f"of {kind} #{pr} (test mode). Procedure: attestation "
            f"(`review-pr.sh {pr}`), then repeat {again}"
        )
    record = attested[-1]
    if record["review_exit"] != 0:
        return (
            f"agent merge NOT performed — the scope attestation of {kind} "
            f"#{pr} in the journal is unsuccessful (review-pr.sh returned "
            f"{record['review_exit']}, test mode)"
        )
    head = pr_head(state, ops, pr)
    if record.get("head") != head:
        return (
            f"agent merge NOT performed — the scope attestation of {kind} "
            f"#{pr} is recorded on head {str(record.get('head'))[:8]}, while "
            f"the PR head is {str(head)[:8]} (test mode). Procedure: attest the "
            f"current head again, then repeat {again}"
        )
    return None


def _try_agent_merge(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    op: dict,
    nodes: list[str],
    pr: int,
    head: str,
    *,
    form: Callable[[], str | None] | None = None,
    base: str | None = None,
    kind: str = "finalize-PR",
    retry: str | None = None,
) -> MergeRefusal | None:
    """Агентский мерж finalize: None — вмержен; иначе отказ с причиной и
    признаком, помогает ли здесь человеческий мерж. Идемпотентно: гейт
    формы читает коммит, голова пинована — повторный вызов
    `--approve-node` пробует снова (ревью #233).
    """
    # `^{commit}` обязателен: голый 40-hex `rev-parse --verify` принимает
    # синтаксически, не проверяя, что объект есть в клоне.
    if ops.rev_parse(state.target_dir, f"{head}^{{commit}}") is None:
        # Клон мог быть пересоздан при живом леджере: объект конверта
        # подтягивается веткой заявки, как на пути возобновления публикации,
        # а не выдаётся за дефект формы (ревью #233).
        ops.fetch_branch(state.target_dir, op["finalize_branch"])
        if ops.rev_parse(state.target_dir, f"{head}^{{commit}}") is None:
            return MergeRefusal(
                f"envelope commit {head[:8]} is unavailable in the clone. "
                f"Procedure: fetch the request branch (git fetch origin "
                f"{op['finalize_branch']}) and repeat the call",
                human_merge_helps=False,
            )
    # `form` — проверка формы коммита конверта `review/v1`
    # (`act_node.envelope_commit_defect`); без неё — конверт frontmatter.
    defect = (
        form()
        if form is not None
        else _envelope_form_defect(state, ops, dag, op, nodes, head)
    )
    if defect is not None:
        return MergeRefusal(
            f"agent merge NOT performed — {defect}", human_merge_helps=True
        )
    missing = _missing_approving_review(state, ops, pr, kind=kind, retry=retry)
    if missing is not None:
        return MergeRefusal(missing, human_merge_helps=False)

    # Конверт finalize базу не пинует: у него нет вердикта, от базы которого
    # его можно было бы пиновать, — пин базы есть свойство вызывающего с
    # вердиктом (accept-pr). `base` передаёт вызывающий, чья форма проверена
    # против конкретной верхушки базы (stop-PR `reopen`): обвязка сверяет пин
    # с живой верхушкой текущей базы PR (devtools#223), ретаргет — отказ.
    def record_skip(_reason: str) -> None:
        # test, репо без CI: именованный пропуск, как у candidate и
        # tasks-merge (живой прогон на Linux 11.11 — без колбэка finalize
        # ждал потолок 1200 с и уходил человеку). В strict колбэк не читается.
        op["finalize_checks_skip"] = pr_checks.NO_CHECKS_TEST
        rs.save(state)

    waited = _await_required_checks(state, ops, pr, head, on_no_checks=record_skip)
    if waited is not None:
        return waited
    code = 0
    for attempt in range(_MERGE_ATTEMPTS):
        if base is not None and form is not None:
            # Ожидание проверок и пауза ретрая — минуты: PR могли перенацелить на
            # ветку с той же верхушкой, что база, и `--expect-base` это пропустит
            # (сверяет с верхушкой ТЕКУЩЕЙ базы PR). Форма (вкл. `baseRefName`) —
            # заново прямо перед мержем; только у вызывающего с пином базы.
            late = form()
            if late is not None:
                return MergeRefusal(
                    f"agent merge NOT performed — {late}", human_merge_helps=True
                )
        # `target_dir` — только в test-прогоне: strict-вызов сохраняет прежнюю
        # сигнатуру `ops.merge` (стенды act-тестов её не расширяли).
        extra = {"target_dir": state.target_dir} if state.mode == "test" else {}
        code = ops.merge(state.repo, pr, head, base, **extra)
        if code == 0:
            return None
        if code not in _TRANSIENT_MERGE_CODES or attempt == _MERGE_ATTEMPTS - 1:
            break
        _SLEEP(_MERGE_RETRY_DELAY)
    hint = _MERGE_CODE_HINTS.get(code, "a human merges")
    return MergeRefusal(
        f"agent merge refused with code {code}: {hint}", human_merge_helps=True
    )


def _await_required_checks(
    state: RunState,
    ops: Ops,
    pr: int,
    head: str,
    *,
    kind: str = "finalize-PR",
    on_no_checks: Callable[[str], None] | None = None,
) -> MergeRefusal | None:
    """Ждёт обязательные проверки PR'а; `None` — можно мержить.

    Предикат зелени — общий с `accept_pr` (`pr_checks.checks_state`), а не
    второй его вычислитель: расходиться этим путям незачем, а пустой
    rollup обязан читаться как `pending` в обоих (репо совсем без чеков
    упирается в потолок и уходит человеку — fail-closed).

    Ожидание пинуется на ту голову, с которой началось: оно вводит окно в
    минуты между решением «мержим» и самим мержем, и без пина в это окно
    поместился бы посторонний push. Уехавшая голова — отказ, а не мерж
    чужих байтов; `human_merge_helps=False` у всех трёх исходов: красные
    проверки и уехавшую голову человеческий мерж не лечит, а незавершённые
    лечит время и повторный вызов.

    Именованный пропуск (только `test` и только с `on_no_checks`): после
    `_NO_CHECKS_GRACE_POLLS` опросов подряд с пустым rollup один раз
    читается `.github/workflows` на голове; пусто — репо без CI, колбэк
    записывает причину, возврат `None`. Нечитаемое — не пропуск.
    """
    can_skip = (
        on_no_checks is not None
        and state.mode == "test"
        and rs.mode_refusal(state) is None
    )
    empty_polls = 0
    for _ in range(_CHECKS_POLL_LIMIT):
        facts = _pr_facts(state, ops, pr)
        actual = facts.get("headRefOid")
        if actual != head:
            return MergeRefusal(
                f"the head of {kind} #{pr} moved while waiting for the "
                f"checks: expected {head[:8]}, the PR has {str(actual)[:8]}. "
                "Agent merge not performed — repeat the call",
                human_merge_helps=False,
            )
        verdict = pr_checks.checks_state(facts)
        empty_polls = empty_polls + 1 if not facts.get("statusCheckRollup") else 0
        if can_skip and on_no_checks and empty_polls == _NO_CHECKS_GRACE_POLLS:
            workflows = ops.workflow_files(state.repo_slug, head)
            if pr_checks.no_checks(facts, workflows):
                reason = (
                    f"{pr_checks.NO_CHECKS_TEST}: {kind} #{pr} has no checks "
                    f"and there is no .github/workflows at {head[:8]}"
                )
                print(reason)
                on_no_checks(reason)
                return None
        if verdict == "green":
            return None
        if verdict == "red":
            return MergeRefusal(
                f"required checks of {kind} #{pr} are red "
                f"({pr_checks.failing_names(facts)}) — agent merge not "
                "performed; the author of the change fixes it, not a merge",
                human_merge_helps=False,
            )
        _SLEEP(_CHECKS_POLL_SECONDS)
    return MergeRefusal(
        f"required checks of {kind} #{pr} did not finish in "
        f"{int(_CHECKS_POLL_LIMIT * _CHECKS_POLL_SECONDS)} s — agent merge "
        "not performed; repeat the call when the checks arrive",
        human_merge_helps=False,
        retry=True,
    )


def _strip_envelope(meta: dict) -> dict:
    return {k: v for k, v in meta.items() if k not in _ENVELOPE_KEYS}


def _envelope_form_defect(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    op: dict,
    nodes: list[str],
    head: str,
) -> str | None:
    """Дифф finalize-коммита относительно родителя — ровно конверт?

    Ровно файлы узлов заявки; в каждом — только три поля конверта, и их
    значения — записанная подпись (`approval_pending → approved`,
    `merged_by`/`merged_at` из леджера); тело и остальной frontmatter —
    байт в байт. Это и есть пред-мержевая проверка формы, которой
    ADR-ECO-011 D5 заменяет ревью-вердикт; любое расхождение — строка
    причины, мерж не выполняется.
    """
    expected = {_rel(state, _filename(dag, node)) for node in nodes}
    touched = ops.commit_files(state.target_dir, head)
    if touched is None:
        return f"envelope commit {head[:12]} is unreadable"
    if set(touched) != expected:
        return (
            f"the envelope commit touches {sorted(touched)}, expected "
            f"exactly {sorted(expected)}"
        )
    for path in sorted(expected):
        before = ops.show_file(state.target_dir, f"{head}~1", path)
        after = ops.show_file(state.target_dir, head, path)
        if before is None or after is None:
            return f"{path}: the versions before/after the envelope are unreadable"
        meta_b, body_b = split_frontmatter(before)
        meta_a, body_a = split_frontmatter(after)
        if body_a != body_b:
            return f"{path}: the envelope touches the node body"
        if _strip_envelope(meta_a) != _strip_envelope(meta_b):
            return f"{path}: the envelope touches fields outside {list(_ENVELOPE_KEYS)}"
        if meta_b.get("status") != na.STATUS_APPROVAL_PENDING:
            return f"{path}: before the envelope the status is {meta_b.get('status')!r}"
        signed = (
            meta_a.get("status"),
            meta_a.get("approved_by"),
            meta_a.get("approved_at"),
        )
        if signed != (na.STATUS_APPROVED, op["merged_by"], op["merged_at"]):
            return f"{path}: envelope {signed} does not equal the request record"
    return None


def _finalize_body(state: RunState, op: dict, nodes: list[str]) -> str:
    return "\n".join(
        [
            f"Конверт подписи узлов бандла {state.ws_id} (§I12, фаза 3).",
            "",
            f"Узлы: {', '.join(nodes)}.",
            (
                "Изменено РОВНО три поля на узел: `status: approval_pending → "
                "approved`, `approved_by`, `approved_at`. Ни тела, ни пинов, ни "
                "`approved_content_hash`, ни `version` этот PR не касается."
            ),
            "",
            (
                f"Подпись взята у мержа candidate-PR #{op['candidate_pr']}: "
                f"`approved_by = {op['merged_by']}`, `approved_at = "
                f"{op['merged_at']}`. Этот PR подпись не создаёт, а лишь "
                "записывает уже состоявшуюся."
            ),
        ]
    )
