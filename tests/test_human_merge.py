"""Тесты human-merge.sh — триггер человеческого мержа по команде (ADR-ECO-011 D6).

Стратегия та же, что у merge-pr.sh: `gh` — стаб в PATH с журналом вызовов;
«merge API не вызван» доказывается отсутствием вызова в журнале.

Контракт кодов выхода: 0 — мерж (или dry-run); 2 — аргументы/профиль/
состояние PR; 3 — актор не авторизован; 4 — форджа отклонила.
"""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest

from tests.df_config_fixture import ENV_OVERRIDES, write_config

SCRIPT = Path(__file__).resolve().parent.parent / "human-merge.sh"
HEAD_SHA = "0123456789abcdef0123456789abcdef01234567"
HUMAN = "andrei-shtanakov"

GH_STUB = """#!/usr/bin/env bash
echo "GH_CONFIG_DIR=${GH_CONFIG_DIR:-} gh $*" >> "$GH_STUB_LOG"
case "$*" in
  *"api user"*)
    if [ -n "${GH_STUB_USER_FAIL:-}" ]; then
      echo "gh: authentication token expired" >&2; exit 1
    fi
    echo "${GH_STUB_LOGIN:-andrei-shtanakov}" ;;
  *"pr view"*)
    printf '%s\\n' "${GH_STUB_STATE:-OPEN}"
    printf '%s\\n' "${GH_STUB_HEADOID-$GH_STUB_DEFAULT_OID}"
    printf '%s\\n' "${GH_STUB_MERGESTATE-CLEAN}"
    printf '%s\\n' "${GH_STUB_BODY-policy: andrei-shtanakov/approval-policy@aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa}"
    printf '%s\\n' "${GH_STUB_HEADREF-spec/WS-T1-approve-1-0-1}" ;;
  *"api graphql"*)
    # Стаб игнорирует --jq и печатает уже «отжатые» значения — как pr view.
    case "$*" in
      *history*) printf '%s\\n' "${GH_STUB_POLICY_SHA:-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa}" ;;
      *)         printf 'AUTHORIZED_APPROVER_ACCOUNTS=%s\\n' "${GH_STUB_POLICY_ACCOUNTS:-andrei-shtanakov}" ;;
    esac ;;
  *"/merge"*)
    if [ -n "${GH_STUB_MERGE_FAIL:-}" ]; then
      echo "Head branch was modified. Review and try the merge again." >&2
      exit 1
    fi
    echo '{"merged":true}' ;;
esac
"""


#: Стаб `uv`: журнал вызова (с cwd и профилем) и код проверяльщика brief-PR.
UV_STUB = """#!/usr/bin/env bash
echo "cwd=$(pwd) GH_CONFIG_DIR=${GH_CONFIG_DIR:-} UV_PROJECT_ENVIRONMENT=${UV_PROJECT_ENVIRONMENT:-} uv $*" >> "$GH_STUB_LOG"
[ "${UV_STUB_EXIT:-0}" = 0 ] && echo "${UV_STUB_PIN:-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa}"
exit "${UV_STUB_EXIT:-0}"
"""


#: strict: профили gh — из перечня песочницы; человек — явным env.
_STRICT_DIRS = {
    "agent_gh_config_dir": Path("~/.config/review"),
    "human_gh_config_dir": Path("~/.config/gh"),
}


