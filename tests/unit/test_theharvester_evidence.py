import json

import pytest

from nexusrecon.ingest.evidence_jsonl import read_archive, write_archive
from nexusrecon.ingest.theharvester import read_theharvester


def test_theharvester_retains_coverage_without_importing_sensitive_types(tmp_path):
    summary = {
        "type": "summary", "run_id": "123e4567-e89b-12d3-a456-426614174000",
        "target": "example.test", "started_at": "2026-01-01T00:00:00Z",
        "completed_at": "2026-01-01T00:01:00Z", "result_count": 3,
        "source_executions": [
            {"source": "a", "status": "completed"},
            {"source": "b", "status": "partial", "stop_reason": "rate-limit"},
            {"source": "empty", "status": "completed"},
        ],
    }
    a = {"type": "hostname", "value": "api.example.test", "sources": ["a"]}
    b = {**a, "sources": ["b"]}
    other = {"type": "email", "value": "private@example.test", "sources": ["a"]}
    source = tmp_path / "export.jsonl"
    source.write_text("\n".join(json.dumps(row) for row in [summary, a, b, other]))
    header, assets, skipped = read_theharvester(source)
    assert skipped == {"email": 1}
    assert assets[0].sources == ["a", "b"]
    assert header.producers["b"].status == "partial"
    assert header.producers["b"].reason == "rate-limit"
    assert header.producers["empty"].status == "complete"
    dest = tmp_path / "import.jsonl"
    write_archive(dest, header, assets)
    assert read_archive(dest) == (header, assets)
    assert b"private@" not in dest.read_bytes()
    assert read_theharvester(source) == (header, assets, skipped)
    source.write_text("\n".join(json.dumps(row) for row in [summary, a, b, {**other, "sources": ["bad"]}]))
    with pytest.raises(ValueError, match="line 4"):
        read_theharvester(source)
