"""Русские литералы `lite/`, которые не сообщения `dfl` (#769, срез 2).

Тест полноты (`tests/test_lite_i18n.py`) требует, чтобы каждый строковый
литерал с кириллицей вне докстрингов в `lite/**/*.py` был ключом каталога,
записью `EXCEPTIONS` или лежал в модуле из `PENDING_MODULES`.
"""

from __future__ import annotations

#: Классы исключений — из таблицы «What is not a message» дизайна среза 2.
CLASSES: frozenset[str] = frozenset(
    {
        "answer-word",  # слово ответа человека: принимается в обоих режимах
        "agent-prompt",  # промпт агенту: вариант выбирается аргументом `lang`
        "text-heuristic",  # эвристика по тексту заказчика: основы слов
        "neighbour-text",  # текст соседа, с которым код сверяется
        "read-back",  # текст, который код читает обратно из своих файлов
    }
)

#: (файл от корня репо, литерал) -> (класс, причина). Запись, которой не
#: соответствует литерал в файле, роняет тест: список не гниёт.
EXCEPTIONS: dict[tuple[str, str], tuple[str, str]] = {
    # --- группа «репо и установка» ---
    ("lite/report.py", "да"): (
        "answer-word",
        "ответ «да» на вопрос об отправке отчёта; y/yes принимаются в обоих режимах",
    ),
    ("lite/report.py", "д"): (
        "answer-word",
        "краткое «да» на вопрос об отправке отчёта; y/yes принимаются в обоих режимах",
    ),
    ("lite/failure_log.py", "  причина:"): (
        "read-back",
        (
            "строка блока отказа в хвосте вывода dfl; читается и английская "
            "(`CAUSE_PREFIXES`), запись сбоя переживает вызов"
        ),
    ),
    ("lite/failure_log.py", "подробно:"): (
        "read-back",
        (
            "строка-подсказка dfl в хвосте вывода: причиной не бывает; английская "
            "форма — в `ALL_HINT_PREFIXES`"
        ),
    ),
    ("lite/failure_log.py", "отчёт разработчикам:"): (
        "read-back",
        (
            "строка-подсказка dfl в хвосте вывода: причиной не бывает; английская "
            "форма — в `ALL_HINT_PREFIXES`"
        ),
    ),
    ("lite/failure_log.py", "дальше:"): (
        "read-back",
        (
            "строка-подсказка dfl в хвосте вывода: причиной не бывает; английская "
            "форма — в `ALL_HINT_PREFIXES`"
        ),
    ),
}

#: Модули, чьи литералы ещё не разобраны. Существует только на время среза:
#: каждый следующий PR убирает свои модули, последний удаляет список. Модуль
#: без непокрытых литералов в списке роняет тест — список обязан сокращаться.
PENDING_MODULES: frozenset[str] = frozenset(
    {
        "lite/brief_v13.py",
        "lite/dfl.py",
        "lite/edge_memory.py",
        "lite/edge_resolve.py",
        "lite/edge_triage.py",
        "lite/gate_repair.py",
        "lite/gate_repair_v13.py",
        "lite/interview_chat.py",
        "lite/interview_remote.py",
        "lite/interview_state.py",
        "lite/interview_view.py",
        "lite/output.py",
        "lite/owner_review.py",
        "lite/pending.py",
        "lite/personal/brief.py",
        "lite/personal/check.py",
        "lite/personal/flow.py",
        "lite/personal/interviewer.py",
        "lite/personal/nodes.py",
        "lite/personal/state.py",
        "lite/personal/tasks.py",
        "lite/pipeline.py",
        "lite/review_pause.py",
        "lite/runlog.py",
        "lite/structure.py",
    }
)
