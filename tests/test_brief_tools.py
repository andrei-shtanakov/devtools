"""Обёртки brief-маршрута (§11.3, §11.5, §11.3 п.6) на стенде форджа."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path

import pytest

from governance import approval_request as ar
from governance import brief_merge_check as bmc
from governance import brief_tools as bt
from governance import interview as iv
from governance import run_state as rs
from governance.brief_facts import BriefPrFacts
from governance.facts import Fact, Outcome, unavailable
from governance.stale_adapter import blob_sha1_bytes
from tests.forge_fake import (
    BASE,
    C1,
    DIR,
    DRAFT,
    HEAD,
    MERGE,
    REPO,
    FakeForge,
    P,
    consistent_world,
    request,
)

RUN_ID = "WS-1-abc123"
BRANCH = "brief/WS-1"
FILES = ((f"{DIR}/brief.md", "added"), (f"{DIR}/{ar.FILE_NAME}", "added"))


@dataclass
class ToolOps(FakeForge):
    """Стенд форджа + git-эффекты обёрток (журнал `calls`)."""

    calls: list[tuple] = field(default_factory=list)
    remote_heads: dict[str, str] = field(default_factory=dict)
    dirty: bool = False
    next_pr: int = 42
    push_error: str | None = None
    #: (код, что записать в файл или None, reason) — ответ `discovery approve`.
    approve_reply: tuple[int, str | None, str] = (0, None, "")
    approve_calls: int = 0
    after_approve: object = None

    def discovery_approve(self, brief_path, repo, pr, path, cwd, *, lock_fd=None):
        from governance import interview as _iv

        self.approve_calls += 1
        code, text, reason = self.approve_reply
        if text is not None:
            Path(brief_path).write_text(text, encoding="utf-8")
        if callable(self.after_approve):
            self.after_approve()
        envelope = {
            "lifecycle": "complete",
            "gate": "fail" if code == 10 else "pass",
            "readiness": "incomplete" if code == 11 else "ready",
            "next_action": {},
            "findings": [],
            "readiness_findings": [],
            "operation": {"status": "refused" if code == 2 else "ok", "reason": reason},
        }
        return _iv.DiscoveryReply(code, envelope, "")

    def remote_branch_head_fact(self, repo_slug: str, branch: str) -> Fact[str]:
        if "remote" in self.unavailable_facts:
            return unavailable("remote")
        sha = self.remote_heads.get(branch)
        if sha is None:
            return Fact(Outcome.ABSENT, None, "нет ветки")
        return Fact(Outcome.FOUND, sha, "ветка")

    #: Метки цели; `label_fact` — ABSENT для отсутствующей (devtools#580).
    labels: set[str] = field(default_factory=lambda: {bt.LABEL})
    #: Метку удаляют в момент `create_pr` (гонка после проверки до push).
    drop_label_on_create: bool = False

    def label_fact(self, repo_slug: str, name: str) -> Fact[bool]:
        if "label" in self.unavailable_facts:
            return unavailable("label")
        if name not in self.labels:
            return Fact(Outcome.ABSENT, None, "нет метки")
        return Fact(Outcome.FOUND, True, "метка")

    def is_dirty(self, target_dir: str) -> bool:
        return self.dirty

    def fetch_branch(self, target_dir: str, branch: str) -> bool:
        self.calls.append(("fetch_branch", branch))
        return True

    def switch_to(self, target_dir: str, branch: str, start_point: str) -> None:
        self.calls.append(("switch_to", branch, start_point))

    def commit_paths(self, target_dir, paths, message, force_paths=()) -> None:
        self.calls.append(("commit_paths", tuple(paths)))
        root = Path(target_dir)
        for path in paths:
            self.files[(HEAD, path)] = (root / path).read_text(encoding="utf-8")

    create_error: str | None = None
    #: Голова, с которой форджа откроет PR (сдвиг ветки между проверкой и PR).
    pr_head: str | None = None

    #: Пути, которые локальный коммит меняет сверх предложения (хук и т.п.).
    extra_changed: tuple[str, ...] = ()

    def changed_paths(self, target_dir: str, base_branch: str):
        committed = next(c for c in reversed(self.calls) if c[0] == "commit_paths")
        return BASE, [*committed[1], *self.extra_changed]

    def head_sha(self, target_dir: str, branch: str) -> str:
        return HEAD

    def push_branch(self, target_dir: str, branch: str) -> None:
        if self.push_error:
            raise RuntimeError(self.push_error)
        self.calls.append(("push_branch", branch))
        self.remote_heads[branch] = HEAD
        self.compare[(BASE, branch)] = FILES

    def create_pr(
        self,
        target_dir,
        repo_slug,
        branch,
        title,
        body,
        label,
        *,
        draft=False,
        base=None,
    ) -> int:
        if self.drop_label_on_create:
            self.labels.discard(label)
            raise RuntimeError(f"could not add label: '{label}' not found")
        if self.create_error:
            raise RuntimeError(self.create_error)
        self.calls.append(("create_pr", branch, label, base, body))
        head = self.pr_head or self.remote_heads.get(branch, HEAD)
        self.prs[self.next_pr] = BriefPrFacts(
            self.next_pr, "OPEN", base or "", branch, head, FILES, None, None, None
        )
        return self.next_pr


@pytest.fixture()
def runs_root(tmp_path, monkeypatch) -> Path:
    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    return tmp_path / "runs"


def _brief_ready_run(
    tmp_path: Path,
    status: str = "brief_ready",
    text: str = DRAFT,
    mode: str = "strict",
) -> None:
    target = tmp_path / "target"
    target.mkdir(exist_ok=True)
    state = rs.new_run(
        mode=mode,
        subject="s",
        repo="alpha",
        repo_slug=REPO,
        ws_id="WS-1",
        target_dir=str(target),
        bundle_dir="workstreams/WS-1/spec",
        profile="profiles/team-exp.yaml",
        run_id=RUN_ID,
        merge_authority="human",
        interview={
            **iv.InterviewSpec(
                "customer", "po", REPO, None, None, brief_only=True
            ).as_state(),
            "session_id": "s-1",
            "brief_blob": blob_sha1_bytes(text.encode()),
        },
    )
    state.status = status
    brief = rs.run_dir(RUN_ID) / iv.BRIEF_REL
    brief.parent.mkdir(parents=True, exist_ok=True)
    brief.write_text(text, encoding="utf-8")
    rs.save(state)


def _ops(monkeypatch, *, with_pr: bool = False) -> ToolOps:
    world = consistent_world(monkeypatch)
    ops = ToolOps()
    ops.files.update(world.files)
    ops.policy_versions.update(world.policy_versions)
    ops.policy_head = world.policy_head
    if with_pr:
        ops.prs.update(world.prs)
    return ops


# --- §11.3: brief-propose (Task 11) ---


def test_nothing_exists_creates_two_file_pr(
    tmp_path, runs_root, monkeypatch
) -> None:  # T47
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    assert bt.propose(RUN_ID, ops) == 42
    assert ("switch_to", BRANCH, BASE) in ops.calls  # от immutable SHA базы форджа
    commit = next(c for c in ops.calls if c[0] == "commit_paths")
    assert sorted(commit[1]) == sorted(p for p, _ in FILES)
    pr = next(c for c in ops.calls if c[0] == "create_pr")
    assert pr[1:4] == (BRANCH, "human-merge-required", "main")
    assert f"policy: andrei-shtanakov/approval-policy@{P}" in pr[4]
    written = ar.parse(ops.files[(HEAD, f"{DIR}/{ar.FILE_NAME}")])
    assert written == request()


def test_merged_pr_with_our_content_is_reported(
    tmp_path, runs_root, monkeypatch, capsys
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch, with_pr=True)
    assert bt.propose(RUN_ID, ops) == 7
    assert not any(c[0] in ("create_pr", "push_branch") for c in ops.calls)
    assert "is already merged" in capsys.readouterr().out


def test_open_pr_with_drifted_pin_keeps_pin_and_warns(
    tmp_path, runs_root, monkeypatch, capsys
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch, with_pr=True)
    ops.prs[7] = replace(
        ops.prs[7], state="OPEN", merged_by=None, merged_at=None, merge_commit=None
    )
    ops.add_policy(C1)  # актуальная версия ушла вперёд
    assert bt.propose(RUN_ID, ops) == 7
    out = capsys.readouterr().out
    assert "is open" in out and "--repropose" in out
    assert not any(c[0] == "create_pr" for c in ops.calls)


def test_open_pr_without_drift_is_reported_without_warning(  # T47
    tmp_path, runs_root, monkeypatch, capsys
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch, with_pr=True)
    ops.prs[7] = replace(
        ops.prs[7], state="OPEN", merged_by=None, merged_at=None, merge_commit=None
    )
    assert bt.propose(RUN_ID, ops) == 7
    out = capsys.readouterr().out
    assert "is open" in out and "WARNING" not in out
    assert not any(c[0] in ("create_pr", "push_branch") for c in ops.calls)


def test_closed_pr_refuses_with_repropose_hint(
    tmp_path, runs_root, monkeypatch
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch, with_pr=True)
    ops.prs[7] = replace(
        ops.prs[7], state="CLOSED", merged_by=None, merged_at=None, merge_commit=None
    )
    with pytest.raises(bt.BriefToolError, match="--repropose"):
        bt.propose(RUN_ID, ops)


def test_branch_without_pr_creates_only_pr(tmp_path, runs_root, monkeypatch) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.remote_heads[BRANCH] = HEAD
    ops.compare[(BASE, HEAD)] = FILES
    assert bt.propose(RUN_ID, ops) == 42
    assert not any(c[0] in ("commit_paths", "push_branch") for c in ops.calls)


def test_branch_without_pr_after_base_moved_is_still_ours(
    tmp_path, runs_root, monkeypatch
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.default_branch = replace(ops.default_branch, sha="f2" * 20)  # база ушла вперёд
    ops.remote_heads[BRANCH] = HEAD
    ops.compare[("f2" * 20, HEAD)] = FILES  # compare судит от merge-base
    assert bt.propose(RUN_ID, ops) == 42


def test_branch_with_foreign_files_refuses(tmp_path, runs_root, monkeypatch) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.remote_heads[BRANCH] = HEAD
    ops.compare[(BASE, HEAD)] = FILES + (("x.txt", "added"),)
    with pytest.raises(bt.BriefToolError, match="not ours"):
        bt.propose(RUN_ID, ops)


def test_foreign_file_in_base_refuses(tmp_path, runs_root, monkeypatch) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.files[(BASE, f"{DIR}/brief.md")] = "чужой бриф"
    with pytest.raises(bt.BriefToolError, match="not ours"):
        bt.propose(RUN_ID, ops)
    assert not any(c[0] == "switch_to" for c in ops.calls)


def test_two_prs_on_branch_is_ambiguous(tmp_path, runs_root, monkeypatch) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch, with_pr=True)
    ops.prs[8] = ops.prs[7]
    with pytest.raises(bt.BriefToolError, match="ambiguous"):
        bt.propose(RUN_ID, ops)


_REQ = f"{DIR}/{ar.FILE_NAME}"
_BRIEF = f"{DIR}/brief.md"


def _request_at(**changes):
    return lambda ops, sha: ops.files.__setitem__(
        (sha, _REQ), ar.render(request(**changes))
    )


def _extra_file(ops, sha) -> None:
    if 7 in ops.prs:
        ops.set_pr(files=FILES + (("x.txt", "added"),))
    else:
        ops.compare[(BASE, HEAD)] = FILES + (("x.txt", "added"),)


#: (id, порча содержимого предложения по его SHA, фраза отказа) — T48.
_FOREIGN = [
    ("run_id", _request_at(run_id="WS-1-other"), "is not about this run"),
    ("ws_id", _request_at(ws_id="WS-2"), "is not about this run"),
    ("policy_repo", _request_at(policy_repo="o/other"), "is not about this run"),
    ("policy_ref", _request_at(policy_ref="dev"), "is not about this run"),
    ("policy_path", _request_at(policy_path="x.env"), "is not about this run"),
    (
        "purpose",
        lambda ops, sha: ops.files.__setitem__(
            (sha, _REQ),
            ops.files[(sha, _REQ)].replace("discovery-brief-approval\n", "x\n", 1),
        ),
        "request of the proposal found",
    ),
    (
        "brief_bytes",
        lambda ops, sha: ops.files.__setitem__((sha, _BRIEF), DRAFT + "\n"),
        "≠ the brief of the run",
    ),
    (
        "no_request",
        lambda ops, sha: ops.files.pop((sha, _REQ)),
        "has no brief or no request",
    ),
    (
        "not_a_version",
        lambda ops, sha: ops.policy_versions.__setitem__(P, False),
        "is not a version",
    ),
    ("extra_file", _extra_file, "not ours"),
]
#: Пути восстановления §11.3 п.4: (id, SHA, где лежит предложение).
_PATHS = ["merged-pr", "open-pr", "branch-without-pr"]


def _proposal_world(monkeypatch, path: str) -> tuple[ToolOps, str]:
    if path == "branch-without-pr":
        ops = _ops(monkeypatch)
        ops.remote_heads[BRANCH] = HEAD
        ops.compare[(BASE, HEAD)] = FILES
        return ops, HEAD
    ops = _ops(monkeypatch, with_pr=True)
    if path == "open-pr":
        ops.prs[7] = replace(
            ops.prs[7], state="OPEN", merged_by=None, merged_at=None, merge_commit=None
        )
        return ops, HEAD
    return ops, MERGE


@pytest.mark.parametrize("path", _PATHS)
def test_found_proposal_with_our_content_is_ours(  # T48 двойник
    tmp_path, runs_root, monkeypatch, path
) -> None:
    _brief_ready_run(tmp_path)
    ops, _ = _proposal_world(monkeypatch, path)
    assert bt.propose(RUN_ID, ops) == (42 if path == "branch-without-pr" else 7)
    assert not any(c[0] in ("commit_paths", "push_branch") for c in ops.calls)


@pytest.mark.parametrize("path", _PATHS)
@pytest.mark.parametrize(
    ("spoil", "phrase"),
    [(f, p) for _, f, p in _FOREIGN],
    ids=[i for i, _, _ in _FOREIGN],
)
def test_found_proposal_with_foreign_content_refuses(  # T48 (каждое поле — пара)
    tmp_path, runs_root, monkeypatch, path, spoil, phrase
) -> None:
    _brief_ready_run(tmp_path)
    ops, sha = _proposal_world(monkeypatch, path)
    spoil(ops, sha)
    with pytest.raises(bt.BriefToolError, match=phrase):
        bt.propose(RUN_ID, ops)
    effects = ("create_pr", "commit_paths", "push_branch")
    assert not any(c[0] in effects for c in ops.calls)


@pytest.mark.parametrize("bad", ["not_ready", "approved", "blob"])
def test_run_preconditions(tmp_path, runs_root, monkeypatch, bad) -> None:  # T49
    if bad == "not_ready":
        _brief_ready_run(tmp_path, status="waiting_interview")
    elif bad == "approved":
        from tests.forge_fake import SIGNED

        _brief_ready_run(tmp_path, text=SIGNED)
    else:
        _brief_ready_run(tmp_path)
        (rs.run_dir(RUN_ID) / iv.BRIEF_REL).write_text(DRAFT + "\n", encoding="utf-8")
    with pytest.raises(bt.BriefToolError):
        bt.propose(RUN_ID, _ops(monkeypatch))


def test_forge_unavailable_is_retry(tmp_path, runs_root, monkeypatch) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.unavailable_facts.add("find")
    with pytest.raises(bt.BriefToolError) as exc:
        bt.propose(RUN_ID, ops)
    assert exc.value.retry


def test_dirty_target_refuses_before_git(tmp_path, runs_root, monkeypatch) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.dirty = True
    with pytest.raises(bt.BriefToolError, match="is dirty"):
        bt.propose(RUN_ID, ops)
    assert not any(c[0] == "switch_to" for c in ops.calls)


# --- ревью части B, круг 1: B3 и окна сбоев (T47/T48) ---

from tests.approval_request_cases import DEFECTS  # noqa: E402


def test_branch_moved_between_check_and_pr_is_not_success(  # B3
    tmp_path, runs_root, monkeypatch
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.remote_heads[BRANCH] = HEAD
    ops.compare[(BASE, HEAD)] = FILES
    ops.pr_head = "f0" * 20  # ветку сдвинули на тот же набор путей
    with pytest.raises(bt.BriefToolError, match="NOT valid"):
        bt.propose(RUN_ID, ops)


def test_recovery_compares_files_at_the_checked_sha(  # B3
    tmp_path, runs_root, monkeypatch
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.remote_heads[BRANCH] = HEAD
    ops.compare[(BASE, BRANCH)] = FILES  # по имени ветки — не годится
    with pytest.raises(bt.BriefToolError):  # compare по SHA HEAD не задан → retry
        bt.propose(RUN_ID, ops)
    ops.compare[(BASE, HEAD)] = FILES
    assert bt.propose(RUN_ID, ops) == 42


def test_push_failure_is_retry_and_rerun_recovers(
    tmp_path, runs_root, monkeypatch
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.push_error = "rejected: fetch first"
    with pytest.raises(bt.BriefToolError) as exc:
        bt.propose(RUN_ID, ops)
    assert exc.value.retry and not any(c[0] == "create_pr" for c in ops.calls)
    ops.push_error = None
    assert bt.propose(RUN_ID, ops) == 42


def test_create_pr_failure_then_rerun_creates_only_pr(
    tmp_path, runs_root, monkeypatch
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.create_error = "HTTP 502"
    with pytest.raises(bt.BriefToolError) as exc:
        bt.propose(RUN_ID, ops)
    assert exc.value.retry and BRANCH in ops.remote_heads
    ops.create_error = None
    ops.compare[(BASE, HEAD)] = FILES
    commits = sum(1 for c in ops.calls if c[0] == "commit_paths")
    assert bt.propose(RUN_ID, ops) == 42
    assert (
        sum(1 for c in ops.calls if c[0] == "commit_paths") == commits
    )  # без нового коммита


@pytest.mark.parametrize("field", ["policy_ref", "policy_path"])
def test_found_pr_with_foreign_policy_coordinates_refuses(  # T48 (поля ref/path)
    tmp_path, runs_root, monkeypatch, field
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch, with_pr=True)
    value = "dev" if field == "policy_ref" else "x.env"
    ops.files[(MERGE, f"{DIR}/{ar.FILE_NAME}")] = ar.render(request(**{field: value}))
    with pytest.raises(bt.BriefToolError):
        bt.propose(RUN_ID, ops)


def _real_test_world(open_pr, human: str) -> None:
    """Настоящий якорный test-конфиг; заявка на пин `human` (без подмен)."""
    import os

    from governance import df_config, policy_rule
    from tests.df_config_fixture import write_config

    write_config(Path(os.environ["XDG_CONFIG_HOME"]), human=human, mode="test")
    repo, ref, path = policy_rule.TEST_POLICY_SOURCE
    open_pr.files[(HEAD, f"{DIR}/{ar.FILE_NAME}")] = ar.render(
        request(
            policy_repo=repo,
            policy_ref=ref,
            policy_path=path,
            policy_sha=df_config.test_approver_version("alice"),
        )
    )


def test_check_merge_real_test_config_accepts(open_pr) -> None:
    from governance import df_config

    _real_test_world(open_pr, "alice")
    assert bmc.check_merge(REPO, 7, HEAD, open_pr) == df_config.test_approver_version(
        "alice"
    )


def test_check_merge_real_test_config_after_approver_change_refused(open_pr) -> None:
    import os

    from governance import policy_rule
    from tests.df_config_fixture import write_config

    _real_test_world(open_pr, "alice")
    write_config(Path(os.environ["XDG_CONFIG_HOME"]), human="bob", mode="test")
    with pytest.raises(bmc.MergeRefused) as exc:
        bmc.check_merge(REPO, 7, HEAD, open_pr)
    assert str(exc.value) == policy_rule.TEST_APPROVER_CHANGED


@pytest.mark.parametrize(("case", "mutate", "_m"), DEFECTS, ids=[d[0] for d in DEFECTS])
def test_found_pr_with_ambiguous_request_refuses(  # T21b через propose
    tmp_path, runs_root, monkeypatch, case, mutate, _m
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch, with_pr=True)
    ops.files[(MERGE, f"{DIR}/{ar.FILE_NAME}")] = mutate(ar.render(request()))
    with pytest.raises(bt.BriefToolError):
        bt.propose(RUN_ID, ops)


def test_local_commit_with_extra_path_refuses_before_push(  # B3 (до push)
    tmp_path, runs_root, monkeypatch
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.extra_changed = (".pre-commit-generated",)
    with pytest.raises(bt.BriefToolError, match="not a proposal"):
        bt.propose(RUN_ID, ops)
    assert not any(c[0] == "push_branch" for c in ops.calls)


# --- §11.5: brief-approve (Task 12) ---

from governance import spec_loop  # noqa: E402
from tests.forge_fake import SIGNED  # noqa: E402


@pytest.fixture()
def approve_env(tmp_path, runs_root, monkeypatch):
    _brief_ready_run(tmp_path)
    return _ops(monkeypatch, with_pr=True)


def _signed_path() -> Path:
    return rs.run_dir(RUN_ID) / bt.APPROVED_REL


def test_approve_success_prints_engineer_command(approve_env, capsys) -> None:  # T44
    approve_env.approve_reply = (0, SIGNED, "")
    path = bt.approve(RUN_ID, 7, approve_env)
    assert path == _signed_path() and path.read_text(encoding="utf-8") == SIGNED
    out = capsys.readouterr().out
    assert "--frame engineer" in out and "--approval-pr 7" in out and "--new-run" in out


def test_engineer_command_built_from_args(approve_env) -> None:
    state = rs.load(RUN_ID)
    path = _signed_path()
    args = bt.engineer_args(state, 7, "po")
    assert args == [
        "--subject", "s", "--repo", "alpha", "--need", "--frame", "engineer",
        "--new-run", "--ws-id", "WS-1-eng", "--stakeholder", "po",
        "--traces-to", str(path), "--approval-pr", "7",
    ]  # fmt: skip
    assert bt._engineer_command(state, 7) == (
        "make spec-loop SUBJECT='s' REPO=alpha ARGS='--need --frame engineer "
        "--new-run --ws-id WS-1-eng --stakeholder <role> --traces-to "
        f"{path} --approval-pr 7'"
    )


@pytest.mark.parametrize(
    ("reply", "phrase"),
    [
        ((1, None, "boom"), "is unknown"),
        ((2, DRAFT, "brief_bytes_diverged"), "draft"),
        ((2, None, "approver_not_authorized"), "is untouched"),
        ((10, SIGNED, ""), "the signature is written"),
        ((11, SIGNED, ""), "the signature is written"),
        ((0, None, ""), "does not mirror the merge"),
        (
            (0, SIGNED.replace("approver: andrei-shtanakov", "approver: someone"), ""),
            "does not mirror the merge",
        ),
    ],
    ids=[
        "code1",
        "diverged",
        "refused",
        "code10",
        "code11",
        "code0-unsigned",
        "code0-foreign-envelope",
    ],
)
def test_approve_failures_print_no_engineer_command(  # T45
    approve_env, capsys, reply, phrase
) -> None:
    approve_env.approve_reply = reply
    with pytest.raises(bt.BriefToolError, match=phrase):
        bt.approve(RUN_ID, 7, approve_env)
    assert "--frame engineer" not in capsys.readouterr().out


def test_policy_moved_during_approve(approve_env) -> None:  # T46
    approve_env.approve_reply = (0, SIGNED, "")
    approve_env.after_approve = lambda: approve_env.add_policy(C1)
    with pytest.raises(bt.BriefToolError, match="is not confirmed"):
        bt.approve(RUN_ID, 7, approve_env)


def test_policy_unavailable_after_approve(approve_env) -> None:  # T46
    approve_env.approve_reply = (0, SIGNED, "")
    approve_env.after_approve = lambda: approve_env.unavailable_facts.add("policy")
    with pytest.raises(bt.BriefToolError, match="is not confirmed"):
        bt.approve(RUN_ID, 7, approve_env)


def test_drift_before_first_approve_then_reconfirm(approve_env, capsys) -> None:  # T44a
    approve_env.add_policy(C1)
    with pytest.raises(bt.BriefToolError, match="policy-reconfirm:"):
        bt.approve(RUN_ID, 7, approve_env)
    assert approve_env.approve_calls == 0
    approve_env.reconfirm(C1)
    approve_env.approve_reply = (0, SIGNED, "")
    assert bt.approve(RUN_ID, 7, approve_env) == _signed_path()


def test_drift_after_approve_blocks_engineer_until_reconfirm(  # T44b
    approve_env, tmp_path
) -> None:
    approve_env.approve_reply = (0, SIGNED, "")
    path = bt.approve(RUN_ID, 7, approve_env)
    approve_env.add_policy(C1)
    with pytest.raises(spec_loop.SpecLoopError, match="upstream_policy_drift"):
        spec_loop.engineer_preflight(str(path), 7, REPO, approve_env)
    approve_env.reconfirm(C1)
    assert (
        spec_loop.engineer_preflight(str(path), 7, REPO, approve_env).approval_pr == 7
    )


def test_repeat_after_success_is_idempotent(approve_env) -> None:
    approve_env.approve_reply = (0, SIGNED, "")
    bt.approve(RUN_ID, 7, approve_env)
    before = _signed_path().read_bytes()
    assert bt.approve(RUN_ID, 7, approve_env) == _signed_path()
    assert _signed_path().read_bytes() == before


@pytest.mark.parametrize("command", ["propose", "approve"])
def test_busy_run_exits_1_before_reading_state(  # T37 (brief-propose/brief-approve)
    tmp_path, runs_root, monkeypatch, command
) -> None:
    from governance import run_lock

    _brief_ready_run(tmp_path)
    before = {p: p.read_bytes() for p in rs.run_dir(RUN_ID).rglob("*") if p.is_file()}

    def no_load(run_id):
        raise AssertionError("run.json прочитан при занятой блокировке")

    monkeypatch.setattr(rs, "load", no_load)
    # Соседа discovery в тесте нет; предмет теста — блокировка, не раскладка.
    monkeypatch.setattr(bt.df_config, "workspace_dir", lambda name: tmp_path)
    argv = [command, "--run", RUN_ID] + (["--pr", "7"] if command == "approve" else [])
    with run_lock.run_lock(RUN_ID):
        assert bt.main(argv) == 1
    after = {p: p.read_bytes() for p in rs.run_dir(RUN_ID).rglob("*") if p.is_file()}
    assert after == before


def test_foreign_file_in_place_refuses(approve_env) -> None:
    _signed_path().parent.mkdir(parents=True, exist_ok=True)
    _signed_path().write_text(DRAFT + "\nчужое\n", encoding="utf-8")
    with pytest.raises(bt.BriefToolError, match="not ours"):
        bt.approve(RUN_ID, 7, approve_env)
    assert approve_env.approve_calls == 0


@pytest.mark.parametrize(
    "junk",
    [b"", b"\xff\xfe not utf-8", b"no frontmatter at all\n"],
    ids=["empty", "bytes", "text"],
)
def test_non_brief_file_in_place_is_named_refusal(approve_env, junk) -> None:
    """Ревью #573: не бриф на месте подписанного файла — названный отказ, не трейсбек."""
    target = rs.run_dir(RUN_ID) / bt.APPROVED_REL
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(junk)
    with pytest.raises(bt.BriefToolError, match="a file that is not ours"):
        bt.approve(RUN_ID, 7, approve_env)
    assert approve_env.approve_calls == 0


