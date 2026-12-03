"""Ядро каталога строк `dfl` и язык прогона (#769)."""

from __future__ import annotations

import ast
import json
import string
from pathlib import Path

import pytest

from governance import run_state as rs
from lite import dfl, i18n, i18n_en
from lite.personal import state
from tests.lite_i18n_exceptions import CLASSES, EXCEPTIONS

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _clean():
    i18n.set_language("ru")
    i18n.reset_misses()
    yield
    i18n.set_language("ru")
    i18n.reset_misses()


def test_t_returns_template_in_ru(monkeypatch):
    monkeypatch.setitem(i18n_en.EN, "Привет", "Hello")
    assert i18n.t("Привет") == "Привет"
    assert i18n.misses() == frozenset()


def test_t_translates_in_en(monkeypatch):
    monkeypatch.setitem(i18n_en.EN, "Привет, {name}", "Hello, {name}")
    with i18n.language("en"):
        assert i18n.t("Привет, {name}") == "Hello, {name}"
    assert i18n.misses() == frozenset()


def test_t_records_miss_in_en():
    with i18n.language("en"):
        assert i18n.t("Нет перевода") == "Нет перевода"
        assert i18n.t("plain ascii") == "plain ascii"
    assert i18n.misses() == frozenset({"Нет перевода"})
    i18n.reset_misses()
    assert i18n.misses() == frozenset()


def test_language_context_restores():
    with i18n.language("en"):
        assert i18n.current() == "en"
    assert i18n.current() == "ru"
    with pytest.raises(RuntimeError), i18n.language("en"):
        raise RuntimeError
    assert i18n.current() == "ru"


def test_resolve_order():
    assert i18n.resolve("en", {"DFL_LANG": "ru"}, None) == "en"
    assert i18n.resolve(None, {"DFL_LANG": "en"}, None) == "en"
    assert i18n.resolve(None, {}, "en") == "en"
    assert i18n.resolve(None, {}, None) == "en"
    assert i18n.resolve(None, {}, "ru") == "ru"
    assert i18n.resolve("en", {"DFL_LANG": "en"}, "de") == "ru"  # плохой stored
    assert i18n.resolve("ru", {}, "en") == "en"


def test_resolve_rejects_bad_flag_and_env():
    with pytest.raises(i18n.LanguageError):
        i18n.resolve("de", {}, None)
    with pytest.raises(i18n.LanguageError):
        i18n.resolve(None, {"DFL_LANG": "xx"}, None)
    with pytest.raises(i18n.LanguageError):
        i18n.resolve("de", {}, "en")


def test_stored_language_bad_value():
    assert i18n.stored_language("de") == ("ru", True)
    assert i18n.stored_language(None) == ("ru", False)
    assert i18n.stored_language("en") == ("en", False)
    assert i18n.resolve(None, {}, "de") == "ru"


def _names(template: str) -> set[str]:
    return {n for _, n, _, _ in string.Formatter().parse(template) if n is not None}


def test_catalog_placeholders_match():
    for ru, en in i18n_en.EN.items():
        assert _names(ru) == _names(en), ru


def _is_catalog(path: Path) -> bool:
    """Файл словаря: `lite/i18n_en.py` и группы `lite/i18n_en_<группа>.py`."""
    return path.parent == ROOT / "lite" and path.name.startswith("i18n_en")


def _code_literals() -> set[str]:
    found: set[str] = set()
    for folder in ("lite", "governance"):
        for path in (ROOT / folder).rglob("*.py"):
            if _is_catalog(path):
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            found.update(
                n.value
                for n in ast.walk(tree)
                if isinstance(n, ast.Constant) and isinstance(n.value, str)
            )
    return found


def test_catalog_keys_in_code():
    literals = _code_literals()
    missing = [k for k in i18n_en.EN if k not in literals]
    assert not missing, missing


def test_merge_adds_group():
    base = {"а": "a"}
    i18n_en.merge(base, {"б": "b", "а": "a"})
    assert base == {"а": "a", "б": "b"}


def test_merge_rejects_conflicting_key():
    base = {"а": "a"}
    with pytest.raises(ValueError, match="а"):
        i18n_en.merge(base, {"а": "other"})
    assert base == {"а": "a"}


def test_groups_are_merged_into_catalog():
    assert i18n_en.GROUPS
    for group in i18n_en.GROUPS:
        assert group and group.items() <= i18n_en.EN.items()


# --- полнота: кириллица в `lite/` — ключ каталога или названное исключение ---


def _docstrings(tree: ast.AST) -> set[int]:
    """id узлов-докстрингов (первое выражение модуля, класса, функции)."""
    owners = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    found: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, owners) or not node.body:
            continue
        first = node.body[0]
        if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
            found.add(id(first.value))
    return found


def _cyrillic_literals(source: str) -> set[str]:
    """Строковые литералы с кириллицей вне докстрингов (и куски f-строк)."""
    tree = ast.parse(source)
    docs = _docstrings(tree)
    return {
        n.value
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant)
        and isinstance(n.value, str)
        and id(n) not in docs
        and i18n._CYRILLIC.search(n.value)
    }


