import json

from nexusrecon.core.finding_review import client_findings, decisions, record_decision


def test_finding_review_survives_reload_and_is_bound_to_evidence(tmp_path):
    path = tmp_path / "state.json"
    one = {"finding_id": "one", "title": "Duplicate", "raw_evidence_hash": "original"}
    two = {**one, "finding_id": "two"}
    path.write_text(json.dumps({"findings": [one, two]}))
    for _ in range(2):
        record_decision(path, "one", "reject", "Reviewer", "Incorrect attribution")
    assert len(decisions(path)) == 1
    assert client_findings([one, two], path) == [two]
    revised = {**one, "raw_evidence_hash": "different"}
    assert client_findings([revised, two], path) == [revised, two]
    record_decision(path, "one", "reinstate", "Reviewer", "Confirmed")
    assert len(decisions(path)) == 2
    assert client_findings([one, two], path) == [one, two]
    assert json.loads(path.read_text())["findings"] == [one, two]
