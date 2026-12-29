"""Phase 5 tests for UIDVALIDITY persistence, incremental sync, batch dedupe, and crash-safe send."""

from __future__ import annotations

from email.message import EmailMessage
from pathlib import Path

import pytest

import database as db
import live_sync as ls
from ui_windows import BulkSendWorker, MailHistoryPage


class _FakeImapClient:
    def __init__(self, uidvalidity: int, uidnext: int, messages_by_uid: dict[int, bytes], folders=None):
        self.uidvalidity = uidvalidity
        self.uidnext = uidnext
        self.messages_by_uid = messages_by_uid
        self.folders = folders or [((b"\\HasNoChildren",), b"/", "INBOX"), ((b"\\Junk",), b"/", "[Gmail]/Spam")]
        self.selected_folder = "INBOX"

    def list_folders(self):
        return self.folders

    def select_folder(self, folder: str, readonly: bool = True):
        self.selected_folder = folder
        return {b"UIDVALIDITY": self.uidvalidity, b"UIDNEXT": self.uidnext}

    def folder_status(self, folder: str, keys):
        return {b"UIDVALIDITY": self.uidvalidity, b"UIDNEXT": self.uidnext}

    def search(self, criteria):
        uids = sorted(self.messages_by_uid.keys())
        if criteria and criteria[0] == "UID" and ":" in str(criteria[1]):
            low_str = str(criteria[1]).split(":")[0]
            low = int(low_str)
            return [u for u in uids if u >= low]
        return uids

    def fetch(self, uids, attrs):
        out = {}
        attr_str = str(attrs)
        for u in uids:
            if u not in self.messages_by_uid:
                continue
            raw = self.messages_by_uid[u]
            if "HEADER.FIELDS" in attr_str:
                out[u] = {b"BODY[HEADER.FIELDS ...]": raw}
            else:
                out[u] = {b"RFC822": raw}
        return out


def _make_raw_reply(msg_id: str, in_reply_to: str, sender: str, subject: str, body: str) -> bytes:
    m = EmailMessage()
    m["Message-ID"] = msg_id
    m["In-Reply-To"] = in_reply_to
    m["From"] = sender
    m["Subject"] = subject
    m["Date"] = "Tue, 29 Dec 2026 12:00:00 +0000"
    m.set_content(body)
    return m.as_bytes()


def test_uidvalidity_persistence_and_resync_on_change(isolated_env: Path):
    pid = db.save_profile(None, "SyncRole", "App", "Body", "")
    mail_id = db.add_sent_mail(
        recipient="hr@sync.test",
        hr_name="Sam",
        company="SyncCo",
        profile_id=pid,
        profile_name="SyncRole",
        subject="Application",
        body="Body",
        message_id="<out-10@gmail.com>",
        attachment="",
        sender="me@gmail.com",
    )

    # First sync: UID 101 processed, UIDVALIDITY=500 persisted
    msg1 = _make_raw_reply("<in-101@sync.test>", "<out-10@gmail.com>", "hr@sync.test", "Re: Application", "Got it")
    worker = ls.ImapIdleWorker("me@gmail.com", "pw")
    client1 = _FakeImapClient(uidvalidity=500, uidnext=102, messages_by_uid={101: msg1})
    found1 = worker.sync_folder_incremental(client1, "INBOX", batch_size=10)
    assert found1 == 1
    assert db.get_sync_state("INBOX") == (500, 101)

    # Older/next unseen message UID 102 arrives while offline -> incremental sync picks up only UID 102
    msg2 = _make_raw_reply("<in-102@sync.test>", "<out-10@gmail.com>", "hr@sync.test", "Re: Application", "Interview at 3pm")
    client2 = _FakeImapClient(uidvalidity=500, uidnext=103, messages_by_uid={101: msg1, 102: msg2})
    found2 = worker.sync_folder_incremental(client2, "INBOX", batch_size=10)
    assert found2 == 1
    assert db.get_sync_state("INBOX") == (500, 102)
    assert db.get_mail(mail_id)["reply_count"] == 2

    # UIDVALIDITY changes (500 -> 999) and UIDs renumber starting at 1 -> triggers resync, deduplicates msg1/msg2, catches new UID 3
    msg3 = _make_raw_reply("<in-103@sync.test>", "<out-10@gmail.com>", "hr@sync.test", "Re: Application", "Confirmed")
    client3 = _FakeImapClient(uidvalidity=999, uidnext=4, messages_by_uid={1: msg1, 2: msg2, 3: msg3})
    found3 = worker.sync_folder_incremental(client3, "INBOX", batch_size=10)
    assert found3 == 1
    assert db.get_sync_state("INBOX") == (999, 3)
    assert db.get_mail(mail_id)["reply_count"] == 3


