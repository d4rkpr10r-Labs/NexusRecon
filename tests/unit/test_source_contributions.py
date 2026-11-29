import json

from typer.testing import CliRunner

from nexusrecon.cli.main import app
from nexusrecon.core.config import get_config


def test_contributions_counts_canonical_hosts_and_shows_failed_empty_source(tmp_path, monkeypatch):
    monkeypatch.setattr(get_config(), "output_dir", str(tmp_path))
    campaign = tmp_path / "fixture"
    campaign.mkdir()
    (campaign / "state.json").write_text(json.dumps({
        "campaign_id": "fixture",
        "entity_graph": {"nodes": [
            {"entity_type": "domain", "value": "example.test", "sources": ["scope"]},
            {"entity_type": "subdomain", "value": "one.example.test",
             "sources": ["imported_from:bbot", "bbot:fixture"]},
            {"entity_type": "subdomain", "value": "two.example.test",
             "sources": ["other", "bbot:fixture"]},
        ]},
        "subdomain_intel": {"ONE.example.test.": {"sources": ["bbot:fixture"]}},
    }))
    logs = campaign / "logs"
    logs.mkdir()
    (logs / "audit.jsonl").write_text(json.dumps({
        "event_type": "tool_error", "tool_name": "unavailable", "error": "PRIVATE-CANARY",
    }))
    result = CliRunner().invoke(app, ["evidence", "contributions", "fixture"])
    assert result.exit_code == 0, result.output
    assert "PRIVATE-CANARY" not in result.output
    report = json.loads(result.output)
    assert report["attributed_hostname_count"] == 2
    assert report["unattributed_hostname_count"] == 1
    assert report["sources"] == [
        {"source": "bbot:fixture", "hostname_count": 2, "exclusive_hostname_count": 1,
         "shared_hostname_count": 1, "outcome": "unknown"},
        {"source": "other", "hostname_count": 1, "exclusive_hostname_count": 0,
         "shared_hostname_count": 1, "outcome": "unknown"},
        {"source": "unavailable", "hostname_count": 0, "exclusive_hostname_count": 0,
         "shared_hostname_count": 0, "outcome": "incomplete"},
    ]
