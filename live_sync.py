"""
JobMailer Studio – Ultra-Fast Live Sync & Bounce Detection Engine.
Architecture:
- Real-time pulse checking UIDNEXT in ~300ms.
- Single-roundtrip batch header fetching ('BODY.PEEK[HEADER.FIELDS ...]').
- Instant Bounce Detection: automatically detects Mailer-Daemon / Delivery Status
  failures, extracts failed recipient, marks status as 'Bounced', and notifies UI.
- Downloads full email body ONLY when a matching reply or bounce is confirmed.
- 1-2 second instant detection when a reply lands in Gmail.
- Non-blocking thread-safe wakeup on manual 'Refresh Now'.
"""

import email as email_lib
import email.header
import email.utils
import re
import threading
import time
import traceback
from datetime import datetime

from imapclient import IMAPClient
from PySide6.QtCore import QThread, Signal

import database as db

PULSE_INTERVAL = 1.5     # seconds between fast folder checks
RECONNECT_WAIT = 4       # seconds before reconnect attempt
MAX_RECONNECT  = 15      # max reconnect retries


def _decode_header(raw):
    if not raw:
        return ""
    try:
        parts = email.header.decode_header(raw)
        decoded = []
        for data, charset in parts:
            if isinstance(data, bytes):
                decoded.append(data.decode(charset or "utf-8", errors="replace"))
            else:
                decoded.append(str(data))
        return " ".join(decoded)
    except Exception:
        return str(raw)


def _extract_ids(raw):
    if not raw:
        return []
    found = [m.strip().strip("<>").strip() for m in re.findall(r"<[^>]+>", raw)]
    if not found and raw.strip():
        found = [raw.strip().strip("<>").strip()]
    return found


def _snippet(text, length=140):
    text = (text or "").strip()
    text = re.sub(r"\s+", " ", text)
    return text[:length] + ("…" if len(text) > length else "")


def _body_text(msg):
    try:
        if msg.is_multipart():
            for part in msg.walk():
                ct = part.get_content_type()
                if ct == "text/plain":
                    payload = part.get_payload(decode=True)
                    if payload:
                        charset = part.get_content_charset() or "utf-8"
                        return payload.decode(charset, errors="replace")
            for part in msg.walk():
                ct = part.get_content_type()
                if ct == "text/html":
                    payload = part.get_payload(decode=True)
                    if payload:
                        charset = part.get_content_charset() or "utf-8"
                        html = payload.decode(charset, errors="replace")
                        clean = re.sub(r"<style.*?</style>", "", html, flags=re.DOTALL | re.IGNORECASE)
                        clean = re.sub(r"<script.*?</script>", "", clean, flags=re.DOTALL | re.IGNORECASE)
                        clean = re.sub(r"<[^>]+>", " ", clean)
                        return clean
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                charset = msg.get_content_charset() or "utf-8"
                return payload.decode(charset, errors="replace")
    except Exception:
        pass
    return ""


