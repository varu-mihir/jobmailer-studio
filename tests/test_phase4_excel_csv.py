"""Phase 4 tests for Excel formula injection protection, XML sanitization, and CSV mapping."""

from __future__ import annotations

from pathlib import Path

import openpyxl

import database as db
import excel_manager as em
from ui_windows import CsvImportPreviewDialog


def test_excel_formula_prefixes_saved_as_inert_text(isolated_env: Path):
    pid = db.save_profile(None, "SecTest", "Subj", "Body", "")
    hostile_cases = [
        ("=CMD|'/C calc'!A0", "+1234567890", "-1+1", "@SUM(A1:A2)", "\t=HYPERLINK(\"http://evil\")", "\r=1+1"),
    ]
    for subj, hr_name, company, snippet, bounce, recp_note in hostile_cases:
        mid = db.add_sent_mail(
            recipient="hr@evil.test",
            hr_name=hr_name,
            company=company,
            profile_id=pid,
            profile_name=recp_note,
            subject=subj,
            body="Body",
            message_id="<sec-1@gmail.com>",
            attachment="",
            sender="me@gmail.com",
        )
        db.record_reply(mid, "<r-1@evil.test>", "hr@evil.test", subj, snippet, db.now_str(), snippet)
        db.record_bounce("hr@evil.test", bounce, "<b-1>")

    out = isolated_env / "safe.xlsx"
    rep = em.export_to_excel_with_report(str(out))
    assert rep["exported"] == 1
    assert rep["sanitized"] >= 5

    wb = openpyxl.load_workbook(rep["filepath"], data_only=False)
    ws = wb.active
    # Columns: 4=HR Name, 5=Company, 6=Profile, 7=Subject, 11=Bounce, 12=Snippet
    for col in (4, 5, 6, 7, 11, 12):
        c = ws.cell(row=2, column=col)
        assert c.data_type == "s"
        assert c.quotePrefix is True
    assert ws.cell(row=2, column=7).value == "=CMD|'/C calc'!A0"


def test_illegal_xml_controls_sanitized_and_unicode_preserved(isolated_env: Path):
    pid = db.save_profile(None, "UnicodeRole", "Subj", "Body", "")
    dirty_text = "Hello\x00World\x07\x0b\x1f — नमस्ते\nLine2"
    db.add_sent_mail(
        recipient="hr@uni.test",
        hr_name="Aarav\x00",
        company="Tech\x08Corp",
        profile_id=pid,
        profile_name="UnicodeRole",
        subject=dirty_text,
        body="Body",
        message_id="<uni-1@gmail.com>",
        attachment="",
        sender="me@gmail.com",
    )
    out = isolated_env / "unicode.xlsx"
    rep = em.export_to_excel_with_report(str(out))
    assert rep["exported"] == 1

    wb = openpyxl.load_workbook(rep["filepath"])
    ws = wb.active
    assert ws.cell(row=2, column=4).value == "Aarav"
    assert ws.cell(row=2, column=5).value == "TechCorp"
    assert ws.cell(row=2, column=7).value == "HelloWorld — नमस्ते\nLine2"


def test_one_bad_row_does_not_abort_export(isolated_env: Path):
    out = isolated_env / "partial.xlsx"
    rep = em.export_to_excel_with_report(
        str(out),
        rows_override=[
            "corrupt-non-dict-row",  # type: ignore[list-item]
            {
                "recipient": "ok@acme.test",
                "hr_name": "Jane",
                "company": "Acme",
                "profile_name": "Backend",
                "subject": "Application",
                "sent_at": "2026-12-29 10:00:00",
                "replied": 0,
                "status": "Sent",
            },
        ],
    )
    assert rep["exported"] == 1
    assert rep["skipped"] == 1
    wb = openpyxl.load_workbook(rep["filepath"])
    assert wb.active.cell(row=2, column=3).value == "ok@acme.test"


def test_csv_company_name_never_maps_to_hr_name(tmp_path: Path):
    csv_file = tmp_path / "contacts.csv"
    csv_file.write_text(
        "Company Name,Work Email,Recruiter Name,Job Title\n"
        "Acme Corp,alice@acme.com,Alice,Python Engineer\n"
        "Nova Labs,hr@nova.io,,Backend Dev\n",
        encoding="utf-8",
    )
    parsed = em.parse_csv_contacts(csv_file)
    m = parsed["mapping"]
    assert m["company"] == 0
    assert m["email"] == 1
    assert m["hr_name"] == 2
    assert m["role"] == 3
    assert parsed["ambiguous"] is False
    assert parsed["contacts"][0] == {
        "email": "alice@acme.com",
        "hr_name": "Alice",
        "company": "Acme Corp",
        "role": "Python Engineer",
    }
    assert parsed["contacts"][1]["hr_name"] == ""


def test_csv_duplicate_headers_flagged_ambiguous_and_preview_dialog(tmp_path: Path, qtbot):
    csv_file = tmp_path / "dup.csv"
    csv_file.write_text(
        "Email,Name,Name,Company Name\n"
        "a@b.com,Bob,Team Lead,Globex\n",
        encoding="utf-8",
    )
    parsed = em.parse_csv_contacts(csv_file)
    assert parsed["ambiguous"] is True
    assert parsed["mapping"]["company"] == 3

    dlg = CsvImportPreviewDialog(
        parsed["headers"],
        parsed["raw_rows"],
        parsed["mapping"],
        parsed["reasons"],
    )
    qtbot.addWidget(dlg)
    assert dlg.preview_tbl.rowCount() == 1
    assert dlg.selected_mapping()["company"] == 3
