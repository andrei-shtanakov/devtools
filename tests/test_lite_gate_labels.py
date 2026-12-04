"""Английские метки категорий таблицы перевода (`lite/gate_labels.py`).

Категории — значения канона соседа: в брифе и ключах вопросов они русские,
метка — только показ английского прогона (discovery#94, «перевод при показе»).
"""

from __future__ import annotations

import json
import re

import pytest

from governance.discovery_contract import gate_check
from lite import brief_v13 as bv
from lite import dfl, i18n
from lite import gate_labels as gl
from lite import gate_repair as gr
from lite import gate_repair_v13 as gv
from lite import interview_remote as ir
from lite import interview_view as iview
from lite import structure as st
from lite.interview_state import SessionView
from tests import test_lite_interview_remote as rt


def _row_finding(missing: str) -> str:
    """Находка GC-19 — от самого vendored гейта, не литералом: смена её
    формулировки при ре-вендоре должна ронять тесты `annotated`."""
    rows = "\n".join(
        f"| слова | {category} | FR-01 | — | — | — |"
        for category in gate_check.REQUIRED_CATEGORIES
        if category != missing
    )
    body = (
        f"{gate_check.TRANSLATION_HEADING}\n\n"
        "| Слова заказчика | Категория | Ограничение | Допущение | Подтверждает | Срок |\n"
        "|---|---|---|---|---|---|\n"
        f"{rows}\n"
    )
    found: list[gate_check.Finding] = []
    gate_check.check_translation_table(
        gate_check.Brief(meta={}, entries=[], body=body),
        lambda rule, ref, msg: found.append(
            gate_check.Finding(rule, "error", ref, msg)
        ),
    )
    [finding] = [str(f) for f in found if f.rule == "GC-19"]
    return finding


ROW_FINDING = _row_finding("стоить")
OUTSIDE = "GC-18 error [Translation table#1] категория 'цена' вне словаря"


def test_labels_cover_the_vendored_vocabulary() -> None:
    """Смена словаря канона (ре-вендор гейта) роняет тест: метка нужна
    каждой категории, лишних нет; обязательные — первыми, в порядке гейта."""
    assert set(gl.CATEGORY_LABELS_EN) == gate_check.TRANSLATION_CATEGORIES
    required = tuple(gl.CATEGORY_LABELS_EN)[: len(gate_check.REQUIRED_CATEGORIES)]
    assert required == gate_check.REQUIRED_CATEGORIES


def test_labels_are_plain_english() -> None:
    """Метка — латиница без апострофов (в отказе апостроф — кавычка для
    `output.split_refusal`) и без повторов."""
    labels = list(gl.CATEGORY_LABELS_EN.values())
    assert all(re.fullmatch(r"[a-z]+( [a-z]+)*", label) for label in labels)
    assert len(set(labels)) == len(labels)


def test_shown_follows_language() -> None:
    assert gl.shown("делать") == "делать"
    assert gl.shown("делать", "en") == "делать (do)"
    with i18n.language("en"):
        assert gl.shown("не делать") == "не делать (not do)"
        assert gl.shown("не делать", "ru") == "не делать"
        assert gl.shown("цена") == "цена"  # вне словаря — как есть


def test_row_finding_of_the_vendored_gate_is_recognised() -> None:
    """Каждая обязательная категория: находку настоящего гейта узнаёт общая
    регулярка `lite` (её же читает `brief_v13`) и достаёт из неё значение."""
    assert bv._TABLE_CAT_RE is gl.ROW_FINDING_RE
    for category in gate_check.REQUIRED_CATEGORIES:
        m = gl.ROW_FINDING_RE.match(_row_finding(category))
        assert m is not None and m[1] == category
        with i18n.language("en"):
            assert f"«{gl.shown(category)}»" in gl.annotated(_row_finding(category))


def test_annotated_touches_only_the_category_of_gc19() -> None:
    assert gl.annotated(ROW_FINDING) == ROW_FINDING
    with i18n.language("en"):
        assert gl.annotated(ROW_FINDING) == ROW_FINDING.replace(
            "«стоить»", "«стоить (cost)»"
        )
        assert gl.annotated(OUTSIDE) == OUTSIDE
        assert gl.annotated("открыт «стоить»") == "открыт «стоить»"


