# Changelog

## Unreleased

- Added `--limit N` for inexpensive runs on the first N current submissions after ingestion and deduplication.

- The CLI prints its drafting mode at startup and progress with model and fallback counts every ten saved drafts.

- Completed drafts are flushed to a resumable checkpoint. Interrupted runs retain saved work, and final drafts publish atomically in original application order.

- Deterministic draft validation failures use no retries. Run summaries report actual calls against the number of applications.

- Workers share 429 cooldowns from retry and reset headers, and a daily-quota response stops further API calls for the run.

- Added configurable completion budget, reasoning effort, concurrency, timeout and temperature, with provider-specific parameters opt-in on unknown endpoints.

- Model drafts now record per-attempt status, failure cause and provider token usage in a separate diagnostics file, with aggregate counts at the end of the run.

- Offline suggestions are limited to requested catalog areas. Shared draft screening removes unrequested or duplicate suggestions and flags the repair for staff.
- Malformed JSON lines now retain a confidently recoverable leading application ID in `rejected.csv`.
- Rules, model requests and the review queue now use each requested area once, in submission order, with normalized IDs and original spellings in the area-open detail.
- Availability now passes when any valid window proves 60 minutes of overlap and reports problems with ignored windows.
- Online and offline drafts now remove applicant verdicts from summaries, area reasons, staff questions and review reasons, and flag the draft for human review. An emptied model summary triggers the application's offline draft. Verbatim applicant evidence is preserved.

## v1.0 (pending release)

- Added an OpenAI-compatible drafter with environment-based configuration, redaction, quote and tag validation, bounded retries, and a per-application offline fallback.
- Added a labelled-sample evaluation for tag quality, review flags, individual disagreements, run-to-run stability, latency and fallback counts.
- Added a local Flask queue with filtering, original submissions, area checks and clearly labelled drafts. The pipeline now writes `applications_current.jsonl` for staff review.
- Added append-only staff decisions in SQLite, a required reason for declines, and CSV downloads for latest decisions and full history.
- Fixed handling of leading UTF-8 BOMs in JSON and JSONL exports. Availability now handles overnight windows and opening slots across the week boundary. Email redaction handles long, unbroken text efficiently.
- Documented setup, offline and model runs, staff review, evaluation, model inputs and known limitations.

## v0.1

- Delivered the end-to-end offline pipeline with no network or credential dependency.
- Added line-level validation, duplicate-ID handling, repeat-applicant matching and the `rejected.csv` and `superseded.csv` reports.
- Added deterministic area, age, guardian, induction and time-zone-aware availability checks in `rule_checks.csv`.
- Added validated offline reviewer notes in `drafts.jsonl` with interest tags, source quotes, staff questions and separate content and rule findings.