class Fleet:
    def __init__(self, tmp_path: Path) -> None:
        self.fleet_root = tmp_path / "fleet"
        self.repo = self.fleet_root / "demo"
        self.stub_bin = tmp_path / "bin"
        self.gh_log = tmp_path / "gh.log"
        # Профили и источник политики — из конфига DarkFactory (умолчаний нет).
        self.xdg = tmp_path / "xdg"
        self.human_profile = self.xdg / "gh-human"
        self.agent_profile = self.xdg / "gh-agent"
        write_config(self.xdg)
        self.default_env: dict[str, str] = {}
        self.repo.mkdir(parents=True)
        subprocess.run(
            ["git", "init", "-q", "-b", "master", str(self.repo)],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [
                "git",
                "-C",
                str(self.repo),
                "remote",
                "add",
                "origin",
                "git@github.com:andrei-shtanakov/demo.git",
            ],
            check=True,
            capture_output=True,
        )
        self.stub_bin.mkdir()
        gh = self.stub_bin / "gh"
        gh.write_text(GH_STUB)
        gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
        uv = self.stub_bin / "uv"
        uv.write_text(UV_STUB)
        uv.chmod(uv.stat().st_mode | stat.S_IXUSR)

    def strict(self) -> None:
        """Режим strict: профили — из перечня песочницы, человек — явным env."""
        write_config(self.xdg, mode="strict", **_STRICT_DIRS)
        self.default_env = {"HUMAN_GH_CONFIG_DIR": str(self.human_profile)}

    def env(self, **extra: str) -> dict[str, str]:
        env = os.environ.copy()
        for key in ("GH_CONFIG_DIR", *ENV_OVERRIDES):
            env.pop(key, None)
        env.update(
            XDG_CONFIG_HOME=str(self.xdg),
            PATH=f"{self.stub_bin}:{env['PATH']}",
            FLEET_ROOT=str(self.fleet_root),
            GH_STUB_LOG=str(self.gh_log),
            GH_STUB_DEFAULT_OID=HEAD_SHA,
        )
        env.update(self.default_env)
        env.update(extra)
        return env

    def run(self, *args: str, **env_extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["sh", str(SCRIPT), "demo", "7", *args],
            env=self.env(**env_extra),
            capture_output=True,
            text=True,
            check=False,
        )

    def calls(self) -> list[str]:
        return self.gh_log.read_text().splitlines() if self.gh_log.exists() else []

    def merge_calls(self) -> list[str]:
        return [ln for ln in self.calls() if "/merge" in ln]


@pytest.fixture()
def fleet(tmp_path: Path) -> Fleet:
    return Fleet(tmp_path)


def test_merges_from_operator_profile_with_head_pin(fleet: Fleet) -> None:
    """Ровно один вызов мержа: merge-коммит, пин головы, профиль человека из
    конфига (`accounts.human_gh_config_dir`), не агентский."""
    res = fleet.run()
    assert res.returncode == 0, res.stderr
    assert fleet.merge_calls() == [
        (
            f"GH_CONFIG_DIR={fleet.human_profile} gh api -X PUT "
            "repos/andrei-shtanakov/demo/pulls/7/merge "
            f"-f merge_method=merge -f sha={HEAD_SHA}"
        )
    ]
    assert f"by {HUMAN}" in res.stdout


def test_test_mode_config_policy_is_ignored(fleet: Fleet) -> None:
    """test: `[policy]` ≠ SSOT не сверяется и не читается — мерж, без сети
    политики."""
    write_config(fleet.xdg, policy_repo="o/p", policy_ref="rel", policy_path="x.env")
    res = fleet.run()
    assert res.returncode == 0, res.stderr
    assert not [ln for ln in fleet.calls() if "api graphql" in ln]


def test_strict_policy_from_authority_root_ssot(fleet: Fleet) -> None:
    """strict: координаты — SSOT source.env; совпавший `[policy]` пропускается."""
    write_config(fleet.xdg, mode="strict", **_STRICT_DIRS)
    res = fleet.run(HUMAN_GH_CONFIG_DIR=str(fleet.human_profile))
    assert res.returncode == 0, res.stderr
    graphql = [ln for ln in fleet.calls() if "api graphql" in ln]
    assert graphql and all(
        "-F o=andrei-shtanakov -F n=approval-policy " in ln for ln in graphql
    ), graphql
    assert "-F q=refs/heads/main -F p=policy/approvers.env" in graphql[0]


def test_strict_config_policy_cannot_redirect_source(fleet: Fleet) -> None:
    """strict: `[policy]` конфига ≠ SSOT — отказ 2 до сети, без мержа."""
    write_config(fleet.xdg, mode="strict", policy_repo="o/p", **_STRICT_DIRS)
    res = fleet.run(HUMAN_GH_CONFIG_DIR=str(fleet.human_profile))
    assert res.returncode == 2
    assert "diverges from authority-root SSOT" in res.stderr
    assert "o/p@main" in res.stderr
    assert fleet.calls() == []


