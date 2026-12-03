"""Command-line entry point for the Brasswork pipeline."""

import argparse
import json
from pathlib import Path

from .drafting.offline import draft_application
from .ingest import ingest
from .rules import write_rule_checks


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest applications, check requested areas and draft reviewer notes.")
    parser.add_argument("--input", type=Path, required=True, help="Directory containing applications.jsonl and areas.json")
    parser.add_argument("--output", type=Path, required=True, help="Directory for CSV reports and JSONL drafts")
    parser.add_argument("--offline", action="store_true", help="Run locally without network access or an API key")
    args = parser.parse_args()

    result = ingest(args.input, args.output)
    catalog = json.loads((args.input / "areas.json").read_text(encoding="utf-8"))
    checks = write_rule_checks(result.current, catalog, args.output / "rule_checks.csv")
    area_ids = {area["area_id"] for area in catalog["areas"]}
    with (args.output / "drafts.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for submission in result.current:
            draft = draft_application(submission.application, area_ids, checks[submission.application_id])
            stream.write(json.dumps(draft) + "\n")
    print(f"Lines read: {result.lines_read}")
    print(f"Valid: {result.valid_count}")
    print(f"Rejected: {len(result.rejected)}")
    print(f"Superseded: {len(result.superseded)}")
    print(f"Current: {len(result.current)}")


if __name__ == "__main__":
    main()
