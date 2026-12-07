import csv
import json
import runpy
import sys
from datetime import date
from pathlib import Path

import pytest

from brasswork.rules import check_age, check_availability, check_induction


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


def window(day, start, end):
    return {"day": day, "from": start, "to": end}


def availability(windows, slots, zone="Asia/Kolkata", as_of=AS_OF):
    return check_availability({"timezone": zone, "windows": windows},
                              {"open_slots": slots}, "Asia/Kolkata", as_of)


@pytest.mark.parametrize(("end", "minutes", "result"), [
    ("19:00", 60, "pass"), ("18:59", 59, "fail"), ("18:00", 0, "fail"),
])
def test_single_window_overlap_boundary(end, minutes, result):
    actual, detail = availability([window("Tue", "17:00", end)], [("Tue", "18:00", "21:00")])
    assert actual == result and f"Best overlap {minutes} minutes" in detail


def test_windows_are_not_summed_across_a_slot():
    windows = [window("Tue", "18:00", "18:30"), window("Tue", "18:30", "19:00")]
    result, detail = availability(windows, [("Tue", "18:00", "21:00")])
    assert result == "fail" and "30 minutes" in detail


@pytest.mark.parametrize(("win", "slot", "minutes"), [
    (window("Sun", "23:30", "01:15"), ("Mon", "00:15", "02:00"), 60),
    (window("Mon", "00:15", "02:00"), ("Sun", "23:30", "01:14"), 59),
    (window("Sat", "22:00", "01:30"), ("Sat", "23:30", "01:00"), 90),
])
def test_overnight_windows_and_slots(win, slot, minutes):
    result, detail = availability([win], [slot])
    assert result == ("pass" if minutes >= 60 else "fail")
    assert f"Best overlap {minutes} minutes" in detail


@pytest.mark.parametrize(("zone", "win", "slot"), [
    ("Europe/London", window("Sun", "18:00", "20:00"), ("Mon", "00:15", "01:15")),
    ("Asia/Tokyo", window("Mon", "01:00", "02:00"), ("Sun", "21:30", "22:30")),
])
def test_window_can_cross_midnight_and_either_end_of_area_week(zone, win, slot):
    result, detail = availability([win], [slot], zone)
    assert result == "pass" and "60 minutes" in detail


def test_reference_date_determines_dst_offset():
    win = [window("Tue", "12:30", "13:30")]
    slots = [("Tue", "18:00", "19:00")]
    assert availability(win, slots, "Europe/London", date(2026, 12, 1))[0] == "pass"
    result, detail = availability(win, slots, "Europe/London", date(2026, 7, 1))
    assert result == "fail" and "0 minutes" in detail


def test_overnight_window_cannot_reach_24_hours_at_a_clock_change():
    result, detail = availability([window("Sun", "00:30", "00:00")], [("Sun", "12:00", "14:00")],
                                  "Europe/London", date(2026, 10, 25))
    assert result == "unclear" and "24 hours" in detail


@pytest.mark.parametrize(("zone", "windows", "reason"), [
    (None, [], "Missing availability timezone"),
    (" ", [], "Missing availability timezone"),
    ("Invalid/City", [], "Invalid availability timezone"),
    ("Asia", [], "Invalid availability timezone"),
    ("Asia\\Kolkata", [], "Invalid availability timezone"),
    ("../UTC", [], "Invalid availability timezone"),
    ("UTC", [], "No availability windows"),
    ("UTC", [window("Tues", "12:00", "14:00")], "Invalid weekday"),
    ("UTC", [window("Tue", "25:00", "26:00")], "Invalid time"),
    ("UTC", [window("Tue", "12:00", "12:00")], "shorter than 24 hours"),
    ("UTC", [window("Tue", "12:30", "13:29"), None], "Invalid availability window"),
])
def test_invalid_availability_is_unclear_even_after_a_valid_window(zone, windows, reason):
    result, detail = availability(windows, [("Tue", "18:00", "19:00")], zone)
    assert result == "unclear" and reason in detail


