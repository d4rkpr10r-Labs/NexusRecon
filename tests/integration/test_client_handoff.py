"""A recipient can review this synthetic handoff without a running campaign."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from nexusrecon.cli.verify_entry import extract_verifier
from nexusrecon.core.entity_graph import EntityGraph
from nexusrecon.crypto import generate_keypair, sign_bundle
from nexusrecon.export import write_stix_bundle
from nexusrecon.models.entities import DomainEntity, SecretEntity
from nexusrecon.reports.engine import ReportEngine


def test_offline_client_handoff(tmp_path: Path):
    delivered = tmp_path / "handoff"
    reporter = ReportEngine("synthetic", "review", "fixture", delivered)
    domain = "inventory.example.test"
    canary = "PRIVATE-FIXTURE-VALUE"
    graph = EntityGraph(campaign_id="synthetic", engagement_id="review")
    graph.add_entity(DomainEntity(value=domain))
    graph.add_entity(SecretEntity(value=canary, secret_type="synthetic"))
    bundle = write_stix_bundle(graph, delivered / "bundle.json", campaign_id="synthetic")
    state = {
        "findings": [{"title": domain, "source": bundle.name}],
        "entity_graph": graph.to_dict(),
        "agent_messages": [{"agent": "risk_analyst", "analysis": "Unconfirmed CVE-2099-99999."}],
        "run_health": {"degraded": [{"tool": "fixture_provider", "reason": "unavailable"}]},
    }
    summary_name = Path(reporter._executive_summary(state)).name
    coverage_name = Path(reporter._top_threads_to_pull(state)).name

    # The trusted fingerprint comes from the issuer, separately from delivery.
    issuer = tmp_path / "issuer"
    key = generate_keypair("review", "test-only", key_dir=issuer)
    sign_bundle(bundle, key)
    shutil.copyfile(issuer / "review" / "public.pem", delivered / "public.pem")
    extract_verifier(delivered / "verify.py")
    reviewer = tmp_path / "reviewer"
    shutil.copytree(delivered, reviewer)

    def verify(fingerprint: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", "verify.py", "--bundle", bundle.name,
             "--receipt", bundle.name + ".receipt.json", "--public-key", "public.pem",
             "--expected-fingerprint", fingerprint],
            cwd=reviewer, capture_output=True, text=True, timeout=20, check=False,
        )

    result = verify(key.metadata.fingerprint)
    assert result.returncode == 0, result.stderr
    assert key.metadata.fingerprint in result.stdout

    summary = (reviewer / summary_name).read_text(encoding="utf-8")
    coverage = (reviewer / coverage_name).read_text(encoding="utf-8")
    assert domain in summary and f"Source: {bundle.name}" in summary
    assert "Analyst Assessment" in summary and "CVE-2099-99999" not in summary
    assert "Not assessed" in coverage and "`fixture_provider`: unavailable" in coverage

    received_bundle = reviewer / bundle.name
    objects = json.loads(received_bundle.read_bytes())["objects"]
    assert any(obj["type"] == "domain-name" and obj["value"] == domain for obj in objects)
    assert any(obj.get("x_nexusrecon_secret_type") == "synthetic" for obj in objects)
    for artifact in reviewer.rglob("*"):
        if artifact.is_file():
            data = artifact.read_bytes()
            assert canary.encode() not in data, artifact.name
            assert b"PRIVATE KEY-----" not in data, artifact.name

    # The received key matches the receipt but differs from this trusted pin.
    wrong_pin = verify("sha256:" + "0" * 64)
    assert wrong_pin.returncode == 1 and "fingerprint pin mismatch" in wrong_pin.stderr

    with received_bundle.open("ab") as stream:
        stream.write(b"\n")
    tampered = verify(key.metadata.fingerprint)
    assert tampered.returncode == 1 and "bundle hash mismatch" in tampered.stderr
