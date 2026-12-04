"""Английские метки категорий таблицы перевода — только для показа.

Категории — значения перечисления канона соседа (контракт брифа §2, GC-19;
vendored `governance/discovery_contract/gate_check.py`): в брифе, ответах
`discovery` и ключах вопросов они всегда русские. В английском прогоне `dfl`
показывает человеку и агенту значение с меткой: `делать (do)`. Значение
остаётся видимым — его сверяет гейт и его несёт ключ вопроса `table:<…>`.
"""

from __future__ import annotations

import re

from lite import i18n

#: значение канона -> метка; ключи сверяет с vendored гейтом тест
#: (`tests/test_lite_gate_labels.py`). Метки — по блокам опросника заказчика
#: (`frames/customer.md` соседа). Без апострофов: метка попадает в отказы,
#: а `output.split_refusal` читает апостроф как кавычку.
CATEGORY_LABELS_EN: dict[str, str] = {
    "делать": "do",
    "не делать": "not do",
    "стоить": "cost",
    "доказывать": "prove",
    "данные": "data",
    "приёмка": "acceptance",
    "эксплуатация": "operations",
    "передача": "handover",
}
#: находка гейта о недостающей обязательной категории (GC-19) — единственная
#: привязка `lite` к этой фразе соседа (читает и `brief_v13`); образец в
#: тесте строит сам vendored гейт, так что ре-вендор с другой формулировкой
#: роняет тест, а не молча убирает метку
ROW_FINDING_RE = re.compile(r"^GC-19 error \[Translation table\] .*«(.+?)»")


def shown(category: str, lang: str | None = None) -> str:
    """Категория для показа на языке `lang` (без него — на текущем):
    по-русски и вне словаря — как есть, иначе `значение (метка)`."""
    label = CATEGORY_LABELS_EN.get(category)
    if label is None or (lang or i18n.current()) == i18n.LEGACY_LANG:
        return category
    return f"{category} ({label})"


def annotated(finding: str) -> str:
    """Строка находки гейта для показа: категория в находке GC-19 — с
    меткой; сама фраза соседа не переводится, прочие строки — как есть."""
    m = ROW_FINDING_RE.match(finding)
    if m is None:
        return finding
    return finding.replace(f"«{m[1]}»", f"«{shown(m[1])}»")