@pytest.mark.parametrize("invalid_first", [False, True])
def test_valid_metal_window_proves_overlap_despite_bad_sibling(invalid_first):
    catalog = json.loads((Path(__file__).resolve().parents[1] / "data/areas.json").read_bytes())
    metal = next(area for area in catalog["areas"] if area["area_id"] == "METAL")
    windows = [window("Fri", "18:00", "20:00"), window("Fri", "18:00", "n/a")]
    if invalid_first:
        windows.reverse()
    result, detail = check_availability({"timezone": catalog["slot_timezone"], "windows": windows},
                                        metal, catalog["slot_timezone"], date.fromisoformat(catalog["as_of"]))
    assert result == "pass" and "120 minutes" in detail
    assert "Ignored invalid windows: Invalid time" in detail


def test_cli_checks_every_requested_area_on_the_current_submission(tmp_path, monkeypatch):
    catalog_file = Path(__file__).resolve().parents[1] / "data" / "areas.json"
    catalog = json.loads(catalog_file.read_text(encoding="utf-8"))
    catalog["as_of"] = "2024-12-01"
    next(area for area in catalog["areas"] if area["area_id"] == "METAL")["area_id"] = "Metal"
    (tmp_path / "areas.json").write_text(json.dumps(catalog), encoding="utf-8")
    applicant = {"name": "Maker", "phone": "5550100", "date_of_birth": "2008-12-01"}
    current = {
        "application_id": "CURRENT", "applicant": applicant, "submitted_at": "2024-11-10T10:00:00Z",
        "requested_areas": ["LASER", "UNKNOWN", "WOOD", " metal ", "METAL", "WOOD", "metal"],
        "guardian": {"name": "Parent"},
        "inductions": [{"induction": "IND-WOOD", "completed_on": "2024-01-01"}],
        "availability": {"timezone": "Asia/Kolkata", "windows": [window("Tue", "18:00", "19:00")]},
    }
    older = dict(current, application_id="OLD", submitted_at="2024-11-01T10:00:00Z")
    duplicate = dict(older, application_id="CURRENT", requested_areas=["TEXT"])
    bad = dict(current, application_id="BAD", applicant={})
    (tmp_path / "applications.jsonl").write_text(
        "\n".join(map(json.dumps, [older, duplicate, bad, current])), encoding="utf-8"
    )
    output = tmp_path / "output"
    monkeypatch.setattr(sys, "argv", ["brasswork", "--input", str(tmp_path), "--output", str(output), "--offline"])
    runpy.run_module("brasswork", run_name="__main__")
    with (output / "rule_checks.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert {r["application_id"] for r in rows} == {"CURRENT"}
    assert [(r["area_id"], r["check"], r["result"]) for r in rows] == [
        ("LASER", "area_open", "fail"), ("UNKNOWN", "area_open", "fail"),
        ("WOOD", "area_open", "pass"), ("WOOD", "age", "pass"),
        ("WOOD", "induction", "pass"), ("WOOD", "availability", "pass"),
        ("METAL", "area_open", "pass"), ("METAL", "age", "fail"),
        ("METAL", "induction", "fail"), ("METAL", "availability", "fail"),
    ]
    assert "closed" in rows[0]["detail"]
    assert rows[1]["detail"] == "area_id not in areas.json"
    assert "Age 16" in rows[3]["detail"]
    assert rows[2]["detail"] == "Area is open"
    assert rows[6]["detail"] == "Area is open (submitted as ' metal ', 'metal')"
    drafts = [json.loads(line) for line in (output / "drafts.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [draft["application_id"] for draft in drafts] == ["CURRENT"]
    assert sum(r.startswith("rules:") for r in drafts[0]["review_reasons"]) == sum(
        r["result"] in {"fail", "unclear"} for r in rows)
