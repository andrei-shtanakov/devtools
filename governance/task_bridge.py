"""Мост «behaviour-spec → draft tasks.md-спека для spec-runner» (шаг 3).

Замыкает цикл «предмет → спецификация → исполнители» (решение владельца
2026-08-31): из вмерженного behaviour-spec бандла генерируется managed-спека
``spec/<ws-id>-tasks.md`` в репо-владельце и доставляется PR-ом. Спека
рождается ``status: draft`` и при strict-governance spec-runner НЕ
исполняется, пока человек не переведёт её в approved — «агент предлагает,
человек утверждает» (инвариант №4 devtools, скилл spec-bridge).

Отдельная команда, не S9 runner'а: спека конвейера (§1) явно останавливает
его на behaviour-spec — продолжение вниз запускается осознанно.

CLI: ``python -m governance.task_bridge --run-id <id>`` (make behaviour-tasks).
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Literal, NamedTuple

from governance import (
    acceptance_guard,
    charter_guard,
    criteria_contract,
    decomposition_guard,
    design_guard,
    df_config,
)
from governance.act_envelope import envelope_path
from governance.approve_node import (
    approve_node,
    read_dag_state,
    reconcile_wave_after_approved_dag,
)

# Состав DAG живёт в `bundle_dag` (переезд ради §I12: механика одобрения
# спрашивает его, а импортировать мост нельзя — мост УЖЕ потребитель
# гейта, и цикл был бы настоящим). Алиасы сохраняют прежние имена,
# поэтому ни один вызов ниже и ни один тест не знают о переезде.
from governance.bundle_dag import (
    ANCHOR_NODE_ID as _ANCHOR_NODE_ID,
)
from governance.bundle_dag import (
    # Оба кортежа переэкспортируются намеренно: код моста ходит через
    # `dag_for`, но состав DAG под прежними именами читают его тесты —
    # снять их значило бы спрятать переезд ценой характеризации.
    BUNDLE_DAG as _BUNDLE_DAG,  # noqa: F401
)
from governance.bundle_dag import (
    BUNDLE_DAG_LEGACY5 as _BUNDLE_DAG_LEGACY5,  # noqa: F401
)
from governance.bundle_dag import (
    bundle_composition as _bundle_composition,
)
from governance.bundle_dag import (
    check_bundle_composition as _check_bundle_composition,
)
from governance.bundle_dag import (
    dag_for as _dag_for,
)
from governance.bundle_dag import (
    node_id as _node_id,
)
from governance.facts import Outcome
from governance.frontmatter import join_frontmatter, split_frontmatter
from governance.ops import Ops, RealOps
from governance.policy_sources import PREFLIGHT_PROCEDURE_HINT, target_profile_declares
from governance.run_state import (
    RunState,
    load,
    mode_refusal,
    op_complete,
    op_start,
    run_dir,
    save,
)
from governance.spec_runner_contract import target_selector_policy
from governance.stale_adapter import blob_sha1, blob_sha1_bytes

# [a-z]?-суффикс: раунды ревью бандлов вставляют сценарии как BEH-18a —
# без суффикса в грамматике мост молча ронял сценарий (PR spec-runner#369,
# major: BEH-18a выпал из декомпозиции, а его checked_by приклеился к
# предыдущему сценарию). Класс devtools#123 «баги генератора».
_BEH_HEADER = re.compile(r"^####\s+(BEH-\d+[a-z]?):\s*(.+?)\s*$")
_FEATURE_HEADER = re.compile(r"^##\s+Feature:\s*(.+?)\s*$")
_TRACES = re.compile(r"`traces:\s*\[([^\]]*)\]`")
_CHECKED = re.compile(r"\*\*checked_by\*\*.*?`kind:\s*(\S+?)`.*?`target:\s*(\S+?)`")


@dataclass(frozen=True)
class Scenario:
    """Один BEH-сценарий behaviour-spec.

    ``feature`` — имя ближайшей секции ``## Feature:`` выше сценария (или
    None): единица группировки задач (решение владельца 2026-08-31 по
    боевому прогону kapelle#47 — 1:1 «задача на сценарий» давало 19 задач
    с церемониальными накладными; группировка по Feature показала себя
    лучше во многих местах экосистемы).
    """

    beh_id: str
    title: str
    traces: tuple[str, ...]
    checked_kind: str | None
    checked_target: str | None
    feature: str | None = None


def parse_behaviour(text: str) -> list[Scenario]:
    """Разбирает DSL behaviour-spec (`#### BEH-NN` + traces + checked_by).

    Парсер построчный и намеренно терпимый к прозе вокруг: сценарий — всё
    между его заголовком и следующим `#### BEH-`. Пустой результат — ошибка:
    бандл без единого сценария не даёт задач, и молча пустая спека хуже
    громкого отказа.
    """
    scenarios: list[Scenario] = []
    current: dict | None = None
    feature: str | None = None

    def flush() -> None:
        if current is None:
            return
        scenarios.append(
            Scenario(
                beh_id=current["beh_id"],
                title=current["title"],
                traces=tuple(current.get("traces", ())),
                checked_kind=current.get("kind"),
                checked_target=current.get("target"),
                feature=current.get("feature"),
            )
        )

    for line in text.splitlines():
        feat = _FEATURE_HEADER.match(line)
        if feat:
            feature = feat.group(1)
            continue
        if line.startswith("## "):
            # Любой обычный `##`-заголовок ЗАВЕРШАЕТ Feature-секцию
            # (приёмка PR #100, minor): иначе сценарий под «## Особые
            # случаи» унаследовал бы предыдущий Feature и склеился с ним.
            feature = None
            continue
        header = _BEH_HEADER.match(line)
        if header:
            flush()
            current = {
                "beh_id": header.group(1),
                "title": header.group(2),
                "feature": feature,
            }
            continue
        if current is None:
            continue
        traces = _TRACES.search(line)
        if traces:
            current["traces"] = tuple(
                part.strip() for part in traces.group(1).split(",") if part.strip()
            )
        checked = _CHECKED.search(line)
        if checked:
            current["kind"] = checked.group(1)
            current["target"] = checked.group(2)
    flush()
    if not scenarios:
        raise ValueError(
            "the behaviour-spec contains no `#### BEH-NN` — "
            "there is nothing to generate the tasks spec from"
        )
    return scenarios


def _target_files(scenarios: list[Scenario]) -> set[str]:
    """Файлы checked_by-целей группы (pytest-селектор `::…` отброшен)."""
    return {
        sc.checked_target.split("::", 1)[0] for sc in scenarios if sc.checked_target
    }


def _manual_only_target_files(scenarios: list[Scenario]) -> set[str]:
    """Files whose checked_by bindings are deliberately non-executable."""

    manual: set[str] = set()
    automated: set[str] = set()
    for scenario in scenarios:
        if not scenario.checked_target:
            continue
        target = scenario.checked_target.split("::", 1)[0]
        if scenario.checked_kind == "manual":
            manual.add(target)
        else:
            automated.add(target)
    return manual - automated


def _merge_featureless_by_target_file(
    groups: list[tuple[str, str, list[Scenario]]],
) -> list[tuple[str, str, list[Scenario]]]:
    """Группы без Feature с общим файлом цели → одна задача (single owner).

    Урок 8 ретроспективы (@id:task-bridge-beh-grouping): нарезка «один
    BEH — одна задача» на геометрически связанных сценариях (один
    файл/автомат состояний) даёт red-unverifiable задачи — поведение уже
    покрыто соседней реализацией, честный красный тест невозможен, и
    TDD-гейт стопит прогон до waiver-ритуала (WS-disputatio-57: 7 из 15).
    Детерминированный прокси связанности — файл checked_by-цели: BEH-ы
    одного автомата бьют в один тестовый файл.

    Владелец файла — ЕДИНСТВЕННЫЙ и по всему документу, не только среди
    смежных групп (ревью disputatio#86 по контракту
    docs/workstream-setup.md: у тест-файла один task-owner — невлитая
    ранняя задача держит byte-lock, и поздняя задача с тем же файлом не
    может честно выполнить свою RED-фазу; класс прожит на TASK-014/015
    WS-57). Слияние транзитивное: группы, связанные общими файлами через
    цепочку, попадают в задачу на месте ПЕРВОЙ из них — порядок документа
    сохраняется по первым вхождениям.

    Feature-группировка владельца (решение 2026-08-31) приоритетна и не
    трогается: мержатся только группы, у которых ни один сценарий не
    отнесён к Feature; бес-Feature сценарий в Feature-группу не вливается.
    Заголовок слитой группы — первый сценарий + счётчик.
    """
    # Union-find по индексам групп (приёмка PR #119, minor): группа-«мост»
    # с файлами {A, B} обязана объединить И уже разных владельцев A и B —
    # выбор одного из них оставлял бы у файла второго владельца.
    parent = list(range(len(groups)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    owner_by_file: dict[str, int] = {}
    for idx, (_key, _title, scs) in enumerate(groups):
        if not all(s.feature is None for s in scs):
            continue  # Feature-группы владельца в union не участвуют
        for f in sorted(_target_files(scs)):
            if f in owner_by_file:
                union(idx, owner_by_file[f])
            else:
                owner_by_file[f] = idx
    merged: list[tuple[str, str, list[Scenario]]] = []
    root_pos: dict[int, int] = {}
    for idx, (key, title, scs) in enumerate(groups):
        root = find(idx)
        if root in root_pos:
            okey, _otitle, oscs = merged[root_pos[root]]
            oscs.extend(scs)
            merged[root_pos[root]] = (
                okey,
                f"{oscs[0].title} (+{len(oscs) - 1} смежных BEH)",
                oscs,
            )
        else:
            root_pos[root] = len(merged)
            merged.append((key, title, list(scs)))
    return merged


def _check_items(group: list[Scenario], texts: dict[str, str]) -> list[str]:
    """Пункты условия готовности группы (devtools#840).

    Исполняемые checked_by-цели — «зелёные на …»: их прогоняет раннер.
    Цели `kind: manual` — отдельным пунктом «документ написан»: ручная
    проверка зеленеет только подписью человека в ручных проверках конца
    прогона (devtools#771), и агент задачу с «manual … зелёные» закрыть не
    может (прогон C, TASK-012 → TASK_BLOCKED). Пары target+kind, не голые
    targets (приёмка PR #100, major): исполнитель обязан знать вид проверки.
    """
    parts: dict[bool, tuple[list[str], list[str]]] = {
        False: ([], []),
        True: ([], []),
    }
    for g in group:
        if not g.checked_target:
            continue
        bindings, behs = parts[g.checked_kind == "manual"]
        pair = f"{g.checked_target} (kind: {g.checked_kind})"
        if pair not in bindings:
            bindings.append(pair)
        if g.beh_id not in behs:
            behs.append(g.beh_id)
    items = [
        texts[key].format(bindings=", ".join(bindings), behs=", ".join(behs))
        for key, (bindings, behs) in (
            ("check_bound", parts[False]),
            ("check_manual", parts[True]),
        )
        if bindings
    ]
    return items or [
        texts["check_unbound"].format(behs=", ".join(g.beh_id for g in group))
    ]


#: Человеческие строки `render_tasks_dt` по языку (devtools#769): шаблон
#: выбирается ДО `.format()`, артефакт рендерится сразу на нужном языке.
#: Машинная грамматика (`### TASK-NNN:`, `P2 | TODO   Est:`, `Source:`,
#: `- [ ]`, `**…:**`-метастроки, id) в таблицу не входит и не переводится.
#: Умолчание `ru` — прежний текст байт в байт (enterprise-вызовы `lang`
#: не передают).
_TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "header_note": (
            "Сгенерировано task_bridge из behaviour-spec бандла {ws_id} "
            "(шаг 3 плана развития конвейера; группировка задач — по "
            "Feature-секциям). Draft: исполнение только после человеческого "
            "approve."
        ),
        "resolutions_title": "## Решения открытых вопросов (уровень design)",
        "no_reason": "причина не указана",
        "acceptance_title": "## Критерии приёмки (уровень acceptance)",
        "check_bound": "проверка группы: {bindings} зелёные на {behs}",
        "check_unbound": "проверка группы {behs} определена и зелёная",
        "check_manual": (
            "ручная проверка: {bindings} — документ с шагами для {behs} "
            "написан; проходит и подписывает его человек в ручных проверках "
            "в конце прогона, в этой задаче — не нужно"
        ),
        "describe_implement": "Реализовать сценарии {behs} ({dt_id}, группа {group}).",
        "describe_verify": "Проверить сценарии {behs} ({dt_id}, группа {group}).",
        "item_implement": "реализовать",
        "item_verify": "проверить",
        "waiver_item": (
            "TDD-waiver {dt_id}, класс {node_class} "
            "(санкция {sanction}; negative control — патч "
            "{patch}, закоммиченный с работой, "
            "под которым {selector} краснеет) — "
            "подтвердить ВСЕ условия класса: {conditions}"
        ),
        "restates": (
            "{id} ({kind}): проверить, что {statement} — "
            "повтор обязательства {restates} из "
            "TASK-{owner:03d}"
        ),
    },
    "en": {
        "header_note": (
            "Generated by task_bridge from the behaviour-spec of bundle {ws_id} "
            "(step 3 of the pipeline development plan; tasks are grouped by "
            "Feature sections). Draft: execution only after a human approve."
        ),
        "resolutions_title": "## Open question resolutions (design level)",
        "no_reason": "no reason given",
        "acceptance_title": "## Acceptance criteria (acceptance level)",
        "check_bound": "group check: {bindings} green on {behs}",
        "check_unbound": "group check {behs} defined and green",
        "check_manual": (
            "manual check: {bindings} — a document with steps for {behs} "
            "is written; a human runs and signs it in the manual checks at "
            "the end of the run, not in this task"
        ),
        "describe_implement": "Implement scenarios {behs} ({dt_id}, group {group}).",
        "describe_verify": "Verify scenarios {behs} ({dt_id}, group {group}).",
        "item_implement": "implement",
        "item_verify": "verify",
        "waiver_item": (
            "TDD-waiver {dt_id}, class {node_class} "
            "(sanction {sanction}; negative control — patch "
            "{patch}, committed with the work, "
            "under which {selector} turns red) — "
            "confirm ALL conditions of the class: {conditions}"
        ),
        "restates": (
            "{id} ({kind}): verify that {statement} — "
            "a restatement of obligation {restates} from "
            "TASK-{owner:03d}"
        ),
    },
}


def _render_resolutions_section(design_text: str, lang: str = "ru") -> list[str]:
    """Секция «Решения открытых вопросов» tasks-спеки из design-DSL.

    Потребляет ``design_guard.parse_design_resolutions`` (Task 4, голова
    записи — state/reason) и ``parse_design_resolution_bodies`` (devtools#158,
    тело записи целиком) — не рукописный пересказ, а генерация из
    фактического 20-design.md. Раньше секция несла только первый абзац/
    ``reason:`` блока — списки и таблицы после него молча терялись (живая
    находка kapelle: классификационная таблица Q-05 не доходила до
    executors). Теперь каждая запись — голова (``**Q-NN — resolved:**`` /
    ``**Q-NN — deferred:** reason: …``) + пустая строка + ВЕСЬ текст блока
    дословно (списки/таблицы с колонки 0 остаются валидным markdown).
    Пустое тело (голый заголовок без абзаца/reason:) — fallback на старое
    однострочное поведение. Пустой набор резолюций (design без единого
    блока ``#### Q-NN``) — секция не рендерится вовсе.
    """
    resolutions = design_guard.parse_design_resolutions(design_text)
    if not resolutions:
        return []
    bodies = design_guard.parse_design_resolution_bodies(design_text)
    texts = _TEXTS[lang]
    lines = [texts["resolutions_title"], ""]
    for qid, (state, reason) in resolutions.items():
        body = bodies.get(qid, "")
        if state == "deferred":
            # None недостижим через конвейер (S4 ловит deferred без
            # reason:), но deliver зовут и на легаси/ручных бандлах —
            # литерал «None» в человеко-читаемом артефакте недопустим.
            lines.append(
                f"**{qid} — deferred:** reason: "
                f"{reason if reason else texts['no_reason']}"
            )
            if body:
                # Тело несёт строку reason: внутри себя же — дедуп с
                # головой намеренно НЕ делаем (devtools#158): усложнение
                # ради косметики, содержимое не теряется ни там, ни там.
                lines += ["", body]
            lines.append("")
        elif body:
            lines += [f"**{qid} — resolved:**", "", body, ""]
        else:
            # `reason` не может быть непустым здесь: у resolved
            # justification выводится из ТОГО ЖЕ блока (design_guard.
            # parse_design_resolutions — reason:/первый абзац), а пустой
            # body означает блок без единой непробельной строки — значит и
            # reason: None. Отдельная `elif reason:`-ветка была бы мёртвым
            # кодом (nit ревью PR #160) — убрана, не оговорена комментарием.
            lines += [f"- **{qid}:** resolved", ""]
    lines.append("")
    return lines


def _render_acceptance_section(acceptance_text: str, lang: str = "ru") -> list[str]:
    """Справочная секция «Критерии приёмки» tasks-спеки из AC-DSL.

    Только id, verification и название — полный текст критериев живёт в
    25-acceptance.md бандла (§4 спеки); исполнителю задач достаточно
    знать, ЧТО будет приниматься. Пустой вход — секции нет.
    """
    crits, _findings = acceptance_guard.parse_ac_criteria(acceptance_text)
    if not crits:
        return []
    lines = [_TEXTS[lang]["acceptance_title"], ""]
    lines += [f"- **{c.ac_id}** ({c.verification}): {c.title}" for c in crits]
    lines.append("")
    return lines


def _render_header(
    ws_id: str,
    subject: str,
    generated_at: str,
    anchor_blob: str | None,
    anchor_node_id: str,
    version: int = 1,
    lang: str = "ru",
) -> list[str]:
    """Frontmatter + шапка Milestone — общая часть `render_tasks` и
    `render_tasks_dt` (Task 8 плана decomposition-node).

    Вынесено из `render_tasks` БЕЗ изменения текста — регрессионные тесты
    рендера держат байт-в-байт поведение `render_tasks`.

    Форма активного governance-профиля сразу при рождении (урок 1
    ретроспективы): traces_to переживает `spec approve` (он мержит traces
    к существующим), а пин `upstream_hashes` с stage-профилем (devtools#386)
    ставит сам approve — нормализации после него нет.

    `version` (Task 7 плана supersede): номер ревизии tasks-спеки —
    `1` у первой доставки, `_previous_tasks_version(state) + 1` у
    переиздания (`deliver_superseded`). Дефолт `1` сохраняет прежний
    захардкоженный текст для всех вызовов без явного значения.

    `anchor_blob=None` — черновик без пина (devtools#467, DEC-008 у
    spec-runner): пин — подпись одобрения, его пишет `spec approve
    --profile`, а не мост. Ключа тогда нет вовсе («absent, never empty»).

    `lang` — язык строки-пояснения под Milestone (devtools#769); остальная
    шапка — машинная и не переводится.
    """
    pin = (
        ["upstream_hashes:", f"  {anchor_node_id}: {anchor_blob}"]
        if anchor_blob is not None
        else []
    )
    return [
        "---",
        "spec_stage: tasks",
        "status: draft",
        "owner_role: stream-owner",
        f"version: {version}",
        "generated_by: fleet-agent",
        # В кавычках: голый ISO-скаляр YAML резолвит в timestamp, а
        # схема спеки ждёт строку (minor ревью PR spec-runner#369, круг 3)
        f'generated_at: "{generated_at}"',
        'source_prompt_version: ""',
        'validation: ""',
        'approved_by: ""',
        "traces_to:",
        f"- {anchor_node_id}",
        *pin,
        "---",
        "",
        f"## Milestone 1: {subject}",
        "",
        _TEXTS[lang]["header_note"].format(ws_id=ws_id),
        "",
    ]


def _legacy_group_dependencies(
    groups: list[tuple[str, str, list[Scenario]]],
) -> list[tuple[int, ...]]:
    """Return one-based dependencies for legacy Feature/task groups.

    Feature groups form independent lanes above the latest featureless task.
    A repeated Feature continues only its own lane.  The next featureless
    group joins every active Feature tail and becomes the new serial trunk;
    further featureless groups continue that trunk.  Thus one failed Feature
    cannot skip an unrelated one, while aggregate regression/documentation
    work still waits for the complete preceding wave (#123).
    """

    dependencies: list[tuple[int, ...]] = []
    serial_tail: int | None = None
    feature_tails: dict[str, int] = {}
    for index, (_key, _title, scenarios) in enumerate(groups, start=1):
        feature = scenarios[0].feature if scenarios else None
        if feature is not None:
            previous = feature_tails.get(feature, serial_tail)
            dependencies.append((previous,) if previous is not None else ())
            feature_tails[feature] = index
            continue
        if feature_tails:
            dependencies.append(tuple(feature_tails.values()))
            feature_tails.clear()
        else:
            dependencies.append((serial_tail,) if serial_tail is not None else ())
        serial_tail = index
    return dependencies


def render_tasks(
    ws_id: str,
    subject: str,
    bundle_path: str,
    scenarios: list[Scenario],
    generated_at: str,
    design_blob: str | None,
    design_text: str = "",
    anchor_node_id: str = _ANCHOR_NODE_ID,
    version: int = 1,
) -> str:
    """tasks.md по шаблону templates/tasks-spec-template.md.

    Правила шаблона, которые несёт рендер: frontmatter managed-спеки со
    ``status: draft``; Source-провенанс в каждой задаче (сюда — путь бандла
    и якоря BEH); чеклист с колонки 0; последний пункт чеклиста — проверка
    (checked_by-биндинг), не действие.

    Группировка (решение владельца 2026-08-31): одна задача на
    ``## Feature:``-секцию behaviour-spec, а не на сценарий — 1:1 в боевом
    прогоне kapelle#47 дало 19 церемониальных задач. Сценарии без Feature
    остаются задачами 1:1. Feature-секции образуют независимые ветки над
    featureless-стволом; следующая featureless-задача соединяет их хвосты.

    Якорь traces_to/upstream_hashes по умолчанию — decomposition
    (терминальный узел `_BUNDLE_DAG`, Task 7 плана decomposition-node):
    каждый узел цепочки транзитивно пинует всех своих upstream, так что
    один пин терминального узла покрывает весь бандл — traces_to дальше по
    цепочке незачем.

    `anchor_node_id` — легаси-режим (Task 7 плана design-узла, обобщено
    Task 7 плана decomposition-node на `--legacy-bundle=3|4`): вызывающий
    (`deliver`) передаёт терминальный узел ФАКТИЧЕСКИ активного (усечённого)
    DAG вместо дефолтного `decomposition` — сам рендер об этом режиме не
    знает, только про то, ЧТО именно является якорем.
    """
    lines = _render_header(
        ws_id,
        subject,
        generated_at,
        design_blob,
        anchor_node_id,
        version=version,
    )
    lines += _render_resolutions_section(design_text)
    groups: list[tuple[str, str, list[Scenario]]] = []  # (key, title, scs)
    for sc in scenarios:
        key = sc.feature or sc.beh_id
        if groups and groups[-1][0] == key:
            groups[-1][2].append(sc)
        else:
            groups.append((key, sc.feature or sc.title, [sc]))
    groups = _merge_featureless_by_target_file(groups)
    group_dependencies = _legacy_group_dependencies(groups)
    for index, (_key, title, group) in enumerate(groups, start=1):
        beh_ids = [g.beh_id for g in group]
        traces: list[str] = []
        for g in group:
            traces += [t for t in g.traces if t not in traces]
        # Пары target+kind, не голые targets (приёмка PR #100, major):
        # checked_by-биндинг несёт ОБЕ части — исполнитель обязан знать вид
        # проверки (integration/e2e/...), не только файл.
        checks = _check_items(group, _TEXTS["ru"])
        lines += [
            f"### TASK-{index:03d}: {title}",
            "P2 | TODO   Est: 0.5d",
            "",
            f"Реализовать сценарии {', '.join(beh_ids)}.",
            f"Source: {bundle_path}#{beh_ids[0]}"
            + (f" (—{beh_ids[-1]})" if len(beh_ids) > 1 else ""),
        ]
        dependencies = group_dependencies[index - 1]
        if dependencies:
            refs = ", ".join(f"[TASK-{dep:03d}]" for dep in dependencies)
            lines.append(f"**Depends on:** {refs}")
        lines += ["", "**Checklist:**"]
        lines += [f"- [ ] реализовать {g.beh_id}: {g.title}" for g in group]
        lines += [
            *(f"- [ ] {check}" for check in checks),
            "",
            # Каждая ссылка в СВОИХ скобках (spec/FORMAT.md spec-runner:
            # `[FR-02], [FR-03]`) — парсер task.py требует `]` сразу после
            # id, общая скобка молча роняла traces_to у многоссылочных
            # задач (major ревью PR spec-runner#369, круг 2).
            (
                "**Traces to:** " + ", ".join(f"[{ref}]" for ref in traces)
                if traces
                else ""
            ),
            "",
        ]
    return "\n".join(line for line in lines if line is not None) + "\n"


#: КОНТРАКТНАЯ форма id результата (§3b.3), которую сверка ищет в уже
#: отрендеренном тексте задачи. Употребляется ровно для одного вопроса —
#: «нет ли в чек-листе результата, которого DT не объявлял»; на него без
#: формы не ответить, потому что незаявленный id неоткуда взять. Счёт
#: попаданий по ОБЪЯВЛЕННЫМ id её не использует (находка ревью PR #290):
#: там повтор формы был бы вторым её вычислителем рядом с гвардом.
#:
#: Читается РЕЗУЛЬТАТ рендера, а не промежуточные списки, из которых он
#: собран: проверка по ним была бы утверждением о себе и пропустила бы
#: ровно тот дефект, ради которого заведена.
_DELIVERS_ID_RE = re.compile(r"\bDEL-\d+\b")


def _assert_delivers_projected(
    task: decomposition_guard.DtTask, block: list[str]
) -> None:
    """Пост-условие переноса `delivers` в одну задачу (#282, срез 2).

    Наличие id в метастроке НЕ доказывает переноса обязательства —
    доказывает эта сверка. Проверяется четыре вещи, и каждая отвечает за
    свой способ потерять результат:

    1. Состав метастроки равен объявленному — РАВЕНСТВОМ множеств:
       вхождение не проваливается от лишнего и, при поштучной проверке,
       от потерянного.
    2. Каждый объявленный id встречается в чек-листе РОВНО ОДИН раз:
       ноль — потеря (исполнитель обязательства не увидит), два — дубль
       (§I11 переносит состояние по тексту пункта и неуникальные
       выбрасывает, то есть отметка потерялась бы при переиздании).
    3. В чек-листе нет результатов, которых DT не объявлял.
    4. Для результата без объявленной связи в его пункте стоит полный
       `statement`. Без этого пункт `- [ ] DEL-01 (capability):` с пустым
       хвостом прошёл бы сверку id — «обязательство доехало» было бы
       верно про ключ и ложно про само обязательство.

    Путь потери не гипотетический: `covered_by` гвард сверяет со
    `scenarios` того же DT, а группа строится из сценариев, НАЙДЕННЫХ в
    behaviour-spec. Сценарий, объявленный в DT и отсутствующий в
    behaviour-spec, проходит гвард и выпадает из группы — аннотации
    садиться не на что.
    """
    if not task.delivers:
        return
    declared = [d.id for d in task.delivers]
    meta = [ln for ln in block if ln.startswith("**Delivers:**")]
    if len(meta) != 1:
        raise RuntimeError(
            f"{task.dt_id}: the task has {len(meta)} **Delivers:** lines, "
            "exactly one is expected"
        )
    meta_ids = [
        part.strip()
        for part in meta[0].removeprefix("**Delivers:**").split(",")
        if part.strip()
    ]
    if sorted(meta_ids) != sorted(declared):
        raise RuntimeError(
            f"{task.dt_id}: the contents of **Delivers:** {meta_ids} do not "
            f"match the declared {declared}"
        )
    # Пункты берутся В ЛЮБОМ состоянии отметки (находка ревью Copilot на
    # PR #290). Носитель обязательства — один и тот же пункт; перенос §I11
    # меняет в нём ровно символ отметки, и фильтр по `- [ ]` объявлял
    # отмеченный результат ПОТЕРЯННЫМ, отказывая в доставке. Конвейер
    # вставал бы на втором переиздании любой задачи, где исполнитель успел
    # отметить обязательство, — тем вернее, чем лучше шла работа.
    #
    # Форма пункта не переопределяется здесь: `_CHECKLIST_RE` —
    # единственное место, где она задана, и вторая её редакция разошлась
    # бы с первой молча.
    items = [line for line in block if _CHECKLIST_RE.match(line) is not None]
    for item_id in declared:
        # Попадания считаются по ОБЪЯВЛЕННОМУ id, а не по контрактной
        # форме (находка ревью PR #290). Форму судит гвард; повтори её
        # сверка здесь вторым вычислителем — на любом расхождении мост
        # сказал бы «результат не доехал» про пункт, который отрендерил
        # сам, то есть указал бы не туда, куда надо смотреть.
        hits = [
            line
            for line in items
            if re.search(rf"(?<![\w-]){re.escape(item_id)}(?![\w-])", line)
        ]
        if len(hits) != 1:
            # Диагностика, а не второе суждение о форме: отказ стоит в
            # любом случае, но причину он обязан назвать верно.
            # Многострочный `statement` рвёт пункт на две физические
            # строки, и «встречается 0 раз» про отрендеренный целиком
            # пункт — ложь, стоящая отладочной сессии (ревью PR #295).
            # Саму эту форму отвергает гвард, раньше и по существу.
            multiline = next(
                (
                    d
                    for d in task.delivers
                    if d.id == item_id and "\n" in d.statement.strip()
                ),
                None,
            )
            because = (
                " — its statement spans several lines and broke the item"
                if multiline is not None and not hits
                else ""
            )
            raise RuntimeError(
                f"{task.dt_id}: result {item_id} occurs in the checklist "
                f"{len(hits)} time(s), exactly one is expected{because}; "
                "a declared result must reach the executor and remain the "
                "only carrier of its state"
            )
    # Помимо собственных id, в пункте законно стоит ЦЕЛЬ повтора (§3b.6):
    # пункт обязан назвать обязательство, которое он просит проверить.
    # Это объявленная ссылка, а не посторонний результат, — иначе сверка
    # отвергала бы ровно ту форму, которую сама же требует напечатать.
    referenced = {d.restates for d in task.delivers if d.restates}
    stray = (
        {found for ln in items for found in _DELIVERS_ID_RE.findall(ln)}
        - set(declared)
        - referenced
    )
    if stray:
        raise RuntimeError(
            f"{task.dt_id}: the checklist has results not declared in the "
            f"DT: {sorted(stray)}"
        )
    for d in task.delivers:
        if d.covered_by:
            continue
        own = [
            line
            for line in items
            if (m := _CHECKLIST_RE.match(line)) is not None
            and m.group("text").startswith(f"{d.id} (")
        ]
        if not own or d.statement not in own[0]:
            # Та же диагностика, что у счётчика выше, на второй форме
            # текста: после сериализации многострочный statement режется,
            # и пункт несёт лишь его первую строку. Отказ верен в обоих
            # случаях, но причина обязана называться своим именем.
            because = (
                " — its statement spans several lines"
                if "\n" in d.statement.strip()
                else ""
            )
            raise RuntimeError(
                f"{task.dt_id}: the item of result {d.id} does not carry its "
                f"statement{because} — the id arrived, the obligation did not"
            )


_TASK_SOURCE_RE = re.compile(r"^Source: .*#(DT-\d+)\s*$")


def _assert_delivers_after_carry(
    tasks: list[decomposition_guard.DtTask], text: str
) -> None:
    """Пост-условие переноса §I11: обязательства пережили второго писателя.

    Блок задачи опознаётся по её собственной строке `Source: …#DT-NN`, а
    не по порядковому номеру в списке: нумерация задач — производная от
    порядка DT, и сверка по индексу молча сравнила бы одну задачу с
    объявлением другой ровно тогда, когда порядок и съехал.
    """
    if not tasks:
        return
    lines = text.splitlines()
    bounds = _task_bounds(lines)
    by_dt: dict[str, list[str]] = {}
    for start, end in bounds:
        block = lines[start:end]
        for line in block:
            m = _TASK_SOURCE_RE.match(line)
            if m is not None:
                by_dt[m.group(1)] = block
                break
    for task in tasks:
        block = by_dt.get(task.dt_id)
        if block is None:
            if task.delivers:
                raise RuntimeError(
                    f"{task.dt_id}: the task was not found in the text after "
                    "the status carry-over — the declared results are lost"
                )
            continue
        _assert_delivers_projected(task, block)


def _control_patch(ws_id: str, task_number: int) -> str:
    """Канонический путь патча негативного контроля задачи (devtools#336).

    Относительный, внутри репо-цели, рядом с tasks-спекой; один вычислитель
    на meta-строку и пункт чек-листа — два написания разошлись бы молча.
    """
    return f"spec/negative-controls/{ws_id}/TASK-{task_number:03d}.patch"


#: Версия целиком, с суффиксом pre/post-release (`4.5.0rc1`, `4.5.0-rc.1`):
#: срезанный суффикс выдавал rc за релиз и пропускал его через порог
#: оракула (#481 M-12); это же значение сверяется с эхом ответа. Суффикс —
#: только буквенно-цифровой после необязательного `.`/`+`/`-`: хвостовая
#: пунктуация и примыкающий мусор (`4.5.0.`, `4.5.0,`) в версию не входят
#: (ревью #556).
_VERSION_RE = re.compile(r"(\d+\.\d+\.\d+(?:[.+-]?[0-9A-Za-z][0-9A-Za-z.+-]*)?)")


def spec_runner_version() -> str | None:
    """Версия установленного spec-runner или None (нет бинаря/ошибка).

    Свойство машины (спека оракула §7.1): закрытие пишет её вместе с host.
    """
    try:
        proc = subprocess.run(
            ["spec-runner", "--version"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    # потоки — порознь, stdout первым: склейка без разделителя приклеивала
    # начало stderr к версии без перевода строки (ревью #556)
    for stream in (proc.stdout, proc.stderr):
        if m := _VERSION_RE.search(stream):
            return m.group(1).rstrip(".+-")
    return None


def _scenarios_code(bundle: Path) -> str | None:
    """Код воркстрима для строки **Scenarios:** — только charter схемы 2 и
    доступный оракул (контракт вендорен, spec-runner машины ≥ min, §2.1)."""
    charter_path = bundle / "00-charter.md"
    if not charter_path.exists():
        return None
    charter = charter_guard.read_charter(charter_path.read_text(encoding="utf-8"))
    if charter.schema != 2 or not criteria_contract.oracle_available(
        spec_runner_version(),
        criteria_contract.read_min_version(),
        is_vendored=criteria_contract.vendored(),
    ):
        return None
    return charter.code


def render_tasks_dt(
    ws_id: str,
    subject: str,
    bundle_path: str,
    scenarios: list[Scenario],
    dt_tasks: list[decomposition_guard.DtTask],
    generated_at: str,
    anchor_blob: str | None,
    design_text: str = "",
    acceptance_text: str = "",
    version: int = 1,
    scenarios_code: str | None = None,
    lang: str = "ru",
) -> str:
    """tasks.md из решённой декомпозиции: 1 DT = 1 задача.

    Мост — ТРАНСЛЯТОР (§1 спеки): состав задач, типы и рёбра решены
    tech-lead-узлом и проверены гейтом; здесь только джойн BEH →
    checked_by и перевод depends_on → Depends on. Эвристика
    _merge_featureless_by_target_file на этом пути НЕ применяется — её
    инвариант переехал в гейт (single-owner, GC-DT-GRAPH).

    ``acceptance_text`` (Task 8 плана acceptance-node) — справочная секция
    критериев приёмки из 25-acceptance.md, вставляется сразу после секции
    решений design (`_render_resolutions_section`); пустой вход (legacy-
    бандл без узла acceptance) — секции нет, как у design_text.

    ``lang`` (devtools#769) — язык ВСЕХ человеческих строк документа
    (шапка, описание задачи, условие готовности, глаголы чек-листа,
    waiver, повторы обязательств); машинная грамматика одна на оба языка.
    """
    texts = _TEXTS[lang]
    # verify-first доставлен (spec-runner#367 закрыт 2026-09-07, WS-367
    # PR #371–#387): verify-DT рендерится задачей с `**Mode:**
    # verify_first` — spec-runner начнёт её живым прогоном объявленной
    # группы и уйдёт green-only/TDD/стоп по evidence. Fail-closed отказ
    # эпохи блокера снят (@id:decomposition-verify-first-unblock).
    by_beh = {sc.beh_id: sc for sc in scenarios}
    number = {t.dt_id: idx for idx, t in enumerate(dt_tasks, start=1)}
    # DEL → DT-владелец: нужен, чтобы повтор (§3b.6) назвал НОМЕР задачи,
    # в которой обязательство исполнено. Строится из тех же `delivers`,
    # что и всё остальное, — второго источника у связи нет.
    owner_of_del = {d.id: task.dt_id for task in dt_tasks for d in task.delivers}
    lines = _render_header(
        ws_id,
        subject,
        generated_at,
        anchor_blob,
        anchor_node_id="decomposition",
        version=version,
        lang=lang,
    )
    lines += _render_resolutions_section(design_text, lang)
    lines += _render_acceptance_section(acceptance_text, lang)
    manual_only_targets = _manual_only_target_files(scenarios)
    for t in dt_tasks:
        group = [by_beh[b] for b in t.scenarios if b in by_beh]
        beh_ids = [g.beh_id for g in group]
        checks = _check_items(group, texts)
        idx = number[t.dt_id]
        task_start = len(lines)
        describe = (
            texts["describe_verify"]
            if t.type == "verify"
            else texts["describe_implement"]
        )
        lines += [
            f"### TASK-{idx:03d}: {t.title}",
            "P2 | TODO   Est: 0.5d",
            "",
            describe.format(
                behs=", ".join(beh_ids), dt_id=t.dt_id, group=t.parallel_group
            ),
            f"Source: {bundle_path}#{t.dt_id}",
        ]
        if t.type == "verify":
            # Задача проверки: spec-runner исполняет её в режиме
            # verify-first — живой прогон группы до первого платного
            # вызова, green → green-only без покупки красного
            lines.append("**Mode:** verify_first")
            # Элементы группы передаются КАК ОБЪЯВЛЕНЫ: node id либо bare
            # file target. Словарь и состав file target судит разрешённый
            # адаптер spec-runner; мост не угадывает тесты по файлу.
            # Контракт формата ЗАПИНОВАН (minor ревью PR #152) — точные
            # регексы парсера spec-runner (src/spec_runner/task.py,
            # TASK-001/002 WS-367, PR #371/#372):
            #   MODE     = r"\*\*Mode:\*\* (.+)"
            #   VERIFIES = r"\*\*Verifies:\*\*\s*(.*)$"
            # — построчный разбор среди прочих **…**-метаданных, позиция
            # строки в теле задачи свободная; значение `verify_first` —
            # через подчёркивание (EXECUTION_MODES spec-runner).
            #
            # Источник targets (FIX 1, owner ruling DT-14 multi-file group;
            # major ревью PR #161, round 6: UNION, не замещение): verify-DT
            # ВЛАДЕЕТ своими checked_by-целями (через scenarios) И
            # НАБЛЮДАЕТ файлы из verifies — обе группы обязаны прогоняться
            # verify_first, иначе собственный тест-файл DT молча выпадает
            # из прогона, хотя чек-лист той же задачи требует его зелёным.
            # Порядок ДЕТЕРМИНИРОВАН и задокументирован: СНАЧАЛА
            # собственные ИСПОЛНЯЕМЫЕ checked_by-цели сценариев (порядок
            # scenarios), ПОТОМ verifies (порядок объявления). `kind:
            # manual` — человеческая проверка документа, не элемент
            # selector dictionary, поэтому в исполняемую группу не входит.
            # Дедуп — ПО ПОЛНОЙ СТРОКЕ селектора (round 11 ревью PR #161,
            # major — откат round-8/9 «дедупа по файлу»: тот дедуп молча
            # ронял ВТОРОЙ checked_by-селектор СОБСТВЕННЫХ сценариев DT,
            # когда два сценария single-owner-задачи бьют в один файл
            # разными селекторами (`tests/x.py::t1` + `tests/x.py::t2`,
            # форма SHARED_FILE_BEHAVIOUR_MD) — чек-лист задачи требует
            # обе цели зелёными, а **Verifies:** нёс бы только первую.
            # Голый путь в verifies и полный `file::test`-селектор из
            # checked_by того же файла — РАЗНЫЕ строки, ОБЕ остаются
            # (spec-runner резолвит пересечение сам); срез `::` для
            # сверки владения/принадлежности — дело ТОЛЬКО гарда
            # (`decomposition_guard`, ownership/closure-проверки), не
            # рендера. Легаси-путь (verifies не объявлен вовсе) — ничем
            # не отличим от чисто checked_by-вывода, как раньше.
            targets: list[str] = []
            for b in t.scenarios:
                scenario = by_beh.get(b)
                sc_target = scenario.checked_target if scenario else None
                if scenario and scenario.checked_kind == "manual":
                    continue
                if sc_target and sc_target not in targets:
                    targets.append(sc_target)
            for f in t.verifies:
                if f.split("::", 1)[0] in manual_only_targets:
                    continue
                if f not in targets:
                    targets.append(f)
            if not targets:
                # verify без прогоняемой группы необоснован: суть режима
                # — живой прогон объявленных целей; молчаливый Mode без
                # Verifies уехал бы обычным TDD (minor ревью PR #152)
                raise RuntimeError(
                    f"{t.dt_id}: type: verify, but no scenario "
                    f"({', '.join(t.scenarios)}) carries a checked_by target "
                    "— verify-first has nothing to run"
                )
            lines.append(f"**Verifies:** {', '.join(targets)}")
        elif t.waiver is not None:
            # Проекция TDD-waiver'а (спека decomposition-node §3a).
            # `Mode: standard` выбирает ослабленный режим, но НЕ делает
            # задачу адресно waived сам по себе. Адресность несёт отдельный
            # `TDD-waiver` marker ниже; Source указывает на durable DT, а
            # условия класса доезжают человеку пунктом checklist.
            #
            # Ветка `elif`, а не второй `if`, защищает только единственность
            # строки `Mode`: waiver у verify-задачи гвард не пропускает,
            # но при регрессии два режима не должны спорить по порядку.
            # Checklist ниже отдельно ключуется по `t.waiver`; это не часть
            # защиты `elif`, а безопасное следствие того же guard-инварианта
            # (#198).
            lines.append("**Mode:** standard")
            # Машиночитаемый маркер — ОТДЕЛЬНОЙ строкой рядом, в форме,
            # которую разбирает `spec_runner.task.TDD_WAIVER`
            # (`\*\*TDD-waiver:\*\* (.+)`; разделитель ` · `, значения
            # без пробелов). Именно он, а не `Mode`, делает задачу адресно
            # waived на той стороне: предикат spec-runner —
            # «режим standard И маркер разобран», поэтому обычный
            # `standard` там остаётся нетронутым по построению.
            #
            # Проверки «маркер стоит только у waived-DT» здесь нет и не
            # нужно: мост — ЕДИНСТВЕННЫЙ писатель обеих строк, и они
            # печатаются из одной ветки одного `if`. Правило держится
            # построением, как и у `Mode`; появись у tasks-спеки второй
            # писатель, его пришлось бы держать уже проверкой.
            lines.append(
                f"**TDD-waiver:** {t.waiver.node_class} · sanction: {t.waiver.sanction}"
            )
            # Негативный контроль (devtools#336): spec-runner ≥ 3.0.0
            # (#428) отказывает waived-задаче без этой строки до первого
            # платного вызова, терминально. Форма — потребителя:
            # `**Negative-control:** <путь> :: <селектор>`, разделитель
            # ` :: ` С ПРОБЕЛАМИ (внутри pytest-селектора `::` пробелов
            # не несёт и делением не задевается).
            #
            # Путь патча выводится ЗДЕСЬ, а не объявляется в DT: DT не
            # знает номера задачи, а мост — тот, кто задачу именует.
            # Подкаталог воркстрима — не украшение: TASK-ID уникален
            # только внутри одной tasks-спеки, а в репо их несколько
            # (у spec-runner — пять), и плоский
            # `spec/negative-controls/TASK-002.patch` двух воркстримов
            # перетирал бы друг друга. Селектор — из объявления DT
            # (`negative_control:`), гвард уже сверил его с checked_by-
            # файлами задачи; ничего здесь не угадывается.
            lines.append(
                f"**Negative-control:** {_control_patch(ws_id, idx)} "
                f":: {t.waiver.control_selector}"
            )
        if t.delivers:
            # Машинный индекс обязательств задачи (#282, срез 2, решение
            # владельца 2026-09-21). Только ID: полный `statement` живёт
            # в пункте чек-листа — единственном, что видит и отмечает
            # исполнитель. Наличие id здесь НЕ доказывает, что
            # обязательство доехало; это доказывает сверка ниже.
            #
            # Строка и пункты порождаются из ОДНОГО набора `t.delivers` —
            # два обхода одного объявления разошлись бы молча, и разойтись
            # могли бы как раз на потерянном результате.
            lines.append("**Delivers:** " + ", ".join(d.id for d in t.delivers))
        if t.depends_on:
            # Та же пер-ссылочная форма, что у Traces to: TASK_REF
            # spec-runner требует ] сразу после id (minor ревью PR #149)
            deps = ", ".join(
                f"[TASK-{number[d]:03d}]" for d in t.depends_on if d in number
            )
            lines.append(f"**Depends on:** {deps}")
        lines += ["", "**Checklist:**"]
        if t.waiver is not None:
            # Условия класса — ПУНКТОМ, а не прозой, и это прецедент
            # BEH-33 (DT-12): проза DT в промпт исполнителя не
            # подставляется вовсе, поэтому условие, оставленное прозой,
            # для исполнителя не существует. Пункт он обязан отметить.
            #
            # Пункт ОДИН на все условия: waiver принимается целиком либо
            # не принимается — отметить три условия из пяти и пойти
            # дальше контракт не разрешает, а пять отдельных пунктов
            # ровно это и позволяли бы.
            #
            # Текст условий берётся из словаря классов гварда дословно:
            # вторая их редакция в рендере разошлась бы с бандлом молча.
            conditions = decomposition_guard.waiver_conditions(lang)[
                t.waiver.node_class
            ]
            # `dt_id` в тексте — НЕ украшение (минор ревью #197).
            # Batch-санкция по замыслу покрывает несколько DT, поэтому
            # класс и санкция у них совпадают, и без id пункты выходили
            # бы ПОБАЙТОВО одинаковыми. Перенос состояния §I11 требует
            # единственности текста пункта с обеих сторон
            # (`marked & _unique(...)`) и неуникальные выбрасывает —
            # значит при переиздании `[x]` терялась бы у всех троих,
            # притом что `DONE` самой задачи переносится. Получалась бы
            # DONE-задача с неотмеченным waiver-пунктом, а этот пункт —
            # единственный durable-след условия про negative control:
            # до spec-runner#428 гейта на него не было вовсе, а теперь
            # пункт ещё и называет путь патча и селектор (devtools#336).
            # Путь патча и селектор — В ПУНКТЕ, а не только в meta-строке
            # (devtools#336): промпт исполнителя у spec-runner строится из
            # чек-листа, meta-строку `**Negative-control:**` он не читает.
            # Без пункта исполнитель не узнал бы, куда положить патч и
            # что под ним обязано покраснеть, а контроль судится из
            # кандидат-коммита. Пункт по-прежнему ОДИН: контроль — это
            # условие 4 класса, названное конкретно, а не шестое условие.
            waiver_item = texts["waiver_item"].format(
                dt_id=t.dt_id,
                node_class=t.waiver.node_class,
                sanction=t.waiver.sanction,
                patch=_control_patch(ws_id, idx),
                selector=t.waiver.control_selector,
                conditions="; ".join(conditions),
            )
            lines.append(f"- [ ] {waiver_item}")
        item_verb = (
            texts["item_verify"] if t.type == "verify" else texts["item_implement"]
        )

        # Связь объявлена, а не угадана: аннотация садится на пункт
        # сценария, названного в `covered_by`. Совпадение пути или
        # похожего текста таким объявлением не является — это тот же
        # прокси, от которого отказывается §3b, применённый с другой
        # стороны. Гвард уже отверг `covered_by`, называющий чужой
        # сценарий, поэтому здесь остаётся только разложить объявленное.
        def _deliverable_text(
            d: decomposition_guard.Deliverable, t: decomposition_guard.DtTask = t
        ) -> str:
            """Текст обязательства в чек-листе — один на обе формы пункта.

            У повтора (§3b.6) он говорит, что от исполнителя требуется:
            ПРОВЕРИТЬ, а не реализовать, — и называет задачу, в которой
            обязательство исполнено. Утверждать, что работа сделана, мост
            не вправе: ребро графа говорит о ПОРЯДКЕ, а не о результате,
            и «DT-01 уже это сделал» было бы фактом, которого он не знает.
            """
            if not d.restates:
                return f"{d.id} ({d.kind}): {d.statement}"
            owner = owner_of_del.get(d.restates)
            if owner is None or owner not in number:
                # Гвард такую ссылку не пропускает; если она всё же дошла
                # сюда, молча напечатать пункт без адреса значило бы
                # отправить исполнителя проверять неизвестно что.
                raise RuntimeError(
                    f"{t.dt_id}: delivers {d.id} restates {d.restates}, "
                    "but the owner of that result was not found in the bundle"
                )
            return texts["restates"].format(
                id=d.id,
                kind=d.kind,
                statement=d.statement,
                restates=d.restates,
                owner=number[owner],
            )

        covered: dict[str, list[str]] = {}
        for d in t.delivers:
            if d.covered_by:
                covered.setdefault(d.covered_by, []).append(_deliverable_text(d))
        for g in group:
            item = f"- [ ] {item_verb} {g.beh_id}: {g.title}"
            if g.beh_id in covered:
                item += " (" + ", ".join(covered[g.beh_id]) + ")"
            lines.append(item)
        # Результат без объявленной связи получает СВОЙ пункт: иначе его
        # обязательство существовало бы только в метастроке, то есть для
        # исполнителя не существовало бы вовсе — ровно дефект, против
        # которого заведён #282. `kind` в тексте не украшение: он
        # классифицирует результат, и без него два пункта разных видов с
        # похожими формулировками выходили бы неразличимы, а §I11
        # переносит состояние по ТЕКСТУ пункта.
        lines += [
            f"- [ ] {_deliverable_text(d)}" for d in t.delivers if not d.covered_by
        ]
        traces = []
        for g in group:
            traces += [x for x in g.traces if x not in traces]
        lines += [
            *(f"- [ ] {check}" for check in checks),
            "",
            # Каждая ссылка в СВОИХ скобках (spec/FORMAT.md spec-runner:
            # `[FR-02], [FR-03]`) — парсер task.py требует `]` сразу после
            # id, общая скобка молча роняла traces_to у многоссылочных
            # задач (major ревью PR spec-runner#369, круг 2).
            # Спека оракула §2.1: квалифицированные ID сценариев — машинной
            # строкой; только при доступном оракуле (вызывающий передаёт код).
            *(
                [
                    "**Scenarios:** "
                    + ", ".join(f"{scenarios_code}:{g.beh_id}" for g in group)
                ]
                if scenarios_code
                else []
            ),
            (
                "**Traces to:** " + ", ".join(f"[{ref}]" for ref in traces)
                if traces
                else ""
            ),
            "",
        ]
        # Сверка читает УЖЕ отрендеренный блок задачи, а не промежуточные
        # списки, из которых он собран: проверка по ним была бы
        # утверждением о себе.
        _assert_delivers_projected(t, lines[task_start:])
    return "\n".join(line for line in lines if line is not None) + "\n"


#: Ключи frontmatter, которые КАНОНИЧЕСКОЕ представление узла вырезает:
#: то, что описывает approval-ПРОЦЕСС, а не содержание (§I2, §I5).
#: `approved_by`/`approved_at` — кто и когда совершил акт; `version` —
#: какое это поколение акта (правка 2026-09-11). `status` НЕ вырезается и
#: не по недосмотру: он влияет на допуск доставки, §I5 стоит перед гейтом,
#: и откат узла в долг обязан двигать величину — иначе бесследный no-op
#: скрыл бы непройденный гейт.
_CANON_CUT_KEYS = ("approved_by", "approved_at", "version")

#: Отметка версии канонизации в самой величине. Часть значения, а не
#: соседнее поле: поле можно забыть записать, и тогда его отсутствие стало
#: бы неотличимо от отсутствия правила. Всё, что префикса не несёт, есть
#: v1 по построению — fail-closed, потому что любое иное чтение объявляет
#: несопоставимое сопоставимым.
_CANON_VERSION = "v2"
#: Эпоха величины с байтами `approvals/` воркстрима (В-1, решение владельца
#: 01.11): несопоставима с `v2` (`_comparable_anchors`).
_CANON_VERSION_ACT = "v3"


def _canonical_dag_hash(
    target_dir: str,
    bundle_dir: str,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    source_paths: tuple[str, ...] = (),
    *,
    ws_id: str | None = None,
) -> str:
    """Канонический хэш DAG: содержание бандла без провенанса approve.

    ОПРЕДЕЛЕНИЕ (контракт, не деталь реализации). Каноническое,
    signature-free представление узла — текст его файла, у которого:

    - из frontmatter удалены `approved_by` и `approved_at`;
    - `upstream_hashes` (у узла с upstream'ами) заменены на КАНОНИЧЕСКИЕ
      блобы этих upstream'ов, то есть на `blob_sha1` их же
      signature-free представлений, вычисленные тем же правилом
      рекурсивно (порядок обхода `dag` топологический, поэтому к моменту
      узла его upstream'ы уже посчитаны).

    Второй пункт — не украшение. Реальный пин считается с байтов
    upstream-файла ВМЕСТЕ с подписью: без пересчёта смена подписи одного
    узла каскадом меняла бы пины всех, кто его пинует, и подпись
    протекла бы в «содержание» ровно там, где §I5 обязан её не видеть.

    Хэш всего DAG — `blob_sha1` манифеста «`<node-id> <канонический
    блоб>`», по строке на узел в порядке DAG. Манифест, а не блоб
    терминального узла: терминальный пинует лишь своё транзитивное
    замыкание, и узел вне него в хэш бы не вошёл — «хэш активного DAG»
    обязан покрывать активный DAG целиком.

    Что НЕ вырезается: `status`. Он влияет на допуск доставки, а §I5
    стоит ПЕРЕД гейтом — вырежи его, и бесследный no-op скрыл бы
    непройденный гейт вместо того, чтобы дать ему отказать. `version`,
    наоборот, вырезается (правка 2026-09-11): поколение approval-акта
    содержанием апстрима не является, и пока оно входило в хеш,
    переодобрение тех же тел заводило ревизию на ровном месте.

    Величина несёт ОТМЕТКУ ЭПОХИ (`v2:<хеш>`): процедура менялась, и
    записи двух эпох несопоставимы — ни как равные, ни как содержательно
    разные (`_comparable_anchors`).

    `review/v1`: байты всех файлов `workstreams/<ws-id>/approvals/` —
    конверты, манифесты, остановки — входят в хеш, эпоха `v3` (В-1, решение
    владельца 01.11). Каталог — из идентичности воркстрима (путь
    производителя, `act_envelope.envelope_path`), не из `bundle_dir`. Равный
    хеш одного no-op узлов `review/v1` не даёт — `_admission_refusal`.
    """
    canon: dict[str, str] = {}
    lines: list[str] = []
    base = Path(target_dir) / bundle_dir
    for fname, upstream_ids in dag:
        meta, body = split_frontmatter((base / fname).read_text(encoding="utf-8"))
        for key in _CANON_CUT_KEYS:
            meta.pop(key, None)
        if upstream_ids:
            meta["upstream_hashes"] = {u: canon[u] for u in upstream_ids}
        node_id = _node_id(fname)
        canon[node_id] = blob_sha1(join_frontmatter(meta, body))
        lines.append(f"{node_id} {canon[node_id]}")
    acted = False
    if ws_id is not None:
        approvals = Path(target_dir) / PurePosixPath(envelope_path(ws_id, "_")).parent
        if approvals.is_dir():
            for path in sorted(p for p in approvals.rglob("*") if p.is_file()):
                rel = path.relative_to(approvals).as_posix()
                lines.append(f"approvals {rel} {blob_sha1_bytes(path.read_bytes())}")
                acted = True
    for relative in source_paths:
        source_path = base / relative
        try:
            data = source_path.read_bytes()
        except OSError as exc:
            raise RuntimeError(
                f"immutable discovery source {relative!r} cannot be read: "
                f"{exc}. Restore the original source bytes or create a "
                "new workstream/run with a different ws-id"
            ) from exc
        source_blob = blob_sha1_bytes(data)
        lines.append(f"source {relative} {source_blob}")
    version = _CANON_VERSION_ACT if acted else _CANON_VERSION
    return f"{version}:{blob_sha1(chr(10).join(lines) + chr(10))}"


def _canon_epoch(value: str) -> str:
    """Эпоха канонизации величины — ЯВНО, а не побочным эффектом `split`.

    У v2 префикс есть, у v1 его нет вовсе, и `split(":", 1)[0]` на v1
    отдаёт весь хэш целиком. Сравнение таких «префиксов» отвечает не на
    вопрос об эпохе: две РАЗНЫЕ записи одной и той же v1 оно объявляло бы
    несопоставимыми, то есть подменяло «содержание изменилось» на «сверить
    не удалось». Сегодня обе ветки ведут к переизданию, и поведение от
    подмены не менялось, — врала диагностика, а расхождение между делом и
    рассказом о нём мы за этот прогон оплачивали дважды.

    Отсутствие префикса есть v1, и это то же fail-closed, что в самой
    отметке: «не помечено» читается как старейшая эпоха, а не как «наверное
    текущая».
    """
    return value.split(":", 1)[0] if ":" in value else "v1"


def _comparable_anchors(recorded: object, current: str) -> bool:
    """Сопоставимы ли записанный и текущий `content_anchor` (§I2, v1/v2).

    Правка канонизации 2026-09-11 (`version` ушёл в вырезаемые) сделала
    величины двух эпох НЕСОПОСТАВИМЫМИ — а это не то же самое, что
    «содержание различается». Объявить их равными нельзя, объявить
    содержательно разными — тоже: ни одно из двух утверждений не
    установлено, и притворяться, будто сверка состоялась, запрещено тем же
    правилом, которым свёрнутый исход не открывает дверь.

    Отметка эпохи живёт В САМОЙ ВЕЛИЧИНЕ (`v2:<хеш>`), поэтому запись без
    префикса есть v1 ВСЕГДА. Соседнее поле можно забыть записать, и его
    отсутствие стало бы неотличимо от отсутствия правила; префикс забыть
    нельзя — он часть того, что сравнивают.

    Исход одноразовый ПО ЗАПИСИ, а не по прогону: переиздание, прошедшее
    через `unavailable`, кладёт свой anchor уже v2, и следующая сверка
    обычная. Повтор упавшей доставки вечным `unavailable` это не делает —
    прежняя запись остаётся v1 ровно до тех пор, пока доставка не дошла до
    записи новой.
    """
    if not isinstance(recorded, str) or not recorded:
        return False
    return _canon_epoch(recorded) == _canon_epoch(current)


def _debt_notice(
    state: RunState,
    ops: Ops,
    legacy_bundle: int | None,
    *,
    traceless: bool = True,
) -> str:
    """Перечень долговых узлов для сообщения бесследного no-op'а (§I5).

    `traceless` (keyword-only, по умолчанию `True` — сегодняшнее
    поведение без правки вызывающих) называет, вправе ли диагностические
    ветки (`forbidden`, `unresolved`) утверждать бесследность вызова:
    `False` — когда §I5-блок уже знает, что этим же вызовом брошена
    ревизия (записан `run.json`), и утверждение было бы ложью. Ветки
    `debts` и пустая параметр не видят: утверждения бесследности они не
    несут.

    Контракт требует, чтобы no-op долговые узлы **назвал**: оператор
    обязан узнать о долге тогда, когда спрашивает про переиздание, а не в
    день, когда переиздание понадобилось срочно. До сих пор требование не
    исполнялось — печаталась одна строка «апстрим не менялся».

    Множество, которому это адресовано, не пустое: ему адресованы
    **слепые зоны §I5**. Состав зон, имена классов и их сцепление
    определены в контракте, в блоке «Какие долги §I5 вообще способен
    спрятать», и здесь НЕ пересказываются — пересказ дрейфует ровно так
    же, как разошлись бы два вычислителя одного предиката, а этот же
    запрет мы держим для `read_dag_state`. Цена пересказа уже заплачена
    четырьмя неполными зачистками подряд (ревью #194).

    Перечня поэтому нет и здесь: функция печатает то, что вернул
    предикат, а не то, что о предикате помнит докстринг. Печатать будет
    редко — но именно в тех случаях, которые иначе не видны ниоткуда.

    **Порядок проверок это НЕ меняет, и подмены гейта здесь нет.** §I5 уже
    принял решение — вызов возвращает `noop` и RC 0 независимо от того,
    что скажет предикат; читается он ради ДИАГНОСТИКИ, после решения, а не
    до него. Отсюда два правила, и оба обязательны:

    - функция не отказывает НИКОГДА. Неустановленный факт (base не
      читается) даёт честную строку «долг установить не удалось», а не
      исключение: превратить бесследный no-op в RC 1 из-за диагностики
      значило бы гейтом его и сделать;
    - записей она не делает и волну не реконсилирует. `read_dag_state` —
      чистое чтение; `reconcile_wave_after_approved_dag` зовёт гейт, и
      только он.

    Пустая строка — «сказать нечего»: DAG честно одобрен целиком.
    """
    verdict = read_dag_state(state, ops, _dag_for(legacy_bundle))
    # Один производитель хвоста вместо двух дословных копий (Q-05):
    # правка одной ветки больше не может молча разойтись со второй.
    tail = "The reissue did not touch this — the upstream did not change" + (
        ", and the call is traceless" if traceless else ""
    )
    if verdict.forbidden:
        return (
            "the discovery source of the active DAG diverges from the intake "
            f"descriptor: {verdict.forbidden}. Restore the original source "
            "bytes or create a new workstream/run with a different ws-id. "
            f"{tail}"
        )
    if verdict.unresolved:
        return (
            "the debt of the active DAG could not be established: "
            f"{verdict.unresolved}. {tail}"
        )
    if not verdict.debts:
        return ""
    return "\n".join(
        ["the active DAG has debt nodes (a delivery will not let them through):"]
        + [f"- {debt.render()}" for debt in verdict.debts]
    )


def _incomparable_reason(recorded: object, current: str) -> str:
    """Почему сверки §I5 не было — тем же правилом, что и сопоставимость.

    Выведено из `_comparable_anchors` ветка в ветку, иначе рядом с верным
    решением поселилось бы неверное объяснение. Случая ровно два, и оба
    дают один исход: величины нет вовсе либо она посчитана канонизацией
    другой эпохи; эпохи называются ОБЕ — как обе величины у разошедшегося
    пина.

    Чего текст не говорит НИ В ОДНОЙ ветке — «апстрим изменился»
    (требование контракта, решение владельца 2026-09-11). Этого никто не
    устанавливал: несопоставимость не есть различие, и подменять
    неустановленное установленным здесь запрещено тем же правилом, что и
    везде. Формулировка особенно соблазнительна именно тут — переиздание
    после `unavailable` действительно состоится, и «изменился» звучало бы
    правдоподобно, оставаясь ложным.
    """
    if not isinstance(recorded, str) or not recorded:
        return "the previous delivery did not record content_anchor"
    return (
        "its content_anchor was computed by the canonicalisation of epoch "
        f"{_canon_epoch(recorded)}, the current one is {_canon_epoch(current)}"
    )


def _content_anchor(
    target_dir: str,
    bundle_dir: str,
    legacy_bundle: int | None = None,
    brief: dict[str, object] | None = None,
    *,
    ws_id: str | None = None,
) -> str:
    """`content_anchor` §I5: канонический хэш активного DAG в base.

    Отвечает на вопрос «менялось ли содержание апстрима», и только на
    него. Артефактный `anchor` (§I2) на него ответить не может: он —
    точный blob одного терминального узла, а вопрос про весь активный DAG.

    Считается по БАЙТАМ В BASE напрямую. Теневого проштампованного дерева
    здесь больше нет и быть не может: доставка бандла не касается вовсе
    (§I7), значит байты, с которыми она работает, — ровно те, что уже
    лежат в синхронизированном base, и «преобразования, которые уйдут в
    PR» — пустое множество. Прежняя редакция считала обе величины по
    теневой копии именно потому, что штамп эти байты менял; со снятием
    штампа исчезла и копия.

    §I5 от этого остаётся истинным, и это стоит проговорить: равенство
    по-прежнему означает «апстрим не менялся с прошлой доставки», потому
    что обе стороны сверки теперь считаются одним и тем же правилом по
    одному и тому же состоянию — base. Записи прежней эпохи, посчитанные
    по проштампованному дереву, с сегодняшними НЕ сойдутся, и это не
    ложное расхождение, а честное: те байты и правда были другими.
    Воркстрим такой эпохи переиздаётся один раз обычным путём и дальше
    живёт по общему правилу; отсутствие записи по-прежнему даёт
    `comparison: unavailable` (§6), а не выдуманное равенство.

    **Состав раньше суждения о составе** (минор третьего круга ревью
    #191). `_canonical_dag_hash` читает файлы DAG напрямую, и на
    забытом `--legacy-bundle` упирался в отсутствующий `25-acceptance.md`
    голым `FileNotFoundError` — мимо `except RuntimeError` в `main`, то
    есть трассировкой вместо процедуры. Гвард состава называет и файл, и
    что делать; он же стоит первым у `--approve-node` и у
    `--deliver-approve`, и расходиться этим путям незачем.
    """
    dag = _dag_for(legacy_bundle)
    _check_bundle_composition(target_dir, bundle_dir, dag)
    source_paths: tuple[str, ...] = ()
    if brief is not None:
        raw_paths = brief.get("source_paths")
        if not isinstance(raw_paths, list) or not all(
            isinstance(path, str) for path in raw_paths
        ):
            raise ValueError("the brief descriptor carries no source_paths")
        for path in raw_paths:
            pure = PurePosixPath(path)
            if (
                "\\" in path
                or pure.is_absolute()
                or ".." in pure.parts
                or not path.startswith("00-discovery/")
            ):
                raise ValueError(
                    f"brief descriptor carries a non-portable source path {path!r}"
                )
        source_paths = tuple(raw_paths)
    return _canonical_dag_hash(target_dir, bundle_dir, dag, source_paths, ws_id=ws_id)


def _prospective_anchor(
    target_dir: str,
    bundle_dir: str,
    legacy_bundle: int | None = None,
) -> str:
    """Артефактный anchor §I2: blob терминального узла активного DAG в base.

    Чтение, а не вычисление — по той же причине, что и у
    `content_anchor`: бандл доставка не меняет, значит байты анкера, с
    которыми она работает, уже лежат в base. Имя «проспективный»
    осталось от эпохи штампа, когда величину приходилось предсказывать по
    теневой копии; предсказывать больше нечего.

    Отметки эпохи В ЗНАЧЕНИИ у этой величины НЕТ, и это не асимметрия с
    `content_anchor`, а разница предметов: тот же блоб становится ПИНОМ
    tasks-спеки (`upstream_hashes`, его ставит `spec approve --profile`, не
    мост — devtools#467), и префикс в нём испортил бы артефакт, который
    читает spec-runner. Смысл величины тоже сменился со
    штампом (был блоб проштампованного узла, стал блоб узла в base),
    поэтому эпоха у неё распознаётся ГВАРДОМ — по полям намерения, а не по
    форме значения (`_require_resumable_epoch`).
    """
    dag = _dag_for(legacy_bundle)
    _check_bundle_composition(target_dir, bundle_dir, dag)
    path = Path(target_dir) / bundle_dir / dag[-1][0]
    return blob_sha1(path.read_text(encoding="utf-8"))


#: Имя stage-профиля spec-runner по составу бандла. Полный DAG и
#: `--legacy-bundle=5` якорятся на одном узле (decomposition) — профиль у них
#: общий; 3/4 якорятся на behaviour-spec/design и получают свой.
_STAGE_PROFILE_NAMES: dict[int | None, str] = {
    None: "workstream",
    5: "workstream",
    3: "workstream-legacy3",
    4: "workstream-legacy4",
}


def stage_profile(
    ws_id: str, bundle_dir: str, legacy_bundle: int | None = None
) -> tuple[str, str]:
    """Repo-local stage-профиль spec-runner → (путь в репо-цели, текст).

    devtools#386 (from spec-runner#338): терминальный узел бандла объявлен
    ВНЕШНЕЙ стадией, tasks — его downstream. Тогда `spec approve tasks
    --profile <name>` сам проверяет допуск (узел существует и `approved`),
    сам пишет `traces_to` и пинит `upstream_hashes` на git blob узла — то,
    что прежде доводила нормализация `--conform-approve`.

    Путь узла в профиле выражен плейсхолдером `{ws}`, поэтому профиль один
    на репо и годится любому воркстриму — но только при раскладке по
    умолчанию `workstreams/<ws_id>/spec`. Иную раскладку плейсхолдер не
    выражает, и доставка отказывает, а не кладёт профиль, указывающий мимо
    бандла.

    Мост доставляет профиль вместе с tasks-спекой (`deliver`); стадия
    `tasks` у spec-runner встроенная, её поля взяты из встроенного профиля.
    """
    if bundle_dir != f"workstreams/{ws_id}/spec":
        raise RuntimeError(
            f"bundle_dir={bundle_dir!r}: the spec-runner stage profile "
            f"expresses the node path only as workstreams/{{ws}}/spec, and "
            "this run keeps the bundle elsewhere — `spec approve tasks` would "
            "not find the node. The bridge does not deliver the tasks spec of "
            "such a run: restart the run with the default layout (do not set "
            "--bundle-dir)"
        )
    anchor_filename = _dag_for(legacy_bundle)[-1][0]
    anchor = _node_id(anchor_filename)
    name = _STAGE_PROFILE_NAMES[legacy_bundle]
    text = (
        "# Сгенерировано task_bridge (devtools#386): терминальный узел бандла\n"
        "# — внешняя стадия, tasks — её downstream. Не править руками: мост\n"
        "# сверяет файл с эталоном при каждой доставке.\n"
        f"name: {name}\n"
        "stages:\n"
        f"  - name: {anchor}\n"
        "    external: true\n"
        f'    path: "workstreams/{{ws}}/spec/{anchor_filename}"\n'
        "    upstream: []\n"
        "  - name: tasks\n"
        "    template: tasks.template.md\n"
        "    marker_prefix: SPEC_TASKS\n"
        "    validator: tasks\n"
        f"    upstream: [{anchor}]\n"
    )
    return f"spec/profiles/{name}.yaml", text


def approve_command(ws_id: str, legacy_bundle: int | None = None) -> str:
    """Команда человеческого approve tasks-спеки — одна на все подсказки."""
    name = _STAGE_PROFILE_NAMES[legacy_bundle]
    return f"spec-runner spec approve tasks --profile {name} --spec-prefix {ws_id}-"


def _check_stage_profile(target_dir: str, rel: str, text: str) -> None:
    """Профиль в репо-цели отсутствует или совпадает с эталоном — иначе отказ.

    Чужую правку не перезаписываем молча: профиль общий на репо, и
    расхождение значит, что его кто-то менял намеренно.
    """
    path = Path(target_dir) / rel
    if path.exists() and path.read_text(encoding="utf-8") != text:
        raise RuntimeError(
            f"{path} differs from the bridge's reference — the profile was "
            "edited manually; restore the reference (or delete the file, the "
            "bridge will write it again), then repeat the delivery"
        )


def check_approved(
    target_dir: str,
    ws_id: str,
    bundle_dir: str,
    legacy_bundle: int | None = None,
) -> None:
    """Штамп владельца на tasks-спеке пинует ТЕКУЩИЕ байты узла.

    Проверка, а не нормализация (devtools#386): frontmatter пишет
    spec-runner, мост его не переписывает. Проверяется: `status: approved`,
    `traces_to` начинается с якоря (spec-runner дописывает к нему найденные
    в узле id — это его право, не дефект), `upstream_hashes` ровно
    `{якорь: blob текущих байтов узла}`.

    Чем именно approve сделан, проверка НЕ различает — во frontmatter нет
    поля, называющего профиль. Различать и не нужно: пин = текущие байты
    значит, что узел не менялся с момента пина, а `status` узла лежит в
    тех же байтах. Пин ставит только approve с профилем — байты, чей
    допуск проверил spec-runner. Черновик своего пина не несёт
    (devtools#467): у первой доставки его нет вовсе, у переиздания —
    прежний пин доставленной ревизии. Approve без профиля пин не ставит, и
    отсутствие либо расхождение пина называет команду с профилем; правка
    узла после пина ловится тем же расхождением.

    Состав бандла проверяется В НАЧАЛЕ — отсутствие файла-анкера
    ловится явным RuntimeError с процедурой, не сырым traceback.
    """
    dag = _dag_for(legacy_bundle)
    _check_bundle_composition(target_dir, bundle_dir, dag)
    anchor_filename = dag[-1][0]
    anchor_node_id = _node_id(anchor_filename)
    command = approve_command(ws_id, legacy_bundle)
    rel = Path(target_dir) / "spec" / f"{ws_id}-tasks.md"
    meta, _body = split_frontmatter(rel.read_text(encoding="utf-8"))
    if meta.get("status") != "approved":
        raise RuntimeError(
            f"{rel.name}: status={meta.get('status')!r} — what is delivered is "
            "the stamp of a human approve (invariant 4), first run "
            f"`{command}`"
        )
    anchor = Path(target_dir) / bundle_dir / anchor_filename
    want = {anchor_node_id: blob_sha1_bytes(anchor.read_bytes())}
    traces = meta.get("traces_to")
    if (
        not isinstance(traces, list)
        or not traces
        or traces[0] != anchor_node_id
        or meta.get("upstream_hashes") != want
    ):
        raise RuntimeError(
            f"{rel.name}: the frontmatter carries no signs of an approve with "
            f"the profile (traces_to starts with {anchor_node_id}, "
            f"upstream_hashes = {want}); repeat `{command}`"
        )


# --- Перенос состояния исполнения в переиздание (§I11) --------------------
#
# Формат состояния ЗАПИНОВАН по парсеру spec-runner
# (`src/spec_runner/task.py`) — не по нашему рендеру: писать эти байты
# будет он, а не мы.
#   TASK_HEADER: `^### (<ID>): (.+)$`, где ID — `[A-Z][A-Z0-9]*-\d+`.
#   TASK_META: `(🔴|🟠|🟡|🟢)? (P\d) \| (⬜|🔄|🔍|✅|⏸️)? <STATUS>` — ПЕРВАЯ
#     подходящая строка после заголовка (сканирование до следующего
#     заголовка). Наш рендер пишет плоское `P2 | TODO   Est: 0.5d`, а
#     `update_task_status` на нём делает `re.sub(r"\|\s*(TODO|…)",
#     "| ✅ DONE", …)` — то есть ВСТАВЛЯЕТ эмодзи. Значит нормализовать и
#     переносить надо весь сегмент «эмодзи? + слово», а не одно слово.
#   CHECKLIST_ITEM: `^- \[([ x])\] (.+)$` — ровно колонка 0 и строчная
#     `x`; шире брать нельзя, иначе перенос отметил бы то, что spec-runner
#     за пункт чеклиста не считает вовсе.
_TASK_HEAD_RE = re.compile(r"^### [A-Z][A-Z0-9]*-\d+: ")
_TASK_META_RE = re.compile(
    r"^(?:(?:🔴|🟠|🟡|🟢)\s+)?P\d\s*\|\s*"
    r"(?P<status>(?:(?:⬜|🔄|🔍|✅|⏸️)\s+)?"
    r"(?:TODO|IN_PROGRESS|REVIEW|DONE|BLOCKED))\b",
    re.IGNORECASE,
)
_CHECKLIST_RE = re.compile(r"^(- \[)(?P<mark>[ x])(\] )(?P<text>.+)$")
# Вид, который даёт рендер: к нему нормализуются оба маркера состояния на
# время побайтовой сверки блоков.
_CANON_STATUS = "TODO"


class _DeliveredState(NamedTuple):
    """Состояние исполнения ДОСТАВЛЕННОЙ tasks-спеки (§I11).

    `status_by_block` — state-free блок задачи → сегмент статуса
    мета-строки целиком (`✅ DONE`); `checked` — тексты отмеченных пунктов
    чеклиста. В обоих словарях остаётся только ОДНОЗНАЧНОЕ: блок или
    текст, встретившийся больше одного раза, не переносит ничего.
    """

    status_by_block: dict[str, str]
    checked: frozenset[str]


def _task_bounds(lines: list[str]) -> list[tuple[int, int]]:
    """Границы блоков задач: от `### TASK-NNN:` до следующего заголовка."""
    heads = [i for i, ln in enumerate(lines) if _TASK_HEAD_RE.match(ln)]
    return [
        (start, heads[k + 1] if k + 1 < len(heads) else len(lines))
        for k, start in enumerate(heads)
    ]


def _task_meta(body: list[str]) -> tuple[int, re.Match[str]] | None:
    """Мета-строка задачи (индекс + матч) по канону spec-runner.

    ПЕРВАЯ подходящая строка после заголовка; заголовок (индекс 0) сам
    под `TASK_META` не подходит, но пропускается явно — так же, как это
    делает `update_task_status`.
    """
    for i, line in enumerate(body[1:], start=1):
        m = _TASK_META_RE.match(line)
        if m:
            return i, m
    return None


def _state_free(body: list[str]) -> str:
    """State-free представление блока задачи — предмет сверки §I11.

    Оба маркера состояния НОРМАЛИЗУЮТСЯ к виду рендера (`TODO`, `- [ ]`),
    а не вырезаются: выбросить мета-строку целиком значило бы ослепить
    сравнение к смене приоритета и оценки, живущих в той же строке.
    Заголовок `### TASK-NNN: <title>` в представление ВХОДИТ — из этого и
    следует единственность кандидата (номера задач в спеке различны).
    """
    out = list(body)
    found = _task_meta(out)
    if found is not None:
        i, m = found
        out[i] = out[i][: m.start("status")] + _CANON_STATUS + out[i][m.end("status") :]
    for i, line in enumerate(out):
        c = _CHECKLIST_RE.match(line)
        if c:
            out[i] = f"{c.group(1)} {c.group(3)}{c.group('text')}"
    return "\n".join(out)


def _checklist_texts(lines: list[str]) -> list[str]:
    """Тексты пунктов чеклиста спеки — только ВНУТРИ блоков задач.

    Та же граница, что у spec-runner (`update_checklist_item` считает
    пункты, лишь находясь внутри задачи): `- [ ]` в секции решений design
    пунктом чеклиста не является и в перенос не участвует.
    """
    return [
        c.group("text")
        for start, stop in _task_bounds(lines)
        for c in (_CHECKLIST_RE.match(ln) for ln in lines[start:stop])
        if c is not None
    ]


def _unique(values: list[str]) -> set[str]:
    """Значения, встретившиеся РОВНО один раз."""
    seen: dict[str, int] = {}
    for v in values:
        seen[v] = seen.get(v, 0) + 1
    return {v for v, n in seen.items() if n == 1}


def _delivered_state(delivered: str) -> _DeliveredState:
    """Состояние исполнения доставленной спеки (§I11).

    Единственность — УСЛОВИЕ переноса, а не свойство сегодняшних данных:
    и блок, и текст пункта, встретившиеся дважды, выбрасываются целиком.
    Двусмысленность разрешается чистым результатом, а не догадкой — иначе
    перенос рискнул бы объявить выполненной чужую работу.
    """
    lines = delivered.split("\n")
    bodies = [lines[start:stop] for start, stop in _task_bounds(lines)]
    blocks = [_state_free(b) for b in bodies]
    single = _unique(blocks)
    status_by_block = {}
    for block, body in zip(blocks, bodies, strict=True):
        if block not in single:
            continue
        found = _task_meta(body)
        status_by_block[block] = found[1].group("status") if found else _CANON_STATUS
    marked = {
        c.group("text")
        for start, stop in _task_bounds(lines)
        for c in (_CHECKLIST_RE.match(ln) for ln in lines[start:stop])
        if c is not None and c.group("mark") != " "
    }
    return _DeliveredState(
        status_by_block, frozenset(marked & _unique(_checklist_texts(lines)))
    )


def _carry_execution_state(text: str, delivered: str) -> str:
    """Свежий рендер спеки + состояние исполнения из доставленной спеки.

    Правило §I11: **состояние переносится там, где содержание не
    изменилось**. Кандидат в базовой спеке ищется как блок с тем же
    state-free содержимым — сопоставление идёт ПО БАЙТАМ, а не по
    отдельному ключу. Стабильный ключ в теле есть (`Source: …#<DT-id>`),
    но взять его значило бы завести ВТОРУЮ идентичность задачи рядом с
    байтами, и расходились бы они ровно там, где перенумеровался
    `**Depends on:**`, — вместо одного правила стало бы два, дающих разные
    ответы на один вопрос.

    Отметка пункта переносится независимо от статуса объемлющей задачи:
    задача, у которой переформулирован один пункт, не теряет отметок
    остальных. Условие — единственность текста пункта И в базовой спеке,
    И в новом рендере.

    Перенос ЧИСТЫЙ: результат — функция двух текстов, длина блоков не
    меняется. Значит повторный заход по тому же намерению (тот же base,
    тот же рендер) даёт те же байты, и `tasks_blob` §I3 воспроизводится.
    """
    return _carry_execution_state_with_report(text, delivered).text


@dataclass(frozen=True)
class _CarryResult:
    text: str
    matched_tasks: int
    total_tasks: int
    carried_checked_items: int
    total_checked_items: int
    #: (заголовок прежней задачи, её статус, вид) — начатые задачи, чей блок
    #: не сопоставился и статус НЕ перенесён (devtools#541); вид `changed` —
    #: задача в переиздании есть, `removed` — её DT в переиздании нет.
    lost_status: tuple[tuple[str, str, str], ...] = ()


def _source_dt(body: list[str]) -> str | None:
    """DT-источник блока задачи (`Source: …#DT-NN`); у легаси-спеки — None."""
    for line in body:
        m = _TASK_SOURCE_RE.match(line)
        if m is not None:
            return m.group(1)
    return None


def _lost_status(
    delivered_lines: list[str], fresh_lines: list[str], carried_blocks: set[str]
) -> tuple[tuple[str, str, str], ...]:
    """Задачи доставленной спеки со статусом сверх `TODO`, чей блок в
    переиздании не опознан (devtools#541).

    Только ОТЧЁТ, не перенос: номер задачи здесь — подпись для человека,
    а не вторая идентичность рядом с байтами (§I11). Перенести `DONE` на
    изменённый блок значило бы утверждать выполненным то, чего прежняя
    работа не делала; промолчать — оплатить её повторно. Решает человек,
    одобряющий ревизию. Удалённая задача называется отдельно (терм. ревью
    #552): «восстановите статус» про неё ложно — восстанавливать негде. Без
    строки `Source` (легаси-спека) удаление не отличить, и задача остаётся
    `changed` — то есть требование проверить, а не молчание."""
    fresh_dts = {
        _source_dt(fresh_lines[start:stop]) for start, stop in _task_bounds(fresh_lines)
    }
    lost = []
    for start, stop in _task_bounds(delivered_lines):
        body = delivered_lines[start:stop]
        found = _task_meta(body)
        if found is None:
            continue
        status = found[1].group("status")
        if status.upper().endswith(_CANON_STATUS):
            continue
        if _state_free(body) not in carried_blocks:
            dt = _source_dt(body)
            kind = "removed" if dt is not None and dt not in fresh_dts else "changed"
            lost.append((body[0].removeprefix("### "), status, kind))
    return tuple(lost)


def _carry_execution_state_with_report(text: str, delivered: str) -> _CarryResult:
    """То же правило §I11 плюс счётчик сопоставленных блоков."""
    prev = _delivered_state(delivered)
    delivered_lines = delivered.split("\n")
    total_checked = sum(
        1
        for start, stop in _task_bounds(delivered_lines)
        for line in delivered_lines[start:stop]
        if (item := _CHECKLIST_RE.match(line)) is not None and item.group("mark") != " "
    )
    lines = text.split("\n")
    bounds = _task_bounds(lines)
    carryable = prev.checked & _unique(_checklist_texts(lines))
    out = list(lines)
    matched = 0
    carried_blocks: set[str] = set()
    for start, stop in bounds:
        body = list(lines[start:stop])
        block = _state_free(body)
        was = prev.status_by_block.get(block)
        found = _task_meta(body)
        if was is not None and found is not None:
            matched += 1
            carried_blocks.add(block)
            i, m = found
            body[i] = body[i][: m.start("status")] + was + body[i][m.end("status") :]
        for i, line in enumerate(body):
            c = _CHECKLIST_RE.match(line)
            if c is not None and c.group("text") in carryable:
                body[i] = f"{c.group(1)}x{c.group(3)}{c.group('text')}"
        out[start:stop] = body
    return _CarryResult(
        "\n".join(out),
        matched,
        len(bounds),
        len(carryable),
        total_checked,
        _lost_status(delivered_lines, lines, carried_blocks),
    )


def _carried_pin(carry_from: str | None, anchor_node_id: str) -> str | None:
    """Пин анкера из доставленной tasks-спеки, либо None.

    DEC-008 spec-runner: пин ставит только одобрение этой стадии, и
    переиздание не освежает его «за спиной» — расхождение прежнего пина с
    новыми байтами и есть сигнал stale-каскада до approve. Пин по чужому
    ключу (прежний анкер другого режима) не переносится: он был бы пином
    не прямого upstream.
    """
    if not carry_from:
        return None
    try:
        meta, _ = split_frontmatter(carry_from)
    except ValueError:
        # Нечитаемая прежняя спека — переносить нечего; её разбирает §I8
        # (ветки unavailable), доставке она не помеха.
        return None
    pins = meta.get("upstream_hashes")
    if not isinstance(pins, dict):
        return None
    pin = pins.get(anchor_node_id)
    return pin if isinstance(pin, str) and pin else None


def deliver(
    target_dir: str,
    repo_slug: str,
    ws_id: str,
    subject: str,
    bundle_dir: str,
    base_ref: str,
    ops: Ops,
    generated_at: str | None = None,
    legacy_bundle: int | None = None,
    profile: str | None = None,
    branch: str | None = None,
    version: int = 1,
    expected_base_sha: str | None = None,
    carry_from: str | None = None,
    report_carry: bool = False,
    before_commit: Callable[[dict], None] | None = None,
    after_commit: Callable[[dict], None] | None = None,
    s8_verdicts: bytes | None = None,
) -> int:
    """Пишет tasks-спеку с S8 evidence и открывает один draft-PR.

    Fail-closed по образцу S1 runner'а: грязный target — отказ (иначе
    commit_paths закоммитил бы рядом с чужими правками). База освежается
    ДО создания ветки — спека генерируется из вмерженного бандла, не из
    случайного состояния чекаута.

    Порядок «чтение анкера → рендер tasks» прежний по смыслу, хотя штампа
    в нём больше нет: блоб анкера — факт доставки (леджер, §I3.1) и обязан
    считаться с тех байтов, что лежат в base к моменту доставки. В пин
    спеки он не идёт: пин черновика — перенесённый из доставленной
    ревизии либо никакой, новый ставит `spec approve --profile`
    (devtools#467). Раньше между чтением и рендером стоял штамп, менявший
    байты терминального узла активного DAG
    (@id:spec-bridge-approve-conformance).

    `legacy_bundle` (Task 7 плана acceptance-node) выбирает активный DAG
    через `_dag_for`: `None` — полный (якорь decomposition, два upstream-
    пина: design и acceptance); `3`/`4` — точный префикс (бандл авторен до
    раскатки design/decomposition-узла) — файлы терминального узла ЗА
    пределами префикса не читаются вовсе; `5` — `_BUNDLE_DAG_LEGACY5`
    (бандл авторен до раскатки acceptance-узла — decomposition этой эры
    пинует только design, но DT-путь идёт тем же образом, что и на полном
    DAG).

    `profile` (опционально): путь профиля относительно `target_dir` — тот
    же, что получит `gate_check_candidate` в раннере (`state.profile`), не
    захардкоженный `profiles/team-exp.yaml`. Для каждого узла из набора
    ``("design", "acceptance", "decomposition")``, входящего в АКТИВНЫЙ DAG,
    доставка отказывает, если ФАКТИЧЕСКИЙ профиль target-репо не
    декларирует этот узел — та же процедура, что у `stopped_preflight` раннера
    (`governance.policy_sources.target_profile_declares`): соседний репо
    может нести старую копию файла того же имени без
    design/acceptance/decomposition.
    `profile=None` (дефолт) — проверка пропускается; CLI (`main`) всегда
    передаёт `state.profile`.

    `branch`/`version` (Task 7 плана supersede): `deliver_superseded`
    доставляет переиздание в СВОЮ ветку `spec/<ws-id>-tasks-v<N>` с
    возросшим `version:` во frontmatter — обычная доставка (`deliver_for_run`)
    не передаёт ни того, ни другого, и получает прежние дефолты
    (`spec/<ws-id>-tasks`, `version: 1`).

    УДАЛЕНО вместе со штампом (§I7): `approved_by`/`approved_at`,
    `restamp_nodes`, `--approval-pr`. Доставка бандла не касается вовсе —
    ни одного его файла нет в её коммите, и подписи она не ставит.
    Исторически здесь было: множество node-id,
    которые менял correction-PR; на уже approved-узле ИЗ ЭТОГО МНОЖЕСТВА
    подпись перезаписывается его фактами, остальные узлы сохраняют
    исходный провенанс (полное обоснование — докстринг
    `stamp_bundle_approved`). `deliver_for_run` аргумента не передаёт, и
    весь обычный путь — файлы, ветка, PR, содержимое штампа — прежний.

    `carry_from` — байты УЖЕ ДОСТАВЛЕННОЙ tasks-спеки (из base по
    `base_sha` намерения), из которых переиздание переносит состояние
    исполнения: `_carry_execution_state`. Рендер детерминирован по бандлу
    и о предыдущей доставке не знает ничего, поэтому без этого аргумента
    переиздание воркстрима, где часть задач уже выполнена, возвращало все
    `✅ DONE` в `TODO`, а все `- [x]` — в `- [ ]` (живой дефект
    spec-runner#409): state DB помнит успешные задачи, файл больше нет, и
    следующий прогон встаёт на `state_spec_mismatch`. Из тех же байтов
    берётся и пин черновика (`_carried_pin`, devtools#467): переиздание
    несёт пин доставленной ревизии, а не новые байты анкера.
    `deliver_for_run` аргумента не передаёт (спеки в base ещё нет —
    переносить нечего), и черновик первой доставки идёт без пина.

    `report_carry` отличает supersede с подтверждённо отсутствующей
    базовой спекой от обычной v1-доставки: первый случай пишет
    durable-отчёт `0/N`, второй вообще не включает механику §I11.

    `before_commit`/`after_commit` (Task 7b плана supersede) — два хука
    переиздания, намеренно РАЗДЕЛЁННЫЕ коммитом:

    - `before_commit` вызывается сразу после записи файла спеки и ДО
      `commit_paths` с `tasks_blob` — ожидаемым блобом спеки. Записать
      его вместе с `head_sha` (после коммита) нельзя: тогда состояние
      «коммит есть, `head_sha: null`» всегда приходит и с
      `tasks_blob: null`, и строка §I3.1 «`null` + подходящий коммит →
      ПРИНЯТЬ его» недостижима — восстановлению не с чем сравнивать блоб.
    - `after_commit` вызывается РОВНО между `commit_paths` и
      `push_branch` с `head_sha` и `anchor_blob` (фактический блоб
      терминального узла в base — факт леджера §I3.1; в пин спеки он не
      идёт, devtools#467). §I3 требует
      durable-записи `head_sha` до push: падение между коммитом и push
      иначе оставляет ревизию без единственного факта, по которому её
      опознают в ветке.

    Отказ внутри любого из хуков прерывает доставку ДО push — это
    корректное состояние, его разбирает реконсиляция. `None` у обоих
    (дефолт) — поведение обычной доставки байт-в-байт прежнее.

    `s8_verdicts` — точные байты ``gate-verdicts/v1``, собранные S8 этого
    же прогона. Когда аргумент передан, evidence пишется в
    ``workstreams/<ws-id>/evidence/s8-gate-verdicts.jsonl`` и входит в
    ТОТ ЖЕ ``commit_paths``, что tasks-спека: отдельного evidence-коммита
    и отдельного PR нет. Прямой/legacy-вызов ``deliver`` может не передать
    аргумент; штатный ``deliver_for_run`` передаёт его обязательно.
    """
    if ops.is_dirty(target_dir):
        raise RuntimeError(
            f"target_dir {target_dir!r} is dirty — the spec delivery was not started"
        )
    ops.checkout_and_pull(target_dir, base_ref)
    if expected_base_sha is not None:
        # Гейт §I12 обязан судить ТО ЖЕ состояние base, которое уйдёт в
        # доставку. Между его чтением и этим pull'ом база могла проехать —
        # и тогда гейт судил не то, что доставляют: в одну сторону он
        # пропустил бы DAG, который уже откатился в долг, в другую отказал
        # бы по состоянию, которого в base больше нет. Пин закрывает окно
        # положительной сверкой, а не надеждой на то, что между двумя
        # чтениями ничего не произошло.
        actual = ops.rev_parse(target_dir, base_ref)
        if actual != expected_base_sha:
            raise RuntimeError(
                f"base {base_ref} moved between the gate and the delivery: "
                f"the gate judged {expected_base_sha}, now it is {actual}. "
                "Nothing was created; repeat the call — the gate will be "
                "recomputed against the current base"
            )
    # Существование и чтение бандла — строго ПОСЛЕ чекаута базы (приёмка
    # PR #96, major): до него чекаут мог стоять на произвольной ветке, и
    # спека сгенерировалась бы из невмерженной ревизии бандла. Тот же
    # порядок — для гарда состава и preflight профиля ниже (инвариант
    # приёмки PR #96, Task 7): ПОСЛЕ checkout_and_pull, ДО ensure_branch.
    dag = _dag_for(legacy_bundle)
    base = Path(target_dir) / bundle_dir
    _check_bundle_composition(target_dir, bundle_dir, dag)
    # Stage-профиль (devtools#386) — ДО ветки, как и прочие гарды: отказ
    # по раскладке или по чужой правке профиля не оставляет target на
    # ветке доставки. Пишется ниже, тем же коммитом, что и спека.
    profile_rel, profile_text = stage_profile(ws_id, bundle_dir, legacy_bundle)
    _check_stage_profile(target_dir, profile_rel, profile_text)
    behaviour = base / "15-behaviour-spec.md"
    # Preflight: та же проверка, что стопит раннер `stopped_preflight`'ом —
    # target-профиль может не декларировать design/acceptance/decomposition
    # вовсе (старая копия того же имени у соседнего репо), и доставка не
    # имеет права молча анкериться на узле, которого активный профиль этого
    # репо не признаёт. Проверяются ровно узлы, входящие в АКТИВНЫЙ dag —
    # `--legacy-bundle=3` не требует ни одного из трёх, `=4` требует
    # design, `=5` требует design и decomposition (без acceptance — узла
    # этой эры ещё нет), полный DAG требует все три.
    if profile is not None:
        for node in ("design", "acceptance", "decomposition"):
            if any(
                _node_id(fname) == node for fname, _ in dag
            ) and not target_profile_declares(target_dir, profile, node):
                raise RuntimeError(
                    f"{Path(target_dir) / profile} does not declare node "
                    f"'{node}' — {PREFLIGHT_PROCEDURE_HINT}"
                )
    # Валидация DT-пути (полный DAG, Task 8 плана decomposition-node) —
    # ЗДЕСЬ, ПОСЛЕ existence/composition-гардов и ДО ensure_branch/
    # доставки: отказ (невалидный граф DT) не должен
    # оставлять target на чужой ветке с незакоммиченными правками —
    # dirty-гард заблокировал бы повторную доставку. verify-DT больше не
    # отказ: verify-first доставлен (spec-runner#367 закрыт 2026-09-07),
    # мост рендерит их задачами `**Mode:** verify_first`. Ветвление — по
    # составу АКТИВНОГО DAG (Task 7 плана acceptance-node), не по
    # `legacy_bundle is None`: `--legacy-bundle=5` тоже несёт decomposition
    # (старая эра до раскатки acceptance-узла) и обязан идти DT-путём с той
    # же валидацией графа.
    if any(_node_id(fname) == "decomposition" for fname, _ in dag):
        decomposition_pre = (base / "30-decomposition.md").read_text(encoding="utf-8")
        behaviour_pre = behaviour.read_text(encoding="utf-8")
        try:
            selector_policy = target_selector_policy(target_dir)
        except ValueError as exc:
            graph_errors = [f"selector dictionary: {exc}"]
        else:
            graph_errors = decomposition_guard.graph_findings(
                behaviour_pre,
                decomposition_pre,
                selector_policy=selector_policy,
                lang="en",
            )
        if graph_errors:
            raise RuntimeError(
                "decomposition: the DT graph is invalid:\n"
                + "\n".join(f"- {e}" for e in graph_errors)
            )
        # verifies: существование пути на диске НЕ проверяется здесь
        # (round 11 ревью PR #161 — откат ошибочного round-10 решения:
        # владелец файла из verifies, по конструкции этого инварианта
        # (graph_findings, closure-проверка), создаёт файл ПОСЛЕ доставки
        # tasks-спеки — своей задачей в исполнении, а не до неё; проверка
        # существования на момент deliver() ломала бы доставку ЛЮБОГО
        # бандла, где verify-DT наблюдает файл более поздней задачи).
        # Существование файла В МОМЕНТ ПРОГОНА — забота spec-runner
        # (spec-runner#402), не гейта доставки.
        #
        # ЧЕСТНАЯ формулировка того, что graph_findings реально
        # гарантирует про verifies (round 11 ревью PR #161, минор —
        # предыдущая версия этого комментария заявляла более сильную
        # гарантию, которой нет): FATAL — ЕСЛИ у пути есть владелец
        # (checked_by), он обязан быть в транзитивном замыкании depends_on
        # наблюдающей задачи (round 9). Путь БЕЗ ВЛАДЕЛЬЦА ВООБЩЕ
        # (сирота) — тоже FATAL с devtools#767: такой бандл не
        # доставляется.
    branch = branch or f"spec/{ws_id}-tasks"
    ops.ensure_branch(target_dir, branch)
    # Анкер — терминальный узел АКТИВНОГО DAG (не хардкод design/behaviour).
    # Читается как есть: доставка бандла НЕ КАСАЕТСЯ (§I7), поэтому байты
    # анкера — ровно те, что лежат в base, и «стухнуть» им уже не от чего.
    # design_text
    # (для секции резолюций) — из 20-design.md, но только когда design
    # входит в активный DAG; на 3-узловом легаси-бандле design в нём нет
    # вовсе, секция резолюций не рендерится.
    anchor_node_id = _node_id(dag[-1][0])
    anchor_text = (base / dag[-1][0]).read_text(encoding="utf-8")
    design_blob = blob_sha1(anchor_text)
    # Пин ЧЕРНОВИКА — не блоб анкера (devtools#467): переиздание несёт
    # пин доставленной ревизии, первая доставка — никакого. Блоб анкера
    # остаётся фактом доставки (леджер, §I3.1), в спеку он не идёт.
    draft_pin = _carried_pin(carry_from, anchor_node_id)
    design_text = (
        (base / "20-design.md").read_text(encoding="utf-8")
        if any(_node_id(fname) == "design" for fname, _ in dag)
        else ""
    )
    # acceptance_text (Task 8 плана acceptance-node) — тот же канон, что
    # design_text: только когда узел acceptance входит в активный DAG
    # (полный DAG; `--legacy-bundle=5` его не несёт — эра до раскатки
    # acceptance-узла).
    acceptance_text = (
        (base / "25-acceptance.md").read_text(encoding="utf-8")
        if any(_node_id(fname) == "acceptance" for fname, _ in dag)
        else ""
    )
    scenarios = parse_behaviour(behaviour.read_text(encoding="utf-8"))
    # Локальное время С офсетом (не naive `datetime.now()`): spec-runner
    # пишет tz-aware `approved_at` на approve, и сравнение naive/aware
    # штампов неопределено (devtools#157 — живая аномалия «approve раньше
    # генерации» в kapelle).
    stamp = generated_at or datetime.now().astimezone().isoformat(timespec="seconds")
    if any(_node_id(fname) == "decomposition" for fname, _ in dag):
        # DT-путь (Task 8 плана decomposition-node, обобщено Task 7 плана
        # acceptance-node на `--legacy-bundle=5`): состав задач решён
        # tech-lead-узлом и уже проверен graph_findings выше; здесь только
        # парсинг тела DT-задач и джойн BEH →
        # checked_by.
        # Барьер среза 1 (devtools#282) СНЯТ срезом 2 вместе с переносом,
        # а не раньше него: он стоял ровно потому, что мост принял бы
        # объявленные результаты и молча потерял их при рендере по старому
        # контракту. Теперь их переносит `render_tasks_dt`, а доказывает
        # перенос пост-условие `_assert_delivers_projected` — сначала на
        # рендере, затем ПОВТОРНО на тексте после переноса состояния §I11
        # (ниже): между рендером и записанным файлом лежит ещё один
        # писатель, и «строка была отрендерена» про записанный файл не
        # утверждает ничего.
        dt_tasks, _form_findings = decomposition_guard.parse_dt_tasks(anchor_text)
        text = render_tasks_dt(
            ws_id=ws_id,
            subject=subject,
            bundle_path=f"{bundle_dir}/30-decomposition.md",
            scenarios=scenarios,
            dt_tasks=dt_tasks,
            generated_at=stamp,
            anchor_blob=draft_pin,
            design_text=design_text,
            acceptance_text=acceptance_text,
            version=version,
            scenarios_code=_scenarios_code(base),
        )
        projected = dt_tasks
    else:
        projected = []
        text = render_tasks(
            ws_id=ws_id,
            subject=subject,
            bundle_path=f"{bundle_dir}/15-behaviour-spec.md",
            scenarios=scenarios,
            generated_at=stamp,
            design_blob=draft_pin,
            design_text=design_text,
            anchor_node_id=anchor_node_id,
            version=version,
        )
    carry_report: dict[str, object] | None = None
    if carry_from is not None or report_carry:
        # Состояние исполнения переносится ПОСЛЕ рендера и ДО записи:
        # `tasks_blob` (§I3.1) обязан считаться по ФАКТИЧЕСКИМ байтам
        # файла, иначе возобновление не опознало бы собственный коммит.
        carried = _carry_execution_state_with_report(text, carry_from or "")
        text = carried.text
        # Перенос состояния — ВТОРОЙ писатель этого текста. Он работает с
        # пунктами чек-листа, то есть ровно с тем носителем, в который
        # срез 2 кладёт обязательства; проверка «после рендера» про
        # результат его работы не утверждает ничего.
        _assert_delivers_after_carry(projected, text)
        carry_report = {
            "matched_tasks": carried.matched_tasks,
            "total_tasks": carried.total_tasks,
            "carried_checked_items": carried.carried_checked_items,
            "total_checked_items": carried.total_checked_items,
            "lost_status": [list(pair) for pair in carried.lost_status],
        }
    rel = f"spec/{ws_id}-tasks.md"
    out = Path(target_dir) / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    commit_paths = [rel]
    profile_out = Path(target_dir) / profile_rel
    if not profile_out.exists():
        profile_out.parent.mkdir(parents=True, exist_ok=True)
        profile_out.write_text(profile_text, encoding="utf-8")
        commit_paths.append(profile_rel)
    if s8_verdicts is not None:
        evidence_rel = (
            Path("workstreams") / ws_id / "evidence" / "s8-gate-verdicts.jsonl"
        ).as_posix()
        evidence_out = Path(target_dir) / evidence_rel
        evidence_out.parent.mkdir(parents=True, exist_ok=True)
        evidence_out.write_bytes(s8_verdicts)
        commit_paths.append(evidence_rel)
    if before_commit is not None:
        # ДО коммита (§I3.1): ожидаемый блоб спеки обязан быть в намерении
        # раньше, чем появится коммит, — иначе падение между коммитом и
        # записью head_sha оставляет ревизию неопознаваемой.
        facts: dict[str, object] = {"tasks_blob": blob_sha1(text)}
        if carry_report is not None:
            facts["carry"] = carry_report
        before_commit(facts)
    # Коммитом уходит tasks-спека и, на штатном spec-loop пути, S8 evidence
    # того же цикла. Файлы БАНДЛА в diff доставки не входят вовсе (§I7):
    # доставка проверяет одобренность, а не создаёт её.
    ops.commit_paths(
        target_dir,
        commit_paths,
        f"spec: {ws_id} tasks (draft) (fleet-agent)",
    )
    if after_commit is not None:
        # Между коммитом и push (§I3): падение здесь оставляет коммит
        # опознаваемым. `anchor_blob` — ФАКТИЧЕСКИЙ блоб терминального
        # узла в base; пином спеки он не является (devtools#467).
        after_commit(
            {
                "head_sha": ops.rev_parse(target_dir, "HEAD"),
                "anchor_blob": design_blob,
            }
        )
    ops.push_branch(target_dir, branch)
    evidence_note = (
        "The S8 verdicts of this same cycle are attached as evidence by the "
        "same commit; there is no separate evidence PR.\n\n"
        if s8_verdicts is not None
        else ""
    )
    lost = (carry_report or {}).get("lost_status") or []
    lost_note = _lost_status_note(lost) + "\n\n" if lost else ""
    body = lost_note + (
        f"Draft tasks.md spec from the behaviour-spec of bundle {ws_id} "
        f"({bundle_dir}/15-behaviour-spec.md), generated by task_bridge.\n\n"
        "This PR does not touch the bundle files: the delivery only CHECKS "
        "that the nodes are approved (§I7, §I12); a human approves them by "
        "merging the candidate PR.\n\n"
        + evidence_note
        + "The spec is managed: `status: draft` is NOT executed under "
        "strict governance — the approve (the move to approved) is done by "
        "a human in the owning repo: "
        f"`{approve_command(ws_id, legacy_bundle)}` "
        f"(the stage profile `{profile_rel}` travels with this same PR), then "
        "the approve is delivered by "
        "`make behaviour-tasks ARGS='--run-id <id> --deliver-approve'`, "
        f"execution — `spec-runner run --strict --spec-prefix={ws_id}-`."
    )
    return ops.create_draft_pr(
        target_dir,
        repo_slug,
        branch,
        f"spec: {ws_id} tasks (draft) — {subject}",
        body,
        "",
    )


def _delivered_anchor(
    state: RunState,
    ops: Ops,
    facts: dict,
    legacy_bundle: int | None,
) -> str | None:
    """Anchor уже доставленного PR — blob анкера в его head-коммите (§I2).

    Реконсиляция принимает доставку, которую этот вызов НЕ делал: её
    байты лежат в коммите PR-а, а после мержа лягут в base. Значит anchor
    не надо пересчитывать — его надо ПРОЧИТАТЬ там, где он существует.

    Пересчитать его по сегодняшнему дереву было бы НЕВЕРНО: считался бы
    ТЕКУЩИЙ
    апстрим, который у более ранней доставки мог уже уехать вперёд
    доставленного, — и §I5 объявил бы «апстрим не менялся» ложно, то есть
    стал бы fail-open ровно в том гейте, ради которого anchor вводится.

    `None` — факт недоступен (PR без `headRefOid`; объект не подтянут в
    локальный клон): доставка НЕ падает, переиздание уйдёт §6-путём
    (`comparison: unavailable`) — как и до появления записи anchor'а.
    """
    head = facts.get("headRefOid")
    if not head:
        return None
    dag = _dag_for(legacy_bundle)
    return ops.blob_in_commit(
        state.target_dir, head, f"{state.bundle_dir}/{dag[-1][0]}"
    )


def _delivered_content_anchor(
    state: RunState,
    ops: Ops,
    facts: dict,
    legacy_bundle: int | None,
) -> str | None:
    """`content_anchor` уже доставленного PR — из байтов его head-коммита.

    Тот же довод, что у `_delivered_anchor`: реконсиляция принимает
    доставку, которую этот вызов не делал, поэтому содержание читается
    там, где оно существует. Текущий base сюда не годится по другой
    причине, чем раньше: со снятием штампа байты бандла доставка не
    меняет вовсе, зато апстрим мог уехать вперёд ПОСЛЕ той доставки — и
    §I5 объявил бы «содержание не менялось» по состоянию, которого та
    доставка не видела.

    Читается СОДЕРЖИМОЕ (`ops.show_file`), а не blob-хеши: канонизация
    работает с текстом frontmatter, хеша ей мало.

    `None` — факт недоступен (нет `headRefOid`, объект не подтянут в
    клон, frontmatter не разобрать): переиздание уйдёт §6-путём
    (`comparison: unavailable`), как и без записи вовсе. Тот же
    сознательный fail-open, что у `_delivered_anchor`.
    """
    head = facts.get("headRefOid")
    if not head:
        return None
    dag = _dag_for(legacy_bundle)
    with tempfile.TemporaryDirectory(prefix="delivered-content-") as tmp:
        shadow = Path(tmp) / "target"
        (shadow / state.bundle_dir).mkdir(parents=True)
        for fname, _ in dag:
            text = ops.show_file(state.target_dir, head, f"{state.bundle_dir}/{fname}")
            if text is None:
                return None
            (shadow / state.bundle_dir / fname).write_text(text, encoding="utf-8")
        if state.brief is not None:
            source_paths = state.brief.get("source_paths")
            if not isinstance(source_paths, list) or not all(
                isinstance(path, str) for path in source_paths
            ):
                return None
            for relative in source_paths:
                data = ops.show_file_bytes(
                    state.target_dir,
                    head,
                    f"{state.bundle_dir}/{relative}",
                )
                if data is None:
                    return None
                destination = shadow / state.bundle_dir / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)
        try:
            return _content_anchor(
                str(shadow), state.bundle_dir, legacy_bundle, state.brief
            )
        except ValueError:
            return None


def _approved_dag_or_refuse(
    state: RunState, ops: Ops, legacy_bundle: int | None
) -> str:
    """Гейт §I12 и реконсиляция волны — общее начало трёх доставок.

    Гейтируемые ПУТИ КОНТРАКТА контракт называет поимённо: первая
    доставка (`deliver_for_run`), `--supersede` и `--replace-revision`
    (обе последние входят через `deliver_superseded`). `--deliver-approve`
    сюда НЕ входит — он доставляет штамп tasks-спеки и узлов бандла не
    судит.

    Путь контракта и место вызова — РАЗНЫЕ множества, и считать их одним
    числом нельзя (ревью #194): путей три, функций-вызывателей две, а
    потребителей предиката `read_dag_state` больше — к гейту добавилась
    диагностика no-op'а. Поэтому здесь и в `read_dag_state` перечислено
    поимённо, а не посчитано.


    Нормативный порядок §I2 целиком, и границу между шагами 2 и 3 стирать
    нельзя:

    1. гейт зовёт `read_dag_state` — И ТОЛЬКО ЕГО. Предикат здесь не
       применяется и второй его редакции не заводится: понадобится
       изменить, что считается честной одобренностью, — менять надо одно
       место, и оба потребителя обязаны прочитать новое без правки у
       себя;
    2. не сошёлся — отказ БЕЗ единой записи. Диагностика собирается из
       того, что вернул гейт: каждый непроходящий узел со статусом и
       процедурой, а неустановленный факт — отдельной формулировкой, без
       приписывания причины;
    3. сошёлся — реконсилируется открытая волна, и только ПОСЛЕ её
       durable-записи начинаются delivery-эффекты.

    Совпадение intent частью approval-гейта НЕ является: гейт судит о DAG
    (одобрены ли узлы), реконсиляция — о записи прежнего прохода (чем он
    кончился). Разные предметы, разное время, и статус волны в решении о
    допуске не участвует вовсе — доставка над воркстримом без единой
    записи волны проходит ровно так же.

    Права одобрять доставке это не возвращает: она ЧИТАЕТ чужой предикат
    и записывает вывод из него. Записать вывод — бухгалтерия, а не
    одобрение; §I7 запрещает первое и о втором не говорит.

    Возвращает SHA базы, КОТОРУЮ СУДИЛ, — доставка пинуется им. Гейт
    читает узлы в base (`git show <base>:<путь>`), а доставка читает
    рабочее дерево после своего `checkout_and_pull`; пока между ними может
    проехать pull, гейт судит не то, что доставляют.

    Неизвестная база — отказ, а не пустой пин: `deliver()` пропускает
    сверку при `None`, то есть молчащий `rev_parse` СНИМАЛ бы защиту
    ровно в тот момент, когда о состоянии базы ничего не известно
    (fail-open, минор ревью #191, круг 2). Поэтому возврат — `str`, и
    отсутствие SHA терминально здесь.

    **Состав раньше суждения о составе** (минор третьего круга ревью
    #191) — тот же порядок, что у `--approve-node`. Гейт читает узлы
    активного DAG в base, и на забытом `--legacy-bundle` файла просто
    нет: `read_dag_state` честно отвечает «факт не установлен», а
    диагностика зовёт ПОВТОРИТЬ вызов — повтор же не поможет никогда,
    состав каталога от повторов не меняется. Гвард состава отвечает на
    это первым и называет файл и процедуру; без него он оказывался
    недостижим.
    """
    dag = _dag_for(legacy_bundle)
    _check_bundle_composition(state.target_dir, state.bundle_dir, dag)
    verdict = read_dag_state(state, ops, dag)
    if verdict.evidence is None:
        if verdict.forbidden:
            raise RuntimeError(
                "the discovery source of the active DAG is forbidden — the "
                f"delivery was not started: {verdict.forbidden}. Restore the "
                "original source bytes or create a new workstream/run with a "
                "different ws-id; repeating without a fix will not help"
            )
        if verdict.unresolved:
            raise RuntimeError(
                "the state of the active DAG is not established, the delivery "
                f"was not started: {verdict.unresolved}. Nothing was written; "
                "repeat the call"
            )
        raise RuntimeError(
            "the active DAG is not approved as a whole — the delivery was not "
            "started (§I12; a node is approved by a human merging the "
            "candidate PR):\n"
            + "\n".join(f"- {debt.render()}" for debt in verdict.debts)
        )
    reconcile_wave_after_approved_dag(state, verdict.evidence)
    # SHA базы, которую гейт СУДИЛ: доставка пинуется им и отказывает, если
    # между двумя чтениями база проехала.
    base_ref = state.base_ref or "master"
    judged = ops.rev_parse(state.target_dir, base_ref)
    if judged is None:
        raise RuntimeError(
            f"rev_parse {base_ref} in {state.target_dir!r} gave no SHA — "
            "the base judged by the §I12 gate is unknown and there is nothing "
            "to pin the delivery to; the delivery was not started"
        )
    return judged


def _s8_verdicts(state: RunState) -> bytes:
    """S8 evidence прогона — байты, которые уйдут в tasks-PR; нет — отказ.

    S8 завершился раньше доставки и перенёс обязательный verdict-файл из
    transient `.steward/` в durable ledger прогона. Читается ДО
    write-ahead записи и любых delivery-эффектов: потерянный локальный
    артефакт не должен породить tasks-PR без обещанного evidence. Общий
    для первой доставки (`deliver_for_run`), доставки из NSD и
    возобновления NSD-ревизии — ревизия из NSD первой дойдёт до base.
    """
    verdicts_path = run_dir(state.run_id) / "s8-gate-verdicts.jsonl"
    try:
        return verdicts_path.read_bytes()
    except (OSError, ValueError) as exc:
        raise RuntimeError(
            f"S8 verdicts of the run are unavailable: {verdicts_path} — "
            "the delivery was not started"
        ) from exc


def deliver_for_run(
    state: RunState,
    ops: Ops,
    legacy_bundle: int | None = None,
) -> int:
    """Идемпотентная доставка tasks-спеки для прогона (кнопка spec-loop).

    Durable reconciliation поверх неидемпотентного `deliver()` (дизайн-
    решение владельца 2026-09-07): op ``tasks-deliver`` в `run.json`
    ведётся write-ahead (`started` ДО эффектов), а перед любой доставкой
    ищется уже созданный PR по ветке ``spec/<ws-id>-tasks`` — повтор
    НИКОГДА не создаёт PR заново, в каком бы состоянии op ни застал
    прогон (new/started/completed).

    Оба завершения op пишут ДВА поля, отвечающих на разные вопросы:

    - `anchor` — точный blob терминального узла в base (§I2):
      идентичность доставленных байтов;
    - `content_anchor` — канонический signature-free хэш DAG (§I5):
      менялось ли СОДЕРЖАНИЕ апстрима. Без него `prev_op` у v1 всегда без
      сверки, и ПЕРВОЕ переиздание любого воркстрима уходит в
      compatibility-случай §6: `--supersede` сразу после обычной доставки
      завёл бы v2 с новой веткой и PR-ом вместо бесследного no-op.

    Источник значений у двух завершений разный — новая доставка знает их
    изнутри (`after_commit`, из того же состояния дерева, что ушло в
    коммит), реконсиляция читает доставленные байты из head-коммита PR-а
    (`_delivered_anchor` / `_delivered_content_anchor`).

    Возвращает номер PR; любое препятствие — RuntimeError (fail-closed,
    вызывающая сторона печатает и выходит ненулевым RC).
    """
    if state.status != "completed":
        raise RuntimeError(
            f"run {state.run_id!r} has status {state.status!r}, 'completed' "
            "is required — finish the run first (resume/verify)"
        )
    # Гард грязного дерева стоит ПЕРЕД pull'ом, а не после (минор ревью
    # #191, круг 2): `checkout_and_pull` по грязному target_dir — сам по
    # себе эффект, и он либо упирается в конфликт посреди чекаута, либо
    # уносит чужую незакоммиченную работу. Тот же порядок у переиздания
    # (`deliver_superseded`), и расходиться им незачем: гард внутри
    # `deliver()` ниже стоит позади СВОЕГО pull'а и этот, первый, не
    # прикрывает.
    if ops.is_dirty(state.target_dir):
        raise RuntimeError(
            f"target_dir {state.target_dir!r} is dirty — the delivery was not started"
        )
    # База освежается ПЕРЕД гейтом: он читает узлы в base
    # (`git show <base>:<путь>`), и на протухшем клоне судил бы состояние,
    # которого в репозитории уже нет. Сам себя такой вызов не лечил бы —
    # он отказывает раньше, чем дошёл бы до единственного pull'а внутри
    # доставки. Порядок тот же, что у переиздания и у `--approve-node`.
    ops.checkout_and_pull(state.target_dir, state.base_ref or "master")
    op = state.ops.get("tasks-deliver") or {}
    if op.get("status") == "completed":
        pr_done = op.get("pr")
        if pr_done is None:
            raise _missing_pr(state)
        _require_admission(
            state,
            ops,
            legacy_bundle,
            f"the tasks spec is already delivered (PR #{pr_done})",
        )
        # §5 спеки 2026-09-28: при неразряженной замене v1 её закрытый PR
        # не возвращается — до раннего возврата, гейт §I12 ниже не мешает.
        replacement_pr = _v1_replacement_answer(state, ops, pr_done)
        if replacement_pr is not None:
            return replacement_pr
        print(
            f"the tasks spec is already delivered: PR #{pr_done} "
            f"({state.repo_slug}) — a repeat does not create a PR"
        )
        return pr_done
    # Поиск PR по ветке ВО ВСЕХ состояниях (major терм. ревью #156):
    # отсутствие ОТКРЫТОГО PR не значит «доставки не было» — спека могла
    # быть доставлена ранее, вмержена и переведена в approved; повторный
    # deliver() перегенерировал бы её обратно в draft вторым PR-ом.
    branch = f"spec/{state.ws_id}-tasks"
    existing = ops.find_pr(state.repo_slug, branch, any_state=True)
    if existing is not None:
        # Факты PR берутся ЦЕЛИКОМ (один и тот же запрос, что и раньше):
        # кроме `state` из них нужен `headRefOid` — по нему читается
        # доставленный anchor (`_delivered_anchor`).
        existing_facts = ops.pr_facts(state.repo_slug, existing)
        pr_state = existing_facts.get("state")
        if pr_state not in ("OPEN", "MERGED"):
            raise RuntimeError(
                f"PR #{existing} on branch {branch} is closed without a merge "
                f"(state={pr_state!r}) — reconciliation is fail-closed: "
                "decide the fate of the branch/PR manually, a repeated "
                "delivery on top of a rejected one is not performed"
            )
        # Решение владельца 01.11 (d1): принять уже доставленный PR — успех
        # без полного пути; отказ — до записи, сохранённое не меняется.
        _require_admission(
            state, ops, legacy_bundle, f"the existing PR #{existing} was accepted"
        )
        op_complete(
            state,
            "tasks-deliver",
            pr=existing,
            anchor=_delivered_anchor(state, ops, existing_facts, legacy_bundle),
            content_anchor=_delivered_content_anchor(
                state, ops, existing_facts, legacy_bundle
            ),
        )
        print(
            f"found the existing PR #{existing} on branch {branch} "
            f"({pr_state}) — accepted as the delivery, a new one is not created"
        )
        return existing
    # Фактов мержа бандл-PR здесь больше не спрашивают: мерж бандл-PR
    # одобрением НЕ является (§I7, перечень «что одобрением не
    # является»). Решение devtools#110, приравнивавшее инициированный
    # мерж к approve, пересмотрено: мерж вносит байты бандла в base и
    # только. Одобряет узел человек мержем candidate-PR, и гейт выше уже
    # проверил, что это состоялось.
    stamped: dict[str, str] = {}

    def _capture_anchor(commit_facts: dict) -> None:
        """§I2 + §I5: идентичность и содержание тех байтов, что ушли в PR.

        Хук — единственный момент, когда значения верны: до `deliver()`
        рабочее дерево ещё не синхронизировано с `base_ref`
        (`checkout_and_pull` живёт ВНУТРИ доставки), а после неё дерево
        уже на ветке ревизии. Оба значения берутся из ОДНОГО состояния
        дерева — того, что лежит в коммите.

        `content_anchor` (§I5) считается здесь же, а не после `deliver()`:
        отказ на этом шаге останавливает доставку ДО push, то есть без PR,
        который потом нечем было бы объяснить. На диск колбэк не пишет
        ничего — обе величины читаются из дерева, которое доставка не
        меняет (бандла она не касается вовсе, §I7).
        """
        stamped["anchor"] = commit_facts["anchor_blob"]
        stamped["content_anchor"] = _content_anchor(
            state.target_dir,
            state.bundle_dir,
            legacy_bundle,
            state.brief,
            ws_id=state.ws_id,
        )

    # Гейт §I12 — непосредственно перед ПЕРВЫМ delivery-эффектом, а не
    # выше идемпотентного шортката: он защищает доставку, а не отчёт о
    # ней. Стой он раньше, повтор кнопки после correction'а отказывал бы
    # там, где доставка давно состоялась, а прогон, упавший между
    # созданием PR и записью его номера, не смог бы дописать номер в
    # леджер — обе ветки выше уже вернулись бы.
    #
    # Его отказ на свежем воркстриме штатен: бандл лежит в base целиком
    # `draft`, потому что штамповать его больше некому. Это новый порядок
    # работы («сгенерировать DAG → одобрить узлы топологически →
    # deliver_for_run»), а не регресс.
    judged_base = _approved_dag_or_refuse(state, ops, legacy_bundle)
    s8_verdicts = _s8_verdicts(state)
    op_start(state, "tasks-deliver")
    pr = deliver(
        target_dir=state.target_dir,
        repo_slug=state.repo_slug,
        ws_id=state.ws_id,
        subject=state.subject,
        bundle_dir=state.bundle_dir,
        base_ref=state.base_ref or "master",
        ops=ops,
        legacy_bundle=legacy_bundle,
        profile=state.profile,
        expected_base_sha=judged_base,
        after_commit=_capture_anchor,
        s8_verdicts=s8_verdicts,
    )
    op_complete(
        state,
        "tasks-deliver",
        pr=pr,
        anchor=stamped.get("anchor"),
        content_anchor=stamped.get("content_anchor"),
    )
    return pr


#: Ключ ревизии переиздания. v1 живёт под историческим `tasks-deliver`
#: (§I4 спеки): переименовать её значило бы переписать журнал.
_REVISION_PREFIX = "tasks-deliver-v"
_V1_KEY = "tasks-deliver"


def _revisions(state: RunState) -> list[tuple[int, dict]]:
    """(N, op) всех ревизий переиздания по возрастанию N."""
    found: list[tuple[int, dict]] = []
    for key, op in state.ops.items():
        if not key.startswith(_REVISION_PREFIX):
            continue
        suffix = key[len(_REVISION_PREFIX) :]
        if suffix.isdigit():
            found.append((int(suffix), op))
    return sorted(found)


def _discharged_replacements(state: RunState, ops: Ops) -> frozenset[int]:
    """Номера отозванных PR, чей отзыв потерял силу: они оказались MERGED.

    Отзыв адресован ПРЕДЛОЖЕНИЮ. Стоит человеку смержить отозванный PR,
    пока замена не доведена, — отзывать становится нечего: байты в base,
    и снимать со стола нечего. Обязательство при этом обязано
    РАЗРЯЖАТЬСЯ, а не переноситься дальше: иначе каждая следующая ревизия
    перенимает невыполнимое требование, упирается в безусловный запрет
    «вмерженное не заменяется» и падает RC 1 — воркстрим не переиздать
    больше ничем (major ревью d8f83f0).

    Лекарь для этого исхода спека называет сама (§I10): вмерженная
    дефектная доставка чинится обычным переизданием, которое ничего не
    отзывает, а добавляет.

    Цена ограничена ровно теми прогонами, где отзыв в леджере ЕСТЬ: нет
    записей с `replaces_pr` — сети не касаемся вовсе. Обычное
    переиздание и бесследный no-op §I5 не платят ничего, а §I5 остаётся
    бесследным и подавно: это чтение, `run.json` оно не трогает.
    """
    revoked = {
        op["replaces_pr"]
        for _, op in _revisions(state)
        if isinstance(op.get("replaces_pr"), int)
    }
    if not revoked:
        return frozenset()
    return frozenset(
        pr
        for pr in sorted(revoked)
        if ops.pr_facts(state.repo_slug, pr).get("state") == "MERGED"
    )


def _replaced_revisions(
    state: RunState, discharged: frozenset[int] = frozenset()
) -> set[int]:
    """Ревизии, которые более поздняя запись объявила отозванными (§I10).

    Связь направлена ВПЕРЁД, как и `supersedes`: запись N не мутируется
    (§I4), о снятии её предложения говорит запись M > N полем
    `replaces_revision: N`. Читать состояние отозванной ревизии из неё
    самой было бы мутацией журнала.

    `discharged` — номера PR, чей отзыв потерял силу
    (`_discharged_replacements`). Ревизия с таким PR отозванной НЕ
    считается: её байты вмержены, значит доставка состоялась, и
    `supersedes` следующего переиздания обязан указывать именно на неё.
    """
    return {
        op["replaces_revision"]
        for m, op in _revisions(state)
        if isinstance(op.get("replaces_revision"), int)
        and op["replaces_revision"] < m
        and op.get("replaces_pr") not in discharged
    }


def _replaced_by(state: RunState, n: int, pr: int | None) -> int | None:
    """Ревизия, объявившая замену ревизии `n` ВМЕСТЕ с её PR; None — нет.

    Сверяется ПАРА (ревизия, номер PR): forward-ссылка объявляет
    ожидаемым закрытие именно того предложения, которое заменяли. Под
    именем ветки ревизии мог позже завестись другой PR — его закрытие
    ожидаемым не объявлял никто, и §I3 обязан остаться fail-closed.
    """
    if pr is None:
        return None
    for m, op in _revisions(state):
        if m > n and op.get("replaces_revision") == n and op.get("replaces_pr") == pr:
            return m
    return None


def _last_delivery(
    state: RunState,
    skip: int | None = None,
    discharged: frozenset[int] = frozenset(),
) -> tuple[int, dict] | None:
    """Последняя ЗАВЕРШЁННАЯ доставка: старшая ревизия либо v1; None — их нет.

    Записи в статусе `abandoned` и `started` пропускаются: ни та, ни
    другая ничего не доставили. `started` — штатный след падения (§I4,
    write-ahead), и принять её за доставку значит сделать §I5 fail-CLOSED
    на пустом месте: намерение ревизии `content_anchor` НЕСЁТ (он
    пишется write-ahead, ДО эффектов), и сверка объявила бы бесследный
    no-op по содержанию, которое НЕ доставлено, — переиздание стало бы
    неремонтируемым. Плюс `supersedes` указывал бы на недоставку.
    Счёт одинаков для ревизий и исторического ключа v1: `deliver_for_run`
    тоже ведёт свой op write-ahead (`op_start` ДО эффектов), так что
    упавшая ПЕРВАЯ доставка оставляет `tasks-deliver` в `started`.

    ЗАМЕНЁННЫЕ ревизии (§I10) пропускаются наравне с ними, хотя статус у
    них `completed`: замена закрывает их PR без мержа, то есть
    спецификация не доставлена. Взять такую за предыдущую доставку значит
    указать `supersedes` на предложение, снятое со стола, и сверять §I5/
    §I8 с содержанием, которого в base нет. `skip` — ревизия, замена
    которой начинается ПРЯМО СЕЙЧАС: forward-ссылки на неё ещё нет, её
    пишет намерение, которое вызывающий только собирает. `discharged` —
    отзывы, потерявшие силу (`_discharged_replacements`): вмерженный PR
    делает ревизию полноценной доставкой, и пропускать её нельзя.
    """
    excluded = _replaced_revisions(state, discharged)
    if skip is not None:
        excluded.add(skip)
    for n, op in reversed(_revisions(state)):
        if n in excluded:
            continue
        if op.get("status") == "completed":
            return n, op
    v1 = state.ops.get(_V1_KEY)
    if 1 in excluded:
        return None
    return (1, v1) if v1 and v1.get("status") == "completed" else None


def _next_revision(state: RunState) -> int:
    """Следующий N: максимум из леджера + 1, минимум 2 (v1 — историческая)."""
    revs = _revisions(state)
    return (revs[-1][0] + 1) if revs else 2


def _start_revision(state: RunState, n: int, intent: dict) -> None:
    """Write-ahead намерения ревизии (§I4): пишется ДО единого эффекта."""
    state.ops[f"{_REVISION_PREFIX}{n}"] = {
        "status": "started",
        "revision": n,
        "head_sha": None,
        **intent,
    }
    save(state)


def _complete_revision(state: RunState, n: int, **result: object) -> None:
    state.ops[f"{_REVISION_PREFIX}{n}"] = {
        **state.ops.get(f"{_REVISION_PREFIX}{n}", {"revision": n}),
        "status": "completed",
        **result,
    }
    save(state)


#: Терминальные статусы ревизии — и только они (§I3 спеки). Гвард
#: `_abandon_revision` сверяется со ВСЕМ набором: отсекать один
#: `completed` значило бы разрешить повторный `--abandon-revision` по уже
#: брошенной ревизии, а он перезаписал бы её `reason` — единственный след
#: того, почему она брошена (`save` пишет run.json целиком).
_TERMINAL_REVISION_STATUSES = ("completed", "abandoned")


def _abandon_revision(state: RunState, n: int, reason: str) -> None:
    """Терминальный `abandoned` с причиной — причина хранится навсегда.

    §I3/§I4: перевод уже терминальной записи в другое состояние — мутация
    журнала, поэтому отказ идёт на ЛЮБОМ терминальном статусе, не только
    на `completed`.
    """
    key = f"{_REVISION_PREFIX}{n}"
    if key not in state.ops:
        raise RuntimeError(f"revision {n} is not in the ledger — nothing to abandon")
    op = state.ops[key]
    status = op.get("status")
    if status in _TERMINAL_REVISION_STATUSES:
        detail = (
            f"is completed (PR #{op.get('pr')})"
            if status == "completed"
            else f"is already abandoned (reason: {op.get('reason')!r})"
        )
        raise RuntimeError(f"revision {n} {detail} — a terminal record is not mutated")
    state.ops[key] = {**op, "status": "abandoned", "reason": reason}
    save(state)


#: Единственная точка настройки allowlist'а ревьюеров, чьё submitted
#: review не блокирует автоматический отзыв предложения (§I10). Дефолт —
#: ПУСТО, и получить непустой случайно нельзя: имя переменной уникально,
#: значение перечисляется поимённо, а пустые элементы отбрасываются.
_REVIEW_ALLOWLIST_ENV = "REPLACEMENT_REVIEW_ALLOWLIST"


def _review_allowlist() -> frozenset[str]:
    """Логины, чьё review не считается вмешательством; по умолчанию — НЕТ.

    Решение владельца 2026-09-09: review — уже созданный аудитный
    артефакт, и агентская учётная запись не делает его находки
    одноразовыми. Привилегий по логину в коде нет ВООБЩЕ — в частности,
    учётка ревью-контура (`ops.review_login()`) здесь не участвует: та
    отвечает на вопрос «чьим именем мы действуем» (закрытие PR, удаление
    веток идут от неё), а не «чьё ревью можно не заметить». Одна учётка,
    две разные роли; путать их нельзя.

    Отсюда и форма: не константа в коде, которую правят коммитом, а
    внешняя конфигурация с пустым дефолтом. Пока её не выставили явно,
    блокирует ЛЮБОЕ submitted review.
    """
    raw = os.environ.get(_REVIEW_ALLOWLIST_ENV, "")
    return frozenset(part.strip() for part in raw.split(",") if part.strip())


class Replacement(NamedTuple):
    """Явный replace-переход: какую ревизию заменяем и почему.

    Собирается из CLI (`--replace-revision` + общий `--reason`) и
    существует ТОЛЬКО на первом заходе: дальше связь живёт в намерении
    новой ревизии (`replaces_*`), и любой повтор — включая голый
    `--supersede` — доводит шаги оттуда.
    """

    revision: int
    reason: str
    #: `--owner-confirm` (спека 2026-09-28 §8): замену отклонённой первой
    #: доставки подтверждает владелец, когда гейт «закрыл человек» не
    #: установил этого по фактам форджи. Осмыслен только для N = 1.
    owner_confirm: bool = False


def _check_replacement_target(
    state: RunState,
    ops: Ops,
    pr: int,
    head_sha: str | None,
    facts: dict,
    pending_revision: int | None = None,
) -> None:
    """Внешнее вмешательство в заменяемый PR → fail-closed (§I10).

    Порядок владельца: замена валидна, пока предложение никем, кроме нас,
    не тронуто. Что считается вмешательством:

    - `MERGED` — безусловный отказ: вмерженное предложение заменять
      нельзя ни при каких условиях, оно уже часть базы;
    - head PR разошёлся с записанным `head_sha` намерения (или его не
      узнать) — под тем же именем ветки чужая работа, закрывать её мы не
      вправе;
    - ЛЮБОЕ submitted review, независимо от автора, — оно уже созданный
      аудитный артефакт, и агентская учётка не делает его находки
      одноразовыми (решение владельца). Исключения — только через
      `_review_allowlist()`, пустой по умолчанию;
    - непогашенный review thread любого автора — разговор, который ждёт
      ответа; `None` («узнать не удалось») читается как непогашенный.

    Граница «блокирует / не блокирует» проведена по СУЩНОСТЯМ форджи, а
    не по автору:

    - `ops.pr_reviews` спрашивает `pulls/<n>/reviews` — эндпоинт отдаёт
      только review, поэтому check runs и обычные issue-комментарии сюда
      структурно не попадают; `statusCheckRollup` не спрашивается вовсе;
    - `ops.unresolved_threads` спрашивает `reviewThreads` — inline-треды
      ревью, а не комментарии PR: бот, оставивший отчёт через
      `gh pr comment`, замену не удерживает;
    - `state == "PENDING"` — черновик, ещё НЕ отправленный автором:
      вердикта в нём нет, и владельческое «submitted review» его не
      покрывает.

    Бот, публикующий отчёт как REVIEW (а не комментарием), замену
    удержит — и это ровно правило владельца, а не его обход.

    `pending_revision` — номер ревизии, чьё намерение УЖЕ записано (шаг
    закрытия на повторе). От него зависит только выход, который называет
    диагностика `MERGED`: до записи намерения оператору нечего сворачивать
    и нужен просто `--supersede`, а с записанным намерением сначала надо
    закрыть повисшую ревизию (`--abandon-revision`) — иначе её
    обязательство будет ходить по кругу.

    Уже закрытый (не вмерженный) PR проверок не проходит и не требует:
    предложение снято, а именно это замена и делает. Это же — ручной
    выход оператора из отказа: закрыть #N руками с объяснением и
    повторить переход.

    PR ПЕРВОЙ доставки (N = 1, спека 2026-09-28) в OPEN отказывает всегда
    и называет только ручной выход: head у её записи нет, и сверять
    идентичность нечем. Обычно такой PR ловит валидация хода либо проверка
    переоткрытия (§5); сюда он доходит, переоткрытый внутри вызова.
    """
    pr_state = facts.get("state")
    if pr_state == "MERGED":
        exit_hint = (
            f"Abandon revision {pending_revision} "
            f"(--abandon-revision {pending_revision} --reason ...), then "
            "reissue with a plain --supersede"
            if pending_revision is not None
            else "A defective merged delivery is fixed with a plain "
            "--supersede: it revokes nothing, it adds"
        )
        raise RuntimeError(
            f"PR #{pr} is merged — a merged proposal is not revoked: it is "
            "already part of base, and there is nothing to take off the "
            f"table. {exit_hint}"
        )
    if pr_state != "OPEN":
        return
    if not head_sha and pr == (state.ops.get(_V1_KEY) or {}).get("pr"):
        # N = 1 (спека 2026-09-28 §4.1 п.2): у первой доставки head_sha
        # не бывает по построению, и её открытый PR механика не закрывает
        # никогда — выход только ручной. Сюда доходит PR v1, переоткрытый
        # между валидацией и шагом закрытия.
        raise RuntimeError(
            f"PR #{pr} of the first delivery is open — the mechanics do not "
            "close it: the identity of the first delivery's proposal cannot "
            "be verified (its record carries no head). Close the PR yourself, "
            "with an explanation, and repeat --supersede"
        )
    if not head_sha:
        raise RuntimeError(
            f"replacing PR #{pr}: the revision record has no head_sha — the "
            "identity of the proposal cannot be verified, closing is not "
            "allowed"
        )
    actual_head = facts.get("headRefOid")
    if not actual_head:
        raise RuntimeError(
            f"replacing PR #{pr}: it has no headRefOid, while the revision "
            f"intent is at {head_sha[:7]} — the identity cannot be verified"
        )
    if actual_head != head_sha:
        raise RuntimeError(
            f"replacing PR #{pr}: it is at {actual_head[:7]}, while the "
            f"revision intent is at {head_sha[:7]}; the PR was interfered "
            "with from outside — close it yourself, with an explanation, and "
            "repeat the replacement"
        )
    reviews = ops.pr_reviews(state.repo_slug, pr)
    if reviews is None:
        raise RuntimeError(
            f"replacing PR #{pr}: the list of reviews was not obtained — "
            'there is nothing to assert "no interference" from, fail-closed'
        )
    allowed = _review_allowlist()
    blocking = sorted(
        {
            str(r.get("login"))
            for r in reviews
            if r.get("state") != "PENDING" and r.get("login") not in allowed
        }
    )
    if blocking:
        raise RuntimeError(
            f"replacing PR #{pr}: it has a submitted review "
            f"({', '.join(blocking)}) — that is an audit artifact, and the "
            "mechanics have no right to close the PR together with the "
            "discussion. Close the PR manually, with an explanation to the "
            "reviewer, and repeat the replacement with the same "
            "--replace-revision"
        )
    if ops.unresolved_threads(state.repo_slug, pr) is not False:
        raise RuntimeError(
            f"replacing PR #{pr}: there are unresolved review threads (or "
            "their state cannot be learned) — the conversation is waiting "
            "for an answer. Resolve the threads or close the PR manually, "
            "with an explanation, and repeat the replacement with the same "
            "--replace-revision"
        )


def _validate_replacement(state: RunState, ops: Ops, replace: Replacement) -> dict:
    """Проверки заменяемой ревизии ДО единого эффекта → поля намерения.

    Порядок владельца начинается именно этим: «validate v3/#408 →
    записать started-v4». Возврат — `replaces_*`-часть намерения новой
    ревизии; связь направлена вперёд, запись заменяемой ревизии не
    трогается (§I4).

    Историческая v1 (`tasks-deliver`) заменяется ТОЛЬКО отклонённой —
    PR закрыт без мержа (спека 2026-09-28 §4, `_validate_v1_replacement`):
    у её записи нет ни `branch`, ни `head_sha`, поэтому открытый PR v1
    механика не закрывает (идентичность предложения не проверить), а
    вмерженный чинится обычным `--supersede`.
    """
    n = replace.revision
    if n == 1:
        return _validate_v1_replacement(state, ops, replace)
    if n < 1:
        raise RuntimeError(f"revision {n} cannot exist — nothing to replace")
    op = state.ops.get(f"{_REVISION_PREFIX}{n}")
    if op is None:
        raise RuntimeError(f"revision {n} is not in the ledger — nothing to replace")
    status = op.get("status")
    if status == "abandoned":
        raise RuntimeError(
            f"revision {n} is abandoned (reason: {op.get('reason')!r}) — "
            "nothing to revoke: it made no proposal"
        )
    if status != "completed":
        raise RuntimeError(
            f"revision {n} has status {status!r} — only a completed delivery "
            "is replaced: a replacement is addressed to a PROPOSAL, and an "
            "unfinished revision has not made one yet. Its way out is "
            f"--abandon-revision {n}"
        )
    _require_last_in_history(state, n)
    pr, branch = op.get("pr"), op.get("branch")
    if not isinstance(pr, int) or not branch:
        raise RuntimeError(
            f"revision {n}: the record has no pr/branch (pr={pr!r}, "
            f"branch={branch!r}) — nothing to replace"
        )
    _check_replacement_target(
        state,
        ops,
        pr,
        op.get("head_sha"),
        ops.pr_facts(state.repo_slug, pr),
    )
    return {
        "replaces_revision": n,
        "replaces_pr": pr,
        "replaces_branch": branch,
        # Идентичность заменяемого предложения — durable в НАМЕРЕНИИ, а не
        # вычитываемая из записи ревизии N на каждом шаге: повтор
        # (`_replacement_close`) обязан сверять её тем же значением, каким
        # её утвердила валидация, иначе «в PR вмешались» и «мы читаем
        # другую запись» стали бы неразличимы.
        "replaces_head_sha": op.get("head_sha"),
        "replacement_reason": replace.reason,
    }


def _require_last_in_history(state: RunState, n: int) -> None:
    """Заменяемая ревизия обязана быть последней в истории (§I10).

    Замена середины истории породила бы ДВЕ конкурирующие цепочки
    forward-ссылок: у §I3 не осталось бы однозначного ответа, чьё
    закрытие ожидаемо. Исключение — ревизии, которые эту же замену уже
    ведут: с ними повтор `--replace-revision N` продолжает начатое, а не
    начинает вторую цепочку.
    """
    later = _later_revisions(state, n)
    if later:
        raise RuntimeError(
            f"revision {n} is not the last in the ledger (after it: "
            f"{', '.join(str(m) for m in later)}) — the middle of the "
            "history cannot be replaced; address the replacement to the last "
            "revision"
        )


def _later_revisions(state: RunState, n: int) -> list[int]:
    """Ревизии после `n`, которые НЕ ведут замену `n`."""
    return [
        m for m, op in _revisions(state) if m > n and op.get("replaces_revision") != n
    ]


def _latest_v1_replacement(state: RunState) -> tuple[int, dict] | None:
    """Новейшая запись, объявившая замену первой доставки; None — нет."""
    found = [(m, op) for m, op in _revisions(state) if op.get("replaces_revision") == 1]
    return found[-1] if found else None


def _validate_v1_replacement(state: RunState, ops: Ops, replace: Replacement) -> dict:
    """Замена ОТКЛОНЁННОЙ первой доставки (спека 2026-09-28 §4.1).

    Все проверки — до единого эффекта. Порядок: леджер (без сети) →
    состояние PR v1 по фордже → факты закрытия одним запросом → гейт
    «закрыл человек» (Q-1, §8). Возврат — поля намерения §4.2;
    `replaces_branch: None` — у v1 ветки нет, и шаг удаления ветки
    выходит рано сам.

    Повтор при уже записанной, но `started` замене — пустой словарь:
    намерение durable, цикл реконсиляции доигрывает её, и гейт Q-1 повтор
    не держит (подтверждение владельца уже в намерении).
    """
    op = state.ops.get(_V1_KEY) or {}
    if op.get("status") != "completed":
        raise RuntimeError(
            f"the first delivery has status {op.get('status')!r} — only a "
            "completed one is replaced; an unfinished one is handled by an "
            "ordinary delivery (without --supersede)"
        )
    pr = op.get("pr")
    if not isinstance(pr, int):
        raise _missing_pr(state)
    _require_last_in_history(state, 1)
    prior = _latest_v1_replacement(state)
    if prior is not None and prior[1].get("status") == "started":
        return {}
    facts = _replacement_pr_facts(state, ops, pr)
    pr_state = facts.get("state")
    if pr_state == "MERGED":
        raise RuntimeError(
            f"PR #{pr} of the first delivery is merged — a merged proposal is "
            "not revoked: it is already part of base. A defective merged "
            "delivery is fixed with a plain --supersede: it revokes nothing, "
            "it adds"
        )
    if pr_state == "OPEN":
        raise RuntimeError(
            f"PR #{pr} of the first delivery is open — the mechanics do not "
            "close it: the identity of the first delivery's proposal cannot "
            "be verified (its record carries no head). Close the PR yourself, "
            "with an explanation, and repeat --replace-revision 1"
        )
    if pr_state != "CLOSED":
        raise RuntimeError(
            f"PR #{pr} of the first delivery is in state {pr_state!r} — a "
            "replacement is allowed only for one closed without a merge; "
            "fail-closed"
        )
    return {
        "replaces_revision": 1,
        "replaces_pr": pr,
        "replaces_branch": None,
        "replacement_reason": replace.reason,
        **_closed_by_human_or_confirmed(state, ops, pr, replace.owner_confirm),
    }


def _closed_by_human_or_confirmed(
    state: RunState, ops: Ops, pr: int, owner_confirm: bool
) -> dict:
    """Факты закрытия PR v1 и гейт «закрыл человек» (Q-1(а), спека §8).

    Факт форджи CLOSED не доказывает «отклонил человек»: GitHub закрывает
    PR сам при удалении head-ветки, и PR мог закрыть агент. Гейт
    отказывает, если последнее закрытие совершила учётка агента либо ему
    непосредственно предшествует удаление ветки тем же актором. Учётка
    агента — из профиля (`ops.agent_login`), не из кода; не определить —
    отказ.

    Выход — `--owner-confirm` из-под НЕ-агентской учётки: пишется
    `replacement_confirmed_by` рядом с `replaces_closed_by`. Это
    defense-in-depth, не граница: агентская сессия под профилем владельца
    даёт актора-владельца; правило наблюдаемо в журнале.
    """
    closure = ops.pr_closure(state.repo_slug, pr)
    if closure is None or closure.get("state") != "CLOSED":
        raise RuntimeError(
            f"the fact of closing PR #{pr} of the first delivery is not "
            "established (the last event is not a closing, the timeline is "
            "empty or the request failed) — fail-closed"
        )
    agent = ops.agent_login()
    if not agent:
        raise RuntimeError(
            "the agent account cannot be determined (profile "
            "REVIEW_GH_CONFIG_DIR, `gh api user`) — the gate "
            '"closed by a human" cannot be checked; fail-closed'
        )
    closed_by = closure["closed_by"]
    fields = {
        "replaces_closed_by": closed_by,
        "replaces_closed_at": closure["closed_at"],
    }
    if owner_confirm:
        caller = ops.caller_login()
        if not caller:
            raise RuntimeError(
                "the calling account cannot be determined (`gh api user`) — "
                "the owner's confirmation cannot be recorded; fail-closed"
            )
        if caller == agent:
            raise RuntimeError(
                f"--owner-confirm from the agent account ({agent}) — the "
                "owner's confirmation is given only by a non-agent account"
            )
        return {**fields, "replacement_confirmed_by": caller}
    if closed_by == agent or closure.get("head_deleted_first") is True:
        cause = (
            f"it was closed by the agent account {agent}"
            if closed_by == agent
            else f"the closing is preceded by the deletion of the branch ({closed_by})"
        )
        raise RuntimeError(
            f'PR #{pr} of the first delivery: {cause} — "rejected by a human" '
            "is not established from forge facts. If the closing is the "
            "owner's decision, repeat the step with --owner-confirm from the "
            "owner's account"
        )
    return fields


def _revision_without_pr(n: int) -> RuntimeError:
    """`completed` ревизии без номера PR — повреждённый леджер (#170)."""
    return RuntimeError(
        f"revision {n} is completed without a PR number — the ledger is "
        "damaged; fix the record before continuing"
    )


def _v1_replacement_repeat(state: RunState, ops: Ops) -> SupersedeResult | None:
    """Явный `--replace-revision 1` при уже записанной замене (§4.4).

    Живая завершённая замена M (PR открыт либо вмержен) — объяснение и
    возврат её PR, новая ревизия не заводится; PR замены закрыт — отказ с
    подсказкой `--replace-revision M`. `started` (доигрывается циклом) и
    брошенная (обязательство перенимает следующая ревизия) — None.
    Ревизия, которую замена v1 не ведёт, после v1 — тоже None: отказ
    «замена середины истории» называет валидация.
    """
    prior = _latest_v1_replacement(state)
    if prior is None or _later_revisions(state, 1):
        return None
    m, op = prior
    if op.get("status") != "completed":
        return None
    pr = op.get("pr")
    if not isinstance(pr, int):
        raise _revision_without_pr(m)
    pr_state = _replacement_pr_facts(state, ops, pr).get("state")
    if pr_state not in ("OPEN", "MERGED"):
        raise RuntimeError(
            f"the first delivery was replaced by revision {m}, but its PR "
            f"#{pr} is closed without a merge (state={pr_state!r}) — replace "
            f"it: --supersede --replace-revision {m} --reason …"
        )
    print(
        f"the first delivery is already replaced by revision {m} (PR #{pr}) — "
        f"{pr_state}; a new revision is not created"
    )
    return SupersedeResult("returned", pr)


def _replacement_pr_facts(state: RunState, ops: Ops, pr: int) -> dict:
    """Факты PR для хода замены v1; сбой чтения — отказ, не трейсбек.

    Обёртка — на месте хода, а не в `RealOps`: у `pr_facts` десятки
    вызовов в `governance/`, и менять их поведение этот ход не вправе.
    Покрывает все вызовы хода — и первый заход, и пути повтора/гонок §5.
    """
    try:
        return ops.pr_facts(state.repo_slug, pr)
    except (subprocess.CalledProcessError, OSError, ValueError) as exc:
        raise RuntimeError(
            f"replacing the first delivery: the facts of PR #{pr} were not "
            f"obtained ({exc}) — the state of the proposal is unknown, the "
            "step stopped without effects"
        ) from exc


def _v1_replacement_of_pr(state: RunState) -> tuple[int, int] | None:
    """(PR v1, M) — первая доставка заменена записью M; None — не заменена.

    Сверяется ПАРА (ревизия 1, её PR), как у `_replaced_by`. Сети не
    касается: без записи о замене v1 обе проверки гонки (§5) молчат
    бесплатно.
    """
    pr = (state.ops.get(_V1_KEY) or {}).get("pr")
    prior = _latest_v1_replacement(state)
    if not isinstance(pr, int) or prior is None or prior[1].get("replaces_pr") != pr:
        return None
    return pr, prior[0]


def _v1_reopened(pr: int, m: int) -> RuntimeError:
    """Одна формулировка отказа «PR v1 переоткрыт» для обоих мест (§5)."""
    return RuntimeError(
        f"PR #{pr} of the first delivery was reopened after the replacement "
        f"by revision {m} — two open proposals for one spec. Close it or "
        f"decide the fate of revision {m} explicitly (--abandon-revision {m} "
        f"/ --replace-revision {m}); fail-closed"
    )


def _check_v1_after_replacement(state: RunState, ops: Ops) -> None:
    """Гонка с переоткрытием на `--supersede` (спека 2026-09-28 §5).

    Стоит ДО цикла реконсиляции: он сам отдаёт PR живой ревизии-замены с
    кодом 0 (`return_pr`), и проверка после него была бы недостижима.

    - PR v1 OPEN — fail-closed: два открытых предложения на одну спеку;
    - PR v1 MERGED, а NSD-ревизия ЖИВА (`started`, либо `completed` с
      открытым PR) — fail-closed с процедурой: в base уже лежит спека v1,
      а живая ревизия несёт `supersedes: null` и `version: 1` —
      гарантированный конфликт add/add того же пути. Брошенная ревизия и
      ревизия с закрытым PR живыми не считаются: иначе названная
      процедура не снимала бы отказ. После разрядки отзыва
      (`_discharged_replacements`) v1 снова доставка, и дальше идёт
      обычное переиздание.
    """
    replaced = _v1_replacement_of_pr(state)
    if replaced is None:
        return
    pr, m = replaced
    pr_state = _replacement_pr_facts(state, ops, pr).get("state")
    if pr_state == "OPEN":
        raise _v1_reopened(pr, m)
    if pr_state != "MERGED":
        return
    for n, op in reversed(_revisions(state)):
        if not op.get("nsd"):
            continue
        status, rev_pr = op.get("status"), op.get("pr")
        if status == "started":
            procedure = f"--abandon-revision {n} --reason …, then --supersede"
        elif (
            status == "completed"
            and isinstance(rev_pr, int)
            and _replacement_pr_facts(state, ops, rev_pr).get("state") == "OPEN"
        ):
            procedure = (
                f"close PR #{rev_pr}, then --supersede "
                f"--replace-revision {n} --reason …"
            )
        else:
            continue
        raise RuntimeError(
            f"PR #{pr} of the first delivery was merged after the "
            f"replacement, while revision {n} is live and carries "
            "supersedes: null / version: 1 — base already holds the spec of "
            "the first delivery, an add/add conflict on the same path is "
            f"guaranteed. Procedure: {procedure}; after it the first delivery "
            "counts as the delivery again, and an ordinary reissue follows"
        )


def _v1_replacement_answer(state: RunState, ops: Ops, pr: int) -> int | None:
    """`deliver_for_run` после замены v1 (спека 2026-09-28 §5).

    Закрытый PR первой доставки при неразряженной замене НЕ
    возвращается: вернуть его значит назвать доставкой предложение,
    которое леджер объявил снятым. Ответ — по последней неброшенной
    ревизии: `completed` с открытым/вмерженным PR — её PR со строкой о
    замене (RC 0, `spec-loop` не запирается); `started` либо все брошены —
    «доиграйте `--supersede`»; PR закрыт — подсказка `--replace-revision`.
    PR v1 переоткрыт — тот же отказ, что у `--supersede`. Вмержен — отзыв
    разряжен, v1 снова доставка: None, прежний ответ.
    """
    replaced = _v1_replacement_of_pr(state)
    if replaced is None or replaced[0] != pr:
        return None
    m = replaced[1]
    pr_state = _replacement_pr_facts(state, ops, pr).get("state")
    if pr_state == "MERGED":
        return None
    if pr_state == "OPEN":
        raise _v1_reopened(pr, m)
    live = [(n, op) for n, op in _revisions(state) if op.get("status") != "abandoned"]
    if not live or live[-1][1].get("status") != "completed":
        which = (
            f"revision {live[-1][0]}"
            if live
            else "the replacement revision is abandoned"
        )
        raise RuntimeError(
            f"the first delivery (PR #{pr}) was replaced, but the replacement "
            f"is not finished ({which}) — finish it with --supersede"
        )
    n, op = live[-1]
    rev_pr = op.get("pr")
    if not isinstance(rev_pr, int):
        raise _revision_without_pr(n)
    rev_state = _replacement_pr_facts(state, ops, rev_pr).get("state")
    if rev_state not in ("OPEN", "MERGED"):
        raise RuntimeError(
            f"the first delivery was replaced by revision {n}, but its PR "
            f"#{rev_pr} is closed without a merge (state={rev_state!r}) — "
            f"--supersede --replace-revision {n} --reason …"
        )
    print(
        f"the first delivery was replaced by revision {n} — PR #{rev_pr} "
        f"({rev_state}); a repeat does not create a PR"
    )
    return rev_pr


def _pending_replacement(
    state: RunState, discharged: frozenset[int] = frozenset()
) -> dict:
    """Незавершённое обязательство замены, которое обязана перенять новая
    ревизия; пустой словарь — переносить нечего.

    Ревизия-замена может сама оказаться `abandoned` (сдвинулся base,
    открытого PR нет). Обязательство при этом остаётся: PR отозванной
    ревизии либо ещё открыт, либо уже закрыт, а её ветка жива — и без
    переноса полей forward-ссылка на неё осталась бы только в брошенной
    записи, а хвост замены не довёлся бы никогда.

    Смотрится ТОЛЬКО новейшая запись с `replaces_*`: если она не брошена,
    обязательство ведёт она сама (и цикл реконсиляции до этого места не
    дошёл бы).

    Обязательство с ВМЕРЖЕННЫМ отозванным PR (`discharged`) не
    переносится: отзывать нечего, байты уже в base. Перенося его, мы
    вручали бы каждой следующей ревизии невыполнимое требование —
    `_replacement_close` упирался бы в безусловный запрет «вмерженное не
    заменяется», прогон падал бы RC 1, а `--abandon-revision` только
    сдвигал бы обязательство на ревизию вперёд. Воркстрим оказывался бы
    заперт навсегда — ровно тот тупик, ради снятия которого §I10 и
    заводился (major ревью d8f83f0).
    """
    for _, op in reversed(_revisions(state)):
        if not isinstance(op.get("replaces_revision"), int):
            continue
        if op.get("status") != "abandoned":
            return {}
        if op.get("replaces_pr") in discharged:
            print(
                f"the revocation of PR #{op['replaces_pr']} is void: it is "
                "merged — the replacement obligation is lifted, an ordinary "
                "reissue follows"
            )
            return {}
        return {
            key: op[key]
            for key in (
                "replaces_revision",
                "replaces_pr",
                "replaces_branch",
                "replaces_head_sha",
                "replacement_reason",
                # Факты закрытия отклонённой первой доставки (§I10 для v1)
                # едут вместе с обязательством: иначе следующая ревизия
                # теряет «кто закрыл и кто подтвердил замену».
                "replaces_closed_by",
                "replaces_closed_at",
                "replacement_confirmed_by",
            )
            if key in op
        }
    return {}


def _replacement_close(state: RunState, ops: Ops, op: dict) -> None:
    """Шаг «закрыть заменяемый PR» — идемпотентный, ИЗ НАМЕРЕНИЯ ревизии.

    Читается запись леджера, а не аргументы CLI: любой повтор (в том
    числе голый `--supersede`) обязан продолжать ту же ревизию и довести
    её шаги. Иначе окно «намерение записано, PR ещё открыт» разрешалось
    бы доставкой второго открытого PR на ту же спеку — ровно то, что §I3
    запрещает.

    Факты PR перезапрашиваются, хотя `_validate_replacement` их уже
    смотрел: между валидацией и закрытием стоят сетевые шаги §I7/§I8, и
    человек успевает оставить ревью именно в этом окне.
    """
    pr = op.get("replaces_pr")
    if not isinstance(pr, int):
        return
    facts = ops.pr_facts(state.repo_slug, pr)
    _check_replacement_target(
        state,
        ops,
        pr,
        op.get("replaces_head_sha"),
        facts,
        pending_revision=op.get("revision"),
    )
    if facts.get("state") != "OPEN":
        return  # уже закрыт: шаг состоялся раньше (или оператором)
    reason = op.get("replacement_reason", "")
    body = (
        f"Closed by the replace transition of `task_bridge` of run "
        f"`{state.run_id}`: the proposal of revision "
        f"{op['replaces_revision']} is replaced by revision "
        f"{op.get('revision', '?')}.\n\n"
        f"Reason: {reason}\n\n"
        "The predecessor revision in the ledger is not mutated: this PR and "
        "its commits stay as the audit trail, only the live branch "
        f"`{op.get('replaces_branch')}` is deleted."
    )
    if not ops.close_pr(state.repo_slug, pr, body):
        raise RuntimeError(
            f"could not close the replaced PR #{pr} — the replacement does "
            "not continue: the new PR would become a second open one for the "
            "same spec"
        )
    print(f"the replaced PR #{pr} is closed")


def _replacement_cleanup(state: RunState, ops: Ops, op: dict) -> None:
    """Шаг «удалить ветку заменённой ревизии» — последний, идемпотентный.

    Порядок владельца: ветка удаляется ТОЛЬКО после того, как намерение
    durable, заменяемый PR закрыт и новый PR создан. Поэтому зовётся
    исключительно там, где PR новой ревизии уже существует.

    Удаляется ТОЛЬКО ссылка, чей head совпал с записанным
    `replaces_head_sha` — и в каждой половине отдельно. Иначе шаг
    необратимо сносит чужие коммиты: под тем же именем ветки могли
    оказаться дописанные после закрытия PR байты либо одноимённая ветка
    оператора в его клоне, а удаление идёт `git branch -D` (force —
    отозванная ветка не вмержена по построению, `-d` отказал бы всегда) и
    в СОСЕДНЕМ репо. Мотивировка та же, что у head-сверки при закрытии:
    мы не трогаем то, содержимое чего не то, что записывали. Единственный
    путь, на котором сверки к этому моменту не было ни разу, — «оператор
    закрыл PR сам»: там `_check_replacement_target` выходит на
    `pr_state != "OPEN"` до сверки идентичности (major ревью 3c07bb0).

    Расхождение — не отказ: доставка уже состоялась, и RC 1 сказал бы
    оператору неправду о ней. Ветка остаётся жить, диагностика называет
    оба SHA. То же на пустом `replaces_head_sha` (запись старого
    образца): сверять нечем — значит не удаляем.

    Отсутствие ссылки — выполненный шаг, а не сбой. Оно читается только из
    типизированного `ABSENT`: `UNAVAILABLE` не выдаётся за отсутствие и
    печатает неподтверждённый исход. `False` от удаления перепроверяется тем
    же lookup: ссылка могла исчезнуть между сверкой и удалением. Если она
    осталась на прежнем SHA, отказ печатается с ручной процедурой; если под
    тем же именем появился другой SHA, чужая работа остаётся нетронутой и
    диагностика называет расхождение.
    """
    branch = op.get("replaces_branch")
    if not branch:
        return
    head = op.get("replaces_head_sha")
    if not head:
        print(
            f"branch {branch} is kept: the intent has no replaces_head_sha, "
            "the identity cannot be verified"
        )
        return
    removed: list[str] = []
    for where, locate, drop in (
        (
            "origin",
            lambda: ops.remote_branch_head_fact(state.repo_slug, branch),
            lambda: ops.delete_remote_branch(state.repo_slug, branch),
        ),
        (
            "local",
            lambda: ops.local_branch_head_fact(state.target_dir, branch),
            lambda: ops.delete_local_branch(state.target_dir, branch),
        ),
    ):
        before = locate()
        if before.outcome is Outcome.UNAVAILABLE:
            print(
                f"branch {branch} ({where}) was not checked after the "
                f"replacement of revision v{op.get('replaces_revision', '?')} "
                f"(PR #{op.get('replaces_pr', '?')}): the state of the ref "
                f"could not be established ({before.detail}); the deletion "
                "was not performed — check the ref manually"
            )
            continue
        if before.outcome is Outcome.ABSENT:
            continue  # ссылки нет — шаг по этой половине состоялся
        actual = before.value
        if before.outcome is not Outcome.FOUND or not isinstance(actual, str):
            print(
                f"branch {branch} ({where}) was not checked: unexpected read "
                f"outcome {before.outcome.value}; the deletion was not performed"
            )
            continue
        if actual != head:
            print(
                f"branch {branch} ({where}) is kept: it is at "
                f"{actual[:7]}, while the revoked revision is at {head[:7]}; "
                "someone else's work is under the same name"
            )
            continue
        if drop():
            removed.append(where)
            continue
        after = locate()
        if after.outcome is Outcome.ABSENT:
            continue
        if after.outcome is Outcome.UNAVAILABLE:
            print(
                f"branch {branch} ({where}) was not deleted after the "
                f"replacement of revision v{op.get('replaces_revision', '?')} "
                f"(PR #{op.get('replaces_pr', '?')}): the deletion is not "
                "confirmed — the state of the ref after the operation could "
                f"not be established ({after.detail}); check the ref manually"
            )
            continue
        after_sha = after.value
        if after.outcome is not Outcome.FOUND or not isinstance(after_sha, str):
            print(
                f"branch {branch} ({where}) was not deleted: unexpected "
                f"outcome of the repeated read {after.outcome.value}; check "
                "the ref manually"
            )
            continue
        if after_sha != head:
            print(
                f"branch {branch} ({where}) is kept after a failed "
                f"deletion: it is now at {after_sha[:7]}, while the revoked "
                f"revision is at {head[:7]}; someone else's work is under the "
                "same name"
            )
            continue
        print(
            f"branch {branch} ({where}) was not deleted after the replacement "
            f"of revision v{op.get('replaces_revision', '?')} "
            f"(PR #{op.get('replaces_pr', '?')}): the delete operation "
            f"refused, and the ref is still at {head[:7]}; "
            "delete it manually"
        )
    if removed:
        print(
            "the branch of the replaced revision is deleted "
            f"({', '.join(removed)}): {branch}"
        )


def _previous_dag(
    state: RunState,
    ops: Ops,
    prev_op: dict,
    target_dir: str,
    bundle_dir: str,
    base_sha: str,
) -> tuple[tuple[tuple[str, tuple[str, ...]], ...] | None, str, str]:
    """DAG предыдущей доставки + откуда он взят + причина отказа (§I8 спеки).

    Третья величина — причина, по которой состав остался неустановленным.
    Она непуста тогда и только тогда, когда источник — `"unavailable"`:
    каждая ветвь `unavailable` отдаёт её тем же `return`, которым отдаёт
    исход и источник, а не соседняя функция, выводящая её заново (devtools#173).

    Запись `dag` в ревизии фиксирует ВЫБОР, не доказательство; для
    легаси-v1 состав выводится ИЗ ДВУХ источников — состава каталога
    бандла и якоря `traces_to` доставленной спеки в base — и обязан
    совпасть ТОЧНО с одним из `_dag_for(None|3|4|5)`. Каталог один не
    различает 5-узловой вариант от 6-узлового, если бандл переавторили
    после доставки; якорь спеки не различает 5 от 6, но отсекает 3 и 4.
    Спеки нет / frontmatter не разобрать / якорь не совпал — вывод НЕ
    удался (§I8 дословно), а не «совпало»: compatibility-случай §6.

    Отсутствие САМОГО каталога бандла — не «вывод не удался», а отказ:
    §I8 зовёт неудачей вывода состояние, где источники есть, но не
    сходятся, а здесь нет предмета переиздания. «unavailable» отменил бы
    сверку §I8 и повёл дальше — через сетевой §I7 к
    `_prospective_anchor`, где отказ пришёл бы про СОСТАВ бандла
    («доавторьте узлы либо передайте --legacy-bundle»), уводя оператора
    мимо причины. Функция трогает каталог первой в переиздании, поэтому
    диагностика (та же, что `_check_bundle_composition` даёт ниже по
    ходу) стоит здесь, а не сырой `FileNotFoundError` из `iterdir()`
    мимо `except RuntimeError` в `main`.
    """
    recorded = prev_op.get("dag")
    if recorded:
        return (
            tuple((f, tuple(u)) for f, u in recorded),
            "previous_delivery",
            "",
        )
    bundle_path = Path(target_dir) / bundle_dir
    if not bundle_path.is_dir():
        raise RuntimeError(
            f"the bundle directory {bundle_dir!r} is absent in {target_dir!r} "
            f"at base {base_sha[:7]} — there is nothing to derive the DAG "
            "composition of the previous delivery from; check bundle_dir in "
            "run.json and that the bundle is merged into base_ref"
        )
    present = _bundle_composition(bundle_path)
    matches = [
        _dag_for(v) for v in (None, 3, 4, 5) if {f for f, _ in _dag_for(v)} == present
    ]
    if not matches:
        return (
            None,
            "unavailable",
            (
                "the contents of the bundle directory did not match any "
                "known DAG variant"
            ),
        )
    spec_rel = f"spec/{state.ws_id}-tasks.md"
    text = ops.show_file(target_dir, base_sha, spec_rel)
    if text is None:
        return (
            None,
            "unavailable",
            f"the delivered tasks spec is absent in base at path {spec_rel}",
        )
    try:
        meta, _ = split_frontmatter(text)
    except ValueError:
        return (
            None,
            "unavailable",
            f"the frontmatter of the delivered tasks spec {spec_rel} was not parsed",
        )
    traces = meta.get("traces_to")
    if not isinstance(traces, list) or not traces:
        return (
            None,
            "unavailable",
            (
                f"the traces_to field of the delivered tasks spec {spec_rel} "
                "is empty or not a list"
            ),
        )
    if traces[0] != _node_id(matches[0][-1][0]):
        return (
            None,
            "unavailable",
            (
                f"the traces_to anchor of the delivered tasks spec {spec_rel} "
                "did not match the terminal node of the composition derived "
                "from the bundle directory"
            ),
        )
    return matches[0], "derived_from_spec", ""


def _require_resumable_epoch(n: int, op: dict) -> None:
    """Намерение ЧУЖОЙ эпохи не возобновляется — отказ ДО единого эффекта.

    `prospective_anchor` сменил смысл вместе со снятием штампа: был блоб
    проштампованного терминального узла, стал блоб узла в base. Ревизия,
    записанная прежней эпохой и оставшаяся `started`, при возобновлении
    даёт ГАРАНТИРОВАННОЕ расхождение — и до этой правки объясняла его
    неверно («апстрим двигали во время доставки»), причём уже ПОСЛЕ
    коммита и без процедуры.

    Эпоха распознаётся ПОЛОЖИТЕЛЬНО — по полям, которых у нынешних
    намерений нет вовсе (`approval_pr`, `signed_nodes`): они несли
    провенанс штампа и исчезли вместе с ним. Это не догадка по форме
    значения и не «наверное старое»: поле либо записано, либо нет.
    Распознаватель назвал сам §I4, и процедуру тоже — свернуть ревизию
    явно и запустить переиздание заново.

    Отметки в значении здесь быть не может: тот же блоб становится пином
    tasks-спеки на `spec approve --profile` (devtools#467), и префикс
    испортил бы артефакт.
    """
    epoch_fields = [f for f in ("approval_pr", "signed_nodes") if f in op]
    if not epoch_fields:
        return
    raise RuntimeError(
        f"revision {n} was recorded by the stamp epoch (the intent carries "
        f"{', '.join(epoch_fields)}): its prospective_anchor was computed "
        "over the STAMPED tree, the current one over the bytes of base, and "
        "they cannot converge. Such an intent cannot be resumed: to continue "
        "means to deliver a stamp the contract no longer allows, and not to "
        "continue means to diverge from the recorded anchor. Procedure: "
        f'--abandon-revision {n} --reason "stamp-epoch intent", '
        "then a plain --supersede"
    )


def _reconcile_revision(
    n: int,
    op: dict,
    base_sha: str,
    pr: int | None,
    facts: dict,
    replaced: bool = False,
) -> str:
    """Решение по таблице §I3 спеки. Возврат — имя перехода, не действие.

    Имя ветки НЕ доказывает принадлежность: под ним может лежать чужая
    работа, поэтому у каждого живого PR сверяется `headRefOid` с
    записанным `head_sha` намерения. Отсутствующий `headRefOid` — тоже
    отказ: «идентичность не удалось узнать» §I3 зелёным не объявляет.

    Факты PR принимаются АРГУМЕНТОМ, а не запрашиваются: вызывающий цикл
    и так их получил, а функция запрашивала `find_pr` второй раз и
    `pr_facts` — дважды (минор C-8: четыре сетевых запроса к `gh` на
    ревизию вместо одного, лишний источник флака). Побочно решение по
    §I3 стало чистым — таблица проверяема без стабов ops.

    `replaced` — факт из леджера, а не из сети: более поздняя ревизия
    объявила предложение этой снятым (§I10). Тогда ревизия выбывает из
    разбора переходом `"replaced"` (вызывающий смотрит предыдущую, как на
    `abandoned`) — и при `CLOSED-unmerged` (иначе fail-closed отравил бы
    воркстрим навсегда), и при OPEN.

    OPEN здесь не исключение и не поблажка: вернуть отозванный PR значит
    вручить оператору при RC 0 то самое незамерженное дефектное
    предложение, которое леджер объявил снятым. Прежняя мотивировка «при
    живом OPEN замена не доведена, иначе останется два открытых PR»
    неверна по коду: `_replacement_close` стоит ДО `deliver` на ОБОИХ
    путях (свежем и возобновлении), поэтому к моменту создания нового PR
    отозванный уже закрыт. А если ревизия-замена сама брошена, её
    обязательство перенимает следующая (`_pending_replacement`) — и
    закрывает отозванный PR тем же шагом.

    Единственное состояние, которое `replaced` НЕ покрывает, — `MERGED`:
    отозванное предложение оказалось вмерженным, то есть отзыв
    противоречит факту. Разбирать его обычной таблицей честнее, чем
    молча пропустить: дальше по ходу `_check_replacement_target`
    отказывает безусловным «вмерженное не заменяется».
    """
    branch = op.get("branch")
    pr_state = facts.get("state") if pr is not None else None
    if replaced and pr_state != "MERGED":
        # §I10: и закрытие, и живой OPEN у отозванной ревизии —
        # ожидаемые состояния, если более поздняя запись объявила это
        # предложение снятым (`replaces_revision`/`replaces_pr` = эта
        # ревизия и этот PR). Приём тот же, которым §I3 развязал
        # `abandoned`: смотрим вперёд, запись N не трогаем. Без этого
        # замена была бы одноразовой (на закрытии — fail-closed навсегда)
        # либо самоотменяющейся (на OPEN — возврат отозванного PR при
        # RC 0, то есть приглашение смержить дефектное предложение).
        return "replaced"
    if pr is not None and pr_state not in ("OPEN", "MERGED"):
        raise RuntimeError(
            f"PR #{pr} on branch {branch} is closed without a merge — the "
            "branch was rejected by a human; the reissue is fail-closed"
        )
    if pr is not None and op.get("head_sha"):
        actual_head = facts.get("headRefOid")
        if not actual_head:
            # Fail-closed на НЕИЗВЕСТНОЙ идентичности: §I3 объявляет
            # зелёной только сошедшуюся сверку, а не «сверить не вышло».
            # Пропустив её, мы завершили бы ревизию чужим PR и приписали
            # ему anchor нашего намерения — дальше §I5 сверялся бы с
            # anchor'ом доставки, которой не было. Соседний fail-open в
            # `_delivered_anchor` (тоже пустой `headRefOid`) сознателен и
            # НЕ парен этому: там факт лишь записывается неизвестным, и
            # переиздание уходит §6-путём, ничего не утверждая.
            raise RuntimeError(
                f"the identity cannot be verified: PR #{pr} has no headRefOid, "
                f"while the intent of revision {n} is at {op['head_sha'][:7]}; "
                f"decide the fate of the PR explicitly: --abandon-revision {n}"
            )
        if actual_head != op["head_sha"]:
            raise RuntimeError(
                f"the identity did not match: PR #{pr} is at "
                f"{actual_head[:7]}, the intent of revision {n} is at "
                f"{op['head_sha'][:7]}; someone else's work is under the same "
                "branch name"
            )
    if op.get("status") == "completed":
        return "return_pr"
    same_base = op.get("base_sha") == base_sha
    if pr is not None and pr_state == "MERGED":
        return "complete"
    if pr is not None and pr_state == "OPEN":
        if same_base:
            return "continue"
        raise RuntimeError(
            f"revision {n} was started from another base, and its PR #{pr} is "
            "open: it cannot be continued (the PR is derived from "
            f"{op.get('base_sha', '?')[:7]}), and a second open PR must not "
            f"be created. Close it explicitly: --abandon-revision {n}"
        )
    return "continue" if same_base else "abandon_and_next"


def _missing_pr(state: RunState) -> RuntimeError:
    """`completed` без номера PR — повреждённый леджер: одна трактовка для
    обычной доставки и переиздания (devtools#170)."""
    return RuntimeError(
        "op tasks-deliver is completed, but without a PR number — the ledger "
        f"{state.run_id!r} is damaged or edited manually; "
        "fix the op before continuing"
    )


def _reconcile_v1(state: RunState, ops: Ops, op: dict) -> int | None:
    """§I3 для исторической v1 (`tasks-deliver`) — её PR ещё открыт?

    v1 участвует в переиздании как ПОЛНОЦЕННАЯ доставка (`_last_delivery`
    её учитывает, §I5/§I8 сверяются с ней), значит и первая строка
    таблицы §I3 «`completed` | OPEN → вернуть существующий PR» на неё
    распространяется. Иначе на одну спеку оказывались бы два открытых PR,
    а закрытие старого потом попадало бы под вечный `CLOSED-unmerged` →
    fail-closed — ровно конфликт I3×I4, разобранный в §I3.

    Через `_reconcile_revision` легаси-запись не гоняется: у неё нет ни
    `branch`, ни `base_sha`, ни `head_sha` — сверять идентичность нечем.
    Разбирается ровно то, что в записи есть: номер её PR.

    Возврат: номер PR, если он ещё OPEN (переиздавать нечего); `None` —
    доставка закрыта мержем. Записи без номера PR — отказ, как у обычной
    доставки: без номера не узнать, не висит ли первый PR открытым, и
    второй PR заводился бы молча (devtools#170).
    """
    pr = op.get("pr")
    if not isinstance(pr, int):
        raise _missing_pr(state)
    pr_state = ops.pr_facts(state.repo_slug, pr).get("state")
    if pr_state == "MERGED":
        return None
    if pr_state != "OPEN":
        raise RuntimeError(
            f"PR #{pr} of the first delivery is closed without a merge "
            f"(state={pr_state!r}) — the branch was rejected by a human; "
            "the reissue is fail-closed"
        )
    return pr


def _recover_commit(state: RunState, ops: Ops, n: int, op: dict) -> None:
    """Гвард таблицы §I3.1: коммит и запись head_sha не атомарны.

    Возврата НЕТ намеренно (минор F-03 финального ревью): все строки
    §I3.1, кроме fail-closed, ведут к одному и тому же продолжению —
    детерминированной доставке из намерения. Она сама доводит нужное:
    коммита нет → `commit_paths` создаёт его; коммит уже есть и опознан
    своим → `commit_paths` на неизменившемся файле не создаёт второй, а
    `after_commit` durable пишет head_sha ИМЕННО этого коммита («принять
    его» из §I3.1). Возвращённый SHA было некуда деть: push именно этого
    SHA — не наш примитив (`push_branch` пушит ветку), и прод возврат не
    читал, отчего тесты утверждали значение, которого нет в поведении.

    Бросает на несоответствии факта намерению (под именем ветки ревизии
    лежит чужая работа) и на «`head_sha` записан, ветки в клоне нет» —
    см. ниже.

    Зовётся ТОЛЬКО на пути переиздания («PR ревизии не найден»): при
    живом PR идентичность коммита уже доказана `_reconcile_revision` по
    `headRefOid`, доставка не переигрывается и локальный head в исходе не
    участвует — сверять его там значило бы ломать строку §I3 «started |
    PR OPEN | идентичность сошлась» на локально сдвинутой ветке.

    Отсюда и fail-closed на «`head_sha` записан, ветки в клоне нет»:
    опознать коммит нечем, а вызывающий пошёл бы переиздавать
    детерминированно — `ensure_branch` создала бы ветку ЗАНОВО от base,
    `commit_paths` сделал бы НОВЫЙ коммит (тот же tree, другой committer
    date ⇒ другой SHA), а `after_commit` затёр бы `head_sha` намерения —
    §I3 называет его единственным фактом, по которому ревизию опознают в
    удалённой ветке. Это потеря записи журнала, а не плохая диагностика.
    """
    branch, head = op.get("branch"), op.get("head_sha")
    local = ops.rev_parse(state.target_dir, branch) if branch else None
    if head:
        if local is None:
            raise RuntimeError(
                f"revision {n}: head_sha {head[:7]} is recorded, but branch "
                f"{branch} is absent in this clone — the commit is already "
                "created (and possibly pushed), it must not be recreated: a "
                "new commit would overwrite the only fact identifying the "
                f"revision in the remote branch. Bring the branch back (git "
                f"fetch origin {branch} && git switch {branch}) and repeat "
                "the run, or decide the fate of the revision explicitly: "
                f"--abandon-revision {n}"
            )
        if local and local != head:
            # Сверяется ЛОКАЛЬНЫЙ head (`ops.rev_parse` резолвит
            # refs/heads/), не remote: разошедшийся remote отклоняет push
            # как non-ff — сообщение обещать remote-сверку не должно
            # (минор C-3 финального ревью).
            raise RuntimeError(
                f"the local head of branch {branch} = {local[:7]}, "
                f"the intent is {head[:7]}: the branch was moved from outside"
            )
        return
    if local is None or local == op.get("base_sha"):
        # Строка §I3.1 «null | подходящего коммита нет». Ветка на base —
        # это именно она, а не чужой коммит: `deliver` создаёт ветку
        # (`ensure_branch` от текущего HEAD, то есть от base) ЗАДОЛГО до
        # `commit_paths`, и падение/Ctrl+C в этом окне оставляет ветку
        # стоящей ровно на `base_sha` без коммита доставки. Без этой
        # ветки сверка ниже брала бы родителя базы, он `base_sha` не
        # равен никогда, и ревизия объявлялась бы неремонтируемой
        # (blocker C-2 финального ревью).
        return
    rel = f"spec/{state.ws_id}-tasks.md"
    parent = ops.commit_parent(state.target_dir, local)
    blob = ops.blob_in_commit(state.target_dir, local, rel)
    if parent == op.get("base_sha") and blob == op.get("tasks_blob"):
        return
    raise RuntimeError(
        f"a foreign commit on branch {branch}: parent {parent!r} / blob "
        f"{blob!r} do not match the revision intent"
    )


def _previous_tasks_version(state: RunState) -> int:
    """`version:` доставленной tasks-спеки в свежем base (§I6 спеки).

    Читает рабочее дерево `target_dir` НАПРЯМУЮ (не `ops.show_file`) —
    вызывающая сторона (`deliver_superseded`) уже освежила его до
    `base_ref` до вызова. Файла нет либо frontmatter/поле не разобрать —
    fail-closed: монотонность версии гадать нельзя (минор ревью #161).
    """
    rel = Path(state.target_dir) / "spec" / f"{state.ws_id}-tasks.md"
    if not rel.exists():
        raise RuntimeError(
            f"{rel} was not found on the base — there is nowhere to take the "
            "version of the previous delivery from"
        )
    try:
        meta, _ = split_frontmatter(rel.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise RuntimeError(
            f"{rel}: the frontmatter cannot be parsed ({exc}) — there is "
            "nowhere to take the version of the previous delivery from"
        ) from exc
    version = meta.get("version")
    if not isinstance(version, int):
        raise RuntimeError(
            f"{rel}: version={version!r} is not an integer, there is nowhere "
            "to take the version of the previous delivery from"
        )
    return version


def _tasks_blob_cb(state: RunState, n: int) -> Callable[[dict], None]:
    """Durable-запись ожидаемого блоба спеки ДО коммита (§I3.1).

    Отдельным действием от `_commit_facts_cb` намеренно: у окна «коммит
    создан, `head_sha` ещё не записан» опознание держится ровно на
    `tasks_blob` — записанный ПОСЛЕ коммита, он в этом окне всегда `null`,
    и `_recover_commit` объявил бы собственный коммит ревизии чужим.
    """

    def _cb(facts: dict) -> None:
        key = f"{_REVISION_PREFIX}{n}"
        recorded = {"tasks_blob": facts["tasks_blob"]}
        if "carry" in facts:
            recorded["carry"] = facts["carry"]
        state.ops[key] = {**state.ops[key], **recorded}
        save(state)

    return _cb


def _lost_status_note(lost: list) -> str:
    """Громкий абзац о начатых задачах, чей статус не перенесён (#541)."""
    changed = [(h, st) for h, st, kind in lost if kind != "removed"]
    removed = [(h, st) for h, st, kind in lost if kind == "removed"]
    lines = ["⚠️ **Status not carried over** (devtools#541)."]
    if changed:
        lines.append(
            "The blocks of these tasks changed in the reissue, and by §I11 they "
            "arrive as `TODO`. If the work is already done and covers the new "
            "body — restore the status before the revision is approved, "
            "otherwise `run` pays for it again:"
        )
        lines += [f"- {head}: was {status}" for head, status in changed]
    if removed:
        lines.append(
            "These started tasks are no longer in the reissue — nothing "
            "accounts for their work; make sure the removal is intended:"
        )
        lines += [f"- {head}: was {status}" for head, status in removed]
    return "\n".join(lines)


def _print_carry_report(state: RunState, n: int) -> None:
    """Печать только на CLI-пути; `deliver` остаётся библиотечной."""
    carry = state.ops[f"{_REVISION_PREFIX}{n}"]["carry"]
    print(
        f"state carried for {carry['matched_tasks']} of "
        f"{carry['total_tasks']} task blocks; "
        f"{carry['carried_checked_items']} of "
        f"{carry['total_checked_items']} checked items"
    )
    if lost := carry.get("lost_status"):
        print(_lost_status_note(lost))


def _commit_facts_cb(
    state: RunState, ops: Ops, n: int, prospective: str
) -> Callable[[dict], None]:
    """Durable-запись `head_sha` + сверка §I2 между commit и push.

    Отказ внутри колбэка оставляет коммит без push и ревизию в `started` —
    корректное состояние: его разбирает реконсиляция при следующем запуске.
    """

    def _cb(facts: dict) -> None:
        if facts["anchor_blob"] != prospective:
            raise RuntimeError(
                "the actual anchor stamp "
                f"{facts['anchor_blob'][:7]} diverged from the prospective one "
                f"{prospective[:7]} — the upstream was moved during the delivery"
            )
        key = f"{_REVISION_PREFIX}{n}"
        state.ops[key] = {**state.ops[key], "head_sha": facts["head_sha"]}
        save(state)

    return _cb


@dataclass(frozen=True)
class SupersedeResult:
    """Исход переиздания: номер PR и то, ЧЕМ этот номер является.

    Голый `int` этого не различал, а оператору различие критично:
    реконсиляция §I3 в терминальных исходах возвращает номер уже
    СУЩЕСТВУЮЩЕГО PR (первой доставки либо предыдущей ревизии), и CLI
    печатал поверх её правдивой строки «переизданная tasks-спека
    доставлена: PR #N» — читая последнюю строку при RC 0, оператор шёл
    мержить чужой PR как переиздание, хотя ни ветки
    `spec/<ws-id>-tasks-v<N>`, ни нового PR не создавалось.

    Различие СТРУКТУРНОЕ, а не эвристика на печатающей стороне: «а не
    печатали ли мы уже» — угадывание, которое разъезжается с кодом при
    первом же новом исходе.

    `kind`:

    - `delivered` — доставка выполнена ЭТИМ вызовом (новая ревизия либо
      достройка прерванной), `pr` — её номер;
    - `returned` — вернули существующий PR (§I3), ничего не создано;
    - `noop` — бесследный no-op §I5: апстрим не менялся, PR нет, своих
      записей вызов не делает (кроме, возможно, записи реконсиляции §I3
      в этом же вызове — её называет вывод).
    """

    kind: Literal["delivered", "returned", "noop"]
    pr: int | None = None

    def __post_init__(self) -> None:
        if (self.pr is None) != (self.kind == "noop"):
            raise ValueError(
                f"SupersedeResult: kind={self.kind!r} is incompatible with "
                f"pr={self.pr!r} — every outcome except noop has a PR number"
            )


#: Причина отменённых сверок §I8/§I5 в состоянии NSD — одна формулировка.
_NSD_REASON = "there is no previous successful delivery"


def _require_no_successful_delivery(
    state: RunState,
    ops: Ops,
    skip: int | None,
    discharged: frozenset[int],
    base_sha: str,
) -> None:
    """Предикат NSD (спека 2026-09-28 §3) — иначе прежний отказ.

    Вызывается там, где `_last_delivery` вернула `None` (п.2 предиката —
    следствие п.1, проверяется как утверждение, не как вход):

    1. в леджере есть хотя бы одна запись доставки в статусе `completed`,
       и КАЖДАЯ такая запись отозвана (`_replaced_revisions`) либо
       заменяется этим вызовом (`skip`); при этом `tasks-deliver` не
       `started` — упавшую первую доставку, у которой PR `spec/<ws>-tasks`
       мог быть создан, разбирает `deliver_for_run`, а NSD открыл бы рядом
       `spec/<ws>-tasks-v<N>`. Пустой леджер — прежний отказ;
    3. спеки `spec/<ws-id>-tasks.md` в base нет — строгим
       `show_file_for_carry`, который отличает «доказанно нет» от
       упавшего чтения (исключение уходит наверх как отказ). Без этой
       проверки `supersedes: null` затёр бы доставленную спеку без
       переноса §I11.
    """
    v1 = state.ops.get(_V1_KEY) or {}
    completed = [
        n
        for n, op in ([(1, v1)] + _revisions(state))
        if op.get("status") == "completed"
    ]
    revoked = _replaced_revisions(state, discharged) | {skip}
    if not completed or not set(completed) <= revoked or v1.get("status") == "started":
        raise RuntimeError(
            "there have been no deliveries yet — nothing to reissue; an "
            "ordinary delivery goes without --supersede"
        )
    assert _last_delivery(state, skip, discharged) is None
    rel = f"spec/{state.ws_id}-tasks.md"
    if ops.show_file_for_carry(state.target_dir, base_sha, rel) is not None:
        raise RuntimeError(
            f"the spec is in base ({rel} at {base_sha[:7]}), but the ledger "
            "has no delivery — the ledger and base diverge; the reissue is "
            "fail-closed: resolve the divergence manually"
        )


def _admission_refusal(
    state: RunState, ops: Ops, legacy_bundle: int | None
) -> str | None:
    """Актуальный допуск узлов `review/v1` бандла перед успехом без полного
    пути (решение владельца 01.11) — `act_status.noop_refusal` по DAG прогона."""
    from governance import act_status

    return act_status.noop_refusal(state, ops, _dag_for(legacy_bundle))


def _require_admission(
    state: RunState, ops: Ops, legacy_bundle: int | None, done: str
) -> None:
    """Успех по сохранённому результату (доставка уже есть) — только при
    актуальном допуске узлов `review/v1`; иначе отказ (fail closed),
    сохранённое не меняется."""
    refusal = _admission_refusal(state, ops, legacy_bundle)
    if refusal is not None:
        raise RuntimeError(
            f"{done}, but the review/v1 admission is not confirmed — {refusal}"
        )


def deliver_superseded(
    state: RunState,
    ops: Ops,
    legacy_bundle: int | None = None,
    replace: Replacement | None = None,
) -> SupersedeResult:
    """Санкционированное переиздание tasks-спеки (спека 2026-09-09).

    Порядок: синхронизация base → реконсиляция незакрытой ревизии (§I3) →
    разбор PR первой доставки, если последняя доставка — она (§I3 для
    легаси-v1) → вывод/сверка активного DAG предыдущей доставки (§I8) →
    `content_anchor` (§I5) → сверка с записанным `content_anchor`
    предыдущей доставки → ТОЛЬКО при расхождении: provenance
    correction-PR (§I7) → проспективный anchor (§I2) → намерение (§I4,
    write-ahead) → доставка в НОВУЮ ветку `spec/<ws-id>-tasks-v<N>`.

    Сверка §I5 стоит ВЫШЕ разрешения провенанса намеренно (решение
    владельца 2026-09-09). Провенанс ищет ПОСЛЕДНИЙ коммит, менявший
    анкер; после доставки это штамп-коммит нашего же tasks-PR, а его
    подпись — не подпись бандл-PR. Пока §I5 сравнивал пост-штамповый
    anchor, подпись лежала ВНУТРИ сравниваемых байтов, равенство не
    достигалось никогда, и каждый `--supersede` заводил очередную
    ревизию. `content_anchor` подписи не видит и провенанса не требует —
    бесследный no-op происходит ДО того, как переиздание могло бы
    принять СВОЙ ЖЕ tasks-PR за correction.

    Реконсиляция ТЕРМИНАЛЬНА для вызова во всех исходах, кроме
    `abandon_and_next`: `return_pr`/`complete` возвращают PR ревизии, а
    `continue` доводит ЕЁ ЖЕ доставку (в её ветке, по её намерению). Ниже
    реконсиляции код доходит только тогда, когда незакрытых ревизий нет —
    второй открытый PR не заводится ни при каком состоянии леджера (§I3).

    Возврат — `SupersedeResult`: `kind="delivered"` (доставка выполнена
    этим вызовом), `kind="returned"` (вернули существующий PR — исходы
    реконсиляции §I3, включая PR первой доставки) либо `kind="noop"` —
    бесследный no-op §I5: апстрим не менялся с прошлой доставки, своих
    записей вызов не делает (кроме, возможно, записи реконсиляции §I3 в
    этом же вызове — её называет вывод).

    `replace` — явный replace-переход (§I10): незамерженное предложение
    названной ревизии снимается со стола и заменяется новым. Порядок
    внутри вызова — владельческий: валидация заменяемой ревизии → durable
    намерение новой с `replaces_*` → закрытие заменяемого PR → доставка →
    удаление ветки заменённой ревизии.

    Замена стоит ВЫШЕ бесследного no-op §I5, и это не оптимизация:
    §I5 спрашивает про АПСТРИМ («менялось ли содержание»), а замена — про
    ПРЕДЛОЖЕНИЕ («лежит ли на столе дефектный PR»). Живой случай
    (devtools#172) — дефект в ПОДПИСИ штампа при неизменном апстриме, а
    `content_anchor` подписи не видит по построению (§I2). Сработай §I5
    первым, замена стала бы недостижима ровно в том классе случаев, ради
    которого заведена.

    Успешной доставки нет (NSD, спека 2026-09-28 §3): все завершённые
    доставки отозваны — например, отклонённая первая доставка заменена
    ходом `--replace-revision 1`. Тогда ревизия доставляется без сверок
    §I5/§I8 (`comparison: unavailable`), с `supersedes: null`,
    `version: 1` и S8 evidence; предикат читается из леджера и работает
    на любой цепочке замен и отказов. Гонка с переоткрытием PR первой
    доставки (§5) проверяется до цикла реконсиляции.
    """
    if state.status != "completed":
        raise RuntimeError(
            f"run {state.run_id!r} has status {state.status!r}, 'completed' is required"
        )
    if ops.is_dirty(state.target_dir):
        raise RuntimeError(
            f"target_dir {state.target_dir!r} is dirty — the reissue was not started"
        )
    base_ref = state.base_ref or "master"
    ops.checkout_and_pull(state.target_dir, base_ref)
    base_sha = ops.rev_parse(state.target_dir, "HEAD")
    if base_sha is None:
        # Fail-closed (минор ревью Task 7, B7): при None сверка «база та
        # же» (`_reconcile_revision`) вырождается в тождество, а сообщение
        # abandon падает TypeError на `None[:7]`.
        raise RuntimeError(
            f"rev_parse HEAD in {state.target_dir!r} gave no SHA — the base "
            "is unknown, the reissue was not started"
        )

    active = _dag_for(legacy_bundle)
    # Валидация заменяемой ревизии — ПЕРВЫМ шагом порядка владельца и до
    # единого эффекта: она read-only и отказывает раньше, чем леджер
    # тронут. На повторе (намерение уже durable) её результат не нужен —
    # шаги замены читаются из намерения, — но проверка всё равно уместна:
    # вмешаться в заменяемый PR могли и между заходами.
    # Гонка с переоткрытием (§5 спеки 2026-09-28) — до цикла
    # реконсиляции и до ответа на повтор замены: только чтение.
    _check_v1_after_replacement(state, ops)
    if replace is not None and replace.revision == 1:
        repeated = _v1_replacement_repeat(state, ops)
        if repeated is not None:
            _require_admission(
                state,
                ops,
                legacy_bundle,
                f"return of the replacement PR #{repeated.pr} of the first delivery",
            )
            return repeated
    replace_fields = _validate_replacement(state, ops, replace) if replace else {}

    # Незавершённая ревизия реконсилируется ДО любых новых эффектов, и её
    # решение исполняется ЦЕЛИКОМ: игнорировать "continue"/"complete"/
    # "return_pr" значит завести ВТОРОЙ открытый PR, что §I3 запрещает
    # явным разбором конфликта I3×I4 — а состояние ещё и
    # самовоспроизводится (каждый следующий запуск плодит ревизию и PR).
    # Терминальны для вызова все исходы, кроме `abandon_and_next`.
    # Пара «номер, причина» брошенной этим вызовом ревизии — для §I5-блока
    # ниже (Q-03): объявлена и инициализирована `None` ДО цикла, чтобы не
    # опираться на подтекающие переменные цикла (`n`, `op` после `break`).
    abandoned: tuple[int, str] | None = None
    for n, op in reversed(_revisions(state)):
        status = op.get("status")
        if status not in ("started", "completed"):
            continue  # abandoned — терминальна, смотрим предыдущую
        if status == "started":
            _require_resumable_epoch(n, op)
        if replace is not None and n == replace.revision:
            # Заменяемая ревизия не реконсилируется: её предложение
            # снимается со стола этим же вызовом. Без пропуска §I3 вернул
            # бы её PR («completed | OPEN → вернуть существующий»), и
            # замена была бы недостижима — та самая ловушка, ради снятия
            # которой переход и заведён.
            continue
        # PR ревизии и его факты запрашиваются ЗДЕСЬ, по одному разу, и
        # передаются в `_reconcile_revision` аргументом (минор C-8): она
        # имя перехода возвращает, а номер PR нужен и вызывающему.
        pr = (
            ops.find_pr(state.repo_slug, op["branch"], any_state=True)
            if op.get("branch")
            else None
        )
        facts = ops.pr_facts(state.repo_slug, pr) if pr is not None else {}
        if status == "completed" and (pr is None or facts.get("state") == "MERGED"):
            # §I3 «completed | MERGED»: доставка состоялась, переиздание
            # решается ТОЛЬКО по §I5 — реконсилировать нечего. Остальные
            # состояния PR завершённой ревизии (OPEN → вернуть его;
            # CLOSED-unmerged → fail-closed) разбирает _reconcile_revision.
            if pr is not None:
                # PR ревизии существует ⇒ шаг удаления ветки заменённой
                # ревизии разрешён (порядок владельца). Ниже по ходу
                # вызова этот `op` уже не встретится — цикл прерывается.
                _replacement_cleanup(state, ops, op)
            break
        decision = _reconcile_revision(
            n,
            op,
            base_sha,
            pr,
            facts,
            replaced=_replaced_by(state, n, pr) is not None,
        )
        if decision == "replaced":
            # §I10: закрытие этого PR — ожидаемое состояние, о нём
            # говорит более поздняя запись. Ревизия из разбора выбывает
            # так же, как `abandoned`.
            continue
        if (
            decision in ("complete", "continue")
            and pr is not None
            and not op.get("head_sha")
        ):
            # Идентичность PR сверяется по `head_sha` намерения, а при
            # пустом `head_sha` сверка пропускается — чужой PR под именем
            # нашей ветки завершил бы ревизию. Наш коммит пишет `head_sha`
            # ДО push (§I3), значит «PR есть, head_sha пуст» = PR завёл
            # не этот прогон. Присваивать его нельзя.
            raise RuntimeError(
                f"revision {n}: PR #{pr} exists, while head_sha in its "
                "intent is empty — the delivery of this run did not create it; "
                f"decide the fate of the PR explicitly: --abandon-revision {n}"
            )
        if decision == "abandon_and_next":
            reason = (
                f"base moved ({op.get('base_sha', '?')[:7]} → "
                f"{base_sha[:7]}), there is no open PR"
            )
            _abandon_revision(state, n, reason)
            abandoned = (n, reason)
            break
        if decision == "return_pr":
            # Окно «PR новой ревизии создан, ветка заменённой ещё жива»:
            # хвост замены доводится и на возврате существующего PR, иначе
            # он не доводился бы никогда — этот исход терминален.
            _require_admission(
                state, ops, legacy_bundle, f"return of PR #{pr} of revision {n}"
            )
            _replacement_cleanup(state, ops, op)
            print(
                f"revision {n} is already delivered — PR #{pr}; "
                "a new revision is not created"
            )
            return SupersedeResult("returned", pr)
        if decision == "complete":
            _require_admission(
                state,
                ops,
                legacy_bundle,
                f"return of the merged PR #{pr} of revision {n}",
            )
            _complete_revision(
                state,
                n,
                pr=pr,
                anchor=op["prospective_anchor"],
                content_anchor=op.get("content_anchor"),
                head_sha=op["head_sha"],  # непуст по гварду выше
            )
            _replacement_cleanup(state, ops, op)
            # Доставка состоялась; нужно ли ещё одно переиздание — решает
            # следующий запуск по §I5.
            print(f"revision {n} was delivered earlier — PR #{pr} is merged")
            return SupersedeResult("returned", pr)
        # "continue": возобновляем ревизию n в ЕЁ ветке, а не заводим новую.
        if _dag_for(legacy_bundle) != tuple(
            (f, tuple(u)) for f, u in op.get("dag", [])
        ):
            raise RuntimeError(
                f"revision {n} was started with another DAG composition — "
                "repeat the run with the same --legacy-bundle as in its intent"
            )
        if pr is not None:
            # Доставка дошла до конца: идентичность коммита доказана
            # `_reconcile_revision` (`headRefOid` == `head_sha`), а ветку
            # этот исход не трогает — доставка не переигрывается. Поэтому
            # гвард §I3.1 (`_recover_commit`) здесь НЕ зовётся: он сверяет
            # ЛОКАЛЬНЫЙ head, и уехавшая локальная ветка ломала бы строку
            # §I3 «started | PR OPEN | идентичность сошлась», которая
            # обещает возврат существующего PR.
            _require_admission(
                state,
                ops,
                legacy_bundle,
                f"return of the open PR #{pr} of revision {n}",
            )
            _complete_revision(
                state,
                n,
                pr=pr,
                anchor=op["prospective_anchor"],
                content_anchor=op.get("content_anchor"),
                head_sha=op["head_sha"],  # непуст по гварду выше
            )
            _replacement_cleanup(state, ops, op)
            print(f"revision {n} was delivered earlier — PR #{pr}")
            return SupersedeResult("returned", pr)
        # PR-а нет: доставка не дошла до последнего шага. Повторяем её
        # ДЕТЕРМИНИРОВАННО из намерения — байты те же, потому что
        # generated_at/version/branch зафиксированы в намерении, а
        # commit_paths на пустом индексе не создаёт второй коммит.
        # Бросает на чужом коммите/ветке и на «head_sha записан, ветки в
        # клоне нет» (там опознавать нечем, а переиздание затёрло бы SHA).
        # Решение владельца 01.11 (d1): гейт §I12 судился при записи
        # намерения — актуальный допуск проверяется до любого эффекта.
        _require_admission(
            state,
            ops,
            legacy_bundle,
            f"repeat of the delivery of revision {n} from the intent",
        )
        _recover_commit(state, ops, n, op)
        # NSD-ревизия несёт S8 evidence (§3 спеки 2026-09-28): путь
        # возобновления до предиката не доходит, признак — в намерении.
        resumed_s8 = _s8_verdicts(state) if op.get("nsd") else None
        # §I7: состав подписываемых узлов берётся ИЗ НАМЕРЕНИЯ, а не
        # пересчитывается. Проспективный anchor ревизии посчитан с ним же,
        # и разойдись они — доставка упёрлась бы в гард §I2 на собственном
        # повторе. Намерения, записанные до поузлового §I7, состава не
        # несут: для них — фактический состав correction-PR.
        # Окна A и B замены: намерение durable, а заменяемый PR ещё
        # открыт (A) либо уже закрыт (B). Шаг идемпотентен и читается ИЗ
        # НАМЕРЕНИЯ — повтор доводит его, даже когда запущен без
        # `--replace-revision`.
        _replacement_close(state, ops, op)
        pr = deliver(
            target_dir=state.target_dir,
            repo_slug=state.repo_slug,
            ws_id=state.ws_id,
            subject=state.subject,
            bundle_dir=state.bundle_dir,
            base_ref=base_ref,
            ops=ops,
            generated_at=op["expected_generated_at"],
            legacy_bundle=legacy_bundle,
            profile=state.profile,
            branch=op["branch"],
            version=op["tasks_version"],
            # Состояние исполнения — из base ЭТОЙ ревизии, взятого из
            # намерения, а не из текущего `base_sha`: детерминизм повтора
            # не должен зависеть от того, куда с тех пор уехал апстрим.
            # (Исход "continue" достижим только при `same_base`, так что
            # значения совпадают, — но источник назван явно.)
            carry_from=ops.show_file_for_carry(
                state.target_dir,
                op["base_sha"],
                f"spec/{state.ws_id}-tasks.md",
            ),
            report_carry=True,
            before_commit=_tasks_blob_cb(state, n),
            after_commit=_commit_facts_cb(state, ops, n, op["prospective_anchor"]),
            s8_verdicts=resumed_s8,
        )
        _print_carry_report(state, n)
        # head_sha уже записан колбэком durable — между коммитом и push.
        _complete_revision(
            state,
            n,
            pr=pr,
            anchor=op["prospective_anchor"],
            content_anchor=op.get("content_anchor"),
        )
        _replacement_cleanup(state, ops, op)
        return SupersedeResult("delivered", pr)

    # Обязательство брошенной ревизии-замены переходит на следующую: PR
    # отозван (или ещё ждёт отзыва), ветка жива, а forward-ссылка обязана
    # продолжать существовать — иначе §I3 снова поймает закрытый PR как
    # «отклонён человеком».
    #
    # Считается ПОСЛЕ реконсиляции, и это не косметика (major ревью
    # PR #174): цикл выше сам переводит ревизию-замену в `abandoned`
    # (`abandon_and_next` на сдвинувшемся base), а до цикла её статус ещё
    # `started` — перенос, посчитанный раньше, брал бы устаревший ответ
    # «переносить нечего». Новая ревизия уходила бы без `replaces_*`,
    # закрывать было бы нечего, и отозванный PR остался бы ОТКРЫТЫМ
    # вторым на ту же спеку.
    # Разрядка отзывов считается ОДИН раз на вызов и питает обе
    # производные: перенос обязательства и выбор предыдущей доставки.
    # Сетевого запроса нет вовсе, если в леджере нет ни одного отзыва.
    discharged = _discharged_replacements(state, ops)
    if not replace_fields:
        replace_fields = _pending_replacement(state, discharged)

    # ПОСЛЕ реконсиляции (дефект 3 ревью Task 7): она может перевести
    # `started` → `completed`, и тогда предыдущая доставка — именно та.
    skip = replace_fields.get("replaces_revision")
    prev = _last_delivery(state, skip=skip, discharged=discharged)
    # Успешной доставки нет (NSD, спека 2026-09-28 §3) — свойство ЛЕДЖЕРА,
    # а не хода: особый путь, включённый ходом, работал бы на один заход
    # (брошенная ревизия-замена либо закрытый PR замены возвращали бы
    # воркстрим в тупик «доставок ещё не было»).
    nsd = prev is None
    if nsd:
        _require_no_successful_delivery(state, ops, skip, discharged, base_sha)
        prev_n, prev_op = None, {}
        # §I8 не производится: сверять не с чем. Слово той же формы, что
        # у отменённой сверки (#443), `dag_source: "none"`.
        dag, dag_source, dag_reason = None, "none", _NSD_REASON
    else:
        prev_n, prev_op = prev
        if prev_n == 1:
            # §I3 строка 1 для исторической v1: цикл выше её не видит
            # (`_revisions` собирает только `tasks-deliver-v<N>`), и без
            # этой ветки состояние «первая доставка ещё висит открытым PR»
            # проваливалось в `_previous_tasks_version` и отказывало
            # сообщением про версию — RC 1 вместо контрактных RC 0 +
            # возврат PR, и диагностика уводила оператора не туда (major
            # C-1).
            v1_pr = _reconcile_v1(state, ops, prev_op)
            if v1_pr is not None:
                _require_admission(
                    state,
                    ops,
                    legacy_bundle,
                    f"return of PR #{v1_pr} of the first delivery",
                )
                print(
                    f"the first delivery is already open as PR #{v1_pr} — "
                    "nothing to reissue until it is merged; a new "
                    "revision is not created"
                )
                return SupersedeResult("returned", v1_pr)
        dag, dag_source, dag_reason = _previous_dag(
            state,
            ops,
            prev_op,
            state.target_dir,
            state.bundle_dir,
            base_sha,
        )
    if dag is None:
        # Единственная точка печати (Механика п. 4): привязана к тому же
        # исходу, которым сверка §I8 отменяется — рядом с условием отказа
        # ниже и до §I5, формой §I5 (`comparison: unavailable`, devtools#173).
        print(
            "the §I8 comparison was not performed (comparison: unavailable): "
            f"{dag_reason}"
        )
    if dag is not None and dag != active:
        raise RuntimeError(
            "the composition of the active DAG differs from the previous "
            "delivery — this is not a reissue but another delivery"
        )
    # §I5 — ДО провенанса и ДО любого сетевого вызова: `content_anchor`
    # считается локально по проштампованному дереву и подписи не видит.
    content = _content_anchor(
        state.target_dir,
        state.bundle_dir,
        legacy_bundle,
        state.brief,
        ws_id=state.ws_id,
    )
    recorded_content = prev_op.get("content_anchor")
    comparable = _comparable_anchors(recorded_content, content)
    traceless = (
        # Незакрытое обязательство замены снимает бесследный no-op §I5:
        # он отвечает про АПСТРИМ, а замена — про ПРЕДЛОЖЕНИЕ. Живой
        # случай (дефект подписи при неизменном апстриме) даёт равные
        # `content_anchor` по построению — §I5 сработал бы первым и
        # сделал замену недостижимой ровно там, где она и нужна.
        #
        # Условие стоит на `replace_fields`, а не на аргументе `replace`
        # (major ревью PR #174): обязательство бывает и перенятым от
        # брошенной ревизии-замены, и тогда флага в этом запуске нет — а
        # no-op молча испарил бы обязательство при RC 0, оставив
        # отозванный PR открытым, а его ветку живой.
        not replace_fields and comparable and recorded_content == content
    )
    # В-1 (решение владельца 01.11): равный хеш — оптимизация, допуск узлов
    # `review/v1` проверяется заново перед no-op; не подтверждён — дальше гейт
    # §I12 (`read_dag_state`) по прежним правилам: долг — отказ, недоступно —
    # стоп.
    unconfirmed = _admission_refusal(state, ops, legacy_bundle) if traceless else None
    if unconfirmed is not None:
        print(
            "the upstream did not change, but the review/v1 admission is not "
            f"confirmed — there is no traceless no-op ({unconfirmed})"
        )
    if traceless and unconfirmed is None:
        print(
            "the upstream did not change — a reissue is not required "
            f"(content_anchor {content[:7]})"
        )
        if abandoned is not None:
            n_abandoned, abandon_reason = abandoned
            print(
                f"revision {n_abandoned} was abandoned by this call: {abandon_reason}"
            )
        notice = _debt_notice(
            state,
            ops,
            legacy_bundle,
            traceless=abandoned is None,
        )
        if notice:
            print(notice)
        return SupersedeResult("noop")

    if not comparable:
        # Объяснение печатается ЗДЕСЬ, а не только при записи ревизии
        # ниже, и это требование контракта, а не удобство: у легаси с
        # долгом гейт отказывает раньше записи, и без печати оператор
        # видел бы отказ §I12, не узнав, почему бесследного no-op'а не
        # случилось. «Изменился» текст не говорит ни в одной ветке —
        # никто этого не устанавливал; говорит он ровно то, что есть:
        # сверить не с чем.
        print(
            "the §I5 comparison was not performed (comparison: unavailable): "
            + (_NSD_REASON if nsd else _incomparable_reason(recorded_content, content))
        )

    # Гейт §I12 — ПОСЛЕ §I5 и до записи ревизии: там, где доставки не
    # будет, защищать нечего. Бесследным no-op'ом выше завершается ТОЛЬКО
    # воркстрим, чей долг попадает в слепые зоны §I5 — их состав живёт в
    # блоке контракта «Какие долги §I5 вообще способен спрятать», здесь
    # ссылка, не пересказ (devtools#195). Всё остальное доходит сюда — к
    # первой проверке переиздания, способной отказать.
    #
    # Легаси-воркстрим (запись v1) сюда доходит ВСЕГДА: сравнить v1 с v2
    # нечем, §I5 промолчал, и гейт — первая проверка, способная ответить.
    # RC 0 для такого воркстрима контракт больше не обещает (решение
    # владельца 2026-09-11): долг гасится одобрением DAG, а не тем, что
    # сравнение не удалось.
    judged_base = _approved_dag_or_refuse(state, ops, legacy_bundle)
    # Ревизия из NSD — первая, которая дойдёт до base, и обязана нести
    # обещанное S8 evidence, как первая доставка (`deliver_for_run`).
    # Читается ДО намерения: нет файла — отказ без единой записи.
    s8_verdicts = _s8_verdicts(state) if nsd else None

    prospective = _prospective_anchor(state.target_dir, state.bundle_dir, legacy_bundle)
    n = _next_revision(state)
    generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
    # §I6: версия считается от спеки в base. В NSD её там нет (проверено
    # предикатом) — версия 1, хоть номер отозванного предложения и
    # повторяется: два предложения различают ревизия и `replaces_*`.
    version = 1 if nsd else _previous_tasks_version(state) + 1
    branch = f"spec/{state.ws_id}-tasks-v{n}"
    intent = {
        "branch": branch,
        "base_sha": base_sha,
        "prospective_anchor": prospective,
        "content_anchor": content,
        "tasks_version": version,
        "dag": [[f, list(u)] for f, u in active],
        "dag_source": dag_source,
        "supersedes": prev_n,
        "expected_generated_at": generated_at,
        # Заполняется хуком `before_commit` доставки (`_tasks_blob_cb`) —
        # ДО коммита, отдельно от head_sha. Порознь они не для красоты:
        # пока оба писались одним действием после коммита, состояние
        # «коммит есть, head_sha ещё нет» приходило и с пустым tasks_blob,
        # и строка §I3.1 «null + подходящий коммит → принять его» была
        # недостижима — восстановление объявляло собственный коммит
        # ревизии чужим.
        "tasks_blob": None,
        # Замена (§I10): ДВЕ независимые связи. `supersedes` выше —
        # какую последнюю УСПЕШНО ДОСТАВЛЕННУЮ спецификацию переиздаём;
        # `replaces_*` — какое незамерженное ошибочное ПРЕДЛОЖЕНИЕ
        # снимаем со стола. Пустой словарь на обычном переиздании: полей
        # нет вовсе, а не `None` — «замены не было» и «замена чего-то
        # неизвестного» не одно и то же.
        **replace_fields,
    }
    if nsd:
        # Признак для пути возобновления (`continue`): он сам зовёт
        # `deliver` и до предиката не доходит, а S8 передать обязан.
        intent["nsd"] = True
    if not comparable:
        # §6 спеки: сверка была невозможна — фиксируем это В ЖУРНАЛЕ.
        # Случая два, и оба дают ОДИН исход: величины нет вовсе либо она
        # посчитана канонизацией другой эпохи. Ни в одном из двух сверки
        # не было, и притворяться, будто она состоялась, нельзя ни в одну
        # сторону. `anchor` записи старого образца задним числом тоже не
        # переосмысливается — он отвечал на другой вопрос (§I2).
        intent["comparison"] = "unavailable"
        # Печати здесь НЕТ: то же объяснение уже прозвучало у сверки §I5
        # выше — там, откуда его слышно и при отказе гейта. Повтор в
        # одном вызове только создавал бы впечатление двух разных
        # событий.
    _start_revision(state, n, intent)
    # Порядок владельца: намерение durable → ЗАКРЫТЬ заменяемый PR →
    # доставить. Наоборот нельзя: доставка завела бы второй открытый PR
    # на ту же спеку, а падение между ними не оставило бы следа, по
    # которому повтор понял бы, что закрывать.
    _replacement_close(state, ops, state.ops[f"{_REVISION_PREFIX}{n}"])
    pr = deliver(
        target_dir=state.target_dir,
        repo_slug=state.repo_slug,
        ws_id=state.ws_id,
        subject=state.subject,
        bundle_dir=state.bundle_dir,
        base_ref=base_ref,
        ops=ops,
        generated_at=generated_at,
        legacy_bundle=legacy_bundle,
        profile=state.profile,
        branch=branch,
        version=version,
        expected_base_sha=judged_base,
        # Переиздают ровно те воркстримы, что уже в работе: состояние
        # исполнения переносится из ДОСТАВЛЕННОЙ спеки в base (тот же
        # источник, что у `_previous_dag`), не из рабочего дерева и не из
        # HEAD — base зафиксирован `base_sha` намерения. В NSD спеки в
        # base нет (доказано предикатом) — переносить нечего.
        carry_from=None
        if nsd
        else ops.show_file_for_carry(
            state.target_dir, base_sha, f"spec/{state.ws_id}-tasks.md"
        ),
        report_carry=True,
        before_commit=_tasks_blob_cb(state, n),
        after_commit=_commit_facts_cb(state, ops, n, prospective),
        s8_verdicts=s8_verdicts,
    )
    _print_carry_report(state, n)
    # head_sha здесь НЕ пишется: он уже записан колбэком durable — между
    # коммитом и push (§I3), а не после создания PR.
    _complete_revision(state, n, pr=pr, anchor=prospective, content_anchor=content)
    # Последний шаг порядка владельца: ветка заменённой ревизии удаляется
    # только теперь — намерение durable, заменяемый PR закрыт, новый PR
    # создан. Всё, что раньше, оставило бы ошибочный артефакт без ветки
    # при недоведённой замене.
    _replacement_cleanup(state, ops, state.ops[f"{_REVISION_PREFIX}{n}"])
    return SupersedeResult("delivered", pr)


def deliver_approve(
    state: RunState,
    ops: Ops,
    legacy_bundle: int | None = None,
) -> int:
    """Доставка approve-штампа владельца PR-ом → номер PR (нового или уже
    открытого).

    Штамп пишет `spec approve tasks --profile …` (devtools#386) — мост его
    только ПРОВЕРЯЕТ (`check_approved`) и доставляет; прежняя нормализация
    frontmatter (`--conform-approve`) снята: всё, что она доводила, теперь
    делает spec-runner по stage-профилю.

    Глобального dirty-гарда здесь НЕТ намеренно: approve-штамп владельца
    живёт в рабочем дереве незакоммиченным — он и есть груз этого PR.
    commit_paths берёт только tasks-файл и stage-профиль.

    Проверка идёт В НАЧАЛЕ функции, ДО постановки ветки: отказ не должен
    оставлять в target созданную approve-ветку. Единственный эффект до
    ветки — эталон профиля у спеки, доставленной до #386 (см. ниже): без
    него шаг, который называет отказ, выполнить нечем.

    Идемпотентность (приёмка PR #117, круги 1–2): при уже открытом PR
    ветки повторный запуск НЕ создаёт второй PR (`gh pr create` упал бы),
    но по-прежнему доставляет текущее содержимое — свежий незакоммиченный
    approve-штамп владельца коммитится и пушится В ТУ ЖЕ ветку (пустой
    индекс/актуальный push — no-op у RealOps).
    """
    target_dir = state.target_dir
    repo_slug = state.repo_slug
    ws_id = state.ws_id
    # Гейта §I12 здесь НЕТ, и это не упущение. Контракт перечисляет
    # гейтируемые пути поимённо — «первая доставка, `--supersede`,
    # `--replace-revision`» (§I12, таблица); доставка штампа TASKS-СПЕКИ
    # узлов бандла не судит. Допуск по статусу узла проверяет сам
    # `spec approve` по профилю.
    # Состав — первым, как у всех путей: иначе забытый/лишний
    # --legacy-bundle положил бы эталон ЧУЖОГО режима и назвал не ту причину.
    _check_bundle_composition(target_dir, state.bundle_dir, _dag_for(legacy_bundle))
    # Спека, доставленная ДО devtools#386, пришла без профиля — и
    # `spec approve --profile` в таком репо запустить нечем. Мост кладёт
    # эталон сам (тот же, что положила бы доставка) и называет следующий
    # шаг; профиль уезжает этим же approve-PR.
    profile_rel, profile_text = stage_profile(ws_id, state.bundle_dir, legacy_bundle)
    _check_stage_profile(target_dir, profile_rel, profile_text)
    profile_path = Path(target_dir) / profile_rel
    if not profile_path.exists():
        profile_path.parent.mkdir(parents=True, exist_ok=True)
        profile_path.write_text(profile_text, encoding="utf-8")
        raise RuntimeError(
            f"the repo had no {profile_rel} (the spec was delivered before "
            "devtools#386) — the reference was written to the working tree; "
            f"run `{approve_command(ws_id, legacy_bundle)}` and repeat "
            "--deliver-approve: the profile will travel in the same PR"
        )
    check_approved(target_dir, ws_id, state.bundle_dir, legacy_bundle=legacy_bundle)
    branch = f"spec/{ws_id}-tasks-approve"
    existing = ops.find_pr(repo_slug, branch)
    base_ref = state.base_ref or "master"
    local_head = ops.rev_parse(target_dir, branch)
    in_base = (
        None
        if local_head is None
        else ops.is_ancestor(target_dir, local_head, base_ref)
    )
    if existing is None and local_head is not None and in_base is None:
        # Терм. ревью #549 (recheck): «не знаю» не сворачивается в «нет» —
        # иначе неустановленная свежесть ветки уходила бы в доставку.
        raise RuntimeError(
            f"whether commit {local_head[:12]} of branch {branch} is in the "
            f"history of {base_ref} is not established (the base does not "
            "resolve in target?); nothing was done, check the run's base_ref "
            "and repeat"
        )
    if existing is None and (local_head is None or in_base):
        # devtools#543: открытого PR нет, своей работы на ветке нет —
        # ставим её от базы прогона заново (`switch -C`), незакоммиченный
        # штамп едет с деревом. `ensure_branch` взял бы остаток упавшей
        # попытки как есть, на базе ДО исправления, и повтор упирался бы
        # в тот же отказ.
        ops.switch_to(target_dir, branch, base_ref)
    else:
        # Свой коммит на ветке (крэш-окно «коммит штампа есть, PR нет»,
        # терм. ревью #549) либо факт не установлен — ветка берётся как
        # есть: `switch -C` унёс бы коммит штампа владельца в reflog.
        try:
            ops.ensure_branch(target_dir, branch)
        except subprocess.CalledProcessError as exc:
            # `main` ловит только RuntimeError — без перевода оператор
            # получил бы трейсбек (терм. ревью #549, recheck).
            raise RuntimeError(
                f"could not switch to {branch} (rc={exc.returncode}): "
                "the branch has its own stamp commit, and the working-tree "
                f"edits conflict with it — run `git switch {branch}` by "
                "hand, resolve the divergence and repeat --deliver-approve"
            ) from exc
    rel = f"spec/{ws_id}-tasks.md"
    # Профиль — в списке всегда: у уже закоммиченного эталона `git add`
    # ничего не меняет, а положенный миграцией выше уезжает этим PR.
    ops.commit_paths(
        target_dir,
        [rel, profile_rel],
        f"spec: {ws_id} tasks — owner's approve stamp",
    )
    ops.push_branch(target_dir, branch)
    if existing is not None:
        return existing
    return ops.create_draft_pr(
        target_dir,
        repo_slug,
        branch,
        f"spec: {ws_id} tasks — approve",
        (
            f"Stamp of the owner's approval for spec/{ws_id}-tasks.md "
            f"(normally — `{approve_command(ws_id, legacy_bundle)}`). The "
            "bridge checked: status approved, traces_to starts with "
            f"{_node_id(_dag_for(legacy_bundle)[-1][0])}, the upstream_hashes "
            "pin matches the current bytes of the node (the node has not "
            "changed since the pin). The bridge did not rewrite the "
            "frontmatter."
        ),
        "",
    )


def main(argv: list[str] | None = None) -> int:
    """CLI: параметры доставки берутся из леджера прогона (`run.json`)."""
    parser = argparse.ArgumentParser(
        description=(
            "Bridge from a merged behaviour-spec bundle to the draft tasks spec "
            "for spec-runner: renders spec/<ws-id>-tasks.md and delivers it by PR."
        )
    )
    parser.add_argument("--run-id", required=True)
    parser.add_argument(
        "--deliver-approve",
        action="store_true",
        help="after the owner's `spec approve tasks --profile …`: check "
        "the stamp and deliver it as a PR",
    )
    # Снятый флаг (devtools#386) принимается парсером и ОТКАЗЫВАЕТ с
    # названной причиной — «unrecognized arguments» не сказал бы, куда идти.
    parser.add_argument(
        "--conform-approve",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--legacy-bundle",
        type=int,
        choices=(3, 4, 5),
        default=None,
        help="the exact actual composition of a legacy bundle: 3 — "
        "charter+requirements+behaviour-spec (no design/acceptance/"
        "decomposition); 4 — + design (no acceptance/decomposition); "
        "5 — + decomposition, but WITHOUT acceptance (a bundle from before "
        "the rollout of the acceptance node, decomposition pins only "
        "design); without the flag — the full DAG (+ acceptance, "
        "decomposition pins design and acceptance); the value must match "
        "the contents of the directory EXACTLY, an extra or a missing node "
        "is a refusal",
    )
    parser.add_argument(
        "--approve-node",
        default=None,
        metavar="NODE-ID",
        help="approval of a bundle node — a human act (§I12): put a node "
        "of the active DAG up for approval as a candidate PR, and after "
        "a human merges that PR record the signature with a finalizing "
        "PR. ONLY a node-id of the active DAG is accepted (not a path): "
        "an approve is an act about a position in the graph, not about a "
        "file on disk. A repeat over an honestly approved node is a "
        "traceless no-op; an approved node with diverged pins is a refusal",
    )
    parser.add_argument(
        "--repropose",
        default=None,
        metavar="REQUEST-KEY",
        help="reissue the approval request of a node (approve-W-K-A) as a new "
        "request with the current pin: the regular way out after policy_changed, "
        "ambiguous_event_order and an unrecoverable 'fact not established'; the "
        "former record is not rewritten",
    )
    parser.add_argument(
        "--supersede",
        action="store_true",
        help="reissue the tasks spec after a correction of the upstream: a "
        "new branch spec/<ws-id>-tasks-v<N>, a new PR, a separate revision "
        "in the ledger; unchanged upstream content "
        "(content_anchor) is a successful no-op without changes",
    )
    parser.add_argument(
        "--abandon-revision",
        type=int,
        default=None,
        help="move an unfinished reissue revision to the terminal "
        "abandoned (requires --reason)",
    )
    parser.add_argument(
        "--reason",
        default=None,
        help="the reason of the decision for --abandon-revision or "
        "--replace-revision; ONE flag for both transitions, because "
        "they are mutually exclusive (the guard below) — there is no "
        "ambiguity, and in the ledger the reason goes into the field of "
        "its own transition (reason / replacement_reason)",
    )
    parser.add_argument(
        "--replace-revision",
        type=int,
        default=None,
        help="an explicit replace transition (only with --supersede): "
        "revoke the unmerged proposal of the named revision — the new "
        "revision carries replaces_revision/replaces_pr, the PR of the "
        "revoked one is closed by the mechanics, its branch is deleted; "
        "requires --reason. N = 1 — only a rejected first "
        "delivery (the PR is closed without a merge): the new revision "
        "is delivered from the state 'no successful delivery' "
        "(supersedes: null, version: 1)",
    )
    parser.add_argument(
        "--owner-confirm",
        action="store_true",
        help="only with --replace-revision 1: the owner confirms that "
        "the first delivery was rejected by them, when this cannot be "
        "established from forge facts (closed by the agent account or a "
        "branch deletion); the calling account is written to "
        "replacement_confirmed_by",
    )
    args = parser.parse_args(argv)
    if args.conform_approve:
        parser.error(
            "--conform-approve is removed (devtools#386): the frontmatter of "
            "the tasks spec is now written by `spec approve tasks --profile "
            "…` itself, the bridge does not normalise it. The stamp is "
            "delivered with `--deliver-approve`"
        )
    others = {
        "--supersede": args.supersede,
        "--deliver-approve": args.deliver_approve,
        "--abandon-revision": args.abandon_revision is not None,
        "--replace-revision": args.replace_revision is not None,
    }
    if args.approve_node is not None and any(others.values()):
        # Действие в прогоне ОДНО, и гвард тот же, что уже разводит между
        # собой остальные флаги, — по той же причине: молчаливая победа
        # одного решала бы за оператора, что он имел в виду. Одобрение
        # узла к тому же ничего не доставляет, и съесть его доставкой
        # значило бы выполнить не ту работу молча.
        parser.error(
            "--approve-node is a separate action: run it as a "
            "separate run, not together with "
            + ", ".join(name for name, used in others.items() if used)
        )
    if args.repropose is not None and (
        args.approve_node is not None or any(others.values())
    ):
        # Та же мотивировка, что у --approve-node: действие в прогоне одно.
        used = ["--approve-node"] if args.approve_node is not None else []
        used += [name for name, flag in others.items() if flag]
        parser.error(
            "--repropose is a separate action: run it as a separate "
            "run, not together with " + ", ".join(used)
        )
    if args.abandon_revision is not None and args.supersede:
        # Спека этого сочетания не описывает, а прогон делает ОДНО
        # действие: молчаливая победа второго флага решала бы за
        # оператора, что он имел в виду (minor ревью Task 8).
        parser.error(
            "--supersede and --abandon-revision are different actions: "
            "abandon the revision first, then run the reissue"
        )
    if args.deliver_approve and (args.supersede or args.abandon_revision is not None):
        # Та же мотивировка, доведённая до конца (minor C-6): диспетчер
        # ниже проверяет --abandon-revision, затем --supersede, затем
        # --deliver-approve, и первый сработавший молча съедал остальные.
        parser.error(
            "--deliver-approve is a third separate action: run it as a "
            "separate run, not together with --supersede/"
            "--abandon-revision"
        )
    if args.replace_revision is not None and args.abandon_revision is not None:
        # Та же мотивировка, что у пар выше: абандон и замена — разные
        # переходы над разными ревизиями, и молчаливая победа одного
        # решала бы за оператора, что он имел в виду. Гвард стоит ВЫШЕ
        # проверок `--reason`: без него сообщение об одном флаге
        # заслоняло бы то, что оператор попросил ДВА разных перехода —
        # и заодно он тот самый, который делает общий `--reason`
        # однозначным (переходы не сосуществуют, толковать нечего).
        parser.error(
            "--replace-revision and --abandon-revision are different "
            "transitions: run them as separate runs"
        )
    if args.abandon_revision is not None and not args.reason:
        parser.error("--abandon-revision requires --reason")
    if args.replace_revision is not None and not args.supersede:
        # Замена — часть переиздания (порядок владельца: закрыть
        # предложение и доставить новое одним переходом), сама по себе
        # она ничего не доставляет. Без --supersede прогон выполнил бы
        # ОБЫЧНУЮ доставку и молча — не то, что просил оператор.
        parser.error(
            "--replace-revision makes sense only with --supersede: a "
            "replacement takes down the old proposal and delivers the new "
            "one in a single transition"
        )
    if args.owner_confirm and args.replace_revision != 1:
        # Гейт «закрыл человек» стоит только у замены первой доставки
        # (спека 2026-09-28 §8); в остальных переходах флаг ничего бы не
        # подтверждал, и молча съесть его — выполнить не то, что просили.
        parser.error(
            "--owner-confirm makes sense only with --replace-revision 1: it "
            "confirms that the owner rejected the first delivery"
        )
    if args.replace_revision == 1 and not (args.reason or "").strip():
        # Отдельный текст правила N = 1: причина — единственный след того,
        # почему первая доставка отклонена (журнал `replacement_reason`).
        parser.error(
            "--replace-revision 1 requires a non-empty --reason: the reason "
            "for rejecting the first delivery goes into the revision "
            "journal (replacement_reason)"
        )
    if args.replace_revision is not None and not args.reason:
        # Причина обязательна (требование владельца): она уходит в
        # леджер полем `replacement_reason` и в комментарий закрываемого
        # PR — единственное место, где потом читается, почему
        # предложение отозвали.
        parser.error("--replace-revision requires --reason")
    if args.reason and (
        args.abandon_revision is None and args.replace_revision is None
    ):
        # Причина без перехода никуда не записывается. Молча съесть её
        # значило бы выполнить ОБЫЧНУЮ доставку под видом решения,
        # которое оператор обосновывал (та же мотивировка, что у
        # `--approval-pr` без `--supersede`).
        parser.error(
            "--reason makes sense only with --abandon-revision or "
            "--replace-revision: without a transition there is nowhere to "
            "record the reason"
        )
    state = load(args.run_id)
    try:
        refusal = mode_refusal(state)
    except df_config.ConfigError as exc:
        print(f"task_bridge: DarkFactory config: {exc}")
        return 2
    if refusal is not None:
        print(f"task_bridge: {refusal}")
        return 2
    # Мост работает только над ВМЕРЖЕННЫМ и верифицированным бандлом
    # (приёмка PR #96, major): completed — единственный статус, в котором
    # S8 подтвердил бандл на дефолтной ветке. merged_unverified — мерж без
    # зелёного гейта, задачи из него генерировать нельзя.
    if state.status != "completed":
        print(
            f"task_bridge: run {state.run_id!r} has status "
            f"{state.status!r}, 'completed' is required — finish the "
            "run first (resume/verify)"
        )
        return 1
    ops = RealOps()
    if args.approve_node is not None:
        # Механика целиком в `approve_node`; здесь обвязка и диагностика.
        # Подпись узла берётся из фактов мержа candidate-PR, а не из
        # активного логина и не из аргумента: логин, который команда
        # сообщает о себе сама, не проверяем никем (§I12).
        try:
            outcome = approve_node(
                state,
                ops,
                args.approve_node,
                legacy_bundle=args.legacy_bundle,
            )
        except RuntimeError as exc:
            print(f"task_bridge: {exc}")
            return 1
        print(outcome.message)
        return 0
    if args.repropose is not None:
        from governance import act_node

        try:
            outcome = act_node.repropose(
                state, ops, args.repropose, legacy_bundle=args.legacy_bundle
            )
        except RuntimeError as exc:
            print(f"task_bridge: {exc}")
            return 1
        print(outcome.message)
        return 0
    if args.abandon_revision is not None:
        # Тот же fail-closed-контур, что у --supersede ниже: у оператора
        # бывает опечатка в номере и бывает уже завершённая ревизия (§I4:
        # не мутируется) — оба случая обязаны дать сообщение и ненулевой
        # RC, а не трейсбек (major ревью Task 8).
        try:
            _abandon_revision(state, args.abandon_revision, args.reason)
        except RuntimeError as exc:
            print(f"task_bridge: {exc}")
            return 1
        print(f"revision {args.abandon_revision} is marked abandoned")
        return 0
    if args.supersede:
        try:
            result = deliver_superseded(
                state,
                ops,
                legacy_bundle=args.legacy_bundle,
                replace=(
                    Replacement(
                        args.replace_revision,
                        args.reason,
                        args.owner_confirm,
                    )
                    if args.replace_revision is not None
                    else None
                ),
            )
        except RuntimeError as exc:
            print(f"task_bridge: {exc}")
            return 1
        # Печатаем ТОЛЬКО состоявшуюся доставку. `returned` и `noop` уже
        # сказали о себе точнее (какой PR и почему новой ревизии нет), а
        # строка «переизданная доставлена» поверх них противоречила бы им
        # и читалась бы последней — оператор шёл мержить чужой PR.
        if result.kind == "delivered":
            print(f"the reissued tasks spec is delivered: PR #{result.pr}")
        return 0
    if args.deliver_approve:
        try:
            pr = deliver_approve(state, ops, legacy_bundle=args.legacy_bundle)
        except RuntimeError as exc:
            print(f"task_bridge: {exc}")
            return 1
        print(f"the approve stamp is delivered: PR #{pr} ({state.repo_slug})")
        return 0
    # Доставка — только через deliver_for_run (durable reconciliation,
    # кнопка spec-loop): write-ahead op tasks-deliver + поиск уже
    # созданного PR по ветке; повтор не создаёт PR заново.
    try:
        pr = deliver_for_run(state, ops, legacy_bundle=args.legacy_bundle)
    except RuntimeError as exc:
        print(f"task_bridge: {exc}")
        return 1
    print(f"the draft tasks spec is delivered: PR #{pr} ({state.repo_slug})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
