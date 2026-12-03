"""Тесты RealOps — точные команды внешних эффектов (спека §5/§8, Task 3 Step 1).

Стратегия: `governance.ops.subprocess.run` подменяется фейком, который
записывает argv/cwd/env каждого вызова и отдаёт заданные
stdout/stderr/returncode. Живых `git`/`gh`/`codex`/`gate-check` вызовов нет —
проверяется только обвязка RealOps: что она строит и как разбирает результат.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

import governance.ops as ops_mod
from governance.author_launch import AuthorCall, LaunchOutcome
from governance.facts import Outcome
from governance.ops import HARNESS_UNTRACKED, RealOps
from tests.conftest import _STRICT_GH_DIRS
from tests.df_config_fixture import write_config


@pytest.fixture(autouse=True)
def discovery_ws(_df_config, tmp_path_factory, monkeypatch) -> Path:
    """workspace.root конфига с каталогом `discovery` (соседа в тестах нет)."""
    ws = tmp_path_factory.mktemp("ws")
    (ws / "discovery").mkdir()
    xdg = tmp_path_factory.mktemp("xdg-ws")
    env = write_config(xdg, mode="strict", workspace_root=ws, **_STRICT_GH_DIRS)
    monkeypatch.setenv("XDG_CONFIG_HOME", env["XDG_CONFIG_HOME"])
    return ws


REPO_SLUG = "andrei-shtanakov/devtools"
_EXPECTED_REMOTE_BRANCH_HEAD_QUERY = (
    "query($o:String!,$n:String!,$q:String!){"
    "repository(owner:$o,name:$n){"
    "ref(qualifiedName:$q){target{oid}}}}"
)


class RecordedCall:
    """Один перехваченный вызов ``subprocess.run`` — argv и остальные kwargs."""

    def __init__(self, argv: list, kwargs: dict) -> None:
        self.argv = argv
        self.kwargs = kwargs


def _install_fake_run(monkeypatch, *, returncode=0, stdout="", stderr=""):
    """Подменяет ``governance.ops.subprocess.run`` фейком без живых вызовов."""
    calls: list[RecordedCall] = []

    def fake_run(argv, **kwargs):
        calls.append(RecordedCall(list(argv), kwargs))
        return subprocess.CompletedProcess(
            argv, returncode, stdout=stdout, stderr=stderr
        )

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    return calls


XDG = "XDG_CONFIG_HOME"


# --- Кейс 1: merge -----------------------------------------------------


def test_merge_goes_through_the_wrapper_not_gh(monkeypatch):
    """Единственный путь агентского мержа — merge-pr.sh, а не голый gh.

    Прямой `gh api -X PUT …/merge` ходил бы мимо гвардов обвязки, и
    утверждение CLAUDE.md было бы ложным на два живых вызова (accept-pr и
    S7 раннера).
    """
    calls = _install_fake_run(monkeypatch, returncode=0)
    ops = RealOps()

    result = ops.merge("devtools", 42, "deadbeef")

    # Успех — код 0. Возврат стал КОДОМ (ревью #183, круг 7): `accept-pr`
    # обязан отличать отказ гварда (3) от отказа форджи (4), а bool это
    # различие схлопывал.
    assert result == 0
    assert len(calls) == 1
    call = calls[0]
    assert call.argv == [
        "sh",
        str(ops_mod.DEVTOOLS_ROOT / "merge-pr.sh"),
        "devtools",
        "42",
        "--merge",
        "--expect-head",
        "deadbeef",
    ]
    assert call.kwargs["cwd"] == ops_mod.DEVTOOLS_ROOT
    assert "gh" not in call.argv


def test_merge_passes_base_pin_when_caller_knows_it(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0)
    ops = RealOps()

    ops.merge("devtools", 42, "deadbeef", "cafebabe")

    assert calls[0].argv[-2:] == ["--expect-base", "cafebabe"]


@pytest.mark.parametrize("rc", [2, 3, 4])
def test_merge_returns_the_code_and_never_raises(monkeypatch, rc):
    """Отказ возвращается ЗНАЧЕНИЕМ, и значение — код, а не bool.

    Не бросать — свойство прежнее. Новое — что код доходит до вызывающего:
    3 («гвард: PR остаётся человеку») и 4 («форджа отклонила») требуют от
    `accept-pr` разной диагностики, а bool делал их неразличимыми.
    """
    _install_fake_run(monkeypatch, returncode=rc)
    ops = RealOps()

    result = ops.merge("devtools", 42, "deadbeef")

    assert result == rc


@pytest.mark.parametrize("rc", [0, 3])
def test_human_merge_runs_the_wrapper_with_head_pin(monkeypatch, rc):
    """План 3c-2: мерж candidate в `test` — `human-merge.sh` с пином головы
    из корня devtools; код обвязки возвращается как есть."""
    calls = _install_fake_run(monkeypatch, returncode=rc)

    result = RealOps().human_merge("devtools", 42, "deadbeef")

    assert result == rc
    assert [c.argv for c in calls] == [
        [
            "sh",
            str(ops_mod.DEVTOOLS_ROOT / "human-merge.sh"),
            "devtools",
            "42",
            "--expect-head",
            "deadbeef",
        ]
    ]
    assert calls[0].kwargs["cwd"] == ops_mod.DEVTOOLS_ROOT


# --- Кейс 2: review ------------------------------------------------------


def test_review_command_cwd_and_passthrough_returncode(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=3)
    ops = RealOps()

    result = ops.review("devtools", 7)

    assert result == 3
    call = calls[0]
    assert call.argv == [
        "sh",
        str(ops_mod.DEVTOOLS_ROOT / "review-pr.sh"),
        "devtools",
        "7",
    ]
    assert call.kwargs["cwd"] == ops_mod.DEVTOOLS_ROOT


# --- Кейс 2a: find_pr — сбой запроса ≠ «PR нет» (F-5, круг 2) -------------


def test_find_pr_rc_nonzero_raises_runtime_error(monkeypatch):
    _install_fake_run(monkeypatch, returncode=1, stderr="rate limited")
    ops = RealOps()

    with pytest.raises(RuntimeError, match="gh pr list rc=1: rate limited"):
        ops.find_pr(REPO_SLUG, "feat/x")


def test_find_pr_invalid_json_raises_runtime_error(monkeypatch):
    _install_fake_run(monkeypatch, returncode=0, stdout="not json")
    ops = RealOps()

    with pytest.raises(RuntimeError, match="invalid JSON: 'not json'"):
        ops.find_pr(REPO_SLUG, "feat/x")


def test_find_pr_valid_empty_list_returns_none(monkeypatch):
    _install_fake_run(monkeypatch, returncode=0, stdout="[]")
    ops = RealOps()

    result = ops.find_pr(REPO_SLUG, "feat/x")

    assert result is None


def test_find_pr_valid_list_returns_number(monkeypatch):
    _install_fake_run(
        monkeypatch,
        returncode=0,
        stdout=json.dumps([{"number": 42}]),
    )
    ops = RealOps()

    result = ops.find_pr(REPO_SLUG, "feat/x")

    assert result == 42


# --- criteria_verify: таймаут и stderr вне протокола (#481 M-14) -----------


def test_criteria_verify_has_timeout_and_returns_answer_on_protocol_code(
    monkeypatch,
):
    calls = _install_fake_run(monkeypatch, returncode=3, stdout="{}", stderr="warn")

    assert RealOps().criteria_verify("/t", "/r.json") == (3, "{}")
    assert calls[0].kwargs["timeout"] == ops_mod.CRITERIA_VERIFY_TIMEOUT_S


def test_criteria_verify_off_protocol_code_carries_stderr(monkeypatch):
    _install_fake_run(monkeypatch, returncode=1, stdout="", stderr="Traceback: boom")

    code, out = RealOps().criteria_verify("/t", "/r.json")

    assert code == 1 and "Traceback: boom" in out


def test_criteria_verify_timeout_is_named_code_not_exception(monkeypatch):
    def hang(argv, **kwargs):
        raise subprocess.TimeoutExpired(argv, kwargs["timeout"])

    monkeypatch.setattr(ops_mod.subprocess, "run", hang)

    code, out = RealOps().criteria_verify("/t", "/r.json")

    assert code == 124 and str(ops_mod.CRITERIA_VERIFY_TIMEOUT_S) in out


def test_prs_by_head_prefix_paginates_all_states_and_filters(monkeypatch):
    payload = [
        {
            "data": {
                "repository": {
                    "pullRequests": {
                        "nodes": [
                            {
                                "number": 41,
                                "title": "new",
                                "body": "body",
                                "headRefName": "spec/fleet-20260901-behaviour",
                                "state": "OPEN",
                            },
                            {
                                "number": 40,
                                "title": "other",
                                "body": "body",
                                "headRefName": "unrelated",
                            },
                        ]
                    }
                }
            }
        },
        {
            "data": {
                "repository": {
                    "pullRequests": {
                        "nodes": [
                            {
                                "number": 12,
                                "title": "old",
                                "body": "body",
                                "headRefName": "spec/fleet-20260801-behaviour",
                                "state": "MERGED",
                            },
                        ]
                    }
                }
            }
        },
    ]
    calls = _install_fake_run(monkeypatch, returncode=0, stdout=json.dumps(payload))
    ops = RealOps()

    result = ops.prs_by_head_prefix(REPO_SLUG, "spec/fleet-")

    assert [item["number"] for item in result] == [41, 12]
    argv = calls[0].argv
    assert argv[:5] == ["gh", "api", "graphql", "--paginate", "--slurp"]
    assert "-f" in argv
    assert f"owner={REPO_SLUG.split('/')[0]}" in argv
    assert f"name={REPO_SLUG.split('/')[1]}" in argv
    assert [item["state"] for item in result] == ["OPEN", "MERGED"]
    query = next(a for a in argv if a.startswith("query="))
    assert "headRefName state" in query


@pytest.mark.parametrize("stdout", ["not json", "{}", '[{"number": 1}]'])
def test_prs_by_head_prefix_rejects_unknown_response(monkeypatch, stdout):
    _install_fake_run(monkeypatch, returncode=0, stdout=stdout)

    with pytest.raises(RuntimeError, match="prs_by_head_prefix"):
        RealOps().prs_by_head_prefix(REPO_SLUG, "spec/fleet-")


# --- Кейс 3: create_draft_pr ---------------------------------------------


def test_create_draft_pr_command_has_required_label_and_parses_number(
    monkeypatch,
):
    calls = _install_fake_run(
        monkeypatch,
        returncode=0,
        stdout="https://github.com/andrei-shtanakov/devtools/pull/42\n",
    )
    ops = RealOps()

    number = ops.create_draft_pr(
        "/tmp/devtools",
        REPO_SLUG,
        "feat/x",
        "title",
        "body",
        "",
    )

    assert number == 42
    call = calls[0]
    assert call.argv[:3] == ["gh", "pr", "create"]
    assert "--draft" in call.argv
    assert "-R" in call.argv and REPO_SLUG in call.argv
    # пустой label не передаётся вовсе (решение владельца 2026-08-31:
    # лейбл codex-review снят — не триггерить платный CI-контур)
    assert "--label" not in call.argv
    assert call.kwargs["cwd"] == "/tmp/devtools"


# --- Кейс 4: gate_check_s8 (мини-характеризация) -------------------------


def test_gate_check_s8_command_matches_real_cli(monkeypatch):
    """`gate-check --help` (пинованный steward, прогнан вручную) не знает
    `--bundle` — bundle_dir передаётся ПОЗИЦИОННЫМ аргументом (`[spec_dir]`,
    default: spec); `--profile <str>` и `--emit-verdicts` — обычные опции.
    Реальный usage: ``gate-check [OPTIONS] [spec_dir]``.
    """
    calls = _install_fake_run(monkeypatch, returncode=0, stdout="ok\n")
    ops = RealOps()

    result = ops.gate_check_s8(
        "/tmp/devtools", "/tmp/devtools/spec", "lite", act_mode="legacy"
    )

    assert result == (0, "ok\n")
    call = calls[0]
    assert call.argv[-6:] == [
        "/tmp/devtools/spec",
        "--profile",
        "lite",
        "--emit-verdicts",
        "--act-mode",
        "legacy",
    ]
    assert call.argv[0].endswith("gate-check")
    assert call.kwargs["cwd"] == "/tmp/devtools"
    assert call.kwargs["capture_output"] is True


def test_gate_check_s8_returns_combined_output_on_failure(monkeypatch):
    """M-2: findings текста, не только код возврата — идёт в леджер и issue."""
    calls = _install_fake_run(
        monkeypatch,
        returncode=1,
        stdout="GC-X: bad\n",
        stderr="warn\n",
    )
    ops = RealOps()

    result = ops.gate_check_s8(
        "/tmp/devtools", "/tmp/devtools/spec", "lite", act_mode="legacy"
    )

    assert result == (1, "GC-X: bad\nwarn\n")
    assert len(calls) == 1


# --- Кейс 8: commit_paths ---------------------------------------------------


def test_commit_paths_adds_only_given_paths_and_commits_with_message(monkeypatch):
    """Круг 5: `git add -- <paths>`, не `git add -A` — не сгребает чужие
    незакоммиченные изменения в target_dir."""
    calls = _install_fake_run(monkeypatch, returncode=1)  # diff --cached: dirty
    ops = RealOps()

    ops.commit_paths(
        "/tmp/devtools",
        ["workstreams/WS-1/spec"],
        "docs(governance): x\n\nCo-Authored-By: y",
    )

    assert [c.argv[:2] for c in calls] == [
        ["git", "add"],
        ["git", "diff"],
        ["git", "commit"],
    ]
    assert calls[0].argv == ["git", "add", "--", "workstreams/WS-1/spec"]
    assert calls[0].kwargs["cwd"] == "/tmp/devtools"
    assert calls[2].argv == [
        "git",
        "commit",
        "-m",
        "docs(governance): x\n\nCo-Authored-By: y",
    ]
    assert calls[2].kwargs["check"] is True


def test_commit_paths_multiple_paths(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=1)
    ops = RealOps()

    ops.commit_paths("/tmp/devtools", ["a/spec", "b/spec"], "message")

    assert calls[0].argv == ["git", "add", "--", "a/spec", "b/spec"]


def test_commit_paths_force_adds_source_files_after_plain_add(monkeypatch):
    """E1 source-слой: `git add -f -- <файл>` поштучно, после обычного add
    каталога бандла; без force_paths второго add нет (тесты выше)."""
    calls = _install_fake_run(monkeypatch, returncode=1)
    ops = RealOps()

    ops.commit_paths(
        "/tmp/devtools",
        ["workstreams/WS-1/spec"],
        "message",
        force_paths=("workstreams/WS-1/spec/00-discovery/brief.md",),
    )

    assert [c.argv[:3] for c in calls] == [
        ["git", "add", "--"],
        ["git", "--literal-pathspecs", "add"],
        ["git", "diff", "--cached"],
        ["git", "commit", "-m"],
    ]
    assert calls[0].argv == ["git", "add", "--", "workstreams/WS-1/spec"]
    assert calls[1].argv == [
        "git",
        "--literal-pathspecs",
        "add",
        "-f",
        "--",
        "workstreams/WS-1/spec/00-discovery/brief.md",
    ]
    assert calls[1].kwargs["check"] is True


def _git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_commit_paths_force_paths_defeat_target_gitignore(tmp_path):
    """Настоящий git с ignore-правилом spec-runner (`workstreams/*/spec/*` +
    `!*.md`): без force_paths source-файл в коммит не попадает (контроль —
    фикстура кусается), с force_paths — попадает теми же байтами."""
    repo = tmp_path / "target"
    repo.mkdir()
    assert _git(repo, "init", "-q").returncode == 0
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "t")
    (repo / ".gitignore").write_text(
        "!workstreams/*/spec/\nworkstreams/*/spec/*\n!workstreams/*/spec/*.md\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".gitignore")
    assert _git(repo, "commit", "-q", "-m", "init").returncode == 0
    bundle = repo / "workstreams" / "WS-1" / "spec"
    (bundle / "00-discovery").mkdir(parents=True)
    (bundle / "00-charter.md").write_text("# charter\n", encoding="utf-8")
    source = bundle / "00-discovery" / "brief.md"
    source.write_bytes(b"---\nspec_stage: discovery\n---\n# brief\n")
    rel = "workstreams/WS-1/spec/00-discovery/brief.md"
    # engineer-ref с glob-метасимволами в имени (ревью #220): без
    # --literal-pathspecs git прочёл бы `[v2]` как класс символов.
    glob_name = bundle / "00-discovery" / "notes[v2].md"
    glob_name.write_bytes(b"# customer\n")
    glob_rel = "workstreams/WS-1/spec/00-discovery/notes[v2].md"
    ops = RealOps()

    ops.commit_paths(str(repo), ["workstreams/WS-1/spec"], "without force")
    assert (
        _git(repo, "rev-parse", "HEAD:workstreams/WS-1/spec/00-charter.md").returncode
        == 0
    )
    assert _git(repo, "rev-parse", f"HEAD:{rel}").returncode != 0  # контроль

    ops.commit_paths(
        str(repo),
        ["workstreams/WS-1/spec"],
        "with force",
        force_paths=(rel, glob_rel),
    )
    shown = _git(repo, "rev-parse", f"HEAD:{rel}")
    assert shown.returncode == 0
    assert shown.stdout.strip() == ops.blob_in_commit(str(repo), "HEAD", rel)
    assert _git(repo, "show", f"HEAD:{rel}").stdout.encode() == source.read_bytes()
    assert ops.blob_in_commit(str(repo), "HEAD", glob_rel) is not None


def _ignored_repo(tmp_path, gitignore: str):
    repo = tmp_path / "target"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "t")
    (repo / ".gitignore").write_text(gitignore, encoding="utf-8")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-q", "-m", "init")
    return repo


def test_commit_paths_explicit_ignored_file_is_committed_d1(tmp_path):
    """devtools#479 D1: доставка называет профиль стадии под ignore-правилом
    spec-runner (`/spec/*` + `!/spec/*-tasks.md`) явным путём. Явный `git add`
    игнорируемого файла падал rc 1 (CalledProcessError, tasks-файл оставался
    застейдженным); вызывающий назвал файл намеренно — он попадает в коммит."""
    repo = _ignored_repo(tmp_path, "/spec/*\n!/spec/*-tasks.md\n")
    (repo / "spec" / "profiles").mkdir(parents=True)
    (repo / "spec" / "ws-tasks.md").write_text("# tasks\n", encoding="utf-8")
    (repo / "spec" / "profiles" / "stage.yaml").write_text(
        "stage: x\n", encoding="utf-8"
    )
    RealOps().commit_paths(
        str(repo), ["spec/ws-tasks.md", "spec/profiles/stage.yaml"], "deliver"
    )
    for rel in ("spec/ws-tasks.md", "spec/profiles/stage.yaml"):
        assert _git(repo, "rev-parse", f"HEAD:{rel}").returncode == 0, rel
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""


def test_commit_paths_tracked_file_under_ignore_rule_is_committed(tmp_path):
    """devtools#543: профиль стадии УЖЕ отслеживается, но лежит под
    ignore-правилом (`/spec/*`). `git check-ignore` без `--no-index`
    отслеживаемый файл игнорируемым не считает, а `git add` всё равно
    отказывает rc 1 («paths are ignored») — D1 покрывал только новый файл."""
    repo = _ignored_repo(tmp_path, "/spec/*\n!/spec/*-tasks.md\n")
    (repo / "spec" / "profiles").mkdir(parents=True)
    profile = "spec/profiles/workstream.yaml"
    (repo / profile).write_text("stage: x\n", encoding="utf-8")
    _git(repo, "add", "-f", "--", profile)
    _git(repo, "commit", "-q", "-m", "profile")
    (repo / "spec" / "ws-tasks.md").write_text("# tasks\n", encoding="utf-8")

    RealOps().commit_paths(str(repo), ["spec/ws-tasks.md", profile], "approve")

    assert _git(repo, "rev-parse", "HEAD:spec/ws-tasks.md").returncode == 0
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""


def test_commit_paths_ignored_file_in_both_lists_d2(tmp_path):
    """devtools#479 D2: approve_node кладёт source-слой и в paths, и в
    force_paths; обычный add игнорируемого файла падал раньше add -f."""
    repo = _ignored_repo(tmp_path, "spec/*\n!spec/*.md\n")
    (repo / "spec" / "00-discovery").mkdir(parents=True)
    src = "spec/00-discovery/brief.json"
    (repo / src).write_text("{}\n", encoding="utf-8")
    (repo / "spec" / "00-charter.md").write_text("# c\n", encoding="utf-8")
    RealOps().commit_paths(
        str(repo), ["spec/00-charter.md", src], "sync", force_paths=(src,)
    )
    assert _git(repo, "rev-parse", f"HEAD:{src}").returncode == 0


def test_commit_paths_ignored_directory_still_fails_loud(tmp_path):
    """Явный игнорируемый КАТАЛОГ не форсится целиком (это притянуло бы всё
    игнорируемое внутри) — отказ остаётся громким."""
    repo = _ignored_repo(tmp_path, "build/\n")
    (repo / "build").mkdir()
    (repo / "build" / "x.bin").write_text("x", encoding="utf-8")
    with pytest.raises(subprocess.CalledProcessError):
        RealOps().commit_paths(str(repo), ["build"], "nope")


def test_commit_paths_empty_index_does_not_commit(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0)  # diff --cached: clean
    ops = RealOps()

    ops.commit_paths("/tmp/devtools", ["workstreams/WS-1/spec"], "message")

    assert [c.argv[:2] for c in calls] == [["git", "add"], ["git", "diff"]]


# --- Кейс 5: author -------------------------------------------------------


def _harness_file(tmp_path, monkeypatch, **kv):
    path = tmp_path / "harness.env"
    path.write_text("".join(f"{k}={v}\n" for k, v in kv.items()), encoding="utf-8")
    monkeypatch.setenv("AI_PROSTO_HARNESS_ENV", str(path))
    for k in ("AUTHOR_HARNESS", "AUTHOR_MODEL", "REVIEW_HARNESS", "REVIEW_MODEL"):
        monkeypatch.delenv(k, raising=False)


def test_disp_agent_maps_harness_layer_to_disputatio_adapter(tmp_path, monkeypatch):
    """Адаптер disp — из того же харнесс-слоя, что авторинг/ревью
    (harness.env): claude → claude_code, codex → codex; author из AUTHOR_*,
    reviewer из REVIEW_*."""
    _harness_file(
        tmp_path,
        monkeypatch,
        AUTHOR_HARNESS="claude",
        AUTHOR_MODEL="claude-opus-5",
        REVIEW_HARNESS="codex",
        REVIEW_MODEL="gpt-5-codex",
    )
    assert ops_mod.disp_agent("author") == ("claude_code", "claude-opus-5")
    assert ops_mod.disp_agent("reviewer") == ("codex", "gpt-5-codex")


def test_disp_agent_defaults_claude_model_and_refuses_codex_without_model(
    tmp_path, monkeypatch
):
    _harness_file(
        tmp_path, monkeypatch, AUTHOR_HARNESS="claude", REVIEW_HARNESS="codex"
    )
    assert ops_mod.disp_agent("author") == ("claude_code", "claude-opus-5")
    with pytest.raises(ValueError):
        ops_mod.disp_agent("reviewer")  # disp требует model, у codex дефолта нет


def test_disp_agent_env_overrides_file(tmp_path, monkeypatch):
    _harness_file(tmp_path, monkeypatch, AUTHOR_HARNESS="codex", AUTHOR_MODEL="x")
    monkeypatch.setenv("AUTHOR_HARNESS", "claude")
    assert ops_mod.disp_agent("author") == ("claude_code", "claude-opus-5")


# --- TASK-005 песочницы: RealOps.author/author_disp только делегируют границе ---


_BRIEF_CONTEXT = {
    "frame": "engineer",
    "primary": "00-discovery/brief.md",
    "requirements_source": "00-discovery/customer.md",
    "source_paths": [
        "00-discovery/brief.md",
        "00-discovery/customer.md",
    ],
    "source_blobs": {
        "discovery-brief": "a" * 40,
        "discovery-customer": "b" * 40,
    },
}
_CALL = AuthorCall("r1", "/runs/r1", "/t", "ws/spec", "10-requirements.md")


def test_real_ops_author_delegates_to_the_launch_boundary(monkeypatch):
    """`RealOps.author` — только делегирование: исход границы возвращается
    как есть, промпт строится по пути записи, который даёт граница."""
    seen: list = []
    outcome = LaunchOutcome(2, "отказ границы")

    def fake_launch(call, make_prompt):
        seen.append((call, make_prompt("/calls/r1/c/stage/10-requirements.md")))
        return outcome

    monkeypatch.setattr(ops_mod.author_launch, "launch_author", fake_launch)
    assert RealOps().author(_CALL, "requirements", "s") is outcome
    call, prompt = seen[0]
    assert call is _CALL
    assert "/calls/r1/c/stage/10-requirements.md" in prompt
    assert "#### FR-NN:" in prompt


def test_real_ops_author_disp_always_refuses_without_spawning(monkeypatch):
    """disp вне v1 (дизайн §11): отказ границы, ни одного процесса."""

    def boom(*a, **k):
        raise AssertionError("процесс запущен")

    monkeypatch.setattr(ops_mod.subprocess, "run", boom)
    monkeypatch.setattr(ops_mod.subprocess, "Popen", boom)
    result = RealOps().author_disp("/t", "task", "/cfg.toml", "beh-x", resume=True)
    assert result == ops_mod.author_launch.refuse_disp()
    assert not result.ok and "disp is outside v1" in result.reason


def test_author_prompt_names_two_paths_dsl_and_filenames():
    """Промпт называет два разных пути (дизайн §11 п.1): `bundle_dir` для
    чтения и `git hash-object`, абсолютный `output_path` — единственное
    место записи; несёт канонические имена файлов и DSL гейта (kapelle#47)."""
    out = "/calls/r1/c/stage/10-requirements.md"
    req = ops_mod.author_prompt("requirements", "s", "ws/spec", None, out)
    assert f"Write EXACTLY one file: {out}" in req
    assert "ws/spec/10-requirements.md" in req
    assert "#### FR-NN:" in req
    assert "**Priority**: Must" in req
    assert "upstream_hashes" in req and "git hash-object" in req
    assert "kind=requirements" in req and "'s'" in req

    beh = ops_mod.author_prompt("behaviour-spec", "s", "ws/spec", None, "/o")
    assert "ws/spec/15-behaviour-spec.md" in beh
    assert "#### BEH-NN:" in beh
    assert "traces: [FR-NN" in beh
    assert "checked_by" in beh


def test_source_id_index_filters_the_gate_index(tmp_path):
    """Индекс промпта — фильтр того же `bundle_node_index`, что строит гейт
    (devtools#734, ревью #738): только `#### <ID>`, однократные определения,
    без узла decomposition и отсутствующих файлов."""
    (tmp_path / "00-charter.md").write_text(
        "#### CON-01: x\n- A-01: bullet\nсм. FR-09 в прозе\n", encoding="utf-8"
    )
    (tmp_path / "20-design.md").write_text(
        "#### Q-03 a\n#### Q-04\n#### Q-04\n", encoding="utf-8"
    )
    (tmp_path / "30-decomposition.md").write_text("#### DT-01: t\n", encoding="utf-8")
    gate = ops_mod.bundle_node_index(tmp_path)
    assert gate == {
        "charter": {"CON-01": 1},
        "design": {"Q-03": 1, "Q-04": 2},
        "decomposition": {"DT-01": 1},
    }
    assert ops_mod.source_id_index(tmp_path) == {
        "charter": ["CON-01"],
        "design": ["Q-03"],
    }


def test_gate_uses_the_same_index_computer():
    """Один вычислитель: гейт GC-DT-CONTRACT зовёт `ops.bundle_node_index`."""
    from governance import runner

    assert runner.bundle_node_index is ops_mod.bundle_node_index
    src = Path(runner.__file__).read_text(encoding="utf-8")
    assert "decomposition_guard.node_id_counts(" not in src


def test_decomposition_prompt_names_valid_sources_only_for_decomposition():
    """Живой прогон 11.11: автор писал `requirements#CON-01` (id charter) и
    id пунктов списков — промпт называет допустимые пары и правило
    определения (devtools#734)."""
    ids = {"charter": ["CON-01"], "requirements": ["FR-01", "FR-02"], "design": []}
    dec = ops_mod.author_prompt(
        "decomposition", "s", "ws/spec", None, "/o", source_ids=ids
    )
    assert "\n  charter#CON-01\n" in dec
    assert "\n  requirements#FR-01, requirements#FR-02\n" in dec
    assert "design: (no defined ids)" in dec
    assert "decomposition#<ID>" in dec  # свои id — правилом, не перечнем
    assert "`#### <ID>` heading" in dec
    assert "requirements#CON-01" in dec  # пример запрета назван дословно
    assert "ADD one" not in dec  # автор чужие узлы править не может
    beh = ops_mod.author_prompt(
        "behaviour-spec", "s", "ws/spec", None, "/o", source_ids=ids
    )
    assert "charter#CON-01" not in beh


def test_real_author_passes_source_index_for_decomposition(tmp_path, monkeypatch):
    bundle = tmp_path / "ws" / "spec"
    bundle.mkdir(parents=True)
    (bundle / "25-acceptance.md").write_text("#### AC-07: x\n", encoding="utf-8")
    seen: list[str] = []

    def fake_launch(call, prompt):
        seen.append(prompt("/calls/o"))
        return ops_mod.LaunchOutcome(0)

    monkeypatch.setattr(ops_mod.author_launch, "launch_author", fake_launch)
    call = ops_mod.AuthorCall("r", "/run", str(tmp_path), "ws/spec", "30-x.md")
    RealOps().author(call, "decomposition", "s")
    RealOps().author(call, "design", "s")
    assert "acceptance#AC-07" in seen[0]
    assert "acceptance#AC-07" not in seen[1]


def test_author_prompt_adds_brief_context_only_to_charter_and_requirements():
    charter, requirements = (
        ops_mod.author_prompt(kind, "s", "ws/spec", _BRIEF_CONTEXT, "/o")
        for kind in ("charter", "requirements")
    )
    behaviour = ops_mod.author_prompt("behaviour-spec", "s", "ws/spec", None, "/o")
    for prompt in (charter, requirements):
        assert "ws/spec/00-discovery/brief.md" in prompt
        assert "ws/spec/00-discovery/customer.md" in prompt
        assert "'discovery-brief': 'aaaaaaaa" in prompt
        assert "Source IDs are immutable" in prompt
    assert "direct traces_to edge" in charter
    assert "direct traces_to edge" not in requirements
    # Живой прогон на Linux 11.11: агент писал в traces_to пути файлов, а
    # гейт ждёт имена рёбер — промпт называет их дословно.
    assert "- discovery-brief" in charter
    assert "not file paths" in charter
    # Живой прогон на Linux 11.11: агент скопировал шапку discovery
    # (`schema: charter`), steward на границе приёмки (W4) — GC-META error.
    assert "`schema: 1`" in charter and "never `schema: charter`" in charter
    assert "Discovery source layer" not in behaviour


def test_no_governance_module_asks_disp_for_a_develop_mode():
    """Режима `--mode develop` (и любого `--mode`) у disp нет.

    Гвард на весь пакет, а не на одну строку: прежняя реализация звала
    `disp run --mode develop` как обходной путь, пока вид `document` не
    приехал (disputatio#52 → PR #64). Обходной путь снят, и вернуться он
    может только вместе с этой подстрокой.
    """
    package = Path(ops_mod.__file__).parent
    offenders = [
        f"{path.name}:{n}"
        for path in sorted(package.rglob("*.py"))
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if "--mode" in line and "develop" in line
    ]

    assert not offenders, f"disp больше не знает режимов: {offenders}"


def test_latest_review_body_honours_review_login_env(monkeypatch):
    """Личность ревьюера — env REVIEW_LOGIN (запаркованный minor PR #102):
    дефолт ai-prosto, override подхватывается в jq-фильтре."""
    calls = _install_fake_run(monkeypatch, returncode=0, stdout="review body\n")
    ops = RealOps()

    assert ops.latest_review_body("o/r", 7) == "review body"
    assert 'select(.user.login == "ai-prosto")' in calls[0].argv[-1]

    monkeypatch.setenv("REVIEW_LOGIN", "other-bot")
    ops.latest_review_body("o/r", 7)
    assert 'select(.user.login == "other-bot")' in calls[1].argv[-1]


# --- Кейс 6: unresolved_threads -------------------------------------------


def test_unresolved_threads_true_when_open_thread_present(monkeypatch):
    payload = {
        "data": {
            "repository": {
                "pullRequest": {
                    "reviewThreads": {
                        "pageInfo": {"hasNextPage": False},
                        "nodes": [
                            {"isResolved": True},
                            {"isResolved": False},
                        ],
                    }
                }
            }
        }
    }
    calls = _install_fake_run(monkeypatch, returncode=0, stdout=json.dumps(payload))
    ops = RealOps()

    result = ops.unresolved_threads(REPO_SLUG, 42)

    assert result is True
    call = calls[0]
    assert call.argv[:3] == ["gh", "api", "graphql"]
    query = call.argv[call.argv.index("-f") + 1]
    assert "reviewThreads" in query
    assert "isResolved" in query
    assert "hasNextPage" in query


def test_unresolved_threads_false_when_all_resolved(monkeypatch):
    payload = {
        "data": {
            "repository": {
                "pullRequest": {
                    "reviewThreads": {
                        "pageInfo": {"hasNextPage": False},
                        "nodes": [{"isResolved": True}],
                    }
                }
            }
        }
    }
    _install_fake_run(monkeypatch, returncode=0, stdout=json.dumps(payload))
    ops = RealOps()

    result = ops.unresolved_threads(REPO_SLUG, 42)

    assert result is False


def test_unresolved_threads_none_on_error_not_false(monkeypatch):
    _install_fake_run(monkeypatch, returncode=1, stderr="boom")
    ops = RealOps()

    result = ops.unresolved_threads(REPO_SLUG, 42)

    assert result is None


def test_unresolved_threads_none_when_more_pages_exist(monkeypatch):
    """Круг 7 (codex-major): первая страница целиком resolved, но
    `hasNextPage=true` — сотый+ thread мог быть неразрешён, результат
    обязан быть `None` (unknown), не оптимистичное `False`."""
    payload = {
        "data": {
            "repository": {
                "pullRequest": {
                    "reviewThreads": {
                        "pageInfo": {"hasNextPage": True},
                        "nodes": [{"isResolved": True}] * 100,
                    }
                }
            }
        }
    }
    _install_fake_run(monkeypatch, returncode=0, stdout=json.dumps(payload))
    ops = RealOps()

    result = ops.unresolved_threads(REPO_SLUG, 42)

    assert result is None


# --- Кейс 7: create_issue --------------------------------------------------


def test_create_issue_command_and_parses_number(monkeypatch):
    calls = _install_fake_run(
        monkeypatch,
        returncode=0,
        stdout="https://github.com/andrei-shtanakov/devtools/issues/99\n",
    )
    ops = RealOps()

    number = ops.create_issue(REPO_SLUG, "title", "body")

    assert number == 99
    call = calls[0]
    assert call.argv[:3] == ["gh", "issue", "create"]
    assert "-R" in call.argv and REPO_SLUG in call.argv
    label_idx = call.argv.index("--label")
    assert call.argv[label_idx + 1] == "inbox"


# --- Кейс 9: find_issue — реконсиляция remediation-issue (круг 3) ---------


def test_find_issue_command_shape(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0, stdout="[]")
    ops = RealOps()

    ops.find_issue(REPO_SLUG, "slug: beh-remediation-WS-1")

    call = calls[0]
    assert call.argv[:3] == ["gh", "issue", "list"]
    assert "-R" in call.argv and REPO_SLUG in call.argv
    label_idx = call.argv.index("--label")
    assert call.argv[label_idx + 1] == "inbox"
    state_idx = call.argv.index("--state")
    assert call.argv[state_idx + 1] == "open"


def test_find_issue_returns_number_when_body_matches_prefix(monkeypatch):
    payload = [
        {"number": 10, "body": "unrelated\n"},
        {"number": 42, "body": "slug: beh-remediation-WS-1\nfrom: x\n"},
    ]
    _install_fake_run(monkeypatch, returncode=0, stdout=json.dumps(payload))
    ops = RealOps()

    result = ops.find_issue(REPO_SLUG, "slug: beh-remediation-WS-1")

    assert result == 42


def test_find_issue_returns_none_when_no_match(monkeypatch):
    payload = [{"number": 10, "body": "unrelated\n"}]
    _install_fake_run(monkeypatch, returncode=0, stdout=json.dumps(payload))
    ops = RealOps()

    result = ops.find_issue(REPO_SLUG, "slug: beh-remediation-WS-1")

    assert result is None


def test_find_issue_rc_nonzero_raises_runtime_error(monkeypatch):
    _install_fake_run(monkeypatch, returncode=1, stderr="boom")
    ops = RealOps()

    with pytest.raises(RuntimeError, match="gh issue list rc=1: boom"):
        ops.find_issue(REPO_SLUG, "slug: beh-remediation-WS-1")


def test_find_issue_invalid_json_raises_runtime_error(monkeypatch):
    _install_fake_run(monkeypatch, returncode=0, stdout="not json")
    ops = RealOps()

    with pytest.raises(RuntimeError, match="invalid JSON: 'not json'"):
        ops.find_issue(REPO_SLUG, "slug: beh-remediation-WS-1")


# --- devtools#771: issue ручной проверки — без метки, любого состояния -----


def test_create_issue_without_labels_has_no_label_flag(monkeypatch):
    calls = _install_fake_run(
        monkeypatch, returncode=0, stdout="https://github.com/o/r/issues/24\n"
    )
    assert RealOps().create_issue(REPO_SLUG, "t", "b", labels=()) == 24
    assert "--label" not in calls[0].argv


def test_create_issue_default_keeps_inbox(monkeypatch):
    calls = _install_fake_run(
        monkeypatch, returncode=0, stdout="https://github.com/o/r/issues/24\n"
    )
    RealOps().create_issue(REPO_SLUG, "t", "b")
    argv = calls[0].argv
    assert argv[argv.index("--label") + 1] == "inbox"


def test_find_issue_all_states_without_label(monkeypatch):
    payload = [{"number": 24, "body": "<!-- m -->\nx"}]
    calls = _install_fake_run(monkeypatch, returncode=0, stdout=json.dumps(payload))
    assert RealOps().find_issue(REPO_SLUG, "<!-- m -->", labels=(), state="all") == 24
    argv = calls[0].argv
    assert "--label" not in argv and "--author" not in argv
    assert argv[argv.index("--state") + 1] == "all"


def test_find_issue_author_filter(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0, stdout="[]")
    RealOps().find_issue(REPO_SLUG, "<!-- m -->", labels=(), author="@me")
    argv = calls[0].argv
    assert argv[argv.index("--author") + 1] == "@me"


def test_issue_state_reads_state(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0, stdout='{"state":"CLOSED"}')
    assert RealOps().issue_state(REPO_SLUG, 24) == "CLOSED"
    assert calls[0].argv[:4] == ["gh", "issue", "view", "24"]


@pytest.mark.parametrize("rc,stdout", [(1, ""), (0, "not json"), (0, "[]")])
def test_issue_state_error_is_none(monkeypatch, rc, stdout):
    _install_fake_run(monkeypatch, returncode=rc, stdout=stdout)
    assert RealOps().issue_state(REPO_SLUG, 24) is None


# --- Кейс 10: is_dirty — fail-closed гард S1 (круг 5) -----------------------


def test_is_dirty_true_on_nonempty_porcelain(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0, stdout=" M foo.py\n")
    ops = RealOps()

    result = ops.is_dirty("/tmp/devtools")

    assert result is True
    assert calls[0].argv == ["git", "status", "--porcelain"]
    assert calls[0].kwargs["cwd"] == "/tmp/devtools"


def test_is_dirty_false_on_empty_porcelain(monkeypatch):
    _install_fake_run(monkeypatch, returncode=0, stdout="")
    ops = RealOps()

    result = ops.is_dirty("/tmp/devtools")

    assert result is False


def test_is_dirty_ignores_harness_owned_spec_gitignore(monkeypatch):
    """`spec/.gitignore` пишет сам spec-runner (spec-runner#96) — не грязь (#770)."""
    _install_fake_run(monkeypatch, returncode=0, stdout="?? spec/.gitignore\n")
    assert RealOps().is_dirty("/tmp/devtools") is False


def test_is_dirty_spec_gitignore_plus_other_is_dirty(monkeypatch):
    out = "?? spec/.gitignore\n M foo.py\n"
    _install_fake_run(monkeypatch, returncode=0, stdout=out)
    assert RealOps().is_dirty("/tmp/devtools") is True


def test_is_dirty_tracked_spec_gitignore_change_is_dirty(monkeypatch):
    _install_fake_run(monkeypatch, returncode=0, stdout=" M spec/.gitignore\n")
    assert RealOps().is_dirty("/tmp/devtools") is True


def test_dirty_paths_lists_each_untracked_and_skips_harness(monkeypatch):
    out = "?? spec/.gitignore\0?? ws/a.md\0 M foo.py\0R  new.py\0old.py\0"
    calls = _install_fake_run(monkeypatch, returncode=0, stdout=out)
    assert RealOps().dirty_paths("/tmp/devtools") == ["ws/a.md", "foo.py", "new.py"]
    assert calls[0].argv == [
        "git",
        "status",
        "--porcelain",
        "-z",
        "--untracked-files=all",
    ]


def test_dirty_paths_harness_spec_gitignore_is_not_dirt(monkeypatch):
    """Тот же `HARNESS_UNTRACKED`, что у `is_dirty` (devtools#770)."""
    assert "?? spec/.gitignore" in HARNESS_UNTRACKED
    _install_fake_run(monkeypatch, returncode=0, stdout="?? spec/.gitignore\0")
    assert RealOps().dirty_paths("/tmp/devtools") == []
    _install_fake_run(monkeypatch, returncode=0, stdout=" M spec/.gitignore\0")
    assert RealOps().dirty_paths("/tmp/devtools") == ["spec/.gitignore"]


def test_dirty_paths_empty_on_clean_tree(monkeypatch):
    _install_fake_run(monkeypatch, returncode=0, stdout="")
    assert RealOps().dirty_paths("/tmp/devtools") == []


# --- Кейс 11: checkout_and_pull — S8 на default-ветке (круг 5) -------------


def test_checkout_and_pull_switch_then_pull_ff_only(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0)
    ops = RealOps()

    ops.checkout_and_pull("/tmp/devtools", "master")

    assert [c.argv for c in calls] == [
        ["git", "switch", "master"],
        ["git", "pull", "--ff-only"],
    ]
    assert calls[0].kwargs["cwd"] == "/tmp/devtools"
    assert calls[1].kwargs["cwd"] == "/tmp/devtools"


def test_checkout_and_pull_switch_failure_raises_runtime_error(monkeypatch):
    _install_fake_run(monkeypatch, returncode=1, stderr="unknown branch")
    ops = RealOps()

    with pytest.raises(RuntimeError, match="git switch master rc=1: unknown branch"):
        ops.checkout_and_pull("/tmp/devtools", "master")


def test_checkout_and_pull_pull_failure_raises_runtime_error(monkeypatch):
    calls_seen: list[list[str]] = []

    def fake_run(argv, **kwargs):
        calls_seen.append(list(argv))
        rc = 0 if argv[1] == "switch" else 1
        return subprocess.CompletedProcess(argv, rc, stdout="", stderr="diverged")

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    ops = RealOps()

    with pytest.raises(RuntimeError, match="git pull --ff-only rc=1: diverged"):
        ops.checkout_and_pull("/tmp/devtools", "master")
    assert len(calls_seen) == 2  # switch ran, then pull failed


# --- Кейс 11b: push_branch — сбой пуша сообщением, не трейсбеком -----------


def test_push_branch_command(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0)

    RealOps().push_branch("/tmp/devtools", "spec/WS-alpha-7-tasks-v2")

    assert [c.argv for c in calls] == [
        ["git", "push", "-u", "origin", "spec/WS-alpha-7-tasks-v2"],
    ]
    assert calls[0].kwargs["cwd"] == "/tmp/devtools"


def test_push_branch_failure_raises_runtime_error(monkeypatch):
    """Отвергнутый push — RuntimeError со stderr git'а, не CalledProcessError.

    `main` ловит только `RuntimeError`; с `check=True` ходовой non-ff
    («ветка на remote ушла вперёд локальной») уходил оператору сырым
    трейсбеком, и текст git'а — единственная диагностика — терялся."""
    _install_fake_run(
        monkeypatch,
        returncode=1,
        stderr="! [rejected] (non-fast-forward)",
    )

    with pytest.raises(RuntimeError, match="non-fast-forward") as exc:
        RealOps().push_branch("/tmp/devtools", "spec/WS-alpha-7-tasks-v2")
    assert "rc=1" in str(exc.value)


# --- Кейс 12: current_branch / materialize_pr_head (ретроспектива 09-02) ----


def test_current_branch_returns_name(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0, stdout="master\n")
    ops = RealOps()
    assert ops.current_branch("/tmp/kapelle") == "master"
    assert calls[0].argv == ["git", "branch", "--show-current"]
    assert calls[0].kwargs["cwd"] == "/tmp/kapelle"


def test_current_branch_detached_returns_none(monkeypatch):
    _install_fake_run(monkeypatch, returncode=0, stdout="\n")
    ops = RealOps()
    assert ops.current_branch("/tmp/kapelle") is None


def test_materialize_pr_head_fetch_then_detach(monkeypatch):
    calls = _install_fake_run(
        monkeypatch,
        returncode=0,
        stdout="cafe" * 10 + "\n",
    )
    ops = RealOps()
    assert (
        ops.materialize_pr_head(
            "/tmp/kapelle",
            59,
            "cafe" * 10,
        )
        == "cafe" * 10
    )
    assert calls[0].argv == ["git", "fetch", "origin", "pull/59/head"]
    # --no-overwrite-ignore (приёмка PR #113, круг 5): голый switch молча
    # перезаписал бы ignored-файл оператора версией из PR.
    assert calls[1].argv == [
        "git",
        "switch",
        "--no-overwrite-ignore",
        "--detach",
        "cafe" * 10,
    ]
    assert calls[2].argv == ["git", "rev-parse", "HEAD"]
    assert all(c.kwargs["cwd"] == "/tmp/kapelle" for c in calls)


def test_materialize_pr_head_fetch_failure_raises(monkeypatch):
    def fake_run(argv, **kwargs):
        rc = 128 if argv[:2] == ["git", "fetch"] else 0
        return subprocess.CompletedProcess(argv, rc, stdout="", stderr="boom")

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    ops = RealOps()
    with pytest.raises(RuntimeError, match="fetch"):
        ops.materialize_pr_head("/tmp/kapelle", 59, "cafe" * 10)


def test_materialize_pr_head_switch_failure_raises(monkeypatch):
    def fake_run(argv, **kwargs):
        rc = 1 if argv[:2] == ["git", "switch"] else 0
        return subprocess.CompletedProcess(argv, rc, stdout="", stderr="boom")

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    ops = RealOps()
    with pytest.raises(RuntimeError, match="switch"):
        ops.materialize_pr_head("/tmp/kapelle", 59, "cafe" * 10)


def test_materialize_pr_head_rev_parse_failure_raises(monkeypatch):
    def fake_run(argv, **kwargs):
        rc = 128 if argv[:2] == ["git", "rev-parse"] else 0
        return subprocess.CompletedProcess(argv, rc, stdout="", stderr="boom")

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match="rev-parse HEAD"):
        RealOps().materialize_pr_head(
            "/tmp/kapelle",
            59,
            "cafe" * 10,
        )


