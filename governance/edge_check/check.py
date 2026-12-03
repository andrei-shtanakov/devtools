"""Одна проверка целиком: вход → запрос → ревьюер → валидация → запись.

Вердикт вычисляется механически по объявленной политике серьёзности: модель
классифицирует находку, итог выводит инструмент (спека §4.2, §5.4).
"""

from __future__ import annotations

import tempfile
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from governance.edge_check import inputs as inputs_mod
from governance.edge_check import prompt as prompt_mod
from governance.edge_check import response as response_mod
from governance.edge_check import reviewer as reviewer_mod
from governance.edge_check import rules as rules_mod
from governance.edge_check.rules import EdgeCheckError

SCHEMA_VERSION = 1


def decide(ruleset: rules_mod.RuleSet, response: response_mod.Response) -> str:
    """`FAIL` при блокирующей находке или пункте, не покрытом замечаниями.

    Пункт со статусом `fail`, у которого есть находки и все они
    совещательного класса (`advisory`), итог не валит: находки остаются
    замечаниями при `PASS` — так политика серьёзности ребра действует, а не
    перекрывается статусом пункта (devtools#728, W2 живого прогона на
    Linux: три `minor` давали FAIL). Всё прочее, что не `pass`, — `FAIL`:
    пункт без находок, `insufficient` («входа недостаточно»), `fail` без
    причины и незнакомый статус — неизвестность не красится зелёным
    находкой-замечанием (ревью #730). Признак нехватки входа — статус в
    структуре ответа, не слова в причине: подстрока ловила и «детализировано
    недостаточно», возвращая ложный FAIL (ревью #730, круг 2).
    """
    if any(f.cls in ruleset.severity.blocking for f in response.findings):
        return "FAIL"
    # Блокирующих нет: все оставшиеся находки — advisory (класс уже сверен
    # с объявленным перечнем при разборе ответа).
    remarked = {f.rule_id for f in response.findings}
    if any(
        c.status != "pass" and not _remark_only(c, remarked) for c in response.criteria
    ):
        return "FAIL"
    return "PASS"


#: Статус пункта «судить нечем» (инструкция v1): всегда `FAIL`.
STATUS_INSUFFICIENT = "insufficient"


def _remark_only(c: response_mod.Criterion, remarked: set[str]) -> bool:
    """Провал пункта — лишь замечания: `fail` с причиной и находками по нему.

    `STATUS_INSUFFICIENT` и любой другой статус сюда не проходят.
    """
    if c.status == STATUS_INSUFFICIENT:
        return False
    return c.status == "fail" and c.id in remarked and bool(c.reason.strip())


def _now() -> str:
    return datetime.now(UTC).isoformat()


