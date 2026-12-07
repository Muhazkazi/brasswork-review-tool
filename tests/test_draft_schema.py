import pytest

from brasswork.drafting.schema import screen_draft, validate_draft


APP = {"application_id": "A", "experience": "I sew.", "project_idea": "A quilt.",
       "availability": {"notes": "After lunch"}, "requested_areas": ["TEXT"]}


@pytest.fixture
def draft():
    return {
        "application_id": "A", "tags": ["textiles"], "summary": "Interested in sewing.",
        "suggested_areas": [{"area_id": "TEXT", "reason": "Sewing interest"}],
        "evidence": [{"field": "availability.notes", "quote": "lunch"}],
        "questions_for_staff": [], "needs_review": False, "review_reasons": [],
        "drafted_by": "offline", "model": "",
    }


def test_shared_contract_supports_offline_and_model_drafts(draft):
    validate_draft(draft, APP, {"TEXT"})
    draft.update(drafted_by="llm", model="test-model")
    validate_draft(draft, APP, {"TEXT"})


@pytest.mark.parametrize(("key", "value"), [
    ("extra", ""), ("application_id", "B"), ("summary", 12), ("drafted_by", None),
    ("model", "unexpected"), ("model", {}), ("needs_review", 1),
    ("tags", "textiles"), ("tags", ["textiles", "textiles"]), ("tags", ["quilting"]),
    ("tags", [{}]), ("questions_for_staff", [None]), ("review_reasons", "rules"),
    ("suggested_areas", [{"area_id": "OTHER", "reason": "Nearby"}]),
    ("suggested_areas", [{"area_id": "TEXT", "reason": []}]),
    ("evidence", [{"field": "project_idea", "quote": "sew"}]),
    ("evidence", [{"field": "experience", "quote": "SEW"}]),
    ("evidence", [{"field": "availability.notes", "quote": ""}]),
    ("evidence", [{"field": "applicant.name", "quote": "A"}]),
    ("evidence", [{"field": "experience", "quote": "sew", "score": 1}]),
])
def test_rejects_invalid_draft(draft, key, value):
    draft[key] = value
    with pytest.raises(ValueError):
        validate_draft(draft, APP, {"TEXT"})


def test_requires_all_fields(draft):
    del draft["evidence"]
    with pytest.raises(ValueError):
        validate_draft(draft, APP, {"TEXT"})


@pytest.mark.parametrize(("key", "value"), [
    ("summary", "I recommend accepting this applicant."),
    ("summary", "We suggest that staff enrol the applicants."),
    ("summary", "I advise refusing admission."),
    ("summary", "I recommend that she be enrolled."),
    ("summary", "I would suggest them for approval."),
    ("summary", "I recommend that we book a slot."),
    ("summary", "Rejection is recommended."),
    ("summary", "They should be declined."),
    ("summary", "They should definitely be accepted."),
    ("summary", "They are approved."),
    ("summary", "Please book these candidates."),
    ("questions_for_staff", ["Are they good candidates?"]),
    ("suggested_areas", [{"area_id": "TEXT", "reason": "Do not accept."}]),
    ("review_reasons", ["content: Not suitable for this studio."]),
    ("review_reasons", ["content: Accepted for the workshop."]),
])
def test_validator_rejects_verdicts_without_modifying_the_draft(draft, key, value):
    draft[key] = value
    with pytest.raises(ValueError, match="verdict"):
        validate_draft(draft, APP, {"TEXT"})
    assert draft[key] == value and not draft["needs_review"]


def test_book_project_title_is_valid_reviewer_prose(draft):
    draft["summary"] = "Book."
    validate_draft(draft, dict(APP, project_idea="Book."), {"TEXT"})


def test_shared_screen_drops_unrequested_areas_with_a_review_reason(draft):
    draft.update(drafted_by="llm", model="mock")
    draft["suggested_areas"].append({"area_id": "ELEC", "reason": "Soldering interest"})
    catalog = {"TEXT", "ELEC"}
    with pytest.raises(ValueError, match="area suggestion"):
        validate_draft(draft, APP, catalog)
    screened = screen_draft(draft, APP, catalog)
    assert screened["suggested_areas"] == [draft["suggested_areas"][0]]
    assert screened["needs_review"] and any("requested" in r for r in screened["review_reasons"])
    validate_draft(screened, APP, catalog)
