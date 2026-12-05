"""Staff decision log. Insertion order defines the current decision."""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path


DECISIONS = {
    "book": "Book an induction",
    "more_info": "Ask for more information",
    "decline": "Decline",
}
FIELDS = ("application_id", "decision", "reason", "note", "decided_by", "decided_at")


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    return db


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS decision_history (
            id INTEGER PRIMARY KEY,
            application_id TEXT NOT NULL,
            decision TEXT NOT NULL CHECK (decision IN ('book', 'more_info', 'decline')),
            reason TEXT NOT NULL CHECK (decision != 'decline' OR length(trim(reason)) > 0),
            note TEXT NOT NULL,
            decided_by TEXT NOT NULL CHECK (length(trim(decided_by)) > 0),
            decided_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS history_by_application ON decision_history(application_id, id);
        CREATE TRIGGER IF NOT EXISTS prevent_history_update BEFORE UPDATE ON decision_history
        BEGIN SELECT RAISE(ABORT, 'Decision history is append-only'); END;
        CREATE TRIGGER IF NOT EXISTS prevent_history_delete BEFORE DELETE ON decision_history
        BEGIN SELECT RAISE(ABORT, 'Decision history is append-only'); END;
    """)


def record_decision(db, application_id, decision, reason, note, decided_by):
    reason, note, decided_by = reason.strip(), note.strip(), decided_by.strip()
    if decision not in DECISIONS:
        raise ValueError("Choose a decision.")
    if not decided_by:
        raise ValueError("Enter the staff member’s name.")
    if decision == "decline" and not reason:
        raise ValueError("Enter a reason for declining.")
    with db:
        db.execute("""
            INSERT INTO decision_history (application_id, decision, reason, note, decided_by, decided_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (application_id, decision, reason, note, decided_by, datetime.now(timezone.utc).isoformat()))


def latest_decisions(db):
    rows = db.execute("""
        SELECT * FROM decision_history WHERE id IN (
            SELECT MAX(id) FROM decision_history GROUP BY application_id
        ) ORDER BY application_id
    """)
    return {row["application_id"]: row for row in rows}


def application_history(db, application_id):
    return db.execute(
        "SELECT * FROM decision_history WHERE application_id = ? ORDER BY id DESC", (application_id,)
    ).fetchall()
