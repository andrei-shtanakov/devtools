"""Язык enterprise-прогона хранится в его каталоге (#769, срез 2).

Новый прогон запоминает язык вызова (`--lang`, `DFL_LANG`, `en`) в
`dfl-language.json`; дальше флаг и окружение его не меняют. Вопрос паузы —
текст и id (sha256 текста) — поэтому одинаков из любого окружения, и ответ,
записанный `dfl reply` в одном, доживает до `dfl run` в другом (ревью среза 1,
I1). Каталог без файла — русский прогон, как до среза. Фикстуры — как в
`tests/test_lite_dfl_owner_review_remote.py`.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from governance import run_state as rs
from lite import dfl, i18n, pending, run_language
from tests.test_lite_dfl import REPO, URL, Env, _read, _run, env  # noqa: F401
from tests.test_lite_dfl_owner_review import RUN_ID, _author, _paused, _steps
from tests.test_lite_dfl_owner_review_remote import _acked, _remote

RU_START = "этап «дизайн» готов"


@pytest.fixture(autouse=True)
def _known_target(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    """Репо уже зарегистрировано: `dfl reply` его не регистрирует сам."""
    target = env.tmp / "target"
    monkeypatch.setattr(
        dfl.user_targets,
        "load",
        lambda: {REPO: dfl.user_targets.UserTarget(REPO, target.resolve(), URL)},
    )


def _set_lang(monkeypatch: pytest.MonkeyPatch, lang: str | None) -> None:
    if lang is None:
        monkeypatch.delenv(i18n.ENV_VAR, raising=False)
    else:
        monkeypatch.setenv(i18n.ENV_VAR, lang)


def _paused_question(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    lang: str | None,
) -> dict:
    """`dfl run` до паузы просмотра (с `DFL_LANG=lang`); записанный вопрос."""
    _remote(monkeypatch)
    _steps(env, monkeypatch)
    _author(monkeypatch)
    _set_lang(monkeypatch, lang)
    assert env.run("run", "--subject", "t") == 0
    rec = pending.load(rs.run_dir(RUN_ID))
    assert rec is not None
    return rec


def _same_id(rec: dict) -> bool:
    q = pending.Question(
        rec["kind"], rec["key"], rec["text"], tuple(rec.get("options") or ())
    )
    return rec["id"] == q.id


# --- файл языка ---


def test_run_language_missing_is_ru(tmp_path: Path) -> None:
    assert run_language.read(tmp_path) == ("ru", False)
    assert run_language.load(tmp_path) == "ru"


def test_run_language_round_trip(tmp_path: Path) -> None:
    run_language.store(tmp_path, "en")
    assert run_language.read(tmp_path) == ("en", False)
    raw = json.loads((tmp_path / run_language.FILE).read_text(encoding="utf-8"))
    assert raw == {"language": "en"}


def test_run_language_written_once(tmp_path: Path) -> None:
    run_language.store(tmp_path, "en")
    run_language.store(tmp_path, "ru")
    assert run_language.load(tmp_path) == "en"


@pytest.mark.parametrize(
    "content", ["{", "[]", '"en"', '{"language": "de"}', '{"language": 1}', "{}"]
)
def test_run_language_invalid_is_ru_with_flag(tmp_path: Path, content: str) -> None:
    (tmp_path / run_language.FILE).write_text(content, encoding="utf-8")
    assert run_language.read(tmp_path) == ("ru", True)


def test_run_language_rejects_unknown(tmp_path: Path) -> None:
    with pytest.raises(i18n.LanguageError):
        run_language.store(tmp_path, "de")
    assert not (tmp_path / run_language.FILE).exists()


# --- новый прогон запоминает язык ---


def test_new_run_stores_env_language(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rec = _paused_question(env, monkeypatch, "en")
    assert run_language.read(rs.run_dir(RUN_ID)) == ("en", False)
    assert not rec["text"].startswith(RU_START), rec["text"]
    assert "stage" in rec["text"]
    assert _same_id(rec)


def test_new_run_stores_flag_language(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _remote(monkeypatch)
    _steps(env, monkeypatch)
    _author(monkeypatch)
    _set_lang(monkeypatch, "ru")
    assert env.run("run", "--subject", "t", "--lang", "en") == 0
    assert run_language.load(rs.run_dir(RUN_ID)) == "en"


def test_new_run_without_language_stores_en(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Без `--lang` и `DFL_LANG` новый прогон — английский, и язык записан
    явно: каталог без файла остаётся признаком старого русского прогона."""
    rec = _paused_question(env, monkeypatch, None)
    path = rs.run_dir(RUN_ID) / run_language.FILE
    assert json.loads(path.read_text(encoding="utf-8")) == {"language": "en"}
    assert run_language.read(rs.run_dir(RUN_ID)) == ("en", False)
    assert "stage" in rec["text"] and not i18n._CYRILLIC.search(rec["text"])


