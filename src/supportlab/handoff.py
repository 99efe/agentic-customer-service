"""One customer-approved message and one human reply. Local classroom demo only."""
from contextlib import closing
from pathlib import Path
import re
import sqlite3
from time import time
from .intent import private_details

DB = Path(__file__).resolve().parents[2] / "local" / "handoff.sqlite3"
TTL = 15 * 60


def exchange(action, body, products):
    """The two local servers share a queue. Only staff may list or answer requests."""
    key = body.get("id", "")
    if action != "list" and not re.fullmatch(r"[0-9a-f]{32}", key):
        raise ValueError()
    DB.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB, timeout=2)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS requests(
            id TEXT PRIMARY KEY, created REAL, code TEXT, message TEXT, reply TEXT)""")
        db.execute("DELETE FROM requests WHERE created <= ?", (time() - TTL,))
        if action == "list":
            rows = db.execute("SELECT id, code, message FROM requests WHERE reply IS NULL ORDER BY created")
            return {"requests": [dict(row) for row in rows]}
        if action == "create":
            code, message = body["code"], body["message"].strip()
            if (code != "" and code not in products) or not 1 <= len(message) <= 400 or private_details(message):
                raise ValueError()
            # Retries from the same button share one random ticket ID.
            db.execute("INSERT OR IGNORE INTO requests VALUES (?,?,?,?,NULL)", (key, time(), code, message))
            return {"queued": True}
        if action == "reply":
            answer = body["answer"].strip()
            if not 1 <= len(answer) <= 400:
                raise ValueError()
            updated = db.execute("UPDATE requests SET reply=? WHERE id=? AND reply IS NULL", (answer, key))
            return {"sent": updated.rowcount == 1}
        if action == "status":
            row = db.execute("SELECT reply FROM requests WHERE id=?", (key,)).fetchone()
            return {"active": row is not None, "answer": row["reply"] if row else None}
        if action == "close":
            db.execute("DELETE FROM requests WHERE id=?", (key,))
            return {"closed": True}
        raise ValueError()