def test_pr_facts_requests_base_ref_oid(monkeypatch):
    """`baseRefOid` в запросе обязателен: без него движение базы не увидеть.

    На нём стоит диагностика отказа приёмки — «база уехала с X на Y»
    (ревью #183, круг 5). Поле спрашивается в ЭТОМ запросе, потому что
    второй запрос ради одного поля был бы вторым источником того же факта.
    """
    calls = _install_fake_run(monkeypatch, returncode=0, stdout="{}")
    RealOps().pr_facts(REPO_SLUG, 42)
    argv = calls[0].argv
    assert argv[:6] == ["gh", "pr", "view", "42", "-R", REPO_SLUG]
    fields = argv[argv.index("--json") + 1].split(",")
    for required in ("headRefOid", "baseRefOid", "baseRefName", "state"):
        assert required in fields, f"{required} не запрошен: {fields}"


def test_create_pr_is_ready_by_default_and_draft_on_demand(monkeypatch):
    """Один примитив, два режима: `--draft` появляется только по просьбе.

    Approval-PR (§I12) обязан быть обычным — мерж и есть акт одобрения, а
    draft мержем не завершается. Метка при этом уходит ТЕМ ЖЕ вызовом:
    PR без метки означал бы, что создание не завершилось, а гвард
    агентского мержа сверяется в том числе с ней.
    """
    calls = _install_fake_run(
        monkeypatch, returncode=0, stdout="https://github.com/o/r/pull/77\n"
    )
    ops = RealOps()
    assert (
        ops.create_pr("/tmp/x", REPO_SLUG, "spec/b", "t", "b", "human-merge-required")
        == 77
    )
    ready = calls[0].argv
    assert "--draft" not in ready
    assert ready[ready.index("--label") + 1] == "human-merge-required"

    ops.create_draft_pr("/tmp/x", REPO_SLUG, "spec/b", "t", "b", "")
    draft = calls[1].argv
    assert "--draft" in draft, "форма раннера осталась draft'овой"
    assert "--label" not in draft