def test_run_brief_not_a_brief_is_named_refusal(approve_env) -> None:
    (rs.run_dir(RUN_ID) / iv.BRIEF_REL).write_bytes(b"not a brief\n")
    with pytest.raises(bt.BriefToolError, match="is not about the brief"):
        bt.approve(RUN_ID, 7, approve_env)


def test_pr_of_another_run_refuses(approve_env) -> None:
    approve_env.set_pr(
        files=(
            ("workstreams/WS-9/spec/00-discovery/brief.md", "added"),
            (f"workstreams/WS-9/spec/00-discovery/{ar.FILE_NAME}", "added"),
        )
    )
    for name in ("brief.md", ar.FILE_NAME):
        approve_env.files[(MERGE, f"workstreams/WS-9/spec/00-discovery/{name}")] = (
            approve_env.files[(MERGE, f"{DIR}/{name}")]
        )
    with pytest.raises(bt.BriefToolError, match="not the brief of this run"):
        bt.approve(RUN_ID, 7, approve_env)


@pytest.mark.parametrize(("case", "mutate", "_m"), DEFECTS, ids=[d[0] for d in DEFECTS])
def test_browser_merged_ambiguous_request_refuses(
    approve_env, case, mutate, _m
) -> None:  # T21a/b
    key = (MERGE, f"{DIR}/{ar.FILE_NAME}")
    approve_env.files[key] = mutate(ar.render(request()))
    with pytest.raises(bt.BriefToolError):
        bt.approve(RUN_ID, 7, approve_env)
    assert approve_env.approve_calls == 0


