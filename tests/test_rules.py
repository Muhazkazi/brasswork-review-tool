from datetime import date

import pytest

from brasswork.rules import check_age, check_induction


AS_OF = date(2026, 12, 1)
WOOD = {"min_age": 16, "guardian_below": 18, "induction": "IND-WOOD"}
METAL = {"min_age": 18, "guardian_below": 18, "induction": "IND-METAL"}


@pytest.mark.parametrize(("dob", "guardian", "area", "result", "detail"), [
    ("2010-12-01", None, WOOD, "fail", "needs named guardian"),
    ("2010-12-01", {"name": "  "}, WOOD, "fail", "needs named guardian"),
    ("2010-12-01", {"name": "Parent"}, WOOD, "pass", "Age 16"),
    ("2010-12-01", {"name": "Parent"}, METAL, "fail", "below minimum of 18"),
    ("2008-12-01", None, METAL, "pass", "Age 18"),
    ("2008-12-02", None, METAL, "fail", "Age 17"),
    (None, None, METAL, "unclear", "Missing date of birth"),
    ("2008-02-30", None, METAL, "unclear", "Invalid date of birth"),
    ("2026-12-02", None, METAL, "unclear", "future"),
])
def test_age(dob, guardian, area, result, detail):
    application = {"applicant": {"date_of_birth": dob, "stated_age": 19}, "guardian": guardian}
    actual, reason = check_age(application, area, AS_OF)
    assert actual == result and detail in reason
    if actual != "unclear":
        assert "stated age 19" in reason


@pytest.mark.parametrize(("dates", "result", "detail"), [
    (["2025-12-01"], "fail", "expired on 2026-12-01 (expiry day excluded)"),
    (["2025-12-02"], "pass", "until 2026-12-02 (expiry day excluded)"),
    (["2026-12-01"], "pass", "until 2027-12-01"),
    ([], "fail", "No IND-WOOD on record"),
    ([None], "unclear", "invalid completion date"),
    (["2026-12-02"], "unclear", "future"),
    (["2025-03-01", "unknown"], "unclear", "invalid completion date"),
    (["2025-12-02", "unknown", "2025-03-01"], "pass", "until 2026-12-02"),
])
def test_required_induction(dates, result, detail):
    records = [{"induction": "IND-WOOD", "completed_on": value} for value in dates]
    records.append({"induction": "IND-METAL", "completed_on": "2026-11-01"})
    actual, reason = check_induction({"inductions": records}, WOOD, AS_OF)
    assert actual == result and detail in reason


def test_leap_day_induction_expires_on_february_28():
    application = {"inductions": [{"induction": "IND-WOOD", "completed_on": "2024-02-29"}]}
    actual, detail = check_induction(application, WOOD, date(2025, 2, 28))
    assert actual == "fail" and "2025-02-28" in detail
