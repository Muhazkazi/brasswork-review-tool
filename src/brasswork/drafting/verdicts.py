"""Deterministic screening of reviewer prose. Evidence has its own source check."""

import re


VERDICT_REASON = "content: model output contained a verdict; removed"

_DECISION = r"(?:accept|approve|admit|decline|reject|refuse|enroll?|induct)"
_BASE = rf"(?:{_DECISION}|book)"
_PAST = r"(?:accepted|approved|admitted|declined|rejected|refused|booked|enrolled|inducted)"
_GERUND = r"(?:accepting|approving|admitting|declining|rejecting|refusing|booking|enrolling|inducting)"
_OUTCOME = r"(?:acceptances?|approvals?|admissions?|rejections?|refusals?|bookings?|enroll?ments?|inductions?)"
_PERSON = (r"(?:(?:(?:this|that|these|those|the|all|both)\s+)?"
           r"(?:applicants?|applications?|candidates?|makers?|people|persons?)|them|her|him|me|you)")
_ADVICE = (r"(?:recommend(?:s|ed|ing|ations?)?|suggest(?:s|ed|ing|ions?)?|"
           r"advis(?:e[sd]?|ing)|advice)")
_MODAL = r"(?:should|must|ought\s+to|needs?\s+to|has\s+to|have\s+to|can)"
_NEG = r"(?:not|never)"
_QUALIFIER = r"(?:(?:also|definitely|certainly|strongly|immediately)\s+)?"
_LINKS = r"(?:(?:that|we|you|staff|they|he|she|should|must|to|against|not|for|is|would|be)\s+)*"

# Match actions in decision contexts. In particular a noun such as "a book"
# or "book covers" in a workshop project is not an instruction to book anyone.
_PATTERNS = [
    # Recommendations in active and passive voice.
    rf"{_ADVICE}\s+{_LINKS}(?:{_DECISION}|{_GERUND}|{_PAST}|{_OUTCOME})",
    rf"{_ADVICE}\s+{_LINKS}(?:we|staff|you|they|to|should|must)\s+book",
    rf"{_ADVICE}\s+{_PERSON}\s+for\s+(?:{_OUTCOME}|{_GERUND})",
    rf"(?:{_OUTCOME}|{_GERUND})\s+(?:is\s+|was\s+)?(?:recommended|suggested|advised)",
    # Direct instructions, questions and judgments about an applicant.
    rf"(?:(?:we|staff|you)\s+{_MODAL}|(?:should|could|can)\s+(?:we|staff))"
    rf"\s+(?:{_NEG}\s+)?{_BASE}",
    rf"(?:{_DECISION}s?|{_GERUND}|{_PAST})\s+{_PERSON}",
    rf"(?:^|(?<=[:,;])\s*|(?:please|to|we|staff|and|should|must|would|will|can|could|\w+['’]d|let['’]s)\s+)"
    rf"book\s+{_PERSON}",
    rf"{_MODAL}\s+(?:{_NEG}\s+)?{_QUALIFIER}(?:be|get)\s+(?:{_NEG}\s+)?{_QUALIFIER}{_PAST}",
    rf"(?:do\s+not|don['’]t|never|should(?:n['’]t|\s+not)|must(?:n['’]t|\s+not))\s+{_BASE}",
    rf"{_PERSON}\s+(?:(?:is|are|was|were|has\s+been|have\s+been|be)\s+)?"
    rf"(?:{_NEG}\s+)?(?:{_PAST}|ineligible|eligible)",
    rf"(?:they|she|he)\s+(?:are|is|were|was|have\s+been|has\s+been)\s+(?:{_NEG}\s+)?{_PAST}",
    rf"{_PERSON}\s+should\s+(?:get|receive)\s+(?:an?\s+)?{_OUTCOME}",
    # Terse decisions, suitability labels and the pre-existing rule-judgment check.
    rf"(?:^|(?<=:)\s*)(?:{_PAST}\b|{_DECISION}(?=[.!?]?\s*$))",
    r"(?:good|great|strong|excellent|ideal|suitable|poor|bad|weak)\s+(?:fit|candidates?)",
    r"(?:un(?:suitable|fit)|(?:not|\w+n['’]t)\s+(?:a\s+(?:good|suitable)\s+fit|(?:well\s+)?suited|suitable))",
    r"(?:passes|fails|meets|satisfies)\s+(?:the\s+|all\s+)?"
    r"(?:age|induction|availability|eligibility)\s+(?:checks?|rules?|requirements?)",
]
_VERDICT = re.compile(r"(?<!\w)(?:" + "|".join(_PATTERNS) + r")\b", re.I)
_SENTENCES = re.compile(r"(?<=[.!?])\s+")


def without_verdicts(text: str) -> str:
    """Keep clean text verbatim unless a sentence needs to be removed."""
    sentences = _SENTENCES.split(text)
    kept = [sentence for sentence in sentences if not _VERDICT.search(sentence.strip())]
    return text if len(kept) == len(sentences) else " ".join(kept).strip()