@pytest.mark.parametrize(
    ("returncode", "expected"), [(0, True), (1, False), (128, None)]
)
def test_is_ancestor_keeps_no_from_do_not_know_apart(monkeypatch, returncode, expected):
    """`merge-base --is-ancestor`: «нет» и «не знаю» — РАЗНЫЕ ответы.

    Свернув их в `False`, сверка фазы 3 (§I12) хоронила бы заявку по
    невыкачанному объекту — то есть по факту, которого не устанавливала.
    """
    calls = _install_fake_run(monkeypatch, returncode=returncode, stdout="")
    assert RealOps().is_ancestor("/tmp/x", "cafe" * 10, "master") is expected
    assert calls[0].argv[:3] == ["git", "merge-base", "--is-ancestor"]
    assert calls[0].kwargs["cwd"] == "/tmp/x"


def test_pr_facts_requests_the_whole_merge_event(monkeypatch):
    """Учётка, время и КОММИТ мержа спрашиваются одним запросом (§I12).

    Все три — обстоятельства одного forge-события: сверка фазы 3 требует их
    вместе, а подпись узла берётся из первых двух. Не спроси мы
    `mergeCommit` здесь, `approval_facts.merge_event` на любом реальном PR
    отдавал бы `UNAVAILABLE` — заявка не двигалась бы никогда, и снаружи
    это выглядело бы как «форджа не отвечает».
    """
    calls = _install_fake_run(monkeypatch, returncode=0, stdout="{}")
    RealOps().pr_facts(REPO_SLUG, 42)
    fields = calls[0].argv[calls[0].argv.index("--json") + 1].split(",")
    for required in ("mergedBy", "mergedAt", "mergeCommit"):
        assert required in fields, f"{required} не запрошен: {fields}"


