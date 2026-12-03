"""Русские литералы `lite/`, которые не сообщения `dfl` (#769, срез 2).

Тест полноты (`tests/test_lite_i18n.py`) требует, чтобы каждый строковый
литерал с кириллицей вне докстрингов в `lite/**/*.py` был ключом каталога
или записью `EXCEPTIONS`.
"""

from __future__ import annotations

from tests.lite_i18n_exceptions_cmd import EXCEPTIONS_CMD
from tests.lite_i18n_exceptions_interview import EXCEPTIONS_INTERVIEW
from tests.lite_i18n_exceptions_repo import EXCEPTIONS_REPO

#: Классы исключений — из таблицы «What is not a message» дизайна среза 2.
CLASSES: frozenset[str] = frozenset(
    {
        "answer-word",  # слово ответа человека: принимается в обоих режимах
        "agent-prompt",  # промпт агенту: вариант выбирается аргументом `lang`
        "text-heuristic",  # эвристика по тексту заказчика: основы слов
        "neighbour-text",  # текст соседа, с которым код сверяется
        "read-back",  # текст, который код читает обратно из своих файлов
        "technical",  # не человеческий текст: буквы в нормализации, маркеры
        # текст с парой по языку прогона в коде (не в каталоге): вариант
        # выбирает явный аргумент языка — заголовки артефактов, тексты PR
        "run-language",
    }
)

#: (файл от корня репо, литерал) -> (класс, причина). Запись, которой не
#: соответствует литерал в файле, роняет тест: список не гниёт.
#: Записи групп лежат в `tests/lite_i18n_exceptions_<группа>.py`.
EXCEPTIONS: dict[tuple[str, str], tuple[str, str]] = {
    **EXCEPTIONS_CMD,
    **EXCEPTIONS_INTERVIEW,
    **EXCEPTIONS_REPO,
}