def test_discover_spam_folders_and_scan_tags_folder(isolated_env: Path):
    pid = db.save_profile(None, "SpamRole", "App", "Body", "")
    mail_id = db.add_sent_mail(
        recipient="hr@spamtest.io",
        hr_name="Lee",
        company="SpamTest",
        profile_id=pid,
        profile_name="SpamRole",
        subject="Application",
        body="Body",
        message_id="<out-20@gmail.com>",
        attachment="",
        sender="me@gmail.com",
    )
    spam_msg = _make_raw_reply("<in-spam@spamtest.io>", "<out-20@gmail.com>", "hr@spamtest.io", "Re: Application", "Can we call?")
    client = _FakeImapClient(uidvalidity=77, uidnext=10, messages_by_uid={5: spam_msg})
    assert "[Gmail]/Spam" in ls.discover_spam_folders(client)

    worker = ls.ImapIdleWorker("me@gmail.com", "pw", scan_spam=True, spam_folder="[Gmail]/Spam")
    found = worker.sync_folder_incremental(client, "[Gmail]/Spam")
    assert found == 1
    assert db.get_mail(mail_id)["found_in_folder"] == "[Gmail]/Spam"


def test_bulk_send_deduplicates_within_batch_even_with_override(isolated_env: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("ui_windows.time.sleep", lambda _s: None)
    pid = db.save_profile(None, "BulkRole", "App {company}", "Hi {hr_name}", "")
    profile = db.get_profile(pid)

    sent_targets: list[str] = []

    class FakeMailer:
        email = "me@gmail.com"

        def send(self, to_email, subject, body, resume_path="", in_reply_to="", references=""):
            sent_targets.append(to_email)
            return f"<sent-{len(sent_targets)}@gmail.com>"

    worker = BulkSendWorker(
        mailer=FakeMailer(),
        recipients=[
            {"email": "hr@dup.test", "hr_name": "Alex", "company": "DupCo"},
            {"email": "HR@dup.test ", "hr_name": "Alex", "company": "DupCo"},
        ],
        profile=profile,
        allow_override=True,
        cooldown_days=15,
    )
    done: list[tuple[int, int, int]] = []
    worker.finished.connect(lambda s, sk, e: done.append((s, sk, e)))
    worker.run()

    assert sent_targets == ["hr@dup.test"]
    assert done == [(1, 1, 0)]


def test_ambiguous_smtp_timeout_marks_unknown_and_blocks_resend(isolated_env: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("ui_windows.time.sleep", lambda _s: None)
    pid = db.save_profile(None, "TimeoutRole", "App", "Body", "")
    profile = db.get_profile(pid)

    class TimeoutMailer:
        email = "me@gmail.com"

        def send(self, **_kw):
            raise TimeoutError("SMTP socket timed out after DATA")

    worker = BulkSendWorker(
        mailer=TimeoutMailer(),
        recipients=[{"email": "hr@slow.test", "hr_name": "Pat", "company": "SlowCo"}],
        profile=profile,
        allow_override=False,
        cooldown_days=15,
    )
    worker.run()

    rows = db.list_mails()
    assert len(rows) == 1
    assert rows[0]["status"] == "Unknown"
    is_dup, reason, _ = db.check_duplicate("hr@slow.test")
    assert is_dup is True
    assert "Unknown" in reason


def test_followup_double_click_locked_and_runs_in_worker(isolated_env: Path, qtbot, monkeypatch: pytest.MonkeyPatch):
    pid = db.save_profile(None, "FollowRole", "App", "Body", "")
    mail_id = db.add_sent_mail(
        recipient="hr@fu.test",
        hr_name="Kim",
        company="FuCo",
        profile_id=pid,
        profile_name="FollowRole",
        subject="Application",
        body="Body",
        message_id="<out-fu@gmail.com>",
        attachment="",
        sender="me@gmail.com",
    )

    send_calls = 0

    class FakeMailer:
        email = "me@gmail.com"

        def send(self, **_kw):
            nonlocal send_calls
            send_calls += 1
            return f"<fu-{send_calls}@gmail.com>"

    page = MailHistoryPage(lambda: FakeMailer())
    qtbot.addWidget(page)
    page.load_thread(mail_id)
    page.reply_text.setPlainText("Checking in on my application.")

    # Simulate synchronous start check + immediate second click while locked
    started_workers = []

    class ImmediateWorker:
        def __init__(self, mailer, mail_id, to_email, subject, body, resume_path="", in_reply_to="", parent=None):
            self._running = True
            self.mailer = mailer
            self.mail_id = mail_id
            self.subject = subject
            self.body = body
            self.in_reply_to = in_reply_to
            self.finished_send = _DummySig()
            started_workers.append(self)

        def isRunning(self):
            return self._running

        def start(self):
            pass

        def wait(self, _ms=0):
            pass

    class _DummySig:
        def __init__(self):
            self._cbs = []

        def connect(self, cb):
            self._cbs.append(cb)

        def emit(self, *args):
            for cb in self._cbs:
                cb(*args)

    monkeypatch.setattr("ui_windows.FollowupSendWorker", ImmediateWorker)

    page._send_followup()
    assert page.send_reply_btn.isEnabled() is False
    # Second click while in-flight must be ignored
    page._send_followup()
    assert len(started_workers) == 1

    # Complete worker
    w = started_workers[0]
    w._running = False
    w.mailer.send()
    w.finished_send.emit(True, mail_id, "Follow-up sent in thread!")
    assert page.send_reply_btn.isEnabled() is True
    assert send_calls == 1
