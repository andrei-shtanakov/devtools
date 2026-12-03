"""Fail-closed intake and portable materialization of discovery briefs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal

from governance.discovery_contract import gate_check
from governance.stale_adapter import blob_sha1_bytes

PRIMARY_REL = "00-discovery/brief.md"


def descriptor_source_paths(
    descriptor: dict[str, object], *, required: bool = False
) -> list[str]:
    """`source_paths` дескриптора: список строк; неверная форма — ошибка.

    `required=True` — для fail-closed гвардов: отсутствующий ключ есть
    неустановленный факт, а не «источников нет» (ревью #530)."""
    raw = descriptor.get("source_paths")
    if raw is None:
        if required:
            raise ValueError("brief descriptor: source_paths is missing")
        return []
    if not isinstance(raw, list) or not all(isinstance(p, str) for p in raw):
        raise ValueError("brief descriptor: source_paths is not a list of strings")
    return list(raw)


def descriptor_source_blobs(
    descriptor: dict[str, object], *, required: bool = False
) -> dict[str, str]:
    """`source_blobs` дескриптора: имя → blob; неверная форма — ошибка;
    `required=True` — отсутствующий ключ тоже ошибка (см. выше)."""
    raw = descriptor.get("source_blobs")
    if raw is None:
        if required:
            raise ValueError("brief descriptor: source_blobs is missing")
        return {}
    if not isinstance(raw, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in raw.items()
    ):
        raise ValueError("brief descriptor: source_blobs is not a dict of strings")
    return dict(raw)


class BriefInputError(RuntimeError):
    """The discovery source cannot safely open a governance run."""


@dataclass(frozen=True)
class BriefSource:
    """Validated source files and their portable bundle destinations."""

    frame: Literal["customer", "engineer"]
    primary_input: Path
    primary_rel: str
    requirements_input: Path
    requirements_rel: str
    source_paths: tuple[str, ...]
    source_blobs: tuple[tuple[str, str], ...]

    def as_state(self) -> dict[str, object]:
        """JSON-safe descriptor; input-machine paths deliberately omitted."""
        return {
            "frame": self.frame,
            "primary": self.primary_rel,
            "requirements_source": self.requirements_rel,
            "source_paths": list(self.source_paths),
            "source_blobs": dict(self.source_blobs),
        }


def _read_bytes(path: Path) -> bytes:
    try:
        data = path.read_bytes()
        data.decode("utf-8")
        if b"\r" in data:
            raise BriefInputError(
                f"discovery-brief {path} uses CR/CRLF; "
                "the source input must be UTF-8 with LF so that git eol "
                "normalisation does not change the immutable blob after intake"
            )
        return data
    except BriefInputError:
        raise
    except (OSError, UnicodeError) as exc:
        raise BriefInputError(f"discovery-brief {path} cannot be read: {exc}") from exc


def _decode(data: bytes) -> str:
    """Decode UTF-8 and mirror Python text-mode newline normalization."""
    return data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def _gate(path: Path, text: str) -> gate_check.Brief:
    findings = gate_check.check(text, base_dir=path.parent)
    errors = [finding for finding in findings if finding.level == "error"]
    if errors:
        rendered = "\n".join(
            f"- {finding.rule} [{finding.ref}]: {finding.message}" for finding in errors
        )
        raise BriefInputError(f"discovery gate refused {path}:\n{rendered}")
    parsed = gate_check.parse_brief(text)
    if parsed is None:  # defensive: GC-01 above should already have refused
        raise BriefInputError(f"discovery-brief {path} was not parsed after gate pass")
    coverage = parsed.meta.get("coverage")
    gate_passed = coverage.get("gate_passed") if isinstance(coverage, dict) else None
    blocking = parsed.meta.get("blocking_open_questions")
    blocking_clear = (
        isinstance(blocking, int) and not isinstance(blocking, bool) and blocking == 0
    )
    if gate_passed is not True or not blocking_clear:
        raise BriefInputError(
            f"discovery admission refused {path}: "
            "coverage.gate_passed must be true and "
            "blocking_open_questions must be 0; "
            f"got gate_passed={gate_passed!r}, "
            f"blocking_open_questions={blocking!r}"
        )
    return parsed


def _portable_ref(raw: object) -> str:
    refs = [raw] if isinstance(raw, str) else raw
    if not isinstance(refs, list):
        raise BriefInputError("engineer traces_to must be a list of paths")
    path_refs = [
        ref
        for ref in refs
        if isinstance(ref, str) and ref.endswith(".md") and not ref.startswith("[[")
    ]
    if len(path_refs) != 1:
        raise BriefInputError(
            "engineer brief must carry exactly one customer *.md in traces_to"
        )
    ref = path_refs[0]
    pure = PurePosixPath(ref)
    if (
        not ref
        or "\\" in ref
        or pure.is_absolute()
        or ".." in pure.parts
        or pure.as_posix() == "brief.md"
    ):
        raise BriefInputError(
            f"engineer traces_to {ref!r} is not portable: a relative *.md "
            "without '..' and without a collision with brief.md is required"
        )
    return pure.as_posix()


def _resolve_like_gate(ref: str, base_dir: Path) -> Path | None:
    """Mirror GC-16 resolution without depending on a vendored private API."""
    root = base_dir.resolve()
    cursor = root
    while cursor.parent != cursor:
        if (cursor / ".git").exists():
            root = cursor
            break
        cursor = cursor.parent
    for anchor in (base_dir.resolve(), root):
        candidate = (anchor / ref).resolve()
        if candidate.is_file() and candidate.is_relative_to(root):
            return candidate
    return None


def _reject_customer_path_traces(meta: dict[str, object]) -> None:
    raw_traces = meta.get("traces_to") or []
    traces = [raw_traces] if isinstance(raw_traces, str) else raw_traces
    if isinstance(traces, list) and any(
        isinstance(ref, str) and ref.endswith(".md") and not ref.startswith("[[")
        for ref in traces
    ):
        raise BriefInputError(
            "customer brief with path traces_to is not supported: "
            "the source layer carries only the brief itself"
        )


def check_customer_upstream(path: Path, data: bytes) -> None:
    """Customer-бриф годится в upstream engineer'а (E1 и engineer-preflight §11.4.2 п.1).

    Байты уже прочитаны вызывающим (preflight читает файл оператора ОДИН раз):
    UTF-8 без CR, gate pass/`gate_passed`/блокеры (`_gate`), `frame: customer`,
    без путевых `traces_to`, `status: approved`. Происхождение подписи здесь НЕ
    проверяется — это `brief_provenance` (§11.4.2 п.2–7).
    """
    if b"\r" in data:
        raise BriefInputError(f"upstream {path} uses CR/CRLF; LF is required")
    try:
        text = data.decode("utf-8")
    except UnicodeError as exc:
        raise BriefInputError(f"upstream {path} is not UTF-8: {exc}") from exc
    customer = _gate(path, text)
    interview = customer.meta.get("interview") or {}
    frame = interview.get("frame") if isinstance(interview, dict) else None
    if frame != "customer":
        raise BriefInputError(
            f"engineer upstream {path.name!r} has frame={frame!r}, expected customer"
        )
    _reject_customer_path_traces(customer.meta)
    if customer.meta.get("status") != "approved":
        raise BriefInputError(
            f"engineer upstream {path.name!r} is not approved: "
            f"status={customer.meta.get('status')!r}"
        )


def inspect_brief(path: Path) -> BriefSource:
    """Validate an input brief and resolve its effective requirements source."""
    path = path.resolve()
    primary_data = _read_bytes(path)
    primary_text = _decode(primary_data)
    primary = _gate(path, primary_text)
    interview = primary.meta.get("interview") or {}
    frame = interview.get("frame") if isinstance(interview, dict) else None
    primary_blob = blob_sha1_bytes(primary_data)
    if frame == "customer":
        _reject_customer_path_traces(primary.meta)
        return BriefSource(
            frame="customer",
            primary_input=path,
            primary_rel=PRIMARY_REL,
            requirements_input=path,
            requirements_rel=PRIMARY_REL,
            source_paths=(PRIMARY_REL,),
            source_blobs=(("discovery-brief", primary_blob),),
        )
    if frame != "engineer":
        raise BriefInputError(f"unknown interview.frame: {frame!r}")

    ref = _portable_ref(primary.meta.get("traces_to") or [])
    customer_path = _resolve_like_gate(ref, path.parent)
    if customer_path is None:
        raise BriefInputError(f"customer upstream {ref!r} does not resolve")
    customer_data = _read_bytes(customer_path)
    check_customer_upstream(customer_path, customer_data)
    requirements_rel = f"00-discovery/{ref}"
    return BriefSource(
        frame="engineer",
        primary_input=path,
        primary_rel=PRIMARY_REL,
        requirements_input=customer_path,
        requirements_rel=requirements_rel,
        source_paths=(PRIMARY_REL, requirements_rel),
        source_blobs=(
            ("discovery-brief", primary_blob),
            ("discovery-customer", blob_sha1_bytes(customer_data)),
        ),
    )


def _current_blobs(source: BriefSource) -> dict[str, str]:
    found = {"discovery-brief": blob_sha1_bytes(_read_bytes(source.primary_input))}
    if source.frame == "engineer":
        found["discovery-customer"] = blob_sha1_bytes(
            _read_bytes(source.requirements_input)
        )
    return found


def materialize(source: BriefSource, target_dir: Path, bundle_dir: str) -> None:
    """Copy the validated source bytes into their fixed bundle layout."""
    expected = dict(source.source_blobs)
    actual = _current_blobs(source)
    if actual != expected:
        raise BriefInputError(
            f"discovery source changed after intake: expected {expected}, now {actual}"
        )
    bundle = target_dir / bundle_dir
    pairs = [(source.primary_input, source.primary_rel)]
    if source.frame == "engineer":
        pairs.append((source.requirements_input, source.requirements_rel))
    for input_path, rel in pairs:
        destination = bundle / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(input_path.read_bytes())


def inspect_materialized(target_dir: Path, bundle_dir: str) -> BriefSource:
    """Rebuild a source descriptor from a materialized bundle."""
    return inspect_brief(target_dir / bundle_dir / PRIMARY_REL)


_REQ_HEAD_RE = re.compile(r"^####\s+((?:FR|NFR)-\d+[a-z]?):", re.MULTILINE)
_REQ_NEAR_RE = re.compile(r"^#{2,6}\s+((?:FR|NFR)-[^\s:]*)", re.MULTILINE)
_SECTION_RE = re.compile(r"^#{1,3}\s", re.MULTILINE)
_PRIORITY_RE = re.compile(r"^\*\*Priority\*\*:\s*(\S+)", re.MULTILINE)


def _downstream_requirements(
    text: str,
) -> tuple[dict[str, list[str | None]], list[str]]:
    """Strict requirements blocks plus explicit near-miss findings."""
    findings: list[str] = []
    strict_starts = {match.start() for match in _REQ_HEAD_RE.finditer(text)}
    for near in _REQ_NEAR_RE.finditer(text):
        if near.start() not in strict_starts:
            findings.append(
                f"{near.group(1)}: the requirements heading does not match "
                "the machine grammar `#### FR-NN:`/`#### NFR-NN:`"
            )
    heads = list(_REQ_HEAD_RE.finditer(text))
    parsed: dict[str, list[str | None]] = {}
    for index, head in enumerate(heads):
        end = heads[index + 1].start() if index + 1 < len(heads) else len(text)
        block = text[head.end() : end]
        section = _SECTION_RE.search(block)
        if section is not None:
            block = block[: section.start()]
        priority = _PRIORITY_RE.search(block)
        parsed.setdefault(head.group(1), []).append(
            priority.group(1) if priority is not None else None
        )
    return parsed, findings


def requirements_findings(source_text: str, requirements_text: str) -> list[str]:
    """Check exact FR/NFR carry from discovery source to requirements.

    This is deliberately syntactic, not an LLM semantic judgment. The source
    IDs define the coverage set; downstream prose and additional requirements
    remain outside this guard.
    """
    source = gate_check.parse_brief(source_text)
    if source is None:
        return ["discovery source does not parse as a brief"]
    source_entries = [
        entry for entry in source.entries if entry.prefix in ("FR", "NFR")
    ]
    source_counts: dict[str, int] = {}
    for entry in source_entries:
        source_counts[entry.eid] = source_counts.get(entry.eid, 0) + 1

    downstream, findings = _downstream_requirements(requirements_text)
    for source_id, count in sorted(source_counts.items()):
        if count != 1:
            findings.append(
                f"{source_id}: discovery source declares the id {count} times "
                "(exactly one expected)"
            )
            continue
        occurrences = downstream.get(source_id, [])
        if len(occurrences) != 1:
            findings.append(
                f"{source_id}: {len(occurrences)} declarations found in "
                "requirements (exactly one expected)"
            )

    must_ids = {
        entry.eid
        for entry in source_entries
        if entry.prefix == "FR" and entry.priority() == "Must"
    }
    for source_id in sorted(must_ids):
        priorities = downstream.get(source_id, [])
        if len(priorities) == 1 and priorities[0] != "Must":
            rendered = priorities[0] if priorities[0] is not None else "missing"
            findings.append(
                f"{source_id}: source Priority Must is lowered; downstream "
                f"Priority={rendered!r}"
            )
    return findings
