"""Английский режим группы «репо и установка» (#769, срез 2).

Модули: `lite/init_repo.py`, `lite/install.py`, `lite/report.py`,
`lite/stop_findings.py`, `lite/failure_log.py`. Настоящие пути кода гоняются
на фикстурах русских тестов этих модулей под `language=en`; в выводе нет
кириллицы, кроме названных источников: текста находок (его пишут ревьюер и
`governance/`) и слов пользователя.
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest

from governance import brief_tools as bt
from governance import df_config
from governance import run_state as rs
from lite import dfl, i18n, install
from lite import failure_log as fl
from lite import init_repo as ir
from lite import report as rp
from lite import stop_findings as sf
from lite.i18n_en import EN
from lite.i18n_en_repo import EN_REPO
from lite.output import refusal, split_refusal
from tests.personal_en import cyrillic
from tests.test_lite_init_repo import (  # noqa: F401
    DEVTOOLS,
    LABEL_CALL,
    PR_URL,
    REVIEW_RULE,
    SLUG,
    _done,
    _pr,
    work,
)
from tests.test_lite_init_repo import FakeGh as InitGh
from tests.test_lite_init_repo import _git as repo_git
from tests.test_lite_install import (  # noqa: F401
    Recorder,
    Remote,
    _no_login,
    comp,
    remote,
    root,
    write_run,
)
from tests.test_lite_install import git as install_git
from tests.test_lite_report import ISSUE
from tests.test_lite_report import FakeGh as ReportGh
from tests.test_lite_stop_findings import (  # noqa: F401
    ERROR_EDGE,
    MAJOR,
    MINOR,
    NO_FINDINGS,
    _write,
    run,
)

#: Текст находок пишут ревьюер edge-check и гейт (`governance/`), не `lite/`.
FINDING_TEXTS = (
    "Цель G-03 не покрыта",
    "критерий FR-05 субъективен",
    "ревьюер упал",
    "сирота",
)


@pytest.fixture(autouse=True)
def _clean_language() -> Iterator[None]:
    """Каждый тест начинает без промахов каталога и возвращает `ru`."""
    i18n.reset_misses()
    yield
    i18n.set_language("ru")
    assert i18n.misses() == frozenset()


@pytest.fixture()
def en() -> Iterator[None]:
    with i18n.language("en"):
        yield


def _english(text: str, allowed: tuple[str, ...] = ()) -> None:
    assert cyrillic(text, allowed) == [], text


# --- словарь группы ---------------------------------------------------------


def test_refusal_translations_keep_the_split() -> None:
    """Отказ делится по первому « — » вне кавычек: апостроф до него в
    переводе съел бы «что сделать»."""
    for ru, en_text in EN_REPO.items():
        ru_parts, en_parts = split_refusal(ru), split_refusal(en_text)
        assert bool(ru_parts[1]) == bool(en_parts[1]), ru


def test_report_frame_survives_redaction(en: None) -> None:
    """Шапка и подвал отчёта проходят `redact`: перевод не должен выглядеть
    секретом (`token:` и т. п.), иначе строка будет скрыта."""
    for ru in EN_REPO:
        text = i18n.t(ru)
        assert rp.redact(text, Path("/nonexistent-home")) == text, ru


# --- init_repo --------------------------------------------------------------


def _init(work: Path, gh: InitGh) -> int:  # noqa: F811
    return ir.init_repo(work, DEVTOOLS, gh)


def test_init_repo_happy_path_english(work: Path, en: None, capsys) -> None:  # noqa: F811
    gh = InitGh()
    assert _init(work, gh) == 0
    captured = capsys.readouterr()
    assert f"the setup PR is open: {PR_URL}" in captured.out
    _english(captured.out + captured.err)
    create = gh.called("pr", "create")[0]
    title = create[create.index("--title") + 1]
    body = create[create.index("--body") + 1]
    assert title == "DarkFactory: repo setup (dfl init-repo)"
    assert "You merge this PR" in body and "- `.gitignore` (missing lines)" in body
    assert "/docs/darkfactory-for-colleagues.en.md\n" in body
    _english(title + body)
    label = gh.called("label", "create")[0]
    assert label[2] == bt.LABEL
    _english(label[label.index("--description") + 1])
    subject = repo_git(work, "log", "-1", "--format=%s", f"origin/{ir.INIT_BRANCH}")
    assert subject == title


def test_init_repo_existing_pr_english(work: Path, en: None, capsys) -> None:  # noqa: F811
    gh = InitGh()
    gh.answers[("pr", "list")] = _done(json.dumps([_pr()]))
    assert _init(work, gh) == 0
    out = capsys.readouterr().out
    assert f"the setup PR is already open: {PR_URL}" in out
    _english(out)


def _refused(work: Path, gh: InitGh, capsys) -> str:  # noqa: F811
    assert _init(work, gh) == 2
    err = capsys.readouterr().err
    _english(err)
    assert "dfl init-repo: refusal (code 2)" in err and "  reason:" in err
    return err


PROTECTION = ("api", f"repos/{SLUG}/branches/main/protection")
CODE_OWNERS = {"required_pull_request_reviews": {"require_code_owner_reviews": 1}}


@pytest.mark.parametrize(
    ("key", "answer", "expected"),
    [
        (("pr", "list"), _done(json.dumps([_pr(author="mallory")])), "are not yours"),
        (("pr", "list"), _done("<html>nope"), "(pr list) was not parsed"),
        (("label", "list"), _done("<html>nope"), "(label list) was not parsed"),
        (("pr", "list"), _done("{}"), "(pr list) is not a list"),
        (("label", "list"), _done("{}"), "(label list) is not a list"),
        (("pr", "list"), _done("", "HTTP 502", 1), "PR were not read (PR list: HTTP"),
        (("api", "--paginate"), _done(json.dumps(REVIEW_RULE)), "required reviews: 1"),
        (("api", "--paginate"), _done("{"), "rulesets: the response was not parsed"),
        (PROTECTION, _done(json.dumps(CODE_OWNERS)), "code owner review: True"),
        (PROTECTION, _done("[]"), "branch protection: the response was not parsed"),
        (
            PROTECTION,
            _done("", "", 3),
            "branch rules were not read (branch protection: code 3)",
        ),
        (("api", "user"), _done("", "", 1), "could not find out your GitHub account"),
        (LABEL_CALL, _done("", "HTTP 500", 1), "the label was not put on"),
        (("label", "create"), _done("", "boom", 1), "was not created: boom"),
    ],
)
def test_init_repo_refusals_english(
    work: Path,  # noqa: F811
    en: None,
    capsys,
    key: tuple[str, str],
    answer: subprocess.CompletedProcess,
    expected: str,
) -> None:
    gh = InitGh()
    if key == ("api", "user"):
        gh.answers[("pr", "list")] = _done(json.dumps([_pr()]))
    gh.answers[key] = answer
    assert expected in _refused(work, gh, capsys)


def test_init_repo_label_refusals_english(work: Path, en: None, capsys) -> None:  # noqa: F811
    gh = InitGh()
    gh.answers[("label", "list")] = _done("", "HTTP 500", 1)
    assert "labels were not read (labels: HTTP 500)" in _refused(work, gh, capsys)
    # ветка осталась от прерванного запуска — следующий отказ называет чистку
    err = _refused(work, InitGh(), capsys)
    assert f"git branch -D {ir.INIT_BRANCH}" in err and "what to do:" in err


def test_init_repo_tree_refusals_english(work: Path, en: None, capsys) -> None:  # noqa: F811
    (work / "profiles").mkdir()
    (work / "profiles/team-exp.yaml").write_text("mine\n")
    repo_git(work, "add", ".")
    repo_git(work, "commit", "-m", "mine")
    repo_git(work, "push", "origin", "main")
    err = _refused(work, InitGh(), capsys)
    assert "destination files: profiles/team-exp.yaml" in err

    (work / "stray.txt").write_text("x\n")
    assert "working tree is not clean" in _refused(work, InitGh(), capsys)
    (work / "stray.txt").unlink()

    repo_git(work, "switch", "-c", "feature")
    err = _refused(work, InitGh(), capsys)
    assert "the repo is on branch 'feature', 'main' is needed" in err
    assert "what to do:  git switch main and repeat" in err


def test_init_repo_pr_create_failure_english(work: Path, en: None, capsys) -> None:  # noqa: F811
    gh = InitGh()
    gh.answers[("pr", "create")] = _done("", "HTTP 500", 1)
    err = _refused(work, gh, capsys)
    assert "the PR was not created: HTTP 500" in err


def test_init_repo_origin_head_note_english(work: Path, en: None, capsys) -> None:  # noqa: F811
    repo_git(work, "remote", "set-head", "origin", "-d")
    assert ir._default_branch(subprocess.run, work) == "main"
    out = capsys.readouterr().out
    assert "set-head origin -a" in out
    _english(out)


def test_init_repo_russian_subjects_unchanged() -> None:
    """Подлежащее отказа `_unread` раньше подставлялось заменой в готовой
    строке — русский текст тот же."""
    done = _done("", "boom", 1)
    tail = (
        " — это не «правил нет»; проверьте gh auth status и права на репо, "
        "затем повторите dfl init-repo"
    )
    assert ir._unread("rulesets", done) == (
        "правила ветки не прочитаны (rulesets: boom)" + tail
    )
    assert ir._unread("список PR", done, ir.PRS) == (
        "PR не прочитаны (список PR: boom)" + tail
    )
    assert ir._unread("метки", done, ir.LABELS) == (
        "метки не прочитаны (метки: boom)" + tail
    )


# --- install ----------------------------------------------------------------


def _components(tmp_path: Path, remote: Remote) -> Path:  # noqa: F811
    sha = remote.commit("one")
    comps = tmp_path / "components.toml"
    comps.write_text(
        'schema = "darkfactory-components/v1"\n'
        f'[repos.comp]\nurl = "{remote.url}"\nsha = "{sha}"\n'
    )
    return comps


def _install_main(tmp_path: Path, comps: Path, **kw: object) -> int:
    dt = tmp_path / "ws" / "devtools"
    dt.mkdir(parents=True, exist_ok=True)
    args: dict[str, object] = {
        "runs_root": tmp_path / "runs",
        "devtools": dt,
        "components": comps,
        "config_path": tmp_path / "cfg" / "config.toml",
        "bin_dir": tmp_path / "bin",
        "skills_dir": tmp_path / "skills",
        "run": Recorder(),
    }
    args.update(kw)
    return install.main(["--login", "bob"], **args)  # type: ignore[arg-type]


def test_install_language_from_environment(
    tmp_path: Path,
    remote: Remote,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capsys,
) -> None:
    """`install.sh` идёт вне `dfl`: язык берёт сам, из `DFL_LANG`."""
    monkeypatch.setenv("DFL_LANG", "en")
    assert _install_main(tmp_path, _components(tmp_path, remote)) == 0
    captured = capsys.readouterr()
    skill = tmp_path / "skills" / "darkfactory"
    assert f"Skill: {skill}" in captured.out
    assert "Component comp @ " in captured.out and "Config written: " in captured.out
    assert f"Wrapper: {tmp_path / 'bin' / 'dfl'}" in captured.out
    assert "Add to PATH: export PATH=" in captured.out
    _english(captured.out + captured.err)
    marker = (skill / install.SKILL_MARKER).read_text(encoding="utf-8")
    launcher = (tmp_path / "bin" / "dfl").read_text(encoding="utf-8")
    assert marker.startswith("Installed by DarkFactory install.sh")
    assert launcher.startswith("#!/bin/sh\n# DarkFactory (test mode)")
    assert 'python -m lite.dfl --cwd "$here" "$@"' in launcher
    _english(marker + launcher)
    assert i18n.current() == "ru"  # язык установки не остаётся в процессе


@pytest.mark.parametrize("value", [None, "", "de"])
def test_install_default_language_is_english(
    tmp_path: Path,
    remote: Remote,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capsys,
    value: str | None,
) -> None:
    """Без `DFL_LANG` и при недопустимом значении установка — по-английски."""
    if value is None:
        monkeypatch.delenv("DFL_LANG", raising=False)
    else:
        monkeypatch.setenv("DFL_LANG", value)
    assert _install_main(tmp_path, _components(tmp_path, remote)) == 0
    captured = capsys.readouterr()
    assert f"Skill: {tmp_path / 'skills' / 'darkfactory'}" in captured.out
    _english(captured.out + captured.err)
    marker = tmp_path / "skills" / "darkfactory" / install.SKILL_MARKER
    assert marker.read_text(encoding="utf-8").startswith("Installed by DarkFactory")


def test_install_russian_on_request(
    tmp_path: Path,
    remote: Remote,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capsys,
) -> None:
    """`DFL_LANG=ru` — установка по-русски, байт в байт как раньше."""
    monkeypatch.setenv("DFL_LANG", "ru")
    assert _install_main(tmp_path, _components(tmp_path, remote)) == 0
    assert f"Скил: {tmp_path / 'skills' / 'darkfactory'}" in capsys.readouterr().out
    marker = tmp_path / "skills" / "darkfactory" / install.SKILL_MARKER
    assert marker.read_text(encoding="utf-8") == install.SKILL_MARKER_TEXT


def test_install_marker_language_does_not_matter(tmp_path: Path) -> None:
    """Метку читают только по наличию файла: английская копия заменяется
    русской установкой и наоборот."""
    with i18n.language("en"):
        dest = install.write_skill(tmp_path / "skills")
    install.check_skill_target(dest)
    assert install.write_skill(tmp_path / "skills") == dest
    assert (dest / install.SKILL_MARKER).read_text("utf-8") == install.SKILL_MARKER_TEXT
    with i18n.language("en"):
        install.check_skill_target(dest)


def test_install_refusals_english(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    monkeypatch.setenv("DFL_LANG", "en")
    comps = tmp_path / "components.toml"
    comps.write_text('schema = "darkfactory-components/v1"\n')

    runs = tmp_path / "runs"
    write_run(runs, "r1", "waiting_human_merge")
    assert _install_main(tmp_path, comps) == 2
    err = capsys.readouterr().err
    assert "There are unfinished DarkFactory runs: r1" in err and "dfl abandon" in err
    _english(err)

    cfg = tmp_path / "config.toml"
    cfg.write_text('mode = "strict"\n')
    assert (
        _install_main(tmp_path, comps, runs_root=tmp_path / "none", config_path=cfg)
        == 0
    )
    err = capsys.readouterr().err
    assert "dfl works only in test mode" in err
    _english(err)

    foreign = tmp_path / "foreign" / "darkfactory"
    foreign.mkdir(parents=True)
    code = _install_main(
        tmp_path, comps, runs_root=tmp_path / "none", skills_dir=tmp_path / "foreign"
    )
    err = capsys.readouterr().err
    assert code == 1 and "Installation error: " in err
    assert "was not installed by install.sh" in err
    _english(err)

    def boom(root: Path, comps: list, run: object) -> None:  # noqa: F811
        raise subprocess.CalledProcessError(1, ["uv", "sync"])

    monkeypatch.setattr(install, "check_components", boom)
    assert _install_main(tmp_path, comps, runs_root=tmp_path / "none") == 1
    err = capsys.readouterr().err
    assert "Installation error: uv sync exited with code 1" in err
    _english(err)


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ('schema = "x"\n', "expected schema = 'darkfactory-components/v1'"),
        (
            'schema = "darkfactory-components/v1"\n[repos.a]\nurl = "u"\nsha = "1"\n',
            "the sha of a is not 40-hex: '1'",
        ),
        (
            f'schema = "darkfactory-components/v1"\n[repos.a]\nsha = "{"a" * 40}"\n',
            "a has no url",
        ),
    ],
)
def test_install_components_errors_english(
    tmp_path: Path, en: None, body: str, expected: str
) -> None:
    path = tmp_path / "components.toml"
    path.write_text(body)
    with pytest.raises(install.InstallError) as err:
        install.load_components(path)
    assert expected in str(err.value)
    _english(str(err.value))


def test_install_clone_errors_english(
    remote: Remote,  # noqa: F811
    root: Path,  # noqa: F811
    tmp_path: Path,
    en: None,
) -> None:
    sha = remote.commit("one")
    pinned = comp(remote, sha)

    def error() -> str:
        with pytest.raises(install.InstallError) as err:
            install.sync_component(root, pinned, Recorder())
        _english(str(err.value))
        return str(err.value)

    (root / "comp").mkdir()
    assert "exists but it is not a git repository" in error()
    (root / "comp").rmdir()

    install.sync_component(root, pinned, Recorder())
    (root / "comp" / "f.txt").write_text("dirty")
    assert "local changes" in error()
    install_git("checkout", "--", "f.txt", cwd=root / "comp")

    install_git("switch", "-c", "side", cwd=root / "comp")
    assert "a detached HEAD was expected" in error()
    install_git("checkout", "--detach", sha, cwd=root / "comp")

    other = Remote(tmp_path, "other")
    install_git("remote", "set-url", "origin", other.url, cwd=root / "comp")
    assert "does not match" in error()

    bad_url = "file:///nonexistent/x.git"
    install_git("remote", "set-url", "origin", bad_url, cwd=root / "comp")
    broken = install.Component("comp", bad_url, sha, False)
    with pytest.raises(install.InstallError) as err:
        install.sync_component(root, broken, Recorder())
    text = str(err.value)
    assert "git fetch in " in text and " failed: " in text
    assert "check the network" in text and "repeat install.sh" in text


def test_install_git_failure_without_stderr_english(en: None) -> None:
    exc = subprocess.CalledProcessError(128, ["git"], stderr="")
    text = install._git_failure("clone", Path("/x"), exc)
    assert text == (
        "git clone in /x failed (code 128) — "
        "check the network and access to the repo, then repeat install.sh"
    )


def test_install_login_english(en: None, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(install.InstallError, match="--login <login>") as err:
        install._resolve_login(install._parse(["--yes"]), _no_login)
    _english(str(err.value))

    prompts: list[str] = []

    def eof(prompt: str) -> str:
        prompts.append(prompt)
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    with pytest.raises(install.InstallError, match="--login <login>") as err:
        install._resolve_login(install._parse([]), _no_login)
    _english(str(err.value) + "".join(prompts))
    assert prompts == ["GitHub login: "]

    def hinted(cmd: list[str], **kw: object) -> subprocess.CompletedProcess:
        return subprocess.CompletedProcess(cmd, 0, "alice\n", "")

    monkeypatch.setattr("builtins.input", lambda prompt: prompts.append(prompt) or "")
    assert install._resolve_login(install._parse([]), hinted) == "alice"
    assert prompts[-1] == "GitHub login [alice]: "

    with pytest.raises(install.InstallError) as err:
        install._resolve_login(install._parse([]), _no_login)
    assert str(err.value) == "no GitHub login given (--login)"


def test_install_help_english(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    monkeypatch.setenv("DFL_LANG", "en")
    with pytest.raises(SystemExit):
        install.main(["--help"])
    out = capsys.readouterr().out
    assert "GitHub login for the config" in out and "no questions" in out
    _english(out)
    assert i18n.current() == "ru"


# --- report -----------------------------------------------------------------


def _rec(**kw: object) -> fl.FailureRecord:
    """Запись сбоя английского вызова: причина и хвост — его же вывод."""
    base: dict[str, object] = {
        "command": "run",
        "argv": ["run"],
        "exit_code": 2,
        "time": "2026-11-12T00:00:00Z",
        "output_tail": ["line 1", "ghp_" + "q" * 36],
        "run_ids": [],
        "runs_note": "",
        "cwd_repo": "o/r",
        "cause": "there is no unfinished run",
    }
    base.update(kw)
    return fl.FailureRecord(**base)  # type: ignore[arg-type]


FACTS = rp.Facts(
    runs=[], versions={"devtools": "abc", "os": "Linux"}, config="mode = test"
)


def test_report_body_english(en: None) -> None:
    rep = rp.build(_rec(), FACTS)
    assert rep.title == f"[dfl-report] run: there is no unfinished run (fp {rep.fp})"
    for head in ("## Where it stopped", "## Output", "## Versions", "## Config"):
        assert head in rep.body
    assert "**Command:** `dfl run` — code 2, 2026-11-12T00:00:00Z, repo `o/r`" in (
        rep.body
    )
    assert "**Reason:** `there is no unfinished run`" in rep.body
    assert "no runs" in rep.body and "<hidden>" in rep.body
    assert rep.body.rstrip().splitlines()[-1] == f"fp {rep.fp}"
    _english(rep.title + rep.body)


def test_report_fingerprint_does_not_depend_on_report_language() -> None:
    """Отпечаток считается по записи сбоя, а не по языку показа отчёта."""
    with i18n.language("en"):
        english = rp.build(_rec(), FACTS).fp
    assert rp.build(_rec(), FACTS).fp == english


def test_report_runs_and_truncation_english(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, en: None
) -> None:
    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    monkeypatch.setattr(rp, "_versions", lambda: {"devtools": "abc"})
    monkeypatch.setattr(rp, "_config_line", lambda: "mode = test")
    (tmp_path / "runs" / "r1").mkdir(parents=True)
    (tmp_path / "runs" / "r1" / "run.json").write_text("{}")
    rec = _rec(
        run_ids=["r1"],
        runs_note=i18n.t(fl.UNCHANGED_NOTE),
        cwd_repo="",
        output_tail=["y" * 1000] * 200,
    )
    body = rp.build(rec, rp.collect_facts(rec)).body
    assert "repo `unknown`" in body
    assert (
        "- `r1`: status `not readable`, wave None, last operation `none`, PR None "
        "(the call did not change it)"
    ) in body
    assert "… (cut " in body and len(body) <= rp.BODY_LIMIT
    _english(body)


def test_report_facts_english(monkeypatch: pytest.MonkeyPatch, en: None) -> None:
    def broken(*a: object, **kw: object) -> object:
        raise df_config.ConfigError("broken toml")

    monkeypatch.setattr(df_config, "load", broken)
    assert rp._config_line() == "the config is not readable: broken toml"
    assert rp._cmd(["/nonexistent-tool"]).startswith("none (")
    assert rp._cmd(["git", "nonexistent-verb"]).startswith("none (code 1: ")

    def no_components() -> list[install.Component]:
        raise install.InstallError("no file")

    monkeypatch.setattr(rp, "load_components", no_components)
    monkeypatch.setattr(rp, "_cmd", lambda argv: "v1")
    assert rp._versions()["components"] == "none (no file)"
    monkeypatch.setattr(
        rp, "load_components", lambda: [install.Component("c", "u", "a" * 40, False)]
    )
    assert rp._versions()["c"] == "pin aaaaaaaaaaaa, HEAD v1"


@pytest.fixture()
def failed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(rp, "_versions", lambda: {"devtools": "abc"})
    monkeypatch.setattr(rp, "_config_line", lambda: "mode = test")
    monkeypatch.setattr(rp, "_profile", lambda: tmp_path / "gh-human")
    monkeypatch.setattr(rp, "report_repo", lambda: "o/devtools")
    cwd = tmp_path / "repo"
    cwd.mkdir()
    fl.write(cwd, _rec())
    return cwd


def _send(
    cwd: Path, gh: ReportGh, *, answer: str = "y", tty: bool = True
) -> tuple[int, list[str]]:
    asked: list[str] = []

    def ask(question: str) -> str:
        asked.append(question)
        return answer

    code = rp.run_report(cwd, print_only=False, gh=gh, ask=ask, is_tty=lambda: tty)
    return code, asked


def test_report_send_english(failed: Path, en: None, capsys) -> None:
    gh = ReportGh()
    code, asked = _send(failed, gh)
    assert code == 0 and gh.verbs() == ["issue list", "issue create"]
    assert asked == ["Send to o/devtools as a public issue? [y/N] "]
    out = capsys.readouterr().out
    assert "the report will be PUBLIC" in out and f"sent: {ISSUE}" in out
    _english(out + str(gh.calls[1][2]) + " ".join(gh.calls[1][0]))


def test_report_comment_and_decline_english(failed: Path, en: None, capsys) -> None:
    fp = rp.build(_rec(), rp.Facts()).fp
    listing = [{"number": 7, "url": ISSUE, "title": f"[dfl-report] x (fp {fp})"}]
    gh = ReportGh(listing=listing)
    code, asked = _send(failed, gh, answer="n")
    assert code == 0 and gh.verbs() == ["issue list"]
    assert asked == [f"Add a comment to {ISSUE}? [y/N] "]
    out = capsys.readouterr().out
    assert "not sent" in out
    _english(out)


def test_report_refusals_english(
    failed: Path, en: None, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    assert _send(failed, ReportGh(), tty=False)[0] == 2
    err = capsys.readouterr().err
    assert "dfl report: refusal (code 2)" in err
    assert "reason:      the report was not sent: no terminal to confirm in" in err
    _english(err)

    gh_down = ReportGh(rc=1)
    gh_down_call = gh_down.__call__

    def english_gh(argv: list[str], profile: Path | None, body: str | None = None):
        done = gh_down_call(argv, profile, body)
        return subprocess.CompletedProcess(argv, done.returncode, "", "")

    assert rp.run_report(
        failed, print_only=False, gh=english_gh, ask=lambda q: "y", is_tty=lambda: True
    )
    err = capsys.readouterr().err
    assert "gh issue list: code 1" in err
    assert "use dfl report --print and send the output yourself" in err
    _english(err)

    def garbage(argv: list[str], profile: Path | None, body: str | None = None):
        return subprocess.CompletedProcess(argv, 0, "<html>", "")

    assert rp.run_report(
        failed, print_only=False, gh=garbage, ask=lambda q: "y", is_tty=lambda: True
    )
    err = capsys.readouterr().err
    assert "the response of gh issue list was not parsed" in err
    _english(err)


def test_report_no_origin_english(
    en: None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(rp, "DEVTOOLS", tmp_path)

    def no_origin(*a: object, **kw: object) -> subprocess.CompletedProcess:
        return subprocess.CompletedProcess([], 2, "", "")

    monkeypatch.setattr(rp.subprocess, "run", no_origin)
    with pytest.raises(rp.ReportError) as err:
        rp.report_repo()
    assert str(err.value) == (
        "the repo for reports is not determined: no origin — "
        "use dfl report --print and send the output yourself"
    )


def test_report_no_record_and_log_hint_english(
    tmp_path: Path, en: None, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    assert rp.run_report(tmp_path, print_only=True) == 0
    assert capsys.readouterr().out.strip() == "no recorded failure — nothing to send"
    monkeypatch.setattr(rp, "_versions", lambda: {"devtools": "abc"})
    monkeypatch.setattr(rp, "_config_line", lambda: "mode = test")
    log = tmp_path / "20261113T000000000000Z-run.log"
    log.write_text("# dfl run\nchild-line\n", encoding="utf-8")
    fl.write(tmp_path, _rec(log_path=str(log), verbosity=0))
    assert rp.run_report(tmp_path, print_only=True) == 0
    out = capsys.readouterr().out
    assert "to add it: dfl report --with-log" in out
    _english(out)


@pytest.mark.parametrize("lang", ["ru", "en"])
@pytest.mark.parametrize("answer", ["y", "YES", "да", "Д"])
def test_report_yes_words_in_both_languages(
    failed: Path, lang: str, answer: str
) -> None:
    """Слова ответа не зависят от языка: `y`/`yes` и «да»/«д» — в обоих."""
    gh = ReportGh()
    with i18n.language(lang):
        assert _send(failed, gh, answer=answer)[0] == 0
    assert gh.verbs()[-1] == "issue create"


def test_report_broken_input_message_english(
    failed: Path, en: None, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    def broken(prompt: str) -> str:
        raise UnicodeDecodeError("utf-8", b"\xd0", 0, 1, "invalid")

    monkeypatch.setattr("builtins.input", broken)
    gh = ReportGh()
    assert rp.run_report(failed, print_only=False, gh=gh, is_tty=lambda: True) == 0
    captured = capsys.readouterr()
    assert "the input is not readable — the report was not sent" in (
        captured.out + captured.err
    )
    assert gh.verbs() == ["issue list"]


# --- stop_findings ----------------------------------------------------------


def _edge() -> sf.Stop:
    stop = sf.load("R-1", sf.EDGE)
    assert stop is not None
    return stop


def test_findings_summary_english(run: rs.RunState, en: None) -> None:  # noqa: F811
    _write("edge-findings.txt", MAJOR, MINOR, MINOR)
    stop = _edge()
    assert sf.summary(stop) == (
        "semantic check of the nodes: blocking findings 1, recommendations 2"
    )
    texts = [text for text, _ in sf.shown(stop)]
    assert texts[1] == "  recommendations (they do not fail the check, may be left):"
    _english("\n".join(texts), FINDING_TEXTS)
    hint = sf.edit_hint(run, stop)
    assert hint == (
        "fix workstreams/w/spec/10-requirements.md in /t (branch "
        "spec/w-behaviour-w2) — no need to commit, the runner commits by itself; "
        "then dfl run (a repeat — a new paid call of the check)"
    )

    _write("edge-findings.txt", MAJOR)
    assert sf.summary(_edge()) == "semantic check of the nodes: blocking findings 1"


def test_findings_failed_and_unrated_english(run: rs.RunState, en: None) -> None:  # noqa: F811
    _write("edge-findings.txt", ERROR_EDGE)
    stop = _edge()
    summary = sf.summary(stop)
    assert summary.startswith("the semantic check of the nodes did not take place — ")
    assert split_refusal(summary)[1]
    texts = [text for text, _ in sf.shown(stop)]
    assert texts == ["  - the check failed to run: reviewer_failed: ревьюер упал"]
    _english(summary + "\n".join(texts), FINDING_TEXTS)
    assert sf.edit_hint(run, stop) is None

    _write("edge-findings.txt", NO_FINDINGS)
    stop = _edge()
    assert sf.summary(stop).startswith(
        "the semantic check of the nodes failed without blocking findings"
    )
    assert sf.shown(stop) == [
        ("  - the reviewer did not rate a rule item — no findings on the file", 0)
    ]


def test_findings_gate_english(run: rs.RunState, en: None) -> None:  # noqa: F811
    _write("gate-findings.txt", "error GC-ORPHAN: BEH-40: сирота", "not_evaluated: X")
    stop = sf.load("R-1", sf.GATE)
    assert stop is not None
    path = rs.run_dir("R-1") / "gate-findings.txt"
    assert sf.summary(stop) == f"the bundle check failed: errors 1 (output: {path})"
    hint = sf.edit_hint(run, stop)
    assert hint is not None
    assert "fix the files of workstreams/w/spec in /t" in hint
    assert hint.endswith("(after the gate the paid semantic check runs again)")
    _english(sf.summary(stop) + hint)

    _write("gate-findings.txt", "not_evaluated: X")
    stop = sf.load("R-1", sf.GATE)
    assert stop is not None
    assert sf.summary(stop) == f"the bundle check failed (output: {path})"


# --- failure_log ------------------------------------------------------------


@pytest.fixture()
def runs_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "runs"
    path.mkdir()
    monkeypatch.setattr(rs, "RUNS_ROOT", path)
    return path


def test_failure_note_and_no_cause_english(
    runs_root: Path, tmp_path: Path, en: None
) -> None:
    mine = tmp_path / "mine"
    mine.mkdir()
    (runs_root / "r-a").mkdir()
    (runs_root / "r-a" / "run.json").write_text(json.dumps({"target_dir": str(mine)}))
    snap = fl.snapshot_runs()
    assert fl.changed_runs(snap, snap, mine) == (["r-a"], "the call did not change it")
    assert fl.cause_from(None, [], []) == "cause not recorded"
    assert fl.cause_from(
        RuntimeError(" — do it"), [], [], refusals=(RuntimeError,)
    ) == ("cause not recorded")


@pytest.mark.parametrize("reading", ["ru", "en"])
@pytest.mark.parametrize("writing", ["ru", "en"])
def test_failure_cause_read_back_in_both_languages(
    runs_root: Path, writing: str, reading: str
) -> None:
    """Хвост вывода пишет один вызов, читает запись сбоя — возможно, другой:
    блок отказа и строки-подсказки узнаются на обоих языках."""
    with i18n.language(writing):
        block = refusal("dfl init-repo", "no origin — add one").splitlines()
        hints = [i18n.t(dfl.LOG_HINT), i18n.t(dfl.REPORT_HINT)]
    with i18n.language(reading):
        assert fl.cause_from(None, [], ["x", *block, *hints]) == "no origin"
        assert fl.cause_from(None, [], ["real cause", *hints]) == "real cause"


def test_failure_hint_prefixes_cover_the_catalog() -> None:
    """Английские формы строк-подсказок — те, что печатает каталог: перевод
    ключа с русским префиксом начинается с принимаемого префикса."""
    assert "  " + EN["причина:"] in fl.CAUSE_PREFIXES
    for ru, en_text in EN.items():
        if ru.startswith(fl.HINT_PREFIXES):
            assert en_text.startswith(fl.ALL_HINT_PREFIXES), ru
    assert fl.cause_from(None, [], ["real cause", "next: dfl run"]) == "real cause"
