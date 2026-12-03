"""Английский режим интервью заказчика `dfl` (#769, срез 2, группа interview).

Модули: `lite/structure.py`, `lite/interview_view.py`,
`lite/interview_remote.py`, `lite/interview_state.py`, `lite/brief_v13.py`,
`lite/gate_repair.py`, `lite/gate_repair_v13.py`.

Русский режим: тексты и id вопросов на фикстурах существующих тестов — байт в
байт как до среза (`GOLDEN`, снято с кода до правки). Английский режим: в
текстах `dfl` и промптах агентам нет кириллицы, кроме названных источников:

- слова словаря vendored discovery gate
  (`governance.discovery_contract.gate_check.TRANSLATION_CATEGORIES`) — это
  значения брифа, которые гейт сверяет;
- метка `interview_remote.HUMAN_PLACEHOLDER` — её называет скил;
- строки находок гейта (вход из `governance/`, в вывод не попадают).

Слова ответа и основы слов действуют в обоих режимах: русские фикстуры дают
прежний результат, английские — тот же, что их русские пары.
"""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import json
import re
import string
import subprocess
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml

from governance import interview as iv
from governance.discovery_contract import gate_check
from lite import brief_v13 as bv
from lite import gate_labels, i18n, pending
from lite import gate_repair as gr
from lite import gate_repair_v13 as gv
from lite import interview_remote as ir
from lite import interview_state as ist
from lite import interview_view as iview
from lite import structure as st
from lite.i18n_en_interview import EN_INTERVIEW
from lite.interview_state import Entry, SessionView
from tests import test_lite_gate_repair as gt
from tests import test_lite_interview_remote as rt
from tests.personal_en import cyrillic

TESTS = Path(__file__).parent
#: кириллица, допустимая в английском режиме: словарь гейта и метка скила
GATE_WORDS = tuple(sorted(gate_check.TRANSLATION_CATEGORIES, key=len, reverse=True))
ALLOWED = (ir.HUMAN_PLACEHOLDER, *GATE_WORDS)
PROMPT_NAMES = ("structure", "structure_v13", "correct", "criterion", "traces")


@pytest.fixture(autouse=True)
def _clean():
    i18n.set_language("ru")
    i18n.reset_misses()
    yield
    missed = i18n.misses()
    i18n.set_language("ru")
    i18n.reset_misses()
    assert missed == frozenset()


# --- английские фикстуры: те же сессии, что в русских тестах ---

EN_TEXTS = {
    "цель": "goal",
    "Цель": "Goal",
    "аналитики": "analysts",
    "Аналитик": "Analyst",
    "Запуск": "Launch",
    "одна команда": "one command",
    "запуск одной командой": "launch with one command",
    "Ответ быстро, за секунды": "Fast answer, within seconds",
    "чтобы не ждать": "no waiting",
    "мобилка не нужна": "no mobile app needed",
    "Без мобильного клиента": "No mobile client",
    "CLI-команда": "CLI command",
    "ядро без сети": "core without network",
    "быстро": "fast",
    "в целом реализуемо": "feasible overall",
    "только Claude Agent SDK": "Claude Agent SDK only",
    "CLI-команда запуска": "CLI launch command",
    "формат tasks.md": "tasks.md format",
    gt.FUNCS_TEXT: "run the spec with one command, no manual steps",
    gt.NFR_TEXT: "so that it is seamless",
    gt.FR1["body"]: "Run the spec with one command",
    gt.NFR1["body"]: "Seamless work",
}
EN_UPSTREAM = """---
schema: discovery-brief
---

## Functional Requirements

- **FR-01** Model per task in the configuration
  traces: [G-01]
  **Priority**: Must
  **Acceptance**: the user chooses
- **FR-03** Repeat all spec-runner features
  traces: [J-01]
  **Priority**: Must
  **Acceptance**: as in spec-runner
"""
EN_FR_HYP = "The spec runs from launch to report with one command, no manual steps"
EN_NFR_HYP = "Moving between steps needs no repeated input, no longer than q-1"
EN_Q_ITEM = {
    "prefix": "Q",
    "body": "What pause between steps is acceptable?",
    "ref": "q-1",
    "owner_role": "analyst",
}


def _en(value: Any) -> Any:
    """Русские тексты фикстуры → английские (id, ключи и слова гейта — как
    есть)."""
    if isinstance(value, str):
        return EN_TEXTS.get(value, value)
    if isinstance(value, list):
        return [_en(v) for v in value]
    if isinstance(value, dict):
        return {k: _en(v) for k, v in value.items()}
    if isinstance(value, (Entry, SessionView)):
        fields = dataclasses.fields(value)
        return dataclasses.replace(
            value, **{f.name: _en(getattr(value, f.name)) for f in fields}
        )
    return value


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=1)


def _left(value: Any) -> list[str]:
    """Строки с кириллицей, кроме названных источников."""
    text = value if isinstance(value, str) else _dump(value)
    return cyrillic(text, ALLOWED)


def _empty_view() -> SessionView:
    return SessionView(
        frame="engineer",
        required={"systems": "S"},
        optional={},
        entries=[],
        declared=[],
        holders={},
        answers={},
        answered_keys=[],
        readiness="incomplete",
    )


def test_english_fixtures_have_no_cyrillic() -> None:
    views = (rt._customer_view(), rt._engineer_view(), rt._v13_view(), gt._view())
    for view in (*views, gt._crit_view()):
        assert _left(dataclasses.asdict(_en(view))) == []
    assert _left(_en(gt._v13_answers())) == []


# --- русский режим: тексты и id вопросов не изменились ---

#: sha256 (16 знаков) текстов `_outputs()` на коде до среза (коммит 1a8c79de)
GOLDEN = {
    "prompt.customer": "b2c896e30447072a",
    "prompt.covered": "af33b962ad8d8c98",
    "prompt.engineer": "4af18ad2ab7a7d1c",
    "prompt.retry": "bd42cdf25496ced2",
    "prompt.correct": "12ce307735a67f97",
    "prompt.correct.empty": "832d7e5d364ac761",
    "prompt.criterion": "5dda109f7943a5c0",
    "prompt.criterion.redo": "243adacb55073404",
    "prompt.traces": "b26cfa3a85a20325",
    "prompt.traces.empty": "b6ea5ac512159f3b",
    "remote.question": "bdb16307c8c42754",
    "remote.topup": "ab51f819884c2a79",
    "remote.repair": "555975f274211bf4",
    "remote.v13": "f739c40b291a1163",
    "view.customer": "42dfe3c93a286690",
    "view.engineer": "27e714f7940989db",
    "view.unavailable": "dca3152675c51398",
}
#: id вопросов без терминала на тех же фикстурах до среза (sha256 текста)
GOLDEN_IDS = [
    "interview-question:customer.jobs.01:0a235669",
    "interview-topup:topic:jobs:44c48611",
    "interview-topup:topic:functions:5171d7ab",
    "interview-repair:criterion:NFR-01:66fee932",
    "interview-repair:traces:IF-01,AP-01:59b34989",
    "interview-repair:verdict:FR-03:7b3781e8",
    "interview-repair:verdict:FR-01:cea7ca8e",
    "interview-repair:category:NFR-01:5a6b2256",
    "interview-repair:nfr:perf:1cb040ef",
    "interview-repair:nfr:cost:955fd091",
    "interview-repair:owner:process:619dcf88",
    "interview-repair:owner:data:ce51852a",
    "interview-repair:owner:quality:e2515c4b",
    "interview-repair:owner:operations:c977e35a",
    "interview-repair:table:не делать:55b5a9fe",
    "interview-repair:table:стоить:a9dac752",
    "interview-repair:table:доказывать:f48b6dc1",
    "interview-repair:assumptions:51cd3cf2",
]


