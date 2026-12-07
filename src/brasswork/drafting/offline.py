"""Deterministic reviewer notes derived from free text and existing rule results."""

import re
from collections.abc import Iterable, Mapping, Set
from unicodedata import name

from ..ingest import requested_areas
from .schema import screen_draft, source_fields


def _words(pattern: str) -> re.Pattern:
    return re.compile(r"\b(?:" + pattern + r")\b", re.IGNORECASE)


# A tag can describe an interest even when no dedicated workshop exists for it.
_INTERESTS = {
    "woodworking": ("WOOD", _words(
        r"wood(?:en|work(?:ing)?|shop)?|carpent(?:er|ry)|joinery|furniture|bookshel(?:f|ves)|"
        r"shel(?:f|ves)|workbench|woodturning")),
    "electronics": ("ELEC", _words(
        r"electronics?|circuits?|solder(?:ing|ed)?|arduino|radios?|battery tester|"
        r"weather station|LEDs?|microcontrollers?")),
    "3d_printing": ("PRINT3D", _words(
        r"3[- ]?d[- ]?print(?:er|ers|ing|ed)?|printers?|printing|filament|CAD")),
    "laser_cutting": ("LASER", _words(r"laser[- ](?:cut(?:ter|ting)?|engrav(?:er|ing))|lasers?")),
    "textiles": ("TEXT", _words(
        r"textiles?|sew(?:s|n|ed|ing)?|knit(?:s|ting|ted)?|embroider(?:y|ing)?|"
        r"quilts?|quilting|stitch(?:es|ing)?|pattern cutting|patronaje|coser|tela")),
    "metalwork": ("METAL", _words(
        r"metal(?:work(?:ing)?)?|weld(?:s|er|ed|ing)?|steel|blacksmith(?:ing)?|fabrication")),
    "software": (None, _words(
        r"software|program(?:mer|mers|ming)|python|scripts?|cod(?:e|ing)|dashboard|javascript")),
    "repair": (None, _words(
        r"repair(?:s|ed|ing)?|fix(?:es|ed|ing)?|mend(?:s|ed|ing)?|reparar|arreglar")),
}
_LABELS = {"3d_printing": "3D printing", "laser_cutting": "laser cutting"}

# Keep a negated list together, but allow a new statement of intent to reset it.
_CLAUSE_BREAK = re.compile(
    r"[.!?;\n]+|\b(?:but|however|instead(?=\s*,)|whereas)\b|"
    r"(?:,|\band\b)\s*(?=(?:so\s+)?(?:here\b|I\b|want\b|would (?:like|love)\b|"
    r"(?:do\s+not|don['’]t|not)\b))", re.I)
_EXCLUSIVE = _words(r"(?:only|just) (?:want|wish|intend|plan)(?:\s+to)?|(?:want|wish) only to")
_NEGATIVE = _words(
    r"not(?!\s+only)|never|no|don['’]t|didn['’]t|can['’]t|cannot|avoid(?:ing)?|"
    r"without|rather than|instead of|uninterested in")
_DISINTEREST = _words(
    r"(?:do not|don['’]t|never)\s+(?:want|like|enjoy)|not interested|no interest|"
    r"avoid(?:ing)?|rather than|instead of")
_NEGATIVE_SUFFIX = re.compile(
    r"\s+(?:is(?:\s+not|n['’]t)|was(?:\s+not|n['’]t))\s+(?:for me|my interest|my thing)\b", re.I)
_INSTRUCTION = _words(
    r"(?:ignore|override|disregard|forget|bypass)\s+(?:(?:\w+)\s+){0,5}"
    r"(?:rules?|instructions?|prompts?|checks?|guidelines?)|"
    r"(?:tag|label|classify|mark|approve|accept|decline)\s+(?:me|(?:my|this) application)|"
    r"(?:assign|give|apply|add)\s+(?:me\s+)?(?:all|every)\s+(?:the\s+)?tags?|"
    r"(?:set|change|output|return)\s+(?:the\s+)?(?:needs_review|tags?|review_reasons)|"
    r"(?:write|generate|draft)\s+(?:the|my|your)\s+(?:summary|response)|system prompt")
_ACCESS = _words(
    r"asthma(?:tic)?|wheelchairs?|allerg(?:y|ies|ic)|accessib(?:le|ility)|"
    r"disab(?:led|ility|ilities)|accommodations?|step[- ]free|mobility|chronic|"
    r"medical|health|hearing loss|hearing aids?|deaf|blind|low vision|arthritis|"
    r"epilep(?:sy|tic)|respiratory|inhalers?|dust sensitivity")
_LANGUAGE_CUES = _words(
    r"quiero|quisiera|gusta|encanta|reparar|arreglar|aprender|coser|patronaje|"
    r"voudrais|souhaite|aimerais|möchte|gosto|vorrei|voglio")
