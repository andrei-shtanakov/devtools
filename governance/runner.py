"""Runner: шаговая машина S0–S7 governance-конвейера (спека §4/§5).

Единственная точка внешних эффектов — переданный `Ops` (T3): этот модуль не
делает ни одного `subprocess`/сетевого вызова сам. Каждый шаг с внешним
эффектом ведётся как `pending → started → completed` со стабильным operation
key в `RunState.ops` (T2); resume (повторный `advance()` над загруженным
состоянием) всегда начинается с reconciliation по фактическому состоянию,
описанной для каждого шага ниже (спека §4, дословно перенесено в код).

S8 (authoritative-фиксация после мержа) продолжает `advance()` сразу после
успешного `merge` в рамках того же вызова (агентский мерж). Когда S7 оставил
PR человеку (`waiting_human_merge`), S8 не запускается сам — явный `resume()`
проверяет факт мержа и выполняет только его. Провал S8 — терминально:
`merged_unverified` навсегда, с remediation-issue по ADR-ECO-006; дальнейшее
продвижение — только через `verify()`, дочерний run с `remediated_by`.
"""

from __future__ import annotations

import argparse
import contextlib
import contextvars
import hashlib
import json
import os
import re
import shlex
import shutil
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from governance import (
    acceptance_guard,
    author_launch,
    authority_root,
    brief_input,
    brief_provenance,
    bundle_dag,
    bundle_inputs,
    charter_guard,
    criteria_graph,
    decomposition_guard,
    design_guard,
    df_config,
    halt_gate,
    review_remarks,
)
from governance import approval_ledger as al
from governance import approve_node as an
from governance import interview as iv
from governance import node_approval as na
from governance import run_lock as rl
from governance.act_request import ACT_REVIEW_V1
from governance.act_time import OPS_FAILURES
from governance.author_launch import AuthorCall, LaunchOutcome
from governance.edge_check import coordinator as edge_coordinator
from governance.edge_check import override as edge_override
from governance.edge_check import publish as edge_publish
from governance.edge_check.rules import EdgeCheckError
from governance.facts import Outcome
from governance.frontmatter import split_frontmatter, update_frontmatter
from governance.merge_gate import PrFacts
from governance.ops import (
    _AUTHOR_DSL,
    Ops,
    RealOps,
    bundle_node_index,
    disp_agent,
)
from governance.policy_sources import (
    PREFLIGHT_PROCEDURE_HINT,
    target_profile_declares,
    verify_wave_profile_dir,
    wave_profile_dir,
)
from governance.pr_checks import NO_CHECKS_TEST
from governance.run_state import (
    ModeMismatchError,
    RunState,
    all_run_ids,
    load,
    new_run,
    op_complete,
    op_start,
    op_status,
    require_mode,
    run_dir,
    save,
    validate_author_backend,
    validate_authoring,
    validate_id_component,
    validate_merge_authority,
)
from governance.run_state import (
    mode_refusal as mode_refusal,
)
from governance.spec_runner_contract import target_selector_policy
from governance.stale_adapter import blob_sha1, blob_sha1_bytes

_ROLLUP_GREEN = {"SUCCESS", "NEUTRAL", "SKIPPED"}

# Operation keys стадии Need (E2, спека §4/§5): S0.5 `_step_interview`.
INTERVIEW_START = "interview-start"
INTERVIEW_BRIEF = "interview-brief"
# Файл findings, который `_interview_after_reply` пишет при 10/11 (§5.1).
# Он описывает стоп ТЕКУЩЕГО захода: чистка стоит на входе в стадию
# (`_step_interview`), поэтому следующий заход по любому маршруту — 20,
# 1/2, отказ публикации после `status` 0, шорткат сразу в brief — застаёт
# файл снятым (devtools#247).
INTERVIEW_FINDINGS = "interview-findings.txt"

#: Пауза на просмотр этапа (#768): волна прошла edge-check, узел выбран для
#: просмотра — раннер стоит до candidate-PR, замечания разбирает `dfl`.
WAITING_OWNER_REVIEW = "waiting_owner_review"
#: Op паузы волны (`wave_key`): `{"status": "completed", "revised": bool}`
#: пишет `dfl`, когда человек сказал «дальше».
REVIEW_PAUSE = "review-pause"

# (op key, kind для ops.author, ожидаемое имя файла в bundle_dir) — S2/S3.
_AUTHOR_STEPS = (
    ("author-charter", "charter", "00-charter.md"),
    ("author-requirements", "requirements", "10-requirements.md"),
    ("author-behaviour", "behaviour-spec", "15-behaviour-spec.md"),
    ("author-design", "design", "20-design.md"),
    ("author-acceptance", "acceptance", "25-acceptance.md"),
    ("author-decomposition", "decomposition", "30-decomposition.md"),
)

# `target_profile_declares`/`PREFLIGHT_PROCEDURE_HINT` — в
# `governance.policy_sources` (фикс-раунд ревью, minor #2): общий источник
# для раннера И `governance.task_bridge`, не приватный кросс-импорт между
# двумя модулями.

# Рёбра S4 prospective-гарда GC-UNPINNED/GC-STALE (`_step_gate`) — MINOR-3
# финального ревью: раньше жили ТРЕМЯ несинхронизированными копиями (этот
# инлайн-кортеж, `task_bridge._BUNDLE_DAG`, `profiles/team-exp.yaml`),
# вынесены в модульную константу здесь; тест согласованности
# (`test_gate_edges_derived_from_bundle_dag`) выводит те же рёбра из
# `task_bridge._BUNDLE_DAG` и ловит расхождение. 4-й элемент — `required`:
# True — все шесть рёбер design/acceptance/decomposition (MAJOR-1 плюс
# Task 6 плана decomposition-node — ребро decomposition→design; Task 6
# плана acceptance-node — оба ребра acceptance и ребро
# decomposition→acceptance) — необъявленное ребро стопит S4 находкой, а не
# тихо пропускается; остальные рёбра остаются необязательными (их
# traces_to не входит в prospective-контракт гарда). Порядок — обход
# `_BUNDLE_DAG`: два ребра acceptance ПОСЛЕ рёбер design (design авторится
# раньше acceptance) и ПЕРЕД decomposition→design; ребро
# decomposition→acceptance — сразу за decomposition→design (тест
# согласованности сравнивает кортежи на равенство, не на множество —
# `test_gate_edges_derived_from_bundle_dag`; узел acceptance довезён в
# `task_bridge._BUNDLE_DAG` Task 7 плана acceptance-node).
_GATE_EDGES: tuple[tuple[str, str, str, bool], ...] = (
    ("10-requirements.md", "charter", "00-charter.md", False),
    ("15-behaviour-spec.md", "requirements", "10-requirements.md", False),
    ("20-design.md", "requirements", "10-requirements.md", True),
    ("20-design.md", "behaviour-spec", "15-behaviour-spec.md", True),
    ("25-acceptance.md", "requirements", "10-requirements.md", True),
    ("25-acceptance.md", "behaviour-spec", "15-behaviour-spec.md", True),
    ("30-decomposition.md", "design", "20-design.md", True),
    ("30-decomposition.md", "acceptance", "25-acceptance.md", True),
)


def _reserve_run_id(run_id: str) -> None:
    """Атомарно резервирует `run_id`, отказывая на занятом (круг 4/7).

    Круг 4: занятый `run_id` молча перезаписывался (codex-ревью PR #88,
    major) — `new_run`+`save` пишут `run.json` через `os.replace`
    (атомарно), но БЕЗ проверки, что там уже есть чужой леджер. Первая
    починка (`exists()`-проверка, отдельно от записи) сама была TOCTOU
    (круг 7, codex-major): между проверкой и `save()` могла проскочить
    гонка двух параллельных `start()`/`verify()` с одним `run_id`.

    Починка: эксклюзивное создание файла (`Path.touch(exist_ok=False)` —
    `O_CREAT|O_EXCL` под капотом, атомарно на уровне ОС) резервирует слот
    за один системный вызов; `save()` дальше по коду штатно перезаписывает
    этот пустой файл тем же атомарным `os.replace`, что и всегда.
    """
    target = run_dir(run_id)
    target.mkdir(parents=True, exist_ok=True)
    try:
        (target / "run.json").touch(exist_ok=False)
    except FileExistsError as exc:
        raise ValueError(
            f"run {run_id!r} already exists — use resume(...), "
            "not start(...)/verify(...) with the same run_id"
        ) from exc


def _load_all_runs() -> dict[str, RunState]:
    """Все читаемые прогоны под `RUNS_ROOT`, id -> `RunState`.

    Общий обход для WS-lock (`_blocking_merged_unverified`) и
    verify-дедупа (`_has_green_child`, round 3 codex-ревью): битые/
    нечитаемые `run.json` (не тот формат, отсутствующие поля, невалидный
    JSON) пропускаются молча — сосед с испорченным леджером не должен
    мешать чужому прогону.
    """
    states: dict[str, RunState] = {}
    for run_id in all_run_ids():
        try:
            states[run_id] = load(run_id)
        except (OSError, ValueError, TypeError, KeyError):
            continue
    return states


def _blocking_merged_unverified(ws_id: str) -> str | None:
    """WS-lock (спека §5, финальное ревью круг 5): найти блокирующий run_id.

    Пока по ``ws_id`` висит ``merged_unverified`` без зелёного (``completed``)
    потомка (``remediated_by`` == его run_id), новый авторинг-прогон по этому
    же ``ws_id`` не стартует — fail-closed: непроверенное не читается как
    проверенное. Возвращает run_id блокирующего прогона либо ``None``.
    """
    states = _load_all_runs()
    verified_roots = {
        s.remediated_by
        for s in states.values()
        if s.remediated_by and s.status == "completed"
    }
    for run_id, s in states.items():
        if s.ws_id != ws_id or s.status != "merged_unverified":
            continue
        if _belongs_to_cycle(s, states) is not None:
            # Доказанный потомок держателем не является: новый мерж в base
            # он не вносил — проверял тот же самый, что и корень. Иначе
            # провальная попытка держала бы ws_id НАВСЕГДА: освободить её
            # мог бы только потомок ПОТОМКА, а следующий `verify()`
            # заводится от корня (D4a, замер 2026-09-24).
            continue
        if run_id not in verified_roots:
            return run_id
    return None


def _belongs_to_cycle(state: RunState, states: dict[str, RunState]) -> str | None:
    """Корень цикла верификации, которому принадлежит `state`, или `None`.

    Предикат ПОЛНЫЙ и fail-closed (§5a). Он не совпадает с допуском §2a:
    тот про право доиграть S8 и корня цикла не требует, этот — про право
    НЕ считаться самостоятельным держателем лока, и здесь родитель обязан
    быть именно корнем. Общее у них одно — `source == remediated_by`.

    Недоказанная принадлежность (нечитаемый родитель, родитель не в
    `merged_unverified`, родитель сам чей-то потомок, отсутствующий или
    чужой `source`) возвращает `None`: запись считается САМОСТОЯТЕЛЬНЫМ
    держателем, и лок держится. Заполненного поля `remediated_by` мало —
    иначе лок снимался бы одним фактом его наличия.
    """
    parent_id = state.remediated_by
    if not parent_id:
        return None
    parent = states.get(parent_id)
    if parent is None or parent.status != "merged_unverified":
        return None
    if parent.remediated_by:
        return None
    record = state.ops.get("merge") or {}
    if record.get("status") != "completed":
        return None
    if record.get("source") != parent_id:
        return None
    return parent_id


def _has_green_child(parent_run_id: str) -> bool:
    """`True`, если у `parent_run_id` уже есть завершённый (`completed`)
    verify-потомок (`remediated_by == parent_run_id`) — «уже верифицирован»
    (round 3, codex-ревью, продолжение I-7): tmux-дедуп в консоли защищает
    только пока сессия жива (round 2 её ещё и самозакрыл), но `verify()`
    сам по себе не проверял, есть ли у родителя уже подтверждающий потомок
    — второй `verify()`-вызов (например руками, мимо консоли) на уже
    зелёном потомке создавал бы ЕЩЁ ОДИН, хотя родитель уже подтверждён.
    Провальный потомок (`merged_unverified`) НЕ считается — повтор
    verify после провала разрешён и остаётся штатным путём."""
    return any(
        s.remediated_by == parent_run_id and s.status == "completed"
        for s in _load_all_runs().values()
    )


# Дольше типичного времени между _reserve_run_id и save(child) (доли
# секунды в норме) на порядки — но короче того, за что реальный S8-прогон
# (checkout/gate-check/create_issue) успевает продвинуться дальше "running"
# в первый же заход (round 7): грейс-период для "это свежий конкурент,
# ещё пишет свой RunState", не гарантия реального времени S8.
_ACTIVE_VERIFY_GRACE_SECONDS = 120


def _active_verify_child(parent_run_id: str) -> str | None:
    """`run_id` активного (нетерминального) verify-потомка `parent_run_id`,
    если такой есть, — иначе `None` (round 7, codex-major).

    Round 6 починил зависание счётчика `attempt` на оборванной резервации,
    но тем самым ПЕРЕОТКРЫЛ гонку round 5: второй конкурентный `verify()`
    теперь видит каталог `<parent>-v1` (пусть даже пустой) и спокойно
    резервирует `v2` — коллизии на `_reserve_run_id` больше нет, поэтому
    round-5 сериализация через ValueError на занятом id не срабатывает.
    Сериализация должна опираться на СОСТОЯНИЕ потомков, а не на коллизию
    id: пока у родителя есть потомок, который ещё не дошёл до терминального
    статуса, новый `verify()` не должен стартовать параллельный S8 в том
    же `target_dir`.

    Обходит каталоги по паттерну `^<parent>-v\\d+$` (`all_run_ids()`, как
    `_next_verify_run_id`):

    - валидный `run.json` со `status` НЕ в `{"completed",
      "merged_unverified"}` (например `"running"` — S8 ещё идёт) —
      активный потомок, возвращаем его `run_id`;
    - нечитаемый/пустой `run.json` — либо труп round 6 (процесс умер между
      `_reserve_run_id` и `save()`), либо конкурент, который только что
      зарезервировал слот и ЕЩЁ пишет свой `RunState` (та самая гонка).
      Различаем по `mtime` файла: моложе `_ACTIVE_VERIFY_GRACE_SECONDS` —
      трактуем как «только что зарезервировано конкурентом», активный;
      старше — труп, игнорируем (нумерация `_next_verify_run_id` его
      перешагнёт).

    Терминальные потомки (`completed`/`merged_unverified`) не блокируют —
    зелёный уже отловлен `_has_green_child` отдельной проверкой с другим
    сообщением, провальный разрешает повторный verify.
    """
    pattern = re.compile(rf"^{re.escape(parent_run_id)}-v(\d+)$")
    now = time.time()
    for candidate_id in all_run_ids():
        if not pattern.match(candidate_id):
            continue
        try:
            state = load(candidate_id)
        except (OSError, ValueError, TypeError, KeyError):
            try:
                mtime = (run_dir(candidate_id) / "run.json").stat().st_mtime
            except OSError:
                continue
            if now - mtime < _ACTIVE_VERIFY_GRACE_SECONDS:
                return candidate_id
            continue
        if state.status not in ("completed", "merged_unverified"):
            return candidate_id
    return None


def start(
    subject: str,
    repo: str,
    repo_slug: str,
    ws_id: str,
    target_dir: str,
    bundle_dir: str,
    profile: str,
    run_id: str,
    ops: Ops,
    merge_authority: str | None = None,
    author_backend: str = "codex",
    brief_source: brief_input.BriefSource | None = None,
    interview_spec: iv.InterviewSpec | None = None,
    engineer_intake: iv.EngineerIntake | None = None,
    allow_legacy_dt: bool = False,
    authoring: str = "waves",
    code: str | None = None,
    plan_item: str | None = None,
    *,
    lock: rl.RunLock,
    review_pause: tuple[str, ...] = (),
) -> RunState:
    """S0: новый прогон, затем сразу `advance()` до стопа/завершения.

    `lock` — блокировка ЭТОГО `run_id`, взятая точкой входа (§11.4.5).

    `merge_authority`/`author_backend` валидируются ПЕРВЫМИ, ДО
    резервирования `run_id` (B2 follow-up приёмки B1, minor из #88 —
    `author_backend` внесла заново Task 2, финальное ревью I-3): чистая
    проверка входа без побочных эффектов, как и WS-lock ниже — невалидное
    значение раньше навсегда резервировало `run_id` пустым `run.json`,
    потому что `new_run()` (единственное место валидации до этой правки)
    вызывался ПОСЛЕ `_reserve_run_id`. Через CLI `author_backend`
    недостижимо (`choices=["codex", "disp"]`), но `start()` — публичный
    API, и симметрия проверок здесь — инвариант.

    `interview_spec`/`brief_source` взаимоисключающи (E2, спека §5) — стадия
    Need стартует либо с готовым brief'ом, либо с discovery-интервью, но не
    с обоими сразу; проверяется той же группой, что и координаты выше — до
    любого побочного эффекта.

    WS-lock проверяется ДО резервирования `run_id` (круг 7): у неё тоже нет
    побочных эффектов, а `_reserve_run_id` создаёт файл — так отказ по
    WS-lock не оставляет пустой `run.json`-заглушку под несостоявшимся
    `run_id`.
    """
    rl.require(lock, run_id)
    cfg = df_config.load()
    _print_test_banner(cfg)
    validate_merge_authority(merge_authority)
    validate_author_backend(author_backend)
    validate_review_pause(review_pause)
    _check_author_config(target_dir, bundle_dir, author_backend)
    validate_authoring(authoring)
    if authoring != "waves":
        # Ревью #389 (major): умолчание `new_run` — `legacy`, и оно
        # НАМЕРЕННО такое (D2: описывает прошлое, а не будущее). Но
        # `start()` заводит НОВЫЙ прогон, и прежнего пути для него больше
        # нет: с `legacy` он получал бы `wave=0`, ветку `…-w0` и пустую
        # выборку узлов уровня −1 — конвейер отработал бы вхолостую и
        # молча, а resume созданного леджера отказал бы как legacy.
        # Отказ здесь, в группе проверок входа, — ДО `_reserve_run_id` и
        # любого касания целевого репо.
        raise ValueError(
            f"authoring={authoring!r}: the former authoring path was removed "
            f"from execution (owner decision {_LEGACY_REMOVED_ON}, S13 of the "
            "sequential-node-approval spec) — a new run is started only in "
            "wave mode (authoring='waves'). The default of the field in the "
            "ledger stays "
            "'legacy': it describes the past of historical runs, "
            "which are read as before."
        )
    if interview_spec is not None and brief_source is not None:
        raise ValueError("--need and --brief are mutually exclusive")
    blocker = _blocking_merged_unverified(ws_id)
    if blocker is not None:
        raise ValueError(
            f"WS-id {ws_id!r} is blocked by merged_unverified run "
            f"{blocker!r} without a green descendant — create a verification "
            "run (verify(...)) before starting a new authoring run"
        )
    # Последний отказ до резервирования: локальные проверки дешевле похода
    # в GitHub и отвечают раньше (D2).
    _refuse_if_halted(repo_slug)
    _reserve_run_id(run_id)
    brief_descriptor = None
    if brief_source is not None:
        # Durable local intake copy: run.json remains portable, while a crash
        # before the target materialization step cannot make resume depend on
        # the caller machine's original path still existing.
        intake_root = run_dir(run_id) / "brief-input"
        brief_input.materialize(brief_source, intake_root, ".")
        staged = brief_input.inspect_materialized(intake_root, ".")
        brief_descriptor = staged.as_state()
        if brief_descriptor != brief_source.as_state():
            raise brief_input.BriefInputError(
                "discovery source descriptor changed during durable intake"
            )
    state = new_run(
        subject=subject,
        repo=repo,
        repo_slug=repo_slug,
        ws_id=ws_id,
        target_dir=target_dir,
        bundle_dir=bundle_dir,
        profile=profile,
        run_id=run_id,
        merge_authority=merge_authority,
        author_backend=author_backend,
        brief=brief_descriptor,
        interview=interview_spec.as_state() if interview_spec else None,
        allow_legacy_dt=allow_legacy_dt,
        authoring=authoring,
        code=code,
        plan_item=plan_item,
        mode=cfg.mode,
        review_pause=review_pause,
        manual_checks=True,
    )
    if engineer_intake is not None:
        _write_engineer_upstream(state, engineer_intake)
    save(state)
    return advance(state, ops, lock=lock)


def _print_test_banner(cfg: df_config.DfConfig) -> None:
    """Баннер режима test в stderr; в strict ничего не печатает."""
    banner = df_config.test_banner(cfg)
    if banner is not None:
        print(banner, file=sys.stderr)


def _write_engineer_upstream(state: RunState, intake: iv.EngineerIntake) -> None:
    """§11.4.4: durable `upstream.md` — из буфера preflight, атомарно, до `start`.

    `upstream_blob` уже стоит в координатах интервью (из того же буфера);
    `approval` — отчёт; `approval_pr` — адрес, по которому акт перечитывается
    из форджа при каждой перепроверке (§11.1.2).
    """
    if state.interview is None or state.interview.get("frame") != "engineer":
        raise ValueError("engineer_intake without engineer interview coordinates")
    if blob_sha1_bytes(intake.buffer) != state.interview.get("upstream_blob"):
        raise ValueError("upstream_blob of the coordinates ≠ the preflight buffer")
    target = run_dir(state.run_id) / iv.UPSTREAM_REL
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(".upstream.tmp")
    tmp.write_bytes(intake.buffer)
    os.replace(tmp, target)
    state.interview["approval"] = dict(intake.approval)
    state.interview["approval_pr"] = intake.approval_pr
    state.interview["upstream_source"] = intake.source_path


def _check_author_config(target_dir: str, bundle_dir: str, author_backend: str) -> None:
    """Общие входы (`start`, `resume`, `reopen`, `advance`) — только
    корректность конфигурации авторинга (дизайн песочницы §19 п.1).

    Готовность машины к авторингу (ОС, `sandbox-exec`, допуск, «харнесс =
    claude») здесь НЕ требуется: конвейер без запуска агента работает при
    любой допустимой конфигурации; полный допуск — на границе запуска.
    """
    reason = author_launch.check_config(target_dir, bundle_dir, author_backend)
    if reason is not None:
        raise ValueError(f"authoring configuration: {reason}")


def advance(state: RunState, ops: Ops, *, lock: rl.RunLock) -> RunState:
    """Выполняет шаги S1..S8 до стопа (не-``running`` статус) либо конца.

    Каждая шаг-функция сама решает, продолжать ли (``True``) или прервать
    этот вызов ``advance()`` (``False``) — не только по смене статуса
    (`stopped_*`/`waiting_human_merge`), но и когда шаг намеренно откладывает
    продолжение на следующий вызов (S6, exit=4 — «повторить весь S6»).

    ``merged_unverified`` — терминально и навсегда (спека §5): повторный
    ``advance()`` над таким состоянием отвергается явно, продвижение — только
    через дочерний run (`verify`).

    Op ``merge`` уже ``completed`` — весь пред-мержевой конвейер (review,
    verdict, ...) переигрывать нельзя: это платный повтор на PR, который
    уже смержен (ревью #253). Единственная оставшаяся работа — S8, и
    только она выполняется; `_step_s8` идемпотентен и на уже терминальном
    ``state.status`` (комментарий у самой функции). Без этой проверки
    нетерминальный отказ `_step_s8` (например, `checkout_and_pull` не
    удался) оставлял бы `state.status == "running"` с незавершёнными
    пред-мержевыми op'ами (`review`, `author-*`) — следующий resume падал
    бы в общий шаговый цикл и переигрывал их вхолостую на смерженном PR.
    """
    rl.require(lock, state.run_id)
    require_mode(state)
    if state.status == "merged_unverified":
        raise ValueError(
            f"run {state.run_id!r} is merged_unverified forever; create a "
            "verification run with verify(...)"
        )
    if op_status(state, "merge") == "completed":
        _step_s8(state, ops)
        return state
    _check_author_config(state.target_dir, state.bundle_dir, state.author_backend)
    token = _LOCK_FD.set(lock.fd)
    lock_token = _RUN_LOCK.set(lock)
    try:
        for step in _STEPS:
            if state.status != "running":
                break
            if not step(state, ops):
                break
    finally:
        _RUN_LOCK.reset(lock_token)
        _LOCK_FD.reset(token)
    return state


#: Дескриптор блокировки текущего `advance` (§11.4.5): шаги, вызывающие
#: соседа, передают его в `pass_fds`, не меняя сигнатур шагов.
_LOCK_FD: contextvars.ContextVar[int | None] = contextvars.ContextVar(
    "_LOCK_FD", default=None
)
#: Лок текущего `advance`: шаг candidate в `test` продолжает finalize волны
#: в том же вызове и под тем же локом (план 3c-2), не меняя сигнатур шагов.
_RUN_LOCK: contextvars.ContextVar[rl.RunLock | None] = contextvars.ContextVar(
    "_RUN_LOCK", default=None
)

#: Режим dfl: вопрос интервью показывает сам dfl, поэтому раннер не печатает
#: операторские подсказки (`discovery answer …`, шаблон `--supersede`, `make …`).
_QUIET_HINTS: contextvars.ContextVar[bool] = contextvars.ContextVar(
    "_QUIET_HINTS", default=False
)


@contextlib.contextmanager
def quiet_interview_hints() -> Iterator[None]:
    """Внутри раннер не печатает подсказки ответа на вопрос интервью."""
    token = _QUIET_HINTS.set(True)
    try:
        yield
    finally:
        _QUIET_HINTS.reset(token)


def interview_hints_quiet() -> bool:
    """Включён ли режим `quiet_interview_hints` (путь `dfl`)."""
    return _QUIET_HINTS.get()


#: Именованный пропуск акта человека: в `test` candidate мержит раннер.
ACT_SKIP_TEST = "акт человека не требуется (test)"


# --- Волновой режим (спека sequential-node-approval, S9/S10/S13) ----------


def _is_legacy_ledger(state: RunState) -> bool:
    """Леджер прежнего пути — ИСТОРИЧЕСКИЙ факт о прогоне, не режим.

    Предикат режима (`_waves`) исчез вместе с прежним исполнением: режим
    один, и развилок по нему в конвейере больше нет. Осталось другое —
    отличить прогон, который БЫЛ прежним, чтобы отказать ему адресно.
    Сюда смотрят только гварды отказа (`--reopen`, `resume`), ни один шаг
    конвейера. Умолчание поля (`legacy`) при этом не трогается: оно
    описывает прошлое, и переписать его значило бы переинтерпретировать
    14 исторических прогонов (D2).
    """
    return state.authoring != "waves"


def wave_key(state: RunState, base: str) -> str:
    """Ключ op'а — всегда per-wave (`<base>-<w>`, S10)."""
    return f"{base}-{state.wave}"


def _wave_level(state: RunState) -> int:
    """Уровень DAG текущей волны: волны 1-based, уровни 0-based (S1)."""
    return state.wave - 1


def _wave_branch(state: RunState) -> str:
    """Ветка волны (S9): `spec/<ws>-behaviour-w<k>`; после переоткрытия —
    `…-w<k>-r<n>` (S11): прежняя ветка уже пушилась, пересоздание под тем
    же именем дало бы non-fast-forward."""
    count = (state.ops.get(f"reopen-{state.wave}") or {}).get("count", 0)
    suffix = f"-r{count}" if count else ""
    return f"spec/{state.ws_id}-behaviour-w{state.wave}{suffix}"


def _wave_mode(state: RunState) -> str:
    """Режим волны: `author` (узлы уровня авторятся на ветке волны) либо
    `reapprove` (§3.4: узлы уровня `stale` в base после переоткрытия выше —
    edge-check + candidate над байтами base, без авторинга и push)."""
    return str((state.ops.get(wave_key(state, "branch")) or {}).get("mode", "author"))


