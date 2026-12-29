"""Phase 3 tests for email matching, DSN bounce vs 4xx delay, OOO, and HTML sanitization."""

from __future__ import annotations

from email.message import EmailMessage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

import database as db
import live_sync as ls
from ui_windows import StructuredMessageCard


def _seed_sent_app(
    recipient: str = "hr@acme.com",
    subject: str = "Application for Python Developer at Acme",
    message_id: str = "<app-100@gmail.com>",
    profile_name: str = "Python Dev",
) -> int:
    pid = db.save_profile(None, profile_name, subject, "Body", "")
    return db.add_sent_mail(
        recipient=recipient,
        hr_name="Alice",
        company="Acme",
        profile_id=pid,
        profile_name=profile_name,
        subject=subject,
        body="Hello Alice",
        message_id=message_id,
        attachment="",
        sender="me@gmail.com",
    )


def test_threaded_reply_matches_by_in_reply_to_and_references(isolated_env: Path):
    mail_id = _seed_sent_app()
    mid, status, _reason, _cand = db.match_incoming_email(
        sender="talent-team@acme.com",
        subject="Completely changed interview subject",
        ref_ids=["<app-100@gmail.com>"],
        message_ts=db.now_str(),
    )
    assert status == "exact"
    assert mid == mail_id


def test_newsletter_and_generic_bank_email_do_not_match(isolated_env: Path):
    _seed_sent_app(subject="Python Developer", profile_name="Python Dev")
    _seed_sent_app(recipient="hiring@beta.io", subject="Application", profile_name="Beta Role")

    # Unrelated newsletter with "Re: Python Developer"
    mid1, st1, _, _ = db.match_incoming_email(
        sender="digest@pythonweekly.com",
        subject="Re: Python Developer",
        ref_ids=[],
        message_ts=db.now_str(),
    )
    assert mid1 is None
    assert st1 == "none"

    # Unrelated bank email with generic "Application" subject
    mid2, st2, _, _ = db.match_incoming_email(
        sender="alerts@mybank.com",
        subject="Application",
        ref_ids=[],
        message_ts=db.now_str(),
    )
    assert mid2 is None
    assert st2 == "none"


def test_ambiguous_sender_or_changed_subject_goes_to_needs_review(isolated_env: Path):
    mail_id = _seed_sent_app(recipient="hr@acme.com", subject="Application for Python Developer at Acme")

    # Same exact HR sender but generic/changed subject without thread headers -> review
    mid, st, reason, cand = db.match_incoming_email(
        sender="hr@acme.com",
        subject="Quick question",
        ref_ids=[],
        message_ts=db.now_str(),
    )
    assert mid is None
    assert st == "review"
    assert cand == mail_id
    assert reason

    # Same corporate domain, different email address, matching non-generic subject -> review
    mid2, st2, _r2, cand2 = db.match_incoming_email(
        sender="recruiting@acme.com",
        subject="Re: Application for Python Developer at Acme",
        ref_ids=[],
        message_ts=db.now_str(),
    )
    assert mid2 is None
    assert st2 == "review"
    assert cand2 == mail_id

    rev_id = db.add_needs_review(
        message_id="<rev-1@acme.com>",
        sender="recruiting@acme.com",
        subject="Re: Application for Python Developer at Acme",
        body="Can we talk?",
        snippet="Can we talk?",
        ts=db.now_str(),
        candidate_mail_id=cand2,
        reason=_r2,
    )
    assert len(db.list_needs_review("pending")) == 1
    linked = db.resolve_needs_review(rev_id, "link")
    assert linked is not None
    assert linked["replied"] == 1
    assert db.list_needs_review("pending") == []


def test_hr_reply_with_failure_word_and_payment_failure_are_not_bounces(isolated_env: Path):
    _seed_sent_app(recipient="hr@acme.com")

    hr_msg = EmailMessage()
    hr_msg["From"] = "Alice <hr@acme.com>"
    hr_msg["Subject"] = "Re: Application"
    hr_body = "We had a scheduling failure yesterday. Best, Alice hr@acme.com"
    assert ls.classify_bounce_or_delay(
        hr_msg,
        sender_email="hr@acme.com",
        subject="Re: Application",
        body=hr_body,
        from_header="Alice <hr@acme.com>",
        known_recipient_fn=db.is_self_test_recipient,
    ) is None

    pay_msg = EmailMessage()
    pay_msg["From"] = "billing@saasvendor.com"
    pay_msg["Subject"] = "Payment failure notice"
    pay_body = "Payment failure for invoice #12. Contact hr@acme.com if needed."
    assert ls.classify_bounce_or_delay(
        pay_msg,
        sender_email="billing@saasvendor.com",
        subject="Payment failure notice",
        body=pay_body,
        from_header="billing@saasvendor.com",
        known_recipient_fn=db.is_self_test_recipient,
    ) is None


