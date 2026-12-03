"""Русские литералы `lite/`, которые не сообщения `dfl` (#769, срез 2).

Тест полноты (`tests/test_lite_i18n.py`) требует, чтобы каждый строковый
литерал с кириллицей вне докстрингов в `lite/**/*.py` был ключом каталога,
записью `EXCEPTIONS` или лежал в модуле из `PENDING_MODULES`.
"""

from __future__ import annotations

from tests.lite_i18n_exceptions_interview import EXCEPTIONS_INTERVIEW

#: Классы исключений — из таблицы «What is not a message» дизайна среза 2.
CLASSES: frozenset[str] = frozenset(
    {
        "answer-word",  # слово ответа человека: принимается в обоих режимах
        "agent-prompt",  # промпт агенту: вариант выбирается аргументом `lang`
        "text-heuristic",  # эвристика по тексту заказчика: основы слов
        "neighbour-text",  # текст соседа, с которым код сверяется
        "read-back",  # текст, который код читает обратно из своих файлов
        "technical",  # не человеческий текст: буквы в нормализации, маркеры
    }
)

#: (файл от корня репо, литерал) -> (класс, причина). Запись, которой не
#: соответствует литерал в файле, роняет тест: список не гниёт.
#: Записи групп лежат в `tests/lite_i18n_exceptions_<группа>.py`.
EXCEPTIONS: dict[tuple[str, str], tuple[str, str]] = {**EXCEPTIONS_INTERVIEW}

#: Модули, чьи литералы ещё не разобраны. Существует только на время среза:
#: каждый следующий PR убирает свои модули, последний удаляет список. Модуль
#: без непокрытых литералов в списке роняет тест — список обязан сокращаться.
PENDING_MODULES: frozenset[str] = frozenset(
    {
        "lite/dfl.py",
        "lite/edge_memory.py",
        "lite/edge_resolve.py",
        "lite/edge_triage.py",
        "lite/failure_log.py",
        "lite/init_repo.py",
        "lite/install.py",
        "lite/interview_chat.py",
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
        "lite/report.py",
        "lite/review_pause.py",
        "lite/runlog.py",
        "lite/stop_findings.py",
    }
)
