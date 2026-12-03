"""Исключения полноты каталога, группа «командный путь» (#769, срез 2).

Русские литералы модулей группы, которые не сообщения `dfl`. Длинные тексты
(промпты, таблицы пар по языку) берутся из самих модулей: запись следует за
константой, а удалённая константа роняет импорт — список не гниёт.
"""

from __future__ import annotations

from collections.abc import Iterable

from lite import dfl, edge_triage, interview_chat, owner_review, pending, runlog
from lite.personal import brief, check, flow, interviewer, nodes, tasks

Entries = dict[tuple[str, str], tuple[str, str]]


def _each(rel: str, cls: str, reason: str, literals: Iterable[str]) -> Entries:
    """Одна причина на несколько литералов файла `rel`."""
    return {(rel, literal): (cls, reason) for literal in literals}


_FOLD = "буквы «ё»/«е» в нормализации ответа перед сравнением — не текст"
_AGREE = (
    "слово согласия вопроса об удалении/понижении/правке: принимается в обоих "
    "режимах вместе с английским (`AGREE_EN`)"
)

EXCEPTIONS_CMD: Entries = {
    # --- lite/dfl.py ---
    ("lite/dfl.py", dfl.INCOMPLETE_STOP_RE.pattern): (
        "neighbour-text",
        (
            "причина стопа, которую пишет `governance.runner` («… вернул 10/11»): "
            "по ней узнаётся неполное интервью"
        ),
    ),
    ("lite/dfl.py", dfl._NO_FINDINGS["ru"]): (
        "agent-prompt",
        (
            "«замечаний нет» в промпте правки автора; английский вариант — "
            '`_NO_FINDINGS["en"]`, выбирается языком прогона'
        ),
    ),
    # --- lite/pending.py ---
    **_each(
        "lite/pending.py",
        "answer-word",
        "слово вердикта ручной проверки; английские `passed`/`failed`/`passed "
        "with caveat` принимаются в обоих режимах (`VERDICT_WORDS`)",
        ("выполнено", "не выполнено", "с оговоркой", "принять с оговоркой"),
    ),
    **_each(
        "lite/pending.py",
        "answer-word",
        "слово «этап готов»/согласия; английские `next`/`yes`/`ok`/`done` "
        "принимаются в обоих режимах",
        ("дальше", "да", "ок"),
    ),
    **_each(
        "lite/pending.py",
        "answer-word",
        "префикс свободного ответа по узлу; английские `own:`/`disagree:` "
        "принимаются в обоих режимах (`EDGE_*_PREFIXES`)",
        (pending.EDGE_OWN_PREFIX, pending.EDGE_DISAGREE_PREFIX),
    ),
    **_each(
        "lite/pending.py",
        "answer-word",
        "слово «оставить как было»; английские `keep`/`keep as it was` "
        "принимаются в обоих режимах (`CONFIRM_KEEP_WORDS`)",
        ("нет", "оставить", "оставить как было"),
    ),
    **_each("lite/pending.py", "answer-word", _AGREE, pending.AGREE_EN),
    ("lite/pending.py", pending.FIX_PREFIX.pattern): (
        "answer-word",
        (
            "префикс поправки на «Верно?»: в одном выражении русское «поправить» "
            "и английское `fix`"
        ),
    ),
    **_each("lite/pending.py", "technical", _FOLD, ("ё", "е")),
    # --- lite/review_pause.py ---
    **_each(
        "lite/review_pause.py",
        "answer-word",
        "слова ответа на вопрос паузы и варианты записанного вопроса: "
        "английские `yes`/`remove`/`drop`/`accept`/`keep` принимаются в обоих "
        "режимах, варианты английского прогона пишутся по-английски",
        ("да", "удалить", "снять", "принять", "оставить"),
    ),
    # --- lite/owner_review.py ---
    **_each(
        "lite/owner_review.py",
        "agent-prompt",
        "указание автору в промпте правки; английская пара — `KEEP_NOTE_EN`, "
        '`_REMARK["en"]`, `_BROKEN["en"]`, выбирается аргументом `lang`',
        (
            *owner_review.KEEP_NOTE.values(),
            owner_review._REMARK["ru"],
            owner_review._BROKEN["ru"],
        ),
    ),
    # --- lite/edge_resolve.py ---
    **_each(
        "lite/edge_resolve.py",
        "answer-word",
        "префикс свободного ответа по узлу и подпись решения в журнале; "
        "английские `own:`/`disagree:` принимаются в обоих режимах",
        ("своё:", "не согласен:"),
    ),
    ("lite/edge_resolve.py", "нет"): (
        "agent-prompt",
        (
            "«решений нет» в промпте переписывания узла; английская пара — "
            '`_NO_DECISIONS["en"]`, выбирается языком прогона'
        ),
    ),
    **_each("lite/edge_resolve.py", "technical", _FOLD, ("ё", "е")),
    # --- lite/edge_triage.py ---
    **_each(
        "lite/edge_triage.py",
        "agent-prompt",
        "промпт сортировки замечаний и его строки; английская пара в тех же "
        "таблицах, выбирается аргументом `lang` (`build_prompt`)",
        (
            edge_triage._LINE["ru"],
            edge_triage._DECIDED["ru"],
            edge_triage._NONE["ru"],
            edge_triage._TEMPLATES["ru"],
        ),
    ),
    # --- lite/interview_chat.py ---
    **_each(
        "lite/interview_chat.py",
        "answer-word",
        "слово пропуска вопроса; английские `skip`/`don't know` принимаются в "
        "обоих режимах (`SKIP_WORDS`)",
        ("пропустить", "не знаю"),
    ),
    **_each(
        "lite/interview_chat.py",
        "agent-prompt",
        "приписка к промпту раскладки после отказа discovery; английская пара "
        "в тех же таблицах, выбирается аргументом `lang` (`chat`)",
        (interview_chat._REFUSAL_NOTE["ru"], interview_chat._NO_REASON["ru"]),
    ),
    # --- lite/runlog.py ---
    ("lite/runlog.py", runlog.EXIT_PREFIX): (
        "read-back",
        (
            "последняя строка лога вызова: её разбирают `runlog._exit_code` и "
            "`lite.report`; лог переживает вызов и читается из другого окружения"
        ),
    ),
    # --- lite/personal/brief.py ---
    **_each(
        "lite/personal/brief.py",
        "run-language",
        "заголовки и метки файла брифа (`render_brief`); английская пара — "
        '`CONTEXT_LABELS_EN`, `OTHER_LABEL_EN`, `_HEADINGS["en"]`, выбирается '
        "языком прогона",
        (
            *(label for _key, label in brief.CONTEXT_LABELS),
            brief.OTHER_LABEL,
            *brief._HEADINGS["ru"].values(),
        ),
    ),
    **_each(
        "lite/personal/brief.py",
        "run-language",
        "проблемы брифа: уходят агенту репликой `check` и в раздел «Уточнить» "
        'файла брифа; английская пара — `_PROBLEMS["en"]`, по языку прогона',
        brief._PROBLEMS["ru"].values(),
    ),
    **_each(
        "lite/personal/brief.py",
        "agent-prompt",
        "ошибки формы брифа: уходят интервьюеру в повтор; английская пара — "
        '`_FORM_ERRORS["en"]`, выбирается аргументом `lang`',
        brief._FORM_ERRORS["ru"].values(),
    ),
    # --- lite/personal/check.py ---
    **_each(
        "lite/personal/check.py",
        "read-back",
        "метка узла декомпозиции, которую код читает обратно: в одном "
        "выражении русская и английская формы",
        (check._CRITERIA.pattern, check._CHECKS.pattern),
    ),
    **_each(
        "lite/personal/check.py",
        "run-language",
        "нарушение инварианта и «без причины» в итоге проверки узла; "
        "английская пара в тех же таблицах, выбирается языком прогона",
        (check._UNCOVERED["ru"], check._UNMET_NO_REASON["ru"]),
    ),
    # --- lite/personal/flow.py ---
    ("lite/personal/flow.py", flow.BRIEF_APPROVAL["how"]): (
        "read-back",
        (
            "запись журнала одобрений `approvals.jsonl`: файл переживает прогон, "
            "значение — отметка, а не сообщение"
        ),
    ),
    **_each(
        "lite/personal/flow.py",
        "agent-prompt",
        "строки промпта правки автора; английская пара в тех же таблицах, "
        "выбирается `run.language`",
        (flow._INVARIANT["ru"], flow._NONE["ru"]),
    ),
    **_each(
        "lite/personal/flow.py",
        "run-language",
        "тексты spec-PR и коммита спеки; английская пара — "
        '`_PR_TEXTS["en"]`, выбирается `run.language`',
        flow._PR_TEXTS["ru"].values(),
    ),
    # --- lite/personal/interviewer.py ---
    **_each(
        "lite/personal/interviewer.py",
        "agent-prompt",
        "тексты промпта интервьюера и ошибки протокола, уходящие ему в "
        "повтор; английская пара в тех же таблицах, выбирается `lang`",
        (
            interviewer.CAP_NOTE,
            *interviewer._SPEAKERS["ru"].values(),
            *interviewer._AGENT_SPEAKERS["ru"].values(),
            *interviewer._PROMPT_TEXTS["ru"].values(),
            *interviewer._FORM_ERRORS["ru"].values(),
        ),
    ),
    ("lite/personal/interviewer.py", interviewer.FIX_PREFIXES["ru"]): (
        "read-back",
        (
            "префикс правки в журнале интервью `interview.jsonl`; пишется на "
            'языке прогона (английская пара — `FIX_PREFIXES["en"]`)'
        ),
    ),
    **_each(
        "lite/personal/interviewer.py",
        "answer-word",
        "слово ответа на «Верно?» и слово пропуска; английские `yes`/`ok`/"
        "`skip` принимаются в обоих режимах",
        ("да", "верно", "ок", "пропустить"),
    ),
    # --- lite/personal/nodes.py ---
    **_each(
        "lite/personal/nodes.py",
        "agent-prompt",
        "разделы промпта автора узла, которые добавляет код; английская пара "
        '— `_TEXTS["en"]`, выбирается языком прогона',
        nodes._TEXTS["ru"].values(),
    ),
    # --- lite/personal/tasks.py ---
    ("lite/personal/tasks.py", tasks._DRAFT_SENTENCE): (
        "neighbour-text",
        (
            "строка шапки `governance.task_bridge`, которую личный путь ищет в "
            "готовом tasks.md и заменяет"
        ),
    ),
    ("lite/personal/tasks.py", tasks._PERSONAL_SENTENCE): (
        "run-language",
        (
            "строка шапки tasks.md личного пути; английская пара — "
            "`_PERSONAL_SENTENCE_EN`, выбирается `run.language`"
        ),
    ),
}
