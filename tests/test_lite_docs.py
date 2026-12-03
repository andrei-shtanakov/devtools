"""Памятка «DarkFactory для коллег» не расходится с кодом режима test.

Каждая проверка идёт по обоим файлам: русскому и английскому (`lang`).
Английский файл сверяется с тем, что `dfl` печатает по-английски: шаблон
берётся из каталога (`_tr`), а не выдумывается в тесте."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

from governance import df_config, pr_checks
from lite import i18n, i18n_en, runlog

ROOT = Path(__file__).resolve().parents[1]
LANGS = ("ru", "en")
LINKS = {
    "ru": "docs/darkfactory-for-colleagues.md",
    "en": "docs/darkfactory-for-colleagues.en.md",
}
DOCS = {lang: ROOT / link for lang, link in LINKS.items()}
#: раздел только английского файла: выбор языка (в русском он не нужен)
EN_ONLY_HEADINGS = ("## Output language",)
#: русский вывод, который английский файл цитирует как есть: текст печатает
#: `governance/` или пишет скил — перевода в каталоге `dfl` у него нет
RUSSIAN_IN_BOTH = (
    pr_checks.NO_CHECKS_TEST,
    "вопрос <id>",
    "принято предложение: …",
    "Решение заказчика: … Причина: …",
    "пункт правил ребра … не оценён — повторите проверку",
    "ребро … без блокирующих замечаний — поправьте узел по замечаниям",
    "проверка ребра … не состоялась (ERROR) — повторите проверку",
)
#: то же, но русский файл этого не цитирует: строка лога и слова гейта discovery
GATE_CATEGORIES = (
    "делать",
    "не делать",
    "стоить",
    "доказывать",
    "данные",
    "приёмка",
    "эксплуатация",
    "передача",
)
RUSSIAN_IN_EN_ONLY = (
    f"{runlog.EXIT_PREFIX}N",
    ", ".join(f"`{word}`" for word in GATE_CATEGORIES),
)
_CYRILLIC = re.compile(r"[Ѐ-ӿ]+")
_FENCE = "```"


@pytest.fixture(params=LANGS)
def lang(request: pytest.FixtureRequest) -> str:
    return request.param


def _doc(lang: str) -> str:
    return DOCS[lang].read_text(encoding="utf-8")


def _flat(lang: str) -> str:
    return " ".join(_doc(lang).split())


def _tr(lang: str, template: str) -> str:
    """Шаблон так, как `dfl` печатает его на языке `lang`.

    Для `en` шаблон обязан быть в каталоге: иначе английский файл цитировал бы
    вывод, которого `dfl` не печатает."""
    if lang == "ru":
        return template
    assert template in i18n_en.EN, template
    with i18n.language("en"):
        return i18n.t(template)


def test_doc_quotes_every_test_relaxation(lang: str) -> None:
    text = _doc(lang)
    for item in df_config.TEST_RELAXATIONS:
        assert _tr(lang, item) in text, item


def test_doc_names_every_component(lang: str) -> None:
    comps = tomllib.loads(
        (ROOT / "lite" / "components.toml").read_text(encoding="utf-8")
    )
    text = _doc(lang)
    for name in comps["repos"]:
        assert name in text, name


def test_doc_has_commands_and_honest_sections(lang: str) -> None:
    text = _doc(lang)
    sandbox = {"ru": "песочниц", "en": "sandbox"}[lang]
    for needle in (
        "dfl run",
        "dfl status",
        "dfl init-repo",
        "dfl log",
        "DFL_VERBOSITY",
        "install.sh",
        "проверок нет (test)",  # пометку пишет раннер: по-русски в обоих файлах
        sandbox,
        "criteria-close",
    ):
        assert needle in text, needle


def test_doc_answer_loop_abandon_and_stops(lang: str) -> None:
    text = _doc(lang)
    needles = {
        "ru": (
            "## Интервью: как отвечать",
            "## Бросить конвейер: `dfl abandon`",
            "конвейер после прогона остановился",
            "сначала dfl init-repo, смержите его",
            'поставьте `mode = "test"` в `~/.config/darkfactory/config.toml`',
        ),
        "en": (
            "## Interview: how to answer",
            "## Abandoning a pipeline: `dfl abandon`",
            "pipeline stopped after the run",
            "first dfl init-repo, merge its",
            'set `mode = "test"` in `~/.config/darkfactory/config.toml`',
        ),
    }[lang]
    common = (
        "dfl answer --file answer.yaml",
        "text: |",
        "dfl abandon",
        "governance-runs-abandoned",
    )
    for needle in (*needles, *common):
        assert needle in text, needle
    # прежние советы: «завершите» без способа и «переустановите» ради режима
    for stale in {
        "ru": ("Завершите их", "переустановите"),
        "en": ("Complete them", "reinstall"),
    }[lang]:
        assert stale not in text, stale


@pytest.mark.parametrize("readme", ["README.md", "README_FULL.md"])
def test_readme_links_doc(lang: str, readme: str) -> None:
    assert LINKS[lang] in (ROOT / readme).read_text(encoding="utf-8")


def test_docs_link_each_other(lang: str) -> None:
    other = LINKS["en" if lang == "ru" else "ru"].removeprefix("docs/")
    assert f"]({other})" in _doc(lang)


def test_doc_quotes_dfl_hints_verbatim(lang: str) -> None:
    from lite import dfl, pipeline

    flat = _flat(lang)
    for hint in (dfl.ANSWER_HINT, pipeline.CHAIN_STOPPED_HINT):
        assert " ".join(_tr(lang, hint).split()) in flat, hint


def test_doc_names_non_actions_ci_limit(lang: str) -> None:
    text = _doc(lang)
    for needle in ("GitHub Actions", {"ru": "2 минут", "en": "2 minutes"}[lang]):
        assert needle in text, needle


def test_doc_interview_chat_final_review(lang: str) -> None:
    """Финальное ревью: Ctrl-C, добор тем, обновление пунктов, отказ correct
    после конца интервью, честная цена и отказ без claude в терминале."""
    from lite import dfl

    flat = _flat(lang)
    words = {
        "ru": (
            "Не хватает:",
            "как минимум один платный вызов",
            "агент работает",
            "уже записанный пункт",
            "«прервано»",
            "один платный вызов",
            "или без `harness.author = claude` разговора нет",
        ),
        "en": (
            "Missing:",
            "at least one paid call",
            "the agent is working",
            "an item already recorded",
            f"“{_tr(lang, dfl.INTERRUPTED)}”",
            "one paid call",
            "or without `harness.author = claude` there is no conversation",
        ),
    }[lang]
    *quoted, paid, hint_only = words
    for hint in (
        _tr(lang, dfl.CHAT_STOPPED),
        _tr(lang, dfl.CHAT_HARNESS_REFUSAL),
        _tr(lang, dfl.INTERVIEW_COMPLETED_REFUSAL),
        *quoted,
    ):
        assert " ".join(hint.split()) in flat, hint
    assert flat.count(paid) == flat.count(quoted[1]), paid
    # без claude в терминале — отказ, а не только подсказка (как без tty)
    assert hint_only not in flat


def test_doc_quotes_output_levels_lines(lang: str) -> None:
    from lite import dfl

    text = _doc(lang)
    count = len(df_config.TEST_RELAXATIONS)
    assert _tr(lang, dfl.LOG_HINT) in text
    assert _tr(lang, dfl.REPORT_HINT) in text
    assert _tr(lang, "логов нет") in text
    relaxed = {"ru": r"ослаблено (\d+) проверок", "en": r"(\d+) checks relaxed"}[lang]
    assert set(re.findall(relaxed, text)) == {str(count)}
    if lang == "en":
        assert dfl.BANNER_LINE_EN.format(count=count) in text
        brief = _tr(lang, "бриф ждёт вашего мержа: {url} — после мержа снова dfl run")
        url = "https://github.com/<owner>/<repo>/pull/7"
        assert brief.format(url=url) in text
        stopped = _tr(lang, "прогон {run_id} остановлен: {first}")
        reason = "<reason from stop-reason.txt>"
        assert stopped.format(run_id="<id>", first=reason) in text
        return
    assert "режим test: ослаблено " in text
    assert f"{count} проверок — список: dfl status -v" in text
    assert "бриф ждёт вашего мержа: " in text
    assert "после мержа снова dfl run" in text
    assert "остановлен: " in text
    source = Path(dfl.__file__).read_text(encoding="utf-8")
    for line in ("бриф ждёт вашего мержа: ", "остановлен: ", '"логов нет"'):
        assert line in source, line


# --- два файла не расходятся молча -----------------------------------------


def _blocks(lang: str) -> list[tuple[str, list[str]]]:
    """Блоки кода файла по порядку: (метка после ```, строки блока)."""
    blocks: list[tuple[str, list[str]]] = []
    inside = False
    for raw in _doc(lang).splitlines():
        line = raw.strip()
        if line.startswith(_FENCE):
            inside = not inside
            if inside:
                blocks.append((line.removeprefix(_FENCE), []))
        elif inside:
            blocks[-1][1].append(line)
    assert not inside, "незакрытый блок кода"
    return blocks


def _headings(lang: str) -> list[str]:
    """Заголовки файла по порядку (строки `#…` вне блоков кода)."""
    found: list[str] = []
    inside = False
    for line in _doc(lang).splitlines():
        if line.strip().startswith(_FENCE):
            inside = not inside
        elif not inside and re.match(r"#+ ", line):
            found.append(line)
    return found


def _command(line: str) -> str:
    """Строка `sh`-блока без того, что вправе отличаться между языками:
    текст в кавычках, имя в `<…>`, комментарий и выбор языка."""
    line = re.sub(r"'[^']*'", "'…'", line)
    line = re.sub(r"(^|\s)#.*$", "", line)
    line = line.replace("DFL_LANG=en ", "").replace(" --lang en", "")
    line = re.sub(r"<[^>]*>", "<>", line)
    return " ".join(line.split())


def _commands(lines: list[str]) -> list[str]:
    return [c for c in map(_command, lines) if c]


def test_docs_have_the_same_headings() -> None:
    levels = {
        lang: [h.split(" ", 1)[0] for h in _headings(lang) if h not in EN_ONLY_HEADINGS]
        for lang in LANGS
    }
    assert levels["en"] == levels["ru"]
    for heading in EN_ONLY_HEADINGS:
        assert heading in _headings("en"), heading


def test_docs_have_the_same_code_blocks() -> None:
    ru, en = _blocks("ru"), _blocks("en")
    assert [kind for kind, _ in en] == [kind for kind, _ in ru]
    for (kind, ru_lines), (_, en_lines) in zip(ru, en, strict=True):
        if kind == "sh":
            assert _commands(en_lines) == _commands(ru_lines)
        else:  # пример вывода или файла: тот же размер, текст — по языку
            assert len(en_lines) == len(ru_lines), en_lines


def test_doc_anchors_resolve(lang: str) -> None:
    slugs = {
        re.sub(r"[^\w\- ]", "", h.lstrip("# ").lower()).replace(" ", "-")
        for h in _headings(lang)
    }
    anchors = re.findall(r"\]\(#([^)]+)\)", _doc(lang))
    assert anchors, "в памятке есть ссылки на свои разделы"
    for anchor in anchors:
        assert anchor in slugs, anchor


def test_english_doc_russian_is_only_quoted_output() -> None:
    """Кириллица в английском файле — только названный русский вывод; общий
    с русским файлом цитируется теми же словами."""
    ru, en = _flat("ru"), _flat("en")
    rest = en
    for quote in RUSSIAN_IN_BOTH + RUSSIAN_IN_EN_ONLY:
        assert quote in en, quote
        rest = rest.replace(quote, "")
    for quote in RUSSIAN_IN_BOTH:
        assert quote in ru, quote
    assert _CYRILLIC.findall(rest) == []