def test_changed_paths_fetch_base_then_three_dot_diff(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0, stdout="lib/a.py\nlib/b.py\n")
    ops = RealOps()
    base, paths = ops.changed_paths("/tmp/kapelle", "master")
    assert calls[0].argv == ["git", "fetch", "origin", "master"]
    # FETCH_HEAD, не origin/master (приёмка PR #113, круг 4): fetch без
    # destination-refspec не обязан обновить remote-tracking ref, а
    # FETCH_HEAD пишется именно этим fetch — база доказуемо свежая.
    # ТОТ ЖЕ ref отдаётся как OID базы (ревью #183, круг 3): пин мержа
    # обязан назвать базу, от которой посчитан гард путей.
    assert calls[1].argv == ["git", "rev-parse", "FETCH_HEAD"]
    assert calls[2].argv == [
        "git",
        "diff",
        "--name-only",
        "FETCH_HEAD...HEAD",
    ]
    assert all(c.kwargs["cwd"] == "/tmp/kapelle" for c in calls)
    assert paths == ["lib/a.py", "lib/b.py"]
    assert base == "lib/a.py\nlib/b.py"  # тот же стаб-stdout, обрезанный


def test_changed_paths_base_oid_comes_from_the_diffed_ref(monkeypatch):
    """OID базы и дифф читают ОДИН ref, а не два разных."""
    seen: list[list[str]] = []

    def fake_run(argv, **kwargs):
        seen.append(list(argv))
        out = "base777\n" if argv[:2] == ["git", "rev-parse"] else "x.py\n"
        return subprocess.CompletedProcess(argv, 0, stdout=out, stderr="")

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    base, paths = RealOps().changed_paths("/tmp/kapelle", "master")
    assert base == "base777"
    assert paths == ["x.py"]
    # origin/<base> не читается вовсе — это ровно тот протухающий ref.
    assert not any("origin/master" in " ".join(a) for a in seen)


def test_changed_paths_missing_fetch_head_raises(monkeypatch):
    """Нет FETCH_HEAD — внятный отказ, а не молчаливая пустая база."""

    def fake_run(argv, **kwargs):
        rc = 128 if argv[:2] == ["git", "rev-parse"] else 0
        return subprocess.CompletedProcess(argv, rc, stdout="", stderr="boom")

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match="rev-parse FETCH_HEAD"):
        RealOps().changed_paths("/tmp/kapelle", "master")


def test_changed_paths_empty_fetch_head_raises(monkeypatch):
    """Пустой stdout rev-parse при rc0 — тоже «базы нет»."""
    _install_fake_run(monkeypatch, returncode=0, stdout="")
    with pytest.raises(RuntimeError, match="rev-parse FETCH_HEAD"):
        RealOps().changed_paths("/tmp/kapelle", "master")


def test_changed_paths_fetch_failure_raises(monkeypatch):
    def fake_run(argv, **kwargs):
        rc = 128 if argv[:2] == ["git", "fetch"] else 0
        return subprocess.CompletedProcess(argv, rc, stdout="", stderr="boom")

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    ops = RealOps()
    with pytest.raises(RuntimeError, match="fetch"):
        ops.changed_paths("/tmp/kapelle", "master")


def test_changed_paths_diff_failure_raises(monkeypatch):
    def fake_run(argv, **kwargs):
        rc = 129 if argv[:2] == ["git", "diff"] else 0
        # rev-parse обязан отдать базу, иначе упадёт он, а предмет здесь — диф.
        out = "base777\n" if argv[:2] == ["git", "rev-parse"] else ""
        return subprocess.CompletedProcess(argv, rc, stdout=out, stderr="boom")

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    ops = RealOps()
    with pytest.raises(RuntimeError, match="diff"):
        ops.changed_paths("/tmp/kapelle", "master")


# --- Кейс 13: collect_gate_verdicts (@id:runner-s8-verdicts-cleanup) --------


def test_collect_gate_verdicts_moves_file_and_prunes_empty_dir(tmp_path):
    target = tmp_path / "target"
    (target / ".steward").mkdir(parents=True)
    src = target / ".steward" / "gate_verdicts.jsonl"
    src.write_text('{"gate": "ok"}\n', encoding="utf-8")
    dest = tmp_path / "runs" / "r-1" / "s8-gate-verdicts.jsonl"
    ops = RealOps()

    assert ops.collect_gate_verdicts(str(target), str(dest)) is True
    assert not src.exists()
    assert not (target / ".steward").exists()
    assert dest.read_text(encoding="utf-8") == '{"gate": "ok"}\n'


def test_collect_gate_verdicts_keeps_nonempty_steward_dir(tmp_path):
    target = tmp_path / "target"
    (target / ".steward").mkdir(parents=True)
    (target / ".steward" / "gate_verdicts.jsonl").write_text("{}\n", encoding="utf-8")
    (target / ".steward" / "other.txt").write_text("x", encoding="utf-8")
    dest = tmp_path / "dest.jsonl"
    ops = RealOps()

    assert ops.collect_gate_verdicts(str(target), str(dest)) is True
    assert (target / ".steward" / "other.txt").exists()


