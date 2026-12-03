"""Раскладка ответа интервью: агент выделяет пункты, скрипт проверяет и собирает.

Агент (`claude -p`, без инструментов) получает вопрос, ответ человека,
действующие пункты сессии и правила полей и возвращает JSON
`{"items": [...], "ask": str|null}`. Скрипт проверяет форму (битая форма —
один повтор агента с текстом ошибки), смысл по правилам брифа (дыра —
уточнение у человека), назначает id и собирает YAML для `discovery answer`.
Контракт брифа v1.2: слова человека — `Preference` дословно, критерий —
гипотеза агента, недостающее число — открытый `Q` исследования того же ответа
(числа у человека не спрашиваются).
Контракт v1.3 (только фрейм заказчика): у `NFR` — `category`, у `P`/`Q` —
`owns` (списки), строки translation table — `translations` (слова, категория,
ограничение, допущение; подтверждающего и срок пишет только человек).
Пункт агента с `id` действующего пункта — обновление: его поля сливаются с
прежней записью, id сохраняется, запись переобъявляется в текущем ответе
(discovery записывает это как `replaces_entries`). Человек не видит ни JSON,
ни YAML, ни id пунктов.
"""

from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from governance import run_progress
from governance.discovery_contract.gate_check import (
    CONSTRAINT_PREFIXES,
    OWNER_DOMAINS,
    REQUIRED_CATEGORIES,
    TRANSLATION_CATEGORIES,
)
from lite import i18n
from lite.interview_state import SessionView

Agent = Callable[[str], str]

AGENT_TIMEOUT = 300
PRIORITIES = ("Must", "Should", "Could", "Won't")
FAILED_TEXT = "не удалось разобрать ответ — переформулируйте"
#: заголовок вопроса интервью человеку (терминал, просмотр, без терминала)
QUESTION_HEAD = "Вопрос {n} ({label}): {text}"
TOPIC_LABELS = {
    "goals": "цели",
    "personas": "пользователи",
    "jobs": "задачи пользователей",
    "functions": "функции",
    "nfr": "нефункциональные требования",
    "constraints": "ограничения",
    "success_metrics": "метрики успеха",
    "out_of_scope": "что не входит",
    "risks": "риски",
    "systems": "системы",
    "interfaces": "интерфейсы",
    "arch_preferences": "архитектурные предпочтения",
    "feasibility_review": "оценка реализуемости",
}
#: шаблоны промптов агентам: русские — здесь, английские — в `en/`
PROMPTS_DIR = Path(__file__).parent / "prompts"
#: вставки кода в промпты по языку прогона (шаблоны `.format()`)
_PROMPT_TEXTS = {
    "ru": {
        "need_free": "Эта тема покрывается самим ответом: пункты не обязательны.",
        "need_covered": (
            "Тема уже раскрыта: новый пункт с префиксом {prefix} — только если "
            "ответ добавляет что-то новое."
        ),
        "need_item": "Для этой темы нужен хотя бы один пункт с префиксом {prefix}.",
        "allowed": "- {prefix} — тема {key}",
        "none": "- (пока нет)",
        "research": "исследование",
        "topic": "тема {key}",
        "retry": (
            "Твой предыдущий ответ отклонён: {error}. "
            "Верни исправленный JSON строго по схеме выше, без пояснений."
        ),
        "top_up": "Расскажите про тему «{label}».",
    },
    "en": {
        "need_free": "The answer itself covers this topic: items are optional.",
        "need_covered": (
            "The topic is already covered: a new item with the prefix {prefix} — "
            "only if the answer adds something new."
        ),
        "need_item": "This topic needs at least one item with the prefix {prefix}.",
        "allowed": "- {prefix} — topic {key}",
        "none": "- (none yet)",
        "research": "research",
        "topic": "topic {key}",
        "retry": (
            "Your previous answer was rejected: {error}. "
            "Return the corrected JSON strictly by the schema above, with no "
            "explanations."
        ),
        "top_up": "Tell about the topic “{label}”.",
    },
}
_TEXT_FIELDS = ("priority", "preference", "acceptance", "target", "owner_role")
# поле пункта → поле записи discovery (порядок — порядок в YAML)
_ENTRY_FIELDS = (("priority", "Priority"), ("preference", "Preference"),
                 ("acceptance", "Acceptance"), ("target", "Target"),
                 ("owner_role", "owner_role"), ("blocking", "blocking"),
                 ("category", "category"), ("owns", "owns"))  # fmt: skip
