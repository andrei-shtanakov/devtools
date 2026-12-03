"""Конверт утверждения узла `review/v1` и история поколений (спека §9.1 (а), Q5, Q1).

Конверт `workstreams/<ws-id>/approvals/<node>.yaml` лежит вне путей
CODEOWNERS: его пишет агентский finalize. Он НЕ источник полномочий:
режим, продукт, узел и поколение устанавливаются через историю доставок
базовой ветки (заявки и записи остановки); конверт лишь обязан совпасть с
действующим событием. Отсутствующий или несовпадающий конверт — «не
одобрен», без fallback на frontmatter.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, fields

import yaml

from governance.act_request import NodeRequest, manifest_path

ENVELOPE_SCHEMA = "node-approval-envelope/v1"
STOP_SCHEMA = "node-approval-stop/v1"
POLICY_KEYS = ("repo", "branch", "activation_commit", "files_sha256")


class EnvelopeError(ValueError):
    """Конверт или запись остановки не читается → «не одобрен»."""


@dataclass(frozen=True)
class Envelope:
    """Идентичность одобрения узла (§9.1 п. 1) с единым пином политики."""

    node: str
    request_id: str
    generation: int
    manifest_path: str
    head_sha: str
    self_hash: str
    upstream_pins: Mapping[str, str]
    merge_commit: str
    review_id: str
    policy: Mapping[str, object]


@dataclass(frozen=True)
class StopRecord:
    """Явная остановка дальнейшего использования одобрения поколения."""

    node: str
    generation: int
    reason: str


@dataclass(frozen=True)
class DeliveredRequest:
    """Доставленный candidate: merge-коммит, одобренный head и его манифест."""

    merge_commit: str
    head_sha: str
    request: NodeRequest


@dataclass(frozen=True)
class DeliveredStop:
    """Доставленная запись остановки."""

    merge_commit: str
    stop: StopRecord


Event = DeliveredRequest | DeliveredStop
History = Sequence[Event]
"""События first-parent базы, старые первыми."""


def envelope_path(ws_id: str, node: str) -> str:
    """Путь конверта в репо продукта."""
    return f"workstreams/{ws_id}/approvals/{node}.yaml"


def stop_path(ws_id: str, node: str, generation: int) -> str:
    """Путь записи остановки."""
    return f"workstreams/{ws_id}/approvals/stops/{node}-g{generation}.yaml"


def _dump(schema: str, data: dict[str, object]) -> str:
    return yaml.safe_dump(
        {"schema": schema, **data}, sort_keys=False, allow_unicode=True
    )


def _load(text: str, schema: str) -> dict[str, object]:
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise EnvelopeError(f"not YAML: {exc}") from exc
    if not isinstance(data, dict) or data.pop("schema", None) != schema:
        raise EnvelopeError(f"schema is not {schema}")
    return data


def _keys(data: Iterable[object], expected: set[str], what: str) -> None:
    if set(data) != expected:
        # Ключи агентского YAML могут быть разных типов: сортируем их repr.
        got = sorted(map(repr, data))
        raise EnvelopeError(f"{what}: keys {got}, expected {sorted(expected)}")


def _str(data: Mapping[str, object], key: str) -> str:
    value = data[key]
    if type(value) is not str:
        raise EnvelopeError(f"field {key}: expected a string")
    return value


def _int(data: Mapping[str, object], key: str) -> int:
    value = data[key]
    if type(value) is not int:
        raise EnvelopeError(f"field {key}: expected an integer")
    return value


def _str_map(data: Mapping[str, object], key: str) -> dict[str, str]:
    value = data[key]
    if not isinstance(value, dict):
        raise EnvelopeError(f"field {key}: expected a mapping")
    if not all(type(k) is str and type(v) is str for k, v in value.items()):
        raise EnvelopeError(f"field {key}: expected a mapping of strings")
    return dict(value)


def _policy(data: Mapping[str, object]) -> dict[str, object]:
    value = data["policy"]
    if not isinstance(value, dict):
        raise EnvelopeError("field policy: expected a mapping")
    _keys(value, set(POLICY_KEYS), "policy")
    record: dict[str, object] = {k: _str(value, k) for k in POLICY_KEYS[:3]}
    record["files_sha256"] = _str_map(value, "files_sha256")
    return record


def render_envelope(env: Envelope) -> str:
    """YAML конверта."""
    data = asdict(env)
    data["upstream_pins"] = dict(env.upstream_pins)
    data["policy"] = dict(env.policy)
    return _dump(ENVELOPE_SCHEMA, data)


def parse_envelope(text: str) -> Envelope:
    """Разбор конверта; любое отклонение от формы — `EnvelopeError`."""
    data = _load(text, ENVELOPE_SCHEMA)
    _keys(data, {f.name for f in fields(Envelope)}, "envelope")
    return Envelope(
        node=_str(data, "node"),
        request_id=_str(data, "request_id"),
        generation=_int(data, "generation"),
        manifest_path=_str(data, "manifest_path"),
        head_sha=_str(data, "head_sha"),
        self_hash=_str(data, "self_hash"),
        upstream_pins=_str_map(data, "upstream_pins"),
        merge_commit=_str(data, "merge_commit"),
        review_id=_str(data, "review_id"),
        policy=_policy(data),
    )


def render_stop(rec: StopRecord) -> str:
    """YAML записи остановки."""
    return _dump(STOP_SCHEMA, asdict(rec))


def parse_stop(text: str) -> StopRecord:
    """Разбор записи остановки; любое отклонение — `EnvelopeError`."""
    data = _load(text, STOP_SCHEMA)
    _keys(data, {"node", "generation", "reason"}, "stop record")
    return StopRecord(
        node=_str(data, "node"),
        generation=_int(data, "generation"),
        reason=_str(data, "reason"),
    )


def _touches(event: Event, node: str) -> bool:
    if isinstance(event, DeliveredStop):
        return event.stop.node == node
    return node in event.request.nodes


def _generation(event: Event, node: str) -> int:
    if isinstance(event, DeliveredStop):
        return event.stop.generation
    return event.request.nodes[node].generation


@dataclass(frozen=True)
class Ignored:
    """Запись узла, не ставшая его событием (п. 9 заметок части A, вариант (Б))."""

    event: Event
    reason: str


@dataclass(frozen=True)
class NodeHistory:
    """Действующее состояние истории узла — единственное вычисление (решение
    владельца 01.11): `current` — действующее событие; `generation` — поколение
    последней принятой заявки (0 — не было); `top` — наибольшее поколение среди
    ВСЕХ записей узла, включая проигнорированные (`next_generation` его
    превышает: новый файл не совпадёт с лежащим); `ignored` — записи, не
    ставшие событием, с причиной."""

    current: Event | None
    generation: int
    top: int
    ignored: tuple[Ignored, ...]


def node_history(history: History, node: str) -> NodeHistory:
    """Один проход по записям узла, старые первыми. Заявка с поколением не больше
    действующего и остановка не действующего поколения игнорируются: не становятся
    событием и не сдвигают поколение — полномочий не дают и узел не запирают."""
    current: Event | None = None
    last = top = 0
    ignored: list[Ignored] = []
    for event in history:
        if not _touches(event, node):
            continue
        gen = _generation(event, node)
        top = max(top, gen)
        if isinstance(event, DeliveredStop) and (gen != last or last == 0):
            reason = f"node {node}: stop of generation {gen}, in effect {last}"
            ignored.append(Ignored(event, reason))
            continue
        if isinstance(event, DeliveredRequest) and gen <= last:
            reason = f"node {node}: generation {gen} is not above the previous {last}"
            ignored.append(Ignored(event, reason))
            continue
        if isinstance(event, DeliveredRequest):
            last = gen
        current = event
    return NodeHistory(current, last, top, tuple(ignored))


def current_event(history: History, node: str) -> Event | None:
    """Действующее событие узла — из `node_history`."""
    return node_history(history, node).current


def next_generation(history: History, node: str) -> int:
    """Поколение следующей заявки узла — из `node_history`."""
    return node_history(history, node).top + 1


def _expected(current: DeliveredRequest, node: str, review_id: str) -> Envelope:
    req = current.request
    return Envelope(
        node=node,
        request_id=req.request_id,
        generation=req.nodes[node].generation,
        manifest_path=manifest_path(req.ws_id, req.request_id),
        head_sha=current.head_sha,
        self_hash=req.nodes[node].content_hash,
        upstream_pins=dict(req.upstream_pins[node]),
        merge_commit=current.merge_commit,
        review_id=review_id,
        policy=req.policy.as_record(),
    )


def expected_envelope(current: DeliveredRequest, node: str, review_id: str) -> Envelope:
    """Конверт, который обязан лежать в базе для действующей заявки (finalize)."""
    return _expected(current, node, review_id)


def envelope_refusal(
    env: Envelope | None,
    history: History,
    node: str,
    node_self_hash: str,
    upstream_pins: Mapping[str, str],
    review_id: str,
) -> str | None:
    """Причина «не одобрен» либо `None` (§9.1 п. 0a, 1, 2; §8 остановка)."""
    current = current_event(history, node)
    if current is None:
        return f"node {node}: no delivered review/v1 request"
    if isinstance(current, DeliveredStop):
        gen = current.stop.generation
        return f"node {node}: approval of generation {gen} is stopped"
    if env is None:
        return f"node {node}: no envelope — not approved"
    expected = _expected(current, node, review_id)
    if env.node != node:
        return f"envelope of node {env.node} substituted for {node}"
    if env.generation != expected.generation or env.request_id != expected.request_id:
        return f"node {node}: envelope of another generation ({env.generation})"
    if env != expected:
        return f"node {node}: the envelope does not match the request manifest"
    if node_self_hash != expected.self_hash:
        return f"node {node}: the node bytes changed after approval"
    if dict(upstream_pins) != expected.upstream_pins:
        return f"node {node}: the upstream pins changed after approval"
    return None
