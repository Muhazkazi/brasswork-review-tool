# Brasswork review tool

This Python 3.11+ project will check makerspace applications against the rules in `data/areas.json`, draft reviewer notes, and evaluate draft quality. Staff will use a local web app to review applications and record their own decisions.

## Run ingestion

From the repository root, in a Python 3.11+ virtual environment, run

```shell
python -m pip install -r requirements.txt
python -m pip install -e .
python -m brasswork --input data --output output --offline
```

The CLI reads `applications.jsonl` and creates or replaces `rejected.csv` and `superseded.csv` in the output directory. Both modes currently run ingestion locally. Run the tests with `python -m pytest`.

The line count includes blank lines, which ingestion skips. The valid count is taken before checking ID uniqueness. Rejections include both invalid input lines and losing copies of a duplicate ID. Each superseded row links an earlier, distinct application ID to the person's current submission.
