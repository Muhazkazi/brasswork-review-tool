# Brasswork review tool

Brasswork staff use this local app to review makerspace applications. The pipeline keeps the latest submission for each matched person, checks each requested area against the catalog, and drafts reviewer notes. A model only drafts: every rule check is deterministic code, and every application starts undecided until a staff member records a decision.

Further reading: [DESIGN.md](DESIGN.md) explains how it works, what is sent to the model and what is left to a person. [AI_LOG.md](AI_LOG.md) records how AI tools were used. [CHANGELOG.md](CHANGELOG.md) lists the releases (`v0.1` is the offline pipeline, `v1.0` is the final version).

## Model used

Groq served `openai/gpt-oss-20b` through its OpenAI-compatible API at `https://api.groq.com/openai/v1`. The submitted run produced **205 drafts**. Of these, **203** have `drafted_by: llm` and **2** have `drafted_by: offline`. Git dates the saved output to **7 December 2026**. The draft records contain no separate execution timestamp. The model sees only the free-text answers and the requested area names, never names, contact details, dates of birth or the real application ID. See [DESIGN.md](DESIGN.md). [Saved drafts](output/drafts.jsonl) · [Output commit](https://github.com/Muhazkazi/brasswork-review-tool/commit/883a81791270ad3eb695a16b52dd617a40e45fc5)

| Fallback recorded in `review_reasons` | Drafts | Application |
| --- | ---: | --- |
| HTTP 413 | 1 | `APP-48812` |
| Schema validation failed because the draft's fields did not exactly match the required set | 1 | `APP-36771` |

Each fallback is a complete offline draft marked `drafted_by: offline`, with its cause recorded and the application flagged for human review.

The committed evaluation ran on **6 December 2026 at 19:37:37 UTC+05:30**, before the final fixes merged on 7 December. It recorded **22 offline fallbacks in 90 drafts** across three passes over 30 labelled cases, so its model scores are pooled with fallback results and are lower than a rerun on the final code would likely give. The submitted application run recorded **2 fallbacks in 205** on the full application input. To regenerate the report with the final code, run the evaluation command in [Run the evaluation](#run-the-evaluation). [Evaluation report](output/eval.md) · [Reliability fixes](https://github.com/Muhazkazi/brasswork-review-tool/commit/71aa09c)

## Prerequisites and setup

Install Git and Python 3.11 or newer with `pip` and `venv`. Use an internet connection for cloning and installing dependencies. To generate model drafts, configure an OpenAI-compatible chat completions endpoint and its credentials. Offline drafting and offline evaluation run locally after installation.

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

**With a model.** Set the following environment variables in the shell, or copy the settings template and set the provider URL, model ID and key in the local file. The local file `.env` is ignored by Git, so a key is never committed.

```powershell
Copy-Item .env.example .env
```

| Variable | Value |
| --- | --- |
| `LLM_BASE_URL` | The provider's API base URL, including any version prefix, `https://api.groq.com/openai/v1` for Groq. The client appends `/chat/completions`. |
| `LLM_MODEL` | Exact model ID served by that endpoint. For the submitted run, this was `openai/gpt-oss-20b`. |
| `LLM_API_KEY` | Provider key. Leave empty for a local endpoint that accepts keyless requests. |
| `LLM_MAX_TOKENS` | Completion budget, default 4000 for Groq GPT-OSS. |
| `LLM_REASONING_EFFORT` | Optional. Groq GPT-OSS accepts low, medium or high. |
| `LLM_CONCURRENCY` | Maximum simultaneous pipeline requests, default 2. |
| `LLM_TIMEOUT` | HTTP timeout in seconds, default 60. |
| `LLM_TEMPERATURE` | Sampling temperature, default 0.2 for Groq GPT-OSS. |

For Groq GPT-OSS the client sends `max_completion_tokens` and `temperature`. Other endpoints receive those parameters only with explicit settings. All endpoints receive `reasoning_effort` only when configured. [Groq Chat API reference](https://console.groq.com/docs/api-reference)

Shell values take precedence over `.env` in the working directory. Keep keys in the environment or the ignored local file.

```powershell
.\.venv\Scripts\python -m brasswork --input data --output output-model
```

The files in `output/` were produced by this same command with `--output output`, using the Groq settings above.

The pipeline writes five review reports plus a draft checkpoint. Model runs also write attempt diagnostics.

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

To review the checked-in example, start the server from the repository root. To review a fresh model run, use its output directory as the argument.

```powershell
.\.venv\Scripts\python -m brasswork.app --output output
```

For the offline run, use its folder instead.

```powershell
.\.venv\Scripts\python -m brasswork.app --output output-offline
```

Open [the local review queue](http://127.0.0.1:5000/). Search by name or application ID, or combine area, tag, review flag, rule result and decision filters. Open a submission to read the original answers, checks, draft and quoted evidence. The draft is always labelled as an AI-generated draft, not a decision. Restart the server after refreshing its input. Stop it with Ctrl+C.

Only a staff member can record a decision. Choose **Book an induction**, **Ask for more information** or **Decline**, enter your name, and save. A decline requires a reason. Nothing is pre-selected from the draft or the rule checks. Saving appends a UTC-stamped entry to `decisions.db` in the selected output folder, kept separate from the drafts. Staff can revise an earlier decision, and rerunning the pipeline preserves its history.

**Export decisions.csv** downloads the latest decision per reviewed application. **Export full history** includes earlier entries. Both include decisions for IDs that have since left the queue.

[A walkthrough script for staff](docs/review-app-recording.md) follows three applications through the review queue.

## Run tests

```powershell
.\.venv\Scripts\python -m pytest
```

The tests use mocked HTTP and make no real API calls.

## Run the evaluation

Evaluate the deterministic drafter without credentials.

```powershell
.\.venv\Scripts\python -m brasswork.eval --input data --output output-offline --offline
```

With the model configured, compare both drafters on the same labelled cases over three passes.

```powershell
.\.venv\Scripts\python -m brasswork.eval --input data --output output-eval --both --runs 3
```

Read `eval.md` in the selected output folder for tag and review-flag scores, disagreements by case, stability across runs, latency and fallback counts. Every number in the report is computed by the script. Each run replaces that report. The evaluation logs malformed samples separately in `eval/rejected.csv`.

## Repository layout

| Path | Contents |
| --- | --- |
| `data/` | Supplied applications, area rules, labelled sample and data dictionary. |
| `src/brasswork/` | CLI, ingestion, rule checks, evaluation, Flask app and decision storage. |
| `src/brasswork/drafting/` | Offline drafter, model client and draft validation. |
| `src/brasswork/templates/`, `src/brasswork/static/` | Review pages and their styles and scripts. |
| `tests/` | Pytest coverage for the pipeline, drafters, evaluation and staff workflows. |
| `output/` | Submitted application drafts, rule and ingestion reports, and the labelled-sample evaluation. |
| `docs/` | Problem statement and staff walkthrough. |
| `DESIGN.md`, `AI_LOG.md`, `CHANGELOG.md` | Design choices and limits, AI usage log, and release history. |