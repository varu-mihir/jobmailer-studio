import filecmp
import re
import shutil
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

DB_PATH = BASE_DIR / "jobmailer.db"
RESUME_DIR = BASE_DIR / "resumes"
ENV_PATH = BASE_DIR / ".env"
TS_FORMAT = "%Y-%m-%d %H:%M:%S"

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    subject TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    footer TEXT NOT NULL DEFAULT '',
    resume TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS sent_mails (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    hr_name TEXT NOT NULL DEFAULT '',
    company TEXT NOT NULL DEFAULT '',
    profile_id INTEGER REFERENCES profiles(id) ON DELETE SET NULL,
    profile_name TEXT NOT NULL DEFAULT '',
    subject TEXT NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    attachment TEXT NOT NULL DEFAULT '',
    sent_at TEXT NOT NULL,
    pinned INTEGER NOT NULL DEFAULT 0,
    replied INTEGER NOT NULL DEFAULT 0,
    reply_at TEXT NOT NULL DEFAULT '',
    reply_snippet TEXT NOT NULL DEFAULT '',
    checked INTEGER NOT NULL DEFAULT 0,
    is_read INTEGER NOT NULL DEFAULT 0,
    unread_count INTEGER NOT NULL DEFAULT 0,
    last_direction TEXT NOT NULL DEFAULT 'out',
    followup_count INTEGER NOT NULL DEFAULT 0,
    reply_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'Sent',
    bounce_reason TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mail_id INTEGER NOT NULL REFERENCES sent_mails(id) ON DELETE CASCADE,
    direction TEXT NOT NULL,
    kind TEXT NOT NULL,
    message_id TEXT NOT NULL DEFAULT '',
    sender TEXT NOT NULL DEFAULT '',
    subject TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    ts TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_mid ON messages(lower(message_id));
CREATE INDEX IF NOT EXISTS idx_messages_mail ON messages(mail_id);
CREATE INDEX IF NOT EXISTS idx_sent_recipient ON sent_mails(lower(recipient));
"""


def split_reply_and_quoted(text: str) -> tuple[str, str]:
    """
    Separates the clean newly received message body from the quoted previous email history.
    Detects patterns like:
    - 'On Mon, Nov 30... wrote:'
    - '-----Original Message-----'
    - 'From: ... Sent: ...'
    - Lines starting with '>'
    """
    raw = (text or "").strip()
    if not raw:
        return "", ""

    quote_patterns = [
        r"((?:\r?\n\s*|\s+)On\s+[A-Za-z]+,\s+[\s\S]+?wrote:\s*)",
        r"(\r?\n\s*-+\s*Original Message\s*-+)",
        r"(\r?\n\s*From:\s+[\s\S]+?Sent:\s+)",
        r"(\r?\n\s*_{8,})",
        r"(\r?\n\s*Begin forwarded message:)",
        r"(\r?\n\s*20\d\d[/-]\d\d[/-]\d\d[\s\S]+?<[\w.+-]+@[\w.-]+>:\s*)",
    ]

    clean_reply = raw
    quoted = ""

    for pat in quote_patterns:
        m = re.search(pat, clean_reply, re.IGNORECASE)
        if m:
            quoted = clean_reply[m.start():].strip()
            clean_reply = clean_reply[:m.start()].strip()
            break

    lines = clean_reply.splitlines()
    pure_lines = []
    quoted_lines = []
    found_quote = False
    for line in lines:
        if line.strip().startswith(">"):
            found_quote = True
            quoted_lines.append(line)
        elif found_quote:
            quoted_lines.append(line)
        else:
            pure_lines.append(line)

    if found_quote:
        clean_reply = "\n".join(pure_lines).strip()
        quoted = ("\n".join(quoted_lines) + "\n" + quoted).strip()

    if not clean_reply and quoted:
        clean_reply = quoted
        quoted = ""

    return clean_reply, quoted


@contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    RESUME_DIR.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)

        # Schema migrations check
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(sent_mails)").fetchall()]
        if "checked" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN checked INTEGER NOT NULL DEFAULT 0")
        if "is_read" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN is_read INTEGER NOT NULL DEFAULT 0")
            conn.execute("UPDATE sent_mails SET is_read = 1 WHERE replied = 1 AND checked = 1")
        if "status" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN status TEXT NOT NULL DEFAULT 'Sent'")
            conn.execute("UPDATE sent_mails SET status = 'Replied' WHERE replied = 1")
        if "bounce_reason" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN bounce_reason TEXT NOT NULL DEFAULT ''")
        if "unread_count" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN unread_count INTEGER NOT NULL DEFAULT 0")
            conn.execute("UPDATE sent_mails SET unread_count = 1 WHERE replied = 1 AND is_read = 0")
        need_turn_backfill = False
        if "last_direction" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN last_direction TEXT NOT NULL DEFAULT 'out'")
            need_turn_backfill = True
        if "followup_count" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN followup_count INTEGER NOT NULL DEFAULT 0")
            need_turn_backfill = True
        if "reply_count" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN reply_count INTEGER NOT NULL DEFAULT 0")
            need_turn_backfill = True
        if need_turn_backfill:
            conn.execute(
                "UPDATE sent_mails SET "
                "reply_count = (SELECT COUNT(*) FROM messages m WHERE m.mail_id = sent_mails.id AND m.direction='in' AND m.kind='reply'), "
                "followup_count = (SELECT COUNT(*) FROM messages m WHERE m.mail_id = sent_mails.id AND m.direction='out' AND m.kind='followup'), "
                "last_direction = COALESCE("
                "  (SELECT m.direction FROM messages m WHERE m.mail_id = sent_mails.id ORDER BY m.ts DESC, m.id DESC LIMIT 1), "
                "  CASE WHEN replied=1 THEN 'in' ELSE 'out' END"
                ")"
            )

        prof_cols = [row["name"] for row in conn.execute("PRAGMA table_info(profiles)").fetchall()]
        if "footer" not in prof_cols:
            conn.execute("ALTER TABLE profiles ADD COLUMN footer TEXT NOT NULL DEFAULT ''")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_sent_status ON sent_mails(status)")


def now_str():
    return datetime.now().strftime(TS_FORMAT)


def get_cooldown_days(default: int = 15) -> int:
    """Read DUPLICATE_COOLDOWN_DAYS from .env (falling back to default)."""
    if ENV_PATH.is_file():
        try:
            with open(ENV_PATH, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line.startswith("DUPLICATE_COOLDOWN_DAYS="):
                        val = int(line.partition("=")[2].strip().strip("'\""))
                        return max(1, min(90, val))
        except Exception:
            pass
    return default


def _snippet(text, length=140):
    text = (text or "").strip()
    text = re.sub(r"\s+", " ", text)
    return text[:length] + ("…" if len(text) > length else "")


def normalize_id(value):
    return (value or "").strip().strip("<>").strip()


def normalize_subject(value):
    text = value or ""
    while True:
        stripped = re.sub(
            r"^\s*(\[.*?\]|\(.*?\)|\b(re|fwd?|aw|fw|sv|vs|automatic reply|auto-reply|accepted|declined)\b)\s*[:;\-]\s*",
            "",
            text,
            flags=re.IGNORECASE,
        )
        if stripped == text:
            break
        text = stripped
    text = re.sub(r"^\s*\[(external|external email|spam)\]\s*", "", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip().lower()


def _rows(cursor):
    return [dict(row) for row in cursor.fetchall()]


def _row(cursor):
    row = cursor.fetchone()
    return dict(row) if row else None


def save_resume(source):
    RESUME_DIR.mkdir(parents=True, exist_ok=True)
    source = Path(source)
    target = RESUME_DIR / source.name
    counter = 1
    while target.exists():
        if filecmp.cmp(source, target, shallow=False):
            return target.name
        target = RESUME_DIR / f"{source.stem}_{counter}{source.suffix}"
        counter += 1
    shutil.copy2(source, target)
    return target.name


def list_profiles():
    with connect() as conn:
        return _rows(conn.execute("SELECT * FROM profiles ORDER BY lower(name)"))


def get_profile(profile_id):
    with connect() as conn:
        return _row(conn.execute("SELECT * FROM profiles WHERE id=?", (profile_id,)))


def save_profile(profile_id, name, subject, body, resume, footer=""):
    with connect() as conn:
        if profile_id:
            conn.execute(
                "UPDATE profiles SET name=?, subject=?, body=?, resume=?, footer=? WHERE id=?",
                (name, subject, body, resume, footer, profile_id),
            )
            conn.execute("UPDATE sent_mails SET profile_name=? WHERE profile_id=?", (name, profile_id))
            return profile_id
        cursor = conn.execute(
            "INSERT INTO profiles (name, subject, body, resume, footer) VALUES (?, ?, ?, ?, ?)",
            (name, subject, body, resume, footer),
        )
        return cursor.lastrowid


def delete_profile(profile_id):
    with connect() as conn:
        conn.execute("DELETE FROM profiles WHERE id=?", (profile_id,))


def add_message(mail_id, direction, kind, message_id, sender, subject, body, ts):
    with connect() as conn:
        conn.execute(
            "INSERT INTO messages (mail_id, direction, kind, message_id, sender, subject, body, ts) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (mail_id, direction, kind, normalize_id(message_id), sender, subject, body, ts),
        )
        if direction == "out" and kind == "followup":
            conn.execute(
                "UPDATE sent_mails SET last_direction='out', "
                "followup_count=COALESCE(followup_count, 0) + 1, "
                "is_read=1, unread_count=0 WHERE id=?",
                (mail_id,),
            )


def add_sent_mail(recipient, hr_name, company, profile_id, profile_name, subject, body, message_id, attachment, sender):
    sent_at = now_str()
    with connect() as conn:
        cursor = conn.execute(
            "INSERT INTO sent_mails (recipient, hr_name, company, profile_id, profile_name, subject, body, "
            "attachment, sent_at, status, is_read, last_direction, followup_count, reply_count) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Sent', 1, 'out', 0, 0)",
            (recipient, hr_name, company, profile_id, profile_name, subject, body, attachment, sent_at),
        )
        mail_id = cursor.lastrowid
        conn.execute(
            "INSERT INTO messages (mail_id, direction, kind, message_id, sender, subject, body, ts) "
            "VALUES (?, 'out', 'application', ?, ?, ?, ?, ?)",
            (mail_id, normalize_id(message_id), sender, subject, body, sent_at),
        )
    return mail_id


def check_duplicate(recipient, profile_id=None, cooldown_days=15):
    """
    Check if recipient has already received an email:
    1. For the same profile (exact match).
    2. Within cooldown_days (cooldown period guard).
    Returns: (is_duplicate: bool, reason: str, prev_mail: dict | None)
    """
    clean_recp = (recipient or "").strip().lower()
    if not clean_recp:
        return False, "", None

    with connect() as conn:
        rows = _rows(conn.execute(
            "SELECT * FROM sent_mails WHERE lower(recipient)=? ORDER BY sent_at DESC, id DESC",
            (clean_recp,)
        ))

    if not rows:
        return False, "", None

    now = datetime.now()
    for row in rows:
        # Check same profile
        if profile_id is not None and row.get("profile_id") == profile_id:
            return True, f"Already applied for this profile ('{row.get('profile_name')}') on {row.get('sent_at')[:10]}", row

        # Check cooldown window
        sent_str = row.get("sent_at", "")
        if sent_str:
            try:
                sent_dt = datetime.strptime(sent_str, TS_FORMAT)
                days_ago = (now - sent_dt).days
                if days_ago < cooldown_days:
                    return True, f"Contacted {days_ago} day{'s' if days_ago != 1 else ''} ago on {sent_str[:10]} (cooldown: {cooldown_days} days)", row
            except Exception:
                pass

    return False, "", None


def message_exists(message_id):
    norm_id = normalize_id(message_id)
    if not norm_id:
        return False
    with connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM messages WHERE lower(message_id)=? LIMIT 1", (norm_id.lower(),)
        ).fetchone()
    return row is not None


def find_mail_by_message_ids(message_ids):
    ids = [normalize_id(i).lower() for i in message_ids if normalize_id(i)]
    if not ids:
        return None
    marks = ",".join("?" * len(ids))
    with connect() as conn:
        row = conn.execute(
            f"SELECT mail_id FROM messages WHERE lower(message_id) IN ({marks}) ORDER BY ts DESC, id DESC LIMIT 1",
            ids,
        ).fetchone()
        if row:
            return row["mail_id"]

        for single_id in ids:
            base_id = single_id.split("@")[0] if "@" in single_id else single_id
            if len(base_id) >= 6:
                partial_row = conn.execute(
                    "SELECT mail_id FROM messages WHERE lower(message_id) LIKE ? ORDER BY ts DESC, id DESC LIMIT 1",
                    (f"%{base_id}%",),
                ).fetchone()
                if partial_row:
                    return partial_row["mail_id"]
    return None


def find_mail_by_subject(sender, subject):
    wanted = normalize_subject(subject)
    if not wanted:
        return None
    with connect() as conn:
        # Priority 1: Exact sender email matches recipient
        if sender:
            rows = conn.execute(
                "SELECT id, subject, recipient FROM sent_mails WHERE lower(recipient)=? ORDER BY sent_at DESC, id DESC",
                (sender.lower(),),
            ).fetchall()
            for row in rows:
                norm_sent = normalize_subject(row["subject"])
                if norm_sent == wanted or (norm_sent and norm_sent in wanted) or (wanted and wanted in norm_sent):
                    return row["id"]

        # Priority 2: Same corporate domain
        if sender and "@" in sender:
            domain = sender.split("@")[-1].lower()
            if domain not in ("gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com", "protonmail.com"):
                rows = conn.execute(
                    "SELECT id, subject, recipient FROM sent_mails WHERE lower(recipient) LIKE ? ORDER BY sent_at DESC, id DESC",
                    (f"%@{domain}",),
                ).fetchall()
                for row in rows:
                    norm_sent = normalize_subject(row["subject"])
                    if norm_sent == wanted or (norm_sent and norm_sent in wanted) or (wanted and wanted in norm_sent):
                        return row["id"]

        # Priority 3: Match subject on any sent mail (most recent first)
        rows = conn.execute(
            "SELECT id, subject, recipient FROM sent_mails ORDER BY sent_at DESC, id DESC LIMIT 50"
        ).fetchall()
        for row in rows:
            norm_sent = normalize_subject(row["subject"])
            if norm_sent and (norm_sent == wanted or (len(norm_sent) >= 8 and (norm_sent in wanted or wanted in norm_sent))):
                return row["id"]

    return None


def is_self_test_recipient(email_addr):
    if not email_addr:
        return False
    with connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM sent_mails WHERE lower(recipient)=? LIMIT 1", (email_addr.lower(),)
        ).fetchone()
    return row is not None


def record_reply(mail_id, message_id, sender, subject, body, ts, snippet):
    clean_body, _ = split_reply_and_quoted(body)
    clean_snip = clean_body[:140].replace("\n", " ").strip() if clean_body else snippet
    with connect() as conn:
        conn.execute(
            "INSERT INTO messages (mail_id, direction, kind, message_id, sender, subject, body, ts) "
            "VALUES (?, 'in', 'reply', ?, ?, ?, ?, ?)",
            (mail_id, normalize_id(message_id), sender, subject, body, ts),
        )
        conn.execute(
            "UPDATE sent_mails "
            "SET replied=1, status='Replied', last_direction='in', is_read=0, "
            "reply_count = COALESCE(reply_count, 0) + 1, "
            "unread_count = CASE WHEN is_read=1 THEN 1 ELSE COALESCE(unread_count, 0) + 1 END, "
            "reply_at=?, reply_snippet=? WHERE id=?",
            (ts, clean_snip, mail_id),
        )
        return _row(conn.execute("SELECT * FROM sent_mails WHERE id=?", (mail_id,)))


def record_bounce(recipient_email, bounce_reason, raw_message_id="", subject="Delivery Status Notification (Failure)", body=""):
    """
    Record an email delivery bounce.
    Updates sent_mails status to 'Bounced' and appends a bounce event to messages.
    """
    clean_recp = (recipient_email or "").strip().lower()
    with connect() as conn:
        row = conn.execute(
            "SELECT id FROM sent_mails WHERE lower(recipient)=? ORDER BY sent_at DESC, id DESC LIMIT 1",
            (clean_recp,)
        ).fetchone()

        if not row:
            return None

        mail_id = row["id"]
        conn.execute(
            "UPDATE sent_mails SET status='Bounced', bounce_reason=? WHERE id=?",
            (bounce_reason[:250], mail_id),
        )
        ts = now_str()
        conn.execute(
            "INSERT INTO messages (mail_id, direction, kind, message_id, sender, subject, body, ts) "
            "VALUES (?, 'in', 'bounce', ?, 'mailer-daemon@googlemail.com', ?, ?, ?)",
            (mail_id, normalize_id(raw_message_id), subject, body or bounce_reason, ts),
        )
        return _row(conn.execute("SELECT * FROM sent_mails WHERE id=?", (mail_id,)))


def mark_read(mail_id, is_read=1):
    """Mark a thread/reply as read (is_read=1) or unread (is_read=0)."""
    with connect() as conn:
        if is_read:
            conn.execute("UPDATE sent_mails SET is_read=1, unread_count=0 WHERE id=?", (mail_id,))
        else:
            conn.execute(
                "UPDATE sent_mails SET is_read=0, unread_count=MAX(1, COALESCE(unread_count, 0)) WHERE id=?",
                (mail_id,),
            )
        return _row(conn.execute("SELECT * FROM sent_mails WHERE id=?", (mail_id,)))


def total_unread_count() -> int:
    """Return total unread incoming message count across all threads."""
    with connect() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(CASE WHEN replied=1 AND is_read=0 THEN MAX(1, COALESCE(unread_count, 1)) ELSE 0 END), 0) AS n "
            "FROM sent_mails"
        ).fetchone()
    return int(row["n"]) if row else 0


def mark_checked(mail_id, checked=1):
    """Mark an application reply as reviewed/handled (checked=1) or unreviewed (checked=0)."""
    with connect() as conn:
        conn.execute("UPDATE sent_mails SET checked=? WHERE id=?", (1 if checked else 0, mail_id))
        return _row(conn.execute("SELECT * FROM sent_mails WHERE id=?", (mail_id,)))


def toggle_pin(mail_id):
    with connect() as conn:
        conn.execute("UPDATE sent_mails SET pinned = 1 - pinned WHERE id=?", (mail_id,))
        row = conn.execute("SELECT pinned FROM sent_mails WHERE id=?", (mail_id,)).fetchone()
    return bool(row["pinned"]) if row else False


def get_mail(mail_id):
    with connect() as conn:
        return _row(conn.execute("SELECT * FROM sent_mails WHERE id=?", (mail_id,)))


def get_thread_tag(mail_row: dict) -> tuple[str, str]:
    """
    Return (badge_kind, display_label) reflecting the live conversation turn:
    - Bounced: delivery failed
    - Replied Back: HR replied after you sent a follow-up (or multiple HR replies)
    - HR Replied: HR replied to initial application
    - You Replied: you replied back after HR replied (waiting for HR's next reply)
    - Follow-Up Sent: you sent a follow-up before any HR reply
    - Sent: initial application sent, waiting
    """
    if not mail_row:
        return "sent", "Sent"

    st = mail_row.get("status", "Sent")
    if st == "Bounced":
        return "bounced", "Bounced"

    replied = bool(mail_row.get("replied", 0))
    last_dir = (mail_row.get("last_direction") or ("in" if replied else "out")).lower()
    followups = int(mail_row.get("followup_count") or 0)
    replies = int(mail_row.get("reply_count") or (1 if replied else 0))

    if followups > 0 and last_dir == "out":
        return "followup", "You Replied" if replied else "Follow-Up Sent"
    if replied and last_dir == "in" and (followups > 0 or replies > 1):
        return "replied_back", "Replied Back"
    if replied or st == "Replied":
        return "replied", "HR Replied"
    return "sent", "Sent"


def get_thread(mail_id):
    with connect() as conn:
        return _rows(conn.execute("SELECT * FROM messages WHERE mail_id=? ORDER BY ts, id", (mail_id,)))


def pinned_mails():
    with connect() as conn:
        return _rows(conn.execute("SELECT * FROM sent_mails WHERE pinned=1 ORDER BY sent_at DESC, id DESC"))


def list_mails(search="", status="all", profile_id=None, read_filter="all"):
    """
    Flexible querying for threads feed and history.
    status: 'all', 'replied', 'pending', 'bounced', 'unread', 'checked'
    read_filter: 'all', 'unread', 'read'
    """
    sql = "SELECT * FROM sent_mails WHERE 1=1"
    params = []

    if search:
        like = f"%{search.lower()}%"
        sql += (
            " AND (lower(recipient) LIKE ? OR lower(company) LIKE ? OR lower(hr_name) LIKE ?"
            " OR lower(subject) LIKE ? OR lower(reply_snippet) LIKE ? OR lower(bounce_reason) LIKE ?)"
        )
        params.extend([like] * 6)

    # Status filter
    status_lower = (status or "all").lower()
    if status_lower == "replied":
        sql += " AND replied=1"
    elif status_lower == "followup":
        sql += " AND COALESCE(followup_count, 0) > 0 AND COALESCE(last_direction, 'out') = 'out' AND status!='Bounced'"
    elif status_lower == "replied_back":
        sql += " AND replied=1 AND COALESCE(last_direction, 'in') = 'in' AND (COALESCE(followup_count, 0) > 0 OR COALESCE(reply_count, 0) > 1) AND status!='Bounced'"
    elif status_lower == "pending":
        sql += " AND replied=0 AND status!='Bounced'"
    elif status_lower == "bounced":
        sql += " AND status='Bounced'"
    elif status_lower == "unread":
        sql += " AND replied=1 AND is_read=0"
    elif status_lower == "checked":
        sql += " AND replied=1 AND (checked=1 OR is_read=1)"

    # Read state filter
    read_lower = (read_filter or "all").lower()
    if read_lower == "unread":
        sql += " AND replied=1 AND is_read=0"
    elif read_lower == "read":
        sql += " AND (replied=0 OR is_read=1)"

    if profile_id:
        sql += " AND profile_id=?"
        params.append(profile_id)

    sql += " ORDER BY sent_at DESC, id DESC"
    with connect() as conn:
        return _rows(conn.execute(sql, params))


def earliest_sent_datetime():
    with connect() as conn:
        row = conn.execute("SELECT MIN(sent_at) AS first FROM sent_mails").fetchone()
    if not row or not row["first"]:
        return None
    try:
        return datetime.strptime(row["first"], TS_FORMAT)
    except ValueError:
        return None


def stats():
    """
    Accurate stats breakdown:
    - total: total sent applications
    - bounced: emails that bounced / failed
    - valid_sent: total - bounced (valid deliveries)
    - replies: total replies received
    - unread: replies where is_read = 0
    - checked: replies handled/checked
    - rate: net reply rate = (replies / valid_sent) * 100 (excluding bounced!)
    """
    today = datetime.now().strftime("%Y-%m-%d")
    with connect() as conn:
        total = conn.execute("SELECT COUNT(*) AS n FROM sent_mails").fetchone()["n"]
        sent_today = conn.execute(
            "SELECT COUNT(*) AS n FROM sent_mails WHERE substr(sent_at, 1, 10)=?", (today,)
        ).fetchone()["n"]
        bounced = conn.execute("SELECT COUNT(*) AS n FROM sent_mails WHERE status='Bounced'").fetchone()["n"]
        replies = conn.execute("SELECT COUNT(*) AS n FROM sent_mails WHERE replied=1").fetchone()["n"]
        unread = conn.execute("SELECT COUNT(*) AS n FROM sent_mails WHERE replied=1 AND is_read=0").fetchone()["n"]
        checked = conn.execute("SELECT COUNT(*) AS n FROM sent_mails WHERE replied=1 AND (checked=1 OR is_read=1)").fetchone()["n"]

    valid_sent = max(0, total - bounced)
    rate = (replies / valid_sent * 100.0) if valid_sent > 0 else 0.0
    return {
        "total": total,
        "today": sent_today,
        "bounced": bounced,
        "valid_sent": valid_sent,
        "replies": replies,
        "unread": unread,
        "checked": checked,
        "rate": rate,
    }


def breakdown_by_profile():
    with connect() as conn:
        return _rows(
            conn.execute(
                "SELECT CASE WHEN profile_name='' THEN 'Ad-hoc' ELSE profile_name END AS label, "
                "COUNT(*) AS sent, "
                "SUM(CASE WHEN replied=1 THEN 1 ELSE 0 END) AS replied, "
                "SUM(CASE WHEN status='Bounced' THEN 1 ELSE 0 END) AS bounced "
                "FROM sent_mails GROUP BY label ORDER BY sent DESC"
            )
        )


def breakdown_by_day(limit=30):
    with connect() as conn:
        return _rows(
            conn.execute(
                "SELECT substr(sent_at, 1, 10) AS label, COUNT(*) AS sent, "
                "SUM(CASE WHEN replied=1 THEN 1 ELSE 0 END) AS replied, "
                "SUM(CASE WHEN status='Bounced' THEN 1 ELSE 0 END) AS bounced "
                "FROM sent_mails GROUP BY label ORDER BY label DESC LIMIT ?",
                (limit,),
            )
        )


def export_rows(status="all", profile_id=None, read_filter="all", search=""):
    return list_mails(search=search, status=status, profile_id=profile_id, read_filter=read_filter)
