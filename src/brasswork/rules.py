"""Deterministic, per-area checks for current applications."""

import csv
import json
import re
from calendar import monthrange
from collections import defaultdict
from collections.abc import Iterable, Iterator
from datetime import UTC, date, datetime, time, timedelta
from functools import cache
from pathlib import Path
from zoneinfo import ZoneInfo, available_timezones

from .ingest import Submission, normalize_area_id, requested_areas


def _date(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == value else None


def check_age(application: dict, area: dict, as_of: date) -> tuple[str, str]:
    applicant = application["applicant"]
    raw_dob = applicant.get("date_of_birth")
    dob = _date(raw_dob)
    if dob is None:
        return "unclear", "Invalid date of birth" if raw_dob else "Missing date of birth"
    if dob > as_of:
        return "unclear", "Date of birth is in the future"

    age = as_of.year - dob.year - ((as_of.month, as_of.day) < (dob.month, dob.day))
    result = "pass"
    detail = f"Age {age}"
    if age < area["min_age"]:
        result = "fail"
        detail += f", below minimum of {area['min_age']}"
    elif age < area["guardian_below"]:
        guardian = application.get("guardian")
        name = guardian.get("name") if isinstance(guardian, dict) else None
        if isinstance(name, str) and name.strip():
            detail += ", named guardian on record"
        else:
            result = "fail"
            detail += ", needs named guardian"
    else:
        detail += ", meets age requirement"

    stated = applicant.get("stated_age")
    if isinstance(stated, (int, float, str)):
        if str(stated).strip() != str(age) and stated != age:
            detail += f" (stated age {str(stated).strip()[:30]})"
    elif stated is not None:
        detail += " (invalid stated age)"
    return result, detail


def check_induction(application: dict, area: dict, as_of: date) -> tuple[str, str]:
    required = area["induction"]
    records = application.get("inductions", [])
    if records is None:
        records = []
    if not isinstance(records, list):
        return "unclear", "Invalid induction record"

    latest = None
    issue = None
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get("induction"), str):
            issue = "Incomplete induction record"
            continue
        if record["induction"] != required:
            continue
        completed = _date(record.get("completed_on"))
        if completed is None:
            issue = f"{required} has an invalid completion date"
        elif completed > as_of:
            issue = f"{required} completion date is in the future"
        elif latest is None or completed > latest:
            latest = completed

    if latest is not None:
        # Valid up to, but excluding, the 12-month anniversary. A Feb 29
        # anniversary falls on Feb 28 when the following year is not a leap year.
        year = latest.year + 1
        expiry = date(year, latest.month, min(latest.day, monthrange(year, latest.month)[1]))
        if as_of < expiry:
            return "pass", f"{required} valid until {expiry} (expiry day excluded)"
        if issue is None:
            return "fail", f"{required} expired on {expiry} (expiry day excluded)"
    if issue:
        return "unclear", issue
    return "fail", f"No {required} on record"


_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_timezone_names = cache(available_timezones)


def _timezone(name: object, label: str) -> ZoneInfo:
    if name is None or (isinstance(name, str) and not name.strip()):
        raise ValueError(f"Missing {label} timezone")
    if not isinstance(name, str) or name not in _timezone_names():
        raise ValueError(f"Invalid {label} timezone")
    return ZoneInfo(name)


def _clock(value: object) -> time:
    if not isinstance(value, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value):
        raise ValueError("Invalid time (expected HH:MM)")
    return time.fromisoformat(value)


def _interval(day, start, end, zone: ZoneInfo, monday: date) -> tuple[datetime, datetime]:
    if day not in _DAYS:
        raise ValueError("Invalid weekday")
    start_time, end_time = _clock(start), _clock(end)
    if end_time == start_time:
        raise ValueError("Window must be shorter than 24 hours")
    local_day = monday + timedelta(days=_DAYS.index(day))
    end_day = local_day + timedelta(days=1) if end_time < start_time else local_day
    return (datetime.combine(local_day, start_time, zone).astimezone(UTC),
            datetime.combine(end_day, end_time, zone).astimezone(UTC))


def check_availability(availability: dict, area: dict, slot_timezone: str, as_of: date) -> tuple[str, str]:
    monday = as_of - timedelta(days=as_of.weekday())
    try:
        applicant_zone = _timezone(availability.get("timezone"), "availability")
        area_zone = _timezone(slot_timezone, "area")
        windows = availability.get("windows")
        if not isinstance(windows, list) or not windows:
            raise ValueError("No availability windows")

        slots = [_interval(*slot, area_zone, monday) for slot in area["open_slots"]]
    except ValueError as exc:
        return "unclear", str(exc)

    best = 0
    problems = []
    for window in windows:
        try:
            if not isinstance(window, dict):
                raise ValueError("Invalid availability window")
            # A Monday slot in the area's week can be Sunday for the applicant
            # (and vice versa). Localize adjacent weeks before comparing in UTC
            # so zoneinfo uses the offset in effect on each actual date.
            for week in (-1, 0, 1):
                start, end = _interval(window.get("day"), window.get("from"), window.get("to"),
                                       applicant_zone, monday + timedelta(weeks=week))
                overlap = max((min(end, closes) - max(start, opens) for opens, closes in slots),
                              default=timedelta(0))
                if end - start >= timedelta(days=1):
                    # A clock change can extend an otherwise valid local window.
                    if week == 0 or overlap > timedelta(0):
                        problems.append("Window must be shorter than 24 hours")
                    continue
                best = max(best, overlap // timedelta(minutes=1))
        except ValueError as exc:
            problems.append(str(exc))
    detail = f"Best overlap {best} minutes (60 required)"
    if problems:
        issue = "; ".join(dict.fromkeys(problems))
        if best < 60:
            return "unclear", issue
        detail += f". Ignored invalid windows: {issue}"
    return ("pass" if best >= 60 else "fail"), detail


def rule_rows(current: Iterable[Submission], catalog: dict) -> Iterator[tuple[str, str, str, str, str]]:
    as_of = date.fromisoformat(catalog["as_of"])
    areas = {normalize_area_id(area["area_id"]): area for area in catalog["areas"]}
    for submission in current:
        application = submission.application
        app_id = submission.application_id
        for area_id, variants in (submission.area_requests or requested_areas(application)).items():
            original = f" (submitted as {', '.join(map(repr, variants))})" if variants else ""
            area = areas.get(area_id)
            if area is None:
                yield app_id, area_id, "area_open", "fail", "area_id not in areas.json" + original
                continue
            if area["status"] != "open":
                yield app_id, area_id, "area_open", "fail", f"Area status is {area['status']}" + original
                continue
            yield app_id, area_id, "area_open", "pass", "Area is open" + original
            yield app_id, area_id, "age", *check_age(application, area, as_of)
            yield app_id, area_id, "induction", *check_induction(application, area, as_of)
            availability = application["availability"]
            yield app_id, area_id, "availability", *check_availability(availability, area, catalog["slot_timezone"], as_of)


def write_rule_checks(current: Iterable[Submission], catalog_path: Path | dict, output_path: Path) -> dict:
    """Write the CSV and return the same findings grouped by application."""
    catalog = catalog_path
    if isinstance(catalog_path, Path):
        with catalog_path.open(encoding="utf-8-sig") as source:
            catalog = json.load(source)
    columns = ("application_id", "area_id", "check", "result", "detail")
    checks_by_id = defaultdict(list)
    with output_path.open("w", encoding="utf-8", errors="backslashreplace", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        for row in rule_rows(current, catalog):
            writer.writerow(row)
            checks_by_id[row[0]].append(dict(zip(columns, row, strict=True)))
    return checks_by_id
