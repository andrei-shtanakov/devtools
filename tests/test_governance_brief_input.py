"""Discovery brief intake and portable source-layer layout."""

from __future__ import annotations

from pathlib import Path

import pytest

from governance import brief_input
from governance.stale_adapter import blob_sha1_bytes


def customer_brief(*, status: str = "draft", validation: str = "pass") -> str:
    return f"""\
---
spec_stage: discovery
status: {status}
version: 1
generated_by: discovery-agent@test
generated_at: 2026-09-13
validation: {validation}
owner_role: product
schema: discovery-brief
schema_version: 1
feeds: [charter, requirements]
interview:
  frame: customer
  sessions:
    - participant_role: product-owner
coverage:
  goals: covered
  personas: covered
  jobs: covered
  functions: covered
  nfr: covered
  constraints: covered
  success_metrics: covered
  out_of_scope: covered
  gate_passed: true
open_questions: 0
blocking_open_questions: 0
conflicts: 0
traces_to: []
---

# Brief

- **G-01** Goal
- **P-01** `owns: process, data, quality, operations` Persona
- **J-01** `traces: [G-01]` Job

#### FR-01: Feature `traces: [G-01, J-01]`
**Priority**: Must
**Acceptance**: works

#### NFR-01: Safety `traces: [CON-01]`
**Category**: perf, cost
**Target**: 0 записей в чужие файлы

- **CON-01** Constraint
- **M-01** `traces: [G-01]` Metric
- **OUT-01** Not in scope

## Translation table

| Слова заказчика | Категория | Ограничение | Допущение | Подтверждает | Срок |
|---|---|---|---|---|---|
| должно работать | делать | FR-01 | — | — | — |
| не писать в чужое | не делать | OUT-01 | — | — | — |
| недорого | стоить | NFR-01 | — | — | — |
| ничего не ломать | доказывать | NFR-01 | — | — | — |
"""


def engineer_brief(ref: str = "customer.md") -> str:
    return f"""\
---
spec_stage: discovery
status: draft
version: 1
generated_by: discovery-agent@test
generated_at: 2026-09-13
validation: pass
owner_role: architect
schema: discovery-brief
schema_version: 1
feeds: [system-assessment, tech-selection]
interview:
  frame: engineer
  sessions:
    - participant_role: platform-engineer
coverage:
  systems: covered
  interfaces: covered
  constraints: covered
  arch_preferences: covered
  risks: covered
  feasibility_review: covered
  gate_passed: true
open_questions: 0
blocking_open_questions: 0
conflicts: 0
traces_to: [{ref}]
---

# Engineer brief

- **S-01** System
- **IF-01** `traces: [S-01]` Interface
- **CON-01** Constraint
- **AP-01** `traces: [S-01, CON-01]` Preference
- **RK-01** Risk

## Feasibility

- FR-01 is feasible.
"""


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_customer_pass_and_warning_only_are_accepted(tmp_path: Path) -> None:
    path = _write(tmp_path / "brief.md", customer_brief())

    source = brief_input.inspect_brief(path)

    assert source.frame == "customer"
    assert source.primary_rel == "00-discovery/brief.md"
    assert source.requirements_rel == source.primary_rel
    assert source.source_paths == (source.primary_rel,)


def test_customer_path_trace_is_rejected_before_materialization(
    tmp_path: Path,
) -> None:
    notes = tmp_path / "notes/context.md"
    notes.parent.mkdir()
    notes.write_text("context\n", encoding="utf-8")
    path = _write(
        tmp_path / "brief.md",
        customer_brief().replace("traces_to: []", "traces_to: [notes/context.md]"),
    )

    with pytest.raises(brief_input.BriefInputError, match="with path traces_to"):
        brief_input.inspect_brief(path)


def test_customer_scalar_path_trace_is_rejected_before_materialization(
    tmp_path: Path,
) -> None:
    notes = tmp_path / "notes/context.md"
    notes.parent.mkdir()
    notes.write_text("context\n", encoding="utf-8")
    path = _write(
        tmp_path / "brief.md",
        customer_brief().replace("traces_to: []", "traces_to: notes/context.md"),
    )

    with pytest.raises(brief_input.BriefInputError, match="with path traces_to"):
        brief_input.inspect_brief(path)


def test_invalid_customer_is_rejected_with_gate_id(tmp_path: Path) -> None:
    path = _write(tmp_path / "brief.md", customer_brief(validation="pending"))

    with pytest.raises(brief_input.BriefInputError, match="GC-15"):
        brief_input.inspect_brief(path)