def test_collect_gate_verdicts_absent_returns_false(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    ops = RealOps()

    assert ops.collect_gate_verdicts(str(target), str(tmp_path / "d.jsonl")) is False
    assert not (tmp_path / "d.jsonl").exists()


# --- Task 2: DSL авторинга decomposition -----------------------------------


def test_author_dsl_covers_decomposition() -> None:
    from governance.decomposition_guard import SANCTION_FORMS, WAIVER_CLASSES
    from governance.ops import _AUTHOR_DSL, _AUTHOR_FILENAMES

    assert _AUTHOR_FILENAMES["decomposition"] == "30-decomposition.md"
    dsl = _AUTHOR_DSL["decomposition"]
    for token in (
        "spec_stage: decomposition",
        "owner_role: tech-lead",
        "traces_to: [design, acceptance]",
        "#### DT-NN:",
        "type: implement|verify",
        "scenarios:",
        "depends_on:",
        "delivered_by:",
        "parallel_group:",
        "topological declaration order",
        "tdd_waiver:",
        "AT MOST ONCE per DT",
        "only on type: implement",
        "only on a DT that HAS depends_on",
        # Major ревью PR #161, finding 1: `verifies:` — обязательное
        # структурное поле type: verify (owner ruling DT-14 multi-file
        # group) — промпт авторинга обязан его знать, иначе агент авторит
        # verify-DT без него и S4-гейт стопит КАЖДЫЙ такой бандл.
        "verifies:",
    ):
        assert token in dsl
    for node_class in WAIVER_CLASSES:
        assert f"`{node_class}`" in dsl
    for sanction_form in SANCTION_FORMS.split(" либо "):
        assert f"`{sanction_form}`" in dsl


def test_author_dsl_decomposition_explains_verifies_field() -> None:
    """Major ревью PR #161, finding 1: промпт учит и ФОРМЕ (список файлов,
    блочная YAML), и обязательности/запрету по type, и что это НАБЛЮДЕНИЕ
    (checked_by остаётся владением) — не только упоминает токен.

    Round 5 ревью PR #161, finding 3 (контракт владельца): промпт больше
    НЕ обещает "REQUIRED for type: verify" (verifies опционален — находка
    формы, не fatal-инвариант) и точно описывает УЗКОЕ правило single-owner
    исключения (владение всегда важнее наблюдения), а не «exempt for THIS
    task only» без уточнения про собственный checked_by.

    Round 10 ревью PR #161, major (контракт владельца): промпт обязан
    учить FATAL graph-инварианту замыкания (round 9) — владелец каждого
    файла из verifies обязан быть в транзитивном замыкании depends_on
    наблюдающей задачи, тот же контракт, что уже описан для delivered_by
    — иначе конформный по промпту бандл стопит S4-гейт (третий раз этот
    класс кусает).

    Round 11 ревью PR #161, минор (контракт владельца, выбран вариант
    «честная формулировка», не promotion в fatal): промпт больше НЕ
    обещает, что ЛЮБОЙ verifies-путь без владельца стопит доставку —
    это ДВУХУРОВНЕВАЯ гарантия (FATAL — только когда владелец есть и вне
    замыкания; путь БЕЗ владельца вовсе — non-fatal warning на гейте, не
    факт остановки deliver()). devtools#767 (решение владельца 2026-11-16):
    путь без владельца стал fatal — промпт называет оба инварианта fatal.

    Round 14 ревью PR #161, минор (контракт владельца): промпт обещал
    single-owner ИСКЛЮЧЕНИЕ через verifies, которого в коде нет вовсе
    (round 4 сняло его целиком — single-owner решается ИСКЛЮЧИТЕЛЬНО
    checked_by, verifies цикл вообще не читает). Текст исправлен: verifies
    НЕ даёт никакого исключения ни в какой форме."""
    from governance.ops import _AUTHOR_DSL

    dsl = _AUTHOR_DSL["decomposition"]
    verifies_tail = dsl.split("`verifies:")[1]
    assert "RECOMMENDED for type: verify" in verifies_tail[:200]
    assert "REQUIRED for type: verify" not in verifies_tail[:400]
    assert "FORBIDDEN for type: implement" in verifies_tail[:400]
    assert "checked_by" in verifies_tail[:400]
    assert "ownership always beats observation" in verifies_tail[:1200]
    assert "NO exemption from the single-owner invariant" in (verifies_tail[:1200])
    assert "NOT also this same task's own checked_by target" not in dsl
    assert "FATAL graph invariant" in verifies_tail[:1600]
    assert "transitive closure of THIS task's OWN depends_on" in verifies_tail[:1900]
    # devtools#767: сирота в verifies — тоже graph error, стоп доставки.
    assert "NON-fatal" not in dsl
    assert "does NOT stop delivery" not in dsl
    assert "(2) FATAL orphan invariant" in verifies_tail[:2200]
    assert "matches NO checked_by target" in verifies_tail[:2400]
    assert "or remove it from verifies" in verifies_tail[:2700]
    # devtools#838: вводная считает три инварианта, (3) — про сценарии
    # самой verify-DT, и verify-DT не остаётся без сценариев.
    assert "Two verifies-content" not in dsl
    assert "Three invariants, ALL fatal" in dsl
    assert "keeps at least one scenario" in dsl


def test_author_dsl_covers_acceptance() -> None:
    from governance.ops import _AUTHOR_DSL, _AUTHOR_FILENAMES

    assert _AUTHOR_FILENAMES["acceptance"] == "25-acceptance.md"
    dsl = _AUTHOR_DSL["acceptance"]
    for token in (
        "spec_stage: acceptance",
        "owner_role: qa",
        "traces_to: [requirements, behaviour-spec]",
        "#### AC-NN:",
        "verification: test|manual|metric",
        "traces:",
        "scenarios:",
        "Must-требований во входном наборе нет",
    ):
        assert token in dsl


def test_decomposition_dsl_carries_acceptance_pin() -> None:
    from governance.ops import _AUTHOR_DSL

    dsl = _AUTHOR_DSL["decomposition"]
    assert "traces_to: [design, acceptance]" in dsl
    assert "<hash25>" in dsl
    assert "25-acceptance.md" in dsl


def test_requirements_dsl_mandates_priority_for_nfr() -> None:
    from governance.ops import _AUTHOR_DSL

    dsl = _AUTHOR_DSL["requirements"]
    nfr_part = dsl.split("NFR-NN")[1]
    assert "**Priority**" in nfr_part


# --- Task 1: провенанс и восстановление коммита -----------------------------


def test_ops_protocol_declares_provenance_primitives() -> None:
    from governance.ops import Ops

    for name in (
        "last_commit_touching",
        "prs_containing_commit",
        "rev_parse",
        "blob_in_commit",
        "commit_parent",
    ):
        assert hasattr(Ops, name), name


def test_real_ops_last_commit_touching_returns_none_without_history(
    tmp_path,
) -> None:
    """Пустой репо: `git log` даёт rc != 0, но ответ честно «истории нет»."""
    import subprocess as real_subprocess

    real_subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    assert RealOps().last_commit_touching(str(tmp_path), "nope.md") is None


def test_last_commit_touching_returns_sha_when_history_exists(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0, stdout="abc123\n")
    ops = RealOps()

    result = ops.last_commit_touching("/tmp/devtools", "spec/x.md")

    assert result == "abc123"
    assert calls[0].argv == [
        "git",
        "-C",
        "/tmp/devtools",
        "rev-parse",
        "--verify",
        "--quiet",
        "HEAD",
    ]
    assert calls[1].argv == [
        "git",
        "-C",
        "/tmp/devtools",
        "log",
        "-1",
        "--format=%H",
        "--",
        "spec/x.md",
    ]


def test_last_commit_touching_never_touched_returns_none(monkeypatch):
    def fake_run(argv, **kwargs):
        if "rev-parse" in argv:
            return subprocess.CompletedProcess(argv, 0, stdout="head\n", stderr="")
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    ops = RealOps()

    assert ops.last_commit_touching("/tmp/devtools", "never.md") is None


def test_last_commit_touching_log_failure_raises_runtime_error(monkeypatch):
    def fake_run(argv, **kwargs):
        if "rev-parse" in argv:
            return subprocess.CompletedProcess(argv, 0, stdout="head\n", stderr="")
        return subprocess.CompletedProcess(argv, 128, stdout="", stderr="boom")

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    ops = RealOps()

    with pytest.raises(RuntimeError, match="git log"):
        ops.last_commit_touching("/tmp/devtools", "x.md")


# Нормализующее jq-выражение держится тестом ЦЕЛИКОМ: правка выражения
# обязана быть осознанной правкой теста. Подстрочные вхождения этого не
# удерживали — правка `.base.ref` → `.head.ref` проходила зелёной (F-13).
_PRS_CONTAINING_COMMIT_JQ = (
    "[.[] | {number, "
    'state: (if .merged_at then "MERGED" '
    "else (.state | ascii_upcase) end), "
    "baseRefName: .base.ref, mergedAt: .merged_at, "
    "mergeCommit: .merge_commit_sha}]"
)

# Форма живого ответа `repos/:slug/commits/:sha/pulls` (REST): snake_case,
# `state: open|closed`, `merged_by: null` даже у вмерженного PR. Ветки base и
# head различны намеренно — иначе подмена одной другой была бы незаметна.
_REST_COMMIT_PULLS_PAYLOAD = [
    {
        "number": 42,
        "state": "closed",
        "merged_at": "2026-09-01T00:00:00Z",
        "merge_commit_sha": "deadbeef",
        "base": {"ref": "master"},
        "head": {"ref": "feat/supersede-code"},
        "merged_by": None,
    },
    {
        "number": 43,
        "state": "open",
        "merged_at": None,
        "merge_commit_sha": None,
        "base": {"ref": "master"},
        "head": {"ref": "fix/other"},
        "merged_by": None,
    },
]


def test_prs_containing_commit_command_and_normalization(monkeypatch):
    payload = [
        {
            "number": 42,
            "state": "MERGED",
            "baseRefName": "master",
            "mergedAt": "2026-09-01T00:00:00Z",
            "mergeCommit": "deadbeef",
        },
    ]
    calls = _install_fake_run(
        monkeypatch,
        returncode=0,
        stdout=json.dumps(payload),
    )
    ops = RealOps()

    result = ops.prs_containing_commit(REPO_SLUG, "deadbeef")

    assert result == payload
    assert calls[0].argv == [
        "gh",
        "api",
        f"repos/{REPO_SLUG}/commits/deadbeef/pulls",
        "--paginate",
        "--jq",
        _PRS_CONTAINING_COMMIT_JQ,
    ]


def test_prs_containing_commit_collects_every_page(monkeypatch):
    """Кандидаты §I7 собираются со ВСЕХ страниц, а не с первой.

    Эндпоинт REST-пагинируемый (30 на страницу), а `_resolve_correction_pr`
    держит на списке гвард «ровно один кандидат» — усечение по первой
    странице выродило бы его в молчаливый выбор первого. `--slurp` для
    этого непригоден (`gh` 2.98: «not supported with --jq»), поэтому
    `--paginate` печатает по массиву на страницу подряд, и разбирать
    stdout нужно как ПОСЛЕДОВАТЕЛЬНОСТЬ JSON-документов: `json.loads`
    целиком на такой выдаче падал бы «invalid JSON».
    """
    page1 = [
        {
            "number": 42,
            "state": "MERGED",
            "baseRefName": "master",
            "mergedAt": "2026-09-01T00:00:00Z",
            "mergeCommit": "aaa",
        }
    ]
    page2 = [
        {
            "number": 43,
            "state": "MERGED",
            "baseRefName": "master",
            "mergedAt": "2026-09-02T00:00:00Z",
            "mergeCommit": "bbb",
        }
    ]
    _install_fake_run(
        monkeypatch,
        returncode=0,
        stdout=f"{json.dumps(page1)}\n{json.dumps(page2)}\n[]\n",
    )

    assert RealOps().prs_containing_commit(REPO_SLUG, "deadbeef") == [
        *page1,
        *page2,
    ]


def test_prs_containing_commit_jq_really_normalizes_rest_payload(
    monkeypatch,
) -> None:
    """Настоящий `jq` прогоняется по REST-фикстуре — проверяется поведение.

    Фейковый subprocess отдаёт уже нормализованный ответ, поэтому само
    выражение в его тестах не исполняется. Здесь оно берётся из построенного
    argv и применяется живым `jq`: удерживаются и `MERGED` по `merged_at`,
    и `baseRefName` из `.base.ref` — поле, по которому `_resolve_correction_pr`
    отбирает correction-PR (§I7).
    """
    jq_bin = shutil.which("jq")
    if jq_bin is None:
        pytest.skip("jq не установлен — нормализацию не на чем прогнать")

    calls = _install_fake_run(monkeypatch, returncode=0, stdout="[]")
    RealOps().prs_containing_commit(REPO_SLUG, "deadbeef")
    argv = calls[0].argv
    jq_expr = argv[argv.index("--jq") + 1]
    # Фейк подменяет subprocess.run глобально — снимаем перед живым вызовом.
    monkeypatch.undo()

    done = subprocess.run(
        [jq_bin, "-c", jq_expr],
        input=json.dumps(_REST_COMMIT_PULLS_PAYLOAD),
        capture_output=True,
        text=True,
        check=False,
    )

    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [
        {
            "number": 42,
            "state": "MERGED",
            "baseRefName": "master",
            "mergedAt": "2026-09-01T00:00:00Z",
            "mergeCommit": "deadbeef",
        },
        {
            "number": 43,
            "state": "OPEN",
            "baseRefName": "master",
            "mergedAt": None,
            "mergeCommit": None,
        },
    ]


def test_prs_containing_commit_rc_nonzero_raises_runtime_error(monkeypatch):
    _install_fake_run(monkeypatch, returncode=1, stderr="rate limited")
    ops = RealOps()

    with pytest.raises(RuntimeError, match="gh api rc=1: rate limited"):
        ops.prs_containing_commit(REPO_SLUG, "deadbeef")


def test_prs_containing_commit_invalid_json_raises_runtime_error(monkeypatch):
    _install_fake_run(monkeypatch, returncode=0, stdout="not json")
    ops = RealOps()

    with pytest.raises(RuntimeError, match="invalid JSON: 'not json'"):
        ops.prs_containing_commit(REPO_SLUG, "deadbeef")


def test_prs_containing_commit_empty_returns_empty_list(monkeypatch):
    _install_fake_run(monkeypatch, returncode=0, stdout="")
    ops = RealOps()

    assert ops.prs_containing_commit(REPO_SLUG, "deadbeef") == []


def test_rev_parse_returns_sha(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0, stdout="cafe1234\n")
    ops = RealOps()

    result = ops.rev_parse("/tmp/devtools", "HEAD")

    assert result == "cafe1234"
    assert calls[0].argv == [
        "git",
        "-C",
        "/tmp/devtools",
        "rev-parse",
        "--verify",
        "--quiet",
        "HEAD",
    ]


def test_rev_parse_missing_ref_returns_none(monkeypatch):
    _install_fake_run(monkeypatch, returncode=1, stdout="", stderr="bad ref")
    ops = RealOps()

    assert ops.rev_parse("/tmp/devtools", "nope") is None


def test_blob_in_commit_returns_hash(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0, stdout="blobsha\n")
    ops = RealOps()

    result = ops.blob_in_commit("/tmp/devtools", "deadbeef", "spec/x.md")

    assert result == "blobsha"
    assert calls[0].argv == [
        "git",
        "-C",
        "/tmp/devtools",
        "rev-parse",
        "deadbeef:spec/x.md",
    ]


def test_blob_in_commit_absent_returns_none(monkeypatch):
    _install_fake_run(monkeypatch, returncode=128, stdout="", stderr="bad")
    ops = RealOps()

    assert ops.blob_in_commit("/tmp/devtools", "deadbeef", "nope.md") is None


def test_show_file_returns_content_at_ref(tmp_path) -> None:
    import subprocess as real_subprocess

    real_subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    spec_dir = tmp_path / "spec"
    spec_dir.mkdir()
    (spec_dir / "x.md").write_text("hello\n")
    real_subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    real_subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "-c",
            "user.email=t@t",
            "-c",
            "user.name=t",
            "commit",
            "-q",
            "-m",
            "c",
        ],
        check=True,
    )

    assert RealOps().show_file(str(tmp_path), "HEAD", "spec/x.md") == "hello\n"
    assert (
        RealOps().show_file_for_carry(str(tmp_path), "HEAD", "spec/x.md") == "hello\n"
    )


def test_show_file_bytes_preserves_crlf_at_ref(tmp_path) -> None:
    import subprocess as real_subprocess

    real_subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    spec_dir = tmp_path / "spec"
    spec_dir.mkdir()
    data = b"hello\r\nexact\r\n"
    (spec_dir / "x.md").write_bytes(data)
    real_subprocess.run(
        ["git", "-C", str(tmp_path), "-c", "core.autocrlf=false", "add", "-A"],
        check=True,
    )
    real_subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "-c",
            "user.email=t@t",
            "-c",
            "user.name=t",
            "commit",
            "-q",
            "-m",
            "c",
        ],
        check=True,
    )

    assert RealOps().show_file_bytes(str(tmp_path), "HEAD", "spec/x.md") == data


def test_show_repo_file_bytes_uses_forge_raw_endpoint(monkeypatch) -> None:
    calls = _install_fake_run(monkeypatch, stdout=b"exact\nbytes\n")

    assert (
        RealOps().show_repo_file_bytes(
            "owner/repo", "a" * 40, "workstreams/ws/spec/brief.md"
        )
        == b"exact\nbytes\n"
    )
    assert calls[0].argv == [
        "gh",
        "api",
        "repos/owner/repo/contents/workstreams/ws/spec/brief.md?ref=" + "a" * 40,
        "-H",
        "Accept: application/vnd.github.raw+json",
    ]