def test_policy_switch_to_reconfirmed_version_during_approve(
    approve_env,
) -> None:  # T46
    """Во время вызова появились новая версия C1 И подтверждение к ней: проверка
    «до» (P) и «после» (C1) обе проходят, но версии разные — подпись могла быть
    записана под любой из них. Ловит только сравнение «до/после»."""
    approve_env.approve_reply = (0, SIGNED, "")

    def switch() -> None:
        approve_env.add_policy(C1)
        approve_env.reconfirm(C1)

    approve_env.after_approve = switch
    with pytest.raises(bt.BriefToolError, match="changed during approve"):
        bt.approve(RUN_ID, 7, approve_env)


@pytest.mark.parametrize(
    ("reason", "writes", "phrase"),
    [
        ("pr_not_merged", None, "is untouched"),
        ("approver_not_authorized", None, "is untouched"),
        ("brief_not_in_pr", None, "is untouched"),
        ("brief_bytes_diverged", DRAFT, "draft"),
    ],
)
def test_approve_each_refusal_reason(
    approve_env, capsys, reason, writes, phrase
) -> None:  # T45
    approve_env.approve_reply = (2, writes, reason)
    with pytest.raises(bt.BriefToolError, match=phrase):
        bt.approve(RUN_ID, 7, approve_env)
    assert "--frame engineer" not in capsys.readouterr().out