@pytest.mark.parametrize(
    ("v12_form", "gate_id"),
    [
        (lambda t: t.split("\n## Translation table")[0] + "\n", "GC-18"),
        (lambda t: t.replace("**Category**: perf, cost\n", ""), "GC-20"),
        (
            lambda t: t.replace("`owns: process, data, quality, operations` ", ""),
            "GC-21",
        ),
    ],
    ids=["no-translation-table", "no-nfr-category", "no-owners"],
)
def test_customer_brief_v12_form_is_rejected(
    tmp_path: Path, v12_form, gate_id: str
) -> None:
    """Контракт v1.3: бриф заказчика без translation table, `**Category**`
    у NFR или владельцев `owns:` — не допускается (ревью #780)."""
    text = v12_form(customer_brief())
    assert text != customer_brief()
    path = _write(tmp_path / "brief.md", text)

    with pytest.raises(brief_input.BriefInputError, match=gate_id):
        brief_input.inspect_brief(path)


def test_consistent_gate_failed_customer_is_rejected_at_admission(
    tmp_path: Path,
) -> None:
    text = (
        customer_brief()
        .replace("  functions: covered", "  functions: missing")
        .replace("  gate_passed: true", "  gate_passed: false")
    )
    path = _write(tmp_path / "brief.md", text)

    with pytest.raises(brief_input.BriefInputError, match="admission"):
        brief_input.inspect_brief(path)


def test_blocking_question_is_rejected_at_admission(tmp_path: Path) -> None:
    text = (
        customer_brief()
        .replace("  gate_passed: true", "  gate_passed: false")
        .replace("blocking_open_questions: 0", "blocking_open_questions: 1")
    )
    path = _write(tmp_path / "brief.md", text)

    with pytest.raises(brief_input.BriefInputError, match="blocking_open_questions"):
        brief_input.inspect_brief(path)


def test_engineer_resolves_one_approved_customer(tmp_path: Path) -> None:
    customer = _write(
        tmp_path / "sources/customer.md", customer_brief(status="approved")
    )
    engineer = _write(tmp_path / "engineer.md", engineer_brief("sources/customer.md"))

    source = brief_input.inspect_brief(engineer)

    assert source.frame == "engineer"
    assert source.requirements_input == customer
    assert source.requirements_rel == "00-discovery/sources/customer.md"
    assert source.source_paths == (
        "00-discovery/brief.md",
        "00-discovery/sources/customer.md",
    )
    assert dict(source.source_blobs) == {
        "discovery-brief": blob_sha1_bytes(engineer.read_bytes()),
        "discovery-customer": blob_sha1_bytes(customer.read_bytes()),
    }


@pytest.mark.parametrize("ref", ["", "/tmp/customer.md", "../customer.md"])
def test_engineer_rejects_nonportable_upstream(tmp_path: Path, ref: str) -> None:
    _write(tmp_path / "customer.md", customer_brief(status="approved"))
    path = _write(tmp_path / "engineer.md", engineer_brief(ref))

    with pytest.raises(brief_input.BriefInputError):
        brief_input.inspect_brief(path)


def test_engineer_rejects_draft_or_non_customer_upstream(tmp_path: Path) -> None:
    _write(tmp_path / "customer.md", customer_brief(status="draft"))
    path = _write(tmp_path / "engineer.md", engineer_brief())

    with pytest.raises(brief_input.BriefInputError, match="approved"):
        brief_input.inspect_brief(path)


def test_engineer_rejects_customer_upstream_with_path_traces(
    tmp_path: Path,
) -> None:
    notes = tmp_path / "notes/context.md"
    notes.parent.mkdir()
    notes.write_text("context\n", encoding="utf-8")
    customer = customer_brief(status="approved").replace(
        "traces_to: []", "traces_to: [notes/context.md]"
    )
    _write(tmp_path / "customer.md", customer)
    path = _write(tmp_path / "engineer.md", engineer_brief())

    with pytest.raises(brief_input.BriefInputError, match="with path traces_to"):
        brief_input.inspect_brief(path)


def test_engineer_rejects_multiple_path_refs(tmp_path: Path) -> None:
    _write(tmp_path / "customer.md", customer_brief(status="approved"))
    _write(tmp_path / "other.md", customer_brief(status="approved"))
    text = engineer_brief().replace(
        "traces_to: [customer.md]", "traces_to: [customer.md, other.md]"
    )
    path = _write(tmp_path / "engineer.md", text)

    with pytest.raises(brief_input.BriefInputError, match="exactly one"):
        brief_input.inspect_brief(path)


