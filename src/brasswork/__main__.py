"""Command-line entry point for the Brasswork pipeline."""

import argparse
from pathlib import Path

from .ingest import ingest


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest Brasswork applications.")
    parser.add_argument("--input", type=Path, required=True, help="Directory containing applications.jsonl")
    parser.add_argument("--output", type=Path, required=True, help="Directory for ingestion CSV files")
    parser.add_argument("--offline", action="store_true", help="Run locally without network access or an API key")
    args = parser.parse_args()

    # Both modes currently run only the local ingestion stage.
    result = ingest(args.input, args.output)
    print(f"Lines read: {result.lines_read}")
    print(f"Valid: {result.valid_count}")
    print(f"Rejected: {len(result.rejected)}")
    print(f"Superseded: {len(result.superseded)}")
    print(f"Current: {len(result.current)}")


if __name__ == "__main__":
    main()