def test_show_file_none_for_missing_path(tmp_path) -> None:
    import subprocess as real_subprocess

    real_subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)

    assert RealOps().show_file(str(tmp_path), "HEAD", "spec/nope.md") is None


def test_show_file_for_carry_distinguishes_absent_path(tmp_path) -> None:
    import subprocess as real_subprocess

    real_subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    real_subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "-c",
            "user.email=t@t",
            "-c",
            "user.name=t",
            "commit",
            "--allow-empty",
            "-q",
            "-m",
            "c",
        ],
        check=True,
    )

    assert RealOps().show_file_for_carry(str(tmp_path), "HEAD", "spec/nope.md") is None


def test_show_file_for_carry_raises_when_revision_is_unavailable(tmp_path) -> None:
    import subprocess as real_subprocess

    real_subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)

    with pytest.raises(RuntimeError, match="missing-ref"):
        RealOps().show_file_for_carry(str(tmp_path), "missing-ref", "spec/x.md")


def test_commit_parent_returns_sha(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0, stdout="parentsha\n")
    ops = RealOps()

    result = ops.commit_parent("/tmp/devtools", "deadbeef")

    assert result == "parentsha"
    assert calls[0].argv == [
        "git",
        "-C",
        "/tmp/devtools",
        "rev-parse",
        "--verify",
        "--quiet",
        "deadbeef^1",
    ]


def test_commit_parent_root_commit_returns_none(monkeypatch):
    _install_fake_run(monkeypatch, returncode=1, stdout="", stderr="no parent")
    ops = RealOps()

    assert ops.commit_parent("/tmp/devtools", "deadbeef") is None


# --- Кейс: примитивы replace-перехода (закрытие PR, ревью, ветка) --------


def test_pr_reviews_projects_login_and_state_line_by_line(monkeypatch):
    """Построчный jq + `--paginate`: страницы склеиваются сами.

    Обёртка в массив (`[.[] | ...]`) дала бы по массиву на страницу — тот
    же ручной разбор нескольких JSON-документов, что в
    `prs_containing_commit`; поток объектов его не требует.
    """
    calls = _install_fake_run(
        monkeypatch,
        returncode=0,
        stdout='{"login":"ai-prosto","state":"APPROVED"}\n'
        '{"login":"andrei-shtanakov","state":"COMMENTED"}\n',
    )
    ops = RealOps()

    found = ops.pr_reviews(REPO_SLUG, 408)

    assert found == [
        {"login": "ai-prosto", "state": "APPROVED"},
        {"login": "andrei-shtanakov", "state": "COMMENTED"},
    ]
    assert calls[0].argv == [
        "gh",
        "api",
        f"repos/{REPO_SLUG}/pulls/408/reviews",
        "--paginate",
        "--jq",
        ".[] | {login: .user.login, state: .state}",
    ]


@pytest.mark.parametrize(
    "kw",
    [
        {"returncode": 1, "stderr": "rate limited"},
        {"returncode": 0, "stdout": "not json\n"},
    ],
    ids=["request-failed", "broken-json"],
)
def test_pr_reviews_unknown_is_none_not_empty(kw, monkeypatch):
    """Сбой — None, а не пустой список.

    Пустой список читается вызывающим как «ревью нет, вмешательства не
    было» и разрешает закрыть чужой PR; `None` он обязан прочитать
    fail-closed."""
    _install_fake_run(monkeypatch, **kw)

    assert RealOps().pr_reviews(REPO_SLUG, 408) is None


def test_close_pr_runs_under_review_profile_with_comment(monkeypatch):
    """Закрытие — от учётки агента и всегда с объяснением.

    Профиль тот же, что у `merge` (ADR-ECO-011 D3): уйдя от основного
    аккаунта, снятие предложения выглядело бы в истории решением
    человека."""
    calls = _install_fake_run(monkeypatch, returncode=0)

    assert RealOps().close_pr(REPO_SLUG, 408, "причина") is True
    assert calls[0].argv == [
        "gh",
        "pr",
        "close",
        "408",
        "-R",
        REPO_SLUG,
        "--comment",
        "причина",
    ]
    assert calls[0].kwargs["env"]["GH_CONFIG_DIR"] == str(
        Path.home() / ".config" / "review"
    )


def test_close_pr_rc_nonzero_returns_false_not_exception(monkeypatch):
    _install_fake_run(monkeypatch, returncode=1)

    assert RealOps().close_pr(REPO_SLUG, 408, "причина") is False


def test_delete_remote_branch_targets_refs_heads(monkeypatch):
    """Удаляется ССЫЛКА на origin, не история: коммиты и PR остаются."""
    calls = _install_fake_run(monkeypatch, returncode=0)

    assert RealOps().delete_remote_branch(REPO_SLUG, "spec/x-tasks-v3") is True
    assert calls[0].argv == [
        "gh",
        "api",
        "-X",
        "DELETE",
        f"repos/{REPO_SLUG}/git/refs/heads/spec/x-tasks-v3",
    ]
    assert calls[0].kwargs["env"]["GH_CONFIG_DIR"] == str(
        Path.home() / ".config" / "review"
    )


def test_delete_remote_branch_missing_branch_is_false_not_raise(monkeypatch):
    """«Ветки уже нет» и «не вышло» неразличимы — обе False, без броска.

    Шаг удаления идемпотентен по смыслу и стоит ПОСЛЕ доставки: отказ
    здесь сказал бы оператору неправду об уже созданном PR."""
    _install_fake_run(monkeypatch, returncode=1, stderr="Reference not found")

    assert RealOps().delete_remote_branch(REPO_SLUG, "spec/x") is False


def test_review_login_follows_env_then_config(monkeypatch, tmp_path):
    """Одно определение «кто наш бот» на весь слой: env `REVIEW_LOGIN`, иначе
    `accounts.agent` конфига DarkFactory (литерала в коде нет)."""
    monkeypatch.delenv("REVIEW_LOGIN", raising=False)
    assert ops_mod.review_login() == "ai-prosto"  # автофикстура conftest
    monkeypatch.setenv("XDG_CONFIG_HOME", write_config(tmp_path, agent="bot-x")[XDG])
    assert ops_mod.review_login() == "bot-x"
    monkeypatch.setenv("REVIEW_LOGIN", "other-bot")
    assert ops_mod.review_login() == "other-bot"


def test_review_gh_config_dir_follows_env_then_config(monkeypatch, tmp_path):
    monkeypatch.delenv("REVIEW_GH_CONFIG_DIR", raising=False)
    env = write_config(tmp_path, agent_gh_config_dir=tmp_path / "bot")
    monkeypatch.setenv("XDG_CONFIG_HOME", env[XDG])
    assert ops_mod.review_gh_config_dir() == tmp_path / "bot"
    monkeypatch.setenv("REVIEW_GH_CONFIG_DIR", "/tmp/x")
    assert ops_mod.review_gh_config_dir() == Path("/tmp/x")


def test_ops_review_dir_honours_env_everywhere(monkeypatch):
    """Регрессия: `publish_review`, `close_pr`, `delete_remote_branch` брали
    константу `~/.config/review` мимо `REVIEW_GH_CONFIG_DIR`."""
    monkeypatch.setenv("REVIEW_GH_CONFIG_DIR", "/tmp/x")
    calls = _install_fake_run(monkeypatch, returncode=0)
    ops = RealOps()
    body = "<!-- m x -->"
    assert ops.publish_review("o/r", 7, event="COMMENT", body=body, marker="m")
    assert ops.close_pr("o/r", 7, "причина")
    assert ops.delete_remote_branch("o/r", "b")
    assert [c.kwargs["env"]["GH_CONFIG_DIR"] for c in calls] == ["/tmp/x"] * 3


def test_delete_local_branch_force_deletes_in_the_clone(monkeypatch):
    """Именно `-D`: отзываемая ветка не вмержена, `-d` отказал бы всегда."""
    calls = _install_fake_run(monkeypatch, returncode=0)

    assert RealOps().delete_local_branch("/tmp/clone", "spec/x-v3") is True
    assert calls[0].argv == [
        "git",
        "-C",
        "/tmp/clone",
        "branch",
        "-D",
        "spec/x-v3",
    ]


def test_delete_local_branch_missing_is_false_not_raise(monkeypatch):
    _install_fake_run(monkeypatch, returncode=1, stderr="not found")

    assert RealOps().delete_local_branch("/tmp/clone", "spec/x-v3") is False


def test_remote_branch_head_fact_distinguishes_found_and_absent(monkeypatch):
    found = json.dumps(
        {"data": {"repository": {"ref": {"target": {"oid": "deadbeef"}}}}}
    )
    calls = _install_fake_run(monkeypatch, stdout=found)

    fact = RealOps().remote_branch_head_fact(REPO_SLUG, "spec/x-v3")

    assert fact.outcome is Outcome.FOUND
    assert fact.value == "deadbeef"
    assert calls[0].argv[:3] == ["gh", "api", "graphql"]
    assert f"query={_EXPECTED_REMOTE_BRANCH_HEAD_QUERY}" in calls[0].argv
    assert "o=andrei-shtanakov" in calls[0].argv
    assert "n=devtools" in calls[0].argv
    assert "q=refs/heads/spec/x-v3" in calls[0].argv

    absent = json.dumps({"data": {"repository": {"ref": None}}})
    _install_fake_run(monkeypatch, stdout=absent)
    fact = RealOps().remote_branch_head_fact(REPO_SLUG, "spec/x-v3")
    assert fact.outcome is Outcome.ABSENT
    assert fact.value is None


@pytest.mark.parametrize(
    "kw",
    [
        {"returncode": 1, "stderr": "rate limited"},
        {"stdout": "not json"},
        {"stdout": '{"data":{"repository":null}}'},
        {"stdout": '{"data":{"repository":{}}}'},
        {"stdout": '{"data":{"repository":{"ref":{"target":{}}}}}'},
    ],
    ids=[
        "request-failed",
        "invalid-json",
        "repo-unavailable",
        "missing-ref",
        "bad-ref",
    ],
)
def test_remote_branch_head_fact_keeps_unknown_unavailable(kw, monkeypatch):
    _install_fake_run(monkeypatch, **kw)

    fact = RealOps().remote_branch_head_fact(REPO_SLUG, "spec/x-v3")

    assert fact.outcome is Outcome.UNAVAILABLE
    assert fact.value is None


@pytest.mark.parametrize(
    "kw, outcome, value",
    [
        ({"returncode": 0, "stdout": "deadbeef\n"}, Outcome.FOUND, "deadbeef"),
        ({"returncode": 1}, Outcome.ABSENT, None),
        (
            {"returncode": 128, "stderr": "not a git repository"},
            Outcome.UNAVAILABLE,
            None,
        ),
        ({"returncode": 0, "stdout": ""}, Outcome.UNAVAILABLE, None),
    ],
    ids=["found", "absent", "git-failed", "empty-success"],
)
def test_local_branch_head_fact_distinguishes_all_outcomes(
    kw, outcome, value, monkeypatch
):
    calls = _install_fake_run(monkeypatch, **kw)

    fact = RealOps().local_branch_head_fact("/tmp/clone", "spec/x-v3")

    assert fact.outcome is outcome
    assert fact.value == value
    assert calls[0].argv == [
        "git",
        "-C",
        "/tmp/clone",
        "rev-parse",
        "--verify",
        "--quiet",
        "refs/heads/spec/x-v3",
    ]


# Task 4: discovery_* methods
def _capture(monkeypatch, returncode=20, stdout=None):
    """Фейк subprocess.run для discovery CLI вызовов."""
    from types import SimpleNamespace

    seen: list[dict] = []
    payload = (
        stdout
        if stdout is not None
        else json.dumps(
            {
                "lifecycle": "awaiting_input",
                "gate": "unknown",
                "readiness": "unknown",
                "next_action": {"session_id": "s-9", "question_id": "Q-01"},
                "findings": [],
                "readiness_findings": [],
                "operation": {"status": "ok", "reason": ""},
            }
        )
    )

    def fake_run(argv, **kwargs):
        seen.append({"argv": list(argv), **kwargs})
        return SimpleNamespace(returncode=returncode, stdout=payload, stderr="")

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    return seen


def test_discovery_start_argv_and_boundary(monkeypatch, tmp_path, discovery_ws):
    seen = _capture(monkeypatch)
    reply = RealOps().discovery_start("customer", "o/alpha", None, None, str(tmp_path))
    argv = seen[0]["argv"]
    assert argv[:5] == [
        "uv",
        "run",
        "--frozen",
        "--project",
        str(discovery_ws / "discovery"),
    ]
    assert argv[5:] == [
        "discovery",
        "start",
        "--frame",
        "customer",
        "--target",
        "o/alpha",
    ]
    assert seen[0]["cwd"] == str(tmp_path)
    assert seen[0]["capture_output"] is True and seen[0]["text"] is True
    assert reply.code == 20 and reply.envelope["next_action"]["session_id"] == "s-9"


def test_discovery_start_engineer_traces_to_argv(monkeypatch, tmp_path):
    seen = _capture(monkeypatch)
    RealOps().discovery_start("engineer", "o/alpha", "customer.md", None, str(tmp_path))
    assert seen[0]["argv"][-2:] == ["--traces-to", "customer.md"]


def test_discovery_start_engineer_upstream_and_session_id(monkeypatch, tmp_path):
    """T1 (§11.4.6): upstream уходит `--upstream`, без `--traces-to`; id — write-ahead."""
    seen = _capture(monkeypatch)
    RealOps().discovery_start(
        "engineer",
        "o/alpha",
        None,
        str(tmp_path / "upstream.md"),
        str(tmp_path),
        session_id="s-r-e",
        lock_fd=7,
    )
    argv = seen[0]["argv"]
    assert argv[argv.index("start") :] == [
        "start",
        "--frame",
        "engineer",
        "--target",
        "o/alpha",
        "--upstream",
        str(tmp_path / "upstream.md"),
        "--session-id",
        "s-r-e",
    ]
    assert "--traces-to" not in argv
    assert seen[0]["pass_fds"] == (7,)


def test_discovery_without_lock_fd_passes_no_fds(monkeypatch, tmp_path):
    seen = _capture(monkeypatch)
    RealOps().discovery_start("customer", "o/alpha", None, None, str(tmp_path))
    assert seen[0]["pass_fds"] == ()


def test_discovery_start_upstream_with_traces_to_is_synthetic_1(monkeypatch, tmp_path):
    """T2: заданы оба — синтетический 1 ДО subprocess (инвариант порта)."""
    seen = _capture(monkeypatch)
    reply = RealOps().discovery_start(
        "engineer",
        "o/alpha",
        "customer.md",
        str(tmp_path / "upstream.md"),
        str(tmp_path),
    )
    assert seen == []
    assert reply.code == 1 and "--upstream" in reply.envelope["operation"]["reason"]


