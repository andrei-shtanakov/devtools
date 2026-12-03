"""Швы между группами среза 2 (#769): язык прогона доходит до модулей
интервью, итог шага без причины, язык не переживает вызов `dfl`.

Названные источники русского текста в английском прогоне:

- `interview_remote.HUMAN_PLACEHOLDER` — метка места ответа в промпте скила
  (её дословно называет скил, read-back);
- категории таблицы перевода vendored-гейта (`TRANSLATION_CATEGORIES`) в
  промпте раскладки: в бриф пишется русское слово, его требует гейт;
- строки находок подделки discovery (`Session._findings`) — текст соседа;
- слова человека и подделки агента в самих тестах.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from governance import run_state as rs
from governance import spec_loop
from governance.discovery_contract import gate_check
from lite import dfl, i18n, i18n_en, pending, run_language
from lite import failure_log as fl
from lite import gate_repair as gr
from lite import interview_chat as ic
from lite import interview_remote as ir
from lite import interview_view as iview
from lite.output import split_refusal
from lite.structure import prompt_template
from tests import test_lite_interview_chat as chat_fixtures
from tests.test_lite_dfl import (  # noqa: F401
    REPO,
    URL,
    Env,
    _bind_streams,
    _no_tee,
    _read,
    _run,
    _session_view,
    _waiting,
    env,
)
from tests.test_lite_dfl_interview_remote import (  # noqa: F401
    INCOMPLETE,
    RUN,
    Session,
    _answer_items,
    _interview_json,
    _pending_json,
    fakes,
)

EN_GOALS = ("q-goals", "goals", "Why is it needed?")
EN_FUNCTIONS = ("q-functions", "functions", "What must the system do?")
#: первые строки шаблонов промптов: по ним виден язык промпта
EN_STRUCTURE = prompt_template("structure", "en").splitlines()[0]
RU_STRUCTURE = prompt_template("structure", "ru").splitlines()[0]
GATE_WORDS = tuple(sorted(gate_check.TRANSLATION_CATEGORIES, key=len, reverse=True))
EN_CORRECT = prompt_template("correct", "en").splitlines()[0]


@pytest.fixture(autouse=True)
def _no_misses() -> Iterator[None]:
    """Язык по умолчанию до теста; после — прежний язык и ни одного промаха."""
    i18n.set_language("ru")
    i18n.reset_misses()
    yield
    missed, lang = i18n.misses(), i18n.current()
    i18n.set_language("ru")
    i18n.reset_misses()
    assert missed == frozenset()
    assert lang == "ru"  # язык вызова не остался в процессе


def _clean(text: str, *allowed: str) -> str:
    """Текст без кириллицы (кроме названных кусков `allowed`)."""
    rest = text
    for piece in allowed:
        rest = rest.replace(piece, "")
    assert not i18n._CYRILLIC.search(rest), text
    return text


def _english(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(i18n.ENV_VAR, "en")


# --- итог шага: остановка без известной причины (cmd × repo) ---


def _stops_without_cause(env: Env, monkeypatch, code: int) -> None:  # noqa: F811
    def spec_main(argv: list[str]) -> int:
        _run("WS-1-a", "WS-1", "customer", "stopped_need", subject="t")
        return code

    monkeypatch.setattr(spec_loop, "main", spec_main)


def test_english_stop_without_cause_names_the_code(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """`failure_log.cause_from` отдаёт «причина не записана» уже переведённой:
    `dfl._outcome` обязан узнать её и по-английски — и назвать код шага."""
    _english(monkeypatch)
    _bind_streams(monkeypatch)
    _stops_without_cause(env, monkeypatch, 5)
    assert env.run("run", "--subject", "t") == 5
    out, err = _read(capfd)
    text = _clean(out + err)
    assert "the step finished with code 5" in text
    assert "cause not recorded" not in text and "stopped:" not in text


def test_english_stop_without_cause_and_zero_code(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    _english(monkeypatch)
    _bind_streams(monkeypatch)
    _stops_without_cause(env, monkeypatch, 0)
    assert env.run("run", "--subject", "t") == 0
    out, err = _read(capfd)
    assert "run WS-1-a stopped: cause not recorded\n" in _clean(out + err)


def test_russian_stop_without_cause_unchanged(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    _bind_streams(monkeypatch)
    _stops_without_cause(env, monkeypatch, 5)
    assert env.run("run", "--subject", "t") == 5
    out, err = _read(capfd)
    assert "шаг завершился с кодом 5" in out + err
    assert fl.NO_CAUSE not in out + err


def test_next_hint_prefix_is_a_hint_line() -> None:
    """Подсказка «дальше: …» группы cmd по-английски начинается с префикса,
    который `failure_log` не принимает за причину сбоя."""
    with i18n.language("en"):
        hint = i18n.t("дальше: {hint}").format(hint="dfl run")
    assert hint.startswith(fl.ALL_HINT_PREFIXES)
    assert "дальше: dfl run".startswith(fl.ALL_HINT_PREFIXES)


# --- весь каталог: отказ по-английски делится так же, как по-русски ---


def test_translations_keep_the_refusal_split() -> None:
    """`output.split_refusal` делит отказ по первому « — » вне кавычек, а
    кавычкой считает и апостроф: «the run's … — repeat» осталось бы без
    строки «что сделать». Правило группы «репо» — на весь каталог."""
    broken = [
        en
        for ru, en in i18n_en.EN.items()
        if split_refusal(ru)[1] and " — " in en and not split_refusal(en)[1]
    ]
    assert broken == []


# --- язык вызова не переживает вызов `dfl` ---


def test_main_restores_default_language(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _english(monkeypatch)
    assert env.run("run") == 2
    assert "no unfinished run" in _clean(capsys.readouterr().err)
    assert i18n.current() == "ru"


def test_main_restores_language_of_the_caller(
    env: Env,  # noqa: F811
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Вызов с `DFL_LANG=ru` — русский, даже из английского окружения
    процесса; после него язык вызывающего возвращается."""
    with i18n.language("en"):
        assert env.run("run") == 2
        assert i18n.current() == "en"
    assert "незаконченного прогона нет" in capsys.readouterr().err


