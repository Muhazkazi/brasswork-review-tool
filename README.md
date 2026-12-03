# Brasswork review tool

This Python 3.11+ project will check makerspace applications against the rules in `data/areas.json`, draft reviewer notes, and evaluate draft quality. Staff will use a local web app to review applications and record their own decisions.

## Run ingestion and rule checks

From the repository root, in a Python 3.11+ virtual environment, run

```shell
python -m pip install -r requirements.txt
python -m pip install -e .
python -m brasswork --input data --output output --offline
```

The CLI reads `applications.jsonl` and `areas.json` and creates or replaces `rejected.csv`, `superseded.csv`, and `rule_checks.csv` in the output directory. Both modes run locally. Run the tests with `python -m pytest`.

For each area requested on a current submission, the rule report records whether the area is open. Open areas also receive age, induction, and availability checks using the catalog's `as_of` date. An induction expires on its 12-month anniversary. Availability requires at least 60 minutes in one opening slot. Staff make the application decision.

The line count includes blank lines, which ingestion skips. The valid count is taken before checking ID uniqueness. Rejections include both invalid input lines and losing copies of a duplicate ID. Each superseded row links an earlier, distinct application ID to the person's current submission.