@pytest.mark.parametrize("category", gate_check.REQUIRED_CATEGORIES)
def test_table_question_per_language(category: str) -> None:
    """Вопрос по категории: русский — байт в байт шаблон со значением;
    английский — значение с меткой, и человеку, и в промпт агенту."""
    russian = gr.TABLE_ASK.format(category=category)
    label = gl.CATEGORY_LABELS_EN[category]
    assert gv.table_question(category) == russian
    assert gv.table_question(category, "ru") == russian
    assert f"“{category} ({label})”" in gv.table_question(category, "en")
    with i18n.language("en"):
        assert f"“{category} ({label})”" in gv.table_question(category)
        assert gv.table_question(category, "ru") == russian


def _view(findings: list[str]) -> SessionView:
    return SessionView(
        frame="customer",
        required={},
        optional={},
        entries=[],
        declared=[],
        holders={},
        answers={},
        answered_keys=[],
        readiness="incomplete",
        findings=findings,
    )


def test_view_annotates_gate_finding_only_in_english() -> None:
    """«Мешает готовности»: фраза гейта дословно; в английском прогоне
    категория в ней — с меткой. `raw` в `pending.json` не меняется."""
    view = _view([ROW_FINDING, OUTSIDE])
    assert f"  - {ROW_FINDING}" in iview.render_view(view, None).splitlines()
    assert ir.findings(view)[0] == {"raw": ROW_FINDING, "text": ROW_FINDING}
    with i18n.language("en"):
        lines = iview.render_view(view, None).splitlines()
        labelled = ROW_FINDING.replace("«стоить»", "«стоить (cost)»")
        assert f"  - {labelled}" in lines and f"  - {OUTSIDE}" in lines
        assert ir.findings(view)[0] == {"raw": ROW_FINDING, "text": labelled}


def test_row_error_lists_values_with_labels_only_in_english() -> None:
    """Отказ строки таблицы (повтор агенту и причина сбоя человеку):
    допустимые значения — как есть; в английском — с метками."""
    row = {
        "words": "w",
        "category": "цена",
        "constraint": ["FR-01"],
        "assumption": None,
    }
    [russian] = st._row_errors(row, "строка таблицы 1", {"FR-01"})
    assert russian.endswith("не из " + ", ".join(st._ROW_CATEGORIES))
    with i18n.language("en"):
        [english] = st._row_errors(row, "table row 1", {"FR-01"})
    assert "“цена”" in english
    assert english.endswith(
        "is not one of делать (do), не делать (not do), стоить (cost), "
        "доказывать (prove), данные (data), передача (handover), "
        "приёмка (acceptance), эксплуатация (operations)"
    )


def test_remote_question_keeps_russian_key() -> None:
    """Вопрос без терминала: ключ `table:<значение>` — русское значение (его
    несёт id для `dfl answer`), текст в английском прогоне — с меткой."""
    russian = ir._table("стоить", rt._v13_view(), "ru")
    assert russian is not None
    assert russian[0].text == gr.TABLE_ASK.format(category="стоить")
    with i18n.language("en"):
        found = ir._table("стоить", rt._v13_view(), "en")
    assert found is not None
    question, data = found
    assert question.key == russian[0].key == "table:стоить"
    assert "“стоить (cost)”" in question.text
    assert "“стоить (cost)”" in data["prompt"]
    assert "table:стоить" in data["answer"]


def test_reply_refusal_names_the_row_per_language() -> None:
    """`dfl answer --items` на `table:<категория>` без пункта-ограничения:
    отказ называет строку значением; в английском прогоне — с меткой."""
    item = {"prefix": "Q", "body": "Что?", "owner_role": "analyst"}
    raw = json.dumps({"items": [item]})
    view = rt._v13_view()
    with pytest.raises(dfl.DflError) as russian:
        dfl._v13_part("table:стоить", "q", "слова", raw, view)
    assert str(russian.value) == gv.NO_CONSTRAINT.format(category="стоить")
    with i18n.language("en"), pytest.raises(dfl.DflError) as english:
        dfl._v13_part("table:стоить", "q", "words", raw, view)
    assert "the row “стоить (cost)” is not recorded" in str(english.value)
