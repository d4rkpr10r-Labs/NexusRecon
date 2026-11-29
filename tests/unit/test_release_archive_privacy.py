"""Distribution manifests keep runtime data separate from packaged report code."""
import pytest

from scripts.check_release_archives import check_members


@pytest.mark.parametrize("prefix", ["", "nexusrecon-0.8.0/"])
def test_runtime_paths_are_rejected_without_excluding_report_code(prefix):
    for name in ("nexusrecon/reports/engine.py", "examples/sample_run/reports/sample.md", ".env.example"):
        check_members([prefix + name], sdist=bool(prefix))
    for name in ("reports/findings.md", "campaigns/state.json", "private/.env.local",
                 "key/private.pem", "state/nexusrecon.db-wal", "file::memory:?cache=shared"):
        with pytest.raises(ValueError, match="private runtime file"):
            check_members([prefix + name], sdist=bool(prefix))
