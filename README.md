# Brasswork review tool

This Python 3.11+ project checks makerspace applications against the rules in `data/areas.json`, drafts reviewer notes, and evaluates draft quality. Staff use a local web app to review applications and record their own decisions.

## Run the offline pipeline

From the repository root, in a Python 3.11+ virtual environment, run

```shell
python -m pip install -r requirements.txt
python -m pip install -e .
python -m brasswork --input data --output output --offline
```

The CLI reads `applications.jsonl` and `areas.json` and creates or replaces five files in the output directory. The CSV reports are `rejected.csv`, `superseded.csv`, and `rule_checks.csv`. Each line of `applications_current.jsonl` preserves a current application as submitted. Each line of `drafts.jsonl` contains reviewer notes for one current application. With `--offline` the CLI skips the model client entirely and needs no network or credentials. Run the tests with `python -m pytest`.

The drafter uses keywords in the experience and project idea to suggest workshop areas and quotes its evidence from the application. It flags content that may need clarification (including in availability notes) with a `content:` reason. Each failed or unclear area check gets a separate `rules:` reason. Language and intent detection use heuristics, so staff should consult the original wording.

For each area requested on a current submission, the rule report records whether the area is open. Open areas also receive age, induction, and availability checks using the catalog's `as_of` date. An induction expires on its 12-month anniversary. Availability requires at least 60 minutes in one opening slot. Staff make the application decision.

The line count includes blank lines, which ingestion skips. The valid count is taken before checking ID uniqueness. Rejections include both invalid input lines and losing copies of a duplicate ID. Each superseded row links an earlier, distinct application ID to the person's current submission.

## Review applications

After installing the project, start the app from the repository root.

```shell
python -m brasswork.app --output output
```

Open [the local review queue](http://127.0.0.1:5000/). The supplied output folder includes a completed pipeline run. For another folder, run the pipeline there first. Restart the app after a new run to load its completed reports.

Combine filters or search for an applicant's name or ID. Open a submission to compare the original answers, rule checks and draft. To record a decision, choose an option and enter your name. A decline requires a reason. Saving again appends a new entry to the history in `decisions.db` in the selected output folder.

**Export decisions.csv** downloads the latest staff entry for each application with a recorded decision. **Export full history** includes every entry in recording order, including earlier decisions. Both retain decisions for IDs that have since left the queue. Timestamps include their UTC offset. Spreadsheet-formula-like values receive a leading apostrophe in the CSV download. SQLite retains the entered text.

For a walkthrough using an isolated demo folder, follow the [three-minute recording script](docs/review-app-recording.md).

## Run with a local model

Start Ollama on your computer. After installing the Python project as above, run these commands from the repository root in PowerShell. The first command downloads the model.

```powershell
ollama pull qwen2.5:3b
$env:LLM_BASE_URL = "http://localhost:11434/v1"
$env:LLM_MODEL = "qwen2.5:3b"
$env:LLM_API_KEY = ""
python -m brasswork --input data --output output-llm
```

Model requests go to `LLM_BASE_URL` with `/chat/completions` appended. An empty key works for local Ollama. A hosted OpenAI-compatible provider may require its own model ID and key. You can also copy `.env.example` to `.env` in the working directory and fill in the three values. Shell variables take precedence. [Ollama compatibility docs](https://docs.ollama.com/api/openai-compatibility) · [Model details](https://ollama.com/library/qwen2.5:3b)

Each request contains a neutral case index, the experience, project idea and availability notes, and the IDs and names of requested areas found in the catalog. The client redacts known personal identifiers repeated in the text. Free text can still contain identifying context. Rule findings and the real application ID are added locally. Up to four requests run concurrently, and drafts are written in input order.

In `output-llm/drafts.jsonl`, a successful model draft has `drafted_by` set to `llm` and records the model name. Missing configuration or a failed request produces a marked offline draft. Transient failures and invalid replies get one retry. To count the outcomes in PowerShell, run:

```powershell
Get-Content output-llm/drafts.jsonl | ForEach-Object { $_ | ConvertFrom-Json } | Group-Object drafted_by
```

## Evaluate the drafters

Run the labelled sample through the same per-application drafting functions as the pipeline.

```shell
python -m brasswork.eval --input data --output output --offline
python -m brasswork.eval --input data --output output --both --runs 3
```

Omit the mode flag for LLM only. `--both` runs both modes on the same samples and shows their scores side by side. The default is three passes per mode. Only experience and project idea supply drafting evidence. Expected labels stay local, and each sample has empty requested areas and rule checks.

Open `output/eval.md` for pooled quality scores, case-level disagreements and Jaccard scores, stability across runs, and sequential per-draft latency. The report counts LLM fallbacks and scores their content flags separately from the operational failure reason. Malformed sample lines are logged in `output/eval/rejected.csv`.