def test_no_config_file_skips_policy_cross_check(fleet: Fleet) -> None:
    """Файла конфига нет, профили — env: сверять `[policy]` не с чем, источник —
    SSOT source.env (F1)."""
    (fleet.xdg / "darkfactory" / "config.toml").unlink()
    res = fleet.run(
        HUMAN_GH_CONFIG_DIR=str(fleet.human_profile),
        REVIEW_GH_CONFIG_DIR=str(fleet.agent_profile),
    )
    assert res.returncode == 0, res.stderr
    graphql = [ln for ln in fleet.calls() if "api graphql" in ln]
    assert graphql and all(
        "-F o=andrei-shtanakov -F n=approval-policy " in ln for ln in graphql
    ), graphql


def test_agent_profile_from_config_is_refused(fleet: Fleet) -> None:
    """strict: профиль человека, совпавший с агентским ИЗ КОНФИГА
    (`accounts.agent_gh_config_dir`, env агента не задан), — отказ до сети."""
    fleet.strict()
    agent_dir = Path.home() / ".config" / "review"
    res = fleet.run(HUMAN_GH_CONFIG_DIR=str(agent_dir))
    assert res.returncode == 2, res.stderr
    assert "the agent profile" in res.stderr
    assert fleet.calls() == []


def test_no_config_exit2(fleet: Fleet, tmp_path: Path) -> None:
    """Без env и без конфига — код 2, сообщение называет путь конфига."""
    empty = tmp_path / "empty-xdg"
    res = fleet.run(XDG_CONFIG_HOME=str(empty))
    assert res.returncode == 2
    assert str(empty / "darkfactory" / "config.toml") in res.stderr
    assert fleet.calls() == []


def test_test_mode_without_policy_table_reads_no_policy_repo(fleet: Fleet) -> None:
    """test без `[policy]` — сверять нечего; репо политики не читается."""
    path = fleet.xdg / "darkfactory" / "config.toml"
    text = path.read_text(encoding="utf-8")
    head, _, tail = text.partition("[policy]")
    path.write_text(head + tail.split("\n\n", 1)[1], encoding="utf-8")
    res = fleet.run()
    assert res.returncode == 0, res.stderr
    assert not [ln for ln in fleet.calls() if "api graphql" in ln]


def test_explicit_human_profile_is_passed_through(fleet: Fleet, tmp_path: Path) -> None:
    profile = tmp_path / "gh-human"
    profile.mkdir()
    res = fleet.run("--squash", HUMAN_GH_CONFIG_DIR=str(profile))
    assert res.returncode == 0, res.stderr
    assert fleet.merge_calls() == [
        (
            f"GH_CONFIG_DIR={profile} gh api -X PUT "
            "repos/andrei-shtanakov/demo/pulls/7/merge "
            f"-f merge_method=squash -f sha={HEAD_SHA}"
        )
    ]


def test_agent_profile_named_explicitly_is_refused(
    fleet: Fleet, tmp_path: Path
) -> None:
    """Профиль агента человеческим актом быть не может — отказ до сети."""
    fleet.strict()
    agent = tmp_path / "review"
    res = fleet.run(HUMAN_GH_CONFIG_DIR=str(agent), MERGE_GH_CONFIG_DIR=str(agent))
    assert res.returncode == 2, res.stderr
    assert "the agent profile" in res.stderr
    assert fleet.calls() == []


def test_login_outside_policy_is_refused(fleet: Fleet) -> None:
    fleet.strict()
    res = fleet.run(GH_STUB_POLICY_ACCOUNTS="someone-else")
    assert res.returncode == 3, res.stderr
    assert "approval-policy" in res.stderr
    assert "/merge" not in fleet.gh_log.read_text()


def test_policy_list_is_comma_separated_with_spaces(fleet: Fleet) -> None:
    fleet.strict()
    res = fleet.run(GH_STUB_POLICY_ACCOUNTS=f"someone, {HUMAN} ,other")
    assert res.returncode == 0, res.stderr


