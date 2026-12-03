# Brasswork review tool

This Python 3.11+ project will check makerspace applications against the rules in `data/areas.json`, draft reviewer notes, and evaluate draft quality. Staff will use a local web app to review applications and record their own decisions.

## Run the offline pipeline

From the repository root, in a Python 3.11+ virtual environment, run

```shell
python -m pip install -r requirements.txt
python -m pip install -e .
python -m brasswork --input data --output output --offline
```

The CLI reads `applications.jsonl` and `areas.json` and creates or replaces four files in the output directory. The CSV reports are `rejected.csv`, `superseded.csv`, and `rule_checks.csv`. Each line of `drafts.jsonl` contains reviewer notes for one current application. Both modes currently use the offline drafter and need no API key. Run the tests with `python -m pytest`.

The drafter uses keywords in the experience and project idea to suggest workshop areas and quotes its evidence from the application. It flags content that may need clarification (including in availability notes) with a `content:` reason. Each failed or unclear area check gets a separate `rules:` reason. Language and intent detection use heuristics, so staff should consult the original wording.

For each area requested on a current submission, the rule report records whether the area is open. Open areas also receive age, induction, and availability checks using the catalog's `as_of` date. An induction expires on its 12-month anniversary. Availability requires at least 60 minutes in one opening slot. Staff make the application decision.

The line count includes blank lines, which ingestion skips. The valid count is taken before checking ID uniqueness. Rejections include both invalid input lines and losing copies of a duplicate ID. Each superseded row links an earlier, distinct application ID to the person's current submission.
