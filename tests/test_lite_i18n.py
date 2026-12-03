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
from tests.lite_i18n_exceptions import CLASSES, EXCEPTIONS, PENDING_MODULES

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
    assert i18n.resolve(None, {}, None) == "ru"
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
    pending: frozenset[str],
) -> list[str]:
    """Нарушения полноты: непокрытый литерал, лишнее исключение, исключение
    без класса или причины, модуль в `pending` без непокрытых литералов."""
    problems: list[str] = []
    for (rel, literal), (cls, reason) in sorted(exceptions.items()):
        if literal not in literals.get(rel, set()):
            problems.append(f"исключение без литерала: {rel}: {literal!r}")
        if cls not in CLASSES or not reason.strip():
            problems.append(f"исключение без класса или причины: {rel}: {literal!r}")
    for rel in sorted(pending - literals.keys()):
        problems.append(f"PENDING_MODULES: нет модуля {rel}")
    for rel, found in sorted(literals.items()):
        left = sorted(x for x in found - catalog if (rel, x) not in exceptions)
        if rel in pending and not left:
            problems.append(f"PENDING_MODULES: {rel} закончен — уберите из списка")
        if rel not in pending:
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
    ok = _problems(literals, {"ключ", "текст"}, exceptions, frozenset())
    assert ok == []
    uncovered = _problems(literals, {"ключ"}, exceptions, frozenset())
    assert uncovered == ["нет в каталоге: lite/a.py: 'текст'"]
    waiting = _problems(literals, {"ключ"}, exceptions, frozenset({"lite/a.py"}))
    assert waiting == []


def test_completeness_rejects_stale_entries():
    literals = {"lite/a.py": {"ключ"}}
    stale = {("lite/a.py", "нет такого"): ("read-back", "метка файла")}
    assert _problems(literals, {"ключ"}, stale, frozenset()) == [
        "исключение без литерала: lite/a.py: 'нет такого'"
    ]
    other_file = {("lite/b.py", "ключ"): ("read-back", "метка файла")}
    assert len(_problems(literals, {"ключ"}, other_file, frozenset())) == 1
    done = _problems(literals, {"ключ"}, {}, frozenset({"lite/a.py"}))
    assert done == ["PENDING_MODULES: lite/a.py закончен — уберите из списка"]
    gone = _problems(literals, {"ключ"}, {}, frozenset({"lite/zz.py"}))
    assert gone == ["PENDING_MODULES: нет модуля lite/zz.py"]


@pytest.mark.parametrize("entry", [("нет-класса", "причина"), ("read-back", " ")])
def test_completeness_rejects_unexplained_exception(entry):
    literals = {"lite/a.py": {"слово"}}
    problems = _problems(literals, set(), {("lite/a.py", "слово"): entry}, frozenset())
    assert problems == ["исключение без класса или причины: lite/a.py: 'слово'"]


def test_lite_cyrillic_is_catalog_or_exception():
    problems = _problems(
        _lite_literals(), set(i18n_en.EN), EXCEPTIONS, frozenset(PENDING_MODULES)
    )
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
    assert dfl._help_language(["run"], {}) == "ru"
    assert dfl._help_language(["run", "--lang", "de"], env) == "ru"
    assert dfl._help_language(["run", "--lang"], env) == "en"
    assert dfl._help_language(["run"], {i18n.ENV_VAR: "xx"}) == "ru"
    assert dfl._help_language(["run"], {i18n.ENV_VAR: ""}) == "ru"
    assert dfl._help_language(["correct", "--", "--lang", "en"], {}) == "ru"


def test_help_is_russian_by_default(capsys, monkeypatch):
    out = _help(capsys, monkeypatch, ["--help"])
    assert "следующий шаг конвейера" in out
    out = _help(capsys, monkeypatch, ["--cwd", ".", "run", "--help"])
    assert "тема нового прогона" in out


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


def test_bad_lang_is_refused_not_crashed(capsys, monkeypatch, tmp_path):
    monkeypatch.delenv(i18n.ENV_VAR, raising=False)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    monkeypatch.setattr(dfl.user_targets, "load", dict)
    monkeypatch.setattr(
        dfl.df_config, "load", lambda: pytest.fail("отказ языка — до конфига")
    )
    assert dfl.main(["--cwd", str(tmp_path), "run", "--lang", "de"]) == 2
    err = capsys.readouterr().err
    assert "неизвестный язык" in err and "ru, en" in err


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