def _lite_literals() -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for path in sorted((ROOT / "lite").rglob("*.py")):
        if _is_catalog(path):
            continue
        rel = path.relative_to(ROOT).as_posix()
        found[rel] = _cyrillic_literals(path.read_text(encoding="utf-8"))
    return found


def _problems(
    literals: dict[str, set[str]],
    catalog: set[str],
    exceptions: dict[tuple[str, str], tuple[str, str]],
) -> list[str]:
    """Нарушения полноты: непокрытый литерал, лишнее исключение, исключение
    без класса или причины."""
    problems: list[str] = []
    for (rel, literal), (cls, reason) in sorted(exceptions.items()):
        if literal not in literals.get(rel, set()):
            problems.append(f"исключение без литерала: {rel}: {literal!r}")
        if cls not in CLASSES or not reason.strip():
            problems.append(f"исключение без класса или причины: {rel}: {literal!r}")
    for rel, found in sorted(literals.items()):
        left = sorted(x for x in found - catalog if (rel, x) not in exceptions)
        problems += [f"нет в каталоге: {rel}: {x!r}" for x in left]
    return problems


def test_cyrillic_literals_skip_docstrings_and_see_fstrings():
    source = (
        '"""Докстринг модуля."""\n'
        "class A:\n"
        '    """Докстринг класса."""\n'
        "    def f(self, x):\n"
        '        """Докстринг функции."""\n'
        '        "не докстринг"\n'
        '        return f"кусок {x} ещё" + "plain" + "строка"\n'
    )
    assert _cyrillic_literals(source) == {
        "не докстринг",
        "кусок ",
        " ещё",
        "строка",
    }


def test_completeness_rules():
    literals = {"lite/a.py": {"ключ", "слово", "текст"}, "lite/b.py": set()}
    exceptions = {("lite/a.py", "слово"): ("answer-word", "слово ответа")}
    ok = _problems(literals, {"ключ", "текст"}, exceptions)
    assert ok == []
    uncovered = _problems(literals, {"ключ"}, exceptions)
    assert uncovered == ["нет в каталоге: lite/a.py: 'текст'"]


def test_completeness_rejects_stale_entries():
    literals = {"lite/a.py": {"ключ"}}
    stale = {("lite/a.py", "нет такого"): ("read-back", "метка файла")}
    assert _problems(literals, {"ключ"}, stale) == [
        "исключение без литерала: lite/a.py: 'нет такого'"
    ]
    other_file = {("lite/b.py", "ключ"): ("read-back", "метка файла")}
    assert len(_problems(literals, {"ключ"}, other_file)) == 1


@pytest.mark.parametrize("entry", [("нет-класса", "причина"), ("read-back", " ")])
def test_completeness_rejects_unexplained_exception(entry):
    literals = {"lite/a.py": {"слово"}}
    problems = _problems(literals, set(), {("lite/a.py", "слово"): entry})
    assert problems == ["исключение без класса или причины: lite/a.py: 'слово'"]


def test_lite_cyrillic_is_catalog_or_exception():
    problems = _problems(_lite_literals(), set(i18n_en.EN), EXCEPTIONS)
    assert not problems, "\n".join(problems)


# --- язык `--help` ---


def _help(capsys, monkeypatch, argv: list[str], env_lang: str | None = None) -> str:
    if env_lang is None:
        monkeypatch.delenv(i18n.ENV_VAR, raising=False)
    else:
        monkeypatch.setenv(i18n.ENV_VAR, env_lang)
    with pytest.raises(SystemExit) as stop:
        dfl.main(argv)
    assert stop.value.code == 0
    return capsys.readouterr().out


def test_help_language_prescan():
    env = {i18n.ENV_VAR: "en"}
    assert dfl._help_language(["run", "--lang", "en"], {}) == "en"
    assert dfl._help_language(["run", "--lang=en"], {}) == "en"
    assert dfl._help_language(["run", "--lang", "ru"], env) == "ru"
    assert dfl._help_language(["run", "--lang=en", "--lang", "ru"], {}) == "ru"
    assert dfl._help_language(["run"], env) == "en"
    assert dfl._help_language(["run"], {}) == "en"
    assert dfl._help_language(["run", "--lang"], env) == "en"
    assert dfl._help_language(["run"], {i18n.ENV_VAR: "xx"}) == "en"
    assert dfl._help_language(["run"], {i18n.ENV_VAR: ""}) == "en"
    assert dfl._help_language(["correct", "--", "--lang", "ru"], {}) == "en"
    # недопустимое значение пропускается: дальше — следующий источник
    ru = {i18n.ENV_VAR: "ru"}
    assert dfl._help_language(["run"], ru) == "ru"
    assert dfl._help_language(["run", "--lang", "de"], ru) == "ru"
    assert dfl._help_language(["run", "--lang", "de"], env) == "en"
    assert dfl._help_language(["run", "--lang", "de"], {}) == "en"
    assert dfl._help_language(["run", "--lang", "ru"], {i18n.ENV_VAR: "xx"}) == "ru"


