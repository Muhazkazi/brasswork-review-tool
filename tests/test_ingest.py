import csv
import json
import runpy
import socket
import sys
from pathlib import Path

from brasswork.ingest import ingest, read_applications, write_rejections


def application(app_id="APP-1"):
    return {
        "application_id": app_id,
        "applicant": {"name": "A. Maker", "phone": "5550100"},
        "requested_areas": ["ROBOTICS"],
    }


def test_bad_lines_report_all_reasons_and_recover(tmp_path):
    invalid = {"applicant": None, "requested_areas": "WOOD"}
    rows = [
        " ", "{broken", "null", "\udcff", json.dumps(invalid),
        '{"application_id":"APP-BAD"}', json.dumps(application()),
    ]
    source = tmp_path / "applications.jsonl"
    # surrogateescape emits a deliberately invalid byte on the fourth line.
    source.write_text("\n".join(rows), encoding="utf-8", errors="surrogateescape")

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


def test_recover_id_from_malformed_export_line_and_continue(tmp_path):
    data = Path(__file__).resolve().parents[1] / "data"
    result = ingest(data, tmp_path)
    with (tmp_path / "rejected.csv").open(encoding="utf-8", newline="") as stream:
        row = next(r for r in csv.DictReader(stream) if r["line_number"] == "156")
    assert row["application_id"] == "APP-40318" and row["reason"].startswith("Invalid JSON:")
    assert any(s.line_number > 156 for s in result.current)


def test_recover_only_unambiguous_leading_id_on_parse_failure(tmp_path):
    source = tmp_path / "applications.jsonl"
    rows = ['junk "application_id": "wrong"', '{"applicant": {"application_id": "nested"},',
            '{"application_id": "partial', '{"channel":"web","application_id":"APP-2",',
            '{"application_id":"A","application_id":"B",', json.dumps(application("NEXT"))]
    source.write_text("\n".join(rows), encoding="utf-8")
    submissions, rejected = read_applications(source)
    assert [r.application_id for r in rejected] == ["", "", "", "APP-2", ""]
    assert [s.application_id for s in submissions] == ["NEXT"]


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


def dated_application(app_id, stamp, *, name="A. Maker", dob="1998-04-10",
                      email="maker@example.org", phone=""):
    record = application(app_id)
    record["submitted_at"] = stamp
    record["applicant"] = {"name": name, "date_of_birth": dob, "email": email, "phone": phone}
    return record


def run_ingest(tmp_path, *records):
    source = tmp_path / "applications.jsonl"
    source.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
    return ingest(tmp_path, tmp_path / "output")


def csv_rows(tmp_path, filename):
    with (tmp_path / "output" / filename).open(encoding="utf-8", newline="") as stream:
        return list(csv.reader(stream))


def test_identical_duplicate_id_rejects_losing_line_without_self_reference(tmp_path):
    record = dated_application("APP-41327", "2026-11-01T08:00:00Z")
    result = run_ingest(tmp_path, record, record)
    assert [s.line_number for s in result.current] == [2]
    assert result.valid_count == 2
    assert csv_rows(tmp_path, "rejected.csv") == [
        ["line_number", "application_id", "reason"],
        ["1", "APP-41327", "duplicate application_id (identical to line 2)"],
    ]
    assert csv_rows(tmp_path, "superseded.csv") == [["application_id", "replaced_by"]]


def test_conflicting_duplicate_id_rejects_by_instant_before_matching_people(tmp_path):
    latest = dated_application("APP-1", "2026-11-01T09:30:00Z", name="Kiran")
    earlier = dated_application("APP-1", "2026-11-01T14:00:00+05:30", name="Divya")
    other = dated_application("APP-2", "2026-10-25T12:00:00Z", name="Divya")
    result = run_ingest(tmp_path, latest, earlier, other)
    assert [s.line_number for s in result.current] == [1, 3]
    assert [r.line_number for r in result.rejected] == [2]
    assert "duplicate application_id" in result.rejected[0].reason
    assert "different source text from winning line 1" in result.rejected[0].reason
    assert result.superseded == []