_ID_RE = re.compile(r"^[A-Z]+-\d+$")
_Q_REF_RE = re.compile(r"\bQ-\d+\b")  # как GC-17 в vendored gate_check
# открытый вопрос исследования (v1.2): число ищет аналитик или инженер
RESEARCH_PREFIX = "Q"
RESEARCH_ROLES = ("analyst", "engineer")
_REFERRING = ("FR", "NFR", "M")  # GC-17: чьи ссылки на Q-NN проверяются
_REF_TEXT = ("body", "acceptance", "target")  # где пишет агент (не preference)
_REF_SHAPE = r"q-\d+"  # грамматика ref нового Q из промпта: «q-1»
# контракт брифа v1.3: поля и translation table — только фрейм заказчика
V13_FRAME = "customer"
_LIST_FIELDS = {"category": ("NFR",), "owns": ("P", RESEARCH_PREFIX)}
_CATEGORY_RE = re.compile(r"^[a-z]+$")  # категория NFR: perf, cost, …
_HUMAN_COLUMNS = ("confirmer", "due")  # пишет только человек (решение А)
_CELL_BREAKERS = ("|", "\n", "\r")  # discovery откажет весь ответ
_ROW_CATEGORIES = (
    *REQUIRED_CATEGORIES,
    *sorted(TRANSLATION_CATEGORIES - set(REQUIRED_CATEGORIES)),
)


class FormError(Exception):
    """Ответ агента не по схеме; текст — причина для повтора агента."""


