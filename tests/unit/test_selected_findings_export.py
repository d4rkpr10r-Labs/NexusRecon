import csv
import json

import pytest

from nexusrecon.export.selection import write_selection


def test_selection_projects_before_serializing(tmp_path):
    one = {"finding_id": "1", "title": '=test,"quoted"\nline', "raw_evidence": "PRIVATE"}
    two = {"finding_id": "2", "title": "Excluded"}
    for fmt in ("csv", "json"):
        path = tmp_path / fmt
        assert write_selection(path, fmt, [one, two], ["1"], ["title", "finding_id"]) == 1
        if fmt == "csv":
            with path.open(newline="") as stream:
                rows = list(csv.reader(stream))
            assert rows == [["title", "finding_id"], ["'" + one["title"], "1"]]
        else:
            assert json.loads(path.read_text()) == [{"title": one["title"], "finding_id": "1"}]
    with pytest.raises(ValueError):
        write_selection(tmp_path / "invalid", "json", [one], [], ["raw_evidence"])
    assert not (tmp_path / "invalid").exists()


def test_projection_rejects_nested_data_in_scalar_field(tmp_path):
    path = tmp_path / "invalid.json"
    with pytest.raises(ValueError, match="data shape"):
        write_selection(path, "json", [{"title": {"private": "sensitive"}}], [], ["title"])
    assert not path.exists()
