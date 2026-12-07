"""Read the applications export one physical line at a time."""

import csv
import json
import re
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path


@dataclass
class Submission:
    line_number: int
    application: dict
    source_line: str = field(repr=False, default="")
    area_requests: dict[str, list[str]] = field(default_factory=dict, repr=False)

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


# Recover only a simple ID at the object boundary, optionally after up to two
# complete string members. Never search arbitrary prose or nested objects.
_LEADING_ID = re.compile(
    r'^\s*\{\s*(?:"[^"\\\x00-\x1f]+"\s*:\s*"[^"\\\x00-\x1f]*"\s*,\s*){0,2}'
    r'"application_id"\s*:\s*"([A-Za-z0-9][A-Za-z0-9_.-]{0,127})"(?=\s*(?:[,}]|$))'
)


def normalize_area_id(raw: object) -> str:
    return _text(raw).upper()


def requested_areas(application: dict) -> dict[str, list[str]]:
    """Ordered canonical IDs, with distinct submitted spellings that differ."""
    result = {}
    values = application.get("requested_areas")
    if isinstance(values, list):
        for raw in values:
            area_id = normalize_area_id(raw)
            if area_id:
                variants = result.setdefault(area_id, [])
                if raw != area_id and raw not in variants:
                    variants.append(raw)
    return result


def _validate(record: dict, areas: dict[str, list[str]]) -> str:
    applicant = record.get("applicant")
    if not isinstance(applicant, dict):
        applicant = {}

    missing = []
    if not _text(record.get("application_id")):
        missing.append("application_id")
    if not _text(applicant.get("name")):
        missing.append("applicant name")
    if not (_text(applicant.get("email")) or _text(applicant.get("phone"))):
        missing.append("contact (email or phone)")
    if not areas:
        missing.append("requested_areas (a list containing at least one non-blank area ID)")
    if missing:
        return "Missing or invalid: " + ", ".join(missing)

    record["application_id"] = _text(record["application_id"])
    record["requested_areas"] = list(areas)
    availability = record.get("availability")
    if not isinstance(availability, dict):
        availability = record["availability"] = {}
    windows = availability.get("windows")
    availability["windows"] = windows if isinstance(windows, list) else []
    return ""


def _read_applications(path: Path) -> tuple[int, list[Submission], list[Rejection]]:
    submissions = []
    rejections = []
    number = 0
    # Decode bad bytes reversibly so one malformed line cannot break buffered reads.
    with path.open(encoding="utf-8-sig", errors="surrogateescape") as source:
        for number, raw in enumerate(source, start=1):
            # Empty and whitespace-only lines are separators. Count them for line numbers.
            if not raw.strip():
                continue
            try:
                if re.search(r"[\udc80-\udcff]", raw):
                    raise ValueError("invalid UTF-8")
                record = json.loads(raw, parse_constant=_invalid_constant)
            except (ValueError, RecursionError) as exc:
                match = _LEADING_ID.match(raw, 0, 512)
                app_id = match[1] if match and raw.count('"application_id"') == 1 else ""
                rejections.append(Rejection(number, app_id, f"Invalid JSON: {exc}"))
                continue
            if not isinstance(record, dict):
                rejections.append(Rejection(number, "", "Expected a JSON object"))
                continue
            areas = requested_areas(record)
            reason = _validate(record, areas)
            if reason:
                rejections.append(Rejection(number, _text(record.get("application_id")), reason))
            else:
                submissions.append(Submission(number, record, raw.rstrip("\r\n"), areas))
    return number, submissions, rejections


def read_applications(path: Path) -> tuple[list[Submission], list[Rejection]]:
    _, submissions, rejections = _read_applications(path)
    return submissions, rejections


def _recency(submission: Submission) -> tuple[bool, datetime | None, int]:
    try:
        stamp = datetime.fromisoformat(_text(submission.application.get("submitted_at")))
    except ValueError:
        stamp = None
    if stamp is not None and stamp.tzinfo is None:
        stamp = None
    # Offset-aware datetimes compare by instant. Undated records sort first,
    # and equal instants (or two unknown instants) use the later physical line.
    return stamp is not None, stamp, submission.line_number


