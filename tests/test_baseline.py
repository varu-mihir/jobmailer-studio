"""Phase 0 baseline tests documenting existing JobMailer Studio behavior."""

from __future__ import annotations

import importlib
from pathlib import Path

import openpyxl

import database as db
import excel_manager as em
import styles


def test_core_modules_import_cleanly():
    for mod_name in (
        "database",
        "device_info",
        "excel_manager",
        "icons",
        "live_sync",
        "mailer",
        "main",
        "styles",
        "ui_windows",
        "updater",
    ):
        mod = importlib.import_module(mod_name)
        assert mod is not None


def test_isolated_db_init_and_profile_crud(isolated_env: Path):
    assert (isolated_env / "jobmailer.db").is_file()
    assert (isolated_env / "resumes").is_dir()

    pid = db.save_profile(
        profile_id=None,
        name="Python Engineer",
        subject="Application at {company}",
        body="Hi {hr_name}, applying to {company}.",
        resume="",
        footer="Best,\nTest User",
    )
    assert pid > 0

    profiles = db.list_profiles()
    assert len(profiles) == 1
    assert profiles[0]["name"] == "Python Engineer"

    loaded = db.get_profile(pid)
    assert loaded is not None
    assert loaded["footer"] == "Best,\nTest User"

    db.delete_profile(pid)
    assert db.list_profiles() == []


def test_sent_mail_reply_and_stats_baseline(isolated_env: Path):
    pid = db.save_profile(None, "Backend", "Subj", "Body", "")
    mid = db.add_sent_mail(
        recipient="hr@example.com",
        hr_name="Alice",
        company="ExampleCo",
        profile_id=pid,
        profile_name="Backend",
        subject="Application for Backend",
        body="Hello",
        message_id="<msg-001@gmail.com>",
        attachment="resume.pdf",
        sender="me@gmail.com",
    )
    assert mid > 0

    found_id = db.find_mail_by_message_ids(["<msg-001@gmail.com>"])
    assert found_id == mid

    updated = db.record_reply(
        mail_id=mid,
        message_id="<reply-001@example.com>",
        sender="hr@example.com",
        subject="Re: Application for Backend",
        body="Thanks for applying!\n\nOn Mon, wrote:\n> Hello",
        ts=db.now_str(),
        snippet="Thanks for applying!",
    )
    assert updated is not None
    assert updated["replied"] == 1

    s = db.stats()
    assert s["total"] == 1
    assert s["valid_sent"] == 1
    assert s["replies"] == 1
    assert s["rate"] == 100.0


def test_excel_export_baseline(isolated_env: Path):
    pid = db.save_profile(None, "QA", "Subj", "Body", "")
    db.add_sent_mail(
        recipient="recruiter@acme.test",
        hr_name="Bob",
        company="Acme",
        profile_id=pid,
        profile_name="QA",
        subject="QA Engineer",
        body="Body",
        message_id="<qa-1@gmail.com>",
        attachment="",
        sender="me@gmail.com",
    )
    out = isolated_env / "out.xlsx"
    saved = em.export_to_excel(str(out))
    assert Path(saved).is_file()

    wb = openpyxl.load_workbook(saved)
    ws = wb.active
    assert ws.title == "Applications Ledger"
    assert ws.cell(row=2, column=3).value == "recruiter@acme.test"


def test_theme_normalization_baseline():
    assert styles.ThemeManager.normalize_theme_name("ocean_light") == "ocean_light"
    assert styles.ThemeManager.normalize_theme_name("lavender_dark") == "lavender_dark"
    assert styles.ThemeManager.normalize_theme_name("dark") == "ocean_dark"
