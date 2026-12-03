import csv
import json

from brasswork.ingest import read_applications, write_rejections


def application(app_id="APP-1"):
    return {
        "application_id": app_id,
        "applicant": {"name": "A. Maker", "phone": "5550100"},
        "requested_areas": ["ROBOTICS"],
    }


def test_bad_lines_report_all_reasons_and_recover(tmp_path):
    invalid = {"applicant": None, "requested_areas": "WOOD"}
    rows = [b" ", b"{broken", b"null", b"\xff", json.dumps(invalid).encode(),
            b'{"application_id":"APP-BAD"}', json.dumps(application()).encode()]
    source = tmp_path / "applications.jsonl"
    source.write_bytes(b"\n".join(rows))

    submissions, rejected = read_applications(source)
    assert [s.line_number for s in submissions] == [7]
    path = tmp_path / "rejected.csv"
    write_rejections(path, rejected)
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == ["line_number", "application_id", "reason"]
        errors = list(reader)
    assert [r["line_number"] for r in errors] == ["2", "3", "4", "5", "6"]
    assert errors[0]["application_id"] == ""
    assert "JSON" in errors[0]["reason"]
    assert "object" in errors[1]["reason"]
    assert "JSON" in errors[2]["reason"]
    for field in ("application_id", "name", "email or phone", "requested_areas"):
        assert field in errors[3]["reason"]
    assert errors[4]["application_id"] == "APP-BAD"


def test_area_rules_are_deferred_and_windows_are_optional(tmp_path):
    record = application()
    record["requested_areas"] = [" ROBOTICS ", "", None, "METAL"]
    source = tmp_path / "applications.jsonl"
    source.write_text(json.dumps(record), encoding="utf-8")

    submissions, rejected = read_applications(source)
    assert rejected == []
    assert submissions[0].application["requested_areas"] == ["ROBOTICS", "METAL"]
    assert submissions[0].application["availability"]["windows"] == []


def test_whitespace_and_wrong_field_types_are_unusable(tmp_path):
    record = application()
    record["applicant"] = {"name": "  ", "phone": {}, "email": " "}
    record["requested_areas"] = [" ", 42]
    source = tmp_path / "applications.jsonl"
    source.write_text(json.dumps(record), encoding="utf-8")

    submissions, rejected = read_applications(source)
    assert not submissions
    assert len(rejected) == 1
    for field in ("name", "email or phone", "requested_areas"):
        assert field in rejected[0].reason
