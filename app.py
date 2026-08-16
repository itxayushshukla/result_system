import os
from datetime import datetime

from flask import Flask, request, jsonify, send_file, render_template

import db
from docx_generator import generate_batch_report, generate_student_report, REPORTS_DIR

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Preloaded roster for 12th Regular (from the sample result sheet supplied).
# Other batches start empty -- add students from the UI.
# ---------------------------------------------------------------------------
REGULAR_12_ROSTER = [
    "ATUL SHEGAONKAR", "KARAN PAWAR", "MANAS KATKADE", "ARYAN PAWAR",
    "SAMAR RAVANANG", "NINAD MADHVI", "VEDANT SHELAR", "NIKHIL RATHOD",
    "SHIVANI SHINGADE", "ADITYA LOHAKARE", "AYUSH CHAURASIYA", "AYUSH PANDEY",
    "ARYAN SHEDGE", "CHAITANYA GORAD", "SAYALI SHELAR", "ADITYA GAWHANE",
    "SWARAJ BHANE", "PRATIKSHA SHINDE", "DEVI PRASAD", "SIDDHESH GAVANDE",
    "TANISHKA JONDHALE", "ADITYA PAWAR", "SANJANA DUBEY", "PRANJALI PATIL",
    "NIKHIL GADHARI", "ADWAIT JADHAV", "ARYAN NAGARE", "LAXMI VISHWAKARMA",
    "ANKITA SAHU", "SIMRAN DAS", "GUNJAN SATVEKAR", "ASMA MUJAVAR",
    "HARSHAL CHAVAN", "YASH BHOSALE", "ANUBHAV BATATYA", "ANSH THAKUR",
    "ADITYA VADHAVE", "RIYA DONGARE", "VHAVESH PALATA", "DIYA SALVI",
    "RAHUL BIREDEAR", "SALONI DHONGADE", "SAPNA SALUNKHE", "NIDHI KADAM",
    "SHWETA PRAJAPATI", "ADITI JADHAV", "SWARA JADHAV",
]


def setup():
    db.init_db()
    db.seed_students_if_empty("12th_regular", REGULAR_12_ROSTER)


def month_label(ym):
    """ '2026-07' -> 'July 2026' """
    try:
        return datetime.strptime(ym, "%Y-%m").strftime("%B %Y")
    except ValueError:
        return ym


def current_month():
    return datetime.now().strftime("%Y-%m")


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


# ---------------------------------------------------------------------------
# Batches
# ---------------------------------------------------------------------------
@app.route("/api/batches")
def api_batches():
    conn = db.get_connection()
    rows = conn.execute("SELECT id, key, name FROM batches ORDER BY id").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/batches/<batch_key>/months")
def api_batch_months(batch_key):
    conn = db.get_connection()
    rows = conn.execute(
        """
        SELECT DISTINCT substr(e.entry_date, 1, 7) as ym
        FROM entries e
        JOIN students s ON s.id = e.student_id
        JOIN batches b ON b.id = s.batch_id
        WHERE b.key = ?
        ORDER BY ym DESC
        """,
        (batch_key,),
    ).fetchall()
    conn.close()
    months = [r["ym"] for r in rows]
    cm = current_month()
    if cm not in months:
        months.insert(0, cm)
    return jsonify([{"value": m, "label": month_label(m)} for m in months])


# ---------------------------------------------------------------------------
# Students
# ---------------------------------------------------------------------------
@app.route("/api/batches/<batch_key>/students", methods=["GET"])
def api_list_students(batch_key):
    conn = db.get_connection()
    batch = conn.execute("SELECT id, name FROM batches WHERE key = ?", (batch_key,)).fetchone()
    if not batch:
        conn.close()
        return jsonify({"error": "Unknown batch"}), 404
    students = conn.execute(
        "SELECT id, name FROM students WHERE batch_id = ? ORDER BY name", (batch["id"],)
    ).fetchall()
    conn.close()
    return jsonify({
        "batch": {"key": batch_key, "name": batch["name"]},
        "students": [dict(s) for s in students],
    })