class ImapIdleWorker(QThread):
    reply_found    = Signal(dict)   # sent_mail row dict with updated reply
    bounce_found   = Signal(dict)   # sent_mail row dict marked as Bounced
    status_changed = Signal(bool)   # True = connected / False = disconnected
    sync_done      = Signal(int)    # number of new replies/bounces found
    error          = Signal(str)    # human-readable error or warning

    def __init__(self, email_addr: str, app_password: str, parent=None):
        super().__init__(parent)
        self.email_addr = email_addr.strip()
        self.app_password = app_password.strip()
        self._running = True
        self._wake_event = threading.Event()
        self._last_uidnext = 0

    def trigger_sync(self):
        """Thread-safe wakeup from GUI."""
        self._wake_event.set()

    def stop(self):
        """Thread-safe stop."""
        self._running = False
        self._wake_event.set()

    def _connect(self) -> IMAPClient | None:
        try:
            client = IMAPClient("imap.gmail.com", ssl=True, timeout=10)
            client.login(self.email_addr, self.app_password)
            client.select_folder("INBOX", readonly=True)
            status = client.folder_status("INBOX", ["UIDNEXT"])
            self._last_uidnext = status.get(b"UIDNEXT", 0)
            self.status_changed.emit(True)
            return client
        except Exception as exc:
            self.status_changed.emit(False)
            self.error.emit(f"IMAP login error: {exc}")
            return None

    def _detect_bounce(self, client: IMAPClient, uid: int, msg, sender_email: str, subject: str, message_id: str) -> dict | None:
        """
        Check if message is a bounce / delivery failure notice.
        If yes, identify the failed recipient and record the bounce in database.
        """
        is_daemon = any(k in sender_email for k in ["mailer-daemon", "postmaster", "mail delivery", "nobody@"])
        is_bounce_subj = any(
            k in subject.lower()
            for k in [
                "delivery status notification",
                "failure",
                "undeliverable",
                "address not found",
                "mail delivery failed",
                "returned mail",
            ]
        )

        if not (is_daemon or is_bounce_subj):
            return None

        # Fetch full body to locate the failed recipient
        body = ""
        try:
            raw_full = client.fetch([uid], ["RFC822"])
            if raw_full and uid in raw_full and b"RFC822" in raw_full[uid]:
                full_msg = email_lib.message_from_bytes(raw_full[uid][b"RFC822"])
                body = _body_text(full_msg)
        except Exception:
            pass

        # Look for failed recipient in body / headers
        failed_recipient = None

        # Pattern 1: X-Failed-Recipients header
        failed_hdr = msg.get("X-Failed-Recipients", "")
        if failed_hdr:
            m = re.search(r"[\w.+-]+@[\w.-]+", failed_hdr)
            if m:
                failed_recipient = m.group(0).lower()

        # Pattern 2: Final-Recipient in body
        if not failed_recipient and body:
            m = re.search(r"Final-Recipient:\s*(?:rfc822;)?\s*([\w.+-]+@[\w.-]+)", body, re.IGNORECASE)
            if m:
                failed_recipient = m.group(1).lower()

        # Pattern 3: Scan all emails in body against our sent_mails database
        if not failed_recipient and body:
            all_emails_in_body = set(re.findall(r"[\w.+-]+@[\w.-]+", body))
            # Remove daemon or self
            all_emails_in_body.discard(self.email_addr.lower())
            for em in all_emails_in_body:
                if "google" not in em and "postmaster" not in em and "daemon" not in em:
                    # Check if this recipient was sent an email
                    if db.is_self_test_recipient(em):
                        failed_recipient = em.lower()
                        break

        if not failed_recipient:
            return None

        # Determine bounce reason explanation
        reason_match = re.search(r"(\d{3}\s+[\d.]+\s+[^\n\r]+)", body)
        if reason_match:
            bounce_reason = reason_match.group(1).strip()
        else:
            first_lines = [l.strip() for l in body.splitlines() if l.strip() and not l.strip().startswith(">")]
            bounce_reason = first_lines[0] if first_lines else "Address not found or mailbox unavailable"

        updated_row = db.record_bounce(
            recipient_email=failed_recipient,
            bounce_reason=bounce_reason,
            raw_message_id=message_id,
            subject=subject,
            body=body,
        )
        return updated_row

    def _process_header_data(self, client: IMAPClient, uid: int, header_bytes: bytes) -> dict | None:
        """Parse headers in memory and fetch body ONLY if confirmed match."""
        if not self._running or not header_bytes:
            return None

        try:
            msg = email_lib.message_from_bytes(header_bytes)
        except Exception:
            return None

        message_id = _decode_header(msg.get("Message-ID", ""))
        if db.message_exists(message_id):
            return None

        in_reply_to = _decode_header(msg.get("In-Reply-To", ""))
        references  = _decode_header(msg.get("References", ""))
        subject     = _decode_header(msg.get("Subject", ""))
        from_header = _decode_header(msg.get("From", ""))
        date_str    = _decode_header(msg.get("Date", ""))

        from_match = re.search(r"[\w.+-]+@[\w.-]+", from_header)
        sender_email = from_match.group(0).lower() if from_match else from_header.lower()

        # Check for bounce first
        bounce_row = self._detect_bounce(client, uid, msg, sender_email, subject, message_id)
        if bounce_row:
            self.bounce_found.emit(bounce_row)
            return bounce_row

        # If sender is self, only process if sent mail recipient was also self
        if sender_email == self.email_addr.lower():
            if not db.is_self_test_recipient(self.email_addr):
                return None

        # 1. Match by Message-ID references
        ref_ids = _extract_ids(in_reply_to) + _extract_ids(references)
        mail_id = db.find_mail_by_message_ids(ref_ids) if ref_ids else None

        # 2. Match by Subject and Sender / Domain
        if mail_id is None:
            mail_id = db.find_mail_by_subject(sender_email, subject)

        if mail_id is None:
            return None

        # Confirmed match! Now fetch full body
        body = ""
        try:
            raw_full = client.fetch([uid], ["RFC822"])
            if raw_full and uid in raw_full and b"RFC822" in raw_full[uid]:
                full_msg = email_lib.message_from_bytes(raw_full[uid][b"RFC822"])
                body = _body_text(full_msg)
        except Exception:
            pass

        try:
            parsed_dt = email.utils.parsedate_to_datetime(date_str)
            ts = parsed_dt.strftime(db.TS_FORMAT)
        except Exception:
            ts = db.now_str()

        clean_b, _ = db.split_reply_and_quoted(body)
        snip = _snippet(clean_b or body)
        updated_row = db.record_reply(mail_id, message_id, sender_email, subject, body, ts, snip)
        if updated_row:
            self.reply_found.emit(updated_row)
        return updated_row

    def _scan_uids(self, client: IMAPClient, uids: list) -> int:
        """Fetch headers for a batch of UIDs in a single round-trip."""
        if not self._running or not uids:
            return 0

        found_count = 0
        try:
            # Batch fetch headers for all UIDs at once (~350ms for 30 items)
            batch = client.fetch(uids, [
                "BODY.PEEK[HEADER.FIELDS (MESSAGE-ID IN-REPLY-TO REFERENCES SUBJECT FROM DATE X-FAILED-RECIPIENTS)]"
            ])

            for uid in uids:
                if not self._running:
                    break
                if uid not in batch:
                    continue

                # Find the header bytes in response dictionary
                item_data = batch[uid]
                hdr_bytes = b""
                for k, v in item_data.items():
                    if b"HEADER" in k:
                        hdr_bytes = v
                        break

                if hdr_bytes:
                    row = self._process_header_data(client, uid, hdr_bytes)
                    if row:
                        found_count += 1

        except Exception as exc:
            self.error.emit(f"Scan warning: {exc}")

        return found_count

    def _sync_recent(self, client: IMAPClient, count: int = 35) -> int:
        """Fast sync of recent messages in INBOX."""
        try:
            all_uids = client.search(["ALL"])
            if not all_uids:
                return 0
            recent_uids = all_uids[-count:]
            return self._scan_uids(client, recent_uids)
        except Exception as exc:
            self.error.emit(f"Recent sync warning: {exc}")
            return 0

    def run(self):
        client = None

        try:
            # 1. Connect
            attempts = 0
            while self._running and attempts < MAX_RECONNECT:
                client = self._connect()
                if client:
                    break
                attempts += 1
                if self._wake_event.wait(timeout=RECONNECT_WAIT):
                    self._wake_event.clear()

            if not self._running or client is None:
                return

            # 2. Initial Fast Startup Sync (< 1 second)
            initial_found = self._sync_recent(client, count=35)
            self.sync_done.emit(initial_found)

            # 3. Real-Time Active Pulse Loop
            # Runs every 1.5 seconds, checking UIDNEXT in ~300ms
            while self._running:
                woken = self._wake_event.wait(timeout=PULSE_INTERVAL)
                self._wake_event.clear()

                if not self._running:
                    break

                try:
                    if woken:
                        # User clicked 'Refresh Now' -> fast sync of recent 40 messages
                        found = self._sync_recent(client, count=40)
                        self.sync_done.emit(found)
                        continue

                    # Instant check: flush server state with NOOP, then check UIDNEXT
                    client.noop()
                    status = client.folder_status("INBOX", ["UIDNEXT"])
                    current_uidnext = status.get(b"UIDNEXT", 0)

                    if current_uidnext > self._last_uidnext and self._last_uidnext > 0:
                        # New message(s) arrived in Gmail!
                        new_uids = [
                            u for u in client.search(["UID", f"{self._last_uidnext}:*"])
                            if u >= self._last_uidnext
                        ]
                        if new_uids:
                            self._scan_uids(client, new_uids)
                        self._last_uidnext = current_uidnext
                    elif self._last_uidnext == 0:
                        self._last_uidnext = current_uidnext

                except Exception as exc:
                    if not self._running:
                        break

                    self.status_changed.emit(False)
                    self.error.emit(f"Connection dropped ({exc}). Reconnecting…")

                    try:
                        client.logout()
                    except Exception:
                        pass
                    client = None

                    # Reconnect
                    for _ in range(MAX_RECONNECT):
                        if not self._running:
                            return
                        time.sleep(RECONNECT_WAIT)
                        client = self._connect()
                        if client:
                            self._sync_recent(client, count=25)
                            break

                    if not client:
                        self.error.emit("Could not reconnect to Gmail.")
                        return

        except Exception:
            traceback.print_exc()
        finally:
            if client:
                try:
                    client.logout()
                except Exception:
                    pass
            self.status_changed.emit(False)