def _decide_wave_mode(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
) -> tuple[str, str | None]:
    """(`author`|`reapprove`, отказ): узлы уровня отсутствуют в base —
    авторинг; все `stale` — переодобрение; переоткрытый узел этой волны —
    авторинг; иное (`approved`/`approval_pending`/смесь) — отказ."""
    level = _wave_level(state)
    levels = bundle_dag.levels(dag)
    base = state.base_ref or "master"
    reopened = (state.ops.get(f"reopen-{state.wave}") or {}).get("node")
    statuses: dict[str, str | None] = {}
    for fname, _ in dag:
        node = bundle_dag.node_id(fname)
        if levels[node] != level:
            continue
        text = ops.show_file(state.target_dir, base, f"{state.bundle_dir}/{fname}")
        statuses[node] = (
            str(split_frontmatter(text)[0].get("status")) if text is not None else None
        )
    if reopened in statuses:
        return "author", None
    if all(v is None for v in statuses.values()):
        return "author", None
    if all(v == "stale" for v in statuses.values()):
        return "reapprove", None
    return "author", (
        f"the nodes of level {level} in base already have statuses "
        f"{ {k: v for k, v in statuses.items()} } — nothing to author or "
        "re-approve; to rewrite a node use `--reopen <node>`"
    )


def _wave_dag() -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Активный DAG волнового раннера — полный (легаси-состава у него нет)."""
    return bundle_dag.dag_for(None)


def _author_steps_for(state: RunState) -> tuple[tuple[str, str, str], ...]:
    """Шаги авторинга этого захода — только узлы уровня волны."""
    levels = bundle_dag.levels(_wave_dag())
    level = _wave_level(state)
    return tuple(step for step in _AUTHOR_STEPS if levels[step[1]] == level)


def _upstream_ready(
    state: RunState,
    ops: Ops,
    dag: tuple[tuple[str, tuple[str, ...]], ...],
    level: int,
) -> str | None:
    """Инвариант 1 (§3.3): все узлы уровней < `level` `approved` в base —
    в том числе не `stale` (переодобрение идёт по уровням снизу вверх,
    §3.4); → текст отказа с именами узлов либо None. Уровни ≥ `level` не
    смотрятся: `stale` выше — ожидаемый след каскада. Читается BASE, не
    рабочее дерево: окончательные байты upstream появляются только после
    finalize."""
    levels = bundle_dag.levels(dag)
    base = state.base_ref or "master"
    problems: list[str] = []
    for fname, _ in dag:
        node = bundle_dag.node_id(fname)
        if levels[node] >= level:
            continue
        text = ops.show_file(state.target_dir, base, f"{state.bundle_dir}/{fname}")
        status = split_frontmatter(text)[0].get("status") if text is not None else None
        if text is None:
            problems.append(f"{node}: not in base")
        elif status != "approved":
            problems.append(f"{node}: status {status!r} in base, approved is needed")
    return "; ".join(problems) or None


def wave_candidate_pr(state: RunState) -> int | None:
    """Candidate-PR текущей волны по записи `candidate-<w>` (S10)."""
    record = state.ops.get(wave_key(state, "candidate")) or {}
    request = record.get("request")
    op = state.ops.get(request) if request else None
    pr = (op or {}).get("candidate_pr")
    return pr if isinstance(pr, int) else None


def wave_finalize_pr(state: RunState) -> int | None:
    """Finalize-PR текущей волны, если заявка его уже завела."""
    record = state.ops.get(wave_key(state, "candidate")) or {}
    request = record.get("request")
    op = state.ops.get(request) if request else None
    pr = (op or {}).get("finalize_pr")
    return pr if isinstance(pr, int) else None


def _drop_wave_branches(state: RunState, ops: Ops) -> None:
    """Снимает с origin авторинговые ветки волн завершённого прогона.

    `spec/<ws>-behaviour-w<k>` PR не имеют ПО ПОСТРОЕНИЮ: их пушит раннер,
    чтобы `source_sha` был доступен другому клону (S9), а содержимое узлов
    приносит в base candidate каждой волны. Значит ни автоудаление форджи
    (оно привязано к мержу PR), ни ритуал «после мержа удали ветку» их не
    касаются — после каждого прогона на origin оставалось по пять веток
    (наблюдение 2026-09-23: десять за два прогона).

    Best-effort: неудача удаления прогон не валит — он уже `completed`, и
    ветка без PR ничего не держит. Но молчать о ней тоже нельзя, иначе
    чистка станет верой.
    """
    if state.wave == 0:
        # Прогон, у которого волн не было вовсе (исторический леджер
        # прежнего пути; `verify()` строит потомка тем же умолчанием).
        # Это предикат ДАННЫХ, а не режима: снимать нечего, и обращаться
        # к фордже за несуществующими ветками незачем.
        return
    saved_wave = state.wave
    branches: list[str] = []
    for wave in range(1, bundle_dag.wave_count(bundle_dag.BUNDLE_DAG) + 1):
        # Имя ветки волны знает `_wave_branch` — спрашиваем ЕГО, а не
        # собираем имя второй раз: переоткрытая волна живёт на `…-w<k>-r<n>`
        # (S11), и собственная сборка имени её теряла (ревью #379).
        # Прежняя ветка волны тоже пушилась и тоже подлежит снятию, поэтому
        # к суффиксной добавляется базовая.
        state.wave = wave
        branches.append(_wave_branch(state))
        base = f"spec/{state.ws_id}-behaviour-w{wave}"
        if base not in branches:
            branches.append(base)
    state.wave = saved_wave
    for branch in branches:
        try:
            # Примитив отказ возвращает ЗНАЧЕНИЕМ, а не исключением, и
            # False у него значит и «нет прав», и «ветки уже нет» — внутри
            # различить нечем (`ops.delete_remote_branch`). Поэтому говорим
            # «не подтверждено», а не «не удалена»: второе было бы
            # утверждением, которого у нас нет.
            if not ops.delete_remote_branch(state.repo_slug, branch):
                print(
                    f"_drop_wave_branches: removal of {branch} is not confirmed "
                    "(no permission or the branch is already gone) — the run is "
                    "finished, a branch without a PR holds nothing"
                )
        except Exception as exc:  # noqa: BLE001 — best-effort, но вслух
            print(f"_drop_wave_branches: {branch} not deleted: {exc}")


def reset_ops_for(state: RunState) -> tuple[str, ...]:
    """Op'ы, которые `resume` снимает для статуса прогона.

    Legacy — прежние кортежи `_STOPPED_RESET_OPS`; волны — диапазон
    ТЕКУЩЕЙ волны `commit-<w>`…`edge-<w>` (без push/ready/review: их в
    волнах нет, публикацию делает шаг candidate), `stopped_stale`/
    `stopped_dirty`/`stopped_preflight` — ничего, только статус.
    """
    if state.status in ("stopped_gate", "stopped_review", "stopped_author"):
        # Пройденная пауза просмотра (#768) снимается вместе с проверкой:
        # правка на этом стопе иначе ушла бы в candidate без показа.
        pause = (wave_key(state, REVIEW_PAUSE),) if _wave_has_pause(state) else ()
        return _wave_edit_ops(state) + pause
    return ()


def _wave_edit_ops(state: RunState) -> tuple[str, ...]:
    """Op'ы волны, которые правка узла делает недействительными."""
    return tuple(wave_key(state, base) for base in ("commit", "gate-candidate", "edge"))


#: Файл находок, который ведёт шаг. Ключ — БАЗА op'а (`wave_key` даёт
#: `<base>-<w>` в волнах и `<base>` в legacy).
_FINDINGS_OF_STEP = {
    "edge": "edge-findings.txt",
    "gate-candidate": "gate-findings.txt",
}


def _drop_findings_of(state: RunState, keys: tuple[str, ...]) -> None:
    """Снимает файлы находок тех шагов, которые `resume` сбрасывает.

    Шаг снимает свой файл на СВОЁМ входе — этого хватает, пока следующий
    круг до него доходит. Не доходит: круг edge-check покраснел, автор
    правил узел, а следующий заход встал раньше — на гейте. Тогда
    `edge-findings.txt` прошлого круга лежит рядом с гейтовым стопом и
    читается как его описание (живой волновой прогон 2026-09-22).
    Снятие здесь закрывает класс целиком: сброшенный op и его находки
    уходят вместе, каким бы ни был следующий стоп.
    """
    for key in keys:
        base = key.rsplit("-", 1)[0] if key.rsplit("-", 1)[-1].isdigit() else key
        name = _FINDINGS_OF_STEP.get(base)
        if name is not None:
            (run_dir(state.run_id) / name).unlink(missing_ok=True)


# stopped_author/stopped_gate/stopped_review: между стопом и resume человек
# правит файлы бандла в worktree (устраняет gate-findings, отрабатывает
# review-находки) — сброс ТОЛЬКО op'а, отвечавшего за сам стоп, оставлял бы
# `commit` completed со СТАРЫМ, докоррекционным деревом, и `push` уносил бы
# уже неактуальный (возможно красный) коммит дальше по конвейеру (круг 9,
# codex-ревью PR #88). Сбрасывается весь диапазон commit→review; `pr` НЕ
# входит — существующий PR переиспользуется (push обновит его ветку,
# `_step_pr`-реконсиляция не создаёт второй, F-5); `commit_paths` на чистом
# дереве не падает (`git diff --cached --quiet`), так что повторный коммит
# без реальных правок — no-op, не ошибка.
_BUNDLE_EDIT_RESET_OPS: tuple[str, ...] = (
    # review-refute — лимит «одна авто-попытка опровержения file-missing на
    # ревью-цикл» (спека §7): новый цикл (правка бандла/resume) получает
    # свежую попытку вместе со свежим review.
    "commit",
    "gate-candidate",
    "push",
    "ready",
    "review",
    "review-refute",
)

# Статус stopped_* -> op'ы, которые reconciliation обязан сбросить в pending
# перед повторным advance() (финальное ревью F-1). stopped_author не входит:
# у него дополнительно нужно найти НЕЗАВЕРШЁННЫЙ author-* узел (см.
# `_reset_stopped_author`).
_STOPPED_RESET_OPS: dict[str, tuple[str, ...]] = {
    "stopped_gate": _BUNDLE_EDIT_RESET_OPS,
    "stopped_review": _BUNDLE_EDIT_RESET_OPS,
    "stopped_merge_refused": ("verdict",),
    # stopped_dirty: `branch` ещё не стартовала (проверка идёт до
    # `_ensure_started`), сбрасывать нечего — только статус обратно в
    # running, чтобы `_step_branch` перепроверил `is_dirty` (круг 5).
    "stopped_dirty": (),
    # stopped_preflight (Task 8): проверка тоже до `_ensure_started` узла
    # design — сбрасывать нечего, только статус обратно в `running`, чтобы
    # `_step_authoring` перепроверил `target_profile_declares` по
    # ТЕКУЩЕМУ содержимому target-профиля (человек мог доставить
    # обновлённый профиль PR-ом между стопом и resume). Пустой кортеж —
    # без него `resume()` был бы тихим no-op (инвариант F-1).
    "stopped_preflight": (),
    # stopped_stale (волны, §3.4): в base есть stale ниже верхнего approved
    # уровня — сбрасывать нечего, статус обратно в running, чтобы
    # `_step_authoring` перечитал base после переодобрения уровней.
    "stopped_stale": (),
}


def _reset_stopped_author(state: RunState) -> None:
    """stopped_author: незавершённые ``author-*`` + диапазон commit→review
    (круг 9) — та же логика, что `_BUNDLE_EDIT_RESET_OPS`, на случай, если
    контент бандла успел измениться после починки. В волнах диапазон —
    текущей волны (`reset_ops_for`)."""
    for key, _kind, _filename in _AUTHOR_STEPS:
        if op_status(state, key) != "completed":
            state.ops.pop(key, None)
    for key in reset_ops_for(state):
        state.ops.pop(key, None)


_LEGACY_REMOVED_ON = "2026-09-23"


def _verification_admission_refusal(state: RunState) -> str | None:
    """Допуск verification-потомка к повтору S8 (§2a, devtools#384).

    Возвращает причину отказа или `None`, если допущен. Предикатов ДВА, и
    они про разное: **доказанная связь с родителем** — разрешение на
    повторный вход, **`merge=completed`** — основание пропустить конвейер.
    Смешать их нельзя: из 16 реальных леджеров двенадцать исторических
    legacy-прогонов несут завершённый `merge`, и по одному ему они
    получили бы перезапуск S8 — прогон authoritative-гейта СТАРОГО дерева
    против СЕГОДНЯШНЕГО мастера. Различает их `remediated_by`.

    Проверка мода-независима намеренно: у потомка волнового родителя
    `resume` уходит в S8 коротким замыканием `advance`, минуя страж S13, и
    без этой проверки испорченное основание там не увидел бы никто.
    """
    parent_id = state.remediated_by
    if not parent_id:
        return "the run is not a verification descendant"
    try:
        parent = load(parent_id)
    except Exception as exc:  # noqa: BLE001 — леджер родителя мог исчезнуть
        return f"parent {parent_id!r} is not readable: {exc}"
    if parent.status != "merged_unverified":
        return (
            f"parent {parent_id!r} has status {parent.status!r}, not "
            "merged_unverified — nothing to verify"
        )
    record = state.ops.get("merge") or {}
    if record.get("status") != "completed":
        return "the descendant has no completed op merge — the ground is not recorded"
    source = record.get("source")
    if source is None:
        return (
            "op merge of the descendant carries no `source` — the ground is not "
            "presented (this is what a descendant created before devtools#384 "
            "looks like; it cannot be guessed)"
        )
    if source != parent_id:
        return (
            f"op merge of the descendant refers to {source!r}, and remediated_by "
            f"to {parent_id!r}: the link is not proven"
        )
    return None


def _refuse_legacy_resume(state: RunState) -> None:
    """S13: `resume` не исполняет прежний путь авторинга (спека §4, D3).

    Отказ обязан быть БЕСследным — ни записи леджера, ни обращения к git,
    ни evidence, — поэтому зовётся сразу после `load()`, прежде любой
    реконсиляции и сброса op'ов. Соседний `merged_unverified` стоит выше
    намеренно: он тоже бесследен (D3 требует отсутствия эффектов, а не
    первой строки), но диагноз у него точнее и лечение — `verify(...)` —
    работает и сегодня; спрятав его за этим отказом, мы отправляли бы
    оператора единственного живого `merged_unverified`-прогона не туда.

    Чтение истории не задето: `load`, `status`, консоль и WS-lock читают
    такие леджеры как прежде (D2) — удаление пути не меняет прошлого.

    Следствие, которое стоит знать: verification-потомок (`verify()`)
    наследует `authoring="legacy"` от умолчания `new_run`, поэтому его
    resume тоже отказывает. Регрессией это не является — сегодня такой
    resume не делает S8, а заводит потомка в шаговый цикл с S1; штатный
    путь повтора верификации был и остаётся `verify(...)`.
    """
    if state.authoring == "waves":
        return
    raise ValueError(
        f"run {state.run_id!r}: authoring={state.authoring!r} — the former "
        f"authoring path was removed from execution (owner decision "
        f"{_LEGACY_REMOVED_ON}, S13 of the sequential-node-approval spec), "
        "resume does not drive it. The ledger stays readable: status/console/"
        "WS-lock work as before; merged_unverified is cured by verify(...). New "
        "work goes as a wave run (authoring=waves, the default since "
        f"{_LEGACY_REMOVED_ON})."
    )


def _archive_stop_reason(state: RunState) -> None:
    """Выход из стопа (resume, reopen) уносит его причину в архив.

    Не все стопы пишут `stop-reason.txt` (стоп edge-check, preflight,
    грязное дерево — нет), и оставленный файл выдавал бы причину прошлого
    стопа за причину следующего: кнопка test отказала бы в продолжении стопа
    edge-check текстом трипвайра (живой прогон Linux 12.11). Файл не
    удаляется, а переименовывается: у трипвайра это единственная запись о
    том, какие файлы конфиг-поверхности менялись (ревью #731).
    """
    path = run_dir(state.run_id) / "stop-reason.txt"
    if not path.is_file():
        return
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    path.rename(path.with_name(f"stop-reason.{stamp}.txt"))


def resume(run_id: str, ops: Ops, *, lock: rl.RunLock) -> RunState:
    """Явный подхват сохранённого run'а (спека §5).

    ``merged_unverified`` — отказ (навсегда, см. `advance`). Из
    ``waiting_human_merge`` — reconciliation по факту мержа: PR ``MERGED`` →
    фиксирует op ``merge`` (если ещё не зафиксирован) и выполняет только S8;
    PR всё ещё ``OPEN`` — состояние не меняется, run продолжает ждать
    человека.

    ``waiting_interview``/``stopped_interview`` (E2, спека §5.1/§5.2) — без
    записанного ``session_id`` (сирота) discovery не зовётся, run возвращается
    как есть; иначе статус ставится в ``running`` и зовётся `advance()`,
    который в `_step_interview` опрашивает `discovery status` (`_interview_poll`).

    Из любого ``stopped_*`` — reconciliation вместо слепого no-op (финальное
    ревью F-1/M-1): op(ы), на которых прогон встал, сбрасываются в pending, и
    только после этого зовётся `advance()`. Но сперва — реконсиляция «человек
    смержил PR напрямую, минуя раннер» (`_reconcile_pr_merged_out_of_band`,
    живой прогон spec-runner#480/#522, круг 9→10: PR смержен из
    ``stopped_review`` в обход S7, GitHub удалил ветку `--delete-branch`, и
    слепой сброс `commit`→`review` попытался бы `push` несуществующей ветки).
    Реконсиляция применяется к ЛЮБОМУ статусу с уже созданным PR — не только
    к ``waiting_human_merge``/``stopped_merge_refused``, где она была раньше,
    но и к ``stopped_gate``/``stopped_review``, если у run'а уже есть ``pr``
    (S4 в конвейере идёт ДО ``pr`` — на первом заходе его ещё нет, но после
    хотя бы одного успешного прохода S4→S5 PR остаётся и при повторном
    `stopped_gate` на следующем цикле реконсиляция применима). Если PR ``MERGED``
    — фиксирует op ``merge`` и выполняет только
    S8, возврат сразу. Иначе — обычный сброс диапазона:
    ``stopped_gate``/``stopped_review`` — весь диапазон ``commit``→``review``
    (``commit``, ``gate-candidate``, ``push``, ``ready``, ``review``, но не
    ``pr`` — круг 9: человек мог поправить бандл в worktree между стопом и
    resume, и старый `commit`/`push` унесли бы докоррекционное дерево дальше
    по конвейеру); ``stopped_author`` — реконсиляция ПРИМЕНИМА (brief-
    coverage в `_step_authoring`, E1, останавливает run этим статусом на
    каждом заходе, до проверки завершённости узлов — PR к этому моменту
    вполне может уже существовать с прошлого прохода S5), затем
    незавершённые ``author-*`` плюс тот же диапазон;
    ``stopped_merge_refused`` (S7 `refuse`, отдельный от ``stopped_gate``
    статус — M-1) — ``verdict``, хотя фактическая пересверка вердикта
    теперь происходит на каждом заходе в S7 независимо от этого сброса (см.
    `_step_verdict`, F-2); ``stopped_dirty`` (S1 fail-closed dirty-гард,
    круг 5) — сбрасывать нечего (``branch`` не стартовала, PR тем более),
    только статус обратно в ``running``. Любой другой статус — обычный
    `advance()`.
    """
    rl.require(lock, run_id)
    state = load(run_id)
    require_mode(state)
    _print_test_banner(df_config.load())
    if state.status == "brief_ready":
        # Терминальный (§11.2): ни шагов, ни соседа, ни записей.
        return state
    if state.status == "merged_unverified":
        raise ValueError(
            f"run {run_id!r} is merged_unverified forever; create a "
            "verification run with verify(...)"
        )
    from governance import act_node

    # Аудит позднего отзыва завершённых заявок `review/v1` (§8, приёмка №10):
    # решения не меняет, события — в соседней записи `audit-<заявка>`.
    act_node.audit_completed(state, ops)
    if state.remediated_by:
        # Verification-потомок судится СВОИМ предикатом (§2a), а не
        # стражем режима: его путь — только S8, и авторинга в нём нет.
        refusal = _verification_admission_refusal(state)
        if refusal is not None:
            raise ValueError(
                f"run {state.run_id!r}: a repeat of S8 is not admitted — {refusal} "
                f"(S13/devtools#384, owner decision {_LEGACY_REMOVED_ON})"
            )
    else:
        _refuse_legacy_resume(state)
    if state.status.startswith("stopped_"):
        _archive_stop_reason(state)
    if state.status != "completed":
        resumed = _resume_wave(state, ops, lock=lock)
        if resumed is not None:
            return resumed
    if state.status == "waiting_human_merge":
        _reconcile_pr_merged_out_of_band(state, ops, lock=lock)
        return state
    if state.status in ("waiting_interview", "stopped_interview"):
        if (
            state.interview
            and state.interview.get("frame") != "engineer"
            and state.interview.get("session_id") is None
        ):
            # Сирота — координаты стадии Need без сессии: discovery не
            # зовём, оператор присоединяется вручную (спека §5.2).
            print(
                "resume: the Need stage has no recorded session — "
                "attach it: --session <id>, or --new-run "
                "--ws-id <fresh-id>"
            )
            return state
        state.status = "running"
        save(state)
        return advance(state, ops, lock=lock)
    if state.status == "stopped_author":
        # Ревью #253: `stopped_author` НЕ гарантирует отсутствие PR — brief-
        # coverage внутри `_step_authoring` (E1) выполняется на каждом
        # заходе, ДО проверки `op_status(key) == "completed"`, и может
        # остановить run этим статусом уже после того, как PR создан
        # (resume из stopped_review/stopped_gate доходит сюда повторно).
        # `state.pr is None` внутри реконсиляции делает вызов безопасным и
        # для «настоящего» stopped_author без PR.
        if _reconcile_pr_merged_out_of_band(state, ops, lock=lock):
            return state
        _reset_stopped_author(state)
        state.status = "running"
        save(state)
        return advance(state, ops, lock=lock)
    if state.status == WAITING_OWNER_REVIEW:
        _resume_owner_review(state)
        return advance(state, ops, lock=lock)
    if state.status in _STOPPED_RESET_OPS:
        if _reconcile_pr_merged_out_of_band(state, ops, lock=lock):
            return state
        keys = reset_ops_for(state)
        _drop_findings_of(state, keys)
        for key in keys:
            state.ops.pop(key, None)
        state.status = "running"
        save(state)
        return advance(state, ops, lock=lock)
    return advance(state, ops, lock=lock)


def review_pause_passed(state: RunState) -> bool:
    """Пауза просмотра текущей волны пройдена: `dfl` записал `completed`."""
    return op_status(state, wave_key(state, REVIEW_PAUSE)) == "completed"


def _resume_owner_review(state: RunState) -> None:
    """Продолжение после паузы просмотра (#768, RF-3).

    Без правок — `running` как есть: edge-check этих байтов уже прошёл,
    повторная платная проверка не нужна. С правками — сброс диапазона
    `commit`…`edge` волны (как у `stopped_review`) и снятие op паузы:
    переписанный файл коммитится и проверяется заново, после проверки пауза
    показывается снова. Пауза не пройдена — отказ без изменений.
    """
    if not review_pause_passed(state):
        raise ValueError(
            f"run {state.run_id!r}, wave {state.wave}: the review pause is not "
            "passed — dfl run"
        )
    key = wave_key(state, REVIEW_PAUSE)
    if (state.ops.get(key) or {}).get("revised"):
        keys = _wave_edit_ops(state)
        _drop_findings_of(state, keys)
        for reset in (*keys, key):
            state.ops.pop(reset, None)
    state.status = "running"
    save(state)


def _resume_wave(state: RunState, ops: Ops, *, lock: rl.RunLock) -> RunState | None:
    """Resume волнового прогона по СОХРАНЁННОМУ ключу заявки (ревью #343, R3).

    Заявка волны читается из `candidate-<w>` (`request`, write-ahead в
    `_step_candidate`) — не `live_request_over` (исключает терминальные:
    падение между `complete_request` и сохранением следующей волны
    оставило бы resume без заявки) и не «последняя заявка узла» (после
    `--reopen` у узла история попыток). Запись читается ВКЛЮЧАЯ
    терминальные статусы:

    - `completed` → волна завершена, ровно один переход к следующей
      (`_next_wave`), без повторного candidate/review;
    - `abandoned`/`invalidated` → `stopped_stale`-подобный стоп с причиной:
      новый candidate — через `--reopen`;
    - живая без `candidate_pr` / с незавершённым шагом candidate →
      публикация доигрывается тем же шагом (`advance`);
    - живая с открытым candidate → стоим (`waiting_human_merge`); у заявки
      `review/v1` — доставка по акту (`_deliver_review_candidate`, §9.1);
    - candidate вмержен (или факт мержа уже записан) → `_finalize_wave`.

    Реконсиляция «человек смержил, минуя раннер» здесь же — ключуется на
    `candidate_pr` заявки, не на `state.pr` (S10), и применяется к любому
    статусу, у которого заявка волны уже есть. `None` — заявки волны ещё
    нет: вызывающий идёт обычным путём (сброс op'ов, `advance`).
    """
    record = state.ops.get(wave_key(state, "candidate")) or {}
    request = record.get("request")
    if request is None:
        return None
    op = state.ops.get(request)
    if op is None:
        _stop_with_comment(
            state,
            ops,
            "stopped_review",
            f"wave {state.wave}: request {request} is recorded in "
            f"{wave_key(state, 'candidate')}, but it is not in the ledger — "
            "nothing to restore it from",
        )
        return state
    status = op.get("status")
    if status == al.STATUS_COMPLETED:
        return _next_wave(state, ops, lock=lock)
    if status in al.TERMINAL_STATUSES:
        _stop_with_comment(
            state,
            ops,
            "stopped_stale",
            f"wave {state.wave}: request {request} is terminal ({status}: "
            f"{op.get('reason')!r}) — a new candidate is started with "
            "--reopen <node>",
        )
        return state
    pr = op.get("candidate_pr")
    if pr is None or record.get("status") != "completed":
        # Публикация не дошла до конца (PR нет / ревью не опубликовано):
        # доигрывает тот же шаг — он идемпотентен и знает свою заявку.
        state.status = "running"
        save(state)
        return advance(state, ops, lock=lock)
    if not op.get("merged_by"):
        try:
            facts = ops.pr_facts(state.repo_slug, pr)
        except OPS_FAILURES as exc:
            _stop_with_comment(
                state,
                ops,
                "stopped_review",
                f"wave {state.wave}: the facts of candidate-PR #{pr} of request "
                f"{request} were not read ({exc}) — fact not established, run "
                "resume again",
            )
            return state
        if facts.get("state") == "OPEN" and op.get("act") == ACT_REVIEW_V1:
            return _deliver_review_candidate(state, ops, request, pr)
        if facts.get("state") == "OPEN" and state.mode == "test":
            # Повтор мержа после `stopped_merge_refused`; вмержен — finalize.
            if not _auto_merge_candidate(state, ops, request, pr):
                return state
        elif facts.get("state") == "OPEN":
            print(
                f"resume: wave {state.wave} — candidate-PR #{pr} is open, "
                "waiting for the human merge"
            )
            if state.status != "waiting_human_merge":
                state.status = "waiting_human_merge"
                save(state)
            return state
    return _finalize_wave(state, ops, request, lock=lock)


