"""Project a saved finding set into explicitly selected client fields."""
from __future__ import annotations

import csv
import json
from pathlib import Path

CLIENT_FIELDS = (
    "finding_id", "title", "severity", "confidence", "category",
    "source", "description", "affected_assets", "mitre_techniques",
)


def write_selection(
    path: Path, fmt: str, findings: list[dict], ids: list[str], fields: list[str],
    severity: str | None = None,
) -> int:
    if fmt not in {"csv", "json"}:
        raise ValueError("Selected export supports CSV and JSON.")
    fields = fields or list(CLIENT_FIELDS)
    invalid = set(fields) - set(CLIENT_FIELDS)
    if invalid or len(fields) != len(set(fields)):
        raise ValueError("Select unique client fields from: " + ", ".join(CLIENT_FIELDS))
    missing = set(ids) - {item.get("finding_id") for item in findings}
    if missing:
        raise ValueError("Unknown or excluded finding IDs: " + ", ".join(sorted(missing)))
    requested = set(ids)
    rows = [
        {field: _approved_value(field, item.get(field)) for field in fields}
        for item in findings
        if (not requested or item.get("finding_id") in requested)
        and (severity is None or item.get("severity") == severity)
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "json":
        path.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    else:
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(fields)
            for row in rows:
                writer.writerow(_csv_cell(value) for value in row.values())
    return len(rows)


def _approved_value(field: str, value: object) -> object:
    if value is None or isinstance(value, str):
        return value
    if field == "confidence" and type(value) in (float, int):
        return value
    if field in {"affected_assets", "mitre_techniques"} and isinstance(value, list):
        if all(isinstance(item, str) for item in value):
            return value
    raise ValueError(f"Unexpected data shape for client field {field}.")


def _csv_cell(value: object) -> object:
    if isinstance(value, list):
        value = json.dumps(value, ensure_ascii=False)
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value
