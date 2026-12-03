"""Обёртки brief-маршрута (спека need-stage §11.3, §11.5, §11.3 п.6).

`propose` — brief-PR (бриф + заявка на одобрение) из customer-прогона в
`brief_ready`; `approve` — зеркало человеческого мержа через
`discovery approve`. Проверка brief-PR перед человеческим мержем — НЕ здесь:
её исполняет `human-merge.sh` с полномочиями человека, поэтому она в узком
защищённом `governance/brief_merge_check.py` (ревью #573). Ни у одной
обёртки нет леджера: состояние предложения — в фордже, повтор
восстанавливается его чтением.

CLI: `python -m governance.brief_tools {propose,approve} …`;
коды: 0 — результат есть; 1 — отказ; 2 — факт не установлен (повторите).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from governance import (
    approval_facts,
    approval_request,
    brief_input,
    brief_provenance,
    df_config,
    discovery_approval,
    policy_rule,
)
from governance import interview as iv
from governance import run_lock as rl
from governance import run_state as rs
from governance.approval_request import ApprovalRequest
from governance.facts import Outcome
from governance.stale_adapter import blob_sha1_bytes

LABEL = "human-merge-required"
APPROVED_REL = "brief-approval/customer-brief.md"
#: Суффикс ws_id engineer-прогона от customer-прогона.
ENGINEER_SUFFIX = "-eng"


class BriefToolError(RuntimeError):
    """Отказ обёртки; `retry` — факт форджа не установлен."""

    def __init__(self, message: str, *, retry: bool = False) -> None:
        super().__init__(message)
        self.retry = retry


def brief_branch(ws_id: str) -> str:
    """Ветка brief-PR (§11.3 п.2)."""
    return f"brief/{ws_id}"


def proposal_dir(state: rs.RunState) -> str:
    """Каталог предложения в репо цели: `<bundle_dir>/00-discovery`."""
    return f"{state.bundle_dir}/00-discovery"


def expected_request(
    state: rs.RunState, brief_text: str, policy_sha: str
) -> ApprovalRequest:
    """Заявка этого прогона с пином `policy_sha` (§11.3 п.3)."""
    repo, ref, path = policy_rule.policy_source()
    return ApprovalRequest(
        brief_self_hash=discovery_approval.self_hash(brief_text),
        policy_repo=repo,
        policy_ref=ref,
        policy_path=path,
        policy_sha=policy_sha,
        run_id=state.run_id,
        ws_id=state.ws_id,
    )


def _fact(fact, what: str):
    if fact.outcome is Outcome.UNAVAILABLE:
        raise BriefToolError(f"{what}: {fact.detail} — run again", retry=True)
    return fact


def _current_policy(ops) -> str:
    snapshot = approval_facts.policy_snapshot(ops, pinned_sha=None)
    _fact(snapshot, "signing policy")
    if snapshot.outcome is not Outcome.FOUND:
        raise BriefToolError(
            f"the signing policy is not established: {snapshot.detail}"
        )
    return snapshot.value.sha


def _ready_brief(state: rs.RunState) -> tuple[bytes, str]:
    """§11.3 п.1: `brief_ready`, blob совпадает, бриф проходит E1, `status: draft`."""
    if state.status != "brief_ready":
        raise BriefToolError(
            f"run {state.run_id} is in status {state.status}, brief_ready is "
            "required (customer --brief-only)"
        )
    path = rs.run_dir(state.run_id) / iv.BRIEF_REL
    data = path.read_bytes()
    if blob_sha1_bytes(data) != (state.interview or {}).get("brief_blob"):
        raise BriefToolError(
            "brief.md of the run ≠ brief_blob — the brief was changed after publication"
        )
    try:
        brief_input.inspect_brief(path)
    except brief_input.BriefInputError as exc:
        raise BriefToolError(f"the brief does not pass inspect_brief: {exc}") from exc
    text = data.decode("utf-8")
    if discovery_approval.verify(text) != discovery_approval.DEBT_STATUS:
        raise BriefToolError("the brief is already signed — nothing to propose")
    return data, text


def _matches(
    ops, state: rs.RunState, sha: str, files, brief_text: str, dir_: str
) -> str:
    """Найденное предложение — НАШЕ (§11.3 п.4); вернуть его исходный пин политики.

    Список файлов, байты брифа и ВСЕ поля заявки, кроме `policy.sha`,
    сравниваются с ожидаемыми; `policy.sha` — версия источника политики.
    """
    if set(files) != _expected_files(dir_) or len(files) != 2:
        raise BriefToolError(f"the proposal found changes {list(files)} — not ours")
    brief = _fact(
        ops.repo_file_fact(state.repo_slug, sha, f"{dir_}/{approval_request.BRIEF}"),
        "brief of the proposal",
    )
    req_text = _fact(
        ops.repo_file_fact(
            state.repo_slug, sha, f"{dir_}/{approval_request.FILE_NAME}"
        ),
        "request of the proposal",
    )
    if brief.outcome is not Outcome.FOUND or req_text.outcome is not Outcome.FOUND:
        raise BriefToolError(f"proposal @{sha} has no brief or no request — not ours")
    if brief.value != brief_text:
        raise BriefToolError(
            "the brief of the proposal found ≠ the brief of the run — not ours"
        )
    try:
        req = approval_request.parse(req_text.value)
    except approval_request.RequestError as exc:
        raise BriefToolError(f"request of the proposal found: {exc}") from exc
    if req != expected_request(state, brief_text, req.policy_sha):
        raise BriefToolError(
            "the request of the proposal found is not about this run — not ours"
        )
    repo, ref, path = policy_rule.policy_source()
    version = _fact(ops.policy_version_fact_at(repo, ref, path, req.policy_sha), "pin")
    if version.value is not True:
        if (repo, ref, path) == policy_rule.TEST_POLICY_SOURCE:
            raise BriefToolError(policy_rule.TEST_APPROVER_CHANGED)
        raise BriefToolError(
            f"pin of the proposal {req.policy_sha} is not a version of the policy"
        )
    return req.policy_sha


def _existing_pr(ops, state, number: int, brief_text: str, dir_: str) -> int:
    facts = _fact(ops.brief_pr_fact(state.repo_slug, number), f"PR #{number}").value
    sha = facts.merge_commit if facts.state == "MERGED" else facts.head_sha
    pin = _matches(ops, state, sha, facts.files, brief_text, dir_)
    if facts.state == "CLOSED":
        raise BriefToolError(
            f"brief-PR #{number} is closed without a merge — a new proposal: "
            "--repropose (outside E2)"
        )
    if facts.state == "MERGED":
        print(
            f"brief-PR #{number} is already merged — next step: "
            f"make brief-approve RUN={state.run_id} PR={number}"
        )
        return number
    print(f"brief-PR #{number} is open")
    if pin != _current_policy(ops):
        print(
            f"WARNING: the policy pin of the request {pin} ≠ the current "
            "version — human-merge will refuse before the merge; --repropose is "
            "needed (outside E2)"
        )
    return number


def _expected_files(dir_: str) -> set[tuple[str, str]]:
    return {
        (f"{dir_}/{approval_request.BRIEF}", "added"),
        (f"{dir_}/{approval_request.FILE_NAME}", "added"),
    }


def _require_label(ops, state: rs.RunState) -> None:
    """Метка brief-PR есть в цели — проверка ДО push (devtools#580).

    Без метки `gh pr create --label` отказывает при каждом повторе: это
    отказ с названной причиной и командой, а не «повторите».
    """
    fact = _fact(ops.label_fact(state.repo_slug, LABEL), f"label {LABEL}")
    if fact.outcome is not Outcome.FOUND:
        raise _missing_label(state)


def _missing_label(state: rs.RunState) -> BriefToolError:
    """Отказ «нет метки» с действием; поиск метки форджей регистрозависим."""
    return BriefToolError(
        f"{state.repo_slug} has no label {LABEL} — a brief-PR is not created "
        f"without it; create it (rights on the target repo): gh label create "
        f"{LABEL} -R {state.repo_slug} (if it exists in a different case — "
        "rename it: gh label edit), then "
        f"run again: make brief-propose RUN={state.run_id}"
    )


def _create(ops, state, branch: str, data: bytes, brief_text: str, dir_: str) -> int:
    default = _fact(ops.default_branch_fact(state.repo_slug), "default branch").value
    for name in (approval_request.BRIEF, approval_request.FILE_NAME):
        present = _fact(
            ops.repo_file_fact(state.repo_slug, default.sha, f"{dir_}/{name}"),
            f"{dir_}/{name} in the base",
        )
        if present.outcome is Outcome.FOUND:
            raise BriefToolError(
                f"the base already has {dir_}/{name} — a brief that is not ours"
            )
    target = Path(state.target_dir)
    if ops.is_dirty(state.target_dir):
        raise BriefToolError(f"{target} is dirty — the proposal is not created")
    request = expected_request(state, brief_text, _current_policy(ops))
    ops.fetch_branch(state.target_dir, default.name)
    ops.switch_to(state.target_dir, branch, default.sha)
    paths = [f"{dir_}/{approval_request.BRIEF}", f"{dir_}/{approval_request.FILE_NAME}"]
    (target / dir_).mkdir(parents=True, exist_ok=True)
    (target / paths[0]).write_bytes(data)
    (target / paths[1]).write_text(approval_request.render(request), encoding="utf-8")
    ops.commit_paths(
        state.target_dir,
        paths,
        f"brief: approval request for the discovery brief {state.ws_id}",
    )
    # До push (ревью части B, B3): локальный коммит над базой меняет ровно
    # два пути предложения; его SHA — то, что обязан нести будущий PR.
    _, changed = ops.changed_paths(state.target_dir, default.name)
    if sorted(changed) != sorted(paths):
        raise BriefToolError(f"the proposal commit changes {changed} — not a proposal")
    head = ops.head_sha(state.target_dir, branch)
    try:
        ops.push_branch(state.target_dir, branch)
    except RuntimeError as exc:
        raise BriefToolError(
            f"push {branch} failed ({exc}) — run again: make brief-propose "
            f"RUN={state.run_id}",
            retry=True,
        ) from exc
    return _open_pr(ops, state, branch, default, request.policy_sha, head)


def _open_pr(ops, state, branch: str, default, policy_sha: str, head: str) -> int:
    """PR на ветку, проверенную по SHA `head`; голова созданного PR обязана быть им.

    Ветка изменяема: между проверкой и созданием её могли сдвинуть. PR с
    другой головой не объявляется результатом — это отказ с номером PR.
    """
    repo = policy_rule.policy_source()[0]
    body = (
        "Approval act of the discovery brief (D5): the merge of this PR by a "
        "human account from the signing policy is the signature of the brief, "
        "not an approval of governance nodes.\n\n"
        f"policy: {repo}@{policy_sha}\n\n"
        "If the ruleset of the target requires an approving review — before "
        f"the merge: `sh review-pr.sh {state.repo} <this PR>`.\n"
        "Merge: `make human-merge ARGS='<repo> <this PR>'`; then "
        f"`make brief-approve RUN={state.run_id} PR=<this PR>`.\n"
    )
    try:
        number = ops.create_pr(
            state.target_dir,
            state.repo_slug,
            branch,
            f"brief: approval of the discovery brief {state.ws_id}",
            body,
            LABEL,
            base=default.name,
        )
    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        # Метку могли удалить после проверки до push: её УСТАНОВЛЕННОЕ
        # отсутствие — постоянный отказ (devtools#580). Непрочитанный факт
        # диагноз не подменяет — остаётся исходный отказ `gh pr create`.
        if ops.label_fact(state.repo_slug, LABEL).outcome is Outcome.ABSENT:
            raise _missing_label(state) from exc
        raise BriefToolError(
            f"PR not created ({exc}) — run again: make brief-propose "
            f"RUN={state.run_id} (the branch is already on the forge, the repeat "
            "creates only the PR)",
            retry=True,
        ) from exc
    created = _fact(ops.brief_pr_fact(state.repo_slug, number), f"PR #{number}").value
    if created.head_sha != head:
        raise BriefToolError(
            f"brief-PR #{number} was created with head {created.head_sha}, the "
            f"checked one was {head} — the branch was moved; the proposal is NOT "
            "valid, resolve manually"
        )
    print(f"brief-PR #{number} created")
    return number


def propose(run_id: str, ops) -> int:
    """§11.3: brief-PR из `brief_ready`; повтор восстанавливается по форджу."""
    with rl.run_lock(run_id):
        state = rs.load(run_id)
        rs.require_mode(state)
        data, brief_text = _ready_brief(state)
        dir_ = proposal_dir(state)
        branch = brief_branch(state.ws_id)
        found = _fact(
            ops.find_brief_pr_fact(state.repo_slug, branch), "PR of the branch"
        ).value
        if len(found) > 1:
            raise BriefToolError(f"ambiguous: {branch} has several PRs {found}")
        if found:
            return _existing_pr(ops, state, found[0], brief_text, dir_)
        _require_label(ops, state)
        head = ops.remote_branch_head_fact(state.repo_slug, branch)
        _fact(head, f"branch {branch}")
        if head.outcome is Outcome.FOUND:
            # Окно «push есть, PR нет»: и список файлов, и содержимое — по
            # ОДНОМУ неизменяемому SHA головы (ревью части B, B3).
            default = _fact(
                ops.default_branch_fact(state.repo_slug), "default branch"
            ).value
            files = _fact(
                ops.compare_files_fact(state.repo_slug, default.sha, head.value),
                "diff",
            ).value
            pin = _matches(ops, state, head.value, files, brief_text, dir_)
            return _open_pr(ops, state, branch, default, pin, head.value)
        return _create(ops, state, branch, data, brief_text, dir_)


def _policy_or_fail(ops, act: brief_provenance.Act) -> str:
    got = brief_provenance.check_policy(ops, act)
    if isinstance(got, brief_provenance.Refusal):
        raise BriefToolError(got.detail, retry=got.retry)
    return got.current


def engineer_args(state: rs.RunState, pr: int, stakeholder: str) -> list[str]:
    """argv `spec_loop.main` для engineer-прогона по подписанному брифу."""
    return [
        "--subject", state.subject, "--repo", state.repo, "--need",
        "--frame", "engineer", "--new-run",
        "--ws-id", f"{state.ws_id}{ENGINEER_SUFFIX}", "--stakeholder", stakeholder,
        "--traces-to", str(rs.run_dir(state.run_id) / APPROVED_REL),
        "--approval-pr", str(pr),
    ]  # fmt: skip


def _engineer_command(state: rs.RunState, pr: int) -> str:
    rest = " ".join(engineer_args(state, pr, "<role>")[4:])
    return f"make spec-loop SUBJECT='{state.subject}' REPO={state.repo} ARGS='{rest}'"


def approve(run_id: str, pr: int, ops) -> Path:
    """§11.5: зеркало человеческого мержа brief-PR через `discovery approve`.

    Успех требует ВСЕГО вместе: акт по форджу, политика до и после вызова
    той же версии, код 0 и перечитанный файл, честно зеркалящий мерж.
    Возвращает путь подписанного файла (вход engineer-прогона).
    """
    with rl.run_lock(run_id) as lock:
        state = rs.load(run_id)
        rs.require_mode(state)
        act = brief_provenance.read_act(ops, state.repo_slug, pr)
        if isinstance(act, brief_provenance.Refusal):
            raise BriefToolError(act.detail, retry=act.retry)
        if act.dir != proposal_dir(state):
            raise BriefToolError(
                f"PR #{pr} approves {act.dir}, not the brief of this run"
            )
        own = rs.run_dir(run_id) / iv.BRIEF_REL
        if _file_self_hash(own) != act.brief_self_hash:
            raise BriefToolError(
                f"the request of PR #{pr} is not about the brief of this run"
            )
        before = _policy_or_fail(ops, act)
        target = rs.run_dir(run_id) / APPROVED_REL
        merged = _fact(
            ops.repo_file_fact(
                state.repo_slug, act.merge_commit, f"{act.dir}/{approval_request.BRIEF}"
            ),
            "brief of the merge commit",
        )
        if merged.outcome is not Outcome.FOUND:
            raise BriefToolError(
                f"the brief is not found in the merge commit: {merged.detail}"
            )
        if target.exists():
            if _file_self_hash(target) != act.brief_self_hash:
                raise BriefToolError(
                    f"{target}: a file that is not ours is in its place"
                )
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(".customer-brief.tmp")
            tmp.write_text(merged.value, encoding="utf-8")
            os.replace(tmp, target)
        reply = ops.discovery_approve(
            str(target),
            state.repo_slug,
            pr,
            f"{act.dir}/{approval_request.BRIEF}",
            str(rs.run_dir(run_id)),
            lock_fd=lock.fd,
        )
        try:
            after = _policy_or_fail(ops, act)
        except BriefToolError as exc:
            raise BriefToolError(
                f"the outcome is not confirmed: the signature may have been "
                f"written under a policy that is not established ({exc})",
                retry=exc.retry,
            ) from exc
        if after != before:
            raise BriefToolError(
                f"the outcome is not confirmed: the policy changed during approve "
                f"({before} → {after}); the signature may have been written — "
                "run again"
            )
        _judge_approve(reply, target, act)
        print("signed; next step:")
        print("  " + _engineer_command(state, pr))
        return target


def _file_self_hash(path: Path) -> str | None:
    """self-hash брифа в файле; не бриф (нет frontmatter, не UTF-8) — None.

    None не совпадает ни с одним хэшем акта — вызывающий даёт свой названный
    отказ, а не трейсбек (ревью #573).
    """
    try:
        return discovery_approval.self_hash(path.read_text(encoding="utf-8"))
    except (discovery_approval.NotABrief, UnicodeDecodeError):
        return None


def _judge_approve(reply, target: Path, act: brief_provenance.Act) -> None:
    """Код вызова — подсказка для текста; истина — перечитанный файл (§11.5 п.5)."""
    reason = reply.envelope.get("operation", {}).get("reason", "")
    if reply.code == 1:
        raise BriefToolError(f"the outcome of approve is unknown: {reason}", retry=True)
    if reply.code == 2:
        if reason == "brief_bytes_diverged":
            raise BriefToolError(
                "approve: the bytes diverged from the merged ones — the file is rolled "
                "back to draft"
            )
        raise BriefToolError(f"approve refused ({reason}) — the file is untouched")
    if reply.code in (10, 11):
        axis = (
            "the linter rejects the brief"
            if reply.code == 10
            else "readiness=incomplete"
        )
        raise BriefToolError(
            f"approve returned {reply.code}: the signature is written, but {axis} "
            "— engineer will not accept such an upstream"
        )
    data = target.read_bytes()
    refusal = brief_provenance.check_operator_brief(act, data.decode("utf-8"))
    if refusal is not None:
        raise BriefToolError(
            f"approve returned 0, but the envelope does not mirror the merge: "
            f"{refusal.detail}"
        )
    try:
        brief_input.check_customer_upstream(target, data)
    except brief_input.BriefInputError as exc:
        raise BriefToolError(
            f"the signed brief is not fit as an upstream: {exc}"
        ) from exc


def main(argv: list[str] | None = None) -> int:
    """CLI обёрток brief-маршрута."""
    parser = argparse.ArgumentParser(prog="brief_tools")
    sub = parser.add_subparsers(dest="command", required=True)
    p_propose = sub.add_parser("propose", help="brief-PR from a customer run")
    p_propose.add_argument("--run", required=True)
    p_approve = sub.add_parser("approve", help="mirror of the brief-PR merge")
    p_approve.add_argument("--run", required=True)
    p_approve.add_argument("--pr", required=True, type=int)
    args = parser.parse_args(argv)
    from governance.ops import RealOps

    ops = RealOps()
    try:
        if args.command == "propose":
            propose(args.run, ops)
            return 0
        if args.command == "approve":
            # Сосед discovery — до записи любого файла прогона.
            df_config.workspace_dir("discovery")
            approve(args.run, args.pr, ops)
            return 0
    except rl.LockBusy as exc:
        print(f"brief-tools: {exc}", file=sys.stderr)
        return 1
    except BriefToolError as exc:
        print(f"brief-tools: {exc}", file=sys.stderr)
        return 2 if exc.retry else 1
    except df_config.ConfigError as exc:
        print(f"brief-tools: DarkFactory config: {exc}", file=sys.stderr)
        return 2
    except rs.ModeMismatchError as exc:
        print(f"brief-tools: {exc}", file=sys.stderr)
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
