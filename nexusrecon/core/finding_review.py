"""Keep local decisions separate from collected evidence."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path


def _identity(finding: dict) -> str:
    # Reusing a finding ID for different evidence requires another review.
    fields = ("finding_id", "source", "raw_evidence_hash", "title", "description", "affected_assets")
    payload = json.dumps([finding.get(key) for key in fields], sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


def _history(state_path: Path) -> Path:
    return state_path.with_name("finding-reviews.sqlite3")


def decisions(state_path: Path) -> list[dict]:
    path = _history(state_path)
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute("SELECT * FROM decisions ORDER BY seq")]


def record_decision(
    state_path: Path, finding_id: str, disposition: str, reviewer: str, reason: str,
) -> None:
    if disposition not in {"reject", "reinstate"} or not reviewer.strip() or not reason.strip():
        raise ValueError("Provide reject or reinstate, a reviewer, and a reason.")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    matches = [item for item in state.get("findings", []) if item.get("finding_id") == finding_id]
    if len(matches) != 1:
        raise ValueError("Finding ID must resolve to exactly one saved finding.")
    identity = _identity(matches[0])
    with closing(sqlite3.connect(_history(state_path), isolation_level="IMMEDIATE")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""
            CREATE TABLE IF NOT EXISTS decisions (
                seq INTEGER PRIMARY KEY, identity TEXT, finding_id TEXT, disposition TEXT,
                reviewer TEXT, reason TEXT, decided_at TEXT
            )
        """)
        previous = db.execute(
            "SELECT disposition, reviewer, reason FROM decisions "
            "WHERE identity = ? ORDER BY seq DESC LIMIT 1", (identity,),
        ).fetchone()
        if previous != (disposition, reviewer, reason):
            db.execute(
                "INSERT INTO decisions VALUES (NULL, ?, ?, ?, ?, ?, ?)",
                (identity, finding_id, disposition, reviewer, reason, datetime.now(UTC).isoformat()),
            )


def client_findings(findings: list[dict], state_path: Path) -> list[dict]:
    dispositions = {row["identity"]: row["disposition"] for row in decisions(state_path)}
    return [item for item in findings if dispositions.get(_identity(item)) != "reject"]