def test_materialize_preserves_bytes_and_is_reinspectable(tmp_path: Path) -> None:
    source_root = tmp_path / "input"
    customer = _write(
        source_root / "nested/customer.md", customer_brief(status="approved")
    )
    engineer = _write(source_root / "engineer.md", engineer_brief("nested/customer.md"))
    source = brief_input.inspect_brief(engineer)
    target = tmp_path / "target"

    brief_input.materialize(source, target, "workstreams/ws/spec")

    primary_out = target / "workstreams/ws/spec/00-discovery/brief.md"
    customer_out = target / "workstreams/ws/spec" / source.requirements_rel
    assert primary_out.read_bytes() == engineer.read_bytes()
    assert customer_out.read_bytes() == customer.read_bytes()
    restored = brief_input.inspect_materialized(target, "workstreams/ws/spec")
    assert restored.as_state() == source.as_state()


def test_intake_rejects_crlf_before_descriptor_is_created(tmp_path: Path) -> None:
    data = customer_brief().replace("\n", "\r\n").encode("utf-8")
    path = tmp_path / "brief.md"
    path.write_bytes(data)

    with pytest.raises(brief_input.BriefInputError, match="CR/CRLF"):
        brief_input.inspect_brief(path)


def test_materialized_tamper_is_detected(tmp_path: Path) -> None:
    path = _write(tmp_path / "brief.md", customer_brief())
    source = brief_input.inspect_brief(path)
    target = tmp_path / "target"
    brief_input.materialize(source, target, "workstreams/ws/spec")
    (target / "workstreams/ws/spec/00-discovery/brief.md").write_text(
        customer_brief().replace("Goal", "Changed"), encoding="utf-8"
    )

    assert (
        brief_input.inspect_materialized(target, "workstreams/ws/spec").as_state()
        != source.as_state()
    )


def _requirements() -> str:
    return """\
#### FR-01: Feature
**Priority**: Must

#### NFR-01: Safety
**Priority**: Should
"""


def test_requirements_findings_accepts_exact_source_coverage() -> None:
    assert brief_input.requirements_findings(customer_brief(), _requirements()) == []


@pytest.mark.parametrize(
    ("requirements", "needle"),
    [
        (
            _requirements().replace("#### NFR-01: Safety\n**Priority**: Should\n", ""),
            "NFR-01: 0 declarations found in requirements",
        ),
        (
            _requirements() + "\n#### FR-01: Duplicate\n**Priority**: Must\n",
            "FR-01: 2 declarations found in requirements",
        ),
        (
            _requirements().replace("**Priority**: Must", "**Priority**: Should"),
            "source Priority Must is lowered",
        ),
        (
            _requirements().replace("#### FR-01:", "### FR-01:"),
            "does not match the machine grammar",
        ),
    ],
)
def test_requirements_findings_named_failures(
    requirements: str,
    needle: str,
) -> None:
    findings = brief_input.requirements_findings(customer_brief(), requirements)
    assert any(needle in finding for finding in findings)


def test_requirements_findings_rejects_duplicate_source_id() -> None:
    duplicated = customer_brief() + "\n#### FR-01: duplicate\n**Priority**: Must\n"

    findings = brief_input.requirements_findings(duplicated, _requirements())

    assert any("discovery source declares the id 2 times" in item for item in findings)


def test_descriptor_source_paths_narrows_shape() -> None:
    assert brief_input.descriptor_source_paths({"source_paths": ["a", "b"]}) == [
        "a",
        "b",
    ]
    assert brief_input.descriptor_source_paths({}) == []
    for bad in (["a", 1], "a"):
        with pytest.raises(ValueError, match="source_paths"):
            brief_input.descriptor_source_paths({"source_paths": bad})


def test_descriptor_source_blobs_narrows_shape() -> None:
    assert brief_input.descriptor_source_blobs({"source_blobs": {"a": "x"}}) == {
        "a": "x"
    }
    assert brief_input.descriptor_source_blobs({}) == {}
    for bad in ({"a": 1}, ["a"]):
        with pytest.raises(ValueError, match="source_blobs"):
            brief_input.descriptor_source_blobs({"source_blobs": bad})


@pytest.mark.parametrize(
    "fn", [brief_input.descriptor_source_paths, brief_input.descriptor_source_blobs]
)
def test_required_missing_key_is_an_error(fn) -> None:
    """Ревью #530: для fail-closed гвардов «ключа нет» — неустановленный факт,
    а не «источников нет»; до сужения типов это был KeyError."""
    with pytest.raises(ValueError, match="is missing"):
        fn({}, required=True)