def run_check(
    edge_id: str,
    bundle_dir: Path,
    subject: list[Path],
    bases: list[tuple[str, Path]],
    *,
    contracts_dir: Path,
    model: str,
    effort: str | None = None,
    timeout: int = 600,
    call: Callable[[str], str] | None = None,
    lookup: Callable[[dict], dict | None] | None = None,
    lang: str = "ru",
) -> dict:
    """Провести одну проверку ребра и вернуть запись результата (спека §4.3).

    Неизвестное ребро (`unknown_edge`) вылетает наружу — его ловит задача 7.
    Любой другой `EdgeCheckError` превращается в запись с `verdict: "ERROR"`.
    Параметр `call` — публичный, и контракт не зависит от того, что именно
    он бросает: сбой вызова ревьюера любого типа тоже даёт `ERROR` (код
    `reviewer_failed`), как и сбой разбора его ответа (код `invalid_response`).

    `lookup` — действующий результат по ключу D9 (devtools#445): зовётся,
    когда вход ребра уже посчитан (subject, основания, отсутствия,
    `check_identity`), но модель ещё не вызвана. Вернул запись — она и есть
    результат, без нового вызова и без новой попытки.

    `lang` — язык заголовков запроса (`prompt.build_prompt`); каталог правил
    выбирает вызывающий (`contracts_dir`).
    """
    started = _now()
    attempt_id = uuid.uuid4().hex
    ruleset = rules_mod.load_rules(edge_id, contracts_dir)

    record: dict = {
        "schema_version": SCHEMA_VERSION,
        "edge": edge_id,
        "attempt_id": attempt_id,
        "started_at": started,
        "check_identity": ruleset.identity,
        "rules": {
            "id": edge_id,
            "items": [[i.id, i.text] for i in ruleset.items],
        },
        "reviewer": {
            "harness": "claude",
            "harness_version": None,
            "model": model,
            "model_id": None,
            "effort": effort,
            "env_passthrough": [],
        },
        "subject": [],
        "bases": [],
        "absence": [],
        "criteria": [],
        "findings": [],
    }

    def finish(verdict: str, *, code: str = "", reason: str = "") -> dict:
        record["verdict"] = verdict
        record["finished_at"] = _now()
        if code:
            record["error_code"] = code
        if reason:
            record["reason"] = reason
        return record

    try:
        prepared = inputs_mod.prepare_input(ruleset, bundle_dir, subject, bases)
    except EdgeCheckError as exc:
        return finish("ERROR", code=exc.code, reason=str(exc))

    record["subject"] = [
        {"role": f.role, "path": f.path, "sha256": f.sha256, "size": f.size}
        for f in prepared.files
        if f.role == "subject"
    ]
    record["bases"] = [
        {"role": f.role, "path": f.path, "sha256": f.sha256, "size": f.size}
        for f in prepared.files
        if f.role != "subject"
    ]
    record["absence"] = [
        {"path": a.path, "rule_id": a.rule_id} for a in prepared.absences
    ]

    if lookup is not None:
        reused = lookup(record)
        if reused is not None:
            return reused

    if not prepared.applicable:
        ids = ", ".join(a.rule_id for a in prepared.absences)
        return finish("N/A", reason=f"basis is missing, allowed by rule {ids}")

    try:
        built = prompt_mod.build_prompt(ruleset, prepared, lang=lang)
    except EdgeCheckError as exc:
        return finish("ERROR", code=exc.code, reason=str(exc))

    record["context"] = {
        "unit": built.measure.unit,
        "method": built.measure.method,
        "size": built.measure.size,
        "estimate_tokens": built.measure.estimate_tokens,
        "reserve_tokens": built.measure.reserve_tokens,
        "limit_tokens": built.measure.limit_tokens,
    }

    if call is None:
        schema = contracts_dir / "response-schema.json"
        argv = reviewer_mod.reviewer_argv(model, schema, effort)
        # I3: версия харнесса и состав allowlist окружения — в запись, а не
        # молчанием; фактический model_id (если конверт его несёт)
        # проставляется ниже, после разбора ответа. reviewer_env() считаем
        # один раз и переиспользуем в вызове, а не пересчитываем внутри
        # run_reviewer вторым обращением к os.environ.
        subprocess_env = reviewer_mod.reviewer_env()
        record["reviewer"]["harness_version"] = reviewer_mod.harness_version()
        record["reviewer"]["env_passthrough"] = sorted(subprocess_env)

        def call_real(text: str) -> str:
            with tempfile.TemporaryDirectory(prefix="edge-check-") as tmp:
                return reviewer_mod.run_reviewer(
                    text, argv, Path(tmp), timeout, env=subprocess_env
                )

        call = call_real

    try:
        raw = call(built.text)
    except EdgeCheckError as exc:
        return finish("ERROR", code=exc.code, reason=str(exc))
    except Exception as exc:  # noqa: BLE001 — контракт `call` произволен
        return finish(
            "ERROR",
            code="reviewer_failed",
            reason=f"the reviewer failed ({type(exc).__name__}): {exc}",
        )

    try:
        parsed = response_mod.parse_response(raw, ruleset, prepared)
    except EdgeCheckError as exc:
        return finish("ERROR", code=exc.code, reason=str(exc))
    except Exception as exc:  # noqa: BLE001 — контракт разбора не гарантирован
        return finish(
            "ERROR",
            code="invalid_response",
            reason=f"parsing the response failed ({type(exc).__name__}): {exc}",
        )

    record["reviewer"]["model_id"] = parsed.model_id
    record["criteria"] = [
        {"id": c.id, "status": c.status, "reason": c.reason} for c in parsed.criteria
    ]
    record["findings"] = [
        {
            "rule_id": f.rule_id,
            "class": f.cls,
            "location": {"path": f.path, "lines": list(f.lines)},
            "statement": f.statement,
        }
        for f in parsed.findings
    ]
    return finish(decide(ruleset, parsed))
