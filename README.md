# National Academy — Result Maker

A local web app for creating monthly student progress reports for National
Academy. Matches the exact layout of your existing "Progress Report of Your
Ward" sheet (same header banner, same table, same attendance box, same
footer note) — but generated automatically as a Word (.docx) file from data
you enter in the browser.

## What it does

- 5 tabs on the home page: **12th Int**, **12th Regular**, **Veer Batch**,
  **Samarat Batch**, **11th Regular Batch**.
- **12th Regular** comes preloaded with the 47 student names from your
  sample sheet. The other 4 batches start empty — use **+ Add Student** to
  build each roster (one-time setup, then it's saved permanently).
- Click any student to open their entry form:
  - **Date, Topic, Marks Obtained, Out of**
  - **Paper Type**: Theory or Entrance
    - Theory → asks for **Remark** (PASS / FAIL / AB / anything you type)
    - Entrance → asks for **%ile**
  - **Save Entry** stores it immediately.
  - You can also set the student's monthly **Attendance %** right there
    (Absent % is calculated automatically as 100 − Attendance).
- **⬇ Download Batch Report (.docx)** — generates one Word file for the
  whole batch, one page per student, in the same format as your sample PDF
  (logo header, DATE/TOPIC/Marks/Out of/Remark table, TOTAL row, attendance
  box, "Better Attendance = Better Result" note).
- **⬇ Download this student's report** — same thing, just for one student.
- **New month = new file, automatically.** Every entry is saved against the
  date you give it, and reports are generated per month (see the month
  dropdown at the top). So the moment you start entering August dates, a
  fresh August report is what gets generated — nothing to reset manually.
  All past months stay saved and downloadable any time from the dropdown.

## Running it

You need Python 3.9+ installed. Then, from this folder:

```bash
pip install -r requirements.txt
python app.py
```

Open your browser to **http://localhost:5000**

The first run creates `result_system.db` (SQLite) in this folder — that's
where every student, entry, and attendance record lives. Back this file up
occasionally (just copy it) since it's your whole database.

To run it every day, you (or whoever manages this) just double-click /
run `python app.py` again — all your data is already saved in
`result_system.db` from before.

## Where things are saved

- `result_system.db` — all student names, marks, remarks, attendance
  (created automatically on first run).
- `generated_reports/` — every Word file you've downloaded is also kept
  here, named like `12th_Regular_Result_2026-07.docx`.

## Project structure

```
na_result_system/
├── app.py                # Flask backend + all API routes
├── db.py                 # SQLite connection + setup helpers
├── schema.sql            # Database tables (batches, students, entries, attendance)
├── docx_generator.py     # Builds the Word report (matches your PDF layout)
├── requirements.txt
├── assets/
│   └── header.jpeg       # Your National Academy header banner, reused in every report
├── templates/
│   └── index.html
├── static/
│   ├── style.css
│   └── script.js
└── generated_reports/    # Downloaded reports get archived here too
```

## Notes / things you may want to tweak later

- The **TOTAL** row on each report only sums **Theory** entries (Entrance
  %ile results aren't marks-out-of-X, so they're shown per-row but kept out
  of the total, same as your original sheet).
- Attendance % is a separate number you enter yourself (it isn't derived
  from how many tests a student sat, since your original sheet's numbers
  didn't match that formula either — e.g. a student absent for 4 of 6 tests
  still showed 94% attendance, so it's clearly tracked separately from
  test-day presence).
- If you'd rather this run on a shared computer at the office so multiple
  people can use it from their own phones/laptops, it can be pointed at
  a proper server later — right now it's built to run on one machine.
