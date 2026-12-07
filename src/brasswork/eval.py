"""Evaluate the pipeline drafters on labelled workshop interests and review flags."""

import argparse
import json
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import datetime
from html import escape
from pathlib import Path
from statistics import fmean
from textwrap import shorten
from time import perf_counter

from .drafting.offline import draft_application
from .drafting.schema import ALLOWED_TAGS
from .eval_metrics import Confusion, Labels, confusion, jaccard, latency, stability, tag_scores
from .ingest import Rejection, normalize_area_id, write_rejections


@dataclass
class Sample:
    sample_id: str
    experience: str
    project_idea: str
    expected: Labels

    def application(self) -> dict:
        return {"application_id": self.sample_id, "experience": self.experience,
                "project_idea": self.project_idea, "requested_areas": []}


def read_samples(path: Path) -> tuple[list[Sample], list[Rejection]]:
    samples, rejected, seen = [], [], set()
    with path.open("rb") as stream:
        for number, line in enumerate(stream, start=1):
            if number == 1:
                line = line.removeprefix(b"\xef\xbb\xbf")
            if not line.strip():
                continue
            sample_id = ""
            try:
                row = json.loads(line.decode("utf-8"))
                if not isinstance(row, dict):
                    raise ValueError("Expected a sample object")
                sample_id = row.get("sample_id")
                if not isinstance(sample_id, str):
                    sample_id = ""
                sample_id = sample_id.strip()
                if not sample_id or sample_id in seen:
                    raise ValueError("Missing, blank or duplicate sample_id")
                for key in ("sample_id", "experience", "project_idea"):
                    if not isinstance(row.get(key), str):
                        raise ValueError(f"Missing or invalid {key}")
                    row[key].encode("utf-8")  # Reject unpaired surrogates from JSON escapes.
                tags = row.get("expected_tags")
                if not isinstance(tags, list) or not all(isinstance(t, str) and t in ALLOWED_TAGS for t in tags):
                    raise ValueError("Expected a list of allowed tags in expected_tags")
                if not isinstance(row.get("expected_needs_review"), bool):
                    raise ValueError("Missing or invalid expected_needs_review")
                expected = Labels(frozenset(tags), row["expected_needs_review"])
                samples.append(Sample(sample_id, row["experience"], row["project_idea"], expected))
                seen.add(sample_id)
            except (ValueError, RecursionError) as exc:
                rejected.append(Rejection(number, sample_id, str(exc)))
    return samples, rejected


@dataclass
class Result:
    mode: str
    model: str
    runs: list[list[Labels]]
    seconds: list[float]
    fallbacks: int
    returned_review: Confusion
    wall: float


def evaluate(mode: str, samples: list[Sample], area_names: dict[str, str], runs: int) -> Result:
    started = perf_counter()
    model = "none (deterministic)"
    predictions, seconds, returned_flags = [], [], []
    fallbacks = 0
    with ExitStack() as resources:
        if mode == "llm":
            import httpx
            from .drafting.llm import RateLimiter, Settings, draft_one

            settings = Settings.load()
            limiter = RateLimiter()
            model = settings.model or "unconfigured"
            client = resources.enter_context(httpx.Client(timeout=settings.timeout, trust_env=False))

        for _ in range(runs):
            predictions.append([])
            for index, sample in enumerate(samples, start=1):
                application = sample.application()
                start = perf_counter()
                if mode == "offline":
                    draft = draft_application(application, area_names.keys(), ())
                else:
                    draft = draft_one(application, index, area_names, (), settings, client, limiter=limiter)
                seconds.append(perf_counter() - start)
                review = draft["needs_review"]
                returned_flags.append(review)
                if mode == "llm" and draft["drafted_by"] == "offline":
                    fallbacks += 1
                    # A provider failure is operational. The reference flag is content-only.
                    review = any(reason.startswith("content:") for reason in draft["review_reasons"])
                predictions[-1].append(Labels(frozenset(draft["tags"]), review))
    wall = perf_counter() - started
    returned_review = confusion((s.expected.needs_review for _ in range(runs) for s in samples), returned_flags)
    return Result(mode, model, predictions, seconds, fallbacks, returned_review, wall)