def _digest(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _remote_pass(
    reply: iv.DiscoveryReply, view: SessionView, upstream: str, **lang: str
) -> list[dict[str, Any]]:
    """Все вопросы прохода без терминала: запись вопроса и данные скила."""
    marks: dict[str, list[str]] = {"skipped": [], "done": []}
    out = []
    while got := ir.next_question(
        reply, view, marks, incomplete=True, upstream=upstream, **lang
    ):
        out.append({"question": pending.as_dict(got[0]), "data": got[1]})
        marks["done"].append(got[0].key)
    return out


def _outputs(en: bool = False) -> dict[str, Any]:
    """Тексты модулей группы на фикстурах существующих тестов: промпты
    агентам, вопросы без терминала (с id), просмотр интервью. `en` —
    английские фикстуры и `lang="en"`; иначе вызовы без `lang`, как до среза."""
    lang = {"lang": "en"} if en else {}
    args = ("en",) if en else ()
    fix = _en if en else (lambda value: value)
    customer, engineer = fix(rt._customer_view()), fix(rt._engineer_view())
    v13 = fix(rt._v13_view())
    upstream = EN_UPSTREAM if en else rt.UPSTREAM
    covered = st.Question("customer.goals.02", "goals", fix("Что ещё важно?"))
    free = st.Question(
        "engineer.feasibility_review.01", "feasibility_review", fix("Риски?")
    )
    jobs = st.Question("customer.jobs.01", "jobs", fix("Какие задачи решают?"))
    nfr = v13.entry_record("NFR-01")
    fr = {
        "id": "FR-01",
        "body": fix("Запуск"),
        "Priority": "Must",
        "Preference": fix("просто"),
    }
    action = rt._question_reply().envelope["next_action"]
    reply = iv.DiscoveryReply(20, {"next_action": fix(action)}, "")
    question = ir.next_question(
        reply, customer, rt.EMPTY, incomplete=False, upstream="", **lang
    )
    assert question is not None
    said, words, fix_text = fix("сказано"), fix("иначе"), fix("поправка")
    return {
        "prompt.customer": st.build_prompt(jobs, fix("ответ"), customer, *args),
        "prompt.covered": st.build_prompt(covered, fix("ответ"), v13, *args),
        "prompt.engineer": st.build_prompt(free, fix("ответ"), engineer, *args),
        "prompt.retry": st.retry_note(fix("пункт 1 не объект"), *args),
        "prompt.correct": iview._prompt(fix_text, customer, *args),
        "prompt.correct.empty": iview._prompt(fix_text, _empty_view(), *args),
        "prompt.criterion": gr._criterion_prompt(nfr, v13, said, None, *args),
        "prompt.criterion.redo": gr._criterion_prompt(fr, v13, said, words, *args),
        "prompt.traces": gr._traces_prompt(
            engineer.entries[1:3], engineer.entries[:1], *args
        ),
        "prompt.traces.empty": gr._traces_prompt(engineer.entries[1:3], [], *args),
        "remote.question": {
            "question": pending.as_dict(question[0]),
            "data": question[1],
        },
        "remote.topup": _remote_pass(rt._status(10), customer, "", **lang),
        "remote.repair": _remote_pass(
            rt._status(10, rt.FINDINGS), engineer, upstream, **lang
        ),
        "remote.v13": _remote_pass(rt._status(11, rt.V13_LIVE), v13, "", **lang),
        "view.customer": iview.render_view(customer, jobs),
        "view.engineer": iview.render_view(engineer, None),
        "view.unavailable": iview.render_view(v13, None, fix("сбой")),
    }


EN_TEXTS.update(
    {
        "Что ещё важно?": "What else matters?",
        "Риски?": "Risks?",
        "Какие задачи решают?": "Which jobs do they solve?",
        "Какие задачи решают пользователи?": "Which jobs do the users solve?",
        "просто": "simple",
        "ответ": "answer",
        "сказано": "said",
        "иначе": "otherwise",
        "поправка": "correction",
        "сбой": "failure",
        "пункт 1 не объект": "item 1 is not an object",
    }
)


def _question_ids(outputs: dict[str, Any]) -> list[str]:
    ids = [outputs["remote.question"]["question"]["id"]]
    for name in ("remote.topup", "remote.repair", "remote.v13"):
        ids += [item["question"]["id"] for item in outputs[name]]
    return ids


def test_russian_texts_are_byte_identical() -> None:
    got = {name: _digest(value) for name, value in _outputs().items()}
    assert got == GOLDEN


def test_russian_question_ids_are_byte_identical() -> None:
    assert _question_ids(_outputs()) == GOLDEN_IDS


def test_explicit_ru_equals_default() -> None:
    """`lang="ru"` — то же, что без параметра, и не зависит от языка вызова:
    промпт агенту берёт язык из аргумента, а не из глобального состояния."""
    view = rt._v13_view()
    q = st.Question("customer.jobs.01", "jobs", "Какие задачи решают?")
    default = st.build_prompt(q, "ответ", view)
    assert st.build_prompt(q, "ответ", view, "ru") == default
    with i18n.language("en"):
        assert st.build_prompt(q, "ответ", view) == default
        assert st.retry_note("x") == st.retry_note("x", "ru")
        assert iview._prompt("поправка", view) == iview._prompt("поправка", view, "ru")
    with i18n.language("ru"):
        asked = st.Question("customer.jobs.01", "jobs", "Which jobs do they solve?")
        english = st.build_prompt(asked, "answer", _en(view), "en")
    assert _left(english) == []


# --- английский режим: тексты и промпты ---


def test_english_texts_have_no_cyrillic() -> None:
    with i18n.language("en"):
        outputs = _outputs(en=True)
    for name, value in outputs.items():
        assert _left(value) == [], name
    assert set(outputs) == set(GOLDEN)


def test_english_question_ids_are_stable_and_differ_from_russian() -> None:
    with i18n.language("en"):
        first, second = (
            _question_ids(_outputs(en=True)),
            _question_ids(_outputs(en=True)),
        )
    assert first == second
    keys = [qid.rsplit(":", 1)[0] for qid in first]
    assert keys == [qid.rsplit(":", 1)[0] for qid in GOLDEN_IDS]
    assert not set(first) & set(GOLDEN_IDS)


def test_english_prompt_keeps_gate_vocabulary_and_marker() -> None:
    """Английский промпт называет значения `category` словами гейта (с
    меткой в скобках) и ту же метку слов человека, что знает скил."""
    with i18n.language("en"):
        found = ir.next_question(
            rt._status(11, rt.V13_LIVE),
            _en(rt._v13_view()),
            {"skipped": [], "done": ["category:NFR-01"]},
            incomplete=True,
            upstream="",
            lang="en",
        )
    assert found is not None
    prompt = found[1]["prompt"]
    assert ir.HUMAN_PLACEHOLDER in prompt
    for word in gate_check.TRANSLATION_CATEGORIES:
        assert f"{word} ({gate_labels.CATEGORY_LABELS_EN[word]})" in prompt
    for domain in gate_check.OWNER_DOMAINS:
        assert domain in prompt


def _names(template: str) -> set[str]:
    return {n for _, n, _, _ in string.Formatter().parse(template) if n is not None}


@pytest.mark.parametrize("name", PROMPT_NAMES)
def test_prompt_templates_pair(name: str) -> None:
    """У русского и английского шаблона одни плейсхолдеры и один образец
    JSON; в английском нет кириллицы."""
    ru, en = st.prompt_template(name, "ru"), st.prompt_template(name, "en")
    assert _names(ru) == _names(en)
    assert cyrillic(en) == []
    ru_tail = ru.split("Верни только JSON, без пояснений:\n")[1:]
    en_tail = en.split("Return only JSON, with no explanations:\n")[1:]
    assert ru_tail == en_tail
    assert (name == "structure_v13") == (not ru_tail)


def test_prompt_asks_same_json_shape() -> None:
    """Схема ответа (имена полей, id, категории) — общая для двух языков."""
    q = st.Question("customer.jobs.01", "jobs", "q")
    for view, schema in ((rt._v13_view(), st._V13_SCHEMA), (gt._view(), st._SCHEMA)):
        assert cyrillic(schema, GATE_WORDS) == []
        for lang in ("ru", "en"):
            assert st.build_prompt(q, "a", view, lang).endswith(schema)
    assert f'"category": "{gate_check.REQUIRED_CATEGORIES[0]}"' in st._V13_SCHEMA


def test_prompt_texts_pair() -> None:
    """Вставки кода в промпты: одни ключи и плейсхолдеры на двух языках."""
    for texts in (st._PROMPT_TEXTS, gr._PROMPT_TEXTS):
        assert texts["ru"].keys() == texts["en"].keys()
        for key, ru in texts["ru"].items():
            assert _names(ru) == _names(texts["en"][key]), key
            assert cyrillic(texts["en"][key]) == []
    for pair in (iview._NO_ENTRIES, iview._RETRY_NOTES):
        assert _names(pair["ru"]) == _names(pair["en"]) and not cyrillic(pair["en"])
    assert st.top_up_question("jobs", "en") == "Tell about the topic “user jobs”."
    assert st.top_up_question("jobs") == "Расскажите про тему «задачи пользователей»."


def test_traces_text_is_traces_intro_without_proposal() -> None:
    """`TRACES_TEXT` записан литералом (ключ каталога), а не выражением."""
    head = gr.TRACES_INTRO.removesuffix(" предлагаю связи:")
    assert ir.TRACES_TEXT == head + " без связей: {bodies}"
    assert ir.NUMERIC_ANSWER == ir.CONTENT_ANSWER + ir.NUMERIC_TAIL


# --- раскладка ответа: `structure_answer` ---

EN_FR = {
    "prefix": "FR",
    "body": "Export operations to CSV",
    "traces": ["G-01"],
    "priority": "Must",
    "acceptance": "The file opens in Excel",
}


def test_structure_answer_english_retry_and_gaps() -> None:
    view = _en(rt._customer_view())
    q = st.Question("customer.functions.01", "functions", "What does it do?")
    goals = st.Question("customer.goals.02", "goals", "What else matters?")
    agent = gt._agent("no json here", {"items": [{"prefix": "G", "body": "A goal"}]})
    with i18n.language("en"):
        got = st.structure_answer(goals, "goal", view, agent, may_ask=True, lang="en")
    assert isinstance(got, st.Ready)
    first, retry = agent.prompts
    assert _left(first) == [] and _left(retry) == []
    assert "Your previous answer was rejected: the answer has no JSON object" in retry
    agent = gt._agent({"items": [{**EN_FR, "traces": [], "priority": None}]})
    with i18n.language("en"):
        got = st.structure_answer(q, "export", view, agent, may_ask=True, lang="en")
    assert isinstance(got, st.Ask)
    assert got.question.splitlines() == [
        "Which goal or job does “Export operations to CSV” serve?",
        (
            "How important is “Export operations to CSV”: must have, nice to have, "
            "can wait or not doing?"
        ),
    ]
    agent = gt._agent({"items": [{"prefix": "G", "body": "A goal"}], "ask": None})
    with i18n.language("en"):
        got = st.structure_answer(q, "goal", view, agent, may_ask=True, lang="en")
    assert isinstance(got, st.Ask)
    assert got.question == (
        "The answer did not make clear: functions. What does it do?"
    )


def test_structure_answer_failed_keeps_sentinel() -> None:
    """`Failed.message` при плохой форме — русский шаблон-признак (с ним
    сверяется `interview_chat`); человеку его переводит `failed_message`."""
    view = _en(rt._customer_view())
    q = st.Question("customer.functions.01", "functions", "What does it do?")

    def down(_prompt: str) -> str:
        raise st.AgentUnavailable("no network")

    with i18n.language("en"):
        bad = st.structure_answer(
            q, "x", view, gt._agent("-", "-"), may_ask=True, lang="en"
        )
        gone = st.structure_answer(q, "x", view, down, may_ask=True, lang="en")
        assert isinstance(bad, st.Failed) and isinstance(gone, st.Failed)
        assert bad.message == st.FAILED_TEXT
        assert st.failed_message(bad) == "could not parse the answer — please rephrase"
        assert st.failed_message(gone) == "the agent is unavailable: no network"
    assert st.failed_message(bad) == st.FAILED_TEXT


FORM_CASES = [
    ("no json", "the answer has no JSON object"),
    ({"items": 1}, 'the field "items" must be a list'),
    ({"items": [], "ask": 1}, 'the field "ask" must be a string or null'),
    ({"items": [1]}, "item 1 is not an object"),
    ({"items": [{"prefix": "FR"}]}, 'item 1: a non-empty string field "body"'),
    (
        {"items": [{"prefix": "ZZ", "body": "b"}]},
        "item 1: the prefix ZZ is not allowed (allowed: G, J, FR, M, Q)",
    ),
    (
        {"items": [{**EN_FR, "priority": "Maybe"}]},
        "item 1: priority “Maybe” is not one of Must, Should, Could, Won't",
    ),
    (
        {"items": [{**EN_FR, "traces": ["G-09"]}]},
        "item 1: traces → G-09, there is no such item",
    ),
    (
        {"items": [{**EN_FR, "id": "FR-09"}]},
        "item 1: id “FR-09” is not among the recorded items",
    ),
    (
        {"items": [{"prefix": "Q", "body": "b"}]},
        "item 1: owner_role of a Q is one of analyst, engineer",
    ),
    (
        {"items": [EN_FR], "translations": [{"words": "", "category": "x"}]},
        "table row 1: words — the person's words verbatim, not empty",
    ),
    (
        {"items": [{"prefix": "FR", "body": "b", "traces": ["G-01"]}]},
        "item 1: FR has no criterion — write the acceptance/target hypothesis",
    ),
]


@pytest.mark.parametrize(("raw", "message"), FORM_CASES)
def test_form_errors_in_english(raw: Any, message: str) -> None:
    text = raw if isinstance(raw, str) else json.dumps(raw)
    with i18n.language("en"), pytest.raises(st.FormError) as failure:
        st.checked_items(text, _en(rt._customer_view()))
    assert message in str(failure.value)
    assert _left(str(failure.value)) == []


def test_claude_agent_failure_reason_in_english(monkeypatch) -> None:
    def run(*_args: Any, **_kwargs: Any) -> subprocess.CompletedProcess:
        return subprocess.CompletedProcess([], 2, "", "")

    monkeypatch.setattr(st.subprocess, "run", run)
    monkeypatch.setattr(st.run_progress, "thinking", lambda call, line: call())
    with i18n.language("en"), pytest.raises(st.AgentUnavailable, match="code 2"):
        st.claude_agent("m")("prompt")


# --- просмотр и поправка: `interview_view` ---


def _fr_view() -> SessionView:
    """Сессия с целью и функцией без приоритета (английские слова)."""
    fr = {"id": "FR-01", "body": "Export", "traces": ["G-01"], "Acceptance": "opens"}
    return SessionView(
        frame="customer",
        required={"goals": "G", "functions": "FR"},
        optional={},
        entries=[
            Entry("G-01", "Goal", {}),
            Entry("FR-01", "Export", {"traces": ["G-01"], "Acceptance": "opens"}),
        ],
        declared=[],
        holders={"G-01": "customer.goals.01", "FR-01": "customer.functions.01"},
        answers={
            "customer.goals.01": {
                "text": "goal",
                "entries": [{"id": "G-01", "body": "Goal"}],
            },
            "customer.functions.01": {"text": "export", "entries": [fr]},
        },
        answered_keys=["goals", "functions"],
        readiness="incomplete",
        findings=[
            "required topic 'jobs' is not covered",
            "FR-01 has no trace to an existing G/J entry",
            "Q-01 is a blocking open question",
        ],
        asked={
            "customer.goals.01": "goals",
            "customer.functions.01": "functions",
        },
    )


def test_render_view_in_english() -> None:
    view = _fr_view()
    q = st.Question("customer.functions.02", "functions", "Anything else?")
    with i18n.language("en"):
        shown = iview.render_view(view, q)
        ended = iview.render_view(view, None)
        failed = iview.render_view(view, None, "timeout")
    assert shown.splitlines() == [
        "Question 3 (functions): Anything else?",
        "",
        "[x] goals",
        "    G-01 Goal",
        "[x] functions",
        "    FR-01 Export — criterion: opens; → G-01",
        "",
        "Blocks readiness:",
        "  - topic not covered: user jobs",
        "  - “Export” is linked to neither a goal nor a job",
        "  - an open question blocks: “Q-01”",
    ]
    assert ended.startswith("no more questions\n")
    assert failed.startswith("the current question was not received (timeout)\n")


def _correct(text: str, agent: Any, sent: list, code: int = 10) -> str | st.Ask:
    def send(qid: str, payload: str) -> iv.DiscoveryReply:
        sent.append((qid, yaml.safe_load(payload)))
        return iv.DiscoveryReply(code, {"operation": {}}, "")

    state = type("State", (), {"interview": {"session_id": "s"}})()
    return iview.correct(
        state, text, agent=agent, load=lambda _s: _fr_view(), send=send, lang="en"
    )


def test_correct_in_english() -> None:
    sent: list = []
    item = {"id": "FR-01", "prefix": "FR", "body": "Export to CSV", "priority": "Must"}
    agent = gt._agent({"items": [{"prefix": "FR", "body": "x"}]}, {"items": [item]})
    with i18n.language("en"):
        result = _correct("make it CSV and a must", agent, sent)
    assert result == ("FR-01: «Export» → «Export to CSV»\nFR-01 Priority: «» → «Must»")
    first, retry = agent.prompts
    assert _left(first) == [] and "The person's correction:" in first
    assert retry.endswith(
        "Your previous answer was rejected: item 1: no id. Return the corrected JSON."
    )
    assert [qid for qid, _doc in sent] == ["customer.functions.01"]


def test_correct_refusals_in_english() -> None:
    def down(_prompt: str) -> str:
        raise st.AgentUnavailable("no network")

    same = {"id": "FR-01", "prefix": "FR", "body": "Export"}
    link = {"id": "FR-01", "prefix": "FR", "body": "Export to CSV", "traces": ["G-01"]}
    cases = [
        (down, 10, "the agent is unavailable: no network"),
        (gt._agent({"items": []}, {"items": []}), 10, "did not understand what to fix"),
        (gt._agent({"items": [same]}), 10, "did not understand what to fix"),
        (
            gt._agent({"items": [link]}),
            1,
            "discovery did not accept the correction (no reason given)",
        ),
    ]
    for agent, code, message in cases:
        with i18n.language("en"), pytest.raises(iview.CorrectError) as failure:
            _correct("fix", agent, [], code)
        assert message in str(failure.value)
        assert _left(str(failure.value)) == []
    with i18n.language("en"):
        hint = _correct("fix", gt._agent({"items": [link]}), [])
    assert isinstance(hint, str)
    assert hint.splitlines()[1] == (
        "FR-01 still lacks: How important is “Export to CSV”: must have, nice to "
        "have, can wait or not doing? — add it with an answer or dfl correct"
    )


# --- состояние сессии: `interview_state` ---


def test_interview_state_failures_in_english(monkeypatch) -> None:
    monkeypatch.setattr(ist.df_config, "workspace_dir", lambda _name: Path("/d"))

    def failed(*_a: Any, **_k: Any) -> subprocess.CompletedProcess:
        return subprocess.CompletedProcess([], 2, "", "")

    def broken(*_a: Any, **_k: Any) -> subprocess.CompletedProcess:
        return subprocess.CompletedProcess([], 0, "{}", "")

    def absent(*_a: Any, **_k: Any) -> subprocess.CompletedProcess:
        raise OSError("no uv")

    cases = [
        (failed, "discovery show s-1: code 2"),
        (broken, "discovery show returned something unexpected: KeyError"),
        (absent, "discovery show did not start: no uv"),
    ]
    for run, message in cases:
        with i18n.language("en"), pytest.raises(ist.InterviewStateError) as failure:
            ist.load_session("s-1", run=run)
        assert str(failure.value).startswith(message)

    def no_config(_name: str) -> Path:
        raise ist.df_config.ConfigError("no file")

    monkeypatch.setattr(ist.df_config, "workspace_dir", no_config)
    with i18n.language("en"), pytest.raises(ist.InterviewStateError) as failure:
        ist.load_session("s-1")
    assert str(failure.value) == "DarkFactory config: no file"


# --- починка брифа в терминале: `gate_repair`, `gate_repair_v13` ---


def _repair(findings: list[str], ask: Any, agent: Any, disc: Any, view: Any) -> None:
    with i18n.language("en"):
        gr.repair(
            findings,
            gt.SESSION,
            ask=ask,
            agent=agent,
            resend=disc.resend,
            load=view,
            upstream=lambda: EN_UPSTREAM,
            lang="en",
        )


def test_criteria_repair_in_english(capsys) -> None:
    disc = gt.Disc()
    ask = gt._asker("yes", "it must just keep going")
    fr = {"items": [{**gt._fr(EN_FR_HYP)["items"][0], "body": "x"}]}
    first = gt._nfr(EN_NFR_HYP, EN_Q_ITEM)
    second = gt._nfr("The run continues after a step without a prompt")
    agent = gt._agent(fr, first, second)
    _repair(gt.CRIT_FINDINGS, ask, agent, disc, lambda _s: _en(gt._crit_view()))
    out = capsys.readouterr().out
    assert _left(out) == [] and _left(ask.asked) == []
    assert _left(agent.prompts) == [] and _left(disc.resent) == []
    assert ask.asked[0] == (
        f"“Run the spec with one command”: check — {EN_FR_HYP}. Right? "
        "(“yes” — record it; otherwise say in your own words what was meant; "
        "“skip”)"
    )
    assert "«What pause between steps is acceptable?»" in ask.asked[1]
    assert "  to find: What pause between steps is acceptable?" in out
    assert "recorded: “Seamless work”: check — The run continues" in out
    assert "The person rejected the previous hypothesis" in agent.prompts[2]
    (_q1, funcs), (_q2, nfr) = disc.resent
    assert funcs["text"].endswith(
        f"\n\nCriterion for “Run the spec with one command”: {EN_FR_HYP}"
    )
    assert nfr["text"].endswith(
        "\n\nClarification to “Seamless work”: it must just keep going"
    )
    assert nfr["entries"][0]["Preference"] == (
        "so that it is seamless; it must just keep going"
    )


def test_traces_and_verdicts_repair_in_english(capsys) -> None:
    disc = gt.Disc()
    ask = gt._asker("ok, write it down", "yes", "only a minimal slice by December")
    findings = [*gt.TRACE_FINDINGS, *gt.VERDICT_FINDINGS]
    agent = gt._agent(gt.TRACES)
    _repair(findings, ask, agent, disc, lambda _s: _en(gt._view()))
    out = capsys.readouterr().out
    assert _left(out) == [] and _left(ask.asked) == []
    assert _left(agent.prompts) == [] and _left(disc.resent) == []
    assert "«CLI launch command» → «spec-runner»" in out
    assert "items not fixed" not in out
    assert ask.asked[0] == "Record it this way? (“yes” — record, “skip” — leave)"
    assert ask.asked[1].startswith("FR-03 «Repeat all spec-runner features» — ")
    notes = [doc["text"].split("\n\n")[-1] for _qid, doc in disc.resent]
    assert notes[:2] == ["Links to systems clarified."] * 2
    assert disc.resent[2][1]["entries"] == [
        {
            "id": "X-01",
            "body": "FR-03: feasible as is",
            "target": "FR-03",
            "status": "resolved",
        },
        {
            "id": "X-02",
            "body": "FR-01: only a minimal slice by December",
            "target": "FR-01",
            "status": "open",
        },
    ]


def test_english_verdict_entries_pass_gate_rules() -> None:
    """Как `test_verdict_entries_pass_gate_rules`: английская запись-вердикт в
    отрисованном виде разбирается vendored гейтом так же, как русская."""
    with i18n.language("en"):
        entry = gr.verdict_entry("FR-03", "yes", 1)
    body = "\n".join(
        [
            "## Stakeholder Conflicts",
            "",
            f"- **{entry['id']}** {entry['body']}",
            f"  target: {entry['target']}",
            f"  status: {entry['status']}",
        ]
    )
    [parsed] = gate_check.parse_body(body)
    assert parsed.status() == "resolved" and entry["body"] == "FR-03: feasible as is"


def _live() -> Any:
    return gt.Live(answers=_en(gt._v13_answers()))


def _v13(findings: list[str], ask: Any, agent: Any, live: Any) -> None:
    _repair(findings, ask, agent, live, live.load)


def test_v13_category_numeric_owner_in_english(capsys) -> None:
    live = _live()
    findings = [
        gt.V13_NFR_FINDING,
        "GC-20 error [Category: cost] нет ни одной NFR категории cost",
        gt._OWNER.format("process"),
        gt._OWNER.format("data"),
    ]
    ask = gt._asker("yes", "unknown", "Ann", "nobody")
    _v13(findings, ask, gt._agent(), live)
    assert ask.asked == [
        (
            "“Fast answer, within seconds”: category — speed? (“yes” — so; "
            "otherwise: speed, cost, security, availability, compliance, harm to "
            "people, quality; “skip”)"
        ),
        (
            "Are there expectations for cost and budget? (“unknown” — "
            "I will add a research question; “skip”)"
        ),
        (
            "Who is responsible for process? (a name or a role; “unknown” — I will "
            "record an open question; “skip”)"
        ),
        (
            "Who is responsible for data? (a name or a role; “unknown” — I will "
            "record an open question; “skip”)"
        ),
    ]
    assert _left(live.resent) == [] and capsys.readouterr().out == ""
    view = live.load("s")
    records = {e.id: view.entry_record(e.id) for e in view.entries}
    assert records["NFR-01"]["category"] == ["perf"]
    assert records["NFR-02"] == {
        "id": "NFR-02",
        "body": "Customer expectations: cost and budget",
        "category": ["cost"],
        "Target": "the value from Q-01",
    }
    assert gv.numeric_target(records["NFR-02"])  # цель проходит правило GC-20
    assert records["Q-01"]["body"] == "Find the customer expectations: cost and budget"
    assert records["P-02"] == {
        "id": "P-02",
        "body": "Ann — owner (process)",
        "owns": ["process"],
    }
    assert records["Q-02"]["body"] == "Who is the owner: data?"
    assert records["Q-02"]["owns"] == ["data"]
    texts = "\n".join(doc["text"] for _qid, doc in live.resent)
    assert "Category of “Fast answer, within seconds”: speed" in texts
    assert "Responsible for process: Ann" in texts


def test_v13_table_and_confirmation_in_english(capsys) -> None:
    live = _live()
    said = "cheaper than the current contractor"
    item = {
        "prefix": "NFR",
        "body": "Cheaper than the contractor",
        "ref": "new-1",
        "category": ["cost"],
        "preference": said,
        "target": "no more than the value from q-1",
    }
    q_item = {
        "prefix": "Q",
        "body": "How much does the contractor cost?",
        "ref": "q-1",
        "owner_role": "analyst",
    }
    rows = [
        {
            "words": said,
            "category": "стоить",
            "constraint": ["new-1"],
            "assumption": None,
        }
    ]
    agent = gt._agent({"items": [item, q_item], "translations": rows})
    empty = "GC-18 error [Translation table] секции нет или в ней нет строк"
    ask = gt._asker(said, None, "by the end of the month", "product owner, 01.12.2099")
    _v13([empty], ask, agent, live)
    out = capsys.readouterr().out
    assert ask.asked == [
        (
            "What did the customer say about what the system must “стоить (cost)”? "
            "(“skip” — leave)"
        ),
        (
            "What did the customer say about what the system must "
            "“доказывать (prove)”? (“skip” — leave)"
        ),
        *[
            (
                "Who will confirm our assumptions and by what date? (for example: "
                "“product owner, 2026-12-01”; “skip”)"
            )
        ]
        * 2,
    ]
    assert _left(out) == [] and _left(agent.prompts) == []
    assert out.splitlines() == [
        "translation table: rows from the recorded preferences",
        "  «launch with one command» → делать (do)",
        "  «no mobile app needed» → не делать (not do)",
        (
            "the brief did not pass the check: the translation assumptions have no "
            "confirmer and no due date; assumptions:"
        ),
        "  «launch with one command» → one command",
        "a date is needed: YYYY-MM-DD or DD.MM.YYYY",
        (
            "items not fixed: 1 — the brief will not pass the check; dfl run will "
            "ask again"
        ),
    ]
    [prompt] = agent.prompts
    assert "the system must “стоить (cost)”" in prompt
    assert "стоить (cost), доказывать (prove)" in prompt
    table = [
        row
        for answer in live.answers.values()
        for row in answer.get("translations") or []
    ]
    # значения категорий в брифе — слова словаря гейта, а не их перевод
    assert {row["category"] for row in table} == {"делать", "не делать", "стоить"}
    assert {row["category"] for row in table} <= gate_check.TRANSLATION_CATEGORIES
    confirmed = [row for row in table if row["assumption"]]
    assert confirmed and all(
        (row["confirmer"], row["due"]) == ("product owner", "2099-12-01")
        for row in confirmed
    )
    assert _left([doc["text"] for _qid, doc in live.resent]) == []
    assert (
        "Assumptions will be confirmed by: product owner, due 2099-12-01"
        in (live.answers[gt.FUNCS_QID]["text"])
    )


def test_v13_refusals_in_english(capsys) -> None:
    live = _live()
    live.answers[gt.NFR_QID]["entries"][0]["body"] = "Convenient"
    perf = "GC-20 error [Category: perf] нет ни одной NFR категории perf"
    row = "GC-19 error [Translation table] нет ни одной строки категории «стоить»"
    for qid in (gt.FUNCS_QID, gt.OUT_QID):
        live.answers[qid]["entries"][0].pop("Preference")
    plain = {"items": [{"prefix": "NFR", "body": "Quick", "acceptance": "quick"}]}
    goal = {"items": [{"prefix": "G", "body": "A goal"}]}
    ask = gt._asker("purple", "quick enough", None, "something", None, None, None)
    _v13([gt.V13_NFR_FINDING, perf, row], ask, gt._agent(plain, goal), live)
    out = capsys.readouterr().out
    assert _left(out) == [] and live.resent == []
    assert ask.asked[0] == (
        "“Convenient”: which category? (speed, cost, security, availability, "
        "compliance, harm to people, quality; “skip”)"
    )
    assert out.splitlines()[:3] == [
        "category not recognised — the item is not fixed",
        (
            "the answer has no requirement with a number and a unit (for example "
            "“2 seconds”, “$100,000”) — “response speed and workload” is not "
            "recorded; if you do not know the values — “unknown”"
        ),
        ("the answer has no constraint item — the row “делать (do)” is not recorded"),
    ]
    assert out.splitlines()[-1].startswith("items not fixed: ")


# --- интервью без терминала: `interview_remote.apply_reply` ---


def _sink(sent: list, code: int = 10) -> Any:
    def send(qid: str, payload: str) -> iv.DiscoveryReply:
        sent.append((qid, yaml.safe_load(payload)))
        return iv.DiscoveryReply(code, {"operation": {}}, "")

    return send


def _reply(key: str, text: str, view: SessionView, sent: list, code: int = 10) -> Any:
    rec = {"kind": pending.INTERVIEW_REPAIR, "key": key}
    send = _sink(sent, code)
    with i18n.language("en"):
        return ir.apply_reply(rec, text, view, send=send, resend=send)


def test_apply_reply_in_english() -> None:
    sent: list = []
    engineer, v13 = _en(rt._engineer_view()), _en(rt._v13_view())
    assert _reply("verdict:FR-03", "Yes.", engineer, sent) is None
    assert _reply("category:NFR-01", "agreed", v13, sent) is None
    assert _reply("owner:data", "not decided yet", v13, sent) is None
    assert _reply("nfr:cost", "unknown", v13, sent) is None
    assert _reply("assumptions", "CTO, 2099-01-31", v13, sent) is None
    assert _reply("owner:data", "skip", v13, sent) is None
    verdict, category, owner, cost, confirmed = (doc for _qid, doc in sent)
    assert _left(sent) == []
    assert verdict["entries"][-1]["body"] == "FR-03: feasible as is"
    assert category["entries"][-1]["category"] == ["perf"]
    assert owner["entries"][-1]["body"] == "Who is the owner: data?"
    assert cost["entries"][-2]["Target"] == "the value from Q-01"
    assert cost["text"].endswith(
        "Are there expectations for cost and budget? — unknown"
    )
    assert confirmed["translations"][0]["confirmer"] == "CTO"
    assert _reply("owner:data", "x", v13, [], code=1) == "no reason given"


REPLY_REFUSALS = [
    ("category:NFR-01", "purple", "category not recognised — answer in words (speed, "),
    ("assumptions", "CTO, soon", "a date is needed: YYYY-MM-DD or DD.MM.YYYY"),
    ("assumptions", "CTO, 2001-01-01", "the date has already passed"),
    ("assumptions", "2099-01-01", "who confirms?"),
    ("criterion:NFR-01", "words", "an answer on the substance goes through dfl answer"),
]


@pytest.mark.parametrize(("key", "text", "message"), REPLY_REFUSALS)
def test_apply_reply_refusals_in_english(key: str, text: str, message: str) -> None:
    with pytest.raises(ValueError, match=re.escape(message)) as failure:
        _reply(key, text, _en(rt._v13_view()), [])
    assert _left(str(failure.value)) == []


def test_no_holder_refusals_in_english() -> None:
    view = dataclasses.replace(_empty_view(), frame="customer")
    for key, what in (("verdict:FR-01", "the verdict"), ("owner:data", "the owner")):
        assert _reply(key, "Ann", view, []) == f"there is no answer to record {what} in"
    assert _reply("nfr:perf", "unknown", view, []) == (
        "there is no answer to record the requirement in"
    )
    with i18n.language("en"), pytest.raises(ValueError, match="unknown mark: x"):
        ir.mark(Path("/nonexistent"), "k", "x")


def test_remote_answer_hints_use_accepted_english_words() -> None:
    """Слова подсказок английского вопроса — те, что код принимает."""
    with i18n.language("en"):
        outputs = _outputs(en=True)
    asked = [outputs["remote.question"], *outputs["remote.repair"]]
    asked += outputs["remote.v13"]
    hints = {
        item["data"]["answer"].replace(item["question"]["id"], "ID") for item in asked
    }
    assert hints == {
        "dfl answer --items <file> --id ID | dfl reply --id ID --text skip",
        "dfl reply --id ID --text 'yes' | '<what is wrong>' | skip",
        "dfl reply --id ID --text '<answer in words>' | skip",
        (
            "dfl answer --items <file> --id ID | dfl reply --id ID --text skip"
            " | dfl reply --id ID --text unknown"
        ),
    }
    assert ir.is_skip("skip") and bv.is_unknown("unknown") and gr._agrees("yes")


# --- слова ответа: английские — в обоих режимах, русские — как раньше ---

#: словари до среза (коммит 1a8c79de): только с ними сверяется русский корпус
OLD_YES_WORDS = frozenset({
    "да", "ок", "окей", "ok", "okay", "y", "yes", "верно", "согласен",
    "согласна", "согласны", "подходит", "годится", "ага", "угу", "конечно",
    "хорошо", "точно", "именно",
})  # fmt: skip
OLD_YES_TAIL = OLD_YES_WORDS | {
    "так", "все", "давай", "давайте", "и", "запиши", "запишите", "записывай",
    "записывайте", "пиши", "пишите", "можно",
}  # fmt: skip
OLD_NO_WORDS = frozenset({"нет", "не", "no", "n"})
OLD_NO_TAIL = OLD_NO_WORDS | {"так", "то", "это"}
OLD_CATEGORY_STEMS = {
    "perf": ("скорост", "быстр", "секунд", "задержк", "ожидан", "объём", "нагрузк"),
    "cost": ("стоим", "бюджет", "цен", "расход", "денег", "дорог", "дороже", "₽"),
    "security": ("безопасн", "доступ", "парол", "шифр", "утечк"),
    "compliance": ("регламент", "закон", "аудит", "соответств"),
    "safety": ("вред", "опасн"),
    "availability": ("доступност", "простой", "отказ"),
    "quality": ("качеств",),
}
OLD_UNKNOWN_WORDS = frozenset({
    "неизвестно", "никто", "нет", "не назначен", "не назначено",
    "пока нет", "пока не решили", "не решили",
})  # fmt: skip
OLD_UNKNOWN_MARKERS = frozenset({
    "нет", "нету", "никто", "никого", "некому", "никаких", "пока",
})  # fmt: skip
CORPUS_FILES = (
    "test_lite_brief_v13.py",
    "test_lite_dfl_answer_items.py",
    "test_lite_dfl_interview_remote.py",
    "test_lite_gate_repair.py",
    "test_lite_interview_chat.py",
    "test_lite_interview_remote.py",
    "test_lite_structure.py",
)


def _russian_corpus() -> list[str]:
    """Все строки с кириллицей из существующих тестов интервью: русские
    фикстуры (ответы людей, тексты пунктов, слова согласия и отказа)."""
    found: set[str] = set()
    for name in CORPUS_FILES:
        tree = ast.parse((TESTS / name).read_text(encoding="utf-8"))
        found |= {
            node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and i18n._CYRILLIC.search(node.value)
        }
    return sorted(found)


def _readings(texts: list[str]) -> list[tuple]:
    """Как код читает ответ: согласие, голое отрицание, «неизвестно»,
    гипотеза категории и категории ответа."""
    out = []
    for text in texts:
        tokens = gr._tokens(text)
        bare_no = (
            bool(tokens) and tokens[0] in gr.NO_WORDS and set(tokens) <= gr.NO_TAIL
        )
        out.append(
            (
                gr._agrees(text),
                bare_no,
                bv.is_unknown(text),
                bv.category_hypothesis(text),
                bv.parse_categories(text, ["perf"]),
            )
        )
    return out


def test_russian_fixtures_read_the_same_without_english_words(monkeypatch) -> None:
    corpus = _russian_corpus()
    assert len(corpus) > 500
    now = _readings(corpus)
    monkeypatch.setattr(gr, "YES_WORDS", OLD_YES_WORDS)
    monkeypatch.setattr(gr, "YES_TAIL", OLD_YES_TAIL)
    monkeypatch.setattr(gr, "NO_WORDS", OLD_NO_WORDS)
    monkeypatch.setattr(gr, "NO_TAIL", OLD_NO_TAIL)
    monkeypatch.setattr(bv, "CATEGORY_STEMS", OLD_CATEGORY_STEMS)
    monkeypatch.setattr(bv, "UNKNOWN_WORDS", OLD_UNKNOWN_WORDS)
    monkeypatch.setattr(bv, "UNKNOWN_MARKERS", OLD_UNKNOWN_MARKERS)
    monkeypatch.setattr(bv, "UNKNOWN_PREFIXES", (bv.UNKNOWN_PREFIX,))
    monkeypatch.setattr(bv, "_NOT_YET_EN_RE", re.compile(r"(?!)"))
    before = _readings(corpus)
    pairs = zip(corpus, now, before, strict=True)
    changed = {text: (a, b) for text, a, b in pairs if a != b}
    # иначе читаются только строки с латинским словом новой основы (находки
    # гейта и докстринги с `cost`/`quality`), и только в гипотезе категории
    for text, (a, b) in changed.items():
        assert a[:3] == b[:3] and a[4] == b[4], text
        assert re.search(r"\b(cost|quality)\b", text), text
    assert len(changed) < 20


def test_old_word_lists_are_kept() -> None:
    assert OLD_YES_WORDS <= gr.YES_WORDS and OLD_YES_TAIL <= gr.YES_TAIL
    assert OLD_NO_WORDS <= gr.NO_WORDS and OLD_NO_TAIL <= gr.NO_TAIL
    assert OLD_UNKNOWN_WORDS <= bv.UNKNOWN_WORDS
    assert OLD_UNKNOWN_MARKERS <= bv.UNKNOWN_MARKERS
    for category, stems in OLD_CATEGORY_STEMS.items():
        assert set(stems) <= set(bv.CATEGORY_STEMS[category])
    assert list(bv.CATEGORY_STEMS) == list(OLD_CATEGORY_STEMS)


YES = ["yes", "Yes.", "OK", "agreed", "agree", "yep", "sure", "right", "fine",
       "exactly", "yes, that's right", "ok, write it down", "yes, all correct",
       "sure, go ahead", "yes please", "Yes, record it", "ok so do it",
       "да", "согласен", "ок, давай", "да, всё верно", "угу", "ага"]  # fmt: skip
NOT_YES = ["correct it", "yes but faster", "no", "not that", "right now it is slow",
           "that's right", "ok, but in seconds", "write it down", "fine by Friday",
           "all", "записывай", "все"]  # fmt: skip
BARE_NO = ["no", "No.", "nope", "not that", "no, not that", "not quite", "not so",
           "нет", "не так", "нет, не то"]  # fmt: skip


@pytest.mark.parametrize("lang", ["ru", "en"])
def test_agreement_words_in_both_modes(lang: str) -> None:
    with i18n.language(lang):
        assert [text for text in YES if not gr._agrees(text)] == []
        assert [text for text in NOT_YES if gr._agrees(text)] == []
        calls: list[str] = []

        def ask(header: str) -> str | None:
            calls.append(header)
            return None

        for text in BARE_NO:
            assert gr._confirmation(text, ask) is None, text
        assert len(calls) == len(BARE_NO)  # голое «нет» — просьба сказать словами
        assert gr._confirmation("no, it must be in seconds", ask) == (
            "no, it must be in seconds"
        )
        assert gr.verdict_entry("FR-01", "agreed", 1)["status"] == "resolved"
        assert gr.verdict_entry("FR-01", "согласен", 1)["status"] == "resolved"


UNKNOWN = ["unknown", "Unknown.", "nobody", "no one", "none", "no", "not assigned",
           "not yet", "not decided yet", "TBD", "n/a", "nobody yet", "no owner",
           "неизвестно", "никто", "пока не решили", "не назначен"]  # fmt: skip
KNOWN = ["Ann", "the product owner", "Noah Nolan", "Nonna", "ops team",
         "we will decide who owns it later this year", "Иван", "Покатилов"]  # fmt: skip


@pytest.mark.parametrize("lang", ["ru", "en"])
def test_unknown_words_in_both_modes(lang: str) -> None:
    with i18n.language(lang):
        assert [text for text in UNKNOWN if not bv.is_unknown(text)] == []
        assert [text for text in KNOWN if bv.is_unknown(text)] == []


EN_CATEGORY_TEXTS = {
    "perf": ["Fast answer, within seconds", "low latency", "speed of search",
             "no delays", "high throughput", "performance under peak"],
    "cost": ["monthly cost", "within budget", "pricing per seat", "too expensive",
             "under $300 a month", "cheaper than now"],
    "security": ["secure storage", "password rules", "encrypted at rest",
                 "no data leaks"],
    "compliance": ["GDPR compliance", "regulatory audit", "legal hold"],
    "safety": ["no harm to people", "dangerous modes are blocked"],
    "availability": ["availability 99.9%", "uptime per month", "no outages"],
    "quality": ["answer quality"],
}  # fmt: skip
#: русские пары тех же формулировок: категория совпадает
RU_CATEGORY_TEXTS = {
    "perf": "Ответ быстро, за секунды",
    "cost": "в пределах бюджета",
    "security": "утечка данных",
    "compliance": "аудит по регламенту",
    "safety": "без вреда людям",
    "availability": "Доступность 99,9 % в месяц",
    "quality": "качество ответа",
}


@pytest.mark.parametrize("lang", ["ru", "en"])
def test_category_stems_in_both_modes(lang: str) -> None:
    with i18n.language(lang):
        for category, texts in EN_CATEGORY_TEXTS.items():
            for text in texts:
                assert category in bv.category_hypothesis(text), text
            assert bv.category_hypothesis(RU_CATEGORY_TEXTS[category]) == [category]
        assert bv.category_hypothesis("Convenient and pleasant") == []
        assert bv.parse_categories("it is about cost", []) == ["cost"]
        assert bv.parse_categories("yes", ["perf"]) == ["perf"]
        assert bv.parse_categories("purple", ["perf"]) is None


def test_english_category_hint_words_round_trip() -> None:
    """Английские слова подсказки и названия категорий разбираются в свои
    категории (как русские в `test_category_hint_words_recognised`)."""
    with i18n.language("en"):
        labels = {code: i18n.t(label) for code, label in gv.CATEGORY_LABELS.items()}
        ask, ask_open = i18n.t(gr.CATEGORY_ASK), i18n.t(gr.CATEGORY_ASK_OPEN)
    for code, label in labels.items():
        assert bv.parse_categories(label, []) == [code], label
        assert label in ask and label in ask_open
    hint = ask.split("otherwise: ")[1].split("; “skip”")[0]
    assert sorted(hint.split(", ")) == sorted(labels.values())


def test_english_confirmation_dates() -> None:
    today = date(2026, 12, 3)
    assert bv.parse_confirmation("product owner, 2027-01-15", today) == (
        "product owner",
        "2027-01-15",
    )
    assert bv.parse_confirmation("the CTO; 15.01.2027", today) == (
        "the CTO",
        "2027-01-15",
    )
    assert bv.parse_confirmation("soon", today) == bv.NEED_DATE


def test_interview_catalog_placeholders_and_quotes() -> None:
    """Перевод не теряет плейсхолдеры и не содержит кириллицы."""
    for ru, en in EN_INTERVIEW.items():
        assert _names(ru) == _names(en), ru
        assert not i18n._CYRILLIC.search(en), ru
        assert ("«" in en) is False, ru