# --- §11.3 п.6: check-merge перед человеческим мержем (Task 13) ---


@pytest.fixture()
def open_pr(monkeypatch) -> ToolOps:
    ops = _ops(monkeypatch, with_pr=True)
    ops.prs[7] = replace(
        ops.prs[7], state="OPEN", merged_by=None, merged_at=None, merge_commit=None
    )
    return ops


def test_check_merge_accepts_consistent_head(open_pr) -> None:  # T50
    assert bmc.check_merge(REPO, 7, HEAD, open_pr) == P


@pytest.mark.parametrize(
    "spoil",
    [
        "no-request",
        "one-file",
        "modified",
        "two-dirs",
        "coords",
        "coords-ref",
        "coords-path",
        "extra-file",
        "self-hash",
        "pin-drift",
        "not-open",
        "not-brief-branch",
        "wrong-base",
    ],
)
def test_check_merge_refusals(open_pr, spoil) -> None:  # T50 (каждый — пара с accepts)
    req_key, brief_key = (HEAD, f"{DIR}/{ar.FILE_NAME}"), (HEAD, f"{DIR}/brief.md")
    if spoil == "no-request":
        del open_pr.files[req_key]
    elif spoil == "one-file":
        open_pr.set_pr(files=(FILES[0],))
    elif spoil == "modified":
        open_pr.set_pr(files=((FILES[0][0], "modified"), FILES[1]))
    elif spoil == "two-dirs":
        open_pr.set_pr(files=(("a/00-discovery/brief.md", "added"), FILES[1]))
    elif spoil == "coords":
        open_pr.files[req_key] = ar.render(request(policy_repo="o/other"))
    elif spoil == "coords-ref":
        open_pr.files[req_key] = ar.render(request(policy_ref="dev"))
    elif spoil == "coords-path":
        open_pr.files[req_key] = ar.render(request(policy_path="x.env"))
    elif spoil == "extra-file":
        open_pr.set_pr(files=FILES + (("x.txt", "added"),))
    elif spoil == "self-hash":
        open_pr.files[brief_key] = DRAFT + "\nправка\n"
    elif spoil == "pin-drift":
        open_pr.add_policy(C1)
    elif spoil == "not-open":
        open_pr.set_pr(state="CLOSED")
    elif spoil == "not-brief-branch":
        open_pr.set_pr(head_ref="feature/x")
    elif spoil == "wrong-base":
        open_pr.set_pr(base_ref="side")
    with pytest.raises(bmc.MergeRefused):
        bmc.check_merge(REPO, 7, HEAD, open_pr)


