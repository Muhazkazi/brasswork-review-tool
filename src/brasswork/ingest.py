"""Read the applications export one physical line at a time."""

import csv
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Submission:
    line_number: int
    application: dict

    @property
    def application_id(self) -> str:
        return self.application["application_id"]


@dataclass
class Rejection:
    line_number: int
    application_id: str
    reason: str


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _invalid_constant(value: str):
    # Python's JSON parser otherwise accepts NaN and Infinity as extensions.
    raise ValueError(f"{value} is not a JSON number")


def _validate(record: dict) -> str:
    applicant = record.get("applicant")
    if not isinstance(applicant, dict):
        applicant = {}
    areas = record.get("requested_areas")
    area_ids = [_text(area) for area in areas if _text(area)] if isinstance(areas, list) else []

    missing = []
    if not _text(record.get("application_id")):
        missing.append("application_id")
    if not _text(applicant.get("name")):
        missing.append("applicant name")
    if not (_text(applicant.get("email")) or _text(applicant.get("phone"))):
        missing.append("contact (email or phone)")
    if not area_ids:
        missing.append("requested_areas (a list containing at least one non-blank area ID)")
    if missing:
        return "Missing or invalid: " + ", ".join(missing)

    record["application_id"] = _text(record["application_id"])
    record["requested_areas"] = area_ids
    availability = record.get("availability")
    if not isinstance(availability, dict):
        availability = record["availability"] = {}
    windows = availability.get("windows")
    availability["windows"] = [w for w in windows if isinstance(w, dict)] if isinstance(windows, list) else []
    return ""


def read_applications(path: Path) -> tuple[list[Submission], list[Rejection]]:
    submissions = []
    rejections = []
    with path.open("rb") as source:
        for number, raw in enumerate(source, start=1):
            # Empty and whitespace-only lines are separators. Count them for line numbers.
            if not raw.strip():
                continue
            try:
                record = json.loads(raw.decode("utf-8"), parse_constant=_invalid_constant)
            except (ValueError, RecursionError) as exc:
                rejections.append(Rejection(number, "", f"Invalid JSON: {exc}"))
                continue
            if not isinstance(record, dict):
                rejections.append(Rejection(number, "", "Expected a JSON object"))
                continue
            reason = _validate(record)
            if reason:
                rejections.append(Rejection(number, _text(record.get("application_id")), reason))
            else:
                submissions.append(Submission(number, record))
    return submissions, rejections


def write_rejections(path: Path, rejections: list[Rejection]) -> None:
    with path.open("w", encoding="utf-8", errors="backslashreplace", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("line_number", "application_id", "reason"))
        for row in rejections:
            writer.writerow((row.line_number, row.application_id, row.reason))