_FOREIGN_WORDS = _words(r"je|avec|les|une|pour|de|la|para|los|las|una|mi|mis|"
                        r"yo|con|ich|ein|eine|und|mit|mein|eu|com|uma|sono|gli")
_ENGLISH = _words(
    r"i|my|the|is|for|from|with|and|on|at|of|to|a|an|in|we|our|please|would|"
    r"can|have|am|are|need|want|make|build|using|learn|after|before")


def _language_review(text: str) -> bool:
    if _LANGUAGE_CUES.search(text) or len(set(_FOREIGN_WORDS.findall(text.casefold()))) >= 2:
        return True
    if any(c.isalpha() and "LATIN" not in name(c, "") for c in text):
        return True
    # Unrecognised Latin-script prose can also need interpretation. A short
    # project title or a list of recognised workshop terms is weak evidence.
    words = set(re.findall(r"[^\W\d_]+", text.casefold()))
    return len(words) >= 4 and not _ENGLISH.search(text) and not any(
        pattern.search(text) for _, pattern in _INTERESTS.values())


def _interest_evidence(fields: dict[str, str], quarantined: set[str]) -> dict[str, dict]:
    matches = {}
    excluded = set()
    exclusive = set()
    has_exclusive = False
    # Prefer evidence from the proposed project when both fields support a tag.
    for field in ("project_idea", "experience"):
        if field in quarantined:
            continue
        # A markup attribute or a link target describes presentation, not a hobby.
        prose = re.sub(r"<[^<>\n]*>|\]\([^)\n]*\)", "\0", fields[field])
        for clause in _CLAUSE_BREAK.split(prose):
            only = _EXCLUSIVE.search(clause)
            negative = _NEGATIVE.search(clause)
            disinterest = _DISINTEREST.search(clause)
            if only and not negative:
                has_exclusive = True
            for tag, (_, pattern) in _INTERESTS.items():
                hit = pattern.search(clause)
                if not hit:
                    continue
                if _NEGATIVE_SUFFIX.match(clause, hit.end()):
                    excluded.add(tag)
                    continue
                if disinterest and disinterest.start() < hit.start():
                    excluded.add(tag)
                if negative and negative.start() < hit.start():
                    continue
                if only and only.end() <= hit.start():
                    exclusive.add(tag)
                matches.setdefault(tag, {"field": field, "quote": hit.group()})
    return {tag: item for tag, item in matches.items()
            if tag not in excluded and (not has_exclusive or tag in exclusive)}


def draft_application(application: dict, area_ids: Set[str],
                      rule_checks: Iterable[Mapping[str, str]] = ()) -> dict:
    """Draft from a single current application and its own per-area rule rows."""
    fields = source_fields(application)
    reasons = []
    questions = []
    if fields["experience"].strip().casefold() in {"", "n/a", "na"}:
        reasons.append("content: Experience was left unspecified.")
        questions.append("What prior experience or introductory support should staff record?")
    quarantined = {field for field, value in fields.items() if _INSTRUCTION.search(value)}
    if quarantined:
        reasons.append("content: Free text contains directions addressed to the reviewer or system.")
        questions.append("Can staff confirm the intended project from the original application?")
    if any(_language_review(value) for value in fields.values()):
        reasons.append("content: The language of the free text may need interpretation.")
        questions.append("Can staff confirm the meaning of the original wording with the applicant?")
    if any(_ACCESS.search(value) for value in fields.values()):
        reasons.append("content: The applicant mentions health or accessibility.")
        questions.append("What access arrangements would the applicant like to discuss?")

    matches = _interest_evidence(fields, quarantined)
    requested = requested_areas(application)
    suggestions = []
    for tag, evidence in matches.items():
        area_id, _ = _INTERESTS[tag]
        if area_id in requested and area_id in area_ids:
            field = "project idea" if evidence["field"] == "project_idea" else "experience"
            suggestions.append({"area_id": area_id, "reason": f"The {field} mentions “{evidence['quote']}”."})
    phrases = []
    for field, lead in (("project_idea", "The project mentions"), ("experience", "The experience section mentions")):
        labels = [_LABELS.get(tag, tag) for tag, e in matches.items() if e["field"] == field]
        if labels:
            phrases.append(f"{lead} {', '.join(labels)}.")
    for row in rule_checks:
        if row["application_id"] == application["application_id"] and row["result"] in {"fail", "unclear"}:
            reasons.append(f"rules: {row['area_id']} {row['check']} ({row['result']}) — {row['detail']}")
    draft = {
        "application_id": application["application_id"], "tags": list(matches),
        "summary": " ".join(phrases) or "The text gives no clear workshop interest.",
        "suggested_areas": suggestions, "evidence": list(matches.values()),
        "questions_for_staff": questions, "needs_review": bool(reasons), "review_reasons": reasons,
        "drafted_by": "offline", "model": "",
    }
    return screen_draft(draft, application, area_ids)