def test_call_without_language_is_english(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Без `--lang`, `DFL_LANG` и прогона вызов английский — шапка режима и
    отказ до прогона, — даже из русского окружения процесса."""
    monkeypatch.delenv(i18n.ENV_VAR)
    assert i18n.current() == "ru"
    assert env.run("run") == 2
    assert i18n.current() == "ru"
    captured = capsys.readouterr()
    assert captured.out.startswith("test mode:")
    assert "no unfinished run" in captured.err
    _clean(captured.out + captured.err)


def test_main_restores_language_after_exception(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom(cwd: Path) -> int:
        assert i18n.current() == "en"
        raise RuntimeError("boom")

    _english(monkeypatch)
    monkeypatch.setattr(dfl, "status", boom)
    with pytest.raises(RuntimeError):
        env.run("status")
    assert i18n.current() == "ru"


def test_help_exit_restores_language(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _english(monkeypatch)
    with pytest.raises(SystemExit):
        dfl.main(["--help"])
    _clean(capsys.readouterr().out)
    assert i18n.current() == "ru"


def test_deferred_record_is_written_in_the_call_language(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Отложенная запись сбоя выполняется после выхода из `main`, когда язык
    процесса уже возвращён: причина всё равно на языке вызова."""
    _english(monkeypatch)
    monkeypatch.setattr(spec_loop, "main", lambda argv: 3)
    jobs: list = []
    target = env.tmp / "target"
    assert dfl.main(["--cwd", str(target), "run", "--subject", "t"], defer=jobs) == 3
    assert i18n.current() == "ru" and fl.load(target) is None
    for job in jobs:
        job([])
    rec = fl.load(target)
    assert rec is not None and rec.cause == "cause not recorded"
    assert i18n.current() == "ru"


def test_cli_tail_is_in_the_call_language_and_restored(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def interrupted(cwd: Path) -> int:
        raise KeyboardInterrupt

    _english(monkeypatch)
    monkeypatch.setattr(dfl, "status", interrupted)
    monkeypatch.setattr(dfl, "tee_output", _no_tee)
    assert dfl.cli(["--cwd", str(env.tmp / "target"), "status"]) == 130
    assert capsys.readouterr().err.strip() == "interrupted"
    assert i18n.current() == "ru"


# --- разговор в терминале: `lang` доходит до раскладки и находок ---


def test_chat_sends_english_prompts(capsys: pytest.CaptureFixture[str]) -> None:
    disc = chat_fixtures.Discovery(questions=chat_fixtures.QUESTIONS[:1])
    agent = chat_fixtures._agent(chat_fixtures.G_ITEM)
    read = chat_fixtures._reader("Reconcile payments", "")
    with i18n.language("en"):
        result = ic.chat(
            chat_fixtures._state(),
            read=read,
            agent=agent,
            status=disc.status,
            send=disc.send,
            resend=lambda qid, payload: pytest.fail("no top-up expected"),
            load=disc.load,
            lang="en",
        )
    assert result is ic.ChatResult.FINISHED
    assert agent.prompts[0].startswith(EN_STRUCTURE)
    assert RU_STRUCTURE not in agent.prompts[0]
    assert "Question 1 (goals): " in capsys.readouterr().out


def test_chat_default_language_keeps_russian_prompts() -> None:
    disc = chat_fixtures.Discovery(questions=chat_fixtures.QUESTIONS[:1])
    agent = chat_fixtures._agent(chat_fixtures.G_ITEM)
    read = chat_fixtures._reader("Сверка платежей", "")
    assert chat_fixtures._chat(disc, read, agent) is ic.ChatResult.FINISHED
    assert agent.prompts[0].startswith(RU_STRUCTURE)


def test_chat_top_up_question_and_repair_follow_the_run_language(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    seen: dict[str, Any] = {}

    def repair(findings: Any, session: str, **kw: Any) -> None:
        seen.update(kw)

    monkeypatch.setattr(gr, "repair", repair)
    ended = chat_fixtures.Ended()
    agent = chat_fixtures._agent(
        chat_fixtures.J_ITEM, {"items": [chat_fixtures.FR_ITEM], "ask": None}
    )
    read = chat_fixtures._reader("They export operations", "", "CSV export", "")
    with i18n.language("en"):
        result = ic.chat(
            chat_fixtures._state(),
            read=read,
            agent=agent,
            status=ended.status,
            send=lambda qid, payload: pytest.fail("no question expected"),
            resend=ended.resend,
            load=ended.load,
            lang="en",
        )
    assert result is ic.ChatResult.FINISHED
    assert seen["lang"] == "en"
    out = capsys.readouterr().out
    assert "Missing: user jobs — " in out and "Missing: functions — " in out
    jobs, functions = agent.prompts
    assert jobs.startswith(EN_STRUCTURE) and functions.startswith(EN_STRUCTURE)
    assert "Tell about the topic “user jobs”." in jobs
    assert "Tell about the topic “functions”." in functions


def test_chat_failed_layout_is_said_in_english(
    capsys: pytest.CaptureFixture[str],
) -> None:
    disc = chat_fixtures.Discovery(questions=chat_fixtures.QUESTIONS[:1])
    agent = chat_fixtures._agent("not json", "still not json", chat_fixtures.G_ITEM)
    read = chat_fixtures._reader("Reconcile", "", "Reconcile payments", "")
    with i18n.language("en"):
        ic.chat(
            chat_fixtures._state(),
            read=read,
            agent=agent,
            status=disc.status,
            send=disc.send,
            resend=disc.send,
            load=disc.load,
            lang="en",
        )
    out = capsys.readouterr().out
    question = chat_fixtures.QUESTIONS[0][2]  # текст вопроса — подделка discovery
    _clean(out, question)
    assert out.count("Question 1 (goals): ") == 2


# --- `dfl correct`: промпт поправки на языке прогона ---


def test_correct_prompt_follows_the_run_language(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    prompts: list[str] = []

    def agent(prompt: str) -> str:
        prompts.append(prompt)
        return '{"items": [], "ask": "What exactly?"}'

    state = _waiting(RUN, "WS-1", "customer")
    run_language.store(rs.run_dir(state.run_id), "en")
    monkeypatch.setattr(dfl, "load_session", lambda sid: _session_view())
    monkeypatch.setattr(dfl.st, "claude_agent", lambda model: agent)
    assert env.run("correct", "change it") == 0
    assert "Clarify: What exactly?" in capsys.readouterr().out
    assert prompts[0].startswith(EN_CORRECT)


def test_correct_passes_russian_by_default(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, Any] = {}

    def correct(state: Any, text: str, **kw: Any) -> str:
        seen.update(kw)
        return "ok"

    _waiting(RUN, "WS-1", "customer")
    monkeypatch.setattr(iview, "correct", correct)
    monkeypatch.setattr(dfl.st, "claude_agent", lambda model: lambda prompt: "")
    assert env.run("correct", "поправка") == 0
    assert seen["lang"] == "ru"


# --- enterprise-интервью без терминала по-английски, от вопроса до брифа ---


def test_english_enterprise_interview_end_to_end_without_terminal(
    env: Env,  # noqa: F811
    fakes: Any,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Английский близнец сквозного теста `test_lite_dfl_interview_remote`:
    вопросы, промпты скилу и строки ожидания — на языке прогона; язык
    вызовов после первого берётся из прогона, не из окружения."""
    sess = Session([EN_GOALS, EN_FUNCTIONS])
    monkeypatch.setattr(dfl, "load_session", sess.view)
    monkeypatch.setattr(dfl, "_discovery_status", sess.status)
    monkeypatch.setattr(dfl, "_discovery_answer", sess.answer)
    target = dfl.user_targets.UserTarget(REPO, (env.tmp / "target").resolve(), URL)
    monkeypatch.setattr(dfl.user_targets, "load", lambda: {REPO: target})

    def spec_main(argv: list[str]) -> int:
        env.spec_calls.append(list(argv))
        state = _waiting(RUN, "WS-1", "customer")
        assert state.interview is not None
        state.subject = "topic"
        code = sess.status("", Path()).code
        if code == 11:
            state.status = "stopped_interview"
            state.interview["stop_reason"] = INCOMPLETE
        elif code == 0:
            state.status = "brief_ready"
        rs.save(state)
        return 1 if code == 11 else 0

    monkeypatch.setattr(spec_loop, "main", spec_main)
    said: list[str] = []

    def english_prompt(rec: dict) -> str:
        prompt = rec["data"]["prompt"]
        _clean(prompt, ir.HUMAN_PLACEHOLDER, *GATE_WORDS)
        _clean(rec["text"])
        return prompt

    def step(*args: str) -> str:
        capsys.readouterr()
        assert env.run(*args) == 0
        got = capsys.readouterr()
        said.append(got.out + got.err)
        return said[-1]

    # Новый прогон по-английски; дальше окружение языка не задаёт.
    monkeypatch.setenv(i18n.ENV_VAR, "en")
    step("run", "--subject", "topic")
    monkeypatch.delenv(i18n.ENV_VAR)
    assert run_language.load(rs.run_dir(RUN)) == "en"
    q1 = _pending_json(env, capsys)
    assert (q1["kind"], q1["key"]) == (pending.INTERVIEW_QUESTION, "q-goals")
    assert q1["text"] == "Question 1 (goals): Why is it needed?"
    assert english_prompt(q1).startswith(EN_STRUCTURE)
    _answer_items(
        env,
        q1["id"],
        "We want less manual reconciliation",
        [{"prefix": "G", "body": "Less manual reconciliation", "priority": "must"}],
    )

    # Вопрос 2 — пропуск английским словом; добор темы ставит тот же `dfl run`.
    q2 = _pending_json(env, capsys)
    assert q2["text"] == "Question 2 (functions): What must the system do?"
    step("reply", "--id", q2["id"], "--text", "skip")
    assert "awaiting an answer: Missing: functions — " in step("run")
    assert sess.sent[-1] == ("q-functions", False, {"text": "skip"})

    top = _pending_json(env, capsys)
    assert (top["kind"], top["key"]) == (pending.INTERVIEW_TOPUP, "topic:functions")
    prompt = english_prompt(top)
    assert prompt.startswith(EN_STRUCTURE)
    assert "Tell about the topic “functions”." in prompt
    _answer_items(
        env,
        top["id"],
        "We need a stock report, fast",
        [
            {
                "prefix": "FR",
                "body": "Stock report",
                "priority": "must",
                "acceptance": "fast",
            }
        ],
    )
    assert [e["id"] for e in sess.sent[-1][2]["entries"]] == ["FR-01"]

    # Находка GC-08: критерий — раскладкой с обновлением FR-01.
    fix = _pending_json(env, capsys)
    assert (fix["kind"], fix["key"]) == (pending.INTERVIEW_REPAIR, "criterion:FR-01")
    assert english_prompt(fix).startswith(EN_STRUCTURE)
    _answer_items(
        env,
        fix["id"],
        "The report in a minute",
        [
            {
                "prefix": "FR",
                "id": "FR-01",
                "body": "Stock report",
                "acceptance": "the report is ready in 1 minute",
            }
        ],
    )
    fr = sess.sent[-1][2]["entries"][0]
    assert (fr["id"], fr["Acceptance"]) == ("FR-01", "the report is ready in 1 minute")

    # Находка GC-05: вердикт реализуемости — `dfl reply yes`.
    verdict = _pending_json(env, capsys)
    assert verdict["key"] == "verdict:FR-01"
    _clean(verdict["text"])
    seen = _interview_json(env, capsys)
    assert seen["subject"] == "topic" and seen["readiness"] == "incomplete"
    assert [t["label"] for t in seen["coverage"]][:2] == ["goals", "functions"]
    step("reply", "--id", verdict["id"], "--text", "yes")
    step("run")
    x = sess.sent[-1][2]["entries"][-1]
    assert (x["id"], x["target"], x["status"]) == ("X-01", "FR-01", "resolved")
    _clean(json.dumps(sess.sent[-1][2], ensure_ascii=False))

    assert rs.load(RUN).status == "brief_ready"
    assert env.run("pending", "--json") == 0
    assert json.loads(capsys.readouterr().out) is None
    for text in said:
        _clean(text, INCOMPLETE)  # причина остановки — запись `governance`
    assert fakes.calls == []


def test_enterprise_keep_note_in_run_language(
    env: Env,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """Ревью #860: в английском enterprise-прогоне отказ удалять пункт
    уходит автору по-английски, как и решения владельца."""
    from tests import test_lite_dfl_owner_review as review_fixtures

    review_fixtures._setup(env, monkeypatch, "remove D-02", "", "2", "next")
    review_fixtures._paused(env)  # прогон существует до вызова: язык из файла
    run_language.store(rs.run_dir(review_fixtures.RUN_ID), "en")
    kept = review_fixtures.DESIGN + "\nkept\n"
    calls = review_fixtures._author(monkeypatch, review_fixtures.NO_D02, kept)
    assert env.run("run", "--subject", "t") == 0
    capfd.readouterr()
    assert len(calls) == 2
    assert "- do not remove D-02" in calls[1][3]
    assert "не удалять" not in calls[1][3]
