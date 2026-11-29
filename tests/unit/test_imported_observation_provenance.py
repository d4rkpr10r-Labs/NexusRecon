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


def test_separate_import_invocations_reach_signed_client_export(tmp_path, monkeypatch):
    from typer.testing import CliRunner

    from nexusrecon.cli.main import app
    from nexusrecon.core.config import get_config
    from nexusrecon.crypto import generate_keypair, sign_bundle, verify_bundle

    monkeypatch.setattr(get_config(), "output_dir", str(tmp_path))
    campaign = tmp_path / "fixture"
    campaign.mkdir()
    (campaign / "state.json").write_text(json.dumps({
        "campaign_id": "fixture", "engagement_id": "fixture", "scope_hash": "fixture",
        "findings": [],
    }))
    event = {"type": "DNS_NAME", "data": "api.example.test", "module": "fixture",
             "scan": "SCAN:" + "b" * 40, "timestamp": 1688518967}
    source = tmp_path / "bbot.jsonl"
    ref_ids = ["DNS_NAME:" + char * 40 for char in ("a", "c")]
    cli = CliRunner()
    for ref_id in ref_ids:
        source.write_text(json.dumps({**event, "id": ref_id}) + "\n")
        result = cli.invoke(app, ["ingest", "bbot", "fixture", str(source)])
        assert result.exit_code == 0, result.output
    dest = tmp_path / "bundle.json"
    result = cli.invoke(app, ["export", "fixture", "--format", "stix2", "--output", str(dest)])
    assert result.exit_code == 0, result.output
    observations = [
        observation
        for obj in json.loads(dest.read_text())["objects"]
        for observation in obj.get("x_nexusrecon_observations", [])
    ]
    assert [record["record_id"] for record in observations] == ref_ids

    key = generate_keypair("fixture", "offline", key_dir=tmp_path / "keys")
    sign_bundle(dest, key)
    verify_bundle(dest, dest.with_suffix(".json.receipt.json"),
                  tmp_path / "keys" / "fixture" / "public.pem",
                  expected_fingerprint=key.metadata.fingerprint)


def test_each_importer_cites_saved_artifact_records_in_signed_export(tmp_path, monkeypatch):
    from hashlib import sha256

    from typer.testing import CliRunner

    from nexusrecon.cli.main import app
    from nexusrecon.core.config import get_config
    from nexusrecon.crypto import generate_keypair, sign_bundle, verify_bundle

    monkeypatch.setattr(get_config(), "output_dir", str(tmp_path))
    campaign = tmp_path / "fixture"
    campaign.mkdir()
    (campaign / "state.json").write_text(json.dumps({
        "campaign_id": "fixture", "engagement_id": "fixture", "scope_hash": "fixture",
        "findings": [],
    }))
    stix_id = "domain-name--12345678-1234-1234-1234-123456789abc"
    cases = [
        ("amass", 'invalid\n{"name":"amass.example.test","source":"fixture"}', [], 1),
        ("nessus", '<Report><ReportHost name="nessus.example.test"/></Report>', [], 1),
        ("nuclei", '\n{"host":"https://nuclei.example.test","timestamp":"2026-01-02T04:00:00+02:00"}',
         [], 2),
        ("csv", "host,time\r\ncsv.example.test,2026-01-02T02:00:00Z\r\n",
         ["--entity-type", "domain", "--value-column", "host", "--observed-at-column", "time"], 1),
        ("stix", json.dumps({"type": "bundle", "objects": [
            {"type": "domain-name", "value": "stix.example.test", "id": stix_id,
             "x_nexusrecon_observations": [
                 {"source": "bbot:fixture", "record_id": "DNS_NAME:" + "d" * 40,
                  "tags": ["in-scope", "PRIVATE-CANARY"], "raw": "PRIVATE-CANARY"},
                 {"source": "bbot:fixture", "record_id": "/tmp/PRIVATE-CANARY"},
             ]},
        ]}), [], 1),
    ]
    cli = CliRunner()
    for name, body, flags, _ in cases:
        source = tmp_path / f"{name}-private-source"
        source.write_bytes(body.encode())
        for _ in range(2):
            result = cli.invoke(app, ["ingest", name, "fixture", str(source), *flags])
            assert result.exit_code == 0, result.output

    output = tmp_path / "bundle.json"
    result = cli.invoke(app, ["export", "fixture", "--format", "stix2", "--output", str(output)])
    assert result.exit_code == 0, result.output
    contents = output.read_text()
    by_value = {item.get("value"): item for item in json.loads(contents)["objects"]}
    for name, body, _, index in cases:
        observations = by_value[f"{name}.example.test"]["x_nexusrecon_observations"]
        records = [item for item in observations if item.get("artifact_sha256") == sha256(body.encode()).hexdigest()]
        assert len(records) == 1
        assert records[0]["record_index"] == index
        if name in {"nuclei", "csv"}:
            assert records[0]["observed_at"] == "2026-01-02T02:00:00Z"
        else:
            assert "observed_at" not in records[0]
    assert {"source": "bbot:fixture", "record_id": "DNS_NAME:" + "d" * 40,
            "tags": ["in-scope"]} in by_value["stix.example.test"]["x_nexusrecon_observations"]
    assert "PRIVATE-CANARY" not in contents and "-private-source" not in contents

    key = generate_keypair("fixture", "offline", key_dir=tmp_path / "keys")
    sign_bundle(output, key)
    verify_bundle(output, output.with_suffix(".json.receipt.json"),
                  tmp_path / "keys" / "fixture" / "public.pem",
                  expected_fingerprint=key.metadata.fingerprint)