def _distinct_ids(submissions: list[Submission], rejections: list[Rejection]) -> list[Submission]:
    by_id = defaultdict(list)
    for submission in submissions:
        by_id[submission.application_id].append(submission)

    winners = []
    for copies in by_id.values():
        winner = max(copies, key=_recency)
        winners.append(winner)
        for copy in copies:
            if copy.line_number == winner.line_number:
                continue
            detail = f"different source text from winning line {winner.line_number}, retained by timestamp then line number"
            if copy.source_line == winner.source_line:
                detail = f"identical to line {winner.line_number}"
            rejections.append(Rejection(copy.line_number, copy.application_id, f"duplicate application_id ({detail})"))
    return winners


def _phone_key(value: object) -> str:
    phone = re.sub(r"[\s().-]", "", _text(value))
    if not re.fullmatch(r"\+?[0-9]+", phone):
        return ""
    # Indian mobile numbers in the export use local, trunk-0 and +91 forms.
    match = re.fullmatch(r"(?:\+?91|0)?([6-9][0-9]{9})", phone)
    return match[1] if match else phone


def _contact_keys(submission: Submission) -> Iterator[tuple[str, str, str, str]]:
    applicant = submission.application["applicant"]
    name = " ".join(applicant["name"].casefold().split())
    dob = _text(applicant.get("date_of_birth"))
    try:
        parsed_dob = date.fromisoformat(dob)
    except ValueError:
        return
    if parsed_dob.isoformat() != dob:
        return
    # Name and valid DOB protect shared family contacts. A missing DOB or a
    # change of both contacts may leave a real repeat separate. Preserve email
    # dots and +tags because alias rules depend on the provider.
    email = _text(applicant.get("email")).replace("\u200b", "").strip().casefold()
    if email:
        yield name, dob, "email", email
    phone = _phone_key(applicant.get("phone"))
    if phone:
        yield name, dob, "phone", phone


def _person_groups(submissions: list[Submission]) -> Iterator[list[Submission]]:
    contacts = defaultdict(list)
    for submission in submissions:
        for key in _contact_keys(submission):
            contacts[key].append(submission)

    # Follow shared contacts transitively: a middle submission can connect an
    # old email to a new phone. Visit each contact bucket just once.
    seen_lines = set()
    for submission in submissions:
        if submission.line_number in seen_lines:
            continue
        group = []
        pending = [submission]
        while pending:
            member = pending.pop()
            if member.line_number in seen_lines:
                continue
            seen_lines.add(member.line_number)
            group.append(member)
            for key in _contact_keys(member):
                pending.extend(contacts.pop(key, ()))
        yield group


@dataclass
class IngestResult:
    lines_read: int
    valid_count: int
    rejected: list[Rejection]
    superseded: list[tuple[str, str]]
    current: list[Submission]


def ingest(input_dir: Path, output_dir: Path) -> IngestResult:
    lines_read, valid, rejected = _read_applications(input_dir / "applications.jsonl")
    # Invalid lines have no identity to match on. If the newest submission is
    # invalid, the earlier valid submission stays current.
    unique = _distinct_ids(valid, rejected)
    current = []
    replacements = {}
    for group in _person_groups(unique):
        winner = max(group, key=_recency)
        current.append(winner)
        for member in group:
            if member.line_number != winner.line_number:
                replacements[member.line_number] = (member.application_id, winner.application_id)
    rejected.sort(key=lambda row: row.line_number)
    current.sort(key=lambda row: row.line_number)
    superseded = [replacements[line] for line in sorted(replacements)]

    output_dir.mkdir(parents=True, exist_ok=True)
    write_rejections(output_dir / "rejected.csv", rejected)
    with (output_dir / "superseded.csv").open("w", encoding="utf-8", errors="backslashreplace", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("application_id", "replaced_by"))
        writer.writerows(superseded)
    return IngestResult(lines_read, len(valid), rejected, superseded, current)


def write_rejections(path: Path, rejections: list[Rejection]) -> None:
    with path.open("w", encoding="utf-8", errors="backslashreplace", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("line_number", "application_id", "reason"))
        for row in rejections:
            writer.writerow((row.line_number, row.application_id, row.reason))