def test_three_reapplications_point_to_latest_even_if_it_occurs_first(tmp_path):
    latest = dated_application("C", "2026-11-01T09:30:00Z", email="new@example.org", phone="+91 70000 59432")
    middle = dated_application("B", "2026-11-01T14:00:00+05:30", phone="07000059432")
    oldest = dated_application("A", "2026-10-30T12:00:00Z", name="  a.  MAKER ", email=" MAKER\u200b@EXAMPLE.ORG ")
    result = run_ingest(tmp_path, latest, middle, oldest)
    assert [s.line_number for s in result.current] == [1]
    assert csv_rows(tmp_path, "superseded.csv") == [
        ["application_id", "replaced_by"], ["B", "C"], ["A", "C"]
    ]
    assert not result.rejected


def test_family_email_requires_matching_name_and_valid_dob(tmp_path):
    stamp = "2026-11-01T09:30:00Z"
    identities = [("Kiran", "2011-03-23"), ("Divya", "2011-03-23"), ("Kiran", "2013-09-29"),
                  ("Kiran", "2013-02-30"), ("Kiran", "2013-02-30"), ("Kiran", ""), ("Kiran", "")]
    records = [dated_application(str(i), stamp, name=name, dob=dob)
               for i, (name, dob) in enumerate(identities)]
    result = run_ingest(tmp_path, *records)
    assert len(result.current) == len(records)
    assert not result.superseded


def test_equal_instants_use_later_line_and_invalid_latest_does_not_replace_it(tmp_path):
    first = dated_application("A", "2026-11-01T09:30:00Z")
    second = dated_application("B", "2026-11-01T15:00:00+05:30")
    invalid = dated_application("C", "2026-11-02T10:00:00Z")
    invalid["requested_areas"] = []
    result = run_ingest(tmp_path, first, second, invalid)
    assert [s.line_number for s in result.current] == [2]
    assert result.superseded == [("A", "B")]
    assert [r.line_number for r in result.rejected] == [3]


def test_offline_cli_counts_physical_lines_and_rewrites_all_reports(tmp_path, monkeypatch, capsys):
    source = tmp_path / "applications.jsonl"
    dest = tmp_path / "reports"
    record = json.dumps(application())
    (tmp_path / "areas.json").write_text(json.dumps({
        "as_of": "2025-01-01", "slot_timezone": "Asia/Kolkata", "areas": [],
    }), encoding="utf-8")
    source.write_text(f"\n{record}\n{record}\n[]\n \n", encoding="utf-8")
    for key in ("LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY"):
        monkeypatch.delenv(key, raising=False)

    def no_network(*args, **kwargs):
        raise AssertionError("unexpected network access")

    monkeypatch.setattr(socket, "socket", no_network)
    monkeypatch.setattr(socket, "getaddrinfo", no_network)
    monkeypatch.setattr(sys, "argv", ["brasswork", "--input", str(tmp_path), "--output", str(dest), "--offline"])
    runpy.run_module("brasswork", run_name="__main__")
    assert capsys.readouterr().out.splitlines() == [
        "Total API calls: 0 for 1 applications", "Lines read: 5", "Valid: 2", "Rejected: 2", "Superseded: 0", "Current: 1"
    ]
    assert {path.name for path in dest.iterdir()} == {
        "applications_current.jsonl", "drafts.partial.jsonl", "drafts.jsonl", "rule_checks.csv", "rejected.csv", "superseded.csv"}
    assert (dest / "applications_current.jsonl").read_text(encoding="utf-8") == record + "\n"
    draft = json.loads((dest / "drafts.jsonl").read_text(encoding="utf-8"))
    assert draft["application_id"] == "APP-1" and draft["needs_review"]
    assert any(reason.startswith("rules: ROBOTICS area_open (fail)") for reason in draft["review_reasons"])
    columns = ["application_id", "area_id", "check", "result", "detail"]
    with (dest / "rule_checks.csv").open(encoding="utf-8", newline="") as stream:
        assert list(csv.reader(stream)) == [columns, ["APP-1", "ROBOTICS", "area_open", "fail", "area_id not in areas.json"]]

    source.write_text("", encoding="utf-8")
    runpy.run_module("brasswork", run_name="__main__")
    assert (dest / "drafts.jsonl").read_bytes() == b""
    assert (dest / "applications_current.jsonl").read_bytes() == b""
    with (dest / "rejected.csv").open(encoding="utf-8", newline="") as stream:
        assert list(csv.reader(stream)) == [["line_number", "application_id", "reason"]]
    with (dest / "superseded.csv").open(encoding="utf-8", newline="") as stream:
        assert list(csv.reader(stream)) == [["application_id", "replaced_by"]]
    with (dest / "rule_checks.csv").open(encoding="utf-8", newline="") as stream:
        assert list(csv.reader(stream)) == [columns]
