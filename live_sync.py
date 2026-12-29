"""
JobMailer Studio – Live Sync, Strict Reply Matching, DSN Bounce & OOO Engine.

Phase 3 Architecture:
- Proper HTML-to-plain-text extraction via `html.parser` + `html.unescape`.
- Standards-based reply matching (`In-Reply-To` / `References` / `Message-ID`),
  conservative exact-recipient fallback, and `needs_review` for ambiguous matches.
- Strict delivery-status bounce detection requiring recognized daemon sender AND
  machine-readable DSN evidence, separating 4xx delays from 5xx permanent bounces.
- Automated Out-of-Office (OOO) / Auto-Reply classification kept separate from
  genuine human HR replies.
"""

from __future__ import annotations

import email as email_lib
import email.header
import email.utils
import html
import logging
import random
import re
import threading
import traceback
from collections.abc import Callable
from html.parser import HTMLParser

from imapclient import IMAPClient
from PySide6.QtCore import QThread, Signal

import database as db

_LOG = logging.getLogger(__name__)

PULSE_INTERVAL = 1.5
BASE_RECONNECT_WAIT = 4.0
MAX_RECONNECT_WAIT = 60.0
BATCH_SIZE = 30

_DAEMON_PREFIXES = (
    "mailer-daemon@",
    "mailerdaemon@",
    "postmaster@",
    "mail-delivery-subsystem@",
    "maildelivery@",
    "bounce@",
    "bounces@",
)

_OOO_SUBJECT_RE = re.compile(
    r"\b(automatic reply|auto[- ]?reply|autoreply|out of office|away from (?:the )?office|"
    r"ooo:|vacation auto|absence notice)\b",
    re.IGNORECASE,
)
_OOO_BODY_STRONG_RE = re.compile(
    r"\b(i am currently out of (?:the )?office|out of the office until|"
    r"this is an automatic reply|auto[- ]?generated response|"
    r"on annual leave|on maternity leave|on paternity leave|"
    r"limited access to email|will respond (?:upon|when) my return)\b",
    re.IGNORECASE,
)
_HUMAN_CONTEXT_RE = re.compile(
    r"\b(i was out of (?:the )?office|sorry i was away|let'?s schedule|"
    r"available for an interview|attached is|thank you for applying)\b",
    re.IGNORECASE,
)


