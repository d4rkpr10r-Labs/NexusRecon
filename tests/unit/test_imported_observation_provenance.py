import json

from nexusrecon.core.entity_graph import EntityGraph
from nexusrecon.export.stix import build_stix_bundle
from nexusrecon.ingest.bbot import BBOTImporter


def test_bbot_observations_survive_duplicate_import_save_and_export():
    graph = EntityGraph("fixture", "fixture")
    event = {
        "type": "DNS_NAME", "data": "fixture.example.test", "module": "fixture",
        "id": "DNS_NAME:" + "a" * 40, "scan": "SCAN:" + "b" * 40,
        "timestamp": 1688518967.740472, "tags": ["in-scope", "PRIVATE-CANARY"],
    }
    second = {**event, "id": "DNS_NAME:" + "c" * 40, "timestamp": None}
    for item in [event, second, event]:
        BBOTImporter().import_text(json.dumps(item), graph)
    restored = EntityGraph.from_dict(json.loads(graph.to_json()))
    bundle = build_stix_bundle(restored).bundle
    host = next(obj for obj in bundle["objects"] if obj.get("value") == event["data"])
    observations = host["x_nexusrecon_observations"]
    assert [rec["record_id"] for rec in observations] == [event["id"], second["id"]]
    assert observations[0]["run_id"] == event["scan"]
    assert observations[0]["observed_at"] == "2023-07-05T01:02:47.740472Z"
    assert "observed_at" not in observations[1]
    assert all(rec["tags"] == ["in-scope"] for rec in observations)
