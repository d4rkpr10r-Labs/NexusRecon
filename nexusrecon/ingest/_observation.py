"""Record locators and timestamps for evidence imported from saved artifacts."""
from __future__ import annotations

import re
from datetime import UTC, datetime
from hashlib import sha256

from nexusrecon.models.entities import ImportedObservation

SAFE_BBOT_TAGS = frozenset({
    "in-scope", "resolved", "unresolved", "subdomain", "domain", "ipv4", "ipv6",
})
_BBOT_REFERENCE = re.compile(r"[A-Z_]+:[a-fA-F0-9]{32,64}")
_STIX_REFERENCE = re.compile(
    r"[a-z][a-z0-9-]*--[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}",
)
_ARTIFACT_HASH = re.compile(r"[a-f0-9]{64}")
_SOURCE = re.compile(r"(?:imported_from:|amass:|bbot:)[a-zA-Z0-9_.-]{1,80}")


def artifact_hash(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def observation_time(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        timestamp = datetime.fromisoformat(value)
        return timestamp.astimezone(UTC) if timestamp.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None


def stix_reference(value: object) -> str | None:
    return value if isinstance(value, str) and _STIX_REFERENCE.fullmatch(value) else None


def read_stix_observation(raw: object) -> tuple[str, ImportedObservation] | None:
    """Admit only known fields and shapes from another bundle's extension."""
    if not isinstance(raw, dict):
        return None
    source = raw.get("source")
    if not isinstance(source, str) or not _SOURCE.fullmatch(source):
        return None
    digest = raw.get("artifact_sha256")
    index = raw.get("record_index")
    valid_locator = (
        isinstance(digest, str) and _ARTIFACT_HASH.fullmatch(digest)
        and type(index) is int and index > 0
    )
    record_id = _reference(raw.get("record_id"))
    run_id = _reference(raw.get("run_id"))
    timestamp = observation_time(raw.get("observed_at"))
    if not (valid_locator or record_id or run_id or timestamp):
        return None
    return source, ImportedObservation(
        record_id=record_id, run_id=run_id, observed_at=timestamp,
        artifact_sha256=digest if valid_locator else None,
        record_index=index if valid_locator else None,
        tags=bbot_tags(raw.get("tags")) if source.startswith("bbot:") else [],
    )


def bbot_tags(tags: object) -> list[str]:
    if not isinstance(tags, list):
        return []
    return sorted({tag for tag in tags if isinstance(tag, str) and tag in SAFE_BBOT_TAGS})


def _reference(value: object) -> str | None:
    if isinstance(value, str) and _BBOT_REFERENCE.fullmatch(value):
        return value
    return stix_reference(value)
