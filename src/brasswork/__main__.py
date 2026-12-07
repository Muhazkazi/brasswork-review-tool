"""Command-line entry point for the Brasswork pipeline."""

import argparse
import json
import sys
from contextlib import ExitStack
from threading import Lock
from pathlib import Path

from .drafting.checkpoint import checkpoint_digest, load_completed, open_journal
from .drafting.offline import draft_application
from .ingest import ingest, normalize_area_id
from .rules import write_rule_checks


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest applications, check requested areas and draft reviewer notes.")
    parser.add_argument("--input", type=Path, required=True, help="Directory containing applications.jsonl and areas.json")
    parser.add_argument("--output", type=Path, required=True, help="Directory for CSV reports and JSONL drafts")
    parser.add_argument("--offline", action="store_true", help="Run locally without network access or an API key")
    parser.add_argument("--resume", action="store_true", help="Reuse validated LLM drafts from this output directory")
    parser.add_argument("--limit", type=int, metavar="N", help="Process the first N current applications")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 0:
        parser.error("--limit must be non-negative")

    if args.offline:
        print("mode: offline", file=sys.stderr, flush=True)
    else:
        from .drafting.llm import Settings, print_summary, run_drafts
        try:
            settings = Settings.load()
        except ValueError as exc:
            parser.error(str(exc))
        print(f"mode: llm (model={settings.model or 'unconfigured'})", file=sys.stderr, flush=True)

    result = ingest(args.input, args.output)
    current = result.current[:args.limit]
    with (args.output / "applications_current.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for submission in current:
            stream.write(submission.source_line + "\n")
    catalog = json.loads((args.input / "areas.json").read_text(encoding="utf-8-sig"))
    checks = write_rule_checks(current, catalog, args.output / "rule_checks.csv")
    area_names = {normalize_area_id(area["area_id"]): area["name"] for area in catalog["areas"]}
    completed = load_completed(args.output, current, checks, area_names) if args.resume else {}
    reused = set(completed)
    llm_count = len(reused)
    if reused:
        print(f"resumed {len(reused)} LLM drafts", file=sys.stderr)
    records = []
    lock = Lock()
    apps = {s.application_id: s.application for s in current}
    try:
        with ExitStack() as files:
            partial = files.enter_context(open_journal(args.output / "drafts.partial.jsonl", args.resume))

            def save(draft):
                nonlocal llm_count
                print(json.dumps(draft), file=partial, flush=True)
                completed[draft["application_id"]] = draft
                llm_count += draft["drafted_by"] == "llm"
                count = len(completed)
                if count % 10 == 0 or count == len(apps):
                    label = "offline" if args.offline else "fallback"
                    print(f"drafted {count}/{len(apps)} (llm {llm_count}, {label} {count - llm_count})",
                          file=sys.stderr, flush=True)

            if args.offline:
                for app_id, app in apps.items():
                    if app_id not in reused:
                        save(draft_application(app, area_names.keys(), checks[app_id]))
            else:
                diagnostics = files.enter_context(open_journal(args.output / "draft_attempts.jsonl", args.resume))
                def finished(item):
                    record = item.diagnostics()
                    app_id = record["application_id"]
                    record["checkpoint_sha256"] = checkpoint_digest(apps[app_id], checks[app_id], area_names, item.draft)
                    with lock:
                        print(json.dumps(record), file=diagnostics, flush=True)
                        save(item.draft)
                        records.append(record)

                run_drafts(current, area_names, checks, settings, reused, finished)
        # Publish only a complete run. Partial records stay in completion order.
        temporary = args.output / "drafts.jsonl.tmp"
        with temporary.open("w", encoding="utf-8", newline="\n") as stream:
            for app_id in apps:
                print(json.dumps(completed[app_id]), file=stream)
        temporary.replace(args.output / "drafts.jsonl")
    except KeyboardInterrupt:
        print(f"interrupted: {len(completed)}/{len(apps)} saved", file=sys.stderr)
        raise SystemExit(130) from None
    if not args.offline:
        print_summary(records, len(apps))
    else:
        print(f"Total API calls: 0 for {len(apps)} applications")
    print(f"Lines read: {result.lines_read}")
    print(f"Valid: {result.valid_count}")
    print(f"Rejected: {len(result.rejected)}")
    print(f"Superseded: {len(result.superseded)}")
    print(f"Current: {len(result.current)}")
    if args.limit is not None:
        print(f"Selected: {len(current)}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        # Drafting reports its own saved count. This covers startup and ingestion.
        print("interrupted: no drafting work in progress", file=sys.stderr)
        raise SystemExit(130) from None
