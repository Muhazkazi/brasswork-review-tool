# Changelog

## [Unreleased]

### Fixed

- UTF-8 exports with a leading BOM work in the pipeline and evaluation.
- Overnight windows and opening slots overlap across midnight, including Sunday into Monday.
- Redacting email addresses in model input scales to long, unbroken words.

### Added

- A local Flask review queue supports filters, per-area checks, draft evidence, staff decision entry and CSV downloads for current decisions and full history.

- Staff decisions are recorded in a separate append-only SQLite history with reviewer names and UTC timestamps.

- Pipeline runs preserve each current submission as received in `applications_current.jsonl` for staff review.

- Evaluate labelled samples with the pipeline drafters and compare offline and model output side by side. The Markdown report includes tag and review accuracy, missed reviews, disagreements, repeatability and timing.

- The CLI can draft reviewer notes through an OpenAI-compatible endpoint using a limited application payload. It validates evidence and tags, preserves local review findings, and falls back per application when a model request fails.

- The offline pipeline writes one validated reviewer draft per current application to `drafts.jsonl`, with interest-based area suggestions, verbatim evidence, staff questions, and separate content and rule review reasons.

- Area-specific age and named-guardian checks use date of birth on the export date. Required inductions expire at the start of their 12-month anniversary.
- Availability checks compare weekly windows and opening hours in their IANA time zones and report the longest single overlap.
- The CLI writes `rule_checks.csv` for every area requested on current applications. Unknown and closed areas receive only the area status check.

- Run ingestion with `python -m brasswork --input <dir> --output <dir> [--offline]` to write both CSV reports and print line, validation, and matching counts.

- Application ingestion validates each physical JSONL line and records all missing required fields in `rejected.csv`.
- Ingestion rejects duplicate submission IDs and records earlier applications from the same person in `superseded.csv`. Offset-aware submission times and physical line numbers determine which submission is current.