def _deliver_review_candidate(
    state: RunState, ops: Ops, request: str, pr: int
) -> RunState:
    """Открытый candidate `review/v1` на resume (§9.1; интеграционное ревью
    части B, I-2): `approve_node` → `act_node.route` → `_open` — действующий
    approve человека из `human_approvers` по голове и агентская доставка
    (`merge-pr.sh`). Ожидания — `waiting_human_approval` (акта нет) и
    `waiting_delivery` (candidate доставлен, решение по доставке и finalize —
    следующим resume); мержа у человека они не просят. Отказ с сохранённой
    заявкой (`_unresolved`) — `stopped_review`, как у `_finalize_wave`;
    исход вне двух ожиданий (approve есть, обвязка мержа отказала) — тоже
    `stopped_review` с текстом исхода: повтор resume перечитывает всё заново.
    """
    from governance import act_node

    node = state.ops[request]["nodes"][0]
    try:
        outcome = an.approve_node(state, ops, node)
    except RuntimeError as exc:
        _stop_on_refusal(
            state,
            ops,
            request,
            exc,
            f"delivery of candidate-PR #{pr} of request {request}",
        )
        return state
    waiting = next(
        (
            status
            for status in (act_node.WAITING_HUMAN_APPROVAL, act_node.WAITING_DELIVERY)
            if outcome.message.startswith(status)
        ),
        None,
    )
    if outcome.merge_code in _DELIVERY_RETRY_CODES:
        # approve есть, обвязка отказала транзиентно (2 — факт не установлен,
        # 5 — голова/база уехали): «approve есть, PR не смержен» (§11.1, строка 5)
        waiting = act_node.WAITING_DELIVERY
    if waiting is None:
        _stop_with_comment(
            state,
            ops,
            "stopped_review",
            f"wave {state.wave}: candidate-PR #{pr} of request {request} is not "
            f"delivered — {outcome.message}",
        )
        return state
    print(f"resume: wave {state.wave} — {outcome.message}")
    if state.status != waiting:
        state.status = waiting
        save(state)
    return state


#: Коды `merge-pr.sh`, при которых повтор доставки уместен (§11.1, строка 5); 3, 4 и
#: 6 — отказ гварда, форджи или стоп-кран: `stopped_review`.
_DELIVERY_RETRY_CODES = frozenset({2, 5})


def _stop_on_refusal(
    state: RunState, ops: Ops, request: str, exc: RuntimeError, stalled: str
) -> None:
    """Отказ `approve_node` на resume волны: терминализованная заявка —
    `stopped_stale` (новый candidate через `--reopen`), иначе `stopped_review`
    с причиной (заявка жива, повтор resume)."""
    op_now = state.ops.get(request) or {}
    if op_now.get("status") in al.TERMINAL_STATUSES:
        _stop_with_comment(
            state,
            ops,
            "stopped_stale",
            f"wave {state.wave}: request {request} — "
            f"{op_now.get('status')}: {exc}. A new candidate — "
            "with --reopen <node>",
        )
    else:
        _stop_with_comment(
            state,
            ops,
            "stopped_review",
            f"wave {state.wave}: {stalled} did not advance — {exc}",
        )


def _override_verdict(state: RunState, verdict: dict) -> bool:
    """`test`: edge-вердикт `OVERRIDE` — уровень, принятый человеком вопреки
    замечаниям (спека edge-resolution §6 п.1); в `strict` не принимается."""
    return state.mode == "test" and verdict.get("verdict") == edge_publish.OVERRIDE


def _auto_merge_candidate(state: RunState, ops: Ops, request: str, pr: int) -> bool:
    """`test` (план 3c-2): раннер мержит candidate сам; `True` — вмержен.

    Мерж — только при записанном edge-вердикте `PASS` (в `test` и
    `OVERRIDE` — принятие человеком вопреки замечаниям) на голове candidate
    (`edge_verdict` операции candidate == `head_sha` заявки), через
    `human-merge.sh` с пином этой головы. Код ≠ 0 (голова уехала, гвард) —
    `stopped_merge_refused` с кодом и командой повтора; finalize не
    начинается. `act_skip = ACT_SKIP_TEST` пишется в операцию заявки
    write-ahead, до вызова обвязки; успех — та же фраза в выводе.
    """
    head = state.ops[request].get("head_sha")
    verdict = state.ops.get(wave_key(state, "candidate"), {}).get("edge_verdict")
    if (
        not isinstance(verdict, dict)
        or (verdict.get("verdict") != "PASS" and not _override_verdict(state, verdict))
        or not head
        or verdict.get("head") != head
    ):
        _stop_with_comment(
            state,
            ops,
            "stopped_review",
            f"wave {state.wave}: candidate-PR #{pr} of request {request} is not "
            "merged — no recorded edge verdict PASS on head "
            f"{str(head)[:8]} (test mode)",
        )
        return False
    # Write-ahead: отметка пропуска — до мержа; падение после мержа
    # оставляет её в журнале (аудит), отказ мержа её не снимает.
    state.ops[request]["act_skip"] = ACT_SKIP_TEST
    save(state)

    def record_skip(_reason: str) -> None:
        state.ops[request]["checks_skip"] = NO_CHECKS_TEST
        save(state)

    try:
        refusal = an._await_required_checks(
            state,
            ops,
            pr,
            str(head),
            kind="candidate-PR",
            on_no_checks=record_skip,
        )
    except RuntimeError as exc:
        refusal_text = (
            f"the facts of candidate-PR #{pr} are not established: {exc} — "
            "run resume again"
        )
    else:
        refusal_text = refusal.reason if refusal is not None else None
    if refusal_text is not None:
        _stop_with_comment(
            state,
            ops,
            "stopped_merge_refused",
            f"wave {state.wave}: candidate-PR #{pr} of request {request} is not "
            f"merged — {refusal_text}",
        )
        return False
    rc = ops.human_merge(state.repo, pr, str(head), target_dir=state.target_dir)
    if rc != 0:
        _stop_with_comment(
            state,
            ops,
            "stopped_merge_refused",
            f"wave {state.wave}: candidate-PR #{pr} of request {request} is not "
            f"merged — human-merge.sh returned {rc} (--expect-head "
            f"{str(head)[:8]}). resume repeats the merge only of the same "
            f"pinned head ({state.run_id}); if the candidate head has moved "
            "(someone else's push) — a new candidate with --reopen <node> "
            "of the wave, or resolve the PR manually",
        )
        return False
    print(
        f"wave {state.wave}: candidate-PR #{pr} merged by the runner — {ACT_SKIP_TEST}"
    )
    return True


def _finalize_head(state: RunState, ops: Ops, pr: int) -> dict[str, str] | None:
    """Голова finalize-PR для записи аттестации (`test`); `None` — стоп.

    В `test` аттестация — `COMMENTED`-обзор той же учётки, и мерж (Task 2)
    принимает её только на записанной голове. Голова читается ДО
    `ops.review`: сдвиг между чтением и ревью даёт расхождение с текущей
    головой — отказ, а не ложный успех. `strict` — без записи и без вызова
    форджи (`{}`).
    """
    if state.mode != "test":
        return {}
    try:
        head = an.pr_head(state, ops, pr)
    except RuntimeError as exc:
        head, detail = None, f" — {exc}"
    else:
        detail = ""
    if head is not None:
        return {"head": head}
    _stop_with_comment(
        state,
        ops,
        "stopped_review",
        f"wave {state.wave}: the head of finalize-PR #{pr} is not "
        f"established{detail} — attestation not requested, run resume again",
    )
    return None


def _attest_finalize(
    state: RunState, ops: Ops, att_key: str, pr: int, *, prev: dict | None = None
) -> bool:
    """Scope-аттестация finalize-PR (идемпотентно по `att_key`); `False` —
    прогон встал (голова не прочитана либо `review-pr.sh` ≠ 0 — человеку).
    `prev` — прежняя запись при переаттестации (голова, код), сохраняется."""
    if op_status(state, att_key) == "completed":
        return True
    _ensure_started(state, att_key, **({"prev": prev} if prev is not None else {}))
    attested = _finalize_head(state, ops, pr)
    if attested is None:
        return False
    # `target_dir` — только в test-прогоне: strict-вызов без нового kwarg.
    extra = {"target_dir": state.target_dir} if state.mode == "test" else {}
    rc = ops.review(state.repo, pr, **extra)
    op_complete(
        state,
        att_key,
        finalize_pr=pr,
        review_exit=rc,
        **attested,
        **_actor_skip(state),
        **({"prev": prev} if prev is not None else {}),
    )
    if rc != 0:
        _wave_pause(
            state,
            ops,
            pr,
            f"Wave {state.wave}: finalize-PR #{pr} is left to "
            f"a human — review-pr.sh returned {rc} (the attestation is not "
            "published). After the merge — resume.",
        )
        return False
    return True


def _actor_skip(state: RunState) -> dict[str, str]:
    """`test`: пропуск оси Safety на finalize — в журнал и в вывод.

    Решение принимает `an.finalize_merge_policy` (ось Authority в силе:
    `Мерж: человек` пропуска не даёт); здесь оно лишь названо дословно
    (`an.ACTOR_SKIP_TEST`) полем аттестации `actor_skip`.
    `strict` — `{}`, политика не читается.
    """
    if state.mode != "test":
        return {}
    if an.finalize_merge_policy(state.target_dir, mode="test")[1] != (
        an.ACTOR_SKIP_TEST
    ):
        return {}
    print(f"wave {state.wave}: finalize — {an.ACTOR_SKIP_TEST}")
    return {"actor_skip": an.ACTOR_SKIP_TEST}


def _attested_head_moved(state: RunState, ops: Ops, att_key: str, pr: int) -> bool:
    """`test`: записанная голова аттестации ≠ текущей голове finalize-PR.

    Факт головы не прочитан — `False` (переаттестации нет, пауза с
    причиной из approve-node); `strict` — всегда `False`, без вызова форджи.
    """
    if state.mode != "test":
        return False
    try:
        head = an.pr_head(state, ops, pr)
    except RuntimeError:
        return False
    return head is not None and state.ops.get(att_key, {}).get("head") != head


def _finalize_wave(
    state: RunState, ops: Ops, request: str, *, lock: rl.RunLock
) -> RunState:
    """Finalize волны агентом на resume (S8): фаза 2 §I12 → scope-аттестация
    finalize-PR → повторный approve-node (агентский мерж) → следующая волна.

    Ненулевой код `ops.review` на finalize (6 — stop rule/бюджет, 2 —
    прибор, доставленный CHANGES_REQUESTED) = «finalize остаётся
    человеку», не `stopped_review`; отказ форджи на мерже — как сегодня,
    человеку. Отказ `approve_node` с сохранённой заявкой (`_unresolved`) —
    `stopped_review` с причиной, повтор resume; терминализация заявки
    (`invalidated`) — `stopped_stale`, новый candidate через `--reopen`.
    """
    node = state.ops[request]["nodes"][0]
    att_key = wave_key(state, "finalize")

    def _approve() -> bool:
        try:
            # Сообщение — та самая «причина в выводе approve-node», на
            # которую ссылается пауза ниже; без печати её не видно (живой
            # прогон на Linux 11.11: finalize ждал проверки молча).
            outcome = an.approve_node(state, ops, node)
            if isinstance(outcome, an.ApprovalOutcome):
                print(f"approve-node: {outcome.message}")
        except RuntimeError as exc:
            _stop_on_refusal(state, ops, request, exc, f"finalize of request {request}")
            return False
        return True

    if not _approve():
        return state
    op = state.ops[request]
    if op["status"] == al.STATUS_COMPLETED:
        return _next_wave(state, ops, lock=lock)
    finalize_pr = op.get("finalize_pr")
    if finalize_pr is None:
        # Акта мержа candidate ещё нет — ждём человека.
        if state.status != "waiting_human_merge":
            state.status = "waiting_human_merge"
            save(state)
        return state
    if not _attest_finalize(state, ops, att_key, finalize_pr):
        return state
    if not _approve():
        return state
    op = state.ops[request]
    if op["status"] == al.STATUS_COMPLETED:
        return _next_wave(state, ops, lock=lock)
    if _attested_head_moved(state, ops, att_key, finalize_pr):
        # `test`: аттестация на старой голове — одна переаттестация текущей
        # головы за resume; отказ после неё — пауза ниже, как прежде.
        old = state.ops.pop(att_key, {})
        prev = {"head": old.get("head"), "review_exit": old.get("review_exit")}
        if not _attest_finalize(state, ops, att_key, finalize_pr, prev=prev):
            return state
        if not _approve():
            return state
        if state.ops[request]["status"] == al.STATUS_COMPLETED:
            return _next_wave(state, ops, lock=lock)
    _wave_pause(
        state,
        ops,
        finalize_pr,
        f"Wave {state.wave}: finalize-PR #{finalize_pr} was not merged by the "
        "agent (see the reason in the approve-node output) — a human merges "
        "it, then resume.",
    )
    return state


def reopen(
    run_id: str, node: str, ops: Ops, *, manual: bool = False, lock: rl.RunLock
) -> RunState:
    """`--reopen <node>` (S11, D2/D3): явное переоткрытие одобренного узла.

    `state.wave` = уровень узла + 1; ветка волны — НОВЫМ именем
    `…-w<k>-r<n>` от свежего base; op'ы волны и `author-<node>` сброшены;
    файл узла удалён из worktree — иначе `_step_authoring` пропустил бы
    существующий (approved) файл и candidate поехал бы над старыми
    байтами. `manual` — `stopped_author` с подсказкой: оператор кладёт
    файл сам и делает resume. Иначе — `advance`: авторинг заново → гейт →
    edge-check → candidate над новым текстом (каскад `stale` нижним
    ставит `_publish_candidate`, их байты не трогаются). Дальше прогон
    идёт по уровням: каждый `stale` уровень — режим `reapprove` волны.

    Отказы (ValueError, без эффектов): не волновой прогон, узел не из
    DAG, живые заявки (открытый candidate/finalize — сперва мерж или
    закрытие), прогон после последней волны (op `merge` — переоткрытие
    через новый прогон). Грязное дерево — `stopped_dirty`.
    """
    rl.require(lock, run_id)
    state = load(run_id)
    require_mode(state)
    if _is_legacy_ledger(state):
        raise ValueError("--reopen is only for a run with authoring=waves")
    dag = _wave_dag()
    levels = bundle_dag.levels(dag)
    if node not in levels:
        raise ValueError(
            f"node {node!r} is not in the DAG; allowed: {', '.join(levels)}"
        )
    live = [al.request_key(*nums) for nums, _ in al.live_requests(state)]
    if live:
        raise ValueError(
            f"live requests {', '.join(live)} — wait for the merge or "
            "close their PRs, then run --reopen again"
        )
    if op_status(state, "merge") == "completed":
        raise ValueError(
            "the run has passed the last wave — a node is reopened by a new run"
        )
    _refuse_if_halted(state.repo_slug)  # D2: после локальных отказов
    if ops.is_dirty(state.target_dir):
        print(f"reopen: target_dir {state.target_dir!r} is dirty — not started")
        state.status = "stopped_dirty"
        save(state)
        return state
    from governance import act_node

    # Остановка действующего одобрения `review/v1` (§8, Q1) — до правки
    # `state`: не доставлена — отказ, узел остаётся одобренным.
    stopped = act_node.reopen(state, ops, dag, node)
    if stopped is not None:
        print(f"reopen: {stopped}")
    _archive_stop_reason(state)
    state.wave = levels[node] + 1
    count = (state.ops.get(f"reopen-{state.wave}") or {}).get("count", 0) + 1
    state.ops[f"reopen-{state.wave}"] = {
        "status": "completed",
        "count": count,
        "node": node,
    }
    # Op'ы переоткрытой волны И ВСЕХ выше снимаются (ревью #346, major 2):
    # каскад переведёт нижние узлы в `stale`, и каждая их волна обязана
    # пройти новый edge-check и переодобрение; оставшиеся `completed`
    # `branch-<w>`/`candidate-<w>` первого прохода выдали бы старую
    # завершённую заявку за завершение текущей волны. Записи заявок
    # (`approve-*`) остаются — это история.
    total = bundle_dag.wave_count(dag)
    for wave in range(state.wave, total + 1):
        for base_key in (
            "branch",
            "materialize-brief",
            "commit",
            "gate-candidate",
            "edge",
            REVIEW_PAUSE,
            "push",
            "candidate",
            "finalize",
        ):
            state.ops.pop(f"{base_key}-{wave}", None)
    filename = ""
    base = state.base_ref or "master"
    for author_key, kind, fname in _AUTHOR_STEPS:
        if kind == node:
            state.ops.pop(author_key, None)
            filename = fname
        elif levels[kind] > levels[node] and (
            ops.show_file(state.target_dir, base, f"{state.bundle_dir}/{fname}") is None
        ):
            # Узел выше, авторенный, но не дошедший до base (волна шла, когда
            # переоткрыли ниже): ветка от base его не несёт, а завершённый
            # `author-*` пропустил бы авторинг — файла бы не было (живой
            # прогон на Linux 11.11: charter переоткрыт со стопа волны 4).
            state.ops.pop(author_key, None)
    save(state)
    # Замечания владельца (#768) к переоткрытым этапам — от прежнего прохода:
    # в новый candidate-PR и в правку нового текста они не идут.
    review_remarks.reset(
        run_dir(run_id), [kind for kind, lvl in levels.items() if lvl >= levels[node]]
    )
    ops.checkout_and_pull(state.target_dir, base)
    state.branch = _wave_branch(state)
    ops.switch_to(state.target_dir, state.branch, base)
    (Path(state.target_dir) / state.bundle_dir / filename).unlink(missing_ok=True)
    op_complete(
        state,
        wave_key(state, "branch"),
        branch=state.branch,
        mode="author",
        reopen=count,
    )
    if manual:
        print(
            f"reopen: node {node} is removed from branch {state.branch}; put "
            f"the new {state.bundle_dir}/{filename} into the worktree and run "
            "resume — the gate, edge-check and the candidate will go over it"
        )
        state.status = "stopped_author"
        save(state)
        return state
    state.status = "running"
    save(state)
    return advance(state, ops, lock=lock)


def _verified_result_sha(state: RunState) -> str | None:
    """Идентичность результата прогона — SHA мержа finalize ПОСЛЕДНЕЙ волны.

    Спека `2026-09-24-waves-merge-identity-design.md` §2. Берётся из
    ЛЕДЖЕРА, не у форджи: заявка уже сохранила подтверждённый факт перед
    своим завершением, и второй поход к фордже добавил бы новую точку
    отказа ради уже установленного.

    НЕ `merge_commit` заявки: тот про мерж candidate, то есть про акт
    одобрения; последние байты в base вносит finalize.

    `None` возвращается честно — прогон, чья последняя заявка записана до
    этой правки, идентичности не несёт, и подставлять вместо неё
    сегодняшний tip нельзя (D4): он не то, что подтверждали.
    """
    record = state.ops.get(wave_key(state, "candidate")) or {}
    request = record.get("request")
    if not request:
        return None
    op = state.ops.get(request) or {}
    commit = op.get("finalize_merge_commit")
    return str(commit) if commit else None


def _next_wave(state: RunState, ops: Ops, *, lock: rl.RunLock) -> RunState:
    """Ровно один переход: следующая волна либо S8 после последней.

    После последней волны фиксируется op `merge` — та же метка «весь
    пред-мержевой конвейер позади, осталась S8», по которой `advance` и
    `resume` идут только в `_step_s8` (в волнах бандл-PR нет, мержей было
    пять — по одному на candidate).
    """
    from governance import act_status

    dag = _wave_dag()
    wave_nodes = [
        n for n, level in bundle_dag.levels(dag).items() if level == _wave_level(state)
    ]
    refusal = act_status.noop_refusal(state, ops, dag, wave_nodes)
    if refusal is not None:
        # Решение владельца 01.11: переход по завершённой заявке — успех по
        # сохранённому результату; для `review/v1` — только при актуальном
        # допуске узлов волны.
        _stop_with_comment(
            state,
            ops,
            "stopped_review",
            f"wave {state.wave}: the request is finished, but the review/v1 "
            f"admission is not confirmed — {refusal}; resolve the node "
            "(`--reopen`/`--repropose`), then resume",
        )
        return state
    total = bundle_dag.wave_count(dag)
    if state.wave >= total:
        if op_status(state, "merge") != "completed":
            state.head = _verified_result_sha(state)
            op_complete(state, "merge", merged=True, waves=state.wave)
        state.status = "running"
        save(state)
        return advance(state, ops, lock=lock)
    state.wave += 1
    state.status = "running"
    save(state)
    return advance(state, ops, lock=lock)


def _reconcile_pr_merged_out_of_band(
    state: RunState, ops: Ops, *, lock: rl.RunLock
) -> bool:
    """PR уже ``MERGED`` — человек смержил напрямую, минуя раннер.

    Общая реконсиляция для ``waiting_human_merge`` и для любого
    ``stopped_*`` с уже созданным PR (``stopped_gate``, ``stopped_review``,
    ``stopped_merge_refused``): фиксирует op ``merge`` (если ещё не
    зафиксирован) и переводит run сразу на S8. Без неё `resume()` пытался
    бы переиграть ``commit``→``review`` на ветке, которую GitHub уже удалил
    после мержа (`merge-pr.sh --delete-branch` или ручной мерж с той же
    опцией), и падал бы на `push` несуществующей ветки (живой прогон
    spec-runner#480, bundle-PR #522: смержен вручную из `stopped_review`).

    Возвращает ``True``, если реконсиляция сработала — вызывающий должен
    вернуть ``state`` как есть и ничего больше не делать. S8 может при этом
    остаться незавершённым: либо `target_dir` грязный — гард ниже (ревью
    #253 круг 3) останавливается ДО перехода на S8 с явным комментарием, op
    `merge` не фиксируется, следующий resume заходит сюда же; либо
    нетерминальный отказ самого `_step_s8` (`checkout_and_pull` не удался
    и т.п.) — за это отвечает НЕ эта функция, а общая проверка `op "merge"
    == "completed"` в начале `advance()` (ревью #253, круг 2), которая не
    даст следующему resume переиграть пред-мержевые op'ы вхолостую.
    ``False`` — PR ещё не создан (``state.pr is None``) либо остаётся
    ``OPEN``; вызывающий продолжает обычной веткой.
    """
    if state.pr is None:
        return False
    pr_facts_now = ops.pr_facts(state.repo_slug, state.pr)
    if pr_facts_now.get("state") != "MERGED":
        return False
    # Ревью #253 круг 3: контракт `_BUNDLE_EDIT_RESET_OPS`/`stopped_author`
    # разрешает оператору держать незакоммиченные правки бандла в
    # target_dir между стопом и resume — `stopped_gate`/`stopped_review`/
    # `stopped_author` именно этот случай. S8 ниже переключает дерево на
    # `base_ref` (`checkout_and_pull`); тот же гард, что `deliver_for_run`
    # ставит перед СВОИМ `checkout_and_pull` (`task_bridge.py`, ревью
    # #191 круг 2, дословная мотивация оттуда): чекаут по грязному дереву —
    # сам по себе эффект, конфликтует посреди переключения либо молча
    # уносит чужую незакоммиченную работу. Статус НЕ меняется (в отличие
    # от нормального пути ниже) — PR смержен, это уже факт GitHub, но
    # `merge` op не фиксируется, пока дерево грязное: повторный resume
    # после уборки должен зайти сюда же, а не в короткое замыкание
    # `advance()` по `merge completed`, которое эту проверку обходит.
    if ops.is_dirty(state.target_dir):
        _stop_with_comment(
            state,
            ops,
            state.status,
            "the PR is already merged manually, but uncommitted bundle edits "
            "are left in target_dir — the move to S8 (switching the tree to "
            "the base branch) would lose them silently or refuse in the "
            "middle of the checkout. Save/commit the edits (they will not get "
            "into the merged PR any more) and run resume again.",
        )
        return True
    # Ревью #253: реконсиляция может сработать до того, как `_step_verdict`
    # хоть раз записал `state.base_ref` (stopped_review/stopped_gate — он
    # не выполнялся ни разу), а `_step_s8` ниже по стеку фолбэкается на
    # литерал "master" при пустом `base_ref`. Тот же фолбэк, что у
    # `_step_verdict` (F-5): молчаливый на пустом/отсутствующем
    # `baseRefName`, но здесь — явное поле факта, не догадка.
    state.base_ref = pr_facts_now.get("baseRefName") or "master"
    if op_status(state, "merge") != "completed":
        op_complete(state, "merge", merged=True)
    state.status = "running"
    save(state)
    advance(state, ops, lock=lock)
    return True


def _next_verify_run_id(parent_run_id: str) -> str:
    """Детерминированный `run_id` следующей verify-попытки (round 5,
    codex-major — TOCTOU): `f"{parent_run_id}-v{attempt}"`.

    Раньше id потомка был случайным (`os.urandom`), и `_has_green_child`
    сам по себе не сериализовал конкурентные вызовы: два одновременных
    `verify()` на одном родителе оба проходили проверку «нет зелёного
    потомка» (ни один ещё не сохранён), получали РАЗНЫЕ случайные id и оба
    успевали запустить параллельный S8 в одном `target_dir`. Детерминизм
    чинит это через уже существующий атомарный резерв: конкурентные вызовы
    без явного `run_id` вычисляют ОДИН И ТОТ ЖЕ id — `_reserve_run_id`
    (`O_CREAT|O_EXCL`) пропускает ровно одного, остальные получают
    `ValueError` вместо параллельного запуска.

    `attempt` считается по ИМЕНАМ каталогов под `RUNS_ROOT`
    (`all_run_ids()`, `^<parent>-v(\\d+)$`) — `max(N) + 1`, а не по числу
    успешно ЗАГРУЖЕННЫХ `RunState` (round 6, codex-major): гибель между
    `_reserve_run_id` и `save(child)` оставляет ПУСТОЙ
    `<parent>-v<N>/run.json` (сам `_reserve_run_id` уже создал файл через
    `touch`, `save()` его ещё не заполнил). Пустой файл не парсится
    `json.loads` — подсчёт по `_load_all_runs()` (которая тихо пропускает
    нечитаемые леджеры) видел бы то же число потомков навсегда, поэтому
    каждый следующий `verify()` без `run_id` вычислял бы ТОТ ЖЕ `N`, а
    `_reserve_run_id` навсегда отвечал бы «уже существует» на уже занятом
    (хоть и оборванном) каталоге — постоянный deadlock на этом родителе.
    Валидность JSON тут не важна: сам факт существования каталога с
    подходящим именем уже занимает номер попытки, следующий `verify()`
    обязан взять следующий за ним, не спорить с ним же.
    """
    pattern = re.compile(rf"^{re.escape(parent_run_id)}-v(\d+)$")
    existing_attempts = [
        int(match.group(1))
        for run_id in all_run_ids()
        if (match := pattern.match(run_id))
    ]
    attempt = max(existing_attempts, default=0) + 1
    return f"{parent_run_id}-v{attempt}"


