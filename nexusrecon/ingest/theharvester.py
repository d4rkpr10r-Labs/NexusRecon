"""Import stored theHarvester hostname and IP evidence without contacting targets."""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timedelta
from ipaddress import ip_address
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import BaseModel, Field

from nexusrecon.ingest.evidence_jsonl import (
    Asset,
    EvidenceRow,
    ProducerOutcome,
    Summary,
    iter_objects,
)


class Execution(BaseModel):
    status: str
    stop_reason: str | None = None


class Header(BaseModel):
    run_id: UUID
    target: str
    started_at: datetime
    completed_at: datetime
    result_count: int = Field(ge=0)
    source_executions: list[dict]
    action_executions: list[dict] = Field(default_factory=list)


class Result(BaseModel):
    type: str
    value: str
    sources: list[str] = Field(default_factory=list)
    actions: list[str] = Field(default_factory=list)


_STATUS = {"completed": "complete", "partial": "partial", "failed": "incomplete",
           "rate-limited": "incomplete"}


def _hostname(value: str) -> str:
    canonical = value.rstrip(".").encode("idna").decode("ascii").lower()
    if len(canonical) > 253 or not all(
        re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
        for label in canonical.split(".")
    ):
        raise ValueError("invalid hostname")
    return canonical


def _producers(header: Header) -> tuple[dict[str, ProducerOutcome], set[str]]:
    producers = {}
    actions = set()
    for kind, entries in (("source", header.source_executions), ("action", header.action_executions)):
        for raw in entries:
            name = raw.get(kind)
            if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", name):
                raise ValueError(f"invalid {kind} identifier")
            key = name if kind == "source" else f"action:{name}"
            if key in producers:
                raise ValueError(f"duplicate {kind} identifier")
            execution = Execution.model_validate(raw)
            producers[key] = ProducerOutcome(
                status=_STATUS.get(execution.status, "unknown"),
                reason=execution.stop_reason, upstream_status=execution.status,
            )
            if kind == "action":
                actions.add(name)
    return producers, actions


def read_theharvester(path: Path) -> tuple[Summary, list[EvidenceRow], Counter]:
    records = iter_objects(path)
    _, raw = next(records, (0, {}))
    try:
        if raw.get("type") != "summary":
            raise ValueError("expected theHarvester summary")
        header = Header.model_validate(raw)
        target = _hostname(header.target)
        if any(ts.utcoffset() != timedelta(0) for ts in (header.started_at, header.completed_at)):
            raise ValueError("expected UTC timestamps")
        if header.completed_at < header.started_at:
            raise ValueError("run completed before it started")
        producers, actions = _producers(header)
    except ValueError as exc:
        raise ValueError(f"Invalid theHarvester summary on line 1: {exc}") from exc

    assets: dict[tuple[str, str], Asset] = {}
    skipped: Counter = Counter()
    count = 0
    for lineno, item in records:
        count += 1
        try:
            row = Result.model_validate(item)
            if row.type == "summary":
                raise ValueError("unexpected additional summary")
            if set(row.sources) - producers.keys() or set(row.actions) - actions:
                raise ValueError("undeclared producer")
            if row.type not in {"hostname", "ip"}:
                skipped[row.type] += 1
                continue
            value = _hostname(row.value) if row.type == "hostname" else str(ip_address(row.value))
            kind = "ip_address" if row.type == "ip" else "domain"
            key = (kind, value)
            asset = assets.get(key)
            if asset is None:
                identifier = str(uuid5(NAMESPACE_URL, f"theHarvester:{header.run_id}:{kind}:{value}"))
                asset = Asset(id=identifier, kind=kind, value=value)
                assets[key] = asset
            asset.sources = sorted(set(asset.sources) | set(row.sources))
            asset.actions = sorted(set(asset.actions) | set(row.actions))
        except (ValueError, UnicodeError) as exc:
            raise ValueError(f"Invalid theHarvester evidence on line {lineno}: {exc}") from exc
    if count != header.result_count:
        raise ValueError("theHarvester result count differs from the summary.")
    return Summary(
        run_id=str(header.run_id), origin="theHarvester", target=target,
        started_at=header.started_at, completed_at=header.completed_at,
        producers=producers, record_count=len(assets),
    ), [assets[key] for key in sorted(assets)], skipped