@pytest.mark.dfl_default_language
def test_help_is_english_by_default(capsys, monkeypatch):
    out = _help(capsys, monkeypatch, ["--help"])
    assert "next step of the pipeline" in out
    assert not i18n._CYRILLIC.search(out), out
    out = _help(capsys, monkeypatch, ["--cwd", ".", "run", "--help"])
    assert "DFL_LANG, otherwise en" in " ".join(out.split())
    assert not i18n._CYRILLIC.search(out), out


def test_help_is_russian_on_request(capsys, monkeypatch):
    out = _help(capsys, monkeypatch, ["--help"], "ru")
    assert "следующий шаг конвейера" in out
    out = _help(capsys, monkeypatch, ["--cwd", ".", "run", "--lang", "ru", "--help"])
    assert "тема нового прогона" in out
    assert "DFL_LANG, иначе en" in " ".join(out.split())


@pytest.mark.parametrize(
    ("argv", "env_lang"),
    [
        (["--help"], "en"),
        (["--cwd", ".", "run", "--lang", "en", "--help"], None),
        (["--cwd", ".", "run", "--lang=en", "--help"], "ru"),
        (["--cwd", ".", "answer", "--help"], "en"),
        (["--cwd", ".", "reply", "--help"], "en"),
        (["--cwd", ".", "report", "--help"], "en"),
        (["--cwd", ".", "brief", "--help"], "en"),
        (["--cwd", ".", "log", "--help"], "en"),
    ],
)
def test_help_in_english(capsys, monkeypatch, argv, env_lang):
    out = _help(capsys, monkeypatch, argv, env_lang)
    assert not i18n._CYRILLIC.search(out), out
    assert i18n.current() == "ru"  # язык разбора не утёк из вызова


def test_help_strings_all_translated(monkeypatch):
    """У каждой подкоманды и каждого флага `help` в `en` — без кириллицы."""
    with i18n.language("en"):
        parser = dfl._parser()
    assert i18n.misses() == frozenset()
    subs = next(a for a in parser._actions if a.choices and a.dest == "command")
    texts = [a.help for a in subs._choices_actions]
    for sub in subs.choices.values():
        texts += [a.help for a in sub._actions]
    texts += [a.help for a in parser._actions]
    cyrillic = [x for x in texts if x and i18n._CYRILLIC.search(x)]
    assert not cyrillic, cyrillic


@pytest.mark.parametrize(
    ("flag", "env_lang", "reason", "frame"),
    [
        # ни одного допустимого источника — язык по умолчанию
        ("de", None, "unknown language (--lang: 'de')", "dfl run: refusal (code 2)"),
        (None, "xx", "unknown language (DFL_LANG: 'xx')", "dfl run: refusal (code 2)"),
        ("de", "xx", "unknown language (--lang: 'de')", "dfl run: refusal (code 2)"),
        # второй источник допустим — отказ на его языке
        ("de", "ru", "неизвестный язык (--lang: 'de')", "dfl run: отказ (код 2)"),
        ("ru", "xx", "неизвестный язык (DFL_LANG: 'xx')", "dfl run: отказ (код 2)"),
        ("de", "en", "unknown language (--lang: 'de')", "dfl run: refusal (code 2)"),
    ],
)
def test_bad_lang_is_refused_not_crashed(
    capsys, monkeypatch, tmp_path, flag, env_lang, reason, frame
):
    if env_lang is None:
        monkeypatch.delenv(i18n.ENV_VAR, raising=False)
    else:
        monkeypatch.setenv(i18n.ENV_VAR, env_lang)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    monkeypatch.setattr(dfl.user_targets, "load", dict)
    monkeypatch.setattr(
        dfl.df_config, "load", lambda: pytest.fail("отказ языка — до конфига")
    )
    argv = ["--cwd", str(tmp_path), "run"] + ([] if flag is None else ["--lang", flag])
    assert dfl.main(argv) == 2
    err = capsys.readouterr().err
    assert reason in err and frame in err and "ru, en" in err


def test_old_run_json_loads_as_ru(tmp_path, monkeypatch):
    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    monkeypatch.setattr(state, "PERSONAL_ROOT", tmp_path / "personal")
    run = state.new_personal_run("x", "o/r", "r", "/t", state.date(2026, 1, 1))
    state.save(run)
    path = state.run_dir(run.run_id) / "run.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    del raw["language"]
    path.write_text(json.dumps(raw), encoding="utf-8")
    assert state.load(run.run_id).language == "ru"


def test_language_round_trips(tmp_path, monkeypatch):
    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    monkeypatch.setattr(state, "PERSONAL_ROOT", tmp_path / "personal")
    run = state.new_personal_run(
        "x", "o/r", "r", "/t", state.date(2026, 1, 1), language="en"
    )
    state.save(run)
    assert state.load(run.run_id).language == "en"
