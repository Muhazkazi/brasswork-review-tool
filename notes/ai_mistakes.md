# AI mistakes log
Phase 1
- Codex suggested that adding APP-41327 as a duplicate of itself in superseded.csv. I noticed that this is wrong, because the application could be treated as superseded and removed from the current list. So, I moved it to rejected.csv instead and did not add it to superseded.csv.
-Codex's first scan failed because of some windows encoding issue caused by a hidden charecter in an email address. I fixed this by changing the output to handle special charecters and making sure the files use UTF-8 encoding.

Phase 2
-Codex's first availability code had a problem with incomplete timezone names like "Asia" on Windows. This could stop the process from running. I checked the regression test added by Codex. Now, invalid or incomplete timezone names are marked as "unclear" instead of causing an error.