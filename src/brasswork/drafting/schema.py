"""Validate a draft against its original application and the current catalog."""

from collections.abc import Set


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


def validate_draft(draft: dict, application: dict, area_ids: Set[str]) -> None:
    """Raise ValueError on invalid JSON-shaped data, without modifying the draft."""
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
    for area in draft["suggested_areas"]:
        _object(area, {"area_id", "reason"}, "suggested area")
        _text(area["area_id"], "area_id")
        _text(area["reason"], "reason")
        if area["area_id"] not in area_ids:
            raise ValueError("suggested area_id is absent from the catalog")
    sources = source_fields(application)
    for item in draft["evidence"]:
        if not is_source_quote(item, sources):
            raise ValueError("evidence quote must occur verbatim in its named source field")
