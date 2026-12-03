# Changelog

## [Unreleased]

### Added

- Application ingestion validates each physical JSONL line and records all missing required fields in `rejected.csv`.
- Ingestion rejects duplicate submission IDs and records earlier applications from the same person in `superseded.csv`. Offset-aware submission times and physical line numbers determine which submission is current.
