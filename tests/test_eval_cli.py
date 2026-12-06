import csv
import json
import socket
import sys

import httpx
import pytest

from brasswork.eval import main


def sample(sample_id):
    return {"sample_id": sample_id, "experience": "I sew.", "project_idea": "A coat.",
            "expected_tags": ["textiles"], "expected_needs_review": False}


def setup_input(tmp_path, records):
    (tmp_path / "areas.json").write_text(json.dumps({"as_of": "2031-04-02", "areas": []}))
    (tmp_path / "labelled_sample.jsonl").write_bytes(b"\n".join(records))
    return ["--input", str(tmp_path), "--output", str(tmp_path)]


def test_offline_logs_bad_lines_and_scores_remaining_cases(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("offline evaluation accessed the network")

    monkeypatch.setitem(sys.modules, "brasswork.drafting.llm", None)
    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    row = json.dumps(sample("a")).encode()
    invalid = json.dumps(dict(sample("b"), expected_needs_review="false")).encode()
    args = setup_input(tmp_path, [b"\xff", b"", invalid, row, row])
    (tmp_path / "rejected.csv").write_text("existing pipeline log")
    main([*args, "--offline"])
    with (tmp_path / "eval" / "rejected.csv").open(newline="") as stream:
        rejected = list(csv.DictReader(stream))
    assert [(r["line_number"], r["application_id"]) for r in rejected] == [("1", ""), ("3", "b"), ("5", "a")]
    assert all(r["reason"] for r in rejected)
    assert (tmp_path / "rejected.csv").read_text() == "existing pipeline log"
    md = (tmp_path / "eval.md").read_text(encoding="utf-8")
    assert "| Drafts scored | 3 |" in md and "| Catalog as_of | 2031-04-02 |" in md
    assert "| Mean pairwise tag Jaccard | 100.00% |" in md and "No observed disagreements." in md


def test_both_scores_each_run_and_compares_the_same_cases(tmp_path, monkeypatch):
    row = dict(sample("private-sample"), availability={"notes": "private note"}, requested_areas=["TEXT"])
    args = setup_input(tmp_path, [json.dumps(row).encode()])
    monkeypatch.setenv("LLM_BASE_URL", "http://example.invalid")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    calls = []

    def respond(self, request):
        data = json.loads(json.loads(request.content)["messages"][1]["content"].splitlines()[1])
        assert data == {"application_id": "case-1", "experience": row["experience"],
                        "project_idea": row["project_idea"], "requested_areas": [], "availability.notes": ""}
        calls.append(data)
        note = {"tags": ["textiles"] if len(calls) == 1 else [], "summary": "Coat project.",
                "evidence": [], "suggested_areas": [], "questions_for_staff": [],
                "needs_review": len(calls) > 1, "review_reasons": []}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(note)}}]})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    main([*args, "--both", "--runs", "2"])
    md = (tmp_path / "eval.md").read_text(encoding="utf-8")
    assert len(calls) == 2
    assert "| Model | none (deterministic) | test-model |" in md
    assert "| Exact-match rate | 100.00% | 50.00% |" in md
    assert "| Identical needs_review across all runs | 100.00% | 0.00% |" in md
    assert "| Mean pairwise tag Jaccard | 100.00% | 0.00% |" in md
    assert "∅ / true (runs 2)" in md and "| private-sample | 100.00% | 50.00% |" in md


def test_accepts_initial_utf8_signature_only_at_start_of_file(tmp_path):
    encoded = json.dumps(sample("first")).encode("utf-8-sig")
    args = setup_input(tmp_path, [encoded, encoded, json.dumps(sample("last")).encode()])
    catalog = tmp_path / "areas.json"
    catalog.write_bytes(b"\xef\xbb\xbf" + catalog.read_bytes())
    main([*args, "--offline", "--runs", "1"])
    assert "| Sample size | 2 |" in (tmp_path / "eval.md").read_text(encoding="utf-8")
    with (tmp_path / "eval" / "rejected.csv").open(newline="") as stream:
        rejected, = csv.DictReader(stream)
    assert rejected["line_number"] == "2" and "BOM" in rejected["reason"]


def test_llm_fallback_reports_failure_and_scores_only_content_flags(tmp_path, monkeypatch):
    args = setup_input(tmp_path, [json.dumps(sample("clear")).encode(),
                                json.dumps(dict(sample("empty"), experience="", expected_needs_review=True)).encode()])
    monkeypatch.setenv("LLM_BASE_URL", "")
    main([*args, "--runs", "1"])
    md = (tmp_path / "eval.md").read_text(encoding="utf-8")
    assert "| Offline fallbacks | 2 |" in md
    assert "| false | 1 | 0 |" in md and "| true | 0 | 1 |" in md
    assert "| false | 0 | 1 |" in md  # The pipeline also flags the otherwise clear fallback.
    assert "| Mean pairwise tag Jaccard | — |" in md


def test_empty_sample_and_nonpositive_runs(tmp_path):
    args = setup_input(tmp_path, [b"{}"])
    main([*args, "--offline"])
    md = (tmp_path / "eval.md").read_text(encoding="utf-8")
    assert "| Sample size | 0 |" in md and "| Exact-match rate | — |" in md
    assert "No valid samples to compare." in md
    with pytest.raises(SystemExit) as exc:
        main([*args, "--runs", "0"])
    assert exc.value.code == 2
