import csv
import io
import json
import re
import sqlite3
from datetime import datetime, timedelta

import pytest

from brasswork.app import create_app


@pytest.fixture
def output(tmp_path):
    apps = [
        {"application_id": " A/1 ", "applicant": {"name": "Alex Maker"}, "requested_areas": [" wood ", None, "WOOD", "METAL"],
         "project_idea": "<script>book()</script>"},
        {"application_id": "B", "applicant": {"name": "Bo Maker"}, "requested_areas": ["TEXT"]},
    ]
    drafts = [
        {"application_id": app_id, "drafted_by": "offline", "model": "", "tags": [tag],
         "summary": "<b>summary</b>", "suggested_areas": [], "evidence": [], "questions_for_staff": [],
         "needs_review": review, "review_reasons": []}
        for app_id, tag, review in [("A/1", "woodworking", True), ("B", "textiles", False)]
    ]
    for filename, records in [("applications_current.jsonl", apps), ("drafts.jsonl", drafts)]:
        (tmp_path / filename).write_text("\n".join(map(json.dumps, records)), encoding="utf-8")
    (tmp_path / "rule_checks.csv").write_text(
        "application_id,area_id,check,result,detail\nA/1,WOOD,age,unclear,Missing DOB\n"
        "A/1,WOOD,induction,fail,Missing induction\nA/1,WOOD,age,unclear,Missing DOB\n"
        "A/1,METAL,area_open,pass,Open\nB,TEXT,area_open,pass,Open\n", encoding="utf-8")
    (tmp_path / "superseded.csv").write_text("application_id,replaced_by\nold,A/1\n", encoding="utf-8")
    (tmp_path / "rejected.csv").write_text('line_number,application_id,reason\n3,,"bad\nline"\n', encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(output):
    return create_app(output).test_client()


def detail(client, app_id="A/1"):
    return client.get("/application", query_string={"id": app_id}).get_data(as_text=True)


def save(client, decision, app_id="A/1", **fields):
    csrf = re.search(r'name="csrf_token" value="([^"]+)"', detail(client, app_id))[1]
    data = {"csrf_token": csrf, "decided_by": "Sam", "decision": decision, **fields}
    return client.post("/application", query_string={"id": app_id}, data=data)


def download(client, filename):
    response = client.get("/" + filename)
    assert response.status_code == 200
    assert response.mimetype == "text/csv"
    assert response.headers["Content-Disposition"] == f'attachment; filename="{filename}"'
    reader = csv.DictReader(io.StringIO(response.get_data(as_text=True), newline=""))
    assert reader.fieldnames == ["application_id", "decision", "reason", "note", "decided_by", "decided_at"]
    return list(reader)


def test_queue_filters_and_draft_escape(client):
    listing = client.get("/").get_data(as_text=True)
    assert "<td>WOOD, METAL</td>" in listing
    assert "2 current · 1 superseded · 1 rejected" in listing
    for filters in [{"q": "aLeX"}, {"q": "a/1"}, {"area": "WOOD"}, {"tag": "woodworking"},
                    {"rule": "fail"}, {"rule": "unclear"}, {"needs_review": "true"}]:
        page = client.get("/", query_string=filters).get_data(as_text=True)
        assert "Alex Maker" in page and "Bo Maker" not in page
    for filters in [{"rule": "pass"}, {"needs_review": "false"}]:
        page = client.get("/", query_string=filters).get_data(as_text=True)
        assert "Bo Maker" in page and "Alex Maker" not in page
    assert b"0 matching applications" in client.get("/?rule=pass&tag=woodworking").data
    page = detail(client)
    assert page.count("Missing DOB") == 1 and page.index("<h3>WOOD</h3>") < page.index("<h3>METAL</h3>")
    assert " wood " in page
    assert "AI-generated DRAFT, not a decision" in page and "A rule check failed" in page
    assert "&lt;script&gt;book()&lt;/script&gt;" in page and "&lt;b&gt;summary&lt;/b&gt;" in page
    assert "Missing DOB" in page and "Missing induction" in page
    assert " checked" not in page
    assert download(client, "decisions.csv") == []


@pytest.mark.parametrize("decision,fields", [
    ("", {}), ("approve", {}), ("book", {"decided_by": "  "}), ("decline", {"reason": " \t "}),
])
def test_invalid_decisions_leave_no_history(client, decision, fields):
    assert save(client, decision, **fields).status_code == 422
    assert download(client, "decision_history.csv") == []


def test_csrf_and_unknown_application(client):
    detail(client)
    assert client.post("/application?id=A/1", data={"decision": "book", "decided_by": "Sam"}).status_code == 400
    assert save(client, "book", csrf_token="wrong").status_code == 400
    assert client.post("/application?id=old", data={"decision": "book"}).status_code == 404
    assert download(client, "decision_history.csv") == []


def test_history_current_and_full_exports_survive_restart(client, output):
    snapshots = {p: p.read_bytes() for p in output.iterdir() if p.suffix != ".db"}
    note = 'Confirm "Saturday", please.\nAny time?'
    assert save(client, "more_info", note=note).status_code == 303
    assert " checked" not in detail(client)
    assert b"Alex Maker" in client.get("/?decision=more_info").data
    assert b"Alex Maker" not in client.get("/?decision=undecided").data
    assert save(client, "book", decided_by=" Pat ").status_code == 303
    assert save(client, "decline", app_id="B", reason="<b>Reason</b>").status_code == 303
    assert all(path.read_bytes() == content for path, content in snapshots.items())
    resumed = create_app(output).test_client()
    history = download(resumed, "decision_history.csv")
    assert [r["decision"] for r in history] == ["more_info", "book", "decline"]
    assert history[0]["note"] == note and history[1]["decided_by"] == "Pat"
    assert history[2]["reason"] == "<b>Reason</b>"
    assert all(datetime.fromisoformat(r["decided_at"]).utcoffset() == timedelta(0) for r in history)
    assert download(resumed, "decisions.csv") == history[1:]
    page = detail(resumed).split('<section id="history"')[1]
    assert page.index("Book an induction · Current") < page.index("Ask for more information")
    assert "&lt;b&gt;Reason&lt;/b&gt;" in detail(resumed, "B")
    for sql in ["UPDATE decision_history SET note = 'changed'", "DELETE FROM decision_history"]:
        with sqlite3.connect(output / "decisions.db") as db, pytest.raises(sqlite3.IntegrityError):
            db.execute(sql)
    # A rerun can remove a submission from the queue without changing either decision export.
    sources = output / "applications_current.jsonl"
    sources.write_text(sources.read_text(encoding="utf-8").splitlines()[0], encoding="utf-8")
    refreshed = create_app(output).test_client()
    assert refreshed.get("/application?id=B").status_code == 404
    assert download(refreshed, "decisions.csv") == history[1:]
    assert download(refreshed, "decision_history.csv") == history


def test_untrusted_csv_text_is_literal(client):
    assert save(client, "more_info", note="=1+1").status_code == 303
    assert download(client, "decisions.csv")[0]["note"] == "'=1+1"
