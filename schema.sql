-- National Academy Result System - Database Schema

CREATE TABLE IF NOT EXISTS batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    FOREIGN KEY (batch_id) REFERENCES batches(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    entry_date TEXT NOT NULL,        -- YYYY-MM-DD
    topic TEXT NOT NULL,
    paper_type TEXT NOT NULL,        -- 'theory' or 'entrance'
    marks_obtained TEXT,             -- number as text, or 'AB'
    out_of TEXT,                     -- number as text (theory only)
    remark TEXT,                     -- theory only: PASS / FAIL / AB / custom
    percentile TEXT,                 -- entrance only
    created_at TEXT NOT NULL,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    month TEXT NOT NULL,             -- YYYY-MM
    attendance_percent REAL,
    UNIQUE(student_id, month),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

-- Seed the 5 fixed batches
INSERT OR IGNORE INTO batches (key, name) VALUES ('12th_int', '12th Intermediate');
INSERT OR IGNORE INTO batches (key, name) VALUES ('12th_regular', '12th Regular');
INSERT OR IGNORE INTO batches (key, name) VALUES ('veer', 'Veer Batch');
INSERT OR IGNORE INTO batches (key, name) VALUES ('samarat', 'Samarat Batch');
INSERT OR IGNORE INTO batches (key, name) VALUES ('11th_regular', '11th Regular Batch');
