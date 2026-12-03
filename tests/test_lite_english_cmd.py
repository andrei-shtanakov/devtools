"""Командный путь `dfl` по-английски (#769, срез 2, группа «cmd»).

Настоящие пути `lite/dfl.py` и модулей шага под `DFL_LANG=en` (или с
английским языком прогона): в выводе нет кириллицы, кроме названных
источников, и нет промахов каталога. Фикстуры — из тестов тех же модулей.

Названные источники русского текста:

- `TOPIC_LABELS` (`lite/structure.py`) — названия тем интервью, группа
  «интервью» того же среза: здесь они только проходят через `t()`;
- `failure_log.NO_CAUSE` — «причина не записана», группа «репо»: здесь
  она проходит через `t()` и сравнивается в обеих формах;
- `runlog.EXIT_PREFIX` — последняя строка лога, которую читают обратно;
- подделки агента/discovery и слова человека в самих тестах.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest

from governance import brief_tools as bt
from governance import run_state as rs
from governance import spec_loop
from lite import (
    dfl,
    edge_memory,
    i18n,
    i18n_en_cmd,
    output,
    owner_review,
    pending,
    run_language,
    runlog,
)
from lite import edge_resolve as er
from lite import failure_log as fl
from lite import interview_chat as ic
from lite.personal import nodes
from lite.personal import state as personal_state
from lite.structure import TOPIC_LABELS
from tests import test_lite_interview_chat as chat_fixtures
from tests.test_lite_dfl import (  # noqa: F401
    SLUG,
    Discovery,
    Env,
    _accepted,
    _bind_streams,
    _broken,
    _claude_agent_returning,
    _read,
    _run,
    _session_view,
    _status_target,
    _step_leaves,
    env,
)
from tests.test_lite_dfl_owner_review import (
    DESIGN,
    NO_D02,
    RUN_ID,
    _author,
    _design,
    _setup,
)

URL = "https://github.com/o/alpha/pull/9"
#: название решения D-02 из узла-фикстуры (текст артефакта, не `dfl`)
D02_TITLE = DESIGN.split("#### D-02", 1)[1].splitlines()[0].strip(" —:")
#: чужие ключи каталога, которые до слияния групп остаются без перевода
FOREIGN_LABELS = frozenset({*TOPIC_LABELS.values(), fl.NO_CAUSE})


@pytest.fixture(autouse=True)
def _english(env: Env, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:  # noqa: F811
    """Вызов по-английски; после теста — ни одного промаха, кроме названий
    тем интервью (ключи группы «интервью»)."""
    monkeypatch.setenv(i18n.ENV_VAR, "en")
    i18n.reset_misses()
    yield
    missed = i18n.misses() - FOREIGN_LABELS
    i18n.set_language("ru")
    i18n.reset_misses()
    assert not missed, missed


def _clean(text: str, *allowed: str) -> str:
    """Текст без кириллицы (кроме названных кусков `allowed`)."""
    rest = text
    for piece in allowed:
        rest = rest.replace(piece, "")
    assert not i18n._CYRILLIC.search(rest), text
    return text


def _en_run(run_id: str, ws_id: str, frame: str, status: str, **kw: str) -> rs.RunState:
    """Прогон журнала с английской темой и английским языком прогона."""
    state = _run(run_id, ws_id, frame, status, subject=kw.pop("subject", "topic"), **kw)
    run_language.store(rs.run_dir(run_id), "en")
    return state


def _en_waiting(run_id: str = "WS-1-a") -> rs.RunState:
    state = _en_run(run_id, "WS-1", "customer", "waiting_interview")
    assert state.interview is not None
    state.interview["session_id"] = f"sess-{run_id}"
    rs.save(state)
    return state


def _all(capsys: pytest.CaptureFixture[str]) -> str:
    got = capsys.readouterr()
    return got.out + got.err


# --- словарь группы ---


def test_group_dictionary_is_english() -> None:
    for ru, en in i18n_en_cmd.EN_CMD.items():
        assert i18n._CYRILLIC.search(ru), ru
        assert not i18n._CYRILLIC.search(en), en


# --- отказы до журнала и выбор прогона ---


def test_first_run_needs_subject(env: Env, capsys) -> None:  # noqa: F811
    assert env.run("run") == 2
    text = _clean(_all(capsys))
    assert "no unfinished run" in text
    assert "first launch: dfl run --subject '<subject>'" in text


def test_several_unfinished_runs(env: Env, capsys) -> None:  # noqa: F811
    _en_run("WS-1-a", "WS-1", "customer", "brief_ready", subject="one")
    _en_run("WS-2-a", "WS-2", "customer", "brief_ready", subject="two")
    assert env.run("run") == 2
    text = _clean(_all(capsys))
    assert "there are several unfinished runs: WS-1-a, WS-2-a" in text
    assert "the same for dfl answer, dfl abandon" in text


def test_new_subject_while_unfinished(env: Env, capsys) -> None:  # noqa: F811
    _en_run("WS-1-a", "WS-1", "customer", "brief_ready")
    assert env.run("run", "--subject", "other") == 2
    text = _clean(_all(capsys))
    assert "the repo's pipeline is not finished (WS-1-a)" in text
    assert "dfl abandon abandons it" in text


def test_unreadable_ledger_refuses(env: Env, capsys) -> None:  # noqa: F811
    _broken("WS-1-a")
    assert env.run("run", "--subject", "new") == 2
    text = _clean(_all(capsys))
    assert "the run journal is unreadable" in text


def test_repo_not_prepared(env: Env, capsys) -> None:  # noqa: F811
    (env.tmp / "target" / dfl.INIT_FILES[0]).unlink()
    assert env.run("run", "--subject", "new") == 2
    text = _clean(_all(capsys))
    assert "the repo is not prepared" in text and dfl.INIT_FILES[0] in text


# --- dfl status ---


def test_status_blocks(env: Env, monkeypatch, capsys) -> None:  # noqa: F811
    _status_target(env, monkeypatch)
    _en_run("WS-1-a", "WS-1", "customer", "brief_ready", subject="t1")
    eng = _en_run("WS-1-eng-b", "WS-1-eng", "engineer", "completed", subject="t1")
    _accepted(eng)
    _en_run("WS-2-a", "WS-2", "customer", "stopped_interview", subject="t2")
    _en_run("WS-3-a", "WS-3", "customer", "brief_ready", subject="t3")
    merge = _en_run("WS-4-a", "WS-4", "customer", "waiting_human_merge", subject="t4")
    merge.pr = 12
    rs.save(merge)
    _en_run("WS-5-a", "WS-5", "customer", "waiting_human_merge", subject="t5")
    _en_run("WS-6-a", "WS-6", "customer", "waiting_interview", subject="t6")
    _broken("WS-7-a")
    assert env.run("status") == 0
    text = _clean(_all(capsys))
    assert f"next: merge {URL} — the pipeline is finished\n" in text
    assert "next: dfl run — opens the brief PR" in text
    assert "sort out the reason above and dfl run (or dfl abandon abandons it)" in text
    assert "merge https://github.com/o/alpha/pull/12, then dfl run" in text
    assert "merge the run's PR, then dfl run" in text
    assert "next: answer: dfl answer --file answer.yaml" in text
    assert "WS-7-a  unreadable: " in text


def test_status_finished_pipeline(env: Env, monkeypatch, capsys) -> None:  # noqa: F811
    _status_target(env, monkeypatch)
    eng = _en_run("WS-1-eng-b", "WS-1-eng", "engineer", "completed")
    result = {"url": URL, "merged": True, "reviewed": True}
    eng.ops["code-accept"] = {"status": "completed", "result": result}
    rs.save(eng)
    assert env.run("status") == 0
    text = _clean(_all(capsys))
    assert f"the pipeline is finished ({URL} merged)" in text
    assert "a new subject: dfl run --subject '<subject>'" in text


def test_status_stopped_chain(env: Env, monkeypatch, capsys) -> None:  # noqa: F811
    _status_target(env, monkeypatch)
    _en_run("WS-1-a", "WS-1", "customer", "brief_ready")
    _en_run("WS-1-eng-b", "WS-1-eng", "engineer", "completed")
    assert env.run("status") == 0
    text = _clean(_all(capsys))
    assert "the pipeline stopped after the run" in text
    assert "(or dfl abandon abandons it)" in text


# --- шаги конвейера ---


def test_brief_waits_for_merge(env: Env, capsys) -> None:  # noqa: F811
    _en_run("WS-1-a", "WS-1", "customer", "brief_ready")
    env.forge.branches["brief/WS-1"] = [5]
    env.forge.states[5] = "OPEN"
    assert env.run("run") == 0
    text = _clean(_all(capsys))
    assert "the brief awaits your merge: https://github.com/o/alpha/pull/5" in text


@pytest.mark.parametrize("step", ["propose", "approve"])
def test_brief_step_failure(env: Env, monkeypatch, capsys, step: str) -> None:  # noqa: F811
    _en_run("WS-1-a", "WS-1", "customer", "brief_ready")
    env.forge.branches["brief/WS-1"] = [5]
    env.forge.states[5] = "MERGED"
    monkeypatch.setattr(bt, "main", lambda argv: 3 if argv[0] == step else 0)
    assert env.run("run") == 3
    text = _clean(_all(capsys))
    assert f"brief: {step} finished with code 3" in text


@pytest.mark.parametrize(
    ("prs", "expected"),
    [([], "brief/WS-1 has no PR"), ([5, 6], "brief/WS-1 has PRs: [5, 6]")],
)
def test_brief_pr_count(env: Env, capsys, prs: list[int], expected: str) -> None:  # noqa: F811
    _en_run("WS-1-a", "WS-1", "customer", "brief_ready")
    env.forge.branches["brief/WS-1"] = prs
    env.forge.states.update(dict.fromkeys(prs, "OPEN"))
    assert env.run("run") == 2
    text = _clean(_all(capsys))
    assert expected in text and "exactly one was expected" in text


def test_closed_brief_pr(env: Env, capsys) -> None:  # noqa: F811
    _en_run("WS-1-a", "WS-1", "customer", "brief_ready")
    env.forge.branches["brief/WS-1"] = [5]
    env.forge.states[5] = "CLOSED"
    assert env.run("run") == 2
    text = _clean(_all(capsys))
    assert "brief PR [5] is closed without a merge" in text


def test_accepted_code_pr_line(env: Env, capsys) -> None:  # noqa: F811
    _en_run("WS-1-a", "WS-1", "customer", "brief_ready")
    _accepted(_en_run("WS-1-eng-b", "WS-1-eng", "engineer", "running"))
    assert env.run("run", "--subject", "topic") == 0
    text = _clean(_all(capsys))
    assert f"the code PR is checked: {URL}; merging is up to you" in text


def test_merged_code_pr_lines() -> None:
    eng = _en_run("WS-1-eng-b", "WS-1-eng", "engineer", "completed")
    with i18n.language("en"):
        eng.ops["code-accept"] = {"result": {"reviewed": False}}
        assert "without automatic acceptance" in _clean(dfl._accepted_line(eng, URL))
        eng.ops["code-accept"] = {"result": {"merged": True, "reviewed": True}}
        assert "merged by a human" in _clean(dfl._accepted_line(eng, URL))


# --- итог шага ---


def test_step_outcome_lines(env: Env, monkeypatch, capfd) -> None:  # noqa: F811
    _bind_streams(monkeypatch)
    monkeypatch.setattr(spec_loop, "main", lambda argv: 3)
    assert env.run("run", "--subject", "t") == 3
    out, err = _read(capfd)
    assert "the step finished with code 3" in _clean(out + err)
    assert "details: dfl log" in err


def test_step_outcome_status_and_state_lines(env: Env, monkeypatch, capfd) -> None:  # noqa: F811
    _bind_streams(monkeypatch)
    _step_leaves(monkeypatch, env, "running", ops={"need": {"status": "completed"}})
    assert env.run("run", "-vv", "--subject", "тема") == 0
    out, err = _read(capfd)
    text = _clean(out + err, "тема")  # тема — слова человека (фикстура `_run`)
    assert "run WS-1-a: running" in text
    assert "WS-1-a · customer · running" in text and "steps: need" in text
    assert env.run("run", "-vv") == 0
    out, _ = _read(capfd)
    assert "steps: —" in out


def test_state_line_names_wave() -> None:
    state = _en_run("WS-1-eng-b", "WS-1-eng", "engineer", "running")
    state.pr, state.wave = 7, 2
    with i18n.language("en"):
        lines = dfl._state_lines({}, state)
    assert lines[0] == "WS-1-eng-b · engineer · running · PR #7 · wave 2"


def test_unreadable_question_points_to_interview(env: Env, monkeypatch, capfd) -> None:  # noqa: F811
    _bind_streams(monkeypatch)
    _step_leaves(monkeypatch, env, dfl.WAITING)

    def status(session_id: str, cwd: Path) -> None:
        raise OSError("uv not found")

    monkeypatch.setattr(dfl, "_discovery_status", status)
    assert env.run("run", "--subject", "тема") == 0
    out, err = _read(capfd)
    text = _clean(out + err, "тема")
    assert "run WS-1-a awaits an answer; the question: dfl interview" in text


def test_stopped_run_names_cause(env: Env, monkeypatch, capfd) -> None:  # noqa: F811
    _bind_streams(monkeypatch)

    def spec_main(argv: list[str]) -> int:
        _run("WS-1-a", "WS-1", "customer", "stopped_need", subject="t")
        reason = rs.run_dir("WS-1-a") / "stop-reason.txt"
        reason.write_text("no access to the repo\n", encoding="utf-8")
        return 0

    monkeypatch.setattr(spec_loop, "main", spec_main)
    assert env.run("run", "--subject", "t") == 0
    out, err = _read(capfd)
    text = _clean(out + err)
    assert "run WS-1-a stopped: no access to the repo\n" in text


def test_unchanged_outcome_and_awaiting_review() -> None:
    state = _en_run("WS-1-a", "WS-1", "customer", "running")
    with i18n.language("en"):
        assert dfl._unchanged_outcome(state, 0) == (
            "run WS-1-a was not changed by the step: running"
        )
        assert dfl._unchanged_outcome(state, 4).startswith(
            "the step finished with code 4; run WS-1-a"
        )
        state.status = dfl.runner.WAITING_OWNER_REVIEW
        assert dfl._outcome(state, 0) == "run WS-1-a awaits a stage review: dfl run"


def test_round_limit_summary(capsys) -> None:
    key = ("requirements", "requirements-vs-charter", "R1")
    with i18n.language("en"):
        dfl._say_not_converged({key}, {key}, er.PaidCalls())
    text = _clean(_all(capsys))
    assert (
        "did not converge in 2 rounds: requirements/requirements-vs-charter/R1; "
        "repeating — a sign of devtools#728" in text
    )
    assert "next: dfl run — one more round (paid calls)" in text


# --- dfl answer ---


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["--question", "q"], "--question and --supersede go only together"),
        (["--supersede", "--file", "a.yaml"], "--supersede needs --question"),
        ([], "without a terminal: dfl answer --file answer.yaml"),
        (["--items", "i.json"], "--items and --id go only together"),
        (
            ["--items", "i.json", "--id", "x", "--file", "a.yaml"],
            "--items cannot be combined with --file",
        ),
    ],
)
def test_answer_argument_refusals(
    env: Env,  # noqa: F811
    capsys,
    argv: list[str],
    expected: str,
) -> None:
    _en_waiting()
    assert env.run("answer", *argv) == 2
    assert expected in _clean(_all(capsys))


def test_answer_when_not_waiting(env: Env, capsys) -> None:  # noqa: F811
    _en_run("WS-1-a", "WS-1", "customer", "running")
    (env.tmp / "target" / "answer.yaml").write_text("text: yes\n", encoding="utf-8")
    assert env.run("answer", "--file", "answer.yaml") == 2
    text = _clean(_all(capsys))
    assert "run WS-1-a does not await an answer (status running)" in text


def test_answer_missing_file_shows_format(env: Env, capsys) -> None:  # noqa: F811
    _en_waiting()
    assert env.run("answer", "--file", "nope.yaml") == 2
    text = _clean(_all(capsys))
    assert "no answer file" in text and "the answer file is YAML" in text
    assert "text: |" in text and "entries:" in text


def test_answer_refused_by_discovery(env: Env, monkeypatch, capsys) -> None:  # noqa: F811
    _en_waiting()
    (env.tmp / "target" / "answer.yaml").write_text("text: yes\n", encoding="utf-8")
    monkeypatch.setattr(dfl, "_discovery_answer", Discovery(code=1))
    assert env.run("answer", "--file", "answer.yaml") == 2
    text = _clean(_all(capsys))
    assert "discovery did not accept the answer (payload missing text)" in text
    assert "and repeat dfl answer" in text


def test_answer_chat_needs_claude(env: Env, monkeypatch, capsys) -> None:  # noqa: F811
    _en_waiting()
    monkeypatch.setattr(dfl, "_is_tty", lambda: True)
    monkeypatch.setattr(dfl, "_author_is_claude", lambda: False)
    assert env.run("answer") == 2
    text = _clean(_all(capsys))
    assert "the interview as a conversation needs harness.author = claude" in text


def test_items_file_refusals(tmp_path: Path) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    empty = tmp_path / "empty.json"
    empty.write_text(json.dumps({"text": " "}), encoding="utf-8")
    with i18n.language("en"):
        with pytest.raises(dfl.DflError) as not_json:
            dfl._read_items(broken)
        with pytest.raises(dfl.DflError) as no_text:
            dfl._read_items(empty)
    assert "was not read as JSON\nthe layout file is JSON" in _clean(
        str(not_json.value)
    )
    assert 'has no non-empty "text"' in _clean(str(no_text.value))


# --- dfl interview / dfl correct ---


def test_interview_refusals(env: Env, capsys) -> None:  # noqa: F811
    _en_run("WS-1-a", "WS-1", "customer", "brief_ready")  # без session_id
    assert env.run("interview") == 2
    text = _clean(_all(capsys))
    assert "no interview is running" in text
    assert "start: dfl run --subject '<subject>'" in text


def test_interview_json_label_goes_through_catalog(env: Env, monkeypatch) -> None:  # noqa: F811
    state = _en_waiting()
    action = {"question_id": "q", "coverage_key": "goals", "question_text": "Why?"}
    reply = dfl.iv.DiscoveryReply(20, {"next_action": action}, "")
    with i18n.language("en"):
        data = dfl._interview_data(state, _session_view(), reply)
    # название темы — ключ каталога группы «интервью»: до слияния — промах
    assert data["question"]["label"] in {"goals", TOPIC_LABELS["goals"]}
    assert i18n.misses() <= FOREIGN_LABELS


def test_correct_asks_to_clarify(env: Env, monkeypatch, capsys) -> None:  # noqa: F811
    _en_waiting()
    monkeypatch.setattr(dfl, "load_session", lambda sid: _session_view())
    _claude_agent_returning(monkeypatch, '{"items": [], "ask": "What exactly?"}')
    assert env.run("correct", "change it") == 0
    text = _clean(_all(capsys))
    assert "Clarify: What exactly? — repeat dfl correct" in text


def test_correct_after_completed_interview(env: Env, capsys) -> None:  # noqa: F811
    state = _en_waiting()
    assert state.interview is not None
    state.interview["completed_at"] = "2026-01-01T00:00:00Z"
    rs.save(state)
    assert env.run("correct", "change it") == 2
    text = _clean(_all(capsys))
    assert "the interview is finished, the brief is already built" in text


# --- dfl abandon ---


def test_abandon(env: Env, capsys) -> None:  # noqa: F811
    _en_run("WS-1-a", "WS-1", "customer", "brief_ready")
    assert env.run("abandon") == 0
    text = _clean(_all(capsys))
    assert "abandoned: WS-1-a → " in text
    assert "the pipeline's open PRs (brief, tasks) are left untouched" in text


def test_abandon_unknown_subject(env: Env, capsys) -> None:  # noqa: F811
    _en_run("WS-1-a", "WS-1", "customer", "brief_ready")
    with i18n.language("en"), pytest.raises(dfl.DflError) as refused:
        dfl._existing_customer([], "other")
    assert "no unfinished pipeline with the subject 'other'" in str(refused.value)


# --- dfl log ---


def test_log_commands(env: Env, monkeypatch, capfd) -> None:  # noqa: F811
    _bind_streams(monkeypatch)
    assert env.run("log") == 0
    out, _ = _read(capfd)
    assert out.strip() == "no logs"
    assert env.run("run", "--subject", "t") == 0
    _read(capfd)
    assert env.run("log", "--list") == 0
    out, _ = _read(capfd)
    assert " run code 0" in _clean(out)
    assert env.run("log") == 0
    out, _ = _read(capfd)
    # последняя строка лога читается обратно (`runlog.EXIT_PREFIX`) — русская
    text = _clean(out, runlog.EXIT_PREFIX)
    assert text.startswith("# dfl run --subject t level 0\n")
    assert env.run("log", "-n", "5") == 2
    _, err = _read(capfd)
    assert "there are 1 logs, but number 5 from the end was requested" in _clean(err)


def test_log_write_failures(env: Env, monkeypatch, capfd) -> None:  # noqa: F811
    _bind_streams(monkeypatch)

    def refuse(*args: object, **kwargs: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(runlog, "open_log", refuse)
    assert env.run("run", "--subject", "t") == 0
    _, err = _read(capfd)
    assert "the log cannot be written: disk full" in _clean(err)


def test_verbosity_warning(env: Env, monkeypatch, capfd) -> None:  # noqa: F811
    _bind_streams(monkeypatch)
    monkeypatch.setenv(output.VERBOSITY_ENV, "many")
    assert env.run("status") in (0, 2)
    _, err = _read(capfd)
    # уровень разбирается до языка вызова: предупреждение — на языке справки
    assert "DFL_VERBOSITY='many'" in err
    with i18n.language("en"):
        _level, warning = output.verbosity_from_env({output.VERBOSITY_ENV: "x"})
    assert warning == "DFL_VERBOSITY='x' is not an integer ≥ 0 — using level 0"


# --- пауза на просмотр enterprise-этапа ---


def test_owner_pause_remark_round(env: Env, monkeypatch, capfd) -> None:  # noqa: F811
    """Экран паузы, правка по замечанию и вопрос об удалении — по-английски;
    автору уходят английские указания (сам промпт правки — `governance/`)."""
    remark = "drop the second decision"  # слова человека
    _setup(env, monkeypatch, remark, "", "remove", "next")
    calls = _author(monkeypatch, NO_D02)
    assert env.run("run", "--subject", "t") == 0
    out, err = _read(capfd)
    text = _clean(out + err, D02_TITLE)
    assert "stage “design” is ready and passed the check — take a look:" in text
    assert "remarks on stage “design” — revision" in text
    assert "Remove D-02" in text
    assert calls[0][2] == "none"
    assert calls[0][3] == f"- owner's remark: {remark}"
    assert run_language.load(rs.run_dir(RUN_ID)) == "en"
    assert _design(env).read_text(encoding="utf-8") != DESIGN


def test_owner_pause_needs_claude(env: Env, monkeypatch, capfd) -> None:  # noqa: F811
    _setup(env, monkeypatch)
    monkeypatch.setattr(dfl, "_author_is_claude", lambda: False)
    assert env.run("run", "--subject", "t") == 0
    out, err = _read(capfd)
    text = _clean(out + err)
    assert "remarks at the pause are supported only with the claude author" in text


def test_pause_already_passed_refusal(env: Env) -> None:  # noqa: F811
    state = _en_run(RUN_ID, "WS-1", "customer", "running")
    state.wave = 4
    rs.save(state)
    with i18n.language("en"), pytest.raises(dfl.DflError) as refused:
        dfl._write_pause_op(state, complete=True)
    assert "is no longer at the review pause of wave 4" in _clean(str(refused.value))


# --- интервью разговором (lite/interview_chat.py) ---


def test_chat_headers_and_follow_up(capsys) -> None:
    disc = chat_fixtures.Discovery(questions=chat_fixtures.QUESTIONS[:1])
    ask = {"items": [{"prefix": "G", "body": "Check"}], "ask": "How will we know?"}
    agent = chat_fixtures._agent(ask, chat_fixtures.G_ITEM)
    read = chat_fixtures._reader("Reconcile payments", "", "Half an hour", "")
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
    out = capsys.readouterr().out
    question = chat_fixtures.QUESTIONS[0][2]  # текст вопроса — подделка discovery
    _clean(out, question, TOPIC_LABELS["goals"])
    assert "Question 1 (" in out and "Clarification: How will we know?" in out
    assert "Clarification: How will we know?\nHalf an hour" in agent.prompts[1]


def test_chat_refusal_note_follows_run_language() -> None:
    seen: list[str] = []
    with_note = ic._with_note(seen.append, "bad payload", "en")
    with_note("PROMPT")
    assert seen == [
        (
            "PROMPT\n\nThe previous collected answer was not accepted by discovery: "
            "bad payload. Fix the items with this reason in mind."
        )
    ]
    assert "Прошлый собранный ответ" in ic._REFUSAL_NOTE["ru"]
    assert ic._with_note(seen.append, "", "en") == seen.append


# --- мелкие модули шага ---


@pytest.mark.parametrize(
    ("key", "text", "expected"),
    [
        ("functions", "words", "here — only “skip”"),
        ("nfr:latency", "words", "here — only “skip” or “unknown”"),
    ],
)
def test_pending_interview_refusals(key: str, text: str, expected: str) -> None:
    rec = {"key": key, "id": "q-1"}
    with i18n.language("en"):
        reason = pending.check(pending.INTERVIEW_REPAIR, text, rec)
        unknown = pending.check("other", text)
    assert reason is not None and expected in _clean(reason)
    assert "dfl answer --items <file> --id q-1" in reason
    assert unknown == "unknown question kind: other"


def test_pending_accepts_english_words_in_both_modes() -> None:
    for lang in i18n.LANGS:
        with i18n.language(lang):
            assert pending.check(pending.REVIEW, "next") is None
            assert pending.check(pending.REVIEW, "дальше") is None
            assert pending.check(pending.MANUAL, "passed") is None
            assert pending.check(pending.MANUAL, "выполнено") is None
            assert pending.check(pending.INTERVIEW_QUESTION, "skip", {}) is None
            assert pending.check(pending.INTERVIEW_QUESTION, "пропустить", {}) is None


def test_edge_memory_questions() -> None:
    with i18n.language("en"):
        for question in (edge_memory.RETURNED, edge_memory.STALE, edge_memory.AGAIN):
            assert _clean(i18n.t(question)).endswith("What do we do?")


def test_small_module_messages(tmp_path: Path, monkeypatch, capsys) -> None:
    root = tmp_path / "personal"
    (root / "broken").mkdir(parents=True)
    (root / "broken" / "run.json").write_text("{", encoding="utf-8")
    monkeypatch.setattr(personal_state, "PERSONAL_ROOT", root)
    with i18n.language("en"):
        assert personal_state.active_for(SLUG) is None
        with pytest.raises(ValueError, match="is not of the personal path"):
            nodes._filename("charter")
        assert "nowhere to keep" in i18n.t(owner_review.NO_STORE)
        assert "(dfl log); repeat dfl run" in i18n.t(dfl.CHAIN_STOPPED_HINT)
    assert "a personal run is unreadable, skipped: " in _clean(_all(capsys))
