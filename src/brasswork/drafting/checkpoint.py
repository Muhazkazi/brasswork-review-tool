"""Persist completed work independently of submission order."""

import hashlib
import json
from pathlib import Path

from .schema import validate_draft


def checkpoint_digest(application, checks, area_names, draft):
    data = json.dumps([application, checks, area_names, draft], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def _records(path):
    if path.exists():
        with path.open("rb") as stream:
            for line in stream:
                try:
                    value = json.loads(line)
                except (ValueError, RecursionError):
                    continue
                if isinstance(value, dict) and isinstance(value.get("application_id"), str):
                    yield value


def load_completed(directory, submissions, checks, areas):
    apps = {s.application_id: s.application for s in submissions}
    fingerprints = {r["application_id"]: r.get("checkpoint_sha256") for r in _records(directory / "draft_attempts.jsonl")
                    if r.get("drafted_by") == "llm"}
    completed = {}
    for draft in _records(directory / "drafts.partial.jsonl"):
        app_id = draft["application_id"]
        if app_id not in apps or draft.get("drafted_by") != "llm":
            continue
        expected = fingerprints.get(app_id)
        try:
            if expected and expected != checkpoint_digest(apps[app_id], checks[app_id], areas, draft):
                continue
            validate_draft(draft, apps[app_id], areas.keys())
        except (TypeError, ValueError, RecursionError):
            continue
        completed[app_id] = draft
    return completed


def open_journal(path: Path, resume: bool):
    # Isolate a torn last line so a new append always starts a readable record.
    if resume and path.exists() and path.stat().st_size:
        with path.open("rb+") as stream:
            stream.seek(-1, 2)
            if stream.read(1) != b"\n":
                stream.write(b"\n")
    return path.open("a" if resume else "w", encoding="utf-8", newline="\n")
