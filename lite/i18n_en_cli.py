"""Английский словарь `dfl`, группа «командная строка»: строки `--help`.

Вливается в `lite.i18n_en.EN`. Строки справки argparse форматирует через
`%`: знак `%` в переводе удваивается, как в русском шаблоне."""

from __future__ import annotations

EN_CLI: dict[str, str] = {
    "подробнее: -v подсказки, -vv состояние, -vvv всё как раньше": (
        "more detail: -v hints, -vv state, -vvv everything as before"
    ),
    "каталог репо цели": "directory of the target repo",
    "следующий шаг конвейера": "next step of the pipeline",
    "тема нового прогона": "subject of a new run",
    "тип проекта (без него — вопрос)": "project type (without it — a question)",
    (
        "этапы с паузой на просмотр: через запятую, all или none "
        "(без него — из конфига); только для нового прогона"
    ): (
        "stages with a review pause: comma-separated, all or none "
        "(without it — from the config); only for a new run"
    ),
    (
        "язык вывода нового прогона: ru или en (без него — DFL_LANG, "
        "иначе ru); продолжение — на языке прогона"
    ): (
        "output language of a new run: ru or en (without it — DFL_LANG, "
        "otherwise ru); a continued run keeps its own language"
    ),
    "ответ на вопрос интервью и dfl run": (
        "answer the interview question, then dfl run"
    ),
    "YAML-файл ответа (text: и entries:); без него — интервью разговором": (
        "YAML answer file (text: and entries:); without it — the interview "
        "as a conversation"
    ),
    "id вопроса (по умолчанию — текущий)": "question id (default — the current one)",
    "заменить уже данный ответ на вопрос --question": (
        "replace the answer already given to the question --question"
    ),
    (
        "JSON-раскладка ответа скила (text и items) на ждущий вопрос "
        "интервью; только с --id"
    ): (
        "JSON layout of the skill's answer (text and items) to the waiting "
        "interview question; only with --id"
    ),
    "id ждущего вопроса из dfl pending (с --items)": (
        "id of the waiting question from dfl pending (with --items)"
    ),
    "тема конвейера, если их несколько": (
        "subject of the pipeline, if there are several"
    ),
    "бросить незаконченный конвейер": "abandon the unfinished pipeline",
    "что собрано в интервью": "what the interview has collected",
    "состояние как JSON": "the state as JSON",
    "поправить собранное текстом": "correct the collected items with text",
    "поправка, например: не раз в неделю, а в месяц": (
        "the correction, for example: not once a week but once a month"
    ),
    "вопрос, на котором прогон ждёт ответа": ("the question the run is waiting on"),
    "запись как JSON": "the record as JSON",
    (
        "ответ на ждущий вопрос: review, remarks-confirm, edge, manual, "
        "brief-confirm (затем dfl run)"
    ): (
        "answer the waiting question: review, remarks-confirm, edge, manual, "
        "brief-confirm (then dfl run)"
    ),
    "id вопроса из dfl pending": "question id from dfl pending",
    "текст ответа": "text of the answer",
    "файл с текстом ответа": "file with the text of the answer",
    "реплика разговора личного прогона в журнал интервью": (
        "a line of the personal run's conversation, into the interview journal"
    ),
    "текст реплики": "text of the line",
    "вариант ответа (у agent)": "an answer option (for agent)",
    "сдать бриф личного прогона (затем dfl reply)": (
        "submit the brief of the personal run (then dfl reply)"
    ),
    "JSON-файл с брифом": "JSON file with the brief",
    (
        "принять бриф как есть: функции без критерия и все замечания "
        "проверки уйдут в «Уточнить»"
    ): (
        "accept the brief as it is: functions without a criterion and all "
        "remarks of the check go to “To clarify”"
    ),
    "прогоны репо и что дальше": "runs of the repo and what is next",
    "PR с шаблонами DarkFactory в репо": (
        "a PR with the DarkFactory templates into the repo"
    ),
    "отчёт о последнем сбое — разработчикам (issue в devtools)": (
        "report on the last failure — to the developers (an issue in devtools)"
    ),
    "только показать, не отправлять": "only show, do not send",
    "хвост из лога вызова — с выводом git, gh и ревью": (
        "tail from the call log — with the output of git, gh and the review"
    ),
    "лог последнего вызова dfl": "log of the last dfl call",
    "N-й лог с конца (1 — последний)": "N-th log from the end (1 — the last one)",
}
