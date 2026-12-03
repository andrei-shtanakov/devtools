"""closure_gate — потребитель стопа среза 1: [x] пункта плана требует закрытия.

Спека §7.1: пункт @id:X отмечен [x], и в репо есть charter схемы 2 с
plan_item todo://<repo>/X → рядом обязан лежать 90-acceptance-closure.md не
в состоянии blocked. Гейт живёт в CI репо-владельца; check-plan-fields.py
(сенсор без CI) может показывать то же только как предупреждение.

С 2a `traced` зелёный только со штампом, доказанным актом
(`acceptance_provenance`, спека §7.2a п.6); файл среза 1 без `status` —
зелёный с предупреждением лишь при графе на пине без человеческих критериев.
Нужны история git и чтение форджи (в CI — Task 9).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from plan_fields.parser import parse_todo

from governance import acceptance_provenance, charter_guard
from governance.frontmatter import split_frontmatter


def _closed_ids(repo: Path, name: str) -> set[str]:
    """Закрытые пункты TODO.md — тем же разбором, что dispatcher/fleet-граф
    (`declared_status: closed`), а не своим регэкспом.

    `name` у parse_todo — только в URI узлов; голые `id` от него не зависят.
    """
    todo = repo / "TODO.md"
    if not todo.exists():
        return set()
    doc = parse_todo(todo.read_text(encoding="utf-8"), repo=name)
    return {
        n["id"]
        for n in doc.get("nodes", [])
        # fail-closed: неизвестный declared_status — не open, значит done и
        # гейт его проверяет (unknown-as-green был бы дырой); тем же правилом,
        # что conductor/facts.py, conductor/graph.py, conductor/collect.py,
        # todo_context.py (review PR #545).
        if n.get("declared_status") != "open"
    }


def _binding_findings(ws: str, meta: dict, ch: charter_guard.Charter) -> list[str]:
    """Закрытие привязано к своему charter'у: `workstream`/`code` совпадают.

    #481 M-4b: на путях без штампа (срез 1, `language`) пин проверяется, а
    владелец — нет; скопированное закрытие с совпавшим пином зеленило бы
    чужой воркстрим. Штамп `accepted` проверяет `acceptance_provenance`.
    """
    out: list[str] = []
    if meta.get("workstream") != ws:
        out.append(f"{ws}: closure belongs to workstream {meta.get('workstream')!r}")
    if meta.get("code") != ch.code:
        out.append(f"{ws}: closure code {meta.get('code')!r} ≠ charter {ch.code}")
    return out


def gate_findings(
    repo: Path,
    *,
    slug: str | None = None,
    forge: acceptance_provenance.Forge | None = None,
) -> tuple[list[str], list[str]]:
    """(errors, warns) гейта `[x]`; `slug`/`forge` — для происхождения штампа.

    Имя репо в `plan_item` — из `slug` (#481 M-5), не из имени каталога;
    нет slug — находка на каждом charter'е схемы 2.
    """
    name = slug.rsplit("/", 1)[-1] if slug else None
    done = _closed_ids(repo, name or repo.name)
    errors: list[str] = []
    warns: list[str] = []
    for charter_path in sorted(repo.glob("workstreams/*/spec/00-charter.md")):
        ch = charter_guard.read_charter(charter_path.read_text())
        ws = charter_path.parent.parent.name
        # #481 M-3: пункт плана такого charter'а не установить — красный здесь
        # же, а не пропуск в расчёте на соседний шаг charter_guard.
        if ch.malformed:
            errors.append(f"{ws}: charter frontmatter does not parse")
            continue
        if ch.schema not in (1, 2):
            errors.append(
                f"{ws}: charter schema {ch.schema} is outside the vocabulary 1|2"
            )
            continue
        if ch.schema != 2:
            continue
        # тот же класс, что M-3 (терм. ревью #554): у charter'а схемы 2 без
        # пункта плана либо с пунктом не формы todo:// гейтовать нечего, и
        # это красный здесь же; сырое YAML-значение — к строке, как в
        # charter_guard, иначе int/список роняли match трейсбеком.
        if not ch.plan_item:
            errors.append(f"{ws}: schema 2 requires plan_item")
            continue
        m = charter_guard.PLAN_ITEM_RE.match(str(ch.plan_item))
        if m is None:
            errors.append(f"{ws}: plan_item {ch.plan_item!r} is not todo://<repo>/<id>")
            continue
        if name is None:
            errors.append(f"{ws}: {charter_guard.UNKNOWN_REPO}: {ch.plan_item}")
            continue
        # #481 M-4a: пункт чужого репо — не пункт этого TODO (одноимённый `[x]`
        # здесь — другой пункт, правило §7.1 — `todo://<этот репо>/X`); сам
        # charter с чужим plan_item красит charter_guard.
        if m.group(1) != name or m.group(2) not in done:
            continue
        closure_path = charter_path.parent / "90-acceptance-closure.md"
        if not closure_path.exists():
            errors.append(f"@id:{m.group(2)} is [x], but {ws} has no closure file")
            continue
        try:
            meta, _ = split_frontmatter(closure_path.read_text())
        except ValueError as exc:
            # #481 M-2: названная находка вместо трейсбека из `main`
            errors.append(f"{ws}: closure frontmatter does not parse: {exc}")
            continue
        state = meta.get("closure")
        if state == "blocked":
            errors.append(
                f"@id:{m.group(2)} is [x], but the closure of {ws} is blocked"
            )
        elif state == "traced":
            status = meta.get("status")
            spec_dir = charter_path.parent.relative_to(repo).as_posix()
            if status == "accepted":
                errors += [
                    f"{ws}: {why}"
                    for why in acceptance_provenance.stamp_findings(
                        repo,
                        spec_dir,
                        closure_path.read_text(),
                        slug=slug,
                        forge=forge,
                    )
                ]
            elif status is not None:
                errors.append(
                    f"@id:{m.group(2)} is [x], but the acceptance of {ws} is not "
                    f"complete (status: {status!r} — no accepted stamp); "
                    "remove the item's [x] until the accepted stamp and restore "
                    "it after — otherwise the required oracle-gates will block "
                    "the merge of the proposal PR itself"
                )
            else:
                pin = meta.get("bundle_pin")
                current = acceptance_provenance.pin_current(repo, spec_dir, pin)
                need = (
                    acceptance_provenance.human_needed(repo, spec_dir, pin)
                    if current
                    else None
                )
                if bound := _binding_findings(ws, meta, ch):
                    errors += bound
                elif current is False:
                    errors.append(
                        f"{ws}: the closure is not for the current bundle "
                        "(nodes at the pin ≠ the revision)"
                    )
                elif need is None:
                    errors.append(
                        f"{ws}: bundle graph at the pin not read — "
                        "slice 1 closure without a stamp"
                    )
                elif need:
                    errors.append(
                        f"@id:{m.group(2)} is [x], but {ws} has human criteria — "
                        "the human signature was not obtained "
                        "(slice 1 closure without a stamp)"
                    )
                else:
                    warns.append(
                        f"{ws}: slice 1 closure without a stamp (test criteria only)"
                    )
        elif state == "not-applicable":
            reason = meta.get("not_applicable_reason")
            where = (
                f"spec-runner {meta.get('spec_runner_version')} on {meta.get('host')}"
            )
            spec_dir = charter_path.parent.relative_to(repo).as_posix()
            if reason == "spec-runner-version":
                # оракул выпущен с spec-runner v4.5.0 — всегда перегнать
                errors.append(
                    f"{ws}: not-applicable spec-runner-version ({where}) — rerun "
                    "the closure on a machine with spec-runner ≥ min"
                )
            elif reason == "schema-1":
                errors.append(
                    f"{ws}: the charter is schema 2 but the closure is schema-1: "
                    "rerun the closure"
                )
            elif reason == "language":
                pin = meta.get("bundle_pin")
                current = acceptance_provenance.pin_current(repo, spec_dir, pin)
                need = (
                    acceptance_provenance.human_needed(repo, spec_dir, pin)
                    if current
                    else None
                )
                if bound := _binding_findings(ws, meta, ch):
                    errors += bound
                elif current is False:
                    errors.append(f"{ws}: the closure is not for the current bundle")
                elif need is None:
                    errors.append(f"{ws}: bundle graph at the pin not read")
                elif need:
                    errors.append(
                        f"@id:{m.group(2)} is [x], but {ws} has human criteria and "
                        "the oracle is not applicable (language) — the signature "
                        "path for n/a comes in 2b"
                    )
                else:
                    warns.append(f"{ws}: the oracle is not applicable (language)")
            else:
                errors.append(
                    f"{ws}: not_applicable_reason {reason!r} is outside the "
                    "vocabulary language|schema-1|spec-runner-version"
                )
        else:
            errors.append(
                f"{ws}: closure {state!r} is outside the vocabulary "
                "traced|blocked|not-applicable"
            )
    return errors, warns


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="closure_gate")
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--repo-slug")
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    slug = charter_guard.resolve_slug(repo, args.repo_slug)
    errors, warns = gate_findings(
        repo, slug=slug, forge=acceptance_provenance.RealForge()
    )
    for w in warns:
        print(f"closure_gate: warning: {w}")
    if warns:
        print(f"closure_gate: warnings: {len(warns)}")
    for e in errors:
        print(f"closure_gate: error: {e}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