class CriterionMissing(FormError):
    """Форма ответа агента верна, но у FR/NFR нет критерия; `items`, `ask` —
    разобранный ответ (второй раз он уходит без критерия)."""

    def __init__(
        self,
        message: str,
        items: list[dict[str, Any]],
        ask: str | None,
        rows: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.items = items
        self.ask = ask
        self.rows = rows or []


class AgentUnavailable(Exception):
    """Агент не запустился, не уложился во время или упал; текст — причина.

    Не повторяется: переформулировка человеку тут не поможет.
    """


@dataclass(frozen=True)
class Question:
    """Текущий вопрос интервью."""

    id: str
    coverage_key: str
    text: str


@dataclass(frozen=True)
class Ready:
    """Ответ собран: YAML для `discovery answer`."""

    payload: str


@dataclass(frozen=True)
class Ask:
    """Нужно уточнение у человека."""

    question: str


@dataclass(frozen=True)
class Failed:
    """Ответ разобрать не удалось; текст — для человека."""

    message: str


def structure_answer(
    q: Question,
    text: str,
    view: SessionView,
    agent: Agent,
    *,
    may_ask: bool,
    lang: str = "ru",
) -> Ready | Ask | Failed:
    """Разложить ответ человека на пункты и собрать YAML ответа.

    Нарушение формы ответа агента — один повтор с текстом ошибки, затем
    `Failed`; агент недоступен (`AgentUnavailable`) — сразу `Failed` с
    причиной, без повтора. Уточнение агента или смысловая дыра — `Ask`, если `may_ask`;
    иначе отправляется то, что есть (без выдуманного). `lang` — язык промпта
    агенту (язык прогона). `Failed(FAILED_TEXT)` несёт русский шаблон как
    признак «не разобрано»: переводит тот, кто печатает.
    """
    prompt = build_prompt(q, text, view, lang)
    try:
        items, ask, rows = _ask_with_retry(agent, prompt, view, lang)
    except FormError:
        return Failed(FAILED_TEXT)
    except AgentUnavailable as exc:
        return Failed(i18n.t("агент недоступен: {reason}").format(reason=exc))
    items = [_merged(item, view) if "id" in item else item for item in items]
    if may_ask:
        if ask:
            return Ask(ask)
        gaps = validate(items, q, view, criterion=False)
        if gaps:
            return Ask("\n".join(gaps))
    return Ready(to_payload(text, items, view, rows))


_Layout = tuple[list[dict[str, Any]], str | None, list[dict[str, Any]]]


def _ask_with_retry(
    agent: Agent, prompt: str, view: SessionView, lang: str = "ru"
) -> _Layout:
    """Вызов агента; нарушение формы — один повтор с текстом ошибки. Повтор
    без критерия, но в остальном по форме, — пункты без критерия: ответ
    человека не валится, критерий предложит починка GC-08 после интервью."""
    try:
        return _ask_agent(agent, prompt, view)
    except FormError as exc:
        retry = f"{prompt}\n\n{retry_note(str(exc), lang)}"
    try:
        return _ask_agent(agent, retry, view)
    except CriterionMissing as exc:
        return exc.items, exc.ask, exc.rows


def _ask_agent(agent: Agent, prompt: str, view: SessionView) -> _Layout:
    """Один вызов агента с проверкой формы (пункты и строки таблицы);
    нарушение — `FormError`, только нет критерия — `CriterionMissing`."""
    raw = agent(prompt)
    items, ask = checked_items(raw, view)
    return items, ask, parse_translations(raw)


def checked_items(
    raw: str, view: SessionView
) -> tuple[list[dict[str, Any]], str | None]:
    """Разбор и проверка раскладки `raw`: нарушение формы (и строк
    `translations`) — `FormError`, только нет критерия — `CriterionMissing`.
    Вне фрейма заказчика `category`/`owns` отбрасываются, как прочие ключи."""
    items, ask = parse_items(raw)
    if view.frame != V13_FRAME:
        items = [{k: v for k, v in i.items() if k not in _LIST_FIELDS} for i in items]
    rows = parse_translations(raw)
    errors = form_errors(items, view) + translation_errors(rows, items, view)
    if errors:
        raise FormError("; ".join(errors))
    missing = criterion_errors(items, view)
    if missing:
        raise CriterionMissing("; ".join(missing), items, ask, rows)
    return items, ask


def payload_from_items(text: str, raw: str, view: SessionView) -> str:
    """YAML ответа по готовой раскладке `raw` (JSON в схеме ответа агента):
    скриптовая половина `structure_answer` без вызова агента (#766, R1).
    Нарушение формы или нет критерия — `FormError` с текстом ошибок."""
    items, _ask = checked_items(raw, view)
    items = [_merged(item, view) if "id" in item else item for item in items]
    return to_payload(text, items, view, parse_translations(raw))


def retry_note(error: str, lang: str = "ru") -> str:
    """Добавка к промпту повтора: почему прошлый ответ отклонён."""
    return _prompt_texts(lang)["retry"].format(error=error)


def build_prompt(q: Question, text: str, view: SessionView, lang: str = "ru") -> str:
    """Промпт агента: вопрос, ответ, действующие пункты, правила, схема.
    `lang` — язык прогона: шаблон из `prompts/` и вставки кода на нём."""
    texts = _prompt_texts(lang)
    topics = view.prefixes()
    prefix = _required_prefix(q, view)
    if not prefix:
        need = texts["need_free"]
    elif q.coverage_key in view.covered():
        need = texts["need_covered"].format(prefix=prefix)
    else:
        need = texts["need_item"].format(prefix=prefix)
    allowed = "\n".join(
        texts["allowed"].format(prefix=p, key=k) for p, k in topics.items()
    )
    existing = "\n".join(
        f"- {e.id} ({_topic_note(_prefix_of(e.id), topics, lang)}): {e.body}"
        + _fields_note(e.fields)
        for e in view.entries
    )
    v13 = view.frame == V13_FRAME
    return prompt_template("structure", lang).format(
        topic=q.coverage_key,
        question=q.text,
        need=need,
        text=text,
        existing=existing or texts["none"],
        allowed=allowed,
        rules=_v13_rules(lang) if v13 else "",
        schema=(_V13_SCHEMA if v13 else _SCHEMA).removesuffix("\n"),
    )


@cache
def prompt_template(name: str, lang: str = "ru") -> str:
    """Шаблон промпта агента `name` (`.format()`): русский — `prompts/`,
    английский — `prompts/en/`."""
    folder = PROMPTS_DIR / "en" if lang == "en" else PROMPTS_DIR
    return (folder / f"{name}.md").read_text(encoding="utf-8")


def _prompt_texts(lang: str) -> dict[str, str]:
    """Вставки кода в промпты на языке `lang` (неизвестный — русские)."""
    return _PROMPT_TEXTS.get(lang, _PROMPT_TEXTS["ru"])


def translated(template: str, lang: str | None = None) -> str:
    """Шаблон каталога на языке `lang` (для текста, уходящего агенту);
    без `lang` — на текущем языке, как `i18n.t`."""
    if lang is None:
        return i18n.t(template)
    with i18n.language(lang):
        return i18n.t(template)


def topic_label(key: str, lang: str | None = None) -> str:
    """Название темы для человека: на языке `lang`, без него — на текущем;
    тема вне словаря — её ключ."""
    label = TOPIC_LABELS.get(key)
    return key if label is None else translated(label, lang)


def failed_message(failed: Failed) -> str:
    """Текст `Failed` для человека на текущем языке (`FAILED_TEXT` в нём —
    русский шаблон-признак)."""
    if failed.message == FAILED_TEXT:
        return i18n.t(FAILED_TEXT)
    return failed.message


def top_up_question(key: str, lang: str = "ru") -> str:
    """Вопрос добора темы `key` для промпта раскладки (язык прогона)."""
    return _prompt_texts(lang)["top_up"].format(label=topic_label(key, lang))


_SCHEMA = """\
{"items": [{"prefix": "FR", "body": "...", "ref": "new-1", "traces": ["G-01"],
"priority": "Must", "preference": "...", "acceptance": "...", "target": null},
{"prefix": "Q", "body": "...", "ref": "q-1", "owner_role": "analyst"}],
"ask": null}
"""
# значение `category` в примере — слово словаря гейта (первая обязательная)
_V13_SCHEMA = """\
{"items": [{"prefix": "FR", "body": "...", "ref": "new-1", "traces": ["G-01"],
"priority": "Must", "preference": "...", "acceptance": "...", "target": null},
{"prefix": "NFR", "body": "...", "category": ["perf"], "preference": "...",
"acceptance": "...", "target": null},
{"prefix": "P", "body": "...", "owns": ["process"]},
{"prefix": "Q", "body": "...", "ref": "q-1", "owner_role": "analyst"}],
"translations": [{"words": "...", "category": "CATEGORY", "constraint": ["new-1"],
"assumption": null}],
"ask": null}
""".replace("CATEGORY", REQUIRED_CATEGORIES[0])


def _v13_rules(lang: str = "ru") -> str:
    """Правила полей контракта v1.3 — вставка промпта фрейма заказчика."""
    return prompt_template("structure_v13", lang).format(
        domains=", ".join(OWNER_DOMAINS),
        categories=", ".join(_row_category_note(c, lang) for c in _ROW_CATEGORIES),
        kinds="/".join(sorted(CONSTRAINT_PREFIXES)),
    )


def _row_category_note(category: str, lang: str) -> str:
    """Категория таблицы для промпта: слово словаря гейта (оно и есть
    значение `category`); не по-русски — с переводом в скобках."""
    shown = translated(category, lang)
    return category if shown == category else f"{category} ({shown})"


def parse_items(raw: str) -> tuple[list[dict[str, Any]], str | None]:
    """Первый JSON-объект из вывода агента → (пункты, уточнение).

    Пункт нормализуется: строки обрезаются, пустые поля выбрасываются,
    `traces` всегда список, `priority` приводится к написанию брифа;
    необязательный `id` (обновление действующего пункта) и `ref` сохраняются,
    прочие ключи
    отбрасываются. Нарушение схемы — `FormError`.
    """
    doc = first_json_object(raw)
    items = doc.get("items")
    if not isinstance(items, list):
        raise FormError(i18n.t('поле "items" должно быть списком'))
    ask = doc.get("ask")
    if ask is not None and not isinstance(ask, str):
        raise FormError(i18n.t('поле "ask" должно быть строкой или null'))
    parsed = [_parse_item(item, n) for n, item in enumerate(items, 1)]
    return parsed, (ask or "").strip() or None


def first_json_object(raw: str) -> dict[str, Any]:
    """Первый JSON-объект в тексте (ограды ``` и проза вокруг допустимы)."""
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", raw):
        try:
            obj, _ = decoder.raw_decode(raw, match.start())
        except ValueError:
            continue
        if isinstance(obj, dict):
            return obj
    raise FormError(i18n.t("в ответе нет JSON-объекта"))


def _parse_item(item: Any, n: int) -> dict[str, Any]:
    """Один пункт агента → нормализованный словарь."""
    if not isinstance(item, dict):
        raise FormError(i18n.t("пункт {n} не объект").format(n=n))
    out: dict[str, Any] = {}
    for key in ("prefix", "body"):
        value = item.get(key)
        if not isinstance(value, str) or not value.strip():
            raise FormError(
                i18n.t('пункт {n}: нужно непустое строковое поле "{key}"').format(
                    n=n, key=key
                )
            )
        out[key] = value.strip()
    traces = item.get("traces") or []
    if not isinstance(traces, list) or not all(isinstance(t, str) for t in traces):
        raise FormError(
            i18n.t('пункт {n}: "traces" должен быть списком строк').format(n=n)
        )
    out["traces"] = [t.strip() for t in traces]
    for key in (*_TEXT_FIELDS, "ref", "id"):
        value = item.get(key)
        if value is None:
            continue
        if not isinstance(value, str):
            raise FormError(
                i18n.t('пункт {n}: поле "{key}" должно быть строкой или null').format(
                    n=n, key=key
                )
            )
        if value.strip():
            out[key] = value.strip()
    for key, prefixes in _LIST_FIELDS.items():
        words = _word_list(item.get(key), i18n.t("пункт {n}").format(n=n), key)
        if words and out["prefix"] in prefixes:
            out[key] = words  # v1.3: category у NFR, owns у P и Q
    if "priority" in out:
        out["priority"] = _canonical_priority(out["priority"], n)
    if out["prefix"] != RESEARCH_PREFIX:
        out.pop("owner_role", None)  # роль исследователя — только у Q
    elif "id" not in out:
        out["blocking"] = False  # v1.2: Q исследования гейт не держит
    return out


def _word_list(value: Any, where: str, key: str) -> list[str]:
    """Список слов: строка через запятую или список строк (пустые — прочь)."""
    if value is None:
        return []
    if isinstance(value, str):
        value = value.split(",")
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise FormError(
            i18n.t('{where}: "{key}" — список строк или строка через запятую').format(
                where=where, key=key
            )
        )
    return [v.strip() for v in value if v.strip()]


def parse_translations(raw: str) -> list[dict[str, Any]]:
    """Строки translation table (`translations`) из JSON ответа агента.

    Нет ключа — `[]`. Строка нормализуется: `words`, `category` (строчными),
    `constraint` (список), `assumption` (строка или None); ключи
    `confirmer`/`due` сохраняются, чтобы `translation_errors` их назвал.
    Нарушение схемы — `FormError`.
    """
    rows = first_json_object(raw).get("translations")
    if rows is None:
        return []
    if not isinstance(rows, list):
        raise FormError(i18n.t('поле "translations" должно быть списком'))
    return [_parse_row(row, n) for n, row in enumerate(rows, 1)]


def _parse_row(row: Any, n: int) -> dict[str, Any]:
    """Одна строка таблицы агента → нормализованный словарь."""
    where = i18n.t("строка таблицы {n}").format(n=n)
    if not isinstance(row, dict):
        raise FormError(i18n.t("{where} не объект").format(where=where))
    out: dict[str, Any] = {}
    for key in ("words", "category", "assumption"):
        value = row.get(key)
        if value is not None and not isinstance(value, str):
            raise FormError(
                i18n.t('{where}: поле "{key}" должно быть строкой или null').format(
                    where=where, key=key
                )
            )
        out[key] = (value or "").strip()
    out["category"] = out["category"].lower()
    out["constraint"] = _word_list(row.get("constraint"), where, "constraint")
    out["assumption"] = out["assumption"] or None
    out.update({k: row[k] for k in _HUMAN_COLUMNS if k in row})
    return out


def translation_errors(
    rows: list[dict[str, Any]], items: list[dict[str, Any]], view: SessionView
) -> list[str]:
    """Нарушения формы строк таблицы — повтор агента: только фрейм
    заказчика, непустые слова, категория из словаря, constraint — id
    записанных FR/NFR/CON/OUT или ref нового пункта такого префикса, нет «|»
    и перевода строки в ячейках, нет столбцов человека (confirmer, due)."""
    if rows and view.frame != V13_FRAME:
        return [i18n.t("translations бывают только в интервью заказчика — убери их")]
    targets = {e.id for e in view.entries if _prefix_of(e.id) in CONSTRAINT_PREFIXES}
    targets |= {
        i["ref"] for i in items if "ref" in i and i["prefix"] in CONSTRAINT_PREFIXES
    }
    errors: list[str] = []
    for n, row in enumerate(rows, 1):
        where = i18n.t("строка таблицы {n}").format(n=n)
        errors += _row_errors(row, where, targets)
    return errors


def _row_errors(row: dict[str, Any], where: str, targets: set[str]) -> list[str]:
    """Нарушения одной строки таблицы (см. `translation_errors`)."""
    errors = []
    if not row["words"]:
        errors.append(
            i18n.t("{where}: words — слова человека дословно, не пусто").format(
                where=where
            )
        )
    if row["category"] not in TRANSLATION_CATEGORIES:
        errors.append(
            i18n.t("{where}: категория «{category}» не из {allowed}").format(
                where=where,
                category=row["category"],
                allowed=", ".join(_ROW_CATEGORIES),
            )
        )
    kinds = "/".join(sorted(CONSTRAINT_PREFIXES))
    if not row["constraint"]:
        errors.append(
            i18n.t("{where}: constraint — список id {kinds} или ref нового").format(
                where=where, kinds=kinds
            )
        )
    errors += [
        i18n.t("{where}: constraint → {ref}, такого пункта {kinds} нет").format(
            where=where, ref=c, kinds=kinds
        )
        for c in row["constraint"]
        if c not in targets
    ]
    cells = [row["words"], row["category"], row["assumption"] or ""]
    if any(b in cell for cell in [*cells, *row["constraint"]] for b in _CELL_BREAKERS):
        errors.append(
            i18n.t("{where}: в ячейках не бывает «|» и перевода строки").format(
                where=where
            )
        )
    errors += [
        i18n.t("{where}: {key} пишет только человек — убери это поле").format(
            where=where, key=key
        )
        for key in _HUMAN_COLUMNS
        if key in row
    ]
    return errors


def _canonical_priority(value: str, n: int) -> str:
    """Приоритет без учёта регистра → написание брифа."""
    for canon in PRIORITIES:
        if value.lower() == canon.lower():
            return canon
    raise FormError(
        i18n.t("пункт {n}: priority «{value}» не из {allowed}").format(
            n=n, value=value, allowed=", ".join(PRIORITIES)
        )
    )


def form_errors(items: list[dict[str, Any]], view: SessionView) -> list[str]:
    """Нарушения формы, которые исправляет агент: префикс, ref, traces, id,
    роль и ссылки на `Q` (GC-09, GC-17)."""
    allowed = {**view.prefixes(), RESEARCH_PREFIX: "open_questions"}
    known = {e.id for e in view.entries}
    refs = [i["ref"] for i in items if "ref" in i]
    errors = [
        i18n.t("ref «{ref}» повторяется или похож на id").format(ref=r)
        for r in _bad_refs(refs, known)
    ]
    errors += _id_errors(items, known)
    for n, item in enumerate(items, 1):
        if item["prefix"] not in allowed:
            errors.append(
                i18n.t(
                    "пункт {n}: префикс {prefix} недопустим (можно: {allowed})"
                ).format(n=n, prefix=item["prefix"], allowed=", ".join(allowed))
            )
        errors += [
            i18n.t("пункт {n}: traces → {ref}, такого пункта нет").format(n=n, ref=t)
            for t in item.get("traces", [])
            if t not in known and t not in refs
        ]
    q_refs = {i["ref"] for i in items if "ref" in i and i["prefix"] == RESEARCH_PREFIX}
    for n, item in enumerate(items, 1):
        errors += _research_errors(item, n, known, q_refs, set(refs))
        errors += _v13_field_errors(item, n)
    return errors


def _v13_field_errors(item: dict[str, Any], n: int) -> list[str]:
    """category NFR — строчные латинские слова; owns — из доменов владельцев."""
    errors = []
    bad = [c for c in item.get("category", []) if not _CATEGORY_RE.match(c)]
    if bad:
        errors.append(
            i18n.t(
                "пункт {n}: category {bad} — строчные латинские слова (perf, cost, …)"
            ).format(n=n, bad=", ".join(bad))
        )
    bad = [d for d in item.get("owns", []) if d not in OWNER_DOMAINS]
    if bad:
        errors.append(
            i18n.t("пункт {n}: owns {bad} — только {allowed}").format(
                n=n, bad=", ".join(bad), allowed=", ".join(OWNER_DOMAINS)
            )
        )
    return errors


def _research_errors(
    item: dict[str, Any], n: int, known: set[str], q_refs: set[str], refs: set[str]
) -> list[str]:
    """Q — с ролью исследователя; ссылки FR/NFR/M (GC-17): Q-NN — на
    записанный Q, ref — на Q этого же ответа; в preference id не бывает."""
    if item["prefix"] == RESEARCH_PREFIX:
        if item.get("owner_role") in RESEARCH_ROLES:
            return []
        return [
            i18n.t("пункт {n}: у Q owner_role — одно из {allowed}").format(
                n=n, allowed=", ".join(RESEARCH_ROLES)
            )
        ]
    if item["prefix"] not in _REFERRING:
        return []
    text = " ".join(str(item.get(key, "")) for key in _REF_TEXT)
    errors = [
        i18n.t(
            "пункт {n}: ссылка на {ref}, но такого Q нет — заведи Q в этом ответе "
            "и сошлись на его ref"
        ).format(n=n, ref=ref)
        for ref in dict.fromkeys(_Q_REF_RE.findall(text))
        if ref not in known
    ]
    errors += [
        i18n.t(
            "пункт {n}: «{ref}» — не ref пункта Q этого ответа; ссылайся только "
            "на ref заведённого здесь Q"
        ).format(n=n, ref=ref)
        for ref in dict.fromkeys(_ref_pattern(refs).findall(text))
        if ref not in q_refs
    ]
    errors += [
        i18n.t(
            "пункт {n}: preference — дословные слова человека, id {ref} в них "
            "быть не может; ссылку пиши в критерии"
        ).format(n=n, ref=ref)
        for ref in dict.fromkeys(_Q_REF_RE.findall(item.get("preference", "")))
    ]
    return errors


def _ref_pattern(refs: set[str]) -> re.Pattern[str]:
    """Отдельно стоящий ref: форма ref Q (`q-1`) или ровно ref пункта этого
    ответа; прочие «слово-число» (utf-8, iso-8601) — обычный текст."""
    alts = [_REF_SHAPE, *map(re.escape, sorted(refs, key=len, reverse=True))]
    return re.compile(r"(?<![\w-])(" + "|".join(alts) + r")(?![\w-])")


def criterion_errors(items: list[dict[str, Any]], view: SessionView) -> list[str]:
    """FR без acceptance, NFR без acceptance/target (итог с прежней записью
    для обновления) — повтор агента: критерий — его гипотеза (GC-08, v1.2).
    Вызывать после `form_errors` без ошибок (id обновлений действующие)."""
    errors = []
    for n, item in enumerate(items, 1):
        whole = _merged(item, view) if "id" in item else item
        if _criterion_missing(whole):
            errors.append(
                i18n.t(
                    "пункт {n}: у {prefix} нет критерия — напиши сам "
                    "гипотезу acceptance/target по словам человека (не спрашивай "
                    "его); не хватает числа — заведи Q и сошлись на его ref"
                ).format(n=n, prefix=item["prefix"])
            )
    return errors


def _criterion_missing(item: dict[str, Any]) -> bool:
    """FR без acceptance; NFR без acceptance и target."""
    if item["prefix"] == "FR":
        return "acceptance" not in item
    return item["prefix"] == "NFR" and not ({"acceptance", "target"} & item.keys())


def _id_errors(items: list[dict[str, Any]], known: set[str]) -> list[str]:
    """`id` пункта — только действующий пункт того же префикса, без повторов."""
    ids = [i["id"] for i in items if "id" in i]
    errors = [
        i18n.t("id «{eid}» повторяется").format(eid=i)
        for i in sorted(set(ids))
        if ids.count(i) > 1
    ]
    for n, item in enumerate(items, 1):
        eid = item.get("id")
        if eid is None:
            continue
        if eid not in known:
            errors.append(
                i18n.t("пункт {n}: id «{eid}» нет среди записанных пунктов").format(
                    n=n, eid=eid
                )
            )
        elif _prefix_of(eid) != item["prefix"]:
            errors.append(
                i18n.t("пункт {n}: префикс {prefix} не совпадает с {eid}").format(
                    n=n, prefix=item["prefix"], eid=eid
                )
            )
    return errors


def _bad_refs(refs: list[str], known: set[str]) -> list[str]:
    """Повторяющиеся ref и ref в форме id (их не отличить от ссылки на пункт)."""
    seen: set[str] = set()
    bad = []
    for ref in refs:
        if ref in seen or ref in known or _ID_RE.match(ref):
            bad.append(ref)
        seen.add(ref)
    return bad


def validate(
    items: list[dict[str, Any]],
    q: Question,
    view: SessionView,
    *,
    criterion: bool = True,
) -> list[str]:
    """Смысловые дыры по правилам брифа — уточнения для человека (без id).

    Пункт с префиксом темы требуется, только пока тема не покрыта: на
    следующие вопросы покрытой темы ответ может и не дать нового пункта.
    `criterion=False` — без дыры критерия (интервью: её не спрашивают у
    человека, критерий предложит починка GC-08)."""
    gaps = []
    prefix = _required_prefix(q, view)
    uncovered = q.coverage_key not in view.covered()
    if prefix and uncovered and not any(i["prefix"] == prefix for i in items):
        gaps.append(
            i18n.t("Не понял из ответа {label}. {question}").format(
                label=topic_label(q.coverage_key), question=q.text
            )
        )
    targets = _trace_prefixes(items)
    for item in items:
        gaps += _item_gaps(item, targets(item), criterion)
    return gaps


def _item_gaps(
    item: dict[str, Any], traced: set[str], criterion: bool = True
) -> list[str]:
    """Недостающие поля пункта (GC-06…GC-08, GC-13).

    Критерий и значение (GC-08) у человека не спрашиваются: это перевод
    агента, недостающее число — `Q` исследования (контракт v1.2). Его
    отсутствие названо без вопроса — для `dfl correct`; в интервью оно
    раньше ловится `criterion_errors`."""
    body, prefix = item["body"], item["prefix"]
    gaps = []
    if criterion and _criterion_missing(item):
        gaps.append(
            i18n.t(
                "Не задано, как проверить «{body}» — критерий предложит агент."
            ).format(body=body)
        )
    if prefix == "FR":
        if not traced & {"G", "J"}:
            gaps.append(
                i18n.t("Какой цели или задаче служит «{body}»?").format(body=body)
            )
        if "priority" not in item:
            gaps.append(
                i18n.t(
                    "Насколько важно «{body}»: обязательно, желательно, "
                    "можно позже или не делаем?"
                ).format(body=body)
            )
    elif prefix == "M" and "G" not in traced:
        gaps.append(i18n.t("Какую цель измеряет «{body}»?").format(body=body))
    elif prefix == "IF" and "S" not in traced:
        gaps.append(i18n.t("К какой системе относится «{body}»?").format(body=body))
    elif prefix == "AP" and not traced & {"S", "CON"}:
        gaps.append(
            i18n.t("Какую систему или какое ограничение затрагивает «{body}»?").format(
                body=body
            )
        )
    return gaps


def _trace_prefixes(
    items: list[dict[str, Any]],
) -> Callable[[dict[str, Any]], set[str]]:
    """Префиксы, на которые ведут traces пункта (ref → префикс нового пункта)."""
    by_ref = {i["ref"]: i["prefix"] for i in items if "ref" in i}

    def prefixes(item: dict[str, Any]) -> set[str]:
        return {by_ref.get(t) or _prefix_of(t) for t in item.get("traces", [])}

    return prefixes


def to_payload(
    text: str,
    items: list[dict[str, Any]],
    view: SessionView,
    rows: list[dict[str, Any]] | None = None,
) -> str:
    """YAML ответа: `text` дословно, `entries` с назначенными id и
    `translations` (если есть `rows`).

    Новому пункту — следующий номер префикса после всех объявленных в сессии,
    по порядку пунктов; пункт с `id` (обновление) — прежняя запись держателя
    с полями пункта, id прежний; `ref` в traces и в `constraint` строк
    таблицы заменяется назначенным id. Строка таблицы — ровно
    `words, category, constraint, assumption`.
    """
    ids = _assign_ids(items, view)
    by_ref = {i["ref"]: ids[n] for n, i in enumerate(items) if "ref" in i}
    q_refs = {r: eid for r, eid in by_ref.items() if _prefix_of(eid) == RESEARCH_PREFIX}
    entries = [
        _entry(
            _with_q_ids(item, q_refs),
            ids[n],
            by_ref,
            view.entry_record(ids[n]) if "id" in item else {},
        )
        for n, item in enumerate(items)
    ]
    doc: dict[str, Any] = {"text": text}
    if entries:
        doc["entries"] = entries
    if rows:
        doc["translations"] = [_translation(row, by_ref) for row in rows]
    return yaml.safe_dump(doc, allow_unicode=True, sort_keys=False)


def _translation(row: dict[str, Any], by_ref: dict[str, str]) -> dict[str, Any]:
    """Строка таблицы → строка `translations` (ref → назначенный id)."""
    return {
        "words": row["words"],
        "category": row["category"],
        "constraint": [by_ref.get(c, c) for c in row["constraint"]],
        "assumption": row["assumption"],
    }


def _with_q_ids(item: dict[str, Any], q_refs: dict[str, str]) -> dict[str, Any]:
    """ref нового Q в тексте пункта → назначенный id (`q-1` → `Q-01`)."""
    if not q_refs:
        return item
    pattern = re.compile(
        r"(?<![\w-])(" + "|".join(map(re.escape, q_refs)) + r")(?![\w-])"
    )
    out = dict(item)
    for key in _REF_TEXT:
        if key in out:
            out[key] = pattern.sub(lambda m: q_refs[m.group(1)], out[key])
    return out


def _assign_ids(items: list[dict[str, Any]], view: SessionView) -> list[str]:
    """id по порядку пунктов; внутри ответа номера префикса растут;
    обновление сохраняет свой id."""
    taken: dict[str, int] = {}
    ids = []
    for item in items:
        if "id" in item:
            ids.append(item["id"])
            continue
        prefix = item["prefix"]
        if prefix not in taken:
            taken[prefix] = int(view.next_id(prefix).rsplit("-", 1)[1])
        ids.append(f"{prefix}-{taken[prefix]:02d}")
        taken[prefix] += 1
    return ids


def _entry(
    item: dict[str, Any], eid: str, by_ref: dict[str, str], old: dict[str, Any]
) -> dict[str, Any]:
    """Пункт → запись `entries` поверх прежней записи `old` (пустые поля
    опущены)."""
    entry = merge_entry({**old, "id": eid}, item)
    if "traces" in entry:
        entry["traces"] = [by_ref.get(t, t) for t in entry["traces"]]
    return entry


def merge_entry(old: dict[str, Any], item: dict[str, Any]) -> dict[str, Any]:
    """Прежняя запись с полями пункта: body; traces и поля — если есть
    (id и неизвестные dfl поля прежней записи сохраняются)."""
    new = dict(old)
    new["body"] = item["body"]
    if item.get("traces"):
        new["traces"] = item["traces"]
    for key, name in _ENTRY_FIELDS:
        if key in item:
            new[name] = item[key]
    return new


def entry_as_item(entry: dict[str, Any]) -> dict[str, Any]:
    """Запись ответа → пункт в формате раскладки (для проверки полей)."""
    item: dict[str, Any] = {
        "prefix": _prefix_of(str(entry["id"])),
        "body": entry["body"],
        "traces": list(entry.get("traces") or []),
    }
    for key, name in _ENTRY_FIELDS:
        if entry.get(name):
            item[key] = entry[name]
    return item


def _merged(item: dict[str, Any], view: SessionView) -> dict[str, Any]:
    """Обновление действующего пункта → пункт со слитыми полями (id и ref
    сохраняются): проверка и YAML видят итог, а не только присланное."""
    merged = entry_as_item(merge_entry(view.entry_record(item["id"]), item))
    merged["id"] = item["id"]
    if "ref" in item:
        merged["ref"] = item["ref"]
    return merged


def _topic_note(prefix: str, topics: dict[str, str], lang: str = "ru") -> str:
    """`тема goals` для пункта темы; `исследование` для открытого Q."""
    texts = _prompt_texts(lang)
    if prefix == RESEARCH_PREFIX:
        return texts["research"]
    return texts["topic"].format(key=topics.get(prefix, "?"))


def _fields_note(fields: dict[str, Any]) -> str:
    """` (Priority: Must; traces: G-01)` — поля пункта для промпта."""
    parts = [
        f"{k}: {', '.join(map(str, v)) if isinstance(v, list) else v}"
        for k, v in fields.items()
    ]
    return f" ({'; '.join(parts)})" if parts else ""


def _required_prefix(q: Question, view: SessionView) -> str | None:
    """Префикс, покрывающий тему вопроса (None — тема без префикса)."""
    return {**view.required, **view.optional}.get(q.coverage_key)


def _prefix_of(eid: str) -> str:
    """Префикс id (`FR-01` → `FR`)."""
    return eid.rsplit("-", 1)[0]


def claude_agent(model: str) -> Agent:
    """Агент на `claude -p`: без инструментов, `--safe-mode`, промпт в stdin.
    Пока агент думает — живая строка `… думаю · ММ:СС` (терминал).

    Сбой запуска, таймаут или ненулевой код — `AgentUnavailable` с причиной
    (первая строка stderr или ошибки), не повтор.
    """
    argv = ["claude", "-p", "--safe-mode", "--tools", "",
            "--model", model, "--output-format", "text"]  # fmt: skip

    def agent(prompt: str) -> str:
        try:
            done = run_progress.thinking(
                lambda: subprocess.run(
                    argv,
                    input=prompt,
                    capture_output=True,
                    text=True,
                    timeout=AGENT_TIMEOUT,
                    check=False,
                ),
                line=i18n.t(run_progress.THINKING),
            )
        except subprocess.TimeoutExpired as exc:
            raise AgentUnavailable(
                i18n.t("нет ответа за {timeout} с").format(timeout=AGENT_TIMEOUT)
            ) from exc
        except OSError as exc:
            raise AgentUnavailable(_first_line(str(exc)) or repr(exc)) from exc
        if done.returncode != 0:
            reason = _first_line(done.stderr or "")
            raise AgentUnavailable(
                reason or i18n.t("код {code}").format(code=done.returncode)
            )
        return done.stdout

    return agent


def _first_line(text: str) -> str:
    """Первая непустая строка текста (причина для человека)."""
    return next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
