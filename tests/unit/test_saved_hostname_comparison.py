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


def test_different_seeds_under_same_scope_are_incomparable(tmp_path):
    for name, host in [("old", "first.example.test"), ("new", "second.example.test")]:
        folder = tmp_path / name
        folder.mkdir()
        (folder / "state.json").write_text(json.dumps({
            "engagement_id": "one", "scope_hash": "same", "seeds": [host],
        }))
    comparison = CampaignManager.diff_campaigns(tmp_path / "old", tmp_path / "new")
    assert comparison["hostname_comparison"]["status"] == "incomparable"
