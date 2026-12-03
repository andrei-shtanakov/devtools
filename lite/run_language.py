"""Язык enterprise-прогона `dfl`: файл `dfl-language.json` в каталоге прогона.

Файлом владеет `lite/`: `governance.run_state` о нём не знает. Пишется один
раз — новому прогону, всегда явно (и `en`, язык по умолчанию); каталог без
файла — русский прогон (прогоны, начатые до #769 среза 2 и до смены
умолчания на `en`, сохраняют свой текст и id вопросов)."""

from __future__ import annotations

import json
import os
from pathlib import Path

from lite import i18n

FILE = "dfl-language.json"
KEY = "language"


def store(run_dir: Path, lang: str) -> None:
    """Запоминает язык прогона; уже записанный не меняется.

    Недопустимый язык — `i18n.LanguageError`, файл не создаётся."""
    if lang not in i18n.LANGS:
        raise i18n.LanguageError(lang)
    path = run_dir / FILE
    if path.exists():
        return
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({KEY: lang}) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read(run_dir: Path) -> tuple[str, bool]:
    """Язык прогона: (язык, испорчен ли файл). Файла нет — `ru`; не читается
    или в нём не `ru`/`en` — `ru` и `True` (предупреждает вызывающий)."""
    try:
        text = (run_dir / FILE).read_text(encoding="utf-8")
    except FileNotFoundError:
        return i18n.LEGACY_LANG, False
    except (OSError, ValueError):
        return i18n.LEGACY_LANG, True
    try:
        data = json.loads(text)
    except ValueError:
        return i18n.LEGACY_LANG, True
    if not isinstance(data, dict) or data.get(KEY) is None:
        return i18n.LEGACY_LANG, True
    return i18n.stored_language(data.get(KEY))


def load(run_dir: Path) -> str:
    """Язык прогона без признака порчи файла."""
    return read(run_dir)[0]
