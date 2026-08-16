import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "result_system.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    with open(SCHEMA_PATH, "r") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()


def seed_students_if_empty(batch_key, names):
    """Preload a roster of student names into a batch, only if that batch currently has 0 students."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM batches WHERE key = ?", (batch_key,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return
    batch_id = row["id"]
    cur.execute("SELECT COUNT(*) as c FROM students WHERE batch_id = ?", (batch_id,))
    count = cur.fetchone()["c"]
    if count == 0:
        for name in names:
            cur.execute(
                "INSERT INTO students (batch_id, name) VALUES (?, ?)",
                (batch_id, name.strip()),
            )
        conn.commit()
    conn.close()