def test_check_merge_stale_pin_in_test_mode_names_approver_change(
    open_pr, monkeypatch
) -> None:
    """test: устаревший пин — именованный отказ `TEST_APPROVER_CHANGED`
    (тот же текст, что у brief_provenance), не общая формулировка."""
    from governance import policy_rule

    repo, ref, path = policy_rule.TEST_POLICY_SOURCE
    monkeypatch.setattr(bmc.policy_rule, "policy_source", lambda: (repo, ref, path))
    open_pr.files[(HEAD, f"{DIR}/{ar.FILE_NAME}")] = ar.render(
        request(policy_repo=repo, policy_ref=ref, policy_path=path)
    )
    monkeypatch.setattr(
        open_pr,
        "policy_version_fact",
        lambda *_: Fact(Outcome.FOUND, C1, "test"),
    )
    with pytest.raises(bmc.MergeRefused) as exc:
        bmc.check_merge(REPO, 7, HEAD, open_pr)
    assert str(exc.value) == policy_rule.TEST_APPROVER_CHANGED


@pytest.mark.parametrize(("case", "mutate", "_m"), DEFECTS, ids=[d[0] for d in DEFECTS])
def test_check_merge_ambiguous_request(open_pr, case, mutate, _m) -> None:  # T21b
    open_pr.files[(HEAD, f"{DIR}/{ar.FILE_NAME}")] = mutate(ar.render(request()))
    with pytest.raises(bmc.MergeRefused):
        bmc.check_merge(REPO, 7, HEAD, open_pr)


