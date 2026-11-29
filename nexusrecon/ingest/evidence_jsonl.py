"""Versioned evidence interchange for completed, offline runs."""
from __future__ import annotations

import json
import os
from collections.abc import Iterable, Iterator
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from nexusrecon.models.entities import ImportedObservation

MAX_BYTES = 64 * 1024 * 1024
MAX_LINE = 1024 * 1024
MAX_RECORDS = 100_000
ASSET_KINDS = {"domain", "subdomain", "ip_address"}


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProducerOutcome(Record):
    status: Literal["complete", "partial", "incomplete", "unknown"]
    reason: str | None = None
    upstream_status: str | None = None


class Summary(Record):
    type: Literal["summary"] = "summary"
    version: Literal[1] = 1
    run_id: str = Field(min_length=1)
    origin: str | None = None
    target: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    engagement_id: str = ""
    scope_hash: str = ""
    producers: dict[str, ProducerOutcome] = Field(default_factory=dict)
    record_count: int = Field(ge=0, le=MAX_RECORDS)


class Observation(ImportedObservation):
    model_config = ConfigDict(extra="forbid")
    source: str


class Asset(Record):
    type: Literal["asset"] = "asset"
    id: str = Field(min_length=1)
    kind: Literal["domain", "subdomain", "ip_address"]
    value: str = Field(min_length=1)
    sources: list[str] = Field(default_factory=list)
    actions: list[str] = Field(default_factory=list)
    observations: list[Observation] = Field(default_factory=list)


class Finding(Record):
    type: Literal["finding"] = "finding"
    id: str = Field(min_length=1)
    title: str = ""
    description: str = ""
    severity: str = ""
    source: str = ""
    timestamp: str | None = None
    evidence_hash: str | None = None


class Link(Record):
    type: Literal["relationship"] = "relationship"
    source: str
    target: str
    relation: str


EvidenceRow = Asset | Finding | Link
RECORD_TYPES = {"asset": Asset, "finding": Finding, "relationship": Link}


def iter_objects(path: Path) -> Iterator[tuple[int, dict]]:
    size = 0
    with path.open("rb") as stream:
        for lineno in range(1, MAX_RECORDS + 3):
            line = stream.readline(MAX_LINE + 1)
            if not line:
                break
            size += len(line)
            if size > MAX_BYTES or len(line) > MAX_LINE or lineno > MAX_RECORDS + 1:
                raise ValueError("Evidence archive exceeds size or record limit.")
            try:
                raw = json.loads(line)
            except ValueError as exc:
                raise ValueError(f"Invalid JSON on line {lineno}") from exc
            if not isinstance(raw, dict):
                raise ValueError(f"Expected an object on line {lineno}")
            yield lineno, raw


def read_archive(path: Path) -> tuple[Summary, list[EvidenceRow]]:
    rows: list[EvidenceRow] = []
    summary = None
    for lineno, raw in iter_objects(path):
        try:
            if lineno == 1:
                if raw.get("type") != "summary" or raw.get("version") != 1:
                    raise ValueError("expected an evidence summary with version 1")
                summary = Summary.model_validate(raw)
            else:
                model = RECORD_TYPES.get(raw.get("type"))
                if model is None:
                    raise ValueError("unknown evidence record type")
                rows.append(model.model_validate(raw))
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Invalid evidence record on line {lineno}") from exc
    if summary is None:
        raise ValueError("Evidence archive is empty.")
    validate_archive(summary, rows)
    return summary, rows


def validate_archive(summary: Summary, rows: list[EvidenceRow]) -> None:
    if summary.record_count != len(rows):
        raise ValueError("Evidence record count differs from the summary.")
    assets: set[str] = set()
    findings: set[str] = set()
    for row in rows:
        if isinstance(row, (Asset, Finding)):
            seen = assets if isinstance(row, Asset) else findings
            if row.id in seen:
                raise ValueError("Duplicate evidence ID.")
            seen.add(row.id)
    for row in rows:
        if isinstance(row, Link) and (row.source not in assets or row.target not in assets):
            raise ValueError("Relationship references an unknown asset.")


def write_archive(path: Path, summary: Summary, rows: list[EvidenceRow]) -> None:
    validate_archive(summary, rows)
    size = 0
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            for record in (summary, *rows):
                line = record.model_dump_json(exclude_none=True).encode() + b"\n"
                size += len(line)
                if len(line) > MAX_LINE or size > MAX_BYTES:
                    raise ValueError("Evidence archive exceeds size limit.")
                stream.write(line)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def project_saved_run(
    state: dict, findings: Iterable[dict], outcomes: dict[str, str],
) -> tuple[Summary, list[EvidenceRow]]:
    rows: list[EvidenceRow] = []
    graph = state.get("entity_graph") or state.get("entity_graph_snapshot") or {}
    assets = set()
    for node in graph.get("nodes", []):
        if node.get("entity_type") not in ASSET_KINDS:
            continue
        asset = Asset(
            id=node["id"], kind=node["entity_type"], value=node["value"],
            sources=node.get("sources") or [],
            observations=[
                Observation(source=rec["source"], **rec["observation"])
                for rec in node.get("provenance", []) if rec.get("observation")
            ],
        )
        rows.append(asset)
        assets.add(asset.id)
    for edge in graph.get("edges", []):
        if edge["source"] in assets and edge["target"] in assets:
            rows.append(Link(source=edge["source"], target=edge["target"],
                             relation=edge.get("rel_type") or edge.get("relationship_type") or "related"))
    for item in findings:
        rows.append(Finding(
            id=item["finding_id"], title=item.get("title") or "",
            description=item.get("description") or "", severity=item.get("severity") or "",
            source=item.get("source") or "", timestamp=item.get("timestamp"),
            evidence_hash=item.get("raw_evidence_hash"),
        ))
    summary = Summary(
        run_id=state["campaign_id"], engagement_id=state.get("engagement_id") or "",
        scope_hash=state.get("scope_hash") or "", record_count=len(rows),
        producers={name: ProducerOutcome(status=status) for name, status in outcomes.items()},
    )
    return summary, rows
