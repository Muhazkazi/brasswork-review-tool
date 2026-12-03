# Changelog

## [Unreleased]

### Added

- Run ingestion with `python -m brasswork --input <dir> --output <dir> [--offline]` to write both CSV reports and print line, validation, and matching counts.

- Application ingestion validates each physical JSONL line and records all missing required fields in `rejected.csv`.
- Ingestion rejects duplicate submission IDs and records earlier applications from the same person in `superseded.csv`. Offset-aware submission times and physical line numbers determine which submission is current.
