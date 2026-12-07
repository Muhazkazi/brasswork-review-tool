"""Validate a draft against its original application and the current catalog."""

from collections.abc import Set

from ..ingest import requested_areas
from .verdicts import VERDICT_REASON, without_verdicts

ALLOWED_TAGS = frozenset({
    "woodworking", "electronics", "3d_printing", "laser_cutting",
    "textiles", "metalwork", "software", "repair",
})
_FIELDS = {
    "application_id", "tags", "summary", "suggested_areas", "evidence",
    "questions_for_staff", "needs_review", "review_reasons", "drafted_by", "model",
}


def source_fields(application: dict) -> dict[str, str]:
    availability = application.get("availability")
    notes = availability.get("notes") if isinstance(availability, dict) else None
    values = {"experience": application.get("experience"),
              "project_idea": application.get("project_idea"), "availability.notes": notes}
    return {name: value if isinstance(value, str) else "" for name, value in values.items()}


def _object(value: object, keys: set[str], label: str) -> None:
    if not isinstance(value, dict) or value.keys() != keys:
        raise ValueError(f"{label} must contain exactly {', '.join(sorted(keys))}")


def _text(value: object, label: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")


def is_source_quote(item: object, sources: dict[str, str]) -> bool:
    if not isinstance(item, dict) or item.keys() != {"field", "quote"}:
        return False
    field, quote = item["field"], item["quote"]
    return (isinstance(field, str) and field in sources and isinstance(quote, str)
            and bool(quote.strip()) and quote in sources[field])


def _validate_structure(draft: dict, application: dict) -> None:
    _object(draft, _FIELDS, "draft")
    for name in ("application_id", "summary", "drafted_by"):
        _text(draft[name], name)
    if draft["application_id"] != application.get("application_id"):
        raise ValueError("application_id does not match the source application")
    if not isinstance(draft["model"], str) or (draft["drafted_by"] == "offline" and draft["model"]):
        raise ValueError("model must be a string, empty for offline drafts")
    if not isinstance(draft["needs_review"], bool):
        raise ValueError("needs_review must be a boolean")
    for name in ("tags", "questions_for_staff", "review_reasons", "evidence", "suggested_areas"):
        if not isinstance(draft[name], list):
            raise ValueError(f"{name} must be a list")
    for name in ("tags", "questions_for_staff", "review_reasons"):
        for item in draft[name]:
            _text(item, name)
    tags = draft["tags"]
    if not ALLOWED_TAGS.issuperset(tags) or len(set(tags)) != len(tags):
        raise ValueError("tags must be allowed and unique")
    sources = source_fields(application)
    for item in draft["evidence"]:
        if not is_source_quote(item, sources):
            raise ValueError("evidence quote must occur verbatim in its named source field")


def screen_draft(draft: dict, application: dict, area_ids: Set[str], *,
                 offline_fallback: dict | None = None) -> dict:
    """Return the original draft if clean, otherwise a marked, sanitized copy."""
    _validate_structure(draft, application)
    summary = without_verdicts(draft["summary"])
    questions = [kept for item in draft["questions_for_staff"] if (kept := without_verdicts(item))]
    reasons = [kept for item in draft["review_reasons"] if (kept := without_verdicts(item))]
    found_verdict = (summary != draft["summary"] or questions != draft["questions_for_staff"]
                     or reasons != draft["review_reasons"])
    requested = requested_areas(application)
    allowed = requested.keys() & area_ids
    areas = {}
    repairs = []
    for area in draft["suggested_areas"]:
        area_id = area.get("area_id") if isinstance(area, dict) else None
        raw_reason = area.get("reason") if isinstance(area, dict) else None
        reason = without_verdicts(raw_reason) if isinstance(raw_reason, str) else None
        found_verdict |= isinstance(raw_reason, str) and raw_reason != reason
        if not isinstance(area_id, str) or area_id not in allowed:
            repairs.append("content: Removed an unrequested or unknown area from suggested_areas.")
            continue
        _object(area, {"area_id", "reason"}, "suggested area")
        _text(raw_reason, "reason")
        if not reason:
            continue
        if area_id in areas:
            repairs.append("content: Dropped a duplicate suggested_areas entry.")
        else:
            areas[area_id] = dict(area, reason=reason)
    if found_verdict:
        repairs.append(VERDICT_REASON)
    ordered_areas = [areas[key] for key in requested if key in areas]
    if not repairs:
        return draft if ordered_areas == draft["suggested_areas"] else dict(draft, suggested_areas=ordered_areas)

    if not summary and draft["drafted_by"] == "llm":
        if offline_fallback is None:
            raise ValueError("A verdict-only model summary requires an offline fallback")
        # The caller has already screened the application-specific offline draft.
        result = dict(offline_fallback)
    else:
        result = dict(draft, summary=summary or "Staff should review the original application.",
                      suggested_areas=ordered_areas, questions_for_staff=questions, review_reasons=reasons)
    result["review_reasons"] = list(dict.fromkeys([*result["review_reasons"], *repairs]))
    result["needs_review"] = True
    return result


def validate_draft(draft: dict, application: dict, area_ids: Set[str]) -> None:
    """Raise ValueError on invalid or verdict-bearing drafts, without modifying them."""
    if screen_draft(draft, application, area_ids) is not draft:
        raise ValueError("Draft contains a verdict or invalid or unordered area suggestions")