@pytest.mark.parametrize(
    ("code", "stdout"),
    [(20, None), (0, "not json"), (2, "")],
    ids=["approve-20", "not-json", "no-envelope"],
)
def test_discovery_approve_impossible_forms_are_synthetic_1(
    monkeypatch, tmp_path, code, stdout
):
    """T3: 20 у approve — невозможная форма; без envelope — граница."""
    _capture(monkeypatch, returncode=code, stdout=stdout)
    reply = RealOps().discovery_approve(
        str(tmp_path / "b.md"), "o/alpha", 7, "d/brief.md", str(tmp_path)
    )
    assert reply.code == 1


def test_discovery_approve_argv_and_refusal_code(monkeypatch, tmp_path):
    envelope = {
        "lifecycle": "complete",
        "gate": "pass",
        "readiness": "ready",
        "next_action": {},
        "findings": [],
        "readiness_findings": [],
        "operation": {"status": "refused", "reason": "brief_bytes_diverged"},
    }
    seen = _capture(monkeypatch, returncode=2, stdout=json.dumps(envelope))
    reply = RealOps().discovery_approve(
        str(tmp_path / "b.md"), "o/alpha", 7, "d/brief.md", str(tmp_path), lock_fd=5
    )
    argv = seen[0]["argv"]
    assert argv[argv.index("approve") :] == [
        "approve",
        str(tmp_path / "b.md"),
        "--repo",
        "o/alpha",
        "--pr",
        "7",
        "--path",
        "d/brief.md",
    ]
    assert seen[0]["pass_fds"] == (5,)
    assert reply.code == 2


def test_discovery_status_and_brief_argv(monkeypatch, tmp_path):
    seen = _capture(
        monkeypatch,
        returncode=0,
        stdout=json.dumps(
            {
                "lifecycle": "complete",
                "gate": "pass",
                "readiness": "ready",
                "next_action": {},
                "findings": [],
                "readiness_findings": [],
                "operation": {"status": "ok", "reason": ""},
            }
        ),
    )
    RealOps().discovery_status("s-9", str(tmp_path))
    RealOps().discovery_brief("s-9", str(tmp_path / "out.md"), str(tmp_path))
    assert seen[0]["argv"][5:] == ["discovery", "status", "--session", "s-9"]
    assert seen[1]["argv"][5:] == [
        "discovery",
        "brief",
        "--session",
        "s-9",
        "--out",
        str(tmp_path / "out.md"),
    ]


def test_discovery_reply_is_synthetic_on_bad_stdout(monkeypatch, tmp_path):
    _capture(monkeypatch, returncode=0, stdout="garbage")
    reply = RealOps().discovery_status("s-9", str(tmp_path))
    assert reply.code == 1


# --- pr_closure / agent_login / caller_login (§I10 для v1, спека
# 2026-09-28 §4.1 п.3 и §8) ------------------------------------------------


def _closure_payload(nodes, state="CLOSED", closed_at="2026-09-23T09:44:23Z"):
    return json.dumps(
        {
            "data": {
                "repository": {
                    "pullRequest": {
                        "state": state,
                        "closedAt": closed_at,
                        "timelineItems": {"nodes": nodes},
                    }
                }
            }
        }
    )


def _event(kind, login, at):
    return {"__typename": kind, "actor": {"login": login}, "createdAt": at}


def test_pr_closure_is_one_graphql_query_with_three_item_types(monkeypatch):
    """Один запрос: timeline и `state` — из одного ответа (атомарность)."""
    calls = _install_fake_run(
        monkeypatch,
        stdout=_closure_payload(
            [
                _event("ClosedEvent", "andrei-shtanakov", "2026-09-23T09:44:23Z"),
            ]
        ),
    )

    RealOps().pr_closure(REPO_SLUG, 373)

    assert len(calls) == 1
    argv = calls[0].argv
    assert argv[:3] == ["gh", "api", "graphql"]
    query = argv[argv.index("-f") + 1]
    assert (
        "timelineItems(itemTypes:[CLOSED_EVENT,REOPENED_EVENT,"
        "HEAD_REF_DELETED_EVENT],last:3)"
    ) in query
    assert "state" in query and "closedAt" in query
    assert "p=373" in argv


def test_pr_closure_order_of_373_passes_the_branch_deletion_signal(
    monkeypatch,
):
    """Порядок #373: закрыл владелец, ветку удалил ПОЗЖЕ — не сигнал."""
    _install_fake_run(
        monkeypatch,
        stdout=_closure_payload(
            [
                _event("ClosedEvent", "andrei-shtanakov", "2026-09-23T09:44:23Z"),
                _event(
                    "HeadRefDeletedEvent", "andrei-shtanakov", "2026-09-23T10:46:55Z"
                ),
            ]
        ),
    )

    assert RealOps().pr_closure(REPO_SLUG, 373) == {
        "state": "CLOSED",
        "closed_by": "andrei-shtanakov",
        "closed_at": "2026-09-23T09:44:23Z",
        "head_deleted_first": False,
    }


@pytest.mark.parametrize(
    "nodes",
    [
        [
            _event("HeadRefDeletedEvent", "bot", "2026-09-23T09:44:20Z"),
            _event("ClosedEvent", "bot", "2026-09-23T09:44:23Z"),
        ],
        [
            _event("ClosedEvent", "bot", "2026-09-23T09:44:23Z"),
            _event("HeadRefDeletedEvent", "bot", "2026-09-23T09:44:23Z"),
        ],
    ],
    ids=["deleted-before", "deleted-same-second-after"],
)
def test_pr_closure_flags_closing_by_branch_deletion(nodes, monkeypatch):
    """Удаление ветки тем же актором раньше или в ту же секунду — сигнал."""
    _install_fake_run(monkeypatch, stdout=_closure_payload(nodes))

    facts = RealOps().pr_closure(REPO_SLUG, 373)

    assert facts is not None and facts["head_deleted_first"] is True


def test_pr_closure_deletion_by_another_actor_is_not_the_signal(monkeypatch):
    _install_fake_run(
        monkeypatch,
        stdout=_closure_payload(
            [
                _event("HeadRefDeletedEvent", "bot", "2026-09-23T09:44:20Z"),
                _event("ClosedEvent", "andrei-shtanakov", "2026-09-23T09:44:23Z"),
            ]
        ),
    )

    facts = RealOps().pr_closure(REPO_SLUG, 373)

    assert facts is not None and facts["head_deleted_first"] is False


@pytest.mark.parametrize(
    "kw",
    [
        {"stdout": _closure_payload([])},
        {
            "stdout": _closure_payload(
                [
                    _event("ClosedEvent", "a", "2026-09-23T09:44:23Z"),
                    _event("ReopenedEvent", "a", "2026-09-23T09:50:00Z"),
                ],
                state="OPEN",
            )
        },
        {
            "stdout": _closure_payload(
                [
                    _event("HeadRefDeletedEvent", "a", "2026-09-23T09:44:23Z"),
                ]
            )
        },
        {
            "stdout": _closure_payload(
                [
                    {
                        "__typename": "ClosedEvent",
                        "actor": None,
                        "createdAt": "2026-09-23T09:44:23Z",
                    },
                ]
            )
        },
        {"returncode": 1, "stderr": "rate limited"},
        {"stdout": "not json"},
    ],
    ids=[
        "empty",
        "last-is-reopened",
        "no-close-event",
        "actor-unknown",
        "request-failed",
        "broken-json",
    ],
)
def test_pr_closure_unknown_or_reopened_is_none(kw, monkeypatch):
    """Факт закрытия не установлен — None, вызывающий читает fail-closed."""
    _install_fake_run(monkeypatch, **kw)

    assert RealOps().pr_closure(REPO_SLUG, 373) is None


def test_agent_login_asks_github_under_the_agent_profile(monkeypatch, tmp_path):
    """Учётка агента — из профиля (`REVIEW_GH_CONFIG_DIR`), не из кода."""
    monkeypatch.setenv("REVIEW_GH_CONFIG_DIR", str(tmp_path))
    calls = _install_fake_run(monkeypatch, stdout="ai-prosto\n")

    assert RealOps().agent_login() == "ai-prosto"
    assert calls[0].argv == ["gh", "api", "user", "--jq", ".login"]
    assert calls[0].kwargs["env"]["GH_CONFIG_DIR"] == str(tmp_path)


def test_agent_login_defaults_to_the_review_profile(monkeypatch):
    monkeypatch.delenv("REVIEW_GH_CONFIG_DIR", raising=False)
    monkeypatch.setattr(ops_mod.Path, "is_dir", lambda self: True)
    calls = _install_fake_run(monkeypatch, stdout="ai-prosto\n")

    assert RealOps().agent_login() == "ai-prosto"
    assert calls[0].kwargs["env"]["GH_CONFIG_DIR"] == str(
        Path.home() / ".config" / "review"
    )


def test_agent_login_without_profile_is_none_and_asks_nothing(monkeypatch, tmp_path):
    monkeypatch.setenv("REVIEW_GH_CONFIG_DIR", str(tmp_path / "нет"))
    calls = _install_fake_run(monkeypatch, stdout="ai-prosto\n")

    assert RealOps().agent_login() is None
    assert calls == []


@pytest.mark.parametrize(
    "kw",
    [
        {"returncode": 1, "stderr": "not logged in"},
        {"returncode": 1, "stdout": "stale-login\n"},
        {"stdout": "\n"},
    ],
    ids=["gh-failed", "failed-with-stdout", "empty-login"],
)
def test_logins_unknown_are_none(kw, monkeypatch, tmp_path):
    monkeypatch.setenv("REVIEW_GH_CONFIG_DIR", str(tmp_path))
    _install_fake_run(monkeypatch, **kw)

    assert RealOps().agent_login() is None
    assert RealOps().caller_login() is None


def test_caller_login_uses_the_callers_own_profile(monkeypatch):
    """Вызывающая учётка — окружение вызова как есть, без подмены профиля."""
    monkeypatch.delenv("GH_CONFIG_DIR", raising=False)
    calls = _install_fake_run(monkeypatch, stdout="andrei-shtanakov\n")

    assert RealOps().caller_login() == "andrei-shtanakov"
    assert calls[0].argv == ["gh", "api", "user", "--jq", ".login"]
    assert "GH_CONFIG_DIR" not in (calls[0].kwargs.get("env") or {})


def test_logins_survive_missing_gh_binary(monkeypatch, tmp_path):
    monkeypatch.setenv("REVIEW_GH_CONFIG_DIR", str(tmp_path))

    def _no_gh(argv, **kwargs):
        raise FileNotFoundError("gh")

    monkeypatch.setattr(ops_mod.subprocess, "run", _no_gh)

    assert RealOps().agent_login() is None
    assert RealOps().caller_login() is None


def test_commit_paths_ignored_file_with_glob_metachars(tmp_path):
    """Имя с `[` (engineer-ref, ревью #220) под ignore-правилом — тоже
    распознаётся игнорируемым и форсится буквально."""
    repo = _ignored_repo(tmp_path, "spec/*\n!spec/*.md\n")
    (repo / "spec").mkdir()
    rel = "spec/notes[v2].json"
    (repo / rel).write_text("{}\n", encoding="utf-8")
    RealOps().commit_paths(str(repo), [rel], "glob")
    assert _git(repo, "rev-parse", f"HEAD:{rel}").returncode == 0


# --- charter_codes_elsewhere на настоящем git (#481 C-a) ------------------


def _codes_world(tmp_path: Path) -> tuple[Path, Path]:
    """bare origin + клон цели. master несёт charter'ы своего и чужого
    воркстрима; ветки — candidate W1/W2, finalize, свой candidate и
    посторонняя, у каждой — charter схемы 2 со своим кодом."""
    real_run = subprocess.run
    origin = tmp_path / "origin.git"
    seed = tmp_path / "seed"
    real_run(["git", "init", "-q", "--bare", "-b", "master", str(origin)], check=True)
    real_run(["git", "init", "-q", "-b", "master", str(seed)], check=True)

    def git(*args: str) -> None:
        real_run(["git", "-C", str(seed), *args], check=True, capture_output=True)

    def charter(ws: str, code: str | None) -> None:
        path = seed / "workstreams" / ws / "spec" / "00-charter.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        meta = "spec_stage: charter"
        if code:
            meta = f"schema: 2\ncode: {code}\nplan_item: todo://alpha/x"
        path.write_text(f"---\n{meta}\n---\n# C\n")

    git("config", "user.email", "t@e.st")
    git("config", "user.name", "test")
    charter("WS-BASE", "BASE")
    charter("WS-OWN", "OWN")
    charter("WS-OLD", None)  # схема 1 — кода нет
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    git("remote", "add", "origin", str(origin))
    git("push", "-q", "origin", "master")
    for branch, ws, code in (
        ("spec/WS-B-approve-1-1-1", "WS-B", "CANDW1"),
        ("spec/WS-C-approve-2-1-1", "WS-C", "CANDW2"),
        ("spec/WS-D-approve-1-1-1-final", "WS-D", "FINAL"),
        ("spec/WS-OWN-approve-1-1-2", "WS-OWN", "OWNCAND"),
        ("feature/x", "WS-F", "FEAT"),
    ):
        git("switch", "-q", "-c", branch, "master")
        charter(ws, code)
        git("add", "-A")
        git("commit", "-q", "-m", branch)
        git("push", "-q", "origin", branch)
    target = tmp_path / "target"
    real_run(["git", "clone", "-q", str(origin), str(target)], check=True)
    return origin, target


def _gh_listing(
    monkeypatch, heads: list[str], *, returncode: int = 0
) -> list[list[str]]:
    """Подменяет ТОЛЬКО `gh` (листинг открытых PR); git идёт настоящий."""
    real_run = subprocess.run
    gh_calls: list[list[str]] = []

    def run(argv, **kwargs):
        if argv[0] != "gh":
            return real_run(argv, **kwargs)
        gh_calls.append(list(argv))
        out = json.dumps([{"headRefName": h} for h in heads])
        return subprocess.CompletedProcess(argv, returncode, out, "gh: boom")

    monkeypatch.setattr(ops_mod.subprocess, "run", run)
    return gh_calls


_ALL_HEADS = [
    "spec/WS-B-approve-1-1-1",
    "spec/WS-C-approve-2-1-1",
    "spec/WS-D-approve-1-1-1-final",
    "spec/WS-OWN-approve-1-1-2",
    "feature/x",
]


