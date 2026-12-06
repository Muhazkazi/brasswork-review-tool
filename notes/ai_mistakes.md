# AI mistakes log
Phase 1
- Codex suggested that adding APP-41327 as a duplicate of itself in superseded.csv. I noticed that this is wrong, because the application could be treated as superseded and removed from the current list. So, I moved it to rejected.csv instead and did not add it to superseded.csv.
- Codex's first scan failed because of some windows encoding issue caused by a hidden charecter in an email address. I fixed this by changing the output to handle special charecters and making sure the files use UTF-8 encoding.

Phase 2
- Codex's first availability code had a problem with incomplete timezone names like "Asia" on Windows. This could stop the process from running. I checked the regression test added by Codex. Now, invalid or incomplete timezone names are marked as "unclear" instead of causing an error.

Phase 4
- Codex's LLM run printed nothing for minutes, made about 342 API calls for 205 applications, and only wrote drafts jsonl at the very end. Pressing Ctrl+C gave a long traceback and lost all finished drafts. It looked frozen, and I counted the calls in the provider dashboard.

Phase 5
- The eval script crashed with a long Python traceback (FileNotFoundError) when areas.json was missing from the input folder, instead of a clear message. I ran it on my own hold-out folder

Phase 7
- Codex's final verification first tried to launch a PowerShell command directly from Python, and it failed. Codex reported it itself. It reran the check through PowerShell and it worked