def test_check_merge_head_changed_is_retry(open_pr) -> None:  # T50
    with pytest.raises(bmc.CheckError) as exc:
        bmc.check_merge(REPO, 7, "9" * 40, open_pr)
    assert exc.value.retry and not isinstance(exc.value, bmc.MergeRefused)


@pytest.mark.parametrize("fact", ["pr", "file", "policy", "default"])
def test_check_merge_unavailable_is_retry(open_pr, fact) -> None:  # T50
    open_pr.unavailable_facts.add(fact)
    with pytest.raises(bmc.CheckError) as exc:
        bmc.check_merge(REPO, 7, HEAD, open_pr)
    assert exc.value.retry


def test_check_merge_ignores_body_and_labels(open_pr) -> None:  # T50, T23
    # Контракт факта brief-PR не несёт ни тела, ни меток: доказательство —
    # только содержимое головы; «правильное» тело неверную заявку не спасает.
    open_pr.files[(HEAD, f"{DIR}/{ar.FILE_NAME}")] = ar.render(request(ws_id="WS-2"))
    assert "body" not in BriefPrFacts.__dataclass_fields__
    assert bmc.check_merge(REPO, 7, HEAD, open_pr) == P  # ws_id не связывает с прогоном


@pytest.mark.parametrize(
    ("exc", "code"), [("ok", 0), ("MergeRefused", 11), ("retry", 10), ("other", 12)]
)
def test_check_merge_cli_exit_codes(monkeypatch, capsys, exc, code) -> None:
    def fake(repo, pr, head, facts):
        if exc == "MergeRefused":
            raise bmc.MergeRefused("нет")
        if exc == "retry":
            raise bmc.CheckError("сеть", retry=True)
        if exc == "other":
            raise bmc.CheckError("прочее")
        return P

    monkeypatch.setattr(bmc, "check_merge", fake)
    assert bmc.main(["--repo", REPO, "--pr", "7", "--head", HEAD]) == code
    out = capsys.readouterr().out
    assert out == (f"{P}\n" if code == 0 else "")  # stdout — только пин (B1)


