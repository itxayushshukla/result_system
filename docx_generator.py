"""
Generates monthly result .docx reports in a professional layout matching
National Academy's "Progress Report of Your Ward" sheet.

One page per student:
  - Header banner (logo/title image)
  - Student's Name
  - Theory Papers table: DATE | TOPIC | Marks Obtained | Out of | Remark (+ TOTAL row)
  - Entrance Exams table: DATE | TOPIC | Marks Obtained | Out of | %ile (+ TOTAL row)
  - Attendance box (Month / Attendance / Absent)
  - Boxed footer encouragement note
  - Page border around the whole sheet
"""

import os
from datetime import datetime

from docx import Document
from docx.shared import Inches, Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HEADER_IMAGE = os.path.join(BASE_DIR, "assets", "header.jpeg")
REPORTS_DIR = os.path.join(BASE_DIR, "generated_reports")

NAVY = RGBColor(0x00, 0x00, 0x80)
BLACK = RGBColor(0x00, 0x00, 0x00)
GREY_TEXT = RGBColor(0x40, 0x40, 0x40)
HEADER_GREY = "E7E7E7"
TOTAL_GREY = "D9D9D9"
LIGHT_BLUE = "DCE6F1"
BORDER_BLACK = "000000"

FONT = "Times New Roman"


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------
def _shade_cell(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def _set_cell_borders(cell, color=BORDER_BLACK, size="4"):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), size)
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    tcPr.append(borders)


def _add_page_border(document):
    """Navy box border around every page, matching the reference sheet."""
    sectPr = document.sections[0]._sectPr
    pgBorders = OxmlElement("w:pgBorders")
    pgBorders.set(qn("w:offsetFrom"), "page")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "18")
        el.set(qn("w:space"), "24")
        el.set(qn("w:color"), "000080")
        pgBorders.append(el)
    sectPr.append(pgBorders)


def _add_paragraph(cell, text, bold=False, italic=False, size=11, color=None,
                    align=WD_ALIGN_PARAGRAPH.LEFT, font_name=FONT, underline=False):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    run.underline = underline
    run.font.size = Pt(size)
    run.font.name = font_name
    if color:
        run.font.color.rgb = color
    return p


def _safe_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _split_entries(entries):
    theory = [e for e in entries if e["paper_type"] == "theory"]
    entrance = [e for e in entries if e["paper_type"] == "entrance"]
    return theory, entrance


def _compute_marks_total(rows):
    """Sum marks_obtained / out_of across numeric rows only."""
    total_obtained = 0.0
    total_out_of = 0.0
    has_numeric = False
    for e in rows:
        obtained = _safe_float(e["marks_obtained"])
        out_of = _safe_float(e["out_of"])
        if obtained is not None and out_of is not None:
            total_obtained += obtained
            total_out_of += out_of
            has_numeric = True
    if not has_numeric or total_out_of == 0:
        return None, None, None
    pct = (total_obtained / total_out_of) * 100
    return total_obtained, total_out_of, pct


def _fmt_date(raw):
    try:
        return datetime.strptime(raw, "%Y-%m-%d").strftime("%d/%m/%y")
    except (ValueError, TypeError):
        return raw or "-"


# ---------------------------------------------------------------------------
# Header banner
# ---------------------------------------------------------------------------
def _add_header_banner(document):
    if os.path.exists(HEADER_IMAGE):
        p = document.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run()
        run.add_picture(HEADER_IMAGE, width=Inches(6.7))
    else:
        p = document.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run("NATIONAL ACADEMY")
        run.bold = True
        run.font.size = Pt(26)
        run.font.name = FONT
        run.font.color.rgb = NAVY


