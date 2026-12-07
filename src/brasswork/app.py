"""Local staff review app. Start after a completed pipeline run."""

import argparse
import csv
import io
import json
import secrets
from collections import defaultdict
from contextlib import closing
from pathlib import Path

from flask import Flask, Response, abort, g, redirect, render_template, request, session, url_for

from . import decisions
from .ingest import normalize_area_id, requested_areas


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def load_queue(output):
    drafts = {d["application_id"]: d for d in read_jsonl(output / "drafts.jsonl")}
    checks = defaultdict(dict)
    for row in read_csv(output / "rule_checks.csv"):
        area_id = normalize_area_id(row["area_id"])
        area_checks = checks[row["application_id"]].setdefault(area_id, {})
        area_checks.setdefault(row["check"], row)
    queue = {}
    for source in read_jsonl(output / "applications_current.jsonl"):
        app_id = source["application_id"].strip()
        results = {row["result"] for group in checks[app_id].values() for row in group.values()}
        areas = list(requested_areas(source))
        queue[app_id] = dict(id=app_id, name=source["applicant"]["name"], source=source, areas=areas,
                             draft=drafts.get(app_id), checks=checks[app_id], results=results)
    return queue


def matches(case, status, filters):
    draft = case["draft"] or {}
    search = filters.get("q", "").strip().casefold()
    if search and not any(search in value.casefold() for value in (case["id"], case["name"])):
        return False
    rule = filters.get("rule")
    if rule == "pass" and case["results"] != {"pass"}:
        return False
    if rule in ("fail", "unclear") and rule not in case["results"]:
        return False
    selected = {
        "area": case["areas"], "tag": draft.get("tags", []), "decision": [status],
        "needs_review": [str(draft.get("needs_review")).lower()],
    }
    return all(not filters.get(key) or filters[key] in values for key, values in selected.items())


def csv_cell(value):
    # Keep untrusted text literal when a downloaded CSV is opened in a spreadsheet.
    if value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def create_app(output: Path | str = "output"):
    output = Path(output).resolve()
    app = Flask(__name__)
    app.config.update(SECRET_KEY=secrets.token_bytes(32), SESSION_COOKIE_SAMESITE="Strict",
                      TRUSTED_HOSTS=["localhost", "127.0.0.1"])
    queue = load_queue(output)
    counts = {name: len(read_csv(output / f"{name}.csv")) for name in ("superseded", "rejected")}
    areas = sorted({area for case in queue.values() for area in case["areas"]})
    tags = sorted({tag for case in queue.values() if case["draft"] for tag in case["draft"]["tags"]})
    db_path = output / "decisions.db"
    with closing(decisions.connect(db_path)) as db:
        decisions.initialize(db)

    def database():
        if "db" not in g:
            g.db = decisions.connect(db_path)
        return g.db

    @app.teardown_appcontext
    def close_database(_error):
        if "db" in g:
            g.db.close()

    app.jinja_env.globals["choices"] = decisions.DECISIONS

    @app.get("/")
    def index():
        current = decisions.latest_decisions(database())
        rows = []
        for case in queue.values():
            entry = current.get(case["id"])
            status = entry["decision"] if entry else "undecided"
            if matches(case, status, request.args):
                rows.append((case, status))
        return render_template("queue.html", rows=rows, areas=areas, tags=tags, counts=counts, total=len(queue))

    @app.route("/application", methods=["GET", "POST"])
    def detail():
        app_id = request.args.get("id", "")
        if app_id not in queue:
            abort(404)
        error = None
        if request.method == "POST":
            token = session.get("csrf_token")
            if not token or not secrets.compare_digest(token.encode(), request.form.get("csrf_token", "").encode()):
                abort(400, "Form expired. Reopen the application and try again.")
            try:
                decisions.record_decision(
                    database(), app_id, request.form.get("decision", ""), request.form.get("reason", ""),
                    request.form.get("note", ""), request.form.get("decided_by", ""),
                )
            except ValueError as exc:
                error = str(exc)
            else:
                return redirect(url_for("detail", id=app_id, _anchor="history"), code=303)
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_urlsafe(32)
        return render_template("detail.html", case=queue[app_id], error=error,
                               history=decisions.application_history(database(), app_id)), 422 if error else 200

    @app.get("/decisions.csv", endpoint="export_current", defaults={"full": False})
    @app.get("/decision_history.csv", endpoint="export_history", defaults={"full": True})
    def export(full):
        if full:
            rows = database().execute("SELECT * FROM decision_history ORDER BY id")
        else:
            rows = decisions.latest_decisions(database()).values()
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(decisions.FIELDS)
        for row in rows:
            writer.writerow(csv_cell(row[key]) for key in decisions.FIELDS)
        filename = "decision_history.csv" if full else "decisions.csv"
        return Response(stream.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{filename}"'})

    return app


def main():
    parser = argparse.ArgumentParser(description="Review completed pipeline outputs locally.")
    parser.add_argument("--output", type=Path, default=Path("output"))
    args = parser.parse_args()
    try:
        app = create_app(args.output)
    except FileNotFoundError as exc:
        parser.exit(2, f"Missing pipeline output: {exc.filename}. Run the pipeline first.\n")
    app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()
