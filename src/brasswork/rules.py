"""Deterministic, per-area checks for current applications."""

from calendar import monthrange
from datetime import date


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