# ---------------------------------------------------------------------------
# Results table (used once for Theory, once for Entrance)
# ---------------------------------------------------------------------------
def _add_results_table(document, section_title, rows, last_col_label, empty_message):
    heading_p = document.add_paragraph()
    heading_p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    hr = heading_p.add_run(section_title)
    hr.bold = True
    hr.italic = True
    hr.font.size = Pt(12)
    hr.font.name = FONT
    hr.font.color.rgb = NAVY

    table = document.add_table(rows=1, cols=5)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    widths = [Inches(1.0), Inches(2.7), Inches(1.15), Inches(0.9), Inches(1.15)]
    headers = ["DATE", "TOPIC", "Marks Obtained", "Out of", last_col_label]

    hdr_cells = table.rows[0].cells
    for i, htext in enumerate(headers):
        hdr_cells[i].width = widths[i]
        _add_paragraph(hdr_cells[i], htext, bold=True, size=11, color=BLACK,
                        align=WD_ALIGN_PARAGRAPH.CENTER)
        _shade_cell(hdr_cells[i], HEADER_GREY)
        _set_cell_borders(hdr_cells[i])
        hdr_cells[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    if not rows:
        row = table.add_row().cells
        for i in range(5):
            row[i].width = widths[i]
            _set_cell_borders(row[i])
        _add_paragraph(row[0], "-", align=WD_ALIGN_PARAGRAPH.CENTER)
        _add_paragraph(row[1], empty_message, align=WD_ALIGN_PARAGRAPH.CENTER)
        for i in (2, 3, 4):
            _add_paragraph(row[i], "-", align=WD_ALIGN_PARAGRAPH.CENTER)
    else:
        for e in rows:
            row = table.add_row().cells
            for i in range(5):
                row[i].width = widths[i]
                _set_cell_borders(row[i])

            _add_paragraph(row[0], _fmt_date(e["entry_date"]), bold=True,
                            align=WD_ALIGN_PARAGRAPH.CENTER)
            _add_paragraph(row[1], (e["topic"] or "").upper(), bold=True,
                            align=WD_ALIGN_PARAGRAPH.CENTER)
            _add_paragraph(row[2], e["marks_obtained"] or "-", bold=True,
                            align=WD_ALIGN_PARAGRAPH.CENTER)
            _add_paragraph(row[3], e["out_of"] or "-", bold=True,
                            align=WD_ALIGN_PARAGRAPH.CENTER)

            if last_col_label == "%ile":
                last_val = e["percentile"] or "-"
            else:
                last_val = (e["remark"] or "-").upper()
            _add_paragraph(row[4], last_val, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)

    # ---- TOTAL row ----
    total_obtained, total_out_of, pct = _compute_marks_total(rows)
    trow = table.add_row().cells
    for i in range(5):
        trow[i].width = widths[i]
        _set_cell_borders(trow[i])
        _shade_cell(trow[i], TOTAL_GREY)
    _add_paragraph(trow[0], "TOTAL", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    _add_paragraph(trow[1], "", align=WD_ALIGN_PARAGRAPH.CENTER)
    if total_obtained is not None:
        _add_paragraph(trow[2], f"{total_obtained:g}", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        _add_paragraph(trow[3], f"{total_out_of:g}", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        _add_paragraph(trow[4], f"{pct:.2f}%", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    else:
        _add_paragraph(trow[2], "-", align=WD_ALIGN_PARAGRAPH.CENTER)
        _add_paragraph(trow[3], "-", align=WD_ALIGN_PARAGRAPH.CENTER)
        _add_paragraph(trow[4], "-", align=WD_ALIGN_PARAGRAPH.CENTER)

    _spacer(document, 4)


# ---------------------------------------------------------------------------
# Student page
# ---------------------------------------------------------------------------
def _add_student_page(document, student_name, month_label, entries, attendance_percent):
    _add_header_banner(document)
    _spacer(document, 4)

    title_p = document.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tr = title_p.add_run("Progress Report of Your Ward")
    tr.bold = True
    tr.font.size = Pt(16)
    tr.font.name = FONT
    tr.font.color.rgb = BLACK

    _spacer(document, 4)

    name_p = document.add_paragraph()
    label_run = name_p.add_run("Student's Name: ")
    label_run.bold = True
    label_run.italic = True
    label_run.font.size = Pt(13)
    label_run.font.name = FONT
    label_run.font.color.rgb = BLACK
    value_run = name_p.add_run(student_name)
    value_run.bold = True
    value_run.font.size = Pt(13)
    value_run.font.name = FONT
    value_run.font.color.rgb = BLACK

    month_p = document.add_paragraph()
    mr = month_p.add_run(f"Month: {month_label}")
    mr.italic = True
    mr.font.size = Pt(11)
    mr.font.name = FONT
    mr.font.color.rgb = GREY_TEXT

    _spacer(document, 4)

    theory_rows, entrance_rows = _split_entries(entries)

    # ---- Theory table ----
    _add_results_table(
        document, "Theory Papers", theory_rows, "Remark",
        "No theory entries recorded for this month",
    )

    # ---- Entrance table ----
    _add_results_table(
        document, "Entrance Exams", entrance_rows, "%ile",
        "No entrance entries recorded for this month",
    )

    # ---- Attendance box ----
    att_table = document.add_table(rows=3, cols=2)
    att_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    att_widths = [Inches(3.0), Inches(1.4)]
    header_row = att_table.rows[0].cells
    header_row[0].width = att_widths[0]
    header_row[1].width = att_widths[1]
    _add_paragraph(header_row[0], "Month", bold=True, italic=True,
                    align=WD_ALIGN_PARAGRAPH.CENTER)
    _add_paragraph(header_row[1], "Percentage", bold=True, italic=True,
                    align=WD_ALIGN_PARAGRAPH.CENTER)

    data_rows = [
        ("Attendance", f"{attendance_percent:g}%" if attendance_percent is not None else "-"),
        ("Absent", f"{100 - attendance_percent:g}%" if attendance_percent is not None else "-"),
    ]
    for r_idx, (label, value) in enumerate(data_rows, start=1):
        cells = att_table.rows[r_idx].cells
        cells[0].width = att_widths[0]
        cells[1].width = att_widths[1]
        _add_paragraph(cells[0], label, bold=True, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        _add_paragraph(cells[1], value, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)

    for row in att_table.rows:
        for cell in row.cells:
            _shade_cell(cell, LIGHT_BLUE)
            _set_cell_borders(cell, color=BORDER_BLACK, size="4")

    _spacer(document, 4)

    # ---- Boxed footer note ----
    footer_table = document.add_table(rows=1, cols=1)
    footer_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    fcell = footer_table.rows[0].cells[0]
    fcell.width = Inches(6.7)
    _set_cell_borders(fcell, color=BORDER_BLACK, size="4")
    fcell.text = ""

    heading_p = fcell.paragraphs[0]
    heading_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hr = heading_p.add_run("Better Attendance = Better Result")
    hr.bold = True
    hr.underline = True
    hr.font.size = Pt(13)
    hr.font.name = FONT
    hr.font.color.rgb = NAVY

    footer_lines = [
        "If you want better academic results for your child,",
        "Please ensure regular attendance.",
        "Every class matters.",
    ]
    for line in footer_lines:
        fp = fcell.add_paragraph()
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = fp.add_run(line)
        r.font.size = Pt(11)
        r.font.name = FONT
        r.font.color.rgb = BLACK

    final_p = fcell.add_paragraph()
    final_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr = final_p.add_run("Kindly avoid unnecessary absences")
    fr.bold = True
    fr.font.size = Pt(11)
    fr.font.name = FONT
    fr.font.color.rgb = NAVY

    # A table can't be the very last element in the body -- some renderers
    # (LibreOffice included) push out a trailing blank page in that case.
    trailer = document.add_paragraph()
    trailer.paragraph_format.space_before = Pt(0)
    trailer.paragraph_format.space_after = Pt(0)


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------
def _new_document():
    document = Document()

    # Tighten the default paragraph spacing/line-height so the report fits
    # one page per student instead of spilling a near-empty second page.
    normal = document.styles["Normal"]
    normal.font.size = Pt(11)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.line_spacing = 1.0

    section = document.sections[0]
    section.top_margin = Cm(1.0)
    section.bottom_margin = Cm(1.0)
    section.left_margin = Cm(1.4)
    section.right_margin = Cm(1.4)
    _add_page_border(document)
    return document


def _spacer(document, size=6):
    """A small blank line, cheaper than a full-size empty paragraph."""
    p = document.add_paragraph()
    r = p.add_run("")
    r.font.size = Pt(size)
    return p


def generate_batch_report(batch_name, month_label, students_with_entries, output_path):
    """
    students_with_entries: list of dicts:
      { "name": str, "entries": [sqlite rows...], "attendance_percent": float|None }
    """
    document = _new_document()

    for i, s in enumerate(students_with_entries):
        _add_student_page(document, s["name"], month_label, s["entries"], s["attendance_percent"])
        if i != len(students_with_entries) - 1:
            document.add_page_break()

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    document.save(output_path)
    return output_path


def generate_student_report(student_name, month_label, entries, attendance_percent, output_path):
    document = _new_document()
    _add_student_page(document, student_name, month_label, entries, attendance_percent)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    document.save(output_path)
    return output_path
