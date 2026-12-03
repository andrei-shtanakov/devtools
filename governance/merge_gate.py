"""Право мержа: чистая конъюнкция осей (спека §6) и деградаций (§8).

Порядок проверок = порядок причин в вердикте: сначала то, что «нельзя никому»
(refuse), затем то, что оставляет PR человеку (human), и только при полностью
зелёном наборе — agent. Функция не ходит в сеть и не читает диск.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Authority:
    """Ось 1 (ADR-ECO-011): каждый уровень может только ужесточить до human.

    Рулинг T3 (финальное ревью M-5): конструирование ``Authority`` из сырых
    строк конфига (репозиторного YAML, run-параметров) — обязанность
    вызывающей стороны (этап B); эта конструкция не валидирует значения на
    входе. Fail-closed держится в ``effective()`` ниже — allowlist, а не
    denylist: любое значение вне ``{"agent", None}`` на любой оси уже читается
    как human, включая мусор/опечатки/неизвестные строки. Так что
    недоверенный вход не обязан быть отфильтрован до конструктора — он
    fail-closed сам, только более грубо (все аномалии схлопываются в human,
    без разбора, что именно было не так).
    """

    ecosystem: str = "agent"
    repo: str | None = None
    run: str | None = None

    def effective(self) -> str:
        """Fail-closed: only exact "agent"/None pass agent."""
        if all(v in ("agent", None) for v in (self.ecosystem, self.repo, self.run)):
            return "agent"
        return "human"


@dataclass(frozen=True)
class Safety:
    """Ось 2: срез steward-политики из вендоренной копии; None = unknown."""

    agent_merge_allowed: bool | None
    actor_class: str


@dataclass(frozen=True)
class PrFacts:
    checks_rollup: str
    mergeable: str
    behind_base: bool
    unresolved_threads: bool
    diff_class: str
    touches_authority_root: bool


@dataclass(frozen=True)
class MergeVerdict:
    decision: str
    reason: str


def decide(
    authority: Authority,
    safety: Safety,
    review_exit: int | None,
    facts: PrFacts,
) -> MergeVerdict:
    """Вердикт agent | human | refuse; причина обязательна (спека §4).

    ``decide()`` ничего не знает о результате S4/candidate-среза (M-4): это не
    отступление от спеки §6 (сигнатура — ровно четыре оси), но красный
    candidate-гейт обязан быть отсечён runner'ом ДО вызова этой функции —
    `decide()` про право мержа, а не про качество бандла.
    """
    if facts.checks_rollup == "red":
        return MergeVerdict("refuse", "red rollup of required checks")

    if facts.touches_authority_root:
        return MergeVerdict(
            "human", "the diff touches authority-root paths (ADR-ECO-004 I2)"
        )
    if authority.effective() == "human":
        return MergeVerdict("human", "requested authority is tightened to human")
    if safety.agent_merge_allowed is not True:
        return MergeVerdict(
            "human",
            "safety gate: agent_merge_allowed is not set or the copy is unavailable",
        )
    if safety.actor_class != "agent":
        return MergeVerdict(
            "human", f"actor of class {safety.actor_class!r} — fail-closed"
        )
    if review_exit != 0:
        return MergeVerdict(
            "human", f"the review gave no explicit approve (exit={review_exit!r})"
        )
    if facts.diff_class != "document":
        return MergeVerdict(
            "human", f"diff of class {facts.diff_class!r} — the runner's safeguard"
        )
    if facts.checks_rollup != "green":
        return MergeVerdict(
            "human", f"rollup {facts.checks_rollup!r} does not read as green"
        )
    if facts.mergeable != "mergeable":
        return MergeVerdict("human", f"mergeable={facts.mergeable!r}")
    if facts.behind_base:
        return MergeVerdict("human", "the PR is behind base — update-branch is needed")
    if facts.unresolved_threads:
        return MergeVerdict("human", "there are unresolved review threads")
    return MergeVerdict("agent", "all axes are green: authority+safety+review+facts")
