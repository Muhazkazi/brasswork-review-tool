import json
import runpy
import socket
import sys
import threading
from pathlib import Path

import httpx


def run_cli(tmp_path, monkeypatch, *flags):
    data = Path(__file__).resolve().parents[1] / "data"
    (tmp_path / "areas.json").write_bytes(b"\xef\xbb\xbf" + (data / "areas.json").read_bytes())
    apps = [{"application_id": f"private-{i}", "requested_areas": ["TEXT"],
             "applicant": {"name": "Maker", "phone": "5550000"}, "experience": "I sew."} for i in range(5)]
    (tmp_path / "applications.jsonl").write_text("\n".join(map(json.dumps, apps)), encoding="utf-8-sig",
                                               newline="\r\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("LLM_BASE_URL", "http://provider.invalid/v1")
    monkeypatch.setenv("LLM_MODEL", "fake-model")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setattr(sys, "argv", ["brasswork", "--input", ".", "--output", "output", *flags])
    runpy.run_module("brasswork", run_name="__main__")
    output = tmp_path / "output"
    extras = set() if "--offline" in flags else {"draft_attempts.jsonl"}
    assert {p.name for p in output.iterdir()} == extras | {
        "applications_current.jsonl", "drafts.jsonl", "rejected.csv", "superseded.csv", "rule_checks.csv"}
    return [json.loads(line) for line in (output / "drafts.jsonl").read_text().splitlines()]


def test_offline_with_configured_provider_forbids_llm_import_and_socket_creation(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("offline network access")

    monkeypatch.setitem(sys.modules, "brasswork.drafting.llm", None)
    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    drafts = run_cli(tmp_path, monkeypatch, "--offline")
    assert len(drafts) == 5 and all(d["drafted_by"] == "offline" for d in drafts)
    assert all("LLM draft failed, offline fallback used" not in d["review_reasons"] for d in drafts)


def test_online_cli_drafts_concurrently_and_isolates_failures_in_input_order(tmp_path, monkeypatch):
    first_four = threading.Barrier(4, timeout=10)

    def respond(self, request):
        content = json.loads(request.content)["messages"][1]["content"]
        case = json.loads(content.splitlines()[1])["application_id"]
        if case != "case-5":
            first_four.wait()
        if case == "case-2":
            return httpx.Response(403)
        note = {"application_id": case, "summary": f"Sewing project for {case}.", "tags": ["textiles"],
                "suggested_areas": [], "evidence": [], "questions_for_staff": [], "review_reasons": [],
                "needs_review": False, "model": "", "drafted_by": "llm"}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(note)}}]})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    drafts = run_cli(tmp_path, monkeypatch)
    assert [d["application_id"] for d in drafts] == [f"private-{i}" for i in range(5)]
    assert [d["drafted_by"] for d in drafts] == ["llm", "offline", "llm", "llm", "llm"]
    assert [d["summary"] for d in drafts if d["drafted_by"] == "llm"] == [
        f"Sewing project for case-{i}." for i in (1, 3, 4, 5)]
    assert all(d["needs_review"] and any(r.startswith("rules:") for r in d["review_reasons"]) for d in drafts)