def test_new_run_with_dfl_lang_ru_stores_ru(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rec = _paused_question(env, monkeypatch, "ru")
    assert run_language.read(rs.run_dir(RUN_ID)) == ("ru", False)
    assert (rs.run_dir(RUN_ID) / run_language.FILE).exists()
    assert rec["text"].startswith(RU_START)


@pytest.mark.parametrize(("stored", "expected"), [("en", "en"), (None, "ru")])
def test_engineer_run_inherits_pipeline_language(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    stored: str | None,
    expected: str,
) -> None:
    """Engineer-прогон получает язык своего конвейера, а не окружения
    вызова, который его создал; чужой прогон (другое репо) не трогается."""
    _run("WS-1-a", "WS-1", "customer", "brief_ready")
    if stored is not None:
        run_language.store(rs.run_dir("WS-1-a"), stored)
    env.forge.branches["brief/WS-1"] = [5]
    env.forge.states[5] = "MERGED"

    def spec_main(argv: list[str]) -> int:
        _run("WS-1-eng-b", "WS-1-eng", "engineer", "running")
        _run("WS-9-a", "WS-9", "customer", "running", repo="beta")
        return 0

    monkeypatch.setattr(dfl.spec_loop, "main", spec_main)
    _set_lang(monkeypatch, "en" if expected == "ru" else "ru")
    assert env.run("run") == 0
    assert run_language.read(rs.run_dir("WS-1-eng-b")) == (expected, False)
    assert (rs.run_dir("WS-1-eng-b") / run_language.FILE).exists()
    assert not (rs.run_dir("WS-9-a") / run_language.FILE).exists()
    assert (rs.run_dir("WS-1-a") / run_language.FILE).exists() == (stored is not None)


def test_failed_step_still_stores_language(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Шаг упал после создания каталога прогона — язык уже записан."""

    def spec_main(argv: list[str]) -> int:
        _run("WS-1-a", "WS-1", "customer", "running", subject="t")
        raise RuntimeError("сбой шага")

    monkeypatch.setattr(dfl.spec_loop, "main", spec_main)
    _set_lang(monkeypatch, "en")
    with pytest.raises(RuntimeError):
        env.run("run", "--subject", "t")
    assert run_language.read(rs.run_dir("WS-1-a")) == ("en", False)


def test_language_write_failure_keeps_step_failure(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Язык не записался — причина сбоя шага не подменяется (ревью #859)."""

    def spec_main(argv: list[str]) -> int:
        _run("WS-1-a", "WS-1", "customer", "running", subject="t")
        raise RuntimeError("сбой шага")

    def broken(run_dir: object, lang: str) -> None:
        raise OSError("диск только для чтения")

    monkeypatch.setattr(dfl.spec_loop, "main", spec_main)
    monkeypatch.setattr(run_language, "store", broken)
    with pytest.raises(RuntimeError, match="сбой шага"):
        env.run("run", "--subject", "t")
    err = capsys.readouterr().err
    assert "язык прогона WS-1-a не записан: диск только для чтения" in err


# --- сохранённый язык сильнее окружения ---


@pytest.mark.parametrize("later", [None, "ru"])
def test_english_run_continues_in_english(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    later: str | None,
) -> None:
    """Вопрос английского прогона не меняется от окружения следующего
    вызова: тот же текст и id, язык в файле прежний."""
    first = _paused_question(env, monkeypatch, "en")
    _set_lang(monkeypatch, later)
    assert env.run("run", "--subject", "t") == 0
    again = pending.load(rs.run_dir(RUN_ID))
    assert again is not None
    assert (again["id"], again["text"]) == (first["id"], first["text"])
    assert run_language.load(rs.run_dir(RUN_ID)) == "en"


@pytest.mark.parametrize(
    ("reply_lang", "run_lang"),
    [(None, None), ("ru", "ru"), ("en", None), (None, "ru"), ("ru", "en")],
)
def test_english_reply_survives_other_environment(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    reply_lang: str | None,
    run_lang: str | None,
) -> None:
    """Регрессия I1: ответ `dfl reply` из одного окружения принимает
    `dfl run` из другого — язык прогона в файле, а не в окружении."""
    rec = _paused_question(env, monkeypatch, "en")
    _set_lang(monkeypatch, reply_lang)
    assert env.run("reply", "--id", str(rec["id"]), "--text", "next") == 0
    _set_lang(monkeypatch, run_lang)
    assert env.run("run", "--subject", "t") == 0
    assert _acked() == ["design"]


@pytest.mark.parametrize(("reply_lang", "run_lang"), [("en", None), ("en", "en")])
def test_russian_reply_survives_other_environment(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    reply_lang: str | None,
    run_lang: str | None,
) -> None:
    """То же для русского прогона: `DFL_LANG=en` позже его не переключает."""
    rec = _paused_question(env, monkeypatch, "ru")
    _set_lang(monkeypatch, reply_lang)
    assert env.run("reply", "--id", str(rec["id"]), "--text", "дальше") == 0
    _set_lang(monkeypatch, run_lang)
    assert env.run("run", "--subject", "t") == 0
    assert _acked() == ["design"]


def test_mismatch_prints_one_warning(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    _paused_question(env, monkeypatch, "en")
    _read(capfd)
    _set_lang(monkeypatch, "ru")
    assert env.run("pending") == 0
    out, err = _read(capfd)
    expected = i18n_en_text(dfl.LANG_MISMATCH).format(
        run_id=RUN_ID, stored="en", requested="ru"
    )
    assert err.count(expected) == 1, err
    assert "answer: dfl reply --id" in out


def i18n_en_text(template: str) -> str:
    with i18n.language("en"):
        return i18n.t(template)


def test_pending_output_follows_run_not_environment(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """`dfl pending` английского прогона — тот же вывод без `DFL_LANG`."""
    _paused_question(env, monkeypatch, "en")
    _read(capfd)
    assert env.run("pending") == 0
    en, _ = _read(capfd)
    _set_lang(monkeypatch, None)
    assert env.run("pending") == 0
    plain, _ = _read(capfd)
    assert plain.splitlines()[-4:] == en.splitlines()[-4:]
    assert "stage" in en.splitlines()[-4]


# --- каталог без файла — русский прогон, как до среза ---


def _old_run_question(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    lang: str | None,
) -> dict:
    """Прогон, начатый до среза (каталог без файла языка), на паузе."""
    _paused(env)
    assert not (rs.run_dir(RUN_ID) / run_language.FILE).exists()
    return _paused_question(env, monkeypatch, lang)


def test_old_run_stays_russian_with_dfl_lang_en(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fresh = _paused_question(env, monkeypatch, "ru")
    shutil.rmtree(rs.run_dir(RUN_ID))
    old = _old_run_question(env, monkeypatch, "en")
    assert old["text"].startswith(RU_START), old["text"]
    assert "stage" not in old["text"]
    assert _same_id(old)
    assert (old["id"], old["text"]) == (fresh["id"], fresh["text"])
    # продолжение файла не создаёт: язык пишется только новому прогону
    assert not (rs.run_dir(RUN_ID) / run_language.FILE).exists()


def test_old_run_reply_survives_dfl_lang_en(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rec = _old_run_question(env, monkeypatch, None)
    _set_lang(monkeypatch, "en")
    assert env.run("reply", "--id", str(rec["id"]), "--text", "дальше") == 0
    assert env.run("run", "--subject", "t") == 0
    assert _acked() == ["design"]


def test_old_run_pending_output_ignores_dfl_lang(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    _old_run_question(env, monkeypatch, None)
    _read(capfd)
    assert env.run("pending") == 0
    ru, _ = _read(capfd)
    _set_lang(monkeypatch, "en")
    assert env.run("pending") == 0
    en, _ = _read(capfd)
    assert en.splitlines()[-4:] == ru.splitlines()[-4:]  # шапка режима — до
    assert ru.splitlines()[-4].startswith(RU_START)


def test_invalid_file_is_russian_with_warning(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    _paused(env)
    (rs.run_dir(RUN_ID) / run_language.FILE).write_text("{", encoding="utf-8")
    rec = _paused_question(env, monkeypatch, "en")
    _, err = _read(capfd)
    assert rec["text"].startswith(RU_START)
    assert err.count(dfl.LANG_FILE_INVALID.format(run_id=RUN_ID)) == 1, err


# --- dfl status: каждый блок на языке своего прогона ---


def _answered(run_id: str, lang: str | None) -> None:
    """Прогон с записанным ответом на вопрос паузы; `lang` — файл языка."""
    run_dir = rs.run_dir(run_id)
    if lang is not None:
        run_language.store(run_dir, lang)
    q = pending.Question(pending.REVIEW, "design", f"вопрос {run_id}")
    pending.post(run_dir, q)
    pending.record(run_dir, q.id, "next")


@pytest.mark.parametrize("call_lang", [None, "ru", "en"])
def test_status_mixed_languages(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    call_lang: str | None,
) -> None:
    _run("WS-1-a", "WS-1", "customer", "running", subject="t1")
    _run("WS-2-a", "WS-2", "customer", "running", subject="t2")
    _run("WS-3-a", "WS-3", "customer", "running", subject="t3")
    _answered("WS-1-a", None)
    _answered("WS-2-a", "en")
    _answered("WS-3-a", "ru")
    _set_lang(monkeypatch, call_lang)
    _read(capfd)
    assert env.run("status") == 0
    out, err = _read(capfd)
    lines = out.splitlines()
    after = {
        run_id: lines[next(i for i, x in enumerate(lines) if x.startswith(run_id)) + 1]
        for run_id in ("WS-1-a", "WS-2-a", "WS-3-a")
    }
    en = i18n_en_text(pending.ANSWERED)
    assert after["WS-1-a"].strip() == pending.ANSWERED
    assert after["WS-2-a"].strip() == en != pending.ANSWERED
    assert after["WS-3-a"].strip() == pending.ANSWERED
    assert "--lang/DFL_LANG" not in err  # status о расхождении не предупреждает