def cell(value: object) -> str:
    return escape(" ".join(str(value).split()), quote=False).replace("|", "&#124;")


def table(headers, rows) -> str:
    def line(values):
        return "| " + " | ".join(cell(v) for v in values) + " |"
    return "\n".join([line(headers), line(["---"] * len(headers)), *(line(row) for row in rows)])


def percent(value: float | None) -> str:
    return "—" if value is None else f"{value:.2%}"


def seconds_text(value: float | None) -> str:
    return "—" if value is None else f"{value:.6f}"


def tags_text(labels: Labels) -> str:
    return ", ".join(sorted(labels.tags)) or "∅"


def flag(value: bool) -> str:
    return str(value).lower()


def wrong_cases(samples: list[Sample], results: list[Result]) -> str:
    rows = []
    for index, sample in enumerate(samples):
        variants = []
        for result in results:
            by_prediction = {}
            for run, predictions in enumerate(result.runs, start=1):
                by_prediction.setdefault(predictions[index], []).append(run)
            variants.append(by_prediction)
        if all(set(group) == {sample.expected} for group in variants):
            continue
        row = [sample.sample_id, shorten(sample.experience, width=100, placeholder="…") or "∅",
               tags_text(sample.expected), flag(sample.expected.needs_review)]
        for group in variants:
            entries = []
            for labels, run_ids in group.items():
                suffix = f" (runs {', '.join(map(str, run_ids))})" if len(group) > 1 else ""
                entries.append(f"{tags_text(labels)} / {flag(labels.needs_review)}{suffix}")
            row.append(" · ".join(entries))
        rows.append(row)
    if not rows:
        return "No observed disagreements." if samples else "No valid samples to compare."
    return table(["Sample ID", "Experience excerpt", "Expected tags", "Expected review",
                  *(f"{r.mode} predicted tags / review" for r in results)], rows)


