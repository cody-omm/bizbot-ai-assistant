import sqlite3
import secrets
from contextlib import contextmanager
from datetime import datetime

from config import DB_PATH

VALID_STATUSES = ["New", "Contacted", "Converted", "Closed"]


class DuplicateLeadError(Exception):
    """Raised when the same email already applied for the same course."""


@contextmanager
def get_connection():
    """Open the database, give it to the caller, then save and close it."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # lets us read columns by name: row["email"]
    try:
        yield conn
        conn.commit()      # save changes if no error happened
    except Exception:
        conn.rollback()    # undo changes if something failed
        raise
    finally:
        conn.close()


def init_db():
    """Create the leads table if it does not exist yet."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS leads (
                lead_id    TEXT PRIMARY KEY,
                full_name  TEXT NOT NULL,
                email      TEXT NOT NULL,
                phone      TEXT NOT NULL,
                course     TEXT NOT NULL,
                message    TEXT NOT NULL,
                status     TEXT NOT NULL DEFAULT 'New',
                created_at TEXT NOT NULL
            )
            """
        )
    create_log_table()

def generate_lead_id():
    """Example: LEAD-20261202-A3F9C1"""
    date_part = datetime.now().strftime("%Y%m%d")
    random_part = secrets.token_hex(3).upper()
    return f"LEAD-{date_part}-{random_part}"


def add_lead(full_name, email, phone, course, message):
    """Insert a lead and return its ID. Raises DuplicateLeadError for repeats."""
    email = email.strip().lower()
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT lead_id FROM leads WHERE email = ? AND course = ?",
            (email, course),
        ).fetchone()
        if existing:
            raise DuplicateLeadError(
                f"This email already submitted a lead for {course} "
                f"(ID: {existing['lead_id']})."
            )

        lead_id = generate_lead_id()
        conn.execute(
            """
            INSERT INTO leads
                (lead_id, full_name, email, phone, course, message, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'New', ?)
            """,
            (lead_id, full_name.strip(), email, phone.strip(), course,
             message.strip(), datetime.now().isoformat(timespec="seconds")),
        )
    return lead_id


def get_lead(lead_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM leads WHERE lead_id = ?", (lead_id,)
        ).fetchone()
    return dict(row) if row else None


def list_leads(search="", status=""):
    """Return leads, newest first. Optional text search and status filter."""
    query = "SELECT * FROM leads WHERE 1=1"
    params = []
    if search:
        query += " AND (full_name LIKE ? OR email LIKE ? OR course LIKE ?)"
        like = f"%{search}%"
        params += [like, like, like]
    if status:
        query += " AND status = ?"
        params.append(status)
    query += " ORDER BY created_at DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def update_status(lead_id, new_status):
    """Change a lead's status. Returns True if a lead was updated."""
    if new_status not in VALID_STATUSES:
        raise ValueError(f"Invalid status: {new_status}")
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE leads SET status = ? WHERE lead_id = ?", (new_status, lead_id)
        )
        return cur.rowcount > 0


def get_stats():
    """Numbers for the dashboard."""
    with get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        by_status = conn.execute(
            "SELECT status, COUNT(*) AS n FROM leads GROUP BY status"
        ).fetchall()
        by_course = conn.execute(
            "SELECT course, COUNT(*) AS n FROM leads GROUP BY course ORDER BY n DESC"
        ).fetchall()
    return {
        "total": total,
        "by_status": {r["status"]: r["n"] for r in by_status},
        "by_course": {r["course"]: r["n"] for r in by_course},
    }
def create_log_table():
    """Creates the automation_log table if it does not exist yet."""
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS automation_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lead_id TEXT NOT NULL,
                action TEXT NOT NULL,
                status TEXT NOT NULL,
                detail TEXT,
                created_at TEXT NOT NULL
            )
        """)


def add_log(lead_id, action, status, detail=""):
    """Saves one automation step (e.g. 'admin_email', 'success')."""
    now = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO automation_log (lead_id, action, status, detail, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (lead_id, action, status, detail, now),
        )


def list_logs(limit=20):
    """Returns the newest log entries as a list of dicts."""
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM automation_log ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]