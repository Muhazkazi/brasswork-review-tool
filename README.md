# Brasswork review tool

Brasswork staff use this local app to review makerspace applications. The pipeline keeps the latest submission for each matched person, checks each requested area against the catalog and drafts notes. Every application starts undecided.

## Prerequisites and setup

Install Git and Python 3.11 or newer with `pip` and `venv`. Use an internet connection for cloning and installing dependencies. Model mode also needs an OpenAI-compatible chat completions endpoint. Offline drafting and offline evaluation run locally after installation.

From the root of a fresh clone, run these commands in Windows PowerShell. The examples use the virtual environment's interpreter directly. On macOS or Linux, its path is `.venv/bin/python`.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pip install -e .
```

## Run the pipeline

**Offline.** This command needs no key or model server and makes zero network calls.

```powershell
.\.venv\Scripts\python -m brasswork --input data --output output-offline --offline
```

**With a model.** Set the following environment variables in the shell, or create a local settings file in a fresh clone and fill in its values.

```powershell
Copy-Item .env.example .env
```

| Variable | Value |
| --- | --- |
| `LLM_BASE_URL` | The provider's API base URL, including any version prefix, e.g. `http://127.0.0.1:11434/v1` for local Ollama. The client appends `/chat/completions`. |
| `LLM_MODEL` | Exact model ID served by that endpoint. For a local runtime, load the model there first. |
| `LLM_API_KEY` | Provider key. Leave empty for a local endpoint that accepts keyless requests. |
| `LLM_MAX_TOKENS` | Completion budget, default 4000 for Groq GPT-OSS. |
| `LLM_REASONING_EFFORT` | Optional. Groq GPT-OSS accepts low, medium or high. |
| `LLM_CONCURRENCY` | Maximum simultaneous pipeline requests, default 2. |
| `LLM_TIMEOUT` | HTTP timeout in seconds, default 60. |
| `LLM_TEMPERATURE` | Sampling temperature, default 0.2 for Groq GPT-OSS. |

For Groq GPT-OSS the client sends `max_completion_tokens` and `temperature`. Other endpoints receive those parameters only with explicit settings. All endpoints receive `reasoning_effort` only when configured. [Groq Chat API reference](https://console.groq.com/docs/api-reference)

Shell values take precedence over `.env` in the working directory. Keep keys in the environment or the ignored local file.

```powershell
.\.venv\Scripts\python -m brasswork --input data --output output
```

Each run replaces five reports in its selected output folder.

| File | What to look for |
| --- | --- |
| `rejected.csv` | Physical line number, available application ID and reason for each unusable line or losing duplicate ID. Blank lines count towards line numbers and are skipped. |
| `superseded.csv` | Earlier submission IDs and their current replacements. |
| `applications_current.jsonl` | The full current submissions used by the review app. |
| `rule_checks.csv` | Per-area results and explanations using the catalog's `as_of` date. |
| `drafts.jsonl` | One draft per current submission. Check `drafted_by` and `model` to confirm which drafts used the endpoint. A provider or validation failure can produce a marked offline fallback. |
| `drafts.partial.jsonl` | Checkpoint flushed after each completed draft, in completion order. |
| `draft_attempts.jsonl` | Model-run diagnostics keyed by application ID, including each attempt's HTTP status when available, failure cause and reported token counts. |

For a small model run, use a dedicated output directory:

```powershell
.\.venv\Scripts\python -m brasswork --input data --output output-trial --limit 5
.\.venv\Scripts\python -m brasswork --input data --output output-trial --resume
```

The second command extends the trial to the full input. Resume reuses valid model drafts and retries offline fallbacks or missing records. Keep the diagnostics and checkpoint together so changed inputs can be detected. A fresh run replaces both model-run journals. Ctrl+C stops new work and lets in-flight requests finish within their configured HTTP timeouts. A completed run publishes `drafts.jsonl` in submission order.

The summary counts calls and reported tokens for this invocation, including failed attempts. A length finish reason confirms provider truncation for that attempt. Malformed JSON without that finish reason is recorded as invalid JSON. After a daily quota error, remaining work uses the offline drafter and is eligible for a later resume.

## Start the app and record a decision

For the model run or the checked-in example, start the server from the repository root.

```powershell
.\.venv\Scripts\python -m brasswork.app --output output
```

For the offline run, use its folder instead.

```powershell
.\.venv\Scripts\python -m brasswork.app --output output-offline
```

Open [the local review queue](http://127.0.0.1:5000/). Search by name or application ID, or combine area, tag, review flag, rule result and decision filters. Open a submission to read the original answers, checks, draft and quoted evidence. Restart the server after refreshing its input. Stop it with Ctrl+C.

Only a staff member can record a decision. Choose **Book an induction**, **Ask for more information** or **Decline**, enter your name, and save. A decline requires a reason. Saving appends a UTC-stamped entry to `decisions.db` in the selected output folder. Staff can revise an earlier decision, and rerunning the pipeline preserves its history.

**Export decisions.csv** downloads the latest decision per reviewed application. **Export full history** includes earlier entries. Both include decisions for IDs that have since left the queue.

Screen recording (up to 3 minutes) — **[TO FILL IN: recording link]**. A [walkthrough script](docs/review-app-recording.md) is available for recording.

## Run tests

```powershell
.\.venv\Scripts\python -m pytest
```

## Run the evaluation

Evaluate the deterministic drafter without credentials.

```powershell
.\.venv\Scripts\python -m brasswork.eval --input data --output output-offline --offline
```

With the model configured, compare both drafters on the same labelled cases over three passes.

```powershell
.\.venv\Scripts\python -m brasswork.eval --input data --output output --both --runs 3
```

Read `eval.md` in the selected output folder for tag and review-flag scores, disagreements by case, stability across runs, latency and fallback counts. Each run replaces that report. The evaluation logs malformed samples separately in `eval/rejected.csv`.

## Model used

- Provider/runtime and exact model ID for the submitted output — **[TO FILL IN]**
- Run date and number of model drafts / offline fallbacks — **[TO FILL IN from the completed run]**

## Local model (bonus)

- Exact model ID, parameter count and quantisation — **[TO FILL IN]**
- Runtime and version — **[TO FILL IN]**
- CPU or GPU, RAM and GPU memory if applicable — **[TO FILL IN]**
- Measured seconds per draft — **[TO FILL IN from the local evaluation]**
- Local vs hosted results on `labelled_sample.jsonl` — **[TO FILL IN with both model IDs and scores from their evaluation reports]**

## Repository layout

| Path | Contents |
| --- | --- |
| `data/` | Supplied applications, area rules, labelled sample and data dictionary. |
| `src/brasswork/` | CLI, ingestion, rule checks, evaluation, Flask app and decision storage. |
| `src/brasswork/drafting/` | Offline drafter, model client and draft validation. |
| `src/brasswork/templates/`, `src/brasswork/static/` | Review pages and their styles and scripts. |
| `tests/` | Pytest coverage for the pipeline, drafters, evaluation and staff workflows. |
| `output/` | Checked-in sample reports and the destination for the model-run commands above. |
| `docs/` | Problem statement and recording script. |
| `DESIGN.md`, `CHANGELOG.md` | Design choices and limits, and release history. |