def test_policy_changed_after_candidate_is_refused_before_merge(fleet: Fleet) -> None:
    """Смена версии политики после candidate не сжигает человеческий акт:
    отказ до мержа (спека approval-policy §4.5)."""
    fleet.strict()
    res = fleet.run(GH_STUB_POLICY_SHA="b" * 40)
    assert res.returncode == 3, res.stderr
    assert "policy changed" in res.stderr
    assert "/merge" not in fleet.gh_log.read_text()


def test_body_without_policy_line_is_refused(fleet: Fleet) -> None:
    fleet.strict()
    res = fleet.run(GH_STUB_BODY="без пина")
    assert res.returncode == 2, res.stderr
    assert "policy:" in res.stderr


def test_finalize_pr_without_pin_is_judged_by_current_version(fleet: Fleet) -> None:
    """Finalize-PR под «Мерж: человек» пина не несёт — и не обязан: логин
    судится по актуальной версии политики (major ревью PR #344)."""
    fleet.strict()
    res = fleet.run(
        GH_STUB_HEADREF="spec/WS-T1-approve-1-0-1-final", GH_STUB_BODY="без пина"
    )
    assert res.returncode == 0, res.stderr
    assert "/merge" in fleet.gh_log.read_text()
    res = fleet.run(
        GH_STUB_HEADREF="spec/WS-T1-approve-1-0-1-final",
        GH_STUB_BODY="без пина",
        GH_STUB_POLICY_ACCOUNTS="someone-else",
    )
    assert res.returncode == 3, res.stderr


def test_missing_head_ref_refuses_before_pin_classification(fleet: Fleet) -> None:
    """Пустое/`null` имя ветки не должно уводить в ветвь «прочий PR» и снимать
    проверку пина (major адресного ревью PR #344)."""
    for ref in ("", "null"):
        res = fleet.run(GH_STUB_HEADREF=ref, GH_STUB_POLICY_SHA="b" * 40)
        assert res.returncode == 2, res.stderr
        assert "head branch name" in res.stderr
        assert "/merge" not in fleet.gh_log.read_text()


def test_non_approval_branch_needs_no_pin(fleet: Fleet) -> None:
    res = fleet.run(
        GH_STUB_HEADREF="feat/anything",
        GH_STUB_BODY="обычный PR с лейблом human-merge-required",
    )
    assert res.returncode == 0, res.stderr


def test_env_variable_is_refused(fleet: Fleet) -> None:
    """S7: переменная больше не источник; выставленная — отказ, не молчание."""
    res = fleet.run(AUTHORIZED_APPROVER_ACCOUNTS=HUMAN)
    assert res.returncode == 3, res.stderr
    assert "no longer the policy source" in res.stderr


def test_head_pin_mismatch_refuses(fleet: Fleet) -> None:
    res = fleet.run("--expect-head", "f" * 40)
    assert res.returncode == 2, res.stderr
    assert "re-verify" in res.stderr
    assert fleet.merge_calls() == []


@pytest.mark.parametrize(
    ("env_key", "value"),
    [
        ("GH_STUB_STATE", "MERGED"),
        ("GH_STUB_MERGESTATE", "DIRTY"),
        ("GH_STUB_MERGESTATE", ""),
    ],
)
def test_pr_not_mergeable_refuses(fleet: Fleet, env_key: str, value: str) -> None:
    res = fleet.run(**{env_key: value})
    assert res.returncode == 2, res.stderr
    assert fleet.merge_calls() == []


def test_blocked_by_base_policy_is_allowed_like_merge_pr(fleet: Fleet) -> None:
    """BLOCKED — политика базы для обычного актора; человек с bypass мержит."""
    res = fleet.run(GH_STUB_MERGESTATE="BLOCKED")
    assert res.returncode == 0, res.stderr
    assert len(fleet.merge_calls()) == 1


def test_dry_run_shows_and_does_not_merge(fleet: Fleet) -> None:
    res = fleet.run("--dry-run")
    assert res.returncode == 0, res.stderr
    assert "dry-run" in res.stdout and HEAD_SHA in res.stdout
    assert fleet.merge_calls() == []