# --- devtools#580: метка цели проверяется до push ---

_EFFECTS = ("switch_to", "commit_paths", "push_branch", "create_pr")


def test_missing_label_refuses_before_any_effect(
    tmp_path, runs_root, monkeypatch
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.labels.clear()
    with pytest.raises(bt.BriefToolError) as exc:
        bt.propose(RUN_ID, ops)
    assert not exc.value.retry
    assert f"gh label create {bt.LABEL} -R {REPO}" in str(exc.value)
    assert not any(c[0] in _EFFECTS for c in ops.calls)
    assert BRANCH not in ops.remote_heads


def test_unreadable_label_is_retry_without_effects(
    tmp_path, runs_root, monkeypatch
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.unavailable_facts.add("label")
    with pytest.raises(bt.BriefToolError) as exc:
        bt.propose(RUN_ID, ops)
    assert exc.value.retry
    assert not any(c[0] in _EFFECTS for c in ops.calls)


def test_missing_label_on_recovery_refuses_without_pr(
    tmp_path, runs_root, monkeypatch
) -> None:
    """Окно «push есть, PR нет» (так было в приёмке E2): тот же отказ."""
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.remote_heads[BRANCH] = HEAD
    ops.compare[(BASE, HEAD)] = FILES
    ops.labels.clear()
    with pytest.raises(bt.BriefToolError) as exc:
        bt.propose(RUN_ID, ops)
    assert not exc.value.retry and "gh label create" in str(exc.value)
    assert not any(c[0] == "create_pr" for c in ops.calls)


def test_label_removed_before_create_pr_is_named_refusal(
    tmp_path, runs_root, monkeypatch
) -> None:
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.drop_label_on_create = True
    with pytest.raises(bt.BriefToolError) as exc:
        bt.propose(RUN_ID, ops)
    assert not exc.value.retry and "gh label create" in str(exc.value)
    assert BRANCH in ops.remote_heads  # ветка на форджe — повтор создаст PR


def test_unreadable_label_after_create_failure_keeps_original_diagnosis(
    tmp_path, runs_root, monkeypatch
) -> None:
    """Ревью #582: сбой форджа роняет и `gh pr create`, и чтение метки —
    отказ остаётся исходным «PR не создан … ветка уже на форджe»."""
    _brief_ready_run(tmp_path)
    ops = _ops(monkeypatch)
    ops.create_error = "HTTP 502"
    real_push = ops.push_branch

    def push_then_forge_down(target_dir: str, branch: str) -> None:
        real_push(target_dir, branch)
        ops.unavailable_facts.add("label")

    ops.push_branch = push_then_forge_down  # type: ignore[method-assign]
    with pytest.raises(bt.BriefToolError) as exc:
        bt.propose(RUN_ID, ops)
    assert exc.value.retry
    assert "PR not created (HTTP 502)" in str(exc.value)
    assert "the branch is already on the forge" in str(exc.value)


# --- Режим конфига ≠ режиму прогона (plan 3a, Task 2) ---------------------


def _mismatch_world(tmp_path, runs_root, monkeypatch) -> tuple[ToolOps, bytes]:
    _brief_ready_run(tmp_path)
    state = rs.load(RUN_ID)
    state.mode = "test"  # конфиг (conftest) — strict
    rs.save(state)
    ops = _ops(monkeypatch, with_pr=True)
    return ops, (rs.run_dir(RUN_ID) / "run.json").read_bytes()


@pytest.mark.parametrize("command", ["propose", "approve"])
def test_brief_tools_refuse_mode_mismatch(
    tmp_path, runs_root, monkeypatch, command
) -> None:
    ops, before = _mismatch_world(tmp_path, runs_root, monkeypatch)

    with pytest.raises(rs.ModeMismatchError, match="режим конфига strict ≠"):
        if command == "propose":
            bt.propose(RUN_ID, ops)
        else:
            bt.approve(RUN_ID, 1, ops)

    assert (rs.run_dir(RUN_ID) / "run.json").read_bytes() == before
    assert not _signed_path().exists()
    assert ops.calls == []


def test_brief_tools_main_maps_mode_mismatch_to_2(
    tmp_path, runs_root, monkeypatch, capsys
) -> None:
    ops, _ = _mismatch_world(tmp_path, runs_root, monkeypatch)
    monkeypatch.setattr("governance.ops.RealOps", lambda: ops)

    assert bt.main(["propose", "--run", RUN_ID]) == 2
    assert "режим конфига strict ≠ режиму прогона test" in capsys.readouterr().err


# --- синтетическая политика test (план 3a, Task 3) ---

from governance import brief_provenance as bp  # noqa: E402
from governance import policy_rule  # noqa: E402
from tests.df_config_fixture import write_config  # noqa: E402
from tests.forge_fake import MERGED_AT  # noqa: E402

_ALICE_SIGNED = SIGNED.replace("approver: andrei-shtanakov", "approver: alice")


def _test_mode(monkeypatch, tmp_path: Path, human: str) -> None:
    env = write_config(tmp_path / "xdg", human=human, agent="alice")
    monkeypatch.setenv("XDG_CONFIG_HOME", env["XDG_CONFIG_HOME"])


@pytest.fixture()
def test_mode_proposed(tmp_path, runs_root, monkeypatch) -> ToolOps:
    """test, `human = agent = alice`: `propose` создал brief-PR #42."""
    _test_mode(monkeypatch, tmp_path, "alice")
    _brief_ready_run(tmp_path, mode="test")
    ops = _ops(monkeypatch)
    assert bt.propose(RUN_ID, ops) == 42
    return ops


def _merge(ops: ToolOps, by: str) -> None:
    ops.prs[42] = replace(
        ops.prs[42],
        state="MERGED",
        merged_by=by,
        merged_at=MERGED_AT,
        merge_commit=HEAD,
    )


def test_test_mode_propose_pins_synthetic_policy(test_mode_proposed) -> None:
    policy = policy_rule.test_policy()
    assert policy is not None
    written = ar.parse(test_mode_proposed.files[(HEAD, f"{DIR}/{ar.FILE_NAME}")])
    coords = (written.policy_repo, written.policy_ref, written.policy_path)
    assert coords == policy_rule.TEST_POLICY_SOURCE
    assert written.policy_sha == policy.sha


def test_test_mode_merge_by_human_approves(test_mode_proposed) -> None:
    ops = test_mode_proposed
    _merge(ops, "alice")
    act = bp.read_act(ops, REPO, 42)
    assert isinstance(act, bp.Act), act
    assert isinstance(bp.check_policy(ops, act), bp.PolicyOk)
    ops.approve_reply = (0, _ALICE_SIGNED, "")
    assert bt.approve(RUN_ID, 42, ops) == _signed_path()


def test_test_mode_merge_by_other_refuses(test_mode_proposed) -> None:
    ops = test_mode_proposed
    _merge(ops, "bob")
    act = bp.read_act(ops, REPO, 42)
    assert isinstance(act, bp.Refusal)
    assert act.reason == "merger_not_in_act_policy"
    with pytest.raises(bt.BriefToolError, match="bob"):
        bt.approve(RUN_ID, 42, ops)
    assert ops.approve_calls == 0


def test_test_mode_approver_changed_after_propose(
    test_mode_proposed, tmp_path, monkeypatch
) -> None:
    """Review Focus 4: сменили `accounts.human` после propose — названный отказ."""
    ops = test_mode_proposed
    _test_mode(monkeypatch, tmp_path, "carol")
    _merge(ops, "alice")
    act = bp.read_act(ops, REPO, 42)
    assert isinstance(act, bp.Refusal)
    assert act.reason == "test_approver_changed" and not act.retry
    assert act.detail == policy_rule.TEST_APPROVER_CHANGED
    assert policy_rule.TEST_APPROVER_CHANGED == (
        "утверждающий в конфиге сменился после предложения брифа — сделайте "
        "новое предложение (brief-propose), при необходимости новый прогон"
    )
    with pytest.raises(bt.BriefToolError) as exc:
        bt.approve(RUN_ID, 42, ops)
    assert str(exc.value) == policy_rule.TEST_APPROVER_CHANGED
    assert ops.approve_calls == 0


def test_test_mode_approver_changed_pin_check(
    test_mode_proposed, tmp_path, monkeypatch
) -> None:
    """Проверка пина найденного предложения — тот же названный отказ."""
    ops = test_mode_proposed
    _test_mode(monkeypatch, tmp_path, "carol")
    with pytest.raises(bt.BriefToolError) as exc:
        bt.propose(RUN_ID, ops)
    assert str(exc.value) == policy_rule.TEST_APPROVER_CHANGED