def test_valid_dsn_permanent_bounce_vs_temporary_4xx_delay(isolated_env: Path):
    _seed_sent_app(recipient="missing@acme.com")

    # Permanent 5xx multipart/report DSN
    dsn = MIMEMultipart("report", report_type="delivery-status")
    dsn["From"] = "Mail Delivery Subsystem <mailer-daemon@googlemail.com>"
    dsn["Subject"] = "Delivery Status Notification (Failure)"
    dsn.attach(MIMEText("Your message wasn't delivered to missing@acme.com.", "plain"))
    dsn_status = MIMEText(
        "Reporting-MTA: dns; mx.google.com\n"
        "Final-Recipient: rfc822; missing@acme.com\n"
        "Action: failed\n"
        "Status: 5.1.1\n"
        "Diagnostic-Code: smtp; 550 5.1.1 User Unknown\n",
        "plain",
    )
    dsn_status.replace_header("Content-Type", "message/delivery-status")
    dsn.attach(dsn_status)

    res_bounce = ls.classify_bounce_or_delay(
        dsn,
        sender_email="mailer-daemon@googlemail.com",
        subject=dsn["Subject"],
        body=ls._body_text(dsn),
        from_header=dsn["From"],
        known_recipient_fn=db.is_self_test_recipient,
    )
    assert res_bounce is not None
    assert res_bounce["kind"] == "bounce"
    assert res_bounce["recipient"] == "missing@acme.com"

    # Temporary 4xx delay DSN
    delay = MIMEMultipart("report", report_type="delivery-status")
    delay["From"] = "mailer-daemon@googlemail.com"
    delay["Subject"] = "Delivery Status Notification (Delay)"
    delay.attach(MIMEText("Delivery to missing@acme.com has been delayed.", "plain"))
    delay_status = MIMEText(
        "Final-Recipient: rfc822; missing@acme.com\n"
        "Action: delayed\n"
        "Status: 4.4.1\n"
        "Diagnostic-Code: smtp; 421 4.4.1 Temporary connection timeout\n",
        "plain",
    )
    delay_status.replace_header("Content-Type", "message/delivery-status")
    delay.attach(delay_status)

    res_delay = ls.classify_bounce_or_delay(
        delay,
        sender_email="mailer-daemon@googlemail.com",
        subject=delay["Subject"],
        body=ls._body_text(delay),
        from_header=delay["From"],
        known_recipient_fn=db.is_self_test_recipient,
    )
    assert res_delay is not None
    assert res_delay["kind"] == "delay"

    delayed_row = db.record_delay("missing@acme.com", res_delay["reason"], raw_message_id="<d-1>")
    assert delayed_row is not None
    assert delayed_row["status"] == "Delayed"
    assert db.stats()["bounced"] == 0


def test_ooo_auto_reply_excluded_from_human_reply_rate(isolated_env: Path):
    mail_id = _seed_sent_app(recipient="hr@acme.com")

    ooo_msg = EmailMessage()
    ooo_msg["Auto-Submitted"] = "auto-replied"
    ooo_msg["Subject"] = "Automatic reply: Application"
    is_ooo, _ = ls.classify_auto_reply(ooo_msg, ooo_msg["Subject"], "I am out of office until Monday.")
    assert is_ooo is True

    updated = db.record_auto_reply(mail_id, "<ooo-1@acme.com>", "hr@acme.com", ooo_msg["Subject"], "Out of office", db.now_str(), "Out of office")
    assert updated is not None
    assert updated["replied"] == 0
    assert updated["auto_replied"] == 1
    assert db.get_thread_tag(updated) == ("followup", "Auto-Reply (OOO)")

    # Human reply rate must stay 0.0% because OOO is not a human reply
    s = db.stats()
    assert s["replies"] == 0
    assert s["rate"] == 0.0

    # Genuine human reply mentioning past absence must NOT be flagged as OOO
    human_msg = EmailMessage()
    human_msg["Subject"] = "Re: Application"
    is_ooo2, _ = ls.classify_auto_reply(
        human_msg,
        "Re: Application",
        "Hi! Sorry I was out of office yesterday, let's schedule an interview on Friday.",
    )
    assert is_ooo2 is False


def test_html_email_sanitized_and_qlabel_plain_text(isolated_env: Path, qtbot):
    raw_html = "<html><head><style>body{color:red}</style></head><body><script>alert(1)</script><p>Hello <b>HR</b> &amp; team<img src='https://evil.test/track.png'></p></body></html>"
    plain = ls.html_to_plain_text(raw_html)
    assert "alert(1)" not in plain
    assert "color:red" not in plain
    assert "<img" not in plain
    assert "Hello HR & team" in plain

    card = StructuredMessageCard(
        {"direction": "in", "kind": "reply", "sender": "hr@acme.com", "subject": "Re: Hi", "body": "<img src=x onerror=alert(1)>Hello", "ts": db.now_str()},
        is_latest=True,
    )
    qtbot.addWidget(card)
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QLabel
    body_lbl = card.findChild(QLabel, "msgBodyText")
    assert body_lbl is not None
    assert body_lbl.textFormat() == Qt.TextFormat.PlainText
