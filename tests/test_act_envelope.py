"""Конверт узла и история поколений (спека §9.1 (а), §8, приёмка №17, 23, 25, 31)."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest
import yaml

from governance.act_envelope import (
    DeliveredRequest,
    DeliveredStop,
    Envelope,
    EnvelopeError,
    StopRecord,
    current_event,
    envelope_path,
    envelope_refusal,
    next_generation,
    node_history,
    parse_envelope,
    parse_stop,
    render_envelope,
    render_stop,
    stop_path,
)
from governance.act_request import NodeEntry, NodeRequest, PolicyPin, manifest_path

PIN = PolicyPin("o/approval-policy", "main", "e" * 40, {})
PINS = {"charter": "a" * 40}


def _req(rid: str, gen: int, digest: str = "h" * 40) -> NodeRequest:
    return NodeRequest(
        rid,
        "ws-7",
        "o/p",
        {"req": NodeEntry("workstreams/ws-7/req.md", digest, gen)},
        {"req": dict(PINS)},
        PIN,
    )


OLD = DeliveredRequest("1" * 40, "a1" * 20, _req("approve-2-1-1", 1))
NEW = DeliveredRequest("2" * 40, "a2" * 20, _req("approve-2-1-2", 2))
STOP2 = DeliveredStop("3" * 40, StopRecord("req", 2, "переоткрыт человеком"))
AGAIN = DeliveredRequest("4" * 40, "a4" * 20, _req("approve-2-1-3", 3))


def _env(delivered: DeliveredRequest, review_id: str = "21") -> Envelope:
    req = delivered.request
    return Envelope(
        node="req",
        request_id=req.request_id,
        generation=req.nodes["req"].generation,
        manifest_path=manifest_path("ws-7", req.request_id),
        head_sha=delivered.head_sha,
        self_hash="h" * 40,
        upstream_pins=dict(PINS),
        merge_commit=delivered.merge_commit,
        review_id=review_id,
        policy=PIN.as_record(),
    )


def test_round_trips_and_paths() -> None:
    assert parse_envelope(render_envelope(_env(NEW))) == _env(NEW)
    assert parse_stop(render_stop(STOP2.stop)) == STOP2.stop
    assert envelope_path("ws-7", "req") == "workstreams/ws-7/approvals/req.yaml"
    assert stop_path("ws-7", "req", 2) == "workstreams/ws-7/approvals/stops/req-g2.yaml"


def test_current_event_is_last_delivered() -> None:
    assert current_event([OLD, NEW], "req") is NEW
    assert current_event([OLD, NEW, STOP2], "req") is STOP2
    assert current_event([OLD, NEW], "other") is None


def test_valid_envelope_accepted() -> None:
    assert envelope_refusal(_env(NEW), [OLD, NEW], "req", "h" * 40, PINS, "21") is None


def test_missing_envelope_not_approved_without_fallback() -> None:
    """Приёмка №23."""
    reason = envelope_refusal(None, [OLD, NEW], "req", "h" * 40, PINS, "21")
    assert reason and "no envelope" in reason


def test_previous_generation_same_bytes_refused() -> None:
    """Приёмка №31."""
    reason = envelope_refusal(_env(OLD), [OLD, NEW], "req", "h" * 40, PINS, "21")
    assert reason and "generation" in reason


def test_other_node_envelope_refused() -> None:
    """Приёмка №17."""
    other = dataclasses.replace(_env(NEW), node="design")
    reason = envelope_refusal(other, [OLD, NEW], "req", "h" * 40, PINS, "21")
    assert reason and "substituted" in reason


def test_reopen_with_unchanged_content_stops_approval() -> None:
    """Приёмка №25: остановка — явное действие; прежний конверт не действует."""
    reason = envelope_refusal(_env(NEW), [OLD, NEW, STOP2], "req", "h" * 40, PINS, "21")
    assert reason and "stopped" in reason


def test_new_generation_after_stop_approved() -> None:
    history = [OLD, NEW, STOP2, AGAIN]
    assert envelope_refusal(_env(AGAIN), history, "req", "h" * 40, PINS, "21") is None
    assert next_generation(history, "req") == 4


def test_non_monotonic_request_ignored() -> None:
    """П. 9 заметок части A, вариант (Б) (решение владельца 01.11): заявка с поколением не
    больше действующего — не событие узла; действующее событие и поколение прежние."""
    stale = DeliveredRequest("5" * 40, "a5" * 20, _req("approve-2-1-4", 2))
    state = node_history([OLD, NEW, stale], "req")
    assert state.current is NEW and state.generation == 2
    assert len(state.ignored) == 1
    assert (
        state.ignored[0].reason == "node req: generation 2 is not above the previous 2"
    )
    assert (
        envelope_refusal(_env(NEW), [OLD, NEW, stale], "req", "h" * 40, PINS, "21")
        is None
    )


def test_envelope_with_other_policy_pin_refused() -> None:
    swapped = dataclasses.replace(_env(NEW), policy={**PIN.as_record(), "branch": "x"})
    assert envelope_refusal(swapped, [OLD, NEW], "req", "h" * 40, PINS, "21")


def test_node_bytes_changed_refused() -> None:
    assert envelope_refusal(_env(NEW), [OLD, NEW], "req", "z" * 40, PINS, "21")


def _env_doc() -> dict[str, Any]:
    return yaml.safe_load(render_envelope(_env(NEW)))


def _stop_doc() -> dict[str, Any]:
    return yaml.safe_load(render_stop(STOP2.stop))


def _mut(doc: dict[str, Any], **changes: Any) -> str:
    out = {**doc, **changes}
    return yaml.safe_dump({k: v for k, v in out.items() if v is not _GONE})


_GONE = object()
BAD_SCALARS = [2.0, True, "2", None, [2]]


def _env_cases() -> list[str]:
    doc = _env_doc()
    cases = [
        _mut(doc, schema="other/v1"),
        _mut(doc, schema=_GONE),
        _mut(doc, extra="x"),
        "node: [unclosed",
        "- a\n- b\n",
        "",
        _mut(doc, upstream_pins={"charter": 1}),
        _mut(doc, upstream_pins=["charter"]),
        _mut(doc, policy="x"),
        _mut(doc, policy={**doc["policy"], "extra": "x"}),
        _mut(doc, policy={**doc["policy"], "branch": 1}),
        _mut(doc, policy={**doc["policy"], "files_sha256": {"a": 1}}),
    ]
    cases += [_mut(doc, generation=v) for v in BAD_SCALARS]
    cases += [_mut(doc, node=1), _mut(doc, review_id=21)]
    cases += [_mut(doc, **{k: _GONE}) for k in doc if k != "schema"]
    return cases


def _stop_cases() -> list[str]:
    doc = _stop_doc()
    cases = [
        _mut(doc, schema="other/v1"),
        _mut(doc, schema=_GONE),
        _mut(doc, extra="x"),
        "node: [unclosed",
        "",
        _mut(doc, reason=5),
        _mut(doc, node=["req"]),
    ]
    cases += [_mut(doc, generation=v) for v in BAD_SCALARS]
    cases += [_mut(doc, **{k: _GONE}) for k in doc if k != "schema"]
    return cases


@pytest.mark.parametrize("text", _env_cases())
def test_parse_envelope_rejects_malformed(text: str) -> None:
    with pytest.raises(EnvelopeError):
        parse_envelope(text)


@pytest.mark.parametrize("text", _stop_cases())
def test_parse_stop_rejects_malformed(text: str) -> None:
    with pytest.raises(EnvelopeError):
        parse_stop(text)


@pytest.mark.parametrize(
    "text",
    [
        render_envelope(_env(NEW)) + "1: x\n",
        render_envelope(_env(NEW)).replace("policy:\n", "policy:\n  1: x\n"),
        render_stop(STOP2.stop) + "1: x\n",
    ],
    ids=["envelope", "policy", "stop"],
)
def test_mixed_type_keys_are_envelope_error(text: str) -> None:
    """Ключи разных типов (агентский YAML) — `EnvelopeError`, не `TypeError`."""
    parse = parse_stop if "node-approval-stop" in text else parse_envelope
    with pytest.raises(EnvelopeError):
        parse(text)


def test_no_delivered_request_not_approved() -> None:
    """Узел без доставленной заявки review/v1 — «не одобрен»."""
    for history in ([], [OLD]):
        reason = envelope_refusal(_env(NEW), history, "design", "h" * 40, PINS, "21")
        assert reason and "no delivered review/v1 request" in reason


def test_stop_of_other_generation_is_noop() -> None:
    """П. 9 (Б): остановка не действующего поколения отнимать нечего — игнорируется."""
    stale = DeliveredStop("3" * 40, StopRecord("req", 1, "не то поколение"))
    state = node_history([OLD, NEW, stale], "req")
    assert state.current is NEW
    assert len(state.ignored) == 1
    assert state.ignored[0].reason == "node req: stop of generation 1, in effect 2"
    assert (
        envelope_refusal(_env(NEW), [OLD, NEW, stale], "req", "h" * 40, PINS, "21")
        is None
    )


def test_stop_before_any_request_ignored() -> None:
    """П. 9 (Б): остановка узла без принятой заявки — не событие; узел остаётся без
    события (старый путь), следующее поколение — выше записи."""
    stray = DeliveredStop("3" * 40, StopRecord("req", 1, "чужая запись"))
    state = node_history([stray], "req")
    assert state.current is None and state.generation == 0
    assert len(state.ignored) == 1
    assert state.ignored[0].reason == "node req: stop of generation 1, in effect 0"
    assert next_generation([stray], "req") == 2


def test_ignored_request_then_next_generation_is_current() -> None:
    """П. 9 (Б): после проигнорированной записи заявка `g+1` — действующее событие."""
    stale = DeliveredRequest("5" * 40, "a5" * 20, _req("approve-2-1-4", 2))
    history = [OLD, NEW, stale, AGAIN]
    assert node_history(history, "req").current is AGAIN
    assert envelope_refusal(_env(AGAIN), history, "req", "h" * 40, PINS, "21") is None
    assert next_generation(history, "req") == 4


STRAY_STOP = DeliveredStop("6" * 40, StopRecord("req", 9, "чужое поколение"))
STALE_REQ = DeliveredRequest("5" * 40, "a5" * 20, _req("approve-2-1-4", 1))


@pytest.mark.parametrize(
    "history",
    [
        [],
        [OLD],
        [OLD, NEW],
        [OLD, NEW, STOP2],
        [OLD, NEW, STOP2, AGAIN],
        [STRAY_STOP],
        [OLD, STRAY_STOP],
        [OLD, NEW, STALE_REQ],
        [OLD, NEW, STOP2, STALE_REQ, AGAIN],
        [OLD, NEW, STOP2, STOP2],
    ],
    ids=[
        "empty",
        "one",
        "two",
        "stopped",
        "after_stop",
        "stray_stop",
        "stop_other_gen",
        "stale_request",
        "stale_then_next",
        "double_stop",
    ],
)
def test_history_consumers_agree(history: list) -> None:
    """Решение владельца 01.11: одно вычисление состояния — `current_event`,
    `next_generation` и `envelope_refusal` выводятся из `node_history`, второго правила
    пропуска нет."""
    state = node_history(history, "req")
    assert current_event(history, "req") is state.current
    assert next_generation(history, "req") == state.top + 1
    reason = envelope_refusal(_env(NEW), history, "req", "h" * 40, PINS, "21")
    if state.current is None:
        assert reason == "node req: no delivered review/v1 request"
    elif isinstance(state.current, DeliveredStop):
        gen = state.current.stop.generation
        assert reason == f"node req: approval of generation {gen} is stopped"
    else:
        assert (reason is None) is (state.current is NEW)


def test_stop_generation_zero_before_request_ignored() -> None:
    """П. 9 (Б): остановка «поколения 0» без принятой заявки — тоже не событие:
    действующего поколения нет, отнимать нечего (узел не запирается)."""
    zero = DeliveredStop("3" * 40, StopRecord("req", 0, "нулевое поколение"))
    state = node_history([zero], "req")
    assert state.current is None and len(state.ignored) == 1
    assert state.ignored[0].reason == "node req: stop of generation 0, in effect 0"
    assert node_history([zero, OLD], "req").current is OLD
