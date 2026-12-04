"""Исключения полноты каталога: группа «интервью заказчика» (#769, срез 2).

Русские литералы `lite/structure.py`, `lite/interview_view.py`,
`lite/interview_remote.py`, `lite/brief_v13.py`, `lite/gate_repair.py`,
`lite/gate_repair_v13.py`, `lite/gate_labels.py`, которые не сообщения `dfl`: (файл, литерал) -> (класс, причина).
"""

from __future__ import annotations

from governance.discovery_contract.gate_check import REQUIRED_CATEGORIES
from lite.gate_labels import CATEGORY_LABELS_EN

Key = tuple[str, str]
Entry = tuple[str, str]


def _entries(rel: str, cls: str, reason: str, literals: tuple[str, ...]) -> dict:
    """Записи одного класса с общей причиной для литералов файла `rel`."""
    return {(rel, literal): (cls, reason) for literal in literals}


_STRUCTURE = "lite/structure.py"
_VIEW = "lite/interview_view.py"
_REMOTE = "lite/interview_remote.py"
_BRIEF = "lite/brief_v13.py"
_REPAIR = "lite/gate_repair.py"
_REPAIR_V13 = "lite/gate_repair_v13.py"
_LABELS = "lite/gate_labels.py"

_PROMPT_INSERT = (
    "русская вставка кода в промпт агенту; английская пара — рядом в том же "
    "словаре, вариант выбирает аргумент `lang`"
)
_GATE_OUTPUT = (
    "образец строки находки vendored discovery gate "
    "(`governance/discovery_contract/gate_check.py`): текст соседа"
)
_GATE_VALUE = (
    "значение перечисления категорий таблицы перевода из канона соседа "
    "(vendored `gate_check`): его сверяет гейт; английская метка для показа — "
    "`lite.gate_labels.CATEGORY_LABELS_EN`"
)
_STEM = (
    "основа слова для гипотезы категории NFR по тексту заказчика; английские "
    "основы — рядом, действуют обе"
)
_UNKNOWN = (
    "слово ответа «владельца нет / значение неизвестно»; английские слова — "
    "рядом, принимаются в обоих режимах"
)
_YES = (
    "слово согласия человека с гипотезой; английские слова — рядом, "
    "принимаются в обоих режимах"
)
_NO = (
    "слово голого отрицания (просьба сказать словами); английские слова — "
    "рядом, принимаются в обоих режимах"
)

EXCEPTIONS_INTERVIEW: dict[Key, Entry] = {
    **_entries(
        _STRUCTURE,
        "agent-prompt",
        _PROMPT_INSERT,
        (
            "Эта тема покрывается самим ответом: пункты не обязательны.",
            (
                "Тема уже раскрыта: новый пункт с префиксом {prefix} — только если "
                "ответ добавляет что-то новое."
            ),
            "Для этой темы нужен хотя бы один пункт с префиксом {prefix}.",
            "- {prefix} — тема {key}",
            "- (пока нет)",
            "исследование",
            "тема {key}",
            (
                "Твой предыдущий ответ отклонён: {error}. "
                "Верни исправленный JSON строго по схеме выше, без пояснений."
            ),
            "Расскажите про тему «{label}».",
        ),
    ),
    **_entries(
        _VIEW,
        "agent-prompt",
        _PROMPT_INSERT,
        (
            "- (нет)",
            "Твой предыдущий ответ отклонён: {error}. Верни исправленный JSON.",
        ),
    ),
    (_REMOTE, "<<ответ человека>>"): (
        "read-back",
        (
            "метка места слов человека в промпте из `pending.json`: её подставляет "
            "скил, и она названа дословно в `skills/darkfactory/SKILL.md` и "
            "`reference.md` — одна на оба языка, пока скил не знает второй"
        ),
    ),
    **_entries(
        _BRIEF,
        "neighbour-text",
        _GATE_OUTPUT,
        (
            r"^GC-20 error \[((?:NFR)-\d+)\] нет \*\*Category\*\*",
            r"^GC-18 error \[Translation table\] секции нет",
            (
                r"^GC-18 error \[Translation table#\d+\] у допущения нет "
                r"(?:подтверждающего|срока)"
            ),
        ),
    ),
    **_entries(_BRIEF, "neighbour-text", _GATE_VALUE, REQUIRED_CATEGORIES),
    **_entries(_REPAIR_V13, "neighbour-text", _GATE_VALUE, REQUIRED_CATEGORIES),
    **_entries(_LABELS, "neighbour-text", _GATE_VALUE, tuple(CATEGORY_LABELS_EN)),
    **_entries(
        _BRIEF,
        "text-heuristic",
        _STEM,
        (
            "скорост",
            "быстр",
            "секунд",
            "задержк",
            "ожидан",
            "объём",
            "нагрузк",
            "стоим",
            "бюджет",
            "цен",
            "расход",
            "денег",
            "дорог",
            "дороже",
            "безопасн",
            "доступ",
            "парол",
            "шифр",
            "утечк",
            "регламент",
            "закон",
            "аудит",
            "соответств",
            "вред",
            "опасн",
            "доступност",
            "простой",
            "отказ",
            "качеств",
        ),
    ),  # fmt: skip
    **_entries(
        _BRIEF,
        "answer-word",
        _UNKNOWN,
        (
            "неизвестно",
            "никто",
            "нет",
            "не назначен",
            "не назначено",
            "пока нет",
            "пока не решили",
            "не решили",
            "нету",
            "никого",
            "некому",
            "никаких",
            "пока",
            "неизвест",
            r"\bне (назнач|определ|решил|знаем)",
        ),
    ),  # fmt: skip
    **_entries(
        _REPAIR,
        "neighbour-text",
        _GATE_OUTPUT,
        (
            r"^GC-08 error \[([A-Z]+-\d+)\] нет \*\*Acceptance\*\*",
            (
                r"^GC-05 error \[coverage\.feasibility_review\] Must-требование "
                r"(FR-\d+)"
            ),
        ),
    ),
    **_entries(
        _REPAIR,
        "answer-word",
        _YES,
        (
            "да",
            "ок",
            "окей",
            "верно",
            "согласен",
            "согласна",
            "согласны",
            "подходит",
            "годится",
            "ага",
            "угу",
            "конечно",
            "хорошо",
            "точно",
            "именно",
            "все",
            "давай",
            "давайте",
            "и",
            "запиши",
            "запишите",
            "записывай",
            "записывайте",
            "пиши",
            "пишите",
            "можно",
        ),
    ),  # fmt: skip
    (_REPAIR, "так"): (
        "answer-word",
        (
            "слово хвоста и согласия («да, так»), и отрицания («не так»); "
            "английские слова — рядом, принимаются в обоих режимах"
        ),
    ),
    **_entries(_REPAIR, "answer-word", _NO, ("нет", "не", "то", "это")),
    **_entries(
        _REPAIR,
        "technical",
        "буквы нормализации слов ответа: «ё» читается как «е»",
        ("ё", "е"),
    ),
    **_entries(
        _REPAIR,
        "agent-prompt",
        _PROMPT_INSERT,
        (
            (
                "\nЧеловек отклонил прежнюю гипотезу и уточнил: «{words}» — переведи "
                "именно это.\n"
            ),
            "acceptance или target",
            "(нет)",
            "- (нет)",
        ),
    ),
}
