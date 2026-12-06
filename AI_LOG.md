# AI log

## Tools used

| Phase | Tool and use |
| --- | --- |
| Planning and debugging | I used Claude as a chat assistant to plan the work, write prompts and help me debug. |
| Code generation | I used Codex to generate code in all phases. |
| Ingestion | I used Codex for the first scan of the applications and for advice on handling a duplicate submission ID. [My phase 1 notes](notes/ai_mistakes.md#L2) |
| Availability rules | Codex drafted the initial availability code and added the regression test I checked for incomplete time-zone names on Windows. [My phase 2 note](notes/ai_mistakes.md#L7) |
| Reviewer-note drafting | Of the 205 drafts in `output/drafts.jsonl`, 57 are marked `llm` with model `openai/gpt-oss-20b` and 148 are marked `offline` with a fallback reason. The separate evaluation scored 90 drafts and recorded 22 offline fallbacks. **TODO for me** — confirm which provider served the model. [Saved drafts and evaluation](https://github.com/Muhazkazi/brasswork-review-tool/commit/e3a3f40d8d703a936664b77bfa447a0254076ebe) |
| AI log | I used Codex to draft this log from my notes, repository history and regression tests. |

## Where the AI was wrong or I changed its output

### 1. A duplicate submission would have replaced itself

Codex suggested recording `APP-41327` as its own replacement in `superseded.csv`. When I reviewed that suggestion, I realized it could remove the valid ID from the current list. I kept one copy current and put the losing line in `rejected.csv`. Commit `0523459` implements that choice and tests that the superseded report has no self-reference. In the saved report, line 32 is rejected as identical to line 70. [My note](notes/ai_mistakes.md#L3) · [Implementation and test](https://github.com/Muhazkazi/brasswork-review-tool/commit/05234590fcef6c2d3cb7ded0e82257b8d59bdb5b) · [Saved report](https://github.com/Muhazkazi/brasswork-review-tool/blob/4319338d74b14443ed067061ab975cb533429534/output/rejected.csv)

### 2. The first scan failed on a hidden character in an email

Codex's first scan failed on Windows. My note identifies a hidden character in an email address as the trigger. I changed the output to handle special characters and made sure the files used UTF-8. Commit `9672d97` records my account of the failure and correction. **TODO for me** — identify the exact scan-fix commit, or confirm that the change was made outside Git. [My note](notes/ai_mistakes.md#L4) · [Commit recording the incident](https://github.com/Muhazkazi/brasswork-review-tool/commit/9672d974db7782e9da70893f120b5b5339ce5756)

### 3. An incomplete time-zone name could interrupt the availability check

Codex's first availability implementation could stop processing on Windows for an incomplete name such as `Asia`. I checked the regression test Codex added. Commit `4d3056e` checks the name against the available time zones before opening its zone data. The test expects an `unclear` availability result for `Asia` and for the malformed `Asia\Kolkata`. **TODO for me** — confirm how the issue first surfaced. My note records checking the regression test after it was added. [My note](notes/ai_mistakes.md#L7) · [Implementation and test](https://github.com/Muhazkazi/brasswork-review-tool/commit/4d3056ef32dfbde17d0c5cc1cee412ea43dbae4a)

### 4. The model run looked frozen

I saw no output for minutes. I counted about 342 API calls for 205 applications in the provider dashboard. On that run I saw `drafts.jsonl` written only at the end. When I pressed Ctrl+C, I got a long traceback and lost the finished drafts. My note is the only evidence I have for this incident. **TODO for me** — record what I changed afterward, if anything. [My note, line 10](notes/ai_mistakes.md#L10)

### 5. The eval crashed when my input folder had no area catalog

I ran the eval on my own hold-out folder. It was missing `areas.json`, and I got a long Python traceback ending in `FileNotFoundError`. I had expected a clear message about the missing file. My note is the only evidence I have for this run. **TODO for me** — record what I changed afterward, if anything. [My note, line 13](notes/ai_mistakes.md#L13)

### 6. The first PowerShell verification command failed

During final verification, Codex told me it had tried to launch a PowerShell command directly from Python and the check had failed. Codex reran the check through PowerShell and it worked. My note is the only evidence I have for that change to the command. [My note, line 16](notes/ai_mistakes.md#L16)

## What I checked myself

- I reviewed what a self-replacement would mean for the current list and chose to reject the duplicate line. [My phase 1 note](notes/ai_mistakes.md#L3)
- After the scan failed, I made sure the files used UTF-8. [My phase 1 note](notes/ai_mistakes.md#L4)
- I checked the regression test for incomplete time-zone names on Windows. [My phase 2 note](notes/ai_mistakes.md#L7)
- I counted the API calls in the provider dashboard when the model run looked frozen. [My phase 4 note](notes/ai_mistakes.md#L10)
- I ran the eval on my own hold-out folder and saw the missing-file error. [My phase 5 note](notes/ai_mistakes.md#L13)
