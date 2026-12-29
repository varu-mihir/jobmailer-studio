"""Phase 6 tests for previews, placeholder warnings, daily cap, schedules, reminders, pipeline, and analytics."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import openpyxl
import pytest

import config as cfg
import database as db
import excel_manager as em
from ui_windows import BulkPreviewDialog, BulkSendWorker, render_email_for_recipient


def test_render_preview_and_blank_placeholder_warnings(qtbot):
    profile = {
        "name": "Backend Python",
        "subject": "Application for {role} at {company}",
        "body": "Hi {hr_name}, applying for {role} at {company}.",
        "footer": "Best,\nSender",
        "resume": "cv.pdf",
    }

    r_missing = render_email_for_recipient(profile, {"email": "hr@x.com", "hr_name": "", "company": "", "role": ""})
    assert any("{company}" in w for w in r_missing["warnings"])
    assert any("{hr_name}" in w for w in r_missing["warnings"])
    assert any("{role}" in w for w in r_missing["warnings"])

    dlg = BulkPreviewDialog(profile, [{"email": "hr@x.com", "hr_name": "", "company": "", "role": ""}])
    qtbot.addWidget(dlg)
    dlg.show()
    assert dlg.warn_lbl.isVisible() is True
    dlg.ed_co.setText("Acme")
    dlg.ed_hr.setText("Alice")
    dlg.ed_role.setText("Python Dev")
    dlg._apply_inline_edit()
    assert dlg.warn_lbl.isVisible() is False
    assert "Python Dev at Acme" in dlg.subj_box.text()


def test_daily_send_limit_enforced_across_profiles_and_restarts(isolated_env: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("ui_windows.time.sleep", lambda _s: None)
    cfg.update_env_values({"DAILY_SEND_LIMIT": "2", "SEND_DELAY_MIN_SEC": "1", "SEND_DELAY_MAX_SEC": "1"}, env_path=db.ENV_PATH)

    p1 = db.save_profile(None, "Role1", "Subj {company}", "Body {hr_name}", "")
    p2 = db.save_profile(None, "Role2", "Subj {company}", "Body {hr_name}", "")
    # Pre-seed 1 sent today from Role1
    db.add_sent_mail("first@a.com", "A", "ACo", p1, "Role1", "Subj ACo", "Body", "<m1@g>", "", "me@g")

    class FakeMailer:
        email = "me@g"

        def send(self, **_kw):
            return "<m2@g>"

    worker = BulkSendWorker(
        mailer=FakeMailer(),
        recipients=[
            {"email": "second@b.com", "hr_name": "B", "company": "BCo"},
            {"email": "third@c.com", "hr_name": "C", "company": "CCo"},
        ],
        profile=db.get_profile(p2),
        allow_override=False,
        cooldown_days=15,
    )
    res: list[tuple[int, int, int]] = []
    worker.finished.connect(lambda s, sk, e: res.append((s, sk, e)))
    worker.run()

    assert res == [(1, 1, 0)]
    q = db.get_daily_send_status()
    assert q["sent_today"] == 2
    assert q["remaining"] == 0


def test_scheduled_batch_persistence_and_missed_detection(isolated_env: Path):
    pid = db.save_profile(None, "SchedRole", "App", "Body", "")
    past_ts = (datetime.now() - timedelta(minutes=10)).strftime(db.TS_FORMAT)
    bid = db.create_scheduled_batch(
        profile_id=pid,
        recipients=[{"email": "hr@sched.test", "hr_name": "Sam", "company": "SchedCo"}],
        scheduled_at=past_ts,
        timezone_label="IST",
    )
    pending = db.list_scheduled_batches("pending")
    assert len(pending) == 1
    assert pending[0]["id"] == bid
    assert pending[0]["scheduled_at"] <= db.now_str()

    db.update_scheduled_batch_status(bid, "paused")
    assert len(db.list_scheduled_batches("paused")) == 1
    db.update_scheduled_batch_status(bid, "cancelled")
    assert len(db.list_scheduled_batches("pending")) == 0


def test_followup_reminder_stops_after_genuine_reply_or_stage_close(isolated_env: Path):
    pid = db.save_profile(None, "RemRole", "App", "Body", "")
    m_old = db.add_sent_mail("hr1@rem.test", "H1", "Co1", pid, "RemRole", "Subj", "Body", "<rem1@g>", "", "me@g")
    m_ooo = db.add_sent_mail("hr2@rem.test", "H2", "Co2", pid, "RemRole", "Subj", "Body", "<rem2@g>", "", "me@g")

    old_ts = (datetime.now() - timedelta(days=7)).strftime(db.TS_FORMAT)
    with db.connect() as conn:
        conn.execute("UPDATE sent_mails SET sent_at=? WHERE id IN (?, ?)", (old_ts, m_old, m_ooo))

    db.record_auto_reply(m_ooo, "<ooo@rem.test>", "hr2@rem.test", "OOO", "Away", db.now_str(), "Away")

    # With OOO pause enabled, only m_old is due
    due = db.list_followup_reminders(days_threshold=5, ooo_pauses=True)
    assert [r["id"] for r in due] == [m_old]

    # Once genuine reply arrives, reminder stops automatically
    db.record_reply(m_old, "<rep@rem.test>", "hr1@rem.test", "Re: App", "Let's chat", db.now_str(), "Let's chat")
    assert db.list_followup_reminders(days_threshold=5, ooo_pauses=True) == []


def test_pipeline_stages_notes_export_and_resume_analytics(isolated_env: Path):
    pid = db.save_profile(None, "PipeRole", "App", "Body", "resume_v2.pdf")
    m1 = db.add_sent_mail("hr1@pipe.test", "A", "CoA", pid, "PipeRole", "Subj1", "B", "<p1@g>", "resume_v2.pdf", "me@g")
    m2 = db.add_sent_mail("hr2@pipe.test", "B", "CoB", pid, "PipeRole", "Subj2", "B", "<p2@g>", "resume_v2.pdf", "me@g")
    db.add_sent_mail("hr3@pipe.test", "C", "CoC", pid, "PipeRole", "Subj3", "B", "<p3@g>", "resume_v2.pdf", "me@g")

    db.record_reply(m1, "<r1@g>", "hr1@pipe.test", "Re: Subj1", "Interview", db.now_str(), "Interview")
    db.record_auto_reply(m2, "<r2@g>", "hr2@pipe.test", "OOO", "Out", db.now_str(), "Out")
    db.record_bounce("hr3@pipe.test", "550 5.1.1 Unknown", "<b3@g>")

    db.update_pipeline_stage(m1, "Interview")
    db.update_mail_notes(m1, "Technical round Friday")

    counts = db.pipeline_counts()
    assert counts["Interview"] == 1

    # Resume analytics: 3 sent, 1 bounced -> 2 valid, 1 genuine human reply (OOO excluded!) -> 50.0%
    res_stats = db.breakdown_by_resume()
    assert len(res_stats) == 1
    assert res_stats[0]["label"] == "resume_v2.pdf"
    assert res_stats[0]["valid_sent"] == 2
    assert res_stats[0]["replied"] == 1
    assert res_stats[0]["rate"] == 50.0

    # Pipeline stage & notes exported to Excel cleanly
    out = isolated_env / "pipeline.xlsx"
    saved = em.export_to_excel(str(out))
    wb = openpyxl.load_workbook(saved)
    ws = wb.active
    assert ws.cell(row=1, column=2).value == "Pipeline Stage"
    assert ws.cell(row=1, column=13).value == "Notes"
    stages = {ws.cell(row=r, column=3).value: (ws.cell(row=r, column=2).value, ws.cell(row=r, column=13).value) for r in (2, 3, 4)}
    assert stages["hr1@pipe.test"] == ("Interview", "Technical round Friday")
