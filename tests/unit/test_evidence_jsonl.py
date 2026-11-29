import pytest

from nexusrecon.ingest.evidence_jsonl import project_saved_run, read_archive, write_archive


def test_archive_roundtrip_and_truncated_input(tmp_path):
    state = {"campaign_id": "fixture", "engagement_id": "fixture", "entity_graph": {"nodes": [
        {"id": "a", "value": "a.example.test", "entity_type": "subdomain", "sources": ["fixture"]},
        {"id": "b", "value": "example.test", "entity_type": "domain"},
    ], "edges": [{"source": "b", "target": "a", "rel_type": "has_subdomain"}]}}
    findings = [{"finding_id": "f", "title": "Inventory", "raw_evidence": "PRIVATE-CANARY"}]
    summary, rows = project_saved_run(state, findings, {"fixture": "partial"})
    path = tmp_path / "original.jsonl"
    write_archive(path, summary, rows)
    copy = tmp_path / "copy.jsonl"
    write_archive(copy, *read_archive(path))
    assert path.read_bytes() == copy.read_bytes()
    assert b"PRIVATE-CANARY" not in copy.read_bytes()
    copy.write_bytes(b"\n".join(copy.read_bytes().splitlines()[:-1]))
    with pytest.raises(ValueError, match="count"):
        read_archive(copy)