def test_forge_rejection_is_code_4(fleet: Fleet) -> None:
    res = fleet.run(GH_STUB_MERGE_FAIL="1")
    assert res.returncode == 4, res.stderr
    assert "forge rejected" in res.stderr


def test_profile_failure_is_code_2(fleet: Fleet) -> None:
    res = fleet.run(GH_STUB_USER_FAIL="1")
    assert res.returncode == 2, res.stderr
    assert fleet.merge_calls() == []


def test_unknown_repo_and_bad_args(fleet: Fleet) -> None:
    res = subprocess.run(
        ["sh", str(SCRIPT), "nope", "7"],
        env=fleet.env(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 2
    res = subprocess.run(
        ["sh", str(SCRIPT), "demo", "x7"],
        env=fleet.env(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 2


# --- brief-PR (спека need-stage §11.3 п.6) ---


def _uv_calls(fleet: Fleet) -> list[str]:
    return [ln for ln in fleet.calls() if " uv " in f" {ln}"]


def test_brief_pr_is_checked_by_head_then_merged_with_same_sha(fleet: Fleet) -> None:
    # Подложенное вызывающим окружение проверки не наследуется (ревью #573).
    res = fleet.run(
        GH_STUB_HEADREF="brief/WS-1",
        GH_STUB_BODY="",
        UV_PROJECT_ENVIRONMENT="/evil",
        UV_STUB_PIN=_brief_pin(HUMAN),
    )
    assert res.returncode == 0, res.stderr
    (uv,) = _uv_calls(fleet)
    assert f"cwd={SCRIPT.parent}" in uv
    assert "UV_PROJECT_ENVIRONMENT=/evil" not in uv
    assert "UV_PROJECT_ENVIRONMENT=" in uv and "brief-merge-check-venv" in uv
    assert (
        "uv run --frozen --exact --no-config --no-env-file python -I "
        f"{SCRIPT.parent}/governance/brief_merge_check.py "
        f"--repo andrei-shtanakov/demo --pr 7 --head {HEAD_SHA}"
    ) in uv
    assert fleet.merge_calls() and f"sha={HEAD_SHA}" in fleet.merge_calls()[0]


def test_checker_exit_codes_match_the_script_contract() -> None:
    """Ревью #574: коды проверяльщика (Python-константы) и разбор в
    human-merge.sh — один контракт, а не два набора литералов."""
    import re

    from governance import brief_merge_check as bmc

    text = SCRIPT.read_text(encoding="utf-8")
    body = text[text.index("brief_check_failed() {") :]
    body = body[: body.index("\n}\n")]
    arms = dict(re.findall(r"^\s*(\d+)\) die (\d+) ", body, re.MULTILINE))
    assert arms == {str(bmc.EXIT_REFUSED): "3", str(bmc.EXIT_RETRY): "2"}
    # «прочее» — без «повторите»: код ошибки самого проверяльщика туда и идёт
    assert str(bmc.EXIT_ERROR) not in arms


@pytest.mark.parametrize(
    ("code", "rc", "phrase"),
    [
        (11, 3, "request rejected"),
        (10, 2, "forge fact not established — retry"),
        (2, 2, "checker did not launch or did not produce a result (code 2)"),
        (1, 2, "checker did not launch or did not produce a result (code 1)"),
        (12, 2, "checker did not launch or did not produce a result (code 12)"),
        (127, 2, "checker did not launch or did not produce a result (code 127)"),
    ],
)
def test_brief_pr_refusal_stops_before_merge(
    fleet: Fleet, code: int, rc: int, phrase: str
) -> None:  # ревью #573, круг 3: исходы не сворачиваются в одну фразу
    res = fleet.run(GH_STUB_HEADREF="brief/WS-1", UV_STUB_EXIT=str(code))
    assert res.returncode == rc
    assert fleet.merge_calls() == []
    assert phrase in res.stderr
    # код `uv` никогда не выдаётся за «повторите» (ревью #573, круг 4)
    assert ("— retry" in res.stderr) == (code == 10)


def test_brief_pr_check_runs_under_human_profile(fleet: Fleet, tmp_path: Path) -> None:
    profile = tmp_path / "gh-human"
    profile.mkdir()
    res = fleet.run(
        GH_STUB_HEADREF="brief/WS-1",
        HUMAN_GH_CONFIG_DIR=str(profile),
        UV_STUB_PIN=_brief_pin(HUMAN),
    )
    assert res.returncode == 0, res.stderr
    (uv,) = _uv_calls(fleet)
    assert f"GH_CONFIG_DIR={profile} UV_PROJECT_ENVIRONMENT=" in uv


def test_candidate_and_other_prs_do_not_call_the_brief_check(
    fleet: Fleet,
) -> None:  # T50a
    assert fleet.run().returncode == 0  # candidate (умолчание стаба)
    res = fleet.run(GH_STUB_HEADREF="feature/x", GH_STUB_BODY="")
    assert res.returncode == 0, res.stderr
    assert _uv_calls(fleet) == []


def test_brief_pr_policy_moved_after_check_refuses(fleet: Fleet) -> None:  # B1
    """Пин, проверенный вместе с заявкой (UV_STUB_PIN), ≠ актуальной версии,
    прочитанной shell позже: мерж не выполняется."""
    fleet.strict()
    res = fleet.run(GH_STUB_HEADREF="brief/WS-1", GH_STUB_POLICY_SHA="b" * 40)
    assert res.returncode == 3
    assert fleet.merge_calls() == []
    assert "after brief-PR check" in res.stderr


def test_brief_pr_merger_is_authorized_by_the_checked_pin(fleet: Fleet) -> None:  # B1
    fleet.strict()
    res = fleet.run(GH_STUB_HEADREF="brief/WS-1")
    assert res.returncode == 0, res.stderr
    reads = [c for c in fleet.calls() if "api graphql" in c and "s=" in c]
    assert reads and all("s=" + "a" * 40 in c for c in reads)


def test_brief_pr_without_pin_from_checker_refuses(fleet: Fleet) -> None:
    res = fleet.run(GH_STUB_HEADREF="brief/WS-1", UV_STUB_PIN="not-a-sha")
    assert res.returncode == 2 and fleet.merge_calls() == []


def test_brief_pr_head_race_then_recheck_of_new_head(fleet: Fleet) -> None:  # T50
    pin = _brief_pin(HUMAN)
    first = fleet.run(
        GH_STUB_HEADREF="brief/WS-1", GH_STUB_MERGE_FAIL="1", UV_STUB_PIN=pin
    )
    assert first.returncode == 4  # форджа отклонила: голова сменилась после проверки
    new_head = "1" * 40
    second = fleet.run(
        GH_STUB_HEADREF="brief/WS-1", GH_STUB_HEADOID=new_head, UV_STUB_PIN=pin
    )
    assert second.returncode == 0, second.stderr
    assert f"--head {new_head}" in _uv_calls(fleet)[-1]
    assert f"sha={new_head}" in fleet.merge_calls()[-1]


def test_dangling_config_symlink_fails_closed(fleet: Fleet) -> None:
    """Висячая симлинка на месте конфига — не «файла нет»: отказ, сверка не
    пропускается молча."""
    conf = fleet.xdg / "darkfactory" / "config.toml"
    conf.unlink()
    conf.symlink_to(fleet.xdg / "nowhere.toml")
    res = fleet.run(
        HUMAN_GH_CONFIG_DIR=str(fleet.human_profile),
        REVIEW_GH_CONFIG_DIR=str(fleet.agent_profile),
    )
    assert res.returncode != 0, res.stderr
    assert "config.toml" in res.stderr, res.stderr
    assert fleet.calls() == []


# --- test: одна учётка (approver = accounts.human), репо политики не читается ---


def _one_account(fleet: Fleet, *, mode: str = "test") -> None:
    """Обе роли — одна учётка и один профиль gh."""
    write_config(
        fleet.xdg,
        mode=mode,
        human="alice",
        agent="alice",
        human_gh_config_dir=fleet.human_profile,
        agent_gh_config_dir=fleet.human_profile,
    )


def _no_policy_read(fleet: Fleet) -> bool:
    return not any("api graphql" in c for c in fleet.calls())


def test_test_mode_one_profile_merges_as_accounts_human(fleet: Fleet) -> None:
    _one_account(fleet)
    res = fleet.run(GH_STUB_LOGIN="alice")
    assert res.returncode == 0, res.stderr
    assert len(fleet.merge_calls()) == 1 and "by alice" in res.stdout
    assert _no_policy_read(fleet)


def test_test_mode_foreign_login_is_refused(fleet: Fleet) -> None:
    _one_account(fleet)
    res = fleet.run(GH_STUB_LOGIN="bob")
    assert res.returncode == 3
    assert "is not accounts.human" in res.stderr
    assert fleet.merge_calls() == [] and _no_policy_read(fleet)


def test_strict_same_profile_is_still_refused(fleet: Fleet) -> None:
    fleet.strict()
    same = str(fleet.human_profile)
    res = fleet.run(MERGE_GH_CONFIG_DIR=same, GH_STUB_LOGIN="alice")
    assert res.returncode == 2
    assert "the agent profile" in res.stderr
    assert fleet.calls() == []


@pytest.mark.parametrize("mode", ["test", "strict"])
def test_authorized_approver_env_is_refused_in_both_modes(
    fleet: Fleet, mode: str
) -> None:
    if mode == "strict":
        fleet.strict()
    else:
        _one_account(fleet)
    res = fleet.run(
        AUTHORIZED_APPROVER_ACCOUNTS="alice",
        HUMAN_GH_CONFIG_DIR=str(fleet.human_profile),
    )
    assert res.returncode == 3
    assert "AUTHORIZED_APPROVER_ACCOUNTS is set" in res.stderr
    assert fleet.merge_calls() == []


def test_test_mode_brief_pr_runs_checker_without_policy_read(fleet: Fleet) -> None:
    _one_account(fleet)
    res = fleet.run(
        GH_STUB_LOGIN="alice",
        GH_STUB_HEADREF="brief/WS-1",
        GH_STUB_BODY="",
        UV_STUB_PIN=_brief_pin("alice"),
    )
    assert res.returncode == 0, res.stderr
    assert len(_uv_calls(fleet)) == 1
    assert fleet.merge_calls() and _no_policy_read(fleet)


def test_redirected_test_config_refused_without_test_anchor(fleet: Fleet) -> None:
    """Якорь (discovery#67): без тестового шима (`DF_TEST_REAL_HOME` пуст)
    настоящий `python3 -I` видит конфиг test из перенаправленного XDG — отказ 2
    до сети и без мержа."""
    _one_account(fleet)
    res = fleet.run(GH_STUB_LOGIN="alice", DF_TEST_REAL_HOME="")
    assert res.returncode == 2, res.stderr
    assert "режим test принимается только из" in res.stderr
    assert fleet.merge_calls() == []


def _brief_pin(human: str) -> str:
    from governance import df_config

    return df_config.test_approver_version(human)


def _test_brief(fleet: Fleet, pin_of: str) -> subprocess.CompletedProcess[str]:
    write_config(
        fleet.xdg,
        mode="test",
        human="bob",
        agent="bob",
        human_gh_config_dir=fleet.human_profile,
        agent_gh_config_dir=fleet.human_profile,
    )
    return fleet.run(
        GH_STUB_LOGIN="bob",
        GH_STUB_HEADREF="brief/WS-1",
        GH_STUB_BODY="",
        UV_STUB_PIN=_brief_pin(pin_of),
    )


def test_human_merge_test_brief_pin_rechecked(fleet: Fleet) -> None:
    res = _test_brief(fleet, "alice")
    assert res.returncode == 3
    assert "approver in config changed" in res.stderr
    assert fleet.merge_calls() == []


def test_human_merge_test_brief_pin_matches_merges(fleet: Fleet) -> None:
    res = _test_brief(fleet, "bob")
    assert res.returncode == 0, res.stderr
    assert len(fleet.merge_calls()) == 1