def report(samples: list[Sample], results: list[Result], run_date: str, as_of: str, rejected: int) -> str:
    modes = [r.mode for r in results]

    def compare(items):
        return table(["Metric", *modes], ([name, *values] for name, values in items))

    header = compare([
        ("Date run", [run_date] * len(results)), ("Catalog as_of", [as_of] * len(results)),
        ("Model", [r.model for r in results]), ("Runs", [len(r.runs) for r in results]),
        ("Sample size", [len(samples)] * len(results)), ("Rejected input lines", [rejected] * len(results)),
        ("Drafts scored", [len(r.seconds) for r in results]), ("Offline fallbacks", [r.fallbacks for r in results]),
    ])
    vocabulary = sorted(ALLOWED_TAGS)
    tag_results, reviews = [], []
    for result in results:
        expected = [s.expected for s in samples] * len(result.runs)
        predicted = [p for run in result.runs for p in run]
        tag_results.append(tag_scores([p.tags for p in expected], [p.tags for p in predicted], vocabulary))
        reviews.append(confusion((p.needs_review for p in expected), (p.needs_review for p in predicted)))

    tag_headers = [f"{mode} {metric}" for mode in modes for metric in ("precision", "recall", "F1")]
    tag_rows = []
    for tag in vocabulary:
        row = [tag, sum(tag in s.expected.tags for s in samples)]
        for scores in tag_results:
            counts = scores.per_tag[tag]
            row.extend(map(percent, (counts.precision, counts.recall, counts.f1)))
        tag_rows.append(row)
    tag_summary = compare([
        ("Micro F1", [percent(s.micro_f1) for s in tag_results]),
        ("Macro F1", [percent(s.macro_f1) for s in tag_results]),
        ("Exact-match rate", [percent(s.exact_match) for s in tag_results]),
    ])
    def review_tables(counts: list[Confusion]) -> list[str]:
        matrix = table(["Expected review", *(f"{m} predicted {v}" for m in modes for v in ("false", "true"))], [
            ["false", *(n for c in counts for n in (c.tn, c.fp))],
            ["true", *(n for c in counts for n in (c.fn, c.tp))],
        ])
        return [matrix, compare([
            ("Miss rate (FN / expected positives)", [percent(c.miss_rate) for c in counts]),
            ("Precision", [percent(c.precision) for c in counts]),
            ("Recall", [percent(c.recall) for c in counts]), ("F1", [percent(c.f1) for c in counts]),
        ])]

    review_sections = review_tables(reviews)
    if any(r.fallbacks for r in results):
        review_sections.extend(["### Returned flags including operational fallbacks",
                                *review_tables([r.returned_review for r in results])])
    stable = [stability(r.runs) for r in results]
    stability_summary = compare([
        ("Identical tags across all runs", [percent(s.identical_tags) for s in stable]),
        ("Identical needs_review across all runs", [percent(s.identical_review) for s in stable]),
        ("Mean pairwise tag Jaccard", [percent(s.pairwise_jaccard) for s in stable]),
    ])
    times = [latency(r.seconds) for r in results]
    timing = compare([(name, [seconds_text(t[name]) for t in times]) for name in times[0]]
                     + [("Total drafting wall time", [seconds_text(r.wall) for r in results])])

    case_rows = ([s.sample_id, *(percent(fmean(jaccard(s.expected.tags, run[i].tags) for run in r.runs))
                                 for r in results)] for i, s in enumerate(samples))
    sections = [
        "# Draft evaluation", header,
        "Quality scores and confusion counts pool all case–run predictions. The review target covers content only.",
        "## Tags", table(["Tag", "Expected cases", *tag_headers], tag_rows), tag_summary,
        "Macro F1 averages tags present in the labels or predictions. A dash denotes an undefined metric.",
        "## Needs review", *review_sections,
        "## Cases that go wrong", wrong_cases(samples, results),
        "## Stability", stability_summary,
        "## Latency in seconds", timing,
        "Drafts run sequentially. Per-draft latency includes retries and fallback. Mode wall time includes setup.",
        "## Per-case tag Jaccard", "Each value is the mean agreement with the expected tags across runs. "
        "Two empty tag sets count as complete agreement.", table(["Sample ID", *modes], case_rows),
    ]
    return "\n\n".join(sections) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Directory with labelled_sample.jsonl and areas.json")
    parser.add_argument("--output", required=True, type=Path, help="Directory for eval.md")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="Use the local deterministic drafter only")
    mode.add_argument("--both", action="store_true", help="Compare offline and LLM side by side")
    parser.add_argument("--runs", type=int, default=3, help="Positive number of passes per mode")
    args = parser.parse_args(argv)
    if args.runs < 1:
        parser.error("--runs must be positive")

    start = perf_counter()
    run_date = datetime.now().astimezone().isoformat(timespec="seconds")
    catalog = json.loads((args.input / "areas.json").read_text(encoding="utf-8-sig"))
    area_names = {normalize_area_id(area["area_id"]): area["name"] for area in catalog["areas"]}
    samples, rejected = read_samples(args.input / "labelled_sample.jsonl")
    # Keep the labelled-sample rejection log separate from pipeline ingestion.
    log_dir = args.output / "eval"
    log_dir.mkdir(parents=True, exist_ok=True)
    write_rejections(log_dir / "rejected.csv", rejected)
    modes = ["offline", "llm"] if args.both else ["offline" if args.offline else "llm"]
    results = [evaluate(m, samples, area_names, args.runs) for m in modes]
    body = report(samples, results, run_date, catalog["as_of"], len(rejected))
    path = args.output / "eval.md"
    body += f"\nTotal evaluation wall time through report generation was {perf_counter() - start:.6f} seconds.\n"
    path.write_text(body, encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
