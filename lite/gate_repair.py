"""Починка брифа по находкам проверки (gate) после конца интервью.

Интервью кончилось, темы покрыты, а проверка брифа не прошла — `dfl` чинит
то, что можно спросить у человека или вывести из уже записанного:

- GC-08 «нет Acceptance» (FR, NFR) — гипотезу критерия (и `Q` исследования
  для недостающего числа) предлагает агент, человек подтверждает; иные слова
  человека — в `Preference` пункта, гипотеза по ним записывается без второго
  вопроса (контракт брифа v1.2; было — ответ дословно, devtools#753);
- GC-13 (IF без связи с системой S, AP без связи с S/CON) — связи
  предлагает агент по записанным пунктам, человек подтверждает (#755);
- GC-05 (Must-FR customer-брифа без вердикта реализуемости) — вопрос по
  каждой функции, вердикт — запись `X` с `target: FR-NN`: `resolved` —
  реализуемо как есть, `open` — расхождение словами инженера (#755);
- GC-18…GC-21 (контракт v1.3, только фрейм заказчика) — категории NFR,
  `perf`/`cost`, владельцы, таблица перевода, подтверждающий и срок
  допущений: шаги в `lite.gate_repair_v13` (#813), тексты вопросов — здесь.

Каждая правка — пересылка ответа держателя (`--supersede`) с прежними
записями. Что не починено (пропуск, отказ) — человеку число и подсказка.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

import yaml

from governance import interview as iv
from governance.discovery_contract import gate_check
from lite import i18n
from lite.interview_state import SessionView
from lite.output import say
from lite.structure import (
    Agent,
    AgentUnavailable,
    FormError,
    criterion_errors,
    first_json_object,
    form_errors,
    parse_items,
    prompt_template,
    retry_note,
    to_payload,
)

Ask = Callable[[str], str | None]  # ответ человека; `None` — пропуск
Send = Callable[[str, str], iv.DiscoveryReply]
Load = Callable[[str], SessionView]

NO_CRITERION_RE = re.compile(r"^GC-08 error \[([A-Z]+-\d+)\] нет \*\*Acceptance\*\*")
NO_SYSTEM_RE = re.compile(r"^GC-13 error \[((?:IF|AP)-\d+)\]")
NO_VERDICT_RE = re.compile(
    r"^GC-05 error \[coverage\.feasibility_review\] Must-требование (FR-\d+)"
)
# Согласие: первое слово — из YES_WORDS, остальные — из YES_TAIL («ок, давай»,
# «да, всё верно», «согласна, так и запишите»); регистр, пунктуация и «ё» —
# не важны. Иные слова — уточнение человека.
# Английские слова приняты в обоих режимах, рядом с русскими (#769): «yes»,
# «agreed», «ok, write it down», «yes, that's right». Только однозначные:
# «correct» первым словом нет («correct it» — просьба исправить).
YES_WORDS = frozenset({
    "да", "ок", "окей", "ok", "okay", "y", "yes", "верно", "согласен",
    "согласна", "согласны", "подходит", "годится", "ага", "угу", "конечно",
    "хорошо", "точно", "именно",
    "yep", "yeah", "agree", "agreed", "right", "sure", "fine", "exactly",
    "confirmed",
})  # fmt: skip
YES_TAIL = YES_WORDS | {
    "так", "все", "давай", "давайте", "и", "запиши", "запишите", "записывай",
    "записывайте", "пиши", "пишите", "можно",
    "that", "s", "is", "it", "all", "so", "and", "correct", "write", "down",
    "record", "go", "ahead", "please", "do", "this", "then",
}  # fmt: skip
# Голое отрицание или отмахивание («нет», «не так», «нет, не то») — как «нет».
NO_WORDS = frozenset({"нет", "не", "no", "n", "nope", "not"})
NO_TAIL = NO_WORDS | {"так", "то", "это", "that", "this", "it", "so", "quite"}
Q_ID_RE = re.compile(r"\bQ-\d+\b")
FEASIBILITY_KEY = "feasibility_review"

CRITERIA_INTRO = (
    "интервью окончено, но бриф не прошёл проверку: у пунктов ниже нет "
    "способа проверить, что они выполнены — предлагаю, как проверять"
)
CRITERIA_CONFIRM = (
    "«{body}»: проверка — {hypothesis}. Так? («да» — записать; иначе скажите "
    "своими словами, что имелось в виду; «пропустить»)"
)
TRACES_INTRO = (
    "бриф не прошёл проверку: интерфейсы и архитектурные предпочтения должны "
    "быть связаны с системами (или ограничениями); предлагаю связи:"
)
TRACES_NOTE = "Связи с системами уточнены."
#: заметки в тексте ответа держателя (их же пишет `dfl answer --items`)
CRITERION_NOTE = "Критерий для «{body}»: {shown}"
WORDS_NOTE = "Уточнение к «{body}»: {words}"
#: вердикт «да» по Must-функции — тело записи `X`
FEASIBLE = "реализуемо как есть"
TRACES_CONFIRM = "Записать так? («да» — записать, «пропустить» — оставить)"
VERDICT_INTRO = (
    "бриф не прошёл проверку: по каждой обязательной функции из брифа "
    "заказчика нужен вердикт инженера"
)
VERDICT_HINT = (
    "реализуемо как есть? «да» — да; иначе — что не так и как реалистично "
    "(«пропустить» — оставить)"
)
WORDS_ASK = "скажите своими словами, что имелось в виду («пропустить» — оставить)"
WORDS_KEPT = "ваши слова записаны, критерий предложит следующий dfl run"
# --- GC-18…GC-21 (v1.3): тексты вопросов (их же берёт путь без терминала) ---
CATEGORY_ASK = (
    "«{body}»: категория — {hypothesis}? («да» — так; иначе: скорость, "
    "стоимость, безопасность, доступность, регламент, вред людям, качество; "
    "«пропустить»)"
)
CATEGORY_ASK_OPEN = (
    "«{body}»: какая категория? (скорость, стоимость, безопасность, "
    "доступность, регламент, вред людям, качество; «пропустить»)"
)
OWNER_ASK = (
    "Кто отвечает за {label}? (имя или роль; «неизвестно» — запишу открытым "
    "вопросом; «пропустить»)"
)
NUMERIC_ASK = "{question} («неизвестно» — заведу вопрос исследования; «пропустить»)"
TABLE_ASK = (
    "Что заказчик говорил о том, что система должна «{category}»? "
    "(«пропустить» — оставить)"
)
CONFIRM_INTRO = (
    "бриф не прошёл проверку: у допущений перевода нет подтверждающего и "
    "срока; допущения:"
)
CONFIRM_ASK = (
    "Кто подтвердит наши допущения и к какой дате? (например: «владелец "
    "продукта, 2026-12-01»; «пропустить»)"
)
V13_FINDING_RE = re.compile(r"^GC-(?:18|19|20|21) ")
GATE_LEFT = (
    "не исправлено пунктов: {n} — бриф не пройдёт проверку; dfl run спросит снова"
)
#: вставки кода в промпты починки по языку прогона
_PROMPT_TEXTS = {
    "ru": {
        "redo": (
            "\nЧеловек отклонил прежнюю гипотезу и уточнил: «{words}» — переведи "
            "именно это.\n"
        ),
        "field_fr": "acceptance",
        "field_any": "acceptance или target",
        "no_fields": "(нет)",
        "none": "- (нет)",
    },
    "en": {
        "redo": (
            "\nThe person rejected the previous hypothesis and clarified: "
            "“{words}” — translate exactly this.\n"
        ),
        "field_fr": "acceptance",
        "field_any": "acceptance or target",
        "no_fields": "(none)",
        "none": "- (none)",
    },
}


def repair(
    findings: list[Any],
    session: str,
    *,
    ask: Ask,
    agent: Agent,
    resend: Send,
    load: Load,
    upstream: Callable[[], str],
    lang: str = "ru",
) -> None:
    """Починить по находкам `findings` всё, что умеем; итог — человеку.
    `lang` — язык промптов агенту (язык прогона)."""
    lines = [str(f) for f in findings]
    left = _fill_criteria(
        _ids(NO_CRITERION_RE, lines), session, ask, agent, resend, load, lang
    )
    left += _fill_traces(
        _ids(NO_SYSTEM_RE, lines), session, ask, agent, resend, load, lang
    )
    left += _fill_verdicts(
        _ids(NO_VERDICT_RE, lines), session, ask, resend, load, upstream
    )
    if any(V13_FINDING_RE.match(line) for line in lines):
        # ленивый импорт: `brief_v13` сам берёт `_agrees` отсюда
        from lite import gate_repair_v13

        left += gate_repair_v13.repair_v13(
            lines, session, ask=ask, agent=agent, resend=resend, load=load, lang=lang
        )
    if left:
        say(i18n.t(GATE_LEFT).format(n=left))


def appended(held: dict[str, Any], payload: str) -> str:
    """Ответ держателя + новый: текст через пустую строку, записи — прежние
    (с заменой по id) и новые."""
    new = yaml.safe_load(payload)
    out = dict(held)
    out["text"] = "\n\n".join(t for t in (held.get("text"), new["text"]) if t)
    fresh = {e["id"]: e for e in new.get("entries") or []}
    entries = [fresh.pop(e.get("id"), e) for e in held.get("entries") or []]
    entries += fresh.values()
    out.pop("entries", None)
    if entries:
        out["entries"] = entries
    rows = _merged_rows(held.get("translations"), new.get("translations"))
    if rows:
        out["translations"] = rows
    return yaml.safe_dump(out, allow_unicode=True, sort_keys=False)


def _merged_rows(old: Any, new: Any) -> list[dict[str, Any]]:
    """Строки таблицы: прежние, затем новые; та же пара (`words`,
    `constraint`) — заменяется новой."""

    def key(row: dict[str, Any]) -> tuple[Any, ...]:
        return row.get("words"), tuple(row.get("constraint") or ())

    merged = {key(r): r for r in old or []}
    merged.update({key(r): r for r in new or []})
    return list(merged.values())


def topic_holder(view: SessionView, key: str) -> str | None:
    """Держатель новых записей темы `key`: последний отвеченный вопрос этой
    темы, иначе последний отвеченный; ответов нет — `None`."""
    answered = list(view.answers)
    own = [q for q in answered if view.asked.get(q) == key]
    return (own or answered or [None])[-1]


def row_holder(view: SessionView, row: dict[str, Any]) -> str | None:
    """Держатель строки таблицы: ответ, где записан первый пункт строки."""
    constraint = row.get("constraint") or []
    return view.holders.get(str(constraint[0])) if constraint else None


def _ids(pattern: re.Pattern[str], findings: list[str]) -> list[str]:
    """id из находок по образцу, без повторов, в порядке находок."""
    found = (pattern.match(f) for f in findings)
    return list(dict.fromkeys(m.group(1) for m in found if m))


def _resent(
    qid: str, text: str, entries: list[dict[str, Any]], view: SessionView, resend: Send
) -> bool:
    """Переслать ответ держателя `qid` с записями `entries`; отказ — причина
    человеку, `False`."""
    payload = yaml.safe_dump(
        {"text": text, "entries": entries}, allow_unicode=True, sort_keys=False
    )
    return resent_payload(qid, payload, view, resend)


def resent_payload(qid: str, payload: str, view: SessionView, resend: Send) -> bool:
    """Переслать ответ держателя `qid`, дополненный YAML-ответом `payload`
    (`appended`); отказ — причина человеку, `False`."""
    reply = resend(qid, appended(view.held_answer(qid), payload))
    if reply.code not in (1, 2):
        return True
    reason = reply.envelope.get("operation", {}).get("reason", "") or i18n.t("отказ")
    say(i18n.t("не записано: {reason}").format(reason=reason))
    return False


# --- GC-08: критерий проверки ---


def _fill_criteria(
    eids: list[str],
    session: str,
    ask: Ask,
    agent: Agent,
    resend: Send,
    load: Load,
    lang: str = "ru",
) -> int:
    """Пункты без критерия: гипотезу предлагает агент, человек подтверждает.
    Возвращает число неисправленных."""
    if not eids:
        return 0
    say(i18n.t(CRITERIA_INTRO))
    fixed = [
        _fill_criterion(eid, load(session), ask, agent, resend, lang) for eid in eids
    ]
    return fixed.count(False)


def _fill_criterion(
    eid: str,
    view: SessionView,
    ask: Ask,
    agent: Agent,
    resend: Send,
    lang: str = "ru",
) -> bool:
    """Один пункт: «да» — гипотеза записана; иные слова — в `Preference`,
    гипотеза по ним записана без второго вопроса (не вышла — записаны только
    слова, пункт не исправлен); пропуск или сбой агента — не исправлен
    (вопроса «как проверить» нет: критерий — перевод агента)."""
    qid = view.holders.get(eid)
    if qid is None:
        return False
    record = view.entry_record(eid)
    first = _proposed_criterion(eid, qid, view, agent, None, lang)
    if first is None:
        return False
    entries, shown, research = first
    question = i18n.t(CRITERIA_CONFIRM).format(body=record["body"], hypothesis=shown)
    answer = _confirmation(ask(question), ask)
    if answer is None:
        return False
    if answer is True:
        note = i18n.t(CRITERION_NOTE).format(body=record["body"], shown=shown)
        return _resent(qid, note, entries, view, resend)
    words = _without_ids(answer, research)
    note = i18n.t(WORDS_NOTE).format(body=record["body"], words=words)
    second = _proposed_criterion(eid, qid, view, agent, words, lang)
    if second is None:
        kept = {**record, "Preference": _preference(record, words)}
        if _resent(qid, note, [kept], view, resend):
            say(i18n.t(WORDS_KEPT))
        return False
    entries, shown, _research = second
    if not _resent(qid, note, entries, view, resend):
        return False
    say(
        i18n.t("записано: «{body}»: проверка — {shown}").format(
            body=record["body"], shown=shown
        )
    )
    return True


def _confirmation(
    answer: str | None, ask: Ask, again: bool = True
) -> bool | str | None:
    """Ответ на гипотезу: `True` — согласие («Да.», «согласен», «ок, давай»),
    строка — слова человека, `None` — пропуск. Голое «нет», «не так», ответ
    без букв — один раз попросить слов (сам ответ в `Preference` не пишется)."""
    if answer is None:
        return None
    if _agrees(answer):
        return True
    tokens = _tokens(answer)
    if not tokens or (tokens[0] in NO_WORDS and set(tokens) <= NO_TAIL):
        return _confirmation(ask(i18n.t(WORDS_ASK)), ask, False) if again else None
    return answer.strip()


def _tokens(answer: str) -> list[str]:
    """Слова ответа: без регистра и пунктуации, «ё» как «е» (цифры — слова)."""
    return re.findall(r"[^\W_]+", answer.casefold().replace("ё", "е"))


def _agrees(answer: str) -> bool:
    """Обычное согласие («да», «согласен», «ок, давай», «да, всё верно»)."""
    tokens = _tokens(answer)
    return bool(tokens) and tokens[0] in YES_WORDS and set(tokens) <= YES_TAIL


def _without_ids(words: str, research: dict[str, str]) -> str:
    """Id `Q-NN` в словах человека → «текст исследования» (неизвестный —
    выброшен): в `Preference` висячий id завалил бы GC-17."""
    out = Q_ID_RE.sub(
        lambda m: f"«{research[m.group(0)]}»" if m.group(0) in research else "",
        words,
    )
    return re.sub(r"[ \t]{2,}", " ", out).strip()


def _preference(record: dict[str, Any], words: str) -> str:
    """Прежнее предпочтение пункта и новые слова человека."""
    return "; ".join(p for p in (record.get("Preference"), words) if p)


def _proposed_criterion(
    eid: str,
    qid: str,
    view: SessionView,
    agent: Agent,
    words: str | None,
    lang: str = "ru",
) -> tuple[list[dict[str, Any]], str, dict[str, str]] | None:
    """Гипотеза агента → (записи: пункт и новые `Q`; гипотеза для человека —
    без id; {id: текст} исследований). Слова человека `words` дописываются в
    `Preference`. Нарушение формы — один повтор агента; сбой — причина
    человеку, `None`."""
    record = view.entry_record(eid)
    if words is not None:
        record["Preference"] = _preference(record, words)
    said = view.held_answer(qid).get("text", "")
    prompt = _criterion_prompt(record, view, said, words, lang)
    try:
        try:
            items = _criterion_items(eid, record, view, agent(prompt))
        except FormError as exc:
            retry = f"{prompt}\n\n{retry_note(str(exc), lang)}"
            items = _criterion_items(eid, record, view, agent(retry))
    except (AgentUnavailable, FormError) as exc:
        say(
            i18n.t("критерий для «{body}» не предложен: {reason}").format(
                body=record["body"], reason=exc
            )
        )
        return None
    own, *fresh = yaml.safe_load(to_payload("", items, view))["entries"]
    for q in fresh:
        say(i18n.t("  найти: {body}").format(body=q["body"]))
    shown, research = shown_hypothesis(own, fresh, view)
    return [own, *fresh], shown, research


def shown_hypothesis(
    own: dict[str, Any], fresh: list[dict[str, Any]], view: SessionView
) -> tuple[str, dict[str, str]]:
    """Гипотеза записи `own` для человека — id `Q` заменены их текстом — и
    {id: текст} исследований (прежних и новых `fresh`)."""
    research = {e.id: e.body for e in view.entries if _prefix(e.id) == "Q"}
    research.update((q["id"], q["body"]) for q in fresh)
    hypothesis = "; ".join(own[k] for k in ("Acceptance", "Target") if own.get(k))
    shown = Q_ID_RE.sub(
        lambda m: f"«{research.get(m.group(0), i18n.t('значение исследования'))}»",
        hypothesis,
    )
    return shown, research


def _criterion_items(
    eid: str, record: dict[str, Any], view: SessionView, raw: str
) -> list[dict[str, Any]]:
    """Ответ агента → пункты раскладки: обновление `eid` (только критерий;
    body, важность — прежние, предпочтение — из `record`) и новые `Q`, на
    которые критерий ссылается. Иное — `FormError`."""
    items, _ask = parse_items(raw)
    own = [i for i in items if i.get("id") == eid]
    fresh = [i for i in items if i.get("id") != eid]
    if len(own) != 1 or any(i["prefix"] != "Q" or "id" in i for i in fresh):
        raise FormError(
            i18n.t("нужен ровно пункт {eid} и, при нужде, новые Q").format(eid=eid)
        )
    kept = {k: own[0][k] for k in ("acceptance", "target") if k in own[0]}
    if record.get("Preference"):
        kept["preference"] = record["Preference"]
    item = {"id": eid, "prefix": own[0]["prefix"], "body": record["body"],
            "traces": [], **kept}  # fmt: skip
    errors = form_errors([item, *fresh], view) or criterion_errors([item], view)
    criterion = " ".join(kept.get(k, "") for k in ("acceptance", "target"))
    errors += [
        i18n.t(
            "Q «{body}» не упомянут в критерии — сошлись на его ref или убери"
        ).format(body=q["body"])
        for q in fresh
        if not _mentions(criterion, q.get("ref"))
    ]
    if errors:
        raise FormError("; ".join(errors))
    return [item, *fresh]


def _mentions(text: str, ref: str | None) -> bool:
    """Отдельно стоящий `ref` в тексте."""
    if not ref:
        return False
    return re.search(rf"(?<![\w-]){re.escape(ref)}(?![\w-])", text) is not None


def _criterion_prompt(
    record: dict[str, Any],
    view: SessionView,
    said: str,
    words: str | None,
    lang: str = "ru",
) -> str:
    """Промпт агента: пункт, слова держащего ответа и уточнение человека,
    известные `Q` (шаблон `prompts/criterion.md` на языке `lang`)."""
    texts = _PROMPT_TEXTS.get(lang, _PROMPT_TEXTS["ru"])
    eid = str(record["id"])
    fields = "; ".join(
        f"{k}: {v}" for k, v in record.items() if k not in ("id", "body")
    )
    research = "\n".join(
        f"- {e.id}: {e.body}" for e in view.entries if _prefix(e.id) == "Q"
    )
    return prompt_template("criterion", lang).format(
        eid=eid,
        body=record["body"],
        fields=fields or texts["no_fields"],
        said=said,
        redo=texts["redo"].format(words=words) if words else "",
        prefix=_prefix(eid),
        field=texts["field_fr" if _prefix(eid) == "FR" else "field_any"],
        research=research or texts["none"],
    )


# --- GC-13: связи IF → S, AP → S/CON ---

_TRACE_TARGETS = {"IF": ("S",), "AP": ("S", "CON")}


def _fill_traces(
    eids: list[str],
    session: str,
    ask: Ask,
    agent: Agent,
    resend: Send,
    load: Load,
    lang: str = "ru",
) -> int:
    """Связи пунктов с системами: предлагает агент, подтверждает человек."""
    if not eids:
        return 0
    view = load(session)
    try:
        proposed = _proposed_traces(eids, view, agent, lang)
    except (AgentUnavailable, FormError) as exc:
        say(i18n.t("связи не предложены: {reason}").format(reason=exc))
        return len(eids)
    bodies = {e.id: e.body for e in view.entries}
    say(i18n.t(TRACES_INTRO))
    for eid, traces in proposed.items():
        say(f"  «{bodies[eid]}» → " + ", ".join(f"«{bodies[t]}»" for t in traces))
    answer = ask(i18n.t(TRACES_CONFIRM))
    if answer is None or not _agrees(answer):
        return len(eids)
    left = len(eids) - len(proposed)
    for qid, group in _by_holder(proposed, view).items():
        fresh = load(session)
        entries = [{**fresh.entry_record(e), "traces": proposed[e]} for e in group]
        if not _resent(qid, i18n.t(TRACES_NOTE), entries, fresh, resend):
            left += len(group)
    return left


def _proposed_traces(
    eids: list[str], view: SessionView, agent: Agent, lang: str = "ru"
) -> dict[str, list[str]]:
    """Ответ агента → {id: [цели]}; только допустимые цели, пустые выпадают.
    Агент не ответил JSON-объектом — `FormError`."""
    by_id = {e.id: e for e in view.entries}
    targets = [e for e in view.entries if _prefix(e.id) in ("S", "CON")]
    items = [by_id[eid] for eid in eids if eid in by_id]
    raw = first_json_object(agent(_traces_prompt(items, targets, lang)))
    links = raw.get("traces")
    if not isinstance(links, dict):
        raise FormError(i18n.t('нет объекта "traces"'))
    out: dict[str, list[str]] = {}
    for item in items:
        allowed = _TRACE_TARGETS[_prefix(item.id)]
        got = links.get(item.id)
        picked = [
            t
            for t in (got if isinstance(got, list) else [])
            if isinstance(t, str) and t in by_id and _prefix(t) in allowed
        ]
        if picked:
            out[item.id] = list(dict.fromkeys(picked))
    return out


def _traces_prompt(items: list[Any], targets: list[Any], lang: str = "ru") -> str:
    """Промпт агента: пункты IF/AP и кандидаты-цели S/CON (шаблон
    `prompts/traces.md` на языке `lang`)."""
    texts = _PROMPT_TEXTS.get(lang, _PROMPT_TEXTS["ru"])
    listed = "\n".join(f"- {e.id}: {e.body}" for e in items)
    known = "\n".join(f"- {e.id}: {e.body}" for e in targets)
    return prompt_template("traces", lang).format(
        listed=listed, known=known or texts["none"]
    )


def _by_holder(
    proposed: dict[str, list[str]], view: SessionView
) -> dict[str, list[str]]:
    """Пункты, сгруппированные по держащему их ответу (порядок сохранён)."""
    groups: dict[str, list[str]] = {}
    for eid in proposed:
        qid = view.holders.get(eid)
        if qid is not None:
            groups.setdefault(qid, []).append(eid)
    return groups


# --- GC-05: вердикт реализуемости по Must-FR ---


def _fill_verdicts(
    frs: list[str],
    session: str,
    ask: Ask,
    resend: Send,
    load: Load,
    upstream: Callable[[], str],
) -> int:
    """Вердикт по каждой Must-функции → запись `X` (`target`, `status`) в
    ответе на вопрос реализуемости (иначе — в последнем отвеченном)."""
    if not frs:
        return 0
    view = load(session)
    qid = _feasibility_holder(view)
    if qid is None:
        return len(frs)
    bodies = must_bodies(upstream())
    say(i18n.t(VERDICT_INTRO))
    number = int(view.next_id("X").rsplit("-", 1)[1])
    entries, notes = [], []
    for fr in frs:
        label = bodies.get(fr, fr)
        text = ask(f"{fr} «{label}» — {i18n.t(VERDICT_HINT)}")
        if text is None:
            continue
        entry = verdict_entry(fr, text, number)
        entries.append(entry)
        notes.append(entry["body"])
        number += 1
    if not entries:
        return len(frs)
    if not _resent(qid, "\n".join(notes), entries, view, resend):
        return len(frs)
    return len(frs) - len(entries)


def verdict_entry(fr: str, text: str, number: int) -> dict[str, Any]:
    """Запись `X-NN` вердикта по `fr`: согласие — `resolved` «реализуемо как
    есть», иначе — `open` со словами инженера."""
    ok = _agrees(text)
    verdict = i18n.t(FEASIBLE) if ok else text
    return {
        "id": f"X-{number:02d}",
        "body": f"{fr}: {verdict}",
        "target": fr,
        "status": "resolved" if ok else "open",
    }


def _feasibility_holder(view: SessionView) -> str | None:
    """Последний отвеченный вопрос реализуемости, иначе последний отвеченный."""
    return topic_holder(view, FEASIBILITY_KEY)


def must_bodies(text: str) -> dict[str, str]:
    """Текст customer-брифа → {FR-NN: формулировка} Must-функций."""
    _meta, body = gate_check.split_frontmatter(text)
    out = {}
    for entry in gate_check.parse_body(body):
        if entry.prefix == "FR" and entry.priority() == "Must":
            head = entry.lines[0] if entry.lines else ""
            out[entry.eid] = re.sub(r"^-\s*\*\*[A-Z]+-\d+\*\*\s*", "", head).strip()
    return out


def _prefix(eid: str) -> str:
    return eid.rsplit("-", 1)[0]
