"""Command-line entry point for the Brasswork pipeline."""

import argparse
import json
from pathlib import Path

from .drafting.offline import draft_application
from .ingest import ingest, normalize_area_id
from .rules import write_rule_checks


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest applications, check requested areas and draft reviewer notes.")
    parser.add_argument("--input", type=Path, required=True, help="Directory containing applications.jsonl and areas.json")
    parser.add_argument("--output", type=Path, required=True, help="Directory for CSV reports and JSONL drafts")
    parser.add_argument("--offline", action="store_true", help="Run locally without network access or an API key")
    args = parser.parse_args()

    result = ingest(args.input, args.output)
    with (args.output / "applications_current.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for submission in result.current:
            stream.write(submission.source_line + "\n")
    catalog = json.loads((args.input / "areas.json").read_text(encoding="utf-8-sig"))
    checks = write_rule_checks(result.current, catalog, args.output / "rule_checks.csv")
    if args.offline:
        area_ids = {normalize_area_id(area["area_id"]) for area in catalog["areas"]}
        drafts = (draft_application(s.application, area_ids, checks[s.application_id]) for s in result.current)
    else:
        from .drafting.llm import draft_results, print_summary

        area_names = {normalize_area_id(area["area_id"]): area["name"] for area in catalog["areas"]}
        records = []

        def model_drafts():
            with (args.output / "draft_attempts.jsonl").open("w", encoding="utf-8") as diagnostics:
                for item in draft_results(result.current, area_names, checks):
                    record = item.diagnostics()
                    records.append(record)
                    print(json.dumps(record), file=diagnostics, flush=True)
                    yield item.draft

        drafts = model_drafts()
    with (args.output / "drafts.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for draft in drafts:
            stream.write(json.dumps(draft) + "\n")
    if not args.offline:
        print_summary(records, len(result.current))
    else:
        print(f"Total API calls: 0 for {len(result.current)} applications")
    print(f"Lines read: {result.lines_read}")
    print(f"Valid: {result.valid_count}")
    print(f"Rejected: {len(result.rejected)}")
    print(f"Superseded: {len(result.superseded)}")
    print(f"Current: {len(result.current)}")


if __name__ == "__main__":
    main()
