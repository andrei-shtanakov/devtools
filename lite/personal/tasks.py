"""`tasks.md` личного пути: рендер из декомпозиции без frontmatter."""

from __future__ import annotations

from governance import decomposition_guard, task_bridge
from lite.i18n import t
from lite.personal.check import split_decomposition
from lite.personal.state import PersonalRun

TASKS_PATH = "spec/{ws_id}-tasks.md"

# Literal of the shared header in `task_bridge._render_header` (concatenated
# across two string pieces there); keep in sync with it.
_DRAFT_SENTENCE = "Draft: исполнение только после человеческого approve."
_PERSONAL_SENTENCE = (
    "Личный путь: бриф одобрен владельцем в разговоре, задачи исполняются сразу."
)
# The same pair for an English run (devtools#769): the English header of
# `task_bridge._TEXTS["en"]["header_note"]`.
_DRAFT_SENTENCE_EN = "Draft: execution only after a human approve."
_PERSONAL_SENTENCE_EN = (
    "Personal path: the brief was approved by the owner in conversation, "
    "tasks run right away."
)


def _sentences(lang: str) -> tuple[str, str]:
    """Строка шапки про approve и её замена личного пути на языке `lang`."""
    if lang == "en":
        return _DRAFT_SENTENCE_EN, _PERSONAL_SENTENCE_EN
    return _DRAFT_SENTENCE, _PERSONAL_SENTENCE


def _strip_frontmatter(text: str) -> str:
    """Срезает ведущий блок `---…---` (Ruling 3: файл не управляемый)."""
    if not text.startswith("---\n"):
        return text
    end = text.find("\n---\n", 3)
    return text if end == -1 else text[end + 5 :].lstrip("\n")


def render_personal_tasks(
    run: PersonalRun,
    decomposition_text: str,
    design_text: str,
    generated_at: str,
) -> str:
    """tasks.md для spec-runner: 1 DT = 1 задача, без frontmatter; все
    человеческие строки — на языке прогона (`run.language`, #769)."""
    lang = run.language
    _, whole = split_decomposition(decomposition_text)
    scenarios = task_bridge.parse_behaviour(whole)
    dt_tasks, _ = decomposition_guard.parse_dt_tasks(whole)
    text = task_bridge.render_tasks_dt(
        run.ws_id,
        run.subject,
        f"{run.bundle_dir}/30-decomposition.md",
        scenarios,
        dt_tasks,
        generated_at,
        anchor_blob=None,
        design_text=design_text,
        lang=lang,
    )
    draft, personal = _sentences(lang)
    if draft not in text:
        raise RuntimeError(
            t("шапка task_bridge изменилась: строка про approve не найдена")
        )
    return _strip_frontmatter(text.replace(draft, personal))
