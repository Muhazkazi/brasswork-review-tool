# How Brasswork reviews an application

## From export to review queue

The CLI reads one physical JSONL line at a time. A submission needs an ID, an applicant name, an email or phone, and at least one requested area. Invalid lines go to `rejected.csv` with a line number, any available ID and a reason. For repeated IDs, the latest valid timestamp with an offset wins. The later line breaks ties and also wins if both timestamps are unusable.

For distinct IDs, matching requires a normalized name, the same valid date of birth and a matching email or phone. A submission sharing one contact with an earlier record and another with a later record can link all three. Earlier IDs go to `superseded.csv`. Staff see the winning submission as received.

Rules run locally for every requested area, using `as_of` from the input catalog. **Unknown and closed areas get a single `area_open = fail`** because the catalog lists every area accepting applicants and only an explicit open status qualifies. Staff can follow up on a typo or a closure. The result describes the area request and carries no applicant decision.

For open areas, code computes age from date of birth, checks the minimum age and named-guardian threshold, and checks the required induction against its 12-month anniversary. Availability needs 60 continuous minutes in one window and one opening slot. The program compares intervals in UTC for the catalog week, including adjacent weeks at the boundary. An earlier end time falls on the next local day. Missing or invalid time zones yield `unclear`. The draft carries each failed or unclear check with a `rules:` reason.

Requested area IDs are trimmed, uppercased and de-duplicated in first-seen order. The area-open detail records any spelling changed by normalization, and the submission view preserves the original form.

## What the model sees

Both drafters suggest only catalog areas the applicant requested and supported with experience or project text.

The request contains a temporary case number, experience, project idea, availability notes, and IDs and names of requested catalog areas. These let the model summarize interests, suggest relevant requested areas, quote evidence and raise questions for staff. The client withholds structured identity and contact fields, real application ID, birth date, guardian and emergency-contact records, inductions, weekly windows and rule results. Evaluation labels also stay local. Known identifiers and email- or phone-like strings repeated in prose are redacted. Free text can still reveal identifying details or health information.

Applicant text is delimited as untrusted data. The client checks the reply's schema, allowed tags, area IDs and verbatim quotes. Code restores the real ID and adds local findings. Two requests run concurrently by default. Transient failures and unreadable replies get at most one retry per application. A deterministic schema failure goes directly to the offline fallback. Persistent failure yields a flagged offline draft. Offline mode uses keyword and negation rules and skips the model client entirely.

## Human judgment and limits

Staff read the original alongside the draft, resolve ambiguities, confirm access arrangements and choose the outcome. The review flag requests attention. Saving a choice requires a reviewer name, plus a reason for a decline. SQLite keeps each decision and revision separately from the generated reports.

- **Language and meaning.** Offline cues are mainly English with limited multilingual keywords. They can miss dialect, negation and indirect intent. Model summaries can also misinterpret an applicant. Staff can use the source quote to check the interpretation in context.
- **Identity.** Changed names, missing birth dates or changes to both contacts can split one person's record. Coinciding names, dates and shared contacts can join different people. The tool cannot verify identity or guardianship.
- **Scheduling and deployment.** Weekly overlap describes the reference week. Capacity, holidays, reservations and future clock changes need staff attention. The app runs on loopback with a self-entered reviewer name. Shared deployment, staff authentication and actual induction booking are outside its scope.