def verify(
    parent_run_id: str, ops: Ops, run_id: str | None = None, *, lock: rl.RunLock
) -> RunState:
    """Дочерний verification-run для `merged_unverified`-родителя (спека §5).

    Новый ``RunState`` с теми же координатами (repo/ws_id/target_dir/
    bundle_dir/profile/branch/pr/head), полем ``remediated_by`` на родителя и
    выполняет только S8. Успех фиксируется у ПОТОМКА (``completed``);
    родитель не трогается — он остаётся `merged_unverified` навсегда.

    Отказывает, если у родителя уже есть ЗЕЛЁНЫЙ (``completed``) потомок
    (round 3, codex-ревью): «уже верифицирован», повторный `verify()`
    создавал бы ещё один verification-run поверх уже подтверждённого.
    Провальный потомок не блокирует — повтор после него штатный.

    Отказывает, если у родителя уже есть АКТИВНЫЙ (нетерминальный) потомок
    (`_active_verify_child`, round 7): round 6 починил зависание счётчика
    попыток на оборванной резервации, но тем самым переоткрыл гонку
    round 5 — второй конкурентный `verify()` видел уже занятый каталог и
    спокойно резервировал следующий номер, коллизии на `_reserve_run_id`
    больше не было. Сериализация теперь держится на состоянии потомков (с
    поправкой на mtime для трупов round 6), не на коллизии id — см.
    докстринг `_active_verify_child`.

    Все три проверки (`parent.status`, `_has_green_child`,
    `_active_verify_child`) — ДО `_reserve_run_id`, тот же порядок, что у
    `start()` (валидация без побочных эффектов перед резервированием id).

    `run_id=None` (дефолт) выводит ДЕТЕРМИНИРОВАННЫЙ id через
    `_next_verify_run_id` (round 5) — при отсутствии активного/зелёного
    потомка резервирует его атомарным `_reserve_run_id`. Явный `run_id`
    остаётся для CLI-совместимости (`--run-id`, теперь опционален) и
    валидируется как раньше (`_reserve_run_id` → `run_dir()` →
    `validate_id_component`).
    """
    rl.require(lock, parent_run_id)
    parent = load(parent_run_id)
    require_mode(parent)
    if parent.status != "merged_unverified":
        raise ValueError(
            f"verify: parent-run {parent_run_id!r} is not merged_unverified "
            f"(current status {parent.status!r})"
        )
    if _has_green_child(parent_run_id):
        raise ValueError(
            f"verify: parent-run {parent_run_id!r} is already verified — "
            "it has a completed descendant"
        )
    active_child = _active_verify_child(parent_run_id)
    if active_child is not None:
        raise ValueError(f"verify is already running: {active_child} (resume or wait)")
    # devtools#384, D1: основание `merge=completed` у потомка — ПЕРЕНОС
    # доказанного факта, не допущение. Если у родителя мерж не доказан,
    # переносить нечего. Проверка здесь, в группе входных, — до
    # `_reserve_run_id`: тот создаёт файл, и отказ после него оставил бы
    # заглушку под несостоявшимся потомком.
    if op_status(parent, "merge") != "completed":
        raise ValueError(
            f"parent {parent_run_id!r} carries no completed op merge — "
            "the merge fact is not proven, and the verification descendant has "
            "nothing to carry it over from; restore the parent's ledger"
        )
    if not parent.head:
        # Вторая половина условия 3 (спека #384, §2). Мало знать, ЧТО мерж
        # был, — надо знать, КАКИЕ байты он внёс: без головы идентичность
        # верифицируемого результата не установлена ничем, и потомок
        # подтвердил бы неизвестно что.
        #
        # До prerequisite #393 эта проверка была невыполнима: `head` в
        # волнах не писал никто, и она закрыла бы `verify()` для каждого
        # волнового прогона. Прогоны, завершённые ДО той правки, поэтому
        # сюда и упираются — по D4 их восстановление это отдельное явное
        # действие из данных исходного finalize-PR, а не подстановка
        # сегодняшнего tip'а.
        raise ValueError(
            f"parent {parent_run_id!r} carries no head — the identity of "
            "the verified result is not established; the verification "
            "descendant has nothing to confirm. The run finished before "
            "devtools#393; restoring the identity is a separate action from "
            "the data of the original finalize-PR"
        )
    if run_id is None:
        run_id = _next_verify_run_id(parent_run_id)
    # Потомок — НОВЫЙ прогон: его блокировку берёт сам `verify`, сразу после
    # выбора id и до публикации леджера, и держит до конца S8 — иначе
    # `resume(<child>)` из другого процесса исполнял бы тот же S8
    # параллельно (ревью части A, A2). Блокировку родителя держит вход.
    _refuse_if_halted(parent.repo_slug)  # D2: последний отказ до резервирования
    with rl.run_lock(run_id):
        return _verify_child(parent, parent_run_id, run_id, ops)


def _verify_child(
    parent: RunState, parent_run_id: str, run_id: str, ops: Ops
) -> RunState:
    """Тело `verify` под блокировкой потомка: резерв, леджер, перенос мержа, S8."""
    _reserve_run_id(run_id)
    child = new_run(
        subject=parent.subject,
        repo=parent.repo,
        repo_slug=parent.repo_slug,
        ws_id=parent.ws_id,
        target_dir=parent.target_dir,
        bundle_dir=parent.bundle_dir,
        profile=parent.profile,
        run_id=run_id,
        brief=parent.brief,
        merge_authority=parent.merge_authority,
        author_backend=parent.author_backend,
        allow_legacy_dt=parent.allow_legacy_dt,
        # D3: потомок принадлежит ЦИКЛУ родителя, и поле про это правда.
        # Волновым его объявить нельзя — «только S8» и «волновое
        # авторство» разные вещи, и консоль по этому полю строит перечень
        # шагов волн, которых у потомка нет.
        authoring=parent.authoring,
        mode=parent.mode,
    )
    child.remediated_by = parent_run_id
    child.branch = parent.branch
    child.pr = parent.pr
    child.head = parent.head
    child.base_ref = parent.base_ref
    child.status = "running"
    save(child)
    # Основание — В ЛЕДЖЕР и ДО S8 (D1): гибель внутри шага не должна
    # оставить потомка без него, иначе повторный resume снова не узнает,
    # что мерж доказан. `source` называет родительский op поимённо —
    # запись ссылается, а не сочиняет.
    op_complete(
        child,
        "merge",
        merged=True,
        source=parent_run_id,
        pr=parent.pr,
        head=parent.head,
    )
    _step_s8(child, ops)
    return child


def facts_from(
    pr_facts: dict[str, Any],
    files: list[str],
    threads: bool | None,
    bundle_dir: str,
) -> PrFacts:
    """Fail-closed маппинг сырых gh-фактов PR в `PrFacts` (спека §8).

    Отклонение от produces-сигнатуры брифа (три параметра): без явного
    `bundle_dir` `diff_class` не может отличить document-дифф от прочего —
    поле у функции нет способа "узнать" его иначе. Добавлен четвёртым
    обязательным параметром; вызывающая сторона (`_step_verdict` этого же
    модуля) передаёт `state.bundle_dir`.
    """
    checks = pr_facts.get("statusCheckRollup") or []
    if not checks:
        checks_rollup = "empty"
    else:
        conclusions = [(c.get("conclusion") or "") for c in checks]
        if all(c in _ROLLUP_GREEN for c in conclusions):
            checks_rollup = "green"
        elif any(c and c not in _ROLLUP_GREEN for c in conclusions):
            # Любой FAILURE = red, БЕЗ поблажки на mergeStateStatus=UNSTABLE
            # (приёмка PR #99, major): в rulesets флота нет required-чеков,
            # поэтому UNSTABLE у GitHub означает «упало что угодно, хоть
            # тесты» — читать его как «красное только advisory» значило бы
            # мержить агентом PR с красным test. Мотивация послабления
            # умерла со снятием CI-контура codex-review (devtools#98 +
            # волна): advisory-чеков во флоте больше нет.
            checks_rollup = "red"
        else:
            checks_rollup = "unknown"

    raw_mergeable = pr_facts.get("mergeable")
    if raw_mergeable == "MERGEABLE":
        mergeable = "mergeable"
    elif raw_mergeable == "CONFLICTING":
        mergeable = "conflicting"
    else:
        mergeable = "unknown"

    behind_base = pr_facts.get("mergeStateStatus") == "BEHIND"
    unresolved_threads = True if threads is None else bool(threads)

    prefix = bundle_dir.rstrip("/") + "/"
    # Пустой `files` — не "все файлы про документацию" (круг 11, codex-major):
    # `all()` на пустом списке истинно вакуумно, и без явной проверки пустой
    # PR читался бы как "document" — недоказанный дифф мог пройти в agent-мерж.
    # Fail-closed: пусто -> "code", decide() отправит человеку.
    diff_class = (
        "document"
        if files and all(f.startswith(prefix) or f.startswith("docs/") for f in files)
        else "code"
    )
    # Перечень — из SSOT `contracts/authority-root/v1/paths.env` (ревью
    # #183, круг 4): литерал здесь был вторым определением того же списка,
    # и разойтись с accept_pr он мог молча.
    touches_authority_root = bool(authority_root.touched(files))
    return PrFacts(
        checks_rollup=checks_rollup,
        mergeable=mergeable,
        behind_base=behind_base,
        unresolved_threads=unresolved_threads,
        diff_class=diff_class,
        touches_authority_root=touches_authority_root,
    )


def _ensure_started(state: RunState, key: str, **fields: object) -> None:
    """`op_start`, если операция ещё `new`; `started`/`completed` не трогает.

    `fields` уходят в запись write-ahead (см. `op_start`)."""
    if op_status(state, key) == "new":
        op_start(state, key, **fields)


def _stop_with_comment(state: RunState, ops: Ops, status: str, body: str) -> None:
    """Фиксирует стоп-статус и сохраняет причину рядом с прогоном.

    Имя историческое: функция вела ДВЕ ветки — комментарий в PR и запись
    причины, — и главным в ней был ПОРЯДОК (круг 10, codex-major): статус
    сохранялся ПЕРВЫМ, комментарий шёл best-effort после, иначе гибель
    между ними оставляла run в `"running"`, и следующий заход переигрывал
    шаг с нуля, дублируя комментарий в PR.

    Комментирующая ветка снята (S13, 2026-09-23) — проверено по вызовам,
    а не рассуждением: она ключевалась на `state.pr`, а после удаления
    `_step_pr` и входа `recover_run_from_github` единственный писатель
    этого поля — `verify()`, наследующий его от ИСТОРИЧЕСКОГО родителя. Ни
    один вызывающий `_stop_with_comment` до такого состояния не доходит:
    все они — шаги и гварды волнового прогона, где `pr` не пишет никто, а
    resume потомка отказывает раньше (D3). Ветка была мертва.

    Комментарий в candidate-PR делает `_wave_pause` — своей реализацией и
    со своим стражем порядка (`test_wave_pause_saves_status_before_commenting`).
    Здесь порядок «статус раньше записи» сохранён: `stop-reason.txt` тоже
    сторонний эффект, и его дубль на переигранном шаге так же нежелателен.
    """
    state.status = status
    save(state)
    (run_dir(state.run_id) / "stop-reason.txt").write_text(
        body + "\n", encoding="utf-8"
    )
    print(f"_stop_with_comment ({status!r}): {body}")


def _interview_of(state: RunState) -> dict:
    """Координаты интервью прогона; без них стадия Need не запускалась."""
    if state.interview is None:
        raise RuntimeError(
            f"run {state.run_id}: the Need stage is called without interview "
            "coordinates"
        )
    return state.interview


def _interview_stop(state: RunState, reason: str) -> bool:
    """Персистентный стоп стадии Need; координаты и session_id не трогаются.

    Причина пишется в `interview.stop_reason` той же записью: у engineer
    она машинная (`upstream_blob_mismatch: …`, `session_unverifiable: …`).
    """
    print(f"_step_interview: {reason}")
    state.status = "stopped_interview"
    _interview_of(state)["stop_reason"] = reason
    save(state)
    return False


def _print_answer_hint(state: RunState, reply: iv.DiscoveryReply) -> None:
    """Подсказка стейкхолдеру: на какой вопрос и какой командой отвечать."""
    if _QUIET_HINTS.get():
        return
    action = reply.envelope.get("next_action", {})
    print(
        f"_step_interview: question {action.get('question_id')}: "
        f"{action.get('question_text', '')}"
    )
    print("answer outside spec-loop and run the command again:")
    interview = _interview_of(state)
    print(
        "  " + iv.answer_command(interview["session_id"], interview["stakeholder_role"])
    )


def _interview_poll(
    state: RunState, ops: Ops, spec: iv.InterviewSpec, cwd: str
) -> bool:
    """S0.5 опрос статуса (`discovery status`, §5.1).

    ``interview-brief`` не ``new`` значит brief уже запрошен/получен на
    прошлом заходе — управление сразу передаётся `_interview_publish`
    (Task 7/8), повторный `status` не нужен.

    Интеграционно это эквивалентно повтору `status`: после стопа на
    `brief` повтор команды перерендеривает бриф, а не опрашивает `status`,
    но сосед считает тот же lifecycle в обоих `cmd_brief` и `cmd_status`
    (discovery `cli.py:266-288`) и выдаёт тот же следующий вопрос —
    поэтому run не может зависнуть, застряв между двумя опросами.
    """
    session_id = _interview_of(state)["session_id"]
    if op_status(state, INTERVIEW_BRIEF) != "new":
        return _interview_publish(state, ops, spec, cwd)
    guard = _engineer_guard(state, ops, spec)
    if guard is not None:
        return _interview_stop(state, guard)
    reply = ops.discovery_status(session_id, cwd, lock_fd=_LOCK_FD.get())
    return _interview_after_reply(state, ops, spec, cwd, reply, "status")