@app.route("/api/batches/<batch_key>/students", methods=["POST"])
def api_add_student(batch_key):
    data = request.get_json(force=True)
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Student name is required"}), 400
    conn = db.get_connection()
    batch = conn.execute("SELECT id FROM batches WHERE key = ?", (batch_key,)).fetchone()
    if not batch:
        conn.close()
        return jsonify({"error": "Unknown batch"}), 404
    cur = conn.execute(
        "INSERT INTO students (batch_id, name) VALUES (?, ?)", (batch["id"], name)
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return jsonify({"id": new_id, "name": name}), 201


@app.route("/api/students/<int:student_id>", methods=["DELETE"])
def api_delete_student(student_id):
    conn = db.get_connection()
    conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Entries
# ---------------------------------------------------------------------------
@app.route("/api/students/<int:student_id>/entries", methods=["GET"])
def api_list_entries(student_id):
    ym = request.args.get("month", current_month())
    conn = db.get_connection()
    student = conn.execute("SELECT id, name FROM students WHERE id = ?", (student_id,)).fetchone()
    if not student:
        conn.close()
        return jsonify({"error": "Unknown student"}), 404
    entries = conn.execute(
        """
        SELECT * FROM entries
        WHERE student_id = ? AND substr(entry_date, 1, 7) = ?
        ORDER BY entry_date
        """,
        (student_id, ym),
    ).fetchall()
    att = conn.execute(
        "SELECT attendance_percent FROM attendance WHERE student_id = ? AND month = ?",
        (student_id, ym),
    ).fetchone()
    conn.close()
    return jsonify({
        "student": dict(student),
        "month": ym,
        "month_label": month_label(ym),
        "entries": [dict(e) for e in entries],
        "attendance_percent": att["attendance_percent"] if att else None,
    })


@app.route("/api/students/<int:student_id>/entries", methods=["POST"])
def api_add_entry(student_id):
    data = request.get_json(force=True)

    entry_date = (data.get("date") or "").strip()
    topic = (data.get("topic") or "").strip()
    paper_type = (data.get("paper_type") or "").strip().lower()
    marks_obtained = (data.get("marks_obtained") or "").strip()
    out_of = (data.get("out_of") or "").strip()
    remark = (data.get("remark") or "").strip()
    percentile = (data.get("percentile") or "").strip()

    if not entry_date or not topic or paper_type not in ("theory", "entrance"):
        return jsonify({"error": "date, topic and a valid paper_type (theory/entrance) are required"}), 400

    if paper_type == "theory" and not remark:
        return jsonify({"error": "Remark is required for a theory paper"}), 400
    if paper_type == "entrance" and not percentile:
        return jsonify({"error": "%ile is required for an entrance paper"}), 400

    conn = db.get_connection()
    student = conn.execute("SELECT id FROM students WHERE id = ?", (student_id,)).fetchone()
    if not student:
        conn.close()
        return jsonify({"error": "Unknown student"}), 404

    cur = conn.execute(
        """
        INSERT INTO entries
            (student_id, entry_date, topic, paper_type, marks_obtained, out_of, remark, percentile, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (student_id, entry_date, topic, paper_type, marks_obtained, out_of, remark, percentile,
         datetime.now().isoformat()),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return jsonify({"id": new_id, "ok": True}), 201


@app.route("/api/entries/<int:entry_id>", methods=["PUT"])
def api_update_entry(entry_id):
    data = request.get_json(force=True)
    fields = ["entry_date", "topic", "paper_type", "marks_obtained", "out_of", "remark", "percentile"]
    updates = {k: data[k] for k in fields if k in data}
    if not updates:
        return jsonify({"error": "Nothing to update"}), 400
    conn = db.get_connection()
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    conn.execute(f"UPDATE entries SET {set_clause} WHERE id = ?", (*updates.values(), entry_id))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/entries/<int:entry_id>", methods=["DELETE"])
def api_delete_entry(entry_id):
    conn = db.get_connection()
    conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Attendance
# ---------------------------------------------------------------------------
@app.route("/api/students/<int:student_id>/attendance", methods=["PUT"])
def api_set_attendance(student_id):
    data = request.get_json(force=True)
    ym = (data.get("month") or current_month()).strip()
    pct = data.get("attendance_percent")
    try:
        pct = float(pct)
    except (TypeError, ValueError):
        return jsonify({"error": "attendance_percent must be a number"}), 400
    if not (0 <= pct <= 100):
        return jsonify({"error": "attendance_percent must be between 0 and 100"}), 400

    conn = db.get_connection()
    conn.execute(
        """
        INSERT INTO attendance (student_id, month, attendance_percent)
        VALUES (?, ?, ?)
        ON CONFLICT(student_id, month) DO UPDATE SET attendance_percent = excluded.attendance_percent
        """,
        (student_id, ym, pct),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Reports (Word .docx) -- one per batch per month, auto-named
# ---------------------------------------------------------------------------
def _fetch_batch_report_data(batch_key, ym):
    conn = db.get_connection()
    batch = conn.execute("SELECT id, name FROM batches WHERE key = ?", (batch_key,)).fetchone()
    if not batch:
        conn.close()
        return None, None
    students = conn.execute(
        "SELECT id, name FROM students WHERE batch_id = ? ORDER BY name", (batch["id"],)
    ).fetchall()

    students_with_entries = []
    for s in students:
        entries = conn.execute(
            """
            SELECT * FROM entries
            WHERE student_id = ? AND substr(entry_date, 1, 7) = ?
            ORDER BY entry_date
            """,
            (s["id"], ym),
        ).fetchall()
        att = conn.execute(
            "SELECT attendance_percent FROM attendance WHERE student_id = ? AND month = ?",
            (s["id"], ym),
        ).fetchone()
        students_with_entries.append({
            "name": s["name"],
            "entries": entries,
            "attendance_percent": att["attendance_percent"] if att else None,
        })
    conn.close()
    return batch, students_with_entries


@app.route("/api/batches/<batch_key>/report")
def api_batch_report(batch_key):
    ym = request.args.get("month", current_month())
    batch, students_with_entries = _fetch_batch_report_data(batch_key, ym)
    if batch is None:
        return jsonify({"error": "Unknown batch"}), 404

    safe_batch_name = batch["name"].replace(" ", "_")
    filename = f"{safe_batch_name}_Result_{ym}.docx"
    output_path = os.path.join(REPORTS_DIR, filename)

    generate_batch_report(batch["name"], month_label(ym), students_with_entries, output_path)

    return send_file(output_path, as_attachment=True, download_name=filename)


@app.route("/api/students/<int:student_id>/report")
def api_student_report(student_id):
    ym = request.args.get("month", current_month())
    conn = db.get_connection()
    student = conn.execute("SELECT id, name, batch_id FROM students WHERE id = ?", (student_id,)).fetchone()
    if not student:
        conn.close()
        return jsonify({"error": "Unknown student"}), 404
    entries = conn.execute(
        """
        SELECT * FROM entries
        WHERE student_id = ? AND substr(entry_date, 1, 7) = ?
        ORDER BY entry_date
        """,
        (student_id, ym),
    ).fetchall()
    att = conn.execute(
        "SELECT attendance_percent FROM attendance WHERE student_id = ? AND month = ?",
        (student_id, ym),
    ).fetchone()
    conn.close()

    safe_name = student["name"].replace(" ", "_")
    filename = f"{safe_name}_Result_{ym}.docx"
    output_path = os.path.join(REPORTS_DIR, filename)

    generate_student_report(
        student["name"], month_label(ym), entries,
        att["attendance_percent"] if att else None, output_path,
    )
    return send_file(output_path, as_attachment=True, download_name=filename)


if __name__ == "__main__":
    setup()
    app.run(debug=True, host="0.0.0.0", port=5000)
