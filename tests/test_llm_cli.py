import json
import runpy
import socket
import sys
import threading
from pathlib import Path

import httpx


def run_cli(tmp_path, monkeypatch, *flags, count=5):
    data = Path(__file__).resolve().parents[1] / "data"
    (tmp_path / "areas.json").write_bytes(b"\xef\xbb\xbf" + (data / "areas.json").read_bytes())
    apps = [{"application_id": f"private-{i}", "requested_areas": ["TEXT"],
             "applicant": {"name": "Maker", "phone": "5550000"}, "experience": "I sew."} for i in range(count)]
    (tmp_path / "applications.jsonl").write_text("\n".join(map(json.dumps, apps)), encoding="utf-8-sig",
                                               newline="\r\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("LLM_BASE_URL", "http://provider.invalid/v1")
    monkeypatch.setenv("LLM_MODEL", "fake-model")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setattr(sys, "argv", ["brasswork", "--input", ".", "--output", "output", *flags])
    runpy.run_module("brasswork", run_name="__main__")
    output = tmp_path / "output"
    extras = {"drafts.partial.jsonl"}
    if "--offline" not in flags:
        extras.add("draft_attempts.jsonl")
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
    first_two = threading.Barrier(2, timeout=10)

    def respond(self, request):
        content = json.loads(request.content)["messages"][1]["content"]
        case = json.loads(content.splitlines()[1])["application_id"]
        if case != "case-5":
            first_two.wait()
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


def test_interrupt_keeps_completed_drafts_and_resume_retries_only_missing_or_fallback(tmp_path, monkeypatch, capsys):
    import pytest

    monkeypatch.setenv("LLM_CONCURRENCY", "1")
    calls = []
    def respond(self, request):
        case = json.loads(json.loads(request.content)["messages"][1]["content"].splitlines()[1])["application_id"]
        calls.append(case)
        if len(calls) == 2:
            return httpx.Response(403)
        if len(calls) == 3:
            raise KeyboardInterrupt()
        draft = {"application_id": case, "summary": "Sewing project.", "tags": [], "suggested_areas": [],
                 "evidence": [], "questions_for_staff": [], "needs_review": False, "review_reasons": [],
                 "drafted_by": "llm", "model": ""}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(draft)}}]})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    with pytest.raises(SystemExit) as stop:
        run_cli(tmp_path, monkeypatch)
    assert stop.value.code == 130 and "interrupted: 2/5 saved" in capsys.readouterr().err
    output = tmp_path / "output"
    assert not (output / "drafts.jsonl").exists()
    partial = output / "drafts.partial.jsonl"
    assert [json.loads(s)["drafted_by"] for s in partial.read_text().splitlines()] == ["llm", "offline"]
    with partial.open("ab") as stream:
        stream.write(b'{"broken"')
    drafts = run_cli(tmp_path, monkeypatch, "--resume")
    assert [d["application_id"] for d in drafts] == [f"private-{i}" for i in range(5)]
    assert all(d["drafted_by"] == "llm" for d in drafts)
    assert calls == ["case-1", "case-2", "case-3", "case-2", "case-3", "case-4", "case-5"]
    assert run_cli(tmp_path, monkeypatch, "--resume") == drafts
    assert len(calls) == 7


def test_progress_uses_stderr_and_actual_counts(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", lambda self, request: httpx.Response(403))
    run_cli(tmp_path, monkeypatch, count=21)
    captured = capsys.readouterr()
    assert captured.err.splitlines() == ["mode: llm (model=fake-model)", "drafted 10/21 (llm 0, fallback 10)",
                                         "drafted 20/21 (llm 0, fallback 20)", "drafted 21/21 (llm 0, fallback 21)"]
    assert "http 403 | 21 | 21" in captured.out and "Total API calls: 21 for 21 applications" in captured.out


def test_limit_applies_after_ingest_and_bounds_paid_calls(tmp_path, monkeypatch, capsys):
    calls = []
    def respond(self, request):
        calls.append(request)
        return httpx.Response(403)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    drafts = run_cli(tmp_path, monkeypatch, "--limit", "2")
    assert [d["application_id"] for d in drafts] == ["private-0", "private-1"]
    assert len(calls) == 2
    output = tmp_path / "output"
    assert len((output / "applications_current.jsonl").read_text().splitlines()) == 2
    assert "private-2" not in (output / "rule_checks.csv").read_text()
    assert "Total API calls: 2 for 2 applications" in capsys.readouterr().out
    assert run_cli(tmp_path, monkeypatch, "--limit", "0") == [] and len(calls) == 2


def test_configured_concurrency_ceiling(tmp_path, monkeypatch):
    import time

    monkeypatch.setenv("LLM_CONCURRENCY", "3")
    lock = threading.Lock()
    barrier = threading.Barrier(3, timeout=3)
    active = peak = count = 0
    def respond(self, request):
        nonlocal active, peak, count
        with lock:
            count += 1
            active += 1
            peak = max(peak, active)
            first_wave = count <= 3
        if first_wave:
            barrier.wait()
        time.sleep(.02)
        with lock:
            active -= 1
        return httpx.Response(403)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    run_cli(tmp_path, monkeypatch, count=7)
    assert count == 7 and peak == 3