def _interview_after_reply(
    state: RunState,
    ops: Ops,
    spec: iv.InterviewSpec,
    cwd: str,
    reply: iv.DiscoveryReply,
    call: str,
) -> bool:
    """Общая таблица переходов для `status` и `brief` (§5.1).

    Файл findings пишется только здесь (ветка 10/11), а снимается на входе
    в стадию — `_step_interview`, см. комментарий там (devtools#247).

    20 — стейкхолдер ждёт следующий вопрос: ту же записанную сессию
    возвращает `waiting_interview`, другую — стоп (координаты интервью
    разъехались). 10/11 — discovery отверг ответ: findings сохраняются
    файлом, печатается шаблон повторного ответа с `--supersede`, run
    стопится. 1/2 — операционный отказ discovery: run стопится, но сессия
    остаётся записанной — печатается подсказка восстановить ЕЁ ЖЕ, а не
    начинать новую.
    """
    session_id = _interview_of(state)["session_id"]
    findings_file = run_dir(state.run_id) / INTERVIEW_FINDINGS
    reason = reply.envelope.get("operation", {}).get("reason", "")
    if reply.code == 20:
        if reply.envelope["next_action"].get("session_id") != session_id:
            return _interview_stop(
                state, "next_action.session_id ≠ the recorded session"
            )
        state.ops.pop(INTERVIEW_BRIEF, None)
        state.status = "waiting_interview"
        save(state)
        _print_answer_hint(state, reply)
        return False
    if reply.code in (10, 11):
        findings_file.write_text(
            json.dumps(
                {
                    "findings": reply.envelope["findings"],
                    "readiness_findings": reply.envelope["readiness_findings"],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        if not _QUIET_HINTS.get():
            print("repeated answer by findings (put the question_id in yourself):")
            print("  " + iv.supersede_template(session_id, spec.stakeholder_role))
        return _interview_stop(
            state, f"{call} returned {reply.code}: findings in {findings_file}"
        )
    if reply.code in (1, 2):
        print(
            "_step_interview: restore the same session "
            f"{shlex.quote(session_id)} in $DISCOVERY_HOME and retry, "
            "or a new run: --new-run --ws-id <fresh-id>"
        )
        return _interview_stop(state, f"{call} returned {reply.code}: {reason}")
    if reply.code == 0 and call == "status":
        return _interview_publish(state, ops, spec, cwd)
    # `call == "brief"` с кодом 0 сюда не попадает: `_interview_publish`
    # маршрутизирует в эту функцию только НЕнулевые коды brief (Task 7) —
    # остаётся только неизвестный код у любого из вызовов.
    return _interview_stop(state, f"{call}: unknown code {reply.code}")


def _interview_publish(
    state: RunState, ops: Ops, spec: iv.InterviewSpec, cwd: str
) -> bool:
    """S0.5 публикация brief'а (§5.1/§7): tmp → координаты/gate → replace.

    `status` 0 запрашивает `discovery brief` во временный файл рядом с
    итоговым путём; код ≠ 0 обрабатывается общей таблицей
    `_interview_after_reply`. Код 0 проверяется дважды до необратимого
    `os.replace`: координаты (`brief_coordinate_findings`, без ролей — D3)
    и полный `inspect_brief` (discovery gate). Любой отказ стопит run,
    tmp НЕ переименовывается. Реконсиляционное окно Task 8 вставляется
    сразу после `_ensure_started` ниже.
    """
    session_id = _interview_of(state)["session_id"]
    out_dir = run_dir(state.run_id) / "brief-input" / "00-discovery"
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / ".brief.tmp"
    final = out_dir / "brief.md"
    _ensure_started(state, INTERVIEW_BRIEF)
    if (
        op_status(state, INTERVIEW_BRIEF) == "started"
        and final.exists()
        and state.brief is None
    ):
        return _interview_reconcile_published(state, ops, spec, cwd, final)
    tmp.unlink(missing_ok=True)
    guard = _engineer_guard(state, ops, spec)
    if guard is not None:
        return _interview_stop(state, guard)
    reply = ops.discovery_brief(session_id, str(tmp), cwd, lock_fd=_LOCK_FD.get())
    if reply.code != 0:
        tmp.unlink(missing_ok=True)
        return _interview_after_reply(state, ops, spec, cwd, reply, "brief")
    try:
        text = tmp.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return _interview_stop(state, f"brief tmp is unreadable: {exc}")
    findings = iv.brief_coordinate_findings(text, spec)
    if findings:
        return _interview_stop(state, "brief coordinates: " + "; ".join(findings))
    try:
        brief_input.inspect_brief(tmp)
    except brief_input.BriefInputError as exc:
        return _interview_stop(state, f"the brief does not pass inspect_brief: {exc}")
    # §11.4.3/P4: политика и upstream могли смениться ВО ВРЕМЯ рендера —
    # перепроверка непосредственно перед необратимой публикацией.
    guard = _engineer_guard(state, ops, spec)
    if guard is not None:
        tmp.unlink(missing_ok=True)
        return _interview_stop(state, guard)
    os.replace(tmp, final)
    source = brief_input.inspect_brief(final)  # дескриптор — по durable-пути
    mismatch = _engineer_source_mismatch(spec, source)
    if mismatch is not None:
        return _interview_stop(state, mismatch)
    state.brief = source.as_state()
    _interview_of(state)["completed_at"] = datetime.now(UTC).isoformat(
        timespec="seconds"
    )
    return _interview_complete(state, spec, final, source)


def _interview_reconcile_published(
    state: RunState, ops: Ops, spec: iv.InterviewSpec, cwd: str, final: Path
) -> bool:
    """§5.5: реконсиляционное окно после гибели между `replace` и `op_complete`.

    `brief.md` уже лежит durable, но op `interview-brief` остался ``started``
    и `state.brief` пуст — descriptor не успел зафиксироваться. Повторный
    рендер ТОЙ ЖЕ сессии во второй, отдельный tmp обязан вернуть код 0 и
    побайтово совпасть с уже опубликованным `brief.md`; расхождение или
    ненулевой код значит, что сессия ушла от опубликованного состояния —
    стоп без повторного `os.replace`. При совпадении координаты и
    `inspect_brief` перепроверяются заново (durable-файл мог быть подменён
    вручную между гибелью и recovery), и op завершается с ``reconciled=True``
    вместо второго replace.
    """
    probe = final.with_name(".brief.reconcile.tmp")
    probe.unlink(missing_ok=True)
    guard = _engineer_guard(state, ops, spec)
    if guard is not None:
        return _interview_stop(state, guard)
    reply = ops.discovery_brief(
        _interview_of(state)["session_id"], str(probe), cwd, lock_fd=_LOCK_FD.get()
    )
    try:
        if reply.code != 0:
            return _interview_stop(
                state,
                f"recovery: the repeated render returned {reply.code}, "
                "the session has moved away from the published state",
            )
        if not probe.exists():
            return _interview_stop(
                state, "recovery: the repeated render wrote no artifact"
            )
        if probe.read_bytes() != final.read_bytes():
            return _interview_stop(
                state,
                "recovery: the repeated render does not match the durable brief.md",
            )
    finally:
        probe.unlink(missing_ok=True)
    try:
        text = final.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return _interview_stop(state, f"recovery: brief.md is unreadable: {exc}")
    findings = iv.brief_coordinate_findings(text, spec)
    if findings:
        return _interview_stop(state, "recovery: coordinates: " + "; ".join(findings))
    try:
        source = brief_input.inspect_brief(final)
    except brief_input.BriefInputError as exc:
        return _interview_stop(state, f"recovery: inspect_brief: {exc}")
    guard = _engineer_guard(state, ops, spec) or _engineer_source_mismatch(spec, source)
    if guard is not None:
        return _interview_stop(state, guard)
    state.brief = source.as_state()
    _interview_of(state)["completed_at"] = datetime.now(UTC).isoformat(
        timespec="seconds"
    )
    return _interview_complete(state, spec, final, source, reconciled=True)


def _interview_complete(
    state: RunState,
    spec: iv.InterviewSpec,
    final: Path,
    source: brief_input.BriefSource,
    **result: object,
) -> bool:
    """Публикация брифа завершена: S1 либо терминальный `brief_ready` (§11.2).

    Статус и `op_complete` пишутся ОДНОЙ записью `run.json`: гибель до неё
    оставляет `interview-brief` в `started` при durable `brief.md` — повтор
    идёт реконсиляцией §5.5 и снова приходит сюда.
    """
    if spec.brief_only:
        _interview_of(state)["brief_blob"] = blob_sha1_bytes(final.read_bytes())
        state.status = "brief_ready"
    else:
        state.status = "running"
    op_complete(state, INTERVIEW_BRIEF, brief_blob=dict(source.source_blobs), **result)
    return not spec.brief_only


def attach_session(
    run_id: str, session_id: str, ops: Ops, *, lock: rl.RunLock
) -> RunState:
    """§5.3: присоединение сироты — сессия, созданная без записи `session_id`.

    Допустимо только когда `interview-start` остался ``started`` и
    `session_id` ещё не записан (иначе замена сессии запрещена —
    `ValueError`). Кандидат проверяется рендером брифа в одноразовый probe:
    коды 0/10/11/20 (сосед пишет артефакт при любом из них) принимаются,
    1/2 — операционный отказ рендера, тоже `ValueError`. Отсутствующий файл
    после «успешного» кода — тоже отказ, не traceback. Найденный бриф
    сверяется `iv.attach_findings` (H1/frame/traces_to + роли участников
    ⊆ {stakeholder_role}); расхождение — отказ, сессия не записывается.
    При успехе `session_id` фиксируется, run переходит в
    ``waiting_interview``, `interview-start` завершается с
    ``attached=True``.
    """
    rl.require(lock, run_id)
    state = load(run_id)
    require_mode(state)
    if state.interview is None:
        raise ValueError("the run has no Need stage")
    if state.interview.get("frame") == "engineer":
        raise ValueError(
            "--session is forbidden for engineer: the id is recorded before "
            "the call (§11.4.5)"
        )
    if state.interview.get("session_id") is not None:
        raise ValueError(
            "session_id is already recorded — replacing the session is forbidden"
        )
    if op_status(state, INTERVIEW_START) != "started":
        raise ValueError("attaching is allowed only when interview-start == started")
    spec = iv.InterviewSpec.from_state(state.interview)
    probe = run_dir(run_id) / "brief-input" / ".attach.tmp"
    probe.parent.mkdir(parents=True, exist_ok=True)
    reply = ops.discovery_brief(
        session_id, str(probe), str(run_dir(run_id)), lock_fd=lock.fd
    )
    # `cmd_brief` соседа пишет артефакт (`write_artifact`) ДО `_emit` при
    # любом коде, кроме отказа загрузки сессии (discovery `cli.py:267-283`);
    # 1/2 — отказ присоединения, отсутствующий файл — тоже отказ, не
    # traceback.
    try:
        if reply.code not in (0, 10, 11, 20):
            raise ValueError(
                f"the render of session {session_id} returned {reply.code}"
            )
        if not probe.exists():
            raise ValueError(f"the render of session {session_id} wrote no artifact")
        try:
            probe_text = probe.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise ValueError(
                f"the render of session {session_id} is unreadable: {exc}"
            ) from exc
        findings = iv.attach_findings(probe_text, spec)
    finally:
        probe.unlink(missing_ok=True)
    if findings:
        raise ValueError(
            "the session does not match the run coordinates: " + "; ".join(findings)
        )
    state.interview["session_id"] = session_id
    state.status = "waiting_interview"
    op_complete(state, INTERVIEW_START, session_id=session_id, attached=True)
    return state


def _step_interview(state: RunState, ops: Ops) -> bool:
    """S0.5 — стадия Need (спека §5). Прогон без interview проходит насквозь."""
    if state.interview is None or state.interview.get("completed_at"):
        return True
    spec = iv.InterviewSpec.from_state(state.interview)
    cwd = str(run_dir(state.run_id))
    # Инвариант (devtools#247): файл findings описывает стоп ТЕКУЩЕГО
    # захода, потому что `spec_loop` по его существованию и решает, что
    # причина стопа — findings. Чистка стоит здесь, на входе в стадию, а
    # запись — только в ветке 10/11 `_interview_after_reply`.
    #
    # Почему не в `_interview_after_reply` и не списком веток. Список
    # обесценивающих переходов — опись: заявка #247 просила «как минимум
    # `status` 0», и следующий забылся бы так же. Вход в разбор ответа
    # тоже мимо: `_interview_poll` при `interview-brief != new` уходит в
    # `_interview_publish` НАПРЯМУЮ (шорткат после brief 10/11), и разбор
    # на этом заходе не вызывается вовсе — найдено ревью на devtools#274.
    # Заход в стадию — единственная точка, через которую проходят все
    # маршруты.
    (run_dir(state.run_id) / INTERVIEW_FINDINGS).unlink(missing_ok=True)
    if spec.frame == "engineer":
        return _step_interview_engineer(state, ops, spec, cwd)
    if op_status(state, INTERVIEW_START) != "completed":
        if (
            state.interview.get("session_id") is None
            and op_status(state, INTERVIEW_START) == "started"
        ):
            # Сирота: сессия могла быть создана без записи — discovery не
            # зовём, оператор разбирается вручную.
            state.status = "stopped_interview"
            save(state)
            print(
                "_step_interview: the session may have been created without a "
                "record — attach it: --session <id>, or --new-run --ws-id "
                "<fresh-id>"
            )
            return False
        _ensure_started(state, INTERVIEW_START)
        reply = ops.discovery_start(
            spec.frame, spec.target, spec.traces_to, None, cwd, lock_fd=_LOCK_FD.get()
        )
        if reply.code != 20:
            return _interview_stop(
                state,
                f"start returned {reply.code}: "
                f"{reply.envelope['operation'].get('reason', '')}",
            )
        state.interview["session_id"] = reply.envelope["next_action"]["session_id"]
        state.status = "waiting_interview"
        op_complete(state, INTERVIEW_START, session_id=state.interview["session_id"])
        _print_answer_hint(state, reply)
        return False
    return _interview_poll(state, ops, spec, cwd)


def _step_interview_engineer(
    state: RunState, ops: Ops, spec: iv.InterviewSpec, cwd: str
) -> bool:
    """§11.4.5: engineer — write-ahead id, перепроверка, `start`/восстановление."""
    guard = _engineer_guard(state, ops, spec)
    if guard is not None:
        return _interview_stop(state, guard)
    if op_status(state, INTERVIEW_START) == "completed":
        return _interview_poll(state, ops, spec, cwd)
    sid = iv.engineer_session_id(state.run_id)
    if op_status(state, INTERVIEW_START) == "started":
        return _engineer_recover(state, ops, cwd, sid)
    # Write-ahead: id и `interview-start: started` — одной записью ДО вызова.
    _interview_of(state)["session_id"] = sid
    op_start(state, INTERVIEW_START, session_id=sid)
    reply = ops.discovery_start(
        "engineer",
        spec.target,
        None,
        str(run_dir(state.run_id) / iv.UPSTREAM_REL),
        cwd,
        session_id=sid,
        lock_fd=_LOCK_FD.get(),
    )
    if reply.code != 20 or reply.envelope["next_action"].get("session_id") != sid:
        reason = reply.envelope.get("operation", {}).get("reason", "")
        return _interview_stop(state, f"start returned {reply.code}: {reason}")
    state.status = "waiting_interview"
    op_complete(state, INTERVIEW_START, session_id=sid)
    _print_answer_hint(state, reply)
    return False


def _engineer_recover(state: RunState, ops: Ops, cwd: str, sid: str) -> bool:
    """§11.4.5 восстановление: только `status`; повторного `start` нет.

    20/0/10/11 — сессия с нашим id есть, но её upstream через публичный
    интерфейс не проверить (discovery#63): стоп. Иное — unknown: стоп.
    """
    reply = ops.discovery_status(sid, cwd, lock_fd=_LOCK_FD.get())
    if reply.code in (20, 0, 10, 11):
        print(
            "_step_interview: a session with the run id exists, but its upstream "
            "cannot be checked through the public interface (discovery#63) — "
            "to continue: --new-run --ws-id <fresh-id>"
        )
        return _interview_stop(state, f"session_unverifiable: status {reply.code}")
    # Повтор команды сюда же и вернётся (write-ahead уже записан): прогон
    # автоматически не восстановить (discovery#63) — путь один (ревью #573).
    print(
        "_step_interview: the session state is unknown — the run cannot be "
        "restored automatically (discovery#63); check the discovery launch and "
        "$DISCOVERY_HOME, then to continue: --new-run --ws-id <fresh-id>"
    )
    reason = reply.envelope.get("operation", {}).get("reason", "")
    return _interview_stop(state, f"session_state_unknown: {reason}")


def _engineer_guard(state: RunState, ops: Ops, spec: iv.InterviewSpec) -> str | None:
    """§11.4.3–§11.4.5: перед КАЖДЫМ обращением к соседу и перед публикацией.

    Ничего из `run.json`, кроме адреса акта (`approval_pr`) и эталона
    `upstream_blob`, в решении не участвует: durable-копия читается заново и
    сверяется с актом, перевыведенным из форджа (§11.1.2). Customer — `None`.
    """
    if spec.frame != "engineer":
        return None
    interview = _interview_of(state)
    expected = iv.engineer_session_id(state.run_id)
    recorded = interview.get("session_id")
    # Пустой id допустим только ДО write-ahead первого `start`; после — точно
    # `s-<run_id>-e` (удалённый/обнулённый id не переадресует прогон).
    if recorded is None and op_status(state, INTERVIEW_START) != "new":
        return "session_id_mismatch: the id was removed after write-ahead"
    if recorded is not None and recorded != expected:
        return f"session_id_mismatch: {recorded!r} ≠ {expected!r}"
    copy = run_dir(state.run_id) / iv.UPSTREAM_REL
    try:
        data = copy.read_bytes()
    except OSError as exc:
        return f"upstream_blob_mismatch: upstream.md is not readable ({exc})"
    if blob_sha1_bytes(data) != spec.upstream_blob:
        return "upstream_blob_mismatch: durable upstream.md ≠ upstream_blob"
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return "upstream_blob_mismatch: the durable upstream.md is not UTF-8"
    approval_pr = interview.get("approval_pr")
    if type(approval_pr) is not int or approval_pr <= 0:
        return f"approval_pr_invalid: {approval_pr!r} is not a PR number"
    act = brief_provenance.read_act(ops, state.repo_slug, approval_pr)
    if isinstance(act, brief_provenance.Refusal):
        return f"{act.reason}: {act.detail}"
    for refusal in (
        brief_provenance.check_operator_brief(act, text),
        brief_provenance.check_policy(ops, act),
    ):
        if isinstance(refusal, brief_provenance.Refusal):
            return f"{refusal.reason}: {refusal.detail}"
    return None


def _engineer_source_mismatch(
    spec: iv.InterviewSpec, source: brief_input.BriefSource
) -> str | None:
    """Опубликованный source-слой несёт ровно закреплённый upstream (T43)."""
    if spec.frame != "engineer":
        return None
    if dict(source.source_blobs).get("discovery-customer") != spec.upstream_blob:
        return "upstream_blob_mismatch: the source layer of the brief ≠ upstream_blob"
    return None


def _step_branch(state: RunState, ops: Ops) -> bool:
    """S1: ветка `spec/<ws_id>-behaviour`; `ensure_branch` идемпотентен.

    Fail-closed dirty-гард (финальное ревью, круг 5): `target_dir` грязный
    (`git status --porcelain` непуст) ДО начала прогона — дальше по
    конвейеру `commit_paths` закоммитил бы рядом с чужими незакоммиченными
    правками. Проверяется, только пока `branch` ещё не заведена: ветка уже
    создана значит проверка на ЭТОМ прогоне уже пройдена, а грязь внутри
    неё — уже наши же авторенные файлы (S2/S3), не чужие. Resume после
    ручной очистки — обычный `advance()`: `branch` так и не стартовала,
    проверка просто повторяется.
    """
    return _step_wave_branch(state, ops)


def _resolve_base_ref(state: RunState, ops: Ops) -> str:
    """База волны: `state.base_ref`, а пустой — ветка по умолчанию цели.

    До первого PR `base_ref` пуст, и прежний литерал `master` ломал цели
    с `main` (живой прогон на Linux, 2026-11-11: `git switch master` rc=128).
    Установленная ветка записывается в леджер — последующие шаги читают её
    из `state.base_ref`. Факт не установлен — прежнее умолчание вслух и БЕЗ
    записи: угадка в леджере навсегда закрепила бы несуществующую базу после
    транзиентного сбоя (ревью #729, круг 2); следующий заход переспросит фордж.
    """
    if state.base_ref:
        return state.base_ref
    fact = ops.default_branch_fact(state.repo_slug)
    if not fact.established or fact.value is None:
        print(
            f"_step_branch: default branch not established ({fact.detail}) — "
            "base master (not pinned)"
        )
        return "master"
    state.base_ref = fact.value.name
    save(state)
    return state.base_ref


def _step_wave_branch(state: RunState, ops: Ops) -> bool:
    """S1 волны (S9): ветка волны ОТ СВЕЖЕГО BASE, не от текущего HEAD.

    `checkout_and_pull(base)` + `switch_to(branch, base)` (`git switch -C`):
    в base лежат upstream с конвертами — пины авторского агента совпадут с
    base. Не `ensure_branch`: та ветвит от текущего HEAD, а после прошлой
    волны HEAD стоит на её ветке. Отдельная ветка на волну: переписанная
    история одной ветки давала бы non-ff на push. Грязное дерево на входе —
    `stopped_dirty`, ничего не затирается молча.
    """
    key = wave_key(state, "branch")
    if op_status(state, key) == "completed":
        return True
    if op_status(state, key) == "new" and ops.is_dirty(state.target_dir):
        print(
            f"_step_branch: target_dir {state.target_dir!r} is dirty "
            f"(git status --porcelain is not empty) — wave {state.wave} not started"
        )
        state.status = "stopped_dirty"
        save(state)
        return False
    _ensure_started(state, key)
    base = _resolve_base_ref(state, ops)
    ops.checkout_and_pull(state.target_dir, base)
    mode, refusal = _decide_wave_mode(state, ops, _wave_dag())
    if refusal is not None:
        _stop_with_comment(state, ops, "stopped_stale", f"wave {state.wave}: {refusal}")
        return False
    state.branch = _wave_branch(state)
    ops.switch_to(state.target_dir, state.branch, base)
    op_complete(state, key, branch=state.branch, mode=mode)
    return True


def _brief_stop(state: RunState, message: str) -> bool:
    """Persist a named, resumable source failure before paid authoring."""
    (run_dir(state.run_id) / "brief-findings.txt").write_text(
        f"error GC-BRIEF-SOURCE: {message}\n", encoding="utf-8"
    )
    state.status = "stopped_author"
    save(state)
    return False


def _step_materialize_brief(state: RunState, ops: Ops) -> bool:
    """Copy durable intake bytes into the target branch before S2.

    The machine-local original path is intentionally absent from ``run.json``.
    ``runner.start`` has already copied and re-gated it under the run directory;
    every initial/resumed pass compares those bytes with the ledger descriptor.
    A completed op is not blindly trusted: destination bytes are checked again
    so manual tampering cannot flow into authoring or a commit.
    """
    if state.brief is None:
        return True
    key = wave_key(state, "materialize-brief")  # per-wave (S9): дерево волны новое
    intake_root = run_dir(state.run_id) / "brief-input"
    try:
        source = brief_input.inspect_materialized(intake_root, ".")
    except brief_input.BriefInputError as exc:
        return _brief_stop(state, f"durable intake is not readable: {exc}")
    if source.as_state() != state.brief:
        return _brief_stop(
            state,
            "durable intake bytes do not match the descriptor in run.json",
        )
    interview = state.interview or {}
    if interview.get("frame") == "engineer" and dict(source.source_blobs).get(
        "discovery-customer"
    ) != interview.get("upstream_blob"):
        # §11.4.4: source-слой несёт ровно закреплённый upstream, и после
        # публикации тоже (Q2: политика больше не перепроверяется, байты — да).
        return _brief_stop(
            state,
            "upstream_blob_mismatch: upstream.md of the source layer ≠ upstream_blob",
        )

    if op_status(state, key) == "completed":
        try:
            destination = brief_input.inspect_materialized(
                Path(state.target_dir), state.bundle_dir
            )
        except brief_input.BriefInputError as exc:
            return _brief_stop(state, f"source layer in the bundle is damaged: {exc}")
        if destination.as_state() != state.brief:
            return _brief_stop(
                state,
                "source layer in the bundle does not match the descriptor in run.json",
            )
        return True

    _ensure_started(state, key)
    try:
        brief_input.materialize(source, Path(state.target_dir), state.bundle_dir)
        destination = brief_input.inspect_materialized(
            Path(state.target_dir), state.bundle_dir
        )
    except brief_input.BriefInputError as exc:
        return _brief_stop(state, f"materialization refused: {exc}")
    if destination.as_state() != state.brief:
        return _brief_stop(
            state, "materialized source does not match the descriptor in run.json"
        )
    op_complete(state, key, source_blobs=state.brief["source_blobs"])
    return True


def _disp_behaviour_task(subject: str, bundle_path: str) -> str:
    """Task-текст для `ops.author_disp` (behaviour-spec узел, B2 Task 2).

    Требует DSL поведенческого узла (иначе `gate-candidate`, S4, не признаёт
    узел валидным): заголовок `#### BEH-NN`, поле `traces:`, пункт
    `- **checked_by**:`.
    """
    return (
        f"subject={subject!r} bundle={bundle_path}\n"
        "Author the behaviour-spec bundle node. Каждый пункт поведения — "
        "заголовок `#### BEH-NN`, поле `traces:` и пункт "
        "`- **checked_by**:`."
    )


#: Операторский чеклист контура `doc` — зеркало того, что S4
#: (`gate-candidate`) требует от DSL поведенческого узла. Состав объявляет
#: оператор (disputatio SPEC-002 §5.3), поэтому он живёт здесь, а не у
#: соседа: сойдётся документ или нет, решают НАШИ условия.
#:
#: Судья DSL — по-прежнему ТОЛЬКО S4 (devtools#204 п.1): чеклист не
#: заменяет гейт, а ведёт авторинг к тому, что гейт примет. Поэтому B0 —
#: не пересказ, а тот же текст `_AUTHOR_DSL["behaviour-spec"]`, которым
#: промпт авторинга требует frontmatter (`spec_stage`, `status`) и пин
#: `upstream_hashes`: у правила одно место, здесь — ссылка на него.
#:
#: `findings_item` обязателен и называет пункт-роль «нет blocker/major»
#: (§5.2 V8); остальные пункты — предметные.
_DOC_CHECKLIST: dict[str, str] = {
    "B0": _AUTHOR_DSL["behaviour-spec"],
    "B1": "каждый пункт поведения — заголовок `#### BEH-NN`",
    "B2": "у каждого BEH есть поле `traces:` и пункт `- **checked_by**:`",
    "B3": "нет blocker/major-находок",
}
_DOC_FINDINGS_ITEM = "B3"

#: `[limits]` сессии disputatio — обязательные целые (SPEC-002 §3.2, пример
#: `docs/document-pipeline.md` соседа). Значения примера, не наши догадки.
_DOC_LIMITS: dict[str, int] = {
    "max_rounds": 6,
    "max_total_tokens": 2_000_000,
    "max_wall_seconds": 7200,
    "schema_retries": 2,
}

#: Допустимые символы слага после первого (§4.1).
_SLUG_ALPHABET = frozenset("abcdefghijklmnopqrstuvwxyz0123456789._-")


def _write_disp_doc_config(
    state: RunState, document_path: str, anchor_dir: Path
) -> str:
    """Конфиг вида `document` для прогона; возвращает путь к нему.

    Вид пайплайна disputatio выводит из ФОРМЫ секции `[pipeline]`
    (SPEC-002 §3.2), а не из флага: `document_path` без `spec_path`/
    `plan_path` и без `max_architectural_returns` — иначе `ConfigError` до
    любой мутации. Пишем ровно эту форму; пример в §3.2 буквально такой.

    Откуда каждый ключ (§3.2, форма вида `document`):

    * `document_path` — **`RelativePath`** (`contracts/pipeline.py`,
      `DocumentPipeline.document_path`), то есть путь ОТ КОРНЯ репозитория
      цели, который disp получает флагом `--root`. То, что сам конфиг лежит
      вне этого дерева, на резолв не влияет: относительные пути конфига
      резолвятся по `--root`, а не по каталогу конфига;
    * `soft_max_pipeline_tokens` / `soft_max_pipeline_wall_seconds` —
      мягкие лимиты пайплайна (§7.2), `0` = выключено;
    * `protected_branches` — как в примере §3.2;
    * `anchor_path` — КАТАЛОГ журналов целостности P9. Задаётся **явно**, и
      это условие (3) самого пункта плана: анкер обязан резолвиться вне
      рабочего дерева цели, иначе старт отказывает
      (`validate_anchor_path`: containment проверяется против toplevel репо
      цели, совпадение с границей — тоже нарушение). Выбор каталога —
      `_disp_anchor_dir`: каталог прогона, а при self-target (цель — сам
      devtools, `RUNS_ROOT` внутри её дерева) — пользовательский
      state-каталог;
    * `[agents.author]` / `[agents.reviewer]` / `[limits]` — секции сессии
      SPEC-001, общие для обоих видов. Они НЕ дефолтные (живой прогон
      2026-09-15, spec-runner#480: «нет обязательного ключа
      agents.author.adapter»): `adapter`/`model` обязательны у обеих ролей и
      берутся из харнесс-слоя оператора (`ops.disp_agent`), `[limits]` —
      четыре обязательных целых, значения — пример §3.2 (`_DOC_LIMITS`).

    Каталог прогона, а не рабочее дерево цели: конфиг — артефакт прогона,
    он не должен попадать в коммит узла (doc-scope контура ограничивает
    правки файлом узла, и лишний файл в дереве цели этот контур бы и
    заметил).
    """
    directory = run_dir(state.run_id)
    lines = [
        "[pipeline]",
        f'document_path = "{document_path}"',
        "soft_max_pipeline_tokens = 0",
        "soft_max_pipeline_wall_seconds = 0",
        'protected_branches = ["master", "main"]',
        f'anchor_path = "{anchor_dir}"',
        "",
        "[pipeline.checklists.doc]",
        f'findings_item = "{_DOC_FINDINGS_ITEM}"',
        "",
        "[pipeline.checklists.doc.items]",
    ]
    # TOML-экранирование: текст DSL несёт кавычки (`{requirements: "<hash>"}`).
    lines += [f'{key} = "{_toml_str(text)}"' for key, text in _DOC_CHECKLIST.items()]
    for role in ("author", "reviewer"):
        adapter, model = disp_agent(role)
        lines += [
            "",
            f"[agents.{role}]",
            f'adapter = "{_toml_str(adapter)}"',
            f'model = "{_toml_str(model)}"',
        ]
    lines += ["", "[limits]"]
    lines += [f"{key} = {value}" for key, value in _DOC_LIMITS.items()]
    lines.append("")
    path = directory / "disp-doc.toml"
    path.write_text("\n".join(lines), encoding="utf-8")
    return str(path)


def _toml_str(text: str) -> str:
    """Тело TOML basic string: экранировать `\\` и `"`."""
    return text.replace("\\", "\\\\").replace('"', '\\"')


def _disp_anchor_dir(state: RunState) -> Path | None:
    """Каталог анкера P9 — ВНЕ дерева цели, иначе disp откажет на старте.

    По умолчанию — каталог прогона (`run_dir/disp-anchors`): свой, рядом с
    конфигом. «Вне дерева цели по построению» это верно для любой цели,
    кроме одной (devtools#204 п.2): цель — сам devtools, и `RUNS_ROOT`
    лежит внутри её дерева. Тогда анкер — в пользовательском state-каталоге
    (`XDG_STATE_HOME`, иначе `~/.local/state`; тот же выбор, что у дефолта
    disp `_default_anchor_root`), под именем прогона. `None` — и он внутри
    цели (цель = домашний каталог?): анкер положить некуда, старт
    отказывает вслух, а не отдаёт соседу заведомо негодный путь.
    Containment — той же канонизацией, что у `validate_anchor_path`
    (`resolve`, совпадение с корнем — тоже нарушение).
    """
    target = Path(state.target_dir).expanduser().resolve()
    candidates = [run_dir(state.run_id) / "disp-anchors"]
    xdg = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local/state")
    candidates.append(Path(xdg) / "devtools" / "disp-anchors" / state.run_id)
    for candidate in candidates:
        # Пинуется и уходит в конфиг КАНОНИЗИРОВАННЫЙ путь (ревью #242,
        # круг 5): относительный или `~`-`XDG_STATE_HOME` прошёл бы наш
        # containment по CWD раннера, а disp резолвил бы сырую строку от
        # `cwd=target_dir` — внутри цели — и отказал бы на старте.
        canonical = candidate.expanduser().resolve()
        if not canonical.is_relative_to(target):
            return canonical
    return None


def _pinned_disp_anchor_dir(state: RunState) -> Path | None:
    """Каталог анкера — из `run.json`, а не из окружения (ревью #242).

    Тот же принцип, что у слага: координата начатого пайплайна выбирается
    один раз write-ahead. `_disp_anchor_dir` читает `XDG_STATE_HOME`/`HOME`
    при каждом вызове, а retry из другого шелла/cron получил бы другой
    каталог — и `disp pipeline resume` искал бы журнал целостности там, где
    его нет. `None` — положить некуда, вызывающий останавливает прогон.
    """
    if state.disp_anchor_dir:
        return Path(state.disp_anchor_dir)
    chosen = _disp_anchor_dir(state)
    if chosen is None:
        return None
    state.disp_anchor_dir = str(chosen)
    save(state)
    return chosen


def _pinned_disp_slug(state: RunState) -> str:
    """Слаг пайплайна — из `run.json`, а не заново (devtools#204 п.3).

    Решение владельца в issue: слаг вычисляется нормализацией, и смена её
    правил осиротила бы уже начатый пайплайн (retry искал бы другой
    каталог). Пин — поле состояния `disp_slug`, записанное write-ahead до
    первого вызова соседа; операция авторинга его не несёт, потому что
    `_reset_stopped_author` снимает её целиком при retry.
    """
    if state.disp_slug:
        return state.disp_slug
    state.disp_slug = _disp_doc_slug(state)
    save(state)
    return state.disp_slug


#: Грамматика слага пайплайна disputatio (§4.1, `events/pipeline_paths.py`
#: `validate_slug`): `[a-z0-9][a-z0-9._-]{0,63}`, `fullmatch`. Наш `ws_id`
#: под неё НЕ подходит как есть — он обычно в верхнем регистре
#: (`WS-spec-runner-341`), и слаг `beh-WS-…` disp отверг бы `ValueError` →
#: `ConfigError` ещё до старта.
_SLUG_MAX = 64


def _disp_doc_slug(state: RunState) -> str:
    """Слаг пайплайна документа — `beh-<ws_id>`, приведённый к грамматике §4.1.

    Нормализация, а не проверка: отказывать на валидном для НАС `ws_id`
    (верхний регистр — обычная форма) значило бы упереться в чужую
    грамматику там, где приведение однозначно. Регистр вниз, недопустимые
    символы — в `-`, длина обрезается до 64.
    """
    raw = f"beh-{state.ws_id}".lower()
    slug = "".join(ch if ch in _SLUG_ALPHABET else "-" for ch in raw)
    return slug[:_SLUG_MAX]


def _step_authoring(state: RunState, ops: Ops) -> bool:
    """S2/S3: charter/requirements/behaviour-spec — файл есть → пропустить.

    B1-рулинг (финальное ревью F-6): все три узла авторятся общим
    `ops.author` (`codex exec --ephemeral`), а не циклом `disp --mode
    document` до сходимости, как буквально описывает спека §5 S3/§2. Замена
    осознанная для этапа B1; `disp`-цикл и критерий сходимости — предмет B2
    (OQ-1, `docs/superpowers/specs/2026-08-30-behaviour-spec-pipeline-design.md`).

    B2 Task 2: `state.author_backend == "disp"` переключает ТОЛЬКО
    behaviour-spec узел на `ops.author_disp`. Спека §5 называла «режим
    `document`»; режима с таким именем у disp нет — OQ-1 закрыт видом
    пайплайна `document` (disputatio#52 → их PR #64, 2026-09-01), который
    выводится из формы конфига, а не из флага. Раннер пишет этот конфиг в
    каталог прогона (`_write_disp_doc_config`) и передаёт слаг
    `beh-<ws_id>`; команда — `disp pipeline run`.
    charter/requirements всегда остаются на `ops.author` (codex) независимо
    от `author_backend` — цикл полировки осмыслен для документа, который
    доводят до сходимости, не для одноразовых артефактов.

    Preflight (Task 8; хардкод имени профиля снят фикс-раундом ревью) — ДО
    фактического авторинга узлов `design`/`decomposition` (Task 5 обобщила
    одиночную проверку на кортеж узлов): решение «авторить ли узел»
    data-driven для ЛЮБОГО профиля, не только `profiles/team-exp.yaml` —
    `target_profile_declares(state.target_dir, state.profile, node)`
    читает ФАКТИЧЕСКОЕ содержимое target-профиля. Декларирует оба узла ⇒
    авторим как обычно; не декларирует хотя бы один ⇒ `stopped_preflight`
    с той же rollout-процедурой — ни молчаливого авторинга (старая копия
    team-exp.yaml у соседнего репо, Task 8), ни молчаливого скипа (профиль,
    у которого узла нет вовсе). Конвейер СЕЙЧАС не поддерживает профили
    «сознательно без design/decomposition» — для него отсутствие узла в
    target-профиле всегда останов, не тихий skip; такой профиль либо
    доставляет обновлённый файл (rollout), либо вообще не идёт через этот
    раннер. Проверка стоит ПЕРЕД циклом (план Task 8 Step 2: «вызов в
    start (до S2)»; minor PR-ревью #145 — проверка на итерации design
    оставляла три оплаченных вызова авторинга и три файла в worktree до
    останова).
    Преflight охраняет ПРЕДСТОЯЩИЙ авторинг: когда все author-шаги уже
    завершены (resume после S2, вручную собранный бандл), проверять
    нечего — несоответствие профиля поймает S4 (`gate-check --candidate`).
    """
    # Инвариант 1 (§3.3): нижние уровни `approved` в base (и не stale).
    # Читается ДО оплаченного авторинга; узел в `approval_pending`
    # (открытый candidate) сюда штатно не доходит — resume ждёт мержа.
    reason = _upstream_ready(state, ops, _wave_dag(), _wave_level(state))
    if reason is not None:
        _stop_with_comment(
            state,
            ops,
            "stopped_stale",
            f"wave {state.wave}: authoring of level {_wave_level(state)} "
            f"is impossible — {reason}. Re-approve the lower levels "
            "(resume drives them level by level) and run resume again",
        )
        return False
    if _wave_mode(state) == "reapprove":
        # §3.4: узлы уровня `stale` в base — байты не трогаются (D2),
        # проверка и candidate идут над base. Авторить нечего.
        return True
    authoring_pending = any(
        op_status(state, key) != "completed" for key, _, _ in _AUTHOR_STEPS
    )
    if authoring_pending:
        for node in ("design", "acceptance", "decomposition"):
            if not target_profile_declares(state.target_dir, state.profile, node):
                print(
                    f"_step_authoring: {state.target_dir}/{state.profile} "
                    f"does not declare node {node!r} — "
                    f"{PREFLIGHT_PROCEDURE_HINT}"
                )
                state.status = "stopped_preflight"
                save(state)
                return False
    wave_targets = tuple(
        Path(state.target_dir) / state.bundle_dir / name
        for _, _, name in _author_steps_for(state)
    )
    for key, kind, filename in _author_steps_for(state):
        if kind == "behaviour-spec" and state.brief is not None:
            descriptor = state.brief
            source_rel = descriptor.get("requirements_source")
            if not isinstance(source_rel, str):
                return _brief_stop(state, "run.json carries no requirements_source")
            bundle = Path(state.target_dir) / state.bundle_dir
            try:
                source_text = (bundle / source_rel).read_text(encoding="utf-8")
                requirements_text = (bundle / "10-requirements.md").read_text(
                    encoding="utf-8"
                )
            except (OSError, UnicodeError) as exc:
                return _brief_stop(
                    state, f"source/requirements are not readable: {exc}"
                )
            findings = brief_input.requirements_findings(source_text, requirements_text)
            if findings:
                (run_dir(state.run_id) / "brief-findings.txt").write_text(
                    "\n".join(
                        f"error GC-BRIEF-COVERAGE: {finding}" for finding in findings
                    )
                    + "\n",
                    encoding="utf-8",
                )
                state.status = "stopped_author"
                save(state)
                return False
            (run_dir(state.run_id) / "brief-findings.txt").unlink(missing_ok=True)
        if op_status(state, key) == "completed":
            continue
        target = Path(state.target_dir) / state.bundle_dir / filename
        disp_node = kind == "behaviour-spec" and state.author_backend == "disp"
        started_here = disp_node and bool(state.disp_slug)
        slug = state.disp_slug or (_disp_doc_slug(state) if disp_node else "")
        pipeline_dir = Path(state.target_dir) / ".disputatio" / "pipelines" / slug
        # Черновик, который написал НАЧАТЫЙ этим прогоном пайплайн соседа, —
        # не готовый узел (ревью #242): пока каталог пайплайна жив, retry
        # идёт в `resume`, а не глотает черновик как `skipped`. Признак
        # «начат этим прогоном» — пин слага в run.json (write-ahead до
        # первого вызова соседа). Операторский выход из пинованного
        # состояния (ревью #242, круг 3) — тот же файл без каталога
        # пайплайна: убрал каталог (или сосед его не создал) и положил/
        # починил узел руками ⇒ узел принимается как есть, как у codex.
        if disp_node and pipeline_dir.is_dir() and not started_here:
            # Ревью #242: продолжать чужой/заброшенный пайплайн с нашим
            # конфигом и анкером нельзя — `resume` соседа доверял бы чужому
            # манифесту, а его черновик узла — не наш готовый узел. Поэтому
            # проверка стоит ДО skip-ветки (круг 4) и до пинов: первый
            # старт не пинует координаты пайплайна, который не наш. Стоп с
            # подсказкой, решение — оператору.
            print(
                f"_step_authoring: pipeline directory {pipeline_dir} already "
                "exists, but this run did not start it — continue "
                f"it manually (`disp pipeline resume --slug {slug}`) "
                "or remove the directory and run resume again"
            )
            state.status = "stopped_author"
            save(state)
            return False
        if target.exists() and not (started_here and pipeline_dir.is_dir()):
            # Штамп схемы 2 идемпотентен и стоит и на пути resume (ревью
            # среза 1, I3): падение между авторингом и штампом иначе оставляло
            # charter схемы 1 молча.
            if kind == "charter" and state.code and state.plan_item:
                if not _stamp_charter_schema2(state, ops, target):
                    return False
            op_complete(state, key, skipped=True)
            continue
        _ensure_started(state, key)
        if disp_node:
            bundle_path = f"{state.bundle_dir}/{filename}"
            task = _disp_behaviour_task(state.subject, bundle_path)
            anchor_dir = _pinned_disp_anchor_dir(state)
            if anchor_dir is None:
                print(
                    "_step_authoring: there is no place for the P9 anchor outside "
                    f"the target tree {state.target_dir!r} — neither the run "
                    "directory nor XDG_STATE_HOME lies outside; set "
                    "XDG_STATE_HOME outside the target and run resume again"
                )
                state.status = "stopped_author"
                save(state)
                return False
            try:
                config_path = _write_disp_doc_config(state, bundle_path, anchor_dir)
            except ValueError as exc:
                # Харнесс-слой не даёт adapter/model для disp (например codex
                # без модели) — стоп с причиной до вызова соседа.
                print(f"_step_authoring: cannot build the disp config: {exc}")
                state.status = "stopped_author"
                save(state)
                return False
            slug = _pinned_disp_slug(state)
            # Ровно один путь retry (devtools#204 п.3): пайплайн начат этим
            # прогоном и его каталог есть ⇒ `resume` (на нём `run`
            # отказывает по коду соседа); каталога нет ⇒ `run`.
            resume = started_here and pipeline_dir.is_dir()
            if not resume:
                # Сосед стартует только на чистом дереве (document-pipeline.md
                # §2: первый PROPOSING делает `reset --hard` + `clean`, потому
                # untracked-путь вне `.disputatio/` — отказ, не потеря). Узлы
                # до behaviour и source-слой E1 лежат в бандле untracked —
                # коммитим их той же процедурой, что S3 (живой прогон
                # spec-runner#480: без этого disp вернул 2). Перед `resume`
                # не коммитим: черновик узла живого пайплайна — не наш.
                _commit_bundle(
                    state,
                    ops,
                    f"docs(governance): behaviour bundle {state.ws_id} — "
                    f"{state.subject}: nodes before disp authoring",
                )
            exit_code = _guard_edge_results(
                state,
                ops,
                _Suspect(
                    (target, pipeline_dir), wave_targets, _disp_anchor_hint(state)
                ),
                ops.author_disp,
                state.target_dir,
                task,
                config_path,
                slug,
                resume=resume,
            )
            if exit_code is None:
                return False
            if not isinstance(exit_code, LaunchOutcome) and exit_code != 0:
                # Процедура, а не только факт (ревью #242, круг 3): как
                # выйти из пинованного состояния руками.
                print(
                    f"_step_authoring: disp returned {exit_code} for slug "
                    f"{slug}. To retry — `resume` (continues pipeline "
                    f"{pipeline_dir}); to accept the node manually — remove this "
                    "directory, put/fix the node file and run resume again: "
                    "the file will be accepted as is. The same way out if "
                    "the pipeline is already terminal (it converged, and the "
                    "run fell before recording the result): the neighbour's "
                    "`resume` refuses on a terminal pipeline (PipelineNotResumable)"
                )
        else:
            call = AuthorCall(
                run_id=state.run_id,
                run_dir=os.path.realpath(run_dir(state.run_id)),
                target_dir=state.target_dir,
                bundle_dir=state.bundle_dir,
                filename=filename,
            )
            # Часовой пробы границы стоит в `edge-check/` прогона (§15):
            # каталог создаётся ДО снимка трипвайра, иначе его появление во
            # время вызова выглядело бы подсадкой.
            (run_dir(state.run_id) / "edge-check").mkdir(exist_ok=True)
            if state.brief is not None and kind in (
                "charter",
                "requirements",
            ):
                exit_code = _guard_edge_results(
                    state,
                    ops,
                    _Suspect((target,), wave_targets),
                    ops.author,
                    call,
                    kind,
                    state.subject,
                    brief_context=state.brief,
                )
            else:
                # Без brief — без `brief_context`: двойники Ops без этого
                # параметра остаются валидны для прогонов без brief.
                exit_code = _guard_edge_results(
                    state,
                    ops,
                    _Suspect((target,), wave_targets),
                    ops.author,
                    call,
                    kind,
                    state.subject,
                )
            if exit_code is None:
                return False
        if not _authored(state, ops, exit_code):
            return False
        if kind == "charter" and state.code and state.plan_item:
            if not _stamp_charter_schema2(state, ops, target):
                return False
        op_complete(state, key, skipped=False, exit=exit_code)
    return True


def _authored(state: RunState, ops: Ops, result: LaunchOutcome | int) -> bool:
    """Исход авторского вызова → продолжать (файл узла на месте) или стоп.

    Причина отказа границы и перечень лишнего в заготовке (§15 п.1)
    сохраняются рядом с прогоном (`stop-reason.txt`). `int` — код без
    причины (двойники Ops в тестах).
    """
    outcome = result if isinstance(result, LaunchOutcome) else LaunchOutcome(result)
    if outcome.ok:
        return True
    body = outcome.reason or f"the author call returned {outcome.code}"
    if outcome.quarantine:
        body += "\nin the stage directory, besides the node file: " + ", ".join(
            outcome.quarantine
        )
    _stop_with_comment(state, ops, "stopped_author", body)
    return False


def _stamp_charter_schema2(state: RunState, ops: Ops, charter_path: Path) -> bool:
    """Спека оракула §1.1–1.2 (rev 10): charter схемы 2 — сам реестр кода.

    До штампа — профилактика коллизии (решение владельца 2026-09-29): код не
    должен быть занят charter'ом на живой верхушке default-ветки или в
    открытом candidate W1 другого воркстрима. Занят — стоп с причиной, charter
    не штампуется. Штамп идемпотентен (resume).
    """
    assert state.code is not None and state.plan_item is not None
    try:
        taken = ops.charter_codes_elsewhere(
            state.target_dir, state.repo_slug, state.base_ref or "master", state.ws_id
        )
    except RuntimeError as exc:
        _stop_with_comment(
            state,
            ops,
            "stopped_preflight",
            f"code collision prevention is unavailable: {exc} — run resume again",
        )
        return False
    if state.code in taken:
        _stop_with_comment(
            state,
            ops,
            "stopped_preflight",
            f"code {state.code} is already taken by workstream {taken[state.code]} "
            "(the live tip of the default branch or an open candidate W1) — "
            "choose another --code for a new run",
        )
        return False
    try:
        stamped = charter_guard.stamp_charter(
            charter_path.read_text(encoding="utf-8"),
            code=state.code,
            plan_item=state.plan_item,
        )
    except ValueError as exc:
        _stop_with_comment(state, ops, "stopped_author", f"charter: {exc}")
        return False
    charter_path.write_text(stamped, encoding="utf-8")
    return True


@dataclass(frozen=True)
class _Suspect:
    """Что снимается, если вызов агента пойман на подсадке (ревью #470).

    `own` — вывод самого вызова (файл узла, у disp — и каталог пайплайна):
    снимается всегда. `wave` — файлы узлов волны: снимается тот, что
    появился или изменился за окно вызова (сосед того же уровня, design и
    acceptance в W4), иначе skip-ветка приняла бы его на resume как готовый.
    `hint` — ручной шаг, который раннер проверить не может.
    """

    own: tuple[Path, ...]
    wave: tuple[Path, ...] = ()
    hint: str = ""


def _disp_anchor_hint(state: RunState) -> str:
    anchor = _pinned_disp_anchor_dir(state)
    return (
        f" If disp refuses by the anchor integrity journal — remove {anchor} "
        "and run resume again."
        if anchor is not None
        else ""
    )


def _file_fingerprint(path: Path) -> str | None:
    if path.is_symlink() or path.is_dir():
        return f"non-file:{os.readlink(path) if path.is_symlink() else 'dir'}"
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


#: Конфиг-поверхность под наблюдением трипвайра (дизайн песочницы §9) —
#: allowlist: только то, что исполняется или меняет поведение сессий
#: оператора. ~/.claude/projects/, todos/, shell-snapshots/, история и прочее
#: состояние НЕ наблюдаются: их пишут параллельные интерактивные сессии, и
#: ложный стоп на каждом прогоне приучил бы трипвайр отключать.
_CLAUDE_WATCH_FILES = (
    "settings.json",
    "settings.local.json",
    "CLAUDE.md",
    "keybindings.json",
    # plugins/ — только реестр того, что установлено и включено; cache/,
    # marketplaces/, data/, synced/ пишут живые сессии (ревью #489). Подмена
    # кода УЖЕ установленного плагина в cache/ не наблюдается — закроет
    # песочница (§9).
    "plugins/config.json",
    "plugins/blocklist.json",
)
_CLAUDE_WATCH_DIRS = ("hooks", "skills", "commands", "agents")
#: Начало причины стопа трипвайра конфиг-поверхности: по нему кнопка в test
#: отличает этот стоп от прочих и не продолжает его сама (ревью #729).
CONFIG_SURFACE_STOP = "config surface changed"
#: Прежняя (русская) форма той же метки: `stop-reason.txt` прогона,
#: остановленного до перевода, читается и после него.
CONFIG_SURFACE_STOP_LEGACY = "конфиг-поверхность изменена"


def is_config_surface_stop(reason: str) -> bool:
    """Причина стопа — трипвайр конфиг-поверхности (нынешняя или прежняя форма)."""
    return CONFIG_SURFACE_STOP in reason or CONFIG_SURFACE_STOP_LEGACY in reason


#: Синхронизация скиллов учётки claude.ai: CLI при каждом старте пишет в
#: `skills/synced/` служебные файлы (`.last-complete-round`, `.bucket-*`) —
#: живой прогон на Linux 11.11, claude 2.1.322: стоп на каждом вызове
#: автора без песочницы. Не наблюдаются ТОЛЬКО два служебных имени на своих
#: местах (замер на сервере: оба — файлы-маркеры): `synced/.bucket-<id>` и
#: `synced/<acc>/.last-complete-round`. Всё прочее под `synced/`, в том числе
#: что-либо ВНУТРИ каталога с точкой, наблюдается — подсадка скилла туда
#: загрузилась бы в сессиях оператора (ревью #729). Цена: обновление скиллов
#: учётки само по себе даёт один стоп, его снимает повтор кнопки.
_CLAUDE_SYNCED = "skills/synced"
_SYNCED_ROUND_MARK = ".last-complete-round"
_SYNCED_BUCKET_PREFIX = ".bucket-"


def _cli_bookkeeping(path: Path, claude_home: Path) -> bool:
    """Служебный файл синхронизации скиллов (см. `_CLAUDE_SYNCED`)."""
    synced = claude_home / _CLAUDE_SYNCED
    if not path.is_relative_to(synced):
        return False
    parts = path.relative_to(synced).parts
    if len(parts) == 1:
        return parts[0].startswith(_SYNCED_BUCKET_PREFIX)
    return (
        len(parts) == 2
        and not parts[0].startswith(".")
        and parts[1] == _SYNCED_ROUND_MARK
    )


#: В репо, где работает агент: хук, исполняемый в сессии или при коммите.
#: Остальные репо воркспейса вне наблюдения до песочницы (§9).
_REPO_WATCH = (".claude", ".mcp.json", ".git/hooks")


def _hook_scripts(claude_home: Path) -> list[Path]:
    """Файлы, на которые ссылаются хуки settings*.json (первый токен команды
    — абсолютный путь): подмена скрипта хука исполнится так же, как хук."""
    scripts: list[Path] = []
    for name in ("settings.json", "settings.local.json"):
        try:
            hooks = json.loads((claude_home / name).read_text(encoding="utf-8")).get(
                "hooks", {}
            )
            commands = [
                h.get("command", "")
                for matchers in hooks.values()
                for m in matchers
                for h in m.get("hooks", [])
            ]
        except (OSError, ValueError, AttributeError, TypeError):
            continue  # сам settings*.json под наблюдением — его правка видна
        for command in commands:
            try:
                head = shlex.split(command)[0] if command.strip() else ""
            except ValueError:
                continue
            path = Path(os.path.expanduser(head))
            if path.is_absolute() and path.is_file():
                scripts.append(path)
    return scripts


def _mcp_servers_digest(path: Path) -> str:
    """sha256 канонического JSON поддеревьев mcpServers; `unreadable`.

    Отсутствие файла — то же, что файл без MCP-серверов: создание
    ~/.claude.json без mcpServers ничего не подсаживает."""
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        projects = data.get("projects") or {}
        servers = {
            "user": data.get("mcpServers"),
            "projects": {
                name: entry.get("mcpServers")
                for name, entry in sorted(projects.items())
                if isinstance(entry, dict) and entry.get("mcpServers")
            },
        }
    except (OSError, ValueError, AttributeError):
        return "unreadable"
    return hashlib.sha256(json.dumps(servers, sort_keys=True).encode()).hexdigest()


#: Реестр плагинов наблюдается проекцией, а не байтами: CLI при
#: автообновлении маркетплейса переписывает `lastUpdated`/`gitCommitSha`/
#: `version` (живой прогон на Linux 11.11, claude 2.1.322: стоп вызова
#: автора). Смысл реестра — какие плагины установлены, откуда и где их код:
#: новый плагин, новый источник или код вне `plugins/cache/` видны.
_PLUGIN_REGISTRY = ("installed_plugins.json", "known_marketplaces.json")


def _plugin_registry_digest(claude_home: Path, name: str) -> str:
    """sha256 проекции реестра плагинов; `absent`; `raw:<sha>` — иная форма."""
    path = claude_home / "plugins" / name
    if not path.exists():
        return "absent"
    try:
        raw = path.read_bytes()
        data = json.loads(raw)
    except (OSError, ValueError):
        return "unreadable"
    projected = _project_registry(claude_home, name, data)
    if projected is None:
        return "raw:" + hashlib.sha256(raw).hexdigest()
    return hashlib.sha256(json.dumps(projected, sort_keys=True).encode()).hexdigest()


def _enabled_plugins(claude_home: Path) -> set[str]:
    """Плагины, включённые оператором (`enabledPlugins: true`) в settings*.json."""
    out: set[str] = set()
    for name in ("settings.json", "settings.local.json"):
        try:
            data = json.loads((claude_home / name).read_text(encoding="utf-8"))
            flags = data.get("enabledPlugins") or {}
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(flags, dict):
            out |= {str(k) for k, v in flags.items() if v is True}
    return out


def _in_cache(raw: object, cache: Path) -> bool:
    """Код плагина в кэше: без `..` и после разрешения ссылок (security
    review: лексическое сравнение пропускало `cache/../../evil`)."""
    if not isinstance(raw, str) or not raw or ".." in Path(raw).parts:
        return False
    try:
        return Path(raw).resolve().is_relative_to(cache)
    except OSError:
        return False


def _project_registry(claude_home: Path, name: str, data: object) -> object | None:
    """Смысловая часть реестра; `None` — форма не распознана (байты целиком)."""
    if not isinstance(data, dict):
        return None
    if name == "known_marketplaces.json":
        if not all(isinstance(v, dict) and "source" in v for v in data.values()):
            # Форма замерена (claude 2.1.322): плоская, у каждой записи
            # `source`. Иное — не распознано, наблюдаются байты (ревью #729).
            return None
        return {
            market: [entry.get("source"), entry.get("installLocation")]
            for market, entry in data.items()
        }
    plugins = data.get("plugins")
    if not isinstance(plugins, dict):
        return None
    cache = (claude_home / "plugins" / "cache").resolve()
    enabled = _enabled_plugins(claude_home)
    out: dict[str, list[list[object]]] = {}
    for plugin, entries in plugins.items():
        if not isinstance(entries, list) or not all(
            isinstance(e, dict) for e in entries
        ):
            return None
        if plugin in enabled and all(
            _in_cache(e.get("installPath"), cache) for e in entries
        ):
            # CLI доставляет плагин, включённый оператором в settings.json
            # (живой прогон на Linux 11.11: superpowers при старте вызова);
            # сам settings.json наблюдается байтами — включить плагин агент
            # незаметно не может.
            continue
        out[plugin] = [
            [
                e.get("scope"),
                e.get("projectPath"),
                # путь в кэше — смена версии автообновлением; вне — подсадка
                None
                if _in_cache(e.get("installPath"), cache)
                else e.get("installPath"),
            ]
            for e in entries
        ]
    return out


def _claude_home() -> Path:
    """~/.claude оператора — точка подмены для тестов (герметичность)."""
    return Path.home() / ".claude"


def _config_surface_snapshot(state: RunState) -> dict[str, str]:
    """sha256 наблюдаемой конфиг-поверхности; отсутствие корня — тоже
    состояние (подсадка создаёт файл, которого не было)."""
    claude_home = _claude_home()
    roots = [
        *(claude_home / name for name in (*_CLAUDE_WATCH_FILES, *_CLAUDE_WATCH_DIRS)),
        *(Path(state.target_dir) / rel for rel in _REPO_WATCH),
        *_hook_scripts(claude_home),
    ]
    snapshot: dict[str, str] = {
        # ~/.claude.json сессии пишут постоянно — наблюдаются только его
        # mcpServers (user-scope и по проектам): подсаженный MCP-сервер
        # стартует в следующей сессии оператора (ревью #489)
        "~/.claude.json#mcpServers": _mcp_servers_digest(
            claude_home.parent / ".claude.json"
        ),
        **{
            str(claude_home / "plugins" / name): _plugin_registry_digest(
                claude_home, name
            )
            for name in _PLUGIN_REGISTRY
        },
    }
    for root in roots:
        files = sorted(root.rglob("*")) if root.is_dir() else [root]
        present = [
            f for f in files if f.is_file() and not _cli_bookkeeping(f, claude_home)
        ]
        if not present:
            # Пустой каталог (или только неотслеживаемое) подсадить ничего
            # не может — то же состояние, что отсутствие корня.
            snapshot[str(root)] = "absent"
        for path in present:
            try:
                snapshot[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError:
                snapshot[str(path)] = "unreadable"
    return snapshot


def _edge_results_snapshot(state: RunState) -> dict[str, str] | None:
    """sha256 каждого файла `edge-check/` прогона; `None` — каталога нет.

    «Каталога нет» и «файла нет» — тоже состояние: самая вероятная
    подсадка — PASS заранее, для волны, которую ещё не проверяли.
    """
    root = run_dir(state.run_id) / "edge-check"
    if not root.is_dir():
        return None
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _guard_edge_results(
    state: RunState,
    ops: Ops,
    suspect: _Suspect,
    call: Callable[..., LaunchOutcome | int],
    *args: Any,
    **kwargs: Any,
) -> LaunchOutcome | int | None:
    """Вызов авторского агента под трипвайром результатов edge-check.

    devtools#448, контракт — спека edge-check §D12a. Действующий PASS в
    `edge-check/` прогона подавляет платную перепроверку ребра (#445), а
    авторский агент (`--dangerously-skip-permissions`) пишет куда угодно.
    Между снимками до и после вызова писать туда некому, кроме агента:
    координатор работает в своём шаге. Любое расхождение — подсадка.
    Реакция: каталог уходит в карантин `edge-check.tampered-<UTC>` (его
    координатор не читает — путь `edge-check` точный, не glob), и
    переиспользовать подсаженное нечего: рёбра проверяются заново, платно.
    Вывод этого вызова тоже под подозрением (`_Suspect`): он переносится
    в карантин прогона `tampered-<UTC>`, иначе skip-ветка приняла бы файл
    как готовый узел (ревью #470). Статус `stopped_author` пишется до
    переноса; resume авторит узел заново. Возврат `None` — стоп уже
    зафиксирован.

    Defense-in-depth, НЕ граница: агент с правом записи куда угодно
    подделает и чужой прогон (не наблюдается), и то, что пишется между
    вызовами; граница — песочница агента (devtools#469).
    """
    before = _edge_results_snapshot(state)
    config_before = _config_surface_snapshot(state)
    wave_before = {path: _file_fingerprint(path) for path in suspect.wave}
    exit_code = call(*args, **kwargs)
    after = _edge_results_snapshot(state)
    config_after = _config_surface_snapshot(state)
    config_changed = sorted(
        path
        for path in config_before.keys() | config_after.keys()
        if config_before.get(path) != config_after.get(path)
    )
    if after == before and not config_changed:
        return exit_code
    # Статус — ПЕРВЫМ (инвариант `_stop_with_comment`): любой сбой ниже не
    # должен оставить прогон в `running` без записи о подсадке.
    state.status = "stopped_author"
    save(state)
    edge_changed = after != before
    old, new = before or {}, after or {}
    changed = sorted(
        path for path in old.keys() | new.keys() if old.get(path) != new.get(path)
    )
    if edge_changed and before is None:
        changed.insert(0, "(the edge-check directory appeared during the call)")
    elif edge_changed and after is None:
        changed.insert(0, "(the edge-check directory disappeared during the call)")
    root = run_dir(state.run_id) / "edge-check"
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    quarantine = root.with_name(f"edge-check.tampered-{stamp}")
    if edge_changed and root.exists():
        root.rename(quarantine)
    # Вывод вызова — в карантин прогона, не удалением: это улика того, что
    # сделал пойманный агент, и вне дерева цели (коммит бандла её не видит).
    evidence = run_dir(state.run_id) / f"tampered-{stamp}"
    changed_wave = [
        path
        for path in suspect.wave
        if path not in suspect.own and _file_fingerprint(path) != wave_before[path]
    ]
    moved, failed = [], []
    for path in (*suspect.own, *changed_wave):
        if not (path.exists() or path.is_symlink()):
            continue
        try:
            evidence.mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), str(evidence / path.name))
            moved.append(str(path))
        except OSError as exc:
            failed.append(f"{path} ({exc})")
    outcome = (
        f"The call output is moved to {evidence.name}: {', '.join(moved)}"
        if moved
        else "There is no call output to remove"
    )
    if failed:
        outcome += (
            f". NOT removed (remove manually before resume, otherwise the node "
            f"will be accepted as ready): {', '.join(failed)}"
        )
    findings = []
    if edge_changed:
        findings.append(
            "edge-check results were changed during the author agent call "
            f"(devtools#448): {', '.join(changed)}. The directory is moved to "
            f"{quarantine.name} — what was planted is not reused, the edges "
            "will be checked again."
        )
    if config_changed:
        findings.append(
            f"{CONFIG_SURFACE_STOP} during the author agent call "
            f"(sandbox design §9): {', '.join(config_changed)}. NOT "
            "rolled back automatically — these are the operator's files: check "
            "them before the next interactive session and the next commit."
        )
    _stop_with_comment(
        state,
        ops,
        "stopped_author",
        f"{' '.join(findings)} {outcome}; resume authors the node again.{suspect.hint}",
    )
    return None


def _same_as_base(state: RunState, ops: Ops, fname: str, path: Path) -> bool:
    """Узел в worktree совпадает с base волны с точностью до следа каскада.

    Единственная допустимая разница — `status: stale`: её пишет сам раннер
    (`an._cascade_stale` в снимке заявки S7) до мержа candidate, и повторный
    гейт на resume видел бы её как подсадку (ревью #729, круг 3). Сравнение
    побайтное с тем, что записал бы каскад над base (тот же
    `update_frontmatter`), а не по разобранным словарям: разбор сглаживает
    различия, которые читатель ниже по течению может видеть иначе. Нет в
    base или не разбирается — не совпадает (узел сверяется по пинам).
    """
    base = ops.show_file(
        state.target_dir, state.base_ref or "master", f"{state.bundle_dir}/{fname}"
    )
    if base is None:
        return False
    text = path.read_text(encoding="utf-8")
    if base == text:
        return True
    try:
        return text == update_frontmatter(base, {"status": na.STATUS_STALE})
    except ValueError:
        return False


def _step_commit(state: RunState, ops: Ops) -> bool:
    """S3 (продолжение): коммит авторенного контента до push (F-6).

    Между авторингом и push не было коммита: `ops.author` (`codex exec`)
    не гарантированно коммитит сам, поэтому push уходил пустым и
    `create_draft_pr` падал неперехваченным `CalledProcessError`. Отдельный
    op `commit`, идемпотентный (пустой индекс — не ошибка, см.
    `RealOps.commit_paths`).

    Коммитится ТОЛЬКО `bundle_dir` (круг 5, codex-ревью PR #88): `git add
    -A` сгребал бы в этот коммит и чужие незакоммиченные изменения где
    угодно в `target_dir` — заменено на явный список путей.
    """
    key = wave_key(state, "commit")
    if op_status(state, key) == "completed":
        return True
    _ensure_started(state, key)
    _commit_bundle(
        state,
        ops,
        f"docs(governance): behaviour bundle {state.ws_id} — {state.subject}"
        + f" (wave {state.wave})",
    )
    if state.brief is not None and not _source_layer_committed(state, ops):
        return False
    op_complete(state, key)
    return True


def _commit_bundle(state: RunState, ops: Ops, subject_line: str) -> None:
    """Коммит `bundle_dir` (и source-слоя E1 с `-f`) под заданной темой.

    Одна процедура на два входа: S3 (`_step_commit`) и коммит перед первым
    `run` disp-авторинга, которому сосед требует чистое дерево. Идемпотентна:
    пустой индекс — не ошибка (`RealOps.commit_paths`).
    """
    message = (
        f"{subject_line}\n\nCo-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
    )
    force: tuple[str, ...] = ()
    if state.brief is not None:
        # Source-слой E1 лежит в подкаталоге bundle_dir; ignore-правила
        # репо-цели (`workstreams/*/spec/*` + `!*.md`) его не пускают —
        # добавляем поштучно с `-f`; S3 ниже сверяет, что он в HEAD.
        force = tuple(
            f"{state.bundle_dir}/{rel}"
            for rel in brief_input.descriptor_source_paths(state.brief, required=True)
        )
    ops.commit_paths(
        state.target_dir,
        [state.bundle_dir],
        message,
        force_paths=force,
    )


def _source_layer_committed(state: RunState, ops: Ops) -> bool:
    """Fail-closed после S3: каждый source-файл лежит в HEAD своими байтами.

    Сверка по blob-ам descriptor'а, не по факту вызова `git add`: ignore-
    правило цели, чужой хук или усечённый add оставляют файл вне коммита
    молча, а bundle-PR без источника — это charter с пинами на blob-ы,
    которых у читателя нет (spec-runner#490, круг 1 ревью).
    """
    assert state.brief is not None
    head = ops.rev_parse(state.target_dir, "HEAD")
    if head is None:
        return _brief_stop(state, "HEAD does not resolve after the S3 commit")
    try:
        paths = brief_input.descriptor_source_paths(state.brief, required=True)
        blobs = list(
            brief_input.descriptor_source_blobs(state.brief, required=True).values()
        )
    except ValueError as exc:  # неполный дескриптор — не «источников нет»
        return _brief_stop(state, str(exc))
    if len(paths) != len(blobs):
        return _brief_stop(
            state,
            "descriptor brief: source_paths and source_blobs differ in length",
        )
    for rel, expected in zip(paths, blobs, strict=True):
        full = f"{state.bundle_dir}/{rel}"
        actual = ops.blob_in_commit(state.target_dir, head, full)
        if actual != expected:
            return _brief_stop(
                state,
                f"source layer is not in the S3 commit: {full} — in HEAD "
                f"{actual or 'absent'}, blob {expected} was expected "
                "(an ignore rule of the target's .gitignore? add without -f?)",
            )
    return True


def _frontmatter(text: str) -> str:
    """YAML-frontmatter между первыми двумя `---`-строками (или пусто)."""
    match = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    return match.group(1) if match else ""


def _upstream_pin(front: str, upstream: str) -> str | None:
    """Пин `upstream_hashes[upstream]` СТРОГО внутри этого YAML-поля.

    Обе формы — inline (`upstream_hashes: {requirements: "<hash>"}`) и
    блочная; блочная читается только как непрерывный блок отступленных
    строк сразу за ключом (приёмка PR #101, круг 4: срез «до конца
    frontmatter» принимал одноимённый ПОСТОРОННИЙ верхнеуровневый ключ за
    пин — fail-open). Пустой mapping → None → GC-UNPINNED у вызывающего.
    """
    match = re.search(r"^upstream_hashes:(.*)$", front, re.MULTILINE)
    if not match:
        return None
    inline = match.group(1).strip()
    if inline:
        pin = re.search(rf"\b{upstream}:\s*[\"']?([0-9a-f]{{40}})", inline)
        return pin.group(1) if pin else None
    block: list[str] = []
    for line in front[match.end() :].lstrip("\n").splitlines():
        if line.startswith((" ", "\t")):
            block.append(line)
        else:
            break
    pin = re.search(
        rf"^\s+{upstream}:\s*[\"']?([0-9a-f]{{40}})",
        "\n".join(block),
        re.MULTILINE,
    )
    return pin.group(1) if pin else None


def _step_gate(state: RunState, ops: Ops) -> bool:
    """S4: prospective-гейт публичным `gate-check --candidate` (steward#140).

    Миграция с internal content-check API (candidate_state поверх трёх
    пинованных символов) на CLI-контракт steward (введён steward#140; пин — `[tool.uv.sources]`)
    (docs/gate-check-candidate.md): коды 0 чисто / 1 error-находки /
    2 config error; ref-зависимые гейты честно объявляются not_evaluated.
    Оба ненулевых кода — стоп: config error (2) не тише находок, он значит
    «гейт не смог судить» и уплыть зелёным не имеет права (fail-closed).
    candidate_state остаётся у консоли (bundle_summary) — её view-model этот
    шаг не трогает.
    """
    from governance import act_status
    from governance.act_time import Unavailable

    key = wave_key(state, "gate-candidate")
    if op_status(state, key) == "completed":
        # Решение владельца 01.11: сохранённый зелёный гейт — успех без полного
        # пути; для `review/v1` — только при актуальном допуске судимых им
        # узлов (уровни ниже волны), иначе гейт заново по прежним правилам.
        settled = [
            n
            for n, level in bundle_dag.levels(_wave_dag()).items()
            if level < _wave_level(state)
        ]
        refusal = act_status.noop_refusal(state, ops, _wave_dag(), settled)
        if refusal is None:
            return True
        print(
            "S4: the saved gate is not accepted — the review/v1 admission is not "
            f"confirmed ({refusal}); running the gate again"
        )
        op_start(state, key)
    _ensure_started(state, key)
    profile_arg = state.profile
    # S5: гейт steward судит бандл по профилю, а у волны бандл неполон —
    # копия каталога профиля с усечением до уровней ≤ wave−1, sha256
    # siblings сверяется НЕПОСРЕДСТВЕННО перед вызовом. Компромисс
    # назван в `wave_profile_dir`; целевое состояние — `--upto` у steward.
    projected = wave_profile_dir(
        state.target_dir, state.profile, state.wave, run_dir(state.run_id)
    )
    mismatch = verify_wave_profile_dir(
        state.target_dir, state.profile, projected, _wave_level(state)
    )
    if mismatch:
        (run_dir(state.run_id) / "gate-findings.txt").write_text(
            "error GC-PROFILE-PROJECTION: the profile projection does not match "
            f"the target profile: {', '.join(mismatch)}\n",
            encoding="utf-8",
        )
        state.status = "stopped_gate"
        save(state)
        return False
    profile_arg = str(projected)
    # `gate-findings.txt` отражает ПОСЛЕДНИЙ прогон гейта
    # (@id:gate-findings-stale-on-green, прогон S7 2026-09-21): круг 1
    # записал находки, круг 2 прошёл чисто, файл остался — читающий видел
    # красный там, где гейт зелёный. Снимается НА ВХОДЕ в шаг, а не в
    # зелёной ветке: зелёных выходов из этой функции несколько, и стоп по
    # исключению посреди гейта тоже не должен оставлять описание чужого
    # состояния. Каждая ветка ниже пишет файл заново целиком.
    (run_dir(state.run_id) / "gate-findings.txt").unlink(missing_ok=True)
    # Режим gate-check — по режиму продукта (Р-10); в `review` — провайдер
    # статусов узлов (§12 п. 3). Режим не установлен — стоп, не legacy (B1-5).
    gate = act_status.gate_run(
        state,
        ops,
        _wave_dag(),
        candidate=True,
        out=run_dir(state.run_id) / "node-status-s4.json",
    )
    if isinstance(gate, Unavailable):
        (run_dir(state.run_id) / "gate-findings.txt").write_text(
            "error GC-ACT-UNAVAILABLE(devtools): act mode not established — "
            f"{gate.reason}\n",
            encoding="utf-8",
        )
        state.status = "stopped_gate"
        save(state)
        return False
    act_mode, provider = gate
    rc, output = ops.gate_check_candidate(
        state.target_dir,
        state.bundle_dir,
        profile_arg,
        act_mode=act_mode,
        node_status=provider,
    )
    if rc != 0:
        (run_dir(state.run_id) / "gate-findings.txt").write_text(
            output if output.endswith("\n") or not output else output + "\n",
            encoding="utf-8",
        )
        state.status = "stopped_gate"
        save(state)
        return False
    # Волны (S5): локальная полнота — по уровням ≤ wave−1, иначе гард
    # останавливал бы каждую волну до W4 за отсутствующий design.
    in_scope = {
        bundle_dag.node_id(f)
        for f, _ in bundle_dag.dag_upto(_wave_dag(), _wave_level(state))
    }
    # Гард отсутствия design/decomposition (спека Task 4, обобщено Task 6):
    # required-узел — локальный (не через bundle_state.candidate_state — та
    # остаётся у консоли, runner без импорта steward). MINOR-1 финального
    # ревью: посылка «без чтения/парсинга YAML профиля» истекла с Task 8 —
    # `target_profile_declares` уже читает ФАКТИЧЕСКОЕ содержимое
    # target-профиля (тот же источник, что и preflight в `_step_authoring`
    # выше по файлу), не сравнивает имя файла со строкой `profiles/
    # team-exp.yaml`. Прочие профили (например, fixture `mini.yaml` в
    # интеграционном тесте шва CLI ниже по файлу — design/decomposition туда
    # сознательно не входят) не затрагиваются — они просто не декларируют
    # эти узлы. Стоит ДО цикла рёбер ниже — иначе отсутствующий узел молча
    # читался бы как «нечего проверять по рёбрам» вместо явной находки;
    # design проверяется раньше decomposition — тот же порядок, что и раньше
    # (единственный required-узел до Task 6), останов на первом отсутствующем.
    node_paths: dict[str, Path] = {}
    for node, node_file in (
        ("design", "20-design.md"),
        ("acceptance", "25-acceptance.md"),
        ("decomposition", "30-decomposition.md"),
    ):
        node_paths[node] = Path(state.target_dir) / state.bundle_dir / node_file
        node_required = target_profile_declares(
            state.target_dir, state.profile, node
        ) and (in_scope is None or node in in_scope)
        if node_required and not node_paths[node].exists():
            (run_dir(state.run_id) / "gate-findings.txt").write_text(
                f"error GC-COMPLETENESS({node}): required node {node} "
                f"is missing from the bundle ({node_file})\n",
                encoding="utf-8",
            )
            state.status = "stopped_gate"
            save(state)
            return False
    # Гарды GC-UNPINNED/GC-STALE(prospective) поверх CLI (приёмка PR #101,
    # оба круга major): stale-каскад gate-check исполняется только на
    # status: approved артефактах, поэтому DRAFT-узел с объявленным ребром
    # проходит CLI молча — и без пина вовсе, и с синтаксически похожим, но
    # ЛОЖНЫМ пином. Контракт конвейера — «пин в том же PR И пин верен»
    # (спека §S4: prospective-сравнение upstream_hashes с blob-хешами
    # worktree; первый прогон WS-kapelle-47 встал именно на GC-UNPINNED).
    # Всё stdlib-ом (blob_sha1 — свой), runner остаётся без импорта steward.
    local_findings: list[str] = []
    for fname, upstream, upstream_fname, required in _GATE_EDGES:
        path = Path(state.target_dir) / state.bundle_dir / fname
        if not path.exists():
            continue
        if (
            in_scope is not None
            and _wave_mode(state) == "reapprove"
            and bundle_dag.levels(_wave_dag())[bundle_dag.node_id(fname)]
            == _wave_level(state)
        ):
            # reapprove (§3.4): байты узла уровня — из base, с пином старого
            # upstream (каскад после `--reopen`); свежие пины ставит штамп
            # candidate из `upstream_pins`. Сверка здесь — тупик (живой
            # прогон на Linux 11.11, W2 после переоткрытия charter).
            continue
        if (
            in_scope is not None
            and bundle_dag.node_id(fname) not in in_scope
            and _same_as_base(state, ops, fname, path)
        ):
            # Узел выше волны, байт в байт как в base: каскад `--reopen`
            # нижнего узла, пин старых байтов до его переодобрения — стоп
            # здесь был бы тупиком (живой прогон на Linux 11.11). Узел,
            # появившийся или изменённый в этой волне (подсадка автора),
            # сверяется как прежде (ревью #729, круг 2).
            continue
        front = _frontmatter(path.read_text(encoding="utf-8"))
        declares = re.search(
            rf"^\s*-\s+{upstream}\s*$|traces_to:.*\b{upstream}\b",
            front,
            re.MULTILINE,
        )
        if not declares:
            # required=True (оба ребра design — MAJOR-1, финальное ревью):
            # design c `traces_to: [requirements]` (ребро behaviour-spec не
            # объявлено) раньше проходило S4 молча — `continue` читал
            # необъявленное required-ребро как «нечего проверять», хотя
            # спека требует prospective-проверку ОБОИХ рёбер design.
            # Необязательные рёбра (requirements→charter,
            # behaviour-spec→requirements) остаются как раньше: их
            # traces_to не входит в prospective-контракт этого гарда.
            if required:
                local_findings.append(
                    f"error GC-UNPINNED(prospective): {fname} — edge "
                    f"{upstream} is not declared in traces_to"
                )
            continue
        pin = _upstream_pin(front, upstream)
        if pin is None:
            local_findings.append(
                f"error GC-UNPINNED(prospective): {fname} — declared "
                f"edge {upstream} has no upstream_hashes pin (the pin must "
                "travel in the same PR)"
            )
            continue
        upstream_path = Path(state.target_dir) / state.bundle_dir / upstream_fname
        actual = (
            blob_sha1(upstream_path.read_text(encoding="utf-8"))
            if upstream_path.exists()
            else None
        )
        if actual != pin:
            local_findings.append(
                f"error GC-STALE(prospective): {fname} — pin {upstream} "
                f"({pin[:8]}…) does not match the blob hash of "
                f"{upstream_fname} in the worktree "
                f"({actual[:8] + '…' if actual else 'no file'})"
            )
    if state.brief is not None:
        source_inputs = bundle_inputs.direct_blobs(
            state, ops, bundle_dag.BUNDLE_DAG, "charter", None
        )
        if source_inputs.outcome is not Outcome.FOUND or source_inputs.value is None:
            local_findings.append(
                "error GC-BRIEF-SOURCE(prospective): direct inputs charter "
                f"are not established — {source_inputs.detail}"
            )
        else:
            charter = Path(state.target_dir) / state.bundle_dir / "00-charter.md"
            front = _frontmatter(charter.read_text(encoding="utf-8"))
            for source_name, actual in source_inputs.value.items():
                declares = re.search(
                    rf"^\s*-\s+{re.escape(source_name)}\s*$|"
                    rf"traces_to:.*\b{re.escape(source_name)}\b",
                    front,
                    re.MULTILINE,
                )
                if not declares:
                    local_findings.append(
                        "error GC-UNPINNED(prospective): 00-charter.md — "
                        f"source edge {source_name} is not declared in traces_to"
                    )
                    continue
                pin = _upstream_pin(front, source_name)
                if pin is None:
                    local_findings.append(
                        "error GC-UNPINNED(prospective): 00-charter.md — "
                        f"source edge {source_name} has no upstream_hashes"
                    )
                elif pin != actual:
                    local_findings.append(
                        "error GC-STALE(prospective): 00-charter.md — source "
                        f"pin {source_name} ({pin[:8]}…) != blob "
                        f"({actual[:8]}…)"
                    )
    # Гард вакуумного зелёного (боевой прогон kapelle#47): узел может быть
    # candidate_valid при НУЛЕ распознаваемых DSL-заголовков — гейту steward
    # нечего флагать, когда автор писал в своём диалекте (`### BS-*`/`REQ-*`),
    # и пустая по сути спека уплывала бы в PR зелёной. Файл читается только
    # если существует: отсутствие — территория required_absent выше.
    # MINOR-2 финального ревью: 4-й элемент — ожидаемая форма ДЛЯ
    # СООБЩЕНИЯ конкретного файла (design несёт свою грамматику Q, не
    # чужую FR-NN/BEH-NN requirements/behaviour-spec — сообщение раньше
    # хардкодило последнюю для всех трёх). Паттерн design синхронизирован
    # с `design_guard._DESIGN_Q_RE` (`\s*·\s*`, не буквальный один пробел
    # с каждой стороны «·») — иначе гейт стопил бы заголовок, который
    # реальный парсер УЖЕ признаёт валидным.
    dsl_empty: list[str] = list(local_findings)
    for fname, pattern, label, expected_form in (
        ("10-requirements.md", r"^#### FR-\d", "FR requirements", "#### FR-NN:"),
        (
            "15-behaviour-spec.md",
            r"^#### BEH-\d",
            "BEH scenarios",
            "#### BEH-NN:",
        ),
        (
            "20-design.md",
            r"^####\s+Q-\d+\s*·\s*|^Открытых архитектурных вопросов нет",
            "design resolutions",
            "#### Q-NN · owner_role: … · resolution: …",
        ),
        (
            "25-acceptance.md",
            r"^####\s+AC-\d+[a-z]?:|^Must-требований во входном наборе нет",
            "acceptance criteria",
            "#### AC-NN: <title> · verification: test|manual|metric",
        ),
        (
            "30-decomposition.md",
            r"^####\s+DT-\d+:",
            "DT tasks",
            "#### DT-NN: <title> · type: implement|verify · owner: <role>",
        ),
    ):
        path = Path(state.target_dir) / state.bundle_dir / fname
        if path.exists() and not re.search(
            pattern, path.read_text(encoding="utf-8"), re.MULTILINE
        ):
            dsl_empty.append(
                f"error GC-DSL-EMPTY(prospective): {fname} — 0 recognizable "
                f"{label} (expected DSL `{expected_form}`)"
            )
    if dsl_empty:
        (run_dir(state.run_id) / "gate-findings.txt").write_text(
            "\n".join(dsl_empty) + "\n", encoding="utf-8"
        )
        state.status = "stopped_gate"
        save(state)
        return False
    # Гард покрытия Q (спека Task 4): architects-вопросы requirements без
    # резолюции в design — отдельная находка от UNPINNED/STALE/DSL-EMPTY
    # выше. Оба файла проверяются на существование явно: node_paths["design"]
    # гарантирован гардом отсутствия только когда профиль несёт узел design
    # (`node_required` выше, узел `"design"`) — профиль без него (мимо этого
    # шва) сюда доходит с design отсутствующим, и читать его было бы TOCTOU.
    req_path = Path(state.target_dir) / state.bundle_dir / "10-requirements.md"
    design_path = node_paths["design"]
    if req_path.exists() and design_path.exists():
        coverage = [
            f"error GC-DESIGN-COVERAGE: {finding}"
            for finding in design_guard.coverage_findings(
                req_path.read_text(encoding="utf-8"),
                design_path.read_text(encoding="utf-8"),
            )
        ]
        if coverage:
            (run_dir(state.run_id) / "gate-findings.txt").write_text(
                "\n".join(coverage) + "\n", encoding="utf-8"
            )
            state.status = "stopped_gate"
            save(state)
            return False
    # Гард графа DT (спека Task 6): инварианты `decomposition_guard.
    # graph_findings` (сюръекция BEH, single-owner, verify-контракт,
    # ацикличность, стоки групп) — отдельная находка от
    # UNPINNED/STALE/DSL-EMPTY/GC-DESIGN-COVERAGE выше. Оба файла
    # проверяются на существование явно, тем же паттерном: decomposition
    # отсутствующий (профиль без узла) сюда доходит без стопа выше только
    # когда узел не required — читать его было бы TOCTOU.
    # warnings — накапливается через ВЕСЬ остаток _step_gate (round 7
    # ревью PR #161, минор: давний баг рядом с этим кодом — каждая
    # находка ниже писала gate-findings.txt через write_text, ЗАТИРАЯ
    # предыдущую запись целиком; для fatal-веток это было безопасно (стоп
    # сразу же), но non-fatal warning (с devtools#767 — только
    # GC-DT-CONTRACT) — НЕ останавливающая запись, и более поздний fatal-стоп
    # (например, GC-AC-COVERAGE) стирал её молча). Каждая ветка write_text
    # НИЖЕ обязана включать `warnings` в свою запись, а не только
    # собственные находки.
    warnings: list[str] = []
    beh_path = Path(state.target_dir) / state.bundle_dir / "15-behaviour-spec.md"
    decomp_path = node_paths["decomposition"]
    if beh_path.exists() and decomp_path.exists():
        decomp_text = decomp_path.read_text(encoding="utf-8")
        beh_text = beh_path.read_text(encoding="utf-8")
        # Сирота в verifies (файл, который не создаёт ни одна задача) —
        # ошибка `graph_findings` с devtools#767; отдельного non-fatal
        # канала у графа больше нет.
        try:
            selector_policy = target_selector_policy(state.target_dir)
        except ValueError as exc:
            graph_findings = [f"selector dictionary: {exc}"]
        else:
            graph_findings = decomposition_guard.graph_findings(
                beh_text,
                decomp_text,
                selector_policy=selector_policy,
                lang="en",
                file_exists=decomposition_guard.files_under(state.target_dir),
            )
        graph = [f"error GC-DT-GRAPH: {finding}" for finding in graph_findings]
        if graph:
            (run_dir(state.run_id) / "gate-findings.txt").write_text(
                "\n".join(warnings + graph) + "\n", encoding="utf-8"
            )
            state.status = "stopped_gate"
            save(state)
            return False
    # Гард контракта DT (#282, срез 1): версия DT-диалекта и форма
    # `delivers`. Отдельная находка от GC-DT-GRAPH выше и, в отличие от
    # неё, НЕ обусловлена наличием behaviour-spec: предмет проверки —
    # один документ decomposition, и требовать соседа значило бы молча
    # пропускать контракт в профиле без behaviour-spec.
    #
    # Разделение ответственности после среза 2 (правка minor ревью #290 —
    # прежняя редакция описывала барьер моста как действующий, хотя этот
    # же срез его снял; в репо, где комментарии несут контракт, это была
    # ложная посылка для следующей правки).
    #
    # Гейт — ЕДИНСТВЕННЫЙ судья формы `delivers` и разрешимости `sources`:
    # мост на форму не полагается и второго её судьи не заводит. Что
    # объявленное реально доехало до tasks.md, гейт не проверяет и не
    # может — это доказывают пост-условия `task_bridge`, дважды: после
    # рендера и после переноса состояния §I11. Зелёный гейт здесь
    # означает «форма верна и ссылки разрешимы», а не «результаты
    # поставки доставлены».
    if decomp_path.exists():
        # Индекс узлов бандла для разрешения `sources` (#282, срез 2).
        # Файлы читает гейт, а не гвард: тот остаётся чистой функцией над
        # строками, иначе его нельзя звать из гейта и моста одним
        # способом. Ключ индекса — имя узла, как его пишет ссылка
        # (`acceptance#AC-07`), а не имя файла.
        #
        # Состав берётся из ОБЪЯВЛЕННОГО состава бандла
        # (`bundle_dag.node_filenames` над активным DAG), а не из
        # собственного кортежа гейта. Прежняя редакция перечисляла узлы
        # здесь — и charter в перечисление не попал: ссылки
        # `charter#CON-01`, `charter#M-01`, `charter#OUT-02` отвергались
        # как «узла нет в бандле», хотя `00-charter.md` лежал в бандле
        # (боевой прогон review-pr-unreachable-base-coverage-20260921,
        # S4). Классы CON/M/OUT/RK существуют ТОЛЬКО в charter — ниже по
        # конвейеру их нет вовсе, — поэтому у результата поставки,
        # происходящего от ограничения или метрики, другого законного
        # адреса в бандле не существует.
        #
        # `dag_for(None)` — полный состав: у раннера режима легаси нет
        # (он авторит бандл целиком), и это ЕДИНСТВЕННОЕ место, куда
        # подставится другой состав, если режим появится.
        #
        # Индекс несёт КРАТНОСТЬ определения (`node_id_counts`), а не
        # множество id: дважды определённый id обязан дать отказ
        # «ссылка неоднозначна», а множество потеряло бы повтор
        # раньше, чем его успели проверить. Функции, отдающей одно
        # лишь множество, в гварде больше нет — иначе она осталась бы
        # готовым способом потерять повтор снова.
        #
        # Индексируются ТОЛЬКО существующие файлы, и отсутствующий узел
        # остаётся вне индекса намеренно: ссылка на него получит отказ
        # «узла нет в бандле» — честную причину, отличную от «пункт не
        # найден». Пустой индекс (бандл без единого узла) — законный
        # вход, на котором не разрешается ни одна ссылка.
        node_index = bundle_node_index(Path(state.target_dir) / state.bundle_dir)
        dt_errors, dt_warnings = decomposition_guard.dt_contract_findings(
            decomp_path.read_text(encoding="utf-8"),
            node_index=node_index,
            allow_legacy_dt=state.allow_legacy_dt,
        )
        warnings.extend(f"warning GC-DT-CONTRACT: {finding}" for finding in dt_warnings)
        contract = [f"error GC-DT-CONTRACT: {finding}" for finding in dt_errors]
        if contract:
            (run_dir(state.run_id) / "gate-findings.txt").write_text(
                "\n".join(warnings + contract) + "\n", encoding="utf-8"
            )
            state.status = "stopped_gate"
            save(state)
            return False
    # Гард Must-покрытия acceptance (Task 6 плана acceptance-node):
    # инварианты `acceptance_guard.coverage_findings` (Must-FR/NFR без
    # покрывающего AC, ссылочная целостность AC на requirements/
    # behaviour-spec, достоверность декларации пустого Must-множества) —
    # отдельная находка от UNPINNED/STALE/DSL-EMPTY/GC-DESIGN-COVERAGE/
    # GC-DT-GRAPH выше. Оба входа и acceptance проверяются на существование
    # явно, тем же паттерном, что и GC-DT-GRAPH: acceptance отсутствующий
    # (профиль без узла) сюда доходит без стопа выше только когда узел не
    # required — читать его было бы TOCTOU.
    acc_path = node_paths["acceptance"]
    if req_path.exists() and beh_path.exists() and acc_path.exists():
        req_text = req_path.read_text(encoding="utf-8")
        beh_text = beh_path.read_text(encoding="utf-8")
        acc_text = acc_path.read_text(encoding="utf-8")
        ac_cov = [
            f"error GC-AC-COVERAGE: {finding}"
            for finding in acceptance_guard.coverage_findings(
                req_text, beh_text, acc_text
            )
        ]
        # Сироты (спека оракула §1.7): каждый не-Won't BEH входит в
        # scenarios хотя бы одного не-Won't AC. Блок исполняется и после
        # --reopen 15 — над новым 15 и прежним 25.
        ac_cov += [
            f"error GC-ORPHAN: {finding}"
            for finding in criteria_graph.orphan_findings(
                criteria_graph.build_graph(req_text, beh_text, acc_text)
            )
        ]
        if ac_cov:
            (run_dir(state.run_id) / "gate-findings.txt").write_text(
                "\n".join(warnings + ac_cov) + "\n", encoding="utf-8"
            )
            state.status = "stopped_gate"
            save(state)
            return False
    # Гейт целиком прошёл (ни одна fatal-ветка не остановила) — накопленные
    # warning'и (если есть) пишутся ЗДЕСЬ, одной записью, а не сразу после
    # GC-DT-GRAPH: та ранняя запись стиралась бы любым fatal-стопом ниже
    # (см. комментарий про `warnings` выше).
    if warnings:
        (run_dir(state.run_id) / "gate-findings.txt").write_text(
            "\n".join(warnings) + "\n", encoding="utf-8"
        )
    op_complete(state, key, exit=rc)
    return True


#: Строка `edge-findings.txt` при FAIL ребра без находок; её узнаёт `dfl`
#: (`lite.stop_findings`) — штатный исход проверки, не сбой прибора.
EDGE_UNRATED = "FAIL по статусу пунктов без находок"


def _overridden_level(
    state: RunState, verdict: str, records: dict[tuple[str, str], dict]
) -> set[edge_override.Key] | None:
    """`test`: FAIL уровня, все блокирующие находки которого человек принял
    вопреки замечаниям (журнал `dfl`, спека edge-resolution §6 п.1;
    решение привязано к самой находке — `override.finding_digest`); ключи
    принятых находок, иначе `None`. В `strict` — всегда `None`."""
    if state.mode != "test" or verdict != "FAIL":
        return None
    digests = edge_override.overridden(run_dir(state.run_id), state.wave)
    return edge_override.accepted(records, digests)


def _edge_overridden(state: RunState) -> set[str] | None:
    """Digest'ы находок, принятых шагом edge волны (`OVERRIDE`); только `test`.

    Публикация пересчитывает digest'ы по записям на диске и сверяет с ними.
    """
    op = state.ops.get(wave_key(state, "edge"), {})
    if state.mode != "test" or op.get("verdict") != edge_publish.OVERRIDE:
        return None
    return {str(d) for d in op.get("overridden_digests") or []}


def _step_edge(state: RunState, ops: Ops) -> bool:
    """Edge-check волны (S6, D4): обязателен, обхода нет; legacy — no-op.

    `PASS` (включая `N/A` по applicability) — op завершён; в `test` FAIL,
    все блокирующие находки которого человек принял вопреки замечаниям
    (`edge-decisions.jsonl`), — op завершён с вердиктом `OVERRIDE` без
    `edge-findings.txt`; иначе `FAIL` —
    `stopped_review` с находками в `edge-findings.txt` (файл снимается на
    входе — класс #338); `ERROR`/невозможность (нет ревьюера, неполный
    вход, набора правил нет) — `stopped_review` с `error_code`. Результаты
    лежат в каталоге прогона (леджер D12), не в worktree цели.
    """
    key = wave_key(state, "edge")
    if op_status(state, key) == "completed":
        return _no_review_pause(state)
    _ensure_started(state, key)
    findings_path = run_dir(state.run_id) / "edge-findings.txt"
    findings_path.unlink(missing_ok=True)
    projected = (
        run_dir(state.run_id) / f"profile-w{state.wave}" / Path(state.profile).name
    )
    try:
        result = ops.edge_check_level(
            state, run_dir(state.run_id), state.wave, projected
        )
    except EdgeCheckError as exc:
        findings_path.write_text(
            f"error EDGE-CHECK({exc.code}): {exc}\n", encoding="utf-8"
        )
        state.status = "stopped_review"
        save(state)
        return False
    records = getattr(result, "records", {})
    verdict = getattr(result, "verdict", "ERROR")
    edges = {f"{n}--{e}": r["verdict"] for (n, e), r in records.items()}
    if verdict == "PASS":
        op_complete(state, key, verdict=verdict, edges=edges)
        return _no_review_pause(state)
    accepted = _overridden_level(state, verdict, records)
    if accepted is not None:
        op_complete(
            state,
            key,
            verdict=edge_publish.OVERRIDE,
            edges=edges,
            overridden=[list(k) for k in sorted(accepted)],
            overridden_digests=sorted(edge_override.blocking_digests(records)),
        )
        return _no_review_pause(state)
    lines: list[str] = []
    for (node, edge), record in records.items():
        if record["verdict"] == "ERROR":
            lines.append(
                f"error EDGE-CHECK({node}/{edge}): "
                f"{record.get('error_code', 'error')}: {record.get('reason', '')}"
            )
        for finding in record.get("findings", []):
            loc = finding.get("location") or {}
            lines.append(
                f"error EDGE-CHECK({node}/{edge}): {finding.get('rule_id')} "
                f"{finding.get('class')}: {finding.get('statement')} "
                f"@ {loc.get('path')}:{loc.get('lines')}"
            )
        if record["verdict"] == "FAIL" and not record.get("findings"):
            lines.append(f"error EDGE-CHECK({node}/{edge}): {EDGE_UNRATED}")
    findings_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    state.status = "stopped_review"
    save(state)
    return False


def validate_review_pause(review_pause: tuple[str, ...]) -> None:
    """Этапы паузы просмотра — узлы enterprise-бандла; опечатка — отказ до
    леджера, иначе прогон молча шёл бы без пауз (ревью PR #777)."""
    unknown = [n for n in review_pause if n not in review_remarks.ENTERPRISE_STAGES]
    if unknown:
        raise ValueError(
            f"review_pause: unknown stage {', '.join(unknown)}; "
            f"allowed: {', '.join(review_remarks.ENTERPRISE_STAGES)}"
        )


def _wave_has_pause(state: RunState) -> bool:
    """Узел текущей волны выбран для паузы просмотра (#768).

    Волна `reapprove` паузы не получает: она одобряет байты base без
    авторинга и push, правка владельца в candidate не попала бы (ревью PR
    #777); менять такой узел — через переоткрытие (`--reopen`)."""
    if _wave_mode(state) == "reapprove":
        return False
    nodes = {kind for _key, kind, _fname in _author_steps_for(state)}
    return not nodes.isdisjoint(state.review_pause)


def _no_review_pause(state: RunState) -> bool:
    """После прошедшего edge-check: узел волны выбран для просмотра (#768) и
    пауза ещё не пройдена — стоп `WAITING_OWNER_REVIEW` до candidate-PR."""
    if not _wave_has_pause(state) or review_pause_passed(state):
        return True
    state.status = WAITING_OWNER_REVIEW
    save(state)
    return False


def _wave_pause(
    state: RunState,
    ops: Ops,
    pr: int,
    body: str,
    status: str = "waiting_human_merge",
) -> None:
    """Пауза волны (`waiting_human_merge`; у candidate `review/v1` —
    `waiting_human_approval`): статус ДО best-effort комментария в
    candidate-PR (та же дисциплина, что `_stop_with_comment`)."""
    state.status = status
    save(state)
    try:
        ops.comment(state.repo_slug, pr, body)
    except Exception as exc:  # noqa: BLE001 — best-effort
        print(f"_wave_pause: comment on PR #{pr} failed: {exc}")


def _step_candidate(state: RunState, ops: Ops) -> bool:
    """Candidate волны (S7/S10, edge-check срез 3): заявка §I12 над байтами
    ветки волны, evidence-коммит, PR, одобряющее ревью edge-check, пауза.

    Порядок (ревью #343, R2): ветка волны пушится (`push-<w>` — `source_sha`
    нужен другому клону для восстановления S13); `propose_from_source`
    собирает заявку по всем узлам уровня и приводит её ветку к снимку БЕЗ
    push и PR; ключ заявки пишется в `candidate-<w>` write-ahead — resume
    (Task 9) читает его из записи, включая терминальные статусы заявки;
    `publish_wave` докладывает evidence, пушит, создаёт/усыновляет PR и
    публикует ревью; `base_ref` — из фактов СОЗДАННОГО PR (в волнах его
    больше никто не ставит). Коды 1/3/4 — `stopped_review` с причиной;
    заявка остаётся живой, повтор публикации идемпотентен.
    """
    key = wave_key(state, "candidate")
    if op_status(state, key) == "completed":
        return True
    reapprove = _wave_mode(state) == "reapprove"
    push_key = wave_key(state, "push")
    if not reapprove and op_status(state, push_key) != "completed":
        _ensure_started(state, push_key)
        ops.push_branch(state.target_dir, state.branch)
        op_complete(state, push_key, branch=state.branch)
    nodes = [kind for _, kind, _ in _author_steps_for(state)]
    if op_status(state, key) == "new" and reapprove:
        # Переодобрение stale уровня (§3.4, S4): заявки без `source_sha` —
        # байты из base; узлы одного уровня накапливаются в одной заявке
        # (§I12), PR создаётся первым вызовом, evidence докладывает адаптер.
        request = None
        for node in nodes:
            outcome = an.approve_node(state, ops, node)
            if outcome.request is None:
                _stop_with_comment(
                    state,
                    ops,
                    "stopped_stale",
                    f"wave {state.wave}: {outcome.message}",
                )
                return False
            request = outcome.request
        op_start(state, key, request=request, source_sha=None, reapprove=True)
    elif op_status(state, key) == "new":
        source_sha = ops.rev_parse(state.target_dir, state.branch)
        if source_sha is None:
            _stop_with_comment(
                state,
                ops,
                "stopped_review",
                f"wave {state.wave}: branch {state.branch} does not resolve to "
                "a commit — the candidate is not built",
            )
            return False
        outcome = an.propose_from_source(state, ops, nodes, source_sha, push=False)
        op_start(state, key, request=outcome.request, source_sha=source_sha)
    request = state.ops[key]["request"]
    records = edge_coordinator.load_level_records(run_dir(state.run_id), state.wave)
    overridden = _edge_overridden(state)
    try:
        code = edge_publish.publish_wave(
            state, ops, request, records, overridden=overridden
        )
    except RuntimeError as exc:
        _stop_with_comment(
            state,
            ops,
            "stopped_review",
            f"wave {state.wave}: the candidate of request {request} was not "
            f"published — {exc}",
        )
        return False
    if code != edge_publish.CODE_OK:
        reason = {
            edge_publish.CODE_CHANGES: "the edge-check verdict is not PASS or "
            "the human has an active CHANGES_REQUESTED",
            edge_publish.CODE_UNRESOLVED: "fact not established (review/network) "
            "— run resume again",
            edge_publish.CODE_HEAD_MOVED: "the head of the candidate-PR is not "
            "the one recorded by the request (someone else's push) — resolve "
            "the PR manually",
        }.get(code, f"code {code}")
        _stop_with_comment(
            state,
            ops,
            "stopped_review",
            f"wave {state.wave}: the candidate of request {request} is not "
            f"published — {reason}",
        )
        return False
    pr = state.ops[request]["candidate_pr"]
    facts = ops.pr_facts(state.repo_slug, pr)
    state.base_ref = facts.get("baseRefName") or "master"
    op_complete(
        state,
        key,
        request=request,
        candidate_pr=pr,
        source_sha=state.ops[key].get("source_sha"),
        reapprove=bool(state.ops[key].get("reapprove", False)),
        edge_verdict=edge_publish.edge_verdict(
            state.ops[request]["head_sha"], records, overridden
        ),
    )
    head = (
        f"Wave {state.wave}/{bundle_dag.wave_count(_wave_dag())} of run "
        f"`{state.run_id}`: candidate-PR #{pr} over nodes "
        f"{', '.join(state.ops[request]['nodes'])} "
    )
    if state.ops[request].get("act") == ACT_REVIEW_V1:
        _wave_pause(
            state,
            ops,
            pr,
            head + "waits for the approve of a human from human_approvers on "
            "the PR head (review/v1: approve = the act of approval, §9.1). The "
            "candidate is delivered by the agent; after the approve — resume: "
            "delivery, finalize by the agent and the next wave.",
            status="waiting_human_approval",
        )
        return False
    if state.mode == "test":
        # План 3c-2: акт человека пропущен (назван), candidate мержит раннер,
        # дальше — путь resume для вмерженного candidate, тот же вызов и лок.
        lock = _RUN_LOCK.get()
        if lock is None:
            raise RuntimeError(
                "candidate step outside advance: the run lock is not set"
            )
        if _auto_merge_candidate(state, ops, request, pr):
            _finalize_wave(state, ops, request, lock=lock)
        return False
    _wave_pause(
        state,
        ops,
        pr,
        head + "waits for the human merge "
        "(the merge = the act of approval, §I12). After the merge — resume: "
        "finalize by the agent and the next wave.",
    )
    return False


def _file_missing_refute_candidates(body: str) -> list[str] | None:
    """Пути «отсутствующих» файлов, если ВСЕ блокирующие находки — file-missing.

    Разбирает markdown-рендер вердикта кита (steward @ 2c71ed7, схема v2):
    секция находки начинается `### [severity] title — \\`file:line\\``,
    блокирующая несёт строку «БЛОКИРУЕТ», file-missing — kindline
    «Тип: `file-missing`». None — авто-опровержение неприменимо (нет
    блокирующих, либо среди них есть содержательная находка): смешанный
    вердикт останавливается на человеке целиком, опровергать «половину»
    машина не имеет права (спека §7).
    """
    sections = re.split(r"(?m)^### ", body)[1:]
    paths: list[str] = []
    blocking_seen = False
    for section in sections:
        if "БЛОКИРУЕТ" not in section:
            continue
        blocking_seen = True
        # Точная kindline рендера apply-threshold, не подстрока по секции
        # (приёмка PR #102, major): defect-находка, чей title/сценарий
        # УПОМИНАЕТ литерал file-missing (например, дефект обработки этого
        # типа), не имеет права классифицироваться как file-missing.
        if not re.search(r"(?m)^- Тип: `file-missing`", section):
            return None
        # Путь — из ХВОСТА первой строки секции (приёмка PR #102, круг 3):
        # рендерер ставит настоящий `file:line` в конец заголовка, а title —
        # модельный текст и может сам содержать поддельный фрагмент
        # «— `x:0`»; ленивый матч слева брал бы его. Плюс форма пути:
        # относительный, без `..` — иначе кандидат не признаётся.
        first_line = section.splitlines()[0]
        header = re.search(r"—\s+`([^:`]+):\d+`\s*$", first_line)
        if not header:
            return None
        path = header.group(1)
        if path.startswith("/") or ".." in path.split("/"):
            return None
        paths.append(path)
    return paths if blocking_seen else None


def _s8_findings_text(exit_code: int | None, output: str) -> str:
    """Текст `s8-findings.txt`, собранный из журнала `gate-authoritative`
    (`exit`/`output`) — файл производный, журнал источник истины (круг 8)."""
    return f"gate-check (S8, authoritative) exited with code {exit_code}\n\n{output}"


def _step_s8(state: RunState, ops: Ops) -> bool:
    """S8: authoritative-гейт на дефолтной ветке после мержа (спека §5).

    exit 0 → `completed`, run завершается. Не-0 → `merged_unverified`
    НАВСЕГДА: findings в `run_dir/s8-findings.txt`, remediation-issue в
    целевом репо по inbox-контракту ADR-ECO-006 (тело начинается
    `slug:`/`from:`).

    `gate-authoritative` завершается (`op_complete`, аудит-запись с `exit`)
    сразу после `gate_check_s8` — успех И провал одинаково (круг 3,
    codex-ревью PR #88): run на любом исходе S8 становится терминальным
    (либо `completed`, либо `merged_unverified` навсегда — `advance()`/
    `resume()` отказывают на `merged_unverified` явно), так что
    `completed` здесь не путается с «прошёл» — прошёл или нет, отличает
    сохранённый `exit`, не сам статус op'а.

    Создание remediation-issue — отдельный write-ahead op
    `remediation-issue`: `create_issue` раньше не имел собственного op'а,
    и гибель между вызовом `create_issue` (эффект состоялся) и фиксацией
    результата на resume приводила к дубль-issue (`op_start` пишется ДО
    эффекта). Реконсиляция через `ops.find_issue` по `slug:`-префиксу
    выполняется БЕЗУСЛОВНО перед `create_issue` (codex-ревью, round 3), не
    только когда у ЭТОГО прогона op уже `started`.

    Slug строится от ЦИКЛА (`beh-remediation-<cycle_id>`,
    `cycle_id = state.remediated_by or state.run_id`), не от `ws_id`
    (codex-major, round 4): раньше общий `ws_id`-slug означал, что НЕЗАВИСИМЫЙ
    провал того же `ws_id` (новый родитель, новый цикл — например ПОСЛЕ того,
    как предыдущий цикл был зелёно верифицирован и его issue закрыт)
    реконсилировался на СТАРЫЙ issue по общему `ws_id` — свежие findings
    молча терялись под чужим (обычно уже закрытым) issue. `cycle_id` — это
    сам `merged_unverified`-родитель: у родителя `remediated_by` ещё `None`
    (первый провал цикла) → `cycle_id = run_id` собственный; у его
    verify-потомков `remediated_by` указывает на того же родителя →
    `cycle_id` совпадает, и родитель с ЛЮБЫМ числом потомков делят ОДИН
    issue. `run_id` уже несёт `ws_id`-префикс (`<ws_id>-...`) — уникальность
    и читаемость slug'а сохраняются без явного `ws_id` в нём.

    Перед самим `gate_check_s8` — `sync-default` (круг 5, codex-ревью
    PR #88): `target_dir` без явного чекаута мог стоять на feature-ветке
    прогона, и authoritative-срез гейтил бы не default-ветку. Выполняется
    БЕЗУСЛОВНО на каждом заходе в этот шаг, пока `gate-authoritative` не
    `completed` — не только когда сам `sync-default` ещё не `completed`
    (круг 6, codex-ревью PR #88): между попытками мог пройти произвольный
    отрезок времени, за который default-ветка целевого репо могла уехать
    дальше, а локальный чекаут — устареть; `checkout_and_pull` дёшев и
    идемпотентен, так что журнал `sync-default` держится только для аудита,
    не как ветка пропуска.

    `s8-findings.txt` — ПРОИЗВОДНЫЙ от журнала, не источник истины (круг 8,
    codex-ревью PR #88): op `gate-authoritative` несёт `output` в результате
    (`op_complete(..., exit=N, output=...)`), и findings-текст всегда
    пересобирается из этих полей и перезаписывается на диск — и на свежем
    провале, и на resume. Раньше файл писался ОДИН раз, после
    `op_complete`; гибель между этими двумя шагами оставляла op `completed`
    на диске без файла, и resume падал на `read_text()`
    (`FileNotFoundError`) вместо того, чтобы довести fail-путь до конца.
    """
    from governance import act_status
    from governance.act_time import Unavailable

    key = "gate-authoritative"
    findings_path = run_dir(state.run_id) / "s8-findings.txt"
    gate_op = state.ops.get(key)

    if (
        gate_op is not None
        and gate_op["status"] == "completed"
        and gate_op.get("exit") == 0
    ):
        # Решение владельца 01.11: сохранённый зелёный S8 — успех без полного
        # пути; для `review/v1` — только при актуальном допуске всех узлов,
        # иначе гейт заново.
        refusal = act_status.noop_refusal(state, ops, _wave_dag())
        if refusal is not None:
            print(
                "S8: the saved gate is not accepted — the review/v1 admission "
                f"is not confirmed ({refusal}); running the gate again"
            )
            # d2: допуск утрачен — прогон не завершён; нетерминальный статус
            # сохраняется (`op_start` пишет состояние) ДО любого шага,
            # способного упасть
            state.status = "running"
            op_start(state, key)
            gate_op = state.ops[key]

    if gate_op is not None and gate_op["status"] == "completed":
        if gate_op.get("exit") == 0:
            # Резюме между write-ahead `op_complete(gate-authoritative)` и
            # финальным `state.status = "completed"` (круг 6, codex-ревью
            # PR #88): op на диске уже `completed`, но статус ещё "running" —
            # довести до конца, не оставлять прогон вечно "running".
            if state.status != "completed":
                state.status = "completed"
                save(state)
                _drop_wave_branches(state, ops)
            return True
        findings = _s8_findings_text(gate_op.get("exit"), gate_op.get("output", ""))
        findings_path.write_text(findings, encoding="utf-8")
    else:
        sync_key = "sync-default"
        _ensure_started(state, sync_key)
        base_ref = state.base_ref or "master"
        try:
            ops.checkout_and_pull(state.target_dir, base_ref)
        except RuntimeError as exc:
            print(f"_step_s8: checkout_and_pull({base_ref!r}) failed: {exc}")
            return False
        op_complete(state, sync_key)
        # Дерево, на котором S8 ФАКТИЧЕСКИ исполняется (#392, D2). Это НЕ
        # `state.head`: тот — результат мержа, про прошлое и неизменен, а
        # база могла уехать между мержем и гейтом, и у повторного resume
        # уедет дальше. Величина того же типа — SHA КОММИТА, иначе
        # неравенство с `head` не доказывало бы продвижение базы.
        # Момент: ПОСЛЕ успешного чекаута, перед вызовом гейта.
        try:
            tree_sha = ops.head_sha(state.target_dir, base_ref)
        except Exception as exc:  # noqa: BLE001 — примитив может отказать
            # Ревью #393 (блокирующее): раньше отказ глотался, и шаг шёл
            # дальше с `tree_sha=None` — прогон мог стать `completed` без
            # ответа на вопрос «на чём проверяли». Теперь стоп ДО гейта,
            # статус не меняется: шаг resumable, повтор штатный.
            print(f"_step_s8: head_sha({base_ref!r}) failed: {exc}")
            return False
        if not tree_sha:
            print(
                f"_step_s8: head_sha({base_ref!r}) returned nothing — the run "
                "tree is not established, the gate is not started"
            )
            return False
        _ensure_started(state, key)
        # Прибрать verdict-файл ПРЕДЫДУЩЕЙ попытки до запуска гейта
        # (приёмка PR #114, круг 2): иначе harvested=True после гейта мог
        # бы означать «нашёлся старый файл», маскируя отсутствие артефакта
        # текущего вызова. Старый файл сохраняется в run_dir как *.stale.
        ops.collect_gate_verdicts(
            state.target_dir,
            str(run_dir(state.run_id) / "s8-gate-verdicts.stale.jsonl"),
        )
        gate = act_status.gate_run(
            state,
            ops,
            _wave_dag(),
            candidate=False,
            out=run_dir(state.run_id) / "node-status-s8.json",
        )
        if isinstance(gate, Unavailable):
            print(
                f"S8: act mode not established — {gate.reason}; step stopped "
                "(resumable)"
            )
            return False
        act_mode, provider = gate
        exit_code, output = ops.gate_check_s8(
            state.target_dir,
            state.bundle_dir,
            state.profile,
            act_mode=act_mode,
            node_status=provider,
        )
        # Ретроспектива 2026-09-02 (@id:runner-s8-verdicts-cleanup):
        # --emit-verdicts оставляет .steward/gate_verdicts.jsonl в корне
        # целевого репо — грязный чекаут спотыкает dirty-гард task_bridge
        # на следующем шаге конвейера. Evidence переезжает в run_dir —
        # и на успехе, и на провале, до ветвления по exit_code. После
        # pre-clean выше True доказуемо означает «файл создан ЭТИМ
        # вызовом гейта».
        harvested = ops.collect_gate_verdicts(
            state.target_dir,
            str(run_dir(state.run_id) / "s8-gate-verdicts.jsonl"),
        )
        if exit_code == 0:
            # Verdicts — обязательный артефакт authoritative-фиксации
            # (спека §5; приёмка PR #114): зелёный exit без файла — не
            # успех, а неполный результат гейта. Fail-closed стоп до
            # op_complete — шаг остаётся resumable для разбирательства.
            if not harvested:
                print(
                    "_step_s8: gate-check returned 0, but "
                    ".steward/gate_verdicts.jsonl was not created — stop "
                    "(verdicts are a mandatory artifact of S8)"
                )
                return False
            op_complete(state, key, exit=exit_code, tree_sha=tree_sha)
            state.status = "completed"
            save(state)
            _drop_wave_branches(state, ops)
            return True
        op_complete(state, key, exit=exit_code, output=output, tree_sha=tree_sha)
        findings = _s8_findings_text(exit_code, output)
        findings_path.write_text(findings, encoding="utf-8")

    # cycle_id — идентичность remediation-цикла (round 4): сам
    # merged_unverified-родитель, не ws_id (см. докстринг выше).
    cycle_id = state.remediated_by or state.run_id
    issue_title = f"beh-remediation: {state.subject} ({state.ws_id})"
    body_prefix = f"slug: beh-remediation-{cycle_id}"
    issue_body = f"{body_prefix}\nfrom: devtools#{state.run_id}\n\n{findings}"

    issue_key = "remediation-issue"
    issue_status = op_status(state, issue_key)
    if issue_status != "completed":
        if issue_status != "started":
            op_start(state, issue_key)
        try:
            existing = ops.find_issue(state.repo_slug, body_prefix)
        except RuntimeError as exc:
            print(f"_step_s8: find_issue reconciliation failed: {exc}")
            return False
        if existing is not None:
            op_complete(state, issue_key, number=existing)
        else:
            number = ops.create_issue(state.repo_slug, issue_title, issue_body)
            op_complete(state, issue_key, number=number)

    # Безусловный фолл-through сюда с обеих веток выше (свежий провал и
    # резюме на уже-completed(exit!=0) gate-authoritative) — второе окно
    # круга 6: гибель между `op_complete(gate-authoritative)` и этой строкой
    # оставляла бы run вечно "running", если бы тут был досрочный return;
    # его нет, так что fail-путь всегда доводится до конца независимо от
    # того, каким статус пришёл на вход функции.
    state.status = "merged_unverified"
    save(state)
    return False


def _print_status(state: RunState) -> None:
    """Человекочитаемый дамп `RunState` для `start`/`resume`/`verify`/`status`."""
    print(f"run_id:        {state.run_id}")
    print(f"status:        {state.status}")
    print(f"subject:       {state.subject}")
    print(f"repo:          {state.repo} ({state.repo_slug})")
    print(f"ws_id:         {state.ws_id}")
    print(f"branch:        {state.branch or '-'}")
    print(f"pr:            {state.pr if state.pr is not None else '-'}")
    if state.remediated_by:
        print(f"remediated_by: {state.remediated_by}")
    if state.status == "brief_ready" and not _QUIET_HINTS.get():
        print(f"next:          make brief-propose RUN={state.run_id}")
    print("ops:")
    for key in sorted(state.ops):
        op = state.ops[key]
        details = ", ".join(f"{k}={v}" for k, v in op.items() if k != "status")
        suffix = f" ({details})" if details else ""
        print(f"  {key}: {op['status']}{suffix}")


# Порядок шагов конвейера (спека sequential-node-approval §3.1/S10):
# S1–S4 per-wave + edge-check, затем шаг candidate (публикация заявки
# волны) и ожидание человека. Прежний путь бандл-PR удалён (S13).
#: Единственный конвейер (S13, 2026-09-23): прежний путь удалён.
_STEPS = (
    _step_interview,
    _step_branch,
    _step_materialize_brief,
    _step_authoring,
    _step_commit,
    _step_gate,
    _step_edge,
    _step_candidate,
)


#: Проверка стопа (D2); тесты подменяют, как `_SLEEP` (conftest — «пускать»).
_HALT_GATE: Callable[[str], halt_gate.HaltedError | None] = halt_gate.refusal


def _refuse_if_halted(repo_slug: str) -> None:
    """D2: НОВАЯ работа не начинается под стопом — бросает HaltedError.

    Зовётся из самих start / verify / reopen, а не из CLI: `spec_loop` и
    консоль вызывают их напрямую, и гейт в `main()` они обходили (ревью
    devtools#531). resume продолжает допущенный прогон — он дорабатывает
    (спека плоскости управления §6.1), его мерж остановят форджа и
    merge-pr.sh.
    """
    refusal = _HALT_GATE(repo_slug)
    if refusal is not None:
        raise refusal


def main(argv: list[str] | None = None) -> int:
    try:
        return _main(argv)
    except halt_gate.HaltedError as err:
        # Коды — как у merge-pr.sh: 6 стоп действует, 2 стоп не прочитан.
        print(err, file=sys.stderr)
        return err.exit_code
    except df_config.ConfigError as exc:
        print(f"runner: DarkFactory config: {exc}", file=sys.stderr)
        return 2
    except ModeMismatchError as exc:
        print(f"runner: {exc}", file=sys.stderr)
        return 2


def _main(argv: list[str] | None = None) -> int:
    """CLI: `python -m governance.runner start|resume|verify|status ...`.

    Все команды, кроме `status` (только читает `run.json`), строят `RealOps` —
    единственную точку внешних эффектов (git/gh/codex/gate-check, спека §5/§8).
    """
    parser = argparse.ArgumentParser(
        description=(
            "Governance runner: the step machine of the behaviour pipeline "
            "(run, resume, verify); every external effect is a journaled operation."
        )
    )
    sub = parser.add_subparsers(dest="command", required=True)

    start_p = sub.add_parser("start", help="a new run, advance() at once (S0..)")
    start_p.add_argument("--subject", required=True)
    start_p.add_argument("--repo", required=True)
    start_p.add_argument("--repo-slug", required=True)
    start_p.add_argument("--ws-id", required=True)
    start_p.add_argument("--target-dir", required=True)
    start_p.add_argument(
        "--bundle-dir", default=None, help="default workstreams/<ws-id>/spec"
    )
    start_p.add_argument("--profile", default="profiles/team-exp.yaml")
    start_p.add_argument("--merge-authority", default=None, choices=["human"])
    start_p.add_argument(
        "--author-backend",
        default="codex",
        choices=["codex", "disp"],
    )
    # Обе формы заведены с самого начала (BooleanOptionalAction) — и
    # именно поэтому флип дефолта срезом 3 не осиротил ни одной уже
    # записанной команды: переименования не потребовалось.
    start_p.add_argument(
        "--allow-legacy-dt",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="accept a decomposition without dt_contract_version (off by "
        "default: authoring emits version 2, and its "
        "absence means a foreign or old bundle)",
    )
    start_p.add_argument(
        "--run-id", default=None, help="default <ws-id>-<3 random hex bytes>"
    )
    start_p.add_argument(
        "--authoring",
        default="waves",
        choices=["waves"],
        help="waves is the only mode (S13, 2026-09-23): bundle nodes "
        "are approved in waves by DAG levels, each wave with its own "
        "candidate-PR. The flag is still accepted — it is in scripts and "
        "docs; `legacy` is rejected by argparse with the list of allowed "
        "values, not silently",
    )

    resume_p = sub.add_parser("resume", help="pick up a saved run")
    resume_p.add_argument("--run-id", required=True)

    reopen_p = sub.add_parser(
        "reopen", help="reopen an approved node of a wave run (S11)"
    )
    reopen_p.add_argument("--run-id", required=True)
    reopen_p.add_argument("--node", required=True, metavar="NODE-ID")
    reopen_p.add_argument(
        "--manual",
        action="store_true",
        help="do not author again: stopped_author, the operator puts the node file",
    )

    verify_p = sub.add_parser(
        "verify", help="verification run for a merged_unverified parent"
    )
    verify_p.add_argument("--parent", required=True, help="run_id of the parent")
    verify_p.add_argument(
        "--run-id",
        default=None,
        help="run_id of the descendant; by default the deterministic "
        "<parent>-v<N> (round 5) — serializes concurrent verify calls",
    )

    status_p = sub.add_parser("status", help="human-readable dump of run.json")
    status_p.add_argument("--run-id", required=True)

    args = parser.parse_args(argv)

    if args.command == "status":
        _print_status(load(args.run_id))
        return 0

    ops = RealOps()
    if args.command == "start":
        # Дефолтный run_id строится из ws_id — валидируем ws_id ДО генерации
        # (круг 12): битый ws_id иначе протащил бы `../`/`/` дальше в
        # автосгенерированный run_id (там его тоже поймает `run_dir()`, но
        # с менее внятным сообщением об ошибке).
        if args.run_id is None:
            validate_id_component(args.ws_id, label="ws_id")
        run_id = args.run_id or f"{args.ws_id}-{os.urandom(3).hex()}"
        lock_id = run_id
    elif args.command == "verify":
        lock_id = args.parent
    else:
        lock_id = args.run_id
    try:
        with rl.run_lock(lock_id) as lock:
            state = _run_command(args, ops, lock)
    except rl.LockBusy as exc:
        print(f"runner: {exc}", file=sys.stderr)
        return 1
    _print_status(state)
    return 0


def _run_command(args: argparse.Namespace, ops: Ops, lock: rl.RunLock) -> RunState:
    """Изменяющая подкоманда CLI под блокировкой точки входа (§11.4.5)."""
    if args.command == "start":
        bundle_dir = args.bundle_dir or f"workstreams/{args.ws_id}/spec"
        return start(
            subject=args.subject,
            repo=args.repo,
            repo_slug=args.repo_slug,
            ws_id=args.ws_id,
            target_dir=args.target_dir,
            bundle_dir=bundle_dir,
            profile=args.profile,
            run_id=lock.run_id,
            ops=ops,
            merge_authority=args.merge_authority,
            author_backend=args.author_backend,
            allow_legacy_dt=args.allow_legacy_dt,
            authoring=args.authoring,
            lock=lock,
        )
    if args.command == "resume":
        return resume(args.run_id, ops, lock=lock)
    if args.command == "reopen":
        return reopen(args.run_id, args.node, ops, manual=args.manual, lock=lock)
    return verify(args.parent, ops, args.run_id, lock=lock)


if __name__ == "__main__":
    raise SystemExit(main())
