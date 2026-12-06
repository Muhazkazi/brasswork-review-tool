# AI log

## Tools used

| Phase | Tool and use |
| --- | --- |
| Ingestion | I used Codex for the first scan of the applications and for advice on handling a duplicate submission ID. [My phase 1 notes](notes/ai_mistakes.md#L2) |
| Availability rules | Codex drafted the initial availability code and added the regression test I checked for incomplete time-zone names on Windows. [My phase 2 note](notes/ai_mistakes.md#L7) |
| Reviewer-note drafting | The saved output attributes 48 reviewer drafts to `openai/gpt-oss-20b`. **TODO for me** — confirm the provider or runtime. The evaluation saved in the same commit lists the model as `unconfigured` and records 90 offline fallbacks. [Drafts and evaluation in `55b8f6d`](https://github.com/Muhazkazi/brasswork-review-tool/commit/55b8f6d5a8caab31f3ce6422ede39158c9f207a0) |
| AI log | I used Codex to draft this log from my notes, repository history and regression tests. |

**TODO for me** — identify any coding assistants I used during scaffolding, offline drafting, model integration, evaluation, review-app development and final verification, and say what I used each one for. My phase notes identify Codex during ingestion and availability work.

## Where the AI was wrong or I changed its output

### 1. A duplicate submission would have replaced itself

Codex suggested recording `APP-41327` as its own replacement in `superseded.csv`. When I reviewed that suggestion, I realized it could remove the valid ID from the current list. I kept one copy current and put the losing line in `rejected.csv`. Commit `0523459` implements that choice and tests that the superseded report has no self-reference. In the saved report, line 32 is rejected as identical to line 70. [My note](notes/ai_mistakes.md#L3) · [Implementation and test](https://github.com/Muhazkazi/brasswork-review-tool/commit/05234590fcef6c2d3cb7ded0e82257b8d59bdb5b) · [Saved report](https://github.com/Muhazkazi/brasswork-review-tool/blob/4319338d74b14443ed067061ab975cb533429534/output/rejected.csv)

### 2. The first scan failed on a hidden character in an email

Codex's first scan failed on Windows. My note identifies a hidden character in an email address as the trigger. I changed the output to handle special characters and made sure the files used UTF-8. Commit `9672d97` records my account of the failure and correction. **TODO for me** — identify the exact scan-fix commit, or confirm that the change was made outside Git. [My note](notes/ai_mistakes.md#L4) · [Commit recording the incident](https://github.com/Muhazkazi/brasswork-review-tool/commit/9672d974db7782e9da70893f120b5b5339ce5756)

### 3. An incomplete time-zone name could interrupt the availability check

Codex's first availability implementation could stop processing on Windows for an incomplete name such as `Asia`. I checked the regression test Codex added. Commit `4d3056e` checks the name against the available time zones before opening its zone data. The test expects an `unclear` availability result for `Asia` and for the malformed `Asia\Kolkata`. **TODO for me** — confirm how the issue first surfaced. My note records checking the regression test after it was added. [My note](notes/ai_mistakes.md#L7) · [Implementation and test](https://github.com/Muhazkazi/brasswork-review-tool/commit/4d3056ef32dfbde17d0c5cc1cee412ea43dbae4a)

## What I checked myself

- I reviewed what a self-replacement would mean for the current list and chose to reject the duplicate line. [My phase 1 note](notes/ai_mistakes.md#L3)
- After the scan failed, I made sure the files used UTF-8. [My phase 1 note](notes/ai_mistakes.md#L4)
- I checked the regression test for incomplete time-zone names on Windows. [My phase 2 note](notes/ai_mistakes.md#L7)