class _PlainTextHTMLParser(HTMLParser):
    """Strip HTML tags, scripts, styles, and decode entities safely into plain text."""

    _BLOCK_TAGS = frozenset({"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote"})
    _SKIP_TAGS = frozenset({"script", "style", "head", "noscript"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        low = tag.lower()
        if low in self._SKIP_TAGS:
            self._skip_depth += 1
        elif self._skip_depth == 0 and low in self._BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower()
        if low in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif self._skip_depth == 0 and low in self._BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and data:
            self._chunks.append(data)

    def get_text(self) -> str:
        raw = html.unescape("".join(self._chunks))
        lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw.splitlines()]
        cleaned: list[str] = []
        for ln in lines:
            if ln or (cleaned and cleaned[-1] != ""):
                cleaned.append(ln)
        return "\n".join(cleaned).strip()


def html_to_plain_text(raw_html: str) -> str:
    parser = _PlainTextHTMLParser()
    parser.feed(raw_html or "")
    parser.close()
    return parser.get_text()


def _decode_header(raw) -> str:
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
    except (ValueError, TypeError, LookupError):
        return str(raw)


def _extract_ids(raw: str) -> list[str]:
    if not raw:
        return []
    found = [m.strip().strip("<>").strip() for m in re.findall(r"<[^>]+>", raw)]
    if not found and raw.strip():
        found = [raw.strip().strip("<>").strip()]
    return found


def _snippet(text: str, length: int = 140) -> str:
    t = (text or "").strip()
    t = re.sub(r"\s+", " ", t)
    return t[:length] + ("…" if len(t) > length else "")


def _body_text(msg) -> str:
    try:
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == "text/plain" and not part.get_filename():
                    payload = part.get_payload(decode=True)
                    if payload:
                        charset = part.get_content_charset() or "utf-8"
                        return payload.decode(charset, errors="replace")
            for part in msg.walk():
                if part.get_content_type() == "text/html" and not part.get_filename():
                    payload = part.get_payload(decode=True)
                    if payload:
                        charset = part.get_content_charset() or "utf-8"
                        return html_to_plain_text(payload.decode(charset, errors="replace"))
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                charset = msg.get_content_charset() or "utf-8"
                decoded = payload.decode(charset, errors="replace")
                if msg.get_content_type() == "text/html":
                    return html_to_plain_text(decoded)
                return decoded
    except (ValueError, TypeError, LookupError) as exc:
        _LOG.debug("Body decode skipped: %s", type(exc).__name__)
    return ""


def _is_recognized_daemon_sender(sender_email: str, from_header: str = "") -> bool:
    s = (sender_email or "").strip().lower()
    if s in ("", "<>"):
        return True
    if any(s.startswith(pref) for pref in _DAEMON_PREFIXES):
        return True
    return (
        "mailer-daemon" in s
        or "postmaster@" in s
        or "mail delivery subsystem" in (from_header or "").lower()
    )


def _extract_dsn_parts(msg) -> tuple[bool, str, str, str, str]:
    """
    Inspect MIME parts for `message/delivery-status` or `multipart/report`.
    Returns `(has_dsn_part, action, status_code, final_recipient, diagnostic)`.
    """
    has_dsn = False
    ct_root = (msg.get_content_type() or "").lower()
    if ct_root == "multipart/report" and "delivery-status" in (msg.get("Content-Type", "") or "").lower():
        has_dsn = True

    dsn_texts: list[str] = []
    if msg.is_multipart():
        for part in msg.walk():
            if (part.get_content_type() or "").lower() == "message/delivery-status":
                has_dsn = True
                raw_part = part.get_payload(decode=True)
                if raw_part:
                    dsn_texts.append(raw_part.decode("utf-8", errors="replace"))
                else:
                    sub = part.get_payload()
                    if isinstance(sub, list):
                        dsn_texts.extend(str(p) for p in sub)
                    elif sub:
                        dsn_texts.append(str(sub))

    combined = "\n".join(dsn_texts)
    action = ""
    status_code = ""
    final_recp = ""
    diag = ""
    if combined:
        m_act = re.search(r"^\s*Action:\s*([A-Za-z-]+)", combined, re.IGNORECASE | re.MULTILINE)
        if m_act:
            action = m_act.group(1).strip().lower()
        m_st = re.search(r"^\s*Status:\s*(\d+\.\d+\.\d+)", combined, re.IGNORECASE | re.MULTILINE)
        if m_st:
            status_code = m_st.group(1).strip()
        m_rcp = re.search(r"^\s*(?:Final|Original)-Recipient:\s*(?:rfc822;)?\s*([\w.+-]+@[\w.-]+)", combined, re.IGNORECASE | re.MULTILINE)
        if m_rcp:
            final_recp = m_rcp.group(1).strip().lower()
        m_diag = re.search(r"^\s*Diagnostic-Code:\s*(?:smtp;)?\s*([^\r\n]+)", combined, re.IGNORECASE | re.MULTILINE)
        if m_diag:
            diag = m_diag.group(1).strip()

    return has_dsn, action, status_code, final_recp, diag


def classify_bounce_or_delay(
    msg,
    sender_email: str,
    subject: str,
    body: str,
    from_header: str = "",
    known_recipient_fn: Callable[[str], bool] | None = None,
) -> dict | None:
    """
    Strictly distinguish permanent bounces (`5xx` / `Action: failed`), temporary
    delays (`4xx` / `Action: delayed`), and ordinary HR/unrelated messages (`None`).
    """
    if not _is_recognized_daemon_sender(sender_email, from_header):
        return None

    has_dsn, action, status_code, dsn_recp, diag = _extract_dsn_parts(msg)

    # Identify failed recipient from explicit headers or DSN fields only (no blind body scan without DSN)
    failed_recipient = dsn_recp
    if not failed_recipient:
        failed_hdr = _decode_header(msg.get("X-Failed-Recipients", ""))
        if failed_hdr:
            m = re.search(r"[\w.+-]+@[\w.-]+", failed_hdr)
            if m:
                failed_recipient = m.group(0).lower()

    if not failed_recipient and body:
        m = re.search(r"(?:Final|Original)-Recipient:\s*(?:rfc822;)?\s*([\w.+-]+@[\w.-]+)", body, re.IGNORECASE)
        if m:
            failed_recipient = m.group(1).lower()

    if not failed_recipient and has_dsn and body and known_recipient_fn:
        for em in set(re.findall(r"[\w.+-]+@[\w.-]+", body)):
            low = em.lower()
            if not _is_recognized_daemon_sender(low) and known_recipient_fn(low):
                failed_recipient = low
                break

    if not failed_recipient:
        return None

    # Require machine-readable evidence of failure or delay
    smtp_5xx = re.search(r"\b(5\d{2}\s+5\.\d+\.\d+[^\r\n]*|55[0-4]\s+[^\r\n]+)", body or "")
    smtp_4xx = re.search(r"\b(4\d{2}\s+4\.\d+\.\d+[^\r\n]*|4[25]\d\s+[^\r\n]+)", body or "")
    body_action = ""
    m_bact = re.search(r"^\s*Action:\s*([A-Za-z-]+)", body or "", re.IGNORECASE | re.MULTILINE)
    if m_bact:
        body_action = m_bact.group(1).strip().lower()
    eff_action = action or body_action

    is_delay = (
        eff_action == "delayed"
        or status_code.startswith("4.")
        or (smtp_4xx is not None and not (eff_action == "failed" or status_code.startswith("5.") or smtp_5xx))
    )
    is_perm_fail = (
        eff_action == "failed"
        or status_code.startswith("5.")
        or smtp_5xx is not None
    )

    if not (has_dsn or eff_action or status_code or smtp_5xx or smtp_4xx):
        return None

    if is_delay and not is_perm_fail:
        reason = diag or (smtp_4xx.group(1).strip() if smtp_4xx else f"Temporary delivery delay ({status_code or '4xx'})")
        return {"kind": "delay", "recipient": failed_recipient, "reason": reason}

    if is_perm_fail:
        reason = diag or (smtp_5xx.group(1).strip() if smtp_5xx else f"Permanent delivery failure ({status_code or '5xx'})")
        return {"kind": "bounce", "recipient": failed_recipient, "reason": reason}

    return None


def classify_auto_reply(msg, subject: str, body: str) -> tuple[bool, str]:
    """
    Detect Out-of-Office / automated replies using standard headers and careful text checks.
    Returns `(is_auto_reply, reason)`.
    """
    auto_sub = _decode_header(msg.get("Auto-Submitted", "")).strip().lower()
    if auto_sub and auto_sub != "no":
        return True, f"Auto-Submitted: {auto_sub}"

    for hdr in ("X-Autoreply", "X-Autorespond"):
        val = _decode_header(msg.get(hdr, "")).strip().lower()
        if val in ("yes", "true", "1"):
            return True, f"{hdr}: {val}"

    prec = _decode_header(msg.get("Precedence", "")).strip().lower()
    if prec in ("auto_reply", "auto-reply"):
        return True, f"Precedence: {prec}"

    suppress = _decode_header(msg.get("X-Auto-Response-Suppress", "")).strip().lower()
    if suppress and ("oof" in suppress or "all" in suppress) and _OOO_SUBJECT_RE.search(subject or ""):
        return True, "X-Auto-Response-Suppress + OOO subject"

    # Without automated headers, avoid false positives on human replies mentioning past absence
    if _HUMAN_CONTEXT_RE.search(body or ""):
        return False, ""

    if _OOO_SUBJECT_RE.search(subject or "") and (_OOO_BODY_STRONG_RE.search(body or "") or prec in ("bulk", "junk")):
        return True, "Automatic reply subject and OOO body"

    if _OOO_BODY_STRONG_RE.search(body or ""):
        return True, "Explicit OOO auto-reply notice"

    return False, ""


def discover_spam_folders(client: IMAPClient) -> list[str]:
    """Discover Spam/Junk folders from IMAP `LIST` attributes and common names."""
    found: list[str] = []
    try:
        folders = client.list_folders()
    except (OSError, ValueError):
        return found

    for flags, _delim, name in folders:
        folder_name = name.decode("utf-8", errors="replace") if isinstance(name, bytes) else str(name)
        flag_strs = {
            (f.decode("utf-8", errors="ignore") if isinstance(f, bytes) else str(f)).lower()
            for f in (flags or ())
        }
        low = folder_name.lower()
        if (
            any(attr in flag_strs for attr in ("\\junk", "\\spam"))
            or any(kw in low for kw in ("spam", "junk", "bulk mail"))
        ) and folder_name not in found:
            found.append(folder_name)
    return found


class ImapIdleWorker(QThread):
    reply_found = Signal(dict)
    auto_reply_found = Signal(dict)
    bounce_found = Signal(dict)
    delay_found = Signal(dict)
    review_found = Signal(dict)
    status_changed = Signal(bool)
    sync_state_changed = Signal(str, str)  # "live" | "offline" | "paused" | "auth_error"
    folders_discovered = Signal(list)
    sync_done = Signal(int)
    error = Signal(str)

    def __init__(
        self,
        email_addr: str,
        app_password: str,
        scan_spam: bool = False,
        spam_folder: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self.email_addr = email_addr.strip()
        self.app_password = app_password.strip()
        self.scan_spam = bool(scan_spam)
        self.spam_folder = (spam_folder or "").strip()
        self._running = True
        self._paused = False
        self._wake_event = threading.Event()
        self._folder_uidnext: dict[str, int] = {}

    def set_spam_config(self, scan_spam: bool, spam_folder: str = "") -> None:
        self.scan_spam = bool(scan_spam)
        self.spam_folder = (spam_folder or "").strip()

    def set_paused(self, paused: bool) -> None:
        self._paused = bool(paused)
        self.sync_state_changed.emit("paused" if self._paused else "live", "Sync paused" if self._paused else "Resuming sync…")
        self._wake_event.set()

    def trigger_sync(self):
        self._wake_event.set()

    def stop(self):
        self._running = False
        self._wake_event.set()

    def _connect(self) -> IMAPClient | None:
        try:
            client = IMAPClient("imap.gmail.com", ssl=True, timeout=10)
            client.login(self.email_addr, self.app_password)
            client.select_folder("INBOX", readonly=True)
            spam_list = discover_spam_folders(client)
            if spam_list:
                self.folders_discovered.emit(spam_list)
            self.status_changed.emit(True)
            self.sync_state_changed.emit("paused" if self._paused else "live", "Connected")
            return client
        except (OSError, TimeoutError, ValueError) as exc:
            self.status_changed.emit(False)
            self.sync_state_changed.emit("offline", f"Offline ({type(exc).__name__})")
            self.error.emit(f"IMAP connection error: {type(exc).__name__}")
            return None
        except Exception as exc:  # noqa: BLE001 - imapclient raises custom IMAPError subclasses
            self.status_changed.emit(False)
            msg = str(exc)
            state = "auth_error" if ("auth" in msg.lower() or "credentials" in msg.lower()) else "offline"
            self.sync_state_changed.emit(state, msg)
            self.error.emit(f"IMAP login error: {exc}")
            return None

    def _fetch_full_message(self, client: IMAPClient, uid: int):
        try:
            raw_full = client.fetch([uid], ["RFC822"])
            if raw_full and uid in raw_full and b"RFC822" in raw_full[uid]:
                return email_lib.message_from_bytes(raw_full[uid][b"RFC822"])
        except (OSError, ValueError, KeyError) as exc:
            _LOG.debug("Full message fetch skipped: %s", type(exc).__name__)
        return None

    def _process_header_data(self, client: IMAPClient, uid: int, header_bytes: bytes, folder: str = "INBOX") -> dict | None:
        """Parse headers in memory and fetch full body only when candidate/daemon."""
        if not self._running or not header_bytes:
            return None

        try:
            msg = email_lib.message_from_bytes(header_bytes)
        except (ValueError, TypeError):
            return None

        message_id = _decode_header(msg.get("Message-ID", ""))
        if db.message_exists(message_id):
            return None

        in_reply_to = _decode_header(msg.get("In-Reply-To", ""))
        references = _decode_header(msg.get("References", ""))
        subject = _decode_header(msg.get("Subject", ""))
        from_header = _decode_header(msg.get("From", ""))
        date_str = _decode_header(msg.get("Date", ""))

        from_match = re.search(r"[\w.+-]+@[\w.-]+", from_header)
        sender_email = from_match.group(0).lower() if from_match else from_header.lower()

        try:
            parsed_dt = email.utils.parsedate_to_datetime(date_str)
            ts = parsed_dt.strftime(db.TS_FORMAT)
        except (ValueError, TypeError, OverflowError):
            ts = db.now_str()

        # 1. Potential bounce / delay notice from recognized daemon sender
        if _is_recognized_daemon_sender(sender_email, from_header):
            full_msg = self._fetch_full_message(client, uid) or msg
            body = _body_text(full_msg)
            dsn_result = classify_bounce_or_delay(
                full_msg,
                sender_email=sender_email,
                subject=subject,
                body=body,
                from_header=from_header,
                known_recipient_fn=db.is_self_test_recipient,
            )
            if dsn_result:
                if dsn_result["kind"] == "bounce":
                    updated = db.record_bounce(
                        recipient_email=dsn_result["recipient"],
                        bounce_reason=dsn_result["reason"],
                        raw_message_id=message_id,
                        subject=subject,
                        body=body,
                    )
                    if updated:
                        self.bounce_found.emit(updated)
                        return updated
                elif dsn_result["kind"] == "delay":
                    updated = db.record_delay(
                        recipient_email=dsn_result["recipient"],
                        delay_reason=dsn_result["reason"],
                        raw_message_id=message_id,
                        subject=subject,
                        body=body,
                    )
                    if updated:
                        self.delay_found.emit(updated)
                        return updated
            return None

        # Skip own outbound copy unless testing self-send
        if sender_email == self.email_addr.lower() and not db.is_self_test_recipient(self.email_addr):
            return None

        # 2. Match incoming reply strictly
        ref_ids = _extract_ids(in_reply_to) + _extract_ids(references)
        mail_id, match_status, match_reason, candidate_id = db.match_incoming_email(
            sender=sender_email,
            subject=subject,
            ref_ids=ref_ids,
            message_ts=ts,
        )

        if match_status == "none":
            return None

        # Fetch full body only after match or ambiguous review candidate
        full_msg = self._fetch_full_message(client, uid) or msg
        body = _body_text(full_msg)
        clean_b, _ = db.split_reply_and_quoted(body)
        snip = _snippet(clean_b or body)

        if match_status == "review":
            rev_id = db.add_needs_review(
                message_id=message_id,
                sender=sender_email,
                subject=subject,
                body=body,
                snippet=snip,
                ts=ts,
                candidate_mail_id=candidate_id,
                reason=match_reason,
                folder=folder,
            )
            self.review_found.emit({"id": rev_id, "sender": sender_email, "subject": subject, "reason": match_reason})
            return None

        # 3. Classify OOO / Automated Reply separately from human HR Reply
        is_ooo, _ooo_reason = classify_auto_reply(full_msg, subject, body)
        if is_ooo:
            updated_row = db.record_auto_reply(mail_id, message_id, sender_email, subject, body, ts, snip, folder=folder)
            if updated_row:
                self.auto_reply_found.emit(updated_row)
            return updated_row

        updated_row = db.record_reply(mail_id, message_id, sender_email, subject, body, ts, snip, folder=folder)
        if updated_row:
            self.reply_found.emit(updated_row)
        return updated_row

    def _scan_uids(self, client: IMAPClient, uids: list, folder: str = "INBOX") -> int:
        if not self._running or not uids:
            return 0

        found_count = 0
        try:
            batch = client.fetch(uids, [
                (
                    "BODY.PEEK[HEADER.FIELDS (MESSAGE-ID IN-REPLY-TO REFERENCES SUBJECT FROM DATE "
                    "X-FAILED-RECIPIENTS AUTO-SUBMITTED X-AUTOREPLY X-AUTORESPOND PRECEDENCE "
                    "X-AUTO-RESPONSE-SUPPRESS CONTENT-TYPE)]"
                )
            ])

            for uid in uids:
                if not self._running:
                    break
                if uid not in batch:
                    continue

                item_data = batch[uid]
                hdr_bytes = b""
                for k, v in item_data.items():
                    if b"HEADER" in k:
                        hdr_bytes = v
                        break

                if hdr_bytes:
                    row = self._process_header_data(client, uid, hdr_bytes, folder=folder)
                    if row:
                        found_count += 1

        except (OSError, ValueError, KeyError) as exc:
            self.error.emit(f"Scan warning: {exc}")

        return found_count

    def sync_folder_incremental(self, client: IMAPClient, folder: str = "INBOX", batch_size: int = BATCH_SIZE) -> int:
        """
        Incrementally sync `folder` using persisted `UIDVALIDITY` and `last_uid`.
        - Detects `UIDVALIDITY` changes and resets `last_uid` for a safe resync.
        - Processes messages in bounded batches and persists progress after each batch.
        """
        if not self._running:
            return 0
        total_found = 0
        try:
            select_info = client.select_folder(folder, readonly=True) or {}
            folder_stat = client.folder_status(folder, ["UIDVALIDITY", "UIDNEXT"]) or {}
            cur_uv = int(folder_stat.get(b"UIDVALIDITY") or select_info.get(b"UIDVALIDITY") or 0)
            cur_uidnext = int(folder_stat.get(b"UIDNEXT") or select_info.get(b"UIDNEXT") or 0)

            saved_uv, saved_last_uid = db.get_sync_state(folder)
            if saved_uv and cur_uv and saved_uv != cur_uv:
                _LOG.info("IMAP UIDVALIDITY changed for %s (%s -> %s); triggering resync.", folder, saved_uv, cur_uv)
                saved_last_uid = 0

            if saved_last_uid > 0:
                target_uids = [int(u) for u in client.search(["UID", f"{saved_last_uid + 1}:*"]) if int(u) > saved_last_uid]
            else:
                all_uids = [int(u) for u in client.search(["ALL"])]
                target_uids = all_uids[-200:] if len(all_uids) > 200 else all_uids

            target_uids.sort()
            for start in range(0, len(target_uids), batch_size):
                if not self._running:
                    break
                chunk = target_uids[start:start + batch_size]
                total_found += self._scan_uids(client, chunk, folder=folder)
                if cur_uv:
                    db.save_sync_state(folder, cur_uv, max(chunk))

            if not target_uids and cur_uv and saved_last_uid == 0:
                db.save_sync_state(folder, cur_uv, max(0, cur_uidnext - 1))

            self._folder_uidnext[folder] = cur_uidnext
        except (OSError, ValueError, KeyError) as exc:
            self.error.emit(f"Sync warning ({folder}): {exc}")
        return total_found

    def _sync_active_folders(self, client: IMAPClient) -> int:
        found = self.sync_folder_incremental(client, "INBOX")
        if self.scan_spam and self.spam_folder and self._running:
            found += self.sync_folder_incremental(client, self.spam_folder)
            try:
                client.select_folder("INBOX", readonly=True)
            except (OSError, ValueError):
                pass
        return found

    def run(self):
        client = None

        try:
            backoff = BASE_RECONNECT_WAIT
            while self._running:
                client = self._connect()
                if client:
                    break
                jitter = random.uniform(0.0, 1.5)
                if self._wake_event.wait(timeout=min(MAX_RECONNECT_WAIT, backoff + jitter)):
                    self._wake_event.clear()
                backoff = min(MAX_RECONNECT_WAIT, backoff * 2)

            if not self._running or client is None:
                return

            initial_found = self._sync_active_folders(client)
            self.sync_done.emit(initial_found)

            backoff = BASE_RECONNECT_WAIT
            while self._running:
                woken = self._wake_event.wait(timeout=PULSE_INTERVAL)
                self._wake_event.clear()

                if not self._running:
                    break
                if self._paused:
                    continue

                try:
                    if woken:
                        found = self._sync_active_folders(client)
                        self.sync_done.emit(found)
                        continue

                    client.noop()
                    status = client.folder_status("INBOX", ["UIDNEXT", "UIDVALIDITY"])
                    cur_uidnext = int(status.get(b"UIDNEXT", 0) or 0)
                    cur_uv = int(status.get(b"UIDVALIDITY", 0) or 0)
                    saved_uv, _ = db.get_sync_state("INBOX")
                    prev_uidnext = self._folder_uidnext.get("INBOX", 0)

                    if (saved_uv and cur_uv and saved_uv != cur_uv) or (cur_uidnext > prev_uidnext > 0):
                        self._sync_active_folders(client)
                    elif prev_uidnext == 0:
                        self._folder_uidnext["INBOX"] = cur_uidnext
                    backoff = BASE_RECONNECT_WAIT

                except Exception as exc:  # noqa: BLE001 - network/IMAP connection errors
                    if not self._running:
                        break

                    self.status_changed.emit(False)
                    self.sync_state_changed.emit("offline", f"Offline ({type(exc).__name__}) — retrying…")
                    self.error.emit(f"Connection dropped ({type(exc).__name__}). Reconnecting…")

                    try:
                        client.logout()
                    except OSError:
                        pass
                    client = None

                    while self._running:
                        wait_s = min(MAX_RECONNECT_WAIT, backoff + random.uniform(0.0, 1.5))
                        if self._wake_event.wait(timeout=wait_s):
                            self._wake_event.clear()
                        if not self._running:
                            return
                        client = self._connect()
                        if client:
                            backoff = BASE_RECONNECT_WAIT
                            self._sync_active_folders(client)
                            break
                        backoff = min(MAX_RECONNECT_WAIT, backoff * 2)

        except Exception:  # noqa: BLE001 - worker safety net
            traceback.print_exc()
        finally:
            if client:
                try:
                    client.logout()
                except OSError:
                    pass
            self.status_changed.emit(False)
