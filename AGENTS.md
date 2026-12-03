# Repository rules

- Use `as_of` from `data/areas.json` as today's date for all judgments. The supplied value is `2026-12-01`. Read it at runtime and never hardcode it in logic.
- Never edit files in `data/`. Use only the files in `data/` as datasets. Never commit secrets.
- Perform rule checks with deterministic code only. The model may draft reviewer notes. Only a human may make a decision about an applicant.
- A bad input line must never stop the pipeline. Log its line number, application ID when available, and reason in `rejected.csv`, then continue.
- With `--offline`, make zero network calls, require no API key, and still write every output file.
- Develop each feature on a feature branch. Make small, frequent commits with clear messages and merge features through pull requests. Update `CHANGELOG.md` under `Unreleased` for every feature.
- Write pytest tests for logic.
- If the user corrects you or you notice you made a mistake, remind the user to log it in `notes/ai_mistakes.md`. Never write entries in that file yourself.
