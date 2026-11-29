import json

from nexusrecon.core.campaign import CampaignManager


def test_reported_hostname_is_uncertain_when_its_source_fails(tmp_path):
    shared = {"engagement_id": "engagement", "scope_hash": "saved", "findings": []}
    old = tmp_path / "previous"
    new = tmp_path / "current"
    old.mkdir()
    new.mkdir()
    previous = {**shared, "subdomain_intel": {"api.example.test": {"sources": ["fixture"]}},
                "producer_outcomes": {"fixture": "complete", "unrelated": "complete"}}
    (old / "state.json").write_text(json.dumps(previous))
    for fixture, status in [("incomplete", "uncertain"), ("complete", "no_longer_reported")]:
        current = {**shared, "producer_outcomes": {"fixture": fixture, "unrelated": "incomplete"}}
        (new / "state.json").write_text(json.dumps(current))
        result = CampaignManager.diff_campaigns(old, new)
        assert result["hostname_comparison"]["hostnames"][0]["status"] == status
        assert result["new_findings"] == []
