"""Тесты task_bridge: behaviour-spec → draft tasks.md-спека PR-ом.

Шаг 3 плана развития варианта 1 (решение владельца 2026-08-31): замкнуть
цикл «предмет → спецификация → исполнители». Мост читает вмерженный
behaviour-spec бандла и генерирует managed-спеку `spec/<ws-id>-tasks.md`
(status: draft — не исполняется до человеческого approve, инвариант №4).
"""

from __future__ import annotations

import dataclasses
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from governance import bundle_dag, decomposition_guard, node_approval, task_bridge
from governance.facts import Fact, Outcome, unavailable
from governance.frontmatter import join_frontmatter, split_frontmatter
from governance.ops import RealOps
from governance.stale_adapter import blob_sha1

#: Подпись одобрения в фикстурах: фиксированная, потому что её предмет —
#: НЕ провенанс, а лишь непустота (условие (2) предиката §I12).
APPROVED_BY = "andrei-shtanakov"
APPROVED_AT = "2026-09-10T08:00:00Z"


def _approve_bundle(target: Path, legacy_bundle: int | None = None) -> None:
    """Привести бандл фикстуры в ПОСТ-состояние одобрения (§I12).

    Доставка одобренность только проверяет, значит её тестам нужен базис,
    уже прошедший конвейер одобрения: узлы `approved`, подпись непуста,
    пины сходятся с фактическими блобами upstream, `approved_content_hash`
    — с собственными байтами.

    Состояние СЧИТАЕТСЯ, а не выписывается руками: пины и self-hash
    зависят от текста, и захардкоженные разъехались бы с ним при первой же
    правке фикстуры. Настоящий путь — `--approve-node`, PR, человеческий
    мерж — проверяется там, где он и есть предмет
    (`tests/test_governance_approve_node.py`); здесь нужен его РЕЗУЛЬТАТ.

    Обход топологический: пин узла считается по ОКОНЧАТЕЛЬНЫМ байтам
    upstream, то есть после того, как конверт записан ему.
    """
    base = target / "workstreams/WS-alpha-7/spec"
    blobs: dict[str, str] = {}
    for fname, upstreams in task_bridge._dag_for(legacy_bundle):
        path = base / fname
        text = path.read_text(encoding="utf-8")
        meta, body = split_frontmatter(text)
        meta["status"] = "approved"
        meta["approved_by"] = APPROVED_BY
        meta["approved_at"] = APPROVED_AT
        if upstreams:
            meta["upstream_hashes"] = {u: blobs[u] for u in upstreams}
        meta[node_approval.SELF_HASH_KEY] = node_approval.self_hash(text)
        path.write_text(join_frontmatter(meta, body), encoding="utf-8")
        blobs[task_bridge._node_id(fname)] = blob_sha1(path.read_text(encoding="utf-8"))


BEHAVIOUR_MD = """\
---
spec_stage: behaviour-spec
status: draft
owner_role: product
traces_to: [requirements]
---
# Behaviour

## Общие допущения

- фон, не сценарий

#### BEH-01: Просмотр списка
`traces: [FR-01, NFR-02]`
- **checked_by**: `status: planned` `kind: integration` `owner: qa` \
`target: tests/test_x.py`

**Дано** список; **Когда** открытие; **Тогда** видно.

#### BEH-02: Пустое состояние
`traces: [FR-02]`
- **checked_by**: `status: planned` `kind: e2e` `owner: qa` \
`target: tests/test_y.py`

Текст сценария.
"""


CHARTER_MD = """\
---
spec_stage: charter
status: draft
version: 1
owner_role: product
---
# Charter

Текст charter.
"""

REQUIREMENTS_MD = """\
---
spec_stage: requirements
status: draft
version: 1
owner_role: product
traces_to: [charter]
upstream_hashes:
  charter: ab00000000000000000000000000000000000000
---
# Requirements

Текст requirements.
"""

DESIGN_MD = """\
---
spec_stage: design
status: draft
version: 1
owner_role: architects
traces_to: [requirements, behaviour-spec]
upstream_hashes:
  requirements: cd00000000000000000000000000000000000000
  behaviour-spec: ef00000000000000000000000000000000000000
---
# Design

Текст design.

#### Q-01 · owner_role: architects · resolution: resolved
Выбран REST — синхронный вызов проще для MVP.

| Вариант | Задержка |
| --- | --- |
| REST | низкая |
| GraphQL | средняя |

- ограничение: без batching на старте

#### Q-03 · owner_role: architects · resolution: deferred
reason: Нужны замеры нагрузки перед выбором шардирования.
"""

# Валидный 25-acceptance.md (Task 7 плана acceptance-node): два верных
# пина upstream (requirements, behaviour-spec), один AC-01 с traces на
# FR-01 (Must-требований в REQUIREMENTS_MD нет вовсе — трасса берёт
# существующий id из behaviour-spec, а не выдуманный), все 4 обязательные
# секции DSL (`governance/ops.py::_AUTHOR_DSL["acceptance"]`). Без этого
# файла ВСЕ full-DAG тесты deliver/stamp/approve падают на
# `_check_bundle_composition` — узел acceptance вошёл в `_BUNDLE_DAG`.
ACCEPTANCE_MD = """\
---
spec_stage: acceptance
status: draft
owner_role: qa
traces_to: [requirements, behaviour-spec]
upstream_hashes:
  requirements: cd00000000000000000000000000000000000000
  behaviour-spec: ef00000000000000000000000000000000000000
---
## Критерии приёмки

Must-требований во входном наборе нет

#### AC-01: Список виден · verification: manual
traces: [FR-01]
Наблюдаемый признак: человек видит список.

## Инварианты покрытия

Must-требования покрыты хотя бы одним AC.

## Порог приёмки

AC-01 обязателен к выполнению.

## Вне объёма

Ничего не исключено.
"""

DECOMPOSITION_MD = """\
---
spec_stage: decomposition
status: draft
version: 1
owner_role: tech-lead
traces_to: [design, acceptance]
upstream_hashes:
  design: 1200000000000000000000000000000000000000
  acceptance: 3400000000000000000000000000000000000000
---
## Задачи

#### DT-01: Реализация · type: implement · owner: dev
scenarios: [BEH-01, BEH-02]
depends_on: []
parallel_group: solo

Проза предмета.

## Инварианты графа

Соблюдены.

## Порядок и параллельность

DT-01 — единственная задача, зависимостей нет.

## Вне объёма

Ничего не исключено.
"""

# Вариант ДО раскатки acceptance-узла (Task 7 плана acceptance-node,
# `--legacy-bundle=5`): decomposition этой эры пинует только design —
# acceptance ещё не существовал.
DECOMPOSITION_MD_LEGACY5 = """\
---
spec_stage: decomposition
status: draft
version: 1
owner_role: tech-lead
traces_to: [design]
upstream_hashes:
  design: 1200000000000000000000000000000000000000
---
## Задачи

#### DT-01: Реализация · type: implement · owner: dev
scenarios: [BEH-01, BEH-02]
depends_on: []
parallel_group: solo

Проза предмета.

## Инварианты графа

Соблюдены.

## Порядок и параллельность

DT-01 — единственная задача, зависимостей нет.

## Вне объёма

Ничего не исключено.
"""


def test_parse_behaviour_extracts_scenarios() -> None:
    scenarios = task_bridge.parse_behaviour(BEHAVIOUR_MD)
    assert [s.beh_id for s in scenarios] == ["BEH-01", "BEH-02"]
    assert scenarios[0].title == "Просмотр списка"
    assert scenarios[0].traces == ("FR-01", "NFR-02")
    assert scenarios[0].checked_kind == "integration"
    assert scenarios[0].checked_target == "tests/test_x.py"


def test_parse_behaviour_empty_is_error() -> None:
    with pytest.raises(ValueError, match="BEH"):
        task_bridge.parse_behaviour("# ничего похожего на DSL\n")


def test_render_tasks_structure() -> None:
    scenarios = task_bridge.parse_behaviour(BEHAVIOUR_MD)
    text = task_bridge.render_tasks(
        ws_id="WS-alpha-7",
        subject="Наблюдаемость (alpha#7)",
        bundle_path="workstreams/WS-alpha-7/spec/15-behaviour-spec.md",
        scenarios=scenarios,
        generated_at="2026-08-31T12:00:00",
        design_blob="ab" * 20,
    )
    assert text.startswith("---\n")
    assert "spec_stage: tasks" in text
    assert "status: draft" in text
    assert "generated_by: fleet-agent" in text
    assert 'generated_at: "2026-08-31T12:00:00"' in text
    assert "## Milestone 1: Наблюдаемость (alpha#7)" in text
    assert "### TASK-001: Просмотр списка" in text
    assert "### TASK-002: Пустое состояние" in text
    assert "Source: workstreams/WS-alpha-7/spec/15-behaviour-spec.md#BEH-01" in text
    assert "**Traces to:** [FR-01], [NFR-02]" in text
    # последний чеклист-пункт каждой задачи — проверка, не действие
    assert (
        "проверка группы: tests/test_x.py (kind: integration) зелёные на BEH-01" in text
    )
    assert "проверка группы: tests/test_y.py (kind: e2e) зелёные на BEH-02" in text
    # чеклист с колонки 0 (отступ молча игнорируется парсером spec-runner)
    for line in text.splitlines():
        if "[ ]" in line:
            assert line.startswith("- [ ]")


# --- _render_resolutions_section (devtools#158) --------------------------


def test_render_resolutions_section_carries_table_verbatim() -> None:
    """Секция резолюций несёт тело Q-блока целиком, не первый абзац —
    строка таблицы обязана дойти дословно (живая находка kapelle: Q-05
    несла классификационную таблицу, которая терялась в bullet-рендере)."""
    design_text = (
        "#### Q-01 · owner_role: architects · resolution: resolved\n"
        "Интро-абзац.\n"
        "\n"
        "| Вариант | Задержка |\n"
        "| --- | --- |\n"
        "| REST | низкая |\n"
    )
    lines = task_bridge._render_resolutions_section(design_text)
    text = "\n".join(lines)
    assert "## Решения открытых вопросов (уровень design)" in text
    assert "**Q-01 — resolved:**" in text
    assert "| REST | низкая |" in text


def test_render_resolutions_section_bare_heading_falls_back_to_one_liner() -> None:
    """Пустое тело (голый заголовок, без абзаца/reason:) — старое
    однострочное поведение (`- **Q-NN:** resolved`), не голая шапка."""
    design_text = "#### Q-01 · owner_role: architects · resolution: resolved\n"
    lines = task_bridge._render_resolutions_section(design_text)
    assert "- **Q-01:** resolved" in lines


def test_render_resolutions_section_fallback_bullet_has_blank_line_before_next_entry() -> (
    None
):
    """Минор ревью PR #160: fallback-буллет (голый заголовок Q-01, без
    завершающей пустой строки) склеивал шапку следующей записи (Q-02) в
    свой markdown-абзац — ленивое продолжение списка CommonMark/GitHub."""
    design_text = (
        "#### Q-01 · owner_role: architects · resolution: resolved\n"
        "\n"
        "#### Q-02 · owner_role: architects · resolution: resolved\n"
        "Тело Q-02.\n"
    )
    lines = task_bridge._render_resolutions_section(design_text)
    idx = lines.index("- **Q-01:** resolved")
    assert lines[idx + 1] == ""
    assert lines[idx + 2] == "**Q-02 — resolved:**"


def _bundle_from_tree(target_dir: str, path: str) -> str | None:
    """Файл бандла из рабочего дерева; не бандл — `None`.

    Общая половина всех стабов `show_file`: гейт §I12 читает узлы В BASE,
    а в этих тестах base и есть рабочее дерево (см. `_StubOps.show_file`).
    Держать эту половину в одном месте обязательно — стаб, забывший её,
    отвечает гейту «состав не установлен», и тест краснеет по причине, к
    своему предмету отношения не имеющей.
    """
    candidate = Path(target_dir) / path
    known = {fname for fname, _ in task_bridge._BUNDLE_DAG}
    if candidate.name in known and candidate.exists():
        return candidate.read_text(encoding="utf-8")
    return None


class _StubOps:
    """Минимальный стаб Ops-поверхности, которую использует deliver()."""

    def __init__(self, dirty: bool = False) -> None:
        self.dirty = dirty
        self.calls: list[tuple] = []
        # Коммит двигает HEAD — до и после `commit_paths` `rev_parse`
        # обязан отвечать РАЗНОЕ, иначе тест на записанный `head_sha`
        # не отличает «взяли SHA свежего коммита» от «взяли базу».
        self.committed = False

    def is_dirty(self, target_dir: str) -> bool:
        return self.dirty

    def checkout_and_pull(self, target_dir: str, branch: str) -> None:
        self.calls.append(("checkout_and_pull", branch))

    def ensure_branch(self, target_dir: str, branch: str) -> None:
        self.calls.append(("ensure_branch", branch))

    def commit_paths(self, target_dir: str, paths: list[str], message: str) -> None:
        self.calls.append(("commit_paths", tuple(paths)))
        self.committed = True

    def push_branch(self, target_dir: str, branch: str) -> None:
        self.calls.append(("push_branch", branch))

    def create_draft_pr(
        self,
        target_dir: str,
        repo_slug: str,
        branch: str,
        title: str,
        body: str,
        label: str,
    ) -> int:
        self.calls.append(("create_draft_pr", repo_slug, branch, label))
        self.pr_title = title
        self.pr_body = body
        return 77

    def rev_parse(self, target_dir: str, ref: str) -> str | None:
        # Дефолт для стабов, у которых живого git нет (Task 7 supersede):
        # переопределяющие подклассы (_recover_commit-тесты) уже несут
        # собственный rev_parse, этот — только чтобы не падать AttributeError.
        # "HEAD" отвечает синтетическим SHA (Task 7b): base_sha теперь
        # fail-closed при None (§I2), и «живого git нет» для HEAD означало
        # бы отказ ещё до предмета теста; прочие ref'ы (ветка ревизии) —
        # по-прежнему None, то есть «коммита ещё нет». ПОСЛЕ коммита SHA
        # другой (фикс-круг 2): иначе «head_sha = SHA коммита» и
        # «head_sha = база» неотличимы.
        # "master" (база) отвечает ТОЙ ЖЕ синтетической базой и НЕ двигается
        # с коммитом: коммит доставки ложится на ветку ревизии, а не на
        # базу. Раньше здесь был None, и это молча снимало пин базы — гейт
        # возвращал None, `deliver()` пропускал сверку, и вся семья тестов
        # доставки шла мимо защиты, которую якобы покрывала (минор ревью
        # #191, круг 2: None у `rev_parse` был fail-open).
        if ref == "master":
            return "base-sha-1"
        if ref != "HEAD":
            return None
        return "commit-sha-1" if self.committed else "base-sha-1"

    def show_file(self, target_dir: str, ref: str, path: str) -> str | None:
        """Файл бандла — из рабочего дерева; всё остальное — «в base нет».

        В ЭТИХ тестах живого git нет, и рабочее дерево ИМЕННО ЗДЕСЬ
        совпадает с base: фикстура кладёт туда то состояние, в котором
        доставка застаёт вмерженный бандл. Общим правилом это не является
        — там, где предмет теста само состояние
        (`test_governance_approve_node.py`), стоят настоящие репозитории,
        и base отличается от дерева ровно так, как в жизни.

        Спека (`spec/<ws-id>-tasks.md`) по-прежнему `None`: её
        спрашивают `_previous_dag` и перенос состояния исполнения на пути
        «легаси-v1 без записи dag», и честный ответ без живого git —
        «в base нет».
        """
        return _bundle_from_tree(target_dir, path)

    def show_file_bytes(self, target_dir: str, ref: str, path: str) -> bytes | None:
        candidate = Path(target_dir) / path
        return candidate.read_bytes() if candidate.is_file() else None

    #: Факты закрытия и учётки (§I10 для v1, спека 2026-09-28 §4.1/§8):
    #: дефолт — «не установлено» у закрытия, агент и вызывающий различны.
    #: Тесты хода N = 1 задают их явно.
    closure: dict | None = None
    agent: str | None = "ai-prosto"
    caller: str | None = "andrei-shtanakov"

    def pr_closure(self, repo_slug: str, pr: int) -> dict | None:
        self.calls.append(("pr_closure", pr))
        return None if self.closure is None else dict(self.closure)

    def agent_login(self) -> str | None:
        self.calls.append(("agent_login",))
        return self.agent

    def caller_login(self) -> str | None:
        self.calls.append(("caller_login",))
        return self.caller


def _target(tmp_path: Path) -> Path:
    target = tmp_path / "alpha"
    bundle = target / "workstreams/WS-alpha-7/spec"
    bundle.mkdir(parents=True)
    (bundle / "00-charter.md").write_text(CHARTER_MD)
    (bundle / "10-requirements.md").write_text(REQUIREMENTS_MD)
    (bundle / "15-behaviour-spec.md").write_text(BEHAVIOUR_MD)
    (bundle / "20-design.md").write_text(DESIGN_MD)
    (bundle / "25-acceptance.md").write_text(ACCEPTANCE_MD)
    (bundle / "30-decomposition.md").write_text(DECOMPOSITION_MD)
    _approve_bundle(target, None)
    return target


def test_deliver_writes_spec_and_opens_pr(tmp_path: Path) -> None:
    target = _target(tmp_path)
    ops = _StubOps()
    pr = task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="Наблюдаемость (alpha#7)",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=ops,
    )
    assert pr == 77
    spec = target / "spec/WS-alpha-7-tasks.md"
    assert spec.exists()
    assert "### TASK-001:" in spec.read_text()
    names = [c[0] for c in ops.calls]
    # база освежается до ветки
    assert names.index("checkout_and_pull") < names.index("ensure_branch")
    # Коммит несёт РОВНО tasks-спеку: файлы бандла в diff доставки не
    # входят вовсе (§I7). Это наблюдаемое следствие, по которому
    # снаружи видно, что одобренность доставка проверяет, а не создаёт.
    commit = next(c for c in ops.calls if c[0] == "commit_paths")
    assert commit[1] == ("spec/WS-alpha-7-tasks.md", "spec/profiles/workstream.yaml")
    assert ("push_branch", "spec/WS-alpha-7-tasks") in ops.calls
    assert "draft" in ops.pr_body.lower()
    # Тело PR обещает ровно то, что PR делает: файлы бандла он не трогает.
    assert "This PR does not touch the bundle files" in ops.pr_body
    assert "stamp" not in ops.pr_body
    # devtools#386: профиль едет тем же коммитом, тело PR называет команду
    # approve С профилем.
    profile_rel, profile_text = task_bridge.stage_profile(
        "WS-alpha-7", "workstreams/WS-alpha-7/spec"
    )
    assert (target / profile_rel).read_text(encoding="utf-8") == profile_text
    assert task_bridge.approve_command("WS-alpha-7") in ops.pr_body
    # decomposition — терминальный узел _BUNDLE_DAG (Task 7): его блоб —
    # то, что мост пинал бы, если бы пинал.
    from governance.stale_adapter import blob_sha1

    anchor_blob = blob_sha1(
        (target / "workstreams/WS-alpha-7/spec/30-decomposition.md").read_text(
            encoding="utf-8"
        )
    )
    meta, _body = task_bridge.split_frontmatter(spec.read_text(encoding="utf-8"))
    assert meta["traces_to"] == ["decomposition"]
    # Черновик пина НЕ несёт (devtools#467, DEC-008): пин — подпись
    # одобрения, его ставит `spec approve --profile`, не мост.
    assert "upstream_hashes" not in meta
    assert anchor_blob not in spec.read_text(encoding="utf-8")
    # секция резолюций сгенерирована из фикстурного 20-design.md, не
    # рукописным текстом (Task 5, Step 1в)
    spec_text = spec.read_text()
    assert "## Решения открытых вопросов (уровень design)" in spec_text
    assert (
        "**Q-03 — deferred:** reason: Нужны замеры нагрузки перед "
        "выбором шардирования." in spec_text
    )
    # Task 7, low review #2: resolved-ветка несёт обоснование (reason),
    # построчная проверка — не только заголовок секции/deferred-строка.
    assert "**Q-01 — resolved:**" in spec_text
    assert "Выбран REST — синхронный вызов проще для MVP." in spec_text
    # devtools#158: тело Q-блока — целиком, не первый абзац. Таблица и
    # список фикстурного Q-01 (после интро-абзаца) обязаны дойти до
    # доставленной спеки дословно (живая находка kapelle: Q-05 несла
    # классификационную таблицу, которая не доходила до executors).
    assert "| GraphQL | средняя |" in spec_text
    assert "- ограничение: без batching на старте" in spec_text


def _deliver_alpha(target: Path, ops) -> int:
    return task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=ops,
    )


def test_deliver_keeps_identical_stage_profile_out_of_commit(
    tmp_path: Path,
) -> None:
    """Профиль общий на репо: вторая доставка в тот же репо находит эталон
    на месте и в коммит его не берёт — диф tasks-PR остаётся прозой."""
    target = _target(tmp_path)
    rel, text = task_bridge.stage_profile("WS-alpha-7", "workstreams/WS-alpha-7/spec")
    (target / rel).parent.mkdir(parents=True)
    (target / rel).write_text(text, encoding="utf-8")
    ops = _StubOps()
    assert _deliver_alpha(target, ops) == 77
    commit = next(c for c in ops.calls if c[0] == "commit_paths")
    assert commit[1] == ("spec/WS-alpha-7-tasks.md",)


def test_deliver_refuses_hand_edited_stage_profile_before_branch(
    tmp_path: Path,
) -> None:
    """Чужую правку общего профиля мост не перезаписывает молча — и отказ
    приходит ДО ветки доставки, как у прочих гардов."""
    target = _target(tmp_path)
    rel, text = task_bridge.stage_profile("WS-alpha-7", "workstreams/WS-alpha-7/spec")
    (target / rel).parent.mkdir(parents=True)
    (target / rel).write_text(text + "# правка\n", encoding="utf-8")
    ops = _StubOps()
    with pytest.raises(RuntimeError, match="differs from the bridge's reference"):
        _deliver_alpha(target, ops)
    assert not any(c[0] == "ensure_branch" for c in ops.calls)
    assert (target / rel).read_text(encoding="utf-8").endswith("# правка\n")


def test_deliver_commits_s8_evidence_with_tasks(tmp_path: Path) -> None:
    """E0.6b: S8 evidence и tasks — один commit, одна ветка, один PR."""
    target = _target(tmp_path)
    ops = _StubOps()
    verdicts = b'{"schema":"gate-verdicts/v1","result":"pass"}\n'

    assert (
        task_bridge.deliver(
            target_dir=str(target),
            repo_slug="owner/alpha",
            ws_id="WS-alpha-7",
            subject="Наблюдаемость (alpha#7)",
            bundle_dir="workstreams/WS-alpha-7/spec",
            base_ref="master",
            ops=ops,
            s8_verdicts=verdicts,
        )
        == 77
    )

    evidence = target / "workstreams/WS-alpha-7/evidence/s8-gate-verdicts.jsonl"
    assert evidence.read_bytes() == verdicts
    commits = [call for call in ops.calls if call[0] == "commit_paths"]
    assert commits == [
        (
            "commit_paths",
            (
                "spec/WS-alpha-7-tasks.md",
                "spec/profiles/workstream.yaml",
                "workstreams/WS-alpha-7/evidence/s8-gate-verdicts.jsonl",
            ),
        )
    ]
    assert sum(call[0] == "create_draft_pr" for call in ops.calls) == 1
    assert "there is no separate evidence PR" in ops.pr_body


def test_deliver_default_generated_at_has_utc_offset(tmp_path: Path) -> None:
    """devtools#157: штамп `generated_at` по умолчанию (без явного
    параметра) обязан нести смещение UTC — spec-runner approve пишет
    tz-aware `approved_at`, а naive-локальный `datetime.now().isoformat()`
    делает сравнение двух штампов неопределённым (живая аномалия «approve
    раньше генерации» в kapelle). Явный `generated_at` — не в скоупе этой
    находки, у него своя граница обратной совместимости."""
    target = _target(tmp_path)
    ops = _StubOps()
    task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=ops,
    )
    spec = target / "spec/WS-alpha-7-tasks.md"
    meta, _body = task_bridge.split_frontmatter(spec.read_text(encoding="utf-8"))
    assert re.search(r"(Z|[+-]\d{2}:\d{2})$", meta["generated_at"])


def test_deliver_dirty_target_refuses(tmp_path: Path) -> None:
    target = _target(tmp_path)
    with pytest.raises(RuntimeError, match="is dirty"):
        task_bridge.deliver(
            target_dir=str(target),
            repo_slug="owner/alpha",
            ws_id="WS-alpha-7",
            subject="s",
            bundle_dir="workstreams/WS-alpha-7/spec",
            base_ref="master",
            ops=_StubOps(dirty=True),
        )


def test_deliver_missing_bundle_dir_names_configuration_error(
    tmp_path: Path,
) -> None:
    target = tmp_path / "alpha"
    target.mkdir()
    with pytest.raises(RuntimeError, match="no bundle directory") as failure:
        task_bridge.deliver(
            target_dir=str(target),
            repo_slug="owner/alpha",
            ws_id="WS-alpha-7",
            subject="s",
            bundle_dir="workstreams/WS-alpha-7/spec",
            base_ref="master",
            ops=_StubOps(),
        )
    message = str(failure.value)
    assert "bundle_dir in run.json" in message
    assert "merged into base" in message
    assert "--legacy-bundle" in message


def test_deliver_existing_wrong_bundle_dir_names_path_and_base(
    tmp_path: Path,
) -> None:
    target = tmp_path / "alpha"
    bundle = target / "workstreams/WS-alpha-7/spec"
    bundle.mkdir(parents=True)
    (bundle / "00-charter.md").write_text(CHARTER_MD)
    (bundle / "10-requirements.md").write_text(REQUIREMENTS_MD)

    with pytest.raises(RuntimeError, match="bundle composition") as failure:
        task_bridge.deliver(
            target_dir=str(target),
            repo_slug="owner/alpha",
            ws_id="WS-alpha-7",
            subject="s",
            bundle_dir="workstreams/WS-alpha-7/spec",
            base_ref="master",
            ops=_StubOps(),
        )
    message = str(failure.value)
    assert "bundle_dir" in message
    assert "the whole bundle is merged into base" in message
    assert "15-behaviour-spec.md" in message


def test_deliver_reads_bundle_only_after_base_checkout(tmp_path: Path) -> None:
    """Существование бандла проверяется ПОСЛЕ checkout_and_pull базы
    (приёмка PR #96): до чекаута дерево могло стоять на произвольной ветке."""
    target = tmp_path / "alpha"
    target.mkdir()
    bundle = target / "workstreams/WS-alpha-7/spec"

    class _LateOps(_StubOps):
        def checkout_and_pull(self, target_dir: str, branch: str) -> None:
            super().checkout_and_pull(target_dir, branch)
            bundle.mkdir(parents=True)
            (bundle / "00-charter.md").write_text(CHARTER_MD)
            (bundle / "10-requirements.md").write_text(REQUIREMENTS_MD)
            (bundle / "15-behaviour-spec.md").write_text(BEHAVIOUR_MD)
            (bundle / "20-design.md").write_text(DESIGN_MD)
            (bundle / "25-acceptance.md").write_text(ACCEPTANCE_MD)
            (bundle / "30-decomposition.md").write_text(DECOMPOSITION_MD)

    pr = task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=_LateOps(),
    )
    assert pr == 77


def test_cli_refuses_not_completed_run(tmp_path: Path, monkeypatch, capsys) -> None:
    from governance import run_state as rs

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = rs.new_run(
        mode="strict",
        subject="s",
        repo="alpha",
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        target_dir=str(tmp_path),
        bundle_dir="workstreams/WS-alpha-7/spec",
        profile="profiles/team-exp.yaml",
        run_id="r-bridge-wait",
    )
    state.status = "waiting_human_merge"
    rs.save(state)
    assert task_bridge.main(["--run-id", "r-bridge-wait"]) == 1
    assert "completed" in capsys.readouterr().out


FEATURED_MD = """\
---
spec_stage: behaviour-spec
status: draft
owner_role: product
---
# Behaviour

## Feature: Каркас

#### BEH-01: Позитив
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: integration` `owner: qa` \
`target: tests/test_a.py`

#### BEH-02: Пустой корень
`traces: [FR-01, FR-02]`
- **checked_by**: `status: planned` `kind: integration` `owner: qa` \
`target: tests/test_a.py`

## Feature: Безопасность

#### BEH-03: Небезопасный путь
`traces: [FR-03]`
- **checked_by**: `status: planned` `kind: e2e` `owner: qa` \
`target: tests/test_b.py`
"""


def test_render_groups_by_feature_sections() -> None:
    """Группировка по Feature (решение владельца 2026-08-31): одна задача
    на секцию, полный перечень BEH внутри, секции независимы."""
    scenarios = task_bridge.parse_behaviour(FEATURED_MD)
    assert [s.feature for s in scenarios] == [
        "Каркас",
        "Каркас",
        "Безопасность",
    ]
    text = task_bridge.render_tasks(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="workstreams/WS-x-1/spec/15-behaviour-spec.md",
        scenarios=scenarios,
        generated_at="2026-08-31T12:00:00",
        design_blob="ab" * 20,
    )
    assert "### TASK-001: Каркас" in text
    assert "### TASK-002: Безопасность" in text
    assert "### TASK-003:" not in text
    assert "- [ ] реализовать BEH-01: Позитив" in text
    assert "- [ ] реализовать BEH-02: Пустой корень" in text
    task2 = text.split("### TASK-002:", 1)[1]
    assert "**Depends on:**" not in task2
    # пер-ссылочные скобки и в DT-пути (minor ревью PR #149): откат
    # второй копии фикса Traces to обязан краснить
    assert "**Traces to:** [FR-01], [FR-02]" in text
    # traces группы — объединение без дублей
    assert "**Traces to:** [FR-01], [FR-02]" in text
    # Source несёт диапазон группы
    assert "#BEH-01 (—BEH-02)" in text


def test_featureless_summary_joins_feature_tails_then_stays_serial() -> None:
    """#123: aggregate work joins independent Feature lanes.

    A failure in one Feature must not prevent the other from starting.  The
    first featureless task after that wave waits for both tails; subsequent
    featureless work stays on the joined serial trunk.
    """

    md = """\
## Feature: API

#### BEH-01: API path
`traces: [FR-01]`
**checked_by** `kind: integration` `target: tests/test_api.py`

## Feature: CLI

#### BEH-02: CLI path
`traces: [FR-02]`
**checked_by** `kind: integration` `target: tests/test_cli.py`

## Сводная проверка

#### BEH-03: Регрессии
`traces: [FR-03]`
**checked_by** `kind: integration` `target: tests/test_regression.py`

#### BEH-04: Документация
`traces: [FR-04]`
**checked_by** `kind: manual` `target: docs/usage.md`
"""
    scenarios = task_bridge.parse_behaviour(md)
    text = task_bridge.render_tasks(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="b/15-behaviour-spec.md",
        scenarios=scenarios,
        generated_at="2026-09-13T12:00:00",
        design_blob="ab" * 20,
    )

    task1 = text.split("### TASK-001:", 1)[1].split("### TASK-002:", 1)[0]
    task2 = text.split("### TASK-002:", 1)[1].split("### TASK-003:", 1)[0]
    task3 = text.split("### TASK-003:", 1)[1].split("### TASK-004:", 1)[0]
    task4 = text.split("### TASK-004:", 1)[1]
    assert "**Depends on:**" not in task1
    assert "**Depends on:**" not in task2
    assert "**Depends on:** [TASK-001], [TASK-002]" in task3
    assert "**Depends on:** [TASK-003]" in task4


def test_feature_wave_fans_out_from_shared_featureless_prefix() -> None:
    """The serial prefix is shared; Feature lanes do not depend on peers."""

    scenarios = [
        task_bridge.Scenario("BEH-01", "Основа", (), "unit", "tests/base.py"),
        task_bridge.Scenario(
            "BEH-02", "API", (), "unit", "tests/api.py", feature="API"
        ),
        task_bridge.Scenario(
            "BEH-03", "CLI", (), "unit", "tests/cli.py", feature="CLI"
        ),
        task_bridge.Scenario("BEH-04", "Итог", (), "unit", "tests/all.py"),
    ]
    text = task_bridge.render_tasks(
        "WS-x-1",
        "s",
        "b/15-behaviour-spec.md",
        scenarios,
        "2026-09-13T12:00:00",
        "ab" * 20,
    )

    task2 = text.split("### TASK-002:", 1)[1].split("### TASK-003:", 1)[0]
    task3 = text.split("### TASK-003:", 1)[1].split("### TASK-004:", 1)[0]
    task4 = text.split("### TASK-004:", 1)[1]
    assert "**Depends on:** [TASK-001]" in task2
    assert "**Depends on:** [TASK-001]" in task3
    assert "[TASK-002]" not in task3
    assert "**Depends on:** [TASK-002], [TASK-003]" in task4


def test_plain_heading_closes_feature_section() -> None:
    """Обычный `##`-заголовок завершает Feature (приёмка PR #100, minor):
    сценарий под ним — отдельная задача 1:1, не хвост предыдущей группы."""
    md = (
        FEATURED_MD
        + """\

## Особые случаи

#### BEH-04: Вне Feature
`traces: [FR-04]`
- **checked_by**: `status: planned` `kind: manual` `owner: qa` \
`target: docs/manual.md`
"""
    )
    scenarios = task_bridge.parse_behaviour(md)
    assert scenarios[-1].feature is None
    text = task_bridge.render_tasks(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="b/15-behaviour-spec.md",
        scenarios=scenarios,
        generated_at="2026-08-31T12:00:00",
        design_blob="ab" * 20,
    )
    assert "### TASK-003: Вне Feature" in text


# --- frontmatter-хелперы и штамп бандла (@id:spec-bridge-approve-conformance)


def test_split_join_frontmatter_roundtrip() -> None:
    meta, body = task_bridge.split_frontmatter(REQUIREMENTS_MD)
    assert meta["spec_stage"] == "requirements"
    assert meta["upstream_hashes"] == {"charter": "ab" + "0" * 38}
    assert body.startswith("# Requirements")
    rejoined = task_bridge.join_frontmatter(meta, body)
    meta2, body2 = task_bridge.split_frontmatter(rejoined)
    assert meta2 == meta and body2 == body


def test_split_frontmatter_refuses_plain_file() -> None:
    with pytest.raises(ValueError, match="frontmatter"):
        task_bridge.split_frontmatter("# просто markdown\n")


def test_split_frontmatter_normalizes_yaml_error_to_value_error() -> None:
    """Битый YAML ВНУТРИ корректных разделителей — тоже `ValueError`.

    `yaml.YAMLError` не подкласс `ValueError`, поэтому вызывающие,
    ловящие «frontmatter не разобрать» (§I6 `_previous_tasks_version`,
    §I8 `_previous_dag`), мимо него проваливались сырым трейсбеком
    PyYAML — мимо `except RuntimeError` в `main`. Разделители здесь
    целые: ветка «нет frontmatter вовсе» тут ни при чём."""
    broken = "---\nspec_stage: tasks\nversion: [1, 2\n---\n\nbody\n"
    with pytest.raises(ValueError, match="invalid YAML"):
        task_bridge.split_frontmatter(broken)


def test_prospective_anchor_writes_nothing(tmp_path: Path) -> None:
    from governance.stale_adapter import blob_sha1

    target = _target(tmp_path)
    anchor_file = target / "workstreams/WS-alpha-7/spec/30-decomposition.md"
    before = blob_sha1(anchor_file.read_text(encoding="utf-8"))
    task_bridge._prospective_anchor(str(target), "workstreams/WS-alpha-7/spec", None)
    after = blob_sha1(anchor_file.read_text(encoding="utf-8"))
    assert before == after


# --- Task 7 (acceptance-node): узел acceptance в DAG,
# --legacy-bundle=3|4|5 --------------------------------------------------


def test_bundle_dag_has_acceptance_and_two_pin_decomposition() -> None:
    """Узел acceptance вошёл в `_BUNDLE_DAG` перед decomposition;
    decomposition — терминальный узел с ДВУМЯ upstream-пинами (design,
    acceptance), как design несёт два пина (requirements, behaviour-spec).
    Объединяет прежний `test_bundle_dag_terminates_at_decomposition`
    (декомпозиция теперь пинует не только design)."""
    assert (
        "25-acceptance.md",
        ("requirements", "behaviour-spec"),
    ) in task_bridge._BUNDLE_DAG
    assert task_bridge._BUNDLE_DAG[-1] == (
        "30-decomposition.md",
        ("design", "acceptance"),
    )
    assert task_bridge._ANCHOR_NODE_ID == "decomposition"


def test_dag_for_none_is_full_dag() -> None:
    assert task_bridge._dag_for(None) == task_bridge._BUNDLE_DAG


def test_dag_for_legacy_values_are_exact_prefixes() -> None:
    assert task_bridge._dag_for(3) == task_bridge._BUNDLE_DAG[:3]
    assert task_bridge._dag_for(4) == task_bridge._BUNDLE_DAG[:4]


def test_dag_for_5_is_the_old_five_node_variant_not_a_slice() -> None:
    """`--legacy-bundle=5` — бандл до раскатки acceptance-узла:
    `_BUNDLE_DAG_LEGACY5` — ЛИТЕРАЛЬНЫЙ отдельный кортеж, не срез нового
    `_BUNDLE_DAG` (тот несёт 25-acceptance.md на позиции 4, срез[:5] дал
    бы состав без 30-decomposition.md — не тот легаси-каталог)."""
    dag5 = task_bridge._dag_for(5)
    assert [f for f, _ in dag5] == [
        "00-charter.md",
        "10-requirements.md",
        "15-behaviour-spec.md",
        "20-design.md",
        "30-decomposition.md",
    ]
    # решённая ДО acceptance-эры декомпозиция пинует только design
    assert dag5[-1] == ("30-decomposition.md", ("design",))


def test_dag_for_invalid_value_raises() -> None:
    with pytest.raises(ValueError, match="3, 4 or 5"):
        task_bridge._dag_for(6)


def test_legacy_flag_requires_value() -> None:
    with pytest.raises(SystemExit):
        task_bridge.main(["--run-id", "r-x", "--legacy-bundle"])


def test_legacy_flag_rejects_out_of_range_value() -> None:
    with pytest.raises(SystemExit):
        task_bridge.main(["--run-id", "r-x", "--legacy-bundle", "6"])


# --- Task 7: переходный режим легаси-бандлов (без узла design) -----------


def _target_legacy(tmp_path: Path) -> Path:
    """Бандл из трёх узлов (charter/requirements/behaviour-spec) — БЕЗ
    20-design.md, как несли соседние репо до раскатки design-узла."""
    target = tmp_path / "alpha"
    bundle = target / "workstreams/WS-alpha-7/spec"
    bundle.mkdir(parents=True)
    (bundle / "00-charter.md").write_text(CHARTER_MD)
    (bundle / "10-requirements.md").write_text(REQUIREMENTS_MD)
    (bundle / "15-behaviour-spec.md").write_text(BEHAVIOUR_MD)
    _approve_bundle(target, 3)
    return target


def test_check_approved_legacy_anchors_on_behaviour_spec(
    tmp_path: Path,
) -> None:
    """`check_approved(..., legacy_bundle=3)` якорит на behaviour-spec и не
    читает 20-design.md (бандл его не несёт вовсе — отсутствие файла не
    должно всплыть traceback'ом)."""
    target = _target_legacy(tmp_path)
    _stamped_tasks(target, "15-behaviour-spec.md", extra=["BEH-01"])
    before = (target / "spec/WS-alpha-7-tasks.md").read_bytes()
    task_bridge.check_approved(
        str(target),
        "WS-alpha-7",
        "workstreams/WS-alpha-7/spec",
        legacy_bundle=3,
    )
    assert (target / "spec/WS-alpha-7-tasks.md").read_bytes() == before


def test_check_approved_legacy_bundle_without_flag_refuses(
    tmp_path: Path,
) -> None:
    """Без флага на легаси-бандле (approved tasks-спека, но 20-design.md
    нет) — тот же RuntimeError с процедурой, не сырой traceback."""
    target = _target_legacy(tmp_path)
    spec_dir = target / "spec"
    spec_dir.mkdir()
    (spec_dir / "WS-alpha-7-tasks.md").write_text(
        "---\nspec_stage: tasks\nstatus: approved\n---\n\nbody\n",
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError) as exc_info:
        task_bridge.check_approved(
            str(target),
            "WS-alpha-7",
            "workstreams/WS-alpha-7/spec",
        )
    message = str(exc_info.value)
    assert "20-design.md" in message
    assert "--legacy-bundle" in message


def test_deliver_missing_design_refuses_before_branch_creation(
    tmp_path: Path,
) -> None:
    """Step 3b: `deliver` на бандле без 20-design.md падает ДО создания
    ветки — не только не мержится, ветка вовсе не заводится."""
    target = _target_legacy(tmp_path)
    ops = _StubOps()
    with pytest.raises(RuntimeError) as exc_info:
        task_bridge.deliver(
            target_dir=str(target),
            repo_slug="owner/alpha",
            ws_id="WS-alpha-7",
            subject="s",
            bundle_dir="workstreams/WS-alpha-7/spec",
            base_ref="master",
            ops=ops,
        )
    message = str(exc_info.value)
    assert "20-design.md" in message
    assert "--legacy-bundle" in message
    assert not any(c[0] == "ensure_branch" for c in ops.calls)


def test_deliver_legacy_bundle_writes_spec_anchored_on_behaviour(
    tmp_path: Path,
) -> None:
    """`deliver(legacy_bundle=3)` доставляет спеку без design: анкер —
    behaviour-spec, штамп — только 3-узловой префикс DAG."""
    target = _target_legacy(tmp_path)
    ops = _StubOps()
    pr = task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=ops,
        legacy_bundle=3,
    )
    assert pr == 77
    spec = target / "spec/WS-alpha-7-tasks.md"
    meta, _ = task_bridge.split_frontmatter(spec.read_text(encoding="utf-8"))
    assert meta["traces_to"] == ["behaviour-spec"]
    assert "upstream_hashes" not in meta  # пин ставит approve (#467)
    # Коммит несёт РОВНО tasks-спеку: файлы бандла в diff доставки не
    # входят вовсе (§I7). Это наблюдаемое следствие, по которому
    # снаружи видно, что одобренность доставка проверяет, а не создаёт.
    commit = next(c for c in ops.calls if c[0] == "commit_paths")
    assert commit[1] == (
        "spec/WS-alpha-7-tasks.md",
        "spec/profiles/workstream-legacy3.yaml",
    )
    # секция резолюций design не рендерится вовсе — легаси-бандл design
    # текста не несёт
    assert "Решения открытых вопросов" not in spec.read_text()


def _target_legacy_4(tmp_path: Path) -> Path:
    """Бандл из четырёх узлов (charter/requirements/behaviour-spec/design)
    — БЕЗ 30-decomposition.md, как несли соседние репо до раскатки
    decomposition-узла (продакшн затронет этот переход первым: design уже
    раскатан, decomposition — ещё нет)."""
    target = tmp_path / "alpha"
    bundle = target / "workstreams/WS-alpha-7/spec"
    bundle.mkdir(parents=True)
    (bundle / "00-charter.md").write_text(CHARTER_MD)
    (bundle / "10-requirements.md").write_text(REQUIREMENTS_MD)
    (bundle / "15-behaviour-spec.md").write_text(BEHAVIOUR_MD)
    (bundle / "20-design.md").write_text(DESIGN_MD)
    _approve_bundle(target, 4)
    return target


def test_deliver_legacy_bundle_4_writes_spec_anchored_on_design(
    tmp_path: Path,
) -> None:
    """Находка 1 финального ревью (непокрытые легаси-пути, которые
    продакшн затронет первыми): зеркало
    `test_deliver_legacy_bundle_writes_spec_anchored_on_behaviour` для
    `legacy_bundle=4` — 4-узловой бандл с design, анкер — design (не
    behaviour-spec), пина в черновике нет (его ставит approve, #467),
    секция резолюций присутствует (design несёт Q-*),
    DT-провенанса нет — легаси-путь идёт через `render_tasks`, не
    `render_tasks_dt`."""
    target = _target_legacy_4(tmp_path)
    ops = _StubOps()
    pr = task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=ops,
        legacy_bundle=4,
    )
    assert pr == 77
    spec = target / "spec/WS-alpha-7-tasks.md"
    meta, _body = task_bridge.split_frontmatter(spec.read_text(encoding="utf-8"))
    assert meta["traces_to"] == ["design"]
    assert "upstream_hashes" not in meta  # пин ставит approve (#467)
    text = spec.read_text()
    assert "## Решения открытых вопросов (уровень design)" in text
    assert "(DT-" not in text
    assert "30-decomposition.md" not in text


def test_deliver_reads_design_only_after_base_checkout(tmp_path: Path) -> None:
    """Позиция гарда design/composition (Task 7): по образцу
    `test_deliver_reads_bundle_only_after_base_checkout` — весь бандл
    (вкл. 30-decomposition.md) появляется ТОЛЬКО внутри `checkout_and_pull`;
    гард обязан увидеть его там и НЕ упасть. Пре-чекаутная позиция гарда
    красит этот тест."""
    target = tmp_path / "alpha"
    target.mkdir()
    bundle = target / "workstreams/WS-alpha-7/spec"

    class _LateOps(_StubOps):
        def checkout_and_pull(self, target_dir: str, branch: str) -> None:
            super().checkout_and_pull(target_dir, branch)
            bundle.mkdir(parents=True)
            (bundle / "00-charter.md").write_text(CHARTER_MD)
            (bundle / "10-requirements.md").write_text(REQUIREMENTS_MD)
            (bundle / "15-behaviour-spec.md").write_text(BEHAVIOUR_MD)
            (bundle / "20-design.md").write_text(DESIGN_MD)
            (bundle / "25-acceptance.md").write_text(ACCEPTANCE_MD)
            (bundle / "30-decomposition.md").write_text(DECOMPOSITION_MD)

    pr = task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=_LateOps(),
    )
    assert pr == 77


def _stamped_tasks(
    target: Path,
    anchor_filename: str = "30-decomposition.md",
    *,
    extra: list[str] | None = None,
    pin: str | None = None,
    status: str = "approved",
    with_profile: bool = True,
) -> None:
    """tasks-спека в форме, которую пишет `spec approve tasks --profile`.

    `with_profile` — рядом лежит эталон stage-профиля, как после доставки
    с devtools#386; без него — спека, доставленная до #386.

    spec-runner сохраняет существующий `traces_to` первым и дописывает
    найденные в узле id; пин — git blob ТЕКУЩИХ байтов узла (живой замер
    на spec-runner 4.1.0, devtools#386).
    """
    from governance.stale_adapter import blob_sha1_bytes

    anchor = anchor_filename.split("-", 1)[1].removesuffix(".md")
    node = target / "workstreams/WS-alpha-7/spec" / anchor_filename
    blob = pin or blob_sha1_bytes(node.read_bytes())
    traces = "".join(f"- {t}\n" for t in [anchor, *(extra or [])])
    spec_dir = target / "spec"
    spec_dir.mkdir(exist_ok=True)
    (spec_dir / "WS-alpha-7-tasks.md").write_text(
        f"---\nspec_stage: tasks\nstatus: {status}\nversion: 3\n"
        "approved_by: andrei-shtanakov\n"
        f"traces_to:\n{traces}upstream_hashes:\n  {anchor}: {blob}\n"
        "---\n\n## Milestone 1: s\n",
        encoding="utf-8",
    )
    if with_profile:
        legacy = {"15-behaviour-spec.md": 3, "20-design.md": 4}.get(anchor_filename)
        rel, text = task_bridge.stage_profile(
            "WS-alpha-7", "workstreams/WS-alpha-7/spec", legacy
        )
        (target / rel).parent.mkdir(parents=True, exist_ok=True)
        (target / rel).write_text(text, encoding="utf-8")


def test_check_approved_accepts_spec_runner_stamp_unchanged(
    tmp_path: Path,
) -> None:
    """Расширенный `traces_to` (якорь + id из узла) — законная форма штампа
    spec-runner, а не повод переписывать: мост только проверяет."""
    target = _target(tmp_path)
    _stamped_tasks(target, extra=["AC-01", "BEH-01", "DT-01"])
    before = (target / "spec/WS-alpha-7-tasks.md").read_bytes()
    task_bridge.check_approved(str(target), "WS-alpha-7", "workstreams/WS-alpha-7/spec")
    assert (target / "spec/WS-alpha-7-tasks.md").read_bytes() == before


def test_check_approved_refuses_stale_pin(tmp_path: Path) -> None:
    """Пин не на текущие байты узла — approve шёл без профиля (либо узел
    правили после). Отказ называет команду С профилем."""
    target = _target(tmp_path)
    _stamped_tasks(target, pin="1" * 40)
    with pytest.raises(RuntimeError) as exc_info:
        task_bridge.check_approved(
            str(target), "WS-alpha-7", "workstreams/WS-alpha-7/spec"
        )
    assert (
        "spec-runner spec approve tasks --profile workstream --spec-prefix WS-alpha-7-"
    ) in str(exc_info.value)


def test_check_approved_refuses_foreign_first_trace(tmp_path: Path) -> None:
    """`traces_to` обязан начинаться с якоря — по нему `_previous_dag`
    опознаёт состав доставки."""
    target = _target(tmp_path)
    _stamped_tasks(target)
    rel = target / "spec/WS-alpha-7-tasks.md"
    rel.write_text(
        rel.read_text(encoding="utf-8").replace(
            "traces_to:\n- decomposition\n",
            "traces_to:\n- behaviour-spec\n- decomposition\n",
        ),
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="traces_to starts with"):
        task_bridge.check_approved(
            str(target), "WS-alpha-7", "workstreams/WS-alpha-7/spec"
        )


def test_check_approved_refuses_approved_without_pin(tmp_path: Path) -> None:
    """Approve без профиля над черновиком без пина (#467) пина не ставит —
    отказ называет команду с профилем, а не пропускает штамп."""
    target = _target(tmp_path)
    _stamped_tasks(target)
    rel = target / "spec/WS-alpha-7-tasks.md"
    text = rel.read_text(encoding="utf-8")
    cut = re.sub(r"upstream_hashes:\n  decomposition: [0-9a-f]+\n", "", text)
    assert cut != text
    rel.write_text(cut, encoding="utf-8")
    with pytest.raises(RuntimeError, match="spec approve tasks --profile"):
        task_bridge.check_approved(
            str(target), "WS-alpha-7", "workstreams/WS-alpha-7/spec"
        )


def test_check_approved_refuses_draft(tmp_path: Path) -> None:
    """Инвариант №4: доставляется штамп человеческого approve, не вместо."""
    target = _target(tmp_path)
    _stamped_tasks(target, status="draft")
    with pytest.raises(RuntimeError, match="spec approve tasks --profile"):
        task_bridge.check_approved(
            str(target), "WS-alpha-7", "workstreams/WS-alpha-7/spec"
        )


def _approve_state(target: Path, monkeypatch):
    """Леджер прогона для `--deliver-approve`.

    Гейта §I12 на этом пути НЕТ (контракт перечисляет гейтируемые пути
    поимённо и `--deliver-approve` в них не входит), но леджер прогона
    нужен всё равно: `deliver_approve` берёт из него target, слаг и
    bundle_dir.
    """
    from governance import run_state as rs

    monkeypatch.setattr(rs, "RUNS_ROOT", target.parent / "runs")
    state = rs.new_run(
        mode="strict",
        subject="s",
        repo="alpha",
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        target_dir=str(target),
        bundle_dir="workstreams/WS-alpha-7/spec",
        profile=None,
        run_id="r-approve",
    )
    state.status = "completed"
    state.base_ref = "master"
    rs.save(state)
    return state


class _ApproveOps(_StubOps):
    def __init__(self, existing_pr: int | None = None) -> None:
        super().__init__()
        self.existing_pr = existing_pr

    def find_pr(
        self, repo_slug: str, branch: str, *, any_state: bool = False
    ) -> int | None:
        self.calls.append(("find_pr", branch))
        return self.existing_pr

    def switch_to(self, target_dir: str, branch: str, start_point: str) -> None:
        self.calls.append(("switch_to", branch, start_point))


def test_deliver_approve_opens_pr(tmp_path: Path, monkeypatch) -> None:
    target = _target(tmp_path)
    _stamped_tasks(target)
    ops = _ApproveOps()
    pr = task_bridge.deliver_approve(_approve_state(target, monkeypatch), ops)
    assert pr == 77
    # devtools#543: без открытого PR ветка штампа ставится от базы прогона
    # заново (`switch -C`), а не берётся как есть — остаток упавшей
    # попытки стоял бы на базе ДО исправления.
    assert ("switch_to", "spec/WS-alpha-7-tasks-approve", "master") in ops.calls
    assert not any(c[0] == "ensure_branch" for c in ops.calls)
    commit = next(c for c in ops.calls if c[0] == "commit_paths")
    assert commit[1] == ("spec/WS-alpha-7-tasks.md", "spec/profiles/workstream.yaml")
    assert ("push_branch", "spec/WS-alpha-7-tasks-approve") in ops.calls
    # Тело PR говорит то, что установлено, — не «записал spec-runner».
    assert "matches the current bytes of the node" in ops.pr_body


def test_deliver_approve_lays_missing_profile_and_names_next_step(
    tmp_path: Path, monkeypatch
) -> None:
    """Спека доставлена до #386: профиля в репо нет, и `spec approve
    --profile` запустить нечем. Мост кладёт эталон, отказывает с командой,
    ветку не заводит; повтор после approve доставляет профиль тем же PR."""
    target = _target(tmp_path)
    _stamped_tasks(target, with_profile=False)
    state = _approve_state(target, monkeypatch)
    ops = _ApproveOps()
    with pytest.raises(RuntimeError) as exc_info:
        task_bridge.deliver_approve(state, ops)
    assert task_bridge.approve_command("WS-alpha-7") in str(exc_info.value)
    assert not ops.calls
    rel, text = task_bridge.stage_profile("WS-alpha-7", "workstreams/WS-alpha-7/spec")
    assert (target / rel).read_text(encoding="utf-8") == text

    assert task_bridge.deliver_approve(state, ops) == 77
    commit = next(c for c in ops.calls if c[0] == "commit_paths")
    assert rel in commit[1]


def _git_approve_target(tmp_path: Path) -> Path:
    """Цель на НАСТОЯЩЕМ git: бандл и неодобренная спека в `master`, рядом
    bare-origin; штамп владельца — незакоммиченным в рабочем дереве."""
    target = _target(tmp_path)
    _stamped_tasks(target, status="draft")
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)

    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(target), *args], check=True)

    git("init", "-q", "-b", "master")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    git("remote", "add", "origin", str(origin))
    git("push", "-q", "origin", "master")
    _stamped_tasks(target)
    return target


class _GitApproveOps(RealOps):
    """RealOps с подменённой форджей: git настоящий, PR — запись."""

    def __init__(self, fail_push: int = 0) -> None:
        self.fail_push = fail_push
        self.created: list[str] = []

    def find_pr(
        self, repo_slug: str, branch: str, *, any_state: bool = False
    ) -> int | None:
        return None

    def push_branch(self, target_dir: str, branch: str) -> None:
        if self.fail_push:
            self.fail_push -= 1
            raise RuntimeError("push_branch: rc=1: сеть отвалилась")
        super().push_branch(target_dir, branch)

    def create_draft_pr(self, target_dir, repo_slug, branch, title, body, label):
        self.created.append(branch)
        return 77


def _show(target: Path, ref: str) -> str:
    return subprocess.run(
        ["git", "-C", str(target), "show", ref],
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def test_deliver_approve_retry_keeps_the_stamp_commit(
    tmp_path: Path, monkeypatch
) -> None:
    """Терм. ревью #549 (major): крэш-окно «коммит штампа есть, PR нет» —
    push упал после коммита. Повтор не имеет права ставить ветку от базы
    заново: `switch -C` унёс бы коммит штампа (акт владельца) в reflog.
    Ветка со своей работой берётся как есть и доигрывается."""
    target = _git_approve_target(tmp_path)
    state = _approve_state(target, monkeypatch)
    ops = _GitApproveOps(fail_push=1)
    with pytest.raises(RuntimeError, match="push_branch"):
        task_bridge.deliver_approve(state, ops)

    assert task_bridge.deliver_approve(state, ops) == 77
    branch = "spec/WS-alpha-7-tasks-approve"
    pushed = _show(target, f"origin/{branch}:spec/WS-alpha-7-tasks.md")
    assert "status: approved" in pushed
    assert ops.created == [branch]


def test_deliver_approve_retry_rebases_an_empty_stale_branch(
    tmp_path: Path, monkeypatch
) -> None:
    """devtools#543: попытка упала ДО коммита, ветка штампа осталась на
    базе до исправления, а база ушла вперёд. Своей работы на ветке нет —
    повтор ставит её от свежей базы, штамп едет с деревом."""
    target = _git_approve_target(tmp_path)
    branch = "spec/WS-alpha-7-tasks-approve"
    subprocess.run(["git", "-C", str(target), "branch", branch], check=True)
    (target / "FIX.md").write_text("fix\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(target), "add", "FIX.md"], check=True)
    subprocess.run(["git", "-C", str(target), "commit", "-q", "-m", "fix"], check=True)
    subprocess.run(["git", "-C", str(target), "switch", "-q", branch], check=True)
    state = _approve_state(target, monkeypatch)
    ops = _GitApproveOps()

    assert task_bridge.deliver_approve(state, ops) == 77
    assert _show(target, f"origin/{branch}:FIX.md") == "fix\n"
    pushed = _show(target, f"origin/{branch}:spec/WS-alpha-7-tasks.md")
    assert "status: approved" in pushed


def test_deliver_approve_unknown_ancestry_refuses_before_branching(
    tmp_path: Path, monkeypatch
) -> None:
    """Терм. ревью #549 (recheck): `is_ancestor` → None — факт не
    установлен, а не «своя работа»: отказ с причиной, ветку не трогаем."""

    class _Unknown(_ApproveOps):
        def rev_parse(self, target_dir: str, ref: str) -> str | None:
            return (
                "f" * 40
                if ref.endswith("-approve")
                else super().rev_parse(target_dir, ref)
            )

        def is_ancestor(self, target_dir: str, sha: str, ref: str) -> bool | None:
            return None

    target = _target(tmp_path)
    _stamped_tasks(target)
    ops = _Unknown()
    with pytest.raises(RuntimeError, match="is not established"):
        task_bridge.deliver_approve(_approve_state(target, monkeypatch), ops)
    assert [c[0] for c in ops.calls] == ["find_pr"]


def test_deliver_approve_switch_conflict_is_a_named_refusal(
    tmp_path: Path, monkeypatch
) -> None:
    """Терм. ревью #549 (recheck): `git switch` на ветку со своим коммитом
    отказал из-за правок дерева — RuntimeError с процедурой, не трейсбек."""

    class _Conflict(_ApproveOps):
        def rev_parse(self, target_dir: str, ref: str) -> str | None:
            return (
                "f" * 40
                if ref.endswith("-approve")
                else super().rev_parse(target_dir, ref)
            )

        def is_ancestor(self, target_dir: str, sha: str, ref: str) -> bool | None:
            return False

        def ensure_branch(self, target_dir: str, branch: str) -> None:
            raise subprocess.CalledProcessError(1, ["git", "switch", branch])

    target = _target(tmp_path)
    _stamped_tasks(target)
    with pytest.raises(RuntimeError, match="git switch spec/WS-alpha-7-tasks-approve"):
        task_bridge.deliver_approve(_approve_state(target, monkeypatch), _Conflict())


def test_deliver_approve_rerun_updates_existing_pr(tmp_path: Path, monkeypatch) -> None:
    """Приёмка PR #117, круги 1–2: при открытом PR ветки второй PR не
    создаётся, но свежий незакоммиченный approve-штамп ДОСТАВЛЯЕТСЯ —
    коммит и push идут в ту же ветку, а байты штампа не переписаны."""
    target = _target(tmp_path)
    _stamped_tasks(target, extra=["BEH-01"])
    before = (target / "spec/WS-alpha-7-tasks.md").read_bytes()
    ops = _ApproveOps(existing_pr=88)
    pr = task_bridge.deliver_approve(_approve_state(target, monkeypatch), ops)
    assert pr == 88
    names = [c[0] for c in ops.calls]
    assert names == ["find_pr", "ensure_branch", "commit_paths", "push_branch"]
    assert (target / "spec/WS-alpha-7-tasks.md").read_bytes() == before


def test_deliver_approve_runs_over_unapproved_dag(tmp_path: Path, monkeypatch) -> None:
    """Гейт §I12 на `--deliver-approve` НЕ стоит (минор ревью #191, круг 2).

    Контракт перечисляет гейтируемые пути поимённо — первая доставка,
    `--supersede`, `--replace-revision`; доставка штампа tasks-спеки узлов
    бандла не судит (допуск по статусу узла проверяет сам `spec approve`
    по профилю).

    Фикстура доводится до состояния, на котором гейт отказал бы
    ГАРАНТИРОВАННО: каждый узел DAG возвращён в `draft` со снятой
    подписью. Останься гейт на пути — тест падал бы RuntimeError'ом
    §I12; проходит он ровно потому, что предмета у гейта здесь нет.
    """
    target = _target(tmp_path)
    bundle = target / "workstreams/WS-alpha-7/spec"
    for fname, _ in task_bridge._dag_for(None):
        path = bundle / fname
        meta, body = split_frontmatter(path.read_text(encoding="utf-8"))
        meta["status"] = "draft"
        for key in ("approved_by", "approved_at", node_approval.SELF_HASH_KEY):
            meta.pop(key, None)
        path.write_text(join_frontmatter(meta, body), encoding="utf-8")
    _stamped_tasks(target)
    ops = _ApproveOps()
    pr = task_bridge.deliver_approve(_approve_state(target, monkeypatch), ops)
    assert pr == 77
    assert ("push_branch", "spec/WS-alpha-7-tasks-approve") in ops.calls


def test_deliver_approve_unstamped_refuses_before_ops(
    tmp_path: Path, monkeypatch
) -> None:
    """Штамп без профиля (устаревший пин) — отказ ДО ветки: отказ не должен
    оставлять в target созданную approve-ветку."""
    target = _target(tmp_path)
    _stamped_tasks(target, pin="1" * 40)
    ops = _ApproveOps()
    with pytest.raises(RuntimeError, match="--profile workstream"):
        task_bridge.deliver_approve(_approve_state(target, monkeypatch), ops)
    assert not ops.calls


def test_deliver_approve_legacy_mismatch_refuses_before_ops(
    tmp_path: Path, monkeypatch
) -> None:
    """Находка 1 финального ревью: `--legacy-bundle` с несовпадающим
    фактическим составом отказывает RuntimeError'ом по составу И до
    любых вызовов ops (find_pr/ensure_branch)."""
    target = _target(tmp_path)  # полный 5-узловой бандл (с decomposition)
    _stamped_tasks(target)
    ops = _ApproveOps()
    with pytest.raises(RuntimeError, match="does not match"):
        task_bridge.deliver_approve(
            _approve_state(target, monkeypatch),
            ops,
            legacy_bundle=3,
        )
    assert not ops.calls


def test_check_approved_missing_bundle_dir_names_configuration(
    tmp_path: Path,
) -> None:
    target = tmp_path / "alpha"
    target.mkdir()

    with pytest.raises(RuntimeError, match="no bundle directory") as failure:
        task_bridge.check_approved(
            str(target), "WS-alpha-7", "workstreams/WS-alpha-7/spec"
        )
    assert "bundle_dir in run.json" in str(failure.value)


def test_deliver_approve_missing_bundle_dir_refuses_before_ops(
    tmp_path: Path, monkeypatch
) -> None:
    target = tmp_path / "alpha"
    target.mkdir()
    ops = _ApproveOps()

    with pytest.raises(RuntimeError, match="no bundle directory") as failure:
        task_bridge.deliver_approve(_approve_state(target, monkeypatch), ops)
    assert "bundle_dir in run.json" in str(failure.value)
    assert not ops.calls


# --- stage-профиль spec-runner (devtools#386) --------------------------------


@pytest.mark.parametrize(
    ("legacy", "name", "anchor", "filename"),
    [
        (None, "workstream", "decomposition", "30-decomposition.md"),
        (5, "workstream", "decomposition", "30-decomposition.md"),
        (4, "workstream-legacy4", "design", "20-design.md"),
        (3, "workstream-legacy3", "behaviour-spec", "15-behaviour-spec.md"),
    ],
)
def test_stage_profile_declares_anchor_as_external_upstream(
    legacy, name, anchor, filename
) -> None:
    """Форма профиля — та, что прошла живой `spec approve tasks` на
    spec-runner 4.1.0 (devtools#386): якорь — внешняя стадия по пути с
    плейсхолдером `{ws}`, tasks — её единственный downstream."""
    import yaml

    rel, text = task_bridge.stage_profile(
        "WS-alpha-7", "workstreams/WS-alpha-7/spec", legacy
    )
    assert rel == f"spec/profiles/{name}.yaml"
    doc = yaml.safe_load(text)
    assert doc["name"] == name
    external, tasks = doc["stages"]
    assert external == {
        "name": anchor,
        "external": True,
        "path": f"workstreams/{{ws}}/spec/{filename}",
        "upstream": [],
    }
    assert tasks["name"] == "tasks"
    assert tasks["upstream"] == [anchor]
    assert f"--profile {name} " in task_bridge.approve_command("WS-alpha-7", legacy)


def test_stage_profile_refuses_non_default_bundle_dir() -> None:
    """Плейсхолдер `{ws}` выражает только `workstreams/<ws>/spec`: профиль,
    указывающий мимо бандла, хуже отказа."""
    with pytest.raises(RuntimeError, match="workstreams/\\{ws\\}/spec"):
        task_bridge.stage_profile("WS-alpha-7", "elsewhere/spec")


# --- группировка по файлу цели (@id:task-bridge-beh-grouping, урок 8) -------

SAME_FILE_MD = """\
---
spec_stage: behaviour-spec
status: draft
---
# Behaviour

#### BEH-01: Открытие ханка
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/core/test_osc.py::test_open`

#### BEH-02: Закрытие ханка
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/core/test_osc.py::test_close`

#### BEH-03: Продолжение разбора
`traces: [FR-02]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/core/test_osc.py::test_continue`

#### BEH-04: Ошибка декодирования
`traces: [FR-03]`
- **checked_by**: `status: planned` `kind: integration` `owner: qa` \
`target: tests/runtime/test_purity.py::test_decode`
"""


def test_featureless_scenarios_merge_by_target_file() -> None:
    """Урок 8 (WS-disputatio-57: 7/15 red-unverifiable): смежные
    бес-Feature сценарии одного файла цели — одна задача; pytest-селектор
    `::…` при сравнении отброшен."""
    scenarios = task_bridge.parse_behaviour(SAME_FILE_MD)
    text = task_bridge.render_tasks(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="b/15-behaviour-spec.md",
        scenarios=scenarios,
        generated_at="2026-09-03T12:00:00",
        design_blob="ab" * 20,
    )
    assert "### TASK-001: Открытие ханка (+2 смежных BEH)" in text
    assert "- [ ] реализовать BEH-01" in text
    assert "- [ ] реализовать BEH-02" in text
    assert "- [ ] реализовать BEH-03" in text
    assert "### TASK-002: Ошибка декодирования" in text
    assert "### TASK-003:" not in text


def test_nonconsecutive_same_file_merges_into_owner_task() -> None:
    """Ревью disputatio#86 (контракт workstream-setup: один task-owner на
    тест-файл): НЕсмежная группа с тем же файлом вливается в задачу
    первого вхождения — иначе поздняя задача не выполнит RED-фазу из-за
    byte-lock ранней (класс TASK-014/015 WS-57)."""
    md = (
        SAME_FILE_MD
        + """\

#### BEH-05: Снова про ханки
`traces: [FR-04]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/core/test_osc.py::test_again`
"""
    )
    scenarios = task_bridge.parse_behaviour(md)
    text = task_bridge.render_tasks(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="b/15-behaviour-spec.md",
        scenarios=scenarios,
        generated_at="2026-09-03T12:00:00",
        design_blob="ab" * 20,
    )
    assert "### TASK-001: Открытие ханка (+3 смежных BEH)" in text
    assert "- [ ] реализовать BEH-05" in text
    assert "### TASK-002: Ошибка декодирования" in text
    assert "### TASK-003:" not in text


def test_transitive_file_chain_shares_single_owner() -> None:
    """Транзитивность: группа с файлами {A,B} связывает последующих
    владельцев обоих файлов в одну задачу."""
    md = """\
---
spec_stage: behaviour-spec
status: draft
---
# Behaviour

#### BEH-01: База
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/test_a.py::t1`

#### BEH-02: Мост
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/test_b.py::t2`

#### BEH-03: Через мост к базе
`traces: [FR-02]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/test_a.py::t3`

#### BEH-04: Хвост второго файла
`traces: [FR-03]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/test_b.py::t4`
"""
    scenarios = task_bridge.parse_behaviour(md)
    text = task_bridge.render_tasks(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="b/15-behaviour-spec.md",
        scenarios=scenarios,
        generated_at="2026-09-03T12:00:00",
        design_blob="ab" * 20,
    )
    # BEH-01 (A) и BEH-03 (A) — один владелец; BEH-02 (B) — своя задача,
    # BEH-04 (B) вливается к ней
    assert "### TASK-001: База (+1 смежных BEH)" in text
    assert "### TASK-002: Мост (+1 смежных BEH)" in text
    assert "### TASK-003:" not in text


def test_featureless_does_not_merge_into_feature_group() -> None:
    """Feature-группировка владельца приоритетна: бес-Feature сценарий не
    вливается в Feature-группу даже при общем файле цели."""
    md = """\
---
spec_stage: behaviour-spec
status: draft
---
# Behaviour

## Feature: Каркас

#### BEH-01: Внутри Feature
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/test_a.py::test_one`

## Особые случаи

#### BEH-02: Вне Feature
`traces: [FR-02]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/test_a.py::test_two`
"""
    scenarios = task_bridge.parse_behaviour(md)
    text = task_bridge.render_tasks(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="b/15-behaviour-spec.md",
        scenarios=scenarios,
        generated_at="2026-09-03T12:00:00",
        design_blob="ab" * 20,
    )
    assert "### TASK-001: Каркас" in text
    assert "### TASK-002: Вне Feature" in text


def test_bridge_group_unions_two_existing_owners() -> None:
    """Приёмка PR #119 (minor): группа-«мост» с файлами {A, B} объединяет
    И уже разных владельцев A и B — у каждого файла ровно один владелец."""
    md = """\
---
spec_stage: behaviour-spec
status: draft
---
# Behaviour

#### BEH-01: Файл A
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/test_a.py::t1`

#### BEH-02: Файл B
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/test_b.py::t2`

#### BEH-03: Мост A
`traces: [FR-02]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/test_a.py::t3`

#### BEH-03: Мост B
`traces: [FR-02]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/test_b.py::t4`
"""
    scenarios = task_bridge.parse_behaviour(md)
    text = task_bridge.render_tasks(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="b/15-behaviour-spec.md",
        scenarios=scenarios,
        generated_at="2026-09-03T12:00:00",
        design_blob="ab" * 20,
    )
    assert "### TASK-001: Файл A (+3 смежных BEH)" in text
    assert "### TASK-002:" not in text


def test_render_deferred_without_reason_has_no_python_none() -> None:
    """Minor PR-ревью #145: deferred без reason: не рендерит литерал
    «None» в человеко-читаемую tasks-спеку (легаси/ручные бандлы, где S4
    не стоял на пути)."""
    from governance.task_bridge import _render_resolutions_section

    lines = _render_resolutions_section(
        "#### Q-07 · owner_role: architects · resolution: deferred\n"
    )
    joined = "\n".join(lines)
    assert "None" not in joined
    assert "Q-07" in joined and "не указана" in joined


# --- Task 8: render_tasks_dt — 1 DT = 1 задача, deliver на DT-пути --------

DT_BEHAVIOUR_MD = """\
---
spec_stage: behaviour-spec
status: draft
owner_role: product
---
# Behaviour

#### BEH-01: Первый
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: integration` `owner: qa` \
`target: tests/test_a.py`

#### BEH-02: Второй
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: integration` `owner: qa` \
`target: tests/test_a.py`

#### BEH-03: Третий
`traces: [FR-02]`
- **checked_by**: `status: planned` `kind: e2e` `owner: qa` \
`target: tests/test_c.py`
"""

DT_TWO_MD = """\
#### DT-01: Ядро · type: implement · owner: dev
scenarios: [BEH-01, BEH-02]
depends_on: []
parallel_group: core

Реализовать ядро.

#### DT-02: Расширение · type: implement · owner: dev
scenarios: [BEH-03]
depends_on: [DT-01]
parallel_group: core
"""


def test_render_dt_one_task_per_dt_with_bindings_and_edges() -> None:
    """DT-01 (BEH-01+BEH-02, group core), DT-02 (BEH-03, depends_on
    [DT-01]) ⇒ ровно TASK-001, TASK-002; TASK-001 несёт оба BEH и биндинг
    группы; TASK-002 несёт Depends on; DT-01 (без depends_on) — БЕЗ
    искусственной цепочки."""
    scenarios = task_bridge.parse_behaviour(DT_BEHAVIOUR_MD)
    dt_tasks, findings = decomposition_guard.parse_dt_tasks(DT_TWO_MD)
    assert findings == []
    text = task_bridge.render_tasks_dt(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="workstreams/WS-x-1/spec/30-decomposition.md",
        scenarios=scenarios,
        dt_tasks=dt_tasks,
        generated_at="2026-09-05T12:00:00",
        anchor_blob="ab" * 20,
    )
    assert "### TASK-001: Ядро" in text
    assert "### TASK-002: Расширение" in text
    assert "### TASK-003:" not in text
    assert "- [ ] реализовать BEH-01: Первый" in text
    assert "- [ ] реализовать BEH-02: Второй" in text
    assert (
        "проверка группы: tests/test_a.py (kind: integration) зелёные "
        "на BEH-01, BEH-02" in text
    )
    assert "**Depends on:** [TASK-001]" in text
    task1_block = text.split("### TASK-001:")[1].split("### TASK-002:")[0]
    assert "Depends on" not in task1_block


DT_WAIVED_MD = """\
#### DT-01: Ядро · type: implement · owner: dev
scenarios: [BEH-01, BEH-02]
depends_on: []
parallel_group: core

Реализовать ядро.

#### DT-02: Характеризация · type: implement · owner: qa
scenarios: [BEH-03]
depends_on: [DT-01]
parallel_group: regression
tdd_waiver: characterisation · sanction: batch-approve-2026-09-09
negative_control: tests/test_c.py::test_third_survives_mutant

Проза DT, которая до исполнителя НЕ доезжает.
"""


def _render_waived() -> str:
    scenarios = task_bridge.parse_behaviour(DT_BEHAVIOUR_MD)
    dt_tasks, findings = decomposition_guard.parse_dt_tasks(DT_WAIVED_MD)
    assert findings == []
    return task_bridge.render_tasks_dt(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="workstreams/WS-x-1/spec/30-decomposition.md",
        scenarios=scenarios,
        dt_tasks=dt_tasks,
        generated_at="2026-09-05T12:00:00",
        anchor_blob="ab" * 20,
    )


def test_waived_dt_renders_standard_mode_and_carries_all_conditions() -> None:
    """Проекция waiver'а: режим и пункт с ПОЛНЫМ составом условий.

    Состав утверждается РАВЕНСТВОМ множества условий, а не вхождением
    подстрок: вхождение — утверждение о минимуме, оно не проваливается
    от потерянного условия, если проверять по одному, и не проваливается
    от лишнего никогда. Waiver принимается целиком либо не принимается,
    поэтому проверять его состав минимумом нельзя.

    Условия сверяются с ЕДИНСТВЕННЫМ их местом (`WAIVER_CONDITIONS`), а
    не с копией, выписанной в тесте: копия разошлась бы с бандлом молча —
    тест зеленел бы, печатая устаревшее.
    """
    text = _render_waived()
    waived = text.split("### TASK-002:")[1]
    plain = text.split("### TASK-001:")[1].split("### TASK-002:")[0]

    assert "**Mode:** standard" in waived
    assert "**Mode:**" not in plain, "санкция адресна, а не на воркстрим"

    item = next(
        line for line in waived.splitlines() if line.startswith("- [ ] TDD-waiver")
    )
    assert "класс characterisation" in item
    assert "санкция batch-approve-2026-09-09" in item
    printed = {part.strip() for part in item.split("условия класса:", 1)[1].split(";")}
    assert printed == set(decomposition_guard.WAIVER_CONDITIONS["characterisation"])
    assert (
        len(
            [
                line
                for line in waived.splitlines()
                if line.startswith("- [ ] TDD-waiver")
            ]
        )
        == 1
    ), "waiver принимается целиком — пункт один, а не пять"


DT_TWO_WAIVED_MD = """\
#### DT-01: Ядро · type: implement · owner: dev
scenarios: [BEH-01]
depends_on: []
parallel_group: core

Реализовать ядро.

#### DT-02: Характеризация раз · type: implement · owner: qa
scenarios: [BEH-02]
depends_on: [DT-01]
parallel_group: regression
tdd_waiver: characterisation · sanction: batch-approve-2026-09-09
negative_control: tests/test_a.py::test_second

Проза.

#### DT-03: Характеризация два · type: implement · owner: qa
scenarios: [BEH-03]
depends_on: [DT-01]
parallel_group: regression
tdd_waiver: characterisation · sanction: batch-approve-2026-09-09
negative_control: tests/test_c.py::test_third

Проза.
"""


def test_waiver_items_of_one_batch_sanction_survive_supersede() -> None:
    """Пункт waiver'а уникален по построению — иначе `[x]` теряется.

    Batch-санкция ПО ЗАМЫСЛУ покрывает несколько DT, поэтому класс и
    санкция у них совпадают: совпадение штатно, а не краевой случай.
    Без `dt_id` пункты выходили бы побайтово одинаковыми, перенос
    состояния §I11 выбросил бы их как неуникальные с обеих сторон
    (`marked & _unique(...)`), и при переиздании отметка терялась бы у
    ВСЕХ — притом что `DONE` самой задачи переносится. Получалась бы
    DONE-задача с неотмеченным waiver-пунктом, то есть потерянный
    единственный durable-след условия про negative control (до
    spec-runner#428 гейта на него не было вовсе).

    Фикстура с ОДНИМ waived DT этого не видит по построению — та же
    слепота формы, что уже стоила нам круга.
    """
    scenarios = task_bridge.parse_behaviour(DT_BEHAVIOUR_MD)
    dt_tasks, findings = decomposition_guard.parse_dt_tasks(DT_TWO_WAIVED_MD)
    assert findings == []
    rendered = task_bridge.render_tasks_dt(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="workstreams/WS-x-1/spec/30-decomposition.md",
        scenarios=scenarios,
        dt_tasks=dt_tasks,
        generated_at="2026-09-05T12:00:00",
        anchor_blob="ab" * 20,
    )
    items = [
        line for line in rendered.splitlines() if line.startswith("- [ ] TDD-waiver")
    ]
    assert len(items) == 2
    assert len(set(items)) == 2, "пункты двух DT побайтово совпали"

    # Оператор отметил оба пункта и довёл обе задачи; переиздание обязано
    # перенести ОБЕ отметки, а не выбросить их как неуникальные.
    delivered = rendered.replace("- [ ] TDD-waiver", "- [x] TDD-waiver")
    carried = task_bridge._carry_execution_state(rendered, delivered)
    assert carried.count("- [x] TDD-waiver") == 2, (
        "отметка waiver-пункта потеряна при переиздании"
    )


def test_waived_task_carries_the_machine_readable_marker() -> None:
    """Форма маркера — БЕЗУСЛОВНО, в нашем дереве.

    Зонд к соседу (ниже) проверяет стык честнее, но в обязательном CI он
    пропускается: раннер чекаутит только devtools, окружения spec-runner
    там нет и не будет. Значит зонд молчит — а молчание в обязательном
    прогоне и есть то, от чего он сам же и защищает. Оставь его
    единственным покрытием, и сломанный разделитель, потерянный пробел
    или удалённый `lines.append` уехали бы в master зелёными, а на той
    стороне задача получила бы `standard` без durable-записи санкции.

    Поэтому форма утверждается здесь, точным текстом и без соседа; зонд —
    СВЕРХ этого, как локальное усиление.
    """
    waived = _render_waived().split("### TASK-002:")[1]
    plain = _render_waived().split("### TASK-001:")[1].split("### TASK-002:")[0]

    assert (
        "**TDD-waiver:** characterisation · sanction: batch-approve-2026-09-09"
        in waived
    )
    # Ровно одна строка маркера, и ни одной у задачи без санкции: маркер
    # адресен так же, как режим.
    assert (
        len(
            [line for line in waived.splitlines() if line.startswith("**TDD-waiver:**")]
        )
        == 1
    )
    assert "**TDD-waiver:**" not in plain


def test_waived_task_carries_negative_control_marker_and_obligation() -> None:
    """devtools#336: waived-задача несёт `**Negative-control:**` и пункт.

    spec-runner ≥ 3.0.0 отказывает waived-задаче без этой строки до
    платного вызова. Путь патча — канонический и ВЫВОДИТСЯ мостом из
    номера задачи (DT номера не знает), в подкаталоге воркстрима:
    TASK-ID уникален только внутри одной tasks-спеки, а в репо их
    несколько, и плоский `spec/negative-controls/TASK-002.patch` двух
    воркстримов перетирал бы друг друга. Селектор — из объявления DT,
    не из догадки.

    Пункт чек-листа несёт то же самое словами: промпт исполнителя у
    соседа строится из чек-листа, meta-строку он не читает — без пункта
    исполнитель не узнал бы, куда положить патч.
    """
    text = _render_waived()
    waived = text.split("### TASK-002:")[1]
    plain = text.split("### TASK-001:")[1].split("### TASK-002:")[0]

    marker = (
        "**Negative-control:** spec/negative-controls/WS-x-1/TASK-002.patch"
        " :: tests/test_c.py::test_third_survives_mutant"
    )
    assert marker in waived
    assert (
        len(
            [
                line
                for line in waived.splitlines()
                if line.startswith("**Negative-control:**")
            ]
        )
        == 1
    )
    assert "**Negative-control:**" not in plain

    item = next(
        line for line in waived.splitlines() if line.startswith("- [ ] TDD-waiver")
    )
    head = item.split("условия класса:", 1)[0]
    assert "spec/negative-controls/WS-x-1/TASK-002.patch" in head
    assert "tests/test_c.py::test_third_survives_mutant" in head


#: Зонд, исполняемый интерпретатором СОСЕДА: разбирает наш рендер его
#: парсером и прогоняет через его же резолвер. Держится строкой, а не
#: файлом в их дереве, — сосед read-only, и тест не вправе в нём ничего
#: создавать.
_SPEC_RUNNER_PROBE = (
    "import json, sys\n"
    "from pathlib import Path\n"
    "from spec_runner.task import parse_tasks\n"
    "from spec_runner.config import ExecutorConfig\n"
    "tasks = {t.id: t for t in parse_tasks(Path(sys.argv[1]))}\n"
    "config = ExecutorConfig(project_root=Path('.'), execution_mode='tdd')\n"
    "out = {}\n"
    "for tid, task in tasks.items():\n"
    "    applied = config.resolve_waiver(task)\n"
    "    out[tid] = {\n"
    "        'mode': task.execution_mode,\n"
    "        'raw': task.tdd_waiver,\n"
    "        'class': applied.node_class if applied else None,\n"
    "        'sanction': applied.sanction if applied else None,\n"
    "        'control': (\n"
    "            [str(task.negative_control.patch), task.negative_control.selector]\n"
    "            if getattr(task, 'negative_control', None) else None\n"
    "        ),\n"
    "        'control_error': getattr(task, 'negative_control_error', None),\n"
    "    }\n"
    "print(json.dumps(out))\n"
)

_SPEC_RUNNER_PROBE_ENV = "DEVTOOLS_LIVE_SPEC_RUNNER_PROBE"
_SPEC_RUNNER_PROBE_TIMEOUT = 15


def _live_spec_runner_probe_enabled() -> bool:
    return os.environ.get(_SPEC_RUNNER_PROBE_ENV) == "1"


def _run_spec_runner_probe(argv: list[str], **kwargs):
    """Run an explicitly enabled neighbour probe with a hard time bound."""

    return subprocess.run(
        argv,
        timeout=_SPEC_RUNNER_PROBE_TIMEOUT,
        **kwargs,
        check=False,
    )


def test_live_spec_runner_probe_is_explicit_opt_in(monkeypatch) -> None:
    monkeypatch.delenv(_SPEC_RUNNER_PROBE_ENV, raising=False)
    assert _live_spec_runner_probe_enabled() is False
    monkeypatch.setenv(_SPEC_RUNNER_PROBE_ENV, "1")
    assert _live_spec_runner_probe_enabled() is True
    monkeypatch.setenv(_SPEC_RUNNER_PROBE_ENV, "true")
    assert _live_spec_runner_probe_enabled() is False


def test_spec_runner_probe_wrapper_sets_hard_timeout(monkeypatch) -> None:
    captured = {}
    completed = object()

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        captured.update(kwargs)
        return completed

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert _run_spec_runner_probe(["neighbour-python", "-c", "pass"]) is completed
    assert captured["timeout"] == _SPEC_RUNNER_PROBE_TIMEOUT


def _parse_with_spec_runner(text: str):
    """Разобрать наш рендер ПАРСЕРОМ СОСЕДА и вернуть его вывод, либо None.

    Запуск — в ЕГО интерпретаторе, отдельным процессом: у соседа свои
    зависимости, и тянуть их в наше окружение ради теста значило бы
    связать проекты рантаймом. Дерево spec-runner не трогается вовсе —
    только чтение установленного пакета и временный файл в tmp.

    Вызывается только при явном ``DEVTOOLS_LIVE_SPEC_RUNNER_PROBE=1``.
    None — окружения нет; тест на нём ПРОПУСКАЕТСЯ, а не зеленеет:
    «не проверено» и «проверено» обязаны различаться. Каждый subprocess
    ограничен общим timeout, поэтому зависший сосед не вешает наш suite.
    """
    import json
    import tempfile

    interpreter = (
        Path(__file__).resolve().parents[2] / "spec-runner" / ".venv" / "bin" / "python"
    )
    if not interpreter.exists():
        return None
    # Наличие ОКРУЖЕНИЯ устанавливается отдельно от исхода разбора, и это
    # не формальность: первая редакция возвращала None на любом ненулевом
    # коде, поэтому расхождение грамматик — то самое, ради чего тест
    # заведён — приходило как «окружения нет» и тест ПРОПУСКАЛСЯ.
    # Мутация разделителя это и показала: skip вместо failed. Молчание
    # обязано означать одно: соседа тут нет.
    # Детект по ВЫЗЫВАЕМЫМ СИМВОЛАМ, а не по импорту модулей: сосед
    # старше spec-runner#430 импортируется прекрасно, а `resolve_waiver`
    # у него нет — зонд упал бы с AttributeError, и «стык разошёлся»
    # объявлялось бы там, где на деле перекос версий. На машине флота с
    # необновлённым соседом это красило бы devtools-прогон, и правкой
    # devtools не чинилось бы.
    #
    # Красное — только за разбор; версия соседа — причина пропуска.
    available = _run_spec_runner_probe(
        [
            str(interpreter),
            "-c",
            (
                "from spec_runner.task import parse_tasks\n"
                "from spec_runner.config import ExecutorConfig\n"
                "assert hasattr(ExecutorConfig, 'resolve_waiver')\n"
            ),
        ],
        capture_output=True,
    )
    if available.returncode != 0:
        return None
    with tempfile.NamedTemporaryFile(
        "w", suffix=".md", encoding="utf-8", delete=False
    ) as handle:
        handle.write(text)
        path = Path(handle.name)
    try:
        done = _run_spec_runner_probe(
            [str(interpreter), "-c", _SPEC_RUNNER_PROBE, str(path)],
            capture_output=True,
            text=True,
        )
    finally:
        path.unlink()
    # Окружение есть, а разбор не удался — это РАСХОЖДЕНИЕ, а не отсутствие
    # соседа: поднимаем, показывая его stderr.
    assert done.returncode == 0, (
        "spec-runner не разобрал наш рендер — стык разошёлся:\n"
        + (done.stderr or "")[-2000:]
    )
    return json.loads(done.stdout)


def test_rendered_marker_is_read_back_by_the_spec_runner_parser() -> None:
    """Сквозной тест: сгенерированную спеку разбирает САМ spec-runner.

    Это явный opt-in integration probe, не зависимость обычного pytest.
    Без него у нас два регекспа, написанных по памяти друг о друге: наш
    рендер и `spec_runner.task.TDD_WAIVER`. Разойтись они могут молча —
    каждая сторона зелена на своих фикстурах, — и обнаружилось бы это
    прогоном, то есть деньгами. Здесь проверяется СТЫК: разбор строки И
    то, что разобранное проходит закрытый словарь класса и грамматику
    санкции соседа.
    """
    if not _live_spec_runner_probe_enabled():
        pytest.skip(f"set {_SPEC_RUNNER_PROBE_ENV}=1 to run neighbour probe")
    parsed = _parse_with_spec_runner(_render_waived())
    if parsed is None:
        pytest.skip(
            "spec-runner недоступен либо старше #430 (нет resolve_waiver) — "
            "стык не проверен"
        )

    assert parsed["TASK-002"] == {
        "mode": "standard",
        "raw": "characterisation · sanction: batch-approve-2026-09-09",
        "class": "characterisation",
        "sanction": "batch-approve-2026-09-09",
        # devtools#336: сосед ≥ 3.0.0 читает и контроль — путь и селектор
        # раздельно, без ошибки разбора.
        "control": [
            "spec/negative-controls/WS-x-1/TASK-002.patch",
            "tests/test_c.py::test_third_survives_mutant",
        ],
        "control_error": None,
    }
    # Половина «адресность»: у обычной задачи сосед не видит ни режима,
    # ни маркера — обычный `standard` там остаётся нетронутым.
    assert parsed["TASK-001"]["raw"] is None
    assert parsed["TASK-001"]["class"] is None


_SPEC_RUNNER_SELECTOR_PROBE = (
    "import json, sys\n"
    "from pathlib import Path\n"
    "from spec_runner.tdd_runners import (\n"
    "  ADAPTERS, SelectorRefusal, parse_group_element,\n"
    ")\n"
    "root = Path(sys.argv[1])\n"
    "forms = {\n"
    "  'test_file': 'tests/test_a.py',\n"
    "  'directory': 'tests',\n"
    "  'glob': 'tests/test_*.py',\n"
    "  'non_test': 'docs/manual.md',\n"
    "}\n"
    "out = {}\n"
    "for name, adapter in ADAPTERS.items():\n"
    "  results = {}\n"
    "  for label, raw in forms.items():\n"
    "    result = parse_group_element(adapter, raw, root)\n"
    "    results[label] = {\n"
    "      'accepted': not isinstance(result, SelectorRefusal),\n"
    "      'code': result.code if isinstance(result, SelectorRefusal) else None,\n"
    "      'locator': type(result.locator).__name__\n"
    "        if not isinstance(result, SelectorRefusal) else None,\n"
    "    }\n"
    "  out[name] = {\n"
    "    'supports_file_targets': adapter.supports_file_targets,\n"
    "    'forms': results,\n"
    "  }\n"
    "print(json.dumps(out))\n"
)


def _probe_spec_runner_selector_dictionary():
    """Opt-in read of the neighbour adapter dictionary, or return None."""

    import json
    import tempfile

    interpreter = (
        Path(__file__).resolve().parents[2] / "spec-runner" / ".venv" / "bin" / "python"
    )
    if not interpreter.exists():
        return None
    available = _run_spec_runner_probe(
        [
            str(interpreter),
            "-c",
            (
                "from spec_runner.tdd_runners import ADAPTERS, parse_group_element\n"
                "assert all(hasattr(a, 'supports_file_targets') "
                "for a in ADAPTERS.values())\n"
            ),
        ],
        capture_output=True,
    )
    if available.returncode != 0:
        return None
    with tempfile.TemporaryDirectory() as raw_root:
        root = Path(raw_root)
        (root / "tests").mkdir()
        (root / "tests/test_a.py").write_text(
            "def test_a():\n    pass\n", encoding="utf-8"
        )
        (root / "docs").mkdir()
        (root / "docs/manual.md").write_text("manual\n", encoding="utf-8")
        done = _run_spec_runner_probe(
            [str(interpreter), "-c", _SPEC_RUNNER_SELECTOR_PROBE, str(root)],
            capture_output=True,
            text=True,
        )
    assert done.returncode == 0, (
        "spec-runner selector dictionary probe failed:\n" + (done.stderr or "")[-2000:]
    )
    return json.loads(done.stdout)


def test_vendored_selector_policy_matches_spec_runner_dictionary() -> None:
    """Opt-in cross-repo probe for the accepted devtools#201 boundary."""

    from governance.spec_runner_contract import SELECTOR_POLICIES

    if not _live_spec_runner_probe_enabled():
        pytest.skip(f"set {_SPEC_RUNNER_PROBE_ENV}=1 to run neighbour probe")
    observed = _probe_spec_runner_selector_dictionary()
    if observed is None:
        pytest.skip(
            "spec-runner with file-target dictionary is unavailable — "
            "cross-repo boundary not checked"
        )

    assert set(SELECTOR_POLICIES) == set(observed)
    for name, policy in SELECTOR_POLICIES.items():
        assert observed[name]["supports_file_targets"] is (policy.supports_file_targets)
    assert observed["pytest"]["forms"] == {
        "test_file": {"accepted": True, "code": None, "locator": "FileTarget"},
        "directory": {"accepted": False, "code": "directory", "locator": None},
        "glob": {"accepted": False, "code": "glob_pattern", "locator": None},
        "non_test": {
            "accepted": False,
            "code": "not_discoverable",
            "locator": None,
        },
    }
    assert observed["exunit"]["forms"]["test_file"] == {
        "accepted": False,
        "code": "file_target_unsupported",
        "locator": None,
    }


def test_waived_task_points_its_source_at_the_declaration() -> None:
    """`Source:` ведёт на DT — то есть на само объявление.

    Без этого санкция перестаёт быть адресуемой: исполнитель видит
    снятый RED и не может дойти до того, кто и на каком основании его
    снял. Проверяется вместе с режимом намеренно — порознь «режим есть»
    и «источник есть» зеленели бы по отдельности при разорванной связи.
    """
    waived = _render_waived().split("### TASK-002:")[1]
    assert "Source: workstreams/WS-x-1/spec/30-decomposition.md#DT-02" in waived
    assert "**Mode:** standard" in waived


def test_render_dt_frontmatter_traces_decomposition_from_birth() -> None:
    """Рендер (не approve!) сразу пишет traces_to: [decomposition] и
    upstream_hashes: {decomposition: "<blob 30-decomposition.md>"}."""
    scenarios = task_bridge.parse_behaviour(DT_BEHAVIOUR_MD)
    dt_tasks, _ = decomposition_guard.parse_dt_tasks(DT_TWO_MD)
    text = task_bridge.render_tasks_dt(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="workstreams/WS-x-1/spec/30-decomposition.md",
        scenarios=scenarios,
        dt_tasks=dt_tasks,
        generated_at="2026-09-05T12:00:00",
        anchor_blob="cd" * 20,
    )
    meta, _body = task_bridge.split_frontmatter(text)
    assert meta["traces_to"] == ["decomposition"]
    assert meta["upstream_hashes"] == {"decomposition": "cd" * 20}


def test_render_dt_without_pin_omits_upstream_hashes() -> None:
    """`anchor_blob=None` — черновик без пина (#467): ключа нет вовсе, а
    не пустое отображение (DEC-008: «absent, never empty»)."""
    text = task_bridge.render_tasks_dt(
        ws_id="WS-alpha-7",
        subject="s",
        bundle_path="workstreams/WS-alpha-7/spec/30-decomposition.md",
        scenarios=[],
        dt_tasks=[],
        generated_at="2026-09-28T00:00:00+04:00",
        anchor_blob=None,
    )
    meta, _ = task_bridge.split_frontmatter(text)
    assert meta["traces_to"] == ["decomposition"]
    assert "upstream_hashes" not in meta
    assert "upstream_hashes" not in text


VERIFY_DT_MD = """\
#### DT-01: Проверка · type: verify · owner: qa
scenarios: [BEH-01]
depends_on: [DT-02]
delivered_by: [DT-02]
parallel_group: core

#### DT-02: Реализация · type: implement · owner: dev
scenarios: [BEH-02]
depends_on: []
parallel_group: core
"""


def test_verify_dt_renders_with_verify_first_mode() -> None:
    """verify-first доставлен (spec-runner#367 закрыт): DT с type: verify
    рендерится задачей с `**Mode:** verify_first` и `**Verifies:**` из
    checked_by-целей сценариев — spec-runner начнёт её живым прогоном
    группы. Fail-closed отказ эпохи блокера снят
    (@id:decomposition-verify-first-unblock)."""
    scenarios = task_bridge.parse_behaviour(DT_BEHAVIOUR_MD)
    dt_tasks, _ = decomposition_guard.parse_dt_tasks(VERIFY_DT_MD)
    text = task_bridge.render_tasks_dt(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="b/30-decomposition.md",
        scenarios=scenarios,
        dt_tasks=dt_tasks,
        generated_at="2026-09-05T12:00:00",
        anchor_blob="ab" * 20,
    )
    verify_block = text.split("### TASK-001:")[1].split("### TASK-002:")[0]
    assert "**Mode:** verify_first" in verify_block
    assert "**Verifies:** tests/test_a.py" in verify_block
    assert "Проверить сценарии BEH-01" in verify_block
    assert "- [ ] проверить BEH-01" in verify_block
    assert "реализовать BEH-01" not in verify_block
    # implement-задача режим не несёт
    implement_block = text.split("### TASK-002:")[1]
    assert "**Mode:**" not in implement_block
    assert "Реализовать сценарии BEH-02" in implement_block


def test_verify_dt_renders_union_of_checked_by_and_verifies() -> None:
    """Major ревью PR #161, round 6 (контракт владельца): verify-DT
    ВЛАДЕЕТ своими checked_by-целями (scenarios) И НАБЛЮДАЕТ файлы из
    verifies — **Verifies:** обязана нести ОБЕ группы (объединение,
    дедуп), иначе собственный тест-файл DT молча выпадает из verify_first-
    прогона, хотя чек-лист той же задачи требует его зелёным. Порядок
    детерминирован: СНАЧАЛА собственные checked_by-цели (порядок
    scenarios), ПОТОМ verifies (порядок объявления)."""
    scenarios = task_bridge.parse_behaviour(DT_BEHAVIOUR_MD)
    dt = (
        "#### DT-01: Наблюдение · type: verify · owner: qa\n"
        "scenarios: [BEH-01]\ndepends_on: []\n"
        "delivered_by: []\nparallel_group: solo\n"
        "verifies:\n"
        "  - tests/test_z.py\n"
        "  - tests/test_y.py\n"
        "  - tests/test_z.py\n"
    )
    dt_tasks, findings = decomposition_guard.parse_dt_tasks(dt)
    assert findings == []
    text = task_bridge.render_tasks_dt(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="b/30-decomposition.md",
        scenarios=scenarios,
        dt_tasks=dt_tasks,
        generated_at="2026-09-05T12:00:00",
        anchor_blob="ab" * 20,
    )
    # tests/test_a.py — собственная checked_by-цель BEH-01 (DT_BEHAVIOUR_MD)
    # — ОБЯЗАНА присутствовать, идёт ПЕРВОЙ; verifies — следом, в порядке
    # объявления, с дедупом повторного tests/test_z.py.
    assert "**Verifies:** tests/test_a.py, tests/test_z.py, tests/test_y.py" in text


def test_verify_dt_union_dedups_by_full_selector_not_by_file() -> None:
    """Major ревью PR #161, round 11 — откат round-8/9 «дедупа по файлу»
    (major-регресс, признан ошибкой владельца): дедуп union'а обязан
    идти ПО ПОЛНОЙ СТРОКЕ селектора. checked_by-цель сценария несёт
    полный pytest-селектор (tests/test_a.py::test_five); verifies
    объявляет тот же файл ГОЛЫМ путём — это РАЗНАЯ строка, ОБЕ остаются
    в **Verifies:** (spec-runner резолвит пересечение сам); срез `::`
    для сверки владения — дело только гарда, не рендера."""
    scenarios = task_bridge.parse_behaviour(
        "#### BEH-05: Пять\n`traces: [FR-01]`\n"
        "**checked_by** `kind: integration` "
        "`target: tests/test_a.py::test_five`\n\n"
        "#### BEH-06: Шесть\n`traces: [FR-01]`\n"
        "**checked_by** `kind: integration` "
        "`target: tests/test_b.py::test_six`\n"
    )
    dt = (
        "#### DT-14: Наблюдение · type: verify · owner: qa\n"
        "scenarios: [BEH-05]\ndepends_on: []\n"
        "delivered_by: []\nparallel_group: solo\n"
        "verifies:\n  - tests/test_a.py\n  - tests/test_b.py\n"
    )
    dt_tasks, findings = decomposition_guard.parse_dt_tasks(dt)
    assert findings == []
    text = task_bridge.render_tasks_dt(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="b/30-decomposition.md",
        scenarios=scenarios,
        dt_tasks=dt_tasks,
        generated_at="2026-09-05T12:00:00",
        anchor_blob="ab" * 20,
    )
    assert (
        "**Verifies:** tests/test_a.py::test_five, tests/test_a.py, "
        "tests/test_b.py" in text
    )


def test_verify_dt_union_keeps_both_selectors_of_own_scenarios_sharing_a_file() -> None:
    """Major ревью PR #161, round 11 (регресс, введённый round-8/9
    «дедупом по файлу»): single-owner (decomposition_guard) требует, чтобы
    ДВА сценария в ОДНОМ файле с РАЗНЫМИ селекторами принадлежали ОДНОЙ
    задаче (форма SHARED_FILE_BEHAVIOUR_MD — уже прожита в
    test_dt_path_skips_merge_featureless). Для verify-DT с такими двумя
    сценариями чек-лист требует ОБА селектора зелёными — **Verifies:**
    обязана нести оба, дедуп по файлу молча ронял бы второй."""
    scenarios = task_bridge.parse_behaviour(
        "#### BEH-01: Один\n`traces: [FR-01]`\n"
        "**checked_by** `kind: atp` `target: tests/test_shared.py::t1`\n\n"
        "#### BEH-02: Два\n`traces: [FR-01]`\n"
        "**checked_by** `kind: atp` `target: tests/test_shared.py::t2`\n"
    )
    dt_verify = (
        "#### DT-02: A · type: verify · owner: qa\n"
        "scenarios: [BEH-01, BEH-02]\ndepends_on: []\n"
        "delivered_by: []\nparallel_group: solo\n"
    )
    dt_tasks_verify, findings_verify = decomposition_guard.parse_dt_tasks(dt_verify)
    assert findings_verify == []
    text = task_bridge.render_tasks_dt(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="b/30-decomposition.md",
        scenarios=scenarios,
        dt_tasks=dt_tasks_verify,
        generated_at="2026-09-05T12:00:00",
        anchor_blob="ab" * 20,
    )
    assert "**Verifies:** tests/test_shared.py::t1, tests/test_shared.py::t2" in text


def test_verify_dt_excludes_manual_checked_by_targets_from_declared_group() -> None:
    """A manual document stays in the checklist, never in Verifies."""

    scenarios = task_bridge.parse_behaviour(
        "#### BEH-01: Документ\n`traces: [FR-01]`\n"
        "**checked_by** `kind: manual` `target: docs/manual.md`\n\n"
        "#### BEH-02: Автотест\n`traces: [FR-01]`\n"
        "**checked_by** `kind: integration` `target: tests/test_auto.py`\n"
    )
    dt = (
        "#### DT-01: Проверка · type: verify · owner: qa\n"
        "scenarios: [BEH-01, BEH-02]\ndepends_on: []\n"
        "delivered_by: []\nparallel_group: solo\n"
        "verifies: [docs/manual.md, tests/test_auto.py]\n"
    )
    dt_tasks, findings = decomposition_guard.parse_dt_tasks(dt)
    assert findings == []

    text = task_bridge.render_tasks_dt(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="b/30-decomposition.md",
        scenarios=scenarios,
        dt_tasks=dt_tasks,
        generated_at="2026-09-13T12:00:00",
        anchor_blob="ab" * 20,
    )

    verifies = next(
        line for line in text.splitlines() if line.startswith("**Verifies:**")
    )
    assert verifies == "**Verifies:** tests/test_auto.py"
    assert "docs/manual.md (kind: manual)" in text


_RUN_C_MANUAL_BEH = (
    "#### BEH-01: Автотест\n`traces: [FR-01]`\n"
    "**checked_by** `kind: pytest` `target: tests/test_cli.py::test_check`\n\n"
    "#### BEH-29: Приёмка пользователем\n`traces: [NFR-10]`\n"
    "**checked_by** `kind: manual` `target: docs/acceptance/manual-acceptance.md`\n\n"
    "#### BEH-30: Читаемость вывода\n`traces: [NFR-12]`\n"
    "**checked_by** `kind: manual` "
    "`target: docs/acceptance/manual-output-readability.md`\n"
)


def _render_run_c(scenarios_line: str, lang: str = "ru") -> str:
    dt = (
        "#### DT-12: Чеклисты · type: implement · owner: dev\n"
        f"scenarios: [{scenarios_line}]\ndepends_on: []\n"
        "parallel_group: solo\n"
    )
    dt_tasks, findings = decomposition_guard.parse_dt_tasks(dt)
    assert findings == []
    return task_bridge.render_tasks_dt(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="b/30-decomposition.md",
        scenarios=task_bridge.parse_behaviour(_RUN_C_MANUAL_BEH),
        dt_tasks=dt_tasks,
        generated_at="2026-11-26T12:00:00",
        anchor_blob="ab" * 20,
        lang=lang,
    )


def _check_items(text: str) -> list[str]:
    return [
        line
        for line in text.splitlines()
        if line.startswith(("- [ ] проверка группы", "- [ ] ручная проверка"))
        or line.startswith(("- [ ] group check", "- [ ] manual check"))
    ]


def test_manual_only_dt_does_not_require_green_documents() -> None:
    """devtools#840, прогон C TASK-012: у DT только manual-сценарии. Пункт
    «…(kind: manual) зелёные» агент закрыть не может — зеленеет ручная
    проверка подписью человека. Пункт требует написать документ, а
    прохождение отдаёт ручным проверкам конца прогона."""
    [item] = _check_items(_render_run_c("BEH-29, BEH-30"))
    assert "зелён" not in item
    assert "docs/acceptance/manual-acceptance.md (kind: manual)" in item
    assert "docs/acceptance/manual-output-readability.md (kind: manual)" in item
    assert "BEH-29, BEH-30" in item
    assert "человек" in item


def test_mixed_group_keeps_executable_green_and_manual_written() -> None:
    """Смешанная группа: исполняемая цель — «зелёные», manual — отдельно."""
    items = _check_items(_render_run_c("BEH-01, BEH-29"))
    assert len(items) == 2
    assert items[0] == (
        "- [ ] проверка группы: tests/test_cli.py::test_check (kind: pytest) "
        "зелёные на BEH-01"
    )
    assert "docs/acceptance/manual-acceptance.md (kind: manual)" in items[1]
    assert "зелён" not in items[1] and "BEH-01" not in items[1]


def test_manual_only_dt_in_english() -> None:
    [item] = _check_items(_render_run_c("BEH-29, BEH-30", lang="en"))
    assert item.startswith("- [ ] manual check: ")
    assert "green" not in item and "a human" in item


def test_legacy_render_manual_group_does_not_require_green() -> None:
    """Легаси-рендер (без декомпозиции) — тот же класс, тот же пункт."""
    text = task_bridge.render_tasks(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="b/15-behaviour-spec.md",
        scenarios=task_bridge.parse_behaviour(
            "#### BEH-04: Документация\n`traces: [FR-04]`\n"
            "**checked_by** `kind: manual` `target: docs/usage.md`\n"
        ),
        generated_at="2026-11-26T12:00:00",
        design_blob="ab" * 20,
    )
    [item] = _check_items(text)
    assert "docs/usage.md (kind: manual)" in item and "зелён" not in item


def test_verify_dt_without_checked_by_targets_refuses() -> None:
    """Minor ревью PR #152: verify-DT, чьи сценарии не дают ни одной
    checked_by-цели, — отказ (нечего прогонять), не молчаливый Mode без
    Verifies."""
    beh_no_targets = (
        "---\nspec_stage: behaviour-spec\nstatus: draft\n"
        "owner_role: product\n---\n# B\n\n"
        "#### BEH-01: Без биндинга\n`traces: [FR-01]`\n"
    )
    dt = (
        "#### DT-01: V · type: verify · owner: qa\n"
        "scenarios: [BEH-01]\ndepends_on: []\n"
        "delivered_by: []\nparallel_group: solo\n"
    )
    scenarios = task_bridge.parse_behaviour(beh_no_targets)
    dt_tasks, _ = decomposition_guard.parse_dt_tasks(dt)
    with pytest.raises(RuntimeError, match="has nothing to run"):
        task_bridge.render_tasks_dt(
            ws_id="WS-x-1",
            subject="s",
            bundle_path="b/30-decomposition.md",
            scenarios=scenarios,
            dt_tasks=dt_tasks,
            generated_at="2026-09-05T12:00:00",
            anchor_blob="ab" * 20,
        )


DECOMPOSITION_SHARED_FILE_MD = (
    """\
---
spec_stage: decomposition
status: draft
version: 1
owner_role: tech-lead
traces_to: [design]
upstream_hashes:
  design: """
    + "12" * 20
    + """
---
## Задачи

#### DT-01: Первый · type: implement · owner: dev
scenarios: [BEH-01]
depends_on: []
parallel_group: solo

#### DT-02: Второй · type: implement · owner: dev
scenarios: [BEH-02]
depends_on: []
parallel_group: solo
"""
)

SHARED_FILE_BEHAVIOUR_MD = """\
---
spec_stage: behaviour-spec
status: draft
owner_role: product
---
# Behaviour

#### BEH-01: Первый
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/test_shared.py::t1`

#### BEH-02: Второй
`traces: [FR-01]`
- **checked_by**: `status: planned` `kind: atp` `owner: qa` \
`target: tests/test_shared.py::t2`
"""


def test_dt_path_skips_merge_featureless(tmp_path: Path) -> None:
    """Два DT с checked_by-целями в одном файле НЕ сливаются мостом
    (_merge_featureless_by_target_file на DT-пути не применяется) — такой
    вход обязан быть отвергнут graph_findings ДО рендера: deliver зовёт
    graph_findings и поднимает RuntimeError со списком."""
    target = tmp_path / "alpha"
    bundle = target / "workstreams/WS-alpha-7/spec"
    bundle.mkdir(parents=True)
    (bundle / "00-charter.md").write_text(CHARTER_MD)
    (bundle / "10-requirements.md").write_text(REQUIREMENTS_MD)
    (bundle / "15-behaviour-spec.md").write_text(SHARED_FILE_BEHAVIOUR_MD)
    (bundle / "20-design.md").write_text(DESIGN_MD)
    (bundle / "25-acceptance.md").write_text(ACCEPTANCE_MD)
    (bundle / "30-decomposition.md").write_text(DECOMPOSITION_SHARED_FILE_MD)
    ops = _StubOps()
    with pytest.raises(RuntimeError) as exc_info:
        task_bridge.deliver(
            target_dir=str(target),
            repo_slug="owner/alpha",
            ws_id="WS-alpha-7",
            subject="s",
            bundle_dir="workstreams/WS-alpha-7/spec",
            base_ref="master",
            ops=ops,
        )
    message = str(exc_info.value)
    assert message.startswith("decomposition: the DT graph is invalid:\n- ")
    assert "single-owner violated — the checked_by target belongs to" in message
    assert "нарушен single-owner" not in message
    assert "tests/test_shared.py" in message
    assert not any(c[0] == "ensure_branch" for c in ops.calls)
    assert (bundle / "30-decomposition.md").read_text() == DECOMPOSITION_SHARED_FILE_MD


DECOMPOSITION_VERIFY_MD = (
    """\
---
spec_stage: decomposition
status: draft
version: 1
owner_role: tech-lead
traces_to: [design]
upstream_hashes:
  design: """
    + "12" * 20
    + """
---
## Задачи

#### DT-01: Реализация · type: implement · owner: dev
scenarios: [BEH-01]
depends_on: []
parallel_group: solo

#### DT-02: Проверка · type: verify · owner: qa
scenarios: [BEH-02]
depends_on: [DT-01]
delivered_by: [DT-01]
parallel_group: solo
verifies: [tests/test_y.py]
"""
)


def test_deliver_verify_dt_now_delivers(
    tmp_path: Path,
) -> None:
    """verify-first доставлен: deliver на DT-пути с verify-DT больше не
    отказывает — tasks-спека рождается с verify_first-задачей."""
    target = tmp_path / "alpha"
    bundle = target / "workstreams/WS-alpha-7/spec"
    bundle.mkdir(parents=True)
    (bundle / "00-charter.md").write_text(CHARTER_MD)
    (bundle / "10-requirements.md").write_text(REQUIREMENTS_MD)
    (bundle / "15-behaviour-spec.md").write_text(BEHAVIOUR_MD)
    (bundle / "20-design.md").write_text(DESIGN_MD)
    (bundle / "25-acceptance.md").write_text(ACCEPTANCE_MD)
    (bundle / "30-decomposition.md").write_text(DECOMPOSITION_VERIFY_MD)
    ops = _StubOps()
    pr = task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=ops,
    )
    assert pr is not None
    spec_text = (target / "spec" / "WS-alpha-7-tasks.md").read_text()
    assert "**Mode:** verify_first" in spec_text
    assert any(c[0] == "ensure_branch" for c in ops.calls)


def test_deliver_does_not_check_verifies_path_existence_on_disk(
    tmp_path: Path,
) -> None:
    """Round 11 ревью PR #161 — откат ошибочного round-10 решения:
    deliver() НЕ проверяет, существует ли путь из verifies на диске
    target_dir. По конструкции closure-инварианта (graph_findings)
    владелец файла из verifies создаёт его СВОЕЙ задачей ПОСЛЕ доставки
    tasks-спеки, не до неё — проверка существования на момент deliver()
    ломала бы доставку ЛЮБОГО бандла, где verify-DT наблюдает файл более
    поздней задачи. Владение гарантирует graph closure-инвариант;
    существование в МОМЕНТ ПРОГОНА — забота spec-runner (spec-runner#402),
    не гейта доставки."""
    target = tmp_path / "alpha"
    bundle = target / "workstreams/WS-alpha-7/spec"
    bundle.mkdir(parents=True)
    (bundle / "00-charter.md").write_text(CHARTER_MD)
    (bundle / "10-requirements.md").write_text(REQUIREMENTS_MD)
    (bundle / "15-behaviour-spec.md").write_text(BEHAVIOUR_MD)
    (bundle / "20-design.md").write_text(DESIGN_MD)
    (bundle / "25-acceptance.md").write_text(ACCEPTANCE_MD)
    (bundle / "30-decomposition.md").write_text(DECOMPOSITION_VERIFY_MD)
    # НЕ создаём tests/test_y.py — verifies указывает на файл, которого
    # ещё нет на диске (его создаст владелец DT позже, при исполнении).
    ops = _StubOps()
    pr = task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=ops,
    )
    assert pr is not None
    spec_text = (target / "spec" / "WS-alpha-7-tasks.md").read_text()
    assert "tests/test_y.py" in spec_text


# decomposition авторенный ДО раскатки поля verifies (round 3 ревью
# PR #161, finding 4): DT-02 (type: verify) БЕЗ verifies вовсе — ровно тот
# легаси-вход, что fatal-находка формы (round 1) отказывала бы на
# graph_findings ДО рендера, делая заявленный checked_by-fallback
# render_tasks_dt недостижимым.
DECOMPOSITION_VERIFY_LEGACY_MD = (
    """\
---
spec_stage: decomposition
status: draft
version: 1
owner_role: tech-lead
traces_to: [design]
upstream_hashes:
  design: """
    + "12" * 20
    + """
---
## Задачи

#### DT-01: Реализация · type: implement · owner: dev
scenarios: [BEH-01]
depends_on: []
parallel_group: solo

#### DT-02: Проверка · type: verify · owner: qa
scenarios: [BEH-02]
depends_on: [DT-01]
delivered_by: [DT-01]
parallel_group: solo
"""
)


def test_deliver_legacy_verify_dt_without_verifies_still_delivers(
    tmp_path: Path,
) -> None:
    """Round 3/7 ревью PR #161 (контракт владельца): legacy decomposition
    с type: verify DT, авторенным ДО раскатки verifies (поле отсутствует
    вовсе, но собственная checked_by-цель ЕСТЬ — легаси-форма, см.
    test_verify_with_checked_by_target_but_without_verifies_is_legacy_ok
    в tests/test_governance_decomposition_guard.py), обязан по-прежнему
    доставляться — не fatal-ит deliver(), и render_tasks_dt рендерит
    **Verifies:** из checked_by-цели сценария (fallback), не из
    structural verifies."""
    target = tmp_path / "alpha"
    bundle = target / "workstreams/WS-alpha-7/spec"
    bundle.mkdir(parents=True)
    (bundle / "00-charter.md").write_text(CHARTER_MD)
    (bundle / "10-requirements.md").write_text(REQUIREMENTS_MD)
    (bundle / "15-behaviour-spec.md").write_text(BEHAVIOUR_MD)
    (bundle / "20-design.md").write_text(DESIGN_MD)
    (bundle / "25-acceptance.md").write_text(ACCEPTANCE_MD)
    (bundle / "30-decomposition.md").write_text(DECOMPOSITION_VERIFY_LEGACY_MD)
    ops = _StubOps()
    pr = task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=ops,
    )
    assert pr is not None
    spec_text = (target / "spec" / "WS-alpha-7-tasks.md").read_text()
    assert "**Mode:** verify_first" in spec_text
    # BEH-02 (BEHAVIOUR_MD) checked_by target — tests/test_y.py: fallback
    # взял его из сценария, раз структурного verifies на DT-02 нет.
    assert "**Verifies:** tests/test_y.py" in spec_text


def _target_legacy_5(tmp_path: Path, behaviour_md: str, decomposition_md: str) -> Path:
    """Бандл из пяти узлов (00/10/15/20/30) — эра ДО раскатки
    acceptance-узла: соседний репо уже несёт design и decomposition, но
    acceptance ещё не раскатан (Task 7 плана acceptance-node)."""
    target = tmp_path / "alpha"
    bundle = target / "workstreams/WS-alpha-7/spec"
    bundle.mkdir(parents=True)
    (bundle / "00-charter.md").write_text(CHARTER_MD)
    (bundle / "10-requirements.md").write_text(REQUIREMENTS_MD)
    (bundle / "15-behaviour-spec.md").write_text(behaviour_md)
    (bundle / "20-design.md").write_text(DESIGN_MD)
    (bundle / "30-decomposition.md").write_text(decomposition_md)
    return target


def test_legacy_5_invalid_dt_graph_refuses(tmp_path: Path) -> None:
    """Major круга 1 ревью спеки: `--legacy-bundle=5` идёт DT-путём, не
    молчаливым легаси-рендером `render_tasks` — 5-узловой бандл с
    невалидным графом DT (single-owner нарушен, по образцу
    `test_dt_path_skips_merge_featureless`) отказывает RuntimeError из
    `graph_findings` ДО создания ветки."""
    target = _target_legacy_5(
        tmp_path,
        SHARED_FILE_BEHAVIOUR_MD,
        DECOMPOSITION_SHARED_FILE_MD,
    )
    ops = _StubOps()
    with pytest.raises(RuntimeError) as exc_info:
        task_bridge.deliver(
            target_dir=str(target),
            repo_slug="owner/alpha",
            ws_id="WS-alpha-7",
            subject="s",
            bundle_dir="workstreams/WS-alpha-7/spec",
            base_ref="master",
            ops=ops,
            legacy_bundle=5,
        )
    message = str(exc_info.value)
    assert "single-owner" in message
    assert not any(c[0] == "ensure_branch" for c in ops.calls)


def test_legacy_5_goes_dt_path_with_graph_validation(tmp_path: Path) -> None:
    """Валидный граф DT на `--legacy-bundle=5` ⇒ доставка идёт
    `render_tasks_dt` — DT-провенанс в тексте, Mode: verify_first у
    verify-DT (по образцу `test_deliver_verify_dt_now_delivers`), якорь —
    decomposition как на полном DAG."""
    target = _target_legacy_5(tmp_path, BEHAVIOUR_MD, DECOMPOSITION_VERIFY_MD)
    ops = _StubOps()
    pr = task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=ops,
        legacy_bundle=5,
    )
    assert pr == 77
    spec = target / "spec/WS-alpha-7-tasks.md"
    spec_text = spec.read_text()
    assert "**Mode:** verify_first" in spec_text
    assert "(DT-" in spec_text
    meta, _body = task_bridge.split_frontmatter(spec_text)
    assert meta["traces_to"] == ["decomposition"]
    # Коммит несёт РОВНО tasks-спеку: файлы бандла в diff доставки не
    # входят вовсе (§I7). Это наблюдаемое следствие, по которому
    # снаружи видно, что одобренность доставка проверяет, а не создаёт.
    commit = next(c for c in ops.calls if c[0] == "commit_paths")
    assert commit[1] == ("spec/WS-alpha-7-tasks.md", "spec/profiles/workstream.yaml")


def test_deliver_refuses_bare_file_target_for_exunit_before_branch(
    tmp_path: Path,
) -> None:
    """devtools#159: an unsupported class fails at delivery, not execution."""

    target = _target_legacy_5(tmp_path, BEHAVIOUR_MD, DECOMPOSITION_VERIFY_MD)
    (target / "spec-runner.config.yaml").write_text(
        "tdd_runner: exunit\ncommands:\n  test: mix test\n",
        encoding="utf-8",
    )
    ops = _StubOps()

    with pytest.raises(RuntimeError) as failure:
        task_bridge.deliver(
            target_dir=str(target),
            repo_slug="owner/alpha",
            ws_id="WS-alpha-7",
            subject="s",
            bundle_dir="workstreams/WS-alpha-7/spec",
            base_ref="master",
            ops=ops,
            legacy_bundle=5,
        )

    message = str(failure.value)
    assert "exunit" in message
    assert "path:line" in message
    assert not any(call[0] == "ensure_branch" for call in ops.calls)


def test_deliver_full_dag_renders_via_render_tasks_dt(tmp_path: Path) -> None:
    """Полный DAG идёт через render_tasks_dt (не render_tasks): рендер
    несёт DT-провенанс (dt_id, parallel_group) в задаче."""
    target = _target(tmp_path)
    ops = _StubOps()
    pr = task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=ops,
    )
    assert pr == 77
    text = (target / "spec/WS-alpha-7-tasks.md").read_text()
    assert "### TASK-001: Реализация" in text
    assert "(DT-01, группа solo)" in text
    assert "Source: workstreams/WS-alpha-7/spec/30-decomposition.md#DT-01" in text


def test_parse_behaviour_reads_letter_suffixed_beh_id() -> None:
    """PR spec-runner#369 (major): BEH-18a молча выпадал из декомпозиции,
    а его checked_by приклеивался к предыдущему сценарию."""
    text = (
        "#### BEH-18: Обычный\n**checked_by** `kind: integration` "
        "`target: tests/test_a.py::test_x`\n\n"
        "#### BEH-18a: Вставленный ревью\n**checked_by** `kind: e2e` "
        "`target: tests/test_b.py::test_y`\n"
    )
    scenarios = task_bridge.parse_behaviour(text)
    assert [s.beh_id for s in scenarios] == ["BEH-18", "BEH-18a"]
    assert scenarios[0].checked_target == "tests/test_a.py::test_x"
    assert scenarios[1].checked_target == "tests/test_b.py::test_y"


def test_tasks_frontmatter_carries_owner_role() -> None:
    """Minor PR spec-runner#369: узел tasks профиля объявляет
    owner_role: stream-owner, approve его не дописывает — рендер обязан
    нести ключ с рождения (прецедент WS-341)."""
    from governance.task_bridge import _render_header

    lines = _render_header(
        "WS-X",
        "s",
        "2026-01-01T00:00:00Z",
        "0" * 40,
        anchor_node_id="decomposition",
    )
    assert "owner_role: stream-owner" in lines


def test_traces_to_renders_each_ref_in_own_brackets() -> None:
    """Major ревью PR spec-runner#369 (круг 2): [FR-02, FR-03] одной
    скобкой — парсер spec-runner (re.findall(r"\\[([A-Z]+-\\d+)\\]"))
    теряет трассируемость; формат FORMAT.md — [FR-02], [FR-03]."""
    import re

    scenarios = task_bridge.parse_behaviour(
        "#### BEH-01: Один\n`traces: [FR-02, FR-03]`\n"
        "**checked_by** `kind: integration` "
        "`target: tests/test_a.py::test_x`\n"
    )
    text = task_bridge.render_tasks(
        "WS-X",
        "s",
        "b/15-behaviour-spec.md",
        scenarios,
        "2026-01-01T00:00:00Z",
        "0" * 40,
    )
    assert "**Traces to:** [FR-02], [FR-03]" in text
    refs = re.findall(r"\[([A-Z]+-\d+)\]", text.split("**Traces to:**")[1])
    assert refs[:2] == ["FR-02", "FR-03"]


# --- Task 8 (acceptance-node): _render_acceptance_section, wired into
# deliver/render_tasks_dt -------------------------------------------------


def test_acceptance_section_lists_criteria() -> None:
    from governance.task_bridge import _render_acceptance_section

    acc = (
        "#### AC-01: Прогон первым · verification: test\n"
        "traces: [FR-01]\nscenarios: [BEH-01]\nпроза\n\n"
        "#### AC-02: Бюджет · verification: metric\n"
        "traces: [NFR-01]\nпроза\n"
    )
    lines = _render_acceptance_section(acc)
    joined = "\n".join(lines)
    assert "Критерии приёмки (уровень acceptance)" in joined
    assert "- **AC-01** (test): Прогон первым" in joined
    assert "- **AC-02** (metric): Бюджет" in joined


def test_acceptance_section_empty_input_renders_nothing() -> None:
    from governance.task_bridge import _render_acceptance_section

    assert _render_acceptance_section("") == []


def test_deliver_full_dag_embeds_acceptance_section(tmp_path: Path) -> None:
    """Полный DAG (acceptance в активном dag): tasks-спека несёт секцию
    AC из вмерженного 25-acceptance.md."""
    target = _target(tmp_path)
    ops = _StubOps()
    task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=ops,
    )
    text = (target / "spec/WS-alpha-7-tasks.md").read_text()
    assert "## Критерии приёмки (уровень acceptance)" in text
    assert "- **AC-01** (manual): Список виден" in text


def test_deliver_legacy_5_has_no_acceptance_section(tmp_path: Path) -> None:
    """`--legacy-bundle=5` (acceptance ещё не существовал этой эры) — БЕЗ
    секции критериев приёмки в tasks-спеке."""
    target5 = _target_legacy_5(tmp_path, BEHAVIOUR_MD, DECOMPOSITION_MD_LEGACY5)
    ops5 = _StubOps()
    task_bridge.deliver(
        target_dir=str(target5),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=ops5,
        legacy_bundle=5,
    )
    text5 = (target5 / "spec/WS-alpha-7-tasks.md").read_text()
    assert "Критерии приёмки" not in text5


# --- deliver_for_run: durable reconciliation (кнопка spec-loop) -------------


class _ReconOps(_StubOps):
    """Стаб с PR-поверхностью: find_pr/pr_facts поверх deliver-стаба.

    `pr_state` — настраиваемое состояние PR, которое отдаёт `pr_facts`
    (дефолт "MERGED" сохраняет прежнее поведение старых вызовов без
    аргумента); фикс-круг 1 ревью Task 6, находка minor #2 — раньше было
    захардкожено, и тест на completed+OPEN не мог отличить срабатывание
    шортката `status == "completed"` от реального опроса PR.
    """

    def __init__(
        self, existing_pr: int | None = None, pr_state: str = "MERGED"
    ) -> None:
        super().__init__()
        self.existing_pr = existing_pr
        self.pr_state = pr_state

    def find_pr(
        self, repo_slug: str, branch: str, *, any_state: bool = False
    ) -> int | None:
        self.calls.append(("find_pr", branch))
        return self.existing_pr

    def pr_facts(self, repo_slug: str, pr: int) -> dict:
        self.calls.append(("pr_facts", pr))
        return {
            "state": self.pr_state,
            "mergedBy": {"login": "ai-prosto"},
            "mergedAt": "2026-09-07T00:00:00Z",
        }


def _recon_state(tmp_path: Path, monkeypatch, **kw):
    from governance import run_state as rs

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    target = _target(tmp_path)
    # Базовая доставленная tasks-спека v1 (Task 7 supersede): по конструкции
    # фикстуры v1 уже "доставлена" (`state.pr = 5`), значит на base уже лежит
    # spec/<ws-id>-tasks.md — без него _previous_tasks_version не из чего
    # читать монотонность версии. Тесты, которым нужна другая версия
    # (например, test_supersede_version_is_monotonic), перезаписывают файл
    # сами.
    (target / "spec").mkdir(parents=True, exist_ok=True)
    (target / "spec/WS-alpha-7-tasks.md").write_text(
        "---\nspec_stage: tasks\nstatus: draft\nversion: 1\n---\n\nbody\n",
        encoding="utf-8",
    )
    state = rs.new_run(
        mode="strict",
        subject="s",
        repo="alpha",
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        target_dir=str(target),
        bundle_dir="workstreams/WS-alpha-7/spec",
        profile=None,
        run_id="r-recon",
    )
    state.status = kw.get("status", "completed")
    state.pr = kw.get("pr", 5)
    state.base_ref = "master"
    verdicts = rs.run_dir(state.run_id) / "s8-gate-verdicts.jsonl"
    verdicts.parent.mkdir(parents=True, exist_ok=True)
    verdicts.write_text(
        '{"schema":"gate-verdicts/v1","result":"pass"}\n',
        encoding="utf-8",
    )
    if "op" in kw:
        state.ops["tasks-deliver"] = kw["op"]
    rs.save(state)
    return state


def _supersede_state(tmp_path: Path, monkeypatch, **kw):
    """`_recon_state` + бандл в base, каким его застаёт переиздание.

    Боевое состояние входа: узлы честно одобрены человеком (§I12), и
    именно на таком базисе переиздание вообще допускается — гейт иного не
    пропускает. Фикстура `_recon_state` уже одобряет бандл сама, поэтому
    здесь остаётся лишь имя, объясняющее намерение.
    """
    return _recon_state(tmp_path, monkeypatch, **kw)


# --- Гейт §I12: три ветки ОТКАЗА -----------------------------------------
#
# Фикстуры доставки одобрены целиком, и это ровно тот случай, когда
# зелёный сбор молчит о пропаже: если ни один тест не заставит гейт
# отказать, ветки отказа не проверяет ничто, а выглядит это как успех.
# Поэтому они написаны отдельно и первыми.


def _unapprove(state, fname: str = "00-charter.md") -> None:
    """Вернуть один узел в долг — ровно то, что делает correction."""
    path = Path(state.target_dir) / state.bundle_dir / fname
    meta, body = split_frontmatter(path.read_text(encoding="utf-8"))
    meta["status"] = "draft"
    path.write_text(join_frontmatter(meta, body), encoding="utf-8")


#: Вызовы, которые контракт считает delivery-ЭФФЕКТАМИ. Чтения (pull,
#: поиск PR, `show_file`) в перечень не входят и входить не должны:
#: бесследность §I5 и «отказ не создаёт эффектов» §I12 относятся к
#: `run.json` и к тому, что появляется в форджe, а git-чекаут контракт
#: прямо называет не-эффектом.
_EFFECT_CALLS = (
    "ensure_branch",
    "commit_paths",
    "push_branch",
    "create_draft_pr",
    "create_pr",
    "merge",
    "close_pr",
)


def _effects(ops) -> list:
    return [c for c in ops.calls if c[0] in _EFFECT_CALLS]


def _ledger_bytes(run_id: str = "r-recon") -> bytes:
    from governance import run_state as rs

    return (rs.run_dir(run_id) / "run.json").read_bytes()


def test_gate_refusal_on_debt_leaves_the_ledger_byte_identical(
    tmp_path: Path, monkeypatch
) -> None:
    """Узел в долгу — отказ БЕЗ единой записи.

    Утверждается положительно, а не через RC: леджер после отказа
    побайтово равен леджеру до. «Отказ не создаёт эффектов» — про байты,
    и проверять его наличием ненулевого кода значит не проверять вовсе.
    """
    state = _recon_state(tmp_path, monkeypatch)
    _unapprove(state)
    before = _ledger_bytes()
    ops = _ReconOps()

    with pytest.raises(RuntimeError, match="is not approved as a whole") as failure:
        task_bridge.deliver_for_run(state, ops)
    assert "charter" in str(failure.value)
    assert "never approved" in str(failure.value), "назван статус узла"
    assert _ledger_bytes() == before, "леджер не тронут"
    assert not _effects(ops), "ни одного delivery-эффекта"


def test_gate_refusal_on_unresolved_is_not_a_debt(tmp_path: Path, monkeypatch) -> None:
    """Неустановленный состав — отдельный исход, а не долг.

    Слипнись они, `UNAVAILABLE` начал бы закрывать дверь, которую
    контракт держит открытой: долг чинит человек одобрением, а
    неустановленный факт — повтор вызова. Диагностика обязана вести в
    разные стороны.
    """
    state = _recon_state(tmp_path, monkeypatch)
    before = _ledger_bytes()

    class _Blind(_ReconOps):
        """Base не читается вовсе — ровно этого исхода и требует тест."""

        def show_file(self, target_dir: str, ref: str, path: str):
            return None

    ops = _Blind()
    with pytest.raises(RuntimeError, match="is not established") as failure:
        task_bridge.deliver_for_run(state, ops)
    message = str(failure.value)
    assert "repeat the call" in message
    assert "is not approved as a whole" not in message, "не выдаёт себя за долг"
    assert _ledger_bytes() == before
    assert not _effects(ops)


def test_gate_refusal_on_changed_discovery_source_is_not_retryable(
    tmp_path: Path,
    monkeypatch,
) -> None:
    from governance import run_state as rs

    state = _recon_state(tmp_path, monkeypatch)
    source = Path(state.target_dir) / state.bundle_dir / "00-discovery/brief.md"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(b"changed source\n")
    state.brief = {
        "frame": "customer",
        "primary": "00-discovery/brief.md",
        "requirements_source": "00-discovery/brief.md",
        "source_paths": ["00-discovery/brief.md"],
        "source_blobs": {"discovery-brief": "0" * 40},
    }
    rs.save(state)
    before = _ledger_bytes()
    ops = _ReconOps()

    with pytest.raises(RuntimeError, match="is forbidden") as failure:
        task_bridge.deliver_for_run(state, ops)

    message = str(failure.value)
    assert "new workstream/run" in message
    assert "repeat the call" not in message
    assert _ledger_bytes() == before
    assert not _effects(ops)

    notice = task_bridge._debt_notice(state, ops, None)
    assert "diverges from the intake descriptor" in notice
    assert "new workstream/run" in notice


def test_wave_fate_is_recorded_before_any_delivery_effect(
    tmp_path: Path, monkeypatch
) -> None:
    """Судьба волны пишется ДО ветки, коммита и PR — по порядку, не по факту.

    Проверяется именно последовательность: запись, оказавшаяся после
    первого сетевого эффекта, оставила бы PR, который потом нечем
    объяснить, — тот же довод, по которому §I10 пишет намерение раньше
    единого эффекта.
    """
    from governance import approval_ledger as al
    from governance import run_state as rs

    state = _recon_state(tmp_path, monkeypatch)
    nodes = bundle_dag.composition(task_bridge._dag_for(None))
    al.open_wave_record(state, 1, nodes, bundle_dag.composition_fingerprint(nodes))
    ops = _ReconOps()
    trace: list[str] = []
    ops.calls = trace  # type: ignore[assignment]
    real_save = rs.save

    def spy(st):
        real_save(st)
        record = st.ops.get("approve-wave-1") or {}
        trace.append(f"wave:{record.get('status')}")

    monkeypatch.setattr(rs, "save", spy)
    monkeypatch.setattr(task_bridge, "save", spy)
    task_bridge.deliver_for_run(state, ops)

    closed = trace.index("wave:completed")
    effects = [
        i
        for i, call in enumerate(trace)
        if not isinstance(call, str)
        and call[0]
        in ("ensure_branch", "commit_paths", "push_branch", "create_draft_pr")
    ]
    assert effects, "эффекты вообще были"
    assert closed < min(effects), "волна закрыта раньше первого эффекта"
    assert al.wave_records(rs.load("r-recon"))[1]["status"] == "completed"


def test_deliver_for_run_write_ahead_op_and_completion(
    tmp_path: Path, monkeypatch
) -> None:
    """Свежий прогон: op tasks-deliver пишется started ДО create_draft_pr,
    completed с номером PR — после; повторный вызов не создаёт PR снова."""
    from governance import run_state as rs

    state = _recon_state(tmp_path, monkeypatch)
    ops = _ReconOps()
    pr = task_bridge.deliver_for_run(state, ops)
    assert pr == 77
    saved = rs.load("r-recon")
    # Предмет теста — write-ahead и номер PR; полная форма записи (включая
    # anchor, §I2) утверждается отдельно — `..._records_anchor_of_stamp`.
    op = saved.ops["tasks-deliver"]
    assert (op["status"], op["pr"]) == ("completed", 77)
    assert (
        Path(state.target_dir)
        / "workstreams/WS-alpha-7/evidence/s8-gate-verdicts.jsonl"
    ).read_text(encoding="utf-8") == ('{"schema":"gate-verdicts/v1","result":"pass"}\n')
    assert (
        "commit_paths",
        (
            "spec/WS-alpha-7-tasks.md",
            "spec/profiles/workstream.yaml",
            "workstreams/WS-alpha-7/evidence/s8-gate-verdicts.jsonl",
        ),
    ) in ops.calls
    # Повтор: op completed → ни одного нового ЭФФЕКТА. База при этом
    # освежается — шорткат стоит после pull'а, и это не эффект: без
    # свежего клона повтор судил бы протухшее состояние.
    ops2 = _ReconOps()
    assert task_bridge.deliver_for_run(rs.load("r-recon"), ops2) == 77
    assert not _effects(ops2)
    assert ops2.calls == [("checkout_and_pull", "master")]


def test_deliver_for_run_refuses_missing_s8_evidence_before_write_ahead(
    tmp_path: Path, monkeypatch
) -> None:
    """E0.6b: completed без durable S8-файла не рождает tasks-only PR."""
    from governance import run_state as rs

    state = _recon_state(tmp_path, monkeypatch)
    (rs.run_dir(state.run_id) / "s8-gate-verdicts.jsonl").unlink()
    before = _ledger_bytes()
    ops = _ReconOps()

    with pytest.raises(RuntimeError, match="S8 verdicts.*unavailable"):
        task_bridge.deliver_for_run(state, ops)

    assert _ledger_bytes() == before
    assert "tasks-deliver" not in rs.load(state.run_id).ops
    assert not _effects(ops)


def test_deliver_for_run_adopts_existing_pr_by_branch(
    tmp_path: Path, monkeypatch
) -> None:
    """PR по ветке spec/<ws-id>-tasks уже есть (op потерян/started) —
    принимается как доставка, новый PR не создаётся."""
    from governance import run_state as rs

    state = _recon_state(tmp_path, monkeypatch, op={"status": "started"})
    ops = _ReconOps(existing_pr=91)
    assert task_bridge.deliver_for_run(state, ops) == 91
    assert ("find_pr", "spec/WS-alpha-7-tasks") in ops.calls
    assert not any(c[0] == "create_draft_pr" for c in ops.calls)
    # Предмет — принятие существующего PR как доставки; anchor принятого PR
    # утверждается отдельно (`..._reconciled_pr_records_anchor_from_head`).
    op = rs.load("r-recon").ops["tasks-deliver"]
    assert (op["status"], op["pr"]) == ("completed", 91)


def test_deliver_for_run_refuses_non_completed_status(
    tmp_path: Path, monkeypatch
) -> None:
    state = _recon_state(tmp_path, monkeypatch, status="waiting_human_merge")
    with pytest.raises(RuntimeError, match="completed"):
        task_bridge.deliver_for_run(state, _ReconOps())


def test_deliver_for_run_adopts_merged_pr_not_only_open(
    tmp_path: Path, monkeypatch
) -> None:
    """major терм. ревью #156: PR по ветке уже ВМЕРЖЕН (открытых нет) —
    доставка была; повтор обязан принять её, а не перегенерировать спеку
    с откатом approve в draft вторым PR-ом."""
    from governance import run_state as rs

    state = _recon_state(tmp_path, monkeypatch)

    class _MergedOps(_ReconOps):
        def find_pr(
            self, repo_slug: str, branch: str, *, any_state: bool = False
        ) -> int | None:
            self.calls.append(("find_pr", branch, any_state))
            return 91 if any_state else None

    ops = _MergedOps()
    assert task_bridge.deliver_for_run(state, ops) == 91
    assert ("find_pr", "spec/WS-alpha-7-tasks", True) in ops.calls
    assert not any(c[0] == "create_draft_pr" for c in ops.calls)
    op = rs.load("r-recon").ops["tasks-deliver"]
    assert (op["status"], op["pr"]) == ("completed", 91)


def test_deliver_for_run_closed_unmerged_pr_fails_closed(
    tmp_path: Path, monkeypatch
) -> None:
    state = _recon_state(tmp_path, monkeypatch)

    class _ClosedOps(_ReconOps):
        def __init__(self) -> None:
            super().__init__(existing_pr=91)

        def pr_facts(self, repo_slug: str, pr: int) -> dict:
            return {"state": "CLOSED", "mergedBy": None, "mergedAt": None}

    with pytest.raises(RuntimeError, match="closed"):
        task_bridge.deliver_for_run(state, _ClosedOps())


def test_deliver_for_run_records_anchor_of_stamp(tmp_path: Path, monkeypatch) -> None:
    """Новая v1 сохраняет `pr`, `anchor` (§I2) и `content_anchor` (§I5).

    Без `content_anchor` сверка §I5 у первого переиздания невозможна, и
    любой воркстрим уходит compatibility-путём §6: `--supersede` сразу
    после обычной доставки завёл бы v2 без единого изменения апстрима.
    Два поля здесь именно ДВА: `anchor` — точные доставленные байты,
    `content_anchor` — содержание без провенанса.
    """
    from governance import run_state as rs

    state = _recon_state(tmp_path, monkeypatch)
    # Ожидание считается ДО доставки, на НЕпроштампованном дереве и тем же
    # способом, каким его посчитает переиздание (§I2). Подпись — та, что
    # `_ReconOps.pr_facts` отдаёт для бандл-PR: другой штамп дал бы другие
    # байты анкера, и совпадение ничего бы не значило.
    expected = task_bridge._prospective_anchor(state.target_dir, state.bundle_dir, None)
    # А вот `content_anchor` от подписи не зависит вовсе — считается без неё.
    expected_content = task_bridge._content_anchor(
        state.target_dir, state.bundle_dir, None
    )
    assert task_bridge.deliver_for_run(state, _ReconOps()) == 77
    assert rs.load("r-recon").ops["tasks-deliver"] == {
        "status": "completed",
        "pr": 77,
        "anchor": expected,
        "content_anchor": expected_content,
    }


def test_deliver_for_run_reconciled_pr_records_anchor_from_head(
    tmp_path: Path, monkeypatch
) -> None:
    """Восстановленная v1 (принят существующий PR) тоже получает оба якоря.

    Пересчитывать штамп на этом пути нечем (`approved_by`/`approved_at` не
    вычислены) и незачем: байты, ушедшие в PR, уже лежат в его
    head-коммите — `anchor` читается ОТТУДА, с пути анкера активного DAG.
    `content_anchor` — оттуда же, но по СОДЕРЖИМОМУ всех узлов DAG
    (`show_file`): канонизации нужен текст frontmatter, blob-хеша ей мало.

    Значение обязано совпасть с тем, которое записала бы новая доставка
    того же дерева, — иначе первое же переиздание после реконсиляции
    объявило бы содержание изменившимся на пустом месте.
    """
    from governance import run_state as rs

    state = _recon_state(tmp_path, monkeypatch, op={"status": "started"})

    class _HeadOps(_ReconOps):
        def __init__(self) -> None:
            super().__init__(existing_pr=91)
            self.asked: list[tuple[str, str]] = []
            self.shown: list[tuple[str, str]] = []

        def pr_facts(self, repo_slug: str, pr: int) -> dict:
            facts = super().pr_facts(repo_slug, pr)
            return {**facts, "headRefOid": "head-91"}

        def blob_in_commit(
            self, target_dir: str, sha: str, rel_path: str
        ) -> str | None:
            self.asked.append((sha, rel_path))
            return "блоб-анкера-из-PR"

        def show_file(self, target_dir: str, ref: str, path: str) -> str | None:
            # head-коммит PR-а несёт то же дерево бандла, что и рабочее:
            # состав узлов реалистичен, а аргументы сверяются — спросив
            # не тот ref, прод получил бы None и молча ушёл в §6.
            self.shown.append((ref, path))
            if ref != "head-91":
                # Гейт §I12 читает узлы в base, и его поход обязателен;
                # сверка ref'а остаётся предметом теста для head-коммита.
                return _bundle_from_tree(target_dir, path)
            return (Path(target_dir) / path).read_text(encoding="utf-8")

    ops = _HeadOps()
    expected_content = task_bridge._content_anchor(
        state.target_dir, state.bundle_dir, None
    )
    assert task_bridge.deliver_for_run(state, ops) == 91
    assert ops.asked == [("head-91", "workstreams/WS-alpha-7/spec/30-decomposition.md")]
    # Реконсиляция читает бандл в ГОЛОВЕ PR — там лежит доставленное
    # содержание. Гейт на этом пути не работает вовсе: доставки не будет,
    # защищать нечего, а отказ по сегодняшнему состоянию отменил бы
    # запись о доставке, которая давно состоялась.
    assert ops.shown == [
        ("head-91", f"workstreams/WS-alpha-7/spec/{fname}")
        for fname, _ in task_bridge._BUNDLE_DAG
    ]
    assert rs.load("r-recon").ops["tasks-deliver"] == {
        "status": "completed",
        "pr": 91,
        "anchor": "блоб-анкера-из-PR",
        "content_anchor": expected_content,
    }


def test_deliver_for_run_reconciled_pr_without_head_stays_open(
    tmp_path: Path, monkeypatch
) -> None:
    """Байты PR-а недоступны (`headRefOid` не отдан) → оба якоря `None`.

    Fail-open намеренно: переиздание уйдёт §6-путём, как и до записи
    якорей, а сегодня успешно реконсилируемая доставка не получает
    нового отказа.
    """
    from governance import run_state as rs

    state = _recon_state(tmp_path, monkeypatch, op={"status": "started"})
    op = task_bridge.deliver_for_run(state, _ReconOps(existing_pr=91))
    assert op == 91
    assert rs.load("r-recon").ops["tasks-deliver"] == {
        "status": "completed",
        "pr": 91,
        "anchor": None,
        "content_anchor": None,
    }


# --- ревизии в леджере: нумерация, чтение, запись намерения (Task 2) -----


def test_revision_numbering_starts_at_two_and_grows(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch)
    assert tb._next_revision(state) == 2
    tb._complete_revision(state, 2, pr=10, anchor="a")
    assert tb._next_revision(state) == 3
    # ТРЕТЬЯ запись обязательна (F-07): пока в леджере одна ревизия,
    # `revs[-1]` и `revs[0]` совпадают, и «нумеруем от старшей» не
    # проверено — следующий номер повторял бы уже занятый.
    tb._complete_revision(state, 3, pr=11, anchor="b")
    assert tb._next_revision(state) == 4
    # abandoned тоже занимает номер: заводить v3 поверх брошенной v3
    # значит переписать терминальную запись (§I4).
    tb._start_revision(state, 4, {"branch": "b4", "base_sha": "s"})
    tb._abandon_revision(state, 4, "оператор закрыл PR")
    assert tb._next_revision(state) == 5


def test_last_delivery_prefers_highest_revision(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    # v1 явно засеян через "op" (тот же конвенция, что у соседних
    # deliver_for_run тестов) — дефолт _recon_state оставляет ops пустым,
    # и трогать этот дефолт нельзя: три соседних deliver_for_run теста
    # полагаются на «свежий», ещё не completed op.
    state = _recon_state(tmp_path, monkeypatch, op={"status": "completed", "pr": 5})
    n, op = tb._last_delivery(state)
    assert (n, op["pr"]) == (1, 5)
    tb._complete_revision(state, 2, pr=10, anchor="a")
    n2, op2 = tb._last_delivery(state)
    assert (n2, op2["pr"]) == (2, 10)
    # ТРЕТЬЯ запись (F-07): при ОДНОЙ ревизии в леджере обход по
    # возрастанию и по убыванию неразличимы, и «предпочитает старшую» не
    # было проверено ничем. Регрессия здесь направила бы `supersedes` и
    # сверку §I5 на устаревшую ревизию, начиная с третьего переиздания.
    tb._complete_revision(state, 3, pr=11, anchor="b")
    n3, op3 = tb._last_delivery(state)
    assert (n3, op3["pr"]) == (3, 11)


def test_last_delivery_prefers_highest_completed_over_abandoned(tmp_path, monkeypatch):
    """Старшая ЗАВЕРШЁННАЯ, а не старшая вообще: v4 брошена, доставка — v3.

    Штатный след операторского выхода `--abandon-revision N`: над
    завершённой v3 висит терминальная v4. Взять её за предыдущую доставку
    значит уйти в §I5 без `anchor` (fail-open) и записать `supersedes` на
    недоставку."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch, op={"status": "completed", "pr": 5})
    tb._complete_revision(state, 2, pr=10, anchor="a")
    tb._complete_revision(state, 3, pr=11, anchor="b")
    tb._start_revision(state, 4, {"branch": "b4", "base_sha": "s"})
    tb._abandon_revision(state, 4, "оператор закрыл PR вручную")
    n, op = tb._last_delivery(state)
    assert (n, op["pr"]) == (3, 11)


def test_last_delivery_skips_started(tmp_path, monkeypatch):
    """`started`-ревизия ничего не доставила — предыдущей ДОСТАВКОЙ не является.

    Иначе §I5 становится fail-open (у `started` нет `anchor`, сверка не
    срабатывает), в журнал уходит ложный `comparison: unavailable`, а
    `supersedes` указывает на недоставку."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch, op={"status": "completed", "pr": 5})
    tb._start_revision(state, 2, {"branch": "b", "base_sha": "s"})
    n, op = tb._last_delivery(state)
    assert (n, op["pr"]) == (1, 5)


def test_last_delivery_skips_started_v1(tmp_path, monkeypatch):
    """Тот же счёт и историческому ключу `tasks-deliver` (фикс-круг 1).

    `deliver_for_run` ведёт op write-ahead (`op_start` ДО эффектов), так
    что упавшая ПЕРВАЯ доставка оставляет v1 в `started` — принять её за
    доставку значит тот же fail-open §I5, только на легаси-ключе."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch, op={"status": "started"})
    assert tb._last_delivery(state) is None
    with pytest.raises(RuntimeError, match="nothing to reissue"):
        tb.deliver_superseded(state, _SupersedeOps(prs=[_MERGED_PR]))


def test_start_revision_records_full_intent(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch)
    tb._start_revision(
        state,
        2,
        {
            "branch": "spec/WS-alpha-7-tasks-v2",
            "base_sha": "deadbeef",
            "prospective_anchor": "anchor2",
            "tasks_version": 3,
            "dag": ["00-charter.md"],
            "dag_source": "previous_delivery",
            "supersedes": 1,
            "expected_generated_at": "2026-09-09T10:00:00+03:00",
            "tasks_blob": "blob2",
        },
    )
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["status"] == "started"
    assert saved["revision"] == 2
    assert saved["head_sha"] is None
    assert saved["supersedes"] == 1
    assert saved["base_sha"] == "deadbeef"


def test_abandon_revision_is_terminal_and_keeps_reason(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch)
    tb._start_revision(state, 2, {"branch": "b", "base_sha": "s"})
    tb._abandon_revision(state, 2, "оператор закрыл PR #99")
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["status"] == "abandoned"
    assert "PR #99" in saved["reason"]


def test_abandon_revision_refuses_on_already_abandoned(tmp_path, monkeypatch):
    """§I3: терминальны `completed` И `abandoned` — гвард сверяется с обоими.

    Повторный `--abandon-revision` по брошенной ревизии — ровно мутация
    журнала, запрещённая §I4: `save` пишет run.json целиком, и первая
    причина исчезает безвозвратно, а она — ЕДИНСТВЕННЫЙ след того, почему
    ревизия брошена.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch)
    tb._start_revision(state, 2, {"branch": "b", "base_sha": "s"})
    tb._abandon_revision(state, 2, "оператор закрыл PR #99")
    with pytest.raises(RuntimeError, match="a terminal record"):
        tb._abandon_revision(state, 2, "передумал")
    # Запись цела: и в памяти прогона, и на диске — отказ не тронул её.
    assert state.ops["tasks-deliver-v2"]["reason"] == "оператор закрыл PR #99"
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["status"] == "abandoned"
    assert saved["reason"] == "оператор закрыл PR #99"


def test_completed_v1_op_is_never_rewritten(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch, op={"status": "completed", "pr": 5})
    before = dict(state.ops["tasks-deliver"])
    tb._complete_revision(state, 2, pr=10, anchor="a")
    assert rs.load("r-recon").ops["tasks-deliver"] == before


# --- _resolve_correction_pr (§I7: подпись штампа берётся у correction-PR) --


_ANCHOR_REL = "workstreams/WS-alpha-7/spec/30-decomposition.md"
#: Активный DAG фикстуры — аргумент `_resolve_correction_pr`: анкер и
#: состав подписываемых узлов выводятся ИЗ НЕГО, а не подаются отдельно.
_DAG = task_bridge._BUNDLE_DAG
#: node-id узлов, которые тронул correction-PR по умолчанию фикстуры
#: (`_ProvOps.files` = только анкер) — §I7 поузловой.
_ANCHOR_NODES = frozenset({"decomposition"})


def _pr_signature(pr: int) -> tuple[str, str]:
    """Подпись мержа, РАЗЛИЧАЮЩАЯ номера PR: (mergedBy.login, mergedAt).

    Пока стаб отдавал одну подпись на любой номер, бандл-PR и correction-PR
    были в тестах НЕРАЗЛИЧИМЫ, и регрессия §I5 «переиздание сразу после
    доставки — бесследный no-op» зеленела тавтологически: сравнивались
    байты, в которые входила одна и та же подпись. В жизни эти PR-ы
    мержат разные люди в разное время, и именно на этом различии дефект
    §I5×§I7 и стоял — стаб обязан его отражать.
    """
    return f"merger-{pr}", f"2026-09-09T05:{pr // 60 % 60:02d}:{pr % 60:02d}Z"


_FULL_FACTS = {
    "state": "MERGED",
    "baseRefName": "master",
    # Значения — только маркер «поле есть»: конкретную подпись
    # `_ProvOps.pr_facts` подставляет по НОМЕРУ PR (`_pr_signature`).
    "mergedAt": "-",
    "mergedBy": {"login": "-"},
}


class _ProvOps(_StubOps):
    """Стаб провенанса §I7: коммиты по файлам DAG, PR-ы по коммитам, факты.

    Коммит и список PR настраиваются ПОФАЙЛОВО (`commits`) и ПОКОММИТНО
    (`prs_by_sha`), а состав файлов — ПОНОМЕРНО (`files_by_pr`). Пока
    ответы были одним значением на любой аргумент, фикстура описывала
    вход, которого в бою не бывает: correction всегда трогал анкер, и
    поузловой §I7 проверялся входом, на котором он неотличим от
    bundle-wide. Скаляры (`commit`/`prs`/`files`) остались дефолтом
    «одинаково на всё» — их достаточно там, где предмет теста не в
    различении.
    """

    def __init__(
        self,
        commit="c1",
        prs=None,
        files=None,
        facts=None,
        commits=None,
        prs_by_sha=None,
        files_by_pr=None,
        branch_prs=None,
    ):
        super().__init__()
        self.commit, self.prs = commit, (prs if prs is not None else [])
        # Точечные переопределения скаляров: путь → SHA, SHA → список PR,
        # номер PR → состав файлов.
        self.commits = dict(commits or {})
        self.prs_by_sha = dict(prs_by_sha or {})
        self.files_by_pr = dict(files_by_pr or {})
        # Ветка → номер PR для `find_pr`: вторая линия опознания
        # собственных доставок (§I7 шаг 3) резолвит ИМЕННО так.
        self.branch_prs = dict(branch_prs or {})
        # Состав файлов PR (§I7, шаг 5): по умолчанию названный PR ТРОГАЛ
        # анкер — на пути возобновления состав приезжает из намерения
        # ревизии, и этот дефолт ему соответствует.
        self.files = [_ANCHOR_REL] if files is None else files
        # Ответ `pr_facts` настраиваемый (F-04 финального ревью): пока он
        # был ОДНИМ значением «вмержен, подпись полна», обе проверки шага 4
        # §I7 снимались мутацией незаметно — ветвление по этим полям
        # физически не могло сработать ни в одном тесте.
        self.facts = _FULL_FACTS if facts is None else facts
        # Пути, по которым спрашивали провенанс: `anchor_rel` выводится из
        # ТЕРМИНАЛЬНОГО узла активного DAG, и без записи аргумента этот
        # вывод ничем не удерживался.
        self.touched: list[str] = []

    def last_commit_touching(self, target_dir, rel_path):
        self.touched.append(rel_path)
        return self.commits.get(rel_path, self.commit)

    def prs_containing_commit(self, repo_slug, sha):
        self.calls.append(("prs_containing_commit", sha))
        return list(self.prs_by_sha.get(sha, self.prs))

    def find_pr(self, repo_slug, branch, *, any_state=False):
        self.calls.append(("find_pr", branch))
        return self.branch_prs.get(branch)

    def pr_facts(self, repo_slug, pr):
        # Подпись живёт ЗДЕСЬ, а не в списке PR-ов по коммиту (ревью #164),
        # и ЗАВИСИТ ОТ НОМЕРА PR (`_pr_signature`): одинаковый ответ на
        # любой номер делал бандл-PR и correction-PR
        # неразличимыми. `None` в шаблоне `facts` сохраняется — им тесты
        # проверяют «подпись неполна».
        self.calls.append(("pr_facts", pr))
        facts = dict(self.facts)
        by, at = _pr_signature(pr)
        if facts.get("mergedBy") is not None:
            facts["mergedBy"] = {"login": by}
        if facts.get("mergedAt") is not None:
            facts["mergedAt"] = at
        return facts


_MERGED_PR = {
    "number": 403,
    "state": "MERGED",
    "baseRefName": "master",
    "mergedAt": "2026-09-09T05:00:00Z",
    "mergedBy": "andrei-shtanakov",
    "mergeCommit": "c1",
}


def _ledger_with_delivery(state, **op) -> None:
    """Леджер прогона с завершённой доставкой v1 (номер PR — в записи)."""
    from governance import run_state as rs

    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, **op}
    rs.save(state)


# --- _previous_dag (§I8: сверка активного DAG предыдущей доставки) --------


_BASE_SHA = "base-sha-фикстуры"
_SPEC_REL = "spec/WS-alpha-7-tasks.md"


class _ShowFileOps:
    """Минимальный фейк ops для _previous_dag: только show_file.

    Настоящий git здесь не подключаем — Task 5 его тоже не подключала для
    этих тестов, а `show_file` тестируется отдельно (Ops-тесты, реальный
    временный репо).

    Аргументы НЕ игнорируются (F-12 финального ревью): текст отдаётся
    только за спеку В BASE, всё прочее — `None`, как настоящий
    `git show`. Пока стаб отвечал одно и то же на любые ref/path,
    подмена и ref'а, и пути проходила незаметно, а в проде она даёт
    `None` ⇒ `"unavailable"` ⇒ сверка §I8 не производится вовсе —
    fail-OPEN на инварианте, заявленном fail-closed.
    """

    def __init__(self, text: str | None) -> None:
        self._text = text
        self.calls: list[tuple] = []

    def show_file(self, target_dir: str, ref: str, path: str) -> str | None:
        self.calls.append(("show_file", ref, path))
        if (ref, path) != (_BASE_SHA, _SPEC_REL):
            return _bundle_from_tree(target_dir, path)
        return self._text


def _spec_text(traces_to: str) -> str:
    return f"---\nspec_stage: tasks\ntraces_to:\n- {traces_to}\n---\n\nbody\n"


def test_previous_dag_from_revision_record(tmp_path, monkeypatch) -> None:
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    prev = {"dag": [list(x) for x in tb._BUNDLE_DAG]}
    dag, source, _reason = tb._previous_dag(
        state,
        _ShowFileOps(None),
        prev,
        state.target_dir,
        state.bundle_dir,
        _BASE_SHA,
    )
    assert source == "previous_delivery"
    assert dag == tb._BUNDLE_DAG


def test_previous_dag_derived_from_bundle_composition(tmp_path, monkeypatch) -> None:
    """Легаси-v1 без записи dag: состав каталога совпадает ровно с одним
    вариантом _dag_for, И traces_to доставленной спеки указывает на его
    якорь."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    ops = _ShowFileOps(_spec_text("decomposition"))
    dag, source, _reason = tb._previous_dag(
        state,
        ops,
        {"pr": 5},
        state.target_dir,
        state.bundle_dir,
        _BASE_SHA,
    )
    assert source == "derived_from_spec"
    assert dag == tb._BUNDLE_DAG
    # Спрошено ИМЕННО то место (F-12): спека в base, а не в HEAD и не по
    # соседнему пути. Неверный ref/путь в проде даёт None ⇒ "unavailable"
    # ⇒ сверка §I8 не производится вовсе — fail-OPEN на инварианте,
    # который заявлен fail-closed.
    assert ops.calls == [("show_file", _BASE_SHA, _SPEC_REL)]


def test_previous_dag_unavailable_when_composition_matches_nothing(
    tmp_path, monkeypatch
) -> None:
    """Состав, отфильтрованный по известным именам, не сходится ни с одним
    вариантом `_dag_for` → `(None, "unavailable")`.

    До правки devtools#173 этот тест клал СЮДА посторонний `99-alien.md`:
    состав до фильтрации по известным именам совпадал со всеми `.md`
    каталога, и посторонний файл ломал точное равенство — это и был сам
    дефект (FR-01), а не сценарий «состав не сошёлся». Теперь посторонний
    файл фильтруется и матчинг не трогает (см. BEH-01/BEH-02); настоящее
    «не сошлось» — недостающий узел, который не даёт совпасть НИ с одним
    из четырёх известных вариантов (полный, префиксы 3/4, `LEGACY5`)."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    (Path(state.target_dir) / state.bundle_dir / "15-behaviour-spec.md").unlink()
    ops = _ShowFileOps(_spec_text("decomposition"))
    dag, source, _reason = tb._previous_dag(
        state,
        ops,
        {"pr": 5},
        state.target_dir,
        state.bundle_dir,
        _BASE_SHA,
    )
    assert (dag, source) == (None, "unavailable")


def test_previous_dag_refuses_when_bundle_dir_missing(tmp_path, monkeypatch) -> None:
    """Каталога бандла нет — отказ с путём, а не сырой FileNotFoundError.

    Ветка вывода состава исполняется для ЛЮБОЙ сегодняшней v1
    (`deliver_for_run` поле `dag` не пишет), и `_previous_dag` — первый
    код переиздания, который вообще трогает каталог бандла (он раньше и
    `_resolve_correction_pr`, и `_prospective_anchor` с его
    `_check_bundle_composition`). `iterdir()` на несуществующем каталоге
    бросал `FileNotFoundError` мимо `except RuntimeError` в `main`.
    «unavailable» здесь тоже неверен: §I8 зовёт неудачей вывода
    несошедшиеся ИСТОЧНИКИ, а не отсутствие предмета переиздания."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    shutil.rmtree(Path(state.target_dir) / state.bundle_dir)
    ops = _ShowFileOps(_spec_text("decomposition"))
    with pytest.raises(RuntimeError, match="the bundle directory") as exc:
        tb._previous_dag(
            state,
            ops,
            {"pr": 5},
            state.target_dir,
            state.bundle_dir,
            _BASE_SHA,
        )
    assert state.bundle_dir in str(exc.value)
    assert "run.json" in str(exc.value)  # процедура, не только факт
    assert ops.calls == []  # до чтения спеки не дошло


def test_previous_dag_legacy_requires_delivered_spec(tmp_path, monkeypatch) -> None:
    """Спеки в base нет (show_file -> None) → (None, "unavailable"),
    хотя состав каталога совпал ровно с одним вариантом."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    ops = _ShowFileOps(None)
    dag, source, _reason = tb._previous_dag(
        state,
        ops,
        {"pr": 5},
        state.target_dir,
        state.bundle_dir,
        _BASE_SHA,
    )
    assert (dag, source) == (None, "unavailable")


def test_previous_dag_legacy_rejects_anchor_mismatch(tmp_path, monkeypatch) -> None:
    """Состав каталога дал 6-узловой вариант (якорь decomposition), а
    traces_to доставленной спеки — behaviour-spec → (None, "unavailable")."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    ops = _ShowFileOps(_spec_text("behaviour-spec"))
    dag, source, _reason = tb._previous_dag(
        state,
        ops,
        {"pr": 5},
        state.target_dir,
        state.bundle_dir,
        _BASE_SHA,
    )
    assert (dag, source) == (None, "unavailable")


def test_previous_dag_legacy_unparsable_frontmatter(tmp_path, monkeypatch) -> None:
    """show_file вернул текст без frontmatter → (None, "unavailable")."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    ops = _ShowFileOps("no frontmatter here\n")
    dag, source, _reason = tb._previous_dag(
        state,
        ops,
        {"pr": 5},
        state.target_dir,
        state.bundle_dir,
        _BASE_SHA,
    )
    assert (dag, source) == (None, "unavailable")


def test_previous_dag_legacy_broken_yaml_is_unavailable(tmp_path, monkeypatch) -> None:
    """Разделители целы, YAML битый → §6-путь `(None, "unavailable")`.

    Соседний тест подаёт текст БЕЗ frontmatter (ValueError-ветка); сбой
    парсера летел `yaml.YAMLError` мимо `except ValueError` здесь и
    ронял переиздание трейсбеком вместо объявленного fail-closed."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    ops = _ShowFileOps("---\nspec_stage: tasks\ntraces_to: [a, b\n---\n\nx\n")
    dag, source, _reason = tb._previous_dag(
        state,
        ops,
        {"pr": 5},
        state.target_dir,
        state.bundle_dir,
        _BASE_SHA,
    )
    assert (dag, source) == (None, "unavailable")


def test_previous_dag_legacy_rejects_malformed_traces_to(tmp_path, monkeypatch) -> None:
    """traces_to не список (строка вместо списка) и traces_to — пустой
    список: обе формы дают (None, "unavailable"), а не «совпало» — состав
    каталога один совпадает ровно с одним вариантом (_target — полный
    6-узловой бандл), поэтому отказ здесь ТОЛЬКО из-за формы traces_to."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    not_a_list = "---\nspec_stage: tasks\ntraces_to: decomposition\n---\n\nbody\n"
    empty_list = "---\nspec_stage: tasks\ntraces_to: []\n---\n\nbody\n"
    for text in (not_a_list, empty_list):
        ops = _ShowFileOps(text)
        dag, source, _reason = tb._previous_dag(
            state,
            ops,
            {"pr": 5},
            state.target_dir,
            state.bundle_dir,
            _BASE_SHA,
        )
        assert (dag, source) == (None, "unavailable")


# --- _reconcile_revision / _recover_commit (§I3, §I3.1) -------------------


def test_reconcile_completed_open_pr_returns_it():
    """completed + её PR реально OPEN → вернуть его.

    Факты PR приходят аргументом (C-8): решение по §I3 — чистая функция,
    её ветвление проверяется без стабов ops, а то, что факты реально
    запрашиваются, держит интеграционный
    `test_supersede_returns_existing_pr_when_revision_completed`."""
    from governance import task_bridge as tb

    op = {
        "status": "completed",
        "pr": 42,
        "base_sha": "s",
        "branch": "spec/WS-alpha-7-tasks-v2",
    }
    facts = {"state": "OPEN", "headRefOid": "h"}
    assert tb._reconcile_revision(2, op, "s", 42, facts) == "return_pr"


def test_reconcile_started_merged_pr_completes():
    """started + её PR смержен, идентичность (headRefOid) сошлась → "complete".

    Строка §I3, до фикс-круга 1 не покрытая ни одним тестом (major #1)."""
    from governance import task_bridge as tb

    op = {
        "status": "started",
        "base_sha": "s",
        "head_sha": "h",
        "branch": "spec/WS-alpha-7-tasks-v2",
    }
    facts = {"state": "MERGED", "headRefOid": "h"}
    assert tb._reconcile_revision(2, op, "s", 7, facts) == "complete"


def test_reconcile_completed_closed_unmerged_fails_closed():
    """ "любое" состояние ревизии в таблице §I3 включает completed.

    PR закрыт без мержа отказывает и после успешной доставки, не только
    для started (фикс-круг 1, добавление #3)."""
    from governance import task_bridge as tb

    op = {
        "status": "completed",
        "pr": 42,
        "base_sha": "s",
        "branch": "spec/WS-alpha-7-tasks-v2",
    }
    with pytest.raises(RuntimeError, match="rejected"):
        tb._reconcile_revision(2, op, "s", 42, {"state": "CLOSED"})


def test_reconcile_completed_identity_mismatch_fails_closed():
    """Идентичность сверяется и для completed, не только для started.

    Тот же общий шаг таблицы §I3 (фикс-круг 1, добавление #3, вторая
    половина)."""
    from governance import task_bridge as tb

    op = {
        "status": "completed",
        "pr": 42,
        "base_sha": "s",
        "head_sha": "mine",
        "branch": "spec/WS-alpha-7-tasks-v2",
    }
    facts = {"state": "OPEN", "headRefOid": "someone-else"}
    with pytest.raises(RuntimeError, match="identity"):
        tb._reconcile_revision(2, op, "s", 42, facts)


def test_reconcile_started_open_pr_same_base_continues():
    from governance import task_bridge as tb

    op = {
        "status": "started",
        "base_sha": "s",
        "head_sha": "h",
        "tasks_blob": "b",
        "branch": "spec/WS-alpha-7-tasks-v2",
    }
    facts = {"state": "OPEN", "headRefOid": "h"}
    assert tb._reconcile_revision(2, op, "s", 7, facts) == "continue"


def test_reconcile_started_open_pr_shifted_base_fails_closed():
    from governance import task_bridge as tb

    op = {"status": "started", "base_sha": "old", "head_sha": "h", "branch": "b"}
    facts = {"state": "OPEN", "headRefOid": "h"}
    with pytest.raises(RuntimeError, match="--abandon-revision"):
        tb._reconcile_revision(2, op, "new", 7, facts)


def test_reconcile_closed_unmerged_fails_closed():
    from governance import task_bridge as tb

    op = {"status": "started", "base_sha": "s", "branch": "b"}
    with pytest.raises(RuntimeError, match="rejected"):
        tb._reconcile_revision(2, op, "s", 7, {"state": "CLOSED"})


def test_reconcile_identity_mismatch_fails_closed():
    from governance import task_bridge as tb

    op = {"status": "started", "base_sha": "s", "head_sha": "mine", "branch": "b"}
    facts = {"state": "OPEN", "headRefOid": "someone-else"}
    with pytest.raises(RuntimeError, match="identity"):
        tb._reconcile_revision(2, op, "s", 7, facts)


def test_reconcile_missing_head_ref_oid_fails_closed():
    """Пустой `headRefOid` при записанном `head_sha` — отказ, не «сошлось».

    §I3 объявляет зелёной сошедшуюся сверку, а не «сверить не удалось»:
    иначе ревизия завершается ЧУЖИМ PR, которому приписывается anchor
    нашего намерения, и гейт §I5 «апстрим не менялся» опирается на
    доставку, которой не было. Слой `ops` присутствия поля не гарантирует
    (`pr_facts` отдаёт сырой gh-JSON). Соседний fail-open в
    `_delivered_anchor` сознателен и сюда не переносится: там факт лишь
    записывается неизвестным.
    """
    from governance import task_bridge as tb

    op = {"status": "started", "base_sha": "s", "head_sha": "mine", "branch": "b"}
    with pytest.raises(RuntimeError, match="the identity cannot be verified"):
        tb._reconcile_revision(2, op, "s", 7, {"state": "MERGED"})


def test_reconcile_started_no_pr_shifted_base_abandons():
    from governance import task_bridge as tb

    op = {"status": "started", "base_sha": "old", "branch": "b"}
    assert tb._reconcile_revision(2, op, "new", None, {}) == "abandon_and_next"


def test_reconcile_started_no_pr_same_base_continues():
    """§I3 «started | нет PR | base совпал» → восстановление по §I3.1.

    Обратная сторона предыдущего теста: без неё «сдвинулся» и «не
    сдвинулся» неразличимы."""
    from governance import task_bridge as tb

    op = {"status": "started", "base_sha": "s", "branch": "b"}
    assert tb._reconcile_revision(2, op, "s", None, {}) == "continue"


def test_recover_commit_accepts_matching_local_commit(tmp_path, monkeypatch):
    """head_sha: null, но подходящий коммит есть — принимается, не пересоздаётся."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {
        "head_sha": None,
        "base_sha": "base1",
        "tasks_blob": "blob1",
        "branch": "spec/WS-alpha-7-tasks-v2",
    }

    class _Ops(_ReconOps):
        def rev_parse(self, target_dir, ref):
            return "commit1" if "tasks-v2" in ref else None

        def commit_parent(self, target_dir, sha):
            return "base1"

        def blob_in_commit(self, target_dir, sha, rel_path):
            return "blob1"

    # Возврата нет (F-03): прод его не читал, а тесты утверждали значение,
    # которого нет в поведении — мутация `return "phantom"` была зелёной.
    assert tb._recover_commit(state, _Ops(), 2, op) is None


def test_recover_commit_branch_at_base_means_no_commit_yet(tmp_path, monkeypatch):
    """§I3.1 «null | подходящего коммита нет»: ветка стоит на base.

    `deliver` создаёт ветку (`ensure_branch` от HEAD = base) ЗАДОЛГО до
    коммита, и падение в этом окне оставляет ветку ровно на `base_sha`.
    До фикса (blocker C-2) сверка брала родителя базы, он `base_sha` не
    равен никогда, и собственная ветка ревизии объявлялась чужой —
    ревизия становилась неремонтируемой штатным путём."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {
        "head_sha": None,
        "base_sha": "base1",
        "tasks_blob": None,
        "branch": "spec/WS-alpha-7-tasks-v2",
    }

    class _Ops(_ReconOps):
        def rev_parse(self, target_dir, ref):
            # ensure_branch создал ветку от base — она на base и стоит.
            return "base1" if "tasks-v2" in ref else None

        def commit_parent(self, target_dir, sha):
            return "родитель-базы"

        def blob_in_commit(self, target_dir, sha, rel_path):
            return "блоб-v1-спеки"

    assert tb._recover_commit(state, _Ops(), 2, op) is None


def test_recover_commit_branch_at_base_after_blob_written(tmp_path, monkeypatch):
    """То же окно, но `tasks_blob` уже записан хуком `before_commit`.

    Различитель «коммита ещё нет» — ветка на `base_sha`, а не пустой
    `tasks_blob`: между `before_commit` и `commit_paths` блоб в намерении
    есть, а коммита ещё нет."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {
        "head_sha": None,
        "base_sha": "base1",
        "tasks_blob": "blob1",
        "branch": "spec/WS-alpha-7-tasks-v2",
    }

    class _Ops(_ReconOps):
        def rev_parse(self, target_dir, ref):
            return "base1" if "tasks-v2" in ref else None

        def commit_parent(self, target_dir, sha):
            return "родитель-базы"

        def blob_in_commit(self, target_dir, sha, rel_path):
            return "блоб-v1-спеки"

    assert tb._recover_commit(state, _Ops(), 2, op) is None


def test_recover_commit_moved_branch_message_claims_only_local_head(
    tmp_path, monkeypatch
):
    """§I3.1 «записан | head отличается»: сверяется ЛОКАЛЬНЫЙ head.

    Remote-голова не запрашивается нигде (`ops.rev_parse` резолвит
    refs/heads/), поэтому обещать её в диагностике нельзя — минор C-3."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {
        "head_sha": "наш-коммит",
        "base_sha": "base1",
        "branch": "spec/WS-alpha-7-tasks-v2",
    }

    class _Ops(_ReconOps):
        def rev_parse(self, target_dir, ref):
            return "чужой-коммит" if "tasks-v2" in ref else None

    with pytest.raises(RuntimeError, match="moved from outside") as exc:
        tb._recover_commit(state, _Ops(), 2, op)
    assert "remote" not in str(exc.value)


def test_recover_commit_refuses_recorded_head_without_local_branch(
    tmp_path, monkeypatch
):
    """§I3.1 «записан | ветки в клоне нет» — fail-closed.

    Гвард зовётся только на пути переиздания (PR ревизии не найден),
    поэтому опознать коммит здесь нечем: живого PR с `headRefOid` нет.
    Доставка дошла до `push_branch` (ветка на remote, `head_sha` durable)
    и упала на `create_draft_pr`; оператор возобновляет из клона, где
    ЛОКАЛЬНОЙ ветки нет. Молчаливый пропуск вёл к пересозданию ветки от
    base и НОВОМУ коммиту (тот же tree, другой committer date ⇒ другой
    SHA), а `after_commit` затирал бы `head_sha` намерения — §I3 зовёт
    его единственным фактом опознания ревизии в удалённой ветке."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {
        "head_sha": "запушенный-коммит",
        "base_sha": "base1",
        "branch": "spec/WS-alpha-7-tasks-v2",
    }

    class _Ops(_ReconOps):
        def rev_parse(self, target_dir, ref):
            return None  # ветки ревизии в этом клоне нет

    with pytest.raises(RuntimeError, match="is absent in this clone") as exc:
        tb._recover_commit(state, _Ops(), 2, op)
    assert "--abandon-revision 2" in str(exc.value)


def test_recover_commit_refuses_foreign_commit(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {
        "head_sha": None,
        "base_sha": "base1",
        "tasks_blob": "blob1",
        "branch": "spec/WS-alpha-7-tasks-v2",
    }

    class _Ops(_ReconOps):
        def rev_parse(self, target_dir, ref):
            return "commitX" if "tasks-v2" in ref else None

        def commit_parent(self, target_dir, sha):
            return "OTHER-BASE"

        def blob_in_commit(self, target_dir, sha, rel_path):
            return "blob1"

    with pytest.raises(RuntimeError, match="a foreign commit"):
        tb._recover_commit(state, _Ops(), 2, op)


def test_recover_commit_refuses_right_parent_wrong_blob(tmp_path, monkeypatch):
    """Вторая половина сверки идентичности §I3.1: родитель ТОТ, блоб чужой.

    Соседний тест ломает только родителя, и пока это был единственный
    случай, условие по `tasks_blob` можно было удалить из реализации
    незаметно (F-02 финального ревью, мутация M09 — зелёная). А ведь
    ровно ради этой половины `tasks_blob` пишется отдельным хуком
    `before_commit`: коммит с правильным родителем, но с ЧУЖИМ
    содержимым `spec/<ws-id>-tasks.md` (кто-то коммитнул поверх base в
    ту же ветку) иначе принимается за собственный коммит ревизии, и
    возобновление доставки достраивает PR поверх чужой работы."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    op = {
        "head_sha": None,
        "base_sha": "base1",
        "tasks_blob": "blob1",
        "branch": "spec/WS-alpha-7-tasks-v2",
    }

    class _Ops(_ReconOps):
        def rev_parse(self, target_dir, ref):
            return "commitX" if "tasks-v2" in ref else None

        def commit_parent(self, target_dir, sha):
            return "base1"  # родитель СОВПАЛ с намерением

        def blob_in_commit(self, target_dir, sha, rel_path):
            return "blobX"  # а содержимое спеки — чужое

    with pytest.raises(RuntimeError, match="a foreign commit"):
        tb._recover_commit(state, _Ops(), 2, op)


# --- deliver_superseded: сборка переиздания (Task 7) ----------------------


class _SupersedeOps(_ProvOps):
    """Стаб на базе `_ProvOps` для `deliver_superseded`: живого git нет,
    примитивы восстановления коммита/идентичности возвращают None —
    ветвление на "коммита ещё нет" (`_recover_commit`) и "PR не найден"
    (`_reconcile_revision`), не на чужую работу под тем же именем.
    `find_pr` наследуется от `_ProvOps`: по умолчанию карта веток пуста,
    то есть PR-а по ветке нет.

    `rev_parse` наследуется от `_StubOps` (Task 7b): "HEAD" → синтетический
    `base-sha-1` (иначе fail-closed гард §I2 останавливает переиздание до
    предмета теста), ветка ревизии → None, то есть коммита ещё нет."""

    def commit_parent(self, target_dir, sha):
        return None

    def blob_in_commit(self, target_dir, sha, rel_path):
        return None

    def show_file(self, target_dir, ref, path):
        # Спека v1 в base доставлена (фикстура объявляет v1 доставленной),
        # её якорь — decomposition: `_previous_dag` выводит состав по
        # каталогу И этому якорю (dag_source = derived_from_spec).
        #
        # Аргументы сверяются, а не игнорируются (F-12): «в base» —
        # `base-sha-1`, тот же SHA, что `rev_parse("HEAD")` отдаёт ДО
        # коммита. Спросив не то место, прод получил бы None и молча
        # ушёл в "unavailable", отменив сверку §I8.
        self.calls.append(("show_file", ref, path))
        if (ref, path) != ("base-sha-1", _SPEC_REL):
            return _bundle_from_tree(target_dir, path)
        return _spec_text("decomposition")

    def show_file_for_carry(self, target_dir, ref, path):
        self.calls.append(("show_file_for_carry", ref, path))
        return self.show_file(target_dir, ref, path)


# --- §I8 наблюдаемое поведение переиздания (BEH-01..18, devtools#173) -----
#
# `_previous_dag` изолированно проверен выше; здесь — наблюдаемое поведение
# ЦЕЛОГО `deliver_superseded`, которое сценарии и требуют (BEH-01 прямо:
# «сценарий читает вывод переиздания, а не промежуточный результат вывода
# состава»). Каталог бандла в каждом сценарии — настоящий каталог на диске
# (создан `_target`), посторонний файл — настоящий файл (**NFR-02**).


_SKIP_I8_PREFIX = "the §I8 comparison was not performed (comparison: unavailable): "
_REFUSAL_I8 = "this is not a reissue but another delivery"
_REFUSAL_COMPOSITION = "author the missing nodes"


def _add_file(name: str, text: str = "# заметка автора\n"):
    def _mutate(bundle: Path) -> None:
        (bundle / name).write_text(text, encoding="utf-8")

    return _mutate


def _remove_file(name: str):
    def _mutate(bundle: Path) -> None:
        (bundle / name).unlink()

    return _mutate


def _combine(*mutators):
    def _mutate(bundle: Path) -> None:
        for mutator in mutators:
            mutator(bundle)

    return _mutate


def _i8_refused(result: object) -> bool:
    return isinstance(result, RuntimeError) and _REFUSAL_I8 in str(result)


def _deliver_over_bundle(
    root: Path,
    monkeypatch,
    capsys,
    *,
    mutate_bundle=None,
    op: dict | None = None,
    ops_factory=None,
) -> tuple[object, str]:
    """Прогоняет `deliver_superseded` над легаси-v1 доставкой (без записи
    `dag`, если не передано в `op`) и возвращает (`SupersedeResult` либо
    пойманное `RuntimeError`, объединённый вывод прогона) — то самое
    наблюдаемое, которое сравнивают сценарии, а не внутреннее состояние.

    Вывод — stdout И stderr вместе (Q-04/красный дизайн): поток печати
    слова — решение реализации, не предмет сценариев, и тест не должен
    закрепляться на одном потоке."""
    from governance import task_bridge as tb

    state = _recon_state(root, monkeypatch)
    _ledger_with_delivery(state, **(op or {}))
    if mutate_bundle is not None:
        mutate_bundle(Path(state.target_dir) / state.bundle_dir)
    capsys.readouterr()
    ops = ops_factory() if ops_factory else _SupersedeOps(prs=[_MERGED_PR])
    try:
        result: object = tb.deliver_superseded(state, ops)
    except RuntimeError as exc:
        result = exc
    captured = capsys.readouterr()
    return result, captured.out + captured.err


class _SpecTextOps(_SupersedeOps):
    """`_SupersedeOps` с настраиваемым ответом на доставленную tasks-спеку
    в base — ветки U-2…U-5 (§I8) расходятся не составом каталога, а тем,
    что показывает `show_file` по спеке, а не по бандлу."""

    def __init__(self, spec_text: str | None, **kw) -> None:
        super().__init__(**kw)
        self._spec_text_override = spec_text

    def show_file(self, target_dir: str, ref: str, path: str) -> str | None:
        if (ref, path) == ("base-sha-1", _SPEC_REL):
            self.calls.append(("show_file", ref, path))
            return self._spec_text_override
        return super().show_file(target_dir, ref, path)


def _unavailable_inputs(tmp_path: Path, monkeypatch, capsys) -> dict[str, str]:
    """Пять входов, по одному на каждую ветку `unavailable` по существу
    (**U-1**…**U-5**, общие допущения behaviour-spec) — каждый в своём
    каталоге; возвращает вывод каждого прогона."""
    outputs: dict[str, str] = {}

    # U-1: состав каталога (после фильтрации по известным именам) не
    # сходится ни с одним из четырёх известных вариантов DAG.
    _, out = _deliver_over_bundle(
        tmp_path / "u1",
        monkeypatch,
        capsys,
        mutate_bundle=_remove_file("15-behaviour-spec.md"),
    )
    outputs["U-1"] = out

    # U-2: доставленной tasks-спеки нет в base.
    _, out = _deliver_over_bundle(
        tmp_path / "u2",
        monkeypatch,
        capsys,
        ops_factory=lambda: _SpecTextOps(None, prs=[_MERGED_PR]),
    )
    outputs["U-2"] = out

    # U-3: frontmatter доставленной tasks-спеки не разбирается.
    _, out = _deliver_over_bundle(
        tmp_path / "u3",
        monkeypatch,
        capsys,
        ops_factory=lambda: _SpecTextOps(
            "no frontmatter here\n",
            prs=[_MERGED_PR],
        ),
    )
    outputs["U-3"] = out

    # U-4: traces_to пуст (форма, отвергаемая наравне с «не список»).
    _, out = _deliver_over_bundle(
        tmp_path / "u4",
        monkeypatch,
        capsys,
        ops_factory=lambda: _SpecTextOps(
            "---\nspec_stage: tasks\ntraces_to: []\n---\n\nbody\n",
            prs=[_MERGED_PR],
        ),
    )
    outputs["U-4"] = out

    # U-5: якорь traces_to не совпал с терминальным узлом кандидата.
    _, out = _deliver_over_bundle(
        tmp_path / "u5",
        monkeypatch,
        capsys,
        ops_factory=lambda: _SpecTextOps(
            _spec_text("behaviour-spec"),
            prs=[_MERGED_PR],
        ),
    )
    outputs["U-5"] = out

    return outputs


def test_beh01_stray_readme_does_not_change_supersede_outcome(
    tmp_path, monkeypatch, capsys
) -> None:
    from governance import task_bridge as tb

    plain_result, plain_out = _deliver_over_bundle(
        tmp_path / "plain",
        monkeypatch,
        capsys,
    )
    readme_result, readme_out = _deliver_over_bundle(
        tmp_path / "readme",
        monkeypatch,
        capsys,
        mutate_bundle=_add_file("README.md"),
    )
    assert plain_result == readme_result == tb.SupersedeResult("delivered", 77)
    assert _SKIP_I8_PREFIX not in plain_out
    assert _SKIP_I8_PREFIX not in readme_out


def test_beh02_author_note_shaped_like_a_node_does_not_change_outcome(
    tmp_path, monkeypatch, capsys
) -> None:
    """Как BEH-01, но посторонний файл — не `README.md`, а `40-notes.md`:
    числовой префикс, дефис, `.md` — по форме неотличим от узла. Граница
    объявлена по принадлежности имени известному составу, а не по «похоже
    на служебное» — правка, опознающая посторонний файл по форме имени,
    прошла бы BEH-01 и обязана провалить этот сценарий."""
    from governance import task_bridge as tb

    plain_result, plain_out = _deliver_over_bundle(
        tmp_path / "plain",
        monkeypatch,
        capsys,
    )
    notes_result, notes_out = _deliver_over_bundle(
        tmp_path / "notes",
        monkeypatch,
        capsys,
        mutate_bundle=_add_file("40-notes.md"),
    )
    assert plain_result == notes_result == tb.SupersedeResult("delivered", 77)
    assert _SKIP_I8_PREFIX not in plain_out
    assert _SKIP_I8_PREFIX not in notes_out


def test_beh03_i8_check_runs_and_passes_with_stray_file(
    tmp_path, monkeypatch, capsys
) -> None:
    from governance import task_bridge as tb

    result, out = _deliver_over_bundle(
        tmp_path,
        monkeypatch,
        capsys,
        mutate_bundle=_add_file("README.md"),
    )
    assert result == tb.SupersedeResult("delivered", 77)
    assert _REFUSAL_I8 not in out
    assert _SKIP_I8_PREFIX not in out


def test_beh04_real_mismatch_still_refuses_with_and_without_stray_file(
    tmp_path, monkeypatch, capsys
) -> None:
    plain_result, _ = _deliver_over_bundle(
        tmp_path / "plain",
        monkeypatch,
        capsys,
        mutate_bundle=_remove_file("25-acceptance.md"),
    )
    stray_result, _ = _deliver_over_bundle(
        tmp_path / "stray",
        monkeypatch,
        capsys,
        mutate_bundle=_combine(
            _remove_file("25-acceptance.md"),
            _add_file("README.md"),
        ),
    )
    for result in (plain_result, stray_result):
        assert isinstance(result, RuntimeError)
        assert _REFUSAL_I8 in str(result)


def test_beh05_refusal_is_attributed_to_i8_not_composition_check(
    tmp_path, monkeypatch, capsys
) -> None:
    result, out = _deliver_over_bundle(
        tmp_path,
        monkeypatch,
        capsys,
        mutate_bundle=_remove_file("25-acceptance.md"),
    )
    assert isinstance(result, RuntimeError)
    assert _REFUSAL_I8 in str(result)
    assert _REFUSAL_COMPOSITION not in str(result)
    assert _REFUSAL_COMPOSITION not in out


def test_beh06_no_skip_word_on_either_settled_outcome(
    tmp_path, monkeypatch, capsys
) -> None:
    """И прошедшая (BEH-03), и отказавшая (BEH-04) сверка — на обоих путях
    состоявшейся сверки §I8 слова о пропуске нет ни разу, ни с посторонним
    файлом в каталоге, ни без него."""
    _, passed_plain = _deliver_over_bundle(
        tmp_path / "p-plain",
        monkeypatch,
        capsys,
    )
    _, passed_stray = _deliver_over_bundle(
        tmp_path / "p-stray",
        monkeypatch,
        capsys,
        mutate_bundle=_add_file("README.md"),
    )
    _, failed_plain = _deliver_over_bundle(
        tmp_path / "f-plain",
        monkeypatch,
        capsys,
        mutate_bundle=_remove_file("25-acceptance.md"),
    )
    _, failed_stray = _deliver_over_bundle(
        tmp_path / "f-stray",
        monkeypatch,
        capsys,
        mutate_bundle=_combine(
            _remove_file("25-acceptance.md"),
            _add_file("README.md"),
        ),
    )
    for out in (passed_plain, passed_stray, failed_plain, failed_stray):
        assert _SKIP_I8_PREFIX not in out


def test_beh09_each_unavailable_branch_prints_word_with_reason(
    tmp_path, monkeypatch, capsys
) -> None:
    outputs = _unavailable_inputs(tmp_path, monkeypatch, capsys)
    for label, out in outputs.items():
        assert _SKIP_I8_PREFIX in out, label
        line = next(ln for ln in out.splitlines() if _SKIP_I8_PREFIX in ln)
        reason = line.split(_SKIP_I8_PREFIX, 1)[1].strip()
        assert reason, label


def test_beh10_skip_does_not_claim_composition_matched(
    tmp_path, monkeypatch, capsys
) -> None:
    """Ни одна из пяти строк не утверждает и не подразумевает совпадения:
    отрицательное «не совпал» (о выводе, не о доставке) сценарии U-1/U-5
    используют по рекомендации дизайна и им не запрещено — запрещено
    именно УТВЕРЖДЕНИЕ совпадения, поэтому граница — по «совпал/совпадает»
    БЕЗ предшествующего отрицания."""
    outputs = _unavailable_inputs(tmp_path, monkeypatch, capsys)
    for label, out in outputs.items():
        line = next(ln for ln in out.splitlines() if _SKIP_I8_PREFIX in ln)
        assert "the composition did not change" not in line, label
        assert re.search(r"(?<!not )match", line) is None, label


def test_beh11_word_present_iff_comparison_was_cancelled(
    tmp_path, monkeypatch, capsys
) -> None:
    from governance import task_bridge as tb

    unavailable_outputs = _unavailable_inputs(
        tmp_path / "u",
        monkeypatch,
        capsys,
    )
    for label, out in unavailable_outputs.items():
        assert _SKIP_I8_PREFIX in out, label

    # previous_delivery (v2, записанный `dag`, совпавший с активным).
    _, v2_out = _deliver_over_bundle(
        tmp_path / "v2",
        monkeypatch,
        capsys,
        op={"dag": [[f, list(u)] for f, u in tb._BUNDLE_DAG], "anchor": "X"},
    )
    assert _SKIP_I8_PREFIX not in v2_out

    # derived_from_spec: совпавший состав (BEH-01) и разошедшийся (BEH-04).
    _, matched_out = _deliver_over_bundle(
        tmp_path / "matched",
        monkeypatch,
        capsys,
    )
    assert _SKIP_I8_PREFIX not in matched_out
    _, mismatched_out = _deliver_over_bundle(
        tmp_path / "mismatched",
        monkeypatch,
        capsys,
        mutate_bundle=_remove_file("25-acceptance.md"),
    )
    assert _SKIP_I8_PREFIX not in mismatched_out


def test_beh12_word_names_check_state_and_reason(tmp_path, monkeypatch, capsys) -> None:
    outputs = _unavailable_inputs(tmp_path, monkeypatch, capsys)
    for label, out in outputs.items():
        line = next(ln for ln in out.splitlines() if _SKIP_I8_PREFIX in ln)
        assert "§I8" in line, label
        assert "comparison: unavailable" in line, label
        reason = line.split(_SKIP_I8_PREFIX, 1)[1].strip()
        assert reason, label


def test_beh13_reasons_are_distinguishable_and_do_not_claim_a_change(
    tmp_path, monkeypatch, capsys
) -> None:
    outputs = _unavailable_inputs(tmp_path, monkeypatch, capsys)
    reasons: dict[str, str] = {}
    for label, out in outputs.items():
        line = next(ln for ln in out.splitlines() if _SKIP_I8_PREFIX in ln)
        reasons[label] = line.split(_SKIP_I8_PREFIX, 1)[1].strip()
    assert len(set(reasons.values())) == len(reasons)
    for label, reason in reasons.items():
        assert "chang" not in reason, label


# Признак ФАКТА, который называет причина каждой ветки U-1…U-5, — основа
# слова, а не его буква (DEL-23): U-1 — вариант состава, U-2 — отсутствие в
# base, U-3 — frontmatter, U-4 — пустое поле, U-5 — несовпавший якорь.
_OWN_REASON = {
    "U-1": "variant",
    "U-2": "base",
    "U-3": "frontmatter",
    "U-4": "empty",
    "U-5": "anchor",
}


def test_beh13_each_input_reads_its_own_reason(tmp_path, monkeypatch, capsys) -> None:
    """DEL-17, ревью integration-PR #443: попарная различность не ловит
    перестановку причин между ветками — «верная строка с чужой причиной»
    (FR-06). Каждый вход обязан нести признак СВОЕЙ причины и ни одного
    признака чужой."""
    outputs = _unavailable_inputs(tmp_path, monkeypatch, capsys)
    for label, out in outputs.items():
        line = next(ln for ln in out.splitlines() if _SKIP_I8_PREFIX in ln)
        reason = line.split(_SKIP_I8_PREFIX, 1)[1]
        assert _OWN_REASON[label] in reason, (label, reason)
        others = [m for k, m in _OWN_REASON.items() if k != label]
        assert not [m for m in others if m in reason], (label, reason)


def test_beh14_historical_v1_without_dag_reaches_i8(
    tmp_path, monkeypatch, capsys
) -> None:
    """FR-07: ревизия без поля `dag` (легаси-v1) сама по себе не отказ и
    не слово — доходит до §I8, как и до правки; слово печатается по исходу
    вывода состава (BEH-11), а не по эпохе записи."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _ledger_with_delivery(state)
    assert "dag" not in rs.load(state.run_id).ops["tasks-deliver"]
    capsys.readouterr()
    result = tb.deliver_superseded(state, _SupersedeOps(prs=[_MERGED_PR]))
    captured = capsys.readouterr()
    out = captured.out + captured.err
    assert result == tb.SupersedeResult("delivered", 77)
    assert _SKIP_I8_PREFIX not in out


def test_beh15_v2_verdict_is_not_moved_by_catalog_contents(
    tmp_path, monkeypatch, capsys
) -> None:
    """Путь v2 (записанный `dag`) отвечает по условию `if recorded: return
    ...` — коротким замыканием ДО того, как функция вообще трогает каталог
    бандла. Содержимое каталога поэтому структурно не может сдвинуть
    вердикт §I8; сценарий предъявляет это тремя вариантами каталога —
    совпадающим, с посторонним файлом и с недостающим узлом, — ни один из
    которых не даёт отказ §I8 (регрессионное основание —
    `test_supersede_dag_mismatch_fails_closed`, NFR-01: тот же путь v2,
    записанный `dag`, даёт отказ §I8 РОВНО когда он расходится с активным,
    независимо от каталога)."""
    from governance import task_bridge as tb

    op = {"dag": [[f, list(u)] for f, u in tb._BUNDLE_DAG], "anchor": "X"}
    matching, _ = _deliver_over_bundle(
        tmp_path / "match",
        monkeypatch,
        capsys,
        op=op,
    )
    stray, _ = _deliver_over_bundle(
        tmp_path / "stray",
        monkeypatch,
        capsys,
        op=op,
        mutate_bundle=_add_file("README.md"),
    )
    missing, _ = _deliver_over_bundle(
        tmp_path / "missing",
        monkeypatch,
        capsys,
        op=op,
        mutate_bundle=_remove_file("25-acceptance.md"),
    )
    for result in (matching, stray, missing):
        assert not _i8_refused(result)


def test_beh16_missing_bundle_dir_is_still_a_distinct_refusal(
    tmp_path, monkeypatch, capsys
) -> None:
    """FR-08: отсутствие самого каталога бандла остаётся прежним отказом
    (называет `bundle_dir`, `target_dir`, base), не `unavailable` и не
    слово о пропуске — «каталога нет» отличимо от «в каталоге нет узлов»."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _ledger_with_delivery(state)
    shutil.rmtree(Path(state.target_dir) / state.bundle_dir)
    capsys.readouterr()
    with pytest.raises(RuntimeError) as exc:
        tb.deliver_superseded(state, _SupersedeOps(prs=[_MERGED_PR]))
    captured = capsys.readouterr()
    out = captured.out + captured.err
    message = str(exc.value)
    assert state.bundle_dir in message
    assert state.target_dir in message
    assert "base" in message
    assert _SKIP_I8_PREFIX not in out
    assert "unavailable" not in message
    assert "bundle composition" not in message


def test_beh18_hermetic_and_uses_real_directories(
    tmp_path, monkeypatch, capsys
) -> None:
    """NFR-02: набор не обращается к сети; каталог бандла — настоящий
    каталог на диске, посторонний файл — настоящий файл (не подменённый
    обход)."""
    import socket

    from governance import task_bridge as tb

    def _no_network(*a, **kw):
        raise AssertionError("сетевой вызов внутри теста §I8")

    monkeypatch.setattr(socket.socket, "connect", _no_network)
    monkeypatch.setattr(socket, "create_connection", _no_network)

    root = tmp_path / "hermetic"
    bundle = root / "alpha/workstreams/WS-alpha-7/spec"
    result, out = _deliver_over_bundle(
        root,
        monkeypatch,
        capsys,
        mutate_bundle=_add_file("README.md"),
    )
    assert (bundle / "README.md").is_file()
    assert (bundle / "00-charter.md").is_file()
    assert result == tb.SupersedeResult("delivered", 77)
    assert _SKIP_I8_PREFIX not in out


def test_supersede_result_refuses_inconsistent_kind() -> None:
    """Тип исхода не даёт собрать невозможное сочетание.

    `SupersedeResult("delivered", None)` напечатался бы у оператора как
    «PR #None», а `("noop", 5)` объявил бы бесследный no-op с номером
    PR — оба состояния не существуют в §I3/§I5."""
    from governance import task_bridge as tb

    with pytest.raises(ValueError, match="is incompatible"):
        tb.SupersedeResult("delivered", None)
    with pytest.raises(ValueError, match="is incompatible"):
        tb.SupersedeResult("noop", 5)


def test_supersede_equal_content_anchor_is_traceless_noop(tmp_path, monkeypatch):
    """Равный `content_anchor`: RC-успех, run.json побайтово прежний.

    Сверка §I5 идёт по `content_anchor` — signature-free хэшу DAG, а не по
    пост-штамповому `anchor`: подпись в него не входит, поэтому равенство
    достижимо БЕЗ единой правки апстрима. `anchor` в записи стоит нарочно
    ДРУГОЙ: он отвечает на вопрос §I2 («те ли байты доставлены») и на §I5
    влиять не должен ни в какую сторону."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    content = tb._content_anchor(state.target_dir, state.bundle_dir, None)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "БЛОБ-ДОСТАВКИ-v1",
        "content_anchor": content,
    }
    rs.save(state)
    before = (rs.run_dir("r-recon") / "run.json").read_bytes()
    ops = _ProvOps(prs=[_MERGED_PR])
    result = tb.deliver_superseded(state, ops)
    after = (rs.run_dir("r-recon") / "run.json").read_bytes()
    assert result == tb.SupersedeResult("noop")
    assert before == after
    # §I5 стоит ВЫШЕ §I7: провенанс не разрешался вовсе. Утверждение
    # именно о вызовах, а не только об исходе: пока сверка шла ПОСЛЕ
    # поиска correction-PR, «последним, кто трогал анкер» оказывался
    # штамп-коммит нашего же tasks-PR — на нём дефект и стоял.
    assert ops.touched == []
    assert not [c for c in ops.calls if c[0] == "prs_containing_commit"]
    # `pr_facts` по PR первой доставки (#5) — это §I3, не §I7; предмет
    # утверждения — что фактов correction-PR (#403) никто не спрашивал.
    assert ("pr_facts", 403) not in ops.calls


def test_supersede_changed_anchor_opens_new_branch_and_pr(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb
    from governance.stale_adapter import blob_sha1

    state = _supersede_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "СТАРЫЙ-ДРУГОЙ",
    }
    rs.save(state)
    ops = _SupersedeOps(prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("delivered", 77)
    assert ("ensure_branch", "spec/WS-alpha-7-tasks-v2") in ops.calls
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["status"] == "completed"
    assert saved["supersedes"] == 1
    # Поля записи, а не только PR и ветка (minor ревью Task 7, B10):
    # незаполненные head_sha/tasks_blob раньше не ловились ничем.
    delivered = (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").read_text(
        encoding="utf-8"
    )
    assert saved["head_sha"] == "commit-sha-1"  # SHA коммита, не базы
    assert saved["tasks_blob"] == blob_sha1(delivered)
    assert saved["tasks_version"] == 2
    assert saved["prospective_anchor"] == saved["anchor"]
    assert saved["dag_source"] == "derived_from_spec"
    assert rs.load("r-recon").ops["tasks-deliver"]["pr"] == 5  # v1 цела


# --- §I7 на РЕАЛЬНОМ состоянии base: бандл уже проштампован ---------------
#
# Все supersede-тесты выше стартуют с бандла в `status: draft` (так его
# кладёт `_target`), и штамп в них срабатывает обычной веткой. Боевого
# входа это не описывает: доставка v1 штампует узлы и коммитит их в свой
# же tasks-PR, человек его мержит — значит на момент переиздания в base
# лежит бандл со `status: approved` и подписью ПРЕДЫДУЩЕЙ доставки.
# Хелперы ниже приводят фикстуру ровно в это состояние.

_PREV_MERGER = "prev-bundle-merger"
_PREV_MERGED_AT = "2026-09-01T00:00:00Z"


def _stamp_base_as_previous_delivery(state, legacy_bundle: int | None = None) -> None:
    """Бандл в base после прошлой доставки: узлы честно одобрены.

    Имя осталось от эпохи штампа; штампует теперь не доставка, а человек
    через `--approve-node`, и фикстура кладёт РЕЗУЛЬТАТ этого пути — ровно
    то состояние, в котором переиздание застаёт base.
    """
    _approve_bundle(Path(state.target_dir), legacy_bundle)


def _apply_correction_to_anchor(state, anchor: str = "30-decomposition.md") -> None:
    """Correction правит ТЕЛО анкера, затем человек узел ПЕРЕОДОБРЯЕТ.

    Второй шаг обязателен, и это следствие катовера: правка тела
    `approved`-узла разводит его `approved_content_hash`, гейт §I12 такой
    DAG не пропускает, и до переиздания дело не доходит вовсе. Пока
    доставка сама штамповала, шаг был не нужен — она же и легализовала
    правку задним числом; теперь одобряет человек.

    Фикстура кладёт РЕЗУЛЬТАТ этого пути: те же байты, что оставил бы
    `--approve-node` с мержем candidate-PR (сам путь проверяется в
    `test_governance_approve_node.py`).
    """
    path = Path(state.target_dir) / state.bundle_dir / anchor
    text = path.read_text(encoding="utf-8")
    assert "Проза предмета." in text
    path.write_text(
        text.replace("Проза предмета.", "Проза предмета (correction)."),
        encoding="utf-8",
    )
    _approve_bundle(Path(state.target_dir))


def _anchor_meta(state, anchor: str = "30-decomposition.md") -> dict:
    from governance import task_bridge as tb

    meta, _ = tb.split_frontmatter(
        (Path(state.target_dir) / state.bundle_dir / anchor).read_text(encoding="utf-8")
    )
    return meta


def _supersede_over_stamped_base(tmp_path, monkeypatch):
    """state + ops для переиздания поверх уже проштампованного бандла."""
    from governance import run_state as rs

    state = _recon_state(tmp_path, monkeypatch)
    _stamp_base_as_previous_delivery(state)
    _apply_correction_to_anchor(state)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "СТАРЫЙ-ДРУГОЙ",
    }
    rs.save(state)
    return state, _SupersedeOps(prs=[_MERGED_PR])


def test_supersede_restamp_keeps_node_version(tmp_path, monkeypatch):
    """Перештамп подписи не растит `version` узла.

    Инкремент в обычном пути привязан к ПЕРЕХОДУ draft → approved, а не к
    «файл тронули»: перештамп исправляет провенанс тех же байтов, которые
    доставил correction-PR, нового поколения документа не заводит."""
    from governance import task_bridge as tb

    state, ops = _supersede_over_stamped_base(tmp_path, monkeypatch)
    before = _anchor_meta(state)["version"]
    tb.deliver_superseded(state, ops)
    assert _anchor_meta(state)["version"] == before


def test_supersede_refreshes_base_before_reading_facts(tmp_path, monkeypatch):
    """Первый шаг порядка — синхронизация base, и её видно по фактам.

    `_previous_tasks_version` читает рабочее дерево НАПРЯМУЮ ровно потому,
    что вызывающая сторона уже освежила его до `base_ref` (её докстринг).
    То же и у `_previous_dag`/`_prospective_anchor`. Собственный
    `checkout_and_pull` внутри `deliver()` подстраховкой не является: он
    случается ПОСЛЕ того, как все эти факты посчитаны, — поэтому удаление
    первого вызова тестами не ловилось (F-09, мутация M55).

    Здесь стаб ведёт себя как настоящий `git pull`: приводит спеку в
    дереве к тому, что лежит в base (version 7). Без освежения версия
    читалась бы из устаревшего чекаута (1) и переиздание уехало бы в 2."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}
    rs.save(state)

    class _RefreshingOps(_SupersedeOps):
        def checkout_and_pull(self, target_dir, branch):
            super().checkout_and_pull(target_dir, branch)
            (Path(target_dir) / "spec/WS-alpha-7-tasks.md").write_text(
                "---\nspec_stage: tasks\nversion: 7\n---\n\nbody\n",
                encoding="utf-8",
            )

    ops = _RefreshingOps(prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("delivered", 77)
    assert rs.load("r-recon").ops["tasks-deliver-v2"]["tasks_version"] == 8
    text = (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").read_text(
        encoding="utf-8"
    )
    assert "version: 8" in text


def test_supersede_version_is_monotonic(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    (Path(state.target_dir) / "spec").mkdir(exist_ok=True)
    (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").write_text(
        "---\nspec_stage: tasks\nversion: 4\n---\n", encoding="utf-8"
    )
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}
    ops = _SupersedeOps(prs=[_MERGED_PR])
    tb.deliver_superseded(state, ops)
    text = (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").read_text()
    assert "version: 5" in text


def test_supersede_dag_mismatch_fails_closed(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "СТАРЫЙ",
        "dag": [["00-charter.md", []], ["10-requirements.md", ["charter"]]],
    }
    rs.save(state)
    with pytest.raises(RuntimeError, match="another delivery"):
        tb.deliver_superseded(state, _SupersedeOps(prs=[_MERGED_PR]))


def test_supersede_legacy_without_content_anchor_records_unavailable(
    tmp_path, monkeypatch
):
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    # без content_anchor
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5}
    rs.save(state)
    tb.deliver_superseded(state, _SupersedeOps(prs=[_MERGED_PR]))
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["comparison"] == "unavailable"


def _v1_anchor_of_current_tree(state):
    """`anchor` §I2 записи v1, посчитанный по ТЕКУЩЕМУ дереву.

    Нужен ровно одному случаю: запись старого образца, где `anchor` есть
    и он «сошёлся бы», а `content_anchor` нет.
    """
    from governance import task_bridge as tb

    return tb._prospective_anchor(state.target_dir, state.bundle_dir, None)


@pytest.mark.parametrize(
    "v1_extra",
    [{}, {"content_anchor": None}, "anchor-без-content"],
    ids=["ключа-нет", "content-anchor-null", "старый-anchor-не-в-счёт"],
)
def test_supersede_unavailable_without_content_anchor(v1_extra, tmp_path, monkeypatch):
    """§6: сверять не с чем — «ключа нет», `null` и запись СТАРОГО образца.

    Легаси-леджер ключа не несёт вовсе; новая реконсиляция может честно
    записать `content_anchor: None` (байты PR-а прочитать не удалось).
    Третий случай — ядро правила «поле `anchor` задним числом не
    переосмысливается»: в записи лежит `anchor`, который на этом дереве
    СОШЁЛСЯ БЫ, но он отвечал на вопрос §I2 («те ли байты доставлены»), а
    не на вопрос §I5. Принять его за содержание значило бы объявить
    сверку там, где её не было, — и притом объявить бесследный no-op,
    оставив воркстрим неремонтируемым.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    extra = (
        {"anchor": _v1_anchor_of_current_tree(state)}
        if isinstance(v1_extra, str)
        else v1_extra
    )
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, **extra}
    rs.save(state)
    assert tb.deliver_superseded(
        state, _SupersedeOps(prs=[_MERGED_PR])
    ) == tb.SupersedeResult("delivered", 77)
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["comparison"] == "unavailable"


def _migration_debt(state) -> None:
    """Снять `approved_content_hash` со всех узлов — миграционный долг.

    Ровно то состояние, в котором лежит КАЖДЫЙ воркстрим, одобренный до
    2026-09-10: узлы `approved`, подпись на месте, пины сходятся, а
    собственные байты непроверяемы — поля, которое их утверждает, ещё не
    существовало.
    """
    from governance import task_bridge as tb

    base = Path(state.target_dir) / state.bundle_dir
    for fname, _ in tb._dag_for(None):
        path = base / fname
        meta, body = split_frontmatter(path.read_text(encoding="utf-8"))
        meta.pop(node_approval.SELF_HASH_KEY, None)
        path.write_text(join_frontmatter(meta, body), encoding="utf-8")


def _bundle_bytes(state) -> dict:
    from governance import task_bridge as tb

    base = Path(state.target_dir) / state.bundle_dir
    return {fname: (base / fname).read_bytes() for fname, _ in tb._dag_for(None)}


def test_legacy_v1_with_migration_debt_refuses_at_the_gate(
    tmp_path, monkeypatch, capsys
):
    """Маршрут легаси после катовера, первый шаг: RC ≠ 0, а не no-op.

    Решение владельца 2026-09-11 сняло обещание RC 0 для легаси, и сняло
    не произволом: записанный `content_anchor` такого воркстрима — v1,
    сравнить его с v2 нечем, §I5 промолчал, и гейт §I12 оказался первой
    проверкой, способной ответить. Прежняя строка контракта обещала здесь
    бесследный no-op и была НЕДОСТИЖИМА — попасть в неё можно было только
    сравнением, которого не бывает.

    Три утверждения, и каждое про свой класс ошибки:

    1. отказ пришёл от гейта, без ветки, ревизии и PR;
    2. байты бандла дословно прежние — автодопись
       `approved_content_hash` запрещена как ретроспективная легализация
       байтов без approval-события, и «починить» долг молча механика не
       вправе;
    3. текст не говорит «апстрим изменился» и не говорит «не менялся».
       Ни того, ни другого никто не устанавливал; сказано ровно то, что
       есть, — сверки не было и почему.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    _migration_debt(state)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        # величина эпохи v1: голый хэш, без префикса
        "content_anchor": "0" * 40,
    }
    rs.save(state)
    before_ledger, before_bundle = _ledger_bytes(), _bundle_bytes(state)
    ops = _SupersedeOps(prs=[_MERGED_PR])

    with pytest.raises(RuntimeError, match="is not approved as a whole") as failure:
        tb.deliver_superseded(state, ops)

    assert "§I12" in str(failure.value)
    assert not _effects(ops), "ни ветки, ни ревизии, ни PR"
    assert _ledger_bytes() == before_ledger, "леджер не тронут"
    assert _bundle_bytes(state) == before_bundle, "байты бандла не тронуты"
    out = capsys.readouterr().out
    assert "the §I5 comparison was not performed" in out
    assert "epoch v1" in out and "the current one is v2" in out
    assert "changed" not in out, "несопоставимость — не изменение"
    assert "did not change" not in out, "и не равенство"


def test_legacy_v1_after_full_approval_delivers_once_and_writes_v2(
    tmp_path, monkeypatch
):
    """Тот же воркстрим, последний шаг маршрута: одноразовая доставка.

    Долг погашен одобрением DAG (фикстура несёт пост-состояние §I12),
    и теперь гейт проходит. Сверки по-прежнему не было — запись всё ещё
    v1, — поэтому ревизия несёт `comparison: unavailable`, но кладёт
    baseline УЖЕ v2. Именно это и делает исход одноразовым ПО ЗАПИСИ:
    следующий холостой запуск сравнит v2 с v2 и ответит доказуемым
    бесследным no-op'ом, а не вечным `unavailable`.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "content_anchor": "0" * 40,
    }
    rs.save(state)

    assert tb.deliver_superseded(
        state, _SupersedeOps(prs=[_MERGED_PR])
    ) == tb.SupersedeResult("delivered", 77)

    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["comparison"] == "unavailable"
    assert saved["content_anchor"].startswith("v2:"), "baseline записан v2"


def _legacy5_catalog(state) -> None:
    """Каталог бандла эры до раскатки acceptance — без 25-acceptance.md."""
    bundle = Path(state.target_dir) / state.bundle_dir
    (bundle / "25-acceptance.md").unlink()
    (bundle / "30-decomposition.md").write_text(
        DECOMPOSITION_MD_LEGACY5, encoding="utf-8"
    )


def test_forgotten_legacy_flag_refuses_by_composition_not_by_the_gate(
    tmp_path, monkeypatch
):
    """Состав раньше суждения о составе — на обоих путях доставки.

    Минор третьего круга ревью #191. Гейт §I12 встал выше гварда состава,
    и забытый `--legacy-bundle` начал выдаваться за «состояние не
    установлено — повторите вызов»: узла нет в base, `read_dag_state`
    честно отвечает «факт не установлен», а диагностика зовёт повторить.
    Повтор не поможет НИКОГДА — состав каталога от повторов не меняется, —
    и гвард, называвший файл и процедуру, стал недостижим.

    У `--supersede` та же болезнь приходила ещё раньше и грубее:
    `_content_anchor` читает файлы DAG напрямую и бросал голый
    `FileNotFoundError` мимо `except RuntimeError` в `main`, то есть
    трассировку вместо процедуры.

    Оба пути проверяются одним тестом: разойдись они, «на одном починил» и
    «починил» стали бы неразличимы.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _legacy5_catalog(state)
    _stamp_base_as_previous_delivery(state, legacy_bundle=5)
    # Предыдущая доставка записала ПОЛНЫЙ состав, поэтому сверка §I8
    # проходит и вызов доходит до `_content_anchor` — того места, где
    # раньше вылетал сырой FileNotFoundError.
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "СТАРЫЙ",
        "dag": [[f, list(u)] for f, u in tb._dag_for(None)],
    }
    rs.save(state)
    before = _ledger_bytes()

    ops = _SupersedeOps(prs=[_MERGED_PR])
    with pytest.raises(RuntimeError, match="does not match the declared") as one:
        tb.deliver_superseded(state, ops)  # --legacy-bundle забыт
    assert "--legacy-bundle" in str(one.value), "названа процедура"
    assert "repeat the call" not in str(one.value), "повтор не поможет"
    assert not _effects(ops)

    # Путь первой доставки: раньше сюда прилетало «повторите вызов».
    assert _ledger_bytes() == before, "переиздание не тронуло леджер"

    del state.ops["tasks-deliver"]
    rs.save(state)
    before = _ledger_bytes()
    plain = _ReconOps()
    with pytest.raises(RuntimeError, match="does not match the declared") as two:
        tb.deliver_for_run(state, plain)
    assert "--legacy-bundle" in str(two.value)
    assert "repeat the call" not in str(two.value)
    assert not _effects(plain)
    assert _ledger_bytes() == before, "первая доставка не тронула леджер"


def test_supersede_legacy_bundle_drives_the_whole_path(tmp_path, monkeypatch):
    """Переиздание ЛЕГАСИ-бандла: `--legacy-bundle=5` определяет активный DAG.

    Восстановление покрытия, утраченного при снятии штампа (major третьего
    круга ревью #191). Прежний тест этой семьи нёс ДВА утверждения:
    живое — «легаси-DAG определяет весь путь переиздания» — и мёртвое —
    «поиск провенанса §I7 спрашивает ровно файлы этой эры». Провенанс ушёл
    вместе со штампом, тест удалился целиком, и живое утверждение уехало с
    мёртвым. Свойство при этом не только не исчезло, оно обросло НОВЫМ
    потребителем: `legacy_bundle` идёт в `_dag_for`, `_content_anchor`,
    гейт §I12, `_prospective_anchor`, `intent["dag"]` и `deliver()`.

    Бандл здесь — эры до раскатки acceptance (00/10/15/20/30), и §I8
    выводит его состав из каталога и якоря доставленной спеки.

    Утверждений тоже два, и оба про ЖИВОЕ. Первое: записанный состав —
    легаси-пятёрка. Второе заменяет мёртвую половину равноценной —
    гейт §I12 читал в base РОВНО файлы легаси-эры: `25-acceptance.md`
    среди них нет, потому что узла этой эры не существовало. На мутанте
    `legacy_bundle → None` активным становится полный шестиузловой DAG,
    и обе половины краснеют.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    bundle = Path(state.target_dir) / state.bundle_dir
    (bundle / "25-acceptance.md").unlink()
    (bundle / "30-decomposition.md").write_text(
        DECOMPOSITION_MD_LEGACY5, encoding="utf-8"
    )
    # Одобрение — ПОСЛЕ правки состава каталога и по легаси-DAG: базу
    # переиздания оставляет вмерженный tasks-PR доставки v1.
    _stamp_base_as_previous_delivery(state, legacy_bundle=5)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "СТАРЫЙ",
    }
    rs.save(state)
    ops = _SupersedeOps(prs=[_MERGED_PR])

    assert tb.deliver_superseded(state, ops, legacy_bundle=5) == tb.SupersedeResult(
        "delivered", 77
    )

    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["dag"] == [[f, list(u)] for f, u in tb._BUNDLE_DAG_LEGACY5]
    assert saved["dag_source"] == "derived_from_spec"
    asked = [
        c[2]
        for c in ops.calls
        if c[0] == "show_file" and c[2].startswith(f"{state.bundle_dir}/")
    ]
    assert asked == [
        f"{state.bundle_dir}/{fname}" for fname, _ in tb._BUNDLE_DAG_LEGACY5
    ], "гейт §I12 читал ровно узлы легаси-эры"


def test_supersede_right_after_delivery_is_traceless_noop(tmp_path, monkeypatch):
    """Первый `--supersede` сразу после обычной доставки — бесследный no-op.

    Сквозной случай §I5, ради которого v1 и обязана писать
    `content_anchor`: апстрим не менялся между доставкой и переизданием,
    значит ни ветки, ни PR, ни записи в леджере быть не должно —
    `run.json` побайтово прежний.

    ДВЕ доставки здесь подписаны РАЗНЫМИ PR-ами: v1 штампует подписью
    бандл-PR #5, а переиздание взяло бы подпись correction-PR #403
    (`_pr_signature` их различает). Пока §I5 сравнивал пост-штамповый
    `anchor`, подпись входила в сравниваемые байты, равенство не
    достигалось никогда, и ЭТОТ вызов заводил v2 — сколько бы раз его ни
    повторяли.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    assert tb.deliver_for_run(state, _SupersedeOps(prs=[_MERGED_PR])) == 77
    before = (rs.run_dir("r-recon") / "run.json").read_bytes()
    ops = _SupersedeOps(prs=[_MERGED_PR])
    result = tb.deliver_superseded(rs.load("r-recon"), ops)
    assert result == tb.SupersedeResult("noop")
    assert (rs.run_dir("r-recon") / "run.json").read_bytes() == before
    # Провенанс §I7 не разрешался ВООБЩЕ: сверка §I5 стоит выше него.
    # Утверждение о вызовах, а не только об исходе, — «последним, кто
    # трогал анкер» после доставки становится штамп-коммит нашего же
    # tasks-PR, и порядок обязан не давать принять его за correction.
    assert ops.touched == []
    assert not [c for c in ops.calls if c[0] == "prs_containing_commit"]
    assert ("pr_facts", 403) not in ops.calls


def _debt_nodes(out: str) -> set[str]:
    """Узлы, НАЗВАННЫЕ в перечне долгов, — как множество.

    Разбор именно перечня, а не всего вывода: имя узла встречается в
    печати и по другим поводам, и `in out` объявило бы названным то, о
    чём сообщение молчит.
    """
    lines = out.splitlines()
    head = next(
        i for i, s in enumerate(lines) if s.startswith("the active DAG has debt nodes")
    )
    return {
        s.removeprefix("- ").split(":", 1)[0]
        for s in lines[head + 1 :]
        if s.startswith("- ")
    }


def _erase_signature(state, fname: str = "00-charter.md") -> str:
    """Стереть подпись у `approved`-узла — вход в слепые зоны §I5.

    Класс 1 (вырезанное) — у самого узла; класс 2 (подменённое) — у
    каждого, кто его пинует, потому что стирание подписи меняет СЫРОЙ
    блоб узла. Определение классов — в контракте (§I5), здесь только
    ссылка: пересказ дрейфует, а имя класса при расхождении видно сразу.

    Возвращается поэтому не один узел, а ожидаемое МНОЖЕСТВО долговых:
    сам узел и его прямые downstream'ы. Состав считается из DAG, а не
    выписан константой, — иначе правка состава бандла разошлась бы с
    ожиданием теста молча.
    """
    path = Path(state.target_dir) / state.bundle_dir / fname
    meta, body = split_frontmatter(path.read_text(encoding="utf-8"))
    meta["approved_by"] = ""
    meta["approved_at"] = ""
    path.write_text(join_frontmatter(meta, body), encoding="utf-8")
    node = task_bridge._node_id(fname)
    return {node} | {
        task_bridge._node_id(f) for f, ups in task_bridge._dag_for(None) if node in ups
    }


def test_traceless_noop_names_the_debt_nodes(tmp_path, monkeypatch, capsys):
    """No-op §I5 обязан НАЗВАТЬ долговые узлы (#192, п.2).

    Требование контракта не исполнялось: печаталась одна строка «апстрим
    не менялся», и про «одобрено без одобрившего» оператор не узнавал
    нигде — до того дня, когда переиздание понадобится срочно.

    Вход достижим и попадает в **слепые зоны §I5** — их состав, имена
    классов и сцепление определены в контракте (§I5, «какие долги §I5
    вообще способен спрятать») и здесь не пересказываются. Прежняя
    редакция пересказывала, разошлась с собственным телом теста и
    осталась зелёной: докстринг не исполняется (ревью #194). Что тело
    требует на самом деле — сказано утверждениями ниже, а не здесь.

    Проверяется и вторая половина, без которой первая ничего не стоит:
    исход по-прежнему бесследный no-op — RC 0, `run.json` побайтово
    прежний, ни одного delivery-эффекта. Диагностика не имеет права
    превращать «ничего не делаю» в отказ.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    assert tb.deliver_for_run(state, _SupersedeOps(prs=[_MERGED_PR])) == 77
    expected = _erase_signature(state)
    assert expected == {"charter", "requirements"}, (
        "вход порождает ОБА невидимых для §I5 класса: стёртая подпись у "
        "charter и разъехавшийся пин у того, кто его пинует"
    )
    before = _ledger_bytes()

    ops = _SupersedeOps(prs=[_MERGED_PR])
    assert tb.deliver_superseded(rs.load("r-recon"), ops) == tb.SupersedeResult("noop")

    out = capsys.readouterr().out
    assert "the upstream did not change" in out
    # СОСТАВ, а не вхождение: проверка подстрокой пропустила первую
    # редакцию вывода «класс ровно один», хотя опровержение лежало прямо
    # в этом входе (ревью #194). Множество ловит и недосказанное, и
    # лишнее.
    assert _debt_nodes(out) == expected
    assert "without a signature" in out, "назван класс 1 — вырезанное"
    assert "diverged pins" in out, "назван класс 2 — подменённое"
    assert _ledger_bytes() == before, "no-op остался бесследным"
    assert not _effects(ops), "диагностика не завела эффектов"


def test_noop_over_honest_dag_says_nothing_extra(tmp_path, monkeypatch, capsys):
    """Долга нет — и перечня нет: пустое множество не печатается.

    Половина, без которой предыдущий тест проходил бы и у болтливой
    реализации, печатающей шапку всегда.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    assert tb.deliver_for_run(state, _SupersedeOps(prs=[_MERGED_PR])) == 77
    capsys.readouterr()

    assert tb.deliver_superseded(
        rs.load("r-recon"), _SupersedeOps(prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")

    out = capsys.readouterr().out
    assert "the upstream did not change" in out
    assert "debt nodes" not in out
    assert "could not be established" not in out


def test_noop_survives_unreadable_base_without_becoming_a_refusal(
    tmp_path, monkeypatch, capsys
):
    """Неустановленный долг не превращает бесследный no-op в отказ.

    Диагностика читает base, а чтение может не удаться. Позволь мы ей
    отказать — §I5 перестал бы быть бесследным ровно там, где контракт
    обещает RC 0, и гейтом стала бы сама диагностика. Поэтому исход
    прежний, а факт называется неустановленным, а не отсутствующим.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    assert tb.deliver_for_run(state, _SupersedeOps(prs=[_MERGED_PR])) == 77
    before = _ledger_bytes()

    class _BlindBase(_SupersedeOps):
        """Узлы бандла в base не читаются; спека — читается.

        Слепота адресная: ослепни `show_file` целиком, §I8 ушёл бы в
        "unavailable" и до §I5 дело бы не дошло — тест проверял бы не то.
        """

        def show_file(self, target_dir, ref, path):
            if path.startswith(f"{state.bundle_dir}/"):
                self.calls.append(("show_file", ref, path))
                return None
            return super().show_file(target_dir, ref, path)

    ops = _BlindBase(prs=[_MERGED_PR])
    assert tb.deliver_superseded(rs.load("r-recon"), ops) == tb.SupersedeResult("noop")

    out = capsys.readouterr().out
    assert "the upstream did not change" in out
    assert "could not be established" in out
    assert "debt nodes" not in out, "неустановленное не выдаётся за долг"
    assert _ledger_bytes() == before
    assert not _effects(ops)


#: Блок контракта, который ОДИН определяет состав слепых зон §I5. Маркер
#: опознаётся ТОЛЬКО как начало строки (`startswith`), а не вхождением:
#: вхождением он срабатывал на определении этой же константы, и всё,
#: что ниже по файлу, уходило в пропуск — гвард объявлял зелёной
#: половину собственной цели (major ревью #194, третий круг).
_BLIND_ZONES_BLOCK = "**Which debts §I5 is able to hide at all — THE ONLY PLACE.**"

#: Числительное, квантифицирующее классы/зоны/долги, — по ОСНОВАМ, а не
#: по перечню форм. Перечень форм пропускал «трёх», «четырьмя», «одному»,
#: «двумя», и первым же нарушителем оказался текст собственного патча.
#: Направление отказа выбрано в сторону ПЕРЕБОРА сознательно: лишнее
#: срабатывание видно и чинится, недосчёт невидим.
#:
#: `\b` в начале каждой основы обязателен и стоит отдельного слова: без
#: него основа ловит середину слова — «тр» внутри «воркстрим», — и гвард
#: краснеет на текстах, где счёта нет вовсе. Это тот же дефект, что у
#: перечня форм, только с другой стороны: там граница отсутствовала в
#: конце и «двух» находилось в «двухфазным».
#:
#: The contract is English since 2026-12, the code comments are still Russian,
#: so the guard carries BOTH vocabularies. English numerals do not inflect:
#: they are listed as whole words, not as stems.
_COUNT = (
    r"(?:\bединствен\w*|\bодн\w*|\bдв\w*|\bтр[ёеи]\w*|\bчетыр\w*"
    r"|\bоб[ое]\w*"
    r"|\bonly\b|\bsole\b|\bsolely\b|\bsingle\b|\bone\b|\btwo\b|\bthree\b"
    r"|\bfour\b|\bboth\b|\buniquely\b|\bexclusively\b)"
)

#: Слова, которые основа СЧЁТА ловит, а счётом они не являются. Список
#: ЯВНЫЙ, чтобы исключение было видно, а не растворялось в неполноте
#: регекспа: неполный регексп молча недосчитывает, явный список —
#: предъявляет, что именно прощено, и приглашает спорить. Сверяется с
#: группой счёта, а не со всем спаном (devtools#195, дыра 2): прощение по
#: промежуточному слову («одобренный») отпускало счёт рядом с именем зоны.
#: Прежние «одобр»/«должн» из перечня сняты — ни одну основу счёта они не
#: покрывают и держались только на сверке по всему спану.
_NOT_A_COUNT = ("двухфазн", "двига", "двиг", "движ")

#: То же для имени зоны: «долговечн» ловится основой `долг`, зоной не
#: является. Сверяется с группой зоны.
_NOT_A_ZONE = ("долгове",)

#: Числительное для негативной самопроверки — ОТДЕЛЬНОЙ константой, а не
#: внутри фразы: записанная целиком, фраза была бы нарушением в этом же
#: файле, а гвард смотрит и его тоже. Слепой зоны под собственный тест не
#: заводим — она и есть чинимый дефект.
_COUNT_SAMPLE = "единственный"

#: The same for the English vocabulary, and for the same reason a separate
#: constant: written out in a phrase, it would be an offender in this file.
_COUNT_SAMPLE_EN = "only"

_ZONE_NOUN = (
    r"(?:\bкласс\w*|\bзон\w*|\bдолг\w*"
    r"|\bclass\w*|\bzone\w*|\bdebt\w*)"
)


def _blind_zone_targets() -> list[Path]:
    root = Path(__file__).resolve().parents[1]
    return [
        root
        / "docs/superpowers/specs"
        / "2026-09-09-tasks-supersede-contract-design.md",
        root / "governance/task_bridge.py",
        Path(__file__).resolve(),
    ]


def _blind_zone_offenders(text: str, name: str) -> list[str]:
    """Места, пересказывающие СОСТАВ слепых зон §I5, вне блока §I5.

    Блок открывается только строкой, КОТОРАЯ МАРКЕРОМ НАЧИНАЕТСЯ, и
    закрывается следующим абзацем `**`. В `.md` так размечен сам блок; в
    `.py` строки, начинающейся с `**`, не бывает, поэтому блок там не
    открывается вовсе — и это правильно: единственное место живёт в
    контракте, у кода исключений нет.
    """
    import re

    # Именованные группы: прощение сверяется с ТЕМ, что прощается, — счёт
    # с основами счёта, зона с основами зоны, — а не со всем спаном.
    pattern = re.compile(
        rf"(?:(?P<c1>{_COUNT})\W+(?:\w+\W+){{0,2}}(?P<z1>{_ZONE_NOUN})"
        rf"|(?P<z2>{_ZONE_NOUN})\W+(?:\w+\W+){{0,2}}(?P<c2>{_COUNT}))",
        re.IGNORECASE,
    )
    subject = re.compile(r"§I5|no-op|слеп|blind", re.IGNORECASE)
    lines = text.split("\n")
    offenders, inside = [], False
    for i, line in enumerate(lines, 1):
        if line.startswith(_BLIND_ZONES_BLOCK):
            inside = True
            continue
        if inside:
            if line.startswith("**"):
                inside = False
            else:
                continue
        window = "\n".join(lines[max(0, i - 2) : i + 1])
        near = "\n".join(lines[max(0, i - 3) : i + 2])
        if not subject.search(near):
            continue
        # КАЖДОЕ совпадение окна, не первое (devtools#195, дыра 1): прощённое
        # левое совпадение прятало нарушителя правее в той же строке.
        for hit in pattern.finditer(window):
            count = (hit.group("c1") or hit.group("c2") or "").lower()
            zone = (hit.group("z1") or hit.group("z2") or "").lower()
            if any(stem in count for stem in _NOT_A_COUNT):
                continue
            if any(stem in zone for stem in _NOT_A_ZONE):
                continue
            offenders.append(f"{name}:{i}: {line.strip()[:120]}")
            break
    return offenders


def test_blind_zones_composition_is_stated_in_exactly_one_place() -> None:
    """Состав слепых зон §I5 не пересказывается нигде, кроме §I5.

    Четыре неполные зачистки подряд (ревью #191–#194) вышли не из
    невнимательности, а из способа, которым утверждение жило в тексте:
    вывод был ПЕРЕСКАЗАН в каждом месте своими словами. Пересказ
    дрейфует ровно так же, как разошлись бы два вычислителя одного
    предиката, — а именно этот довод свёл предикат одобренности в
    `read_dag_state`. Правило то же, применённое к нормативному тексту: у
    вывода одно место, везде остальное — ссылка и ИМЯ класса.

    Имя вместо числа выбрано намеренно: несуществующий «класс 3» виден
    сразу, а «единственный класс» выглядит осмысленным при любом их
    числе.

    Критерий исполняется, а не вычитывается: «я прошёл и посмотрел»
    пропустило четыре захода подряд, причём дважды — места, правленные
    тем же патчем. Правильность самого критерия подтверждает соседний
    негативный тест, и без него это утверждение не стоило бы ничего.
    """
    offenders = [
        line
        for path in _blind_zone_targets()
        for line in _blind_zone_offenders(path.read_text(encoding="utf-8"), path.name)
    ]
    assert not offenders, (
        "состав слепых зон §I5 пересказан вне единственного места — "
        "замените пересказ ссылкой и именем класса:\n" + "\n".join(offenders)
    )


@pytest.mark.parametrize(
    "form",
    ["единственный", "одному", "двумя", "трёх", "четырьмя", "обе"],
    ids=["единствен", "одн", "дв", "тр", "четыр", "об"],
)
def test_blind_zones_guard_catches_every_grammatical_form(form: str) -> None:
    """Основа, а не форма: гвард ловит падежи, которых нет в перечне.

    Первая редакция перечисляла ФОРМЫ («один, два, три, оба») и пропускала
    «трёх», «четырьмя», «одному», «двумя» — первым же нарушителем по этому
    правилу оказался текст собственного патча. Перечень форм ошибается
    молча: непойманная форма выглядит как чистый файл.

    Каждая основа проверяется своей формой, и ни одна из них в перечне
    прежней редакции не стояла (кроме контрольной «единственный»).
    """
    spiked = f"По §I5 слепых зон {form}."
    assert _blind_zone_offenders(spiked, "синтетика"), (
        f"форма {form!r} не поймана — основа покрывает не весь класс слов"
    )


@pytest.mark.parametrize(
    "form",
    [
        "only",
        "sole",
        "solely",
        "single",
        "one",
        "two",
        "three",
        "four",
        "both",
        "uniquely",
        "exclusively",
    ],
)
def test_blind_zones_guard_catches_every_english_numeral(form: str) -> None:
    """The contract is English now: the guard must fire on English text.

    A guard with Russian stems alone is green on an English document for the
    wrong reason — it finds nothing because it recognises nothing. Each
    numeral of the list is checked by a phrase of its own, in either order,
    and once with the word `blind` as the sole subject marker of the phrase.
    """
    for spiked in (
        f"By §I5 there is {form} blind zone.",
        f"By §I5 the blind zones are {form}.",
        f"The comparison has {form} blind zones.",
    ):
        assert _blind_zone_offenders(spiked, "synthetic"), (
            f"the numeral {form!r} is not caught in {spiked!r}"
        )


@pytest.mark.parametrize(
    "text",
    [
        "The message of the no-op names every node it found, see §I5.",
        "By §I5 the gate is reached, and the delivery refuses.",
    ],
)
def test_blind_zones_guard_is_silent_on_english_text_without_a_count(
    text: str,
) -> None:
    """The English vocabulary does not turn every mention of §I5 red."""
    assert not _blind_zone_offenders(text, "synthetic"), text


def test_blind_zones_guard_actually_looks_at_every_target() -> None:
    """Гвард обязан краснеть на нарушителе в КОНЦЕ каждой цели.

    Без этой проверки правильность гварда ничем не подтверждена — и это
    не гипотеза: первая его редакция была зелёной ровно потому, что
    половину файла не смотрела. Маркер блока опознавался вхождением,
    срабатывал на определении собственной константы, а закрыть блок в
    `.py` было нечем — всё ниже уходило в пропуск, включая те самые
    утверждения про §I5, ради которых гвард заводился.

    Механизм, который заявляет про класс, а проверяет срез, и при этом
    зелёный, — буквально тот же дефект, что был у ложного вывода этажом
    выше. Гвард без негативной проверки есть утверждение о себе, которое
    никто не проверял.

    Нарушитель сажается именно в КОНЕЦ: пропуск, если он вернётся,
    съедает хвост файла, а не голову.
    """
    violators = (
        f"До no-op'а §I5 доходит {_COUNT_SAMPLE} класс долга.",
        f"The no-op of §I5 is reached by {_COUNT_SAMPLE_EN} class of debt.",
    )
    for path in _blind_zone_targets():
        text = path.read_text(encoding="utf-8")
        assert not _blind_zone_offenders(text, path.name), (
            f"{path.name}: цель обязана быть чистой до подсадки"
        )
        for violator in violators:
            spiked = text + "\n" + violator + "\n"
            assert _blind_zone_offenders(spiked, path.name), (
                f"{path.name}: гвард не увидел нарушителя в конце файла — "
                f"значит эту цель он не смотрит: {violator!r}"
            )


def test_blind_zones_guard_judges_every_match_not_the_leftmost() -> None:
    """Дыра 1 (devtools#195): гвард судил по ПЕРВОМУ совпадению окна.

    Левое совпадение, прощённое основой из `_NOT_A_COUNT` («долговой узел
    двигает» — «двига»), пропускало всю строку, и пересказ со счётом,
    дописанный правее в том же окне, уходил в пропуск. Негативный тест
    прежней редакции этого не видел: он сажал нарушителя в конец файла, где
    прощаемой фразы перед ним нет.
    """
    spiked = (
        "Долговой узел двигает апстрим, и по §I5 к no-op'у доходит "
        f"{_COUNT_SAMPLE} класс долга."
    )
    assert _blind_zone_offenders(spiked, "синтетика"), (
        "прощённое левое совпадение спрятало нарушителя правее в том же окне"
    )


def test_blind_zones_guard_forgives_the_count_not_the_whole_span() -> None:
    """Дыра 2 (devtools#195): основы прощения сверялись со ВСЕМ спаном.

    «доходит {} одобренный класс» прощалось основой «одобр» из слова между
    счётом и именем зоны — хотя счёт стоит рядом с зоной. Прощать можно
    только само числительное (группу счёта), не промежуточные слова.

    Фикстура берёт промежуточное слово с основой из ДЕЙСТВУЮЩЕГО перечня
    («движущий» — «движ»): на слове с основой, которой в перечне уже нет,
    мутант «сверять со всем спаном» выживал — свойство было ненаблюдаемо.
    """
    spiked = f"По §I5 до no-op'а доходит {_COUNT_SAMPLE} движущий класс."
    assert _blind_zone_offenders(spiked, "синтетика"), (
        "промежуточное слово простило счёт рядом с именем зоны"
    )


def test_blind_zones_guard_still_forgives_true_non_counts() -> None:
    """Прощение осталось точечным: основа, которая счётом не является,
    прощается — в своей группе, а не за счёт соседей."""
    for text in (
        "Долговой узел двигает зону сравнения, см. §I5.",
        "Двухфазный класс доставки описан в §I5 без no-op'а.",
    ):
        assert not _blind_zone_offenders(text, "синтетика"), text


# --- content_anchor: канонизация (§I5) и поузловой §I7 -------------------


_ALL_NODES = frozenset(
    task_bridge._node_id(fname) for fname, _ in task_bridge._BUNDLE_DAG
)
_REQUIREMENTS_REL = "workstreams/WS-alpha-7/spec/10-requirements.md"


def _apply_correction_to_node(state, node: str) -> None:
    """Correction-PR правит ТЕЛО произвольного узла, frontmatter не трогает.

    Тот же смысл, что у `_apply_correction_to_anchor`, включая обязательное
    переодобрение после правки: гейт §I12 не пропускает DAG, в котором
    собственные байты узла разошлись с подписанными."""
    path = Path(state.target_dir) / state.bundle_dir / node
    text = path.read_text(encoding="utf-8")
    assert text.endswith("\n")
    path.write_text(text + "\nПравка correction'а.\n", encoding="utf-8")
    _approve_bundle(Path(state.target_dir))


def _node_bytes(state) -> dict[str, bytes]:
    """Байты всех узлов бандла — для побайтовой сверки «узел не тронут»."""
    base = Path(state.target_dir) / state.bundle_dir
    return {fname: (base / fname).read_bytes() for fname, _ in task_bridge._BUNDLE_DAG}


def test_pr_facts_stub_differs_per_pr(tmp_path, monkeypatch) -> None:
    """Гвард самого стаба: подпись зависит от НОМЕРА PR.

    Пока `_ProvOps.pr_facts` отдавал одно и то же на любой номер,
    бандл-PR и correction-PR были в тестах неразличимы, и регрессия §I5
    зеленела тавтологически. Тест держит стаб честным: сломав его
    обратно, ловим ЗДЕСЬ, а не через полдюжины ложно-зелёных тестов."""
    state = _recon_state(tmp_path, monkeypatch)
    ops = _ProvOps()
    bundle = ops.pr_facts("owner/alpha", 5)
    correction = ops.pr_facts("owner/alpha", 403)
    assert bundle["mergedBy"] != correction["mergedBy"]
    assert bundle["mergedAt"] != correction["mergedAt"]
    assert state.pr == 5  # фикстура: бандл-PR — именно #5


def _unapprove_file(path: Path) -> None:
    """Откатить узел в долг — так это выглядит после correction'а."""
    meta, body = split_frontmatter(path.read_text(encoding="utf-8"))
    meta["status"] = "stale"
    path.write_text(join_frontmatter(meta, body), encoding="utf-8")


def _resign(target: str, fname: str, by: str, at: str) -> None:
    """Переписать подпись узла — так это делает финализация §I12.

    Подпись в байтах бандла ЕСТЬ и после снятия штампа: её пишет
    `--approve-node` фактами мержа candidate-PR. Сменился писатель, не
    величина, — и канонизация §I2 обязана её не видеть ровно как прежде.
    Более того, под §I12 смена подписи стала ЧАСТЫМ событием: переодобрение
    после `invalidated`, другой мержер, просто другой `mergedAt`.
    """
    path = Path(target) / "workstreams/WS-alpha-7/spec" / fname
    meta, body = split_frontmatter(path.read_text(encoding="utf-8"))
    meta["approved_by"] = by
    meta["approved_at"] = at
    path.write_text(join_frontmatter(meta, body), encoding="utf-8")


def test_content_anchor_is_signature_free(tmp_path: Path) -> None:
    """Определение канонизации: подпись approve в `content_anchor` не входит.

    Не тавтология: байты узла от смены подписи МЕНЯЮТСЯ (утверждается
    рядом), и артефактный `anchor` §I2 меняется вместе с ними —
    неизменным остаётся ровно канонический хэш.
    """
    target = str(_target(tmp_path))
    bundle = "workstreams/WS-alpha-7/spec"
    before_hash = task_bridge._content_anchor(target, bundle, None)
    anchor_file = Path(target) / bundle / "30-decomposition.md"
    before_bytes = anchor_file.read_bytes()

    _resign(target, "30-decomposition.md", "второй-человек", "t2")

    assert anchor_file.read_bytes() != before_bytes, "байты изменились"
    assert task_bridge._prospective_anchor(target, bundle) != blob_sha1(
        before_bytes.decode("utf-8")
    ), "артефактный anchor подпись видит"
    assert task_bridge._content_anchor(target, bundle, None) == before_hash


def test_content_anchor_includes_exact_discovery_source_bytes(
    tmp_path: Path,
) -> None:
    target = str(_target(tmp_path))
    bundle = "workstreams/WS-alpha-7/spec"
    source = Path(target) / bundle / "00-discovery/brief.md"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"---\nstatus: approved\n---\nsource v1\n")
    brief = {
        "source_paths": ["00-discovery/brief.md"],
    }
    before = task_bridge._content_anchor(target, bundle, None, brief)

    # Source is immutable input, not a governance node: even a field that
    # resembles approval provenance is hashed byte-for-byte, without the
    # signature stripping applied to the six authored nodes.
    source.write_bytes(b"---\nstatus: approved\napproved_by: x\n---\nsource v1\n")

    assert task_bridge._content_anchor(target, bundle, None, brief) != before


def test_content_anchor_names_missing_discovery_source(tmp_path: Path) -> None:
    target = str(_target(tmp_path))
    bundle = "workstreams/WS-alpha-7/spec"
    brief = {"source_paths": ["00-discovery/brief.md"]}

    with pytest.raises(RuntimeError, match="immutable discovery source") as error:
        task_bridge._content_anchor(target, bundle, None, brief)

    assert "new workstream/run" in str(error.value)


def test_delivered_content_anchor_requires_source_from_pr_head(
    tmp_path: Path,
    monkeypatch,
) -> None:
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    source = Path(state.target_dir) / state.bundle_dir / "00-discovery/brief.md"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text("present only in current base\n", encoding="utf-8")
    state.brief = {"source_paths": ["00-discovery/brief.md"]}

    class MissingHeadSource(_SupersedeOps):
        def show_file(self, target_dir, ref, path):
            self.calls.append(("show_file", ref, path))
            if path.endswith("/00-discovery/brief.md"):
                return None
            return _bundle_from_tree(target_dir, path)

        def show_file_bytes(self, target_dir, ref, path):
            self.calls.append(("show_file_bytes", ref, path))
            if path.endswith("/00-discovery/brief.md"):
                return None
            text = _bundle_from_tree(target_dir, path)
            return text.encode("utf-8") if text is not None else None

    ops = MissingHeadSource()

    assert (
        tb._delivered_content_anchor(state, ops, {"headRefOid": "delivered-head"}, None)
        is None
    )
    assert source.exists(), "current base source exists but must not be used"


def test_delivered_content_anchor_preserves_exact_source_from_pr_head(
    tmp_path: Path,
    monkeypatch,
) -> None:
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    source = Path(state.target_dir) / state.bundle_dir / "00-discovery/brief.md"
    source.parent.mkdir(parents=True, exist_ok=True)
    data = "точный source из head\n".encode()
    source.write_bytes(data)
    state.brief = {"source_paths": ["00-discovery/brief.md"]}

    class HeadBytes(_SupersedeOps):
        def show_file_bytes(self, target_dir, ref, path):
            if path.endswith("/00-discovery/brief.md"):
                return data
            return super().show_file_bytes(target_dir, ref, path)

    assert tb._delivered_content_anchor(
        state, HeadBytes(), {"headRefOid": "delivered-head"}, None
    ) == tb._content_anchor(state.target_dir, state.bundle_dir, None, state.brief)


def test_supersede_is_noop_when_bundle_and_source_are_unchanged(
    tmp_path: Path,
    monkeypatch,
) -> None:
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    source = Path(state.target_dir) / state.bundle_dir / "00-discovery/brief.md"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text("unchanged source\n", encoding="utf-8")
    state.brief = {"source_paths": ["00-discovery/brief.md"]}
    _stamp_base_as_previous_delivery(state)
    content = tb._content_anchor(state.target_dir, state.bundle_dir, None, state.brief)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "old",
        "content_anchor": content,
    }
    rs.save(state)
    before = (rs.run_dir(state.run_id) / "run.json").read_bytes()

    assert tb.deliver_superseded(state, _SupersedeOps()) == tb.SupersedeResult("noop")
    assert (rs.run_dir(state.run_id) / "run.json").read_bytes() == before


def test_content_anchor_does_not_leak_signature_through_pins(
    tmp_path: Path,
) -> None:
    """Подпись ВЕРХНЕГО узла не протекает в хэш каскадом через пины.

    Реальный пин считается с байтов upstream-файла ВМЕСТЕ с подписью:
    сменив подпись одному charter'у, мы двигаем его блоб, а значит и пин
    requirements, оттуда — behaviour-spec, и так до анкера. Канонизация
    обязана пересчитывать пины из signature-free представлений; вырежи она
    подпись только у самого узла, §I5 всё равно расходился бы — тот же
    дефект другим путём.

    Канал утечки со снятием штампа не закрылся, а стал горячее: под §I12
    подпись меняется при каждом переодобрении узла.
    """
    target = str(_target(tmp_path))
    bundle = "workstreams/WS-alpha-7/spec"
    before_hash = task_bridge._content_anchor(target, bundle, None)

    # Меняем подпись ВЕРХНЕГО узла и перепиновываем цепочку так, как это
    # сделал бы каскад одобрения: пин считается по фактическим байтам.
    _resign(target, "00-charter.md", "второй-человек", "t2")
    base = Path(target) / bundle
    blobs: dict[str, str] = {}
    for fname, upstreams in task_bridge._BUNDLE_DAG:
        path = base / fname
        meta, body = split_frontmatter(path.read_text(encoding="utf-8"))
        if upstreams:
            meta["upstream_hashes"] = {u: blobs[u] for u in upstreams}
            path.write_text(join_frontmatter(meta, body), encoding="utf-8")
        blobs[task_bridge._node_id(fname)] = blob_sha1(path.read_text(encoding="utf-8"))

    # Перепиновка действительно доехала донизу — иначе сверять нечего.
    anchor_meta, _ = split_frontmatter(
        (base / "30-decomposition.md").read_text(encoding="utf-8")
    )
    assert anchor_meta["upstream_hashes"]["design"] == blobs["design"]
    assert task_bridge._content_anchor(target, bundle, None) == before_hash


def test_reapproval_without_content_change_keeps_the_anchor(
    tmp_path: Path,
) -> None:
    """Переодобрение тех же тел `content_anchor` НЕ двигает (правка §I2).

    `version` растёт на каждом проходе фазы 1, и пока он входил в канон,
    §I5 переставал давать бесследный no-op при неизменном содержании. Это
    не гипотеза: миграционный долг есть у КАЖДОГО воркстрима, одобренного
    до 2026-09-10, и гасится ровно таким переодобрением.

    Пара к соседнему `..._changes_with_node_body`: без неё «величина не
    двигается» не отличалось бы от «величина не двигается никогда».
    """
    target = str(_target(tmp_path))
    bundle = "workstreams/WS-alpha-7/spec"
    before = task_bridge._content_anchor(target, bundle, None)

    path = Path(target) / bundle / "00-charter.md"
    meta, body = split_frontmatter(path.read_text(encoding="utf-8"))
    meta["version"] = int(meta.get("version") or 1) + 1
    path.write_text(join_frontmatter(meta, body), encoding="utf-8")

    assert task_bridge._content_anchor(target, bundle, None) == before


def test_debt_status_moves_the_anchor(tmp_path: Path) -> None:
    """А `status` двигает — и это работа, которую он в каноне несёт.

    §I5 стоит ПЕРЕД гейтом: вырежи мы `status`, откат узла в долг дал бы
    бесследный no-op, то есть успех вместо отказа непройденного гейта.
    """
    target = str(_target(tmp_path))
    bundle = "workstreams/WS-alpha-7/spec"
    before = task_bridge._content_anchor(target, bundle, None)
    _unapprove_file(Path(target) / bundle / "00-charter.md")
    assert task_bridge._content_anchor(target, bundle, None) != before


def test_anchor_carries_its_canonization_epoch(tmp_path: Path) -> None:
    """Отметка эпохи — часть величины, и запись без неё есть v1 ВСЕГДА.

    Соседнее поле можно забыть записать, и его отсутствие стало бы
    неотличимо от отсутствия правила; префикс забыть нельзя — он часть
    того, что сравнивают. Сравнение эпох не даёт ни равенства, ни
    содержательного различия: обоих утверждений никто не устанавливал.
    """
    target = str(_target(tmp_path))
    bundle = "workstreams/WS-alpha-7/spec"
    current = task_bridge._content_anchor(target, bundle, None)
    assert current.startswith("v2:")

    assert task_bridge._comparable_anchors(current, current)
    legacy = current.split(":", 1)[1]  # запись эпохи без отметки
    assert not task_bridge._comparable_anchors(legacy, current)
    assert not task_bridge._comparable_anchors(None, current)

    # Пара РАЗНЫХ v1 сопоставима: эпоха одна, различается содержание.
    # Именно эта пара и различает предикат эпохи от сравнения строк —
    # на паре РАВНЫХ v1 сравнение строк проходит случайно и мутанта не
    # ловит.
    other_legacy = "0" * 40
    assert legacy != other_legacy
    assert task_bridge._comparable_anchors(legacy, other_legacy), (
        "две записи одной эпохи обязаны сравниваться по содержанию, а не "
        "объявляться несопоставимыми"
    )
    assert task_bridge._canon_epoch(legacy) == "v1"
    assert task_bridge._canon_epoch(current) == "v2"


def test_content_anchor_changes_with_node_body(tmp_path, monkeypatch) -> None:
    """Обратная сторона: правка ТЕЛА любого узла хэш меняет."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _stamp_base_as_previous_delivery(state)
    before = tb._content_anchor(state.target_dir, state.bundle_dir, None)
    _apply_correction_to_node(state, "10-requirements.md")
    assert tb._content_anchor(state.target_dir, state.bundle_dir, None) != before


# --- §I7 на ПЕРЕХОДЕ статуса (devtools#172) -------------------------------
#
# `draft`/`stale` у узла — штатный след correction'а, а не экзотика:
# коррекция бандла приводит узлы ровно в эти статусы. До правки первая
# ветка штампа `restamp_nodes` не смотрела вовсе, и поузловой §I7 на этом
# — основном — пути не работал.

_BUNDLE = "workstreams/WS-alpha-7/spec"
_PREV_BY, _PREV_AT = "prev-merger", "2026-09-01T00:00:00Z"
_CORR_BY, _CORR_AT = "corr-merger", "2026-09-09T17:29:10Z"


def _set_node(target: str, fname: str, **over) -> None:
    """Точечная правка frontmatter узла бандла (статус, подпись)."""
    path = Path(target) / _BUNDLE / fname
    meta, body = task_bridge.split_frontmatter(path.read_text(encoding="utf-8"))
    for key, value in over.items():
        if value is None:
            meta.pop(key, None)
        else:
            meta[key] = value
    path.write_text(task_bridge.join_frontmatter(meta, body), encoding="utf-8")


def _meta(target: str, fname: str) -> dict:
    """Frontmatter узла бандла."""
    return task_bridge.split_frontmatter(
        (Path(target) / _BUNDLE / fname).read_text(encoding="utf-8")
    )[0]


def _base_after_v1(tmp_path: Path) -> str:
    """Бандл в base переиздания: честно одобрен до прошлой доставки."""
    return str(_target(tmp_path))


def test_supersede_fail_closed_leaves_no_branch_commit_or_ledger_entry(
    tmp_path, monkeypatch
) -> None:
    """Отказ гейта на пути ПЕРЕИЗДАНИЯ — без ветки, коммита, PR и записи.

    Прежде здесь отказывал проспективный штамп (§I7): он стоял до
    `_start_revision`, и `draft`-узел вне `signed_nodes` ронял переиздание
    раньше эффектов. Штампа нет, но требование к порядку осталось тем же и
    теперь его держит гейт §I12 — он стоит после §I5 и до записи ревизии.

    Съедь отказ внутрь `deliver()` — оператор получил бы ту же диагностику,
    но с оставленной веткой и `started`-ревизией, которую пришлось бы
    разбирать реконсиляцией.

    Пара к `..._noop_reachable_...`: там апстрим НЕ менялся, и тот же
    долговой узел даёт бесследный no-op, потому что §I5 стоит выше гейта.
    Вдвоём они и держат порядок двух проверок.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    # Содержание апстрима изменилось (иначе сработал бы §I5), а один узел
    # остался в долгу — переодобрить его человек не успел.
    _apply_correction_to_anchor(state)
    _set_node(state.target_dir, "00-charter.md", status="draft")
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}
    rs.save(state)
    before = _ledger_bytes()
    ops = _SupersedeOps(prs=[_MERGED_PR])

    with pytest.raises(RuntimeError, match="is not approved as a whole") as failure:
        tb.deliver_superseded(state, ops)
    assert "00-charter.md" in str(failure.value) or "charter" in str(failure.value)
    assert not any(
        call[0] in ("ensure_branch", "commit_paths", "push_branch", "create_draft_pr")
        for call in ops.calls
    )
    assert _ledger_bytes() == before, "леджер побайтово прежний"
    assert "tasks-deliver-v2" not in rs.load("r-recon").ops


def test_supersede_noop_reachable_with_draft_node_outside_signed_nodes(
    tmp_path, monkeypatch
) -> None:
    """§I5 стоит ВЫШЕ §I7: неизменный апстрим — бесследный no-op, не отказ.

    Клетка спеки «узлы вне `signed_nodes` лежат `draft`, но апстрим не
    менялся → 0». Проверки статусов §I7 на этом пути недостижимы по
    построению: сверка §I5 идёт по каноническому штампу, который
    `signed_nodes` не знает, и провенанс не резолвится вовсе.

    Парный случай — `..._fail_closed_leaves_no_branch...`: там содержание
    ИЗМЕНИЛОСЬ, и тот же `draft`-узел даёт fail-closed. Вдвоём эти два
    теста и держат порядок: сначала §I5, только потом §I7."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    # Узел, которого correction (#403) не касался, лежит `draft` — на
    # проспективном штампе он дал бы fail-closed.
    _set_node(state.target_dir, "00-charter.md", status="draft")
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "БЛОБ-ДОСТАВКИ-v1",
        "content_anchor": tb._content_anchor(state.target_dir, state.bundle_dir, None),
    }
    rs.save(state)
    before = (rs.run_dir("r-recon") / "run.json").read_bytes()
    ops = _SupersedeOps(prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("noop")
    assert (rs.run_dir("r-recon") / "run.json").read_bytes() == before
    # Провенанс не разрешался — иначе §I5 стоял бы не выше §I7.
    assert ops.touched == []
    assert ("pr_facts", 403) not in ops.calls


#: SHA коммита correction-PR (#403) и штамп-коммита нашей доставки v1 (#5).
_CORRECTION_SHA = "c-correction"
_V1_STAMP_SHA = "c-v1-stamp"
#: PR доставки v1 в форме кандидата `prs_containing_commit`: вмержен в
#: master, содержит штамп-коммит — то есть по всем формальным признакам
#: correction, и отличает его от настоящего ТОЛЬКО леджер прогона.
_V1_TASKS_PR = {**_MERGED_PR, "number": 5, "mergeCommit": _V1_STAMP_SHA}


def _supersede_with_correction_touching_requirements(tmp_path, monkeypatch, **ops_kw):
    """v1 доставлена и вмержена; correction-PR правит ТОЛЬКО requirements.

    Боевая форма входа, которой у фикстуры не было: correction анкера НЕ
    касается (перепиновка downstream — механическая и выполняется штампом
    переиздания), поэтому последним, кто трогал анкер, остаётся
    штамп-коммит нашего же tasks-PR доставки v1. На старой фикстуре
    (`files=[requirements, анкер]`) поузловой §I7 проверялся входом, где
    он неотличим от bundle-wide, а поиск провенанса — входом, где своя
    доставка и correction неразличимы.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _stamp_base_as_previous_delivery(state)
    v1_content = tb._content_anchor(state.target_dir, state.bundle_dir, None)
    _apply_correction_to_node(state, "10-requirements.md")
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "БЛОБ-ДОСТАВКИ-v1",
        "content_anchor": v1_content,
    }
    rs.save(state)
    kw = {
        # requirements приехал correction-PR'ом, остальные узлы — штампом
        # доставки v1; ровно это и делает шаг 1 §I7 поузловым.
        "commit": _V1_STAMP_SHA,
        "commits": {_REQUIREMENTS_REL: _CORRECTION_SHA},
        "prs_by_sha": {
            _CORRECTION_SHA: [_MERGED_PR],
            _V1_STAMP_SHA: [_V1_TASKS_PR],
        },
        "files": [_REQUIREMENTS_REL],
        "files_by_pr": {5: [f"{state.bundle_dir}/{f}" for f, _ in tb._BUNDLE_DAG]},
        **ops_kw,
    }
    return state, _SupersedeOps(**kw)


def test_supersede_after_merged_revision_is_noop_again(tmp_path, monkeypatch):
    """Повтор сразу после мержа v2 — снова бесследный no-op.

    Последний, кто трогал анкер, теперь tasks-PR самой ревизии v2 (#77):
    ищи переиздание провенанс до сверки, оно приняло бы СВОЙ ЖЕ PR за
    correction, взяло бы его подпись и завело v3 — и так до бесконечности.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state, ops = _supersede_with_correction_touching_requirements(tmp_path, monkeypatch)
    assert tb.deliver_superseded(state, ops).kind == "delivered"
    # Рабочее дерево = то, что доставила и вмержила v2 (её штамп в base).
    state = rs.load("r-recon")
    before = (rs.run_dir("r-recon") / "run.json").read_bytes()
    tasks_pr_v2 = {**_MERGED_PR, "number": 77}
    again = _SupersedeOps(commit="c-v2", prs=[tasks_pr_v2])
    assert tb.deliver_superseded(state, again) == tb.SupersedeResult("noop")
    assert (rs.run_dir("r-recon") / "run.json").read_bytes() == before
    assert again.touched == []
    assert ("pr_facts", 77) not in again.calls


class _RevisionPrOps(_SupersedeOps):
    """У ревизии есть свой PR: `find_pr` отдаёт его, `pr_facts` различает
    correction-PR (провенанс, номер из `_MERGED_PR`) и PR ревизии
    (идентичность — state + headRefOid)."""

    def __init__(self, pr=None, pr_state="OPEN", head="h", local_head=None, **kw):
        super().__init__(**kw)
        self.pr, self.pr_state, self.head = pr, pr_state, head
        # Локальный head ВЕТКИ ревизии (не HEAD базы): им управляет
        # `_recover_commit` (§I3.1) — None означает «коммита ещё нет».
        self.local_head = local_head

    def rev_parse(self, target_dir, ref):
        # `local_head` подменяет ТОЛЬКО head ветки ревизии. База ("master")
        # уходит к базовому стабу вместе с HEAD: иначе она отвечала бы
        # головой чужой ветки — и гейт пинул бы доставку не тем SHA.
        if ref in ("HEAD", "master"):
            return super().rev_parse(target_dir, ref)
        return self.local_head

    def find_pr(self, repo_slug, branch, *, any_state=False):
        self.calls.append(("find_pr", branch))
        return self.pr

    def pr_facts(self, repo_slug, pr):
        self.calls.append(("pr_facts", pr))
        if pr == self.pr:
            return {"state": self.pr_state, "headRefOid": self.head}
        return super().pr_facts(repo_slug, pr)


def _revision_intent(state, prospective, **over):
    """Намерение ревизии v2 в форме §I4 (та же, что пишет _start_revision)."""
    from governance import task_bridge as tb

    intent = {
        "status": "started",
        "revision": 2,
        "branch": "spec/WS-alpha-7-tasks-v2",
        "base_sha": "base-sha-1",
        "prospective_anchor": prospective,
        "tasks_version": 3,
        "dag": [[f, list(u)] for f, u in tb._BUNDLE_DAG],
        "dag_source": "previous_delivery",
        "supersedes": 1,
        "expected_generated_at": "2026-09-09T10:00:00+03:00",
        "tasks_blob": None,
        "head_sha": None,
    }
    intent.update(over)
    return intent


def _seed_revision(state, monkeypatch, **over):
    """v1 доставлена + незавершённая (по умолчанию) ревизия v2 в леджере."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    # База переиздания — бандл, проштампованный вмерженной доставкой v1
    # (идемпотентно, если вызывающий уже привёл её в это состояние).
    _stamp_base_as_previous_delivery(state)
    _by, _at = _pr_signature(403)
    prospective = tb._prospective_anchor(state.target_dir, state.bundle_dir, None)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}
    state.ops["tasks-deliver-v2"] = _revision_intent(state, prospective, **over)
    rs.save(state)
    return prospective


def test_supersede_returns_existing_pr_when_revision_completed(tmp_path, monkeypatch):
    """§I3 «completed | OPEN»: вернуть PR ревизии, v<N+1> НЕ создаётся."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(
        state,
        monkeypatch,
        status="completed",
        pr=9,
        head_sha="h",
        anchor="ANCHOR-V2",
    )
    before = dict(rs.load("r-recon").ops["tasks-deliver-v2"])
    ops = _RevisionPrOps(pr=9, pr_state="OPEN", prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("returned", 9)
    saved = rs.load("r-recon")
    assert len(tb._revisions(saved)) == 1  # v3 не заведена
    # §I4: завершённая запись не перезаписывается — ни один байт.
    assert saved.ops["tasks-deliver-v2"] == before
    assert not any(c[0] == "ensure_branch" for c in ops.calls)
    # Факты PR ревизии реально запрашиваются (C-8: их берёт цикл и
    # передаёт в решение аргументом, а не запрашивает трижды).
    assert ("find_pr", "spec/WS-alpha-7-tasks-v2") in ops.calls


def test_supersede_after_merged_revision_starts_next_one(tmp_path, monkeypatch):
    """§I3 «completed | MERGED»: реконсилировать нечего, дальше решает §I5.

    Обратная сторона предыдущего теста: если бы завершённую ревизию с
    ВМЕРЖЕННЫМ PR тоже возвращали, переиздание после неё стало бы
    невозможным навсегда."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(
        state,
        monkeypatch,
        status="completed",
        pr=9,
        head_sha="h",
        anchor="СТАРЫЙ-V2",
    )
    ops = _RevisionPrOps(pr=9, pr_state="MERGED", prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("delivered", 77)
    saved = rs.load("r-recon")
    assert [n for n, _ in tb._revisions(saved)] == [2, 3]
    assert saved.ops["tasks-deliver-v3"]["supersedes"] == 2
    assert ("ensure_branch", "spec/WS-alpha-7-tasks-v3") in ops.calls
    assert saved.ops["tasks-deliver-v2"]["pr"] == 9  # v2 цела


def test_supersede_asks_github_once_per_revision(tmp_path, monkeypatch):
    """Реконсиляция ревизии — один `find_pr` и один `pr_facts` (C-8).

    Было четыре запроса на ревизию: цикл спрашивал `find_pr`+`pr_facts`, и
    `_reconcile_revision` повторяла `find_pr` и звала `pr_facts` дважды.
    Функционально безвредно, но на живом `gh` это лишний источник флака."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(
        state,
        monkeypatch,
        status="completed",
        pr=9,
        head_sha="h",
        anchor="ANCHOR-V2",
    )
    ops = _RevisionPrOps(pr=9, pr_state="OPEN", prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("returned", 9)
    assert ops.calls.count(("find_pr", "spec/WS-alpha-7-tasks-v2")) == 1
    assert ops.calls.count(("pr_facts", 9)) == 1


def test_supersede_returns_open_pr_of_first_delivery(tmp_path, monkeypatch):
    """§I3 строка 1 для исторической v1: её PR OPEN → вернуть его.

    Цикл реконсиляции v1 не видит (`_revisions` собирает только
    `tasks-deliver-v<N>`), и до фикса (major C-1) это состояние уходило в
    `_previous_tasks_version` — RC 1 с сообщением про версию вместо
    контрактных RC 0 + возврат PR, либо (если спека в base есть) второй
    открытый PR на ту же спеку."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}
    rs.save(state)
    before = (rs.run_dir("r-recon") / "run.json").read_bytes()
    ops = _RevisionPrOps(pr=5, pr_state="OPEN", prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("returned", 5)
    saved = rs.load("r-recon")
    assert tb._revisions(saved) == []  # v2 не заведена
    assert not any(c[0] == "ensure_branch" for c in ops.calls)
    # Как и no-op §I5: решение принято, леджер не тронут.
    assert (rs.run_dir("r-recon") / "run.json").read_bytes() == before


def test_supersede_refuses_when_first_delivery_pr_closed_unmerged(
    tmp_path, monkeypatch
):
    """§I3 «любое | CLOSED-unmerged» — включая v1: fail-closed."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}
    rs.save(state)
    ops = _RevisionPrOps(pr=5, pr_state="CLOSED", prs=[_MERGED_PR])
    with pytest.raises(RuntimeError, match="closed without a merge"):
        tb.deliver_superseded(state, ops)
    assert tb._revisions(rs.load("r-recon")) == []


def test_supersede_ignores_first_delivery_pr_when_revision_is_last(
    tmp_path, monkeypatch
):
    """PR v1 разбирается ТОЛЬКО когда v1 и есть последняя доставка.

    После ревизии v2 предыдущая доставка — она; висящий PR v1 (например,
    закрытый вручную после мержа ревизии) переиздание не блокирует."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(
        state,
        monkeypatch,
        status="completed",
        pr=9,
        head_sha="h",
        anchor="СТАРЫЙ-V2",
    )

    # PR ревизии (9) вмержен, PR v1 (5) — закрыт без мержа.
    class _Ops(_RevisionPrOps):
        def pr_facts(self, repo_slug, pr):
            if pr == 5:
                return {"state": "CLOSED"}
            return super().pr_facts(repo_slug, pr)

    ops = _Ops(pr=9, pr_state="MERGED", prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("delivered", 77)
    assert [n for n, _ in tb._revisions(rs.load("r-recon"))] == [2, 3]


def test_supersede_completes_started_revision_with_merged_pr(tmp_path, monkeypatch):
    """§I3 «started | MERGED»: op завершается этим PR, новой ревизии нет.

    Идентичность здесь сверяется по `headRefOid` PR (это делает
    `_reconcile_revision`), а не по локальной ветке: `local_head` нарочно
    уехал — восстановление коммита (§I3.1) на этой строке не при делах."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    prospective = _seed_revision(state, monkeypatch, head_sha="h")
    ops = _RevisionPrOps(
        pr=7, pr_state="MERGED", prs=[_MERGED_PR], local_head="ДВИНУЛИ-СНАРУЖИ"
    )
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("returned", 7)
    saved = rs.load("r-recon")
    assert len(tb._revisions(saved)) == 1
    rev = saved.ops["tasks-deliver-v2"]
    assert rev["status"] == "completed"
    assert (rev["pr"], rev["anchor"], rev["head_sha"]) == (7, prospective, "h")
    assert not any(c[0] == "create_draft_pr" for c in ops.calls)


def test_supersede_resumes_started_revision_with_open_pr(tmp_path, monkeypatch):
    """§I3 «started | OPEN, base совпал»: ревизия завершается ЭТИМ PR,
    второй PR не создаётся."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(state, monkeypatch, head_sha="h")
    ops = _RevisionPrOps(pr=7, pr_state="OPEN", prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("returned", 7)
    saved = rs.load("r-recon")
    assert len(tb._revisions(saved)) == 1
    assert saved.ops["tasks-deliver-v2"]["status"] == "completed"
    assert saved.ops["tasks-deliver-v2"]["pr"] == 7
    assert not any(c[0] == "create_draft_pr" for c in ops.calls)


def test_supersede_resumes_started_revision_with_open_pr_moved_branch(
    tmp_path, monkeypatch
):
    """Та же строка §I3, но ЛОКАЛЬНАЯ ветка уехала — RC 0, не отказ.

    Доставка ревизии дошла до конца (коммит `h`, push, PR #7 OPEN на
    `headRefOid == h`), а процесс умер до `_complete_revision`; оператор
    тем временем подвинул локальную `spec/<ws-id>-tasks-v2` на чужой SHA.
    Гвард §I3.1 сверяет ЛОКАЛЬНЫЙ head, и зовись он на этом исходе —
    возобновление падало бы «ветку двигали снаружи» там, где делать
    нечего: идентичность доказана `headRefOid`, доставка не
    переигрывается, ветка не трогается."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(state, monkeypatch, head_sha="h")
    ops = _RevisionPrOps(
        pr=7,
        pr_state="OPEN",
        head="h",
        local_head="чужой-коммит",
        prs=[_MERGED_PR],
    )
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("returned", 7)
    saved = rs.load("r-recon")
    assert len(tb._revisions(saved)) == 1  # v3 не заведена
    assert saved.ops["tasks-deliver-v2"]["status"] == "completed"
    assert saved.ops["tasks-deliver-v2"]["pr"] == 7
    assert not any(
        c[0] in ("ensure_branch", "commit_paths", "push_branch", "create_draft_pr")
        for c in ops.calls
    )


def test_supersede_resumes_started_revision_without_pr(tmp_path, monkeypatch):
    """§I3.1 «started, PR-а нет, base совпал»: доставка доводится в ТОЙ ЖЕ
    ветке, детерминированно из намерения — один PR, новой ревизии нет."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(state, monkeypatch)
    ops = _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("delivered", 77)
    saved = rs.load("r-recon")
    assert len(tb._revisions(saved)) == 1  # v3 не заведена
    assert saved.ops["tasks-deliver-v2"]["status"] == "completed"
    assert ("ensure_branch", "spec/WS-alpha-7-tasks-v2") in ops.calls
    # Байты — из намерения, не из текущего времени и не из свежего счётчика.
    text = (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").read_text(
        encoding="utf-8"
    )
    assert 'generated_at: "2026-09-09T10:00:00+03:00"' in text
    assert "version: 3" in text


def test_supersede_refuses_resume_when_branch_missing_locally(tmp_path, monkeypatch):
    """Прод-путь §I3.1 «head_sha записан, ветки в клоне нет, PR-а нет».

    Дырой этого места была не диагностика, а ЗАПИСЬ ЖУРНАЛА: доставка
    переигрывалась от base, `_commit_facts_cb` перезаписывал `head_sha`
    намерения новым SHA и сохранял run.json — ДО `push_branch`, который
    дальше отвергался как non-ff. Состояние самовоспроизводилось: на
    следующем заходе локальный head совпадал с уже ЗАТЁРТЫМ `head_sha`,
    и ревизия чинилась только `--abandon-revision`.

    Проверяется именно сохранность факта: `head_sha` в леджере тот же,
    коммита и push не было."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(state, monkeypatch, head_sha="запушенный-коммит")
    # local_head=None — ветки ревизии в этом клоне нет; PR-а тоже нет.
    ops = _RevisionPrOps(pr=None, local_head=None, prs=[_MERGED_PR])
    with pytest.raises(RuntimeError, match="--abandon-revision 2"):
        tb.deliver_superseded(state, ops)
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["head_sha"] == "запушенный-коммит"  # durable-факт цел
    assert saved["status"] == "started"
    assert not any(
        c[0] in ("ensure_branch", "commit_paths", "push_branch", "create_draft_pr")
        for c in ops.calls
    )


def test_supersede_refuses_merged_pr_without_recorded_head_sha(tmp_path, monkeypatch):
    """`head_sha` пуст, а PR ВМЕРЖЕН — присвоить его нельзя.

    `_reconcile_revision` при пустом `head_sha` сверку `headRefOid`
    пропускает, поэтому чужой PR под именем нашей ветки завершил бы
    ревизию. Наш коммит всегда пишет `head_sha` ДО push, значит такой PR
    завёл не этот прогон — fail-closed до операторского решения."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(state, monkeypatch, head_sha=None)
    ops = _RevisionPrOps(pr=7, pr_state="MERGED", prs=[_MERGED_PR])
    with pytest.raises(RuntimeError, match="--abandon-revision 2"):
        tb.deliver_superseded(state, ops)
    assert rs.load("r-recon").ops["tasks-deliver-v2"]["status"] == "started"


def test_supersede_refuses_open_pr_without_recorded_head_sha(tmp_path, monkeypatch):
    """То же для возобновления: PR открыт, `head_sha` пуст — не наш PR."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(state, monkeypatch, head_sha=None)
    ops = _RevisionPrOps(pr=7, pr_state="OPEN", prs=[_MERGED_PR])
    with pytest.raises(RuntimeError, match="--abandon-revision 2"):
        tb.deliver_superseded(state, ops)
    assert rs.load("r-recon").ops["tasks-deliver-v2"]["status"] == "started"
    assert not any(c[0] == "create_draft_pr" for c in ops.calls)


def test_supersede_resume_refuses_foreign_commit(tmp_path, monkeypatch):
    """§I3.1 подключена к проду: в ветке ревизии лежит чужой коммит
    (родитель не `base_sha`) — возобновление fail-closed, не доставка."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(state, monkeypatch)
    ops = _RevisionPrOps(pr=None, local_head="commitX", prs=[_MERGED_PR])
    with pytest.raises(RuntimeError, match="a foreign commit"):
        tb.deliver_superseded(state, ops)
    assert not any(c[0] == "create_draft_pr" for c in ops.calls)


def test_supersede_resumes_when_branch_stands_on_base(tmp_path, monkeypatch):
    """Падение между `ensure_branch` и `commit_paths` — ремонтируемо.

    Прод-путь blocker'а C-2: ветка ревизии существует и стоит на её
    `base_sha`, коммита доставки нет. До фикса возобновление объявляло
    собственную ветку чужой («чужой коммит») и ревизия чинилась только
    `--abandon-revision`, хотя контракт обещал доведение доставки."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(state, monkeypatch)
    # local_head == base_sha намерения: ровно то, что оставляет
    # `ensure_branch`, создающая ветку от текущего HEAD.
    ops = _RevisionPrOps(pr=None, local_head="base-sha-1", prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("delivered", 77)
    saved = rs.load("r-recon")
    assert len(tb._revisions(saved)) == 1  # v3 не заведена
    assert saved.ops["tasks-deliver-v2"]["status"] == "completed"
    assert ("ensure_branch", "spec/WS-alpha-7-tasks-v2") in ops.calls


def test_supersede_v1_completed_without_pr_fails_closed(tmp_path, monkeypatch):
    """devtools#170: `completed` without a PR number is a broken ledger for the
    ordinary delivery (it refuses) — and must be for the supersede too: with
    no number nobody can tell whether the first PR still hangs open, and a
    second PR would be opened silently."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "anchor": "СТАРЫЙ"}
    rs.save(state)
    before = (rs.run_dir("r-recon") / "run.json").read_bytes()
    ops = _SupersedeOps(prs=[_MERGED_PR])
    with pytest.raises(RuntimeError, match="without a PR number"):
        tb.deliver_superseded(state, ops)
    assert (rs.run_dir("r-recon") / "run.json").read_bytes() == before
    assert ops.touched == []


def test_supersede_abandons_shifted_revision_and_starts_next(tmp_path, monkeypatch):
    """§I3 «started | нет PR | base сдвинулся» — СКВОЗЬ `deliver_superseded`.

    Соседний `test_reconcile_started_no_pr_shifted_base_abandons` проверяет
    только ИМЯ перехода, а что с этим именем делает переиздание, не
    проверял никто: ветка `abandon_and_next` не исполнялась ни одним
    тестом — канарейка `raise` в её начале проходила незамеченной (F-08,
    мутации M49/M50). А это ровно тот контур, который сообщения об отказах
    объявляют ЕДИНСТВЕННЫМ выходом оператора.

    Ожидание: v2 становится терминальной `abandoned` с непустой причиной,
    заводится v3 и возвращается её PR."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    # base намерения — позапрошлый: апстрим уехал, пока ревизия лежала.
    _seed_revision(state, monkeypatch, base_sha="БАЗА-ПОЗАПРОШЛАЯ")
    ops = _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("delivered", 77)
    saved = rs.load("r-recon")
    v2 = saved.ops["tasks-deliver-v2"]
    assert v2["status"] == "abandoned"
    assert "base moved" in v2["reason"]
    assert [n for n, _ in tb._revisions(saved)] == [2, 3]
    # Предыдущая ДОСТАВКА — по-прежнему v1: брошенная v2 ничего не
    # доставила, и `supersedes` обязан указывать мимо неё.
    assert saved.ops["tasks-deliver-v3"]["supersedes"] == 1
    assert ("ensure_branch", "spec/WS-alpha-7-tasks-v3") in ops.calls


def test_supersede_skips_abandoned_revision(tmp_path, monkeypatch):
    """Вторая половина того же контура: `abandoned` не реконсилируется.

    Ревизию только что абандонил оператор (`--abandon-revision 2`), и её
    брошенная ветка может нести открытый PR — закрыть его оператор был не
    обязан. Пропуск в цикле реконсиляции тестами не исполнялся вовсе
    (F-08, канарейка M51): без него переиздание уткнулось бы в этот PR и
    отказало «решите судьбу PR явно» — по кругу, в уже решённой ревизии.

    Различитель здесь наблюдаемый: PR #999 подан, и если бы запись
    разбиралась, `find_pr` его нашёл бы и отказ состоялся."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(
        state,
        monkeypatch,
        status="abandoned",
        reason="оператор закрыл PR",
    )
    ops = _RevisionPrOps(pr=999, pr_state="OPEN", prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("delivered", 77)
    saved = rs.load("r-recon")
    assert [n for n, _ in tb._revisions(saved)] == [2, 3]
    assert saved.ops["tasks-deliver-v2"]["status"] == "abandoned"
    assert saved.ops["tasks-deliver-v2"]["reason"] == "оператор закрыл PR"
    assert saved.ops["tasks-deliver-v3"]["supersedes"] == 1
    # Терминальную запись не спрашивают у GitHub вовсе.
    assert ("find_pr", "spec/WS-alpha-7-tasks-v2") not in ops.calls


def test_supersede_refuses_resume_with_different_dag(tmp_path, monkeypatch):
    """Возобновление с другим --legacy-bundle дало бы другие байты."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(
        state,
        monkeypatch,
        dag=[
            ["00-charter.md", []],
            ["10-requirements.md", ["charter"]],
        ],
    )
    with pytest.raises(RuntimeError, match="another DAG composition"):
        tb.deliver_superseded(state, _RevisionPrOps(pr=None, prs=[_MERGED_PR]))


def test_supersede_records_commit_facts_before_push(tmp_path, monkeypatch):
    """§I3: head_sha/tasks_blob durable-записаны МЕЖДУ коммитом и push.

    Стаб `push_branch` читает run.json С ДИСКА в момент вызова: падение
    между коммитом и push обязано оставить ревизию опознаваемой."""
    from governance import run_state as rs
    from governance import task_bridge as tb
    from governance.stale_adapter import blob_sha1

    state = _supersede_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}
    rs.save(state)

    class _WatchPush(_SupersedeOps):
        def __init__(self, **kw):
            super().__init__(**kw)
            # Снимок на КАЖДЫЙ push: утверждается ПЕРВЫЙ — иначе поздний
            # push замаскировал бы запись фактов, сделанную после него.
            self.at_push: list[dict | None] = []

        def push_branch(self, target_dir, branch):
            self.at_push.append(rs.load("r-recon").ops.get("tasks-deliver-v2"))
            super().push_branch(target_dir, branch)

    ops = _WatchPush(prs=[_MERGED_PR])
    tb.deliver_superseded(state, ops)
    delivered = (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").read_text(
        encoding="utf-8"
    )
    assert ops.at_push and ops.at_push[0] is not None
    assert ops.at_push[0]["head_sha"] == "commit-sha-1"
    assert ops.at_push[0]["tasks_blob"] == blob_sha1(delivered)


def test_supersede_records_tasks_blob_before_commit(tmp_path, monkeypatch):
    """§I3.1: падение сразу ПОСЛЕ коммита оставляет ревизию с `head_sha:
    null`, но с записанным `tasks_blob` — и такой коммит следующий заход
    ПРИНИМАЕТ, а не объявляет чужим.

    Если оба факта писать одним действием, состояние «коммит есть,
    head_sha null» всегда приходит и с `tasks_blob: null`, и строка
    §I3.1 «null + подходящий коммит → принять» недостижима."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}
    rs.save(state)

    class _DieAfterCommit(_SupersedeOps):
        """Коммит СОСТОЯЛСЯ, процесс умер до записи head_sha."""

        def commit_paths(self, target_dir, paths, message):
            super().commit_paths(target_dir, paths, message)
            raise RuntimeError("процесс убит сразу после коммита")

    with pytest.raises(RuntimeError, match="убит сразу после коммита"):
        tb.deliver_superseded(state, _DieAfterCommit(prs=[_MERGED_PR]))
    saved = rs.load("r-recon")
    op = saved.ops["tasks-deliver-v2"]
    assert op["status"] == "started"
    assert op["head_sha"] is None
    assert op["tasks_blob"]

    class _WithOrphanCommit(_SupersedeOps):
        """В ветке ревизии лежит НАШ коммит: родитель и блоб — из намерения."""

        def rev_parse(self, target_dir, ref):
            if ref == "HEAD":
                return super().rev_parse(target_dir, ref)
            return "commit-1"

        def commit_parent(self, target_dir, sha):
            return op["base_sha"]

        def blob_in_commit(self, target_dir, sha, rel_path):
            return op["tasks_blob"]

    # Гвард молчит: коммит опознан своим. Возврата у него нет (F-03) —
    # «принять его» исполняет сама доставка, её after_commit пишет
    # head_sha этого же коммита.
    assert tb._recover_commit(saved, _WithOrphanCommit(), 2, op) is None


def test_supersede_fails_when_actual_anchor_differs(tmp_path, monkeypatch):
    """§I2: фактический штамп разошёлся с проспективным — фатально.

    Ревизия остаётся `started` (её разберёт реконсиляция), push не идёт."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}
    rs.save(state)
    monkeypatch.setattr(
        tb,
        "_prospective_anchor",
        lambda *a, **kw: "0000000ложный-проспективный-штамп",
    )
    ops = _SupersedeOps(prs=[_MERGED_PR])
    with pytest.raises(RuntimeError, match="diverged from the prospective"):
        tb.deliver_superseded(state, ops)
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["status"] == "started"
    assert not any(c[0] == "push_branch" for c in ops.calls)


def test_supersede_write_ahead_survives_delivery_failure(tmp_path, monkeypatch):
    """§I4: падение внутри deliver() оставляет ревизию `started` с намерением."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}
    rs.save(state)

    class _FailingPr(_SupersedeOps):
        def create_draft_pr(self, *a, **kw):
            raise RuntimeError("gh pr create упал")

    with pytest.raises(RuntimeError, match="gh pr create упал"):
        tb.deliver_superseded(state, _FailingPr(prs=[_MERGED_PR]))
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["status"] == "started"
    assert saved["branch"] == "spec/WS-alpha-7-tasks-v2"
    assert saved["base_sha"] == "base-sha-1"
    assert saved["supersedes"] == 1
    assert saved["expected_generated_at"]
    # Коммит уже был — факты опознания записаны хуками ДО падения на PR.
    assert saved["head_sha"] == "commit-sha-1"
    assert saved["tasks_blob"]


def test_supersede_base_sha_unknown_fails_closed(tmp_path, monkeypatch):
    """rev_parse('HEAD') → None: «база та же» выродилась бы в тождество."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}
    rs.save(state)

    class _NoHead(_SupersedeOps):
        def rev_parse(self, target_dir, ref):
            return None

    with pytest.raises(RuntimeError, match="HEAD"):
        tb.deliver_superseded(state, _NoHead(prs=[_MERGED_PR]))


def test_previous_tasks_version_missing_spec_refuses(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").unlink()
    with pytest.raises(RuntimeError, match="was not found on the base"):
        tb._previous_tasks_version(state)


def test_previous_tasks_version_unparsable_frontmatter_refuses(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").write_text(
        "нет frontmatter вовсе\n", encoding="utf-8"
    )
    with pytest.raises(RuntimeError, match="the frontmatter cannot be parsed"):
        tb._previous_tasks_version(state)


def test_previous_tasks_version_broken_yaml_refuses(tmp_path, monkeypatch):
    """Разделители целы, а YAML между ними битый — тот же fail-closed.

    Соседний тест подаёт «нет frontmatter вовсе» — это ValueError-ветка
    `split_frontmatter`. Сбой самого парсера шёл `yaml.YAMLError`, мимо
    `except ValueError` здесь и мимо `except RuntimeError` в `main`:
    вместо «версию гадать нельзя» оператор получал трейсбек PyYAML."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").write_text(
        "---\nspec_stage: tasks\nversion: [1, 2\n---\n\nbody\n",
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="the frontmatter cannot be parsed"):
        tb._previous_tasks_version(state)


def test_previous_tasks_version_non_integer_refuses(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").write_text(
        '---\nspec_stage: tasks\nversion: "две"\n---\n\nbody\n',
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="is not an integer"):
        tb._previous_tasks_version(state)


def test_supersede_not_completed_run_refuses(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch, status="waiting_human_merge")
    with pytest.raises(RuntimeError, match="completed"):
        tb.deliver_superseded(state, _SupersedeOps(prs=[_MERGED_PR]))


def test_supersede_dirty_target_refuses(tmp_path, monkeypatch):
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}

    class _DirtyOps(_SupersedeOps):
        def is_dirty(self, target_dir):
            return True

    with pytest.raises(RuntimeError, match="is dirty"):
        tb.deliver_superseded(state, _DirtyOps(prs=[_MERGED_PR]))


def test_supersede_no_prior_delivery_refuses(tmp_path, monkeypatch):
    """Свежий прогон без единой доставки — переиздавать нечего."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    # _recon_state кладёт state.pr = 5 по умолчанию, но op tasks-deliver не
    # заводит — прогон формально не доставлял ничего.
    with pytest.raises(RuntimeError, match="nothing to reissue"):
        tb.deliver_superseded(state, _SupersedeOps(prs=[_MERGED_PR]))


def test_cli_supersede_calls_deliver_superseded(tmp_path, monkeypatch, capsys):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    _recon_state(tmp_path, monkeypatch)
    called = {}

    def _fake(s, o, legacy_bundle=None, replace=None):
        called["args"] = (s.run_id, legacy_bundle, replace)
        return tb.SupersedeResult("delivered", 77)

    monkeypatch.setattr(tb, "deliver_superseded", _fake)
    monkeypatch.setattr(tb, "RealOps", lambda: object())
    assert tb.main(["--run-id", "r-recon", "--supersede"]) == 0
    assert called["args"] == ("r-recon", None, None)
    assert "the reissued tasks spec is delivered: PR #77" in (capsys.readouterr().out)


def test_cli_supersede_passes_flags_through(tmp_path, monkeypatch, capsys):
    """Флаги переиздания доходят до реализации НЕДЕФОЛТНЫМИ значениями.

    Соседний тест запускает голый `--supersede` и ожидает `None`, а `None`
    совпадает и с «флаг проброшен», и с «флаг выброшен» — учебная
    тавтология на стабе: обрыв `--approval-pr` и `--legacy-bundle` в
    диспетчере проходил незаметно (F-10, мутации M63/M64). Цена обрыва
    высока: `--approval-pr` — единственный операторский выход из отказа
    «ноль или несколько кандидатов» (§I7), `--legacy-bundle` —
    единственный способ переиздать легаси-бандл."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    _recon_state(tmp_path, monkeypatch)
    called = {}

    def _fake(s, o, legacy_bundle=None, replace=None):
        called["args"] = (s.run_id, legacy_bundle, replace)
        return tb.SupersedeResult("delivered", 77)

    monkeypatch.setattr(tb, "deliver_superseded", _fake)
    monkeypatch.setattr(tb, "RealOps", lambda: object())
    assert (
        tb.main(
            [
                "--run-id",
                "r-recon",
                "--supersede",
                "--legacy-bundle",
                "5",
            ]
        )
        == 0
    )
    assert called["args"] == ("r-recon", 5, None)


def test_cli_supersede_noop_is_success(tmp_path, monkeypatch, capsys):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    _recon_state(tmp_path, monkeypatch)
    monkeypatch.setattr(
        tb,
        "deliver_superseded",
        lambda s, o, legacy_bundle=None, approval_pr=None, replace=None: (
            tb.SupersedeResult("noop")
        ),
    )
    monkeypatch.setattr(tb, "RealOps", lambda: object())
    assert tb.main(["--run-id", "r-recon", "--supersede"]) == 0
    # No-op о себе уже сказал сам («апстрим не менялся»); строки о
    # доставке быть не должно — доставки не было.
    assert "delivered" not in capsys.readouterr().out


def test_cli_supersede_returned_pr_is_not_announced_as_delivered(
    tmp_path, monkeypatch, capsys
):
    """Возврат существующего PR СКВОЗЬ `main`: строки о доставке НЕТ.

    Реконсиляция §I3 в терминальных исходах отдаёт номер уже открытого PR
    (здесь — первой доставки) и сама говорит о нём правду. Пока `main`
    различал только `pr is None`, поверх правдивой строки печаталось
    «переизданная tasks-спека доставлена: PR #5»: две строки подряд,
    противоречащие друг другу, при RC 0 — оператор читает последнюю и
    идёт мержить ЧУЖОЙ PR как переиздание, хотя ни ветки
    `spec/<ws-id>-tasks-v<N>`, ни нового PR не создавалось.

    Интеграционные тесты возврата PR идут мимо `main`, а CLI-тесты
    подменяют `deliver_superseded` заглушкой — противоречие не ловилось
    ничем, поэтому здесь через `main` идёт НАСТОЯЩАЯ реализация."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}
    rs.save(state)
    ops = _RevisionPrOps(pr=5, pr_state="OPEN", prs=[_MERGED_PR])
    monkeypatch.setattr(tb, "RealOps", lambda: ops)
    assert tb.main(["--run-id", "r-recon", "--supersede"]) == 0
    out = capsys.readouterr().out
    assert "the first delivery is already open as PR #5" in out
    assert "the reissued tasks spec is delivered" not in out
    # И вывод не расходится с фактами: ветки/PR не создавалось.
    assert not any(c[0] == "ensure_branch" for c in ops.calls)
    assert tb._revisions(rs.load("r-recon")) == []


def test_cli_supersede_delivery_is_announced(tmp_path, monkeypatch, capsys):
    """Обратная сторона: состоявшаяся доставка объявляется.

    Без этого теста «не печатать на возврате» удовлетворяется и полным
    удалением строки — оператор терял бы номер PR своего переиздания."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "СТАРЫЙ-ДРУГОЙ",
    }
    rs.save(state)
    ops = _SupersedeOps(prs=[_MERGED_PR])
    monkeypatch.setattr(tb, "RealOps", lambda: ops)
    assert tb.main(["--run-id", "r-recon", "--supersede"]) == 0
    assert "the reissued tasks spec is delivered: PR #77" in (capsys.readouterr().out)
    assert ("ensure_branch", "spec/WS-alpha-7-tasks-v2") in ops.calls


def test_cli_supersede_missing_bundle_dir_is_diagnosed(tmp_path, monkeypatch, capsys):
    """Тот же отказ СКВОЗЬ `main`: RC 1 и диагностика, не трейсбек.

    Проверяется граница, на которой находка и видна оператору: `main`
    ловит только `RuntimeError`, поэтому классификация исключения в
    `_previous_dag` решает, увидит он процедуру или стек PyYAML-подобным
    образом — сырой `FileNotFoundError` пролетел бы мимо `except`."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}
    rs.save(state)
    shutil.rmtree(Path(state.target_dir) / state.bundle_dir)
    ops = _RevisionPrOps(pr=5, pr_state="MERGED", prs=[_MERGED_PR])
    monkeypatch.setattr(tb, "RealOps", lambda: ops)
    assert tb.main(["--run-id", "r-recon", "--supersede"]) == 1
    assert "the bundle directory" in capsys.readouterr().out


def test_cli_abandon_revision_marks_and_returns_zero(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch)
    tb._start_revision(state, 2, {"branch": "b", "base_sha": "s"})
    assert (
        tb.main(
            [
                "--run-id",
                "r-recon",
                "--abandon-revision",
                "2",
                "--reason",
                "PR закрыт вручную",
            ]
        )
        == 0
    )
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["status"] == "abandoned"
    # Причина оператора доходит ДО леджера (F-10, мутация M65): она
    # хранится навсегда и есть единственное объяснение, почему ревизия
    # брошена; утверждать один `status` значит не отличить её от
    # подставленного литерала.
    assert saved["reason"] == "PR закрыт вручную"


def test_cli_abandon_revision_unknown_number_fails_gracefully(
    tmp_path, monkeypatch, capsys
):
    """Опечатка в номере ревизии — сообщение и RC 1, не трейсбек."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    _recon_state(tmp_path, monkeypatch)
    monkeypatch.setattr(tb, "RealOps", lambda: object())
    rc = tb.main(
        [
            "--run-id",
            "r-recon",
            "--abandon-revision",
            "9",
            "--reason",
            "промах пальцем",
        ]
    )
    assert rc == 1
    assert "nothing to abandon" in capsys.readouterr().out


def test_cli_abandon_revision_completed_fails_gracefully(tmp_path, monkeypatch, capsys):
    """§I4: завершённая запись не мутируется — отказ, а не трейсбек."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch)
    tb._complete_revision(state, 2, pr=10, anchor="a")
    monkeypatch.setattr(tb, "RealOps", lambda: object())
    rc = tb.main(
        [
            "--run-id",
            "r-recon",
            "--abandon-revision",
            "2",
            "--reason",
            "передумал",
        ]
    )
    assert rc == 1
    assert "is completed" in capsys.readouterr().out
    # Запись цела: отказ не тронул её ни на байт.
    assert rs.load("r-recon").ops["tasks-deliver-v2"]["status"] == "completed"


def test_cli_supersede_with_abandon_revision_refuses(tmp_path, monkeypatch, capsys):
    """Два действия в одном прогоне — fail-closed, а не выбор за оператора.

    `--reason` передан: отказ обязан быть ИМЕННО про сочетание флагов, а
    не про недостающую причину."""
    from governance import task_bridge as tb

    with pytest.raises(SystemExit) as exc:
        tb.main(
            [
                "--run-id",
                "r",
                "--supersede",
                "--abandon-revision",
                "2",
                "--reason",
                "почему бы и нет",
            ]
        )
    assert exc.value.code == 2
    assert "different actions" in capsys.readouterr().err


@pytest.mark.parametrize(
    "extra",
    [["--supersede"], ["--abandon-revision", "2", "--reason", "р"]],
    ids=["supersede", "abandon"],
)
def test_cli_deliver_approve_with_other_action_refuses(
    extra, tmp_path, monkeypatch, capsys
):
    """`--deliver-approve` — третье действие, и оно тоже не молчит (C-6).

    Диспетчер проверяет флаги по очереди, поэтому без гварда первый
    сработавший молча съедал бы `--deliver-approve` — та же «победа
    второго флага», ради которой отбито `--supersede`+`--abandon-revision`.
    """
    from governance import task_bridge as tb

    with pytest.raises(SystemExit) as exc:
        tb.main(["--run-id", "r", "--deliver-approve", *extra])
    assert exc.value.code == 2
    assert "--deliver-approve" in capsys.readouterr().err


def test_cli_conform_approve_is_removed_with_a_named_way(capsys) -> None:
    """Снятый флаг отказывает с причиной и называет замену (devtools#386)."""
    from governance import task_bridge as tb

    with pytest.raises(SystemExit) as exc:
        tb.main(["--run-id", "r", "--conform-approve"])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "devtools#386" in err and "--deliver-approve" in err


def test_cli_abandon_revision_requires_reason(tmp_path, monkeypatch, capsys):
    from governance import task_bridge as tb

    with pytest.raises(SystemExit):
        tb.main(["--run-id", "r", "--abandon-revision", "2"])


# --- replace-переход: замена незамерженного предложения (§I10) -----------
#
# Живой случай: PR spec-runner#408 доставлен ревизией v3 с дефектными
# подписями (devtools#172). PR не вмержен и приниматься не должен, а
# выхода из контракта до этого перехода не было ни одного: закрыть — §I3
# fail-closed навсегда, абандонить — §I4 запрещает на терминальном
# статусе, оставить — §I3 возвращает тот же дефектный PR на каждом заходе.

_REPLACED_PR = 408
_REPLACED_BRANCH = "spec/WS-alpha-7-tasks-v3"
_REPLACED_HEAD = "head-of-v3"


class _ReplaceOps(_SupersedeOps):
    """`_SupersedeOps` + поверхность замены: факты, ревью, закрытие, ветка.

    Заменяемый PR отвечает СВОИМИ фактами (`state`/`headRefOid`), а не
    общим шаблоном `_ProvOps`: correction-PR обязан оставаться вмерженным
    в тех же тестах, где заменяемый открыт, — иначе провенанс §I7 падал
    бы раньше предмета теста и «замена отказала» было бы неотличимо от
    «подписи не нашлось».
    """

    def __init__(
        self,
        *,
        replaced_state="OPEN",
        replaced_head=_REPLACED_HEAD,
        reviews=(),
        threads=False,
        close_ok=True,
        facts_by_pr=None,
        remote_head=_REPLACED_HEAD,
        local_head=_REPLACED_HEAD,
        remote_delete_ok=True,
        local_delete_ok=True,
        **kw,
    ):
        # Ветка заменяемой ревизии РЕЗОЛВИТСЯ в её PR — так на живом
        # входе и есть, пока ветка жива. Пустая карта веток описывала бы
        # состояние «ветки v3 нет», на котором цикл §I3 упирается в
        # `pr is None` и проходит мимо заменяемой ревизии сам — предмет
        # проверки исчезал бы вместе с фикстурой.
        kw["branch_prs"] = {
            _REPLACED_BRANCH: _REPLACED_PR,
            **(kw.get("branch_prs") or {}),
        }
        super().__init__(**kw)
        # Факты ПОНОМЕРНО: заменяемый PR по умолчанию открыт, факты PR
        # новой ревизии задаются тестами окна C. Общий шаблон `_ProvOps`
        # (вмержен, подпись полна) остаётся дефолтом для остальных —
        # correction-PR обязан быть вмерженным в тех же тестах.
        self.facts_by_pr = {
            _REPLACED_PR: {
                "state": replaced_state,
                "headRefOid": replaced_head,
            },
            **(facts_by_pr or {}),
        }
        self.replaced_head = replaced_head
        # None остаётся None: им тесты проверяют «список ревью не получен».
        self.reviews = None if reviews is None else list(reviews)
        self.threads = threads
        self.close_ok = close_ok
        self.closed: list[tuple[int, str]] = []
        self.deleted: list[str] = []
        self.deleted_local: list[str] = []
        # Ветка отозванной ревизии ЖИВА и стоит на записанном head — так
        # на живом входе и есть до шага удаления. `None` моделирует
        # «ссылки уже нет», другой SHA — «под тем же именем чужая работа».
        self.remote_head = remote_head
        self.local_head = local_head
        self.remote_delete_ok = remote_delete_ok
        self.local_delete_ok = local_delete_ok

    def pr_facts(self, repo_slug, pr):
        if pr not in self.facts_by_pr:
            return super().pr_facts(repo_slug, pr)
        self.calls.append(("pr_facts", pr))
        return dict(self.facts_by_pr[pr])

    def pr_reviews(self, repo_slug, pr):
        self.calls.append(("pr_reviews", pr))
        return None if self.reviews is None else list(self.reviews)

    def unresolved_threads(self, repo_slug, pr):
        self.calls.append(("unresolved_threads", pr))
        return self.threads

    def close_pr(self, repo_slug, pr, comment):
        self.calls.append(("close_pr", pr))
        if self.close_ok:
            self.closed.append((pr, comment))
        return self.close_ok

    def remote_branch_head_fact(self, repo_slug, branch):
        self.calls.append(("remote_branch_head_fact", branch))
        actual = self.remote_head if branch == _REPLACED_BRANCH else None
        if actual is None:
            return Fact(Outcome.ABSENT, None, "ветки на origin нет")
        return Fact(Outcome.FOUND, actual, "ветка на origin прочитана")

    def rev_parse(self, target_dir, ref):
        if ref == _REPLACED_BRANCH:
            self.calls.append(("rev_parse", ref))
            return self.local_head
        return super().rev_parse(target_dir, ref)

    def local_branch_head_fact(self, target_dir, branch):
        actual = self.rev_parse(target_dir, branch)
        if actual is None:
            return Fact(Outcome.ABSENT, None, "локальной ветки нет")
        return Fact(Outcome.FOUND, actual, "локальная ветка прочитана")

    def delete_remote_branch(self, repo_slug, branch):
        self.calls.append(("delete_remote_branch", branch))
        if self.remote_delete_ok:
            self.deleted.append(branch)
        return self.remote_delete_ok

    def delete_local_branch(self, target_dir, branch):
        self.calls.append(("delete_local_branch", branch))
        if self.local_delete_ok:
            self.deleted_local.append(branch)
        return self.local_delete_ok


def _replace_state(tmp_path, monkeypatch, **rev3):
    """Прогон перед заменой: v1 вмержена, v3 доставила дефектный PR #408.

    `content_anchor` обеих записей РАВЕН текущему — это боевой вход
    живого случая: дефект был в ПОДПИСИ штампа, а `content_anchor`
    подписи не видит (§I2), значит апстрим «не менялся». На таком входе
    §I5 сработал бы первым и сделал замену недостижимой.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    content = tb._content_anchor(state.target_dir, state.bundle_dir, None)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "АНКЕР-v1",
        "content_anchor": content,
    }
    state.ops["tasks-deliver-v3"] = {
        "status": "completed",
        "revision": 3,
        "pr": _REPLACED_PR,
        "branch": _REPLACED_BRANCH,
        "base_sha": "base-sha-1",
        "head_sha": _REPLACED_HEAD,
        "anchor": "АНКЕР-v3",
        "prospective_anchor": "АНКЕР-v3",
        "content_anchor": content,
        "tasks_version": 2,
        "approval_pr": 403,
        "dag": [[f, list(u)] for f, u in tb._BUNDLE_DAG],
        "supersedes": 1,
        **rev3,
    }
    rs.save(state)
    return state


def _replace(revision=3, reason="дефектные подписи штампа (devtools#172)"):
    from governance import task_bridge as tb

    return tb.Replacement(revision, reason)


def test_replace_delivers_v4_closes_pr_and_drops_branch(tmp_path, monkeypatch):
    """Успешная замена целиком: три поля, закрытый #408, удалённая ветка.

    `supersedes: 1`, а не 3 — заменяемая ревизия НЕ доставленная
    спецификация: её PR закрывается без мержа. Две связи независимы
    (требование владельца): `supersedes` — что переиздаём, `replaces_*` —
    какое предложение снимаем со стола.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR])

    result = tb.deliver_superseded(state, ops, replace=_replace())

    assert result == tb.SupersedeResult("delivered", 77)
    saved = rs.load("r-recon").ops["tasks-deliver-v4"]
    assert saved["status"] == "completed"
    assert saved["replaces_revision"] == 3
    assert saved["replaces_pr"] == _REPLACED_PR
    assert saved["replacement_reason"] == ("дефектные подписи штампа (devtools#172)")
    assert saved["supersedes"] == 1
    assert [pr for pr, _ in ops.closed] == [_REPLACED_PR]
    # Ссылка снимается в ОБЕИХ половинах — origin и клон.
    assert ops.deleted == [_REPLACED_BRANCH]
    assert ops.deleted_local == [_REPLACED_BRANCH]
    # Ревизия 3 неприкосновенна (§I4): связь направлена вперёд.
    assert rs.load("r-recon").ops["tasks-deliver-v3"] == state.ops["tasks-deliver-v3"]


def test_replace_closes_pr_before_creating_the_new_one(tmp_path, monkeypatch):
    """Порядок владельца: намерение → закрытие #408 → доставка → ветка.

    Обратный порядок оставил бы на одну спеку два открытых PR, а удаление
    ветки раньше создания нового PR — ошибочный артефакт без ветки при
    недоведённой замене."""
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR])

    tb.deliver_superseded(state, ops, replace=_replace())

    names = [c[0] for c in ops.calls]
    assert names.index("close_pr") < names.index("create_draft_pr")
    assert names.index("create_draft_pr") < names.index("delete_remote_branch")


def test_replace_is_the_only_exit_from_the_defective_pr(tmp_path, monkeypatch):
    """Оба тупика контракта на одном входе — и выход из обоих.

    Тупик §I3 («оставить»): голый `--supersede` возвращает ТОТ ЖЕ #408 на
    каждом заходе. Тупик §I5: не дойди дело до §I3 (ветка v3 удалена,
    PR по ней не резолвится) — бесследный no-op, потому что апстрим не
    менялся: дефект был в ПОДПИСИ, а `content_anchor` подписи не видит
    (§I2). Явная замена проходит оба — на том же самом входе."""
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    assert tb.deliver_superseded(
        state, _ReplaceOps(prs=[_MERGED_PR])
    ) == tb.SupersedeResult("returned", _REPLACED_PR)

    assert tb.deliver_superseded(
        state,
        _ReplaceOps(
            prs=[_MERGED_PR],
            branch_prs={
                _REPLACED_BRANCH: None,
            },
        ),
    ) == tb.SupersedeResult("noop")

    assert (
        tb.deliver_superseded(
            state, _ReplaceOps(prs=[_MERGED_PR]), replace=_replace()
        ).kind
        == "delivered"
    )


def test_replace_refuses_when_head_diverged(tmp_path, monkeypatch):
    """head #408 разошёлся с намерением — под именем ветки чужая работа."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR], replaced_head="ЧУЖОЙ-HEAD")
    before = (rs.run_dir("r-recon") / "run.json").read_bytes()

    with pytest.raises(RuntimeError, match="interfered with from outside"):
        tb.deliver_superseded(state, ops, replace=_replace())

    assert ops.closed == []
    # Валидация стоит ДО единого эффекта: леджер не тронут.
    assert (rs.run_dir("r-recon") / "run.json").read_bytes() == before


def test_replace_refuses_on_human_review(tmp_path, monkeypatch):
    """Ревью не от ревью-контура — человек высказался, закрывать нельзя."""
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(
        prs=[_MERGED_PR],
        reviews=[{"login": "andrei-shtanakov", "state": "COMMENTED"}],
    )

    with pytest.raises(RuntimeError, match="andrei-shtanakov"):
        tb.deliver_superseded(state, ops, replace=_replace())

    assert ops.closed == []


def test_replace_refuses_on_review_from_the_review_contour_too(tmp_path, monkeypatch):
    """Ревью ai-prosto блокирует замену наравне с человеческим.

    Решение владельца 2026-09-09: review — уже созданный аудитный
    артефакт, и агентская учётка не делает его находки одноразовыми.
    Закрыть PR автоматически вместе с разбором опаснее, чем один раз
    потребовать явного закрытия от оператора. Привилегий по логину нет
    ВООБЩЕ: `REVIEW_LOGIN` отвечает на другой вопрос — чьим именем мы
    действуем (закрытие PR, удаление веток), а не чьё ревью не замечаем."""
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(
        prs=[_MERGED_PR],
        reviews=[{"login": "ai-prosto", "state": "CHANGES_REQUESTED"}],
    )

    with pytest.raises(RuntimeError, match="ai-prosto"):
        tb.deliver_superseded(state, ops, replace=_replace())

    assert ops.closed == []


def test_replace_review_block_ignores_review_login_env(tmp_path, monkeypatch):
    """`REVIEW_LOGIN` на блокировку не влияет — две роли одной учётки.

    Пока привилегия читалась из него, смена учётки ревью-контура молча
    меняла бы, чьё ревью разрешено закрыть механикой. Теперь этот вопрос
    решает только allowlist, а `REVIEW_LOGIN` остаётся про действующее
    лицо."""
    from governance import task_bridge as tb

    monkeypatch.setenv("REVIEW_LOGIN", "other-bot")
    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(
        prs=[_MERGED_PR],
        reviews=[{"login": "other-bot", "state": "APPROVED"}],
    )

    with pytest.raises(RuntimeError, match="other-bot"):
        tb.deliver_superseded(state, ops, replace=_replace())


def test_review_allowlist_is_empty_by_default(monkeypatch):
    """Пустой дефолт залочен отдельно: расширить его незаметно нельзя.

    Это единственное место, где привилегия вообще может появиться, и
    появляться она обязана только явной внешней настройкой — не
    константой в коде и не побочным эффектом другой переменной."""
    from governance import task_bridge as tb

    monkeypatch.delenv(tb._REVIEW_ALLOWLIST_ENV, raising=False)
    assert tb._review_allowlist() == frozenset()
    # Соседние переменные слоя allowlist НЕ наполняют.
    monkeypatch.setenv("REVIEW_LOGIN", "ai-prosto")
    assert tb._review_allowlist() == frozenset()
    # Пустые и пробельные элементы отбрасываются: `",, "` — тоже пусто.
    monkeypatch.setenv(tb._REVIEW_ALLOWLIST_ENV, ",,  ,")
    assert tb._review_allowlist() == frozenset()


def test_explicit_allowlist_unblocks_only_the_named_login(tmp_path, monkeypatch):
    """Явная настройка — рабочая точка, а не заглушка на будущее."""
    from governance import task_bridge as tb

    monkeypatch.setenv(tb._REVIEW_ALLOWLIST_ENV, "ai-prosto, other-bot")
    state = _replace_state(tmp_path, monkeypatch)

    assert (
        tb.deliver_superseded(
            state,
            _ReplaceOps(
                prs=[_MERGED_PR],
                reviews=[
                    {"login": "ai-prosto", "state": "APPROVED"},
                    {"login": "other-bot", "state": "COMMENTED"},
                ],
            ),
            replace=_replace(),
        ).kind
        == "delivered"
    )


def test_pending_review_is_a_draft_not_a_verdict(tmp_path, monkeypatch):
    """`PENDING` — черновик, автором ещё НЕ отправленный.

    Владелец говорит про SUBMITTED review; неотправленный черновик
    вердикта не несёт и удерживать предложение не может."""
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(
        prs=[_MERGED_PR],
        reviews=[{"login": "andrei-shtanakov", "state": "PENDING"}],
    )

    assert tb.deliver_superseded(state, ops, replace=_replace()).kind == "delivered"


def test_red_checks_and_plain_comments_do_not_block_replacement(tmp_path, monkeypatch):
    """Красный CI и обычные комментарии замену НЕ удерживают.

    Граница проведена по сущностям форджи, а не по автору: блокирующие
    сигналы спрашиваются РОВНО два — `pr_reviews` (эндпоинт
    `pulls/<n>/reviews`, только review) и `unresolved_threads`
    (`reviewThreads`, inline-треды). `statusCheckRollup` не
    спрашивается вовсе, а примитива чтения issue-комментариев в слое нет —
    структурно попасть в решение им нечем."""
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(
        prs=[_MERGED_PR],
        reviews=[],
        threads=False,
        facts_by_pr={
            _REPLACED_PR: {
                "state": "OPEN",
                "headRefOid": _REPLACED_HEAD,
                "statusCheckRollup": [{"conclusion": "FAILURE"}],
                "mergeStateStatus": "DIRTY",
            }
        },
    )

    assert tb.deliver_superseded(state, ops, replace=_replace()).kind == "delivered"
    # Сигналов вмешательства спрошено РОВНО два вида (каждый дважды:
    # валидация и повторная сверка перед закрытием — окно между ними
    # реально). Ни `statusCheckRollup`, ни комментарии в их числе нет.
    asked = {c[0] for c in ops.calls}
    assert asked & {"pr_reviews", "unresolved_threads"} == {
        "pr_reviews",
        "unresolved_threads",
    }
    # Позитивный двойник к `("pr_reviews", _REPLACED_PR) not in ops.calls`
    # соседнего теста: он утверждает ОТСУТСТВИЕ кортежа, и без пары
    # «а бывает ли такой вообще» был бы вакуумным (урок ревью PR #174 —
    # сравнение с кортежем, которого не бывает, всегда истинно).
    assert ("pr_reviews", _REPLACED_PR) in ops.calls
    # Красный `statusCheckRollup` лежал в фактах и на исход не повлиял;
    # комментариев PR слой не читает вовсе — единственный примитив с
    # ними (`comment`) пишущий, и он не звался.
    assert not any(c[0] == "comment" for c in ops.calls)


@pytest.mark.parametrize(
    "kw, match",
    [
        ({"threads": True}, "unresolved review threads"),
        ({"threads": None}, "unresolved review threads"),
        ({"reviews": None}, "the list of reviews was not obtained"),
    ],
    ids=["open-thread", "threads-unknown", "reviews-unknown"],
)
def test_replace_fails_closed_on_threads_and_unknowns(kw, match, tmp_path, monkeypatch):
    """Непогашенный тред и любое «узнать не удалось» — fail-closed.

    `None` от `unresolved_threads`/`pr_reviews` значит «сигнал не
    получен»; прочитать его как «вмешательства нет» значило бы закрывать
    чужое предложение на неизвестном состоянии."""
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR], **kw)

    with pytest.raises(RuntimeError, match=match):
        tb.deliver_superseded(state, ops, replace=_replace())

    assert ops.closed == []


def test_replace_refuses_merged_pr_unconditionally(tmp_path, monkeypatch):
    """MERGED заменять запрещено безусловно — оно уже часть base.

    Ни ревью, ни треды при этом не спрашиваются: отказ не зависит ни от
    чего, что могло бы его снять."""
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR], replaced_state="MERGED")

    with pytest.raises(RuntimeError, match="is merged"):
        tb.deliver_superseded(state, ops, replace=_replace())

    assert ops.closed == []
    assert ("pr_reviews", _REPLACED_PR) not in ops.calls


def test_replace_accepts_pr_closed_by_operator(tmp_path, monkeypatch):
    """Уже закрытый #408 — ручной выход оператора из отказа, не тупик.

    Владелец назвал его прямо: при внешнем вмешательстве оператор
    закрывает PR сам, с объяснением, и повторяет явный переход. Тогда шаг
    закрытия — no-op, а не отказ."""
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR], replaced_state="CLOSED")

    assert tb.deliver_superseded(state, ops, replace=_replace()).kind == "delivered"
    assert ops.closed == []
    assert ops.deleted == [_REPLACED_BRANCH]
    # Раньше тест утверждал только это удаление — и оно было БЕЗУСЛОВНЫМ.
    # На этом пути (`pr_state != "OPEN"`) сверка идентичности не
    # выполнялась ни разу за прогон: `_check_replacement_target` выходит
    # до неё. Значит шаг 5 обязан сверить head сам.
    assert ("remote_branch_head_fact", _REPLACED_BRANCH) in ops.calls
    assert ("rev_parse", _REPLACED_BRANCH) in ops.calls


def test_replace_refuses_v1_and_unfinished_and_missing(tmp_path, monkeypatch):
    """Что заменять НЕЛЬЗЯ: v1 в середине истории, незавершённую ревизию,
    отсутствующую.

    v1 больше не отказывается правилом «N ≥ 2» (спека 2026-09-28 §4):
    отклонённая первая доставка заменяется, но здесь после неё уже есть
    ревизии, которые её замену не ведут, — отказ «середина истории»."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver-v2"] = {"status": "started", "revision": 2}
    rs.save(state)
    ops = _ReplaceOps(prs=[_MERGED_PR])

    with pytest.raises(RuntimeError, match="revision 1 is not the last"):
        tb.deliver_superseded(state, ops, replace=_replace(revision=1))
    with pytest.raises(RuntimeError, match="--abandon-revision 2"):
        tb.deliver_superseded(state, ops, replace=_replace(revision=2))
    with pytest.raises(RuntimeError, match="is not in the ledger"):
        tb.deliver_superseded(state, ops, replace=_replace(revision=9))

    state.ops["tasks-deliver-v2"] = {
        "status": "abandoned",
        "revision": 2,
        "reason": "base moved",
    }
    rs.save(state)
    with pytest.raises(RuntimeError, match="is abandoned"):
        tb.deliver_superseded(state, ops, replace=_replace(revision=2))


def test_replace_refuses_when_close_fails(tmp_path, monkeypatch):
    """Закрытие не удалось — доставки нет: иначе второй открытый PR."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR], close_ok=False)

    with pytest.raises(RuntimeError, match="could not close"):
        tb.deliver_superseded(state, ops, replace=_replace())

    assert not any(c[0] == "create_draft_pr" for c in ops.calls)
    # Намерение уже durable (write-ahead §I4) — повтор продолжит ЕГО.
    assert rs.load("r-recon").ops["tasks-deliver-v4"]["status"] == "started"


def _abandoned_replacement(replaces_pr=_REPLACED_PR) -> dict:
    """Ревизия-замена, брошенная после закрытия #408.

    Так ловушка §I3 и достижима: цикл реконсиляции проходит МИМО
    ревизии только когда она `abandoned` (или заменена), поэтому до v3
    заход доходит именно через брошенную замену — а завершённая замена
    заслоняет её сама. Сценарий не выдуманный: окно B (PR закрыт,
    доставка не дошла) плюс сдвинувшийся base дают ровно `abandoned`.
    """
    return {
        "status": "abandoned",
        "revision": 4,
        "reason": "base сдвинулся, открытого PR нет",
        "replaces_revision": 3,
        "replaces_pr": replaces_pr,
        "replaces_branch": _REPLACED_BRANCH,
        "replaces_head_sha": _REPLACED_HEAD,
        "replacement_reason": "дефектные подписи",
    }


def test_i3_does_not_fail_closed_on_replaced_revision(tmp_path, monkeypatch):
    """§I3 после закрытия #408: forward-ссылка, а не мутация записи v3.

    Без §I10 этот заход ловил бы v3 проверкой «закрыт без мержа → ветка
    отклонена человеком» и отказывал НАВСЕГДА: замена была бы
    одноразовой — закрыв #408 своей же механикой, переиздание запирало бы
    воркстрим."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    # v1 доставила ДРУГОЕ содержание: иначе вызов кончился бы бесследным
    # no-op §I5 и о §I3 не сказал бы ничего.
    state.ops["tasks-deliver"] = {
        **state.ops["tasks-deliver"],
        "content_anchor": "СОДЕРЖАНИЕ-ДО",
    }
    state.ops["tasks-deliver-v4"] = _abandoned_replacement()
    rs.save(state)
    ops = _ReplaceOps(
        prs=[_MERGED_PR],
        replaced_state="CLOSED",
        branch_prs={_REPLACED_BRANCH: _REPLACED_PR},
    )

    assert tb.deliver_superseded(state, ops).kind == "delivered"
    saved = rs.load("r-recon").ops
    # v3 заменена ⇒ доставкой не считается: переиздаём v1.
    assert saved["tasks-deliver-v5"]["supersedes"] == 1
    # Запись v3 не тронута: связь живёт ВПЕРЁД, в записи замены.
    assert saved["tasks-deliver-v3"] == state.ops["tasks-deliver-v3"]


def test_i3_still_fails_closed_on_closed_pr_without_forward_link(tmp_path, monkeypatch):
    """Тот же закрытый PR БЕЗ forward-ссылки — по-прежнему fail-closed.

    Исключение §I10 узкое: ожидаемым закрытие объявляет только запись,
    назвавшая ЭТУ ревизию и ЭТОТ номер PR. Иначе оно снимало бы правило
    «ветка отклонена человеком» со всего контракта."""
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(
        prs=[_MERGED_PR],
        replaced_state="CLOSED",
        branch_prs={_REPLACED_BRANCH: _REPLACED_PR},
    )

    with pytest.raises(RuntimeError, match="closed without a merge"):
        tb.deliver_superseded(state, ops)


def test_i3_forward_link_requires_matching_pr_number(tmp_path, monkeypatch):
    """Forward-ссылка сверяет ПАРУ (ревизия, номер PR), не одну ревизию.

    Под именем ветки заменённой ревизии мог позже завестись ДРУГОЙ PR —
    его закрытие ожидаемым не объявлял никто."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver-v4"] = _abandoned_replacement(replaces_pr=999)
    rs.save(state)
    ops = _ReplaceOps(
        prs=[_MERGED_PR],
        replaced_state="CLOSED",
        branch_prs={_REPLACED_BRANCH: _REPLACED_PR},
    )

    with pytest.raises(RuntimeError, match="closed without a merge"):
        tb.deliver_superseded(state, ops)


def test_supersedes_skips_replaced_revision_on_later_reissue(tmp_path, monkeypatch):
    """Заменённая ревизия не считается доставкой и в СЛЕДУЮЩИХ заходах.

    Иначе `supersedes`/§I5/§I8 сверялись бы с содержанием, которого в base
    нет: её PR закрыт без мержа."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver-v4"] = {
        "status": "completed",
        "revision": 4,
        "pr": 77,
        "replaces_revision": 3,
        "replaces_pr": _REPLACED_PR,
    }
    rs.save(state)

    assert tb._last_delivery(rs.load("r-recon")) == (
        4,
        rs.load("r-recon").ops["tasks-deliver-v4"],
    )
    del state.ops["tasks-deliver-v4"]
    state.ops["tasks-deliver-v4"] = {
        "status": "abandoned",
        "revision": 4,
        "reason": "р",
        "replaces_revision": 3,
        "replaces_pr": _REPLACED_PR,
    }
    rs.save(state)
    # v4 брошена, v3 заменена — предыдущая доставка это v1, а не v3.
    assert tb._last_delivery(rs.load("r-recon"))[0] == 1


def test_forward_link_is_status_agnostic(tmp_path, monkeypatch):
    """Для снятия ловушки достаточно САМОЙ ссылки — статус отзыва неважен.

    Записанное намерение объясняет закрытие независимо от того, дошла ли
    отзывающая ревизия до конца. Смотри проверка только на `completed`,
    окно «отзыв ещё `started`» осталось бы дырой — а это ровно то окно,
    где PR уже закрыт, а новая ревизия ещё не доставлена."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    for status in ("started", "completed", "abandoned"):
        state.ops["tasks-deliver-v4"] = {
            **_abandoned_replacement(),
            "status": status,
        }
        rs.save(state)
        loaded = rs.load("r-recon")
        assert tb._replaced_by(loaded, 3, _REPLACED_PR) == 4
        # Отозванная ревизия не считается доставкой ни при каком статусе
        # отзыва: её байтов в base нет.
        assert tb._last_delivery(loaded)[0] != 3
        assert (
            tb._reconcile_revision(
                3,
                loaded.ops["tasks-deliver-v3"],
                "base-sha-1",
                _REPLACED_PR,
                {"state": "CLOSED"},
                replaced=True,
            )
            == "replaced"
        )


def test_replacement_may_repeat_version_and_content_of_the_revoked(
    tmp_path, monkeypatch
):
    """Ни версия, ни содержание отличаться от отозванного НЕ обязаны.

    §I6 считает версию от base, а отозванных байтов в base нет: в него
    попадёт ровно одно из двух предложений, и монотонность не нарушится.
    §I5 при замене неприменим, поэтому равный `content_anchor` доставку
    не останавливает — причина замены может лежать вовсе вне байтов
    (дефект инструмента, ложная подпись), и называет её оператор."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    revoked = dict(state.ops["tasks-deliver-v3"])
    ops = _ReplaceOps(prs=[_MERGED_PR])

    assert tb.deliver_superseded(state, ops, replace=_replace()).kind == "delivered"

    saved = rs.load("r-recon").ops["tasks-deliver-v4"]
    assert saved["tasks_version"] == revoked["tasks_version"] == 2
    assert saved["content_anchor"] == revoked["content_anchor"]


# --- Крэш-окна замены: повтор продолжает ТУ ЖЕ ревизию --------------------


def _v4_intent(state, **kw) -> dict:
    """Намерение ревизии 4 в статусе `started` — общий вход трёх окон.

    `prospective_anchor` считается ПО-НАСТОЯЩЕМУ (подписью correction-PR
    403, теми же узлами): гвард §I2 сверяет фактический штамп повтора
    именно с ним, и синтетическая строка отказывала бы раньше предмета
    теста.
    """
    from governance import task_bridge as tb

    _by, _at = _pr_signature(403)
    return {
        "status": "started",
        "revision": 4,
        "branch": "spec/WS-alpha-7-tasks-v4",
        "base_sha": "base-sha-1",
        "head_sha": None,
        "tasks_blob": None,
        "prospective_anchor": tb._prospective_anchor(
            state.target_dir, state.bundle_dir, None
        ),
        "content_anchor": tb._content_anchor(state.target_dir, state.bundle_dir, None),
        "tasks_version": 2,
        "dag": [[f, list(u)] for f, u in tb._BUNDLE_DAG],
        "dag_source": "derived_from_spec",
        "supersedes": 1,
        "expected_generated_at": "2026-09-09T10:00:00+00:00",
        "replaces_revision": 3,
        "replaces_pr": _REPLACED_PR,
        "replaces_branch": _REPLACED_BRANCH,
        "replaces_head_sha": _REPLACED_HEAD,
        "replacement_reason": "дефектные подписи",
        **kw,
    }


def _window_state(tmp_path, monkeypatch, **intent):
    from governance import run_state as rs

    state = _replace_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver-v4"] = _v4_intent(state, **intent)
    rs.save(state)
    return state


def test_window_a_intent_written_pr_still_open(tmp_path, monkeypatch):
    """Окно A: намерение v4 durable, #408 ещё открыт.

    Повтор обязан довести ШАГ ЗАКРЫТИЯ из намерения — он читается из
    леджера, а не из аргументов, поэтому доводит его и голый
    `--supersede`."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _window_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR])

    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("delivered", 77)
    assert [pr for pr, _ in ops.closed] == [_REPLACED_PR]
    assert ops.deleted == [_REPLACED_BRANCH]
    saved = rs.load("r-recon").ops
    assert saved["tasks-deliver-v4"]["status"] == "completed"
    assert "tasks-deliver-v5" not in saved


def test_window_b_pr_closed_no_pr_anywhere(tmp_path, monkeypatch):
    """Окно B: #408 закрыт, PR v4 ещё нет — открытых PR в воркстриме НОЛЬ.

    Реконсиляция обязана узнать это состояние и продолжить ТУ ЖЕ v4:
    заменённая ревизия из разбора выбывает по forward-ссылке, а не
    отказывает fail-closed'ом."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _window_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR], replaced_state="CLOSED")

    assert tb.deliver_superseded(state, ops).kind == "delivered"
    assert ops.closed == []  # шаг состоялся раньше — no-op
    assert ops.deleted == [_REPLACED_BRANCH]
    saved = rs.load("r-recon").ops
    assert saved["tasks-deliver-v4"]["pr"] == 77
    assert "tasks-deliver-v5" not in saved


def test_window_c_pr_created_branch_alive(tmp_path, monkeypatch):
    """Окно C: PR v4 создан, ветка v3 жива — повтор доводит только хвост.

    Доставка не переигрывается (PR уже есть), но шаг удаления ветки
    обязан довестись: иначе он не довёлся бы никогда — этот исход
    терминален для вызова."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _window_state(tmp_path, monkeypatch, head_sha="commit-sha-1")
    ops = _ReplaceOps(
        prs=[_MERGED_PR],
        replaced_state="CLOSED",
        branch_prs={"spec/WS-alpha-7-tasks-v4": 77},
        facts_by_pr={77: {"state": "OPEN", "headRefOid": "commit-sha-1"}},
    )

    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("returned", 77)
    assert ops.deleted == [_REPLACED_BRANCH]
    # ГЛАВНОЕ утверждение окна C: доставка не переигрывается. Сравнение с
    # кортежем было вакуумным — `deliver` передаёт label "", четвёртого
    # элемента "spec" не бывает ни при каком поведении, и `not in` был
    # истинным всегда.
    assert not any(c[0] == "create_draft_pr" for c in ops.calls)
    saved = rs.load("r-recon").ops
    assert saved["tasks-deliver-v4"]["status"] == "completed"
    assert "tasks-deliver-v5" not in saved


def test_window_c_completed_revision_still_drops_branch(tmp_path, monkeypatch):
    """То же окно, но ревизия уже `completed`: хвост доводится и тогда.

    Падение между `_complete_revision` и удалением ветки оставляет
    исход §I3 «completed | OPEN → вернуть существующий PR» — и хвост
    замены обязан доводиться на НЁМ тоже."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _window_state(
        tmp_path,
        monkeypatch,
        status="completed",
        pr=77,
        head_sha="commit-sha-1",
    )
    ops = _ReplaceOps(
        prs=[_MERGED_PR],
        replaced_state="CLOSED",
        branch_prs={"spec/WS-alpha-7-tasks-v4": 77},
        facts_by_pr={77: {"state": "OPEN", "headRefOid": "commit-sha-1"}},
    )

    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("returned", 77)
    assert ops.deleted == [_REPLACED_BRANCH]
    assert "tasks-deliver-v5" not in rs.load("r-recon").ops


def test_replace_refuses_when_a_later_revision_is_not_this_replacement(
    tmp_path, monkeypatch
):
    """Просят заменить 3, а поверх неё лежит ревизия, замену не ведущая.

    Замена середины истории породила бы ДВЕ конкурирующие цепочки
    forward-ссылок, и §I3 перестал бы однозначно отвечать, чьё закрытие
    ожидаемо. Повтор той же замены при этом проходит: ревизии, ведущие
    ЭТУ замену, исключением и являются."""
    from governance import task_bridge as tb

    state = _window_state(tmp_path, monkeypatch, replaces_revision=None)
    ops = _ReplaceOps(prs=[_MERGED_PR])

    with pytest.raises(RuntimeError, match="is not the last in the ledger"):
        tb.deliver_superseded(state, ops, replace=_replace())


def test_repeat_with_the_flag_continues_the_same_revision(tmp_path, monkeypatch):
    """Повтор с тем же флагом продолжает ревизию замены, а не заводит v5.

    Гвард «замена только последней ревизии» не смеет ловить собственный
    повтор: ревизии, ведущие ЭТУ замену, из него исключены."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _window_state(tmp_path, monkeypatch)

    assert tb.deliver_superseded(
        state, _ReplaceOps(prs=[_MERGED_PR]), replace=_replace()
    ) == tb.SupersedeResult("delivered", 77)
    saved = rs.load("r-recon").ops
    assert saved["tasks-deliver-v4"]["status"] == "completed"
    assert "tasks-deliver-v5" not in saved


def test_replace_close_revalidates_between_windows(tmp_path, monkeypatch):
    """Между намерением и закрытием человек успевает вмешаться.

    Шаг закрытия сверяет идентичность и ревью САМ, а не полагается на
    валидацию первого захода: между ними стоят сетевые шаги §I7/§I8, и
    окно реально."""
    from governance import task_bridge as tb

    state = _window_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(
        prs=[_MERGED_PR],
        reviews=[{"login": "andrei-shtanakov", "state": "APPROVED"}],
    )

    with pytest.raises(RuntimeError, match="andrei-shtanakov"):
        tb.deliver_superseded(state, ops)

    assert ops.closed == []


def test_abandoned_replacement_hands_its_obligation_to_the_next_revision(
    tmp_path, monkeypatch
):
    """Брошенная ревизия-замена передаёт обязательство следующей.

    Замена не выполнена: PR отозван (или ещё ждёт отзыва), ветка v3 жива.
    Потеряй следующая ревизия `replaces_*` — forward-ссылка осталась бы
    только в брошенной записи, а хвост замены не довёлся бы никогда:
    ловушка §I3 вернулась бы вместе с живой веткой отозванных байтов."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {
        **state.ops["tasks-deliver"],
        "content_anchor": "СОДЕРЖАНИЕ-ДО",
    }
    state.ops["tasks-deliver-v4"] = _abandoned_replacement()
    rs.save(state)
    ops = _ReplaceOps(prs=[_MERGED_PR], replaced_state="CLOSED")

    assert tb.deliver_superseded(state, ops).kind == "delivered"

    saved = rs.load("r-recon").ops["tasks-deliver-v5"]
    assert saved["replaces_revision"] == 3
    assert saved["replaces_pr"] == _REPLACED_PR
    assert saved["replacement_reason"] == "дефектные подписи"
    assert ops.deleted == [_REPLACED_BRANCH]


def test_obligation_survives_abandon_inside_the_same_call(tmp_path, monkeypatch):
    """Ревизия-замена брошена ПРЯМО В ЭТОМ вызове — обязательство живо.

    Соседний тест про перенос пред-засевает `abandoned` и потому этот
    путь не исполняет ни разу. А цикл реконсиляции сам переводит
    ревизию-замену в `abandoned` (`abandon_and_next` на сдвинувшемся
    base), и до цикла её статус ещё `started`. Посчитай перенос раньше
    цикла — новая ревизия ушла бы без `replaces_*`, закрывать было бы
    нечего, и отозванный #408 остался бы ОТКРЫТЫМ вторым на ту же спеку.

    Хуже того, на живом входе (дефект в подписи, апстрим не менялся) до
    новой ревизии не дошло бы вовсе: §I5 вернул бы бесследный no-op с
    RC 0, и обязательство замены испарилось бы молча."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    # base ревизии-замены сдвинулся ⇒ цикл её бросит: `started`, PR по её
    # ветке нет, base не тот.
    state = _window_state(tmp_path, monkeypatch, base_sha="base-sha-0")
    ops = _ReplaceOps(prs=[_MERGED_PR])

    assert tb.deliver_superseded(state, ops).kind == "delivered"

    saved = rs.load("r-recon").ops
    assert saved["tasks-deliver-v4"]["status"] == "abandoned"
    assert saved["tasks-deliver-v5"]["replaces_revision"] == 3
    assert saved["tasks-deliver-v5"]["replaces_pr"] == _REPLACED_PR
    assert saved["tasks-deliver-v5"]["replacement_reason"] == ("дефектные подписи")
    # Обязательство не просто записано — оно ИСПОЛНЕНО.
    assert [pr for pr, _ in ops.closed] == [_REPLACED_PR]
    assert ops.deleted == [_REPLACED_BRANCH]


def test_revoked_revision_with_open_pr_is_never_returned(tmp_path, monkeypatch):
    """Отозванная ревизия при OPEN выбывает из разбора, а не возвращается.

    Иначе механика печатает «ревизия 3 уже доставлена — PR #408» при
    RC 0 и вручает оператору то самое незамерженное дефектное
    предложение, которое леджер объявил снятым: читая последнюю строку,
    он идёт мержить ложные подписи — ровно то, ради запрета чего переход
    и заведён."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {
        **state.ops["tasks-deliver"],
        "content_anchor": "СОДЕРЖАНИЕ-ДО",
    }
    state.ops["tasks-deliver-v4"] = _abandoned_replacement()
    rs.save(state)
    # #408 ещё ОТКРЫТ: шаг закрытия не успел выполниться до броска.
    ops = _ReplaceOps(prs=[_MERGED_PR], replaced_state="OPEN")

    result = tb.deliver_superseded(state, ops)

    assert result != tb.SupersedeResult("returned", _REPLACED_PR)
    assert result.kind == "delivered"
    # Обязательство доведено: PR закрыт этим же вызовом, ветка снята.
    assert [pr for pr, _ in ops.closed] == [_REPLACED_PR]
    assert ops.deleted == [_REPLACED_BRANCH]


def test_reconcile_replaced_covers_open_but_not_merged(tmp_path, monkeypatch):
    """Таблица §I3 при `replaced`: OPEN и CLOSED выбывают, MERGED — нет.

    MERGED значит, что отозванное предложение всё-таки вмержено, то есть
    отзыв противоречит факту. Пропустить его молча было бы хуже, чем
    разобрать обычной таблицей: дальше по ходу отказ приходит
    безусловным «вмерженное не заменяется»."""
    from governance import task_bridge as tb

    op = {
        "status": "completed",
        "branch": _REPLACED_BRANCH,
        "base_sha": "base-sha-1",
        "head_sha": _REPLACED_HEAD,
        "pr": _REPLACED_PR,
    }

    for state_name in ("OPEN", "CLOSED"):
        assert (
            tb._reconcile_revision(
                3,
                op,
                "base-sha-1",
                _REPLACED_PR,
                {"state": state_name, "headRefOid": _REPLACED_HEAD},
                replaced=True,
            )
            == "replaced"
        )
    assert (
        tb._reconcile_revision(
            3,
            op,
            "base-sha-1",
            _REPLACED_PR,
            {"state": "MERGED", "headRefOid": _REPLACED_HEAD},
            replaced=True,
        )
        == "return_pr"
    )


def test_obligation_is_discharged_when_revoked_pr_gets_merged(tmp_path, monkeypatch):
    """Перенятое обязательство + ВМЕРЖЕННЫЙ отозванный PR = разрядка.

    Сочетание, которого не строил ни один тест: MERGED и перенос были
    покрыты порознь, поэтому тупик зеленел. А тупик полный: человек
    мержит #408, пока замена не доведена; `_replacement_close` упирается
    в безусловный запрет «вмерженное не отзывается» и падает RC 1;
    `--abandon-revision` обязательство не снимает, а переносит на
    следующую ревизию — та падает так же. Каждый запуск тратит ревизию
    леджера и падает; бесследный no-op §I5 выключен непустым
    `replace_fields`. Воркстрим не переиздать больше ничем.

    Разрядка: отзыв адресован ПРЕДЛОЖЕНИЮ, а вмерженных предложений не
    бывает — байты в base. Дальше идёт обычное переиздание, и
    `supersedes` указывает на эту самую ревизию: её доставка
    состоялась."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    # v3 доставила ДРУГОЕ содержание: иначе §I5 закончил бы вызов
    # бесследным no-op и о разрядке тест не сказал бы ничего.
    state.ops["tasks-deliver-v3"] = {
        **state.ops["tasks-deliver-v3"],
        "content_anchor": "СОДЕРЖАНИЕ-v3",
    }
    state.ops["tasks-deliver-v4"] = _abandoned_replacement()
    rs.save(state)
    ops = _ReplaceOps(prs=[_MERGED_PR], replaced_state="MERGED")

    assert tb.deliver_superseded(state, ops).kind == "delivered"

    saved = rs.load("r-recon").ops["tasks-deliver-v5"]
    # Обязательство снято: полей отзыва нет, закрывать никто не пробовал.
    assert "replaces_revision" not in saved
    assert "replaces_pr" not in saved
    assert ops.closed == []
    assert ops.deleted == []
    # Вмерженная ревизия снова считается доставкой — переиздаём ЕЁ.
    assert saved["supersedes"] == 3


def test_merged_revoked_pr_mid_flight_names_the_way_out(tmp_path, monkeypatch):
    """Мерж отозванного PR в полёте — отказ ОДИН раз и с процедурой.

    Намерение ревизии уже durable, её anchor'ы и версия посчитаны на
    base без байтов отозванной доставки — продолжать её нельзя.
    Поэтому здесь fail-closed уместен, но обязан назвать выход: свернуть
    повисшую ревизию и переиздать обычным `--supersede`. Без этого
    оператор упирался бы в запрет, не понимая, чем его разомкнуть."""
    from governance import task_bridge as tb

    state = _window_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR], replaced_state="MERGED")

    with pytest.raises(RuntimeError, match="--abandon-revision 4"):
        tb.deliver_superseded(state, ops)

    assert ops.closed == []


def test_discharge_costs_nothing_without_revocations_in_the_ledger(
    tmp_path, monkeypatch
):
    """Нет отзывов в леджере — нет и сетевого запроса о них.

    Разрядка читает состояние отозванного PR, то есть ходит в сеть там,
    где раньше читался только леджер. Платить за это обычное переиздание
    (и бесследный no-op §I5) не должно."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR])

    assert tb._discharged_replacements(state, ops) == frozenset()
    assert not any(c[0] == "pr_facts" for c in ops.calls)

    # А при отзыве в леджере — ровно один запрос на отозванный PR.
    state.ops["tasks-deliver-v4"] = _abandoned_replacement()
    assert tb._discharged_replacements(state, ops) == frozenset()
    assert [c for c in ops.calls if c[0] == "pr_facts"] == [("pr_facts", _REPLACED_PR)]


@pytest.mark.parametrize(
    "kw, where, deleted, deleted_local",
    [
        (
            {"remote_delete_ok": False},
            "origin",
            [],
            [_REPLACED_BRANCH],
        ),
        (
            {"local_delete_ok": False},
            "local",
            [_REPLACED_BRANCH],
            [],
        ),
    ],
    ids=["origin-delete-failed", "local-delete-failed"],
)
def test_branch_delete_failure_is_visible_but_does_not_undo_delivery(
    kw, where, deleted, deleted_local, tmp_path, monkeypatch, capsys
):
    """Неподтверждённое удаление видно, но состоявшаяся доставка успешна.

    После `delete_*_branch -> False` повторный lookup подтверждает, что
    ссылка осталась на прежнем SHA. Поэтому сообщение называет половину и
    ручную процедуру; исключение или ненулевой RC сказали бы неправду об уже
    созданном PR новой ревизии.
    """
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR], **kw)

    assert tb.deliver_superseded(state, ops, replace=_replace()) == tb.SupersedeResult(
        "delivered", 77
    )

    assert ops.deleted == deleted
    assert ops.deleted_local == deleted_local
    out = capsys.readouterr().out
    assert f"branch {_REPLACED_BRANCH} ({where}) was not deleted" in out
    assert "revision v3 (PR #408)" in out
    assert "the delete operation refused" in out
    assert f"the ref is still at {_REPLACED_HEAD[:7]}" in out
    assert "delete it manually" in out


@pytest.mark.parametrize(
    "kw, lookup_name, removed_where",
    [
        (
            {"remote_delete_ok": False},
            "remote_branch_head_fact",
            "local",
        ),
        (
            {"local_delete_ok": False},
            "local_branch_head_fact",
            "origin",
        ),
    ],
    ids=["origin-disappeared", "local-disappeared"],
)
def test_branch_disappearing_during_delete_is_a_completed_cleanup(
    kw, lookup_name, removed_where, tmp_path, monkeypatch, capsys
):
    """False от удаления не тревожит, если повторный lookup видит отсутствие.

    Это реальное окно гонки: обе половины раньше резолвились заранее, а между
    сверкой и удалением ссылку мог снять оператор. По §I10 отсутствие — уже
    выполненный шаг, поэтому ручная процедура здесь была бы ложной тревогой.
    """
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR], **kw)
    answers = iter(
        [
            Fact(Outcome.FOUND, _REPLACED_HEAD, "ветка найдена"),
            Fact(Outcome.ABSENT, None, "ветка исчезла"),
        ]
    )
    setattr(ops, lookup_name, lambda first, second: next(answers))

    assert tb.deliver_superseded(state, ops, replace=_replace()) == tb.SupersedeResult(
        "delivered", 77
    )

    out = capsys.readouterr().out
    assert _REPLACED_BRANCH in out
    assert f"is deleted ({removed_where})" in out
    assert "is deleted (origin, local)" not in out
    assert "was not deleted" not in out
    assert "is kept after a failed deletion" not in out


@pytest.mark.parametrize(
    "kw, lookup_name, where",
    [
        ({"remote_delete_ok": False}, "remote_branch_head_fact", "origin"),
        ({"local_delete_ok": False}, "local_branch_head_fact", "local"),
    ],
    ids=["origin-replaced", "local-replaced"],
)
def test_branch_replaced_during_failed_delete_is_not_touched(
    kw, lookup_name, where, tmp_path, monkeypatch, capsys
):
    """Новый SHA после отказа удаления — чужая работа, а не cleanup target."""
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR], **kw)
    answers = iter(
        [
            Fact(Outcome.FOUND, _REPLACED_HEAD, "ветка найдена"),
            Fact(Outcome.FOUND, "ЧУЖОЙ-SHA", "ветка переиспользована"),
        ]
    )
    setattr(ops, lookup_name, lambda first, second: next(answers))

    assert tb.deliver_superseded(state, ops, replace=_replace()) == tb.SupersedeResult(
        "delivered", 77
    )

    out = capsys.readouterr().out
    assert f"({where}) is kept after a failed deletion" in out
    assert "it is now at ЧУЖОЙ-" in out
    assert "someone else's work is under the same name" in out
    assert "delete it manually" not in out


@pytest.mark.parametrize(
    "kw, lookup_name, where",
    [
        ({"remote_delete_ok": False}, "remote_branch_head_fact", "origin"),
        ({"local_delete_ok": False}, "local_branch_head_fact", "local"),
    ],
    ids=["origin-unavailable", "local-unavailable"],
)
def test_branch_state_unavailable_after_failed_delete_is_not_success(
    kw, lookup_name, where, tmp_path, monkeypatch, capsys
):
    """Unknown после False не превращается в ложное «ветка удалена»."""
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR], **kw)
    answers = iter(
        [
            Fact(Outcome.FOUND, _REPLACED_HEAD, "ветка найдена"),
            unavailable("состояние недоступно"),
        ]
    )
    setattr(ops, lookup_name, lambda first, second: next(answers))

    assert tb.deliver_superseded(state, ops, replace=_replace()) == tb.SupersedeResult(
        "delivered", 77
    )

    out = capsys.readouterr().out
    assert f"branch {_REPLACED_BRANCH} ({where}) was not deleted" in out
    assert "the deletion is not confirmed" in out
    assert "the state of the ref after the operation could not be established" in out
    assert f"is deleted ({where})" not in out


@pytest.mark.parametrize(
    "lookup_name, delete_call, where",
    [
        ("remote_branch_head_fact", "delete_remote_branch", "origin"),
        ("local_branch_head_fact", "delete_local_branch", "local"),
    ],
    ids=["origin-unavailable", "local-unavailable"],
)
def test_branch_state_unavailable_before_delete_skips_the_effect(
    lookup_name, delete_call, where, tmp_path, monkeypatch, capsys
):
    """Unknown до удаления не разрешает необратимый эффект по имени ветки."""
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR])
    setattr(
        ops,
        lookup_name,
        lambda first, second: unavailable("состояние недоступно"),
    )

    assert tb.deliver_superseded(state, ops, replace=_replace()) == tb.SupersedeResult(
        "delivered", 77
    )

    assert not any(call[0] == delete_call for call in ops.calls)
    out = capsys.readouterr().out
    assert f"branch {_REPLACED_BRANCH} ({where}) was not checked" in out
    assert "the state of the ref could not be established" in out
    assert "the deletion was not performed" in out


@pytest.mark.parametrize(
    "kw, deleted, deleted_local",
    [
        ({"remote_head": "ЧУЖОЙ-SHA"}, [], [_REPLACED_BRANCH]),
        ({"local_head": "ЧУЖОЙ-SHA"}, [_REPLACED_BRANCH], []),
        ({"remote_head": "ЧУЖОЙ", "local_head": "ЧУЖОЙ"}, [], []),
        ({"remote_head": None, "local_head": None}, [], []),
    ],
    ids=["origin-diverged", "clone-diverged", "both-diverged", "absent"],
)
def test_branch_is_dropped_only_where_head_matches_the_revoked_revision(
    kw, deleted, deleted_local, tmp_path, monkeypatch
):
    """Шаг 5 сносит ссылку ТОЛЬКО там, где head совпал с отозванным.

    Удаление необратимо, идёт `git branch -D` (force) и в СОСЕДНЕМ репо:
    под тем же именем могли оказаться дописанные после закрытия PR байты
    либо одноимённая ветка оператора в его клоне — они стали бы
    недостижимы. Половины судятся порознь: расхождение в одной не
    отменяет удаления в другой. Отсутствие ссылки — выполненный шаг, а не
    сбой.

    Расхождение — НЕ отказ: доставка к этому моменту состоялась, и RC 1
    сказал бы о ней неправду."""
    from governance import task_bridge as tb

    state = _replace_state(tmp_path, monkeypatch)
    ops = _ReplaceOps(prs=[_MERGED_PR], **kw)

    assert tb.deliver_superseded(state, ops, replace=_replace()).kind == "delivered"

    assert ops.deleted == deleted
    assert ops.deleted_local == deleted_local


def test_branch_is_kept_when_intent_carries_no_head_of_the_revoked(
    tmp_path, monkeypatch, capsys
):
    """Нет `replaces_head_sha` — сверять нечем, значит не удаляем.

    Запись старого образца (либо перенятое обязательство без поля) не
    даёт ответить, та ли это ветка. Молчаливое удаление «на всякий
    случай» здесь стоит дороже оставленной ветки.

    Утверждается ИМЕННО диагностика, а не только «не удалили»: сравнение
    `actual != head` при пустом `head` и так не совпало бы, поэтому
    ветка уцелела бы и без гварда — его продукт в том, что оператору
    названа настоящая причина, а не выдуманное расхождение SHA."""
    from governance import task_bridge as tb

    state = _window_state(
        tmp_path,
        monkeypatch,
        replaces_head_sha=None,
    )
    ops = _ReplaceOps(prs=[_MERGED_PR], replaced_state="CLOSED")

    assert tb.deliver_superseded(state, ops).kind == "delivered"

    assert ops.deleted == []
    assert ops.deleted_local == []
    assert "has no replaces_head_sha" in capsys.readouterr().out


# --- CLI replace-перехода -------------------------------------------------


def test_cli_replace_requires_reason_and_supersede(capsys):
    """Причина обязательна, а сам флаг осмыслен только с --supersede.

    Причина уходит и в леджер (`replacement_reason`), и в комментарий
    закрываемого PR — это единственное место, где потом читается, почему
    предложение отозвали."""
    from governance import task_bridge as tb

    with pytest.raises(SystemExit) as exc:
        tb.main(["--run-id", "r", "--supersede", "--replace-revision", "3"])
    assert exc.value.code == 2
    assert "--reason" in capsys.readouterr().err

    with pytest.raises(SystemExit):
        tb.main(["--run-id", "r", "--replace-revision", "3", "--reason", "р"])
    assert "--replace-revision" in capsys.readouterr().err


@pytest.mark.parametrize(
    "argv, needle",
    [
        (
            ["--replace-revision", "3", "--abandon-revision", "2", "--reason", "р"],
            "--replace-revision and --abandon-revision",
        ),
        (["--supersede", "--reason", "р"], "--reason makes sense only"),
    ],
    ids=["with-abandon", "reason-without-transition"],
)
def test_cli_replace_flag_combinations_refuse(argv, needle, capsys):
    """Взаимоисключения — `parser.error`, а не молчаливая победа флага.

    Общий `--reason` на два перехода однозначен ИМЕННО этим гвардом:
    сосуществовать переходы не могут, толковать нечего. Убери его — и
    одна строка легла бы то в `reason`, то в `replacement_reason` по
    порядку проверок диспетчера."""
    from governance import task_bridge as tb

    with pytest.raises(SystemExit) as exc:
        tb.main(["--run-id", "r", *argv])
    assert exc.value.code == 2
    assert needle in capsys.readouterr().err


def test_cli_shared_reason_lands_in_the_field_of_its_transition(
    tmp_path, monkeypatch, capsys
):
    """Один флаг — два перехода, но поля леджера разные и не путаются."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = _recon_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver-v2"] = {"status": "started", "revision": 2}
    rs.save(state)
    monkeypatch.setattr(tb, "RealOps", lambda: object())

    assert (
        tb.main(
            [
                "--run-id",
                "r-recon",
                "--abandon-revision",
                "2",
                "--reason",
                "причина абандона",
            ]
        )
        == 0
    )
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["reason"] == "причина абандона"
    assert "replacement_reason" not in saved


def test_cli_replace_reaches_implementation(tmp_path, monkeypatch, capsys):
    """Флаги замены доходят до реализации НЕДЕФОЛТНЫМИ значениями.

    Обрыв в диспетчере читался бы как обычное переиздание — с бесследным
    no-op §I5 на живом входе, то есть молчаливым «ничего не делаю»."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    _recon_state(tmp_path, monkeypatch)
    called = {}

    def _fake(s, o, legacy_bundle=None, approval_pr=None, replace=None):
        called["replace"] = replace
        return tb.SupersedeResult("delivered", 77)

    monkeypatch.setattr(tb, "deliver_superseded", _fake)
    monkeypatch.setattr(tb, "RealOps", lambda: object())
    assert (
        tb.main(
            [
                "--run-id",
                "r-recon",
                "--supersede",
                "--replace-revision",
                "3",
                "--reason",
                "дефект подписи",
            ]
        )
        == 0
    )
    assert called["replace"] == tb.Replacement(3, "дефект подписи")


# --- Перенос состояния исполнения при переиздании (spec-runner#409) --------
#
# Рендер детерминирован по бандлу: без переноса переиздание воркстрима, где
# часть задач уже выполнена, возвращает `✅ DONE` в `TODO`, а `- [x]` — в
# `- [ ]`. Артефакт становится непригоден: state DB помнит успешные задачи,
# файл больше нет, следующий прогон встаёт на `state_spec_mismatch`.
#
# Тексты «доставленных» спек ниже строятся НЕ руками, а тем же
# `render_tasks_dt`, что и настоящая доставка, плюс те же мутации, что
# делает spec-runner (`update_task_status` вставляет эмодзи, `- [ ]` → `- [x]`).


def _sc(beh_id: str, title: str, target: str = "tests/test_x.py"):
    from governance.task_bridge import Scenario

    return Scenario(
        beh_id=beh_id,
        title=title,
        traces=("FR-01",),
        checked_kind="integration",
        checked_target=target,
    )


def _dt(dt_id: str, title: str, scenarios: tuple[str, ...], depends=()):
    from governance.decomposition_guard import DtTask

    return DtTask(
        dt_id=dt_id,
        title=title,
        type="implement",
        owner="dev",
        scenarios=scenarios,
        depends_on=tuple(depends),
        delivered_by=(),
        parallel_group="solo",
    )


def _render(dt_tasks, scenarios, version: int = 1) -> str:
    from governance import task_bridge as tb

    return tb.render_tasks_dt(
        ws_id="WS-alpha-7",
        subject="s",
        bundle_path="workstreams/WS-alpha-7/spec/30-decomposition.md",
        scenarios=scenarios,
        dt_tasks=dt_tasks,
        generated_at="2026-09-02T06:07:39+03:00",
        anchor_blob="a" * 40,
        version=version,
    )


def _executed(text: str, task_id: str) -> str:
    """Спека после успешного прогона `task_id` — мутации spec-runner.

    Ровно то, что пишет `update_task_status` (`| ✅ DONE` вместо `| TODO`,
    эмодзи ВСТАВЛЯЕТСЯ) и `mark_all_checklist_done` (`- [ ]` → `- [x]`) в
    границах одной задачи."""
    out, inside = [], False
    for line in text.split("\n"):
        if line.startswith("### TASK-"):
            inside = line.startswith(f"### {task_id}:")
            out.append(line)
        elif inside:
            done = line.replace("| TODO", "| ✅ DONE")
            out.append(done.replace("- [ ] ", "- [x] "))
        else:
            out.append(line)
    return "\n".join(out)


_CARRY_SCENARIOS = [
    _sc("BEH-01", "Просмотр списка"),
    _sc("BEH-02", "Пустое состояние"),
    _sc("BEH-03", "Ошибка сети", target="tests/test_y.py"),
]
_CARRY_DT = [
    _dt("DT-01", "Реализация", ("BEH-01", "BEH-02")),
    _dt("DT-02", "Обработка ошибок", ("BEH-03",), depends=("DT-01",)),
]


def _task_body(text: str, task_id: str) -> str:
    start = text.index(f"### {task_id}:")
    tail = text.find("### TASK-", start + 1)
    return text[start:] if tail < 0 else text[start:tail]


def test_carry_preserves_status_and_marks_of_unchanged_task() -> None:
    """Неизменённая задача переиздания несёт `✅ DONE` и свои `- [x]`."""
    from governance import task_bridge as tb

    delivered = _executed(_render(_CARRY_DT, _CARRY_SCENARIOS), "TASK-001")
    fresh = _render(_CARRY_DT, _CARRY_SCENARIOS, version=2)
    assert "| ✅ DONE" not in fresh  # рендер состояния не знает
    report = tb._carry_execution_state_with_report(fresh, delivered)
    carried = report.text

    done = _task_body(carried, "TASK-001")
    assert "P2 | ✅ DONE   Est: 0.5d" in done
    assert "- [x] реализовать BEH-01: Просмотр списка" in done
    assert "- [x] реализовать BEH-02: Пустое состояние" in done
    assert "- [ ]" not in done
    # Незапущенная задача остаётся чистой — перенос не красит всё подряд
    todo = _task_body(carried, "TASK-002")
    assert "P2 | TODO   Est: 0.5d" in todo
    assert "- [x]" not in todo
    # Кроме маркеров состояния байты рендера не тронуты
    assert carried.replace("✅ DONE", "TODO").replace("- [x]", "- [ ]") == fresh


def test_carry_skips_task_whose_body_changed() -> None:
    """Изменённая задача приходит чистой: `DONE` утверждал ТО тело.

    Меняется заголовок DT (титул задачи) — тело расходится, статус не
    переносится. Неизменённые пункты чеклиста галочки при этом сохраняют:
    правила статуса и пунктов независимы."""
    from governance import task_bridge as tb

    delivered = _executed(_render(_CARRY_DT, _CARRY_SCENARIOS), "TASK-001")
    changed = [
        _dt("DT-01", "Реализация (переписана)", ("BEH-01", "BEH-02")),
        _CARRY_DT[1],
    ]
    fresh = _render(changed, _CARRY_SCENARIOS, version=2)
    body = _task_body(tb._carry_execution_state(fresh, delivered), "TASK-001")
    assert "P2 | TODO   Est: 0.5d" in body
    assert "| ✅ DONE" not in body
    assert "- [x] реализовать BEH-01: Просмотр списка" in body


def test_carry_skips_checklist_item_whose_text_changed() -> None:
    """Переформулированный пункт начинается заново.

    Титул BEH-02 переписан ⇒ текст его пункта другой ⇒ галочки нет;
    соседний пункт той же задачи её сохраняет."""
    from governance import task_bridge as tb

    delivered = _executed(_render(_CARRY_DT, _CARRY_SCENARIOS), "TASK-001")
    scenarios = [
        _CARRY_SCENARIOS[0],
        _sc("BEH-02", "Пустое состояние (уточнено)"),
        _CARRY_SCENARIOS[2],
    ]
    fresh = _render(_CARRY_DT, scenarios, version=2)
    body = _task_body(tb._carry_execution_state(fresh, delivered), "TASK-001")
    assert "- [ ] реализовать BEH-02: Пустое состояние (уточнено)" in body
    assert "- [x] реализовать BEH-01: Просмотр списка" in body


def test_carry_leaves_new_task_clean() -> None:
    """Задача, появившаяся впервые, состояния не наследует.

    Новая задача поставлена ПЕРВОЙ — она занимает номер `TASK-001`,
    который в доставленной спеке принадлежал выполненной DT-01.
    Сопоставление по номеру объявило бы её выполненной, не начав."""
    from governance import task_bridge as tb

    delivered = _executed(_render(_CARRY_DT, _CARRY_SCENARIOS), "TASK-001")
    scenarios = [_sc("BEH-00", "Новый сценарий"), *_CARRY_SCENARIOS]
    grown = [_dt("DT-00", "Новая задача", ("BEH-00",)), *_CARRY_DT]
    body = _task_body(
        tb._carry_execution_state(_render(grown, scenarios, version=2), delivered),
        "TASK-001",
    )
    assert "#DT-00" in body
    assert "P2 | TODO   Est: 0.5d" in body
    assert "| ✅ DONE" not in body
    assert "- [x]" not in body


def test_carry_renumbering_does_not_move_status_to_a_foreign_task() -> None:
    """Сдвиг нумерации не переносит состояние на ЧУЖУЮ задачу.

    Задача вставлена в середину: бывшая TASK-002 (DT-02) стала TASK-003.
    Сопоставление по номеру отдало бы состояние выполненной DT-02 задаче
    DT-99, которая не исполнялась ни секунды. Сопоставление §I11 идёт по
    БАЙТАМ, и номер в них входит, поэтому вставленная задача чистая, а
    сдвинутая теряет статус — «принятый остаток» §I11."""
    from governance import task_bridge as tb

    delivered = _executed(_render(_CARRY_DT, _CARRY_SCENARIOS), "TASK-002")
    scenarios = [
        _CARRY_SCENARIOS[0],
        _CARRY_SCENARIOS[1],
        _sc("BEH-99", "Вставленная в середину"),
        _CARRY_SCENARIOS[2],
    ]
    shifted = [
        _CARRY_DT[0],
        _dt("DT-99", "Вставленная", ("BEH-99",), depends=("DT-01",)),
        _dt("DT-02", "Обработка ошибок", ("BEH-03",), depends=("DT-99",)),
    ]
    fresh = _render(shifted, scenarios, version=2)
    carried = tb._carry_execution_state(fresh, delivered)

    inserted = _task_body(carried, "TASK-002")
    assert "#DT-99" in inserted  # именно вставленная задача
    assert "| ✅ DONE" not in inserted
    assert "- [x]" not in inserted
    # У DT-02 сдвинулись номер в заголовке и в `Depends on` — блок не
    # совпал, статус не переносится. Пункт с ПРЕЖНИМ текстом галочку всё
    # же сохраняет: §I11 сверяет пункты отдельно от объемлющей задачи и
    # по всей спеке, так что переезд пункта в другой блок ему не помеха.
    moved = _task_body(carried, "TASK-003")
    assert "#DT-02" in moved
    assert "| ✅ DONE" not in moved
    assert "- [x] реализовать BEH-03: Ошибка сети" in moved


def test_carry_from_spec_without_tasks_changes_nothing() -> None:
    """Доставленной спеки нет / она без задач — переносить нечего."""
    from governance import task_bridge as tb

    fresh = _render(_CARRY_DT, _CARRY_SCENARIOS, version=2)
    assert tb._carry_execution_state(fresh, "---\nx: 1\n---\n\nbody\n") == fresh


def test_carry_ignores_duplicate_block_in_delivered_spec() -> None:
    """Повторившийся блок — неоднозначность ⇒ задача приходит чистой.

    §I11 объявляет единственность кандидата УСЛОВИЕМ переноса, а не
    свойством сегодняшних данных: сегодня номера задач различны, значит
    двух одинаковых блоков не бывает, — но опираться на это контракт не
    вправе, и код обязан отвечать чистым результатом, а не догадкой."""
    from governance import task_bridge as tb

    delivered = _executed(_render(_CARRY_DT, _CARRY_SCENARIOS), "TASK-001")
    # Копия ВСТАВЛЯЕТСЯ на место оригинала, а не дописывается в хвост:
    # у хвостового блока другие завершающие строки, и байты разошлись бы
    block = _task_body(delivered, "TASK-001")
    doubled = delivered.replace(block, block + block, 1)
    fresh = _render(_CARRY_DT, _CARRY_SCENARIOS, version=2)
    body = _task_body(tb._carry_execution_state(fresh, doubled), "TASK-001")
    assert "| ✅ DONE" not in body
    assert "- [x]" not in body


def test_carry_normalizes_meta_line_instead_of_dropping_it() -> None:
    """Сверка блока видит приоритет и оценку, а не только статус (§I11).

    Мета-строка НОРМАЛИЗУЕТСЯ, а не вырезается: выбросить её целиком
    значило бы ослепить сравнение к смене `P2`/`Est`, живущих в той же
    строке, — задача с переставленным приоритетом сохраняла бы `DONE`."""
    from governance import task_bridge as tb

    delivered = _executed(_render(_CARRY_DT, _CARRY_SCENARIOS), "TASK-001").replace(
        "P2 | ✅ DONE   Est: 0.5d", "P0 | ✅ DONE   Est: 3d"
    )
    fresh = _render(_CARRY_DT, _CARRY_SCENARIOS, version=2)
    body = _task_body(tb._carry_execution_state(fresh, delivered), "TASK-001")
    assert "| ✅ DONE" not in body
    # Пункты чеклиста живут по своему правилу и приоритетом не задеты
    assert "- [x] реализовать BEH-01: Просмотр списка" in body


def _twin_item(text: str) -> str:
    """Пункт BEH-03 переименован в пункт BEH-01 — дубль текста в спеке."""
    return text.replace(
        "реализовать BEH-03: Ошибка сети",
        "реализовать BEH-01: Просмотр списка",
    )


_DUP_ITEM = "- [x] реализовать BEH-01: Просмотр списка"


def test_carry_skips_checklist_text_repeated_in_delivered_spec() -> None:
    """Текст пункта, встречающийся в базовой спеке дважды, не переносит.

    Единственность текста — УСЛОВИЕ переноса на уровне пункта: гарантии
    различия, какую номера задач дают блокам, у чеклистов нет. Дубль
    заведён ОДИНАКОВО в обеих спеках, поэтому блоки совпадают и статусы
    переносятся своим правилом — предмет теста ровно в пунктах."""
    from governance import task_bridge as tb

    delivered = _twin_item(
        _executed(
            _executed(_render(_CARRY_DT, _CARRY_SCENARIOS), "TASK-001"), "TASK-002"
        )
    )
    fresh = _twin_item(_render(_CARRY_DT, _CARRY_SCENARIOS, version=2))
    report = tb._carry_execution_state_with_report(fresh, delivered)
    carried = report.text
    assert _DUP_ITEM not in carried
    assert carried.count("| ✅ DONE") == 2
    # Однозначные пункты тех же задач галочки сохраняют
    assert "- [x] реализовать BEH-02: Пустое состояние" in carried
    assert carried.count("- [x] проверка группы") == 2
    assert report.matched_tasks == report.total_tasks == 2
    assert report.carried_checked_items < report.total_checked_items


def test_carry_skips_checklist_text_repeated_in_fresh_render() -> None:
    """Единственность требуется И В НОВОМ рендере, не только в базовой спеке.

    Дубль заведён только в новом рендере: в базовой спеке текст один и
    отмечен, но перенести его некуда однозначно — обе копии претендуют."""
    from governance import task_bridge as tb

    delivered = _executed(
        _executed(_render(_CARRY_DT, _CARRY_SCENARIOS), "TASK-001"), "TASK-002"
    )
    fresh = _twin_item(_render(_CARRY_DT, _CARRY_SCENARIOS, version=2))
    carried = tb._carry_execution_state(fresh, delivered)
    assert _DUP_ITEM not in carried
    # TASK-001 переименование не задело — её блок совпал, статус перенесён;
    # TASK-002 изменена, поэтому чистая
    assert _task_body(carried, "TASK-001").count("| ✅ DONE") == 1
    assert "| ✅ DONE" not in _task_body(carried, "TASK-002")


def test_carry_report_ignores_checked_lines_outside_task_blocks() -> None:
    """Секция design-resolutions не входит в execution-state §I11."""
    from governance import task_bridge as tb

    fresh = _render(_CARRY_DT, _CARRY_SCENARIOS, version=2)
    delivered = _executed(_render(_CARRY_DT, _CARRY_SCENARIOS), "TASK-001")
    outside = "- [x] решение из design, не execution-checklist\n"
    report = tb._carry_execution_state_with_report(outside + fresh, outside + delivered)

    assert report.carried_checked_items == report.total_checked_items == 3


# --- Перенос состояния: сквозные пути доставки -----------------------------


def _delivered_v1(state, executed: str = "TASK-001") -> str:
    """Спека v1 фикстуры, отрендеренная тем же кодом и «исполненная».

    Именно она лежит в base на момент переиздания — тела задач те же, что
    даст свежий рендер (`generated_at`/`version` живут во frontmatter)."""
    from governance import decomposition_guard as dg
    from governance import task_bridge as tb

    base = Path(state.target_dir) / state.bundle_dir
    dt_tasks, _ = dg.parse_dt_tasks(
        (base / "30-decomposition.md").read_text(encoding="utf-8")
    )
    return _executed(
        tb.render_tasks_dt(
            ws_id=state.ws_id,
            subject=state.subject,
            bundle_path=f"{state.bundle_dir}/30-decomposition.md",
            scenarios=tb.parse_behaviour(
                (base / "15-behaviour-spec.md").read_text(encoding="utf-8")
            ),
            dt_tasks=dt_tasks,
            generated_at="2026-09-01T00:00:00+03:00",
            anchor_blob="b" * 40,
            version=1,
        ),
        executed,
    )


class _CarryOps(_SupersedeOps):
    """`_SupersedeOps`, но спека В BASE — реально доставленная и исполненная.

    Аргументы `show_file` сверяются, как у родителя: перенос обязан
    читать base по `base_sha`, а не HEAD и не рабочее дерево."""

    def __init__(self, *args, delivered: str | None = "", **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.delivered = delivered

    def show_file(self, target_dir, ref, path):
        self.calls.append(("show_file", ref, path))
        if (ref, path) != ("base-sha-1", _SPEC_REL):
            # Узлы бандла отдаются из дерева: их читает гейт §I12, и его
            # поход в base обязателен. Сверка ref'а остаётся для СПЕКИ —
            # именно она отвечает на вопрос теста.
            return _bundle_from_tree(target_dir, path)
        return self.delivered


def test_supersede_preserves_execution_state_of_unchanged_tasks(
    tmp_path, monkeypatch, capsys
):
    """Живой дефект spec-runner#409: переиздание сохраняет `DONE` и `[x]`.

    До фикса `deliver()` рендерил спеку детерминированно из бандла и о
    предыдущей доставке не знал ничего — переиздание воркстрима, где
    TASK-001 уже выполнена, возвращало её в `TODO` с пустыми чекбоксами,
    и следующий прогон вставал на `state_spec_mismatch`."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "СТАРЫЙ-ДРУГОЙ",
    }
    rs.save(state)
    ops = _CarryOps(prs=[_MERGED_PR], delivered=_delivered_v1(state))
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("delivered", 77)
    text = (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").read_text(
        encoding="utf-8"
    )
    assert "P2 | ✅ DONE   Est: 0.5d" in text
    assert "- [x] реализовать BEH-01: Просмотр списка" in text
    assert "- [x] реализовать BEH-02: Пустое состояние" in text
    assert "- [ ]" not in text
    # Переиздание всё же состоялось: version вырос, а не «файл прежний»
    assert "version: 2" in text
    # Пин ПЕРЕНЕСЁН из доставленной ревизии, новые байты узла не пинуются
    # (#467, DEC-008): фикстурный пин v1 намеренно не равен блобу узла.
    meta, _ = split_frontmatter(text)
    assert meta["upstream_hashes"] == {"decomposition": "b" * 40}
    # `tasks_blob` §I3.1 посчитан по ФАКТИЧЕСКИМ байтам файла — иначе
    # возобновление не опознало бы собственный коммит
    from governance.stale_adapter import blob_sha1

    assert rs.load("r-recon").ops["tasks-deliver-v2"]["tasks_blob"] == (blob_sha1(text))
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["carry"] == {
        "matched_tasks": 1,
        "total_tasks": 1,
        "carried_checked_items": 3,
        "total_checked_items": 3,
        "lost_status": [],
    }
    assert (
        "state carried for 1 of 1 task blocks; 3 of 3 checked items"
        in capsys.readouterr().out
    )
    assert ("show_file_for_carry", "base-sha-1", _SPEC_REL) in ops.calls


def test_supersede_names_a_done_task_whose_status_was_not_carried(
    tmp_path, monkeypatch, capsys
):
    """devtools#541: блок выполненной задачи изменился, статус по §I11 не
    переносится — и это говорится громко, а не растворяется в «0 of N»:
    одобренная как есть ревизия выбрала бы задачу в run и заплатила бы за
    неё повторно. Перенос остаётся байтовым — меняется только отчёт."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "СТАРЫЙ-ДРУГОЙ",
    }
    rs.save(state)
    delivered = _delivered_v1(state).replace(
        "- [x] реализовать BEH-01", "- [x] реализовать BEH-01 (старая формулировка)"
    )
    ops = _CarryOps(prs=[_MERGED_PR], delivered=delivered)
    assert tb.deliver_superseded(state, ops).kind == "delivered"

    text = (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").read_text(
        encoding="utf-8"
    )
    assert "| ✅ DONE" not in text, "перенос по-прежнему байтовый"
    head = _task_body(delivered, "TASK-001").split("\n", 1)[0].removeprefix("### ")
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["carry"]["lost_status"] == [[head, "✅ DONE", "changed"]]
    out = capsys.readouterr().out
    assert f"{head}: was ✅ DONE" in out
    assert f"{head}: was ✅ DONE" in ops.pr_body


def test_carry_report_names_a_removed_task_separately() -> None:
    """Терм. ревью #552: задача, чей DT исчез из декомпозиции, — не
    «изменившийся блок»: восстанавливать её статус негде."""
    from governance import task_bridge as tb

    two = [*_CARRY_DT]
    delivered = _executed(_render(two, _CARRY_SCENARIOS), "TASK-002")
    fresh = _render([_CARRY_DT[0]], _CARRY_SCENARIOS[:2], version=2)
    report = tb._carry_execution_state_with_report(fresh, delivered)
    head = _task_body(delivered, "TASK-002").split("\n", 1)[0].removeprefix("### ")
    assert report.lost_status == ((head, "✅ DONE", "removed"),)
    note = tb._lost_status_note([list(x) for x in report.lost_status])
    assert "no longer in the reissue" in note and "restore" not in note


def test_carry_report_lists_no_loss_when_status_carried() -> None:
    from governance import task_bridge as tb

    delivered = _executed(_render(_CARRY_DT, _CARRY_SCENARIOS), "TASK-001")
    fresh = _render(_CARRY_DT, _CARRY_SCENARIOS, version=2)
    assert tb._carry_execution_state_with_report(fresh, delivered).lost_status == ()


def test_supersede_reports_zero_when_base_tasks_file_is_absent(
    tmp_path, monkeypatch, capsys
):
    """Подтверждённое отсутствие спеки — штатный 0/N, не сбой."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "СТАРЫЙ-ДРУГОЙ",
        "dag": [[f, list(u)] for f, u in tb._BUNDLE_DAG],
    }
    rs.save(state)
    ops = _CarryOps(prs=[_MERGED_PR], delivered=None)

    assert tb.deliver_superseded(state, ops).kind == "delivered"
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["carry"] == {
        "matched_tasks": 0,
        "total_tasks": 1,
        "carried_checked_items": 0,
        "total_checked_items": 0,
        "lost_status": [],
    }
    assert (
        "state carried for 0 of 1 task blocks; 0 of 0 checked items"
        in capsys.readouterr().out
    )


def test_supersede_refuses_when_base_tasks_file_cannot_be_read(tmp_path, monkeypatch):
    """Сбой Git не превращается в чистую спеку с TODO."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    class _UnreadableCarryOps(_CarryOps):
        def show_file_for_carry(self, target_dir, ref, path):
            if (ref, path) == ("base-sha-1", _SPEC_REL):
                raise RuntimeError("git show failed")
            return super().show_file_for_carry(target_dir, ref, path)

    state = _supersede_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "СТАРЫЙ-ДРУГОЙ",
        "dag": [[f, list(u)] for f, u in tb._BUNDLE_DAG],
    }
    rs.save(state)
    ops = _UnreadableCarryOps(prs=[_MERGED_PR])

    with pytest.raises(RuntimeError, match="git show failed"):
        tb.deliver_superseded(state, ops)
    assert not any(call[0] in {"commit_paths", "create_draft_pr"} for call in ops.calls)


def test_supersede_carry_source_is_base_not_worktree(tmp_path, monkeypatch):
    """Перенос читает base по `base_sha`, а не рабочее дерево.

    В рабочем дереве лежит ИСПОЛНЕННАЯ спека (после `checkout_and_pull`
    стаба файл остаётся на месте), а base отвечает `None` — переносить
    нечего, и ни один маркер состояния в переиздание не попадает. Иначе
    байты спеки зависели бы от случайного состояния чекаута, а §I3.1
    требует их воспроизводимости."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").write_text(
        _delivered_v1(state), encoding="utf-8"
    )
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "СТАРЫЙ-ДРУГОЙ",
        # dag из записи: `_previous_dag` не пойдёт в show_file, и
        # единственный его вызов останется тот, что делает перенос
        "dag": [[f, list(u)] for f, u in tb._BUNDLE_DAG],
    }
    rs.save(state)
    ops = _CarryOps(prs=[_MERGED_PR], delivered="")
    assert tb.deliver_superseded(state, ops).kind == "delivered"
    text = (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").read_text(
        encoding="utf-8"
    )
    assert "✅" not in text and "- [x]" not in text
    assert ("show_file", "base-sha-1", _SPEC_REL) in ops.calls


class _LoudReconOps(_ReconOps):
    """`_ReconOps`, у которого `show_file` ГРОМКИЙ: он и пишется в calls, и
    отдаёт исполненную спеку.

    Молчаливый `None` родителя делал бы утверждение «за спекой доставка в
    base не ходит» невыполнимым в обе стороны: вызов не виден, а его
    результат пуст, — и лишний поход остался бы незамеченным."""

    def __init__(self, delivered: str) -> None:
        super().__init__()
        self.delivered = delivered

    def show_file(self, target_dir, ref, path):
        self.calls.append(("show_file", ref, path))
        # Узлы бандла отдаются как есть: их читает ГЕЙТ, и его поход в base
        # обязателен. Громким остаётся только спрос на саму спеку — именно
        # он и означал бы перенос состояния.
        from_tree = _bundle_from_tree(target_dir, path)
        return from_tree if from_tree is not None else self.delivered


def test_deliver_for_run_carries_nothing(tmp_path, monkeypatch):
    """Обычная доставка состояния не переносит и в base за ним не ходит.

    Спеки в base ещё нет — переносить нечего; новых путей отказа на
    штатном пути появиться не должно."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    ops = _LoudReconOps(_delivered_v1(state))
    # Исполненная спека лежит и в рабочем дереве, и «в base» (show_file):
    # ни один из двух источников не имеет права дотянуться до доставки v1
    (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").write_text(
        ops.delivered, encoding="utf-8"
    )
    assert tb.deliver_for_run(state, ops) == 77
    text = (Path(state.target_dir) / "spec/WS-alpha-7-tasks.md").read_text(
        encoding="utf-8"
    )
    assert "✅" not in text and "- [x]" not in text
    # За СПЕКОЙ в base доставка не ходит — переносить нечего. Узлы бандла
    # она читает, и это другой поход: его делает гейт §I12, проверяя
    # одобренность, а не состояние исполнения.
    asked = [c[2] for c in ops.calls if c[0] == "show_file"]
    assert "spec/WS-alpha-7-tasks.md" not in asked
    assert asked, "гейт в base всё-таки ходил"


def test_supersede_resume_reproduces_the_same_bytes(tmp_path, monkeypatch):
    """Повторный заход по тому же намерению даёт те же байты спеки.

    Возобновление (§I3 «started | PR-а нет») берёт состояние из base
    ЭТОЙ ревизии (`op["base_sha"]`), а не из того, куда уехал апстрим, —
    иначе `tasks_blob` намерения разошёлся бы с фактическим блобом."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _supersede_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "СТАРЫЙ-ДРУГОЙ",
    }
    rs.save(state)
    delivered = _delivered_v1(state)
    first = _CarryOps(prs=[_MERGED_PR], delivered=delivered)
    assert tb.deliver_superseded(state, first).kind == "delivered"
    spec = Path(state.target_dir) / "spec/WS-alpha-7-tasks.md"
    bytes_first = spec.read_bytes()
    saved = rs.load("r-recon")
    blob_first = saved.ops["tasks-deliver-v2"]["tasks_blob"]

    # Возврат в состояние «намерение durable, PR ещё не создан»
    saved.ops["tasks-deliver-v2"].update(
        status="started",
        pr=None,
        head_sha=None,
        tasks_blob=None,
    )
    rs.save(saved)
    spec.write_text("затёрто\n", encoding="utf-8")
    again = _CarryOps(prs=[_MERGED_PR], delivered=delivered)
    assert tb.deliver_superseded(saved, again).kind == "delivered"
    assert spec.read_bytes() == bytes_first
    assert rs.load("r-recon").ops["tasks-deliver-v2"]["tasks_blob"] == (blob_first)
    assert ("show_file", "base-sha-1", _SPEC_REL) in again.calls
    assert ("show_file_for_carry", "base-sha-1", _SPEC_REL) in again.calls


# --- Гвард состава активного DAG ----------------------------------------
#
# Прежде эти свойства проверялись через штамп, который звал гвард первым
# делом. Штампа нет, гвард остался — его зовут `deliver` и
# `check_approved`; сменилась точка входа, не свойство. Четвёртый тест
# той же группы (`_prospective_anchor` на неполном бандле) удалён: его
# предметом была теневая копия заявленного подмножества, а копии больше
# нет — anchor читает один файл, который либо есть, либо нет.


def _composition_bundle(tmp_path: Path, *names: str) -> str:
    """Каталог бандла РОВНО из названных узлов."""
    target = tmp_path / "alpha"
    bundle = target / "workstreams/WS-alpha-7/spec"
    bundle.mkdir(parents=True)
    bodies = {
        "00-charter.md": CHARTER_MD,
        "10-requirements.md": REQUIREMENTS_MD,
        "15-behaviour-spec.md": BEHAVIOUR_MD,
        "20-design.md": DESIGN_MD,
        "25-acceptance.md": ACCEPTANCE_MD,
        "30-decomposition.md": DECOMPOSITION_MD,
    }
    for name in names:
        (bundle / name).write_text(bodies[name])
    return str(target)


def _composition(target: str, legacy_bundle: int | None) -> None:
    task_bridge._check_bundle_composition(
        target,
        "workstreams/WS-alpha-7/spec",
        task_bridge._dag_for(legacy_bundle),
    )


def test_legacy_5_exact_composition(tmp_path: Path) -> None:
    """Каталог из 5 узлов (эра ДО раскатки acceptance): точно `=5`.

    Гвард сверяет МНОЖЕСТВО имён, а не префикс и не счёт: `=4` отказывает
    из-за лишнего `30-decomposition.md`, полный DAG — из-за недостающего
    `25-acceptance.md`, и тот же каталог с ДОбавленным acceptance
    отказывает уже на `=5` (запрет «по самому длинному существующему», §4).
    """
    target = _composition_bundle(
        tmp_path,
        "00-charter.md",
        "10-requirements.md",
        "15-behaviour-spec.md",
        "20-design.md",
        "30-decomposition.md",
    )
    _composition(target, 5)

    with pytest.raises(RuntimeError, match="does not match"):
        _composition(target, 4)
    with pytest.raises(RuntimeError) as failure:
        _composition(target, None)
    message = str(failure.value)
    assert "25-acceptance.md" in message
    assert "--legacy-bundle=3|4|5" in message

    (Path(target) / "workstreams/WS-alpha-7/spec/25-acceptance.md").write_text(
        ACCEPTANCE_MD
    )
    with pytest.raises(RuntimeError, match="does not match"):
        _composition(target, 5)


def test_legacy_bundle_exact_composition(tmp_path: Path) -> None:
    """Каталог из 4 узлов: точно `=4`, а `=3` и полный DAG отказывают."""
    target = _composition_bundle(
        tmp_path,
        "00-charter.md",
        "10-requirements.md",
        "15-behaviour-spec.md",
        "20-design.md",
    )
    _composition(target, 4)

    with pytest.raises(RuntimeError, match="does not match"):
        _composition(target, 3)
    with pytest.raises(RuntimeError, match=r"--legacy-bundle=3\|4"):
        _composition(target, None)


def test_composition_without_design_refuses_without_legacy_flag(
    tmp_path: Path,
) -> None:
    """Трёхузловой бандл без `--legacy-bundle` — отказ с процедурой.

    Забытый флаг обязан давать диагностику, а не сырой `FileNotFoundError`
    у первого же `read_text`: `main` ловит только `RuntimeError`, и без
    гварда оператор получал бы трейсбек.
    """
    target = _composition_bundle(
        tmp_path,
        "00-charter.md",
        "10-requirements.md",
        "15-behaviour-spec.md",
    )
    _composition(target, 3)

    with pytest.raises(RuntimeError) as failure:
        _composition(target, None)
    message = str(failure.value)
    assert "20-design.md" in message
    assert "--legacy-bundle=3|4|5" in message


def test_composition_missing_directory_is_not_an_empty_bundle(
    tmp_path: Path,
) -> None:
    """#168: нет каталога ≠ есть каталог без узлов."""
    target = tmp_path / "alpha"
    target.mkdir()

    with pytest.raises(RuntimeError, match="no bundle directory") as failure:
        _composition(str(target), None)
    message = str(failure.value)
    assert "bundle composition []" not in message
    assert "bundle_dir in run.json" in message


def test_prospective_anchor_guards_composition_itself(tmp_path: Path) -> None:
    """#181: якорь не полагается на порядок внешнего caller'а."""
    target = _composition_bundle(
        tmp_path,
        "00-charter.md",
        "10-requirements.md",
        "15-behaviour-spec.md",
    )

    with pytest.raises(RuntimeError) as failure:
        task_bridge._prospective_anchor(target, "workstreams/WS-alpha-7/spec")
    message = str(failure.value)
    assert "20-design.md" in message
    assert "--legacy-bundle=3|4|5" in message


# --- Гейт судит base, а не рабочее дерево -------------------------------
#
# Стенд, которого не хватало: у `_StubOps` база и дерево совпадают всегда
# (`show_file` отдаёт файл из дерева), и потому «гейт читает не то»
# проверить было нечем — major #191 прошёл мимо сбора целиком. Здесь
# источники РАЗВЕДЕНЫ: дерево одно, base другой.


class _SplitOps(_ReconOps):
    """Стаб, у которого base и рабочее дерево — РАЗНЫЕ состояния.

    `base_tree` — содержимое узлов «в base»; рабочее дерево остаётся
    таким, каким его положила фикстура. Расхождение здесь предмет теста,
    а не забывчивость: пакетная правка, вернувшая бы `show_file` к чтению
    дерева, снимет проверку целиком.

    `on_pull` — состояние, в которое base приезжает после
    `checkout_and_pull`: так моделируется протухший клон, который
    освежается уже внутри вызова.
    """

    def __init__(self, base_tree: dict, on_pull: dict | None = None) -> None:
        super().__init__()
        self.base_tree = base_tree
        self.on_pull = on_pull

    def checkout_and_pull(self, target_dir: str, branch: str) -> None:
        super().checkout_and_pull(target_dir, branch)
        if self.on_pull is not None:
            self.base_tree = self.on_pull
            self.on_pull = None

    def show_file(self, target_dir: str, ref: str, path: str) -> str | None:
        return self.base_tree.get(Path(path).name)


def _base_snapshot(target: Path, **overrides: str) -> dict:
    """Снимок узлов бандла «в base» с точечными подменами."""
    base = target / "workstreams/WS-alpha-7/spec"
    snapshot = {
        fname: (base / fname).read_text(encoding="utf-8")
        for fname, _ in task_bridge._BUNDLE_DAG
    }
    for fname, text in overrides.items():
        snapshot[fname] = text
    return snapshot


def test_gate_judges_base_not_the_worktree(tmp_path: Path, monkeypatch) -> None:
    """Долг ВИДЕН В BASE, даже когда рабочее дерево выглядит одобренным.

    Прямое следствие major #191: пока обе величины брались из одного
    места, «гейт читает base» было непроверяемым утверждением.
    """
    state = _recon_state(tmp_path, monkeypatch)
    drafted = _base_snapshot(Path(state.target_dir))
    meta, body = split_frontmatter(drafted["00-charter.md"])
    meta["status"] = "draft"
    drafted["00-charter.md"] = join_frontmatter(meta, body)

    ops = _SplitOps(drafted)
    with pytest.raises(RuntimeError, match="is not approved as a whole") as failure:
        task_bridge.deliver_for_run(state, ops)
    assert "charter" in str(failure.value)
    assert not _effects(ops)


def test_stale_clone_is_refreshed_before_the_gate(tmp_path: Path, monkeypatch) -> None:
    """Протухший клон освежается ДО суда, а не после него.

    Сценарий major'а: подпись финализации уже в удалённом base, а в клоне
    её ещё нет. Отказал бы гейт здесь — он послал бы оператора мержить PR,
    который тот уже смержил, и сам себя вызов не вылечил бы: до
    единственного pull'а внутри доставки он не доходит.
    """
    state = _recon_state(tmp_path, monkeypatch)
    fresh = _base_snapshot(Path(state.target_dir))
    stale = dict(fresh)
    meta, body = split_frontmatter(stale["00-charter.md"])
    meta["status"] = "draft"  # клон отстал: одобрения ещё не видно
    stale["00-charter.md"] = join_frontmatter(meta, body)

    ops = _SplitOps(stale, on_pull=fresh)
    assert task_bridge.deliver_for_run(state, ops) == 77
    names = [c[0] for c in ops.calls]
    assert names[0] == "checkout_and_pull", "pull первым действием"


def test_base_moved_between_the_gate_and_delivery_refuses(
    tmp_path: Path, monkeypatch
) -> None:
    """База уехала после суда — отказ ДО эффектов, а не доставка вслепую.

    Вторая половина major'а, и она хуже первой: гейт пропустил бы DAG,
    который к моменту доставки уже откатился в долг, и `content_anchor`
    записался бы с состояния, которого гейт не видел.
    """
    state = _recon_state(tmp_path, monkeypatch)

    class _Moving(_ReconOps):
        """База двигается ровно между гейтом и чтением доставки."""

        def __init__(self) -> None:
            super().__init__()
            self.seen = 0

        def show_file(self, target_dir: str, ref: str, path: str):
            return _bundle_from_tree(target_dir, path)

        def rev_parse(self, target_dir: str, ref: str):
            if ref == "master":
                self.seen += 1
                return f"base-sha-{self.seen}"
            return super().rev_parse(target_dir, ref)

    ops = _Moving()
    with pytest.raises(RuntimeError, match="moved between the gate and the delivery"):
        task_bridge.deliver_for_run(state, ops)
    assert not _effects(ops)
    assert "tasks-deliver" in state.ops, "write-ahead записан"
    assert state.ops["tasks-deliver"]["status"] == "started"


def test_stamp_epoch_intent_refuses_before_any_effect(
    tmp_path: Path, monkeypatch
) -> None:
    """Намерение эпохи штампа не возобновляется — отказ ДО коммита.

    `prospective_anchor` сменил смысл вместе со снятием штампа (был блоб
    проштампованного узла, стал блоб узла в base), поэтому такая ревизия
    даёт ГАРАНТИРОВАННОЕ расхождение. До гварда оно объяснялось неверно —
    «апстрим двигали во время доставки» — и приходило уже ПОСЛЕ
    `commit_paths`, без процедуры.

    Эпоха распознаётся положительно: поля `approval_pr`/`signed_nodes`
    есть только у намерений прежней эпохи. Процедуру называет §I4.
    """
    from governance import run_state as rs

    state = _supersede_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {"status": "completed", "pr": 5, "anchor": "СТАРЫЙ"}
    state.ops["tasks-deliver-v2"] = {
        "status": "started",
        "revision": 2,
        "branch": "spec/WS-alpha-7-tasks-v2",
        "base_sha": "base-sha-1",
        "prospective_anchor": "блоб-эпохи-штампа",
        "approval_pr": 403,  # ← признак прежней эпохи
        "signed_nodes": ["decomposition"],
        "tasks_version": 2,
        "head_sha": None,
    }
    rs.save(state)
    before = _ledger_bytes()
    ops = _SupersedeOps(prs=[_MERGED_PR])

    with pytest.raises(RuntimeError, match="the stamp epoch") as failure:
        task_bridge.deliver_superseded(state, ops)
    message = str(failure.value)
    assert "--abandon-revision 2" in message, "процедура названа"
    assert "approval_pr" in message, "признак эпохи назван"
    assert not _effects(ops), "ни одного эффекта — отказ до коммита"
    assert _ledger_bytes() == before


def test_v2_bundle_without_delivers_is_refused_by_the_guard_not_the_bridge(
    tmp_path: Path,
) -> None:
    """Барьер среза 1 СНЯТ срезом 2 — вместе с переносом, не раньше него.

    Он стоял ровно потому, что мост принял бы объявленные результаты и
    молча потерял их. Теперь их переносит рендер, а доказывает перенос
    пост-условие — дважды: на рендере и на тексте после §I11.

    Что при этом НЕ переехало в мост: суждение о форме. Бандл, объявивший
    версию 2 и не объявивший `delivers`, мост доставляет — его отвергает
    S4-гейт находкой `GC-DT-CONTRACT` РАНЬШЕ доставки. Второй судья формы
    в мосте был бы вторым вычислителем того же предиката и разошёлся бы с
    гвардом молча.
    """
    target = _target(tmp_path)
    anchor = target / "workstreams/WS-alpha-7/spec/30-decomposition.md"
    anchor.write_text(
        DECOMPOSITION_MD.replace(
            "spec_stage: decomposition\n",
            "spec_stage: decomposition\ndt_contract_version: 2\n",
            1,
        )
    )

    pr = task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=_StubOps(),
    )

    assert pr == 77
    written = (target / "spec/WS-alpha-7-tasks.md").read_text()
    assert "**Delivers:**" not in written, written
    errors, _ = decomposition_guard.dt_contract_findings(
        anchor.read_text(), node_index={}
    )
    assert any("delivers" in e for e in errors), errors


def test_bridge_still_delivers_a_versionless_bundle(tmp_path: Path) -> None:
    """Негативная половина: барьер ограничен объявленной версией 2.

    Без неё «мост отказывает на v2» удовлетворялось бы и мостом,
    отказывающим всегда, — а рендер старого формата обязан остаться
    неизменным до среза 2.
    """
    target = _target(tmp_path)

    pr = task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=_StubOps(),
    )

    assert pr == 77
    assert (
        "### TASK-001: Реализация" in (target / "spec/WS-alpha-7-tasks.md").read_text()
    )


# ── срез 2 #282: проекция delivers в задачу и чек-лист ──

DT_DELIVERS_MD = """\
#### DT-01: Ядро · type: implement · owner: dev
scenarios: [BEH-01, BEH-02]
depends_on: []
parallel_group: core
delivers:
  - id: DEL-01
    kind: capability
    statement: "ядро отвергает пустой ввод"
    sources:
      - "acceptance#AC-07"
  - id: DEL-02
    kind: module
    statement: "модуль разбора выделен и вызывается ядром"
    sources:
      - "acceptance#AC-08"
    covered_by: BEH-02

Проза предмета, которая до исполнителя НЕ доезжает.
"""


def _render_delivers() -> str:
    scenarios = task_bridge.parse_behaviour(DT_BEHAVIOUR_MD)
    dt_tasks, findings = decomposition_guard.parse_dt_tasks(DT_DELIVERS_MD)
    assert findings == [], findings
    return task_bridge.render_tasks_dt(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="workstreams/WS-x-1/spec/30-decomposition.md",
        scenarios=scenarios,
        dt_tasks=dt_tasks,
        generated_at="2026-09-05T12:00:00",
        anchor_blob="ab" * 20,
    )


def test_delivers_metaline_lists_every_declared_id() -> None:
    """Метастрока — машинный индекс обязательств задачи.

    Состав утверждается РАВЕНСТВОМ множества, а не вхождением: вхождение
    не проваливается от потерянного id, если проверять по одному, и не
    проваливается от лишнего никогда.
    """
    rendered = _render_delivers()

    (line,) = [ln for ln in rendered.splitlines() if ln.startswith("**Delivers:**")]
    ids = {part.strip() for part in line.removeprefix("**Delivers:**").split(",")}
    assert ids == {"DEL-01", "DEL-02"}, line


def test_deliverable_without_cover_becomes_its_own_checklist_item() -> None:
    """`statement` обязан доехать ПУНКТОМ, а не остаться в метастроке.

    Прецедент §3a прямой: проза DT в промпт исполнителя не подставляется
    вовсе. Id в метастроке доказывает только объявление; обязательство
    исполнитель видит и отмечает единственным способом — пунктом.
    """
    rendered = _render_delivers()

    items = [ln for ln in rendered.splitlines() if ln.startswith("- [ ] DEL-01")]
    assert len(items) == 1, rendered
    assert "ядро отвергает пустой ввод" in items[0], items[0]


def test_covered_deliverable_annotates_the_existing_item_without_a_duplicate() -> None:
    """DT-04 (§3b.5): перенос без дубля, доказанный ЯВНОЙ связью.

    Отсутствие дубля доказывается тем, что DEL-02 стоит НА пункте BEH-02,
    объявленном в `covered_by`, — а не совпадением файла, сценария или
    похожего текста. Совпадение было бы тем же прокси, от которого
    отказывается весь §3b, применённым с другой стороны.
    """
    rendered = _render_delivers()

    own_items = [ln for ln in rendered.splitlines() if ln.startswith("- [ ] DEL-02")]
    assert own_items == [], own_items
    beh_items = [
        ln for ln in rendered.splitlines() if ln.startswith("- [ ] реализовать BEH-02")
    ]
    assert len(beh_items) == 1, rendered
    assert "DEL-02" in beh_items[0], beh_items[0]


DT_DELIVERS_LOST_MD = """\
#### DT-01: Ядро · type: implement · owner: dev
scenarios: [BEH-01, BEH-77]
depends_on: []
parallel_group: core
delivers:
  - id: DEL-01
    kind: capability
    statement: "ядро отвергает пустой ввод"
    sources:
      - "acceptance#AC-07"
  - id: DEL-02
    kind: module
    statement: "модуль разбора выделен и вызывается ядром"
    sources:
      - "acceptance#AC-08"
    covered_by: BEH-77

Проза предмета.
"""


def test_deliverable_lost_in_projection_is_refused() -> None:
    """Обязательный падающий пример §3b.5: потеря результата при переносе.

    Путь потери НЕ гипотетический. `covered_by` гвард сверяет со
    `scenarios` ТОГО ЖЕ DT, а мост строит группу из сценариев, которые
    нашлись в behaviour-spec. Сценарий, объявленный в DT и отсутствующий в
    behaviour-spec, проходит гвард и выпадает из группы — аннотации
    садиться не на что, и DEL-02 исчезает из чек-листа, оставшись в
    метастроке. Исполнитель получил бы задачу, где обязательство
    перечислено и не поручено.

    Поэтому сверка состава — не украшение: id в метастроке не доказывает
    переноса, и без этой проверки доказать его было бы нечем.
    """
    scenarios = task_bridge.parse_behaviour(DT_BEHAVIOUR_MD)
    dt_tasks, findings = decomposition_guard.parse_dt_tasks(DT_DELIVERS_LOST_MD)
    assert findings == [], findings

    with pytest.raises(RuntimeError) as exc:
        task_bridge.render_tasks_dt(
            ws_id="WS-x-1",
            subject="s",
            bundle_path="workstreams/WS-x-1/spec/30-decomposition.md",
            scenarios=scenarios,
            dt_tasks=dt_tasks,
            generated_at="2026-09-05T12:00:00",
            anchor_blob="ab" * 20,
        )

    assert "DEL-02" in str(exc.value), str(exc.value)


def test_v2_bundle_is_delivered_with_its_deliverables(tmp_path: Path) -> None:
    """Срез 2 снимает барьер среза 1 — но только вместе с переносом.

    Регрессия идёт по ФАКТИЧЕСКОМУ пути доставки, а не по рендеру:
    «парсер spec-runner игнорирует незнакомую строку» ничего не говорит о
    том, доживает ли она до записанного файла. Между рендером и файлом
    лежит перенос состояния §I11, и именно там строка могла бы исчезнуть.
    """
    target = _target(tmp_path)
    anchor = target / "workstreams/WS-alpha-7/spec/30-decomposition.md"
    anchor.write_text(
        DECOMPOSITION_MD.replace(
            "spec_stage: decomposition\n",
            "spec_stage: decomposition\ndt_contract_version: 2\n",
            1,
        ).replace(
            "parallel_group: solo\n",
            "parallel_group: solo\n"
            "delivers:\n"
            "  - id: DEL-01\n"
            "    kind: capability\n"
            '    statement: "ядро отвергает пустой ввод"\n'
            "    sources:\n"
            '      - "acceptance#AC-07"\n',
            1,
        )
    )

    pr = task_bridge.deliver(
        target_dir=str(target),
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        subject="s",
        bundle_dir="workstreams/WS-alpha-7/spec",
        base_ref="master",
        ops=_StubOps(),
    )

    assert pr == 77
    written = (target / "spec/WS-alpha-7-tasks.md").read_text()
    assert "**Delivers:** DEL-01" in written, written
    assert "- [ ] DEL-01 (capability): ядро отвергает пустой ввод" in written


def test_checked_deliverable_item_survives_reissue() -> None:
    """Отметка на пункте результата переносится §I11 как любая другая.

    Проверяется не «перенос вообще работает», а что пункт результата ему
    ВИДЕН: §I11 переносит состояние по ТЕКСТУ пункта и неуникальные
    выбрасывает. Текст пункта результата начинается с его id и потому
    уникален построением — но это свойство надо держать проверкой, а не
    надеждой: потеряй пункт id, отметка исчезала бы при каждом
    переиздании, притом что статус самой задачи переносится.
    """
    first = _render_delivers()
    delivered = first.replace(
        "- [ ] DEL-01 (capability): ядро отвергает пустой ввод",
        "- [x] DEL-01 (capability): ядро отвергает пустой ввод",
        1,
    )
    assert delivered != first

    carried = task_bridge._carry_execution_state(_render_delivers(), delivered)

    assert "- [x] DEL-01 (capability): ядро отвергает пустой ввод" in carried
    assert "**Delivers:** DEL-01, DEL-02" in carried


def _delivers_task():
    dt_tasks, findings = decomposition_guard.parse_dt_tasks(DT_DELIVERS_MD)
    assert findings == [], findings
    return dt_tasks


def test_post_carry_check_catches_a_dropped_item() -> None:
    """Пост-проверку после §I11 надо проверять ПОДСАДКОЙ, а не цветом.

    Живой перенос состояния пункты не удаляет, поэтому через `deliver()`
    отказ этой проверки не наблюдается никогда — зелёный прогон был бы
    утверждением о ней, которое никто не проверял. Носитель подставляется
    руками: текст, из которого пункт результата исчез, а метастрока
    осталась, — ровно та форма, в которой обязательство перечислено и не
    поручено.
    """
    text = _render_delivers()
    broken = "\n".join(
        ln for ln in text.splitlines() if not ln.startswith("- [ ] DEL-01 (")
    )

    with pytest.raises(RuntimeError, match="DEL-01"):
        task_bridge._assert_delivers_after_carry(_delivers_task(), broken)


def test_post_carry_check_catches_a_lost_task_block() -> None:
    """Исчезла вся задача — тоже потеря, и названа своей причиной."""
    with pytest.raises(RuntimeError, match="DT-01"):
        task_bridge._assert_delivers_after_carry(
            _delivers_task(), "# tasks\n\nНи одной задачи.\n"
        )


def test_projection_check_catches_an_id_without_its_statement() -> None:
    """Id доехал, обязательство нет — отдельная находка.

    Без неё пункт `- [ ] DEL-01 (capability):` с пустым хвостом прошёл бы
    сверку состава: «обязательство доехало» было бы верно про ключ и
    ложно про то, ради чего ключ заведён.
    """
    text = _render_delivers()
    gutted = text.replace(
        "- [ ] DEL-01 (capability): ядро отвергает пустой ввод",
        "- [ ] DEL-01 (capability): ",
        1,
    )

    with pytest.raises(RuntimeError, match="statement"):
        task_bridge._assert_delivers_after_carry(_delivers_task(), gutted)


def test_projection_check_catches_an_unannounced_deliverable() -> None:
    """Результат, которого DT не объявлял, — тоже расхождение.

    Сверка состава есть РАВЕНСТВО множеств, а не вхождение: проверка
    «всё объявленное на месте» не проваливается от лишнего никогда.
    """
    text = _render_delivers()
    extra = text.replace(
        "- [ ] DEL-01 (capability): ядро отвергает пустой ввод",
        "- [ ] DEL-01 (capability): ядро отвергает пустой ввод\n"
        "- [ ] DEL-09 (module): обязательство, которого DT не объявлял",
        1,
    )

    with pytest.raises(RuntimeError, match="DEL-09"):
        task_bridge._assert_delivers_after_carry(_delivers_task(), extra)


def test_delivery_refuses_when_the_carry_writer_drops_a_deliverable(
    tmp_path: Path, monkeypatch
) -> None:
    """Проводка пост-проверки, а не сама проверка.

    Живой `_carry_execution_state_with_report` строк НЕ удаляет: он
    переписывает символ статуса и ставит `[x]` на месте. Значит отказ
    пост-проверки через `deliver()` сегодня не наблюдается ни на одном
    входе — она сторожит БУДУЩЕГО писателя этого текста, и «зелёный
    прогон» про её проводку не утверждает ничего.

    Поэтому дефект подсаживается ровно на шов: подменённый перенос
    возвращает текст без пункта результата — ту самую форму, в которой
    обязательство перечислено в метастроке и не поручено никому. Слепота
    подмены и есть предмет теста: она изображает регрессию переноса,
    которую иначе пришлось бы ждать годами.
    """
    target = _target(tmp_path)
    anchor = target / "workstreams/WS-alpha-7/spec/30-decomposition.md"
    anchor.write_text(
        DECOMPOSITION_MD.replace(
            "spec_stage: decomposition\n",
            "spec_stage: decomposition\ndt_contract_version: 2\n",
            1,
        ).replace(
            "parallel_group: solo\n",
            "parallel_group: solo\n"
            "delivers:\n"
            "  - id: DEL-01\n"
            "    kind: capability\n"
            '    statement: "ядро отвергает пустой ввод"\n'
            "    sources:\n"
            '      - "acceptance#AC-07"\n',
            1,
        )
    )
    real = task_bridge._carry_execution_state_with_report

    def _dropping(text: str, delivered: str):
        result = real(text, delivered)
        return dataclasses.replace(
            result,
            text="\n".join(
                ln
                for ln in result.text.splitlines()
                if not ln.startswith("- [ ] DEL-01 (")
            ),
        )

    monkeypatch.setattr(task_bridge, "_carry_execution_state_with_report", _dropping)

    with pytest.raises(RuntimeError, match="DEL-01"):
        task_bridge.deliver(
            target_dir=str(target),
            repo_slug="owner/alpha",
            ws_id="WS-alpha-7",
            subject="s",
            bundle_dir="workstreams/WS-alpha-7/spec",
            base_ref="master",
            ops=_StubOps(),
            report_carry=True,
        )


def test_post_carry_check_accepts_an_already_checked_deliverable() -> None:
    """Находка ревью Copilot на PR #290: проверка слепла к `- [x]`.

    Носитель состояния — ОДИН И ТОТ ЖЕ пункт; перенос §I11 меняет в нём
    ровно символ отметки. Проверка, читавшая только `- [ ]`, объявляла
    отмеченный результат ПОТЕРЯННЫМ и отказывала в доставке — то есть
    конвейер вставал на втором переиздании любой задачи, где исполнитель
    успел отметить обязательство. Отказ приходил бы тем позже, чем лучше
    шла работа.

    Форма пункта — не предмет этой проверки: её задаёт `_CHECKLIST_RE`,
    единственное место, где она определена.
    """
    text = _render_delivers()
    delivered = text.replace(
        "- [ ] DEL-01 (capability):", "- [x] DEL-01 (capability):", 1
    )
    carried = task_bridge._carry_execution_state(text, delivered)
    assert "- [x] DEL-01 (capability):" in carried, carried

    task_bridge._assert_delivers_after_carry(_delivers_task(), carried)


def test_post_carry_check_accepts_a_checked_covering_item() -> None:
    """Та же слепота на пункте, несущем аннотацию `covered_by`.

    Отдельным тестом, а не вхождением в предыдущий: аннотированный пункт
    доезжает до проверки ДРУГОЙ веткой (он принадлежит сценарию, а не
    результату), и один тест на оба случая прошёл бы при починке одной.
    """
    text = _render_delivers()
    beh_item = next(
        ln for ln in text.splitlines() if ln.startswith("- [ ] реализовать BEH-02")
    )
    delivered = text.replace(beh_item, beh_item.replace("- [ ]", "- [x]", 1), 1)
    carried = task_bridge._carry_execution_state(text, delivered)
    assert "- [x] реализовать BEH-02" in carried, carried

    task_bridge._assert_delivers_after_carry(_delivers_task(), carried)


def test_projection_check_counts_by_the_declared_id_not_by_a_prefix() -> None:
    """Вторая половина находки #290 (major): сверка не зашивает форму id.

    Форму `DEL-NN` судит гвард — и теперь судит. Но сверка моста опознавала
    результат по ЗАШИТОМУ префиксу, то есть повторяла то же правило вторым
    вычислителем. Разойдись они хоть на одном входе — мост сказал бы
    «результат не доехал» про пункт, который отрендерил сам: диагноз,
    указывающий не туда, куда надо смотреть.

    `parse_dt_tasks` форму id не проверяет (её судья — гейт), поэтому
    задача с иной формой конструируема, и сверка обязана считать её
    пункты по ОБЪЯВЛЕННОМУ id.
    """
    task = decomposition_guard.DtTask(
        dt_id="DT-01",
        title="Ядро",
        type="implement",
        owner="dev",
        scenarios=("BEH-01",),
        depends_on=(),
        delivered_by=(),
        parallel_group="core",
        delivers=(
            decomposition_guard.Deliverable(
                id="OUT-01",
                kind="capability",
                statement="ядро отвергает пустой ввод",
                sources=("acceptance#AC-07",),
                covered_by=None,
            ),
        ),
    )
    block = (
        "### TASK-001: Ядро\n"
        "P2 | TODO   Est: 0.5d\n"
        "\n"
        "Source: b/30-decomposition.md#DT-01\n"
        "**Delivers:** OUT-01\n"
        "\n"
        "**Checklist:**\n"
        "- [ ] реализовать BEH-01: Первый\n"
        "- [ ] OUT-01 (capability): ядро отвергает пустой ввод\n"
    )

    task_bridge._assert_delivers_after_carry([task], block)


# ── §3b.6: повтор обязательства доезжает проверкой, не реализацией ──

DT_RESTATES_MD = """\
#### DT-01: Ядро · type: implement · owner: dev
scenarios: [BEH-01]
depends_on: []
parallel_group: core
delivers:
  - id: DEL-01
    kind: capability
    statement: "retention_days ограничен 7-365"
    sources:
      - "acceptance#AC-07"

Проза.

#### DT-12: Отчёты · type: implement · owner: dev
scenarios: [BEH-02]
depends_on: [DT-01]
parallel_group: core
delivers:
  - id: DEL-12
    kind: capability
    statement: "retention_days ограничен 7-365"
    sources:
      - "acceptance#AC-07"
    restates: DEL-01

Проза.
"""


def _render_restates(source: str = DT_RESTATES_MD) -> str:
    scenarios = task_bridge.parse_behaviour(DT_BEHAVIOUR_MD)
    dt_tasks, findings = decomposition_guard.parse_dt_tasks(source)
    assert findings == [], findings
    return task_bridge.render_tasks_dt(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="workstreams/WS-x-1/spec/30-decomposition.md",
        scenarios=scenarios,
        dt_tasks=dt_tasks,
        generated_at="2026-09-05T12:00:00",
        anchor_blob="ab" * 20,
    )


def test_restated_obligation_becomes_a_check_naming_the_earlier_task() -> None:
    """§3b.6: повтор доезжает ПРОВЕРКОЙ и называет исходную задачу.

    Немаркированный пункт заставил бы исполнителя либо переписать уже
    сделанное, либо отчитаться о работе, которой он не делал. Поэтому
    обязательство остаётся видимым (инвариант §3b), но пункт говорит, что
    от исполнителя требуется — проверить, а не реализовать, — и называет
    задачу, в которой обязательство исполнено.
    """
    rendered = _render_restates()

    items = [ln for ln in rendered.splitlines() if ln.startswith("- [ ] DEL-12")]
    assert len(items) == 1, rendered
    (item,) = items
    assert "проверить" in item, item
    assert "retention_days ограничен 7-365" in item, item
    assert "DEL-01" in item and "TASK-001" in item, item


def test_restated_item_does_not_claim_the_work_is_done() -> None:
    """Зависимость в плане НЕ доказывает выполнение (решение владельца).

    Формулировка «DT-01 уже это сделал» утверждала бы факт, которого мост
    не знает: ребро графа говорит о порядке, а не о результате. Пункт
    обязан требовать проверки, а не сообщать о готовности.
    """
    rendered = _render_restates()

    (item,) = [ln for ln in rendered.splitlines() if ln.startswith("- [ ] DEL-12")]
    lowered = item.lower()
    for claim in ("уже сделано", "уже реализован", "выполнено"):
        assert claim not in lowered, item


def test_first_task_keeps_its_own_obligation_unmarked() -> None:
    """Базовая половина: исходное обязательство остаётся обычным пунктом.

    Без неё «повтор рендерится проверкой» удовлетворялось бы и мостом,
    превратившим в проверку КАЖДЫЙ результат — включая тот единственный,
    который кто-то обязан реализовать.
    """
    rendered = _render_restates()

    (item,) = [ln for ln in rendered.splitlines() if ln.startswith("- [ ] DEL-01")]
    assert "проверить" not in item, item
    assert item.endswith("retention_days ограничен 7-365"), item


def test_restated_and_covered_obligation_rides_the_scenario_item() -> None:
    """`covered_by` + `restates`: текст едет в пункт сценария, без своего.

    Решение владельца: отдельного чекбокса не заводится. Иначе один и тот
    же результат получил бы два носителя состояния, а §I11 переносит
    отметку по тексту пункта — расхождение между ними было бы молчаливым.
    """
    source = DT_RESTATES_MD.replace(
        "    restates: DEL-01\n",
        "    restates: DEL-01\n    covered_by: BEH-02\n",
    )
    rendered = _render_restates(source)

    own = [ln for ln in rendered.splitlines() if ln.startswith("- [ ] DEL-12")]
    assert own == [], own
    (beh_item,) = [
        ln for ln in rendered.splitlines() if ln.startswith("- [ ] реализовать BEH-02")
    ]
    assert "DEL-12" in beh_item and "проверить" in beh_item, beh_item
    assert "DEL-01" in beh_item and "TASK-001" in beh_item, beh_item


def test_multiline_statement_refusal_names_its_real_cause() -> None:
    """Диагностика последнего рубежа: отказ обязан назвать причину.

    Многострочный `statement` отвергает гвард, поэтому до моста такая
    запись в бою не доходит. Но пост-условие остаётся последним рубежом, и
    его прежнее сообщение — «результат встречается в чек-листе 0 раз» —
    было ЛОЖНЫМ: пункт отрендерен целиком, просто занял две физические
    строки. Неверный диагноз стоит отладочной сессии тому, кто однажды
    сюда дойдёт.
    """
    task = decomposition_guard.DtTask(
        dt_id="DT-01",
        title="Ядро",
        type="implement",
        owner="dev",
        scenarios=("BEH-01",),
        depends_on=(),
        delivered_by=(),
        parallel_group="core",
        delivers=(
            decomposition_guard.Deliverable(
                id="DEL-01",
                kind="capability",
                statement="первая строка\nвторая строка",
                sources=("acceptance#AC-07",),
                covered_by=None,
            ),
        ),
    )
    # Форма РЕНДЕРА: пункт ещё один элемент списка, и перевод строки
    # внутри него делает элемент неопознаваемым как чекбокс целиком.
    # После сериализации форма другая — строка режется, и срабатывает
    # вторая ветка; обе достижимы, поэтому проверяются обе.
    rendered_block = [
        "### TASK-001: Ядро",
        "Source: b/30-decomposition.md#DT-01",
        "**Delivers:** DEL-01",
        "",
        "**Checklist:**",
        "- [ ] DEL-01 (capability): первая строка\nвторая строка",
    ]
    with pytest.raises(RuntimeError, match="spans several lines"):
        task_bridge._assert_delivers_projected(task, rendered_block)

    serialized = "\n".join(rendered_block)
    with pytest.raises(RuntimeError, match="spans several lines"):
        task_bridge._assert_delivers_after_carry([task], serialized)


# --- Успешной доставки нет (NSD): замена отклонённой первой доставки ------
#
# Спека 2026-09-28 (rev 3.2). Живой случай: владелец закрыл tasks-PR первой
# доставки (#373) без мержа ради подрезки очереди. Пост-состояние, в
# котором ход застаёт воркстрим: спеки `spec/<ws>-tasks.md` НЕТ ни в base,
# ни в дереве (PR не вмержен). Дефолтный `_SupersedeOps` отвечает, что
# спека v1 в base есть, — это не то пост-состояние, поэтому у NSD свой стаб.

_V1_PR = 373
_OWNER = "andrei-shtanakov"
_OWNER_CLOSURE = {
    "state": "CLOSED",
    "closed_by": _OWNER,
    "closed_at": "2026-09-23T09:44:23Z",
    "head_deleted_first": False,
}
_NSD_WORD = (
    "the §I8 comparison was not performed (comparison: unavailable): there is no "
    "previous successful delivery"
)
_EVIDENCE_REL = "workstreams/WS-alpha-7/evidence/s8-gate-verdicts.jsonl"


class _NsdOps(_ReplaceOps):
    """Спеки в base нет; PR v1 закрыт владельцем (порядок #373).

    `spec_in_base` — ответ строгого чтения спеки в base (None — доказанно
    нет); `base_read_fails` — чтение упало. `failing_prs` — `pr_facts`
    этих номеров бросает, как `RealOps` на упавшем `gh`.
    """

    def __init__(
        self,
        *,
        v1_state="CLOSED",
        spec_in_base=None,
        base_read_fails=False,
        failing_prs=(),
        closure=None,
        facts_by_pr=None,
        branch_prs=None,
        **kw,
    ):
        super().__init__(
            facts_by_pr={_V1_PR: {"state": v1_state}, **(facts_by_pr or {})},
            branch_prs={_REPLACED_BRANCH: None, **(branch_prs or {})},
            **kw,
        )
        self.spec_in_base = spec_in_base
        self.base_read_fails = base_read_fails
        self.failing_prs = set(failing_prs)
        self.closure = dict(_OWNER_CLOSURE) if closure is None else closure

    def pr_facts(self, repo_slug, pr):
        if pr in self.failing_prs:
            self.calls.append(("pr_facts", pr))
            raise subprocess.CalledProcessError(1, ["gh", "pr", "view"])
        return super().pr_facts(repo_slug, pr)

    def show_file(self, target_dir, ref, path):
        self.calls.append(("show_file", ref, path))
        if path == _SPEC_REL:
            return self.spec_in_base
        return _bundle_from_tree(target_dir, path)

    def show_file_for_carry(self, target_dir, ref, path):
        self.calls.append(("show_file_for_carry", ref, path))
        if self.base_read_fails:
            raise RuntimeError(f"show_file_for_carry: {ref}: boom")
        return self.spec_in_base if path == _SPEC_REL else None


def _nsd_state(tmp_path, monkeypatch, **v1):
    """v1 `completed` с PR #373; спеки нет ни в base, ни в дереве."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    (Path(state.target_dir) / _SPEC_REL).unlink()
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": _V1_PR,
        "anchor": "АНКЕР-v1",
        "content_anchor": tb._content_anchor(state.target_dir, state.bundle_dir, None),
        **v1,
    }
    rs.save(state)
    return state


def _v1_replacement(n=2, status="abandoned", **over) -> dict:
    """Запись ревизии-замены v1 (форма §4.2 спеки)."""
    op = {
        "status": status,
        "revision": n,
        "branch": f"spec/WS-alpha-7-tasks-v{n}",
        "base_sha": "base-sha-1",
        "head_sha": None,
        "tasks_version": 1,
        "supersedes": None,
        "nsd": True,
        "dag_source": "none",
        "replaces_revision": 1,
        "replaces_pr": _V1_PR,
        "replaces_branch": None,
        "replacement_reason": "очередь неисполненных спек растёт",
        "replaces_closed_by": _OWNER,
        "replaces_closed_at": "2026-09-23T09:44:23Z",
    }
    if status == "abandoned":
        op["reason"] = "base сдвинулся, открытого PR нет"
    op.update(over)
    return op


def _seed_ops(state, **ops) -> None:
    from governance import run_state as rs

    state.ops.update(ops)
    rs.save(state)


def _spec_version(state) -> int:
    meta, _ = split_frontmatter(
        (Path(state.target_dir) / _SPEC_REL).read_text(encoding="utf-8")
    )
    return meta["version"]


def _assert_nsd_delivery(state, ops, out, n: int) -> dict:
    """Общая часть исхода NSD-доставки: поля, слово §I8, S8 в PR."""
    from governance import run_state as rs

    saved = rs.load("r-recon").ops[f"tasks-deliver-v{n}"]
    assert saved["status"] == "completed"
    assert saved["supersedes"] is None
    assert saved["tasks_version"] == 1
    assert saved["nsd"] is True
    assert saved["dag_source"] == "none"
    assert saved["comparison"] == "unavailable"
    assert _spec_version(state) == 1
    # Прежней доставки в base нет — переносить нечего, пина нет (#467).
    meta, _ = split_frontmatter(
        (Path(state.target_dir) / _SPEC_REL).read_text(encoding="utf-8")
    )
    assert "upstream_hashes" not in meta
    assert _NSD_WORD in out
    commits = [c for c in ops.calls if c[0] == "commit_paths"]
    assert commits and _EVIDENCE_REL in commits[-1][1]
    assert "S8 verdicts" in ops.pr_body
    assert not any(c[0] == "close_pr" for c in ops.calls)
    return saved


def test_nsd_carried_obligation_delivers_with_no_successful_delivery(
    tmp_path, monkeypatch, capsys
):
    """Ревизия-замена v1 брошена → следующий `--supersede` доставляет в NSD.

    Предикат вычисляется из ЛЕДЖЕРА, а не из хода: единственная доставка
    (v1) отозвана неразряженной записью, значит успешной доставки нет, и
    прежний отказ «доставок ещё не было» был бы тупиком."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(state, **{"tasks-deliver-v2": _v1_replacement()})
    v1_before = dict(rs.load("r-recon").ops["tasks-deliver"])
    ops = _NsdOps(prs=[_MERGED_PR])
    capsys.readouterr()

    result = tb.deliver_superseded(state, ops)

    assert result == tb.SupersedeResult("delivered", 77)
    saved = _assert_nsd_delivery(state, ops, capsys.readouterr().out, 3)
    # Перенятое обязательство несёт факты закрытия (§4.4).
    assert saved["replaces_revision"] == 1
    assert saved["replaces_pr"] == _V1_PR
    assert saved["replaces_branch"] is None
    assert saved["replaces_closed_by"] == _OWNER
    assert saved["replaces_closed_at"] == "2026-09-23T09:44:23Z"
    assert rs.load("r-recon").ops["tasks-deliver"] == v1_before


def test_nsd_refuses_when_spec_is_in_base(tmp_path, monkeypatch):
    """Спека в base есть, а доставки в леджере нет — расхождение, отказ.

    Без проверки `supersedes: null` затёр бы доставленную спеку без
    переноса §I11."""
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(state, **{"tasks-deliver-v2": _v1_replacement()})
    before = _ledger_bytes()
    ops = _NsdOps(prs=[_MERGED_PR], spec_in_base=_spec_text("decomposition"))

    with pytest.raises(RuntimeError, match="the ledger and base diverge"):
        tb.deliver_superseded(state, ops)

    assert _effects(ops) == []
    assert _ledger_bytes() == before
    assert ("show_file_for_carry", "base-sha-1", _SPEC_REL) in ops.calls


def test_nsd_refuses_when_base_read_fails(tmp_path, monkeypatch):
    """Упавшее чтение base — отказ, а не «спеки нет»."""
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(state, **{"tasks-deliver-v2": _v1_replacement()})
    before = _ledger_bytes()
    ops = _NsdOps(prs=[_MERGED_PR], base_read_fails=True)

    with pytest.raises(RuntimeError, match="boom") as exc:
        tb.deliver_superseded(state, ops)

    assert "спеки в base нет" not in str(exc.value)
    assert _effects(ops) == []
    assert _ledger_bytes() == before


def test_nsd_refuses_without_s8_verdicts_before_effects(tmp_path, monkeypatch):
    """Ревизия из NSD первой дойдёт до base и обязана нести evidence."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(state, **{"tasks-deliver-v2": _v1_replacement()})
    (rs.run_dir(state.run_id) / "s8-gate-verdicts.jsonl").unlink()
    before = _ledger_bytes()
    ops = _NsdOps(prs=[_MERGED_PR])

    with pytest.raises(RuntimeError, match="S8 verdicts"):
        tb.deliver_superseded(state, ops)

    assert _effects(ops) == []
    assert _ledger_bytes() == before


def test_nsd_needs_a_completed_delivery_empty_ledger_keeps_old_refusal(
    tmp_path, monkeypatch
):
    """П.1 предиката: пустой леджер — прежний отказ, NSD не включается."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    del state.ops["tasks-deliver"]
    rs.save(state)
    ops = _NsdOps(prs=[_MERGED_PR])

    with pytest.raises(RuntimeError, match="there have been no deliveries yet"):
        tb.deliver_superseded(state, ops)
    assert _effects(ops) == []


def test_nsd_is_off_while_first_delivery_is_started(tmp_path, monkeypatch):
    """П.1 предиката: `tasks-deliver: started` разбирает `deliver_for_run`.

    Все завершённые записи отозваны (v2 заменяется этим вызовом), но у
    первой доставки мог быть создан PR `spec/<ws>-tasks` — NSD открыл бы
    рядом `spec/<ws>-tasks-v3`. Отказ прежний."""
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch, status="started", pr=None)
    _seed_ops(
        state,
        **{
            "tasks-deliver-v2": {
                "status": "completed",
                "revision": 2,
                "pr": 409,
                "branch": "spec/WS-alpha-7-tasks-v2",
                "head_sha": "h2",
                "base_sha": "base-sha-1",
                "supersedes": 1,
            }
        },
    )
    ops = _NsdOps(prs=[_MERGED_PR], facts_by_pr={409: {"state": "CLOSED"}})
    before = _ledger_bytes()

    with pytest.raises(RuntimeError, match="there have been no deliveries yet"):
        tb.deliver_superseded(state, ops, replace=tb.Replacement(2, "PR v2 отклонён"))
    assert _effects(ops) == []
    assert _ledger_bytes() == before


def test_nsd_closed_replacement_pr_is_replaced_again_in_nsd(
    tmp_path, monkeypatch, capsys
):
    """PR ревизии-замены тоже закрыт владельцем → `--replace-revision M`.

    Цепочка: v1 отозвана v2, v2 заменяется этим вызовом — успешной
    доставки снова нет, и ревизия 3 доставляется в NSD."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(
        state,
        **{
            "tasks-deliver-v2": _v1_replacement(
                status="completed",
                pr=409,
                head_sha="h2",
            )
        },
    )
    ops = _NsdOps(prs=[_MERGED_PR], facts_by_pr={409: {"state": "CLOSED"}})
    capsys.readouterr()

    result = tb.deliver_superseded(
        state, ops, replace=tb.Replacement(2, "PR v2 тоже отклонён")
    )

    assert result == tb.SupersedeResult("delivered", 77)
    saved = _assert_nsd_delivery(state, ops, capsys.readouterr().out, 3)
    assert saved["replaces_revision"] == 2
    assert saved["replaces_pr"] == 409
    assert rs.load("r-recon").ops["tasks-deliver-v2"]["status"] == "completed"


def test_nsd_resume_of_started_revision_passes_s8(tmp_path, monkeypatch):
    """Повтор при `started` NSD-ревизии (путь `continue`) передаёт S8.

    Путь возобновления сам зовёт `deliver` и до предиката не доходит —
    признак NSD читается из намерения (`nsd: true`)."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(
        state,
        **{
            "tasks-deliver-v2": _v1_replacement(
                status="started",
                prospective_anchor=tb._prospective_anchor(
                    state.target_dir, state.bundle_dir, None
                ),
                content_anchor="К",
                tasks_blob=None,
                comparison="unavailable",
                dag=[[f, list(u)] for f, u in tb._BUNDLE_DAG],
                expected_generated_at="2026-09-28T10:00:00+00:00",
            )
        },
    )
    ops = _NsdOps(prs=[_MERGED_PR])

    result = tb.deliver_superseded(state, ops)

    assert result == tb.SupersedeResult("delivered", 77)
    assert "tasks-deliver-v3" not in rs.load("r-recon").ops
    commits = [c for c in ops.calls if c[0] == "commit_paths"]
    assert commits and _EVIDENCE_REL in commits[-1][1]
    assert _spec_version(state) == 1


def test_nsd_resume_without_s8_refuses_before_effects(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(
        state,
        **{
            "tasks-deliver-v2": _v1_replacement(
                status="started",
                prospective_anchor=tb._prospective_anchor(
                    state.target_dir, state.bundle_dir, None
                ),
                dag=[[f, list(u)] for f, u in tb._BUNDLE_DAG],
                expected_generated_at="2026-09-28T10:00:00+00:00",
            )
        },
    )
    (rs.run_dir(state.run_id) / "s8-gate-verdicts.jsonl").unlink()
    before = _ledger_bytes()
    ops = _NsdOps(prs=[_MERGED_PR])

    with pytest.raises(RuntimeError, match="S8 verdicts"):
        tb.deliver_superseded(state, ops)
    assert _effects(ops) == []
    assert _ledger_bytes() == before


# --- Ход N = 1: `--supersede --replace-revision 1 --reason …` (§4) --------

_QUEUE_REASON = "очередь неисполненных спек растёт быстрее, чем исполняется"


def _replace_v1(owner_confirm=False, reason=_QUEUE_REASON):
    from governance import task_bridge as tb

    return tb.Replacement(1, reason, owner_confirm)


def _refuses_without_effect(state, ops, match, replace=None):
    """Отказ хода: текст правила, ни одного эффекта, run.json побайтово."""
    from governance import task_bridge as tb

    before = _ledger_bytes()
    with pytest.raises(RuntimeError, match=match) as exc:
        tb.deliver_superseded(state, ops, replace=replace or _replace_v1())
    assert _effects(ops) == []
    assert _ledger_bytes() == before
    return str(exc.value)


def test_replace_v1_closed_by_owner_delivers_in_nsd(tmp_path, monkeypatch, capsys):
    """ОСНОВНОЙ СЦЕНАРИЙ (#373-подобный): владелец закрыл PR первой
    доставки ради подрезки очереди; причина задана → ревизия-замена с
    полями §4.2, доставка в NSD, v1 побайтово прежняя.

    Порядок #373 (закрыл владелец, ветку удалил позже) гейт Q-1 пропускает
    без `--owner-confirm`."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    v1_before = dict(rs.load("r-recon").ops["tasks-deliver"])
    ops = _NsdOps(prs=[_MERGED_PR])
    capsys.readouterr()

    result = tb.deliver_superseded(state, ops, replace=_replace_v1())

    assert result == tb.SupersedeResult("delivered", 77)
    saved = _assert_nsd_delivery(state, ops, capsys.readouterr().out, 2)
    assert {
        k: saved[k]
        for k in (
            "replaces_revision",
            "replaces_pr",
            "replaces_branch",
            "replacement_reason",
            "replaces_closed_by",
            "replaces_closed_at",
        )
    } == {
        "replaces_revision": 1,
        "replaces_pr": _V1_PR,
        "replaces_branch": None,
        "replacement_reason": _QUEUE_REASON,
        "replaces_closed_by": _OWNER,
        "replaces_closed_at": "2026-09-23T09:44:23Z",
    }
    assert "replacement_confirmed_by" not in saved
    assert rs.load("r-recon").ops["tasks-deliver"] == v1_before
    # Ветки у v1 нет — удалять нечего.
    assert not any(c[0].startswith("delete_") for c in ops.calls)


def test_replace_v1_merged_refuses_with_supersede_hint(tmp_path, monkeypatch):
    """Вмерженная первая доставка не заменяется — чинится `--supersede`."""
    state = _nsd_state(tmp_path, monkeypatch)
    text = _refuses_without_effect(
        state,
        _NsdOps(prs=[_MERGED_PR], v1_state="MERGED"),
        "is merged",
    )
    assert "--supersede" in text
    assert "N ≥ 2" not in text


def test_replace_v1_open_refuses_with_manual_exit(tmp_path, monkeypatch):
    """Открытый PR v1 механикой не закрывается: ручной выход оператора."""
    state = _nsd_state(tmp_path, monkeypatch)
    text = _refuses_without_effect(
        state,
        _NsdOps(prs=[_MERGED_PR], v1_state="OPEN"),
        "Close the PR yourself, with an explanation, and repeat",
    )
    assert "head_sha" not in text


def test_replace_v1_pr_facts_failure_is_a_diagnosis_not_a_traceback(
    tmp_path, monkeypatch
):
    state = _nsd_state(tmp_path, monkeypatch)
    text = _refuses_without_effect(
        state,
        _NsdOps(prs=[_MERGED_PR], failing_prs=[_V1_PR]),
        f"PR #{_V1_PR}",
    )
    assert "the facts" in text


@pytest.mark.parametrize("status", ["started", "abandoned", "completed"])
def test_replace_v1_repeat_pr_facts_failure_is_a_diagnosis(
    status, tmp_path, monkeypatch
):
    """Путь повтора: замена уже начата, `pr_facts` PR v1 падает — отказ
    с диагностикой, а не трейсбек (ревью #455: обёртка была только на
    первом заходе, а `_check_v1_after_replacement` стоит раньше)."""
    state = _nsd_state(tmp_path, monkeypatch)
    extra = {"pr": 77} if status == "completed" else {}
    _seed_ops(
        state,
        **{
            "tasks-deliver-v2": _v1_replacement(
                status=status,
                **extra,
            )
        },
    )
    text = _refuses_without_effect(
        state,
        _NsdOps(prs=[_MERGED_PR], failing_prs=[_V1_PR]),
        f"PR #{_V1_PR}",
    )
    assert "the facts" in text


def test_replace_v1_without_pr_is_missing_pr(tmp_path, monkeypatch):
    state = _nsd_state(tmp_path, monkeypatch, pr=None)
    _refuses_without_effect(
        state,
        _NsdOps(prs=[_MERGED_PR]),
        "without a PR number",
    )


def test_replace_v1_refuses_unfinished_first_delivery(tmp_path, monkeypatch):
    state = _nsd_state(tmp_path, monkeypatch, status="started")
    _refuses_without_effect(
        state,
        _NsdOps(prs=[_MERGED_PR]),
        "the first delivery",
    )


@pytest.mark.parametrize(
    "closure",
    [None, {**_OWNER_CLOSURE, "state": "OPEN"}],
    ids=["reopened-or-empty", "state-moved"],
)
def test_replace_v1_unknown_closure_fails_closed(closure, tmp_path, monkeypatch):
    """Последний timeline — `ReopenedEvent` / пусто / запрос упал → отказ."""
    state = _nsd_state(tmp_path, monkeypatch)
    ops = _NsdOps(prs=[_MERGED_PR])
    ops.closure = closure
    _refuses_without_effect(state, ops, "fail-closed")


@pytest.mark.parametrize(
    "closure",
    [
        {**_OWNER_CLOSURE, "closed_by": "ai-prosto"},
        {**_OWNER_CLOSURE, "head_deleted_first": True},
    ],
    ids=["closed-by-agent", "closed-by-branch-deletion"],
)
def test_replace_v1_gate_refuses_mechanical_closing(closure, tmp_path, monkeypatch):
    """Q-1(а): закрыл агент либо закрытию предшествует удаление ветки."""
    state = _nsd_state(tmp_path, monkeypatch)
    ops = _NsdOps(prs=[_MERGED_PR], closure=closure)
    _refuses_without_effect(state, ops, "--owner-confirm")


@pytest.mark.parametrize(
    "closure",
    [
        {**_OWNER_CLOSURE, "closed_by": "ai-prosto"},
        {**_OWNER_CLOSURE, "head_deleted_first": True},
    ],
    ids=["closed-by-agent", "closed-by-branch-deletion"],
)
def test_replace_v1_owner_confirm_passes_the_gate_and_is_recorded(
    closure, tmp_path, monkeypatch
):
    """`--owner-confirm` из-под не-агентской учётки — ход проходит, в журнал
    ложится «закрыл X, замену подтвердил Y»."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    ops = _NsdOps(prs=[_MERGED_PR], closure=closure)

    result = tb.deliver_superseded(state, ops, replace=_replace_v1(owner_confirm=True))

    assert result.kind == "delivered"
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["replacement_confirmed_by"] == _OWNER
    assert saved["replaces_closed_by"] == closure["closed_by"]


def test_replace_v1_owner_confirm_without_tripped_gate_only_records(
    tmp_path, monkeypatch
):
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    ops = _NsdOps(prs=[_MERGED_PR])

    assert (
        tb.deliver_superseded(state, ops, replace=_replace_v1(owner_confirm=True)).kind
        == "delivered"
    )
    saved = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert saved["replacement_confirmed_by"] == _OWNER


def test_replace_v1_owner_confirm_under_agent_account_refuses(tmp_path, monkeypatch):
    state = _nsd_state(tmp_path, monkeypatch)
    ops = _NsdOps(
        prs=[_MERGED_PR],
        closure={**_OWNER_CLOSURE, "closed_by": "ai-prosto"},
    )
    ops.caller = "ai-prosto"
    _refuses_without_effect(
        state,
        ops,
        "account",
        replace=_replace_v1(owner_confirm=True),
    )


def test_replace_v1_owner_confirm_with_unknown_caller_refuses(tmp_path, monkeypatch):
    state = _nsd_state(tmp_path, monkeypatch)
    ops = _NsdOps(prs=[_MERGED_PR])
    ops.caller = None
    _refuses_without_effect(
        state,
        ops,
        "fail-closed",
        replace=_replace_v1(owner_confirm=True),
    )


@pytest.mark.parametrize("owner_confirm", [False, True])
def test_replace_v1_unknown_agent_account_fails_closed(
    owner_confirm, tmp_path, monkeypatch
):
    """Учётку агента не определить (профиля нет / `gh api user` упал)."""
    state = _nsd_state(tmp_path, monkeypatch)
    ops = _NsdOps(prs=[_MERGED_PR])
    ops.agent = None
    _refuses_without_effect(
        state,
        ops,
        "agent account",
        replace=_replace_v1(owner_confirm),
    )


def test_replace_v1_repeat_while_replacement_started_continues_it(
    tmp_path, monkeypatch
):
    """Повтор при `started` ревизии-замене доигрывает её: новой нет, S8
    передан в `deliver`, гейт Q-1 повтора не держит (намерение durable)."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(
        state,
        **{
            "tasks-deliver-v2": _v1_replacement(
                status="started",
                prospective_anchor=tb._prospective_anchor(
                    state.target_dir, state.bundle_dir, None
                ),
                dag=[[f, list(u)] for f, u in tb._BUNDLE_DAG],
                expected_generated_at="2026-09-28T10:00:00+00:00",
                replaces_closed_by="ai-prosto",
                replacement_confirmed_by=_OWNER,
            )
        },
    )
    ops = _NsdOps(
        prs=[_MERGED_PR],
        closure={**_OWNER_CLOSURE, "closed_by": "ai-prosto"},
    )

    result = tb.deliver_superseded(state, ops, replace=_replace_v1())

    assert result == tb.SupersedeResult("delivered", 77)
    saved = rs.load("r-recon").ops
    assert "tasks-deliver-v3" not in saved
    assert saved["tasks-deliver-v2"]["status"] == "completed"
    commits = [c for c in ops.calls if c[0] == "commit_paths"]
    assert commits and _EVIDENCE_REL in commits[-1][1]


@pytest.mark.parametrize("m_state", ["OPEN", "MERGED"])
def test_replace_v1_repeat_after_live_replacement_explains(
    m_state, tmp_path, monkeypatch, capsys
):
    """Замена v1 уже записана и жива — объяснение, новой ревизии нет."""
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(
        state,
        **{
            "tasks-deliver-v2": _v1_replacement(
                status="completed",
                pr=409,
                head_sha="h2",
            )
        },
    )
    ops = _NsdOps(prs=[_MERGED_PR], facts_by_pr={409: {"state": m_state}})
    before = _ledger_bytes()
    capsys.readouterr()

    result = tb.deliver_superseded(state, ops, replace=_replace_v1())

    assert result == tb.SupersedeResult("returned", 409)
    assert (
        "the first delivery is already replaced by revision 2 (PR #409)"
        in capsys.readouterr().out
    )
    assert _effects(ops) == []
    assert _ledger_bytes() == before


def test_replace_v1_repeat_after_closed_replacement_names_its_revision(
    tmp_path, monkeypatch
):
    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(
        state,
        **{
            "tasks-deliver-v2": _v1_replacement(
                status="completed",
                pr=409,
                head_sha="h2",
            )
        },
    )
    ops = _NsdOps(prs=[_MERGED_PR], facts_by_pr={409: {"state": "CLOSED"}})
    _refuses_without_effect(state, ops, "--replace-revision 2")


def test_replace_v1_repeat_after_abandoned_replacement_continues_obligation(
    tmp_path, monkeypatch
):
    """Брошенная M — продолжение: следующая ревизия несёт замену v1."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(state, **{"tasks-deliver-v2": _v1_replacement()})
    ops = _NsdOps(prs=[_MERGED_PR])

    assert tb.deliver_superseded(state, ops, replace=_replace_v1()).kind == "delivered"
    saved = rs.load("r-recon").ops["tasks-deliver-v3"]
    assert saved["replaces_revision"] == 1
    assert saved["replaces_pr"] == _V1_PR
    assert saved["supersedes"] is None


def test_replace_v1_refuses_when_v1_is_not_the_last(tmp_path, monkeypatch):
    """«Замена середины истории» — прежнее правило, теперь и для N = 1."""
    state = _replace_state(tmp_path, monkeypatch)
    text = _refuses_without_effect(
        state,
        _ReplaceOps(prs=[_MERGED_PR]),
        "is not the last",
    )
    assert "N ≥ 2" not in text


def test_cli_replace_v1_requires_reason_named_by_the_new_rule(capsys):
    """Без непустой причины — отказ CLI текстом правила N = 1."""
    from governance import task_bridge as tb

    for argv in (
        ["--supersede", "--replace-revision", "1"],
        ["--supersede", "--replace-revision", "1", "--reason", "  "],
    ):
        with pytest.raises(SystemExit) as exc:
            tb.main(["--run-id", "r", *argv])
        assert exc.value.code == 2
        assert "rejecting the first delivery" in capsys.readouterr().err


def test_cli_owner_confirm_only_with_replace_of_v1(capsys):
    from governance import task_bridge as tb

    for argv in (
        ["--supersede", "--owner-confirm"],
        ["--supersede", "--replace-revision", "3", "--reason", "р", "--owner-confirm"],
    ):
        with pytest.raises(SystemExit) as exc:
            tb.main(["--run-id", "r", *argv])
        assert exc.value.code == 2
        assert (
            "--owner-confirm makes sense only with --replace-revision 1"
            in capsys.readouterr().err
        )


def test_cli_owner_confirm_reaches_implementation(tmp_path, monkeypatch):
    from governance import run_state as rs
    from governance import task_bridge as tb

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    _recon_state(tmp_path, monkeypatch)
    called = {}

    def _fake(s, o, legacy_bundle=None, replace=None):
        called["replace"] = replace
        return tb.SupersedeResult("delivered", 77)

    monkeypatch.setattr(tb, "deliver_superseded", _fake)
    monkeypatch.setattr(tb, "RealOps", lambda: object())
    assert (
        tb.main(
            [
                "--run-id",
                "r-recon",
                "--supersede",
                "--replace-revision",
                "1",
                "--reason",
                "очередь",
                "--owner-confirm",
            ]
        )
        == 0
    )
    assert called["replace"] == tb.Replacement(1, "очередь", True)


def test_v1_reopened_inside_the_call_is_not_closed_by_the_mechanics(
    tmp_path, monkeypatch
):
    """Окно «намерение записано → PR v1 переоткрыт»: шаг закрытия видит
    OPEN и называет ручной выход правила N = 1, а не «нет head_sha»."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)

    class _ReopenedAfterIntent(_NsdOps):
        def pr_facts(self, repo_slug, pr):
            if pr == _V1_PR and "tasks-deliver-v2" in state.ops:
                self.calls.append(("pr_facts", pr))
                return {"state": "OPEN", "headRefOid": "чужой"}
            return super().pr_facts(repo_slug, pr)

    ops = _ReopenedAfterIntent(prs=[_MERGED_PR])

    with pytest.raises(RuntimeError, match="Close the PR yourself") as exc:
        tb.deliver_superseded(state, ops, replace=_replace_v1())

    assert "of the first delivery" in str(exc.value)
    assert "has no head_sha" not in str(exc.value)
    assert _effects(ops) == []
    assert rs.load("r-recon").ops["tasks-deliver-v2"]["status"] == "started"


# --- Гонка с переоткрытием (§5) -------------------------------------------


def _started_nsd_revision(state, n=2, **over) -> dict:
    from governance import task_bridge as tb

    return _v1_replacement(
        n=n,
        status="started",
        prospective_anchor=tb._prospective_anchor(
            state.target_dir, state.bundle_dir, None
        ),
        dag=[[f, list(u)] for f, u in tb._BUNDLE_DAG],
        expected_generated_at="2026-09-28T10:00:00+00:00",
        **over,
    )


#: Спека вмерженной первой доставки: якорь decomposition, `version: 1`.
_V1_SPEC_IN_BASE = _spec_text("decomposition").replace(
    "spec_stage: tasks\n", "spec_stage: tasks\nversion: 1\n"
)


def _v1_merged_base(state) -> None:
    """PR v1 вмержен: спека v1 лежит в base (и в дереве после pull)."""
    path = Path(state.target_dir) / _SPEC_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_V1_SPEC_IN_BASE, encoding="utf-8")


def test_supersede_refuses_when_v1_reopened_after_replacement(tmp_path, monkeypatch):
    """M `completed` с открытым PR, а PR v1 переоткрыт — отказ, а не
    `returned M`: на одну спеку два открытых предложения."""
    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(
        state,
        **{
            "tasks-deliver-v2": _v1_replacement(
                status="completed",
                pr=409,
                head_sha="h2",
            )
        },
    )
    ops = _NsdOps(
        prs=[_MERGED_PR],
        v1_state="OPEN",
        facts_by_pr={409: {"state": "OPEN", "headRefOid": "h2"}},
        branch_prs={"spec/WS-alpha-7-tasks-v2": 409},
    )
    text = _refuses_without_effect(
        state,
        ops,
        "reopened after the replacement by revision 2",
        replace=None,
    )
    assert "PR #373" in text


def test_supersede_refuses_when_v1_reopened_while_replacement_started(
    tmp_path, monkeypatch
):
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(state, **{"tasks-deliver-v2": _started_nsd_revision(state)})
    ops = _NsdOps(prs=[_MERGED_PR], v1_state="OPEN")
    before = _ledger_bytes()

    with pytest.raises(RuntimeError, match="reopened after the replacement"):
        tb.deliver_superseded(state, ops)
    assert _effects(ops) == []
    assert _ledger_bytes() == before


def test_v1_merged_after_replacement_with_started_m_names_the_procedure(
    tmp_path, monkeypatch
):
    """v1 вмержен, M `started` — отказ с процедурой; ПОСЛЕ её выполнения
    (`--abandon-revision M`) следующий ход проходит обычным переизданием
    от v1: брошенная M проверку не держит."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch, content_anchor="СОДЕРЖАНИЕ-ДО")
    _v1_merged_base(state)
    _seed_ops(state, **{"tasks-deliver-v2": _started_nsd_revision(state)})
    ops = _NsdOps(
        prs=[_MERGED_PR],
        v1_state="MERGED",
        spec_in_base=_V1_SPEC_IN_BASE,
    )
    before = _ledger_bytes()

    with pytest.raises(RuntimeError, match="--abandon-revision 2") as exc:
        tb.deliver_superseded(state, ops)
    assert "add/add" in str(exc.value)
    assert _effects(ops) == []
    assert _ledger_bytes() == before

    tb._abandon_revision(state, 2, "v1 вмержен после замены")
    ops = _NsdOps(
        prs=[_MERGED_PR],
        v1_state="MERGED",
        spec_in_base=_V1_SPEC_IN_BASE,
    )
    result = tb.deliver_superseded(state, ops)

    assert result == tb.SupersedeResult("delivered", 77)
    saved = rs.load("r-recon").ops["tasks-deliver-v3"]
    assert saved["supersedes"] == 1
    assert "nsd" not in saved
    assert "replaces_revision" not in saved


def test_v1_merged_after_replacement_with_open_m_names_the_procedure(
    tmp_path, monkeypatch
):
    """v1 вмержен, PR M открыт — отказ с процедурой «закройте PR M, затем
    --replace-revision M»; после неё ход проходит (M с закрытым PR проверку
    не держит), и переиздание идёт от v1."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch, content_anchor="СОДЕРЖАНИЕ-ДО")
    _v1_merged_base(state)
    _seed_ops(
        state,
        **{
            "tasks-deliver-v2": _v1_replacement(
                status="completed",
                pr=409,
                head_sha="h2",
            )
        },
    )

    def _ops(m_state):
        return _NsdOps(
            prs=[_MERGED_PR],
            v1_state="MERGED",
            spec_in_base=_V1_SPEC_IN_BASE,
            facts_by_pr={409: {"state": m_state, "headRefOid": "h2"}},
            branch_prs={"spec/WS-alpha-7-tasks-v2": 409},
        )

    ops = _ops("OPEN")
    before = _ledger_bytes()
    with pytest.raises(RuntimeError, match="--replace-revision 2") as exc:
        tb.deliver_superseded(state, ops)
    assert "PR #409" in str(exc.value)
    assert _effects(ops) == []
    assert _ledger_bytes() == before

    result = tb.deliver_superseded(
        state,
        _ops("CLOSED"),
        replace=tb.Replacement(2, "M закрыта: v1 вмержен"),
    )

    assert result == tb.SupersedeResult("delivered", 77)
    saved = rs.load("r-recon").ops["tasks-deliver-v3"]
    assert saved["supersedes"] == 1
    assert saved["replaces_revision"] == 2
    assert saved["tasks_version"] == 2


def _deliver_for_run_after_replacement(state, ops, capsys):
    from governance import task_bridge as tb

    capsys.readouterr()
    try:
        result: object = tb.deliver_for_run(state, ops)
    except RuntimeError as exc:
        result = exc
    out = capsys.readouterr().out
    assert f"delivered: PR #{_V1_PR}" not in out
    assert result != _V1_PR
    return result, out


@pytest.mark.parametrize("m_state", ["OPEN", "MERGED"])
def test_deliver_for_run_after_v1_replacement_returns_the_replacement(
    m_state, tmp_path, monkeypatch, capsys
):
    """`deliver_for_run` (и `spec-loop`) после замены v1: закрытый PR v1 не
    возвращается — возвращается PR M со строкой о замене, RC 0."""
    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(
        state,
        **{
            "tasks-deliver-v2": _v1_replacement(
                status="completed",
                pr=409,
                head_sha="h2",
            )
        },
    )
    ops = _NsdOps(prs=[_MERGED_PR], facts_by_pr={409: {"state": m_state}})
    before = _ledger_bytes()

    result, out = _deliver_for_run_after_replacement(state, ops, capsys)

    assert result == 409
    assert "the first delivery was replaced by revision 2" in out
    assert _effects(ops) == []
    assert _ledger_bytes() == before


@pytest.mark.parametrize(
    "seed, m_state, needle",
    [
        ("started", None, "finish it with --supersede"),
        ("abandoned", None, "finish it with --supersede"),
        ("completed", "CLOSED", "--replace-revision 2"),
        ("completed-v1-reopened", "OPEN", "reopened after the replacement"),
    ],
    ids=["m-started", "m-abandoned", "m-pr-closed", "v1-reopened"],
)
def test_deliver_for_run_after_v1_replacement_refusals(
    seed, m_state, needle, tmp_path, monkeypatch, capsys
):
    state = _nsd_state(tmp_path, monkeypatch)
    if seed == "started":
        op = _started_nsd_revision(state)
    elif seed == "abandoned":
        op = _v1_replacement()
    else:
        op = _v1_replacement(status="completed", pr=409, head_sha="h2")
    _seed_ops(state, **{"tasks-deliver-v2": op})
    ops = _NsdOps(
        prs=[_MERGED_PR],
        v1_state="OPEN" if seed == "completed-v1-reopened" else "CLOSED",
        facts_by_pr={409: {"state": m_state}} if m_state else None,
    )
    before = _ledger_bytes()

    result, _ = _deliver_for_run_after_replacement(state, ops, capsys)

    assert isinstance(result, RuntimeError) and needle in str(result)
    assert _effects(ops) == []
    assert _ledger_bytes() == before


def test_deliver_for_run_v1_merged_after_replacement_is_the_delivery(
    tmp_path, monkeypatch, capsys
):
    """Отзыв разряжен (PR v1 вмержен): v1 снова доставка — прежний ответ."""
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(state, **{"tasks-deliver-v2": _v1_replacement()})
    ops = _NsdOps(prs=[_MERGED_PR], v1_state="MERGED")

    assert tb.deliver_for_run(state, ops) == _V1_PR


def test_replace_v1_does_not_bypass_the_approval_gate(tmp_path, monkeypatch):
    """Ход переиздаёт только tasks-спеку: бандл правлен после одобрения —
    отказ гейта §I12, без единой записи (§6 спеки 2026-09-28)."""
    state = _nsd_state(tmp_path, monkeypatch)
    _unapprove(state)
    _refuses_without_effect(
        state,
        _NsdOps(prs=[_MERGED_PR]),
        "is not approved as a whole",
    )


# --- Дополнения по итогам мутаций (фикстуры, на которых свойство было
# ненаблюдаемо) -------------------------------------------------------------


def test_carried_obligation_keeps_owner_confirmation(tmp_path, monkeypatch):
    """«Закрыл X, замену подтвердил Y» едет вместе с обязательством."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(
        state,
        **{
            "tasks-deliver-v2": _v1_replacement(
                replaces_closed_by="ai-prosto",
                replacement_confirmed_by=_OWNER,
            )
        },
    )

    assert tb.deliver_superseded(state, _NsdOps(prs=[_MERGED_PR])).kind == "delivered"
    saved = rs.load("r-recon").ops["tasks-deliver-v3"]
    assert saved["replacement_confirmed_by"] == _OWNER
    assert saved["replaces_closed_by"] == "ai-prosto"


@pytest.mark.parametrize("v1_state", [None, "UNKNOWN"])
def test_replace_v1_requires_closed_state_exactly(v1_state, tmp_path, monkeypatch):
    """Не MERGED и не OPEN ещё не значит CLOSED — неизвестное fail-closed."""
    state = _nsd_state(tmp_path, monkeypatch)
    _refuses_without_effect(
        state,
        _NsdOps(prs=[_MERGED_PR], v1_state=v1_state),
        "fail-closed",
    )


def test_replace_v1_after_replaced_replacement_is_middle_of_history(
    tmp_path, monkeypatch
):
    """v2 заменила v1, v3 заменила v2: `--replace-revision 1` — замена
    середины истории, а не подсказка про уже заменённую v2."""
    state = _nsd_state(tmp_path, monkeypatch)
    _seed_ops(
        state,
        **{
            "tasks-deliver-v2": _v1_replacement(
                status="completed",
                pr=409,
                head_sha="h2",
            ),
            "tasks-deliver-v3": _v1_replacement(
                n=3,
                status="started",
                replaces_revision=2,
                replaces_pr=409,
            ),
        },
    )
    ops = _NsdOps(prs=[_MERGED_PR], facts_by_pr={409: {"state": "CLOSED"}})
    text = _refuses_without_effect(state, ops, "revision 1 is not the last")
    assert "--replace-revision 2" not in text


def test_v1_merged_does_not_hold_an_ordinary_reissue(tmp_path, monkeypatch):
    """После процедуры §5 обычное переиздание от v1 (не NSD) само упало —
    его возобновление проверка гонки не держит: живой считается только
    NSD-ревизия, несущая `supersedes: null`."""
    from governance import task_bridge as tb

    state = _nsd_state(tmp_path, monkeypatch, content_anchor="СОДЕРЖАНИЕ-ДО")
    _v1_merged_base(state)
    # n = 4: ветка v3 в `_ReplaceOps` занята отозванной ревизией фикстуры.
    ordinary = _started_nsd_revision(state, n=4)
    for key in (
        "nsd",
        "replaces_revision",
        "replaces_pr",
        "replaces_branch",
        "replacement_reason",
        "replaces_closed_by",
        "replaces_closed_at",
    ):
        ordinary.pop(key)
    _seed_ops(
        state,
        **{
            "tasks-deliver-v2": _v1_replacement(),
            "tasks-deliver-v4": {**ordinary, "supersedes": 1, "tasks_version": 2},
        },
    )
    ops = _NsdOps(
        prs=[_MERGED_PR],
        v1_state="MERGED",
        spec_in_base=_V1_SPEC_IN_BASE,
    )

    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("delivered", 77)
    assert "tasks-deliver-v5" not in state.ops
    assert state.ops["tasks-deliver-v4"]["status"] == "completed"


# --- i5-traceless-noop-after-abandon-20260923 · TASK-001 -------------------
#
# No-op §I5 после броска ревизии (реконсиляция §I3 → `abandon_and_next`)
# сегодня лжёт: печатает «апстрим не менялся ... вызов бесследен», хотя
# этим же вызовом durable-записан `run.json` со `status: abandoned`. Тема
# правит вывод (М-1/М-2/М-3), делает хвост `_debt_notice` условным (М-4) и
# переписывает докстринги `SupersedeResult`/`deliver_superseded` (М-5).
# Сценарии ниже — BEH-01…BEH-05, BEH-07…BEH-10, BEH-12…BEH-17, BEH-19…
# BEH-21 из `workstreams/i5-traceless-noop-after-abandon-20260923/spec/
# 15-behaviour-spec.md`; мутационный контроль (BEH-06, BEH-11) и замер
# герметичности (BEH-18) — предмет TASK-002/TASK-003, не здесь.

#: Общие допущения (15-behaviour-spec.md): «утверждение бесследности» —
#: закрытый перечень подстрок, пинованный здесь константой. Пополнение —
#: правка допущения, а не догадка сценария.
_TRACELESS_WORDS = ("is traceless", "nothing changed")

#: Design М-5: две подстроки докстринга, пинованные дизайном, не тестом.
_S_FORBIDDEN_DOC = "run.json не тр"
_S_REQUIRED_DOC = "реконсиляции §I3"


def _abandon_then_noop_state(
    tmp_path: Path,
    monkeypatch,
    before_content=None,
    **over,
):
    """Путь З: `started`-ревизия на сдвинувшемся base, апстрим не менялся.

    `_seed_revision` заводит v2 `started` со сдвинутым `base_sha` (реальная
    база стаба — `"base-sha-1"`), а `content_anchor` записи v1
    подставляется РАВНЫМ вычисленному по текущему бандлу — так, что после
    того, как реконсиляция §I3 бросит v2 (`abandon_and_next`), §I5 найдёт
    апстрим неизменным и вернёт `noop`. v1-запись по умолчанию
    `content_anchor` не несёт вовсе (`_seed_revision`), что заодно даёт
    третий вход BEH-21 «без `content_anchor`» без единой правки фикстуры.

    `before_content` (если дан) правит `state` — например, портит discovery
    source (`_corrupt_discovery_source`) — ДО вычисления `content_anchor`:
    иначе порча, случившаяся ПОСЛЕ, изменила бы сам анкор (он несёт байты
    `00-discovery/brief.md`) и путь З стал бы недостижим тем же вызовом,
    которым слепая зона §I5 и проверяется.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    over.setdefault("base_sha", "БАЗА-ПОЗАПРОШЛАЯ")
    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(state, monkeypatch, **over)
    state = rs.load("r-recon")
    if before_content is not None:
        before_content(state)
    content = tb._content_anchor(state.target_dir, state.bundle_dir, None, state.brief)
    state.ops["tasks-deliver"]["content_anchor"] = content
    rs.save(state)
    return rs.load("r-recon")


def _corrupt_discovery_source(state) -> None:
    """Класс `forbidden`: discovery source расходится с intake descriptor.

    Тот же вход, что и `test_gate_refusal_on_changed_discovery_source_is_not_retryable`
    выше: источник переписан, а `state.brief` продолжает нести старый пин.
    """
    source = Path(state.target_dir) / state.bundle_dir / "00-discovery/brief.md"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(b"changed source\n")
    state.brief = {
        "frame": "customer",
        "primary": "00-discovery/brief.md",
        "requirements_source": "00-discovery/brief.md",
        "source_paths": ["00-discovery/brief.md"],
        "source_blobs": {"discovery-brief": "0" * 40},
    }


def _normalized_doc(obj) -> str:
    """`__doc__`, нормализованный по контракту М-5: пробелы склеены в один,
    обратные кавычки сняты — проверка идёт не по сырому тексту (design
    20-design.md §М-5)."""
    doc = obj.__doc__ or ""
    return " ".join(doc.replace("`", "").split())


def test_supersede_noop_after_abandon_names_both_facts(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """BEH-01: no-op после броска называет оба факта — порознь.

    Ни один из двух не выводится читателем из умолчания другого: каждый
    факт утверждается своим assert'ом.
    """
    from governance import task_bridge as tb

    state = _abandon_then_noop_state(tmp_path, monkeypatch)
    result = tb.deliver_superseded(state, _RevisionPrOps(pr=None, prs=[_MERGED_PR]))
    assert result == tb.SupersedeResult("noop")

    out = capsys.readouterr().out
    assert "the upstream did not change — a reissue is not required" in out
    assert "revision 2 was abandoned by this call" in out


def test_supersede_noop_after_abandon_output_has_no_traceless_words(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """BEH-02: на пути З слова «бесследен» в выводе нет — читан ЦЕЛИКОМ.

    Основная строка no-op'а остаётся: её сохранность — предмет BEH-01, а
    в закрытый перечень она не входит.
    """
    from governance import task_bridge as tb

    state = _abandon_then_noop_state(tmp_path, monkeypatch)
    assert tb.deliver_superseded(
        state, _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")

    out = capsys.readouterr().out
    for word in _TRACELESS_WORDS:
        assert word not in out, f"запрещённая подстрока {word!r} вернулась"
    assert "the upstream did not change — a reissue is not required" in out


def test_cli_supersede_path_b_is_traceless_and_rc0(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """BEH-03/BEH-04: путь Б — байты `run.json` неизменны, CLI RC 0, и в
    выводе нет ни слова о броске.

    Леджер — настоящий файл на диске (снят до/после вызова, не через
    подменённый `save`); тот же вход, что и сегодняшнее предъявление
    `test_supersede_right_after_delivery_is_traceless_noop`, но СКВОЗЬ CLI.
    """
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    assert tb.deliver_for_run(state, _SupersedeOps(prs=[_MERGED_PR])) == 77
    before = (rs.run_dir("r-recon") / "run.json").read_bytes()
    capsys.readouterr()

    ops = _SupersedeOps(prs=[_MERGED_PR])
    monkeypatch.setattr(tb, "RealOps", lambda: ops)
    assert tb.main(["--run-id", "r-recon", "--supersede"]) == 0

    assert (rs.run_dir("r-recon") / "run.json").read_bytes() == before
    out = capsys.readouterr().out
    assert "abandoned" not in out, "слова о броске на пути Б быть не должно"


def test_supersede_noop_outputs_differ_between_path_z_and_path_b(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """BEH-05: негативный контроль — вывод пути З отличается от пути Б,
    и это утверждает ОДИН сценарий, сопоставляя оба вывода между собой."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    _recon_state(tmp_path / "b", monkeypatch)
    assert tb.deliver_for_run(rs.load("r-recon"), _SupersedeOps(prs=[_MERGED_PR])) == 77
    capsys.readouterr()
    assert tb.deliver_superseded(
        rs.load("r-recon"), _SupersedeOps(prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")
    out_b = capsys.readouterr().out

    state_z = _abandon_then_noop_state(tmp_path / "z", monkeypatch)
    assert tb.deliver_superseded(
        state_z, _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")
    out_z = capsys.readouterr().out

    assert out_b != out_z


def test_supersede_noop_after_abandon_forbidden_branch_keeps_debt_facts(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """BEH-07: ветка `forbidden` на пути З называет прежние факты о долге
    без слова «бесследен» — приписка остаётся диагностикой, а не исчезает.
    """
    from governance import task_bridge as tb

    state = _abandon_then_noop_state(
        tmp_path,
        monkeypatch,
        before_content=_corrupt_discovery_source,
    )

    assert tb.deliver_superseded(
        state, _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")

    out = capsys.readouterr().out
    assert "diverges from the intake descriptor" in out
    assert "new workstream/run" in out
    # Весь перечень, а не одно слово (ревью #463): приписка непуста только
    # здесь, на входе BEH-02 она пуста по построению.
    for word in _TRACELESS_WORDS:
        assert word not in out, f"запрещённая подстрока {word!r} вернулась"


def test_supersede_noop_after_abandon_unresolved_branch_keeps_reason(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """BEH-08: ветка `unresolved` на пути З — то же, самостоятельным
    сценарием: правка одного из двух мест обязана оставить второй красным.
    """
    from governance import task_bridge as tb

    state = _abandon_then_noop_state(tmp_path, monkeypatch)

    class _BlindBundle(_RevisionPrOps):
        def show_file(self, target_dir, ref, path):
            if path.startswith(f"{state.bundle_dir}/"):
                self.calls.append(("show_file", ref, path))
                return None
            return super().show_file(target_dir, ref, path)

    ops = _BlindBundle(pr=None, prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("noop")

    out = capsys.readouterr().out
    assert "the debt of the active DAG could not be established" in out
    # Весь перечень, а не одно слово (ревью #463): приписка непуста только
    # здесь, на входе BEH-02 она пуста по построению.
    for word in _TRACELESS_WORDS:
        assert word not in out, f"запрещённая подстрока {word!r} вернулась"


def test_supersede_noop_path_b_forbidden_branch_keeps_traceless_word(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """BEH-09 (вариант `forbidden`): на пути Б приписка прежняя ЦЕЛИКОМ,
    включая утверждение бесследности — там оно верно."""
    from governance import task_bridge as tb

    # Порча — ДО вычисления content_anchor (тот же довод, что и в
    # `_abandon_then_noop_state`): иначе анкор до/после разошёлся бы, и
    # путь Б стал бы недостижим тем же вызовом.
    state = _recon_state(tmp_path, monkeypatch)
    assert tb.deliver_for_run(state, _SupersedeOps(prs=[_MERGED_PR])) == 77
    from governance import run_state as rs

    state = rs.load("r-recon")
    _corrupt_discovery_source(state)
    content = tb._content_anchor(state.target_dir, state.bundle_dir, None, state.brief)
    state.ops["tasks-deliver"]["content_anchor"] = content
    rs.save(state)
    capsys.readouterr()

    assert tb.deliver_superseded(
        rs.load("r-recon"), _SupersedeOps(prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")

    out = capsys.readouterr().out
    assert "diverges from the intake descriptor" in out
    assert "and the call is traceless" in out


def test_supersede_noop_path_b_unresolved_branch_keeps_traceless_word(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """BEH-09 (вариант `unresolved`): то же для второй диагностической
    ветки — обе остаются прежними на пути Б."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    assert tb.deliver_for_run(state, _SupersedeOps(prs=[_MERGED_PR])) == 77
    capsys.readouterr()

    class _BlindBase(_SupersedeOps):
        def show_file(self, target_dir, ref, path):
            if path.startswith(f"{state.bundle_dir}/"):
                self.calls.append(("show_file", ref, path))
                return None
            return super().show_file(target_dir, ref, path)

    ops = _BlindBase(prs=[_MERGED_PR])
    assert tb.deliver_superseded(rs.load("r-recon"), ops) == tb.SupersedeResult("noop")

    out = capsys.readouterr().out
    assert "the debt of the active DAG could not be established" in out
    assert "and the call is traceless" in out


def test_supersede_result_docstring_is_honest_about_noop() -> None:
    """BEH-10 (`SupersedeResult`): **S-запр** отсутствует, **S-обяз**
    присутствует — по нормализованному `__doc__`."""
    from governance import task_bridge as tb

    doc = _normalized_doc(tb.SupersedeResult)
    assert _S_FORBIDDEN_DOC not in doc
    assert _S_REQUIRED_DOC in doc


def test_deliver_superseded_docstring_is_honest_about_noop() -> None:
    """BEH-10 (`deliver_superseded`): то же — обе единицы, а не одна."""
    from governance import task_bridge as tb

    doc = _normalized_doc(tb.deliver_superseded)
    assert _S_FORBIDDEN_DOC not in doc
    assert _S_REQUIRED_DOC in doc


def test_supersede_delivery_after_abandon_has_no_abandon_word_in_output(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """BEH-12: анкер разошёлся — поток уходит на доставку, вывод прежний:
    своей строки тема туда не добавляет."""
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(state, monkeypatch, base_sha="БАЗА-ПОЗАПРОШЛАЯ")
    capsys.readouterr()

    ops = _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("delivered", 77)

    out = capsys.readouterr().out
    assert "abandoned by this call" not in out


def test_supersede_other_reconciliation_outcomes_have_no_abandon_word(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """BEH-13: `return_pr`, `complete` и `continue` не печатают слово о
    броске — зеркало **NFR-01** со стороны реконсиляции."""
    from governance import task_bridge as tb

    # return_pr: §I3 «completed | OPEN».
    state = _recon_state(tmp_path / "return-pr", monkeypatch)
    _seed_revision(
        state,
        monkeypatch,
        status="completed",
        pr=9,
        head_sha="h",
        anchor="ANCHOR-V2",
    )
    capsys.readouterr()
    ops = _RevisionPrOps(pr=9, pr_state="OPEN", prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("returned", 9)
    assert "abandoned by this call" not in capsys.readouterr().out

    # complete: §I3 «started | MERGED».
    state = _recon_state(tmp_path / "complete", monkeypatch)
    _seed_revision(state, monkeypatch, head_sha="h")
    capsys.readouterr()
    ops = _RevisionPrOps(
        pr=7,
        pr_state="MERGED",
        prs=[_MERGED_PR],
        local_head="ДВИНУЛИ-СНАРУЖИ",
    )
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("returned", 7)
    assert "abandoned by this call" not in capsys.readouterr().out

    # continue: §I3 «started | нет PR, ветка стоит на base».
    state = _recon_state(tmp_path / "continue", monkeypatch)
    _seed_revision(state, monkeypatch)
    capsys.readouterr()
    ops = _RevisionPrOps(pr=None, local_head="base-sha-1", prs=[_MERGED_PR])
    assert tb.deliver_superseded(state, ops) == tb.SupersedeResult("delivered", 77)
    assert "abandoned by this call" not in capsys.readouterr().out


def test_supersede_abandon_word_matches_recorded_reason(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """BEH-14: слово о броске называет ревизию и ТУ ЖЕ причину, что в
    `run.json` — сравнение с прочитанным полем, а не с литералом теста."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _abandon_then_noop_state(tmp_path, monkeypatch)
    assert tb.deliver_superseded(
        state, _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")

    out = capsys.readouterr().out
    reason = rs.load("r-recon").ops["tasks-deliver-v2"]["reason"]
    assert "revision 2 was abandoned by this call" in out
    assert reason in out


def test_supersede_noop_after_abandon_outcome_and_rc_unchanged(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """BEH-15: прямой вызов возвращает `SupersedeResult("noop")`, тот же
    вход через CLI даёт RC 0 — новое сообщение осталось диагностикой."""
    from governance import task_bridge as tb

    direct_state = _abandon_then_noop_state(tmp_path / "direct", monkeypatch)
    assert tb.deliver_superseded(
        direct_state, _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")

    _abandon_then_noop_state(tmp_path / "cli", monkeypatch)
    ops = _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    monkeypatch.setattr(tb, "RealOps", lambda: ops)
    assert tb.main(["--run-id", "r-recon", "--supersede"]) == 0


def test_abandoned_revision_status_persists_on_both_i5_outcomes(
    tmp_path: Path, monkeypatch
) -> None:
    """BEH-17: ревизия без PR остаётся `abandoned` на ОБОИХ исходах §I5 —
    анкер совпал (no-op) и анкер разошёлся (доставка)."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    matched = _abandon_then_noop_state(tmp_path / "matched", monkeypatch)
    assert tb.deliver_superseded(
        matched, _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")
    assert rs.load("r-recon").ops["tasks-deliver-v2"]["status"] == "abandoned"

    state = _recon_state(tmp_path / "diverged", monkeypatch)
    _seed_revision(state, monkeypatch, base_sha="БАЗА-ПОЗАПРОШЛАЯ")
    assert tb.deliver_superseded(
        state, _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    ) == tb.SupersedeResult("delivered", 77)
    assert rs.load("r-recon").ops["tasks-deliver-v2"]["status"] == "abandoned"


def test_abandoned_record_key_set_matches_pre_reform_shape(
    tmp_path: Path, monkeypatch
) -> None:
    """BEH-19: множество ключей записи `abandoned` не разошлось ни в одну
    сторону — `_abandon_revision` не тронут (граница **NFR-03**), значит
    запись несёт ровно ключи намерения плюс `reason`, добавленный им же."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _abandon_then_noop_state(tmp_path, monkeypatch)
    intent_keys = set(_revision_intent(state, "x").keys())

    assert tb.deliver_superseded(
        state, _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")

    v2 = rs.load("r-recon").ops["tasks-deliver-v2"]
    assert set(v2.keys()) == intent_keys | {"reason"}
    assert v2["status"] == "abandoned"


def test_supersede_reconciles_historical_record_without_base_sha_field(
    tmp_path: Path, monkeypatch
) -> None:
    """BEH-20: запись `started`, сделанная ДО появления `base_sha`, всё
    ещё реконсилируется прежним путём и даёт прежнее решение
    (`abandon_and_next`) — как запись со сдвинувшимся `base_sha`."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    _seed_revision(state, monkeypatch)
    saved = rs.load("r-recon")
    del saved.ops["tasks-deliver-v2"]["base_sha"]
    rs.save(saved)

    ops = _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    assert tb.deliver_superseded(rs.load("r-recon"), ops) == tb.SupersedeResult(
        "delivered", 77
    )
    assert rs.load("r-recon").ops["tasks-deliver-v2"]["status"] == "abandoned"


def test_supersede_noop_after_abandon_tolerates_missing_reason_field(
    tmp_path: Path, monkeypatch
) -> None:
    """BEH-21 (вход 1/3, без `reason`): причина никогда не читается из
    записи — она берётся из пары текущего вызова (М-1), поэтому запись,
    которая «reason» отродясь не несла, no-op не роняет."""
    from governance import task_bridge as tb

    state = _abandon_then_noop_state(tmp_path, monkeypatch)
    assert "reason" not in state.ops["tasks-deliver-v2"]

    assert tb.deliver_superseded(
        state, _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")


def test_supersede_noop_after_abandon_tolerates_missing_base_sha_field(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """BEH-21 (вход 2/3, без `base_sha`): честная подстановка `'?'`
    (`op.get("base_sha", "?")`) — не исключение — держит и слово о броске,
    и исход `noop`/RC 0."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    _abandon_then_noop_state(tmp_path, monkeypatch)
    saved = rs.load("r-recon")
    del saved.ops["tasks-deliver-v2"]["base_sha"]
    rs.save(saved)

    assert tb.deliver_superseded(
        rs.load("r-recon"), _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")
    out = capsys.readouterr().out
    assert "revision 2 was abandoned by this call" in out
    assert "'?'" in out or "?" in out


def test_supersede_noop_after_abandon_tolerates_missing_content_anchor_field(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """BEH-21 (вход 3/3, без `content_anchor` на v2): путь З достигается
    равенством анкеров ПО ЗАПИСИ ПРЕДЫДУЩЕЙ ревизии (v1), а не по полю v2
    — оно там и не заводится (`_revision_intent`), что и проверяется здесь
    явно, а не подразумевается."""
    from governance import task_bridge as tb

    state = _abandon_then_noop_state(tmp_path, monkeypatch)
    assert "content_anchor" not in state.ops["tasks-deliver-v2"]

    assert tb.deliver_superseded(
        state, _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")


def test_cli_supersede_noop_after_abandon_is_rc0(tmp_path: Path, monkeypatch) -> None:
    """BEH-15/BEH-21 через CLI: неполные исторические записи не роняют
    `main` — RC 0, без трассировки."""
    from governance import task_bridge as tb

    _abandon_then_noop_state(tmp_path, monkeypatch)
    ops = _RevisionPrOps(pr=None, prs=[_MERGED_PR])
    monkeypatch.setattr(tb, "RealOps", lambda: ops)
    assert tb.main(["--run-id", "r-recon", "--supersede"]) == 0


@pytest.mark.parametrize(
    ("carry_from", "expected"),
    [
        (None, None),
        ("", None),
        ("нет frontmatter\n", None),
        ("---\nspec_stage: tasks\n---\n", None),
        ("---\nupstream_hashes: abc\n---\n", None),
        ("---\nupstream_hashes:\n  design: " + "a" * 40 + "\n---\n", None),
        ("---\nupstream_hashes:\n  decomposition: " + "b" * 40 + "\n---\n", "b" * 40),
    ],
    ids=[
        "none",
        "empty",
        "unreadable",
        "no-pin",
        "not-mapping",
        "foreign-key",
        "carried",
    ],
)
def test_carried_pin_takes_only_the_anchor_pin(carry_from, expected) -> None:
    """Переносится только пин ТЕКУЩЕГО анкера (#467): пин по чужому ключу
    был бы пином не прямого upstream (DEC-008, GC-STALE-KEY)."""
    assert task_bridge._carried_pin(carry_from, "decomposition") == expected


def _render_two_dt(**extra):
    scenarios = task_bridge.parse_behaviour(DT_BEHAVIOUR_MD)
    dt_tasks, _ = decomposition_guard.parse_dt_tasks(DT_TWO_MD)
    return task_bridge.render_tasks_dt(
        ws_id="WS-x-1",
        subject="s",
        bundle_path="workstreams/WS-x-1/spec/30-decomposition.md",
        scenarios=scenarios,
        dt_tasks=dt_tasks,
        generated_at="2026-09-05T12:00:00",
        anchor_blob="ab" * 20,
        **extra,
    )


def test_scenarios_line_rendered_only_with_code() -> None:
    """Спека оракула §2.1: квалифицированные ID сценариев задачи — машинной
    строкой перед **Traces to:**; без кода (контракт не вендорен) строки нет."""
    text = _render_two_dt(scenarios_code="ENC")
    task1 = text.split("### TASK-002")[0]
    assert "**Scenarios:** ENC:BEH-01, ENC:BEH-02" in task1
    assert task1.index("**Scenarios:**") < task1.index("**Traces to:**")
    assert "**Scenarios:**" not in _render_two_dt()


def test_spec_runner_version_absent_binary(monkeypatch) -> None:
    monkeypatch.setenv("PATH", "")
    assert task_bridge.spec_runner_version() is None


@pytest.mark.parametrize(
    ("printed", "expected"),
    [
        ("spec-runner 4.5.0\n", "4.5.0"),
        ("spec-runner 4.5.0rc1\n", "4.5.0rc1"),
        ("spec-runner 4.5.0-rc.1\n", "4.5.0-rc.1"),
        ("spec-runner 4.5.0.dev3\n", "4.5.0.dev3"),
        # ревью #556: хвостовая пунктуация в версию не входит
        ("spec-runner 4.5.0.\n", "4.5.0"),
        ("spec-runner version: 4.5.0, build x\n", "4.5.0"),
    ],
)
def test_spec_runner_version_keeps_prerelease_suffix(
    tmp_path, monkeypatch, printed, expected
) -> None:
    """Суффикс pre-release не срезается (#481 M-12): `4.5.0rc1` прежде
    читался как `4.5.0` и проходил порог оракула `MIN=4.5.0`."""
    fake = tmp_path / "spec-runner"
    fake.write_text(f"#!/bin/sh\nprintf '{printed}'\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert task_bridge.spec_runner_version() == expected


def test_spec_runner_version_does_not_glue_stderr_to_stdout(
    tmp_path, monkeypatch
) -> None:
    """Ревью #556: версия без перевода строки в stdout и текст в stderr —
    потоки читаются порознь, хвост stderr к версии не приклеивается."""
    fake = tmp_path / "spec-runner"
    fake.write_text("#!/bin/sh\nprintf 'spec-runner 4.5.0'\nprintf 'warning: x' >&2\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert task_bridge.spec_runner_version() == "4.5.0"


def test_prerelease_spec_runner_keeps_oracle_unavailable(tmp_path, monkeypatch) -> None:
    """Сквозная проверка порога: машина с `4.5.0rc1` не получает оракул
    при вендоренном `MIN_SPEC_RUNNER_VERSION=4.5.0`."""
    from governance import criteria_contract

    fake = tmp_path / "spec-runner"
    fake.write_text("#!/bin/sh\necho 'spec-runner 4.5.0rc1'\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert not criteria_contract.oracle_available(
        task_bridge.spec_runner_version(),
        criteria_contract.MinVersion("4.5.0"),
        is_vendored=True,
    )


def _canon_bundle(root: Path, rel: str) -> tuple:
    dag = task_bridge._dag_for(None)
    bundle = root / rel
    bundle.mkdir(parents=True)
    for fname, _ in dag:
        (bundle / fname).write_text(f"---\nstatus: approved\n---\n{fname}\n")
    return dag


@pytest.mark.parametrize("rel", ["workstreams/ws-7/spec", "spec"])
def test_canonical_hash_sees_new_generation_and_stops(tmp_path: Path, rel: str) -> None:
    """B1-6/B2-2: новый манифест (поколение с теми же байтами узла и прежним конвертом)
    и запись остановки меняют хеш при ЛЮБОМ `bundle_dir` — каталог `approvals/` берётся
    из идентичности воркстрима (путь производителя), не из `bundle_dir`; пустой или
    отсутствующий `approvals/` — прежнее значение."""
    dag = _canon_bundle(tmp_path, rel)

    def canon() -> str:
        return task_bridge._canonical_dag_hash(str(tmp_path), rel, dag, ws_id="ws-7")

    before = canon()
    assert before == task_bridge._canonical_dag_hash(str(tmp_path), rel, dag)
    approvals = tmp_path / "workstreams/ws-7/approvals"
    approvals.mkdir(parents=True, exist_ok=True)
    assert canon() == before
    (approvals / "requirements.yaml").write_text("envelope: r1\n")
    with_envelope = canon()
    (approvals / "requests").mkdir()
    (approvals / "requests" / "approve-3-1-1.yaml").write_text("act: review/v1\n")
    with_new_generation = canon()
    assert len({before, with_envelope, with_new_generation}) == 3
    (approvals / "stops").mkdir()
    (approvals / "stops" / "requirements-g1.yaml").write_text("stop\n")
    assert canon() != with_new_generation


def test_canonical_hash_ignores_other_workstream_approvals(tmp_path: Path) -> None:
    """B2-2: `approvals/` чужого воркстрима и корня репо в хеш этого не входят."""
    rel = "spec"
    dag = _canon_bundle(tmp_path, rel)
    before = task_bridge._canonical_dag_hash(str(tmp_path), rel, dag, ws_id="ws-7")
    for other in ("workstreams/ws-8/approvals/requests", "approvals/requests"):
        (tmp_path / other).mkdir(parents=True)
        (tmp_path / other / "approve-1-0-1.yaml").write_text("act: review/v1\n")
    assert (
        task_bridge._canonical_dag_hash(str(tmp_path), rel, dag, ws_id="ws-7") == before
    )


def test_canonical_hash_with_approvals_is_a_new_epoch(tmp_path: Path) -> None:
    """B2-2: величина с байтами `approvals/` несопоставима с величиной без них
    (`v3` против `v2`): `_delivered_content_anchor`, не видящий `approvals/` head,
    даёт `comparison: unavailable`, а не ложное «содержание то же»."""
    rel = "workstreams/ws-7/spec"
    dag = _canon_bundle(tmp_path, rel)
    plain = task_bridge._canonical_dag_hash(str(tmp_path), rel, dag)
    (tmp_path / "workstreams/ws-7/approvals").mkdir()
    (tmp_path / "workstreams/ws-7/approvals/requirements.yaml").write_text("e\n")
    acted = task_bridge._canonical_dag_hash(str(tmp_path), rel, dag, ws_id="ws-7")
    assert plain.startswith("v2:") and acted.startswith("v3:")
    assert not task_bridge._comparable_anchors(plain, acted)


def _review_mode(monkeypatch, verdicts: dict[str, str]) -> None:
    """Продукт в `review`; `statuses_at_base` отвечает заданными статусами узлов."""
    from contextlib import nullcontext
    from types import SimpleNamespace

    from governance import act_status

    live = SimpleNamespace(mode="review")
    monkeypatch.setattr(act_status, "mode_probe", lambda state, deps=None: live)

    class _Statuses:
        def is_review(self, node: str) -> bool:
            return node in verdicts

        def of(self, node: str) -> str:
            # узлы старого пути (без события) — одобрены: диагностика
            # `_debt_notice` после no-op спрашивает статусы всех узлов
            return verdicts.get(node, "approved")

    monkeypatch.setattr(
        act_status, "fresh_base", lambda state, ops: nullcontext(("f" * 40, ops))
    )
    monkeypatch.setattr(
        act_status,
        "statuses_at_base",
        lambda state, ops, dag, live, deps=None, *, ref=None: _Statuses(),
    )


def _equal_anchor_state(tmp_path: Path, monkeypatch):
    """Запись доставки с тем же `content_anchor`, что у текущего дерева (хеш не менялся)."""
    from governance import run_state as rs
    from governance import task_bridge as tb

    state = _recon_state(tmp_path, monkeypatch)
    state.ops["tasks-deliver"] = {
        "status": "completed",
        "pr": 5,
        "anchor": "БЛОБ-ДОСТАВКИ-v1",
        "content_anchor": tb._content_anchor(state.target_dir, state.bundle_dir, None),
    }
    rs.save(state)
    return state


def _gate_reached(*_args):
    raise RuntimeError("гейт §I12 вызван")


def test_review_noop_with_fresh_approval(tmp_path, monkeypatch) -> None:
    """В-1 (решение владельца 01.11): хеш не менялся и узел `review/v1` одобрен сейчас —
    бесследный no-op §I5 прежний."""
    from governance import task_bridge as tb

    _review_mode(monkeypatch, {"requirements": "approved"})
    state = _equal_anchor_state(tmp_path, monkeypatch)
    monkeypatch.setattr(tb, "_approved_dag_or_refuse", _gate_reached)
    assert tb.deliver_superseded(
        state, _ProvOps(prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")


@pytest.mark.parametrize(
    "verdict",
    [
        "not_approved:stopped:g1",
        "not_approved:act:d1_no_act",
        "unavailable:df-trust: HTTP 403",
    ],
    ids=["stop_delivered", "act_revoked", "trust_unavailable"],
)
def test_review_noop_refused_without_fresh_approval(
    tmp_path, monkeypatch, capsys, verdict: str
) -> None:
    """В-1: хеш не менялся, но допуск узла `review/v1` отозван (остановка, ревью
    отозвано) или не проверяется (доверенный контекст недоступен) — no-op не объявляется,
    дальше гейт §I12 по прежним правилам."""
    from governance import task_bridge as tb

    _review_mode(monkeypatch, {"requirements": verdict})
    state = _equal_anchor_state(tmp_path, monkeypatch)
    monkeypatch.setattr(tb, "_approved_dag_or_refuse", _gate_reached)
    with pytest.raises(RuntimeError, match="гейт §I12 вызван"):
        tb.deliver_superseded(state, _ProvOps(prs=[_MERGED_PR]))
    out = capsys.readouterr().out
    assert f"there is no traceless no-op (node requirements: {verdict})" in out


def test_review_noop_refused_when_mode_unset(tmp_path, monkeypatch, capsys) -> None:
    """В-1: режим акта не установлен (нет привязки) — no-op не объявляется."""
    from governance import act_status
    from governance import task_bridge as tb
    from governance.act_time import Unavailable

    monkeypatch.setattr(
        act_status, "mode_probe", lambda state, deps=None: Unavailable("нет привязки")
    )
    state = _equal_anchor_state(tmp_path, monkeypatch)
    monkeypatch.setattr(tb, "_approved_dag_or_refuse", _gate_reached)
    with pytest.raises(RuntimeError, match="гейт §I12 вызван"):
        tb.deliver_superseded(state, _ProvOps(prs=[_MERGED_PR]))
    assert (
        "there is no traceless no-op (product act mode: нет привязки)"
        in capsys.readouterr().out
    )


def test_noop_without_review_nodes_reads_no_statuses(tmp_path, monkeypatch) -> None:
    """В-1: продукт до миграции — правило §I5 прежнее, статусы не читаются (квота С-1)."""
    from governance import act_status
    from governance import task_bridge as tb

    monkeypatch.setattr(
        act_status,
        "statuses_at_base",
        lambda *a, **k: pytest.fail("статусы для продукта до миграции"),
    )
    state = _equal_anchor_state(tmp_path, monkeypatch)
    assert tb.deliver_superseded(
        state, _ProvOps(prs=[_MERGED_PR])
    ) == tb.SupersedeResult("noop")


def _for_run_completed(tmp_path: Path, monkeypatch) -> int:
    """Доставка уже записана `completed` — повтор возвращает её PR."""
    state = _recon_state(tmp_path, monkeypatch, op={"status": "completed", "pr": 5})
    return task_bridge.deliver_for_run(state, _ReconOps())


#: Успешные выходы по сохранённому результату (d1): сценарий — существующий тест этого исхода.
_STORED_SUCCESS = {
    "for_run_completed": lambda tp, mp, cs: _for_run_completed(tp, mp),
    "for_run_adopted": lambda tp, mp, cs: (
        test_deliver_for_run_adopts_existing_pr_by_branch(tp, mp)
    ),
    "returned_pr": lambda tp, mp, cs: (
        test_supersede_returns_existing_pr_when_revision_completed(tp, mp)
    ),
    "returned_merged": lambda tp, mp, cs: (
        test_supersede_completes_started_revision_with_merged_pr(tp, mp)
    ),
    "returned_open": lambda tp, mp, cs: (
        test_supersede_resumes_started_revision_with_open_pr(tp, mp)
    ),
    "returned_v1": lambda tp, mp, cs: test_supersede_returns_open_pr_of_first_delivery(
        tp, mp
    ),
    "v1_replacement": lambda tp, mp, cs: (
        test_replace_v1_repeat_after_live_replacement_explains("OPEN", tp, mp, cs)
    ),
    "redo_intent": lambda tp, mp, cs: (
        test_supersede_resumes_started_revision_without_pr(tp, mp)
    ),
}


def test_for_run_completed_returns_pr_with_admission(tmp_path, monkeypatch) -> None:
    """d1: допуск подтверждён (продукт до миграции) — повтор возвращает записанный PR."""
    assert _for_run_completed(tmp_path, monkeypatch) == 5


#: Сайт с эффектом → функция эффекта, которую отказ допуска обязан опередить
#: (строки 3–6 и 9 таблицы d1): отказ не меняет сохранённого.
_STORED_EFFECT = {
    "returned_pr": "_replacement_cleanup",
    "returned_merged": "_complete_revision",
    "returned_open": "_complete_revision",
    "redo_intent": "_recover_commit",
    "for_run_adopted": "op_complete",
}


@pytest.mark.parametrize("site", sorted(_STORED_SUCCESS))
def test_stored_success_requires_admission(
    tmp_path, monkeypatch, capsys, site: str
) -> None:
    """Решение владельца 01.11 (d1): успех по сохранённому результату — возврат уже
    доставленного PR, повтор доставки из намерения — для продукта в `review` только при
    актуальном допуске узлов `review/v1`; иначе отказ, успеха нет."""
    from governance import act_status

    monkeypatch.setattr(
        act_status,
        "noop_refusal",
        lambda *a, **k: "node requirements: not_approved:stopped:g1",
    )
    effect = _STORED_EFFECT.get(site)
    if effect is not None:  # M-2 ревью Task 14: отказ — ДО эффекта
        monkeypatch.setattr(
            task_bridge, effect, lambda *a, **k: pytest.fail(f"{effect} до допуска")
        )
    with pytest.raises(
        RuntimeError,
        match="the review/v1 admission is not confirmed — node requirements",
    ):
        _STORED_SUCCESS[site](tmp_path, monkeypatch, capsys)


def test_cli_broken_config_is_exit_2_not_traceback(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    from governance import run_state as rs

    monkeypatch.setattr(rs, "RUNS_ROOT", tmp_path / "runs")
    state = rs.new_run(
        mode="strict",
        subject="s",
        repo="alpha",
        repo_slug="owner/alpha",
        ws_id="WS-alpha-7",
        target_dir=str(tmp_path),
        bundle_dir="workstreams/WS-alpha-7/spec",
        profile="profiles/team-exp.yaml",
        run_id="r-bridge-cfg",
    )
    rs.save(state)
    cfg = Path(os.environ["XDG_CONFIG_HOME"]) / "darkfactory" / "config.toml"
    cfg.write_text("mode = [\n", encoding="utf-8")

    assert task_bridge.main(["--run-id", "r-bridge-cfg"]) == 2
    assert "task_bridge: DarkFactory config: " in capsys.readouterr().out