def test_charter_codes_elsewhere_reads_base_and_foreign_w1_candidates(
    tmp_path, monkeypatch
):
    """Настоящий fetch `+refs/heads/<ref>:refs/criteria-codes/<ref>` и
    `charters_at` (#481 C-a): коды — с верхушки base и из открытых candidate
    W1 ЧУЖИХ воркстримов; W2, finalize, свой candidate, посторонняя ветка,
    схема 1 и свой charter на base — мимо, лишние ref'ы не забираются."""
    _, target = _codes_world(tmp_path)
    gh_calls = _gh_listing(monkeypatch, _ALL_HEADS)
    got = RealOps().charter_codes_elsewhere(str(target), REPO_SLUG, "master", "WS-OWN")
    assert got == {"BASE": "WS-BASE", "CANDW1": "WS-B"}
    assert gh_calls == [
        [
            "gh",
            "pr",
            "list",
            "-R",
            REPO_SLUG,
            "--state",
            "open",
            "--limit",
            "500",
            "--json",
            "headRefName",
        ]
    ]
    refs = subprocess.run(
        ["git", "-C", str(target), "for-each-ref", "--format=%(refname)"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    assert {r for r in refs if r.startswith("refs/criteria-codes/")} == {
        "refs/criteria-codes/master",
        "refs/criteria-codes/spec/WS-B-approve-1-1-1",
    }


def test_charter_codes_elsewhere_sees_base_moved_after_clone(tmp_path, monkeypatch):
    """Читается ЖИВАЯ верхушка origin, а не устаревший локальный ref:
    charter, влитый в origin после клона, виден без ручного fetch."""
    origin, target = _codes_world(tmp_path)
    late = tmp_path / "late"
    subprocess.run(["git", "clone", "-q", str(origin), str(late)], check=True)
    path = late / "workstreams" / "WS-LATE" / "spec" / "00-charter.md"
    path.parent.mkdir(parents=True)
    path.write_text("---\nschema: 2\ncode: LATE\nplan_item: todo://alpha/y\n---\n")
    ident = ("-c", "user.email=t@e.st", "-c", "user.name=t")
    for args in (
        (*ident, "add", "-A"),
        (*ident, "commit", "-qm", "late"),
        ("push", "-q", "origin", "master"),
    ):
        subprocess.run(["git", "-C", str(late), *args], check=True)
    _gh_listing(monkeypatch, [])
    got = RealOps().charter_codes_elsewhere(str(target), REPO_SLUG, "master", "WS-OWN")
    assert got == {"BASE": "WS-BASE", "LATE": "WS-LATE"}


@pytest.mark.parametrize(
    ("heads", "rc", "needle"),
    [
        ([], 1, "gh pr list"),
        (["spec/WS-GONE-approve-1-1-1"], 0, "fetch spec/WS-GONE-approve-1-1-1"),
    ],
    ids=["gh-fails", "candidate-gone-from-origin"],
)
def test_charter_codes_elsewhere_unavailable_fact_raises(
    tmp_path, monkeypatch, heads, rc, needle
):
    """Недоступный факт — RuntimeError (fail-closed), а не пустой ответ:
    отказ gh и candidate, которого уже нет в origin."""
    _, target = _codes_world(tmp_path)
    _gh_listing(monkeypatch, heads, returncode=rc)
    with pytest.raises(RuntimeError, match=needle):
        RealOps().charter_codes_elsewhere(str(target), REPO_SLUG, "master", "WS-OWN")


def test_ops_agent_login_config_error_is_none_with_reason(
    monkeypatch, tmp_path, capsys
):
    """Битый конфиг: None («не установлено») и причина в stderr."""
    path = tmp_path / "darkfactory" / "config.toml"
    path.parent.mkdir(parents=True)
    path.write_text("schema = 1\n", encoding="utf-8")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.delenv("REVIEW_GH_CONFIG_DIR", raising=False)
    calls = _install_fake_run(monkeypatch, stdout="ai-prosto\n")

    assert RealOps().agent_login() is None
    assert capsys.readouterr().err.startswith("DarkFactory config: ")
    assert calls == []


def _edge_model_config(tmp_path: Path, monkeypatch, harness: str, mode: str) -> None:
    from tests.df_config_fixture import use_test_real_home

    home = tmp_path / "real-home"
    home.mkdir(exist_ok=True)
    use_test_real_home(monkeypatch, home)
    xdg = tmp_path / f"xdg-{harness}-{mode}"
    env = write_config(xdg, mode=mode, **_STRICT_GH_DIRS)
    path = xdg / "darkfactory" / "config.toml"
    text = path.read_text(encoding="utf-8").replace("test-model", "m-x")
    path.write_text(text.replace('author = "claude"', f'author = "{harness}"'), "utf-8")
    monkeypatch.setenv("XDG_CONFIG_HOME", env["XDG_CONFIG_HOME"])


def test_edge_check_model_from_config_in_test(tmp_path, monkeypatch):
    from governance.edge_check import coordinator

    _edge_model_config(tmp_path, monkeypatch, "claude", "test")
    assert ops_mod.edge_check_model() == "m-x"
    _edge_model_config(tmp_path, monkeypatch, "codex", "test")
    assert ops_mod.edge_check_model() == coordinator.DEFAULT_MODEL
    _edge_model_config(tmp_path, monkeypatch, "claude", "strict")
    assert ops_mod.edge_check_model() == coordinator.DEFAULT_MODEL


def test_edge_check_level_passes_the_configured_model(tmp_path, monkeypatch):
    from governance.edge_check import coordinator

    seen: dict[str, object] = {}

    def fake(*args: object, **kwargs: object) -> str:
        seen.update(kwargs)
        return "ok"

    monkeypatch.setattr(coordinator, "run_level", fake)
    monkeypatch.setattr(ops_mod, "edge_check_model", lambda: "m-y")
    ops = RealOps.__new__(RealOps)
    assert ops.edge_check_level(None, tmp_path, 1, tmp_path) == "ok"
    assert seen["model"] == "m-y"


# --- FLEET_ROOT для целей вне workspace.root (план 3c-2, Task 3) -------------


def _workspace(monkeypatch, tmp_path):
    """Подменяет корень workspace каталогом теста."""
    ws = tmp_path / "ws"
    ws.mkdir()
    monkeypatch.setattr(ops_mod.df_config, "workspace_root", lambda *a, **k: ws)
    return ws


def test_script_target_none_and_inside_root_keep_repo_name(monkeypatch, tmp_path):
    ws = _workspace(monkeypatch, tmp_path)
    (ws / "proj").mkdir()

    assert ops_mod.script_target("proj", None) == ("proj", {})
    assert ops_mod.script_target("proj", str(ws / "proj")) == ("proj", {})


def test_script_target_outside_root_overrides_fleet_root(monkeypatch, tmp_path):
    _workspace(monkeypatch, tmp_path)
    outside = tmp_path / "elsewhere" / "myrepo"
    outside.mkdir(parents=True)

    name, env = ops_mod.script_target("myrepo", str(outside))

    assert name == "myrepo"
    assert env == {"FLEET_ROOT": str((tmp_path / "elsewhere").resolve())}


def test_script_target_same_name_in_other_dir_is_outside(monkeypatch, tmp_path):
    """Тот же `<repo>`, но чекаут не в `<root>/<repo>` — это «вне»."""
    ws = _workspace(monkeypatch, tmp_path)
    other = ws / "nested" / "proj"
    other.mkdir(parents=True)

    name, env = ops_mod.script_target("proj", str(other))

    assert name == "proj"
    assert env == {"FLEET_ROOT": str((ws / "nested").resolve())}


def test_script_target_uses_directory_name_not_repo_name(monkeypatch, tmp_path):
    _workspace(monkeypatch, tmp_path)
    outside = tmp_path / "x" / "checkout-dir"
    outside.mkdir(parents=True)

    assert ops_mod.script_target("slug", str(outside))[0] == "checkout-dir"


def test_review_outside_root_sets_fleet_root_and_dir_name(monkeypatch, tmp_path):
    _workspace(monkeypatch, tmp_path)
    outside = tmp_path / "elsewhere" / "myrepo"
    outside.mkdir(parents=True)
    monkeypatch.setenv("KEEP_ME", "1")
    calls = _install_fake_run(monkeypatch, returncode=0)

    RealOps().review("myrepo", 7, target_dir=str(outside))

    assert calls[0].argv[2:] == ["myrepo", "7"]
    env = calls[0].kwargs["env"]
    assert env["FLEET_ROOT"] == str((tmp_path / "elsewhere").resolve())
    assert env["KEEP_ME"] == "1"


def test_review_without_target_dir_has_no_env_override(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0)

    RealOps().review("devtools", 7)

    assert "env" not in calls[0].kwargs


def test_merge_and_human_merge_outside_root_set_fleet_root(monkeypatch, tmp_path):
    _workspace(monkeypatch, tmp_path)
    outside = tmp_path / "elsewhere" / "myrepo"
    outside.mkdir(parents=True)
    calls = _install_fake_run(monkeypatch, returncode=0)
    ops = RealOps()

    ops.merge("slug", 3, "abc", target_dir=str(outside))
    ops.human_merge("slug", 3, "abc", target_dir=str(outside))

    root = str((tmp_path / "elsewhere").resolve())
    for call in calls:
        assert call.argv[2:4] == ["myrepo", "3"]
        assert call.kwargs["env"]["FLEET_ROOT"] == root


def test_merge_inside_root_has_no_env_override(monkeypatch, tmp_path):
    ws = _workspace(monkeypatch, tmp_path)
    (ws / "proj").mkdir()
    calls = _install_fake_run(monkeypatch, returncode=0)

    RealOps().merge("proj", 3, "abc", target_dir=str(ws / "proj"))

    assert "env" not in calls[0].kwargs


def test_mark_ready_argv(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=0)
    assert RealOps().mark_ready("o/r", 7) is True
    assert calls[0].argv == ["gh", "pr", "ready", "7", "-R", "o/r"]


def test_mark_ready_false_on_nonzero(monkeypatch):
    _install_fake_run(monkeypatch, returncode=1)
    assert RealOps().mark_ready("o/r", 7) is False


def test_spec_runner_argv_and_cwd(monkeypatch):
    calls = _install_fake_run(monkeypatch, returncode=3)
    rc = RealOps().spec_runner("/t", ["spec", "approve", "tasks"])
    assert rc == 3
    assert calls[0].argv == ["spec-runner", "spec", "approve", "tasks"]
    assert calls[0].kwargs["cwd"] == "/t"


def _workflow_run(monkeypatch, *, returncode=0, stdout="", stderr=""):
    calls = _install_fake_run(
        monkeypatch, returncode=returncode, stdout=stdout, stderr=stderr
    )
    return RealOps().workflow_files(REPO_SLUG, "abc123"), calls


def test_workflow_files_404_is_empty(monkeypatch):
    got, calls = _workflow_run(
        monkeypatch, returncode=1, stderr="gh: Not Found (HTTP 404)"
    )
    assert got == []
    assert calls[0].argv[:2] == ["gh", "api"]
    assert calls[0].argv[2] == (
        f"repos/{REPO_SLUG}/contents/.github/workflows?ref=abc123"
    )


def test_workflow_files_lists_yaml_only(monkeypatch):
    body = json.dumps(
        [
            {"name": "ci.yml", "type": "file"},
            {"name": "a.yaml", "type": "file"},
            {"name": "README.md", "type": "file"},
            {"name": "sub.yml", "type": "dir"},
        ]
    )
    got, _ = _workflow_run(monkeypatch, stdout=body)
    assert got == ["ci.yml", "a.yaml"]


def test_workflow_files_other_error_is_none(monkeypatch):
    got, _ = _workflow_run(monkeypatch, returncode=1, stderr="HTTP 403: Forbidden")
    assert got is None


def test_workflow_files_non_list_is_none(monkeypatch):
    got, _ = _workflow_run(monkeypatch, stdout='{"message": "x"}')
    assert got is None


def test_edit_pr_uses_rest_patch(monkeypatch: pytest.MonkeyPatch) -> None:
    """REST, не `gh pr edit`: тот в gh 2.70 падает на снятых Projects (classic)."""
    seen: list[list[str]] = []

    def fake_run(argv: list[str], **_: object) -> subprocess.CompletedProcess:
        seen.append(argv)
        return subprocess.CompletedProcess(argv, 0, "{}", "")

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    RealOps().edit_pr("/t", "o/r", 7, "T", "@B")
    assert seen == [
        ["gh", "api", "-X", "PATCH", "repos/o/r/pulls/7", "-f", "title=T",
         "-f", "body=@B"]
    ]  # fmt: skip


def test_edit_pr_failure_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(argv: list[str], **_: object) -> subprocess.CompletedProcess:
        return subprocess.CompletedProcess(argv, 1, "", "boom")

    monkeypatch.setattr(ops_mod.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match="PATCH pulls/7 rc=1: boom"):
        RealOps().edit_pr("/t", "o/r", 7, "T", "B")


def test_author_prompt_carries_edge_rules():
    from governance.edge_check.author_rules import rules_for

    prompt = ops_mod.author_prompt("requirements", "s", "ws/spec", None, "/o")
    assert rules_for("requirements") in prompt


def test_revise_prompt_has_rules_findings_decisions() -> None:
    prompt = ops_mod.revise_prompt(
        "requirements",
        "s",
        "ws/spec",
        "/o/10-requirements.md",
        "CURRENT-NODE-TEXT",
        "FINDING-ONE",
        "DECISION-ONE",
    )
    assert "#### FR-NN:" in prompt
    assert "/o/10-requirements.md" in prompt
    for part in ("CURRENT-NODE-TEXT", "FINDING-ONE", "DECISION-ONE"):
        assert part in prompt
    assert "Решение заказчика:" in prompt and "Причина:" in prompt


def test_revise_delegates_to_launch_author(monkeypatch) -> None:
    seen: list = []
    outcome = LaunchOutcome(0, "")

    def fake_launch(call, make_prompt):
        seen.append((call, make_prompt("/calls/out.md")))
        return outcome

    monkeypatch.setattr(ops_mod.author_launch, "launch_author", fake_launch)
    got = RealOps().revise(_CALL, "requirements", "s", "cur", "find", "dec")
    assert got is outcome
    call, prompt = seen[0]
    assert call is _CALL
    assert "/calls/out.md" in prompt and "find" in prompt


def test_acceptance_prompt_names_orphan_scenario_rule() -> None:
    """Автор приёмки знает правило гейта GC-ORPHAN (живой прогон sdd-runer W4)."""
    from governance.ops import author_prompt

    prompt = author_prompt("acceptance", "s", "b", None, "/o/25-acceptance.md")
    assert "GC-ORPHAN" in prompt and "scenarios:" in prompt
    assert "NOT listed in «Порог приёмки»" in prompt
    # только Should/Could и отложенные (OUT-…) — вне порога; Must с открытым
    # Q остаются в пороге; `test`, а не `manual` (manual — человеческий мерж
    # закрытия через criteria_graph.human_criteria)
    assert "Should- or Could-priority requirements" in prompt
    # трассы отдельного AC — только в грамматике узла: OUT-… не заголовок
    # FR/NFR, coverage_findings и граф такую трассу отвергают (ревью #763)
    assert "OUT-" not in prompt
    assert "only Should/Could FR/NFR ids from 10-requirements.md" in prompt
    assert "Won't" in prompt and "needs no AC" in prompt
    assert "Must requirements stay in the threshold" in prompt
    assert "MUST then enumerate its ACs" in prompt
    assert "`verification: manual` that is NOT listed" not in prompt
    assert "open-question-dependent" not in prompt
